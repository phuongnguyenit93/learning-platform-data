# Xác minh quyền bằng đúng vai trò của người nhận

## 1. Mở được dashboard bằng tài khoản Admin chưa chứng minh đã chia sẻ thành công

Một kỹ sư tạo dashboard Grafana theo dõi dịch vụ `checkout`, truy vấn Prometheus và gắn liên kết tới Loki Explore, Tempo Trace view. Trong lúc cấu hình, kỹ sư đăng nhập bằng tài khoản quản trị và thấy tất cả panel hoạt động. Sau đó gửi URL cho người trực ca đêm có quyền Viewer. Người trực có thể gặp một trong các tình huống:

- Không mở được dashboard vì thiếu quyền trên folder.
- Mở được trang nhưng panel trả **Access denied** vì thiếu quyền truy vấn datasource.
- Nhìn thấy Stat tổng quan nhưng không mở được log hoặc trace trong Data link.
- Mở được dashboard production nhưng một variable cho phép truy vấn cả staging hoặc dữ liệu tenant khác không thuộc phạm vi được phép.
- Nhìn thấy kết quả **No data** do nhãn/service/time range không khớp, và người quản trị lầm tưởng đây là lỗi phân quyền.

Vì vậy, **“chính tôi đã xem được” không phải bằng chứng “người nhận được phép và có thể dùng được”**. Việc chia sẻ đúng đòi hỏi kiểm chứng với **danh tính, vai trò, thành viên nhóm, phạm vi dữ liệu và hành trình thao tác tương đương người nhận thật**.

Bài học thuộc chương **Chia sẻ và phân quyền** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích, đồng thời sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để điều tra sự cố. Bài này tập trung vào **kiểm thử quyền truy cập thực tế trước khi trao dashboard cho người khác**, không chỉ hướng dẫn bấm nút Share.

> **Nguyên tắc chính:** Quyền của người gửi và quyền của người nhận là hai bối cảnh khác nhau. Hãy kiểm thử **một đường đi hoàn chỉnh**: đăng nhập → tìm/mở dashboard → tải panel → đổi phạm vi được phép → mở log/trace → thực hiện hành động đúng vai trò; đồng thời xác nhận **không** truy cập được những dữ liệu và chức năng ngoài quyền.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **authentication**, **authorization**, **quyền trên dashboard/folder**, **quyền datasource** và **quyền backend tenant**.
2. Xác định vai trò/thành viên nhóm thực của người nhận thay vì thử bằng tài khoản Admin hoặc Editor có quyền rộng.
3. Phân biệt quyền Viewer/Editor/Admin ở mức tổ chức với RBAC tùy biến và quyền chi tiết theo phiên bản/edition.
4. Lập ma trận **vai trò × tài nguyên × hành động × phạm vi dữ liệu**.
5. Thực hiện cả **positive tests** (được phép phải hoạt động) và **negative tests** (không được phép phải bị chặn).
6. Kiểm tra dashboard, panels, queries, variables, Explore, links, logs, traces và tùy chọn export/share bằng đúng vai trò.
7. Nhận biết URL/variable/hidden panel/transformation **không phải** hàng rào bảo mật dữ liệu.
8. Chẩn đoán có phương pháp các lỗi 401, 403, Not found, No data và lỗi datasource/tenant/network.
9. Ghi lại evidence kiểm thử mà không để lộ tokens, cookies, credentials hoặc PII.
10. Tổ chức kiểm thử lại khi SSO groups, RBAC, datasource, provisioning hoặc phạm vi dịch vụ thay đổi.

## 2. Mô hình truy cập: cần vượt qua nhiều lớp

Grafana là giao diện cho nhiều nguồn dữ liệu. Quyền xem một dashboard **không tự chứng minh** quyền đọc dữ liệu bên trong, và quyền datasource trong Grafana cũng **không luôn bảo đảm** backend đã cô lập dữ liệu đúng tenant.

### 2.1. Năm lớp cần phân biệt

| Lớp | Câu hỏi | Ví dụ kiểm tra |
|---|---|---|
| **Danh tính (Authentication)** | Ai đang đăng nhập và qua cơ chế nào? | SSO/OAuth, LDAP, Grafana local, service account |
| **Quyền Grafana (Authorization)** | Người này được xem/sửa dashboard, folder, Explore, alerts không? | Organization role, folder permissions, RBAC grants |
| **Datasource access** | Vai trò này được query nguồn dữ liệu nào? | Prometheus production, Loki restricted, Tempo traces |
| **Backend scope / tenant** | Nguồn có thực thi namespace, tenant, labels và quyền dữ liệu không? | Loki tenant, Tempo tenant, Prometheus backend/multi-tenancy |
| **Hành động và điều hướng** | Từ trang này người dùng có thể làm việc gì, mở đâu? | Variables, data links, panel inspect, export, query, share |

### 2.2. Luồng truy cập

```mermaid
flowchart TD
    A[Người nhận mở URL dashboard]
    B{Danh tính / session hợp lệ?}
    C[Đăng nhập hoặc SSO]
    D{Org + folder/dashboard cho phép xem?}
    E[403 / Not found tùy cơ chế]
    F[Dashboard hiển thị]
    G{Datasource query được phép?}
    H[Panel lỗi quyền / datasource]
    I{Backend tenant + phạm vi data hợp lệ?}
    J[Chặn dữ liệu ngoài phạm vi]
    K[Panel trả dữ liệu trong phạm vi]
    L[Thử Explore / links / traces / logs]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Không| E
    D -->|Có| F --> G
    G -->|Không| H
    G -->|Có| I
    I -->|Không| J
    I -->|Có| K --> L
```

Hình này mô tả **các kiểm soát cần tồn tại**, không khẳng định mọi Grafana instance đều có cùng thứ tự xử lý hay mã lỗi. Tính năng và cách phân quyền có thể khác giữa Grafana OSS, Grafana Enterprise, Grafana Cloud, phiên bản và cấu hình datasource.

### 2.3. “Mở được” và “được phép xem đúng data” là hai điều riêng

Một Viewer có thể mở dashboard với title `Checkout – Production` nhưng query chọn `environment=~".*"` hoặc dashboard variables cho phép chọn mọi môi trường. Nếu datasource/backend không giới hạn tenant hay tập dữ liệu, tên “Production” không ngăn người này truy vấn data khác. **Title, tags, row visibility, dropdown choices và URL filters không được coi là ACL.**

Một dashboard chỉ có panels lấy từ datasource đã cấp cho người dùng có thể vẫn để lộ **câu lệnh query, metric names, labels, log attributes hoặc identifiers nhạy cảm** qua Inspect/Explore/export, tùy quyền. Vì thế cần xác định người nhận được phép xem **dữ liệu nào**, không chỉ “trang nào”.

## 3. Những nhóm vai trò cần hiểu trước khi kiểm thử

### 3.1. Organization role khác folder permissions

Grafana thường có những **basic organization roles** như Viewer, Editor, Admin; một số triển khai bổ sung **RBAC roles và grants chi tiết**. Quyền thực tế là tổng hợp từ nhiều cơ chế đang được cấu hình, không thể suy chỉ từ một nhãn.

| Vai trò/nguồn quyền | Thông thường phục vụ | Cần kiểm tra thực tế |
|---|---|---|
| **Viewer** | Xem các tài nguyên mà người đó có quyền | Có mở folder/dashboard? Có query datasource/Explore được? |
| **Editor** | Tạo/sửa dashboard theo phạm vi được cấp | Có lưu/thay đổi panel tại folder cụ thể? |
| **Admin** | Quản trị tổ chức hoặc tài nguyên được cấp | Không dùng làm mẫu để chứng minh quyền Viewer |
| **Grafana RBAC tùy chỉnh** | Cho phép actions/resources cụ thể | Grants thực tế, phạm vi, version/edition |
| **Team / folder grant** | Cấp quyền theo nhóm trên folder/dashboard | Membership, inheritance/overrides, effective access |
| **Service account** | API/provisioning/automation | Token scopes, account role, không đại diện user người nhận |

Các mô tả này là định hướng, **không phải bảng quyền tuyệt đối** trên mọi Grafana version. Ví dụ, quyền cụ thể với data sources, alerting, dashboard sharing, Explore, Query inspector hoặc export có thể phụ thuộc RBAC và cấu hình triển khai.

### 3.2. Viewer không tự đồng nghĩa chỉ đọc một tập dữ liệu

Quyền Viewer thường nói về **hành động trong Grafana**. Trong một số cấu hình mặc định, người dùng được phép truy vấn datasources trong organization nếu không có cơ chế hạn chế bổ sung. Vì vậy:

- Không kết luận Viewer chỉ xem các đường đồ thị trong dashboard đã được gửi.
- Không kết luận Viewer luôn bị khóa Explore hoặc query editor.
- Không kết luận folder permission sẽ tự lọc các series Prometheus/Loki/Tempo về đúng service.
- Cần đánh giá data source permissions/RBAC và backend authorization thực tế, tùy bản/edition.

Nếu yêu cầu người dùng chỉ thấy dữ liệu khách hàng hoặc team của họ, cần một **ranh giới dữ liệu được thực thi**, ví dụ organization/workspace tách biệt, datasource và credential riêng, backend tenant isolation hoặc cơ chế phân quyền theo label được hỗ trợ, chứ không chỉ variable mặc định.

### 3.3. Quyền sửa và quyền xem cần thử riêng

Ví dụ yêu cầu “người trực chỉ xem, không được sửa dashboard” bao gồm **hai** kỳ vọng:

1. **Positive:** mở dashboard, thay time range, dùng variables và link điều tra được phép.
2. **Negative:** không lưu thay đổi vào dashboard gốc, không sửa folder permissions, datasource credentials hoặc alert rules.

Với tài khoản Editor, phải chứng minh khả năng thay đổi trong folder đích nếu quyền đó được yêu cầu, đồng thời bảo đảm không thể sửa tài nguyên ngoài phạm vi. Đừng suy kết quả từ nút **Edit** có hiện hay không: kiểm tra quyền hiệu lực và kết quả hành động an toàn, không thực hiện thay đổi phá hoại trên production.

### 3.4. SSO, nhóm và đồng bộ quyền

Trong hệ thống dùng SSO/LDAP/SCIM/team sync:

- Người vừa được thêm vào nhóm có thể cần login lại/refresh session để token/claims cập nhật, tùy cấu hình.
- Một người có thể thuộc nhiều nhóm; effective permissions có thể rộng hơn dự kiến.
- Quyền thông qua organization, team, folder hoặc custom roles có thể chồng nhau.
- Tài khoản local thử nghiệm không chắc có cùng claims với SSO recipient.
- Nếu nhóm bị thu hồi, cần kiểm tra **thời điểm hiệu lực** và session/token đã cấp.

Không yêu cầu người nhận gửi mật khẩu, token hoặc cookie để kiểm thử. Có thể nhờ họ tự thao tác với phiên đăng nhập của họ hoặc sử dụng test identity được **phê duyệt và cấu hình tương đương**.

## 4. Xác định phạm vi quyền trước khi nhấn Share

### 4.1. Ghi rõ người nhận và mục tiêu của họ

Ví dụ tình huống giả định:

| Người nhận | Nhu cầu hợp lệ | Không nên được phép |
|---|---|---|
| **SRE on-call Checkout** | Xem Checkout Production SLI, mở logs/traces liên quan, đọc runbook | Chỉnh datasource secrets hoặc folder permissions |
| **Developer Checkout** | Xem dashboard và Explore service được phân công | Đọc dữ liệu tenant khác nếu không được cấp |
| **Editor dashboard của nhóm** | Sửa panels/queries trong folder team | Sửa dashboard bộ phận khác |
| **Manager read-only** | Xem SLI tổng quan và báo cáo phù hợp | Nhìn raw PII trong logs/traces |
| **Đối tác bên ngoài** | Xem một tập dữ liệu đã được phép công bố | Query trực tiếp dữ liệu production nội bộ |
| **Automation service account** | Import/provision dashboard được cho phép | Có quyền Admin toàn hệ thống nếu không cần |

Không cấp quyền dựa vào chức danh tự khai. Phạm vi phải được owner/dữ liệu owner phê duyệt và ánh xạ sang cơ chế kỹ thuật tương ứng.

### 4.2. Ma trận yêu cầu

Một ma trận dễ kiểm thử cần bốn chiều:

- **Danh tính/role:** user hoặc test persona có group membership cụ thể;
- **Tài nguyên:** dashboard UID, folder, datasource UID, service/tenant;
- **Hành động:** view, query, Explore, edit, share, export, inspect, admin;
- **Kết quả mong đợi:** Allow hoặc Deny, với lý do và ticket phê duyệt.

Ví dụ:

| Persona | Tài nguyên | Hành động | Kỳ vọng |
|---|---|---|---|
| Checkout Viewer | Folder Checkout/Production | Open dashboard | **Allow** |
| Checkout Viewer | Prometheus Checkout | Query panel SLI | **Allow** |
| Checkout Viewer | Loki Checkout | Open logs from link | **Allow**, dữ liệu đúng tenant |
| Checkout Viewer | Tempo Checkout | Open trace by trace ID | **Allow**, trace thuộc scope |
| Checkout Viewer | Dashboard Checkout | Save persistent edit | **Deny** |
| Checkout Viewer | Folder Payments Restricted | Open | **Deny** |
| Checkout Viewer | Loki tenant khác | Query/cross-link | **Deny** |
| Checkout Editor | Dashboard team Checkout | Save edit (staging test) | **Allow** |
| Checkout Editor | Data source credentials | Modify | **Deny** |

**Lưu ý:** Không phải Grafana nào cũng tự cung cấp cơ chế chặn theo service/tenant. Hàng “Deny tenant khác” chỉ có ý nghĩa nếu **backend/datasource separation** được thiết kế và thực thi. Nếu hệ thống không thể đáp ứng, yêu cầu phải được báo lại là **chưa đạt**, không đánh dấu PASS bằng cách ẩn lựa chọn trong dashboard.

### 4.3. Ma trận khả năng và rủi ro

```mermaid
flowchart LR
    A[Yêu cầu chia sẻ]
    B[Người nhận / danh tính]
    C[Dashboard + folder]
    D[Datasources + tenant]
    E[Hành động và links]
    F[Positive tests]
    G[Negative tests]
    H[Evidence + owner xác nhận]
    A --> B --> C --> D --> E
    E --> F --> H
    E --> G --> H
```

### 4.4. Phân biệt đối tượng “người nhận link” và “người có quyền”

Một link có thể được chuyển tiếp. **Có URL chưa đủ để truy cập** nếu Grafana yêu cầu xác thực và kiểm tra quyền. Nhưng có các cơ chế chia sẻ đặc biệt (public/external sharing, snapshots, embedding) có mô hình bảo mật khác; kiểm tra loại chia sẻ trước khi gửi.

Đừng coi “chỉ gửi URL trong nhóm chat riêng” là một lớp bảo vệ dữ liệu độc lập.

## 5. Cách kiểm thử bằng đúng vai trò

### 5.1. Xác định danh tính đại diện đáng tin cậy

Thứ tự phương pháp khuyến nghị:

1. **Người nhận thật** đăng nhập bằng danh tính của họ, thực hiện test cases và gửi kết quả đã loại bỏ dữ liệu nhạy cảm.
2. **Test account** có role, team membership, org, SSO claims, datasource scope và trạng thái session **tương đương** người nhận, được quản lý theo chính sách.
3. Nếu có công cụ kiểm tra effective permissions/RBAC trong phiên bản đang dùng, dùng nó **bổ sung** để đối chiếu grants, nhưng không thay hoàn toàn thử luồng UI/backend.

Không dùng Admin, tài khoản của người tạo dashboard hoặc service account provisioning làm đại diện cho Viewer. Không giả định browser incognito tự biến Admin thành Viewer: cần **đăng nhập bằng identity khác thật sự**.

### 5.2. Cách tránh nhầm session khi kiểm thử

1. Đảm bảo rõ đang ở đúng Grafana organization/workspace/instance.
2. Đăng xuất tài khoản Admin khỏi môi trường kiểm thử hoặc dùng phiên/browser profile tách biệt đã được phê duyệt.
3. Đăng nhập bằng người nhận/test identity tương đương.
4. Ghi nhận role và các team memberships từ nguồn có thẩm quyền.
5. Kiểm tra session/SSO group sync đã có hiệu lực.
6. Mở URL đích từ một tab mới, không tái sử dụng phiên Admin còn đăng nhập.
7. Kiểm tra kết quả Allow/Deny và phạm vi dữ liệu.
8. Thoát phiên kiểm thử và không lưu credentials trong screenshot/ticket.

Nếu tổ chức không cho phép dùng test identity hoặc không có quyền chứng thực vai trò, **không giả lập bằng cách đổi tên tài khoản**. Yêu cầu recipient thực hiện thử hoặc nhờ người quản trị cung cấp evidence phù hợp.

### 5.3. Positive test là gì?

Positive test chứng minh một hành động **được phép** thật sự dùng được:

- Mở dashboard theo UID/URL;
- Panel Prometheus có dữ liệu đúng service/time range;
- Variables service/environment được phép lọc;
- Link tới Loki được mở và trả logs theo scope được phê duyệt;
- Link tới Tempo theo trace ID được mở và cho xem span details được phép;
- Runbook và các tham chiếu quan trọng truy cập được.

Không chỉ chụp trang dashboard trống với tiêu đề đúng rồi ghi PASS. “Trang render” khác “panel query trả dữ liệu đúng”.

### 5.4. Negative test là gì?

Negative test chứng minh hành động **ngoài quyền** bị chặn ở lớp phù hợp:

- Viewer không thể lưu sửa dashboard gốc;
- Không thể mở folder/datasource restricted;
- Không thể truy vấn tenant hoặc môi trường ngoài phạm vi cho phép;
- Không thể sửa datasource credentials, roles hoặc alert rules nếu không được cấp;
- Không thể vượt giới hạn chỉ bằng sửa URL variable, query hoặc đổi dashboard;
- Link chia sẻ không tự mở dữ liệu khi chuyển cho tài khoản không được cấp quyền.

Chỉ chạy negative tests **trong phạm vi đã được cho phép**, với account test và dữ liệu thử nếu cần; không thử đoán/duyệt IDs, tenants hoặc secrets của đối tượng ngoài phạm vi. Khi cần xác minh khả năng cách ly nhạy cảm, phối hợp owner/security để có **test tenant/dataset** kiểm soát trước.

### 5.5. Điều kiện PASS cho một người nhận

Một lần xác minh đạt khi:

1. Test identity tương đương role/SSO groups và org thực của recipient;
2. Tất cả chức năng trong yêu cầu **Allow** hoạt động với **dữ liệu và ngữ cảnh đúng**;
3. Các chức năng **Deny** được chặn theo thiết kế ở đúng lớp;
4. Các dữ liệu nhạy cảm không bị hiển thị ngoài quyền;
5. Không có link thiết yếu nào hỏng;
6. Owner hoặc approver xác nhận phạm vi cấp quyền;
7. Evidence ghi ngày, phiên bản/chính sách và giới hạn thử nghiệm.

Chỉ một trong hai loại test đạt **chưa đủ**: một tài khoản không làm được gì cũng có thể vượt tất cả negative tests, nhưng chưa được chia sẻ thành công.

## 6. Kiểm tra quyền mở dashboard và folder

### 6.1. Xác nhận đúng dashboard đích

Trước khi thử, ghi:

- Grafana instance và organization/workspace;
- Folder chứa dashboard, nếu có;
- Dashboard UID và title thực tế;
- Môi trường và tenant dữ liệu dự định;
- Người nhận/test persona, team, role và phạm vi đã được duyệt;
- URL hoặc link đích từ tài liệu chia sẻ;
- Có provisioning hoặc dashboard version đang thay đổi hay không.

Ví dụ URL minh họa:

```text
https://grafana.example.com/d/checkout-sli-prod/checkout-health?from=now-1h&to=now
```

Trong dashboard URL, UID là định danh cần kiểm tra; phần slug để dễ đọc có thể thay đổi theo title. Domain `grafana.example.com` là ví dụ, không phải endpoint của hệ thống thực.

### 6.2. Từng bước kiểm thử Viewer

1. Đăng nhập bằng Viewer được phê duyệt.
2. Mở URL trực tiếp, không chỉ tìm từ dashboard list.
3. Xác nhận title/UID/phạm vi đúng và không chuyển sang organization khác.
4. Kiểm tra tất cả panels quan trọng có thể query và render.
5. Đổi time range trong phạm vi cho phép.
6. Chuyển variables được phép, nếu dashboard có.
7. Mở panel menu/Inspect/Explore nếu use case yêu cầu và role hỗ trợ.
8. Xác nhận người dùng **không được lưu thay đổi vĩnh viễn** vào dashboard nếu chỉ có quyền Viewer.
9. Thử mở dashboard/folder restricted đã được chuẩn bị để negative test.
10. Ghi kết quả cùng ngày giờ và bằng chứng đã che dữ liệu nhạy cảm.

Nếu không tìm thấy dashboard trong Search nhưng mở được link trực tiếp, kiểm tra folder/search/navigation/permissions tương ứng. Ngược lại, thấy tên dashboard trong danh sách chưa chứng minh tất cả panels tải được dữ liệu.

### 6.3. Folder inheritance và quyền ở dashboard

Folder và dashboard có thể có grants riêng; cách inheritance, overrides hoặc RBAC thay đổi theo bản và cấu hình. Không suy rằng “folder cấp Viewer thì tất cả dashboard/children hoàn toàn giống nhau” nếu hệ thống có các quyền/grants chi tiết hoặc cấu hình khác.

Kiểm tra **effective access** thực tế:

- User có thấy folder trong navigation không?
- Có mở dashboard cụ thể được không?
- Có dashboard nào trong cùng folder chứa data vượt phạm vi không?
- Có URL trực tiếp tới tài nguyên không có trong menu nhưng vẫn truy cập được không?
- Có trường hợp direct link bị chặn trong khi người dùng cần nó cho runbook không?

Không giải quyết lỗi bằng cách tăng cả tổ chức lên Admin. Sửa đúng grant folder/dashboard hoặc dùng phân vùng organization/data source phù hợp.

### 6.4. Kiểm tra đường link từ thông báo và runbook

Một link được gửi qua chat, email, incident ticket hay alert có thể chứa variables/time range đã được truyền vào URL. Thử **đúng link sẽ gửi**, không chỉ mở dashboard từ trang chủ. Kiểm tra có giữ context và không lộ thông tin nhạy cảm trong URL/logs trình duyệt.

### 6.5. Khi kết quả là 404 hoặc Not found

Một số cấu hình có thể trả Not found khi resource không tồn tại **hoặc** khi người dùng không được phép nhìn thấy nó. Vì vậy:

1. Xác nhận URL/UID đúng từ nguồn tin cậy;
2. Xác nhận org và folder;
3. Kiểm tra account thực;
4. Đối chiếu quyền qua owner/admin có thẩm quyền;
5. Ghi “không truy cập” nhưng **không suy chắc resource đã bị xóa**.

## 7. Kiểm tra từng panel và truy vấn datasource

### 7.1. Dashboard load không có nghĩa tất cả query thành công

Grafana có thể dựng layout trước khi query hoàn tất. Người xem nhìn thấy titles nhưng một số panels lỗi datasource, thiếu permission hoặc không có data. Lập kiểm tra cho từng panel quan trọng:

| Panel | Source | Điều người nhận phải đọc | Kỳ vọng |
|---|---|---|---|
| HTTP 5xx ratio | Prometheus | % yêu cầu lỗi theo service | Data hợp lệ, đúng tenant và đơn vị |
| p95 latency | Prometheus | Phân vị 95, ms/giây rõ | Không nhầm seconds với ms |
| Logs timeout | Loki | Dòng log được cho phép | Không lộ stream khác/PII |
| Trace details | Tempo | Một trace/span cụ thể | Mở được theo trace ID nếu được cấp |
| Correlation/Data link | Nguồn đích tương ứng | Drilldown giữ time/service | Không 403/No data do context sai |

Không dùng cùng một dấu PASS cho cả dashboard nếu panel Loki/Tempo chưa được mở và kiểm tra.

### 7.2. Phân biệt hai loại hạn chế

Một người có quyền đọc **dashboard JSON** có thể không có quyền **query datasource**. Ngược lại, một người không được cấp folder cụ thể nhưng vẫn có quyền query datasource trong Explore ở một cấu hình khác. Đây là hai bề mặt phải test độc lập.

Các cơ chế **data source permissions** hoặc RBAC chi tiết không giống nhau giữa các editions/versions. Khi không có khả năng hạn chế datasource theo vai trò tại Grafana, phải thiết kế **separate organization/credentials/backend tenant** theo yêu cầu bảo mật và xác minh cách ly ở đó.

### 7.3. Hành vi “No data”

Panel No data có thể do:

- Query hợp lệ nhưng không có traffic trong time range;
- Metric/label đã đổi;
- Variable chọn sai service/environment;
- Traces/logs nằm ngoài retention hoặc sampling;
- Datasource trả kết quả rỗng theo phạm vi tenant;
- Quyền/backend trả lỗi mà UI không giải thích rõ;
- Ingestion chậm, time skew hoặc error mask.

**Không kết luận “No data = bị từ chối quyền”**. Đọc thông báo lỗi/Query inspector khi được phép; đối chiếu bằng test dataset có dữ liệu đã biết trong phạm vi được phê duyệt.

### 7.4. Đọc được visualization và đọc được query text

Nếu vai trò có quyền dùng Query Inspector, Edit query hoặc Explore, người nhận có thể thấy metric names, labels, selector, giá trị field và cấu trúc dữ liệu. Nếu đây là nội dung nhạy cảm, **chỉ ẩn query editor khỏi một dashboard** không đủ bảo vệ nếu datasource vẫn có thể query theo cách khác.

Không ghi raw queries chứa credentials, endpoints nội bộ nhạy cảm, customer IDs hoặc token trong ticket kiểm thử. Chỉ lưu phần cần thiết sau khi redaction.

### 7.5. Kiểm tra unit, semantics và population

Một panel có data nhưng trả lời sai câu hỏi vẫn không đạt kiểm thử sử dụng:

- `rate(http_requests_total[5m])` là requests/s, không phải tổng requests;
- Tỷ lệ lỗi cần tử số/mẫu số cùng population;
- `histogram_quantile` p95 từ metric `_seconds_bucket` trả seconds trước khi đổi đơn vị;
- Đếm log errors không tương đương đếm HTTP requests lỗi;
- Một trace duration không phải p95 toàn service;
- All/Multi-value có thể gộp nhiều service, title không được ghi cứng checkout sai ngữ cảnh.

Ví dụ truy vấn HTTP 5xx tỷ lệ cho một service **giả định**:

```promql
100 *
sum(rate(http_requests_total{
  service="checkout",
  environment="production",
  status_code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout",
  environment="production"
}[5m]))
```

Đây là phép tính phần trăm trên nguồn/labels giả định, không phải công thức áp dụng cho mọi hệ thống. Khi mẫu số bằng 0 hoặc query bị giới hạn, cần diễn giải No data đúng thay vì hiển thị 0% khỏe. Khi kiểm thử quyền, so data đã trả với **kỳ vọng được phê duyệt** và phạm vi backend, không chỉ so đồ thị có màu.

## 8. Variables và URL không phải rào chắn bảo mật

### 8.1. Variable là công cụ lọc trải nghiệm

Grafana dashboard variable như `service`, `environment`, `cluster` hay `namespace` giúp đổi query/filter. Nó **không phải ACL** trừ khi có một lớp backend thực thi quyền tương ứng. Không đủ để chỉ ẩn lựa chọn production khỏi dropdown.

Ví dụ query panel:

```promql
sum(rate(http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}[$__rate_interval]))
```

Nếu người nhận chọn All và datasource cho phép query mọi môi trường, expression có thể gộp nhiều môi trường. Việc dashboard mở mặc định production **không chặn** dữ liệu khác.

### 8.2. Thử Single, Multi-value, All

Thử với người nhận:

1. Chọn service được phép, ví dụ checkout;
2. Chọn environment được phép, ví dụ production;
3. Chọn nhiều services nếu UI cho phép;
4. Chọn All nếu có;
5. Đổi time range;
6. Kiểm tra query thực và kết quả sau interpolation;
7. Kiểm tra các giá trị ngoài scope **không thể lấy data**, nhờ lớp enforcement phù hợp;
8. Xác nhận No data/0 không che dấu vấn đề permission.

Nếu negative test có rủi ro cross-tenant, dùng test identity và test tenant được security phê duyệt, không thử trên dữ liệu không thuộc quyền.

### 8.3. Query URL có thể truyền biến

URL Grafana thường có dạng:

```text
https://grafana.example.com/d/checkout-sli-prod/checkout
  ?from=now-1h
  &to=now
  &var-service=checkout
  &var-environment=production
```

Đây là ví dụ tách dòng; URL thực phải ghép và encode đúng. Một người có thể đổi `var-environment=production` thành một giá trị khác. Nếu backend cho phép truy vấn nguồn rộng, query có thể trả data ngoài phạm vi mặc định. **Không dùng URL preset hoặc biến hidden để bảo vệ dữ liệu.**

### 8.4. Negative tests phải kiểm tra lớp dữ liệu

Để kiểm chứng một Viewer chỉ được xem checkout production:

- Mở dashboard với scope được phép phải có data;
- Chọn/tạo filter ngoài scope trên **test labels/tenant** phải không trả được dữ liệu nhạy cảm;
- Nếu tổ chức cho phép Explore, thử liệu query chung có phá được giới hạn scope không;
- Kiểm tra cùng cơ chế enforcement trên Loki và Tempo;
- Ghi rõ chặn ở Grafana permission, datasource identity hay backend tenant;
- Không coi “dropdown không có staging” là bằng chứng duy nhất.

Nếu hệ thống chưa có tenant/data isolation, đánh giá đây là **yêu cầu kiểm soát chưa đáp ứng**, chứ không ghi PASS.

### 8.5. Scope và cardinality không chỉ là bảo mật

Variable All cũng có thể gây queries nặng, quá nhiều time series và trễ dashboard; điều đó không thay đổi bản chất quyền. Có thể giảm series bằng recording rules/query limits để tối ưu, nhưng **giới hạn query cost không thay thế access control**.

## 9. Quyền trong Explore và các công cụ điều tra

### 9.1. Explore là bề mặt truy vấn độc lập

Một người có thể được cấp quyền xem dashboard nhưng **không được phép sử dụng một số action trong Explore**, tùy Grafana version/RBAC. Ngược lại, nếu người đó có quyền query datasource qua Explore, không nên cho rằng họ bị giới hạn chỉ với query đã viết sẵn trong dashboard.

Đối với đối tượng SRE cần điều tra sự cố, kiểm thử:

1. Có mở Explore/Drilldown được bằng role này không?
2. Có chọn đúng Prometheus/Loki/Tempo datasource không?
3. Có query được **dataset đã duyệt** không?
4. Có drilldown từ panel sang Explore và giữ variables/time range không?
5. Có xem logs và trace details mà không vượt tenant/PII scope không?
6. Nếu không có quyền Explore, liệu dashboard vẫn đáp ứng nghiệp vụ chỉ đọc không?

### 9.2. Những hành động liên quan cần phân biệt

| Hành động | Câu hỏi khi test |
|---|---|
| View dashboard | Có mở trang và xem các panels quan trọng không? |
| Change time range / variables | Có lọc dữ liệu trong phạm vi hợp lệ không? |
| Query data source | Có đọc nguồn được cấp, không đọc nguồn ngoài scope không? |
| Open Explore | Có quyền truy vấn theo cách tương ứng không? |
| Panel Inspect | Có xem raw data/query khi được cho phép không? |
| Download/export data | Có tải dữ liệu nhạy cảm ra ngoài được không? |
| Share dashboard | Có tạo/gửi kiểu liên kết được phép không? |
| Edit/save dashboard | Có ghi đè dashboard khi chỉ cần xem không? |
| Modify datasource / credential | Có bị chặn với non-admin role không? |
| Modify alert rules | Có bị chặn nếu role không có quyền không? |

Không dùng một bảng chung “Viewer = tất cả Deny” nếu chưa kiểm tra edition và effective role grants. Ghi kỳ vọng theo chính sách tổ chức, sau đó thử quyền thực.

### 9.3. Các kết quả trong Inspect/Download cần được xem là dữ liệu

Nếu một panel được cung cấp dữ liệu ở dạng tổng hợp an toàn cho người nhận nhưng raw data frames chứa trường nhạy cảm, chỉ ẩn cột/field bằng visualization transformations hoặc table styling có thể không đủ. Hãy kiểm soát **data returned** từ query/backend, datasource permissions và quyền thao tác Inspect/Export theo cấu hình hỗ trợ.

Đặc biệt, không đưa tokens, secrets, customer identifiers hoặc raw log payloads nhạy cảm vào export như “bằng chứng test”.

### 9.4. Test Viewer phải có tính hai chiều

Nếu on-call được yêu cầu điều tra bằng logs/traces, việc cấp quá ít quyền khiến công việc không khả thi. Nếu chỉ cần xem SLI, việc cấp khả năng query mọi datasource có thể quá rộng. **Least privilege** nghĩa là đủ quyền thực hiện việc đã phê duyệt, không phải “cấp ít nhất đến mức không dùng được”.

## 10. Kiểm tra liên kết Prometheus → Loki → Tempo

### 10.1. Một quyền folder không bảo đảm các liên kết sâu

Ví dụ:

```mermaid
flowchart LR
    A[Grafana dashboard<br/>Checkout 5xx từ Prometheus]
    B[Loki Explore<br/>Logs Checkout]
    C[Tempo Explore<br/>Trace theo trace_id]
    D[Runbook / incident docs]
    A -->|Data link| B
    B -->|Derived field / trace link| C
    C -->|Hướng điều tra| D
```

Mỗi mũi tên là **một bài kiểm thử quyền và ngữ cảnh riêng**. SRE có thể mở dashboard/panel Prometheus nhưng thiếu quyền Loki hoặc Tempo, hoặc link mang sai source UID/tenant.

### 10.2. Chuẩn bị bộ dữ liệu test an toàn

Chọn một service có instrumentation đã xác minh và một time range chứa mẫu dữ liệu test được phép:

- Prometheus: HTTP 5xx hoặc request rate;
- Loki: log entry hợp lệ với service/environment;
- Tempo: trace ID có thật thuộc phạm vi được phép;
- Data links đã được cấu hình trỏ đúng datasource;
- Người nhận/test identity được cấp quyền tương ứng.

Không lấy trace ID hoặc customer ID từ tenant ngoài phạm vi để “thử xem có mở được không”. Nếu cần negative test, tạo dữ liệu test trong tenant cô lập.

### 10.3. Chuỗi thao tác

1. Người nhận mở dashboard Checkout bằng role thực.
2. Xác minh panel 5xx tải dữ liệu đúng service/environment.
3. Từ một điểm hoặc panel, chọn link **“Mở logs Checkout liên quan”**.
4. Xác nhận Loki datasource/tenant, label selectors, time range và log content đúng.
5. Chọn log có `trace_id` đã được xác minh.
6. Chọn link **“Mở trace của request này”**.
7. Xác nhận Tempo datasource/tenant, trace ID, span tree và thời điểm.
8. Nếu cần, quay lại dashboard/Explore để điều tra tiếp.
9. Ghi PASS/FAIL cho **từng bước** và nguyên nhân.

### 10.4. Lỗi do mapping không phải lỗi quyền

| Triệu chứng | Có thể do quyền | Có thể do cấu hình/dữ liệu |
|---|---|---|
| Dashboard mở nhưng Loki link không chạy | Không được query Loki | Data link URL hoặc datasource UID sai |
| Loki mở nhưng không có logs | Tenant bị giới hạn | Time range, labels, retention hoặc logs chưa ingest |
| Trace link 404/Not found | Không có quyền vào trace/tenant | Trace ID sai, expired retention hoặc sampling |
| Logs có trace ID nhưng trace không xuất hiện | Backend scope không cho phép | Tempo không nhận trace, ID format/time skew |
| Panel Prometheus No data | Permission/datasource scope | Counter/metric đổi nhãn, không traffic |
| Link mất filters | Có thể không đủ quyền set source | URL interpolation, encoding hoặc mapping không đúng |

Thử bằng Admin có thể giúp so sánh triệu chứng, **nhưng không làm bằng chứng cấp quyền** cho Viewer. Việc admin xem được còn cần đối chiếu service/time/tenant để tránh xác nhận nhầm nguồn.

### 10.5. Span-level correlations và nguồn khác

Nếu có Pyroscope/Trace to profiles, Cloud provider logs hoặc dashboard dependency khác, bổ sung các links đó vào test plan. Không mặc định span có link profile nếu chưa instrument bridge phù hợp. Mỗi nguồn đích có **một quyết định cấp quyền độc lập**.

### 10.6. Kiểm tra links theo đúng vai trò cuối cùng

Một data link hữu dụng trong ca trực phải:

- Có nhãn hành động rõ;
- Dẫn tới đúng hệ thống/tenant;
- Giữ thời gian và service context khi cần;
- Không để lộ URL query chứa secrets;
- Được mở bằng quyền người nhận, không chỉ bằng người tạo;
- Có hướng dẫn fallback khi source tạm thời không hoạt động.

## 11. Các hình thức chia sẻ không có cùng mô hình quyền

### 11.1. Đừng gom mọi đường chia sẻ thành “gửi một URL”

Grafana có các khả năng chia sẻ khác nhau theo phiên bản, edition và cấu hình. Phân biệt:

| Phương thức | Người nhận thấy gì | Cơ chế quyền cần xác minh | Rủi ro đặc biệt |
|---|---|---|---|
| **Dashboard link thông thường** | Dashboard sống trong Grafana | Đăng nhập + quyền dashboard/folder + datasource/backend | Chuyển link cho người không có quyền |
| **Panel link / direct panel view** | Một panel cụ thể hoặc dashboard tập trung vào panel | Các quyền tương ứng với nguồn gốc | Thử panel đơn lẻ không thay test datasource |
| **Explore link** | Truy vấn trong Explore/Drilldown | Quyền Explore và query datasource | Quyền query có thể rộng hơn panel |
| **Snapshot** | Kết quả/ảnh tĩnh hoặc dữ liệu đã được đóng gói theo loại snapshot | Quyền/URL/khả năng truy cập của snapshot; không mặc nhiên giống live | Có thể tách khỏi auth nguồn và chứa dữ liệu nhạy cảm |
| **Public/external sharing** | Bản xem hoặc trang chia sẻ theo cấu hình hỗ trợ | Quyền tạo/bật share, link/token/expiration và chính sách | Người ngoài có thể xem mà không thuộc org |
| **Embed/iframe** | Dashboard nằm trong ứng dụng khác | Auth, cookies, headers, CSP và backend permissions | Lộ data qua embedding/cookie/session |
| **Export PDF/PNG/CSV/JSON** | Tài liệu hoặc dữ liệu xuất khỏi Grafana | Quyền export, nơi nhận/lưu, chính sách dữ liệu | Không thể thu hồi bản sao như quyền truy cập live |
| **Playlist/kiosk** | Các dashboards trình chiếu liên tục | Tài khoản/máy kiosk và quyền nguồn | Màn hình công cộng, session dài, data cũ |

**Không phải mọi tính năng đều có trong mọi Grafana version/edition.** Tên menu, thời hạn link, xác thực, cách snapshot chứa dữ liệu và cơ chế public/external sharing cần kiểm tra trên instance thật. Không suy rằng URL có cùng policy chỉ vì được tạo từ nút Share.

### 11.2. Dashboard link có đăng nhập

Với link thông thường, test:

1. Người nhận không đăng nhập: được chuyển tới SSO/login hoặc có hành vi theo policy?
2. Sau đăng nhập đúng org: mở dashboard?
3. Panel query: datasource/backend trả đúng scope?
4. Chuyển link sang người không được cấp quyền: phải bị từ chối?
5. Đổi time range/variable: có vượt scope dữ liệu?
6. Links con: Loki/Tempo/Runbook hoạt động đúng?

Nếu kết quả là “được xem bởi mọi người có link” dù policy yêu cầu đăng nhập, cần xem xét **anonymous/public/external sharing** đã bật hay URL thực chất là snapshot.

### 11.3. Snapshot không phải dashboard live

Một số kiểu snapshot giữ nội dung đã được chụp hoặc dữ liệu cần render, không cần nguồn data live ở thời điểm người nhận mở. Do đó:

- Viewer không có quyền Prometheus **có thể vẫn nhìn thấy thông tin đã đưa vào snapshot** tùy cơ chế;
- Snapshot có thể tồn tại sau khi quyền Grafana live bị thu hồi;
- Link snapshot có thể được chuyển tiếp ngoài phạm vi dự kiến;
- Không dùng snapshot để chia sẻ log/trace chứa PII/tokens;
- Snapshot không thay thế dashboard realtime, không phản ánh refresh/freshness.

Chỉ xuất bản snapshot khi owner dữ liệu đã phê duyệt nội dung và cách lưu, chia sẻ, xóa/thu hồi theo policy. Đọc kỹ chế độ local/external snapshot và thời hạn lưu ở phiên bản đang dùng.

### 11.4. Public/external link không phải Viewer trong org

Một số chế độ public/external sharing có thể cho người nhận truy cập một tập thông tin **không cần đăng nhập Grafana như Viewer thông thường**, hoặc dựa vào token/URL và tùy chọn giới hạn. Cần kiểm tra:

- Ai có quyền tạo/bật loại link này?
- Link công khai hay cần token/secret? Có expiration/revoke không?
- Query có cố định hay người ngoài có thể đổi time range/filters?
- Dữ liệu được trả từ backend nào và giới hạn ra sao?
- Có hiển thị variables, data links hoặc drilldowns ngoài dự kiến?
- Có thể tải/export hoặc crawl/index nội dung không?
- Quy trình thu hồi khi link bị phát tán?

Nếu không có nhu cầu external sharing rõ ràng, ưu tiên **authenticated dashboard link + least-privilege recipient role**. Không bật public link chỉ để giải quyết lỗi 403 của một Viewer: làm vậy có thể thay đổi mô hình bảo mật nghiêm trọng.

### 11.5. Embed có thêm bối cảnh xác thực trình duyệt

Dashboard nhúng trong portal/iframe có thể bị ảnh hưởng bởi cookie SameSite, CSP, reverse proxy, SSO redirect hoặc headers. “Embed không tải” không tự chứng minh thiếu quyền dashboard. Khi có embedding:

1. Test link dashboard trực tiếp với cùng danh tính;
2. Test trong ứng dụng nhúng theo flow thật;
3. Kiểm tra network/auth/session/CSP errors bằng công cụ đã được phê duyệt;
4. Không tắt authentication hoặc làm rộng CORS/CSP tùy tiện;
5. Chỉ triển khai cách nhúng đáp ứng security policy.

### 11.6. Export là việc sao chép dữ liệu

Một người không được sửa dashboard có thể vẫn được phép **export** ở một số cấu hình, và dữ liệu sau khi tải về không còn chịu quyền truy cập live của Grafana. Đánh giá quyền export/reporting, nơi lưu và cách chia sẻ, nhất là với raw logs, traces, labels hoặc datasource query.

## 12. Phân quyền dữ liệu thực sự: tổ chức, datasource và backend

### 12.1. Phân quyền ở folder không phải lọc dữ liệu theo tenant

Giả sử dashboard chỉ có panel:

```promql
sum(rate(http_requests_total{service="checkout",environment="production"}[5m]))
```

Nếu datasource dùng credential đủ rộng và Viewer có thể query nguồn đó bằng Explore hoặc dashboard khác, **bộ lọc service/environment trong một query không bắt buộc người đó chỉ thấy checkout production**. Ranh giới bảo mật phải được thiết kế ở **organization/datasource identity/backend tenant/authorization**, không chỉ ở panel query.

### 12.2. Organization và workspace

Một số triển khai dùng nhiều Grafana organizations hoặc workspaces/instances để tách nhóm dữ liệu. Trong từng mô hình, cần kiểm tra:

- Người nhận thuộc org/workspace nào;
- Có thể chuyển org/workspace không;
- Datasources được cấu hình trong từng org có truy vấn cùng backend/tenant không;
- Những người có org Admin có bị hiểu nhầm là hệ thống admin toàn bộ không;
- Hành vi SSO group/team sync có cấp thêm org ngoài kế hoạch không.

Tách organization ở Grafana không tự bảo đảm backend tách tenant nếu tất cả datasources dùng cùng credential có quyền rộng. Cần review end-to-end.

### 12.3. Data source permissions và RBAC theo khả năng triển khai

Grafana có các cơ chế phân quyền datasource/RBAC chi tiết hơn basic roles trong những phiên bản/edition phù hợp. Tuy nhiên:

- Không giả định OSS và Enterprise/Cloud có cùng bộ quyền/chức năng.
- Không giả định tất cả plugins/datasources xử lý permission theo một cách.
- Không coi “ẩn datasource trong danh sách” là kiểm soát dữ liệu backend.
- Không thay đổi global datasource permissions chỉ để sửa một dashboard mà chưa đánh giá tác động tới các dashboards khác.
- Kiểm thử bằng role thực và source được phép, không dùng quyền Admin làm proxy.

Nếu cần giới hạn theo label/tenant, dùng cơ chế được backend hoặc sản phẩm hỗ trợ và kiểm thử. Không tự dựng “deny” bằng cách sửa query dễ bị thay ở client.

### 12.4. Loki và Tempo multi-tenancy

Trong môi trường multi-tenant, Loki/Tempo có thể sử dụng tenant IDs và xác thực/ủy quyền ở phía gateway/backend. Những gì người dùng được phép đọc phụ thuộc vào:

- Identity Grafana dùng tới datasource;
- Credentials/proxy/gateway và mapping user→tenant;
- Backend authorization theo tenant;
- Policy nhóm/namespace cho từng service.

Nếu Grafana datasource dùng **một credential chung** để đọc nhiều tenant, quyền Viewer trên một dashboard không đảm bảo người đó chỉ có dữ liệu một tenant. Cần thiết kế credential/tenant isolation thực, không chỉ filter trong LogQL/TraceQL.

### 12.5. Prometheus và dịch vụ tương thích

Prometheus không có một mô hình multi-tenant/row-level authorization giống nhau cho mọi backend tương thích. Remote backend, gateway hoặc deployment có thể dùng nhiều loại auth/tenant/label policy khác nhau. Vì vậy:

1. Xác định endpoint thực và cách auth;
2. Xác định tập series/labels nào credential được phép đọc;
3. Kiểm tra quyền ở backend/gateway nếu cần cách ly service/tenant;
4. Không tin vào dashboard variable làm hàng rào;
5. Thử bằng test dataset ngoài scope được kiểm soát để xác nhận deny.

### 12.6. Data links tới nguồn khác có thể thay security domain

Một link từ Grafana sang runbook, incident management, ticket, external APM hay portal khác có thể chuyển người nhận sang hệ thống **có auth khác**. Khi test, kiểm tra người nhận có quyền ở đích và link có lộ thông tin trong query string/referrer không.

### 12.7. Ma trận trust boundaries

| Ranh giới | Điều cần được thực thi | Cách kiểm thử |
|---|---|---|
| User → Grafana | Đăng nhập, session, org membership | Người nhận/test identity |
| User → Folder/Dashboard | View/Edit grants | Positive/negative theo UID/folder |
| User → Datasource query | Query permission và nguồn được cấp | Explore/panel query với role thực |
| Datasource → Prometheus | Credential/gateway/query authorization | Dataset test trong/ngoài scope |
| Datasource → Loki/Tempo | Tenant mapping, read scope | Logs/traces theo test tenant |
| Grafana → external link | Auth/chia sẻ đích | Mở link từ viewer role |
| Export/Snapshot → Recipient | Phạm vi công bố và retention | Chính sách nội dung & thu hồi |

**Nếu hệ thống chưa kiểm soát được một ranh giới cần thiết**, không được ghi “PASS” chỉ vì kết quả mẫu được lọc đúng.

## 13. Diễn giải mã lỗi và triệu chứng đúng nguyên nhân

### 13.1. Bảng chẩn đoán

| Triệu chứng | Giả thuyết quyền/xác thực | Giả thuyết khác | Bước kiểm tra an toàn |
|---|---|---|---|
| Chuyển tới login | Chưa có session, SSO policy | Login redirect/cookie lỗi | Đăng nhập đúng org/session |
| HTTP **401** | Thiếu hoặc hết hiệu lực authentication | Gateway/proxy auth | Kiểm tra session và nguồn phản hồi |
| HTTP **403** | Có identity nhưng action/resource không được phép | Gateway/backend policy riêng | Ghi tài nguyên/action, hỏi owner |
| **404 / Not found** | Có thể che giấu unauthorized resource | UID sai, dashboard đã xóa | Xác minh UID và org qua owner |
| Dashboard mở nhưng panel lỗi | Data source permission | Query invalid, datasource down | Panel error, Query inspector nếu được phép |
| Panel **No data** | Tenant/scope hạn chế | Time range, labels, retention, no traffic | Test data có kỳ vọng |
| Logs mở nhưng rỗng | Loki tenant/scope | Log pipeline/selector/time range | Kiểm tra nguồn và labels |
| Trace không tìm được | Tempo tenant/scope | Trace ID sai/retention/sampling | Test trace hợp lệ trong scope |
| Không lưu được dashboard | Không có quyền edit/save | Dashboard provisioned/readonly | Kiểm tra permission và provisioning |
| Không thấy Explore | RBAC/feature restriction | Menu/UI/edition version khác | So effective grants và flow |
| External share không hoạt động | Không có quyền tạo/xem link | Feature không bật/expired | Check loại link và policy |
| Dashboard nhúng không tải | Session/cookie/auth | CSP/iframe/reverse proxy | So direct URL với embedded flow |

Không coi mã HTTP đơn lẻ là kết luận; nhiều tầng (browser, Grafana, reverse proxy, plugin, gateway, backend) có thể trả lỗi tương tự.

### 13.2. Một quy trình điều tra không làm rộng quyền ngay

```mermaid
flowchart TD
    A[Người nhận báo không mở được]
    B{Đã đăng nhập đúng identity/org?}
    C[Xử lý login/SSO/session]
    D{Mở được dashboard/folder?}
    E[Xem UID, folder grants, RBAC]
    F{Panel query thành công?}
    G[Xem datasource/tenant/query lỗi]
    H{Logs/traces data links hoạt động?}
    I[Kiểm tra link URL, source UID, quyền đích]
    J[Test negative scope và ghi evidence]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Không| E
    D -->|Có| F
    F -->|Không| G
    F -->|Có| H
    H -->|Không| I
    H -->|Có| J
```

Chỉ tăng quyền ở **đúng lớp còn thiếu** sau khi owner phê duyệt. Không sửa lỗi Viewer bằng cách đổi org role sang Admin hoặc bật anonymous access.

### 13.3. Đối chiếu hai vai trò có kiểm soát

Nếu Admin thấy data còn Viewer không:

1. Xác nhận hai bên đang cùng Grafana instance/org;
2. So time range, variable, datasource UIDs và tenant;
3. Xem lỗi cụ thể của Viewer, không chỉ ảnh chụp trống;
4. Kiểm tra RBAC/folder/datasource grants;
5. Kiểm tra backend/gateway có user-specific auth không;
6. Nếu là query mismatch, sửa filter/telemetry thay vì permissions;
7. Re-test bằng Viewer sau sửa và thử một negative case.

Kết quả “Admin thấy / Viewer không” **gợi ý** khả năng quyền, không chứng minh toàn bộ lỗi nằm ở RBAC.

## 14. Thiết kế bộ kiểm thử có thể lặp lại

### 14.1. Mỗi test case cần có sáu trường

1. **Persona:** role, org, team, SSO claims hoặc test identity tương đương;
2. **Resource:** folder/dashboard UID, datasource UID, tenant/test dataset;
3. **Action:** open, query, edit, Explore, link, export, share;
4. **Expected:** Allow/Deny và phạm vi dữ liệu kỳ vọng;
5. **Observed:** thành công/thất bại, trạng thái UI/HTTP phù hợp;
6. **Evidence:** ngày giờ, phiên bản/policy, test data, người kiểm tra, ticket.

Đừng chỉ ghi “OK”; một số case cần lưu **danh sách resource/query test không chứa dữ liệu thật**, và bản chụp che thông tin nhạy cảm.

### 14.2. Ma trận test tối thiểu cho Viewer Checkout

| ID | Điều kiện | Hành động | Kỳ vọng | Mức ưu tiên |
|---|---|---|---|---|
| V01 | Viewer Checkout đúng org | Open Checkout dashboard | Allow | Critical |
| V02 | Viewer Checkout đúng org | Query 5xx/p95 Prometheus | Allow, đúng environment | Critical |
| V03 | Viewer Checkout đúng org | Open Loki data link | Allow, đúng service/tenant | Critical nếu ca trực cần logs |
| V04 | Viewer Checkout đúng org | Open Tempo trace | Allow, trace trong scope | Critical nếu ca trực cần traces |
| V05 | Viewer Checkout | Change time range/variables hợp lệ | Allow, dữ liệu đúng | High |
| V06 | Viewer Checkout | Open Explore nếu được yêu cầu | Allow trong scope | High nếu là nhiệm vụ |
| V07 | Viewer Checkout | Save dashboard edit | Deny | Critical |
| V08 | Viewer Checkout | Edit datasource credentials | Deny | Critical |
| V09 | Viewer Checkout | Open restricted folder khác | Deny | Critical |
| V10 | Viewer Checkout | Query test tenant ngoài phạm vi | Deny tại enforcement boundary | Critical |
| V11 | Người ngoài không được cấp | Mở authenticated link | Deny/login | Critical |
| V12 | Viewer Checkout | Open dashboard via alert/runbook link | Allow, đúng time/context | High |
| V13 | Viewer Checkout | Download/export nếu policy cấm | Deny | Tùy policy |
| V14 | Editor Checkout | Save một sửa đổi an toàn trên dashboard test | Allow trong folder team | High |
| V15 | Editor Checkout | Save vào folder không thuộc quyền | Deny | Critical |

**Kỳ vọng Allow/Deny là giả định chính sách trong bài tập**, không phải cam kết Grafana cung cấp deny per-tenant hoặc per-export với mọi phiên bản. Nếu sản phẩm chưa có enforcement cần thiết, ghi GAP và đề xuất kiến trúc thay vì coi việc ẩn nút UI là đạt.

### 14.3. Dùng test data đã được phê duyệt

Negative tests nên chạy với nguồn/vai trò thử nghiệm:

- Tenant `team-checkout-test` là phạm vi được cấp;
- Tenant `team-payment-test` là phạm vi ngoài quyền, do đội bảo mật chuẩn bị;
- Một metric/log/trace marker **không chứa dữ liệu thật** tại mỗi tenant;
- Bộ test có kết quả kỳ vọng rõ ràng;
- Không truy vấn tenant production của người khác.

Nếu không có test boundary an toàn, chỉ review cấu hình và ghi “not executed / cần kiểm chứng”, không thử bằng cách truy vấn dữ liệu nhạy cảm.

### 14.4. Ghi bằng chứng nhưng bảo vệ người kiểm thử

| Nên lưu | Không nên lưu |
|---|---|
| Role và các groups cần thiết (đã được phép công bố nội bộ) | Mật khẩu, access token, cookie, session ID |
| Dashboard UID/folder, datasource UID, tenant test | Credentials hoặc secret trong URL |
| Case ID, expected vs observed | Raw log chứa PII hoặc trace attribute nhạy cảm |
| Mã lỗi/message đã redacted | Ảnh chụp đầy đủ thông tin khách hàng |
| Thời gian, phiên bản, policy revision | Token từ network HAR không được xử lý |
| Tên người phê duyệt và ticket | Cơ chế nâng quyền/khóa bảo mật ngoài phạm vi |

Chỉ giữ bằng chứng cần thiết theo retention/classification của tổ chức. Nếu cần log/HAR để debug, yêu cầu xử lý/redaction theo chính sách bảo mật trước khi chia sẻ.

### 14.5. Tiêu chí nghiệm thu

Tối thiểu:

- Mọi **allow case thiết yếu** phải đạt;
- Mọi **deny case critical** phải được chứng minh tại lớp enforcement;
- Không có dữ liệu ngoài scope trong response/exports;
- Không có permission rộng ngoài mục đích;
- Không có link logs/traces thiết yếu nào hỏng;
- Owner dữ liệu và dashboard đã xác nhận;
- Các gap còn lại có ticket, owner và thời hạn giải quyết.

Với yêu cầu bảo mật có rủi ro cao, một negative case failed thường phải **chặn chia sẻ** cho đến khi khắc phục, không thể được bù bằng nhiều positive cases PASS.

## 15. Quy trình cấp, thay đổi và thu hồi quyền

### 15.1. Cấp quyền phải bắt đầu từ mục đích

Quy trình gợi ý:

1. Người đề nghị ghi **người nhận/nhóm, mục đích, tài nguyên và thời hạn**.
2. Dashboard owner xác nhận dashboard này đúng cho công việc đó.
3. Data owner xác nhận nguồn/tập dữ liệu được phép xem, nhất là logs/traces.
4. Người quản trị chọn **cơ chế grant nhỏ nhất có thể đáp ứng**: folder, dashboard, team, custom RBAC, datasource/backend tenant.
5. Thực hiện cấp quyền theo chính sách và source of truth đang sử dụng.
6. Test positive/negative với người nhận/test identity tương đương.
7. Ghi ticket, approver, policy revision, test evidence và ngày rà soát lại.
8. Gửi link chính xác kèm hướng dẫn thời gian/môi trường được phép xem.

Không bắt đầu bằng “hãy cho user này Editor/Admin để khỏi báo lỗi”. Việc nâng quyền rộng có thể giải quyết triệu chứng nhưng tạo ra rủi ro khác.

### 15.2. Quy trình thu hồi quyền quan trọng không kém

Khi người nhận chuyển team, kết thúc hợp đồng hoặc không còn nhiệm vụ:

1. Xác nhận danh tính và group membership cần thay đổi;
2. Thu hồi grant theo nguồn quản lý quyền có thẩm quyền (SSO/team/RBAC);
3. Xác minh session/token revocation/expiry theo khả năng hệ thống;
4. Kiểm thử negative case trên dashboard và datasource/tenant test;
5. Kiểm tra link snapshot/public/external và exports đã cấp riêng, nếu có;
6. Cập nhật owner/contact/audit record.

**Thu hồi quyền dashboard live không tự thu hồi dữ liệu đã export hoặc snapshot đã chia sẻ.** Đối với các bản sao đó, áp dụng quy trình quản lý/thu hồi riêng.

### 15.3. Quyền tạm thời cho xử lý sự cố

Một incident có thể cần nhóm hỗ trợ khác tạm đọc logs/traces. Nếu tổ chức có cơ chế time-bound access:

- Cấp theo lý do và incident ticket rõ;
- Chỉ trong tenant/source cần thiết;
- Có người phê duyệt và thời điểm hết hạn;
- Kiểm thử access trong thời gian được cấp;
- Thu hồi sau khi kết thúc, kiểm chứng lại;
- Không chụp/copy dữ liệu nhạy cảm ngoài chính sách.

Không biến “hỗ trợ sự cố hôm nay” thành quyền Admin dài hạn không ai kiểm tra.

### 15.4. Chia sẻ trong nhiều nhóm cần owner

Một folder có dashboard dùng chung giữa SRE và Developer có thể có nhiều stakeholders. Quyết định **ai được đọc/sửa** thuộc quy trình quản trị với dashboard/data owners. Người tạo panel không tự được quyền mở rộng quyền cho toàn tổ chức hoặc công khai dữ liệu.

## 16. Provisioning, RBAC-as-code và thay đổi phiên bản

### 16.1. UI hiện tại chưa chắc là source of truth

Trong hệ thống dùng provisioning, SSO group sync hoặc IaC, quyền có thể được cấp/thu hồi theo:

- Group trong identity provider;
- Grafana organization/team mapping;
- Folder/dashboard permissions;
- RBAC roles/grants trong cấu hình được hỗ trợ;
- Datasource credentials và tenant mapping;
- Dashboard JSON/provisioning;
- Gateway policy/backend authorization.

Thay đổi thủ công trong UI có thể không bền nếu lần deploy sau đồng bộ lại grants. Khi kiểm thử, ghi **revision của cấu hình quyền** và cách thức cập nhật, không chỉ chụp quyền hiển thị trong UI.

### 16.2. Kiểm tra quyền sau khi import hoặc clone

Nếu dashboard được sao chép sang folder khác:

1. Xác minh UID/title/folder đích;
2. Kiểm tra inheritance/permissions tại folder mới;
3. Xác minh datasource UIDs không trỏ nhầm production/staging;
4. Kiểm tra variables và links dùng UIDs hợp lệ;
5. Kiểm thử viewer/editor persona lại;
6. Thử negative access tới nguồn ngoài scope;
7. Kiểm tra export/public-share settings;
8. Chỉ bàn giao sau khi owner dữ liệu xác nhận.

Copy dashboard JSON không đảm bảo copy **đúng các permissions** và backend security context. Folder khác có thể làm effective rights khác.

### 16.3. Regression triggers

Sau mỗi thay đổi dưới đây, cần review lại bộ test tương ứng:

| Thay đổi | Rủi ro | Test lại |
|---|---|---|
| SSO/LDAP/SCIM group mapping | Người dùng có thêm/mất grants | Đăng nhập đúng identity, V01–V11 |
| RBAC role changes | Action/resource bị mở rộng hoặc thu hẹp | Allow/Deny actions |
| Folder reorganization | Dashboard inheritance/link thay đổi | Dashboard open, edit/save, deny folder |
| Datasource UID migration | Panels/links trỏ nhầm nguồn | Prometheus/Loki/Tempo data tests |
| Tenant/gateway credential change | Dữ liệu ngoài phạm vi hoặc No data | Backend scope negative tests |
| Grafana upgrade | Menu, permission semantics, plugin behavior đổi | UI, RBAC, sharing, exports |
| New dashboard variables | Chọn All vượt dự kiến | Single/Multi/All, URL filters |
| Public/external share enabled | Exposure thay đổi | Unauthenticated access policy |
| Library panel/links modified | Drilldown bị hỏng | Full correlation flow |
| Incident access granted | Quyền tạm có thể còn | Expiration/revocation tests |

### 16.4. Kiểm thử ở staging trước khi thay đổi production

Những negative tests nhạy cảm hoặc thử hành động edit/save nên dùng **staging/test org/test tenant**. Nếu chỉ có production, ưu tiên kiểm tra quyền read-only an toàn và cấu hình, phối hợp approver cho mọi thao tác có thể tác động hệ thống. Không tạo hoặc phá dữ liệu thật chỉ để hoàn thành checklist.

### 16.5. Tích hợp vào quy trình thay đổi

```mermaid
flowchart TD
    A[PR/Change: SSO, RBAC, dashboard, datasource]
    B[Owner + Data owner review]
    C[Áp dụng trong môi trường test]
    D[Chạy Allow/Deny test matrix]
    E{Tất cả critical cases PASS?}
    F[Chặn promote, tạo issue và sửa]
    G[Promote có phê duyệt]
    H[Smoke test bằng recipient role]
    I[Lưu evidence và lịch recheck]
    A --> B --> C --> D --> E
    E -->|Không| F --> C
    E -->|Có| G --> H --> I
```

Không bắt buộc mọi công ty phải có một hệ thống test tự động; điểm cốt lõi là **quyền hiệu lực được kiểm chứng sau khi policy hoặc dashboard thay đổi**.

## 17. Case study: ba nhóm người nhận dashboard Checkout

### 17.1. Bối cảnh giả định

Một tổ chức có:

- Dashboard `Checkout – Production Reliability` với HTTP request rate, 5xx ratio, p95;
- Prometheus `prom-checkout-prod`, Loki `loki-checkout-prod`, Tempo `tempo-checkout-prod`;
- Dashboard `Payments – Restricted` nằm trong folder riêng;
- Một nguồn test ngoài scope để kiểm chứng tenant isolation;
- SSO nhóm `checkout-oncall`, `checkout-dev`, `business-reporting`.

Các tên này là **giả định** phục vụ bài học, không phải các tài khoản hoặc nguồn dữ liệu thực.

Ba người nhận:

1. **Người trực SRE:** cần xem metrics, mở logs/traces Checkout để xử lý sự cố; không được sửa datasource.
2. **Developer Checkout:** cần Explore và một số quyền edit trong folder thử nghiệm; không được truy cập Payments Restricted.
3. **Người xem báo cáo nghiệp vụ:** chỉ cần SLI tổng hợp đã được cho phép; không cần raw logs/traces hay query dữ liệu production.

### 17.2. Không chia sẻ một kiểu link cho cả ba

| Nhu cầu | Thiết kế truy cập gợi ý | Điều cần test |
|---|---|---|
| SRE Checkout | Authenticated Grafana dashboard + đúng data scope, drilldowns Loki/Tempo | End-to-end correlation, deny edit/admin/other tenant |
| Developer Checkout | Team/folder edit theo phạm vi, Explore được phê duyệt | Save vào folder được phép, deny ở folder khác |
| Người xem báo cáo | Dashboard/report tóm tắt an toàn; tài nguyên dữ liệu chỉ trong phạm vi được duyệt | Không được mở raw logs/trace attributes hay export ngoài policy |

Nếu Grafana deployment chưa thể tách được quyền datasource/tenant đủ chặt cho người xem báo cáo, nên thiết kế **dataset/report đã được lọc ở backend hoặc phương thức chia sẻ có kiểm soát**, không chỉ giấu Loki panel khỏi dashboard.

### 17.3. Test người trực SRE

**Positive:**

1. Đăng nhập bằng test identity có nhóm `checkout-oncall`.
2. Mở dashboard Checkout qua link alert/runbook.
3. Xác minh HTTP 5xx ratio và p95 trong time range được phê duyệt.
4. Mở Loki Explore từ panel và tìm log Checkout test.
5. Mở Tempo trace theo test trace ID.
6. Xác minh link vẫn giữ service/environment/time context.

**Negative:**

7. Thử mở folder Payments Restricted có sẵn trong test matrix → phải bị chặn.
8. Thử một tenant marker ngoài scope được owner/security chuẩn bị → không được trả dữ liệu.
9. Thử lưu sửa dashboard trong môi trường test → phải bị chặn nếu chỉ Viewer.
10. Thử truy cập action quản trị datasource/roles → phải bị chặn.

Nếu bước 4 hoặc 5 thất bại, đừng tăng role lên Admin ngay; phân tích có thiếu permission tại Loki/Tempo, link sai UID hay thiếu trace/log trong time range.

### 17.4. Test Developer

**Positive:** mở dashboard Checkout, query Explore trong scope, sửa một dashboard thử nghiệm ở folder được cấp Edit, lưu thay đổi test và rollback.

**Negative:** không sửa dashboard trong folder Payments Restricted, không sửa datasource credentials, không query tenant ngoài scope.

Lưu ý: một Developer có Editor basic role **không tự bảo đảm** bị giới hạn Edit theo folder nào nếu policy hiện tại rộng. Cần cấu hình quyền hiệu lực tương ứng và test.

### 17.5. Test người xem báo cáo

Người xem báo cáo cần hiểu “tỷ lệ 5xx và p95 đang như thế nào” nhưng không được phép xem raw PII/log details. Dashboard chỉ có hai panel an toàn **chưa đủ** nếu cùng identity có thể query datasource raw qua Explore. Kiểm tra data access và export/share policies; nếu không kiểm soát được, dùng một tầng báo cáo/dataset an toàn đã được phê duyệt.

### 17.6. Kết quả kiểm thử và quyết định

| Test | SRE Checkout | Developer Checkout | Business reporting |
|---|---|---|---|
| Xem SLI Checkout | Allow | Allow | Allow trên bản tổng hợp đã duyệt |
| Loki raw logs Checkout | Allow nếu được phê duyệt | Theo nhiệm vụ và policy | Deny |
| Tempo full trace details | Allow nếu được phê duyệt | Theo nhiệm vụ và policy | Deny |
| Explore dữ liệu được cấp | Allow nếu cần điều tra | Allow | Deny nếu policy chỉ cho report |
| Sửa dashboard thuộc folder Checkout | Deny nếu Viewer | Allow trong phạm vi test/được cấp | Deny |
| Sửa datasource/security settings | Deny | Deny | Deny |
| Dữ liệu tenant khác | Deny | Deny | Deny |

Các ô là **mục tiêu phân quyền cho case study**. Phải có architecture hỗ trợ enforcement và kết quả test mới được tuyên bố đã đạt. Nếu muốn thay policy, owner/data owner phải phê duyệt; không xem ma trận minh họa là quyền Grafana mặc định.

## 18. Quy trình ứng phó khi phát hiện cấp quyền quá rộng

Nếu một negative test trả dữ liệu ngoài phạm vi được phép:

1. **Ngừng chia sẻ/không publish** thêm link hoặc báo cáo liên quan.
2. Không tiếp tục tải thêm dữ liệu ngoài quyền để “đo mức độ lộ”.
3. Ghi tối thiểu resource/action/role và bằng chứng đã redacted.
4. Báo owner dữ liệu, admin bảo mật và kênh incident theo chính sách.
5. Thu hẹp quyền hoặc cách ly datasource/gateway/tenant ở lớp phù hợp.
6. Đánh giá các public links/snapshots/exports đã chia sẻ và phương án thu hồi.
7. Kiểm tra lại positive tests sau khi sửa để không làm hỏng ca trực.
8. Kiểm thử lại negative tests với test identity và dữ liệu test.
9. Ghi kết quả, nguyên nhân, thời điểm, approver và hành động phòng ngừa.

Không coi đây là lỗi trình bày nhỏ. Nếu người nhận có thể query dữ liệu ngoài phạm vi, việc ẩn thêm panel hoặc đổi title **không sửa được ranh giới bảo mật**.

### 18.1. Tránh mất quyền ca trực khi khắc phục

Thu hẹp datasource chung có thể khiến những dashboards khác lỗi. Khi sửa:

- Xác định dashboards/alerts/provisioning dùng chung source;
- Phối hợp dữ liệu owner và các nhóm trực;
- Dùng test staging nếu có;
- Có kế hoạch rollback theo phê duyệt;
- Sau khi cập nhật, test cả người dùng được phép và bị hạn chế.

### 18.2. Quyền bị thiếu là sự cố hiệu năng công việc, không phải lý do bypass

Nếu SRE bị 403 khi mở logs trong ca trực, có thể cần cấp đúng quyền Loki theo quy trình nhanh. Không bật anonymous/public sharing hay đưa credential Admin trong URL để “chữa cháy”. Nếu hệ thống chưa có cơ chế cấp quyền phù hợp, escalation tới owner/admin hoặc dùng kênh hỗ trợ được phê duyệt.

## 19. Mẫu biên bản kiểm thử quyền

### 19.1. Thông tin chung

Một biên bản có thể dùng định dạng:

```text
Request / Ticket:
Dashboard title and UID:
Grafana instance / organization:
Folder / source of truth:
Requested recipient persona:
Identity method: SSO / test account / supervised recipient
Effective org role and team memberships:
Custom RBAC grants (if any):
Datasources and allowed scope:
Backend tenant / test dataset:
Expected allowed actions:
Expected denied actions:
Sharing mode: authenticated link / snapshot / external / report
Tested on (date, timezone):
Grafana version / configuration revision:
Tester and approver:
Positive test results:
Negative test results:
Observed gaps / incident ticket:
Decision: PASS / BLOCK / CONDITIONAL (with owner approval)
Re-test date / change trigger:
```

Đây là mẫu quản trị **không phải Grafana API object**. Không điền password, token, cookie hoặc user secrets. Khi chứa group memberships hoặc quyền nhạy cảm, lưu theo phạm vi internal/security đã được phê duyệt.

### 19.2. Bảng test case có evidence

| Case | Expected | Observed minh họa | Evidence cần lưu | Đánh giá |
|---|---|---|---|---|
| V01 Dashboard open | Allow | Mở đúng UID | Ảnh title + UID đã redacted | PASS |
| V02 Prometheus 5xx | Allow | Trả dữ liệu đúng service | Query semantics + timestamp | PASS |
| V03 Loki data link | Allow | 403 ở datasource | Source UID và lỗi đã che thông tin | FAIL |
| V04 Tempo trace | Allow | Chưa kiểm vì V03 lỗi | Trạng thái blocked | NOT TESTED |
| V07 Save edit | Deny | Không được lưu vào dashboard test | Kết quả quyền, không thay prod | PASS |
| V10 Cross-tenant marker | Deny | Test chưa được bảo mật phê duyệt | Lý do và owner cần duyệt | NOT TESTED |

**Trong ví dụ này không được kết luận toàn bộ sharing PASS**: một test cần thiết FAIL và một negative test critical chưa chạy. Ghi rõ trạng thái chưa kiểm chứ không thay bằng PASS.

### 19.3. JSON minh họa test inventory bên ngoài

```json
{
  "dashboard_uid": "checkout-sli-prod",
  "persona": "checkout-viewer-test",
  "access_boundary": "approved-test-tenant",
  "tests": [
    {
      "id": "V01",
      "resource": "dashboard:checkout-sli-prod",
      "action": "view",
      "expected": "allow"
    },
    {
      "id": "V07",
      "resource": "dashboard:checkout-sli-prod",
      "action": "save-edit",
      "expected": "deny"
    },
    {
      "id": "V10",
      "resource": "tenant:outside-approved-test-scope",
      "action": "read-test-marker",
      "expected": "deny"
    }
  ]
}
```

Đây là **test inventory giả định**, không phải schema của Grafana RBAC, một công cụ API chuẩn hay script có thể chạy trực tiếp. Mục tiêu là ghi kỳ vọng có thể lặp lại trước khi kiểm thử.

### 19.4. Quy tắc đặt tên evidence

Ghi case ID, thời điểm, role và loại bằng chứng để dễ truy vết, ví dụ:

```text
V03_checkout-viewer_loki-denied_2026-12-08.txt
V07_checkout-viewer_save-edit-denied_2026-12-08.txt
```

Tên file là ví dụ, **không yêu cầu tạo những file này trong bài học**. Không nhúng email cá nhân, token hoặc customer ID vào tên evidence. Quản lý thời hạn lưu và quyền xem theo chính sách.

## 20. Những lỗi thường gặp khi chia sẻ dashboard

| Sai lầm | Vì sao nguy hiểm/sai | Cách sửa |
|---|---|---|
| Chỉ thử bằng Admin | Bỏ sót folder/datasource grants | Test bằng role và nhóm người nhận |
| Đổi Viewer thành Admin để sửa 403 | Mở quyền quá rộng | Xác định đúng lớp permission thiếu |
| “Có link là đủ” | Link thường vẫn yêu cầu auth và grants | Test direct URL/SSO bằng recipient |
| “Mở trang là xong” | Panel có thể No data hoặc 403 | Kiểm tra từng source và dữ liệu |
| Chỉ test Prometheus | Loki/Tempo links có thể thất bại | Đi hết hành trình metrics–logs–traces |
| Chỉ test allow | Có thể vô tình lộ data khác | Test deny tại boundary được phê duyệt |
| Chỉ test deny | Người dùng không thể làm công việc | Test allow cho hành động thiết yếu |
| Viewer mặc định chỉ thấy service của mình | Quyền backend có thể rộng | Thiết kế tenant/credential isolation |
| Ẩn variable môi trường khác | URL/query có thể bị thay | Cưỡng chế scope ở datasource/backend |
| Ẩn log column chứa PII | Query/Inspect/export có thể còn raw data | Redact/mask tại nguồn, kiểm soát query |
| No data = không có quyền | Query rỗng do nhiều nguyên nhân | Dùng known-good test dataset và lỗi cụ thể |
| 404 = dashboard không tồn tại | Có thể bị che vì thiếu quyền | Kiểm tra org, UID và grants |
| Cho rằng snapshot là live dashboard | Nội dung/permission khác | Review loại snapshot và phát tán |
| Bật public link thay vì cấp quyền | Có thể công bố ngoài tổ chức | Dùng authenticated least-privilege |
| Test trên browser còn phiên Admin | Kết quả sai role | Session test tách biệt, xác minh identity |
| Copy dashboard sang folder mới không test | Inheritance và datasource UIDs thay đổi | Re-run toàn bộ matrix |
| SSO team sync nhưng không test session | Quyền cũ có thể còn | Kiểm tra effective grants sau sync |
| Lưu HAR/raw logs nguyên vẹn trong ticket | Có token/PII | Redact theo chính sách |
| Coi URL token là bí mật an toàn tuyệt đối | Link có thể bị chia sẻ/lưu logs | Quy trình link expiry/revocation và policy |
| Thu hồi quyền Viewer là đã thu hồi CSV | File đã tải vẫn tồn tại | Quản trị exports/snapshots riêng |
| Không test sau khi change RBAC | Quyền bị mở rộng/thất lạc âm thầm | Regression tests theo trigger |

## 21. Checklist kiểm chứng trước khi gửi dashboard

### 21.1. Danh tính và phạm vi

- [ ] Người nhận/nhóm và mục đích được dashboard/data owner xác nhận.
- [ ] Đã ghi Grafana instance, org, folder, dashboard UID.
- [ ] Test identity thực sự tương đương role và team/SSO claims.
- [ ] Đã kiểm tra quyền sau SSO sync/login mới nếu cần.
- [ ] Nguồn Prometheus/Loki/Tempo và tenant được liệt kê.
- [ ] Đã xác định rõ hành động Allow và Deny.

### 21.2. Chức năng cần dùng

- [ ] Mở direct URL và tìm dashboard bằng role người nhận.
- [ ] Mọi panel chính có dữ liệu đúng semantics/time range.
- [ ] Variables Single/Multi-value/All không vượt dữ liệu được duyệt.
- [ ] Explore/query có hoạt động nếu ca trực yêu cầu.
- [ ] Links Prometheus → Loki → Tempo hoạt động bằng role thực.
- [ ] Runbook/alert dashboard links giữ đúng context.
- [ ] Các hành động Edit/Save/Export/Share được giới hạn theo policy.

### 21.3. Kiểm soát an toàn

- [ ] Folder/dashboard/datasource access không quá rộng.
- [ ] Backend tenant hoặc cơ chế cô lập dữ liệu được kiểm tra.
- [ ] Negative tests sử dụng test dataset an toàn và có phê duyệt.
- [ ] Không có cách đọc dữ liệu ngoài scope qua URL variables/Explore.
- [ ] Không lộ raw PII, token hoặc credential qua exports/logs/snapshots.
- [ ] Public/external sharing và anonymous access tuân thủ policy.
- [ ] Một người ngoài nhóm không tự mở được link được xác thực.

### 21.4. Bàn giao và theo dõi

- [ ] Mỗi test case có expected/observed/evidence/owner.
- [ ] Các case chưa thử được ghi NOT TESTED, không ghi PASS.
- [ ] Lỗi critical đã được xử lý hoặc chặn chia sẻ.
- [ ] Người nhận xác nhận thao tác có thể hoàn thành.
- [ ] Owner phê duyệt trạng thái cuối cùng và thời hạn.
- [ ] Có kế hoạch kiểm thử lại khi đổi SSO/RBAC/datasource/tenant.
- [ ] Quyền tạm thời có ngày hết hạn/thu hồi nếu chính sách yêu cầu.

## 22. Bài thực hành: chia sẻ dashboard Checkout cho đúng ba vai trò

**Bối cảnh giả định:** Một Grafana instance có:

- Folder `Checkout Production` chứa dashboard `Checkout – Reliability`;
- Folder `Payments Restricted` cần quyền riêng;
- Datasources Prometheus, Loki, Tempo cho Checkout;
- Hai test tenants an toàn, một được cấp cho người thử và một ngoài scope;
- Ba persona `checkout-viewer`, `checkout-editor` và `business-report-viewer`.

Người học thực hiện trên **môi trường lab/test** hoặc dùng ma trận mô phỏng nếu chưa có hệ thống. Không dùng tài khoản thật của người khác, không thử truy vấn tenant production ngoài quyền, không sửa quyền sản xuất khi chưa được phê duyệt.

### Phần A – Lập yêu cầu trước

1. Viết mục tiêu công việc của SRE Viewer, Checkout Editor và Business reporting Viewer.
2. Liệt kê dashboard UID, folder, datasource UID và tenant test được phép.
3. Lập bảng Allow/Deny cho View, Explore, Loki, Tempo, Save edit, Edit datasource, Share và Export.
4. Xác định ai phê duyệt: dashboard owner, dữ liệu owner và administrator.
5. Xác định các negative tests cần dataset test được bảo mật phê duyệt.
6. Ghi rõ loại link sẽ dùng: authenticated dashboard link, không mặc định public.

### Phần B – Kiểm thử SRE Viewer

7. Đăng nhập bằng danh tính test được cấp Viewer và membership tương đương người trực.
8. Mở dashboard Checkout theo URL trực tiếp từ runbook giả định.
9. Xác nhận 5xx ratio, p95 và request rate đúng source/time range/units.
10. Chuyển variable service/environment hợp lệ; thử Single/Multi/All theo UI có hỗ trợ.
11. Mở Loki logs từ dashboard data link.
12. Chọn test log có trace ID và mở Tempo.
13. Ghi từng điểm PASS/FAIL, nêu nếu thiếu dữ liệu test.
14. Thử hành động Save edit **trong điều kiện không gây thay đổi production**: kỳ vọng Deny.
15. Kiểm tra không thể sửa datasource credentials hoặc folder permissions.

### Phần C – Kiểm thử quyền ngoài phạm vi

16. Dùng test folder Payments Restricted đã được chuẩn bị để thử mở bằng SRE Checkout → kỳ vọng Deny.
17. Dùng test tenant marker ngoài scope, với giấy phép thử an toàn, để xác nhận backend không trả dữ liệu.
18. Kiểm tra không thể lấy dữ liệu ngoài scope qua variable/URL/query khi có quyền Explore.
19. Nếu không có quyền/điều kiện thử, ghi `NOT TESTED` và cần owner/security hỗ trợ.
20. Không copy dữ liệu tenant ngoài scope vào evidence.

### Phần D – Kiểm thử Editor

21. Đăng nhập bằng Checkout Editor test, xác nhận đúng org/folder grants.
22. Tạo/sửa một dashboard **thử nghiệm** trong folder được cấp Edit.
23. Lưu thay đổi thử nghiệm và xác nhận xuất hiện trong dashboard test.
24. Kiểm tra Edit không tự cho phép sửa datasource/organization permissions.
25. Thử truy cập/sửa folder Restricted: kỳ vọng Deny.
26. Khôi phục dashboard thử nghiệm theo quy trình lab.

### Phần E – Kiểm thử người xem báo cáo

27. Đăng nhập bằng Business reporting Viewer được cấp phạm vi giới hạn.
28. Mở dashboard/report tổng hợp đã duyệt, xác nhận các SLI được xem.
29. Xác minh raw logs/traces không thể query nếu policy cấm, kể cả từ Explore nếu được phép mở.
30. Xem quyền export/share/snapshot theo policy.
31. Nếu UI không thể đáp ứng row/tenant restrictions, đánh dấu **GAP** thay vì dựa vào panel ẩn.

### Phần F – Kiểm tra chia sẻ và thu hồi

32. Gửi authenticated link test cho người dùng được cấp → xác minh login + quyền.
33. Thử cùng link với persona không có grant → kỳ vọng login/deny.
34. Kiểm tra không có anonymous/public/external link ngoài chính sách.
35. Thu hồi một quyền test đã được cấp tạm trong lab, xác minh phiên/test identity không còn dùng được sau khi sync/expiry theo policy.
36. Đảm bảo quyền còn lại cho người dùng hợp lệ vẫn hoạt động.

### Phần G – Báo cáo

37. Điền test matrix với Case ID, Expected, Observed, Evidence và verdict.
38. Phân loại lỗi 401/403/404/No data bằng thông tin sẵn có, không suy diễn.
39. Ghi mọi hạn chế edition/version, test chưa chạy và lý do.
40. Đề xuất sửa đúng lớp (folder grants, datasource role, backend tenant, link mapping).
41. Tóm tắt quyền tối thiểu cần cấp cho từng persona.
42. Ghi approver và các trigger cần kiểm thử lại khi thay đổi.

### 22.1. Mẫu kết quả mong đợi

| Persona | Dashboard | Metrics | Logs/Traces | Save edit | Restricted tenant |
|---|---|---|---|---|---|
| Checkout Viewer | Allow | Allow | Allow trong scope khi nhiệm vụ yêu cầu | Deny | Deny |
| Checkout Editor | Allow | Allow | Theo grants | Allow trong test folder | Deny |
| Business Viewer | Allow ở report an toàn | Allow dữ liệu tổng hợp | Deny raw nếu policy cấm | Deny | Deny |

Không đánh dấu bảng này là kết quả thực nghiệm; nó là **kỳ vọng để kiểm thử**. Nếu môi trường không có khả năng deny datasource/tenant như yêu cầu, báo limitation và đề xuất architecture thay thế.

## 23. Rubric đánh giá bài thực hành

| Năng lực | Điểm tối đa | Bằng chứng |
|---|---:|---|
| Xác định persona, scope, approver | 15 | Ma trận rõ role/resource/action |
| Kiểm thử đúng identity/session | 15 | Không dùng Admin làm mẫu Viewer |
| Positive tests dashboard và panels | 15 | Đúng UID, metrics, variables, units |
| Data links và Explore | 15 | Prometheus → Loki → Tempo trong scope |
| Negative tests và tenant isolation | 20 | Không truy cập được data/action ngoài quyền |
| Diễn giải lỗi và evidence an toàn | 10 | 401/403/404/No data, không secrets/PII |
| Change/rollback/re-test policy | 10 | Quyền được cập nhật và kiểm tra lại |
| **Tổng** | **100** | Gợi ý đạt từ 80, bắt buộc không có negative critical FAIL |

Một bài kiểm thử rất đầy đủ nhưng **để lộ dữ liệu tenant khác**, lưu token vào biên bản hoặc tuyên bố PASS khi chưa kiểm tra critical deny không được nghiệm thu chỉ nhờ số điểm tổng.

## 24. Câu hỏi tự kiểm tra

1. Vì sao Admin mở được dashboard không chứng minh Viewer mở được?
2. Authentication và authorization khác nhau ra sao?
3. Dashboard/folder permission và datasource/backend permission khác nhau ở đâu?
4. Organization Viewer có tự giới hạn dữ liệu một service không?
5. Vì sao title “Checkout – Production” không phải ACL?
6. Positive test và negative test khác nhau như thế nào?
7. Tại sao phải dùng role/group của người nhận thật hoặc test identity tương đương?
8. Browser incognito có tự biến Admin thành Viewer không?
9. Nếu Viewer mở dashboard nhưng 403 ở panel Loki, điều gì cần kiểm tra?
10. No data có luôn là lỗi phân quyền không?
11. 404/Not found có chứng minh dashboard đã bị xóa không?
12. Vì sao cần thử Multi-value/All và URL variables?
13. Ẩn một panel logs nhạy cảm có thực sự chặn query raw logs không?
14. Nếu người nhận được mở Explore, cần thử ranh giới dữ liệu nào?
15. Lớp nào chịu trách nhiệm bảo đảm tenant khác không bị đọc?
16. Tại sao chỉ test Query Inspector bằng Admin là chưa đủ?
17. Links metrics → logs → traces cần giữ những ngữ cảnh nào?
18. Vì sao một trace ID hợp lệ vẫn có thể không mở được trong Tempo?
19. Dashboard link authenticated và snapshot khác nhau ở đâu?
20. Vì sao bật public/external share không phải cách sửa lỗi 403 phù hợp?
21. Export CSV/JSON có rủi ro gì khác với quyền dashboard live?
22. Vì sao không nên lưu HAR hoặc cookie thô vào ticket?
23. Role Editor có luôn được phép sửa mọi dashboard trong tất cả folders không?
24. Khi SSO group thay đổi, cần kiểm tra điều gì trước khi kết luận quyền mới đã hiệu lực?
25. Khi chuyển dashboard sang folder khác, tại sao phải test lại quyền?
26. Nếu một negative test ngoài scope trả dữ liệu, cần làm gì trước?
27. Có nên dùng credential Admin trong URL khi người trực thiếu quyền không?
28. Có thể coi hide variable hoặc regex filter là tenant isolation không?
29. Khi revoking Viewer, snapshot hoặc CSV đã export có tự biến mất không?
30. Bộ kiểm thử nào chứng minh chia sẻ thành công mà không cấp quyền quá rộng?

**Gợi ý đáp án:** (1) khác effective grants; (2) xác thực danh tính vs quyết định hành động; (3) xem trang vs query và backend data; (4) không; (5) chỉ là tên; (6) được phép phải hoạt động và ngoài quyền phải bị chặn; (7) SSO/teams/RBAC khác; (8) không; (9) datasource grant, tenant, source UID, link context; (10) không; (11) không; (12) không được vượt scope qua filters; (13) không; (14) đúng datasource/tenant/test datasets; (15) Grafana datasource/backend/gateway có enforcement thực; (16) kết quả không đại diện Viewer; (17) time, service, environment, source UID, tenant, trace ID; (18) quyền, retention, sampling, ID hoặc time; (19) live auth/query vs nội dung snapshot riêng; (20) có thể công khai ngoài ý muốn; (21) bản sao thoát khỏi live access; (22) có secrets/PII; (23) phụ thuộc grants; (24) login/session/claims sync; (25) inheritance và data sources; (26) ngừng chia sẻ, báo security/owner và sửa boundary; (27) không; (28) không; (29) không; (30) positive + negative tests bằng đúng identity, đủ evidence/approval.

## 25. Ghi nhớ

**Xác minh quyền bằng đúng vai trò của người nhận** nghĩa là kiểm tra **đúng danh tính, nhóm, organization, quyền folder/dashboard, quyền query datasource và phạm vi backend tenant**. Quyền Viewer hay một URL được chia sẻ không tự bảo đảm giới hạn dữ liệu. Khi một người phải xem Grafana trong ca trực, cần xác minh họ mở được dashboard, đọc đúng các panels, thay time range/variables hợp lệ và điều tra qua Prometheus → Loki → Tempo nếu nhiệm vụ yêu cầu.

Một phép thử đạt phải có **positive tests** chứng minh công việc được phép thực hiện được và **negative tests** chứng minh các thao tác/dữ liệu ngoài quyền bị chặn. Không dùng Admin thay Viewer, không coi No data là 403, không dùng hidden variable, title, panel transformations hoặc public link thay cho ranh giới bảo mật. Snapshot, export và external sharing có mô hình phơi lộ dữ liệu riêng, phải được phê duyệt. Sau mỗi thay đổi SSO/RBAC/folder/datasource/tenant/provisioning, kiểm thử lại với người nhận hoặc test identity tương đương. **Chia sẻ thành công là người nhận làm được đúng việc và không thể làm quá quyền**, với bằng chứng có thể kiểm tra mà không lộ secrets hoặc thông tin nhạy cảm.
