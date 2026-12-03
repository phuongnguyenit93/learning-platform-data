# Phân vùng dữ liệu cá nhân

Dữ liệu cá nhân có thể đi qua nhiều thành phần của hệ thống: biểu mẫu đăng ký, API, cơ sở dữ liệu giao dịch, công cụ phân tích, dịch vụ hỗ trợ khách hàng, bộ nhớ đệm, hàng đợi, nhật ký và bản sao lưu. Nếu các thành phần dùng chung một kho dữ liệu và cùng một đặc quyền truy cập, việc một chức năng bị lỗi hoặc một tài khoản bị chiếm có thể khiến thông tin của nhiều cá nhân bị lộ, sử dụng sai mục đích hoặc giữ lại quá thời hạn cần thiết.

**Phân vùng dữ liệu cá nhân (personal data partitioning / segregation)** là thiết kế các ranh giới lưu trữ, xử lý, truy cập và chia sẻ sao cho từng tập dữ liệu chỉ có thể được dùng bởi đúng chủ thể, đúng chức năng, đúng mục đích và đúng điều kiện được phép. Phân vùng có thể là ranh giới **logic** trong cùng cơ sở dữ liệu, ranh giới **vật lý** giữa các cơ sở dữ liệu/hạ tầng, ranh giới **quyền** giữa các dịch vụ, hoặc kết hợp nhiều lớp.

Bài học thuộc chương **Privacy by design** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Phân vùng được xem là một quyết định kiến trúc phải đánh giá **trước khi triển khai**: đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn, xác định ranh giới tin cậy và giảm bề mặt tấn công. Bản thân việc tách dữ liệu thành nhiều bảng hoặc nhiều máy chủ chưa chứng minh quyền riêng tư được bảo vệ; cần kiểm soát cả hành trình dữ liệu đi qua các vùng đó.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt phân loại dữ liệu, phân vùng logic, phân vùng vật lý, cô lập tenant, phân tách theo mục đích xử lý và mã giả hóa.
2. Lập bản đồ luồng dữ liệu cá nhân, nhận diện ranh giới tin cậy và xác định nơi có nguy cơ truy cập hoặc liên kết dữ liệu quá mức.
3. Chọn mô hình phân vùng phù hợp theo độ nhạy cảm, mục đích, phạm vi người dùng, tổ chức, môi trường, vùng địa lý và vòng đời dữ liệu.
4. Định nghĩa và thực thi chính sách truy cập ở lớp ứng dụng, dữ liệu, khóa mã hóa và luồng tích hợp; không phụ thuộc đơn thuần vào bộ lọc giao diện.
5. Thiết kế vòng đời dữ liệu, bản sao, log, analytics, backup và cơ chế xóa sao cho ranh giới bảo vệ không bị mất ở các hệ thống phụ trợ.
6. Kiểm thử truy cập chéo vùng/chéo tenant, tình huống lỗi, di chuyển dữ liệu và yêu cầu của chủ thể dữ liệu bằng bằng chứng có thể kiểm chứng.

## 2. Vì sao phân vùng là nguyên tắc thiết kế riêng tư?

Một cơ sở dữ liệu khách hàng thường chứa các nhóm thông tin với lý do sử dụng khác nhau: địa chỉ để giao hàng, số điện thoại để hỗ trợ giao dịch, thông tin thanh toán để đối soát, lịch sử thao tác để phát hiện gian lận, và số liệu tổng hợp cho phân tích sản phẩm. Nếu mọi dịch vụ được cấp quyền đọc toàn bộ bảng `customers`, một tài khoản dịch vụ phân tích có thể xem thông tin định danh chi tiết dù chỉ cần số lượng đơn hàng.

Phân vùng giải quyết vấn đề theo nguyên lý **giảm phạm vi tiếp xúc (blast radius)**:

- Dịch vụ chỉ thấy tập trường, bản ghi và thao tác thực sự phục vụ nhiệm vụ.
- Một lỗi phân quyền ở chức năng hỗ trợ không tự động mở quyền với dữ liệu thanh toán hay dữ liệu của tổ chức khác.
- Dữ liệu thu cho mục đích A không âm thầm chuyển sang mục đích B chỉ vì hai hệ thống chung hạ tầng.
- Vòng đời, thời hạn lưu, địa điểm xử lý và yêu cầu xóa được quản lý theo chính sách riêng của từng nhóm.
- Các tác vụ quản trị, sao lưu và điều tra được áp dụng kiểm soát đặc biệt vì có thể vượt qua ranh giới ở lớp ứng dụng.

**Giới hạn quan trọng:** phân vùng làm giảm tác động khi một thành phần bị xâm nhập nhưng không thay thế xác thực, ủy quyền, kiểm soát nguồn dữ liệu, mã hóa, giám sát, chính sách lưu giữ hoặc đánh giá rủi ro. Nó cũng không đồng nghĩa dữ liệu đã ẩn danh.

## 3. Phân biệt các khái niệm dễ nhầm

| Khái niệm | Câu hỏi giải quyết | Ví dụ | Điều chưa được bảo đảm |
| --- | --- | --- | --- |
| Phân loại dữ liệu (classification) | Dữ liệu nhạy cảm đến đâu? | Gắn nhãn `public`, `internal`, `restricted` | Nhãn không tự ngăn truy cập |
| Phân vùng logic | Dữ liệu nào thuộc vùng nào trong cùng hạ tầng? | `tenant_id`, schema riêng, chính sách theo hàng | Nếu thực thi sai, dữ liệu vẫn rò chéo vùng |
| Phân vùng vật lý | Vùng nào có hạ tầng hoặc cơ sở dữ liệu riêng? | Database hoặc cluster riêng cho khách hàng | Quyền admin/backup/network có thể vẫn dùng chung |
| Cô lập tenant (tenant isolation) | Dữ liệu tổ chức A có tách khỏi B không? | Mọi truy vấn xác minh tenant từ danh tính tin cậy | Chưa chắc tách theo mục đích hay độ nhạy cảm |
| Phân tách theo mục đích | Chức năng A được dùng dữ liệu vì mục đích nào? | Hỗ trợ đơn hàng chỉ xem trường cần cho hỗ trợ | Không tự quản lý thời hạn lưu hay quyền của chủ thể |
| Mã giả hóa (pseudonymization) | Có thể giảm lộ định danh trực tiếp không? | Dùng token thay email trong analytics | Vẫn có thể xác định lại khi có dữ liệu liên kết |
| Ẩn danh hóa (anonymization) | Dữ liệu có còn liên hệ tới cá nhân được không? | Tập số liệu tổng hợp đạt đánh giá tái nhận dạng phù hợp | Không thể chỉ đổi tên trường rồi tuyên bố ẩn danh |
| Sharding | Chia dữ liệu để mở rộng tải như thế nào? | Băm ID để phân bố các nút | Shard theo hiệu năng không tự là ranh giới bảo mật |

Một thiết kế có thể kết hợp nhiều loại phân vùng: tách theo tenant ở cấp database, tách nhóm trường nhạy cảm ở schema riêng, và chỉ xuất số liệu đã giảm định danh sang môi trường phân tích. Chọn mô hình cần dựa vào đe dọa và mục tiêu cụ thể, không dựa vào nhãn công nghệ.

## 4. Xác định những chiều cần phân vùng

### 4.1. Theo cá nhân và tổ chức sở hữu ngữ cảnh

Trong hệ thống đa khách hàng (multi-tenant), mỗi tenant có thể là một tổ chức sử dụng nền tảng; bên trong tenant có nhiều cá nhân và vai trò. Cần phân biệt **dữ liệu thuộc tổ chức** với **quyền truy cập hồ sơ từng cá nhân**: một nhân viên có quyền trong tenant A không mặc nhiên được xem mọi hồ sơ của A. Chính sách có thể cần kiểm tra quyền theo đối tượng, nhóm phụ trách hoặc quan hệ nghiệp vụ.

Mọi thao tác phải lấy tenant từ **ngữ cảnh đã xác thực và được máy chủ kiểm tra quyền**, không tin giá trị `tenant_id` do client gửi. Định danh bản ghi và object storage cũng phải được ràng buộc phạm vi; một ID có thể đoán được không được trở thành bằng chứng được phép đọc.

### 4.2. Theo loại dữ liệu và độ nhạy cảm

Các nhóm ví dụ: hồ sơ liên hệ, địa chỉ giao nhận, dữ liệu tài chính, tài liệu nhận dạng, dữ liệu hành vi, khóa bảo mật, dữ liệu hỗ trợ và hồ sơ cần bảo vệ đặc biệt theo bối cảnh nghiệp vụ. Nên đặt nhóm có mức bảo vệ cao vào vùng với quyền, khóa mã hóa, log truy cập và thời gian lưu phù hợp.

Không nên coi mọi chuỗi văn bản tự do là “không nhạy cảm”: ghi chú hỗ trợ, tên tệp, URL, ô tìm kiếm và dữ liệu đính kèm có thể chứa thông tin cá nhân. Luồng phân loại phải xét cả trường do người dùng tự nhập và metadata phát sinh.

### 4.3. Theo mục đích sử dụng

Ví dụ cùng một email có thể được dùng để đăng nhập, nhận thông báo giao dịch hoặc tiếp thị. Mục đích khác nhau có thể yêu cầu chính sách khác nhau về truy cập, thời hạn lưu và điều kiện sử dụng. Một dịch vụ tiếp thị không nên nhận thẳng toàn bộ hồ sơ từ hệ thống định danh chỉ vì các hệ thống cùng lưu email.

Mục đích phải trở thành **thuộc tính thực thi được**: mô tả trong policy, hợp đồng API, quyền service, tuyến dữ liệu xuất và sự kiện audit. Chỉ viết `purpose=marketing` trong tài liệu mà không kiểm tra trên đường dữ liệu thì chưa phân tách được.

### 4.4. Theo môi trường, vùng xử lý và giai đoạn vòng đời

Production, staging, development, data science và hỗ trợ vận hành cần ranh giới rõ. **Không sao chép nguyên dữ liệu sản xuất sang development** để sửa lỗi nếu có thể dùng dữ liệu tổng hợp hoặc đã biến đổi an toàn. Nếu yêu cầu lưu trữ hoặc xử lý theo vùng địa lý được áp dụng, cần xác định cả vùng lưu, vùng backup, nơi chạy xử lý, nơi gửi telemetry và đường hỗ trợ từ xa; một database đặt đúng vùng chưa chứng minh toàn bộ luồng đều ở vùng đó.

Phân vùng theo vòng đời cũng quan trọng: bản ghi đang hoạt động, bản ghi chờ xóa, bản ghi lưu trữ có điều kiện và bản sao dự phòng có thể cần quyền truy cập và quy trình xử lý khác nhau.

## 5. Lập bản đồ luồng và ranh giới tin cậy trước khi chọn công nghệ

Giả sử nền tảng bán hàng có thông tin khách hàng, đơn hàng và báo cáo. Một bản đồ luồng tối thiểu:

```mermaid
flowchart LR
    U[Khách hàng / nhân viên] --> G[API Gateway]
    G --> A[Ứng dụng nghiệp vụ]
    A --> P[Policy / Authorization]
    A --> I[(Kho định danh và liên hệ)]
    A --> O[(Kho đơn hàng)]
    A --> S[(Vùng dữ liệu hạn chế)]
    A --> E[Outbox / Event Router]
    E --> F[Luồng dữ liệu đã lọc theo mục đích]
    F --> N[(Kho phân tích giảm định danh)]
    A --> L[(Audit log hạn chế)]
    I --> B[(Backup có kiểm soát)]
    O --> B
    S --> B
```

Sơ đồ chỉ mang tính khái niệm; luồng thực tế cần thể hiện rõ vị trí mạng, khóa mã hóa, dịch vụ quản lý bí mật, nguồn danh tính, vùng triển khai và các bên nhận dữ liệu bên ngoài.

Với mỗi mũi tên, ghi rõ:

1. **Dữ liệu:** trường nào, mức nhạy cảm nào, có chứa định danh trực tiếp hay không?
2. **Nguồn và đích:** dịch vụ/actor nào gửi, dịch vụ nào nhận, họ có thể xác thực lẫn nhau không?
3. **Mục đích:** đích thực sự cần dữ liệu đó để làm gì? Có thể thay bằng dữ liệu ít chi tiết hơn không?
4. **Chính sách:** ai quyết định allow/deny, dựa trên identity, tenant, purpose, loại tài nguyên và điều kiện gì?
5. **Vòng đời:** giữ trong bao lâu, bản sao ở đâu, xóa và khôi phục như thế nào?
6. **Tình huống lỗi:** nếu thiếu ngữ cảnh tenant, không gọi được policy service hoặc chậm đồng bộ xóa, hệ thống xử lý ra sao?

Kết quả nên là một **data-flow inventory** có thể kiểm tra, không chỉ một hình sơ đồ.

## 6. Chọn chiến lược phân vùng phù hợp

### 6.1. Các mức ranh giới phổ biến

| Mô hình | Cấu trúc | Điểm mạnh | Rủi ro / chi phí |
| --- | --- | --- | --- |
| Chung database, chung bảng | Mỗi hàng có `tenant_id`; API và database thực thi bộ lọc | Dễ vận hành, tiết kiệm tài nguyên | Lỗi truy vấn, policy hoặc quyền DB có thể làm lộ chéo tenant |
| Chung database, schema riêng | Tổ chức dữ liệu theo schema, quyền DB theo schema | Ranh giới rõ hơn cho quyền và migration | Quyền admin, connection pool và tài nguyên vẫn chia sẻ |
| Database riêng theo tenant hoặc miền dữ liệu | Tách kết nối, credential, backup và policy theo phạm vi | Giảm phạm vi tác động của lỗi hoặc rò rỉ credential | Chi phí vận hành, triển khai và migration cao hơn |
| Hạ tầng / tài khoản cloud riêng | Tách mạng, IAM, khóa, tài nguyên và vận hành | Phù hợp vùng yêu cầu cô lập nghiêm ngặt | Độ phức tạp, giám sát và quản trị chi phí lớn |
| Vùng phân tách theo chức năng/mục đích | Kho vận hành, kho định danh, kho phân tích, kho hỗ trợ độc lập | Hạn chế lan truyền dữ liệu không cần thiết | Cần quản lý event, đồng bộ, xóa và lineage xuyên vùng |

Không có mô hình tốt nhất cho mọi tổ chức. Độ nhạy cảm, cam kết cô lập, tính chất đa tenant, yêu cầu truy vấn, khả năng vận hành, tính pháp lý và tác động khi bị xâm phạm là các tiêu chí lựa chọn.

### 6.2. Ra quyết định theo hậu quả

Nên ưu tiên ranh giới mạnh hơn khi một lỗi đơn lẻ có thể làm lộ lượng lớn dữ liệu nhạy cảm, khi có yêu cầu cô lập rõ ràng, hoặc khi nhân sự/nhà cung cấp vận hành không nên có khả năng xem nhiều vùng trong cùng một quyền. Ngược lại, mô hình chung bảng có thể phù hợp với dữ liệu ít nhạy cảm và quy mô lớn nếu chính sách truy cập được thực thi thống nhất, được kiểm thử nghiêm ngặt và có giới hạn tác động bổ sung.

Tách database nhưng dùng chung một tài khoản `root` cho mọi môi trường hoặc backup của mọi tenant vẫn để lại một ranh giới yếu. Ngược lại, dùng chung database có **kiểm tra quyền theo hàng**, `tenant_id` bắt buộc, ràng buộc khóa ngoại và quyền kết nối tối thiểu tốt hơn nhiều so với chỉ dựa trên bộ lọc UI.

### 6.3. Phân vùng không phải phân mảnh vì hiệu năng

Khi shard dữ liệu, một tenant có thể nằm ở nhiều shard hoặc nhiều tenant cùng nằm trên một shard. Định tuyến theo `shard_id` không xác minh người gọi được phép xem tenant đó. Luôn xác thực tenant và quyền độc lập với thuật toán chọn shard. Tương tự, partition theo ngày/tháng chỉ giúp truy vấn và lưu trữ; nếu người dùng vẫn truy cập được mọi partition, quyền riêng tư không được tăng.

## 7. Biến nhãn và ranh giới thành chính sách có thể thực thi

Nên định nghĩa tối thiểu các thuộc tính:

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `data_category` | Nhóm dữ liệu | `contact`, `order`, `identity_evidence` |
| `sensitivity` | Mức bảo vệ | `internal`, `restricted` |
| `tenant_id` | Phạm vi tổ chức | `tenant_42` |
| `subject_id` | Chủ thể liên quan | ID nội bộ không được coi là bằng chứng xác thực |
| `purpose` | Mục đích xử lý | `fulfillment`, `support`, `fraud_prevention` |
| `allowed_operations` | Thao tác có thể được phép | `read`, `update`, `export` |
| `retention_policy_id` | Quy tắc vòng đời | `orders_v2` |
| `region_policy` | Phạm vi lưu/xử lý được phép | `region_group_a` |
| `lineage_id` | Nguồn gốc và dữ liệu dẫn xuất | Liên kết các bản sao, export và sự kiện |

Nhãn phải có nguồn đáng tin cậy. Không cho client tự gửi `sensitivity=public` để khiến tài liệu bị hạ cấp bảo vệ. Khi không phân loại được, chọn mức bảo vệ mặc định đủ chặt cho đến khi chủ thể có thẩm quyền xử lý.

Ví dụ chính sách bằng lời:

> Nhân viên hỗ trợ đã xác thực chỉ được xem thông tin liên hệ của khách hàng thuộc tenant được phân công và có vụ việc hỗ trợ đang mở; không được truy cập thông tin thanh toán hoặc xuất danh sách hàng loạt. Dịch vụ analytics chỉ nhận tổng hợp đã giảm định danh theo mục đích được duyệt.

Chính sách này cần hiện diện trong API, truy vấn DB hoặc hệ thống ủy quyền, chứ không chỉ trong mô tả vai trò.

## 8. Thực thi cô lập ở API và tầng dữ liệu

### 8.1. Xác định tenant từ ngữ cảnh tin cậy

Ví dụ giả mã xử lý yêu cầu xem một hồ sơ:

```text
get_customer(request, verified_session):
    principal = require_authenticated(verified_session)
    tenant = resolve_authorized_tenant(principal, request.selected_tenant)
    if tenant is None:
        deny_and_audit("TENANT_NOT_AUTHORIZED")

    resource = repository.get_customer(
        tenant_id = tenant.id,
        customer_id = request.customer_id
    )
    if resource is None:
        return not_found_without_cross_tenant_details()

    if not policy_allows(
        principal = principal,
        action = "customer.read",
        resource = resource,
        purpose = verified_purpose(request),
        context = trusted_context(verified_session)
    ):
        deny_and_audit("POLICY_DENIED")

    return project_fields(resource, policy_visible_fields(principal, resource))
```

Đây là giả mã, không phải triển khai sẵn. `request.selected_tenant` chỉ là **lựa chọn** do người dùng nêu; máy chủ bắt buộc kiểm tra người đó có quyền trong tenant được chọn. Việc truy vấn dữ liệu theo tenant ngay từ đầu giảm khả năng trả nhầm hồ sơ trước khi kiểm tra quyền. Với tài nguyên không tồn tại hoặc không được phép xem, cần chọn phản hồi an toàn và nhất quán để hạn chế dò ID.

Đối với thao tác sửa, mọi bước phải thực thi cùng chính sách: đọc bản ghi, kiểm tra quyền, cập nhật và ghi audit. Không tách bước kiểm tra khỏi thao tác ghi theo cách cho phép trạng thái quyền thay đổi giữa chừng mà không được kiểm tra lại; sử dụng transaction hoặc cơ chế đảm bảo tính nhất quán phù hợp.

### 8.2. Bảo vệ truy vấn SQL khỏi thiếu phạm vi

Giả sử có bảng:

```sql
CREATE TABLE customer_contact (
    tenant_id   UUID NOT NULL,
    customer_id UUID NOT NULL,
    email       TEXT,
    phone       TEXT,
    PRIMARY KEY (tenant_id, customer_id)
);
```

Truy vấn có phạm vi:

```sql
SELECT customer_id, email
FROM customer_contact
WHERE tenant_id = :authorized_tenant_id
  AND customer_id = :customer_id;
```

`authorized_tenant_id` phải do backend suy ra từ ngữ cảnh đã xác thực và xác minh quyền; không lấy nguyên giá trị từ request. Dùng tham số truy vấn để chống SQL injection. Khóa chính gồm tenant và ID giúp giảm nhầm lẫn dữ liệu, nhưng **không thể tự ngăn** một truy vấn `SELECT` bỏ điều kiện tenant. Vì vậy cần kết hợp chính sách tại tầng cơ sở dữ liệu, quyền kết nối tối thiểu, repository API chuẩn hóa và kiểm thử.

Một số hệ quản trị hỗ trợ **row-level security (RLS)** để ép lọc hàng theo chính sách. Đây là lớp phòng vệ bổ sung, nhưng phải hiểu chính xác ngữ nghĩa hệ quản trị: tài khoản owner, vai trò đặc quyền, tùy chọn bypass, hàm chính sách và cách chuyển ngữ cảnh phiên đều có thể ảnh hưởng khả năng cô lập. Không dùng biến phiên do bất kỳ người gọi SQL nào cũng tự sửa được làm bằng chứng ủy quyền duy nhất. Với kết nối gộp (connection pooling), cần kiểm soát rò ngữ cảnh giữa request và transaction. Ở vùng yêu cầu cô lập nghiêm ngặt, cân nhắc role hoặc cơ sở dữ liệu riêng, đồng thời hạn chế khả năng chạy SQL tùy ý của tầng ứng dụng.

### 8.3. Ràng buộc khóa ngoại và các thao tác hàng loạt

Một lỗi phổ biến: bảng `orders` có `tenant_id`, nhưng khóa ngoại chỉ tham chiếu `customer_id`, dẫn tới đơn hàng của tenant A có thể liên kết nhầm hồ sơ của B. Thiết kế cần kiểm tra tính nhất quán tenant xuyên bảng, ví dụ ràng buộc khóa ngoại ghép `(tenant_id, customer_id)` ở những quan hệ tương ứng.

Các điểm phải kiểm tra riêng:

- `UPDATE` và `DELETE` với điều kiện tenant; lệnh hàng loạt có thể tác động nhiều hàng hơn dự kiến.
- Tìm kiếm, phân trang, sắp xếp, đếm tổng và xuất báo cáo; cả `total_count` cũng có thể làm lộ dữ liệu chéo vùng.
- `JOIN` giữa bảng hồ sơ, đơn hàng, hỗ trợ và quyền; phải bảo đảm các khóa liên kết luôn cùng phạm vi hợp lệ.
- Job bất đồng bộ chạy bằng service account; worker phải nhận ngữ cảnh tenant có nguồn gốc xác thực và kiểm tra lại chính sách khi thực hiện.
- Bộ nhớ đệm và object storage; quyền không được dựa vào tên file hay đường dẫn dễ đoán.

## 9. Phân tách quyền đọc, giải mã và truy cập khóa

Mã hóa dữ liệu khi truyền và khi lưu là cần thiết, nhưng không tự đủ để phân vùng nếu cùng một dịch vụ có thể giải mã mọi vùng. Thiết kế quyền khóa phải tương ứng với phạm vi dữ liệu:

- Tách quyền truy vấn bản ghi với quyền sử dụng khóa giải mã khi rủi ro yêu cầu; không cấp quyền quản trị khóa cho mọi dịch vụ chỉ vì chúng dùng chung database.
- Với nhóm dữ liệu đặc biệt nhạy cảm hoặc tenant cần cô lập cao, cân nhắc khóa riêng theo nhóm/tenant và policy khóa rõ ràng; lưu ý chi phí vận hành, xoay khóa, phục hồi và hiệu năng.
- Quản lý khóa qua dịch vụ phù hợp, có audit, hạn chế quyền xuất khóa, cấp quyền theo workload identity và vòng đời khóa; không lưu khóa cùng nơi với dữ liệu được bảo vệ dưới một quyền truy cập duy nhất.
- Không đưa bí mật hoặc giá trị đã giải mã vào log, trace, lỗi hoặc cache không được bảo vệ.
- Xác định cách xử lý khi dịch vụ khóa không sẵn sàng: thao tác cần giải mã phải từ chối hoặc dùng chính sách phục hồi được duyệt, không tự chuyển sang lưu plaintext.

**Phân biệt mã giả hóa và ẩn danh hóa:** thay email bằng token không làm mất hoàn toàn tính cá nhân nếu kho ánh xạ vẫn tồn tại hoặc có thể liên kết token qua nhiều bảng. Kho ánh xạ token ↔ định danh thật cần là một vùng được bảo vệ riêng, có quyền truy cập và thời hạn lưu riêng. Mã hóa theo khóa cũng không đồng nghĩa ẩn danh vì dữ liệu có thể giải mã.

## 10. Kiểm soát chuyển dữ liệu giữa các vùng

Phân vùng chỉ hiệu quả khi mọi đường vượt vùng được kiểm soát. Một sự kiện `customer.created` phát nguyên hồ sơ, số điện thoại, địa chỉ và tài liệu định danh lên event bus dùng chung có thể làm mất tác dụng cô lập ở database nguồn.

### 10.1. Hợp đồng chia sẻ theo mục đích

Nên thiết kế sự kiện/endpoint **theo nhu cầu của nơi nhận**, với schema tối thiểu, thay vì cho nơi nhận quyền đọc trực tiếp toàn bộ bảng nguồn. Ví dụ:

```json
{
  "event_type": "order.fulfillment_requested",
  "event_id": "evt_123",
  "tenant_id": "tenant_42",
  "order_id": "ord_009",
  "destination_ref": "delivery_ref_81",
  "purpose": "fulfillment",
  "schema_version": 2
}
```

Đây là dữ liệu giả định. `destination_ref` có thể là tham chiếu đến dịch vụ giao nhận được phân quyền, thay vì đưa địa chỉ vào một bus có quá nhiều subscriber. Nếu cần địa chỉ thật, consumer phải nhận qua một API được bảo vệ và chỉ cho đúng đơn hàng. Không coi trường `purpose` tự khai trong payload là chứng cứ hợp lệ; phải xác thực nguồn và kiểm tra quyền của nơi nhận.

Một luồng chia sẻ cần có: bên gửi, bên nhận, mục đích, trường được phép, loại dữ liệu, kiểm tra quyền tại điểm xuất, bảo vệ truyền tải, thời gian lưu của consumer, log truy vết và cơ chế thu hồi/sửa/xóa khi phù hợp.

### 10.2. Kho phân tích là vùng riêng

Analytics thường cần sự kiện sản phẩm và chỉ số tổng hợp, không cần tên, email hay số điện thoại. Có thể chuyển dữ liệu đã giảm định danh, loại bỏ trường tự do không kiểm soát, giới hạn khả năng join và chỉ cho truy vấn được duyệt. Tuy nhiên, một mã định danh ổn định dùng xuyên mọi sản phẩm vẫn có thể tạo hồ sơ hành vi cá nhân; cần đánh giá khả năng tái nhận dạng và kết hợp dữ liệu.

Nơi nhận chỉ có số liệu tổng hợp chưa chắc luôn an toàn: nhóm quá nhỏ hoặc dữ liệu nhiều chiều có thể cho phép suy ra thông tin của một cá nhân. Cân nhắc ngưỡng nhóm nhỏ, tổng hợp phù hợp và kiểm soát truy vấn dựa trên rủi ro. Không gọi dữ liệu “anonymous” khi chưa đánh giá bằng chứng thực tế.

### 10.3. Công cụ hỗ trợ và quyền quản trị

Nhân viên hỗ trợ có thể cần xem dữ liệu khách hàng để giải quyết vụ việc, nhưng chỉ thấy trường cần thiết và các bản ghi liên quan. Giao diện masking có thể hữu ích, tuy nhiên API phải giới hạn dữ liệu được trả về. Các truy cập đặc biệt (break-glass) cần xác minh, phạm vi hạn chế, lý do, thời hạn và audit độc lập; không để tài khoản admin chung có thể đọc mọi tenant mà không lưu dấu vết.

## 11. Vòng đời dữ liệu và việc xóa xuyên vùng

Ranh giới phải duy trì từ **thu thập → xử lý → sao chép → lưu trữ → chỉnh sửa → xóa**. Mỗi vùng nên có chủ sở hữu, mục đích, thời hạn lưu và chính sách xử lý yêu cầu liên quan đến dữ liệu cá nhân.

### 11.1. Tránh sao chép vô hạn

Mỗi bản sao làm tăng bề mặt tấn công và độ khó khi sửa/xóa:

- Cache có thể giữ bản ghi sau khi quyền bị thu hồi.
- Search index có thể chứa email, tên và nội dung tài liệu dù database nguồn đã xóa.
- Data warehouse có thể lưu bản lịch sử đã mã giả hóa nhưng vẫn liên kết được với cá nhân.
- File export có thể nằm trong object storage, email hoặc hệ thống ticket ngoài quy trình xóa.
- Backup thường giữ dữ liệu theo chu kỳ riêng và không thể sửa từng bản ghi như kho đang hoạt động.

Vì vậy, cần một **inventory bản sao và lineage** đủ để biết dữ liệu nào đã đi đâu, ai sở hữu và cơ chế làm sạch tương ứng.

### 11.2. Xóa và hạn chế xử lý theo chính sách

Không thể coi `DELETE FROM primary_table` là đã xử lý xong toàn bộ vòng đời. Một quy trình cần xác định dữ liệu nào phải xóa, dữ liệu nào được phép giữ theo nghĩa vụ hoặc chính sách đã được xác định, thực hiện với cache/index/consumer, và lưu bằng chứng hoàn tất mà không giữ lại nội dung cá nhân không cần thiết.

Ví dụ quy trình khái niệm:

```mermaid
flowchart TD
    R[Yêu cầu xóa / hết thời hạn lưu] --> V[Xác minh phạm vi và chính sách]
    V --> M[Lập danh sách bản ghi và các vùng liên quan]
    M --> D[Xóa hoặc hạn chế dữ liệu nguồn theo quyết định]
    D --> E[Phát sự kiện tombstone có xác thực]
    E --> C[Xử lý cache, index và hệ thống nhận]
    E --> W[Xử lý analytics / derived data theo chính sách]
    C --> Q[Đối soát kết quả]
    W --> Q
    Q --> A[Ghi audit tối thiểu và theo dõi phần còn tồn]
```

Sự kiện xóa cần xác thực nguồn, định danh đủ để tìm bản sao nhưng tránh phát tán dữ liệu nhạy cảm. Xử lý consumer nên **idempotent** và có retry có giới hạn. Nếu một consumer thất bại, phải có hàng đợi lỗi, cơ chế khắc phục và báo cáo trạng thái; không đánh dấu hoàn thành khi chưa có đủ bằng chứng.

### 11.3. Bản sao lưu và khôi phục

Backup là một vùng có bảo mật và vòng đời riêng. Cần kiểm soát người có thể truy cập, giải mã, khôi phục, vùng lưu và thời hạn giữ. Việc xóa bản ghi trong backup có thể không khả thi theo từng object; khi đó phải có cơ chế ràng buộc thời hạn backup, hạn chế việc dùng lại dữ liệu đã xóa, và **tái áp dụng các tombstone/yêu cầu xóa** khi khôi phục vào môi trường hoạt động, trong phạm vi chính sách và nghĩa vụ áp dụng.

Không khôi phục dữ liệu backup chứa thông tin nhạy cảm vào dev hoặc công cụ phân tích chỉ vì dễ thao tác. Cần diễn tập phục hồi cả dữ liệu lẫn các chính sách quyền, khóa, vùng lưu và danh sách xóa còn hiệu lực.

## 12. Các vùng dễ bị bỏ sót: log, trace, cache, search và pipeline

**Log và trace** thường chứa đường dẫn, tham số truy vấn, user ID, email, nội dung exception và request body. Đây cũng là dữ liệu có thể liên hệ với cá nhân. Chỉ ghi trường phục vụ điều tra, che/mã giả hóa theo nhu cầu, không ghi token hoặc toàn bộ payload nhạy cảm. Hệ thống quan sát cần quyền truy cập và thời hạn lưu riêng.

**Cache** phải đưa phạm vi tenant và policy cần thiết vào khóa định danh; một khóa `customer:123` thiếu tenant có thể dẫn tới trả nhầm hồ sơ giữa tổ chức. Khi quyền thay đổi, cần xác định cách invalidation hoặc kiểm tra lại quyền trước khi trả dữ liệu, không coi một lần cache hit là bằng chứng được phép đọc.

**Search index** phải áp dụng bộ lọc an toàn được thực thi tại nguồn trả kết quả, bao gồm kết quả hiển thị, gợi ý tìm kiếm và số lượng kết quả. Chỉ ẩn các trường nhạy cảm ở UI nhưng gửi toàn bộ document vào trình duyệt vẫn là rò rỉ.

**Hàng đợi/event bus** phải có danh sách consumer được phép, schema tối thiểu, giới hạn thời gian lưu, chính sách dead-letter queue và quyền truy cập quản trị. Dead-letter queue đôi khi chứa payload nhạy cảm tồn đọng lâu hơn nguồn chính.

**Tệp export và object storage** cần kiểm soát quyền theo tenant, người nhận, mục đích và TTL phù hợp; URL ký phải ngắn hạn, có ràng buộc phạm vi và không gửi qua kênh công khai. Chỉ đổi tên file hoặc đặt object dưới thư mục `/tenant-a/` không tạo ranh giới quyền thật nếu credential có thể đọc toàn bộ bucket.

## 13. Phòng vệ chiều sâu và xử lý lỗi an toàn

Các lớp bảo vệ nên bổ trợ độc lập:

| Lớp | Biện pháp | Lỗi mà lớp này giúp giảm |
| --- | --- | --- |
| Xác thực | Phiên cá nhân/workload được xác minh | Người gọi không rõ danh tính |
| Ủy quyền | Kiểm tra tenant, đối tượng, hành động và mục đích | Người đã đăng nhập vẫn truy cập quá quyền |
| Dữ liệu | Ràng buộc tenant, quyền DB, RLS được cấu hình đúng nếu áp dụng | Lập trình viên quên lọc trong một truy vấn |
| Bí mật và khóa | Phân quyền credential, KMS, khóa tách theo mức cần thiết | Một dịch vụ bị lộ credential giải mã toàn hệ thống |
| Mạng và vận hành | Private networking, IAM tối thiểu, audit truy cập quản trị | Truy cập trực tiếp hoặc vượt API |
| Luồng xuất | API/event schema tối thiểu, kiểm tra consumer | Dữ liệu bị phát tán sang hệ thống không cần thiết |
| Quan sát | Audit quyết định allow/deny, cảnh báo truy xuất bất thường | Lạm dụng khó phát hiện hoặc truy vết |

Khi thiếu tenant, thiếu mục đích hợp lệ hoặc không xác minh được quyền, thao tác nhạy cảm phải **từ chối theo mặc định**. Không mặc định `tenant_id = ALL`, không bỏ bộ lọc khi query policy thất bại, không trả dữ liệu chưa phân loại vì “chưa kịp gắn nhãn”.

Với tác vụ phân tích hoặc báo cáo, có thể dùng trạng thái hoãn/chờ phê duyệt thay vì cung cấp dữ liệu rộng hơn. Nếu hệ thống quản lý khóa không khả dụng, không chuyển sang dữ liệu plaintext. Nếu pipeline xóa gặp lỗi, giữ trạng thái chưa hoàn tất và xử lý lại; không làm mất bằng chứng yêu cầu.

## 14. Thiết kế API và batch job để giữ nguyên ngữ cảnh phân vùng

Một điểm thất bại là API trực tuyến kiểm tra tenant đúng, nhưng background job nhận `customer_id` rồi truy cập dữ liệu bằng quyền quản trị rộng, bỏ qua tenant. Ngữ cảnh cần được truyền và xác minh đúng cách ở mọi bước.

Ví dụ hợp đồng job:

```json
{
  "job_id": "job_572",
  "requested_by": "user_pseudonymous_18",
  "tenant_id": "tenant_42",
  "operation": "report.generate",
  "scope": "orders",
  "purpose": "business_reporting",
  "authorization_ref": "authz_decision_44",
  "expires_at": "2026-12-04T10:00:00Z"
}
```

Đây là ví dụ minh họa. Worker không thể đơn giản tin `tenant_id`, `requested_by` hoặc `authorization_ref` trong payload nếu bất kỳ client nào có thể tạo/sửa message. Job cần được tạo bởi thành phần đáng tin cậy, queue có xác thực nguồn và quyền publish chặt chẽ, worker kiểm tra thời hạn/phạm vi và đánh giá lại điều kiện tại thời điểm chạy nếu quyền có thể đã thay đổi. Việc dùng service account quyền cao phải được giảm thiểu bằng IAM và kiểm soát ở tầng dữ liệu.

Các thao tác retry cũng phải gắn với tenant và mục đích ban đầu. Không dùng batch “reprocess all customers” không có biện pháp xác minh rõ điều kiện truy cập. Quản trị viên chạy migration cần có kịch bản, phạm vi, thời hạn, kiểm toán và cơ chế rollback đã được đánh giá.

## 15. Ví dụ xuyên suốt: nền tảng thương mại điện tử nhiều tenant

### 15.1. Bối cảnh

Nền tảng phục vụ nhiều cửa hàng, mỗi cửa hàng quản lý khách mua và đơn hàng. Các dịch vụ gồm `identity`, `orders`, `fulfillment`, `support`, `analytics` và `audit`. Cần bảo vệ dữ liệu cá nhân trước truy cập chéo cửa hàng, nhân viên nội bộ quá quyền và sự lan truyền thông tin từ vận hành sang analytics.

**Quy tắc nghiệp vụ giả định:** một nhân viên cửa hàng chỉ xem đơn hàng thuộc cửa hàng được phân công; bộ phận giao hàng chỉ nhận thông tin giao nhận cần thiết của đơn đang xử lý; nhóm phân tích chỉ được dùng dữ liệu giảm định danh đã phê duyệt; nhân viên hỗ trợ trung tâm chỉ được xem hồ sơ trong phạm vi vụ việc được giao.

### 15.2. Chia vùng và quyền

| Vùng | Dữ liệu chính | Ai cần quyền | Ranh giới bổ sung |
| --- | --- | --- | --- |
| Identity | Email đăng nhập, yếu tố xác thực, trạng thái tài khoản | Dịch vụ định danh | Credential và khóa tách; dịch vụ khác chỉ hỏi kết quả xác thực |
| Contacts | Địa chỉ, điện thoại, người nhận | Đơn hàng/giao hàng theo nhu cầu | API trả đúng trường và đơn được phép |
| Orders | Đơn, sản phẩm, trạng thái | Nhân viên đúng tenant và dịch vụ đơn | Chặn chéo tenant, quyền theo vai trò và trạng thái |
| Sensitive operations | Thay đổi quyền, xuất dữ liệu lớn | Chủ thể có quyền cao, đúng mục đích | Step-up/JIT nếu phù hợp, audit, hạn mức |
| Analytics | Sự kiện đã lọc, báo cáo tổng hợp | Nhóm phân tích | Không truy cập kho identity/contacts trực tiếp |
| Audit / Backup | Bằng chứng truy cập, bản sao dữ liệu | Nhóm vận hành chuyên trách | Quyền riêng, thời hạn lưu và khóa |

### 15.3. Một request xuất báo cáo

1. Người dùng đã xác thực chọn cửa hàng A. Máy chủ xác minh người đó thuộc A và có quyền xuất báo cáo phù hợp.
2. API xác minh loại báo cáo và phạm vi bản ghi, dùng truy vấn có ràng buộc `tenant_id = A` và các điều kiện quyền đối tượng.
3. Job báo cáo được tạo bởi service đáng tin cậy, chứa ngữ cảnh tenant, scope, mục đích và thời hạn.
4. Worker xác minh job và quyền còn hợp lệ, chỉ lấy các trường cần thiết; giới hạn dung lượng/trường dữ liệu theo chính sách.
5. Tệp được lưu tại vùng object storage có quyền tách, TTL, logging và URL tải có phạm vi/thời hạn; báo cáo cho cửa hàng A không lẫn bản ghi của B.
6. Khi tệp hết hạn hoặc có yêu cầu xóa hợp lệ, hệ thống thực thi vòng đời cho tệp và mọi bản sao do hệ thống quản lý.

### 15.4. Một lỗi cần phòng tránh

Đoạn mã minh họa nguy hiểm:

```sql
-- Sai: điều kiện tenant bị bỏ sót
SELECT * FROM orders WHERE customer_id = :customer_id;
```

Nếu `customer_id` không duy nhất toàn hệ thống hoặc có thể bị đoán, truy vấn này có thể trả về dữ liệu của tenant khác. Ngay cả khi ID duy nhất, yêu cầu thiếu ràng buộc tenant vẫn không kiểm tra quyền. Phương án an toàn cần kiểm tra tenant từ danh tính đã xác minh và quyền thao tác, thêm điều kiện tenant ở truy vấn, giới hạn các trường trả về; tại DB có thể thêm lớp kiểm soát theo hàng/role để tránh lỗi một điểm.

### 15.5. Kiểm tra sau thiết kế

Đội kiến trúc cần chứng minh điều gì xảy ra nếu `support-service` bị chiếm quyền: dịch vụ có thể đọc tất cả khách hàng hay chỉ hồ sơ trong vụ việc? Nếu token của job báo cáo bị phát lại, worker có chặn? Nếu nhân viên A chuyển sang cửa hàng B, cache có vô tình trả dữ liệu A không? Nếu phải khôi phục backup cũ, dữ liệu đã bị xóa có quay lại hoạt động không?

Đây là các câu hỏi về **ranh giới thật**, không giải quyết được chỉ bằng việc đặt tên schema hay bucket.

## 16. Threat model và kiểm thử âm tính

Một kế hoạch test phải bao gồm cả đường đi hợp lệ và các cách cố vượt ranh giới. Mỗi trường hợp nên xác định trạng thái khởi tạo, request, kết quả mong đợi, bằng chứng log/audit và người chịu trách nhiệm xác nhận.

| Kịch bản kiểm thử | Kết quả mong đợi |
| --- | --- |
| User thuộc tenant A thay `tenant_id` thành B trong URL/body | Bị chặn từ quyền máy chủ; không lộ dữ liệu hoặc tổng số bản ghi B |
| Đoán trực tiếp ID bản ghi của tenant B | Không thể đọc/sửa; phản hồi không tiết lộ dữ liệu nhạy cảm |
| Service analytics gọi API xem thông tin định danh chi tiết | Bị từ chối theo quyền service và mục đích |
| Query thiếu bộ lọc tenant trong code mới | Lớp dữ liệu/kiểm thử phát hiện, không trả dữ liệu chéo vùng |
| Worker nhận message giả mạo tenant và scope | Từ chối do không xác minh nguồn hoặc điều kiện quyền |
| Quyền người dùng bị thu hồi khi job đang chờ | Job đánh giá lại điều kiện cần thiết trước khi xuất |
| Cache key trùng giữa A và B | Không trả dữ liệu chéo tenant; có test cache hit/cold |
| Search/autocomplete trên từ khóa của tenant B | Không lộ gợi ý, kết quả hoặc số lượng |
| Log hoặc dead-letter queue chứa payload nhạy cảm | Kiểm thử chính sách lọc, masking và giới hạn quyền lưu |
| Database hoặc policy service mất kết nối | Thao tác nhạy cảm từ chối an toàn, không bỏ điều kiện quyền |
| Khôi phục backup có dữ liệu đã xóa | Tái áp dụng quyết định xóa/hạn chế và kiểm chứng kết quả |
| Migration chuyển tenant sang database mới | Không đổi quyền ngoài chủ đích; kiểm tra đồng bộ và chống đọc hai phía sai phạm vi |

Cũng cần kiểm thử hành vi **tương quan/side channel**: thời gian phản hồi, thông báo lỗi, tổng số bản ghi hoặc sự tồn tại của object có thể tiết lộ thông tin dù nội dung không được trả về. Không phải mọi khác biệt thời gian đều là lỗ hổng, nhưng cần đánh giá các trường hợp có khả năng khai thác thực tế.

## 17. Vận hành, quan sát và cải tiến sau triển khai

Các quyết định kiến trúc cần được chuyển thành dữ liệu vận hành để phát hiện sự vi phạm phân vùng:

- **Audit** khi đọc/sửa/xuất nhóm dữ liệu nhạy cảm: actor/workload đáng tin cậy, tenant, mục đích được kiểm chứng, phạm vi, kết quả allow/deny, thời điểm và correlation ID; không lưu dữ liệu gốc trong audit nếu không cần.
- **Cảnh báo** về truy vấn xuyên tenant, hành vi xuất bất thường, dịch vụ truy cập vùng chưa từng được phép, truy cập khóa nhạy cảm, break-glass và thay đổi chính sách phân vùng.
- **Inventory** các vùng, luồng dữ liệu, người sở hữu, hệ thống nhận, bản sao, backup, key và chính sách lưu giữ; cập nhật khi thêm endpoint hoặc consumer.
- **Rà soát quyền** định kỳ và khi thay đổi vai trò, chấm dứt hợp đồng hoặc loại bỏ dịch vụ; thu hồi credential không còn dùng.
- **Đánh giá hiệu năng** để tránh giải pháp vô tình bỏ điều kiện quyền vì truy vấn chậm. Chỉ tối ưu sau khi có phương án giữ được bất biến bảo mật.

### 17.1. Chỉ số tham khảo

| Chỉ số | Điều cần hiểu | Lưu ý |
| --- | --- | --- |
| Tỷ lệ API/dataset có xác định owner và classification | Biết quản lý được bao nhiêu tài sản | Một nhãn có thể sai hoặc lỗi thời |
| Tỷ lệ luồng dữ liệu có kiểm soát mục đích và quyền | Bao nhiêu đường vượt vùng có policy thực thi | Cần kiểm toán cả consumer và export ngoài hệ thống |
| Số trường nhạy cảm được truyền không cần thiết | Hiệu quả giảm dữ liệu | Cần review schema theo từng luồng |
| Số lần truy cập bị từ chối chéo tenant | Dấu hiệu dò quyền hoặc lỗi tích hợp | Không mặc nhiên mọi lần từ chối là tấn công |
| Độ trễ đáp ứng yêu cầu xóa/sửa dữ liệu | Khả năng quản lý vòng đời xuyên vùng | Tách trạng thái nguồn, replica, index và backup |
| Số vùng dùng chung credential/key đặc quyền | Phạm vi tác động của một quyền bị lộ | Cần xem xét quyền thực tế, không chỉ số lượng key |
| Kết quả bài kiểm thử âm tính sau migration | Khả năng duy trì cô lập theo thời gian | Chạy sau thay đổi policy, schema, queue hoặc cache |

Giảm số truy cập bị từ chối không phải luôn tốt; đôi khi chỉ là thiếu audit. Chỉ số phải được đối chiếu với diễn tập có kiểm soát, độ bao phủ telemetry, phản hồi của nhóm vận hành và kết quả review chính sách.

## 18. Bài tập thực hành

### Tình huống

Một nền tảng SaaS phục vụ 40 tổ chức. Các tổ chức dùng chung một database `customers` có `tenant_id`. Dịch vụ hỗ trợ khách hàng có quyền `SELECT` toàn bộ bảng để giải quyết sự cố nhanh. Một job analytics mỗi đêm sao chép `customer_id`, email, địa chỉ, lịch sử mua hàng sang kho dữ liệu chung. Cache dùng khóa `profile:<customer_id>`. Mỗi lần xuất dữ liệu, một worker dùng credential DB quản trị để lấy bản ghi theo `customer_id` và lưu file trong bucket chung. Khi khách hàng yêu cầu xóa, hệ thống chỉ xóa hàng trong `customers`.

### Yêu cầu

1. Liệt kê tối thiểu **sáu ranh giới** hoặc thành phần có nguy cơ lộ dữ liệu và chỉ rõ cách dữ liệu có thể vượt phạm vi hợp lệ.
2. Đề xuất mô hình phân vùng khả thi, giải thích vì sao chọn shared-table + RLS/ABAC, schema riêng, database riêng hoặc kết hợp. Nêu giới hạn của mô hình chọn.
3. Viết chính sách truy cập cụ thể cho nhân viên hỗ trợ, worker xuất và dịch vụ analytics: chủ thể, tenant, mục đích, trường dữ liệu, thao tác và thời hạn.
4. Chỉnh lại thiết kế cache key, truy vấn worker, tệp export và đường dữ liệu analytics để tránh truy cập chéo tenant và chia sẻ thông tin không cần thiết.
5. Lập quy trình xử lý yêu cầu xóa ở source, cache, data warehouse, search, object storage và backup; nêu cách chứng minh hoàn thành.
6. Đề xuất tối thiểu **năm kiểm thử âm tính** và **ba chỉ số vận hành** để chứng minh phân vùng vẫn hoạt động sau một đợt migration.

### Gợi ý đối chiếu

Những ranh giới rủi ro gồm quyền `SELECT` toàn bảng của support, bản sao analytics chứa định danh trực tiếp, cache không có tenant, worker có quyền quản trị, bucket export dùng chung, thiếu kiểm soát file URL, và quy trình xóa chỉ ở nguồn. Có thể giữ shared table ở giai đoạn đầu nếu policy theo tenant được thực thi tại API và DB, khóa liên kết có phạm vi tenant, quyền service giới hạn; nhưng cần đánh giá tác động khi role DB hoặc collector bị lộ. Analytics nên nhận tập dữ liệu tối thiểu theo mục đích, tránh email và địa chỉ khi không cần; worker phải lấy tenant từ job đáng tin cậy và kiểm tra quyền. Cache cần scope và cơ chế invalidation, export cần phân quyền/TTL, còn việc xóa phải được theo dõi xuyên hệ thống có xử lý lỗi và thời hạn backup.

## 19. Checklist cho review thiết kế

- [ ] Tài sản và mọi bản sao dữ liệu cá nhân đã được nhận diện, phân loại và gán owner.
- [ ] Có data-flow diagram ghi rõ ranh giới tin cậy, mục đích, tenant, vùng xử lý và điều kiện chia sẻ.
- [ ] Mỗi dịch vụ chỉ nhận trường và bản ghi cần thiết theo nhiệm vụ đã xác minh.
- [ ] Tenant, chủ thể, hành động và mục đích được kiểm tra tại điểm thực thi có thẩm quyền.
- [ ] Truy vấn, khóa ngoại, tìm kiếm, cache, object storage và batch job không cho phép truy cập chéo tenant.
- [ ] Cấu hình DB/IAM/KMS cung cấp phòng vệ chiều sâu; quyền admin và backup được kiểm soát riêng.
- [ ] Mã giả hóa được phân biệt với ẩn danh; kho ánh xạ định danh và khóa được bảo vệ.
- [ ] Event, analytics, export và log chỉ chứa dữ liệu cần thiết, có người nhận và thời hạn lưu rõ.
- [ ] Chính sách xóa/sửa/hạn chế xử lý đi qua mọi bản sao có quản lý, có xử lý trường hợp lỗi và backup.
- [ ] Môi trường development, staging và hỗ trợ không nhận nguyên dữ liệu production ngoài chính sách kiểm soát.
- [ ] Trường hợp thiếu ngữ cảnh hoặc lỗi hệ thống xử lý theo mặc định an toàn.
- [ ] Đã có bài kiểm thử âm tính, kiểm tra side channel và diễn tập migration/khôi phục.
- [ ] Quyền đặc biệt và các đường chuyển dữ liệu có audit, cảnh báo và quy trình rà soát.

## 20. Ghi nhớ

Phân vùng dữ liệu cá nhân là **thiết kế ranh giới sử dụng dữ liệu**, không chỉ là quyết định chia bảng hoặc đặt database ở đâu. Hãy bắt đầu bằng luồng dữ liệu, mục đích xử lý, vai trò và kịch bản lạm dụng; sau đó chọn ranh giới logic/vật lý tương xứng, thực thi đặc quyền tối thiểu tại API, database, IAM và khóa mã hóa. Đặc biệt phải theo dấu dữ liệu khi chuyển sang queue, analytics, cache, log, bản sao lưu và tệp xuất, vì đó là nơi các ranh giới dễ bị phá vỡ. Một kiến trúc bảo vệ quyền riêng tư cần kiểm thử được cả đường truy cập hợp lệ lẫn hành vi truy cập sai phạm vi, duy trì mặc định an toàn khi lỗi và có khả năng chứng minh việc lưu giữ, chỉnh sửa, xóa đúng chính sách trong toàn bộ vòng đời.
