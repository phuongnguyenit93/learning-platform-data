# Cập nhật data map: giữ bản đồ luồng dữ liệu khớp với hệ thống thực tế

**Cập nhật data map** là quá trình ghi nhận, kiểm tra và phê duyệt những thay đổi về **dữ liệu đang có, nơi dữ liệu đi qua, mục đích xử lý, bên nhận, độ nhạy cảm, quyền truy cập và vòng đời** vào bản đồ dữ liệu của hệ thống. Data map chỉ hữu ích khi mô tả được tình trạng hiện hành, chứ không chỉ là một sơ đồ được vẽ lúc dự án bắt đầu.

Bài thuộc chương **Data map** trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, hướng đến thiết kế chính sách phân loại và tối thiểu hóa dữ liệu: từ kiểm kê và gắn nhãn nhạy cảm, giới hạn mục đích/chia sẻ đến masking, retention, xóa dữ liệu và bảo vệ log, backup, dữ liệu thử nghiệm trong toàn vòng đời.

**Mục tiêu sau bài học:** Người học có thể nhận diện sự kiện buộc phải xem xét bản đồ, cập nhật đúng các nút và luồng liên quan, kiểm tra tác động bảo vệ dữ liệu, liên kết bản đồ với thay đổi code/hạ tầng, rồi xác nhận sơ đồ phản ánh hệ thống đã triển khai.

## 1. Data map là gì và vì sao cần cập nhật?

**Data map (bản đồ dữ liệu)** mô tả dữ liệu **bắt nguồn ở đâu**, **đi qua thành phần nào**, **được biến đổi hoặc lưu tại đâu**, **được gửi cho ai** và **kết thúc vòng đời như thế nào**. Tùy tổ chức, nó gồm sơ đồ luồng, danh sách hệ thống, data inventory, data lineage và metadata liên kết.

Một bản đồ có giá trị cần thể hiện ít nhất hai loại đối tượng:

- **Nút (node):** nguồn thu thập, ứng dụng, API, dịch vụ, cơ sở dữ liệu, queue, cache, log, data warehouse, backup, bên thứ ba, môi trường test hoặc nơi export.
- **Luồng (edge):** việc nhận, gửi, đồng bộ, sao chép, biến đổi hay xóa dữ liệu giữa các nút, kèm các thuộc tính cần thiết để hiểu và bảo vệ luồng đó.

Một bảng `customers` thêm cột `phone_number` chưa chắc đã làm thay đổi luồng dữ liệu. Nhưng nếu cột này bắt đầu đi vào `order_created`, log hoặc một nhà cung cấp thông báo thì **đã thay đổi phạm vi chia sẻ, bản sao và rủi ro**, dù tên các hệ thống không đổi.

**Phân biệt ba khái niệm liên quan:**

| Thành phần | Câu hỏi trọng tâm | Ví dụ thay đổi cần ghi |
| --- | --- | --- |
| **Data inventory** | Những tập dữ liệu/tài sản nào tồn tại và do ai sở hữu? | Bảng có trường `phone_number`, phân loại là thông tin cá nhân. |
| **Data map** | Tập dữ liệu chạy qua những nút và luồng nào? | Thêm luồng `Notification Service → SMS Provider` gửi số điện thoại. |
| **Data lineage** | Tập dữ liệu hoặc thuộc tính đích được tạo từ nguồn nào và qua phép biến đổi nào? | `notification_destination` lấy từ `customer.phone_number` theo đơn được chọn. |

Một tổ chức có thể quản lý cả ba trong cùng công cụ. Điều quan trọng là **các thông tin liên kết với nhau và được cập nhật nhất quán**, không phải bắt buộc dùng ba phần mềm khác nhau.

### Hậu quả của bản đồ lỗi thời

Khi bản đồ chưa ghi nhận webhook mới hoặc một log đang thu request body, người quản lý có thể đánh giá thiếu nơi chứa dữ liệu nhạy cảm. Khi khách hàng yêu cầu xóa hoặc thay đổi dữ liệu theo quy trình áp dụng, đội vận hành có thể bỏ sót queue, cache, warehouse hay đối tác. Khi có sự cố, thiếu thông tin về luồng và quyền truy cập làm chậm việc xác định phạm vi ảnh hưởng.

Bản đồ cũng không còn hỗ trợ tốt việc **tối thiểu hóa dữ liệu** nếu không chỉ ra ai đang nhận những trường không cần thiết và những bản sao tồn tại quá thời hạn.

## 2. Khi nào phải xem xét cập nhật data map?

Không nên chỉ chờ một kỳ rà soát hằng năm. Một số thay đổi cần được đưa vào đánh giá ngay trong quy trình thiết kế, review hoặc triển khai.

| Nhóm sự kiện kích hoạt | Ví dụ | Những phần data map thường bị ảnh hưởng |
| --- | --- | --- |
| **Thu thập mới** | Form bắt đầu hỏi ngày sinh, GPS, giấy tờ xác minh. | Nguồn, loại dữ liệu, mục đích, cơ sở xử lý, phân loại, retention. |
| **Thay đổi schema** | Thêm trường trong API, message hoặc database. | Trường, mapping và các consumer nhận được trường mới. |
| **Tích hợp mới** | Bật SMS, analytics SDK, webhook đối tác. | Nút nhận, luồng chuyển, khu vực xử lý và chính sách chia sẻ. |
| **Mở rộng mục đích** | Dùng dữ liệu giao dịch cho chiến dịch quảng cáo. | Mục đích, tập trường, người nhận, kiểm soát sử dụng và retention. |
| **Lưu trữ mới hoặc thay đổi vị trí** | Thêm read replica, bucket, vùng lưu, cache. | Bản sao, nơi lưu, quyền và vòng đời. |
| **Thay đổi log/monitoring** | Bật debug ghi body, chuyển sang nhà cung cấp APM. | Loại trường được ghi, hệ thống log, người nhận, thời hạn. |
| **Thay đổi retention/xóa** | Rút ngắn TTL, thay chiến lược xóa, thêm legal hold có căn cứ. | Thời gian tồn tại, điểm xóa, ngoại lệ, backup/restore. |
| **Môi trường test hoặc export** | Sao chép dữ liệu thật sang staging, tạo file CSV mới. | Môi trường, nơi nhận, dữ liệu nhạy cảm, quyền, vòng đời. |
| **Thay đổi quy trình/owner** | Chuyển team sở hữu hoặc thay nhà cung cấp. | Chủ sở hữu, người phê duyệt, hợp đồng và đầu mối xử lý. |
| **Sự cố hoặc phát hiện sai lệch** | Phát hiện log chứa email dù bản đồ ghi “metadata only”. | Bản đồ as-built, bằng chứng kiểm tra và hành động khắc phục. |
| **Ngừng tính năng/hệ thống** | Tắt webhook, xóa index hoặc ngừng nhà cung cấp. | Đóng luồng, kiểm tra dữ liệu tồn lưu và ghi lịch sử thay đổi. |

**Thay đổi về nội dung và thay đổi về đường đi đều cần xem xét.** Một luồng gửi dữ liệu đã tồn tại nhưng giờ thêm trường nhạy cảm vẫn có thể có tác động lớn hơn việc thêm một nút không chứa dữ liệu cá nhân.

## 3. Mô hình thông tin tối thiểu cho một data map có thể cập nhật

### 3.1. Nút: thành phần đang giữ hoặc xử lý dữ liệu

Một nút nên có ID ổn định và các thuộc tính để truy vết:

| Thuộc tính | Công dụng | Ví dụ |
| --- | --- | --- |
| `node_id` | Khóa liên kết với sơ đồ, inventory, ticket và mã nguồn. | `notification_service` |
| `type` | Nhận diện API, database, broker, third party, backup... | `application_service` |
| `environment` / `region` | Biết phạm vi triển khai và nơi xử lý. | `production` / vùng đã được phê duyệt |
| `owner` | Ai xác nhận dữ liệu và kiểm soát ở nút này? | Nhóm thông báo |
| `data_assets` | Các tập/trường dữ liệu có mặt tại nút. | Số nhận SMS và trạng thái gửi |
| `classification` | Nhãn dữ liệu theo chính sách áp dụng. | Thông tin cá nhân |
| `access_control` | Vai trò/tài khoản dịch vụ nào được truy cập? | Tài khoản dịch vụ gửi thông báo |
| `retention` | Mốc hoặc sự kiện kết thúc nhu cầu lưu giữ. | Theo chính sách vận hành được duyệt |
| `evidence_ref` | Bằng chứng cấu hình, hợp đồng hoặc triển khai. | ID schema, PR hoặc resource IaC |

Các thuộc tính trên có thể được lưu trong catalog và **liên kết** qua ID; không cần sao chép mọi thông tin vào từng nút vẽ trong sơ đồ.

### 3.2. Luồng: dữ liệu được chuyển từ đâu đến đâu

Với mỗi luồng, ghi rõ **nguồn → đích**, cơ chế chuyển, mục đích, nhóm dữ liệu/trường truyền, biến đổi, tần suất, bên nhận, bảo vệ trong truyền tải và cách thông tin được cập nhật hoặc xóa.

Ví dụ một mục luồng:

```yaml
flow_id: send_delivery_sms
source: notification_service
destination: approved_sms_provider
trigger: "Đơn hàng chuyển sang trạng thái đang giao"
purpose: "Gửi thông báo trạng thái giao hàng"
fields:
  - recipient_phone
  - message_text
transformation: "Chỉ lấy số điện thoại và nội dung mẫu thông báo"
classification: "personal"  # Ví dụ; theo chính sách gắn nhãn thực tế
owner: notification_team
transport: "API được bảo vệ"
retention: "Theo thỏa thuận/nhu cầu vận hành đã phê duyệt"
deletion_or_expiry: "Theo quy trình quản lý dữ liệu với bên nhận"
evidence_ref: "CHANGE-1234"
```

**Lưu ý:** Đây là mẫu metadata của bản đồ, không phải một định dạng cấu hình bắt buộc hay danh sách trường hợp pháp áp dụng trong mọi hệ thống. Trường `message_text` có thể chứa thông tin đơn hàng, nên vẫn phải xem nội dung thông điệp khi đánh giá độ nhạy cảm.

## 4. Quy trình cập nhật data map theo thay đổi

Một quy trình vận hành được có thể chia thành tám bước. Mỗi bước phải có người chịu trách nhiệm và bằng chứng tương ứng.

### Bước 1 — Ghi nhận thay đổi và phạm vi dự kiến

Khi có PR, yêu cầu nghiệp vụ, nâng cấp SDK, thay đổi hạ tầng hoặc phát hiện runtime, mở một change record ngắn với:

- Lý do thay đổi và mục đích xử lý dữ liệu.
- Tên tính năng, dịch vụ, môi trường, đội sở hữu và thời điểm dự kiến.
- Những trường/tập dữ liệu mới, bị bỏ hoặc đổi cách sử dụng.
- Những nơi nhận thêm, nơi ngừng nhận và thời hạn cần thay đổi.
- Các dấu hiệu ảnh hưởng đến dữ liệu nhạy cảm, chia sẻ bên ngoài, retention và yêu cầu xóa.

Không cần mọi chỉnh sửa code đều sửa bản đồ. Ví dụ thay tên biến cục bộ không làm đổi dữ liệu/luồng có thể không cần cập nhật. Ngược lại, bật cấu hình thu log body **có thể cần cập nhật**, dù không sửa code ứng dụng.

### Bước 2 — Xác định phần bản đồ bị tác động

Bắt đầu từ node/flow đã biết, rồi truy theo **hướng dữ liệu đi** để tìm tất cả nơi nhận trực tiếp và gián tiếp. Đặc biệt kiểm tra các nhánh ít hiển thị: queue lỗi, log/trace, cache, index, snapshot, báo cáo, export và test.

Có thể lập bảng “trước → sau”:

| Đối tượng | Trước | Sau | Hành động |
| --- | --- | --- | --- |
| Nút | Chưa có SMS provider | Thêm nhà cung cấp SMS | Tạo node và owner. |
| Luồng | Chỉ gửi email từ service nội bộ | Thêm luồng SMS | Ghi edge mới, mục đích, trường. |
| Data asset | `phone` chỉ dùng liên hệ giao hàng | Còn được dùng gửi cập nhật trạng thái | Ghi mục đích mới và nơi nhận. |
| Log | Chỉ lưu mã lỗi | Có nguy cơ ghi payload API nhà cung cấp | Xác minh và giới hạn log. |
| Retention | Quy tắc dữ liệu nguồn đã có | Phát sinh dữ liệu tại nhà cung cấp | Xác định thời hạn/đường xử lý bên nhận. |

### Bước 3 — Kiểm tra dữ liệu thật sự đi qua luồng

Đừng đánh đồng “schema cho phép nhận” với “payload đang gửi” hoặc “đã được lưu”. Cần đối chiếu hợp đồng API/event, mapping DTO, cấu hình ETL/CDC, chính sách log và bằng chứng triển khai.

Nội dung cần xác minh bao gồm:

1. Trường dữ liệu nào **được gửi** trong mỗi loại tình huống, có trường tùy chọn nào phát sinh không?
2. Bên nhận có **lưu lâu dài**, cache hay chỉ xử lý tạm? Có bản sao tiếp theo không?
3. Dữ liệu được **rút gọn, mask, tokenize hoặc tổng hợp ở đâu**, trước hay sau khi bên nhận có bản gốc?
4. Luồng có đưa thêm dữ liệu vào **log, trace, DLQ, retry, replay hoặc báo cáo** không?
5. Trường đã ngừng sử dụng có thực sự được xóa khỏi dữ liệu mới, bản sao hiện hữu và đường export hay chưa?

Cần ưu tiên bằng chứng từ cấu hình và kiểm thử có kiểm soát; không tạo thêm bản copy thông tin cá nhân chỉ để ghi lại bằng chứng.

### Bước 4 — Đánh giá ảnh hưởng classification và minimization

Với từng luồng/nơi nhận bị tác động, đánh giá:

- **Mục đích:** Có lý do sử dụng cụ thể, còn hiệu lực và có chủ sở hữu không?
- **Tính cần thiết:** Bên nhận cần toàn bộ bản ghi hay chỉ vài trường, cờ hoặc mã tham chiếu?
- **Độ nhạy cảm:** Phân loại của dữ liệu nguồn có thay đổi ở đích vì kết hợp, biến đổi hoặc làm lộ thuộc tính mới không?
- **Phạm vi chia sẻ:** Đội nội bộ, bên thứ ba hoặc vùng xử lý mới có được phê duyệt theo chính sách không?
- **Bảo vệ:** Kiểm soát quyền, mã hóa, che log, quản lý khóa, mục đích sử dụng và giới hạn export đã phù hợp chưa?
- **Vòng đời:** Bao lâu dữ liệu còn cần; cơ chế xóa/cập nhật và xử lý khi restore hoặc replay có được thiết kế chưa?

Ví dụ, nếu nhà cung cấp chỉ cần số điện thoại và mẫu nội dung để gửi SMS, không đưa `full_customer_profile`, địa chỉ, ngày sinh hay thông tin thanh toán vào API chỉ vì đối tác hỗ trợ.

### Bước 5 — Cập nhật nút, luồng và metadata liên kết

Cập nhật **cả sơ đồ lẫn cấu trúc mô tả**. Một mũi tên mới trên sơ đồ mà không có người nhận, tập trường, mục đích và retention sẽ khó dùng khi kiểm toán hoặc xóa dữ liệu.

Khi thay đổi một node, cần xem tất cả edge đi vào/đi ra. Khi thay đổi một schema, cần kiểm tra mọi consumer và dữ liệu dẫn xuất. Khi một hệ thống ngừng hoạt động, không xóa sạch lịch sử; ghi trạng thái đóng và kết quả xử lý dữ liệu tồn lưu để vẫn truy được lý do thay đổi.

### Bước 6 — Review và phê duyệt các tác động liên quan

Nhóm sản phẩm xác nhận mục đích; đội kỹ thuật xác nhận luồng thực tế và triển khai; data owner xác nhận tập dữ liệu, vòng đời và tính cần thiết; bộ phận phụ trách bảo mật/quyền riêng tư hoặc pháp chế tham gia theo mức rủi ro và quy trình nội bộ.

Không phải mọi thay đổi đều cần cùng cấp phê duyệt. Nhưng thêm dữ liệu nhạy cảm, chuyển cho bên thứ ba, thay vùng xử lý hoặc kéo dài retention nên được đánh giá theo mức độ tác động trước khi phát hành.

### Bước 7 — Đối chiếu sau khi triển khai

Sau release, so sánh **data map dự kiến** với hệ thống đang chạy:

- API/event thực tế có đúng schema và tập trường được duyệt?
- Endpoint bên nhận, queue, bucket và vùng triển khai có đúng danh mục?
- Log/trace có ghi dữ liệu không được dự kiến hay không?
- Cache, index, data warehouse và backup có tạo thêm bản sao?
- Luồng xóa, sửa và TTL có hoạt động trên các bản sao mới?
- Có collector, SDK, tính năng hoặc cờ cấu hình nào chỉ hoạt động ở production và tạo luồng chưa ghi nhận?

Nếu phát hiện sai lệch, ghi vấn đề và chủ sở hữu; **sửa hệ thống hoặc điều chỉnh bản đồ sau khi quyết định được xem xét**, không mặc nhiên coi bất cứ dữ liệu nào đang xuất hiện trong runtime là được phép.

### Bước 8 — Ghi phiên bản và lên lịch xác minh lại

Đóng thay đổi bằng ID, phiên bản bản đồ, người review, ngày hiệu lực, bằng chứng và các rủi ro/việc còn tồn. Đặt thời điểm kiểm tra lại theo độ nhạy cảm hoặc tần suất thay đổi. Bản đồ phải phân biệt được **kế hoạch chưa phát hành** và **luồng đang hoạt động**.

```mermaid
flowchart TD
    A["PR / thay đổi nghiệp vụ / drift phát hiện"] --> B["Mở change record"]
    B --> C["Xác định node, edge và dữ liệu bị ảnh hưởng"]
    C --> D["Đối chiếu schema, cấu hình, dòng xử lý thực tế"]
    D --> E["Đánh giá mục đích, minimization, phân loại, quyền, retention"]
    E --> F{"Có vấn đề chưa xử lý?"}
    F -- "Có" --> G["Sửa thiết kế hoặc đưa ra quyết định kiểm soát"]
    G --> D
    F -- "Không" --> H["Cập nhật data map và inventory liên kết"]
    H --> I["Review theo mức tác động"]
    I --> J["Triển khai và xác minh as-built"]
    J --> K{"Có drift?"}
    K -- "Có" --> G
    K -- "Không" --> L["Đánh dấu phiên bản hiện hành, lưu bằng chứng"]
```

## 5. Ví dụ xuyên suốt: thêm SMS thông báo giao hàng

### 5.1. Hệ thống trước thay đổi

Một nền tảng bán hàng lưu số điện thoại người nhận để liên hệ giao hàng. Dịch vụ đơn hàng phát thông điệp `order_status_changed` chứa `order_id` và trạng thái. Chưa có nhà cung cấp gửi SMS.

```mermaid
flowchart LR
    U["Người mua"] --> O["Order Service"]
    O --> D[("Orders DB")]
    O --> Q["Event Broker: order_id + status"]
    Q --> T["Tracking Service"]
    O --> L[("Log kỹ thuật tối giản")]
```

**Yêu cầu mới:** khi đơn chuyển sang “đang giao”, gửi thông báo SMS đến số điện thoại người nhận. Đây là yêu cầu tạo **mục đích xử lý và luồng đến bên thứ ba mới**; data map phải được cập nhật trước và xác minh sau triển khai.

### 5.2. Thiết kế mới và mức dữ liệu tối thiểu

Một phương án giữ event trạng thái đơn tối giản; Notification Service nhận `order_id` và trạng thái, sau đó truy vấn có kiểm soát để lấy đúng số điện thoại khi cần gửi.

```mermaid
flowchart LR
    O["Order Service"] --> Q["Event: order_id + status"]
    Q --> N["Notification Service"]
    N --> A["Order Contact API: số điện thoại theo mã đơn"]
    A --> D[("Orders DB")]
    N --> S["SMS Provider: số + nội dung phù hợp"]
    N --> L[("Log: request_id, kết quả, mã lỗi")]
```

Phương án này giảm khả năng **số điện thoại bị nhân bản đến mọi consumer** của broker. Tuy nhiên, không mặc nhiên tránh được mọi bản sao: nhà cung cấp SMS có thể lưu dữ liệu nhận; hệ thống retry có thể lưu số điện thoại và nội dung; log hoặc APM có thể chụp payload. Tất cả phải được kiểm kê.

Bộ trường minh họa của thông điệp nội bộ:

```json
{
  "event_id": "evt_01",
  "order_id": "ord_982",
  "new_status": "OUT_FOR_DELIVERY",
  "occurred_at": "2026-11-30T06:00:00Z"
}
```

Payload gửi nhà cung cấp minh họa:

```json
{
  "recipient_phone": "+84900000000",
  "message_text": "Don hang cua ban dang duoc giao."
}
```

Các giá trị trên là dữ liệu ví dụ. Với hệ thống thực, nội dung tin nhắn phải được review để không tiết lộ thông tin nhạy cảm qua màn hình khóa điện thoại hoặc qua bên nhận không cần thiết. Cần xác định căn cứ xử lý và yêu cầu thông báo/đồng ý phù hợp với mục đích thực tế, không suy ra mọi SMS đều có cùng điều kiện.

### 5.3. Cập nhật bản đồ bằng một change record

| Đối tượng | Cần bổ sung hoặc xác minh | Chủ sở hữu đề xuất |
| --- | --- | --- |
| `notification_service` | Node xử lý trạng thái, gọi Contact API và SMS provider. | Nhóm thông báo |
| `order_contact_api` | Flow tra số điện thoại theo mã đơn, giới hạn quyền và trường trả về. | Nhóm đơn hàng |
| `sms_provider` | Nhà cung cấp, vùng xử lý, dữ liệu nhận, chính sách lưu/xóa, đầu mối hỗ trợ. | Nhóm tích hợp + quản trị nhà cung cấp |
| `send_delivery_sms` | Edge từ Notification Service đến provider; mục đích và tập trường. | Nhóm thông báo |
| `notification_retry_store` | Có lưu payload hoặc thông tin lỗi không, TTL và cách xóa? | Nhóm vận hành thông báo |
| `notification_log` | Cấm log số điện thoại/body mặc định, ghi mã tương quan và kết quả. | Nhóm ứng dụng + giám sát |
| `notification_deletion_flow` | Nếu thông tin liên hệ được sửa/xóa, các hàng đợi chờ và provider xử lý thế nào? | Data owner + nhóm tích hợp |

Nếu chưa xác định được retention hoặc hành vi xóa của provider, change record phải ghi rõ **điểm chưa xác minh, người chịu trách nhiệm và biện pháp xử lý** trước khi kết luận luồng đã đáp ứng yêu cầu.

### 5.4. Lưu lịch sử trước và sau

Một ví dụ metadata đơn giản:

```yaml
change_id: CHANGE-1234
feature: delivery-sms
map_version_before: "1.8"
map_version_after: "1.9"
lifecycle_state: "implemented-and-verified"
reason: "Gửi cập nhật trạng thái giao hàng bằng SMS"
nodes_added:
  - notification_service
  - approved_sms_provider
flows_added:
  - flow_id: lookup_delivery_phone
    source: notification_service
    destination: order_contact_api
    fields: [order_id, recipient_phone]
  - flow_id: send_delivery_sms
    source: notification_service
    destination: approved_sms_provider
    fields: [recipient_phone, message_text]
control_review:
  classification: "personal"
  data_minimization: "Không phát số điện thoại lên event chung"
  log_policy: "Không ghi số điện thoại hoặc body mặc định"
  retention: "Theo chính sách/thoả thuận đã được duyệt"
  deletion: "Có quy trình cho retry, lưu tại provider và restore"
owners:
  business: fulfillment_product
  technical: notification_team
evidence:
  - "API contract review"
  - "Provider configuration review"
  - "Integration test"
```

Trường `lifecycle_state` chỉ được dùng là `implemented-and-verified` khi có bằng chứng thực tế. Nếu mới là thiết kế dự kiến, phải thể hiện đúng trạng thái như `proposed` hoặc `approved-pending-release`.

### 5.5. Kiểm tra sau phát hành

- Event `order_status_changed` có còn giới hạn ở `order_id` và trạng thái theo thiết kế không?
- Contact API có chỉ trả số điện thoại cho dịch vụ được phép và không thêm trường hồ sơ khác không?
- Log, error reporting, trace và retry/DLQ có giữ số điện thoại hoặc nội dung tin nhắn ngoài phạm vi đã duyệt không?
- Tài khoản dịch vụ có được phân quyền tối thiểu để gọi provider không?
- Provider lưu dữ liệu ở đâu, chia sẻ cho ai và hết hạn thế nào? Nếu không xác minh được thì đã được ghi thành vấn đề cần xử lý chưa?
- Khi thay số điện thoại trước giờ gửi, hệ thống lấy dữ liệu mới hay tiếp tục gửi theo bản sao cũ? Điều kiện vận hành và giới hạn trách nhiệm phải được thiết kế.
- Khi bỏ tính năng SMS, ai thu hồi khóa API, đóng retry, vô hiệu hóa luồng và xử lý dữ liệu tồn lưu?

Một bản đồ được cập nhật tốt phải trả lời được những câu hỏi này mà không cần lần mò toàn bộ hệ thống từ đầu.

## 6. Cập nhật theo hai chiều: bổ sung và loại bỏ dữ liệu

Nhiều nhóm chỉ vẽ mũi tên **mới** mà quên xóa hoặc đóng luồng **đã ngừng sử dụng**. Vì thế, một đợt cập nhật cần phân biệt:

| Loại thay đổi | Hành động trên data map | Việc cần kiểm tra thêm |
| --- | --- | --- |
| **Add** | Thêm node/flow/data asset mới, phân loại và mục đích. | Retention, quyền, bên nhận, test, backup. |
| **Modify** | Cập nhật trường, biến đổi, vị trí, người nhận hoặc thời hạn. | Tác động downstream và khả năng tương thích. |
| **Remove** | Đánh dấu ngừng tạo dữ liệu/luồng, giữ lịch sử thay đổi. | Dữ liệu cũ còn ở cache, warehouse, backup, file export, đối tác không? |
| **Split** | Một luồng thành nhiều flow theo mục đích/consumer. | Mỗi nhánh cần owner, trường và vòng đời riêng. |
| **Merge** | Nhiều nguồn thành tập dẫn xuất dùng chung. | Phân loại lại do khả năng kết hợp, liên kết định danh và rủi ro mới. |
| **Move** | Đổi vùng/môi trường/nền tảng xử lý. | Tính nhất quán, địa điểm lưu, bản sao tạm, cơ chế khôi phục. |

**Ví dụ loại bỏ:** tổ chức ngừng xuất hồ sơ khách hàng sang công cụ BI cũ. Bản đồ phải ghi luồng không còn hoạt động, nhưng cũng phải theo dõi file/bảng tồn lưu tại BI, job scheduler, cache, báo cáo tải xuống và thời hạn backup. Chỉ xóa mũi tên khỏi sơ đồ sẽ làm mất dấu những bản sao còn phải xử lý.

## 7. Giữ data map nhất quán với inventory, classification và retention

Một thay đổi có thể cần cập nhật nhiều loại metadata liên quan. Không nên sửa sơ đồ mà bỏ qua các thông tin có tác dụng bảo vệ dữ liệu.

| Quyết định | Cần đối chiếu với data map | Lỗi thường gặp |
| --- | --- | --- |
| **Inventory** | Asset, tập trường, owner và vị trí lưu có mặt trên bản đồ chưa? | Node mới không được ghi vào danh mục dữ liệu. |
| **Classification** | Nhãn nhạy cảm đúng với trường thực sự xuất hiện ở từng nơi nhận? | Gán nhãn “nội bộ” cho tập có số điện thoại/địa chỉ. |
| **Purpose limitation** | Mỗi flow có mục đích riêng? Mục đích có đổi khi thêm consumer? | Dùng một feed nghiệp vụ cho quảng cáo mà không đánh giá lại. |
| **Minimization** | Consumer chỉ nhận những trường cần thiết? | Phát nguyên object khách hàng qua tất cả event. |
| **Access control** | Ai/ứng dụng nào được đọc, xuất hoặc restore dữ liệu? | Bên nhận mới dùng tài khoản có quyền quá rộng. |
| **Masking/tokenization** | Xử lý diễn ra trước hay sau khi dữ liệu đến đích? | Tưởng đã mask trong UI nên data lake cũng an toàn. |
| **Retention/deletion** | Các kho, bản sao và luồng xóa có thời hạn/cơ chế rõ? | Chỉ đặt TTL ở bảng chính, bỏ qua queue/backup/đối tác. |
| **Testing** | Có luồng production → staging hoặc bản dump để test? | Coi dữ liệu test là ngoài phạm vi data map. |

Đặc biệt, **gắn nhãn không thay thế minimization**. Một luồng chứa dữ liệu nhạy cảm có thể cần kiểm soát chặt; nhưng nếu trường đó không cần cho mục đích, giải pháp ưu tiên là **không gửi**. Một tập tổng hợp cũng có thể có nguy cơ tái nhận diện khi nhóm quá nhỏ hoặc có khả năng kết hợp với nguồn khác.

## 8. Tự động hóa phát hiện sai lệch (data map drift)

**Drift** là chênh lệch giữa bản đồ được phê duyệt với dữ liệu hoặc luồng hệ thống thực tế. Có hai loại phổ biến:

- **Document drift:** code/hạ tầng đã thay đổi nhưng bản đồ chưa cập nhật.
- **Implementation drift:** bản đồ mô tả luồng đã được phê duyệt nhưng triển khai thực tế lại có thêm trường, bên nhận, bản sao hoặc retention khác.

Không có một công cụ tự động nào thấy hết mọi luồng. Kết hợp nhiều nguồn bằng chứng:

| Nguồn tự động hoặc bán tự động | Có thể phát hiện | Không thể tự suy luận đầy đủ |
| --- | --- | --- |
| **OpenAPI, GraphQL/schema registry** | Thêm/bớt trường request, response, event. | Mục đích nghiệp vụ và trường nào thực tế được lưu. |
| **Database migration/catalog** | Thêm bảng/cột, view, index, vật thể mới. | Cách dữ liệu ra ngoài DB và hợp lệ của việc thu thập. |
| **Infrastructure as Code** | Bucket, queue, replica, cache, vùng triển khai, backup. | Mọi file export thủ công hoặc luồng bên thứ ba. |
| **ETL/ELT, CDC, DAG metadata** | Nguồn–đích của pipeline, lịch và phép biến đổi đã khai báo. | Tập trường nhạy cảm thực tế nếu cấu hình động. |
| **Network/API gateway/service mesh telemetry** | Kết nối dịch vụ và endpoint bên nhận. | Nội dung payload khi đã mã hóa hoặc mục đích dữ liệu. |
| **DLP/classification scanning có kiểm soát** | Dấu hiệu dữ liệu nhạy cảm ở một số kho/log. | Quyền sử dụng hợp lệ và đầy đủ mọi luồng chưa được quét. |
| **PR/change ticket** | Lý do dự kiến và review tác động. | Hệ thống production có đúng như kế hoạch không. |
| **Xác nhận data owner và nhà cung cấp** | Mục đích, người nhận và quy tắc xử lý. | Chênh lệch cấu hình runtime nếu chưa kiểm thử. |

### Quy trình phát hiện và xử lý drift

1. Lấy **bản đồ phiên bản hiện hành** làm cơ sở đối chiếu.
2. Thu metadata thực tế từ nguồn đáng tin cậy và phạm vi được phép; tránh xuất dữ liệu nhạy cảm làm bằng chứng.
3. Ghép các đối tượng bằng ID ổn định (asset, service, flow, schema, resource); với tên không ổn định, lưu bảng ánh xạ.
4. So sánh **node, edge, trường, môi trường, người nhận, retention và owner**; phân biệt thay đổi dự kiến đang chờ phát hành.
5. Tạo cảnh báo hoặc issue có **mức độ ưu tiên, dữ liệu bị ảnh hưởng, owner và bằng chứng**.
6. Xác minh thủ công nguyên nhân; sửa cấu hình thực tế hoặc đề xuất bản đồ mới theo quy trình phê duyệt.
7. Chạy lại kiểm tra và đóng vấn đề khi có xác nhận.

Drift chứa dữ liệu nhạy cảm mới hoặc chia sẻ ngoài tổ chức cần ưu tiên cao hơn sai lệch tên hiển thị. Tự động cập nhật bản đồ theo mọi thứ quan sát được **có thể hợp thức hóa một luồng không được phê duyệt**; cần một bước review có trách nhiệm.

## 9. Đưa cập nhật data map vào quy trình phát triển

Thay vì coi data map là tài liệu tách rời, liên kết nó với công việc phát triển và vận hành.

### 9.1. Trong thiết kế tính năng

Yêu cầu người thiết kế xác định nguồn, trường dữ liệu, nơi nhận, mục đích và vòng đời trước khi chốt hợp đồng API/event. Dùng bản đồ để hỏi liệu một consumer có cần dữ liệu định danh hay chỉ cần trạng thái/tổng hợp.

### 9.2. Trong pull request và thay đổi hạ tầng

Nếu PR thêm trường vào `customer_profile` và event phát toàn bộ entity, review phải đánh giá **tất cả subscriber**. Một thay đổi trong DTO có thể mở rộng chia sẻ mà không có API mới.

Mẫu checklist PR:

```markdown
## Data flow impact
- [ ] Không thay đổi dữ liệu/luồng (đã giải thích)
- [ ] Có thay đổi: đã cập nhật node, edge, trường, owner và mục đích
- [ ] Đã review classification, minimization, access, retention và deletion
- [ ] Đã xem log, trace, cache, queue/DLQ, analytics, backup và test
- [ ] Liên kết change record và phiên bản data map
- [ ] Có kế hoạch xác minh as-built sau khi phát hành
```

Trong mẫu thực tế nên chọn **một trong hai trạng thái** “không thay đổi” hoặc “có thay đổi”, rồi điền các bước tương ứng; không đánh dấu đồng thời.

### 9.3. Trong triển khai và vận hành

Có thể coi bản đồ dự kiến là một tiêu chí release với thay đổi dữ liệu quan trọng. Sau triển khai, xác minh bằng contract test, cấu hình resource, telemetry hoặc kiểm tra luồng thử có kiểm soát. Ghi lại trạng thái as-built và thời điểm áp dụng.

Trong vận hành, đặt chu kỳ rà soát theo mức độ nhạy cảm và tần suất thay đổi. Các lần thay đổi retention, phục hồi backup, chuyển nhà cung cấp hoặc xử lý sự cố nên kích hoạt kiểm tra map ngay, không phải đợi cuộc họp định kỳ.

## 10. Quản lý phiên bản và tính đúng thời điểm

Một bản đồ có thể đang mô tả **hệ thống hiện hành**, **thay đổi đã duyệt nhưng chưa triển khai** và **hệ thống lịch sử**. Nếu không quản lý phiên bản, người dùng dễ nhầm dữ liệu đã có ở một đích từ trước khi luồng thực sự được bật.

Mỗi thay đổi nên có metadata:

| Trường | Vai trò |
| --- | --- |
| `map_version` | Phiên bản hoặc commit/ID đã được duyệt. |
| `change_id` | Liên kết ticket, PR, quyết định kiến trúc. |
| `effective_from` | Khi phiên bản bắt đầu phản ánh hệ thống thực tế. |
| `lifecycle_state` | `proposed`, `approved`, `deployed`, `verified`, `retired`... |
| `reviewers` | Người phụ trách xác nhận nội dung và kiểm soát. |
| `evidence_refs` | Schema, IaC, test hoặc kết quả đối chiếu. |
| `previous_version` | Nối lịch sử thay đổi và phục vụ điều tra. |
| `open_issues` | Sai lệch hoặc việc chưa hoàn tất cùng owner. |

Một phiên bản **được phê duyệt** chưa chứng minh đã **triển khai và xác minh**. Vì thế nên lưu trạng thái tách biệt thay vì cập nhật ngày hiệu lực theo dự đoán. Khi rollback, kiểm tra lại những luồng bị tắt, dữ liệu đã tạo trong thời gian thay đổi và tác động đến các bản sao đã tồn tại.

Không lưu thông tin nhạy cảm, mật khẩu hay token vào tài liệu data map để “dễ tham khảo”. Tài liệu nên dùng **tên trường, nhãn, ID tài nguyên và tham chiếu có kiểm soát**.

## 11. Kiểm tra chất lượng bản đồ trước và sau cập nhật

Một bản đồ “đẹp” chưa chắc đúng. Kiểm tra theo ba lớp:

**Đầy đủ:** Có tất cả node, flow, bản sao quan trọng và bên nhận liên quan không? Có bỏ qua log, DLQ, data warehouse, export, backup và test không?

**Đúng:** Trường dữ liệu, mục đích, nơi nhận, classification, owner, retention và cơ chế xóa có phản ánh đúng triển khai không? Nếu mô tả chỉ là thiết kế dự kiến, trạng thái đã ghi rõ chưa?

**Có thể hành động:** Khi cần xóa một loại dữ liệu, khắc phục lộ lọt hoặc ngừng một nhà cung cấp, người vận hành có lần ra các nơi liên quan và liên hệ đúng owner không?

Bộ tiêu chí nghiệm thu gợi ý:

- [ ] Node, edge và data asset mới/đổi/ngừng có ID ổn định và liên kết lịch sử.
- [ ] Mỗi luồng quan trọng ghi nguồn, đích, mục đích, tập trường và owner.
- [ ] Dữ liệu nhạy cảm có nhãn và biện pháp bảo vệ theo chính sách.
- [ ] Đã đánh giá có thể loại bỏ trường, dùng dữ liệu tổng hợp hoặc chỉ truy cập nguồn theo nhu cầu.
- [ ] Quyền truy cập và phạm vi chia sẻ bên thứ ba/vùng dữ liệu được review.
- [ ] Có retention, điểm xóa/biến đổi, xử lý backup, replay và bản sao tồn lưu phù hợp.
- [ ] Bản đồ dự kiến và runtime đã được đối chiếu; drift có issue rõ ràng.
- [ ] Có change record, phiên bản, người phê duyệt, ngày hiệu lực và bằng chứng kiểm tra.
- [ ] Khi loại bỏ một luồng, đã xem dữ liệu lịch sử còn ở những nơi nhận trước đây.

## 12. Chỉ số để giữ data map không lỗi thời

| Chỉ số | Gợi ý đo | Điều cần lưu ý |
| --- | --- | --- |
| **Coverage của luồng quan trọng** | Số flow quan trọng đã được ghi map và xác minh / tổng flow quan trọng đã phát hiện. | Mẫu số phải dựa trên phát hiện thực tế; không tự lấy từ map rồi đạt 100%. |
| **Tỷ lệ flow có owner/mục đích** | Số flow có owner và purpose hợp lệ / tổng flow đang hoạt động. | Có owner không đồng nghĩa purpose được chấp thuận. |
| **Tỷ lệ flow nhạy cảm có retention/xóa** | Flow/kho chứa dữ liệu nhạy cảm có quy tắc vòng đời / tổng số liên quan. | Ngoại lệ hợp lệ cần ghi rõ, không mặc định trường trống là “không cần”. |
| **Thời gian cập nhật sau thay đổi** | Khoảng từ khi thay đổi có hiệu lực đến khi bản đồ as-built được xác minh. | Với thay đổi nhạy cảm, nên review trước khi triển khai. |
| **Drift tồn đọng** | Số sai lệch còn mở, phân theo độ nhạy cảm và tuổi. | Không chỉ đếm số lượng mà cần xét mức ảnh hưởng. |
| **Tỷ lệ thay đổi data-impact đã được review** | PR/release có thay đổi dữ liệu đã đánh giá bản đồ / tổng thay đổi liên quan. | Dùng tiêu chí nhận diện thay đổi nhất quán. |
| **Tỷ lệ luồng đã đóng có xử lý tồn lưu** | Flow retired có kế hoạch và bằng chứng xử lý dữ liệu cũ / tổng flow retired. | Chú ý backup, export và nhà cung cấp. |

Không nên áp đặt một chỉ số phần trăm làm bằng chứng an toàn tuyệt đối. Dữ liệu bị bỏ sót trong phạm vi phát hiện có thể khiến mọi KPI trông tốt nhưng bản đồ vẫn không đầy đủ.

## 13. Sai lầm phổ biến khi cập nhật

**“Chỉ vẽ thêm mũi tên là đủ.”** Nếu thiếu trường dữ liệu, mục đích, người nhận, owner và retention, mũi tên không giúp đánh giá tối thiểu hóa hoặc thực hiện xóa.

**“Schema mới không thêm hệ thống nên không ảnh hưởng map.”** Thêm một trường có thể khiến tất cả consumer của event hoặc log nhận dữ liệu nhạy cảm dù topology không đổi.

**“Data map do một nhóm bảo mật tự quản lý.”** Đội bảo mật có thể quy định tiêu chí, nhưng chủ sở hữu nghiệp vụ và kỹ thuật phải cung cấp, xác minh nội dung và chịu trách nhiệm về thay đổi ở hệ thống của họ.

**“Tự phát hiện bằng công cụ là đủ chính xác.”** Scanner hiếm khi xác nhận được lý do xử lý, dữ liệu bên thứ ba đã lưu, bản export thủ công hoặc những ngoại lệ retention hợp lệ.

**“Đã xóa flow khỏi map thì dữ liệu không còn.”** File export, snapshot, warehouse, cache và đối tác có thể vẫn giữ bản cũ. Phải theo dõi việc ngừng tạo dữ liệu và xử lý dữ liệu tồn lưu như hai nhiệm vụ riêng.

**“Luồng đã mã hóa thì không cần cập nhật.”** Mã hóa bảo vệ một số trạng thái dữ liệu nhưng không làm biến mất nhu cầu kiểm kê người nhận, mục đích, trường dữ liệu và vòng đời.

**“Bản đồ là tài liệu chỉ cần làm trước kiểm toán.”** Hệ thống có thể đổi sau mỗi release; nếu chỉ cập nhật theo mùa, bản đồ sẽ trở nên thiếu tin cậy đúng lúc cần xử lý sự cố.

## 14. Bài tập thực hành: cập nhật map khi thêm analytics SDK

**Bối cảnh:** ứng dụng thương mại điện tử có màn hình xem đơn hàng. Data map hiện ghi `Order Service → Orders DB` và `Order Service → Notification Service`. Nhóm sản phẩm muốn cài một SDK analytics để **đếm lượt mở màn hình theo ngày**. SDK mặc định có thể thu `user_id`, `order_id`, `device_id`, `screen_name`, `timestamp_ms` và vị trí thiết bị nếu được cấu hình.

**Nhiệm vụ:**

1. Chỉ rõ node, edge và tập dữ liệu mới phải xem xét bổ sung vào data map.
2. Với mục đích chỉ đếm lượt mở theo ngày, đề xuất dữ liệu tối thiểu và luồng tổng hợp khả thi.
3. Nêu ít nhất bốn nơi hoặc cơ chế có thể tạo bản sao chưa được mô tả.
4. Liệt kê các metadata phải hỏi SDK provider trước khi phê duyệt.
5. Đưa ra các kiểm tra as-built và cách xử lý nếu SDK lén gửi vị trí thiết bị ngoài thiết kế.

**Lời giải tham khảo:**

- Xem xét node **client analytics adapter**, **collector/backend**, **analytics provider hoặc kho tổng hợp**, và các edge phát sinh. Cần biết SDK thực sự kết nối đến bên nào, vùng xử lý và những trường được gửi.
- Nếu chỉ cần **số lượt theo ngày**, có thể phát sự kiện `screen_opened` với `screen_name` và ngày hoặc tổng hợp đếm ở backend; không cần `user_id`, `order_id`, `device_id` hay vị trí chính xác theo mục tiêu đã nêu. Nếu muốn đếm **người dùng duy nhất** hoặc phân tích hành trình cá nhân, đó là mục đích khác cần đánh giá lại.
- Kiểm tra SDK queue/buffer trên thiết bị, collector, log, retry/DLQ, kho analytics, dashboard, export và backup.
- Với provider, cần biết tập trường nhận, nơi lưu, bên xử lý tiếp theo, retention, cách xóa, quyền truy cập, thay đổi cấu hình và cơ chế kiểm tra/giới hạn thu thập. Cần review yêu cầu bảo vệ và cơ sở xử lý phù hợp thực tế.
- Kiểm tra payload trong môi trường có kiểm soát và cấu hình production, contract/schema, log và các đích nhận. Nếu xuất hiện vị trí ngoài thiết kế, ghi nhận drift, ngăn luồng hoặc sửa SDK/cấu hình, xử lý dữ liệu đã thu theo quy trình, rồi mới đánh dấu bản đồ đã xác minh.

**Tiêu chí tự đánh giá:** bản cập nhật phải bao gồm **nguồn, đích, nội dung, mục đích, nhãn phân loại, quyền, retention, bản sao và owner**; phân biệt trạng thái dự kiến với trạng thái đã chạy; có cách kiểm chứng và xử lý luồng không được phê duyệt.

## 15. Quy tắc áp dụng trong công việc

Đối với mỗi thay đổi có ảnh hưởng đến dữ liệu, hãy tự hỏi ba điều liên tiếp:

1. **Điều gì đã thay đổi trong dữ liệu hoặc đường đi?** Nút, luồng, trường, mục đích, nơi nhận, bản sao, quyền, thời hạn, cơ chế xóa hoặc vị trí triển khai?
2. **Bản đồ và các metadata liên kết đã phản ánh thay đổi đó chưa?** Có owner, classification, đánh giá minimization, retention và lịch sử quyết định không?
3. **Có bằng chứng hệ thống thực tế đúng như bản đồ không?** Contract test, cấu hình, nguồn log đã xử lý nhạy cảm, dữ liệu định tuyến, xác nhận của đối tác hoặc kiểm tra runtime có kiểm soát?

Một data map được cập nhật có giá trị khi giúp đội sản phẩm, kỹ thuật và bảo mật **ra quyết định về dữ liệu đang tồn tại thực sự**: biết cần giảm chia sẻ ở đâu, phát hiện bản sao dư thừa, phân loại chính xác và xử lý retention/xóa trên toàn bộ vòng đời. Vì vậy, cập nhật data map phải là một phần của thay đổi hệ thống và hoạt động vận hành thường xuyên, có người chịu trách nhiệm và có bằng chứng kiểm chứng.

