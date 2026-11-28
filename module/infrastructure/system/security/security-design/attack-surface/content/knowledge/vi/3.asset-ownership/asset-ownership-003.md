# API asset

API asset (tài sản API) là một giao diện lập trình ứng dụng cùng các thành phần và thông tin cần thiết để xác định, vận hành, bảo vệ và quản lý vòng đời của giao diện đó. Tài sản API không chỉ là một URL hay một tập endpoint. Nó còn bao gồm phiên bản API, giao thức, phương thức xác thực, danh tính được phép gọi, dữ liệu được trao đổi, gateway hoặc proxy trung gian, dịch vụ phía sau, chủ sở hữu và các ràng buộc vận hành.

Trong quản trị attack surface, API cần được xem như tài sản có thể bị phát hiện, phân loại, gán trách nhiệm và theo dõi thay đổi. Một API có thể mở ra điểm vào cho người dùng Internet, ứng dụng di động, đối tác, workload nội bộ hoặc hệ thống quản trị. Nếu không biết API nào đang tồn tại, ai chịu trách nhiệm và dữ liệu nào có thể được truy cập qua API đó, tổ chức khó đánh giá đầy đủ bề mặt tấn công.

Bài học này trình bày cách nhận diện và quản lý API asset trong kiểm kê tài sản, từ lúc thiết kế đến khi ngừng cung cấp.

## 1. API asset gồm những gì?

Một API asset nên được nhận diện ở cấp dịch vụ và ở cấp giao diện có thể truy cập. Tùy kiến trúc, một dịch vụ có thể cung cấp nhiều API, nhiều phiên bản hoặc nhiều giao thức. Ngược lại, một API có thể được triển khai qua nhiều instance hoặc vùng.

Các thành phần thường cần ghi nhận:

| Thành phần | Nội dung cần biết | Ví dụ |
|---|---|---|
| Định danh API | Tên ổn định, ID, mục đích nghiệp vụ | orders-public-api |
| Điểm truy cập | Hostname, base path, route hoặc địa chỉ gateway | api.example.test/v2/orders |
| Giao thức và kiểu API | REST, GraphQL, gRPC, WebSocket, webhook hoặc giao thức khác | HTTPS REST |
| Phiên bản | Phiên bản đang hoạt động và trạng thái hỗ trợ | v2, v1 đang trong giai đoạn ngừng |
| Môi trường | Production, staging, development, preview | Production |
| Phạm vi truy cập | Public, partner, private, internal, administrative | Đối tác qua gateway |
| Chủ sở hữu | Chủ sở hữu nghiệp vụ và nhóm kỹ thuật chịu trách nhiệm | Nhóm Orders |
| Xác thực và phân quyền | Cơ chế xác thực, issuer, audience, scope, role, policy | OAuth 2.0, scope orders.read |
| Dữ liệu | Loại dữ liệu nhận, trả về hoặc thay đổi | Đơn hàng và thông tin khách hàng |
| Phụ thuộc | Gateway, identity provider, service, database, queue | API gateway và Orders service |
| Vòng đời | Ngày tạo, ngày rà soát, thời hạn hỗ trợ, kế hoạch ngừng | Active, sunset planned |
| Bằng chứng | OpenAPI, cấu hình gateway, log, catalog, phê duyệt | OpenAPI spec và audit log |

Cần phân biệt API với dịch vụ backend. Một dịch vụ có thể có API nội bộ, API công khai và API quản trị với các mức exposure khác nhau. Ghi nhận chung tất cả dưới một tên dịch vụ sẽ che khuất những điểm vào có chính sách bảo vệ khác nhau.

## 2. Phát hiện và kiểm kê API

API có thể được phát hiện từ nhiều nguồn. Không nên phụ thuộc vào một danh mục do đội phát triển tự khai báo, vì API cũ, API được tạo tự động hoặc API do nhóm khác vận hành có thể chưa được cập nhật.

Các nguồn phát hiện phổ biến gồm:

- **API gateway và reverse proxy:** danh sách API, route, hostname, listener, policy và backend được cấu hình.
- **API specification:** OpenAPI, AsyncAPI, GraphQL schema, protobuf hoặc tài liệu giao thức tương ứng trong kho mã.
- **Mã nguồn và pipeline CI/CD:** route được khai báo, framework, file cấu hình, bước triển khai và artifact.
- **Cloud và nền tảng container:** API gateway managed, load balancer, ingress, service mesh, serverless function và workload.
- **DNS và chứng chỉ:** hostname, subdomain và chứng chỉ liên quan đến dịch vụ API.
- **Log và telemetry:** request thực tế, client gọi, route được sử dụng, lỗi xác thực và lưu lượng bất thường.
- **Đội nghiệp vụ và đối tác:** tích hợp B2B, API dành cho nhà cung cấp, webhook và các kết nối được thỏa thuận.
- **Hoạt động khám phá có phạm vi:** kiểm tra endpoint trong phạm vi được phê duyệt để tìm API chưa có trong catalog.

Mỗi nguồn phản ánh một phần khác nhau. OpenAPI mô tả giao diện dự kiến nhưng có thể lỗi thời; gateway cho biết route được cấu hình nhưng có thể bỏ sót endpoint truy cập trực tiếp tới backend; log thể hiện API đã được sử dụng nhưng không chứng minh các endpoint không xuất hiện trong log đã bị loại bỏ. Cần đối chiếu các nguồn và lưu nguồn bằng chứng cho mỗi bản ghi.

### 2.1. Phát hiện API chưa được quản lý

API chưa được ghi nhận trong catalog thường được gọi là shadow API hoặc API không được quản lý. API cũ vẫn hoạt động sau khi phiên bản mới được phát hành thường được xem là API tồn dư hoặc zombie API. Các trường hợp này có thể phát sinh khi:

- Một nhóm triển khai API qua địa chỉ riêng mà không đăng ký với đội nền tảng.
- Gateway mới được cấu hình nhưng backend cũ vẫn có thể truy cập trực tiếp.
- API phiên bản cũ vẫn được ứng dụng di động hoặc đối tác sử dụng.
- Môi trường thử nghiệm hoặc preview được tạo tự động và để mở sau khi kiểm thử.
- Một endpoint quản trị được thêm để xử lý sự cố rồi bị quên.
- Webhook hoặc callback còn được đăng ký ở hệ thống bên ngoài dù dịch vụ đã thay đổi.

Khi phát hiện API chưa biết, cần xác minh chủ sở hữu, mục đích, môi trường, dữ liệu và phạm vi truy cập trước khi quyết định giữ, hạn chế hoặc ngừng. Không nên tự động chặn một endpoint đang phục vụ nghiệp vụ quan trọng nếu chưa đánh giá tác động và phối hợp với chủ sở hữu. Với exposure nguy hiểm rõ ràng, cần xử lý theo quy trình ứng phó hoặc kiểm soát khẩn cấp của tổ chức.

## 3. Phân loại API theo exposure và mục đích

Phân loại giúp chọn mức kiểm soát và chủ sở hữu phù hợp. Một cách phân loại thực tế là dựa trên đối tượng có thể gọi và vai trò của API.

| Nhóm API | Đặc điểm | Điểm cần kiểm soát |
|---|---|---|
| Public API | Có thể truy cập từ Internet, dành cho người dùng hoặc developer bên ngoài | Xác thực phù hợp, giới hạn lưu lượng, kiểm tra đầu vào, quản lý abuse và công bố phiên bản |
| Partner API | Dành cho đối tác hoặc khách hàng tổ chức | Danh tính đối tác, phạm vi quyền, hợp đồng dữ liệu, xoay vòng credential và theo dõi sử dụng |
| Internal API | Chỉ dành cho dịch vụ hoặc người dùng trong mạng/tổ chức | Xác minh danh tính workload, phân quyền theo dịch vụ, phân đoạn mạng và giám sát |
| Administrative API | Thực hiện thao tác quản trị hoặc thay đổi cấu hình | Quyền đặc biệt, xác thực mạnh, kiểm soát truy cập đặc quyền, audit và phê duyệt |
| Machine-to-machine API | Được workload, job hoặc hệ thống tự động gọi | Danh tính workload, credential ngắn hạn khi khả thi, giới hạn scope và quản lý secret |
| Event callback / webhook | Nhận hoặc gửi sự kiện giữa các hệ thống | Xác minh nguồn gửi, chữ ký, chống phát lại, kiểm soát đích đến và xử lý retry |

Một API có thể thuộc nhiều nhóm theo cách triển khai. Ví dụ, public API vẫn có endpoint quản trị riêng; internal API có thể được gọi từ nhiều cloud account. Vì vậy, cần ghi rõ exposure theo từng điểm truy cập và endpoint nhạy cảm, không chỉ gắn một nhãn chung cho toàn dịch vụ.

## 4. Gán chủ sở hữu API

Mỗi API cần có một chủ sở hữu có thể chịu trách nhiệm khi có thay đổi, lỗ hổng, sự cố hoặc yêu cầu ngừng dịch vụ. Chủ sở hữu không nhất thiết là người trực tiếp viết mã. Có thể tách trách nhiệm thành các vai trò:

- **Business owner:** xác nhận mục đích nghiệp vụ, đối tượng sử dụng, mức độ quan trọng và nhu cầu duy trì API.
- **Technical owner:** chịu trách nhiệm về thiết kế, triển khai, cấu hình, vận hành và khắc phục lỗi kỹ thuật.
- **Data owner hoặc data steward:** xác nhận phân loại dữ liệu, mục đích xử lý, quyền truy cập và yêu cầu lưu giữ.
- **Platform/API gateway owner:** quản lý hạ tầng trung gian, policy dùng chung, routing và telemetry.
- **Security contact:** phối hợp đánh giá rủi ro, yêu cầu kiểm soát và xử lý phát hiện bảo mật.

Một nhóm có thể đảm nhiệm nhiều vai trò, nhưng hồ sơ phải cho biết ai có quyền quyết định và ai thực hiện xử lý. Một giá trị owner chỉ ghi team-api là quá chung nếu không có kênh liên hệ, người trực hoặc quy trình chuyển giao.

Khi nhóm sở hữu thay đổi, cần cập nhật catalog cùng thời điểm bàn giao. Không để API production tiếp tục hoạt động mà không có nhóm chịu trách nhiệm hoặc không có cơ chế tiếp nhận cảnh báo.

## 5. Mô tả ranh giới và luồng dữ liệu của API

Để đánh giá attack surface, hồ sơ API cần mô tả cả đường đi của request và dữ liệu mà API xử lý.

Một request thường đi qua client, DNS, CDN hoặc WAF, API gateway, lớp xác thực, service backend và các hệ thống dữ liệu. Không phải kiến trúc nào cũng có đủ các lớp này; điều cần làm là xác định thành phần thực tế và ranh giới tin cậy tại mỗi bước.

Với mỗi API hoặc nhóm endpoint, hãy ghi nhận:

1. **Nguồn gọi:** trình duyệt, ứng dụng di động, đối tác, workload nội bộ hay hệ thống quản trị.
2. **Điểm vào:** hostname, path, method, protocol, gateway hoặc ingress.
3. **Danh tính:** người dùng, client application, service account hoặc workload identity.
4. **Quyền:** scope, role, policy và kiểm tra quyền trên từng đối tượng dữ liệu.
5. **Dữ liệu đầu vào:** tham số, payload, file, header và dữ liệu có thể điều khiển bởi caller.
6. **Dữ liệu đầu ra:** thông tin được trả về, thay đổi hoặc phát sinh qua sự kiện.
7. **Đích và phụ thuộc:** service, database, queue, object storage hoặc API bên thứ ba.
8. **Kiểm soát:** validation, authorization, rate limit, logging, mã hóa và bảo vệ secret.

Ví dụ, endpoint GET /customers/{id} có thể được xác thực hợp lệ nhưng vẫn có rủi ro nếu API chỉ kiểm tra người gọi đã đăng nhập mà không xác minh người đó được phép đọc khách hàng có ID tương ứng. Do đó, catalog nên chỉ ra loại tài nguyên và quy tắc phân quyền ở mức đối tượng, nhất là với API đọc hoặc sửa dữ liệu nhạy cảm.

Không ghi token, mật khẩu, private key hoặc dữ liệu cá nhân thực vào catalog. Chỉ ghi loại credential, nơi quản lý secret, danh tính liên quan và cách xoay vòng. Tài liệu API cần dùng dữ liệu giả lập hoặc đã được làm sạch.

## 6. Mẫu hồ sơ API asset

Một hồ sơ API có thể dùng các trường sau. Tổ chức có thể mở rộng hoặc điều chỉnh theo nền tảng, nhưng nên giữ định danh, chủ sở hữu, exposure, dữ liệu, xác thực, phụ thuộc và trạng thái vòng đời nhất quán.

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| api_id | Định danh ổn định | orders-api-v2 |
| service_name | Dịch vụ nghiệp vụ | Orders |
| base_url | Điểm truy cập đã chuẩn hóa | https://api.example.test/v2 |
| protocol | Giao thức | HTTPS |
| api_style | Kiểu API | REST |
| environment | Môi trường | production |
| exposure | Phạm vi truy cập | partner |
| business_owner | Chủ sở hữu nghiệp vụ | commerce-product |
| technical_owner | Nhóm kỹ thuật | team-orders |
| authentication | Cơ chế xác thực | OAuth 2.0 |
| authorization_model | Cách phân quyền | scope + object-level authorization |
| data_classification | Mức phân loại dữ liệu | confidential |
| dependencies | Phụ thuộc chính | identity-provider, orders-db |
| specification | Vị trí tài liệu giao diện | Đường dẫn OpenAPI trong kho mã |
| lifecycle_status | Trạng thái | active |
| last_reviewed | Ngày rà soát gần nhất | 2026-11-28 |

Ví dụ bản ghi JSON rút gọn:

~~~json
{
  "api_id": "orders-api-v2",
  "service_name": "Orders",
  "base_url": "https://api.example.test/v2",
  "protocol": "HTTPS",
  "api_style": "REST",
  "environment": "production",
  "exposure": "partner",
  "business_owner": "commerce-product",
  "technical_owner": "team-orders",
  "authentication": "OAuth 2.0",
  "authorization_model": "scope-and-object-level",
  "data_classification": "confidential",
  "dependencies": ["identity-provider", "orders-db"],
  "lifecycle_status": "active",
  "last_reviewed": "2026-11-28"
}
~~~

Các tên miền và nhóm trong ví dụ chỉ mang tính minh họa. Không dùng ví dụ này làm cấu hình triển khai thực tế. Một catalog tốt cần liên kết được hồ sơ API với tài liệu giao diện, cấu hình gateway, hồ sơ dịch vụ và quy trình quản lý thay đổi.

## 7. Đánh giá rủi ro theo từng API

Mức độ quan trọng của API không chỉ phụ thuộc vào việc nó public hay internal. Cần kết hợp khả năng tiếp cận, quyền mà API cấp, dữ liệu được xử lý, tác động nghiệp vụ và mức độ kiểm soát.

Các câu hỏi đánh giá chính:

- API có thể truy cập từ Internet, đối tác, mạng nội bộ hay chỉ workload cụ thể?
- Có endpoint quản trị hoặc thao tác thay đổi trạng thái quan trọng không?
- Xác thực có gắn đúng issuer, audience, client và danh tính không?
- Phân quyền có được kiểm tra trên từng chức năng và từng đối tượng không?
- API có nhận dữ liệu do caller kiểm soát, file, URL hoặc callback không?
- Dữ liệu trả về có chứa thông tin nhạy cảm hoặc vượt quá nhu cầu không?
- Có giới hạn request, kích thước payload, timeout và chi phí xử lý không?
- API gọi tới dịch vụ nào và danh tính của API có quyền gì ở hệ thống đích?
- Có log đủ để truy vết nhưng tránh ghi credential hoặc dữ liệu nhạy cảm không?
- Có phiên bản cũ, endpoint không còn tài liệu hoặc backend có thể truy cập trực tiếp không?

Ví dụ, một API nội bộ dùng cho thao tác cấp quyền cloud có thể có rủi ro cao hơn một public API chỉ trả về nội dung công khai. Một webhook nhận sự kiện từ bên thứ ba có thể tạo đường vào quan trọng nếu chữ ký không được xác minh hoặc payload được dùng để kích hoạt hành động đặc quyền.

Nên ưu tiên xử lý API có một hoặc nhiều đặc điểm: không có chủ sở hữu; public exposure không rõ mục đích; xác thực hoặc phân quyền yếu; truy cập dữ liệu nhạy cảm; có quyền quản trị; backend có thể bị gọi vòng qua gateway; hoặc phiên bản cũ vẫn hoạt động ngoài kế hoạch.

## 8. Quản lý phiên bản và vòng đời API

API thường tồn tại lâu hơn một lần triển khai ứng dụng. Việc phát hành phiên bản mới không tự động loại bỏ phiên bản cũ. Catalog cần thể hiện trạng thái và mối quan hệ giữa các phiên bản.

Một vòng đời tham khảo:

1. **Proposed:** API được đề xuất, xác định mục đích, chủ sở hữu, dữ liệu và người dùng dự kiến.
2. **Designed:** giao diện, xác thực, phân quyền, luồng dữ liệu và yêu cầu vận hành được thiết kế.
3. **Active:** API được triển khai, công bố và đưa vào kiểm kê.
4. **Deprecated:** API vẫn hoạt động nhưng không khuyến khích tích hợp mới; người dùng được thông báo kế hoạch chuyển đổi.
5. **Sunset scheduled:** đã xác định ngày ngừng, danh sách consumer bị ảnh hưởng và phương án chuyển đổi.
6. **Retired:** route, backend và quyền truy cập đã được thu hồi, đồng thời có bằng chứng xác minh.

Khi ngừng một phiên bản, cần kiểm tra gateway route, ingress, backend, DNS, chứng chỉ, client credential, service account, webhook, tài liệu developer và consumer bên ngoài. Nếu backend vẫn truy cập trực tiếp được, việc xóa route ở gateway chưa đủ để loại bỏ điểm vào.

Nên có chính sách thời hạn hỗ trợ phiên bản, thời gian thông báo, ngoại lệ và người có quyền phê duyệt gia hạn. API không rõ consumer không có nghĩa là API không còn được dùng; cần kiểm tra log và trao đổi với chủ sở hữu trước khi thu hồi.

## 9. Tích hợp API asset vào quy trình phát triển và vận hành

Catalog sẽ nhanh chóng lỗi thời nếu chỉ cập nhật thủ công sau khi triển khai. Nên gắn việc đăng ký và cập nhật API với các điểm kiểm soát trong vòng đời phát triển:

- **Khi thiết kế:** tạo định danh, khai báo owner, exposure, dữ liệu, xác thực, quyền và dependency.
- **Khi review mã:** kiểm tra API specification, route mới, thay đổi schema và endpoint nhạy cảm.
- **Trong CI/CD:** xác minh metadata bắt buộc, kiểm tra khác biệt giao diện và policy trước khi triển khai.
- **Khi triển khai:** đồng bộ trạng thái từ gateway, cloud và service catalog; ghi nhận phiên bản và môi trường.
- **Khi vận hành:** đối chiếu API đang được quan sát với catalog; phát hiện route không khai báo, traffic bất thường và thay đổi quyền.
- **Khi ngừng:** theo dõi consumer, thu hồi điểm vào và credential, xác minh backend không còn truy cập ngoài dự kiến.

Một số kiểm soát có thể tự động hóa, chẳng hạn từ chối triển khai API production nếu thiếu owner hoặc metadata exposure, cảnh báo khi route public mới xuất hiện, hoặc phát hiện một backend có thể truy cập trực tiếp ngoài gateway. Quy tắc tự động cần có cơ chế xử lý ngoại lệ và chủ sở hữu rõ ràng để tránh làm gián đoạn thay đổi hợp lệ.

## 10. Chỉ số chất lượng kiểm kê API

Có thể dùng các chỉ số sau để đánh giá khả năng quản lý API asset:

- **Tỷ lệ API có chủ sở hữu:** số API đang hoạt động có business owner và technical owner trên tổng số API đã xác minh.
- **Độ bao phủ catalog:** tỷ lệ API quan sát được từ gateway, cloud hoặc log đã được đối chiếu với catalog.
- **Tỷ lệ API có tài liệu hiện hành:** API đang hoạt động có specification và phiên bản khớp triển khai.
- **Tỷ lệ API đã phân loại dữ liệu và exposure:** cho biết khả năng xác định phạm vi rủi ro.
- **Số shadow API và zombie API:** các giao diện đang hoạt động nhưng chưa được quản lý hoặc đã quá hạn ngừng.
- **Thời gian xử lý API không rõ chủ sở hữu:** từ khi phát hiện đến khi xác minh và giao trách nhiệm.
- **Tỷ lệ phiên bản hết hỗ trợ còn hoạt động:** phản ánh chất lượng quản lý vòng đời.
- **Tỷ lệ phát hiện đã được xác minh:** giúp đánh giá độ tin cậy của nguồn phát hiện và quy trình xử lý.

Cần xem các chỉ số theo mức độ quan trọng và môi trường. Tỷ lệ bao phủ cao không đảm bảo API được bảo vệ tốt nếu metadata sai hoặc owner không thực sự chịu trách nhiệm. Định kỳ lấy mẫu để xác minh catalog phản ánh đúng cấu hình và lưu lượng thực tế.

## 11. Checklist rà soát một API asset

Khi thêm mới hoặc rà soát API, hãy kiểm tra:

- [ ] API có định danh ổn định, tên, mục đích và phiên bản rõ ràng.
- [ ] Hostname, base path, route, giao thức và môi trường đã được ghi nhận.
- [ ] Exposure được xác định theo từng điểm truy cập.
- [ ] Có business owner, technical owner và kênh liên hệ chịu trách nhiệm.
- [ ] Người dùng, client hoặc workload được phép gọi đã được xác định.
- [ ] Cơ chế xác thực, scope, role và kiểm tra quyền trên đối tượng đã được mô tả.
- [ ] Loại dữ liệu nhận, trả về và thay đổi đã được phân loại.
- [ ] Gateway, backend, database, queue và API bên thứ ba được ghi nhận là phụ thuộc.
- [ ] Có specification phù hợp với phiên bản đang triển khai.
- [ ] Logging, giám sát, giới hạn request và xử lý lỗi phù hợp với mức rủi ro.
- [ ] Không có secret hoặc dữ liệu nhạy cảm thực trong catalog hay tài liệu API.
- [ ] Có ngày rà soát, trạng thái vòng đời và kế hoạch ngừng phiên bản cũ.
- [ ] API được quan sát trong hệ thống thực tế đã được đối chiếu với catalog.

API asset là một phần quan trọng của attack surface vì mỗi giao diện có thể tạo ra một đường tương tác với dữ liệu và chức năng của hệ thống. Kiểm kê đầy đủ cần kết hợp điểm truy cập, phiên bản, exposure, danh tính, quyền, dữ liệu, phụ thuộc và chủ sở hữu. Khi catalog được cập nhật cùng quy trình phát triển và vận hành, tổ chức có thể nhận ra API không được quản lý, ưu tiên kiểm soát đúng giao diện và thu hồi an toàn những phiên bản không còn cần thiết.
