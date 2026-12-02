# Field-level sharing: chỉ chia sẻ các trường dữ liệu thật sự cần thiết

## 1. Field-level sharing là gì?

Trong chương **Minimization chia sẻ**, **field-level sharing** là phương pháp quyết định và thực thi **trường dữ liệu nào được phép chuyển tới một bên nhận cho một mục đích cụ thể**, thay vì mặc định chia sẻ nguyên bản ghi, nguyên object, bảng dữ liệu hoặc tài liệu. Mỗi quyết định cần xét **ai nhận, để làm gì, trên những bản ghi nào, ở độ chi tiết nào, qua kênh nào và trong khoảng thời gian nào**.

Ví dụ, doanh nghiệp có một hồ sơ đơn hàng chứa mã đơn, mặt hàng, lịch sử thanh toán, tên người nhận, số liên hệ, địa chỉ giao, ghi chú nội bộ và trạng thái. Một đối tác vận chuyển chỉ cần **đơn được phân công** cùng thông tin đủ để thực hiện giao hàng; họ thường không cần toàn bộ lịch sử mua hoặc ghi chú hỗ trợ nội bộ. Chia sẻ toàn bộ object chỉ vì các trường đang nằm chung một bảng là **over-sharing**.

Field-level sharing là một phần của **data minimization**: giảm dữ liệu **trước khi ra khỏi ranh giới kiểm soát**, từ đó thu hẹp mức ảnh hưởng nếu bên nhận hoặc kênh truyền gặp sự cố. Nó không đồng nghĩa tự động ẩn tất cả giá trị nhạy cảm; dữ liệu cần thiết vẫn có thể được chia sẻ trong một luồng được phép và được bảo vệ phù hợp.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, việc chia sẻ theo trường phải liên kết với **kiểm kê tài sản, phân loại/nhãn nhạy cảm, mục đích xử lý, masking, giới hạn thu thập, retention, xóa, bảo vệ log, backup, bản sao và dữ liệu kiểm thử**. Một payload nhỏ nhưng gửi tới sai bên nhận vẫn có thể không được phép.

> **Nguyên tắc:** Bên nhận được phép tiếp cận một tài sản **không tự động được phép tiếp cận mọi trường** trong tài sản đó. Quyết định đúng phải giới hạn **cột + hàng + độ chi tiết + người nhận + mục đích + thời gian**, và phải được thực thi tại điểm chuyển dữ liệu.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt chia sẻ theo trường với row-level authorization, masking, tokenization, redaction, DLP và mã hóa.
2. Xây ma trận **purpose × recipient × field** có owner, mức nhạy cảm, điều kiện và lý do cần thiết.
3. Thiết kế **allowlist, DTO/projection và policy enforcement** để không đưa các trường bị cấm vào payload.
4. Áp dụng quy tắc cho API, event, CSV/export, file đính kèm, báo cáo và dịch vụ bên thứ ba.
5. Xử lý schema change, unknown field, quyền thay đổi, bản sao và ngoại lệ có hạn.
6. Kiểm chứng bằng SQL, Java/Spring, JSON, YAML, sơ đồ, test ma trận và tình huống nghiệp vụ.

## 2. Phân biệt field-level sharing với các cơ chế liên quan

| Cơ chế | Kiểm soát điều gì? | Không tự bảo đảm điều gì? |
| --- | --- | --- |
| **Field-level sharing** | Tập trường được chuyển cho người nhận trong use case xác định. | Người nhận có quyền với **bản ghi nào** hoặc dùng cho mục đích gì nếu không kiểm tra riêng. |
| **Row-level access** | Những bản ghi/đối tượng người nhận được phép truy cập. | Các cột trong mỗi hàng đã đủ tối thiểu hay chưa. |
| **Field-level authorization** | Ai được đọc/sửa một thuộc tính cụ thể. | Mọi luồng export, event và file dẫn xuất đều tự động tuân thủ nếu không có điểm thực thi. |
| **Masking** | Giảm phần dữ liệu hiển thị hoặc được tiết lộ ở một điểm xử lý. | Dữ liệu gốc đã ngừng được load, lưu hoặc truyền ở các tầng khác. |
| **Redaction** | Loại thông tin khỏi một bản đầu ra nếu được thực hiện đúng. | Bản gốc, lịch sử phiên bản, metadata hoặc attachment đã được xóa. |
| **Tokenization/pseudonymization** | Thay giá trị bằng mã tham chiếu hoặc biểu diễn khác theo cơ chế được chọn. | Dữ liệu đã trở thành vô danh hoặc không thể liên kết lại trong mọi ngữ cảnh. |
| **Encryption** | Bảo vệ bí mật nội dung với bên không có khóa/khả năng giải mã. | Bên nhận có quyền giải mã được phép dùng mọi trường hoặc mục đích. |
| **Classification label** | Mức bảo vệ/tác động của tài sản theo chính sách. | Một nhãn áp dụng đồng nhất cho mọi trường, người nhận hay hành động. |
| **DLP** | Phát hiện/chặn/hạn chế các đường chuyển dữ liệu theo điều kiện. | Thiết kế payload tối thiểu khi service tự xuất nguyên entity qua một API được duyệt. |

**Chia sẻ theo trường và phân quyền theo hàng phải đồng thời đúng.** Một đối tác giao vận có thể được phép nhận địa chỉ giao nhưng chỉ cho **những đơn được phân công**, không phải địa chỉ giao của mọi khách trong hệ thống.

**Chia sẻ theo trường cũng khác với việc che vài giá trị ở giao diện.** Nếu backend gửi nguyên JSON chứa số điện thoại rồi frontend không hiển thị, dữ liệu đã tới trình duyệt. Phải loại trường không cần **trước khi tạo và truyền response**, tốt nhất hạn chế ngay ở truy vấn nguồn.

## 3. Đơn vị chia sẻ: từ field tới gói dữ liệu

Trước khi viết policy, xác định **đối tượng thực tế bên nhận sẽ nhận**:

- **API response:** tên trường và giá trị trong JSON/Protobuf/GraphQL.
- **Event hoặc webhook:** các trường trong message đưa tới consumer/đối tác.
- **CSV/Parquet và dữ liệu xuất:** cột, hàng, metadata, sheet, file đính kèm và cấu hình truy cập.
- **Tài liệu/PDF:** đoạn, trang, bảng, ảnh, comment, layer text và lịch sử chỉnh sửa có thể nhìn thấy.
- **Dashboard/BI:** chỉ số, chiều phân tích, bộ lọc, drill-down và khả năng export.
- **Email hoặc file chia sẻ:** nội dung body, attachment, preview, link, metadata và người nhận.
- **Truy vấn liên kết nhiều nguồn:** các trường có thể không nhạy cảm riêng lẻ nhưng khi kết hợp tạo hồ sơ.

Mỗi định dạng có rủi ro khác nhau. Với JSON, ứng dụng có thể dùng DTO rõ ràng. Với spreadsheet, việc **ẩn cột** không loại cột khỏi file. Với PDF, việc đặt một hình chữ nhật che chữ **không chứng minh text layer đã mất**. Với dashboard, ẩn cột có tên người không bảo đảm người xem không thể suy ra cá nhân từ một nhóm rất nhỏ.

Vì vậy cần phân biệt **logical field** (thuộc tính trong mô hình) với **thông tin có thể khôi phục từ đầu ra**. Một tác vụ được đánh dấu “đã chia sẻ ba trường” chỉ đạt minimization khi không còn dữ liệu dư trong các lớp output khác thuộc phạm vi.

## 4. Bắt đầu từ purpose và bên nhận, không từ danh sách cột có sẵn

Một lỗi thiết kế phổ biến: mở bảng database, chọn gần như mọi cột, rồi hỏi bên nhận “có cần bớt cột nào không?”. Cách đúng hướng là xuất phát từ **nhiệm vụ đã phê duyệt** và chứng minh nhu cầu của từng trường.

### Purpose phải đủ cụ thể

| Mô tả mục đích | Đánh giá |
| --- | --- |
| “Đồng bộ đối tác” | Quá rộng; không rõ tác vụ, tập bản ghi hay trường. |
| “Phân tích vận hành” | Chưa đủ; chưa biết chỉ số và mức chi tiết. |
| “Cung cấp địa điểm giao cho đối tác vận chuyển được phân công” | Có thể bắt đầu lập mapping theo đơn, phương thức giao và đối tác. |
| “Tính tỷ lệ giao đúng hạn theo tỉnh/tháng” | Có thể định nghĩa tập trường cho thống kê. |
| “Gửi thông báo thay đổi lịch qua kênh người dùng đã chọn” | Có thể xét trường liên hệ theo đúng kênh, không gộp với tiếp thị. |

### Bên nhận phải được xác thực bằng nguồn tin cậy

Không đủ nếu request ghi **recipient_type=trusted_partner**. Cần một **registry hoặc cơ chế đáng tin** xác minh danh tính bên nhận, vai trò, mục đích đã duyệt, kênh truyền và phạm vi hợp đồng/tổ chức. Đối tác được phép nhận dữ liệu phục vụ giao hàng không có nghĩa họ được phép nhận dữ liệu marketing hoặc lịch sử thanh toán.

### Một câu giải trình mẫu

~~~text
Purpose: assigned_delivery_fulfillment
Recipient: assigned_carrier
Field: delivery_address
Condition: physical_home_delivery
Necessity: cần định vị điểm giao theo phương thức đã chọn
Alternative considered: mã tỉnh hoặc điểm nhận hàng
Conclusion: mã tỉnh không đủ để giao tại nhà ở flow này
Record scope: chỉ đơn do đối tác được phân công
Use restriction: thực hiện giao đơn tương ứng
Retention: theo lịch và thỏa thuận xử lý đã được duyệt
Review trigger: đổi phương thức giao, bên nhận hoặc cấu trúc địa chỉ
~~~

Đây là ví dụ **một use case giả định**, không phải tuyên bố mọi dịch vụ vận chuyển đều cần cùng một dạng địa chỉ.

## 5. Ma trận purpose × recipient × field

Giả sử doanh nghiệp có bốn luồng:

- **P1:** đối tác vận chuyển nhận thông tin để thực hiện những đơn được giao.
- **P2:** khách hàng xem trạng thái của **chính đơn được phép truy cập**.
- **P3:** bộ phận phân tích tính tỷ lệ giao đúng hạn theo tỉnh/tháng.
- **P4:** nhà cung cấp dịch vụ thông báo gửi cập nhật đơn qua kênh được duyệt.

**Ký hiệu:** R = cần theo phạm vi giả định; C = cần có điều kiện; D = tính từ dữ liệu nguồn, không gửi nguyên giá trị; N = không chia sẻ cho purpose này.

| Trường | P1: Đối tác giao vận | P2: Khách xem trạng thái | P3: KPI tỉnh/tháng | P4: Gửi thông báo |
| --- | --- | --- | --- | --- |
| **order_ref** | R – tham chiếu đơn được giao. | R – liên kết đúng đơn. | D/N – có thể dùng để tránh đếm trùng, không đưa ra báo cáo. | C – mã tham chiếu cho nội dung thông báo nếu cần. |
| **delivery_status** | C – theo nghiệp vụ giao. | R. | D – dùng xác định chỉ số. | C – loại sự kiện cần thông báo. |
| **delivery_address** | C – nếu giao tại địa điểm vật lý. | N ở màn hình chỉ xem trạng thái. | N – có thể chỉ cần province_code đã tách. | N. |
| **recipient_name** | C – nếu cần đối chiếu người nhận theo quy trình. | N ở use case status. | N. | N hoặc chỉ dạng hiển thị tối thiểu nếu thực sự cần. |
| **recipient_phone** | C – nếu kênh liên lạc qua số điện thoại được chấp thuận. | N. | N. | C – chỉ nếu lựa chọn kênh thông báo yêu cầu số điện thoại. |
| **contact_email** | N cho giao tại địa điểm theo flow giả định. | N. | N. | C – chỉ với kênh email và điều kiện phù hợp. |
| **purchase_history** | N. | N. | N. | N. |
| **payment_details** | N. | N. | N. | N. |
| **free_text_support_note** | N; hướng dẫn giao cần thiết nên có luồng/field riêng đã duyệt. | N. | N. | N. |
| **province_code** | C – có thể nằm trong địa chỉ giao. | N. | R/D – chiều thống kê. | N. |
| **delivery_month/on_time_flag** | N cho giao từng đơn. | N. | R/D – giá trị tính toán phục vụ KPI. | N. |

Ma trận này minh họa phương pháp, **không áp đặt danh sách trường bắt buộc cho mọi doanh nghiệp**. Trong trường hợp giao ở điểm lấy hàng, đối tác có thể chỉ cần mã điểm nhận; trong hệ thống liên hệ qua ứng dụng, số điện thoại có thể không cần. Tính cần thiết và điều kiện xử lý phải được review theo nghiệp vụ cụ thể.

### Đọc ma trận theo ba chiều

**Một field, nhiều purpose:** contact_email dùng để thông báo đơn theo kênh được chọn **không tự cho phép** gửi nội dung quảng cáo. Hoạt động tiếp thị là mục đích khác cần điều kiện xử lý và quyền riêng.

**Một purpose, nhiều recipient:** bộ phận hỗ trợ và đối tác giao vận có thể cùng xử lý đơn, nhưng không đương nhiên nhận cùng schema. Khả năng truy cập phải phụ thuộc công việc được giao và mức bảo vệ.

**Một recipient, nhiều bản ghi:** đối tác vận chuyển được phép thấy trường địa chỉ cho một số đơn cụ thể, không phải mọi đơn cùng tenant.

## 6. Quyết định field-level sharing cần những yếu tố nào?

Một mô hình quyết định có thể viết:

~~~text
shareDecision = evaluate(
    trusted_actor,
    authorized_recipient,
    approved_purpose,
    asset_label_and_version,
    record_scope,
    requested_fields,
    needed_granularity,
    transmission_channel,
    approved_contract_and_exceptions,
    current_policy
)
~~~

Các giá trị phải được kiểm tra ở nguồn tin cậy. **Requested_fields** do client gửi chỉ thể hiện yêu cầu, không tự chứng minh client được nhận các trường đó.

### Các bước chính

1. **Định danh actor và bên nhận:** service account, tenant, đối tác, vai trò và kênh được duyệt.
2. **Xác định purpose:** use case và những điều kiện xử lý đã được xem xét, không nhận một chuỗi mơ hồ do người gọi tùy ý đặt.
3. **Xác định asset và phiên bản:** dữ liệu nguồn, nhãn, thay đổi nội dung/định dạng và các hạn chế hiện hành.
4. **Ràng buộc row scope:** chỉ đối tượng/bản ghi bên nhận có quyền; nếu mục đích yêu cầu một tập con thì phải lọc tại nguồn.
5. **Ánh xạ field allowlist:** từng field được phép hay có điều kiện, có cần masking hoặc phép biến đổi không.
6. **Kiểm tra độ chi tiết:** có thể thay giá trị đầy đủ bằng mã vùng, flag, trạng thái hay số tổng hợp không?
7. **Kiểm tra giới hạn vận hành:** số bản ghi, kích thước, tần suất, TTL link/token và thời điểm áp dụng.
8. **Tạo payload tối thiểu:** không serialize entity đầy đủ hoặc ghi dữ liệu bị loại vào log/cache.
9. **Thực thi tại điểm chia sẻ:** API/export/event/mail/cloud link phải áp điều kiện, không chỉ hiển thị nhãn trong UI.
10. **Ghi audit tối thiểu và vòng đời:** quyết định, policy version, người nhận, tập trường và trạng thái enforcement.

**Tách policy decision và enforcement.** Một PDP có thể trả “chỉ được gửi order_ref, delivery_address” nhưng nếu adapter bên ngoài vẫn gửi nguyên OrderEntity thì quyết định chưa được thực thi.

## 7. Thiết kế kiến trúc field-level sharing

~~~mermaid
flowchart TD
    A["Purpose + recipient + field registry đã duyệt"] --> P["Policy decision point"]
    B["Actor / service identity + authorization"] --> P
    C["Asset label / content version"] --> P
    U["Yêu cầu API, event hoặc export"] --> P
    P --> D{"Đủ điều kiện?"}
    D -- "Không / chưa rõ" --> H["Deny hoặc hold để review"]
    D -- "Đủ" --> Q["Query theo row scope và field allowlist"]
    S[("Nguồn dữ liệu được phân loại")] --> Q
    Q --> T["Projection / transform / redaction được kiểm chứng"]
    T --> E["Enforcement: API, file, event hoặc kênh chia sẻ"]
    E --> X["Bên nhận đã xác minh"]
    E -. "Decision và outcome tối thiểu" .-> L[("Audit / monitoring")]
    H -. "Reason code" .-> L
    X --> R["Kiểm soát tiếp nhận, thời hạn, trách nhiệm xử lý"]
    A --> V["Review khi purpose, field hoặc recipient đổi"]
    V --> P
~~~

### Các ranh giới tin cậy

**Nguồn → service:** query chỉ chọn cột/hàng cần; service có quyền đọc nguồn tương xứng nhiệm vụ. Không vì DTO cuối chỉ có hai trường mà cho service account quyền SELECT mọi bảng không cần thiết.

**Service → policy:** policy đọc nhãn và quyền từ registry đáng tin, không tin metadata “approved=true” do caller tự cung cấp.

**Policy → adapter:** adapter phải sử dụng **projection đã được phê duyệt** chứ không tự lấy full entity lần nữa.

**Adapter → người nhận:** kênh, điểm nhận, phạm vi dữ liệu và kết quả thực thi cần kiểm chứng. Việc “allow” ở PDP không chứng minh dữ liệu đã chuyển đúng tập trường.

**Người nhận → vòng đời:** ngay cả sau khi gửi đúng dữ liệu tối thiểu, cần điều kiện sử dụng, retention, quyền chia sẻ tiếp và xử lý khi kết thúc mục đích.

## 8. Enforce bằng allowlist, không chỉ dùng denylist

**Allowlist** mô tả chính xác những trường được phép xuất. **Denylist** cố gắng loại các trường đã biết là nhạy cảm. Trong môi trường schema thay đổi thường xuyên, allowlist giúp tránh lỗi thêm một cột mới rồi vô tình đưa nó vào response/export.

### Ví dụ anti-pattern

~~~java
// Minh họa KHÔNG NÊN: serialize nguyên entity sau đó ẩn vài trường.
Map<String, Object> payload = objectMapper.convertValue(
    orderEntity,
    new com.fasterxml.jackson.core.type.TypeReference<>() {}
);
payload.remove("paymentDetails");
payload.remove("internalNote");
sendToPartner(payload);
~~~

Khi entity được thêm **supportHistory, fraudFlag, recipientIdentity**, payload có thể xuất các trường đó vì denylist không được cập nhật. Hơn nữa, **entity đầy đủ đã được load** và đưa qua objectMapper.

### Hướng đúng: schema allowlist theo use case

~~~json
{
  "shipment_ref": "SHIP-EXAMPLE-081",
  "delivery_location": {
    "province_code": "PROV-A",
    "destination_detail": "Dia diem gia lap"
  },
  "delivery_window": "2026-12-03"
}
~~~

Chỉ những field cần thiết được tạo trong DTO. Nếu cần liên hệ bằng một kênh riêng đã được duyệt, sử dụng một **contract/phiên bản phù hợp**, thay vì luôn gửi số điện thoại và chỉ yêu cầu đối tác bỏ qua khi không dùng.

### Không được đánh đồng null với omitted

~~~json
{
  "shipment_ref": "SHIP-EXAMPLE-081",
  "recipient_phone": null,
  "purchase_history": null
}
~~~

Payload có giá trị null thường không chứa **giá trị** của những trường này, nhưng vẫn tiết lộ **cấu trúc**, có thể tạo hiểu nhầm về quyền sử dụng và tăng rủi ro một bản sau bị điền giá trị không chủ đích. Với dữ liệu không thuộc contract, nên **không đưa field vào output**. Tuy vậy, semantics giữa **null, absent, empty string** phụ thuộc hợp đồng và phải được định nghĩa rõ để tránh lỗi tương thích hoặc xử lý sai.

## 9. SQL: lọc hàng và chọn cột trước khi dữ liệu rời nguồn

### 9.1. Cách dễ tạo over-sharing

~~~sql
-- Không phù hợp: truy xuất quá nhiều cột và không giới hạn đối tác.
SELECT *
FROM orders
WHERE status = 'READY_FOR_DELIVERY';
~~~

Lọc ở Java sau khi đọc bảng không sửa được việc dữ liệu của nhiều khách hoặc tenant đã rời DB. Ánh xạ sang DTO cuối cũng không xóa những gì đã đi qua bộ nhớ/cache/log của service.

### 9.2. Truy vấn theo người nhận được phân công

Giả định các bảng **shipments** và **carrier_assignments** có khóa tenant và đơn tương ứng. Use case chỉ cần địa điểm và khung giao.

~~~sql
SELECT
    s.shipment_ref,
    s.province_code,
    s.delivery_location_detail,
    s.delivery_window
FROM shipments AS s
JOIN carrier_assignments AS a
  ON a.tenant_ref = s.tenant_ref
 AND a.shipment_ref = s.shipment_ref
WHERE s.tenant_ref = :authorized_tenant
  AND a.carrier_ref = :authenticated_carrier
  AND a.active = TRUE
  AND s.shipment_ref = :requested_shipment;
~~~

**Điều quan trọng:** tham số tenant/carrier phải được lấy từ danh tính/quyền đã xác minh, không lấy nguyên giá trị caller đưa vào rồi gọi là authorization. Query có thể cần thêm thời hạn phân công, trạng thái đơn và policy khi một đơn chuyển đối tác; đây là minh họa, không phải kiểm soát quyền hoàn chỉnh.

### 9.3. Khi một field chỉ cần trong điều kiện lọc

Ví dụ, tenant_ref và carrier_ref phục vụ **WHERE/JOIN**, không nhất thiết phải đưa vào **SELECT/output**. Ngược lại, nếu người nhận cần tham chiếu shipment_ref để thực hiện nhiệm vụ, đó là một field có lý do rõ ràng.

### 9.4. Không chỉ cột, còn số hàng

~~~sql
SELECT
    s.shipment_ref,
    s.province_code,
    s.delivery_location_detail
FROM shipments AS s
JOIN carrier_assignments AS a
  ON a.tenant_ref = s.tenant_ref
 AND a.shipment_ref = s.shipment_ref
WHERE s.tenant_ref = :authorized_tenant
  AND a.carrier_ref = :authenticated_carrier
  AND a.active = TRUE
  AND s.delivery_window_start >= :from_time
  AND s.delivery_window_start < :to_time
ORDER BY s.delivery_window_start, s.shipment_ref
LIMIT :server_enforced_page_size;
~~~

Cần **phân trang ổn định, giới hạn server và xử lý nhiều trang** nếu use case thực sự cần nhiều đơn. Không dùng LIMIT ngắn rồi âm thầm bỏ giao hàng cần thực hiện. Mục tiêu là tránh một response/export không kiểm soát và bảo đảm job chỉ xử lý đúng tập bản ghi được phép.

## 10. Java/Spring Boot: projection tách theo nhu cầu của recipient

Một lỗi tinh vi: service luôn SELECT thêm số điện thoại rồi **không serialize** nó với một số đối tác. Cách đó đã giảm payload ở ranh giới gửi đối tác nhưng **vẫn load dữ liệu không cần trong service**. Khi có thể, chọn projection **khác nhau từ DB** theo quyết định policy.

### 10.1. Hai hợp đồng có phạm vi khác nhau

~~~java
package com.example.shipment;

public record BasicDeliveryView(
    String shipmentRef,
    String provinceCode,
    String deliveryLocationDetail,
    String deliveryWindow
) {}

public record DeliveryWithContactView(
    String shipmentRef,
    String provinceCode,
    String deliveryLocationDetail,
    String deliveryWindow,
    String recipientPhone
) {}
~~~

Các lớp trên minh họa dạng DTO; khi triển khai Java thực tế cần đặt mỗi public record trong tệp tương ứng hoặc điều chỉnh visibility cho hợp lệ. Bản có contact chỉ được sử dụng khi phương thức liên hệ qua điện thoại là **trường cần thiết và được duyệt**.

### 10.2. Hai query riêng, không lấy union của mọi field

~~~java
package com.example.shipment;

import java.util.Optional;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface ShipmentShareRepository
        extends Repository<ShipmentEntity, Long> {

    @Query("""
        select new com.example.shipment.BasicDeliveryView(
          s.shipmentRef, s.provinceCode,
          s.deliveryLocationDetail, s.deliveryWindow
        )
        from ShipmentEntity s
        join CarrierAssignmentEntity a
          on a.tenantRef = s.tenantRef
         and a.shipmentRef = s.shipmentRef
        where s.tenantRef = :tenantRef
          and s.shipmentRef = :shipmentRef
          and a.carrierRef = :carrierRef
          and a.active = true
        """)
    Optional<BasicDeliveryView> findBasic(
        @Param("tenantRef") String tenantRef,
        @Param("shipmentRef") String shipmentRef,
        @Param("carrierRef") String carrierRef
    );

    @Query("""
        select new com.example.shipment.DeliveryWithContactView(
          s.shipmentRef, s.provinceCode,
          s.deliveryLocationDetail, s.deliveryWindow,
          s.recipientPhone
        )
        from ShipmentEntity s
        join CarrierAssignmentEntity a
          on a.tenantRef = s.tenantRef
         and a.shipmentRef = s.shipmentRef
        where s.tenantRef = :tenantRef
          and s.shipmentRef = :shipmentRef
          and a.carrierRef = :carrierRef
          and a.active = true
        """)
    Optional<DeliveryWithContactView> findWithContact(
        @Param("tenantRef") String tenantRef,
        @Param("shipmentRef") String shipmentRef,
        @Param("carrierRef") String carrierRef
    );
}
~~~

**Giới hạn ví dụ:** ShipmentEntity, CarrierAssignmentEntity và property tương ứng là các lớp giả định. JPQL phải được kiểm tra với mapping/provider của dự án; mẫu query không tự bao phủ mọi rule về thời gian phân công, quyền và trạng thái. Dù DTO đã chọn cột cụ thể, **phải xem SQL được tạo thật** trong integration test và tránh fetch graph không cần.

### 10.3. Service chỉ gọi query có field đã được phê duyệt

~~~java
package com.example.shipment;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ShipmentShareService {

    private final ShipmentShareRepository repository;
    private final SharingPolicy sharingPolicy;

    public ShipmentShareService(
        ShipmentShareRepository repository,
        SharingPolicy sharingPolicy
    ) {
        this.repository = repository;
        this.sharingPolicy = sharingPolicy;
    }

    @Transactional(readOnly = true)
    public Object payloadForAuthorizedCarrier(
        TrustedCarrierIdentity identity,
        String shipmentRef,
        String approvedPurposeRef
    ) {
        ShareDecision decision = sharingPolicy.requireApproved(
            identity, shipmentRef, approvedPurposeRef
        );

        if (decision.permitsPhoneContact()) {
            return repository.findWithContact(
                identity.tenantRef(), shipmentRef, identity.carrierRef()
            ).orElseThrow(ShareNotAllowedException::new);
        }

        return repository.findBasic(
            identity.tenantRef(), shipmentRef, identity.carrierRef()
        ).orElseThrow(ShareNotAllowedException::new);
    }
}
~~~

**TrustedCarrierIdentity, SharingPolicy, ShareDecision, ShareNotAllowedException** là thành phần giả định. Trong hệ thống thật, policy phải chứng minh **recipient, purpose, row-scope, field-set và phiên bản quyết định**, còn câu query phải ràng buộc quyền đủ mạnh, kể cả xử lý thay đổi phân công trong lúc chạy. Nếu cần nhiều loại schema, nên dùng contract/strategy rõ thay vì để client tự thêm tên field và service đưa thẳng vào SELECT.

### Vì sao không nên chỉ dựa vào annotation ẩn field?

Các cơ chế như **@JsonIgnore, JSON View, null suppression** có ích cho serialization, nhưng **không kiểm soát chuyện entity đầy đủ đã được load**, được ghi vào log hay gửi qua một serializer khác. **DTO/projection tách mục đích** giúp hạn chế dữ liệu ở ranh giới DB → app lẫn app → recipient.

## 11. Field-level authorization: không tự tin vào requestedFields

Một API cho client chọn cột có thể trông linh hoạt:

~~~json
{
  "purpose_ref": "assigned_delivery_fulfillment",
  "fields": ["shipment_ref", "delivery_location_detail", "recipient_phone"]
}
~~~

Danh sách này **chỉ là yêu cầu**, không phải quyền. Nếu server nối tên field trực tiếp vào SQL hay một query builder không ràng buộc, attacker có thể đòi **payment_details, secret, internal_notes** hoặc thử các biểu thức ngoài contract.

### Hướng an toàn hơn

1. Có **field registry** với mã field, loại dữ liệu, nhãn và quyền theo từng purpose/recipient.
2. Server giao tập requestedFields với **allowlist đã duyệt**, không chấp nhận trường chưa biết.
3. Dùng **truy vấn/DTO được định nghĩa trước** hoặc query builder chỉ cho phép **identifier từ allowlist code**, không lắp nối nguyên chuỗi client vào SQL.
4. Ràng buộc row-scope, tenant, người nhận và số lượng record ở server.
5. Nếu request có field bị cấm, **từ chối hoặc thực thi cơ chế giảm trường đã được contract quy định**; không âm thầm trả giá trị.
6. Kiểm tra thay đổi nhãn, quyền và purpose trước khi chuyển dữ liệu.
7. Audit các trường đã được phê duyệt/thực gửi ở mức metadata, không chép giá trị thật.

### Không để client đoán sự tồn tại của trường/bản ghi

Lỗi có thể làm lộ thông tin khi trả khác nhau giữa “không có hồ sơ”, “có hồ sơ nhưng thiếu quyền”, “có số điện thoại nhưng bị ẩn”. Cách phản hồi phải tránh tiết lộ dữ liệu không được phép, đồng thời đáp ứng nhu cầu chẩn đoán của người có quyền qua kênh riêng.

## 12. Masking, redaction và biến đổi trước khi chia sẻ

Chỉ đưa một trường vào payload không có nghĩa phải gửi **giá trị đầy đủ**. Nếu mục đích cần ít độ chi tiết hơn, có thể biến đổi dữ liệu tại điểm đáng tin.

| Phương pháp | Ví dụ use case | Rủi ro/giới hạn |
| --- | --- | --- |
| **Omit field** | Dashboard không cần contact_email. | Giảm dữ liệu rõ ràng nhất nếu field không cần. |
| **Partial masking** | Nhân viên hỗ trợ chỉ cần đối chiếu phần cuối mã tham chiếu. | Giá trị còn lại vẫn có thể nhạy cảm; backend vẫn có thể giữ toàn bộ nếu masking muộn. |
| **Generalization** | Phân tích theo tỉnh thay vì địa chỉ chính xác. | Nhóm nhỏ hoặc kết hợp dữ liệu khác vẫn có thể suy luận cá nhân. |
| **Aggregation** | Tổng số đơn theo kỳ, không xuất danh sách khách. | Bộ lọc chi tiết hoặc truy vấn chồng lấn có thể tiết lộ thông tin. |
| **Tokenization** | Đối tác xử lý theo mã tham chiếu thay vì định danh trực tiếp khi thiết kế cho phép. | Hệ ánh xạ token phải được bảo vệ; token vẫn có thể là dữ liệu liên kết được. |
| **Redaction file** | Tạo PDF đã xóa nội dung nội bộ trước khi gửi. | Phải loại text layer, metadata, comment, attachment; che thị giác đơn thuần chưa đủ. |
| **Encryption** | Truyền qua kênh bảo vệ và kiểm soát người giải mã. | Không thay mục đích hoặc quyền; người nhận có khả năng giải mã vẫn thấy các trường được gửi. |

### Ba mức cắt giảm

1. **Không chia sẻ:** field không phục vụ purpose → loại khỏi query và payload.
2. **Chia sẻ đã biến đổi:** chỉ cần phần cuối, mã vùng hoặc thống kê → biến đổi ở phía kiểm soát trước khi gửi.
3. **Chia sẻ đầy đủ có điều kiện:** field là cần thiết và được phép → truyền qua kênh, người nhận, quyền và thời hạn phù hợp.

**Không dùng masking như biện minh cho việc vẫn xuất toàn bộ giá trị gốc vào log, cache hoặc file đính kèm.** Nếu định dạng đầu ra có khả năng khôi phục dữ liệu gốc, cần kiểm chứng kỹ thuật của phép biến đổi.

## 13. Chia sẻ qua event, webhook và message broker

Một vấn đề thường gặp là service công bố **OrderUpdated** với nguyên OrderEntity để “consumer nào cần thì dùng”. Mỗi consumer có mục đích và quyền khác nhau; consumer chỉ cần status không nên nhận địa chỉ, email hay thông tin thanh toán.

### Event quá rộng

~~~json
{
  "event_type": "ORDER_UPDATED",
  "order_ref": "ORD-DEMO-0042",
  "status": "IN_TRANSIT",
  "recipient_phone": "0000000000",
  "delivery_address": "Dia chi gia lap",
  "support_history": ["Noi dung gia lap"],
  "payment_details": "EXCLUDED_IN_CORRECT_DESIGN"
}
~~~

Trường payment_details ở đây chỉ là **giá trị đánh dấu giả**, nhằm chỉ ra một schema quá rộng. Việc một consumer bỏ qua nó không làm giảm dữ liệu đã tới broker hoặc có thể được lưu trong queue/replica/dead-letter.

### Event theo purpose

~~~json
{
  "event_type": "ORDER_STATUS_CHANGED",
  "event_version": 2,
  "order_ref": "ORD-DEMO-0042",
  "status": "IN_TRANSIT",
  "occurred_at": "2026-11-30T06:00:00Z"
}
~~~

Consumer vận chuyển có thể cần một event/luồng riêng với **payload giao được duyệt**. Không nên nhồi mọi khả năng sử dụng vào một event công khai cho nhiều nhóm. Những thông tin có giới hạn cũng phải bảo vệ qua ACL/topic, tenant separation, broker encryption khi cần, schema registry, retention và DLQ.

### Các đường dữ liệu dễ bị bỏ qua

- **Retry và DLQ:** có thể giữ payload lâu hơn luồng chính.
- **Message replay:** có thể gửi lại dữ liệu sau khi quyền/đối tác thay đổi.
- **Schema evolution:** thêm field vào event có thể tự động làm tất cả consumer nhìn thấy field mới.
- **Monitoring và tracing:** có thể ghi nguyên body vào log điều phối.
- **Data lake ingest:** consumer có thể đổ nguyên event vào kho phân tích khác mục đích.

Phân loại và retention của event/queue cần xét **nội dung thực tế**, không chỉ tên topic “status-events”.

## 14. File, CSV, spreadsheet, PDF và email: field-level sharing ngoài API

Field-level sharing không chỉ là JSON. Trong vận hành, việc xuất file và chuyển tiếp tài liệu có thể làm over-sharing dễ xảy ra hơn.

### 14.1. CSV/spreadsheet

- Tạo **tệp xuất từ một query/DTO allowlist** cho mục đích đó.
- Loại các cột không cần **trước khi viết file**, không chỉ ẩn cột trong bảng tính.
- Kiểm tra workbook có **sheet ẩn, formula, comment, metadata, named range hoặc bản copy** làm lộ dữ liệu không mong muốn.
- Tránh lấy nguyên file xuất dành cho nhóm nội bộ rồi gửi lại cho đối tác chỉ cần một phần.
- Với CSV, chú ý dữ liệu có thể bắt đầu bằng ký tự gây **formula injection** khi mở bằng spreadsheet; cần xử lý giá trị từ nguồn không tin cậy phù hợp với định dạng xuất, không bỏ quyền kiểm tra chỉ vì đã giảm cột.

### 14.2. PDF/tài liệu

Tạo **bản chia sẻ riêng** với nội dung được phép, kiểm tra text layer, nhận xét, ảnh, chữ trong scan, lịch sử sửa và file nhúng. Việc tô nền đen lên số điện thoại không chứng minh nội dung gốc đã bị loại. Kết quả redaction phải được kiểm chứng bằng công cụ và quy trình phù hợp trước khi phát hành.

### 14.3. Email và attachment

Nội dung email có thể bình thường nhưng attachment chứa hồ sơ khách. Chính sách chia sẻ phải xét **cả gói nội dung thực gửi**, người nhận, địa chỉ chuyển tiếp và đường lưu sau khi gửi. Không dùng nhãn thấp của email body để suy ra mọi attachment an toàn.

### 14.4. Dashboard/BI

Ẩn cột trên màn hình **không đủ** nếu quyền export hoặc truy vấn API dữ liệu nền còn mở. Cần field/row policy tại tầng tin cậy, kiểm tra drill-down, bộ lọc và số lượng nhóm. Nhóm có một người có thể cho phép suy ra thông tin cá nhân dù dashboard chỉ hiển thị một con số.

## 15. Tài sản dẫn xuất và aggregate impact

**Không thể chỉ đếm số field** để kết luận mức nhạy cảm. Một field là token đặc quyền có thể nhạy cảm hơn hàng chục field công khai. Ngược lại, nhiều cột tưởng như bình thường có thể **liên kết lại thành hồ sơ cá nhân**.

### Bốn tình huống dễ đánh giá sai

1. **Không còn tên nhưng còn định danh ổn định:** một customer_ref có thể liên kết với dữ liệu nơi khác để suy ra người.
2. **Không còn địa chỉ nhưng còn thời điểm và vị trí chi tiết:** một chuỗi vị trí có thể đủ để suy ra hành vi.
3. **Báo cáo chỉ có tổng số nhưng nhóm rất nhỏ:** một bộ lọc theo địa điểm/tuần có thể giúp đoán dữ liệu về cá nhân.
4. **Hai nguồn đều được chia sẻ có giới hạn nhưng người nhận được ghép lại:** tổng mức ảnh hưởng có thể cao hơn từng nguồn độc lập.

### Nguyên tắc đánh giá đầu ra

| Câu hỏi | Lý do |
| --- | --- |
| Người nhận có thể liên kết field này với ID khác không? | Token/mã giả chưa chắc loại bỏ khả năng nhận dạng. |
| Bộ lọc có cho phép cô lập một người hoặc một sự kiện không? | Output tổng hợp vẫn có thể bị suy luận. |
| Số người/bản ghi nằm trong mỗi nhóm là bao nhiêu? | Quy mô và khả năng suy luận ảnh hưởng mức bảo vệ. |
| Có thể khôi phục field bị loại từ metadata, URL, file phụ không? | Field-level sharing phải xét toàn bộ gói. |
| Bên nhận có nhiều dataset từ cùng tổ chức không? | Kết hợp dữ liệu có thể nâng aggregate impact. |

**Không tự động hạ nhãn** vì một trường định danh trực tiếp đã bị xóa. Nhãn của output dẫn xuất phải được đánh giá theo **nội dung, ngữ cảnh, người nhận và khả năng liên kết**. Cũng không máy móc buộc mọi báo cáo tổng hợp kế thừa nhãn cao nhất của nguồn nếu đầu ra đã được đánh giá phù hợp và giảm rủi ro.

## 16. Policy-as-data: định nghĩa field-level sharing có thể review

Một policy bản ghi cần xác định **ai được nhận, để làm gì, field nào, lúc nào, dưới điều kiện gì**, cùng bằng chứng và owner.

~~~yaml
# Minh họa governance policy, không phải cấu hình chạy trực tiếp của DLP.
sharing_policy_id: carrier_delivery_field_policy
policy_version: 3
business_owner: order_operations
security_review_ref: review-example-2026-11
purpose_id: assigned_delivery_fulfillment
source_asset: order_delivery_records
classification_policy_ref: approved_delivery_classification
recipient:
  category: approved_carrier
  identity_source: trusted_recipient_registry
  require_active_assignment: true
  approved_channel: partner_delivery_api
row_scope:
  tenant: authenticated_tenant
  carrier: authenticated_carrier
  assignment_state: active
  max_records_per_response: 100
field_contracts:
  basic_delivery_v2:
    allowed:
      - shipment_ref
      - province_code
      - delivery_location_detail
      - delivery_window
    prohibited:
      - purchase_history
      - payment_details
      - internal_support_note
      - marketing_profile
  phone_contact_v1:
    extends: basic_delivery_v2
    additional_allowed:
      - recipient_phone
    condition: approved_phone_contact_is_necessary
    require_separate_approval: true
transforms:
  validate_no_extra_fields: true
  deny_unknown_schema_fields: true
  do_not_serialize_source_entity: true
enforcement:
  check_access_before_query: true
  enforce_row_and_field_allowlist: true
  recipient_change_action: reauthorize
  stale_policy_action: hold
  approved_contract_only: true
  audit_actual_exported_field_set: true
exceptions:
  require_authorized_owner_approval: true
  time_bound: true
  exclude_non_overridable_prohibitions: true
retention_policy_ref: approved_partner_delivery_schedule
review_triggers:
  - recipient_changed
  - purpose_changed
  - new_field
  - schema_version_changed
  - new_downstream_consumer
  - classification_changed
  - data_scope_expanded
~~~

Giá trị trên là **mẫu thiết kế**, không có tác dụng nếu chưa được triển khai vào backend, registry, query, DTO, adapter và kiểm soát người nhận. Việc ghi **require_separate_approval** trong YAML không tự thay hành động duyệt của người có thẩm quyền. Các số giới hạn và field-set phải được owner đánh giá trong hệ thống thật.

### Field registry nên bao gồm

| Thuộc tính | Ví dụ | Vai trò |
| --- | --- | --- |
| **field_id** | recipient_phone | Định danh ổn định dù tên cột vật lý thay đổi. |
| **description** | Kênh liên hệ khi giao đơn. | Giải thích dữ liệu thực chứa gì. |
| **category/label** | Contact data / Confidential theo policy. | Hướng dẫn yêu cầu bảo vệ, không tự quyết định chia sẻ. |
| **allowed_purposes** | assigned_delivery_fulfillment có điều kiện. | Giảm tái sử dụng ngoài phạm vi. |
| **allowed_recipients** | approved_carrier khi có assignment. | Giới hạn điểm nhận. |
| **granularity** | Full phone chỉ khi phương thức liên hệ yêu cầu. | Tránh gửi giá trị đầy đủ không cần. |
| **owner/reviewer** | order_operations / authorized_review_group. | Trách nhiệm và đường xử lý thay đổi. |
| **retention_ref** | approved_partner_delivery_schedule. | Xác định cách xử lý khi hết mục đích. |

Registry không nên lưu **số điện thoại hoặc giá trị thực** chỉ để giải thích trường được dùng vào việc gì.

## 17. Schema evolution và lỗi over-sharing khi thêm field

Một schema có thể tăng từ 12 lên 15 trường sau vài sprint. Nếu hệ thống chia sẻ bằng cách **serialize entity hoặc SELECT *** thì ba trường mới có thể xuất hiện ở API/export mà không có review.

### Những thay đổi cần xem xét

- Thêm cột **fraud_score, identity_document_ref, support_history** vào entity dùng cho endpoint đối tác.
- Chuyển event từ trạng thái đơn sang payload chi tiết do “consumer mới cần”.
- Thêm trường vào response JSON mà không tăng version hoặc cập nhật contract.
- Bật một field mới trong GraphQL/BI có thể được hỏi bởi mọi client.
- Đổi nguồn giá trị từ dữ liệu đã che sang dữ liệu đầy đủ.
- Đổi loại dữ liệu từ mã tỉnh sang tọa độ chính xác.
- Đổi quyền hoặc người nhận sau khi một hợp đồng chia sẻ đã được chấp thuận.

### Cơ chế phòng ngừa

1. **DTO/allowlist cố định cho từng contract version**; field mới không tự lọt vào.
2. **Contract test** đối chiếu tập trường thực xuất với manifest được duyệt.
3. **Code review / approval gate** khi thay field-set, purpose, recipient hoặc granularity.
4. **Schema registry** và chính sách thay đổi có kiểm soát cho event/webhook.
5. **Negative test** bảo đảm field nhạy cảm mới không được gửi ngay cả khi source entity được mở rộng.
6. **Quản lý tương thích:** khi loại field cũ, có lộ trình consumer; khi thêm field mới, chỉ mở trong scope phù hợp.
7. **Theo dõi payload thật sau serialization** tại môi trường test, không dựa duy nhất vào kiểu DTO được khai báo.

**Không tự động cho phép unknown field để “tương thích tương lai”** ở kênh nhạy cảm. Nếu contract cho bỏ qua field không biết, phải xác minh field đó **không được lưu, chuyển, log hay truyền tiếp** do một tầng khác.

## 18. Quyền, consent/điều kiện xử lý và giới hạn mục đích

Một đối tác ký hợp đồng bảo mật hoặc một nhân viên đăng nhập hợp lệ **không tự nhận mọi quyền xử lý**. Field-level sharing cần kiểm tra độc lập:

**Authorization:** actor có quyền thực hiện thao tác, recipient có quyền nhận **đúng field và record** theo vai trò/assignment, hệ thống có cơ chế thu hồi.

**Purpose/processing condition:** hoạt động xử lý và mục đích đã được xem xét theo chính sách và pháp luật áp dụng. **Không mặc định mọi hoạt động đều đòi consent**, cũng không mặc định “đã có consent” nghĩa là được dùng mọi field cho mọi mục đích. Phải xem sự phù hợp của điều kiện xử lý, phạm vi và trách nhiệm liên quan.

**Classification:** mức nhạy cảm của dữ liệu/nhóm trường và tập kết hợp quyết định yêu cầu bảo vệ. Nhãn cao không tự cấm tất cả nghiệp vụ, nhưng cũng không tự cho phép chia sẻ sau khi mã hóa.

**Data minimization:** ngay cả khi được phép xử lý, chỉ chia sẻ trường/hàng/độ chi tiết **cần thiết**.

**DLP/sharing control:** cần một điểm thực thi xác thực điểm nhận, chặn kênh không được phép, kiểm tra file/attachment và ghi nhận outcome. Không thể tuyên bố “DLP đã bảo vệ” nếu chỉ chạy ở chế độ monitor hoặc adapter không thực thi.

### Không dùng mục đích mới để tận dụng dữ liệu cũ một cách ngầm định

Đã chia sẻ contact_email cho dịch vụ gửi thông báo đơn không có nghĩa được chuyển danh sách đó cho một công cụ tiếp thị mới. Việc đổi mục đích cần đánh giá **mục đích, điều kiện xử lý, người nhận, field-set, thông báo/minh bạch khi phù hợp, hợp đồng và retention**, trước khi mở luồng.

## 19. Ngoại lệ và phê duyệt chia sẻ thêm field

Trong vận hành có tình huống một đối tác cần thêm trường trong một khoảng thời gian ngắn để xử lý vấn đề. Không nên biến ngoại lệ thành quyền vĩnh viễn hoặc cho phép người dùng tự nhấn “Override”.

### Mẫu hồ sơ ngoại lệ

~~~yaml
exception_ref: field-share-exception-009
policy_ref: carrier_delivery_field_policy:v3
asset_scope_ref: assigned_shipments_for_case_042
asset_version_ref: approved_snapshot_7
requester_ref: staff-ref-017
recipient_ref: verified-carrier-ref-008
purpose_ref: resolve_failed_delivery_case_042
additional_fields:
  - recipient_phone
reason_code: temporary_contact_needed_for_reassignment
reviewed_by_ref: authorized-data-owner-ref-002
approved_channel: approved_partner_delivery_api
max_record_scope: assigned_case_shipments_only
effective_from: "2026-12-01T00:00:00Z"
expires_at: "2026-12-02T00:00:00Z"
hard_prohibition_override: false
audit_ref: field-share-audit-009
review_after_expiry: true
~~~

Ngoại lệ là ví dụ **không tự cấp quyền**. Reviewer phải xác minh người nhận, sự cần thiết, phương án ít dữ liệu hơn và các điều kiện không được vượt. Một số trường hoặc use case có thể **không được phép cấp ngoại lệ** theo quy định/chính sách áp dụng.

### Chu trình ngoại lệ

1. Người đề nghị nêu **trường bổ sung, bản ghi, lý do, người nhận và thời hạn**.
2. Owner/reviewer so với purpose-to-field mapping, cân nhắc masking hoặc kênh khác.
3. Kiểm tra điều kiện xử lý và quy tắc hard-deny không được vượt.
4. Phê duyệt trong phạm vi cụ thể hoặc từ chối; lưu reason code.
5. Enforcement cập nhật theo quyền đã xác minh, **không sửa allowlist toàn cục** chỉ vì một trường hợp.
6. Tự hết hạn theo cơ chế và kiểm tra lại; xử lý bản copy của bên nhận theo nghĩa vụ phù hợp.

Không ghi nguyên dữ liệu được yêu cầu chia sẻ trong ticket chỉ để giải thích ngoại lệ; dùng asset_ref, field_id, sample giả và kênh truy cập evidence có quyền.

## 20. Bảo vệ payload tại điểm thực thi và trên đường truyền

Một payload đã được tối thiểu hóa vẫn cần bảo vệ khi gửi.

### Với API

- Xác thực actor/service và recipient; kiểm tra authorization **trước query và tại điểm phát dữ liệu** thích hợp.
- Chỉ serialize DTO đã kiểm chứng; hạn chế record/page size và điều kiện filter.
- Dùng transport bảo vệ thích hợp; không truyền secret trong URL/query string khi không cần.
- Giới hạn rate/export volume để tránh đối tác truy vấn từng phần rồi tái tạo toàn bộ dataset ngoài scope.
- Không để error handler hoặc debug middleware ghi full request/response body.
- Khi quyết định quyền dựa vào phiên bản/snapshot, xử lý tình huống **TOCTOU** nếu assignment, nhãn hoặc dữ liệu thay đổi giữa lúc kiểm tra và lúc gửi.

### Với file export

- Tạo **file mới từ allowlist**, không sửa một file đầy đủ rồi hy vọng cột ẩn không bị đọc.
- Giới hạn tập record, tên cột, sheet, metadata và định dạng đầu ra.
- Đặt quyền tải, thời hạn link, điểm nhận và điều kiện lưu/chuyển tiếp.
- Kiểm tra file sau xuất để bảo đảm không có cột/giá trị/attachment ngoài contract.
- Theo dõi bản xuất tạm và xóa theo lịch; không mặc định xóa bản gốc của người nhận qua một lệnh từ hệ thống nguồn.

### Với message/event

- Dùng topic/queue có ACL và schema theo purpose.
- Giới hạn replay, retry, DLQ, retention và việc ingest sang kho mới.
- Phân loại event theo **nội dung thật** và giới hạn consumer.

### Với đối tác

Định nghĩa trách nhiệm xử lý, phạm vi dùng, các subprocessors/điểm lưu phù hợp, thời hạn, sự cố và phương pháp trả/xóa theo điều kiện áp dụng. Một kênh HTTPS không giải quyết được việc bên nhận giữ dữ liệu quá lâu hoặc dùng cho mục đích khác.

## 21. Audit: ghi nhận bộ trường đã chia sẻ, không giữ lại dữ liệu thô

Để giải trình, cần biết **ai đã chia sẻ gì về mặt schema và phạm vi**, cho bên nào, theo rule nào và kết quả thực thi. Không cần mặc định nhân bản toàn bộ payload nhạy cảm vào audit.

~~~json
{
  "event_id": "field-share-00042",
  "occurred_at": "2026-11-30T08:00:00Z",
  "actor_ref": "partner-service-ref-08",
  "recipient_ref": "approved-carrier-ref-008",
  "purpose_ref": "assigned_delivery_fulfillment",
  "asset_ref": "shipment-data",
  "asset_version": 7,
  "policy_ref": "carrier_delivery_field_policy:v3",
  "contract_ref": "basic_delivery_v2",
  "exported_fields": [
    "shipment_ref",
    "province_code",
    "delivery_location_detail",
    "delivery_window"
  ],
  "row_scope_ref": "assigned_shipments",
  "record_count": 14,
  "channel": "partner_delivery_api",
  "decision": "ALLOW_WITH_CONTROLS",
  "enforcement_status": "delivered_to_verified_recipient",
  "correlation_ref": "request-ref-0042"
}
~~~

Các ID và thời điểm trên chỉ là **dữ liệu giả**. Metadata audit có thể giúp liên kết tới người hoặc hành vi doanh nghiệp, vì vậy audit cũng cần **nhãn phù hợp, quyền hạn chế, bảo đảm tính toàn vẹn, retention và xử lý khi hết hạn**.

### Decision khác với delivery

| Trạng thái | Diễn giải |
| --- | --- |
| **ALLOW_DECIDED** | Policy cho phép theo điều kiện; chưa chứng minh đã chuyển đúng nội dung. |
| **PAYLOAD_VALIDATED** | Đã xác minh field/row/schema theo contract tại điểm kiểm soát. |
| **TRANSFER_ATTEMPTED** | Adapter đã bắt đầu truyền. |
| **TRANSFER_CONFIRMED** | Có bằng chứng kỹ thuật phù hợp về kết quả truyền tới điểm nhận. |
| **BLOCKED_BEFORE_TRANSFER** | Đã ngăn tại điểm thực thi trước khi chuyển. |
| **DETECTED_AFTER_TRANSFER** | Phát hiện sai sau khi đã gửi; cần xử lý sự cố, không ghi như block thành công. |

Không tự khẳng định bên nhận đã **xóa sau khi nhận** chỉ vì API trả 200 hoặc hệ thống nguồn đã hết hạn một link. Theo dõi downstream theo khả năng kỹ thuật và điều kiện thỏa thuận.

## 22. Retention, xóa, backup và bản sao sau khi chia sẻ

Field-level sharing giúp **giảm lượng dữ liệu chuyển**, nhưng một khi dữ liệu đã tới nơi khác, nó có thể xuất hiện trong **database, log, cache, search index, event, file tải về, backup, snapshot và môi trường test** của bên nhận.

### Bản đồ vòng đời

~~~mermaid
flowchart LR
    S[("Nguồn được phân loại")] --> P["Projection theo field/row policy"]
    P --> T["Payload đã duyệt"]
    T --> A["API / event / file"]
    A --> R[("Kho bên nhận")]
    A -. "Log tối thiểu" .-> L[("Audit nguồn")]
    A -. "Retry / queue" .-> Q[("Bản sao tạm")]
    R --> C[("Cache / export bên nhận")]
    R --> B[("Backup bên nhận")]
    R --> D["Hết purpose / retention / nghĩa vụ xử lý"]
    D --> E["Xóa / trả / hạn chế sử dụng theo điều kiện"]
    Q --> F["Xử lý bản sao tạm theo lịch"]
    T --> V["Review khi scope, schema hoặc đối tác đổi"]
~~~

### Những câu hỏi bắt buộc

1. Người nhận giữ từng field trong bao lâu và phục vụ đúng purpose nào?
2. Có truyền tiếp tới hệ thống hoặc bên thứ ba khác không? Các điều kiện áp dụng là gì?
3. Bản copy trong retry, DLQ, export và ticket có retention nào?
4. Có dữ liệu bị copy sang staging/test hoặc kho phân tích khác không?
5. Khi đơn bị hủy hoặc quyền xử lý thay đổi, những bản nào có thể cập nhật, xóa hoặc ngừng dùng?
6. Backup/restore có thể khôi phục dữ liệu đã hết hạn; quy trình đối soát sau restore là gì?
7. Có thể chứng minh tác vụ xóa/đóng quyền bằng metadata mà không nhân bản lại raw data không?

**Không có một thời hạn retention chung cho mọi trường.** Lịch cần căn cứ mục đích và nghĩa vụ áp dụng. **Không thể hứa xóa tức thì ở mọi bản backup hoặc thiết bị người nhận** nếu kiến trúc không hỗ trợ. Phải mô tả rõ trách nhiệm, giới hạn và biện pháp xử lý phù hợp.

### Đổi nhãn không tự thu hồi dữ liệu đã chia sẻ

Nếu một file nguồn được nâng từ Internal lên Confidential, bản export cũ ở phía nhận vẫn có thể tồn tại. Cần xác minh quyền và đường chia sẻ, xử lý link, file xuất, bản sao và thông báo phù hợp. Thay nhãn metadata trong catalog không phải là thao tác thu hồi dữ liệu từ tất cả nơi đã đi qua.

## 23. Kiểm thử field-level sharing end-to-end

Không nên chỉ assert API trả ít trường. Cần kiểm tra **query, authorization, schema, dữ liệu thực được serialize, các bản sao và kết quả ở recipient**.

| Ca kiểm thử | Dữ liệu giả / điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| **Basic contract** | Đơn có tên, số điện thoại, payment và support note; đối tác dùng basic_delivery. | Chỉ những trường trong allowlist được load và gửi. |
| **Contact có điều kiện** | Một đối tác được duyệt kênh liên hệ, đối tác khác không. | Query/DTO có phone chỉ chạy cho use case được phép. |
| **Cross-tenant** | Tenant A/B có shipment_ref giống nhau. | Không thể nhận field hoặc record của tenant khác. |
| **Row scope** | Đối tác chỉ được phân công 2 trong 10 đơn. | Chỉ hai đơn đúng điều kiện, không load/đẩy 8 đơn còn lại. |
| **Unauthorized field** | Client yêu cầu payment_details. | Từ chối hoặc xử lý theo contract, tuyệt đối không xuất giá trị. |
| **Schema evolution** | Entity thêm identity_document_ref. | Contract cũ không tự có field mới. |
| **Nhãn stale** | Nội dung/phiên bản đổi sau khi duyệt chia sẻ. | Reauthorize/review theo policy, không tái dùng approval lỗi thời. |
| **Recipient changed** | Đối tác bị thu hồi quyền giữa lúc job chạy. | Kiểm tra lại ở thời điểm phù hợp; không gửi tiếp sai scope. |
| **Cache/event leakage** | Field bị cấm có chuỗi đánh dấu giả. | Không xuất hiện trong cache chia sẻ, message hoặc payload gửi. |
| **Log leakage** | Lỗi serialize với field chứa marker giả. | Log/trace không dump nguyên object hoặc dữ liệu thô. |
| **CSV hidden column** | Workbook giả có cột ẩn, comment và sheet phụ. | Bản xuất đã loại dữ liệu ngoài contract, không chỉ ẩn. |
| **PDF redaction** | PDF test có text layer chứa marker bên dưới hình che. | Không coi bản đã redaction đạt cho đến khi marker không thể trích xuất từ output. |
| **Aggregate small group** | Báo cáo có nhóm chỉ một người. | Disclosure policy chặn/giảm chi tiết hoặc đưa review phù hợp. |
| **Exception expiry** | Phê duyệt phone hết hạn. | Không dùng tiếp quyền chia sẻ field bổ sung. |
| **Direct API bypass** | Gọi endpoint export trực tiếp, bỏ qua UI. | Backend áp cùng row/field/purpose policy. |
| **Transfer outcome** | PDP quyết định block nhưng adapter lỗi. | Báo đúng enforcement outcome; không ghi block thành công khi đã gửi. |
| **Replay** | Event cũ được phát lại sau khi recipient đổi. | Quyền và quy tắc replay được đánh giá; không mở rộng dữ liệu sai scope. |
| **Retention/restore** | Backup giả chứa export đã hết hạn được phục hồi. | Có đối soát và xử lý theo policy hiện hành, không tiếp tục chia sẻ sai. |

### Gherkin minh họa

~~~gherkin
Feature: Field-level sharing for partner delivery

  Scenario: Basic recipient gets only approved fields
    Given an order contains delivery contact and purchase history
    And the carrier is authorized for the shipment
    And the approved contract is basic_delivery_v2
    When the carrier requests its assigned shipment
    Then the service selects only fields allowed by basic_delivery_v2
    And the response contains no phone, payment or purchase history
    And the audit event lists field identifiers without field values

  Scenario: Partner cannot obtain a field outside its purpose
    Given the partner is approved for delivery but not payment processing
    When the partner requests payment_details in a field selection
    Then the service does not return that field
    And the policy decision is recorded with a safe reason code

  Scenario: A recipient change invalidates an earlier approval
    Given an export was approved for a particular carrier
    And the shipment is reassigned to another carrier
    When the original carrier retries the export request
    Then current assignment and recipient policy are re-evaluated
    And the original carrier receives no data outside current authorization

  Scenario: A new entity property must not leak into an old contract
    Given a new sensitive property is added to the source entity
    When the application serializes basic_delivery_v2
    Then the new property is not present in the API or event payload
    And integration tests verify the emitted schema and source projection
~~~

Đây là **tiêu chí kiểm thử dự kiến**, không phải bằng chứng hệ thống thật đã chạy test. Dùng fixture hoàn toàn giả và kiểm tra cả các bước không trực tiếp nhìn thấy trên UI.

## 24. Theo dõi chất lượng chia sẻ theo trường

Một hệ thống có thể có “100% API dùng DTO” nhưng vẫn gửi nhiều cột hơn mục đích, hoặc dùng DTO đúng mà query load toàn bộ hồ sơ rồi ghi vào cache. Cần nhiều chỉ số bổ sung.

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Field-contract coverage** | Phần trăm kênh chia sẻ có field allowlist/owner/purpose được duyệt. | Không coi schema file hiện diện là đã enforcement. |
| **Unexpected-field rate** | Tần suất payload xuất hiện field không có trong contract. | Dùng schema/fixture; không ghi giá trị thật vào metric. |
| **Rows per recipient/response** | Phát hiện export vượt row scope hoặc lượng dữ liệu tăng. | Gắn với mục đích, không mặc định ít record luôn đúng. |
| **Sensitive-field exposure surface** | Bao nhiêu kênh/lớp đang giữ các field nhạy cảm. | Tránh đo bằng cách thu giá trị nhạy cảm mới. |
| **Recipient-purpose mismatch** | Gửi đúng field nhưng sai người nhận hoặc mục đích. | Đòi đối chiếu registry và quyết định policy. |
| **Denied field requests** | Số lần field không được phép bị yêu cầu. | Không suy mọi yêu cầu sai là tấn công; có thể lỗi tích hợp. |
| **Schema-change review lag** | Độ trễ từ lúc thêm field đến cập nhật contract/policy. | Cần tự động ngăn leak trong khoảng chờ. |
| **Enforcement outcome** | Field/row policy có được áp tại điểm chuyển thật không. | Phân biệt allow decision, transfer attempted và delivered. |
| **Downstream retention coverage** | Bên nhận và bản sao có trách nhiệm xử lý vòng đời. | Không tự khẳng định xóa thành công khi chưa có bằng chứng phù hợp. |
| **Review/exception backlog** | Trường hợp chờ phê duyệt và ngoại lệ quá hạn. | Quá tải có thể thúc đẩy đường chia sẻ ngoài kiểm soát. |

### Kết hợp hiệu năng và minimization

Giảm trường thường giảm payload mạng, memory và serialization, nhưng không bảo đảm query luôn nhanh hơn nếu schema, index hay join chưa phù hợp. Theo dõi **SQL thực tế, bytes DB → app, bytes app → recipient, số field, số record, p95 latency và số query**. Không đánh đổi phân quyền, độ chính xác hay dữ liệu cần thiết chỉ để giảm byte.

## 25. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Chia sẻ full entity vì “đối tác có NDA”. | Gửi field ngoài mục đích cho bên nhận. | Purpose-to-field contract và row/field allowlist. |
| Ẩn cột trên UI nhưng backend vẫn trả dữ liệu. | Trình duyệt/client vẫn nhận giá trị. | Giảm ngay ở query/DTO trước khi truyền. |
| Dùng denylist cho export. | Field mới có thể tự lọt qua. | Allowlist theo contract/version, test thay đổi schema. |
| Chỉ lọc field, không lọc record. | Đối tác nhận data của đơn ngoài phân công. | Row-scope authorization ở truy vấn tin cậy. |
| Tin recipient hoặc purpose do client gửi. | Dễ bị giả mạo quyền/ngữ cảnh. | Registry/identity/approval xác minh server-side. |
| Dùng null để biểu diễn mọi field không có quyền. | Schema thừa, dễ hiểu nhầm và phát sinh leak khi refactor. | Contract xác định field omitted và semantics rõ. |
| Masking sau khi đã log/cache nguyên object. | Dữ liệu gốc vẫn bị nhân bản. | Biến đổi hoặc loại ở ranh giới sớm nhất phù hợp. |
| Mã hóa rồi coi gửi đâu cũng hợp lệ. | Người nhận có thể giải mã và dùng sai mục đích. | Kiểm tra mục đích, quyền, scope và khóa giải mã. |
| Cho mọi consumer dùng chung event “full record”. | Dữ liệu đi sang broker/DLQ/data lake ngoài nhu cầu. | Event schema theo purpose và consumer quyền hẹp. |
| Ẩn cột spreadsheet thay vì xóa. | Người nhận có thể hiện lại cột. | Tạo file mới từ allowlist và kiểm tra output. |
| Che PDF bằng hình chữ nhật. | Text layer, metadata hoặc revision còn dữ liệu. | Redaction thực sự, kiểm chứng bản phát hành. |
| Không xem nhóm nhỏ trong báo cáo. | Có thể suy luận cá nhân dù chỉ dùng số đếm. | Đánh giá đầu ra, granularity và aggregate impact. |
| Quên DTO/source query vẫn load đủ mọi trường. | Over-processing ở backend và có thể lộ qua side effect. | Projection đúng tại nguồn, test SQL. |
| Dùng nhãn Confidential như giấy phép gửi đủ mọi field. | Classification không thay purpose/minimization. | Đánh giá trường và record cho từng recipient. |
| Ngoại lệ không có hạn hoặc duyệt. | Quyền thêm field tồn tại vô thời hạn. | Scope, thẩm quyền, hết hạn, audit và rà soát. |
| Cho API client chọn field tùy ý. | Có thể đọc trường trái quyền hoặc injection query. | Field registry/allowlist và query builder tin cậy. |
| Không xem replay, retry và backup. | Dữ liệu cũ tiếp tục lan sau khi quyền đổi. | Data map, invalidation/re-auth, retention/restore. |
| Audit lưu nguyên payload để “chứng minh”. | Tạo kho nhạy cảm thứ cấp. | Metadata field IDs, scope, outcome và quyền riêng. |

## 26. Bài tập thực hành: thiết kế chia sẻ dữ liệu cho nền tảng đặt lịch

### Bối cảnh

Một nền tảng đặt lịch có bảng **appointments** với các trường:

~~~text
appointment_ref, tenant_ref, service_type, location_code,
appointment_time, appointment_status, updated_at,
customer_name, contact_email, contact_phone,
home_address, identity_document_ref, free_text_note,
support_history, payment_reference
~~~

Nền tảng có bốn bên nhận:

1. **Cửa hàng phụ trách lịch:** cần biết dịch vụ, thời gian, điểm hẹn và cách nhận diện lịch theo quy trình.
2. **Nhà cung cấp gửi lời nhắc:** chỉ cần thông tin để gửi qua kênh khách hàng chọn, khi điều kiện xử lý phù hợp.
3. **Nhà phân tích vận hành:** chỉ cần tổng số lượt hẹn theo cơ sở/tuần.
4. **Đối tác xử lý thanh toán:** chỉ cần tham chiếu/thông tin thanh toán đúng use case đã được duyệt, không cần địa chỉ nhà hoặc lịch sử hỗ trợ.

Ứng dụng hiện đang có phương thức **getAppointmentFull(ref)** trả toàn bộ entity. Sau đó các service dùng @JsonIgnore để ẩn một số field. Event **APPOINTMENT_UPDATED** đưa nguyên entity lên topic chung. File Excel gửi cửa hàng có cột identity_document_ref bị ẩn. Endpoint export cho phép client tự gửi mảng fields và tenant_ref. Job analytics load cả bảng appointments, lọc theo tuần trong Java rồi đếm; dữ liệu thử nghiệm dùng bản sao database thật.

### Yêu cầu bài làm

1. Viết **mục đích cụ thể** cho bốn bên nhận; nêu một hoạt động mà mỗi bên **không** được suy ra có quyền.
2. Lập ma trận purpose × recipient × field, sử dụng R/C/D/N và giải thích các trường contact_email, home_address, identity_document_ref, support_history và payment_reference.
3. Với cửa hàng, đề xuất **DTO minimal** cho danh sách lịch và **row scope** theo tenant/location/assignment.
4. Với nhà cung cấp lời nhắc, thiết kế hai schema theo kênh **email hoặc in-app** nếu cần; vì sao không nên luôn gửi cả email lẫn số điện thoại?
5. Viết một SELECT projection từ appointments chỉ lấy field cần cho use case cửa hàng, có điều kiện quyền/tenant tại nguồn.
6. Thiết kế cơ chế kiểm tra **requestedFields** không tin client, kết hợp registry và allowlist đã duyệt.
7. Đề xuất thay event full entity bằng event có **schema riêng theo purpose**; liệt kê rủi ro replay và DLQ.
8. Giải thích vì sao **Excel hidden column** và **@JsonIgnore sau full entity load** chưa đủ giảm dữ liệu ở các ranh giới.
9. Với báo cáo số lượt theo cơ sở/tuần, đề xuất SQL aggregate và cách đánh giá nhóm rất nhỏ.
10. Thiết kế audit event chỉ gồm field IDs, recipient, purpose, row scope, thời điểm, policy version và enforcement outcome.
11. Viết tối thiểu **tám test** về cross-tenant, field ngoài allowlist, schema mới, serializer, file xuất, cache/log, event và retention.
12. Mô tả quy trình khi một field nhạy cảm đã bị gửi nhầm cho bên nhận: xác định phạm vi, chặn đường tiếp, bảo vệ bằng chứng, thông báo/chuyển cấp và xử lý bản sao theo quy trình áp dụng.

### Hướng giải tham khảo

**Cửa hàng** có thể cần mã lịch, loại dịch vụ, cơ sở, thời gian và trạng thái; trường liên hệ chỉ thêm khi nghiệp vụ check-in hoặc liên lạc đòi hỏi và đã được phê duyệt. **Nhà cung cấp nhắc lịch** chỉ cần địa chỉ/kênh liên hệ đã chọn cùng thông tin tối thiểu để gửi thông báo; không cần ảnh giấy tờ, lịch sử hỗ trợ hoặc địa chỉ nhà. **Nhà phân tích** nên nhận số lượt theo cơ sở/tuần, không nhận từng tên hoặc email. **Đối tác thanh toán** cần những field xác định theo contract thanh toán, không phải toàn bộ appointment.

Endpoint export phải xác thực actor và lấy tenant từ context tin cậy, lọc những lịch được phép và chỉ xuất field-set đã được duyệt. Bản Excel chia sẻ phải được **tạo lại với đúng cột**, không để identity_document_ref ở hidden column. Event cần tách thông báo trạng thái với dữ liệu liên hệ; không đẩy full entity vào broker rồi để consumer tự lọc.

### Tiêu chí đánh giá

| Tiêu chí | Biểu hiện đạt |
| --- | --- |
| **Purpose và recipient** | Mô tả đủ cụ thể, có owner và đường kiểm tra điều kiện. |
| **Column + row minimization** | Field allowlist cùng giới hạn tenant, object và thời gian. |
| **Trust boundary** | Không tin fields/tenant/approval do client tự khai. |
| **Technical projection** | Query/DTO/event/file có schema đúng, không load/serialize thừa. |
| **Derived impact** | Thống kê nhóm nhỏ và dữ liệu liên kết được đánh giá. |
| **Audit + lifecycle** | Ghi bằng chứng tối thiểu, retention, xóa/backup và bên nhận có trách nhiệm. |
| **Validation** | Test cả dữ liệu nguồn → app → recipient, không chỉ UI. |

## 27. Checklist triển khai field-level sharing

1. **Purpose đã đủ cụ thể chưa?** Trường nào cần cho nhiệm vụ thật, tại sao?
2. **Recipient có được xác minh không?** Đối tác/actor/tenant/kênh được duyệt từ nguồn tin cậy?
3. **Có owner cho mapping không?** Ai phê duyệt field-set và thay đổi?
4. **Mỗi field có quyết định riêng không?** Allowed/conditional/derived/prohibited và lý do?
5. **Có giới hạn độ chi tiết không?** Cần địa chỉ đầy đủ, mã vùng hay chỉ số tổng?
6. **Row scope đã đúng chưa?** Chỉ record người nhận có quyền theo tenant/assignment/purpose?
7. **Label và policy hiện hành được kiểm tra chưa?** Không tin nhãn stale hoặc request client?
8. **DTO/allowlist có chặn field mới không?** Không dùng full entity, SELECT * hoặc denylist làm mặc định?
9. **Chỉ lấy trường cần từ nguồn chưa?** SQL/JPA projection có được kiểm chứng thật?
10. **Transform có bảo đảm không lộ dữ liệu ẩn?** Masking/redaction, file metadata, text layer và lịch sử đã được xem?
11. **Event và API dùng contract theo purpose không?** Consumer có nhận field họ không cần?
12. **Export/CSV/Excel có loại cột thật không?** Không chỉ giấu cột hoặc sheet?
13. **Có tránh tái nhận diện từ output không?** Kiểm tra linkability, nhóm nhỏ và aggregate impact?
14. **Có policy cho unknown field không?** Không tự cho qua vì “tương thích”?
15. **Ngoại lệ có được giới hạn không?** Thẩm quyền, lý do, recipient, asset/version, field, hàng và hạn?
16. **Audit có tối thiểu không?** Không ghi raw payload, secret hoặc dữ liệu cá nhân không cần?
17. **Bản sao có trong data map không?** Queue, DLQ, cache, export, search, log, test, backup và điểm nhận?
18. **Retention/xóa có kiểm chứng không?** Có trách nhiệm bên nhận và giới hạn rõ về dữ liệu đã sao chép?
19. **Có test end-to-end không?** Cross-tenant, direct API, schema change, event, file, serialization và revoke?
20. **Có review khi mục đích hoặc đối tác đổi không?** Field-set không tồn tại vô hạn sau khi use case kết thúc?

**Field-level sharing biến nguyên tắc minimization thành một hợp đồng dữ liệu có thể kiểm chứng cho từng purpose và recipient.** Thay vì chia sẻ nguyên record rồi hy vọng bên nhận tự bỏ phần thừa, hệ thống phải **lọc đúng hàng, chọn đúng trường, giảm độ chi tiết ở nguồn và thực thi quyền tại điểm chuyển**. Khi liên kết với classification, DLP, masking, audit, retention/xóa và quản trị mọi bản sao, doanh nghiệp có thể chia sẻ thông tin phục vụ công việc mà không mở rộng không cần thiết phạm vi dữ liệu và hậu quả khi xảy ra sự cố.
