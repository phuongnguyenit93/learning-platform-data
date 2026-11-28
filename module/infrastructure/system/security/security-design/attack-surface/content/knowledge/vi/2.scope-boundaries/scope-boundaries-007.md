# Tenant boundary

Một nền tảng SaaS thường phục vụ nhiều tổ chức trên cùng một hệ thống. Nhân viên của Công ty A có thể dùng chung ứng dụng với nhân viên của Công ty B; hai tổ chức có thể cùng gọi một API, chạy trên một cụm máy chủ và lưu dữ liệu trong cùng một cơ sở dữ liệu. Cách triển khai dùng chung giúp tiết kiệm chi phí và đơn giản hóa vận hành, nhưng đặt ra một yêu cầu bảo mật quan trọng: mỗi tổ chức chỉ được nhìn thấy và tác động đến tài nguyên thuộc phạm vi được cấp cho mình.

**Tenant boundary (ranh giới tenant)** là ranh giới logic hoặc kỹ thuật xác định phạm vi tài nguyên, dữ liệu, cấu hình và hành động mà một tenant được phép truy cập trong hệ thống đa tenant. Tenant có thể đại diện cho một khách hàng doanh nghiệp, tổ chức, workspace, tài khoản, dự án hoặc một đơn vị cô lập khác tùy mô hình sản phẩm. Ranh giới này phải được thực thi xuyên suốt ứng dụng, API, danh tính, lưu trữ, xử lý nền, hạ tầng và công cụ vận hành.

Mục tiêu là ngăn một tenant đọc, sửa, xóa, suy luận hoặc chiếm quyền kiểm soát tài nguyên của tenant khác; đồng thời ngăn quyền vận hành của một tenant lan sang phạm vi quản trị toàn nền tảng. Một tenant boundary được thiết kế tốt giúp đội ngũ xác định rõ phạm vi kiểm thử, vị trí cần đặt kiểm soát và những đường đi có thể làm rò rỉ dữ liệu giữa các khách hàng.

## 1. Tenant và ranh giới tenant là gì?

Tenant là một đơn vị quản lý và cách ly trong sản phẩm. Trong các hệ thống khác nhau, tenant có thể được gọi là organization, account, workspace, customer hoặc project. Tên gọi không quan trọng bằng câu hỏi: đơn vị nào cần có dữ liệu, cấu hình và quyền truy cập tách biệt với đơn vị khác?

Ví dụ, một nền tảng quản lý nhân sự có thể tổ chức dữ liệu như sau:

- Công ty A là tenant A, có người dùng, phòng ban, hồ sơ nhân viên và chính sách riêng.
- Công ty B là tenant B, có người dùng và dữ liệu riêng.
- Một nhân viên tư vấn có thể được mời vào cả A và B với vai trò khác nhau.
- Nhân viên của A không được xem hồ sơ, báo cáo hoặc tệp của B chỉ vì hai công ty dùng chung nền tảng.

Một người dùng không nhất thiết chỉ thuộc một tenant. Danh tính người dùng trả lời câu hỏi “ai đang thực hiện hành động?”, còn tenant context trả lời câu hỏi “người đó đang thao tác trong phạm vi tổ chức nào?”. Quyền thực tế phải xét cả hai yếu tố, cùng với vai trò và tài nguyên cụ thể.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| User identity | Ai đang đăng nhập? | Người dùng có định danh user-42 |
| Tenant identity | Người dùng đang thao tác trong tenant nào? | tenant-A |
| Membership | Người dùng có phải thành viên của tenant đó không? | user-42 là thành viên tenant A |
| Role / permission | Người dùng được phép làm gì trong tenant đó? | Vai trò kế toán được xem hóa đơn |
| Resource ownership | Tài nguyên thuộc tenant nào? | invoice-9 thuộc tenant A |
| Tenant boundary | Hệ thống bảo đảm phạm vi truy cập nào? | Tenant A không thể đọc hóa đơn của tenant B |

Tenant ID không phải bí mật và không thể tự nó chứng minh quyền truy cập. Việc một người biết hoặc đoán được ID của tenant khác không được làm thay đổi quyết định phân quyền.

## 2. Phân biệt tenant boundary với các ranh giới khác

Tenant boundary thường giao nhau với các ranh giới bảo mật khác, nhưng không đồng nghĩa với chúng:

- **Authentication boundary:** xác minh danh tính của người dùng hoặc workload. Đăng nhập thành công chỉ chứng minh danh tính, chưa chứng minh người đó có quyền truy cập mọi tenant hoặc mọi tài nguyên.
- **Authorization boundary:** quyết định danh tính được phép thực hiện hành động nào trên tài nguyên nào. Tenant boundary là một phạm vi quan trọng mà quyết định phân quyền phải bảo vệ.
- **Trust boundary:** nơi dữ liệu, danh tính hoặc quyền đi qua một vùng có mức tin cậy khác. Một API gateway, dịch vụ nội bộ hoặc hàng đợi có thể là trust boundary trong khi vẫn xử lý nhiều tenant.
- **Network boundary:** phân đoạn kết nối giữa mạng hoặc workload. Hai tenant có thể dùng chung mạng nhưng vẫn cần cách ly ở tầng ứng dụng và dữ liệu; ngược lại, mạng tách biệt cũng không thay thế kiểm tra quyền trong ứng dụng.
- **Administrative boundary:** giới hạn quyền của quản trị viên, nhân viên hỗ trợ và hệ thống vận hành. Quyền quản trị nền tảng có thể rộng hơn quyền của tenant, nên cần được kiểm soát riêng.

Không thể kết luận tenant đã được cách ly chỉ vì mỗi khách hàng có một tài khoản đăng nhập, một schema hoặc một subnet. Cần xem toàn bộ đường đi từ danh tính đến tài nguyên, kể cả các thành phần dùng chung và quy trình nền.

## 3. Các mô hình cách ly tenant

Có nhiều cách triển khai tenant boundary. Mỗi cách có mức độ cô lập, chi phí, khả năng mở rộng và độ phức tạp vận hành khác nhau. Một hệ thống thực tế có thể dùng mô hình khác nhau cho từng lớp.

### 3.1. Cách ly theo tenant (silo)

Mỗi tenant có một tập tài nguyên riêng, chẳng hạn một cơ sở dữ liệu, cụm ứng dụng, tài khoản cloud hoặc môi trường triển khai riêng.

**Ưu điểm:** phạm vi ảnh hưởng giữa các tenant có thể nhỏ hơn; chính sách cấu hình, mã hóa, lưu trữ và khôi phục có thể tùy chỉnh theo khách hàng; việc chứng minh cách ly ở một số lớp dễ hơn.

**Đổi lại:** chi phí hạ tầng và vận hành cao hơn; cần tự động hóa cấp phát, cập nhật, giám sát và thu hồi tài nguyên; lỗi trong control plane vẫn có thể cấp nhầm tài nguyên hoặc quyền giữa các tenant.

### 3.2. Dùng chung tài nguyên (pool)

Nhiều tenant dùng chung ứng dụng, cụm máy chủ hoặc cơ sở dữ liệu. Dữ liệu được phân biệt bằng tenant ID, khóa phân vùng, chính sách truy cập hàng hoặc cơ chế tương đương.

**Ưu điểm:** sử dụng tài nguyên hiệu quả, triển khai phiên bản mới đồng nhất và dễ mở rộng số lượng tenant.

**Đổi lại:** mọi truy vấn, cache, tác vụ nền và giao diện phải giữ đúng tenant context; một lỗi lọc dữ liệu hoặc phân quyền có thể ảnh hưởng nhiều khách hàng. Cách ly phụ thuộc mạnh vào tính nhất quán của kiểm soát ở nhiều lớp.

### 3.3. Mô hình kết hợp (bridge)

Một số thành phần được dùng chung, một số thành phần được tách riêng. Ví dụ, ứng dụng và API dùng chung nhưng khách hàng có yêu cầu cao được cấp cơ sở dữ liệu hoặc khóa mã hóa riêng. Một tenant có thể dùng chung mặt phẳng điều khiển nhưng có môi trường xử lý dữ liệu riêng.

Mô hình kết hợp cho phép cân bằng chi phí và yêu cầu cách ly. Tuy nhiên, cần xác định chính xác thành phần nào dùng chung, thành phần nào dành riêng, dữ liệu và quyền đi qua ranh giới đó ra sao. Việc một tenant có tài nguyên riêng ở tầng lưu trữ không bảo đảm rằng cache, log, bản sao lưu hay dịch vụ hỗ trợ cũng được tách riêng.

### 3.4. Chọn mô hình theo từng lớp

| Lớp hệ thống | Cách cách ly có thể áp dụng | Điểm cần xác minh |
|---|---|---|
| Ứng dụng | Tenant context và kiểm tra quyền ở mọi thao tác | Không có nhánh xử lý bỏ qua tenant |
| Cơ sở dữ liệu | Cơ sở dữ liệu/schema riêng, hoặc tenant key và row-level security | Truy vấn, join, thủ tục và tác vụ nền đều giữ đúng phạm vi |
| Object storage | Bucket riêng, prefix riêng và policy theo tenant | Không thể đọc object khác tenant qua URL hoặc quyền dùng chung |
| Cache | Namespace hoặc cache key có tenant context | Không dùng chung kết quả giữa hai tenant |
| Search / analytics | Index, partition hoặc bộ lọc tenant | Tìm kiếm, gợi ý, tổng hợp và export không trộn dữ liệu |
| Compute | Workload hoặc namespace riêng khi cần | Secret, service account và tài nguyên runtime đúng tenant |
| Network | Phân đoạn, private endpoint và policy kết nối | Dịch vụ chỉ được gọi từ nguồn có thẩm quyền |
| Control plane | Phân quyền cấp phát và quản trị theo phạm vi | Tenant không thể tự chọn tài nguyên của tenant khác |

Việc chọn mô hình phải dựa trên độ nhạy dữ liệu, nghĩa vụ hợp đồng, yêu cầu pháp lý, mức độ tin cậy cần có, khả năng vận hành và chi phí. Không có một kiểu triển khai duy nhất phù hợp cho mọi sản phẩm.

## 4. Xác lập tenant context một cách đáng tin cậy

Tenant context là thông tin cho biết một yêu cầu hoặc tác vụ đang hoạt động trong tenant nào. Nếu context này bị thiếu, bị thay đổi hoặc bị dùng nhầm, kiểm soát ở các lớp sau có thể đưa ra quyết định sai.

Một luồng xử lý an toàn thường gồm các bước:

1. Xác thực người dùng hoặc workload để xác định danh tính.
2. Nhận tenant mà người dùng muốn thao tác, ví dụ từ tenant đang chọn trong giao diện hoặc một route có tenant slug.
3. Kiểm tra danh tính đó có membership còn hiệu lực trong tenant được chọn hay không.
4. Xác định vai trò và quyền của danh tính trong đúng tenant đó.
5. Tạo tenant context đã được xác minh và gắn nó với request.
6. Chuyển context một cách rõ ràng đến các dịch vụ, truy vấn, tác vụ nền và thành phần phụ thuộc.
7. Từ chối yêu cầu nếu không thể xác minh tenant hoặc quyền cần thiết.

Thông tin tenant do client gửi lên chỉ là dữ liệu để yêu cầu chọn phạm vi. Nó không phải bằng chứng về membership hay quyền. Backend phải xác minh lựa chọn đó dựa trên danh tính đã xác thực và nguồn dữ liệu có thẩm quyền.

Ví dụ, người dùng có thể gửi tenant_id=tenant-B trong query string. Máy chủ chỉ được chấp nhận phạm vi này nếu người dùng có membership hợp lệ và quyền phù hợp ở tenant B. Nếu không, yêu cầu phải bị từ chối hoặc trả về kết quả không tiết lộ tài nguyên của tenant khác theo chính sách API.

### 4.1. Người dùng thuộc nhiều tenant

Khi người dùng có quyền ở nhiều tenant, việc chuyển tenant cần là một thao tác có chủ đích. Hệ thống phải xác minh membership mỗi lần tạo hoặc làm mới context; không được suy ra rằng quyền ở tenant A tự động áp dụng cho tenant B.

Nếu token hoặc session chứa tenant đang hoạt động, cần bảo đảm giá trị đó được phát hành từ luồng đáng tin cậy, có thời hạn phù hợp và được kiểm tra khi quyền hoặc membership thay đổi. Khi người dùng bị loại khỏi tenant, hệ thống cần có cơ chế thu hồi hoặc làm mất hiệu lực các phiên và tác vụ có liên quan theo mức rủi ro.

### 4.2. Giữ context xuyên suốt các dịch vụ

Trong kiến trúc nhiều dịch vụ, tenant context có thể đi qua API gateway, backend, hàng đợi, worker, dịch vụ lưu trữ và hệ thống phân tích. Mỗi lần chuyển tiếp là một cơ hội để mất hoặc nhầm context.

Nên truyền tenant context trong một cấu trúc có kiểu dữ liệu rõ ràng, được tạo từ nguồn đã xác minh và chỉ cho phép thành phần có thẩm quyền thay đổi. Tránh lấy tenant từ header tùy ý rồi tin tưởng xuyên suốt hệ thống. Dịch vụ nhận cần xác minh nguồn gọi, tính toàn vẹn của context và quyền truy cập tài nguyên tương ứng.

## 5. Những lớp cần thực thi tenant boundary

Ranh giới tenant cần được bảo vệ ở mọi nơi dữ liệu hoặc quyền có thể đi qua. Chỉ kiểm tra ở giao diện người dùng là không đủ vì client có thể gọi API trực tiếp, gửi ID khác hoặc bỏ qua thành phần hiển thị.

### 5.1. Ứng dụng và API

Mọi thao tác trên tài nguyên cần kiểm tra đồng thời:

- Danh tính đã được xác thực.
- Membership và trạng thái tenant.
- Quyền của danh tính trong tenant đó.
- Tài nguyên mục tiêu thực sự thuộc tenant đó.
- Hành động được phép trong trạng thái hiện tại của tài nguyên.

Ví dụ, API GET /invoices/{id} không nên chỉ tìm hóa đơn theo ID rồi trả kết quả. Nó cần xác định tenant context đã xác minh và giới hạn truy vấn vào hóa đơn thuộc tenant đó, đồng thời kiểm tra người dùng có quyền xem hóa đơn.

Kiểm soát này phải áp dụng cho đọc, tạo, cập nhật, xóa, liệt kê, đếm, tìm kiếm, tải xuống, chia sẻ và các thao tác hàng loạt. Endpoint phụ như xem trước, báo cáo, autocomplete hoặc export cũng phải giữ cùng quy tắc.

### 5.2. Cơ sở dữ liệu

Trong mô hình dùng chung, bảng dữ liệu thường cần có tenant key. Truy vấn phải giới hạn tenant ngay tại nơi lấy dữ liệu; không nên dựa vào việc lọc kết quả sau khi đã đọc dữ liệu của nhiều tenant.

Ví dụ SQL minh họa:

~~~sql
SELECT invoice_id, total, created_at
FROM invoices
WHERE tenant_id = :verified_tenant_id
  AND invoice_id = :invoice_id;
~~~

verified_tenant_id phải đến từ tenant context đã xác minh ở backend, không được gán trực tiếp từ một giá trị client chưa kiểm tra.

Có thể bổ sung các kiểm soát như:

- Row-level security (RLS) để cơ sở dữ liệu thực thi điều kiện tenant.
- Khóa ngoại và ràng buộc kết hợp tenant ID với ID tài nguyên để ngăn liên kết chéo tenant.
- Tài khoản cơ sở dữ liệu có quyền tối thiểu, giới hạn theo dịch vụ hoặc tenant khi kiến trúc hỗ trợ.
- Kiểm tra các truy vấn join, view, stored procedure, trigger, migration, báo cáo và tác vụ bảo trì.
- Bảo đảm kết nối pool không giữ session variable hoặc context của request trước khi tái sử dụng.

RLS là một lớp phòng vệ hữu ích nhưng cần cấu hình đúng. Quyền sở hữu bảng, role có thể bỏ qua policy, kết nối quản trị và đường chạy migration cần được xem xét riêng.

### 5.3. Tệp và object storage

Tệp tải lên, hóa đơn, ảnh, bản sao lưu và tài liệu xuất ra cũng thuộc phạm vi tenant. Có thể dùng bucket riêng hoặc quy ước prefix theo tenant, kết hợp policy ở storage và kiểm tra quyền ở ứng dụng.

URL ký số hoặc liên kết tải tệp phải được tạo sau khi xác minh quyền trên object cụ thể. Cần giới hạn thời hạn, phương thức và phạm vi sử dụng; không xem việc URL khó đoán là cơ chế phân quyền. Tên tệp, metadata, thumbnail và bản xem trước cũng có thể làm lộ thông tin nếu được lưu hoặc phục vụ qua đường dùng chung.

### 5.4. Cache, search và analytics

Cache có thể trả nhầm dữ liệu nếu key chỉ dựa trên resource ID hoặc URL mà không chứa tenant context. Ví dụ, một kết quả hóa đơn đã cache cho tenant A có thể được trả cho yêu cầu tenant B nếu hai tenant dùng chung đường dẫn hoặc cache key.

Search index, autocomplete, gợi ý, dashboard, báo cáo và kho phân tích cần giữ tenant scope ở cả bước ghi lẫn bước đọc. Bộ lọc tenant chỉ nằm ở giao diện có thể bị bỏ qua khi gọi API hoặc truy vấn trực tiếp. Các tác vụ tổng hợp nhiều tenant phải có quyền và mục đích rõ ràng.

### 5.5. Hàng đợi và tác vụ nền

Một request có thể tạo job để worker xử lý sau. Nếu job chỉ mang resource ID mà không mang tenant context đã xác minh, worker có thể tìm nhầm tài nguyên hoặc chạy với quyền rộng của service account.

Thông điệp và job nên chứa định danh tenant, định danh tài nguyên và thông tin cần thiết để kiểm tra lại quyền hoặc tính hợp lệ khi xử lý. Worker phải xác minh tenant-resource relationship, không tin vào tenant ID do producer không đáng tin cậy gửi tới. Cần giữ context trong retry, dead-letter queue, lịch chạy định kỳ và luồng xử lý theo lô.

### 5.6. Tích hợp, webhook và dịch vụ bên ngoài

Mỗi tích hợp cần được gắn với tenant sở hữu, phạm vi quyền, secret và endpoint nhận dữ liệu phù hợp. Webhook đến cần xác minh nguồn và chữ ký, sau đó ánh xạ sự kiện về đúng tenant bằng cấu hình đáng tin cậy. Không nên chọn tenant chỉ dựa trên trường dữ liệu không được xác thực trong payload.

Khi gửi dữ liệu ra đối tác, cần kiểm tra tenant nào đã ủy quyền tích hợp, dữ liệu nào được chia sẻ và nơi nhận nào được phép. Secret của một tenant không nên cho phép đọc dữ liệu hoặc gọi API thay mặt tenant khác.

### 5.7. Control plane và công cụ vận hành

Control plane quản lý việc tạo tenant, cấu hình, gói dịch vụ, tài nguyên, khóa mã hóa và vòng đời tài khoản. Đây là lớp có quyền cao, nên lỗi phân quyền tại đây có thể tác động đến nhiều tenant cùng lúc.

Cần tách vai trò quản trị nền tảng khỏi vai trò quản trị tenant. Các hành động như hỗ trợ khách hàng, truy cập dữ liệu, impersonation, khôi phục tài khoản hoặc xuất dữ liệu cần có phê duyệt và ghi vết phù hợp. Công cụ nội bộ, script vận hành và tài khoản hỗ trợ cũng phải tuân thủ tenant boundary.

## 6. Các đường rò rỉ giữa tenant thường gặp

Một số lỗi xuất hiện lặp lại trong hệ thống đa tenant:

| Điểm phát sinh | Lỗi thiết kế hoặc triển khai | Hậu quả có thể xảy ra |
|---|---|---|
| API đọc tài nguyên | Tra cứu theo ID nhưng không kiểm tra tenant sở hữu | Đọc dữ liệu tenant khác |
| API cập nhật/xóa | Kiểm tra quyền ở màn hình nhưng thiếu kiểm tra ở backend | Sửa hoặc xóa tài nguyên ngoài phạm vi |
| Truy vấn DB | Thiếu tenant predicate ở một nhánh truy vấn hoặc join | Dữ liệu bị trộn giữa tenant |
| Cache | Cache key không bao gồm tenant | Trả nhầm nội dung đã cache |
| Object storage | Policy hoặc URL tải tệp quá rộng | Truy cập tệp của tenant khác |
| Job nền | Worker dùng service account rộng và không xác minh tenant | Xử lý nhầm hoặc xuất dữ liệu chéo tenant |
| Search/report | Bộ lọc tenant bị bỏ qua ở endpoint phụ | Rò rỉ qua kết quả tìm kiếm hoặc báo cáo |
| Tenant switching | Session giữ tenant cũ hoặc chấp nhận tenant mới chưa xác minh | Hành động bằng sai phạm vi quyền |
| Hỗ trợ vận hành | Nhân viên hỗ trợ có quyền truy cập rộng không được kiểm soát | Truy cập dữ liệu vượt mục đích hỗ trợ |
| Backup/export | Tệp tổng hợp không tách tenant hoặc lưu ở nơi dùng chung | Rò rỉ dữ liệu hàng loạt |

### Ví dụ: lỗi truy cập đối tượng giữa tenant

Giả sử người dùng của tenant A có thể gọi API xem hóa đơn bằng ID. Ứng dụng xác thực người dùng nhưng chỉ tìm hóa đơn theo invoice_id. Nếu ID của hóa đơn tenant B bị lộ qua email, log hoặc một liên kết, người dùng A có thể đọc được hóa đơn đó.

Vấn đề không nằm ở việc ID có dễ đoán hay không. Lỗi nằm ở chỗ ứng dụng không ràng buộc tài nguyên với tenant context đã xác minh. Cách khắc phục là kiểm tra quyền trên đối tượng ở phía máy chủ và giới hạn truy vấn theo tenant; việc dùng ID ngẫu nhiên chỉ có thể làm giảm khả năng đoán, không thay thế phân quyền.

### Ví dụ: rò rỉ qua cache

Hai tenant gọi cùng endpoint báo cáo với cùng tham số thời gian. Nếu cache key chỉ gồm URL và tham số, yêu cầu của tenant B có thể nhận kết quả đã tạo cho tenant A. Cần đưa tenant scope vào cache key hoặc tách namespace, đồng thời kiểm tra quyền trước khi trả dữ liệu cache. Quy tắc này cũng áp dụng cho CDN, cache ở gateway và cache trong từng dịch vụ.

## 7. Sơ đồ tenant context và các lớp kiểm soát

Sơ đồ sau minh họa cách tenant context được xác minh rồi đi qua các lớp xử lý. Các dịch vụ phía sau cần thực thi lại phạm vi phù hợp với trách nhiệm của mình.

~~~mermaid
flowchart TD
  user["Người dùng"] --> auth["Xác thực danh tính"]
  auth --> select["Chọn tenant"]
  select --> membership{"Kiểm tra membership và quyền"}
  membership -->|Không hợp lệ| deny["Từ chối yêu cầu"]
  membership -->|Hợp lệ| context["Tenant context đã xác minh"]
  context --> api["API / dịch vụ nghiệp vụ"]
  api --> authz["Kiểm tra quyền trên tài nguyên"]
  authz --> db["CSDL có tenant scope"]
  authz --> storage["Object storage có policy"]
  authz --> cache["Cache / search có tenant namespace"]
  api --> queue["Job / event mang tenant context"]
  queue --> worker["Worker xác minh lại tenant-resource"]
  worker --> db
~~~

Tenant context cần được giữ nguyên về ý nghĩa qua các dịch vụ, nhưng mỗi thành phần vẫn phải kiểm tra điều kiện truy cập thuộc trách nhiệm của nó. Việc một dịch vụ trước đó đã xác thực tenant không có nghĩa dịch vụ sau được phép bỏ qua xác minh nguồn gọi hoặc quyền trên tài nguyên.

## 8. Nguyên tắc thiết kế tenant boundary

Khi thiết kế hoặc rà soát một hệ thống đa tenant, có thể áp dụng các nguyên tắc sau:

1. **Deny by default:** nếu tenant context thiếu, không hợp lệ hoặc không xác định được quyền, yêu cầu không được tiếp tục.
2. **Tenant scope ở phía máy chủ:** tenant được xác minh từ danh tính và membership; không tin tenant ID do client tự khai báo.
3. **Kiểm tra quyền trên từng đối tượng:** xác thực và membership chưa đủ; phải xác minh tài nguyên mục tiêu thuộc tenant và hành động được phép.
4. **Giữ tenant context xuyên suốt:** áp dụng nhất quán cho request, truy vấn, cache, event, job, export và tích hợp.
5. **Đặc quyền tối thiểu:** service account, nhân viên hỗ trợ và quản trị viên chỉ có quyền cần thiết trong thời gian cần thiết.
6. **Phòng vệ nhiều lớp:** kết hợp kiểm tra ở ứng dụng, cơ sở dữ liệu, storage, hạ tầng và quy trình vận hành.
7. **Ràng buộc quan hệ dữ liệu:** thiết kế khóa, quan hệ và policy để khó tạo liên kết chéo tenant ngoài ý muốn.
8. **Ghi vết có kiểm soát:** log cần cho biết tenant context và actor liên quan, nhưng không đưa secret hoặc dữ liệu nhạy cảm vào log.
9. **Coi thay đổi tenant là thay đổi bảo mật:** tạo tenant, chuyển dữ liệu, thay đổi membership, hợp nhất hoặc xóa tenant đều cần quy trình có kiểm soát.
10. **Kiểm thử cách ly liên tục:** kiểm tra các đường truy cập trực tiếp, bất đồng bộ và vận hành mỗi khi kiến trúc hoặc quyền thay đổi.

## 9. Xác minh tenant boundary

Kiểm thử cần chứng minh rằng tenant A không thể thực hiện hành động vượt phạm vi trên tài nguyên tenant B, kể cả khi người kiểm thử biết ID tài nguyên hoặc gọi trực tiếp API.

### 9.1. Chuẩn bị bộ dữ liệu kiểm thử

Tạo tối thiểu hai tenant độc lập, mỗi tenant có người dùng, vai trò và tài nguyên dễ nhận biết. Ví dụ:

- Tenant A có người dùng A1 với vai trò chỉ đọc và người dùng A2 có quyền quản trị tenant.
- Tenant B có người dùng B1 với vai trò tương đương.
- Mỗi tenant có hồ sơ, hóa đơn, tệp, báo cáo và một vài tài nguyên có ID được biết trong môi trường kiểm thử.
- Có một người dùng thuộc cả hai tenant để kiểm tra thao tác chuyển tenant.

Không dùng dữ liệu khách hàng thật để thử nghiệm nếu chưa có phê duyệt và biện pháp bảo vệ thích hợp.

### 9.2. Kiểm tra theo ma trận hành động

| Tình huống | Kết quả mong đợi |
|---|---|
| Người dùng A đọc tài nguyên A có quyền | Cho phép |
| Người dùng A đọc tài nguyên B | Từ chối hoặc không tiết lộ sự tồn tại theo chính sách |
| Người dùng A sửa/xóa tài nguyên B | Từ chối |
| Người dùng A liệt kê, tìm kiếm hoặc export dữ liệu B | Không trả dữ liệu B |
| Người dùng A gọi endpoint phụ với ID của B | Vẫn áp dụng tenant check |
| Người dùng không thuộc tenant chọn tenant đó | Từ chối |
| Người dùng thuộc cả A và B chuyển tenant | Chỉ dùng quyền đã xác minh của tenant đang hoạt động |
| Membership bị thu hồi | Quyền truy cập bị vô hiệu theo chính sách thu hồi |
| Worker xử lý job có tenant-resource không khớp | Từ chối hoặc đưa vào luồng lỗi có kiểm soát |
| Cache đã có dữ liệu A, người dùng B gọi cùng endpoint | Không nhận dữ liệu A |

### 9.3. Kiểm tra các đường đi ngoài request đồng bộ

Ngoài CRUD API, cần kiểm tra:

- Tìm kiếm, autocomplete, báo cáo, dashboard và export hàng loạt.
- Upload, download, thumbnail, preview và URL ký số.
- Cache ở ứng dụng, gateway, CDN và dịch vụ dữ liệu.
- Queue, retry, dead-letter queue, scheduled job và worker.
- Webhook đến/đi và các tích hợp đối tác.
- Backup, restore, data migration, analytics và công cụ hỗ trợ.
- Quy trình tạo, khóa, hợp nhất, chuyển quyền và xóa tenant.
- Session, token, tenant switching và thay đổi membership trong lúc phiên còn hoạt động.

### 9.4. Kiểm tra lỗi và tình huống đồng thời

Kiểm thử thêm các trường hợp context bị thiếu, sai định dạng, hết hạn hoặc không đồng nhất giữa các dịch vụ. Kiểm tra request đồng thời của hai tenant, tái sử dụng connection pool, cache warm/cold và retry sau lỗi. Những lỗi chỉ xuất hiện khi tái sử dụng trạng thái có thể gây rò rỉ dù kiểm thử request đơn lẻ đều thành công.

Kết quả cần ghi rõ tenant nguồn, tenant đích, danh tính, hành động, tài nguyên, lớp kiểm soát, kết quả mong đợi và kết quả thực tế. Khi phát hiện vi phạm, lưu bằng chứng tối thiểu cần thiết, tránh sao chép dữ liệu nhạy cảm của tenant khác vào báo cáo.

## 10. Vòng đời tenant và thay đổi phạm vi

Tenant boundary phải được duy trì trong toàn bộ vòng đời:

- **Tạo tenant:** cấp định danh duy nhất, tài nguyên, cấu hình, khóa và vai trò mặc định; xác minh không tái sử dụng nhầm tài nguyên của tenant khác.
- **Mời và thu hồi thành viên:** kiểm tra người mời có quyền, giới hạn vai trò, xác minh lời mời và vô hiệu quyền khi membership kết thúc.
- **Chuyển tenant hoặc chuyển quyền sở hữu:** xác minh thẩm quyền, cập nhật quan hệ dữ liệu và ghi lại lịch sử thay đổi.
- **Hợp nhất hoặc tách tenant:** xác định dữ liệu, tài nguyên, danh tính, tích hợp và khóa nào được chuyển; kiểm tra không trộn dữ liệu ngoài dự kiến.
- **Tạm ngưng tenant:** xác định quyền đăng nhập, API, tác vụ nền và tích hợp nào phải dừng; tránh để job cũ tiếp tục truy cập dữ liệu.
- **Xóa tenant:** áp dụng chính sách lưu giữ, xóa dữ liệu, backup, bản sao phân tích và secret; xác minh việc xóa hoàn tất theo yêu cầu.

Mọi thay đổi có thể mở rộng hoặc thu hẹp phạm vi truy cập đều cần chủ sở hữu, phê duyệt phù hợp, ghi vết và kế hoạch khôi phục. Khi tenant boundary thay đổi, cần cập nhật bản đồ tài sản, luồng dữ liệu và phạm vi kiểm thử.

## 11. Theo dõi và xử lý sự cố

Log và cảnh báo có thể giúp phát hiện truy cập chéo tenant hoặc lỗi cấu hình. Một sự kiện bảo mật hữu ích thường ghi nhận actor, tenant context, hành động, loại tài nguyên, kết quả cho phép/từ chối, nguồn gọi và thời điểm. Cần hạn chế ghi nội dung dữ liệu, token hoặc secret; quyền xem log cũng phải được kiểm soát.

Các tín hiệu cần chú ý gồm:

- Một danh tính liên tục yêu cầu tài nguyên thuộc tenant khác.
- Số lượng lớn yêu cầu bị từ chối do tenant mismatch.
- Một service account truy cập nhiều tenant ngoài mẫu hoạt động thông thường.
- Thay đổi bất thường về membership, role, policy hoặc cấu hình storage.
- Export, truy vấn hoặc tải tệp có phạm vi lớn bất thường.
- Worker xử lý job có tenant context không khớp với tài nguyên.

Khi nghi ngờ vi phạm tenant boundary, đội ngũ ứng phó cần xác định tenant bị ảnh hưởng, loại dữ liệu, thời gian, danh tính và thành phần liên quan; giới hạn đường truy cập; thu hồi token hoặc quyền có liên quan; bảo toàn bằng chứng; đánh giá các bản sao, cache, export và log; sau đó khắc phục nguyên nhân và kiểm thử lại toàn bộ đường đi tương tự.

## 12. Checklist rà soát

Trước khi đưa một tính năng đa tenant vào vận hành, hãy kiểm tra:

- [ ] Tenant được định nghĩa rõ ràng và có chủ sở hữu.
- [ ] Tenant context chỉ được tạo sau khi xác minh danh tính và membership.
- [ ] Người dùng thuộc nhiều tenant có quy trình chuyển tenant rõ ràng.
- [ ] Mọi thao tác trên tài nguyên đều kiểm tra tenant ownership và quyền.
- [ ] Truy vấn DB, join, RLS, connection pool và tác vụ bảo trì giữ đúng tenant scope.
- [ ] Cache, search, analytics, object storage và export được cách ly.
- [ ] Queue, worker, retry và webhook mang context đáng tin cậy và xác minh lại.
- [ ] Control plane, support tool và service account có quyền tối thiểu.
- [ ] Log, backup, restore và quy trình xóa tenant được quản lý theo phạm vi.
- [ ] Có kiểm thử chéo tenant cho đọc, ghi, xóa, tìm kiếm, export và các luồng bất đồng bộ.
- [ ] Thay đổi kiến trúc hoặc membership có quy trình rà soát và cập nhật bản đồ bề mặt tấn công.

## 13. Tự kiểm tra

1. Vì sao tenant ID do client gửi lên không đủ để chứng minh người dùng có quyền trong tenant đó?
2. Một hệ thống dùng chung cơ sở dữ liệu có thể thực thi tenant boundary bằng những lớp kiểm soát nào?
3. Vì sao cache key và job nền cần giữ tenant context?
4. Một nhân viên thuộc hai tenant phải được kiểm tra quyền như thế nào khi chuyển từ tenant A sang tenant B?
5. Ngoài API CRUD, những thành phần nào có thể làm rò rỉ dữ liệu giữa các tenant?

Tenant boundary là một thuộc tính xuyên suốt kiến trúc. Nó bắt đầu từ việc xác định tenant và membership, được thực thi trong từng quyết định truy cập, tiếp tục qua lưu trữ, cache, xử lý nền và vận hành, rồi được xác minh bằng kiểm thử chéo tenant và giám sát thay đổi. Khi mọi lớp đều giữ đúng phạm vi, một lỗi hoặc quyền của tenant này sẽ khó lan sang dữ liệu và tài nguyên của tenant khác.
