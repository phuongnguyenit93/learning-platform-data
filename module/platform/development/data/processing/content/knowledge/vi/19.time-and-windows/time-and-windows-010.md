# Kết quả tạm thời, kết quả cập nhật và thời điểm chốt

> **Thời gian và cửa sổ · DATA_PROCESSING** — Dữ liệu xử lý theo luồng thường **chưa đến đủ** ngay khi chương trình bắt đầu tính. Một cửa sổ doanh thu có thể được hiển thị sớm với 150.000 VND, sau đó tăng thành 170.000 VND khi giao dịch đến muộn, rồi được **chốt theo một chính sách thời gian**. Nếu các lần công bố bị cộng như những giao dịch mới, báo cáo sẽ nhân doanh thu; nếu tuyên bố “đã chốt” quá sớm, giao dịch hợp lệ bị bỏ sót. Bài này xây dựng mô hình **kết quả tạm thời (provisional)**, **kết quả cập nhật (update/correction)** và **thời điểm chốt (finalization)** trong pipeline chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp sử dụng Java Collections/Stream API, đồng thời liên hệ batch, streaming, xử lý phân tán, state, watermark, backpressure, lỗi và đối soát.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một kết quả đang được hiển thị **chưa mặc nhiên là kết quả đầy đủ**, kể cả khi phép tính `SUM` hoặc `COUNT` chính xác trên những bản ghi đã nhận.
2. Phân biệt **kết quả tạm thời**, **kết quả được cập nhật trước khi cửa sổ đóng**, **bản hiệu chỉnh sau mốc công bố theo event time** và **kết quả chốt theo chính sách**.
3. Định nghĩa rõ **event time**, **processing time**, **watermark**, **trigger**, **allowed lateness**, **state retention/TTL** và **đóng kỳ nghiệp vụ**; không dùng chúng thay thế nhau.
4. Tổ chức mỗi kết quả thành một bản ghi có **khóa nhóm/cửa sổ, phiên bản và trạng thái công bố**, để sink chỉ hiển thị phiên bản hiện hành.
5. Viết ví dụ Java 17 mô phỏng cửa sổ năm phút có **công bố sớm, cập nhật, hiệu chỉnh do late event và chốt**, cùng các phép đối soát.
6. Chọn giữa **upsert**, **changelog/retraction**, **staging + generation** và **bút toán điều chỉnh** tùy loại báo cáo và đặc điểm sink.
7. Giải thích vai trò của checkpoint, replay, idempotency, CDC, phân tán, backpressure và rollback khi dữ liệu tiếp tục đến hoặc thuật toán thay đổi.

## 2. Vì sao không thể chỉ “tính xong rồi trả kết quả”?

Với một batch đã chốt manifest gồm đúng ba file, hệ thống có thể biết đã đọc hết cả ba file và hoàn tất tính toán **đối với snapshot đó**. Nhưng với luồng sự kiện đang tiếp tục, chương trình không thể chờ **mọi bản ghi trong tương lai** trước khi hiển thị dữ liệu.

Ví dụ báo cáo doanh thu đã thanh toán theo `(windowStart, region)`:

```text
09:01  Nhận E01, event time 09:01, Bắc, 100000
09:03  Nhận E02, event time 09:03, Bắc,  50000
09:04  Dashboard hiển thị tạm thời: Bắc/[09:00,09:05) = 150000

09:05  Watermark đạt 09:05: phát bản ON_TIME = 150000
09:06  Nhận E09, event time 09:02:30, Bắc, 20000
       → bản đã phát cần hiệu chỉnh thành 170000
09:08  Watermark đạt 09:08: hết thời gian cho phép đến muộn 3 phút
       → chốt phiên bản hiện hành là 170000 theo chính sách
```

Báo cáo trên có **nhiều lần công bố cùng một khóa**, nhưng chỉ có **một cửa sổ Bắc 09:00–09:05** và chỉ có **một giá trị hiện hành**. Nếu làm:

```text
150000 (PRELIMINARY)
+ 150000 (ON_TIME)
+ 170000 (CORRECTION)
+ 170000 (FINAL)
= 640000  ← SAI nếu xem bốn bản công bố là bốn giao dịch
```

thì đã cộng **các ảnh chụp của cùng một chỉ số** thay vì cộng dữ liệu giao dịch. Để đúng, hệ thống cần phân biệt **event đầu vào**, **đóng góp vào state**, **lần phát kết quả** và **kết quả hiện hành tại sink**.

### 2.1. Bốn cấp độ không được đánh đồng

| Cấp độ | Một bản ghi biểu thị gì? | Ví dụ khóa |
|---|---|---|
| **Sự kiện nguồn** | Một thay đổi/sự việc kinh doanh | `(sourceSystem,eventId)` |
| **Đóng góp được chấp nhận** | Tác động của một sự kiện lên một nhóm | `(metric,eventId,groupKey)` theo hợp đồng |
| **Thông báo công bố** | Một ảnh chụp/đổi trạng thái của kết quả nhóm | `(metric,groupKey,resultVersion)` |
| **Kết quả hiện hành** | Bản mới nhất được phép hiển thị cho nhóm | `(metric,groupKey,generation)` |

Một sự kiện chỉ được tính một lần **theo chính sách dedup**, nhưng một nhóm có thể có nhiều thông báo công bố. Việc có bao nhiêu thông báo **không xác định** có bao nhiêu giao dịch.

## 3. Bộ từ vựng dùng trong bài

| Thuật ngữ | Ý nghĩa | Không nên hiểu nhầm |
|---|---|---|
| **PRELIMINARY / PROVISIONAL** | Ảnh chụp sớm từ dữ liệu hiện có | Không có nghĩa đã đủ sự kiện |
| **UPDATE** | Một bản mới thay thế bản sớm hơn của cùng nhóm, trước mốc ON_TIME | Không phải giao dịch mới |
| **ON_TIME** | Kết quả được phát khi watermark đạt cuối cửa sổ theo chính sách demo | Không có nghĩa không còn late event |
| **CORRECTION** | Bản cập nhật sau lần ON_TIME vì có dữ liệu được phép tới muộn hoặc sửa đổi | Không được cộng thẳng bản mới với bản cũ |
| **FINAL_BY_POLICY** | Cửa sổ bị khóa theo quy tắc lateness/retention của lần chạy | Không phải cam kết “số liệu không bao giờ sửa nữa” |
| **Watermark** | Mức tiến triển ước tính của event time trong hệ thống | Không phải đồng hồ hiện tại hoặc bằng chứng tất cả event đã tới |
| **Trigger** | Điều kiện phát output ở một thời điểm | Không nhất thiết làm mất state |
| **Allowed lateness** | Phạm vi/chính sách chấp nhận event đến trễ sau mốc công bố | Không đồng nghĩa TTL của mọi state |
| **State TTL** | Thời hạn lưu state theo cơ chế cụ thể | Không bảo đảm toàn bộ lịch sử còn để sửa |
| **Business close** | Việc chốt kỳ theo hợp đồng nghiệp vụ/kế toán | Không tự xảy ra chỉ vì watermark tiến |
| **Generation** | Phiên bản báo cáo/tập kết quả được xây và công bố nguyên khối | Khác resultVersion của một cửa sổ đơn lẻ |

Tên trạng thái trên là **quy ước phục vụ giải thích**. Một streaming engine có thể có trigger, late pane, changelog và các bảo đảm khác nhau. Khi triển khai phải ghi rõ điều kiện chuyển trạng thái, không dựa vào tên gọi.

## 4. Một cửa sổ có vòng đời, không chỉ có một con số

Với cửa sổ tumbling năm phút:

\[
W=[09{:}00,09{:}05).
\]

Giả sử chính sách của hệ thống:

- Phát tạm khi được yêu cầu hiển thị sớm.
- Phát `ON_TIME` khi **watermark đạt 09:05**.
- Cho phép tiếp tục cập nhật trong **3 phút event time** sau cuối cửa sổ.
- Khi **watermark đạt 09:08** (cuối cửa sổ cộng 3 phút), phát `FINAL_BY_POLICY` rồi loại state cửa sổ khỏi tập có thể chỉnh sửa trực tiếp.
- Sự kiện tới sau mốc đóng được đưa vào nhánh **TOO_LATE**, không âm thầm cộng lại vào một nhóm đã bị dọn.

```mermaid
flowchart LR
    A["State đang mở<br/>nhận event"] --> B["PRELIMINARY<br/>hiển thị sớm"]
    B --> C["UPDATE<br/>nếu thêm event"]
    C --> D["ON_TIME<br/>watermark >= windowEnd"]
    D --> E["CORRECTION<br/>late event được chấp nhận"]
    E --> F["FINAL_BY_POLICY<br/>watermark >= end+lateness"]
    D --> F
    F --> G["TOO_LATE → side output<br/>hoặc backfill generation khác"]
```

**Điều quan trọng:** đây là **một chính sách cụ thể**, không phải thứ tự bất biến của mọi hệ thống. Cửa sổ có thể không có PRELIMINARY, có thể có nhiều UPDATE/CORRECTION, có thể chốt do một quy tắc khác, hoặc được sửa hồi tố bằng quy trình batch.

### 4.1. Phân biệt thời điểm xử lý và thời điểm đóng dựa trên event time

`09:05` trên **đồng hồ worker** không chứng minh mọi sự kiện đã xảy ra trước `09:05` đều đến. Một sự kiện có `occurredAt=09:02` có thể tới lúc worker chạy `09:06`.

Do đó:

- **Processing-time trigger** có thể công bố bản tạm sau mỗi 30 giây, không cần chờ watermark.
- **Event-time trigger** thường sử dụng watermark đạt hoặc vượt cuối cửa sổ.
- **Thời điểm chốt theo business** có thể là cuối ngày cộng một kỳ đối soát khác, được điều phối bên ngoài engine.

Không suy rằng `Instant.now()` hay `processedAt` tự cung cấp quy tắc watermark đúng.

### 4.2. Ranh giới thời gian nửa mở

Dùng `[start,end)`: nhận bản ghi tại `start`, **không** nhận bản ghi tại `end` vào cửa sổ cũ. Event đúng `09:05:00` thuộc `[09:05,09:10)`.

Với báo cáo theo ngày địa phương, đừng mặc định một ngày bằng 24 giờ tuyệt đối. Nên tính hai mốc `Instant` từ:

```java
LocalDate date = LocalDate.of(2026, 11, 2);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant start = date.atStartOfDay(zone).toInstant();
Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();
```

`ZoneId` phải theo hợp đồng chỉ số, không lấy từ `ZoneId.systemDefault()`. Ở vùng có DST, khoảng hai đầu ngày theo lịch có thể dài 23 hoặc 25 giờ.

## 5. “Được tính” khác với “đã công bố”

Cần có hai sổ logic:

1. **Sổ xử lý sự kiện:** mỗi event đã được parse/validate, dedup, lọc và quyết định có đưa vào state hay không.
2. **Sổ phiên bản kết quả:** mỗi lần công bố một bản tổng hợp mới của nhóm, có `resultVersion` tăng theo khóa.

Chẳng hạn:

| Lần công bố | Khóa nhóm | Version | Trạng thái | Revenue hiện hành |
|---:|---|---:|---|---:|
| 1 | Bắc / 09:00 | 1 | PRELIMINARY | 150000 |
| 2 | Bắc / 09:00 | 2 | ON_TIME | 150000 |
| 3 | Bắc / 09:00 | 3 | CORRECTION | 170000 |
| 4 | Bắc / 09:00 | 4 | FINAL_BY_POLICY | 170000 |

Giá trị hiện hành của nhóm này là **170000**, không phải tổng bốn dòng. Một bảng lịch sử output có thể giữ cả bốn **để kiểm toán**; nhưng dashboard phải chọn **version đang có hiệu lực**, hoặc tiêu thụ một luồng changelog với ngữ nghĩa update/retraction thích hợp.

### 5.1. Ba mô hình phát kết quả khác nhau

| Kiểu phát | Payload | Cách consumer xử lý |
|---|---|---|
| **Snapshot/upsert** | “Tổng hiện tại là 170000” | **Thay thế** kết quả trước cùng khóa |
| **Delta/changelog** | “Tăng thêm 20000” hoặc `UPDATE_BEFORE/UPDATE_AFTER` | Áp dụng thay đổi **một lần** theo khóa/sequence |
| **Append-only event facts** | “Một giao dịch mới 20000” | Cộng theo eventId sau dedup |

Nếu hệ thống chỉ có snapshot mà consumer lại diễn giải như delta, số liệu sẽ tăng sai. Nếu nguồn gửi delta nhưng sink lại ghi đè toàn bộ giá trị thành delta, số liệu cũng sai.

**Hợp đồng output phải ghi rõ đây là snapshot, delta hay changelog.**

### 5.2. Phiên bản có phạm vi nào?

`resultVersion=4` của nhóm `(Bắc,09:00)` không so trực tiếp với `resultVersion=5` của nhóm `(Nam,09:05)`; mỗi nhóm có dòng lịch sử riêng.

Có thể định danh:

```text
resultKey = (metric, region, windowStart, windowEnd, generation)
resultVersion = 4      // tăng trong cùng resultKey
sourceCheckpointId = CP-27
algorithmVersion = revenue-v2
publicationState = FINAL_BY_POLICY
```

Khi thay toàn bộ thuật toán hoặc tập đầu vào bằng backfill, cần **generation/contractVersion mới** thay vì chỉ tăng resultVersion tùy tiện rồi trộn semantics của hai báo cáo.

## 6. Watermark và allowed lateness: viết điều kiện rõ ràng

Giả sử cửa sổ:

```text
windowStart = 09:00
windowEnd   = 09:05
allowedLateness = 3 phút
finalizationThreshold = 09:08
```

Một quy tắc minh họa (không mang tính tiêu chuẩn chung):

```text
Nếu watermark < windowEnd:
    Cửa sổ chưa tới mốc ON_TIME.
Nếu windowEnd <= watermark < windowEnd + allowedLateness:
    Đã phát ON_TIME; vẫn có thể nhận late/correction.
Nếu watermark >= windowEnd + allowedLateness:
    Chốt theo chính sách, dọn state và từ chối cập nhật trực tiếp.
```

Khi nhận event, cần biết:

- Event đã được xác thực và dedup chưa?
- Event time thuộc cửa sổ nào?
- Watermark hiện tại là bao nhiêu?
- Cửa sổ còn state và còn cho phép sửa không?
- Nếu đã công bố, sink có hỗ trợ **resultVersion** hay **changelog** không?
- Nếu đã chốt, event được đưa vào đâu để không mất dữ liệu âm thầm?

### 6.1. Late so với watermark chưa chắc đã qua thời điểm chốt

Giả sử watermark là `09:08`, nhận event có event time `09:07:30`. Event này **cũ hơn watermark**, nhưng cửa sổ của nó là `[09:05,09:10)` và vẫn chưa tới mốc `ON_TIME` của cửa sổ. Chính sách minh họa có thể **nhận event** vì watermark vẫn nhỏ hơn `09:13` (cuối cửa sổ cộng allowed lateness).

Ngược lại, với event time `09:01:30` thuộc `[09:00,09:05)`, watermark `09:08` đã chạm ngưỡng chốt nên event bị phân loại **TOO_LATE** đối với lần xử lý này.

Vì vậy cần phân biệt:

- **Late relative to watermark:** `eventTime < watermark`.
- **Too late for its window policy:** `watermark >= windowEnd + allowedLateness`.

Hai điều kiện **không tương đương**. Các engine khác nhau có thể định nghĩa ngưỡng trễ/đóng cửa sổ chi tiết khác; bài dùng quy tắc cụ thể để có thể kiểm tra.

### 6.2. Watermark không phải bằng chứng tuyệt đối

Một nguồn ngoại tuyến có thể phát sự kiện quá khứ sau khi watermark đã tiến xa. Việc chốt state có ý nghĩa **hệ thống không nhận sửa trực tiếp nữa theo cấu hình**, không có nghĩa thực tế không thể xuất hiện giao dịch cũ.

Đối với dữ liệu quan trọng, phải lưu **TOO_LATE count/amount, eventId, source position và reason code** vào cơ chế side output/quarantine hoặc kế hoạch chạy bù. Tránh bỏ yên lặng.

### 6.3. Watermark nhiều partition và idle source

Một streaming operator đọc nhiều partition có thể phải chờ partition chậm trước khi tiến watermark. Một partition im lặng lâu có thể khiến cửa sổ **không chốt**, dù các partition khác đã phát dữ liệu mới.

Cơ chế idle partition hoặc watermark alignment giúp vận hành nhưng có đánh đổi: nếu nguồn từng im lặng rồi phát lại event cũ, tỷ lệ TOO_LATE/CORRECTION có thể tăng. Quy tắc hợp nhất watermark, idleness và trigger phụ thuộc engine/connector, không do Java Stream API tự cung cấp.

## 7. Đóng cửa sổ và đóng kỳ kinh doanh là hai quyết định khác nhau

Một báo cáo realtime và một báo cáo đối soát tài chính có thể dùng cùng sự kiện, nhưng có hai loại “chốt”:

| Cấp độ | Điều kiện đóng | Điều gì còn có thể xảy ra? |
|---|---|---|
| **Window close theo engine** | Watermark, allowed lateness, TTL/trigger đã định | Late event có thể bị side output hoặc cần batch correction |
| **Business/accounting close** | Nguồn đã đối soát, phạm vi kỳ đầy đủ, quy tắc tài chính được phê duyệt | Có thể phát sinh bút toán điều chỉnh/phiên bản báo cáo hồi tố |

Ví dụ engine chốt cửa sổ 5 phút lúc watermark đạt `09:08`, nhưng hệ thống bán hàng có thể sửa trạng thái đơn hoặc gửi yêu cầu hoàn tiền vào ngày hôm sau. Cửa sổ đã chốt **không xóa bỏ sự thật nghiệp vụ đó**; nó chỉ quy định **đường đi để xử lý**.

Một hợp đồng có thể ghi:

```text
processingClosePolicy:
  window: tumbling 5 phút
  onTimeAt: watermark >= windowEnd
  allowedLateness: 3 phút
  finalByPolicyAt: watermark >= windowEnd + 3 phút
  afterFinal: side-output + correctionGeneration

businessClosePolicy:
  dailyReport: PROVISIONAL tới khi đối soát nguồn
  finalReport: READY sau kiểm tra snapshot, payment/refund ledger
  lateCorrection: xuất generation mới hoặc bút toán điều chỉnh
```

Đây là cấu hình **minh họa**, không phải cấu hình có sẵn của framework cụ thể.

### 7.1. Khi nào được dùng từ “final”?

Nên gắn nhãn có nghĩa hạn chế, ví dụ:

- `FINAL_BY_WATERMARK_POLICY`: chốt theo tiến triển event time và độ trễ cấu hình.
- `FINAL_BY_SOURCE_SNAPSHOT`: chốt theo một snapshot có phạm vi/tính nhất quán được chứng minh.
- `BUSINESS_APPROVED`: đã đáp ứng yêu cầu đối soát và phê duyệt nghiệp vụ.

Nếu UI chỉ hiển thị “FINAL” mà không nói chính sách nào, người đọc có thể hiểu sai rằng dữ liệu **không thể thay đổi vĩnh viễn**. Khi có correction, cần hiển thị phiên bản và lịch sử điều chỉnh.

## 8. Chọn output contract để không cộng trùng

### 8.1. Upsert theo khóa kết quả và version

Nếu sink hỗ trợ cập nhật có điều kiện, lưu **một dòng hiện hành trên mỗi resultKey**:

```sql
-- PostgreSQL minh họa; cột khóa có UNIQUE tương ứng.
INSERT INTO window_current AS cur (
    metric, region, window_start, window_end, generation,
    result_version, publication_state, order_count, revenue_vnd
)
VALUES (
    :metric, :region, :window_start, :window_end, :generation,
    :result_version, :publication_state, :order_count, :revenue_vnd
)
ON CONFLICT (
    metric, region, window_start, window_end, generation
)
DO UPDATE SET
    result_version = EXCLUDED.result_version,
    publication_state = EXCLUDED.publication_state,
    order_count = EXCLUDED.order_count,
    revenue_vnd = EXCLUDED.revenue_vnd
WHERE cur.result_version < EXCLUDED.result_version;
```

Điều kiện tại **sink** ngăn một kết quả `v2` đến muộn ghi đè `v4`. Tuy nhiên còn phải xử lý **cùng version, payload khác nhau** như xung đột; lệnh trên không tự báo lỗi conflict đó. Nếu worker hoặc API khác có thể ghi bỏ qua điều kiện, toàn bộ giao thức bị phá vỡ.

### 8.2. Changelog có retraction

Một số engine phát cập nhật dưới dạng:

```text
UPDATE_BEFORE key=(Bắc,09:00), revenue=150000
UPDATE_AFTER  key=(Bắc,09:00), revenue=170000
```

Một sink biết xử lý changelog sẽ thay hoặc trừ/cộng theo cách đúng. Nhưng nếu consumer lấy `UPDATE_BEFORE` và `UPDATE_AFTER` như hai giao dịch bán hàng mới rồi `SUM`, sẽ sai.

Khi nội dung là **delta**:

```text
deltaRevenue = +20000
mutationId = (resultKey, changeSequence=3)
```

thì việc áp dụng delta phải **idempotent**: retry `+20000` không được tăng tiền lần thứ hai. Cần lưu id/sequence của mutation và cơ chế commit phù hợp.

### 8.3. Append-only history và bảng current

Có thể lưu cả lịch sử công bố lẫn ảnh hiện hành:

```text
window_publications:
    (resultKey, resultVersion, state, count, revenue, publishedAt)

window_current:
    (resultKey, latestVersion, state, count, revenue)
```

Bảng history hữu ích cho audit, so sánh/correction và nghiên cứu latency. Nhưng truy vấn `SUM(revenue) FROM window_publications` không phải truy vấn tổng doanh thu nghiệp vụ.

Nếu hệ thống chỉ có log append-only, reader phải biết chọn **phiên bản thắng cho từng resultKey**, kèm chính sách giải quyết cùng version khác payload; hoặc tạo materialized view `current`.

### 8.4. Generation cho thay đổi lớn

Nếu thuật toán thay đổi từ “doanh thu thanh toán” sang “doanh thu sau hoàn tiền”, hoặc cần backfill các sự kiện quá hạn, chỉ tăng `resultVersion` tại vài cửa sổ chưa đủ nếu các nhóm khác vẫn mang định nghĩa cũ.

Lúc đó có thể:

1. Chụp snapshot nguồn + tham chiếu được chấp nhận.
2. Rebuild **generation G2** trong staging, không ghi đè G1 đang phục vụ.
3. Catch up CDC/live sau snapshot, chống trùng và xử lý update.
4. Đối soát phạm vi, số liệu và semantics V2.
5. Dùng giao thức atomic switch/CAS chuyển con trỏ `publishedGeneration` từ G1 sang G2.

Một bản job chạy bù hoàn tất sau **không tự là bản mới hơn** về nghiệp vụ. Phải có source position, contract version và quy tắc fencing để worker cũ không ghi đè kết quả đã công bố.

## 9. Ví dụ Java 17: tạm thời → cập nhật → hiệu chỉnh → chốt

Ta mô phỏng một luồng sự kiện thanh toán với **tumbling window 5 phút theo UTC** và **allowed lateness = 3 phút**. Đây là phép thử logic trong bộ nhớ, **không phải streaming engine**; các watermark được điều khiển thủ công để kết quả tái lập.

### 9.1. Hợp đồng dữ liệu và quy tắc xử lý

- Mỗi `RawEvent` có `eventId`, `orderId`, `customerId`, `status`, `amountVnd` và `occurredAt` dạng ISO có offset.
- Parser chuẩn hóa ID và status, kiểm tra amount VND nguyên dương, timestamp có offset; bản sai đi vào nhánh `INVALID`.
- `eventId` xác định một sự kiện logic. Bản gửi lại cùng payload sau chuẩn hóa là `DUPLICATE`; cùng ID khác nội dung bị chặn bằng `CONFLICT`.
- Chỉ `PAID` được tính, `CANCELLED` được thống kê `FILTERED`; bảng tham chiếu chốt `C01→Bắc`, `C02→Nam`, `C99` không match.
- Một event hợp lệ đóng góp **1 order/event và amount** vào một khóa `(windowStart,region)`. Ví dụ giả định mỗi event `PAID` là giao dịch thanh toán độc lập; **không** dùng cách này khi nguồn là các snapshot cập nhật của cùng một đơn nếu chưa có logic retraction theo version.
- Khi chưa có kết quả của một nhóm, chương trình có thể phát `PRELIMINARY`; khi nhóm cập nhật trước `ON_TIME`, phát `UPDATE`; sau `ON_TIME`, phát `CORRECTION`.
- `ON_TIME` xảy ra khi `watermark >= windowEnd`; `FINAL_BY_POLICY` khi `watermark >= windowEnd + 3 phút`.
- Event có `occurredAt < watermark` được đếm `lateAccepted` **nếu** cửa sổ vẫn chưa quá ngưỡng chốt; event quá ngưỡng bị đưa vào `tooLate`, không sửa state cũ.
- Bản `FINAL_BY_POLICY` vẫn có thể được sửa **ngoài phạm vi demo** thông qua một generation/correction pipeline mới nếu hợp đồng nghiệp vụ yêu cầu.

### 9.2. Các đợt dữ liệu mẫu

| Đợt | Event | Event time (UTC) | Khu vực | Amount | Tác động |
|---|---|---|---|---:|---|
| 1 | E01 | 09:01:00 | Bắc | 100000 | Nhóm 09:00/Bắc |
| 1 | E02 | 09:03:00 | Bắc | 50000 | Nhóm 09:00/Bắc |
| 1 | E03 | 09:04:00 | Nam | 70000 | Nhóm 09:00/Nam |
| 1 | E04 | 09:06:00 | Bắc | 30000 | Nhóm 09:05/Bắc |
| 1 | E05 | 09:07:00 | Nam | 90000 | Nhóm 09:05/Nam |
| 1 | E06 | 09:02:00 | Bắc | 40000 | `CANCELLED`, loại theo nghiệp vụ |
| 1 | E07 | 09:08:00 | C99 | 20000 | `UNMATCHED` |
| 1 | E08 | 09:02:00 | Nam | `"bad"` | `INVALID` |
| — | — | — | — | — | **Phát PRELIMINARY cho 4 nhóm, rồi watermark = 09:05** |
| 2 | E09 | 09:02:30 | Bắc | 20000 | Late được nhận: CORRECTION 09:00/Bắc |
| 2 | E10 | 09:04:20 | Nam | 10000 | Late được nhận: CORRECTION 09:00/Nam |
| 2 | E02 (lặp) | 09:03:00 | Bắc | 50000 | `DUPLICATE` |
| 2 | E11 | 09:08:00 | Bắc | 40000 | UPDATE 09:05/Bắc |
| 2 | E12 | 09:09:00 | Nam | 20000 | UPDATE 09:05/Nam |
| — | — | — | — | — | **Watermark = 09:08: chốt cửa sổ 09:00** |
| 3 | E13 | 09:01:30 | Bắc | 15000 | `TOO_LATE`, không cập nhật cửa sổ đã chốt |
| 3 | E14 | 09:07:30 | Nam | 10000 | Late so watermark 09:08 nhưng cửa sổ 09:05 còn mở |
| 3 | E15 | 09:08:00 | Bắc | 30000 | Event đúng watermark, nhận bình thường |
| — | — | — | — | — | **Watermark = 09:10, ON_TIME 09:05; rồi 09:13, FINAL 09:05** |

Có **16 lần nhận**, **11 sự kiện được tính**, **4 khóa kết quả hiện hành**. Vì phát nhiều trạng thái, log output có **18 thông báo công bố** — không phải 18 giao dịch kinh doanh.

### 9.3. Code Java 17 độc lập

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class WindowPublicationLifecycleDemo {
    enum Status { PAID, CANCELLED }
    enum PublicationState {
        PRELIMINARY, UPDATE, ON_TIME, CORRECTION, FINAL_BY_POLICY
    }

    record RawEvent(
        String eventId, String orderId, String customerId,
        String statusText, String amountText, String occurredAtText
    ) {}

    record Event(
        String eventId, String orderId, String customerId,
        Status status, BigDecimal amount, Instant occurredAt
    ) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(Event event) implements ParseResult {}
    record Rejected(String eventId, String reason)
        implements ParseResult {}

    record WindowKey(Instant start, String region) {}
    record Totals(long count, BigDecimal revenue) {}

    record Publication(
        WindowKey key, int resultVersion,
        PublicationState state, Totals totals
    ) {}

    static String normalize(String value) {
        return value == null
            ? null : value.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawEvent raw) {
        if (raw == null) return new Rejected("?", "NULL_RECORD");

        String id = normalize(raw.eventId());
        String orderId = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String status = normalize(raw.statusText());

        if (id == null || id.isBlank())
            return new Rejected("?", "MISSING_EVENT_ID");
        if (orderId == null || orderId.isBlank())
            return new Rejected(id, "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected(id, "MISSING_CUSTOMER_ID");
        if (!"PAID".equals(status) && !"CANCELLED".equals(status))
            return new Rejected(id, "INVALID_STATUS");
        if (raw.amountText() == null ||
                !raw.amountText().strip().matches("[0-9]+"))
            return new Rejected(id, "INVALID_AMOUNT");

        BigDecimal amount = new BigDecimal(
            raw.amountText().strip());
        if (amount.signum() <= 0)
            return new Rejected(id, "INVALID_AMOUNT");
        if (raw.occurredAtText() == null)
            return new Rejected(id, "MISSING_TIMESTAMP");

        try {
            Instant occurredAt = OffsetDateTime.parse(
                raw.occurredAtText().strip()).toInstant();

            return new Accepted(new Event(
                id, orderId, customerId,
                Status.valueOf(status), amount, occurredAt));
        } catch (DateTimeParseException ex) {
            return new Rejected(
                id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static RawEvent row(
        String id, String order, String customer, String status,
        String amount, String occurredAt
    ) {
        return new RawEvent(
            id, order, customer, status, amount, occurredAt);
    }

    static final class WindowAccumulator {
        long count;
        BigDecimal revenue = BigDecimal.ZERO;
        int version;
        boolean onTimePublished;

        void add(BigDecimal amount) {
            count = Math.addExact(count, 1L);
            revenue = revenue.add(amount);
        }

        Totals snapshot() {
            return new Totals(count, revenue);
        }
    }

    static final class Simulator {
        private static final long WINDOW_SECONDS = 300;
        private static final long LATENESS_SECONDS = 180;

        private final Map<String, String> regions;
        private final Map<String, Event> seenByEvent = new HashMap<>();
        private final Map<WindowKey, WindowAccumulator> open =
            new HashMap<>();

        // Hai góc nhìn: lịch sử mọi lần phát và bản mới nhất trên mỗi key.
        private final List<Publication> history = new ArrayList<>();
        private final Map<WindowKey, Publication> current =
            new HashMap<>();

        private Instant watermark = Instant.MIN;
        private long received, invalid, duplicates, filtered;
        private long unmatched, tooLate, lateAccepted, included;

        Simulator(Map<String, String> regions) {
            this.regions = Map.copyOf(regions);
        }

        static Instant windowStart(Instant t) {
            long start = Math.floorDiv(
                t.getEpochSecond(), WINDOW_SECONDS)
                * WINDOW_SECONDS;
            return Instant.ofEpochSecond(start);
        }

        static Instant windowEnd(WindowKey key) {
            return key.start().plusSeconds(WINDOW_SECONDS);
        }

        static Comparator<WindowKey> keyOrder() {
            return Comparator.comparing(WindowKey::start)
                .thenComparing(WindowKey::region);
        }

        // Công bố một SNAPSHOT, không phải một khoản cộng dồn mới.
        private void publish(
            WindowKey key,
            WindowAccumulator acc,
            PublicationState publicationState
        ) {
            int newVersion = Math.addExact(acc.version, 1);
            acc.version = newVersion;
            Publication next = new Publication(
                key, newVersion, publicationState, acc.snapshot());

            Publication previous = current.get(key);
            if (previous != null &&
                    previous.resultVersion() >= newVersion) {
                throw new IllegalStateException(
                    "STALE_RESULT_VERSION " + key);
            }

            current.put(key, next); // upsert giả lập trong một JVM
            history.add(next);     // log lịch sử: KHÔNG SUM các bản
            System.out.printf(
                "EMIT %s %s | %s | v%d | count=%d | revenue=%s%n",
                publicationState,
                key.start(), key.region(), newVersion,
                next.totals().count(),
                next.totals().revenue().toPlainString());
        }

        void accept(RawEvent raw) {
            received++;
            ParseResult parsed = parse(raw);
            if (parsed instanceof Rejected) {
                invalid++;
                return;
            }

            Event event = ((Accepted) parsed).event();
            Event old = seenByEvent.putIfAbsent(
                event.eventId(), event);
            if (old != null) {
                if (!old.equals(event)) {
                    throw new IllegalStateException(
                        "CONFLICTING_EVENT_ID " + event.eventId());
                }
                duplicates++;
                return;
            }

            if (event.status() != Status.PAID) {
                filtered++;
                return;
            }

            String region = regions.get(event.customerId());
            if (region == null) {
                unmatched++;
                return;
            }

            WindowKey key = new WindowKey(
                windowStart(event.occurredAt()), region);

            Instant finalAt = windowEnd(key)
                .plusSeconds(LATENESS_SECONDS);
            if (!finalAt.isAfter(watermark)) {
                tooLate++;
                return;
            }

            if (event.occurredAt().isBefore(watermark)) {
                // Late so với watermark, nhưng cửa sổ còn sửa được.
                lateAccepted++;
            }

            WindowAccumulator acc = open.computeIfAbsent(
                key, ignored -> new WindowAccumulator());
            acc.add(event.amount());
            included++;

            // Nếu nhóm đã từng phát, gửi ảnh mới THAY ảnh cũ.
            if (acc.version > 0) {
                publish(
                    key, acc,
                    acc.onTimePublished
                        ? PublicationState.CORRECTION
                        : PublicationState.UPDATE);
            }
        }

        // Trigger sớm: phát ảnh chụp hiện tại cho nhóm chưa phát.
        void publishPreliminary() {
            open.keySet().stream()
                .sorted(keyOrder())
                .forEach(key -> {
                    WindowAccumulator acc = open.get(key);
                    if (acc != null && acc.version == 0) {
                        publish(
                            key, acc, PublicationState.PRELIMINARY);
                    }
                });
        }

        void advanceWatermark(Instant next) {
            if (next.isBefore(watermark)) {
                throw new IllegalArgumentException(
                    "WATERMARK_MOVED_BACKWARDS");
            }
            watermark = next;

            List<WindowKey> keys = open.keySet().stream()
                .sorted(keyOrder()).toList();

            for (WindowKey key : keys) {
                WindowAccumulator acc = open.get(key);
                if (acc == null) continue;

                // ON_TIME ở cuối cửa sổ theo event time.
                if (!acc.onTimePublished &&
                        !windowEnd(key).isAfter(watermark)) {
                    publish(key, acc, PublicationState.ON_TIME);
                    acc.onTimePublished = true;
                }

                // FINAL sau allowed lateness, dọn accumulator.
                Instant finalAt = windowEnd(key)
                    .plusSeconds(LATENESS_SECONDS);
                if (!finalAt.isAfter(watermark)) {
                    publish(
                        key, acc, PublicationState.FINAL_BY_POLICY);
                    open.remove(key);
                }
            }
        }

        void summary() {
            long finalCount = current.values().stream()
                .mapToLong(p -> p.totals().count())
                .sum();

            BigDecimal finalRevenue = current.values().stream()
                .map(p -> p.totals().revenue())
                .reduce(BigDecimal.ZERO, BigDecimal::add);

            BigDecimal naiveHistorySum = history.stream()
                .map(p -> p.totals().revenue())
                .reduce(BigDecimal.ZERO, BigDecimal::add);

            System.out.printf(
                "received=%d invalid=%d duplicates=%d " +
                "filtered=%d unmatched=%d tooLate=%d " +
                "included=%d lateAccepted=%d " +
                "publications=%d currentKeys=%d openKeys=%d%n",
                received, invalid, duplicates, filtered,
                unmatched, tooLate, included, lateAccepted,
                history.size(), current.size(), open.size());

            current.entrySet().stream()
                .sorted(Map.Entry.comparingByKey(keyOrder()))
                .forEach(entry -> {
                    Publication p = entry.getValue();
                    System.out.printf(
                        "CURRENT %s | %s | v%d | %s " +
                        "| count=%d | revenue=%s%n",
                        p.key().start(), p.key().region(),
                        p.resultVersion(), p.state(),
                        p.totals().count(),
                        p.totals().revenue().toPlainString());
                });

            System.out.printf(
                "currentCount=%d currentRevenue=%s " +
                "naiveHistorySum=%s%n",
                finalCount, finalRevenue.toPlainString(),
                naiveHistorySum.toPlainString());

            if (received != invalid + duplicates + filtered
                    + unmatched + tooLate + included
                    || finalCount != included
                    || finalRevenue.compareTo(
                        new BigDecimal("470000")) != 0
                    || history.size() != 18
                    || current.size() != 4
                    || !open.isEmpty()) {
                throw new AssertionError(
                    "RECONCILIATION_FAILED");
            }
        }
    }

    public static void main(String[] args) {
        Simulator sim = new Simulator(
            Map.of("C01", "Bắc", "C02", "Nam"));

        // Đợt 1: đủ bốn group để hiển thị bản tạm.
        List<RawEvent> chunk1 = List.of(
            row("E01", "O101", "C01", "PAID", "100000",
                "2026-11-01T09:01:00Z"),
            row("E02", "O102", "C01", "PAID", "50000",
                "2026-11-01T09:03:00Z"),
            row("E03", "O103", "C02", "PAID", "70000",
                "2026-11-01T09:04:00Z"),
            row("E04", "O104", "C01", "PAID", "30000",
                "2026-11-01T09:06:00Z"),
            row("E05", "O105", "C02", "PAID", "90000",
                "2026-11-01T09:07:00Z"),
            row("E06", "O106", "C01", "CANCELLED", "40000",
                "2026-11-01T09:02:00Z"),
            row("E07", "O107", "C99", "PAID", "20000",
                "2026-11-01T09:08:00Z"),
            row("E08", "O108", "C02", "PAID", "bad",
                "2026-11-01T09:02:00Z")
        );

        List<RawEvent> chunk2 = List.of(
            row("E09", "O109", "C01", "PAID", "20000",
                "2026-11-01T09:02:30Z"),
            row("E10", "O110", "C02", "PAID", "10000",
                "2026-11-01T09:04:20Z"),
            row(" e02 ", "O102", "C01", " paid ", "50000",
                "2026-11-01T09:03:00Z"),
            row("E11", "O111", "C01", "PAID", "40000",
                "2026-11-01T09:08:00Z"),
            row("E12", "O112", "C02", "PAID", "20000",
                "2026-11-01T09:09:00Z")
        );

        List<RawEvent> chunk3 = List.of(
            row("E13", "O113", "C01", "PAID", "15000",
                "2026-11-01T09:01:30Z"),
            row("E14", "O114", "C02", "PAID", "10000",
                "2026-11-01T09:07:30Z"),
            row("E15", "O115", "C01", "PAID", "30000",
                "2026-11-01T09:08:00Z")
        );

        chunk1.forEach(sim::accept);
        sim.publishPreliminary(); // 4 ảnh chụp v1
        sim.advanceWatermark(
            Instant.parse("2026-11-01T09:05:00Z"));

        chunk2.forEach(sim::accept);
        sim.advanceWatermark(
            Instant.parse("2026-11-01T09:08:00Z"));

        chunk3.forEach(sim::accept);
        sim.advanceWatermark(
            Instant.parse("2026-11-01T09:10:00Z"));
        sim.advanceWatermark(
            Instant.parse("2026-11-01T09:13:00Z"));

        sim.summary();
    }
}
```

### 9.4. Kết quả dự kiến

Dưới đây là lịch sử các thông báo output theo thứ tự xử lý. Mỗi dòng `EMIT` là một **bản snapshot có version của nhóm**, không phải một sự kiện nguồn:

```text
EMIT PRELIMINARY 2026-11-01T09:00:00Z | Bắc | v1 | count=2 | revenue=150000
EMIT PRELIMINARY 2026-11-01T09:00:00Z | Nam | v1 | count=1 | revenue=70000
EMIT PRELIMINARY 2026-11-01T09:05:00Z | Bắc | v1 | count=1 | revenue=30000
EMIT PRELIMINARY 2026-11-01T09:05:00Z | Nam | v1 | count=1 | revenue=90000
EMIT ON_TIME 2026-11-01T09:00:00Z | Bắc | v2 | count=2 | revenue=150000
EMIT ON_TIME 2026-11-01T09:00:00Z | Nam | v2 | count=1 | revenue=70000
EMIT CORRECTION 2026-11-01T09:00:00Z | Bắc | v3 | count=3 | revenue=170000
EMIT CORRECTION 2026-11-01T09:00:00Z | Nam | v3 | count=2 | revenue=80000
EMIT UPDATE 2026-11-01T09:05:00Z | Bắc | v2 | count=2 | revenue=70000
EMIT UPDATE 2026-11-01T09:05:00Z | Nam | v2 | count=2 | revenue=110000
EMIT FINAL_BY_POLICY 2026-11-01T09:00:00Z | Bắc | v4 | count=3 | revenue=170000
EMIT FINAL_BY_POLICY 2026-11-01T09:00:00Z | Nam | v4 | count=2 | revenue=80000
EMIT UPDATE 2026-11-01T09:05:00Z | Nam | v3 | count=3 | revenue=120000
EMIT UPDATE 2026-11-01T09:05:00Z | Bắc | v3 | count=3 | revenue=100000
EMIT ON_TIME 2026-11-01T09:05:00Z | Bắc | v4 | count=3 | revenue=100000
EMIT ON_TIME 2026-11-01T09:05:00Z | Nam | v4 | count=3 | revenue=120000
EMIT FINAL_BY_POLICY 2026-11-01T09:05:00Z | Bắc | v5 | count=3 | revenue=100000
EMIT FINAL_BY_POLICY 2026-11-01T09:05:00Z | Nam | v5 | count=3 | revenue=120000
received=16 invalid=1 duplicates=1 filtered=1 unmatched=1 tooLate=1 included=11 lateAccepted=3 publications=18 currentKeys=4 openKeys=0
CURRENT 2026-11-01T09:00:00Z | Bắc | v4 | FINAL_BY_POLICY | count=3 | revenue=170000
CURRENT 2026-11-01T09:00:00Z | Nam | v4 | FINAL_BY_POLICY | count=2 | revenue=80000
CURRENT 2026-11-01T09:05:00Z | Bắc | v5 | FINAL_BY_POLICY | count=3 | revenue=100000
CURRENT 2026-11-01T09:05:00Z | Nam | v5 | FINAL_BY_POLICY | count=3 | revenue=120000
currentCount=11 currentRevenue=470000 naiveHistorySum=1900000
```

### 9.5. Giải thích các mốc công bố

| Mốc | Watermark | Nhóm 09:00 | Nhóm 09:05 |
|---|---|---|---|
| Sau chunk 1 | Chưa tiến | PRELIMINARY: Bắc 150000, Nam 70000 | PRELIMINARY: Bắc 30000, Nam 90000 |
| Sau `09:05` | 09:05 | ON_TIME, chưa final | Vẫn nhận dữ liệu |
| Nhận E09/E10 | 09:05 | CORRECTION: Bắc 170000, Nam 80000 | Không đổi |
| Nhận E11/E12 | 09:05 | Không đổi | UPDATE: Bắc 70000, Nam 110000 |
| Sau `09:08` | 09:08 | FINAL_BY_POLICY, dọn state | Chưa tới ON_TIME |
| Nhận E13/E14/E15 | 09:08 | E13 TOO_LATE, không thay | E14/E15 UPDATE: Nam 120000, Bắc 100000 |
| Sau `09:10` | 09:10 | Đã chốt | ON_TIME |
| Sau `09:13` | 09:13 | Đã chốt | FINAL_BY_POLICY, dọn state |

Đặc biệt:

- `E09` và `E10` đến **sau** watermark 09:05 nhưng vẫn trong hạn 3 phút của cửa sổ 09:00 → **CORRECTION**, không phải mất dữ liệu.
- `E13` đến khi watermark 09:08, bằng ngưỡng chốt của cửa sổ 09:00 → **TOO_LATE** theo quy tắc nửa mở của demo.
- `E14` có event time 09:07:30, nhỏ hơn watermark 09:08 nhưng thuộc cửa sổ 09:05–09:10 chưa tới ngưỡng chốt → **lateAccepted** và UPDATE.
- `E15` có event time đúng watermark 09:08 → **không** được xem là late theo điều kiện `eventTime < watermark`.
- `ON_TIME` và `FINAL_BY_POLICY` có thể phát cùng một con số nếu không có thêm event; chúng khác **trạng thái/hợp đồng** chứ không nhất thiết khác amount.

### 9.6. Đối soát số dòng, số tiền và số phiên bản

```text
received
  = invalid + duplicates + filtered + unmatched + tooLate + included
  = 1 + 1 + 1 + 1 + 1 + 11 = 16

lateAccepted = 3
  (E09, E10, E14; đây là TẬP CON của included, không cộng lần hai)

CURRENT [09:00,Bắc]  = 100000 + 50000 + 20000 = 170000 (3)
CURRENT [09:00,Nam]  = 70000 + 10000          = 80000  (2)
CURRENT [09:05,Bắc]  = 30000 + 40000 + 30000 = 100000 (3)
CURRENT [09:05,Nam]  = 90000 + 20000 + 10000 = 120000 (3)

SUM(current.count)   = 3 + 2 + 3 + 3 = 11
SUM(current.revenue) = 170000 + 80000 + 100000 + 120000
                     = 470000 VND

publicationCount = 18 bản output,
nhưng chỉ có 4 resultKey hiện hành.

Nếu SUM(history.revenue) như SUM giao dịch:
  340000 (previews)
+ 220000 (on-time 09:00)
+ 250000 (corrections 09:00)
+ 180000 (updates 09:05 lần đầu)
+ 250000 (final 09:00)
+ 220000 (updates 09:05 lần sau)
+ 220000 (on-time 09:05)
+ 220000 (final 09:05)
= 1900000 VND  ← SAI cho doanh thu thực
```

**Đối soát đúng** cần kiểm tra: mỗi sự kiện `PAID` hợp lệ chỉ đóng góp **một lần**, state mỗi nhóm bằng tổng các đóng góp được chấp nhận, và sink chỉ dùng bản mới nhất trên từng khóa. Đếm 18 thông báo công bố không thể thay đếm 11 sự kiện included.

### 9.7. Giới hạn của code

- `Map`, `List` và watermark là mô phỏng **trong một JVM**, không bền vững sau crash và không có broker/offset thật.
- `seenByEvent` giữ ID không giới hạn; production cần dedup state với retention phù hợp và sink idempotent.
- `current` dùng khóa `WindowKey` và phiên bản tăng trong RAM; trên database nhiều writer cần **CAS/transaction/fencing tại sink**.
- Demo không giải quyết sự kiện cùng `orderId` có nhiều version hay refund: với snapshot trạng thái đơn phải **rút đóng góp cũ**, còn với ledger tài chính phải áp dụng bút toán.
- `history` giữ toàn bộ các bản công bố để minh họa lỗi cộng sai; production cần retention, access control và tách read model.
- Mỗi khu vực có **một cửa sổ khi có sự kiện**; các cửa sổ rỗng không được tạo tự động. Muốn hiển thị 0 cần dữ liệu danh mục/key và lịch cửa sổ.
- Trạng thái chốt ở đây do **watermark + 180 giây**; không phải yêu cầu kế toán hoặc chứng minh nguồn đã đủ mọi giao dịch.
- Kết quả mẫu là **chưa qua QA chuyên môn/biên dịch** trong bước viết knowledge; logic được trình bày để kiểm tra ở giai đoạn sau.

## 10. Khi sửa/xóa một sự kiện đã đóng góp

Đến muộn không phải kiểu thay đổi duy nhất. Một đơn có thể đổi từ `PAID` sang `CANCELLED` hoặc cập nhật amount.

Nếu state hiện hành chứa:

```text
O101/v1, PAID 100000, group=(Bắc,09:00)
```

rồi nguồn phát trạng thái mới:

```text
O101/v2, CANCELLED, group=(Bắc,09:00)
```

thì kết quả phải **giảm 1 đơn và 100000 VND** nếu hợp đồng báo cáo đếm các đơn đang `PAID`. Không thể chỉ cộng `CANCELLED=0` mà quên rút đóng góp cũ.

Công thức ở cấp nhóm:

\[
\mathrm{AggregateNew}
= \mathrm{AggregateOld}
- \mathrm{oldContribution}
+ \mathrm{newContribution}.
\]

Nếu đơn chuyển từ Bắc sang Nam, phải giảm **Bắc** và tăng **Nam**. Nếu sửa `occurredAt` làm đổi cửa sổ, phải giảm cửa sổ cũ và tăng cửa sổ mới.

### 10.1. Nếu đã FINAL thì rút đóng góp ở đâu?

Nếu state cửa sổ đã bị dọn, không thể giả định còn dữ liệu chi tiết để tính delta. Một số lựa chọn:

1. Giữ state thực thể/ledger chi tiết lâu hơn state cửa sổ để hỗ trợ correction.
2. Tái tính từ raw/event log trong một **generation mới**.
3. Phát bút toán điều chỉnh ở kỳ hiện tại theo chính sách tài chính.
4. Cách ly yêu cầu hiệu chỉnh vượt hạn và xử lý thủ công theo quy trình có phê duyệt.

Bản `FINAL_BY_POLICY` đã xuất không nên bị một worker cũ ghi đè tùy tiện bằng kết quả chưa đủ; correction sau final cần **đường đi riêng với version/generation và tính nhất quán cao hơn**.

## 11. Kết quả tạm trong batch và micro-batch

Batch cũng có thể có kết quả tạm:

- Worker A xử lý 40% file đã chốt, tạo partial sum 200000.
- Worker B xử lý phần còn lại nhưng chưa xong.
- Dashboard theo dõi tiến độ có thể thấy `200000 (PARTIAL)`.
- Khi mọi partition hoàn tất, dedup toàn cục và join được đối soát, bản cuối của **snapshot này** mới có thể công bố.

Không nên biến kết quả partial thành báo cáo chính thức chỉ vì nó đã được ghi thành công vào database.

### 11.1. “Batch đã đọc hết” khác “nguồn không còn dữ liệu đến muộn”

Một manifest chốt file lúc `T1` có thể hoàn chỉnh cho snapshot `S1`, nhưng nguồn có thể gửi thêm giao dịch cũ lúc `T2`. Báo cáo S1 **đúng trong phạm vi S1** mà vẫn thiếu giao dịch mới xuất hiện sau đó nếu mục tiêu là toàn bộ lịch sử tính tới T2.

Khi cần bổ sung, tạo **run/snapshot hoặc generation mới**, không tự sửa manifest cũ sau khi đã công bố.

### 11.2. Micro-batch là nhiều lát cắt, không phải một kết quả cuối

Mỗi micro-batch có thể hoàn tất theo offset riêng, nhưng state của cửa sổ event time có thể kéo dài **qua nhiều micro-batch**. Kết quả partial ở batch N được cập nhật trong batch N+1 khi late event tới. Cơ chế checkpoint phải ghi nhận **cả state và tiến độ nguồn**, không chỉ “đã chạy xong lô”.

## 12. Trường hợp streaming phân tán: không chỉ đóng theo đồng hồ của một worker

### 12.1. Nhiều partition có tốc độ khác nhau

Giả sử:

```text
Partition A: event time tới 09:20
Partition B: event time mới tới 09:04
Partition C: tạm ngừng gửi
```

Nếu một worker dùng `max(eventTime)` của A để đóng cửa sổ 09:00 cho cả hệ thống, giao dịch từ B có thể bị loại nhầm. Watermark hợp nhất phải theo quy tắc của engine và các partition, có xét idleness.

### 12.2. Một khóa phải có quy tắc sở hữu state

Hai worker cùng ghi `(Bắc,09:00)` có thể phát hai bản `v3` khác nhau nếu chỉ tự tăng biến cục bộ. Cần:

- Phân vùng theo key hoặc giao thức sở hữu state.
- Checkpoint/changelog với sequence nhất quán.
- Idempotent sink hoặc transaction có điều kiện.
- Quy tắc chuyển state và timer khi rescale/rebalance.
- **Fencing token** để worker cũ không ghi tiếp sau failover/cutover.

Chỉ dùng `parallelStream()` trong Java không tự cung cấp các bảo đảm này.

### 12.3. Fan-out và tính cộng được của state

Sau join 1:N hoặc N:M, số dòng có thể tăng. Nếu mỗi đơn có ba item rồi join thêm hai promo, một đơn có thể phát sáu dòng; `SUM(order.amount)` trên kết quả nhân chéo là sai.

Điều đó ảnh hưởng trực tiếp **kết quả được công bố**, không chỉ hiệu suất. Cần chốt grain trước join, dedup theo khóa nghiệp vụ và tổng hợp đúng đơn vị. Với weighted average, giữ `(weightedSum,weightSum)`, không làm tròn trung bình ở mỗi partition rồi cộng/average tùy ý.

## 13. Checkpoint, replay và output idempotency

Giả sử worker xử lý một late event, tạo `CORRECTION v3`, rồi crash trước khi cập nhật offset. Khi chạy lại:

- Nếu state đã chứa event nhưng nguồn replay lại và dedup state không nhất quán, có thể cộng hai lần.
- Nếu offset được commit nhưng state chưa chứa event, có thể bỏ mất đóng góp.
- Nếu sink đã ghi `v3` nhưng state/offset rollback, có thể phát lại `v3`.
- Nếu worker phát một bản `v2` từ state cũ **sau** khi sink có `v3`, có nguy cơ ghi đè ngược.

Cần phối hợp **source position, state/checkpoint, publication version và sink** theo phạm vi bảo đảm của engine. Một cách tổng quát:

```text
eventId → dedup state (hoặc unique constraint)
(windowKey → aggregate state, resultVersion, timers)
checkpoint ↔ source position
publication → idempotent UPSERT/changelog sink
sink → kiểm tra resultVersion và writer epoch
```

**Exactly-once** chỉ có ý nghĩa trong phạm vi nguồn/state/sink được triển khai tương thích. Nó không bảo đảm rằng mọi API HTTP, email hoặc side effect khác được gọi đúng một lần. Với side effect ngoài transaction, cần idempotency key/outbox/saga hoặc quy trình hòa giải.

## 14. Khi thời điểm chốt không thể xác định đáng tin

Đôi khi không có watermark tốt vì nguồn mất kết nối hoặc timestamp đến quá chậm. Các lựa chọn:

- Chấp nhận kết quả **provisional lâu hơn**, công bố độ trễ/độ bao phủ rõ ràng.
- Sử dụng timeout vận hành để phát kết quả **theo processing time**, nhưng vẫn đánh dấu chưa đủ event time.
- Chốt theo **manifest/snapshot nguồn** nếu đang kết hợp batch + CDC.
- Hẹn ngày/kỳ kiểm tra lại khi nguồn có khả năng cung cấp dữ liệu đầy đủ.
- Áp dụng business cutoff có quy tắc riêng và kênh điều chỉnh hậu chốt.

Không nên “ép watermark chạy nhanh hơn” chỉ để dashboard hiển thị trạng thái FINAL; hệ quả có thể là tăng TOO_LATE, báo cáo thiếu và chi phí backfill.

### 14.1. Backpressure làm tình huống khó hơn

Giả sử nhận 5.000 event/s nhưng chỉ xử lý 3.000 event/s trong 10 phút. Nếu không có dropping và buffer đủ chỗ, backlog tăng lý tưởng hóa:

\[
(5000-3000)\times600=1{,}200{,}000 \text{ event}.
\]

Khi queue lag tăng, các event có thể tới operator sau mốc chốt. Cần theo dõi:

- **Ingress rate** và **processing rate**.
- **Consumer lag** / backlog và độ tuổi event trong queue.
- **Watermark lag** và số partition idle.
- Số và amount của `lateAccepted`, `tooLate`.
- State size, TTL evictions, checkpoint duration/failures.
- Tần suất correction, sink retries, writer conflicts.
- Thời gian từ event occurrence tới bản ON_TIME/FINAL.

Backpressure giúp điều tiết tải; watermark hỗ trợ quyết định thời gian sự kiện. Đây là **hai cơ chế khác nhau**; không sửa event time bằng processing time để che lag.

## 15. Kiểm chứng dữ liệu và kết quả công bố

### 15.1. Đối soát theo từng bước

Các chỉ số điển hình:

| Chỉ số | Ý nghĩa |
|---|---|
| `received` | Số lần nhận bản ghi |
| `invalid` | Payload/schema/amount/timestamp sai |
| `duplicates` | Bản gửi lại đã nhận diện |
| `conflicts` | Cùng ID/phiên bản nhưng nội dung mâu thuẫn |
| `filtered` | Hợp lệ nhưng không thuộc KPI nghiệp vụ |
| `unmatched` | Không tìm được tham chiếu ở join |
| `lateAccepted` | Đến sau watermark nhưng vẫn chấp nhận; **tập con của included** |
| `tooLate` | Không cập nhật trực tiếp vì đã vượt ngưỡng chốt |
| `included` | Sự kiện thực sự đóng góp vào state |
| `publicationCount` | Số lần phát ảnh kết quả, không phải số event |
| `currentKeys` | Số nhóm hiện hành có bản công bố |
| `finalByPolicyCount` | Số nhóm đã chốt theo chính sách |
| `correctionCount` | Số lần thay đổi kết quả sau ON_TIME |
| `sourceCheckpoint` | Điểm nguồn tương ứng với state |
| `resultVersionConflict` | Bản ghi cùng version nhưng khác payload ở sink |

Với dữ liệu mẫu:

```text
16 received
 = 1 invalid + 1 duplicate + 1 filtered
 + 1 unmatched + 1 tooLate + 11 included

11 included
 = 3 (09:00/Bắc) + 2 (09:00/Nam)
 + 3 (09:05/Bắc) + 3 (09:05/Nam)

18 output publications
→ 4 currentKeys
→ 470000 VND hiện hành
```

Nếu chỉ kiểm tra tổng `470000` mà không kiểm tra trạng thái/version của từng window, hệ thống vẫn có thể hiển thị bản PRELIMINARY ở một khu vực và bản FINAL ở khu vực khác mà không cho người dùng biết.

### 15.2. Kiểm thử cần có

1. **Early trigger:** nhóm có hai event thì phát một PRELIMINARY gồm cả hai, không phải “final”.
2. **UPDATE trước watermark cuối:** thêm event sau PRELIMINARY làm tăng version, giữ cùng resultKey.
3. **ON_TIME đúng ranh giới:** watermark = windowEnd tạo bản ON_TIME, vẫn giữ state nếu còn allowed lateness.
4. **Late nhưng còn hạn:** event time cũ hơn watermark, window chưa final, phát CORRECTION khi đã ON_TIME.
5. **Late trước ON_TIME:** event cũ hơn watermark nhưng cửa sổ còn mở; chính sách demo phát UPDATE.
6. **Too late đúng ngưỡng:** watermark = windowEnd+lateness thì không cập nhật state cũ.
7. **Ranh giới cửa sổ:** event time = windowEnd thuộc cửa sổ tiếp theo.
8. **Duplicate:** cùng eventId/payload được gửi lại, không cộng tiền lần nữa dù đã công bố.
9. **Conflict:** cùng eventId khác amount phải chặn/cách ly, không chọn bản đến sau.
10. **Cancelled/unmatched/invalid:** các nhánh có bộ đếm riêng, không lặng lẽ mất dữ liệu.
11. **Chỉ số chồng lấp:** `lateAccepted` là tập con của included, không cộng lần nữa trong phương trình received.
12. **Sink history vs current:** có 18 output lịch sử nhưng 4 nhóm hiện hành; `SUM(history)` sai.
13. **Version đảo thứ tự:** kết quả v2 đến sau v4, sink giữ v4.
14. **Rescale/restart:** state/timer/watermark và tiến độ nguồn phục hồi nhất quán.
15. **Business correction sau FINAL:** không ghi đè generation cũ tùy tiện; dùng quy trình hiệu chỉnh.
16. **Input vượt khả năng xử lý:** kiểm tra lag, backpressure, state growth và số too-late.

### 15.3. Phân biệt đúng tính toán và đúng khả năng quan sát

Một kết quả có thể đúng **cho dữ liệu đã nhận**, nhưng không đúng **cho toàn bộ sự kiện đã xảy ra**, nếu nguồn thiếu, timestamp sai, reference snapshot khác hoặc dữ liệu đến sau deadline.

Vì vậy nên kèm metadata ở báo cáo:

```text
metric: paidRevenueVnd
timeBasis: EVENT_TIME
window: [2026-11-01T09:00Z, 2026-11-01T09:05Z)
region: Bắc
count: 3
revenue: 170000
publicationState: FINAL_BY_POLICY
resultVersion: 4
allowedLateness: PT3M
sourceSnapshotOrCheckpoint: ...
algorithmVersion: ...
publishedAt: ...
```

Các metadata `...` là chỗ trống phải được hệ thống thực điền bằng thông tin có thật, không phải bằng chứng tự động rằng tất cả nguồn đã được đối soát.

## 16. Sai lầm phổ biến

- **“Đã emit nghĩa là đã hoàn tất.”** Early trigger tạo kết quả tạm, không chứng minh đủ dữ liệu.
- **“Khi watermark qua cuối cửa sổ thì không thể còn sự kiện cũ.”** Late event vẫn có thể tới.
- **“FINAL theo watermark chính là chốt kế toán.”** Đây là hai loại hợp đồng khác nhau.
- **“Cứ append mọi bản output rồi SUM.”** Snapshot/correction bị cộng trùng thành doanh thu giả.
- **“Cùng một khóa có version cao hơn là giao dịch mới.”** Version là lần công bố của **cùng chỉ số**.
- **“Allowed lateness bằng TTL tất cả state.”** Retention/dedup/join state có vòng đời khác.
- **“Late so watermark chắc chắn đã too late.”** Cần so ngưỡng **cuối cửa sổ + hạn**.
- **“Kết quả chốt là không bao giờ cần hiệu chỉnh.”** Business correction có thể được yêu cầu sau final.
- **“Lấy `Instant.now()` để chốt event-time window.”** Đồng hồ worker không thay watermark đúng.
- **“Chỉ cần khóa theo ngày mà bỏ windowStart, region.”** Dễ ghi đè các nhóm khác.
- **“Đổi thuật toán và giữ chung generation.”** Làm trộn kết quả khác semantics.
- **“Checkpoint đồng nghĩa sink đã ghi đúng một lần.”** Cần phối hợp source/state/sink.
- **“Dùng một `HashMap` cho nhiều worker là đủ.”** Không giải quyết concurrency và recovery phân tán.
- **“Watermark một partition đại diện tất cả.”** Partition chậm/idle có thể làm đóng sai.
- **“Bỏ quá hạn vì ít dòng.”** Ít event nhưng amount lớn có thể gây sai báo cáo đáng kể.
- **“Chỉ kiểm tra tổng tiền cuối.”** Có thể sai cửa sổ, vùng, số phiên bản và trạng thái công bố.

## 17. Câu hỏi và bài tập vận dụng

1. Một cửa sổ có bản PRELIMINARY `150000`, ON_TIME `150000`, CORRECTION `170000` và FINAL `170000`. Tổng doanh thu hiện hành là bao nhiêu? Vì sao không phải `640000`?
2. Phân biệt **snapshot/upsert**, **delta** và **changelog UPDATE_BEFORE/UPDATE_AFTER**. Nếu consumer nhầm snapshot với delta, lỗi gì xảy ra?
3. Với cửa sổ `[09:00,09:05)`, allowed lateness 3 phút, watermark `09:06`, event time `09:02`: cho phép sửa hay không theo chính sách bài?
4. Khi watermark đúng `09:08`, event time `09:01:30` được xử lý ra sao? Vì sao đây là quá hạn theo demo?
5. Watermark `09:08`, event time `09:07:30`: tại sao event là late theo watermark nhưng vẫn có thể được chấp nhận trong cửa sổ `09:05–09:10`?
6. Khi cập nhật một bản PRELIMINARY đã phát, nên phát một **snapshot mới** hay **delta**? Câu trả lời phụ thuộc hợp đồng sink thế nào?
7. Hãy giải thích tại sao `lateAccepted=3` không được cộng như nhánh thứ bảy vào phương trình `received=16`.
8. Với 18 bản công bố trong ví dụ, hãy chọn các bản mới nhất của bốn `resultKey` rồi tính `SUM=470000`.
9. Một cửa sổ đã FINAL thì nhận được `OrderCancelled` của đơn trước đó. Cần dữ liệu gì để rút đóng góp cũ? Khi nào phải rebuild?
10. Đề xuất output schema có `windowStart,windowEnd,region,resultVersion,publicationState,generation,sourceCheckpoint` và giải thích khóa unique.
11. Một job backfill G2 được chạy từ snapshot cũ trong khi live G1 vẫn nhận sự kiện. Làm thế nào tránh G2 công bố thiếu dữ liệu và ghi đè G1?
12. Nếu watermark không tiến vì một partition idle, trạng thái cửa sổ và tài nguyên có thể gặp vấn đề gì? Có đánh đổi gì khi bật idle detection?
13. Tại sao một bản `CORRECTION v3` ghi ra sink rồi worker crash có thể cần phát lại? Làm sao đảm bảo retry không làm tăng tiền?
14. Vẽ vòng đời một tumbling window có early trigger, ON_TIME, CORRECTION và FINAL_BY_POLICY; nêu chính sách khi phát hiện TOO_LATE.
15. Một báo cáo ngày ở New York có DST. Vì sao không lấy `start+24h` làm cuối ngày và dùng điều kiện `[start,end]`?
16. Chọn KPI “số sự kiện worker xử lý mỗi phút” và “doanh thu mỗi phút theo lúc giao dịch”. KPI nào hợp với processing time, KPI nào hợp với event time?
17. Với backpressure kéo dài, processing time chậm hơn event time; điều gì xảy ra với queue, watermark lag, too-late events và SLA công bố?
18. Hãy bổ sung test vào ví dụ Java để một event đã được tính đổi amount và nhóm vùng. Vì sao cần giữ trạng thái cũ hoặc replay để tính retraction?
19. Nếu công bố một bản tổng `ON_TIME` cho mỗi vùng, một số vùng đã đến hạn còn một số vùng chưa, UI cần biểu diễn completeness và trạng thái theo key thế nào?
20. Đề xuất tiêu chí cho **business close** của một báo cáo kế toán khác với thời điểm **FINAL_BY_POLICY** của streaming.

**Ghi nhớ:** **Kết quả tạm thời** giúp người dùng có số liệu sớm, **kết quả cập nhật** phản ánh các đóng góp được bổ sung hoặc sửa, còn **thời điểm chốt** xác định ranh giới thay đổi được phép theo một hợp đồng cụ thể. Một cửa sổ có thể phát **nhiều phiên bản** nhưng chỉ có **một kết quả hiện hành trên mỗi khóa và generation**. Khi xử lý bằng Java Collections/Stream API, batch, streaming hoặc hệ thống phân tán trong **DATA_PROCESSING**, cần nhất quán về event time, watermark, allowed lateness, state/TTL, checkpoint, idempotency, phiên bản sink và quy trình backfill; đồng thời đối soát **sự kiện đã nhận, đóng góp được tính, bản công bố và kết quả được hiển thị**.
