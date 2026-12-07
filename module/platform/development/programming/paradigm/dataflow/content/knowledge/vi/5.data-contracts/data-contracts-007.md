# Gắn khóa, nhãn và thông tin nguồn gốc cho bản ghi

## 1. Vì sao bản ghi dataflow cần nhiều hơn một payload?

Trong **Dataflow Programming**, một nút nhận dữ liệu khi các quan hệ phụ thuộc đã thỏa mãn; đầu ra của nút lại trở thành đầu vào của các nút khác. Chương trình thường được mô tả bằng đồ thị xử lý, nhưng một bản ghi chỉ chứa dữ liệu nghiệp vụ chưa đủ để vận hành đồ thị đúng: nút ghép luồng cần biết **bản ghi thuộc thực thể nào**, scheduler cần biết **bản ghi nên đến worker nào**, còn hệ thống giám sát và xử lý lại cần biết **bản ghi có nguồn gốc từ đâu**.

Giả sử có hai luồng bất đồng bộ:

```text
Price(order=O-101, amount=120000)  ──┐
                                    ├──> CalculateQuote
Stock(order=O-101, available=3)  ─────┘
```

Trong điều kiện bình thường, có thể dễ dàng tính báo giá. Nhưng khi cả nghìn đơn hàng đang được xử lý, dữ liệu đến lệch thứ tự, người dùng gửi lại request hoặc một worker bị restart, câu hỏi trở nên khó hơn:

- Bằng cách nào `CalculateQuote` ghép đúng `Price` và `Stock` của cùng đơn hàng?
- Làm sao biết hai message là cùng một lần giao lại hay hai thay đổi nghiệp vụ khác nhau?
- Message nào phải đi đến cùng partition để giữ thứ tự xử lý?
- Có thể truy từ một báo giá bị sai về bản ghi đầu vào và phiên bản quy tắc đã tạo ra nó không?
- Những metadata nào được phép đưa lên metrics, log hay gửi sang hệ thống khác?

Bài học thuộc chương **Dữ liệu và hợp đồng** của module `DATAFLOW_PROGRAMMING`. Mục tiêu là thiết kế *record envelope* (phần bọc bản ghi) mang khóa, nhãn và provenance một cách nhất quán, từ pipeline `CompletableFuture` hữu hạn đến luồng Reactive Streams và hệ thống phân tán.

Sau bài này, bạn cần có khả năng xác định đúng loại khóa; gắn và truyền metadata qua `map`, `filter`, `fan-out`, `join`, `aggregate`; đánh giá tác động đến backpressure, partitioning, retry và truy vết; đồng thời biết những giới hạn không thể giải quyết chỉ bằng việc gắn metadata.

## 2. Mô hình bản ghi: payload và metadata

Một cách tổ chức phổ biến là tách giá trị nghiệp vụ khỏi thông tin phục vụ vận hành và hợp đồng dữ liệu:

```text
Record
├── payload                 Nội dung nghiệp vụ
└── metadata
    ├── identity            Bản ghi/sự kiện này là gì?
    ├── correlation         Thuộc luồng xử lý hoặc thực thể nào?
    ├── routing             Xử lý ở partition/nhánh nào?
    ├── labels              Phân loại, lọc, định tuyến, chính sách
    ├── origin              Ai tạo ra, từ nguồn nào, tại vị trí nào?
    ├── lineage             Những bản ghi nào góp phần tạo ra nó?
    ├── schema              Phiên bản hợp đồng dữ liệu
    └── time                Thời gian sự kiện, tiếp nhận, xử lý
```

Một ví dụ JSON minh họa (đây là **hợp đồng do ứng dụng thiết kế**, không phải định dạng bắt buộc của dataflow):

```json
{
  "metadata": {
    "eventId": "evt-9a3",
    "correlationId": "req-f84",
    "businessKey": "tenant-a/order/O-101",
    "partitionKey": "tenant-a/order/O-101",
    "schemaVersion": "order-placed.v2",
    "labels": {
      "tenant": "tenant-a",
      "region": "apac",
      "classification": "internal",
      "eventType": "order.placed"
    },
    "origin": {
      "system": "order-api",
      "stream": "orders",
      "partition": 2,
      "offset": 481
    },
    "eventTime": "2026-12-06T08:15:00Z",
    "ingestedAt": "2026-12-06T08:15:01Z",
    "parentEventIds": []
  },
  "payload": {
    "orderId": "O-101",
    "sku": "SKU-7",
    "quantity": 2
  }
}
```

Đừng coi mọi trường trong ví dụ là bắt buộc cho mọi pipeline. Với một pipeline chạy hoàn toàn trong bộ nhớ, `partition` và `offset` của broker có thể không tồn tại; với một nguồn phát sự kiện trực tiếp, vị trí nguồn có thể là tên file và số dòng. **Không được bịa offset hoặc timestamp để lấp đầy metadata thiếu**. Hợp đồng phải mô tả trường nào là bắt buộc, trường nào tùy chọn và ai có thẩm quyền gán trường đó.

## 3. Phân biệt các loại khóa

Trong thực tế, nhiều lỗi dataflow xuất phát từ việc dùng cùng một giá trị để đại diện cho những ý nghĩa khác nhau.

| Trường | Câu hỏi trả lời | Phạm vi duy nhất / ổn định | Ví dụ |
|---|---|---|---|
| `eventId` / `recordId` | Đây là bản ghi logic nào? | Duy nhất trong phạm vi đã công bố; ổn định khi giao lại cùng bản ghi | `evt-9a3` |
| `businessKey` | Bản ghi nói về thực thể nghiệp vụ nào? | Ổn định theo thực thể trong namespace; nhiều event có thể cùng khóa | `tenant-a/order/O-101` |
| `correlationId` | Những bước nào thuộc cùng yêu cầu/quy trình? | Dùng chung xuyên các bước của một luồng xử lý | `req-f84` |
| `joinKey` | Những phần tử nào được phép ghép với nhau? | Cùng quy tắc chuẩn hóa ở mọi đầu vào của phép join | `tenant-a/order/O-101` |
| `partitionKey` | Bản ghi nên được phân phối vào partition nào? | Cần ổn định theo phạm vi yêu cầu thứ tự | `tenant-a/order/O-101` |
| `idempotencyKey` | Thao tác có side effect nào không được lặp ngoài ý muốn? | Ổn định cho cùng thao tác logic và phiên bản thích hợp | `persist-quote:evt-9a3:v1` |
| `traceId` | Những span quan sát nào thuộc cùng dấu vết? | Thường xuyên qua nhiều lời gọi trong một trace | `7df0...` |
| `attemptId` | Đây là lần thử thực thi thứ mấy? | **Thay đổi** theo lần retry | `try-02` |

### 3.1. Một đơn hàng có nhiều sự kiện

Giả sử đơn `O-101` trải qua các trạng thái:

```text
evt-101 : OrderPlaced      businessKey = tenant-a/order/O-101
evt-102 : OrderPaid        businessKey = tenant-a/order/O-101
evt-103 : OrderCancelled   businessKey = tenant-a/order/O-101
```

Ba sự kiện thuộc **một thực thể** nhưng có **ba định danh sự kiện** khác nhau. Nếu chỉ dùng `orderId` để deduplicate, ta có thể vô tình loại mất sự kiện thanh toán hoặc hủy đơn hợp lệ.

Ngược lại, khi broker giao lại chính `evt-102` vì consumer chết trước lúc acknowledgment, `eventId` có thể vẫn là `evt-102`. Hệ thống dùng nó để phát hiện giao lại cùng một message, nhưng quyết định có xử lý lại hay không còn phụ thuộc vào phạm vi giao dịch và trạng thái commit.

**Quy tắc:** khóa nghiệp vụ định danh thực thể; `eventId` định danh sự kiện logic; `attemptId` định danh lần chạy. Chúng không hoán đổi được.

### 3.2. Khóa ghép luồng cần thêm chiều khi nào?

`joinKey = orderId` chỉ đúng khi `orderId` duy nhất toàn hệ thống và mỗi phía cùng tham chiếu một phiên bản phù hợp. Trong hệ thống đa tenant hoặc có cập nhật lặp, nên sử dụng khóa có namespace hoặc tổ hợp khóa:

```text
joinKey = (tenantId, orderId, priceRevision)
```

Ví dụ `Price(order=O-101, revision=4)` không được tự ghép với `Stock(order=O-101, revision=3)` nếu hợp đồng yêu cầu cùng ảnh chụp dữ liệu. Tuy nhiên, không phải mọi hệ thống tồn kho và giá đều chia sẻ chung một bộ đếm revision; khi không có version đồng bộ, phải thiết kế quy tắc kết hợp theo *business cut-off time*, snapshot ID hoặc cửa sổ thời gian phù hợp. Chỉ thêm trường `revision` không tạo ra tính nhất quán.

### 3.3. Khóa phân vùng và giới hạn thứ tự

Phân vùng theo `orderId` thường giúp các sự kiện của cùng một đơn được đưa tới cùng partition:

```mermaid
flowchart LR
    A[Orders] --> B[Compute partitionKey]
    B --> C{Hash/partitioner}
    C --> P0[Partition 0]
    C --> P1[Partition 1]
    C --> P2[Partition 2]
    P0 --> W0[Worker 0]
    P1 --> W1[Worker 1]
    P2 --> W2[Worker 2]
```

Có ba giới hạn quan trọng:

1. **Cùng khóa không đồng nghĩa toàn hệ thống có thứ tự tuyệt đối.** Thứ tự thường chỉ được bảo đảm trong phạm vi partition, với điều kiện producer, broker và consumer tuân theo hợp đồng cụ thể.
2. **Thay partition count hoặc thuật toán phân vùng có thể đổi vị trí khóa.** Muốn giữ thứ tự trong quá trình mở rộng cần thiết kế rebalance, handoff và trạng thái theo khóa.
3. **Khóa nóng gây lệch tải.** Nếu mọi giao dịch của một khách hàng lớn vào chung một partition, một worker có thể bão hòa dù các worker khác rảnh.

Khóa dùng cho `join` và khóa dùng để `partition` **có thể trùng**, nhưng không bắt buộc. Hãy chọn theo yêu cầu tương quan và yêu cầu song song, thay vì tái sử dụng chỉ vì tên trường giống nhau.

### 3.4. Chuẩn hóa khóa là một phần của hợp đồng

Ví dụ `" O-101 "`, `"o-101"` và `"O-101"` có phải cùng một đơn? Câu trả lời phụ thuộc vào nghiệp vụ. Nếu hệ thống quy định mã đơn không phân biệt chữ hoa/chữ thường, chuẩn hóa có thể là:

```text
normalizeOrderId(raw) = uppercase(trim(raw))
businessKey = tenantId + "/order/" + normalizeOrderId(rawOrderId)
```

Nhưng nếu mã định danh phân biệt hoa thường, phép đổi thành chữ hoa sẽ gây **collision**. Cần thống nhất encoding, khoảng trắng, Unicode normalization, dấu phân cách và quy tắc namespace ở cả producer và consumer. Không chuẩn hóa ngầm một khóa có thể gây mất phân biệt giữa hai thực thể.

Cũng không nên đưa trực tiếp email, số điện thoại hoặc định danh nhạy cảm vào khóa partition, URL, metric label. Nếu cần giá trị dẫn xuất, phải xác định cách ánh xạ/hashing và mô hình bảo vệ phù hợp; một hash thông thường của email dự đoán được **không đồng nghĩa ẩn danh hóa**.

## 4. Nhãn là hợp đồng phân loại, không phải chỗ chứa mọi thông tin

**Nhãn** (*label/tag/attribute*) là metadata dạng khóa–giá trị, giúp bộ xử lý định tuyến, lọc, áp dụng chính sách và phân loại bản ghi mà không phải đọc toàn bộ payload.

Ví dụ:

```json
{
  "labels": {
    "eventType": "order.placed",
    "region": "apac",
    "channel": "mobile",
    "classification": "internal"
  }
}
```

| Nhóm nhãn | Mục đích | Ví dụ | Quy tắc quan trọng |
|---|---|---|---|
| Nghiệp vụ | Phân nhóm quy trình và loại sự kiện | `eventType=order.placed` | Dùng tập giá trị do hợp đồng định nghĩa |
| Định tuyến | Chọn nhánh/worker/đích xử lý | `region=apac` | Không giả định nhãn luôn đúng khi nguồn không đáng tin |
| Chính sách | Kiểm soát truy cập, lưu giữ, xuất dữ liệu | `classification=restricted` | Chỉ bên có thẩm quyền được gán/hạ mức |
| Vận hành | Ghi nhận môi trường hoặc luồng triển khai | `pipelineVersion=v3` | Không trộn thông tin tạm thời vào danh tính bản ghi |
| Phân loại nguồn | Phân biệt loại producer | `sourceType=webhook` | Có nguồn xác minh cụ thể |

### 4.1. Nhãn khác payload như thế nào?

- **Payload** là dữ liệu mà nghiệp vụ tính toán: `sku`, `quantity`, `price`.
- **Label** hỗ trợ lựa chọn và áp dụng quy tắc: `region`, `eventType`, `classification`.
- **Key** định nghĩa danh tính, tương quan hoặc phân vùng.
- **Provenance** ghi nhận nguồn và mối quan hệ biến đổi.

Cùng một trường có thể xuất hiện ở nhiều nơi vì nhu cầu khác nhau, nhưng phải có **một nguồn sự thật** và quy tắc đồng bộ rõ ràng. Nếu `payload.orderId` khác `metadata.businessKey`, nên từ chối record hoặc đưa vào vùng lỗi dữ liệu thay vì đoán giá trị nào đúng.

### 4.2. Tránh nhãn có cardinality quá lớn

Nhãn gắn theo **record** không hoàn toàn giống nhãn của hệ thống metrics. Một nhãn `eventId` có thể phù hợp trong envelope để truy vết, nhưng nếu dùng làm nhãn Prometheus cho mỗi bản ghi, số chuỗi thời gian có thể tăng theo số sự kiện và gây quá tải bộ nhớ/TSDB.

| Trường | Có nên đưa vào metric label? | Lý do |
|---|---|---|
| `eventType` (tập giá trị hữu hạn) | Thường được, nếu số giá trị được kiểm soát | Cardinality dự đoán được |
| `region` / `stage` | Thường được | Hữu ích để phân nhóm vận hành |
| `orderId` | Thường **không** | Giá trị gần như duy nhất mỗi đơn |
| `eventId` / `traceId` | **Không** làm metric label tổng quát | Số giá trị tăng theo lượng sự kiện |
| `customerEmail` | **Không** | Nhạy cảm và cardinality cao |

Hãy đặt `eventId`, `traceId` vào **log/trace được kiểm soát truy cập**, còn metrics dùng nhãn có cardinality thấp. Nếu muốn liên kết metric với trace, dùng cơ chế exemplar hoặc liên kết chuyên dụng theo khả năng công cụ.

### 4.3. Nhãn chính sách phải được quản lý bằng quy tắc đáng tin cậy

Một record từ bên ngoài tự khai `classification=public` không được phép ép pipeline hạ mức bảo vệ dữ liệu. Mức phân loại cần do nguồn đáng tin hoặc bước kiểm tra hợp đồng xác lập, và khi kết hợp dữ liệu, thường phải giữ **mức bảo vệ cao nhất** cần thiết theo chính sách.

Ví dụ phép join giữa `Price(classification=internal)` và `CustomerProfile(classification=restricted)` tạo output chứa dữ liệu từ cả hai nguồn. Nếu output kế thừa `internal` tùy tiện, nguy cơ lộ dữ liệu tăng lên. Cách tính nhãn kết quả phải được định nghĩa tường minh thay vì chỉ gọi `putAll()` để nhãn đến sau ghi đè nhãn đến trước.

## 5. Nguồn gốc (*provenance*) và lịch sử biến đổi (*lineage*)

Hai khái niệm liên quan nhưng không đồng nhất:

- **Provenance/origin:** bản ghi được lấy hoặc tạo bởi ai, ở nguồn/đường dẫn/partition/offset nào, vào thời điểm nào.
- **Lineage:** một bản ghi đầu ra được tạo từ những bản ghi, bước biến đổi, phiên bản code hoặc quy tắc nào.

Ví dụ:

```mermaid
flowchart LR
    O["Order event<br/>evt-order-9"] --> J["Join & Calculate<br/>quote-calculator v2"]
    P["Price snapshot<br/>evt-price-7"] --> J
    S["Stock snapshot<br/>evt-stock-5"] --> J
    J --> Q["Quote event<br/>evt-quote-1"]
    Q --> W["Persist quote"]
```

Record `evt-quote-1` có thể mang:

```json
{
  "eventId": "evt-quote-1",
  "parentEventIds": ["evt-order-9", "evt-price-7", "evt-stock-5"],
  "producer": "quote-calculator",
  "producerVersion": "2.0",
  "schemaVersion": "quote-calculated.v1",
  "origin": {
    "system": "quote-service",
    "stream": "quote-results",
    "partition": 0,
    "offset": 912
  }
}
```

Dữ liệu này giúp trả lời: báo giá nào chịu ảnh hưởng từ giá đã cũ, vì sao một batch có sự cố, hoặc record nào cần tính lại sau khi sửa code. Tuy nhiên, nó chỉ là **metadata do hệ thống cung cấp**. Nếu không có xác minh, quyền ghi, ký số hoặc lưu trữ chống sửa đổi thích hợp, provenance **không tự trở thành bằng chứng chống giả mạo**.

### 5.1. Phân biệt ba loại thời gian

| Trường | Nội dung | Nguồn đáng tin |
|---|---|---|
| `eventTime` | Thời điểm nghiệp vụ diễn ra hoặc sự kiện được ghi nhận ở nguồn | Producer/hệ thống nguồn; có thể lệch đồng hồ |
| `ingestedAt` | Thời điểm pipeline/broker nhận bản ghi | Hệ thống nhận |
| `processedAt` | Thời điểm một stage xử lý hoặc hoàn tất | Worker/stage xử lý |

Ví dụ một thiết bị offline tạo sự kiện lúc 08:00, gửi thành công lúc 09:30 và pipeline tính lúc 09:31. Ba thời gian này khác nhau. Khi thiết kế window/late event trong streaming, dùng loại thời gian **phù hợp với ngữ nghĩa nghiệp vụ**; đừng dùng `processedAt` làm `eventTime` một cách âm thầm.

**Lưu ý:** `eventTime` do thiết bị gửi có thể thiếu hoặc không đáng tin; nên kiểm tra biên độ lệch, múi giờ, giá trị không hợp lệ và chính sách xử lý sự kiện đến muộn. Ưu tiên timestamp UTC có timezone tường minh, ví dụ ISO 8601.

### 5.2. Nguồn và vị trí nguồn là thuộc tính có phạm vi

| Nguồn | Gợi ý về vị trí | Lưu ý |
|---|---|---|
| Kafka hoặc log broker | `topic`, `partition`, `offset` | Offset chỉ có ý nghĩa trong partition và lịch sử log cụ thể |
| File hoặc object storage | URI/bucket, version/etag, dòng hoặc byte range | Đường dẫn có thể trỏ đến nội dung đã thay đổi nếu không gắn version |
| HTTP request | Request ID, endpoint, thời điểm nhận | Request ID không chứng minh body đã được lưu bền vững |
| Database CDC | Tên bảng, transaction/LSN/offset theo connector | Chỉ dựa vào thứ tự được nguồn/connector bảo đảm |
| Tác vụ tính toán nội bộ | Stage, phiên bản phần mềm, input event IDs | Không nên tự điền broker offset khi chưa publish |

Một offset không phải `eventId` toàn cục. Hai topic có thể cùng offset 481; thậm chí cùng topic nhưng khác partition cũng có offset trùng. Nếu cần dedup nguồn, dùng tổ hợp có namespace, ví dụ `(cluster, topic, partition, offset)`, và bảo đảm các thành phần được thu thập từ nguồn đáng tin.

### 5.3. Propagate metadata có chọn lọc

Khi record qua nhiều bước, nên phân loại trường thành:

1. **Giữ nguyên khi biến đổi không đổi ý nghĩa:** `correlationId`, namespace nghiệp vụ, những nhãn chính sách còn hiệu lực.
2. **Sinh mới cho record mới:** `eventId` của đầu ra, `schemaVersion` của kiểu output, thông tin producer/stage.
3. **Cập nhật quan hệ:** `parentEventIds` chứa ID input trực tiếp; `lineage` có thể được lưu riêng nếu chuỗi quá lớn.
4. **Gắn ở hệ thống có thẩm quyền:** `partition` và `offset` sau khi broker thực sự lưu; `processedAt` tại stage tương ứng.
5. **Loại bỏ hoặc biến đổi:** nhãn không còn đúng ở output, trường nhạy cảm, metadata trung gian không nên lộ ra ngoài.

Không nên sao chép nguyên mọi nhãn từ input sang output: một nhãn `sourceFormat=csv` không còn diễn tả đúng một bản ghi `QuoteCalculated` đã chuẩn hóa. Thay vào đó, giữ nguồn CSV trong phần provenance, còn nhãn biểu diễn trạng thái **hiện tại** của output.

## 6. Quy tắc metadata khi biến đổi đồ thị

| Phép toán | ID/khóa | Nhãn | Provenance/lineage |
|---|---|---|---|
| `map` 1→1 | Thường giữ khóa nghiệp vụ; output event ID theo hợp đồng mới | Giữ nhãn vẫn đúng, cập nhật loại output | Ghi input event ID làm parent |
| `filter` 1→0/1 | Record không được phát thì không có output tương ứng | Không tự biến kết quả filter thành tín hiệu complete | Có thể ghi lý do từ chối ở audit/dead-letter nếu cần |
| `fan-out` | Các nhánh có thể tham chiếu cùng input ID hoặc tạo child ID riêng | Mỗi nhánh chỉ nhận nhãn được phép | Giữ liên kết về bản ghi nguồn |
| `join` N→1 | Kiểm tra `joinKey` ở tất cả input; tạo output event ID | Kết hợp nhãn bằng chính sách nhất quán | Lưu tất cả parent IDs trực tiếp |
| `aggregate` N→1 | Khóa output thường gồm nhóm và window | Nhãn đại diện cho nhóm; tránh trộn nhãn mâu thuẫn | Lưu lineage tổng hợp hoặc tham chiếu tới manifest |
| `split/flatMap` 1→N | Child event IDs riêng nếu mỗi phần là bản ghi logic mới | Mỗi child nhận thông tin phù hợp | Mỗi child dẫn về parent |
| `retry` | Giữ ID sự kiện logic/khóa idempotency theo chính sách | Không tự thay phân loại hoặc nguồn gốc | Ghi attempt riêng; không coi retry là sự kiện gốc mới |
| `repartition` | Giữ business key, thay partitioning strategy nếu cần | Không sửa nhãn nghiệp vụ tùy tiện | Có thể ghi stage repartition trong lineage/trace |

### 6.1. Fan-in: join phải kiểm tra khóa và chính sách nhãn

Giả sử hai nhánh đọc giá và tồn kho cùng xử lý `O-101`:

```text
Price : (businessKey=tenant-a/order/O-101, eventId=P-7)
Stock : (businessKey=tenant-a/order/O-101, eventId=S-5)
                   |
                   v
Join validates matching businessKey
                   |
                   v
Quote : (businessKey=tenant-a/order/O-101,
         eventId=Q-9,
         parents=[P-7, S-5])
```

Nếu `Price` của `tenant-a` ghép với `Stock` của `tenant-b`, đây không phải tình huống có thể chữa bằng cách chọn metadata của một bên. **Đó là lỗi hợp đồng dữ liệu**, cần từ chối hoặc cách ly bản ghi. Với nhãn `classification`, cần áp dụng chính sách merge rõ ràng, chẳng hạn kết quả giữ mức nhạy cảm cao nhất của dữ liệu được kết hợp.

### 6.2. Aggregate và lineage có thể rất lớn

Một kết quả tổng hợp doanh thu ngày có thể được tạo từ hàng triệu sự kiện. Không nên nhồi hàng triệu `parentEventIds` vào từng record output. Có thể thay bằng:

- Một **manifest** chứa ID batch hoặc tập đầu vào tại storage chuyên dụng.
- Checkpoint/window ID, partition ranges, input snapshot version.
- Fingerprint/digest của tập input **kèm nguồn để xác minh và tra cứu**, nếu cần.

Lưu ý digest không đủ để tái tạo các input; phải giữ cách tra cứu hoặc chính sách retention của nguồn dữ liệu. Khả năng replay phụ thuộc việc nguồn và code/quy tắc tương ứng còn sẵn có.

## 7. Thiết kế hợp đồng cụ thể cho `OrderPlaced`

Với một bản ghi dữ liệu đi qua pipeline `order-api → pricing → inventory → quote-service`, một hợp đồng gọn có thể như sau:

| Trường | Bắt buộc? | Người gán | Quy tắc |
|---|---|---|---|
| `eventId` | Có | Producer sự kiện | Không đổi khi cùng message được giao lại; duy nhất trong namespace |
| `businessKey` | Có | Producer/validator đáng tin | Dạng `tenantId/order/normalizedOrderId` |
| `correlationId` | Có đối với luồng request có truy vết | API gateway hoặc điểm bắt đầu workflow | Giữ qua các nhánh có liên quan |
| `schemaVersion` | Có | Producer và schema registry/quy trình phát hành | Parser phải xác định version |
| `labels.eventType` | Có | Producer | Giá trị thuộc danh sách được chấp nhận |
| `labels.classification` | Có | Chính sách phân loại | Không hạ mức bảo vệ bằng nhãn từ nguồn không đáng tin |
| `origin.system` | Có | Adapter/ingest layer | Ghi hệ thống nguồn xác thực |
| `origin.position` | Tùy nguồn | Broker/connector tương ứng | Chỉ ghi khi có vị trí thực |
| `eventTime` | Tùy hợp đồng | Nguồn nghiệp vụ | UTC, có quy tắc thiếu/lệch giờ |
| `parentEventIds` | Có thể rỗng | Stage tạo output | Không tự gán cha không tồn tại |

**Bất biến kiểm tra tại ingest:**

- `payload.orderId` phải tương ứng với `businessKey` theo quy tắc canonicalization đã công bố.
- `eventId` và `schemaVersion` không được rỗng.
- Mức nhãn phân loại thuộc tập giá trị được phép; producer bên ngoài không được quyết định quyền xuất dữ liệu chỉ từ nhãn tự khai.
- `eventTime` hợp lệ; nếu thiếu, giữ trạng thái thiếu thay vì tráo bằng thời điểm xử lý mà không ghi chú.
- Cặp `origin.partition` / `origin.offset` không được đánh dấu có thật trước khi adapter được xác nhận bởi nguồn.
- Các trường mở rộng phải có namespace hoặc quy tắc versioning, tránh xung đột tên.

## 8. Ví dụ Java 17: truyền key, label và lineage qua hai nhánh bất đồng bộ

Ví dụ dưới đây chỉ dùng JDK. Nó thể hiện pipeline hữu hạn cho **một yêu cầu báo giá**, sử dụng `CompletableFuture` để lấy giá và tồn kho đồng thời. Mỗi giá trị nằm trong `Envelope<T>` chứa metadata bất biến; nút `join` kiểm tra khóa của hai nhánh và tạo record mới có danh sách parent ID.

Các lời gọi giá và tồn kho là dữ liệu giả lập để người học quan sát hợp đồng; mã không kết nối broker và **không tự khẳng định** rằng output đã được ghi bền vững.

```java
import java.time.Instant;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MetadataDataflowDemo {
    record Origin(String system, String channel, String position) {}

    record Envelope<T>(
        String eventId,
        String correlationId,
        String businessKey,
        String schemaVersion,
        Instant producedAt,
        Map<String, String> labels,
        Origin origin,
        List<String> parentEventIds,
        T payload
    ) {
        Envelope {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(correlationId);
            Objects.requireNonNull(businessKey);
            Objects.requireNonNull(schemaVersion);
            Objects.requireNonNull(producedAt);
            Objects.requireNonNull(origin);
            Objects.requireNonNull(payload);
            labels = Map.copyOf(labels);
            parentEventIds = List.copyOf(parentEventIds);
            if (eventId.isBlank() || businessKey.isBlank()) {
                throw new IllegalArgumentException("Missing record identity");
            }
        }
    }

    record OrderPlaced(String orderId, String sku, int quantity) {}
    record Price(long unitPrice) {}
    record Stock(int available) {}
    record Quote(String orderId, long total) {}

    // Quy tắc này CHỈ đúng nếu mã orderId không phân biệt hoa/thường.
    static String businessKey(String tenantId, String orderId) {
        String canonicalOrder = orderId.trim().toUpperCase(Locale.ROOT);
        return tenantId + "/order/" + canonicalOrder;
    }

    // Dữ liệu nhánh được tạo ở stage giả lập, có nguồn gốc riêng.
    static <T> Envelope<T> branch(
        Envelope<OrderPlaced> order,
        String stage, String schema, T payload
    ) {
        return new Envelope<>(
            stage + ":" + order.eventId(), // Stable với cùng input/stage.
            order.correlationId(),
            order.businessKey(),
            schema,
            Instant.now(),
            order.labels(),               // Demo: nhãn đều còn hiệu lực.
            new Origin(stage, "direct-lookup", "no-broker-offset"),
            List.of(order.eventId()),
            payload
        );
    }

    static Envelope<Quote> join(
        Envelope<OrderPlaced> order,
        Envelope<Price> price,
        Envelope<Stock> stock
    ) {
        String key = order.businessKey();
        if (!key.equals(price.businessKey())
                || !key.equals(stock.businessKey())) {
            throw new IllegalArgumentException("Mismatched join keys");
        }
        if (order.payload().quantity() <= 0
                || stock.payload().available() < order.payload().quantity()) {
            throw new IllegalStateException("Invalid quantity or stock");
        }

        long total = Math.multiplyExact(
            price.payload().unitPrice(), order.payload().quantity());

        return new Envelope<>(
            "quote:v1:" + order.eventId(),
            order.correlationId(),
            key,
            "quote-calculated.v1",
            Instant.now(),
            Map.of(
                "eventType", "quote.calculated",
                "tenant", order.labels().get("tenant"),
                "classification", "internal"
            ),
            new Origin("quote-service", "in-memory", "not-published"),
            List.of(order.eventId(), price.eventId(), stock.eventId()),
            new Quote(order.payload().orderId(), total)
        );
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Envelope<OrderPlaced> order = new Envelope<>(
                "evt-order-101",
                "req-88",
                businessKey("tenant-a", "O-101"),
                "order-placed.v1",
                Instant.parse("2026-12-06T08:15:00Z"),
                Map.of(
                    "eventType", "order.placed",
                    "tenant", "tenant-a",
                    "classification", "internal"
                ),
                new Origin("order-api", "orders", "partition-2/offset-481"),
                List.of(),
                new OrderPlaced("O-101", "SKU-7", 2)
            );

            CompletableFuture<Envelope<Price>> price =
                CompletableFuture.supplyAsync(
                    () -> branch(order, "pricing", "price.v1",
                                 new Price(120_000L)), pool);

            CompletableFuture<Envelope<Stock>> stock =
                CompletableFuture.supplyAsync(
                    () -> branch(order, "inventory", "stock.v1",
                                 new Stock(5)), pool);

            Envelope<Quote> result = price
                .thenCombine(stock, (p, s) -> join(order, p, s))
                .join();

            System.out.println(result.payload());
            System.out.println("key=" + result.businessKey());
            System.out.println("parents=" + result.parentEventIds());
            // Quote[orderId=O-101, total=240000]
            // key=tenant-a/order/O-101
            // parents=[evt-order-101, pricing:evt-order-101,
            //          inventory:evt-order-101]
        } finally {
            pool.shutdown();
        }
    }
}
```

Lưu thành `MetadataDataflowDemo.java`; biên dịch bằng `javac MetadataDataflowDemo.java` và chạy `java MetadataDataflowDemo` trên Java 17 trở lên.

### 8.1. Điểm cần phân tích từ ví dụ

**Tính bất biến:** constructor của `Envelope` dùng `Map.copyOf` và `List.copyOf` để chặn chỉnh sửa cấu trúc nhãn/danh sách cha qua tham chiếu. Với payload là `record` và chỉ chứa giá trị nguyên thủy/String như ví dụ, việc chia sẻ tương đối an toàn. Nếu payload chứa list, array hay object mutable thì phải sao chép sâu hoặc đặt quy tắc ownership phù hợp; `Map.copyOf` không tự sao chép sâu mọi object bên trong.

**Định danh sự kiện đầu ra:** `quote:v1:evt-order-101` là một quy ước deterministic theo input và phiên bản quy tắc. Nhờ đó, cùng input được retry có thể tạo lại cùng ID output. Quy ước này chỉ phù hợp nếu một input tạo đúng một quote theo quy tắc đã nêu; trường hợp nghiệp vụ cho phép nhiều báo giá hoặc cập nhật một đơn cần bổ sung version/identity khác. Trong production, idempotency còn phải được cưỡng chế bằng storage/transaction; đặt ID giống nhau **chưa đủ ngăn ghi trùng**.

**Thông tin nguồn:** giá trị `no-broker-offset` hoặc `not-published` ghi rõ chưa có offset broker. Sau khi publish thực, adapter mới có thể bổ sung vị trí broker chính xác ở metadata vận chuyển hoặc hồ sơ audit; không nên coi chuỗi giả lập là chứng nhận commit.

**Nhãn:** ví dụ giữ cùng nhãn ở hai nhánh và gắn lại nhãn output với chính sách đơn giản chỉ để minh họa API. Hệ thống thật phải kiểm tra nguồn nhãn, mức bảo vệ cao nhất khi join và tính phù hợp của `eventType`, `region` hay `classification` ở output.

**Tương quan:** hai `Future` mang chung `businessKey` và `correlationId`. `join` từ chối khóa khác nhau, còn `parentEventIds` làm rõ ba record tạo ra báo giá. Một phép join trên **dòng nhiều đơn** cần buffer theo khóa và quy tắc timeout/window riêng; ví dụ này chỉ ghép hai `Future` thuộc cùng request nên chưa thay thế được stream join hoàn chỉnh.

### 8.2. Thực hành mở rộng từ ví dụ Java

1. Thử sửa `stock.businessKey` thành khóa của đơn khác, xác nhận `join` báo lỗi và không tạo báo giá.
2. Thêm `region=apac` vào record nguồn và viết hàm lọc nhãn nào được phép truyền qua output.
3. Đổi nhãn `classification` của stock thành `restricted` và hiện thực hàm merge mức bảo vệ; chứng minh kết quả không bị hạ xuống `internal`.
4. Tạo một attempt retry với cùng `eventId` nhưng `attemptId` mới ở log/tracing; kiểm tra output ID vẫn ổn định theo quy ước của ví dụ.
5. Thêm bước `persistQuote` có ràng buộc unique theo idempotency key trong storage giả lập; thử gọi hai lần và xác nhận chỉ có một kết quả nghiệp vụ được commit.

## 9. Metadata trong Reactive Streams và xử lý phân tán

Khi dùng Reactive Streams, envelope sẽ đi qua nhiều lượt `onNext`. Mỗi lượt có thể kích hoạt một hoặc nhiều operator; các record giữ metadata tương ứng với **từng phần tử**, còn các tín hiệu `onError` và `onComplete` là tín hiệu vòng đời của subscription, không phải record nghiệp vụ.

```text
Publisher<Envelope<OrderPlaced>>
           |
           | onNext(record with eventId + key + labels + origin)
           v
       validate / map
           |
           v
       keyBy(businessKey) --> bounded parallel processing
           |
           v
       join / enrich
           |
           v
Subscriber<Envelope<Quote>>
```

Một subscriber có thể dùng `request(n)` để thông báo demand; nhưng việc gắn khóa hoặc nhãn không tự tạo backpressure. Nếu producer nhanh hơn consumer, các bản ghi chờ join có thể tích lũy; cần giới hạn concurrency/buffer, xử lý thiếu nhánh và quy tắc hết hạn state.

### 9.1. Metadata đi qua message broker

Trong hệ thống phân tán thường có ba nơi chứa thông tin:

- **Payload hoặc envelope ứng dụng:** danh tính nghiệp vụ, correlation, nhãn và lineage mà các processor cần hiểu.
- **Message headers:** thông tin vận chuyển hoặc các trường cần truy cập nhanh; phụ thuộc broker và serializer.
- **Metadata do broker cấp:** topic/partition/offset, timestamp nhận nếu có; chỉ có ý nghĩa khi đã được broker xác nhận theo API cụ thể.

Đừng giả định message header là môi trường đáng tin cho mọi nhãn phân loại. Header có thể do client tự đặt, bị bỏ sót khi chuyển broker hoặc không được bảo toàn khi đổi framework. Những trường ảnh hưởng tới kiểm soát truy cập hoặc tính đúng đắn cần được kiểm tra ở ranh giới tin cậy.

### 9.2. Một record đến hai lần có nghĩa gì?

| Tình huống | `eventId` | `attemptId` | Xử lý đề xuất |
|---|---|---|---|
| Broker giao lại cùng message | Giữ nguyên | Mới | Dedup/idempotency theo trạng thái commit |
| Hai thay đổi nghiệp vụ khác nhau của cùng đơn | Khác nhau | Từng attempt riêng | Không bỏ event mới chỉ vì `businessKey` trùng |
| Replay cùng nguồn để dựng lại state | Giữ ID gốc khi hợp đồng cho phép | Attempt/replay-run khác | Xác định rõ rebuild mode, side effect và checkpoint |
| Một input tạo hai child record khác nhau | Child IDs khác nhau | Theo mỗi child | Lineage cùng trỏ về parent |
| Thay schema/logic và tính lại output | Tùy quy tắc định danh và version | Attempt mới | Version hóa kết quả, tránh ghi đè lịch sử không kiểm soát |

Nếu broker cung cấp ít nhất một lần giao (*at-least-once*), gắn ID giúp **nhận diện** duplicate; bảo đảm side effect không bị lặp còn cần transaction, unique constraint, idempotent sink hoặc cơ chế tương đương. Metadata không thể thay thế ranh giới commit.

## 10. Độ tin cậy và bảo vệ dữ liệu nguồn gốc

Thông tin nguồn gốc thường chứa đường dẫn tài nguyên, tên dịch vụ, ID người dùng, nội dung nhạy cảm hoặc quan hệ nghiệp vụ. Vì vậy, tăng khả năng truy vết luôn đi kèm trách nhiệm quản lý dữ liệu:

| Nguy cơ | Ví dụ | Cách giảm thiểu |
|---|---|---|
| Rò rỉ danh tính | Email trong `partitionKey` hoặc metric label | Dùng khóa nội bộ, giới hạn hiển thị, tokenization thích hợp |
| Giả mạo nguồn | Client gửi `origin.system=trusted-admin` | Chỉ adapter đáng tin gắn origin; xác thực tại ingest |
| Metadata phình to | Tích lũy toàn bộ `parentEventIds` sau mỗi phép join | Giới hạn kích thước, tham chiếu manifest/lineage store |
| Kết quả sai do nhãn xung đột | `restricted` bị `public` ghi đè | Chính sách merge theo thứ bậc và quyền |
| Không replay được | File nguồn bị thay hoặc xóa | Version/retention/checkpoint, lưu reference bền vững |
| Hash/ID bị hiểu là bí mật | Dùng SHA-256(email) công khai | Không coi hash dự đoán được là cơ chế ẩn danh |
| Sửa metadata mà không phát hiện | Offset/parent bị thay sau xử lý | Immutable record, kiểm soát ghi, audit; ký số nếu thật sự cần |

Cần xác định **retention** của provenance: giữ đủ lâu để điều tra hoặc replay theo yêu cầu, nhưng không lưu dữ liệu nhạy cảm vô hạn. Nếu metadata đi qua ranh giới tổ chức, cân nhắc loại bỏ `sourceUri` nội bộ, ID người dùng và chi tiết infrastructure không cần thiết.

## 11. Kiểm thử hợp đồng khóa, nhãn và provenance

Kiểm thử cần tập trung vào invariant và các trường hợp lỗi, không chỉ kiểm tra dữ liệu bình thường:

| Tình huống | Input | Bất biến cần chứng minh |
|---|---|---|
| Định danh rỗng | `eventId=""` | Từ chối ở ingress/constructor |
| Khóa sai namespace | `tenant-a/order/O-1` ghép với `tenant-b/order/O-1` | Không tạo kết quả join |
| Chuẩn hóa khóa | `" O-101 "` và `"o-101"` | Khớp khi hợp đồng quy định không phân biệt hoa/thường |
| Collision do chuẩn hóa sai | Hai ID khác nhau nhưng bị đổi thành cùng chuỗi | Phát hiện rủi ro trước khi triển khai policy |
| Dữ liệu đến sai thứ tự | `Stock(O-2)` tới trước `Price(O-1)` | Chỉ ghép phần tử cùng khóa |
| Duplicate giao lại | Cùng `eventId` được tiêu thụ hai lần | Không commit side effect nghiệp vụ hai lần |
| Hai cập nhật hợp lệ | Cùng `businessKey`, `eventId` khác nhau | Không mất cập nhật do dedup quá rộng |
| Label xung đột | `internal` + `restricted` | Kết quả không bị hạ mức chính sách |
| Parent lineage | Kết quả từ ba input | Output liệt kê đúng ba parent trực tiếp |
| Nguồn thiếu vị trí | HTTP request không có broker offset | Không tự sinh offset giả |
| Tải lớn khi join | Một phía đến nhanh, phía còn lại chậm | Bounded pending state và chính sách timeout |
| Metric cardinality | Nhiều `eventId` duy nhất | Không đẩy event ID thành metric label |

Với bài toán stream, cần thêm test **reordering**, **late events**, **window expiry**, **partition rebalance**, **worker restart** và **retry sau khi ghi thành công nhưng trước acknowledgment**. Từng test phải phát biểu rõ *phạm vi bảo đảm* của hệ thống: mỗi message, mỗi business key, mỗi partition hay cả workflow.

### 11.1. Chỉ số quan sát nên tách biệt

- `records_received_total{eventType,region}`: đếm theo các nhãn đã kiểm soát cardinality.
- `records_rejected_total{reason,stage}`: phát hiện vi phạm hợp đồng.
- `join_pending_records` và `join_wait_seconds`: đo áp lực ghép luồng và chờ dữ liệu.
- `duplicate_events_total{stage}`: thống kê giao lại bị nhận diện.
- `lineage_lookup_failures_total{stage}`: ghi nhận provenance/parent reference không thể truy được.
- `pipeline_attempts_total{stage,outcome}`: quan sát retry, thành công, lỗi.

Đây là các **tên metric gợi ý**, không phải metric tự động tồn tại trong `CompletableFuture` hay Reactive Streams. Các giá trị `orderId`, `eventId`, `traceId` nên ở log/tracing có chính sách truy cập, không đưa vào tập label phổ biến của metric.

## 12. Bài thực hành cuối: thiết kế provenance cho báo giá

Hãy triển khai một pipeline nhận `OrderPlaced`, lấy `Price` và `Stock`, tạo `QuoteCalculated`, rồi ghi kết quả và phát sự kiện. Bản ghi nào cũng dùng hợp đồng envelope đã xác định ở mục 7.

**Đầu ra mong đợi:**

1. Một sơ đồ dataflow có `fan-out` từ `OrderPlaced` sang hai nhánh và `fan-in` tại nút tính báo giá.
2. Một bảng định nghĩa rõ `eventId`, `businessKey`, `correlationId`, `partitionKey`, nhãn `classification`, timestamp và `parentEventIds`.
3. Một bộ kiểm thử cho ghép sai tenant, sai version, trùng message, thiếu nhánh, mismatch nhãn và retry sau khi persist.
4. Một thao tác truy vết ngược từ `QuoteCalculated` tới ba record nguồn và phiên bản stage đã tạo output.
5. Một chính sách bảo vệ metadata: field nào được phép vào log, metric, broker header, lưu trữ lineage và API trả ra client.

**Tiêu chí hoàn thành:** một record đầu ra có danh tính rõ ràng, có thể xác định đúng các input tạo ra nó, không bị ghép với record khác tenant, không làm mất cập nhật hợp lệ do dedup nhầm, không hạ mức bảo vệ nhãn một cách tùy tiện, và không làm backlog/provenance tăng vô hạn khi hệ thống mở rộng.

## 13. Câu hỏi tự đánh giá

1. Hai message có cùng `orderId` nhưng khác `eventId` có chắc là duplicate không?
2. Một message được broker giao lại có nên thay `eventId` và `correlationId` không?
3. `partitionKey` phải luôn trùng `joinKey` hay không? Điều gì quyết định?
4. Vì sao một `eventId` thích hợp trong tracing nhưng nguy hiểm trong Prometheus label?
5. Một phép `join` từ hai bản ghi có mức nhạy cảm khác nhau cần áp dụng nhãn output ra sao?
6. Nếu xử lý từ file, bạn cần những trường gì để tìm lại đúng phiên bản nội dung?
7. Gắn `parentEventIds` vào output có bảo đảm dữ liệu nguồn luôn còn để replay không?
8. Có thể lấy `processedAt` thay `eventTime` khi tạo event-time window mà không thay đổi ý nghĩa tính toán không?
9. Thế nào là khác biệt giữa ID ổn định cho retry và attempt ID mới?
10. Vì sao business key hợp lệ vẫn chưa đủ để chứng minh side effect exactly-once?

**Định hướng:** (1) Không, đó có thể là hai sự kiện khác nhau trên cùng thực thể; (2) thường giữ ID của cùng message logic, đổi attempt metadata; (3) không, do mô hình tương quan và yêu cầu phân vùng; (4) vì cardinality rất cao; (5) theo chính sách bảo vệ ít nhất ngang mức dữ liệu nhạy cảm nhất; (6) đường dẫn + version/etag/hash + vị trí bản ghi nếu cần; (7) không, còn phụ thuộc retention và khả năng tra cứu nguồn; (8) không, hai loại thời gian có thể khác nhau; (9) retry cùng công việc logic nhưng tạo một nỗ lực thực thi mới; (10) cần phối hợp idempotency và commit/transaction thực tế.

**Tư duy cần giữ:** khóa xác định **đúng bản ghi/đúng nhánh**, nhãn quy định **cách phân loại và xử lý**, provenance cho biết **bản ghi đến từ đâu và được tạo như thế nào**. Ba nhóm thông tin này phải đi cùng hợp đồng bất biến, quyền gán, quy tắc truyền qua mỗi phép biến đổi và cơ chế lưu/khôi phục phù hợp. Khi đó, đồ thị dataflow mới có thể ghép luồng, lập lịch, xử lý song song, áp dụng backpressure và vận hành phân tán mà vẫn truy vết được kết quả.
