# Chốt phạm vi dữ liệu trước khi bắt đầu xử lý

> **Xử lý theo lô · DATA_PROCESSING** — Một job batch cần biết **chính xác những dữ liệu nào thuộc lần chạy** trước khi bắt đầu chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp. Nếu chương trình vừa đọc vừa tự phát hiện thêm tệp, đọc bảng tham chiếu đang thay đổi hoặc dùng điều kiện ngày không rõ múi giờ, cùng một `runId` có thể cho hai kết quả khác nhau. Bài này thiết kế **hợp đồng phạm vi đầu vào** (*input scope contract*) để xử lý theo lô bằng Java Collections/Stream API có thể đối soát, chạy lại và mở rộng sang hệ thống streaming, phân tán mà không bỏ sót hoặc tính trùng dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao phải **chốt tập nguồn**, **khoảng thời gian**, **phiên bản dữ liệu tham chiếu** và **quy tắc xử lý** trước khi thực thi batch.
2. Phân biệt **phạm vi tệp/bản ghi được đọc**, **phạm vi sự kiện được tính**, **snapshot nhất quán** và **mốc tiến độ nguồn**.
3. Dùng *manifest* tệp hoặc snapshot cơ sở dữ liệu để cố định đầu vào; nhận biết giới hạn của việc chỉ “liệt kê file” hoặc chỉ ghi một timestamp.
4. Định nghĩa ranh giới thời gian **nửa mở** `[start, end)` theo `Instant`, chuyển từ ngày kinh doanh và `ZoneId`, không lẫn event time với ingestion/processing time.
5. Thiết kế Java 17 với `record`, `List`, `Map`, `BigDecimal`, `Instant`, `OffsetDateTime` và Stream API để đọc đúng tập nguồn đã chốt rồi đối soát từng nhánh.
6. Xây dựng quy tắc xử lý dữ liệu đến muộn, thất bại giữa lô, chạy lại, chạy bù, phiên bản báo cáo và công bố nguyên tử.
7. Hiểu các yêu cầu bổ sung về state, watermark, CDC, backpressure, partition, phân phối và tính nhất quán khi batch phối hợp streaming hoặc xử lý phân tán.

## 2. “Phạm vi dữ liệu” không chỉ là khoảng ngày

Giả sử hệ thống cần báo cáo **doanh thu đơn hàng đã thanh toán của ngày 01/11/2026 tại Việt Nam**. Câu yêu cầu này chưa đủ để chạy một job có thể tái lập:

- Ngày **01/11** tính theo UTC hay `Asia/Ho_Chi_Minh`?
- Lấy **thời điểm đơn phát sinh** hay **thời điểm hệ thống nhận/đọc đơn**?
- Cần xử lý các tệp nào? Tệp mới xuất hiện khi job đang chạy có được thêm vào không?
- Tệp đã được sửa nội dung nhưng giữ nguyên tên thì lấy phiên bản nào?
- Đơn bị cập nhật/hủy sau lúc chốt phạm vi có được phản ánh trong lần chạy này không?
- Bảng khách hàng → khu vực được chụp tại thời điểm nào?
- Các event gửi lại hai lần có được tính hai đơn không?
- Nếu job hỏng ở phút thứ 40 và chạy lại, nó sẽ **đọc lại đúng dữ liệu** hay sẽ tự nạp thêm dữ liệu phát sinh?

Một lần chạy batch có thể được mô tả khái niệm bởi:

\[
\text{BatchRun} =
(\text{sourceSnapshot},\text{inputManifest},\text{timeScope},
\text{referenceSnapshot},\text{contractVersion},\text{runId})
\]

Đây là **mô hình tư duy**, không phải định dạng bắt buộc. Trong thực tế, thành phần có thể là ID snapshot của database, danh sách object version bất biến, vector offset từ broker, hoặc tổ hợp những nguồn đó.

### 2.1. Ba tập khác nhau trong cùng một lô

Đặt:

- **`R` — tập bản ghi đã đọc:** mọi dòng có trong đúng nguồn/tệp đã chốt. Có thể gồm lỗi, bản trùng và sự kiện ngoài khoảng ngày.
- **`V` — tập bản ghi hợp lệ:** các bản ghi từ `R` sau parse, validate và chính sách trùng.
- **`E` — tập đủ điều kiện báo cáo:** phần của `V` thỏa cửa sổ ngày, trạng thái nghiệp vụ và điều kiện join.

```text
Input manifest (R)
    → parse / validate
    → reject + reason
    → dedup eventId
    → filter [start, end) theo event time
    → filter status PAID
    → join reference snapshot
    → group / aggregate (E)
```

Việc **không đưa một dòng vào báo cáo** có thể do nhiều nguyên nhân. Không được gọi tất cả là “ngoài phạm vi nguồn”; cần phân biệt **dòng thuộc nguồn nhưng không đạt bộ lọc** với **dòng chưa từng thuộc nguồn của lần chạy**.

## 3. Những chiều phải chốt trong hợp đồng

| Chiều phạm vi | Cần mô tả | Rủi ro nếu bỏ qua |
|---|---|---|
| **Nguồn** | Hệ thống, bucket/table/topic, tenant, partition | Trộn dữ liệu từ nguồn khác hoặc bỏ sót phân vùng |
| **Phiên bản nguồn** | Snapshot ID, object version, checksum, CDC position | Đọc hai trạng thái khác nhau của cùng “tệp” |
| **Tập đầu vào** | Danh sách tệp/partition/row range hoặc truy vấn snapshot | Tệp đến thêm giữa job làm kết quả không ổn định |
| **Thời gian nghiệp vụ** | `eventTime`, `ZoneId`, `[start,end)` | Sai ngày/cửa sổ, đếm trùng tại ranh giới |
| **Thời điểm snapshot** | Mốc chốt dữ liệu của nguồn | Bản ghi/phiên bản thay đổi trong khi đang đọc |
| **Bảng tham chiếu** | Snapshot của khách hàng, khu vực, tỷ giá, sản phẩm | Một lô dùng hai phiên bản join khác nhau |
| **Hợp đồng dữ liệu** | Schema, chuẩn hóa ID, tiền tệ, tính hợp lệ, dedup | Chạy lại cho kết quả khác dù dữ liệu giống |
| **Phạm vi ghi** | Đích, generation, khóa idempotency, cách publish | Retry nhân bản dữ liệu hoặc overwrite báo cáo mới |
| **Xử lý ngoại lệ** | Invalid, missing, duplicate, late arrival, conflict | Bỏ dữ liệu âm thầm, không đối soát được |
| **Quyền/truy cập** | Credential/quyền ở đúng thời điểm, retention | Snapshot không đọc lại được khi cần replay |

Phải chốt **ý nghĩa** của các chiều này, không chỉ ghi chúng vào log dưới dạng chuỗi.

### 3.1. Phạm vi nguồn và phạm vi nghiệp vụ độc lập

Giả sử một file chứa cả giao dịch ngày 01/11 và 02/11. File đó **có thể thuộc manifest** của batch ngày 01/11, nhưng dòng ngày 02/11 **không được tính vào chỉ số ngày 01/11**.

Ngược lại, một file đến sau lúc chốt manifest nhưng chứa đơn của ngày 01/11 **không tự được nhập thêm vào job đang chạy**. Nó có thể được đưa vào **batch tiếp theo** hoặc **quy trình chạy bù/correction** theo hợp đồng. Cần biết rõ ranh giới như vậy để tránh lô “trôi” trong lúc xử lý.

## 4. Chốt tập file bằng manifest bất biến

Với file batch, một mô hình dễ kiểm chứng là tạo **manifest** trước, sau đó toàn bộ worker chỉ đọc những đối tượng được liệt kê.

Ví dụ cấu trúc khái niệm:

```yaml
runId: "sales-2026-11-01-r01"
source: "order-events"
sourceSnapshotId: "orders-export-snapshot-S184"
businessDate: "2026-11-01"
reportingZone: "Asia/Ho_Chi_Minh"
eventTimeRange:
  startInclusive: "2026-10-31T17:00:00Z"
  endExclusive: "2026-11-01T17:00:00Z"
schemaVersion: "order-event-v3"
contractVersion: "daily-paid-revenue-v2"
referenceSnapshotId: "customer-regions-R77"
files:
  - key: "orders/part-0001.jsonl"
    objectVersion: "v8"
    expectedRows: 4
    sha256: "<checksum-tu-nguon>"
  - key: "orders/part-0002.jsonl"
    objectVersion: "v3"
    expectedRows: 4
    sha256: "<checksum-tu-nguon>"
outputGeneration: "sales-2026-11-01-g17"
publishState: "BUILDING"
```

`sha256` ở đây là **vị trí minh họa của checksum**, không phải một mã băm thực đã tính. Với sản phẩm thật, manifest phải lưu checksum đúng từ bytes đã chốt và kiểm tra lại khi đọc.

### 4.1. Một manifest tốt cần những gì?

1. **Danh sách đối tượng hoàn chỉnh:** tệp nào, partition nào, phiên bản nào, thứ tự đọc nếu có ảnh hưởng.
2. **Danh tính nội dung:** object version bất biến và/hoặc checksum, kích thước byte, số bản ghi kỳ vọng.
3. **Mốc chốt:** ai/tác vụ nào quyết định manifest đã hoàn chỉnh, trạng thái `READY`, `runId`.
4. **Mốc thời gian và quy tắc lọc:** business time range rõ ranh giới.
5. **Thông tin giải nghĩa:** schema/contract version, đơn vị tiền, zone, reference snapshot.
6. **Phạm vi công bố:** output generation, destination key và quy tắc hoàn tất.

**Chỉ ghi path + rowCount là chưa đủ**. Một tệp bị sửa mà giữ nguyên số dòng vẫn có thể làm thay đổi doanh thu. Nếu lưu trữ hỗ trợ object version ID bất biến, nên dùng phiên bản cụ thể; nếu tệp có thể đổi tại cùng path, cần snapshot/copy-on-write hoặc giao thức không cho thay trong thời gian đọc.

### 4.2. Vì sao liệt kê thư mục rồi chạy không luôn an toàn?

Một đoạn như:

```java
// Phản ví dụ về hợp đồng phạm vi:
Files.list(inputDirectory)
    .filter(path -> path.toString().endsWith(".jsonl"))
    .forEach(this::processFile);
```

có các vấn đề:

- Tệp mới có thể xuất hiện khi các worker khác bắt đầu quét.
- Một producer có thể đang ghi dở tệp.
- Hai lần retry sẽ nhìn thấy hai danh sách khác nhau.
- Một tên tệp có thể trỏ tới hai phiên bản nội dung khác nhau.
- Không chứng minh được **đã đọc đủ toàn bộ các phân vùng dự kiến**.

Cách tốt hơn là producer ghi tệp bằng tên/phiên bản bất biến, công bố **dấu hoàn tất** hoặc commit manifest sau khi tất cả tệp đã sẵn sàng; consumer chỉ xử lý manifest đã chốt. Trên object storage hoặc HDFS, cơ chế commit khác nhau; không tự giả định rename/listing/transaction có cùng ngữ nghĩa ở mọi hệ thống.

### 4.3. Hai trạng thái “đã thấy file” và “file đã sẵn sàng”

Một file có mặt trong listing không có nghĩa nó đã được ghi hoàn tất. Các chiến lược phổ biến:

- Ghi vào tên tạm, sau khi thành công mới commit/đổi tên theo cơ chế storage hỗ trợ.
- Ghi vào object bất biến rồi commit manifest tham chiếu **đúng object version**.
- Producer phát dấu `_SUCCESS`/manifest có chữ ký/checksum sau khi kiểm tra toàn bộ partitions.
- Kiểm tra số partitions, số record và checksum trước khi chuyển `BUILDING → READY`.

Không coi `_SUCCESS` là bằng chứng tuyệt đối nếu producer không đảm bảo quy tắc tạo nó; phải xây một **giao thức xuất/nhập dữ liệu** rõ ràng.

## 5. Chốt khoảng thời gian bằng `Instant` và `ZoneId`

### 5.1. Dùng khoảng nửa mở `[start, end)`

Với ngày kinh doanh `2026-11-01` tại `Asia/Ho_Chi_Minh`:

```text
startInclusive = 2026-10-31T17:00:00Z
endExclusive   = 2026-11-01T17:00:00Z
```

Hai mốc này có thể tạo bằng Java:

```java
LocalDate businessDate = LocalDate.of(2026, 11, 1);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = businessDate.atStartOfDay(zone).toInstant();
Instant end = businessDate.plusDays(1).atStartOfDay(zone).toInstant();

boolean belongs = !eventTime.isBefore(start)
    && eventTime.isBefore(end);
```

Trong đoạn nhỏ này, `eventTime` là `Instant` của một bản ghi đã parse. Khoảng nửa mở đảm bảo:

- Bản ghi đúng `start` **được tính** vào ngày đang xét.
- Bản ghi đúng `end` **thuộc ngày kế tiếp**, không bị tính hai lần.
- Không cần tạo giá trị cuối ngày `23:59:59.999` dễ bỏ sót micro/nano giây.
- Khi vùng có DST, lấy **đầu hai ngày lịch liên tiếp** đúng hơn việc mặc định cộng `24 giờ`.

### 5.2. Event time không phải ingestion time

Ví dụ một sự kiện:

```text
occurredAt = 2026-11-01T16:59:00Z
receivedAt = 2026-11-01T17:07:00Z
processedAt = 2026-11-03T09:00:00Z
```

Đơn hàng xảy ra **23:59 ngày 01/11 tại Việt Nam**, nhưng nhận **00:07 ngày 02/11**, và batch xử lý ngày 03/11. Nếu báo cáo hỏi **ngày giao dịch**, phải lọc theo `occurredAt`. Nếu câu hỏi là “sự kiện được tiếp nhận ngày nào”, `receivedAt` mới phù hợp.

Phạm vi **ngày nghiệp vụ** và phạm vi **ảnh chụp dữ liệu nguồn** không giống nhau: một đơn có event time 01/11 nhưng đến hệ thống ngày 05/11 có thể **chưa có trong snapshot** của batch chạy ngày 02/11. Đây là vấn đề **dữ liệu đến muộn**, không phải lý do để âm thầm thay đổi manifest đã công bố.

### 5.3. Cần phân biệt ngày theo vùng với khoảng tuyệt đối

Đối với các kỳ ngày trong một zone có chuyển giờ mùa hè, khoảng từ đầu ngày này đến đầu ngày sau có thể dài **23, 24 hoặc 25 giờ**. Không dùng `start.plus(Duration.ofDays(1))` như công thức chung để tạo end của ngày lịch địa phương.

Nếu báo cáo có nhiều tenant với các zone khác nhau, cần chốt zone theo từng tenant/snapshot hoặc phân chia lô rõ ràng. Tránh `ZoneId.systemDefault()`, vì job chạy trên máy khác có thể phân nhóm khác nhau.

## 6. Chốt snapshot của database và bảng tham chiếu

### 6.1. SQL có nhiều kiểu nhất quán

Một truy vấn đọc bảng trên cơ sở dữ liệu đang có giao dịch cập nhật có thể thấy các bản ghi khác nhau nếu chia truy vấn thành nhiều trang/lần gọi.

Ví dụ với một database **có hỗ trợ snapshot isolation hoặc repeatable read phù hợp**, job có thể cố định một snapshot giao dịch để nhiều câu SELECT nhìn thấy cùng trạng thái theo bảo đảm của hệ quản trị. Tuy nhiên:

- **Cấp cô lập, transaction snapshot, MVCC retention và khả năng export snapshot** phụ thuộc vào database cụ thể.
- Một transaction **kéo dài hàng giờ** có thể ảnh hưởng tài nguyên/retention và không luôn được khuyến khích.
- Việc dùng `LIMIT/OFFSET` trên dữ liệu đang thay đổi, thiếu khóa sắp xếp và không có snapshot nhất quán dễ gây bỏ sót hoặc đọc lại bản ghi.
- Một cutoff `updatedAt <= :time` **không phải** bằng chứng đủ cho snapshot nhất quán nếu đồng hồ không đồng nhất, dữ liệu được sửa hồi tố hoặc điều kiện không bao trùm mọi thay đổi.

Không có cơ chế đồng bộ xuyên nhiều database chỉ vì các truy vấn dùng **cùng một timestamp**. Nếu đơn hàng và bảng khách hàng ở hai nguồn, cần xác định **cặp snapshot được phép kết hợp** hoặc dùng một hệ thống materialize dữ liệu tham chiếu có version.

### 6.2. Ví dụ: bảng khách hàng thay vùng trong lúc batch chạy

Batch đã tính 60% đơn theo snapshot:

```text
C01 -> Bắc  (reference snapshot R1)
```

Giữa job, bảng tham chiếu được sửa:

```text
C01 -> Nam  (reference snapshot R2)
```

Nếu các phần còn lại của job tra `customers` theo trạng thái hiện thời, cùng `customerId=C01` trong một `runId` có thể vừa được gắn Bắc vừa được gắn Nam. Tổng tiền toàn cục thậm chí vẫn đúng nhưng **doanh thu từng vùng sai**.

Hợp đồng phải nêu **lấy khu vực ở thời điểm nào**: snapshot R1, snapshot R2, hay trạng thái có hiệu lực đúng lúc `occurredAt` của từng đơn (*temporal/as-of join*). Với as-of join, cần chốt lịch sử phiên bản và kiểm tra rằng thời gian hiệu lực không chồng lấn dẫn tới fan-out.

### 6.3. CDC high-water mark không thay thế ngày nghiệp vụ

Nếu batch cần tiếp tục được cập nhật bởi luồng thay đổi (CDC), mốc `H` có thể là log sequence, source offset hoặc vector vị trí partition đã chốt. Nó quyết định **những thay đổi nào thuộc snapshot và những thay đổi nào phải replay tiếp**.

`H` không phải cùng khái niệm với `endExclusive` của event time. Một bản cập nhật giao dịch xảy ra hôm qua vẫn có thể mang vị trí log **sau H**. Do đó cần thiết kế đồng thời:

- **Snapshot nhất quán** tới vị trí `H`.
- **CDC sau H** không bỏ gap, có cơ chế trừ lặp ở vùng chồng.
- **Time scope** lọc nghiệp vụ theo `occurredAt` hoặc quy tắc ngày đã định.

Với nhiều partition, một mốc scalar không mặc nhiên bao phủ toàn bộ. Có thể cần một vector vị trí nguồn và giao thức barrier/snapshot do connector hỗ trợ.

## 7. Quy trình batch trước khi xử lý dòng đầu tiên

```mermaid
flowchart TB
    A["Chọn kỳ báo cáo, nguồn, tenant"] --> B["Tạo snapshot/manifest<br/>và chốt reference version"]
    B --> C{"Manifest đầy đủ, bất biến,<br/>đã kiểm tra chưa?"}
    C -->|Chưa| X["Chặn job / chờ commit<br/>không đọc dữ liệu nửa chừng"]
    C -->|Rồi| D["Đóng băng run contract<br/>time scope, schema, dedup"]
    D --> E["Đọc ĐÚNG các nguồn trong manifest"]
    E --> F["Parse, normalize, validate<br/>quarantine lỗi"]
    F --> G["Dedup → filter event time<br/>→ filter nghiệp vụ"]
    G --> H["Join reference snapshot"]
    H --> I["Group / aggregate và đối soát"]
    I --> J{"Kết quả đủ và đúng?"}
    J -->|Không| Q["Giữ staging; ghi lỗi<br/>không publish"]
    J -->|Có| P["Ghi output generation<br/>và công bố atomically"]
```

**Một lần chạy bắt đầu xử lý** chỉ sau khi có một **hợp đồng đã khóa**. Các worker con có thể xử lý song song, nhưng không được tự thay danh sách file, thời gian, schema hoặc snapshot tham chiếu.

### 7.1. Chốt phạm vi không đồng nghĩa “không lọc gì nữa”

Manifest xác định các bytes/bản ghi **được phép đọc**. Parser và pipeline vẫn có thể cách ly dữ liệu lỗi, chống trùng, lọc status hoặc lọc theo event time.

Một phép lọc được phép loại một dòng **theo hợp đồng đã chốt**; nó không được bí mật thay đổi kỳ báo cáo hoặc tự đổi điều kiện để “đạt đủ doanh thu kỳ vọng”.

## 8. Java 17: xử lý đúng hai tệp đã chốt dù có tệp mới xuất hiện

Ví dụ đơn giản dùng dữ liệu trong bộ nhớ nhưng mô hình hóa **manifest**, **phiên bản tệp** và **snapshot tham chiếu**. Nó minh họa ranh giới ứng xử của một batch. Mỗi đơn có `eventId` để chống gửi lại; báo cáo doanh thu đơn `PAID` theo vùng của **ngày 01/11/2026 tại Việt Nam**.

**Giả định của ví dụ:**

1. Snapshot tệp `r1` không đổi khi đọc; `DataFile` trong demo là danh sách immutable.
2. `Manifest` chốt **hai** tệp `part-a` và `part-b` (mỗi tệp 4 dòng); một tệp `part-c` có trong store nhưng **không nằm trong manifest**, nên job không tự nhận thêm.
3. Kiểm tra `revision` và số dòng chỉ nhằm minh họa; ở production phải kiểm tra thêm **checksum/object version thực** vì cùng số dòng vẫn có thể khác bytes.
4. `eventId` duy nhất cho một sự kiện logic; bản gửi lại cùng payload sau chuẩn hóa được loại, cùng ID khác nội dung gây lỗi.
5. `occurredAtText` bắt buộc là timestamp ISO-8601 có offset; dùng `OffsetDateTime` parse rồi đổi sang `Instant`.
6. `amountText` phải là số VND nguyên dương; dùng `BigDecimal` để không phụ thuộc `double`.
7. Bảng `C01 → Bắc`, `C02 → Nam` là **snapshot đã chốt**; đơn `C99` không được gán vùng.
8. Có thể có bản ghi bị loại theo **ngày**, **status** hoặc **join**, nhưng vẫn thuộc tập file đã chốt và được đếm trong đối soát.

### 8.1. Dữ liệu mẫu

| File | Event | Trạng thái | Amount | occurredAt (UTC) | Diễn giải |
|---|---|---|---:|---|---|
| A | E01 | PAID | 100000 | 2026-11-01T16:59Z | Trong ngày 01/11 ở Việt Nam |
| A | E02 | PAID | 80000 | 2026-11-01T17:00Z | Đúng ranh giới **end**, không thuộc 01/11 |
| A | E03 | CANCELLED | 50000 | 2026-11-01T08:00Z | Trong ngày nhưng không thuộc PAID |
| A | E04 | PAID | `"wrong"` | 2026-11-01T10:00Z | Sai amount, bị từ chối |
| B | E05 | PAID | 60000 | 2026-11-01T09:00Z | Trong ngày, khách C02 |
| B | E01 | PAID | 100000 | 2026-11-01T16:59Z | Bản sao E01, không tính hai lần |
| B | E06 | PAID | 40000 | 2026-10-31T16:59Z | Trước ranh giới **start** |
| B | E07 | PAID | 30000 | 2026-11-01T12:00Z | Trong ngày, khách C99 không có vùng |
| C | E08 | PAID | 70000 | 2026-11-01T12:20Z | **Tệp chưa nằm trong manifest; không đọc** |

Doanh thu của batch đã chốt là `100000 + 60000 = 160000 VND`. Nếu file C được thêm trong lúc job chạy và tự động nạp, kết quả sẽ tăng `70000` thành `230000` dù cùng `runId` — một ví dụ của **phạm vi trôi**.

### 8.2. Chương trình Java 17 độc lập

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.*;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class FixedBatchScopeDemo {
    record RawOrder(
        String eventId, String orderId, String customerId,
        String statusText, String amountText, String occurredAtText
    ) {}

    enum Status { PAID, CANCELLED }

    record Order(
        String eventId, String orderId, String customerId,
        Status status, BigDecimal amount, Instant occurredAt
    ) {}

    record FileRef(String key, String revision, int expectedRows) {}

    record DataFile(String revision, List<RawOrder> rows) {
        DataFile {
            rows = List.copyOf(rows);
        }
    }

    record Manifest(
        String runId, LocalDate businessDay, ZoneId zone,
        List<FileRef> files, Map<String, String> regions
    ) {
        Manifest {
            files = List.copyOf(files);
            regions = Map.copyOf(regions);
        }
    }

    sealed interface Result permits Accepted, Rejected {}
    record Accepted(Order order) implements Result {}
    record Rejected(String eventId, String reason) implements Result {}

    record Enriched(Order order, String region) {}
    record Totals(long count, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.revenue().add(b.revenue())
            );
        }
    }

    static String normalize(String s) {
        return s == null ? null : s.strip().toUpperCase(Locale.ROOT);
    }

    static Result parse(RawOrder raw) {
        if (raw == null) return new Rejected("?", "NULL_ROW");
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

        if (raw.amountText() == null || raw.amountText().isBlank())
            return new Rejected(id, "MISSING_AMOUNT");

        BigDecimal amount;
        try {
            amount = new BigDecimal(raw.amountText().strip())
                .setScale(0, RoundingMode.UNNECESSARY);
        } catch (NumberFormatException | ArithmeticException ex) {
            return new Rejected(id, "INVALID_AMOUNT");
        }
        if (amount.signum() <= 0)
            return new Rejected(id, "INVALID_AMOUNT");

        if (raw.occurredAtText() == null
                || raw.occurredAtText().isBlank())
            return new Rejected(id, "MISSING_TIMESTAMP");

        try {
            Instant occurredAt = OffsetDateTime
                .parse(raw.occurredAtText().strip()).toInstant();
            return new Accepted(new Order(
                id, orderId, customerId, Status.valueOf(status),
                amount, occurredAt
            ));
        } catch (DateTimeParseException ex) {
            return new Rejected(id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static List<RawOrder> verifiedRows(
        Map<String, DataFile> store, FileRef ref
    ) {
        DataFile file = store.get(ref.key());
        if (file == null
                || !file.revision().equals(ref.revision())
                || file.rows().size() != ref.expectedRows()) {
            throw new IllegalStateException(
                "INPUT_MANIFEST_MISMATCH: " + ref.key());
        }
        return file.rows();
    }

    static RawOrder row(
        String eventId, String orderId, String customerId,
        String status, String amount, String occurredAt
    ) {
        return new RawOrder(
            eventId, orderId, customerId, status, amount, occurredAt);
    }

    public static void main(String[] args) {
        Map<String, DataFile> store = Map.of(
            "batch/part-a", new DataFile("r1", List.of(
                row("E01", "O101", "C01", "PAID", "100000",
                    "2026-11-01T16:59:00Z"),
                row("E02", "O102", "C02", "PAID", "80000",
                    "2026-11-01T17:00:00Z"),
                row("E03", "O103", "C01", "CANCELLED", "50000",
                    "2026-11-01T08:00:00Z"),
                row("E04", "O104", "C02", "PAID", "wrong",
                    "2026-11-01T10:00:00Z")
            )),
            "batch/part-b", new DataFile("r1", List.of(
                row("E05", "O105", "C02", "PAID", "60000",
                    "2026-11-01T09:00:00Z"),
                row("E01", "O101", "C01", "PAID", "100000",
                    "2026-11-01T16:59:00Z"),
                row("E06", "O106", "C01", "PAID", "40000",
                    "2026-10-31T16:59:00Z"),
                row("E07", "O107", "C99", "PAID", "30000",
                    "2026-11-01T12:00:00Z")
            )),
            // Một file mới xuất hiện; không thuộc manifest đã chốt.
            "batch/part-c", new DataFile("r1", List.of(
                row("E08", "O108", "C01", "PAID", "70000",
                    "2026-11-01T12:20:00Z")
            ))
        );

        Manifest manifest = new Manifest(
            "run-20261101",
            LocalDate.of(2026, 11, 1),
            ZoneId.of("Asia/Ho_Chi_Minh"),
            List.of(
                new FileRef("batch/part-a", "r1", 4),
                new FileRef("batch/part-b", "r1", 4)
            ),
            Map.of("C01", "Bắc", "C02", "Nam")
        );

        Instant start = manifest.businessDay()
            .atStartOfDay(manifest.zone()).toInstant();
        Instant end = manifest.businessDay().plusDays(1)
            .atStartOfDay(manifest.zone()).toInstant();

        // Quan trọng: duyệt manifest, KHÔNG duyệt store.keySet().
        List<Result> results = manifest.files().stream()
            .flatMap(ref -> verifiedRows(store, ref).stream())
            .map(FixedBatchScopeDemo::parse)
            .toList();

        List<Rejected> invalid = results.stream()
            .filter(r -> r instanceof Rejected)
            .map(r -> (Rejected) r).toList();
        List<Order> valid = results.stream()
            .filter(r -> r instanceof Accepted)
            .map(r -> ((Accepted) r).order()).toList();

        Map<String, Order> unique = new LinkedHashMap<>();
        int duplicates = 0;
        for (Order order : valid) {
            Order previous = unique.putIfAbsent(order.eventId(), order);
            if (previous == null) continue;
            if (!previous.equals(order)) {
                throw new IllegalStateException(
                    "CONFLICTING_EVENT_ID: " + order.eventId());
            }
            duplicates++;
        }

        // Hai ranh giới nửa mở, tính từ zone của manifest.
        List<Order> inScope = unique.values().stream()
            .filter(o -> !o.occurredAt().isBefore(start)
                      && o.occurredAt().isBefore(end))
            .toList();

        List<Order> paid = inScope.stream()
            .filter(o -> o.status() == Status.PAID).toList();

        List<Order> unmatched = paid.stream()
            .filter(o ->
                !manifest.regions().containsKey(o.customerId()))
            .toList();

        List<Enriched> matched = paid.stream()
            .flatMap(o -> Optional.ofNullable(
                    manifest.regions().get(o.customerId()))
                .map(region -> new Enriched(o, region))
                .stream())
            .toList();

        Map<String, Totals> revenueByRegion = matched.stream().collect(
            Collectors.toMap(
                Enriched::region,
                e -> new Totals(1L, e.order().amount()),
                Totals::merge,
                TreeMap::new
            )
        );

        System.out.printf(
            "manifest=%s files=%d raw=%d valid=%d invalid=%d " +
            "duplicates=%d unique=%d outside=%d inScope=%d " +
            "paid=%d cancelled=%d unmatched=%d matched=%d groups=%d%n",
            manifest.runId(), manifest.files().size(),
            results.size(), valid.size(), invalid.size(),
            duplicates, unique.size(), unique.size() - inScope.size(),
            inScope.size(), paid.size(), inScope.size() - paid.size(),
            unmatched.size(), matched.size(), revenueByRegion.size()
        );

        revenueByRegion.forEach((region, total) ->
            System.out.printf("%s | orders=%d | revenue=%s%n",
                region, total.count(), total.revenue().toPlainString())
        );
        invalid.forEach(r -> System.out.println(
            "REJECT " + r.eventId() + " " + r.reason()));
        unmatched.forEach(o -> System.out.println(
            "UNMATCHED " + o.eventId()));

        boolean lateFileIncluded = manifest.files().stream()
            .anyMatch(ref -> ref.key().equals("batch/part-c"));
        System.out.println("lateFileIncluded=" + lateFileIncluded);
    }
}
```

### 8.3. Kết quả dự kiến

```text
manifest=run-20261101 files=2 raw=8 valid=7 invalid=1 duplicates=1 unique=6 outside=2 inScope=4 paid=3 cancelled=1 unmatched=1 matched=2 groups=2
Bắc | orders=1 | revenue=100000
Nam | orders=1 | revenue=60000
REJECT E04 INVALID_AMOUNT
UNMATCHED E07
lateFileIncluded=false
```

### 8.4. Vì sao tập đầu vào không thay đổi?

`store` là tập những đối tượng có thể truy cập, **không** phải danh sách những đối tượng phải xử lý. Job chỉ duyệt `manifest.files()` đã chốt, nên `part-c` không tham gia dù nó chứa một giao dịch `PAID` đúng ngày và đã có trong `store` mô phỏng.

`verifiedRows` phát hiện tệp thiếu, revision khác hoặc số dòng sai. Nó **không chứng minh toàn vẹn bytes** nếu một nội dung thay đổi mà vẫn giữ revision giả và số dòng; hệ thống thật cần immutable object version/checksum từ tầng lưu trữ.

### 8.5. Đối soát các nhánh

```text
raw = invalid + valid
    = 1 + 7 = 8

valid = duplicates + unique
      = 1 + 6 = 7

unique = outside + inScope
       = 2 + 4 = 6

inScope = cancelled + paid
        = 1 + 3 = 4

paid = unmatched + matched
     = 1 + 2 = 3

SUM(report.orders) = matched = 2
SUM(report.revenue) = 100000 + 60000 = 160000 VND

REJECT E04   → amount không hợp lệ
DUPLICATE E01 → cùng eventId và payload
OUTSIDE E02, E06 → ngoài [start,end)
CANCELLED E03 → trong ngày nhưng không thuộc PAID
UNMATCHED E07 → thiếu bảng khu vực C99
EXCLUDED FILE part-c → không nằm trong manifest; không thuộc raw=8
```

Những đẳng thức chỉ đúng khi từng bản ghi hợp lệ rơi vào **một nhánh phân loại tại từng bước**, dedup theo `eventId`, và join là nhiều đơn → một khách trong snapshot. Khi có join 1:N hoặc bản ghi đa lỗi, phải điều chỉnh chỉ số theo hợp đồng.

### 8.6. Giới hạn của ví dụ

- Đây là mô phỏng bất biến trong RAM, **chưa dùng filesystem/database thực**, và không có cơ chế checkpoint phân tán.
- `List<Result>` và `Map` giữ toàn bộ dữ liệu để diễn giải. Batch lớn có thể đọc tuần tự từng file/partition, lưu accumulator theo nhóm hoặc dùng engine ngoài bộ nhớ; **không tự mở rộng danh sách file**.
- Ví dụ dùng `eventId` để chống trùng sự kiện, nhưng chưa giải quyết ảnh chụp **nhiều phiên bản của cùng `orderId`**. Với snapshot trạng thái cập nhật, cần version và quy tắc chọn bản; với ledger, phải xử lý từng giao dịch riêng.
- `part-c` có thể được nhập vào **một run mới/correction**. Không tự bổ sung vào cùng `runId` đã được công bố mà không đổi hợp đồng phạm vi và version kết quả.
- Nếu định nghĩa báo cáo là “mọi giao dịch đã phát sinh ngày 01/11 **kể cả dữ liệu đến muộn tới cuối tuần**”, thì cần ghi thêm **mốc đóng tiếp nhận** và cơ chế tạo snapshot cuối tuần; ví dụ chốt một manifest tại một thời điểm không tự thỏa yêu cầu đó.
- Vấn đề kiểm toán/nhạy cảm dữ liệu cần cơ chế lưu và phân quyền thực tế phù hợp; hash hoặc manifest không thay chính sách dữ liệu.

## 9. Batch nhiều file hoặc nhiều partition: phân công và kiểm soát đầy đủ

Một job lớn có thể chốt:

```text
manifest.files = [
  part-0001,
  part-0002,
  ...,
  part-0400
]
```

Sau đó có 20 worker xử lý từng nhóm file. Điều kiện quan trọng:

- Mỗi `FileRef` nằm trong manifest đúng **một lần** (trừ khi hợp đồng cho phép đọc lại với khóa idempotency).
- Không một file nào được bị bỏ sót vì task timeout hoặc worker chết.
- Tác vụ retry trên cùng file không được **ghi cộng dồn kết quả** thêm lần nữa.
- Cùng `eventId` có thể xuất hiện ở **hai file** hoặc hai partition; dedup chỉ trên từng file là chưa đủ nếu hợp đồng yêu cầu duy nhất toàn lô.
- Bảng tham chiếu/chính sách chuẩn hóa phải đồng nhất giữa các worker.
- Tập kết quả partial chỉ được công bố khi tất cả phần được kỳ vọng đã thành công.

### 9.1. Giao thức phân công theo manifest

Một cách thiết kế:

```text
runId: R1
manifestVersion: M1
totalPartitions: 400

Worker A → assigned {1..20}
Worker B → assigned {21..40}
...
Worker T → assigned {381..400}
```

Các kết quả partial nên có khóa như `(runId, manifestVersion, partitionId, attemptEpoch)` để phân biệt lần thử; bộ điều phối chọn **một kết quả hoàn chỉnh được chấp nhận cho mỗi partition**, không cộng tất cả attempts một cách mù quáng.

Nếu một partition trả kết quả khác giữa hai attempts của **cùng manifest và cùng thuật toán**, đó có thể là dấu hiệu nguồn đã thay đổi, join snapshot bị trôi hoặc code không xác định. Cần điều tra thay vì chọn bản mới nhất theo thời điểm ghi.

### 9.2. Khử trùng xuyên partition

Có thể cần:

- Shuffle/group theo khóa `eventId` để các bản trùng đến cùng nơi.
- Dùng bảng duy nhất có kiểm tra version/transaction.
- Hoặc tạo kết quả trung gian chưa công bố, sau đó áp dụng dedup toàn cục trước khi group.

**Gộp các tổng tiền đã tính riêng theo partition không đủ để chữa bản trùng xuyên partition** nếu `eventId` đã bị bỏ. Vì vậy thứ tự các bước là một phần của hợp đồng dữ liệu.

### 9.3. Tính kết hợp của phép tổng hợp

`SUM` và `COUNT` có thể tính cục bộ rồi gộp vì mỗi phần tử đóng góp được cộng theo cùng khóa và hợp đồng. Nhưng một chỉ số `AVG` cần giữ **`sum` và `count`** hoặc **tử và mẫu hợp lệ**, thay vì lấy trung bình cộng của các trung bình partition. `COUNT DISTINCT` hoặc median yêu cầu state/thuật toán khác.

Cần dùng `BigDecimal` cho tiền hoặc integer đơn vị nhỏ nhất đủ miền giá trị, tránh làm tròn sớm và tràn bộ đếm.

## 10. Chốt phạm vi với database paging và CDC

### 10.1. Chia trang trên dữ liệu đang thay đổi

Nếu lấy trang 1 bằng `OFFSET 0`, sau đó có insert/delete, trang 2 bằng `OFFSET 1000` có thể bỏ hoặc đọc lại một số dòng, nếu không có snapshot/ordering ổn định. **Keyset pagination** theo khóa tăng giúp giảm nhiều rủi ro của offset nhưng **không tự tạo snapshot** nếu dữ liệu có thể đổi hay bị xóa.

Cách an toàn hơn phụ thuộc nguồn:

- Snapshot transaction với khả năng phân chia đọc đúng snapshot.
- Materialized export và manifest bất biến.
- CDC snapshot kết hợp log thay đổi có mốc position, khi cần catch-up.
- Với dữ liệu append-only, chốt high-water key/offset theo cam kết của nguồn, nhưng vẫn phải kiểm tra tính đơn điệu/độ đầy đủ.

### 10.2. Snapshot + CDC: tránh khoảng hở và vùng chồng

```mermaid
flowchart LR
    S["Snapshot tới H"] --> B["Xử lý batch cố định"]
    L["CDC sau vị trí H"] --> D["Dedup + hợp đồng version"]
    B --> M["State theo thực thể hoặc staging"]
    D --> M
    M --> V["Đối soát và publish"]
```

Mốc `H` phải đến từ **giao thức nhất quán của nguồn**. Nếu lấy snapshot tới H nhưng đọc CDC từ `H+10`, thay đổi trong khoảng bị bỏ. Nếu đọc CDC từ một vị trí chồng lấn, có thể cùng thay đổi xuất hiện hai lần: phải xử lý idempotency bằng `eventId`/version hoặc quy tắc nguồn.

**Tuyệt đối không coi `H` là watermark của event time**: event xảy ra trong quá khứ vẫn có thể được ghi vào CDC sau H do cập nhật/hủy/điều chỉnh.

## 11. Phối hợp với streaming và dữ liệu đến muộn

**Streaming** tiếp nhận liên tục; **batch** xử lý một tập đã xác định. Cả hai có thể đóng góp vào cùng kho dữ liệu nhưng không nên ghi đè nhau tùy theo thứ tự chạy.

### 11.1. Khi nào một kỳ được coi là “đóng”?

Ví dụ báo cáo doanh thu ngày 01/11 có thể có ba trạng thái:

1. **PROVISIONAL:** báo cáo tạm, còn chấp nhận dữ liệu đến muộn.
2. **READY/FINAL:** đã qua mốc chấp nhận và đối soát theo hợp đồng.
3. **CORRECTED:** bản đã công bố được thay bằng generation mới vì có sửa hồi tố.

Các nhãn là **chính sách sản phẩm**, không phải những trạng thái mặc định của Java hoặc streaming engine. Nếu một sự kiện đến muộn sau `FINAL`, phải có quyết định: chạy correction, bút toán kỳ sau hoặc từ chối với lý do; không tự đưa nó vào một run cũ đã chốt.

### 11.2. Watermark không thay thế manifest

Watermark trong streaming là tín hiệu tiến triển ước lượng của **event time**, giúp quyết định thời điểm đóng cửa sổ/timer. Nó không chứng minh:

- Một bộ xuất file đã hoàn tất tất cả tệp của run.
- Các bảng tham chiếu đã dùng cùng snapshot.
- Không còn sự kiện hồi tố nào có thể đến.
- Một report đã đủ dữ liệu để công bố chính thức theo chuẩn batch.

Một lần batch có thể được kích hoạt **sau watermark** nếu đó là chính sách phù hợp, nhưng vẫn cần chốt **tập nguồn, snapshot và hợp đồng tính**.

### 11.3. Không để backfill ghi đè kết quả mới

Khi chạy bù một kỳ cũ, nên xây **output generation mới** trong staging, kiểm chứng cùng snapshot hoặc áp dụng CDC/các cập nhật mới hơn, rồi chuyển con trỏ công bố theo transaction/CAS. Nếu cập nhật từng thực thể, dùng business version và chống trùng để bản cũ không thắng bản mới.

Một lệnh `INSERT OVERWRITE` có thể đúng khi nó ghi vào **generation đang xây dựng** và đủ phạm vi, nhưng nguy hiểm nếu trực tiếp thay phân vùng đang được luồng live cập nhật trong khi job chạy bù chưa hoàn tất.

## 12. Ghi kết quả: staging, commit và chạy lại an toàn

### 12.1. Phân biệt tính xong với công bố xong

Một lô có thể đọc hết tệp nhưng chưa:

- Ghi thành công tất cả kết quả nhóm.
- Ghi đủ số liệu đối soát/quarantine.
- Kiểm tra rằng không có partition bị lỗi.
- Commit transaction ở sink.
- Chuyển trạng thái generation được phép đọc.

Chỉ khi các điều kiện đã được xác minh, mới chuyển từ `BUILDING` sang `PUBLISHED`.

### 12.2. Ví dụ giao thức kết quả

```text
1. Create generation G17 (BUILDING, manifest M42, algorithm V2)
2. Process exactly the refs in M42
3. Save partial results keyed by (G17, partitionId)
4. Verify expected partitions, row counts, checksums, counters
5. Merge global dedup/groups and check business invariants
6. Mark G17 READY (immutable)
7. Atomic CAS: publishedGeneration from G16 to G17
8. Readers now read only G17
```

Nếu bước 5 không qua kiểm tra, G16 vẫn được phục vụ, G17 giữ ở staging để sửa/chạy lại. Nếu bước 7 thất bại do một generation mới hơn đã được công bố, không tự overwrite ngược con trỏ.

### 12.3. Idempotency của lần chạy lại

Dùng một hoặc nhiều khóa:

- `(runId, manifestVersion, partitionId)` cho kết quả partial.
- `(generation, businessDay, region)` cho báo cáo đã nhóm.
- `(sourceSystem, eventId)` cho dedup sự kiện.
- `(orderId, orderVersion)` cho trạng thái nghiệp vụ nếu nguồn là snapshot các phiên bản.

Khóa phù hợp phụ thuộc **grain** và mục đích. Không dùng `runId` đơn độc để nói một dòng giao dịch là duy nhất. Cũng không dùng `eventId` khi bài toán cần đếm nhiều phiên bản trạng thái khác nhau của một đơn và không có quy tắc cập nhật.

Nếu sink không hỗ trợ giao dịch giữa bảng current state và aggregate, có thể ghi changelog/outbox để áp dụng delta có khóa duy nhất, hoặc tính lại báo cáo từ state chuẩn hóa. **Checkpoint nguồn** không tự bảo đảm bên ngoài chỉ ghi một lần.

## 13. Xử lý lỗi trước và trong khi chạy lô

| Lỗi/tình huống | Phản ứng nên có |
|---|---|
| Manifest chưa `READY` | Không xử lý; yêu cầu producer hoàn tất |
| Thiếu một file đã liệt kê | BLOCKED/FAILED; không công bố kết quả thiếu |
| Object version hoặc checksum khác | Dừng/cách ly; không bí mật đọc bản mới |
| File rỗng ngoài kỳ vọng | Kiểm tra số dòng/kỳ vọng, không suy ra “không có đơn” |
| Bản ghi thiếu event time | Reject với lý do, không gán processing time nếu không có hợp đồng |
| Giá trị amount sai | Quarantine; không cộng tiền và không tự thay bằng 0 |
| Trùng cùng `eventId` và payload | Dedup và tăng bộ đếm |
| Trùng cùng ID nhưng payload khác | Conflict; không chọn tùy tiện |
| Thiếu bản tham chiếu | Unmatched/side output; công bố theo chính sách |
| Nguồn thay đổi trong quá trình đọc | Phát hiện nhờ version/checksum/snapshot; thất bại hoặc khởi chạy generation mới |
| Task timeout/retry | Chạy lại đúng `FileRef`, kết quả partial idempotent |
| Kết quả được ghi một phần | Staging không được công bố; retry/reconcile |
| Dữ liệu đến sau khi chốt | Một run/correction mới theo chính sách; không tự sửa manifest |
| Batch và live cùng ghi sink | CAS/version/generation/fencing để chống ghi đè cũ lên mới |

**Không nên dùng** `catch (Exception) { /* bỏ qua */ }` khi đọc file hoặc parse: có thể làm job kết thúc với một “báo cáo có doanh thu thấp” mà không biết đã bỏ 10% dữ liệu. Phải có số liệu và lý do ở từng bước.

## 14. Kiểm chứng phạm vi: số dòng chưa đủ

### 14.1. Bất biến về tính đầy đủ

Ở mức manifest:

```text
expected_files = processed_files + failed_files + pending_files

Trong một generation READY:
failed_files = 0
pending_files = 0
processed_files = expected_files

expected_raw_rows = SUM(manifest.expectedRows)
read_raw_rows     = SUM(rowsReadForEachSelectedFile)
```

Ở bài mẫu:

```text
expected_files = 2
processed_files = 2
expected_raw_rows = 4 + 4 = 8
read_raw_rows = 8
```

Nhưng **đúng 8 dòng không chứng minh cùng nội dung**; phải kiểm tra danh tính object version/checksum và ID/snapshot nguồn.

### 14.2. Bất biến theo pipeline

```text
raw = invalid + valid
valid = duplicate + unique
unique = outside_time_scope + within_time_scope
within_time_scope = business_filtered + business_eligible
business_eligible = unmatched + matched

report_count = matched      (khi join N:1 và một đơn → một nhóm)
report_revenue = SUM(matched.amount)
```

Nếu một bản ghi có thể xuất hiện ở nhiều nhóm hoặc join 1:N, cần thay định nghĩa `report_count` và công thức doanh thu, không giữ các bất biến này một cách máy móc.

### 14.3. Bất biến giữa nhiều lần chạy

Đối với **cùng manifest, cùng object versions, cùng reference snapshot và contract**:

- Tập sự kiện đã parse hợp lệ phải giống nhau.
- Bộ đếm invalid/duplicate/outside/unmatched phải giống nhau.
- Kết quả nhóm và doanh thu phải giống nhau về **ngữ nghĩa số học**, trừ các yếu tố không xác định đã được công bố.
- Thứ tự xuất row có thể khác nếu chưa yêu cầu sắp xếp; không được để sự khác biệt thứ tự ảnh hưởng chính sách chọn bản khi xung đột.
- Retry không được tự sinh thêm bản ghi kết quả đã công bố.

Nếu một lần chạy lại cho tổng khác, xem xét thay đổi bytes, snapshot tham chiếu, quy tắc parse/timezone, phiên bản thuật toán, chính sách dedup, xử lý invalid hoặc race ở sink.

## 15. Checklist vận hành trước khi bấm chạy

- **Nghiệp vụ:** kỳ báo cáo, các tenant/nguồn, định nghĩa chỉ số, version hợp đồng?
- **Tập nguồn:** manifest đã commit? Có đủ file/partition, object version, checksum và số dòng kỳ vọng?
- **Thời gian:** dùng event time hay ingestion time? `ZoneId` và `[start,end)` đã chốt chưa?
- **Nguồn DB:** snapshot có nhất quán? Có rủi ro paging hoặc snapshot hết retention giữa job?
- **CDC:** mốc H có đến từ giao thức nhất quán không? Có thể replay không gap nếu cần?
- **Tham chiếu:** vùng/tỷ giá/khách hàng có snapshot/version phù hợp?
- **Key:** dedup theo sự kiện, phiên bản thực thể hay khóa nghiệp vụ? Có hợp đồng xử lý conflict?
- **Join:** cardinality N:1 đã được kiểm chứng; unmatched có luồng riêng?
- **Tài nguyên:** ước lượng số dòng, số key, RAM, disk spill, shuffle, tốc độ đọc/ghi, skew?
- **Phân tán:** từng partition có một kết quả được chấp nhận, retries không bị cộng hai lần?
- **Sink:** đang ghi staging hay production? Có generation/atomic switch/rollback?
- **Validation:** có bộ đếm invalid, duplicate, outside, businessFiltered, unmatched, matched, doanh thu?
- **Vận hành:** progress, checksum mismatch, lag, retry, timeout, backpressure có cảnh báo?
- **Rủi ro muộn:** dữ liệu đến sau khi chốt được bù bằng cách nào?
- **Reproducibility:** còn lưu manifest, checksum, snapshot, contract, code version và số liệu đối soát?

## 16. Những sai lầm thường gặp

1. **“Chạy theo ngày” là đủ**: thiếu zone, loại timestamp và snapshot chốt nguồn.
2. **Liệt kê file trong lúc xử lý**: cùng `runId` đọc nhiều tập khác nhau.
3. **Tin tên tệp là danh tính bất biến**: nội dung có thể đổi tại cùng path.
4. **Thấy file là đọc ngay**: producer có thể chưa commit đầy đủ.
5. **Chỉ lưu rowCount**: file có thể sửa nội dung nhưng vẫn cùng số dòng.
6. **Dùng `processedAt` để lọc ngày giao dịch**: backfill cũ bị đưa vào ngày chạy hôm nay.
7. **Dùng cả hai ranh giới đóng** `[start,end]`: một sự kiện tại `end` bị tính hai kỳ.
8. **Cộng 24 giờ cho mọi ngày địa phương**: sai ở vùng có DST.
9. **Join bảng tham chiếu live đang đổi**: một lô dùng nhiều version, kết quả phân nhóm không ổn định.
10. **Chia trang bằng OFFSET trên bảng đang thay đổi**: có thể đọc lặp/bỏ sót.
11. **Xem CDC offset như event time**: log position và thời điểm nghiệp vụ khác nhau.
12. **Dedup độc lập từng file rồi cộng kết quả**: cùng `eventId` ở hai file vẫn bị tính hai lần.
13. **Chỉ xem tổng tiền không xem số dòng**: join có thể nhân bản hoặc sai lệch giữa các nhóm bù trừ nhau.
14. **Tệp đến muộn thì sửa manifest cũ**: làm mất khả năng tái lập kết quả công bố.
15. **Công bố từng partition đang xây dựng**: dashboard thấy kết quả chưa hoàn chỉnh.
16. **Retry bằng `INSERT` mới**: một phần kết quả có thể nhân bản.
17. **Đổi `runId` mà không đổi đầu vào/hợp đồng**: không giải quyết được lý do sai lệch.
18. **Đặt watermark là chứng nhận hoàn chỉnh batch**: watermark không thay thế manifest và đối soát.

## 17. Bài tập tự luyện

1. Định nghĩa manifest cho báo cáo ngày `2026-11-01` của một hệ thống gồm 3 file bất biến, có `ZoneId`, object version, checksum, snapshot tham chiếu và output generation.
2. Một file được sửa `amount=100000` thành `110000` nhưng vẫn có 4 dòng. Kiểm tra số dòng có phát hiện không? Cần thêm điều kiện gì?
3. Hai batch liền ngày dùng ranh giới `[start,end)`. Sự kiện đúng `2026-11-01T17:00:00Z` thuộc ngày nào tại `Asia/Ho_Chi_Minh`?
4. Nếu `E01` xuất hiện trong cả part-A và part-B, vì sao `distinct` cục bộ trong từng worker chưa đủ?
5. Job đang xử lý ngày 01/11 thì có một file mới chứa giao dịch ngày đó. Bạn sẽ thêm ngay vào danh sách đang chạy hay tạo generation mới? Hãy giải thích cách đối soát.
6. Một bảng khách cập nhật `C01: Bắc → Nam` trong khi job đang chạy. Điều gì xảy ra nếu 50% đơn tra bảng cũ và 50% tra bảng mới?
7. Batch đọc database bằng `LIMIT/OFFSET` trong lúc có insert/delete. Nêu một ví dụ bỏ sót hoặc đọc trùng và đề xuất một cách chốt snapshot.
8. Trong mã Java, thử thay `manifest.files()` bằng `store.keySet()`. File `part-c` có thể làm thay đổi kết quả như thế nào, và vì sao?
9. Nêu sự khác nhau giữa mốc `eventTimeEnd`, `snapshotId` và `CDC high-water mark H`.
10. Một job chạy thành công 19/20 partitions nhưng đã ghi 19 kết quả vào bảng production. Hãy thiết kế staging/commit để dashboard không hiển thị báo cáo thiếu.
11. Một sự kiện bán hàng từ ngày 01/11 đến hệ thống ngày 07/11, sau batch ngày 02/11. Hãy thiết kế chính sách correction hoặc backfill mà vẫn giữ khả năng tái lập.
12. Với đầu ra mẫu, tự kiểm chứng `8=1 invalid + 1 duplicate + 2 outside + 1 cancelled + 1 unmatched + 2 matched`.
13. Nếu báo cáo đổi thuật toán từ `SUM PAID` sang `SUM PAID trừ REFUND`, tại sao không thể ghi đè generation cũ bằng bản chạy bù chưa hoàn tất?
14. Chạy lại cùng manifest trên hai worker pools khác nhau. Những metadata, chỉ số và bất biến nào phải trùng nhau trước khi cho phép công bố?

**Ghi nhớ:** Trong **batch processing**, “chốt phạm vi” nghĩa là xác định **đúng tập nguồn bất biến**, **khoảng thời gian nghiệp vụ**, **snapshot tham chiếu**, **hợp đồng xử lý** và **thế hệ kết quả** trước khi tính. Một manifest có version/checksum và kỳ `[start,end)` là nền tảng để chạy lại không trôi dữ liệu; các bước validate, dedup, join, group và aggregate phải có đối soát riêng. Khi mở rộng từ Java Collections/Stream API sang batch nhiều worker, streaming/CDC hoặc xử lý phân tán, phải giữ tính nhất quán nguồn, điều tiết tải, khôi phục lỗi và công bố nguyên tử để một lần chạy vẫn có nghĩa rõ ràng và kết quả có thể kiểm chứng.
