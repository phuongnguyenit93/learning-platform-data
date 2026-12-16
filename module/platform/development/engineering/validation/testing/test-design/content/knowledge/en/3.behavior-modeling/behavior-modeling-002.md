# Modeling Data Domains, Value Ranges, and Cross-Field Relationships

A test case is only valuable when input data accurately represents the behavior under test. If a team picks only a few seemingly reasonable values, it easily misses boundary data, invalid values, and contradictions between fields. Modeling data behavior turns business rules into testable value domains, constraints, and relationships.

In test design, a data model is not merely a database table schema. It describes the meaning of each field, allowed value sets, representation format, required conditions, and rules involving other fields. From that model, a designer can select representative data, identify boundary values, create purposeful combinations, and explain why each test case must exist.

## 1. Starting from the Business Meaning of Data

A data field should be understood from two perspectives:

- **Technical type:** how the system stores or transmits the value, such as integer, decimal, string, date, timestamp, boolean, or a nested structure.
- **Business domain:** what the value means and which values it is permitted to hold in the product.

For example, `age` may be stored as an integer, while the business domain may be years of age from 0 to 120. The `status` field may be a string, while the value domain consists only of `DRAFT`, `ACTIVE`, `SUSPENDED`, and `CLOSED`. A syntactically valid data type is not necessarily valid from a business standpoint.

When modeling a field, record at least the following attributes:

| Attribute | Question to answer |
|---|---|
| Name and meaning | Which business concept does the field represent? |
| Type and format | Integer, decimal, string, date, timestamp, or list? |
| Unit and precision | VND, percentage, kg, decimal places, or time resolution? |
| Value domain | Are there lower/upper limits, an enum set, or a format pattern? |
| Requiredness | Mandatory, optional, or mandatory only under a condition? |
| Default value | When the field is omitted, does the system assign a value automatically? |
| Normalization | Is whitespace trimmed, letter case changed, or Unicode normalized? |
| Source and edit permission | Does a user, external system, or internal service create and update the value? |
| Related constraints | Does the value depend on another field or record? |

Not every project needs to record every attribute in a separate document. What matters is that attributes affecting test behavior must be identified from requirements, API contracts, business rules, or an authorized stakeholder.

### Distinguishing missing, null, and empty values

For API or form data, distinguish cases that are often lumped together:

| Input state | JSON example | Possible meaning |
|---|---|---|
| Property absent | `{}` | Field not sent; the system may keep existing value or use default |
| Property with null | `{"email": null}` | Sender explicitly indicates no value |
| Empty string | `{"email": ""}` | Field present with zero-length content |
| Whitespace only | `{"email": "   "}` | Content has characters but may become empty after normalization |
| Value 0 | `{"quantity": 0}` | A specific numeric value, not missing data |
| Value false | `{"enabled": false}` | A valid boolean value, not missing data |

The product contract must specify how the system handles these cases. For instance, a profile update API might interpret an omitted property as "keep unchanged", `null` as "clear value", and an empty string as invalid. A creation API may apply different rules. Do not assume that `null`, `""`, and an absent field are equivalent.

## 2. Modeling the Value Domain of Each Field

A value domain (*data domain*) is the set of values a field can take according to defined rules. Data domains can be categorized into several common types.

### 2.1. Discrete domains and enumerated sets

Discrete domains consist of separate values, commonly seen in counts, status codes, account types, or configuration choices.

Examples:

| Field | Valid domain | Invalid examples |
|---|---|---|
| `party_size` | Integer from 1 to 12 | 0, -1, 1.5, 13 |
| `status` | `DRAFT`, `ACTIVE`, `CLOSED` | `UNKNOWN`, `active` if case-sensitive |
| `priority` | `LOW`, `NORMAL`, `HIGH` | `URGENT` if not defined |

For enums, test valid values, out-of-set values, alternative spellings, legacy values after system upgrades, and unknown values from integrated systems. If the API is case-sensitive, `ACTIVE` and `active` are two different inputs. If the API normalizes them, the normalized result must be stated explicitly.

### 2.2. Continuous domains or numeric domains with precision

Monetary amounts, weights, rates, and dimensions typically have numeric domains. Beyond limits, determine the smallest unit and rounding rules.

For example, a payment amount may be represented as a decimal with two digits after the decimal point. The values `10`, `10.0`, and `10.00` may be numerically equal yet differ in transmission or display formatting. Tests should verify both the calculated value and formatting rules if they are requirements.

For percentages, determine whether the domain is 0–100 or 0–1, whether negative numbers are accepted, and whether the result is stored as a percentage or a ratio. Do not compare two fields solely because their names or technical types look similar.

### 2.3. String domains and formats

For strings, the value domain may be constrained by:

- Minimum and maximum length.
- Accepted character set, such as digits, letters, hyphens, or Unicode.
- Structure, such as email, postal code, identifier, or phone number.
- Rules for leading/trailing spaces, consecutive spaces, and newline characters.
- Case and Vietnamese diacritic normalization rules.

A string with a valid length can still have an invalid format. Conversely, a properly formatted string can still exceed length limits. Design separate tests for these attributes instead of using one "nice" string to represent everything.

When testing Unicode, distinguish bytes, code units, and characters used by the product to compute length. One displayed character can be composed of multiple code points. If length limits are a business rule, the documentation must specify the counting method so expected results are unambiguous.

### 2.4. Date and timestamp domains

A calendar *date* and a *timestamp* are not the same concept. A birth date is usually a date without a time zone; an appointment time needs a specific instant in time and may include a time zone.

Factors to model include:

- Accepted format, such as `YYYY-MM-DD` or ISO 8601 timestamp.
- Earliest and latest allowed points.
- Whether leap days are accepted and how non-existent dates are handled.
- Time zones used for input, storage, display, and comparison.
- Rules when a timestamp falls exactly at the start or end of an allowed interval.
- Behavior when local time repeats or does not exist due to daylight saving transitions, if the system serves regions applying that rule.

Even for a system serving only one time zone, clearly document the business time zone and conversion rules. A timestamp lacking an offset can be interpreted differently across client, server, and database.

## 3. Identifying Value Ranges and Boundaries

A value range describes a domain by its lower and upper bounds. Clearly specify whether each endpoint is included or excluded.

| Notation | Interpretation | Example |
|---|---|---|
| `[a, b]` | Both ends inclusive | `1 ≤ x ≤ 12` |
| `(a, b)` | Both ends exclusive | `0 < x < 100` |
| `[a, b)` | Lower inclusive, upper exclusive | `0 ≤ x < 24` |
| `(a, b]` | Lower exclusive, upper inclusive | `0 < x ≤ 100` |

For discrete domains, values immediately before and after a boundary depend on the valid step. If quantity accepts only integers, around limit 1 you can choose 0, 1, and 2. For monetary amounts with precision to 0.01 VND, the value immediately below 300,000.00 VND is 299,999.99 VND. Do not assume "immediately below" always means subtracting 1 if the smallest unit differs from 1.

### Selecting boundary data by domain

For example, `party_size` allows integers from 1 to 12:

| Data | Position | Expected result |
|---:|---|---|
| 0 | Immediately below lower bound | Reject |
| 1 | At lower bound | Accept |
| 2 | Immediately above lower bound | Accept |
| 11 | Immediately below upper bound | Accept |
| 12 | At upper bound | Accept |
| 13 | Immediately above upper bound | Reject |

For strings with length from 3 to 40 characters, lengths 2, 3, 4, 39, 40, and 41 can be selected. Beyond length, include valid and invalid format data to test the two rules independently.

For dates allowed from the current date to 90 days later, determine which time zone and point in time define "current date". A boundary set may include yesterday, today, day 90, and day 91. If the rule uses timestamps rather than calendar dates, also test hours, minutes, and timestamp precision.

### Distinguishing field boundaries from rule boundaries

A single field's limit can differ from a limit arising from relationships among multiple fields. For instance, `child_count` might accept integers from 0 to 12 on its own, but in a specific booking, the number of children must not exceed `party_size`. When `party_size = 2`, the value `child_count = 3` violates the relationship even though it lies within its own 0–12 domain.

Therefore, test design needs two verification layers:

1. **Single-field boundaries:** test each field's individual value domain.
2. **Relational boundaries:** test pairs or groups of fields right at the limits of the combined rule.

## 4. Modeling Cross-Field Relationships and Constraints

A record is often valid only through multiple fields working together. A cross-field constraint (*cross-field constraint*) describes a condition where one value is valid only when evaluated alongside another value.

Common relationship types include:

### 4.1. Ordering relationships

Two date or numeric fields may have to follow an ordering rule. For example, the end date must be after the start date:

\[
start\_at < end\_at
\]

Important cases include ending before starting, equal to the start timestamp, and after the start timestamp. If the requirement allows both timestamps to be equal, the operator must be `≤`; do not infer that from field names.

### 4.2. Conditional dependency relationships

A field is required or has a valid domain only when another field takes a certain value. For example:

```text
If contact_method = EMAIL:
    email must be present and properly formatted
    phone must be absent per example policy

If contact_method = SMS:
    phone must be present and properly formatted
    email must be absent per example policy
```

This relationship can be represented using a decision table:

| contact_method | email | phone | Result |
|---|---|---|---|
| EMAIL | Valid | Absent | Accept |
| EMAIL | Missing or invalid format | Absent | Reject |
| EMAIL | Valid | Present | Reject per example policy |
| SMS | Absent | Valid | Accept |
| SMS | Absent | Missing or invalid format | Reject |
| SMS | Present | Valid | Reject per example policy |
| Other value | Any | Any | Reject |

This is a hypothetical policy for illustration. An actual product might allow storing both email and phone number even when only one contact channel is selected. In that case, the table and expected results must reflect the confirmed rule.

### 4.3. Inclusion and mutual exclusion relationships

One field may have to fall within the range of another field, or two choices may not appear simultaneously.

For example:

\[
0 \le child\_count \le party\_size
\]

Or two fields `individual_tax_id` and `business_tax_id` cannot both have values in a single profile type. Such rules require testing both valid boundary cases and out-of-bounds cases.

### 4.4. Arithmetic and consistency relationships

Total, line-item, tax, discount, or balance fields often have computational relationships:

\[
total = subtotal - discount + tax + shipping\_fee
\]

If the formula is a product rule, test each component and the final result. Clearly establish rounding order, intermediate precision, negative value handling, and discount limits. Two calculations using the same formula but rounding at different steps can yield different results.

For example, if the discount must not exceed the item subtotal:

\[
0 \le discount \le subtotal
\]

Tests should cover discount equal to 0, equal to subtotal, and greater than subtotal; and also test negative or missing `subtotal` according to that field's own domain.

### 4.5. Aggregation and referential relationships

A record may be valid when the sum of its elements satisfies a condition, or when a reference ID exists in another entity.

Examples:

- The sum of line-item quantities must equal the total quantity on the order.
- Allocation percentages must sum to 100% within specified precision.
- `customer_id` must reference an existing customer permitted to transact.
- A contract's effective date must fall within the applicable policy's validity period.

These relationships require data across multiple records or multiple services. Test cases must describe the state of related data before execution and how consistency is verified afterward.

## 5. Building an Example Data Model for Test Design

Suppose a service accepts bookings. A simplified model consists of the following fields:

| Field | Type / own domain | Required | Related rules |
|---|---|---|---|
| `start_at` | Valid ISO 8601 timestamp | Yes | Must be before `end_at` |
| `end_at` | Valid ISO 8601 timestamp | Yes | Must be after `start_at` |
| `party_size` | Integer 1–12 | Yes | Upper limit of `child_count` |
| `child_count` | Integer 0–12 | Yes | Not greater than `party_size` |
| `contact_method` | `EMAIL` or `SMS` | Yes | Determines required contact field |
| `email` | Valid email string | Conditional | Required when EMAIL is selected |
| `phone` | Phone number string per supported region | Conditional | Required when SMS is selected |

The main rules can be described as follows:

```mermaid
flowchart TD
    A[Read booking data] --> B{Required fields present?}
    B -- No --> X[Reject data]
    B -- Yes --> C{party_size from 1 to 12?}
    C -- No --> X
    C -- Yes --> D{child_count from 0 and <= party_size?}
    D -- No --> X
    D -- Yes --> E{start_at before end_at?}
    E -- No --> X
    E -- Yes --> F{contact_method?}
    F -- EMAIL --> G{email valid and phone absent?}
    F -- SMS --> H{phone valid and email absent?}
    G -- Yes --> Y[Accept]
    H -- Yes --> Y
    G -- No --> X
    H -- No --> X
    F -- Other value --> X
```

The diagram assumes a validation order and the policy of keeping only one contact field as in the table above. If the system returns multiple errors simultaneously, determine which error takes priority or whether an error list is returned; do not assume the system stops at the first failing condition.

### Creating a valid baseline dataset

Before crafting invalid data, define a baseline record that satisfies all rules. For example:

```json
{
  "start_at": "2027-01-10T09:00:00+07:00",
  "end_at": "2027-01-10T11:00:00+07:00",
  "party_size": 2,
  "child_count": 1,
  "contact_method": "EMAIL",
  "email": "guest@example.test"
}
```

This is synthetic data. Time zones, timestamp formats, email domains, and contact rules must be adjusted to the actual contract. A baseline dataset enables controlled variation of one condition at a time: when testing one rule, keep the remaining fields valid so results are not confounded by other errors.

## 6. Selecting Data to Test Domains and Relationships

A practical strategy proceeds from individual fields to combinations.

### Step 1: Test each field's individual domain

For each field, pick at least one representative valid value, boundary values, and meaningful invalid partitions. For example, for `party_size`:

| Test ID | Value | Objective |
|---|---:|---|
| DM-PS-01 | 1 | Valid lower boundary |
| DM-PS-02 | 2 | Valid value near lower boundary |
| DM-PS-03 | 12 | Valid upper boundary |
| DM-PS-04 | 0 | Below valid domain |
| DM-PS-05 | 13 | Above valid domain |
| DM-PS-06 | 1.5 | Wrong type/granularity if API requires integer |
| DM-PS-07 | `null` | Test null handling |
| DM-PS-08 | Property omitted | Test required-field rule |

Not every value applies to every protocol. For instance, `1.5` might be rejected at the JSON parsing layer or coerced; what must be tested is the behavior specified in the API contract.

### Step 2: Test each relationship while keeping baseline data stable

For the relationship `child_count ≤ party_size`, use the following data pairs:

| Test ID | party_size | child_count | Objective |
|---|---:|---:|---|
| REL-CH-01 | 2 | 0 | Lower boundary of child count |
| REL-CH-02 | 2 | 2 | Two fields equal at relational boundary |
| REL-CH-03 | 2 | 1 | Valid middle relationship |
| REL-CH-04 | 2 | 3 | Exceeds limit imposed by parent field |
| REL-CH-05 | 1 | 2 | Test relationship when parent field is at lower bound |

Note that `child_count = 13` would violate both the individual domain and the relationship. If the objective is to isolate the relational error, choose `party_size = 2`, `child_count = 3` so that `child_count` remains within its own 0–12 domain while violating the relationship. This data selection makes it clear which rule is under test.

### Step 3: Test ordering relationships

For `start_at < end_at`, you can use:

| Test ID | start_at | end_at | Expected result |
|---|---|---|---|
| REL-DT-01 | 09:00 | 10:00 same day | Accept |
| REL-DT-02 | 09:00 | 09:00 same day | Reject because both timestamps are equal |
| REL-DT-03 | 10:00 | 09:00 same day | Reject because end is before start |
| REL-DT-04 | 23:30 day 10 | 00:30 day 11 | Accept if durations spanning midnight are permitted |

When working with timestamps with offsets, compare absolute instants according to system rules. Two strings with different local times can still represent the same instant. If the product restricts minimum/maximum duration, add boundary checks for `end_at - start_at`.

### Step 4: Test conditional dependencies

For `contact_method`, do not test each enum value in isolation. Combine it with the contact fields:

| Test ID | contact_method | email | phone | Objective |
|---|---|---|---|---|
| REL-CM-01 | EMAIL | Valid | Absent | Valid combination |
| REL-CM-02 | EMAIL | Missing | Absent | Missing dependent field |
| REL-CM-03 | EMAIL | Invalid format | Absent | Invalid domain of dependent field |
| REL-CM-04 | SMS | Absent | Valid | Valid combination |
| REL-CM-05 | SMS | Absent | Missing | Missing dependent field |
| REL-CM-06 | SMS | Absent | Invalid format | Invalid domain of dependent field |
| REL-CM-07 | EMAIL | Valid | Present | Violates mutual exclusion rule in the example |
| REL-CM-08 | `FAX` | Absent | Absent | Out-of-domain enum value |

If the system allows storing multiple contact channels, replace REL-CM-07 with a case aligned to requirements, such as verifying the selected channel is still used as the primary channel.

### Step 5: Test interactions among multiple relationships

After each constraint has been tested individually, examine rules that may interact. For example, a single record could simultaneously have:

- `party_size` at the upper limit and `child_count` equal to `party_size`.
- `start_at` right on the boundary of operating hours and `end_at` crossing into the next day.
- `contact_method = SMS` while the phone number belongs to an unsupported region.

As the number of fields and values grows, total combinations can expand rapidly. It is not necessary to try every combination. Use decision tables for small logic rules, select combinations by risk, or use combinatorial techniques like pairwise when independence assumptions hold.

Pairwise attempts to ensure every pair of values across parameters appears at least once. It can reduce test counts for primarily two-factor interactions, but does not guarantee catching defects that only occur when three or more conditions combine. For conditional rules, constraints must be incorporated into combination generation to avoid producing meaningless or impossible data.

## 7. Describing Test Cases for Cross-Field Constraints

Test cases for data relationships should fully describe the record, constraint objective, and how results are observed.

Example testing that `child_count` must not exceed `party_size`:

| Attribute | Value |
|---|---|
| Test case ID | TC-REL-CH-004 |
| Objective | Reject child count greater than total party size |
| Traceability | REQ-BOOKING-CHILD-02, Constraint `0 ≤ child_count ≤ party_size` |
| Preconditions | Booking service is active; other required fields are valid |
| Data | `party_size = 2`, `child_count = 3` |
| Execution steps | Send booking creation request with the above data |
| Expected result | Request is rejected with child-count constraint error; no booking record is created |
| Evidence | HTTP status/body, business error code, and query confirming no new record |

Expected results should specify which layer rejects the request if that belongs to the contract: API validation, business service, or database constraint. Also verify that no side effects such as inventory holds or notifications occur before the request is rejected.

For a test verifying an arithmetic relationship, verify each input component, calculated result, rounding rule, and persisted value. For referential relationships, record the related record ID and its state before execution so the test is reproducible.

## 8. Tracing Data Models to Test Suites

Each constraint should have an identifier to link with requirements and test cases. For example:

| Constraint ID | Rule | Illustrative test cases | Required evidence |
|---|---|---|---|
| DM-01 | `1 ≤ party_size ≤ 12` | DM-PS-01 to DM-PS-05 | Validation result |
| REL-01 | `0 ≤ child_count ≤ party_size` | REL-CH-01 to REL-CH-05 | Response and record state |
| REL-02 | `start_at < end_at` | REL-DT-01 to REL-DT-04 | Timestamp comparison result |
| REL-03 | Contact channel determines required field | REL-CM-01 to REL-CM-08 | Error code or persisted data |

When a requirement changes—for example, increasing maximum guests from 12 to 16—the team can locate the exact data domain, boundary tests, and affected relationships. If a field changes from optional to mandatory, also review absent properties, `null`, empty strings, and existing-record update flows.

Do not merely record "tested valid/invalid data". Store specific values, rule version, environment, actual results, and evidence. This helps distinguish product defects from poorly constructed test data.

## 9. Common Mistakes When Modeling Data

- **Relying solely on technical types:** treating every string as valid because the API accepts string, even though business logic requires an enum or specific format.
- **Not specifying units:** using 1 to represent a currency unit, a percentage, or a kilogram without stating its meaning.
- **Confusing missing with empty:** ignoring differences among absent properties, `null`, empty strings, 0, and false.
- **Testing only single-field boundaries:** individual fields are valid on their own, yet their combination violates a rule.
- **Ignoring precision:** failing to test rounding, decimal places, or time resolution.
- **Creating overlapping invalid data:** a single test attempting to check a relationship also violates several other domains, making root cause hard to determine.
- **Assuming data is always independent:** applying pairwise or random combinations without considering dependent conditions.
- **Failing to verify side effects:** the request is rejected, yet the system still creates a record, reserves resources, or sends a notification.
- **Not clarifying unspecified rules:** inventing handling for boundary values or dependent fields and treating it as standard behavior.

## 10. Practical Workflow

When receiving a requirement with new data or forms, follow this sequence:

1. List the data fields and the business meaning of each field.
2. Record type, format, unit, precision, requiredness, default, and normalization rules.
3. Identify valid domains, invalid partitions, and lower/upper limits.
4. Document cross-field relationships explicitly: ordering, dependency, inclusion, exclusion, formulas, aggregations, and references.
5. Raise questions for unclear rules, especially handling of missing, null, empty, and exact-boundary values.
6. Create a valid baseline dataset, then vary each field individually to test its own domain.
7. Create data to test each relationship, keeping other conditions valid to isolate the target.
8. Add multi-field combinations via decision tables, risk, or pairwise when assumptions hold.
9. Record test cases, expected results, requirement links, and collectible evidence.
10. Update the model and tests when rules, data structures, or integration contracts change.

A good data model enables the team to answer three questions before running tests: **what is each field allowed to hold, how must fields coordinate, and what data proves the system complies with those rules?** When value domains and relationships are clearly described, the test suite gains more representative data, more concrete expected results, and easier-to-maintain traceability.
