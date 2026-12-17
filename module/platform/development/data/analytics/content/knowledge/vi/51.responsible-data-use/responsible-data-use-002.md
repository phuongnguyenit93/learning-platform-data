# Phân quyền truy cập và quản lý dữ liệu nhạy cảm

Một nhà phân tích cần tính tỷ lệ chuyển đổi theo khu vực. Bảng nguồn có đủ thông tin để làm việc đó, nhưng cũng chứa tên, số điện thoại, email, địa chỉ chính xác và ghi chú trao đổi của khách hàng. Nếu cấp quyền đọc toàn bộ bảng cho mọi người trong nhóm chỉ để họ chạy một truy vấn tổng hợp, tổ chức đã mở rộng phạm vi tiếp cận dữ liệu vượt quá nhu cầu công việc.

Trong chương **Trách nhiệm với dữ liệu** của dịch vụ **DATA_ANALYTICS**, bài này trình bày cách xác định ai được xem dữ liệu nào, vì mục đích gì, trong thời gian bao lâu và bằng cơ chế kiểm soát nào. Phân quyền là một phần của quản trị dữ liệu có trách nhiệm: bảo vệ quyền riêng tư, giảm rủi ro lộ lọt, duy trì chất lượng quyết định và giúp tổ chức chứng minh được việc truy cập đã được kiểm soát.

**Toàn bộ tên tổ chức, cá nhân, dữ liệu, vai trò và con số trong ví dụ là dữ liệu tổng hợp để học tập.** Không dùng dữ liệu khách hàng thật trong ví dụ hoặc bài tập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt dữ liệu công khai, nội bộ, bí mật và dữ liệu nhạy cảm.
2. Nhận diện dữ liệu cá nhân, định danh trực tiếp và quasi-identifiers.
3. Áp dụng data minimization và purpose limitation cho yêu cầu phân tích.
4. Thiết kế quyền theo least privilege và need-to-know.
5. Phân biệt RBAC, ABAC và quyền theo thuộc tính dữ liệu.
6. Tổ chức quy trình yêu cầu, phê duyệt, cấp, rà soát và thu hồi quyền.
7. Dùng row-level security, column-level privileges, views và masking.
8. Chọn cách pseudonymization, aggregation hoặc anonymization phù hợp.
9. Quản lý encryption, secrets, export và môi trường phân tích.
10. Thiết kế audit logs, access reviews và quy trình break-glass.
11. Đánh giá rủi ro khi chia sẻ dữ liệu với đối tác hoặc công cụ bên ngoài.
12. Xác định retention, deletion và xử lý dữ liệu trong backup.
13. Viết ví dụ SQL, Python và R theo nguyên tắc truy cập tối thiểu.
14. Đưa ra checklist kiểm tra trước khi cấp quyền hoặc phát hành dataset.

## 2. Phân quyền giải quyết vấn đề gì?

Phân quyền truy cập trả lời bốn câu hỏi:

- **Ai?** Người dùng, nhóm, service account hoặc ứng dụng nào?
- **Được làm gì?** Đọc, ghi, cập nhật, xóa, export, chia sẻ hay quản trị?
- **Trên dữ liệu nào?** Bảng, cột, dòng, file, dashboard, workspace hoặc môi trường nào?
- **Trong điều kiện nào?** Mục đích, thời hạn, thiết bị, vị trí, mức độ tin cậy và trạng thái phê duyệt nào?

Không nên xem `SELECT` là một quyền vô hại. Một truy vấn đọc có thể tiết lộ hàng nghìn hồ sơ, tạo file export hoặc kết hợp nhiều bảng để tái nhận diện một cá nhân. Quyền đọc, quyền export, quyền chia sẻ và quyền quản trị cần được đánh giá riêng.

### 2.1. Tài sản dữ liệu và bề mặt truy cập

Tài sản cần bảo vệ không chỉ là bảng raw:

| Tài sản | Ví dụ | Rủi ro |
| --- | --- | --- |
| Raw tables | Hồ sơ khách hàng, giao dịch | Lộ dữ liệu trực tiếp |
| Curated datasets | Bảng phân tích đã join | Ghép nối làm tăng khả năng nhận diện |
| Derived features | Tuổi, phân khúc, điểm rủi ro | Suy luận thuộc tính nhạy cảm |
| Dashboards | Bộ lọc theo vùng/nhóm nhỏ | Disclosure qua drill-down |
| Exports | CSV, Excel, notebook output | Mất kiểm soát sau khi tải |
| Logs | Query text, request metadata | Lộ giá trị nhạy cảm trong log |
| Backups | Snapshot, archive | Dữ liệu tồn tại sau khi xóa ở hệ thống chính |
| Credentials | Token, key, service identity | Truy cập trái phép quy mô lớn |

Phải quản lý **đường đi của dữ liệu** từ nguồn đến nơi sử dụng và nơi lưu bản sao. Chỉ khóa bảng nguồn mà quên file CSV đã export thì không bảo vệ được dữ liệu.

## 3. Phân loại dữ liệu trước khi thiết kế quyền

Một hệ thống phân loại hữu ích phải giúp người dùng hiểu mức độ bảo vệ cần thiết và quyết định kiểm soát phù hợp. Ví dụ bốn mức:

| Mức | Nhãn | Mô tả | Ví dụ |
| --- | --- | --- | --- |
| **L0** | Public | Được phép công bố rộng rãi | Tài liệu công khai đã duyệt |
| **L1** | Internal | Chỉ dùng trong tổ chức | Tài liệu quy trình nội bộ |
| **L2** | Confidential | Chỉ nhóm được ủy quyền | Kế hoạch doanh thu chưa công bố, dữ liệu hợp đồng |
| **L3** | Restricted / Sensitive | Cần kiểm soát chặt và có lý do truy cập cụ thể | Dữ liệu cá nhân nhạy cảm, hồ sơ định danh, thông tin tài chính cá nhân hoặc dữ liệu xác thực |

Tên mức và ví dụ cần được tổ chức thống nhất. Không mặc định mọi trường chứa thông tin cá nhân có cùng mức rủi ro; cần xét nội dung, khả năng liên kết, tác động nếu lộ và bối cảnh sử dụng.

### 3.1. Dữ liệu cá nhân và dữ liệu nhạy cảm

**Dữ liệu cá nhân** là thông tin gắn với một cá nhân đã được xác định hoặc có thể xác định. Nó có thể là:

- Định danh trực tiếp: tên, số điện thoại, email, mã khách hàng có thể tra ngược.
- Định danh gián tiếp: ngày sinh, khu vực nhỏ, nghề nghiệp, thời điểm giao dịch.
- Dữ liệu hành vi: lịch sử tìm kiếm, lượt xem, vị trí, tương tác, lịch sử mua.
- Dữ liệu suy luận: phân khúc, propensity score hoặc thuộc tính được mô hình dự đoán.

**Dữ liệu cá nhân nhạy cảm** là nhóm dữ liệu có thể gây tác động nghiêm trọng hơn nếu bị sử dụng sai hoặc tiết lộ. Tùy pháp luật và chính sách áp dụng, ví dụ có thể bao gồm thông tin sức khỏe, sinh trắc học, tài chính cá nhân, đời sống riêng tư, dữ liệu định vị chi tiết hoặc các thuộc tính được pháp luật xếp vào nhóm nhạy cảm. Cần dùng định nghĩa pháp lý/chính sách hiện hành của tổ chức và thị trường liên quan, không tự suy ra phạm vi pháp lý chỉ từ tên cột.

Thông tin doanh nghiệp không nhất thiết là dữ liệu cá nhân, nhưng vẫn có thể là bí mật kinh doanh hoặc thông tin hạn chế truy cập.

### 3.2. Quasi-identifiers và rủi ro ghép nối

Một thuộc tính riêng lẻ có vẻ không nhận diện được ai, nhưng tổ hợp có thể rất đặc trưng:

- Tuổi chính xác + phường/xã + nghề nghiệp.
- Thời điểm giao dịch + số tiền + cửa hàng.
- Mã bưu chính nhỏ + ngày sinh + giới tính.

Ví dụ một bảng đã bỏ tên và số điện thoại vẫn có thể bị liên kết với dữ liệu công khai khác. Vì vậy, **xóa tên không tự động làm dữ liệu ẩn danh**.

### 3.3. Phân loại ở cấp dataset, cột và dòng

Một bảng có thể chứa nhiều mức phân loại. Ví dụ:

| Trường | Nhãn ví dụ | Lý do |
| --- | --- | --- |
| booking_date | L1/L2 | Dữ liệu nghiệp vụ; kết hợp nhiều trường có thể nhạy cảm |
| region_code | L1/L2 | Vùng rộng ít nhận diện hơn địa chỉ chi tiết |
| customer_email | L3 | Định danh trực tiếp |
| phone_number | L3 | Định danh trực tiếp |
| payment_amount | L2/L3 | Có thể là thông tin tài chính cá nhân |
| health_note | L3 | Nội dung nhạy cảm nếu gắn với cá nhân |
| customer_segment | L2/L3 | Có thể suy luận thuộc tính hoặc hành vi |

Nhãn cuối cùng phụ thuộc mục đích, nguồn, khả năng join và policy. Cần metadata/owner chịu trách nhiệm phân loại, không để analyst tự đoán rồi tự cấp quyền.

## 4. Data minimization và purpose limitation

Hai nguyên tắc định hướng một yêu cầu phân tích có trách nhiệm:

**Data minimization:** chỉ thu thập, truy cập và giữ những trường/độ chi tiết cần thiết cho mục tiêu đã xác định.

**Purpose limitation:** dùng dữ liệu theo mục đích đã được phê duyệt; nếu đổi mục đích, đánh giá lại quyền, cơ sở xử lý, thông báo/consent khi cần và rủi ro mới.

Ví dụ câu hỏi: “Tỷ lệ đặt chỗ theo khu vực có thay đổi sau khi giao diện mới ra mắt không?”

| Trường | Có cần cho câu hỏi? | Cách xử lý |
| --- | --- | --- |
| booking_id | Cần để deduplicate | Dùng ID nội bộ/pseudonymous trong workspace kiểm soát |
| booking_date | Cần | Dùng ngày/tuần theo metric |
| region_code | Cần | Dùng vùng đủ rộng |
| ui_variant | Cần | Gắn treatment/control |
| customer_email | Không | Không cấp cho analyst |
| phone_number | Không | Không cấp |
| street_address | Thường không | Tổng hợp thành region trước khi chia sẻ |
| payment_card_number | Không | Không đưa vào analytics dataset |

Trước khi cấp quyền, hãy hỏi:

1. Câu hỏi kinh doanh cụ thể là gì?
2. Ai là decision owner và người phân tích?
3. Những biến nào thực sự cần?
4. Độ chi tiết nhỏ nhất có thể dùng là gì?
5. Có thể dùng dữ liệu tổng hợp hoặc pseudonymous không?
6. Thời hạn cần truy cập là bao lâu?
7. Kết quả sẽ được lưu, export hoặc chia sẻ ở đâu?

Nếu câu hỏi có thể trả lời bằng dữ liệu tổng hợp, không cấp raw records chỉ vì chúng tiện truy vấn hơn.

## 5. Các nguyên tắc cấp quyền cốt lõi

### 5.1. Least privilege

Chỉ cấp **quyền tối thiểu cần thiết** để hoàn thành nhiệm vụ đã duyệt. Analyst chỉ cần đọc view đã loại bỏ định danh thì không nên có SELECT trên raw customer table. Người chạy báo cáo định kỳ chỉ cần quyền đọc snapshot đã publish, không cần quyền sửa bảng nguồn.

### 5.2. Need-to-know

Có quan hệ công việc với một dự án không đồng nghĩa cần xem mọi dữ liệu của dự án. Quyền truy cập phải gắn với nhiệm vụ cụ thể, đối tượng dữ liệu và phạm vi thời gian.

### 5.3. Default deny

Nếu không có policy hoặc grant rõ ràng, mặc định từ chối. Không suy quyền từ việc người dùng “đã từng truy cập được” hoặc “đang ở cùng phòng ban”.

### 5.4. Separation of duties

Tách trách nhiệm quan trọng:

- Data owner phê duyệt mục đích và phạm vi.
- Data steward/privacy/security xác nhận phân loại và biện pháp.
- Platform administrator thực thi grant theo phê duyệt.
- Analyst sử dụng dữ liệu trong phạm vi được cấp.
- Auditor/reviewer kiểm tra logs và quyền định kỳ.

Một người có thể đảm nhiệm nhiều vai trò ở tổ chức nhỏ, nhưng quyền tự phê duyệt và tự cấp quyền nhạy cảm cho chính mình cần được kiểm soát độc lập.

### 5.5. Time-bound access

Quyền tạm thời nên có ngày hết hạn. Không giữ quyền của dự án cũ chỉ vì chưa có ai thu hồi. Đối với truy cập đặc biệt, có thể dùng **just-in-time access**: yêu cầu, phê duyệt, cấp trong khoảng ngắn và tự động thu hồi.

### 5.6. Defense in depth

Không dựa vào một lớp kiểm soát. Kết hợp identity, role, policy, database permissions, row/column filtering, masking, encryption, audit và giám sát export.

## 6. RBAC: phân quyền theo vai trò

**Role-Based Access Control (RBAC)** gán quyền cho role; người dùng nhận quyền thông qua membership trong role.

Ví dụ:

| Role | Quyền mẫu | Người dùng phù hợp |
| --- | --- | --- |
| analytics_reader | Đọc curated views đã duyệt | Analyst cần KPI tổng hợp |
| experiment_analyst | Đọc experiment dataset pseudonymous | Analyst chạy A/B |
| data_steward | Xem metadata, quản lý classification workflow | Data steward |
| source_operator | Ingest/repair partition theo phạm vi | Data engineering |
| privacy_reviewer | Xem yêu cầu và audit evidence | Privacy/security reviewer |
| platform_admin | Quản trị hạ tầng và role grants | Admin được ủy quyền |

RBAC dễ quản lý khi các nhóm công việc ổn định. Tuy nhiên, một role analyst quá rộng có thể cấp quyền vượt nhu cầu cho tất cả thành viên. Cần tách role theo **mức dữ liệu, môi trường và tác vụ**; không tạo role bao gồm quyền admin chỉ để giải quyết một lỗi truy vấn.

### 6.1. Role không phải danh tính

Không chia sẻ một tài khoản database chung giữa nhiều analyst. Dùng identity riêng để audit có thể xác định ai đã truy cập. Service account dành cho workload tự động, không dùng như tài khoản cá nhân.

## 7. ABAC: phân quyền theo thuộc tính

**Attribute-Based Access Control (ABAC)** quyết định quyền dựa trên thuộc tính của:

- **Subject:** người dùng/nhóm, phòng ban, vị trí, training status, employment status.
- **Resource:** classification, owner, dataset, region, data domain.
- **Action:** read, write, export, share, delete.
- **Environment/context:** thời gian, thiết bị, network, ticket, approval và purpose.

Ví dụ policy diễn đạt bằng lời:

> Cho phép analyst đọc view booking_region_weekly nếu analyst thuộc nhóm Analytics, đã hoàn tất đào tạo dữ liệu, dự án còn hiệu lực, mục đích truy cập được duyệt và view có classification tối đa L2. Không cho phép export raw rows.

ABAC linh hoạt hơn RBAC trong các trường hợp quyền phụ thuộc region, purpose, sensitivity hoặc thời hạn. Tuy nhiên policy phức tạp có thể khó hiểu và khó debug. Nên dùng RBAC làm lớp vai trò cơ bản và ABAC làm điều kiện bổ sung khi cần.

### 7.1. Ví dụ ma trận policy

| Subject | Resource | Action | Context | Quyết định |
| --- | --- | --- | --- | --- |
| Analyst nhóm A | View L1 | SELECT | Project active | Allow |
| Analyst nhóm A | Raw L3 | SELECT | Không có approval | Deny |
| Analyst nhóm A | View L2 | SELECT | Approval còn hạn | Allow theo scope |
| Analyst nhóm A | Raw L3 | EXPORT | Có SELECT nhưng không có export approval | Deny |
| Service account report | Snapshot L1 | SELECT | Workload identity hợp lệ | Allow |
| Intern | View L2 | SELECT | Không có role phù hợp | Deny |

Quyết định Allow cần được đánh giá cùng policy ưu tiên deny, điều kiện bắt buộc và cách xử lý khi thuộc tính thiếu. Nếu classification hoặc project_status là UNKNOWN, không nên mặc định cho phép.

## 8. Access lifecycle: từ yêu cầu đến thu hồi

Quy trình quyền nên có vòng đời rõ:

1. **Request:** người dùng nêu mục đích, dataset, trường, action và thời hạn.
2. **Validate:** kiểm tra identity, classification, purpose và data minimization.
3. **Approve:** data owner/authorized reviewer phê duyệt; thêm privacy/security review nếu rủi ro cao.
4. **Provision:** admin hoặc automation cấp đúng role/policy đã duyệt.
5. **Verify:** kiểm tra quyền thực tế bằng test account/scope.
6. **Monitor:** ghi audit logs, phát hiện truy vấn/export bất thường.
7. **Review:** xác nhận nhu cầu còn tồn tại theo chu kỳ hoặc khi dự án thay đổi.
8. **Revoke:** thu hồi khi hết hạn, chuyển nhóm, nghỉ việc, dự án đóng hoặc có incident.

### 8.1. Một access request tối thiểu

| Trường | Nội dung cần ghi |
| --- | --- |
| Request ID | Mã yêu cầu duy nhất |
| Requester | Identity cá nhân/service account |
| Business purpose | Câu hỏi/hoạt động cần dữ liệu |
| Resource | Dataset, view, bảng hoặc domain |
| Classification | Mức nhạy cảm đã xác nhận |
| Fields/rows | Cột và phạm vi dòng cần |
| Actions | Read, write, export, share |
| Environment | Dev, test, prod |
| Duration | Bắt đầu và hết hạn |
| Approver | Data owner và reviewer cần thiết |
| Safeguards | Masking, aggregation, secure workspace |
| Ticket/evidence | Tài liệu phê duyệt và policy reference |

Không ghi nội dung PII thô vào ticket chỉ để chứng minh vì sao cần quyền; mô tả category/field và tham chiếu an toàn.

### 8.2. Khi nào cần phê duyệt bổ sung?

Đánh giá nâng mức review nếu yêu cầu:

- Truy cập dữ liệu L3 hoặc dữ liệu cá nhân nhạy cảm.
- Export hàng loạt hoặc tải xuống thiết bị cá nhân.
- Join nhiều nguồn có thể tái nhận diện.
- Dùng dữ liệu cho mục đích mới hoặc mô hình mới.
- Chia sẻ cho vendor/đối tác hoặc công cụ bên ngoài.
- Truy cập production trực tiếp, ghi/sửa/xóa dữ liệu.
- Kéo dài quyền sau thời hạn dự án.

Mức phê duyệt cụ thể phụ thuộc policy tổ chức và nghĩa vụ pháp lý áp dụng.

~~~mermaid
flowchart TD
  A[Access request] --> B[Validate purpose and classification]
  B --> C{Minimized and policy-compliant?}
  C -- No --> D[Reject or redesign request]
  C -- Yes --> E[Owner and required reviews approve]
  E --> F[Provision least-privilege access]
  F --> G[Verify effective permissions]
  G --> H[Monitor and audit]
  H --> I[Periodic or event-triggered review]
  I --> J{Still needed and approved?}
  J -- Yes --> H
  J -- No --> K[Revoke and verify removal]
~~~

## 9. Kiểm soát quyền ở nhiều lớp

Không có một câu lệnh GRANT nào giải quyết toàn bộ rủi ro. Nên thiết kế các lớp:

| Lớp | Câu hỏi | Biện pháp |
| --- | --- | --- |
| Identity | Ai đang truy cập? | SSO, MFA, workload identity |
| Role/policy | Được phép làm gì? | RBAC, ABAC, approval |
| Database | Được đọc/sửa object nào? | Schema/table/column privileges |
| Row | Được thấy dòng nào? | Row-level security |
| Column | Được thấy trường nào? | Column grants, safe views |
| Output | Có được export/chia sẻ? | Export policy, download controls |
| Environment | Truy cập từ đâu? | Secure workspace, network/device policy |
| Monitoring | Có dấu hiệu lạm dụng? | Audit, anomaly detection, alert |

Các lớp phải nhất quán. Một view đã che email nhưng người dùng vẫn có quyền đọc raw table thì masking không còn tác dụng.

## 10. Column-level access, views và masking

### 10.1. Column-level privileges

Một số database cho phép cấp quyền trên từng cột. Analyst có thể đọc `booking_date`, `region_code`, `status` mà không được đọc `customer_email`. Tuy nhiên, cú pháp và hành vi phụ thuộc database; cần test bằng identity thực tế và kiểm tra quyền kế thừa từ role khác.

### 10.2. Safe views

Thường nên tạo view chuyên biệt cho mục đích analytics:

~~~sql
CREATE SCHEMA IF NOT EXISTS analytics_safe;

CREATE VIEW analytics_safe.booking_region_daily AS
SELECT
  CAST(booking_created_at AS DATE) AS business_date,
  region_code,
  status,
  COUNT(DISTINCT booking_id) AS booking_count
FROM curated.booking_events
GROUP BY
  CAST(booking_created_at AS DATE),
  region_code,
  status;
~~~

View này chỉ trả dữ liệu tổng hợp theo ngày, vùng và trạng thái. Trước khi dùng trong production cần xác nhận timezone dùng để tạo business date, cách xử lý duplicate/status updates và ngưỡng nhóm nhỏ. Không nên cho phép analyst truy cập raw schema chỉ vì view chưa được tạo đúng.

### 10.3. Masking

Masking thay đổi cách hiển thị giá trị:

- Email: chỉ hiện phần tối thiểu cần thiết, nếu vẫn cần nhận diện.
- Phone: chỉ hiện vài chữ số cuối cho bộ phận hỗ trợ được phê duyệt.
- Địa chỉ: chuyển thành quận/tỉnh hoặc vùng lớn.
- ID: thay bằng token/pseudonymous key.

Masking có thể là **static** (tạo bản sao đã biến đổi) hoặc **dynamic** (hiển thị khác nhau theo quyền). Masking không tự bảo vệ bản gốc, không ngăn mọi phép join và không bảo đảm ẩn danh. Cần kiểm soát cả đường truy cập raw và output.

### 10.4. Ngưỡng nhóm nhỏ trong dashboard

Một dashboard hiển thị tỷ lệ cho một vùng chỉ có một hoặc hai người có thể tiết lộ thông tin ngay cả khi không có tên. Có thể áp dụng suppression/minimum group size, làm tròn hoặc gộp nhóm. Ngưỡng phải được xác định theo rủi ro và policy, không có một con số phổ quát phù hợp mọi trường hợp.

Ngoài ngưỡng nhóm, hãy kiểm tra **differencing attacks**: người dùng có thể lọc hai lần gần giống nhau rồi lấy hiệu để suy ra một cá nhân. Giới hạn tổ hợp filter, lịch sử truy vấn hoặc dùng kỹ thuật bảo vệ thống kê khi cần.

## 11. Row-level security (RLS)

RLS giới hạn những dòng mà identity có thể đọc hoặc thay đổi. Ví dụ analyst chỉ được xem vùng được phân công.

~~~sql
ALTER TABLE curated.booking_events
  ENABLE ROW LEVEL SECURITY;

CREATE POLICY booking_region_read
ON curated.booking_events
FOR SELECT
TO region_analyst
USING (
  region_code = current_setting(
    'app.allowed_region',
    true
  )
);
~~~

Đây là **minh họa PostgreSQL**. Biến session `app.allowed_region` không được để người dùng tự do đặt thành vùng bất kỳ. Ứng dụng phải xác thực identity, kiểm tra quyền từ nguồn tin cậy và thiết lập context an toàn trong transaction. Nếu client có thể tự đặt session variable, họ có thể giả mạo region.

### 11.1. Các điểm phải kiểm tra với RLS

- Role có quyền `BYPASSRLS` hoặc là table owner không?
- Có cần `FORCE ROW LEVEL SECURITY` để table owner cũng chịu policy?
- Có policy cho cả SELECT, INSERT, UPDATE và DELETE phù hợp?
- Có đường truy cập qua view, function, materialized view hoặc export bypass policy?
- Connection pool có reset session context giữa các request không?
- Service account có quyền rộng hơn người dùng cuối không?
- Có test cross-region bằng hai identity độc lập không?

RLS là lớp kiểm soát quan trọng, nhưng không thay thế data minimization, audit và review thiết kế.

Với PostgreSQL, table owner thường có thể bỏ qua RLS. Có thể cân nhắc `FORCE ROW LEVEL SECURITY` để policy áp dụng cả table owner, nhưng cần đánh giá tác động với maintenance jobs và service accounts. Superuser và role có `BYPASSRLS` vẫn có thể vượt qua. Hãy test theo đúng identity chạy query trong production.

## 12. SQL: cấp quyền theo role tối thiểu

Ví dụ PostgreSQL với một role chỉ đọc view analytics:

~~~sql
CREATE ROLE analytics_reader NOLOGIN;

GRANT USAGE ON SCHEMA analytics_safe
TO analytics_reader;

GRANT SELECT ON
  analytics_safe.booking_region_daily
TO analytics_reader;

REVOKE ALL ON SCHEMA raw
FROM analytics_reader;

REVOKE ALL ON ALL TABLES IN SCHEMA curated
FROM analytics_reader;
~~~

Gán một identity đã được phê duyệt vào role:

~~~sql
GRANT analytics_reader TO analyst_042;
~~~

Ví dụ này giả định role không nhận quyền rộng qua membership khác. Trong PostgreSQL cần kiểm tra **effective privileges**, inherited roles, PUBLIC grants, ownership và default privileges; `REVOKE` trên một role không tự xóa quyền được cấp trực tiếp hoặc từ role khác.

### 12.1. Quyền cho object tạo mới

Khi tạo view/bảng mới, kiểm tra default privileges để role đọc chỉ nhận quyền trên object được dự kiến:

~~~sql
ALTER DEFAULT PRIVILEGES
FOR ROLE analytics_publisher
IN SCHEMA analytics_safe
GRANT SELECT ON TABLES TO analytics_reader;
~~~

Default privileges áp dụng theo object owner và thời điểm tạo; nó không tự cấp quyền cho mọi object cũ. Cần quản lý migrations và audit grant thực tế.

### 12.2. Không cấp quyền quản trị để sửa lỗi đọc

Không dùng các quyền như `SUPERUSER`, `CREATEDB`, `CREATEROLE`, ownership hoặc `BYPASSRLS` để xử lý lỗi truy vấn thông thường. Hãy xác định đúng object/action cần thiết và tạo grant nhỏ nhất có thể.

### 12.3. Phương án thay thế: column-level grant

Nếu một use case thật sự cần truy cập row-level nhưng chỉ một số cột, có thể dùng phương án dưới đây thay cho role chỉ đọc safe view:

~~~sql
REVOKE ALL ON TABLE curated.booking_events
FROM analytics_reader;

GRANT SELECT (
  booking_id,
  booking_created_at,
  region_code,
  status
)
ON curated.booking_events
TO analytics_reader;
~~~

Đây là ví dụ PostgreSQL. Quyền column-level được cộng với các quyền khác; nếu role nhận table-level SELECT qua role membership khác, nó vẫn có thể đọc mọi cột. Cần kiểm tra effective privileges, PUBLIC và ownership trước khi kết luận email đã bị chặn.

Với view, PostgreSQL 15+ có tùy chọn `security_invoker`:

~~~sql
CREATE OR REPLACE VIEW analytics_safe.booking_region_daily
WITH (security_invoker = true)
AS
SELECT
  CAST(booking_created_at AS DATE) AS business_date,
  region_code,
  status,
  COUNT(DISTINCT booking_id) AS booking_count
FROM curated.booking_events
GROUP BY
  CAST(booking_created_at AS DATE),
  region_code,
  status;
~~~

Tùy chọn này làm quyền truy cập underlying objects được kiểm tra theo invoker và ảnh hưởng cách RLS được áp dụng. Nếu dùng view theo owner privileges hoặc security-definer function, cần review riêng để tránh vô tình bypass policy.

## 13. Pseudonymization, tokenization và anonymization

Ba khái niệm này khác nhau:

| Kỹ thuật | Cách hoạt động | Khả năng liên kết lại | Lưu ý |
| --- | --- | --- | --- |
| **Pseudonymization** | Thay identifier bằng mã giả | Có thể nếu còn mapping/key | Dữ liệu vẫn có thể là dữ liệu cá nhân |
| **Tokenization** | Dùng token thay giá trị gốc, mapping giữ riêng | Có qua token vault | Bảo vệ mapping bằng quyền riêng |
| **Anonymization** | Giảm khả năng nhận diện cá nhân tới mức phù hợp theo bối cảnh | Không nên còn cách liên kết hợp lý | Cần đánh giá tái nhận diện và dữ liệu phụ trợ |

### 13.1. Hash không tự động là anonymization

Hash email không có secret có thể bị dò bằng dictionary vì không gian email/giá trị phổ biến có thể đoán được. Thêm salt công khai giúp chống precomputed tables nhưng không ngăn việc thử giá trị có cấu trúc. HMAC với secret key bảo vệ tốt hơn cho mục đích pseudonymous matching, nhưng vẫn cho phép liên kết ổn định và vẫn cần bảo vệ key.

Không dùng một hash ổn định làm “ẩn danh” nếu người nhận có thể liên kết nhiều bộ dữ liệu hoặc tìm mapping qua nguồn khác.

### 13.2. Pseudonymous IDs cho phân tích

Nếu cần nối nhiều bảng theo cùng một khách hàng, dùng token nội bộ ổn định trong môi trường kiểm soát:

- Mapping gốc–token lưu trong vault/schema tách biệt.
- Analyst chỉ đọc token, không đọc mapping.
- Secret/key chỉ service được ủy quyền mới dùng.
- Token có scope theo mục đích nếu không cần liên kết xuyên dự án.
- Có quy trình rotation/revocation và kiểm tra export.

### 13.3. Anonymization là đánh giá rủi ro, không phải một thao tác

Xóa tên, làm tròn tuổi hoặc gộp vùng có thể giảm rủi ro nhưng chưa chắc đủ. Cần xem:

- Quasi-identifiers còn lại.
- Quy mô nhóm và tính hiếm của thuộc tính.
- Dữ liệu công khai hoặc dữ liệu đối tác có thể join.
- Số lần truy vấn và khả năng differencing.
- Thông tin nhạy cảm có thể suy ra.
- Bối cảnh người nhận và mục đích sử dụng.

Khi không thể chứng minh rủi ro nhận diện đã giảm phù hợp, tiếp tục coi dataset là restricted/pseudonymous và áp dụng kiểm soát tương ứng.

## 14. Tổng hợp, suppression và differential privacy

### 14.1. Aggregation

Tổng hợp theo tuần/vùng rộng có thể giảm rủi ro so với chia sẻ từng record. Tuy vậy, tổng hợp vẫn có thể nhạy cảm nếu nhóm nhỏ hoặc một cá nhân chiếm phần lớn giá trị.

### 14.2. Suppression và generalization

- **Suppression:** ẩn ô/nhóm có số lượng quá nhỏ.
- **Generalization:** chuyển tuổi chính xác thành nhóm tuổi, địa chỉ thành tỉnh/vùng rộng, timestamp thành tuần.
- **Rounding:** làm tròn số liệu khi độ chính xác chi tiết không cần thiết.

Khi suppress một ô, xem cả tổng hàng/cột và các ô còn lại để tránh suy ngược bằng phép trừ.

### 14.3. Differential privacy (DP)

Differential privacy là một khuôn khổ toán học để giới hạn mức một cá nhân ảnh hưởng tới đầu ra thống kê. Một cơ chế DP được thiết kế đúng có thể bổ sung noise và quản lý privacy budget. Nó không phải thao tác thêm một ít random noise vào bảng rồi tuyên bố dữ liệu đã an toàn.

Khi sử dụng DP, cần xác định:

- Đơn vị privacy: người, hộ gia đình, thiết bị hay giao dịch.
- Adjacency definition: hai dataset được coi là khác nhau ở điểm nào.
- Privacy parameters, thường ký hiệu epsilon/delta.
- Contribution bounding/clipping và query sensitivity.
- Cách quản lý composition/privacy budget qua nhiều truy vấn.
- Mức utility/accuracy còn đủ cho quyết định không.

DP phù hợp với một số công bố thống kê hoặc analytics có yêu cầu bảo vệ mạnh, nhưng không thay thế quyền truy cập, bảo mật hạ tầng và mục đích xử lý hợp lệ.

## 15. Encryption và quản lý khóa

### 15.1. Encryption in transit

Mã hóa dữ liệu khi truyền giữa client, warehouse, storage và service bằng giao thức an toàn đã được tổ chức phê duyệt. Kiểm tra certificate validation và không tắt TLS verification để “sửa nhanh” lỗi kết nối.

### 15.2. Encryption at rest

Mã hóa ở storage, database, snapshot, backup và thiết bị lưu trữ. Cần biết phạm vi bảo vệ: disk encryption không tự bảo vệ dữ liệu khỏi một identity ứng dụng đã được cấp quyền đọc.

### 15.3. Key management

- Dùng KMS/HSM hoặc secret management service phù hợp.
- Phân tách quyền sử dụng key và quyền quản trị key.
- Rotation theo policy, có kiểm tra khả năng giải mã dữ liệu cũ.
- Không ghi key trong notebook, source code, query history hoặc log.
- Audit việc decrypt và cấp quyền sử dụng key.
- Có quy trình revoke/rotate khẩn cấp khi nghi ngờ lộ secret.

Mã hóa bảo vệ dữ liệu ở một số trạng thái lưu/truyền; **authorization vẫn quyết định ai được sử dụng dữ liệu sau khi giải mã**.

## 16. Quản lý export, notebook và môi trường phân tích

Một analyst có thể có quyền đọc view an toàn nhưng vô tình tạo bản sao nhạy cảm trong notebook hoặc thư mục đồng bộ. Cần quản lý cả output:

- Ưu tiên secure workspace có identity, logging và policy download.
- Hạn chế export raw rows; chỉ cho export aggregate đã qua kiểm tra.
- Đặt giới hạn row count, file size và destination.
- Không lưu PII trong notebook outputs, screenshots, logs hoặc commit.
- Dùng synthetic data cho demo, training và unit tests.
- Có expiration/retention cho temporary files, cached extracts và notebook artifacts.
- Không tải dữ liệu production về máy cá nhân nếu policy không cho phép.
- Kiểm tra quyền của người nhận trước khi chia sẻ dashboard hoặc file.

### 16.1. Notebook có thể lưu dữ liệu ngoài ý muốn

Notebook có thể giữ:

- Output của cell chứa sample rows.
- Variable state và cached data.
- Plot có nhãn/tooltip nhận diện cá nhân.
- Query text có literal identifier.
- File checkpoint hoặc autosave.

Trước khi chia sẻ notebook, xóa outputs nhạy cảm, rà soát metadata và xác nhận nguồn dữ liệu có được phép chia sẻ trong workspace đích.

### 16.2. Dev, test và production

| Môi trường | Dữ liệu nên dùng | Quyền |
| --- | --- | --- |
| Development | Synthetic hoặc sample đã duyệt | Developer access có kiểm soát |
| Test/QA | Synthetic hoặc pseudonymous dataset | QA role, scope giới hạn |
| Production | Dữ liệu thật theo purpose được duyệt | Least privilege, audit, approval |

Không sao chép raw production sang dev chỉ vì dễ debug. Nếu cần điều tra production, dùng secure workspace và quy trình break-glass/temporary access.

## 17. Chia sẻ dữ liệu với đối tác và công cụ bên ngoài

Chia sẻ dữ liệu tạo ra một boundary mới. Khi một file rời khỏi warehouse hoặc một vendor được kết nối, tổ chức cần biết dữ liệu đi đâu, ai kiểm soát, được dùng vào việc gì và được xóa khi nào.

Trước khi chia sẻ, xác minh:

1. Mục đích và phạm vi chia sẻ đã được owner phê duyệt.
2. Có cơ sở xử lý/chia sẻ phù hợp theo policy và pháp luật áp dụng.
3. Người nhận và hệ thống nhận đã được xác thực, đánh giá.
4. Dataset đã giảm trường và độ chi tiết tới mức cần thiết.
5. Kênh truyền, storage, encryption và access controls phù hợp.
6. Hợp đồng/data processing terms quy định purpose, retention, deletion, subprocessor và incident notification khi cần.
7. Có audit trail, người chịu trách nhiệm và cách thu hồi quyền.

Không gửi raw customer data vào tài khoản AI cá nhân, public notebook, paste site hoặc dịch vụ chưa được tổ chức duyệt. Nếu một công cụ chỉ cần câu hỏi và dữ liệu tổng hợp, không gửi dữ liệu định danh kèm theo.

### 17.1. Data sharing agreement tối thiểu

| Điều khoản | Câu hỏi |
| --- | --- |
| Purpose | Người nhận được dùng dữ liệu vào mục đích nào? |
| Scope | Những trường, population và time window nào? |
| Roles | Bên nào là owner/controller/processor theo mô hình áp dụng? |
| Security | Encryption, identity, access, logging ra sao? |
| Subprocessors | Có bên xử lý phụ nào? |
| Retention | Lưu đến khi nào? |
| Deletion | Xác nhận xóa cả bản sao/backup theo policy thế nào? |
| Incident | Báo sự cố cho ai và trong thời hạn nào? |
| Reuse | Có được dùng cho mục đích khác hoặc huấn luyện mô hình không? |
| Audit | Có quyền xác minh kiểm soát không? |

Phân vai pháp lý và nội dung hợp đồng cần privacy/legal owner xác nhận; analyst không tự kết luận chỉ từ kỹ thuật mã hóa.

## 18. Retention, deletion và data lifecycle

Không phải dữ liệu nào cũng nên giữ mãi. Lưu quá lâu làm tăng phạm vi ảnh hưởng nếu bị lộ, chi phí lưu trữ và khả năng sử dụng sai mục đích.

Một lifecycle có thể gồm:

1. **Collect:** thu thập theo mục đích và phạm vi được duyệt.
2. **Use:** xử lý trong môi trường và quyền phù hợp.
3. **Transform:** giảm định danh/tổng hợp khi có thể.
4. **Share:** chia sẻ có kiểm soát.
5. **Archive:** lưu theo retention và access policy.
6. **Delete/dispose:** xóa hoặc hủy theo quy trình, bao gồm bản sao trong phạm vi kiểm soát.

### 18.1. Retention schedule

| Loại dữ liệu | Quyết định cần có |
| --- | --- |
| Raw identifiable events | Mục đích, thời hạn, nghĩa vụ lưu và quyền truy cập |
| Pseudonymous analytics | Có còn cần liên kết theo user? Khi nào rotate/delete mapping? |
| Aggregate metrics | Có thể giữ lâu hơn nếu rủi ro nhận diện đã được đánh giá |
| Temporary exports | Hạn dùng ngắn, tự động cleanup |
| Notebook/cache | Expiration và kiểm tra output |
| Audit logs | Retention đủ cho điều tra và yêu cầu kiểm soát |
| Backups | Chu kỳ hết hạn và cách xử lý deletion request |

Không áp dụng một thời hạn chung cho mọi loại dữ liệu. Owner/privacy/legal phải xác định retention theo mục đích, nghĩa vụ và policy hiện hành.

### 18.2. Xóa dữ liệu trong hệ thống phân tán

Một record có thể xuất hiện trong:

- Raw warehouse và curated tables.
- Feature store, search index và cache.
- Notebook, file export và object storage.
- Replicas, snapshots và backups.
- Vendor/processor systems.

Deletion workflow cần inventory và dependency map để xác định nơi có bản sao. Backup immutable có thể có chu kỳ expiry thay vì xóa từng record ngay; phải có quy trình bảo vệ, hạn chế restore và áp dụng deletion sau restore phù hợp policy. Không tuyên bố đã xóa hoàn toàn chỉ vì xóa một dòng trong bảng chính.

### 18.3. Legal hold và retention exception

Nếu có legal hold, audit investigation hoặc nghĩa vụ lưu đặc biệt, không tự động xóa dữ liệu thuộc phạm vi đó. Ghi rõ owner, lý do, phạm vi, thời hạn review và quyền truy cập hạn chế. Exception phải được phê duyệt, không biến thành lưu trữ vô thời hạn không ai quản lý.

## 19. Access review và thu hồi quyền định kỳ

Quyền được cấp đúng hôm nay có thể trở nên dư thừa sau khi:

- Nhân viên chuyển nhóm hoặc nghỉ việc.
- Dự án kết thúc.
- Dataset đổi classification.
- Purpose thay đổi hoặc bị rút lại.
- Vendor contract kết thúc.
- Service account không còn workload sử dụng.

Một access review nên đối chiếu:

| Nội dung | Kiểm tra |
| --- | --- |
| Identity | Còn active? Có owner? |
| Role membership | Có còn cần cho nhiệm vụ? |
| Resource | Dataset/view có còn thuộc scope? |
| Actions | Có quyền export/write/admin thừa? |
| Approval | Còn hiệu lực? Có evidence? |
| Expiry | Đã hết hạn chưa? |
| Activity | Có sử dụng quyền gần đây? |
| Separation of duties | Có self-approval hoặc conflict? |

Activity thấp không tự chứng minh quyền vô dụng, nhưng là tín hiệu để owner xác nhận. Ngược lại, activity cao cũng không chứng minh truy cập phù hợp mục đích.

### 19.1. Joiner, mover, leaver

- **Joiner:** cấp role cơ bản theo job function; quyền dữ liệu nhạy cảm cần request riêng.
- **Mover:** đánh giá lại quyền cũ và cấp quyền mới; không cộng dồn mọi role qua các lần chuyển nhóm.
- **Leaver:** disable identity và revoke sessions/tokens/keys theo quy trình; xử lý service ownership và tài liệu được bàn giao.

Automate các trigger từ identity lifecycle, nhưng vẫn cần audit xác nhận việc thu hồi đã hoàn tất ở warehouse, BI, notebook platform và storage.

## 20. Break-glass access: truy cập khẩn cấp có kiểm soát

Break-glass là quyền truy cập đặc biệt khi sự cố nghiêm trọng cần hành động ngay và quy trình thường lệ không đáp ứng kịp.

Một quy trình nên có:

1. Trigger rõ ràng: incident ID, severity và hệ thống bị ảnh hưởng.
2. Identity riêng, MFA mạnh và quyền tối thiểu cho tình huống.
3. Thời hạn ngắn, tự động hết hạn.
4. Approval theo emergency policy; nếu cho phép phê duyệt hậu kiểm thì phải ghi lý do.
5. Logging đầy đủ và alert ngay khi quyền được dùng.
6. Post-incident review độc lập, xác minh thao tác và revoke quyền.

Không dùng break-glass để bỏ qua phê duyệt cho công việc thường ngày hoặc chạy phân tích vì tiện lợi.

## 21. Audit logs và giám sát truy cập

Audit log giúp trả lời: ai đã truy cập, lúc nào, vào tài nguyên nào, thực hiện action gì, theo request/purpose nào và kết quả ra sao.

Các trường có thể ghi:

| Field | Mô tả |
| --- | --- |
| event_id | ID log duy nhất |
| timestamp | Thời gian có timezone/UTC |
| actor_id | Identity cá nhân/service |
| role_context | Role/policy context tại thời điểm truy cập |
| resource_id | Dataset/table/view/file |
| action | SELECT, EXPORT, UPDATE, SHARE, GRANT |
| purpose_id | Ticket/purpose reference |
| scope | Row/column/region scope |
| decision | ALLOW/DENY |
| result | SUCCESS/FAILURE |
| client/workload | Ứng dụng hoặc service gọi |
| request_id | Correlation ID |

Không nhất thiết ghi toàn bộ query result hoặc giá trị PII vào log. Log có thể tự trở thành dữ liệu nhạy cảm; phải phân quyền, bảo vệ integrity và đặt retention.

### 21.1. Tín hiệu cần điều tra

- Một identity đọc lượng record lớn bất thường.
- Truy vấn ngoài giờ hoặc từ môi trường không quen thuộc.
- Nhiều lần truy cập bị DENY rồi thử scope rộng hơn.
- Export hàng loạt hoặc download vào destination chưa duyệt.
- Truy cập raw L3 sau thời gian dài không dùng.
- Service account thực hiện hành động ngoài workload dự kiến.
- Grant role/admin mới hoặc thay đổi policy.
- Một identity đọc nhiều region/customer groups không liên quan nhiệm vụ.

Đây là **signals**, không phải kết luận có vi phạm. Cần xem baseline, incident context, approval và giải thích của owner trước khi đóng cảnh báo.

## 22. Xử lý nghi ngờ truy cập trái phép hoặc lộ dữ liệu

Khi phát hiện sự cố:

1. Ghi nhận alert, thời điểm, identity, resource và phạm vi nghi ngờ.
2. Báo security/privacy incident owner theo quy trình.
3. Ngăn truy cập tiếp theo bằng revoke token/session/role phù hợp; cân nhắc kill switch.
4. Bảo toàn audit logs và evidence; không sửa/xóa log để che dấu vết.
5. Xác định dữ liệu, số người/record và downstream copies có thể bị ảnh hưởng.
6. Đánh giá việc chia sẻ ra ngoài, download và khả năng tái nhận diện.
7. Phối hợp privacy/legal/communications về nghĩa vụ thông báo theo policy/pháp luật áp dụng.
8. Khôi phục quyền tối thiểu và xác minh hệ thống an toàn.
9. Thực hiện root-cause analysis và cải tiến controls.

Không tự gửi thông báo cho khách hàng/đối tác hoặc kết luận nghĩa vụ pháp lý nếu chưa được incident owner ủy quyền.

### 22.1. Evidence preservation

Lưu thời gian, request IDs, relevant audit events, policy versions, grant history, file hashes và chain of custody khi cần. Giới hạn người được xem evidence vì log có thể chứa thông tin cá nhân. Không copy raw data rộng hơn chỉ để “điều tra cho chắc”.

## 23. Đánh giá rủi ro trước khi cấp quyền

Một risk assessment ngắn có thể xét:

| Yếu tố | Câu hỏi |
| --- | --- |
| Sensitivity | Dataset có dữ liệu cá nhân/nhạy cảm/bí mật không? |
| Identifiability | Có thể nhận diện trực tiếp hoặc qua join không? |
| Scale | Bao nhiêu record/người bị ảnh hưởng? |
| Access type | Read, write, export, admin hay share? |
| Purpose | Mục đích cụ thể và có được phê duyệt? |
| Recipient | Nội bộ, vendor hay công cụ bên ngoài? |
| Duration | Quyền cần trong bao lâu? |
| Reversibility | Có thể thu hồi/xóa bản sao không? |
| Impact | Nếu lộ/sai mục đích, tác động là gì? |
| Controls | Masking, aggregation, encryption, audit có đủ? |

### 23.1. Không chỉ nhân xác suất với tác động

Risk matrix có thể giúp ưu tiên nhưng không thay thế đánh giá định tính. Một rủi ro xác suất thấp vẫn có thể cần ngăn chặn nếu tác động rất nghiêm trọng hoặc có nghĩa vụ pháp lý. Một số điều kiện như thiếu cơ sở xử lý, không có approval bắt buộc hoặc vi phạm hard policy là **gates**, không thể bù bằng điểm rủi ro trung bình thấp.

### 23.2. Privacy impact assessment

Khi xử lý mới có quy mô lớn, dữ liệu nhạy cảm, profiling hoặc ghép nhiều nguồn, có thể cần đánh giá tác động quyền riêng tư theo quy trình tổ chức. Ghi rõ purpose, data flows, people affected, necessity/proportionality, risks, mitigations, residual risk và người phê duyệt. Analyst cung cấp dữ kiện kỹ thuật; privacy/legal owner xác nhận yêu cầu áp dụng.

## 24. Python: giảm dữ liệu trước khi phân tích

Ví dụ dùng pandas với DataFrame giả định có các cột định danh và trường phân tích. Quy tắc là tạo một dataset mới từ **allowlist** thay vì cố xóa từng trường nhạy cảm đã biết.

~~~python
import pandas as pd

raw = pd.DataFrame({
    "booking_id": ["b-001", "b-002", "b-003", "b-004"],
    "customer_email": [
        "a@example.test", "b@example.test",
        "c@example.test", "d@example.test"
    ],
    "phone_number": ["0900000001", "0900000002",
                     "0900000003", "0900000004"],
    "booking_date": [
        "2026-12-01", "2026-12-01",
        "2026-12-02", "2026-12-02"
    ],
    "region_code": ["NORTH", "NORTH", "SOUTH", "SOUTH"],
    "ui_variant": ["A", "B", "A", "B"],
    "status": ["CONFIRMED", "CANCELLED",
               "CONFIRMED", "CONFIRMED"],
})

purpose_fields = [
    "booking_date",
    "region_code",
    "ui_variant",
    "status",
]

analysis = raw.loc[:, purpose_fields].copy()
analysis["booking_date"] = pd.to_datetime(
    analysis["booking_date"],
    errors="raise"
)

assert set(analysis.columns) == set(purpose_fields)
assert "customer_email" not in analysis.columns
assert "phone_number" not in analysis.columns

summary = (
    analysis
    .groupby(
        ["booking_date", "region_code", "ui_variant", "status"],
        as_index=False,
        observed=True,
    )
    .size()
    .rename(columns={"size": "booking_count"})
)

print(summary)
~~~

Ví dụ này giảm trường trước khi phân tích và tạo kết quả tổng hợp. Trong production, allowlist phải được review theo purpose, classification và data contract; quyền truy cập raw cũng phải được kiểm soát ở nguồn. Chỉ chọn cột trong notebook không thay thế authorization tại database.

### 24.1. Không log sample records để debug

Thay vì in raw rows:

~~~python
print({
    "row_count": len(analysis),
    "columns": analysis.columns.tolist(),
    "missing_by_column": (
        analysis.isna().sum().to_dict()
    ),
})
~~~

Metadata tổng hợp thường đủ để debug schema/missingness mà không tiết lộ email, phone hoặc record cụ thể. Cũng cần kiểm tra tên cột, error messages và query parameters để tránh vô tình ghi PII.

## 25. Python: pseudonymous identifier với HMAC

Nếu phân tích cần nối nhiều bảng theo cùng một customer key nhưng analyst không cần email, một trusted service có thể tạo pseudonymous token bằng HMAC:

~~~python
import hashlib
import hmac

def make_customer_token(
    normalized_identifier: str,
    secret_key: bytes,
) -> str:
    message = normalized_identifier.strip().lower().encode(
        "utf-8"
    )
    digest = hmac.new(
        secret_key,
        message,
        hashlib.sha256,
    ).hexdigest()
    return digest

# secret_key phải được lấy từ secret manager trong
# service identity được phê duyệt; không hard-code.
~~~

HMAC giúp cùng một identifier tạo cùng token trong cùng key scope. Nhưng token vẫn **pseudonymous**, không phải anonymous: người có key hoặc mapping có thể liên kết lại. Nếu nhiều dự án không cần join với nhau, dùng key scope riêng để giảm khả năng liên kết chéo. Không chia secret key cho analyst hoặc ghi nó vào notebook/log.

## 26. R: tạo bảng tổng hợp không mang định danh trực tiếp

Ví dụ base R với dữ liệu tổng hợp:

~~~r
bookings <- data.frame(
  booking_date = as.Date(c(
    "2026-12-01", "2026-12-01",
    "2026-12-02", "2026-12-02"
  )),
  region_code = c("NORTH","NORTH","SOUTH","SOUTH"),
  ui_variant = c("A","B","A","B"),
  status = c(
    "CONFIRMED","CANCELLED",
    "CONFIRMED","CONFIRMED"
  )
)

summary <- aggregate(
  x = list(booking_count = rep(1L, nrow(bookings))),
  by = bookings[
    c("booking_date","region_code","ui_variant","status")
  ],
  FUN = sum
)

stopifnot(
  sum(summary$booking_count) == nrow(bookings),
  !any(c("customer_email","phone_number") %in%
         names(summary))
)
print(summary)
~~~

Không đưa dữ liệu nhạy cảm vào R environment chỉ để loại bỏ sau đó nếu nguồn có thể cấp một view đã giảm trường. RStudio/Quarto outputs, plots và saved workspace cũng phải theo policy lưu trữ.

## 27. PostgreSQL: xem xét quyền hiệu lực và quyền dư thừa

Một bảng role membership có thể giúp kiểm tra thành viên:

~~~sql
SELECT
  member.rolname AS member_role,
  granted.rolname AS granted_role,
  membership.admin_option
FROM pg_auth_members AS membership
JOIN pg_roles AS granted
  ON granted.oid = membership.roleid
JOIN pg_roles AS member
  ON member.oid = membership.member
ORDER BY member.rolname, granted.rolname;
~~~

Đây chỉ là một phần của access review. Cần kiểm tra thêm direct grants, PUBLIC, ownership, schema privileges, default privileges, database roles, cloud IAM và quyền trên BI/storage. Một người có thể nhận quyền qua nhiều đường khác nhau.

### 27.1. Audit truy vấn/export bất thường

Nếu audit events được chuẩn hóa trong bảng access_audit, có thể tìm identity có số lần export cao trong một khoảng:

~~~sql
SELECT
  actor_id,
  COUNT(*) AS export_events,
  COUNT(DISTINCT resource_id) AS resources_touched,
  MIN(occurred_at) AS first_seen,
  MAX(occurred_at) AS last_seen
FROM access_audit
WHERE action = 'EXPORT'
  AND occurred_at >= CURRENT_TIMESTAMP - INTERVAL '24 hours'
GROUP BY actor_id
HAVING COUNT(*) >= 5
ORDER BY export_events DESC;
~~~

Ngưỡng 5 lần/24 giờ chỉ để minh họa. Production cần baseline theo vai trò, volume, seasonality, workload và severity. Kết quả là danh sách cần review, không tự động kết luận vi phạm.

### 27.2. Kiểm tra quyền trên bảng nhạy cảm

Có thể xem một số table grants:

~~~sql
SELECT
  grantee,
  table_schema,
  table_name,
  privilege_type
FROM information_schema.role_table_grants
WHERE table_schema IN ('raw', 'curated')
ORDER BY table_schema, table_name, grantee;
~~~

View này không phải inventory hoàn chỉnh cho mọi loại quyền và mọi nền tảng. Kết hợp với role inheritance, column privileges, RLS policies, ownership và IAM ngoài database.

## 28. Kiểm thử phân quyền trước khi phát hành

Không chỉ kiểm tra rằng analyst được xem dữ liệu cần thiết. Phải kiểm tra cả những dữ liệu **không được xem**:

| Test | Identity | Kỳ vọng |
| --- | --- | --- |
| Đọc view tổng hợp được duyệt | analytics_reader | ALLOW |
| Đọc raw email column | analytics_reader | DENY |
| Đọc region ngoài scope | region_analyst | DENY |
| Export raw rows | experiment_analyst | DENY nếu chưa có approval |
| Đọc snapshot được workload cấp | report_service | ALLOW |
| Grant role cho người khác | analytics_reader | DENY |
| Đọc sau khi approval hết hạn | analyst_042 | DENY |
| Đọc qua role kế thừa ngoài dự kiến | analyst_042 | DENY |
| Dùng session context giả | region_analyst | DENY |

### 28.1. Negative testing

Negative test mô phỏng truy cập ngoài phạm vi bằng test identities và synthetic data. Không thử trên hồ sơ khách hàng thật, không dùng tài khoản người khác và không tạo truy vấn hàng loạt để “xem có bị chặn không”. Test phải được thực hiện trong môi trường/khung kiểm thử được ủy quyền.

### 28.2. Kiểm tra đường vòng

Rà soát:

- Raw table grants ngoài ý muốn.
- View owner/security-definer semantics.
- Materialized views và extracts.
- BI exports, scheduled email attachments.
- Notebook files, cache và temporary tables.
- Service accounts và inherited roles.
- Backup restore và data sharing destinations.

Một policy có vẻ đúng trong database có thể bị vô hiệu bởi một bản sao đã export hoặc một service account quá rộng.

## 29. Những sai lầm thường gặp

| Sai lầm | Vì sao rủi ro | Cách sửa |
| --- | --- | --- |
| Cấp quyền toàn raw schema cho mọi analyst | Vượt nhu cầu | Safe views/least privilege |
| Dùng tài khoản database chung | Không truy được actor | Identity riêng |
| Nghĩ SELECT là vô hại | Có thể đọc/export quy mô lớn | Đánh giá action và scope |
| Chỉ phân quyền ở dashboard | Raw API/warehouse vẫn mở | Defense in depth |
| Chỉ xóa tên và phone | Quasi-identifiers vẫn nhận diện | Đánh giá linkage/re-identification |
| Hash email không secret rồi gọi anonymous | Có thể dò dictionary | HMAC/tokenization và vẫn coi là pseudonymous |
| Dùng một role analyst quá rộng | Quyền tích lũy | Role theo domain/action/classification |
| Cấp quyền vĩnh viễn | Quyền cũ không được thu hồi | Expiry/JIT/access review |
| Người yêu cầu tự phê duyệt | Thiếu separation of duties | Owner/reviewer độc lập |
| Không kiểm tra inherited roles | Quyền dư vẫn tồn tại | Effective privilege review |
| Cho user tự đặt RLS context | Có thể giả mạo scope | Trusted identity context |
| Bỏ qua view owner semantics | Có thể bypass RLS | Security invoker/owner review |
| Export không có kiểm soát | Bản sao ra ngoài boundary | Secure export policy |
| In raw sample để debug | PII vào logs/notebook | Aggregate metadata |
| Copy production sang dev | Tăng exposure | Synthetic/pseudonymous data |
| Dùng masking như anonymization | Có thể join/reverse | Re-identification assessment |
| Suppress ô nhỏ nhưng quên totals | Suy ngược bằng differencing | Review cả bảng và truy vấn lặp |
| Thêm random noise tùy tiện rồi gọi DP | Không có guarantee | DP mechanism/privacy budget được thiết kế |
| Mã hóa ổ đĩa là đủ | App identity vẫn đọc được | Authorization + key controls |
| Để secret trong notebook | Lộ credential | Secret manager/workload identity |
| Audit log ghi cả query result | Log thành kho PII | Metadata tối thiểu, protected logs |
| Không quản lý backups | Dữ liệu tồn tại sau deletion | Backup expiry/restore workflow |
| Xóa ở warehouse rồi tuyên bố xóa hết | Còn cache/export/vendor | Data lineage/deletion inventory |
| Không rà soát quyền vendor | Access còn sau hợp đồng | Contract end/revoke review |
| Break-glass không hết hạn | Emergency role thành quyền thường trực | Short TTL/post-review |
| Cảnh báo được coi là kết luận vi phạm | False positive và unfairness | Contextual investigation |
| Risk score trung bình bù hard policy | Bỏ qua điều kiện bắt buộc | Hard gates và escalation |

## 30. Bài tập thực hành

Các bài **1–18** dùng tình huống tổng hợp ở phần đầu. Các bài **19–22** là tình huống độc lập; không cộng dữ liệu giữa các bài.

### Bài 1 — Phân loại trường dữ liệu

Phân loại customer_email, booking_date, region_code, payment_amount và health_note theo mức L0–L3. Nêu giả định và lý do.

### Bài 2 — Data minimization

Với câu hỏi tỷ lệ booking theo khu vực và UI variant, chọn các trường cần thiết từ bảng ví dụ. Trường nào không nên cấp?

### Bài 3 — Quasi-identifiers

Vì sao tuổi chính xác, phường/xã và nghề nghiệp có thể nhận diện một người khi ghép lại?

### Bài 4 — RBAC

Thiết kế hai role cho analyst cần KPI tổng hợp và analyst chạy experiment pseudonymous. Nêu quyền không được cấp.

### Bài 5 — ABAC

Viết một policy cho phép analyst đọc view L2 chỉ khi project active, training complete và approval còn hạn.

### Bài 6 — Access lifecycle

Liệt kê các bước từ request đến revoke. Ai nên phê duyệt purpose và ai thực thi grant?

### Bài 7 — Column access

Analyst cần region_code và booking_date nhưng không cần customer_email. Hãy mô tả cách cung cấp dữ liệu.

### Bài 8 — RLS

Một analyst chỉ được xem region NORTH. Vì sao không thể để client tự gửi session variable allowed_region=NORTH mà không xác thực?

### Bài 9 — Pseudonymization

Phân biệt tokenization, HMAC pseudonym và anonymization. Trường hợp nào vẫn là dữ liệu cá nhân có thể liên kết?

### Bài 10 — Masking

Dashboard có một ô hiển thị 1 khách hàng trong vùng nhỏ. Nêu ít nhất hai cách giảm disclosure risk và một hạn chế của mỗi cách.

### Bài 11 — Differential privacy

Vì sao thêm một số random noise vào bảng không đủ để tuyên bố đã áp dụng differential privacy?

### Bài 12 — Export

Analyst muốn tải 100.000 raw rows về máy cá nhân để chạy Python. Nêu các câu hỏi và biện pháp cần xem trước khi chấp thuận.

### Bài 13 — Retention

Một dự án kết thúc. Liệt kê các bản sao cần kiểm tra trước khi xác nhận dữ liệu đã được xóa.

### Bài 14 — Access review

Một nhân viên chuyển từ Analytics sang Sales nhưng vẫn còn role experiment_analyst. Hành động nào cần thực hiện?

### Bài 15 — Break-glass

Một sự cố production cần quyền đọc raw L3 trong 30 phút. Thiết kế kiểm soát cho tình huống khẩn cấp.

### Bài 16 — Audit

Một service account export dữ liệu lúc 02:00 và truy cập nhiều region ngoài workload. Nêu các evidence cần thu thập và bước đầu tiên.

### Bài 17 — Third-party sharing

Một vendor yêu cầu raw booking data để cải thiện dịch vụ. Liệt kê các điều khoản và safeguards cần được phê duyệt.

### Bài 18 — Negative testing

Viết năm test case chứng minh analyst chỉ đọc được view được duyệt và không thể truy cập raw L3.

### Bài 19 — Tình huống độc lập: quyền chồng lấn

Một identity bị DENY ở role A nhưng ALLOW thông qua role B. Vì sao không thể kết luận quyền đã bị thu hồi? Cần kiểm tra gì?

### Bài 20 — Tình huống độc lập: dữ liệu suy luận

Một mô hình tạo propensity score và customer segment từ lịch sử hành vi. Vì sao output vẫn cần classification/access review?

### Bài 21 — Tình huống độc lập: deletion và backup

Một khách hàng yêu cầu xóa dữ liệu nhưng bản backup immutable chỉ hết hạn sau chu kỳ lưu trữ. Hãy mô tả quy trình cần xác nhận với owner/privacy/legal.

### Bài 22 — Tình huống độc lập: mục đích mới

Dataset pseudonymous được duyệt cho A/B experiment. Một nhóm muốn dùng nó để chấm điểm tín dụng. Vì sao approval cũ không tự động bao phủ mục đích mới?

### Bài 23 — Access request

Soạn một request ngắn cho analyst cần dữ liệu booking theo vùng trong 14 ngày, chỉ đọc view L1, không export raw.

### Bài 24 — Risk assessment

Đánh giá rủi ro cho việc join region, exact timestamp, transaction amount và pseudonymous customer ID. Nêu các biện pháp giảm rủi ro.

### Bài 25 — Decision memo

Viết **6–9 câu** cho data owner, giải thích vì sao yêu cầu raw access nên được thay bằng curated view và các điều kiện cần trước khi cấp quyền.

## 31. Đáp án và hướng tự đối chiếu

<details>
<summary>Mở lời giải đầy đủ 25 bài tập</summary>

**Bài 1:** customer_email thường là **L3** vì định danh trực tiếp. booking_date có thể là **L1/L2**, nhưng cần nâng mức nếu kết hợp timestamp chính xác và các thuộc tính hiếm. region_code rộng thường là **L1/L2**; vùng quá nhỏ có thể làm tăng khả năng nhận diện. payment_amount có thể là **L2/L3** tùy liên kết cá nhân và mức chi tiết. health_note gắn với cá nhân là **L3** trong ví dụ. Đây là phân loại minh họa; data owner/policy phải xác nhận.

**Bài 2:** Các trường tối thiểu: booking_date (hoặc tuần), region_code ở độ rộng phù hợp, ui_variant và outcome/status. booking_id chỉ cần trong vùng kiểm soát để deduplicate, sau đó bỏ khỏi dataset phân tích nếu không cần liên kết. Không cấp customer_email, phone_number, street_address hoặc payment_card_number. Nếu outcome chỉ là conversion, có thể chỉ xuất một dòng tổng hợp theo ngày/vùng/variant.

**Bài 3:** Mỗi thuộc tính riêng có thể xuất hiện ở nhiều người, nhưng tổ hợp tuổi chính xác + địa bàn nhỏ + nghề nghiệp có thể rất hiếm. Người có dữ liệu phụ trợ có thể đối chiếu tổ hợp đó với hồ sơ khác để suy ra danh tính. Vì vậy phải đánh giá linkage và nhóm hiếm, không chỉ đếm số cột định danh trực tiếp đã xóa.

**Bài 4:** Role thứ nhất có thể là analytics_reader: SELECT trên view KPI tổng hợp L1, không có raw SELECT, export raw, write hoặc admin. Role thứ hai experiment_analyst: SELECT trên dataset pseudonymous đã duyệt, scope theo project/experiment và expiry, không có mapping/token vault access, raw identifiers hoặc quyền chia sẻ. Cả hai dùng identity riêng và audit.

**Bài 5:** Ví dụ policy: “ALLOW SELECT trên view L2 khi subject thuộc nhóm Analytics, training_status=complete, project_status=active, approval_status=approved, approval_expiry lớn hơn thời điểm hiện tại và purpose_id khớp request. DENY nếu bất kỳ thuộc tính bắt buộc nào là UNKNOWN, approval hết hạn hoặc resource classification vượt L2.” Export cần một action/policy riêng.

**Bài 6:** Request → validate purpose/classification/minimization → owner/reviewer approval → provision → verify effective permissions → monitor/audit → periodic review → revoke. Data owner phê duyệt purpose/phạm vi; platform administrator hoặc automation thực thi grant sau khi có approval. Với L3 hoặc use case rủi ro cao, cần privacy/security review theo policy.

**Bài 7:** Tạo safe view chỉ có booking_date và region_code (cùng metric fields thực sự cần). Có thể tổng hợp ở grain ngày/vùng trước khi cấp. Cấp SELECT trên view cho role phù hợp; xác minh role không có quyền raw qua membership khác. Không đưa customer_email vào view.

**Bài 8:** Nếu client tự gửi allowed_region=NORTH, người dùng có thể đổi giá trị thành SOUTH hoặc vùng khác. Context phải được tạo từ identity đã xác thực và quyền do server/policy engine kiểm tra, thiết lập an toàn trong transaction. Cần test cả connection pool/session reset và bypass qua view/service account.

**Bài 9:** Tokenization thay giá trị bằng token có mapping trong vault; HMAC tạo pseudonymous token bằng secret key và cho phép join ổn định trong key scope; anonymization cần giảm khả năng nhận diện/linkage phù hợp với bối cảnh. Token và HMAC vẫn có thể liên kết hoặc khôi phục qua mapping/key, nên vẫn phải coi là dữ liệu pseudonymous/nhạy cảm.

**Bài 10:** Có thể suppress ô có nhóm quá nhỏ hoặc generalize vùng/thời gian. Suppression có thể bị suy ngược từ tổng hàng/cột; generalization giảm độ chi tiết nhưng làm giảm utility và vẫn có thể còn quasi-identifiers. Cần kiểm tra differencing qua nhiều filter và truy vấn.

**Bài 11:** Differential privacy cần formalize adjacency, privacy unit, epsilon/delta, sensitivity/contribution bounds và composition/privacy budget. Noise tùy tiện không có guarantee định lượng và có thể vẫn để lộ cá nhân hoặc làm sai lệch kết quả. DP cũng không thay thế authorization, encryption hay mục đích xử lý hợp lệ.

**Bài 12:** Hỏi purpose, lý do cần raw grain, trường cụ thể, recipient/destination, retention, môi trường, approval và khả năng dùng curated/pseudonymous data. 100.000 raw rows về máy cá nhân là rủi ro cao; ưu tiên secure workspace và aggregate/view, hạn chế export, expiry, encryption, audit và review privacy/security. Chỉ phê duyệt khi có căn cứ và safeguards theo policy; không mặc định chấp thuận vì analyst cần Python.

**Bài 13:** Kiểm tra raw/curated warehouse, feature store, search index, cache, notebook/outputs, file export, object storage, replicas/snapshots/backups và vendor/processor copies. Xác nhận retention/legal hold, deletion job, backup expiry/restore procedure và evidence từ từng owner. Chỉ báo hoàn tất theo phạm vi đã xác minh.

**Bài 14:** Owner và IAM cần review lại role theo job mới, thu hồi experiment_analyst nếu không còn purpose, kiểm tra quyền inherited/direct và revoke token/session liên quan. Cấp role Sales theo nhiệm vụ mới, không cộng dồn quyền cũ. Audit xác nhận quyền đã bị thu hồi ở warehouse, BI, notebook và storage.

**Bài 15:** Tạo incident ID; dùng identity break-glass riêng, MFA và quyền đọc đúng raw scope cần thiết; phê duyệt theo emergency policy hoặc hậu kiểm có lý do; TTL 30 phút/tự động hết hạn; log đầy đủ và alert ngay; cấm export nếu không cần; post-incident review, kiểm tra hành động và revoke xác nhận. Không dùng quyền khẩn cấp cho công việc thường lệ.

**Bài 16:** Thu thập actor/service identity, token/session, request ID, source IP/workload, timestamps, resources/regions, actions, rows/bytes exported, approval/purpose, role/policy version, job schedule và recent deployments. Báo security incident owner và hạn chế truy cập tiếp theo phù hợp; bảo toàn logs/evidence. Kiểm tra xem export có được workload/purpose phê duyệt không trước khi kết luận.

**Bài 17:** Xác định purpose, trường/population, data minimization, cơ sở chia sẻ, recipient/subprocessors, identity/access, encryption, storage location, retention/deletion, reuse/model training, incident notification, audit và người phê duyệt. Ưu tiên aggregate/pseudonymous data. Privacy/legal và data owner phải xác nhận điều khoản trước khi truyền dữ liệu.

**Bài 18:** Ví dụ negative tests: (1) analytics_reader SELECT safe view → ALLOW; (2) SELECT raw customer_email → DENY; (3) SELECT raw schema → DENY; (4) export raw rows → DENY; (5) SELECT region ngoài scope → DENY. Bổ sung test role inheritance, expired approval, view/function path và service account.

**Bài 19:** Quyền hiệu lực có thể được hợp nhất từ nhiều role hoặc direct grants; DENY ở một role không nhất thiết phủ định ALLOW ở role khác tùy engine/policy semantics. Kiểm tra role membership/inheritance, direct grants, PUBLIC, ownership, database/cloud IAM, view/service accounts và policy precedence. Sau đó thu hồi đúng đường cấp quyền và kiểm thử lại.

**Bài 20:** Propensity score/segment là derived data, có thể suy luận hành vi hoặc thuộc tính cá nhân và tạo quyết định ảnh hưởng đến người dùng. Cần phân loại theo sensitivity, đánh giá purpose, fairness/impact, khả năng tái nhận diện và quyền truy cập. Việc bỏ identifier không làm output tự động vô danh.

**Bài 21:** Ghi nhận request và xác minh identity/scope; xác định legal hold và retention obligations với privacy/legal; inventory replicas, snapshots, backups và vendor copies; xóa/disable dữ liệu ở hệ thống active theo policy; giới hạn backup access và expiry; áp dụng deletion khi restore; ghi audit evidence và thông báo trạng thái chính xác. Không hứa xóa ngay khỏi immutable backup nếu policy/kiến trúc không cho phép.

**Bài 22:** Mục đích chấm điểm tín dụng khác đáng kể so với A/B experiment; nó có thể ảnh hưởng quyền lợi và quyết định của cá nhân, thay đổi rủi ro, cơ sở xử lý, fairness và nghĩa vụ pháp lý. Approval cũ chỉ bao phủ scope/purpose đã duyệt. Cần purpose review, legal/privacy assessment, data minimization, model governance và approval mới trước khi sử dụng.

**Bài 23:** Ví dụ request: “Requester: analyst_042. Purpose: phân tích booking theo region cho dự án conversion review. Resource: analytics_safe.booking_region_daily, classification L1. Fields: business_date, region_code, booking_count/status theo metric đã duyệt. Action: SELECT only; no raw export/share. Scope: 14 ngày từ ngày … đến ngày …, môi trường analytics workspace. Expiry: ngày kết thúc dự án/14 ngày. Approver: booking data owner; safeguards: aggregate view, audit logs, không có raw identifiers.” Cần điền ngày và approver thật trong workflow, không tự bịa.

**Bài 24:** Join region + exact timestamp + transaction amount + pseudonymous customer ID có thể tạo tổ hợp hiếm và liên kết với nguồn ngoài. Giảm rủi ro bằng cách làm tròn timestamp thành ngày/tuần, gộp vùng, bin amount, dùng token scope theo project, giới hạn nhóm nhỏ, secure workspace và không export row-level. Đánh giá utility và residual re-identification risk trước khi chia sẻ.

**Bài 25:** Ví dụ 7 câu: “Yêu cầu hiện tại xin quyền đọc raw booking table, trong đó có email, phone và các trường định danh không cần cho câu hỏi phân tích. Mục tiêu chỉ là so sánh booking theo ngày, vùng và UI variant. Tôi đề xuất cấp SELECT trên curated view L1 đã giảm trường và tổng hợp theo grain được duyệt. Cách này đáp ứng metric cần thiết mà không mở raw customer records. Trước khi cấp, data owner xác nhận purpose, region/time window và expiry 14 ngày. Platform admin cấp role tối thiểu sau approval và kiểm tra effective privileges. Export raw, truy cập mapping và quyền ghi vẫn bị từ chối; mọi truy cập view được audit. Nếu câu hỏi thay đổi hoặc cần trường nhạy cảm, phải gửi request mới và đánh giá lại purpose/risk.”

</details>

## 32. Checklist trước khi cấp quyền hoặc chia sẻ dữ liệu

- [ ] Business purpose được mô tả cụ thể và có decision owner.
- [ ] Người yêu cầu và service identity được xác thực.
- [ ] Dataset/source owner được xác định.
- [ ] Data classification được xác nhận ở cấp dataset/cột/dòng khi cần.
- [ ] Dữ liệu cá nhân và nhóm nhạy cảm được nhận diện.
- [ ] Quasi-identifiers và khả năng linkage được đánh giá.
- [ ] Data minimization đã loại trường không cần.
- [ ] Độ chi tiết và population scope là mức nhỏ nhất phù hợp.
- [ ] Purpose limitation được xem xét; mục đích mới có review mới.
- [ ] Cơ sở xử lý/chia sẻ theo policy/pháp luật đã được owner phù hợp xác nhận.
- [ ] RBAC role chỉ chứa quyền cần thiết.
- [ ] ABAC conditions và default-deny behavior được kiểm tra.
- [ ] Quyền read/write/export/share/admin được tách riêng.
- [ ] Quyền truy cập có thời hạn và expiry rõ.
- [ ] Approval evidence được lưu.
- [ ] Separation of duties được duy trì.
- [ ] Direct grants, inherited roles và PUBLIC được rà soát.
- [ ] Column-level grants không bị quyền table-level khác ghi đè.
- [ ] RLS policy được test bằng identity thực tế.
- [ ] Table owner, BYPASSRLS và security-definer paths được kiểm tra.
- [ ] Views/materialized views/BI extracts không tạo đường vòng.
- [ ] Safe view chỉ chứa trường cần cho purpose.
- [ ] Masking không bị nhầm với anonymization.
- [ ] Pseudonymous mapping/key được lưu tách biệt và giới hạn.
- [ ] Export/download destination được phê duyệt.
- [ ] Notebook outputs, logs, cache và screenshots không giữ PII thừa.
- [ ] Dev/test dùng synthetic hoặc sample được duyệt.
- [ ] Encryption in transit/at rest phù hợp.
- [ ] Key và secrets nằm trong secret manager/KMS, không hard-code.
- [ ] Audit log ghi actor, resource, action, purpose và result.
- [ ] Audit logs được bảo vệ và có retention.
- [ ] Alert signals có owner và quy trình điều tra.
- [ ] Access review có chu kỳ và trigger khi mover/leaver.
- [ ] Service accounts có owner, scope và rotation.
- [ ] Break-glass có incident ID, MFA, TTL và post-review.
- [ ] Third-party recipients/subprocessors đã được đánh giá.
- [ ] Sharing agreement có purpose, scope, retention, deletion và incident terms.
- [ ] Data lineage bao gồm exports, backups và downstream copies.
- [ ] Retention schedule và deletion workflow được xác định.
- [ ] Legal hold/exception có approval và review date.
- [ ] Privacy impact assessment được thực hiện khi policy yêu cầu.
- [ ] Negative tests xác nhận dữ liệu ngoài scope bị DENY.
- [ ] Quyền hiệu lực được kiểm tra sau khi provision.
- [ ] Có quy trình revoke và xác nhận thu hồi ở mọi nền tảng.
- [ ] Owner biết cách báo incident và yêu cầu review lại.
- [ ] Consumer hiểu dataset nào được phép dùng và giới hạn của nó.

## 33. Ghi nhớ

Phân quyền truy cập và quản lý dữ liệu nhạy cảm là một quá trình xuyên suốt vòng đời dữ liệu, không phải một lần cấp role.

**1. Biết dữ liệu trước khi cấp quyền.** Phân loại theo nội dung, khả năng nhận diện, liên kết và tác động nếu lộ. Dữ liệu đã bỏ tên vẫn có thể nhạy cảm.

**2. Cấp đúng người, đúng mục đích, đúng phạm vi và đúng thời hạn.** Kết hợp least privilege, need-to-know, RBAC/ABAC, default deny và separation of duties.

**3. Bảo vệ cả bản sao và kết quả suy luận.** Safe views, row/column controls, masking, pseudonymization, aggregation, encryption và export policy phải được áp dụng nhất quán.

**4. Theo dõi và thu hồi.** Audit logs, access reviews, joiner/mover/leaver, break-glass và incident response giúp quyền không trở thành tài sản tồn tại vô thời hạn.

**5. Chia sẻ và xóa có bằng chứng.** Kiểm tra vendor, purpose, retention, deletion, backups và downstream copies. Không tuyên bố ẩn danh hoặc xóa hoàn toàn nếu chưa đánh giá đầy đủ.

Trong ví dụ phân tích booking theo khu vực, analyst chỉ cần ngày, vùng đủ rộng, UI variant và outcome. Curated view tổng hợp đáp ứng câu hỏi mà không mở email, phone hay địa chỉ chính xác. Quyền được cấp theo role và purpose, có expiry, audit và negative tests; nếu cần thay đổi mục đích hoặc tăng độ chi tiết, yêu cầu phải được đánh giá lại.

Quy trình của **DATA_ANALYTICS** cần giúp analyst tạo ra kết quả có ích mà vẫn tôn trọng quyền của người có dữ liệu. Một quyết định truy cập tốt phải giải thích được **ai được truy cập, tại sao cần, được thấy phần nào, trong bao lâu, có biện pháp bảo vệ gì và khi nào quyền sẽ bị thu hồi**.

