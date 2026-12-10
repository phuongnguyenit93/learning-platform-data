# Kiểm tra thời gian với java.time và Clock có thể thay thế

Một pipeline báo **“không có đơn hàng nào quá hạn”** vì nó chỉ lấy những bản ghi có `event_at` trong ngày hiện tại rồi kiểm độ trễ. Nhưng thực tế có sự kiện mang timestamp ở tương lai, sự kiện thiếu `event_at`, bản ghi đến sau cutoff và sự kiện mà thời điểm tiếp nhận **sớm hơn** thời điểm xảy ra do lệch đồng hồ. Những bản ghi bị loại khỏi câu truy vấn ban đầu lại chính là nơi tập trung rủi ro dữ liệu.

Lỗi có thể còn khó thấy hơn trong Java: cùng một rule lúc chạy CI thì đạt, lúc chạy ở máy phát triển lại không đạt vì gọi `Instant.now()` trong nhiều nhánh; hoặc một timestamp `2026-12-10T17:00:00+07:00` bị đọc thành 17:00 UTC. Nếu lịch nạp dữ liệu phụ thuộc giờ địa phương, việc cộng `Duration.ofDays(1)` thay cho một ngày lịch có thể làm sai deadline quanh thời điểm đổi giờ mùa hè. Những sai lệch này ảnh hưởng trực tiếp đến **timeliness, completeness, consistency, accuracy** và khả năng consumer sử dụng data product đúng thời điểm.

Bài **“Kiểm tra thời gian với java.time và Clock có thể thay thế”** thuộc chương **Triển khai với Java**, mô-đun **DATA_QUALITY**. Theo phạm vi mô-đun, dữ liệu phải được đánh giá qua **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** chứ không chỉ qua định dạng. Người học triển khai data profiling, quy tắc và chỉ số, phát hiện bất thường, xử lý/quarantine bản ghi lỗi, giám sát pipeline, đối soát SQL/Java và áp dụng quality gates phù hợp mục đích sử dụng.

Trọng tâm là **Java 17+** với `java.time.Instant`, `Duration`, `LocalDate`, `LocalDateTime`, `OffsetDateTime`, `ZonedDateTime`, `ZoneId`, `DateTimeFormatter` và đặc biệt **`Clock` được truyền từ bên ngoài**. Bài có mô hình ngữ cảnh bất biến, fixture với 12 sự kiện nguồn kỳ vọng và 10 sự kiện nhận được, chương trình Java độc lập, SQL PostgreSQL 15+ đối chiếu, bộ kiểm thử và bài tập có lời giải.

> **Nguyên tắc:** Trước khi viết một điều kiện `isLate`, phải xác định **đồng hồ nào, timestamp nào, múi giờ nào, cửa sổ nào, cutoff nào, ngưỡng nào, ảnh nguồn nào và độ tin cậy nào**. `Clock.fixed` giúp kiểm thử xác định; nó **không chứng minh timestamp nguồn đúng** và không thay manifest, NTP, lịch nguồn hay bằng chứng tiếp nhận.

Tất cả events, deadlines, ngưỡng và tiền trong bài là **fixture giả định**. Không suy chúng là SLA của một hệ thống thật. SQL tạo bảng nếu có chỉ chạy trong môi trường thử nghiệm được cấp quyền; chương trình Java không truy cập production.

## 1. Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Phân biệt **event time, ingestion/received time, processing/evaluation time, source cutoff, as-of và publication time**.
2. Chọn đúng `Instant`, `Duration`, `Period`, `LocalDateTime`, `OffsetDateTime` và `ZonedDateTime` cho từng loại quy tắc.
3. Dùng **UTC Instant** cho so sánh thời điểm thực; chỉ chuyển sang `ZoneId` khi xét lịch/giờ kinh doanh.
4. Thiết kế cửa sổ **nửa mở `[startInclusive,endExclusive)`** và kiểm đúng ranh giới.
5. Phân biệt **nguồn chưa tới**, **event time thiếu**, **event nằm ngoài cửa sổ**, **event timestamp tương lai**, **tiếp nhận quá cutoff**, **độ trễ lớn**, **độ trễ âm do clock skew**.
6. Dùng `Clock.fixed`, `Clock.offset` và dependency injection để tạo **unit tests tái lập** mà không `sleep`.
7. Parse timestamp có offset bằng parser nghiêm ngặt; không tự gắn UTC cho một `LocalDateTime` chưa có ngữ cảnh.
8. Xử lý **DST gap/overlap**, offset, tzdb và deadline theo lịch địa phương.
9. Lưu source snapshot, source manifest, rule version, timezone policy, as-of và evidence trong `EvaluationContext`.
10. Tạo per-rule results với `PASS/FAIL/NOT_APPLICABLE/UNKNOWN/ERROR`, tách kết quả đo và quyết định bản ghi.
11. Đo đúng on-time versus eventual source completeness và accepted-to-fact parity.
12. Đọc, chạy và mở rộng chương trình Java 17 cùng SQL PostgreSQL tương ứng; kiểm thử trường hợp biên, clock skew, late events và consumer hard gates.

## 2. “Thời gian” trong pipeline có ít nhất sáu ý nghĩa

| Tên | Ví dụ | Nguồn xác thực | Dùng để làm gì |
|---|---|---|---|
| **Event time** | `eventAt=10:04Z` | Producer payload/hợp đồng | Đưa sự kiện vào business window |
| **Received/ingestion time** | `receivedAt=10:17Z` | Receiver/transport | Độ trễ, đúng hạn tiếp nhận |
| **Processing time** | Job xử lý lúc `10:18Z` | Processor clock | Đo runtime/operational freshness |
| **Evaluation as-of** | Snapshot đánh giá `10:20Z` | Fixed evaluation context | Chốt “hiện tại” cho một lượt kiểm |
| **Source cutoff** | `10:15Z` | Source schedule/contract | On-time completeness |
| **Publication time** | Consumer được phép nhận bản v1 lúc `10:25Z` | Publisher/outbox | Delivery SLA và audit |

Ví dụ:

```text
eventAt        10:04Z
receivedAt     10:17Z
cutoff         10:15Z
evaluatedAsOf  10:20Z
lag            +13 minutes
lateByCutoff   true
presentByAsOf  true
```

Sự kiện ấy **đã có mặt ở as-of** nhưng **đến muộn so với cutoff**. Không thể dùng một cờ `received=true` để kết luận timeliness PASS.

### 2.1. Độ mới không đồng nghĩa độ trễ

- **Latency/lag**: thời gian từ event đến ingestion, ví dụ 13 phút.
- **Freshness**: khoảng cách từ thời điểm đánh giá đến event time mới nhất trong một population.
- **Update frequency**: có bao nhiêu phiên cập nhật hoàn chỉnh trong một khoảng.
- **Source receipt timeliness**: có nhận đủ unique events trước cutoff của chu kỳ không.
- **Processing SLA**: job hoàn tất sau source cutoff bao lâu.
- **Publication SLA**: data product được phát hành đến consumer lúc nào.

Một pipeline có latency thấp nhưng **ngừng gửi event hoàn toàn** có thể có zero events trễ trên observed population, trong khi **source completeness** và **freshness** rất kém. Phải dùng expected manifest hoặc schedule độc lập để nhìn thấy “không có gì đến”.

## 3. Chọn lớp java.time đúng ngữ nghĩa

| Kiểu | Biểu diễn | Phù hợp | Không nên dùng để |
|---|---|---|---|
| `Instant` | Một điểm trên UTC timeline | Event/received/cutoff/as-of, so sánh tuyệt đối | Lưu ý nghĩa “17:00 giờ địa phương mỗi ngày” |
| `Duration` | Khoảng thời gian tính theo giây/nano | Độ trễ, timeout, tolerance, 5 phút sau cutoff | Thay thế một ngày lịch khi qua DST |
| `Period` | Số năm/tháng/ngày lịch | Quy tắc “thêm một tháng”, kỳ theo calendar | Đo elapsed seconds |
| `LocalDate` | Ngày không có giờ/múi giờ | Working day, holiday, business date | Đại diện thời điểm chính xác |
| `LocalTime` | Giờ trong ngày | Cutoff 17:00 địa phương | Timestamp UTC |
| `LocalDateTime` | Ngày+giờ **không offset/zone** | Nhập giờ địa phương cần resolve | So sánh instant xuyên múi giờ |
| `OffsetDateTime` | Local date-time + offset cố định | Parse nguồn có `+07:00` | Thay zone quy tắc DST dài hạn |
| `ZonedDateTime` | Local date-time + `ZoneId`/rules | Lịch doanh nghiệp, DST | Lưu UTC canonical nếu chỉ cần instant |
| `ZoneId` | Tên vùng quy tắc, ví dụ `Asia/Ho_Chi_Minh` | Local cutoff và chuyển đổi | Giả định một offset vĩnh viễn |
| `Clock` | Nguồn “hiện tại” có thể inject | Test và production current-time policy | Chứng minh độ đúng của timestamp producer |

**Ghi nhớ:** `Instant` là thời điểm thực; `ZonedDateTime` là cách biểu diễn thời điểm đó dưới quy tắc múi giờ; `LocalDateTime` **không xác định duy nhất một Instant** nếu thiếu zone/offset và xử lý DST.

### 3.1. Dùng `long epochMillis` được không?

Có thể cho giao tiếp đã quy định đơn vị chính xác, nhưng dễ nhầm **seconds vs milliseconds vs microseconds**, mất tên trường và precision. Thay vì:

```java
long eventTime = 1796896800000L;
```

ưu tiên:

```java
Instant eventAt = Instant.parse(
    "2026-12-10T10:00:00Z"
);
```

Nếu nhận epoch numeric, parser cần contract:

```text
timestamp_unit = milliseconds_since_unix_epoch
precision      = milliseconds
timezone       = UTC instant
source_version = v1
```

Đừng để framework tự đoán đơn vị từ độ dài số hoặc locale.

## 4. Đặc tả nguồn thời gian xuyên suốt bài

Fixture là tập SALE events theo một source snapshot. Ta cố định:

```text
dataset              order_events
tenant/source        T1 / ORDER_API
source_snapshot      source-W0-v1
run_id               dq-time-W0-v1

event window UTC:
  start inclusive    2026-12-10T10:00:00Z
  end exclusive      2026-12-10T10:10:00Z

source cutoff UTC    2026-12-10T10:15:00Z
evaluation as-of UTC 2026-12-10T10:20:00Z
max allowed latency  PT5M    (= 5 minutes)
min tolerated lag    -PT30S  (= receiver 30 seconds ahead)
future allowance     PT60S   (= eventAt <= asOf + 60s)

verified source manifest:
  P0 expected unique  6
  P1 expected unique  6
  expected total     12

observed by as-of:
  P0 unique           6
  P1 unique           4
  observed total     10

received by cutoff:
  P0                  6
  P1                  3
  on-time total       9
```

`maxLatency=PT5M` là **một rule về sự kiện có event time hợp lệ trong business window**. `sourceCutoff=10:15Z` là **điểm chốt khả dụng của cả chu kỳ**. Hai quy tắc có thể cùng fail một sự kiện mà không đồng nhất nghĩa.

### 4.1. Mười sự kiện đã nhận

| ID | Partition | Event time UTC | Received UTC | Lag | Tình trạng |
|---|---|---|---|---|---|
| E001 | P0 | 10:00:00 | 10:00:30 | +30s | Hợp lệ |
| E002 | P0 | 10:01:00 | 10:02:10 | +70s | Hợp lệ |
| E003 | P0 | 10:03:00 | 10:03:15 | +15s | Hợp lệ |
| E004 | P0 | 10:08:00 | 10:09:00 | +60s | Hợp lệ |
| E005 | P0 | **10:23:00** | 10:12:00 | -11m | **Event ngoài window và ở tương lai so với as-of** |
| E006 | P0 | **NULL** | 10:12:00 | Không đo được | **Thiếu event time** |
| E007 | P1 | **09:59:00** | 10:12:00 | +13m | **Nằm trước window** |
| E008 | P1 | **10:10:00** | 10:12:00 | +2m | **Đúng tại endExclusive: ngoài window** |
| E009 | P1 | 10:04:00 | **10:17:00** | **+13m** | **Sau cutoff và quá ngưỡng latency** |
| E010 | P1 | 10:05:00 | **10:01:00** | **-4m** | **Skew vượt mức -30s** |

`NULL` là **absence của typed Instant**, không phải text `"NULL"`. Mỗi event có business ID khác nhau và amount = **event number × 1.000 VND minor units**; các rule khác về amount/customer giả định PASS trong fixture này để tập trung đánh giá thời gian.

**E005 có timestamp rất khác thường:** `receivedAt` sớm hơn `eventAt` 11 phút. Vì event time đã **ngoài window**, rule latency trong thiết kế bài này trả `NOT_APPLICABLE` và không phát một lỗi skew thứ ba cho E005; ta đã có `EVENT_OUTSIDE_WINDOW` và `FUTURE_EVENT_TIME`. Điều này tránh nhân lỗi phụ thuộc và nói rõ **phạm vi áp dụng** của từng rule.

### 4.2. Kết quả vàng cần khớp

| Đại lượng | Kỳ vọng |
|---|---:|
| Expected source unique | **12** |
| Observed source unique as-of | **10** |
| Received by cutoff | **9** |
| Eventual/as-of source coverage | **10/12 = 83,3333%** |
| On-time source coverage | **9/12 = 75%** |
| Source gap as-of | **2 unique events theo count** |
| Source gap at cutoff | **3 unique events theo count** |
| Event time NULL | **1** (E006) |
| Event ngoài business window | **3** (E005,E007,E008) |
| Event timestamp tương lai | **1** (E005) |
| Late receipt after cutoff | **1** (E009) |
| Lag ngoài [-30s, 5min] trong eligible scope | **2** (E009,E010) |
| Event-level temporal checks | **5×10=50** |
| PASS/FAIL/NOT_APPLICABLE | **36 / 8 / 6** |
| Unique quarantined/accepted | **6 / 4** |
| Accepted IDs | **E001,E002,E003,E004** |
| Accepted-only amount VND | **10.000** |
| Accepted-to-fact exact parity | **PASS** |
| Finance full-source readiness | **BLOCK** |

Đếm **8 FAIL occurrences trên 6 events lỗi** vì E005 và E009 mỗi sự kiện vi phạm hai quy tắc. Không cộng số violations rồi gọi là số event bị hỏng.

## 5. Instant và so sánh trên UTC timeline

`Instant` lưu thời điểm độc lập cách hiển thị tại địa phương:

```java
Instant utc = Instant.parse(
    "2026-12-10T10:00:00Z"
);
Instant later = Instant.parse(
    "2026-12-10T10:00:01Z"
);

boolean isLater = later.isAfter(utc); // true
boolean same = later.equals(utc);     // false
long seconds = Duration.between(
    utc,later
).getSeconds();                        // 1
```

Với timestamp có offset:

```java
OffsetDateTime local = OffsetDateTime.parse(
    "2026-12-10T17:00:00+07:00"
);
Instant canonical = local.toInstant();
boolean sameInstant = canonical.equals(
    Instant.parse("2026-12-10T10:00:00Z")
); // true
```

**17:00 ở offset +07:00 chính là 10:00 UTC**, không phải 17:00 UTC. Khi kiểm accuracy giữa Java và SQL, so **Instant**, không so chuỗi đã format.

### 5.1. Không dùng String.compareTo cho timestamp

Chuỗi:

```text
2026-12-10T17:00:00+07:00
2026-12-10T11:00:00Z
```

so lexicographically có thể đưa ra thứ tự khác so với timeline (17:00+07 là 10:00Z, trước 11:00Z). Parse, normalize và so typed instants. Nếu cần giữ raw format cho audit, lưu **rawTimestampText** riêng với **parsedInstant** và **parsePolicyVersion**.

## 6. Cửa sổ nửa mở [start,end): tránh đếm kép

Dùng:

\[
\mathrm{inWindow}(t) =
(t \ge startInclusive)\ \land\ (t < endExclusive).
\]

Java:

```java
static boolean inWindow(
    Instant t, Instant start, Instant end
) {
    return t != null
        && !t.isBefore(start)
        && t.isBefore(end);
}
```

Với window `[10:00,10:10)`:

| Thời điểm | Có trong window? |
|---|---|
| 09:59:59.999999999 | Không |
| **10:00:00** | **Có** |
| 10:05:00 | Có |
| 10:09:59.999999999 | Có |
| **10:10:00** | **Không** |
| 10:10:00.000000001 | Không |

E008 nằm **đúng `endExclusive`** nên bị loại. Nếu window kế tiếp bắt đầu tại 10:10Z, E008 thuộc **window tiếp theo**, không được tính vào cả hai.

### 6.1. Sai lầm inclusive cả hai đầu

`t >= start && t <= end` khiến một event ở điểm chạm hai windows được đếm hai lần. Chỉ dùng closed interval nếu business contract thật sự định nghĩa như vậy và các windows không chồng nhau, đồng thời kiểm duplicate exposure.

### 6.2. Không tự truncate giây/nano

Một event tại `10:09:59.999999999Z` nằm trong window. Nếu truncate đến phút rồi so `10:10` có thể đổi kết quả. Định nghĩa precision chung và chỉ làm tròn/truncate khi contract quy định. Với audit, giữ **raw precision**.

## 7. Duration cho elapsed time; Period cho lịch

`Duration` đo thời lượng trên timeline:

```java
Instant event = Instant.parse(
    "2026-12-10T10:04:00Z"
);
Instant received = Instant.parse(
    "2026-12-10T10:17:00Z"
);

Duration lag = Duration.between(
    event,received
); // PT13M

boolean overFiveMinutes = lag.compareTo(
    Duration.ofMinutes(5)
) > 0; // true
```

Ngược lại, `Period.ofDays(1)` mang nghĩa **một ngày lịch**. Với `ZonedDateTime` quanh DST, một ngày lịch có thể là 23 hoặc 25 giờ thực. `Duration.ofDays(1)` luôn là **86.400 giây**, không phải “tới cùng giờ địa phương ngày sau” trong mọi zone.

### 7.1. Ranh giới độ trễ

Nếu policy cho phép latency **tối đa 5 phút**, ta dùng `lag <= 5m` là PASS. Nếu chỉ cho phép negative skew **tối đa 30 giây**, ta dùng `lag >= -30s` là PASS.

```java
Duration minAllowed = Duration.ofSeconds(30).negated();
Duration maxAllowed = Duration.ofMinutes(5);

boolean within = lag.compareTo(minAllowed) >= 0
              && lag.compareTo(maxAllowed) <= 0;
```

Những điểm **bằng ngưỡng** là hợp lệ theo contract bài này. Policy thực tế có thể chọn strict inequalities nhưng phải version và test boundary.

## 8. Parse timestamp bắt buộc phải rõ định dạng và offset

### 8.1. Dùng ISO-8601 có Z/offset

```java
Instant eventAt = Instant.parse(
    "2026-12-10T10:03:00Z"
);

OffsetDateTime withOffset =
    OffsetDateTime.parse(
        "2026-12-10T17:03:00+07:00"
    );

Instant equivalent = withOffset.toInstant();
```

Nếu input ghi `2026-12-10 17:03:00` mà không offset/zone, **không thể biết đó là 17:03 UTC hay Asia/Ho_Chi_Minh**. Không làm:

```java
// SAI nếu nguồn thực sự dùng giờ Việt Nam:
LocalDateTime.parse(
    sourceText,
    DateTimeFormatter.ofPattern(
        "uuuu-MM-dd HH:mm:ss"
    )
).toInstant(ZoneOffset.UTC);
```

trừ khi contract ghi rõ local timestamp thực ra là UTC. Phải pin `sourceTimezone` và resolve theo quy tắc business.

### 8.2. Strict parsing để chặn ngày không tồn tại

```java
DateTimeFormatter strictDate =
    DateTimeFormatter.ofPattern(
        "uuuu-MM-dd"
    ).withResolverStyle(ResolverStyle.STRICT);

LocalDate date = LocalDate.parse(
    "2026-12-10",strictDate
);

// LocalDate.parse("2026-02-29",strictDate)
// → DateTimeParseException; 2026 không là năm nhuận.
```

Đối với ISO-8601 timestamp đầy đủ, dùng parser tương ứng (`Instant.parse` hoặc `OffsetDateTime.parse`). Không bắt `DateTimeParseException` rồi âm thầm thay bằng `Instant.now()`, vì sẽ biến **lỗi nguồn** thành thời gian hiện tại.

### 8.3. ParseResult thay cho exception bị nuốt

```java
record TimeParseResult(
    Instant value,
    String errorCode,
    String rawValueRef
) {}

static TimeParseResult parseUtc(
    String text,String evidenceRef
) {
    if (text == null || text.isBlank()) {
        return new TimeParseResult(
            null,"MISSING_EVENT_TIME",evidenceRef
        );
    }
    try {
        return new TimeParseResult(
            Instant.parse(text),null,evidenceRef
        );
    } catch (DateTimeParseException ex) {
        return new TimeParseResult(
            null,"INVALID_EVENT_TIME_FORMAT",evidenceRef
        );
    }
}
```

Trong production, `rawValueRef` trỏ evidence có ACL, **không log toàn bộ payload nhạy cảm**. Nếu parser đã fail, rule liên quan không được gọi PASS; giữ reason cụ thể để nguồn sửa.

## 9. OffsetDateTime và ZonedDateTime không hoán đổi

`OffsetDateTime` gắn offset như `+07:00` vào local date-time; `ZonedDateTime` gắn `ZoneId` có lịch sử/quy tắc offset theo ngày.

```java
ZoneId vietnam = ZoneId.of(
    "Asia/Ho_Chi_Minh"
);

Instant instant = Instant.parse(
    "2026-12-10T10:00:00Z"
);

ZonedDateTime local =
    instant.atZone(vietnam);

// 2026-12-10T17:00+07:00[Asia/Ho_Chi_Minh]
```

Một hệ thống có khách hàng ở `America/New_York` không được dùng cố định `-05:00` cho mọi ngày, vì offset tại mùa hè có thể khác. Chọn `ZoneId` cho lịch kinh doanh cần DST, rồi đổi deadline ra `Instant` trước khi so.

### 9.1. So Instant, lưu zone cho hợp đồng

Hệ thống có thể lưu:

```text
source_timestamp_text
parsed_instant_utc
declared_zone_id
resolved_offset
tzdb_version / evaluator_build
parse_policy_version
```

Tùy mức yêu cầu tái lập, cần pin tzdb build/config. Java tzdb có thể được cập nhật khi chính phủ đổi luật giờ; một deadline tính lại với bản tzdb mới có thể khác. Dù timeline Instant đã lưu bất biến, **diễn giải lịch tương lai** đôi khi phải version.

## 10. DST gap: giờ địa phương không tồn tại

Tại nhiều vùng có DST, đồng hồ nhảy tiến một giờ. Ví dụ với `America/New_York` trong năm 2026, ngày chuyển sang daylight time là **08/03/2026**: local time `02:30` thuộc **gap**.

```java
ZoneId ny = ZoneId.of(
    "America/New_York"
);
LocalDateTime missingLocal =
    LocalDateTime.of(
        2026,3,8,2,30
    );

List<ZoneOffset> offsets =
    ny.getRules().getValidOffsets(missingLocal);

// offsets.size() == 0: local time không tồn tại.
```

Nếu dùng `missingLocal.atZone(ny)`, Java có hành vi điều chỉnh gap theo quy tắc, **không nhất thiết ném lỗi**. Với lịch nguồn “phải phát lúc 02:30”, tự đẩy tới 03:30 có thể sai SLA. Cần policy rõ: **reject**, **shift forward**, hay **use alternative schedule**, ghi `DST_GAP_RESOLUTION`.

### 10.1. Resolve local time nghiêm ngặt

```java
static Instant requireUnambiguous(
    LocalDateTime local,ZoneId zone
) {
    List<ZoneOffset> offsets =
        zone.getRules().getValidOffsets(local);

    if (offsets.size()!=1) {
        throw new IllegalArgumentException(
            offsets.isEmpty()
                ? "DST_GAP_LOCAL_TIME"
                : "DST_OVERLAP_AMBIGUOUS_TIME"
        );
    }
    return local.atOffset(
        offsets.get(0)
    ).toInstant();
}
```

Đây là policy **fail-closed nếu không có đúng một offset**. Đối với hệ thống bắt buộc hỗ trợ local time mơ hồ, phải có **explicit selected offset/fold policy** hoặc timestamp nguồn đã có offset.

## 11. DST overlap: một giờ địa phương có hai Instant

Khi quay về standard time, một đoạn giờ đồng hồ được lặp lại. Ví dụ New York **01/11/2026 lúc 01:30** có thể tương ứng hai offsets:

```java
ZoneId ny = ZoneId.of("America/New_York");

LocalDateTime ambiguous =
    LocalDateTime.of(2026,11,1,1,30);

List<ZoneOffset> offsets =
    ny.getRules().getValidOffsets(ambiguous);

// Hai offset hợp lệ: -04:00 và -05:00.
```

Nếu nguồn chỉ gửi text `2026-11-01 01:30:00`, không thể chọn đúng event Instant **mà không có additional evidence**. Hai sự kiện cách nhau một giờ thực có thể có cùng local clock text.

### 11.1. Đừng áp default offset mà không ghi nhận

`atZone(zone)` có một default resolution cho overlap. Dùng mặc định cho event audit hoặc settlement có thể làm:

- đảo thứ tự events;
- tạo duplicate/missing events ở partition theo giờ;
- đo latency sai ±1 giờ;
- nhận nhầm late event thành on-time.

Nếu source gửi offset riêng (ví dụ `-04:00` hoặc `-05:00`), parse `OffsetDateTime` và đổi `toInstant()`. Nếu không, trả `AMBIGUOUS_LOCAL_TIME` và chuyển tới review/policy, không tự khẳng định đúng.

## 12. Ngày làm việc, giờ địa phương và lịch nguồn

Cutoff `10:15Z` trong fixture là Instant cố định. Nhưng một hợp đồng khác có thể ghi:

> Nguồn giao dữ liệu trước **17:00 giờ địa phương vào mỗi ngày làm việc**.

Lúc đó không thể chỉ dùng:

```java
Instant deadline = previousDeadline.plus(
    Duration.ofDays(1)
);
```

vì “ngày làm việc” là quy tắc **calendar**, loại trừ weekend/holiday và phụ thuộc timezone. Cần **BusinessCalendar** có version:

```text
calendar_id
zone_id
working_weekdays
holidays
special_close_days
local_cutoff_time
DST_resolution_policy
source_schedule_version
```

### 12.1. Ví dụ business calendar với giờ Việt Nam

```java
record BusinessCalendar(
    ZoneId zone,
    Set<DayOfWeek> workingDays,
    Set<LocalDate> holidays,
    LocalTime cutoff
) {
    BusinessCalendar {
        workingDays = Set.copyOf(workingDays);
        holidays = Set.copyOf(holidays);
    }

    boolean isWorkingDay(LocalDate date) {
        return workingDays.contains(
            date.getDayOfWeek()
        ) && !holidays.contains(date);
    }

    Instant cutoffAt(LocalDate day) {
        if (!isWorkingDay(day)) {
            throw new IllegalArgumentException(
                "NOT_A_WORKING_DAY"
            );
        }
        LocalDateTime local = day.atTime(cutoff);
        return requireUnambiguous(
            local,zone
        );
    }
}
```

Ví dụ với `Asia/Ho_Chi_Minh` và cutoff 17:00:

```java
BusinessCalendar cal = new BusinessCalendar(
    ZoneId.of("Asia/Ho_Chi_Minh"),
    Set.of(
        DayOfWeek.MONDAY,DayOfWeek.TUESDAY,
        DayOfWeek.WEDNESDAY,DayOfWeek.THURSDAY,
        DayOfWeek.FRIDAY
    ),
    Set.of(), // fixture không khai báo ngày nghỉ
    LocalTime.of(17,0)
);

Instant cutoff = cal.cutoffAt(
    LocalDate.of(2026,12,10)
);
// 2026-12-10T10:00:00Z
```

**Lịch nghỉ thật phải do source/business owner xác minh**; ví dụ bỏ trống holidays **không** có nghĩa mọi ngày làm việc trong năm đều đúng về vận hành. Nếu source chạy theo ngày tài chính riêng hoặc vùng có DST, cần pin lịch phiên bản và cách resolve local timestamp.

### 12.2. Calendar-day vs 24-hour duration

`zoned.plusDays(1)` biểu diễn cùng giờ **ngày lịch sau** (tùy quy tắc DST); `zoned.plusHours(24)` cộng 24 giờ trên timeline. Quanh DST, hai kết quả có thể khác. Chọn **`Period`/calendar arithmetic** cho lịch, **`Duration`** cho elapsed latency/timeout.

## 13. Vì sao Clock cần được inject?

Cách khó kiểm thử:

```java
static boolean isFuture(Instant eventAt) {
    return eventAt.isAfter(
        Instant.now()
    );
}
```

Nó phụ thuộc máy chạy, timezone/clock môi trường, thời điểm thread được schedule. Test với eventAt gần “bây giờ” sẽ dễ flaky; chạy CI chậm vài trăm mili-giây có thể làm kết quả đổi.

Một phiên bản kiểm được:

```java
static boolean isFuture(
    Instant eventAt,
    Clock clock,
    Duration allowance
) {
    Instant asOf = Instant.now(clock);
    return eventAt.isAfter(
        asOf.plus(allowance)
    );
}
```

Trong production:

```java
Clock prodClock = Clock.systemUTC();
```

Trong test:

```java
Clock testClock = Clock.fixed(
    Instant.parse("2026-12-10T10:20:00Z"),
    ZoneOffset.UTC
);
```

### 13.1. Tốt hơn: chụp as-of một lần

Nếu một evaluation kéo dài 5 phút, mỗi rule gọi `clock.instant()` sẽ có “hiện tại” khác. Để so sánh cùng population:

```java
Instant asOf = clock.instant();

EvaluationContext context = new EvaluationContext(
    sourceSnapshotId,
    window,
    sourceCutoff,
    asOf,
    ...
);
```

Truyền `context.asOf()` cho **tất cả** rules. Một run mới có thể dùng as-of mới nhưng cần **run/revision identity mới**, không ghi đè kết quả lần trước.

## 14. Clock.fixed, Clock.offset, Clock.tick, Clock.systemUTC

| Clock | Vai trò | Rủi ro/cần chú ý |
|---|---|---|
| `Clock.systemUTC()` | Clock mặc định trong production | Có thể chịu chỉnh đồng hồ hệ thống; không thay NTP monitoring |
| `Clock.fixed(instant,zone)` | Chốt chính xác “now” cho unit test | Không tự tiến khi code chạy |
| `Clock.offset(base,duration)` | Thử tương lai/quá khứ có chủ đích | Chỉ dịch kết quả base, không thay event evidence |
| `Clock.tick(base,duration)` | Lấy clock theo độ phân giải đã chọn | Có thể truncate/thay ranh giới, tránh dùng cho critical timestamps |
| Custom `Clock` | Test clock tiến được theo kịch bản | Cần thread-safety và kiểm invariants |

### 14.1. Test ranh giới bằng fixed clock

```java
Clock now = Clock.fixed(
    Instant.parse("2026-12-10T10:20:00Z"),
    ZoneOffset.UTC
);
Instant asOf = now.instant();
Duration allowedFuture = Duration.ofSeconds(60);

boolean onBoundary = !Instant.parse(
    "2026-12-10T10:21:00Z"
).isAfter(asOf.plus(allowedFuture)); // true

boolean tooFuture = Instant.parse(
    "2026-12-10T10:21:00.000000001Z"
).isAfter(asOf.plus(allowedFuture)); // true
```

Không cần `Thread.sleep` để chờ tới ranh giới; tạo clock cố định đúng tại điểm cần test.

### 14.2. Test as-of khác bằng offset

```java
Clock base = Clock.fixed(
    Instant.parse("2026-12-10T10:20:00Z"),
    ZoneOffset.UTC
);
Clock plusFiveMinutes = Clock.offset(
    base,Duration.ofMinutes(5)
);

Instant now1 = base.instant();          // 10:20Z
Instant now2 = plusFiveMinutes.instant(); // 10:25Z
```

E005 có eventAt 10:23Z: so với as-of 10:20 và tolerance 60s là **future**, còn so với as-of 10:25 thì **không còn future**. Nhưng E005 vẫn ngoài business window `[10:00,10:10)`; hơn nữa **không được sửa observation lịch sử tại as-of10:20** chỉ vì kiểm lại sau 5 phút.

### 14.3. MutableClock khi nào mới cần?

Một test có luồng nhiều bước (trước cutoff, đúng cutoff, sau cutoff) có thể dùng custom mutable clock, nhưng nó cần:

- `Instant` state được cập nhật thread-safe, ví dụ `AtomicReference<Instant>`;
- `withZone` giữ đúng semantics;
- `getZone`, `instant` triển khai nhất quán;
- không cho test khác share mutable clock song song vô ý;
- không nhầm clock “tiến lên” với tăng source watermark/manifest finality.

Đối với phần lớn unit tests, **tạo vài `Clock.fixed` khác nhau đơn giản và an toàn hơn**.

## 15. Không dùng System.nanoTime làm event timestamp

`System.nanoTime()` phục vụ **đo elapsed duration nội bộ của tiến trình**, không có điểm gốc UTC ổn định; không serialize nó thành `eventAt`. Ví dụ:

```java
long started = System.nanoTime();
try {
    runQualityEvaluation();
} finally {
    long elapsed = System.nanoTime()-started;
    System.out.println(
        "elapsedNanos="+elapsed
    );
}
```

Đo timeout/runtime nội bộ nên ưu tiên monotonic measurement nếu có, nhưng **deadline/receivedAt/source timeline** cần clock có nguồn thời gian chuẩn và provenance. `Instant.now()` dựa wall clock có thể bị điều chỉnh; không dùng hiệu hai wall-clock timestamps như một phép đo monotonic performance nghiêm ngặt nếu host có clock adjustments.

## 16. Phân biệt event-time quality và received-time quality

Một dữ liệu có `eventAt` hợp lệ trong window nhưng `receivedAt` quá cutoff; một dữ liệu khác có `receivedAt` đúng hạn nhưng `eventAt` sai.

Fixture:

- **E009**: eventAt 10:04Z hợp lệ; receivedAt 10:17Z muộn hơn cutoff 10:15Z và lag13min.
- **E005**: receivedAt 10:12Z, trước cutoff; nhưng eventAt 10:23Z ngoài window và future so với as-of10:20Z.
- **E010**: eventAt 10:05Z trong window; receivedAt10:01Z, lag -4min, vượt tolerance skew30s.
- **E006**: receivedAt10:12Z hợp lệ, nhưng eventAt thiếu; không thể tính lag thực.

**Một cờ `receivedAt<=cutoff` không đủ.** Cần ít nhất event presence, event-time window membership, future sanity, received cutoff và latency/skew (có điều kiện áp dụng).

### 16.1. Latency âm có thể có nhiều nguyên nhân

- Producer/receiver clock skew.
- Timezone parse sai (gắn UTC cho local).
- Timestamp là “scheduledAt” chứ không phải eventAt.
- Out-of-order event generation hoặc batch replay.
- Máy phát sinh timestamp lấy nguồn clock khác.
- Contract đổi ngữ nghĩa trường mà chưa đổi schema.

Không tự đổi `lag<0` thành 0 để dashboard đẹp. Ghi **negative-lag/skew metric**, giữ raw timestamp và source timezone, phối hợp với producer/NTP owner điều tra.

## 17. Bộ quy tắc thời gian có tính phụ thuộc

Bài định nghĩa **năm rules** chạy trên mỗi observed event:

| Rule ID | PASS | FAIL | NOT_APPLICABLE |
|---|---|---|---|
| `event_time.present` | `eventAt!=null` | E006 | Không có N/A |
| `event_time.in_window` | `start<=eventAt<end` | E005,E007,E008 | E006 vì chưa có eventAt |
| `event_time.not_future` | `eventAt<=asOf+60s` | E005 | E006 |
| `receipt.before_cutoff` | `receivedAt<=cutoff` | E009 | Không có N/A khi receivedAt bắt buộc |
| `receipt.lag_within_range` | `-30s<=lag<=5min` | E009,E010 | E005–E008 vì time thiếu/ngoài window |

**Thứ tự phụ thuộc:** Rule lag chỉ **áp dụng khi eventAt nằm trong business window**. Không tạo thêm một “skew FAIL” cho E005 khi timestamp nguồn đã ngoài scope; nguyên nhân có sẵn là `EVENT_OUTSIDE_WINDOW` và `FUTURE_EVENT_TIME`. Các hệ thống khác có thể đo anomaly skew riêng trên mọi timestamp không-null, nhưng phải **ghi metric/rule riêng** và không nhầm với conditional lag rule của bài.

### 17.1. Truth matrix trên fixture

| Event | Present | In window | Not future | Before cutoff | Lag range | Decision |
|---|---|---|---|---|---|---|
| E001 | PASS | PASS | PASS | PASS | PASS | ACCEPTED |
| E002 | PASS | PASS | PASS | PASS | PASS | ACCEPTED |
| E003 | PASS | PASS | PASS | PASS | PASS | ACCEPTED |
| E004 | PASS | PASS | PASS | PASS | PASS | ACCEPTED |
| E005 | PASS | **FAIL** | **FAIL** | PASS | N/A | QUARANTINED |
| E006 | **FAIL** | N/A | N/A | PASS | N/A | QUARANTINED |
| E007 | PASS | **FAIL** | PASS | PASS | N/A | QUARANTINED |
| E008 | PASS | **FAIL** | PASS | PASS | N/A | QUARANTINED |
| E009 | PASS | PASS | PASS | **FAIL** | **FAIL** | QUARANTINED |
| E010 | PASS | PASS | PASS | PASS | **FAIL** | QUARANTINED |

Tổng:

```text
rule observations = 10 x 5 = 50
PASS              = 36
FAIL              = 8
NOT_APPLICABLE    = 6
UNKNOWN           = 0
ERROR             = 0

unique accepted events     = 4
unique quarantined events  = 6
rule violation occurrences = 8
```

### 17.2. N/A không có nghĩa PASS

`receipt.lag_within_range` trả N/A cho E006 vì không có eventAt. Điều đó không hợp thức hóa E006: `event_time.present` đã FAIL. Tương tự E005 có lag N/A nhưng **hai rules khác FAIL**. Nếu policy yêu cầu tính latency ngay cả trên outside-window data, phải tạo rule và denominator **khác** để vẫn giữ diễn giải rõ.

## 18. Phân biệt UNKNOWN, ERROR, NOT_APPLICABLE và FAIL

Một thiết kế thời gian đáng tin:

```text
PASS:
  enough trusted evidence → condition holds

FAIL:
  enough trusted evidence → condition violated

NOT_APPLICABLE:
  known predicate says the rule does not apply

UNKNOWN:
  applicability/semantics not provable
  (e.g. source timezone undocumented)

ERROR:
  evaluator/connector/parse process fails;
  trusted measurement cannot complete
```

Ví dụ:

- Event time SQL/Java NULL trong trường **bắt buộc** → `FAIL/MISSING_EVENT_TIME`.
- Source gửi local datetime không có zone nhưng contract bắt buộc zone → `UNKNOWN_TIMEZONE` hoặc parse contract violation theo policy, **không tự UTC**.
- Rule calendar cần holiday table phiên bản v3 nhưng reference chưa tải → `UNKNOWN/ERROR` kèm missing reference evidence.
- Latency rule bị chứng minh không áp dụng vì event time ngoài business window → `NOT_APPLICABLE`; **không** xem là PASS.
- Parsing ném `DateTimeParseException` → báo parse error, giữ raw evidence; **không thay bằng now**.
- Collector không chạy → `MISSING_MEASUREMENT`, không phải 0 bad events.

`MeasurementStatus.FINAL` khác `Outcome.PASS`. Có thể có **measurement FINAL, outcome FAIL** — đã hoàn tất kiểm và chứng minh dữ liệu có vấn đề.

## 19. EvaluationContext cho một lần kiểm thời gian

Ngữ cảnh tối thiểu:

```text
run_id
source_snapshot_id
tenant_id,source_system
event_window [startInclusive,endExclusive)
source_cutoff
evaluation_as_of
source_manifest_id and verified/closed state
source_schedule_version
rule_set_version
timestamp_parse_policy_version
timezone/tzdb policy version
reference_calendar_version
latency_future_skew thresholds
evaluator_build/code revision
evidence_ref and owner
consumer_policy_version
```

**Không lấy `now` lại trong từng rule.** Dùng một `asOf` được chụp từ `Clock` khi tạo context; kết quả có thể tái lập với cùng input/versions.

### 19.1. Clock được truyền lúc tạo context

```java
record EvaluationContext(
    String runId,
    Instant asOf,
    Instant sourceCutoff,
    ZoneId sourceZone,
    String ruleVersion
) {}

static EvaluationContext openRun(
    Clock clock, String runId
) {
    return new EvaluationContext(
        runId,
        clock.instant(),
        Instant.parse("2026-12-10T10:15:00Z"),
        ZoneId.of("Asia/Ho_Chi_Minh"),
        "time-rules-v1"
    );
}
```

Đoạn là sketch; chương trình hoàn chỉnh bên dưới chứa business window, thresholds, manifest và preconditions. Trong production nên lưu **context manifest bất biến** và hash/evaluator build để replay.

## 20. Lược đồ kết quả có thể kiểm toán

Một per-event result:

```text
run_id
source_snapshot_id
tenant/source/event_id
rule_id,rule_version
event_window,cutoff,as_of
measurement_status
outcome
reason_code
observed_value_type and unit (if allowed)
evidence_ref/digest
evaluated_at
```

Ví dụ event E009:

```json
{
  "schema_version": "dq.time.result.v1",
  "run_id": "dq-time-W0-v1",
  "source_snapshot_id": "source-W0-v1",
  "event_id": "E009",
  "rule_id": "receipt.before_cutoff",
  "rule_version": "time-rules-v1",
  "as_of": "2026-12-10T10:20:00Z",
  "cutoff": "2026-12-10T10:15:00Z",
  "measurement_status": "FINAL",
  "outcome": "FAIL",
  "reason_code": "LATE_RECEIPT",
  "evidence_ref": "restricted://demo/time/E009"
}
```

Đây là JSON minh họa; evidence URI không tồn tại. Đừng đưa raw PII vào error messages. Nếu có nhiều quy tắc FAIL trên E009, lưu **hai CheckResult** và một **RowDecision** thay vì gộp thô thành một flag `invalid=true`.

## 21. Java 17: chương trình đầy đủ với Clock.fixed và năm rules

Đoạn này được thiết kế thành **một file độc lập** `TemporalQualityDemo.java`, dùng chỉ JDK 17; không cần thêm dependencies hay database. Fixture dùng `Clock.fixed`, tạo typed results, rollup, source completeness, row decisions, accepted-only facts và consumer gate. Tên và số liệu thống nhất với các bảng trong bài.

Các thành phần:

- `TimeWindow` với boundary nửa mở.
- `TimePolicy` với lag tối thiểu/tối đa và allowance tương lai.
- `SourceManifest` giữ expected unique counts độc lập.
- `EvaluationContext` với as-of được chụp từ injected `Clock`.
- `TemporalEvent` có `eventAt` nullable, `receivedAt` bắt buộc.
- `CheckResult` với outcome/status/reason/evidence.
- `RowDecision`/`SourceMetric`/`Fact`/`ConsumerGate`.
- Bốn accepted facts cộng **10.000 VND**, nhưng Finance vẫn `BLOCK`.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.zone.ZoneRules;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class TemporalQualityDemo {

    enum Rule {
        EVENT_PRESENT,
        EVENT_IN_WINDOW,
        EVENT_NOT_FUTURE,
        RECEIVED_BEFORE_CUTOFF,
        LAG_WITHIN_RANGE
    }

    enum Outcome {
        PASS, FAIL, NOT_APPLICABLE,
        UNKNOWN, ERROR
    }

    enum MeasurementStatus {
        FINAL, PROVISIONAL,
        MISSING_MEASUREMENT,
        UNTRUSTED_EVIDENCE
    }

    enum Disposition {
        ACCEPTED, QUARANTINED, PENDING
    }

    enum Readiness {
        READY, BLOCK, UNKNOWN
    }

    record TimeWindow(
        Instant startInclusive,
        Instant endExclusive
    ) {
        TimeWindow {
            Objects.requireNonNull(startInclusive);
            Objects.requireNonNull(endExclusive);
            if (!startInclusive.isBefore(endExclusive)) {
                throw new IllegalArgumentException(
                    "INVALID_WINDOW"
                );
            }
        }

        boolean contains(Instant eventAt) {
            return eventAt != null
                && !eventAt.isBefore(startInclusive)
                && eventAt.isBefore(endExclusive);
        }
    }

    record TimePolicy(
        Duration maxPositiveLag,
        Duration earlySkewTolerance,
        Duration futureAllowance
    ) {
        TimePolicy {
            Objects.requireNonNull(maxPositiveLag);
            Objects.requireNonNull(earlySkewTolerance);
            Objects.requireNonNull(futureAllowance);
            if (maxPositiveLag.isNegative()
                || earlySkewTolerance.isNegative()
                || futureAllowance.isNegative()) {
                throw new IllegalArgumentException(
                    "NEGATIVE_POLICY_TOLERANCE"
                );
            }
        }

        Duration minimumAllowedLag() {
            return earlySkewTolerance.negated();
        }

        boolean lagWithin(Instant eventAt,
                          Instant receivedAt) {
            Duration lag = Duration.between(
                eventAt,receivedAt
            );
            return lag.compareTo(minimumAllowedLag())>=0
                && lag.compareTo(maxPositiveLag)<=0;
        }
    }

    record SourceManifest(
        String manifestRef,
        Map<String,Integer> expectedByPartition,
        boolean closed,
        boolean verified
    ) {
        SourceManifest {
            requireText(manifestRef,"manifestRef");
            expectedByPartition =
                Map.copyOf(expectedByPartition);

            for (var entry :
                expectedByPartition.entrySet()) {
                requireText(entry.getKey(),"partition ID");
                if (entry.getValue()<0) {
                    throw new IllegalArgumentException(
                        "NEGATIVE_EXPECTED_COUNT"
                    );
                }
            }
        }

        long expectedUnique() {
            return expectedByPartition.values()
                .stream()
                .mapToLong(Integer::longValue)
                .sum();
        }
    }

    record EvaluationContext(
        String runId,
        String sourceSnapshotId,
        String tenantId,
        String sourceSystem,
        TimeWindow window,
        Instant sourceCutoff,
        Instant asOf,
        ZoneId sourceZone,
        String sourceScheduleVersion,
        String timestampPolicyVersion,
        String ruleSetVersion,
        SourceManifest manifest,
        TimePolicy policy
    ) {
        EvaluationContext {
            requireText(runId,"runId");
            requireText(
                sourceSnapshotId,"sourceSnapshotId"
            );
            requireText(tenantId,"tenantId");
            requireText(sourceSystem,"sourceSystem");
            requireText(
                sourceScheduleVersion,
                "sourceScheduleVersion"
            );
            requireText(
                timestampPolicyVersion,
                "timestampPolicyVersion"
            );
            requireText(ruleSetVersion,"ruleSetVersion");

            Objects.requireNonNull(window);
            Objects.requireNonNull(sourceCutoff);
            Objects.requireNonNull(asOf);
            Objects.requireNonNull(sourceZone);
            Objects.requireNonNull(manifest);
            Objects.requireNonNull(policy);

            if (sourceCutoff.isBefore(
                    window.endExclusive())
                || asOf.isBefore(sourceCutoff)) {
                throw new IllegalArgumentException(
                    "INVALID_SOURCE_TIMELINE"
                );
            }
        }
    }

    record TemporalEvent(
        String eventId,
        String tenantId,
        String sourceSystem,
        String partitionId,
        Instant eventAt,
        Instant receivedAt,
        String businessKey,
        long amountMinor,
        String currencyCode
    ) {
        TemporalEvent {
            requireText(eventId,"eventId");
            requireText(tenantId,"tenantId");
            requireText(sourceSystem,"sourceSystem");
            requireText(partitionId,"partitionId");
            requireText(businessKey,"businessKey");
            requireText(currencyCode,"currencyCode");
            Objects.requireNonNull(receivedAt);
        }
    }

    record CheckResult(
        String runId,
        String sourceSnapshotId,
        String eventId,
        Rule rule,
        Outcome outcome,
        MeasurementStatus measurementStatus,
        String reasonCode,
        String evidenceRef,
        Instant evaluatedAsOf
    ) {
        CheckResult {
            requireText(runId,"result run");
            requireText(
                sourceSnapshotId,"result snapshot"
            );
            requireText(eventId,"result event");
            Objects.requireNonNull(rule);
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(measurementStatus);
            Objects.requireNonNull(evaluatedAsOf);
            requireText(evidenceRef,"evidenceRef");

            if (outcome==Outcome.PASS
                && measurementStatus
                   !=MeasurementStatus.FINAL) {
                throw new IllegalArgumentException(
                    "PASS_WITH_NONFINAL_MEASUREMENT"
                );
            }
            if ((outcome==Outcome.FAIL
                || outcome==Outcome.UNKNOWN
                || outcome==Outcome.ERROR)
                && (reasonCode==null
                    || reasonCode.isBlank())) {
                throw new IllegalArgumentException(
                    "MISSING_REASON_FOR_NONPASS"
                );
            }
        }
    }

    record RuleCount(
        long pass,
        long fail,
        long notApplicable,
        long unknown,
        long error
    ) {
        long total() {
            return pass+fail+notApplicable+unknown+error;
        }
    }

    record SourceMetric(
        long expectedUnique,
        long observedAsOf,
        long observedByCutoff,
        Map<String,Long> observedByPartition,
        Map<String,Long> onTimeByPartition,
        MeasurementStatus measurementStatus,
        Outcome outcome,
        String reasonCode
    ) {
        SourceMetric {
            observedByPartition =
                Map.copyOf(observedByPartition);
            onTimeByPartition =
                Map.copyOf(onTimeByPartition);
        }
    }

    record RowDecision(
        String eventId,
        Disposition disposition,
        List<String> reasons
    ) {
        RowDecision {
            reasons=List.copyOf(reasons);
        }
    }

    record Fact(
        String sourceSnapshotId,
        String eventId,
        Instant eventAt,
        long amountMinor,
        String currencyCode
    ) {}

    record Parity(
        boolean exact,
        List<String> differences,
        long acceptedAmountMinor
    ) {
        Parity {
            differences=List.copyOf(differences);
        }
    }

    record ConsumerGate(
        Readiness readiness,
        List<String> reasons
    ) {
        ConsumerGate {
            reasons=List.copyOf(reasons);
        }
    }

    static void requireText(String value,String label) {
        if (value==null || value.isBlank()) {
            throw new IllegalArgumentException(
                "MISSING_"+label
            );
        }
    }

    static void check(boolean ok,String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static Instant t(String utc) {
        return Instant.parse(
            "2026-12-10T"+utc+"Z"
        );
    }

    static EvaluationContext context(Clock clock,
                                     String runId) {
        return new EvaluationContext(
            runId,
            "source-W0-v1",
            "T1","ORDER_API",
            new TimeWindow(
                t("10:00:00"),t("10:10:00")
            ),
            t("10:15:00"),
            clock.instant(),
            ZoneId.of("Asia/Ho_Chi_Minh"),
            "order-api-schedule-v1",
            "ISO_OFFSET_DATETIME_v1",
            "time-rules-v1",
            new SourceManifest(
                "manifest-W0-v1",
                Map.of("P0",6,"P1",6),
                true,true
            ),
            new TimePolicy(
                Duration.ofMinutes(5),
                Duration.ofSeconds(30),
                Duration.ofSeconds(60)
            )
        );
    }

    static List<TemporalEvent> fixture() {
        List<TemporalEvent> data =
            new ArrayList<>();
        String[] eventTimes = {
            "10:00:00","10:01:00",
            "10:03:00","10:08:00",
            "10:23:00",null,
            "09:59:00","10:10:00",
            "10:04:00","10:05:00"
        };
        String[] arrivalTimes = {
            "10:00:30","10:02:10",
            "10:03:15","10:09:00",
            "10:12:00","10:12:00",
            "10:12:00","10:12:00",
            "10:17:00","10:01:00"
        };

        for (int i=0;i<10;i++) {
            int n=i+1;
            String id=String.format(
                java.util.Locale.ROOT,"E%03d",n
            );
            String business=String.format(
                java.util.Locale.ROOT,"O%03d",n
            );
            data.add(new TemporalEvent(
                id,"T1","ORDER_API",
                n<=6?"P0":"P1",
                eventTimes[i]==null
                    ? null:t(eventTimes[i]),
                t(arrivalTimes[i]),
                business,n*1000L,"VND"
            ));
        }
        return List.copyOf(data);
    }

    static void validateInput(
        EvaluationContext ctx,
        List<TemporalEvent> events
    ) {
        Set<String> identities=new HashSet<>();
        for (TemporalEvent e : events) {
            check(ctx.tenantId().equals(e.tenantId())
                && ctx.sourceSystem().equals(
                    e.sourceSystem()),
                "CONTEXT_NAMESPACE_MISMATCH");
            check(identities.add(e.eventId()),
                "DUPLICATE_SOURCE_EVENT_ID");
            check(!e.receivedAt().isAfter(ctx.asOf()),
                "RECEIPT_AFTER_EVALUATION_AS_OF");
        }
    }

    static CheckResult result(
        EvaluationContext ctx,
        TemporalEvent e,Rule rule,
        Outcome outcome,String reason
    ) {
        return new CheckResult(
            ctx.runId(),ctx.sourceSnapshotId(),
            e.eventId(),rule,outcome,
            MeasurementStatus.FINAL,reason,
            "restricted://demo/time/"+e.eventId(),
            ctx.asOf()
        );
    }

    static List<CheckResult> evaluate(
        EvaluationContext ctx,
        List<TemporalEvent> events
    ) {
        validateInput(ctx,events);
        List<CheckResult> results =
            new ArrayList<>();

        for (TemporalEvent e : events) {
            Instant eventAt=e.eventAt();
            boolean present=eventAt!=null;

            // Rule 1: timestamp required.
            results.add(result(
                ctx,e,Rule.EVENT_PRESENT,
                present?Outcome.PASS:Outcome.FAIL,
                present?null:"MISSING_EVENT_TIME"
            ));

            // Rule 2: half-open source event window.
            if (!present) {
                results.add(result(
                    ctx,e,Rule.EVENT_IN_WINDOW,
                    Outcome.NOT_APPLICABLE,null
                ));
            } else {
                boolean inside =
                    ctx.window().contains(eventAt);
                results.add(result(
                    ctx,e,Rule.EVENT_IN_WINDOW,
                    inside?Outcome.PASS:Outcome.FAIL,
                    inside?null:"EVENT_OUTSIDE_WINDOW"
                ));
            }

            // Rule 3: future tolerance from injected
            // evaluation as-of, not Instant.now().
            if (!present) {
                results.add(result(
                    ctx,e,Rule.EVENT_NOT_FUTURE,
                    Outcome.NOT_APPLICABLE,null
                ));
            } else {
                boolean notFuture = !eventAt.isAfter(
                    ctx.asOf().plus(
                        ctx.policy().futureAllowance()
                    )
                );
                results.add(result(
                    ctx,e,Rule.EVENT_NOT_FUTURE,
                    notFuture?Outcome.PASS:Outcome.FAIL,
                    notFuture?null:"FUTURE_EVENT_TIME"
                ));
            }

            // Rule 4: on-time receipt through cutoff.
            boolean onTime = !e.receivedAt().isAfter(
                ctx.sourceCutoff()
            );
            results.add(result(
                ctx,e,Rule.RECEIVED_BEFORE_CUTOFF,
                onTime?Outcome.PASS:Outcome.FAIL,
                onTime?null:"LATE_RECEIPT"
            ));

            // Rule 5: latency only for valid-window
            // event times. Do not double-count skew
            // for a fundamentally invalid timestamp.
            if (!ctx.window().contains(eventAt)) {
                results.add(result(
                    ctx,e,Rule.LAG_WITHIN_RANGE,
                    Outcome.NOT_APPLICABLE,null
                ));
            } else {
                Duration lag=Duration.between(
                    eventAt,e.receivedAt()
                );
                boolean valid = lag.compareTo(
                    ctx.policy().minimumAllowedLag()
                )>=0 && lag.compareTo(
                    ctx.policy().maxPositiveLag()
                )<=0;

                String reason = null;
                if (!valid) {
                    reason=lag.isNegative()
                        ? "NEGATIVE_CLOCK_SKEW"
                        : "EVENT_LATENCY_TOO_HIGH";
                }
                results.add(result(
                    ctx,e,Rule.LAG_WITHIN_RANGE,
                    valid?Outcome.PASS:Outcome.FAIL,
                    reason
                ));
            }
        }

        return List.copyOf(results);
    }

    static Map<Rule,RuleCount> rollup(
        List<CheckResult> results
    ) {
        Map<Rule,RuleCount> counts =
            new EnumMap<>(Rule.class);

        for (Rule rule : Rule.values()) {
            long pass=0,fail=0,na=0,unknown=0,error=0;
            for (CheckResult result : results) {
                if (result.rule()!=rule) continue;
                switch(result.outcome()) {
                    case PASS -> pass++;
                    case FAIL -> fail++;
                    case NOT_APPLICABLE -> na++;
                    case UNKNOWN -> unknown++;
                    case ERROR -> error++;
                }
            }
            counts.put(
                rule,new RuleCount(
                    pass,fail,na,unknown,error
                )
            );
        }
        return Map.copyOf(counts);
    }

    static SourceMetric sourceMetric(
        EvaluationContext ctx,
        List<TemporalEvent> events
    ) {
        Map<String,Long> asOfByPart =
            new HashMap<>();
        Map<String,Long> cutoffByPart =
            new HashMap<>();

        for (TemporalEvent e : events) {
            if (!e.receivedAt().isAfter(ctx.asOf())) {
                asOfByPart.merge(
                    e.partitionId(),1L,Long::sum
                );
            }
            if (!e.receivedAt().isAfter(
                    ctx.sourceCutoff())) {
                cutoffByPart.merge(
                    e.partitionId(),1L,Long::sum
                );
            }
        }

        long expected=ctx.manifest().expectedUnique();
        long observed=asOfByPart.values().stream()
            .mapToLong(Long::longValue).sum();
        long onTime=cutoffByPart.values().stream()
            .mapToLong(Long::longValue).sum();

        if (!ctx.manifest().closed()
            || !ctx.manifest().verified()) {
            return new SourceMetric(
                expected,observed,onTime,
                asOfByPart,cutoffByPart,
                MeasurementStatus.UNTRUSTED_EVIDENCE,
                Outcome.UNKNOWN,
                "UNVERIFIED_SOURCE_MANIFEST"
            );
        }

        if (expected==0) {
            return new SourceMetric(
                0,observed,onTime,
                asOfByPart,cutoffByPart,
                MeasurementStatus.FINAL,
                observed==0
                    ? Outcome.NOT_APPLICABLE
                    : Outcome.FAIL,
                observed==0
                    ? "EMPTY_VALID_REQUIRES_POLICY"
                    : "UNEXPECTED_SOURCE_EVENT"
            );
        }

        boolean unexpected=asOfByPart.keySet()
            .stream().anyMatch(
                part -> !ctx.manifest()
                    .expectedByPartition()
                    .containsKey(part)
            );

        boolean eventualMatched=
            ctx.manifest().expectedByPartition()
                .entrySet().stream().allMatch(
                    entry -> asOfByPart.getOrDefault(
                        entry.getKey(),0L
                    )==entry.getValue()
                );

        boolean cutoffMatched=
            ctx.manifest().expectedByPartition()
                .entrySet().stream().allMatch(
                    entry -> cutoffByPart.getOrDefault(
                        entry.getKey(),0L
                    )==entry.getValue()
                );

        boolean pass=!unexpected
            && observed==expected
            && onTime==expected
            && eventualMatched
            && cutoffMatched;

        return new SourceMetric(
            expected,observed,onTime,
            asOfByPart,cutoffByPart,
            MeasurementStatus.FINAL,
            pass?Outcome.PASS:Outcome.FAIL,
            pass?null:"SOURCE_TIME_COVERAGE_GAP"
        );
    }

    static List<RowDecision> decide(
        EvaluationContext ctx,
        List<TemporalEvent> events,
        List<CheckResult> results
    ) {
        Map<String,List<CheckResult>> byEvent =
            results.stream().collect(
                Collectors.groupingBy(
                    CheckResult::eventId
                )
            );

        List<RowDecision> out=new ArrayList<>();
        for (TemporalEvent e : events) {
            List<CheckResult> related=
                byEvent.getOrDefault(
                    e.eventId(),List.of()
                );

            Set<Rule> rules=new HashSet<>();
            boolean failed=false;
            boolean untrusted=false;
            List<String> reasons=new ArrayList<>();

            for (CheckResult c : related) {
                rules.add(c.rule());

                if (!ctx.runId().equals(c.runId())
                    || !ctx.sourceSnapshotId().equals(
                        c.sourceSnapshotId())
                    || !ctx.asOf().equals(
                        c.evaluatedAsOf())) {
                    untrusted=true;
                    reasons.add("RESULT_CONTEXT_MISMATCH");
                }

                if (c.measurementStatus()
                    != MeasurementStatus.FINAL) {
                    untrusted=true;
                    reasons.add("NONFINAL_RESULT");
                }

                if (c.outcome()==Outcome.FAIL) {
                    failed=true;
                    reasons.add(c.reasonCode());
                } else if (
                    c.outcome()==Outcome.UNKNOWN
                    || c.outcome()==Outcome.ERROR) {
                    untrusted=true;
                    reasons.add(c.reasonCode());
                }
            }

            if (related.size()!=Rule.values().length
                || rules.size()!=Rule.values().length) {
                untrusted=true;
                reasons.add("MISSING_REQUIRED_RULE_RESULT");
            }

            Disposition disposition =
                failed
                ? Disposition.QUARANTINED
                : untrusted
                    ? Disposition.PENDING
                    : Disposition.ACCEPTED;

            out.add(new RowDecision(
                e.eventId(),disposition,reasons
            ));
        }
        return List.copyOf(out);
    }

    static List<Fact> acceptedFacts(
        EvaluationContext ctx,
        List<TemporalEvent> events,
        List<RowDecision> decisions
    ) {
        Map<String,TemporalEvent> eventById =
            events.stream().collect(
                Collectors.toMap(
                    TemporalEvent::eventId,e -> e
                )
            );
        Set<String> acceptedIds=
            decisions.stream()
                .filter(d->d.disposition()
                    ==Disposition.ACCEPTED)
                .map(RowDecision::eventId)
                .collect(Collectors.toSet());

        List<Fact> facts=new ArrayList<>();
        for (TemporalEvent e : events) {
            if (!acceptedIds.contains(e.eventId()))
                continue;
            if (e.eventAt()==null
                || !ctx.window().contains(e.eventAt())) {
                throw new IllegalStateException(
                    "INVALID_ACCEPTED_EVENT_TIME"
                );
            }
            facts.add(new Fact(
                ctx.sourceSnapshotId(),e.eventId(),
                e.eventAt(),e.amountMinor(),
                e.currencyCode()
            ));
        }

        if (eventById.size()!=events.size()) {
            throw new IllegalStateException(
                "DUPLICATE_EVENT_ID"
            );
        }
        return List.copyOf(facts);
    }

    static Parity parity(
        EvaluationContext ctx,
        List<TemporalEvent> events,
        List<RowDecision> decisions,
        List<Fact> facts
    ) {
        Map<String,TemporalEvent> raw=events.stream()
            .collect(Collectors.toMap(
                TemporalEvent::eventId,e -> e
            ));

        Set<String> accepted=decisions.stream()
            .filter(d->d.disposition()
                ==Disposition.ACCEPTED)
            .map(RowDecision::eventId)
            .collect(Collectors.toSet());

        Map<String,Fact> actual=new TreeMap<>();
        List<String> issues=new ArrayList<>();

        for (Fact f : facts) {
            if (actual.putIfAbsent(
                f.eventId(),f)!=null) {
                issues.add(
                    "DUPLICATE_FACT:"+f.eventId()
                );
            }
        }

        for (String id : accepted) {
            Fact f=actual.get(id);
            TemporalEvent e=raw.get(id);

            if (f==null || e==null) {
                issues.add("MISSING_FACT:"+id);
            } else if (!ctx.sourceSnapshotId().equals(
                    f.sourceSnapshotId())
                || !Objects.equals(
                    e.eventAt(),f.eventAt())
                || e.amountMinor()!=f.amountMinor()
                || !e.currencyCode().equals(
                    f.currencyCode())) {
                issues.add("FACT_VALUE_MISMATCH:"+id);
            }
        }

        for (Fact f : facts) {
            if (!accepted.contains(f.eventId())) {
                issues.add("EXTRA_FACT:"+f.eventId());
            }
        }

        long sum=0L;
        for (Fact f : facts) {
            sum=Math.addExact(
                sum,f.amountMinor()
            );
        }
        return new Parity(
            issues.isEmpty(),issues,sum
        );
    }

    static ConsumerGate financeGate(
        SourceMetric source,
        List<RowDecision> decisions,
        Parity parity
    ) {
        List<String> reasons=new ArrayList<>();
        boolean unknown=false;

        if (source.measurementStatus()
            !=MeasurementStatus.FINAL
            || source.outcome()==Outcome.UNKNOWN) {
            unknown=true;
        } else if (source.outcome()!=Outcome.PASS) {
            reasons.add(
                "SOURCE_ON_TIME_OR_EVENTUAL_INCOMPLETE"
            );
        }

        if (decisions.stream().anyMatch(
            d->d.disposition()
                ==Disposition.QUARANTINED)) {
            reasons.add("CRITICAL_TEMPORAL_RULE_FAILURE");
        }

        if (decisions.stream().anyMatch(
            d->d.disposition()==Disposition.PENDING)) {
            unknown=true;
        }

        if (!parity.exact()) {
            reasons.add(
                "ACCEPTED_FACT_PARITY_FAILURE"
            );
        }

        if (unknown) {
            reasons.add(
                "UNTRUSTED_OR_PENDING_MEASUREMENT"
            );
        }

        Readiness readiness=!reasons.isEmpty()
            && (reasons.stream().anyMatch(
                r->!r.equals(
                    "UNTRUSTED_OR_PENDING_MEASUREMENT"
                )))
            ? Readiness.BLOCK
            : unknown
                ? Readiness.UNKNOWN
                : Readiness.READY;

        return new ConsumerGate(
            readiness,reasons
        );
    }

    static void dstAssertions() {
        ZoneId ny=ZoneId.of(
            "America/New_York"
        );
        ZoneRules rules=ny.getRules();

        LocalDateTime gap=
            LocalDateTime.of(
                2026,3,8,2,30
            );
        LocalDateTime overlap=
            LocalDateTime.of(
                2026,11,1,1,30
            );

        check(
            rules.getValidOffsets(gap).isEmpty(),
            "NY DST gap 2026-03-08T02:30"
        );
        check(
            rules.getValidOffsets(overlap).size()==2,
            "NY DST overlap 2026-11-01T01:30"
        );
    }

    public static void main(String[] args) {
        Clock fixed=Clock.fixed(
            t("10:20:00"),
            ZoneOffset.UTC
        );
        EvaluationContext ctx=context(
            fixed,"dq-time-W0-v1"
        );
        List<TemporalEvent> data=fixture();

        check(data.size()==10,
            "ten unique observed events");

        List<CheckResult> observations=
            evaluate(ctx,data);
        check(observations.size()==50,
            "5 rules x 10 source event IDs");

        Map<Rule,RuleCount> ruleCounts=
            rollup(observations);

        check(
            ruleCounts.get(Rule.EVENT_PRESENT)
                .pass()==9
            && ruleCounts.get(Rule.EVENT_PRESENT)
                .fail()==1,
            "eventAt presence 9/1"
        );
        check(
            ruleCounts.get(Rule.EVENT_IN_WINDOW)
                .pass()==6
            && ruleCounts.get(Rule.EVENT_IN_WINDOW)
                .fail()==3
            && ruleCounts.get(Rule.EVENT_IN_WINDOW)
                .notApplicable()==1,
            "window 6/3/1"
        );
        check(
            ruleCounts.get(Rule.EVENT_NOT_FUTURE)
                .pass()==8
            && ruleCounts.get(Rule.EVENT_NOT_FUTURE)
                .fail()==1
            && ruleCounts.get(Rule.EVENT_NOT_FUTURE)
                .notApplicable()==1,
            "future 8/1/1"
        );
        check(
            ruleCounts.get(Rule.RECEIVED_BEFORE_CUTOFF)
                .pass()==9
            && ruleCounts.get(Rule.RECEIVED_BEFORE_CUTOFF)
                .fail()==1,
            "cutoff 9/1"
        );
        check(
            ruleCounts.get(Rule.LAG_WITHIN_RANGE)
                .pass()==4
            && ruleCounts.get(Rule.LAG_WITHIN_RANGE)
                .fail()==2
            && ruleCounts.get(Rule.LAG_WITHIN_RANGE)
                .notApplicable()==4,
            "lag 4/2/4"
        );

        long pass=observations.stream()
            .filter(x->x.outcome()==Outcome.PASS)
            .count();
        long fail=observations.stream()
            .filter(x->x.outcome()==Outcome.FAIL)
            .count();
        long na=observations.stream()
            .filter(x->x.outcome()
                ==Outcome.NOT_APPLICABLE)
            .count();

        check(pass==36 && fail==8 && na==6,
            "36 PASS + 8 FAIL + 6 NA = 50");

        SourceMetric source=sourceMetric(
            ctx,data
        );
        check(
            source.expectedUnique()==12
            && source.observedAsOf()==10
            && source.observedByCutoff()==9
            && source.outcome()==Outcome.FAIL,
            "12 expected,10 eventual,9 ontime"
        );
        check(
            source.observedByPartition()
                .get("P0")==6L
            && source.observedByPartition()
                .get("P1")==4L
            && source.onTimeByPartition()
                .get("P1")==3L,
            "source partition counts"
        );

        List<RowDecision> decisions=decide(
            ctx,data,observations
        );
        List<String> acceptedIds=decisions.stream()
            .filter(d->d.disposition()
                ==Disposition.ACCEPTED)
            .map(RowDecision::eventId)
            .toList();

        long quarantined=decisions.stream()
            .filter(d->d.disposition()
                ==Disposition.QUARANTINED)
            .count();

        check(
            acceptedIds.equals(List.of(
                "E001","E002","E003","E004"
            )) && quarantined==6,
            "4 accepted/6 quarantined"
        );

        List<Fact> facts=acceptedFacts(
            ctx,data,decisions
        );
        Parity exact=parity(
            ctx,data,decisions,facts
        );
        check(
            facts.size()==4
            && exact.exact()
            && exact.acceptedAmountMinor()==10000,
            "4 accepted facts / 10000 VND"
        );

        ConsumerGate finance=financeGate(
            source,decisions,exact
        );
        check(
            finance.readiness()==Readiness.BLOCK,
            "full source Finance readiness BLOCK"
        );

        // Fixed clock tests include exact boundaries.
        check(
            ctx.window().contains(t("10:00:00"))
            && !ctx.window().contains(t("10:10:00")),
            "half-open window"
        );

        Duration maxLag=
            ctx.policy().maxPositiveLag();
        check(
            Duration.ofMinutes(5).compareTo(maxLag)==0,
            "lag equality at 5m is allowed"
        );
        check(
            Duration.ofSeconds(-30).compareTo(
                ctx.policy().minimumAllowedLag()
            )==0,
            "negative skew equality at -30s"
        );

        Clock shifted=Clock.offset(
            fixed,Duration.ofMinutes(5)
        );
        EvaluationContext later=context(
            shifted,"dq-time-W0-revision-v2"
        );
        check(
            later.asOf().equals(t("10:25:00"))
            && !t("10:23:00").isAfter(
                later.asOf().plus(
                    later.policy().futureAllowance()
                )
            ),
            "as-of shift changes future judgement"
        );

        dstAssertions();

        System.out.println(
            "Source: expected=12 ontime="
            +source.observedByCutoff()
            +" eventual="+source.observedAsOf()
        );
        System.out.println(
            "Checks: PASS="+pass+" FAIL="+fail
            +" NA="+na
        );
        System.out.println(
            "Decisions: accepted="+acceptedIds
            +" quarantined="+quarantined
        );
        System.out.println(
            "Fact parity="+exact.exact()
            +" VND="+exact.acceptedAmountMinor()
        );
        System.out.println(
            "Finance="+finance.readiness()
        );
        System.out.println(
            "PASS: fixed clock, windows, lag, DST, "
            +"manifest, decisions and parity"
        );
    }
}
```

### 21.1. Cách đọc chương trình

- `main` tạo `Clock.fixed(10:20Z)`; `context()` chụp `clock.instant()` đúng một lần.
- `evaluate()` chạy **5 rules cho mỗi event**, không lấy “hiện tại” khác nhau trong vòng lặp.
- `EVENT_PRESENT` kiểm `eventAt!=null`; ba rules phụ thuộc xử lý thiếu/outside-window bằng N/A có định nghĩa.
- `RECEIVED_BEFORE_CUTOFF` là predicate riêng, không thay `LAG_WITHIN_RANGE`.
- `sourceMetric()` đếm **unique canonical events** theo source manifest independent; fixture giả định upstream đã xử lý delivery retries.
- `decide()` giữ **tất cả reasons**, quarantine nếu có FAIL, PENDING nếu rule unknown/missing.
- `acceptedFacts()` chỉ vật hóa các event có kết quả accepted.
- `parity()` đối chiếu **exact accepted event keys, event timestamps, currency và amount**, không chỉ count/sum.
- `financeGate()` chặn full-source consumer vì **source chưa đủ và critical quarantined events**, dù accepted fact parity PASS.
- `dstAssertions()` kiểm một gap và một overlap theo `ZoneRules`, không phụ thuộc giờ hệ điều hành.

### 21.2. Một giới hạn cần ghi nhớ

Chương trình là **logic fixture**. Nó không:

- xác thực manifest bằng chữ ký/hàm băm thực hoặc source ownership;
- đọc raw delivery attempts, xử lý same-ID payload conflicts trước canonicalization;
- kiểm source offset/tzdb policy với payload thực;
- lưu acceptance/decisions vào transaction/outbox;
- thực thi source-to-fact SQL trên database;
- kiểm lịch nghỉ lễ nguồn thật;
- giả lập concurrent producers, network clock adjustments hoặc late corrections;
- tính SLA của Finance từ hợp đồng thực;
- chạy Java compilation/CI trên máy của người học.

Đó là các bước của tích hợp thực tế. Không suy từ **unit demo PASS** rằng production data product đã READY.

## 22. Vì sao Java fixture có 36 PASS/8 FAIL/6 N/A?

Tổng hợp per-rule:

| Rule | PASS | FAIL | N/A | Tổng |
|---|---:|---:|---:|---:|
| Event time present | 9 | 1 | 0 | 10 |
| Event time in window | 6 | 3 | 1 | 10 |
| Event time not future | 8 | 1 | 1 | 10 |
| Received before cutoff | 9 | 1 | 0 | 10 |
| Lag within [-30s,5m] | 4 | 2 | 4 | 10 |
| **Tổng** | **36** | **8** | **6** | **50** |

### 22.1. E005 và E009 làm counts chồng lên nhau

- E005 có 2 FAIL: **EVENT_OUTSIDE_WINDOW**, **FUTURE_EVENT_TIME**.
- E009 có 2 FAIL: **LATE_RECEIPT**, **EVENT_LATENCY_TOO_HIGH**.
- E006, E007, E008, E010 mỗi event 1 FAIL.

Do đó:

\[
\mathrm{violationOccurrences}=2+2+1+1+1+1=8
\]

nhưng:

\[
\mathrm{quarantinedDistinctEvents}=6.
\]

Nếu dashboard báo `8/10 =80% records lỗi` từ số FAIL occurrences, nó đã đếm E005/E009 **hai lần**. Đúng unique failed-event rate = `6/10=60%`; total rule failure rate trên 50 observations là `8/50=16%`; hai metric khác nghĩa.

### 22.2. Không coi N/A là PASS

Đếm riêng `N/A=6`. Với E006, khi eventAt NULL, window/future/lag rules không thể đánh giá trực tiếp; required-event-time rule đã FAIL. Với E005/E007/E008, lag N/A theo thiết kế vì event time ngoài window. Một rule mới có thể tính global clock-skew anomaly, nhưng phải có ID/scope/denominator mới.

## 23. Source on-time, eventual completeness và tình trạng finality

Có ba số:

```text
manifest expected     = 12
received by cutoff    = 9
received by as-of     = 10
```

\[
\mathrm{onTimeCoverage}=\frac{9}{12}=75\%.
\]

\[
\mathrm{eventualCoverageAsOf}=\frac{10}{12}
\approx83.3333\%.
\]

\[
\mathrm{lateObservedWithinAsOf}=10-9=1.
\]

**Cẩn thận:** `12−9=3` là số source IDs **chưa nhận đúng hạn theo count**, trong đó có E009 đã đến sau cutoff và hai unique events chưa được quan sát tới as-of. `12−10=2` là số **vẫn chưa nhận ở as-of**. Không gán ID/amount giả cho hai missing events.

### 23.1. Partition-level picture

| Partition | Expected | By cutoff | By as-of | Missing at cutoff | Missing at as-of |
|---|---:|---:|---:|---:|---:|
| P0 | 6 | 6 | 6 | 0 | 0 |
| P1 | 6 | 3 | 4 | **3** | **2** |
| **Total** | **12** | **9** | **10** | **3** | **2** |

Một as-of mới (ví dụ 11:00Z) có thể nhận thêm late events, nhưng **không được sửa** historical observation tại cutoff 10:15Z thành 100%. Ghi **new source snapshot/revision**, giữ SLA breach, tính eventual correctness mới và đối soát data product nếu cần restate.

### 23.2. Khi nào trạng thái đo FINAL?

Có **verified source manifest**, source snapshot cố định và as-of đã chốt; ta có thể coi observation `on-time coverage=75%` và `as-of coverage=83.33%` là **FINAL cho đúng snapshot/as-of**, dù chúng FAIL. Điều này khác với tuyên bố “nguồn eventual sẽ không còn event đến muộn”.

Nếu manifest chưa verified, watermark chưa chốt, clock receiver không đáng tin hoặc collector không chạy, đánh `UNKNOWN/PROVISIONAL/MISSING_MEASUREMENT` thay vì tạo số FINAL giả.

## 24. PostgreSQL 15+: đối chiếu fixture mà không tạo bảng

Một CTE `VALUES` chứa cùng timestamps giúp kiểm SQL/Java agreement. PostgreSQL `TIMESTAMPTZ` biểu diễn timeline Instant, dù cách hiển thị phụ thuộc session timezone. Các literal ISO đều có suffix `Z`.

### 24.1. SQL raw event fixture và temporal flags

```sql
WITH raw(
  event_id,part_id,event_at,received_at,amount_minor
) AS (
  VALUES
  ('E001','P0',
   TIMESTAMPTZ '2026-12-10T10:00:00Z',
   TIMESTAMPTZ '2026-12-10T10:00:30Z',1000::BIGINT),
  ('E002','P0',
   TIMESTAMPTZ '2026-12-10T10:01:00Z',
   TIMESTAMPTZ '2026-12-10T10:02:10Z',2000::BIGINT),
  ('E003','P0',
   TIMESTAMPTZ '2026-12-10T10:03:00Z',
   TIMESTAMPTZ '2026-12-10T10:03:15Z',3000::BIGINT),
  ('E004','P0',
   TIMESTAMPTZ '2026-12-10T10:08:00Z',
   TIMESTAMPTZ '2026-12-10T10:09:00Z',4000::BIGINT),
  ('E005','P0',
   TIMESTAMPTZ '2026-12-10T10:23:00Z',
   TIMESTAMPTZ '2026-12-10T10:12:00Z',5000::BIGINT),
  ('E006','P0',NULL::TIMESTAMPTZ,
   TIMESTAMPTZ '2026-12-10T10:12:00Z',6000::BIGINT),
  ('E007','P1',
   TIMESTAMPTZ '2026-12-10T09:59:00Z',
   TIMESTAMPTZ '2026-12-10T10:12:00Z',7000::BIGINT),
  ('E008','P1',
   TIMESTAMPTZ '2026-12-10T10:10:00Z',
   TIMESTAMPTZ '2026-12-10T10:12:00Z',8000::BIGINT),
  ('E009','P1',
   TIMESTAMPTZ '2026-12-10T10:04:00Z',
   TIMESTAMPTZ '2026-12-10T10:17:00Z',9000::BIGINT),
  ('E010','P1',
   TIMESTAMPTZ '2026-12-10T10:05:00Z',
   TIMESTAMPTZ '2026-12-10T10:01:00Z',10000::BIGINT)
),
params AS (
  SELECT
    TIMESTAMPTZ '2026-12-10T10:00:00Z' AS starts_at,
    TIMESTAMPTZ '2026-12-10T10:10:00Z' AS ends_at,
    TIMESTAMPTZ '2026-12-10T10:15:00Z' AS cutoff_at,
    TIMESTAMPTZ '2026-12-10T10:20:00Z' AS as_of,
    INTERVAL '60 seconds' AS future_allowance,
    INTERVAL '5 minutes' AS max_lag,
    INTERVAL '-30 seconds' AS min_lag
),
flagged AS (
  SELECT
    r.*,
    (event_at IS NOT NULL) AS time_present,
    (
      event_at IS NOT NULL
      AND event_at>=p.starts_at
      AND event_at<p.ends_at
    ) AS in_window,
    (
      event_at IS NOT NULL
      AND event_at<=
        p.as_of+p.future_allowance
    ) AS not_future,
    (received_at<=p.cutoff_at) AS ontime,
    CASE WHEN event_at IS NOT NULL
          AND event_at>=p.starts_at
          AND event_at<p.ends_at
      THEN (
        received_at-event_at
        BETWEEN p.min_lag AND p.max_lag
      )
      ELSE NULL::BOOLEAN
    END AS lag_ok
  FROM raw r CROSS JOIN params p
)
SELECT
  event_id,part_id,
  time_present,in_window,not_future,ontime,lag_ok
FROM flagged
ORDER BY event_id;
```

**Lưu ý về `NULL`:** cột `lag_ok` là SQL NULL khi rule không áp dụng. Nó **không** phải FAIL. Trong ứng dụng Java, map thành `Outcome.NOT_APPLICABLE` có bằng chứng applicability thay vì dùng `Boolean.FALSE`.

### 24.2. Query tổng hợp các cờ

Sử dụng cùng phần `WITH raw, params, flagged` ở trên và thay final SELECT:

```sql
SELECT
    COUNT(*) AS observed_unique,
    COUNT(*) FILTER (
      WHERE time_present
    ) AS event_time_present,
    COUNT(*) FILTER (
      WHERE NOT time_present
    ) AS missing_event_time,
    COUNT(*) FILTER (
      WHERE in_window
    ) AS in_window_count,
    COUNT(*) FILTER (
      WHERE event_at IS NOT NULL
        AND NOT in_window
    ) AS outside_window_count,
    COUNT(*) FILTER (
      WHERE event_at IS NOT NULL
        AND NOT not_future
    ) AS future_count,
    COUNT(*) FILTER (
      WHERE ontime
    ) AS ontime_received,
    COUNT(*) FILTER (
      WHERE NOT ontime
    ) AS late_received,
    COUNT(*) FILTER (
      WHERE lag_ok IS TRUE
    ) AS valid_lag_count,
    COUNT(*) FILTER (
      WHERE lag_ok IS FALSE
    ) AS invalid_lag_count,
    COUNT(*) FILTER (
      WHERE lag_ok IS NULL
    ) AS lag_not_applicable
FROM flagged;
```

Expected:

```text
observed_unique     10
event_time_present   9
missing_event_time   1
in_window_count      6
outside_window_count 3
future_count         1
ontime_received      9
late_received        1
valid_lag_count      4
invalid_lag_count    2
lag_not_applicable   4
```

Nếu SQL và Java trả khác nhau, kiểm **precision, UTC zone, bound inclusivity, NULL applicability và normalized source snapshot** trước khi quyết định code nào đúng.

## 25. SQL: đối soát manifest độc lập với event timestamps

Bằng `VALUES`, ta dùng verified manifest:

```sql
WITH manifest(part_id,expected_unique) AS (
  VALUES ('P0',6),('P1',6)
),
observed(part_id,event_id,received_at) AS (
  VALUES
  ('P0','E001',TIMESTAMPTZ '2026-12-10T10:00:30Z'),
  ('P0','E002',TIMESTAMPTZ '2026-12-10T10:02:10Z'),
  ('P0','E003',TIMESTAMPTZ '2026-12-10T10:03:15Z'),
  ('P0','E004',TIMESTAMPTZ '2026-12-10T10:09:00Z'),
  ('P0','E005',TIMESTAMPTZ '2026-12-10T10:12:00Z'),
  ('P0','E006',TIMESTAMPTZ '2026-12-10T10:12:00Z'),
  ('P1','E007',TIMESTAMPTZ '2026-12-10T10:12:00Z'),
  ('P1','E008',TIMESTAMPTZ '2026-12-10T10:12:00Z'),
  ('P1','E009',TIMESTAMPTZ '2026-12-10T10:17:00Z'),
  ('P1','E010',TIMESTAMPTZ '2026-12-10T10:01:00Z')
),
counts AS (
  SELECT
    part_id,
    COUNT(DISTINCT event_id) AS as_of_unique,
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
  m.part_id,
  m.expected_unique,
  COALESCE(c.cutoff_unique,0) AS by_cutoff,
  COALESCE(c.as_of_unique,0) AS by_as_of,
  m.expected_unique-
    COALESCE(c.cutoff_unique,0)
    AS missed_cutoff_by_count,
  m.expected_unique-
    COALESCE(c.as_of_unique,0)
    AS still_missing_at_asof
FROM manifest m LEFT JOIN counts c
  ON c.part_id=m.part_id
ORDER BY m.part_id;
```

Kết quả:

```text
P0 expected6 by_cutoff6 by_as_of6
   cutoff_gap0 asof_gap0

P1 expected6 by_cutoff3 by_as_of4
   cutoff_gap3 asof_gap2
```

Trong production, query phải kiểm **manifest closed/verified** và **unexpected observed partitions** thay vì chỉ `LEFT JOIN` dựa manifest; nếu P2 xuất hiện nhưng không có trong manifest, phải alert. **COUNT(DISTINCT event_id)** chỉ hợp lệ khi event ID không-null, namespace đúng và identity conflicts đã được kiểm, không được dùng để che payload conflicts.

## 26. Exact fact parity cho accepted subset

Accepted IDs là `E001,E002,E003,E004`. Nếu một fact table gồm đúng bốn rows và tổng 10.000, **vẫn phải kiểm từng event ID và event timestamp**. Ví dụ:

```sql
WITH accepted(event_id,event_at,amount_minor,currency) AS (
  VALUES
  ('E001',TIMESTAMPTZ '2026-12-10T10:00:00Z',1000,'VND'),
  ('E002',TIMESTAMPTZ '2026-12-10T10:01:00Z',2000,'VND'),
  ('E003',TIMESTAMPTZ '2026-12-10T10:03:00Z',3000,'VND'),
  ('E004',TIMESTAMPTZ '2026-12-10T10:08:00Z',4000,'VND')
),
facts(event_id,event_at,amount_minor,currency) AS (
  VALUES
  ('E001',TIMESTAMPTZ '2026-12-10T10:00:00Z',1000,'VND'),
  ('E002',TIMESTAMPTZ '2026-12-10T10:01:00Z',2000,'VND'),
  ('E003',TIMESTAMPTZ '2026-12-10T10:03:00Z',3000,'VND'),
  ('E004',TIMESTAMPTZ '2026-12-10T10:08:00Z',4000,'VND')
),
diff AS (
  SELECT
    COALESCE(a.event_id,f.event_id) AS event_id,
    CASE
      WHEN a.event_id IS NULL THEN 'EXTRA_FACT'
      WHEN f.event_id IS NULL THEN 'MISSING_FACT'
      WHEN a.event_at IS DISTINCT FROM f.event_at
        OR a.amount_minor IS DISTINCT FROM f.amount_minor
        OR a.currency IS DISTINCT FROM f.currency
        THEN 'VALUE_MISMATCH'
      ELSE 'MATCH'
    END AS parity_status
  FROM accepted a FULL OUTER JOIN facts f
    ON a.event_id=f.event_id
)
SELECT parity_status,COUNT(*) AS event_keys
FROM diff
GROUP BY parity_status
ORDER BY parity_status;
```

Expected **MATCH=4**, no other outcomes. Production cần join namespace gồm snapshot/tenant/source và check duplicate fact identities **trước** FULL OUTER; sample chỉ có một snapshot/source và unique IDs.

**Dù exact parity PASS, Finance vẫn BLOCK** vì verified expected12, observed-as-of10 và sáu events temporal-failed. Không gọi accepted-only amount 10.000 là tổng giá trị authoritative của 12 source expected events.

## 27. Nguồn ở tương lai và clock skew: đừng “sửa” tùy ý

Các pattern nguy hiểm:

```java
// LỖI: biến timestamp sai thành hiện tại
Instant normalized = eventAt==null
    ? Instant.now(clock)
    : eventAt;

// LỖI: che negative latency
Duration lag = Duration.between(
    eventAt,receivedAt
);
if (lag.isNegative()) {
    lag = Duration.ZERO;
}
```

Cả hai làm sai evidence, metrics và root cause. Khi source có skew:

1. Giữ raw timestamp, offset, source host/clock metadata nếu được phép.
2. Kiểm timestamp parsing + declared timezone.
3. Đo signed lag, negative skew distribution theo source/host.
4. Đối chiếu receiver UTC/NTP và source-time synchronization.
5. Dùng threshold risk-aware được chủ sở hữu phê duyệt.
6. Quarantine hoặc PENDING hard events, không tự sửa authoritative time.
7. Nếu correction có thẩm quyền, tạo **revision** và re-evaluate.

### 27.1. Khi nào skew nhỏ có thể chấp nhận?

Trong fixture `-30s <= lag <= +5m`. Một lag **-29s** PASS theo tolerance dù receiver timestamp sớm hơn event; **-31s** FAIL. Điều này phản ánh một operational allowance đã được định nghĩa, **không chứng minh producer clock chính xác tuyệt đối**. Với high-stakes financial/security events, tolerance có thể phải nghiêm hơn hoặc yêu cầu trusted-time source.

## 28. Date range, LocalDate và timezone cho partition

Nếu source partition theo **ngày địa phương**, công thức:

```java
LocalDate localDay = eventAt.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")
).toLocalDate();
```

khác với:

```java
LocalDate utcDay = eventAt.atZone(
    ZoneOffset.UTC
).toLocalDate();
```

Ví dụ `2026-12-10T18:00:00Z` tương đương **01:00 ngày 11/12 ở +07**, nhưng UTC day vẫn 10/12. Nếu nguồn dùng partition date địa phương mà pipeline tự suy UTC day, ta có thể đẩy event sang sai partition và báo false missing/duplicate.

### 28.1. Cửa sổ “một ngày địa phương” chuyển thành Instants

```java
ZoneId zone=ZoneId.of(
    "Asia/Ho_Chi_Minh"
);
LocalDate day=LocalDate.of(
    2026,12,10
);
Instant start=day.atStartOfDay(
    zone
).toInstant();
Instant end=day.plusDays(1)
    .atStartOfDay(zone)
    .toInstant();
```

Đây là **[local midnight, next local midnight)** dưới quy tắc zone; ở vùng có DST, elapsed duration có thể khác 24h. Đừng tính `end=start.plus(Duration.ofDays(1))` nếu contract là **local calendar day**.

### 28.2. LocalDateTime giữa DST gap/overlap cần policy riêng

`atStartOfDay(zone)` có quy tắc xử lý midnight gap/overlap trong tzdb. Khi source contract đòi **đúng 00:00 local** và vùng có chuyển đổi lúc 00:00, cần xác định có cho shift theo mặc định hay phải fail-closed. Không mặc định thuật toán date partition của mọi quốc gia giống nhau.

## 29. Timeliness metrics cần denominator và finality

Ví dụ scorecard của fixture:

| Metric | Numerator | Denominator | Ý nghĩa |
|---|---:|---:|---|
| On-time source receipt | 9 | 12 | 75% expected events nhận trước cutoff |
| As-of source receipt | 10 | 12 | 83,3333% expected nhận trước 10:20 |
| Late among observed | 1 | 10 | 10% observed đến sau cutoff |
| Event timestamp present | 9 | 10 | 90% observed có `eventAt` |
| Event within assigned window | 6 | 9 non-null | 66,6667% trong scope non-null |
| Event timestamp not future | 8 | 9 non-null | 88,8889% trong tolerance |
| Cutoff on-time among observed | 9 | 10 | 90% observed received đúng hạn |
| Eligible lag within range | 4 | 6 valid-window events | 66,6667% |
| Unique temporal failure events | 6 | 10 observed | 60% |
| Accepted usable events | 4 | 12 expected | 33,3333% |

**Hai tỷ lệ cùng tên “timeliness” có mẫu số khác nhau có thể cho kết quả rất khác**. Cần luôn ghi population/grain, condition, denominator, source schedule và as-of. Với latency percentiles, cần chỉ rõ **có loại những events missing/outside-window không** và báo số excluded để tránh selection bias.

### 29.1. Không lấy percentile trên tập đã lọc rồi gọi toàn nguồn tốt

Nếu chỉ tính p95 latency trên **4 accepted events**, ta bỏ E009 quá trễ và E010 clock skew. p95 có thể đẹp vì **đã loại bỏ chính những records xấu**. Đúng hơn:

- hiển thị **eligible_count=6**;
- valid_lag_count=4;
- invalid_lag_count=2;
- excluded_missing_or_outside_window=4;
- p50/p95 signed lag trên population được định nghĩa (có chính sách xử lý giá trị âm);
- source gap và cutoff separately.

Không thay hard compliance check bằng percentile nếu contract đòi **100% records**.

## 30. Phân biệt source event missing và missing timestamp

E006 **đã nhận** nhưng `eventAt=NULL`. Hai events nguồn khác **chưa nhận** theo verified manifest. Vì vậy:

```text
SOURCE_MISSING_AS_OF_BY_COUNT = 12 - 10 = 2

OBSERVED_EVENT_TIME_MISSING  = 1 (E006)

OBSERVED_EVENT_OUTSIDE_WINDOW= 3
OBSERVED_FUTURE_TIME         = 1
OBSERVED_LATE_RECEIPT       = 1
OBSERVED_INVALID_LAG        = 2
```

Không cộng tất cả rồi gọi là “9 sự kiện mất dữ liệu”. Các groups overlap (E005, E009) và source missing chưa có event IDs. Đếm **per-rule violations** khác **unique failed events** và khác **source population gap**.

### 30.1. Hai câu hỏi phải tách

1. **Đã nhận đủ số sự kiện nguồn kỳ vọng chưa?** → manifest vs observed unique event IDs.
2. **Những sự kiện đã nhận có timestamp và timeliness đúng không?** → per-event CheckResults.

Để trả lời “event nào còn thiếu”, manifest phải có **expected key inventory** hoặc sequence/counter lineage; với chỉ expected counts, chỉ biết chênh lệch đếm.

## 31. Lịch chạy theo cron và vùng giờ: đừng tự suy SLA

Một lịch `0 17 * * 1-5` theo địa phương khác một schedule UTC; một job system có thể bỏ hoặc chạy hai lần một local time trong DST overlap. Để kiểm schedule freshness:

- Pin **timezone** của cron executor, không dùng default host zone.
- Pin **business calendar** và holiday exceptions.
- Phân biệt **scheduled time**, **actual start**, **successful completion**, **data-effective as-of**.
- Kiểm **missed run** từ expected schedule; không dựa chỉ lịch sử jobs đã chạy.
- Với DST overlap, định nghĩa **run once/ twice** và offset/fold.
- Với DST gap, định nghĩa **skip/shift/fail**.
- Lưu timezone/tzdb/rule version để điều tra drift.
- Không lấy `Instant.now()` khi xem dashboard rồi suy bản đã phát đúng cutoff ở quá khứ.

### 31.1. Source lịch làm việc khác consumer lịch sử dụng

Nguồn có thể nạp một lần mỗi tối nhưng Finance muốn báo cáo 08:00 ngày làm việc kế. Timeliness gate phải có **source schedule contract** và **consumer deadline** riêng. Một batch đến đúng giờ nguồn vẫn có thể chậm so với consumer nếu transform/reference/approval kéo dài.

## 32. Quy ước inclusivity của source cutoff

Trong fixture, **`receivedAt <= cutoff` PASS**. Chính xác vào `10:15:00Z` được tính đúng hạn; `10:15:00.000000001Z` không đúng hạn.

```java
Instant cutoff=Instant.parse(
    "2026-12-10T10:15:00Z"
);
Instant exactly=cutoff;
Instant after=cutoff.plusNanos(1);

boolean onTimeExact = !exactly.isAfter(cutoff); // true
boolean onTimeAfter = !after.isAfter(cutoff);   // false
```

Cần đối chiếu **độ chính xác timestamp của nguồn và database**: nếu receiver chỉ lưu milliseconds mà Java lưu nanos, ranh giới có thể không thống nhất. Tránh làm tròn về giây trước khi gate nếu điều này có thể đổi PASS/FAIL.

## 33. Precision, precision loss và round-trip

### 33.1. `Instant` có nanosecond precision về mặt biểu diễn

`Instant` lưu seconds + nanos, nhưng **nguồn clock và storage** có thể chỉ cung cấp milliseconds hoặc microseconds. Không nói “độ chính xác nano” nghĩa dữ liệu đo được thực sự tin cậy đến 1ns.

### 33.2. JDBC PostgreSQL TIMESTAMPTZ

PostgreSQL timestamp thường có độ phân giải microseconds trong storage. Nếu Java gửi nano precision rồi đọc lại, có thể bị rounding/truncation tùy driver/DB. Khi đối soát:

- Thống nhất accepted precision trong contract.
- Kiểm serialize/deserialize round-trip.
- Không so String formats từ sessions khác timezone.
- Cân nhắc so normalized Instants theo precision đã duyệt.
- Không tự cho phép lệch 1 giây trong hard source-time rule trừ khi policy có giới hạn rõ.

### 33.3. Timezone session khác với dữ liệu timeline

`TIMESTAMPTZ` PostgreSQL lưu thời điểm tuyệt đối; nó có thể hiển thị ở session timezone. SQL literals có suffix `Z` nên không bị hiểu sai dựa vào session zone. Dữ liệu legacy `TIMESTAMP WITHOUT TIME ZONE` **không có offset** cần source timezone/ambiguity policy; đừng ép `AT TIME ZONE 'UTC'` nếu legacy source thực sự ở +07.

## 34. Exceptions và dữ liệu sai định dạng

Một parser production phải phân loại:

| Lỗi | Ví dụ | Hành động |
|---|---|---|
| Missing timestamp | JSON key absent/null | FAIL requiredness hoặc UNKNOWN semantics |
| Invalid syntax | `2026/12/10 10-00` | `INVALID_TIMESTAMP_FORMAT` |
| Invalid date | `2026-02-29` | `INVALID_CALENDAR_DATE` |
| Missing offset/zone | `2026-12-10 17:00` | `TIMEZONE_UNSPECIFIED` theo contract |
| DST gap | `2026-03-08 02:30 NY` | `NONEXISTENT_LOCAL_TIME` |
| DST overlap | `2026-11-01 01:30 NY` | `AMBIGUOUS_LOCAL_TIME` |
| Future event | Event 10:23 tại as-of10:20 | `FUTURE_EVENT_TIME` |
| Negative skew | Received trước event quá tolerance | `NEGATIVE_CLOCK_SKEW` |
| Late source | Received sau cutoff | `LATE_RECEIPT` |
| Reference calendar unavailable | Holiday snapshot không có | `UNKNOWN_CALENDAR_REFERENCE` |
| Source manifest unavailable | Không biết expected events | `UNKNOWN_SOURCE_COMPLETENESS` |

**Không bắt toàn bộ Exception rồi trả `Instant.EPOCH`.** Giá trị 1970-01-01 có thể đi qua parser và tạo false stale anomalies hoặc xóa dấu missing. Dùng typed error/result, giữ raw evidence ref và nguồn sửa.

## 35. Monitoring và cảnh báo thời gian

| Chỉ số | Mục đích | Owner thường gặp |
|---|---|---|
| Expected vs observed by cutoff | Source completeness và on-time | Source Producer |
| Expected vs observed as-of | Eventual receipt | Source Producer |
| Missing event timestamp rate | Event-time requiredness | Source/Steward |
| Outside-window rate | Partition/event-time routing | Source/Platform |
| Future event-time count | Clock/parser/semantic mismatch | Source/Platform |
| Negative skew distribution | Clock synchronization | Infra/Source |
| Positive latency p95/p99 | Pipeline/transport delay | Platform |
| Cutoff breach count | SLA vi phạm | Data Owner/Source |
| Collector missing/stale | Monitor health | Platform On-call |
| Late arrivals after publication | Need restatement | Data Custodian |
| DST gap/overlap parsing errors | Zone policy issues | Source/Steward |
| Rule/source/calendar version drift | Audit comparability | Governance |
| Accepted-to-fact temporal parity | Data product integrity | Data Custodian |
| Consumer readiness and approvals | Release control | Consumer Owner |

Một alert chỉ phát khi `late_count>0` **không** phát hiện tình huống **không có nguồn nào tới**. Cần monitor đối chiếu với **expected schedule/manifest** và tín hiệu collector đã chạy.

### 35.1. Alert theo severity và scope

Một phút latency có thể là:

- HARD FAIL với payments critical;
- WARN cho analytics exploratory;
- PASS cho một nguồn batch chạy theo giờ.

Metric observation nên độc lập; severity và consumer policy phiên bản hóa riêng. **Không đổi số liệu để được trạng thái xanh.**

## 36. Quarantine và reprocessing khi thời gian sai

Ví dụ E009 late:

```text
source eventAt 10:04Z
receiver receivedAt 10:17Z
source cutoff 10:15Z
lag +13m
        ↓
rules:
  EVENT_IN_WINDOW=PASS
  EVENT_NOT_FUTURE=PASS
  RECEIVED_BEFORE_CUTOFF=FAIL
  LAG_WITHIN_RANGE=FAIL
        ↓
row: QUARANTINED (fixture policy)
        ↓
source/ingestion incident
        ↓
authorized corrective action
        ↓
new revision/readiness evaluation
```

Không “sửa” E009 thành on-time vì sau này đã nhận. Có thể cho **eventual accepted** trong một consumer policy khác (có phê duyệt), nhưng phải giữ historical on-time failure.

### 36.1. Replay có thể thay điều gì?

- **Correct source timestamp** với chứng cứ producer: tạo bản sửa có version.
- **Correct timezone parsing policy**: re-evaluate affected source snapshots, compare trends.
- **Backfill missing events**: tăng eventual coverage ở revision mới, giữ cutoff breach.
- **Change SLA threshold**: thay **rule/policy version**, không viết lại lịch sử như v1 đã PASS.
- **Authorized consumer preview**: giữ original FAIL, ghi limited-use approval riêng.

Luôn đối soát accepted→fact keys/times/amount/currency và thông báo consumer nếu revision thay dữ liệu đã publish.

## 37. Test matrix — 80 trường hợp trọng yếu

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T01 | `Instant.parse(...Z)` | Parse UTC point |
| T02 | `17:00+07:00` so `10:00Z` | Cùng Instant |
| T03 | LocalDateTime thiếu zone | Không coi tự là UTC |
| T04 | Event time ở `startInclusive` | PASS in window |
| T05 | Event time trước start 1ns | FAIL |
| T06 | Event time ngay trước end 1ns | PASS |
| T07 | Event time ở `endExclusive` | FAIL |
| T08 | Window start=end | Constructor reject |
| T09 | Window end<start | Constructor reject |
| T10 | EventAt NULL | MISSING_EVENT_TIME |
| T11 | E005 eventAt 10:23 | Outside window |
| T12 | E007 eventAt 09:59 | Before window |
| T13 | E008 eventAt 10:10 | End-exclusive FAIL |
| T14 | E001 lag30s | PASS |
| T15 | E002 lag70s | PASS |
| T16 | E003 lag15s | PASS |
| T17 | E004 lag60s | PASS |
| T18 | E009 lag13min | FAIL high latency |
| T19 | E010 lag-4min | FAIL negative skew |
| T20 | Exactly lag5min | PASS |
| T21 | Lag5min+1ns | FAIL |
| T22 | Exactly lag-30s | PASS |
| T23 | Lag-30s-1ns | FAIL |
| T24 | Future allowance +60s exactly | PASS |
| T25 | As-of+60s+1ns | FAIL |
| T26 | E005 future at as-of10:20 | FAIL |
| T27 | E005 at as-of10:25 | Not future, still outside window |
| T28 | Received exactly cutoff10:15 | PASS |
| T29 | Received cutoff+1ns | Late FAIL |
| T30 | E009 received10:17 | Late FAIL |
| T31 | E005 received before cutoff | Cutoff PASS despite bad eventAt |
| T32 | Lag rule when eventAt NULL | N/A |
| T33 | Lag rule for outside-window E005 | N/A by this policy |
| T34 | Lag rule valid-window E009 | FAIL |
| T35 | Raw expected12, observed10 | Gap2 as-of |
| T36 | Raw on-time9 | Gap3 at cutoff |
| T37 | P0 expected6/observed6 | Complete count |
| T38 | P1 expected6/observed4 | Gap2 |
| T39 | P1 received by cutoff3 | Cutoff gap3 |
| T40 | On-time coverage9/12 | 75% |
| T41 | Eventual coverage10/12 | 83.3333% |
| T42 | 5 rules×10 events | 50 results |
| T43 | PASS outcomes | 36 |
| T44 | FAIL occurrences | 8 |
| T45 | NOT_APPLICABLE | 6 |
| T46 | E005 two FAILs | Outside+future |
| T47 | E009 two FAILs | Cutoff+lag |
| T48 | Unique failed events | 6 |
| T49 | Accepted IDs | E001..E004 |
| T50 | Quarantined IDs | E005..E010 |
| T51 | Accepted amount | 10000 VND |
| T52 | Accepted-to-fact exact parity | PASS |
| T53 | Same fact count but changed event ID | FAIL parity |
| T54 | Same count/sum but changed event timestamps | FAIL parity |
| T55 | Finance with source gaps | BLOCK |
| T56 | Source manifest unverified | UNKNOWN/UNTRUSTED |
| T57 | Manifest expected=0 and observed=0 | Empty case policy, not default100% |
| T58 | Manifest expected count without key list | No invented missing IDs |
| T59 | Duplicate raw event IDs | Reject upstream/canonical input |
| T60 | ReceivedAt after evaluation as-of | Reject mixed snapshot |
| T61 | `Clock.fixed` same instant multiple tests | Deterministic |
| T62 | `Clock.offset(fixed,+5min)` | As-of shifted exactly5min |
| T63 | `Clock.tick` rounding near cutoff | Precision caveat |
| T64 | `Instant.now()` inside every rule | Test nondeterminism warning |
| T65 | `System.nanoTime()` serialized as event time | Reject |
| T66 | `2026-02-29` strict parser | Parse failure |
| T67 | DST gap NY 2026-03-08T02:30 | No valid offset |
| T68 | DST overlap NY 2026-11-01T01:30 | Two valid offsets |
| T69 | Source local time ambiguity unresolved | UNKNOWN/quarantine |
| T70 | Vietnam +07 vs UTC date crossing | Correct local partition |
| T71 | Local calendar day around DST | Not fixed24h |
| T72 | Holiday/calendar version unavailable | UNKNOWN reference |
| T73 | Java strip vs SQL BTRIM timestamp text | Cross-runtime normalization |
| T74 | PostgreSQL TIMESTAMPTZ session zone change | Same Instant |
| T75 | Legacy TIMESTAMP no zone | Needs source policy |
| T76 | Collector does not run | MISSING_MEASUREMENT |
| T77 | Late arrivals after cutoff, as-of revision | Preserve old on-time breach |
| T78 | Same run/result identity, new timestamp content | Conflict, not overwrite |
| T79 | Consumer limited-use waiver expired | BLOCK |
| T80 | Execution PASS but temporal data FAIL | Consumer not automatically READY |

Khi kiểm thử, cần assert **exact event IDs, timestamps, negative/positive lag, reason codes, populations, accepted fact key/value parity**, không chỉ assert chương trình không ném exception. Phần Java demo có assertions cho các điểm chính; các trường hợp biến thể T01–T80 là **bộ thiết kế kiểm thử**, chưa phải 80 automated tests đã chạy.

## 38. Hai mươi bài thực hành có lời giải

### 38.1. Bài tập A — UTC và offset

Timestamp nguồn `2026-12-10T17:00:00+07:00` có đúng là sau `2026-12-10T11:00:00Z` không?

**Đáp án A:** Không. `17:00+07:00=10:00Z`, **trước 11:00Z một giờ**. Dùng `OffsetDateTime.parse(...).toInstant().isBefore(...)`, không so chuỗi hay local hour.

### 38.2. Bài tập B — Bound cửa sổ

Window là `[10:00,10:10)`; eventAt `10:10:00Z` thuộc window không?

**Đáp án B:** **Không**, vì end exclusive. `!t.isBefore(start)&&t.isBefore(end)` trả FALSE. Event có thể thuộc window sau nếu source contract cho phép.

### 38.3. Bài tập C — Precision một nanosecond

EventAt `10:09:59.999999999Z` có đạt không?

**Đáp án C:** **Có**, vì trước `10:10:00Z`. Không truncate thành 10:10 trước so nếu source giữ nano precision.

### 38.4. Bài tập D — Clock.fixed

Viết test `eventAt>asOf+60s` tại asOf `10:20Z` mà không dùng `Thread.sleep`.

**Đáp án D:**

```java
Clock clock=Clock.fixed(
    Instant.parse("2026-12-10T10:20:00Z"),
    ZoneOffset.UTC
);
Instant asOf=clock.instant();
boolean future=Instant.parse(
    "2026-12-10T10:21:00.000000001Z"
).isAfter(asOf.plusSeconds(60));
// true
```

Boundary đúng `10:21:00Z` là PASS; sau một nano là FAIL.

### 38.5. Bài tập E — Ứng dụng Clock.offset

Dịch `Clock.fixed(10:20Z)` lên 5 phút thì E005 eventAt10:23 còn là future không?

**Đáp án E:** Ở as-of **10:25Z**, E005 **không còn future** theo allowance60s, nhưng **vẫn ngoài business window**. Phải tạo run/revision/as-of mới, không overwrite kết quả lịch sử tại10:20.

### 38.6. Bài tập F — E009 late hay high latency?

E009 eventAt10:04Z, receivedAt10:17Z, cutoff10:15Z, maxLatency5m.

**Đáp án F:** **Cả hai**: lag13m >5m và received sau cutoff2m. Event time vẫn trong window và không future. E009 tạo **2 temporal FAIL occurrences** nhưng chỉ một unique failed event.

### 38.7. Bài tập G — E010 clock skew

E010 eventAt10:05Z, receivedAt10:01Z. Cho phép early-skew tối đa30s.

**Đáp án G:** Lag=-4m, nhỏ hơn -30s nên **NEGATIVE_CLOCK_SKEW FAIL**. Không thay lag âm bằng 0 hoặc tự sửa event time. Kiểm source timezone/clock synchronization.

### 38.8. Bài tập H — Event time NULL

E006 received đúng hạn nhưng eventAt=NULL. Những rules nào PASS/FAIL/N/A?

**Đáp án H:** Present FAIL; InWindow N/A; NotFuture N/A; Cutoff PASS; Lag N/A. Event bị quarantine do missing required event time, không bị coi là hoàn toàn hợp lệ.

### 38.9. Bài tập I — Cửa sổ ngoài scope

E007 eventAt09:59Z, receivedAt10:12Z. Duration giữa hai timestamps là13m. Rule lag của fixture có FAIL không?

**Đáp án I:** **N/A** vì `eventAt` ngoài window `[10:00,10:10)`; `EVENT_IN_WINDOW` đã FAIL. Nếu cần global lateness rule, tạo metric riêng với population/rule ID/denominator riêng.

### 38.10. Bài tập J — Tổng RuleResults

Có 10 unique events và 5 rules; expected PASS36/FAIL8/N/A6.

**Đáp án J:** Có **50 results**, `36+8+6=50`. N/A không được tính thành PASS. Nếu kết quả chỉ có49, phải đánh `MISSING_REQUIRED_RULE_RESULT` chứ không chấp nhận event thiếu rule.

### 38.11. Bài tập K — Distinct failed events

E005 và E009 mỗi event2 failures; E006/E007/E008/E010 mỗi event1 failure.

**Đáp án K:** Tổng **8 rule violation occurrences**, nhưng chỉ **6 distinct quarantined events**. Failure events rate=6/10=60%, không phải8/10.

### 38.12. Bài tập L — On-time vs eventual completeness

Verified expected12, receivedBeforeCutoff9, receivedByAsOf10.

**Đáp án L:** On-time `9/12=75%`; as-of `10/12≈83.3333%`; missed-at-cutoff count3, still-missing-as-of count2; one observed late E009. Không gán ID/amount cho hai missing source events.

### 38.13. Bài tập M — LocalDateTime không offset

Nguồn ghi `2026-12-10 17:00:00` nhưng không cung cấp zone. Developer tự gọi `toInstant(UTC)`.

**Đáp án M:** Không có đủ thông tin để suy UTC. Cần source timezone/offset contract và DST ambiguity policy; nếu chưa có, trả `TIMEZONE_UNSPECIFIED/UNKNOWN` hoặc validation failure theo policy, không gán sai epoch.

### 38.14. Bài tập N — DST gap

`America/New_York`, local `2026-03-08T02:30`. Source schedule muốn đúng giờ ấy.

**Đáp án N:** Local timestamp không tồn tại (zero valid offsets). Với strict policy **reject/raise `DST_GAP_LOCAL_TIME`**; nếu lịch đã phê duyệt shift, resolve và ghi policy/version. Không âm thầm chọn 03:30 rồi coi source đúng giờ 02:30.

### 38.15. Bài tập O — DST overlap

`America/New_York`, local `2026-11-01T01:30`.

**Đáp án O:** Có **hai** valid offsets/-04/-05 tương ứng hai Instants. Cần offset/fold/source proof, hoặc `AMBIGUOUS_LOCAL_TIME`; không tự chọn và tuyên bố authoritative ordering.

### 38.16. Bài tập P — Ngày địa phương khác UTC

Một eventAt là `2026-12-10T18:00:00Z`. `Asia/Ho_Chi_Minh` calendar date nào?

**Đáp án P:** **2026-12-11**, vì +07 là 01:00 ngày sau. UTC date vẫn 2026-12-10. Business date partition theo địa phương phải dùng `instant.atZone(zone).toLocalDate()`.

### 38.17. Bài tập Q — Count accepted facts

Accepted E001–E004; amount 1000,2000,3000,4000 VND. Có thể phát Finance full settlement READY?

**Đáp án Q:** Accepted-only facts **4 keys/10000 VND** và có thể đạt parity PASS. Nhưng source expected12/observed10, on-time9/12 và còn6 quarantined events; **Finance BLOCK** theo full-source hard gates.

### 38.18. Bài tập R — Chọn Duration hay Period?

Tính deadline “5 phút sau cutoff”, và lịch “17:00 ngày làm việc tiếp theo”.

**Đáp án R:** “5 phút” dùng `Duration.ofMinutes(5)` trên Instant. “17:00 ngày làm việc kế” dùng `LocalDate/BusinessCalendar/ZoneId` và holiday rules rồi đổi thành Instant; không `plus(Duration.ofDays(1))` để giả một ngày làm việc.

### 38.19. Bài tập S — SQL/Java precision mismatch

Java giữ `10:15:00.000000001Z`, DB lưu timestamp ở precision microsecond, khi đọc lại có thể ra `10:15:00Z`. Một rule cutoff inclusive sẽ thay kết quả?

**Đáp án S:** Có thể. Contract cần precision/rounding policy và pre/post-serialization boundary tests; không được thay input bằng giá trị đã làm tròn một cách vô hình. Hard gate áp trên authoritative representation đã duyệt và giữ raw evidence.

### 38.20. Bài tập T — Thiết kế reviewable rule

Một nhóm đề xuất `boolean isLate = receivedAt.isAfter(Instant.now())` và nếu false thì READY.

**Đáp án T:** Sai vì so receivedAt với giờ hiện tại không phải cutoff, thiếu context, không xét eventAt/window/lag/skew, manifest/source completeness, rule versions và consumer contract. Cần:
- injected `Clock` để capture as-of;
- source cutoff schedule version và half-open event window;
- required timestamp/zone/parse rules;
- event lag negative/positive thresholds với applicability;
- source expected manifest vs cutoff/as-of observed;
- per-rule outcomes/reasons, unique failed events và decisions;
- accepted-to-fact exact parity;
- consumer-specific readiness gate.
Fixture phải ra **36 PASS/8 FAIL/6 N/A; accepted4/quarantine6; on-time9/12; Finance BLOCK**, không phải một boolean thành công.

## 39. Runbook vận hành kiểm soát thời gian bằng Java

1. **Chốt clock semantics:** eventAt, receivedAt, processing, cutoff, as-of, publishedAt.
2. **Chốt source timezone/format:** timestamp with offset hoặc declared zone, precision và ambiguity policy.
3. **Chốt window:** `[startInclusive,endExclusive)`, grain, partition và source event identity.
4. **Chốt source manifest:** expected unique, closed/verified, partitions, cutoff và schedule version.
5. **Chốt rules:** future allowance, max positive lag, tolerated negative skew, missing timestamp severity.
6. **Tạo immutable `EvaluationContext`:** chụp `asOf` từ injected `Clock` một lần.
7. **Đọc canonical events:** giữ delivery attempts, same-ID conflicts và source evidence riêng.
8. **Parse typed timestamps:** không mặc định local = UTC, không biến parse error thành now/EPOCH.
9. **Resolve DST:** gap/overlap theo source-authoritative policy, version/timezone.
10. **Kiểm eventAt presence:** missing required event time phải FAIL.
11. **Kiểm business window:** đúng inclusive/exclusive boundary.
12. **Kiểm future timestamp:** từ context as-of và allowance.
13. **Kiểm received cutoff:** independently from event lag.
14. **Kiểm lag có điều kiện:** chỉ eligible event time, giữ signed lag.
15. **Ghi `CheckResult`:** outcome/status/reason, source/rule/as-of/evidence.
16. **Đếm outcomes và unique events:** không cộng overlapping violations thành record counts.
17. **Đối soát manifest→observed:** on-time vs eventual coverage, unexpected partitions.
18. **Ra `RowDecision`:** ACCEPTED/QUARANTINED/PENDING, fail-closed trên hard rules.
19. **Vật hóa accepted-only fact:** unique IDs, amount/currency và event-time evidence.
20. **Đối soát exact parity:** accepted IDs/time/values/currency vs facts.
21. **Áp consumer gate:** full-source, timeliness, critical data, privacy, approvals.
22. **Lưu immutable observation:** snapshot/manifest/as-of/versions, audit và restricted evidence.
23. **Giám sát monitor:** missing measurements, source schedule gaps, skew, late and future.
24. **Reprocess có authority:** correction/replay/revision, giữ historical SLA breaches.
25. **Regression:** fixed clocks, offset clocks, boundary nanos, DST, nullable, SQL/Java equivalence.
26. **Không tự chạy STEP6 QA trong STEP4:** sau khi viết/đọc lại cần chuyển giai đoạn theo điều phối.

### 39.1. Scorecard fixture

```text
Dataset / tenant / source  order_events / T1 / ORDER_API
Source snapshot           source-W0-v1
Run                       dq-time-W0-v1
Event window              [10:00Z, 10:10Z)
Source cutoff             10:15Z
Evaluation as-of          10:20Z
Manifest                  CLOSED, VERIFIED

Source:
  expected unique         12
  received by cutoff       9 (75%)
  received by as-of       10 (83.3333%)
  missed cutoff by count   3
  still missing by count   2
  observed late arrivals   1

Timestamp rules:
  checks                  50
  PASS                    36
  FAIL                     8
  NOT_APPLICABLE           6
  unique invalid events    6

Issues:
  E005 outside window + future
  E006 missing eventAt
  E007 before window
  E008 exactly endExclusive
  E009 late cutoff + high latency
  E010 negative clock skew

Decisions:
  ACCEPTED                 4 (E001-E004)
  QUARANTINED              6 (E005-E010)

Accepted-only facts:
  unique accepted keys     4
  sum VND minor        10000
  exact key/time/value parity PASS

Finance:
  full-source readiness    BLOCK
  causes                   source gap, cutoff breach,
                           critical temporal failures
```

## 40. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| `Instant.now()` gọi trong từng rule | Test flaky, as-of khác nhau | Inject Clock, capture once |
| Dùng `Clock.systemDefaultZone()` như UTC | Phụ thuộc host | `Clock.systemUTC()` cho UTC, zone rõ khi cần |
| So timestamp bằng String | Thứ tự sai khi offsets khác | Parse typed Instant |
| Tự gắn UTC cho LocalDateTime | Sai event timeline | Source zone/offset contract |
| Chỉ lưu local timestamp, bỏ offset | Không resolve DST | Persist offset/zone evidence |
| Dùng ZoneOffset cố định cho vùng DST | Sai theo mùa | `ZoneId` + tzdb/policy |
| Mặc định gap/overlap tự resolve | Sai SLA/ordering | Strict explicit resolution |
| `start<=event<=end` liên tiếp | Đếm kép end boundary | Half-open interval |
| Truncate nanos trước gate | Thay kết quả ranh giới | Precision contract |
| Dùng Period thay Duration cho lag | Sai elapsed | Duration |
| Dùng Duration 24h thay calendar day | Sai quanh DST | LocalDate/ZoneId/Period |
| Dùng System.nanoTime làm event timestamp | Không có UTC epoch | Instant cho time facts |
| Dùng wall clock để đo CPU chính xác | Clock adjustment | Monotonic timing |
| Nhầm eventAt với receivedAt | Late detection sai | Hai trường và hai rules |
| Đánh eventAt NULL là zero lag | Missing bị che | Requiredness FAIL/N/A dependent |
| Lấy now thay parse error | Bịa thời gian | ParseResult + evidence |
| Dùng Instant.EPOCH làm sentinel | False stale event | Typed missing/error |
| Negative lag đổi thành 0 | Che clock skew | Signed lag metric |
| Lag>0 luôn coi PASS | Bỏ high-latency SLA | Max threshold |
| Lag rule chạy trên ngoài-window timestamp | Cascading unrelated failures | Explicit applicability |
| Đếm N/A như PASS | Quality rate đẹp giả | Separate outcome |
| Cộng 8 FAIL thành 8 events lỗi | Double-count E005/E009 | Distinct event keys |
| Tính source completeness từ observed | 100% giả | Verified expected manifest |
| Dùng raw attempts làm unique source count | Retry làm phồng | Canonical event IDs |
| Coi as-of10/12 là on-time | Che cutoff breach | Separately9/12 |
| Sửa historical cutoff metric sau late arrivals | Che SLA vi phạm | Immutable observation/new revision |
| Dùng source missing count làm IDs | Bịa source data | Count only without key inventory |
| Không kiểm unexpected partition | False complete | Two-way inventory/reconciliation |
| Lịch ngày làm việc bỏ holidays | Deadline sai | Versioned BusinessCalendar |
| Dùng default server timezone | Trôi theo deploy | Declared ZoneId |
| Không pin tzdb/schedule/rule version | Replay drift | Immutable context |
| `TIMESTAMPTZ` so text hiển thị | Session zone khác | Compare instants |
| SQL NULL`lag_ok` thành FALSE | Nhầm N/A/FAIL | Applicability semantics |
| Tính p95 trên accepted-only nhưng báo toàn nguồn | Selection bias | Scope/exclusions |
| Collector không chạy nên 0 late | Dashboard xanh giả | MISSING_MEASUREMENT |
| Chỉ kiểm fact count/sum | Missing/extra key bù trừ | Exact parity |
| Fact parity PASS nên Finance READY | Source còn thiếu và quarantine | Consumer hard gates |
| Trả PASS khi calendar ref timeout | Che dependency | UNKNOWN/ERROR |
| Waiver mutate original FAIL | Mất audit | Separate approved exception |
| Test dùng Thread.sleep | Flaky, chậm | Clock.fixed/offset |
| Thay ngưỡng mà giữ rule version | Metric trends sai | Version and rerun |
| Bỏ audit raw time khi sửa | Không thể RCA | Immutable raw/provenance |

## 41. Ghi nhớ

**Kiểm tra thời gian với `java.time` và `Clock` có thể thay thế** không chỉ là xem timestamp có parse được hay không. Cần xác định **ý nghĩa của timestamp, đơn vị đo, timezone/offset, cửa sổ nửa mở, cutoff, nguồn đồng hồ, as-of, lịch làm việc, độ trễ và chính sách future/skew**. Sử dụng **`Instant` để so các thời điểm**, **`Duration` để đo elapsed time**, **`LocalDate/ZonedDateTime/ZoneId` cho lịch địa phương**, và **`Clock.fixed/offset` để unit tests tái lập mà không sleep**. DST gap/overlap và local time không offset phải được resolve theo hợp đồng, không gán ngầm một Instant có thể sai.

Fixture cho thấy **12 sự kiện nguồn kỳ vọng**, **9 nhận đúng hạn**, **10 quan sát được đến as-of**; on-time completeness **75%**, eventual/as-of completeness **83,3333%**. Trên 10 events có **50 rule observations = 36 PASS + 8 FAIL + 6 N/A**, tương ứng **6 distinct quarantined events và 4 accepted**. Bốn accepted facts có **10.000 VND** với key/time/value parity PASS, nhưng **Finance full-source readiness vẫn BLOCK** vì source gap và các temporal hard failures.

Một pipeline Data Quality đáng tin phải **giữ nguyên observation tại cutoff**, báo các nguồn thiếu độc lập với field thiếu, phân loại event time/out-of-window/future/late/skew có bằng chứng, theo dõi collector health và re-evaluate bằng **nguồn, quy tắc, lịch và as-of có phiên bản**. **Test chạy thành công không phải bằng chứng dữ liệu đã sẵn sàng sử dụng.**
