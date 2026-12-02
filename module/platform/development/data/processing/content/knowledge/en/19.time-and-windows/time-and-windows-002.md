# Chọn dấu thời gian phù hợp với ý nghĩa nghiệp vụ

## 1. Vì sao dấu thời gian không chỉ là một trường `timestamp`?

Trong module **DATA_PROCESSING**, dữ liệu có thể được đọc từ collection, tệp, truy vấn hoặc nguồn sự kiện; sau đó chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc các hệ thống batch, streaming và xử lý phân tán. Nhiều bước cần một dấu thời gian: phân loại giao dịch theo ngày, tìm bản ghi mới nhất, xác định cửa sổ 5 phút, đo độ trễ xử lý, join dữ liệu tham chiếu theo hiệu lực hoặc xây dựng báo cáo kiểm toán.

Vấn đề là một bản ghi thường có **nhiều thời điểm hợp lệ nhưng khác ý nghĩa**. Ví dụ một khoản thanh toán xảy ra lúc 23:59 theo giờ Việt Nam, tới broker lúc 00:01 ngày hôm sau và được một worker xử lý lúc 00:05. Nếu dùng thời điểm worker xử lý để tính doanh thu theo ngày, khoản tiền sẽ bị đẩy sang ngày hôm sau mặc dù nó phát sinh trước nửa đêm.

**Chọn timestamp đúng nghĩa nghiệp vụ** là chọn sự kiện thời gian trả lời đúng câu hỏi:

- *Giao dịch thực tế xảy ra khi nào?* — thời điểm phát sinh (event time).
- *Hệ thống nhận được dữ liệu khi nào?* — thời điểm thu nhận (ingestion/received time).
- *Pipeline thực hiện phép tính khi nào?* — thời điểm xử lý (processing time).
- *Thay đổi được nguồn xác nhận/commit khi nào?* — thời điểm giao dịch nguồn (commit/recorded time).
- *Quy tắc, giá hoặc trạng thái có hiệu lực từ khi nào?* — thời điểm hiệu lực (effective/valid time).
- *Khoản tiền thuộc ngày kinh doanh nào?* — ngày nghiệp vụ theo múi giờ và quy tắc cutoff.

Nếu tất cả các khái niệm này bị gộp vào một trường `timestamp`, việc xử lý có thể **chạy không lỗi nhưng sai báo cáo, sai thứ tự, sai cửa sổ hoặc sai lịch sử**.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt event time, ingestion time, processing time, source commit time, valid/effective time và business date.
2. Chọn trường thời gian đúng cho các bài toán **báo cáo, giám sát, CDC, temporal join, dedup và streaming window**.
3. Sử dụng Java 17 `java.time`: `Instant`, `OffsetDateTime`, `ZonedDateTime`, `LocalDate`, `Duration`, `Clock`.
4. Chuẩn hóa timestamp và đơn vị epoch/precision mà không làm mất thông tin về offset hoặc múi giờ nguồn khi cần.
5. Xử lý đúng ranh giới ngày, timezone, quy tắc cutoff và chuyển giờ mùa hè (DST).
6. Thiết kế event-time window, watermark, allowed lateness, correction/retraction và state TTL phù hợp.
7. Kiểm chứng bằng ví dụ Java Collections/Stream API, đối soát batch/streaming và ma trận test các tình huống biên.

## 2. Phân loại các dấu thời gian thường gặp

| Thuật ngữ | Ý nghĩa | Ai tạo hoặc biết rõ? | Trường ví dụ |
| --- | --- | --- | --- |
| **Event time** | Lúc sự kiện nghiệp vụ thực sự xảy ra theo hợp đồng nguồn | Producer/thiết bị/hệ thống phát sinh | `occurredAt`, `paidAt`, `measurementAt` |
| **Ingestion/received time** | Lúc một thành phần nhận bản ghi vào hệ thống | Gateway, broker, ingest worker | `receivedAt`, `ingestedAt` |
| **Processing time** | Lúc operator/worker thực hiện một hành động xử lý | Runtime xử lý | `processedAt`, đồng hồ worker |
| **Source commit time** | Lúc thay đổi được giao dịch nguồn xác nhận | Database/CDC source | `committedAt`, metadata CDC |
| **Source log position** | Vị trí thay đổi trong log, có thể dùng để quyết định thứ tự trong miền nguồn | Database/broker | LSN, binlog position, topic-partition-offset |
| **Valid/effective time** | Lúc một quy tắc/giá/thuộc tính có hiệu lực trong nghiệp vụ | Hợp đồng nghiệp vụ hoặc hệ master data | `validFrom`, `effectiveFrom`, `validTo` |
| **Recorded/system time** | Lúc một phiên bản dữ liệu được ghi nhận vào hệ quản lý lịch sử | Hệ lưu trữ/audit | `recordedAt`, `systemFrom` |
| **Business date** | Ngày/kỳ kinh doanh chứa giao dịch theo zone và cutoff | Hàm nghiệp vụ có version | `businessDate` |
| **Observed time** | Lúc dữ liệu được hệ theo dõi/đọc thấy trong một ngữ cảnh | Observer/monitor | `observedAt` |

**Source log position không phải timestamp**; nó thường quan trọng hơn timestamp khi phải phát lại CDC theo thứ tự commit. Trong một nguồn phân vùng, offset chỉ có thứ tự bên trong **partition** tương ứng; không được so trực tiếp offset của hai partition rồi kết luận sự kiện nào mới hơn trên toàn hệ thống.

Một số nguồn chỉ cung cấp một hoặc hai trường trên. Khi đó phải ghi rõ **giả định và độ tin cậy**, không tự coi `createdAt`, `updatedAt` hay thời điểm đọc dữ liệu là event time.

### 2.1. Một sự kiện có thể có nhiều thời gian

Giả sử thanh toán `e-1`:

~~~json
{
  "eventId": "e-1",
  "customerId": "A",
  "currency": "USD",
  "amount": "10.00",
  "occurredAt": "2026-11-29T16:50:00Z",
  "receivedAt": "2026-11-29T16:50:03Z",
  "processedAt": "2026-11-29T17:15:00Z",
  "sourceCommitAt": "2026-11-29T16:50:01Z",
  "businessZone": "Asia/Ho_Chi_Minh",
  "schemaVersion": "payment-event-v2"
}
~~~

Thời điểm phát sinh UTC `16:50` tương ứng **23:50 ngày 29/11/2026** tại Việt Nam. Thời điểm xử lý UTC `17:15` tương ứng **00:15 ngày 30/11/2026**.

Nếu báo cáo “doanh thu theo ngày khách thanh toán” chọn `processedAt`, bản ghi có thể vào **30/11**; nếu chọn `occurredAt` và zone Việt Nam, nó thuộc **29/11**. Hai kết quả đều tính được, nhưng chỉ một kết quả khớp định nghĩa nghiệp vụ giả định ở đây.

`sourceCommitAt` có thể đến sau `occurredAt`, trước hoặc sau `receivedAt` tùy hệ thống và đường truyền; không mặc định mọi đồng hồ đồng bộ tuyệt đối.

## 3. Chọn dấu thời gian bằng câu hỏi nghiệp vụ

Bảng quyết định dưới đây là điểm xuất phát, không thay thế hợp đồng của hệ thống:

| Nhiệm vụ | Thời điểm nên cân nhắc | Vì sao |
| --- | --- | --- |
| Doanh thu theo lúc khách thanh toán | `paidAt/occurredAt` được nguồn xác thực | Gắn với thời điểm phát sinh giao dịch |
| Báo cáo kế toán theo ngày ghi sổ | `postedAt` hoặc ngày hạch toán đã được phê duyệt | Ngày kế toán có thể khác lúc khách thực hiện |
| Đơn hàng theo ngày đặt | `orderCreatedAt` theo hợp đồng | Không bị ngày xử lý lại làm đổi kỳ |
| Tồn kho “được ghi nhận vào hệ lúc nào” | `recordedAt` hoặc commit timestamp | Trả lời lịch sử hệ thống biết gì khi nào |
| Bảng giá có hiệu lực tại lúc bán | `sale.occurredAt` so với `price.validFrom/validTo` | Chọn đúng phiên bản giá theo thời gian hiệu lực |
| Tìm thay đổi mới nhất của một hàng CDC | Source revision/commit sequence/log position | Event time có thể cũ trong một correction mới |
| Đo thời gian giao hàng | `deliveredAt - shippedAt` | Đo hai mốc nghiệp vụ nhất quán |
| Đo độ trễ nguồn → ingest | `receivedAt - occurredAt` | Có thể ảnh hưởng bởi lệch đồng hồ nguồn |
| Đo thời gian xử lý trong worker | Monotonic elapsed timer | Tránh lệch khi đồng hồ hệ thống được điều chỉnh |
| Báo cáo cửa sổ 5 phút theo sự kiện | Event time + window semantics | Late event vẫn thuộc cửa sổ phát sinh |
| Rate limit/timeout kỹ thuật | Processing/monotonic time | Dựa vào tiến trình hiện tại thay vì thời gian sự kiện |
| Audit “lúc nào sửa bản ghi” | `sourceCommittedAt` + log position/version | Gắn với thứ tự ghi nhận có thẩm quyền |
| Phân tích hiệu lực hợp đồng | `effectiveFrom/effectiveTo` | Không đồng nhất ngày tạo bản ghi với ngày có hiệu lực |

**Ví dụ về payment:** “ngày khách bấm trả tiền”, “ngày cổng thanh toán xác nhận” và “ngày kế toán ghi sổ” có thể khác nhau. Trước khi tạo `businessDate`, người triển khai phải chọn rõ **mốc nào có thẩm quyền**; một trường `eventTime` chung không thể tự trả lời cả ba câu hỏi.

### 3.1. Hợp đồng timestamp cần trả lời gì?

Mỗi trường thời gian nên nêu:

- **Định nghĩa nghiệp vụ:** sự kiện nào tạo ra thời điểm này?
- **Nguồn sự thật:** producer, DB, gateway hay clock của worker?
- **Kiểu dữ liệu:** instant toàn cục, ngày lịch, thời gian địa phương hoặc khoảng thời gian?
- **Đơn vị/độ chính xác:** ISO-8601 UTC, epoch millis, micros, nanos; precision tối đa.
- **Timezone/offset:** lưu timezone vùng hay chỉ offset? Có cần giữ zone gốc?
- **Null và fallback:** thiếu timestamp có bị reject, quarantine hay dùng thời điểm nhận với cờ chất lượng?
- **Tính bất biến:** correction có được thay thời điểm không và phải phát version/retraction thế nào?
- **Thứ tự:** trường có được dùng để so phiên bản hay chỉ mô tả sự kiện?
- **Phạm vi dùng:** ngày nghiệp vụ, cửa sổ, TTL, SLA, join hay kiểm toán?
- **Policy/version:** thay timezone, cutoff hoặc parser có cần backfill không?

Nếu source không cung cấp event time đáng tin cậy, có thể dùng ingestion time làm **proxy** cho một báo cáo đã được định nghĩa là báo cáo theo thời điểm nhận; nhưng phải ghi rõ giới hạn chứ không đặt tên `occurredAt` cho thời gian đo tại gateway.

## 4. Tình huống xuyên suốt: giao dịch qua ranh giới ngày Việt Nam

Giả sử bốn sự kiện USD đã qua validate và dedup, và hợp đồng yêu cầu báo cáo theo **thời điểm giao dịch phát sinh**, với ngày kinh doanh bắt đầu lúc 00:00 tại `Asia/Ho_Chi_Minh`.

| eventId | occurredAt (UTC) | receivedAt (UTC) | Amount (USD) | Business date VN |
| --- | --- | --- | ---: | --- |
| `e-1` | 29/11 16:50:00 | 29/11 16:50:03 | 10.00 | 29/11 |
| `e-2` | 29/11 16:59:59 | 29/11 17:00:20 | 20.00 | 29/11 |
| `e-3` | 29/11 17:00:01 | 29/11 17:00:04 | 5.00 | 30/11 |
| `e-4` | 29/11 16:58:00 | 29/11 17:12:00 | 7.00 | 29/11 |

Tất cả thời điểm trong bảng đều thuộc năm **2026**. Vì Việt Nam ở UTC+07:00, mốc **17:00:00Z ngày 29/11/2026** là **00:00:00 ngày 30/11/2026** theo giờ Việt Nam.

Kết quả đúng theo hợp đồng event time:

| Ngày kinh doanh | eventId | Count | Tổng USD |
| --- | --- | ---: | ---: |
| 29/11/2026 | e-1, e-2, e-4 | 3 | **37.00** |
| 30/11/2026 | e-3 | 1 | **5.00** |
| **Toàn bộ** | | **4** | **42.00** |

Nếu nhóm theo `receivedAt`, `e-2` và `e-4` có thể bị chuyển sang ngày **30/11**, dù giao dịch đã phát sinh ngày 29/11. Đây là sai lệch nghiệp vụ chứ không phải lỗi cộng tiền.

### 4.1. Bản ghi e-4 đến muộn bao nhiêu?

`e-4` phát sinh lúc 16:58:00Z và được nhận lúc 17:12:00Z, có độ trễ nguồn→nhận **14 phút** theo hai đồng hồ được cung cấp. Nhưng trong hệ thống streaming, **“late event” theo cửa sổ** không thể kết luận chỉ từ số phút delay: nó phụ thuộc **watermark hiện hành, allowed lateness và cách operator đóng cửa sổ**.

Nếu watermark của hệ thống đã vượt mốc kết thúc cửa sổ chứa `e-4`, bản ghi này có thể cần đi theo đường correction/side output, dù bản thân nó hợp lệ.

## 5. Chọn kiểu `java.time` đúng với bản chất dữ liệu

Java 17 cung cấp nhiều kiểu có ý nghĩa khác nhau. Không chọn `LocalDateTime` chỉ vì trông giống `yyyy-MM-dd HH:mm:ss`.

| Kiểu Java | Biểu diễn | Khi phù hợp | Điều không tự biết |
| --- | --- | --- | --- |
| `Instant` | Một thời điểm trên timeline UTC | Event/ingest/commit timestamp đã xác định | Timezone hiển thị hay ngày nghiệp vụ |
| `OffsetDateTime` | Ngày giờ + offset như `+07:00` | Nguồn cần giữ offset đã khai báo | Quy tắc lịch sử/tương lai của một vùng timezone |
| `ZonedDateTime` | Ngày giờ + `ZoneId` + offset theo quy tắc vùng | Hiển thị và phép tính lịch theo `Asia/Ho_Chi_Minh`, `Europe/Paris` | Ngữ nghĩa nghiệp vụ nếu chưa có quy tắc |
| `LocalDateTime` | Ngày và giờ **không có zone/offset** | Lịch biểu địa phương chưa gắn mốc timeline | Một instant duy nhất, nhất là khi DST |
| `LocalDate` | Ngày lịch không có giờ | Ngày kinh doanh/kỳ báo cáo | Instant bắt đầu ngày nếu chưa có zone/cutoff |
| `LocalTime` | Giờ-phút-giây không có ngày | Giờ bắt đầu ca/cutoff | Một thời điểm toàn cục |
| `Duration` | Thời lượng theo giây/nanos | Latency, elapsed, window 5 phút | Tháng/năm lịch |
| `Period` | Số năm, tháng, ngày theo lịch | Kỳ hạn “thêm một tháng” | Thời lượng giây cố định |
| `ZoneId` | Vùng timezone với quy tắc offset theo ngày | Chuyển instant thành ngày/giờ địa phương | Chính sách thời gian nghiệp vụ |
| `Clock` | Nguồn thời gian có thể inject | Ghi `processedAt` và test xác định | Event time đã xảy ra ở producer |

**Khuyến nghị:** nếu nguồn nói rõ một **thời điểm đã xảy ra**, chuẩn hóa để xử lý bằng `Instant`; giữ **original timestamp, offset/zone và chất lượng nguồn** khi có yêu cầu audit hoặc tái hiện. Nếu nguồn chỉ cho biết “ca mở lúc 08:00 mỗi ngày ở Paris”, đó là `LocalTime + ZoneId + lịch áp dụng`, không phải một `Instant` cố định.

### 5.1. Ví dụ chuyển Instant sang ngày kinh doanh

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant eventTime = Instant.parse("2026-11-29T16:50:00Z");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate eventDay = eventTime.atZone(zone).toLocalDate();
System.out.println(eventDay); // 2026-11-29

LocalDate utcDay = eventTime.atZone(
    ZoneId.of("UTC")).toLocalDate();
System.out.println(utcDay); // 2026-11-29

Instant another = Instant.parse("2026-11-29T17:00:01Z");
System.out.println(another.atZone(zone).toLocalDate());
// 2026-11-30
~~~

Hai event có UTC date giống nhau vẫn có thể thuộc **hai ngày kinh doanh khác nhau** ở Việt Nam.

### 5.2. Vì sao `LocalDateTime` không tự là timestamp?

`LocalDateTime.parse("2026-11-29T01:30:00")` chỉ mô tả mặt đồng hồ và ngày; không có offset hay `ZoneId` nên chưa xác định một điểm duy nhất trên timeline. Khi ghép với vùng có DST, cùng local time có thể:

- **Không tồn tại** nếu đồng hồ nhảy tiến.
- **Xuất hiện hai lần** nếu đồng hồ lùi.

Nếu dữ liệu được truyền là ISO-8601 có `Z` hoặc offset, hãy parse thành `Instant`/`OffsetDateTime` phù hợp, không bỏ offset rồi coi phần local là UTC.

## 6. Timezone, offset và giờ mùa hè (DST)

**Offset** là độ lệch UTC tại một thời điểm, ví dụ `+07:00`. **ZoneId** là tên vùng có tập quy tắc offset thay đổi theo lịch sử và có thể thay đổi trong tương lai. Dùng `ZoneOffset.ofHours(7)` phù hợp khi hợp đồng cam kết offset cố định; dùng `ZoneId.of("Asia/Ho_Chi_Minh")` phù hợp khi muốn diễn đạt **múi giờ của địa bàn**.

Các vùng khác có DST. Ví dụ ở `America/New_York`, ngày **08/03/2026** có khoảng `02:30` địa phương không tồn tại khi đồng hồ nhảy tới 03:00. Ngày **01/11/2026** có `01:30` địa phương xuất hiện hai lần với hai offset.

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.zone.ZoneRules;
import java.util.List;

ZoneId ny = ZoneId.of("America/New_York");
ZoneRules rules = ny.getRules();

LocalDateTime springGap =
    LocalDateTime.parse("2026-03-08T02:30:00");
List<ZoneOffset> gapOffsets =
    rules.getValidOffsets(springGap);
System.out.println(gapOffsets.size()); // 0: local time không tồn tại

LocalDateTime fallOverlap =
    LocalDateTime.parse("2026-11-01T01:30:00");
List<ZoneOffset> overlapOffsets =
    rules.getValidOffsets(fallOverlap);
System.out.println(overlapOffsets.size()); // 2: local time mơ hồ
~~~

Đây là minh họa quy tắc timezone đã biết; trong hệ thống thực tế phải dùng tzdb của môi trường triển khai và cập nhật nó theo chính sách.

### 6.1. Quy tắc xử lý thời điểm mơ hồ

Nếu dữ liệu nguồn chỉ có `LocalDateTime` tại một vùng có DST, hãy quy định:

- Với **gap**, từ chối, chuyển tới thời điểm hợp lệ tiếp theo hoặc dùng quy tắc nguồn rõ ràng.
- Với **overlap**, chọn offset cụ thể theo dữ liệu nguồn hoặc chính sách có chứng cứ.
- Khi không đủ thông tin để xác định một instant, ghi trạng thái `AMBIGUOUS_TIME` thay vì chọn bừa.
- Với lịch mở cửa/cutoff định kỳ, có quy tắc cho lần chuyển DST và kiểm thử.

`LocalDateTime.atZone(zone)` có quy tắc mặc định để xử lý gap/overlap; đó là hành vi của API, **không mặc nhiên là quyết định nghiệp vụ đúng**.

### 6.2. Ngày không luôn dài 24 giờ

Một **ngày lịch** ở vùng có DST có thể dài 23 hoặc 25 giờ. Vì vậy:

- “Cửa sổ 24 giờ kể từ instant X” có nghĩa là `Duration.ofHours(24)`.
- “Cả ngày 01/11 tại New York” có nghĩa `[startOfDay(day,zone),startOfDay(nextDay,zone))` và có thể dài 25 giờ.
- “Tháng sau cùng ngày lịch” cần `Period`/phép toán lịch, không phải `30 × 24` giờ.

Không dùng `eventTime.truncatedTo(DAYS)` theo UTC để suy ngày kinh doanh ở mọi vùng.

## 7. Ngày nghiệp vụ và giờ chốt (business cutoff)

Nhiều doanh nghiệp không chốt ngày vào 00:00. Ví dụ ca vận hành bắt đầu **06:00**; giao dịch lúc 02:00 ngày 30/11 theo giờ địa phương có thể vẫn thuộc **ngày nghiệp vụ 29/11**.

Hàm đơn giản khi cutoff là một `LocalTime` cố định trong zone:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

static LocalDate businessDate(
        Instant instant, ZoneId zone, LocalTime cutoff) {
    ZonedDateTime local = instant.atZone(zone);
    LocalDate day = local.toLocalDate();
    return local.toLocalTime().isBefore(cutoff)
        ? day.minusDays(1)
        : day;
}
~~~

Ví dụ:

~~~java
ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");
LocalTime start = LocalTime.of(6, 0);

Instant at0200Local =
    Instant.parse("2026-11-29T19:00:00Z");
System.out.println(
    businessDate(at0200Local, vietnam, start));
// 2026-11-29, dù local calendar date là 2026-11-30

Instant at0700Local =
    Instant.parse("2026-11-30T00:00:00Z");
System.out.println(
    businessDate(at0700Local, vietnam, start));
// 2026-11-30
~~~

**Chú ý:** hàm minh họa giả định cutoff dạng giờ địa phương được phép áp dụng nhất quán. Nếu cutoff rơi vào giờ thiếu/trùng do DST, nếu lịch kinh doanh thay đổi theo ngày lễ hoặc nếu có lịch ca riêng cho từng cửa hàng, cần một **business calendar** và chính sách rõ ràng hơn.

### 7.1. Ngày nghiệp vụ khác ngày ghi sổ

Một giao dịch phát sinh ngày 29/11 có thể được ghi sổ ngày 30/11 theo quy định kế toán hoặc lịch đóng sổ. Nếu báo cáo là “doanh thu theo ngày ghi sổ”, phải dùng **posting date** có thẩm quyền, không tự tính từ `occurredAt` bằng timezone.

Nên đặt tên trường có ý nghĩa:

~~~text
occurredAt        : instant của giao dịch nghiệp vụ
postedAt          : instant ghi sổ, nếu có
businessDate      : ngày doanh thu theo quy tắc nghiệp vụ
accountingDate    : ngày hạch toán chính thức
receivedAt        : instant hệ ingest nhận
processedAt       : instant worker xử lý
businessTimePolicyVersion : phiên bản zone/cutoff/calendar
~~~

## 8. Chuẩn hóa timestamp, epoch unit và độ chính xác

Nhiều nguồn gửi timestamp dưới dạng số nguyên, nhưng **số nguyên không tự mang đơn vị**.

| Biểu diễn | Ý nghĩa | Chú ý |
| --- | --- | --- |
| `2026-11-29T17:00:00Z` | ISO-8601 UTC instant | Rõ ràng trên timeline |
| `2026-11-30T00:00:00+07:00` | ISO-8601 với offset | Cùng instant như dòng trên |
| Epoch seconds | Số giây từ Unix epoch | Khác milliseconds đúng hệ số 1.000 |
| Epoch milliseconds | Số mili-giây từ Unix epoch | Dùng `Instant.ofEpochMilli` |
| Epoch microseconds | Số micro-giây từ Unix epoch | Cần tách giây/phần dư đúng |
| Epoch nanoseconds | Số nano-giây từ Unix epoch | `long` nano toàn epoch có miền năm hạn chế |
| Local datetime không zone | Lịch địa phương chưa chỉ rõ zone | Không phải instant duy nhất |

Ví dụ:

~~~java
import java.time.Instant;

long raw = 1_764_000_000L;
Instant secondsInterpretation = Instant.ofEpochSecond(raw);
Instant millisInterpretation = Instant.ofEpochMilli(raw);

System.out.println(secondsInterpretation);
System.out.println(millisInterpretation);
// Khác nhau rất lớn vì khác đơn vị.
~~~

**Không đoán đơn vị từ độ dài chuỗi** làm hợp đồng lâu dài: giá trị nhỏ, giá trị âm, timestamp lịch sử và các hệ khác có thể phá heuristic. Đơn vị phải nằm trong schema/tên trường/metadata nguồn.

### 8.1. Chuyển epoch microseconds, kể cả trước 1970

Phép chia thường `/ 1_000_000` có hành vi làm tròn về 0 khi số âm. Với timestamp trước epoch, cần phân rã bằng `floorDiv/floorMod`:

~~~java
import java.time.Instant;

static Instant fromEpochMicros(long epochMicros) {
    long seconds = Math.floorDiv(epochMicros, 1_000_000L);
    long micros = Math.floorMod(epochMicros, 1_000_000L);
    return Instant.ofEpochSecond(seconds, micros * 1_000L);
}

System.out.println(fromEpochMicros(-1L));
// 1969-12-31T23:59:59.999999Z
~~~

Khi chuyển precision từ nanos → millis, cần xác định **truncate hay round** và ảnh hưởng tới thứ tự, join, dedup, phạm vi cửa sổ. Hai sự kiện cách nhau vài microsecond có thể rơi vào cùng millisecond sau làm tròn; không mặc định dùng timestamp đã giảm precision làm unique key.

### 8.2. Tính chất của đồng hồ nguồn

Ngay cả timestamp ISO-8601 hoàn chỉnh cũng có thể **sai thực tế** nếu producer đồng hồ lệch, thiết bị offline hay người dùng sửa giờ thủ công. Cần:

- Kiểm tra timestamp xa bất thường so với `receivedAt`.
- Xác định ngưỡng lỗi tương lai/quá khứ theo nguồn.
- Lưu chất lượng nguồn, clock synchronization status nếu có.
- Không âm thầm thay mọi `occurredAt` “kỳ lạ” bằng `Instant.now()` rồi vẫn gọi đó là event time.

## 9. Ví dụ Java 17: nhóm theo event time, không theo thời điểm nhận

Ví dụ đầy đủ dưới đây có thể chạy trên **Java 17+**. Nó dùng `Instant` cho cả hai dấu thời gian, `ZoneId` để chọn ngày nghiệp vụ và `BigDecimal` để tổng hợp chính xác theo currency.

Hợp đồng:

- Các sự kiện đã được validate và dedup theo `eventId` ở bước trước.
- `amount` không âm, scale 2 và chỉ hỗ trợ USD trong ví dụ.
- Business day bắt đầu 00:00 ở `Asia/Ho_Chi_Minh`.
- `receivedAt` chỉ phục vụ theo dõi độ trễ, **không quyết định nhóm doanh thu**.
- Dùng `Clock.fixed` để minh họa thời điểm worker quan sát, không gắn nó vào khóa nghiệp vụ.

~~~java
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class BusinessTimestampExample {

    record Payment(
        String eventId,
        Instant occurredAt,
        Instant receivedAt,
        String currency,
        BigDecimal amount
    ) {}

    record BusinessKey(LocalDate date, String currency) {}

    record Summary(long count, BigDecimal total) {
        Summary merge(Summary other) {
            return new Summary(
                Math.addExact(count, other.count()),
                total.add(other.total())
            );
        }
    }

    static Payment payment(
            String id, String occurred, String received,
            String amount) {
        Payment p = new Payment(
            id,
            Instant.parse(occurred),
            Instant.parse(received),
            "USD",
            new BigDecimal(amount)
        );
        validate(p);
        return p;
    }

    static void validate(Payment p) {
        Objects.requireNonNull(p, "payment");
        if (p.eventId() == null || p.eventId().isBlank()
                || p.occurredAt() == null
                || p.receivedAt() == null
                || !"USD".equals(p.currency())
                || p.amount() == null
                || p.amount().scale() != 2
                || p.amount().signum() < 0) {
            throw new IllegalArgumentException("Invalid payment");
        }
    }

    static LocalDate businessDate(
            Instant time, ZoneId zone) {
        return time.atZone(zone).toLocalDate();
    }

    static Map<BusinessKey, Summary> summarize(
            List<Payment> payments, ZoneId zone) {
        return payments.stream().collect(Collectors.toMap(
            p -> new BusinessKey(
                businessDate(p.occurredAt(), zone),
                p.currency()),
            p -> new Summary(1L, p.amount()),
            Summary::merge
        ));
    }

    public static void main(String[] args) {
        List<Payment> input = List.of(
            payment("e-1", "2026-11-29T16:50:00Z",
                "2026-11-29T16:50:03Z", "10.00"),
            payment("e-2", "2026-11-29T16:59:59Z",
                "2026-11-29T17:00:20Z", "20.00"),
            payment("e-3", "2026-11-29T17:00:01Z",
                "2026-11-29T17:00:04Z", "5.00"),
            payment("e-4", "2026-11-29T16:58:00Z",
                "2026-11-29T17:12:00Z", "7.00")
        );

        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Map<BusinessKey, Summary> result =
            summarize(input, zone);

        BusinessKey day29 =
            new BusinessKey(LocalDate.of(2026, 11, 29), "USD");
        BusinessKey day30 =
            new BusinessKey(LocalDate.of(2026, 11, 30), "USD");

        System.out.println(result.get(day29));
        // Summary[count=3, total=37.00]
        System.out.println(result.get(day30));
        // Summary[count=1, total=5.00]

        BigDecimal grandTotal = result.values().stream()
            .map(Summary::total)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        System.out.println(grandTotal); // 42.00

        Duration delayE4 = Duration.between(
            input.get(3).occurredAt(),
            input.get(3).receivedAt());
        System.out.println(delayE4.toMinutes()); // 14

        Clock testingClock = Clock.fixed(
            Instant.parse("2026-11-29T17:15:00Z"),
            ZoneOffset.UTC);
        System.out.println(testingClock.instant());
        // 2026-11-29T17:15:00Z: worker processing time,
        // không dùng để đổi businessDate.
    }
}
~~~

### 9.1. Điểm cần nắm từ ví dụ

- `Instant` lưu điểm trên timeline, không tự quyết định ngày báo cáo.
- `ZoneId` được truyền rõ ràng từ hợp đồng, không lấy `ZoneId.systemDefault()`.
- `BusinessKey` chứa **ngày nghiệp vụ + currency** để tránh cộng lẫn tiền tệ.
- `Collectors.toMap` hợp nhất count/sum theo ngày mà không giữ danh sách bản ghi trong mỗi nhóm.
- `Math.addExact` phát hiện tràn `long` trong count; `BigDecimal` giữ phép cộng thập phân.
- `Duration.between(occurredAt,receivedAt)` đo trễ được ghi nhận nhưng **không phải bộ đánh dấu late event của framework**.
- `Clock.fixed` giúp test có thể tái lập; không lạm dụng nó làm nguồn `occurredAt`.
- Ví dụ có `List` nhỏ và giả định dedup đã xong; production phải có cursor/partition/state/checkpoint và chính sách lỗi dữ liệu.

### 9.2. Nếu nhóm theo receivedAt thì sai khác thế nào?

Với dữ liệu trên, ngày VN của `receivedAt`:

- e-1 thuộc 29/11.
- e-2 thuộc 30/11.
- e-3 thuộc 30/11.
- e-4 thuộc 30/11.

Khi nhóm theo nhận dữ liệu, kết quả thành **29/11: 10.00 USD**, **30/11: 32.00 USD** — vẫn cộng đúng tổng 42.00 nhưng sai phân bổ ngày nghiệp vụ. Kiểm thử chỉ so **grand total** không đủ phát hiện lỗi chọn timestamp; cần đối soát theo **ngày, cửa sổ, đơn vị và tập sự kiện**.

## 10. Xử lý cửa sổ theo event time

Cửa sổ thời gian (*window*) cho phép tổng hợp các sự kiện trong một phạm vi. Chọn timestamp sai có thể khiến cả phép toán window sai ngay cả khi hàm `SUM` đúng.

### 10.1. Tumbling window 5 phút

Một cửa sổ nửa mở:

\[
W = [start,\ end)
\]

bao gồm instant `start` và loại instant đúng bằng `end`.

Ví dụ cửa sổ `[16:55:00Z, 17:00:00Z)` chứa e-2 lúc 16:59:59Z và e-4 lúc 16:58Z. e-3 lúc 17:00:01Z thuộc cửa sổ tiếp theo. Nếu chọn `receivedAt`, e-2 và e-4 chuyển sang những window khác.

Với tumbling window cố định có độ dài 300 giây, một cách xác định windowStart UTC:

~~~java
import java.time.Instant;

static Instant fiveMinuteWindowStart(Instant eventTime) {
    long seconds = eventTime.getEpochSecond();
    long start = Math.multiplyExact(
        Math.floorDiv(seconds, 300L), 300L);
    return Instant.ofEpochSecond(start);
}

System.out.println(fiveMinuteWindowStart(
    Instant.parse("2026-11-29T16:59:59.999Z")));
// 2026-11-29T16:55:00Z

System.out.println(fiveMinuteWindowStart(
    Instant.parse("2026-11-29T17:00:00Z")));
// 2026-11-29T17:00:00Z
~~~

Đây là **cửa sổ cố định căn theo UTC epoch**, không phải cửa sổ theo giờ mở cửa/giờ hành chính ở từng timezone. Với window ngày theo lịch hoặc session/hopping windows, cần thuật toán tương ứng. `Math.floorDiv` xử lý timestamp trước epoch đúng hơn phép chia nguyên làm tròn về 0.

### 10.2. Các loại cửa sổ

| Loại | Tập sự kiện | Đặc tính |
| --- | --- | --- |
| **Tumbling** | Những khoảng liên tiếp không chồng lấp | Mỗi event thông thường thuộc một window |
| **Hopping/sliding** | Khoảng chồng lấp theo size/slide | Một event có thể thuộc nhiều window |
| **Session** | Nhóm event theo khoảng cách inactivity | Có thể hợp nhất/tách session khi có late event |
| **Calendar/day** | Theo ngày/tháng kinh doanh của một vùng | Chú ý DST, cutoff, ngày lễ |
| **Processing-time** | Theo thời điểm worker xử lý | Đơn giản nhưng không tái lập kết quả theo event time |

Với hopping window, một record có thể được gán vào nhiều cửa sổ. Khi đối soát, tổng các `count(window,key)` có thể lớn hơn số event gốc; phải tính theo **số lần gán window**, không nhầm thành duplicate.

### 10.3. Không dùng micro-batch làm ranh giới event-time

Một micro-batch gom các message được **nhận** từ 17:00 đến 17:01 có thể bao gồm e-2 xảy ra trước 17:00 và e-3 xảy ra sau 17:00. Một batch có thể chứa **nhiều event-time windows**, và một event-time window có thể được cập nhật bởi **nhiều micro-batch**.

Phần xử lý Stream API `groupingBy` trên một batch không thay thế keyed window state của hệ thống streaming liên tục.

## 11. Watermark, allowed lateness và sự kiện đến muộn

**Event time** trả lời thời điểm phát sinh; **watermark** là cơ chế/ước lượng tiến độ của luồng dùng để quyết định khi nào có thể kết thúc một window theo chính sách. Watermark **không phải một trường timestamp nghiệp vụ** của từng record.

Một hệ streaming thường phát watermark dựa trên thời điểm sự kiện đã quan sát, độ trễ cho phép và trạng thái partition. Một watermark tiến lên không bảo đảm rằng không bao giờ có sự kiện cũ nữa; nó là **cam kết/giả định xử lý theo framework và cấu hình**.

### 11.1. Ví dụ late event e-4

e-4 xảy ra lúc 16:58Z, nhưng nhận lúc 17:12Z. Nó thuộc cửa sổ `[16:55Z,17:00Z)`.

- Nếu watermark chưa đi qua ngưỡng kết thúc theo framework, có thể thêm nó vào state window.
- Nếu window đã phát kết quả tạm và sink hỗ trợ cập nhật, có thể phát **correction/upsert/retraction** theo chính sách.
- Nếu window đã bị xóa state và nguồn không còn khả năng phục hồi, cần side output hoặc recompute theo quy trình.
- Nếu hợp đồng bỏ những event quá muộn, phải có metric và ghi nhận dữ liệu bị loại; không xuất số liệu như đầy đủ nếu nó không đầy đủ.

**Allowed lateness** có cách diễn giải khác nhau giữa các nền tảng và cần đọc contract thực tế; không tự tính “receivedAt − occurredAt vượt N phút ⇒ luôn drop” cho mọi framework.

### 11.2. State TTL không đồng nghĩa window đã đúng hoàn toàn

TTL thường giúp giải phóng state theo key/window, nhưng nếu xóa trước khi late correction hoặc replay horizon kết thúc, kết quả có thể bị thiếu hay double count. Cần liên kết:

- Event-time watermark và allowed lateness.
- State TTL, retention của broker, checkpoint/changelog.
- Hợp đồng correction và retraction của sink.
- Thời hạn chấp nhận sửa dữ liệu đã đóng kỳ.
- Dedup horizon riêng với window state.

Không dùng `Instant.now()` khi replay để quyết định khóa window của sự kiện lịch sử; nó sẽ đổi phân nhóm giữa các lần chạy.

### 11.3. Thứ tự theo event time không nhất thiết là thứ tự update

Một CDC UPDATE được commit hôm nay có thể **sửa eventTime của đơn hàng hôm qua**. Nếu chọn “bản mới nhất” bằng `max(eventTime)`, update mới nhưng event time cũ có thể bị bỏ. Khi phải chọn state mới nhất của entity, cần dùng **source revision/commit order** trong miền được bảo đảm; khi tổng hợp doanh thu theo ngày, cần dùng **event time/effective business time** của trạng thái đã được chấp nhận.

Đây là hai phép so sánh độc lập: **chọn phiên bản đúng** và **phân bổ vào kỳ đúng**.

## 12. Dấu thời gian trong CDC, INSERT/UPDATE/DELETE và correction

Trong xử lý tăng dần, một sự kiện thay đổi có thể chứa:

~~~text
entityId = order-17
operation = UPDATE
sourceRevision = 3
sourceCommitAt = 2026-11-30T02:00:00Z
before.occurredAt = 2026-11-29T16:59:59Z
after.occurredAt  = 2026-11-29T17:00:01Z
~~~

Dù UPDATE được commit ngày 30/11 UTC, nó sửa thời gian nghiệp vụ từ trước nửa đêm ở Việt Nam sang sau nửa đêm ở Việt Nam.

Nếu đơn hàng thuộc một nhóm doanh thu theo `(customerId,currency,businessDate)`:

1. Dùng **revision/commit order** để chấp nhận UPDATE có thẩm quyền.
2. Rút đóng góp theo `businessDate(before.occurredAt)`.
3. Thêm đóng góp theo `businessDate(after.occurredAt)`.
4. Ghi correction/outbox và checkpoint an toàn.
5. Nếu kỳ cũ đã công bố, thực hiện retraction hoặc phiên bản báo cáo mới theo policy.

Không lấy `sourceCommitAt` làm `businessDate` trừ khi báo cáo **được định nghĩa là doanh thu theo ngày commit/ghi sổ**. Với DELETE, có thể cần `before` hoặc state cũ để biết phải rút khỏi cửa sổ/nhóm nào; chỉ có `deletedAt` không nhất thiết đủ.

### 12.1. Thời gian giao dịch nguồn và vị trí log

Nếu cần khôi phục thứ tự thay đổi khi hai bản ghi có `sourceCommitAt` giống nhau, phải có **source revision, transaction sequence hoặc log position** phù hợp. Timestamp có thể có precision hữu hạn và nhiều transaction có thể cùng thời gian; so timestamp đơn thuần không đủ làm total order.

Với các partition log khác nhau, đừng tự xếp một thứ tự toàn cục chỉ bằng offset. Nếu cần nhất quán liên bảng, phải xử lý transaction boundary/snapshot source theo khả năng hệ CDC.

## 13. Thời gian hiệu lực và temporal join

Một bảng giá có thể chứa nhiều phiên bản:

| productId | price (USD) | validFrom (UTC) | validTo (UTC) |
| --- | ---: | --- | --- |
| p-1 | 10.00 | 2026-11-01T00:00Z | 2026-11-29T17:00Z |
| p-1 | 12.00 | 2026-11-29T17:00Z | 2026-12-15T00:00Z |

Một giao dịch của p-1 xảy ra lúc `2026-11-29T16:59:59Z` nên áp dụng giá **10.00** theo hợp đồng ví dụ; giao dịch xảy ra lúc `17:00:00Z` nên áp dụng **12.00**. Giao dịch tới pipeline lúc nào không làm đổi thời điểm giá có hiệu lực.

Điều kiện join thời gian:

\[
validFrom \le occurredAt < validTo.
\]

Có thể triển khai với `Instant`:

~~~java
import java.time.Instant;

static boolean validAt(
        Instant occurredAt, Instant validFrom, Instant validTo) {
    return !occurredAt.isBefore(validFrom)
        && occurredAt.isBefore(validTo);
}
~~~

Phải có chính sách khi:

- Không có phiên bản hiệu lực: reject/quarantine/fallback rõ ràng.
- Hai phiên bản cùng có hiệu lực: báo lỗi dữ liệu tham chiếu hoặc tie-break theo hợp đồng.
- `validTo` mở: dùng null/giá trị sentinel được định nghĩa cẩn thận, không tự suy.
- Giá cũ được correction sau này: chọn theo *valid time* và *recorded/system time* khi cần tái hiện báo cáo lịch sử.

### 13.1. Bitemporal: hiệu lực khi nào và hệ thống biết khi nào?

Dữ liệu **bitemporal** có hai chiều:

- **Valid time:** giá có hiệu lực cho giao dịch lúc nào?
- **System/recorded time:** hệ thống ghi nhận phiên bản giá này vào lúc nào?

Câu hỏi “giá hiện biết là đúng tại ngày 29/11?” khác “ngày 29/11, hệ thống tin giá nào là đúng?”. Để trả lời cả hai, cần lưu hiệu lực và lịch sử ghi nhận, không chỉ `updatedAt` mới nhất.

Một run báo cáo được tái tạo có thể phải dùng **reference snapshot cũ** để giải thích kết quả trước đây, hoặc dùng reference được sửa để tính bản correction mới. Đây là quyết định RunSpec/policy, không phải một phép join đơn thuần.

## 14. Batch: snapshot, replay và ngày báo cáo không được đổi

Batch thường đọc tập dữ liệu hữu hạn và có thể chạy lại khi lỗi. Nếu mỗi lần retry dùng `Instant.now()` để tính ngày, cùng một bản ghi có thể được gán vào ngày khác giữa attempt 1 và attempt 2.

### 14.1. Khóa yếu tố ảnh hưởng kết quả

Một lần chạy nên lưu:

~~~text
jobId = daily-revenue
runId = run-2026-11-29-v1
inputSnapshotId = payments-s42
eventTimeField = occurredAt
businessTimeZone = Asia/Ho_Chi_Minh
businessCutoff = 00:00
businessTimePolicyVersion = v1
schemaVersion = payment-event-v2
referenceSnapshot = pricing-s11
outputVersion = report-v1
~~~

Để retry **cùng run**, giữ các yếu tố ảnh hưởng tới phân nhóm và cửa sổ. Thay zone từ UTC sang Việt Nam, thay `occurredAt` bằng `receivedAt` hoặc thay cutoff từ 00:00 sang 06:00 là **thay đổi ý nghĩa kết quả**; thông thường cần run mới, so sánh và công bố phiên bản mới.

### 14.2. BusinessDate không nên gắn theo tên file nếu file chỉ đại diện ngày ingest

File `events_received_2026-11-30.csv` có thể chứa giao dịch phát sinh 29/11 và đến muộn. Không được gán tất cả record trong file này vào `businessDate=2026-11-30` nếu báo cáo dùng event time. Tên file hoặc ingest partition chỉ phản ánh phạm vi vận chuyển; businessDate phải tính từ trường có thẩm quyền và policy.

### 14.3. Hợp đồng tái lập

Lưu raw timestamp và phiên bản parser/zone/cutoff, đối soát kết quả ở cùng source snapshot. Với các vùng có DST, nên ghi **policy version và thông tin tzdb/runtime khi cần tái hiện lịch sử** vì quy tắc timezone có thể được cập nhật. Nếu full backfill theo quy tắc mới, phân biệt replacement snapshot với incremental delta để không cộng hai lần.

## 15. Streaming: processing time dùng ở đâu?

**Processing time không vô dụng.** Nó phù hợp cho quyết định kỹ thuật cần dựa vào đồng hồ của worker:

- Flush một buffer sau `maxWait` kể từ khi phần tử đầu tiên vào.
- Đặt timeout cho lời gọi HTTP/database.
- Giám sát queueing latency và throughput.
- Đánh giá consumer lag khi có mốc nguồn phù hợp.
- Cấp lease kỹ thuật theo cơ chế thời gian của hệ phân tán.
- Theo dõi tuổi của checkpoint, khoảng cách từ lần xử lý cuối.

Nhưng với **SLA theo thời điểm khách thanh toán** hoặc báo cáo event-time, processing time không nên thay thế `occurredAt`. Khi worker restart hoặc backpressure, cùng event được xử lý ở thời điểm khác; báo cáo nhóm theo processing time vì vậy có thể thay đổi.

### 15.1. Dùng monotonic clock để đo khoảng thời gian xử lý

Trong một JVM, `System.nanoTime()` phù hợp để đo **khoảng thời gian** tương đối, thay vì lấy hiệu hai lần `Instant.now()` khi wall clock bị NTP điều chỉnh.

~~~java
long started = System.nanoTime();
try {
    // Thực hiện một thao tác cần đo.
} finally {
    long elapsedNanos = System.nanoTime() - started;
    System.out.println(elapsedNanos);
}
~~~

`nanoTime()` không phải Unix epoch timestamp và không được lưu như `occurredAt`, `processedAt` hay dùng để so trực tiếp giữa hai JVM. Chỉ hiệu của các giá trị được lấy trong cùng phạm vi đo mới có ý nghĩa thời lượng; với các khoảng thời gian rất dài vẫn phải xét overflow và giả định của API.

### 15.2. Phân biệt các loại độ trễ

~~~text
source_to_ingest = receivedAt - occurredAt
ingest_to_process = processedAt - receivedAt
end_to_end = committedAtSink - occurredAt
processing_duration = monotonic end - monotonic start
~~~

Các chênh lệch dựa trên timestamp từ **nhiều hệ** có thể âm nếu đồng hồ không đồng bộ hoặc nguồn cung cấp event time trong tương lai. Không ép mọi latency âm thành 0 rồi coi không có lỗi; cần metric clock skew/data quality riêng.

Với processing duration, không ghi hệ số `Duration` theo đơn vị giây nếu thực chất đang lưu nanos/millis; mọi metric phải công bố đơn vị.

## 16. Các lỗi thực hành thường gặp

**Dùng `LocalDateTime.now()` cho event time.** Nó đo lúc worker xử lý, phụ thuộc zone mặc định và không tái lập báo cáo khi retry.

**Nhóm theo UTC calendar date khi hợp đồng dùng ngày Việt Nam.** Các sự kiện UTC 16:59:59 và 17:00:01 cùng ngày UTC nhưng rơi vào hai ngày VN khác nhau.

**Coi receivedAt là occurredAt.** Dữ liệu đến muộn bị chuyển sang ngày/cửa sổ mới, làm méo phân phối thời gian.

**Dùng `MAX(eventTime)` để chọn UPDATE mới nhất.** Một bản sửa mới có thể thay dữ liệu của event time cũ; cần revision/commit order.

**Tự bỏ offset rồi parse `LocalDateTime`.** Mất thời điểm timeline thực và gặp lỗi DST/zone.

**Đọc epoch seconds thành milliseconds.** Cùng số nguyên nhưng khác thời điểm hàng chục năm.

**Hạ precision im lặng.** Hai event khác nanos có thể cùng millis và bị nhầm trùng hoặc đảo thứ tự.

**Tính ngày theo `ZoneId.systemDefault()`.** Worker ở hai môi trường có zone khác nhau tạo kết quả khác.

**Giả định mọi ngày đều có đúng 24 giờ.** Sai ở vùng có DST và các lịch timezone khác.

**Dùng `Duration.ofDays(1)` cho mọi ngày kinh doanh.** Một ngày theo lịch local có thể không dài đúng 24 giờ; cần startOfDay theo zone/cutoff.

**Coi watermark là dữ liệu chắc chắn không còn late event.** Event muộn vẫn có thể đến; phải có đường correction/side output.

**Dùng TTL như chính sách late event.** State xóa sớm có thể làm mất dữ liệu hoặc làm replay bị tính lại.

**Chỉ so grand total.** Cộng tiền vẫn đúng tổng nhưng sai ngày hoặc window; cần đối soát theo khóa thời gian.

**Không version hóa business clock policy.** Thay cutoff/timezone nhưng không backfill có thể tạo báo cáo không nhất quán.

## 17. Ma trận kiểm thử cho lựa chọn dấu thời gian

| Test | Điều kiện | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | Event có timestamp UTC và receivedAt khác | BusinessDate lấy từ trường đã công bố |
| T02 | `2026-11-29T16:59:59Z` ở VN | BusinessDate = 29/11 |
| T03 | `2026-11-29T17:00:01Z` ở VN | BusinessDate = 30/11 |
| T04 | Sự kiện e-4 đến muộn 14 phút | Gắn event-date 29/11, late handling theo watermark |
| T05 | Bốn event mẫu | Theo occurredAt: ngày 29 tổng 37.00, ngày 30 tổng 5.00 |
| T06 | Nhóm nhầm theo receivedAt | Test phát hiện phân bổ 10.00/32.00 khác kết quả đúng |
| T07 | Business cutoff 06:00 địa phương | 02:00 ngày 30 thuộc businessDate 29 |
| T08 | Event đúng tại cutoff | Thuộc ngày mới khi hợp đồng dùng khoảng `[cutoff, nextCutoff)` |
| T09 | Một `LocalDateTime` ở DST gap | Phát hiện 0 valid offsets/áp dụng chính sách |
| T10 | Một `LocalDateTime` ở DST overlap | Phát hiện 2 valid offsets/không tự chọn bừa |
| T11 | Cả ngày New York trong kỳ DST | Xác định phạm vi bằng startOfDay(zone), không 24h cố định |
| T12 | ISO timestamp `Z` so với `+07:00` tương đương | Parse ra cùng `Instant` |
| T13 | Epoch seconds bị parse thành millis | Có validation units/schema phát hiện lỗi |
| T14 | Epoch micros = -1 | Kết quả `1969-12-31T23:59:59.999999Z` |
| T15 | Hạ precision nanos → millis | Quy tắc truncation/rounding rõ, không dùng làm ID khi không đủ |
| T16 | Timestamp null hoặc không parse được | Reject/quarantine theo policy, không lấy `now()` ngầm |
| T17 | Event time ở tương lai do clock skew | Có kiểm tra range/chất lượng nguồn |
| T18 | CDC sửa occurredAt của entity | Retract nhóm cũ và apply nhóm mới |
| T19 | UPDATE mới nhưng eventTime cũ | Chọn phiên bản theo revision, không theo max eventTime |
| T20 | Hai thay đổi cùng commit timestamp | Dùng source sequence/position nếu cần thứ tự |
| T21 | Temporal price join tại ranh giới validTo/validFrom | Ranh giới `[validFrom,validTo)` chính xác |
| T22 | Bảng giá có hai phiên bản chồng lấp | Báo conflict hoặc xử lý rule có thẩm quyền |
| T23 | Hopping window | Đối soát theo số assignment, không so với unique input count |
| T24 | Late event sau khi window đóng | Correction/side output theo contract, không mất im lặng |
| T25 | Restart/replay với cùng input và RunSpec | Ngày nhóm/window không đổi |
| T26 | Thay timezone/cutoff | Tạo policy version/run mới, test báo cáo trước/sau |
| T27 | Hai worker có timezone hệ mặc định khác | Kết quả vẫn giống nhau vì `ZoneId` được truyền rõ |
| T28 | `System.nanoTime()` dùng làm epoch timestamp | Test/code review từ chối sai đơn vị và ý nghĩa |
| T29 | Input có nhiều currency | Không cộng tiền khác loại trong cùng tổng |
| T30 | Source snapshot và stream live có overlap | Dedup và đối soát tránh nhân đôi event theo ngày |

### 17.1. Bất biến đối soát

Nếu mỗi sự kiện hợp lệ sau dedup thuộc **đúng một businessDate** và một currency:

\[
N_{\text{validUnique}}
= \sum_{day,currency} count(day,currency).
\]

Với cùng currency:

\[
\sum_{event \in ValidUnique} amount(event)
= \sum_{day} total(day,currency).
\]

Hai bất biến có thể vẫn đúng dù chọn nhầm timestamp cho từng ngày. Vì vậy phải thêm **đối soát phân bổ theo ngày/window**, các event sát ranh giới và các late corrections.

Nếu event thuộc nhiều hopping windows thì `sum(count)` phải so với **số lần gán event-window**. Nếu có refund/correction, phải định nghĩa dấu tiền và phạm vi active snapshot tương ứng.

## 18. Bài tập vận dụng: thanh toán, bảng giá và ngày ghi sổ

Một hệ thống thương mại có:

- Topic thanh toán gồm `eventId`, `paidAt`, `receivedAt`, `postedAt`, `customerId`, `amount`, `currency`.
- CDC đơn hàng gồm revision, source commit position và `before/after`.
- Bảng giá có `validFrom/validTo` và lịch sử các lần correction.
- Dashboard hiển thị doanh thu theo **ngày khách thanh toán** và báo cáo kế toán theo **ngày ghi sổ**.
- Một nguồn trong nước dùng `Asia/Ho_Chi_Minh`; một nguồn quốc tế dùng vùng có DST.
- Sự kiện có thể tới muộn 20 phút, worker có thể restart và backfill chạy song song.

**Yêu cầu:**

1. Lập data contract cho từng timestamp; chỉ rõ nguồn, kiểu Java, đơn vị, timezone, null policy và độ tin cậy.
2. Chọn mốc thời gian cho hai loại báo cáo, giải thích vì sao chúng khác nhau khi thanh toán sát nửa đêm.
3. Xây dựng `businessDate(Instant,ZoneId,cutoff)`; bổ sung logic DST/calendar policy.
4. Nhóm doanh thu bằng `Collectors.toMap` hoặc `groupingBy` với `BigDecimal`, giữ currency trong key.
5. Tính độ trễ source-to-ingest và ingest-to-process, nêu ảnh hưởng clock skew.
6. Chọn window event-time 5 phút và giải thích late event vào cửa sổ đã đóng.
7. Thiết kế temporal join bảng giá theo `paidAt` và `validFrom/validTo`.
8. Sử dụng revision/commit sequence của CDC để chọn state mới nhất, không dùng `MAX(paidAt)`.
9. Khi UPDATE sửa thời điểm từ ngày cũ sang ngày mới, thiết kế retraction và idempotent sink.
10. Thử replay cùng snapshot sau khi đổi timezone runtime: kết quả phải ổn định nhờ RunSpec.
11. Lập dashboard cho late events, watermark lag, timestamp parse errors, clock skew và mismatch theo ngày.
12. Đề xuất kế hoạch backfill/version hóa khi doanh nghiệp thay cutoff từ 00:00 thành 06:00.

**Gợi ý lời giải:** dùng `Instant` cho thời điểm có mốc timeline, `ZoneId` và business calendar để tính ngày, `LocalDate` cho ngày ghi sổ nếu nguồn cung cấp trực tiếp. Khi join, dùng effective time của bảng giá, còn khi quyết định UPDATE nào mới nhất dùng source revision/sequence. Đối soát theo snapshot, currency, ngày và cửa sổ; lưu raw timestamp cùng phiên bản chính sách để tái tạo.

### 18.1. Bài tập Java nhỏ

Dùng `BusinessTimestampExample`:

1. Thêm `e-5` xảy ra `2026-11-29T16:59:59.999Z`, amount `2.50`: ngày 29 tăng thành 39.50 USD.
2. Thêm bản `e-5` trùng và thực hiện dedup trước khi group: tổng không tăng lần thứ hai.
3. Tính windowStart của e-2/e-4; giải thích vì sao đều thuộc `[16:55Z,17:00Z)`.
4. Tính tổng theo `receivedAt` rồi so với `occurredAt` để phát hiện sai ngày.
5. Đổi business cutoff từ 00:00 sang 06:00 và kiểm tra chuyển nhóm; lưu `policyVersion`.
6. Viết test cho DST gap/overlap bằng `ZoneRules.getValidOffsets`.
7. Giả lập correction thay `occurredAt` của e-3 sang 16:59Z; thiết kế rút/đưa vào nhóm đúng một lần.

## 19. Checklist trước khi đưa timestamp vào production

- [ ] Mỗi trường thời gian có **ý nghĩa nghiệp vụ**, nguồn sự thật và đơn vị/precision rõ ràng.
- [ ] Đã tách event, ingestion, processing, source commit, effective và business date khi cần.
- [ ] Không dùng `LocalDateTime` không zone để biểu diễn một instant đã xảy ra.
- [ ] Có `ZoneId`, cutoff, business calendar và policy version được xác định rõ.
- [ ] Timestamp số có schema units: seconds, millis, micros hoặc nanos; không dựa heuristic độ dài.
- [ ] Parser kiểm tra null, invalid, clock skew, khoảng giá trị và độ chính xác.
- [ ] Có test ranh giới ngày, cutoff, DST gap/overlap, event time sát cửa sổ.
- [ ] Cửa sổ định nghĩa rõ event time hay processing time, kiểu tumbling/hopping/session/calendar.
- [ ] Watermark, allowed lateness, state TTL và correction được thiết kế nhất quán.
- [ ] CDC chọn revision/commit order theo phạm vi nguồn, không chỉ max event time.
- [ ] Temporal join dùng valid time/reference snapshot phù hợp, xử lý overlap/gap.
- [ ] Batch retry/replay giữ snapshot, timezone/cutoff/policy version, không dùng wall clock tùy tiện.
- [ ] Đã tách business result khỏi metric kỹ thuật và processing timer.
- [ ] Có đối soát theo ngày/window/currency, không chỉ grand total.
- [ ] Có quan sát watermark lag, late-event volume, source clock skew, timestamp parse errors và correction counts.

**Kết luận:** Trong DATA_PROCESSING, chọn dấu thời gian đúng là chọn **ngữ nghĩa nghiệp vụ** chứ không phải chỉ parse được một chuỗi ngày giờ. `occurredAt` phục vụ phân tích thời điểm phát sinh, `receivedAt` và `processedAt` phục vụ quan sát vận hành, source revision/commit order phục vụ xử lý thay đổi, `validFrom/validTo` phục vụ temporal join, còn `businessDate` cần timezone và cutoff có phiên bản. Kết hợp Java `java.time`, Collections và Stream API với event-time windows, watermark, checkpoint, correction và đối soát giúp pipeline batch, streaming và phân tán nhất quán, có thể tái lập và đúng theo câu hỏi nghiệp vụ.
