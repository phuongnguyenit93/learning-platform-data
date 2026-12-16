# Distinguishing Valid Business Boundaries from Technical Limit Boundaries

When designing boundary value tests, distinguish two types of limits that are often confused. **Valid boundaries** come from business rules or product contracts: they define which values users are allowed to supply and how the system must behave. **Technical boundaries** come from platform representation or processing capabilities: data types, memory, databases, protocols, server configurations, or dependent services.

These two boundary types can coincide, but they are not automatically identical. A product might specify a display name of up to 50 characters while the database only stores 50 bytes. An API might commit to accepting 10 MiB files while the network gateway only allows 8 MiB requests. In such cases, a user supplying valid data under product rules can still hit an error from a technical limit in a downstream layer.

Testing must identify each boundary's source, check behavior at both business and technical boundaries, and verify that system layers enforce limits consistently. The goal is ensuring technical limits do not silently narrow the committed behavioral domain.

After this lesson, learners will be able to:

- Distinguish limits originating from business rules, product contracts, and technical platforms.
- Identify the authoritative source, unit of measure, and applicability scope of each limit.
- Analyze conflicts when technical limits are lower than the valid data domain.
- Test limits across UI, API, services, databases, and infrastructure.
- Design tests for numeric types, text, files, time, pagination, and resources.
- Verify safe rejection, clear error reporting, and data integrity when hitting limits.

## 1. Two Boundary Types with Different Origins

### 1.1. Valid Boundaries

A valid boundary is a border defined by business rules, product policy, or contracts published by the system. It answers: **which values are accepted and what behavior must occur?**

Examples:

- Service registrants must be at least 18 years old.
- An order has at most 99 items.
- Display name is 1 to 50 characters long.
- A promo code is valid until a specified timestamp.
- A booking hold lasts only 5 minutes.
- A public API commits to accepting file payloads up to 10 MiB.

Valid boundaries are usually found in requirements, acceptance criteria, policies, product docs, or API contracts. They change when product policies or commitments change.

### 1.2. Technical Boundaries

A technical boundary is a limit imposed by how the system is built or its operating environment. It answers: **how much can a component represent, transmit, store, or process at most?**

Examples:

- An integer type has a finite representation domain.
- A database column limits character count or byte count.
- A gateway limits request size.
- A protocol or library limits field length.
- A process has limits on memory, threads, or connections.
- An external service limits requests per time window.

Technical boundaries can depend on software version, configuration, architecture, OS, or vendor. They may change during platform upgrades without altering business rules.

### 1.3. Quick Comparison

| Criterion | Valid boundary | Technical boundary |
|---|---|---|
| Source | Business rules, policies, product contracts | Data types, storage, protocols, configuration, and infrastructure |
| Purpose | Defines committed behavior | Defines processing capacity or implementation limits |
| Decision maker | Business/product owner or contract owner | Architects, engineering team, vendors, or platform admins; commitment changes still require product owner confirmation |
| Example | Order maximum 99 items | Quantity column has range larger or smaller than 99 |
| When changed | May change policy or user experience | May change via upgrade or configuration, without automatically altering policy |
| How to test | Verify acceptance/rejection per rules | Verify limit is handled clearly without corrupting data |

A technical limit can become part of the product contract if published, approved, and paired with appropriate UX. For example, a public API may specify a max request size of 1 MiB. Then 1 MiB is both a technical limit and a contract boundary to test. What matters is not treating an unpublished internal limit as if it were a business rule.

## 2. Why Distinguish the Two Boundary Types?

If a team looks only at final outcomes, a request may be rejected without knowing whether that is expected behavior or a defect. Users might enter values inside the valid domain yet be blocked by a gateway, library, or database. If the team simply alters tests to accept that error, the product may silently violate its commitment.

Conversely, testing only business boundaries without checking technical limits allows the UI to accept input that fails during persistence or processing. This causes partial failures, inconsistent data, or lost prior effects.

Distinguishing both types helps:

- Identify the right source to clarify when outcomes are unexpected.
- Spot gaps between product contracts and actual system capabilities.
- Design end-to-end tests across layers rather than testing only a single component.
- Separate data-validation defects from capacity, configuration, or storage defects.
- Prevent an internal limit from becoming unintended public behavior.
- Make grounded decisions when requirements or architecture need adjustment.

## 3. Effective Accepted Domain Is the Intersection of Multiple Limits

A value typically traverses multiple layers: UI, API gateway, application services, libraries, databases, and external services. Each layer can enforce its own limit.

If all limits measure the same quantity and are upper bounds, the maximum value able to pass through the entire pipeline is the smallest limit across layers. For instance, if the product allows 10 MiB files, the gateway allows 8 MiB, and storage allows 12 MiB, requests over 8 MiB may be blocked before reaching storage.

However, you cannot always take the smallest raw number directly. Layers may measure different quantities: bytes vs. characters, content size vs. request size, absolute time vs. duration, record count vs. byte size. When units or measurement scopes differ, convert and establish relationships before comparing.

### 3.1. Layered Limit Model

```mermaid
flowchart TD
    U[User Input] --> V[UI Validation]
    V --> G[API Gateway / Protocol]
    G --> A[Service Business Validation]
    A --> L[Libraries and Data Types]
    L --> D[Database / Storage]
    D --> E[Dependent Services]
    E --> R[Returned Result]
```

Each layer can reject data for different reasons. Integration tests must identify which layer actually rejects and ensure the final response is meaningful to users.

### 3.2. Example: Valid Domain Larger Than Technical Limit

Suppose the product specifies display names up to 50 characters, while the database column stores only 40 characters. A user enters 45 characters:

- By product rule: data is valid.
- By database limit: data exceeds current storage capacity.
- Expected system outcome: must store successfully per the 50-character commitment, or the product must be formally updated to publish a lower limit.

If the UI accepts it yet the database silently truncates to 40 characters, the system has corrupted data. If the API returns a generic 500 error, the user does not know how to recover. This is a design issue to resolve, not a reason to alter the expected result of the business test.

### 3.3. When a Technical Limit Is Approved as a Product Limit

Sometimes a product intentionally adopts a limit for cost, performance, or operational policy. For instance, a public service caps page size at 100 records even though the database could return more.

In that case, the limit should be:

- Explicitly documented in specifications or contracts.
- Reflected consistently in UI, API, and integration docs.
- Paired with clear behavior when users request past the limit.
- Versioned or governed by a change policy.
- Tested at, below, and above the published boundary.

A technical limit becomes a product commitment when decided deliberately, not merely because a component happens to carry that configuration.

## 4. Classifying Mismatches Between the Two Boundaries

| Relation between boundaries | Example | Risk | Handling approach |
|---|---|---|---|
| Technical boundary wider than valid boundary | Product allows 50 chars, storage column supports 200 | Low risk on storage capacity; still must enforce product rule | Verify 51-char input is rejected per business rule even though platform can store it |
| Technical boundary matches valid boundary | Both contract and storage column cap at 50 chars | Units may match, still must verify counting method | Test across all layers and confirm uniform measurement |
| Technical boundary narrower than valid boundary | Product allows 10 MiB file, gateway caps at 8 MiB | Valid data rejected at one layer | Fix config/architecture or amend contract with approval |
| Unpublished technical boundary | Service silently rejects payloads over 2 MiB | Inconsistent behavior, hard to support | Clarify and publish if intentional; otherwise fix implementation |
| Multiple limits measuring different units | 50-char limit in UI and 50-byte limit in DB | Unicode data may be rejected or truncated | Standardize definitions and test multi-byte data |
| Configuration-dependent limits | Rate limit differs across environments | Tests yield different results across environments | Document configs, contracts, and thresholds per environment |

Do not automatically assume every narrower technical limit is a bug. It may be an intentional, approved limit. The key question is whether the limit aligns with the contract, is published, and is handled consistently.

## 5. Example: Character Limits vs. Byte Limits

Suppose product rules allow display names up to 50 visible characters. The UI counts by grapheme clusters, while the database enforces a 50-byte UTF-8 limit.

An ASCII character typically takes one UTF-8 byte. Many accented Vietnamese characters or emoji take multiple bytes. Consequently, a 45-visible-character string can exceed 50 bytes even though it sits well inside the product's valid domain.

### 5.1. Unit-Distinguishing Test Set

| ID | Data | Visible chars | UTF-8 bytes | Expectation per product |
|---|---|---:|---:|---|
| TC-NAME-TECH-01 | 50 ASCII chars | 50 | 50 | Accept |
| TC-NAME-TECH-02 | 45 multi-byte chars | 45 | Over 50 | Accept if still 45 graphemes and no byte limit is published |
| TC-NAME-TECH-03 | 51 ASCII chars | 51 | 51 | Reject as exceeding business boundary |
| TC-NAME-TECH-04 | 50 graphemes with combining marks | 50 | May exceed 50 | Accept if counting rule is grapheme cluster |

Concrete strings should be constructed and counted using the confirmed product counting rule. The table emphasizes that visible character count and byte count are not interchangeable.

### 5.2. Observations to Check

- Do UI and API apply the same length definition?
- Does the service reject before writing if data cannot be persisted?
- Is there silent string truncation or loss of diacritics?
- Upon rejection, does the message explain the limit the user needs to know?
- Is existing data altered when upgrading column limits?

If the contract restricts only to 50 visible characters, the technical solution must support that data end-to-end. If the team decides to limit by bytes for product reasons, public descriptions must be updated so users understand the true limit.

## 6. Example: File Limits Across Multiple Layers

Suppose the product commits to accepting files with content size up to 10 MiB. The processing path includes:

- API gateway limiting entire requests to 8 MiB.
- Application service checking file content up to 10 MiB.
- Storage service allowing each object up to 12 MiB.

With multipart requests, total request size can exceed file content size due to headers and boundaries. The gateway might reject a file smaller than 8 MiB if overhead pushes the request over the limit.

### 6.1. Distinguishing Measured Quantities

| Limit | Measured quantity | Example |
|---|---|---|
| Product | File content size | Max 10 MiB |
| Gateway | Entire request size | Max 8 MiB |
| Application service | Received content size | Max 10 MiB |
| Storage | Stored object size | Max 12 MiB |

You cannot conclude the gateway is narrower than the product merely by comparing 8 against 10 if both limits measure different quantities. Account for overhead and transport encoding. However, if a request holds a 9 MiB file that necessarily exceeds the 8 MiB gateway limit, the 10 MiB commitment cannot be fulfilled along that path.

### 6.2. Required Integration Tests

- File content immediately below, right at, and immediately above 10 MiB.
- Request with file content under 10 MiB whose total request sits near the gateway limit.
- Valid file accepted through gateway, processed, and stored successfully.
- Over-limit file rejected before creating incomplete records or objects.
- When gateway rejects a request, the system returns an intelligible error rather than an unexplained generic server error.
- If upload is interrupted, temporary resources are released per policy.

If the gateway cannot support required requests, the team must raise the gateway limit or change the product contract through an approval process. Adjusting checks only in the application service will not solve a limit enforced before requests reach that service.

## 7. Numeric Type Limits and Business Limits

A data type has a finite representation domain. For instance, a signed 32-bit integer typically represents −2,147,483,648 to 2,147,483,647. A business rule might allow quantities from only 1 to 99, or require storing an identifier larger than the current type's domain.

### 7.1. Cases to Distinguish

1. **Data type wider than business domain:** the numeric type can hold much larger values than the product allows. The system must still reject out-of-business-domain values.
2. **Data type narrower than business domain:** a value required to be accepted cannot be represented. This is a conflict requiring a type fix or approved contract change.
3. **Overflow in intermediate calculations:** two individual values are both valid, yet multiplication or addition exceeds the representation domain.
4. **Lossy type casting:** large values are cast to a smaller type, lose fractional digits, or flip sign.

### 7.2. Quantity and Total Amount Example

Suppose quantity per line is allowed up to 99,999 and unit price up to 2,000,000,000 VND. Each input is individually valid, yet quantity times unit price exceeds a 32-bit integer's domain.

Tests should check:

- Minimum and maximum allowed values of each field.
- Product of two maximum valid values.
- Sum across multiple line items when accumulated.
- Values immediately below, right at, and immediately above storage or computation type limits.
- Negative values or values exceeding business domain must be rejected before causing overflow.
- Results do not flip sign, wrap around, or silently truncate.

For currency, specify the decimal type or smallest unit used, decimal places, rounding rules, and total limits. Do not use an approximate floating-point type for money merely because it stores a wide range; select a representation matching accuracy requirements.

### 7.3. Intermediate Calculations Also Have Boundaries

A system may be able to store two input values yet fail to hold intermediate results. For instance, computing `width × height × bytesPerPixel` can overflow before checking image size. Tests should check multiplication near limits and verify safe rejection before allocating memory or processing oversized data.

## 8. Time Limits and Platform Time Domains

Business boundaries can be verification code expiration, reservation hold duration, or policy effective dates. Technical boundaries can stem from timestamp types, clock precision, timezones, library calendar limits, or time storage format.

For example, business rules require storing birthdates from 1900 to present. A database or library may support a different date range. Test boundary dates per business rules and storage capability without confusing platform-supported date ranges with product-allowed ranges.

Risks include:

- Timezones shifting local dates to different UTC dates.
- Timestamps capped within a fixed epoch range.
- Millisecond precision lost when storing in seconds.
- Leap days or month-end dates handled inconsistently.
- Server clock skew causing deadlines to expire early or late.
- Date/time conversions overflowing or becoming unrepresentable on target platforms.

Tests should use fixed clocks, specify timezones clearly, and check both business values and conversions across layers. If the contract permits a date the platform cannot store, handle it as a requirement-vs-technical conflict.

## 9. Pagination, Protocol, and Dependent Service Limits

### 9.1. Page Size

A product may allow users to request up to 100 records per page, while a query service or gateway caps at 50. If an API accepts `pageSize=100` yet returns 50 silently, behavior is ambiguous.

Clarify whether the API must:

- Accept up to 100 and return all available data.
- Reject values above 100.
- Or clamp to 50 per a published contract.

Then test 49, 50, 51, 99, 100, and 101 if 50 is the technical limit or 100 is the product limit. Check pagination metadata, total record counts, and absence of duplicates or gaps.

### 9.2. Protocol and Header Limits

HTTP servers, proxies, or libraries can limit URL length, headers, cookies, or header count. A business-valid request can still be rejected before reaching the application.

Tests should locate where the limit sits, what response is returned, whether logs identify the rejecting layer, and whether components share consistent configuration. Never log sensitive data solely to diagnose limits.

### 9.3. External Service Rate Limits

A provider may limit requests per second or per day. That limit is an integration constraint, not necessarily a user-facing business rule.

Verify how the system handles rate-limit responses, retries with specified backoff, avoids infinite retries, and avoids duplicate effects. If provider limits fall below product demand, queueing, caching, quota agreements, or commitment adjustments are needed.

## 10. Designing Tests for Both Boundary Types

### 10.1. Step 1: List Boundaries and Sources

For each field or action, record:

- Business boundary and requirement source.
- Technical boundaries at each layer.
- Measurement units and conversion methods.
- Whether boundaries are inclusive or exclusive.
- Affecting configuration or version.

Never record a bare number without a source. For example, "max=50" does not specify whether it means 50 characters, bytes, items, or requests.

### 10.2. Step 2: Compare Domains and Identify Conflicts

For the same quantity, compare the product boundary with technical boundaries. If a technical boundary is smaller, identify which paths are blocked and which users are affected. If units differ, convert by exact definitions before comparing.

### 10.3. Step 3: Select Value Sets

For each important boundary, choose:

- Immediately below boundary.
- Right at boundary.
- Immediately above boundary.
- Representative interior values if normal behavior needs verification.
- Extreme values or multi-boundary combinations per risk.

Repeat for both business and technical boundaries. If two boundaries lie close together, also test the interval between them.

### 10.4. Step 4: Execute End-to-End Across Layers

Send data through the actual processing path and observe:

- Which layer accepts or rejects.
- Whether values are normalized, rounded, truncated, or converted.
- Whether persisted data remains intact.
- Whether side effects occur before an error is returned.
- Whether responses match the contract and remain informative for users.

Unit tests can verify internal limits individually, but integration tests must verify the full path. A test calling only a validation function does not prove the gateway or database enforces the same rule.

### 10.5. Step 5: Verify Rejection and Recovery Behavior

When hitting a technical limit, the system must reject or handle per defined policy. Verify:

- No partial or unintentionally truncated data is saved.
- No funds are deducted, transactions created, or events emitted when the operation fails.
- Temporary resources are released.
- Valid operations can resume once the limit condition clears.
- Errors are logged adequately for investigation without exposing sensitive data.

## 11. Matrix of Combined Valid and Technical Boundary Examples

| Scenario | Valid boundary | Technical boundary | Test focus |
|---|---|---|---|
| Display name | 50 graphemes | 50 bytes in DB | 50 ASCII chars; 45 multi-byte chars; 51 chars; check intact storage |
| File upload | 10 MiB content | 8 MiB gateway request | Valid content yet request exceeds gateway; check rejecting layer |
| Quantity | 1 to 99,999 | 16-bit integer type | Max business value and values capable of type overflow |
| Total amount | Orders up to 10 billion VND | Computation type with lower limit | Multiplication and accumulation at maximum; no overflow or sign flip |
| Effective date | 1900 to present | Timestamp library with different range | Business boundary dates and conversions across DB/API |
| Page size | Max 100 | Internal query fetches only 50 | 51 and 100 records; verify contract and metadata |
| Rate | User allowed 100 req/min | Provider allows only 20 req/sec | Generate load near threshold, verify queue, retries, and responses |

Numbers in the table are hypothetical examples illustrating comparison. In real projects, substitute actual values and sources from the product, libraries, databases, and infrastructure.

## 12. Writing Test Cases When Technical Boundaries Are Lower Than Valid Boundaries

When a conflict is found, the test case must document both the commitment and the actual limit to avoid wrong conclusions.

| Attribute | Illustrative content |
|---|---|
| ID | TC-UPLOAD-LIMIT-INT-001 |
| Objective | Verify files inside the product domain are handled end-to-end across layers |
| Valid boundary | File content up to 10 MiB per product contract |
| Known technical boundary | Gateway limits requests to 8 MiB |
| Data | 9 MiB file content; multipart request exceeding 8 MiB |
| Execution steps | Send file through public endpoint and trace responses across gateway, service, and storage |
| Result per contract | 9 MiB file must be accepted and stored successfully if contract commits up to 10 MiB content |
| Technical observation | Gateway rejects before application service receives request |
| Conclusion | Conflict between product commitment and gateway configuration; fix config/architecture or approve contract change |

This test may fail in the current state and still remain valuable: it provides clear evidence of the gap between commitment and actual capability. Do not rewrite the expected result to "reject" merely to match gateway configuration without a product change decision.

## 13. Common Misconceptions

**"The technical limit is the product's valid limit."** True only when that limit has been published and approved as part of the contract. An internal limit does not automatically alter commitments.

**"If the database can store it, the product must accept it."** Wider storage capability does not mean business rules allow every value. The system must still enforce valid boundaries.

**"Testing UI validation is enough."** Data also passes through APIs, services, libraries, databases, and infrastructure. Layers may use different units or limits.

**"A limit of 50 always means the same thing."** It could be 50 bytes, characters, code points, graphemes, records, or requests. Record the unit and measurement method.

**"Limit-exceeded errors only need to return a message."** Check whether data, transactions, events, or resources were partially modified.

**"Platform upgrades automatically resolve conflicts."** An upgrade may widen one limit while leaving another layer constrained. Re-test the entire path and contract.

## 14. Checklist for Distinguishing Both Boundary Types

- Has the requirement or contract source for the valid boundary been identified?
- Have limits of data types, libraries, DB, gateway, and dependent services been listed?
- Does each limit have clear units and measurement scope?
- Is any technical limit lower than the product domain?
- Has any technical limit been published as part of the contract?
- Have values immediately below, at, and immediately above each key boundary been tested?
- Have multi-byte data, conversions, rounding, or intermediate calculations been checked?
- Has the layer actually rejecting data been identified?
- Is data truncated, sign-flipped, overflowed, or partially saved?
- Are error responses consistent and intelligible?
- After releasing resources or fixing configuration, do valid operations work again?
- Are limits documented and traced to the appropriate owners?

## 15. Self-Check Knowledge Questions

1. The product allows names up to 50 characters, but the database stores only 40 characters. A user enters 45 characters. What kind of boundary issue is this and what must be checked?
2. An API commits to accepting 10 MiB files, yet the gateway limits total requests to 8 MiB. Why might increasing the limit only in the application service fail to solve the problem?
3. A numeric type can store values larger than the business limit. Should the system accept values beyond the business limit simply because the data type permits them?
4. When a product limit and technical limit use different units, what must be done before comparing them?
5. An over-limit request is rejected. Beyond the error message, what should be verified?
6. When can a technical limit be treated as part of the product contract?

**Suggested answers:**

1. The product's valid domain is wider than the technical storage limit. Verify whether API and DB preserve all 45 characters; if DB rejects or truncates data, there is a conflict requiring a fix.
2. The gateway rejects requests before they reach the application service. Either adjust the gateway or amend the product contract with approval.
3. No. Business boundaries must still be enforced even when the platform can store larger values.
4. Clarify exact measured quantities and methods, then convert to the same unit or scope before comparing.
5. Verify no partial data, transactions, events, or side effects occurred; resources are released and prior state is preserved properly.
6. When approved by the product owner, stated explicitly in docs/contracts, paired with consistent rejection behavior, and tested at the boundary.

## 16. Takeaways When Testing Limits

- Valid boundaries stem from business rules or contracts; technical boundaries stem from representation and processing limits.
- An internal limit does not automatically become a product commitment.
- The effective domain must pass through every processing layer, and layers must align on units, measurement, and outcomes.
- When a technical limit is narrower than a valid boundary, log the conflict and resolve it at design or contract level.
- Test business boundaries, technical boundaries, and the interval between them.
- Verify data is not truncated, overflowed, partially saved, or causing side effects on rejection.
- Record source, unit, configuration, version, and owner of each limit so tests remain traceable.
