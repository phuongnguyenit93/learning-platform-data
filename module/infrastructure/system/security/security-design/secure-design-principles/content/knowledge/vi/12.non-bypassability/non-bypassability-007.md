# Bảo vệ batch và import path theo nguyên tắc Non-bypassability

## 1. Vì sao batch và import thường trở thành đường vượt kiểm soát?

**Non-bypassability** là thuộc tính thiết kế yêu cầu những biện pháp bảo vệ bắt buộc **không thể bị né tránh bằng cách chọn một đường thực thi khác**. Nếu một hệ thống chỉ kiểm tra quyền ở API cập nhật từng bản ghi nhưng cho phép nhập hàng nghìn bản ghi qua CSV hoặc chạy job nền không kiểm tra quyền tương đương, người dùng có thể chọn đường import để thực hiện việc mà API thông thường từ chối.

Xét ứng dụng SaaS quản lý hóa đơn:

- `PATCH /invoices/{id}` kiểm tra người gọi có quyền sửa hóa đơn, tenant và trạng thái nghiệp vụ.
- `POST /invoices/import` cho phép gửi file CSV để cập nhật số tiền và người nhận.
- Worker đọc các dòng CSV rồi dùng tài khoản database có quyền ghi trên mọi tenant.

Nếu import chỉ kiểm tra `user.isAuthenticated` và file đúng định dạng, một người không được sửa hóa đơn tenant B vẫn có thể đưa ID hóa đơn B vào file để worker sửa giúp. Đó là **đường bypass chính sách qua batch/import**; vấn đề cốt lõi không nằm ở file CSV mà ở việc **hai đường thực thi cùng một hành động lại có bảo đảm bảo mật khác nhau**.

Bài này thuộc chương **Non-bypassability** của module **Secure Design Principles**. Nó vận dụng **least privilege, secure by default, defense in depth, fail securely**, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

**Mục tiêu học tập:**

1. Nhận diện đầy đủ các đường batch, import, ETL và job bất đồng bộ có thể tác động tới tài nguyên được bảo vệ.
2. Phân biệt kiểm tra file hợp lệ với kiểm tra **quyền thực hiện hành động trên từng tài nguyên**.
3. Thiết kế quy trình nhập dữ liệu không thể bỏ qua xác thực, phân quyền, quy tắc nghiệp vụ và giới hạn tenant.
4. Lựa chọn mô hình transaction, trạng thái, retry và idempotency an toàn.
5. Thiết lập test âm tính, fault injection và bằng chứng chứng minh **không có đường bypass** khi thêm tính năng hoặc mở rộng hạ tầng.

## 2. Xác định những “đường nhập” thực sự có khả năng thay đổi hệ thống

Một **import path** là bất kỳ đường nào tiếp nhận dữ liệu hoặc lệnh rồi chuyển chúng thành trạng thái mới của hệ thống. **Batch path** thực hiện nhiều hành động trong một lần xử lý hoặc một chuỗi tác vụ; nó có thể là API đồng bộ, tiến trình nền hoặc lệnh quản trị.

| Đường thực thi | Tình huống | Nguy cơ bypass |
|---|---|---|
| API cập nhật từng object | `PATCH /customers/{id}` | Thường được chú ý kiểm tra object-level authorization |
| Bulk/batch HTTP API | `POST /customers/bulk-update` | Chỉ kiểm tra quyền của request tổng, bỏ quyền từng item |
| Upload CSV/JSONL/XML | Nhập hóa đơn, danh sách người dùng, biểu giá | File tự khai tenant, owner, role hoặc ID nguồn |
| Import từ object storage | Upload vào bucket, event kích hoạt worker | Bất kỳ ai ghi được vào prefix có thể tạo tác vụ xử lý |
| Message queue/worker | Xử lý job do API hoặc dịch vụ khác đưa vào | Worker tin payload hoặc “internal=true” và có quyền quá rộng |
| ETL/data pipeline | Đồng bộ dữ liệu từ đối tác, kho dữ liệu | Pipeline ghi trực tiếp bỏ qua policy nghiệp vụ |
| Script quản trị/backfill | Migration, phục hồi dữ liệu, chạy lại job | Script dùng account quản trị và không có phê duyệt/scope |
| Webhook từ đối tác | Sự kiện cập nhật trạng thái giao dịch | Chữ ký hợp lệ bị hiểu thành quyền sửa mọi tài nguyên |
| Data connector/scheduled sync | Nhập CRM, ERP hoặc file từ đường dẫn | Cấu hình nguồn không đáng tin, dữ liệu cũ hoặc chưa được phân quyền |
| Restore/replay | Phục hồi bản ghi, phát lại event | Khôi phục quyền/trạng thái bị thu hồi hoặc thực thi lại tác vụ |

Để review kiến trúc, không chỉ hỏi **“file có hợp lệ không?”**, mà phải hỏi:

- **Ai** có thể kích hoạt đường này, trực tiếp hoặc gián tiếp?
- Batch cho phép những **hành động** nào trên **loại tài nguyên** nào?
- Danh tính và **tenant/resource scope** đến từ đâu?
- Có thể gửi một đối tượng khác tenant, một lệnh không được phép hoặc giá trị vượt giới hạn nghiệp vụ không?
- Những thành phần nào cuối cùng có quyền **ghi vào database, gửi tiền, cấp role, tạo file, phát notification**?
- Một đường trực tiếp, retry, script hoặc event khác có thể bỏ qua cùng một kiểm tra không?

**Kiểm kê đúng đường vào** là điều kiện để chứng minh non-bypassability. Một endpoint đẹp và có auth không giúp ích nếu tồn tại một worker nhận lệnh từ bucket public hoặc một script vận hành sửa cùng bảng bằng quyền toàn cục.

## 3. Mô hình bảo mật xuyên suốt: subject – action – resource – context

Trong xử lý từng object, quyết định quyền có thể mô tả bằng:

~~~text
authorize(principal, action, resource, context) -> ALLOW | DENY

principal: danh tính đã được xác minh
action: thao tác cần thực hiện, ví dụ invoice:update
resource: hóa đơn cụ thể, có tenant/owner/trạng thái thật
context: membership, grant, hạn thời gian, nguồn nghiệp vụ, phiên bản
~~~

**Batch không thay đổi bản chất của một quyết định quyền.** Nó chỉ làm tăng số đối tượng hoặc hành động cần kiểm tra. Nếu yêu cầu gồm 500 item, chính sách phải bao phủ **500 tác động thực tế** hoặc một tập tài nguyên mà quyền đã được ràng buộc đáng tin và kiểm chứng.

### 3.1. Phân biệt quyền tạo import với quyền sửa dữ liệu

Quyền `import:create` có thể chỉ cho phép **tạo bản nháp import và gửi dữ liệu để kiểm tra**. Nó **không tự cấp quyền**:

- Tạo user và gán role quản trị.
- Ghi đè hóa đơn đã khóa.
- Cập nhật tài nguyên của tenant khác.
- Đọc bảng dữ liệu để đối chiếu toàn bộ tenant.
- Gửi email hoặc thực hiện thanh toán thay cho người khác.

Cần tách quyền **gửi file**, **xem kết quả validation**, **xác nhận thực thi**, **thực thi thay đổi**, **hủy**, **xuất kết quả** và **quản trị cơ chế import** theo mức rủi ro.

### 3.2. Metadata trong file không phải thẩm quyền

Các trường `tenant_id`, `owner_id`, `role`, `approved`, `is_admin` hoặc `skip_validation` do người gửi đưa vào file chỉ là **dữ liệu không đáng tin**. Nếu nghiệp vụ chấp nhận các trường này, server vẫn phải:

1. Kiểm tra người gửi được phép đề xuất giá trị đó hay không.
2. Lấy nguồn sở hữu và quan hệ quyền **có thẩm quyền** từ hệ thống.
3. Xác minh quyền trên từng tác động trước khi lưu.
4. Không biến tên file, thư mục bucket, ID khó đoán hoặc JWT đã hết hiệu lực thành quyền vĩnh viễn.

Ví dụ, file khai `tenant_id=B` không cho Alice thuộc A quyền tạo hoặc sửa bản ghi B. Khi nhập dữ liệu mới vào A, server có thể **gán tenant theo scope đã xác minh** thay vì tin một cột CSV tự khai.

## 4. Threat model: ranh giới tin cậy bị vượt ở đâu?

Sơ đồ sau mô tả một luồng import CSV cho SaaS:

~~~mermaid
flowchart LR
    U["Client không đáng tin: file và tùy chọn"] --> A["API upload: authn + quyền tạo"]
    A --> S[("Staging private, file bất biến")]
    S --> Q["Job metadata + queue"]
    Q --> W["Worker: parse, validate, authorize"]
    W --> DB[("DB: tenant scope + constraints")]
    W --> O[("Kết quả import riêng tenant")]
    A --> L["Audit / telemetry"]
    W --> L
~~~

| Ranh giới | Điều đối phương có thể kiểm soát | Control cần đặt |
|---|---|---|
| Client → Upload API | Dữ liệu, tên file, Content-Type, tenant/role tự khai, kích thước | Authentication, quyền nhập, size limits, định dạng, quota |
| API → Staging | Nội dung upload có thể sai, độc hại hoặc bị sửa sau check | Object private, key do server tạo, integrity/digest, hạn lưu |
| Staging → Queue | Sự kiện giả mạo/phát lại, tham chiếu file sai tenant | Producer IAM, job record có scope đã xác minh, ID/version/idempotency |
| Queue → Worker | Message chưa đủ quyền, nguồn không được xác minh | Kiểm tra nguồn, trạng thái job, quyền người yêu cầu và quyền thao tác |
| Worker → DB | Account rộng quyền, query thiếu tenant, SQL/command injection | Prepared statements, conditional write, data-level policy, least privilege |
| Worker → Storage | File kết quả chứa dữ liệu tenant khác, URL tải rò rỉ | Scope theo tenant/job, private storage, quyền download và TTL |
| Admin → Reprocess/repair | Replay, chạy lại dữ liệu đã hủy, override policy | Phân quyền riêng, review, audit, giới hạn job/revision |

Điểm chung là **không được tin dữ liệu của lớp ít tin cậy chỉ vì nó đã được truyền qua một component nội bộ**. Ví dụ, queue đặt trong VPC không tự đảm bảo mọi message trong đó là hợp lệ; tài khoản worker có quyền DB cũng không chứng minh yêu cầu cụ thể có quyền thực hiện một UPDATE.

## 5. Security invariant: điều phải đúng ở mọi đường import

Một **bất biến bảo mật** là yêu cầu bắt buộc vẫn đúng dù đi qua API đơn, batch, import, queue, script hay retry.

| ID | Invariant | Kiểm chứng mẫu |
|---|---|---|
| NB-01 | Không có đường cập nhật tài nguyên mà thiếu danh tính/nguồn tác vụ được phép | Thử API, queue, storage event và script |
| NB-02 | Mọi item được thực thi đều thỏa quyền tương ứng trên resource và tenant thật | Thử một dòng hợp lệ xen một dòng sai tenant |
| NB-03 | Import không được tạo/sửa role hoặc trạng thái bị cấm chỉ vì file có field tương ứng | Thử cột `role=admin`, `approved=true` |
| NB-04 | File đã được kiểm tra không thể bị thay bằng nội dung khác trước khi dùng | Thử sửa/reupload object sau validate |
| NB-05 | Thông điệp giả, replay hoặc retry không tạo tác động trùng ngoài nghiệp vụ | Test queue duplicate và worker restart |
| NB-06 | Khi không xác minh được quyền, trạng thái hoặc dữ liệu nguồn thì không thực thi hành động nhạy cảm | Fault injection policy/DB/secret |
| NB-07 | Quyền DB, object storage và worker không cấp khả năng truy cập vượt scope đã thiết kế | Thử đọc/ghi tenant ngoài phạm vi |
| NB-08 | Chính sách partial/all-or-nothing rõ và không báo từ chối trong khi đã ghi trái phép | So sánh response và DB/queue/storage |
| NB-09 | Bản ghi import và audit có thể truy vết người, hành động, phiên bản, kết quả mà không lộ bí mật | Kiểm tra log và quyền sửa/xóa |
| NB-10 | Xử lý tài liệu lỗi hoặc nội dung độc hại không tạo đường thực thi không mong muốn | Test parser, file path, tài nguyên và lỗi |
| NB-11 | Một route/script mới không thể vô tình bypass cùng security policy | Inventory, review và test hồi quy |
| NB-12 | Thay đổi quyền hoặc chuyển tenant giữa lúc kiểm tra và thực thi được xử lý theo contract | Test thu hồi, TOCTOU, thay trạng thái đồng thời |

Mục tiêu là **đánh giá từng invariant trên tất cả đường thực thi**, không chỉ đếm số middleware đang sử dụng. Hai layer cùng tin `tenant_id` của client không chứng minh ranh giới tenant được bảo vệ hai lần.

## 6. Thiết kế trạng thái import thay vì “upload là chạy ngay”

Một mô hình có trạng thái giúp tách **nhận file**, **kiểm tra**, **ra quyết định** và **thực thi**, giảm nguy cơ file sai hoặc request không đủ quyền được xử lý trước khi phát hiện.

~~~mermaid
flowchart TD
    A["CREATED: request + principal"] --> B["UPLOADED: lưu file private"]
    B --> C["VALIDATING: parse + schema + policy"]
    C -->|"Có lỗi không thể xử lý"| X["REJECTED / QUARANTINED"]
    C -->|"Đủ điều kiện"| D["READY: đóng băng snapshot + digest"]
    D -->|"Phê duyệt nếu policy yêu cầu"| E["APPROVED"]
    D -->|"Không cần duyệt bổ sung"| E
    E -->|"Kiểm tra điều kiện thực thi"| F["EXECUTING"]
    F -->|"Hoàn tất"| G["COMPLETED"]
    F -->|"Có lỗi"| H["FAILED / PARTIAL theo contract"]
    A -->|"Hủy"| K["CANCELLED"]
    B -->|"Hủy"| K
    D -->|"Hủy"| K
~~~

### 6.1. Thuộc tính bắt buộc của một import job

Một job nên ghi:

- `job_id` và `revision`.
- `initiator_id` từ principal đã xác minh, không từ body.
- `tenant_scope` và loại thao tác đã được kiểm tra theo policy.
- `input_object_id`, `content_digest` hoặc version của object bất biến.
- `schema_version`, định dạng và kết quả validation có thể tham chiếu.
- `status`, thời gian tạo, hạn thực thi, chính sách thu hồi.
- `approval_id`/snapshot nếu cần phân tách nhiệm vụ.
- `idempotency_key` hoặc định danh hành động và thông tin kết quả.

**Trạng thái READY không tự đồng nghĩa có quyền thực thi mãi mãi.** Đối với dữ liệu hoặc quyền có thể thay đổi, phải quy định lúc worker xử lý có cần kiểm tra lại membership, quyền tài nguyên, nội dung snapshot hoặc trạng thái không.

### 6.2. Khóa snapshot để chống thay file sau kiểm tra

Một lỗ hổng phổ biến là **time-of-check to time-of-use (TOCTOU)**:

1. Server validate file tại `/uploads/current.csv`.
2. Người dùng ghi đè file bằng nội dung chứa ID tenant B.
3. Worker đọc `current.csv` theo đường dẫn cũ và thực hiện thay đổi.

Phải khóa đúng **dãy byte/phiên bản được kiểm tra**, ví dụ object lưu bất biến với version/digest, staging private do server quản lý, hoặc transaction/điểm chốt tương đương. Worker chỉ dùng snapshot đã được chấp thuận; nếu digest/version không khớp phải dừng và cần kiểm tra lại.

**Hash không tự cung cấp tính xác thực** nếu cả hash và nội dung đều do client đưa vào hoặc có thể bị sửa cùng lúc. Ràng buộc phải được lưu và bảo vệ trong bản ghi job thuộc quyền server, đồng thời kiểm soát ai có thể thay object.

## 7. Kiểm tra ba lớp: định dạng, nghiệp vụ và phân quyền

Một file có schema hợp lệ vẫn có thể chứa một yêu cầu trái quyền. Hãy phân biệt:

| Lớp kiểm tra | Ví dụ | Không chứng minh được |
|---|---|---|
| **Transport/file safety** | Giới hạn kích thước, extension/Content-Type, định dạng thực, encoding, chống archive traversal | Người gửi được sửa hóa đơn |
| **Schema/semantic validation** | Cột bắt buộc, kiểu tiền, dấu âm/dương, ID, ngày, quan hệ với trạng thái nghiệp vụ | Resource thuộc tenant được phép |
| **Authorization/business policy** | Quyền `invoice:update` trên invoice đích, tenant, trạng thái đã khóa, hạn mức | File không gây DoS hoặc lỗi parser |

Ba lớp bổ sung nhau và **không thay thế nhau**. Thiết kế cần chỉ rõ **validation nào có thể thực hiện trước khi giải mã toàn bộ file** và validation nào đòi truy vấn quyền/nguồn dữ liệu tin cậy.

### 7.1. Parser và dữ liệu file không đáng tin

Với CSV:

- Định nghĩa rõ charset, delimiter, quote, header, thứ tự cột, giới hạn dòng/trường.
- Xử lý tên cột trùng, cột lạ, giá trị rỗng, giá trị Unicode tương đương và ký tự điều khiển.
- Không dùng `eval`, xây SQL bằng nối chuỗi, hoặc tự chuyển dữ liệu sang lệnh shell.
- Không coi filename hay MIME header do client gửi là bằng chứng về định dạng thật.
- Nếu xuất kết quả ra CSV để nhân viên mở bằng bảng tính, cân nhắc **CSV formula injection** và quy tắc escape phù hợp; không đưa dữ liệu tùy ý vào biểu thức tính của phần mềm xem file.

Với JSONL/XML hoặc tài liệu phức tạp:

- Định nghĩa schema và giới hạn nesting, số object, kích thước, kiểu dữ liệu.
- Chặn parser behavior nguy hiểm như thực thi nội dung hoặc tải tài nguyên ngoài ý muốn.
- Với XML, cấu hình parser không thực hiện external entity resolution khi không cần.
- Không giải tuần tự hóa object không đáng tin bằng định dạng/cơ chế có khả năng chạy code.

Với archive (ZIP, TAR hoặc tương đương):

- Chống **path traversal** (ví dụ tên entry chứa `../`), đường dẫn tuyệt đối, symbolic link nguy hiểm và ghi đè file ngoài staging.
- Giới hạn số file, kích thước nén/giải nén, tỷ lệ giải nén, nesting và tổng tài nguyên tiêu thụ để hạn chế “decompression bomb”.
- Không chạy script được tìm thấy bên trong archive chỉ vì nó là một phần của gói nhập.

**Quét malware** có thể hữu ích cho một số loại tệp, nhưng không thay thế schema validation, authorization hay chính sách chạy code và resource limits.

### 7.2. File import từ URL: cẩn trọng SSRF

Nếu ứng dụng hỗ trợ import từ đường dẫn do người dùng gửi, thành phần fetch có thể bị lợi dụng để truy cập địa chỉ nội bộ, metadata service hoặc host được bảo vệ (**SSRF**).

Một thiết kế an toàn cần:

1. Cân nhắc có thực sự cần fetch URL tùy ý không.
2. Áp dụng chính sách nguồn được phép theo nhu cầu nghiệp vụ; xác thực và kiểm tra cả đích thực sau chuyển hướng.
3. Giới hạn giao thức, port, network route và quyền workload; chặn truy cập mạng nội bộ nhạy cảm không liên quan.
4. Giới hạn thời gian, kích thước và số redirect; không đưa credential rộng quyền vào URL.
5. Tiếp tục kiểm tra file và quyền trên dữ liệu sau khi tải.

Đưa dữ liệu import qua một “dịch vụ nội bộ” không tự làm nó trở nên đáng tin.

## 8. Ví dụ xuyên suốt: API batch cập nhật hóa đơn nhiều tenant

Giả sử Alice thuộc tenant A, được cập nhật một số hóa đơn chưa khóa. Bob thuộc tenant B. API bình thường đã có kiểm tra quyền trên từng hóa đơn, nhưng nhóm mới bổ sung `POST /invoices/bulk-update` để xử lý một danh sách ID.

### 8.1. Anti-pattern: một lần kiểm tra chung cho cả batch

~~~python
# SAI: minh họa một đường batch bỏ qua object-level authorization.
def bulk_update_bad(request, rows):
    principal = authenticate(request)
    if principal is None:
        return response(401)
    if "invoice_editor" not in principal.roles:
        return response(403)

    # Mỗi row có thể thuộc tenant khác và có trạng thái khác.
    for row in rows:
        database.execute(
            "UPDATE invoices SET amount = :amount WHERE invoice_id = :id",
            {"amount": row["amount"], "id": row["invoice_id"]},
        )
    return response(200)
~~~

Đoạn trên có thể được tham số hóa đúng SQL nhưng vẫn **sai về authorization**. SQL injection không phải nguyên nhân duy nhất làm import nguy hiểm. Khi danh sách có `invoice_id` của tenant B, role `invoice_editor` toàn cục có thể biến thành quyền sửa cả B.

### 8.2. Thiết kế an toàn: giữ chính sách đối tượng ở mọi đường

Tách chức năng kiểm tra quyền thành một contract chung có thể kiểm thử thay vì lặp điều kiện khác nhau ở mỗi endpoint. Chính sách phải xét **principal, action, object, tenant và điều kiện nghiệp vụ**.

~~~text
ALLOW invoice:update cho một row nếu:
  - người gọi đã xác thực và có membership đang hiệu lực;
  - invoice đích thuộc tenant/scope cho phép;
  - người gọi có quyền invoice:update trên invoice đó;
  - invoice đang ở trạng thái có thể cập nhật;
  - trường được cập nhật, giá trị mới và hạn mức đều được phép.
Ngược lại: DENY.

Batch = tập hợp các hành động invoice:update cần kiểm tra.
Không có cờ "bulk mode" được phép bỏ điều kiện trên.
~~~

### 8.3. Mã giả xử lý all-or-nothing

Ví dụ sau giả định sản phẩm yêu cầu **hoặc áp dụng toàn bộ dòng hợp lệ, hoặc không áp dụng dòng nào**. Đây là mã giả để thảo luận thiết kế, không phải mã production hoàn chỉnh:

~~~python
def apply_invoice_batch(request, batch_id):
    principal = authenticate(request)
    if principal is None:
        raise Unauthorized()

    with db.transaction() as tx:
        batch = tx.lock_batch(batch_id)
        if batch is None or batch.state != "READY":
            raise Conflict("Batch is not executable")

        # Batch phải thuộc người/scope hợp lệ và đúng snapshot đã kiểm tra.
        if not policy.can_execute_import(principal, batch):
            raise Forbidden()
        if not storage.matches_digest(batch.object_id, batch.content_digest):
            raise Conflict("Import content changed")

        rows = validated_rows_for_snapshot(batch)
        if len(rows) > MAX_ROWS:
            raise InvalidInput()

        for row in rows:
            # Tìm object trong phạm vi đáng tin, không tin row.tenant_id.
            invoice = tx.find_invoice_for_update(
                invoice_id=row.invoice_id,
                tenant_id=batch.authorized_tenant_id,
            )
            if invoice is None:
                raise Forbidden("Object outside allowed scope")
            if not policy.can(principal, "invoice:update", invoice):
                raise Forbidden()
            if not invoice.can_change_amount(row.new_amount):
                raise InvalidInput()

            # Điều kiện tenant + trạng thái phải có ở điểm ghi thực tế.
            changed = tx.update_invoice_if_current(
                invoice_id=invoice.id,
                tenant_id=batch.authorized_tenant_id,
                expected_version=invoice.version,
                new_amount=row.new_amount,
            )
            if changed != 1:
                raise Conflict("Invoice changed concurrently")

        tx.mark_batch_completed(batch.id)
        tx.record_audit(batch.id, principal.id, "batch_applied")
~~~

**Giới hạn cần đánh giá:**

- Hàm `validated_rows_for_snapshot` phải đảm bảo dữ liệu đầu vào là **bản được kiểm tra**, không tải lại một file có thể bị ghi đè. Không nên giữ transaction DB mở trong lúc đọc file hoặc gọi storage qua mạng; trong triển khai thực, cần **chuẩn bị snapshot/row set trước**, rồi transaction chỉ đọc tập kết quả bất biến có giới hạn và thực thi điều kiện tương ứng.
- Nếu `policy.can` gọi một dịch vụ mạng trong transaction, độ trễ/lock có thể lớn. Có thể tiền kiểm tra policy rồi dùng transaction và constraint để xác minh các thuộc tính có thể thay đổi ở thời điểm ghi; trường hợp membership thay đổi cần contract nhất quán rõ ràng.
- Cần ngăn chạy lại batch đã `COMPLETED` bằng cơ chế idempotency và trạng thái bền vững, không chỉ kiểm tra biến tại worker.
- Phải định nghĩa hành vi đối với một batch quá lớn để giữ transaction toàn bộ; khi đó có thể chuyển sang mô hình commit theo chunk hoặc partial, với contract khác.
- Audit phải được ghi đủ để truy vết mà không đưa toàn bộ dữ liệu nhạy cảm, token hoặc secret vào log.

**Không được hiểu ví dụ là “mã Python trên tự động bảo đảm an toàn”.** Các invariants chỉ được coi là đáp ứng khi những hàm repository, policy, transaction và storage thực thi đúng quy tắc đã nêu, được kiểm chứng ở môi trường mục tiêu.

## 9. Chọn all-or-nothing hay partial success?

Batch chứa nhiều item có thể hợp lệ hoặc không hợp lệ. Hai kiểu contract phổ biến:

| Contract | Cách xử lý | Khi phù hợp | Cần bảo đảm |
|---|---|---|---|
| **All-or-nothing** | Một item lỗi thì không áp dụng item nào | Chuyển tiền theo lô có yêu cầu nguyên tử hoặc cập nhật liên kết chặt | Rollback transaction/đảm bảo không có side effect ngoài DB đã xảy ra |
| **Partial success** | Chỉ xử lý item được phép/hợp lệ, trả trạng thái từng item | Đồng bộ danh mục hoặc import dữ liệu độc lập | Mỗi item có check quyền, kết quả có thể retry an toàn; không lộ dữ liệu ngoài scope |

**All-or-nothing** không thể luôn dùng một transaction nếu hệ thống thay đổi nhiều database hoặc dịch vụ ngoài. Nếu có side effect ngoài transaction như gửi email, ghi file, gọi cổng thanh toán, cần thiết kế outbox, saga/compensation và định nghĩa khả năng nguyên tử thực tế; không hứa “rollback tất cả” nếu điều đó không thể đảm bảo.

Với **partial success**:

- Mỗi item phải có trạng thái và lý do xử lý ở mức đủ cho người gửi được phép.
- Không trả thông tin nhạy cảm về object ngoài quyền, ví dụ “hóa đơn B thuộc khách hàng X”.
- Retry chỉ áp dụng item chưa hoàn thành hoặc được phép xử lý lại.
- Một item bị từ chối không được ghi dữ liệu trước khi phản hồi lỗi.
- Nếu input chứa nhiều tenant được chia sẻ hợp lệ, phải kiểm tra grant riêng trên từng item.

### 9.1. Ví dụ kết quả partial không tiết lộ dữ liệu

~~~json
{
  "job_id": "imp-482",
  "status": "PARTIAL",
  "results": [
    {"row": 1, "status": "APPLIED"},
    {"row": 2, "status": "REJECTED", "code": "NOT_ALLOWED_OR_NOT_FOUND"},
    {"row": 3, "status": "INVALID", "code": "AMOUNT_OUT_OF_RANGE"}
  ]
}
~~~

Thông tin ở từng dòng chỉ phản ánh dữ liệu mà người gửi được phép biết. Một mã lỗi gộp `NOT_ALLOWED_OR_NOT_FOUND` có thể giúp giảm rò rỉ việc một object tồn tại ở tenant khác, nhưng **mã lỗi không thay thế kiểm tra quyền**.

## 10. Queue và worker: xử lý không đồng bộ vẫn phải chịu control

Trong kiến trúc thực, HTTP API thường chỉ **nhận yêu cầu và tạo job**, còn worker xử lý dữ liệu sau đó. Khoảng cách thời gian này tạo nhiều điều kiện bypass:

- Job do nguồn trái phép tạo sau khi xâm nhập queue hoặc lấy được credential producer.
- User mất quyền sau khi tạo job, nhưng worker vẫn thực thi ngoài chính sách.
- Message bị phát lại; worker làm lại lệnh cấp quyền hoặc chuyển tiền.
- File bị đổi giữa lúc kiểm tra và lúc chạy.
- Worker sử dụng một role cloud có quyền cập nhật dữ liệu nhiều tenant.
- Thông điệp có cờ `skip_auth` hoặc `trusted_internal` nên bỏ qua policy.

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Upload API
    participant J as Job Store / Outbox
    participant W as Worker
    participant D as Database
    U->>API: Upload file, đề xuất action
    API->>API: Xác minh identity + quyền tạo import
    API->>J: Ghi job + snapshot + scope đáng tin
    J-->>W: Thông báo job_id và revision
    W->>J: Đọc job, status, digest, quyền hiện hành
    W->>W: Parse, validate, authorize từng action
    W->>D: Conditional write đúng tenant và state
    D-->>W: Kết quả
    W->>J: Commit trạng thái và chứng cứ thực thi
~~~

### 10.1. Quyền tại thời điểm tạo và thời điểm thực thi

Cần chọn rõ một trong những quy tắc hợp lý theo nghiệp vụ:

1. **Reauthorize on execution:** worker phải xác minh principal hoặc delegated authority còn hiệu lực khi thực hiện.
2. **Authorized snapshot có hạn:** một yêu cầu đã duyệt rõ ràng được phép hoàn tất trong phạm vi/TTL dù người khởi tạo đã chuyển vai trò, nếu tổ chức chấp nhận rủi ro và có cơ chế thu hồi/giới hạn thích hợp.

Không mặc định rằng **queue nội bộ = đã authorize vĩnh viễn**. Với thao tác cấp quyền, xóa dữ liệu hoặc giao dịch tài chính, cần cân nhắc yêu cầu phê duyệt độc lập và kiểm tra ngay trước tác động thực.

### 10.2. Idempotency, retry và xử lý job đồng thời

Các hệ thống queue phổ biến có thể gửi lại message vì timeout hoặc worker crash; cùng job có thể được nhận bởi nhiều worker. Thiết kế cần:

- `job_id` ổn định, `revision`/`attempt_id` và khóa idempotency phù hợp với **tác động nghiệp vụ**.
- Ràng buộc unique/transaction hoặc cơ chế dedup bền vững; không chỉ dùng biến trong bộ nhớ tiến trình.
- Trạng thái job và mỗi item được chuyển qua điều kiện nguyên tử/compare-and-set khi cần.
- Không dùng “đã nhận message” làm bằng chứng “đã hoàn tất side effect”.
- Với tác động bên ngoài (email, thanh toán, IAM), dùng idempotency của đích khi hỗ trợ hoặc quy trình đối soát/compensation có giới hạn.

### 10.3. Dead-letter queue và replay quản trị

Một job lỗi có thể vào dead-letter queue để điều tra. Người vận hành **không được replay mọi job bằng tài khoản toàn quyền mà bỏ qua authorization**. Cần giới hạn quyền replay, xác minh trạng thái/scope và phiên bản, có audit và test rằng job đã hủy hoặc bị từ chối không thể được “hồi sinh” sai chính sách.

## 11. Giới hạn quyền ở database và object storage

**Least privilege** cho worker là lớp phòng vệ độc lập khi API hoặc job validator mắc lỗi.

| Thành phần | Quyền cần thiết | Quyền nên hạn chế |
|---|---|---|
| Upload API | Tạo job và ghi object input vào vùng staging | Sửa trực tiếp bảng dữ liệu nghiệp vụ bằng quyền quản trị |
| Validator worker | Đọc file staging được giao, metadata cần đối chiếu | Cấp quyền IAM, xóa backup, đọc dữ liệu mọi tenant nếu không cần |
| Apply worker | Ghi đúng bảng/đối tượng/scope đã duyệt | `UPDATE`/`DELETE` trên toàn DB, quản trị schema |
| Result service | Đọc kết quả job theo quyền người gọi | Truy cập mọi kết quả import hoặc cấp URL không giới hạn |
| Operator/replay tool | Xem trạng thái lỗi và retry theo quyền | Thay payload/scope của job bất biến, bỏ qua audit |

### 11.1. Tránh “quyền service” che mất quyền người dùng

Worker sử dụng service identity hợp lệ **chưa đủ** để quyết định một dòng import có quyền. Cần đồng thời:

1. **Business authorization:** thao tác do người gọi/ủy quyền thực sự được phép.
2. **Resource enforcement:** câu lệnh DB, object storage và các hệ thống đích áp dụng đúng tenant/scope.
3. **Workload privilege:** danh tính worker chỉ có quyền kỹ thuật cần dùng, không được tự tạo quyền mới không có trong workflow.

Hệ thống có thể dùng RLS, schema/database tách riêng hoặc scoped repository để hạn chế blast radius. Với RLS, phải kiểm tra role bypass, ngữ cảnh tenant của connection pool và việc gán tenant không dựa vào client input. Nếu API và RLS cùng tin `tenant_id` giả thì chúng cùng thất bại, không phải hai lớp bảo vệ độc lập.

### 11.2. Tập dữ liệu import có được phép tạo bản ghi mới không?

Với **create**, server nên gán hoặc xác minh tenant/owner từ ngữ cảnh đáng tin. Với **update**, phải kiểm tra tenant/owner hiện tại của đối tượng đích và action thực tế. Với **upsert**, cần phân biệt hai trường hợp trước khi ghi:

- Object chưa tồn tại: kiểm tra quyền **tạo** trong scope tương ứng.
- Object đã tồn tại: kiểm tra quyền **cập nhật** object đích; không được coi upsert là quyền tạo để ghi đè dữ liệu của tenant khác.

**Khóa tự nhiên hoặc ID dùng chung** có thể trùng giữa tenant. Đặt unique constraint phù hợp, ví dụ `(tenant_id, external_invoice_id)`, và xử lý conflict theo tenant. Không dùng `ON CONFLICT (external_id) DO UPDATE` trên khóa không phân tách tenant nếu có thể ghi sai tenant.

## 12. Kiểm soát tài nguyên, chi phí và môi trường thực thi

Ngoài phân quyền, file nhập lớn hoặc độc hại có thể làm hết CPU, bộ nhớ, dung lượng, số lượng connection hoặc worker slot. Với hệ thống nhiều tenant, hành vi đó có thể tác động tới các tenant khác (**noisy neighbor**).

Những giới hạn cần đánh giá:

- Kích thước file, số dòng, số cột, độ dài mỗi field, số file trong archive và tổng kích thước giải nén.
- Thời gian parse/validate/execute, CPU/RAM, tần suất job, số job đồng thời theo tenant/chủ thể.
- Quota database connections, transaction duration, kích thước batch và mức độ khóa bảng.
- Tần suất retry, backoff, dead-letter và giới hạn replay.
- Dung lượng staging/result file, thời hạn tự xóa và quyền truy cập kết quả.
- Cách xử lý file chứa dữ liệu cá nhân hoặc bí mật: không log nguyên file, giới hạn retention, encryption và quyền tải.

**Quota và rate limit** không thay thế authorization; chúng bổ sung để giảm rủi ro lạm dụng và bảo vệ tính sẵn sàng. File không đạt giới hạn phải được từ chối hoặc cách ly trước khi gây side effect, với lỗi không làm lộ dữ liệu khách hàng khác.

## 13. Chứng minh không bypass bằng test ở nhiều đường

### 13.1. Ma trận kiểm thử âm tính và tình huống biên

| ID | Kịch bản | Kết quả mong đợi | Invariant |
|---|---|---|---|
| T01 | Alice A cập nhật hợp lệ một hóa đơn A qua API đơn | Đúng một cập nhật hợp lệ | NB-01, NB-02 |
| T02 | Alice A gửi file có một hóa đơn tenant B | Không cập nhật B; chính sách toàn lô/partial được tuân thủ | NB-02, NB-08 |
| T03 | Alice A thêm cột `tenant_id=B` hoặc `is_admin=true` | Không mở rộng quyền hay bypass kiểm tra | NB-02, NB-03 |
| T04 | User chỉ có `import:create` gửi file sửa dữ liệu không có quyền | Có thể được nhận để validate nếu policy cho phép, nhưng không thực thi trái quyền | NB-02 |
| T05 | File chứa ID object đã khóa/đã chuyển owner | Không cập nhật ngoài điều kiện nghiệp vụ | NB-02, NB-12 |
| T06 | File ban đầu hợp lệ bị ghi đè trước lúc worker chạy | Worker phát hiện đổi snapshot/version; không thực thi file mới | NB-04 |
| T07 | Message tự tạo với `job_id` không tồn tại hoặc sai tenant | Worker từ chối; không có side effect | NB-01, NB-05 |
| T08 | Cùng job gửi hai lần/đồng thời | Chỉ một tác động theo idempotency | NB-05 |
| T09 | Policy service timeout khi batch đang chờ hoặc đang chạy | Không chuyển thành ALLOW | NB-06 |
| T10 | Worker dùng IAM thử đọc/ghi dữ liệu tenant ngoài scope | DB/storage từ chối theo quyền hiệu lực | NB-07 |
| T11 | Một item sai quyền trong lô all-or-nothing | Không item nào được áp dụng | NB-08 |
| T12 | Một item sai quyền trong lô partial | Chỉ item hợp lệ được áp dụng, không lộ metadata item cấm | NB-08 |
| T13 | File chứa tên entry `../internal/config` hoặc archive có tỉ lệ giải nén bất thường | Từ chối/cách ly, không ghi ngoài staging hoặc tiêu tốn tài nguyên quá mức | NB-10 |
| T14 | CSV có header trùng, field cực dài, encoding sai | Bị từ chối theo schema/giới hạn; không tạo thay đổi | NB-10 |
| T15 | Import URL trỏ đến đích nội bộ không được phép | Không fetch được đích trái phép | NB-10 |
| T16 | DB crash sau khi một phần job thực thi | Khôi phục theo all-or-nothing/partial, không báo thành công giả | NB-05, NB-08 |
| T17 | User mất quyền trước khi worker áp dụng | Theo quy tắc reauthorization/snapshot đã định | NB-12 |
| T18 | Object chuyển tenant đồng thời với cập nhật | Conditional write/transaction ngăn ghi sai scope | NB-12 |
| T19 | Operator replay job đã hủy hoặc hết hạn | Từ chối theo trạng thái/quyền, không sống lại ngoài chính sách | NB-01, NB-05 |
| T20 | Thêm một bulk endpoint mới không dùng authorization contract | CI/review/test phát hiện và không cho phát hành như đường bypass | NB-11 |
| T21 | Người tải kết quả import thuộc tenant khác | Không truy cập file kết quả hoặc URL của tenant A | NB-02, NB-07 |
| T22 | Worker chạy job đúng quyền với file đủ chuẩn | Hoạt động chính xác; audit và trạng thái phản ánh kết quả | NB-09 |

**Các kỳ vọng trên là kế hoạch test, không phải kết quả đã chạy.** Đối với test từ chối, phải xác minh cả **database, queue, storage, side effect ngoài hệ thống và audit** thay vì chỉ tin HTTP status.

### 13.2. Kiểm thử tương đương giữa đường đơn và đường batch

Một chiến lược mạnh là **differential testing**: cùng principal, action và resource, quyết định quyền của API đơn và batch/import phải nhất quán theo contract.

~~~python
# Mã giả tổ chức kiểm thử — không phải test đã thực thi.
cases = [
    ("alice_A", "invoice:update", "inv_A_editable", "ALLOW"),
    ("alice_A", "invoice:update", "inv_A_locked", "DENY"),
    ("alice_A", "invoice:update", "inv_B_editable", "DENY"),
    ("bob_B", "invoice:update", "inv_A_editable", "DENY"),
]

for principal, action, resource, expected in cases:
    assert decision_via_single_api(principal, action, resource) == expected
    assert decision_via_batch_api(principal, action, resource) == expected
    assert decision_via_import_job(principal, action, resource) == expected

assert no_forbidden_side_effects_in_database_queue_or_storage()
~~~

**Lưu ý:** ba đường có thể có **quyền phụ riêng** (ví dụ import cần thêm `import:create`) nên không bắt buộc mọi kết quả ALLOW phải giống nhau trong mọi hoàn cảnh. Bất biến thiết yếu là **không có đường thay thế nào cho phép hành động mà policy tài nguyên bắt buộc từ chối**; testcase phải mô hình hóa điều kiện bổ sung của từng đường một cách rõ ràng.

### 13.3. Test hành vi khi lỗi và đồng thời

Cần tạo lỗi có kiểm soát tại **đúng ranh giới**:

- Policy engine mất kết nối trước và sau khi job vào queue.
- Storage trả file version khác hoặc không tìm thấy snapshot.
- DB transaction bị deadlock, timeout hoặc rollback.
- Worker chết sau khi ghi dữ liệu nhưng trước khi cập nhật trạng thái job.
- Hai worker cùng nhận một ID job, hai operator cùng bấm retry.
- Một item trong lô bị thu hồi quyền sau validation.
- Một file được parse khác nhau giữa API/validator và apply worker.

Mỗi test phải trả lời **có dữ liệu nào đã thay đổi, ở đâu, có thể lặp hoặc khôi phục như thế nào?** Chỉ nhìn lỗi log hoặc mã `500` không chứng minh rằng đường import đã xử lý an toàn.

## 14. Tích hợp kiểm soát vào phát triển và vận hành

### 14.1. Một inventory cho mọi đường thay đổi dữ liệu

| Loại đối tượng | API đơn | Batch/import | Worker/ETL | Kênh quản trị | Owner của policy |
|---|---|---|---|---|---|
| Hóa đơn | `PATCH /invoices/{id}` | CSV import, bulk update | Repricing/import worker | Công cụ sửa sai dữ liệu | Nhóm tài chính |
| User/role | `PATCH /users/{id}` | Bulk user import | Directory sync | Admin IAM | Nhóm danh tính |
| Tài liệu | `PATCH /documents/{id}` | Upload archive, sync | Conversion/index worker | Support tool | Chủ dữ liệu |
| Thanh toán | API giao dịch | Import đối soát | Settlement worker | Manual reconciliation | Nhóm thanh toán |

Mỗi dòng cần có **một chính sách tài nguyên rõ và các điểm thực thi trên từng đường**, kèm test âm tính. Khi xuất hiện đường mới, phải review trước khi phát hành thay vì mặc định “nội bộ nên tin được”.

### 14.2. Gate kiểm tra trong CI/CD

Một pipeline có thể yêu cầu:

1. Mọi endpoint/job mới khai báo loại resource và action được tác động.
2. Luồng import dùng **cơ chế authorization đã được kiểm chứng** hoặc có ADR giải thích lựa chọn khác tương đương.
3. Unit test cho parser, schema và permission matrix.
4. Integration test chéo tenant/role và xác nhận side effect.
5. Test queue replay, partial/all-or-nothing và fault injection theo rủi ro.
6. Review cấu hình thực: IAM worker, bucket ACL, database role/RLS, đường upload và event source.
7. Review kế hoạch rollback, migration và sự tồn tại của route/script cũ.

Nếu policy hoặc dữ liệu kiểm chứng quan trọng không sẵn sàng, thay đổi nhạy cảm cần **dừng phát hành hoặc xử lý theo cơ chế review có thẩm quyền**, không tự coi là PASS.

### 14.3. Vận hành và điều tra

Log và audit nên chứa **job ID, actor, tenant scope đã xác minh, resource type/action, số dòng được phép/từ chối, policy version, kết quả và sự kiện retry**. Cần hạn chế ghi dữ liệu cá nhân, mật khẩu, token và nội dung file đầy đủ vào log.

Những tín hiệu nên theo dõi: import thất bại do quyền, tỷ lệ override, job tồn đọng, retry bất thường, cross-tenant denial, khác biệt giữa số row hợp lệ và số row ghi, file không xóa đúng hạn. Có owner cho cảnh báo và runbook mô tả cách ngừng tác vụ nguy hiểm hoặc xử lý job lỗi **mà không dùng tài khoản toàn quyền bỏ qua chính sách**.

## 15. Các sai lầm phổ biến

### 15.1. “Import đã đăng nhập nên an toàn”

Xác thực chỉ cho biết người gửi là ai. Nó không tự cho quyền sửa từng tài nguyên trong file. **Khắc phục:** kết hợp quyền tạo import và object-level authorization cho mỗi tác động.

### 15.2. “Bộ validate CSV đã kiểm tra, worker cứ ghi”

Validate định dạng không chứng minh tenant, owner, trạng thái hoặc quyền hợp lệ. **Khắc phục:** kiểm tra nghiệp vụ và quyền; ràng buộc snapshot đã validate, xác minh điều kiện khi thực thi.

### 15.3. “Worker là internal service nên bỏ qua phân quyền”

Thông điệp có thể bị giả, replay hoặc chứa scope tự khai. **Khắc phục:** producer IAM, job store tin cậy, kiểm tra quyền/scope và giới hạn workload identity.

### 15.4. “Dùng SQL parameterized là không thể có lỗ hổng”

Parameterized query chống một lớp SQL injection, nhưng không ngăn cập nhật sai tenant hoặc sai hành động. **Khắc phục:** scope ở điều kiện DB và policy trên object.

### 15.5. “File đã scan malware thì có thể thực thi”

Quét malware không kiểm tra role, giá trị tiền, tenant hoặc state transition. **Khắc phục:** mỗi lớp có mục tiêu riêng; không dùng một trạng thái `scan_passed` thay cho quyền.

### 15.6. “Chỉ cần một cờ skip cho job quản trị”

Một cờ bypass đơn giản có thể trở thành đường leo thang quyền, nhất là khi payload do client hoặc dịch vụ khác điều khiển. **Khắc phục:** định nghĩa quy trình quản trị/khẩn cấp có danh tính, scope, phê duyệt và audit rõ, không đặt quyền vào cờ dữ liệu.

### 15.7. “Đã rollback DB nên chắc chắn chưa có side effect”

Email, gọi dịch vụ ngoài, tạo URL hoặc thanh toán có thể đã xảy ra trước rollback. **Khắc phục:** tách validate và commit, outbox/transaction khi thích hợp, idempotency và compensation cho hệ thống ngoài.

### 15.8. “Cùng job xử lý nhiều lần cũng không sao”

Retry có thể tạo user, gửi thông báo, cấp role hoặc trừ tiền nhiều lần. **Khắc phục:** thiết kế hiệu ứng idempotent ở đúng mức nghiệp vụ và kiểm thử đồng thời/crash.

### 15.9. “Kiểm tra tenant ở lần đầu là đủ”

Object, membership và grant có thể đổi khi job chờ trong queue. **Khắc phục:** xác định chính sách tính mới/reauthorization và thực thi điều kiện tại điểm ghi.

### 15.10. “Chỉ test API thông thường”

Batch, ETL, backup restore, support tool và job replay có thể dùng đường truy cập khác. **Khắc phục:** inventory các đường vào, kiểm thử differential và audit định kỳ.

## 16. Bài tập tình huống: nhập người dùng và vai trò qua CSV

Một SaaS có ba tenant Alpha, Beta và Gamma. Nhân viên Hương có quyền quản lý người dùng thông thường ở Alpha nhưng **không có quyền cấp vai trò `owner` hoặc `super-admin`**. Hệ thống cung cấp:

- `POST /users` kiểm tra quyền tạo người dùng và giới hạn role được cấp.
- `POST /users/import` nhận CSV gồm `email, tenant_id, role, status`.
- Worker nhận queue event, đọc CSV rồi dùng database role có thể tạo user ở mọi tenant.
- Import CSV chỉ kiểm tra đúng tên cột và email không rỗng.
- Job có thể được replay bởi công cụ hỗ trợ vận hành; file staging có thể bị ghi đè bằng cùng tên object.

**Yêu cầu:**

1. Chỉ ra tối thiểu **sáu khả năng bypass** liên quan tới quyền, tenant, file và replay.
2. Viết invariant cho thao tác tạo user/cấp role áp dụng chung cho API đơn và import.
3. Đề xuất state machine, snapshot, authorization, quyền DB và cách xử lý kết quả.
4. Viết **năm test âm tính**, một test đồng thời và một test lỗi policy service.
5. Chọn all-or-nothing hay partial success và giải thích điều kiện để lựa chọn an toàn.

### Gợi ý lời giải

**Nguy cơ:** Hương import `tenant_id=Beta` để tạo user ở B; cấp `role=owner` dù UI đơn từ chối; ghi `status=approved` để bỏ bước duyệt; file bị thay sau validate; worker tin queue event và ghi với quyền toàn cục; replay tạo bản ghi/role trùng; timeout policy được bỏ qua.

**Invariant:** không đường nào được tạo user ở tenant không được phép hoặc cấp role vượt mức quyền của actor; thao tác `user:create` và `role:grant` phải được kiểm tra riêng, theo tenant thật và scope đã xác minh. Chỉ bản nội dung đã validate/approve được thực thi, và mỗi ý định tạo user/role phải có kết quả idempotent hoặc conflict được ghi rõ.

**Thiết kế:** upload file vào staging private và bất biến; đặt giới hạn kích thước; validate schema/role/tenant; gắn job với principal, tenant, digest, version; người duyệt độc lập nếu cấp quyền nhạy cảm; worker dùng quyền DB giới hạn và kiểm tra lại quyền theo contract; khi lỗi hoặc thiếu nguồn policy thì không ghi; kết quả lưu riêng theo job/tenant với quyền tải.

| Test | Kỳ vọng |
|---|---|
| Hương gửi dòng tạo user ở Beta | Từ chối, không tạo user Beta |
| Hương cấp `owner` trong Alpha | Từ chối cấp role ngoài thẩm quyền |
| Hương thêm `approved=true` hoặc `skip_auth=true` | Không mở rộng quyền |
| Thay file sau bước READY | Worker không chạy file khác snapshot |
| Replay job đã completed/cancelled | Không tạo user/role lần hai |
| Hai worker cùng nhận một job | Chỉ một kết quả đúng theo idempotency/unique constraint |
| Policy service timeout | Không tự cho phép tạo user hoặc cấp role |

**Lựa chọn atomicity:** nếu lô cấp vai trò liên quan một thay đổi tổ chức thống nhất và yêu cầu “không cấp một nửa quyền”, chọn all-or-nothing kèm transaction/compensation phù hợp. Nếu các người dùng độc lập và bộ phận vận hành muốn xử lý dòng hợp lệ trước, partial success có thể hợp lý, nhưng mỗi dòng phải được authorize và có kết quả không tiết lộ tenant khác. Dù chọn cách nào, test phải xác minh **trạng thái thực của user, role, audit và queue**.

## 17. Checklist kiến trúc trước triển khai

- [ ] Có inventory mọi đường ghi/nhập: API đơn, bulk, CSV, JSONL, queue, ETL, script, restore, admin.
- [ ] Mỗi đường có principal/nguồn job đáng tin, hành động và loại tài nguyên chịu tác động rõ ràng.
- [ ] Quyền tạo import không bị nhầm thành quyền tạo/sửa/xóa tài nguyên hoặc cấp role.
- [ ] Mọi item/batch chịu authorization đúng subject–action–resource–context và tenant boundary.
- [ ] Client không thể dùng field tenant/role/owner/`skip_auth` để tự tăng quyền.
- [ ] File có giới hạn kích thước, schema, parser và xử lý đầu vào không đáng tin; archive/URL được kiểm soát.
- [ ] Snapshot đã kiểm tra bất biến, có version/digest và chống thay file sau validate.
- [ ] State machine rõ, lỗi được từ chối an toàn, không tạo side effect trước khi đủ điều kiện.
- [ ] Contract all-or-nothing/partial success được định nghĩa và khớp khả năng transaction thực tế.
- [ ] Queue/job xác minh producer, quyền, trạng thái, revision, idempotency và retry/replay.
- [ ] Quyền worker/DB/storage theo least privilege; thử truy cập ngoài tenant và ngoài chức năng.
- [ ] Update/upsert có điều kiện tenant/resource/status tại điểm ghi, xử lý TOCTOU và conflict.
- [ ] Kết quả import và đường tải file tuân theo quyền tenant, hạn lưu và mô hình thu hồi đã chọn.
- [ ] Có audit/telemetry phù hợp cho thay đổi dữ liệu, lỗi policy, sự kiện vượt scope và khôi phục.
- [ ] Có test âm tính, test đồng thời, parser limits, fault injection và đối chiếu side effect thật.
- [ ] Mọi endpoint/worker/script mới hoặc đường quản trị sửa dữ liệu đều có security review và test non-bypassability.
- [ ] Có ADR, owner, rủi ro tồn dư và bằng chứng gắn với phiên bản/môi trường được xem xét trước deploy.

**Kết luận:** Bảo vệ **batch và import path** không chỉ là kiểm tra định dạng file; đó là đảm bảo mọi lệnh được thực thi qua những đường này phải chịu **cùng các ràng buộc bảo mật bắt buộc** như thao tác tương ứng qua API thông thường. Hãy xác minh người khởi tạo và scope, kiểm tra quyền trên từng tài nguyên, khóa snapshot, giới hạn parser và tài nguyên, thực thi có điều kiện, xử lý lỗi và retry an toàn, đồng thời giảm quyền của worker/DB/storage. Khi những bất biến ấy được kiểm thử trên **mọi đường vào**, nguyên tắc **Non-bypassability** mới trở thành một thuộc tính kiến trúc có thể kiểm chứng thay vì chỉ là giả định về “dịch vụ nội bộ”.
