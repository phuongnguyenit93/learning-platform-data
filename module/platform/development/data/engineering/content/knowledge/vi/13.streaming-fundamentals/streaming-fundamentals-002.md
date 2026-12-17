# Thiết kế sự kiện với định danh, khóa và thời điểm nghiệp vụ

Một payload có đủ cột chưa chắc đã là một sự kiện dùng được trong streaming. Khi cùng payload được gửi lại, consumer cần biết đó là retry hay một lần phát sinh mới. Khi hai thay đổi của cùng đơn hàng đến lệch thứ tự, hệ thống cần biết trạng thái nào mới hơn. Khi một điều chỉnh được ghi nhận hôm nay nhưng có hiệu lực từ hôm qua, bảng tổng hợp phải biết đang trả lời theo thời điểm nào.

Thiết kế sự kiện vì thế cần một hợp đồng rõ về sự kiện đã xảy ra, danh tính, thực thể liên quan, cách định tuyến và các trục thời gian. Bài này xây dựng hợp đồng đó để tiếp nhận vào raw, xử lý streaming, dựng warehouse/lakehouse và cung cấp đầu vào có thể giải thích cho Spark, dbt cùng quy trình DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt event ID, business key, routing key, entity version và mã lần giao nhận.
- Thiết kế một envelope đủ để chống xử lý lặp, phân biệt xung đột và truy vết.
- Chọn khóa định tuyến theo yêu cầu thứ tự và mô hình xử lý.
- Phân biệt occurred time, effective time, thời điểm nguồn ghi nhận và thời điểm nền tảng tiếp nhận.
- Giải thích cách retry, replay, dữ liệu muộn và điều chỉnh hồi tố ảnh hưởng trạng thái hiện hành và lịch sử.
- Viết quy tắc kiểm tra hợp đồng và tiêu chí chấp nhận trước khi mở một luồng sự kiện.

Tên trường và cấu trúc JSON trong bài là quy ước minh họa, không phải schema bắt buộc của một sản phẩm hay tiêu chuẩn cụ thể.

## 2. Trước khi chọn trường, xác định sự kiện diễn tả điều gì

### 2.1. Sự kiện là một khẳng định đã được xác nhận

Một sự kiện có thể khẳng định đơn hàng đã được tạo, số tiền đã được điều chỉnh hoặc trạng thái đã chuyển sang hủy. Nó khác một yêu cầu “hãy tạo đơn hàng”, vì yêu cầu còn có thể bị từ chối.

Một request/command có thể tạo nhiều sự kiện. Ngược lại, nhiều lần gửi cùng request có thể được nguồn xử lý thành một lần thay đổi theo cơ chế idempotency riêng. Không dùng một ID duy nhất cho tất cả request, event và lần giao nhận nếu chúng đại diện những đối tượng khác nhau.

Tên như `order.created` hoặc `order.cancelled` có ích khi ý nghĩa, điều kiện phát sinh và chủ thể có thẩm quyền đều rõ. Chỉ đổi tên từ `update` sang `event` không làm payload có semantics đầy đủ.

### 2.2. Phân biệt sự kiện thay đổi và ảnh trạng thái

Có ba kiểu thông tin thường gặp:

| Kiểu | Ví dụ | Cách consumer có thể dùng |
|---|---|---|
| Khẳng định hành động nghiệp vụ | Đơn hàng đã bị hủy | Dựng lịch sử hành động hoặc kích hoạt quy trình |
| Thay đổi dạng delta | Số tiền giảm 20000 VND | Cộng/trừ nếu có thứ tự và chống lặp phù hợp |
| Ảnh trạng thái sau thay đổi | Version 2 có tổng 180000 VND, ACTIVE | Thay trạng thái hiện hành theo version có thẩm quyền |

Một event có thể mang cả loại hành động và ảnh `after` trong phạm vi được định nghĩa. Nhưng ảnh `after` không tự là một khoản phát sinh để cộng vào tổng giao dịch.

Ví dụ đơn hàng có ảnh lần đầu 200000, lần sau 180000. Cộng hai ảnh thành 380000 không diễn tả tổng giá trị hiện hành. Nếu muốn đo giá trị điều chỉnh, cần dữ kiện và quy tắc riêng về chênh lệch, không suy mọi payload số tiền đều là delta.

### 2.3. Hợp đồng cần nêu mức đầy đủ của payload

Nếu ảnh `after` chỉ có hai cột thay đổi, consumer không được coi những cột vắng là đã bị xóa. Nếu ảnh `after` là toàn bộ trạng thái cần cho một projection, phải ghi rõ danh sách trường và ý nghĩa của null.

Khả năng áp version mới dù version trước đến muộn phụ thuộc kiểu payload. Ảnh đầy đủ có thể đủ cho một bảng hiện hành; delta thiếu phần trước có thể không áp dụng được. Dù bảng hiện hành dựng được, lịch sử hoặc tác vụ cần mọi hành động vẫn có thể chưa đầy đủ.

## 3. Các loại định danh không thay thế nhau

### 3.1. Event ID nhận diện một sự kiện logic

Event ID nên ổn định qua các lần gửi lại cùng sự kiện đã được xác nhận. Nếu lần đầu timeout và producer retry, consumer cần nhận ra vẫn là sự kiện đó.

Phạm vi duy nhất phải được nêu rõ. Trong bài dùng cặp:

```text
(source_system, event_id)
```

Nếu nguồn chỉ bảo đảm ID trong tenant hoặc generation riêng, khóa nhận diện phải bao gồm phạm vi đó. Khi gộp môi trường, nguồn hoặc lịch sử được tạo lại, cần bảo đảm namespace không va chạm.

Không yêu cầu ID có thể đoán thứ tự thời gian. Dù chọn UUID, chuỗi có cấu trúc hay số do nguồn cấp, consumer chỉ được dựa vào bảo đảm được công bố, không tự suy thứ tự nghiệp vụ từ cách sắp chữ của ID.

### 3.2. Business key nhận diện thực thể

`order_id = O100` nhận diện một đơn hàng, không phải một lần thay đổi của đơn hàng đó. Nhiều event ID hợp lệ có thể cùng business key.

Nếu O100 có thể tồn tại ở nhiều tenant, business key cần thêm tenant. Nếu nhiều hệ thống độc lập cùng dùng O100, cần thêm nguồn hoặc một mã chủ thực sự đã được quản trị.

Quy tắc ví dụ:

```text
Entity key = (source_system, tenant_id, entity_type, entity_id)
```

Không deduplicate mọi sự kiện chỉ theo `order_id`: cách đó có thể giữ lần tạo rồi bỏ hết điều chỉnh và hủy về sau.

### 3.3. Entity version biểu diễn tiến trình của một thực thể

Trong một hợp đồng có nguồn cấp version có thẩm quyền, version 3 của O100 mới hơn version 2 của O100. Nhưng version 3 của O100 không tự mới hơn version 2 của O200 theo một trục toàn hệ thống.

Version cần có phạm vi, quy tắc tăng, xử lý tạo lại thực thể và điều kiện reset rõ. Nếu nhiều writer tự cấp version không phối hợp, một số nguyên trong payload không tự tạo được thứ tự đáng tin cậy.

Không nhầm `entity_version` với `schema_version`: một bên diễn tả phiên bản trạng thái thực thể, bên kia diễn tả cách đọc cấu trúc dữ liệu.

### 3.4. Delivery ID nhận diện một lần giao nhận

Một sự kiện có thể được giao nhiều lần, qua retry hoặc replay. Các lần đó có thể có `delivery_id`, thời điểm nhận hoặc raw path khác nhau nhưng cùng event ID.

Ngược lại, hai sự kiện nghiệp vụ độc lập có thể có payload giống hệt nhau. Ví dụ hai lần đo nhiệt độ riêng biệt cùng giá trị không tự là duplicate. Hash payload đơn lẻ không đủ phân biệt chúng.

### 3.5. Correlation và causation phục vụ giải thích quan hệ

`correlation_id` có thể nối nhiều sự kiện trong một luồng nghiệp vụ. `causation_id` có thể chỉ request hoặc sự kiện dẫn đến sự kiện hiện tại theo quy ước hệ thống.

Nhiều sự kiện cùng correlation ID vẫn là nhiều sự kiện. Không dùng correlation ID làm khóa dedup chỉ vì nó xuất hiện ở mọi message trong một giao dịch nghiệp vụ.

| Trường | Trả lời câu hỏi |
|---|---|
| event_id | Đây là sự kiện logic nào? |
| entity_id và phạm vi | Đây là thay đổi của thực thể nào? |
| entity_version | Đây là phiên bản nào của thực thể trong phạm vi có thẩm quyền? |
| delivery_id | Đây là lần tiếp nhận/giao nhận nào? |
| correlation_id | Sự kiện thuộc luồng liên quan nào? |
| causation_id | Điều gì được ghi nhận là nguyên nhân trực tiếp theo hợp đồng? |
| schema_version | Cần đọc payload theo cấu trúc và nghĩa nào? |

## 4. Retry, replay và tính bất biến của danh tính

### 4.1. Cấp ID cho sự kiện, không cấp lại theo mỗi lần gửi

Một cách tổ chức là nguồn tạo event ID khi xác nhận thay đổi, giữ sự kiện đã hình thành và dùng lại ID khi phát lại. Nếu dùng outbox hoặc cơ chế tương đương, cần thiết kế ranh giới ghi trạng thái nghiệp vụ và sự kiện để tránh có một bên mà thiếu bên kia.

Cơ chế cụ thể phụ thuộc nguồn. Việc thêm cột `event_id` vào JSON không tự bảo đảm ghi và phát nguyên tử, cũng không giải quyết một producer có thể mất sự kiện trước khi gửi.

Không tạo ID mới ở từng lần retry rồi mong consumer nhận ra duplicate bằng amount và timestamp. Hai sự kiện thật có thể trùng những giá trị đó.

### 4.2. Replay giữ lại danh tính gốc

Khi replay cùng sự kiện từ raw, giữ event ID, version, thời điểm nguồn và payload logic ban đầu. Có thể thêm `replay_run_id` và thông tin lần giao nhận mới ở metadata vận hành.

Nếu replay để chạy một quy tắc biến đổi mới, version của quy tắc đầu ra có thể đổi; điều đó không tự làm sự kiện nguồn trở thành một sự kiện mới.

Nếu nguồn phát hiện dữ kiện đã sai, cần một sự kiện sửa có danh tính mới và quan hệ tham chiếu phù hợp. Không sửa âm thầm payload của event ID cũ để lịch sử cùng ID có hai nghĩa khác nhau.

### 4.3. Cùng ID nhưng nội dung khác là xung đột

Quy tắc nhận diện có thể là:

```text
ID mới hợp lệ → lưu và xử lý theo hợp đồng
ID cũ, nội dung logic tương ứng → giao nhận lặp
ID cũ, nội dung logic mâu thuẫn → xung đột cần điều tra
```

So sánh phải loại những metadata lần giao nhận được phép đổi, chẳng hạn `ingested_at` và `delivery_id`. Không coi một lần retry là xung đột chỉ vì nó đến sau vài giây.

Nếu dùng hash, phải xác định phần dữ liệu được hash, cách canonical hóa và xử lý tương thích schema. Một hash không cứu được thiết kế đã loại các trường quan trọng trước khi tính.

### 4.4. Dedup có phạm vi thời gian và trạng thái

Một bộ nhớ dedup chỉ giữ ID trong khoảng hữu hạn có thể không nhận ra replay quá cũ. Cần phối hợp chính sách replay, retention, ledger hoặc cách ghi trạng thái chống lặp theo yêu cầu.

Với current state, entity version có thể ngăn một ảnh cũ ghi đè ảnh mới ngay cả khi ID đã hết thời gian giữ. Nhưng version không tự ngăn một side effect như gửi thông báo bị lặp, cũng không thay sự đầy đủ của lịch sử sự kiện.

## 5. Thiết kế khóa cho định tuyến và xử lý

### 5.1. Routing key phục vụ một mục tiêu cụ thể

Nếu muốn mọi thay đổi của một đơn hàng đi cùng miền thứ tự, có thể dùng entity key của đơn hàng làm routing key, khi nền tảng và cấu hình hỗ trợ cách ánh xạ đó.

Nếu dùng customer ID để gom mọi hoạt động của khách hàng, nhiều đơn hàng của cùng khách sẽ cùng phạm vi định tuyến. Điều đó có thể hợp với một mô hình theo khách nhưng tạo tải lệch nếu có khách quá lớn.

Không có một khóa tối ưu cho mọi phép join và aggregate. Chọn khóa từ yêu cầu thứ tự, mức song song, cách ghép state và phân bố tải; các bước xử lý sau có thể cần repartition riêng.

### 5.2. Cùng key chưa đủ tạo thứ tự nghiệp vụ

Khả năng giữ thứ tự thường có phạm vi theo partition/tuyến và phụ thuộc producer, broker, retry, consumer cùng cách xử lý song song. Key giống nhau không tự sắp lại version 2 và 3 nếu nguồn đã phát chúng ngược thứ tự.

Nếu nhiều producer cùng viết một thực thể, cần biết ai cấp version và ai quyết định thứ tự. Nếu có backfill/replay đi đường khác, phải biết cách hợp nhất với luồng live.

Một bảo đảm thứ tự trên broker cũng không tự giữ nguyên tới bảng đích nếu các task ghi đích hoàn tất lệch thứ tự. Bảng hiện hành cần quy tắc version/commit phù hợp.

### 5.3. Chuẩn hóa khóa ghép mà không gây va chạm

Ghép tùy ý `tenant + order_id` có thể tạo cùng chuỗi cho hai cặp khác nhau. Dùng quy tắc serialization rõ, chẳng hạn mảng có thứ tự, encoding và cách escape được định nghĩa.

Ví dụ minh họa cho routing key:

```json
["SHOP_A", "T01", "order", "O100"]
```

Mảng trên chỉ là quy ước của bài. Khi triển khai, phải thống nhất byte encoding, chữ hoa/thường, khoảng trắng, kiểu dữ liệu và normalization. Hai producer tạo byte key khác nhau có thể bị định tuyến khác dù con người đọc thấy cùng một mã.

Không tự xóa số 0 đầu, trim hoặc đổi chữ hoa/thường của business key nếu hợp đồng định danh không cho phép. Mã `0012` không mặc định giống số 12.

### 5.4. Null key và thay đổi chiến lược khóa

Một event thiếu key bắt buộc cần được giữ raw và xử lý theo chính sách lỗi/đối soát. Gán key ngẫu nhiên để vượt bước kiểm tra có thể phá dedup, thứ tự và join.

Khi thay routing key hoặc số miền phân phối, cần kế hoạch xử lý state cũ, dữ liệu đang bay và các writer còn dùng cấu hình cũ. Không coi thay cấu hình định tuyến là một thay đổi chỉ ảnh hưởng hiệu năng nếu logic phụ thuộc thứ tự.
## 6. Thiết kế các trục thời gian

### 6.1. Occurred time: thay đổi được xác nhận đã xảy ra khi nào

`occurred_at` cần có định nghĩa nghiệp vụ cụ thể, chẳng hạn lúc hệ thống đơn hàng xác nhận chuyển trạng thái. Nó không mặc định là lúc thiết bị bắt đầu thao tác, lúc người dùng mở màn hình hay lúc consumer nhận message.

Nếu sự kiện đến từ một thiết bị có đồng hồ không tin cậy, cần lưu nguồn gốc và mức tin cậy của timestamp. Không đặt tên `occurred_at` cho thời gian ingest chỉ vì nguồn không cung cấp thời điểm nghiệp vụ.

### 6.2. Effective time: thay đổi có hiệu lực từ khi nào

Một điều chỉnh được phê duyệt lúc 10:09 có thể có hiệu lực từ 10:03. Trong hợp đồng này:

```text
occurred_at = 10:09, thời điểm xác nhận điều chỉnh
business_effective_at = 10:03, thời điểm điều chỉnh được quy định có hiệu lực
```

Hai trường không mâu thuẫn nếu nghiệp vụ cho phép hồi tố. Không ép effective time bằng occurred time để đơn giản hóa xử lý rồi làm mất ý nghĩa điều chỉnh.

Ngược lại, không tự bịa effective time cho loại sự kiện không có khái niệm đó. Hợp đồng cần nói trường có bắt buộc không, có giá trị mặc định hợp lệ không và ai có quyền xác định nó.

### 6.3. Recorded, ingested và processed time

`source_recorded_at` có thể diễn tả lúc nguồn ghi bền vững sự kiện theo định nghĩa đã chọn. `ingested_at` diễn tả một mốc tiếp nhận của nền tảng. `processed_at` diễn tả một mốc xử lý cụ thể.

Các trường này cần xác định đúng thành phần ghi và ranh giới: nhận ở gateway, broker chấp nhận hay raw commit là những thời điểm khác nhau. Nếu cần cả ba, đặt tên và định nghĩa riêng.

Thời điểm ingest có thể khác qua mỗi delivery. Thời điểm nguồn của cùng một event logic phải được giữ theo hợp đồng bất biến, không thay thành thời gian hiện tại khi replay.

### 6.4. Event time cho một phép tính là một lựa chọn

Một phép đếm hành động phê duyệt theo phút có thể dùng `occurred_at`. Một bảng hiệu lực hợp đồng có thể dùng `business_effective_at`. Một dashboard sức khỏe pipeline dùng các mốc ghi nhận/tiếp nhận để đo độ trễ.

Không đặt một trường chung `timestamp` rồi để từng consumer tự đoán. Cũng không dùng thứ tự theo effective time để chọn version hiện hành nếu source version mới có quyền điều chỉnh quá khứ.

Watermark và chính sách dữ liệu muộn phụ thuộc trục thời gian được chọn, đặc điểm nguồn và cơ chế engine. Chọn event time không tự tạo chính sách xử lý late event.

### 6.5. Múi giờ, ngày nghiệp vụ và độ chính xác

Dùng biểu diễn timestamp có offset hoặc thông tin múi giờ rõ; chuyển về một chuẩn so sánh thống nhất trong xử lý, đồng thời giữ ngữ cảnh cần để xác định ngày nghiệp vụ.

Ví dụ:

```text
2026-06-15T10:04:00+07:00 = 2026-06-15T03:04:00Z
2026-06-15T00:05:00+07:00 = 2026-06-14T17:05:00Z
```

Ở ví dụ thứ hai, ngày lịch theo offset +07:00 là 15/06, còn ngày UTC là 14/06. Nếu báo cáo dùng ngày nghiệp vụ tại +07:00, không lấy ngày UTC để chia kỳ mà không chuyển đổi đúng quy tắc.

Nếu dùng tên vùng thời gian, cần giữ quy tắc lịch áp dụng cho vùng và thời điểm liên quan. Khi chuyển qua hệ thống có độ chính xác timestamp thấp hơn, phải biết có làm mất thứ tự hoặc giá trị cần đối soát không. Timestamp có thể trùng nhau và không tự là khóa duy nhất.

## 7. Một envelope tự chứa

Ví dụ dưới mô tả một điều chỉnh đơn hàng trong tình huống học tập ở phần sau:

```json
{
  "event_id": "EVT-202",
  "event_type": "order.amount_adjusted",
  "schema_version": 1,
  "source_system": "SHOP_A",
  "tenant_id": "T01",
  "entity_type": "order",
  "entity_id": "O200",
  "entity_version": 2,
  "occurred_at": "2026-06-15T10:09:00+07:00",
  "business_effective_at": "2026-06-15T10:03:00+07:00",
  "source_recorded_at": "2026-06-15T10:09:00.100+07:00",
  "correlation_id": "FLOW-200",
  "causation_id": "REQUEST-ADJUST-200",
  "data": {
    "after": {
      "status": "ACTIVE",
      "order_total_amount": 100000,
      "currency": "VND"
    },
    "reason_code": "APPROVED_PRICE_ADJUSTMENT"
  }
}
```

Hợp đồng ví dụ quy định:

- Cặp `(source_system, event_id)` nhận diện duy nhất event logic trong bộ dữ liệu này.
- Entity key gồm nguồn, tenant, loại thực thể và entity ID.
- Nguồn cấp entity version tăng và không tái sử dụng trong vòng đời đơn hàng của tình huống.
- `after` chứa đủ ba trường status, tổng đơn hàng và currency cho projection hiện hành đang học; nó không khẳng định chứa mọi thuộc tính của đơn hàng thật.
- Amount là số nguyên VND; không có số lẻ và không có quy đổi tiền tệ trong bộ này.
- `source_recorded_at` là lúc nguồn giả định ghi bền vững sự kiện. `occurred_at` là lúc quyết định điều chỉnh được xác nhận.
- Điều chỉnh có hiệu lực hồi tố từ 10:03 theo dữ kiện được nguồn cung cấp.

Metadata của một lần tiếp nhận có thể được đặt ở lớp bao ngoài hoặc cột raw riêng:

```json
{
  "delivery_id": "DELIVERY-7",
  "ingested_at": "2026-06-15T10:09:02+07:00",
  "replay_run_id": null,
  "event_reference": ["SHOP_A", "EVT-202"]
}
```

Trong tình huống này `ingested_at` là mốc raw ghi thành công delivery đó. Không đưa metadata này vào phần nội dung bất biến khi so cùng event ID. Khi triển khai, có thể cần thêm vị trí transport, raw reference và thông tin xác minh theo giao thức thực tế.

## 8. Tình huống có retry, lệch thứ tự và hồi tố

### 8.1. Phạm vi dữ kiện

Tất cả dữ liệu sau là giả định học tập. Có một nguồn SHOP_A, tenant T01, hai đơn hàng O100 và O200. Mọi thời điểm là ngày 15/06/2026 theo offset +07:00; amount dùng VND nguyên.

Mỗi version trong tình huống tương ứng đúng một event logic có ảnh `after` đầy đủ cho projection ở mục 7. Không có thanh toán, hoàn tiền, nhiều loại tiền hoặc giao dịch liên thực thể. CANCELLED nghĩa đơn hàng không được tính vào tổng giá trị đơn ACTIVE; nó không có nghĩa đã hoàn tiền.

Dữ kiện cho phép delivery đến lệch entity version. Không giả định một producer và đường transport duy nhất đã bảo đảm phát theo version. Nếu hệ thống thật cam kết thứ tự version nhưng tạo lịch này, đó là một vi phạm cần điều tra, không phải bằng chứng broker tự đảo mọi message.

### 8.2. Năm sự kiện logic

| Event ID | Entity | Version | Loại | Occurred | Effective | Trạng thái sau | Amount |
|---|---|---:|---|---|---|---|---:|
| EVT-101 | O100 | 1 | order.created | 10:00 | 10:00 | ACTIVE | 200000 |
| EVT-102 | O100 | 2 | order.amount_adjusted | 10:04 | 10:04 | ACTIVE | 180000 |
| EVT-103 | O100 | 3 | order.cancelled | 10:05 | 10:05 | CANCELLED | 180000 |
| EVT-201 | O200 | 1 | order.created | 10:02 | 10:02 | ACTIVE | 90000 |
| EVT-202 | O200 | 2 | order.amount_adjusted | 10:09 | 10:03 | ACTIVE | 100000 |

EVT-202 giữ occurred time 10:09 dù effective time là 10:03. Không thay thời điểm xảy ra quyết định bằng thời điểm có hiệu lực.

### 8.3. Bảy lần tiếp nhận raw

| Delivery | Ingested | Event ID | Điều đáng chú ý |
|---|---|---|---|
| D1 | 10:00:02 | EVT-101 | Lần đầu thấy O100 v1 |
| D2 | 10:02:03 | EVT-201 | Lần đầu thấy O200 v1 |
| D3 | 10:05:02 | EVT-103 | O100 v3 đến trước v2 |
| D4 | 10:06:00 | EVT-102 | O100 v2 đến muộn |
| D5 | 10:06:03 | EVT-102 | Retry cùng event, cùng nội dung logic |
| D6 | 10:07:00 | EVT-101 | Replay của event cũ |
| D7 | 10:09:02 | EVT-202 | Điều chỉnh O200 có hiệu lực hồi tố |

Có bảy delivery nhưng chỉ năm event logic. Số đơn hàng là hai. Không dùng một phép COUNT không có định nghĩa để thay cả ba đại lượng.

### 8.4. Kỳ vọng bảng hiện hành

Projection hiện hành của bài chọn ảnh có entity version lớn nhất đã được xác nhận cho từng entity key. Nó không tạo side effect bên ngoài và không cần cộng delta để tái dựng các trường đang học.

| Sau delivery | O100 hiện hành | O200 hiện hành | Tổng amount của đơn ACTIVE |
|---|---|---|---:|
| D1 | v1 ACTIVE 200000 | Chưa biết | 200000 |
| D2 | v1 ACTIVE 200000 | v1 ACTIVE 90000 | 290000 |
| D3 | v3 CANCELLED 180000 | v1 ACTIVE 90000 | 90000 |
| D4 | Giữ v3 CANCELLED 180000 | v1 ACTIVE 90000 | 90000 |
| D5 | Không đổi | Không đổi | 90000 |
| D6 | Không đổi | Không đổi | 90000 |
| D7 | v3 CANCELLED 180000 | v2 ACTIVE 100000 | 100000 |

D4 vẫn bổ sung một event logic chưa có vào lịch sử duy nhất; việc nó không đổi current state không có nghĩa được xóa khỏi lịch sử. D5 và D6 là giao nhận lặp đã có event ID tương ứng.

Nếu chọn “bản nhận sau cùng” thay vì source version, D4 có thể làm O100 quay từ CANCELLED v3 về ACTIVE v2. Nếu dedup theo entity ID, D3 có thể bị bỏ chỉ vì O100 đã tồn tại. Hai lỗi xuất phát từ nhầm vai trò của thời điểm nhận và khóa.

## 9. Tách lịch sử delivery, lịch sử sự kiện và current state

### 9.1. Raw giữ bằng chứng giao nhận

Raw có thể giữ cả bảy delivery với metadata lần tiếp nhận. Điều này giúp điều tra retry, replay, độ trễ và payload ban đầu, theo chính sách quyền/retention đã xác định.

Không xóa bằng chứng lỗi chỉ để số event raw bằng số event duy nhất. Nhưng cũng không gọi mọi dòng raw là một lần phát sinh nghiệp vụ mới.

### 9.2. Lịch sử sự kiện chuẩn hóa nhận diện event logic

Lớp chuẩn hóa có thể giữ năm event duy nhất theo event key, cùng trạng thái kiểm tra và liên kết tới các delivery. Khi ID lặp, xác minh nội dung logic trước khi gộp.

Quy tắc dedup và ghi phải đủ an toàn với worker song song. Hai task cùng kiểm tra “chưa có ID” rồi cùng append vẫn có thể tạo bản sao nếu đích không có cơ chế phối hợp tương ứng.

Không dùng điều kiện “chỉ đọc thời gian ingest lớn hơn lần chạy trước” làm toàn bộ logic chống lặp và cập nhật. Replay, dữ liệu vừa được sửa lỗi hoặc quá trình chạy lại có thể cần xử lý phạm vi đã nhận trước đó.

### 9.3. Current state áp theo quy tắc riêng

Mã giả dưới chỉ minh họa ảnh đầy đủ của tình huống, không phải API của một engine:

```text
Chuẩn hóa và xác minh event key, entity key, schema, timestamp, version
Lưu/đối chiếu sự kiện duy nhất theo event key
Nếu cùng event key có nội dung mâu thuẫn:
  giữ xung đột và chặn/xử lý theo hợp đồng
Nếu event mới hợp lệ:
  đọc trạng thái hiện hành của entity theo cơ chế ghi có phối hợp
  nếu chưa có state hoặc incoming version lớn hơn current version:
    áp ảnh after theo phạm vi projection
  nếu incoming version nhỏ hơn current version:
    không hạ current state; vẫn giữ lịch sử event hợp lệ
  nếu version bằng nhau nhưng danh tính/nội dung không đúng hợp đồng:
    không chọn ngẫu nhiên theo thời điểm nhận; điều tra xung đột
```

Hợp đồng của một hệ thống khác có thể cho phép nhiều event trong cùng entity version. Khi đó cần quy tắc phân biệt/sequence tương ứng; không áp mù điều kiện “version bằng nhau là lỗi” của tình huống một event mỗi version.

### 9.4. Khoảng version thiếu vẫn có ý nghĩa

Sau D3, current state đủ ba trường để biết O100 đã hủy. Tuy nhiên, lịch sử chưa có version 2 cho tới D4. Consumer cần mọi hành động hoặc tính thời gian ở từng trạng thái chưa được coi là đầy đủ.

Nếu payload là delta, áp version 3 khi thiếu version 2 có thể không dựng được trạng thái đúng. Cần buffer, yêu cầu phát lại hoặc một đường lấy ảnh phù hợp theo thiết kế.

Không dùng khả năng dựng một projection hiện hành để khẳng định mọi sản phẩm lịch sử đã đủ. Trạng thái hoàn tất cần gắn với loại dữ liệu và điều kiện của từng consumer.

## 10. Hồi tố và hai câu hỏi về lịch sử

### 10.1. “Có hiệu lực khi nào” khác “ta biết khi nào”

Với EVT-202, nguồn xác nhận điều chỉnh lúc 10:09, raw nhận lúc 10:09:02 nhưng hiệu lực là 10:03. Có ít nhất hai câu hỏi hợp lệ:

- Theo toàn bộ dữ kiện cuối cùng đã nhận trong bộ này, trạng thái có hiệu lực lúc 10:04 là gì?
- Tại một thời điểm xử lý trước khi EVT-202 đến, nền tảng đã biết trạng thái nào?

Câu trả lời có thể khác nhau mà không mâu thuẫn. Cần giữ đủ effective time, nguồn gốc quyết định và thời điểm ghi nhận nếu sản phẩm phải trả lời cả hai.

### 10.2. Ví dụ ở mốc 10:04

Giả sử nhìn lại bằng đầy đủ năm event của bộ dữ liệu và áp quy tắc hiệu lực theo nguồn: lúc 10:04, O100 đã có điều chỉnh về 180000 và chưa hủy; O200 có điều chỉnh hồi tố về 100000 từ 10:03. Tổng đơn ACTIVE theo cách nhìn này là 280000 VND.

Nhưng tại 10:04:59 theo đồng hồ tiếp nhận raw, nền tảng mới có D1 và D2. Nếu dựng current projection chỉ từ những event đã nhận khi đó, nó biết O100 200000 và O200 90000, tổng 290000 VND. Chưa biết không đồng nghĩa sự kiện tương lai sẽ không điều chỉnh cách hiểu quá khứ.

Đây là hai phép đọc có điều kiện rõ của dữ liệu giả định. Một hệ thống thực tế cần thêm quy tắc giải quyết nhiều điều chỉnh hiệu lực chồng nhau, phạm vi trường và quan hệ version; chỉ lưu hai timestamp chưa tự tạo được mô hình lịch sử đúng.

### 10.3. Lựa chọn trục thời gian làm đổi phép tổng hợp

Nếu đếm số hành động đã xác nhận trong phút 10:09 theo occurred time, EVT-202 thuộc phút 10:09. Nếu dựng trạng thái có hiệu lực từ 10:03, nó tác động lịch sử ở mốc 10:03.

Không sửa occurred time để ép sự kiện rơi vào một window đã đóng. Thay vào đó cần chính sách cập nhật lại kết quả, phát correction, dựng lại phạm vi hoặc phản ánh trạng thái dữ liệu muộn theo hợp đồng sản phẩm.

Đối với báo cáo tài chính hoặc chỉ tiêu nghiệp vụ có quy tắc riêng, phải xác định đúng nguồn thẩm quyền và quy tắc kỳ; ví dụ đơn ACTIVE ở đây chỉ là chỉ tiêu trạng thái học tập.
## 11. Schema giữ cả cấu trúc lẫn ý nghĩa

### 11.1. Kiểm tra được parse chưa đủ

Một message có thể đúng JSON nhưng thiếu entity key, dùng timestamp không có ngữ cảnh, amount sai đơn vị hoặc event type không phù hợp với trạng thái. Hợp đồng cần kiểm tra các bất biến nghiệp vụ trong phạm vi dữ liệu.

| Nhóm kiểm tra | Ví dụ của bài |
|---|---|
| Danh tính | Event ID và source system không rỗng; đúng namespace |
| Thực thể | Entity type là order; tenant và entity ID đủ theo khóa |
| Version | Có kiểu và phạm vi đúng quy tắc nguồn; không tự reset |
| Thời gian | Timestamp đọc được, có offset/ngữ cảnh, đúng định nghĩa trường |
| Payload | after có đủ status, order_total_amount, currency cho projection |
| Miền giá trị | Status nằm trong tập được hỗ trợ; amount theo quy tắc loại event |
| Tương thích | Event type/schema version được reader hiểu đúng nghĩa |
| Bất biến nhận diện | Cùng event key không có nội dung logic mâu thuẫn |

Không đổi amount thiếu thành 0 hoặc đổi timestamp lỗi thành now để vượt kiểm tra. Các phép thay đó tạo dữ kiện mới mà nguồn chưa khẳng định.

### 11.2. Missing, null và giá trị rỗng có thể khác nhau

Một trường không xuất hiện có thể nghĩa producer cũ chưa hỗ trợ, ảnh chỉ gửi phần thay đổi hoặc dữ liệu bị lỗi. Null có thể nghĩa chưa biết, không áp dụng hoặc yêu cầu xóa, tùy hợp đồng.

Không tự coi thiếu `status` trong một patch là đơn hàng bị hủy. Cũng không coi null business key là một thực thể chung cho mọi bản ghi lỗi.

Nếu có fallback thời gian, phải nêu rõ trường gốc, trường được chọn, lý do và cờ chất lượng. Consumer cần biết event time là nguồn cung cấp hay được thay thế theo một chính sách đã xác nhận.

### 11.3. Schema version không chữa được đổi nghĩa âm thầm

Thêm trường optional có thể tương thích trong một thiết kế, nhưng vẫn cần kiểm tra reader và ý nghĩa. Đổi `amount` từ VND sang đơn vị khác, đổi ACTIVE sang khái niệm khác hoặc đổi timestamp từ occurred sang ingest là thay đổi nghĩa, ngay cả khi kiểu dữ liệu không đổi.

Dùng schema version và kế hoạch chuyển đổi phù hợp. Giữ khả năng đọc dữ liệu cũ theo hợp đồng cũ; không parse mọi event lịch sử bằng một giả định mới rồi gọi đó là chuẩn hóa.

Version của mô hình biến đổi ở đích cũng nên được quản lý riêng. Nâng phiên bản quy tắc xử lý không tự làm entity version của nguồn tăng.

### 11.4. Bảo toàn giá trị qua serialization

Không đổi ID dạng chuỗi có số 0 đầu thành số. Không chuyển một số nguyên định danh/version lớn qua kiểu số không giữ được độ chính xác. Với amount, phải giữ đúng kiểu, đơn vị và quy tắc làm tròn của hợp đồng.

Timestamp cần bảo toàn độ chính xác cần thiết và offset/ngữ cảnh theo thiết kế. Nếu hệ thống đích chỉ giữ độ chính xác thấp hơn, phải xác định ảnh hưởng và giữ dữ liệu gốc khi cần đối soát.

Một payload được reformat về khoảng trắng có thể vẫn cùng nghĩa. Nhưng một phép chuẩn hóa đã bỏ trường hoặc đổi đơn vị không còn chỉ là thay cách trình bày.

## 12. Dữ liệu đến muộn và thiếu thứ tự

### 12.1. Muộn theo đồng hồ nào

Một sự kiện có thể đến muộn so với occurred time nhưng business effective time còn cũ hơn. Trong ví dụ:

```text
EVT-102: occurred 10:04, ingested 10:06 → chậm tiếp nhận 2 phút
EVT-202: occurred 10:09, ingested 10:09:02 → chậm tiếp nhận 2 giây
EVT-202: effective 10:03 → có ảnh hưởng hồi tố, không phải CDC chậm 6 phút
```

Phép trừ thứ ba nếu dùng để gọi replication lag sẽ trộn chính sách hiệu lực với độ trễ truyền dữ liệu. Đo sức khỏe pipeline và đo mức hồi tố cần hai định nghĩa riêng.

### 12.2. Window phải biết chọn trường và chính sách cập nhật

Khi tạo window theo occurred time, cần nói rõ cách nhận dữ liệu muộn, cập nhật kết quả đã phát và xử lý replay. Nếu dùng effective time để dựng lịch sử, cần cơ chế sửa phạm vi hiệu lực tương ứng.

Một watermark không bảo đảm mọi sự kiện nghiệp vụ đã đến; nó là thành phần của cơ chế tiến độ/chính sách theo engine và thiết kế. Hành vi với bản ghi quá muộn phải được xác minh cho pipeline cụ thể.

Nếu dữ liệu muộn bị cách ly hoặc đi đường correction, sản phẩm cần phản ánh phần pending và điều kiện hoàn tất. Không âm thầm bỏ bản ghi bắt buộc để kết quả window nhìn ổn định.

### 12.3. Timestamp không tự là phép phân xử phiên bản

Hai thay đổi có thể có cùng occurred timestamp do độ phân giải. Đồng hồ giữa writer có thể lệch; một điều chỉnh mới có thể effective sớm hơn bản cũ.

Không chọn current state bằng `MAX(event_time)` nếu hợp đồng nguồn có entity version làm thứ tự thẩm quyền. Nếu không có version hoặc sequence đáng tin cậy, cần giải quyết ở thiết kế nguồn hoặc quy tắc xung đột đã thống nhất, không tự lấy delivery ID làm thứ tự nghiệp vụ.

### 12.4. Dữ liệu lỗi cần còn đường sửa và phát lại

Giữ raw, lý do lỗi, event/delivery identity đọc được và phạm vi ảnh hưởng. Khi parser hoặc dữ kiện được sửa theo thẩm quyền, có thể redrive bằng cơ chế chống lặp tương ứng.

Nếu không đọc được event ID, vẫn có thể giữ delivery/raw reference để điều tra; không phát minh một business event ID rồi coi nó là ID gốc. Một mã nội bộ cho record lỗi cần được phân biệt với danh tính sự kiện nguồn.

Tiếp nhận raw tiếp tục không tự nghĩa current state hoặc lịch sử đã đầy đủ. Mức chặn/công bố phải theo yêu cầu của consumer.

## 13. Khóa cho join và aggregate

### 13.1. Khóa định tuyến không tự là khóa join

Ở một bài toán khác, event đơn hàng và event khách hàng có thể dùng entity key khác nhau. Cùng một customer ID trong payload không tự làm hai luồng được đặt cùng partition hoặc có cùng phạm vi thứ tự.

Trước khi join, xác định namespace của khóa, quan hệ một-nhiều, khả năng tái sử dụng mã và trường hợp một phía đến trước. Nếu dùng tenant, phải giữ tenant trong quan hệ khi mã chỉ duy nhất trong tenant.

Một join chỉ theo `entity_id` giữa hai nguồn có thể ghép nhầm những mã tình cờ giống nhau. Chuẩn hóa business key phải có quy tắc quản trị, không chỉ đổi tên cột giống nhau.

### 13.2. Join theo thời gian cần biết phiên bản nào

Khi gắn thuộc tính tham chiếu cho một sự kiện, có thể muốn thuộc tính hiện tại hoặc thuộc tính có hiệu lực lúc sự kiện xảy ra. Hai lựa chọn tạo kết quả khác nhau.

Nếu muốn cách nhìn lịch sử, cần lịch sử tham chiếu và trục thời gian tương thích. Nếu dùng current dimension, phải chấp nhận và ghi rõ rằng chạy lại có thể gắn thuộc tính mới theo thiết kế đó.

Không tự coi lookup thành công là bằng chứng join đúng thời điểm. Với dữ liệu tham chiếu chưa tới, cần quy tắc pending/retry/correction thay vì điền giá trị mặc định không có căn cứ.

### 13.3. Aggregate cần đếm đúng đối tượng

Với bộ đơn hàng của bài:

- Đếm delivery raw: 7.
- Đếm event logic duy nhất: 5.
- Đếm entity đơn hàng duy nhất: 2.
- Đếm đơn ACTIVE cuối: 1.
- Tổng giá trị đơn ACTIVE cuối: 100000 VND.

Năm số này phục vụ năm câu hỏi khác nhau. Không dùng số dòng append của một bảng sự kiện để thay số đơn hoặc tổng amount hiện hành.

Nếu đo số lần điều chỉnh trong bộ dữ liệu, có hai event logic là EVT-102 và EVT-202. Retry EVT-102 không tạo lần điều chỉnh thứ ba. Nếu đo thanh toán hay doanh thu, bộ dữ liệu này chưa cung cấp các sự kiện và quy tắc cần thiết.

## 14. Từ hợp đồng sự kiện tới warehouse/lakehouse

### 14.1. Lớp tiếp nhận giữ nguyên nghĩa nguồn

Giữ envelope nguồn và metadata delivery có thể giải thích. Chuẩn hóa kiểu và trường cần có lineage tới dữ liệu gốc; tách lỗi cấu trúc với lỗi miền giá trị và xung đột danh tính.

Không dùng một timestamp hệ thống duy nhất để thay cả occurred, effective và ingested. Việc làm phẳng JSON thành cột cần giữ được các vai trò đó.

### 14.2. Xử lý streaming giữ state theo đúng key

State dedup theo event key khác state current theo entity key. Nếu hai loại state có retention khác nhau, cần biết replay cũ còn được bảo vệ ở đâu.

Với ảnh đầy đủ, predicate version có thể giúp current state không bị hạ về quá khứ. Với delta hoặc tác vụ phụ, cần cơ chế bổ sung. Một bảo đảm của engine không tự bao phủ mọi lời gọi API hoặc ghi bảng bên ngoài.

Cập nhật state và ghi sink phải tương thích với retry/checkpoint. Không đánh dấu event đã hoàn tất trước khi hiệu ứng cần thiết được giữ bền vững theo hợp đồng.

### 14.3. Spark và lựa chọn trường thời gian

Khi triển khai bằng Spark hoặc engine khác, chọn rõ cột event time cho từng phép tính và kiểm tra cách engine xử lý null, timezone, dữ liệu muộn và state. Không suy một cấu hình watermark tự kiểm soát mọi loại lịch sử hồi tố.

Dữ liệu thử phải có duplicate, version đến muộn và timestamp cùng giá trị. Một demo chỉ có dữ liệu tăng đều theo thời gian nhận sẽ không bộc lộ các quyết định quan trọng của hợp đồng.

Mã giả trong bài là thiết kế logic, không phải code đã chạy hoặc xác nhận API của một phiên bản engine.

### 14.4. dbt và mô hình incremental

Các mô hình dbt có thể dùng lịch sử sự kiện chuẩn hóa hoặc bảng current để dựng đầu ra. Cần chọn đúng đầu vào theo câu hỏi: phân tích hành động cần lịch sử; báo trạng thái hiện hành cần quy tắc state.

Một mô hình chỉ chọn `MAX(ingested_at)` rồi lấy payload có thể ghi đè trạng thái mới bằng replay cũ. Một mô hình lọc theo business effective time lớn hơn lần chạy trước có thể bỏ điều chỉnh hồi tố.

Thiết kế incremental phải nhận được phạm vi thay đổi thực, kể cả dữ liệu vừa xử lý lại hoặc correction. Điều kiện unique/merge và phương án rebuild cần phù hợp với semantics của model và nền tảng được dùng.

### 14.5. DataOps quản lý hợp đồng và công bố

Lưu chủ sở hữu event type, phiên bản schema, quy tắc key, trục thời gian và quan hệ tới sản phẩm dữ liệu. Khi đổi nghĩa hoặc chiến lược key, cần biết consumer nào bị ảnh hưởng.

Theo dõi tỷ lệ delivery lặp, xung đột cùng ID, version thiếu/đến muộn, timestamp lỗi, event không có key, unknown schema và tuổi phần pending. Số lượng xử lý thành công cao không tự chứng minh dữ liệu đã đủ.

Lineage nối output với event key/raw/phiên bản biến đổi giúp giải thích một điều chỉnh hồi tố hoặc lần replay. Giới hạn dữ liệu nhạy cảm trong key, metric label và log theo phạm vi cần dùng; dùng mã kỹ thuật phù hợp thay vì đưa thông tin cá nhân không cần thiết vào định tuyến.

## 15. Tiêu chí chấp nhận một thiết kế sự kiện

Trước khi mở luồng, producer và consumer cần có câu trả lời có thể kiểm chứng cho các câu hỏi sau:

| Nhóm | Điều phải làm rõ |
|---|---|
| Ý nghĩa | Điều gì đã xảy ra, ai xác nhận và điều kiện phát sinh là gì? |
| Đơn vị sự kiện | Một event ứng với một thay đổi, một ảnh hay một phần giao dịch nào? |
| Danh tính | ID duy nhất trong phạm vi nào, được cấp khi nào và giữ qua retry ra sao? |
| Thực thể | Business key đầy đủ là gì; có tenant, nguồn hoặc generation không? |
| Thứ tự | Có version/sequence thẩm quyền không; phạm vi và reset thế nào? |
| Định tuyến | Key nào được dùng, serialize thế nào và bảo đảm thứ tự tới đâu? |
| Thời gian | Occurred/effective/recorded/ingested có nghĩa gì; ai cung cấp? |
| Payload | After đầy đủ hay patch; null/missing/delete có nghĩa gì? |
| Lặp và xung đột | Cùng ID được so theo phần nào; xung đột đi đâu? |
| Dữ liệu muộn | Sửa current, lịch sử và window theo chính sách nào? |
| Tiến hóa | Reader cũ/mới xử lý schema và đổi nghĩa thế nào? |
| Phục hồi | Replay giữ gì, dedup còn hiệu lực bao lâu và đối soát bằng gì? |

Hợp đồng nên có ví dụ hợp lệ, ví dụ bị từ chối và kỳ vọng đầu ra. Không chỉ mô tả các field riêng lẻ; phải nêu cả quan hệ giữa chúng.

## 16. Bộ tình huống nghiệm thu

Các ca bên dưới là thiết kế kiểm tra để thực hiện trong môi trường phù hợp, không phải kết quả chạy thử đã có.

| Ca độc lập | Kỳ vọng cần chứng minh |
|---|---|
| Gửi lại cùng event ID và nội dung logic | Không tạo thêm event nghiệp vụ hoặc hiệu ứng ngoài hợp đồng |
| Cùng ID nhưng amount khác | Phát hiện xung đột; không tự chọn bản nhận sau |
| Hai event ID khác nhưng payload giống | Không gộp chỉ vì hash payload giống |
| Hai tenant cùng entity ID | Không trộn current state hoặc join nhầm |
| Version mới đến trước version cũ | Không hạ current state; lịch sử vẫn nhận event chưa có |
| Thiếu một delta bắt buộc | Không dựng trạng thái như đã đầy đủ khi chưa có đường bổ sung |
| Replay event cũ với ingested_at mới | Giữ event time nguồn và không ghi đè state mới |
| Điều chỉnh effective time ở quá khứ | Tác động đúng phạm vi lịch sử theo chính sách đã định |
| Timestamp cùng giá trị | Không mất event chỉ vì timestamp trùng |
| Timestamp không có ngữ cảnh bắt buộc | Cách ly/báo lỗi hoặc dùng fallback được xác nhận và có dấu vết |
| Key thiếu hoặc serialization lệch | Không định tuyến ngẫu nhiên rồi coi hợp lệ |
| Schema mới/enum chưa hiểu | Giữ được dữ liệu và phạm vi pending; không đổi thành giá trị mặc định tùy ý |
| Retry sau khi state dedup hết hạn | Bảo đảm còn lại và giới hạn replay được xác minh rõ |
| Thay routing key và chạy song song phiên bản cũ/mới | Không phá thứ tự/state mà không có kế hoạch cutover |

Với bộ chuẩn, sau mọi replay hợp lệ cần giữ năm event logic duy nhất, hai entity và current state cuối có một đơn ACTIVE tổng 100000 VND. Lịch sử delivery có thể tăng theo số lần nhận thêm; không yêu cầu số raw rows đứng yên.

Các kiểm tra này cần trạng thái đầu, thao tác, điều kiện đồng thời, kỳ vọng và cách đối soát. Kiểm thử hữu hạn không thay bảo đảm của nguồn, transport hoặc giao thức ghi đích.

## 17. Bài tập tự kiểm tra

### Bài 1: Chọn khóa cho từng mục tiêu

Trong bộ dữ liệu giả định, hãy nêu event key, entity key và một routing key phù hợp nếu muốn gom thay đổi cùng đơn hàng. Vì sao không dedup theo `entity_id`? Vì sao correlation ID không thay event ID?

Nếu có thêm tenant T02 cũng có O100, khóa nào đang thiếu nếu consumer chỉ dùng `(source_system, entity_id)`?

### Bài 2: Đếm và tổng hợp

Sau D7 có bao nhiêu delivery, event logic, đơn hàng duy nhất và đơn ACTIVE? Tổng giá trị đơn ACTIVE là bao nhiêu?

Nếu cộng amount của cả năm ảnh sự kiện, phép tính đó có phải tổng đơn hiện hành không? CANCELLED có đủ chứng minh hoàn tiền không?

### Bài 3: Lệch thứ tự

Tại D3, O100 v3 tới trước v2. Vì sao projection hiện hành của bài vẫn có thể biết O100 đã hủy? Vì sao lịch sử chưa đầy đủ?

Khi D4 tới, cần làm gì với event đó trong lịch sử và current state? Nếu payload chỉ là delta, có được giữ nguyên kết luận không?

### Bài 4: Ba thời điểm của điều chỉnh

Với EVT-202, occurred time, effective time và ingested time lần đầu là gì? Độ trễ từ occurred đến ingest là bao nhiêu? Vì sao effective time không nên dùng thay occurred time để gọi đây là độ trễ sao chép?

Nếu đếm hành động phê duyệt theo phút occurred time, event này thuộc phút nào? Nếu dựng trạng thái hiệu lực, nó tác động từ mốc nào?

### Bài 5: Replay và xung đột

D6 gửi lại EVT-101 với ingested_at mới nhưng giữ nguyên nội dung nguồn. Đây có phải event mới không?

Một delivery khác mang EVT-101 nhưng amount từ 200000 thành 210000, không có sự kiện sửa riêng. Có được coi là retry bình thường không? Cần loại trường nào khỏi so sánh để không nhầm metadata delivery là xung đột?

### Bài 6: Hai cách nhìn mốc 10:04

Theo đủ năm event cuối cùng, tổng đơn ACTIVE có hiệu lực tại 10:04 là bao nhiêu? Theo dữ kiện đã tới raw vào 10:04:59, nền tảng biết tổng bao nhiêu?

Hai câu hỏi khác nhau ở đâu? Chỉ lưu một cột timestamp có đủ giải thích sự khác biệt không?

### Bài 7: Ngày nghiệp vụ

Một event có timestamp `2026-06-15T00:05:00+07:00`. Biểu diễn UTC tương ứng là gì? Nếu sản phẩm chia ngày theo +07:00, ngày nghiệp vụ là ngày nào?

Một tác vụ lấy thẳng phần ngày của timestamp UTC sẽ xếp vào ngày nào và vì sao có thể sai yêu cầu sản phẩm?

## 18. Gợi ý tự đối chiếu

**Bài 1:** Event key trong bộ này là `(source_system, event_id)`; entity key là `(source_system, tenant_id, entity_type, entity_id)`. Routing key có thể serialize đúng entity key nếu mục tiêu là cùng đơn hàng cùng miền thứ tự và nền tảng hỗ trợ. Dedup theo entity ID bỏ mất các thay đổi hợp lệ về sau; correlation ID có thể nối nhiều event khác nhau. Với T02 có O100, thiếu tenant; cũng cần giữ entity type nếu nhiều loại thực thể dùng chung namespace lưu trữ.

**Bài 2:** Có 7 delivery, 5 event logic, 2 đơn duy nhất, 1 đơn ACTIVE. Tổng ACTIVE là 100000 VND của O200. O100 ở v3 CANCELLED có amount 180000 nhưng không nằm trong chỉ tiêu ACTIVE. Cộng mọi ảnh không tạo tổng hiện hành; trạng thái hủy không đủ kết luận đã hoàn tiền, và bộ này không có sự kiện thanh toán.

**Bài 3:** V3 có ảnh after đủ ba trường cho projection của bài và version có thẩm quyền, nên có thể dựng current state dù thiếu v2. Lịch sử hành động vẫn thiếu EVT-102 cho tới D4. Khi D4 tới, thêm event duy nhất vào lịch sử nhưng không hạ current từ v3 xuống v2. Với delta, có thể phải chờ/bổ sung phần thiếu; không áp kết luận ảnh đầy đủ cho payload khác.

**Bài 4:** Occurred là 10:09:00, effective là 10:03:00, ingested là 10:09:02, cùng ngày và offset +07:00. Độ trễ occurred → ingest là 2 giây. Khoảng từ effective đến ingest gồm hiệu lực hồi tố, không chỉ thời gian truyền. Đếm hành động theo occurred dùng phút 10:09; dựng lịch sử hiệu lực chịu tác động từ 10:03 theo dữ kiện nguồn.

**Bài 5:** D6 là delivery mới của event cũ, không phải event logic mới. Cùng EVT-101 nhưng amount 210000 mâu thuẫn nội dung nguồn đã biết, cần giữ xung đột và điều tra theo hợp đồng. Khi so nội dung logic, loại các metadata được phép đổi như delivery_id, ingested_at và replay_run_id; giữ các trường nguồn có ý nghĩa bất biến. Không sửa event cũ âm thầm để hợp thức hóa khác biệt.

**Bài 6:** Với toàn bộ dữ kiện cuối, tại 10:04 có O100 180000 ACTIVE và O200 100000 ACTIVE, tổng 280000 VND. Theo dữ kiện đã nhận tại 10:04:59, mới có O100 v1 200000 và O200 v1 90000, tổng được biết là 290000 VND. Một câu hỏi theo hiệu lực khi nhìn lại, một câu hỏi theo mức biết tại thời điểm tiếp nhận. Cần giữ trục thời gian và quy tắc dựng lịch sử tương ứng; chỉ một timestamp chung không giải thích đủ.

**Bài 7:** UTC là `2026-06-14T17:05:00Z`. Ngày nghiệp vụ tại +07:00 là 15/06/2026. Lấy trực tiếp ngày UTC sẽ xếp vào 14/06/2026, lệch yêu cầu nếu sản phẩm chia kỳ theo +07:00.

## 19. Checklist ngắn khi viết hợp đồng

Trước khi chốt một event type, hãy hoàn thành các câu sau bằng mô tả cụ thể:

```text
Sự kiện này khẳng định ... đã được ... xác nhận.
Một event ID nhận diện ... trong phạm vi ... và được giữ qua ...
Thực thể được nhận diện bằng ...; version có nghĩa ...
Khóa định tuyến là ... với cách serialize ... và bảo đảm tới ...
Occurred time là ...; effective time là ...; ingest time được ghi tại ...
Payload là ảnh đầy đủ/patch/delta trong phạm vi ...
Cùng ID nhưng khác nội dung sẽ ...
Bản cũ đến muộn, replay và correction sẽ ...
Schema mới và dữ liệu lỗi sẽ ...; sản phẩm chỉ READY khi ...
```

Nếu một chỗ còn phải trả lời bằng “tùy consumer tự hiểu”, hợp đồng đang thiếu một quyết định có thể làm các sản phẩm diễn giải khác nhau.

## 20. Ghi nhớ

Event ID nhận diện sự kiện; business key nhận diện thực thể; routing key phục vụ định tuyến; version diễn tả tiến trình trong phạm vi có thẩm quyền. Giữ những vai trò đó rõ giúp retry không thành phát sinh mới và dữ liệu cũ không ghi đè trạng thái mới.

Thời điểm xảy ra, thời điểm có hiệu lực và thời điểm tiếp nhận trả lời những câu hỏi khác nhau. Thiết kế envelope cùng quy tắc schema, dedup, late event và replay để raw, lịch sử chuẩn hóa, current state và sản phẩm dữ liệu có thể giải thích cùng một sự kiện theo đúng mục tiêu của từng lớp.