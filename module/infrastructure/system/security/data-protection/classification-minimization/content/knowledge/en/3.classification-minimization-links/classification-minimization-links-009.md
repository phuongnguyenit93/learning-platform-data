# Label và automation: Kết nối phân loại dữ liệu với tối thiểu hóa tự động

> **Chương:** Mối liên hệ  
> **Phạm vi học:** Phân loại và tối thiểu hóa dữ liệu trong toàn bộ vòng đời: kiểm kê, gắn nhãn nhạy cảm, xác định mục đích, giới hạn chia sẻ, masking, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **label** (nhãn mô tả dữ liệu) với **automation** (cơ chế tự động phát hiện, gắn nhãn, quyết định hoặc thực thi chính sách).
2. Thiết kế tập nhãn đủ dùng để phục vụ phân loại độ nhạy cảm, mục đích, phạm vi chia sẻ và vòng đời dữ liệu.
3. Giải thích cách nhãn di chuyển qua bảng dữ liệu, API, sự kiện, log, bản sao, tập dữ liệu phân tích và dữ liệu kiểm thử.
4. Chuyển yêu cầu quản trị thành luật tự động về quyền truy cập, masking, xuất dữ liệu, retention và xóa.
5. Nhận diện **false positive**, **false negative**, nhãn cũ, đứt gãy lineage và tác hại của việc coi nhãn như một kết luận tuyệt đối.
6. Đề xuất quy trình có chủ sở hữu, điểm duyệt ngoại lệ, kiểm thử và chỉ số đo lường để vận hành tự động hóa an toàn.

## 1. Vì sao label và automation phải đi cùng nhau?

Trong một hệ thống dữ liệu, **label** trả lời câu hỏi: *“Dữ liệu này thuộc loại nào và cần được xử lý theo chính sách gì?”* **Automation** giúp thực hiện liên tục các bước: *phát hiện dữ liệu*, *đề xuất hoặc gắn nhãn*, *kiểm tra chính sách*, *áp dụng hành động*, *ghi nhận bằng chứng* và *phát hiện sai lệch*.

Ví dụ, cột `customers.phone_number` được gắn nhãn `personal.contact` và `sensitivity=confidential`. Từ nhãn đó, nền tảng có thể tự động đề xuất masking ở giao diện hỗ trợ, loại khỏi log và cảnh báo khi xuất sang một hệ thống báo cáo không có mục đích sử dụng phù hợp.

Tuy nhiên, **một nhãn không tự bảo vệ dữ liệu**: nhãn chỉ trở thành hữu ích khi được nối với luật truy cập, cơ chế thực thi, người chịu trách nhiệm và kiểm tra kết quả. Tương tự, tự động hóa có thể nhanh nhưng vẫn sai nếu phát hiện nhầm hoặc thiếu ngữ cảnh nghiệp vụ.

| Thành phần | Vai trò | Giới hạn |
| --- | --- | --- |
| **Data label / tag** | Ghi nhận thuộc tính như loại dữ liệu, độ nhạy cảm, mục đích hoặc kỳ lưu giữ | Không tự ngăn truy cập hay xóa dữ liệu |
| **Classification** | Phân loại dữ liệu theo quy tắc và ngữ cảnh | Nhầm lẫn khi nội dung mơ hồ hoặc nhãn chưa cập nhật |
| **Data lineage** | Theo dõi nguồn, phép biến đổi và nơi dữ liệu đi đến | Có thể thiếu đường đi qua mã tùy biến, file thủ công hoặc tích hợp ngoài |
| **Policy engine** | Đánh giá quy tắc dựa trên nhãn và ngữ cảnh truy cập | Cần đầu vào, quyền và ngữ cảnh đúng |
| **Enforcement point** | Thực thi cho phép/từ chối, lọc trường, masking, chặn xuất, xóa | Không kiểm soát được các đường đi chưa tích hợp |
| **Audit / monitoring** | Ghi nhận quyết định và phát hiện ngoại lệ | Nếu thiết kế sai lại tạo thêm bản sao thông tin nhạy cảm |

Một giải pháp tốt phải liên kết được chuỗi **dữ liệu → nhãn → chính sách → hành động → bằng chứng kiểm soát**, đồng thời cho phép rà soát và sửa sai.

## 2. Những loại label cần phân biệt

Không nên dồn mọi thông tin vào một nhãn `sensitive=true`. Nhu cầu của mô-đun phân loại và tối thiểu hóa dữ liệu thường cần nhiều chiều độc lập:

| Nhóm nhãn | Ví dụ minh họa | Trả lời câu hỏi |
| --- | --- | --- |
| **Loại thông tin** | `personal.contact.phone`, `financial.payment_reference`, `credential.secret` | Dữ liệu mô tả điều gì? |
| **Mức độ nhạy cảm** | `public`, `internal`, `confidential`, `restricted` | Nếu lộ hoặc bị dùng sai, mức độ ảnh hưởng ra sao? |
| **Mục đích sử dụng** | `purpose.delivery`, `purpose.fraud_prevention` | Tại sao cần xử lý? |
| **Phạm vi sử dụng/chia sẻ** | `recipient.carrier`, `access.support_authorized` | Ai được dùng và dùng ở bước nào? |
| **Vòng đời** | `retention.order_fulfillment`, `deletion.trigger_order_closed` | Khi nào cần giữ, chuyển trạng thái hoặc xóa? |
| **Nguồn và trạng thái** | `source.user_provided`, `environment.production` | Dữ liệu đến từ đâu, ở môi trường nào? |
| **Độ tin cậy của phân loại** | `classification.review_required`, `confidence=0.72` | Nhãn đã được xác thực hay chỉ là gợi ý tự động? |

Đây là **bộ nhãn minh họa**, không phải chuẩn bắt buộc của một nền tảng cụ thể. Doanh nghiệp phải xây dựng từ điển nhãn, quy tắc đặt tên, thứ tự ưu tiên và cách xử lý xung đột.

### 2.1. Nhãn nhạy cảm không đồng nghĩa với nhãn mục đích

Cùng một địa chỉ giao hàng có thể có:

```yaml
# Ví dụ metadata khái niệm; không phải cú pháp cấu hình cho mọi sản phẩm.
field: orders.delivery_address
data_category: personal.location.address
sensitivity: confidential
allowed_purposes:
  - delivery
allowed_recipients:
  - shipping_service
  - approved_carrier
retention_rule: fulfillment_schedule
classification:
  source: owner_review
  state: confirmed
```

`sensitivity=confidential` thể hiện yêu cầu bảo vệ; `allowed_purposes=delivery` thể hiện lý do sử dụng; `retention_rule` chỉ tới quy tắc vòng đời cần được định nghĩa riêng. Nhãn `confidential` **không tự chứng minh** rằng mọi nhân viên có quyền xem dữ liệu nội bộ đều được xem địa chỉ.

Ngược lại, một trường ít nhạy cảm vẫn có thể **không cần thiết** cho mục đích hiện tại. Tối thiểu hóa phải xét cả độ liên quan và tính cần thiết, không chỉ dựa trên mức độ nhạy cảm.

### 2.2. Phân loại theo cấp phù hợp

Nhãn có thể được đặt ở nhiều mức: **nguồn dữ liệu, database, bảng, cột, tài liệu, đối tượng, bản ghi, message hoặc một trường trong payload**.

- Gắn nhãn cấp bảng dễ triển khai nhưng có thể quá thô: `orders` chứa cả mã đơn và địa chỉ.
- Gắn nhãn cấp cột hữu ích cho masking, projection và lọc trường.
- Gắn nhãn cấp dòng/bản ghi cần thiết nếu mức nhạy cảm hoặc quyền truy cập phụ thuộc khách hàng, vùng pháp lý, trạng thái đồng ý hay nghiệp vụ.
- Gắn nhãn cấp tập dữ liệu dẫn xuất giúp quản lý file export, báo cáo tổng hợp và dữ liệu đã biến đổi.

Không phải nền tảng nào cũng hỗ trợ mọi cấp nhãn. Thiết kế phải chỉ rõ nơi lưu nhãn, nơi đánh giá chính sách và phạm vi bảo đảm của từng công cụ.

## 3. Từ label sang hành động: không chỉ “gắn nhãn xong là đủ”

Một bảng ánh xạ mẫu:

| Dữ liệu và điều kiện | Chính sách dự kiến | Hành động thực thi |
| --- | --- | --- |
| `personal.contact` trong ứng dụng hỗ trợ | Người hỗ trợ chỉ cần nhận diện một phần số liên lạc | Hiển thị số đã che; chỉ mở đầy đủ qua quyền và mục đích phù hợp |
| `credential.secret` ở bất kỳ log nào | Không ghi bí mật xác thực vào log | Chặn field từ logger/interceptor; kiểm tra đường lỗi |
| `personal.location.address` khi tính phí theo vùng | Chỉ cần mã khu vực | Chuyển thành `region_code`, không gửi địa chỉ đầy đủ |
| `purpose.delivery` tới đối tác giao hàng hợp lệ | Chia sẻ tập trường đủ để giao kiện hàng | Field allowlist, kiểm soát quyền và hợp đồng dữ liệu |
| `retention_rule` đã đến hạn và không còn ngoại lệ hợp lệ | Kết thúc thời hạn giữ | Chạy xóa/giảm chi tiết, theo dõi bản sao và bằng chứng |
| Dữ liệu sản xuất được yêu cầu đưa sang môi trường test | Tránh sao chép dữ liệu cá nhân thật nếu dữ liệu giả đủ | Tạo dữ liệu tổng hợp hoặc qua pipeline giảm định danh có kiểm soát |
| Tập dữ liệu nhạy cảm chưa xác định người sở hữu | Chưa thể kết luận phạm vi sử dụng | Gắn trạng thái cần rà soát, hạn chế hành động nhạy cảm theo chính sách |

**Policy decision** và **policy enforcement** là hai việc khác nhau. Engine có thể trả về “chặn export” nhưng nếu một job xuất file không gọi engine hoặc không áp dụng kết quả, dữ liệu vẫn có thể bị sao chép. Muốn tuyên bố kiểm soát tự động, cần kiểm tra ở mọi đường dữ liệu liên quan.

## 4. Vòng đời của nhãn và điều khiển tự động

```mermaid
flowchart TD
    A[Kiểm kê nguồn dữ liệu] --> B[Phát hiện và đề xuất nhãn]
    B --> C{Nhãn đủ tin cậy?}
    C -->|Có, theo quy tắc| D[Ghi nhận nhãn và nguồn gốc]
    C -->|Chưa rõ| E[Chủ dữ liệu rà soát]
    E --> D
    D --> F[Ánh xạ nhãn với chính sách]
    F --> G[Thực thi tại API, DB, export, log, test]
    G --> H[Ghi bằng chứng đã lọc dữ liệu nhạy cảm]
    H --> I[Theo dõi thay đổi và sai lệch]
    I -->|Schema, mục đích, dòng dữ liệu đổi| B
```

Các bước cần có trạng thái rõ ràng: `detected`, `proposed`, `confirmed`, `needs_review`, `retired` là ví dụ. Khi metadata thiếu hoặc xung đột, chính sách phải quy định cách xử lý dựa trên mức rủi ro: **yêu cầu duyệt**, **giới hạn hành động nhạy cảm** hoặc **cơ chế an toàn phù hợp**, thay vì mặc định coi mọi trường chưa gắn nhãn là công khai.

Một số thao tác như xóa dữ liệu bắt buộc phải tôn trọng điều kiện nghiệp vụ và nghĩa vụ lưu giữ. Không nên tự động xóa chỉ vì một bộ nhận dạng nội dung dự đoán nhãn với độ tin cậy thấp.

## 5. Cách phát hiện và gắn nhãn tự động

### 5.1. Kết hợp nhiều tín hiệu

Không có một phương pháp nhận diện nào đúng cho mọi dữ liệu:

| Tín hiệu | Ví dụ | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Tên trường, schema | `phone_number`, `customer_email` | Nhanh, dễ chạy trong CI hoặc catalog | Tên mơ hồ, có thể sai hoặc đổi |
| Pattern/regex | Chuỗi giống email, số thẻ hoặc định danh | Tốt với định dạng rõ | Dễ nhầm chuỗi thử nghiệm, không hiểu ngữ cảnh |
| Từ điển và metadata | Nhãn do owner xác thực, catalog ngành hàng | Mang ngữ nghĩa nghiệp vụ | Cần duy trì khi nghiệp vụ đổi |
| Thống kê giá trị | Tỉ lệ khớp mẫu, phân bố cột | Hỗ trợ tìm cột bất thường | Có nguy cơ bỏ sót dữ liệu hiếm |
| Mô hình suy luận | Nội dung văn bản tự do, tài liệu, ghi chú | Hỗ trợ dạng không cấu trúc | Có độ bất định, cần đánh giá bảo vệ dữ liệu trong chính bước suy luận |
| Lineage và phép biến đổi | Trường đầu ra lấy từ cột đã gắn nhãn | Giữ liên hệ nguồn gốc | Không nhận diện được mọi phép biến đổi tùy chỉnh |

Lưu ý: quét để phân loại cũng là **một hoạt động xử lý dữ liệu**. Công cụ phân loại phải có quyền phù hợp và không nên sao chép toàn bộ nội dung nhạy cảm sang nơi quét bên ngoài nếu có phương án xử lý tại nguồn hoặc trên tập mẫu đã kiểm soát.

### 5.2. False positive và false negative

- **False positive (dương tính giả):** nội dung được gắn nhãn nhạy cảm dù không thuộc loại đó; có thể chặn công việc hoặc tạo nhiều yêu cầu ngoại lệ.
- **False negative (âm tính giả):** dữ liệu nhạy cảm không được phát hiện; có thể lọt qua quy tắc chia sẻ hoặc log.
- **Nhãn lỗi thời:** dữ liệu, mục đích hoặc schema đổi nhưng nhãn không được cập nhật; kết quả kiểm soát lệch với thực tế.

Có thể theo dõi **precision** (độ chính xác trong những nhãn được phát hiện), **recall** (tỷ lệ trường hợp thực sự thuộc nhóm được phát hiện) và số lượng hồ sơ chờ rà soát trên một mẫu có nhãn chuẩn:

```text
precision = true_positive / (true_positive + false_positive)
recall    = true_positive / (true_positive + false_negative)
```

Không nên chọn ngưỡng chỉ để tăng precision nếu điều đó làm bỏ sót trường nhạy cảm quan trọng. Ngưỡng cần dựa vào tác động của từng loại sai, độ tin cậy, loại dữ liệu và khả năng con người rà soát. Với trường hợp rủi ro cao, có thể yêu cầu xác nhận hoặc giữ quyền hạn chế cho đến khi được phân loại.

### 5.3. Nhãn tự động và nhãn do chủ dữ liệu xác nhận

Một cơ chế thực tế có thể áp dụng:

1. Công cụ gợi ý `data_category=personal.contact` và ghi **lý do**, **nguồn phát hiện**, **phiên bản quy tắc**, **độ tin cậy**.
2. Quy tắc có độ tin cậy cao và phạm vi được duyệt có thể gắn nhãn tạm hoặc xác nhận tự động.
3. Trường hợp mơ hồ, ảnh hưởng lớn hoặc xung đột với metadata hiện có được đưa vào hàng đợi rà soát của chủ dữ liệu.
4. Mọi lần đổi nhãn ghi người/thiết bị thực hiện, thời điểm, lý do và phiên bản.
5. Nhãn được kiểm tra lại khi schema, nguồn, hành vi xử lý hoặc nghĩa vụ liên quan thay đổi.

Thông tin kiểm toán về thay đổi nhãn cũng cần tối giản: thường chỉ cần ID tài sản, loại hành động, người duyệt và mã lý do, không cần lưu bản sao giá trị dữ liệu bị phân loại.

## 6. Lan truyền nhãn khi dữ liệu được biến đổi

Đây là mối liên hệ then chốt giữa classification và minimization. Một nhãn trên cột nguồn chỉ hữu ích nếu chính sách vẫn theo kịp dữ liệu sau khi hệ thống:

- chọn/đổi tên cột, tạo view hoặc export CSV;
- nối bảng, ghép hồ sơ, tính thuộc tính suy diễn;
- truyền payload qua API, event và hàng đợi;
- tạo báo cáo tổng hợp, dữ liệu thử nghiệm hoặc bản sao dự phòng;
- tokenize, hash, mask hoặc mã hóa dữ liệu.

### 6.1. Quy tắc bảo toàn nhãn tham khảo

| Phép biến đổi | Hướng xử lý nhãn |
| --- | --- |
| Đổi tên `customer_phone` thành `contact` | Duy trì phân loại liên quan và lineage tới nguồn |
| Sao chép nguyên giá trị qua event/export | Duy trì nhãn nguồn và đánh giá thêm quyền của người nhận |
| Nối dữ liệu định danh với địa chỉ | Đánh giá lại toàn bộ tập kết quả, có thể tăng rủi ro liên kết |
| Chuyển ngày sinh thành `eligible=true/false` | Đánh giá xem thuộc tính dẫn xuất còn là dữ liệu cá nhân và còn cần bảo vệ ở mức nào |
| Hash hoặc tokenize số định danh | Giữ lưu ý về khả năng liên kết và khả năng khôi phục; không tự hạ thành “anonymous” |
| Mask một phần số điện thoại | Đánh giá lại việc nhận diện qua phần còn lại và dữ liệu ghép nối |
| Tổng hợp số lượt theo nhóm | Kiểm tra nhóm nhỏ, kết hợp nguồn và khả năng suy đoán trước khi đổi nhãn |
| Xóa trường nhạy cảm khỏi projection | Chỉ xác nhận field đã vắng mặt tại projection cụ thể; vẫn kiểm tra log, cache, bản sao khác |

**Quy tắc mặc định hữu ích:** sao chép dữ liệu không làm giảm độ nhạy cảm; một phép biến đổi chỉ có thể giảm nhãn bảo vệ sau khi có bằng chứng phù hợp. Tuy nhiên, “luôn lấy mức cao nhất của mọi cột” cũng có thể làm nhãn quá rộng; phải phân tích bản chất đầu ra và mức liên kết thực tế.

### 6.2. Lineage là điều kiện để tự động hóa xuyên hệ thống

Giả sử có luồng:

```mermaid
flowchart LR
    A[(orders.delivery_address)] --> B[Shipping API]
    B --> C[Carrier]
    A --> D[Data warehouse]
    D --> E[Regional dashboard]
    B --> F[Operational logs]
    A --> G[Non-production copy]
```

Từ nhãn `personal.location.address` trên cột nguồn, có thể kích hoạt việc rà soát `Shipping API`, kho báo cáo, log và bản sao test. Nhưng lineage thực tế có thể thiếu đoạn thủ công, file được tải về hoặc cấu hình log ở thư viện ngoài.

Vì vậy, **không suy luận “không có trên bản đồ lineage” nghĩa là dữ liệu không tồn tại**. Cần kết hợp quét, kiểm tra mã nguồn/hợp đồng, inventory các điểm xuất và xác minh trong vận hành.

## 7. Mẫu policy-as-code liên kết label với automation

Có thể lưu quy tắc ở dạng có thể review, version và kiểm thử cùng thay đổi hệ thống. Ví dụ minh họa sau là **pseudo YAML chính sách**, không phải cấu hình chạy trực tiếp của một sản phẩm hay chuẩn pháp lý:

```yaml
policy_id: delivery_data_minimization
version: 1
match:
  labels:
    - data_category: personal.location.address
  purpose: delivery
rules:
  - action: read
    allow_roles:
      - shipping_service
      - approved_delivery_operator
    condition: active_delivery_task
  - action: export
    allow_recipients:
      - approved_carrier
    fields:
      - order_reference
      - recipient_name
      - delivery_address
    require_approval_for_extra_fields: true
  - action: log
    deny_fields:
      - delivery_address
      - phone_number
  - action: use_in_test
    mode: synthetic_by_default
lifecycle:
  retention_policy_ref: order_fulfillment_schedule
  deletion_or_reduction_workflow_ref: close_delivery_purpose
audit:
  record:
    - policy_id
    - decision
    - asset_reference
    - reason_code
```

Một bản chính sách triển khai thực tế cần định nghĩa chính xác ngữ nghĩa: `allow_roles` do hệ thống xác thực nào cung cấp, `active_delivery_task` được kiểm tra thế nào, nhóm trường của payload được dựng ở đâu, hành vi khi engine không sẵn sàng, và các ngoại lệ giữ dữ liệu hợp lệ được xử lý thế nào.

### 7.1. Khi engine ra quyết định

Thứ tự minh họa:

```text
Request: shipping_service wants export(address) to approved_carrier
  -> xác thực actor và đối tác
  -> tra cứu label + phiên bản + mục đích + trạng thái đơn
  -> đánh giá policy theo ngữ cảnh
  -> cho phép tập trường cần thiết hoặc từ chối
  -> thực thi lọc trường tại đường egress
  -> ghi kết quả với metadata tối thiểu
```

Quyết định `allow` không cho phép tự động truyền toàn bộ object. Dù quyền truy cập hợp lệ, egress vẫn phải tạo **payload theo danh sách trường được duyệt**.

Với quyết định thiếu metadata, engine lỗi hoặc nhãn chưa xác thực, hệ thống phải có hành vi được định nghĩa theo rủi ro và tính sẵn sàng: ví dụ giữ hạn chế với export nhạy cảm, chuyển yêu cầu sang luồng duyệt, hoặc dùng cấu hình an toàn đã được đánh giá. Không thể có một chính sách `fail open` hay `fail closed` đúng cho mọi tác vụ.

## 8. Ví dụ xuyên suốt: từ nhãn đến tối giản dữ liệu giao hàng

Một doanh nghiệp bán hàng có ba mục đích riêng:

1. **Tính phí giao hàng theo vùng.**
2. **Tạo yêu cầu giao hàng cụ thể cho đối tác được duyệt.**
3. **Thống kê tổng lượng đơn theo khu vực.**

Dữ liệu có thể được phân loại như sau:

| Trường nguồn | Label tham khảo | Mục đích có thể cần | Dạng tối thiểu của dữ liệu |
| --- | --- | --- | --- |
| `order_reference` | `transaction.reference` | Tra cứu trạng thái, giao hàng | Mã tham chiếu kiểm soát truy cập |
| `delivery_address` | `personal.location.address` | Giao hàng thực tế | Địa chỉ đủ để giao; chỉ gửi đúng bên nhận |
| `delivery_region` | `location.region` | Tính phí, thống kê | Mã vùng |
| `recipient_phone` | `personal.contact.phone` | Liên lạc khi phương thức giao cần | Chỉ thêm vào đơn giao có điều kiện |
| `date_of_birth` | `personal.identity.birth_date` | Thường không thuộc ba tác vụ trên | Không đọc hoặc chuyển nếu không có mục đích riêng |
| `order_amount` | `transaction.financial` | Nghiệp vụ giao/đối soát có điều kiện | Không mặc định gửi cho dịch vụ chỉ tính phí theo vùng |

### 8.1. Luồng báo giá

Input được rút gọn:

```json
{
  "destinationRegion": "VN-HCM",
  "parcelSize": "SMALL",
  "weightGrams": 900
}
```

Hệ thống chỉ truyền mã vùng và thuộc tính kiện hàng cần cho biểu phí. API không cần nhận hồ sơ người nhận, dù bảng nguồn có thể chứa địa chỉ và số liên hệ.

### 8.2. Luồng giao hàng

Khi thực sự tạo yêu cầu giao, dịch vụ dựng payload riêng:

```json
{
  "orderRef": "ORDER-DEMO-001",
  "recipient": {
    "name": "Nguoi Nhan Mau",
    "address": "Dia chi giao hang gia lap"
  },
  "parcel": {
    "sizeClass": "SMALL"
  }
}
```

Nếu bên giao hàng có cơ sở vận hành cần kênh liên lạc trực tiếp, trường liên hệ có thể xuất hiện trong payload của trường hợp đó và chỉ đối với đúng đối tác. Chính sách còn phải ngăn service xuất dữ liệu định danh sang luồng thống kê.

### 8.3. Luồng thống kê

Report thường nhận số đơn theo khu vực:

```sql
SELECT delivery_region, COUNT(*) AS shipment_count
FROM completed_orders
WHERE completed_at >= :from_time
  AND completed_at < :to_time
GROUP BY delivery_region;
```

Cần đánh giá bổ sung nguy cơ nhận diện khi nhóm quá nhỏ hoặc dữ liệu kết hợp với nguồn khác. Tập kết quả được tổng hợp **có thể** cần nhãn khác với địa chỉ nguồn, nhưng việc hạ mức bảo vệ phải dựa trên đánh giá thực tế.

### 8.4. Tự động hóa bao quanh các luồng

- Schema hoặc metadata mới chứa tên trường `recipient_phone` → công cụ phát hiện và đề nghị nhãn `personal.contact.phone`; owner xác nhận khi cần.
- Endpoint báo giá bắt đầu nhận `fullCustomerProfile` → kiểm thử hợp đồng hoặc kiểm tra sơ đồ luồng dữ liệu báo sai lệch so với mục đích.
- Event giao hàng được mở rộng bằng `delivery_address` → quá trình review thay đổi schema phải giải thích nhu cầu và phạm vi consumer.
- Logger đưa địa chỉ vào span/log → kiểm thử rò rỉ dữ liệu và rà soát cấu hình quan sát phát hiện.
- Chính sách vòng đời tới hạn → workflow kiểm tra điều kiện xóa, các ngoại lệ hợp lệ và nơi có bản sao trước khi thực thi.

## 9. Automation theo từng giai đoạn vòng đời

### 9.1. Thu thập và kiểm kê

Tự động phát hiện bảng, cột, file, API và các điểm nhận dữ liệu; gợi ý nhãn dựa trên schema, nội dung mẫu hoặc metadata. Kết quả cần có owner và phạm vi bao phủ. Quét không tự tìm thấy tất cả đường dữ liệu thủ công.

### 9.2. Sử dụng và chia sẻ

Dùng nhãn để hỗ trợ field filtering, masking, phân quyền và quy tắc export. Kết hợp nhãn với actor, mục đích, ngữ cảnh, nguồn và đích. Chỉ xét nhãn nhạy cảm không đủ để xác định đối tác có quyền nhận dữ liệu hay không.

### 9.3. Log, cache và dữ liệu trung gian

Áp dụng allowlist cho trường được ghi vào log hoặc trace; không ghi raw request/response theo mặc định. Với cache hoặc message, dùng nhãn để chọn cấu hình TTL, quyền truy cập và cảnh báo lưu quá lâu, đồng thời tránh sao chép toàn bộ object khi chỉ cần một giá trị. Đối với bản sao backup, cần chính sách vòng đời và kiểm soát phục hồi tương thích với yêu cầu xóa.

### 9.4. Retention, xóa và xử lý bản sao

Nhãn `retention_rule` có thể trỏ đến chính sách theo mục đích và điều kiện bắt đầu thời hạn, nhưng **không đủ để tự tính mọi thời hạn**. Workflow cần biết:

- Mục đích ban đầu còn hiệu lực hay đã kết thúc?
- Có nghĩa vụ lưu trữ, tranh chấp hoặc điều kiện giữ dữ liệu hợp lệ khác không?
- Dữ liệu hiện nằm ở đâu: cơ sở dữ liệu, chỉ mục tìm kiếm, cache, event, log, kho phân tích, môi trường kiểm thử, bản sao dự phòng?
- Xóa, ẩn, tách định danh hay tổng hợp theo cách nào; thao tác nào có thể thực hiện ngay và thao tác nào dựa trên vòng đời backup?
- Nếu phục hồi backup cũ, hệ thống ngăn dữ liệu đã hết hạn quay lại sử dụng ra sao?

Automation thường gồm **xác định đối tượng đến hạn → kiểm tra điều kiện/ngoại lệ → thực thi hành động theo hệ thống → xác minh kết quả → lưu bằng chứng tối thiểu**. Không nên dùng một tác vụ xóa mù dựa trên nhãn được suy đoán với độ tin cậy chưa đủ.

### 9.5. Dữ liệu thử nghiệm

Nhãn nhạy cảm có thể kích hoạt yêu cầu **dữ liệu giả lập/tổng hợp** ở môi trường test. Nếu thật sự phải lấy dữ liệu từ production, pipeline cần có quyền phù hợp, giảm định danh, chống liên kết ngược, giới hạn lưu và xử lý log/test artifact. Thay tên bằng dữ liệu giả không tự bảo đảm ẩn danh nếu địa chỉ, thời gian, giao dịch và các thuộc tính kết hợp vẫn nhận diện được.

## 10. Vận hành automation: ai sở hữu quyết định?

Một kiến trúc không thể chỉ dựa vào công cụ tự gắn nhãn. Cần trách nhiệm rõ ràng:

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| **Data owner/chủ quy trình** | Xác nhận mục đích, nhu cầu dữ liệu, phạm vi chia sẻ, ngoại lệ và điều kiện giữ |
| **Data steward / quản trị dữ liệu** | Quản lý từ điển nhãn, chất lượng metadata, lịch sử thay đổi và hàng đợi rà soát |
| **Security/privacy** | Thiết kế kiểm soát nhạy cảm, đánh giá rủi ro, xử lý vi phạm và chính sách liên quan |
| **Đội nền tảng** | Tích hợp catalog, scanner, policy engine, lineage, kiểm soát log và cơ chế thực thi |
| **Đội ứng dụng** | Chọn trường trong API/query, bảo đảm luồng nghiệp vụ đúng và kiểm thử thay đổi |
| **Vận hành dữ liệu** | Giám sát job export, retention, xóa, bản sao, backup và lỗi thực thi |

Phạm vi cụ thể thay đổi tùy tổ chức. Đặc biệt, **công cụ có thể đề xuất nhãn nhưng không thay thế trách nhiệm của chủ dữ liệu trong xác định mục đích và sự cần thiết**.

### 10.1. Quy trình ngoại lệ

Cần có đường xử lý rõ khi một đội yêu cầu dùng dữ liệu ngoài phạm vi hiện tại:

1. Ghi tác vụ, mục đích và trường bổ sung cần thiết.
2. Xem xét có thể dùng dữ liệu ít chi tiết hơn hoặc theo thời điểm khác không.
3. Đánh giá rủi ro, quyền người nhận, thời hạn và hệ thống chịu tác động.
4. Người có thẩm quyền chấp thuận hoặc từ chối theo quy trình.
5. Nếu được chấp thuận, version chính sách và tạo kiểm thử cho điều kiện ngoại lệ.
6. Đặt điểm kết thúc/đánh giá lại và theo dõi truy cập khi ngoại lệ còn hiệu lực.

Không nên “sửa nhãn cho đỡ bị chặn” chỉ để vượt qua kiểm soát mà không thay đổi bản chất dữ liệu.

## 11. Giữ label đồng bộ với hệ thống thay đổi

Một bảng mới, schema event mới hoặc dịch vụ phân tích mới có thể tạo ra dữ liệu không còn được chính sách hiện tại bao phủ.

Các điểm tích hợp hữu ích:

| Thời điểm | Kiểm tra tự động hoặc bán tự động |
| --- | --- |
| Thiết kế API/event | Trường mới có mục đích, loại dữ liệu, độ nhạy cảm, người nhận không? |
| Migration cơ sở dữ liệu | Cột mới đã được đánh giá và gắn nhãn hoặc đưa vào hàng đợi rà soát chưa? |
| CI/CD | Chính sách, hợp đồng, kiểm thử masking và xuất dữ liệu có còn phù hợp? |
| Triển khai dịch vụ | Các chặng egress/log/cache mới có đi qua enforcement point? |
| Thiết lập data pipeline | Nguồn, phép biến đổi, sink và lineage đã được ghi nhận? |
| Định kỳ vận hành | Nhãn chưa xác nhận, dữ liệu không owner, quyền vượt phạm vi và quy tắc retention lỗi? |
| Khắc phục sự cố | Có phát sinh export tạm, heap dump hoặc debug log chứa dữ liệu nhạy cảm? |

**Tự động hóa có giới hạn:** nếu một pipeline không được quản lý hoặc một ứng dụng tự ghi file ra kho ngoài, việc thiếu tín hiệu trong catalog không có nghĩa là chính sách đang được tuân thủ. Cần kiểm tra chéo inventory, các điểm xuất dữ liệu, hợp đồng và cấu hình vận hành.

### 11.1. Quy trình nâng/hạ mức nhãn

Tăng mức bảo vệ khi phát hiện dữ liệu nhạy cảm hoặc liên kết mới thường có thể kích hoạt kiểm soát tức thời theo quy định. Hạ mức cần thận trọng hơn: phải có bằng chứng dữ liệu đã chuyển dạng đủ để giảm rủi ro, owner phê duyệt khi cần và kiểm tra rằng bản gốc ở nơi khác vẫn còn được bảo vệ.

Ví dụ, nhóm báo cáo chỉ nhận số lượng đơn theo vùng; việc xác định báo cáo đã tổng hợp có thể giảm mức nhạy cảm **không cho phép** tự đổi nhãn `delivery_address` của bảng nguồn thành `public`.

## 12. Kiểm thử policy và automation

Kiểm thử cần bao gồm **điều kiện bình thường, đường lỗi, ngoại lệ và biến thể dữ liệu**.

### 12.1. Ví dụ bộ test case

| Tình huống | Kỳ vọng |
| --- | --- |
| Scanner thấy cột `customer_email` mới | Tạo đề xuất gắn nhãn và ghi nguồn/phiên bản; không tự coi trường là công khai |
| Shipping service cần `delivery_address` cho đơn đang giao | Chỉ actor hợp lệ được nhận thông tin với payload đúng trường |
| Pricing service chỉ cần `delivery_region` | Không tải/chia sẻ địa chỉ đầy đủ hoặc số điện thoại |
| Một event bổ sung `recipient_phone` | Schema review nhận diện thay đổi và yêu cầu chứng minh mục đích |
| Logger nhận exception có `delivery_address` | Dữ liệu địa chỉ không xuất trong log/trace thực tế |
| Export tới đối tác không được duyệt | Enforcement point chặn hoặc chuyển quy trình duyệt theo chính sách |
| Tập dữ liệu cần xóa nhưng có ngoại lệ giữ hợp lệ | Workflow xử lý theo quy tắc, không xóa sai dữ liệu phải lưu |
| Thời hạn giữ hết và không có ngoại lệ | Xử lý hành động xóa/giảm chi tiết, xác minh các bản sao trong phạm vi |
| Dữ liệu đã hash được gắn `anonymous` | Kiểm tra khả năng liên kết/khôi phục trước khi chấp nhận hạ nhãn |
| Scanner hoặc policy engine lỗi | Hành vi an toàn đã thiết kế được thực thi và có thông báo phù hợp |

### 12.2. Kiểm thử hợp đồng và đường dữ liệu

Các bất biến có thể kiểm tra trong test tích hợp:

```text
Given: quote_shipping_fee được gọi với mã vùng và thông tin kiện
When: dịch vụ lấy dữ liệu và gọi đối tác báo giá
Then:
  - chỉ có region, weight và class trong request cần thiết
  - không truyền address, phone_number, date_of_birth
  - logger/tracer không thu body chứa dữ liệu cá nhân
  - cache chỉ giữ kết quả và thời hạn hợp lệ
  - policy decision được ghi bằng metadata, không chứa payload thô
```

Dữ liệu test nên là dữ liệu giả. Chỉ kiểm tra unit test của hàm mapping chưa đủ nếu proxy/APM vẫn thu body hoặc job export vẫn bỏ qua policy.

### 12.3. Chỉ số theo dõi

- **Coverage:** tỷ lệ tài sản/cột được kiểm kê, có nhãn và có owner; phân biệt nhãn đã xác nhận với nhãn đề xuất.
- **Detection quality:** precision/recall trên mẫu kiểm tra có nhãn chuẩn, theo từng loại dữ liệu.
- **Policy enforcement:** số đường egress/log/export được tích hợp kiểm soát so với inventory.
- **Drift:** số field mới chưa đánh giá, nhãn lỗi thời, nguồn/sink không có lineage, vi phạm schema.
- **Vòng đời:** số đối tượng đến hạn, số job xóa thành công/thất bại, bản sao vượt thời hạn, các ngoại lệ còn hiệu lực.
- **Vận hành:** thời gian xử lý đề xuất nhãn, lượng cảnh báo giả, thời gian xử lý sự cố và số lần cấp ngoại lệ.

Không nên dùng mỗi “phần trăm dữ liệu đã gắn nhãn” làm thước đo thành công. Tỷ lệ 100% nhãn sai, thiếu người sở hữu hoặc không có enforcement không giúp đạt mục tiêu tối thiểu hóa.

## 13. Lỗi thiết kế thường gặp và cách xử lý

**Lỗi 1 — Chỉ có nhãn `confidential`, không có mục đích.**  
Nhãn nhạy cảm giúp xác định biện pháp bảo vệ nhưng không nói liệu báo cáo, đối tác hay nhân viên có cần trường đó. Bổ sung thông tin mục đích, người nhận và điều kiện sử dụng trước khi thiết kế quyền.

**Lỗi 2 — Scanner đặt nhãn tự động và coi như chắc chắn.**  
Tên `id` hoặc văn bản tự do có thể tạo cả dương tính giả và âm tính giả. Duy trì ngưỡng tin cậy, nguồn gốc, owner và luồng review với dữ liệu quan trọng.

**Lỗi 3 — Masking ở giao diện nên coi là đã tối thiểu hóa.**  
Giá trị gốc vẫn có thể nằm trong API response, memory, log hoặc bản sao. Ưu tiên giảm trường từ nguồn gần nhất và lọc trước các điểm xuất.

**Lỗi 4 — Không lan truyền nhãn qua phép biến đổi.**  
Export hoặc bảng dẫn xuất mất label, khiến policy không được kích hoạt. Cần lineage, quy tắc truyền nhãn và cơ chế phát hiện dữ liệu nhạy cảm độc lập.

**Lỗi 5 — Có policy nhưng đường xuất không gọi enforcement.**  
Job thủ công hoặc SDK mới có thể gửi dữ liệu trực tiếp. Kiểm kê egress, kiểm thử tích hợp và giới hạn quyền nền tảng của các đường xuất chưa được kiểm soát.

**Lỗi 6 — Hash/tokenize thì tự coi là dữ liệu vô danh.**  
Đặc tính liên kết với cá nhân vẫn có thể tồn tại qua bảng ánh xạ, khóa hoặc kết hợp dữ liệu. Đánh giá rủi ro thực tế trước khi hạ mức bảo vệ.

**Lỗi 7 — Gắn nhãn retention rồi tự xóa tất cả theo ngày.**  
Ngày hết hạn có thể phụ thuộc mốc nghiệp vụ, nghĩa vụ lưu giữ hoặc trạng thái tranh chấp. Định nghĩa rõ sự kiện bắt đầu, ngoại lệ, trách nhiệm và hành động theo từng nơi chứa.

**Lỗi 8 — Bỏ quên log, backup, DLQ và dữ liệu test.**  
Các bản sao này vẫn chứa dữ liệu thật dù bảng chính đã được lọc. Đưa chúng vào inventory, luồng thực thi chính sách và kiểm chứng vòng đời.

## 14. Bài tập tình huống có hướng giải

Một công ty có bảng `customers` gồm `customer_id`, `email`, `phone`, `address` và `birth_date`. Scanner tự động gắn toàn bảng nhãn `confidential`. Đội phân tích tạo báo cáo lượng đơn theo thành phố, nhưng pipeline vẫn xuất đầy đủ `customers` ra file CSV; ứng dụng test đồng bộ bản CSV đó; logger ghi mọi payload khi job lỗi. Công ty định giải quyết bằng cách hiển thị dấu `****` ở giao diện report và đánh dấu bảng nguồn `protected=true`.

**Yêu cầu:** Thiết kế lại mối liên hệ giữa label và automation sao cho báo cáo hoạt động đúng mà lượng dữ liệu được xử lý/nhân bản ở mức cần thiết.

**Hướng giải tham khảo:**

1. **Xác định mục đích.** Báo cáo chỉ cần số đơn theo thành phố trong kỳ đã nêu; email, phone, birth date và địa chỉ chi tiết không phải đầu vào đương nhiên.
2. **Phân loại đúng cấp.** Gắn nhãn cho các cột liên quan, tách nhãn độ nhạy cảm khỏi nhãn mục đích. Chủ dữ liệu xác nhận trường nào có thể dùng để rút ra thành phố.
3. **Thiết kế projection.** Tạo tập đầu ra `city, order_count` theo truy vấn hợp lệ; nếu nhóm quá nhỏ, có kiểm soát chống suy ra cá nhân. Không xuất nguyên bảng `customers`.
4. **Chặn các điểm xuất sai.** Áp dụng schema/field allowlist cho job báo cáo, quyền export, và kiểm thử hợp đồng. Policy chỉ có ý nghĩa khi job thực sự thực thi.
5. **Tối giản log.** Ghi job ID, loại lỗi, thời điểm và mã tương quan; bỏ raw payload. Kiểm tra cả thư viện, APM và kho log ngoài.
6. **Xử lý môi trường test.** Tạo dữ liệu tổng hợp cho báo cáo; không đồng bộ bản CSV chứa dữ liệu khách hàng thật khi không cần.
7. **Lan truyền nhãn và kiểm tra.** Lưu lineage từ trường nguồn tới báo cáo; rà soát mức bảo vệ đầu ra tổng hợp riêng với bảng nguồn.
8. **Thiết lập vòng đời.** Quy định thời hạn lưu cho export, bảng tạm, log, artifact CI, backup và công việc xóa khi hết mục đích; xử lý các ngoại lệ hợp lệ.
9. **Tự động phát hiện thay đổi.** Khi thêm cột, đổi pipeline, bật debug hoặc xuất sang đích mới, tạo cảnh báo và yêu cầu đánh giá lại.

Sau thay đổi, việc report được hiển thị đã mask chỉ là một lớp bảo vệ bổ sung. Hiệu quả tối thiểu hóa được kiểm chứng ở **khối lượng dữ liệu pipeline lấy, lưu, truyền và giữ**, cùng mức phù hợp của kết quả thống kê.

### Câu hỏi tự kiểm tra

1. Vì sao label `restricted` chưa đủ để quyết định có thể chia sẻ dữ liệu với một đối tác cụ thể?
2. Một cột số điện thoại được tokenize rồi đưa sang bảng mới có tự động trở thành dữ liệu vô danh không? Tại sao?
3. Khi scanner nghi một cột là dữ liệu cá nhân nhưng chưa chắc chắn, lựa chọn nào giúp hạn chế rủi ro mà vẫn hỗ trợ quy trình review?
4. Vì sao việc xóa xong ở database chính vẫn cần xem xét cache, DLQ, log, backup và file kiểm thử?
5. Những loại kiểm thử nào xác nhận rằng chính sách tối giản được thực thi trên đường export thực tế?

## 15. Tổng kết kiến thức

**Label** cung cấp metadata để nhận biết *loại dữ liệu, mức nhạy cảm, mục đích, phạm vi sử dụng và vòng đời*. **Automation** kết nối metadata đó với *phát hiện, đánh giá, kiểm soát, kiểm thử và giám sát* trên các hệ thống đang xử lý dữ liệu.

Mối liên hệ giữa phân loại và tối thiểu hóa chỉ hoàn chỉnh khi hệ thống chứng minh được rằng: **trường dữ liệu được dùng đúng mục đích và đúng mức cần thiết; các bản sao được kiểm soát; nhãn được duy trì khi dữ liệu thay đổi; chính sách thực sự được thực thi; và con người có thể xem xét các trường hợp không chắc chắn**. Nhãn là đầu vào quan trọng cho quyết định, nhưng không thay thế thiết kế nghiệp vụ, bằng chứng cần thiết và trách nhiệm quản trị.


