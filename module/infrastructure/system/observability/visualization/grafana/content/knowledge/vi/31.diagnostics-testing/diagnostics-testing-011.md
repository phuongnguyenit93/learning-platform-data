# Kiểm tra quyền xem cùng khả năng chia sẻ bằng vai trò thực tế

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt quyền của người dùng Grafana với quyền đọc dữ liệu ở data source và backend.
- Giải thích vai trò cơ bản Viewer, Editor, Admin và giới hạn khi suy luận quyền chỉ từ tên role.
- Kiểm tra effective permissions khi quyền đến từ organization, team, folder, dashboard hoặc RBAC grants.
- Phân biệt chia sẻ bằng URL nội bộ, invite, snapshot, public dashboard, anonymous access và embedding.
- Xác minh link có thực sự cho người nhận quyền xem hay chỉ điều hướng tới tài nguyên vẫn cần đăng nhập.
- Đánh giá rủi ro khi snapshot/public link chứa dữ liệu đã được query, kể cả khi dashboard gốc bị khóa.
- Kiểm thử dashboard, Explore, data source, logs/traces links bằng đúng tài khoản/role được cấp.
- Thiết kế positive tests và negative tests để chứng minh người dùng được phép xem dữ liệu cần thiết và bị chặn ở phạm vi không được phép.
- Phân biệt service account dùng cho automation với danh tính người dùng tương tác.
- Thu hồi quyền/link, xử lý tài khoản đổi nhóm và kiểm tra quyền sau khi thay đổi.
- Lập bằng chứng kiểm thử có Grafana version/edition, identity, role, resource, data source, kết quả và giới hạn.

## 1. Vì sao phải kiểm thử bằng vai trò thực tế?

Dashboard mở được bằng tài khoản Admin không chứng minh Viewer hoặc Editor cũng mở được. Ngược lại, dashboard hiện đúng với một Viewer không chứng minh người dùng đó không thể truy vấn nguồn dữ liệu khác bằng quyền đã được cấp ở nơi khác.

Ví dụ một nhóm vận hành có:

- Viewer của đội Checkout chỉ cần xem dashboard HTTP production.
- Editor của đội Payments cần chỉnh dashboard staging và query các nguồn thử nghiệm.
- Admin cần quản trị tổ chức, người dùng, data sources và cấu hình.
- Một service account chạy reporting hoặc provisioning.

Một lần chia sẻ dashboard qua URL có thể chỉ giúp người nhận đến đúng trang. Người nhận vẫn cần đăng nhập và có quyền. Một snapshot/public link lại có thể đưa một bản dữ liệu ra ngoài luồng đăng nhập thông thường, tùy tính năng và cấu hình. Hai cách này có rủi ro khác nhau.

**Mục tiêu của kiểm thử quyền là xác minh hành vi bằng danh tính thật và dữ liệu thật trong phạm vi được cấp phép.** Screenshot của Admin, trạng thái dropdown hoặc tên role không đủ để chứng minh quyền của người khác.

## 2. Phân biệt identity, role, resource và data scope

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Identity | Ai đang truy cập? | Người dùng SSO, local user, service account |
| Role | Người đó có nhóm quyền cơ bản nào? | Viewer, Editor, Admin |
| Team/group | Người đó thuộc nhóm nào? | SRE, Payments, Checkout |
| Resource permission | Được làm gì với tài nguyên nào? | View folder, edit dashboard |
| Data source permission | Có được query kết nối nào? | Prometheus production |
| Backend scope | Credential/tenant được đọc dữ liệu nào? | Metrics tenant A, Loki tenant B |
| Sharing mode | Dữ liệu được chia sẻ qua cơ chế nào? | Authenticated link, snapshot, public view |

### 2.1. Tên role không phải toàn bộ effective permissions

Một người có role Viewer có thể nhận thêm hoặc bị giới hạn quyền bởi team, folder/dashboard permissions, custom RBAC hoặc data source permissions theo cấu hình triển khai. Hãy kiểm tra quyền hiệu lực của đúng identity thay vì suy từ role label.

### 2.2. Dashboard permission không phải backend authorization

Quyền xem dashboard quyết định ai được mở resource dashboard. Backend/data source authorization quyết định truy vấn nào có thể lấy dữ liệu. Một dashboard chỉ có panel checkout không tự chứng minh người xem bị giới hạn ở checkout.

### 2.3. Service account không phải người dùng

Service account token có thể chạy automation/reporting với scope riêng. Không dùng quyền của service account để kết luận Viewer có cùng quyền; cũng không cấp token rộng chỉ để làm dashboard hoạt động.

## 3. Mô hình kiểm tra quyền nhiều lớp

~~~mermaid
flowchart TD
    U["User / service identity"] --> A["Authentication"]
    A --> R["Grafana role + team"]
    R --> F["Folder / dashboard permissions"]
    R --> D["Data source access"]
    D --> P["Prometheus / Loki / Tempo"]
    P --> B["Backend tenant / resource policy"]
    F --> V["Dashboard view"]
    B --> Q["Authorized query result"]
    Q --> V
    S["Share mode: link / snapshot / public / embed"] --> V
~~~

Sơ đồ mô tả các lớp cần xem xét, không khẳng định mọi Grafana deployment thực thi theo đúng một chuỗi cố định. Quyền thực tế phụ thuộc Grafana edition/version, plugin, authentication mode, data source access mode và backend.

### 3.1. Xác thực trước, phân quyền sau

Authentication xác minh danh tính. Authorization quyết định identity đó được phép truy cập resource/data nào. Link dashboard không thay thế cả hai.

### 3.2. Quyền trên dashboard

Người dùng có thể được phép xem dashboard, sửa dashboard hoặc quản trị folder. Cấu hình chi tiết và khả năng cấp quyền phụ thuộc phiên bản/edition.

### 3.3. Quyền trên data source và backend

Grafana có thể truy vấn backend bằng credentials được cấu hình trong data source. Backend có thể nhận credential dùng chung thay vì danh tính từng Viewer. Khi đó phải kiểm tra quyền query data source trong Grafana và scope credential/tenant ở backend.

## 4. Vai trò cơ bản: Viewer, Editor và Admin

Grafana thường cung cấp các basic roles trong organization. Ý nghĩa chính xác của từng role có thể thay đổi theo edition/version và các quyền bổ sung.

| Role | Nhu cầu điển hình | Việc cần xác minh |
| --- | --- | --- |
| Viewer | Xem dashboards và dữ liệu được cấp | Có xem được folder/dashboard? Query data source nào? Explore có được phép không? |
| Editor | Tạo/sửa dashboards và nội dung được cấp | Có quyền sửa dashboard/folder? Có quyền quản lý data source không? |
| Admin | Quản trị phạm vi organization/instance theo mô hình | Phạm vi org admin hay server admin? Có quản lý users/data sources không? |

### 4.1. Viewer không có nghĩa chỉ được nhìn ảnh

Viewer có thể cần query để hiển thị panel. Khả năng mở Explore, sửa panel, inspect/export hoặc gọi API tùy permission/config. Đừng mặc định Viewer chỉ nhận một ảnh tĩnh.

### 4.2. Editor không mặc nhiên được quản lý mọi data source

Quyền sửa dashboard khác quyền quản lý credentials, data sources hoặc users. Kiểm tra grants thực tế thay vì cấp Editor rồi mặc định mọi thao tác được phép.

### 4.3. Admin có nhiều phạm vi

Organization Admin và Server Admin/instance administrator không nhất thiết là cùng một quyền. Xác định admin scope của phiên bản và deployment đang sử dụng.

### 4.4. Custom roles và fine-grained RBAC

Một số khả năng fine-grained RBAC, resource permissions hoặc data source permissions có thể phụ thuộc Grafana Enterprise/Cloud, version và license. Không dùng tài liệu của edition khác để kết luận tính năng hiện có.

## 5. Quyền theo team, folder và dashboard

Một người có thể được cấp quyền qua nhiều đường:

- Basic role của organization.
- Thành viên team.
- Folder permissions.
- Dashboard permissions hoặc grants cụ thể.
- Custom RBAC role/assignment khi được hỗ trợ.

### 5.1. Kiểm tra effective access

Khi một Viewer mở dashboard, hãy xác định:

1. Identity được xác thực là ai.
2. Role cơ bản và organization hiện tại.
3. Team memberships liên quan.
4. Folder chứa dashboard và permission áp dụng.
5. Dashboard có permission riêng hoặc override nào.
6. Quyền truy cập data source/backend liên quan.

Không chỉ xem một dòng “Viewer” trong user profile.

### 5.2. Quyền kế thừa và ngoại lệ

Folder/dashboard permission model có thể có inheritance, overrides hoặc cách kết hợp grants tùy Grafana version. Khi move dashboard sang folder khác, effective access có thể thay đổi dù JSON panel không đổi.

### 5.3. Kiểm thử cả user trực tiếp và user qua team

Nếu nhóm cấp quyền qua team, tạo test identity thực sự thuộc team. Kiểm tra thêm trường hợp user bị remove khỏi team và xác minh quyền không còn sau khi đồng bộ identity/group theo cơ chế triển khai.

### 5.4. Least privilege

Cấp đúng quyền cần cho nhiệm vụ: xem dashboard, chỉnh dashboard hoặc quản lý data source là các nhu cầu khác nhau. Không cấp Admin chỉ để khắc phục một lỗi không mở được dashboard.

## 6. Quyền xem dashboard và quyền query data source

Đây là hai câu hỏi riêng:

**A.** Người dùng có mở được dashboard không?

**B.** Khi panel chạy, người dùng/credential có query được data source và dữ liệu backend không?

### 6.1. Dashboard mở được nhưng panel lỗi

Nguyên nhân có thể là:

- Không có quyền query data source theo cấu hình.
- Credential backend hết hạn hoặc không đủ scope.
- Tenant không hợp lệ.
- Query bị backend từ chối.
- Plugin không hỗ trợ authentication mode đang dùng.
- Network hoặc backend unavailable.

### 6.2. Dashboard không mở được dù data source có quyền

Người dùng có thể được quyền query data source qua một resource khác nhưng không có quyền xem folder/dashboard này. Data source access không tự cấp dashboard permission.

### 6.3. Một dashboard nhiều data sources

Một panel có thể dùng Prometheus, Loki hoặc Tempo riêng. Viewer có thể xem metrics nhưng logs/traces bị từ chối. Kiểm thử từng nguồn; không suy từ một panel chạy thành công.

### 6.4. Shared backend credentials

Nếu Grafana dùng một service credential để truy vấn cho nhiều users, backend có thể chỉ thấy credential chung. Kiểm tra data source permission và backend token scope. Biến ẩn service=checkout không giới hạn quyền backend.

## 7. Explore, Inspect và các lối truy vấn khác

Dashboard view không phải đường truy cập duy nhất. Theo permissions và version, người dùng có thể có hoặc không có khả năng:

- Mở Explore.
- Chạy query mới trên data source.
- Mở Query Inspector hoặc xem data frame.
- Sửa panel/query.
- Export dashboard JSON hoặc CSV.
- Dùng API hoặc công cụ được cấp token.

### 7.1. Không mặc định mọi Viewer đều có mọi khả năng

Khả năng cụ thể phụ thuộc role, custom permissions, edition, plugin và cấu hình. Kiểm tra tài khoản thực tế.

### 7.2. Không dùng nút bị ẩn làm bằng chứng deny

Một control không xuất hiện có thể do UI/feature flag/role. Chỉ kết luận authorization khi yêu cầu truy cập thực sự bị từ chối ở lớp được tin cậy.

### 7.3. Test query path theo phạm vi cho phép

Trong lab, dùng một identity test và nguồn dữ liệu giả lập để kiểm tra những query paths mà policy cho phép. Không thử truy cập tenant hoặc dữ liệu không được cấp quyền.

## 8. Chia sẻ bằng URL nội bộ

Một dashboard link thường giúp người nhận mở đúng UID, folder, biến và time range. Nó **không tự cấp quyền**.

Ví dụ:

~~~text
/d/checkout-health/checkout-overview?var-environment=production&var-service=checkout&from=now-1h&to=now
~~~

### 8.1. Người nhận cần đăng nhập và có quyền

Nếu người nhận chưa đăng nhập, họ có thể được chuyển tới trang login. Sau khi đăng nhập, Grafana vẫn kiểm tra quyền trên dashboard/folder/data source.

### 8.2. Link chứa biến không phải access token

Các tham số var-environment, var-service, from, to chỉ mang ngữ cảnh dashboard. Không coi chúng là chứng minh danh tính hoặc quyền truy cập.

### 8.3. Kiểm tra URL dưới từng role

Mở cùng một link bằng Viewer được cấp quyền, Viewer không được cấp quyền, Editor và người dùng chưa đăng nhập (nếu môi trường cho phép kiểm thử). Ghi redirect, access denied, dashboard render và panel query outcomes.

### 8.4. Không đưa bí mật vào query string

Không đặt passwords, tokens, session IDs, email khách hàng hoặc payload nhạy cảm trong URL. Browser history, proxy logs, chat/ticket và analytics có thể lưu query strings.

## 9. Chia sẻ bằng invite hoặc quyền trực tiếp

Một số workflow cho phép chia sẻ dashboard bằng cách cấp quyền cho user/team hoặc mời người khác vào organization/workspace tùy deployment.

### 9.1. Invite không giống public link

Invite thường tạo hoặc mở rộng một danh tính/quan hệ truy cập. Người nhận vẫn chịu các permissions của organization, folder, dashboard và data source.

### 9.2. Cấp đúng đối tượng

Ưu tiên team/group được quản trị thay vì cấp quyền thủ công cho từng cá nhân khi tổ chức đã có identity lifecycle. Khi người dùng chuyển nhóm hoặc nghỉ việc, việc remove team membership cần phản ánh vào quyền Grafana.

### 9.3. Review trước khi mời

- Người nhận có thuộc domain/organization phù hợp?
- Role được cấp là Viewer hay Editor?
- Folder/dashboard nào được phép xem?
- Data source nào cần dùng?
- Có dữ liệu production hoặc PII không?
- Quyền có thời hạn hoặc owner review không?

### 9.4. Kiểm tra thu hồi

Sau khi remove user/team grant, mở lại link bằng identity đó và xác minh access bị thu hồi theo cơ chế đồng bộ hiện tại. Kiểm tra session/token còn hiệu lực theo policy; không suy rằng xóa tên khỏi UI đã lập tức vô hiệu mọi credential.

## 10. Snapshot: chia sẻ một bản dữ liệu

Snapshot thường tạo một bản chụp của dashboard/data tại thời điểm chia sẻ. Cơ chế lưu trữ, server snapshot và thời gian tồn tại phụ thuộc lựa chọn triển khai và Grafana version.

### 10.1. Snapshot khác authenticated dashboard link

Dashboard link nội bộ thường yêu cầu người nhận có quyền truy cập dashboard và data source tại thời điểm mở. Snapshot có thể chứa dữ liệu đã được lấy ở thời điểm tạo, nên người nhận có thể xem bản chụp mà không cần chạy lại query nguồn như dashboard live.

### 10.2. Rủi ro snapshot

- Có thể lưu dữ liệu nhạy cảm trong bản chụp.
- Có thể tồn tại sau khi dashboard gốc thay đổi hoặc bị xóa.
- Có thể được chuyển tiếp hoặc tải xuống.
- Có thể không phản ánh dữ liệu mới nhất.
- Xóa dashboard gốc không mặc nhiên xóa mọi bản snapshot/copy đã chia sẻ.

### 10.3. Trước khi tạo snapshot

1. Xác định người nhận và mục đích.
2. Kiểm tra panels/fields/annotations/links có PII hoặc secrets không.
3. Chọn snapshot mode/server theo policy tổ chức.
4. Đặt thời gian tồn tại nếu tính năng hỗ trợ.
5. Không đưa dữ liệu production nhạy cảm ra ngoài nếu chưa được phép.
6. Ghi nhận nơi snapshot được lưu và cách thu hồi.

### 10.4. Kiểm thử bằng dữ liệu giả lập

Tạo dashboard test với labels SNAPSHOT_ALPHA và SNAPSHOT_BETA. Chia sẻ snapshot theo workflow lab, mở bằng trình duyệt/session người nhận và xác minh chỉ dữ liệu dự định được đưa vào bản chụp.

## 11. Public dashboards và anonymous access

Grafana deployments có thể hỗ trợ các hình thức public sharing hoặc anonymous access tùy edition/version/configuration. Chúng có thể bỏ yêu cầu đăng nhập trong một phạm vi được cấu hình.

### 11.1. Public không phải authenticated Viewer

Một public view có thể được thiết kế để công bố một dashboard/data scope giới hạn. Nó không tương đương một Viewer nội bộ với quyền folder/team/data source.

### 11.2. Anonymous access

Anonymous access có thể gắn người truy cập chưa đăng nhập với một role/organization được cấu hình. Cần kiểm tra chính xác role, folder/dashboard và data source scope mà anonymous identity nhận được.

### 11.3. Không bật anonymous để “sửa lỗi share”

Nếu một Viewer không mở được dashboard nội bộ, bật anonymous/public access là thay đổi phạm vi truy cập đáng kể, không phải workaround vô hại. Tìm nguyên nhân permission trước.

### 11.4. Kiểm thử public/anonymous

- Mở link trong browser private không có session.
- Xác minh có/không yêu cầu authentication.
- Kiểm tra dashboard và panels thực sự được render.
- Thử URLs/data links được cấu hình trong phạm vi lab.
- Kiểm tra không lộ dashboard khác hoặc nguồn dữ liệu ngoài mục tiêu.
- Xác minh cách tắt/revoke public access.

Không dùng dữ liệu production nhạy cảm để thử một chế độ public.

## 12. Embed dashboard bằng iframe

Nhúng Grafana vào portal nội bộ vẫn cần mô hình authentication/authorization phù hợp. Iframe chỉ là cách hiển thị một trang trong trang khác.

### 12.1. Các điều kiện có thể ảnh hưởng

- SSO/session cookies và cookie SameSite.
- CSP/frame-ancestors hoặc chính sách chống clickjacking.
- CORS và reverse proxy.
- HTTPS, domain và path routing.
- Viewer permission trên dashboard/folder.
- Data source/backend permissions.

### 12.2. Embed không cấp quyền

Nếu người dùng không có quyền dashboard, iframe không tự tạo quyền. Nếu portal dùng shared session/service identity, phải đánh giá phạm vi quyền mà identity đó đại diện và cách portal xác minh người dùng.

### 12.3. Không tắt bảo vệ chỉ để iframe hoạt động

Không tùy tiện tắt CSP, authentication hoặc security headers để xử lý blank iframe. Kiểm tra cấu hình SSO/proxy/cookie theo kiến trúc được phê duyệt.

### 12.4. Kiểm thử trong portal

Thử user Viewer hợp lệ, user không có quyền và session hết hạn. Xác minh portal không vô tình hiển thị nội dung dưới một tài khoản dùng chung vượt quyền của người xem.

## 13. Quyền chia sẻ và dữ liệu Prometheus

Prometheus panel có thể trả metrics đã aggregate, nhưng labels có thể chứa metadata nội bộ như cluster, namespace, instance, region hoặc tenant.

### 13.1. Kiểm tra dashboard query

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    service="checkout"
  }[5m])
)
~~~

Query minh họa chỉ trả rate theo service. Nếu một panel khác query up theo toàn cluster hoặc hiển thị instance IPs, phạm vi thông tin có thể rộng hơn.

### 13.2. Data source credential

Grafana có thể dùng credential của data source để truy vấn Prometheus. Xác minh credential chỉ có quyền cần thiết, tenant/remote backend policy được enforce và không có direct path ngoài policy.

### 13.3. Không dùng variable để giới hạn quyền

environment=production hoặc service=checkout là selectors. Chúng không thay authorization backend. Nếu nhiều tenants cùng backend, kiểm tra tenant isolation ở gateway/backend.

## 14. Quyền chia sẻ và dữ liệu Loki

Logs có thể chứa request headers, user identifiers, error messages, stack traces hoặc payload. Chia sẻ một Logs panel có thể đưa nhiều dữ liệu nhạy cảm hơn một Stat metric.

### 14.1. Query scope

~~~logql
{service_name="checkout",environment="production"} |= "ERROR"
~~~

Selector thu hẹp query hiện tại; quyền đọc log vẫn do data source/backend policy quyết định.

### 14.2. Tenant enforcement

Một số Loki deployments dùng tenant header như X-Scope-OrgID. Trusted gateway/auth layer phải xác minh và gắn tenant theo identity. Không cho người dùng tự khai một tenant ID để mở rộng quyền.

### 14.3. Snapshot và exports

Nếu snapshot/export chứa raw log rows, hãy xem như dữ liệu đã được sao chép ra khỏi luồng query live. Áp dụng retention, access và handling policy riêng.

### 14.4. Redaction

Ẩn cột trong Logs panel không xóa PII khỏi Loki. Redact ở instrumentation/collector/ingestion hoặc tách nguồn và quyền theo policy.

## 15. Quyền chia sẻ và dữ liệu Tempo

Trace có thể chứa span attributes, resource attributes, URL, database statements, baggage và trace IDs.

### 15.1. Link tới trace

Link từ metrics/logs sang Tempo thường truyền trace ID hoặc query context. Link không tự cấp quyền đọc trace; backend vẫn phải authorize.

### 15.2. Traces có thể nhạy cảm hơn metrics

Metrics tổng hợp có thể không chứa PII, nhưng span attributes có thể chứa dữ liệu request chi tiết. Không suy quyền Tempo từ quyền Prometheus.

### 15.3. Public view và snapshot

Trước khi chia sẻ trace visualization, kiểm tra attributes/labels và query results được đưa vào view. Dùng dữ liệu giả lập nếu thử public sharing.

### 15.4. Sampling và retention

Người nhận có thể thấy metrics nhưng không tìm được trace vì sampling/retention hoặc không có quyền. Phân biệt No trace found với access denied và dữ liệu không tồn tại.
## 16. Service accounts và automated sharing

Service accounts có thể dùng cho provisioning, scheduled reports, API integrations hoặc automation. Đây là identity kỹ thuật, không phải cách chia sẻ link cho người dùng.

### 16.1. Least privilege

Cấp token chỉ cho tài nguyên/action cần thiết. Không dùng Admin token cho một job chỉ cần đọc dashboard hoặc provisioning một folder.

### 16.2. Token lifecycle

- Lưu token trong secret manager được tổ chức phê duyệt.
- Đặt owner và mục đích.
- Rotation và revoke theo lịch/policy.
- Không commit token vào dashboard JSON, variables hoặc URLs.
- Kiểm tra job sau khi token hết hạn/revoke.

### 16.3. Report recipients

Nếu service account tạo report rồi gửi qua email/chat, quyền người nhận và dữ liệu trong report là hai việc riêng. Kiểm tra nội dung được render và danh sách recipients; không mặc định recipients cần có quyền Grafana chỉ vì họ nhận được file.

### 16.4. Automation không kế thừa Viewer role của người gửi

Một scheduled job có thể chạy dưới service account riêng với scope khác. Ghi rõ identity thực thi trong log và kiểm tra quyền đó độc lập.

## 17. Ma trận role và chức năng

Bảng sau là **khung kiểm thử**, không phải cam kết mặc định về mọi Grafana editions. Điền expected behavior theo policy và version thực tế trước khi test.

| Chức năng | Viewer | Editor | Admin | Service account |
| --- | --- | --- | --- | --- |
| Mở dashboard được cấp | Thường cần | Thường cần | Theo phạm vi admin | Chỉ nếu API/resource permission cho phép |
| Xem panel/query results | Theo data source access | Theo data source access | Theo data source access | Theo token/data source scope |
| Sửa dashboard | Thường không | Theo folder/dashboard permission | Theo phạm vi admin | Chỉ nếu được cấp |
| Quản lý folder | Thường không | Có thể giới hạn | Theo phạm vi admin | Chỉ nếu được cấp |
| Quản lý data source | Không mặc định | Không mặc định | Theo role/edition | Chỉ nếu được cấp |
| Explore | Tùy permission | Tùy permission | Theo phạm vi admin | Không phải UI identity |
| Public/share settings | Không mặc định | Tùy permission/feature | Theo phạm vi admin | Qua API nếu được cấp |
| Export/report | Tùy permission/feature | Tùy permission | Theo phạm vi admin | Theo API/resource grants |

### 17.1. Điền expected trước khi thử

Không đánh dấu PASS chỉ vì kết quả “có vẻ hợp lý”. Policy owner cần xác định trước từng role có được phép xem, sửa, query hoặc chia sẻ resource nào.

### 17.2. Ghi thực tế riêng

Kết quả có thể khác expected do inheritance, team sync, data source permissions, edition hoặc plugin. Ghi đúng behavior quan sát được và điều tra chênh lệch.

## 18. Thiết kế positive tests và negative tests

Một bộ kiểm thử quyền phải có cả trường hợp được phép và bị từ chối.

### 18.1. Positive test

Viewer Checkout được cấp quyền:

- Mở dashboard Checkout.
- Xem request rate/error rate/p95.
- Mở Logs dashboard nếu được cấp.
- Dùng time range/variables hợp lệ.

Expected: dashboard render và query trả dữ liệu trong scope được phép.

### 18.2. Negative test

Viewer Checkout không được cấp quyền Payments:

- Mở trực tiếp URL dashboard Payments.
- Dùng link từ panel sang Payments.
- Query data source/tenant Payments qua những đường được policy cho phép thử trong lab.
- Mở snapshot/public view chứa dữ liệu Payments nếu policy không cho phép.

Expected: bị từ chối hoặc không nhận dữ liệu Payments. Không dùng tenant production không được cấp phép để thử.

### 18.3. Không coi No data đơn lẻ là authorization

No data có thể do time range, metric chưa tồn tại, labels sai, scrape gap hoặc sampling. Cần kiểm tra deny response/policy/backend logs để phân biệt.

### 18.4. Test cả thay đổi quyền

Sau khi user bị remove khỏi team hoặc dashboard permission bị thu hồi, thử lại bằng identity đó. Kiểm tra session/token behavior theo policy; ghi rõ propagation delay nếu có.

## 19. Ma trận kiểm thử theo identity

| Identity | Resource A | Resource B | Data source A | Data source B | Expected |
| --- | --- | --- | --- | --- | --- |
| Viewer A | View | Deny | Query | Deny | Chỉ xem scope A |
| Viewer B | Deny | View | Deny | Query | Chỉ xem scope B |
| Editor A | Edit A nếu được cấp | Deny | Query A | Deny | Sửa A, không vượt B |
| Admin test | Theo admin scope | Theo admin scope | Theo admin scope | Theo admin scope | Chỉ trong lab/test scope |
| Service account report | API/read scope được cấp | Deny nếu không cấp | Query cần thiết | Deny nếu không cấp | Automation least privilege |
| Anonymous/public | Chỉ public resource | Deny private | Chỉ public data | Deny private | Không mở rộng ngoài công bố |

Đây là mẫu ma trận. Trước khi chạy, thay A/B bằng resources và tenants giả lập hoặc được cấp phép; xác định expected access theo policy cụ thể.

## 20. Test share links theo vai trò

Tạo một link dashboard có variables và time range:

~~~text
/d/checkout-health/checkout-overview?var-environment=production&var-service=checkout&from=now-1h&to=now
~~~

Kiểm tra:

1. Viewer Checkout đã đăng nhập.
2. Viewer Payments đã đăng nhập.
3. Editor đã đăng nhập.
4. Người dùng chưa đăng nhập trong browser private.
5. Người dùng bị thu hồi quyền.

Ghi redirect/login behavior, access denied, dashboard render, panel query outcome, data source/tenant authorization, data links đích và time range/variable values.

### 20.1. Link không cấp quyền

Nếu Viewer Payments không có quyền Checkout, link chứa UID và variables không được biến thành quyền mới. Kết quả mong đợi phụ thuộc policy: deny dashboard, deny folder hoặc chỉ deny datasource query. Phải phân biệt các trạng thái này.

### 20.2. URL cũ sau khi thu hồi quyền

Mở lại URL cũ sau khi revoke. Một link tồn tại trong chat/bookmark không nên giữ quyền nếu authorization được thiết kế đúng. Nếu link là snapshot/public link, đánh giá theo cơ chế thu hồi riêng.

## 21. Test snapshots/public/anonymous theo vai trò

Đây là nhóm kiểm thử riêng vì cách chia sẻ có thể thay đổi nơi dữ liệu được lưu và cách người nhận truy cập.

### 21.1. Snapshot

- Xác định snapshot chứa dữ liệu gì.
- Kiểm tra nơi lưu và expiration nếu hỗ trợ.
- Mở bằng browser/session người nhận.
- Thu hồi/xóa theo cơ chế của deployment.
- Xác minh bản tải xuống/copy đã phát hành được xử lý theo policy.

### 21.2. Public dashboard

- Xác định feature có trong edition/version và đã bật chưa.
- Kiểm tra dashboard/fields/data scope được công bố.
- Mở từ browser chưa đăng nhập.
- Thử data links và variables.
- Thu hồi public access và kiểm tra lại.

### 21.3. Anonymous

- Xác minh anonymous role/organization.
- Kiểm tra folder/dashboard permissions.
- Kiểm tra data source/backend scope.
- Kiểm tra dashboard khác không bị lộ.
- Kiểm tra disable anonymous có hiệu lực.

### 21.4. Embed

- Thử identity hợp lệ và identity không có quyền.
- Kiểm tra SSO/session/CSP/proxy.
- Xác minh iframe không dùng shared session vượt quyền người xem.
- Thử session hết hạn và revoke.

## 22. Kiểm tra quyền với metrics, logs và traces riêng biệt

Một dashboard có thể hiển thị ba signals nhưng quyền truy cập không nhất thiết giống nhau.

| Signal | Data source | Rủi ro dữ liệu | Test |
| --- | --- | --- | --- |
| Metrics | Prometheus-compatible | Labels nội bộ, tenant/service scope | Query scope và tenant policy |
| Logs | Loki-compatible | PII, headers, payload, stack traces | Raw log access và redaction |
| Traces | Tempo-compatible | Span attributes, baggage, trace IDs | Trace search/detail authorization |

### 22.1. Metrics được phép không đồng nghĩa logs được phép

Viewer có thể xem request count tổng hợp nhưng không được đọc raw logs có customer identifiers.

### 22.2. Logs được phép không đồng nghĩa traces được phép

Trace details có thể chứa attributes khác hoặc retention khác. Test data source và backend scope riêng.

### 22.3. Link correlation vẫn phải kiểm tra quyền

Một link từ metrics tới logs/trace chỉ chuyển context. Người dùng cần quyền trên data source đích; trace ID hoặc service name không phải capability cấp quyền.

## 23. Chẩn đoán khi quyền thực tế khác mong đợi

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Viewer không mở dashboard | Folder/dashboard permission | Effective permissions và inheritance |
| Viewer mở dashboard nhưng panel lỗi | Data source permission/backend credential | Query error, datasource access |
| Editor sửa được panel nhưng không sửa data source | Quyền resource khác nhau | RBAC/data source permissions |
| Link mở login liên tục | SSO/cookie/proxy/session | Auth flow và browser settings |
| Link mở dashboard nhưng No data | Time range, variable, backend scope hoặc query | Query Inspector và backend logs |
| Viewer A thấy dữ liệu B | Shared credential/tenant policy quá rộng | Backend auth/tenant enforcement |
| Public link vẫn xem được | Chưa revoke đúng public resource | Sharing settings và link state |
| Snapshot còn dữ liệu cũ | Snapshot là bản copy | Snapshot store/expiration |
| Remove team nhưng user còn quyền | Sync/session/inherited grant | Effective permissions sau sync |
| Anonymous xem được folder riêng | Anonymous role/grants quá rộng | Anonymous config và folder permissions |
| Iframe trắng | Cookie/CSP/proxy/auth | Browser console và SSO |
| Metrics có, logs không | Data source/tenant/retention riêng | Loki permission và labels |
| Service account job truy cập quá rộng | Token scope lớn | Token grants và audit |

### 23.1. Trình tự chẩn đoán

1. Xác định identity thực tế trong request.
2. Xác định Grafana instance/org và role.
3. Xem team membership và resource permissions.
4. Kiểm tra data source permission/access mode.
5. Xem query error/response trong phạm vi được phép.
6. Kiểm tra backend credential/tenant policy.
7. Xác định sharing mode: internal link, snapshot, public, anonymous hay embed.
8. Thử lại bằng một tài khoản kiểm thử khác có scope đã biết.

Không sửa bằng cách cấp Admin ngay lập tức; xác định lớp quyền bị thiếu trước.

## 24. Quy trình cấp quyền và chia sẻ an toàn

1. Xác định người nhận và mục đích.
2. Phân loại dữ liệu trên dashboard: metrics, logs, traces, PII, internal metadata.
3. Chọn cách chia sẻ phù hợp: authenticated link, team/folder grant, snapshot hoặc public mode đã được phê duyệt.
4. Cấp role tối thiểu và data source/backend scope tương ứng.
5. Kiểm tra bằng identity của người nhận hoặc test identity tương đương.
6. Kiểm tra cả dashboard lẫn từng data source.
7. Thử một trường hợp bị từ chối.
8. Ghi owner, thời hạn review và cách revoke.
9. Gửi link qua kênh phù hợp, tránh query string nhạy cảm.
10. Rà soát lại khi user/team, dashboard, datasource hoặc backend policy thay đổi.

## 25. Thu hồi quyền và xử lý vòng đời chia sẻ

Quyền xem dashboard không nên tồn tại lâu hơn nhu cầu.

### 25.1. User chuyển nhóm

Remove quyền team cũ, thêm quyền team mới theo quy trình identity. Kiểm tra effective access sau khi đồng bộ và xác minh không còn quyền cũ qua folder grants trực tiếp.

### 25.2. User rời tổ chức

Disable/revoke identity theo quy trình SSO/IdP và Grafana; kiểm tra tokens, sessions và service accounts riêng. Không chỉ xóa dashboard link đã gửi.

### 25.3. Snapshot/public links

Revoke hoặc xóa link theo cơ chế hỗ trợ. Xác định snapshots/downloads đã được copy ở đâu và chính sách xử lý bản sao. Một bản file đã tải có thể nằm ngoài khả năng thu hồi trực tiếp của Grafana.

### 25.4. Service account

Revoke/rotate token, cập nhật automation owner và xác minh job không còn dùng token cũ. Không chia sẻ token cho người dùng để “mở dashboard”.

## 26. Bằng chứng kiểm thử và báo cáo

Một kết quả kiểm thử có thể tái lập nên ghi:

| Trường | Ví dụ |
| --- | --- |
| Grafana version/edition | Phiên bản và loại license đang test |
| Identity | viewer_checkout_test |
| Role/team | Viewer / Team Checkout |
| Resource | Folder SRE / Checkout, dashboard UID |
| Data source | Prometheus UID và backend tenant test |
| Sharing mode | Authenticated URL |
| Scenario | Mở dashboard A, link sang B |
| Expected | A allowed, B denied |
| Actual | Mã lỗi/trạng thái/render/query |
| Evidence | Screenshot đã làm sạch, log, query result |
| Result | PASS / FAIL / NOT TESTED |
| Limitations | Những đường truy cập chưa kiểm tra |

### 26.1. Không lưu secrets trong bằng chứng

Redact bearer tokens, session cookies, credentials, PII và payload nhạy cảm trước khi đính kèm logs/screenshots vào ticket hoặc PR.

### 26.2. Phân biệt test result và assumption

“Viewer không thấy nút Explore” là observation về UI. “Viewer không thể query data source X” cần một test truy cập và bằng chứng authorization riêng.

## 27. Bài thực hành có hướng dẫn

**Điều kiện:** Grafana lab hoặc organization thử nghiệm được cấp quyền; có thể tạo tối thiểu hai users/teams, hai dashboards và hai data source scopes giả lập. Nếu không có quyền tạo role/data source, dùng một administrator hỗ trợ và chỉ kiểm tra những thao tác được cấp phép. Không thử truy cập tenant production hoặc dữ liệu người khác.

### Phần A — Chuẩn bị identity và resources

1. Tạo/chuẩn bị viewer_alpha, viewer_beta, editor_alpha và admin_test trong lab.
2. Tạo hai teams hoặc grants riêng A/B.
3. Tạo folder/dashboard A và B với dữ liệu giả lập.
4. Tạo hoặc ánh xạ data sources A/B có backend scope tách biệt.
5. Ghi expected permissions trước khi đăng nhập từng user.

### Phần B — Kiểm thử authenticated dashboard link

6. Copy URL dashboard A, có variable/time range.
7. Mở bằng Viewer A và ghi kết quả.
8. Mở cùng URL bằng Viewer B.
9. Mở bằng Editor A và kiểm tra khả năng sửa theo policy.
10. Mở bằng browser private chưa đăng nhập.
11. So dashboard access với data source query outcome.

### Phần C — Kiểm thử share modes

12. Nếu lab hỗ trợ snapshot, tạo snapshot với dữ liệu giả lập.
13. Mở snapshot bằng session người nhận và ghi dữ liệu hiển thị.
14. Nếu lab hỗ trợ public dashboard, bật trên resource test theo policy và thử browser chưa đăng nhập.
15. Nếu có anonymous access, xác định anonymous role và thử folder/data source scope.
16. Nếu embed được dùng, thử iframe dưới Viewer A/B và session hết hạn.
17. Revoke từng chế độ và xác minh link không còn hoạt động theo mong đợi.

### Phần D — Kiểm tra signals và thu hồi

18. Mở panel Prometheus, Loki và Tempo nếu có.
19. Xác minh Viewer A chỉ nhận data scope A theo backend policy.
20. Thử data links sang logs/traces với cùng identity.
21. Remove Viewer A khỏi team/grant theo quy trình lab.
22. Mở lại URL cũ và xác minh quyền đã thu hồi.
23. Kiểm tra service account riêng không bị dùng thay cho user.

### Bảng nghiệm thu

| Tiêu chí | Bằng chứng | Kết quả |
| --- | --- | --- |
| Identity | User/role/team được xác định | PASS / FAIL / NOT TESTED |
| Dashboard A | Viewer A mở đúng scope | PASS / FAIL / NOT TESTED |
| Dashboard B | Viewer A bị chặn nếu không được cấp | PASS / FAIL / NOT TESTED |
| Editor | Chỉ sửa resource được cấp | PASS / FAIL / NOT TESTED |
| Data source A/B | Quyền query riêng được xác minh | PASS / FAIL / NOT TESTED |
| Backend tenant | Credential/policy scope đúng | PASS / FAIL / NOT TESTED |
| Authenticated link | URL không tự cấp quyền | PASS / FAIL / NOT TESTED |
| Snapshot | Dữ liệu công bố và revoke được kiểm tra | PASS / FAIL / NOT TESTED |
| Public/anonymous | Anonymous scope không vượt policy | PASS / FAIL / NOT TESTED |
| Embed | SSO/session/CSP và identity đúng | PASS / FAIL / NOT TESTED |
| Loki/Tempo | Logs/traces được test riêng | PASS / FAIL / NOT TESTED |
| Revocation | User/link/token bị thu hồi theo policy | PASS / FAIL / NOT TESTED |
| Evidence | Có version, identity, expected/actual | PASS / FAIL / NOT TESTED |

## 28. Câu hỏi tự đánh giá

### Câu 1

Gửi một authenticated dashboard URL cho Viewer B có tự cấp quyền xem dashboard không?

**Gợi ý:** Không. Người nhận vẫn cần đăng nhập và được cấp dashboard/folder permissions.

### Câu 2

Viewer xem được dashboard nhưng panel Loki lỗi. Cần kiểm tra gì?

**Gợi ý:** Loki data source permission, backend credential, tenant scope, query và plugin.

### Câu 3

Snapshot khác link dashboard live ở điểm quan trọng nào?

**Gợi ý:** Snapshot có thể chứa bản sao dữ liệu tại thời điểm tạo; không nhất thiết query lại nguồn theo quyền live.

### Câu 4

Vì sao Viewer role không đủ để kết luận effective permissions?

**Gợi ý:** Team, folder/dashboard grants, custom RBAC và data source permissions có thể thay đổi quyền thực tế.

### Câu 5

Anonymous access có thể làm gì?

**Gợi ý:** Gắn người chưa đăng nhập với một role/organization đã cấu hình; phải kiểm tra scope thực tế.

### Câu 6

Iframe có cấp quyền nếu user không được xem dashboard không?

**Gợi ý:** Không. Embed là cách trình bày; authentication/authorization vẫn cần.

### Câu 7

Backend có luôn biết Viewer nào gửi query qua Grafana không?

**Gợi ý:** Không nếu Grafana dùng shared backend credential; cần xác minh identity propagation.

### Câu 8

No data có chứng minh quyền bị từ chối không?

**Gợi ý:** Không. Có thể do time range, label, retention hoặc scrape gap.

### Câu 9

Vì sao cần kiểm tra snapshot/public links sau khi user bị remove khỏi team?

**Gợi ý:** Chúng có thể có lifecycle và access path riêng, không phụ thuộc hoàn toàn vào folder permission live.

### Câu 10

Điều gì chứng minh một Viewer chỉ đọc được tenant A?

**Gợi ý:** Positive test A và negative test B bằng identity thực tế, với backend tenant policy và bằng chứng deny.

## 29. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Test bằng Admin rồi kết luận Viewer được phép | Bỏ qua permission khác biệt | Dùng identity/role thực tế |
| Chỉ xem tên Viewer/Editor | Bỏ sót team/folder/RBAC grants | Kiểm tra effective permissions |
| Gửi URL và nghĩ người nhận có quyền | Link không grant access | Cấp quyền resource phù hợp |
| Dashboard mở được nên kết luận datasource được phép | Panel có thể bị deny | Test từng data source |
| Metrics chạy nên kết luận logs/traces chạy | Quyền và retention khác nhau | Kiểm thử từng signal |
| Dùng hidden variable làm tenant boundary | Có thể query tenant khác | Backend enforcement |
| Bật anonymous để sửa lỗi share | Mở rộng phạm vi truy cập | Sửa đúng grants/SSO |
| Chia sẻ snapshot mà không review dữ liệu | Copy dữ liệu nhạy cảm | Review payload và lifecycle |
| Embed iframe với shared admin session | Vượt quyền người xem | Identity mapping/least privilege |
| Token service account dùng chung | Khó audit và scope quá rộng | Token riêng, owner và rotation |
| Remove user khỏi team nhưng không test lại | Quyền cũ có thể còn qua grants khác | Recheck effective access |
| Coi No data là deny | Chẩn đoán sai | Xem auth/backend logs và query |
| Không thu hồi public link | Dữ liệu vẫn được công bố | Revoke và xác minh |
| Chỉ kiểm tra folder, bỏ dashboard permission | Access ngoài dự kiến | Review toàn bộ resource grants |
| Không phân biệt Org Admin và Server Admin | Cấp sai phạm vi | Xác minh role theo edition |

## 30. Checklist trước khi bàn giao

- [ ] Identity, organization và Grafana version/edition được ghi rõ.
- [ ] Viewer/Editor/Admin expectations được định nghĩa trước test.
- [ ] Team memberships và effective permissions được kiểm tra.
- [ ] Folder/dashboard permission và inheritance được rà soát.
- [ ] Data source access được test riêng với dashboard view.
- [ ] Backend credential và tenant/resource scope được xác minh.
- [ ] Shared credential không rộng hơn nhu cầu.
- [ ] Explore/Inspect/API paths được đánh giá theo quyền thực tế.
- [ ] Authenticated URL không bị nhầm là quyền truy cập.
- [ ] Snapshot payload và lifecycle được review nếu sử dụng.
- [ ] Public/anonymous access chỉ bật theo policy.
- [ ] Embed không dùng shared identity vượt quyền.
- [ ] Prometheus, Loki và Tempo được kiểm tra độc lập.
- [ ] Hidden variables/fields không bị dùng làm security boundary.
- [ ] Positive và negative tests có kết quả bằng chứng.
- [ ] No data được phân biệt với access denied.
- [ ] Team removal/user disable được kiểm tra sau revoke.
- [ ] Service account có owner, least privilege và rotation.
- [ ] URLs/logs/screenshots không lộ secrets hoặc PII.
- [ ] Public links, snapshots và tokens có quy trình thu hồi.
- [ ] Report ghi rõ PASS/FAIL/NOT TESTED và giới hạn.

## 31. Tài liệu tham khảo

- [Grafana: Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/) — cấp quyền xem/sửa dashboard.
- [Grafana: Access control and RBAC](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/) — roles, permissions và resource access.
- [Grafana: Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/) — quản lý data sources và quyền liên quan theo edition/version.
- [Grafana: Share dashboards and panels](https://grafana.com/docs/grafana/latest/dashboards/share-dashboards-panels/) — authenticated links, snapshots và sharing modes.
- [Grafana: Public dashboards](https://grafana.com/docs/grafana/latest/dashboards/share-dashboards-panels/public-dashboards/) — public dashboard capabilities và giới hạn theo deployment.
- [Grafana: Configure authentication](https://grafana.com/docs/grafana/latest/setup-grafana/configure-security/configure-authentication/) — authentication options và identity.
- [Grafana: Service accounts](https://grafana.com/docs/grafana/latest/administration/service-accounts/) — token lifecycle và service identities.
- [Grafana Loki: Multi-tenancy](https://grafana.com/docs/loki/latest/operations/multi-tenancy/) — tenant request model.
- [Prometheus: Security model](https://prometheus.io/docs/operating/security/) — trách nhiệm bảo vệ Prometheus endpoints.
- [Grafana Tempo: Security](https://grafana.com/docs/tempo/latest/operations/security/) — bảo vệ trace backend.

Menu, quyền chi tiết và sharing modes có thể khác giữa Grafana OSS, Enterprise, Cloud, version và plugin. Hãy dùng tài liệu đúng edition/version đang triển khai. Các user, teams, tenant IDs và dashboards trong bài là ví dụ lab, không phải cấu hình production đã được kiểm chứng.

## 32. Ghi nhớ

**Một link không tự cấp quyền, một role name không mô tả hết quyền hiệu lực, và một dashboard mở được không chứng minh mọi data source đều được phép query.** Kiểm thử phải dùng identity thật hoặc test identity có grants tương đương, xem quyền ở organization/team/folder/dashboard, rồi xác minh data source và backend tenant scope riêng.

Authenticated links, snapshots, public dashboards, anonymous access và iframe có những đường chia sẻ khác nhau. Snapshot có thể lưu bản sao dữ liệu; public/anonymous có thể bỏ yêu cầu đăng nhập trong phạm vi cấu hình; embed vẫn cần authentication và authorization. Hãy kiểm tra cả khả năng thu hồi, dữ liệu đã sao chép và token automation.

Một bộ kiểm thử đáng tin cậy luôn có **positive test** cho dữ liệu được phép và **negative test** cho dữ liệu không được phép, thực hiện bằng các vai trò thực tế, trên dữ liệu lab được cấp phép. Ghi expected/actual, Grafana edition/version, data source, sharing mode và giới hạn chưa kiểm tra. Chỉ khi quyền được xác minh ở đúng lớp thực thi mới có thể kết luận việc chia sẻ dashboard an toàn.
