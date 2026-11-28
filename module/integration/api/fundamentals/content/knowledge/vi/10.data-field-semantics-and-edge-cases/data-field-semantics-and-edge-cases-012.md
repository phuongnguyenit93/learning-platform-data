# Ghi rõ độ chính xác, độ mới và nguồn gốc của dữ liệu trả về

Một API trả về `availableQuantity: 12` không đồng nghĩa kho **đang có chính xác 12 sản phẩm có thể bán ngay lúc client nhận response**. Con số đó có thể được tính từ snapshot 15 phút trước, đến từ một bản sao đọc chậm cập nhật, được làm tròn, hoặc lấy từ nhiều hệ thống chưa đồng bộ hoàn toàn. Nếu consumer không biết **độ chính xác**, **độ mới** và **nguồn gốc** của dữ liệu, nó có thể đưa ra quyết định nghiệp vụ sai dù response có `200 OK` và JSON hợp lệ.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**: không chỉ định nghĩa request, response và schema, mà còn cần thống nhất ý nghĩa của dữ liệu, giới hạn tin cậy, cách xử lý lỗi và khả năng tương thích. Bài thuộc chương **Ngữ nghĩa của trường dữ liệu và các trường hợp biên**. Ta dùng một ví dụ xuyên suốt: ứng dụng bán hàng hỏi API kho về **tồn khả dụng** để quyết định có nhận đơn hay không.

Các endpoint, chính sách thời gian, số lượng, định danh nguồn và ngưỡng trong bài đều là **ví dụ thiết kế để học**, không phải một SLA hoặc quy định chung cho mọi API.

## 1. Ba câu hỏi phải trả lời cho mỗi dữ liệu quan trọng

| Chiều thông tin | Câu hỏi mà consumer cần trả lời | Ví dụ đối với `availableQuantity` |
| --- | --- | --- |
| **Độ chính xác và mức chắc chắn** (*accuracy, precision, uncertainty*) | Giá trị có đúng nghĩa, đúng đơn vị, đúng độ phân giải và đáng tin đến mức nào? | `12` là số nguyên đơn vị bán được, dựa trên quy tắc `onHand - reserved - damaged`; không phải dự báo. |
| **Độ mới** (*freshness*) | Giá trị phản ánh thực tế tại thời điểm nào? Có còn đủ mới cho quyết định hiện tại không? | Tồn kho quan sát ở `09:00Z`, response tạo lúc `09:00:05Z`; consumer yêu cầu không cũ hơn 30 giây. |
| **Nguồn gốc** (*provenance, lineage*) | Giá trị được lấy từ hệ thống nào và đã đi qua bước tính/biến đổi nào? | `inventory-ledger` là nguồn có thẩm quyền, tổng hợp bởi `availability-service`, snapshot `snap-7842`. |

Ba chiều **độc lập** với nhau. Dữ liệu có thể vừa rất mới vừa sai (sensor hỏng hoặc ánh xạ sai đơn vị); rất chính xác so với sổ cái nhưng đã cũ (snapshot cuối ngày); hoặc có timestamp mới nhưng không rõ nguồn đáng tin cậy.

### 1.1. Đọc một response thiếu ngữ cảnh

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-101",
  "availableQuantity": 12
}
```

Consumer chưa thể biết:

- `12` là sản phẩm, thùng hay kiện? Có tính hàng đã được giữ và hàng đang vận chuyển không?
- Giá trị do hệ thống kho ghi nhận, dự đoán bằng thuật toán, hay nhập tay?
- Nó được tính lúc nào: khi kho cập nhật, khi bộ đồng bộ chạy, hay khi API trả response?
- Đây là dữ liệu của kho nào, tất cả kho hay một kho theo mặc định?
- Nếu nguồn dữ liệu không khả dụng, API có trả lại giá trị cache cũ như bình thường không?
- Độ trễ tối đa và cách phát hiện tình trạng không đủ mới được cam kết ra sao?

Những câu hỏi ấy không được giải quyết chỉ bằng một header `Content-Type` hay status `200`.

### 1.2. Response có ngữ cảnh rõ ràng hơn

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Date: Fri, 27 Nov 2026 09:00:05 GMT
ETag: "wh-hcm-sku101-snap7842"

{
  "sku": "SKU-101",
  "warehouseId": "WH-HCM",
  "availableQuantity": 12,
  "unit": "each",
  "quantityType": "observed",
  "dataQuality": {
    "status": "current",
    "asOf": "2026-11-27T09:00:00Z",
    "generatedAt": "2026-11-27T09:00:05Z",
    "source": {
      "system": "inventory-ledger",
      "kind": "authoritative",
      "snapshotId": "snap-7842"
    },
    "computation": "on_hand_minus_reserved_and_damaged"
  }
}
```

Trong hợp đồng minh họa, `asOf` chỉ **thời điểm snapshot nguồn thể hiện**, `generatedAt` chỉ **thời điểm API tạo representation**. `source.system` và `computation` giúp hiểu provenance. `quantityType: "observed"` cho biết đây không phải giá trị dự báo. `unit: "each"` định nghĩa đơn vị tính.

Đây **chưa tự động là bảo đảm độ chính xác tuyệt đối**: dù timestamp và nguồn được ghi đầy đủ, cách đo, công thức, quy trình đồng bộ và kiểm tra dữ liệu vẫn cần được xác nhận. Metadata giúp consumer **đánh giá** dữ liệu, không thay thế chất lượng dữ liệu nguồn.

## 2. Độ chính xác: phân biệt đúng, đủ chi tiết và đủ chắc chắn

Trong tài liệu API, các từ “chính xác” và “độ chính xác” thường bị dùng chung cho nhiều vấn đề. Để tránh hiểu nhầm, nên tách:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Đúng nghĩa** (*semantic correctness*) | Trường đo đúng đối tượng, quy tắc và đơn vị đã công bố. | `availableQuantity` là số đơn vị có thể nhận đơn, không phải tổng nhập kho. |
| **Độ đúng** (*accuracy*) | Giá trị gần thực tế/giá trị tham chiếu có thẩm quyền đến đâu, theo phương pháp kiểm tra đã chọn. | Sai lệch giữa tồn báo cáo và tồn kiểm kê thực tế. |
| **Độ phân giải/độ chi tiết** (*precision / resolution*) | Đơn vị nhỏ nhất hoặc số chữ số mà phép đo, cách lưu và API có thể biểu diễn đáng tin. | Trọng lượng đo đến `0.01 kg`, không phải `0.000001 kg`. |
| **Độ bất định** (*uncertainty*) | Khoảng hoặc mức chưa chắc chắn của dữ liệu, nếu có cơ sở định lượng. | Nhiệt độ cảm biến `25.0 ± 0.5 °C` theo phương pháp đo. |
| **Mức tin cậy** (*confidence*) | Đánh giá khả năng đúng của dự báo/ước lượng theo mô hình và cách hiệu chuẩn đã công bố. | Xác suất giao đúng ngày 0,85 nếu là dự báo có kiểm chứng. |
| **Độ đầy đủ** (*completeness*) | Các phần dữ liệu cần thiết có được bao phủ đầy đủ không. | Báo cáo có dữ liệu của 9/10 kho, một kho đang offline. |

**Nhiều chữ số không chứng minh độ đúng cao.** Nếu cân có độ phân giải 0,1 kg, việc API trả `27.123456` không làm phép cân chính xác hơn. Nếu giá tồn kho do hệ thống nguồn ghi sai, việc làm tròn đúng hai chữ số cũng không sửa được dữ liệu.

### 2.1. Định nghĩa trường theo đơn vị và công thức

Giả sử API kho công bố:

```text
availableQuantity
  type: integer
  unit: each
  scope: warehouseId + sku
  definition: max(0, onHand - reserved - damaged)
  observation: snapshot sổ cái kho
  negative values: không trả; trạng thái thiếu tồn thể hiện bằng trường khác
  nullable: false khi dataQuality.status = current
```

Đây là **định nghĩa ứng dụng**, không phải công thức tồn kho bắt buộc trong mọi doanh nghiệp. Có hệ thống phải trừ `allocated`, cộng hàng in-transit đủ điều kiện hoặc xử lý tồn âm. Contract cần mô tả công thức **cùng quy tắc cập nhật và biên giới nghiệp vụ**, tránh mỗi consumer tự hiểu.

Không nên dùng `quantity: 12` mà không nói nó thuộc kho nào, đơn vị gì và là **số tồn thực, số khả dụng, số dự báo hay số đã được xác nhận**.

### 2.2. Số thực, tiền tệ và làm tròn

Với tiền, khối lượng, tỷ giá, xác suất hoặc số liệu cảm biến, schema cần nêu **đơn vị, scale, quy tắc làm tròn và phạm vi hợp lệ**:

```json
{
  "unitPrice": {
    "amount": "125000.00",
    "currency": "VND"
  },
  "measurement": {
    "value": "27.35",
    "unit": "kg",
    "resolution": "0.01"
  }
}
```

Biểu diễn số thập phân bằng **chuỗi có quy tắc** là một lựa chọn hữu ích khi yêu cầu giữ nguyên chữ số thập phân trên nhiều ngôn ngữ lập trình; lựa chọn khác có thể là **số nguyên đơn vị nhỏ nhất**. Đừng tùy tiện dùng số thực binary floating-point cho phép tính tiền quan trọng rồi xem JSON number là bảo đảm không có lỗi làm tròn.

Nếu dùng kiểu string decimal, phải công bố regex/format, dấu thập phân, scale tối đa, miền giá trị, đơn vị và cách xử lý ký tự lạ. Với tiền tệ, **ISO 4217 code** chỉ định loại tiền nhưng không tự xác định toàn bộ quy tắc làm tròn, tỷ giá hay phép tính thuế của nghiệp vụ.

### 2.3. Ước lượng phải được gắn nhãn rõ

Ví dụ ETA giao hàng được mô hình dự báo tính:

```json
{
  "estimatedDelivery": {
    "expectedAt": "2026-11-29T08:00:00Z",
    "kind": "forecast",
    "predictionGeneratedAt": "2026-11-27T09:00:00Z",
    "interval": {
      "earliest": "2026-11-29T05:00:00Z",
      "latest": "2026-11-29T12:00:00Z"
    },
    "methodVersion": "eta-model-2026-11"
  }
}
```

Khoảng thời gian trên là **ví dụ**, không hàm ý một khoảng tin cậy thống kê nếu hợp đồng không xác định. Nếu công bố `confidence: 0.9`, phải nói đó là xác suất của **sự kiện nào**, được hiệu chuẩn ra sao, ở **cửa sổ thời gian và tập dữ liệu** nào. Không nên sinh một con số “độ tin cậy 99%” tùy ý chỉ để response trông chính xác.

### 2.4. Số không, null và không biết

Đây là trường hợp biên dễ gây lỗi:

```json
{"availableQuantity": 0}
```

nghĩa là API **biết** số khả dụng bằng 0 theo định nghĩa hiện hành, trong khi:

```json
{
  "availableQuantity": null,
  "dataQuality": {
    "status": "unavailable",
    "reason": "source_timeout"
  }
}
```

nghĩa là **chưa biết số lượng** hoặc không thể cung cấp. Không được biến “không lấy được tồn” thành `0` nếu như vậy làm consumer nhầm “hết hàng” với “không có dữ liệu”. Tương tự, một mảng rỗng có thể nghĩa là “không có kết quả” hoặc “không truy vấn được” tùy contract; phải phân biệt rõ.

## 3. Độ mới: timestamp phải nói rõ thời điểm của sự kiện nào

Chỉ thêm trường `timestamp` là chưa đủ. Một dữ liệu được lấy từ nhiều tầng có nhiều thời điểm khác nhau:

```mermaid
sequenceDiagram
    autonumber
    participant W as Hệ thống kho nguồn
    participant S as Đồng bộ / Replica
    participant A as API tổng hợp
    participant C as Client
    W->>W: Tồn thực tế được ghi lúc 09:00:00Z
    W-->>S: Sự kiện/snapshot 09:00:00Z
    Note over S: Xử lý và lưu lúc 09:00:03Z
    C->>A: GET inventory lúc 09:00:05Z
    A->>S: Đọc bản sao
    S-->>A: Snapshot asOf 09:00:00Z
    A-->>C: 200, generatedAt 09:00:05Z
    Note over C: generatedAt mới không có nghĩa dữ liệu nguồn mới
```

### 3.1. Các trường thời gian phục vụ mục đích khác nhau

| Trường/khái niệm | Câu hỏi trả lời | Quy tắc minh họa |
| --- | --- | --- |
| `eventOccurredAt` | Sự kiện nghiệp vụ xảy ra lúc nào? | Thời điểm sự kiện phát sinh tại nguồn, có thể đến trễ. |
| `sourceUpdatedAt` | Bản ghi nguồn được sửa lần cuối lúc nào? | Nói về cập nhật bản ghi; **không tự là mốc kiểm chứng toàn snapshot**. |
| `measuredAt` / `observedAt` | Phép đo hoặc quan sát thực tế xảy ra lúc nào? | Hữu ích cho sensor/telemetry; không dùng nhầm thời điểm ingest. |
| `asOf` | Tập dữ liệu trả về phản ánh trạng thái tới mốc nào? | Mốc snapshot/watermark theo nguồn và chính sách đồng bộ. |
| `ingestedAt` | Hệ thống nhận/lưu dữ liệu từ nguồn lúc nào? | Chỉ nói thời điểm tiếp nhận, không nói nguồn đã mới. |
| `processedAt` | Pipeline xử lý biến đổi hoàn tất lúc nào? | Dùng chẩn đoán độ trễ xử lý. |
| `generatedAt` | Representation API được tạo lúc nào? | Có thể rất mới dù nguồn là snapshot cũ. |
| `expiresAt` / `validUntil` | Dữ liệu/khả năng sử dụng còn được coi là hợp lệ tới khi nào? | Phải có cơ chế thực thi và quy định ranh giới. |

Không bắt buộc mọi response đều phải mang **tất cả** những trường này. Với một trường quan trọng, tối thiểu cần chọn **mốc thời gian đủ để consumer đánh giá độ mới** và định nghĩa nó trong schema. Nếu không có mốc nguồn đáng tin, trả trạng thái `unknown` thay vì giả tạo `asOf = now`.

### 3.2. Freshness được tính từ đâu?

Nếu `asOf` được công bố đáng tin cậy, độ tuổi dữ liệu tại thời điểm client quyết định có thể được ước lượng:

```text
dataAge ≈ decisionTime - asOf
```

Nhưng phép tính **không phải chân lý tuyệt đối** nếu đồng hồ ở nguồn và client lệch nhau, snapshot có độ trễ không được đưa vào `asOf`, hoặc request đang đi qua cache. Đặc biệt:

- `generatedAt` chỉ đo tuổi của representation do API tạo, không phải tuổi của quan sát nguồn.
- Nếu `asOf` là **watermark của stream**, cần nêu watermark bảo đảm điều gì về event đã xử lý, sự kiện đến muộn và khả năng sửa lại dữ liệu lịch sử.
- Khi response chứa nhiều nguồn với thời điểm khác nhau, một `asOf` toàn cục không được gợi ý rằng **mọi trường** đều mới bằng nhau.
- Nếu không thể đồng bộ đồng hồ giữa các nguồn, cần mô tả giới hạn sai lệch, hoặc dùng version/sequence theo nguồn để so thứ tự.

### 3.3. Ví dụ về độ mới tối đa

Hợp đồng ví dụ có thể quy định:

> “Đối với `GET /v1/warehouses/{warehouseId}/inventory/{sku}`, provider trả `dataQuality.asOf`. Khi `dataQuality.status = current`, độ tuổi snapshot nguồn tại thời điểm đánh giá của provider **không quá 30 giây** theo đồng hồ được quản lý của hệ thống. Nếu không đạt, provider công bố `stale` hoặc trả lỗi theo chế độ truy vấn.”

Câu này tốt hơn lời hứa “API luôn real-time” vì nó nêu **nguồn, ngưỡng, cách xác định và phản ứng khi vi phạm**. Ngưỡng 30 giây chỉ minh họa; giao dịch thanh toán hoặc kiểm kê có thể yêu cầu chính sách khác.

### 3.4. Chọn trạng thái freshness rõ ràng

```json
{
  "sku": "SKU-101",
  "warehouseId": "WH-HCM",
  "availableQuantity": 12,
  "dataQuality": {
    "status": "stale",
    "asOf": "2026-11-27T08:40:00Z",
    "generatedAt": "2026-11-27T09:00:05Z",
    "reason": "replica_lag",
    "source": {"system": "inventory-ledger"}
  }
}
```

Ví dụ dùng enum:

| `dataQuality.status` | Nghĩa theo hợp đồng | Consumer nên làm gì? |
| --- | --- | --- |
| `current` | Dữ liệu đáp ứng **ngưỡng độ mới được công bố** | Dùng trong phạm vi cam kết; vẫn kiểm tra độ chính xác, quyền và trạng thái nghiệp vụ. |
| `stale` | Có giá trị trước đây nhưng **không đáp ứng ngưỡng** | Chỉ dùng cho hoạt động cho phép dữ liệu cũ; không mặc định xác nhận giao dịch. |
| `unavailable` | Không có giá trị có thể trả một cách đáng tin lúc này | Không biến thành số 0; thông báo/chuyển luồng theo hợp đồng. |
| `unknown` | Không xác định được độ mới hoặc nguồn không cung cấp mốc đáng tin | Tránh dùng cho quyết định cần freshness chắc chắn. |

Đây là enum **của API ví dụ**, không phải bộ status tiêu chuẩn của HTTP. Đừng dùng `current` với ý nghĩa “chắc chắn chính xác tuyệt đối”; nó chỉ nói dữ liệu **đạt yêu cầu freshness** đã định.

## 4. Metadata HTTP không thay thế thông tin độ mới của dữ liệu nguồn

HTTP có một số header hữu ích nhưng phải hiểu **phạm vi của chúng**.

| HTTP metadata | Ý nghĩa chính | Không nên suy luận |
| --- | --- | --- |
| `Date` | Thời điểm thông điệp được sinh theo ngữ nghĩa HTTP | Dữ liệu nghiệp vụ vừa được quan sát lúc này. |
| `Age` | Ước lượng thời gian response đã ở trong cache theo cơ chế HTTP caching | Độ tuổi snapshot nguồn bằng `Age`. |
| `Cache-Control: max-age=...` | Độ tươi của **response đã lưu cache** theo chính sách HTTP | Tồn kho vật lý chỉ có TTL bằng `max-age` hoặc luôn đúng khi cache còn fresh. |
| `ETag` | Validator cho representation được chọn | ETag là timestamp nguồn hoặc chứng nhận độ đúng. |
| `Last-Modified` | Thời điểm sửa đổi representation theo origin | Mọi thành phần trong response đã được đo vào thời điểm đó. |
| `Vary` | Những field của request ảnh hưởng tới chọn representation để cache | Tự giải quyết việc cache data cá nhân hoặc dữ liệu nhạy cảm. |
| `Retry-After` | Gợi ý thời điểm/độ trễ trước khi gửi request lại trong ngữ cảnh thích hợp | Dữ liệu sẽ chắc chắn mới và chính xác sau khoảng thời gian đó. |

### 4.1. Hai loại “freshness” khác nhau

Xét response:

```http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 09:00:05 GMT
Cache-Control: private, max-age=20
ETag: "snap-7842"
Content-Type: application/json

{
  "availableQuantity": 12,
  "dataQuality": {
    "asOf": "2026-11-27T08:59:30Z",
    "generatedAt": "2026-11-27T09:00:05Z",
    "status": "current"
  }
}
```

`max-age=20` nói một cache đủ điều kiện có thể xem response là **fresh trong 20 giây theo quy tắc cache**; nó **không nói tồn kho nguồn chỉ cũ tối đa 20 giây**. Ở thời điểm tạo response, snapshot đã cũ 35 giây. Nếu API cam kết ngưỡng 30 giây, `status: "current"` trong ví dụ **mâu thuẫn với chính sách**, dù response còn mới với cache.

Với dữ liệu giao dịch nhạy cảm hoặc phụ thuộc nhanh vào tồn kho, API có thể chọn `Cache-Control: no-store` hoặc chính sách chặt khác. Tuy nhiên, **tắt cache không làm hệ thống nguồn biến thành real-time**: replica, ETL hoặc sổ cái vẫn có độ trễ riêng.

### 4.2. `Age` và `ETag` giúp được gì?

Nếu response đi qua HTTP cache, `Age` hỗ trợ đánh giá tuổi response được phục vụ từ cache. Client vẫn phải kết hợp với `asOf` hoặc thời gian nguồn để đánh giá tuổi **dữ liệu nghiệp vụ**.

`ETag` cho phép conditional request:

```http
GET /v1/warehouses/WH-HCM/inventory/SKU-101 HTTP/1.1
Host: api.warehouse.example
If-None-Match: "snap-7842"
```

Origin có thể trả `304 Not Modified` khi validator của representation được chọn vẫn khớp. Điều đó cho phép dùng lại representation đã lưu theo quy tắc HTTP, nhưng **không có nghĩa số tồn ngoài thực tế vẫn bằng 12**; nếu hệ thống nguồn chưa cập nhật, cùng snapshot cũ vẫn có thể được xác thực là chưa thay đổi. Cần phân biệt **representation chưa đổi** với **dữ liệu nghiệp vụ đủ mới**.

Khi response body chứa `generatedAt` thay đổi ở mỗi lần tạo, origin cũng phải thiết kế validator cho **representation thực tế**, chứ không tái sử dụng một **strong ETag** như thể hai representation với nội dung khác nhau giống hệt. Nếu muốn ETag đại diện cho snapshot nguồn, cần định nghĩa lại cách biểu diễn/caching hoặc chọn cơ chế validator phù hợp. **ETag không phải bản thay thế cho `asOf`**, và cách sinh nó phải được kiểm thử cùng schema response.

### 4.3. Không lạm dụng HTTP status cho “thiếu một phần dữ liệu”

`206 Partial Content` có ngữ nghĩa liên quan tới **range request**, không nên dùng tùy tiện để báo “chỉ có dữ liệu 8/10 kho” trong JSON tổng hợp. Nếu API cho phép partial result, nên dùng một **schema response có `completeness` và `missingSources`** cùng mã status phù hợp với hợp đồng; nếu yêu cầu bắt buộc đủ dữ liệu, trả lỗi thích hợp (ví dụ `503 Service Unavailable` trong trường hợp phụ thuộc hiện không sẵn dùng), thay vì trả một số giả.

`202 Accepted` chỉ phù hợp khi request được **nhận để xử lý nhưng chưa hoàn tất**, ví dụ API tạo job làm mới snapshot. Không dùng `202` như cách thay thế chung cho “giá trị tôi trả đã cũ”.

## 5. Nguồn gốc dữ liệu: xác định nguồn có thẩm quyền và đường đi

**Provenance** mô tả dữ liệu đến từ đâu, ai chịu trách nhiệm và những bước nào đã biến đổi nó. Trong API tổng hợp, provenance quan trọng vì cùng một tên trường có thể được tính từ nhiều nguồn.

```mermaid
flowchart LR
    A["Inventory ledger<br/>onHand, reserved, damaged"]
    B["Warehouse scanner<br/>physical count"]
    C["Availability service<br/>normalization + calculation"]
    D["Read replica / cache<br/>snapshot + lag"]
    E["API inventory<br/>availableQuantity"]
    F["Ứng dụng bán hàng"]
    A --> C
    B -. "Kiểm kê / đối chiếu" .-> C
    C --> D
    D --> E
    E --> F
```

Ở ví dụ này:

- `inventory-ledger` có thể là **nguồn sự thật có thẩm quyền** (*source of truth*) cho giao dịch tồn.
- Máy quét kho cung cấp phép đo để đối soát, không mặc nhiên thay thế sổ cái.
- `availability-service` tính giá trị dẫn xuất dựa trên công thức và policy của nghiệp vụ.
- Replica/cache có thể tạo độ trễ trước khi API trả dữ liệu.

**Nêu tên một nguồn không chứng minh nó đáng tin**. Provider cần công bố nguồn đó có trách nhiệm quản lý dữ liệu nào, cơ chế kiểm soát nào xác nhận dữ liệu, và trường hợp nào chọn fallback.

### 5.1. Source, lineage, snapshot và transformation khác nhau

| Metadata | Ví dụ | Tại sao cần? |
| --- | --- | --- |
| `source.system` | `inventory-ledger` | Biết hệ thống cung cấp dữ liệu gốc. |
| `source.kind` | `authoritative`, `derived`, `external` | Biết vai trò nguồn theo hợp đồng, không phải nhãn bảo mật tự xác minh. |
| `source.recordId` | `ledger-item-4381` | Đối chiếu bản ghi nguồn khi được phép. |
| `source.snapshotId` | `snap-7842` | Cố định tập dữ liệu được dùng cho lần tính. |
| `source.version` | `revision-471` | Hỗ trợ so thứ tự thay đổi hoặc điều tra dữ liệu bị trễ. |
| `transformation.id` | `inventory-availability-v2` | Biết công thức/chính sách tính được áp dụng. |
| `asOf` | `2026-11-27T09:00:00Z` | Hiểu mốc thời gian snapshot/phép đo. |
| `quality.validationStatus` | `passed` hoặc `warning` | Biết dữ liệu qua các bước kiểm tra nào, không đồng nghĩa tuyệt đối đúng. |

Không phải public API nào cũng nên công bố `recordId` nội bộ hoặc cấu trúc pipeline thật: dữ liệu đó có thể nhạy cảm, làm lộ kiến trúc hoặc tạo cam kết không cần thiết. Có thể cung cấp **mã nguồn logic**, **snapshot ID không đoán được**, loại phương pháp và mốc thời gian, còn thông tin chi tiết giữ trong log/trace nội bộ có kiểm soát.

### 5.2. Nhiều nguồn không phải một snapshot duy nhất

Một response tổng hợp:

```json
{
  "sku": "SKU-101",
  "totalAvailable": 18,
  "warehouses": [
    {
      "warehouseId": "WH-HCM",
      "availableQuantity": 12,
      "asOf": "2026-11-27T09:00:00Z",
      "source": "inventory-ledger-hcm"
    },
    {
      "warehouseId": "WH-HN",
      "availableQuantity": 6,
      "asOf": "2026-11-27T08:40:00Z",
      "source": "inventory-ledger-hn"
    }
  ],
  "dataQuality": {
    "status": "stale",
    "completeness": "complete",
    "aggregatePolicy": "sum_of_latest_available_snapshots"
  }
}
```

`totalAvailable = 18` là phép cộng hai số ở **hai thời điểm khác nhau**, **không phải ảnh chụp nhất quán của toàn hệ thống tại 09:00Z**. Nếu ứng dụng cần phân bổ hàng đồng thời trên cả hai kho, cách tổng hợp này có thể không đủ.

Không được dùng `generatedAt: 09:00:05Z` chung rồi xóa mất hai `asOf` riêng. Nếu API muốn cung cấp một watermark toàn cục, nó phải giải thích ý nghĩa, ví dụ **“mọi nguồn đã được xử lý ít nhất tới T”**, cách xử lý event đến muộn và dữ liệu bị sửa hồi tố.

### 5.3. Nhãn nguồn chỉ có giá trị khi có ranh giới tin cậy

Nếu dữ liệu nguồn được chọn bởi client qua header `X-Source: trusted-ledger`, **không coi nhãn này là bằng chứng đã xác thực provenance**. Server phải tự xác minh nguồn và tạo metadata từ pipeline đáng tin. Với tích hợp liên tổ chức, có thể cần chữ ký sự kiện, kiểm tra integrity hoặc audit trail theo mô hình rủi ro; **ETag và checksum thông thường không phải bằng chứng danh tính của nhà phát hành**.

## 6. Thiết kế hợp đồng cho dữ liệu hiện tại, cũ và thiếu

Một quyết định quan trọng là **API có được trả dữ liệu cũ khi nguồn đang lỗi hay không**. Có hai chế độ điển hình:

- **Best effort:** trả giá trị tốt nhất đang có **kèm nhãn stale và mốc nguồn**, cho hoạt động không yêu cầu tính tức thời.
- **Strict freshness:** không trả giá trị như thể còn đủ mới khi vượt ngưỡng; trả lỗi có mã rõ và hướng xử lý, hoặc khởi tạo công việc làm mới.

### 6.1. Ví dụ yêu cầu freshness qua query được tài liệu hóa

```http
GET /v1/warehouses/WH-HCM/inventory/SKU-101?freshness=strict HTTP/1.1
Host: api.warehouse.example
Accept: application/json
Authorization: Bearer <access-token>
```

Trong hợp đồng ví dụ:

| `freshness` | Điều kiện | Hành vi |
| --- | --- | --- |
| `strict` | `asOf` cách thời điểm đánh giá của server ≤ 30 giây và nguồn đáng tin | Trả `200`, `dataQuality.status: "current"`; nếu không đáp ứng thì báo lỗi, không trả dữ liệu cũ như dữ liệu mới. |
| `best-effort` | Có snapshot hợp lệ gần nhất | Trả `200` với `current` hoặc `stale`, cả `asOf` và `reason` nếu stale. |
| Không gửi | Theo default được công bố, ví dụ `best-effort` | Không tự thay đổi default khi nâng phiên bản mà chưa xét consumer cũ. |

Ngưỡng và chế độ phải được **công bố cùng mục tiêu sử dụng**, không phải tùy chọn thần kỳ khiến nguồn luôn cập nhật tức thời. Provider có thể có một ngưỡng chung, nhiều ngưỡng theo resource, hoặc không hỗ trợ `strict`; không có quy tắc HTTP nào mặc định hiểu query `freshness`.

### 6.2. Khi strict không đáp ứng

Response minh họa:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 5

{
  "type": "https://api.warehouse.example/problems/inventory-too-old",
  "title": "Chưa có dữ liệu tồn kho đủ mới",
  "status": 503,
  "code": "FRESHNESS_REQUIREMENT_NOT_MET",
  "requiredMaxAgeSeconds": 30,
  "latestAvailableAsOf": "2026-11-27T08:40:00Z"
}
```

`503` là **một lựa chọn chính sách** khi phụ thuộc cần để đáp ứng yêu cầu tạm thời không sẵn dùng, không phải mã status được HTTP bắt buộc cho mọi dữ liệu stale. Có API có thể chọn lỗi khác theo mô hình dịch vụ; cần giữ nhất quán và tài liệu hóa. `Retry-After: 5` là gợi ý, **không bảo đảm sau 5 giây dữ liệu đã cập nhật**. Trường `code` và các thuộc tính tuổi là extension của body Problem Details theo ví dụ.

Nếu API không thể bảo đảm độ mới, không nên tự nhận `200 current` chỉ để tránh lỗi. Consumer cần biết khi nào phải **chặn giao dịch, hỏi lại người dùng hoặc chuyển sang quy trình đặt giữ hàng có xác nhận tồn thực tế**.

### 6.3. Dữ liệu tồn kho đọc không phải lệnh giữ hàng

Đây là giới hạn nghiệp vụ quan trọng: ngay cả response tồn kho đủ mới và chính xác tại thời điểm đọc cũng **không bảo đảm** tồn còn đủ khi tạo reservation sau đó.

```mermaid
sequenceDiagram
    autonumber
    participant C as Ứng dụng bán hàng
    participant I as Inventory Read API
    participant R as Reservation API
    C->>I: GET SKU-101 (freshness=strict)
    I-->>C: 200, available=12, asOf=09:00:00Z
    Note over C: Client hiển thị còn hàng
    Note over I,R: Một đơn khác có thể thay đổi tồn
    C->>R: POST reservation quantity=12
    R->>R: Kiểm tra và giữ hàng nguyên tử
    alt Đủ hàng tại thời điểm thực thi
        R-->>C: 201 Created
    else Không đủ hàng
        R-->>C: 409 hoặc lỗi nghiệp vụ theo hợp đồng
    end
```

**Freshness không đồng nghĩa reservation guarantee.** Quy trình đặt giữ hàng cần kiểm tra trạng thái và giao dịch phù hợp tại thời điểm ghi; không được dựa riêng vào một response `GET` trước đó để bảo đảm không oversell.

## 7. Schema dữ liệu: xác định trường nào bắt buộc và khi nào có thể null

Để hợp đồng máy đọc được, ta có thể dùng OpenAPI 3.1/JSON Schema thể hiện metadata tối thiểu. Ví dụ **response đơn kho**, với ngưỡng `current` được mô tả thêm bằng prose và kiểm tra nghiệp vụ:

```yaml
type: object
required: [sku, warehouseId, availableQuantity, unit, dataQuality]
properties:
  sku:
    type: string
    minLength: 1
  warehouseId:
    type: string
    minLength: 1
  availableQuantity:
    type: [integer, "null"]
    minimum: 0
    description: >
      Số đơn vị có thể nhận đơn theo công thức kho.
      null chỉ khi nguồn không thể cung cấp giá trị đáng tin.
  unit:
    type: string
    const: each
  dataQuality:
    type: object
    required: [status, generatedAt, source]
    properties:
      status:
        type: string
        enum: [current, stale, unavailable, unknown]
      asOf:
        type: string
        format: date-time
      generatedAt:
        type: string
        format: date-time
      reason:
        type: string
      source:
        type: object
        required: [system]
        properties:
          system:
            type: string
          snapshotId:
            type: string
        additionalProperties: false
    additionalProperties: false
additionalProperties: false
```

Đây là **schema hình dạng**, chưa đủ để kiểm tra mọi bất biến liên trường. Hợp đồng còn phải quy định, ví dụ:

- `status = current` hoặc `stale` → `availableQuantity` là integer đã xác minh theo chính sách, `asOf` bắt buộc.
- `status = unavailable` → `availableQuantity = null`; `reason` mô tả nguồn lỗi nếu có thể công bố.
- `status = unknown` → không tuyên bố đạt freshness dù có `generatedAt`.
- `asOf` không được vượt quá thời gian tương lai ngoài giới hạn lệch đồng hồ cho phép.
- `source.system` dùng mã logic được quản lý, không phải tên host/IP hạ tầng tùy ý.
- Nếu `status = current` thì độ tuổi tính theo mốc được công bố phải **đạt ngưỡng**.

Các điều kiện có thể được mã hóa thêm bằng JSON Schema `if/then` hoặc `oneOf` theo phiên bản/công cụ phù hợp; dù vậy, tính mới theo đồng hồ và xác minh nguồn **vẫn cần kiểm tra ở runtime và test tích hợp**.

### 7.1. Dùng thời gian thống nhất

Với trường thời gian API, nên công bố chuẩn biểu diễn phù hợp, ví dụ timestamp RFC 3339 với offset rõ ràng:

```json
{
  "asOf": "2026-11-27T09:00:00Z",
  "generatedAt": "2026-11-27T16:00:05+07:00"
}
```

Hai timestamp trên cách nhau **5 giây**, không phải 7 giờ. Client phải phân tích timezone/offset đúng trước khi tính độ tuổi. Không nên gửi `"27/11/2026 09:00"` mà không có timezone hay quy ước; không dùng thời gian máy client như nguồn quyết định duy nhất khi đồng hồ không được quản lý.

Nếu timestamp được làm tròn tới giây, millisecond hay microsecond, cần biết **độ phân giải thực** và cách so sánh. Không tự gán các chữ số thập phân không có nguồn đo.

### 7.2. Metadata ở body hay headers?

Có thể đặt **metadata áp dụng cho toàn response** ở header theo hợp đồng, nhưng không có sẵn một header HTTP chuẩn để diễn đạt mọi `source`/`asOf` nghiệp vụ. Trong response chứa nhiều nguồn, đặt **per-field/per-item metadata trong body** thường rõ ràng hơn.

| Chọn nơi đặt | Khi phù hợp | Rủi ro cần tránh |
| --- | --- | --- |
| Header HTTP chuẩn (`Date`, `ETag`, `Cache-Control`) | Hành vi giao thức, caching, validation | Gán nhầm nghĩa “độ mới dữ liệu nguồn”. |
| Header ứng dụng riêng | Metadata một giá trị áp dụng cho **toàn response**, ví dụ correlation ID | Proxy có thể loại bỏ; không hợp cho nhiều nguồn; phải tài liệu hóa và bảo vệ. |
| Object `dataQuality` trong JSON | Freshness, quality và provenance theo item/field | Schema lớn hơn; cần giới hạn key, không lộ kiến trúc nội bộ. |
| Endpoint metadata riêng | Truy vấn sâu audit/lineage dành cho client được phép | Thêm round-trip, rủi ro lệch thời điểm giữa dữ liệu và metadata. |

Nếu metadata nằm ở endpoint khác, nên hỗ trợ **snapshot ID hoặc version** để đảm bảo người dùng tra thông tin provenance của **đúng phiên bản dữ liệu** đã thấy.

## 8. Trường hợp biên trong hệ thống tổng hợp và đồng bộ

### 8.1. Nguồn đến muộn hoặc dữ liệu bị sửa hồi tố

Giả sử event ghi nhận tồn lúc `09:00Z`, nhưng đến `09:10Z` mới được đồng bộ. `ingestedAt` là `09:10Z`, còn `eventOccurredAt` là `09:00Z`. Nếu API đặt `asOf = ingestedAt` mà không giải thích, consumer có thể hiểu sai giá trị đã phản ánh mọi sự kiện đến `09:10Z`.

Một pipeline xử lý event đến muộn cần định nghĩa **watermark, cơ chế sửa lại kết quả, version của snapshot** và việc liệu `asOf` có thể lùi/tiến như thế nào. Đối với dữ liệu tài chính, còn có khác biệt giữa **thời điểm có hiệu lực nghiệp vụ** và **thời điểm hệ thống ghi nhận**, đôi khi cần cả hai.

### 8.2. Replica lag và failover

Read replica có thể đọc snapshot cũ hơn primary; failover có thể khiến nguồn đọc chuyển giữa các replica với độ trễ khác nhau. Nếu API đọc tuần tự nhận `snapshot 7842` rồi `7839`, consumer có thể thấy dữ liệu “đi lùi”.

Hợp đồng nên chọn:

- Chấp nhận eventual consistency với metadata version/as-of và hành vi rõ.
- Yêu cầu **monotonic reads** hoặc “read-your-writes” qua session/version nếu nghiệp vụ cần.
- Chuyển sang nguồn nhất quán hơn cho thao tác quyết định, có chi phí độ trễ và tải được tính trước.

Không mặc định rằng `generatedAt` tăng liên tục đồng nghĩa bản ghi nguồn cũng mới hơn. Khi cần so snapshot, **sequence/version theo nguồn đáng tin** có thể tốt hơn so timestamp không đồng bộ.

### 8.3. Dữ liệu một phần

Tổng hợp tồn 10 kho, chỉ 8 kho trả kết quả:

```json
{
  "sku": "SKU-101",
  "totalAvailableFromRespondingWarehouses": 42,
  "dataQuality": {
    "status": "partial",
    "respondingSources": 8,
    "expectedSources": 10,
    "missingSources": ["WH-DN", "WH-CT"],
    "generatedAt": "2026-11-27T09:00:05Z"
  }
}
```

Đây là **schema tổng hợp minh họa** với trạng thái `partial`, khác enum của response **một kho** ở phần trước. Không được trả `totalAvailable: 42` như thể đó là tổng của 10 kho. Tên trường `totalAvailableFromRespondingWarehouses` nói rõ phạm vi tính; nếu không thể trả `missingSources` vì bảo mật, ít nhất phải có mã coverage/quality đủ để consumer hiểu rằng dữ liệu chưa đủ.

Nếu công bố một trường `totalAvailable`, cần định nghĩa liệu trong trường hợp thiếu dữ liệu nó được **bỏ đi, null, hoặc trả partial theo tên khác**, không thay đổi ngữ nghĩa im lặng.

### 8.4. Fallback có thể thay đổi loại dữ liệu

Khi sổ cái kho offline, hệ thống có thể dùng một bản dự báo. Nếu body vẫn là `quantityType: "observed"` thì đó là **sai lệch hợp đồng**. Một fallback đúng phải ghi rõ `quantityType: "estimated"` hoặc trả cấu trúc estimate khác; đồng thời ghi **source** và **methodVersion** thực tế đã sử dụng.

Không nên gọi giá trị dự báo bằng tên trường mang cam kết “tồn thực” nếu consumer có thể dựa vào đó để nhận đơn ngay.

### 8.5. Snapshot nhất quán và kết quả truy vấn phân trang

Một API tổng hợp nhiều trang có thể trả page 1 ở snapshot `v10` và page 2 ở `v12`, dẫn tới phần tử bị lặp hoặc bị bỏ sót khi dữ liệu thay đổi giữa hai lần đọc.

Nếu nghiệp vụ cần tập kết quả ổn định, có thể công bố **snapshot/cursor token** liên kết tới phiên bản dữ liệu và thời hạn token. Token phải được quản lý quyền truy cập và tránh lộ dữ liệu. Không chỉ có `asOf` ở page 1 rồi giả định mọi trang sau tự cùng snapshot.

## 9. Nguồn gốc, quyền riêng tư và khả năng kiểm toán

Metadata provenance có thể hỗ trợ đối soát, nhưng cũng có thể tiết lộ thông tin:

- Tên host nội bộ, cấu trúc database, topology replication hoặc vendor chưa công bố.
- Định danh nhân viên đã nhập/chỉnh dữ liệu.
- Mã chứng từ, khách hàng hoặc địa điểm không thuộc quyền xem của caller.
- Chi tiết mô hình dự báo và nguồn dữ liệu kinh doanh nhạy cảm.

Vì vậy, **không trả toàn bộ lineage nội bộ mặc định**. Một thiết kế theo vai trò có thể cung cấp `source.system` logic và `asOf` cho client phổ thông, còn audit trail chi tiết chỉ cho tài khoản vận hành có quyền.

**Không tin metadata provenance đến từ request client** để phân quyền hay xác nhận tính đúng. Metadata nguồn nên được tạo từ pipeline đáng tin và lưu cùng version/snapshot; nếu cần bảo đảm liên tổ chức, có thể dùng kiểm tra chữ ký hoặc audit có bảo vệ theo mô hình rủi ro. Tránh ghi token hoặc dữ liệu cá nhân vào log chỉ để dễ truy vết.

## 10. Xử lý lỗi và chính sách consumer

### 10.1. Khi nào được sử dụng dữ liệu stale?

| Tác vụ consumer | Có thể dùng dữ liệu cũ không? | Quy tắc minh họa |
| --- | --- | --- |
| Hiển thị xu hướng tồn kho trên dashboard | Có thể, nếu hiển thị mốc as-of và cảnh báo | Không gắn nhãn “đang có” khi `status = stale`. |
| Gợi ý sản phẩm sắp hết hàng | Có thể với mức sai số được thỏa thuận | Ghi chú độ trễ; không tự chặn bán nếu nguồn chưa chắc chắn. |
| Quyết định có hiển thị nút “đặt hàng” | Tùy nghiệp vụ và chấp nhận rủi ro | Có thể hiển thị tham khảo, nhưng bước giữ hàng phải kiểm tra lại. |
| Thực hiện lệnh giữ hàng/trừ tồn | Không dựa riêng vào GET cũ | Dùng thao tác ghi có kiểm tra tồn và tính nhất quán. |
| Đối soát tài chính hoặc tính tiền cuối cùng | Thường cần nguồn/độ đúng được xác minh | Không dùng dữ liệu ước lượng không được hợp đồng cho phép. |
| Phân tích lịch sử đã đóng sổ | Có thể dùng snapshot cố định | Thể hiện phiên bản, thời điểm hiệu lực và chỉnh sửa hồi tố nếu có. |

**Độ mới yêu cầu là yêu cầu nghiệp vụ, không chỉ kỹ thuật cache.** Một dashboard có thể chấp nhận chậm vài phút; thao tác giữ hàng phải kiểm tra đúng tại thời điểm thực thi. Provider và consumer nên thống nhất ngân sách độ trễ và kế hoạch khi không đáp ứng được.

### 10.2. Không retry vô hạn để “ép dữ liệu mới”

Nếu API trả `503` do snapshot không đủ mới, gửi lại liên tục với tần suất cao có thể làm tăng tải nhưng không rút ngắn độ trễ đồng bộ. Consumer nên:

1. Kiểm tra `code` trong Problem Details và `Retry-After` nếu có.
2. Thực hiện backoff/jitter và giới hạn tổng deadline.
3. Chọn fallback `best-effort` **chỉ khi luồng nghiệp vụ cho phép**.
4. Nếu cần xác nhận tồn, gọi endpoint thao tác có bảo đảm nghiệp vụ thay vì cố tin vào `GET`.
5. Ghi nhận trạng thái tạm thời chưa xác định để người dùng và hệ thống vận hành biết.

### 10.3. Cách hiển thị sự không chắc chắn

Nếu giao diện nhận `status = stale` với `asOf = 08:40Z`, nên nói “Dữ liệu tồn kho cập nhật lần cuối lúc 08:40 UTC; có thể đã thay đổi” thay vì “Còn đúng 12 sản phẩm”. Nếu không có dữ liệu, hiển thị “Chưa xác định” thay vì “Hết hàng”.

Client không được tự suy `estimatedDelivery.expectedAt` là hạn cam kết pháp lý. Cách hiển thị phải phản ánh **loại dữ liệu và mức chắc chắn** đã được công bố.

## 11. Theo dõi chất lượng và SLO

Không thể vận hành một cam kết độ mới nếu không có đo lường. Một số chỉ số hữu ích:

| Chỉ số | Định nghĩa vận hành minh họa | Lợi ích |
| --- | --- | --- |
| **Data age** | `responseEvaluatedAt - asOf` theo nguồn đã thống nhất | Phát hiện dữ liệu nguồn quá cũ. |
| **Ingestion lag** | `ingestedAt - eventOccurredAt` nếu đồng hồ phù hợp | Phân biệt dữ liệu đến muộn và xử lý chậm. |
| **Processing lag** | `processedAt - ingestedAt` | Đo thời gian xử lý nội bộ. |
| **Freshness compliance** | Tỷ lệ request `strict` có snapshot đạt ngưỡng | Kiểm tra SLO được công bố. |
| **Completeness** | Số nguồn/record hợp lệ trên tổng dự kiến | Nhận diện dữ liệu thiếu một phần. |
| **Correction rate** | Tỷ lệ giá trị phải sửa sau đối soát | Đánh giá độ đúng của pipeline. |
| **Provenance coverage** | Tỷ lệ response đủ metadata nguồn/version cần thiết | Phát hiện response không truy vết được. |
| **Stale fallback rate** | Tỷ lệ response dùng dữ liệu cũ theo chính sách | Nhận biết sự phụ thuộc vào fallback tăng bất thường. |

SLO phải được định nghĩa theo **đối tượng, cửa sổ đo, phân vị hoặc tỷ lệ**, ví dụ “99% lần truy vấn `strict` trong tháng trả snapshot có `dataAge ≤ 30s`, khi nguồn khỏe, không bao gồm tác vụ bảo trì đã công bố” — chỉ là ví dụ, không phải cam kết của bài học. Nếu thực tế `strict` trả lỗi khi không đạt ngưỡng, cần đo riêng **tỷ lệ đáp ứng thành công yêu cầu freshness** để không làm báo cáo ảo bằng cách chỉ lấy mẫu những request 200.

Đo chất lượng không được dựa duy nhất vào `generatedAt` của API vì nó sẽ che mất lag của nguồn.

## 12. Ma trận kiểm thử hợp đồng

| ID | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| QUAL-01 | Nguồn tồn đủ mới, số nguyên đúng đơn vị | `200` với `unit=each`, `status=current`, `asOf` nguồn, provenance hợp lệ. |
| QUAL-02 | Snapshot được tạo 5 phút trước, API vừa dựng response | `generatedAt` mới nhưng `status=stale` theo ngưỡng; không đánh tráo với dữ liệu vừa đo. |
| QUAL-03 | Snapshot cũ, request `freshness=strict` | Không trả số cũ như `current`; lỗi và mã được công bố theo hợp đồng. |
| QUAL-04 | Snapshot cũ, request `best-effort` | Có thể trả số cũ kèm `stale`, `asOf` và lý do phù hợp. |
| QUAL-05 | Nguồn không trả số nào | `availableQuantity=null` hoặc response lỗi theo hợp đồng; **không tự gán 0**. |
| QUAL-06 | Tồn thực bằng 0 | Trả `0` và trạng thái dữ liệu phù hợp, phân biệt với unknown. |
| QUAL-07 | Replica lag và `asOf` đi lùi | Provider công bố/kiểm soát chính sách consistency; client không dùng `generatedAt` để suy version tăng. |
| QUAL-08 | Hai kho có `asOf` khác nhau | Metadata theo từng kho; aggregate không tuyên bố cùng snapshot nếu không có. |
| QUAL-09 | 2 trong 10 nguồn không phản hồi | `completeness/coverage` đúng; không trả tổng partial dưới nhãn tổng đầy đủ. |
| QUAL-10 | HTTP cache trả response có `Age` | Client hiểu `Age` là tuổi cached response, không thay thế `asOf` của dữ liệu. |
| QUAL-11 | `If-None-Match` khớp, origin trả `304` | Cache validation chính xác; không tự nâng timestamp nguồn. |
| QUAL-12 | JSON đo tiền/khối lượng có nhiều chữ số | Định dạng, scale, rounding, unit đúng hợp đồng; không gợi độ chính xác giả. |
| QUAL-13 | Giá trị nguồn là dự báo thay vì quan sát | Trả `kind=forecast` hoặc schema phù hợp; không gắn nhãn observed. |
| QUAL-14 | `asOf` ở tương lai do lệch đồng hồ | Phát hiện theo tolerance; không trả `current` thiếu căn cứ. |
| QUAL-15 | `generatedAt` có offset `+07:00`, `asOf` có `Z` | So sánh đúng thời gian tuyệt đối, không sai 7 giờ. |
| QUAL-16 | Consumer nhận trường `dataQuality.status` mới | Không tự coi trạng thái lạ là `current` để thực hiện nghiệp vụ nhạy cảm. |
| QUAL-17 | Caller tenant A truy cập thông tin lineage tenant B | Không lộ source record ID hoặc dữ liệu vượt quyền. |
| QUAL-18 | Snapshot ID tham chiếu bản cũ nhưng metadata mới | Phát hiện không nhất quán provenance/data, không đánh dấu dữ liệu đã kiểm chứng. |
| QUAL-19 | GET còn tồn, một client khác vừa đặt giữ hàng | Thao tác reservation vẫn kiểm tra tồn tại thời điểm ghi; không oversell do GET trước đó. |
| QUAL-20 | Pipeline mất event rồi sửa lại dữ liệu lịch sử | Version/as-of và chính sách correction rõ, consumer có thể đối soát. |

### 12.1. Mẫu tiêu chí chấp nhận

```text
AC-FRESH-01
Given snapshot inventory-ledger có asOf = 09:00:00Z
And   provider đánh giá lúc 09:00:20Z, ngưỡng current = 30 giây
When  client GET inventory với freshness=strict
Then  response có status = current và asOf chính xác của snapshot
And   availableQuantity có đơn vị/công thức theo hợp đồng

AC-FRESH-02
Given snapshot có asOf = 08:40:00Z và provider đánh giá lúc 09:00:00Z
When  client GET inventory với freshness=strict
Then  không trả số cũ dưới trạng thái current
And   trả lỗi với code FRESHNESS_REQUIREMENT_NOT_MET theo hợp đồng

AC-UNKNOWN-01
Given hệ thống nguồn offline và không có snapshot hợp lệ
When  client GET inventory theo chế độ cho phép biểu diễn unavailable
Then  availableQuantity = null, dataQuality.status = unavailable
And   không trả 0 hoặc giá trị ước đoán giả là observed
```

Cần đo side effect, log/trace, timestamps và snapshot thật trong môi trường kiểm thử, không chỉ kiểm tra vài trường JSON. Nếu có nhiều replica hoặc pipeline event, bổ sung test race, event đến trễ, failover và clock skew.

## 13. Bài tập tình huống và đáp án

### Tình huống 1 — API trả `generatedAt` rất mới

API trả `availableQuantity: 5`, `generatedAt = 09:00Z` nhưng dữ liệu được tổng hợp từ snapshot `asOf = 08:30Z`.

**Đáp án:** Response được **tạo mới**, nhưng **dữ liệu nguồn cũ 30 phút** tại 09:00Z. Client không thể dựa vào `generatedAt` để khẳng định tồn đủ mới. Provider cần công bố `asOf` và áp đúng trạng thái freshness.

### Tình huống 2 — Cảm biến gửi `27.123456 kg`

Thiết bị chỉ đo chính xác đến `0.1 kg` nhưng API trả sáu chữ số thập phân.

**Đáp án:** Đó là **độ chi tiết giả**. Contract cần mô tả resolution, sai số và cách làm tròn; không suy từ số chữ số sang accuracy.

### Tình huống 3 — Mất kết nối kho, API trả `0`

API chuyển lỗi `source_timeout` thành `availableQuantity: 0` vì không muốn frontend thấy null.

**Đáp án:** Làm sai ngữ nghĩa giữa **“hết hàng”** và **“không biết tồn”**. Nên trả null/trạng thái unavailable hoặc lỗi theo hợp đồng, để consumer quyết định phù hợp.

### Tình huống 4 — HTTP cache báo response vẫn fresh

Response có `Cache-Control: max-age=60` và `Age: 10`, nhưng `asOf` của dữ liệu nguồn đã cách hiện tại 20 phút.

**Đáp án:** HTTP cache freshness **khác** data freshness. Cache có thể còn được tái sử dụng theo rule HTTP, nhưng consumer cần xét mốc nguồn cho quyết định nghiệp vụ.

### Tình huống 5 — Tổng 10 kho chỉ có 8

API tính tổng trên 8 kho phản hồi và đặt tên trường `totalAvailable`, không báo missing.

**Đáp án:** Sai lệch phạm vi và completeness. Cần trả coverage, tên trường phản ánh “tổng nguồn có dữ liệu”, hoặc từ chối nếu contract yêu cầu đủ 10 kho.

### Tình huống 6 — Nguồn gốc là tên một hệ thống

API trả `source: "trusted"` mà không có ID/version hoặc quy trình đảm bảo.

**Đáp án:** Nhãn “trusted” tự khai không chứng minh provenance hay accuracy. Cần mã nguồn logic có kiểm soát, snapshot/version, quy tắc biến đổi và audit phù hợp quyền truy cập.

### Tình huống 7 — Client đọc được số 12 rồi đặt giữ hàng 12

GET trả số 12 từ snapshot mới, nhưng sau đó một client khác giữ 4 sản phẩm.

**Đáp án:** GET không khóa tài nguyên; reservation phải kiểm tra/giữ tồn nguyên tử theo hợp đồng. Freshness không bảo đảm kết quả của thao tác ghi sau đó.

### Tình huống 8 — `status=stale` nhưng màn hình chỉ hiển thị “Còn 12”

Frontend bỏ qua `dataQuality` vì đã parse được số.

**Đáp án:** Consumer đã mất ngữ nghĩa quan trọng. Cần trình bày as-of/cảnh báo và hạn chế quyết định không phù hợp; không coi một trường số hợp lệ là cam kết tồn hiện thời.

## 14. Checklist trước khi công bố API

1. **Định nghĩa trường**: `availableQuantity`, `amount`, `estimatedAt` hay `score` có ý nghĩa, đơn vị, phạm vi, null/default và công thức rõ chưa?
2. **Độ đúng và độ phân giải**: tài liệu có phân biệt quan sát thực, ước lượng, khoảng bất định, precision, rounding và phương pháp kiểm chứng không?
3. **Timestamp**: mỗi `asOf`/`observedAt`/`ingestedAt`/`generatedAt` có mốc nguồn, timezone và quy tắc lệch đồng hồ rõ không?
4. **Freshness policy**: có ngưỡng, cách đánh giá, chế độ strict/best-effort và phản hồi khi nguồn chậm không?
5. **Provenance**: source of truth, mã nguồn logic, snapshot/version và transformation có thể đối soát theo quyền không?
6. **Nhiều nguồn**: aggregate có phản ánh mốc riêng, watermark, completeness, lag và fallback không?
7. **HTTP metadata**: có phân biệt `Date`, `Age`, `Cache-Control`, `ETag` với độ mới **dữ liệu nghiệp vụ** không?
8. **Trường hợp biên**: số 0/null/unknown, stale, partial, clock skew, late event, failover, empty result và snapshot đi lùi được xử lý rõ chưa?
9. **Quyết định consumer**: dữ liệu nào chỉ để tham khảo, dữ liệu nào được phép tự động hóa, khi nào phải gọi thao tác ghi có xác nhận?
10. **Bảo mật và hiệu năng**: provenance có lộ hạ tầng/PII không; việc trả metadata có bị quá cỡ và tạo tải không cần thiết không?
11. **Tương thích**: thêm trường quality, đổi enum, thay công thức hay ngưỡng freshness có kế hoạch nâng cấp consumer không?
12. **Kiểm thử và vận hành**: có test mất nguồn, timeout, retry, độ trễ, chất lượng dữ liệu, SLO và đối soát theo snapshot không?

## Ghi nhớ

**Độ chính xác** trả lời dữ liệu có đúng nghĩa, đúng đơn vị, đáng tin và có mức bất định nào. **Độ mới** trả lời dữ liệu phản ánh thực tế tới thời điểm nào, không phải chỉ API đã tạo response lúc nào. **Nguồn gốc** trả lời dữ liệu đến từ đâu, do ai chịu trách nhiệm và đã được biến đổi qua những bước nào.

Một API tích hợp đáng tin cậy không chỉ trả `200` với trường dữ liệu có kiểu đúng; nó giúp consumer biết **có thể dùng dữ liệu ấy để ra quyết định nào**, khi nào phải kiểm tra lại và làm gì nếu dữ liệu stale, partial hoặc unavailable. Khi các giới hạn này được ghi rõ trong schema, metadata, chính sách lỗi và tiêu chí kiểm thử, provider và consumer có thể phối hợp an toàn, đo được chất lượng và nâng cấp mà không biến một con số “có vẻ đúng” thành sai sót nghiệp vụ.
