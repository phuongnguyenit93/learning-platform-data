# Kiểm soát liên kết truy vấn và bảng theo dõi được chia sẻ

Liên kết đến truy vấn và dashboard giúp đội vận hành chuyển nhanh từ một cảnh báo sang bằng chứng cần điều tra. Tuy nhiên, một URL có thể mang theo bộ lọc tenant, tên khách hàng, mã giao dịch, truy vấn nội bộ hoặc token truy cập. Dashboard được chia sẻ rộng có thể tiết lộ dữ liệu, cấu trúc hệ thống và trạng thái bảo mật cho người không cần biết. Việc cấp quyền xem dashboard cũng có thể vô tình cho phép truy vấn datasource bằng một danh tính có phạm vi rộng hơn người xem.

Trong **DEVOPS_ALERTING_STRATEGY**, liên kết truy vấn và dashboard là một phần của đường truyền cảnh báo và quy trình xử lý sự cố. Chúng cần đủ ngữ cảnh để người trực hành động, đồng thời tuân thủ nguyên tắc quyền tối thiểu, phân tách tenant, bảo vệ dữ liệu và khả năng kiểm toán. Bài này hướng dẫn phân loại dữ liệu, kiểm soát quyền truy cập, tạo liên kết an toàn, chia sẻ dashboard nội bộ hoặc bên ngoài, quản lý biến truy vấn và export, theo dõi audit log và thu hồi quyền khi nhu cầu kết thúc.

## 1. Xác định rủi ro trước khi chia sẻ

Một dashboard không chỉ là hình ảnh biểu đồ. Nó có thể cho biết dịch vụ nào đang chạy, nơi đặt hạ tầng, mức tải, tên dependency, topology, sự cố đang diễn ra và dữ liệu của người dùng. Một truy vấn được lưu có thể chứa điều kiện lọc hoặc cách kết hợp dữ liệu mà người xem không nên biết.

Các rủi ro thường gặp:

- Người không có quyền xem dữ liệu vẫn mở được dashboard qua liên kết.
- Dashboard dùng datasource credential có quyền đọc rộng, khiến người xem gián tiếp truy cập nhiều dữ liệu hơn dự kiến.
- URL chứa token, email, customer ID hoặc query text và bị ghi vào browser history, proxy log hay hệ thống analytics.
- Dashboard chia sẻ công khai hoặc link không hết hạn bị chuyển tiếp ra ngoài tổ chức.
- Bộ lọc dashboard bị hiểu nhầm là cơ chế phân quyền, trong khi người xem có thể sửa query hoặc tham số.
- Export CSV/PDF hoặc snapshot lưu dữ liệu nhạy cảm ngoài hệ thống kiểm soát.
- Người dùng rời nhóm nhưng vẫn giữ quyền qua link, team cũ hoặc service account.

Cần xem cả dashboard, truy vấn, datasource, URL, quyền chia sẻ và bản export như một chuỗi tài sản cần được bảo vệ.

## 2. Phân loại dữ liệu trong dashboard và truy vấn

Trước khi cấp quyền, xác định dashboard chứa loại dữ liệu nào và ai có nhu cầu sử dụng.

| Mức dữ liệu | Ví dụ | Cách chia sẻ |
|---|---|---|
| Công khai đã được duyệt | Số liệu uptime tổng hợp đã loại bỏ chi tiết nội bộ | Có thể công bố qua kênh được phê duyệt |
| Nội bộ thông thường | Tỷ lệ lỗi theo service, latency theo region | Chỉ người dùng nội bộ có nhu cầu công việc |
| Nhạy cảm vận hành | Tên host nội bộ, topology, endpoint, cấu hình triển khai | Giới hạn cho đội vận hành và owner liên quan |
| Nhạy cảm nghiệp vụ | Tenant, customer ID, đơn hàng, doanh thu chi tiết | Phân quyền theo vai trò và phạm vi nghiệp vụ |
| Bí mật xác thực | API key, token, password, private key | Không đưa vào dashboard, URL, query result hoặc export |

Một dashboard có thể trộn nhiều mức dữ liệu. Khi đó, phân quyền theo mức nhạy cảm cao nhất hoặc tách thành các dashboard khác nhau. Không dựa vào tên dashboard như “General” hay “Team View” để kết luận dữ liệu an toàn.

Nên có owner cho từng dashboard và query quan trọng. Owner xác nhận mục đích, phân loại, người dùng dự kiến, thời hạn chia sẻ và cách xử lý khi dữ liệu thay đổi mức nhạy cảm.

## 3. Áp dụng quyền tối thiểu và phân tách vai trò

Quyền truy cập nên cấp theo nhóm công việc thay vì chia sẻ trực tiếp cho từng cá nhân một cách tùy tiện. Các vai trò thường gặp:

- **Viewer:** xem dashboard đã được cấp quyền.
- **Editor:** sửa dashboard, panel và query trong phạm vi được giao.
- **Admin/Owner:** quản lý quyền, datasource hoặc cấu hình tổ chức theo trách nhiệm.
- **Service identity:** danh tính máy dùng để chạy truy vấn hoặc tích hợp; cần scope riêng và có owner.

Không phải nền tảng nào cũng dùng đúng các tên vai trò này. Cần ánh xạ sang quyền thực tế của hệ thống đang dùng.

Nguyên tắc:

- Chỉ cấp quyền cần thiết cho nhiệm vụ.
- Dùng nhóm SSO/identity provider để quản lý thành viên.
- Hạn chế quyền Editor và Admin.
- Không dùng tài khoản cá nhân làm datasource credential dùng chung.
- Tách danh tính đọc dữ liệu khỏi danh tính có quyền ghi hoặc quản trị.
- Định kỳ rà soát quyền và xóa quyền không còn cần thiết.
- Có quy trình cấp quyền khẩn cấp với thời hạn và audit trail.

Người cần xem biểu đồ không nhất thiết cần sửa query; người cần sửa dashboard không nhất thiết cần quản trị datasource.

## 4. Phân quyền ở nhiều lớp

Một dashboard an toàn cần kiểm soát nhiều lớp cùng lúc:

1. **Identity:** xác thực người dùng, ưu tiên SSO và MFA theo chính sách tổ chức.
2. **Organization/workspace:** giới hạn người dùng trong đúng tổ chức hoặc workspace.
3. **Folder/project:** nhóm dashboard theo service, domain hoặc mức nhạy cảm.
4. **Dashboard/report:** quyền xem, sửa, chia sẻ và quản trị.
5. **Datasource:** quyền truy vấn nguồn dữ liệu và phạm vi dữ liệu mà datasource identity có thể đọc.
6. **Data layer:** row-level security, tenant isolation, column masking hoặc policy tương đương.
7. **Export/share:** quyền tải dữ liệu, tạo snapshot và phát hành liên kết.

Quyền ở lớp giao diện không thay thế kiểm soát ở data layer. Nếu dashboard ẩn một tenant bằng filter nhưng datasource account vẫn có thể đọc tất cả tenant, người có quyền sửa query có thể bỏ filter. Phân tách tenant phải được thực thi tại nguồn dữ liệu hoặc lớp truy vấn được tin cậy.

## 5. Không coi dashboard filter là ranh giới bảo mật

Bộ lọc dashboard giúp người dùng chọn service, region, environment hoặc khoảng thời gian. Chúng chủ yếu phục vụ trải nghiệm và phân tích.

Ví dụ dashboard có biến tenant:

~~~text
tenant = customer-a
environment = production
region = ap-southeast-1
~~~

Nếu query chỉ thêm điều kiện tenant từ biến dashboard, người dùng có thể thay đổi biến thành tenant khác hoặc sửa query nếu có quyền chỉnh sửa. Điều đó không chứng minh người dùng được phép xem tenant đó.

Các biện pháp cần có:

- Enforce quyền tenant tại database, warehouse hoặc API.
- Dùng row-level security dựa trên danh tính đã xác thực.
- Không tin giá trị tenant do browser gửi lên nếu backend chưa kiểm tra.
- Tách datasource hoặc credential theo tenant khi mô hình rủi ro yêu cầu.
- Kiểm thử bằng tài khoản thuộc tenant khác để xác nhận không thể truy cập chéo.
- Kiểm tra query export và API endpoint, không chỉ giao diện dashboard.

Bộ lọc là cách thu hẹp kết quả hiển thị; authorization phải được xác minh ở mỗi request có thể truy cập dữ liệu.

## 6. Bảo vệ datasource credential

Dashboard có thể chạy query bằng credential do server lưu, bằng credential của người dùng hoặc theo cơ chế proxy của nền tảng. Cần hiểu rõ mô hình thực tế vì nó quyết định người xem có thể truy cập dữ liệu nào.

Thực hành an toàn:

- Dùng credential riêng cho từng datasource hoặc nhóm workload.
- Ưu tiên read-only cho dashboard và truy vấn quan sát.
- Scope quyền theo schema, database, bucket hoặc project cần thiết.
- Không cấp quyền ghi, DDL hoặc quản trị nếu chỉ cần đọc metric.
- Lưu secret trong secret manager hoặc cơ chế quản lý bí mật được phê duyệt.
- Không nhúng credential vào dashboard JSON, URL, query text hoặc biến template.
- Xoay vòng secret và thu hồi credential khi owner hoặc integration thay đổi.
- Theo dõi truy vấn bất thường và lỗi xác thực.

Nếu nền tảng dùng một service account chung cho nhiều người xem, cần kiểm soát kỹ quyền dashboard và data source vì truy vấn có thể chạy với quyền của service account đó. Không giả định Viewer luôn chỉ nhìn thấy dữ liệu mà danh tính cá nhân của họ được phép đọc.

## 7. Tạo liên kết truy vấn với ngữ cảnh tối thiểu

Một link từ alert đến dashboard nên giúp người trực mở đúng service, environment, region và khoảng thời gian liên quan. Nó không cần chứa bí mật hoặc toàn bộ dữ liệu của sự cố.

Ví dụ annotation:

~~~yaml
annotations:
  summary: "Tỷ lệ lỗi checkout tăng cao"
  description: "Kiểm tra SLI và dependency của checkout tại production."
  dashboard_url: "https://monitoring.example/d/checkout-health?var-service=checkout&var-environment=production"
  runbook_url: "https://runbooks.example/checkout/error-rate"
~~~

Đây là URL minh họa. Khi triển khai, xác nhận nền tảng dashboard có hỗ trợ cú pháp biến và kiểm tra quyền ở phía server.

Một liên kết tốt thường chứa:
- Dashboard ID hoặc slug ổn định.
- Bộ lọc không nhạy cảm, có giá trị được phép.
- Khoảng thời gian phù hợp với alert nếu nền tảng hỗ trợ.
- Environment/region/service cần thiết để định vị.
- Không có token, password, query result hoặc dữ liệu cá nhân.

Nếu cần mở đúng panel, dùng panel ID hoặc deep link do nền tảng tạo. Không tự ghép URL từ dữ liệu alert chưa được kiểm tra.

## 8. Tránh rò rỉ dữ liệu qua URL

URL có thể xuất hiện trong nhiều nơi ngoài trình duyệt của người nhận:

- Browser history và bookmark.
- Reverse proxy, load balancer và web server access log.
- Hệ thống analytics hoặc error reporting.
- Chat message preview và link unfurl.
- Email gateway và hệ thống lưu trữ notification.
- Referrer header khi người dùng mở trang khác.
- Ticket, incident timeline và audit event.

Vì vậy, không đặt secret hoặc dữ liệu nhạy cảm vào query string hay path. HTTPS bảo vệ dữ liệu khi truyền, nhưng không ngăn URL bị ghi lại ở các hệ thống đầu cuối.

Nếu URL cần mang theo tham số nhạy cảm, xem lại thiết kế để chuyển dữ liệu qua phiên đã xác thực hoặc server-side state. Với liên kết tạm thời, dùng token có scope hẹp, thời hạn ngắn, có thể thu hồi và không cho phép truy cập rộng hơn mục đích. Không dùng token bearer dài hạn trong URL.

## 9. Kiểm soát query parameter và dashboard variables

Biến dashboard thường được đưa vào query để lọc service, cluster, region hoặc tenant. Nếu ghép chuỗi trực tiếp vào SQL hoặc ngôn ngữ truy vấn, đầu vào có thể làm thay đổi ý nghĩa truy vấn.

Với SQL, dùng parameterized query hoặc bind variable:

~~~sql
SELECT
  service,
  COUNT(*) AS failed_requests
FROM request_events
WHERE environment = :environment
  AND service = :service
  AND event_time >= :start_time
  AND event_time < :end_time
GROUP BY service;
~~~

Các tham số phải được truyền qua cơ chế binding của driver hoặc datasource. Không tự nối chuỗi giá trị từ URL vào câu SQL.

Với biến có tập giá trị hữu hạn như environment, dùng allowlist ở server. Với tên cột, schema hoặc sort direction, thường không thể bind như một value thông thường; cần ánh xạ từ lựa chọn được cho phép sang identifier đã định nghĩa trước.

Đối với PromQL hoặc ngôn ngữ truy vấn metric:
- Giới hạn label values theo danh mục đã biết.
- Escape đúng cú pháp regex khi nền tảng hỗ trợ templating.
- Không cho phép người dùng tự nhập selector tùy ý nếu không cần.
- Giới hạn query range, step và số series trả về.
- Kiểm soát quyền truy vấn ở datasource, không chỉ ở dashboard.

## 10. Chia sẻ dashboard nội bộ

Chia sẻ nội bộ nên ưu tiên nhóm identity được quản lý tập trung. Ví dụ:

| Nhóm | Quyền đề xuất | Phạm vi |
|---|---|---|
| Service on-call | Viewer | Dashboard vận hành của service được trực |
| Service owner | Editor | Dashboard và query của service sở hữu |
| Reliability/platform | Viewer hoặc Editor theo nhiệm vụ | Dashboard nền tảng liên quan |
| Security/audit | Viewer giới hạn | Dashboard kiểm soát và audit đã được duyệt |
| Organization admin | Admin | Quản trị theo trách nhiệm chính thức |

Nên đặt dashboard trong folder/project có quyền kế thừa rõ ràng. Tránh cấp quyền rộng ở folder cha rồi cố thu hẹp ở từng dashboard nếu nền tảng không hỗ trợ deny override đúng như mong đợi.

Trước khi chia sẻ, kiểm tra bằng tài khoản đại diện cho từng nhóm. Xác nhận người xem chỉ mở được dashboard và dữ liệu thuộc phạm vi của họ; người không thuộc nhóm không thể mở bằng URL trực tiếp.

## 11. Chia sẻ với đối tác hoặc người ngoài tổ chức

Chia sẻ ngoài tổ chức có rủi ro cao hơn vì danh tính, thiết bị và chính sách lưu trữ nằm ngoài phạm vi quản trị trực tiếp.

Trước khi cấp quyền:
1. Xác định mục đích và dữ liệu tối thiểu đối tác cần xem.
2. Có owner nội bộ và phê duyệt theo chính sách.
3. Ưu tiên tài khoản guest được quản lý, SSO hoặc cơ chế liên kết danh tính có kiểm soát.
4. Tách dashboard external khỏi dashboard vận hành nội bộ.
5. Loại bỏ hostname, topology, tenant khác, dữ liệu cá nhân và thông tin bảo mật không cần thiết.
6. Đặt ngày hết hạn và lịch rà soát quyền.
7. Xác định cách thu hồi quyền và xử lý bản export đã tải xuống.
8. Theo dõi truy cập và tải dữ liệu nếu nền tảng hỗ trợ.

Không bật public dashboard hoặc anonymous link chỉ để tránh thao tác tạo tài khoản. Nếu nền tảng có tính năng public sharing, cần đánh giá riêng phạm vi dữ liệu, khả năng index/cache, thời hạn và khả năng thu hồi trước khi bật.

## 12. Phân biệt dashboard link, snapshot và export

Các hình thức chia sẻ có đặc tính khác nhau:

| Hình thức | Người nhận có thể làm gì | Rủi ro chính |
|---|---|---|
| Authenticated dashboard link | Truy cập dashboard theo quyền hiện tại | Quyền quá rộng hoặc link bị chuyển tiếp |
| Query/deep link | Mở dashboard với bộ lọc hoặc query context | Lộ tham số và dữ liệu qua URL/log |
| Snapshot | Xem trạng thái dashboard được chụp tại một thời điểm | Dữ liệu có thể tồn tại ngoài hệ thống và khó thu hồi |
| CSV/Excel export | Tải dữ liệu chi tiết về thiết bị | Sao chép, lưu trữ và chia sẻ ngoài kiểm soát |
| PDF/image export | Chia sẻ bản trình bày tĩnh | Lộ thông tin trong biểu đồ, chú giải hoặc metadata |
| Public/anonymous link | Người có link có thể xem theo cấu hình nền tảng | Link bị phát tán và không gắn danh tính |

Snapshot không nhất thiết kế thừa quyền của dashboard gốc. Export đã tải xuống cũng không thể bị thu hồi bằng cách xóa quyền dashboard. Cần kiểm tra chính sách riêng của từng hình thức chia sẻ.

## 13. Kiểm soát export và dữ liệu tải xuống

Dashboard có thể được bảo vệ tốt nhưng export vẫn tạo bản sao dữ liệu ngoài hệ thống. Một file CSV chứa tenant, email, transaction ID hoặc chi tiết sự cố có thể trở thành dữ liệu nhạy cảm trên laptop, email hoặc cloud drive.

Các kiểm soát cần cân nhắc:

- Chỉ cho export khi công việc thực sự cần.
- Giới hạn số dòng, thời gian truy vấn và cột được phép.
- Mask hoặc loại bỏ PII và secret.
- Ghi audit event cho thao tác export.
- Áp dụng phân loại và retention cho file được tải xuống.
- Dùng kho lưu trữ được quản lý nếu cần chia sẻ file.
- Không gửi export nhạy cảm qua chat/email cá nhân.
- Kiểm tra snapshot và PDF có chứa hidden panel, tooltip hoặc chú giải nhạy cảm không.

Nếu dữ liệu cần được phân tích lâu dài, nên cung cấp một dataset đã được kiểm duyệt và quyền truy cập có kiểm soát thay vì gửi file thủ công lặp đi lặp lại.

## 14. Giới hạn quyền sửa dashboard và truy vấn

Quyền sửa có thể cho phép thay đổi datasource, query, link, biến hoặc panel. Một thay đổi nhỏ có thể khiến dashboard hiển thị dữ liệu ngoài phạm vi, tăng tải datasource hoặc làm hỏng liên kết trong alert.

Nên:
- Chỉ cấp Editor cho owner và người duy trì.
- Dùng review/version history nếu nền tảng hỗ trợ.
- Ghi nhận ai thay đổi query, datasource, permission hoặc sharing setting.
- Dùng dashboard template đã kiểm tra cho service mới.
- Tách quyền quản trị datasource khỏi quyền sửa dashboard.
- Có quy trình review trước khi thay đổi dashboard dùng trong incident response.
- Kiểm tra link và query sau khi đổi metric, label hoặc schema.

Dashboard quan trọng nên có owner nhóm thay vì phụ thuộc một cá nhân. Khi người tạo rời tổ chức, quyền sở hữu và quy trình cập nhật vẫn phải tiếp tục.

## 15. Bảo vệ liên kết trong alert, ticket và chat

Alert annotation thường chứa dashboard URL và runbook URL. Các liên kết này được sao chép qua paging platform, email, chat và ticket. Vì vậy, quyền truy cập phải nhất quán ở tất cả các nơi.

Thực hành tốt:
- Dùng URL ổn định tới dashboard đã xác thực.
- Không nhúng bearer token hoặc password.
- Không đưa customer identifier hay transaction detail vào URL nếu không cần.
- Dùng label service/environment/region đã chuẩn hóa.
- Kiểm tra link preview và unfurl có thể truy cập metadata gì.
- Không tạo link cho phép bỏ qua SSO hoặc quyền datasource.
- Khi receiver bên ngoài tổ chức nhận alert, chỉ gửi summary và link đã được phê duyệt.
- Kiểm tra runbook/dashboard link còn hoạt động sau khi đổi folder hoặc dashboard ID.

Một người nhận được alert không tự động có quyền xem mọi dashboard được liên kết. Nếu quyền không đủ, notification nên hướng dẫn cách yêu cầu access theo quy trình thay vì gắn dữ liệu nhạy cảm trực tiếp vào alert.

## 16. Kiểm soát query cost và khả năng gây ảnh hưởng hệ thống

Một query được chia sẻ rộng có thể được chạy bởi nhiều người cùng lúc. Query range quá dài, regex không giới hạn, cardinality cao hoặc join lớn có thể làm quá tải datasource và ảnh hưởng chính hệ thống giám sát.

Các biện pháp:
- Đặt giới hạn thời gian truy vấn và số điểm dữ liệu.
- Dùng recording rule cho phép tổng hợp thường xuyên.
- Giới hạn số series và cardinality.
- Tránh wildcard rộng khi không cần.
- Dùng query timeout và concurrency limit.
- Theo dõi query duration, error rate và resource usage.
- Cache kết quả nếu phù hợp với freshness requirement.
- Tách dashboard overview khỏi dashboard điều tra chi tiết.

Không để một dashboard được chia sẻ toàn tổ chức chạy truy vấn thô tốn kém mỗi vài giây. Kiểm thử tải và đặt refresh interval phù hợp với mục đích sử dụng.

## 17. Audit log và rà soát quyền định kỳ

Cần có khả năng trả lời ai đã xem, sửa, chia sẻ hoặc export dữ liệu ở mức nền tảng hỗ trợ. Audit log có thể bao gồm:

- Đăng nhập và truy cập dashboard.
- Thay đổi folder, dashboard và datasource permissions.
- Tạo, sửa hoặc xóa public link/snapshot.
- Sửa query, biến và datasource.
- Tải CSV/PDF hoặc export dữ liệu.
- Tạo service account, thay đổi credential và token.
- Thay đổi group membership hoặc owner.

Không phải nền tảng nào cũng ghi nhận mọi lần xem dashboard. Cần ghi rõ giới hạn audit và bổ sung log ở proxy, identity provider hoặc data source khi cần.

Rà soát định kỳ:
1. So sánh thành viên nhóm với danh sách nhân sự/đối tác hiện tại.
2. Kiểm tra dashboard không còn owner hoặc không có lượt sử dụng.
3. Xác nhận external share còn mục đích và chưa hết hạn.
4. Rà soát quyền Editor/Admin.
5. Kiểm tra service account và datasource credential.
6. Thu hồi link, token và quyền không còn cần thiết.
7. Lưu bằng chứng review và người phê duyệt.

## 18. Thu hồi quyền và xử lý khi liên kết bị lộ

Khi một người chuyển nhóm, rời tổ chức hoặc link bị phát tán, cần thu hồi quyền theo đúng lớp:

- Xóa thành viên khỏi nhóm identity hoặc thu hồi guest access.
- Thu hồi quyền folder/dashboard và quyền datasource tương ứng.
- Disable public link hoặc snapshot nếu nền tảng hỗ trợ.
- Revoke token hoặc credential đã bị lộ; xoay secret khi cần.
- Kiểm tra access log để xác định phạm vi truy cập.
- Đánh giá dữ liệu đã export và quy trình xử lý bản sao.
- Cập nhật incident record và thông báo theo chính sách.

Xóa một dashboard link khỏi chat không thu hồi quyền truy cập ở server. Tương tự, đổi password datasource không tự động xóa các file CSV đã tải xuống. Cần xử lý cả quyền trực tuyến và bản sao dữ liệu đã được tạo.

Nếu link chứa token dài hạn, coi token đó là credential bị lộ. Thu hồi token và kiểm tra log sử dụng, không chỉ thay đổi URL hiển thị.

## 19. Kiểm thử phân quyền và chia sẻ an toàn

Trước khi đưa dashboard vào sử dụng, kiểm thử bằng các danh tính đại diện:

| Kịch bản | Kết quả mong đợi | Bằng chứng |
|---|---|---|
| Viewer thuộc team được cấp quyền | Mở dashboard đúng phạm vi | Login và dashboard access |
| Viewer không thuộc team | Bị từ chối | Access denied |
| User tenant A thử xem dữ liệu tenant B | Không đọc được dữ liệu tenant B | Row-level authorization test |
| Viewer sửa query parameter tenant | Backend vẫn giới hạn theo danh tính | Data-layer policy |
| User không có quyền datasource mở deep link | Không truy cập được dữ liệu | Datasource authorization |
| URL bị sao chép sang trình duyệt chưa đăng nhập | Yêu cầu xác thực | SSO/session control |
| Public link bị disable | Link cũ không còn truy cập | Revocation test |
| Snapshot được chia sẻ | Chỉ người được phép xem và không có dữ liệu vượt scope | Snapshot access test |
| Export dữ liệu nhạy cảm | Bị chặn hoặc được audit theo policy | Export log |
| Token bị revoke | Link/API dùng token cũ thất bại | Token revocation test |
| Người dùng rời nhóm | Quyền được thu hồi theo SLA | Identity sync/access review |
| Dashboard query quá nặng | Timeout/limit bảo vệ datasource | Query metrics |

Nên kiểm tra cả giao diện, API và datasource. Một dashboard không hiển thị nút export chưa chứng minh API export bị chặn; một filter ẩn tenant cũng chưa chứng minh data layer ngăn truy cập chéo.

## 20. Runbook khi phát hiện link hoặc dashboard chia sẻ sai phạm vi

Khi phát hiện liên kết truy vấn hoặc dashboard có thể truy cập ngoài phạm vi:

1. Ghi URL, dashboard ID, owner, loại chia sẻ và thời điểm phát hiện.
2. Xác định dữ liệu và tenant có thể bị lộ.
3. Xác minh link yêu cầu xác thực hay là public/anonymous.
4. Kiểm tra token, query parameter, snapshot và export liên quan.
5. Tạm dừng public share hoặc thu hồi link theo quy trình incident.
6. Thu hồi credential/token nếu xuất hiện trong URL hoặc log.
7. Kiểm tra access/audit log và phạm vi người đã truy cập.
8. Xác định file export hoặc snapshot đã được tạo và nơi lưu trữ.
9. Sửa permission tại identity, folder, dashboard, datasource và data layer.
10. Kiểm thử lại bằng user được phép và user không được phép.
11. Lưu bằng chứng, đánh giá tác động và thông báo theo chính sách.
12. Rà soát các dashboard/link tương tự để ngăn lỗi lặp lại.

Nếu nghi ngờ dữ liệu nhạy cảm đã bị truy cập trái phép, xử lý theo quy trình security incident của tổ chức. Không chỉ đổi tên dashboard hoặc tạo URL mới rồi coi vấn đề đã được giải quyết.

## 21. Checklist trước khi chia sẻ liên kết truy vấn và dashboard

- [ ] Dashboard có owner, mục đích và phân loại dữ liệu rõ ràng.
- [ ] Người xem được xác thực qua cơ chế phù hợp, ưu tiên SSO.
- [ ] Quyền Viewer/Editor/Admin được cấp theo least privilege.
- [ ] Folder, dashboard và datasource permissions đã được kiểm tra cùng nhau.
- [ ] Row-level/tenant isolation được thực thi tại data layer.
- [ ] Dashboard filters không được dùng làm ranh giới bảo mật.
- [ ] URL không chứa token, password, PII hoặc query result nhạy cảm.
- [ ] Query parameters được validate và truy vấn dùng parameter binding/allowlist.
- [ ] External sharing có phê duyệt, owner và thời hạn.
- [ ] Public link/snapshot được đánh giá và tắt nếu không cần.
- [ ] Export có kiểm soát, masking, audit và retention.
- [ ] Query cost, timeout, concurrency và cardinality được giới hạn.
- [ ] Audit log và lịch access review được xác định.
- [ ] Có quy trình thu hồi quyền, link và credential.
- [ ] Đã kiểm thử bằng user được phép, user không được phép và tenant khác.

Liên kết truy vấn và dashboard chỉ hữu ích khi người nhận đúng có thể mở đúng dữ liệu cần thiết. Phân quyền phải được thực thi từ danh tính đến datasource và data layer; URL phải giữ ngữ cảnh vừa đủ mà không mang bí mật; snapshot và export phải có vòng đời riêng; audit và thu hồi quyền phải hoạt động xuyên suốt. Khi các lớp kiểm soát này được thiết kế cùng đường truyền cảnh báo, dashboard hỗ trợ phản ứng nhanh mà không mở rộng quyền truy cập ngoài nhu cầu vận hành.
