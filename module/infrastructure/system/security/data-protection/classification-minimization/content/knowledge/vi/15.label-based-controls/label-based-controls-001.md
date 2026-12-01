# Access policy theo label: Kiểm soát truy cập dựa trên nhãn dữ liệu

> **Chương:** Kiểm soát theo label  
> **Phạm vi:** Thiết kế quyền đọc, ghi, hiển thị, chia sẻ và xuất dữ liệu theo nhãn phân loại, nhóm dữ liệu, mục đích và ngữ cảnh; áp dụng xuyên suốt inventory, masking, retention, xóa và các bản sao tại API, event, log, backup, môi trường thử nghiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **access policy theo label** và phân biệt **nhãn dữ liệu**, **chủ thể truy cập**, **quyết định phân quyền** và **cơ chế thực thi**.
2. Kết hợp **RBAC** (quyền theo vai trò), **ABAC** (quyền theo thuộc tính), quan hệ với đối tượng, môi trường, mục đích xử lý và nhãn nhạy cảm để quyết định quyền tối thiểu.
3. Thiết kế các thao tác **read metadata, read masked, read raw, update, export, share, delete** theo điều kiện riêng, thay vì gộp thành một quyền đọc chung.
4. Xây dựng kiến trúc **PAP/PDP/PEP/PIP**, tránh tin nhãn do client tự gửi và ngăn đường truy cập vòng qua policy.
5. Áp dụng nhãn ở **system, table, row, field, JSON path, file, ảnh/OCR, API response, event, bản dẫn xuất** và các bản sao khác.
6. Xử lý nhãn thiếu, chưa được duyệt, xung đột, lỗi policy engine, dữ liệu nhạy cảm trong tình huống khẩn cấp và thay đổi quyền theo thời gian.
7. Viết pseudo policy-as-code, giả mã đánh giá quyền, hợp đồng API tối thiểu và bộ kiểm thử end-to-end theo nhãn.
8. Chứng minh **phân quyền đúng không thay thế tối thiểu hóa**: dữ liệu không cần thiết vẫn không nên thu thập, nhân bản hoặc giữ quá hạn.

## 1. Access policy theo label là gì?

**Access policy theo label** là tập quy tắc xác định **ai hoặc dịch vụ nào được thực hiện hành động gì đối với tài sản dữ liệu nào, trong điều kiện nào**, dựa một phần vào **nhãn (label) gắn với dữ liệu**.

Ví dụ: một hệ thống đặt hàng gắn nhãn **Confidential** cho số điện thoại người nhận. Dịch vụ điều phối giao hàng có thể cần số liên hệ khi đơn đang được giao; nhân viên hỗ trợ thông thường chỉ cần xem vài ký tự cuối; dịch vụ thống kê chỉ cần mã vùng hoặc số lượng đơn. Tất cả đang làm việc với dữ liệu xuất phát từ cùng một nguồn nhưng **không có cùng nhu cầu nhìn thấy giá trị gốc**.

Một nhãn như **Restricted** tự thân **không phải quyết định cho phép hoặc từ chối**. Nó là **đầu vào** của quy tắc được quản trị, kết hợp với actor, nhiệm vụ, loại dữ liệu, trạng thái bản ghi và nơi nhận.

### 1.1. Các câu hỏi policy phải trả lời

- **Who?** Người hoặc service nào đang truy cập, đã được xác thực từ nguồn đáng tin chưa?
- **What?** Tài sản, trường, bản ghi, file hoặc dữ liệu dẫn xuất nào?
- **Why?** Mục đích xử lý cụ thể đã được duyệt là gì?
- **Which action?** Đọc nguyên bản, xem che, chỉnh sửa, xuất, chia sẻ, xóa hay chỉ biết trạng thái?
- **When/where?** Môi trường, tenant, workflow, phiên làm việc và thời gian hiệu lực nào?
- **Under what obligations?** Cần masking, audit metadata, giới hạn thời gian, phê duyệt hai bước hay điều kiện bổ sung nào?
- **How verified?** Có chứng cứ cho quyết định và hành vi thực tế không?

Policy có thể đưa ra **DENY**, **ALLOW** hoặc một kết quả cần điều kiện; nếu cho phép đọc chỉ bản che, đó không phải quyền đọc raw kèm lời nhắc UI tự che.

## 2. Nhãn dữ liệu và quyền truy cập là những lớp khác nhau

| Khái niệm | Trả lời câu hỏi | Ví dụ | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Data category** | Nội dung dữ liệu thuộc loại nào? | personal.contact.phone; health.measurement | Xem loại dữ liệu như role |
| **Classification level** | Tác động khi dữ liệu lộ/sửa/dùng sai ở mức nào? | Public, Internal, Confidential, Restricted | Coi nhãn cao là lệnh “cấm mọi truy cập” |
| **Purpose** | Vì sao dữ liệu cần xử lý? | giao hàng, kiểm tra tài liệu | Tin nguyên chuỗi purpose do client gửi |
| **Legal/policy basis** | Điều kiện nào cho phép hoặc yêu cầu xử lý? | Tham chiếu hồ sơ đánh giá đã duyệt | Tự suy căn cứ từ classification |
| **Role/subject attributes** | Actor có vai trò và thuộc tính nào? | Nhân viên chăm sóc được giao vụ việc | Role chung được quyền toàn bộ bản ghi |
| **Resource relationship** | Actor có liên hệ hợp lệ với hồ sơ cụ thể không? | Nhân viên được giao đơn hàng | Chỉ kiểm tra role mà bỏ tenant/owner |
| **Action** | Thao tác muốn làm gì? | read_masked, export, update | Gộp read và export thành một quyền |
| **Retention rule** | Khi nào dữ liệu không còn cần được lưu? | Lịch vòng đời hồ sơ đã duyệt | Cho rằng quyền đọc quyết định cả hạn lưu |

Một tài sản có thể đồng thời mang nhãn **health data**, **Restricted** và **purpose = approved_care**. Không có xung đột giữa ba thuộc tính khác chiều này.

Ngược lại, hai hệ thống gắn **Internal** và **Restricted** cho **cùng trường, cùng version, cùng taxonomy** tạo vấn đề cần đối soát nhãn trước khi cấp quyền mới.

### 2.1. Một công thức tư duy

~~~text
ALLOW(actor, action, resource, context)
  chỉ khi:
    identity của actor đáng tin
    AND policy cấp khả năng thực hiện action
    AND quan hệ actor ↔ resource hợp lệ
    AND purpose đã được duyệt cho hoạt động đó
    AND nhãn, loại dữ liệu, mức chi tiết phù hợp policy
    AND tenant, workflow, thời gian, nơi nhận hợp lệ
    AND không có điều kiện chặn/ngoại lệ chưa được giải quyết
~~~

Đây là biểu thức khái niệm; chính sách thực tế còn phải phân biệt cách **trả về bản che**, **audit**, **phê duyệt** và **từ chối khi thiếu thông tin**.

## 3. Nguyên tắc nền tảng

### 3.1. Least privilege và need-to-know

**Least privilege**: actor được cấp ít quyền nhất đủ hoàn thành nhiệm vụ. **Need-to-know**: trong tập dữ liệu được phép, actor chỉ nhìn thấy thông tin thật sự cần cho mục đích đã xác nhận.

Ví dụ bộ phận hỗ trợ đơn hàng có thể cần **trạng thái** và **bốn số cuối điện thoại**, không cần đọc toàn bộ địa chỉ và lịch sử thanh toán. Việc họ thuộc công ty hoặc đã xác thực không thay thế đánh giá theo từng bản ghi.

### 3.2. Least data và purpose limitation

Nếu service chỉ cần cờ **isVerified**, tốt hơn là chuyển cờ cùng mã tham chiếu thích hợp thay vì chuyển ảnh giấy tờ rồi yêu cầu service tự che. **Không thu thập hoặc không truyền trường không cần** ưu tiên hơn mọi cách bảo vệ dữ liệu thừa.

Một nhãn Restricted không tạo căn cứ mới cho một pipeline analytics hay huấn luyện mô hình. Mỗi mục đích mới phải được đánh giá riêng.

### 3.3. Defense in depth

- Quyền ở **API** không thay thế quyền database hoặc object storage.
- Một UI mask giá trị chưa bảo đảm response của API không chứa raw value.
- Mã hóa ở disk và TLS chưa ngăn service đã giải mã ghi raw body vào log.
- RLS ở database chưa kiểm soát file CSV/export hay consumer của event.
- Catalog gắn nhãn chính xác chưa chứng minh đường runtime đã tuân thủ.

Cần xây **nhiều điểm thực thi phối hợp** và kiểm thử lối đi vòng.

### 3.4. Deny-by-default nhưng có phương án cho tác vụ thiết yếu

Với đường xuất dữ liệu nhạy cảm chưa được duyệt, không nên mặc định mở quyền. Song **đóng mọi truy cập vô điều kiện** trong hệ thống an toàn quan trọng cũng có thể gây hại nếu thông tin đang cần cho nhiệm vụ khẩn cấp.

Vì vậy, policy cần **quy trình khẩn cấp, đường dự phòng, quyền có thời hạn và giám sát** được thiết kế, phê duyệt và kiểm thử trước khi sự cố xảy ra.

## 4. RBAC, ABAC, ReBAC và label-based access

Các mô hình có thể kết hợp với nhau:

| Mô hình | Quyết định dựa trên | Ưu điểm | Điểm thiếu nếu đứng một mình |
| --- | --- | --- | --- |
| **RBAC** | Role được cấp cho actor | Dễ tổ chức chức năng, kiểm soát công việc | Role thường rộng, chưa xét hồ sơ/tenant/mục đích |
| **ABAC** | Thuộc tính actor, resource, action, môi trường | Linh hoạt theo nhãn, trạng thái, thời gian | Cần dữ liệu thuộc tính đáng tin và policy quản trị tốt |
| **ReBAC** | Quan hệ giữa actor và đối tượng | Phù hợp hồ sơ được giao, sở hữu tài nguyên | Cần xác minh quan hệ và thu hồi kịp thời |
| **Label-based rules** | Nhãn nhạy cảm, category, purpose và đặc tính dữ liệu | Ràng buộc quyền với độ nhạy cảm/nội dung | Nhãn có thể sai, trễ, không đủ ngữ cảnh |
| **Contextual authorization** | Workflow, phiên, thời hạn, người nhận, loại thao tác | Hạn chế quyền đúng lúc cần | Phụ thuộc trạng thái chính xác, tránh TOCTOU |

Một thiết kế phổ biến: **RBAC xác định nhóm thao tác actor có thể yêu cầu**, **ReBAC xác định actor được thao tác trên bản ghi nào**, **ABAC dùng label và purpose để quyết định mức dữ liệu có thể xem**, và enforcement ở API/DB/object storage đảm bảo quyết định có hiệu lực.

### 4.1. Không đồng nhất label của actor với label của dữ liệu

Trong một số mô hình access control theo mức phân loại, chủ thể có **clearance** và tài sản có **classification**. Nhưng một người có clearance tương đương mức Restricted **không có nghĩa** được xem mọi dữ liệu Restricted: vẫn phải xét **nhiệm vụ, mục đích, quan hệ và điều kiện xử lý**.

Tương tự, **Public** theo taxonomy chỉ nói mức công bố của nội dung; một API vẫn có thể yêu cầu xác thực để tránh lạm dụng hoặc để tuân thủ giới hạn nghiệp vụ.

## 5. Các thuộc tính đầu vào của policy

Để quyết định có thể kiểm tra, mô hình request cần tách nhóm thuộc tính rõ ràng.

| Nhóm | Thuộc tính tiêu biểu | Nguồn tin cậy |
| --- | --- | --- |
| **Subject (chủ thể)** | actor ID, role, đơn vị, trạng thái phiên, service identity | Identity provider, service auth, hệ thống giao nhiệm vụ |
| **Resource (tài nguyên)** | asset ID, record ID, tenant ID, classification, data categories, version | Catalog, database, metadata service có kiểm soát |
| **Action** | read_metadata, read_masked, read_raw, update, export, share, delete | Endpoint/workflow phía server xác định |
| **Purpose** | mục đích và trạng thái phê duyệt | Purpose registry và tác vụ đã xác nhận |
| **Relationship** | người sở hữu, được giao xử lý, tham gia ca/vụ việc | Hệ thống nghiệp vụ đáng tin |
| **Environment/context** | production/test, tenant, time, case status, yêu cầu khẩn cấp | Hạ tầng và nguồn trạng thái được kiểm soát |
| **Recipient** | consumer ID, vùng lưu, partner, transfer contract | Registry người nhận và service identity |
| **Policy metadata** | policy version, taxonomy version, hiệu lực, ngoại lệ | Registry có kiểm soát thay đổi |

**Không tin các header do client tự khai** như role, clearance, classification, approved purpose hoặc emergency override. Client có thể gửi **yêu cầu**, còn server phải đối chiếu với dữ liệu và quyền từ nguồn đáng tin.

### 5.1. Định danh tài sản có ngữ cảnh

Trường **email** trong production khác field **email** của dữ liệu giả test. Một cột source khác bản copy trong event hoặc export dù xuất phát từ cùng dữ liệu.

Mô hình định danh minh họa:

~~~text
environment / tenant-scope / system / object / field-path / version

prod / tenant-A / commerce / orders / recipient_phone / schema-v4
prod / tenant-A / broker / OrderCreated / recipientPhone / event-v2
test / sandbox / commerce / orders / recipient_phone / fixture-v1
~~~

Asset ID chỉ là tham chiếu metadata. Phải kiểm tra bản sao có còn dữ liệu thật không; **đổi tên thành test** không tự hạ độ nhạy cảm.

## 6. Kiến trúc PAP, PDP, PEP và PIP

Để tránh logic phân quyền rải rác, có thể dùng kiến trúc policy-based access control.

- **PAP (Policy Administration Point):** nơi chính sách được soạn, phê duyệt, phiên bản hóa và công bố.
- **PDP (Policy Decision Point):** bộ phận đánh giá một yêu cầu và trả quyết định dựa trên policy và thuộc tính.
- **PIP (Policy Information Point):** nguồn cung cấp thông tin đáng tin như role, label, quan hệ và purpose.
- **PEP (Policy Enforcement Point):** điểm **thực thi** quyết định, ví dụ API gateway, service method, query adapter, export worker hoặc object access layer.
- **Audit/monitoring:** ghi metadata quyết định và kiểm tra enforcement thực tế.

~~~mermaid
flowchart TD
    A[Actor / Service gọi API] --> B[PEP: xác thực và kiểm tra thao tác]
    B --> C[PDP: đánh giá policy]
    D[PAP: policy/version đã phê duyệt] --> C
    E[PIP: label, role, purpose, relationship] --> C
    C --> F{Decision}
    F -->|DENY| G[Không trả dữ liệu, audit tối thiểu]
    F -->|ALLOW có obligations| H[PEP lọc row/field, mask, giới hạn export]
    H --> I[Resource / DB / object store]
    I --> J[Response đúng contract và quyền]
    J --> K[Consumer được phép]
~~~

**Quan trọng:** PDP có thể trả **ALLOW + obligations** như **mask số điện thoại**, **chỉ được 50 bản ghi**, **cấm download**, **phải audit**. PEP phải hiểu và thực hiện đầy đủ các nghĩa vụ đó; nếu PEP bỏ qua nghĩa vụ mask, chỉ trả boolean ALLOW là không đủ.

### 6.1. Đường nào cần PEP?

Không chỉ endpoint đọc. Kiểm tra cả:

- API đồng bộ và GraphQL;
- truy vấn database và truy cập object/file;
- export CSV/PDF và job báo cáo;
- event producer, consumer và replay;
- worker xử lý nền, cron, data warehouse;
- admin console và công cụ hỗ trợ;
- debug/observability, log, APM;
- trình tạo bản sao test và khôi phục backup.

Nếu chỉ gateway có policy nhưng một batch job đọc database trực tiếp bằng tài khoản đặc quyền, hệ thống vẫn có đường vòng.

## 7. Ma trận kiểm soát theo classification level

Ví dụ một taxonomy nội bộ:

~~~text
Public < Internal < Confidential < Restricted
~~~

Đây chỉ là **ví dụ**, không phải thứ tự hay định nghĩa bắt buộc cho mọi tổ chức. Một số hệ thống có nhiều cấp hoặc các nhãn không thể so sánh. Các yêu cầu dưới đây phải được điều chỉnh theo nghiệp vụ, rủi ro và quy định áp dụng.

| Level | Đọc/hiển thị | Export/chia sẻ | Kiểm soát bổ sung |
| --- | --- | --- | --- |
| **Public** | Có thể cho nhiều người xem nếu đã được công bố | Theo quyền và mục đích công bố | Bảo vệ toàn vẹn, giới hạn lạm dụng nếu cần |
| **Internal** | Actor/service có nhiệm vụ nội bộ | Kiểm tra nơi nhận và phạm vi | Xác thực, logging metadata, quản lý người dùng |
| **Confidential** | Need-to-know, lọc bản ghi và field | Hạn chế export; mask theo vai trò | Quyền chi tiết, bảo vệ truyền/lưu, audit, retention rõ |
| **Restricted** | Quyền nghiêm ngặt theo nhiệm vụ/case, có thể cần phê duyệt bổ sung | Không mở rộng người nhận không có review | Kiểm soát giá trị gốc, truy cập tạm, giảm bản sao, kiểm chứng định kỳ |

**Category vẫn có vai trò độc lập.** Một dữ liệu thuộc nhóm sức khỏe, định danh hay bí mật có đặc quyền có thể chịu yêu cầu xử lý riêng dù tên level nội bộ khác. Không dựa mỗi mức nhạy cảm để kết luận hợp pháp, đúng mục đích hoặc đủ dữ liệu.

### 7.1. Tác động của nhãn theo loại hành động

Một user có quyền xem **masked address** chưa chắc có quyền **export raw address**. Dùng ma trận action:

| Action | Mô tả | Điều kiện điển hình |
| --- | --- | --- |
| **read_metadata** | Xem trạng thái, loại hồ sơ, ngày xử lý | Quyền trên đúng tài nguyên, không lộ nội dung thô |
| **read_masked** | Xem phiên bản đã che | Workflow và role hợp lệ; mask tại server |
| **read_raw** | Xem giá trị gốc | Need-to-know, relationship, mục đích, thời hạn |
| **update** | Sửa giá trị/nhãn | Quyền ghi và kiểm soát tính toàn vẹn, lịch sử thay đổi |
| **bulk_read** | Đọc nhiều record | Giới hạn phạm vi, số lượng và audit; riêng với single-read |
| **export** | Tạo file hoặc output có thể lưu lâu | Người nhận, mục đích, format, phê duyệt, lifecycle file |
| **share_external** | Chuyển ra bên ngoài | Điều kiện pháp lý/chia sẻ, bên nhận và data contract |
| **delete** | Xóa/hạn chế/xử lý vòng đời | Owner, retention, nghĩa vụ và ngoại lệ; không phải quyền read |
| **change_label** | Đổi classification hoặc scope | Thẩm quyền governance, evidence, version |

## 8. Chính sách cấp field và cấp record

Hai tài khoản cùng role **support** có thể chỉ được xem đơn **được giao** trong tenant tương ứng. Trong đơn đó, họ có thể chỉ cần số liên lạc đã che.

### 8.1. Row-level authorization

Kiểm tra xem actor có được xem **bản ghi cụ thể** dựa trên tenant, owner, nhóm được giao hoặc quan hệ nghiệp vụ. Không cho phép user thay **orderId** trên URL để xem hồ sơ người khác.

Một câu truy vấn được ràng buộc đúng logic nghiệp vụ có thể:

~~~sql
-- Minh họa: principal và tenant lấy từ server-side identity,
-- không nhận trực tiếp từ dữ liệu tự khai của client.
SELECT order_ref, status, delivery_window
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND order_ref = :requested_order_ref
  AND EXISTS (
    SELECT 1
    FROM order_assignments a
    WHERE a.order_ref = orders.order_ref
      AND a.actor_id = :trusted_actor_id
      AND a.active = TRUE
  );
~~~

Query ví dụ cần điều chỉnh theo schema. **Phải kiểm tra quyền ngay cả khi ID bản ghi khó đoán**, vì tính bí mật của ID không phải là authorization.

### 8.2. Field-level authorization

Một bảng có thể có những cột với nhãn khác nhau. Nếu API SELECT * và serialize nguyên entity, quyền ở cấp bảng có thể tiết lộ field không cần thiết.

Ví dụ hai output khác nhau:

~~~json
{
  "orderRef": "ORDER-DEMO-104",
  "status": "IN_DELIVERY",
  "recipientPhoneMasked": "******1234"
}
~~~

~~~json
{
  "orderRef": "ORDER-DEMO-104",
  "status": "IN_DELIVERY",
  "recipientPhone": "DEMO-PHONE-ONLY",
  "accessContext": "ACTIVE_DELIVERY_ASSIGNMENT"
}
~~~

Bản thứ hai chỉ dành cho workflow thực sự cần raw contact, sau khi server đã xác minh actor và quan hệ. Các giá trị đều giả. **Không nên gửi số thật rồi chỉ dùng CSS để che**: trình duyệt đã nhận dữ liệu gốc.

### 8.3. Row-level và field-level phải kết hợp

**Có quyền với record** không có nghĩa được đọc mọi field. **Có quyền đọc loại field** không có nghĩa được đọc mọi record. Điều kiện phải giao nhau ở điểm truy vấn/response, hoặc qua các PEP tương ứng được kiểm chứng.

## 9. Purpose-aware access: Kiểm soát theo mục đích

Mục đích là một điều kiện của quyết định, không phải chỉ là chuỗi trang trí trong metadata.

Ví dụ cùng số điện thoại:

| Purpose | Actor/consumer | Dạng dữ liệu có thể đủ | Giới hạn |
| --- | --- | --- | --- |
| Giao hàng | Đội giao hàng đang phụ trách | Số liên hệ nếu tác vụ thực sự cần | Chỉ đơn được giao, trong thời gian nhiệm vụ |
| Xem trạng thái hỗ trợ | Support được phân công | Số che một phần + trạng thái | Không xuất full phone nếu không cần |
| Thống kê vận hành | Analytics đã được duyệt | Số lượng theo mã vùng hoặc kỳ | Không nhận full contact |
| Chẩn đoán lỗi | SRE/support kỹ thuật | Correlation ID và mã lỗi | Không ghi raw body vào logger |
| Kiểm thử | QA | Dữ liệu giả định dạng tương đương | Không copy production không có đánh giá |
| Marketing | Service chiến dịch | Cần đánh giá mục đích/điều kiện xử lý riêng | Không tự hợp thức hóa từ purpose giao hàng |

**Một field có thể hợp lệ cho nhiều purpose**, nhưng từng đường phải được xác minh độc lập và có retention riêng. Người dùng tự gửi header **purpose=delivery** không tạo quyền; server đối chiếu purpose từ workflow thực tế.

### 9.1. Khi mục đích kết thúc

Khi đơn giao xong hoặc nhân viên không còn được giao vụ việc, policy phải xem xét **thu hồi quyền raw**, ngừng chia sẻ, invalidate cache và giới hạn lưu dữ liệu. Một bản ghi có thể tiếp tục phải giữ vì nghĩa vụ hợp lệ, nhưng **quyền đọc để giao hàng** đã hết.

## 10. Mô hình quyết định và obligations

Một thiết kế tốt không chỉ trả **true/false**. Có thể dùng các loại quyết định:

| Decision | Ý nghĩa | Cách PEP xử lý |
| --- | --- | --- |
| **DENY** | Thao tác không được phép | Không đọc/trả giá trị, audit nếu cần |
| **ALLOW** | Được phép theo policy xác định | Chỉ trả các field đúng hợp đồng |
| **ALLOW_WITH_OBLIGATIONS** | Được phép sau khi áp nghĩa vụ | Masking, field allowlist, row cap, audit, TTL |
| **REVIEW_REQUIRED** | Chưa đủ bằng chứng/quyền cho thao tác | Chưa xuất dữ liệu; chuyển quy trình được duyệt |
| **INDETERMINATE** | Không thể quyết định do thiếu thuộc tính/lỗi | Hành vi tạm theo policy rủi ro, không mặc định mở |

Cách mã hóa trạng thái có thể khác từng engine, nhưng **thao tác có rủi ro không nên được tự mở** khi PDP/PIP thiếu nhãn hoặc không có bằng chứng quyền. Nếu chức năng an toàn thiết yếu bị ảnh hưởng, cần đường xử lý dự phòng đã được duyệt, không phải client tự bật quyền khẩn cấp.

### 10.1. Mẫu response của PDP

~~~json
{
  "decision": "ALLOW_WITH_OBLIGATIONS",
  "policyRef": "customer-data-access-v3",
  "resourceRef": "ORDER-DEMO-104",
  "action": "read_masked",
  "allowedFields": [
    "orderRef",
    "status",
    "recipientPhoneMasked"
  ],
  "obligations": [
    "SERVER_SIDE_MASKING",
    "AUDIT_METADATA_ONLY"
  ],
  "expiresWithWorkflow": true
}
~~~

Ví dụ chỉ mang metadata quyết định. PEP phải **kiểm tra và lọc output từ server**; không dựa vào client tự thực hiện nghĩa vụ.

## 11. Pseudo policy-as-code theo label

Dưới đây là YAML minh họa ý tưởng. **Không phải cú pháp chạy trực tiếp của một engine**, không tự định nghĩa các yêu cầu pháp lý hoặc retention.

~~~yaml
policy_id: customer_delivery_data_access
version: 3
taxonomy_ref: company-classification-v2
resources:
  category: personal.contact
  sensitivity_levels: [internal, confidential, restricted]
subjects:
  identity_source: trusted_identity_provider
  assignment_source: trusted_order_workflow
decisions:
  - action: read_metadata
    require:
      - authenticated
      - same_tenant
      - assigned_or_owner
    fields: [order_ref, status, delivery_window]
  - action: read_masked
    require:
      - authenticated
      - same_tenant
      - assigned_support_task
    fields: [order_ref, status, recipient_phone_masked]
    obligations: [mask_at_server, audit_metadata]
  - action: read_raw
    require:
      - authenticated
      - same_tenant
      - active_delivery_assignment
      - approved_delivery_purpose
      - classification_rule_allows_raw
    fields: [order_ref, recipient_phone]
    obligations: [audit_metadata, limit_to_current_task]
  - action: export
    require:
      - explicit_export_permission
      - approved_recipient
      - approved_purpose
      - field_allowlist
      - export_lifecycle_policy
    obligations: [audit_export, control_download]
  - action: read_raw_for_analytics
    effect: deny
  - action: copy_to_test
    effect: deny_by_default
defaults:
  unknown_label: review_required
  unauthenticated_actor: deny
  unapproved_recipient_expansion: deny
  missing_purpose: deny_new_processing
governance:
  label_change_requires_approval: true
  retain_decision_provenance: true
~~~

### 11.1. Giải thích các khối

- **taxonomy_ref** cho biết chính xác phiên bản các mức nhạy cảm; không so **Restricted** ở nguồn với **Sensitive** ở đích nếu mapping chưa được duyệt.
- **identity_source** và **assignment_source** chỉ tới nơi tin cậy, tránh tin header do browser tự đặt.
- **read_masked** và **read_raw** dùng các điều kiện khác nhau, không cần cấp raw cho mọi người hỗ trợ.
- **export** là hành động riêng, cần kiểm tra bên nhận và vòng đời file, không kế thừa trực tiếp từ read.
- **unknown_label** được chuyển review để tránh coi dữ liệu chưa xác định là Public.
- **read_raw_for_analytics** bị chặn trong policy mẫu, không nói mọi phân tích đều bất hợp pháp; dữ liệu dẫn xuất/tổng hợp có thể có policy riêng.
- **copy_to_test** bị hạn chế mặc định; ưu tiên dữ liệu tổng hợp hoặc giả lập có đặc điểm đủ dùng.

## 12. Giả mã đánh giá quyền và áp nghĩa vụ

~~~text
function handleRead(actorToken, resourceRef, action, requestContext):
    actor = verifyIdentityAndSession(actorToken)
    if actor is invalid:
        return DENY

    resource = resolveAssetAndRecord(resourceRef)
    if resource is missing:
        return NOT_FOUND_OR_DENY_WITHOUT_LEAKING_EXISTENCE

    labels = loadApprovedLabels(resource.assetId, resource.version)
    relation = loadTrustedAssignment(actor, resource.recordId)
    purpose = resolveApprovedPurposeFromWorkflow(actor, resource, action)

    decision = policyEngine.evaluate({
        subject: actor,
        resource: resource.metadata + labels,
        action: action,
        relation: relation,
        purpose: purpose,
        context: trustedServerContext()
    })

    if decision is DENY or REVIEW_REQUIRED or INDETERMINATE:
        auditMinimalDecision(actor, resourceRef, action, decision)
        return safeRejection()

    # Không lấy toàn bộ entity trước khi cần.
    selectedFields = intersection(
        decision.allowedFields,
        apiContractFor(action),
        fieldsNecessaryFor(purpose)
    )

    data = repository.readAuthorizedFields(resource, selectedFields, actor)
    if decision requires SERVER_SIDE_MASKING:
        data = applyApprovedMasking(data)

    enforceObligations(decision, actor, resource, data)
    auditMinimalDecision(actor, resourceRef, action, decision)
    return data

# Ví dụ thiết kế, không phải chương trình hoàn chỉnh.
# Phải xử lý race condition, ủy quyền ở query, kiểm soát export và lỗi.
~~~

**Điểm quan trọng:** cần phòng tránh **TOCTOU** (time-of-check to time-of-use). Nếu nhân viên bị thu hồi assignment giữa lúc PDP cho phép và lúc truy vấn dữ liệu, PEP có thể cần đánh giá lại hoặc dùng ràng buộc/chính sách nhất quán tại thời điểm truy cập. Kiểm soát thực tế phụ thuộc nền tảng.

## 13. Sử dụng label trong database và ORM

### 13.1. Không dùng SELECT * theo thói quen

Dù có policy, truy vấn lấy nguyên entity rồi lọc ở tầng UI làm tăng nguy cơ dữ liệu thô xuất hiện trong bộ nhớ, serializer, debugger, log và lỗi. **Projection và authorization ở tầng dữ liệu** giúp giảm phạm vi.

Nếu database hỗ trợ **row-level security (RLS)**, có thể dùng để hỗ trợ cô lập tenant/bản ghi. Tuy nhiên, chính sách field-level, dữ liệu từ view, truy vấn bằng tài khoản đặc quyền và những đường ngoài database vẫn cần kiểm soát.

### 13.2. Tách quyền đọc và quyền sửa

Một nhân viên có quyền **read_raw** không mặc nhiên được phép **update** thông tin sức khỏe hay người được ủy quyền. Quyền sửa có thể cần nguồn xác thực, workflow, kiểm tra tính toàn vẹn, version và audit.

Hành động **change_label** cũng là thao tác quản trị có tác động bảo mật. Không cho một ứng dụng thông thường tự đổi **Restricted → Public** để được export.

### 13.3. Tránh tin vào nhãn cache lỗi thời

Nhãn trong catalog có thể cập nhật sau khi thay đổi schema, incident hoặc review. Nếu PEP cache decision hoặc label quá lâu, quyền cũ vẫn có hiệu lực. Cần chính sách TTL, version, invalidation và cơ chế thu hồi khi có thay đổi quan trọng.

## 14. API và GraphQL: Ngăn lộ trường ngoài hợp đồng

Một endpoint không nên chỉ kiểm tra **role=SUPPORT** rồi trả nguyên **CustomerEntity**. Để kiểm soát nhãn ở field:

1. Xác minh actor và quyền đối với đúng **customer/order/tenant**.
2. Xác định purpose từ nghiệp vụ đang hoạt động.
3. Đọc nhãn đã được duyệt hoặc xử lý trạng thái chưa rõ.
4. Chọn **DTO/projection riêng** theo hành động.
5. Áp masking tại server và kiểm soát **serialization**.
6. Kiểm tra cả trường lồng nhau, file attachment, error body và pagination.
7. Audit metadata mà không ghi full response.

Với GraphQL, kiểm tra quyền theo field resolver và quan hệ đối tượng; không vì query chỉ định field mà mặc nhiên được phép trả field đó. Cần xem cả nested query, batching, introspection khi thích hợp, và cách kiểm soát tổng lượng dữ liệu được truy vấn.

### 14.1. Không lộ sự tồn tại của hồ sơ

Một số endpoint nhạy cảm phải tránh phân biệt rõ **“ID tồn tại nhưng bạn không có quyền”** với **“ID không tồn tại”** nếu sự khác biệt làm lộ thông tin cá nhân. Hành vi trả lỗi phải được thiết kế theo rủi ro, đồng thời duy trì khả năng chẩn đoán có kiểm soát trong log metadata.

## 15. Event, queue, stream và service-to-service

Event là **bản sao có người nhận và vòng đời riêng**. Khi producer tạo event, chỉ nên chứa trường cần cho subscriber đã được đánh giá, không serialize nguyên record vì tiện tái sử dụng.

~~~mermaid
flowchart LR
    A[(Orders DB: labels)] --> B[Order Service]
    B --> C[PEP: chọn field theo consumer]
    C --> D[Shipping Event]
    C --> E[Analytics Event]
    D --> F[Shipping consumer được phép]
    E --> G[Analytics chỉ dùng dữ liệu tổng hợp]
    B --> H[Log metadata tối thiểu]
~~~

Ví dụ event đồng bộ trạng thái:

~~~json
{
  "eventType": "OrderStatusChanged",
  "orderRef": "ORDER-DEMO-104",
  "status": "DISPATCHED",
  "occurredAt": "2026-01-15T10:00:00Z"
}
~~~

Chỉ service thực sự cần liên hệ người nhận mới nên có đường lấy số điện thoại dưới quyền và mục đích cụ thể. Consumer analytics không nhận raw phone chỉ vì nó được đăng ký topic.

### 15.1. Xem xét các bản sao bất đồng bộ

- Retry/DLQ có thể giữ payload lâu hơn topic chính.
- Replay có thể dùng event sinh trước khi label/policy đổi.
- Consumer có thể lưu dữ liệu vào kho riêng hoặc thêm log.
- Message headers và tracing baggage có thể chứa định danh.
- Một service account có thể có quyền quá rộng so với mục đích của một worker.

Khi thay policy, cần đánh giá **dữ liệu lịch sử** trong queue, consumer store và file export. Không thể coi việc cập nhật catalog là xóa hết các bản sao đã được phát.

## 16. Export, download và chia sẻ ngoài tổ chức

**Export** là hành động rủi ro riêng: nó tạo file khó thu hồi, có thể bị sao chép, gửi email hoặc lưu ngoài hệ thống.

Một policy cho export cần làm rõ:

| Yếu tố | Câu hỏi |
| --- | --- |
| **Actor** | Có quyền xuất trong phạm vi vụ việc/tenant không? |
| **Purpose** | Tại sao phải xuất, có thể chỉ tạo báo cáo tổng hợp không? |
| **Allowed fields** | Những trường, bản ghi, khoảng thời gian nào cần? |
| **Recipient** | Ai nhận, vai trò và điều kiện sử dụng tiếp? |
| **Format** | CSV/PDF/object có dữ liệu ẩn, metadata, text layer không? |
| **Protection** | Quyền tải, thời gian sống, kênh truyền, biện pháp mã hóa phù hợp |
| **Retention** | File tạm, object version, mail attachment và bản sao đối tác xử lý ra sao? |
| **Audit** | Ghi bằng chứng nào mà không tạo thêm raw copy? |

Một người có **read_masked** không nên bấm “Export all” để lấy raw values. Tương tự, một file ảnh đã che bằng lớp phủ CSS chưa chắc đã được redact thật. Với PDF/ảnh, phải kiểm chứng pixel, text layer, thumbnail và metadata của **bản được phát hành**.

## 17. Masking, tokenization, encryption và nhãn

Các kỹ thuật này giải quyết những vấn đề khác nhau:

| Kỹ thuật | Mục tiêu | Không đồng nghĩa |
| --- | --- | --- |
| **Field filtering** | Không đưa trường vào output | Không xóa trường khỏi nguồn hoặc bản sao khác |
| **Display masking** | Giới hạn giá trị hiển thị | Không bảo vệ nếu client đã nhận raw |
| **Server-side redaction** | Loại giá trị khỏi output được cấp | Không tự xóa dữ liệu gốc |
| **Tokenization** | Thay giá trị bằng token có kiểm soát mapping | Không luôn tạo dữ liệu ẩn danh |
| **Hashing** | Biểu diễn một chiều cho tình huống phù hợp | Có thể bị dò với miền giá trị nhỏ |
| **Encryption** | Bảo vệ dữ liệu trong lưu trữ/truyền theo thiết kế | Service có quyền giải mã vẫn có thể lộ dữ liệu |
| **Aggregation** | Chuyển sang chỉ số nhóm | Nhóm nhỏ hoặc dữ liệu bên ngoài vẫn có thể suy luận |
| **Deletion** | Kết thúc vòng đời bản sao không cần | Không tự xóa backup bất biến ngay lập tức |

**Access policy** nên quyết định actor nhận **loại đầu ra nào**, không yêu cầu một actor không có quyền raw tự thực hiện masking ở phía client.

### 17.1. Quyền xem raw value như một capability

Có thể cấp một capability ngắn hạn để xem giá trị nhạy cảm trong đúng vụ việc, giới hạn tài sản và audit. Nhưng capability vẫn phải ràng buộc actor, action, record, purpose và thời hạn; không dùng URL cố định hoặc token truyền giữa nhân viên như quyền truy cập vĩnh viễn.

## 18. Nhãn thiếu, chưa được duyệt hoặc xung đột

Trong thực tế nhãn có thể:

- **Missing:** asset chưa được gắn label;
- **Proposed:** scanner chỉ đề xuất, owner chưa xác nhận;
- **Conflicting:** hai nguồn gắn Internal và Restricted cùng phạm vi;
- **Stale:** bản copy mang taxonomy/model version cũ;
- **Unmapped:** tên nhãn ở hệ khác chưa được ánh xạ;
- **Coverage gap:** scanner chưa đọc được file hoặc không hỗ trợ định dạng.

Những trạng thái này không nên tự biến thành Public.

| Trạng thái | Phản ứng policy tham khảo |
| --- | --- |
| Nhãn đã duyệt, đầy đủ | Đánh giá theo policy hiện hành |
| Nhãn đề xuất chưa duyệt | Bảo vệ tạm theo rủi ro; review nếu thao tác nhạy cảm |
| Có hai classification khác mức nhưng so sánh được | Không tự hạ; có thể áp mức bảo vệ chặt hơn trong lúc xác minh |
| Category/purpose xung đột | Chuyển review đúng chiều; không “chọn mức cao nhất” |
| Taxonomy không mapping | Không suy thành mức thấp, ghi finding |
| Scan không bao phủ | Ghi coverage gap, không kết luận an toàn |
| PDP/PIP lỗi | Hành vi tạm đã định nghĩa theo rủi ro và tính thiết yếu |
| Policy version lỗi thời | Từ chối đường mở quyền mới/đánh giá lại trước khi dùng |

### 18.1. Conflict về recipient và retention

Không hợp nhất **allowlist người nhận** bằng union nếu hai policy mâu thuẫn: có thể tạo quyền mới chưa duyệt. Không dùng **max(retention)** hoặc **min(retention)** để giải xung đột giữ/xóa một cách cơ học; cần xem từng loại hồ sơ, bản sao, nghĩa vụ và mốc tính hạn.

Phân biệt **approved label**, **effective protection tạm thời** và **finding đang review**. Không ghi đè mất provenance chỉ để làm dashboard hết cảnh báo.

## 19. Thu hồi quyền, cache và TOCTOU

Quyền truy cập có thể thay đổi trong khi một workflow vẫn hoạt động:

- Nhân viên chuyển bộ phận hoặc không còn được giao vụ việc.
- Một người dùng rút quyền chia sẻ đã cấp theo điều kiện áp dụng.
- Nhãn một trường được nâng từ Confidential lên Restricted.
- Mục đích hoặc trạng thái đơn hàng kết thúc.
- Một client giữ token/URL ký còn hiệu lực.
- Consumer dùng dữ liệu trong cache hoặc file export đã tải.

Vì vậy cần:

1. Cấu hình thời gian hiệu lực và invalidation phù hợp của decision cache.
2. Phiên bản hóa policy và nhãn; tránh quyết định từ snapshot quá cũ.
3. Kiểm soát quyền tại lúc đọc/ghi thực tế, không chỉ lúc tạo URL.
4. Với export lớn hoặc job dài, đánh giá quyền và phạm vi trước khi phát hành; xem xét xử lý thay đổi quyền giữa job.
5. Giới hạn URL ký, token capability và phạm vi tải; quản lý lộ URL trong log.
6. Đối soát và xử lý các bản copy không thể thu hồi lập tức.
7. Kiểm thử **race condition**, thay nhãn giữa hai request và replay event cũ.

### 19.1. Vấn đề consistency

Policy engine, catalog, database và consumer có thể cập nhật ở các thời điểm khác nhau. Không được khẳng định **nhãn đã đổi** đồng nghĩa mọi PEP đã tải policy mới. Cần giám sát version được áp dụng tại từng PEP và theo dõi độ trễ thực thi.

## 20. Access policy cho backup, log, test và bản sao

### 20.1. Log và quan sát hệ thống

Log/trace phục vụ chẩn đoán không tự cần giá trị raw. Một log audit ít dữ liệu hơn:

~~~json
{
  "event": "customer_data.access.denied",
  "actorRole": "support",
  "resourceRef": "ORDER-DEMO-104",
  "action": "read_raw",
  "policyRef": "customer-data-access-v3",
  "reasonCode": "NO_ACTIVE_ASSIGNMENT",
  "correlationId": "CORR-DEMO-010"
}
~~~

Ngay cả mã tham chiếu có thể liên kết tới cá nhân; audit có quyền và retention riêng. Không đưa full request/response, token hoặc địa chỉ vào logger vì “đã có quyền nội bộ”. Kiểm tra gateway, APM, exception tracker, metrics labels và DLQ.

### 20.2. Backup và restore

Backup chứa dữ liệu có nhãn nhạy cảm không nên trở thành kho ai có quyền vận hành cũng được xem nội dung. Cần bảo vệ truy cập, khóa, vòng đời và quy trình restore. Khi phục hồi từ bản cũ, **label/policy và trạng thái xóa/hạn chế xử lý** có thể đã đổi; hệ thống phải đánh giá lại trước khi phục vụ dữ liệu ra ngoài.

### 20.3. Dev, staging và test

Nhãn **test_only** không làm dữ liệu production trở nên giả. Ưu tiên synthetic fixtures; nếu một trường hợp đặc biệt phải dùng dữ liệu thật, cần đánh giá mục đích, người duyệt, giảm thông tin, quyền, thời gian sống, log và các artifact CI. Quyền developer trên môi trường test **không tự đủ để xem dữ liệu khách hàng thật**.

### 20.4. Retention và delete là chính sách bổ sung

Access policy và retention policy liên quan nhưng không thay thế nhau. Có quyền đọc dữ liệu không đồng nghĩa được lưu nó vô hạn. Có nghĩa vụ giữ một số chứng từ không tạo quyền dùng chúng cho marketing. Khi xóa dữ liệu hoặc xử lý yêu cầu của người có dữ liệu, phải kiểm tra nguồn nghĩa vụ/ngoại lệ và bản sao tương ứng.

## 21. Break-glass và các ngoại lệ có kiểm soát

Một chức năng chăm sóc sức khỏe hoặc phối hợp an toàn có thể cần truy cập đặc biệt khi xảy ra sự kiện khẩn cấp. Nhưng **break-glass** không phải cách tạo tài khoản chung để bỏ qua label.

Mô hình tối thiểu:

- Actor được xác thực mạnh, có thẩm quyền và nhiệm vụ khẩn cấp.
- Phạm vi resource/action/field được giới hạn.
- Lý do được ghi theo mã và quy trình xác minh, không chỉ text client tự gửi.
- Quyền có thời hạn, được thu hồi khi sự kiện kết thúc.
- Có audit, thông báo tới người chịu trách nhiệm và rà soát sau sự kiện.
- Phương án xử lý dữ liệu không sẵn sàng được phê duyệt trước.
- Không tự cho phép export hàng loạt hoặc truy cập ngoài mục đích vì đang có tình huống khẩn cấp.

Chính sách và điều kiện pháp lý áp dụng cho tình huống khẩn cấp có thể khác theo khuôn khổ và nghiệp vụ. **Không suy ra ngoại lệ pháp lý chung** chỉ từ một cờ emergency.

## 22. Kiểm thử access policy theo label

Kiểm thử phải xác minh **hành vi thật** tại PEP, không chỉ kết quả PDP.

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Support xem đơn được giao | Đúng row/tenant, chỉ status và masked phone |
| Support không được giao yêu cầu raw | DENY tại server, không lộ qua lỗi |
| Shipping service có nhiệm vụ đang hoạt động | Chỉ dữ liệu cần cho đơn đó và trong thời gian nhiệm vụ |
| Analytics yêu cầu raw contact | Từ chối nếu không có mục đích/quyền phù hợp |
| Role có clearance cao nhưng khác tenant | Không xem dữ liệu tenant khác |
| Client tự khai Restricted → Public | Server bỏ qua nhãn không đáng tin |
| Scanner đề xuất hạ nhãn chưa duyệt | Không tự mở raw access |
| Nhãn chưa có hoặc taxonomy không mapping | Review/hành vi tạm theo policy, không mặc định Public |
| GraphQL chọn field nhạy cảm lồng nhau | Field resolver chặn/lọc đúng |
| Export từ màn hình đã masked | File không chứa raw value nếu không có quyền raw/export |
| Event gửi consumer mới | Đánh giá người nhận/mục đích và field trước khi gửi |
| Debug logger bật | Không có raw contact trong log/trace/APM |
| Đổi label trong khi session đang chạy | Quyền được đánh giá lại theo policy/version |
| Thu hồi assignment giữa các request | Quyền raw hết đúng theo cơ chế thu hồi |
| Restore backup cũ | Không khôi phục quyền hoặc chia sẻ quá hạn |
| Test snapshot từ production | Không tự hạ nhãn và không mở quyền cho toàn bộ QA |
| Break-glass | Phải có điều kiện, giới hạn thời gian và audit |
| Job retention đến hạn | Chỉ xóa theo vòng đời sau khi xét nghĩa vụ/ngoại lệ |

### 22.1. Test dạng Given–When–Then

~~~text
Given:
  - recipient_phone được duyệt Confidential
  - actor là support được giao đơn A
  - actor không có quyền raw contact
When:
  - actor gọi GET /orders/A/summary
Then:
  - response chỉ chứa orderRef, status và recipientPhoneMasked
  - raw phone không xuất hiện trong response, lỗi, log hay trace
  - dữ liệu đơn B hoặc tenant khác không được trả

Given:
  - shipping assignment của actor đã kết thúc
When:
  - actor gọi endpoint raw contact
Then:
  - PDP/PEP không còn cho phép read_raw
  - decision cache cũ không mở lại quyền

Given:
  - field mới chưa có label đã được duyệt
When:
  - consumer đòi export trường này
Then:
  - hệ thống không suy Public và không mở export
  - ghi trạng thái cần review/coverage theo chính sách
~~~

Kiểm thử cả **đường thành công, lỗi, timeout, retry, cache stale, pagination, bulk export, event replay và concurrency**. Một test unit cho hàm xét nhãn không đủ chứng minh DTO và logger không lộ giá trị.

## 23. Các metric và bằng chứng vận hành

| Chỉ số | Cách dùng đúng |
| --- | --- |
| Tỷ lệ tài sản có approved label, purpose và owner | Đo độ bao phủ metadata; không mặc nhiên chứng minh thực thi |
| Tỷ lệ PEP sử dụng policy version hiện hành | Phát hiện policy drift giữa service |
| Số quyết định DENY/REVIEW_REQUIRED theo loại hành động | Phát hiện rủi ro và lỗi cấu hình, tránh coi mọi DENY là sự cố |
| Số đường raw export bị chặn hoặc cần duyệt | Theo dõi kiểm soát hoạt động có tác động cao |
| Số role/service account có quyền raw Restricted | Rà soát đặc quyền và nhu cầu |
| Tỷ lệ test row/field/tenant isolation đạt | Kiểm tra thực thi ở server và DB |
| Số event/log/export chứa field ngoài allowlist | Đo enforcement drift thực tế |
| Độ trễ thu hồi assignment/label | Giám sát quyền còn hiệu lực quá lâu |
| Số conflict, unknown label và coverage gap | Theo dõi chất lượng nguồn label |
| Số bản sao test/backup/export quá lịch | Kết nối access với lifecycle |
| Kết quả audit break-glass và ngoại lệ | Phát hiện lạm dụng hoặc quyền không được thu hồi |

**Không nên tối ưu dashboard chỉ để có 100% nhãn**. Một tài sản gắn nhãn đúng nhưng API trả raw value cho actor sai vẫn có rủi ro. Báo cáo phải chỉ rõ **phạm vi kiểm tra, version, lỗ hổng quan sát và bằng chứng runtime**.

## 24. Tình huống xuyên suốt: Nền tảng giao hàng và hồ sơ khách hàng

Một nền tảng bán hàng có các trường:

- **order_ref**, **status**, **delivery_window**;
- **recipient_name**, **recipient_phone**, **delivery_address**;
- **payment_reference**, ghi chú hỗ trợ và tệp chứng từ giao hàng.

Catalog định nghĩa **recipient_phone** và **delivery_address** ở mức Confidential; một số tệp chứa giấy tờ có thể cần mức Restricted theo đánh giá. Nhóm sản phẩm triển khai một endpoint **GET /orders/{id}** trả nguyên **OrderEntity** cho mọi actor có role support. Bộ phận analytics cũng nhận event có full address; logger ghi raw response khi lỗi. QA dùng snapshot production, còn một batch job xuất toàn bộ CSV để báo cáo số đơn theo khu vực.

Mục đích được phê duyệt trong ví dụ: hỗ trợ trạng thái đơn, giao hàng đang hoạt động và báo cáo số lượng theo khu vực. **Không có lý do mặc định cho analytics nhận địa chỉ hoặc QA giữ hồ sơ khách thật**.

### 24.1. Định nghĩa policy theo actor và action

| Actor | Action | Data contract có thể đủ | Điều kiện |
| --- | --- | --- | --- |
| Khách hàng | Xem đơn của mình | Chi tiết đơn trong phạm vi được duyệt | Ownership và session hợp lệ |
| Support được giao | read_masked | Trạng thái, cửa sổ giao, điện thoại che | Đúng đơn và workflow còn hiệu lực |
| Shipper đang phụ trách | read_raw có giới hạn | Tên/địa chỉ/liên hệ cần cho giao hàng | Assignment, tenant, mục đích, thời hạn |
| Finance được giao | Xem chứng từ cần thiết | Trường chứng từ theo nghĩa vụ đã xác minh | Policy chứng từ và quyền phù hợp |
| Analytics | Đọc báo cáo | Mã vùng, kỳ và số đơn tổng hợp | Không nhận raw contact |
| QA | Test workflow | Synthetic fixtures | Không tự copy production |
| SRE | Chẩn đoán lỗi | Correlation ID, loại lỗi, trạng thái | Không log raw entity |

### 24.2. Vấn đề cần sửa

1. **API:** thay serializer nguyên entity bằng các DTO/field projection theo action; kiểm tra record/tenant ở server.
2. **Purpose:** đối chiếu mục đích giao hàng và hỗ trợ, không tin header do client tự gửi.
3. **Event:** tách hợp đồng Shipping và Analytics; chỉ phát những trường consumer cần.
4. **Logger:** dùng allowlist metadata, xử lý bản log đã lỡ chứa contact theo policy.
5. **Export:** tạo báo cáo tổng hợp; quyền read_masked không tự cho export raw.
6. **QA:** dùng dữ liệu giả hoặc quy trình đặc biệt được duyệt nếu thật sự cần dữ liệu thật.
7. **Retention:** cache, raw export, chứng từ, backup và log có lịch riêng.
8. **Label changes:** khi nâng nhãn hoặc có conflict, không cho sync job tự mở quyền; review và kiểm tra các PEP.

### 24.3. Kết quả thiết kế minh họa

~~~json
{
  "orderRef": "ORDER-DEMO-104",
  "status": "IN_DELIVERY",
  "deliveryWindow": "2026-01-15 AM",
  "recipientPhoneMasked": "******1234"
}
~~~

Đây là response cho support được phép xem trạng thái, không phải một payload áp dụng cho tất cả vai trò. Nếu actor không được giao đơn, server không trả dữ liệu; nếu người nhận không cần điện thoại, bỏ cả **recipientPhoneMasked** khỏi output.

### 24.4. Tiêu chí nghiệm thu

- Thử chéo ID bản ghi và tenant không đọc được thông tin của người khác.
- Support chỉ nhận masked fields; raw values không đi tới browser và logger.
- Shipper chỉ đọc liên hệ của đơn đang được giao và hết quyền khi nhiệm vụ kết thúc.
- Analytics, event, CSV và dashboard chỉ nhận tập trường đã được duyệt.
- Các trường chưa có nhãn/xung đột không bị suy thành Public.
- Dữ liệu trong bản sao test, log, DLQ và backup được kiểm kê, áp quyền và retention phù hợp.
- Sửa policy có version, reviewer, kiểm thử và bằng chứng từ endpoint/worker thực tế.
- Không có quyền export được “thừa kế” ngoài ý muốn từ quyền xem.

### 24.5. Câu hỏi tự kiểm tra

1. Vì sao classification=Restricted không tự cho phép hoặc cấm mọi actor xem dữ liệu?
2. Khi nào RBAC đơn thuần chưa đủ và cần kiểm tra relationship/tenant?
3. Vì sao read_masked, read_raw và export nên là ba action khác nhau?
4. PEP làm gì nếu PDP trả ALLOW_WITH_OBLIGATIONS nhưng thiếu module masking?
5. Vì sao client gửi purpose=delivery chưa đủ chứng minh quyền?
6. Nếu một trường còn thiếu label hoặc chưa mapping taxonomy thì có nên gán Public mặc định?
7. Người có quyền xem bản ghi có tự được quyền sửa/chuyển dữ liệu không?
8. Vì sao label mới trên catalog không bảo đảm event replay hoặc log cũ đã an toàn?
9. Điều gì có thể xảy ra khi role bị thu hồi nhưng decision cache còn hiệu lực?
10. Một file PDF đã che bằng overlay có thể vẫn lộ những thành phần nào?

## 25. Các sai lầm điển hình

**Sai lầm 1: “Nhãn đã gắn thì hệ thống tự bảo vệ.”**  
Label chỉ là metadata; PEP phải thực thi và hệ thống phải kiểm thử đường dữ liệu thực.

**Sai lầm 2: “Có role nội bộ thì xem được mọi bản ghi.”**  
Role chưa chứng minh actor có nhiệm vụ với đúng tenant, record và thời điểm.

**Sai lầm 3: “UI che rồi là được.”**  
Nếu API đã gửi raw value, việc che ở client không ngăn lộ qua network/devtools.

**Sai lầm 4: “Quyền đọc cho phép export.”**  
Export tạo bản sao mới có người nhận và retention riêng.

**Sai lầm 5: “Mục đích do client khai là đủ.”**  
Mục đích phải được đối chiếu với workflow và registry đáng tin.

**Sai lầm 6: “Chọn mức nhãn cao nhất giải quyết mọi thứ.”**  
Chỉ có thể hữu ích với classification có thứ tự trong cùng taxonomy. Purpose, recipient và retention có ngữ nghĩa riêng.

**Sai lầm 7: “Dữ liệu test, tokenized hoặc hashed chắc chắn Public.”**  
Phải xem nguồn, bảng ánh xạ, khả năng liên kết và liệu dữ liệu thật còn tồn tại không.

**Sai lầm 8: “Mã hóa thay thế phân quyền.”**  
Người hoặc service có thể giải mã vẫn phải tuân thủ least privilege, purpose và audit.

**Sai lầm 9: “Thay policy xong thì mọi nơi đã dùng policy mới.”**  
Cache, worker, event schema, backup restore và các PEP có thể còn phiên bản cũ.

**Sai lầm 10: “Giữ càng lâu càng an toàn.”**  
Retention quá mức tăng phạm vi rủi ro; thời hạn phải xác định theo mục đích/nghĩa vụ cho đúng bản sao.

## 26. Tổng kết kiến thức

**Access policy theo label** đưa các nhãn phân loại và metadata quản trị thành **điều kiện thực thi trong quyết định truy cập**. Một quyết định đáng tin cậy phải kết hợp **actor đã xác thực, action cụ thể, quan hệ với tài nguyên, mục đích được duyệt, nhãn dữ liệu, môi trường, thời gian và nơi nhận**. Nhãn không tự cho quyền hay thay thế kiểm tra tính cần thiết.

Chuỗi triển khai khuyến nghị là **inventory và nhãn đáng tin → định nghĩa purpose/actor/action/relationship → policy-as-code được phê duyệt → PDP/PIP/PEP thực thi → projection, masking và giới hạn export → kiểm thử API/event/log/backup/test/retention → giám sát drift, review và thu hồi quyền**.

Mục tiêu cuối cùng không phải có bảng quyền đẹp, mà là bảo đảm **mỗi thành phần chỉ nhận đúng dữ liệu thật sự cần**, đúng nhiệm vụ và thời hạn, trong khi những dữ liệu hoặc bản sao không còn mục đích phù hợp được hạn chế, giảm chi tiết hoặc xử lý theo vòng đời đã được xác nhận.

