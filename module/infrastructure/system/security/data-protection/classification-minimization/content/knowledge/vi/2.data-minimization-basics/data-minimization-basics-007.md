# Tối giản ở thời điểm thiết kế

**Tối giản ở thời điểm thiết kế** (design-time data minimization) là việc xác định từ trước **dữ liệu nào thật sự cần thu thập, xử lý, chia sẻ và lưu giữ**, ở mức chi tiết nào, cho mục đích nào và trong bao lâu, rồi biến các quyết định đó thành yêu cầu sản phẩm, hợp đồng API, thiết kế dữ liệu và tiêu chí nghiệm thu. Thay vì đợi hệ thống có nhiều dữ liệu rồi mới dọn dẹp, nhóm xây dựng chủ động giới hạn dữ liệu ngay từ bản thiết kế.

Bài này thuộc chương **Khái niệm tối giản** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Trong phạm vi bảo vệ dữ liệu, quyết định tối giản phải đi cùng kiểm kê, phân loại và gắn nhãn nhạy cảm, giới hạn mục đích và chia sẻ, masking, retention (thời hạn lưu giữ), xóa dữ liệu, cùng thiết kế bảo vệ log, backup và môi trường kiểm thử.

## 1. Tại sao phải bắt đầu trước khi viết code?

Một trường dữ liệu xuất hiện trong form thường sẽ lan ra nhiều nơi: API, cơ sở dữ liệu, bộ nhớ đệm, sự kiện hàng đợi, log, kho phân tích, bản sao lưu và dữ liệu kiểm thử. Khi đã tích hợp vào nhiều thành phần, việc bỏ trường này có thể đòi hỏi migration, cập nhật hợp đồng với đối tác, sửa dashboard và xử lý bản sao lịch sử.

Thiết kế tối giản từ đầu giúp:

- **Ngăn dữ liệu dư thừa đi vào hệ thống:** yêu cầu chức năng chỉ định rõ trường nào cần và vì sao.
- **Giảm mức độ phơi lộ:** ít bản sao và ít thuộc tính nhạy cảm hơn khiến một sự cố khó ảnh hưởng đến quá nhiều dữ liệu.
- **Giảm chi phí thay đổi:** tránh việc phụ thuộc lâu dài vào trường chưa được chứng minh là cần thiết.
- **Tạo căn cứ kiểm toán:** người phụ trách có thể giải thích mục đích, nơi xử lý, thời hạn và cách xóa mỗi loại dữ liệu.
- **Cải thiện khả năng vận hành:** hợp đồng API rõ ràng hơn, log ít dữ liệu nhạy cảm hơn, thử nghiệm dễ dùng dữ liệu giả hơn.

Tối giản không có nghĩa là bỏ dữ liệu cần để giao dịch hoạt động, bảo vệ hệ thống hay đáp ứng nghĩa vụ hợp lệ. Quyết định tốt phải đạt được mục đích đã định với **ít dữ liệu nhất trong phạm vi vẫn bảo đảm chất lượng, an toàn và nghĩa vụ áp dụng**.

## 2. Năm quyết định phải có trong bản thiết kế

Với mỗi trường hoặc tập dữ liệu, nhóm phát triển cần trả lời năm câu hỏi trước khi triển khai:

| Quyết định | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Mục đích** | Chức năng hoặc nghĩa vụ cụ thể nào cần dữ liệu? | Tính phí giao hàng dự kiến theo khu vực. |
| **Tính cần thiết** | Nếu không có trường này, bước nào không thực hiện được? | Cần mã khu vực, nhưng chưa cần số nhà của người nhận. |
| **Độ chi tiết** | Có thể dùng giá trị suy ra, nhóm, cờ hoặc tổng hợp không? | Dùng `shipping_zone` thay cho tọa độ GPS chính xác. |
| **Phạm vi xử lý** | Thành phần, người dùng nội bộ và bên thứ ba nào thực sự phải nhận dữ liệu? | Dịch vụ báo giá chỉ nhận khu vực và thông tin kiện hàng; hãng vận chuyển nhận địa chỉ khi giao. |
| **Vòng đời** | Khi nào cần ngừng dùng, xóa, rút gọn hoặc giữ lại vì nghĩa vụ hợp lệ? | Bản báo giá tạm hết hạn; dữ liệu đơn hàng có quy tắc riêng sau giao. |

Nếu không thể nêu mục đích hoặc bằng chứng cần thiết cho một trường, **không đưa trường đó vào hợp đồng thu thập mặc định**. Nhu cầu mới trong tương lai phải trải qua đánh giá mới; “để dành cho phân tích/AI” chưa phải mục đích đủ cụ thể.

### Tối giản là thuộc tính của cả luồng xử lý

Một dữ liệu có thể cần ở thời điểm này nhưng không cần ở thời điểm khác. Ví dụ:

1. **Trước khi đặt hàng:** ước tính phí giao hàng có thể chỉ cần vùng nhận và thông tin gói hàng.
2. **Khi xác nhận đơn:** việc giao hàng có thể cần địa chỉ đủ chi tiết và thông tin người nhận phù hợp với phương thức giao.
3. **Khi theo dõi đơn:** giao diện có thể chỉ cần trạng thái và mã đơn.
4. **Khi thống kê:** báo cáo số lượng giao theo khu vực có thể dùng tổng hợp theo ngày, không cần tên hoặc số điện thoại.
5. **Khi hết mục đích:** trường không còn cần thiết phải đi vào quy trình xóa/rút gọn theo chính sách.

Như vậy, “cần dữ liệu” luôn phải gắn với **một bước xử lý và một thời điểm**; không suy ra mọi thành phần được lưu hoặc xem dữ liệu đó.

## 3. Quy trình thiết kế theo từng bước

### Bước 1 — Chốt mục đích và kết quả nghiệp vụ

Chuyển yêu cầu chung chung thành mục tiêu có thể kiểm chứng.

| Yêu cầu mơ hồ | Mục đích đủ cụ thể để đánh giá |
| --- | --- |
| “Cải thiện trải nghiệm mua hàng” | “Hiển thị phí giao hàng dự kiến trước khi người mua xác nhận đơn.” |
| “Thu thập sự kiện để phân tích” | “Đếm số lần người dùng xem báo giá theo ngày và khu vực.” |
| “Lưu thông tin phòng khi hỗ trợ cần” | “Tra cứu trạng thái vận đơn khi khách cung cấp mã đơn trong thời hạn hỗ trợ.” |
| “Giữ log để bảo mật” | “Phát hiện số lần gọi API báo giá bất thường trong cửa sổ giám sát đã xác định.” |

Mỗi mục đích cần có **chủ sở hữu nghiệp vụ**, **đầu ra**, **điều kiện chấp nhận** và **giới hạn sử dụng**. Nếu có mục đích vận hành, chống gian lận hoặc nghĩa vụ lưu trữ riêng, hãy ghi thành mục đích riêng để đánh giá đúng dữ liệu và thời hạn của nó.

### Bước 2 — Liệt kê dữ liệu ứng viên, rồi chất vấn từng trường

Nhóm sản phẩm thường liệt kê toàn bộ dữ liệu có thể hữu ích. Nhóm thiết kế cần đặt câu hỏi ngược lại: *Nếu loại trường này, việc nào thực sự hỏng?* Phân biệt **dữ liệu bắt buộc**, **dữ liệu tùy chọn do người dùng chủ động cung cấp** và **dữ liệu chưa có căn cứ thu thập**.

Mẫu ma trận dùng trong review thiết kế:

| Trường dự kiến | Nguồn | Mục đích và nơi dùng | Quyết định | Lý do |
| --- | --- | --- | --- | --- |
| `shipping_zone` | Người mua chọn | Dịch vụ báo giá | Giữ | Mức khu vực đủ để tính báo giá dự kiến theo chính sách giá. |
| `package_weight_band` | Giỏ hàng/hệ thống | Dịch vụ báo giá | Giữ nếu cần | Chỉ dùng nhóm khối lượng nếu bảng giá dựa trên nhóm. |
| `full_address` | Người mua | Dịch vụ báo giá | Loại khỏi bước này | Địa chỉ cụ thể chưa cần cho báo giá theo vùng; hỏi ở bước giao hàng. |
| `customer_phone` | Người mua | Dịch vụ báo giá | Loại | Không tham gia thuật toán báo giá. |
| `gps_latitude/longitude` | Thiết bị | Dịch vụ báo giá | Tránh thu thập | Không cần vị trí chính xác nếu vùng nhận đã đủ. |
| `session_id` | Ứng dụng | Theo dõi trải nghiệm | Xem xét riêng | Chỉ thêm nếu có mục đích đã phê duyệt; ưu tiên thống kê không định danh khi đáp ứng yêu cầu. |

Ma trận phải được cập nhật khi quy tắc báo giá thay đổi. Ví dụ, nếu báo giá chính xác cần vị trí theo tuyến đường, có thể phải xử lý địa chỉ hoặc tọa độ ở bước thích hợp; lúc đó phải giới hạn độ chính xác, nơi truy cập và thời hạn thay vì mặc nhiên giữ mọi dữ liệu gốc.

### Bước 3 — So sánh các phương án thiết kế ít dữ liệu hơn

Hãy xét ít nhất một phương án thay thế trước khi quyết định lưu dữ liệu chi tiết:

| Mẫu thiết kế | Khi phù hợp | Lưu ý |
| --- | --- | --- |
| **Chỉ lưu kết quả suy ra** | Chỉ cần biết “đủ điều kiện” hoặc “không đủ điều kiện”. | Phải xác định cách chứng minh kết quả và độ tin cậy cần thiết. |
| **Làm tròn/nhóm giá trị** | Báo cáo theo ngày, vùng, nhóm tuổi, nhóm trọng lượng. | Nhóm quá nhỏ vẫn có thể bộc lộ thông tin cá nhân. |
| **Tổng hợp trước khi lưu** | Chỉ cần số lượng, tỷ lệ hoặc xu hướng. | Kiểm soát khả năng tái nhận diện qua nhiều nhóm/thời điểm. |
| **Xử lý cục bộ hoặc tạm thời** | Không cần gửi hay lưu dữ liệu gốc trên máy chủ. | Cần bảo vệ thiết bị, bộ nhớ tạm và thông tin lỗi. |
| **Token/mã tham chiếu** | Bên nhận chỉ cần định danh giao dịch để tra cứu qua dịch vụ có kiểm soát. | Token vẫn có thể liên kết với cá nhân; cần quản lý quyền và vòng đời. |
| **Yêu cầu khi phát sinh nhu cầu** | Chỉ cần địa chỉ chi tiết ở bước thanh toán hoặc thông tin bổ sung khi tạo yêu cầu hỗ trợ. | Tránh hỏi sớm để tăng tỷ lệ “đã có sẵn”. |
| **Dữ liệu giả/tổng hợp** | Phát triển, demo, kiểm thử chức năng. | Dữ liệu thật đã mask một phần vẫn có thể tái nhận diện. |

Không nhất thiết chọn kỹ thuật “cao cấp” nhất. Nếu bỏ hẳn trường dữ liệu mà chức năng vẫn đúng, đó thường là cách tối giản mạnh nhất.

### Bước 4 — Vẽ đường đi của dữ liệu trước khi tạo tích hợp

Bản thiết kế phải chỉ ra mọi **điểm nhận**, **biến đổi**, **lưu**, **xuất** và **xóa**, kể cả các nhánh thường bị bỏ quên: log, trace, hàng đợi lỗi, cache, tìm kiếm, báo cáo, backup, bản sao ở đối tác và môi trường kiểm thử.

```mermaid
flowchart LR
    U["Người mua"] --> A["API ước tính phí: vùng + thông tin kiện"]
    A --> C["Dịch vụ báo giá"]
    C --> R["Phí dự kiến"]
    R --> U
    A --> L["Log tối thiểu: mã yêu cầu, kết quả, độ trễ"]
    U --> P["Xác nhận đơn: địa chỉ khi thực sự cần"]
    P --> O["Dịch vụ đơn hàng"]
    O --> S["Đối tác vận chuyển: trường cần cho giao"]
    O --> D["Kho đơn có retention"]
    O --> E["Sự kiện trạng thái theo mã đơn"]
    E --> G["Báo cáo tổng hợp"]
```

Với mỗi mũi tên, hãy hỏi: “Bên nhận cần *toàn bộ bản ghi* hay chỉ vài thuộc tính?”. Nếu chỉ cần mã đơn và trạng thái, sự kiện không nên chứa cả địa chỉ và số điện thoại. Nếu cần điều tra lỗi, log không nên chép nguyên request body để thuận tiện.

### Bước 5 — Đóng quyết định thành hợp đồng kỹ thuật

Thiết kế tối giản chỉ có hiệu lực khi hợp đồng dữ liệu và triển khai phản ánh nó. Áp dụng những nguyên tắc sau:

- **API request:** khai báo rõ thuộc tính được phép; không “nhận hết” những trường mà client gửi. Server kiểm tra và có chiến lược xử lý từ chối trường không thuộc hợp đồng.
- **API response:** chỉ trả dữ liệu cần cho màn hình/tác vụ; không trả nguyên bản ghi rồi trông cậy vào frontend ẩn trường.
- **Event/queue:** tạo payload riêng theo mục đích của từng người nhận, tránh phát nguyên entity nội bộ cho mọi subscriber.
- **Database:** chỉ thêm cột khi có căn cứ và chủ sở hữu; tránh bảng chung chứa mọi thuộc tính “dự phòng”.
- **Analytics/AI:** thiết kế feature/metric cụ thể; ưu tiên biểu diễn tổng hợp hoặc rút gọn, đánh giá riêng trước khi đưa PII vào prompt, dữ liệu huấn luyện hoặc vector store.
- **Telemetry:** mặc định không ghi thông tin xác thực, request body hoặc dữ liệu nhạy cảm; dùng mã lỗi, mã yêu cầu và số đo phù hợp.

Về mặt kiểm soát, có thể kết hợp validation schema, giới hạn quyền truy cập, kiểm tra payload và công cụ phát hiện dữ liệu nhạy cảm trong log. Tuy nhiên, **masking, mã hóa hoặc phân quyền không thay thế lý do cần thu thập dữ liệu**.

### Bước 6 — Thiết kế vòng đời trước khi dữ liệu được tạo

Mỗi loại dữ liệu cần một quy tắc về:

1. **Sự kiện bắt đầu:** dữ liệu xuất hiện khi nào?
2. **Mục đích và thời hạn:** kết thúc khi nào, ai phê duyệt và căn cứ vào đâu?
3. **Hành động hết hạn:** xóa, rút gọn, tổng hợp, hoặc giữ phần tối thiểu vì nghĩa vụ/ngoại lệ đã xác định?
4. **Phạm vi xóa:** bảng chính, cache, index, bản sao ở công cụ phân tích, đối tác, export, log và backup được xử lý thế nào?
5. **Khả năng kiểm chứng:** dấu vết thực thi, cảnh báo thất bại và quy trình xử lý sau khi phục hồi backup.

Thời hạn cụ thể cần dựa trên nghiệp vụ, yêu cầu vận hành, nghĩa vụ pháp lý và chính sách đã được phê duyệt. Không áp đặt một TTL chung cho mọi dữ liệu.

### Bước 7 — Biến thiết kế thành điều kiện nghiệm thu

Các tiêu chí cần kiểm tra trong review tính năng và pull request: form chỉ hỏi trường cần thiết; API từ chối trường ngoài hợp đồng khi đó là chính sách đã chọn; event và response không chứa dữ liệu thừa; log không lộ PII/secret; job xóa được thiết kế và có người sở hữu; dữ liệu kiểm thử không phụ thuộc bản sao production đầy đủ.

## 4. Ví dụ triển khai: báo phí giao hàng trước thanh toán

### 4.1. Nêu rõ giả định

Giả định hệ thống chỉ tính **phí ước lượng theo vùng** và **nhóm trọng lượng**. Mục đích này không đòi hỏi biết số nhà hoặc GPS. Phí chính xác và điều kiện vận chuyển có thể được tính lại ở bước xác nhận đơn nếu yêu cầu nghiệp vụ khác.

**Thiết kế dễ gây dư thừa:**

```json
{
  "customer_id": "u_1024",
  "full_name": "Nguyen Van A",
  "phone_number": "0900000000",
  "full_address": "12 Example Street, District X",
  "gps": { "latitude": 10.7, "longitude": 106.6 },
  "email": "buyer@example.org",
  "cart": [
    { "sku": "A100", "quantity": 2, "weight_grams": 500 }
  ]
}
```

Dịch vụ báo giá này chỉ dùng khu vực và khối lượng, nhưng request đã chứa thông tin cá nhân ở độ chi tiết không cần thiết. Ngoài server, payload có thể xuất hiện trong trace, debug log hoặc lịch sử lỗi.

**Thiết kế đáp ứng mục đích đã nêu:**

```http
POST /shipping/estimates
Content-Type: application/json

{
  "shipping_zone": "ZONE_03",
  "weight_band": "UP_TO_1KG"
}
```

```json
{
  "estimated_fee": 25000,
  "currency": "VND",
  "estimate_expires_at": "2026-12-01T03:00:00Z"
}
```

Ví dụ trên chỉ minh họa cấu trúc; vùng và nhóm khối lượng phải phản ánh cách tính giá thực tế. Báo giá tạm thời không cần lưu định danh khách hàng nếu nghiệp vụ không yêu cầu gắn với tài khoản.

### 4.2. Khóa schema để dữ liệu thừa không vô tình đi qua

Ví dụ JSON Schema cho request báo giá:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["shipping_zone", "weight_band"],
  "properties": {
    "shipping_zone": {
      "type": "string",
      "pattern": "^ZONE_[0-9]{2}$"
    },
    "weight_band": {
      "type": "string",
      "enum": ["UP_TO_1KG", "UP_TO_5KG", "OVER_5KG"]
    }
  }
}
```

Khi máy chủ thực sự thực thi schema với `additionalProperties: false`, yêu cầu chứa `phone_number`, `full_address` hoặc trường khác ngoài hợp đồng sẽ bị từ chối. Chỉ viết schema trong tài liệu mà không áp dụng validation ở runtime thì chưa đủ. Ví dụ mang tính minh họa; điều kiện `pattern`, `enum` phải phù hợp mô hình giá được phê duyệt.

Trường hợp API cần chống lạm dụng, có thể áp dụng rate limit theo token hoặc dấu hiệu kỹ thuật cần thiết. Hãy tách mục đích bảo vệ khỏi mục đích báo giá, giới hạn nơi lưu và thời hạn của tín hiệu này; không tự động đưa danh tính hoặc IP của mọi yêu cầu vào kho báo giá vĩnh viễn.

### 4.3. Đưa dữ liệu chi tiết vào đúng bước

Địa chỉ và thông tin liên hệ có thể cần khi người mua chọn giao hàng tận nơi. Ở bước **tạo đơn**, yêu cầu từng trường theo phương thức giao và yêu cầu thực tế của đối tác vận chuyển; ví dụ, điểm nhận hàng có thể cần dữ liệu khác giao tận nhà.

Thay vì chia sẻ nguyên entity người mua:

```json
{
  "shipment_ref": "ship_71b2",
  "recipient_name": "Nguyen Van A",
  "delivery_address": "12 Example Street, District X"
}
```

Đây là **payload minh họa**, không phải bộ trường bắt buộc cho mọi hãng vận chuyển. Nếu cần số điện thoại để giao thành công, thêm vì mục đích đó và đánh giá phạm vi chia sẻ. Nếu đối tác chỉ cần mã điểm nhận và mã vận đơn, có thể giảm dữ liệu hơn nữa. Trước khi gửi, cần chính sách truy cập, bảo vệ đường truyền và thỏa thuận xử lý dữ liệu phù hợp.

### 4.4. Thiết kế sự kiện và log theo nhu cầu của người nhận

Tác vụ thống kê số lượt báo giá cần đếm theo ngày và vùng. Nếu không cần phân tích từng cá nhân, sự kiện có thể chỉ gồm thuộc tính phục vụ phép đếm:

```json
{
  "event": "shipping_estimate_requested",
  "day": "2026-11-30",
  "shipping_zone": "ZONE_03",
  "count": 1
}
```

Hệ thống analytics có thể tổng hợp rồi loại bỏ sự kiện chi tiết theo chính sách. Nếu nhóm khu vực có ít người hoặc có khả năng kết hợp với dữ liệu khác để nhận diện, cần đánh giá thêm trước khi công bố báo cáo. Log vận hành của API có thể ghi `request_id`, `status_code`, `latency_ms` và mã lỗi; không cần chụp lại toàn bộ request.

### 4.5. Bản thiết kế retention tối thiểu

| Loại dữ liệu | Chỉ dùng cho mục đích | Hướng xử lý khi hết nhu cầu |
| --- | --- | --- |
| Yêu cầu báo giá | Tính phí tức thời | Không lưu payload gốc nếu không cần; kết quả tạm tự hết hiệu lực. |
| Tín hiệu giới hạn tần suất | Bảo vệ API khỏi lạm dụng | Chỉ giữ trong cửa sổ giám sát cần thiết, có TTL và kiểm soát truy cập. |
| Log kỹ thuật | Chẩn đoán lỗi/giám sát | Không ghi giá trị nhạy cảm; retention theo chính sách vận hành. |
| Địa chỉ tạo đơn | Giao hàng và nhiệm vụ liên quan | Rà soát lại sau khi hoàn tất nghĩa vụ, xóa/rút gọn theo chính sách. |
| Sự kiện thống kê | Đếm lượt theo ngày/vùng | Tổng hợp rồi xử lý bản ghi chi tiết theo thời hạn đã xác định. |
| Backup | Phục hồi hệ thống | Chu kỳ luân chuyển, quyền truy cập và quy trình xử lý dữ liệu đã xóa sau restore. |

Không thể lấy một khoảng thời gian lưu cụ thể từ ví dụ này vì còn phụ thuộc nghĩa vụ áp dụng, chính sách và cách vận hành hệ thống. Điều bắt buộc ở bước thiết kế là **quy định rõ ai quyết định mốc và cơ chế thực thi**, không để trống cho tới khi lên production.

## 5. Những quyết định kiến trúc thường tạo dữ liệu thừa

| Lựa chọn dễ thực hiện | Nguy cơ | Phương án thiết kế tối giản |
| --- | --- | --- |
| Dùng chung DTO `User` cho mọi API/event. | Lộ những trường bên nhận không sử dụng. | DTO riêng theo use case, response projection và event schema tối thiểu. |
| Ghi toàn bộ request/response khi debug. | Log giữ PII, token hoặc bí mật. | Log metadata cần thiết, mặc định redact; debug có kiểm soát khi được duyệt. |
| Thu ngày sinh rồi mới tính tuổi. | Giữ ngày sinh dù chỉ cần điều kiện đủ tuổi. | Xác minh và dùng cờ kết quả khi đáp ứng mức bảo đảm cần thiết. |
| Mọi báo cáo đều truy cập dữ liệu giao dịch gốc. | Bản sao rộng và quyền truy cập khó quản lý. | Tạo aggregate/metric phù hợp với câu hỏi báo cáo. |
| Copy database production sang staging. | Mở rộng phạm vi dữ liệu nhạy cảm. | Dữ liệu giả, dữ liệu tổng hợp hoặc mẫu đã xử lý với kiểm soát riêng. |
| Giữ mọi sự kiện để “có thể làm AI”. | Tích lũy dữ liệu không có mục đích rõ. | Xác định trước bài toán và bộ thuộc tính tối thiểu; đánh giá lại khi có mục đích mới. |
| Chụp backup nhưng không định nghĩa vòng đời. | Dữ liệu còn lâu sau khi đã xóa tại hệ thống chính. | Xác định kỳ backup, giới hạn truy cập, xử lý dữ liệu đã xóa khi khôi phục. |

### Phân loại và gắn nhãn là đầu vào của thiết kế

Nhãn như *công khai*, *nội bộ*, *bí mật*, *dữ liệu cá nhân nhạy cảm* tùy theo hệ thống phân loại được tổ chức ban hành giúp nhận biết tác động nếu dữ liệu bị lộ và mức kiểm soát cần thiết. Tuy nhiên:

- Dữ liệu **ít nhạy cảm** vẫn có thể **thừa** so với mục đích.
- Dữ liệu **rất nhạy cảm** vẫn có thể **cần thiết** cho một nghiệp vụ cụ thể nhưng phải bảo vệ và giới hạn chặt hơn.
- Dữ liệu **đã che hoặc băm** không tự động thành dữ liệu ẩn danh; khả năng liên kết/tái nhận diện phải được xem xét theo bối cảnh.

Bởi vậy, ma trận dữ liệu nên ghi **cả nhãn nhạy cảm lẫn lý do cần thu thập**, không dùng nhãn làm điều kiện duy nhất để chấp nhận một trường.

## 6. Cách xử lý ngoại lệ ở thời điểm thiết kế

**Cần dữ liệu để phát hiện gian lận hoặc điều tra sự cố.** Xác định sự kiện bất thường, tín hiệu tối thiểu để phát hiện, nhóm được phép truy cập và thời gian cần giữ. Có thể dùng dữ liệu phát sinh tạm thời và chỉ lưu chi tiết hơn khi điều kiện điều tra đã xác định xảy ra. Việc giữ lại vì an toàn hoặc nghĩa vụ cần có căn cứ, kiểm soát và thời hạn riêng.

**Sản phẩm có kế hoạch thêm chức năng tương lai.** Không thu thập trước chỉ vì dự kiến sau này có thể dùng. Khi có yêu cầu cụ thể, cập nhật mục đích, giao diện thu thập, thông báo/cơ sở xử lý phù hợp và đánh giá dữ liệu mới.

**Một trường phục vụ nhiều mục đích.** Lập ma trận từng mục đích, người nhận và retention. Khi một mục đích kết thúc, kiểm tra xem còn căn cứ hợp lệ cho mục đích khác không. Tránh dùng “đã có dữ liệu” làm lý do tự động mở rộng quyền sử dụng.

**Phải lưu dữ liệu vì nghĩa vụ áp dụng.** Ghi rõ loại dữ liệu cần giữ, căn cứ, thời hạn và hạn chế sử dụng. Không suy rộng nghĩa vụ lưu một tài liệu thành nghĩa vụ lưu mọi bản sao hay mọi trường không liên quan.

**Xóa một bản ghi có thể ảnh hưởng dữ liệu tổng hợp.** Cần thiết kế chiến lược cập nhật số liệu, định nghĩa ngưỡng ẩn danh/tổng hợp và quan hệ giữa dữ liệu nguồn với kết quả. Chỉ gọi dữ liệu là “ẩn danh” khi rủi ro tái nhận diện đã được xem xét phù hợp.

**Bản sao lưu không hỗ trợ xóa từng trường.** Đặt retention, kiểm soát truy cập và quy trình reapply thay đổi/xóa khi restore; không cho dữ liệu đã hết căn cứ quay lại các luồng xử lý bình thường sau phục hồi.

## 7. Các tài liệu nên tạo ngay từ thiết kế

Không cần tài liệu dài dòng cho mọi thay đổi nhỏ; nhưng quyết định phải truy vết được. Một bộ hồ sơ ngắn cho tính năng có dữ liệu cá nhân có thể gồm:

| Đầu ra thiết kế | Nội dung tối thiểu | Ai dùng |
| --- | --- | --- |
| **Bảng mục đích** | Mục tiêu, đầu ra, chủ sở hữu, điều kiện hoàn thành. | Product, nghiệp vụ, bảo mật. |
| **Data inventory / data dictionary** | Từng trường, nguồn, phân loại, mục đích, nơi dùng. | Backend, data, kiến trúc. |
| **Ma trận cần thiết** | Giữ/bỏ/biến đổi/tùy chọn; giải thích phương án ít dữ liệu hơn. | Người review API/schema. |
| **Sơ đồ luồng dữ liệu** | Nơi nhận, kho lưu, bên thứ ba, log, backup, môi trường test. | Security, privacy, vận hành. |
| **Hợp đồng dữ liệu** | Request/response/event schema và validation. | Backend, frontend, đối tác. |
| **Bảng vòng đời** | Điều kiện hết nhu cầu, retention, hành động xóa, owner, ngoại lệ. | Data owner, SRE, compliance. |
| **Tiêu chí kiểm chứng** | Trường được phép, log redaction, thời hạn và đường xóa. | QA, người duyệt triển khai. |

Một bản ghi quyết định ngắn:

```yaml
feature: shipping-estimate
purpose: "Hiển thị phí giao hàng dự kiến theo vùng và nhóm trọng lượng"
owner: "shipping-product-team"
data:
  - field: shipping_zone
    classification: "internal"
    necessity: "Để áp dụng bảng giá theo vùng"
    decision: "collect"
  - field: weight_band
    classification: "internal"
    necessity: "Để áp dụng bậc trọng lượng"
    decision: "derive"
  - field: full_address
    classification: "personal"
    necessity: "Không cần ở bước báo giá"
    decision: "exclude"
runtime:
  log_request_body: false
  reject_unknown_fields: true
retention:
  raw_estimate_request: "not_persisted"
  operational_logs: "theo chính sách được phê duyệt"
review_trigger: "Khi thay đổi cách tính phí hoặc thêm nơi nhận dữ liệu"
```

Đây là ví dụ tài liệu thiết kế, không phải cấu hình chạy trực tiếp. Nhãn phân loại, chính sách và chủ sở hữu phải được thay bằng giá trị thực tế. Ma trận này nên được review cùng thay đổi schema để tránh tài liệu và triển khai lệch nhau.

## 8. Kiểm tra thiết kế bằng tình huống phản ví dụ

Trước khi bắt đầu triển khai, đặt các câu hỏi kiểm tra có thể làm lộ dữ liệu thừa:

1. **Client gửi thêm số điện thoại vào API báo giá thì chuyện gì xảy ra?** Server phải xử lý theo hợp đồng; với ví dụ này là từ chối thuộc tính không được khai báo.
2. **Bật chế độ debug khi lỗi 500 thì có xuất hiện địa chỉ/tokens trong log không?** Cấu hình quan sát phải giới hạn thông tin trước khi ghi.
3. **Event đơn hàng được thêm trường mới thì mọi subscriber có tự nhận được không?** Event schema theo người nhận phải ngăn lan truyền không có chủ đích.
4. **Nhân bản production sang test để tái hiện bug có được không?** Thiết kế test phải ưu tiên dữ liệu giả và quy trình được kiểm soát cho ngoại lệ thật sự cần.
5. **Người dùng đã xóa địa chỉ nhưng backup cũ được phục hồi thì sao?** Quy trình phục hồi cần đưa trạng thái xóa trở lại đúng mức trước khi hệ thống cho phép sử dụng.
6. **Nhóm phân tích muốn xem vị trí chính xác của từng khách khi chỉ báo cáo theo khu vực?** Kiểm tra liệu số liệu tổng hợp đã đáp ứng mục tiêu; truy cập dữ liệu gốc phải có lý do riêng.

### Checklist nghiệm thu

- [ ] Mục đích mỗi tập dữ liệu được mô tả cụ thể, có chủ sở hữu.
- [ ] Từng trường đã được đánh giá **cần/không cần**, **độ chi tiết** và **thời điểm thu thập**.
- [ ] Đã cân nhắc cờ kết quả, mã tham chiếu, nhóm, dữ liệu tổng hợp hoặc xử lý tạm thay thế bản gốc.
- [ ] API/event/response chỉ chứa trường cần dùng, có cơ chế kiểm tra hợp đồng.
- [ ] Luồng chia sẻ và các bản sao (log, trace, cache, queue, backup, export, test) đều được mô tả.
- [ ] Nhãn phân loại và quyền truy cập phù hợp với nơi xử lý.
- [ ] Quy tắc retention, xóa/rút gọn và ngoại lệ được xác định trước khi ghi dữ liệu.
- [ ] Có tiêu chí kiểm chứng được khi review và triển khai, bao gồm thay đổi mục đích sau này.

## 9. Bài tập thực hành thiết kế

**Bối cảnh:** Ứng dụng muốn hiển thị số lượt sử dụng chức năng “Theo dõi đơn hàng” theo ngày để biết tính năng có được dùng hay không. Nhóm đề xuất gửi sự kiện chứa `user_id`, `full_name`, `phone`, `order_id`, `timestamp_ms`, `device_id`, `current_location` lên kho analytics.

**Yêu cầu:** (a) Viết mục đích cụ thể; (b) nêu những trường có thể bỏ; (c) đề xuất payload tối giản; (d) chỉ ra các hệ thống có thể vô tình lưu dữ liệu thừa; (e) nêu quyết định retention cần đưa vào review.

**Lời giải tham khảo:**

- Mục đích: “Đếm lượt truy cập tính năng theo ngày” nếu chỉ quan tâm số lượt, không cần xác định người sử dụng cụ thể.
- Có thể bỏ `full_name`, `phone`, `user_id`, `order_id`, `device_id`, `current_location`. Không cần độ chính xác mili giây nếu chỉ thống kê theo ngày.
- Payload sự kiện có thể là `{"event": "order_tracking_opened", "day": "2026-11-30", "count": 1}`, sau đó cộng dồn theo ngày. Nếu mục đích thật sự là số **người dùng duy nhất**, đây là bài toán khác và cần đánh giá dữ liệu nhận diện/tính duy nhất riêng.
- Kiểm tra SDK analytics, queue, telemetry, log collector, cache, data warehouse, dashboard và file export.
- Thiết kế thời hạn giữ sự kiện chi tiết, điều kiện tổng hợp, quy tắc xóa bản ghi gốc và thời hạn giữ kết quả tổng hợp theo nhu cầu phân tích được duyệt.

**Điểm cần tự kiểm tra:** Nếu hệ thống có ít người dùng, một mốc ngày đơn lẻ hoặc kết hợp với dữ liệu khác vẫn có khả năng tiết lộ hành vi của một cá nhân. Dùng “tổng hợp” chỉ làm giảm rủi ro khi có đánh giá về nhóm nhỏ và khả năng liên kết.

Tối giản ở thời điểm thiết kế là một quyết định **có thể kiểm chứng qua sơ đồ luồng, schema, quy tắc retention và tiêu chí nghiệm thu**. Khi mỗi trường dữ liệu đều có lý do tồn tại, thời điểm xuất hiện và điểm kết thúc rõ ràng, ứng dụng dễ vận hành hơn và bảo vệ dữ liệu hiệu quả hơn ngay từ cấu trúc ban đầu.

