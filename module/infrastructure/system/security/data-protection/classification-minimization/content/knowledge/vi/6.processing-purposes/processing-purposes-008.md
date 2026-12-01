# Reuse dữ liệu: tái sử dụng dữ liệu theo mục đích xử lý

**Reuse dữ liệu (data reuse)** là việc sử dụng lại dữ liệu đã thu thập, tạo ra hoặc lưu giữ cho một hoạt động xử lý tiếp theo. Hoạt động này có thể nằm trong **mục đích ban đầu** hoặc hướng đến **mục đích mới**. Mỗi yêu cầu tái sử dụng phải làm rõ kết quả cần đạt, trường dữ liệu thực sự cần, ai được phép sử dụng, mức độ nhạy cảm và cách xử lý dữ liệu sau khi kết thúc.

Ví dụ, hệ thống hỗ trợ khách hàng thu thập email và nội dung yêu cầu để phản hồi một ticket. Dùng email để gửi kết quả giải quyết có thể thuộc mục đích đã xác định. Dùng toàn bộ nội dung ticket để huấn luyện mô hình, xây dựng hồ sơ tiếp thị hoặc chia sẻ cho đối tác mới là những hoạt động **cần được đánh giá riêng**. Dữ liệu có sẵn trong hệ thống không có nghĩa có thể sử dụng cho mọi mục đích.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, quản trị reuse dữ liệu kết nối trực tiếp với **kiểm kê, phân loại nhạy cảm, xác định mục đích, giới hạn phạm vi chia sẻ và tối thiểu hóa**. Kết quả đánh giá phải được thực thi qua quyền truy cập, masking, retention, xóa dữ liệu và việc bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Tại sao tái sử dụng dữ liệu cần được quản trị?

Reuse hợp lý giúp giảm thu thập lặp lại và tạo ra giá trị mới từ dữ liệu đã có. Tuy nhiên, phạm vi sử dụng dễ mở rộng khi nhiều nhóm cùng truy cập database, data warehouse hoặc bộ công cụ phân tích tập trung.

Những rủi ro chính gồm:

- **Purpose creep – mở rộng mục đích âm thầm:** thông tin được thu thập để giao hàng dần được dùng cho tiếp thị, chấm điểm hoặc giám sát hành vi mà thiếu đánh giá.
- **Sao chép thừa:** nhóm phân tích tải toàn bộ hồ sơ khách hàng khi chỉ cần số lượng giao dịch.
- **Mở rộng người nhận:** dữ liệu được đẩy sang đối tác, công cụ SaaS hoặc dịch vụ AI ngoài phạm vi đã phê duyệt.
- **Tái nhận diện và liên kết:** mã đơn, thời gian, khu vực và log khi kết hợp có thể bộc lộ hoạt động của cá nhân.
- **Kéo dài vòng đời:** bản gốc đã hết mục đích nhưng bản xuất, cache, bảng huấn luyện hoặc dữ liệu kiểm thử vẫn tồn tại.
- **Đánh giá sai mức phân loại:** bản dữ liệu đã rút gọn có thể vẫn đủ thông tin để nhận diện hoặc suy luận.

Quy tắc vận hành là: **đánh giá mục đích và phạm vi trước khi mở quyền truy cập hoặc tạo bản sao mới**.

## 2. Phân biệt reuse, chia sẻ và sao chép

Không phải mọi lần đọc dữ liệu đều phát sinh mục đích mới và không phải mọi hoạt động reuse đều cần tạo bản sao.

| Hoạt động | Câu hỏi quan trọng | Ví dụ |
| --- | --- | --- |
| **Sử dụng theo mục đích ban đầu** | Hoạt động có thuộc quy trình và phạm vi đã xác định? | Đọc địa chỉ để giao đúng đơn hàng. |
| **Reuse trong cùng mục đích** | Việc tiếp tục truy cập có cần để hoàn tất hoặc khắc phục nghiệp vụ? | Dùng lại mã đơn để giải quyết khiếu nại giao chậm. |
| **Reuse cho mục đích mới** | Mục đích mới, căn cứ áp dụng và rủi ro là gì? | Dùng lịch sử ticket để huấn luyện mô hình dự đoán. |
| **Data sharing** | Ai là người nhận và họ được phép làm gì? | Gửi các trường giao nhận cần thiết cho đối tác vận chuyển. |
| **Data copying** | Bản sao nằm ở đâu và tồn tại bao lâu? | Xuất CSV sang vùng staging. |
| **Data transformation** | Phép biến đổi tạo ra dữ liệu nào và còn khả năng liên kết không? | Tạo số đơn giao chậm theo tuần. |

Reuse có thể diễn ra qua truy vấn trực tiếp mà không tạo bản sao. Ngược lại, cache hoặc backup có thể chỉ phục vụ mục đích kỹ thuật hiện hữu nhưng vẫn phải được kiểm kê và giới hạn vòng đời. Vì vậy cần kiểm tra cả **mục đích xử lý** và **đường đi của dữ liệu**.

## 3. Phân biệt mục đích nguồn và mục đích mới

Mục đích nguồn và mục đích tái sử dụng phải đủ cụ thể để liên kết với thao tác và trường dữ liệu. Mô tả chung như “cải thiện dịch vụ” hoặc “phục vụ phân tích” chưa đủ để quyết định phạm vi truy cập.

| Dữ liệu nguồn | Mục đích ban đầu | Đề xuất reuse | Câu hỏi cần trả lời |
| --- | --- | --- | --- |
| Mã đơn và trạng thái giao | Theo dõi và hoàn thành đơn | Tính tỷ lệ giao trễ theo tuần | Có thể chỉ dùng ngày, trạng thái và số lượng tổng hợp? |
| Email hỗ trợ | Liên hệ về ticket | Gửi quảng cáo sản phẩm | Có căn cứ và điều kiện liên hệ tiếp thị phù hợp? |
| Nội dung ticket | Xử lý hỗ trợ khách hàng | Huấn luyện mô hình phân loại lỗi | Có thể dùng dữ liệu giả, mẫu đã rà soát hoặc nội dung giảm định danh? |
| Địa chỉ nhận hàng | Giao sản phẩm | Phân tích mật độ giao theo khu vực | Có thể chỉ dùng quận hoặc vùng thay cho địa chỉ chi tiết? |
| Log đăng nhập | Điều tra và phát hiện bất thường | Phân tích hành vi tiếp thị | Mục đích đích khác mục đích an ninh thế nào? |
| Ảnh giấy tờ định danh | Xác minh trường hợp đặc biệt | Tái hiện lỗi giao diện test | Có thể thay bằng ảnh giả hoàn toàn? |

Một mục đích có thể có ích về mặt kinh doanh nhưng vẫn **không cần dữ liệu ở độ chi tiết đang có**. Phải kiểm tra khả năng đạt kết quả với ít dữ liệu hơn trước khi xây dựng pipeline mới.

### Purpose limitation và đánh giá sử dụng tiếp theo

**Purpose limitation (giới hạn mục đích)** là nguyên tắc xác định rõ mục đích xử lý và kiểm soát việc sử dụng tiếp theo. Trong một số khuôn khổ pháp lý, sự tương thích giữa mục đích cũ và mới có thể là một phần quan trọng của đánh giá; tiêu chí và ngoại lệ cụ thể tùy luật, hợp đồng và bối cảnh.

Không có một kết luận chung cho mọi quốc gia hay mọi loại dữ liệu. **Sự tương thích về mục đích, căn cứ xử lý hợp lệ, nghĩa vụ thông báo và yêu cầu đồng ý là các vấn đề liên quan nhưng không đồng nhất.** Không nên mặc định rằng mọi reuse đều cần xin đồng ý mới, hoặc rằng chỉ cần thấy mục đích tương thích là đã đủ điều kiện để thực hiện. Phải đối chiếu quy định áp dụng trước khi triển khai.

## 4. Bộ câu hỏi đánh giá yêu cầu reuse

1. **Mục đích gốc:** dữ liệu được thu thập hoặc tạo ra để làm gì? Người liên quan được thông tin ra sao?
2. **Mục đích đích:** quyết định hoặc kết quả nghiệp vụ cụ thể là gì? Có mô tả đầu ra đo lường được không?
3. **Mối liên hệ:** mục đích mới gần với mục đích cũ đến đâu? Người liên quan có thể hợp lý kỳ vọng việc xử lý này không?
4. **Nội dung và nhạy cảm:** có dữ liệu cá nhân, nội dung riêng tư, bí mật kỹ thuật, định danh trực tiếp hoặc khả năng tái nhận diện không?
5. **Hệ quả:** có tạo hồ sơ hành vi, ra quyết định tự động, giám sát hoặc gây tác động bất lợi không?
6. **Căn cứ và nghĩa vụ:** điều kiện xử lý, thông báo, lựa chọn, chia sẻ, lưu giữ hoặc xóa nào cần áp dụng?
7. **Phương án giảm dữ liệu:** có thể rút gọn trường, số bản ghi, độ chính xác, thời gian, dùng số tổng hợp hoặc dữ liệu giả không?
8. **Người nhận:** vai trò, service, nhà cung cấp hoặc đối tác nào truy cập; dữ liệu được lưu ở đâu?
9. **Vòng đời:** retention, log, export, backup, bản sao kiểm thử và khả năng xử lý yêu cầu xóa ra sao?
10. **Trách nhiệm:** ai phê duyệt, bằng chứng nằm ở đâu, thay đổi nào kích hoạt đánh giá lại?

Quyết định không chỉ là “cho phép” hoặc “từ chối”. Một đề xuất có thể **được phê duyệt có điều kiện**, ví dụ chỉ cho phép xuất số liệu tổng hợp, giữ kết quả trong một vùng riêng và không chuyển định danh cá nhân tới bên nhận.

### Quy trình ra quyết định

~~~mermaid
flowchart TD
    A["Đề xuất reuse với mục đích và người nhận cụ thể"] --> B["Tra cứu inventory, dữ liệu nguồn và chính sách"]
    B --> C{"Đã thuộc phạm vi mục đích được duyệt?"}
    C -->|Có| D["Xác nhận trường, đối tượng và quyền"]
    C -->|Khác / chưa rõ| E["Đánh giá sự phù hợp, tác động và căn cứ xử lý"]
    E --> F{"Đủ điều kiện cho mục đích mới?"}
    F -->|Không| X["Dừng hoặc thiết kế lại"]
    F -->|Có / có điều kiện| G["Tối thiểu hóa và thiết kế biện pháp bảo vệ"]
    D --> G
    G --> H["Phê duyệt purpose ID, owner và retention"]
    H --> I["Áp dụng policy tại API, query, export và các đích"]
    I --> J["Kiểm tra, theo dõi, rà soát khi thay đổi"]
~~~

Nếu thông tin về mục đích, căn cứ hoặc người nhận chưa rõ, không nên tự động mở quyền chỉ vì truy vấn kỹ thuật có thể thực hiện.

## 5. Ma trận purpose – data – recipient

Ma trận **mục đích – dữ liệu – người nhận** biến quyết định thành quy tắc có thể kiểm tra. Mỗi mục đích cần chỉ ra đầu ra, các trường cho phép, hệ thống tiêu thụ và vòng đời.

| Purpose ID ví dụ | Kết quả cần đạt | Dữ liệu cần xem xét | Người nhận | Giới hạn |
| --- | --- | --- | --- | --- |
| ORDER_FULFILLMENT | Giao hàng đúng người | Mã đơn, thông tin giao nhận cần thiết | Service giao vận, đối tác được ủy quyền | Chỉ đơn được phân công |
| SUPPORT_RESOLUTION | Giải quyết ticket | Mã ticket, loại lỗi, kênh liên hệ, nội dung cần xử lý | Nhóm hỗ trợ có thẩm quyền | Không đưa payload đầy đủ vào log/test |
| DELIVERY_METRICS | Đếm đơn giao trễ theo tuần | Ngày/tuần, trạng thái, số lượng | Nhóm phân tích | Đầu ra tổng hợp, không chứa email/địa chỉ |
| SECURITY_INVESTIGATION | Điều tra truy cập bất thường | Thời gian, kết quả, định danh tham chiếu khi cần | Nhóm an ninh được ủy quyền | Không sử dụng để tiếp thị |
| MODEL_TRAINING_CANDIDATE | Thử nghiệm phân loại lỗi | Mẫu đã rà soát, nhãn lỗi, trường cần cho đánh giá | Nhóm mô hình được phê duyệt | Đánh giá mục đích và giảm dữ liệu trước khi chạy |

Các dòng là **ví dụ để thiết kế chính sách**, không có nghĩa mọi mục đích đều đã được phép thực hiện. Một tập dữ liệu có thể phục vụ nhiều mục đích, nhưng quyền sử dụng của từng purpose ID phải được định nghĩa riêng.

## 6. Data minimization cho mục đích reuse

Ngay cả khi reuse được phép, dữ liệu vẫn phải **đủ, phù hợp và giới hạn ở mức cần thiết**.

| Chiều tối thiểu hóa | Câu hỏi kiểm tra | Hướng thực hiện |
| --- | --- | --- |
| **Trường dữ liệu** | Có cần email, số điện thoại, nội dung đầy đủ? | Chọn cột cụ thể, tránh xuất toàn bộ entity |
| **Phạm vi bản ghi** | Cần tất cả người dùng hay một khoảng thời gian/khu vực? | Bộ lọc theo mục đích |
| **Độ chi tiết** | Cần từng bản ghi hay chỉ số đếm và tỷ lệ? | Tổng hợp, rút gọn, masking khi phù hợp |
| **Tần suất** | Cần real-time hay báo cáo định kỳ? | Chọn lịch xử lý vừa đủ |
| **Người nhận** | Ai thực sự cần kết quả? | Quyền theo role và purpose |
| **Thời gian** | Tập trung gian cần tồn tại đến lúc nào? | TTL, cleanup, retention |
| **Vị trí** | Có bắt buộc sao chép sang môi trường khác không? | Xử lý gần nguồn hoặc dùng view giới hạn |

### Ví dụ SQL tạo báo cáo đã giới hạn trường

Giả sử data owner đã phê duyệt mục đích DELIVERY_METRICS và bảng đơn hàng có email, địa chỉ, trạng thái. Truy vấn báo cáo có thể chỉ trả kết quả tổng hợp:

~~~sql
-- Ví dụ PostgreSQL; quyền truy vấn phải được kiểm tra riêng.
SELECT
    date_trunc('week', created_at) AS report_week,
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (
        WHERE delivery_status = 'DELAYED'
    ) AS delayed_orders
FROM orders
WHERE created_at >= :from_date
  AND created_at < :to_date
GROUP BY date_trunc('week', created_at)
ORDER BY report_week;
~~~

Truy vấn không trả email hoặc địa chỉ. Tuy nhiên, còn phải giới hạn kỳ thống kê, quyền chạy, người xem, khả năng suy ra thông tin từ nhóm quá nhỏ và độ chính xác của định nghĩa “giao trễ”. Nếu cần nhóm theo thời điểm giao thực tế thì phải dùng trường thời gian phù hợp với định nghĩa nghiệp vụ.

### Masking không tự động hợp thức hóa reuse

**Masking** che một phần giá trị, **bút danh hóa** dùng mã thay thế có thể liên kết lại, còn **ẩn danh** đòi hỏi đánh giá khả năng nhận diện trong bối cảnh thực tế. Không thể suy ra rằng bản dữ liệu bỏ cột tên là đã được ẩn danh hoặc có thể dùng tự do.

Ví dụ, mã khách hàng đã băm nhưng đi kèm khu vực, thời gian giao hàng và lịch sử mua có thể vẫn đủ thông tin để liên kết về một người. Phải đánh giá cả nội dung và khả năng kết hợp với nguồn khác.

## 7. Classification áp dụng như thế nào khi reuse?

**Phân loại** quyết định mức bảo vệ theo rủi ro; **mục đích** quyết định hoạt động sử dụng có phù hợp và được phép hay không. Hai điều kiện độc lập và cần kiểm tra đồng thời.

| Tình huống | Nhận xét | Kiểm soát |
| --- | --- | --- |
| Đọc số lượng ticket đã tổng hợp | Có thể ít nhạy cảm hơn ticket gốc nếu rủi ro suy luận thấp | Đánh giá nhóm nhỏ, quyền công bố và mức phân loại đầu ra |
| Gửi email để phản hồi hỗ trợ | Dữ liệu cá nhân cần bảo vệ theo ngữ cảnh | Chỉ cho dịch vụ/nhân viên phụ trách đọc, không log email khi không cần |
| Dùng ảnh định danh cho kiểm thử | Nội dung vẫn nhạy cảm cao dù nằm trong test | Ưu tiên ảnh giả; ngoại lệ phải được duyệt và bảo vệ |
| Dùng log truy cập cho tiếp thị | Mục đích khác an ninh, có thể liên kết hành vi | Đánh giá mục đích mới và giới hạn dữ liệu |
| Kết hợp đơn hàng với vị trí | Có thể tăng khả năng nhận diện | Đánh giá lại mức phân loại của dataset mới |
| Chia sẻ tập dữ liệu cho công cụ AI | Người nhận và nơi lưu thay đổi | Rà soát điều kiện dịch vụ, phạm vi và bản sao |

Các nhãn PUBLIC, INTERNAL, CONFIDENTIAL và RESTRICTED chỉ là mô hình minh họa. Quyết định thực tế dựa trên nội dung, tác động, người nhận và chính sách tổ chức. **Mã hóa, nén hoặc chuyển định dạng không tự làm giảm mức nhạy cảm.**

## 8. Hồ sơ đề xuất và phê duyệt reuse

Để tránh cấp quyền qua trao đổi không được lưu lại, nên gắn mỗi đề xuất với một hồ sơ mục đích liên kết với tài sản trong data inventory.

~~~yaml
reuseRequest:
  requestId: reuse-delivery-metrics-001
  sourceAsset: orders-sor
  sourcePurpose: order_fulfilment
  proposedPurpose: delivery_metrics
  businessOutcome: "Đo tỷ lệ đơn giao trễ theo tuần"
  requesterTeam: analytics
  dataOwner: order_operations
  legalAndPolicyReview: required
  classificationReview: required
  requestedFields:
    - createdAt
    - deliveryStatus
  prohibitedFields:
    - customerEmail
    - shippingAddress
    - accessToken
  processingMethod: "Aggregate in approved environment"
  recipients:
    - reporting_dashboard
  outputFields:
    - reportWeek
    - totalOrders
    - delayedOrders
  retentionPolicyRef: DELIVERY_METRICS_RETENTION
  tempCopyPolicyRef: REPORT_STAGING_RETENTION
  reviewTriggers:
    - new_field
    - new_recipient
    - new_business_purpose
    - external_processor_change
  approvalStatus: PENDING
~~~

Đây là **metadata minh họa**, không phải cú pháp được mọi hệ thống tự hiểu. Trạng thái PENDING nghĩa là **chưa triển khai reuse**. Nếu được phê duyệt, cần lưu người quyết định, căn cứ và điều kiện, thời điểm, phiên bản và ngày rà soát. Không lưu dữ liệu cá nhân hoặc bí mật thật trong hồ sơ để minh họa.

### Vai trò tham gia

- **Data owner:** xác nhận mục đích gốc, phạm vi quản trị, dữ liệu cần thiết và quyết định nghiệp vụ.
- **Nhóm đề xuất:** mô tả đầu ra, chứng minh nhu cầu và sử dụng trong phạm vi được duyệt.
- **Bảo mật, quyền riêng tư, pháp chế khi phù hợp:** đánh giá rủi ro, căn cứ, điều kiện chia sẻ và nghĩa vụ liên quan.
- **Nhóm phát triển và nền tảng dữ liệu:** thực thi quyền, schema, phép biến đổi và kiểm soát vòng đời.
- **Nhóm vận hành:** giám sát kết quả, xử lý lỗi, retention, xóa và sự cố.

Một tổ chức có thể gộp vai trò, nhưng phải có người chịu trách nhiệm phê duyệt và vận hành rõ ràng.

## 9. Thực thi purpose-based access

Việc một tài khoản có quyền đọc database **không chứng minh** mọi yêu cầu đọc đều phục vụ mục đích đã phê duyệt. Kiểm soát nên xét **chủ thể, tài sản, mục đích đã xác thực, trường, phạm vi, thao tác và người nhận**.

~~~mermaid
flowchart LR
    A["Ứng dụng hoặc job reuse"] --> B["Xác thực chủ thể và ngữ cảnh mục đích"]
    B --> C["Policy decision point"]
    P["Purpose registry và data catalog"] --> C
    C -->|Được phép với field và scope cụ thể| D["Policy enforcement point"]
    C -->|Không đủ điều kiện| X["Từ chối và ghi sự kiện an toàn"]
    D --> E["Query hoặc transformation giới hạn"]
    E --> F["Người nhận đã được duyệt"]
    F --> G["Retention, xóa và giám sát"]
~~~

Ví dụ logic thực thi trong một API tổng hợp:

~~~text
function getDeliveryMetrics(request, authenticatedPrincipal):
    purpose = resolveApprovedPurpose(
        authenticatedPrincipal,
        request.purposeId
    )
    if purpose != "DELIVERY_METRICS":
        deny()

    requireRole(authenticatedPrincipal, "reporting_analyst")
    requireApprovedRecipient(request.recipient, purpose)
    enforceAllowedDateRange(request.from, request.to, purpose)

    report = aggregateApprovedOrderFields(
        from = request.from,
        to = request.to
    )
    recordAuditEvent(
        actorRef = authenticatedPrincipal.id,
        purposeId = purpose,
        datasetRef = "orders-sor",
        action = "AGGREGATE",
        outcome = "ALLOWED"
    )
    return report
~~~

Mã giả minh họa **kiểm tra chính sách tại ranh giới thực thi**; giá trị purposeId do người gọi gửi không thể được tin tưởng mà không đối chiếu với quyền và quyết định đã phê duyệt. Ứng dụng thực còn cần xác thực, ủy quyền tài nguyên, giới hạn truy vấn và chống lạm dụng.

Những kiểm soát bổ sung có thể bao gồm:

1. **View hoặc dataset theo mục đích:** chỉ cung cấp projection đã duyệt.
2. **Service account riêng:** job phân tích không dùng tài khoản toàn quyền của hệ thống giao dịch.
3. **Row/column-level security:** hạn chế bản ghi và thuộc tính khi hạ tầng hỗ trợ.
4. **Truy vấn đã kiểm tra:** không cho phép client tự yêu cầu tùy ý các cột nhạy cảm.
5. **Quản lý export:** quyền xem dashboard không đồng nghĩa quyền tải dữ liệu gốc.
6. **Ghi lineage:** lưu nguồn, phép biến đổi và các đích để phục vụ kiểm tra và xóa.

Các kiểm soát phải khớp chính sách. View giới hạn cột không giúp nhiều nếu cùng một role vẫn đọc trực tiếp toàn bộ bảng gốc.

## 10. Reuse trong analytics, học máy và kiểm thử

### Phân tích

Ưu tiên tổng hợp tại môi trường có quyền xử lý nguồn. Nếu cần lưu kết quả lâu hơn, đánh giá liệu có thể chỉ giữ số đếm, tỷ lệ, mốc thời gian hoặc khu vực đủ rộng. Với nhóm thống kê nhỏ, vẫn cần xem xét khả năng suy luận thông tin cá nhân.

### Machine learning và dịch vụ AI

Đề xuất dùng ticket thật để huấn luyện mô hình cần mô tả nhiệm vụ, loại mẫu, các trường đầu vào, bên cung cấp mô hình, nơi lưu prompt/dataset, người được quyền truy cập và cách xử lý artifact. Pipeline có thể tạo thêm dữ liệu gán nhãn, snapshot, embedding, log và các bản huấn luyện. **Embedding không tự động là dữ liệu ẩn danh**; khả năng suy luận hoặc truy hồi phụ thuộc nội dung và cách sử dụng.

Nên xem xét dữ liệu tổng hợp/giả, loại định danh không cần thiết, bộ mẫu được rà soát và cơ chế kiểm soát chia sẻ với nhà cung cấp bên ngoài.

### Kiểm thử và debug

Việc cần tái hiện lỗi không tự động cho phép sao chép database production sang development. Unit/integration test thường có thể dùng dữ liệu giả. Nếu cần dữ liệu thật cho ngoại lệ được phê duyệt, phải giới hạn dòng, trường, quyền truy cập, thời hạn và biện pháp giảm nhạy cảm phù hợp. Dữ liệu trong môi trường test được phân loại theo nội dung thực tế.

### Tái sử dụng log

Log có mục đích vận hành, an ninh hoặc kiểm toán riêng. Không nên biến log thành kho phụ cho marketing hoặc analytics khi thiếu đánh giá mục đích. Log có thể chứa IP, mã người dùng, trace ID và thông tin dễ liên kết; bản sao log phải được kiểm kê và bảo vệ theo rủi ro.

## 11. Retention, xóa và thu hồi quyền khi reuse

Một hoạt động reuse có thể tạo bảng staging, cache, file xuất, dashboard, dữ liệu huấn luyện và backup. Chúng cần **mục đích, owner và vòng đời riêng**, cùng lineage đến dữ liệu nguồn.

| Vị trí | Thông tin trong data map | Kiểm soát |
| --- | --- | --- |
| **SoR / nguồn** | Owner, phân loại, mục đích nguồn | Chỉ cung cấp phạm vi đã duyệt |
| **Job, queue, staging** | Trường sao chép, thời gian tạo, retry/DLQ | TTL, cleanup, thu gom bản sao mồ côi |
| **Dataset reuse** | Mục đích đích, phép biến đổi, mức phân loại | Quyền theo purpose, kiểm soát xuất, retention |
| **Dashboard / export** | Người nhận, quyền tải, thời hạn | Giới hạn chia sẻ và thu hồi |
| **Log và audit** | Nội dung có thể nhận diện, mục đích ghi | Không log payload thừa, bảo vệ audit |
| **Backup / archive** | Snapshot và lịch luân chuyển | Bảo vệ backup, kiểm soát restore và expiry |
| **ML artifacts / test** | Nguồn mẫu, embedding, file và thời hạn | Đánh giá khả năng truy vết và xử lý lại |

**Thời hạn của dataset reuse không mặc nhiên bằng thời hạn nguồn**, nhưng mục đích mới cũng không cho phép giữ dữ liệu vô hạn hoặc bỏ qua nghĩa vụ nguồn.

### Khi cần sửa hoặc xóa dữ liệu

1. Xác minh yêu cầu, dữ liệu thuộc phạm vi nào và những nghĩa vụ giữ dữ liệu hợp lệ.
2. Tra inventory và lineage để tìm tất cả luồng reuse và bên nhận có liên quan.
3. Thực hiện thay đổi ở hệ thống có thẩm quyền theo quyết định.
4. Xử lý dataset, cache, index, staging, file export và những đích liên quan.
5. Xem xét log, audit và backup theo mục đích, nghĩa vụ và cơ chế luân chuyển riêng; bảo vệ chứng cứ khi cần.
6. Nếu dữ liệu từng tham gia huấn luyện hoặc tạo artifact, đánh giá khả năng loại bỏ, huấn luyện lại hoặc biện pháp khắc phục phù hợp; không khẳng định đã xóa khỏi mọi artifact khi chưa xác minh.
7. Ghi kết quả, lỗi, ngoại lệ và hoạt động đối soát; tránh khôi phục dữ liệu đã xử lý từ bản backup vào pipeline.

Phê duyệt reuse cần có điều kiện **kết thúc**: khi nào ngừng lấy dữ liệu mới, thu hồi quyền, dừng job, xử lý kết quả đã xuất và ghi bằng chứng hoàn thành.

## 12. Kiểm thử và giám sát chính sách reuse

Chỉ có phê duyệt trong catalog chưa đủ. API, truy vấn và pipeline phải thực thi phạm vi đã được duyệt.

| Ca kiểm tra | Kết quả mong đợi |
| --- | --- |
| Job thiếu purpose ID hợp lệ hoặc chưa được phê duyệt | Không được đọc dữ liệu nguồn |
| Người có quyền báo cáo yêu cầu thêm email | Bị từ chối hoặc chỉ nhận projection được phép |
| Truy vấn vượt thời gian hoặc tài sản cho phép | Bị chặn và có event kiểm toán |
| Export cho người nhận chưa được duyệt | Không cấp quyền chia sẻ |
| Schema nguồn thêm trường mới | Trường không tự xuất hiện trong dataset reuse |
| Job lỗi sau khi tạo staging | Có cleanup, retry và theo dõi artifact mồ côi |
| Purpose hết hạn | Ngừng truy cập mới và xử lý bản sao theo chính sách |
| Có yêu cầu xóa dữ liệu nguồn | Đích reuse được kiểm kê và xử lý hoặc ghi ngoại lệ phù hợp |
| Audit ghi hoạt động reuse | Có actor, purpose, tài sản, kết quả; không ghi nguyên payload nhạy cảm |
| Báo cáo có nhóm rất nhỏ | Đánh giá nguy cơ suy luận trước khi chia sẻ |

Những chỉ báo hữu ích: số purpose thiếu owner, số request bị từ chối do lệch mục đích, dataset quá retention, export còn chia sẻ, job staging lỗi và dữ liệu không có lineage. Giám sát cần tránh tạo thêm log chứa dữ liệu gốc không cần thiết.

## 13. Bài tập: tái sử dụng lịch sử ticket hỗ trợ

Một đội sản phẩm muốn “cải thiện trải nghiệm” từ dữ liệu lịch sử 18 tháng của bộ phận hỗ trợ. Bảng nguồn có:

~~~text
ticketId, accountId, contactEmail, issueType,
customerMessage, attachmentUrl, createdAt, resolvedAt,
supportAgentId, resolutionCode
~~~

Đội sản phẩm đề xuất:

1. **Báo cáo:** đếm ticket theo tháng và loại lỗi.
2. **Mô hình phân loại:** dùng nội dung ticket để dự đoán loại lỗi của ticket mới.
3. **Tiếp thị:** dùng email và nội dung ticket để gửi đề xuất sản phẩm.

**Yêu cầu:** xác định mục đích cụ thể, trường cần thiết, rủi ro, người nhận, điều kiện phê duyệt và vòng đời cho từng đề xuất.

### Gợi ý lời giải

**Báo cáo theo tháng:** mục đích cụ thể có thể là đếm ticket theo tháng và loại. Dữ liệu xử lý có thể cần mã ticket để chống trùng, loại vấn đề và thời gian tạo; đầu ra chỉ giữ tháng, loại lỗi và số lượng. Không xuất email, nội dung hay file đính kèm sang dashboard. Kiểm tra nhóm nhỏ, quyền người xem và thời hạn lưu kết quả.

**Mô hình phân loại:** đây là một mục đích riêng cần đánh giá căn cứ và sự phù hợp. Trường customerMessage có thể chứa dữ liệu của khách hàng hoặc bên thứ ba. Thử dữ liệu giả hoặc bộ mẫu đã rà soát, giảm định danh và hạn chế trường. Xác định ai gán nhãn, nơi lưu dataset, bên nhận, log, embedding và retention trước khi chạy.

**Tiếp thị:** đánh giá độc lập căn cứ xử lý, kỳ vọng và lựa chọn của người liên quan, mức độ phù hợp giữa mục đích hỗ trợ và tiếp thị, điều kiện thông báo/đồng ý và quyền phản đối khi áp dụng. Không chuyển dữ liệu cho hệ thống marketing trước khi có quyết định rõ ràng. Có thể kết luận **không sử dụng** dữ liệu ticket cho mục đích này.

**Giới hạn 18 tháng:** việc dữ liệu có sẵn trong 18 tháng không chứng minh toàn bộ khoảng thời gian đều cần cho mọi mục đích. Mỗi đề xuất phải chọn phạm vi vừa đủ, xét retention và quyền của dữ liệu nguồn.

**Luồng dữ liệu:** kiểm kê SoR, ETL/staging, dashboard, tập huấn luyện, công cụ đối tác, file export, log, backup và dữ liệu kiểm thử. Thiết kế đường thu hồi quyền, dừng pipeline và xử lý bản sao khi mục đích hết hiệu lực hoặc yêu cầu hợp lệ xuất hiện.

### Checklist tự đánh giá

- Tôi đã mô tả **mục đích gốc và mục đích reuse** bằng kết quả nghiệp vụ cụ thể chưa?
- Tôi có thể chứng minh từng trường **thực sự cần** hoặc thay bằng dữ liệu tổng hợp/rút gọn không?
- Tôi đã xét **căn cứ, mức nhạy cảm, kỳ vọng, hậu quả và người nhận** trước khi cho truy cập chưa?
- Quyền dữ liệu có gắn với **purpose ID đã duyệt**, vai trò và phạm vi không?
- Dataset mới có owner, classification, lineage và retention/xóa phù hợp không?
- Log, bản xuất, backup, ML artifacts và môi trường kiểm thử có nằm trong data map không?
- Khi mục đích thay đổi hoặc hết hạn, có cơ chế **thu hồi, dừng pipeline, xử lý bản sao và kiểm chứng kết quả** không?

**Kết quả học tập mong đợi:** người học có thể đánh giá một yêu cầu tái sử dụng từ góc độ mục đích xử lý, sự cần thiết, phân loại và phạm vi chia sẻ; lập hồ sơ quyết định có thể kiểm tra; thực thi quyền truy cập và phép biến đổi tối thiểu; quản lý retention, xóa và bản sao phát sinh để reuse dữ liệu nằm trong phạm vi được phép.
