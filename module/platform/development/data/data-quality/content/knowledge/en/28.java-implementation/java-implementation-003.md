# Distinguishing Type Conversion Errors from Business Quality Failures

A system receives the string `"-200"` and converts it successfully to a `long`. Does that result constitute valid payment data? **No.** A negative number is completely valid as a type yet can violate the business rule that **the amount of a PAID payment event must be greater than 0**. Conversely, the string `"12x00"` cannot be converted to an integer; there is no basis to claim this value "exceeds the monetary limit" or is "a negative amount" before the value can even be decoded.

This distinction is the foundation of the lesson **"Distinguishing Type Conversion Errors from Business Quality Failures"** in the **Implementation with Java** chapter of the **DATA_QUALITY** module. The lesson focuses on how to build a Java 17 pipeline with clear responsibilities from **raw input → presence/structure checks → type conversion → business rule checks → cross-record/reference checks → measurement and error handling**. Learners use Java 17 and PostgreSQL SQL to verify completeness, validity, accuracy, consistency, uniqueness, and timeliness without equating **successful parsing** with **good data**.

> **Most important principle:** `NumberFormatException` or `DateTimeParseException` says that **the input could not yet be interpreted under the conversion contract**. A successfully converted `long`/`Instant` only proves **a value of the defined type exists**; it does not prove **the value satisfies business rules, reference sources, or business situations**.

This lesson uses synthetic events containing no personal data or real transactions. Monetary thresholds, reporting dates, and PAID rules serve only for practice; real products must use data contracts approved by the business owner.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish **missing value**, **unparseable syntax**, **type range overflow**, **parsed value violating business rules**, **missing reference evidence**, and **unexecuted check**.
2. Explain boundaries between **transport/schema**, **representation/lexical**, **conversion/type**, **domain/business**, **cross-record/referential**, and **measurement** validation layers.
3. Explain why `"12x00"` is a numeric conversion error, whereas `"-200"` and `"0"` convert cleanly yet FAIL monetary rules.
4. Understand why `"2026-02-30T09:00:00+07:00"` is not a valid calendar date, whereas a valid timestamp outside the window is a **timeliness/business window** error.
5. Use Java 17 `Long.parseLong`, `BigDecimal`, `OffsetDateTime`, `Instant`, `ZoneId`, and `DateTimeFormatter` in the right context.
6. Avoid data loss from `double`, unchecked `intValue()`/`longValue()`, casts, implicit timezones, or implicit-locale parsing.
7. Build `record` data types and structured conversion outcomes, preserving error codes, field names, and raw provenance instead of catching generic `Exception`.
8. Design business rules that run **only when their dependent input values have converted properly**.
9. Separate **field completeness** (NULL/blank) from **conversion failure** (invalid text or overflow) instead of turning both into "business invalid."
10. Preserve multiple independent findings on a single record without **multiplying defective record counts** in reports.
11. Compute `converted_count`, `conversion_error_count`, `business_checked_count`, `business_fail_count`, and **evaluation coverage** with proper denominators.
12. Explain why `business_pass / converted` cannot be advertised as `business_pass / all_raw` when some records failed to parse.
13. Detect referential integrity, uniqueness, and cross-field consistency errors in **post-conversion stages** using authoritative reference sources.
14. Design quarantine/dead-letter, retry/replay, error taxonomy, versioning, and pipeline observability.
15. Write standalone Java 17 code, reconcile results with PostgreSQL staging, and state the limitations of each check layer.
16. Design golden tests, boundary tests, and exercises with solutions covering syntax errors, overflows, timezone shifts, currencies, and business statuses.

## 2. Two Different Questions: "Is It Readable?" vs. "Is It Usable?"

Examine six inputs:

| Raw Value | Target Type | Converts? | Post-Conversion Business Evaluation |
|---|---|---|---|
| `"120000"` | `long` VND | Succeeds | Can PASS if other conditions hold |
| `"12x00"` | `long` VND | **Fails** | Monetary rules not evaluated |
| `"9223372036854775808"` | `long` | **Fails due to overflow** | Domain monetary value not evaluated |
| `"-200"` | `long` | Succeeds | **FAIL** if PAID amount must be >0 |
| `"0"` | `long` | Succeeds | **FAIL** under policy amount >0 |
| `"1000001"` | `long` | Succeeds | **FAIL** if business limit is ≤1,000,000 VND |

Here the **type range** of a signed 64-bit `long` is from \(-2^{63}\) to \(2^{63}-1\). The **business range** in this example is **1 to 1,000,000 VND**. The two ranges are not identical; a value fitting inside `long` **does not authorize** declaring it valid for payment business rules.

Similarly, timestamps:

| Raw Timestamp | Converts to `Instant`? | Business Evaluation |
|---|---|---|
| `2026-12-09T09:05:00+07:00` | Yes | Within 09/12 window in Vietnam |
| `2026-12-09T04:30:00+01:00` | Yes | Equivalent to 10:30 on 09/12 in Vietnam |
| `2026-02-30T09:00:00+07:00` | **No** | Insufficient basis to evaluate window |
| `2026-12-09T09:00:00` | No under **explicit-offset contract** | Never guess timezone |
| `2026-12-08T23:59:59+07:00` | Yes | **Outside** the 09/12 reporting window |

**Conclusion:** `parseSuccess` and `businessRulePass` are **two independent variables** when defining outcomes; business result may be **NOT_EVALUATED** if it depends on an unparsed field. Never force an undetermined result to FALSE just to inflate defective data counts.

## 3. Layered Pipeline and Layer Responsibilities

~~~mermaid
flowchart TD
 A["Raw source payload + source manifest"] --> B["Transport / schema / presence"]
 B --> C{"Required field available?"}
 C -- "No" --> D["MISSING_REQUIRED_FIELD"]
 C -- "Yes" --> E["Lexical format / type conversion"]
 E --> F{"Parse + type range OK?"}
 F -- "No" --> G["CONVERSION_ERROR / OVERFLOW"]
 F -- "Yes" --> H["Typed immutable record"]
 H --> I["Domain / cross-field business rules"]
 I --> J{"Business predicates pass?"}
 J -- "No" --> K["BUSINESS_FAIL + evidence"]
 J -- "Yes" --> L["Reference / cross-record / temporal checks"]
 L --> M{"Authority & rule evaluation complete?"}
 M -- "No" --> N["UNKNOWN / NOT_EVALUATED"]
 M -- "Yes" --> O["PASS or FAIL scoped to rule"]
 D --> P["Outcome ledger / quarantine / metrics"]
 G --> P
 K --> P
 N --> P
 O --> P
~~~

| Layer | Input / Output | Example Defects | Typical Owner |
|---|---|---|---|
| **Transport/schema** | Bytes/JSON → record fields | Malformed JSON, absent field, wrong JSON type | Producer contract / ingest |
| **Presence/completeness** | Does required field have a value? | `customerId="   "`, `amountText=NULL` | Source data owner |
| **Representation** | Input notation / normalization | Ambiguous locale `"1,000"`, Unicode digits | Data contract / adapter |
| **Conversion/type** | `String→long/Instant/enum` | `"12x00"`, overflow, Feb 30 | Parser/adapter + producer |
| **Business rule** | Typed values → predicates | Zero/negative/excess amount, USD in VND-only feed | Business / rule owner |
| **Referential/accuracy** | Compare against authority | Nonexistent Customer ID or wrong entity | MDM/Steward, producer |
| **Cross-record/temporal** | Compare across dataset/sequence | Duplicate key, conflicting states, late arrival | Data platform and business |
| **Execution/observability** | Rule job → evidence | Timeouts, reference outages, consumer lag | DQ runner / platform |

**These layers are observation dimensions, not mutually exclusive errors per record.** One record missing a customer ID and having a bad timestamp can carry two independent findings. Yet you must never emit `BUSINESS_AMOUNT_FAIL` when the amount failed to parse: that rule **had no typed value to evaluate**.

### 3.1. Distinguishing Four States of a Single Field

Suppose `amountText` is a string to convert into integer VND:

- `NULL` or `""`: **MISSING_REQUIRED_FIELD**. This is a completeness/structural error, **do not call it NumberFormatException**.
- `"12x00"`: field is present but **INVALID_INTEGER_TEXT**.
- `"9223372036854775808"`: matches digit pattern yet **OUT_OF_RANGE_LONG**.
- `"-200"`: **CONVERTED**, then **BUSINESS_AMOUNT_NOT_POSITIVE**.
- `"1000001"`: **CONVERTED**, then **BUSINESS_AMOUNT_ABOVE_LIMIT**.
- `"120000"`: **CONVERTED**, though it only PASSes fully if currency, timestamp, customer, status, and other mandatory checks pass.

### 3.2. One Field Can Have Multiple Contracts; Never Assume a Universal Rule

`"-200"` may be valid in a **refund adjustment** or chargeback, yet **invalid** in this lesson's **PAID-only** feed. Likewise, `USD` has no type error (valid `String`) yet violates a **VND-only** contract; in a multi-currency feed, the rule differs. Always record **rule ID, policy version, entity type, and effective time**.

## 4. Data Contract Design for the Example

We simulate **payment events recorded in the 2026-12-09 window in `Asia/Ho_Chi_Minh` time**. Inputs are strings from `PAYMENT_API`; targets are typed records in Java 17.

| Raw Field | Target Type | Conversion Contract | Post-Conversion Business Rule |
|---|---|---|---|
| `eventId` | `String` | Present, source identifier | Unique key within window and tenant (checked across dataset) |
| `customerId` | `String` | Keep raw and normalize per policy | Required nonblank; referential check after MDM |
| `amountText` | `long` | ASCII digits with optional minus sign; fits in `long` | Amount from **1 to 1,000,000 VND** |
| `currency` | `String` | Do not force enum before domain check | **VND** in this feed |
| `eventAtText` | `Instant` | ISO 8601 with **UTC offset**, valid date | On **2026-12-09** in Vietnam |
| `status` | `String` | Raw string preserved | Must be **PAID** since feed publishes paid events only |

The 1,000,000 VND cap is an **academic synthetic threshold**, not a universal payment threshold. An amount outside that cap does not imply fraud; it is simply a **feed contract violation** until verified.

### 4.1. Window Boundaries by Instant

The 2026-12-09 window in `Asia/Ho_Chi_Minh` corresponds to the **half-open interval**:

\[
t\in
[\text{2026-12-08T17:00:00Z},\
\text{2026-12-09T17:00:00Z}).
\]

Thus `2026-12-09T00:00:00+07:00` is valid at the start of the window and `2026-12-09T23:59:59+07:00` is valid right before the end. A timestamp with a different offset still PASSes if its `Instant` lies inside that interval.

Never check the window with `eventAtText.startsWith("2026-12-09")`: that operates on **string representation** and misclassifies across offsets/timezones.

### 4.2. Type Conversion Does Not Verify Business Truth

A well-formed Customer ID `C001` does not prove the customer exists or was accurately assigned by the source. `Long.parseLong` does not verify the payment settled, and `OffsetDateTime.parse` does not verify the event timestamp was signed by a trusted system or delivered on time. **Accuracy, referential integrity, consistency, and timeliness** require downstream evidence/authority.

## 5. Sample Data: 18 Events with Clear Classification Outcomes

Source `PAYMENT_API` publishes **18 raw events** in manifest `PAY-20261209-CLOSED`. Each event has the six fields from section 4; fields with no differences shown take default values:

~~~text
currency      = VND
eventAtText   = 2026-12-09T10:00:00+07:00
status        = PAID
customerId    = C<event number>
~~~

The manifest is treated as closed in the **fixture**, though closing a source in production must be proven by publisher/watermark evidence.

| ID | amountText | Non-Default Fields | Expected Outcome |
|---|---|---|---|
| R01 | `120000` | eventAt `09:05+07` | **PASS** |
| R02 | `480000` | eventAt `23:59:59+07` | **PASS** |
| R03 | `1` | eventAt `00:00:00+07` | **PASS** |
| R04 | `999999` | eventAt `12:15+07` | **PASS** |
| R05 | `250000` | eventAt `04:30+01` (equals `10:30+07`) | **PASS** |
| R06 | `15000` | eventAt `17:45+07` | **PASS** |
| R07 | `750000` | eventAt `20:00+07` | **PASS** |
| **R08** | `12x00` | — | **CONVERSION_ERROR / INVALID_INTEGER_TEXT** |
| **R09** | `9223372036854775808` | — | **CONVERSION_ERROR / OUT_OF_RANGE_LONG** |
| **R10** | `600` | eventAt `2026-02-30T09:00:00+07:00` | **CONVERSION_ERROR / INVALID_OFFSET_DATETIME** (Feb 30 does not exist) |
| **R11** | `700` | eventAt `2026-12-09T09:00:00` missing offset | **CONVERSION_ERROR / MISSING_OFFSET** |
| **R12** | `0` | — | **BUSINESS_FAIL / AMOUNT_NOT_POSITIVE** |
| **R13** | `-200` | — | **BUSINESS_FAIL / AMOUNT_NOT_POSITIVE** |
| **R14** | `500` | currency `USD` | **BUSINESS_FAIL / UNSUPPORTED_CURRENCY** |
| **R15** | `600` | customerId three spaces | **BUSINESS_FAIL / CUSTOMER_ID_REQUIRED** |
| **R16** | `800` | eventAt `2026-12-08T23:59:59+07:00` | **BUSINESS_FAIL / OUTSIDE_BUSINESS_DAY** |
| **R17** | `900` | status `CANCELLED` | **BUSINESS_FAIL / STATUS_NOT_PAID** |
| **R18** | `1000001` | — | **BUSINESS_FAIL / AMOUNT_ABOVE_LIMIT** |

Record totals:

| Terminal Record Category | Raw Records | Meaning |
|---|---:|---|
| **PASS** | **7** | Converted cleanly, all local business rules in fixture PASS |
| **CONVERSION_ERROR** | **4** | Raw value present, cannot convert to target type |
| **BUSINESS_FAIL** | **7** | Converted cleanly, violates local business contract |
| **Total** | **18** | Each raw event appears once |

This lesson **intentionally has no** record with two simultaneous conversion errors or two business errors, keeping counts clear. Production must support **multiple findings per record**, keeping terminal categories and grain-specific counts distinct. A PASS here is also only **PASS on the stated local rules**, not certification of Customer MDM, ledger settlement, global dedup, or external data accuracy.

## 6. Error Taxonomy and Conditions Sufficient for Conclusions

A versioned taxonomy stops teams from using a vague `"invalid data"` string:

| Reason Code | Layer | Condition | Can Conclude Business FAIL? |
|---|---|---|---|
| `MISSING_REQUIRED_FIELD` | Presence/completeness | Required field NULL/blank | Score only rules independent of that field |
| `INVALID_INTEGER_TEXT` | Conversion | Amount contains invalid pattern characters | **No** amount business scoring |
| `OUT_OF_RANGE_LONG` | Conversion | Integer text outside signed 64-bit | **No** amount business scoring |
| `INVALID_OFFSET_DATETIME` | Conversion | Cannot parse ISO datetime with offset | **No** business window scoring |
| `AMOUNT_NOT_POSITIVE` | Business | Typed amount ≤0 | **Yes**, if contract >0 |
| `AMOUNT_ABOVE_LIMIT` | Business | Typed amount >1,000,000 | **Yes**, if contract has cap |
| `UNSUPPORTED_CURRENCY` | Business | Currency other than VND | **Yes**, per VND-only policy |
| `CUSTOMER_ID_REQUIRED` | Completeness/business | Blank customer ID | **Yes** per contract, not a conversion error |
| `OUTSIDE_BUSINESS_DAY` | Timeliness/business | Typed instant outside window day | **Yes** if day rule applies |
| `STATUS_NOT_PAID` | Business state | Status other than PAID | **Yes** in PAID-only feed |
| `UNKNOWN_CUSTOMER_REFERENCE` | Reference | MDM unsealed/missing | **Not yet**, requires authority |
| `DUPLICATE_EVENT_KEY` | Cross-record | Duplicate ID at grain | **Possibly**, per idempotency contract |
| `CHECK_TIMEOUT` | Execution | Validator incomplete | **Never** infer data FAIL |
| `NOT_EVALUATED_DEPENDENCY` | Execution | Conversion/authority precondition unmet | **Never** infer data FAIL |

**Every layer's error code must travel with `rule_id`, `policy_version`, and `reason_code`.** If one interface views `CUSTOMER_ID_REQUIRED` as a business-contract failure while a dashboard views it as completeness, both must still share **the same evidence** and avoid counting it as two separate affected records.

### 6.1. Never Catch All Exceptions and Log "Bad Data"

In Java, `NumberFormatException` and `DateTimeParseException` can usually be interpreted as **field conversion failures** once parser and input contract are clear. However, `SQLException`, `OutOfMemoryError`, `InterruptedException`, or a `NullPointerException` bug in code are **execution/implementation failures**, not source data defects. Never write:

~~~java
try {
    // parse, query reference, call remote service, evaluate
} catch (Exception ex) {
    return "BUSINESS_INVALID"; // Wrong: hides program/infrastructure bugs.
}
~~~

Catch **specific exceptions at exact boundaries**, preserve correlation IDs, and route to the proper investigation channel. In particular, never catch `Throwable` to turn OOMs or interrupts into bad data.


## 7. Java 17 Design: Preserve Raw, Produce Typed Objects, Return Structured Errors

Code like this destroys a critical boundary:

~~~java
// NOT RECOMMENDED.
long amount = Long.parseLong(rawAmount);
if (amount <= 0) throw new NumberFormatException(
    "Business amount must be positive");
~~~

`NumberFormatException` should mean **the string cannot be interpreted as a number**, not **we have a valid numeric type that violates a business rule**. Throwing parser exceptions for business rules misleads dashboards and misroutes retries.

A cleaner design:

~~~text
RawEvent (source string fields, immutable)
    |
    | parse/type check; precise failure codes
    v
ConversionResult
    +-- Rejected(findings: INVALID_INTEGER / OVERFLOW / BAD_TIME)
    |
    +-- Parsed(TypedEvent)
             |
             | evaluate domain predicates
             v
         BusinessResult(findings)
             +-- PASS
             +-- BUSINESS_FAIL
~~~

A `TypedEvent` does not automatically mean `qualityApproved=true`. It only proves fields **converted cleanly**. Only after rule and reference checks can quality outcomes be published for the proper scope.

### 7.1. Choosing the Right Data Types

| Field | Java 17 Type | Reason |
|---|---|---|
| Integer VND money | `long` or `BigDecimal` | `long` if always whole VND; `BigDecimal` if fractional scales or other currencies exist |
| Business IDs | `String` | Preserves leading zeros/namespaces; never parse IDs as numbers |
| Event-time | `Instant` | Compares absolute instants |
| Input with offset | `OffsetDateTime` | Parses datetime requiring explicit UTC offset |
| Business window date | `LocalDate` and `ZoneId` | Evaluates date in contract timezone |
| Currency/status | `String` prior to domain validation | String tokens do not guarantee domain enum membership |
| Finding | `record Finding(layer,field,code)` | Structured, groupable results |
| Conversion | `sealed interface` and `record` | Avoids using bare `null` to signal failure |

Keep raw snapshots or raw-event references separately for audit. Normalizations like trim or case folding need explicit policies and preserved raw provenance so malformed representations remain traceable.

### 7.2. Never Let Exceptions Drive the Entire Pipeline

Each converter catches only **expected boundary exceptions**, such as `NumberFormatException` for integers and `DateTimeParseException` for datetimes. When one field fails, **independent** conversion errors on other fields can still be collected, while rules needing the missing typed value must not execute.

Across a batch, one record's parse error goes to `quarantine/parse_error_ledger` without discarding results for other records, unless the contract mandates transaction-level fail-fast. If one record has **both an independent business error and a type error on another field**, record full dependency-aware evidence without inflating the affected-record count.

## 8. Java 17 Example: 18 Events, Converter, and Business Validator

`TypeVsBusinessQualityDemo.java` uses **standard JDK 17** with no external libraries. `record`, `sealed interface`, and `Stream.toList()` are built into Java 17. The code here is **educational code, not executed during STEP 4**; the output shown below is the expected output for learners to verify.

The model separates `RawEvent`, `TypedEvent`, `Conversion`, and `BusinessResult`. The converter **never checks `amount>0` or `status==PAID`**; the business validator **never reparses raw strings**. For missing amount/date inputs, the code emits a separate `MISSING_REQUIRED_FIELD`; the current 18-row dataset has no missing amount/date cases, though it has a blank Customer ID at the business completeness layer.


### 8.1. Standalone Java 17 Source Code

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public final class TypeVsBusinessQualityDemo {

    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    static final LocalDate BUSINESS_DAY =
        LocalDate.of(2026,12,9);

    static final long AMOUNT_LIMIT_VND = 1_000_000L;

    static final Instant WINDOW_START =
        BUSINESS_DAY.atStartOfDay(BUSINESS_ZONE).toInstant();

    static final Instant WINDOW_END =
        BUSINESS_DAY.plusDays(1)
            .atStartOfDay(BUSINESS_ZONE).toInstant();

    record RawEvent(
        String eventId,
        String customerId,
        String amountText,
        String currency,
        String eventAtText,
        String status
    ) {}

    record TypedEvent(
        RawEvent source,
        long amountVnd,
        Instant occurredAt
    ) {}

    record Finding(
        String layer,
        String field,
        String reasonCode
    ) {}

    sealed interface Conversion
        permits Parsed, Rejected {}

    record Parsed(TypedEvent value) implements Conversion {}

    record Rejected(
        String eventId,
        List<Finding> findings
    ) implements Conversion {}

    record BusinessResult(
        String eventId,
        List<Finding> findings
    ) {
        boolean passed() {
            return findings.isEmpty();
        }
    }

    static RawEvent row(
        String id,String customer,String amount,
        String currency,String time,String status
    ) {
        return new RawEvent(
            id,customer,amount,currency,time,status
        );
    }

    static List<RawEvent> fixture() {
        String regular="2026-12-09T10:00:00+07:00";

        return List.of(
            row("R01","C001","120000","VND",
                "2026-12-09T09:05:00+07:00","PAID"),
            row("R02","C002","480000","VND",
                "2026-12-09T23:59:59+07:00","PAID"),
            row("R03","C003","1","VND",
                "2026-12-09T00:00:00+07:00","PAID"),
            row("R04","C004","999999","VND",
                "2026-12-09T12:15:00+07:00","PAID"),
            row("R05","C005","250000","VND",
                "2026-12-09T04:30:00+01:00","PAID"),
            row("R06","C006","15000","VND",
                "2026-12-09T17:45:00+07:00","PAID"),
            row("R07","C007","750000","VND",
                "2026-12-09T20:00:00+07:00","PAID"),
            row("R08","C008","12x00","VND",
                regular,"PAID"),
            row("R09","C009","9223372036854775808",
                "VND",regular,"PAID"),
            row("R10","C010","600","VND",
                "2026-02-30T09:00:00+07:00","PAID"),
            row("R11","C011","700","VND",
                "2026-12-09T09:00:00","PAID"),
            row("R12","C012","0","VND",
                regular,"PAID"),
            row("R13","C013","-200","VND",
                regular,"PAID"),
            row("R14","C014","500","USD",
                regular,"PAID"),
            row("R15","   ","600","VND",
                regular,"PAID"),
            row("R16","C016","800","VND",
                "2026-12-08T23:59:59+07:00","PAID"),
            row("R17","C017","900","VND",
                regular,"CANCELLED"),
            row("R18","C018","1000001","VND",
                regular,"PAID")
        );
    }

    static Conversion convert(RawEvent raw) {
        List<Finding> errors=new ArrayList<>();

        Long parsedAmount=null;
        Instant parsedTime=null;

        String amount=raw.amountText()==null
            ? "" : raw.amountText().trim();

        // Lexical contract: ASCII decimal,
        // optional minus; no commas, plus, decimals.
        if (amount.isEmpty()) {
            errors.add(new Finding(
                "PRESENCE","amountText",
                "MISSING_REQUIRED_FIELD"));
        } else if (!amount.matches("-?[0-9]+")) {
            errors.add(new Finding(
                "CONVERSION","amountText",
                "INVALID_INTEGER_TEXT"));
        } else {
            try {
                parsedAmount=Long.parseLong(amount);
            } catch (NumberFormatException overflow) {
                errors.add(new Finding(
                    "CONVERSION","amountText",
                    "OUT_OF_RANGE_LONG"));
            }
        }

        String time=raw.eventAtText()==null
            ? "" : raw.eventAtText().trim();

        if (time.isEmpty()) {
            errors.add(new Finding(
                "PRESENCE","eventAtText",
                "MISSING_REQUIRED_FIELD"));
        } else {
            boolean hasExplicitOffset =
                time.endsWith("Z")
                || time.matches(
                    ".*[+-][0-9]{2}:[0-9]{2}$");

            if (!hasExplicitOffset) {
                errors.add(new Finding(
                    "CONVERSION","eventAtText",
                    "MISSING_OFFSET"));
            } else {
                try {
                    parsedTime=OffsetDateTime.parse(
                        time,
                        DateTimeFormatter.ISO_OFFSET_DATE_TIME
                    ).toInstant();
                } catch (DateTimeParseException badTime) {
                    errors.add(new Finding(
                        "CONVERSION","eventAtText",
                        "INVALID_OFFSET_DATETIME"));
                }
            }
        }

        if (!errors.isEmpty()) {
            return new Rejected(
                raw.eventId(),List.copyOf(errors));
        }

        return new Parsed(new TypedEvent(
            raw,
            Objects.requireNonNull(parsedAmount).longValue(),
            Objects.requireNonNull(parsedTime)
        ));
    }

    static BusinessResult checkBusiness(TypedEvent data) {
        RawEvent raw=data.source();
        List<Finding> findings=new ArrayList<>();

        if (data.amountVnd()<=0) {
            findings.add(new Finding(
                "BUSINESS","amountVnd",
                "AMOUNT_NOT_POSITIVE"));
        }

        if (data.amountVnd()>AMOUNT_LIMIT_VND) {
            findings.add(new Finding(
                "BUSINESS","amountVnd",
                "AMOUNT_ABOVE_LIMIT"));
        }

        if (!"VND".equals(raw.currency())) {
            findings.add(new Finding(
                "BUSINESS","currency",
                "UNSUPPORTED_CURRENCY"));
        }

        if (raw.customerId()==null
            || raw.customerId().isBlank()) {
            findings.add(new Finding(
                "COMPLETENESS","customerId",
                "CUSTOMER_ID_REQUIRED"));
        }

        if (!"PAID".equals(raw.status())) {
            findings.add(new Finding(
                "BUSINESS","status",
                "STATUS_NOT_PAID"));
        }

        if (data.occurredAt().isBefore(WINDOW_START)
            || !data.occurredAt().isBefore(WINDOW_END)) {
            findings.add(new Finding(
                "TIMELINESS","occurredAt",
                "OUTSIDE_BUSINESS_DAY"));
        }

        return new BusinessResult(
            raw.eventId(),List.copyOf(findings)
        );
    }

    static String pct(int numerator,int denominator) {
        if (denominator==0) return "N/A";

        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2,RoundingMode.HALF_UP
            ).toPlainString()+"%";
    }

    static void require(
        long actual,long expected,String label
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                label+": expected="+expected
                +", actual="+actual);
        }
    }

    static void expectState(
        Map<String,String> states,
        String id,String expected
    ) {
        if (!expected.equals(states.get(id))) {
            throw new AssertionError(
                "Wrong state for "+id+
                ": expected="+expected+
                ", actual="+states.get(id));
        }
    }

    static void expectFinding(
        Map<String,List<Finding>> evidence,
        String id,String expectedCode
    ) {
        boolean found=evidence.getOrDefault(
            id,List.of()).stream().anyMatch(
                f -> expectedCode.equals(f.reasonCode()));

        if (!found) {
            throw new AssertionError(
                "Missing evidence "+id+":"+expectedCode);
        }
    }

    public static void main(String[] args) {
        List<RawEvent> input=fixture();

        Map<String,String> terminalStates =
            new LinkedHashMap<>();
        Map<String,List<Finding>> evidence =
            new LinkedHashMap<>();

        int parsed=0;
        int conversionError=0;
        int presenceReject=0;
        int businessPass=0;
        int businessFail=0;
        long acceptedAmountVnd=0;

        for (RawEvent raw : input) {
            Conversion conversion=convert(raw);
            String state;
            List<Finding> findings;

            if (conversion instanceof Rejected rejected) {
                findings=rejected.findings();

                boolean conversionProblem=findings.stream()
                    .anyMatch(f ->
                        "CONVERSION".equals(f.layer()));

                if (conversionProblem) {
                    conversionError++;
                    state="CONVERSION_ERROR";
                } else {
                    presenceReject++;
                    state="MISSING_REQUIRED_FIELD";
                }

                // Dependent business rules are NOT_EVALUATED
                // when their typed values do not exist.
            } else if (conversion instanceof Parsed accepted) {
                parsed++;

                BusinessResult business=
                    checkBusiness(accepted.value());
                findings=business.findings();

                if (business.passed()) {
                    businessPass++;
                    state="PASS";
                    acceptedAmountVnd=Math.addExact(
                        acceptedAmountVnd,
                        accepted.value().amountVnd());
                } else {
                    businessFail++;
                    state="BUSINESS_FAIL";
                }
            } else {
                throw new IllegalStateException(
                    "Unrecognized conversion result");
            }

            if (terminalStates.putIfAbsent(
                raw.eventId(),state)!=null) {
                throw new IllegalArgumentException(
                    "Duplicate fixture event ID");
            }

            evidence.put(
                raw.eventId(),List.copyOf(findings));
        }

        require(input.size(),18,"raw records");
        require(parsed,14,"converted records");
        require(conversionError,4,"conversion errors");
        require(presenceReject,0,"missing parse fields");
        require(businessPass,7,"business PASS");
        require(businessFail,7,"business FAIL");
        require(
            parsed+conversionError+presenceReject,
            input.size(),"conversion partition");
        require(
            businessPass+businessFail,
            parsed,"business evaluation conservation");
        require(
            acceptedAmountVnd,2_615_000L,
            "accepted amount sum");

        for (int n=1;n<=7;n++) {
            expectState(
                terminalStates,
                String.format(Locale.ROOT,"R%02d",n),
                "PASS");
        }
        for (int n=8;n<=11;n++) {
            expectState(
                terminalStates,
                String.format(Locale.ROOT,"R%02d",n),
                "CONVERSION_ERROR");
        }
        for (int n=12;n<=18;n++) {
            expectState(
                terminalStates,
                String.format(Locale.ROOT,"R%02d",n),
                "BUSINESS_FAIL");
        }

        expectFinding(
            evidence,"R08","INVALID_INTEGER_TEXT");
        expectFinding(
            evidence,"R09","OUT_OF_RANGE_LONG");
        expectFinding(
            evidence,"R10","INVALID_OFFSET_DATETIME");
        expectFinding(
            evidence,"R11","MISSING_OFFSET");
        expectFinding(
            evidence,"R12","AMOUNT_NOT_POSITIVE");
        expectFinding(
            evidence,"R13","AMOUNT_NOT_POSITIVE");
        expectFinding(
            evidence,"R14","UNSUPPORTED_CURRENCY");
        expectFinding(
            evidence,"R15","CUSTOMER_ID_REQUIRED");
        expectFinding(
            evidence,"R16","OUTSIDE_BUSINESS_DAY");
        expectFinding(
            evidence,"R17","STATUS_NOT_PAID");
        expectFinding(
            evidence,"R18","AMOUNT_ABOVE_LIMIT");

        System.out.printf(Locale.ROOT,
            "raw=%d parsed=%d conversion_error=%d "+
            "presence_reject=%d%n",
            input.size(),parsed,conversionError,presenceReject);

        System.out.printf(Locale.ROOT,
            "business_checked=%d pass=%d "+
            "business_fail=%d%n",
            parsed,businessPass,businessFail);

        System.out.printf(Locale.ROOT,
            "business_pass_given_checked=%d/%d=%s%n",
            businessPass,parsed,
            pct(businessPass,parsed));

        System.out.printf(Locale.ROOT,
            "known_pass_all_raw=%d/%d=%s "+
            "not_business_evaluated=%d/%d=%s%n",
            businessPass,input.size(),
            pct(businessPass,input.size()),
            conversionError+presenceReject,input.size(),
            pct(conversionError+presenceReject,input.size()));

        System.out.printf(Locale.ROOT,
            "accepted_amount_sum_vnd=%d%n",
            acceptedAmountVnd);
    }
}
~~~

### 8.2. Expected Output

~~~text
raw=18 parsed=14 conversion_error=4 presence_reject=0
business_checked=14 pass=7 business_fail=7
business_pass_given_checked=7/14=50.00%
known_pass_all_raw=7/18=38.89% not_business_evaluated=4/18=22.22%
accepted_amount_sum_vnd=2615000
~~~

Assertions catch accidental fixture edits or double-counted results. `accepted_amount_sum_vnd=2,615,000` is the sum of **the seven events that PASSED local rules**, not actual settled money and excluding rejected or unverified events.

### 8.3. Why Are the Two Exception Handlers Separated?

- `Long.parseLong` runs **after** the lexical pattern check. R08 is `INVALID_INTEGER_TEXT`; R09 has a valid lexical pattern yet exceeds signed `long`, becoming `OUT_OF_RANGE_LONG`.
- `OffsetDateTime.parse` runs only when non-empty text shows an explicit UTC offset. R11 lacks an offset so no local zone is guessed. R10 has an offset yet Feb 30 is invalid, so the parser returns `INVALID_OFFSET_DATETIME`.
- R12/R13 parse into valid `long`s, and the **business checker** catches non-positive amounts.
- R05 has offset `+01:00`, which corresponds as an `Instant` to 10:30 in `Asia/Ho_Chi_Minh`; it is not penalized merely for not literally saying `+07:00`.
- Every finding preserves field and layer. If two fields fail parsing, the converter returns a **list of errors** instead of stopping after the first.

**Demo limitations:** checking offsets via regex is only an **offset-presence layer**, while the ISO parser checks syntax and calendar validity. Other ISO offset forms like `+07` or `+0700` may need separate policies; do not claim the demo accepts all ISO 8601 variants. `trim()` and `String.isBlank()` handle Unicode differently than PostgreSQL's default `btrim()`; the example uses only ASCII spaces.

### 8.4. What Must Improve Before Production

This code checks local field/domain rules on synthetic data without a schema registry, MDM, settlement ledger, event dedup, streaming backpressure, or persistent error ledger. It also classifies rejected records under **one terminal category** even when holding **multiple findings**; cases with both PRESENCE and CONVERSION errors require dashboards to show both root causes rather than losing details behind a single summary label. In production, **terminal evaluations, per-field findings, and dependent-rule `NOT_EVALUATED` states** must remain cleanly separated.

When conversion fails, rules **depending on amount/Instant** are not evaluated; however, **independent** rules like Customer ID completeness or status vocabulary can still run on raw fields under a clear policy. "Do not evaluate dependent rules" **does not mean discarding other provable check information**.


## 9. Metrics with the Right Denominator: Never Drop Conversion Errors from the Population

The fixture has **18 raw records**, **14 converted cleanly**, and **4 rejected during conversion**. Among the 14 typed records, **7 PASS** and **7 BUSINESS_FAIL**.

| Metric | Formula | Value | Interpretation |
|---|---|---:|---|
| Conversion success | 14/18 | **77.78%** | Have valid typed amount and time |
| Conversion error | 4/18 | **22.22%** | Text present but unconvertible |
| Business evaluation coverage | 14/18 | **77.78%** | Have typed inputs for local rules |
| Business PASS among evaluated | 7/14 | **50.00%** | Within scored records |
| Business FAIL among evaluated | 7/14 | **50.00%** | Within scored records |
| Known business PASS across raw | 7/18 | **38.89%** | Proven local PASS |
| Known business FAIL across raw | 7/18 | **38.89%** | Proven local FAIL |
| Business not evaluated across raw | 4/18 | **22.22%** | Lacking typed inputs |

Record-grain conservation equation:

\[
18 = 7\ \mathrm{PASS}
   + 7\ \mathrm{BUSINESS\_FAIL}
   + 4\ \mathrm{CONVERSION\_ERROR}.
\]

**Do not take `7/14 = 50%` and claim "50% of all source data passed business rules."** Four raw events were never business-evaluated due to type errors. You may also publish **accepted-as-local-valid rate = 7/18 = 38.89%**, noting the remaining 11 events **are not homogeneous**: 7 have confirmed business failures and 4 remain unchecked.

### 9.1. Logical Bounds for Unresolved Results

Suppose all four conversion errors are fixed by the producer/correction enough to undergo business evaluation later, keeping the 18 logical events and rule applicability unchanged. The final PASS share must lie within:

\[
\frac{7}{18}
\leq \mathrm{ResolvedBusinessPassShare}
\leq \frac{7+4}{18}.
\]

That is **38.89% to 61.11%**. This is a **logical bound**, not a statistical confidence interval or a forecast that the four errors will necessarily pass once fixed. A record that remains uninterpretable stays rejected with its business status UNKNOWN.

### 9.2. Affected Records Differ from Finding Count

One record can hold **multiple independent business errors**:

~~~text
event=R20
conversion=SUCCESS
business_findings=[
  AMOUNT_NOT_POSITIVE,
  UNSUPPORTED_CURRENCY,
  CUSTOMER_ID_REQUIRED
]
~~~

That is **one affected event** yet **three rule findings**. Distinguish:

- `affected_event_count`: distinct logical event keys.
- `business_finding_count`: distinct event/rule/version combinations.
- `conversion_error_event_count`: events with at least one conversion error.
- `conversion_field_error_count`: unparseable fields.
- `business_rule_coverage`: completed applicable rule evaluations divided by planned applicable rule evaluations.
- `not_evaluated_dependency_count`: rules skipped due to missing typed input or reference.

Never multiply affected-record counts by finding counts. When an event retries, do not count attempts as unique events. When a correction creates a new version, preserve lineage and policy-defined deduplication.

### 9.3. Every Result Belongs to the Right Snapshot and Generation

Minimum evaluation ledger fields:

~~~text
source_event_id, source_version, raw_snapshot_id
parse_policy_version, business_rule_version
evaluation_generation, attempt_number
conversion_outcome, business_outcome
reason_codes, evaluated_at, source_owner
superseded_evaluation_id, correction_event_id
~~~

If event R09 overflows on the first run and an approved correction fixes the value later, retain **two evaluation generations** without overwriting history or counting them as two distinct orders.

## 10. Missing Fields Differ from Malformed Formats: Preserve JSON Distinctions

The following raw payloads carry different meanings:

~~~json
{"eventId":"R21","amountText":null}
~~~

~~~json
{"eventId":"R22"}
~~~

~~~json
{"eventId":"R23","amountText":""}
~~~

~~~json
{"eventId":"R24","amountText":"null"}
~~~

| Input | Condition | Cause |
|---|---|---|
| Property absent | `MISSING_PROPERTY` | Schema/transport |
| JSON null | `MISSING_REQUIRED_VALUE` | Presence/completeness |
| Empty string | `BLANK_REQUIRED_VALUE` | Representation/completeness |
| Literal string `"null"` | `INVALID_INTEGER_TEXT` | Conversion, not JSON null |

A JSON mapper might accidentally turn JSON null into the string `"null"` via `String.valueOf`, destroying provenance. Preserve **property absent vs. present-null vs. present-string** metadata before the converter runs. If JSON holds an object instead of a string:

~~~json
{"eventId":"R25","amountText":{"value":120000}}
~~~

the first error is **SCHEMA_TYPE_MISMATCH**, not `NumberFormatException`. Never coerce `Map.toString()` into text to fake a raw contract field.

### 10.1. Do Not Use Exceptions to Replace Required-Field Validation

~~~java
// Not recommended if null is unclassified.
long amount = Long.parseLong(raw.amountText());

// Separate completeness first, then parse.
String text = raw.amountText();
if (text == null || text.isBlank()) {
    // MISSING_REQUIRED_FIELD
} else {
    // Explicit lexical and numeric conversion contract.
}
~~~

`String.isBlank()` and `String.trim()` are not identical across all Unicode characters. PostgreSQL's default `btrim()` also differs in rules. Align normalization policies across Java, SQL, and producers; the fixture uses ASCII spaces for transparency.

### 10.2. Independent Errors Can Still Be Confirmed When Another Field Fails Conversion

If `amountText="abc"` while `currency="USD"`:

- `INVALID_INTEGER_TEXT` is confirmed at conversion.
- `UNSUPPORTED_CURRENCY` can still be confirmed independently if it does not depend on amount.
- `AMOUNT_NOT_POSITIVE` and `AMOUNT_ABOVE_LIMIT` are **not evaluated** because no typed amount exists.
- `OUTSIDE_BUSINESS_DAY` can still be evaluated if timestamp parses cleanly.
- A terminal record may be `REJECTED`, yet findings must retain **PASS/FAIL/NOT_EVALUATED per rule**.

Conversely, if amount is 0 while timestamp is corrupt, you can confirm `AMOUNT_NOT_POSITIVE` while business-day outcome stays unknown. Use **dependency-aware evaluation** rather than collapsing all details into one `isValid` boolean.


## 11. Money, Type Ranges, and Precision: `long` Does Not Replace `BigDecimal`

Choosing the wrong numeric type can **create fake conversion errors** or **hide business violations**. Before choosing `int`, `long`, `BigDecimal`, or `double`, know the unit, scale, range, currency, and rounding rules.

### 11.1. Integer VND with `long`

When the contract specifies **whole VND with no decimals**, signed `long` can fit:

~~~java
long amount = Long.parseLong("120000");
boolean typeValid = true;
boolean businessValid =
    amount > 0 && amount <= 1_000_000L;
~~~

`Long.parseLong("-200")` succeeds, yet `businessValid=false`. `Long.parseLong("9223372036854775808")` throws `NumberFormatException` for exceeding signed 64-bit. `Integer.parseInt("5000000000")` also fails even though that number fits in `long`; if the converter picks too narrow a type, that is a contract design bug, not proof the producer sent an invalid amount.

### 11.2. Use `BigDecimal` When Scale and Decimals Exist

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");
BigDecimal exact = a.add(b); // 0.3

BigDecimal rawAmount = new BigDecimal("1000.00");
long vnd = rawAmount
    .setScale(0, RoundingMode.UNNECESSARY)
    .longValueExact(); // 1000
~~~

`BigDecimal` from string avoids common `double` binary precision errors. Still, two contracts differ:

- Contract `amountText` allowing only integer notation `-?[0-9]+`: literal `"1000.00"` must be rejected at the **representation layer**, even though `BigDecimal` can parse it.
- Contract allowing decimal scale 2 converted to whole VND **only when fractional digits are 0**: `"1000.00"` can be valid.

Never leverage a library's broader parsing flexibility to **silently widen the input contract**.

### 11.3. Conversions That Silently Lose Data

~~~java
// Do not use as storage for financial money requiring exactness.
double sum = 0.1 + 0.2;

// Can silently truncate fractional parts:
long truncated = new BigDecimal("1000.90").longValue();
// truncated = 1000

// Rejects fractional truncation or overflow:
long exactInteger =
    new BigDecimal("1000.00").longValueExact();
~~~

`longValueExact()` throws `ArithmeticException` if non-integer or out of range: that is a **conversion/representation contract** error, not proof of a business upper bound. If a rounding policy exists, specify `RoundingMode`, currency scale, rounding stage, owner, and version; never apply `HALF_UP` automatically to "fix" inputs.

### 11.4. Locale Must Be Specified Explicitly

`"1,234"` can mean one thousand two hundred thirty-four or one point two three four depending on locale. `"1.234"` is similarly ambiguous. For machine-to-machine APIs, use a **canonical representation** instead of guessing the JVM locale. If UIs parse regional formats, use a parser with explicit `Locale`, grouping policy, and separator tests; keep raw values for audit.

### 11.5. Aggregation Overflow Is Not an Individual Input Error

Even when every amount is under 1 million VND, summing a massive number of records can overflow `long`:

~~~java
long total = 0L;
for (long amount : acceptedAmounts) {
    total = Math.addExact(total,amount);
}
~~~

If `Math.addExact` overflows, that is an **aggregation representation capacity issue**, not proof any record exceeded the business cap. Sum with `BigDecimal` or wider types, or partition windows cleanly.

### 11.6. `NaN`/`Infinity` Are `double` Values, Not Valid Money

`Double.parseDouble("NaN")` and `Double.parseDouble("Infinity")` produce special floating-point values. The conversion API does not throw, yet they are **unacceptable in monetary domains**; if floating-point is unavoidable for a metric, enforce `Double.isFinite` and range policies. Payment money should never be stored in `double` when exactness is required.

## 12. Time and Offsets: Valid Type Can Still FAIL the Business Window

### 12.1. Converting `OffsetDateTime` to `Instant`

~~~java
OffsetDateTime input = OffsetDateTime.parse(
    "2026-12-09T04:30:00+01:00",
    DateTimeFormatter.ISO_OFFSET_DATE_TIME);

Instant instant = input.toInstant();
LocalDate businessDay = instant
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toLocalDate();
// businessDay = 2026-12-09
~~~

R05 carries offset `+01:00`, equivalent to `10:30+07:00`, falling on business day 09/12. Not having a literal `+07:00` suffix is **not a business error**.

### 12.2. Nonexistent Calendar Dates Are Conversion Errors

`2026-02-30` does not exist in the Gregorian calendar. A strict parser must reject it rather than rolling into March. Include golden tests for leap-year Feb 29, Feb 30, month 13, hour 25, invalid timezone offsets, and strings missing offsets.

Never use `substring(0,10)` to test the reporting day: it neither validates the timestamp nor accounts for offsets.

### 12.3. Missing Offsets Must Not Guess a Timezone

`LocalDateTime.parse("2026-12-09T09:00:00")` succeeds, yet `LocalDateTime` does not identify a unique instant. R11 lacks an offset and the contract **mandates an explicit offset**, so it must emit a conversion/representation error.

Only when the domain **approves a default source timezone** may you apply:

~~~java
// Illustrative ONLY when the contract APPROVES a default zone.
var local = java.time.LocalDateTime.parse(
    "2026-12-09T09:00:00");
Instant withAssumedZone = local
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toInstant();
~~~

Do not use this logic to "rescue" R11 in the fixture. In DST regions, local datetimes can be ambiguous or nonexistent; handling requires explicit overlap/gap policies.

### 12.4. Using a Half-Open Day Interval

~~~java
LocalDate day = LocalDate.of(2026,12,9);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1)
    .atStartOfDay(zone).toInstant();

boolean inDay =
    !eventInstant.isBefore(start)
    && eventInstant.isBefore(end);
~~~

Use `[start,end)` to avoid double-counting boundary events and handle nanosecond timestamps right before midnight. Never assume **every timezone day is exactly 24 hours**; add `LocalDate.plusDays(1)` and resolve start-of-day in the zone rather than hardcoding +24 hours.

### 12.5. Out-of-Window May Be Valid in Another Stream

R16's timestamp parses cleanly yet falls on **the previous day**. In a PAID-only daily feed requiring event-time on 09/12, that is `OUTSIDE_BUSINESS_DAY`. However, in a **historical backfill** or late-correction feed, an 08/12 event date can be valid: version eligibility policies and separate event time, ingestion time, processing time, and publication time rather than tweaking raw dates to clear gates.

## 13. Enums, Booleans, and Type-Valid Values That Violate Allowed Sets

### 13.1. A Status Enum Can Be Valid Yet Wrong for Context

~~~java
enum PaymentStatus {
    PAID, CANCELLED, REFUNDED
}

PaymentStatus status =
    PaymentStatus.valueOf("CANCELLED");

boolean validPaidFeed =
    status == PaymentStatus.PAID;
// false
~~~

`CANCELLED` is a **valid enum value**, yet **excluded from a PAID-only feed**. Stopping after `Enum.valueOf` only validates vocabulary, not the event stream's business rule. R17 needs `STATUS_NOT_PAID`, not `INVALID_ENUM_TEXT`.

### 13.2. Unknown Enum Token vs. Known-but-Disallowed Token

| Raw Token | Vocabulary Enum Parse | Business PAID-Only Rule |
|---|---|---|
| `PAID` | PASS | PASS |
| `CANCELLED` | PASS | **FAIL** |
| `REFUNDED` | PASS | **FAIL** for this feed |
| `SETTLEDD` | Not in enum | **NOT_EVALUATED** if dependent on typed status |
| `null` | Missing field | NOT_EVALUATED for status-dependent rule |

Production may preserve an unknown token as `UNKNOWN_STATUS` to keep the row, without mapping an unrecognized token into `CANCELLED` or `PAID` via a default switch branch.

### 13.3. `Boolean.parseBoolean` Silently Returns `false`

~~~java
boolean a = Boolean.parseBoolean("true");   // true
boolean b = Boolean.parseBoolean("false");  // false
boolean c = Boolean.parseBoolean("yes");    // false!
boolean d = Boolean.parseBoolean("tru");    // false!
~~~

If the contract permits only `"true"`/`"false"`, never pass unvalidated input directly to `Boolean.parseBoolean`: `"yes"` and `"tru"` silently become `false` instead of **INVALID_BOOLEAN_LITERAL**.

~~~java
String rawFlag = "tru";
Boolean strictFlag = switch (rawFlag) {
    case "true" -> Boolean.TRUE;
    case "false" -> Boolean.FALSE;
    default -> null;
};

if (strictFlag == null) {
    // INVALID_BOOLEAN_LITERAL
}
~~~

In real code, use an explicit success/failure result type rather than `null` for errors, especially when nullable booleans carry domain meaning.

### 13.4. Domain Enums Evolve Over Time

When `SETTLED` is added to the status set, an older parser may reject it while a business rule may still permit only `PAID`. Manage **schema versions, mapping/catalog versions, effective times**, and compatibility tests so upgrading a parsing library never silently alters historical reporting semantics.


## 14. Dependency-Aware Checks: FAIL, NOT_EVALUATED, and UNKNOWN Are Three Different Things

A real pipeline has many rules with preconditions. Writing `valid=false` for everything hides whether the data violated a rule, failed to parse, or lacked authority to check.

### 14.1. Per-Rule Result Model

~~~java
enum RuleState {
    PASS,
    FAIL,
    NOT_EVALUATED_DEPENDENCY,
    UNKNOWN_REFERENCE,
    ERROR_EXECUTION
}

record RuleResult(
    String eventId,
    String ruleId,
    String ruleVersion,
    RuleState state,
    String reasonCode
) {}
~~~

Example for R08 (`amountText="12x00"`):

~~~text
event=R08
AMOUNT_PARSE                 = FAIL (INVALID_INTEGER_TEXT)
AMOUNT_POSITIVE              = NOT_EVALUATED_DEPENDENCY
AMOUNT_MAXIMUM               = NOT_EVALUATED_DEPENDENCY
CURRENCY_VND                 = PASS
CUSTOMER_ID_NONBLANK         = PASS
EVENT_TIME_IN_BUSINESS_DAY   = PASS
STATUS_PAID                  = PASS
~~~

Here `AMOUNT_PARSE=FAIL` is a **conversion rule FAIL**, not a data-domain FAIL on `AMOUNT_POSITIVE`. `NOT_EVALUATED_DEPENDENCY` must be stored and counted in **required-rule coverage**, not dropped from the planned evaluation universe.

### 14.2. A Simple Dependency DAG

~~~mermaid
flowchart TD
 A["Raw amountText"] --> B["Parse amount as long"]
 B --> C["Amount positive"]
 B --> D["Amount within policy max"]
 E["Raw eventAtText"] --> F["Parse OffsetDateTime"]
 F --> G["Business-day membership"]
 H["Raw currency"] --> I["Currency vocabulary / allowed set"]
 J["Raw customerId"] --> K["Customer ID required"]
 K --> L["Customer MDM reference"]
 M["Source manifest / policy versions"] --> N["Evaluation provenance"]
~~~

If `B` fails with `INVALID_INTEGER_TEXT`, only its two children `C/D` become `NOT_EVALUATED`; independent checks `I/K` still run. If `K` fails due to blank customerId, `L` can be skipped per policy while `C/D/G` still yield evidence.

### 14.3. Do Not Multiply One Failure into Many Business Failures

One mistyped raw field can block several dependent rules. For instance, an invalid timestamp affects business-day window, lateness, interval consistency, and sequence ordering. **Do not count all four as four proven data FAILs.** They are four **unchecked** rules sharing a single representation-layer root cause.

When displaying KPIs, report:

\[
\mathrm{RequiredRuleCoverage}=
\frac{\#\mathrm{CompletedApplicableRuleChecks}}
{\#\mathrm{PlannedApplicableRuleChecks}}.
\]

Count `PASS/FAIL` over completed checks while reporting `NOT_EVALUATED/UNKNOWN/ERROR` separately. If a rule truly does not apply, record `NOT_APPLICABLE` with **applicability evidence**—never call it PASS.

### 14.4. When Fail-Fast Makes Sense

Sometimes an entire record or batch must halt: payloads breaking critical schema contracts, invalid signatures, unverified tenants, security risks, or atomic transactions. Even when halting, record **the execution state and unchecked rules**, rather than labeling all rules FAIL. Balance **independent error collection** with **resource limits and sensitive data protection**.

## 15. Successful Conversion Still Does Not Guarantee Referential Integrity or Accuracy

An event with:

~~~text
eventId=R01
customerId=C001
amountVnd=120000
occurredAt=2026-12-09T02:05:00Z
currency=VND
status=PAID
~~~

can PASS every **local rule** in the demo code. Yet:

- Does `customerId=C001` actually exist in the **authoritative Customer MDM** for that tenant and as-of time?
- Does `C001` collide with duplicate logical identities across sources or tenants?
- Does `R01` belong to the right account/customer who placed the order?
- Does `120000 VND` match the **authoritative invoice/settlement ledger**?
- Are there **two events with the same idempotency key** causing double billing?
- Has the payment actually settled, or is PAID merely self-reported by the producer?
- Once the source snapshot closes, are any events missing from the window?

These questions belong to **referential integrity, accuracy, consistency, uniqueness, completeness, and timeliness**. Successful parsing is a **precondition**, not the final answer.

### 15.1. Adding Tenant and Authority Version to Production Models

In production, logical event keys usually need `(tenant_id,source_event_id,source_version)`. Reference lookups may need `(tenant_id,identity_namespace,customer_id,valid_time,reference_snapshot)`. Never join on `customer_id` alone if multiple tenants share codes.

Schematic Java example:

~~~java
record ReferenceKey(
    String tenantId,
    String namespace,
    String customerId
) {}

record ReferenceLookup(
    ReferenceKey key,
    String snapshotId,
    boolean authorityClosed,
    int eligibleActiveMatches
) {}

// When authority is not yet CLOSED:
// result = UNKNOWN_REFERENCE, not CUSTOMER_NOT_FOUND.

// When authority is CLOSED and eligibleActiveMatches==0:
// can be a missing reference per business contract.

// When eligibleActiveMatches==1:
// referential match PASS; does not prove real-world identity accuracy.

// When eligibleActiveMatches>1:
// AMBIGUOUS_REFERENCE; never pick LIMIT 1 arbitrarily.
~~~

### 15.2. Reference Unavailable Is Not a Source Error

If the MDM service returns HTTP 503, times out, or returns partial shards, **the lookup is insufficient** to verify customer existence. Mark `UNKNOWN_REFERENCE` or `ERROR_EXECUTION` with reason and retry policy. Never emit `CUSTOMER_NOT_FOUND` when the lookup API failed to return a reliable answer.

### 15.3. Negative Checks ("Not Found") Require Completeness Evidence

To assert "Customer did not exist in window X," verify the reference source's **authority, time coverage, shard completeness, source-close, and snapshot ID**. Absence from an **unupdated cache** only means "not yet observed," not strong negative evidence.

### 15.4. Financial Truth Does Not Live Inside `Amount.parseLong`

R01 has a well-formed raw amount within the business cap, yet if the real invoice is 125,000 instead of 120,000, the amount is **still inaccurate**. Conversely, never call R09's amount "fraud" merely because Java `long` could not hold the raw text; verify source and scale before drawing business conclusions.

## 16. Cross-Record Checks: Duplicate Events, Payload Conflicts, and Ordering

Typed fields on a single record do not guarantee uniqueness or sequence consistency. After conversion:

1. Identify event keys with proper tenant/source/version and business grain.
2. Separate **raw attempts** from **logical events**; at-least-once retries produce multiple deliveries with identical payloads.
3. Compare full canonical payload hashes or contract-specified fields.
4. Same key + identical payload: can be an **idempotent retry** without multiplying revenue.
5. Same key + differing payload: **CONFLICTING_DUPLICATE**; requires provenance/version/authority.
6. Check event ordering, valid state transitions, and dependencies using `Instant` or sequence IDs.
7. Keep source event-time and ingest-time distinct; avoid using processing time as business time.
8. Store outcomes by evaluation generation without overwriting corrections.

### 16.1. A Demo `Set` Only Detects Candidate Key Collisions, Not Proof of Error

~~~java
import java.util.HashSet;
import java.util.Set;

Set<String> seen = new HashSet<>();

for (var e : parsedEvents) {
    String scopedKey =
        e.tenantId() + "|" + e.eventId();

    if (!seen.add(scopedKey)) {
        // Duplicate logical key candidate:
        // compare source version and payload hash.
    }
}
~~~

This snippet is **conceptual**: `parsedEvents` must actually expose `tenantId()` in your application, whereas section 8's demo `TypedEvent` does not yet carry tenant. Do not paste this into the demo class expecting it to compile; extend the domain model and avoid delimiter-concatenated string keys that can collide. In production, prefer `record EventKey(String tenantId,String eventId,String version)` with proper `equals/hashCode`.

### 16.2. Do Not Include Duplicate Raw Attempts in DQ Record Denominators

If raw source deliveries have 19 rows because R02 was redelivered once with the same payload, raw attempts equal 19 while logical events may remain **18**. Conversion pass-rate KPIs must use the **contract-defined record population** (logical events vs. arrival attempts), never silently swapping denominators. `DISTINCT` also fails when duplicate attempts carry conflicting payloads; detect conflicts before canonicalization.

### 16.3. State-Transition Rules Cannot Be Replaced by Enum Parsing

A payment transition `CREATED→AUTHORIZED→PAID` may be valid while `PAID→CREATED` violates sequence. `Enum.valueOf("CREATED")` still succeeds. Business checks must examine **prior state, event sequence, effective time, and idempotency**, not just enum membership.


## 17. PostgreSQL: Separate Raw, Conversion Errors, and Typed Staging

Java acts as the **conversion boundary** in the primary example. PostgreSQL stores **raw evidence, verified typed output, rejected fields, and business findings** for reconciliation. The SQL statements below use **TEMP TABLE/VIEW within one session** without modifying production data. Run sequentially from this section; never run a bulk `CAST` on unvalidated input.

### 17.1. Raw Table Holding Exactly 18 Events

~~~sql
CREATE TEMP TABLE dq_java_raw (
    event_id TEXT PRIMARY KEY,
    customer_id TEXT,
    amount_text TEXT,
    currency TEXT,
    event_at_text TEXT,
    status TEXT,
    source_snapshot_id TEXT NOT NULL
        DEFAULT 'PAY-20261209-CLOSED'
);

INSERT INTO dq_java_raw
    (event_id,customer_id,amount_text,
     currency,event_at_text,status)
VALUES
('R01','C001','120000','VND',
 '2026-12-09T09:05:00+07:00','PAID'),
('R02','C002','480000','VND',
 '2026-12-09T23:59:59+07:00','PAID'),
('R03','C003','1','VND',
 '2026-12-09T00:00:00+07:00','PAID'),
('R04','C004','999999','VND',
 '2026-12-09T12:15:00+07:00','PAID'),
('R05','C005','250000','VND',
 '2026-12-09T04:30:00+01:00','PAID'),
('R06','C006','15000','VND',
 '2026-12-09T17:45:00+07:00','PAID'),
('R07','C007','750000','VND',
 '2026-12-09T20:00:00+07:00','PAID'),
('R08','C008','12x00','VND',
 '2026-12-09T10:00:00+07:00','PAID'),
('R09','C009','9223372036854775808','VND',
 '2026-12-09T10:00:00+07:00','PAID'),
('R10','C010','600','VND',
 '2026-02-30T09:00:00+07:00','PAID'),
('R11','C011','700','VND',
 '2026-12-09T09:00:00','PAID'),
('R12','C012','0','VND',
 '2026-12-09T10:00:00+07:00','PAID'),
('R13','C013','-200','VND',
 '2026-12-09T10:00:00+07:00','PAID'),
('R14','C014','500','USD',
 '2026-12-09T10:00:00+07:00','PAID'),
('R15','   ','600','VND',
 '2026-12-09T10:00:00+07:00','PAID'),
('R16','C016','800','VND',
 '2026-12-08T23:59:59+07:00','PAID'),
('R17','C017','900','VND',
 '2026-12-09T10:00:00+07:00','CANCELLED'),
('R18','C018','1000001','VND',
 '2026-12-09T10:00:00+07:00','PAID');
~~~

`source_snapshot_id` here is a **synthetic fixture label**, not proof a production source has closed. A raw row existing in the DB proves ingestion only—not business schema, signatures, or complete data.

### 17.2. Typed Staging Holding Exactly the 14 Java-Converted Records

~~~sql
CREATE TEMP TABLE dq_java_typed (
    event_id TEXT PRIMARY KEY
        REFERENCES dq_java_raw(event_id),
    amount_vnd BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    parse_policy_version TEXT NOT NULL
);

-- SIMULATION ONLY:
-- Selected rows are those already known to pass
-- Java 17 conversion. This whitelist is not
-- a production parser or dynamic filter.
INSERT INTO dq_java_typed
    (event_id,amount_vnd,occurred_at,
     parse_policy_version)
SELECT
    r.event_id,
    r.amount_text::BIGINT,
    r.event_at_text::TIMESTAMPTZ,
    'JAVA_PARSE_V1'
FROM dq_java_raw AS r
WHERE r.event_id IN (
 'R01','R02','R03','R04','R05','R06','R07',
 'R12','R13','R14','R15','R16','R17','R18'
);
~~~

**Important limitation:** `::BIGINT`/`::TIMESTAMPTZ` above only runs on the 14 values **already known to be parseable** to populate typed staging. Never run `SELECT amount_text::BIGINT FROM dq_java_raw` across all 18 rows because R08/R09 will abort the statement and can discard the whole batch's results.

In production, typed values should be written **from verified parser output**, tagged with `parse_policy_version`, field evidence, and snapshot ID. PostgreSQL casts do not automatically match Java lexical/offset policies; for instance, `'2026-12-09T09:00:00'::timestamptz` can silently use the session timezone instead of rejecting missing offsets as the Java contract requires. Thus SQL casting is not an independent parser equivalence proof for R11.

### 17.3. Error Ledger Preserving Each Unconvertible Field

~~~sql
CREATE TEMP TABLE dq_java_parse_error (
    event_id TEXT NOT NULL
        REFERENCES dq_java_raw(event_id),
    field_name TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    parse_policy_version TEXT NOT NULL,
    PRIMARY KEY (event_id,field_name,reason_code)
);

INSERT INTO dq_java_parse_error
    (event_id,field_name,reason_code,
     parse_policy_version)
VALUES
('R08','amountText','INVALID_INTEGER_TEXT',
 'JAVA_PARSE_V1'),
('R09','amountText','OUT_OF_RANGE_LONG',
 'JAVA_PARSE_V1'),
('R10','eventAtText','INVALID_OFFSET_DATETIME',
 'JAVA_PARSE_V1'),
('R11','eventAtText','MISSING_OFFSET',
 'JAVA_PARSE_V1');
~~~

A production event can have **two field errors** and therefore multiple rows in `dq_java_parse_error`. To count defective events, use `COUNT(DISTINCT event_id)` or key sets; `COUNT(*)` on this ledger is the **finding count**. Beyond error codes, real systems store safe raw refs/hashes, validation build IDs, timestamps, owners, schema/policy versions, and sources—avoiding logging PII or raw payloads unnecessarily.

### 17.4. Reconciling Raw Against Typed and Rejected Key Sets

~~~sql
SELECT
    (SELECT COUNT(*) FROM dq_java_raw)
        AS raw_events,
    (SELECT COUNT(*) FROM dq_java_typed)
        AS typed_events,
    (SELECT COUNT(DISTINCT event_id)
     FROM dq_java_parse_error)
        AS conversion_error_events;
~~~

Result: **18, 14, 4**.

~~~sql
SELECT
    r.event_id,
    CASE
      WHEN t.event_id IS NOT NULL
       AND EXISTS (
          SELECT 1
          FROM dq_java_parse_error AS e
          WHERE e.event_id=r.event_id
       )
      THEN 'INVALID_BOTH_TYPED_AND_REJECTED'
      WHEN t.event_id IS NOT NULL
      THEN 'CONVERTED'
      WHEN EXISTS (
          SELECT 1
          FROM dq_java_parse_error AS e
          WHERE e.event_id=r.event_id
       )
      THEN 'CONVERSION_ERROR'
      ELSE 'UNACCOUNTED_RAW_EVENT'
    END AS parse_status
FROM dq_java_raw AS r
LEFT JOIN dq_java_typed AS t
  ON t.event_id=r.event_id
ORDER BY r.event_id;
~~~

The fixture yields **14 CONVERTED, 4 CONVERSION_ERROR**, with zero `INVALID_BOTH` or `UNACCOUNTED`. In production, also reconcile against **source manifest expected events**: a published record that never reached `dq_java_raw` cannot be detected by a query starting from `dq_java_raw`.

## 18. PostgreSQL: Business Validation on Typed Staging Only

Business rules do not `CAST` from raw text. They consume properly typed `amount_vnd` and `occurred_at`:

~~~sql
CREATE TEMP VIEW dq_java_business_eval AS
SELECT
    r.event_id,
    s.amount_vnd,
    s.occurred_at,
    issues.reason_codes,
    CASE
      WHEN cardinality(issues.reason_codes)=0
        THEN 'PASS'
      ELSE 'BUSINESS_FAIL'
    END AS business_outcome
FROM dq_java_typed AS s
JOIN dq_java_raw AS r
  ON r.event_id=s.event_id
CROSS JOIN LATERAL (
    SELECT array_remove(
      ARRAY[
        CASE WHEN s.amount_vnd<=0
          THEN 'AMOUNT_NOT_POSITIVE' END,
        CASE WHEN s.amount_vnd>1000000
          THEN 'AMOUNT_ABOVE_LIMIT' END,
        CASE WHEN r.currency IS DISTINCT FROM 'VND'
          THEN 'UNSUPPORTED_CURRENCY' END,
        CASE WHEN r.customer_id IS NULL
              OR btrim(r.customer_id)=''
          THEN 'CUSTOMER_ID_REQUIRED' END,
        CASE WHEN r.status IS DISTINCT FROM 'PAID'
          THEN 'STATUS_NOT_PAID' END,
        CASE WHEN s.occurred_at
                    < TIMESTAMPTZ '2026-12-09 00:00:00+07'
               OR s.occurred_at
                    >= TIMESTAMPTZ '2026-12-10 00:00:00+07'
          THEN 'OUTSIDE_BUSINESS_DAY' END
      ]::TEXT[],
      NULL
    ) AS reason_codes
) AS issues;
~~~

### 18.1. Expected Business Failure Results

~~~sql
SELECT
    event_id,amount_vnd,
    business_outcome,reason_codes
FROM dq_java_business_eval
WHERE business_outcome='BUSINESS_FAIL'
ORDER BY event_id;
~~~

| Event | Typed Amount | Finding |
|---|---:|---|
| R12 | 0 | `AMOUNT_NOT_POSITIVE` |
| R13 | −200 | `AMOUNT_NOT_POSITIVE` |
| R14 | 500 | `UNSUPPORTED_CURRENCY` |
| R15 | 600 | `CUSTOMER_ID_REQUIRED` |
| R16 | 800 | `OUTSIDE_BUSINESS_DAY` |
| R17 | 900 | `STATUS_NOT_PAID` |
| R18 | 1,000,001 | `AMOUNT_ABOVE_LIMIT` |

**R08–R11 are absent** from the business view because they have no typed row. That **does not mean business PASS**; they are **NOT_EVALUATED_DEPENDENCY** for rules requiring typed amount/date.

### 18.2. One Event Can Hold Multiple Findings

`reason_codes` is an array, not a single outcome string. If an event has both negative amount and USD currency, the array holds two codes. Total `cardinality(reason_codes)` is the **finding count**, not necessarily the count of `BUSINESS_FAIL` events.

~~~sql
SELECT
    event_id,
    cardinality(reason_codes) AS finding_count
FROM dq_java_business_eval
WHERE business_outcome='BUSINESS_FAIL'
ORDER BY event_id;
~~~

In the fixture, each of R12–R18 has one finding, totaling **7 findings across 7 events**; production can differ.

### 18.3. Per-Event Reconciliation Instead of Comparing Ratios Alone

~~~sql
SELECT
    r.event_id,
    CASE
      WHEN t.event_id IS NULL
       AND EXISTS (
         SELECT 1 FROM dq_java_parse_error AS e
         WHERE e.event_id=r.event_id
       )
        THEN 'CONVERSION_ERROR'
      WHEN t.event_id IS NULL
        THEN 'UNACCOUNTED'
      WHEN b.business_outcome='PASS'
        THEN 'PASS'
      WHEN b.business_outcome='BUSINESS_FAIL'
        THEN 'BUSINESS_FAIL'
      ELSE 'ERROR_BUSINESS_NOT_EVALUATED'
    END AS final_local_outcome
FROM dq_java_raw AS r
LEFT JOIN dq_java_typed AS t
  ON t.event_id=r.event_id
LEFT JOIN dq_java_business_eval AS b
  ON b.event_id=r.event_id
ORDER BY r.event_id;
~~~

Expect `R01–R07=PASS`, `R08–R11=CONVERSION_ERROR`, `R12–R18=BUSINESS_FAIL`. In production, add guards ensuring **typed and rejected do not coexist**, pinned to the Java parser policy/version and exact source snapshot. Never let a sink write failure drop rows and default `UNACCOUNTED=PASS`.

## 19. PostgreSQL: Metric Aggregation and Key-Set Invariant Checks

### 19.1. Business Denominator Must Be Evaluated Typed Events

~~~sql
SELECT
    COUNT(*) AS business_evaluated_n,
    COUNT(*) FILTER (
      WHERE business_outcome='PASS'
    ) AS business_pass_n,
    COUNT(*) FILTER (
      WHERE business_outcome='BUSINESS_FAIL'
    ) AS business_fail_n,
    SUM(amount_vnd) FILTER (
      WHERE business_outcome='PASS'
    ) AS accepted_amount_sum_vnd
FROM dq_java_business_eval;
~~~

Result: **business_evaluated=14**, **PASS=7**, **FAIL=7**, total local-passing amount **2,615,000 VND**.

### 19.2. Reporting the Full Raw Population

~~~sql
WITH counts AS (
    SELECT
      (SELECT COUNT(*) FROM dq_java_raw)
        AS raw_n,
      (SELECT COUNT(*) FROM dq_java_typed)
        AS converted_n,
      (SELECT COUNT(DISTINCT event_id)
       FROM dq_java_parse_error)
        AS conversion_error_n,
      (SELECT COUNT(*) FROM dq_java_business_eval
       WHERE business_outcome='PASS')
        AS pass_n,
      (SELECT COUNT(*) FROM dq_java_business_eval
       WHERE business_outcome='BUSINESS_FAIL')
        AS business_fail_n
)
SELECT
    raw_n,converted_n,conversion_error_n,
    pass_n,business_fail_n,
    raw_n-converted_n AS business_not_evaluated_n,
    ROUND(
      100.0*converted_n/NULLIF(raw_n,0),2
    ) AS conversion_coverage_pct,
    ROUND(
      100.0*pass_n/NULLIF(converted_n,0),2
    ) AS business_pass_given_evaluated_pct,
    ROUND(
      100.0*pass_n/NULLIF(raw_n,0),2
    ) AS known_pass_across_raw_pct
FROM counts;
~~~

Expected:

~~~text
raw_n=18
converted_n=14
conversion_error_n=4
pass_n=7
business_fail_n=7
business_not_evaluated_n=4
conversion_coverage_pct=77.78
business_pass_given_evaluated_pct=50.00
known_pass_across_raw_pct=38.89
~~~

If denominator=0, use `NULLIF` for NULL/N/A rather than failing division or defaulting to 100%. Business pass among converted is trustworthy only if **every converted row has a terminal business result** under the right rule version and a completed evaluator.

### 19.3. Golden Assertions on the Fixture

~~~sql
DO $audit$
DECLARE
    n_raw INTEGER;
    n_typed INTEGER;
    n_errors INTEGER;
    n_pass INTEGER;
    n_fail INTEGER;
    n_unaccounted INTEGER;
BEGIN
    SELECT COUNT(*) INTO n_raw FROM dq_java_raw;
    SELECT COUNT(*) INTO n_typed FROM dq_java_typed;

    SELECT COUNT(DISTINCT event_id) INTO n_errors
    FROM dq_java_parse_error;

    SELECT
      COUNT(*) FILTER (WHERE business_outcome='PASS'),
      COUNT(*) FILTER (WHERE business_outcome='BUSINESS_FAIL')
    INTO n_pass,n_fail
    FROM dq_java_business_eval;

    SELECT COUNT(*) INTO n_unaccounted
    FROM dq_java_raw AS r
    WHERE NOT EXISTS (
        SELECT 1 FROM dq_java_typed AS t
        WHERE t.event_id=r.event_id
    )
    AND NOT EXISTS (
        SELECT 1 FROM dq_java_parse_error AS e
        WHERE e.event_id=r.event_id
    );

    IF n_raw<>18 OR n_typed<>14 OR n_errors<>4
       OR n_pass<>7 OR n_fail<>7 OR n_unaccounted<>0
       OR n_typed+n_errors<>n_raw
       OR n_pass+n_fail<>n_typed THEN
        RAISE EXCEPTION
          'Java DQ fixture mismatch: %/%/%/%/%/%',
          n_raw,n_typed,n_errors,n_pass,n_fail,
          n_unaccounted;
    END IF;
END
$audit$;
~~~

These are **synthetic fixture assertions**, not hardcoded production values. In operations, 18/14/4/7/7 must come from **real source manifests and evaluation ledgers**; never infer completion KPIs solely from rows a sink happened to write.

### 19.4. Proof That Typed and Parse Rejection Do Not Overlap

~~~sql
SELECT t.event_id
FROM dq_java_typed AS t
JOIN dq_java_parse_error AS e
  ON e.event_id=t.event_id;
~~~

The fixture returns **0 rows**. If the same `(event_id,source_version,parse_policy)` appears in both typed and rejected within one evaluation generation, that is a state-management conflict. Resolve via transactional upserts and versioned ledgers, never `DISTINCT` to hide conflicts.


## 20. Java–SQL Parity: Same Data Types, Different Parsing Rules

An easy mistake is Java rejecting a record at parse time while PostgreSQL accepts it due to different cast syntax or session timezones. When running Java and SQL together, align **input lexical contracts, timezones, decimal scales, and normalization**.

| Raw Input | Java Under Lesson Policy | Another Tool Might Do | Risk |
|---|---|---|---|
| `"100"` | Signed long, succeeds | BIGINT succeeds | Usually compatible |
| `"+100"` | Lesson regex rejects, though `Long.parseLong` itself accepts | SQL BIGINT cast may accept `+` | Divergence |
| `"00100"` | Parses to 100 | BIGINT parses to 100 | Loses leading zeros if an identity |
| `"12x00"` | `INVALID_INTEGER_TEXT` | CAST error | No typed amount |
| `"9223372036854775808"` | `OUT_OF_RANGE_LONG` | BIGINT overflow | Not a business max |
| `"1000.00"` | Violates integer lexical contract | NUMERIC parses cleanly | Parser silently loosens representation policy |
| `"2026-12-09T09:00:00"` | `MISSING_OFFSET` | TIMESTAMPTZ may apply session zone | Masks missing source offset |
| `"2026-02-30T09:00:00+07:00"` | `INVALID_OFFSET_DATETIME` | Lenient parser may roll forward | Wrong business date |
| Customer ID all Unicode whitespace | `String.isBlank` has JDK semantics | Default `btrim` strips a different set | Completeness divergence |
| `"CANCELLED"` status | Enum parses cleanly | TEXT type succeeds | Still fails PAID-only feed |

Two parsers do not need identical implementation code, yet **on identical raw fixtures and policies, per-event field states and business outcomes must match**. Permitted differences belong in migration contracts, not hidden in code.

### 20.1. Expected Parity Event by Event

| Events | Java Conversion | Java Business | PostgreSQL Expected |
|---|---|---|---|
| R01–R07 | PARSED | PASS | Typed + PASS |
| R08 | INVALID_INTEGER_TEXT | Amount checks NOT_EVALUATED | Parse-error ledger |
| R09 | OUT_OF_RANGE_LONG | Amount checks NOT_EVALUATED | Parse-error ledger |
| R10 | INVALID_OFFSET_DATETIME | Time checks NOT_EVALUATED | Parse-error ledger |
| R11 | MISSING_OFFSET | Time checks NOT_EVALUATED | Parse-error ledger |
| R12,R13 | PARSED | AMOUNT_NOT_POSITIVE | Typed + BUSINESS_FAIL |
| R14 | PARSED | UNSUPPORTED_CURRENCY | Typed + BUSINESS_FAIL |
| R15 | PARSED | CUSTOMER_ID_REQUIRED | Typed + BUSINESS_FAIL |
| R16 | PARSED | OUTSIDE_BUSINESS_DAY | Typed + BUSINESS_FAIL |
| R17 | PARSED | STATUS_NOT_PAID | Typed + BUSINESS_FAIL |
| R18 | PARSED | AMOUNT_ABOVE_LIMIT | Typed + BUSINESS_FAIL |

Matching only `7 PASS` across two engines is insufficient: a missed defect can cancel out a spurious defect. Compare **event ID sets, typed values, reason codes, rule versions, source snapshots, and unevaluated rule states**.

### 20.2. Full Outer Join to Detect Records Present on Only One Evaluator

The two tables below represent a **hypothetical parity-testing schema**, not the TEMP fixture tables from section 17.

~~~sql
SELECT
  COALESCE(j.event_id,s.event_id) AS event_id,
  j.terminal_outcome AS java_outcome,
  s.terminal_outcome AS sql_outcome
FROM java_evaluation_outcome AS j
FULL OUTER JOIN sql_evaluation_outcome AS s
  ON s.run_id=j.run_id
 AND s.event_id=j.event_id
 AND s.source_version=j.source_version
 AND s.policy_version=j.policy_version
WHERE j.terminal_outcome IS DISTINCT
    FROM s.terminal_outcome;
~~~

`FULL OUTER JOIN` preserves missing rows on either side, whereas `INNER JOIN` can **hide missing evaluations**. In production, filter by a specific run/policy generation, compare per-rule evidence, and verify key uniqueness on both sides before joining.

## 21. Structured Error Ledger: Do Not Store Just `"invalid"`

Each layer requires a different owner and recovery path: source data missing a field, converter picking too narrow a type, mismatched business policy, unsealed master reference, or runner timeout.

### 21.1. Information to Retain for an Evaluation

~~~text
evaluation_id
run_id, source_system, tenant_id, source_event_id
source_version, source_snapshot_id, raw_payload_ref/hash
schema_version, parse_policy_version, business_rule_version
attempt_number, evaluation_generation
field_name, rule_id, rule_dimension
phase = SCHEMA | PRESENCE | CONVERSION | BUSINESS
        | REFERENCE | CROSS_RECORD | EXECUTION
result = PASS | FAIL | NOT_EVALUATED | UNKNOWN
terminal_record_state
reason_code, safe_evidence_ref
typed_value_provenance, normalized_value_policy
authority_snapshot_id, reference_health_state
evaluated_at, elapsed_ms, query_build_id
event_owner, rule_owner, remediation_owner
incident_id, correction_event_id, superseded_evaluation_id
publication_version, business_approval, residual_risk
~~~

One record may have **multiple findings**, yet only one terminal record state per `(run,event,source_version,policy,generation)`. Never count multiple findings as multiple affected records.

### 21.2. Raw, Typed, Findings, and Publication Are Distinct Layers

~~~mermaid
flowchart TD
 A["Raw immutable input"] --> B["Schema & type conversion"]
 B --> C["Typed representation"]
 C --> D["Business validations"]
 D --> E["Reference / cross-record validations"]
 B --> F["Evaluation + execution ledger"]
 D --> F
 E --> F
 F --> G["Metrics, coverage & publish gate"]
 G --> H["Quarantine / publish / versioned correction"]
~~~

Each layer must link via the same source identity and policy provenance. Never let a business validator mutate `raw.amountText` and overwrite the raw event, because that destroys before-state auditability.

### 21.3. Retries and Corrections Are Not the Same Operation

- **Delivery attempt:** source redelivers the same logical event; can produce multiple raw messages.
- **Evaluation attempt:** checker retries after timeout.
- **Terminal evaluation:** one conclusion per key/version/generation.
- **Issue lifecycle:** OPEN, RESOLVED, or REOPENED based on evidence.
- **Correction event:** new input version with changed data, not a duplicate attempt.

If the source fixes `12x00→12000`, require approval/evidence and a new source version. Never auto-replace `x` with `0` or default amount to 0 just to make the parser "succeed." Business rules must still run on the newly typed value.

### 21.4. Protecting Data When Logging Errors

Do not log full customer PII or sensitive payloads to the console just to illustrate `NumberFormatException`. A safe finding looks like:

~~~text
event_hash
field_name=amountText
reason_code=INVALID_INTEGER_TEXT
raw_length=5
parse_policy_version=JAVA_PARSE_V1
source_snapshot_ref
safe_validation_id
~~~

If raw data must be retained to aid remediation, store it in an evidence repository with access controls, retention, and auditing. Never put raw payloads or secrets in public error messages or stack traces.


## 22. API, Batch, and Stream: Same Root Cause, Different Handling Behavior

| Context | On Conversion Error | On Business FAIL | Critical Evidence |
|---|---|---|---|
| Single API | Can return 4xx with machine-readable error | Can return a distinct 4xx per contract | Field, code, request ID |
| File batch | Quarantine record, preserve row number | Hold/exclude per severity | File hash, batch ID |
| Streaming | Dead-letter with partition/offset | Controlled hold or reject | Offset, idempotency key |
| Financial critical action | Do not execute if required fields unverified | Hold per risk rule | Approval + side effects |
| Profiling | Count conversion errors per field/source | Business metrics on eligible typed | Coverage/denominator |
| Historical replay | Pin schema/parse versions | May restate reports | Source/ref snapshot and generation |

### 22.1. HTTP Status Has No Single Universal Answer

An API may pick **400** for structural/field representation errors, **422** for readable requests failing domain contracts, and **409** for state/idempotency conflicts. Mapping is an **API contract decision**, not a rule that all conversion errors must be 400 and all business errors must be 422.

Simulated response:

~~~json
{
  "requestId":"req-demo-001",
  "eventId":"R08",
  "outcome":"REJECTED",
  "phase":"CONVERSION",
  "errors":[
    {
      "field":"amountText",
      "reasonCode":"INVALID_INTEGER_TEXT",
      "retryable":false
    }
  ],
  "parsePolicyVersion":"JAVA_PARSE_V1"
}
~~~

Never expose Java stack traces or raw sensitive data in public APIs. `retryable=false` indicates **resending the exact same payload will not fix the text**; the producer must issue a correction.

### 22.2. Batch Must Account for Rejected Records Too

Suppose 1,000 raw events yield 980 converted and 20 parse-rejected; among the 980 converted, 970 PASS local business rules. Then:

\[
\mathrm{ConversionCoverage}=980/1000=98\%,
\]

\[
\mathrm{BusinessPassGivenChecked}
=970/980\approx 98.98\%,
\]

\[
\mathrm{KnownBusinessPassAcrossRaw}
=970/1000=97\%.
\]

The three metrics have distinct meanings. Do not call 98.98% the business PASS rate of all 1,000 raw events. The twenty unchecked events may hide business defects and must be tracked.

### 22.3. Streaming Commits and DLQ

When a consumer fails to parse an event, never commit the offset and drop the payload before **durable quarantine/dead-letter evidence** is safely persisted, unless an approved recovery design dictates otherwise. If a business gate FAILS, separate **transport accepted**, **DQ rejected/quarantined**, and **business action blocked**. Network ACK does not prove the business consumed valid data.

DLQ events remain part of the **source manifest population** and must not be dropped from conversion/quality coverage denominators simply because they did not enter the canonical sink.

## 23. Monitoring Both Data Quality and Checker Health

**Data/ingest group:** missing schema, NULL/blank fields, lexical failures, overflows, timestamp parse errors, source event counts, affected versions, post-release error spikes.

**Business group:** non-positive/over-cap amounts, wrong currencies, wrong statuses, out-of-window events, missing Customer MDM, duplicates/cross-field inconsistencies, and downstream impact.

**Evaluability group:** rule coverage, reference health, timeouts, resource exhaustion, aborted transactions, stale outcomes, quarantine backlogs, failed replays, and alert delivery health.

### 23.1. Metric Definitions

| Metric | Numerator | Denominator |
|---|---|---|
| `conversion_error_rate` | Unique conversion-error events | Raw events attempted |
| `presence_failure_rate` | Events missing required fields | Raw applicable events |
| `field_conversion_error_count` | Field parse errors | Planned field conversion checks |
| `business_evaluation_coverage` | Events with typed inputs for required rules | Eligible raw events |
| `business_fail_given_checked` | Business-failed events | Business-evaluated events |
| `known_pass_across_raw` | Local business PASS events | Eligible raw events |
| `not_evaluated_dependency_count` | Checks skipped for missing typed dependency | Planned applicable checks |
| `reference_unknown_count` | Lookups unverifiable due to master health | Applicable reference checks |
| `quarantine_repair_latency` | Time from reject to verified correction | Repaired events |
| `duplicate_terminal_evaluations` | Keys with >1 terminal state in same generation | Evaluated keys |
| `stale_policy_result_count` | Outcomes using mismatched old policy/snapshot | Published evaluations |

### 23.2. Alert When Rates Look "Better" While Coverage Drops

If `business_fail_given_checked` drops from 10% to 1% after a schema change causes 50% of events to fail parsing, the dashboard looks prettier yet **there is zero evidence of real quality improvement**. Alerts must watch:

- Drops in `business_evaluation_coverage`.
- Spikes in `INVALID_INTEGER_TEXT` or `OUT_OF_RANGE_LONG`.
- Unusual rises in `NOT_EVALUATED` business rules.
- Reference outages flipping checks to UNKNOWN.
- Timeliness rules detecting offset shifts after serializer changes.
- Quarantine/DLQ backlogs exceeding remediation SLAs.
- Critical rules timing out; never convert TIMEOUT into business FAIL.
- Unclosed source manifests or arrival gaps shrinking denominators.

### 23.3. Do Not Equate Low Frequency with Low Risk

A single overflow in a monetary payment field can require HOLD even at 1/18 records. Conversely, repeated retries of an identical payload with no side effect may be a benign transport signal. Severity must reflect **what happened or could be impacted in the business**, not error percentages alone.

## 24. Runbook: Find the True Cause, Remediate, and Re-Evaluate

| Step | Action | Evidence / Owner |
|---|---|---|
| 1. Lock scope | Pin run/source/tenant/event IDs/schema/policy | DQ/on-call |
| 2. Preserve raw | Retain immutable source payload ref and delivery history | Ingest/source owner |
| 3. Classify | Presence, lexical, type range, business, reference, execution | Parser + rule owners |
| 4. Quantify impact | Unique events, field findings, unchecked required checks | Data steward |
| 5. Contain | Hold/quarantine critical events; never default money | Business risk owner |
| 6. Reconcile | Compare producer raw, Java conversion, SQL typed staging | Engineer |
| 7. RCA | Malformed producer, overly narrow converter, contract shift, master outage? | Root-cause owner |
| 8. Fix | Approved source correction, converter fix, or rule policy revision | Source/engineering owner |
| 9. Replay | Versioned event and idempotency guards | Platform + consumers |
| 10. Revalidate | Run parse/business/reference on pinned snapshot and versions | DQ owner |
| 11. Reconcile | Verify downstream side effects/ACKs and restatement reports | Consumer/business |
| 12. Prevent recurrence | Golden fixtures, canaries, alerts/metrics, compatibility tests | Data platform |
| 13. Close | Document outcome/approvals/residual risk and audit evidence | Business owner |

### 24.1. R09 Exceeds `long` Range

Do not switch `long` to `double` to cram huge numbers in at the cost of precision loss. Check raw source, units (VND vs. thousands vs. cents), schema type, expected range, and business evidence. If the domain truly needs larger numbers, migrate to `BigDecimal`/NUMERIC via a versioned contract change; if the source sent the wrong unit, the producer must issue a correction.

### 24.2. R10 Nonexistent Feb 30

Do not substitute `Instant.now()` or roll into March to force a typed timestamp. Investigate serialization/timezone bugs and have the producer correct with version and evidence. While time remains unparseable, time-dependent rules must stay `NOT_EVALUATED`; never emit `OUTSIDE_BUSINESS_DAY` without proof.

### 24.3. R14 USD Currency in a VND Feed

The parser is not broken; the field is a valid string. Check routing, consumer data contracts, and source mappings. Do not convert `USD→VND` without authority, FX rates, valid-time, and rounding rules; currency conversion requires explicit approval, not text normalization.

### 24.4. Conversion Coverage Jumps Unexpectedly After a Code Change

Never assume quality improved. A new parser might accept invalid strings, inject default timezones, round fractions, or coerce `null→0`. Run side-by-side comparisons on **the same raw snapshot**, inspect per-event typed outputs and downstream business rules, and only then assess impact.

### 24.5. Do Not Close Incidents Merely Because Parsing Succeeded

When R08 is fixed from `12x00` to `12000`, you must still check amount business range, currency, event time, Customer reference, uniqueness, and downstream effects, plus collect contract ACK/correction evidence. **Fixing representation does not automatically make business values right.**


## 25. Independent Exercise: 16 Events from the `PAID_EVENTS` Stream

Another source sends 16 raw events `S01–S16`. The contract matches the main example: `amountText` is a signed ASCII integer with optional minus and no thousands separators; converted to `long`; amount must be **1–1,000,000 VND**; currency **VND**; `customerId` nonblank; `status` must be **PAID**; event time is ISO 8601 with UTC offset and must fall on **2026-12-09 in Asia/Ho_Chi_Minh**, half-open interval.

Default inputs when differences are not noted:

~~~text
customerId  = P<event number>
currency    = VND
eventAtText = 2026-12-09T10:00:00+07:00
status      = PAID
~~~

Two records representing the same `Instant` despite different offset notations are evaluated under the same business-day policy. There are no duplicate logical event IDs in this dataset. All values are **synthetic**, not real transactions.

### 25.1. Exercise Data

| Event | amountText | Special Feature | Check Angle |
|---|---|---|---|
| **S01** | `100000` | Other fields default | Plain valid raw |
| **S02** | `1` | Smallest positive value | Boundary |
| **S03** | `500000` | event time `2026-12-09T03:00:00Z` | Different UTC offset |
| **S04** | `1000000` | Exact upper bound of rule | Boundary |
| **S05** | `7000` | event time `2026-12-09T23:59:59+07:00` | End of window |
| **S06** | `40000` | event time `2026-12-09T00:00:00+07:00` | Start of window |
| **S07** | `3.5` | Other fields default | Decimal text in integer-only contract |
| **S08** | `200` | event time `2026-12-09T08:00:00` | Missing offset |
| **S09** | `9223372036854775808` | Other fields default | Exceeds signed long |
| **S10** | **SQL/JSON NULL** | `amountText` has no value | Required presence |
| **S11** | `0` | Other fields default | Domain amount |
| **S12** | `-1` | Other fields default | Domain amount |
| **S13** | `500` | currency `USD` | Domain currency |
| **S14** | `700` | customerId three spaces | Domain completeness |
| **S15** | `800` | event time `2026-12-10T00:00:00+07:00` | Exact exclusive end boundary |
| **S16** | `900` | status `REFUNDED` | Domain status |

The exercise requires **separating presence errors from conversion errors**: S10 has required amount NULL so it must not be treated as `0` or defaulted to `NumberFormatException`. Records with typed amounts that fail domain rules must still go into the **business-evaluated** set.

### 25.2. Basic and Classification Questions

1. How many raw logical events and how many required fields are in the contract?
2. What are the grains of a raw event, conversion attempt, and terminal local evaluation?
3. How many events convert both `amount` and `event-time` cleanly?
4. How many events suffer **actual** type conversion errors?
5. How many events lack the required amount field, separate from conversion errors?
6. Is S07 a `NumberFormatException` under the contract, or a business-valid decimal value?
7. Which layer does S08's missing offset belong to? Can we auto-assign `Asia/Ho_Chi_Minh`?
8. Does S09 exceed the type range or exceed the business cap? Can both errors be concluded simultaneously?
9. How does S10 differ from S11 when looking at raw amount?
10. Does S11 convert? Why does business FAIL?
11. Does S12 convert? Why does business FAIL?
12. Does S13 fail at the conversion layer or business layer?
13. Does S14 have a type error on `amount`? What data error occurs?
14. Does S15 parse the timestamp cleanly? Why does it not belong to 09/12?
15. Can S16 be a valid status enum? Why does it still FAIL in a PAID-only stream?
16. Which day does S03 belong to in `Asia/Ho_Chi_Minh`? Does it PASS?
17. Does S04 at the exact 1,000,000 VND limit PASS?
18. How are S05 and S06 at opposite business-day boundaries classified?
19. Count terminal PASS, BUSINESS_FAIL, CONVERSION_ERROR, and MISSING_REQUIRED_FIELD.
20. Verify the conservation equation across all four terminal categories.

### 25.3. Metric and Arithmetic Questions

21. Compute conversion success coverage across all raw events.
22. Compute conversion error rate **excluding** missing required amount.
23. Compute required amount missing rate across all raw events.
24. Compute business evaluation coverage.
25. Compute business PASS among evaluated.
26. Compute business FAIL among evaluated.
27. Compute known PASS share across all raw events.
28. Compute known FAIL share across all raw events.
29. Compute the count and share of events not business-evaluated.
30. If the four unevaluated events can either PASS or FAIL after correction, what is the logical interval for the final PASS share?
31. Compute total `amount_vnd` of **events that PASSED all local rules**, excluding FAILed events.
32. If `S07` also had currency `USD`, how many findings should be recorded, and are amount rules evaluated?
33. If `S11` also received a blank customerId, does the count of business FAIL records increase? Can the finding count increase?
34. If the source sends an identical copy of S02 twice, what changes in raw delivery count and logical event count?
35. Suppose the contract lowers the max amount to 500,000 VND: which prior PASSes must be re-scored and which conclusions change?

### 25.4. Java/SQL Technical Questions

36. Sketch Java 17 code distinguishing missing amount, lexical invalid, and overflow.
37. Explain why `new BigDecimal("1000.90").longValue()` is dangerous and which API is safer.
38. What does `Boolean.parseBoolean("tru")` return? Does that prove the token obeys the boolean schema?
39. Why avoid `Double.parseDouble` for payment money when exactness is required?
40. Sketch Java code checking whether an event falls within a day using `ZoneId` and `[start,end)`.
41. Write a PostgreSQL query counting raw, typed, and parse errors at proper grain.
42. Write a query reconciling raw events that have **neither** a typed row nor rejected evidence.
43. If Java rejects offsetless timestamps while SQL `TIMESTAMPTZ` accepts them via session timezone, what divergence must be fixed?
44. Design rule outcomes when amount parsing fails while customer ID completeness can still be checked.
45. List at least 14 metadata fields needed in an error ledger for re-evaluation.

### 25.5. Operations and Testing Questions

46. If the producer corrects S07 from `3.5` to `3`, which checks must still run before acceptance?
47. If after a release conversion errors drop by half while reference UNKNOWN rises, can you claim quality improved?
48. Distinguish retrying the same raw event from a versioned producer correction.
49. Propose at least eight golden tests for conversion and business errors.
50. Write an honest dashboard message for the 16-event dataset, stating coverage, terminal outcomes, and limits on conclusions.


## 26. Exercise Solutions: Classification and Metrics

### 26.1. Population, Conversion, and Business Rules

**Q1.** There are **16 raw logical events**. The model contract has six fields `eventId,customerId,amountText,currency,eventAtText,status`. Fields can have different completeness and type rules; six fields does not mean all six convert to numbers or dates.

**Q2.** Raw logical event grain is `(source,tenant,event_id,source_version)` in the input snapshot, even though the fixture table omits tenant/version. Conversion attempt grain is `(event_key,parse_policy_version,attempt_id)`. Terminal local evaluation grain is `(run,event_key,parse_policy,business_rule_policy,evaluation_generation)`.

**Q3.** Both amount and timestamp convert cleanly on **12 records**: S01–S06 and S11–S16.

**Q4.** **Three conversion errors**: S07 decimal text violates integer lexical policy, S08 lacks an offset, S09 overflows signed long.

**Q5.** **One missing required amount**: S10 `amountText` is null; this is a presence/completeness error, not a `NumberFormatException` or default amount=0.

**Q6.** S07 `3.5` could parse with `BigDecimal` yet **violates the integer-only input contract**. Under this lesson's lexical regex, it is `INVALID_INTEGER_TEXT`. That is a conversion/representation contract failure, leaving no typed `long` to evaluate amount rules.

**Q7.** S08 lacks an offset, code `MISSING_OFFSET`. Do not auto-assign `Asia/Ho_Chi_Minh` because the contract mandates an explicit UTC offset; never substitute `LocalDateTime` for `OffsetDateTime`.

**Q8.** S09 is **OUT_OF_RANGE_LONG**. Under the `long` contract, business amount is unevaluated. Adding an independent `BigDecimal` magnitude rule requires versioning the method and data source; never turn one input into two confirmed business failures automatically.

**Q9.** S10 has amount NULL so **no value exists**; S11 has string `"0"`, which converts to long 0 and then triggers **AMOUNT_NOT_POSITIVE**. Never equate both under the same business error.

**Q10.** S11 parses long 0 cleanly, yet PAID amounts must exceed 0, so **BUSINESS_FAIL**.

**Q11.** S12 parses long −1 cleanly, yet amount is non-positive, so **BUSINESS_FAIL**. Negative values may be valid in another refund feed, just not here.

**Q12.** S13 currency `USD` is a valid `String`, failing the **VND-only business allowlist**, not amount/time conversion.

**Q13.** S14 amount 700 parses cleanly; all-spaces customerId violates **CUSTOMER_ID_REQUIRED**, a completeness/business-contract finding.

**Q14.** S15 timestamp parses cleanly; `2026-12-10T00:00:00+07:00` is the **exact exclusive endpoint** of 09/12, hence **OUTSIDE_BUSINESS_DAY**.

**Q15.** `REFUNDED` may be a valid enum in `PaymentStatus`, yet the **PAID-only** contract demands PAID status, hence **STATUS_NOT_PAID**.

**Q16.** `2026-12-09T03:00:00Z` equals **10:00 on 09/12 in `Asia/Ho_Chi_Minh`**, so S03 PASSes the window and remaining local rules.

**Q17.** S04 amount is exactly **1,000,000 VND**, and the upper bound is **inclusive**, so it PASSes.

**Q18.** S06 at `2026-12-09T00:00:00+07:00` is the **inclusive start**; S05 at `23:59:59+07:00` is before the exclusive end; both PASS.

**Q19.** **PASS=6, BUSINESS_FAIL=6, CONVERSION_ERROR=3, MISSING_REQUIRED_FIELD=1**.

**Q20.** Record-grain conservation:

\[
16=6+6+3+1.
\]

Do not count S10 as both missing amount and `AMOUNT_NOT_POSITIVE` since no typed amount exists.

### 26.2. Numerators, Denominators, and Certainty Bounds

**Q21.** Conversion success coverage:

\[
\frac{12}{16}=\boxed{75\%}.
\]

**Q22.** Conversion error rate (conversion errors only, excluding missing required):

\[
\frac{3}{16}=\boxed{18.75\%}.
\]

**Q23.** Required amount missing rate:

\[
\frac{1}{16}=\boxed{6.25\%}.
\]

**Q24.** Business evaluation coverage:

\[
\frac{12}{16}=\boxed{75\%}.
\]

**Q25.** Business PASS given evaluated:

\[
\frac{6}{12}=\boxed{50\%}.
\]

**Q26.** Business FAIL given evaluated:

\[
\frac{6}{12}=\boxed{50\%}.
\]

**Q27.** Known business PASS across raw:

\[
\frac{6}{16}=\boxed{37.5\%}.
\]

**Q28.** Known business FAIL across raw:

\[
\frac{6}{16}=\boxed{37.5\%}.
\]

**Q29.** **4 records not business-evaluated** from 3 conversion errors + 1 missing required field:

\[
\frac{4}{16}=\boxed{25\%}.
\]

**Q30.** Logical bounds when those four unevaluated records are later supplemented sufficiently to evaluate, with 16 logical events unchanged:

\[
\boxed{\frac{6}{16}=37.5\%}
\ \leq \mathrm{FinalPassShare}\leq\
\boxed{\frac{10}{16}=62.5\%}.
\]

Not a probabilistic estimate; never assume S10 can necessarily be fixed and PASS.

**Q31.** Sum of amounts for the six local PASSes:

\[
100000+1+500000+1000000+7000+40000
=\boxed{1,647,001\ \mathrm{VND}}.
\]

This is the sum of records passing local rules, **not settled money confirmed by a ledger**.

**Q32.** If S07 has both amount `3.5` and currency `USD`, record **one conversion finding** for amount and **one independent business finding** for currency. `AMOUNT_NOT_POSITIVE`/`AMOUNT_ABOVE_LIMIT` do not execute. The terminal record may be REJECTED due to conversion while retaining independent currency evidence.

**Q33.** S11 stays **one `BUSINESS_FAIL` record** even with a blank customerId added; **finding count increases** from one to two (amount not positive and customer required).

**Q34.** If S02 arrives twice with identical payload, raw delivery attempts rise from 16 to 17; **logical event count stays 16** if at-least-once retries are handled idempotently. If two differing payloads share the key, that is a conflicting duplicate requiring investigation, never silent dedup.

**Q35.** Lowering the upper bound to 500,000 requires **re-evaluating all applicable typed events** under the new rule version; among the six old PASSes, **S04=1,000,000** flips to FAIL while S03=500,000 remains PASS. Other R/P records must not have outcomes guessed from an aggregate total. Under the new amount rule, the fixture would yield **5 PASS, 7 BUSINESS_FAIL, 3 CONVERSION_ERROR, and 1 MISSING_REQUIRED_FIELD** with all other rules unchanged.


## 27. Exercise Solutions: Java, SQL, and Operations

### 27.1. Separating Conversion Errors Precisely

**Q36.** Java 17 sketch:

~~~java
String raw = amountText;
if (raw == null || raw.isBlank()) {
    // MISSING_REQUIRED_FIELD
} else {
    String token = raw.trim();

    if (!token.matches("-?[0-9]+")) {
        // INVALID_INTEGER_TEXT
    } else {
        try {
            long amountVnd = Long.parseLong(token);
            // Converted, now evaluate 1..1_000_000.
        } catch (NumberFormatException ex) {
            // OUT_OF_RANGE_LONG; keep field-level evidence.
        }
    }
}
~~~

This is an explanatory snippet; full code in section 8 uses `sealed Conversion` instead of comments and preserves raw provenance. For S10, the `null/blank` check runs before parsing; S07 fails lexical matching; S09 passes lexical matching yet overflows.

**Q37.** `new BigDecimal("1000.90").longValue()` returns 1000 and silently drops 0.90. Use `longValueExact()`, or `setScale(0,RoundingMode.UNNECESSARY).longValueExact()` if the contract allows decimals **with zero rounding allowed**. If the contract only accepts integer text, reject `1000.90` at the lexical layer first.

**Q38.** `Boolean.parseBoolean("tru")` returns `false`, **which does not mean the string is a valid boolean literal**. Run a strict vocabulary check for `"true"/"false"` before converting.

**Q39.** `double` uses approximate binary floating-point representation, cannot represent decimal money accurately, corrupts comparisons/sums, and admits `NaN`/`Infinity`. Choose `BigDecimal` from string or integer minor units per currency contract, with explicit scale/rounding.

**Q40.** Java time sketch:

~~~java
Instant instant = OffsetDateTime.parse(
    rawTime,
    DateTimeFormatter.ISO_OFFSET_DATE_TIME
).toInstant();

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate date = LocalDate.of(2026,12,9);

Instant start = date.atStartOfDay(zone).toInstant();
Instant end = date.plusDays(1)
    .atStartOfDay(zone).toInstant();

boolean inDay =
    !instant.isBefore(start) && instant.isBefore(end);
~~~

Run after checking that raw input has an offset and valid datetime syntax. S15 equals `end` so `inDay=false`; S03 UTC 03:00 is 10:00+07 so `true`.

### 27.2. SQL Reconciliation Without Dropping Unevaluated Records

**Q41.** Suppose `exercise_raw` has one row per expected raw logical event, `exercise_typed` holds typed successes, and `exercise_reject` can hold multiple findings per event:

~~~sql
SELECT
  (SELECT COUNT(*) FROM exercise_raw)
    AS raw_n,
  (SELECT COUNT(*) FROM exercise_typed)
    AS converted_n,
  (SELECT COUNT(DISTINCT event_id)
   FROM exercise_reject
   WHERE phase='CONVERSION')
    AS conversion_error_events,
  (SELECT COUNT(DISTINCT event_id)
   FROM exercise_reject
   WHERE phase='PRESENCE')
    AS missing_required_events;
~~~

Fixture expects **16, 12, 3, 1**. Ensure the source manifest confirms all 16 events; the raw table alone does not prove the source had no missing rows.

**Q42.** Find raw events with neither typed nor rejected evidence:

~~~sql
SELECT r.event_id
FROM exercise_raw AS r
WHERE NOT EXISTS (
    SELECT 1
    FROM exercise_typed AS t
    WHERE t.event_id=r.event_id
)
AND NOT EXISTS (
    SELECT 1
    FROM exercise_reject AS e
    WHERE e.event_id=r.event_id
);
~~~

The fixture returns **0 rows** if the ledger is complete. Production must join on source/version/policy/evaluation generation as well, not event ID alone.

**Q43.** That is a **parser contract divergence**: SQL implicitly applies a timezone to offsetless input while Java demands an explicit offset. Choose one **authoritative parsing policy**, test shared golden cases, and prevent downstream engines from independently casting raw values until semantics align. Never treat SQL's ability to cast R11/S08 as proof the input format was valid.

**Q44.** On amount lexical/overflow failure, `AMOUNT_POSITIVE` and `AMOUNT_MAXIMUM` must be `NOT_EVALUATED_DEPENDENCY`. Customer ID completeness can still PASS/FAIL independently, and currency/status vocabulary can still evaluate if inputs are valid. Persist per-rule `rule_state + reason_code`, not just an overall reject.

**Q45.** At least: `run_id, tenant_id, source_event_id, source_version, raw_snapshot_id, raw_payload_hash/ref, schema_version, parse_policy_version, business_rule_version, evaluation_generation, attempt_id, field_name, phase, rule_id, outcome, reason_code, received_at, evaluated_at, typed_value_provenance, source_owner, remediation_owner, reference_snapshot_id, correction_event_id, superseded_evaluation_id`. Log only safe evidence, avoiding storing full PII by default.

### 27.3. Fixing, Re-Evaluating, and Monitoring

**Q46.** After correcting `S07.amountText="3"`, verify source authority/version, reparse integer and timestamp, check positive amount/upper bound, VND currency, Customer ID, PAID status, business-day window, and then MDM/uniqueness/settlement if required by contract. Write a new evaluation generation, keep the historical parse-error record for S07, and confirm downstream ACK.

**Q47.** **Cannot conclude improvement.** Halving conversion errors while reference UNKNOWN rises means a critical dimension of quality **can no longer be verified**. Compare populations, coverage, and per-event outcomes on identical snapshots, verify whether the parser loosened rules, check MDM availability, and assess downstream impact before claiming better quality.

**Q48.** Retrying the same raw event is **redelivery or re-evaluation of the same source version/payload**; it must be idempotent without multiplying terminal evaluations. A producer correction is a **new input version with evidenced changes**, re-evaluated with before/after links; never delete old findings or treat the new version as an identical-payload duplicate.

**Q49.** Minimum golden tests:

1. Amount `"100"` parses cleanly and PASSes when within range.
2. Amount `"0"` parses cleanly yet FAILS business rules.
3. Amount `"-1"` parses cleanly yet FAILS business rules.
4. Amount `"3.5"` lexically rejected under integer-only contract.
5. Amount exceeding `Long.MAX_VALUE` reports `OUT_OF_RANGE_LONG`, without truncating or rounding.
6. NULL amount reports `MISSING_REQUIRED_FIELD`, not `NumberFormatException`.
7. Timestamp Feb 30 with offset is rejected.
8. Timestamp missing offset is rejected without guessing a zone.
9. Two timestamps with different offsets representing the same `Instant` share the same business-day outcome.
10. Inclusive start-of-day, exclusive end-of-day.
11. Currency `USD` is valid `String` yet FAILS domain check.
12. Status `REFUNDED` parses as enum yet FAILS PAID-only rule.
13. Blank Customer ID is a completeness failure; consistent Unicode whitespace policy.
14. Event with both invalid amount and `USD` currency keeps the independent currency finding and marks amount rules `NOT_EVALUATED`.
15. Duplicate raw deliveries do not inflate logical event or pass counts.
16. SQL–Java parity checks per-event/reason-code alignment without dropping rejected rows from denominators.

**Q50.** An honest dashboard message:

> Period `2026-12-09`, source `PAID_EVENTS`, academic policy version: **16 raw events**. **12 converted cleanly (75% coverage)**, **3 conversion errors (18.75%)**, and **1 event missing required amount (6.25%)**. Among the **12 business-evaluated events**, **6 PASS (50%)** and **6 BUSINESS_FAIL (50%)**. The **proven PASS share across all 16 events** is **6/16 = 37.5%**. Four events were not business-evaluated, so **the period cannot be declared 50% business-passing overall**, and `CERTIFIED_ALL_PASS` cannot be issued. Corrections and re-evaluation are required while preserving raw inputs and result history.

In real operations, add owners, reference-health state, and business-action impact. A pretty percentage never substitutes for complete evidence.

### 27.4. Changing Contracts Changes Results; Never Silently Rewrite History

- **Allowing decimal amounts:** S07 can parse via `BigDecimal`, yet a fractional-unit policy is needed; `3.5` may not be an acceptable whole-VND value.
- **Allowing a default timezone:** S08 can become a timestamp if approved, yet cannot be retroactively marked conversion-pass without a policy version.
- **Raising the amount upper bound:** can flip S04/S18 outcomes, yet does not fix currency/time/status failures.
- **Accepting `REFUNDED` in the feed:** S16 can be valid if dedicated refund amount and lifecycle rules exist; never simply delete `STATUS_NOT_PAID` and declare all refunds valid.
- **Changing S10 from NULL to 0:** clears the presence issue only to uncover **AMOUNT_NOT_POSITIVE**—a classic illustration that "parse succeeded" does not mean "business PASS."
- **Adding a reference requirement:** all six local PASSes still need MDM verification; if master data is unsealed, overall status can become **UNKNOWN_REFERENCE**, never keeping a `GLOBAL_PASS` label.

Whenever changing rules, record **change ID, policy version, effective time, affected cohort, old/new findings, and approvals**, preserving denominators and root causes when comparing metrics across periods.


## 28. Implementation Checklist: Separating Type Conversion from Business Data Quality

### 28.1. Source Contracts and Input Models

- [ ] Identify source/tenant, entity grain, source event key/version, and source snapshot.
- [ ] Define schema contracts for JSON **absent/null/string/object/number** without coercing everything via `String.valueOf`.
- [ ] Explicitly define required fields and blank/whitespace/Unicode policies.
- [ ] Preserve raw immutable payloads or controlled references/hashes for traceability.
- [ ] Never strip leading zeros from identity keys by misparsing them as numbers.
- [ ] Define monetary format contracts: integer vs. decimal, scale, currency, separators, signs, exponents, and locales.
- [ ] Define temporal format contracts: explicit UTC offset requirement, calendar strictness, allowed zones/precision, and business dates.
- [ ] Choose signed `long` vs. `BigDecimal` from actual range/scale requirements, never by guessing.
- [ ] Separate validations at source, adapter, consumer, and authority boundaries.
- [ ] Maintain rule/catalog versions and effective times for thresholds and mappings.
- [ ] Verify source manifests, partition completeness, and rule applicability.
- [ ] When sources allow corrections, define before/after policies and supersession IDs.

### 28.2. Java 17 Conversion Layer

- [ ] Check required presence **before** `Long.parseLong` / `OffsetDateTime.parse`.
- [ ] Never label NULL/blank strings as `NumberFormatException` just because the converter lacked a guard.
- [ ] Enforce strict lexical patterns matching the domain; reject arbitrary separators.
- [ ] Distinguish lexical invalid from `long` overflow.
- [ ] Never call `longValue()` to truncate fractional amounts when truncation is disallowed.
- [ ] Construct `BigDecimal` from strings with explicit scale/rounding policies for decimal money.
- [ ] Never use `double`/`float` for monetary values requiring exactness.
- [ ] Use `OffsetDateTime`/`Instant` for offset inputs; never inject timezones without evidence.
- [ ] Use `ZoneId`/`LocalDate` to compute business windows.
- [ ] Test leap days, timezone offsets, `[start,end)` boundaries, and missing-offset inputs.
- [ ] Catch `NumberFormatException`/`DateTimeParseException` at field converter boundaries, never catch-all.
- [ ] Never turn `OutOfMemoryError`, timeouts, cancellations, or code bugs into data FAILs.
- [ ] Build `TypedEvent` only when required typed fields succeed, retaining immutable raw references.
- [ ] Record error codes, fields, layers, and typed values rather than a bare `valid` boolean.
- [ ] Support recording multiple field errors independently without blocking detection of other defects.
- [ ] Never default missing/bad inputs to `0`, `Instant.now()`, or `CUNKNOWN` without approval.

### 28.3. Post-Conversion Business Rules

- [ ] Execute business rules along a dependency DAG; unparsed fields yield `NOT_EVALUATED` for dependent rules.
- [ ] Declare versioned policies for amount positivity, upper bounds, currencies, and statuses.
- [ ] Score Customer ID nonblank completeness separately, never merged into amount types.
- [ ] Never silently map unknown enum/boolean strings to a valid value.
- [ ] Cleanly parsed timestamps outside the window emit business findings, not `DateTimeParseException`.
- [ ] Business failures retain type/field/evidence codes rather than misusing parser exceptions.
- [ ] Support multiple rule findings per event without inflating affected-event counts.
- [ ] Run cross-record uniqueness, state transitions, and referential checks at the right logical grain.
- [ ] MDM/reference lookups enforce authority, tenant, as-of, snapshot readiness, and match uniqueness.
- [ ] If master data is missing or validators time out, emit `UNKNOWN`/`NOT_EVALUATED`, never infer missing customer.
- [ ] Local PASS never substitutes for accuracy verification against invoice/settlement ledgers.
- [ ] Business gates HOLD/QUARANTINE/PROVISIONAL define severity-matched policies and owners.

### 28.4. PostgreSQL, Metrics, and Parity

- [ ] Store raw, typed, parse rejections, and business results **separately yet key-linked**.
- [ ] Never run bulk casts on unvalidated raw text and lose an entire batch on one bad row.
- [ ] Align Java and SQL input formats, null/whitespace/timezone contracts; test all divergences.
- [ ] Maintain golden fixtures for `R01–R18` and every outcome/reason code.
- [ ] Ensure SQL/JDBC typed amounts never lose scale or overflow on write.
- [ ] Ensure SQL `TIMESTAMPTZ` does not silently accept offsetless input against Java contracts.
- [ ] Compute denominators from source manifests/eligible records, not only successful sink writes.
- [ ] Count conversion-error events by distinct logical keys, not field finding rows.
- [ ] Display business evaluation coverage alongside business pass/fail ratios.
- [ ] Exclude `NOT_EVALUATED` from conditional denominators **while still publishing the coverage gap**.
- [ ] Verify raw → typed or rejected reconciliation with zero unaccounted events.
- [ ] Forbid conflicting typed and rejected terminal states in the same generation.
- [ ] Maintain reprocessing ledgers preserving prior generations; retries must not inflate logical events.
- [ ] Pin parser/rule versions and source snapshots when comparing KPIs over time.
- [ ] Never advertise `7/14` as the business PASS rate of all 18 raw events.
- [ ] Compare **per-event/parity** outcomes, not just matching aggregate percentages.
- [ ] Report N/A when denominator=0; never default to 100% for pretty dashboards.

### 28.5. Operations, Security, and Testing

- [ ] Quarantine/DLQs have durable evidence and replay/correction workflows.
- [ ] Retries enforce backoff/idempotency rather than looping infinitely on malformed payloads.
- [ ] Producers fix raw inputs via approved versioned corrections without mutating history.
- [ ] Assign owners for source fields, parsers, business rules, MDM/references, and consumer actions.
- [ ] Alert when conversion errors spike, business evaluation coverage drops, or master references go UNKNOWN.
- [ ] Dashboards separate conversion failures, business violations, and checker execution failures.
- [ ] Maintain golden tests for null/blank, invalid text, overflow, fractions, 0/negative/max amounts, USD, statuses, dates/times, DST/offsets, and duplicated events.
- [ ] Test exact start-inclusive/end-exclusive boundaries and currency decimal rounding.
- [ ] Run canary/side-by-side comparisons when changing parsers, schemas, or business policies.
- [ ] Never log PII, raw secrets, or stack traces in public logs.
- [ ] Audit, approve, and track impact for all corrections and re-evaluations.
- [ ] Verify downstream side effects to prevent double charges after replays.
- [ ] Require incident closure evidence; never close merely because parsing succeeded.
- [ ] Keep domain Content QA separate from knowledge authoring; Java/SQL execution and integration verification follow downstream QA procedures.

### 28.6. Five Minimum Questions Before Accepting an Event

1. **Was a raw field actually received per the schema contract?** Or is the field absent/null/blank/type-mismatched?
2. **Was it converted cleanly to the target type without truncation, overflow, or guessed timezones?**
3. **Once converted, does the value satisfy business predicates under the right policy/version?**
4. **Do checks needing authority or dataset scope have sufficient evidence to conclude?**
5. **If evidence is insufficient, do outcomes retain `NOT_EVALUATED`/`UNKNOWN` and coverage gaps instead of defaulting to PASS/FAIL?**

A system answering all five questions curbs ingestion bugs, false data quality findings, and under-covered reports.

## 29. Summary: Type Conversion Is Only the First Step of Data Quality Checking

1. **Type conversion errors** occur when a raw field cannot be interpreted into its target type per contract: `"12x00"`, `long` overflow, Feb 30, or timestamps missing offsets.
2. **Business quality failures** occur when an already-interpreted value violates policy: 0/negative/over-cap amounts, `USD` in a VND-only feed, blank customer IDs, non-PAID statuses, or out-of-window event times.
3. **Missing fields** form their own layer: JSON absent properties, JSON null, and empty strings are not identical to conversion exceptions.
4. **Never throw `NumberFormatException` to report business amount FAILs**, and never use a catch-all exception block to disguise infrastructure faults or code bugs as bad data.
5. **Java 17** requires typed immutable records and structured conversion outcomes: `Parsed`/`Rejected`, reason codes, fields/layers, and provenance.
6. **`BigDecimal`/`long`** must be chosen per unit/scale/range; `double` and inexact conversions silently destroy monetary truth.
7. **`OffsetDateTime→Instant`** establishes absolute instants; use `LocalDate`/`ZoneId` to check contract business days rather than raw prefix/offset string matching.
8. An enum token can parse cleanly yet violate business state; `Boolean.parseBoolean("tru")` illustrates how lenient converters mask invalid literals.
9. **Dependency-aware validation** preserves FAILs on evaluated rules and `NOT_EVALUATED` on rules missing typed inputs; never multiply one conversion error into many business failures.
10. The main fixture has **18 raw events**, **14 converted**, **4 conversion errors**, **7 business PASS**, and **7 business FAIL**.
11. **Business evaluation coverage = 14/18 = 77.78%**, while **PASS among evaluated = 7/14 = 50%**, and **known PASS across raw = 7/18 = 38.89%**. Denominators are never interchangeable.
12. **Four conversion-error records are business-unverified**, so if fully supplemented later, the final PASS share has a **logical bound of 38.89%–61.11%** on the fixed fixture—not a forecast.
13. PostgreSQL should store **raw, typed, rejections, and business evaluations** separately, reconcile key sets, and cross-check per-event evidence with Java without blind raw casts or session-timezone drift.
14. **Local field/business PASS** does not prove Customer MDM referential integrity, settlement-ledger accuracy, uniqueness, or sequence consistency.
15. **Raw delivery attempts, logical events, findings, and evaluation generations** are distinct grains; prevent double counting during retries and corrections.
16. Quarantine, replay, and remediation require source ownership, idempotency, before/after lineage, and versions; never silently alter raw payloads just to force parsers through.
17. Quality dashboards must show **conversion coverage, business evaluation coverage, conditional PASS/FAIL, `UNKNOWN`/`NOT_EVALUATED`, and reasons**. A pretty ratio lacking its denominator is untrustworthy.
18. In **DATA_QUALITY**, a parser is a **tool that turns representations into typed values**; business owners determine whether **those values carry the right meaning, entity, source, state, and timing**.

**Closing checkpoint question:** *"When a source string is unusable, does the system know whether the field was missing, unconvertible text, a typed value breaking business rules, insufficient reference data, or an incomplete validator—and does it preserve the right evidence for each case?"* Distinguishing these cases is essential for implementing **Java data quality checks** accurately, auditably, and safely in production.
