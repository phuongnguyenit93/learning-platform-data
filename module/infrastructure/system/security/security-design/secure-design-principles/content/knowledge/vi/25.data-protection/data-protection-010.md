# Kiểm soát data export

**Data export** là thao tác đưa dữ liệu ra khỏi nơi đang được quản lý để tạo bản sao có thể tải xuống, gửi cho người nhận, chuyển sang đối tác hoặc đưa vào một hệ thống khác. Một nút **“Export CSV”**, một lệnh trích xuất từ data warehouse, một batch job xuất file cho đối tác và một API cho phép tải hàng loạt dữ liệu đều tạo ra những ranh giới tin cậy mới. Bản sao được xuất có thể tồn tại ngoài hệ thống kiểm soát ban đầu, được gửi tiếp hoặc tải lại trong thời gian dài.

Vì vậy, **kiểm soát data export** phải trả lời đầy đủ: *ai được xuất, được xuất những dữ liệu nào, với mục đích gì, bằng phương thức nào, đi tới đâu, trong bao lâu và ai có quyền tải hoặc nhận bản sao?* Việc người dùng được **xem** một vài bản ghi không mặc nhiên có nghĩa họ được **xuất hàng loạt** các bản ghi đó.

Trong chương **Data protection** của module **Secure Design Principles**, chủ đề này áp dụng trực tiếp các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xác định ranh giới tin cậy, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ dữ liệu**. Thiết kế export cần được đánh giá ngay từ kiến trúc; chỉ thêm xác thực cho endpoint tải file là chưa đủ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện các luồng data export và phân biệt quyền **đọc**, **xuất**, **chia sẻ**, **tải lại**, **khôi phục** và **gửi ra ngoài**.
2. Thiết kế kiểm tra quyền theo chủ thể, tenant, phân loại dữ liệu, mục đích, phạm vi trường/bản ghi, đích nhận và trạng thái phê duyệt.
3. Bảo vệ đầy đủ các giai đoạn **yêu cầu xuất → tạo job → xử lý dữ liệu → lưu tệp → tải/chuyển giao → hết hạn/xóa**.
4. Phòng ngừa rò rỉ qua liên kết tải, object storage, log, hàng đợi, file tạm, cache, thông báo và các định dạng như CSV.
5. Đặt các kiểm soát chống xuất hàng loạt, giám sát hành vi bất thường, kiểm thử chéo tenant và xử lý lỗi theo hướng không cấp quyền ngoài ý muốn.

## 1. Vì sao export có rủi ro khác với xem dữ liệu?

Giả sử một nhân viên chăm sóc khách hàng được quyền xem từng ticket của tenant mình. Nếu có endpoint `GET /tickets/export?tenant=*&limit=1000000`, cùng một quyền đọc có thể bị lợi dụng để thu thập toàn bộ cơ sở dữ liệu khách hàng. Bản CSV tải xuống còn dễ bị gửi qua email, sao chép lên thiết bị cá nhân hoặc lưu trong công cụ phân tích ngoài hệ thống.

| Hành động | Phạm vi rủi ro | Ví dụ kiểm soát |
|---|---|---|
| Xem một bản ghi | Dữ liệu hiển thị trong phiên, thường từng đối tượng | Quyền đọc theo bản ghi, tenant và trường |
| Xem danh sách/phân trang | Có khả năng thu thập dần nhiều bản ghi | Phân quyền từng bản ghi/tập, giới hạn truy vấn, giám sát scraping |
| Xuất tập dữ liệu | Tạo một bản sao tập trung, có thể chứa nhiều trường hoặc hàng | Quyền `export` riêng, giới hạn hàng/cột, mục đích, phê duyệt và audit |
| Tải tệp đã xuất | Cấp quyền truy cập vào bản sao tại thời điểm tải | Xác thực lại người tải, kiểm tra owner/tenant/trạng thái job, TTL |
| Chia sẻ/gửi đối tác | Dữ liệu vượt khỏi hệ thống và chính sách nội bộ | Chỉ đích được phê duyệt, thỏa thuận và quyền theo mục đích, mã hóa và theo dõi |
| Khôi phục backup/đọc snapshot | Có thể trích xuất hàng loạt qua con đường vận hành | Phân quyền riêng cho restore, giới hạn operator, audit thao tác |

**Điểm mấu chốt:** đặt một nhãn như `CONFIDENTIAL` lên bảng dữ liệu không tự kiểm soát việc export. Hệ thống cần chuyển nhãn đó thành **hành động được phép, đường dữ liệu được phép và giới hạn thực thi cụ thể**.

## 2. Xác định tài sản, đường ra và ranh giới tin cậy

Một thiết kế export cần lập bản đồ tất cả **đường thoát dữ liệu** (*egress paths*), không chỉ một màn hình có nút “Download”.

Các đường thường gặp:

- **Giao diện người dùng:** CSV, XLSX, JSON, PDF, report tải trực tiếp.
- **API:** endpoint export, endpoint danh sách không giới hạn, GraphQL query có thể lấy toàn bộ dữ liệu, API admin hoặc bulk endpoint.
- **Job nền:** scheduler, queue consumer, luồng gửi file theo lịch, webhook hoặc SFTP tới bên thứ ba.
- **Phân tích:** BI, notebook, data warehouse, ETL, search index, hệ thống huấn luyện hoặc đánh giá AI.
- **Vận hành:** database dump, sao lưu/khôi phục, debug bundle, diagnostic snapshot và hỗ trợ khách hàng.
- **Đường phụ:** log request/response, crash dump, file tạm, bộ nhớ cache, URL chứa dữ liệu, notification và file đính kèm.

Đối với mỗi đường, ghi lại **nguồn**, **loại dữ liệu**, **đơn vị sở hữu**, **người yêu cầu**, **người thực nhận**, **đích đến**, **cơ chế kiểm soát**, **thời hạn giữ** và **quyền xóa/thu hồi**.

### 2.1. Ví dụ kiến trúc: export báo cáo khách hàng

Một người dùng trong tenant `alpha` xin xuất danh sách đơn hàng. File phải được tạo nền, lưu vào bucket riêng rồi tải xuống qua API kiểm tra quyền.

```mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng
    participant API as Export API / PEP
    participant PDP as Authorization / Policy
    participant Queue as Job queue
    participant Worker as Export worker
    participant DB as Source database
    participant Store as Private object storage
    User->>API: POST /exports (filters, columns, format)
    API->>API: Xác thực người dùng, chuẩn hóa request
    API->>PDP: Có quyền export tập dữ liệu này?
    PDP-->>API: Permit + giới hạn / Deny
    alt Không hợp lệ hoặc Deny
        API-->>User: Từ chối an toàn
    else Permit
        API->>Queue: Job ID + scope đã duyệt (không chứa token)
        API-->>User: 202 Accepted + job ID
        Queue->>Worker: Job được giao
        Worker->>PDP: Kiểm tra quyền/ủy quyền thực thi
        Worker->>DB: Đọc đúng tenant, cột, hàng được phép
        DB-->>Worker: Dữ liệu trong giới hạn
        Worker->>Store: Ghi object riêng tư, mã hóa, TTL
        Worker-->>API: Job READY + metadata object
        User->>API: GET /exports/{id}/download
        API->>API: Xác thực, kiểm tra owner, tenant, trạng thái, TTL
        API-->>User: Tệp qua kênh được bảo vệ
    end
```

Luồng này có **ít nhất ba điểm quyết định bảo mật**: khi tạo job, khi worker đọc dữ liệu và khi người dùng tải file. Quyết định “cho phép tạo job” không làm cho tệp trở thành tài nguyên công khai. Nếu hệ thống dùng liên kết tải trực tiếp từ object storage, vẫn phải kiểm tra quyền trước khi phát hành liên kết, đồng thời hạn chế khả năng lộ và tái sử dụng liên kết.

## 3. Thiết kế chính sách quyền export

Quyền export nên được định nghĩa thành hành động riêng, chẳng hạn:

- `customer.read`: đọc dữ liệu khách hàng trong ứng dụng.
- `customer.export`: trích xuất tập dữ liệu khách hàng trong phạm vi cho phép.
- `customer.export_sensitive`: xuất các trường đặc biệt nhạy cảm qua luồng kiểm soát tăng cường.
- `export.download`: tải tệp đã tạo khi còn hiệu lực và đúng người nhận.
- `export.share_external`: chuyển tệp ra bên thứ ba/ngoài tổ chức.

Tên quyền là ví dụ; thiết kế thực tế phải thống nhất với RBAC/ABAC/ReBAC của tổ chức. **Có `customer.read` không tự sinh quyền `customer.export`.**

### 3.1. Đầu vào quyết định

Một yêu cầu kiểm tra quyền hữu ích có bốn nhóm thuộc tính:

| Nhóm | Thuộc tính ví dụ | Nguồn tin cậy |
|---|---|---|
| Subject – người yêu cầu | User/workload ID, tenant, role, trạng thái tài khoản, mức xác thực | Access token/phiên đã xác thực, nguồn danh tính được phê duyệt |
| Action – hành động | `export.create`, `export.download`, `export.share` | Endpoint/use case phía server ánh xạ, không tùy ý tin action client gửi |
| Resource – dữ liệu | Dataset ID, các cột, nhãn nhạy cảm, tenant, owner, số lượng ước tính | Catalog và metadata từ service sở hữu dữ liệu, schema được kiểm soát |
| Context – điều kiện | Mục đích, người nhận, môi trường, thời điểm, mức xác thực, phê duyệt | Luồng nghiệp vụ đã kiểm chứng và cấu hình server |

Ví dụ yêu cầu đánh giá nội bộ:

```json
{
  "subject": {
    "id": "user:analyst-42",
    "tenantId": "alpha",
    "roles": ["billing-analyst"],
    "authenticationLevel": "mfa"
  },
  "action": "orders.export",
  "resource": {
    "dataset": "orders",
    "classification": "CONFIDENTIAL",
    "tenantId": "alpha",
    "requestedColumns": ["order_id", "amount", "created_at"],
    "estimatedRows": 5000
  },
  "context": {
    "purpose": "monthly-reconciliation",
    "destination": "private-download",
    "approvalId": null
  }
}
```

Đây là cấu trúc minh họa cho PDP, không phải một giao thức bắt buộc. Những trường như `roles`, `classification` và `tenantId` phải được xây dựng hoặc xác minh từ **nguồn server tin cậy**. Nếu client có thể gửi `classification=PUBLIC` hoặc `estimatedRows=1` để bỏ kiểm tra, chính sách dù viết đúng vẫn có thể bị lừa.

### 3.2. Phán quyết cần kèm ràng buộc thực thi

PDP có thể trả lời không chỉ `Permit`/`Deny` mà còn có nghĩa vụ (*obligations*) như:

```json
{
  "effect": "Permit",
  "decisionId": "dec-9072",
  "policyVersion": "export-policy-v8",
  "obligations": {
    "tenantId": "alpha",
    "allowedColumns": ["order_id", "amount", "created_at"],
    "maxRows": 10000,
    "allowExternalShare": false,
    "fileTtlSeconds": 3600,
    "auditRequired": true
  }
}
```

**PEP phải thực thi toàn bộ nghĩa vụ bắt buộc**. Nếu worker không thể giới hạn hàng, service không thể xác định tenant hoặc storage không hỗ trợ bảo vệ theo yêu cầu, thao tác phải bị từ chối/đánh dấu lỗi. Không bỏ qua ràng buộc chỉ để job hoàn thành.

Ví dụ quy tắc:

```text
PERMIT orders.export IF
    subject.active
    AND subject.tenantId == dataset.tenantId
    AND subject.hasPermission("orders.export")
    AND requestedColumns SUBSET_OF approvedColumns(subject, dataset)
    AND requestedDestination IN allowedDestinations(subject, dataset)
    AND requestedPurpose IN approvedPurposes(subject)
    AND estimateWithinQuota(subject, dataset)
    AND (NOT dataset.isSensitive OR subject.hasRecentMFA)

DEFAULT DENY
```

Đây là **mã giả chính sách**, không phải cú pháp của một engine cụ thể. Chính sách có thể đòi phê duyệt của quản lý, data owner hoặc người kiểm soát quyền riêng tư cho dữ liệu nhạy cảm, tập dữ liệu lớn hoặc bên nhận ngoài tổ chức. Quyết định phê duyệt phải được gắn với **đúng subject, dataset, scope, mục đích, đích và thời gian**, không dùng một cờ `approved=true` vô thời hạn cho mọi lần export.

## 4. Data minimization: giới hạn dữ liệu *trước khi* xuất

Giảm lượng dữ liệu ở đầu nguồn thường là kiểm soát hiệu quả nhất. Khi một báo cáo chỉ cần tổng doanh thu, API không nên đọc rồi ghi ra file toàn bộ email, địa chỉ, mã định danh hoặc token thanh toán.

Các giới hạn cần xem xét đồng thời:

1. **Tenant và chủ sở hữu:** chỉ lấy bản ghi thuộc tenant/chủ thể được phép. Không dựa vào `tenant` từ query string hoặc form để xác nhận quyền.
2. **Hàng:** khoảng thời gian, trạng thái, điều kiện nghiệp vụ, giới hạn số bản ghi; cấm kiểu “all tenants” nếu không có quyền chuyên biệt.
3. **Cột:** dùng allowlist trường thay vì `SELECT *`; không xuất secrets, password hash, recovery code hoặc token theo mặc định.
4. **Độ chi tiết:** ưu tiên số liệu tổng hợp, pseudonymization hoặc tập dữ liệu đã được đánh giá khi đáp ứng mục đích.
5. **Số lượng/khối lượng:** giới hạn số job đồng thời, hàng/tệp, dung lượng file, tổng số export theo thời gian và tải hệ thống; các giới hạn này phải được thực thi ở server.
6. **Đích xuất:** mặc định chỉ tải riêng tư; gửi email, SFTP, webhook, đối tác hoặc bucket khác phải có policy rõ.

**Giới hạn file size không thay cho giới hạn dữ liệu.** Một tập dữ liệu nén rất nhỏ vẫn có thể chứa hàng triệu định danh. Tương tự, export một nghìn hàng có thể chứa các trường nhạy cảm hơn nhiều so với một báo cáo tổng hợp lớn.

### 4.1. Kiểm soát tại truy vấn

Mã SQL minh họa cho export đơn hàng của tenant đã xác thực:

```sql
SELECT order_id, amount, created_at
FROM orders
WHERE tenant_id = :verified_tenant_id
  AND created_at >= :approved_from
  AND created_at < :approved_to
ORDER BY order_id
LIMIT :maximum_authorized_rows;
```

Tham số `verified_tenant_id` và danh sách cột phải xuất phát từ principal/policy đã xác minh; `approved_from`, `approved_to` và giới hạn hàng phải được kiểm tra trước khi truy vấn. Không cho client ghép trực tiếp tên bảng, tên cột hoặc điều kiện SQL không được allowlist. Cần dùng truy vấn tham số hóa và quyền DB tối thiểu; nếu thích hợp, bổ sung row-level security như lớp phòng vệ thứ hai.

Với xuất dữ liệu phân trang/streaming, phải áp dụng điều kiện quyền ở **mọi lô**. Đừng kiểm tra tenant cho lô đầu tiên rồi chạy lệnh tổng hợp khác bỏ ràng buộc.

### 4.2. Kiểm soát dữ liệu dẫn xuất và định dạng

Một bản export có thể kết hợp dữ liệu công khai với thông tin cá nhân để tạo ra tập có độ nhạy cảm cao hơn. Việc đổi định dạng sang CSV, PDF, ZIP, XLSX hoặc nén/mã hóa không tự làm giảm nhãn dữ liệu. Tệp, bộ nhớ đệm, thông báo có nội dung và bản sao sao lưu phải được bảo vệ theo mức độ nhạy cảm thực tế của nội dung.

Đối với file CSV mở bằng bảng tính, cần xét **CSV/formula injection**. Giá trị do người dùng kiểm soát bắt đầu bằng `=`, `+`, `-`, `@` hoặc có ký tự điều khiển/whitespace trước các ký hiệu có thể bị ứng dụng spreadsheet coi là công thức, gây rủi ro khi người nhận mở file. Cách xử lý phù hợp phụ thuộc định dạng và ứng dụng tiêu thụ: dùng thư viện export có cơ chế ngăn công thức trong text field, kiểm thử với spreadsheet mục tiêu, tránh biến dữ liệu thành công thức. **Chỉ bọc dấu nháy CSV không bảo đảm chặn thực thi công thức ở mọi trình đọc**; ký tự escape hoặc tiền tố an toàn cũng có thể làm thay đổi ý nghĩa và phải được thử nghiệm.

## 5. Vòng đời export job bất đồng bộ

Với tập dữ liệu lớn, không nên giữ một request HTTP mở để stream hàng giờ mà thiếu giới hạn. Mẫu phổ biến là tạo **job bất đồng bộ có trạng thái**, kiểm soát quyền ở nhiều giai đoạn.

| Giai đoạn | Điều kiện phải đạt | Nếu không đạt |
|---|---|---|
| **1. Submit** | Caller được xác thực, có quyền export, scope hợp lệ, quota/approval đạt | Không tạo job |
| **2. Queue** | Job metadata tối thiểu, scope được đóng băng/phiên bản hóa, không chứa secret/token | Không enqueue payload nhạy cảm |
| **3. Execute** | Worker có workload identity; policy dữ liệu và scope còn được phép theo quy tắc thực thi | Job FAILED/REVOKED, không xuất |
| **4. Write** | Object ở storage riêng tư, nhãn đúng, mã hóa, đường dẫn không đoán được, TTL | Không công bố object |
| **5. Ready** | Chỉ metadata trạng thái job được hiển thị; tệp chưa được mở công khai | Không trả raw storage key/URL tùy tiện |
| **6. Download/share** | Caller và người nhận được xác thực/ủy quyền ở thời điểm truy cập; chưa hết hạn | Từ chối |
| **7. Expire/delete** | Tệp, bản sao tạm, khóa và metadata được xử lý theo retention | Thu hồi liên kết, dọn dẹp, ghi sự kiện |

### 5.1. Không dùng token người dùng như dữ liệu trong queue

Hàng đợi có thể lưu lâu, được retry hoặc được quan sát qua console vận hành. Không đưa access token, refresh token, session cookie hoặc credential của người dùng vào job payload để worker gọi lại hệ thống. Thay vào đó lưu **job ID, subject ID, tenant ID, scope, policy/approval reference và tham số nghiệp vụ tối thiểu**.

Worker sử dụng **workload identity riêng** để truy vấn nguồn qua API/DB được phép. Nếu cần hành động *on behalf of user*, định nghĩa cơ chế ủy quyền job có phạm vi, thời hạn, đối tượng nhận và kiểm tra thu hồi hợp lệ. Không tạo token người dùng giả bằng cách đọc `userId` từ message.

### 5.2. Quyền thay đổi khi job đang chờ

Ví dụ một nhân viên yêu cầu export lúc 09:00, bị thu hồi quyền lúc 09:05 nhưng job thực thi lúc 09:10. Cần quy định rõ:

- **Quyền tại thời điểm tạo**: phù hợp với một số quy trình đã có phê duyệt cụ thể và được chủ dữ liệu xác nhận là có thể tiếp tục; phải có bằng chứng ủy quyền job an toàn, thời hạn và giới hạn.
- **Quyền tại thời điểm thực thi**: thường cần cho dữ liệu nhạy cảm hoặc tác vụ kéo dài; kiểm tra lại tài khoản, tenant, scope, nhãn và trạng thái phê duyệt.
- **Quyền tại thời điểm tải**: kiểm tra riêng vì người tải có thể không còn quyền, tệp có thể hết hạn hoặc đã bị thu hồi.

Không có một chính sách mặc định đúng cho mọi nghiệp vụ; nhưng phải lựa chọn **có chủ đích**, được kiểm thử và nghiêm ngặt hơn khi độ nhạy cảm tăng. Đối với thao tác xuất hàng loạt dữ liệu Confidential/Restricted, tái kiểm tra và thu hồi là điều kiện quan trọng cần thiết kế trước.

### 5.3. Trạng thái job và lỗi

Một máy trạng thái minh họa:

```mermaid
stateDiagram-v2
    [*] --> PENDING: yêu cầu được duyệt
    PENDING --> RUNNING: worker nhận job
    PENDING --> CANCELLED: hủy/thu hồi
    RUNNING --> READY: tệp được bảo vệ, kiểm tra PASS
    RUNNING --> FAILED: lỗi xử lý/quyền/storage
    RUNNING --> CANCELLED: hủy/thu hồi có hiệu lực
    READY --> EXPIRED: hết hạn/thu hồi
    READY --> DELETED: xóa theo yêu cầu
    FAILED --> [*]
    CANCELLED --> [*]
    EXPIRED --> DELETED: dọn dẹp bản sao
    DELETED --> [*]
```

Job phải có quyền sở hữu rõ ràng; một user không được xem trạng thái, đếm bản ghi, tên file hay tải job của tenant khác chỉ bằng cách đoán ID. Khi retry, phải thiết kế idempotency, tránh vô tình tạo nhiều bản sao hoặc xuất thêm dữ liệu ngoài scope đã duyệt.

## 6. Bảo vệ file export ở nơi lưu trữ và khi tải

Một lỗ hổng phổ biến là API kiểm tra quyền tạo report nhưng ghi file vào public bucket hoặc trả link có thể dùng vô thời hạn. Khi có bản sao độc lập, đường truy cập vào file phải được thiết kế như một **tài nguyên được bảo vệ**.

### 6.1. Quyền storage và vòng đời

Các kiểm soát phù hợp gồm:

- Bucket/container **private by default**; tắt public access và giới hạn quyền list/read/write/delete theo workload.
- Dùng object key khó đoán/ID ngẫu nhiên nhưng **không coi key khó đoán là cơ chế authorization**.
- Mã hóa ở trạng thái lưu trữ và khi truyền; quản lý khóa, quyền giải mã và rotation theo mức nhạy cảm.
- Metadata file gắn với owner/tenant, classification, dataset, policy/approval reference, số hàng/cột, thời điểm tạo, hết hạn và trạng thái thu hồi.
- Không lưu file nhạy cảm trong web root, thư mục tĩnh, đường dẫn được index hoặc CDN cache công khai.
- Định nghĩa retention và quy trình xóa file tạm, multipart upload chưa hoàn tất, bản preview, export lỗi, cache và bản sao liên quan.
- Hạn chế quyền đọc của operator và quyền khôi phục backup; audit truy cập vào dữ liệu xuất ngoài luồng UI.

Tối ưu là cấp quyền storage cho service có trách nhiệm và để ứng dụng kiểm tra quyền ở trước điểm tải. Không trao quyền đọc cả bucket cho người dùng chỉ vì họ cần một file.

### 6.2. Tải qua ứng dụng hoặc qua signed URL

Hai mô hình thường dùng:

| Mô hình | Ưu điểm | Rủi ro phải giảm |
|---|---|---|
| **Ứng dụng proxy/stream file** | Kiểm tra quyền ngay trước khi trả, audit từng lượt, dễ ngắt khi thu hồi | Tốn băng thông và tài nguyên app; cần timeout, giới hạn tải, xử lý streaming an toàn |
| **Signed/presigned URL ngắn hạn** | Offload băng thông sang object storage | Link hoạt động như bearer capability: ai cầm được có thể tải trong phạm vi hiệu lực; khó thu hồi ngay nếu cơ chế không hỗ trợ |

Nếu chọn signed URL: chỉ cấp sau khi kiểm tra principal, job, owner/tenant, trạng thái, classification, approval và TTL; giới hạn tới **một object, một phương thức, thời gian ngắn**, tránh lộ qua log, referrer, analytics, email/tin nhắn hoặc history. Nếu cần thu hồi tức thời, không thể chỉ dựa vào URL đã phát hành mà không có cơ chế từ chối ở storage hoặc proxy/đổi khóa/xóa object phù hợp. TTL ngắn **giảm** thời gian lộ, không làm signed URL tương đương xác thực lại mỗi lần tải.

Để giảm rò rỉ qua cache trình duyệt/proxy và xử lý nội dung sai kiểu, phản hồi tải nhạy cảm thường cần cấu hình header phù hợp như `Cache-Control: no-store`, `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff` và content type chính xác. Header là lớp bổ sung; không thay kiểm tra quyền hoặc quản lý file.

### 6.3. Metadata cũng có thể nhạy cảm

Ngay cả `GET /exports/{jobId}` chỉ trả tên dataset, số hàng, tên file hoặc thông tin người nhận cũng có thể tiết lộ khách hàng hoặc hoạt động doanh nghiệp. Hãy kiểm tra quyền khi đọc metadata job; không trả danh sách job của tenant khác hoặc tiết lộ sự tồn tại file qua trạng thái và thời gian phản hồi không cần thiết.

## 7. Mã giả: kiểm soát trước khi tạo và trước khi tải

Ví dụ TypeScript dưới đây mô tả **đường kiểm tra**; các hàm bảo mật và storage là phần triển khai riêng, không phải thư viện có thể sao chép chạy ngay.

```typescript
async function requestExport(request) {
  const principal = await requireVerifiedPrincipal(request);

  // Chỉ nhận tên dataset/field/filter được định nghĩa trước.
  const input = validateExportRequest(request.body);
  const dataset = await catalog.getTrustedMetadata(input.datasetId);
  if (!dataset) return http404();

  const decision = await policy.evaluate({
    subject: principal,
    action: "orders.export",
    resource: {
      datasetId: dataset.id,
      tenantId: dataset.tenantId,
      classification: dataset.classification,
      requestedColumns: input.columns
    },
    context: {
      purpose: input.purpose,
      destination: "private-download"
    }
  });

  if (decision.effect !== "Permit") return http403();
  const scope = enforceExportObligations(decision.obligations, input, dataset);
  if (!scope.valid) return http403();

  // ID ngẫu nhiên; binding vào owner/tenant và policy đã kiểm tra.
  const job = await jobs.create({
    id: secureRandomJobId(),
    ownerId: principal.id,
    tenantId: principal.tenantId,
    datasetId: dataset.id,
    allowedColumns: scope.columns,
    approvedFilters: scope.filters,
    maxRows: scope.maxRows,
    classification: dataset.classification,
    approvalReference: scope.approvalReference,
    policyVersion: decision.policyVersion,
    expiresAt: scope.expiresAt,
    status: "PENDING"
  });

  await queue.publish({ jobId: job.id }); // không có token/user credential
  return http202({ jobId: job.id });
}

async function downloadExport(request) {
  const principal = await requireVerifiedPrincipal(request);
  const job = await jobs.findById(request.params.jobId);

  if (!job || job.tenantId !== principal.tenantId) return http404();
  if (job.status !== "READY" || trustedClock.now() >= job.expiresAt) {
    return http404();
  }

  const decision = await policy.evaluate({
    subject: principal,
    action: "export.download",
    resource: {
      jobId: job.id,
      ownerId: job.ownerId,
      tenantId: job.tenantId,
      classification: job.classification,
      approvalReference: job.approvalReference
    },
    context: { destination: "private-download" }
  });

  if (decision.effect !== "Permit") return http403();
  if (!enforceDownloadObligations(decision, job)) return http403();

  audit("export.download.allowed", principal, job.id, decision.decisionId);
  return streamPrivateObject(job.objectKey, {
    cacheControl: "no-store",
    downloadOnly: true
  });
}
```

Ngoài mã giả, hệ thống production phải xử lý **transactional outbox hoặc cơ chế tin cậy khác** để tránh job đã tạo trong DB nhưng không được đưa vào queue (hoặc ngược lại), xử lý race khi job bị thu hồi giữa các bước, timeout, kiểm soát quota và luồng hủy. Hàm `streamPrivateObject` chỉ được gọi với object key do storage/job service tin cậy ghi nhận; **không lấy object path tùy ý từ query**.

### 7.1. Worker phải thực thi scope đã được duyệt

Worker không nên dựng truy vấn từ chuỗi SQL mà client gửi. Khi đọc metadata job, worker cần:

1. Xác thực workload và chỉ nhận job ID từ queue tin cậy.
2. Kiểm tra job chưa bị thu hồi/hết hạn và đúng trạng thái có thể xử lý; lấy lại metadata từ nguồn đáng tin.
3. Đánh giá lại các điều kiện cần thiết theo chính sách về quyền tại thời điểm thực thi, nhất là tenant, classification, approval và tài nguyên.
4. Truy vấn bằng allowlist field, parameterized filters và điều kiện tenant ở ngay truy vấn; áp dụng giới hạn hàng, thời gian và dung lượng.
5. Ghi file vào private storage, xác nhận thành công và gắn metadata/TTL trước khi chuyển job sang `READY`.
6. Nếu bất kỳ bước nào thất bại, **không phát hành file**; dọn tệp chưa hoàn chỉnh, ghi mã lỗi an toàn và audit.

Nếu dữ liệu đổi trạng thái trong lúc export, thiết kế cần thống nhất về **snapshot consistency**. Ví dụ báo cáo kế toán có thể dùng snapshot đã được phép ở thời điểm chốt sổ, nhưng export thông tin nhạy cảm cần xử lý việc một bản ghi hoặc quyền bị thu hồi trong lúc chạy. Quy tắc này phải rõ, cùng chiến lược kiểm tra lại, giao dịch/snapshot hoặc dừng job khi thay đổi vượt phạm vi cho phép.

## 8. Chống lạm dụng xuất hàng loạt và rò rỉ dữ liệu

Ngay cả một tài khoản có quyền export cũng có thể bị chiếm hoặc lạm dụng. Biện pháp nên xét cả **tần suất và tính bất thường**:

| Rủi ro | Biện pháp phát hiện/giảm thiểu |
|---|---|
| Tạo hàng trăm export nhỏ để vượt giới hạn mỗi file | Quota tổng theo user/tenant/khoảng thời gian; theo dõi tổng số hàng và lượng dữ liệu đã xuất |
| Đọc từng trang API để gom toàn bộ dữ liệu | Giới hạn truy vấn/pagination, kiểm soát quyền bulk read, cảnh báo hành vi quét |
| Tài khoản bị chiếm nhưng có role hợp lệ | MFA/step-up với export nhạy cảm, xác thực thiết bị/phiên nếu phù hợp, cảnh báo bất thường |
| Tìm đường vòng qua admin/BI/backup | Kiểm soát đường egress ngoài API, giới hạn quyền vận hành, log và audit |
| Nhân viên cố gửi data ra domain hoặc bucket cá nhân | Allowlist đích theo mục đích, phê duyệt xuất ngoài, DLP hoặc kiểm soát egress theo rủi ro |
| Export lộ qua log/trace/notebook/chat | Không log payload, redaction, hạn chế URL, quản lý dữ liệu thứ cấp |
| Dùng file export quá lâu | TTL, kiểm tra trước tải, chính sách xóa và thu hồi |

**DLP (Data Loss Prevention)** có thể giúp nhận diện dữ liệu nhạy cảm đi qua email, endpoint, cloud storage hoặc kênh chia sẻ. Nhưng DLP có false positive/false negative, có thể bị ảnh hưởng bởi định dạng/biến đổi và không thay cho phân quyền hoặc giảm dữ liệu ngay từ nguồn.

Chính sách cảnh báo nên xét nhãn dữ liệu, số hàng, tổng byte, thời điểm, số lần tải, tenant, đích nhận và hành vi nền của chủ thể. Không chỉ dựa vào một ngưỡng tuyệt đối: xuất 50 bản ghi chứa secret có thể nghiêm trọng hơn xuất 50.000 dòng số liệu tổng hợp.

## 9. Kiểm toán và khả năng điều tra

Export là thao tác có tác động cao nên cần phân biệt **quyết định cho phép** với **hành động thực tế**:

| Sự kiện | Metadata nên ghi | Tránh ghi |
|---|---|---|
| Tạo yêu cầu | Subject/workload ID, tenant, dataset, scope dự kiến, purpose, destination, request/job ID | Raw token, mật khẩu, toàn bộ filter có PII |
| PDP quyết định | Effect, policy version, decision ID, approval reference, lý do ở mức an toàn | Toàn bộ payload dữ liệu hoặc chi tiết bí mật |
| Worker bắt đầu/kết thúc | Job ID, worker identity, bản ghi/dung lượng tổng, trạng thái, thời gian | Bản ghi dữ liệu thô, file contents |
| Tải file | Ai tải, khi nào, job ID, kênh tải, kết quả, số lần tải | Presigned URL nguyên văn, credential và nội dung file |
| Chia sẻ/thu hồi/xóa | Người nhận, phê duyệt, thời hạn, trạng thái thu hồi, kết quả dọn dẹp | Payload của tệp và bí mật trong đường dẫn |

Audit log cần chống sửa trái phép, phân quyền đọc và có retention phù hợp. Trạng thái export có thể chứa thông tin nhạy cảm, vì vậy giao diện audit chỉ nên hiện dữ liệu đủ cho nhiệm vụ giám sát.

Nếu file được tải bằng signed URL trực tiếp từ storage, **log ứng dụng phát hành URL không chứng minh file đã được tải**. Muốn biết hành vi truy cập thực tế, cần kiểm tra khả năng thu thập access log phía storage/CDN (nếu có) và liên kết với job ID mà không ghi URL bí mật.

## 10. Lỗi hệ thống và xử lý an toàn

Với export, *fail closed* nghĩa là **không xuất hoặc cung cấp dữ liệu nếu không chứng minh được quyền và các ràng buộc bắt buộc**. Điều này không yêu cầu mọi lỗi đều trả `403`:

| Tình huống | Hành vi thiết kế |
|---|---|
| Không có/không hợp lệ token | Từ chối, thường là `401 Unauthorized` |
| Chủ thể không có quyền export | Từ chối, thường là `403 Forbidden` |
| Metadata tài nguyên/tenant chưa xác minh được | Không bắt đầu export; lỗi an toàn, không tự gán nhãn Public |
| PDP/approval service timeout | Không cho phép mới; phản hồi lỗi hạ tầng phù hợp và ghi sự kiện |
| Worker không áp dụng được cột/tenant/maxRows | Dừng job, không phát hành file |
| Upload object dở dang hoặc thất bại | Không đánh dấu `READY`, dọn bản tạm |
| URL đã hết hạn hoặc bị thu hồi | Từ chối tải; làm mới quyền riêng nếu chính sách cho phép |
| File đã tạo nhưng người yêu cầu mất quyền tải | Không cấp quyền tải mới; thu hồi/xóa theo chính sách |
| Giới hạn quota bị vượt | Không tạo job mới, phản hồi mã lỗi và thông tin phù hợp mà không lộ dữ liệu |

Chú ý trường hợp **TOCTOU**: sau khi PDP cho phép, quyền, dữ liệu hoặc trạng thái job có thể đổi trước lúc thực thi. Cần kiểm soát lại tại ranh giới có hiệu lực, dùng transaction/version khi cập nhật trạng thái và thiết kế cách vô hiệu hóa job đã cấp trước đó.

## 11. Bài tập thiết kế: xuất danh sách khách hàng cho đối tác

**Bối cảnh:** tenant `alpha` muốn xuất danh sách khách hàng để gửi cho một đối tác đối soát. Dataset gồm:

| Trường | Mức nhạy cảm minh họa | Có cần cho đối soát? |
|---|---|---|
| `customer_id` nội bộ | Internal/Confidential tùy khả năng liên kết | Có thể cần mã đối soát riêng |
| `order_id` | Internal/Confidential tùy ngữ cảnh | Có |
| `order_total` | Confidential | Có |
| `customer_email` | Confidential | Không, nếu đối soát theo mã |
| `shipping_address` | Confidential | Không |
| `payment_provider_secret` | Restricted | Tuyệt đối không |

Một nhân viên có `customer.read` muốn tải toàn bộ dữ liệu rồi gửi bằng email cá nhân. Thiết kế phù hợp cần:

1. Yêu cầu quyền `customer.export` hoặc hành động tương đương; với dữ liệu chuyển ra ngoài, cần kiểm tra riêng `export.share_external` và mục đích/đối tác được phê duyệt.
2. Chỉ chọn `order_id`, mã đối soát và `order_total` nếu đủ cho tác vụ; ràng buộc tenant và thời gian được duyệt ở truy vấn nguồn.
3. Áp dụng giới hạn hàng và tổng lượng xuất; luồng phê duyệt với dữ liệu nhạy cảm hoặc số lượng lớn khi chính sách yêu cầu.
4. Tạo file ở storage riêng tư; chia sẻ qua kênh được phép với thời hạn và người nhận xác định, không gửi tới email cá nhân tùy ý.
5. Audit yêu cầu, quyết định, người nhận, số hàng, việc tải/chuyển giao và xóa; kiểm tra khả năng thu hồi, bản sao và retention.

### 11.1. Các ca kiểm thử cần có

| Ca thử | Dữ liệu đầu vào | Kết quả mong đợi |
|---|---|---|
| Đọc được nhưng không có quyền xuất | Có `customer.read`, thiếu `customer.export` | Từ chối |
| Chéo tenant | Principal `alpha` xin export bản ghi `beta` | Không có dữ liệu `beta` trong output |
| Trường cấm | Request thêm `payment_provider_secret` | Bị loại theo policy hoặc từ chối request |
| Dùng metadata giả | Client gửi `classification=PUBLIC` hoặc `tenant=beta` | Server không tin thuộc tính tự khai |
| Quá giới hạn | Export 50.000 hàng khi quota 10.000 | Không tạo hoặc không hoàn tất ngoài scope |
| Tạo nhiều job nhỏ | Liên tiếp 100 job dưới hạn mức từng file | Bị ràng buộc quota tổng và giám sát |
| Xem job người khác | User A đoán ID export của user B | Không xem metadata hoặc tải được |
| Tải sau khi mất quyền | Tài khoản bị thu hồi hoặc tệp hết hạn | Không cấp quyền tải mới |
| Lộ signed URL | Người không có quyền lấy được link đã cấp | Rủi ro được giới hạn bởi scope/TTL; mô hình phải xét hậu quả link bị chia sẻ |
| Worker đọc quá scope | Worker dùng truy vấn thiếu điều kiện tenant | Truy vấn hoặc lớp bảo vệ thứ hai chặn; test phát hiện |
| File tạm | Job lỗi khi upload 70% | Không có file công khai/tải được; bản tạm được dọn |
| CSV formula injection | Tên khách hàng bắt đầu bằng `=` hoặc ký tự tương tự | Xuất dưới dạng dữ liệu văn bản an toàn cho ứng dụng đích |
| PDP không hoạt động | Timeout khi tạo hoặc tải | Không bypass kiểm tra quyền |
| DLP không phát hiện | Tập dữ liệu nhạy cảm dưới dạng nén/biến đổi | Quyền và kiểm soát nguồn vẫn chặn sai phạm |

### 11.2. Câu hỏi phản biện kiến trúc

Một reviewer nên hỏi:

- Tại sao người dùng này **cần export**, thay vì xem kết quả tổng hợp trên màn hình?
- Quyền đọc dữ liệu và quyền tạo bản sao được phân tách như thế nào?
- Giới hạn tenant/row/column được cưỡng chế **ở đâu**, có con đường nào tránh được không?
- File nằm ở đâu khi job hoàn thành, lúc lỗi và lúc hết hạn? Ai có quyền list/download/restore?
- Nếu job tồn tại vài giờ nhưng người dùng bị thu hồi quyền, mỗi giai đoạn sẽ làm gì?
- Khi chia sẻ liên kết tải, ai thật sự có thể sử dụng và cơ chế thu hồi có đáp ứng độ nhạy cảm không?
- Các kênh BI, log, backup, query console, API list và admin có thể xuất dữ liệu bằng đường khác không?
- Có đủ audit để xác định **ai đã thực sự tải hoặc gửi dữ liệu** mà không lưu bí mật trong log không?

## 12. Checklist triển khai

- [ ] Inventory các đường export, egress, log, backup, API bulk, ETL và endpoint vận hành.
- [ ] Có phân loại dữ liệu và xác định data owner, mục đích, người nhận và retention.
- [ ] Có hành động `export`/`share` riêng, kiểm tra chủ thể, tenant, đối tượng, mục đích và phê duyệt.
- [ ] Mặc định từ chối khi metadata/policy/approval không rõ hoặc service phụ thuộc lỗi.
- [ ] Đã giới hạn cột, hàng, thời gian, tenant, dung lượng, tổng quota và concurrency ở server.
- [ ] Worker có workload identity, không nhận user token trong queue; kiểm soát scope và recheck theo chính sách.
- [ ] Tệp nằm trong storage riêng tư, có mã hóa/quản lý khóa, metadata owner/tenant, TTL và xóa bản tạm.
- [ ] Tải/đọc metadata cần kiểm tra quyền riêng; signed URL nếu dùng có TTL ngắn, scope hẹp và kiểm soát rò rỉ.
- [ ] Không log payload, token hoặc URL bí mật; có audit cho quyết định, tạo file, tải, chia sẻ và thu hồi.
- [ ] Đã xử lý CSV/formula injection và các định dạng file có nội dung do người dùng kiểm soát.
- [ ] Có kiểm thử chéo tenant, đoán job ID, mất quyền giữa chừng, lỗi queue/storage/PDP và quota tổng.
- [ ] Có phương án phát hiện xuất bất thường, xử lý sự cố và xác minh bản sao được dọn đúng vòng đời.

## Ghi nhớ

**Data export là một hành động bảo mật riêng**, vì nó biến dữ liệu có kiểm soát thành bản sao có thể rời khỏi hệ thống. Kiểm soát phải bám theo toàn bộ vòng đời, từ khi xin xuất, đọc dữ liệu, tạo file, lưu trữ, tải/chia sẻ đến khi thu hồi và xóa. Hệ thống an toàn **thu hẹp phạm vi mặc định**, xác minh quyền ở từng ranh giới tin cậy, không xuất khi thiếu điều kiện bắt buộc và duy trì khả năng kiểm toán. Đây là cách biến các nguyên tắc thiết kế an toàn thành yêu cầu kiến trúc có thể kiểm tra trước khi triển khai.
