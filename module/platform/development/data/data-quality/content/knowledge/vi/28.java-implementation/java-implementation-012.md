# Kiểm thử quy tắc và bộ thực thi bằng JUnit

Một bộ kiểm soát chất lượng dữ liệu chạy xong mà không ném ngoại lệ. Có 10 sự kiện đã tiếp nhận, 8 quy tắc được đăng ký, bảng kết quả chứa 80 dòng kiểm tra, bảng fact có bốn dòng và tổng tiền 21.000 VND. Liệu dữ liệu đã sẵn sàng cho Finance? **Chưa.** Manifest nguồn kỳ vọng 12 sự kiện, chỉ chín sự kiện đến đúng cutoff; có business-key duplicate, một số tiền bằng không, một mã khách hàng rỗng, email bắt buộc bị thiếu và trạng thái không xác định.

Một test như `assertDoesNotThrow(engine::run)` có thể xanh trong lúc dữ liệu sai, executor bỏ qua lỗi hoặc người dùng cuối nhận nhầm bản ghi. Bài **“Kiểm thử quy tắc và bộ thực thi bằng JUnit”** thuộc chương **Triển khai với Java**, mô-đun **DATA_QUALITY**: đánh giá dữ liệu về **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** thay vì chỉ kiểm định dạng; ứng dụng data profiling, quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline bằng SQL và Java.

Trọng tâm là **Java 17 và JUnit Jupiter 5**: test oracle độc lập, fixture có lỗi cố ý, `@Test`/`@ParameterizedTest`/`@MethodSource`, `Clock.fixed`, model kết quả có kiểu, exact reconciliation, regression/metamorphic/fault-injection tests, integration PostgreSQL và CI. Mọi nguồn, ngưỡng, ngày tháng và sự kiện trong bài là **dữ liệu giả định để học**. Mã chỉ được giới thiệu, **chưa được biên dịch/chạy thử trong tác vụ tạo bài**.

> **Nguyên tắc:** Một **JUnit test PASS** có nghĩa implementation trả đúng outcome theo oracle, kể cả khi outcome đó là **FAIL của dữ liệu**. Nó không có nghĩa data snapshot READY. Phải kiểm riêng correctness của rule, completeness của executor, tính tin cậy measurement, quyết định bản ghi và consumer hard gates.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **unit test của rule**, **unit test của executor**, **integration/contract**, **property/metamorphic**, **fault-injection**, **concurrency** và **end-to-end test**.
2. Thiết kế **oracle nghiệp vụ độc lập** với code production và đánh giá cả outcome, reason code, subject key, measurement state, provenance.
3. Dùng JUnit Jupiter 5 `@Test`, `@BeforeEach`, `@ParameterizedTest`, `@MethodSource`, `@ValueSource`, `@NullAndEmptySource`, `@TestFactory`, `@Tag` và `assertAll`.
4. Viết kiểm thử deterministic với `Clock.fixed`/`Clock.offset`, không `Thread.sleep` để kiểm cutoff.
5. Phân biệt `PASS`/`FAIL`/`UNKNOWN`/`NOT_APPLICABLE`/`ERROR` và không đổi missing measurement thành PASS.
6. Kiểm đúng **số kết quả, unique event-rule pairs và rule coverage**, không chấp nhận missing/duplicated results.
7. Kiểm **manifest kỳ vọng độc lập** với observed, tách on-time với as-of source completeness.
8. Kiểm business-key uniqueness theo tenant/source/order/event kind; phân biệt source event và retry attempt.
9. Bảo vệ accepted-only materialization và **exact key/time/value/currency parity**.
10. Thiết kế ma trận kiểm thử có tình huống NULL, missing, boundary, mutation, version drift, reference timeout và concurrent writes.
11. Diễn giải fixture **12 expected / 10 observed / 9 on-time**, **80 checks = 66 PASS + 7 FAIL + 1 UNKNOWN + 6 N/A**, **4 accepted / 6 quarantined** và **Finance BLOCK**.
12. Tổ chức CI để code tests xanh không thay thế data product readiness gates.

## 2. Kiểm thử rule khác kiểm thử executor

Một **rule** trả một kết quả cho một subject:

```text
raw event + immutable EvaluationContext + RuleSpec
           ↓
  CheckResult(outcome, reason, evidence)
```

Ví dụ quy tắc `required.customer` phải trả `FAIL/MISSING_CUSTOMER` cho chuỗi chỉ có khoảng trắng. Unit test của quy tắc chứng minh điều đó.

Một **executor** phải làm nhiều hơn:

```text
source snapshot + canonical event IDs
        + pinned rule catalog + context
                   ↓
     run each required (event,rule) pair
                   ↓
     validate result identity/finality
                   ↓
     rollup count/rate with denominator
                   ↓
     ACCEPTED / QUARANTINED / PENDING
                   ↓
     manifest → observed source completeness
                   ↓
     accepted → published fact exact parity
                   ↓
     consumer-specific READY/BLOCK/UNKNOWN
```

Nếu executor vô tình `continue` khi gặp customer NULL, một row có thể **thiếu bảy kết quả kiểm tra**. Rule unit tests vẫn xanh, nhưng executor test cần phát hiện `MISSING_REQUIRED_RULE_RESULT`.

| Test | Đối tượng | Điều cần assert |
|---|---|---|
| Rule unit | Một trường / một event | Outcome **và** reason |
| Executor coverage | N events × R rules | Exactly N×R **unique pairs** |
| Rollup | Check results | Đúng numerator, denominator, UNKNOWN/N/A |
| Decision | Multiple rule outcomes/event | Accepted/quarantine/pending và all reasons |
| Manifest | Source inventory | Expected vs observed by cutoff/as-of |
| Publication | Accepted vs fact | Exact keys **và** values |
| Integration | SQL/Java/reference/storage | Cùng semantics/snapshot |
| Failure injection | Missing dependency/timeout | ERROR/UNKNOWN, never silent PASS |
| Consumer policy | Source+quality+parity | READY/BLOCK/UNKNOWN theo mục đích |

## 3. Chốt ngữ cảnh trước khi viết expected

Một test cần pin các thông số:

```text
service              DATA_QUALITY
module_chapter       Triển khai với Java
source_snapshot      source-W0-v1
run_id               dq-junit-W0-v1
tenant/source        T1 / ORDER_API
rule_set_version     dq-rules-v1

business grain:
  tenant + source + normalized_order_id + event_kind
source event identity:
  tenant + source + event_id

event window UTC:
  [2026-12-10T10:00:00Z, 2026-12-10T10:10:00Z)
receipt cutoff:
  2026-12-10T10:15:00Z (inclusive)
evaluation as-of:
  2026-12-10T10:20:00Z
future allowance:
  PT60S

verified manifest:
  P0 expected unique events = 6
  P1 expected unique events = 6
  total expected            = 12

observed at as-of:
  P0 = 6, P1 = 4, total = 10
observed by cutoff:
  P0 = 6, P1 = 3, total = 9
```

**Nguồn kỳ vọng** phải lấy từ verified manifest/contract độc lập, không tự suy expected=observed. Manifest ở đây có **số đếm**, không chứa toàn bộ expected IDs. Vì vậy ta biết thiếu **hai event IDs theo count**, **không** biết chúng là ai hay amount bao nhiêu.

## 4. Fixture vàng: mười canonical events, tám rules

Tất cả có `eventKind='SALE_CONFIRMED'`, currency `VND`, eventAt lần lượt `10:00Z` đến `10:09Z`; event IDs E001…E010. Các event thường được nhận 30 giây sau eventAt, riêng E009 đến `10:17Z` (late) và E010 đúng `10:15Z` (cutoff inclusive). E001–E006 ở P0, E007–E010 ở P1.

| Event | Order | Status | Customer | Email | Amount VND | Lỗi |
|---|---|---|---|---|---:|---|
| E001 | O001 | SUBMITTED | C001 | NULL | 1.000 | Không |
| E002 | O002 | FULFILLED | C002 | a@example.test | 2.000 | Không |
| E003 | O003 | SUBMITTED | **'   '** | NULL | 3.000 | Customer missing |
| E004 | O004 | SUBMITTED | C004 | NULL | **0** | Nonpositive amount |
| E005 | O005 | FULFILLED | C005 | **NULL** | 5.000 | Missing conditional email |
| E006 | O006 | **NULL** | C006 | NULL | 6.000 | Invalid status; email applicability UNKNOWN |
| E007 | **O007** | SUBMITTED | C007 | NULL | 7.000 | Business duplicate E009 |
| E008 | O008 | FULFILLED | C008 | b@example.test | 8.000 | Không |
| E009 | **O007** | SUBMITTED | C009 | NULL | 9.000 | Duplicate **và** late |
| E010 | O010 | SUBMITTED | C010 | NULL | 10.000 | Không, nhận đúng cutoff |

Có **8 quy tắc bắt buộc**:

| Rule | Dimension | Điều kiện chính |
|---|---|---|
| CUSTOMER_REQUIRED | Completeness | Customer nonblank |
| AMOUNT_POSITIVE | Validity | Amount != NULL, >0 |
| STATUS_VALID | Validity | SUBMITTED hoặc FULFILLED |
| EMAIL_IF_FULFILLED | Completeness | FULFILLED phải có email; SUBMITTED N/A; status unknown → UNKNOWN |
| BUSINESS_UNIQUE | Uniqueness | Một event ID per business key |
| RECEIVED_BY_CUTOFF | Timeliness | receivedAt <= cutoff |
| EVENT_IN_WINDOW | Validity | start <= eventAt < end |
| EVENT_NOT_FUTURE | Timeliness | eventAt <= asOf + 60s; eventAt NULL → N/A và window FAIL |

Các chiều **accuracy** và **consistency** có thể được thêm bằng reference checks, SQL parity hoặc cross-system contract tests; tám rules demo **không** được hiểu là kiểm đủ sáu dimensions cho data product production.

### 4.1. Oracle phải được viết **trước khi** gọi implementation

| Rule | PASS | FAIL | UNKNOWN | N/A |
|---|---:|---:|---:|---:|
| CUSTOMER_REQUIRED | 9 | 1 | 0 | 0 |
| AMOUNT_POSITIVE | 9 | 1 | 0 | 0 |
| STATUS_VALID | 9 | 1 | 0 | 0 |
| EMAIL_IF_FULFILLED | 2 | 1 | 1 | 6 |
| BUSINESS_UNIQUE | 8 | 2 | 0 | 0 |
| RECEIVED_BY_CUTOFF | 9 | 1 | 0 | 0 |
| EVENT_IN_WINDOW | 10 | 0 | 0 | 0 |
| EVENT_NOT_FUTURE | 10 | 0 | 0 | 0 |
| **Tổng** | **66** | **7** | **1** | **6** |

```text
events                         10
rules per event                 8
check result observations      80
PASS                           66
FAIL                            7
UNKNOWN                         1
NOT_APPLICABLE                  6

unique failed event IDs         6
  E003 MISSING_CUSTOMER
  E004 NON_POSITIVE_AMOUNT
  E005 MISSING_FULFILLED_EMAIL
  E006 INVALID_STATUS + UNKNOWN email
  E007 DUPLICATE_BUSINESS_KEY
  E009 DUPLICATE_BUSINESS_KEY + LATE_RECEIPT

accepted E001,E002,E008,E010   4
quarantined                    6
accepted amount VND         21000

source at cutoff               9/12 = 75%
source at as-of               10/12 = 83.3333%
Finance full-source          BLOCK
```

**Bảy FAIL là số lần vi phạm rule, không phải số event lỗi.** E009 có hai FAIL; E006 có một FAIL và một UNKNOWN. Tập unique quarantined gồm **sáu event IDs**. Test phải kiểm cả số lần vi phạm và tập IDs.

## 5. Test oracle độc lập với production code

**Sai**:

```java
var actual = engine.evaluate(fixture);
var expected = engine.evaluate(fixture);
assertEquals(expected, actual);
```

Đây là kiểm tính lặp lại, không chứng minh rule đúng. Test khác `assertTrue(actual != null)` cũng quá yếu.

**Đúng hơn**:

```java
assertEquals(
    Outcome.FAIL,
    resultFor("E003", Rule.CUSTOMER_REQUIRED).outcome()
);
assertEquals(
    "MISSING_CUSTOMER",
    resultFor("E003", Rule.CUSTOMER_REQUIRED).reasonCode()
);
```

Bài test JUnit **PASS khi rule nhận diện đúng lỗi của dữ liệu**. Ngược lại, nếu code trả PASS cho E003, JUnit phải FAIL. Expected reason/ID được rút từ **fixture thủ công và source contract**, không tính bằng cùng thuật toán cần test.

### 5.1. Đừng kiểm một con số tổng duy nhất

`assertEquals(80,checks.size())` có thể PASS khi một event thiếu rule A nhưng lại có hai kết quả rule B. Cần assert **80 unique pairs `(eventId,ruleId)`** và đúng run/snapshot/as-of.

### 5.2. Đừng chỉ kiểm enum FAIL

Nếu engine gán nhầm reason `INVALID_AMOUNT` cho E003 missing customer, một processor có thể chuyển ticket cho sai nhóm. Assert outcome, **reason**, **subject key**, **rule version**, **measurement status** và **evidence ref**.

## 6. JUnit Jupiter 5 với Java 17

Ví dụ Maven POM cho **dự án demo riêng**, không viết/sửa POM của repository trong nhiệm vụ này. Các phiên bản là ví dụ có thể pin, **không phải tuyên bố phiên bản mới nhất**.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
 xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>edu.example</groupId>
  <artifactId>quality-junit-demo</artifactId>
  <version>1.0</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.4</version>
      <scope>test</scope>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.5.2</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Cấu trúc bài tập:

```text
src/main/java/QualityRuleEngine.java
src/test/java/QualityRuleEngineTest.java
```

Lệnh người học có thể chạy trong project demo:

```text
mvn -B test
mvn -B -Dtest=QualityRuleEngineTest test
```

Những lệnh này **không được chạy trong lượt ghi Markdown**. JUnit Jupiter sử dụng `org.junit.jupiter.api.Test`, không nhầm với `org.junit.Test` của JUnit 4 nếu project không có engine tương thích.

## 7. Mô hình kết quả typed và bất biến

Không nên chỉ dùng `boolean passed`. Một phép kiểm cần:

```text
run ID, source snapshot ID
event subject ID, rule ID/version
Outcome: PASS/FAIL/UNKNOWN/NOT_APPLICABLE/ERROR
Measurement: FINAL/PROVISIONAL/MISSING/UNTRUSTED
reason code for FAIL/UNKNOWN/ERROR
restricted evidence ref
evaluated as-of
```

Một `Outcome.FAIL` với `Measurement.FINAL` là **hoàn toàn hợp lệ**: đã kiểm xong và thấy dữ liệu sai. Một `Outcome.PASS` với `MISSING_MEASUREMENT` là mâu thuẫn và phải reject.

`NOT_APPLICABLE` chỉ khi đã **chứng minh** rule không thuộc population. Với `status=SUBMITTED`, email required = N/A; với `status=NULL`, không thể biết email có bắt buộc → **UNKNOWN**. Không tự đổi UNKNOWN thành PASS/N/A để denominator đẹp.

## 8. Java 17: engine minh họa có thể kiểm bằng JUnit

Mã sau dùng **một file `QualityRuleEngine.java`** trong project demo. Nó không gọi database hoặc queue, không load reference thật. Các `record` giúp tách ngữ cảnh, kết quả, decision, source metric và parity. `Clock` được inject để mọi evaluation có **một as-of cố định**.

```java
import java.time.*;
import java.util.*;
import java.util.stream.Collectors;

public final class QualityRuleEngine {
    private QualityRuleEngine() {}

    public enum Outcome {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE, ERROR
    }
    public enum Measurement {
        FINAL, PROVISIONAL,
        MISSING_MEASUREMENT, UNTRUSTED_EVIDENCE
    }
    public enum Disposition {
        ACCEPTED, QUARANTINED, PENDING
    }
    public enum Readiness {
        READY, BLOCK, UNKNOWN
    }
    public enum Rule {
        CUSTOMER_REQUIRED,
        AMOUNT_POSITIVE,
        STATUS_VALID,
        EMAIL_IF_FULFILLED,
        BUSINESS_UNIQUE,
        RECEIVED_BY_CUTOFF,
        EVENT_IN_WINDOW,
        EVENT_NOT_FUTURE
    }

    static void requireText(String value) {
        if (value==null || value.isBlank()) {
            throw new IllegalArgumentException(
                "MISSING_REQUIRED_ID"
            );
        }
    }

    public record Manifest(
        String ref,
        Map<String,Integer> expected,
        boolean closed,
        boolean verified
    ) {
        public Manifest {
            requireText(ref);
            expected=Map.copyOf(expected);
            for (var entry:expected.entrySet()) {
                requireText(entry.getKey());
                if (entry.getValue()<0)
                    throw new IllegalArgumentException(
                        "NEGATIVE_EXPECTED_COUNT"
                    );
            }
        }
        public long totalExpected() {
            return expected.values().stream()
                .mapToLong(Integer::longValue).sum();
        }
    }

    public record Context(
        String runId,
        String snapshot,
        String tenant,
        String source,
        String ruleVersion,
        Instant windowStart,
        Instant windowEnd,
        Instant cutoff,
        Instant asOf,
        Duration futureAllowance,
        Manifest manifest
    ) {
        public Context {
            requireText(runId);
            requireText(snapshot);
            requireText(tenant);
            requireText(source);
            requireText(ruleVersion);
            Objects.requireNonNull(windowStart);
            Objects.requireNonNull(windowEnd);
            Objects.requireNonNull(cutoff);
            Objects.requireNonNull(asOf);
            Objects.requireNonNull(futureAllowance);
            Objects.requireNonNull(manifest);
            if (!windowStart.isBefore(windowEnd)
                || cutoff.isBefore(windowEnd)
                || asOf.isBefore(cutoff)
                || futureAllowance.isNegative()) {
                throw new IllegalArgumentException(
                    "INVALID_TIME_CONTEXT"
                );
            }
        }
    }

    public record Event(
        String id,
        String tenant,
        String source,
        String partition,
        String orderId,
        String kind,
        String status,
        String customerId,
        String email,
        Long amountMinor,
        String currency,
        Instant eventAt,
        Instant receivedAt
    ) {
        public Event {
            requireText(id);
            requireText(tenant);
            requireText(source);
            requireText(partition);
            requireText(kind);
            requireText(currency);
            Objects.requireNonNull(receivedAt);
        }
    }

    public record BusinessKey(
        String tenant,String source,
        String orderId,String kind
    ) {}

    public record Check(
        String runId,
        String snapshot,
        String eventId,
        Rule rule,
        Outcome outcome,
        Measurement measurement,
        String reason,
        String evidenceRef,
        Instant asOf
    ) {
        public Check {
            requireText(runId);
            requireText(snapshot);
            requireText(eventId);
            requireText(evidenceRef);
            Objects.requireNonNull(rule);
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(measurement);
            Objects.requireNonNull(asOf);
            if (outcome==Outcome.PASS
                && measurement!=Measurement.FINAL) {
                throw new IllegalArgumentException(
                    "PASS_NEEDS_FINAL_EVIDENCE"
                );
            }
            if (outcome==Outcome.FAIL
                || outcome==Outcome.UNKNOWN
                || outcome==Outcome.ERROR) {
                requireText(reason);
            }
            if ((outcome==Outcome.PASS
                || outcome==Outcome.NOT_APPLICABLE)
                && reason!=null) {
                throw new IllegalArgumentException(
                    "UNEXPECTED_REASON"
                );
            }
        }
    }

    public record RuleCounts(
        long pass,long fail,
        long unknown,long na,long error
    ) {
        public long total() {
            return pass+fail+unknown+na+error;
        }
    }

    public record SourceMetric(
        long expected,long asOfUnique,long onTimeUnique,
        Map<String,Long> seenByPart,
        Map<String,Long> onTimeByPart,
        Measurement measurement,
        Outcome outcome,
        String reason
    ) {
        public SourceMetric {
            seenByPart=Map.copyOf(seenByPart);
            onTimeByPart=Map.copyOf(onTimeByPart);
        }
    }

    public record Decision(
        String eventId,
        Disposition disposition,
        List<String> reasons
    ) {
        public Decision {
            reasons=List.copyOf(reasons);
        }
    }

    public record Fact(
        String snapshot,String tenant,String source,
        String eventId,String orderId,
        Instant eventAt,long amountMinor,String currency
    ) {}

    public record Parity(
        boolean exact,List<String> differences,long total
    ) {
        public Parity {
            differences=List.copyOf(differences);
        }
    }
    public record Gate(
        Readiness readiness,List<String> reasons
    ) {
        public Gate {
            reasons=List.copyOf(reasons);
        }
    }

    static Instant time(String text) {
        return Instant.parse(
            "2026-12-10T"+text+"Z"
        );
    }
    static String id(String prefix,int n) {
        return prefix+String.format(
            Locale.ROOT,"%03d",n
        );
    }
    public static String normalize(String raw) {
        if (raw==null)return null;
        String value=raw.strip();
        return value.isEmpty()?null:value;
    }

    public static Context fixtureContext(Clock clock) {
        return new Context(
            "dq-junit-W0-v1","source-W0-v1",
            "T1","ORDER_API","dq-rules-v1",
            time("10:00:00"),time("10:10:00"),
            time("10:15:00"),clock.instant(),
            Duration.ofSeconds(60),
            new Manifest(
                "manifest-W0-v1",Map.of(
                    "P0",6,"P1",6
                ),true,true
            )
        );
    }

    public static List<Event> fixture() {
        List<Event> out=new ArrayList<>();
        for(int i=1;i<=10;i++) {
            Instant eventAt=time(String.format(
                Locale.ROOT,"10:%02d:00",i-1
            ));
            Instant received=i==9?time("10:17:00")
                :i==10?time("10:15:00")
                :eventAt.plusSeconds(30);
            String status=i==6?null:
                (i==2||i==5||i==8)
                    ?"FULFILLED":"SUBMITTED";
            String email=i==2?"a@example.test"
                :i==8?"b@example.test":null;
            out.add(new Event(
                id("E",i),"T1","ORDER_API",
                i<=6?"P0":"P1",
                i==9?"O007":id("O",i),
                "SALE_CONFIRMED",status,
                i==3?"   ":id("C",i),
                email,i==4?0L:1000L*i,
                "VND",eventAt,received
            ));
        }
        return List.copyOf(out);
    }

    public static Outcome customerOutcome(String raw) {
        return normalize(raw)==null
            ?Outcome.FAIL:Outcome.PASS;
    }
    public static Outcome cutoffOutcome(
        Instant received,Instant cutoff
    ) {
        return received.isAfter(cutoff)
            ?Outcome.FAIL:Outcome.PASS;
    }
    public static Outcome futureOutcome(
        Instant eventAt,Instant asOf,
        Duration allowance
    ) {
        if (eventAt==null)
            return Outcome.NOT_APPLICABLE;
        return eventAt.isAfter(asOf.plus(allowance))
            ?Outcome.FAIL:Outcome.PASS;
    }
    static boolean inWindow(Instant t,Context ctx) {
        return t!=null
            && !t.isBefore(ctx.windowStart())
            && t.isBefore(ctx.windowEnd());
    }

    public static void validateInput(
        Context ctx,List<Event> events
    ) {
        Set<String> ids=new HashSet<>();
        for(Event e:events) {
            if (!ctx.tenant().equals(e.tenant())
                || !ctx.source().equals(e.source())) {
                throw new IllegalArgumentException(
                    "SOURCE_SCOPE_MISMATCH"
                );
            }
            if (!ids.add(e.id())) {
                throw new IllegalArgumentException(
                    "DUPLICATE_CANONICAL_EVENT_ID"
                );
            }
            if (e.receivedAt().isAfter(ctx.asOf())) {
                throw new IllegalArgumentException(
                    "RECEIPT_AFTER_ASOF"
                );
            }
        }
    }

    static Check result(
        Context ctx,Event e,Rule r,
        Outcome outcome,String reason
    ) {
        return new Check(
            ctx.runId(),ctx.snapshot(),e.id(),
            r,outcome,Measurement.FINAL,reason,
            "restricted://demo/dq/"+e.id(),
            ctx.asOf()
        );
    }

    public static List<Check> evaluate(
        Context ctx,List<Event> events
    ) {
        validateInput(ctx,events);
        Map<BusinessKey,Long> groupSizes=
            new HashMap<>();
        for(Event e:events) {
            String order=normalize(e.orderId());
            if(order!=null) {
                groupSizes.merge(
                    new BusinessKey(
                        e.tenant(),e.source(),
                        order,e.kind()
                    ),1L,Long::sum
                );
            }
        }
        List<Check> checks=new ArrayList<>();

        for(Event e:events) {
            // 1. Customer required.
            Outcome cust=customerOutcome(e.customerId());
            checks.add(result(ctx,e,Rule.CUSTOMER_REQUIRED,
                cust,cust==Outcome.FAIL
                    ?"MISSING_CUSTOMER":null));

            // 2. Positive monetary amount.
            Outcome amount=e.amountMinor()!=null
                && e.amountMinor()>0
                    ?Outcome.PASS:Outcome.FAIL;
            String amountReason=e.amountMinor()==null
                ?"MISSING_AMOUNT"
                :amount==Outcome.FAIL
                    ?"NON_POSITIVE_AMOUNT":null;
            checks.add(result(ctx,e,Rule.AMOUNT_POSITIVE,
                amount,amountReason));

            // 3. Status domain.
            boolean known="SUBMITTED".equals(e.status())
                ||"FULFILLED".equals(e.status());
            checks.add(result(ctx,e,Rule.STATUS_VALID,
                known?Outcome.PASS:Outcome.FAIL,
                known?null:"INVALID_STATUS"));

            // 4. Email applicability.
            if("FULFILLED".equals(e.status())) {
                boolean missing=normalize(e.email())==null;
                checks.add(result(ctx,e,Rule.EMAIL_IF_FULFILLED,
                    missing?Outcome.FAIL:Outcome.PASS,
                    missing?"MISSING_FULFILLED_EMAIL":null));
            } else if("SUBMITTED".equals(e.status())) {
                checks.add(result(ctx,e,Rule.EMAIL_IF_FULFILLED,
                    Outcome.NOT_APPLICABLE,null));
            } else {
                checks.add(result(ctx,e,Rule.EMAIL_IF_FULFILLED,
                    Outcome.UNKNOWN,"UNRESOLVED_STATUS_DEPENDENCY"));
            }

            // 5. One distinct event per business key.
            String order=normalize(e.orderId());
            if(order==null) {
                checks.add(result(ctx,e,Rule.BUSINESS_UNIQUE,
                    Outcome.FAIL,"MISSING_BUSINESS_KEY"));
            } else {
                BusinessKey key=new BusinessKey(
                    e.tenant(),e.source(),order,e.kind()
                );
                boolean unique=groupSizes.getOrDefault(
                    key,0L)==1L;
                checks.add(result(ctx,e,Rule.BUSINESS_UNIQUE,
                    unique?Outcome.PASS:Outcome.FAIL,
                    unique?null:"DUPLICATE_BUSINESS_KEY"));
            }

            // 6. Received by inclusive cutoff.
            Outcome cutoff=cutoffOutcome(
                e.receivedAt(),ctx.cutoff());
            checks.add(result(ctx,e,Rule.RECEIVED_BY_CUTOFF,
                cutoff,cutoff==Outcome.FAIL
                    ?"LATE_RECEIPT":null));

            // 7. Event in half-open source window.
            boolean inside=inWindow(e.eventAt(),ctx);
            checks.add(result(ctx,e,Rule.EVENT_IN_WINDOW,
                inside?Outcome.PASS:Outcome.FAIL,
                inside?null:e.eventAt()==null
                    ?"MISSING_EVENT_TIME":"EVENT_OUTSIDE_WINDOW"));

            // 8. Future-time sanity.
            Outcome future=futureOutcome(
                e.eventAt(),ctx.asOf(),
                ctx.futureAllowance());
            checks.add(result(ctx,e,Rule.EVENT_NOT_FUTURE,
                future,future==Outcome.FAIL
                    ?"FUTURE_EVENT_TIME":null));
        }
        return List.copyOf(checks);
    }

    public static Map<Rule,RuleCounts> rollup(
        List<Check> checks
    ) {
        Map<Rule,RuleCounts> counts=
            new EnumMap<>(Rule.class);
        for(Rule rule:Rule.values()) {
            long p=0,f=0,u=0,na=0,err=0;
            for(Check check:checks) {
                if(check.rule()!=rule)continue;
                switch(check.outcome()) {
                    case PASS -> p++;
                    case FAIL -> f++;
                    case UNKNOWN -> u++;
                    case NOT_APPLICABLE -> na++;
                    case ERROR -> err++;
                }
            }
            counts.put(rule,new RuleCounts(p,f,u,na,err));
        }
        return Map.copyOf(counts);
    }

    public static SourceMetric sourceMetric(
        Context ctx,List<Event> events
    ) {
        validateInput(ctx,events);
        Map<String,Long> seen=new HashMap<>();
        Map<String,Long> onTime=new HashMap<>();
        for(Event e:events) {
            seen.merge(e.partition(),1L,Long::sum);
            if(cutoffOutcome(e.receivedAt(),ctx.cutoff())
                ==Outcome.PASS) {
                onTime.merge(e.partition(),1L,Long::sum);
            }
        }
        long expected=ctx.manifest().totalExpected();
        long cutoffCount=onTime.values().stream()
            .mapToLong(Long::longValue).sum();

        if(!ctx.manifest().closed()
            ||!ctx.manifest().verified()) {
            return new SourceMetric(
                expected,events.size(),cutoffCount,
                seen,onTime,Measurement.UNTRUSTED_EVIDENCE,
                Outcome.UNKNOWN,"UNVERIFIED_MANIFEST");
        }
        if(expected==0) {
            return new SourceMetric(
                0,events.size(),cutoffCount,seen,onTime,
                Measurement.FINAL,
                events.isEmpty()?Outcome.UNKNOWN:Outcome.FAIL,
                "ZERO_EXPECTED_REQUIRES_POLICY");
        }
        boolean extraPartition=seen.keySet().stream()
            .anyMatch(p->!ctx.manifest()
                .expected().containsKey(p));
        boolean asOfMatch=ctx.manifest().expected()
            .entrySet().stream()
            .allMatch(k->seen.getOrDefault(
                k.getKey(),0L)==k.getValue());
        boolean onTimeMatch=ctx.manifest().expected()
            .entrySet().stream()
            .allMatch(k->onTime.getOrDefault(
                k.getKey(),0L)==k.getValue());
        boolean ready=!extraPartition&&asOfMatch
            &&onTimeMatch&&events.size()==expected
            &&cutoffCount==expected;
        return new SourceMetric(
            expected,events.size(),cutoffCount,
            seen,onTime,Measurement.FINAL,
            ready?Outcome.PASS:Outcome.FAIL,
            ready?null:"SOURCE_COVERAGE_GAP");
    }

    public static List<Decision> decide(
        Context ctx,List<Event> events,List<Check> checks
    ) {
        Map<String,List<Check>> byEvent=
            checks.stream().collect(
                Collectors.groupingBy(Check::eventId));
        List<Decision> out=new ArrayList<>();

        for(Event e:events) {
            List<Check> group=byEvent.getOrDefault(
                e.id(),List.of());
            long distinctRules=group.stream()
                .map(Check::rule).distinct().count();
            if(group.size()!=Rule.values().length
                ||distinctRules!=Rule.values().length) {
                out.add(new Decision(e.id(),
                    Disposition.PENDING,
                    List.of("MISSING_OR_DUPLICATE_RULE_RESULT")));
                continue;
            }
            boolean fail=false;
            boolean unknown=false;
            List<String> reasons=new ArrayList<>();

            for(Check c:group) {
                if(!ctx.runId().equals(c.runId())
                    ||!ctx.snapshot().equals(c.snapshot())
                    ||!ctx.asOf().equals(c.asOf())
                    ||c.measurement()!=Measurement.FINAL) {
                    unknown=true;
                    reasons.add("UNTRUSTED_RESULT_CONTEXT");
                }
                if(c.outcome()==Outcome.FAIL) {
                    fail=true;
                    reasons.add(c.reason());
                } else if(c.outcome()==Outcome.UNKNOWN
                    ||c.outcome()==Outcome.ERROR) {
                    unknown=true;
                    reasons.add(c.reason());
                }
            }
            out.add(new Decision(e.id(),
                fail?Disposition.QUARANTINED
                    :unknown?Disposition.PENDING
                        :Disposition.ACCEPTED,
                reasons));
        }
        return List.copyOf(out);
    }

    public static List<Fact> acceptedFacts(
        Context ctx,List<Event> events,
        List<Decision> decisions
    ) {
        Map<String,Event> raw=events.stream()
            .collect(Collectors.toMap(
                Event::id,e->e));
        Set<String> accepted=new HashSet<>();
        Set<BusinessKey> business=new HashSet<>();
        List<Fact> facts=new ArrayList<>();

        for(Decision d:decisions) {
            if(d.disposition()!=Disposition.ACCEPTED)
                continue;
            if(!accepted.add(d.eventId()))
                throw new IllegalStateException(
                    "DUPLICATE_ACCEPTED_DECISION");
            Event e=raw.get(d.eventId());
            if(e==null||e.amountMinor()==null
                ||e.amountMinor()<=0||e.eventAt()==null
                ||!inWindow(e.eventAt(),ctx)
                ||normalize(e.orderId())==null) {
                throw new IllegalStateException(
                    "INVALID_ACCEPTED_FACT");
            }
            BusinessKey key=new BusinessKey(
                e.tenant(),e.source(),
                normalize(e.orderId()),e.kind());
            if(!business.add(key))
                throw new IllegalStateException(
                    "DUPLICATE_ACCEPTED_BUSINESS_KEY");

            facts.add(new Fact(
                ctx.snapshot(),e.tenant(),e.source(),
                e.id(),normalize(e.orderId()),e.eventAt(),
                e.amountMinor(),e.currency()));
        }
        return List.copyOf(facts);
    }

    public static Parity parity(
        Context ctx,List<Event> events,
        List<Decision> decisions,List<Fact> facts
    ) {
        Map<String,Event> raw=events.stream()
            .collect(Collectors.toMap(
                Event::id,e->e));
        Set<String> accepted=decisions.stream()
            .filter(d->d.disposition()==Disposition.ACCEPTED)
            .map(Decision::eventId).collect(Collectors.toSet());
        Map<String,Fact> materialized=new HashMap<>();
        List<String> differences=new ArrayList<>();

        for(Fact f:facts) {
            if(materialized.putIfAbsent(f.eventId(),f)!=null)
                differences.add("DUPLICATE_FACT:"+f.eventId());
        }
        for(String id:accepted) {
            Event e=raw.get(id);
            Fact f=materialized.get(id);
            if(e==null||f==null) {
                differences.add("MISSING_FACT:"+id);
            } else if(!ctx.snapshot().equals(f.snapshot())
                ||!e.tenant().equals(f.tenant())
                ||!e.source().equals(f.source())
                ||!Objects.equals(
                    normalize(e.orderId()),f.orderId())
                ||!Objects.equals(e.eventAt(),f.eventAt())
                ||!Objects.equals(
                    e.amountMinor(),f.amountMinor())
                ||!e.currency().equals(f.currency())) {
                differences.add("VALUE_MISMATCH:"+id);
            }
        }
        for(Fact f:facts) {
            if(!accepted.contains(f.eventId()))
                differences.add("EXTRA_FACT:"+f.eventId());
        }
        long total=0;
        for(Fact f:facts) {
            total=Math.addExact(total,f.amountMinor());
        }
        return new Parity(
            differences.isEmpty(),differences,total);
    }

    public static Gate financeGate(
        SourceMetric source,List<Decision> decisions,
        Parity parity
    ) {
        List<String> reasons=new ArrayList<>();
        boolean unknown=false;
        if(source.measurement()!=Measurement.FINAL
            ||source.outcome()==Outcome.UNKNOWN) {
            unknown=true;
        } else if(source.outcome()!=Outcome.PASS) {
            reasons.add("SOURCE_NOT_COMPLETE_ON_TIME");
        }
        if(decisions.stream().anyMatch(
            d->d.disposition()==Disposition.QUARANTINED))
            reasons.add("CRITICAL_ROW_FAILURE");
        if(decisions.stream().anyMatch(
            d->d.disposition()==Disposition.PENDING))
            unknown=true;
        if(!parity.exact())
            reasons.add("ACCEPTED_FACT_PARITY_FAILED");
        if(unknown)reasons.add("UNKNOWN_OR_PENDING_EVIDENCE");

        boolean hasHard=reasons.stream().anyMatch(
            s->!s.equals("UNKNOWN_OR_PENDING_EVIDENCE"));
        return new Gate(
            hasHard?Readiness.BLOCK
                :unknown?Readiness.UNKNOWN:Readiness.READY,
            reasons);
    }
}
```

### 8.1. Những giả định của code

- Input là **canonical source events**, không phải raw delivery attempts. Same-ID retry/conflict phải được xử lý trước; `validateInput` reject ID trùng thay vì xóa evidence.
- Các field raw như `customerId`, `status`, `email` và `amountMinor` được phép NULL để rule đánh giá.
- `String.strip()` là quy tắc normalization fixture; Java và PostgreSQL `BTRIM()` có thể khác với Unicode. Production phải pin normalization policy/version.
- `Map.copyOf` giúp manifest chống mutation từ Map nguồn, với keys `String`/values `Integer` bất biến.
- Mọi Check có `Measurement.FINAL` trong nominal fixture; production còn cần PROVISIONAL/MISSING/UNTRUSTED từ orchestration.
- `acceptedFacts` là **projection ứng viên**, không viết database/outbox thật.
- `financeGate` là policy full-source giả định; không tự cấp limited-use waiver.
- Không mô phỏng reference accuracy, CDC corrections, distributed concurrency, ACL/PII retention hay source manifest signatures; các phần này cần integration tests riêng.

## 9. Java JUnit 5: test class dùng trực tiếp engine

Đặt ví dụ sau vào `QualityRuleEngineTest.java`. JUnit test instance mặc định per method; `@BeforeEach` tạo một context từ `Clock.fixed`. Mỗi test dùng đúng source snapshot; không cần fake network hay mock clock.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.*;
import java.util.*;
import java.util.stream.*;

import org.junit.jupiter.api.*;
import org.junit.jupiter.params.*;
import org.junit.jupiter.params.provider.*;

public class QualityRuleEngineTest {
    QualityRuleEngine.Context ctx;
    List<QualityRuleEngine.Event> events;

    @BeforeEach
    void init() {
        Clock fixed=Clock.fixed(
            Instant.parse("2026-12-10T10:20:00Z"),
            ZoneOffset.UTC);
        ctx=QualityRuleEngine.fixtureContext(fixed);
        events=QualityRuleEngine.fixture();
    }

    List<QualityRuleEngine.Check> checks() {
        return QualityRuleEngine.evaluate(ctx,events);
    }

    QualityRuleEngine.Check checkFor(
        String eventId,QualityRuleEngine.Rule rule
    ) {
        return checks().stream().filter(
            c->c.eventId().equals(eventId)
                &&c.rule()==rule)
            .findFirst().orElseThrow();
    }

    @Test
    void allEightRulesRunOnceForEachOfTenEvents() {
        var actual=checks();
        assertEquals(80,actual.size());
        assertEquals(80,actual.stream()
            .map(c->c.eventId()+":"+c.rule())
            .distinct().count());
        assertTrue(actual.stream().allMatch(c->
            c.runId().equals(ctx.runId())
            &&c.snapshot().equals(ctx.snapshot())
            &&c.asOf().equals(ctx.asOf())
            &&c.measurement()
                ==QualityRuleEngine.Measurement.FINAL));
    }

    @Test
    void exactGoldenOutcomeCounts() {
        var actual=checks();
        assertAll(
            ()->assertEquals(66,actual.stream().filter(
                c->c.outcome()==QualityRuleEngine.Outcome.PASS
            ).count()),
            ()->assertEquals(7,actual.stream().filter(
                c->c.outcome()==QualityRuleEngine.Outcome.FAIL
            ).count()),
            ()->assertEquals(1,actual.stream().filter(
                c->c.outcome()==QualityRuleEngine.Outcome.UNKNOWN
            ).count()),
            ()->assertEquals(6,actual.stream().filter(
                c->c.outcome()
                    ==QualityRuleEngine.Outcome.NOT_APPLICABLE
            ).count())
        );
    }

    @Test
    void exactReasonsMatterMoreThanJustFailureCount() {
        assertAll(
            ()->assertEquals("MISSING_CUSTOMER",
                checkFor("E003",
                    QualityRuleEngine.Rule.CUSTOMER_REQUIRED)
                    .reason()),
            ()->assertEquals("NON_POSITIVE_AMOUNT",
                checkFor("E004",
                    QualityRuleEngine.Rule.AMOUNT_POSITIVE)
                    .reason()),
            ()->assertEquals("MISSING_FULFILLED_EMAIL",
                checkFor("E005",
                    QualityRuleEngine.Rule.EMAIL_IF_FULFILLED)
                    .reason()),
            ()->assertEquals("INVALID_STATUS",
                checkFor("E006",
                    QualityRuleEngine.Rule.STATUS_VALID)
                    .reason()),
            ()->assertEquals("LATE_RECEIPT",
                checkFor("E009",
                    QualityRuleEngine.Rule.RECEIVED_BY_CUTOFF)
                    .reason())
        );
    }

    @Test
    void unknownStatusIsNotEmailNotApplicable() {
        var unknown=checkFor("E006",
            QualityRuleEngine.Rule.EMAIL_IF_FULFILLED);
        var na=checkFor("E001",
            QualityRuleEngine.Rule.EMAIL_IF_FULFILLED);
        assertAll(
            ()->assertEquals(
                QualityRuleEngine.Outcome.UNKNOWN,
                unknown.outcome()),
            ()->assertEquals(
                "UNRESOLVED_STATUS_DEPENDENCY",
                unknown.reason()),
            ()->assertEquals(
                QualityRuleEngine.Outcome.NOT_APPLICABLE,
                na.outcome())
        );
    }

    @Test
    void bothBusinessDuplicateMembersFail() {
        var ids=checks().stream()
            .filter(c->c.rule()
                    ==QualityRuleEngine.Rule.BUSINESS_UNIQUE
                &&c.outcome()
                    ==QualityRuleEngine.Outcome.FAIL)
            .map(QualityRuleEngine.Check::eventId)
            .collect(Collectors.toSet());
        assertEquals(Set.of("E007","E009"),ids);
    }

    @Test
    void oneEventMayHaveTwoBlockingFailures() {
        var reasons=checks().stream()
            .filter(c->c.eventId().equals("E009")
                &&c.outcome()
                    ==QualityRuleEngine.Outcome.FAIL)
            .map(QualityRuleEngine.Check::reason)
            .collect(Collectors.toSet());
        assertEquals(Set.of(
            "DUPLICATE_BUSINESS_KEY","LATE_RECEIPT"
        ),reasons);
    }

    @Test
    void manifestAndCutoffAreIndependentOfRulePasses() {
        var source=QualityRuleEngine.sourceMetric(
            ctx,events);
        assertAll(
            ()->assertEquals(12,source.expected()),
            ()->assertEquals(10,source.asOfUnique()),
            ()->assertEquals(9,source.onTimeUnique()),
            ()->assertEquals(6L,
                source.seenByPart().get("P0")),
            ()->assertEquals(4L,
                source.seenByPart().get("P1")),
            ()->assertEquals(3L,
                source.onTimeByPart().get("P1")),
            ()->assertEquals(
                QualityRuleEngine.Outcome.FAIL,
                source.outcome()),
            ()->assertEquals(
                QualityRuleEngine.Measurement.FINAL,
                source.measurement())
        );
    }

    @Test
    void exactAcceptedAndQuarantinedKeys() {
        var decisions=QualityRuleEngine.decide(
            ctx,events,checks());
        var accepted=decisions.stream()
            .filter(d->d.disposition()
                ==QualityRuleEngine.Disposition.ACCEPTED)
            .map(QualityRuleEngine.Decision::eventId)
            .collect(Collectors.toSet());
        var quarantined=decisions.stream()
            .filter(d->d.disposition()
                ==QualityRuleEngine.Disposition.QUARANTINED)
            .map(QualityRuleEngine.Decision::eventId)
            .collect(Collectors.toSet());
        assertAll(
            ()->assertEquals(
                Set.of("E001","E002","E008","E010"),
                accepted),
            ()->assertEquals(
                Set.of("E003","E004","E005",
                       "E006","E007","E009"),
                quarantined)
        );
    }

    @Test
    void exactAcceptedFactKeysAndMoney() {
        var decisions=QualityRuleEngine.decide(
            ctx,events,checks());
        var facts=QualityRuleEngine.acceptedFacts(
            ctx,events,decisions);
        var parity=QualityRuleEngine.parity(
            ctx,events,decisions,facts);
        assertAll(
            ()->assertEquals(4,facts.size()),
            ()->assertEquals(21000,parity.total()),
            ()->assertTrue(parity.exact(),
                ()->parity.differences().toString())
        );
    }

    @Test
    void financeMustBlockEvenIfSubsetParityIsPass() {
        var decisions=QualityRuleEngine.decide(
            ctx,events,checks());
        var facts=QualityRuleEngine.acceptedFacts(
            ctx,events,decisions);
        var parity=QualityRuleEngine.parity(
            ctx,events,decisions,facts);
        var source=QualityRuleEngine.sourceMetric(
            ctx,events);
        var gate=QualityRuleEngine.financeGate(
            source,decisions,parity);
        assertTrue(parity.exact());
        assertEquals(QualityRuleEngine.Readiness.BLOCK,
            gate.readiness());
        assertTrue(gate.reasons().contains(
            "SOURCE_NOT_COMPLETE_ON_TIME"));
    }

    @ParameterizedTest
    @ValueSource(strings={""," ","  ","\t"})
    void blankCustomersFail(String value) {
        assertEquals(QualityRuleEngine.Outcome.FAIL,
            QualityRuleEngine.customerOutcome(value));
    }

    @ParameterizedTest
    @NullAndEmptySource
    void missingCustomerVariantsFail(String value) {
        assertEquals(QualityRuleEngine.Outcome.FAIL,
            QualityRuleEngine.customerOutcome(value));
    }

    static Stream<Arguments> cutoffBoundaries() {
        Instant cutoff=Instant.parse(
            "2026-12-10T10:15:00Z");
        return Stream.of(
            Arguments.of(cutoff.minusNanos(1),
                QualityRuleEngine.Outcome.PASS),
            Arguments.of(cutoff,
                QualityRuleEngine.Outcome.PASS),
            Arguments.of(cutoff.plusNanos(1),
                QualityRuleEngine.Outcome.FAIL));
    }

    @ParameterizedTest
    @MethodSource("cutoffBoundaries")
    void inclusiveCutoffBoundary(
        Instant received,QualityRuleEngine.Outcome expected
    ) {
        assertEquals(expected,
            QualityRuleEngine.cutoffOutcome(
                received,ctx.cutoff()));
    }

    static Stream<Arguments> futureBoundaries() {
        Instant asOf=Instant.parse(
            "2026-12-10T10:20:00Z");
        return Stream.of(
            Arguments.of(asOf.plusSeconds(60),
                QualityRuleEngine.Outcome.PASS),
            Arguments.of(asOf.plusSeconds(60).plusNanos(1),
                QualityRuleEngine.Outcome.FAIL));
    }

    @ParameterizedTest
    @MethodSource("futureBoundaries")
    void futureAllowanceBoundary(
        Instant eventAt,QualityRuleEngine.Outcome expected
    ) {
        assertEquals(expected,
            QualityRuleEngine.futureOutcome(
                eventAt,ctx.asOf(),ctx.futureAllowance()));
    }

    @Test
    void finalPassCannotHaveMissingMeasurement() {
        assertThrows(IllegalArgumentException.class,
            ()->new QualityRuleEngine.Check(
                ctx.runId(),ctx.snapshot(),"E001",
                QualityRuleEngine.Rule.CUSTOMER_REQUIRED,
                QualityRuleEngine.Outcome.PASS,
                QualityRuleEngine.Measurement.MISSING_MEASUREMENT,
                null,"restricted://demo/E001",ctx.asOf()));
    }

    @Test
    void missingMandatoryRuleMakesEventPending() {
        var one=List.of(events.get(0));
        var results=QualityRuleEngine.evaluate(ctx,one);
        var partial=results.stream()
            .filter(c->c.rule()
                !=QualityRuleEngine.Rule.CUSTOMER_REQUIRED)
            .toList();
        var decisions=QualityRuleEngine.decide(
            ctx,one,partial);
        assertEquals(QualityRuleEngine.Disposition.PENDING,
            decisions.get(0).disposition());
    }

    @Test
    void duplicateCanonicalEventIdIsRejected() {
        var repeated=List.of(events.get(0),events.get(0));
        assertThrows(IllegalArgumentException.class,
            ()->QualityRuleEngine.evaluate(ctx,repeated));
    }

    @Test
    void manifestMustBeVerified() {
        var unverified=new QualityRuleEngine.Manifest(
            "manifest-W0-v2",Map.of("P0",6,"P1",6),
            true,false);
        var altered=new QualityRuleEngine.Context(
            ctx.runId(),ctx.snapshot(),ctx.tenant(),
            ctx.source(),ctx.ruleVersion(),ctx.windowStart(),
            ctx.windowEnd(),ctx.cutoff(),ctx.asOf(),
            ctx.futureAllowance(),unverified);
        var source=QualityRuleEngine.sourceMetric(
            altered,events);
        assertEquals(QualityRuleEngine.Outcome.UNKNOWN,
            source.outcome());
        assertEquals(
            QualityRuleEngine.Measurement.UNTRUSTED_EVIDENCE,
            source.measurement());
    }

    @Test
    void exactParityDetectsMutatedAmount() {
        var decisions=QualityRuleEngine.decide(
            ctx,events,checks());
        var facts=new ArrayList<>(
            QualityRuleEngine.acceptedFacts(
                ctx,events,decisions));
        var old=facts.get(0);
        facts.set(0,new QualityRuleEngine.Fact(
            old.snapshot(),old.tenant(),old.source(),
            old.eventId(),old.orderId(),old.eventAt(),
            old.amountMinor()+1,old.currency()));
        var result=QualityRuleEngine.parity(
            ctx,events,decisions,facts);
        assertFalse(result.exact());
        assertTrue(result.differences().stream()
            .anyMatch(x->x.startsWith("VALUE_MISMATCH:")));
    }

    @Test
    void permutationsPreserveOutcomesPerEventRule() {
        var golden=checks().stream()
            .collect(Collectors.toMap(
                c->c.eventId()+":"+c.rule(),
                QualityRuleEngine.Check::outcome));
        var shuffled=new ArrayList<>(events);
        Collections.shuffle(shuffled,new Random(424242L));
        var changed=QualityRuleEngine.evaluate(
            ctx,shuffled).stream().collect(Collectors.toMap(
                c->c.eventId()+":"+c.rule(),
                QualityRuleEngine.Check::outcome));
        assertEquals(golden,changed);
    }

    @Test
    void laterFixedClockIsSeparateAsOf() {
        var shifted=Clock.offset(
            Clock.fixed(Instant.parse(
                "2026-12-10T10:20:00Z"),ZoneOffset.UTC),
            Duration.ofMinutes(5));
        var later=QualityRuleEngine.fixtureContext(shifted);
        assertEquals(Instant.parse(
            "2026-12-10T10:25:00Z"),later.asOf());
        assertNotEquals(ctx.asOf(),later.asOf());
    }

    @TestFactory
    Stream<DynamicTest> goldenAcceptedIdChecks() {
        var decisions=QualityRuleEngine.decide(
            ctx,events,checks());
        var byId=decisions.stream()
            .collect(Collectors.toMap(
                QualityRuleEngine.Decision::eventId,
                QualityRuleEngine.Decision::disposition));
        return Stream.of("E001","E002","E008","E010")
            .map(id->DynamicTest.dynamicTest(
                "accepted "+id,()->assertEquals(
                    QualityRuleEngine.Disposition.ACCEPTED,
                    byId.get(id))));
    }
}
```

### 9.1. Đọc test class đúng cách

- `@BeforeEach` tạo fixture mới theo context cố định cho mỗi test method.
- `allEightRulesRunOnceForEachOfTenEvents` kiểm **80 results và 80 distinct pairs**, không chỉ một số count.
- `exactGoldenOutcomeCounts` lấy **expected literal 66/7/1/6**, không gọi lại production để xây expected.
- `unknownStatusIsNotEmailNotApplicable` (ý tưởng ở phần 10) bảo vệ nhánh status không xác định: **UNKNOWN khác NOT_APPLICABLE**.
- `@MethodSource` dùng `Instant` thực, không so chuỗi/tùy locale.
- Test `financeMustBlock...` chứng minh data-gate BLOCK ngay cả khi accepted fact parity PASS.
- `@TestFactory` tạo dynamic tests từ **danh sách expected accepted IDs do oracle xác định**.
- Không claim đã chạy các test ở đây; mã là bài tập và sẽ cần kiểm biên dịch/integration trong môi trường của người học.

## 10. Kiểm UNKNOWN, N/A, ERROR và trạng thái đo

Một rule ứng dụng có ít nhất các trạng thái:

| Outcome | Ý nghĩa | Có thể ACCEPT hard rule? |
|---|---|---|
| PASS | Bằng chứng đủ, rule đạt | Có, nếu các gates khác đạt |
| FAIL | Bằng chứng đủ, rule bị vi phạm | Không; quarantine |
| UNKNOWN | Dependency/semantics chưa xác định | Không; pending/block |
| NOT_APPLICABLE | Có bằng chứng rule không áp dụng | Không phải PASS, nhưng không chặn nếu các hard rules khác đạt |
| ERROR | Evaluator/connector không hoàn tất | Không; pending/incident |

`Measurement.FINAL` khác `Outcome.PASS`. Một **FINAL+FAIL** là kết quả có giá trị: đã chứng minh lỗi. Một **MISSING_MEASUREMENT+PASS** phải bị reject. Nếu collector không chạy, **không** ghi `failedCount=0` rồi báo PASS.

### 10.1. Email conditional — bẫy quan trọng

```text
E001: status SUBMITTED, email NULL
      → email NOT_APPLICABLE

E005: status FULFILLED, email NULL
      → email FAIL / MISSING_FULFILLED_EMAIL

E006: status NULL, email NULL
      → STATUS_VALID FAIL
      → EMAIL_IF_FULFILLED UNKNOWN
```

Nếu Java viết `if (!"FULFILLED".equals(status)) return N/A`, E006 bị gán sai N/A. Test nên assert cả outcome và reason:

```java
var emailOfE006=checks().stream()
    .filter(c->c.eventId().equals("E006")
        &&c.rule()==QualityRuleEngine.Rule.EMAIL_IF_FULFILLED)
    .findFirst().orElseThrow();

assertAll(
    ()->assertEquals(
        QualityRuleEngine.Outcome.UNKNOWN,
        emailOfE006.outcome()),
    ()->assertEquals(
        "UNRESOLVED_STATUS_DEPENDENCY",
        emailOfE006.reason())
);
```

E006 vẫn QUARANTINED vì STATUS_VALID đã blocking FAIL, nhưng phải giữ UNKNOWN evidence. Nếu một event chỉ có hard UNKNOWN mà không FAIL, disposition nên PENDING/BLOCK, không ACCEPTED.

## 11. @ParameterizedTest và kiểm ranh giới

Một parameterized test thay nhiều input values với cùng **business expectation**. Dùng `@NullAndEmptySource` cho null/empty, `@ValueSource` cho blanks hoặc values đơn giản. Với `Instant`/`Duration` dùng `@MethodSource`.

### 11.1. Ranh giới amount

| Input | Expected |
|---|---|
| NULL | FAIL/MISSING_AMOUNT |
| -1 | FAIL/NON_POSITIVE_AMOUNT |
| 0 | FAIL/NON_POSITIVE_AMOUNT |
| 1 | PASS |
| 1.000 | PASS |
| Long.MAX_VALUE | PASS tại field validity, nhưng sum có thể overflow |

Các giá trị -1,0,1 bắt các mutant `>0` đổi thành `>=0` hoặc `<0`. Nếu dữ liệu tiền có decimal scale, dùng `BigDecimal`/currency policy, không dùng floating-point cho authoritative parity.

### 11.2. Ranh giới cutoff

```text
cutoff=10:15:00Z, inclusive

10:14:59.999999999Z  → PASS
10:15:00Z            → PASS
10:15:00.000000001Z  → FAIL
```

`@MethodSource` nên trả `Stream<Arguments>` chứa typed Instants. Không dùng `Thread.sleep`: độ trễ scheduler/CI làm test flaky.

### 11.3. Ranh giới window và future

```text
source window [10:00Z,10:10Z)

10:00:00Z              → in-window PASS
10:09:59.999999999Z    → PASS
10:10:00Z              → FAIL

asOf10:20Z + future allowance60s
10:21:00Z              → future rule PASS
10:21:00.000000001Z    → future rule FAIL
```

Một eventAt10:21 nằm ngoài business window nên **có thể PASS predicate future nhưng vẫn FAIL window rule**. Test pure predicate riêng không đồng nghĩa event được ACCEPT.

## 12. Clock.fixed và Clock.offset cho test không flaky

Phản ví dụ:

```java
boolean isFuture = eventAt.isAfter(
    Instant.now().plusSeconds(60));
```

Kết quả có thể đổi trong lúc test chạy. Thay bằng:

```java
Clock fixed=Clock.fixed(
    Instant.parse("2026-12-10T10:20:00Z"),
    ZoneOffset.UTC);
Instant asOf=fixed.instant();

boolean future=eventAt.isAfter(
    asOf.plusSeconds(60));
```

Nếu muốn test as-of mới:

```java
Clock shifted=Clock.offset(
    fixed,Duration.ofMinutes(5));
Instant nextAsOf=shifted.instant();
// 2026-12-10T10:25:00Z
```

**Capture once**: truyền `Context.asOf` cho tất cả rules. Đừng mỗi rule gọi clock một lần rồi gộp observations từ những thời điểm khác nhau vào một FINAL snapshot. Một as-of mới cần run/revision identity và preservation historical cutoff metrics.

## 13. Executor completeness test cần exact key set

Có **10 events × 8 required rules = 80**. Hai điều kiện độc lập:

1. `checks.size()==80`.
2. Số **distinct `(eventId,ruleId)`** cũng bằng 80.

Nếu một event thiếu rule CUSTOMER mà STATUS chạy hai lần, điều kiện 1 đúng nhưng điều kiện 2 sai. Khi lưu kết quả nhiều tenants/snapshots, key phải bao gồm source namespace, snapshot, run, rule version và measurement revision.

### 13.1. Missing rule result

```java
var one=List.of(events.get(0));
var all=QualityRuleEngine.evaluate(ctx,one);
var partial=all.stream()
    .filter(c->c.rule()
        !=QualityRuleEngine.Rule.CUSTOMER_REQUIRED)
    .toList();
var decision=QualityRuleEngine.decide(
    ctx,one,partial).get(0);

assertEquals(
    QualityRuleEngine.Disposition.PENDING,
    decision.disposition());
```

**Không thấy FAIL** không đồng nghĩa **các kiểm tra đã chạy và PASS**. Missing rule result là lỗi thực thi/đo lường và cần fail-closed.

### 13.2. Duplicate rule result

Một event có chín results do một rule được ghi hai lần: phải PENDING/CONFLICT. Không tự `DISTINCT` results khi có thể xảy ra same-result-ID/different-payload; so digest, rule version và tạo incident nếu cần.

## 14. Kiểm trùng khóa: same event retry khác business duplicate

Nếu E007 và E009 có hai source event IDs khác nhau nhưng cùng business key O007, rule uniqueness fail cho **cả hai**. Nếu E007 được giao hai lần với cùng event ID/payload, đó là retry của delivery, không tạo hai business events.

```text
delivery_id D7, event_id E007, payload hash H7
delivery_id R7, event_id E007, payload hash H7
    → benign retry / one canonical event effect

delivery_id R7, event_id E007, payload hash H8
    → same-ID payload conflict; quarantine

event_id E007, business key O007
event_id E009, business key O007
    → business duplicate group, 2 affected IDs
```

Demo engine **nhận canonical events** và reject ID trùng. Trong integration test của ingestion layer, phải kiểm all delivery attempts, payload conflicts và idempotency **trước** khi chạy business rule. Không dùng `SELECT DISTINCT` hoặc chọn receivedAt mới nhất để làm test xanh.

## 15. Source manifest test: đủ nguồn chưa?

Source quality không thể đo chỉ từ rows đã nhận. Fixture manifest verified:

| Partition | Expected unique | Observed as-of | On-time | Missing as-of | Missed cutoff |
|---|---:|---:|---:|---:|---:|
| P0 | 6 | 6 | 6 | 0 | 0 |
| P1 | 6 | 4 | 3 | **2** | **3** |
| Tổng | **12** | **10** | **9** | **2** | **3** |

Source as-of coverage:

\[
10/12 \approx 83.3333\%.
\]

On-time coverage:

\[
9/12 = 75\%.
\]

E009 đã tới ở as-of nhưng muộn hơn cutoff. Không rewrite historical cutoff result thành PASS chỉ vì sau đó nhận được event. **Không tạo fake events E011/E012** khi manifest chỉ có expected counts, không có key inventory.

### 15.1. Unverified manifest

Đổi `verified=false`: metric nên `Measurement.UNTRUSTED_EVIDENCE` và `Outcome.UNKNOWN`, không phải PASS. Dù observed=expected, không có chứng cứ authoritative rằng source population đã đủ.

### 15.2. ZERO expected không mặc định 100%

Nếu expected0, observed0, tỷ lệ `0/0` không xác định; cần source contract về valid-empty. Trong demo trả UNKNOWN/EMPTY_POLICY_REQUIRED, không auto green. Nếu expected0 nhưng observed>0, có unexpected source issue.

## 16. Quyết định bản ghi và tập lỗi

Fixture có **7 FAIL occurrences**:

```text
E003 MISSING_CUSTOMER
E004 NON_POSITIVE_AMOUNT
E005 MISSING_FULFILLED_EMAIL
E006 INVALID_STATUS
E007 DUPLICATE_BUSINESS_KEY
E009 DUPLICATE_BUSINESS_KEY
E009 LATE_RECEIPT
```

Thêm `EMAIL_IF_FULFILLED=UNKNOWN` ở E006, nhưng không gọi đây là một FAIL occurrence. **Six unique failed IDs**: E003,E004,E005,E006,E007,E009.

Policy:

```text
blocking FAIL → QUARANTINED
else missing/duplicate rule result,
     UNKNOWN/ERROR/nonfinal hard evidence → PENDING
else → ACCEPTED
```

Expected accepted **E001,E002,E008,E010**. N/A của email trên SUBMITTED không chặn nếu mọi required rules khác đạt.

## 17. Accepted fact parity phải kiểm key và value

Accepted facts:

| Event | Order | Event time UTC | Amount VND |
|---|---|---|---:|
| E001 | O001 | 10:00 | 1.000 |
| E002 | O002 | 10:01 | 2.000 |
| E008 | O008 | 10:07 | 8.000 |
| E010 | O010 | 10:09 | 10.000 |

Tổng đúng: **21.000 VND**. Nhưng count4 và sum21000 **không đủ**:

- Thiếu E001, thêm E009 và điều chỉnh amount bù trừ có thể vẫn count4/sum21000.
- Hai amounts khác nhau bù trừ có thể giữ tổng.
- Event time hoặc currency thay nhưng amount không đổi.
- Fact có đúng event IDs nhưng khác snapshot/tenant/source.

Test phải so **exact event ID, order ID, timestamp, amount và currency**; trong production phải pin publication revision. Bài test mutation +1 ở fact amount cần làm `parity.exact()` thành false. Nếu vẫn true, detector đang yếu.

## 18. Finance readiness không phải JUnit success

Các kết luận có thể đồng thời đúng:

```text
JUnit suite:
  PASS — engine trả đúng 7 rule failures

Rule executor:
  measured all 80 event-rule pairs

Decisions:
  4 ACCEPTED, 6 QUARANTINED

Fact projection:
  exact parity PASS on 4 accepted events

Source:
  received by cutoff only 9 of 12

Finance:
  full-source readiness BLOCK
```

Không xây `if(testGreen && factCount==acceptedCount) READY`. Software release gate và data product publication gate là **hai phép quyết định khác nhau**.

## 19. Test doubles: stub, fake, mock và Clock

| Loại | Dùng khi | Cảnh báo |
|---|---|---|
| Pure function inputs | Requiredness/validity | Không cần mock framework |
| `Clock.fixed` | Test now/as-of/cutoff | Không chứng minh source clock thật chính xác |
| Stub | Reference snapshot trả record xác định | Không chỉ stub mọi lookup = found |
| Fake | In-memory result store/idempotency | Không thay database isolation |
| Mock | Verify retry/calls đến dependency | Không oververify internal call order |
| Integration database | Unique constraints, SQL null, transaction | Test namespace/schema riêng |

Ví dụ fake idempotency store:

```java
final class FakeResultStore {
    private final Map<String,String> digests=
        new HashMap<>();

    void save(String key,String digest) {
        String previous=digests.putIfAbsent(
            key,digest);
        if(previous!=null
            &&!previous.equals(digest)) {
            throw new IllegalStateException(
                "RESULT_ID_CONFLICT");
        }
    }
    int size() { return digests.size(); }
}
```

Test same-key+same-digest lần hai phải là no-op; same-key+different-digest phải conflict, **không silent overwrite hoặc DO NOTHING**. Đây vẫn chỉ là fake, không mô phỏng đủ PostgreSQL transaction/concurrency.

## 20. Kiểm dependency timeout và reference accuracy

Một rule accuracy dùng reference lookup có ba outcomes quan trọng:

```text
verified reference found, value matches
    → PASS
verified reference absent
    → FAIL / REFERENCE_NOT_FOUND
reference timed out / version unverifiable
    → UNKNOWN/ERROR + missing measurement
```

Dùng interface có result kiểu:

```java
sealed interface LookupAnswer
    permits Found,NotFound,Unavailable {}

record Found(String canonicalId)
    implements LookupAnswer {}
record NotFound()
    implements LookupAnswer {}
record Unavailable(String causeCode)
    implements LookupAnswer {}
```

JUnit stub từng case và assert owner/reason. Không bắt `Exception` rồi trả `REFERENCE_NOT_FOUND` khi connector timeout; một dữ liệu thật sự không có reference khác với **không tra được reference**.

## 21. Property/metamorphic tests

Unit fixture bảo vệ các trường hợp đã biết; metamorphic tests bảo vệ **bất biến dưới biến đổi hợp lệ**.

### 21.1. Đảo thứ tự events

Shuffling source event list với cùng snapshot/rules không được đổi map `(eventId,ruleId)→(outcome,reason)`. Test `permutationsPreserveOutcomesPerEventRule` dùng fixed seed để tái hiện.

### 21.2. Thêm benign delivery retry

Ở raw attempt layer, thêm retry identical phải tăng attempt count, nhưng không tăng distinct source event count hoặc fact count. Nếu test trực tiếp `evaluate` với duplicate IDs, engine reject vì canonical contract — đó là đúng.

### 21.3. Thêm business duplicate event

Thêm E011 cùng order O001 nhưng **khác event ID** phải khiến cả E001/E011 uniqueness FAIL. Đừng thêm event ID vào business key. Phải quản lý manifest/revision của dữ liệu test khi thêm event, để các lỗi nguồn khác không che nguyên nhân.

### 21.4. Tăng expected manifest

Tăng P1 expected từ6 lên7, observed vẫn10:

- source expected13, missing-asOf3;
- cutoff missing4;
- per-event rule outcomes **không tự đổi**;
- Finance tiếp tục BLOCK.

### 21.5. Thay accepted fact

Đổi order ID, amount, currency hoặc eventAt của một accepted fact; parity phải FAIL. Đổi hai amounts theo hướng bù trừ và giữ tổng vẫn phải FAIL ở **per-key comparison**.

## 22. Mutation testing code rule

Mutation test của **code** khác mutation fixture. Công cụ hoặc reviewer thay logic rồi chạy JUnit:

| Mutant | Test phát hiện |
|---|---|
| `amount>0` → `amount>=0` | E004 amount0 |
| `groupSize>1` → `>2` | O007 đúng hai events |
| `receivedAt>cutoff` → `>=cutoff` | E010 đúng cutoff |
| E006 unknown email → N/A | Status-null branch |
| Bỏ kiểm manifest | Source 10/12 FAIL |
| Bỏ kiểm result count | Missing rule result PENDING |
| Bỏ amount parity | Fact amount mutation |
| `windowEnd` inclusive | Event đúng endExclusive |
| Return PASS on exception | Reference timeout |
| Only first duplicate member FAIL | Exact affected event IDs |

Mutation score có thể tăng confidence assertion, nhưng không thay business review; mutants tương đương hoặc không thuộc risk scope không nhất thiết là lỗi sản phẩm.

## 23. PostgreSQL 15+: đối chiếu fixture với JUnit

Dữ liệu SQL dưới đây dùng `VALUES`, không tạo bảng. Không chạy trên production. Đầu tiên kiểm uniqueness đúng business grain:

```sql
WITH canonical (
  event_id,tenant_id,source_system,
  order_id,event_kind
) AS (
  VALUES
  ('E001','T1','ORDER_API','O001','SALE_CONFIRMED'),
  ('E002','T1','ORDER_API','O002','SALE_CONFIRMED'),
  ('E003','T1','ORDER_API','O003','SALE_CONFIRMED'),
  ('E004','T1','ORDER_API','O004','SALE_CONFIRMED'),
  ('E005','T1','ORDER_API','O005','SALE_CONFIRMED'),
  ('E006','T1','ORDER_API','O006','SALE_CONFIRMED'),
  ('E007','T1','ORDER_API','O007','SALE_CONFIRMED'),
  ('E008','T1','ORDER_API','O008','SALE_CONFIRMED'),
  ('E009','T1','ORDER_API','O007','SALE_CONFIRMED'),
  ('E010','T1','ORDER_API','O010','SALE_CONFIRMED')
)
SELECT
  tenant_id,source_system,
  BTRIM(order_id) AS order_key,
  event_kind,
  COUNT(DISTINCT event_id) AS event_ids,
  ARRAY_AGG(event_id ORDER BY event_id)
    AS affected_events
FROM canonical
GROUP BY tenant_id,source_system,
         BTRIM(order_id),event_kind
HAVING COUNT(DISTINCT event_id)>1;
```

Expected: **một business group O007, two events E007/E009**. SQL và Java phải cùng dùng normalized business key, source namespace và canonical event population. `COUNT(DISTINCT event_id)` không thay same-ID payload-conflict validation upstream.

### 23.1. SQL NULL logic trap

```sql
-- Không đủ: status NULL tạo UNKNOWN trong NOT IN.
WHERE status_code NOT IN ('SUBMITTED','FULFILLED');

-- Đúng hơn cho invalid status:
WHERE status_code IS NULL
   OR status_code NOT IN ('SUBMITTED','FULFILLED');
```

E006 status NULL phải là `STATUS_VALID=FAIL`. Nếu JUnit và SQL khác nhau, kiểm `NULL`/UNKNOWN semantics, not-in, normalization và source snapshot.

### 23.2. SQL count customer/amount/email

```sql
WITH raw (
  event_id,status_code,customer_id,
  email,amount_minor
) AS (
  VALUES
  ('E001','SUBMITTED','C001',
   NULL::TEXT,1000::BIGINT),
  ('E002','FULFILLED','C002',
   'a@example.test',2000::BIGINT),
  ('E003','SUBMITTED','   ',
   NULL::TEXT,3000::BIGINT),
  ('E004','SUBMITTED','C004',
   NULL::TEXT,0::BIGINT),
  ('E005','FULFILLED','C005',
   NULL::TEXT,5000::BIGINT),
  ('E006',NULL::TEXT,'C006',
   NULL::TEXT,6000::BIGINT),
  ('E007','SUBMITTED','C007',
   NULL::TEXT,7000::BIGINT),
  ('E008','FULFILLED','C008',
   'b@example.test',8000::BIGINT),
  ('E009','SUBMITTED','C009',
   NULL::TEXT,9000::BIGINT),
  ('E010','SUBMITTED','C010',
   NULL::TEXT,10000::BIGINT)
)
SELECT
  COUNT(*) AS observed,
  COUNT(*) FILTER (
    WHERE NULLIF(BTRIM(customer_id),'') IS NULL
  ) AS missing_customer,
  COUNT(*) FILTER (
    WHERE amount_minor IS NULL
       OR amount_minor<=0
  ) AS invalid_amount,
  COUNT(*) FILTER (
    WHERE status_code IS NULL
       OR status_code NOT IN (
         'SUBMITTED','FULFILLED'
       )
  ) AS invalid_status,
  COUNT(*) FILTER (
    WHERE status_code='FULFILLED'
  ) AS fulfilled_applicable,
  COUNT(*) FILTER (
    WHERE status_code='FULFILLED'
      AND NULLIF(BTRIM(email),'') IS NULL
  ) AS missing_fulfilled_email
FROM raw;
```

Expected **observed10, missingCustomer1, invalidAmount1, invalidStatus1, fulfilledApplicable3, missingEmail1**. SQL `BTRIM` và Java `strip()` có thể khác với Unicode; fixture chỉ dùng ASCII spaces, production cần cross-runtime tests.

## 24. SQL manifest/count và receipt cutoff

```sql
WITH manifest(part_id,expected_unique) AS (
  VALUES ('P0',6),('P1',6)
),
observed(part_id,event_id,received_at) AS (
  VALUES
  ('P0','E001',TIMESTAMPTZ '2026-12-10T10:00:30Z'),
  ('P0','E002',TIMESTAMPTZ '2026-12-10T10:01:30Z'),
  ('P0','E003',TIMESTAMPTZ '2026-12-10T10:02:30Z'),
  ('P0','E004',TIMESTAMPTZ '2026-12-10T10:03:30Z'),
  ('P0','E005',TIMESTAMPTZ '2026-12-10T10:04:30Z'),
  ('P0','E006',TIMESTAMPTZ '2026-12-10T10:05:30Z'),
  ('P1','E007',TIMESTAMPTZ '2026-12-10T10:06:30Z'),
  ('P1','E008',TIMESTAMPTZ '2026-12-10T10:07:30Z'),
  ('P1','E009',TIMESTAMPTZ '2026-12-10T10:17:00Z'),
  ('P1','E010',TIMESTAMPTZ '2026-12-10T10:15:00Z')
),
counts AS (
  SELECT part_id,
    COUNT(DISTINCT event_id) AS asof_unique,
    COUNT(DISTINCT event_id) FILTER (
      WHERE received_at<=
        TIMESTAMPTZ '2026-12-10T10:15:00Z'
    ) AS cutoff_unique
  FROM observed
  WHERE received_at<=
    TIMESTAMPTZ '2026-12-10T10:20:00Z'
  GROUP BY part_id
)
SELECT
  m.part_id,m.expected_unique,
  COALESCE(c.asof_unique,0) AS observed_asof,
  COALESCE(c.cutoff_unique,0) AS observed_cutoff,
  m.expected_unique-
    COALESCE(c.asof_unique,0) AS missing_asof,
  m.expected_unique-
    COALESCE(c.cutoff_unique,0) AS missed_cutoff
FROM manifest m LEFT JOIN counts c
  ON c.part_id=m.part_id
ORDER BY m.part_id;
```

Expected **P0:6/6/6; P1:6/4/3**. Dữ liệu nguồn đến muộn E009 làm as-of và cutoff khác nhau. Trong thực tế, kiểm manifest **verified/closed**, unexpected partitions, event identity và source snapshot as-of trước khi kết luận FINAL.

## 25. SQL accepted-to-fact exact parity

```sql
WITH accepted(
  event_id,order_id,event_at,amount_minor,currency_code
) AS (
  VALUES
  ('E001','O001',
   TIMESTAMPTZ '2026-12-10T10:00:00Z',
   1000::BIGINT,'VND'),
  ('E002','O002',
   TIMESTAMPTZ '2026-12-10T10:01:00Z',
   2000::BIGINT,'VND'),
  ('E008','O008',
   TIMESTAMPTZ '2026-12-10T10:07:00Z',
   8000::BIGINT,'VND'),
  ('E010','O010',
   TIMESTAMPTZ '2026-12-10T10:09:00Z',
   10000::BIGINT,'VND')
),
facts(
  event_id,order_id,event_at,amount_minor,currency_code
) AS (
  VALUES
  ('E001','O001',
   TIMESTAMPTZ '2026-12-10T10:00:00Z',
   1000::BIGINT,'VND'),
  ('E002','O002',
   TIMESTAMPTZ '2026-12-10T10:01:00Z',
   2000::BIGINT,'VND'),
  ('E008','O008',
   TIMESTAMPTZ '2026-12-10T10:07:00Z',
   8000::BIGINT,'VND'),
  ('E010','O010',
   TIMESTAMPTZ '2026-12-10T10:09:00Z',
   10000::BIGINT,'VND')
),
diff AS (
  SELECT CASE
    WHEN a.event_id IS NULL THEN 'EXTRA_FACT'
    WHEN f.event_id IS NULL THEN 'MISSING_FACT'
    WHEN a.order_id IS DISTINCT FROM f.order_id
      OR a.event_at IS DISTINCT FROM f.event_at
      OR a.amount_minor IS DISTINCT FROM f.amount_minor
      OR a.currency_code IS DISTINCT FROM f.currency_code
      THEN 'VALUE_MISMATCH'
    ELSE 'MATCH'
  END AS parity
  FROM accepted a FULL OUTER JOIN facts f
    ON a.event_id=f.event_id
)
SELECT parity,COUNT(*) FROM diff
GROUP BY parity ORDER BY parity;
```

Expected **MATCH=4**, no other categories. Production join key còn cần tenant/source/snapshot/version; cần phát hiện duplicate facts trước FULL OUTER. Không lấy parity PASS để tự cho Finance READY vì source vẫn thiếu và có quarantined events.

## 26. Integration với PostgreSQL/queue/reference

Unit tests thuần không kiểm được database transaction isolation, storage unique constraint, offset acknowledgment hoặc source connector timeout. Một integration suite được cấp quyền cần:

1. Tạo PostgreSQL **test database/schema riêng**, không trỏ production.
2. Pin PostgreSQL version/image/JDBC/schema migration.
3. Seed cùng source manifest, canonical events và raw attempts.
4. So exact SQL/Java outcomes, event IDs, reason codes, metrics, currency/timestamps.
5. Kiểm unique constraints và concurrent same-key inserts.
6. Inject lỗi trước/giữa/sau decision+fact commit và trước offset ACK.
7. Kiểm retry cùng payload là idempotent; conflicting digest tạo incident, không bị `ON CONFLICT DO NOTHING` che.
8. Test outbox/publication revision, consumer ACK và source late correction.
9. Cleanup test schemas có phạm vi, không truncate tables production.

Dùng Testcontainers nếu hạ tầng cho phép, nhưng cần kiểm version pin và cleanup. Không dùng H2/SQLite làm bằng chứng đầy đủ cho `PostgreSQL TIMESTAMPTZ`, `NULL`, `JSONB`, collation hay isolation.

## 27. Test concurrency không dựa vào Thread.sleep

Một race:

```text
Worker A: SELECT NOT EXISTS(key=O007) → true
Worker B: SELECT NOT EXISTS(key=O007) → true
Worker A: INSERT
Worker B: INSERT
```

Nếu không có **database UNIQUE constraint/transaction**, cả hai có thể commit. Unit fake `HashSet` không chứng minh storage thật không race.

Concurrency test nên dùng latch/barrier để ép hai workers đến cùng checkpoint, hai connections/transactions riêng, assert **one logical effect + explicit conflict/retry**, timeouts và cleanup. Không dùng `Thread.sleep(100)` làm cơ chế đồng bộ, vì nó phụ thuộc CI load/scheduler.

## 28. Property, mutation và version regression

| Phép biến đổi | Điều cần bất biến/thay đổi |
|---|---|
| Shuffle events | Same map event-rule→outcome/reason |
| Benign raw retry | Attempt count tăng; canonical count không đổi |
| Same event ID changed payload | Identity conflict, không chọn winner |
| Add distinct event with existing business key | Cả nhóm business duplicate FAIL |
| Expected manifest +1 | Source gap +1; per-event field results không đổi |
| Change rule v1→v2 | Run/version mới, so compatibility |
| Change reference snapshot | Re-evaluate impacted accuracy rules |
| Change accepted fact amount/time | Exact parity FAIL |
| Drop mandatory check | PENDING, không ACCEPT |
| Return PASS on timeout | Fault-injection test FAIL |
| Change `amount>0`→`>=0` | E004 test bắt mutant |
| Change cutoff inclusive→exclusive | E010 boundary test bắt mutant |

Metamorphic tests nên dùng deterministic seeds; mutation test code có thể cần công cụ riêng trong project thật. Mutation score cao là dấu hiệu có ích, **không thay review đầy đủ business contract**.

## 29. Test lifecycle, isolation và hiệu suất

- `@BeforeEach` tạo fixture/context sạch per test.
- Không giữ shared mutable static repository hoặc Clock có state không thread-safe giữa parallel tests.
- Không sắp xếp test theo `@TestMethodOrder` để test sau phụ thuộc test trước.
- `@TestFactory` tạo dynamic tests nhưng không tự chạy `@BeforeEach` trước **mỗi dynamic child**; sử dụng immutable captures.
- `@Nested` nhóm rule/manifest/parity behavior rõ ràng.
- `@Tag("unit")`, `@Tag("integration")` giúp phân tách CI, nhưng **skipped integration gate bắt buộc** không được tính là PASS.
- Dùng `assertAll` để báo nhiều mismatch độc lập; tránh một test khổng lồ mất tính chẩn đoán.
- Unit tests không cần tạo hàng triệu events: boundary/counterexample cases thường giá trị hơn.
- Load tests phải đo throughput/latency/memory/GC riêng và không phá CI unit fast path.
- Giữ evidence refs thay raw PII trong assertion/error logs.

## 30. CI: code release khác data publication

```text
compile + lint
     ↓
JUnit fast rule/executor tests
     ↓
contract/version and property/mutation smoke
     ↓
PostgreSQL/reference integration
     ↓
transaction/concurrency/fault injection
     ↓
staging end-to-end
     ↓
code release approval
     ↓
production data snapshot quality checks
     ↓
consumer-specific publication gate
```

Một build xanh không chứng minh batch production đạt source completeness, uniqueness hoặc financial accuracy. Cần runtime monitors: expected evaluations vs actual, status `MISSING_MEASUREMENT`, stale manifests, quarantine trends, accepted→fact parity và consumer readiness revision.

### 30.1. Test failures nên đưa điều gì?

```text
test name and assertion
expected vs actual
event ID / rule ID / reason code
run ID / source snapshot
rule/schema/normalization/reference version
as-of/source cutoff
random seed (if property test)
CI build/database version (if integration)
restricted evidence reference
```

Không dump raw emails/customer IDs/payment details vào CI logs chỉ để debug. Dùng surrogate fixture values và opaque refs.

## 31. Ma trận 80 trường hợp kiểm thử

Đây là **80 trường hợp đề xuất**, không phải khẳng định đã có 80 automated JUnit tests thực thi.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| Q01 | Run ID blank | Reject context |
| Q02 | Snapshot ID missing | Reject context |
| Q03 | windowStart>=windowEnd | Reject |
| Q04 | cutoff trước windowEnd | Reject |
| Q05 | asOf trước cutoff | Reject |
| Q06 | Future allowance âm | Reject |
| Q07 | Manifest expected âm | Reject |
| Q08 | Sửa Map sau Manifest constructor | Immutable expected |
| Q09 | Manifest unverified | UNKNOWN/UNTRUSTED |
| Q10 | Manifest chưa closed | UNKNOWN |
| Q11 | Expected P0/P1 6/6 | Total12 |
| Q12 | Observed P0/P1 6/4 | Total10 |
| Q13 | On-time P0/P1 6/3 | Total9 |
| Q14 | Source as-of coverage | 10/12 |
| Q15 | Source on-time coverage | 9/12 |
| Q16 | Partition expected nhưng observed0 | Source FAIL |
| Q17 | Unexpected partition | Source FAIL |
| Q18 | Expected0 observed0 | Empty policy UNKNOWN |
| Q19 | 10 events × 8 rules | 80 results |
| Q20 | 80 distinct event-rule pairs | No missing/duplicated pair |
| Q21 | PASS count | 66 |
| Q22 | FAIL occurrences | 7 |
| Q23 | UNKNOWN count | 1 |
| Q24 | N/A count | 6 |
| Q25 | E003 customer spaces | MISSING_CUSTOMER |
| Q26 | Customer NULL | FAIL |
| Q27 | Customer empty/tab | FAIL |
| Q28 | Customer nonblank | PASS |
| Q29 | E004 amount0 | FAIL |
| Q30 | Amount-1 | FAIL |
| Q31 | Amount NULL | FAIL MISSING_AMOUNT |
| Q32 | Amount1 | PASS |
| Q33 | E006 status NULL | FAIL INVALID_STATUS |
| Q34 | Unknown status enum | FAIL |
| Q35 | FULFILLED email valid | PASS |
| Q36 | E005 email NULL | FAIL |
| Q37 | SUBMITTED email NULL | N/A |
| Q38 | Status NULL email rule | UNKNOWN, not N/A |
| Q39 | Email applicable count | 3 |
| Q40 | Email PASS/applicable | 2/3 |
| Q41 | E007/E009 same business key | Both fail |
| Q42 | Same order different tenant | Distinct namespace |
| Q43 | Same order different source | Distinct namespace |
| Q44 | Duplicate canonical event ID | Reject input |
| Q45 | Same-ID changed payload at raw layer | Conflict/quarantine |
| Q46 | E009 after cutoff | FAIL late |
| Q47 | E010 exactly cutoff | PASS |
| Q48 | Cutoff+1ns | FAIL |
| Q49 | Event at windowStart | PASS |
| Q50 | Event at windowEnd | FAIL |
| Q51 | EventAt NULL | Window FAIL, future N/A |
| Q52 | Event at asOf+60s | Future PASS |
| Q53 | Event at asOf+60s+1ns | Future FAIL |
| Q54 | Clock.fixed | Deterministic as-of |
| Q55 | Clock.offset(+5m) | New as-of |
| Q56 | now() per rule | Nondeterminism test |
| Q57 | 7 FAILs overlap | 6 distinct failed IDs |
| Q58 | Accepted keys | E001,E002,E008,E010 |
| Q59 | Quarantine keys | E003,E004,E005,E006,E007,E009 |
| Q60 | Accepted total | VND21000 |
| Q61 | Exact accepted fact parity | PASS |
| Q62 | Fact thiếu E001 | MISSING_FACT |
| Q63 | Fact thêm E009 | EXTRA_FACT |
| Q64 | Fact amount changed | VALUE_MISMATCH |
| Q65 | Fact timestamp changed | VALUE_MISMATCH |
| Q66 | Fact currency changed | VALUE_MISMATCH |
| Q67 | Count/sum same but IDs swapped | Key parity FAIL |
| Q68 | Missing required result | PENDING |
| Q69 | Duplicated rule result | PENDING |
| Q70 | PASS+MISSING_MEASUREMENT | Invariant reject |
| Q71 | FAIL without reason | Invariant reject |
| Q72 | Hard UNKNOWN only | PENDING |
| Q73 | Hard FAIL + UNKNOWN | QUARANTINED, keep both |
| Q74 | Manifest FAIL, parity PASS | Finance BLOCK |
| Q75 | Shuffle events | Per-key outcomes unchanged |
| Q76 | Same result ID+digest retry | Idempotent |
| Q77 | Same result ID different digest | Conflict |
| Q78 | SQL NULL NOT IN trap | Cross-runtime mismatch detected |
| Q79 | Two concurrent fact inserts | Database constraint gate |
| Q80 | JUnit green while data bad | Consumer still BLOCK |

## 32. Hai mươi bài tập có lời giải

### 32.1. Bài tập A — Test xanh với dữ liệu lỗi

JUnit assert E003 phải FAIL/MISSING_CUSTOMER. Khi engine trả đúng FAIL, test nên xanh hay đỏ?

**Đáp án A:** **Xanh.** Test xác nhận engine phát hiện đúng lỗi. JUnit FAIL chỉ khi implementation trả sai outcome/reason/identity.

### 32.2. Bài tập B — Kiểm coverage

10 canonical events ×8 rules. Chỉ assert `checks.size()==80` có đủ không?

**Đáp án B:** **Không.** Cần đúng 80 distinct event-rule keys, context/rule versions khớp, không event thiếu rule và event khác bị nhân rule.

### 32.3. Bài tập C — Outcome counts

66 PASS,7 FAIL,1 UNKNOWN,6 N/A. Tổng là bao nhiêu?

**Đáp án C:** **80**; N/A/UNKNOWN không được tính thành PASS. E006 email UNKNOWN vì status NULL, không nằm trong known applicable denominator.

### 32.4. Bài tập D — Email condition

E002/E005/E008 FULFILLED; hai email hợp lệ và một thiếu. Sáu SUBMITTED, E006 NULL status.

**Đáp án D:** Email PASS2/FAIL1/N/A6/UNKNOWN1. Known applicable3, rate2/3≈66,67%; không chia2/10.

### 32.5. Bài tập E — Amount0

E004 amount0. Một code mutation từ `amount>0` sang `amount>=0` xảy ra.

**Đáp án E:** Test E004 phải FAIL/`NON_POSITIVE_AMOUNT`; mutant trả PASS nên JUnit test đỏ. Thêm -1,1,NULL để bảo vệ các boundaries.

### 32.6. Bài tập F — Status NULL

E006 status NULL, email NULL nhưng customer/amount hợp lệ.

**Đáp án F:** STATUS_VALID FAIL; EMAIL_IF_FULFILLED UNKNOWN; event QUARANTINED vì hard FAIL, không bỏ UNKNOWN evidence.

### 32.7. Bài tập G — Business-key duplicate

E007/E009 khác IDs, cùng O007.

**Đáp án G:** Cả hai uniqueness FAIL. Không gộp theo event ID hay chọn latest receivedAt. Nếu không có source correction authority, quarantine cả business ambiguous group.

### 32.8. Bài tập H — Late event trùng

E009 FAIL uniqueness và cutoff. Tổng FAIL occurrences tăng mấy lần, unique failed event tăng mấy?

**Đáp án H:** **Hai violations** nhưng **một unique failed event** E009. Toàn fixture 7 FAIL occurrences ảnh hưởng 6 unique IDs.

### 32.9. Bài tập I — Cutoff inclusive

E010 nhận đúng 10:15:00Z; threshold cho phép `<=cutoff`.

**Đáp án I:** PASS. Test chính xác cutoff và +1ns phải bắt thay đổi `>` thành `>=` ở code fail predicate.

### 32.10. Bài tập J — Clock.fixed

Tại sao không dùng `Thread.sleep` để kiểm as-of?

**Đáp án J:** CI timing/scheduling gây flaky. Dùng `Clock.fixed(10:20Z)`, `Clock.offset(+5m)`, chụp as-of một lần; không sửa historical result sau replay.

### 32.11. Bài tập K — Manifest source coverage

Expected12, observed-asOf10, observed-cutoff9.

**Đáp án K:** As-of 10/12≈83,33%, on-time9/12=75%; as-of missing2 IDs theo count, missed-cutoff3. Không bịa IDs chưa nhận.

### 32.12. Bài tập L — Missing mandatory rule

E001 có bảy results, đều PASS/N/A, thiếu CUSTOMER_REQUIRED.

**Đáp án L:** PENDING/`MISSING_OR_DUPLICATE_RULE_RESULT`, không ACCEPT. Không thấy FAIL không chứng minh rule đã chạy.

### 32.13. Bài tập M — Same run key/different digest

Hai workers ghi cùng `runId,eventId,ruleVersion` nhưng nội dung khác.

**Đáp án M:** Conflict, không last-write-wins/DO NOTHING. Giữ evidence, pin input/rule/ref versions rồi replay, chặn publication hard scope.

### 32.14. Bài tập N — Accepted amount

Accepted E001,E002,E008,E010 có 1000,2000,8000,10000 VND.

**Đáp án N:** **4 fact keys, tổng 21000 VND**. Đây là subset accepted, không phải total authoritative cho 12 source expected events.

### 32.15. Bài tập O — Count/sum khớp nhưng key sai

Fact count4 và tổng21000, nhưng thiếu E001 và có E009 đã quarantine.

**Đáp án O:** Exact parity FAIL: missing E001, extra E009. Cần FULL OUTER keyed reconciliation, không chỉ SUM/COUNT.

### 32.16. Bài tập P — Source verified=false

Quan sát đúng 12 rows nhưng manifest không được xác minh.

**Đáp án P:** Source completeness UNKNOWN/UNTRUSTED_EVIDENCE, không FINAL PASS; cần authoritative manifest evidence. Finance không READY chỉ từ observed rows.

### 32.17. Bài tập Q — Reference timeout

Accuracy rule tra nguồn tham chiếu thất bại do timeout; developer trả REFERENCE_NOT_FOUND.

**Đáp án Q:** Sai. Timeout là ERROR/UNKNOWN/MISSING_MEASUREMENT, không phải absence trong verified reference. Dùng stub fake trả Found/NotFound/Unavailable để test branches.

### 32.18. Bài tập R — Hoán đổi thứ tự input

Đổi thứ tự 10 events mà dữ liệu/context không đổi.

**Đáp án R:** Map `(eventId,ruleId)→outcome/reason` và accepted key set phải bất biến; list ordering có thể đổi. Ghi random seed khi property test fail.

### 32.19. Bài tập S — Concurrent insert

Hai workers đều thấy business key chưa tồn tại rồi cùng insert fact.

**Đáp án S:** Cần database unique constraint, transaction conflict handling, idempotency key và integration concurrency test có barrier/latch. Query SELECT trước insert không loại race; fake in-memory không chứng minh isolation.

### 32.20. Bài tập T — Build xanh thì READY?

JUnit tests xanh; engine có 80 đúng results và accepted fact parity PASS; source chỉ 10/12, on-time9/12, còn6 quarantined events.

**Đáp án T:** **Finance BLOCK.** JUnit đã chứng minh engine đúng khi phát hiện lỗi; data readiness phải kiểm verified manifest, hard outcome/measurement, decisions, exact parity và consumer-specific policy. Không dùng build green thay runtime data gate.

## 33. Runbook viết test suite cho một module DATA_QUALITY

1. Chốt rule contract, grain, namespace, applicability và hard gate.
2. Pin source snapshot, as-of/cutoff, verified manifest, rule/reference/normalization versions.
3. Lập **oracle thủ công**: expected event IDs, per-rule outcomes/reasons, counts.
4. Tạo immutable Java records và inject `Clock`.
5. Viết unit tests null/blank/domain/amount/time boundary.
6. Viết conditional applicability UNKNOWN/N/A tests.
7. Viết business uniqueness tests theo exact keys.
8. Kiểm **one required result per event-rule pair**.
9. Kiểm Measurement FINAL/UNKNOWN/MISSING invariants.
10. Kiểm result provenance, reason codes và restricted evidence refs.
11. Kiểm rollup numerator/denominator theo đúng population.
12. Kiểm source manifest expected vs observed theo partitions/cutoff.
13. Kiểm accepted/quarantined/pending exact IDs và all reasons.
14. Kiểm accepted→fact **key/time/amount/currency** parity.
15. Kiểm consumer readiness không phụ thuộc test green.
16. Thêm missing rule/duplicate result/changed digest fault-injection.
17. Thêm parameterized boundary và seeded metamorphic cases.
18. Thêm SQL/Java PostgreSQL parity, NULL và UTC tests.
19. Thêm transaction/concurrency/fault injection integration tests.
20. Chạy CI có tag/requirements rõ, không silent skip mandatory suites.
21. Giữ test evidence không lộ PII và đủ version để replay.
22. Sau code release, giám sát runtime source completeness, monitor health và consumer gates.

### 33.1. Scorecard oracle cuối kỳ

```text
Service                 DATA_QUALITY
Source snapshot         source-W0-v1
Rule set                dq-rules-v1
As-of                   2026-12-10T10:20:00Z
Cutoff                  2026-12-10T10:15:00Z
Manifest                CLOSED, VERIFIED

Source:
  expected unique       12
  observed as-of        10
  on-time                9
  missing as-of          2
  missed cutoff          3
  as-of coverage        83.3333%
  on-time coverage      75%

Rule engine:
  required rules         8
  canonical events      10
  checks                80
  PASS                  66
  FAIL                   7
  UNKNOWN                1
  NOT_APPLICABLE         6
  unique failed events   6

Decisions:
  ACCEPTED               4 (E001,E002,E008,E010)
  QUARANTINED            6 (E003,E004,E005,
                           E006,E007,E009)
  PENDING                0

Accepted-only fact:
  exact keys             4
  total VND minor    21000
  key/value parity     PASS

Finance full-source      BLOCK
JUnit expected result:
  tests PASS when engine correctly identifies
  all the above violations and gates
```

## 34. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Chỉ assert no exception | Bỏ lọt lỗi nghiệp vụ | Exact outcome/reason |
| Tạo expected bằng cùng production method | Oracle vòng tròn | Golden fixture literal |
| JUnit xanh → dữ liệu READY | Bỏ hard data gates | Separate consumer policy |
| Chỉ kiểm tổng80 results | Missing/duplicate pairs bù nhau | Exact event-rule keys |
| Chỉ kiểm FAIL count | Sai event IDs/reasons | Per-event assertions |
| Đếm N/A thành PASS | Denominator sai | Separate N/A |
| Status NULL thành N/A | Che dependency | UNKNOWN |
| FAIL + UNKNOWN nhưng bỏ unknown reason | RCA thiếu | All violations |
| 7 FAIL → 7 events lỗi | Double count E009 | Distinct event IDs |
| Không test amount0 | Mutation `>=0` lọt | Boundary tests |
| Dùng observed làm expected | Source tự 100% | Verified manifest |
| Test mỗi P0 | Không phát hiện P1 missing | Partition coverage |
| Trộn delivery retries vào business events | Duplicate giả | Canonical source identity |
| DISTINCT trước payload conflict check | Che source conflict | Preserve attempt evidence |
| Gộp amount vào business key | Duplicate O007 bị ẩn | Key theo contract |
| Dùng Instant.now() mỗi rule | Flaky/as-of drift | Clock.fixed |
| Dùng Thread.sleep làm test sync | Flaky/race | Fixed clock, barrier |
| So timestamp bằng chuỗi | Timezone/offset sai | Typed Instant |
| Bỏ cutoff exact boundary | Off-by-one | ±1ns tests |
| SQL `NOT IN` trên NULL | Status E006 bị bỏ | IS NULL OR NOT IN |
| Dùng SQLite/H2 thay mọi PostgreSQL test | Semantics khác | Actual PostgreSQL integration |
| Chỉ count fact | Key/value mismatch | Exact parity |
| Missing required result vẫn ACCEPT | Silent bypass | PENDING |
| PASS+MISSING_MEASUREMENT | False green | Constructor invariant |
| Timeout reference thành NOT_FOUND | RCA sai | UNKNOWN/ERROR |
| Fake store là concurrency proof | DB race tồn tại | Constraint/transaction tests |
| Shared mutable fixtures | Order-dependent tests | Per-test immutable setup |
| Random không pin seed | Không replay | Seeded tests |
| Integration skip nhưng báo PASS | Không kiểm contract | Required CI gate |
| Log email/customer thật | PII leak | Restricted evidence |
| Mutate FAIL thành PASS theo waiver | Mất audit | Separate approved policy |
| Rule version đổi không update oracle | Semantic drift | Versioned fixture |
| Accepted parity PASS → full-source READY | Source gap vẫn tồn tại | Manifest+hard quality gates |

## 35. Kết luận

**Kiểm thử quy tắc và bộ thực thi bằng JUnit** phải chứng minh không chỉ một predicate đúng mà toàn bộ pipeline **chạy đủ rules, trả typed outcomes/reasons, bảo toàn context/evidence, tính mẫu số đúng, phân loại bản ghi và đối soát fact chính xác**. Với JUnit Jupiter 5 và Java 17, hãy ưu tiên **oracle độc lập**, `@ParameterizedTest` cho ranh giới, `Clock.fixed` cho thời gian, negative/fault-injection tests cho missing/unknown, và integration tests trên PostgreSQL cho các semantics storage không thể chứng minh bằng fake.

Fixture có **12 source events kỳ vọng nhưng chỉ 10 đã nhận tại as-of và 9 trước cutoff**. Tám rules trên 10 events cho **80 observations: 66 PASS, 7 FAIL, 1 UNKNOWN, 6 NOT_APPLICABLE**; sáu unique events lỗi bị quarantine, bốn accepted facts tổng **21.000 VND** được đối soát chính xác. **JUnit có thể PASS vì engine phát hiện đúng tất cả sai phạm; Finance vẫn BLOCK vì dữ liệu nguồn chưa đầy đủ và critical quality failures còn tồn tại.**

Một bộ kiểm thử tốt **không biến dữ liệu lỗi thành màu xanh**; nó giúp bảo đảm hệ thống nhận diện, chứng minh, xử lý và báo cáo lỗi đúng để consumer chỉ sử dụng dữ liệu khi các quality gates tương ứng thật sự đạt.
