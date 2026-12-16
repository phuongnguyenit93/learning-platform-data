# Handling Missing Values Without Losing the Root Cause

## Learning Objectives

In the **Implementation with Java** chapter of the **DATA_QUALITY** module, an empty value does not always carry the same meaning. A field may be **omitted**, explicitly sent as **JSON null**, a **blank string**, **not applicable** for the business type, **pending enrichment**, **masked for privacy**, or **unlookable because a service failed**. If all of these are collapsed into an empty string, a default value, or the same Java null, the pipeline can generate **false PASSes, false FAILs, broken remediation, and lost root-cause trails**.

This lesson belongs to the **DATA_QUALITY** service: assessing data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, combining profiling, rules/metrics, anomaly detection, defective-record handling, pipeline monitoring, and **Java/SQL** practice. Here we build a **typed result model with reason codes, provenance, and policy-driven decisions**, rather than using one `isMissing` flag for every case.

After this lesson, learners can:

1. Distinguish **missing property**, **explicit null**, **blank**, **invalid value**, **unknown/unverifiable**, and **not applicable**.
2. Explain why **Java null, `Optional.empty`, default values, and a single sentinel** are insufficient to express why data is missing.
3. Distinguish missing **field values**, missing **records**, and missing **scopes/partitions**; identify the limits of a field-level check.
4. Design a Java 17 model using **enums, records, sealed interfaces when appropriate**, check statuses, and **versioned reason codes**.
5. Distinguish **recorded source value** from **conclusion about the value**, never treating **redacted** data as proven empty at the source.
6. Use **`Map.containsKey`** before reading values to separate absent JSON properties from properties holding null.
7. Preserve **source snapshot, event ID, raw evidence reference, rule version, `evaluated_at`, and eligibility** when normalizing values.
8. Practice on a fixture of **12 orders**: **10 `HOME_DELIVERY` requiring an address** and **2 `STORE_PICKUP` not requiring an address**, producing **3 PASS, 3 FAIL_MISSING, 1 FAIL_INVALID, 3 UNKNOWN, 2 NOT_APPLICABLE**.
9. Compute **strict pass, confirmed missing, invalid, unknown, and decisive coverage** with proper denominators; avoid shrinking denominators when UNKNOWN reasons appear.
10. Build a **standalone Java 17 program** with assertions/golden oracles, error handling, replays, and correction snapshots; run supporting SQL for profiling/audit.
11. Design **quarantine, retries, security/PII, monitoring, expiry, and release gates** without overwriting history.

> **Principle:** **Not knowing what a value is** does not mean **proving the source lacked a value**. Root cause, evidence state, and applicability must be represented independently enough to select the right action and compute accurate quality metrics.

## 1. Seven States Commonly Collapsed into One Empty Bucket

### 1.1. Property Completely Absent — ABSENT_FIELD

Example payload:

~~~json
{"orderId":"D004","fulfillment":"HOME_DELIVERY"}
~~~

**There is no `deliveryAddress` key.** If the source contract requires an address for home delivery and the source is FINAL, this may be **confirmed missing information**. Still distinguish it from incomplete ingestion and unarrived records: one payload missing a field does not prove **the full order dataset** is complete.

### 1.2. Key Present with JSON Null — EXPLICIT_NULL

~~~json
{"orderId":"D005","fulfillment":"HOME_DELIVERY","deliveryAddress":null}
~~~

JSON null is **an explicit value token**, distinct from omitting the key. A system may define null as "user did not enter," "clear value" in PATCH, or "unknown"; rely on the **source/API contract** rather than assuming null always means absent.

### 1.3. String Present but Blank — BLANK_AFTER_TRIM

~~~json
{"orderId":"D006","fulfillment":"HOME_DELIVERY","deliveryAddress":"   "}
~~~

A blank string is a **value with representation**, not Java null. Under a required-nonblank rule, it **fails completeness**; it may also violate field **validity**. Store reason **BLANK_AFTER_TRIM** instead of converting everything to null before recording evidence.

### 1.4. Not Applicable — NOT_APPLICABLE

~~~json
{"orderId":"P011","fulfillment":"STORE_PICKUP"}
~~~

An in-store pickup order **does not require `deliveryAddress`** under the business contract. The right outcome is **NOT_APPLICABLE**, not "missing" or "PASS because address exists." The two pickup orders do not enter the denominator of **home-delivery address completeness**; they still remain in the denominators of other rules like uniqueness or `order_status`.

### 1.5. Value Not Yet Available — ENRICHMENT_PENDING

A `HOME_DELIVERY` order awaits address enrichment from a downstream workflow, currently **pending** and still within SLA. Lacking a value in the *current read* is factual, yet insufficient to conclude the final source lacked it.

Example metadata:

~~~json
{
  "orderId":"D007",
  "fulfillment":"HOME_DELIVERY",
  "deliveryAddressState":"ENRICHMENT_PENDING",
  "enrichmentJobId":"job-42"
}
~~~

This state typically requires **UNKNOWN/PENDING** as of the current check time, along with **deadline, job ID, and retry policy**. Once overdue, a new policy check can emit **TIMELINESS_FAIL / ENRICHMENT_TIMEOUT**; never rewrite the historical outcome as "missing from the start."

### 1.6. Masked by Privacy Policy — REDACTED_BY_POLICY

A consumer may only view **address-masked metadata** rather than raw addresses; the interface may return null or a mask. That **does not prove the original address is missing**. If the DQ pipeline lacks authorization for proper evidence, the verification result must be **UNKNOWN_PRIVACY_REDACTED** rather than auto-assigning `FAIL_MISSING`.

Even with a "redacted" flag, never assume the source address definitely has a valid value. Proven **source-present** evidence or a signed conclusion from a secure validator is a different matter. Separate **access state** from **original value**.

### 1.7. Failed Lookup or Wrong Data Type

**LOOKUP_UNAVAILABLE:** Reference service timed out; cannot conclude whether the reference value exists. This is a **dependency/system failure**, not a proven empty source value.

**WRONG_JSON_TYPE:** Field is present yet numeric while the contract requires a string, for example:

~~~json
{"orderId":"D010","fulfillment":"HOME_DELIVERY","deliveryAddress":1234}
~~~

This is **FAIL_INVALID**, not `CONFIRMED_MISSING`. Empty strings and numbers must not share the same reason bucket; their causes, owners, and fixes differ.

### 1.8. Key Decision Table

| Scenario | Key in Payload? | Content Inspectable? | Required-Address Rule Verdict | Reason |
|---|---|---|---|---|
| D001 structurally valid text | Yes | Yes | **PASS** | VALUE_VERIFIED |
| D004 key omitted | No | Sufficient omission evidence | **FAIL_MISSING** | KEY_ABSENT |
| D005 JSON null | Yes | Yes | **FAIL_MISSING** | EXPLICIT_JSON_NULL |
| D006 blank | Yes | Yes | **FAIL_MISSING** | BLANK_AFTER_TRIM |
| D007 enrichment pending | No in current read | Not yet | **UNKNOWN** | ENRICHMENT_PENDING |
| D008 privacy redacted | No in checker's read | Insufficient permissions/evidence | **UNKNOWN** | POLICY_REDACTED |
| D009 reference lookup unavailable | No in current read | Not yet | **UNKNOWN** | LOOKUP_UNAVAILABLE |
| D010 numeric field | Yes | Yes | **FAIL_INVALID** | WRONG_JSON_TYPE |
| P011 pickup, no address needed | No | Not needed | **NOT_APPLICABLE** | PICKUP_NO_ADDRESS_REQUIRED |

**The "key present" column refers only to the payload received by the checker**, not what upstream systems knew. When transforming formats, preserve **key presence / null value / out-of-band status** separately.

## 2. Types of "Missing" Belong to Different Grains

| Missing Level | Example | How to Detect |
|---|---|---|
| **Missing field value** | D005 missing address | Per-field presence/null/validity rule |
| **Missing logical record** | D005 absent from source snapshot | Expected ID manifest, anti-join |
| **Missing partition/window** | Missing day 21 or tenant B | Expected partition inventory, source watermark |
| **Missing reference/evidence** | Customer lookup not yet FINAL | Reference maturity, UNKNOWN |
| **Missing check execution** | Java validator crashed before writing result | Required-rule inventory, ERROR/NOT_RUN |
| **Not applicable** | P011 pickup | Conditional eligibility, exclude from field-rule denominator |

If you only loop over rows **already received**, you cannot detect **a completely missing order**. If you only `GROUP BY` arrived partitions, you cannot detect an empty or dropped partition; you need an **independent** manifest.

## 3. Result Model: Outcome, Reason, Evidence, and Scope

### 3.1. Do Not Collapse Everything into a Boolean

An API like:

~~~java
boolean isMissing(Object value) {
    return value == null
        || value.toString().isBlank();
}
~~~

does not know **whether the key was sent**, treats a numeric or masked value nearly identically to missing, can leak payloads via `toString`, **throws `NullPointerException` on careless calls**, mixes invalid-type checking with missingness, and cannot express `NOT_APPLICABLE`.

Replace it with independent fields:

~~~text
event_id              logical record identity
source_snapshot_id    source observation version
rule_id / version     check definition
applicable            only HOME_DELIVERY requires address
outcome               PASS / FAIL_MISSING / FAIL_INVALID / UNKNOWN / NOT_APPLICABLE
reason_code           KEY_ABSENT / EXPLICIT_JSON_NULL / ...
payload_key_present   whether key existed in payload received by checker
raw_token_type        ABSENT / NULL / STRING / NUMBER / ...
capture_state         CAPTURED / PENDING / REDACTED / LOOKUP_UNAVAILABLE
evidence_ref          pointer to access-controlled evidence
evaluated_at          evaluation timestamp/checkpoint
cutoff / source_final source deadline and maturity
~~~

Never store full addresses in logs or dashboards just to debug reasons. Addresses can be PII; prefer **masked token types, reasons, pseudonymous event IDs, secure evidence references, and tiered access control**.

### 3.2. Outcomes and Reasons Have Separate Roles

- **Outcome** answers: under the rule and current evidence, can we conclude PASS/FAIL/UNKNOWN/N/A?
- **Reason** answers: which phenomenon caused that state?
- **Raw/provenance** answers: which token and source version were observed, and where?
- **Governance decision** answers: given FAIL/UNKNOWN, should the product HOLD, BLOCK, or grant an exception under policy?
- **Remediation** answers: which source or team must fix, backfill data, or restore a service?

Never flip outcome to PASS just because a waiver exists. Waivers (if permitted) belong to the **decision layer**; they do not change the fact that the source was missing/invalid or unverifiable.

### 3.3. Action Table by Reason

| Reason | Group | Priority Action | Closure Condition |
|---|---|---|---|
| KEY_ABSENT | Confirmed source missing | Notify producer, check schema/contract | New source correction and revalidation |
| EXPLICIT_JSON_NULL | Explicit null | Verify source semantics, fix business flow | Valid value in new snapshot or contractual N/A |
| BLANK_AFTER_TRIM | Missing representation | Fix form/producer normalization | Nonblank value per rule |
| WRONG_JSON_TYPE | Invalid | Quarantine / producer schema fix | Valid type + domain check |
| ENRICHMENT_PENDING | Insufficient evidence | Retry/recheck per watermark | Final enrichment event / cutoff |
| POLICY_REDACTED | Insufficient permissions/evidence | Secure attestation, avoid broad raw exposure | Authoritative proof or policy UNKNOWN |
| LOOKUP_UNAVAILABLE | Dependency failure | Retry/backoff, circuit breaker | Reference version FINAL and recheck |
| PICKUP_NO_ADDRESS_REQUIRED | Not applicable | No action for address rule | Keep N/A, still run other rules |
| VALUE_VERIFIED | Passes minimum rule | Preserve lineage | Does not auto-imply accuracy PASS |

**`VALUE_VERIFIED` here only confirms the field is a nonblank string per the sample contract.** It **does not prove the address is real, deliverable, legal, or accurately geocoded**; deeper validity/accuracy checks require separate rules with their own references and provenance.

### 3.4. From Raw to Result Is a Versioned Transformation

~~~mermaid
flowchart TD
    A["Source snapshot + expected ID manifest"] --> B{"Record has enough metadata and source maturity?"}
    B -->|Not yet| C["PENDING/UNKNOWN + reason"]
    B -->|Yes| D{"Rule applies?"}
    D -->|No| E["NOT_APPLICABLE + policy reason"]
    D -->|Yes| F{"State metadata: pending/redacted/lookup error?"}
    F -->|Yes| G["UNKNOWN + source signal"]
    F -->|No| H{"Key present?"}
    H -->|No| I["FAIL_MISSING KEY_ABSENT"]
    H -->|Yes| J{"Token?"}
    J -->|null| K["FAIL_MISSING EXPLICIT_NULL"]
    J -->|blank string| L["FAIL_MISSING BLANK"]
    J -->|wrong type| M["FAIL_INVALID WRONG_TYPE"]
    J -->|nonblank string| N["PASS rule field"]
    C --> O["Reason-coded evidence + audit"]
    E --> O
    G --> O
    I --> O
    K --> O
    L --> O
    M --> O
    N --> O
    O --> P["DQ metrics / gate / remedy"]
~~~

In production, **state metadata must never overwrite a valid present field**. If metadata claims "pending" while the payload already contains an address, report **SIGNAL_FIELD_CONFLICT / INVALID_EVIDENCE** and investigate schema/replay ordering instead of picking one side arbitrarily and losing the cause.

## 4. Fixture: 12 Orders with Diverse Missing Reasons

### 4.1. Data Contract and Scope

~~~text
service                DATA_QUALITY
product                shipping_order_quality
source_snapshot         SHIP-S1
source_final            true
expected_logical_ids    D001...D010, P011, P012
total_orders            12
required_address_scope  HOME_DELIVERY (10 orders)
excluded_address_scope  STORE_PICKUP (2 orders)
field                   deliveryAddress
required_rule           DELIVERY_ADDRESS_NONBLANK_V1
minimum_validation      JSON string, nonblank after strip
evaluation_as_of        2026-11-20T12:30:00Z
cutoff_policy           check source-final + metadata maturity
currency                not relevant for address rule
~~~

Home delivery requires a nonblank address string under the demo contract; store pickup **does not require a delivery address**. Never inject fake strings like "N/A" or "UNKNOWN" into the address field just to pass checks.

### 4.2. Records and Known Reasons

| ID | Fulfillment Type | Observed Raw / State | Outcome | Reason |
|---|---|---|---|---|
| D001 | HOME | text `"12 Example Street"` | PASS | VALUE_VERIFIED |
| D002 | HOME | text `"5 Demo Avenue"` | PASS | VALUE_VERIFIED |
| D003 | HOME | text `"8 Sample Lane"` | PASS | VALUE_VERIFIED |
| D004 | HOME | key omitted, CAPTURED | FAIL_MISSING | KEY_ABSENT |
| D005 | HOME | key has JSON null, CAPTURED | FAIL_MISSING | EXPLICIT_JSON_NULL |
| D006 | HOME | three-spaces string, CAPTURED | FAIL_MISSING | BLANK_AFTER_TRIM |
| D007 | HOME | ENRICHMENT_PENDING | UNKNOWN | ENRICHMENT_PENDING |
| D008 | HOME | REDACTED_BY_POLICY | UNKNOWN | POLICY_REDACTED |
| D009 | HOME | LOOKUP_UNAVAILABLE | UNKNOWN | LOOKUP_UNAVAILABLE |
| D010 | HOME | numeric token 1234, CAPTURED | FAIL_INVALID | WRONG_JSON_TYPE |
| P011 | PICKUP | No address required | NOT_APPLICABLE | PICKUP_NO_ADDRESS_REQUIRED |
| P012 | PICKUP | No address required | NOT_APPLICABLE | PICKUP_NO_ADDRESS_REQUIRED |

The source contains **12 unique logical IDs**. Missing an address **does not remove that record from the population**. D004, D005, and D006 share `FAIL_MISSING` yet **do not share the same root phenomenon**. D007, D008, and D009 are all UNKNOWN yet must not be lumped into `"NULL_UNKNOWN"`, losing recovery details.

### 4.3. Independent Expected Summary Table

| Metric | Numerator/Denominator or Count | Interpretation |
|---|---:|---|
| Source logical ID coverage | **12/12** | All records in manifest present |
| Required-address eligible records | **10** | `HOME_DELIVERY` only |
| Rule PASS | **3/10** | 3 nonblank address strings |
| Confirmed missing | **3/10** | Absent, null, blank |
| Invalid type | **1/10** | D010 has field but not a string |
| UNKNOWN / unverifiable | **3/10** | Pending, redacted, lookup unavailable |
| NOT_APPLICABLE | **2** | P011, P012 excluded from denominator of 10 |
| Decisive evidence coverage | **7/10** | PASS + confirmed FAIL = 3+3+1 |
| Verified-only pass ratio | **3/7** | Only records with decided PASS/FAIL |
| Strict rule pass coverage | **3/10 = 30%** | Keeps UNKNOWN inside denominator |
| Confirmed missing rate | **3/10 = 30%** | Excludes invalid/unknown/N/A |
| Invalid rate | **1/10 = 10%** | Wrong-type token present |
| Unverified rate | **3/10 = 30%** | Insufficient evidence |

Total **3+3+1+3 = 10** across the eligible population; plus 2 `NOT_APPLICABLE` equals 12 source records. **3/7 ≈ 42.86%** is the *verified-only pass rate*; never label it "42.86% address completeness" when the standard contract metric is 3/10.

### 4.4. Root Cause and Denominator Pitfall

Suppose code simply runs **`filter(address != null)`**: it drops D004/D005, keeps blank D006, breaks on numeric D010, and loses all distinction between D007–D009 and D004 when out-of-band states are discarded.

If you then compute PASS rate on the remaining rows, the denominator shrinks independently of business eligibility, making quality metrics **incomparable over time**. Determine **eligibility independently of the checked value**, then keep every outcome with its reason.

### 4.5. Snapshot Corrections Must Not Rewrite the Past

After the producer supplies D004's address, create **`SHIP-S2`** rather than silently updating `SHIP-S1`. With the same 12 business IDs and rule version:

| Snapshot | PASS | FAIL_MISSING | FAIL_INVALID | UNKNOWN | NOT_APPLICABLE |
|---|---:|---:|---:|---:|---:|
| **SHIP-S1** | 3 | 3 | 1 | 3 | 2 |
| **SHIP-S2** | 4 | 2 | 1 | 3 | 2 |

`SHIP-S1` still records **D004 KEY_ABSENT** per what was known at evaluation time. `SHIP-S2` records **D004 VALUE_VERIFIED**, with correction provenance/supersession links. Both snapshots still contain UNKNOWN D007–D009 and therefore cannot automatically publish **PASS** for the whole data product.


## 5. Java 17: Typed Model Without Losing Root Causes

Below is a **standalone Java 17** program using no external libraries. It stores **raw payloads as a `Map`**, yet **never relies on `Map.get` alone** because null values and absent keys both return null. Verdicts use a **sealed interface**; each subtype permits only matching reasons, rather than an unconstrained status/reason string pair.

**Practice instructions:** Combine the three Java code blocks in sections **5.1, 5.2, and 5.3** in exact order into **one file `MissingReasonPreservingInspector.java`**. Section 5.1 opens the class, section 5.2 adds methods, and section 5.3 adds `main` and closes the class. Do not duplicate closing braces.

### 5.1. Raw Model and Sealed Result Types

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public final class MissingReasonPreservingInspector {

    enum Fulfillment {
        HOME_DELIVERY, STORE_PICKUP
    }

    enum CaptureState {
        CAPTURED,
        ENRICHMENT_PENDING,
        REDACTED_BY_POLICY,
        LOOKUP_UNAVAILABLE
    }

    enum Outcome {
        PASS,
        FAIL_MISSING,
        FAIL_INVALID,
        UNKNOWN,
        NOT_APPLICABLE
    }

    enum MissingReason {
        KEY_ABSENT,
        EXPLICIT_JSON_NULL,
        BLANK_AFTER_TRIM
    }

    enum InvalidReason {
        WRONG_JSON_TYPE,
        SIGNAL_FIELD_CONFLICT
    }

    enum UnknownReason {
        ENRICHMENT_PENDING,
        POLICY_REDACTED,
        LOOKUP_UNAVAILABLE
    }

    // Java 17 sealed hierarchy forces callers to handle
    // distinct outcome categories explicitly.
    sealed interface FieldResult permits
            Verified, ConfirmedMissing, InvalidValue,
            Unverifiable, NotApplicable {}

    record Verified()
            implements FieldResult {}

    record ConfirmedMissing(MissingReason reason)
            implements FieldResult {}

    record InvalidValue(InvalidReason reason)
            implements FieldResult {}

    record Unverifiable(UnknownReason reason)
            implements FieldResult {}

    record NotApplicable()
            implements FieldResult {}

    record RawOrder(
        String orderId,
        Fulfillment fulfillment,
        CaptureState captureState,
        Map<String,Object> payload,
        String evidenceRef
    ) {
        RawOrder {
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(fulfillment);
            Objects.requireNonNull(captureState);
            Objects.requireNonNull(payload);
            Objects.requireNonNull(evidenceRef);
            // Map.copyOf DOES NOT accept JSON null.
            // UnmodifiableMap over LinkedHashMap keeps null
            // while preventing caller mutation after construction.
            payload = Collections.unmodifiableMap(
                new LinkedHashMap<>(payload));
        }
    }

    record Snapshot(
        String snapshotId,
        boolean sourceFinal,
        Instant evaluatedAt,
        List<RawOrder> orders
    ) {
        Snapshot {
            Objects.requireNonNull(snapshotId);
            Objects.requireNonNull(evaluatedAt);
            orders = List.copyOf(orders);
        }
    }

    record Finding(
        String orderId,
        Fulfillment fulfillment,
        FieldResult result,
        boolean payloadKeyPresent,
        String rawTokenType,
        String sourceSnapshotId,
        String ruleVersion,
        Instant evaluatedAt,
        String evidenceRef
    ) {
        Outcome outcome() {
            return outcomeOf(result);
        }

        String reasonCode() {
            return reasonOf(result);
        }
    }

    record Metrics(
        int sourceRows,
        int eligibleRequired,
        int passed,
        int confirmedMissing,
        int invalid,
        int unknown,
        int notApplicable,
        Map<String,Long> reasonCounts
    ) {
        int decisive() {
            return passed + confirmedMissing + invalid;
        }

        int failures() {
            return confirmedMissing + invalid;
        }
    }

    record Expected(
        Outcome outcome,
        String reasonCode
    ) {}

    static final String ADDRESS_RULE_VERSION =
        "DELIVERY_ADDRESS_NONBLANK_V1";

    static final Instant S1_EVALUATED_AT =
        Instant.parse("2026-11-20T12:30:00Z");

    static final Instant S2_EVALUATED_AT =
        Instant.parse("2026-11-20T13:00:00Z");

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static Outcome outcomeOf(FieldResult result) {
        if (result instanceof Verified) {
            return Outcome.PASS;
        }
        if (result instanceof ConfirmedMissing) {
            return Outcome.FAIL_MISSING;
        }
        if (result instanceof InvalidValue) {
            return Outcome.FAIL_INVALID;
        }
        if (result instanceof Unverifiable) {
            return Outcome.UNKNOWN;
        }
        if (result instanceof NotApplicable) {
            return Outcome.NOT_APPLICABLE;
        }
        throw new IllegalStateException(
            "Unsupported FieldResult subtype");
    }

    static String reasonOf(FieldResult result) {
        if (result instanceof Verified) {
            return "VALUE_VERIFIED";
        }
        if (result instanceof ConfirmedMissing x) {
            return x.reason().name();
        }
        if (result instanceof InvalidValue x) {
            return x.reason().name();
        }
        if (result instanceof Unverifiable x) {
            return x.reason().name();
        }
        if (result instanceof NotApplicable) {
            return "PICKUP_NO_ADDRESS_REQUIRED";
        }
        throw new IllegalStateException(
            "Unsupported FieldResult subtype");
    }

    static String tokenType(
            boolean keyPresent,
            Object raw) {
        if (!keyPresent) {
            return "ABSENT";
        }
        if (raw == null) {
            return "NULL";
        }
        if (raw instanceof String) {
            return "STRING";
        }
        if (raw instanceof Number) {
            return "NUMBER";
        }
        if (raw instanceof Boolean) {
            return "BOOLEAN";
        }
        return "OTHER";
    }

    static RawOrder raw(
            String snapshotId,
            String orderId,
            Fulfillment fulfillment,
            CaptureState state,
            boolean addressKeyPresent,
            Object addressValue) {
        Map<String,Object> fields =
            new LinkedHashMap<>();
        if (addressKeyPresent) {
            fields.put("deliveryAddress",addressValue);
        }
        return new RawOrder(
            orderId,fulfillment,state,fields,
            "evidence://fixture/" + snapshotId + "/"
                + orderId);
    }

    static FieldResult classifyField(RawOrder row) {
        boolean hasKey =
            row.payload().containsKey("deliveryAddress");

        // Applicability is derived from fulfillment,
        // NOT from presence/absence of address.
        if (row.fulfillment() == Fulfillment.STORE_PICKUP) {
            return new NotApplicable();
        }

        // Out-of-band state differs semantically from raw null.
        if (row.captureState() != CaptureState.CAPTURED) {
            // Do not blindly trust one side if status and payload
            // conflict; this is invalid evidence.
            if (hasKey) {
                return new InvalidValue(
                    InvalidReason.SIGNAL_FIELD_CONFLICT);
            }

            return switch (row.captureState()) {
                case ENRICHMENT_PENDING ->
                    new Unverifiable(
                        UnknownReason.ENRICHMENT_PENDING);
                case REDACTED_BY_POLICY ->
                    new Unverifiable(
                        UnknownReason.POLICY_REDACTED);
                case LOOKUP_UNAVAILABLE ->
                    new Unverifiable(
                        UnknownReason.LOOKUP_UNAVAILABLE);
                case CAPTURED ->
                    throw new IllegalStateException(
                        "Unexpected CAPTURED state");
            };
        }

        if (!hasKey) {
            return new ConfirmedMissing(
                MissingReason.KEY_ABSENT);
        }

        // Map.get is called only after containsKey.
        Object value = row.payload().get(
            "deliveryAddress");

        if (value == null) {
            return new ConfirmedMissing(
                MissingReason.EXPLICIT_JSON_NULL);
        }

        if (!(value instanceof String stringValue)) {
            return new InvalidValue(
                InvalidReason.WRONG_JSON_TYPE);
        }

        if (stringValue.strip().isEmpty()) {
            return new ConfirmedMissing(
                MissingReason.BLANK_AFTER_TRIM);
        }

        // Only verifies nonblank string per rule v1.
        // Does not verify address existence / deliverability.
        return new Verified();
    }

    static Finding evaluate(
            Snapshot snapshot,
            RawOrder row) {
        boolean hasKey =
            row.payload().containsKey("deliveryAddress");
        Object rawValue = hasKey
            ? row.payload().get("deliveryAddress")
            : null;

        return new Finding(
            row.orderId(),
            row.fulfillment(),
            classifyField(row),
            hasKey,
            tokenType(hasKey,rawValue),
            snapshot.snapshotId(),
            ADDRESS_RULE_VERSION,
            snapshot.evaluatedAt(),
            row.evidenceRef());
    }

    static List<Finding> evaluateSnapshot(
            Snapshot snapshot) {
        List<Finding> result = new ArrayList<>();
        for (RawOrder row : snapshot.orders()) {
            result.add(evaluate(snapshot,row));
        }
        return List.copyOf(result);
    }
~~~

**Note:** An `UnmodifiableMap` wrapping a `LinkedHashMap` preserves a key with a `null` value; `Map.copyOf` and `Map.of` **reject nulls**. Retaining `null` at the boundary is intentional to separate **EXPLICIT_JSON_NULL** from **KEY_ABSENT**. In production, nested mutable values need deep copies or immutable JSON ASTs; this example uses only primitives/strings.

Never log the entire `RawOrder`/payload directly since it can hold real addresses. `evaluate` records **token type and evidence reference**, never verbatim addresses inside `Finding`.

### 5.2. Metrics, Manifest, Gate, and Golden Oracle

~~~java
    static Metrics summarize(List<Finding> findings) {
        int passed=0, missing=0, invalid=0;
        int unknown=0, notApplicable=0, required=0;
        Map<String,Long> reasons = new TreeMap<>();

        for (Finding finding : findings) {
            reasons.merge(
                finding.reasonCode(),1L,Long::sum);

            if (finding.fulfillment()
                    == Fulfillment.HOME_DELIVERY) {
                required++;
                check(
                    finding.outcome()
                        != Outcome.NOT_APPLICABLE,
                    "Home delivery cannot be N/A");
            } else {
                check(
                    finding.outcome()
                        == Outcome.NOT_APPLICABLE,
                    "Pickup should be N/A for this rule");
            }

            switch (finding.outcome()) {
                case PASS -> passed++;
                case FAIL_MISSING -> missing++;
                case FAIL_INVALID -> invalid++;
                case UNKNOWN -> unknown++;
                case NOT_APPLICABLE -> notApplicable++;
            }
        }

        check(
            required == passed + missing + invalid
                + unknown,
            "Eligible denominator conservation");
        check(
            findings.size() == required + notApplicable,
            "All findings accounted for");

        return new Metrics(
            findings.size(),required,passed,
            missing,invalid,unknown,notApplicable,
            Map.copyOf(reasons));
    }

    static Set<String> expectedOrderIds() {
        // Manifest is a fixture declared independently of raw.
        return Set.of(
            "D001","D002","D003","D004","D005",
            "D006","D007","D008","D009","D010",
            "P011","P012");
    }

    static boolean manifestMatches(
            Snapshot snapshot,
            Set<String> expected) {
        Set<String> found = new HashSet<>();
        for (RawOrder row : snapshot.orders()) {
            if (!found.add(row.orderId())) {
                return false; // Duplicate logical ID.
            }
        }
        return found.equals(expected)
            && snapshot.orders().size() == expected.size();
    }

    static String releaseGate(
            Snapshot snapshot,
            List<Finding> findings,
            Set<String> expected) {

        if (!snapshot.sourceFinal()) {
            return "HOLD_SOURCE_NOT_FINAL";
        }

        if (!manifestMatches(snapshot,expected)
                || findings.size() != snapshot.orders().size()) {
            return "BLOCKED_POPULATION";
        }

        for (Finding f : findings) {
            if (!f.sourceSnapshotId().equals(
                    snapshot.snapshotId())
                    || !f.ruleVersion().equals(
                        ADDRESS_RULE_VERSION)
                    || !f.evaluatedAt().equals(
                        snapshot.evaluatedAt())) {
                return "BLOCKED_EVIDENCE_LINEAGE";
            }
        }

        Metrics m = summarize(findings);

        if (m.failures() > 0 && m.unknown() > 0) {
            return "BLOCKED_DQ_AND_UNVERIFIED";
        }
        if (m.failures() > 0) {
            return "BLOCKED_DQ";
        }
        if (m.unknown() > 0) {
            return "HOLD_UNVERIFIED";
        }
        return "PASS_ADDRESS_RULE";
    }

    static Map<String,Expected> goldenS1() {
        // Do not call evaluator to construct expected oracle.
        return Map.ofEntries(
            Map.entry("D001",new Expected(
                Outcome.PASS,"VALUE_VERIFIED")),
            Map.entry("D002",new Expected(
                Outcome.PASS,"VALUE_VERIFIED")),
            Map.entry("D003",new Expected(
                Outcome.PASS,"VALUE_VERIFIED")),
            Map.entry("D004",new Expected(
                Outcome.FAIL_MISSING,"KEY_ABSENT")),
            Map.entry("D005",new Expected(
                Outcome.FAIL_MISSING,"EXPLICIT_JSON_NULL")),
            Map.entry("D006",new Expected(
                Outcome.FAIL_MISSING,"BLANK_AFTER_TRIM")),
            Map.entry("D007",new Expected(
                Outcome.UNKNOWN,"ENRICHMENT_PENDING")),
            Map.entry("D008",new Expected(
                Outcome.UNKNOWN,"POLICY_REDACTED")),
            Map.entry("D009",new Expected(
                Outcome.UNKNOWN,"LOOKUP_UNAVAILABLE")),
            Map.entry("D010",new Expected(
                Outcome.FAIL_INVALID,"WRONG_JSON_TYPE")),
            Map.entry("P011",new Expected(
                Outcome.NOT_APPLICABLE,
                "PICKUP_NO_ADDRESS_REQUIRED")),
            Map.entry("P012",new Expected(
                Outcome.NOT_APPLICABLE,
                "PICKUP_NO_ADDRESS_REQUIRED"))
        );
    }

    static Map<String,Finding> byId(
            List<Finding> findings) {
        Map<String,Finding> result = new HashMap<>();
        for (Finding f : findings) {
            check(
                result.put(f.orderId(),f)==null,
                "Duplicate finding " + f.orderId());
        }
        return Map.copyOf(result);
    }

    static void verifyGolden(
            List<Finding> findings,
            Map<String,Expected> oracle) {
        Map<String,Finding> actual = byId(findings);
        check(
            actual.keySet().equals(oracle.keySet()),
            "Golden ID set mismatch");
        for (Map.Entry<String,Expected> entry
                : oracle.entrySet()) {
            Finding f = actual.get(entry.getKey());
            Expected e = entry.getValue();

            check(
                f.outcome()==e.outcome()
                && f.reasonCode().equals(e.reasonCode()),
                "Golden mismatch for " + entry.getKey());
        }
    }
~~~

**The illustrative release policy is fail-closed:** even when checking a single address rule, the source must be FINAL, manifest must match, and evidence versions must match; both FAIL and UNKNOWN block PASS. In production, releasing the entire data product must also check **other DATA_QUALITY rules** and separate governance workflows.

Metrics preserve **full `reasonCounts`**, while avoiding publishing zero-denominator ratios such as `0/0=0%`. If `required=0` (all `STORE_PICKUP`), the rule is **NOT_APPLICABLE across the entire population**, not "100% address completeness"; dashboards must display N/A or undefined per contract.


### 5.3. Fixture, Verification, and Snapshot Correction

~~~java
    static Snapshot originalS1() {
        List<RawOrder> rows = List.of(
            raw("SHIP-S1","D001",
                Fulfillment.HOME_DELIVERY,
                CaptureState.CAPTURED,
                true,"12 Example Street"),

            raw("SHIP-S1","D002",
                Fulfillment.HOME_DELIVERY,
                CaptureState.CAPTURED,
                true,"5 Demo Avenue"),

            raw("SHIP-S1","D003",
                Fulfillment.HOME_DELIVERY,
                CaptureState.CAPTURED,
                true,"8 Sample Lane"),

            raw("SHIP-S1","D004",
                Fulfillment.HOME_DELIVERY,
                CaptureState.CAPTURED,
                false,null),

            raw("SHIP-S1","D005",
                Fulfillment.HOME_DELIVERY,
                CaptureState.CAPTURED,
                true,null),

            raw("SHIP-S1","D006",
                Fulfillment.HOME_DELIVERY,
                CaptureState.CAPTURED,
                true,"   "),

            raw("SHIP-S1","D007",
                Fulfillment.HOME_DELIVERY,
                CaptureState.ENRICHMENT_PENDING,
                false,null),

            raw("SHIP-S1","D008",
                Fulfillment.HOME_DELIVERY,
                CaptureState.REDACTED_BY_POLICY,
                false,null),

            raw("SHIP-S1","D009",
                Fulfillment.HOME_DELIVERY,
                CaptureState.LOOKUP_UNAVAILABLE,
                false,null),

            raw("SHIP-S1","D010",
                Fulfillment.HOME_DELIVERY,
                CaptureState.CAPTURED,
                true,Integer.valueOf(1234)),

            raw("SHIP-S1","P011",
                Fulfillment.STORE_PICKUP,
                CaptureState.CAPTURED,
                false,null),

            raw("SHIP-S1","P012",
                Fulfillment.STORE_PICKUP,
                CaptureState.CAPTURED,
                false,null)
        );
        return new Snapshot(
            "SHIP-S1",true,S1_EVALUATED_AT,rows);
    }

    static Snapshot correctedS2(Snapshot original) {
        List<RawOrder> corrected = new ArrayList<>();
        for (RawOrder row : original.orders()) {
            boolean present = row.payload().containsKey(
                "deliveryAddress");
            Object rawValue = present
                ? row.payload().get("deliveryAddress")
                : null;
            CaptureState state = row.captureState();

            if (row.orderId().equals("D004")) {
                // Correction produces a new version.
                present = true;
                rawValue = "9 Corrected Street";
                state = CaptureState.CAPTURED;
            }

            corrected.add(raw(
                "SHIP-S2",
                row.orderId(),row.fulfillment(),
                state,present,rawValue));
        }
        return new Snapshot(
            "SHIP-S2",true,S2_EVALUATED_AT,corrected);
    }

    static void checkMetrics(
            Metrics actual,
            int pass,
            int missing,
            int invalid,
            int unknown,
            int skipped) {
        check(actual.sourceRows()==12,
            "Source rows must remain 12");
        check(actual.eligibleRequired()==10,
            "Required delivery orders must remain 10");
        check(actual.passed()==pass,
            "PASS count");
        check(actual.confirmedMissing()==missing,
            "Confirmed missing count");
        check(actual.invalid()==invalid,
            "Invalid count");
        check(actual.unknown()==unknown,
            "Unknown count");
        check(actual.notApplicable()==skipped,
            "N/A count");
        check(actual.decisive()
                == pass+missing+invalid,
            "Decisive coverage invariant");
    }

    public static void main(String[] args) {
        Set<String> manifest = expectedOrderIds();

        Snapshot s1 = originalS1();
        check(manifestMatches(s1,manifest),
            "Source S1 matches 12 expected IDs");

        List<Finding> first = evaluateSnapshot(s1);
        verifyGolden(first,goldenS1());

        Metrics m1 = summarize(first);
        checkMetrics(m1,3,3,1,3,2);
        check(m1.decisive()==7,
            "7/10 decisive evidence");
        check(m1.failures()==4,
            "Four confirmed failures among required");

        Map<String,Finding> f1 = byId(first);

        // Distinguish absent key vs. key with null value:
        check(
            !f1.get("D004").payloadKeyPresent()
              && f1.get("D004").rawTokenType()
                  .equals("ABSENT"),
            "D004 raw key absent");

        check(
            f1.get("D005").payloadKeyPresent()
              && f1.get("D005").rawTokenType()
                  .equals("NULL"),
            "D005 explicit JSON null");

        check(
            f1.get("D006").payloadKeyPresent()
              && f1.get("D006").rawTokenType()
                  .equals("STRING"),
            "D006 blank string retained as token");

        check(
            f1.get("D010").payloadKeyPresent()
              && f1.get("D010").rawTokenType()
                  .equals("NUMBER")
              && f1.get("D010").outcome()
                  == Outcome.FAIL_INVALID,
            "D010 wrong type, not missing");

        // UNKNOWN is not turned into FAIL_MISSING:
        for (String id : List.of("D007","D008","D009")) {
            check(
                f1.get(id).outcome()==Outcome.UNKNOWN,
                "Unknown reason preserved for " + id);
        }

        check(
            m1.reasonCounts().get("KEY_ABSENT")==1L
              && m1.reasonCounts().get(
                  "EXPLICIT_JSON_NULL")==1L
              && m1.reasonCounts().get(
                  "BLANK_AFTER_TRIM")==1L
              && m1.reasonCounts().get(
                  "ENRICHMENT_PENDING")==1L
              && m1.reasonCounts().get(
                  "POLICY_REDACTED")==1L
              && m1.reasonCounts().get(
                  "LOOKUP_UNAVAILABLE")==1L
              && m1.reasonCounts().get(
                  "WRONG_JSON_TYPE")==1L,
            "All distinct reason buckets retained");

        String gate1=releaseGate(s1,first,manifest);
        check(
            gate1.equals("BLOCKED_DQ_AND_UNVERIFIED"),
            "S1 has confirmed failures and unknowns");

        // Mutation: redaction is not explicit source JSON null.
        check(
            !f1.get("D008").reasonCode()
                .equals(f1.get("D005").reasonCode()),
            "Privacy masking is not explicit null");

        // Mutation: PENDING state conflicts with field having a value.
        RawOrder conflicting = raw(
            "SHIP-S1","TEST-CONFLICT",
            Fulfillment.HOME_DELIVERY,
            CaptureState.ENRICHMENT_PENDING,
            true,"12 Example Street");
        Finding conflict = evaluate(s1,conflicting);
        check(
            conflict.outcome()==Outcome.FAIL_INVALID
              && conflict.reasonCode().equals(
                  "SIGNAL_FIELD_CONFLICT"),
            "Contradictory metadata must be detected");

        // Mutation: drop one record from source.
        List<RawOrder> missingEvent =
            new ArrayList<>(s1.orders());
        missingEvent.removeIf(
            row -> row.orderId().equals("D006"));
        Snapshot incomplete = new Snapshot(
            "SHIP-S1",true,
            S1_EVALUATED_AT,missingEvent);

        check(
            !manifestMatches(incomplete,manifest),
            "Manifest must reject dropped D006");
        check(
            releaseGate(incomplete,
                evaluateSnapshot(incomplete),manifest)
                .equals("BLOCKED_POPULATION"),
            "Population loss must block release");

        // Mutation: duplicate accepted logical event.
        List<RawOrder> duplicated =
            new ArrayList<>(s1.orders());
        duplicated.add(s1.orders().get(0));
        Snapshot doubleReceived = new Snapshot(
            "SHIP-S1",true,
            S1_EVALUATED_AT,duplicated);
        check(
            !manifestMatches(doubleReceived,manifest),
            "Duplicate D001 must fail logical ID manifest");

        // Non-FINAL source cannot PASS.
        Snapshot notFinal = new Snapshot(
            "SHIP-S1",false,
            S1_EVALUATED_AT,s1.orders());
        check(
            releaseGate(
                notFinal,evaluateSnapshot(notFinal),manifest)
                .equals("HOLD_SOURCE_NOT_FINAL"),
            "Unfinalized source must not become PASS");

        // Create correction snapshot without mutating SHIP-S1.
        Snapshot s2=correctedS2(s1);
        check(manifestMatches(s2,manifest),
            "Correction preserves business ID set");

        List<Finding> second=evaluateSnapshot(s2);
        Metrics m2=summarize(second);
        checkMetrics(m2,4,2,1,3,2);

        Map<String,Expected> goldenS2 =
            new HashMap<>(goldenS1());
        goldenS2.put("D004",
            new Expected(Outcome.PASS,"VALUE_VERIFIED"));
        verifyGolden(second,Map.copyOf(goldenS2));

        check(
            byId(first).get("D004").reasonCode()
                .equals("KEY_ABSENT"),
            "Historical S1 reason immutable");
        check(
            byId(second).get("D004").reasonCode()
                .equals("VALUE_VERIFIED"),
            "New S2 correction visible");

        String gate2=releaseGate(s2,second,manifest);
        check(
            gate2.equals("BLOCKED_DQ_AND_UNVERIFIED"),
            "Correction is not full quality PASS");

        // Print only metadata/metrics, never addresses.
        System.out.println(
            "SOURCE=SHIP-S1 12_LOGICAL_ORDERS");
        System.out.println(
            "REQUIRED=10 NOT_APPLICABLE=2");
        System.out.println(
            "S1=3_PASS_3_FAIL_MISSING_1_FAIL_INVALID"
                + "_3_UNKNOWN_2_NOT_APPLICABLE");
        System.out.println(
            "S1_STRICT_PASS=3/10"
                + " DECISIVE=7/10"
                + " VERIFIED_ONLY=3/7");
        System.out.println("S1_GATE=" + gate1);
        System.out.println(
            "S2=4_PASS_2_FAIL_MISSING_1_FAIL_INVALID"
                + "_3_UNKNOWN_2_NOT_APPLICABLE");
        System.out.println("S2_GATE=" + gate2);
        System.out.println(
            "D004_HISTORY=S1_KEY_ABSENT_TO_S2_VERIFIED");
        System.out.println(
            "MUTATIONS=CONFLICT_MISSING_DUPLICATE"
                + "_NOT_FINAL_DETECTED");
        System.out.println(
            "GOLDEN_ORACLE=12_IDS_MATCHED");
    }
}
~~~

### 5.4. Expected Output on the Fixture

~~~text
SOURCE=SHIP-S1 12_LOGICAL_ORDERS
REQUIRED=10 NOT_APPLICABLE=2
S1=3_PASS_3_FAIL_MISSING_1_FAIL_INVALID_3_UNKNOWN_2_NOT_APPLICABLE
S1_STRICT_PASS=3/10 DECISIVE=7/10 VERIFIED_ONLY=3/7
S1_GATE=BLOCKED_DQ_AND_UNVERIFIED
S2=4_PASS_2_FAIL_MISSING_1_FAIL_INVALID_3_UNKNOWN_2_NOT_APPLICABLE
S2_GATE=BLOCKED_DQ_AND_UNVERIFIED
D004_HISTORY=S1_KEY_ABSENT_TO_S2_VERIFIED
MUTATIONS=CONFLICT_MISSING_DUPLICATE_NOT_FINAL_DETECTED
GOLDEN_ORACLE=12_IDS_MATCHED
~~~

This is the **expected output of the reference program, not an actual execution log**. All payloads in the example are synthetic; production requires real parsers/connectors, secure evidence storage, identity/authentication, and persistence.

### 5.5. Why Do Sealed Interfaces Reduce Confusion?

- **`ConfirmedMissing`** only accepts `MissingReason`: `KEY_ABSENT`, `EXPLICIT_JSON_NULL`, `BLANK_AFTER_TRIM`.
- **`InvalidValue`** only accepts `InvalidReason`: `WRONG_JSON_TYPE`, `SIGNAL_FIELD_CONFLICT`.
- **`Unverifiable`** only accepts `UnknownReason`: `ENRICHMENT_PENDING`, `POLICY_REDACTED`, `LOOKUP_UNAVAILABLE`.
- **`Verified`** and **`NotApplicable`** cannot carry reasons from the wrong category.
- When adding a new reason, you must explicitly choose its policy, retry handling, and metric bucket.

Java 17 supports `record`, `sealed interface`, and pattern matching via `instanceof` at production stability without enabling preview features. In large systems, use typed DTOs/value objects rather than `Map<String,Object>` across every layer; still, **the boundary parser must distinguish omitted fields from explicit nulls**.


## 6. Java/API Mistakes That Erase Root Causes

### 6.1. `Map.get` Does Not Distinguish Omitted from JSON Null

~~~java
Map<String,Object> omitted = Map.of();

Map<String,Object> explicitNull =
    new java.util.HashMap<>();
explicitNull.put("deliveryAddress",null);

System.out.println(
    omitted.get("deliveryAddress")==null);          // true
System.out.println(
    explicitNull.get("deliveryAddress")==null);      // true

System.out.println(
    omitted.containsKey("deliveryAddress"));        // false
System.out.println(
    explicitNull.containsKey("deliveryAddress"));    // true
~~~

**Both `Map.get` calls return the same value, yet source semantics differ.** You need a presence bit or token kind. Java's `Map.of` / `Map.copyOf` **do not accept null**, so never use them to copy raw JSON holding explicit nulls and then delete keys to avoid errors—doing so mutates evidence.

### 6.2. `Optional.empty` Is Not a Source Missing Reason

~~~java
java.util.Optional<String> a =
    java.util.Optional.empty();

java.util.Optional<String> b =
    java.util.Optional.ofNullable(null);
~~~

Both are empty. **`Optional`** is useful when an API only needs to express "present vs. absent value" at a layer where provenance is already settled, yet **cannot replace reason-coded observations**. Whenever you must separate absent/null/N/A/pending, use a result type or separate metadata.

### 6.3. Injecting Defaults to Flatter Ratios

~~~java
// WRONG if placeholder becomes a real business address:
String address =
    java.util.Objects.requireNonNullElse(
        payload.get("deliveryAddress"),
        "UNKNOWN_ADDRESS");
~~~

A placeholder is a nonblank string, making required-address rules PASS when no delivery address actually exists. If the UI needs to show "address not available yet," use a **display-only placeholder** while preserving the **source reason**; never write placeholders back into canonical fields or use them for routing.

### 6.4. Serializers and PATCH: Absent Can Differ from Clear

In a PATCH payload, **omitting a field** may mean keep existing, while **sending the field with JSON null** may mean clear per contract. Collapsing both into a single Java null causes the API to accidentally wipe addresses or ignore clear requests.

~~~text
PATCH field omitted   -> NO_CHANGE
PATCH explicit null   -> CLEAR_VALUE (if contract allows)
PATCH nonblank text   -> SET_VALUE
PATCH blank text      -> VALIDATION_ERROR or rule-defined clear
~~~

This is **an illustrative contract**, not a universal rule for every API. Null values must be interpreted per **endpoint, source, schema version, operation type, and timestamp**.

### 6.5. JSON Libraries, DTOs, and Token Kinds

When using Jackson or similar libraries, deserializing JSON straight into a POJO/record can turn both **omitted field** and **explicit JSON null** into the same Java null unless presence is tracked. With a JSON tree, check field existence separately from null nodes; with streaming parsers, record token kind; with typed DTOs, use wrappers, presence bits, or custom deserializers.

Never equate:
- Missing property in a JSON schema.
- JSON null node.
- Java null or `Optional.empty`.
- SQL NULL after ETL.
- UNKNOWN from access/reference state.
- NOT_APPLICABLE from business logic.

Even if UI layers render all of them as blank boxes, their causes and fixes can be completely different.

### 6.6. Catching `Exception` and Returning `null`

~~~java
// WRONG: dependency failure disguised as missing data.
static String unsafeLookup() {
    try {
        throw new IllegalStateException(
            "reference service timeout");
    } catch (Exception ignored) {
        return null;
    }
}
~~~

For classified timeouts, return **UNKNOWN / LOOKUP_UNAVAILABLE**, record retryable error metadata, and apply bounded retries/backoff and circuit breakers. For programming bugs, serialization corruption, or unclassified system faults, record **ERROR** / incident—never label it "missing address."

### 6.7. `NOT_APPLICABLE` Is Not Inferred from Raw Null

P011 `STORE_PICKUP` requires no `deliveryAddress`; D005 `HOME_DELIVERY` with JSON null is confirmed missing. Identical raw null-like tokens have **different eligibility**. When changing the pickup business rule, create a **new rule version** and re-evaluate rather than rewriting history.

### 6.8. Sentinel Strings `"N/A"`, `"NULL"`, `"-"`, and Zero

Legacy systems often send literal `"NULL"`, `"N/A"`, `"-"`, `"UNKNOWN"`, or `0`. **Never map all of them to missing automatically** without a schema/field contract: `0` can be a valid amount/count, and `"-"` can be a valid code. For `deliveryAddress`, policy may classify sentinels as invalid or missing-coded, yet you must store **raw token, normalized outcome, reason `SENTINEL_VALUE`, and rule version** without overwriting the token prior to audit.

### 6.9. Whitespace Fields and Unicode

`String.strip()` handles Unicode whitespace better than `trim()` in many cases, yet not every blank-looking character is treated as whitespace under identical rules. To handle NBSP, zero-width space, NFKC normalization, or locale-specific punctuation, define a **versioned normalization policy with dedicated tests** so valid data is never accidentally stripped. For Vietnamese addresses, naive ASCII regexes can raise false invalids.

### 6.10. Calling `String.valueOf(null)` Also Creates Fake Values

~~~java
String bad =
    String.valueOf((Object) null);
// bad == "null" is a four-character string.
// A required-nonblank rule may falsely mark it PASS.
~~~

Never coerce missing data into literal `"null"` for business outputs. Normalization steps must retain **presence/source token kind** first, presentation output second.

### 6.11. Check Applicability Before Concluding Missing

An address rule applies only to `HOME_DELIVERY`. If a pipeline filters out `address==null` rows **before checking fulfillment**, it loses the ability to separate pickup N/A from home missing. **Eligibility must not depend on the value being checked**, unless the business contract explicitly defines that condition.

### 6.12. Outcomes `ERROR`, `UNKNOWN`, and `FAIL` Are Distinct

| Status | Meaning | Example | Action |
|---|---|---|---|
| `FAIL_MISSING` | Evidence of violating missing-field requirement | D004/D005/D006 | Producer correction |
| `FAIL_INVALID` | Token or metadata contradicts rule | D010 | Quarantine / schema fix |
| `UNKNOWN` | Unverifiable under current evidence | D007/D008/D009 | Retry / secure proof / reference |
| `ERROR` | Validator/infra itself failed to evaluate | Java process crashed mid-run | Incident + rerun, never fake result |
| `NOT_RUN` | Required check never executed | Rule inventory slot lacks result | Hold per deadline |
| `NOT_APPLICABLE` | Rule not required for record | P011/P012 | Exclude from field-rule denominator |
| `PASS` | Evidence meets rule definition | D001/D002/D003 | Preserve lineage, do not infer accuracy |

The sample program uses **sealed `FieldResult` for completed outcomes**. **`ERROR` and `NOT_RUN` belong to execution/check inventory** and must be stored in the orchestration layer—never emit a fake `Finding=PASS` when the evaluator did not run.


## 7. PostgreSQL Support: Persisting Results with Root Causes

The SQL below **does not replace the Java evaluator**; it shows how to persist **outcome/reason/lineage** for audit, profiling, and cross-snapshot reconciliation. Run snippets sequentially in the same **PostgreSQL session**; uses **TEMP tables**, never touching production.

### 7.1. Snapshot Metadata and Independent Manifest

~~~sql
CREATE TEMP TABLE dq_missing_snapshots (
    snapshot_id text PRIMARY KEY,
    evaluation_id text NOT NULL UNIQUE,
    source_final boolean NOT NULL,
    evaluated_at timestamptz NOT NULL,
    rule_version text NOT NULL
);

INSERT INTO dq_missing_snapshots VALUES
(
 'SHIP-S1','RUN-S1',true,
 '2026-11-20 12:30:00+00',
 'DELIVERY_ADDRESS_NONBLANK_V1'
),
(
 'SHIP-S2','RUN-S2',true,
 '2026-11-20 13:00:00+00',
 'DELIVERY_ADDRESS_NONBLANK_V1'
);

CREATE TEMP TABLE dq_missing_expected_ids (
    snapshot_id text NOT NULL,
    order_id text NOT NULL,
    PRIMARY KEY(snapshot_id,order_id)
);

-- Fixture inventory declared independently of output.
INSERT INTO dq_missing_expected_ids
SELECT s.snapshot_id, 'D' || lpad(n::text,3,'0')
FROM dq_missing_snapshots AS s
CROSS JOIN generate_series(1,10) AS n;

INSERT INTO dq_missing_expected_ids
SELECT s.snapshot_id, 'P' || lpad(n::text,3,'0')
FROM dq_missing_snapshots AS s
CROSS JOIN generate_series(11,12) AS n;
~~~

If a logical order is missing from evidence, the result table must never "shrink the denominator" by counting only existing rows; the expected inventory already holds all of D001…D010 and P011/P012.

### 7.2. Schema for Storing Findings and Provenance

~~~sql
CREATE TEMP TABLE dq_missing_findings (
    evaluation_id text NOT NULL,
    snapshot_id text NOT NULL,
    order_id text NOT NULL,
    fulfillment text NOT NULL CHECK (
        fulfillment IN ('HOME_DELIVERY','STORE_PICKUP')
    ),
    outcome text NOT NULL CHECK (
        outcome IN (
            'PASS',
            'FAIL_MISSING',
            'FAIL_INVALID',
            'UNKNOWN',
            'NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    payload_key_present boolean NOT NULL,
    raw_token_type text NOT NULL,
    evidence_ref text NOT NULL,
    rule_version text NOT NULL,
    evaluated_at timestamptz NOT NULL,
    PRIMARY KEY(evaluation_id,order_id)
);
~~~

In production, use a **versioned reason-code registry** and foreign keys/constraints to evaluation and snapshot metadata. In the fixture, `reason_code` is text checked against an oracle to simulate drift and verify detection. Never store full raw addresses or tokens in public log tables.

### 7.3. Writing the 12 Expected Outcomes for `SHIP-S1`

~~~sql
INSERT INTO dq_missing_findings
(
 evaluation_id,snapshot_id,order_id,fulfillment,
 outcome,reason_code,payload_key_present,
 raw_token_type,evidence_ref,
 rule_version,evaluated_at
)
SELECT
 'RUN-S1',
 'SHIP-S1',
 v.order_id,
 v.fulfillment,
 v.outcome,
 v.reason_code,
 v.payload_key_present,
 v.raw_token_type,
 'evidence://fixture/SHIP-S1/' || v.order_id,
 'DELIVERY_ADDRESS_NONBLANK_V1',
 '2026-11-20 12:30:00+00'::timestamptz
FROM (
    VALUES
    ('D001','HOME_DELIVERY','PASS',
     'VALUE_VERIFIED',true,'STRING'),
    ('D002','HOME_DELIVERY','PASS',
     'VALUE_VERIFIED',true,'STRING'),
    ('D003','HOME_DELIVERY','PASS',
     'VALUE_VERIFIED',true,'STRING'),
    ('D004','HOME_DELIVERY','FAIL_MISSING',
     'KEY_ABSENT',false,'ABSENT'),
    ('D005','HOME_DELIVERY','FAIL_MISSING',
     'EXPLICIT_JSON_NULL',true,'NULL'),
    ('D006','HOME_DELIVERY','FAIL_MISSING',
     'BLANK_AFTER_TRIM',true,'STRING'),
    ('D007','HOME_DELIVERY','UNKNOWN',
     'ENRICHMENT_PENDING',false,'ABSENT'),
    ('D008','HOME_DELIVERY','UNKNOWN',
     'POLICY_REDACTED',false,'ABSENT'),
    ('D009','HOME_DELIVERY','UNKNOWN',
     'LOOKUP_UNAVAILABLE',false,'ABSENT'),
    ('D010','HOME_DELIVERY','FAIL_INVALID',
     'WRONG_JSON_TYPE',true,'NUMBER'),
    ('P011','STORE_PICKUP','NOT_APPLICABLE',
     'PICKUP_NO_ADDRESS_REQUIRED',false,'ABSENT'),
    ('P012','STORE_PICKUP','NOT_APPLICABLE',
     'PICKUP_NO_ADDRESS_REQUIRED',false,'ABSENT')
) AS v(
    order_id,fulfillment,outcome,reason_code,
    payload_key_present,raw_token_type
);
~~~

Expect reason values **not to be collapsed into one generic NULL code**. `reason_code` depends on the contract; a newer rule version might classify blank as INVALID instead of `FAIL_MISSING`, but it must record a new rule version and keep historical outcomes intact.

### 7.4. Creating `SHIP-S2` with D004 Correction Without Modifying S1

~~~sql
INSERT INTO dq_missing_findings
(
 evaluation_id,snapshot_id,order_id,fulfillment,
 outcome,reason_code,payload_key_present,
 raw_token_type,evidence_ref,
 rule_version,evaluated_at
)
SELECT
 'RUN-S2',
 'SHIP-S2',
 order_id,
 fulfillment,
 CASE WHEN order_id='D004'
      THEN 'PASS' ELSE outcome END,
 CASE WHEN order_id='D004'
      THEN 'VALUE_VERIFIED' ELSE reason_code END,
 CASE WHEN order_id='D004'
      THEN true ELSE payload_key_present END,
 CASE WHEN order_id='D004'
      THEN 'STRING' ELSE raw_token_type END,
 'evidence://fixture/SHIP-S2/' || order_id,
 'DELIVERY_ADDRESS_NONBLANK_V1',
 '2026-11-20 13:00:00+00'::timestamptz
FROM dq_missing_findings
WHERE evaluation_id='RUN-S1';
~~~

Trace D004 specifically:

~~~sql
SELECT
    evaluation_id,snapshot_id,order_id,
    outcome,reason_code,payload_key_present,
    raw_token_type,evaluated_at
FROM dq_missing_findings
WHERE order_id='D004'
ORDER BY evaluated_at;
~~~

Expected:

~~~text
RUN-S1 SHIP-S1 D004 FAIL_MISSING KEY_ABSENT    false ABSENT 12:30 UTC
RUN-S2 SHIP-S2 D004 PASS         VALUE_VERIFIED true  STRING 13:00 UTC
~~~

A current-state projection may select S2, while auditors must still be able to inspect S1 as of 12:30.

### 7.5. Metrics with Exact Denominators

~~~sql
CREATE TEMP VIEW dq_missing_metrics AS
SELECT
    evaluation_id,
    snapshot_id,
    count(*)::integer AS observed_orders,
    count(*) FILTER (
        WHERE fulfillment='HOME_DELIVERY'
    )::integer AS required_orders,
    count(*) FILTER (
        WHERE outcome='PASS'
    )::integer AS passed,
    count(*) FILTER (
        WHERE outcome='FAIL_MISSING'
    )::integer AS confirmed_missing,
    count(*) FILTER (
        WHERE outcome='FAIL_INVALID'
    )::integer AS invalid,
    count(*) FILTER (
        WHERE outcome='UNKNOWN'
    )::integer AS unknowns,
    count(*) FILTER (
        WHERE outcome='NOT_APPLICABLE'
    )::integer AS skipped
FROM dq_missing_findings
GROUP BY evaluation_id,snapshot_id;
~~~

~~~sql
SELECT
    evaluation_id,
    observed_orders,
    required_orders,
    passed,confirmed_missing,invalid,unknowns,skipped,
    round(passed::numeric
        / nullif(required_orders,0),4)
        AS strict_pass_rate,
    round((passed+confirmed_missing+invalid)::numeric
        / nullif(required_orders,0),4)
        AS decisive_coverage,
    round(passed::numeric
        / nullif(passed+confirmed_missing+invalid,0),4)
        AS verified_only_pass_rate
FROM dq_missing_metrics
ORDER BY evaluation_id;
~~~

Expected:

~~~text
RUN-S1 12 10 3 3 1 3 2   strict=0.3000 decisive=0.7000 verified_only=0.4286
RUN-S2 12 10 4 2 1 3 2   strict=0.4000 decisive=0.7000 verified_only=0.5714
~~~

**`NULLIF`** keeps rates undefined when the denominator is 0 instead of producing fake 0% or 100%. The strict numerator never changes merely because UNKNOWN results remain undecided.

### 7.6. Reason-Code Profiling

~~~sql
SELECT
    evaluation_id,
    outcome,
    reason_code,
    count(*) AS records
FROM dq_missing_findings
GROUP BY evaluation_id,outcome,reason_code
ORDER BY evaluation_id,outcome,reason_code;
~~~

Expected for `RUN-S1`:

~~~text
PASS            VALUE_VERIFIED              3
FAIL_MISSING    KEY_ABSENT                  1
FAIL_MISSING    EXPLICIT_JSON_NULL          1
FAIL_MISSING    BLANK_AFTER_TRIM            1
FAIL_INVALID    WRONG_JSON_TYPE             1
UNKNOWN         ENRICHMENT_PENDING          1
UNKNOWN         POLICY_REDACTED             1
UNKNOWN         LOOKUP_UNAVAILABLE          1
NOT_APPLICABLE  PICKUP_NO_ADDRESS_REQUIRED  2
~~~

If you only `GROUP BY outcome`, the three confirmed missing reasons and three unknown reasons lose their actionable distinctions. Preserve the reason dimension in metric pipelines and audits without **ever exposing raw addresses**.

### 7.7. Expected-ID and Reason-Consistency Guard

~~~sql
CREATE TEMP VIEW dq_missing_evidence_guard AS
SELECT
    s.evaluation_id,
    s.snapshot_id,
    s.source_final,
    (SELECT count(*)
     FROM dq_missing_expected_ids AS x
     WHERE x.snapshot_id=s.snapshot_id)
        AS expected_ids,
    (SELECT count(*)
     FROM dq_missing_findings AS f
     WHERE f.evaluation_id=s.evaluation_id)
        AS findings_count,
    (SELECT count(*)
     FROM dq_missing_expected_ids AS x
     WHERE x.snapshot_id=s.snapshot_id
       AND NOT EXISTS (
           SELECT 1
           FROM dq_missing_findings AS f
           WHERE f.evaluation_id=s.evaluation_id
             AND f.snapshot_id=s.snapshot_id
             AND f.order_id=x.order_id
       )) AS missing_findings,
    (SELECT count(*)
     FROM dq_missing_findings AS f
     WHERE f.evaluation_id=s.evaluation_id
       AND NOT EXISTS (
           SELECT 1
           FROM dq_missing_expected_ids AS x
           WHERE x.snapshot_id=s.snapshot_id
             AND x.order_id=f.order_id
       )) AS unexpected_findings,
    (SELECT count(*)
     FROM dq_missing_findings AS f
     WHERE f.evaluation_id=s.evaluation_id
       AND (
           f.snapshot_id<>s.snapshot_id
           OR f.rule_version<>s.rule_version
           OR f.evaluated_at<>s.evaluated_at
           OR (f.fulfillment='STORE_PICKUP'
               AND f.outcome<>'NOT_APPLICABLE')
           OR (f.fulfillment='HOME_DELIVERY'
               AND f.outcome='NOT_APPLICABLE')
           OR (f.outcome='PASS'
               AND f.reason_code<>'VALUE_VERIFIED')
           OR (f.outcome='FAIL_MISSING'
               AND f.reason_code NOT IN (
                   'KEY_ABSENT',
                   'EXPLICIT_JSON_NULL',
                   'BLANK_AFTER_TRIM'
               ))
           OR (f.outcome='FAIL_INVALID'
               AND f.reason_code NOT IN (
                   'WRONG_JSON_TYPE',
                   'SIGNAL_FIELD_CONFLICT'
               ))
           OR (f.outcome='UNKNOWN'
               AND f.reason_code NOT IN (
                   'ENRICHMENT_PENDING',
                   'POLICY_REDACTED',
                   'LOOKUP_UNAVAILABLE'
               ))
           OR (f.outcome='NOT_APPLICABLE'
               AND f.reason_code
                   <>'PICKUP_NO_ADDRESS_REQUIRED')
           -- Reason must also match presence/token kind.
           OR (f.reason_code='KEY_ABSENT'
               AND (f.payload_key_present
                    OR f.raw_token_type<>'ABSENT'))
           OR (f.reason_code='EXPLICIT_JSON_NULL'
               AND (NOT f.payload_key_present
                    OR f.raw_token_type<>'NULL'))
           OR (f.reason_code='BLANK_AFTER_TRIM'
               AND (NOT f.payload_key_present
                    OR f.raw_token_type<>'STRING'))
           OR (f.reason_code='WRONG_JSON_TYPE'
               AND (NOT f.payload_key_present
                    OR f.raw_token_type NOT IN (
                        'NUMBER','BOOLEAN','OTHER'
                    )))
           OR (f.outcome='PASS'
               AND (NOT f.payload_key_present
                    OR f.raw_token_type<>'STRING'))
           OR (f.outcome='UNKNOWN'
               AND f.payload_key_present)
       )) AS inconsistent_evidence
FROM dq_missing_snapshots AS s;
~~~

~~~sql
SELECT * FROM dq_missing_evidence_guard
ORDER BY evaluation_id;
~~~

Expect each run to have **`expected_ids=12`, `findings_count=12`, `missing=0`, `unexpected=0`, `inconsistent=0`**. This query checks **inventory and basic outcome/reason relationships**, not raw payload proofs or signatures.

### 7.8. Gate Separating Missing Data, Unverified Data, and Clear Failures

~~~sql
CREATE TEMP VIEW dq_missing_release_gate AS
SELECT
    s.evaluation_id,
    s.snapshot_id,
    m.required_orders,
    m.passed,m.confirmed_missing,m.invalid,
    m.unknowns,m.skipped,
    g.expected_ids,g.findings_count,
    g.missing_findings,g.unexpected_findings,
    g.inconsistent_evidence,
    CASE
        WHEN NOT s.source_final
            THEN 'HOLD_SOURCE_NOT_FINAL'
        WHEN g.expected_ids<>12
          OR g.findings_count<>g.expected_ids
          OR g.missing_findings>0
          OR g.unexpected_findings>0
            THEN 'BLOCKED_POPULATION'
        WHEN g.inconsistent_evidence>0
          OR m.required_orders<>10
          OR m.skipped<>2
          OR m.passed+m.confirmed_missing
              +m.invalid+m.unknowns<>m.required_orders
            THEN 'BLOCKED_EVIDENCE'
        WHEN m.confirmed_missing+m.invalid>0
         AND m.unknowns>0
            THEN 'BLOCKED_DQ_AND_UNVERIFIED'
        WHEN m.confirmed_missing+m.invalid>0
            THEN 'BLOCKED_DQ'
        WHEN m.unknowns>0
            THEN 'HOLD_UNVERIFIED'
        ELSE 'PASS_ADDRESS_RULE'
    END AS gate_status
FROM dq_missing_snapshots AS s
LEFT JOIN dq_missing_metrics AS m
  ON m.evaluation_id=s.evaluation_id
JOIN dq_missing_evidence_guard AS g
  ON g.evaluation_id=s.evaluation_id;
~~~

~~~sql
SELECT evaluation_id,gate_status
FROM dq_missing_release_gate
ORDER BY evaluation_id;
~~~

Expect both **`RUN-S1` and `RUN-S2` = `BLOCKED_DQ_AND_UNVERIFIED`**. FINAL source snapshots do not imply **enrichment, privacy verification, and reference dependencies** are resolved.

**In production, expected count 12 and required count 10 must come from versioned manifests/policies**, never hardcoded in a shared view. Constants here serve only to illustrate this fixture.


## 8. Golden Oracle and Mutation Tests: Catching Lost Reasons

### 8.1. Expected Outcomes Come from the Fixture, Not Evaluator Output

A weak regression suite only checks **counts of PASS/FAIL records**. If D004 and D005 swap reasons, total confirmed missing stays 3 while auditing and remediation break. Therefore the oracle must compare **per-order outcome, reason, token kind, and key presence**.

~~~sql
CREATE TEMP TABLE dq_missing_golden_s1 (
    order_id text PRIMARY KEY,
    expected_outcome text NOT NULL,
    expected_reason text NOT NULL,
    expected_key_present boolean NOT NULL,
    expected_token text NOT NULL
);

INSERT INTO dq_missing_golden_s1 VALUES
('D001','PASS','VALUE_VERIFIED',true,'STRING'),
('D002','PASS','VALUE_VERIFIED',true,'STRING'),
('D003','PASS','VALUE_VERIFIED',true,'STRING'),
('D004','FAIL_MISSING','KEY_ABSENT',false,'ABSENT'),
('D005','FAIL_MISSING','EXPLICIT_JSON_NULL',true,'NULL'),
('D006','FAIL_MISSING','BLANK_AFTER_TRIM',true,'STRING'),
('D007','UNKNOWN','ENRICHMENT_PENDING',false,'ABSENT'),
('D008','UNKNOWN','POLICY_REDACTED',false,'ABSENT'),
('D009','UNKNOWN','LOOKUP_UNAVAILABLE',false,'ABSENT'),
('D010','FAIL_INVALID','WRONG_JSON_TYPE',true,'NUMBER'),
('P011','NOT_APPLICABLE',
 'PICKUP_NO_ADDRESS_REQUIRED',false,'ABSENT'),
('P012','NOT_APPLICABLE',
 'PICKUP_NO_ADDRESS_REQUIRED',false,'ABSENT');
~~~

### 8.2. `FULL OUTER JOIN` Oracle on Logical Order ID

~~~sql
CREATE TEMP VIEW dq_missing_oracle_mismatches AS
SELECT
    coalesce(e.order_id,a.order_id) AS order_id,
    e.expected_outcome,
    a.outcome AS actual_outcome,
    e.expected_reason,
    a.reason_code AS actual_reason,
    e.expected_key_present,
    a.payload_key_present AS actual_key_present,
    e.expected_token,
    a.raw_token_type AS actual_token
FROM dq_missing_golden_s1 AS e
FULL JOIN (
    SELECT *
    FROM dq_missing_findings
    WHERE evaluation_id='RUN-S1'
) AS a
  ON a.order_id=e.order_id
WHERE e.expected_outcome IS DISTINCT FROM a.outcome
   OR e.expected_reason IS DISTINCT FROM a.reason_code
   OR e.expected_key_present
        IS DISTINCT FROM a.payload_key_present
   OR e.expected_token IS DISTINCT FROM a.raw_token_type;
~~~

~~~sql
SELECT *
FROM dq_missing_oracle_mismatches
ORDER BY order_id;
~~~

Expect **0 rows**. `FULL JOIN` catches **expected-only** and **actual-only** records, not just mismatched values on present rows. The independent oracle is written literally from the fixture rather than copied from actual evidence tables.

### 8.3. Two-Snapshot Oracle and D004 History

~~~sql
SELECT
    f.evaluation_id,
    f.outcome,
    f.reason_code,
    f.evidence_ref
FROM dq_missing_findings AS f
WHERE f.order_id='D004'
ORDER BY f.evaluated_at;
~~~

Expect `RUN-S1` to be **`FAIL_MISSING/KEY_ABSENT`** and `RUN-S2` to be **`PASS/VALUE_VERIFIED`**. Both persist with snapshot-specific `evidence_ref`; no `UPDATE` ever touches `RUN-S1` to pretend data was complete earlier.

~~~sql
SELECT
    CASE
        WHEN (SELECT count(*)
              FROM dq_missing_golden_s1)=12
         AND (SELECT count(*)
              FROM dq_missing_oracle_mismatches)=0
         AND (SELECT count(*)
              FROM dq_missing_evidence_guard
              WHERE missing_findings=0
                AND unexpected_findings=0
                AND inconsistent_evidence=0
                AND expected_ids=12
                AND findings_count=12)=2
         AND (SELECT count(*)
              FROM dq_missing_release_gate
              WHERE gate_status=
                    'BLOCKED_DQ_AND_UNVERIFIED')=2
        THEN 'PASS_MISSING_REASON_FIXTURE'
        ELSE 'FAIL_MISSING_REASON_FIXTURE'
    END AS fixture_regression_result;
~~~

**`PASS_MISSING_REASON_FIXTURE`** means the lesson's expected assertions hold, **not** that the source data product passed the required-address rule. Both `RUN-S1` and `RUN-S2` still have confirmed failures and UNKNOWNs.

### 8.4. Mutation A — Changing Explicit Null to Absent

~~~sql
BEGIN;

UPDATE dq_missing_findings
SET reason_code='KEY_ABSENT',
    payload_key_present=false,
    raw_token_type='ABSENT'
WHERE evaluation_id='RUN-S1'
  AND order_id='D005';

SELECT *
FROM dq_missing_oracle_mismatches
WHERE order_id='D005';

SELECT inconsistent_evidence
FROM dq_missing_evidence_guard
WHERE evaluation_id='RUN-S1';

ROLLBACK;
~~~

**The oracle must catch D005** even though outcome stays `FAIL_MISSING`, total `FAIL_MISSING` stays 3, and the generic evidence guard **may still return 0** because all three fields were altered consistently together. Lesson: **logical consistency guards do not prove immutable evidence**. Production requires trusted raw snapshots, checksums/signatures/versions, strict write permissions, or independent source token verification.

### 8.5. Mutation B — Redacted Recorded as Explicit Null

~~~sql
BEGIN;

UPDATE dq_missing_findings
SET outcome='FAIL_MISSING',
    reason_code='EXPLICIT_JSON_NULL',
    payload_key_present=true,
    raw_token_type='NULL'
WHERE evaluation_id='RUN-S1'
  AND order_id='D008';

SELECT *
FROM dq_missing_oracle_mismatches
WHERE order_id='D008';

SELECT evaluation_id,confirmed_missing,unknowns
FROM dq_missing_metrics
WHERE evaluation_id='RUN-S1';

ROLLBACK;
~~~

The oracle catches D008; the histogram shifts from `UNKNOWN/POLICY_REDACTED` to `FAIL_MISSING/EXPLICIT_JSON_NULL`. **You cannot conclude the source lacked data merely because a consumer was barred from viewing it.**

### 8.6. Mutation C — Dropping a Check Evidence Row

~~~sql
BEGIN;

DELETE FROM dq_missing_findings
WHERE evaluation_id='RUN-S1'
  AND order_id='D009';

SELECT
    expected_ids,
    findings_count,
    missing_findings
FROM dq_missing_evidence_guard
WHERE evaluation_id='RUN-S1';

SELECT evaluation_id,gate_status
FROM dq_missing_release_gate
WHERE evaluation_id='RUN-S1';

ROLLBACK;
~~~

Expect **`expected=12`, `findings=11`, `missing=1`, and `gate=BLOCKED_POPULATION`**. Never treat a dropped `UNKNOWN` as "resolved" just because the dashboard's unknown count fell.

### 8.7. Mutation D — Pickup N/A Marked as Missing

~~~sql
BEGIN;

UPDATE dq_missing_findings
SET outcome='FAIL_MISSING',
    reason_code='KEY_ABSENT'
WHERE evaluation_id='RUN-S1'
  AND order_id='P011';

SELECT inconsistent_evidence
FROM dq_missing_evidence_guard
WHERE evaluation_id='RUN-S1';

SELECT evaluation_id,gate_status
FROM dq_missing_release_gate
WHERE evaluation_id='RUN-S1';

ROLLBACK;
~~~

Expect **`inconsistent_evidence=1`** and gate **`BLOCKED_EVIDENCE`**. P011 must not enter the required-address denominator because pickup needs no address.

### 8.8. Mutation E — Reason and Raw Token Contradict

~~~sql
BEGIN;

UPDATE dq_missing_findings
SET reason_code='EXPLICIT_JSON_NULL'
WHERE evaluation_id='RUN-S1'
  AND order_id='D004';

SELECT inconsistent_evidence
FROM dq_missing_evidence_guard
WHERE evaluation_id='RUN-S1';

ROLLBACK;
~~~

Expect **`inconsistent_evidence=1`** because D004 has `payload_key_present=false` and `raw_token_type=ABSENT` while the reason claims a present JSON null. This is an **internal inconsistency**; if someone alters both token and reason synchronously, an oracle or trusted source (as in Mutation A) is needed.

### 8.9. Mutation F — Faking PASS by Hiding UNKNOWN

~~~sql
BEGIN;

UPDATE dq_missing_findings
SET outcome='PASS',
    reason_code='VALUE_VERIFIED',
    payload_key_present=true,
    raw_token_type='STRING'
WHERE evaluation_id='RUN-S1'
  AND order_id='D007';

SELECT *
FROM dq_missing_oracle_mismatches
WHERE order_id='D007';

ROLLBACK;
~~~

The oracle catches the discrepancy. **No real address or verified secure attestation appeared**, making the internal status flip invalid. Production must verify evidence authorization and provenance, not merely enum/field consistency.

### 8.10. Minimum Fault Tests for Java

| Fault | How to Inject | Expected |
|---|---|---|
| Missing vs. explicit null | D004/D005 | `reason` and `payloadKeyPresent` differ |
| Blank string | D006 | `FAIL_MISSING BLANK_AFTER_TRIM` |
| Wrong JSON type | D010 number | `FAIL_INVALID WRONG_JSON_TYPE` |
| Pending enrichment | D007 | `UNKNOWN`, state-driven retry |
| Privacy redaction | D008 | `UNKNOWN`, no raw PII leaked |
| Lookup service down | D009 | `UNKNOWN`, never auto `FAIL_MISSING` |
| Pickup N/A | P011/P012 | Excluded from required denominator |
| Missing source ID | Drop D006 | `BLOCKED_POPULATION` |
| Duplicate source ID | Deliver D001 twice | `BLOCKED_POPULATION` |
| Contradictory metadata | PENDING + address present | `FAIL_INVALID SIGNAL_FIELD_CONFLICT` |
| Source not final | `SHIP-S1` `sourceFinal=false` | `HOLD_SOURCE_NOT_FINAL` |
| Correction | D004 appears in `SHIP-S2` | S1 reason remains `KEY_ABSENT` |
| Both statuses faked | Mutate D005 reason + token together | Oracle / trusted snapshot catches it |
| All pickup | `required=0` | N/A, undefined rate rather than 100% |
| Checker did not run | Expected slot missing | `NOT_RUN/ERROR`, never PASS |
| Retry same event across snapshots | Same logical ID, different version | No duplicate business effect accounting |

**Never assert merely that an error was thrown.** Verify the **exact reason, affected ID, denominator, state transition, and severity/action** so another bug cannot accidentally make the test "PASS."


## 9. Operations Driven by Root Cause

### 9.1. Do Not Apply One Retry Policy to Every Reason

| Reason | Auto-Retry? | Owner | Risk if Mishandled |
|---|---|---|---|
| `KEY_ABSENT` | Usually no; needs source correction | Producer / source owner | Pointless retries, masks schema bugs |
| `EXPLICIT_JSON_NULL` | Depends on source semantics | Producer / product owner | Filling in fake placeholders |
| `BLANK_AFTER_TRIM` | No unless source fixed | Form / producer owner | Treating whitespace as an address |
| `WRONG_JSON_TYPE` | Not on same payload; needs schema fix | Producer / API owner | Casting numbers to strings and faking PASS |
| `ENRICHMENT_PENDING` | Yes, per job ID/cutoff | Enrichment service | Retry storms, broken watermarks |
| `POLICY_REDACTED` | Cannot unlock access via infinite retries | Privacy / policy owner | PII leak or false missing |
| `LOOKUP_UNAVAILABLE` | Yes, backoff / circuit breaker | Reference platform | Equating outages with missing data |
| `PICKUP_NO_ADDRESS_REQUIRED` | No | Rule owner | Inflating denominator falsely |
| `SIGNAL_FIELD_CONFLICT` | Block and investigate metadata | Integration owner | Trusting one side of conflicting evidence |

**Retrying a deterministic error** like wrong JSON type cannot fix data until the producer updates it. Reference timeouts can recover; still, rechecks need **evaluation attempt/run/version** to trace distinct evaluation passes.

### 9.2. State Transitions Must Preserve History

~~~text
RUN-S1 at 12:30:
  D004 FAIL_MISSING / KEY_ABSENT
  D007 UNKNOWN / ENRICHMENT_PENDING
  D008 UNKNOWN / POLICY_REDACTED
  D009 UNKNOWN / LOOKUP_UNAVAILABLE

Source correction SHIP-S2 at 13:00:
  D004 PASS / VALUE_VERIFIED
  D007 UNKNOWN / ENRICHMENT_PENDING
  D008 UNKNOWN / POLICY_REDACTED
  D009 UNKNOWN / LOOKUP_UNAVAILABLE
~~~

Each `UNKNOWN` resolves differently:

- **D007:** enrichment finishes with an address, producing a new source/enrichment snapshot and evaluation. If past deadline, a **TIMELINESS** rule may FAIL; the earlier pending reason is not erased.
- **D008:** a secure validator authorized to read the source emits a proper attestation or keeps `UNKNOWN`. Never grant broad consumer access or infer redacted raw nulls are missing.
- **D009:** reference service recovers; rerun lookup at a trustworthy version/cutoff. If the reference genuinely lacks the record, a reference completeness rule can mark confirmed missing; an outage never implies absence.

Correction events should record **`business_effective_at`, `recorded_at`, `source_snapshot`, `reason_before/after`, `actor`, `correction_reason`, and `supersedes_evaluation`**. Never mutate old outcomes to PASS based on newer data.

### 9.3. Cutoffs and Execution `ERROR` Differ from Data `UNKNOWN`

~~~text
source_expected_manifest / source_final
capture_cutoff / enrichment_deadline / allowed_lateness
reference_snapshot_id / reference_final
validator_run_id / run_completed / checker_version
required_rule_inventory / completed_check_slots
per-field outcome / reason / evidence reference
release_policy_version / decision_time
~~~

Before cutoff, D007 can stay **`UNKNOWN_PENDING`**. Past cutoff, a timeliness rule may FAIL or the release may stay HOLD per policy. **Never rewrite historical `ENRICHMENT_PENDING` to `KEY_ABSENT`** upon expiry: a missed deadline and a source-omitted field are two distinct causes.

When a Java validator crashes, record **`ERROR/NOT_RUN` at the execution level** and handle retries/incidents. Never fabricate a `Finding` of PASS or an evidence-less `UNKNOWN` for an unexecuted check.

### 9.4. Quarantine Does Not Shrink the Eligible Denominator

D010 `WRONG_JSON_TYPE` goes to quarantine yet remains inside the **10 required `HOME_DELIVERY` orders**; the 1/10 invalid rate stays intact. Never compute completeness solely over rows that survived an error filter.

Reference quarantine schema:

~~~text
quarantine_id / event_id / source_snapshot_id
rule_id / rule_version / outcome / reason_code
raw_token_type / field_path / raw_evidence_ref
ingested_at / evaluated_at / cutoff_at
retryable / owner / remediation_due_at / status
replay_count / correction_event_id / resolved_evaluation_id
tenant / access_classification / retention_policy
~~~

Quarantine stores an encrypted, access-controlled evidence pointer per policy—**never copying raw addresses onto dashboards**. Reason and source token kind suffice for many investigations.

### 9.5. Retries, Deduplication, and Concurrent Corrections

When a D004 correction is delivered multiple times:
- Deduplicate by **`event_id` + correction/version identity**, not by the address string alone.
- Never duplicate business effects; delivery attempts can be audited separately.
- Never let a `SHIP-S1` retry overwrite a `SHIP-S2` correction.
- Rely on source version, logical sequence, or business time per contract; avoid unverified "last arrival wins."
- Record reason transitions across evaluations while keeping the original evidence pointer.
- When pending resolution races with privacy redaction, check access policy and snapshot version before confirming PASS.

### 9.6. Release Decisions Do Not Alter Findings

A data product may publish only when required rules, manifests, and dependencies satisfy policy. Exceptions (if permitted) must capture owner, scope, rule, source snapshot, affected IDs, approvals, and expiry—**never flipping `UNKNOWN` to `PASS`**. In `SHIP-S2`, fixing D004 does not resolve D005/D006/D010 or UNKNOWNs D007–D009; the release gate stays `BLOCKED_DQ_AND_UNVERIFIED`.


## 10. Monitoring: Measure Data Quality and Verifiability Separately

### 10.1. Four Health Axes

High `UNKNOWN` due to a reference outage **does not mean every source lacked data**. Still, the product **lacks sufficient evidence for a full-coverage release**. Monitor independently:

- **Data-quality findings:** confirmed missing, invalid, valid, N/A per rule and eligible grain.
- **Verification health:** pending, redacted without attestation, lookup outages, checker `ERROR/NOT_RUN`.
- **Pipeline timeliness:** pending age, reference finalization, checkpoints/cutoffs.
- **Governance:** exception approvals, release holds, destination acknowledgments.

Showing only `missing_count=3` while hiding `unknown_count=3` tricks consumers into thinking checks were complete. Conversely, equating `unknown=missing` unfairly blames the producer.

### 10.2. Metric Contract with Numerators and Denominators

| Metric | Numerator / Denominator | SHIP-S1 | SHIP-S2 |
|---|---|---:|---:|
| **SOURCE_ID_COVERAGE** | Observed IDs / manifest IDs | 12/12 | 12/12 |
| **ADDRESS_RULE_ELIGIBLE** | `HOME_DELIVERY` orders | 10 | 10 |
| **STRICT_ADDRESS_PASS** | PASS / required | 3/10 | 4/10 |
| **CONFIRMED_MISSING_RATE** | `FAIL_MISSING` / required | 3/10 | 2/10 |
| **INVALID_VALUE_RATE** | `FAIL_INVALID` / required | 1/10 | 1/10 |
| **UNVERIFIABLE_RATE** | `UNKNOWN` / required | 3/10 | 3/10 |
| **DECISIVE_COVERAGE** | (PASS + missing + invalid) / required | 7/10 | 7/10 |
| **VERIFIED_ONLY_PASS** | PASS / (PASS + missing + invalid) | 3/7 | 4/7 |
| **NOT_APPLICABLE_COUNT** | `STORE_PICKUP` orders | 2 | 2 |
| **REASON_KEY_ABSENT** | Count per reason | 1 | 0 |
| **REASON_EXPLICIT_NULL** | Count per reason | 1 | 1 |
| **REASON_BLANK** | Count per reason | 1 | 1 |
| **REASON_POLICY_REDACTED** | Count per reason | 1 | 1 |

**Verified-only pass rate `3/7 ≈ 42.86%` does not replace strict PASS `3/10 = 30%`.** The denominator shrunk only because 3 UNKNOWNs remain undecided, not because more addresses were verified.

### 10.3. N/A Makes Ratios Look Artificially Good When Using the Wrong Denominator

If next week 90% of orders are pickups, the missing rate across **all orders** drops sharply even when `HOME` address completeness stays flat:
- Day A: 10 HOME + 2 PICKUP, 3 HOME missing → missing/all = `3/12 = 25%`.
- Day B: 10 HOME + 90 PICKUP, 3 HOME missing → missing/all = `3/100 = 3%`.
- Yet the **required-address missing rate remains `3/10 = 30%`** on both days.

Never switch denominators from **HOME required** to **all orders** without renaming the metric and explaining the difference.

### 10.4. Reason-Coded Dashboard Without Exposing Sensitive Payloads

~~~text
DATA_PRODUCT shipping_order_quality
SOURCE SHIP-S1 FINAL
RULE DELIVERY_ADDRESS_NONBLANK_V1
EVALUATED_AT 2026-11-20T12:30Z

TOTAL_EXPECTED_IDS       12
TOTAL_OBSERVED_IDS       12
ADDRESS_RULE_REQUIRED    10

PASS                     3
FAIL_MISSING             3
  KEY_ABSENT             1
  EXPLICIT_JSON_NULL     1
  BLANK_AFTER_TRIM       1
FAIL_INVALID             1
  WRONG_JSON_TYPE        1
UNKNOWN                  3
  ENRICHMENT_PENDING     1
  POLICY_REDACTED        1
  LOOKUP_UNAVAILABLE     1
NOT_APPLICABLE           2

RELEASE_GATE             BLOCKED_DQ_AND_UNVERIFIED
~~~

Allow drilling into **evidence pointers** when authorized. Never expose raw addresses, emails, phone numbers, or secrets in general telemetry. Use pseudonymous IDs, reason aggregates, and access logs with appropriate retention.

### 10.5. Actionable Alerts

- `KEY_ABSENT` spikes after a producer deploy or schema change.
- `EXPLICIT_JSON_NULL` spikes after a serialization change.
- `BLANK_AFTER_TRIM` spikes after a UI/form update.
- `WRONG_JSON_TYPE` spikes after an API migration.
- Pending enrichment lingers past SLA; retry backlog grows.
- `LOOKUP_UNAVAILABLE` rises alongside reference error rates.
- `POLICY_REDACTED` UNKNOWN persists due to missing secure attestation.
- Expected source/check IDs missing past cutoff.
- `NOT_APPLICABLE` spikes due to broken fulfillment mapping.
- Outcome/reason/token mismatches or evidence digest mismatches.
- Older correction snapshot overwrites a newer snapshot; replays create duplicate business effects.

Never trigger alerts asking operators to send customer addresses over chat or email. Use **tickets and role-restricted `evidence_ref`**.

### 10.6. Six DATA_QUALITY Dimensions in `shipping_order_quality`

| Dimension | Quality Question to Answer |
|---|---|
| **Completeness** | Are all expected orders present? Do HOME orders have the required address? |
| **Validity** | Is address a nonblank string? Is fulfillment enum valid? |
| **Accuracy** | Is the address real / confirmed by a trusted source? |
| **Consistency** | Do address, customer profile, fulfillment, and warehouse mapping agree? |
| **Uniqueness** | Is a logical order processed/accounted for more than once on retry? |
| **Timeliness** | Did enrichment finish on time? Were source/reference FINAL by cutoff? |

The sample program checks only **required-field presence with reason preservation**. A PASS on this rule **does not mean** the address is deliverable, accuracy is proven, or all dimensions passed.

### 10.7. Data Protection and Evidence Lineage

Enforce least privilege on raw payloads, UI masking, encryption at rest/in transit, retention, access audits, and secure deletion/redaction per applicable policy. **`evidence_ref` is only a pointer**; it does not prove raw data exists or is immutable. When stronger proof is needed, store object versions/digests, trusted timestamps, evaluator builds, and signed attestations in a store isolated from source writers.

A security incident can also cause the checker to emit more `UNKNOWN_PRIVACY_REDACTED`; never silence alerts by granting overly broad raw access.


## 11. Java/SQL Design for Production Pipelines

### 11.1. Separate Ingestion, Normalization, Evaluation, Persistence, and Decision

~~~mermaid
flowchart LR
    A["Raw bytes + source envelope"] --> B["Parse: presence/token kind"]
    B --> C["Classify + source signal"]
    C --> D["Rule evaluator + typed result"]
    D --> E["Append evidence per run"]
    E --> F["Metrics + reason monitoring"]
    E --> G["Release gate/decision"]
    G --> H["Publish approved snapshot"]
    D --> I["Quarantine / retry by reason"]
    I --> J["New source/evaluation version"]
    J --> B
~~~

**Do not merge layers too early.** If a parser strips null/blank keys before recording evidence, downstream evaluators cannot reconstruct root causes from an SQL NULL column. If a result table stores only a boolean `isValid`, operators cannot tell whether to alert the producer, retry enrichment, request secure verification, or exclude as N/A.

### 11.2. Evaluation Storage Contract

~~~text
tenant_id / product_id / event_id / source_snapshot_id
source_event_version / raw_object_version / source_offset
evaluation_run_id / attempt_no / evaluation_as_of
rule_id / rule_version / applicability_version
field_path / payload_field_present / raw_token_kind
source_capture_state / source_capture_state_version
outcome / reason_code / reason_code_version
reference_snapshot_id / reference_final / watermark
evidence_ref / evidence_digest / checker_build
execution_status / evaluated_at / source_final
remediation_owner / retryable / deadline / incident_id
supersedes_evaluation_id / correction_event_id
retention_class / access_scope
~~~

An evaluation result idempotency key can be **`(tenant,event_id,source_snapshot_id,rule_id,rule_version,evaluation_run_id)`**. Retrying the same run should not emit two terminal outcomes; a new correction snapshot creates a new run without overwriting historical runs.

### 11.3. Versioned Domain Reason Registry

| Reason | Default Outcome | Retry? | Specific Condition |
|---|---|---|---|
| `KEY_ABSENT` | `FAIL_MISSING` | Not on same snapshot | Source required field |
| `EXPLICIT_JSON_NULL` | `FAIL_MISSING` | After source correction | Null semantics |
| `BLANK_AFTER_TRIM` | `FAIL_MISSING` | After producer fix | Normalization policy |
| `WRONG_JSON_TYPE` | `FAIL_INVALID` | After schema fix | Field type |
| `ENRICHMENT_PENDING` | `UNKNOWN` | Bounded | Job/cutoff |
| `POLICY_REDACTED` | `UNKNOWN` | Secure validation | Access policy |
| `LOOKUP_UNAVAILABLE` | `UNKNOWN` | Backoff / circuit breaker | Reference readiness |
| `PICKUP_NO_ADDRESS_REQUIRED` | `N/A` | No | Fulfillment applicability |

Never change the meaning of a reason code when upgrading a rule. If blank shifts from `FAIL_MISSING` to `FAIL_INVALID`, create a **new rule/version** with a migration mapping to compare trends.

### 11.4. Consumer API Needs a Typed Quality Contract

An output without raw addresses can still carry full evidence metadata:

~~~json
{
  "eventId": "D008",
  "sourceSnapshotId": "SHIP-S1",
  "ruleId": "DELIVERY_ADDRESS_NONBLANK",
  "ruleVersion": "V1",
  "outcome": "UNKNOWN",
  "reasonCode": "POLICY_REDACTED",
  "payloadKeyPresentToEvaluator": false,
  "rawTokenKind": "ABSENT",
  "evidenceRef": "evidence://restricted/D008"
}
~~~

**`payloadKeyPresentToEvaluator=false`** does not mean the source system lacked an address; it reflects the masked payload seen by the checker. If a trusted secure attestation arrives, emit a new evaluation with an appropriate reason (such as `VERIFIED_BY_TRUSTED_ATTESTATION`) per policy rather than assuming redacted means PASS.

### 11.5. Separate Rules by Dimension

D010 has the key with a `NUMBER` token, so **presence holds** while **string validity fails**. A data product may need separate rules:

- **`FIELD_PRESENT`:** verifies key/value presence per contract.
- **`FIELD_TYPE_VALID`:** verifies type.
- **`FIELD_NONBLANK`:** verifies string content.
- **`ADDRESS_ACCURACY`:** verifies against a trusted external reference.

The fixture uses one **composite required-address rule** with multiple outcomes; when scaling out, keep rule IDs, applicability, and denominators distinct. Never call a required-field PASS proof that an address exists in reality.

### 11.6. Optimizing Performance Without Losing Reasons

- Use bounded parsers, batching, partitioned workers, and schema registries.
- Do not hold full raw addresses in in-memory metrics; retain **reason, pseudonymous event ID, and evidence pointer**.
- Aggregate outcome/reason counters after global event deduplication rather than summing local distinct counts when IDs overlap.
- An unfinalized source partition must retain `PENDING/UNKNOWN` while records may still arrive.
- Set state TTL long enough for replays/corrections, preventing duplicate business effects after expiry.
- Use outbox/inbox or transaction boundaries so evidence, audit, and publication stay consistent.
- Never log addresses in exceptions, retry traces, or broad dashboards.

### 11.7. Rolling Out Rule and Taxonomy Changes

1. Define the new rule, normalization, and reason-taxonomy versions.
2. Prepare fixtures for absent/null/blank/N/A/pending/redacted/lookup/wrong-type.
3. Dual-run old and new evaluators on the same immutable source snapshot.
4. Compare per-event outcomes/reasons, eligible denominators, and affected IDs.
5. Verify consumer API compatibility, security/access controls, and monitoring.
6. Run a canary, measure CPU/latency, checkpoints/backpressure, and prepare rollback.
7. Launch a new evaluation run; keep old results immutable.
8. Update release policy and dashboard labels only after approval.
9. Monitor correction rates, unresolved age, and unexpected reason spikes.

If an upstream layer already erased omitted-vs-null distinctions and no raw archive remains, you cannot reliably reconstruct the root cause from SQL NULL. Record **`HISTORICAL_REASON_UNKNOWN`** noting evidence limits rather than inventing historical reasons.


## 12. Practice Exercises

### Exercise 1 — Absent vs. Explicit Null

Two JSON payloads both lack a usable address: D004 omits the `deliveryAddress` key, while D005 includes the key with JSON null. Why can't a single `Map.get` call preserve the distinction?

### Exercise 2 — Blank vs. JSON Null

D006 has a three-space string. Determine `payload_key_present`, `raw_token_type`, `outcome`, and `reason_code` under rule v1.

### Exercise 3 — Wrong Type Is Not Confirmed Missing

D010 holds `deliveryAddress` as number `1234`. Can D010 be counted in the `3/10` confirmed missing bucket? What are the right outcome and remediation?

### Exercise 4 — Business Non-Applicability

P011 is `STORE_PICKUP` and has no address. Why is it not `FAIL_MISSING`? Does P011 enter the address rule's denominator?

### Exercise 5 — Pending Enrichment

D007 has not finished enrichment and is within deadline. What should the outcome be, and what metadata must be preserved to retry accurately?

### Exercise 6 — Redaction and Raw Access Rights

D008 returns a payload without an address because the evaluator lacks permission. Can we conclude the source address is missing? How do we verify safely?

### Exercise 7 — Reference Outage

D009 lookup fails due to a reference service timeout. If Java catches `Exception` and returns `null`, what happens to the reason and ownership?

### Exercise 8 — Record Counts and Scope

The fixture has 12 orders: 10 `HOME_DELIVERY` and 2 `STORE_PICKUP`. What is the required-address denominator and why?

### Exercise 9 — Counting `SHIP-S1` Outcomes

Count `PASS`, `FAIL_MISSING`, `FAIL_INVALID`, `UNKNOWN`, and `NOT_APPLICABLE` for `SHIP-S1`.

### Exercise 10 — Strict Pass Rate

Compute strict PASS on the required-address eligible population in `SHIP-S1`. May we drop `UNKNOWN` from the denominator and still call it strict pass?

### Exercise 11 — Verified-Only Pass Rate

Compute the PASS ratio across findings with decided PASS/FAIL in `SHIP-S1`. Why does it differ from strict PASS?

### Exercise 12 — Decisive Evidence Coverage

Compute coverage of PASS/confirmed-FAIL results over the 10 HOME orders. Are `UNKNOWN` counts considered reliably decided?

### Exercise 13 — Confirmed Missing and Invalid Separately

D004, D005, D006 are missing; D010 is invalid. Compute confirmed missing rate, invalid rate, and confirmed failures.

### Exercise 14 — Impact of N/A on Ratios

If 90 additional pickup orders arrive needing no address while 10 HOME remain with 3 missing, how do missing/all and missing/required differ?

### Exercise 15 — Source Manifest

If D006 vanishes from the source while Java only iterates over present rows, can a field validator detect the missing record? What expected source input is needed?

### Exercise 16 — Duplicate Order ID

If D001 appears twice after a replay, row count = 13 while distinct logical IDs remain 12. Which gate must block?

### Exercise 17 — `Map.copyOf` and JSON Null

If a Java raw parser puts a JSON null into a `Map` and calls `Map.copyOf`, what happens? What is a safer approach?

### Exercise 18 — `Optional.empty`

Does `Optional.empty` distinguish `KEY_ABSENT` from `EXPLICIT_JSON_NULL`? At which layer is it still useful?

### Exercise 19 — Literal `"null"`

A developer calls `String.valueOf` on Java null before running a required-nonblank check. What string results and what DQ risk arises?

### Exercise 20 — Sentinels `"N/A"` and `"-"`

Can we automatically convert every `"N/A"`, `"-"`, and `"UNKNOWN"` string to null across all fields? What constraints are needed?

### Exercise 21 — Unicode Whitespace

How do `trim`, `strip`, NBSP, and zero-width characters differ? How should normalization policy be controlled?

### Exercise 22 — Sealed Interfaces in Java 17

Explain why `ConfirmedMissing(MissingReason)` and `Unverifiable(UnknownReason)` are safer than a record holding arbitrary status and reason strings.

### Exercise 23 — Contradictory Metadata

`CaptureState=ENRICHMENT_PENDING` yet the payload already contains `deliveryAddress` with text. Should we pick PASS or UNKNOWN? What does the program expect?

### Exercise 24 — Checker Exception

A validator crashes before saving D010's finding. The dashboard shows no `FAIL_INVALID` for D010. May it report PASS? What status must be recorded?

### Exercise 25 — D004 Correction

`SHIP-S2` supplies D004's address. May we `UPDATE` `RUN-S1`'s outcome to PASS? What are the post-correction counts in `SHIP-S2`?

### Exercise 26 — Reference Outage Recovery

D009's lookup service recovers with a FINAL reference. How should a new result be emitted without altering historical `UNKNOWN`?

### Exercise 27 — Pending Past Deadline

D007 remains pending past SLA. Why not rewrite the historical reason to `KEY_ABSENT`? Which rule/incident should be added?

### Exercise 28 — Reason Histogram

If all `FAIL_MISSING` rows are logged as `NULL_REASON`, which distinct remediation paths can dashboards no longer tell apart?

### Exercise 29 — Per-ID Reason Oracle

D005 has its reason changed to `KEY_ABSENT`, alongside `presence=false` and `tokenType=ABSENT`. Outcome and total missing count stay unchanged. Which check catches it?

### Exercise 30 — Oracle vs. Consistency Guard

Why might a guard checking outcome/reason/presence alignment miss someone editing all three fields together, whereas a trusted raw snapshot/oracle catches it?

### Exercise 31 — N/A Marked as Missing

If P011 is assigned `FAIL_MISSING`, how do required metrics break? Which invariant must the gate enforce?

### Exercise 32 — All-Pickup Batch

A batch contains only `STORE_PICKUP`, zero `HOME_DELIVERY`. Should the required-address rate be 0%, 100%, or N/A? Why?

### Exercise 33 — Source FINAL Does Not Mean All References Are FINAL

`SHIP-S1` is FINAL while D007 enrichment is pending and D009 reference is unavailable. Can we publish address-rule PASS for the batch?

### Exercise 34 — PATCH API

In a PATCH endpoint, what can omitted vs. explicit null mean? Why use a versioned endpoint contract instead of guessing?

### Exercise 35 — Privacy-Preserving Evidence

An operator wants to log full addresses for debugging. What minimal fields can replace raw addresses, and when is privileged access needed?

### Exercise 36 — Quarantine and Denominator

D010 invalid type is quarantined. May we remove it from the denominator and compute the required-address pass rate over 9 orders?

### Exercise 37 — Source Event Time vs. Record Time

Explain the difference among `business_effective_at`, `evaluated_at`, and `recorded_at` when a correction arrives late.

### Exercise 38 — SQL–Java Integration

Which keys, versions, token metadata, and metrics must be passed from a Java `Finding` to an SQL store so every cause can be re-verified?

### Exercise 39 — Rule Outcomes and Six-Dimensional Quality

If D001 passes nonblank address, can we conclude the address is accurate, non-duplicated, consistent with the customer profile, and timely? What additional rules are needed?

### Exercise 40 — Designing a General Pipeline

Design a Java 17 pipeline processing 10 million orders/day across multiple sources with conditionally required fields, privacy masking, pending enrichment, reference outages, retries, and corrections. Describe typed results, manifests, schema evolution, metrics, security, auditing, release gates, SLAs, and rollbacks.


### Solutions and Guidance

1. **`Map.get` returns Java null for both absent keys and keys with JSON null.** Check `containsKey` first, preserve payload token kind and source version, and then choose `KEY_ABSENT` or `EXPLICIT_JSON_NULL`.
2. **`payload_key_present=true`, `raw_token_type=STRING`, `FAIL_MISSING`, `BLANK_AFTER_TRIM`.** Rule v1 requires nonblank after strip, yet the original string must not be erased before recording evidence.
3. **No.** D010 is **`FAIL_INVALID / WRONG_JSON_TYPE`**, requiring schema/producer fixes; confirmed missing remains D004/D005/D006 at 3/10.
4. `STORE_PICKUP` makes the rule **`NOT_APPLICABLE`**; P011 is excluded from the required-address denominator of 10 while remaining in the manifest/source denominator of 12 and other rules.
5. **`UNKNOWN / ENRICHMENT_PENDING`.** Store `job_id`, source/evaluation snapshots, watermark, deadline, retry attempts, `evidence_ref`, and authority source.
6. **No**, because the checker only saw redacted data without evidence that the raw source lacked it. Use an authorized secure validator/attestation without leaking PII; retain **`UNKNOWN / POLICY_REDACTED`** until proven.
7. The exception turns into null and may falsely log **`FAIL_MISSING`**. Emit **`UNKNOWN / LOOKUP_UNAVAILABLE`** (for classified timeouts), with retry/backoff and reference owner; unclassified bugs log execution `ERROR`.
8. **10 `HOME_DELIVERY`.** The address rule applies only to HOME; the two N/A PICKUPs do not enter this rule's eligible denominator.
9. `SHIP-S1`: **3 PASS, 3 FAIL_MISSING, 1 FAIL_INVALID, 3 UNKNOWN, 2 NOT_APPLICABLE**, totaling 12 source rows and 10 required.
10. **`3/10 = 30%`.** Do not drop UNKNOWN and still call it strict PASS; `3/7` has a different name and meaning.
11. **`3/(3+3+1) = 3/7 ≈ 42.86%`.** The denominator includes only the 7 findings with proven PASS/FAIL, excluding 3 UNKNOWNs so the ratio appears higher than strict.
12. **`(3+3+1)/10 = 7/10 = 70%`**; `UNKNOWN=3` is undecided PASS/FAIL, not complete evidence.
13. Confirmed missing **`3/10 = 30%`**, invalid **`1/10 = 10%`**, confirmed failures **`4/10 = 40%`**. Each group has different owners and actions.
14. With 10 HOME + 90 PICKUP, missing/all = **`3/100 = 3%`**; missing/required stays **`3/10 = 30%`**. Preserve denominators per conditional applicability.
15. **A field validator cannot detect a nonexistent record.** You need an **expected logical event/order ID manifest** and anti-join / set equality (plus `source FINAL`/cutoff) to detect missing D006.
16. Row count 13 vs. 12 unique IDs must trigger **`BLOCKED_POPULATION` / duplicate logical ID**. Retries never multiply business effects while still auditing attempts.
17. **`Map.copyOf` throws `NullPointerException` because null values are disallowed.** Preserve explicit-null tokens via an immutable field model, JSON AST, or unmodifiable `LinkedHashMap` in fixtures.
18. **No.** `Optional.empty` only expresses an absent value at one layer without giving the reason; use it after provenance is handled, never instead of raw evidence.
19. **Literal string `"null"`**, four characters and nonblank. It can falsely PASS. Never use `String.valueOf` on null when normalizing required addresses.
20. **No.** Sentinels depend on the **field/schema/source contract**; keep raw token, versioned normalized outcome/reason, and never arbitrarily turn valid `0` into missing.
21. Unicode whitespace, NBSP, and zero-width characters obey different rules; `trim`/`strip` do not cover every case. Define **versioned normalization policies and language-specific fixtures** rather than arbitrary ASCII regexes.
22. A typed hierarchy **prevents assigning `UnknownReason` to `ConfirmedMissing` at compile time**; free-form reason strings easily drift or mix taxonomies. Outcome-to-reason mappings become reviewable and testable.
23. **`FAIL_INVALID / SIGNAL_FIELD_CONFLICT`** in the fixture; conflicting metadata and field cannot confidently be PASS or UNKNOWN. Investigate serialization and event ordering.
24. **Never PASS.** The execution slot must be **`ERROR/NOT_RUN`** and the product held/blocked per policy; missing results never mean zero violations.
25. **Never `UPDATE RUN-S1`.** `SHIP-S2` has **4 PASS, 2 FAIL_MISSING, 1 FAIL_INVALID, 3 UNKNOWN, 2 N/A**, keeping 12 IDs with D004 PASS in the new snapshot.
26. Record the FINAL reference snapshot/version and create a **new evaluation run** for D009 under the new evidence; `RUN-S1`'s `UNKNOWN/LOOKUP_UNAVAILABLE` stays in history.
27. Pending past SLA is a **timeliness/deadline breach**; it does not prove the source omitted the field at evaluation time. Emit a timeliness rule FAIL/incident in a new evaluation while preserving original pending status.
28. You lose the distinction among **producer omitted / explicit null / blank** and their respective fixes: fixing schema mapping, fixing form input, or fixing null semantics—leaving owners unclear on what to do.
29. **A per-ID golden oracle / trusted source evidence** catches the mutated D005 even though total `FAIL_MISSING` did not change.
30. Consistency guards only check alignment among **stored fields themselves**, not whether they match the source. Independent oracles, immutable raw snapshots, and signed artifacts verify provenance; an oracle built from actual outputs is similarly weak.
31. Marking N/A as missing breaks required-grain conservation: HOME expects 10, yet `PASS + missing + invalid + unknown` becomes 11 while N/A drops to 1. Gates must verify **fulfillment applicability and denominator conservation**.
32. **`N/A`/undefined**, neither 0% nor 100%. `required=0` means no meaningful delivery-address rate exists; still run other rules for pickups.
33. **No.** Source FINAL only means this source closed; dependencies remain UNKNOWN. Gate is **`BLOCKED_DQ_AND_UNVERIFIED`** due to both confirmed failures and unknowns.
34. PATCH absent can mean `NO_CHANGE`, while explicit null can mean `CLEAR_VALUE` if permitted by contract; meaning depends on endpoint and version, never inferred from generic Java null.
35. Use **pseudonymous event ID, outcome, reason, raw token type, presence bit, snapshot/rule version, trace ID, and `evidence_ref`**. Raw addresses stay behind authenticated, authorized, audited secure evidence paths under least privilege.
36. **No.** D010 remains in the 10 eligible HOME orders, keeping invalid count at 1/10. Quarantine is a disposition action, not a reduction of the source population.
37. **`business_effective_at`**: when the correction takes business effect; **`evaluated_at`**: when the rule executed; **`recorded_at`**: when the system logged the event/evidence. They can differ during replays, backfills, or late corrections.
38. Pass **event ID, tenant/source snapshot, evaluation ID, rule/version, applicability, outcome, reason/version, payload key presence, token kind, capture state, `evaluated_at`, evidence ref/digest, source/reference final**, expected population, and execution status.
39. **No.** Nonblank proves only one rule. You still need accuracy against real addresses, deeper validity, consistency with customer profiles, logical order uniqueness, enrichment timeliness, and manifest completeness.
40. Design a parser preserving raw tokens and presence, typed sealed outcomes + reason taxonomy, expected manifests, conditional eligibility, source/reference versions, dedup/replays, secure evidence storage, bounded retries, quarantine, numerator/denominator + unknown-age monitoring; CI golden/mutation/chaos tests; auth and PII controls; publishing gated by **`source_final` + complete evidence + rule gate**; versioned corrections, rollbacks, and idempotent backfills. Never collapse everything into one bare null from ingest to consumer.

## 13. Pre-Deployment Checklist

- [ ] Define **data product, purpose, consumers, and risk level**.
- [ ] Establish **source schema/versions** and field-meaning contracts.
- [ ] Maintain **logical event ID manifests** independently of observed rows.
- [ ] Maintain **partition/window inventories** and source cutoffs/FINAL flags.
- [ ] Separate **missing records** from **missing values within records**.
- [ ] Never rely on `Map.get` alone to separate absent keys from explicit JSON nulls.
- [ ] Parser preserves **`payload_key_present`, `raw_token_type`, and source capture state**.
- [ ] Never turn `EXPLICIT_NULL` into `KEY_ABSENT` during serialization.
- [ ] Never mark `N/A` based on raw null alone; rely on applicability rules.
- [ ] Define clear outcomes **`PASS/FAIL_MISSING/FAIL_INVALID/UNKNOWN/N/A`**.
- [ ] Track execution statuses **`ERROR/NOT_RUN`** outside record outcomes.
- [ ] Version reason codes and enforce outcome compatibility.
- [ ] Record `KEY_ABSENT`, `EXPLICIT_JSON_NULL`, and `BLANK_AFTER_TRIM` distinctly.
- [ ] Classify `WRONG_JSON_TYPE` as invalid, never confirmed missing.
- [ ] Keep pending enrichment and lookup timeouts as `UNKNOWN` until proven.
- [ ] Never infer privacy redaction means the raw source lacked data.
- [ ] Check for **state metadata conflicting with payloads** rather than guessing a side.
- [ ] Never coerce null into sentinel strings to fool nonblank rules.
- [ ] Define Unicode/string normalization by version and locale.
- [ ] Never treat naive address regexes as proof of accuracy.
- [ ] Never alter source evidence when generating display placeholders.
- [ ] Use a **sealed/typed result model** or equivalent validation at boundaries.
- [ ] Every `Finding` carries event ID, source snapshot, rule version, as-of, and evidence ref.
- [ ] Never log raw addresses/PII into uncontrolled logs, metrics, or tickets.
- [ ] Protect raw evidence with encryption, IAM, retention, and access audits.
- [ ] Exclude `N/A` only from **the relevant field rule's denominator**, not unrelated rules.
- [ ] Strict PASS metric computes **`PASS/required`**, retaining `UNKNOWN` in the denominator.
- [ ] Report confirmed missing, invalid, unknown, and verified-only PASS separately.
- [ ] When `required=0`, report N/A/undefined rather than auto-reporting 100%.
- [ ] Count per reason, not solely per coarse `Outcome`.
- [ ] Maintain golden expectations **per event ID and reason**, independent of actual outputs.
- [ ] Run mutation tests for absent↔null, blank, wrong type, privacy, pending, and timeout.
- [ ] Test missing source IDs, duplicates/replays, and expected inventories.
- [ ] Test state conflicts, not-final sources, and checker `ERROR/NOT_RUN`.
- [ ] Test NULL/0/N/A sentinels and PATCH semantics if APIs are supported.
- [ ] Test rule and applicability version transitions.
- [ ] Quarantine retains event IDs/reasons without shrinking denominators.
- [ ] Apply retry/backoff/circuit breakers **by reason**, never infinite retries.
- [ ] Corrections spawn **new source snapshots and evaluations**, never `UPDATE`ing the past.
- [ ] Store before/after reasons, correction events, recorded/effective times, and actors.
- [ ] Avoid last-arrival-wins when event ordering is unreliable.
- [ ] Enforce policies for UNKNOWN aging, enrichment deadlines, and reference maturity.
- [ ] Maintain rule inventories to distinguish 0 failures from unexecuted checkers.
- [ ] Release gates verify source FINAL, manifest, lineage, failures, and unknowns.
- [ ] Waivers (if any) live in the decision layer without turning outcomes into PASS.
- [ ] Monitor all six `DATA_QUALITY` dimensions beyond the required-address rule.
- [ ] Assign owners for every reason group and incident/remediation SLAs.
- [ ] Enforce retention, privacy redaction, and secure attestation policies.
- [ ] Alert when reason distributions shift anomalously after deploys.
- [ ] Enforce replay/idempotency safeguards and rollback plans.
- [ ] Never declare completion merely because missing count dropped while `UNKNOWN` rose.

**Conclusion:** **Handling missing values without losing root causes** requires preserving **source token, key presence, applicability, outcome, typed reason, snapshot/version, and evidence** as separate facts. In the fixture, **D004 absent, D005 explicit null, and D006 blank** all need data fixes yet stem from different causes; **D007 pending, D008 redacted, and D009 lookup unavailable** cannot yet be declared source-missing; **D010 wrong type** is invalid; and **P011/P012 pickup** need no address. Java 17 models these with **sealed results, records, and reason enums**; PostgreSQL persists per-event evidence and checks denominators. When creating `SHIP-S2` to fix D004, `SHIP-S1` must preserve its historical outcome. In doing so, the system **accurately assesses completeness, validity, and timeliness**, routes remediation properly, prevents false PASS reporting, and preserves full auditability.
