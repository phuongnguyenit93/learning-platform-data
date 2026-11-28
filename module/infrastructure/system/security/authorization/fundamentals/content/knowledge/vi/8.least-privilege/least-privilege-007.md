# Least privilege cho database

Một API quản lý hóa đơn chỉ cần đọc hóa đơn của người dùng và đổi trạng thái của một số hóa đơn được duyệt. Nhưng ứng dụng lại kết nối database bằng tài khoản có thể đọc mọi bảng, xóa dữ liệu, tạo người dùng và thay đổi schema. Nếu API có lỗ hổng hoặc credential bị lộ, kẻ tấn công thừa hưởng những quyền quá rộng ấy.

**Least privilege (đặc quyền tối thiểu) cho database** là nguyên tắc cấp cho mỗi danh tính kết nối cơ sở dữ liệu **chỉ quyền cần thiết cho tác vụ đã xác định, trên đúng dữ liệu, trong đúng môi trường và khoảng thời gian phù hợp**. Phạm vi quyền bao gồm kết nối, schema, bảng, cột, hàng dữ liệu, function, sequence, view và các thao tác quản trị.

Trong chương **Least privilege** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài này kết nối cách quản lý quyền SQL với nền tảng authorization theo **subject – action – resource – context**. Chúng ta sẽ phân quyền cho API, worker và migration; thực hành GRANT/REVOKE, Row-Level Security (RLS); và thiết kế kiểm toán, kiểm thử quyền trên dữ liệu đa tenant.

> **Phạm vi ví dụ:** SQL sử dụng PostgreSQL. MySQL, SQL Server, Oracle và dịch vụ database quản lý có quy tắc role, đặc quyền và cơ chế lọc theo hàng riêng. Ví dụ cần được điều chỉnh và kiểm thử với nền tảng thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện database principal và phân biệt nó với principal của user/workload trong ứng dụng.
2. Thiết kế role cho API đọc, API ghi, worker xuất dữ liệu, migration, backup và quản trị theo nhiệm vụ cụ thể.
3. Cấp quyền đúng database, schema, table, column, function và sequence; phát hiện quyền rộng qua role membership, PUBLIC hoặc ownership.
4. Giải thích rủi ro khi runtime dùng superuser, owner, role có BYPASSRLS hoặc credential của migration.
5. Kết hợp quyền SQL với RLS, kiểm tra tenant và authorization cấp đối tượng phía server; hiểu giới hạn bảo mật của custom session setting.
6. Triển khai kiểm soát credential, quyền tạm thời, audit và quy trình thay đổi quyền.
7. Xây dựng các ca kiểm thử chứng minh hành động hợp lệ được cho phép, còn truy cập vượt quyền bị chặn và không gây tác dụng phụ.

## 2. Vì sao database cần đặc quyền tối thiểu?

Một service có thể chịu lỗi lập trình, SQL injection hoặc bị xâm nhập. Database account của service xác định phần dữ liệu và thao tác mà kẻ tấn công có thể thực hiện khi vượt qua lớp ứng dụng.

| Tình huống | Credential quá rộng | Credential tối thiểu |
|---|---|---|
| API đọc đơn hàng bị khai thác | Đọc được bảng nhân sự, khóa cấu hình hoặc mọi tenant | Chỉ có SELECT trên bảng/cột cần thiết, dữ liệu vẫn chịu ràng buộc tenant |
| Worker xuất báo cáo bị lộ mật khẩu | Có thể sửa hoặc xóa dữ liệu nguồn | Chỉ đọc qua phạm vi được phép |
| Lỗi code gọi DELETE | Xóa hàng loạt bản ghi | DB từ chối nếu role thiếu DELETE |
| API bị thực thi SQL bất ngờ | Có thể ALTER/DROP bảng | Runtime role không có DDL |
| Credential staging bị lộ | Có thể kết nối production nếu dùng chung | Môi trường và danh tính DB tách riêng |
| Người vận hành cần xử lý sự cố | Dùng admin toàn quyền thường trực | Cấp quyền có thời hạn và audit theo tác vụ |

**Least privilege giảm bán kính ảnh hưởng**, nhưng không thay thế parameterized queries, kiểm tra input, kiểm soát truy cập ứng dụng, mã hóa kết nối và giám sát. Nếu role vẫn có SELECT trên mọi hóa đơn của tenant, kẻ có quyền chạy SQL tùy ý có thể khai thác chính phạm vi đã được cấp đó.

## 3. Hai loại principal: ứng dụng và database

Trong ứng dụng web thông thường:

- **Application principal:** User U-17 hoặc workload invoice-export-worker đã được xác thực. Authorization ứng dụng xét quyền xem/sửa **Invoice I-500** theo tenant, owner, trạng thái, role và ngữ cảnh.
- **Database principal:** Role như **billing_api_read** mà service sử dụng để kết nối PostgreSQL. Database kiểm tra role có quyền SQL trên **billing.invoices** không.

Một người dùng đăng nhập hợp lệ không mặc nhiên được xem mọi hóa đơn. Tương tự, service có quyền SELECT trên một bảng không có nghĩa được trả toàn bộ hàng và cột cho mọi user.

~~~mermaid
flowchart TD
    A["User hoặc workload gửi API request"] --> B["AuthN tại server"]
    B --> C["AuthZ: subject, action, resource, context"]
    C --> D{"Policy cho phép?"}
    D -- "Không" --> E["Từ chối trước khi trả hoặc ghi dữ liệu"]
    D -- "Có" --> F["Dùng database role tối thiểu"]
    F --> G{"GRANT và RLS cho phép?"}
    G -- "Không" --> H["Database từ chối"]
    G -- "Có" --> I["Thực hiện query, lọc dữ liệu trả về"]
~~~

**Role nghiệp vụ RBAC** như InvoiceApprover và **role PostgreSQL** như billing_api_write thuộc hai tầng khác nhau. Có thể ánh xạ có kiểm soát, nhưng không coi tên role giống nhau là bằng chứng cho cùng phạm vi quyền.

## 4. Lập ma trận quyền theo tác vụ

Trước khi cấp quyền, hãy liệt kê mọi workload, query và đối tượng dữ liệu cần thiết.

| Danh tính | Nhiệm vụ | Quyền DB mục tiêu | Quyền cần tránh |
|---|---|---|---|
| **billing_api_read** | Xem danh sách và chi tiết hóa đơn | CONNECT, USAGE schema, SELECT trên cột/view cần thiết | UPDATE, DELETE, DDL |
| **billing_api_write** | Đổi trạng thái hóa đơn hợp lệ | SELECT cột phục vụ điều kiện; UPDATE(status) | UPDATE tenant_id, amount; DROP; TRUNCATE |
| **billing_export_worker** | Xuất báo cáo đã được phê duyệt | SELECT theo job/tenant hoặc qua view/API chuyên biệt | Quyền sửa nguồn; toàn bộ dữ liệu ngoài scope |
| **billing_migrator** | Thay đổi schema theo migration đã review | Quyền DDL cần thiết trong schema được sở hữu | Credential nằm trong web API |
| **billing_backup** | Sao lưu theo kế hoạch | Quyền do phương thức backup yêu cầu | Quyền sửa/xóa không cần thiết |
| **billing_analyst** | Truy vấn thống kê | SELECT qua view/aggregate đã kiểm soát | Đọc cột PII nếu không cần |
| **billing_security_admin** | Cấp/thu hồi quyền DB | Quyền quản trị theo quy trình | Là tài khoản runtime dùng mỗi request |

Một câu hỏi cho từng GRANT: **nếu không cấp quyền này, tác vụ cụ thể nào không chạy được?** Nếu không chỉ ra được, cần xem lại yêu cầu. Khi gặp lỗi permission, đừng vội GRANT ALL: xem SQL thật cần quyền bảng, cột, sequence hay function nào.

### 4.1. Tài khoản tách theo môi trường

Production, staging và development nên có credential và quyền riêng. Một worker ở staging không nên đăng nhập được DB production chỉ vì có cùng mật khẩu hoặc tên tài khoản. Cấp quyền tại cấp database/network, lưu secret riêng và kiểm soát cả IAM của dịch vụ cloud.

### 4.2. Tài khoản tách theo nhiệm vụ

Một service đọc hóa đơn không cần quyền ALTER TABLE. Một pipeline migration không nên xử lý API request. Một job xuất dữ liệu có thể chỉ cần đọc một tập report; không được tự xóa hóa đơn. Tách role giúp quản lý quyền, rotation, thu hồi credential và điều tra chính xác hơn.

## 5. Quyền trong PostgreSQL có nhiều tầng

| Đối tượng DB | Một số quyền | Ý nghĩa |
|---|---|---|
| Database | CONNECT, CREATE, TEMPORARY | Kết nối, tạo schema, đối tượng tạm nếu được phép |
| Schema | USAGE, CREATE | Tra cứu object trong schema hoặc tạo object mới |
| Table/View | SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER | Các thao tác SQL và cấu hình liên quan |
| Column | SELECT, INSERT, UPDATE, REFERENCES | Thu hẹp một số thao tác xuống cột cụ thể |
| Sequence | USAGE, SELECT, UPDATE | Truy cập sequence phục vụ ID hoặc tác vụ khác |
| Function/Procedure | EXECUTE | Gọi routine, có thể gây tác động ngoài quyền SQL trực tiếp |
| Object owner | Quyền của người sở hữu | Có khả năng quản lý object, ảnh hưởng RLS |
| Row-Level Security | Chính sách USING/WITH CHECK | Hạn chế các hàng được xem hoặc thay đổi |

**USAGE trên schema không tự cấp SELECT trên bảng.** Tương tự, GRANT SELECT bảng không tự cấp quyền sửa bảng. Nhưng đặc quyền cũng có thể được thừa hưởng từ **membership role**, PUBLIC, default privileges hoặc ownership. Vì vậy, chỉ nhìn lệnh GRANT cuối cùng là chưa đủ để hiểu quyền thực tế.

Đặc biệt chú ý:

- **TRUNCATE** khác DELETE, có thể loại bỏ toàn bộ hàng và không chịu ngữ nghĩa lọc hàng thông thường của RLS.
- Các bảng dùng **sequence** có thể yêu cầu quyền sequence riêng khi INSERT.
- **EXECUTE** trên function có quyền đặc biệt có thể nguy hiểm dù role không có quyền trực tiếp trên bảng nguồn.
- Chủ bảng, superuser hoặc role có **BYPASSRLS** có thể được miễn RLS; FORCE RLS có thể buộc owner thông thường chịu policy nhưng không vô hiệu hóa quyền superuser/BYPASSRLS.

## 6. Ví dụ GRANT/REVOKE giới hạn quyền

Giả sử DBA đã tạo database **billingdb**, schema **billing**, bảng **billing.invoices** với các cột **id, tenant_id, owner_id, status, amount**. Những lệnh sau minh họa cấu hình cho hai role runtime; cần chạy từ danh tính quản trị thích hợp trong môi trường đã được kiểm soát.

~~~sql
-- Credential được cấp riêng qua IAM hoặc secret manager,
-- không lưu mật khẩu thật trong file migration hay source code.
CREATE ROLE billing_api_read LOGIN;
CREATE ROLE billing_api_write LOGIN;

-- Chỉ điều chỉnh PUBLIC sau khi khảo sát các kết nối khác.
REVOKE CONNECT ON DATABASE billingdb FROM PUBLIC;
GRANT CONNECT ON DATABASE billingdb
  TO billing_api_read, billing_api_write;

-- Cho phép tra cứu object của schema, không cấp CREATE.
GRANT USAGE ON SCHEMA billing
  TO billing_api_read, billing_api_write;

-- Không cho PUBLIC có quyền chung trên bảng mục tiêu.
REVOKE ALL PRIVILEGES ON TABLE billing.invoices FROM PUBLIC;

-- API đọc chỉ cần những cột được công bố.
GRANT SELECT (id, tenant_id, owner_id, status, amount)
  ON TABLE billing.invoices TO billing_api_read;

-- API ghi chỉ cần đọc khóa/điều kiện và sửa cột status.
GRANT SELECT (id, tenant_id, owner_id, status),
      UPDATE (status)
  ON TABLE billing.invoices TO billing_api_write;
~~~

**Không chạy REVOKE FROM PUBLIC mù quáng trên database production đang chia sẻ.** Cần xác minh các kết nối phụ thuộc và có kế hoạch thay đổi quyền. Một GRANT mới giới hạn hơn **không tự thu hồi** quyền rộng đã được cấp trước đây cho role qua đường khác.

Sau cấu hình, kỳ vọng:

- **billing_api_read** đọc được cột cho phép, nhưng không có DELETE, UPDATE, DROP hoặc ALTER.
- **billing_api_write** chỉ được sửa **status**, không thể tự đổi **tenant_id/owner_id/amount** với quyền cột được cấp.
- Hai role vẫn phải chịu policy theo tenant và các điều kiện nghiệp vụ, vì đặc quyền cột không đủ giới hạn hàng.

Nếu ứng dụng dùng câu lệnh **UPDATE ... WHERE**, **RETURNING**, JOIN hay tính toán trên cột khác, PostgreSQL có thể yêu cầu SELECT trên các cột được tham chiếu. Hãy kiểm tra query thật và cấp quyền cụ thể cần thiết.

### 6.1. INSERT và quyền sequence

Khi một service cần thêm bản ghi, hãy cấp INSERT trên đúng bảng/cột. Nếu khóa chính dùng sequence như kiểu serial, hoạt động tạo ID có thể cần **USAGE** hoặc quyền tương ứng trên sequence. Không suy luận rằng GRANT INSERT bảng đương nhiên cấp mọi quyền sequence.

Đừng cấp quyền cập nhật tùy ý **tenant_id** hoặc **owner_id** chỉ để việc tạo record thuận tiện. Backend cần lấy và xác minh tenant/owner từ principal, policy và nghiệp vụ trước khi ghi.

### 6.2. Runtime, owner và migration phải tách biệt

Role runtime không nên là **table owner**, superuser hoặc có quyền **BYPASSRLS**. Một thiết kế dùng role owner **NOLOGIN** sở hữu đối tượng, và một danh tính migration được phép thực hiện thay đổi cần thiết theo pipeline. Cách phân quyền membership/SET ROLE cần được xét đúng phiên bản PostgreSQL và quy trình vận hành.

Migration có thể cần ALTER, CREATE, DROP đối tượng trong phạm vi rõ; API thường chỉ cần DML. Không đặt mật khẩu migrator/admin trong biến môi trường của web server.

### 6.3. Bảng mới và default privileges

Khi migration tạo bảng mới, hãy review GRANT và RLS của bảng cùng thay đổi schema. PostgreSQL hỗ trợ **ALTER DEFAULT PRIVILEGES**, nhưng tự động cấp SELECT trên mọi bảng mới có thể mở rộng quyền khi xuất hiện dữ liệu nhạy cảm. Nếu dùng, giới hạn chính xác theo owner/schema và kiểm soát những đặc quyền mà phiên bản tương lai sẽ nhận.

## 7. Kết hợp quyền DB với authorization theo hàng và tenant

Hệ thống nhiều tenant có thể lưu tất cả hóa đơn trong một bảng. **SELECT trên bảng** không tự ngăn một query đọc hàng của tenant khác. Ứng dụng cần scope và kiểm tra quyền trên đối tượng, còn RLS có thể bổ sung bảo vệ theo hàng.

| Tầng | Câu hỏi | Cách kiểm soát |
|---|---|---|
| Authentication API | Caller là ai? | Xác minh session/token, tạo principal tin cậy |
| Authorization API | Caller có được đọc I-500 không? | RBAC/ABAC, owner, tenant, trạng thái và action |
| Query/repository | Query giới hạn dữ liệu nào? | Filter theo tenant và chính sách từ server |
| SQL privileges | DB account có quyền trên table/column không? | GRANT/REVOKE |
| RLS | Những hàng nào role được xem/thay đổi? | Policy theo hàng và context đáng tin cậy |
| Response | Field nào được tiết lộ? | DTO, kiểm soát theo trường, không trả SELECT * tùy tiện |

### 7.1. PostgreSQL RLS: một lớp bảo vệ theo tenant

Giả sử tenant_id của bảng có kiểu UUID. Hai role runtime không là table owner và không có BYPASSRLS.

~~~sql
-- Role quản trị/owner thực hiện phần định nghĩa policy.
ALTER TABLE billing.invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE billing.invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoice_select_same_tenant
ON billing.invoices
FOR SELECT
TO billing_api_read, billing_api_write
USING (
  tenant_id = current_setting('app.tenant_id', true)::uuid
);

CREATE POLICY invoice_update_draft
ON billing.invoices
FOR UPDATE
TO billing_api_write
USING (
  tenant_id = current_setting('app.tenant_id', true)::uuid
  AND status = 'draft'
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)::uuid
  AND status IN ('draft', 'approved')
);
~~~

**USING** hạn chế hàng hiện tại được đọc/cập nhật, còn **WITH CHECK** giới hạn hàng mới sau UPDATE. Role writer chỉ có UPDATE(status), nên không thể cập nhật tenant_id qua quyền cột trong ví dụ. Khi context tenant chưa có, **current_setting(..., true)** trả NULL và điều kiện so sánh không được xem là TRUE, nên chính sách không cho thấy hàng nào.

Các điểm cần chú ý:

- RLS **không cấp SELECT cho role thiếu quyền SQL**: role vẫn cần GRANT phù hợp.
- Khi bật RLS nhưng không có policy cho thao tác và role, hành vi mặc định với role phải chịu RLS là chặn hàng.
- Khi có nhiều policy, **permissive policies** có thể cộng phạm vi bằng OR, còn **restrictive policies** có thể áp dụng AND; kiểm tra kỹ policy thêm vào.
- FORCE RLS làm owner thông thường chịu RLS nhưng không vô hiệu hóa superuser/BYPASSRLS.
- RLS theo tenant chỉ giải quyết một điều kiện. Quy tắc “chỉ owner đọc”, “không tự duyệt” hoặc “approved không được sửa” cần được thực thi thêm trong policy thích hợp.
- Cơ chế constraint, FK, unique, TRUNCATE và view có các ngữ nghĩa riêng; không coi RLS là rào chắn tuyệt đối cho mọi loại truy cập hay suy luận thông tin.

### 7.2. Đặt tenant context trong transaction

Một backend đã xác thực tenant của user có thể truyền tenant context vào transaction DB:

~~~sql
BEGIN;

-- :verified_tenant_id được lấy từ principal/membership đã xác minh.
-- Gắn context chỉ trong transaction để tránh rò qua pool.
SELECT set_config('app.tenant_id', :verified_tenant_id, true);

SELECT id, status, amount
FROM billing.invoices
WHERE status = 'draft'
ORDER BY id
LIMIT 50;

COMMIT;
~~~

Tham số **true** yêu cầu setting ở phạm vi transaction. Khi lỗi, cần ROLLBACK và trả connection về pool trong trạng thái sạch; không dùng setting session tồn tại qua request của tenant khác.

**Giới hạn quan trọng:** Custom setting **app.tenant_id** là giá trị do tài khoản SQL đặt được, **không phải chứng cứ mật mã về danh tính tenant**. Nếu attacker chạy được SQL tùy ý bằng database role (qua SQL injection hoặc credential bị đánh cắp), họ có thể tự đổi setting và cố đọc tenant khác. Vì vậy giải pháp này chỉ phù hợp trong threat model nơi backend kiểm soát cách tạo câu SQL và principal; không được coi là cách ly tenant chống lại sự xâm nhập hoàn toàn của credential DB.

Khi cần cách ly mạnh hơn, cân nhắc tách database/role theo tenant, mô hình xác thực/ủy quyền mà caller SQL không tự giả mạo được, hoặc một tầng dịch vụ trung gian hạn chế quyền truy cập DB trực tiếp. Mỗi lựa chọn có chi phí, khả năng mở rộng và rủi ro riêng.

### 7.3. Quyền theo owner và trạng thái tài nguyên

Giả sử U-17 có permission **invoice:approve:tenant** nhưng chính họ tạo invoice I-500. Dù DB role có UPDATE(status) và invoice nằm trong tenant hợp lệ, policy nghiệp vụ có thể **Deny tự duyệt**.

Tương tự, người có quyền đọc hóa đơn của mình có thể không được đọc hóa đơn của đồng nghiệp trong cùng tenant. Nếu đặt ràng buộc theo user tại RLS, cần nguồn nhận dạng user đáng tin; custom setting **app.user_id** do cùng SQL role tự đặt có giới hạn tương tự app.tenant_id. Kiểm tra ứng dụng và DB phải có ngữ nghĩa nhất quán.

## 8. Quyền trên cột, view, routine và dữ liệu dẫn xuất

### 8.1. Cột nhạy cảm

Bảng customers có thể chứa id, name, email, tax_identifier và internal_notes. API list chỉ cần id/name/email. Cấp **SELECT theo cột**, một view giới hạn hoặc tách bảng chứa thông tin nhạy cảm sẽ giảm nguy cơ lộ dữ liệu không cần thiết.

Tuy nhiên, filter và sort trên trường nhạy cảm cũng có thể làm lộ thông tin qua kết quả hoặc thứ tự. Quyền SQL theo cột cần đi cùng chính sách query và response.

### 8.2. View và quyền của owner

PostgreSQL có ngữ nghĩa quyền khi truy vấn view phụ thuộc cách view được định nghĩa và phiên bản DB. Một view có thể được đánh giá dưới quyền của owner hoặc caller; tùy bản PostgreSQL có tùy chọn như **security_invoker**.

Một view do role đặc quyền sở hữu có thể vô tình tiết lộ dữ liệu ngoài phạm vi caller. Vì vậy hãy kiểm thử view **dưới chính database role runtime**, với dữ liệu từ nhiều tenant và trường nhạy cảm.

### 8.3. Function và SECURITY DEFINER

Quyền **EXECUTE** cho function cũng cần được review. Function **SECURITY DEFINER** có thể chạy với quyền của owner function, tạo đường truy cập dữ liệu mà caller không có quyền SELECT trực tiếp.

Khi thật sự cần SECURITY DEFINER, hãy thu hẹp EXECUTE, xác thực input, cố định search_path an toàn, review SQL động, hạn chế tác động phụ và kiểm tra quyền nghiệp vụ. Đặc biệt xem xét các quyền EXECUTE được cấp từ PUBLIC hoặc default privileges trong môi trường của bạn.

### 8.4. Search, export, reporting và backup

Search index, materialized view, CSV export và bản sao lưu là các nguồn dữ liệu dẫn xuất. Mỗi nguồn có thể chứa bản ghi/cột không xuất hiện trong API chi tiết.

- Search index phải lọc hoặc tái kiểm tra quyền trước khi tiết lộ snippet, title hay metadata.
- Export worker phải xác minh quyền trên job và tập invoice được phép, không chỉ danh tính SQL có SELECT.
- Reporting view và aggregate cần chính sách riêng về mức độ tiết lộ.
- Backup role có thể cần quyền rộng theo đặc thù sao lưu; credential, dữ liệu backup và quyền phục hồi phải được quản lý riêng.

## 9. Workload identity và quản lý credential DB

Least privilege cần gắn với **workload thực sự đang sử dụng role**, không chỉ với một bảng SQL.

1. **Tách danh tính giữa service:** API, worker, migration, CI và công cụ hỗ trợ nên có account/credential phù hợp trách nhiệm.
2. **Tách môi trường:** Secret production không được dùng ở staging hay dev.
3. **Ưu tiên credential có vòng đời rõ:** IAM/database authentication, token ngắn hạn hoặc secret manager nếu nền tảng hỗ trợ; vẫn cần GRANT đúng.
4. **Rotation và revocation:** Có quy trình thay credential, thu hồi credential cũ, xử lý kết nối đang tồn tại và xác minh ứng dụng hoạt động đúng.
5. **Bảo vệ đường truyền:** TLS và xác minh endpoint database phù hợp; không ghi secret trong log, trace hoặc image.
6. **Kiểm soát mạng và tài nguyên:** Chỉ workload được phép kết nối; hạn chế connection và tài nguyên để giảm tác động lạm dụng.
7. **Không tin tên service/tenant tự khai báo:** Header HTTP hoặc tên pod không tự chứng minh principal hay scope khi vào DB.

Với job chạy thay người dùng, ghi nhận **actor workload** và **người khởi tạo đã được xác minh**. Worker có credential DB hợp lệ không mặc nhiên được xuất mọi hóa đơn hoặc bỏ qua quyền của job.

### 9.1. Quyền quản trị theo thời hạn

Khi vận hành cần nâng quyền tạm thời để xử lý sự cố, hãy quản lý yêu cầu, người duyệt, phạm vi, thời hạn, audit và thu hồi. Có thể áp dụng **just-in-time access** thay cho quyền admin tồn tại vĩnh viễn. Không dùng tài khoản khẩn cấp làm credential web API hay CI thường trực.

## 10. Kiểm tra đặc quyền thực tế và audit

Việc review phải xét quyền trực tiếp, membership, PUBLIC, owner, default privileges và các object được tạo gần đây.

Ví dụ kiểm tra trong PostgreSQL:

~~~sql
SELECT
  has_table_privilege(
    'billing_api_read', 'billing.invoices', 'SELECT'
  ) AS table_select,
  has_table_privilege(
    'billing_api_read', 'billing.invoices', 'UPDATE'
  ) AS table_update,
  has_table_privilege(
    'billing_api_read', 'billing.invoices', 'DELETE'
  ) AS table_delete;

SELECT
  has_column_privilege(
    'billing_api_read', 'billing.invoices', 'amount', 'SELECT'
  ) AS can_read_amount;
~~~

**Quan trọng:** Khi cấp SELECT chỉ trên cột, kiểm tra quyền ở mức bảng không diễn đạt hết quyền đọc theo cột. Cần kết hợp **has_column_privilege** và chạy query thật dưới đúng role để kết luận.

Kiểm tra RLS cần chạy dưới role runtime (không phải owner/superuser), đặt context và dữ liệu test nhiều tenant. Đồng thời rà soát catalog quyền, membership, policy và các tác vụ có thể bypass.

### 10.1. Audit ứng dụng và database

| Trường | Ví dụ | Mục đích |
|---|---|---|
| applicationPrincipalId | U-17 | User/workload khởi tạo |
| databasePrincipal | billing_api_write | Role thực thi SQL |
| action | invoice:approve | Hành động nghiệp vụ |
| resourceId / tenantId | I-500 / T-ALPHA | Đối tượng và phạm vi |
| decision | DENY | Kết quả authorization |
| policyVersion | v8 | Giải thích quyết định |
| requestId / jobId | req-21c | Liên kết API, worker, DB |

Nếu mọi request dùng chung một database account, log DB chỉ biết DB role, **không tự biết user nào đứng sau request**. Cần liên kết audit ứng dụng với DB hoạt động. Chỉ ghi dữ liệu tối thiểu cần thiết; không log password, access token, secret hoặc nội dung nhạy cảm của invoice.

### 10.2. Dấu hiệu quyền quá rộng

- Runtime là superuser, owner, role có BYPASSRLS, CREATEROLE hoặc CREATEDB không cần thiết.
- GRANT ALL PRIVILEGES trên mọi bảng/schema cho tài khoản API.
- Một credential được chia sẻ giữa nhiều service hoặc nhiều môi trường.
- Function SECURITY DEFINER có EXECUTE quá rộng.
- Role không còn dùng vẫn tồn tại quyền và secret.
- Bảng mới tạo thiếu RLS, GRANT review hoặc test cross-tenant.
- Credential migration/admin nằm trong ứng dụng runtime.
- Quyền tạm thời tồn tại sau thời gian cần thiết.

Thay đổi quyền production nên qua review, có kế hoạch triển khai và kiểm tra dependency; REVOKE có thể làm gián đoạn tác vụ hợp lệ nếu không hiểu quyền đang sử dụng.

## 11. Quy trình cấp và thu hồi quyền

1. **Xác định yêu cầu:** Role nào cần chạy SQL gì, trên object nào và trong môi trường nào?
2. **Đánh giá rủi ro:** Nếu credential bị lộ, quyền mới cho phép đọc/sửa/xóa thêm dữ liệu nào?
3. **Soạn thay đổi:** Dùng GRANT/REVOKE có phạm vi hẹp, kèm thay đổi RLS, view hoặc permission routine nếu cần.
4. **Kiểm tra ở staging:** Chạy với đúng role; có ca hợp lệ và ca phải bị từ chối.
5. **Review và phê duyệt:** Người phụ trách nghiệp vụ/bảo mật xem quyền cấp thêm hoặc bị xóa.
6. **Triển khai và audit:** Theo dõi lỗi permission, quyền runtime và các truy cập bất thường.
7. **Thu hồi quyền cũ:** Gỡ role bỏ hoang, secret cũ và quyền không còn cần.
8. **Kiểm thử lại:** Xác minh thao tác bị cấm thực sự không tạo tác dụng phụ.

Một quyền mới có thể vô tình mở đường truy cập qua view, function hoặc job nền; test chỉ một endpoint chưa đủ. Thay đổi policy và GRANT nên được version, có người chịu trách nhiệm và kiểm thử hồi quy.

## 12. Sai lầm thường gặp

### Sai lầm 1: Dùng superuser cho API

Nếu web API kết nối bằng superuser, nhiều lớp giới hạn ở DB có thể bị vượt qua. Một lỗ hổng SQL injection có thể gây ảnh hưởng toàn hệ thống. Dùng role runtime không có quyền quản trị và giới hạn theo tác vụ.

### Sai lầm 2: GRANT ALL để sửa lỗi permission

~~~sql
-- KHÔNG NÊN: ví dụ lệnh mở quyền quá rộng cho role chỉ cần đọc.
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA billing
TO billing_api_read;
~~~

Thay bằng GRANT đúng table/column/action đã xác định. Cần kiểm tra role membership và PUBLIC để biết quyền thực tế, không chỉ một câu lệnh.

### Sai lầm 3: Coi SELECT bảng là quyền xem toàn bộ dữ liệu nghiệp vụ

User U-17 có thể chỉ được đọc invoice mình sở hữu, dù service dùng DB role có SELECT. Server phải kiểm tra subject, action, resource và context. Không trả toàn bộ bảng cho frontend rồi lọc.

### Sai lầm 4: Dùng tenantId từ header để lọc

Client có thể tự đổi header tenantId và gửi request mới. Tenant đang hoạt động phải được server xác minh qua membership/ủy quyền, dùng làm phạm vi query và policy. Nếu SQL role có thể tự đổi custom setting RLS, cần hiểu giới hạn bảo vệ.

### Sai lầm 5: Bật RLS nhưng kết nối bằng owner/BYPASSRLS

Với role được miễn RLS, những filter theo tenant không hoạt động như mong muốn. Test quyền với chính role runtime, kiểm tra owner, FORCE RLS và những đặc quyền miễn trừ.

### Sai lầm 6: Chỉ bảo vệ bảng gốc

View, SECURITY DEFINER function, materialized view, index tìm kiếm, job export hoặc báo cáo vẫn có thể làm lộ dữ liệu. Kiểm thử tất cả đường truy cập dữ liệu nhạy cảm.

### Sai lầm 7: Không tách runtime với migration

Credential API không nên có ALTER/DROP/CREATE TABLE khi ứng dụng không cần. Migration/CI sử dụng danh tính khác với quyền và vòng đời kiểm soát riêng.

### Sai lầm 8: Coi Deny ở HTTP là đủ

Một endpoint trả HTTP 403 sau khi đã UPDATE DB vẫn là lỗi nghiêm trọng. Kiểm tra authorization phải xảy ra trước tác động; với dữ liệu thay đổi đồng thời, cần transaction hoặc cập nhật có điều kiện.

### Sai lầm 9: Lưu DB secret trong mã nguồn hoặc log

Secret bị sao chép qua repository, image, hệ thống build hay trace. Dùng secret manager, hạn chế quyền đọc, rotation và theo dõi lộ lọt.

### Sai lầm 10: Không kiểm tra quyền sau migration

Schema mới hoặc default privileges có thể cấp quyền ngoài dự kiến. Kèm GRANT/RLS/test trong migration review và rà soát sau release.

## 13. Ma trận kiểm thử least privilege cho database

Giả sử **billing.invoices** có Invoice I-101 thuộc T-ALPHA và I-201 thuộc T-BETA; role đọc chỉ có SELECT cột cho phép; role ghi có SELECT cột điều kiện và UPDATE(status); RLS theo tenant đang bật. AuthZ ứng dụng vẫn kiểm tra quyền theo owner và action.

| # | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| 1 | Read role kết nối đúng database | CONNECT thành công theo chính sách |
| 2 | Role không có CONNECT trong cấu hình đã khóa PUBLIC | Kết nối bị từ chối |
| 3 | Read role SELECT cột được cấp | Thành công trên các hàng được RLS cho phép |
| 4 | Read role UPDATE(status) | Permission denied |
| 5 | Read role DELETE invoice | Permission denied |
| 6 | Read role ALTER/DROP bảng | Permission denied |
| 7 | Write role UPDATE(status) của invoice draft hợp lệ | Thành công khi AuthZ nghiệp vụ cho phép |
| 8 | Write role UPDATE(amount) | Permission denied |
| 9 | Write role UPDATE(tenant_id) | Permission denied |
| 10 | Read role SELECT cột chưa được GRANT | Permission denied |
| 11 | Role truy vấn bảng payroll không được cấp | Permission denied |
| 12 | Tenant context T-ALPHA, SELECT không có WHERE tenant | Không trả hàng T-BETA |
| 13 | Tenant context T-ALPHA, query WHERE tenant=T-BETA | Không trả hàng T-BETA |
| 14 | Transaction không đặt tenant context | RLS không trả hàng do thiếu context hợp lệ |
| 15 | SQL role tự thay app.tenant_id | Xác nhận giới hạn của custom setting trong threat model |
| 16 | User U-17 yêu cầu invoice T-BETA qua API | Từ chối theo tenant, không lộ dữ liệu |
| 17 | User cùng tenant thiếu quyền đọc invoice của đồng nghiệp | Từ chối ở AuthZ ứng dụng |
| 18 | Runtime role sở hữu bảng, chưa FORCE RLS | Test phát hiện nguy cơ bypass |
| 19 | Runtime role có BYPASSRLS | Test phát hiện cấu hình đặc quyền không chấp nhận |
| 20 | Function SECURITY DEFINER có EXECUTE rộng | Phát hiện đường truy cập ngoài ý muốn |
| 21 | View đọc bằng quyền owner đặc biệt | Không lộ hàng/cột trái phép |
| 22 | Pool tái sử dụng connection giữa T-ALPHA và T-BETA | Không rò tenant context giữa request |
| 23 | Export worker nhận job sai tenant | Không xuất dữ liệu trái phép |
| 24 | Credential staging gọi database production | Không có quyền theo thiết kế |
| 25 | Runtime cố CREATE trong schema | Permission denied |
| 26 | Migration tạo bảng mới | Role runtime không tự nhận quyền vượt scope |
| 27 | Role bị thu hồi quyền SELECT | Query ngoài scope bị từ chối sau khi thu hồi có hiệu lực |
| 28 | Invoice chuyển sang approved trước khi UPDATE | Không sửa dựa trên trạng thái draft cũ |
| 29 | Có role cũ không sử dụng | Phát hiện và thu hồi credential/quyền |
| 30 | Request bị từ chối sau khi vào server | Không có dữ liệu đọc trái phép hoặc tác dụng phụ DB |

Chạy các lệnh kiểm thử có thể phá hủy dữ liệu **chỉ trên database/schema test**. Kiểm tra cả SQLSTATE/permission error, hàng và cột được trả, thay đổi trong DB, response API, file export và audit. Test cả các query thực tế dưới role runtime; việc đọc catalog quyền thôi chưa chứng minh được hành vi đúng.

### 13.1. Ví dụ bộ quyết định cho kiểm thử

~~~text
database_role      action                target                        expected
billing_api_read   SELECT allowed cols   invoices, T-ALPHA             Allow by GRANT/RLS
billing_api_read   UPDATE status         invoices                       Deny by SQL
billing_api_read   SELECT secret_notes   invoices                       Deny by column grants
billing_api_write  UPDATE status         draft invoice, T-ALPHA         Allow if AuthZ allows
billing_api_write  UPDATE tenant_id      invoices                       Deny by SQL
billing_api_write  DELETE invoice        invoices                       Deny by SQL
billing_api_read   SELECT row T-BETA     RLS context T-ALPHA           No row returned
~~~

Với ca UPDATE draft thành approved, cần kiểm tra cả điều kiện **USING** trên hàng cũ và **WITH CHECK** trên hàng mới; trong ví dụ này writer không được đổi owner/tenant.

## 14. Bài tập tình huống

Một SaaS phục vụ hai tenant T-ALPHA và T-BETA trong cùng bảng invoices. Backend dùng tài khoản **app_root** có quyền superuser cho API đọc, API duyệt hóa đơn, export worker và migration. TenantId lấy từ frontend và đẩy vào SQL. Đội phát triển muốn bật RLS theo **app.tenant_id**.

**Yêu cầu:** (1) Nêu ít nhất năm rủi ro; (2) đề xuất ma trận role và GRANT; (3) giải thích giới hạn của RLS theo biến phiên; (4) nêu ba ca kiểm thử quan trọng; (5) đề xuất audit khi worker xuất hóa đơn thay người dùng.

**Gợi ý giải quyết:**

1. Một credential có quyền quá rộng, nhiều workload dùng chung, không tách staging/production, tin tenantId client, superuser bypass RLS, khả năng DDL/DELETE và khó truy vết actor.
2. Tách billing_api_read, billing_api_write, billing_export_worker, billing_migrator và admin; grant theo bảng/cột/action, không dùng admin cho request thường ngày.
3. RLS theo custom setting có thể giúp chống query thiếu tenant nếu backend giữ quyền kiểm soát SQL, nhưng **không chống được người có thể tự đặt setting**. Bảo vệ thêm bằng AuthZ server và cơ chế cách ly mạnh hơn tùy threat model.
4. Kiểm thử read role không thể DELETE; query T-BETA trong context T-ALPHA không trả dữ liệu; user thiếu quyền trên invoice trong cùng tenant bị chặn tại API.
5. Ghi workload principal, user khởi tạo đã xác minh, DB role, jobId, tenant, resource, action, decision và policyVersion; không log mật khẩu/token.

## 15. Checklist triển khai

- [ ] Kiểm kê mọi account DB của user, API, worker, CI, migration, backup và admin.
- [ ] Xác định action và dữ liệu cần thiết cho từng workload.
- [ ] Tách runtime, migration, môi trường và quyền khẩn cấp.
- [ ] Không cấp superuser/owner/BYPASSRLS cho runtime khi không cần.
- [ ] GRANT đúng CONNECT, USAGE và quyền table/column/function/sequence đã review.
- [ ] Xem xét quyền qua PUBLIC, membership, owner và default privileges.
- [ ] Rà soát view, SECURITY DEFINER, bảng mới, search, export và backup.
- [ ] Xác thực principal, kiểm tra RBAC/ABAC, owner và tenant tại server.
- [ ] RLS được thử bằng đúng role runtime, có kiểm tra multiple policies/FORCE RLS.
- [ ] Không coi tenantId do client hoặc custom setting SQL tự đặt là chứng cứ không thể giả mạo.
- [ ] Connection pool không rò trạng thái giữa các tenant.
- [ ] Credential được bảo vệ, luân phiên, tách môi trường và thu hồi.
- [ ] Có review, audit, kiểm thử quyền và kế hoạch xử lý lỗi khi thay đổi GRANT/REVOKE.
- [ ] Ca kiểm thử Deny xác minh không có dữ liệu hoặc tác dụng phụ trái phép.

## Ghi nhớ

**Least privilege cho database** giới hạn mỗi database principal ở **đúng database, schema, bảng, cột và action** cần cho nhiệm vụ, đồng thời tách runtime khỏi migration và quản trị. RLS có thể bổ sung bảo vệ từng hàng, nhưng cần nhận thức rõ khả năng miễn RLS của role đặc quyền và giới hạn của context do tài khoản SQL tự đặt. **Authorization nghiệp vụ tại server** vẫn phải xét subject, action, resource, tenant và các điều kiện thực tế; kết hợp với credential an toàn, audit và kiểm thử truy cập bị từ chối.
