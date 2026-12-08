# Chọn cách chia sẻ nội bộ theo người xem và mục đích

## Mục tiêu bài học

Một dashboard Grafana về `checkout-api` có request rate, error ratio, p95 latency từ Prometheus; error logs từ Loki; trace links sang Tempo. Khi có sự cố, kỹ sư trực ca muốn gửi ngay đường dẫn để đồng nghiệp mở đúng môi trường và khoảng thời gian. Trưởng nhóm lại muốn một trang tóm tắt ít chi tiết nhạy cảm, còn người viết báo cáo hậu kiểm cần một bằng chứng cố định về sự cố đã qua. Dùng cùng một cách chia sẻ cho ba nhu cầu này có thể gây hiểu nhầm, thiếu quyền truy cập hoặc lộ dữ liệu.

**Chọn cách chia sẻ nội bộ** không đơn giản là bấm nút Share. Cần chọn **người xem, mục đích, độ chi tiết, tính thời điểm, quyền truy cập và mức nhạy cảm**. Một liên kết trực tiếp có thể giữ ngữ cảnh thời gian và biến dashboard nhưng thường **không cấp quyền mới**; một ảnh hoặc tệp xuất có thể xem ngoài Grafana nhưng không còn ràng buộc bởi quyền truy cập trong Grafana; snapshot có thể chứa dữ liệu cụ thể và cần xem kỹ nơi lưu, phạm vi truy cập.

Bài thuộc chương **Chia sẻ và phân quyền** của module `OBSERVABILITY_VISUALIZATION_GRAFANA`. Phạm vi module là thiết kế dashboard Grafana để truy vấn, trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; làm việc với Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

### Sau bài học, bạn có thể

1. Phân loại người xem nội bộ: on-call/SRE, nhóm dịch vụ, nhóm phụ thuộc, quản lý, người đánh giá sự cố, nhân viên chưa có quyền.
2. Ghép mục đích chia sẻ với hình thức phù hợp: dashboard link, panel link, link vào Explore/trace, ảnh/tệp xuất hoặc báo cáo định kỳ nếu phiên bản/gói hỗ trợ.
3. Giải thích vì sao link được gửi **không đồng nghĩa** người nhận có quyền đọc dashboard hoặc datasource.
4. Quy định vai trò, folder/dashboard permissions và phạm vi datasource theo **nguyên tắc quyền tối thiểu**.
5. Truyền đúng environment, service, time range, timezone và trạng thái lọc để người nhận nhìn cùng phạm vi dữ liệu.
6. Phân biệt live view, ảnh chụp tĩnh, snapshot và kết quả truy vấn, cùng rủi ro lộ dữ liệu của từng dạng.
7. Kiểm tra cách người xem mới nhận link khi chưa đăng nhập, thiếu quyền, không có quyền datasource hoặc đã được đổi vai trò.
8. Đánh giá thông tin nhạy cảm trong labels, log lines, trace attributes, URL, exports và thông báo.
9. Thiết kế quy trình chia sẻ lặp lại được khi điều tra sự cố và làm báo cáo hậu kiểm.
10. Lập checklist nghiệm thu và kiểm thử quyền truy cập ở nhiều nhóm người xem.

> **Nguyên tắc chính:** Chọn nội dung và hình thức từ **mục đích người nhận**, rồi kiểm tra quyền truy cập thực tế. Đừng mở quyền rộng chỉ để một liên kết hoạt động; cũng đừng gửi snapshot hoặc bản xuất có dữ liệu nhạy cảm khi dashboard read-only có thể đáp ứng.

---

## 1. Ba câu hỏi trước khi nhấn Share

### 1.1. Ai sẽ xem?

Hãy xác định người nhận thuộc nhóm nào:

- **Kỹ sư trực ca/SRE:** cần nhìn hệ thống hiện tại, drill-down và điều tra nhanh.
- **Kỹ sư sở hữu service:** cần metrics theo service/instance, logs, traces và so sánh release.
- **Đội phụ thuộc:** cần bằng chứng giới hạn trong phần liên quan đến dependency.
- **Trưởng nhóm/điều phối sự cố:** cần mức độ ảnh hưởng, diễn biến, thời điểm và kết luận tạm thời.
- **Người lập postmortem/kiểm toán nội bộ:** cần trạng thái tại thời điểm xác định, nguồn truy vết và bản ghi đã rà soát.
- **Nhân viên mới hoặc nhân viên khác team:** có thể chưa thuộc team/folder phù hợp; cần kiểm tra onboarding và cấp quyền theo quy trình.

Một link gửi trong kênh chat của tổ chức không chứng minh mọi thành viên của kênh có quyền xem hoặc được phép xem dữ liệu.

### 1.2. Người nhận cần làm gì?

| Mục đích | Câu hỏi người nhận cần trả lời | Dữ liệu cần nhất |
| --- | --- | --- |
| Theo dõi vận hành | Hiện giờ service có khỏe không? | Tổng quan SLI, freshness, trạng thái nguồn |
| Điều tra sự cố | Đã hỏng khi nào, ở đâu, vì sao? | Time series, logs, traces và context |
| Chuyển giao ca trực | Diễn biến trong ca, còn tồn đọng gì? | Khoảng thời gian, annotations, links chi tiết |
| Phối hợp với team khác | Dependency nào bị ảnh hưởng? | Chỉ số/lát cắt dịch vụ liên quan |
| Báo cáo quản lý | Ảnh hưởng và xu hướng chính là gì? | Bản tóm tắt, ít labels/PII |
| Hậu kiểm | Bằng chứng tại thời điểm sự cố là gì? | Khoảng thời gian cố định, nguồn và thời điểm xuất |
| Review thiết kế dashboard | Panel/query/config cần sửa gì? | Dashboard thử nghiệm hoặc bản quyền phù hợp |

### 1.3. Người nhận cần mức tương tác nào?

Có ba cấp độ:

1. **Xem:** đọc metrics và trạng thái; không cần sửa dashboard/query.
2. **Khám phá:** thay filters/time range, xem panels chi tiết, mở Explore/logs/traces trong phạm vi quyền được cấp.
3. **Chỉnh sửa/quản trị:** thay dashboard/panels, lưu JSON, quản lý folder, datasource hoặc permission.

Cấp độ 2 không đương nhiên đi kèm cấp độ 3. Cấp quyền chỉnh sửa chỉ để người nhận xem một panel là thừa quyền.

### 1.4. Thời điểm dữ liệu quan trọng đến đâu?

- **Hiện tại/live:** cần dashboard cập nhật và refresh thích hợp.
- **Sự cố vừa xảy ra:** cần link giữ khoảng thời gian quanh sự kiện.
- **Hậu kiểm:** cần absolute time range, timestamp và dữ liệu lưu giữ đủ lâu.
- **Báo cáo định kỳ:** có thể cần tệp gửi theo lịch nếu hệ thống có tính năng và chính sách cho phép.

Một URL với range tương đối như "Last 1 hour" sẽ hiển thị dữ liệu khác khi mở sau một ngày; không phải bằng chứng đóng băng.

---

## 2. Các hình thức chia sẻ và đặc tính thực tế

### 2.1. Dashboard link có xác thực

Đây thường là lựa chọn đầu tiên cho người dùng nội bộ đã có tài khoản phù hợp. Người nhận mở dashboard trong Grafana và xem dữ liệu theo permission hiện hành.

**Ưu điểm:**
- Thấy dữ liệu mới hoặc đúng time range khi mở.
- Có thể thay variables, time picker và tương tác theo quyền.
- Giữ panel context và liên kết sang công cụ điều tra.
- Có thể thu hồi quyền qua tổ chức/folder/dashboard/SSO.

**Giới hạn:**
- Không cấp quyền mới.
- Link hỏng hoặc chuyển dashboard có thể tạo UX khác.
- Người nhận có thể thấy dữ liệu khác khi variable/time range không được truyền hoặc khi backend đã hết retention.
- Quyền Grafana và datasource phải khớp.

### 2.2. Liên kết panel cụ thể

Dùng khi người nhận chỉ cần một biểu đồ cụ thể như p95 latency hoặc 5xx errors. Tùy phiên bản Grafana, chức năng chia sẻ một panel có thể tạo direct link, mở panel ở chế độ riêng hoặc cung cấp hành động khác.

**Dùng khi:** muốn giảm lượng thông tin khiến người đọc mất tập trung.

**Không có nghĩa:** người nhận bị giới hạn chỉ xem dữ liệu trong panel đó. Nếu họ đã có quyền rộng đối với dashboard/datasource, một panel link không phải rào chắn dữ liệu.

### 2.3. Liên kết Explore hoặc trace/log chi tiết

Dùng cho kỹ sư điều tra có quyền tương ứng:
- Mở Explore với truy vấn Prometheus/Loki khi query context được hỗ trợ.
- Mở một Trace ID trong Tempo.
- Từ log record mở trace; từ trace span mở logs.
- Chuyển từ dashboard overview sang dashboard service/dependency chi tiết.

Link này cần kiểm tra **datasource UID, môi trường, tenant, time range, schema của URL** và quyền Explore/datasource ở version đang dùng. Không tạo URL truy vấn thủ công từ dữ liệu không tin cậy khi đã có cách liên kết được Grafana hỗ trợ.

### 2.4. Short link

Một số phiên bản cho tạo URL rút gọn nội bộ (short link). Nó thuận tiện khi gửi kênh chat hoặc ticket và có thể giảm nguy cơ cắt một URL dài.

**Lưu ý:** Rút gọn link thường không thay đổi quyền truy cập underlying dashboard. Cần hiểu cơ chế tồn tại/expiry của link trong bản Grafana đang dùng; không coi short link là cơ chế cấp phép.

### 2.5. Ảnh, PDF, bản báo cáo tĩnh

Dùng khi cần gửi một **hình ảnh/trang tóm tắt cố định** hoặc đóng bằng chứng vào tài liệu. Nhiều tính năng render/export/reporting tùy thuộc Grafana edition, gói dịch vụ, plugin hoặc cấu hình image renderer; hãy xác minh khả năng thực tế trước khi lên quy trình.

Khi file rời khỏi Grafana:
- Người xem file không nhất thiết phải đăng nhập Grafana.
- Cơ chế Grafana folder/dashboard permissions không còn kiểm soát bản sao đó.
- Có thể gửi tiếp, lưu lâu, đính kèm ticket hoặc tải về máy cá nhân.
- Cần chính sách lưu trữ, phân loại và xóa dữ liệu độc lập.

Chỉ xuất đúng panel/giá trị cần thiết; kiểm tra ảnh có che/chứa log payload, trace attributes hoặc labels nhạy cảm không.

### 2.6. Snapshot

Snapshot thường đóng băng phần dữ liệu/hiển thị vào một bản có thể chia sẻ. Cần kiểm tra phiên bản, loại snapshot, nơi snapshot được lưu, truy cập nội bộ hay bên ngoài, thời hạn và chính sách của tổ chức.

**Quan trọng:** Snapshot không phải một dashboard live; và snapshot có thể mang theo dữ liệu đã chụp. Nếu snapshot được tạo ở điểm lưu trữ công cộng hoặc bằng cơ chế truy cập rộng, dữ liệu có thể vượt khỏi phạm vi nội bộ. Không tạo snapshot công khai để giải quyết việc thiếu permission nội bộ.

### 2.7. Embedded view hoặc externally shared dashboards

Nhúng iframe, chia sẻ công khai/external dashboard hoặc các hình thức chia sẻ không cần đăng nhập **không phải lựa chọn mặc định cho chia sẻ nội bộ**. Các tính năng có thể bị giới hạn hoặc cần admin settings theo version/edition.

- Iframe có thể gặp yêu cầu xác thực, cookie chính sách trình duyệt và biện pháp bảo vệ chống clickjacking.
- Externally shared/public dashboard có bề mặt tiếp cận rộng hơn và cần được phê duyệt riêng.
- Bảo mật mạng nội bộ hay VPN không đủ thay thế authorization cho dữ liệu nhạy cảm.

### 2.8. Bảng so sánh nhanh

| Hình thức | Dữ liệu thay đổi sau khi gửi? | Người nhận cần xác thực Grafana? | Rủi ro cần xét |
| --- | --- | --- | --- |
| Dashboard link nội bộ | Thường là live theo truy vấn/time range | Thường có | Sai quyền, nhầm time range |
| Panel link | Thường là live | Thường có | Đặt nhầm ngữ cảnh, quyền không bị giới hạn vào panel |
| Explore/Tempo link | Truy vấn live hoặc trace lưu trong backend | Theo RBAC/datasource | Quyền datasource, tenant, retention |
| Short link | Theo link đích | Theo quyền link đích | Người nhận tưởng link rút gọn cấp quyền |
| Ảnh/PDF/tệp báo cáo | Bản tĩnh tại lúc xuất | Không để mở bản file | Bị forward, lưu ngoài retention Grafana |
| Snapshot | Bản tĩnh theo cơ chế snapshot | Phụ thuộc nơi lưu/cấu hình | Dữ liệu nhúng, độ rộng phạm vi truy cập |
| Public/externally shared | Có thể được truy cập ngoài mô hình nội bộ | Phụ thuộc tính năng | Không phù hợp mặc định cho dữ liệu nội bộ |

Các dòng trên là mô hình quyết định, không phải cam kết UI của mọi bản Grafana.

---

## 3. Ma trận chọn hình thức theo người xem và mục đích

| Người xem | Nhu cầu | Lựa chọn nên ưu tiên | Không nên làm |
| --- | --- | --- | --- |
| SRE/on-call | Theo dõi live, điều tra | Dashboard link xác thực + panel/log/trace links | Gửi ảnh tĩnh thay link điều tra khi cần dữ liệu mới |
| Service owner | Xác định lỗi theo service/version | Dashboard chi tiết + Explore trong quyền phù hợp | Cấp Editor toàn bộ folder chỉ để query logs |
| Team phụ thuộc | Xác minh ảnh hưởng dependency | Panel/dashboard đã giới hạn scope + quyền rõ | Gửi toàn bộ logs khách hàng từ team khác |
| Incident commander | Xem tổng quan và mốc sự cố | Dashboard overview + khoảng thời gian cố định + chú giải | Gửi URL chỉ có “Last 15m” cho sự cố đã qua |
| Quản lý | Đọc KPI, mức ảnh hưởng | Dashboard tổng hợp read-only hoặc bản báo cáo đã rà soát | Bắt đọc TraceQL/log JSON không cần thiết |
| Người lập postmortem | Đóng bằng chứng | Absolute time link + tệp xuất đã duyệt + timestamp/nguồn | Dùng link tương đối làm bằng chứng bất biến |
| Reviewer thiết kế dashboard | Kiểm tra panels/variables | Dashboard staging + quyền edit có phạm vi | Cấp Org Admin nếu chỉ cần sửa một dashboard |
| Nhân viên chưa có quyền | Xin truy cập theo mục đích | Quy trình SSO/team/folder/datasource permission | Tạo snapshot công khai hoặc share credentials |

### 3.1. Quy tắc ngắn gọn

- **Cần dữ liệu hiện tại:** gửi authenticated dashboard/panel link.
- **Cần phân tích nguyên nhân:** gửi link giữ context sang Explore/Logs/Tempo, kèm kiểm tra quyền.
- **Cần đọc nhanh:** dashboard overview có thông điệp, không phải tập hợp hàng trăm series.
- **Cần bằng chứng cố định:** dùng absolute time range, timestamp, nguồn và bản xuất có kiểm soát.
- **Người nhận chưa có quyền:** xử lý authorization, không vòng qua bằng public snapshot.

### 3.2. Mục tiêu hạn chế phạm vi truy cập

Chia sẻ **ít dữ liệu nhất đủ để giải quyết nhu cầu**. Nếu người nhận chỉ cần xác nhận payment dependency error rate tăng, không cần gửi raw logs chứa request IDs, customer context và span attributes của toàn bộ hệ thống.

Một dashboard đẹp không đủ bảo vệ dữ liệu. Cần kết hợp quyền truy cập, tenant isolation, datasource policy và thiết kế query.

---

## 4. Dashboard link không đồng nghĩa cấp quyền

### 4.1. Các lớp kiểm soát tách biệt

Một link mở thành công phụ thuộc nhiều lớp:

~~~mermaid
flowchart TD
    A[Người nhận mở link] --> B{Đã đăng nhập hoặc SSO hợp lệ?}
    B -- Không --> C[Đăng nhập hoặc yêu cầu truy cập]
    B -- Có --> D{Có quyền đối với tổ chức và dashboard/folder?}
    D -- Không --> E[Yêu cầu cấp quyền theo quy trình]
    D -- Có --> F{Datasource và phạm vi dữ liệu có cho phép?}
    F -- Không --> G[Không xem được query hoặc chi tiết]
    F -- Có --> H[Xem dashboard theo quyền và ngữ cảnh]
    H --> I{Cần Explore, logs hoặc traces?}
    I -- Có --> J[Kiểm tra riêng quyền công cụ/datasource]
    I -- Không --> K[Tiếp tục xem dashboard]
~~~

Sơ đồ mô tả các bước cần xét. Cơ chế phân quyền thực tế thay đổi theo Grafana edition/version, vai trò mặc định, RBAC và cấu hình datasource.

### 4.2. Organization role và permissions

Grafana thường có những vai trò tổ chức như **Viewer**, **Editor**, **Admin**; một số bản/edition có mô hình RBAC chi tiết hoặc vai trò tùy chỉnh. Không coi role name đơn lẻ là hợp đồng quyền bất biến: hành vi thực tế phụ thuộc phiên bản, permissions, folder/team access và cấu hình triển khai.

Ví dụ mục tiêu cấp quyền:
- Người đọc chỉ cần xem dashboard → bắt đầu từ Viewer/read-only scope.
- Người sửa một dashboard → cấp quyền edit ở đúng folder/dashboard theo policy.
- Người quản lý datasource → dùng quyền riêng theo quy trình, không gộp vào quyền xem dashboard.
- Người chỉnh phân quyền tổ chức → phải là người được ủy quyền phù hợp.

### 4.3. Folder và dashboard permissions

Folder là đơn vị tổ chức dashboard tiện lợi và thường là điểm cấp quyền chia sẻ theo team. Một số version cho thiết lập quyền trực tiếp ở dashboard hoặc kế thừa folder.

Khi thiết kế:
1. Đưa dashboard vào folder theo domain/đội sở hữu.
2. Cấp quyền nhóm thay vì từng cá nhân nếu tổ chức có team directory.
3. Xác định ai xem, ai edit, ai quản lý folder.
4. Kiểm tra kế thừa/ghi đè quyền ở phiên bản đang dùng.
5. Không để dashboard nhạy cảm trong folder có scope rộng ngoài ý muốn.
6. Kiểm tra bằng tài khoản viewer thật.

### 4.4. Quyền datasource không tự suy từ dashboard

Một dashboard có thể gửi truy vấn tới Prometheus, Loki, Tempo. Có quyền xem dashboard **không đủ cơ sở** để kết luận người đó được phép xem hoặc truy vấn tự do mọi datasource. Tương tự, một người có quyền query datasource có thể khai thác dữ liệu ngoài panel filter nếu ràng buộc nằm ở UI chứ không phải backend.

Hãy kiểm tra:
- Datasource permissions/RBAC theo edition.
- Organization và datasource UID.
- Tenant routing/proxy/auth header theo chính sách.
- Quyền Explore, query và data links riêng.
- Giới hạn dữ liệu ở backend hoặc datasource thực sự.
- Bằng chứng khi viewer thử query vượt phạm vi.

**Rủi ro:** Dashboard variable `$service` không phải biện pháp ngăn người có quyền truy vấn backend xem service khác; biến UI chỉ là cách chọn lọc thông thường.

### 4.5. SSO, group membership và lifecycle

Trong môi trường doanh nghiệp, việc cấp quyền có thể qua SSO, Grafana teams, mapping group hoặc công cụ IAM. Quy trình chia sẻ nên:
- Ưu tiên nhóm theo công việc, không tạo tài khoản dùng chung.
- Tôn trọng nguyên tắc least privilege.
- Có owner/phê duyệt khi dữ liệu nhạy cảm.
- Thu hồi khi nhân sự đổi vai trò hoặc kết thúc công việc.
- Đánh giá lại membership theo chu kỳ.
- Test trường hợp group sync/role change chưa được áp dụng ngay.

### 4.6. Không dùng link công khai làm cách chữa thiếu quyền

Nếu người nhận mở link và gặp `Access denied`:
- Kiểm tra tài khoản và organization hiện tại.
- Kiểm tra folder/dashboard permissions.
- Xác nhận role/team mapping.
- Kiểm tra datasource và tenant.
- Yêu cầu owner xét cấp quyền vừa đủ.

Không tạo public dashboard, snapshot công khai hay gửi mật khẩu để né kiểm soát.


---

## 5. Giữ đúng ngữ cảnh khi gửi đường dẫn

### 5.1. Một URL cần trả lời “đang xem cái gì?”

Trước khi sao chép link, hãy kiểm tra người nhận có hiểu được:

- **Dashboard nào?** Tên, UID và mục đích của dashboard.
- **Service nào?** Ví dụ `checkout-api`.
- **Môi trường nào?** `production` hay `staging`.
- **Cluster/namespace nào?** Nếu sự cố chỉ xảy ra ở một cụm.
- **Khoảng thời gian nào?** Relative hay absolute, có timezone rõ.
- **Panel nào?** Một SLI tổng quan hay một query logs/traces chi tiết.
- **Datasource nào?** Prometheus, Loki, Tempo có scope/tenant phù hợp.
- **Dữ liệu mới đến đâu?** Khi điều tra live, hiển thị freshness hoặc thời gian refresh.

### 5.2. Grafana URL và các biến dashboard

Grafana thường có thể truyền các biến dashboard qua tham số URL dạng `var-<variable-name>`. Ví dụ minh họa, không phải địa chỉ hệ thống thật:

~~~text
https://grafana.example.internal/d/exampleuid/checkout-overview
  ?from=now-1h
  &to=now
  &var-service=checkout-api
  &var-environment=production
~~~

Khi tạo link thật, dùng chức năng **Share / Copy link** được Grafana cung cấp thay vì tự lắp URL bằng tay. Xác minh tham số có đúng với tên variable thực tế trong dashboard; nếu tên là `app` chứ không phải `service` thì `var-service` có thể không có tác dụng.

Một số URL cũng có tham số về organization, panel, kiosk/view mode hoặc datasource context. Những tham số này **không thay thế cơ chế authorization**. Thay `orgId` trong URL không làm người nhận có quyền sang tổ chức khác.

### 5.3. Relative time và absolute time

**Relative time** như `now-1h` tới `now` phù hợp theo dõi hiện tại; người nhận mở sau 30 phút sẽ thấy cửa sổ dữ liệu đã dịch.

**Absolute time** thích hợp khi gửi bằng chứng về một incident tại mốc xác định. Ví dụ, nếu hệ thống bắt đầu lỗi vào 14:10 giờ Việt Nam và hồi phục 14:25, hãy chọn một khoảng bao phủ cả trước và sau sự cố, ghi rõ timezone và truyền đúng from/to khi chia sẻ.

Không chỉ gửi:
> “Latency tăng chiều nay, xem dashboard.”

Nên ghi:
> “Production / checkout-api: p95 tăng trong khoảng 14:05–14:35 (UTC+7). Link đã đặt khoảng thời gian cố định, mở panel p95 và đối chiếu logs/Tempo nếu có quyền.”

Thông báo trên chỉ là ví dụ nội dung; hãy thay thời điểm và URL bằng sự kiện thật.

### 5.4. Absolute range không đóng băng dữ liệu

Absolute range cố định khoảng thời gian, nhưng dữ liệu có thể:
- Đến muộn hoặc được backfill.
- Bị retention xóa.
- Thay đổi do recording rule, downsampling hoặc data correction.
- Bị ảnh hưởng bởi datasource/tenant/config khác.
- Khác nếu query/dashboard được sửa sau khi gửi.

Vì vậy, postmortem nên giữ thêm: thời điểm quan sát, phiên bản dashboard/queries nếu quan trọng, datasource và bằng chứng được phê duyệt, không chỉ absolute link.

### 5.5. Timezone và timestamp

Một khoảng 14:00–15:00 không có timezone có thể bị hiểu sai giữa nhóm ở Việt Nam và nhóm ở nước khác. Khi gửi incident:
- Ghi rõ `UTC` hoặc `UTC+7`.
- Dùng timestamp ISO 8601 nếu ghi vào ticket: ví dụ `2026-12-08T07:00:00Z`.
- Kiểm tra link và dashboard đang ở cùng ý nghĩa thời gian.
- Không suy diễn thời điểm lỗi từ Grafana refresh time; xem event/sample timestamp thực.

### 5.6. Variables đa giá trị

Khi dashboard cho chọn nhiều services/environments:
- Kiểm tra URL giữ đúng tất cả giá trị đã chọn.
- Không giả định link chỉ xem một service.
- Test trường hợp `All`, regex hoặc giá trị chứa ký tự đặc biệt.
- Xác định người nhận có được phép nhìn toàn bộ tập service đó hay không.
- Nếu panel có labels động, kiểm tra legend và title hiển thị đúng scope.

Đặc biệt, việc chọn `All` có thể vô tình làm lộ dữ liệu ở những team khác nếu quyền backend/datasource quá rộng; dropdown không phải ranh giới phân quyền.

### 5.7. Chuyển ngữ cảnh giữa metrics, logs và traces

Một chuỗi điều tra điển hình:

~~~mermaid
flowchart LR
    A[Dashboard overview] --> B[Prometheus p95/error rate]
    B --> C[Loki logs theo service/time]
    C --> D[Tempo trace qua trace ID]
    D --> E[Logs/metrics cùng time range]
~~~

Các link phải bảo toàn đủ ngữ cảnh:
- Service/environment/cluster.
- Time window quanh sự kiện.
- Trace ID/Span ID chính xác nếu đi từ logs sang trace.
- Datasource UID và tenant phù hợp.
- Quyền truy cập từng đích.

Nếu thiếu quyền ở một bước, người nhận cần thấy thông báo rõ, không nên được hướng dẫn dùng tài khoản của người gửi.

---

## 6. Quyền truy cập thực tế: xem, khám phá và chỉnh sửa

### 6.1. Phân lớp quyền theo nhiệm vụ

| Nhu cầu | Quyền tối thiểu cần kiểm tra | Ví dụ hoạt động |
| --- | --- | --- |
| Xem dashboard KPI | View trên folder/dashboard và quyền dữ liệu cần thiết | Đọc request rate/error ratio |
| Lọc service/time | View + quyền query cần thiết | Chọn `$service` và time picker |
| Drill-down vào Explore | Quyền Explore/query datasource theo bản triển khai | Mở PromQL/LogQL |
| Mở trace | Quyền truy cập Tempo/tenant phù hợp | Truy vấn Trace ID |
| Chỉnh panel/dashboard | Edit trên tài nguyên tương ứng | Đổi visualization, lưu dashboard |
| Quản trị folder/permissions | Quyền quản lý phân quyền | Cấp quyền team mới |
| Sửa datasource/credentials | Quyền quản trị datasource phù hợp | Thay endpoint/secure settings |

Cần đối chiếu phiên bản, edition và organizational policy; tên role không thể bảo đảm đúng tất cả quyền trong mọi deployment.

### 6.2. Viewer không có nghĩa “không xem được dữ liệu nhạy cảm”

Một người chỉ có quyền Viewer vẫn có thể nhìn dữ liệu nhạy cảm nếu dashboard/query hoặc datasource trả dữ liệu đó. Viewer là hạn chế thao tác chỉnh sửa trong nhiều cấu hình, **không phải trình lọc PII**.

Không đặt log payload có tokens, emails, user IDs hoặc đường dẫn nhạy cảm vào dashboard mà người xem rộng có thể mở. Sanitization/redaction phải được thực hiện theo policy từ dữ liệu nguồn/pipeline và xác nhận quyền backend.

### 6.3. Editor không phải quyền cần thiết để chia sẻ

Nếu đồng nghiệp chỉ cần nhìn dashboard:
- Không mời họ vào team có Edit toàn folder.
- Không cấp quyền chỉnh sửa datasource hoặc dashboard JSON.
- Ưu tiên team/view access.
- Chỉ cấp Edit khi người dùng có nhiệm vụ bảo trì dashboard.

Quyền sửa có thể gây thay đổi panels, variables, queries, data links, gây gián đoạn báo cáo và mất khả năng tái hiện sự cố.

### 6.4. Các quyền ở nhiều organization

Grafana có khái niệm organization trong nhiều triển khai. Người dùng có thể là thành viên của organization này nhưng không phải organization khác. Một URL chứa organization identifier không tự thay membership.

Khi người nhận báo lỗi:
1. Xác nhận đăng nhập đúng SSO identity.
2. Kiểm tra organization đang chọn.
3. Kiểm tra folder và dashboard.
4. Kiểm tra datasource nằm ở organization/tenant nào.
5. Xác nhận Explore/data links trong scope được cấp.

### 6.5. Teams và role mapping

Cấp quyền cho `payments-oncall` hoặc team phụ trách có thể dễ duy trì hơn cấp riêng hàng chục email. Tuy nhiên:
- Team membership cần owner.
- SSO group sync có thể trễ.
- Một người có thể thuộc nhiều teams và có effective permissions rộng hơn dự định.
- Quyền inherited/explicit cần được kiểm chứng.
- Việc rời team phải kéo theo thu hồi truy cập khi policy yêu cầu.

Không chỉ kiểm tra cấu hình trên màn hình Admin; hãy dùng test accounts có quyền tương đương để xác minh.

### 6.6. Quyền datasource và khả năng truy vấn ngoài dashboard

Một số hệ thống có datasource credentials dùng chung do Grafana backend thực hiện truy vấn. Nếu người dùng được quyền query datasource, họ có thể truy vấn phạm vi dữ liệu rộng hơn một filter trong dashboard, tùy cấu hình.

Ví dụ dashboard đặt `var-service=checkout-api` nhưng người có quyền query datasource có thể tự đổi selector nếu không có backend authorization hoặc tenant boundary.

**Cách kiểm soát:** Thiết kế ranh giới ở datasource/backend/tenant; quản trị RBAC và datasource permissions khi được hỗ trợ; không dùng URL variable, hidden panel hoặc folder organization thay cho data-level authorization.

### 6.7. Quyền Explore có thể khác quyền dashboard

Tùy Grafana version/edition, người dùng có thể xem panel nhưng:
- Không thấy hoặc không mở được Explore.
- Không có quyền query một datasource cụ thể.
- Không có tenant scope cho Loki/Tempo.
- Không được xem raw logs/trace attributes.

Điều này không nhất thiết là lỗi; có thể là least privilege được thiết kế có chủ đích. Khi chia sẻ, mô tả cách điều tra thay thế cho người xem read-only.

---

## 7. An toàn dữ liệu khi chia sẻ nội bộ

### 7.1. Nội bộ không đồng nghĩa công khai cho toàn công ty

Phân loại:
- Metrics tổng hợp không có định danh nhạy cảm.
- Service-level logs/trace details có metadata kỹ thuật.
- Log/trace có identifiers của khách hàng, request payload, URL query, error stack.
- Dữ liệu bảo mật như API keys, session tokens, credentials, auth headers.

Mỗi cấp cần mức audience và phương thức lưu/chia sẻ phù hợp. Không giả định mọi nhân viên đều cần raw incident logs.

### 7.2. Những dữ liệu dễ bị bỏ sót trong dashboard

- Label `customer_id`, `user_id`, `tenant`.
- Log line chứa email, số điện thoại, access token.
- Trace span attributes chứa URL đầy đủ, SQL literals hoặc header values.
- Tooltip hiển thị nhiều metadata hơn panel chính.
- Hidden table columns vẫn nằm trong data frames/export.
- Annotations chứa thông tin nội bộ.
- Panel links có tham số chứa định danh nhạy cảm.
- Exports/snapshots chứa kết quả truy vấn sau khi quyền đã đổi.

Trước khi chia sẻ rộng, kiểm tra **data frames, tooltip, drill-down, inspect/export và raw data visibility**, không chỉ nhìn screenshot dashboard chính.

### 7.3. Tránh secrets và PII trong URL

URL thường được lưu trong:
- Browser history.
- Chat/ticket.
- Logs của reverse proxy.
- Screenshots.
- Các hệ thống theo dõi link, tùy cơ chế.

Không đưa access tokens, mật khẩu, cookies, auth headers hoặc raw SQL chứa dữ liệu người dùng vào query parameters. Trace ID/Span ID thường là định danh vận hành nhưng cũng cần cân nhắc phạm vi chia sẻ và khả năng liên kết tới dữ liệu khác.

### 7.4. Kiểm soát ảnh/PDF và snapshot

Khi cần bản tĩnh:
1. Chọn dashboard/panel đã được rà soát.
2. Đặt absolute time range và environment.
3. Ẩn hoặc loại bỏ những trường không cần thiết **ở nguồn phù hợp**.
4. Xem cả tooltip/legend/value labels sẽ hiển thị hay không trong bản render.
5. Kiểm tra file sau khi xuất.
6. Lưu vào kho nội bộ được phân quyền.
7. Áp dụng retention và quy trình xóa của kho đó.
8. Gửi link tới file trong kho nếu phù hợp hơn đính kèm tràn lan.

**Ẩn field ở UI không chắc đã xóa dữ liệu khỏi datasource hoặc nội dung export**; nếu bảo mật là yêu cầu, cần xác minh từ luồng dữ liệu và file kết quả.

### 7.5. Không bật anonymous/public access để chia sẻ nội bộ nhanh hơn

Bật anonymous viewer hoặc public dashboard có thể mở rộng phạm vi dữ liệu ngoài nhóm dự định. Đây là thay đổi security posture, không chỉ convenience. Mọi yêu cầu chia sẻ không đăng nhập cần review bởi owner/security theo chính sách.

### 7.6. Audit trail

Khi tổ chức yêu cầu kiểm toán quyền chia sẻ:
- Ghi người yêu cầu và mục đích.
- Ghi owner phê duyệt.
- Ghi team/role đã cấp và phạm vi.
- Ghi thời hạn hoặc kỳ review.
- Ghi lúc thu hồi hoặc thay đổi.
- Phụ thuộc edition/triển khai để xác định mức audit logs có sẵn; nếu không có, dùng IAM/ticket logs đã được phê duyệt.

Không hứa Grafana tự động có đầy đủ lịch sử cấp/thu hồi theo mọi bản.

### 7.7. Mẫu quyết định rủi ro

| Nội dung | Audience | Dạng ưu tiên | Kiểm soát |
| --- | --- | --- | --- |
| Error ratio tổng hợp | Nhóm vận hành và quản lý | Dashboard overview read-only | Folder/team view, labels đã rà soát |
| Service traces chi tiết | SRE và service owner | Tempo link xác thực | Datasource/tenant access |
| Raw logs có PII | Nhóm được ủy quyền | Loki Explore theo quyền | Redaction/permission/logging |
| Incident timeline đã tổng hợp | Incident team | Dashboard absolute link | Timezone/context/role |
| Báo cáo hậu kiểm | Nhóm hậu kiểm | Kho tệp nội bộ có quyền | Export review/retention |
| Review dashboard query | Nhóm phát triển dashboard | Dashboard staging | Edit scope hạn chế |

---

## 8. Mẫu thông điệp chia sẻ có ngữ cảnh

### 8.1. Gửi cho on-call

~~~text
Mục đích: Điều tra p95 latency tăng trên checkout-api.
Phạm vi: production, cluster-a.
Khoảng thời gian: 14:05–14:35 UTC+7 (absolute).
Dashboard: [đường dẫn đã sao chép từ Share].
Panel cần xem: p95 latency + 5xx error ratio.
Drill-down: Loki logs và Tempo traces nếu bạn có quyền.
Dấu hiệu: p95 tăng sau thời điểm deploy; chưa kết luận nguyên nhân.
Người liên hệ: on-call service owner.
~~~

Nội dung tốt phân biệt **quan sát** với **giả thuyết** và không gửi riêng một URL thiếu context.

### 8.2. Gửi cho quản lý

~~~text
Mục đích: Cập nhật tác động sự cố checkout-api.
Thời gian ảnh hưởng: 14:10–14:25 UTC+7.
Chỉ số: tỷ lệ lỗi và latency tổng hợp (không có payload khách hàng).
Dashboard: [dashboard tổng quan read-only].
Tình trạng: Đã phục hồi / đang xác minh.
Lưu ý: Số liệu có thể được cập nhật nếu dữ liệu đến muộn.
~~~

Không gửi raw Tempo/LogQL queries chỉ vì người gửi đã mở chúng trong lúc điều tra.

### 8.3. Gửi cho người viết postmortem

~~~text
Sự kiện: Incident INC-example.
Phạm vi: production / checkout-api.
Time range cố định: 14:05–14:35 UTC+7.
Nguồn: Dashboard SLI, Prometheus/Loki/Tempo liên quan.
Link: [absolute dashboard URL].
Bằng chứng tĩnh: [vị trí bản export được phê duyệt, nếu có].
Thời điểm tạo bằng chứng: [timestamp UTC].
Giới hạn: Trace sampling/retention và late-arriving telemetry.
~~~

Đường dẫn trong ví dụ là placeholder văn bản; không thay bằng URL công cộng nếu sự cố là nội bộ.

### 8.4. Chia sẻ qua ticket hay chat?

- **Chat ca trực:** link live + ngữ cảnh ngắn gọn, xác định owner.
- **Ticket incident:** absolute range + evidence + decisions + timeline.
- **Tài liệu hậu kiểm:** lưu lâu, hạn chế audience, ghi rõ nguồn và limitations.
- **Dashboard catalog/team wiki:** permalink tới dashboard canonical và mô tả mục đích; tránh các link phụ thuộc thời điểm sự cố cũ.

Không tạo nhiều bản dashboard riêng chỉ để đổi audience khi có thể thiết kế overview/technical views và phân quyền hợp lý.


---

## 9. Quy trình chia sẻ nội bộ có kiểm soát

### 9.1. Quy trình 10 bước

1. **Xác định người nhận:** ai, thuộc team nào, có cần xem raw data không?
2. **Xác định mục đích:** theo dõi live, điều tra, chuyển giao, hậu kiểm hay báo cáo.
3. **Chọn mức chi tiết:** tổng quan, panel, logs/traces hoặc snapshot/báo cáo.
4. **Chọn cơ chế:** authenticated dashboard/panel link trước; chỉ dùng bản tĩnh khi có lý do.
5. **Giữ ngữ cảnh:** service, environment, cluster, time range, timezone và phiên bản dashboard khi cần.
6. **Rà soát nội dung:** labels, table cells, log lines, trace attributes, annotations và URL.
7. **Xác minh quyền:** SSO/organization, folder/dashboard, datasource, tenant và Explore nếu liên quan.
8. **Thử bằng người xem tương đương:** test account hoặc người nhận được ủy quyền; không dùng admin session làm bằng chứng.
9. **Gửi link cùng chú giải:** người nhận cần nhìn panel nào, giá trị nào và bước tiếp theo.
10. **Theo dõi/thu hồi:** nếu quyền tạm thời, có owner, hạn và bằng chứng thu hồi.

### 9.2. Cây quyết định

~~~mermaid
flowchart TD
    A[Mục đích chia sẻ] --> B{Cần dữ liệu live?}
    B -- Có --> C{Người nhận có tài khoản và quyền cần thiết?}
    C -- Có --> D[Dashboard/panel link xác thực]
    C -- Không --> E[Quy trình cấp quyền tối thiểu]
    D --> F{Cần điều tra logs/traces?}
    F -- Có --> G[Kiểm tra Explore/datasource/tenant rồi gửi deep link]
    F -- Không --> H[Gửi chú giải + time/service context]
    B -- Không --> I{Cần bằng chứng cố định?}
    I -- Có --> J[Absolute range + bản xuất đã rà soát nếu được phép]
    I -- Không --> K[Dashboard tổng quan hoặc ghi chú tóm tắt]
    J --> L[Kho lưu nội bộ có quyền/retention]
~~~

Cây quyết định không thay thế approval khi dữ liệu nhạy cảm, khi chia sẻ ngoài tổ chức hoặc khi người nhận thuộc nhóm không có thẩm quyền.

### 9.3. Kiểm tra người nhận trước khi gửi link

Người gửi thường nhìn dashboard bằng quyền Editor/Admin. Đây **không phải** bằng chứng link sẽ mở cho Viewer.

Kiểm thử nên dùng:
- Tài khoản viewer đã đăng nhập theo SSO bình thường.
- Tài khoản team khác chưa có folder access.
- Người có quyền dashboard nhưng quyền datasource/tenant hạn chế.
- Người được cấp quyền tạm, sau đó bị thu hồi.
- Người mở link ở phiên đăng nhập mới.

Không yêu cầu đồng nghiệp chia sẻ mật khẩu/tokens hoặc mượn session của admin để thử.

### 9.4. Checklist trước khi cấp quyền mới

Câu hỏi cần trả lời:
- Có dashboard overview ít nhạy cảm hơn không?
- Có thể cấp read-only ở folder thích hợp thay vì editor toàn tổ chức không?
- Người nhận có cần Explore hoặc chỉ xem vài panel?
- Có thể hạn chế dữ liệu ở datasource/tenant thật sự không?
- Quyền cần duy trì bao lâu?
- Ai phê duyệt và ai chịu trách nhiệm thu hồi?
- Có quy định lưu/tải dữ liệu sau khi được xem không?

### 9.5. Quy trình cấp quyền minh họa

~~~text
Request:
  Audience: payments-oncall
  Purpose: monitor checkout-api dependency during incident
  Resource: Folder "commerce-production"
  Requested access: dashboard view
  Datasource access: only what policy requires
  Duration: until incident close / review date
  Approver: folder/data owner
  Validation: test with equivalent viewer identity
  Revocation: remove temporary group/permission on expiry
~~~

Đây là **biểu mẫu logic** để thảo luận, không phải tệp Grafana provisioning có thể áp dụng trực tiếp.

### 9.6. Thu hồi quyền khác với xóa link

Sau khi hoàn tất mục đích:
- Thu hồi folder/dashboard/team membership nếu chỉ là quyền tạm.
- Xác minh quyền datasource/tenant đã được xử lý.
- Kiểm tra short links và externally shared links theo policy, nếu từng tạo.
- Kiểm tra snapshots/static exports đã lưu ngoài Grafana; thu hồi quyền dashboard **không tự xóa bản sao**.
- Ghi lại evidence thu hồi nếu incident/process yêu cầu.

### 9.7. Chia sẻ định kỳ

Nếu một báo cáo được gửi hàng tuần:
- Xác định người nhận cố định và chính sách cập nhật.
- Chỉ gửi SLI/tổng hợp cần thiết.
- Đặt timezone, cửa sổ thời gian và thời điểm xuất.
- Kiểm tra tính năng scheduled reporting được edition/plan hỗ trợ.
- Lưu ý attachment tồn tại độc lập với quyền Grafana.
- Thử khi dashboard query error/No data để không gửi bản báo cáo “sạch” giả.

Không mặc định tính năng báo cáo theo lịch có trong mọi bản Grafana.

---

## 10. Chẩn đoán khi người nhận không xem được

### 10.1. Trường hợp A — Link mở trang đăng nhập

**Có thể do:** session hết hạn, chưa đăng nhập, SSO chưa hoạt động, site/hostname nội bộ cần VPN.

**Kiểm tra:** người nhận mở đúng hostname, có truy cập mạng được phép, đăng nhập đúng SSO identity. Không gửi session cookie hoặc token.

### 10.2. Trường hợp B — Dashboard bị từ chối truy cập

**Có thể do:** chưa có organization membership, folder/dashboard permissions, role/team mapping hoặc dashboard bị chuyển folder.

**Kiểm tra:** owner xác minh UID, folder và effective permission bằng tài khoản tương đương. Không cấp Org Admin chỉ để sửa một lỗi xem dashboard.

### 10.3. Trường hợp C — Dashboard mở nhưng panels bị lỗi

**Có thể do:** datasource UID khác, quyền datasource/query, backend/tenant routing, query error, credential expiry, datasource down.

**Kiểm tra:**
1. Xem panel error message.
2. Với quyền thích hợp, mở Query inspector.
3. So datasource UID và organization.
4. Kiểm tra target backend và tenant policy.
5. Phân biệt lỗi query với No data thực.
6. Escalate tới owner datasource nếu cần.

Một dashboard mở thành công không chứng minh mọi panel đều được phép truy cập.

### 10.4. Trường hợp D — Người nhận thấy dữ liệu khác

**Có thể do:**
- Time range tương đối đã trôi.
- Timezone khác.
- Variables không được truyền hoặc khác tên.
- `All` lọc nhiều services.
- Source/tenant hoặc datasource mặc định khác.
- Backend đã ingest thêm dữ liệu đến muộn.
- Dashboard query được thay đổi sau khi gửi.
- Retention/downsampling làm dữ liệu lịch sử thay đổi.

**Khắc phục:** so cùng absolute time range, service/environment/cluster, query và datasource. Kiểm tra thời điểm sample và phiên bản dashboard nếu cần.

### 10.5. Trường hợp E — Dashboard xem được nhưng Explore không mở

**Có thể do:** Explore bị hạn chế theo version/role, không đủ quyền datasource, tenant hoặc link tạo sai UID.

**Khắc phục:** test permission ở đích riêng; nếu role chỉ được xem overview, cung cấp panel tóm tắt hoặc nhờ người có thẩm quyền điều tra. Không mặc nhiên tăng quyền.

### 10.6. Trường hợp F — Link tới Tempo trace không trả kết quả

**Có thể do:** trace ID không đúng, trace đã hết retention, sampling không giữ trace, propagation/export lỗi, tenant khác hoặc datasource UID sai.

**Khắc phục:** kiểm tra trace ID format, timestamp, datasource và đường pipeline; giữ link tới metrics/logs để người nhận có bằng chứng thay thế.

### 10.7. Trường hợp G — Snapshot ai có link cũng xem được

Nếu phát hiện bản snapshot có phạm vi rộng hơn dự kiến:
1. Dừng chia sẻ đường dẫn.
2. Xác định nơi snapshot được lưu và cơ chế truy cập.
3. Liên hệ owner/security theo quy trình sự cố dữ liệu.
4. Xóa/vô hiệu snapshot nếu có quyền và quy trình cho phép.
5. Đánh giá dữ liệu đã xuất hiện trong snapshot và phạm vi người xem.
6. Chuyển sang authenticated dashboard link đã kiểm tra quyền.

Không chỉ “ẩn trong chat” vì đường dẫn có thể đã được sao chép.

### 10.8. Bảng xử lý nhanh

| Triệu chứng | Lớp cần kiểm tra đầu tiên | Không nên làm |
| --- | --- | --- |
| Yêu cầu đăng nhập | SSO/session/network | Gửi credentials |
| 403/access denied | Folder/dashboard/org permission | Bật anonymous public |
| Panel timeout | Datasource/query/backend | Gắn Healthy hoặc che lỗi |
| Panel No data | Variables/time/labels/retention | Tự chuyển thành 0 |
| Logs không mở | Loki datasource/tenant | Export toàn bộ raw logs |
| Trace không tìm thấy | Tempo ID/retention/sampling | Kết luận request không xảy ra |
| Người nhận thấy sai service | URL variables/organization | Suy luận từ màu panel |
| Tệp báo cáo bị forward | Repository/attachment access | Tin rằng Grafana thu hồi file |
| Short link không hoạt động | Link destination/expiry/version | Bật link công khai |

---

## 11. Thiết kế folder và dashboard theo nhóm người xem

### 11.1. Tách dashboard tổng quan và kỹ thuật

Một cách tổ chức tham khảo:

~~~text
Commerce /
  Service Overview /
    Checkout SLI Overview
    Payment SLI Overview
  Incident Investigation /
    Checkout Logs & Traces
    Dependency Errors
  Internal Reports /
    Weekly Reliability Summary
~~~

Đây là **gợi ý cấu trúc nội dung**. Folder tree chỉ hỗ trợ organization/permissions; không được coi là data isolation nếu datasource cho phép query rộng.

### 11.2. Quy tắc tách nội dung

**Dashboard tổng quan** nên:
- Có mục đích và người dùng rõ.
- Hiển thị service-level SLI và trạng thái telemetry.
- Dùng đơn vị, threshold và time range dễ hiểu.
- Có ít dữ liệu nhạy cảm.
- Có links tới runbook hoặc dashboard kỹ thuật.

**Dashboard kỹ thuật** có thể:
- Chứa nhiều labels, dependencies, instance metrics.
- Liên kết logs/traces cụ thể.
- Cung cấp Explore/data links.
- Có permissions chặt chẽ nếu các nguồn dữ liệu nhạy cảm.

**Dashboard hậu kiểm** nên:
- Ưu tiên dữ liệu tóm tắt và absolute time range.
- Có annotations cho deploy/incident.
- Ghi rõ query/data limitations.
- Không nhầm trang tổng quan live với bằng chứng bất biến.

### 11.3. Team ownership

Mỗi dashboard cần có owner:
- Ai duy trì panels/queries/variables?
- Ai phê duyệt truy cập?
- Ai kiểm tra datasource/security?
- Ai phản hồi khi link hỏng?
- Ai review khi service/tenant ownership thay đổi?

Không đặt dashboard không owner trong folder rộng vì khó kiểm soát dữ liệu, quyền và quá trình sửa.

### 11.4. Quyền để edit provisioning

Khi dashboard được quản lý bằng JSON/config-as-code:
- Editor UI không nhất thiết là nguồn sự thật; thay đổi có thể bị provisioning ghi đè.
- Người dùng cần biết quy trình đề xuất thay đổi qua repository/review.
- Không cấp quyền edit chỉ để xem query nếu có chức năng xem/query thích hợp.
- Khi thay variables, datasource UID, folder hoặc permissions, kiểm thử lại links chia sẻ đã tồn tại.

### 11.5. Chia sẻ qua nhiều team

Nếu nhóm A cần xác minh dependency của nhóm B:
- Xác định chỉ số/chi tiết nào đủ để trả lời câu hỏi.
- Cân nhắc dashboard summary cross-team có read-only access.
- Không giả định team A được xem raw logs/traces tenant B.
- Nếu cần phối hợp điều tra, xin quyền theo quy trình có owner và hạn.
- Không chuyển dữ liệu giữa tenants bằng query URL không kiểm soát.

---

## 12. Case studies: chọn sai cách chia sẻ và cách sửa

### 12.1. Case 1 — Gửi link live cho postmortem

**Bối cảnh:** SRE gửi link Last 15 minutes trong ticket về sự cố buổi sáng. Hôm sau, người review mở thấy hệ thống ổn định và không thấy spike.

**Nguyên nhân:** Time range tương đối dịch theo thời gian.

**Cách sửa:** Gửi absolute time range và timezone; ghi mốc bắt đầu/kết thúc. Nếu cần chứng cứ bất biến, tạo bản xuất đã rà soát kèm thời điểm tạo.

**Bài học:** Một link live là đường vào dữ liệu, không phải bằng chứng đóng băng.

### 12.2. Case 2 — Người quản lý thấy dữ liệu quá chi tiết

**Bối cảnh:** Người gửi cung cấp link sang Explore Loki chứa raw error logs. Người nhận chỉ cần biết mức độ ảnh hưởng và thời gian khôi phục.

**Rủi ro:** Tiết lộ metadata và nội dung không cần thiết, tăng gánh nặng diễn giải.

**Cách sửa:** Dùng overview dashboard read-only hoặc bảng tóm tắt đã review; giữ raw logs cho người được ủy quyền điều tra.

**Bài học:** Chọn mức dữ liệu theo mục đích, không theo công cụ người gửi đã mở.

### 12.3. Case 3 — Panel link bị hiểu là giới hạn quyền

**Bối cảnh:** Team phụ thuộc được gửi một panel về payment latency. Họ đã có quyền query rộng tới datasource; panel URL không ngăn được truy vấn metrics của service khác.

**Nguyên nhân:** Nhầm UI navigation với data authorization.

**Cách sửa:** Kiểm tra RBAC/datasource/backend tenant; xác định dữ liệu được phép xem. Đừng coi link panel là cách giới hạn truy cập.

**Bài học:** Link và filters truyền ngữ cảnh, không phải hàng rào truy cập.

### 12.4. Case 4 — Cấp Editor chỉ để xem dashboard

**Bối cảnh:** Một nhân viên mới không mở được dashboard. Owner thêm họ vào team Editor toàn folder để xử lý nhanh.

**Hậu quả:** Người này có thể có quyền thay panels/config ngoài nhu cầu, tùy effective permissions.

**Cách sửa:** Chuyển sang quyền read-only phù hợp, test bằng viewer account, ghi owner và thời hạn.

**Bài học:** Quyền xem không đòi hỏi quyền sửa.

### 12.5. Case 5 — Short link không giải quyết lỗi quyền

**Bối cảnh:** URL đầy đủ không mở được do 403, người gửi tạo short link rồi gửi lại; kết quả vẫn 403.

**Nguyên nhân:** Short link không thay membership/permission.

**Cách sửa:** Kiểm tra SSO, organization, folder/dashboard access; cấp quyền tối thiểu theo quy trình.

**Bài học:** Rút gọn địa chỉ không thay đổi cơ chế authorization.

### 12.6. Case 6 — Snapshot chứa identifiers nhạy cảm

**Bối cảnh:** Một snapshot được gửi trong nhiều kênh chat. Snapshot có tooltip/table chứa request identifiers và thông tin khách hàng chưa được rà soát.

**Hậu quả:** Dữ liệu tĩnh tồn tại ngoài vòng đời quyền của dashboard; có thể bị truy cập lại.

**Cách sửa:** Thực hiện data exposure review, thu hồi/xóa theo policy, thay bằng authenticated dashboard đã giảm dữ liệu hoặc bản tóm tắt đã redaction.

**Bài học:** Snapshot/bản xuất là một bản sao dữ liệu cần quản lý riêng.

### 12.7. Case 7 — Dashboard mở nhưng Loki panel lỗi tenant

**Bối cảnh:** Người nhận có folder View nhưng logs panel báo lỗi do datasource hoặc tenant routing.

**Nguyên nhân:** Dashboard permission và datasource authorization tách biệt.

**Cách sửa:** Xác định viewer có cần logs không; nếu có thì cấp đúng datasource/tenant; nếu không, cung cấp overview không yêu cầu raw logs.

**Bài học:** Mở dashboard thành công không đảm bảo mở mọi tín hiệu.

### 12.8. Case 8 — Cấp quyền xong nhưng quên thu hồi

**Bối cảnh:** Một kỹ sư hỗ trợ sự cố được thêm vào team có quyền xem raw traces tạm thời. Sự cố kết thúc nhưng membership giữ nguyên nhiều tháng.

**Rủi ro:** Quyền tồn đọng, phạm vi truy cập vượt nhu cầu.

**Cách sửa:** Gắn thời hạn/case ticket, owner review, thu hồi membership/role và xác minh ảnh hưởng đến datasource; rà soát snapshots/exports tạm.

**Bài học:** Kế hoạch thu hồi phải được xác định ngay lúc cấp quyền.


---

## 13. Thực hành A — Gửi dashboard cho hai nhóm người xem

**Mục tiêu:** Chọn đúng hình thức chia sẻ theo mục đích và kiểm chứng quyền, không chỉ tạo được một URL.

### Bối cảnh

Dashboard `Checkout SLI Overview` dùng Prometheus metrics và liên kết tới Loki/Tempo. Có hai người nhận:
- Trưởng ca cần xem tỷ lệ lỗi và độ trễ.
- SRE cần xem logs/traces để điều tra.

### Chuẩn bị

Dùng môi trường staging hoặc dashboard test đã được duyệt. Có ít nhất hai identities test với vai trò tương đương hai nhóm người nhận. Không dùng dữ liệu khách hàng chưa được phê duyệt.

### Các bước

1. Ghi service/environment và khoảng thời gian cần xem.
2. Xác định hai nhóm cần quyền gì: read-only overview hay Explore/datasource query.
3. Kiểm tra dashboard nằm ở folder nào và team nào đang có quyền View.
4. Với trưởng ca, tạo dashboard link từ chức năng Share của Grafana.
5. Chọn khoảng thời gian thích hợp; nếu là sự cố đã qua, dùng absolute range.
6. Sao chép link và mở bằng test account read-only.
7. Xác nhận thấy title, service, environment, error rate, latency và thời gian.
8. Với SRE, mở panel có lỗi rồi dùng link tới Loki hoặc Tempo.
9. Kiểm tra quyền datasource và tenant bằng test identity SRE.
10. Đảm bảo người nhận thứ nhất không được cấp thêm Edit/Explore ngoài nhu cầu.
11. Ghi nội dung nhạy cảm có thể thấy ở mỗi cấp.
12. Viết hai thông điệp ngắn: một tổng quan cho trưởng ca, một chứa đường điều tra cho SRE.

### Kết quả mong đợi

| Người nhận | Xem dashboard | Thấy logs/traces thô | Chỉnh dashboard |
| --- | --- | --- | --- |
| Trưởng ca | Có trong phạm vi được cấp | Chỉ khi policy cho phép | Không |
| SRE được ủy quyền | Có | Có theo datasource/tenant access | Không cần, trừ nhiệm vụ khác |

Đây là mục tiêu thiết kế của bài tập, không phải cam kết mọi role Grafana mặc định hoạt động chính xác như bảng. Phải kiểm thử theo cấu hình triển khai.

**Tiêu chí đạt:** Hai người nhận hoàn thành nhu cầu mà không có quyền thừa; khi thiếu quyền, quy trình hướng dẫn xin quyền thay vì mở public.

---

## 14. Thực hành B — Giữ thời gian và biến khi chuyển giao sự cố

**Mục tiêu:** Gửi một link để người nhận nhìn cùng thời gian và service, không bị lệch do relative range hoặc variable defaults.

### Bài toán

Sự cố xảy ra trong cửa sổ 14:10–14:25 UTC+7 với service `checkout-api`, environment `production`. Nhóm trực ca cần chuyển giao kèm đường drill-down sang Tempo.

### Các bước

1. Mở dashboard overview đúng service và environment.
2. Đặt absolute time range bao phủ cả trước và sau sự cố, ví dụ 14:05–14:35 UTC+7.
3. Chọn cluster/namespace nếu incident chỉ ảnh hưởng một nơi.
4. Kiểm tra dashboard variable values, đặc biệt `All`/multi-value.
5. Sao chép link từ chức năng chia sẻ.
6. Dùng viewer test mở link trong một session mới.
7. So service/environment/timezone/time range với người gửi.
8. Mở p95 latency panel và xác nhận vị trí spike.
9. Mở Loki logs theo cùng khoảng thời gian nếu có quyền.
10. Mở Tempo trace bằng Trace ID test hợp lệ, nếu sampling/retention cho phép.
11. Ghi rõ nếu một tín hiệu không có dữ liệu hoặc người nhận không đủ quyền.
12. Tạo một ghi chú chuyển giao gồm observation, hypothesis, owner và timestamp.
13. Sau một thời gian, mở lại link để xác nhận absolute time không dịch.
14. Nếu cần bằng chứng cố định, so link với bản tĩnh đã được rà soát và ghi thời điểm xuất.

### Tiêu chí đạt

Người nhận nhìn cùng ngữ cảnh service/environment/time, không nhầm dashboard live với snapshot, và biết tín hiệu nào có thể drill-down theo quyền hiện hành.

---

## 15. Thực hành C — Kiểm thử quyền trước và sau khi thu hồi

**Mục tiêu:** Phân biệt authorization của dashboard, folder và datasource; xác minh revocation.

### Chuẩn bị

Một nhóm test `incident-readers` hoặc nhóm tương đương do admin/owner cấp trong môi trường an toàn. Không tự thay cấu hình production nếu chưa có quyền.

### Các bước

1. Ghi hiện trạng folder/dashboard permissions.
2. Tạo một tài khoản viewer tương đương người nhận.
3. Thử mở dashboard khi chưa có quyền; ghi message.
4. Theo quy trình phê duyệt, cấp View cho nhóm tại đúng folder/dashboard.
5. Đăng nhập lại hoặc đồng bộ session để kiểm tra effective permissions.
6. Xác nhận viewer mở được dashboard.
7. Kiểm tra viewer không được Edit nếu không cần.
8. Thử mở panel link và dashboard variables.
9. Thử mở Loki/Tempo link; ghi rõ có hoặc không có quyền datasource/tenant.
10. Xác minh viewer không thể query dữ liệu ngoài phạm vi cho phép khi thiết kế security yêu cầu.
11. Ghi ngày hết hạn/quyền được phê duyệt trong ticket.
12. Thu hồi membership/permission sau bài test.
13. Thử lại bằng viewer account, xác nhận truy cập được thu hồi.
14. Nếu đã tạo bản xuất, đánh giá bản sao đó riêng; không mặc định quyền thu hồi xóa file.
15. Khôi phục mọi cấu hình test theo quy trình.

### Tiêu chí đạt

Có bằng chứng trước cấp quyền, sau cấp quyền và sau thu hồi, cùng giải thích vì sao dashboard view và raw datasource access là hai phạm vi khác nhau.

---

## 16. Thực hành D — Chọn link hay bản tĩnh cho hậu kiểm

**Mục tiêu:** Đưa ra quyết định cân bằng giữa khả năng tái hiện, tính cố định và rủi ro chia sẻ dữ liệu.

### Bối cảnh

Người viết postmortem cần chứng minh p95 latency tăng khi deploy; có khả năng trace/log chứa request identifiers. Một số người đọc chỉ có quyền xem báo cáo tổng hợp.

### Các bước

1. Xác định người đọc tài liệu hậu kiểm.
2. Ghi service, environment, time range và timezone.
3. Tạo absolute dashboard link tới panel liên quan.
4. Ghi nguồn metrics và limitations (late data, retention, sampling).
5. Xác định báo cáo có thật sự cần file ảnh/PDF hoặc snapshot không.
6. Nếu cần bản tĩnh, kiểm tra tính năng render/export được hỗ trợ và policy của tổ chức.
7. Giảm dữ liệu về SLI/timeline cần thiết; không đưa raw token/PII.
8. Xem lại file cuối sau khi xuất, không chỉ preview.
9. Lưu file vào kho có quyền/retention.
10. Kiểm tra bằng identity chỉ được xem báo cáo: người đó có đọc đúng tài liệu mà không truy cập raw logs?
11. Ghi thời điểm tạo bằng chứng và loại nguồn.
12. Xác minh link dashboard vẫn tuân thủ quyền Grafana.
13. So static artifact với dữ liệu trong absolute range.
14. Nêu rõ dữ liệu có thể thay đổi nếu backend backfill hoặc queries được sửa.
15. Ghi owner và kế hoạch lưu/xóa bản tĩnh.

### Tiêu chí đạt

Báo cáo có evidence đủ để giải thích sự kiện, không mở rộng quyền xem raw telemetry hoặc để file mất kiểm soát.

---

## 17. Bài tập tình huống tổng hợp

### Đề bài

Trong một ca trực, hệ thống thanh toán bị tăng lỗi. Có bốn nhóm cần thông tin:

1. **SRE on-call:** đang điều tra p95 và trace.
2. **Nhóm phụ thuộc:** cần xác nhận dependency timeout của `payment-api`.
3. **Quản lý sản phẩm:** cần mức độ ảnh hưởng, không cần raw logs.
4. **Nhóm hậu kiểm:** cần bằng chứng sau sự cố, trong đó một số logs có dữ liệu nhạy cảm.

Grafana có các dashboard overview và technical, kết nối Prometheus, Loki, Tempo. Nhóm phụ thuộc không có quyền raw logs của payment tenant; một số dashboard variables dùng tên khác nhau giữa các dashboard.

**Yêu cầu:**

- Chọn một phương thức chia sẻ phù hợp cho mỗi nhóm.
- Nêu quyền tối thiểu cần kiểm tra.
- Ghi loại time range cần dùng.
- Chọn nguồn dữ liệu và thông tin không nên gửi.
- Mô tả cách xử lý trường hợp một người nhận mở link nhưng gặp 403.
- Giải thích vì sao chỉ gửi panel link không giới hạn quyền query backend.
- Đề xuất quy trình postmortem có bằng chứng và retention.

### Bảng gợi ý

| Nhóm | Hình thức | Quyền | Time range | Trọng tâm |
| --- | --- | --- | --- | --- |
| SRE | Dashboard kỹ thuật + Explore/Tempo links | View + datasource/tenant query phù hợp | Live hoặc absolute để điều tra | Nguyên nhân và timeline |
| Team phụ thuộc | Panel/dashboard giới hạn + tóm tắt | View scope cần thiết | Absolute theo sự cố | Dependency error |
| Quản lý | Overview read-only hoặc bản tóm tắt | View tổng hợp hoặc file nội bộ | Cửa sổ sự cố | Ảnh hưởng/khôi phục |
| Hậu kiểm | Absolute link + bản tĩnh được rà soát khi cần | Theo tài liệu và nguồn | Absolute, có timestamp export | Bằng chứng cố định |

Đáp án tốt cần giải thích **vì sao** chọn dạng chia sẻ và chỉ ra ranh giới authorization thực sự thay vì dựa vào UI filters.

---

## 18. Câu hỏi tự kiểm tra

### Câu 1
Người nhận muốn xem KPI hiện tại. Vì sao dashboard link xác thực thường phù hợp hơn ảnh chụp?

### Câu 2
Một link Grafana có tự cấp quyền View hoặc Explore cho người chưa được ủy quyền không?

### Câu 3
Panel link có giới hạn quyền người nhận chỉ được truy vấn đúng panel đó không?

### Câu 4
Khi nào nên dùng absolute time range thay vì `now-1h`?

### Câu 5
Vì sao một absolute time link vẫn chưa phải bằng chứng dữ liệu bất biến?

### Câu 6
Tại sao cần ghi timezone khi gửi incident timeline?

### Câu 7
Một biến `var-service` trong URL có tự ngăn người nhận query service khác không?

### Câu 8
Short link khác gì với quyền truy cập vào dashboard?

### Câu 9
Vì sao snapshot có rủi ro bảo mật khác authenticated dashboard link?

### Câu 10
Bản PDF/ảnh được gửi qua chat có tiếp tục chịu folder permissions của Grafana không?

### Câu 11
Trưởng ca cần số liệu tổng hợp. Có cần cấp Edit để họ xem panel không?

### Câu 12
Viewer trong Grafana có bảo đảm mọi dữ liệu họ nhìn thấy đều không nhạy cảm không?

### Câu 13
Folder permissions và datasource permissions có phải một cơ chế duy nhất không?

### Câu 14
Cần kiểm tra gì trước khi gửi link Tempo trace tới đồng nghiệp?

### Câu 15
Vì sao Explore link có thể thất bại dù dashboard overview mở được?

### Câu 16
Nếu người nhận gặp 403, có nên tạo public dashboard để họ xem nhanh không?

### Câu 17
Vì sao cần kiểm tra bằng viewer test account thay vì chỉ admin account?

### Câu 18
Trong tổ chức dùng SSO, group membership có cần owner và quy trình thu hồi không?

### Câu 19
Một dashboard có label `customer_id` trong tooltip. Người gửi nên làm gì trước khi chia sẻ rộng?

### Câu 20
Vì sao không nên đặt token hoặc mật khẩu trong query parameters của URL?

### Câu 21
Khi nào scheduled reporting có thể là lựa chọn phù hợp, và cần kiểm tra gì?

### Câu 22
Một link cùng dashboard nhưng hai người xem khác kết quả. Có thể do những nguyên nhân nào?

### Câu 23
Vì sao nên tách dashboard tổng quan và dashboard điều tra kỹ thuật?

### Câu 24
Nếu Loki panel trống, có thể kết luận user không có quyền truy cập không?

### Câu 25
Khi người nhận rời nhóm, việc thu hồi dashboard access có xóa mọi screenshot họ từng nhận không?

### Câu 26
Dấu hiệu nào cho thấy một link chia sẻ có đủ context để người nhận điều tra đúng?

### Câu 27
Chia sẻ một dashboard có query filter cho service A có thay thế tenant isolation không?

### Câu 28
Khi một trace không tìm thấy do sampling, người nhận nên được thông báo gì?

### Câu 29
Trong hậu kiểm, tại sao cần giữ timestamp xuất bằng chứng và nguồn dữ liệu?

### Câu 30
Ba yếu tố đầu tiên cần xác định trước khi quyết định cách chia sẻ nội bộ là gì?

---

## 19. Đáp án tham khảo

1. Dashboard link có thể truy vấn dữ liệu mới, tương tác theo quyền và đi tới panels/Explore; ảnh là trạng thái tĩnh lúc chụp.
2. Không; quyền phụ thuộc xác thực và authorization của Grafana/datasource/backend.
3. Không; panel link định hướng giao diện, không phải cơ chế row/tenant-level authorization.
4. Khi chuyển giao mốc sự cố đã xảy ra hoặc cần tái hiện khoảng thời gian cố định.
5. Dữ liệu có thể đến muộn, hết retention, được backfill hoặc thay đổi query/dashboard.
6. Để tránh nhầm thời điểm giữa các địa điểm/người dùng và bảo đảm cùng cửa sổ quan sát.
7. Không; variable là filter giao diện, không phải data-access boundary.
8. Short link rút gọn địa chỉ; quyền thường vẫn theo tài nguyên đích.
9. Snapshot có thể chứa dữ liệu tĩnh và tồn tại ở nơi lưu/phạm vi truy cập riêng, có thể rộng hơn dashboard.
10. Không. File rời khỏi Grafana cần kho lưu/phân quyền/retention riêng.
11. Không. Read-only view là mục tiêu phù hợp nếu không có nhiệm vụ chỉnh dashboard.
12. Không. Dashboard/datasource có thể trả logs/labels/trace attributes nhạy cảm; Viewer không phải lớp redaction.
13. Không. Dashboard/folder kiểm soát tài nguyên giao diện; datasource/backend có authorization khác.
14. Trace ID format, datasource UID, tenant/permissions, sampling/retention và time range.
15. Người nhận có thể thiếu quyền Explore, datasource query hoặc tenant scope theo bản triển khai.
16. Không. Cần yêu cầu cấp quyền tối thiểu qua SSO/team/folder/datasource theo quy trình.
17. Admin có effective permissions rộng; viewer mới mô phỏng thực tế người nhận.
18. Có. Cần owner, phê duyệt, định kỳ rà soát và thu hồi khi hết nhu cầu.
19. Rà soát dữ liệu, hạn chế audience và thực hiện redaction/authorization đúng tầng.
20. URL có thể vào browser history, chat, proxy logs và các hệ thống liên quan.
21. Với báo cáo định kỳ cho audience cố định; kiểm tra edition/plan, renderer, quyền, retention và sự cố export/query.
22. Timezone, time range relative, variables, organization, datasource/tenant, retention, data arrival, dashboard version hoặc permission.
23. Để đáp ứng mức thông tin khác nhau, giảm dữ liệu nhạy cảm và giữ luồng điều tra rõ ràng.
24. Không. Query rỗng có thể do filters, time range, ingestion, permissions hoặc query error; cần kiểm tra.
25. Không. Bản sao tĩnh phải được quản lý/thu hồi riêng.
26. Xác định được dashboard, service, environment, cluster nếu cần, time window, timezone, mục đích và đường drill-down.
27. Không. Backend/datasource/tenant cần thực thi ranh giới dữ liệu nếu có yêu cầu.
28. Không thấy trace không chứng minh request không xảy ra; cần kiểm tra sampling/export/retention và các nguồn khác.
29. Để biết ảnh/tệp mô tả thời điểm nào, nguồn nào và hạn chế gì nếu dữ liệu sau đó đổi.
30. **Người xem, mục đích và phạm vi/quyền dữ liệu cần chia sẻ.**


---

## 20. Checklist trước khi gửi dashboard, panel hoặc bản xuất

### A. Người nhận và mục đích

- [ ] Biết chính xác nhóm người nhận và owner của nhóm.
- [ ] Đã xác định mục đích: live, điều tra, chuyển giao, báo cáo hay hậu kiểm.
- [ ] Nội dung chia sẻ chỉ gồm dữ liệu cần thiết.
- [ ] Đã chọn overview hay technical view phù hợp với nhu cầu.
- [ ] Không cấp quyền chỉnh sửa chỉ để người nhận xem.
- [ ] Không mở public/anonymous access để né một lỗi quyền nội bộ.

### B. Dữ liệu và ngữ cảnh

- [ ] Dashboard đúng service và environment.
- [ ] Cluster/namespace/tenant đúng khi cần.
- [ ] Variables trong URL có tên và giá trị đúng.
- [ ] Time range là absolute nếu cần tái hiện incident cũ.
- [ ] Timezone được ghi rõ.
- [ ] Dashboard title/panel title và đơn vị đủ rõ.
- [ ] Không nhầm dashboard live với snapshot hoặc bản xuất cố định.
- [ ] Đã kiểm tra sampling/retention khi link tới Tempo.
- [ ] Đã kiểm tra dữ liệu đến muộn khi dùng kết quả để hậu kiểm.

### C. Xác thực và phân quyền

- [ ] Người nhận có thể đăng nhập qua SSO/identity được cấp.
- [ ] Organization và folder/dashboard access đúng.
- [ ] Quyền View/Edit phù hợp với nhiệm vụ.
- [ ] Datasource access được kiểm tra riêng cho Prometheus/Loki/Tempo.
- [ ] Explore/trace/log links được kiểm tra bằng identity người nhận.
- [ ] Ranh giới dữ liệu được thực thi ở tầng phù hợp, không chỉ bằng variable.
- [ ] Không có tài khoản hoặc credentials dùng chung.
- [ ] Quyền tạm thời có owner, thời hạn và kế hoạch thu hồi.

### D. Bảo mật và quyền riêng tư

- [ ] Không có secrets, auth headers, cookies hoặc passwords trong URL.
- [ ] Log payload, trace attributes và metric labels đã được phân loại.
- [ ] Không chia sẻ customer identifiers ngoài audience được phép.
- [ ] Tooltip, Inspect/Export và table hidden fields đã được đánh giá.
- [ ] Không tạo snapshot công khai cho dữ liệu nội bộ.
- [ ] Nếu cần PDF/ảnh, bản xuất đã được kiểm tra sau khi tạo.
- [ ] File xuất được lưu ở kho có phân quyền và retention.
- [ ] Đã đánh giá khả năng người nhận forward hoặc lưu file.

### E. Trải nghiệm người xem

- [ ] Đã thử link với viewer tương đương, không chỉ account admin.
- [ ] Không bị 403/404 hoặc đưa đến dashboard sai.
- [ ] Panel queries không lỗi do datasource/tenant.
- [ ] No data, stale và query error được phân biệt.
- [ ] Người nhận thấy cùng time range/filters như ý định.
- [ ] Link tới logs/traces mở đúng đích khi quyền cho phép.
- [ ] Thông điệp gửi kèm nêu quan sát, giả thuyết và bước tiếp theo.
- [ ] Có người liên hệ nếu cần xin quyền hoặc kiểm tra kết quả.

### F. Quản trị vòng đời

- [ ] Có owner của dashboard và nguồn dữ liệu.
- [ ] Có ticket hoặc bằng chứng approval khi policy yêu cầu.
- [ ] Có lịch review quyền định kỳ.
- [ ] Biết dashboard có được provisioning từ code không.
- [ ] Link/exports/snapshots tạm thời có cách thu hồi/xóa tương ứng.
- [ ] Khi thay folder/datasource/variable đã retest các links quan trọng.
- [ ] Không coi việc xóa link khỏi chat là thu hồi dữ liệu đã phát tán.

---

## 21. Bảng quyết định trong 30 giây

| Tình huống | Chọn cách gì? | Việc bắt buộc kiểm tra |
| --- | --- | --- |
| Đồng nghiệp on-call cần xem ngay sự cố đang diễn ra | Authenticated dashboard link | SSO, view, time live, service/environment |
| Muốn chỉ vào một spike | Panel link kèm ghi chú | Không nhầm panel link với quyền |
| Kỹ sư cần xem exception trace | Tempo/Explore link | Datasource UID, tenant, Trace ID, retention |
| Team khác chỉ cần biết dependency có lỗi | Dashboard/panel tóm tắt có read-only scope | Data minimization và quyền nguồn |
| Người quản lý cần báo cáo gọn | Overview read-only hoặc bản tĩnh được duyệt | Không có raw logs/PII |
| Cần tái hiện sự cố ngày hôm trước | Absolute time dashboard link | Timezone, query version, dữ liệu đến muộn |
| Cần bằng chứng cho hậu kiểm | Absolute link + bản xuất đã review nếu cần | Source/time/retention/file access |
| Nhân viên chưa được cấp quyền | Quy trình xin quyền | Không dùng public/snapshot thay authorization |
| Chỉ cần gửi một URL ngắn | Short link nội bộ nếu hỗ trợ | Vẫn kiểm tra quyền đích |
| Muốn nhúng vào cổng thông tin nội bộ | Xem xét iframe theo policy/version | SSO/cookies/embedding/security review |
| Muốn gửi tự động định kỳ | Reporting khi edition hỗ trợ | Recipient, renderer, quyền và lưu trữ file |
| Link đã gửi cần hết hiệu lực | Thu hồi quyền và rà soát bản sao | Dashboard/datasource vs snapshots/exports |

**Thứ tự quyết định:** người nhận → nhiệm vụ → dữ liệu tối thiểu → hình thức → permission → time/variables → kiểm thử → gửi → thu hồi nếu cần.

---

## 22. Tổng kết

Chia sẻ nội bộ Grafana tốt là một **quyết định về mục đích, mức dữ liệu và quyền**, không chỉ là thao tác lấy URL.

Cần nhớ:

1. **Dashboard/panel links** phù hợp với người dùng nội bộ cần dữ liệu live và tương tác, với điều kiện họ có quyền.
2. **Explore, Loki và Tempo deep links** giúp điều tra, nhưng phải kiểm tra riêng datasource/tenant access.
3. **Ảnh, PDF và snapshots** có giá trị khi cần bản cố định nhưng tạo bản sao dữ liệu cần kiểm soát ngoài Grafana.
4. **Short links** giúp gọn đường dẫn, không cấp thêm quyền.
5. **Folder/dashboard permissions** và **datasource/backend authorization** là các lớp khác nhau; một dashboard variable không thay thế ranh giới bảo mật.
6. **Absolute time range, timezone và service/environment filters** làm người nhận xem đúng tình huống đã được người gửi quan sát.
7. **Dữ liệu nhạy cảm** có thể nằm trong labels, logs, trace attributes, tooltip, URL hoặc bản xuất; phải rà soát trước khi tăng audience.
8. **Least privilege, owner, thời hạn và thu hồi** là một phần của quy trình chia sẻ chứ không phải việc làm sau.
9. **Kiểm thử bằng viewer identity** mới cho biết đường dẫn có thực sự hoạt động với người nhận.
10. **Grafana version/edition** có thể thay đổi UI Share, snapshot, reports, datasource permissions hoặc RBAC; luôn đối chiếu triển khai thực tế trước khi áp dụng.

### Luồng vận hành đề xuất

~~~mermaid
flowchart LR
    A[Ai xem?] --> B[Để làm gì?]
    B --> C[Chọn dữ liệu tối thiểu]
    C --> D[Dashboard / Panel / Explore / Export]
    D --> E[Kiểm tra SSO + folder + datasource]
    E --> F[Giữ service / environment / time]
    F --> G[Test bằng viewer]
    G --> H[Gửi link + chú giải]
    H --> I[Review / thu hồi khi hết nhu cầu]
~~~

### Tài liệu tham khảo

Các trang chính thức sau có thể dùng để đối chiếu **phiên bản Grafana thực tế** trước khi cấu hình:

- [Grafana — Share dashboards and panels](https://grafana.com/docs/grafana/latest/dashboards/share-dashboards-panels/)
- [Grafana — Manage dashboards](https://grafana.com/docs/grafana/latest/dashboards/manage-dashboards/)
- [Grafana — Dashboard permissions](https://grafana.com/docs/grafana/latest/dashboards/manage-dashboards/manage-dashboard-permissions/)
- [Grafana — Roles and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/)
- [Grafana — User management](https://grafana.com/docs/grafana/latest/administration/user-management/)
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/)
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/#dashboards)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Tempo datasource](https://grafana.com/docs/grafana/latest/datasources/tempo/)
- [Grafana — Loki datasource](https://grafana.com/docs/grafana/latest/datasources/loki/)

**Ghi chú cuối:** Các khả năng như RBAC chi tiết, snapshot, externally shared dashboards, embedded views và reporting phụ thuộc phiên bản, edition, cấu hình và chính sách tổ chức. Bài học cung cấp quy tắc lựa chọn và kiểm thử; không mặc định mọi menu/tính năng xuất hiện giống nhau ở mọi hệ thống.


