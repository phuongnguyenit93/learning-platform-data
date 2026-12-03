# Phân vùng dữ liệu nhạy cảm

## 1. Vì sao dữ liệu nhạy cảm cần được phân vùng?

**Compartmentalization (phân vùng, chia khoang bảo mật)** là nguyên tắc thiết kế tổ chức tài nguyên, dữ liệu, quyền và đường truy cập thành các **miền có ranh giới kiểm soát rõ ràng**. Một sự cố, tài khoản bị chiếm quyền hoặc một đoạn mã xử lý lỗi trong miền này không nên tự động cho phép kẻ tấn công truy cập toàn bộ dữ liệu ở các miền khác.

Hãy hình dung hệ thống đặt hàng phục vụ hàng trăm doanh nghiệp. Dữ liệu khách hàng, hồ sơ thanh toán và đơn hàng của doanh nghiệp A không được lộ sang doanh nghiệp B; nhật ký vận hành không được trở thành bản sao đầy đủ của thông tin cá nhân; tài khoản của dịch vụ gửi email không được đọc toàn bộ hồ sơ thanh toán. Nếu mọi dữ liệu cùng nằm trong một kho, dùng chung một credential quyền rộng và không có kiểm soát theo đối tượng, chỉ cần một đường truy cập sai là ảnh hưởng có thể lan khắp hệ thống.

**Phân vùng dữ liệu nhạy cảm** không chỉ là chia database thành nhiều bảng hay bật mã hóa ổ đĩa. Nó kết hợp:

- **Phân loại dữ liệu:** xác định dữ liệu nào nhạy cảm, vì sao, ai chịu trách nhiệm và được dùng vào mục đích gì.
- **Ranh giới tin cậy:** xác định miền nào có thể nhận, xử lý, lưu giữ hoặc truyền dữ liệu; dữ liệu vượt ranh giới cần được kiểm tra.
- **Phân quyền thực tế:** mỗi principal/workload chỉ được thao tác trên dữ liệu cần thiết, trong phạm vi tenant, nhiệm vụ và thời điểm.
- **Tách miền lỗi và quyền:** hạn chế tác động nếu một dịch vụ, khóa hoặc tài khoản bị xâm nhập.
- **Kiểm soát vòng đời:** sao lưu, bản sao, log, cache, search, sự kiện, dữ liệu thử nghiệm, lưu trữ và hủy phải giữ ranh giới thích hợp.
- **Bằng chứng kiểm chứng:** thử cả truy cập hợp lệ, truy cập chéo vùng và tác động khi một tầng kiểm soát không hoạt động.

Bài thuộc chương **Compartmentalization** của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Mục tiêu của module là vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi bảo vệ hệ thống**, xác định **trust boundary**, giảm **attack surface** và đánh giá quyết định kiến trúc trước triển khai.

Sau bài học, người học có thể:

1. Lập sơ đồ và danh mục vùng dữ liệu theo độ nhạy, tenant, mục đích, môi trường và đối tượng được phép truy cập.
2. Chọn mô hình chia vùng phù hợp: tách bảng/schema, database, tài khoản, cụm lưu trữ, mạng, khóa mã hóa hoặc dịch vụ.
3. Phân biệt **cách ly logic**, **cách ly quyền**, **cách ly bằng mật mã** và **cách ly hạ tầng**; nhận diện giới hạn của mỗi lớp.
4. Thiết kế dữ liệu đi qua API, queue, cache, search, analytics, backup và log mà không tự mở rộng phạm vi truy cập.
5. Xử lý quyền admin, tác vụ nền, sự cố, khóa bị lộ và nhu cầu hỗ trợ chéo tenant mà không phá vỡ ranh giới.
6. Kiểm thử, đo phạm vi ảnh hưởng và ghi quyết định kiến trúc có bằng chứng.

## 2. Phân loại dữ liệu và định nghĩa ranh giới bảo vệ

Không có một mô hình phân vùng duy nhất cho mọi tổ chức. Trước tiên, phân loại **theo tác động và mục đích sử dụng**, rồi chọn vị trí lưu trữ, quyền và biện pháp kiểm soát.

| Loại dữ liệu ví dụ | Đặc điểm | Cách xử lý cần xem xét |
| --- | --- | --- |
| Dữ liệu công khai | Có thể được công bố có chủ đích | Kiểm soát tính toàn vẹn, nguồn công bố, chống giả mạo |
| Dữ liệu nội bộ | Quy trình, báo cáo không dành cho bên ngoài | Giới hạn tài khoản tổ chức và phạm vi chức năng |
| Dữ liệu cá nhân/khách hàng | Họ tên, liên hệ, hồ sơ giao dịch, lịch sử hỗ trợ | Giới hạn tenant/mục đích, trường nhạy cảm, thời gian lưu |
| Dữ liệu thanh toán nhạy cảm | Thông tin liên quan thanh toán, token, thông tin tài chính | Phân vùng mạnh, chỉ xử lý những trường được phép, tránh bản sao không cần |
| Dữ liệu xác thực và bí mật | API key, private key, signing secret, credential | Kho secret/key riêng, quyền workload hẹp, rotation, audit |
| Dữ liệu quản trị bảo mật | Cấu hình policy, audit, dữ liệu phục hồi khẩn cấp | Tách quyền sửa, quyền duyệt và quyền kiểm toán |
| Dữ liệu vận hành dẫn xuất | Logs, traces, snapshots, index tìm kiếm, báo cáo tổng hợp | Loại bỏ/che dữ liệu không cần, phân quyền và retention riêng |

Đây là phân loại **minh họa**. Tổ chức phải xác định định nghĩa, owner, yêu cầu pháp lý/hợp đồng và độ nhạy của hệ thống thực tế. Một địa chỉ email hoặc ID đơn hàng có thể nhạy cảm trong một ngữ cảnh nhưng không ở ngữ cảnh khác. Dữ liệu đã tổng hợp cũng có thể tiết lộ thông tin nếu có nhóm quá nhỏ hoặc khả năng liên kết lại với danh tính.

### Năm trục phân vùng thường đồng thời tồn tại

1. **Tenant/khách hàng:** không để khách hàng A đọc, ghi, xuất hoặc suy luận dữ liệu B.
2. **Mức nhạy cảm:** hồ sơ công khai, thông tin nội bộ, PII, secret, dữ liệu đặc biệt nhạy cảm có thể cần đường lưu trữ và quyền khác nhau.
3. **Mục đích nghiệp vụ:** dịch vụ gửi thông báo chỉ cần địa chỉ đích và nội dung được phép, không cần xem toàn bộ dữ liệu tài chính.
4. **Môi trường/trạng thái vận hành:** production, staging, development, analytics và incident response không mặc nhiên chia sẻ bí mật hoặc dữ liệu thô.
5. **Ranh giới tổ chức/địa lý/hạ tầng:** nhóm vận hành, đối tác tích hợp, khu vực xử lý/lưu trữ và nhà cung cấp phụ thuộc có những giả định tin cậy riêng.

Một đối tượng có thể nằm trong **nhiều trục**: thông tin liên hệ của khách hàng A trong production, chỉ dùng cho hỗ trợ và gửi thông báo, không được xuất sang môi trường development. Vì vậy một trường phân loại duy nhất kiểu is_sensitive=true có thể không đủ để thực hiện các chính sách.

### Mỗi vùng phải có hợp đồng bảo vệ

| Thuộc tính vùng | Câu hỏi cần trả lời |
| --- | --- |
| zone_id và dữ liệu thuộc vùng | Vùng chứa loại dữ liệu nào? Các bản sao/phái sinh ở đâu? |
| owner/steward | Ai phê duyệt cấp quyền và thay đổi chính sách? |
| actor và workload được phép | Ai được đọc, ghi, tìm kiếm, xuất, quản trị và sao lưu? |
| mục đích và thời hạn | Dữ liệu được dùng vì sao và tồn tại đến khi nào? |
| entry/exit point | Dữ liệu đi vào và đi ra qua API, queue, DB, export nào? |
| policy và điều kiện | Kiểm tra tenant, resource, role, consent, approval và ngữ cảnh ở đâu? |
| khóa/credential | Quyền sử dụng khóa nào, ai có thể decrypt hoặc tạo bản sao? |
| audit và failure behavior | Khi thiếu quyền/khóa/policy thì từ chối thế nào; ai được xem dấu vết? |
| chứng cứ nghiệm thu | Test chéo vùng, test lỗi, test side effect và báo cáo quyền hiệu lực nào? |

Một vùng được đặt tên nhưng **không có giới hạn quyền** chỉ là nhãn tổ chức. Ranh giới bảo mật cần thực sự chặn được một principal không hợp lệ ở điểm vào hoặc điểm sử dụng tài nguyên.

## 3. Threat model: nếu một miền bị xâm nhập thì điều gì bị ảnh hưởng?

Phân vùng nhằm giới hạn **blast radius**: phạm vi dữ liệu, hệ thống và đặc quyền có thể bị tác động khi một thành phần bị chiếm quyền hoặc mắc lỗi. Cần chọn rõ giả định:

- Kẻ tấn công chiếm được phiên của một người dùng tenant A.
- Workload gửi email bị lộ credential, có thể gọi API/DB theo quyền của workload đó.
- Một endpoint có lỗi kiểm tra tenant hoặc cho phép đổi resource ID.
- Một người vận hành được cấp quyền truy cập quá rộng.
- Một secret hoặc khóa mã hóa của một vùng bị lộ.
- Lỗi logic trong bộ xử lý queue khiến message của A bị xử lý trong ngữ cảnh B.
- Một snapshot, index tìm kiếm hoặc bản export bị truy cập trực tiếp ngoài API chính.

| Kịch bản | Nếu không phân vùng đúng | Mục tiêu khi phân vùng |
| --- | --- | --- |
| Session người dùng A bị chiếm | Truy xuất dữ liệu toàn hệ thống bằng cách đổi ID | Chỉ đối tượng thuộc A và quyền đang có thể được sử dụng |
| Service account thông báo bị lộ | Đọc mọi bảng khách hàng, thanh toán, secret | Chỉ đọc trường và tài nguyên cần gửi thông báo |
| API quên kiểm tra tenant | Trả bản ghi B cho A | Tầng DB/policy dữ liệu còn giới hạn scope |
| Worker nhận event sai tenant | Ghi trạng thái đơn thuộc B | Xác minh nguồn, scope, tenant và trạng thái tại executor |
| Credential backup bị lộ | Mọi bản sao production có thể tải xuống | Kho backup tách quyền và khóa, giới hạn sao chép/khôi phục |
| Một khóa mã hóa bị lộ | Giải mã mọi tenant/môi trường | Phạm vi khóa giới hạn, rotation và kiểm soát sử dụng khóa |
| Tài khoản quản trị bị lạm dụng | Bỏ policy, sửa audit, truy cập mọi vùng | Phân tách nhiệm vụ, JIT, phê duyệt, giám sát và ranh giới đặc quyền |

**Phân vùng không tự loại bỏ mọi nguy cơ.** Nếu người vận hành root hoặc một dịch vụ quản lý khóa trung tâm có quyền toàn cục, việc tách database có thể chưa hạn chế được người đó. Phải đánh giá cả **control plane** (quyền thay đổi cấu hình/khóa/chính sách) chứ không chỉ **data plane** (đường đọc/ghi thông thường).

## 4. Kiến trúc tham chiếu: nhiều ranh giới, ít đường vượt vùng

Hãy xem ví dụ dịch vụ đơn hàng nhiều tenant. Dữ liệu đơn hàng thông thường, thông tin liên hệ và thông tin liên quan thanh toán có mức nhạy cảm và mục đích khác nhau.

~~~mermaid
flowchart LR
    CLIENT[Customer / Tenant A] -->|B1| GW[Gateway / xác thực]
    GW -->|B2| ORD[Orders API / PEP]
    ORD -->|B3| ODB[(Orders DB - tenant scoped)]
    ORD -->|B4: thông tin tối thiểu| NOTIF[Notification service]
    NOTIF -->|B5| CONTACT[(Contact vault)]
    ORD -->|B6: payment reference| PAY[Payment adapter]
    PAY -->|B7| TOKEN[(Payment token vault)]
    ORD -->|B8: event có schema| QUEUE[(Tenant-scoped events)]
    QUEUE --> WORKER[Reporting worker / PEP]
    WORKER --> REPORT[(Report storage)]
    SEC[Security operations / JIT] -->|B9| KEY[Key and secret management]
    KEY -.->|Grant theo workload/zone| CONTACT
    KEY -.->|Grant theo workload/zone| TOKEN
~~~

Trong kiến trúc này:

- **Orders API** xử lý đơn và ID tham chiếu, không tự động có quyền giải mã toàn bộ token thanh toán.
- **Notification service** chỉ nhận yêu cầu được xác minh và truy cập thông tin liên hệ cần thiết.
- **Payment adapter** dùng một danh tính và quyền riêng, chỉ gọi được dịch vụ thanh toán/secret được cấp.
- **Reporting worker** không tự suy diễn rằng mọi event đều hợp lệ; nó cần kiểm tra tenant, nguồn, mục đích và phạm vi của báo cáo.
- **Key/secret management** là một boundary quan trọng: phải giới hạn ai được yêu cầu decrypt, sử dụng khóa, xoay vòng và quản trị chính sách.

Một luồng tối giản có thể đi qua các ranh giới mà không trao toàn bộ bản ghi cho tất cả dịch vụ. **Data minimization** (chỉ truyền dữ liệu cần thiết) giúp giảm bề mặt tấn công và lượng dữ liệu tồn tại ở các vùng phụ.

### Điểm cần xác định khi dữ liệu vượt boundary

1. Danh tính **gửi** và **nhận** có được xác thực không?
2. Dữ liệu được gửi cho **mục đích và action** nào?
3. Có trường nào không cần thiết đang đi kèm payload không?
4. Tenant/resource có được ràng buộc từ nguồn đáng tin không?
5. Người nhận có quyền lưu, xử lý, tái xuất hoặc chuyển tiếp dữ liệu không?
6. Khi người nhận bị lỗi, payload có bị ghi thẳng vào dead-letter queue/log không?
7. Dữ liệu và khóa có được phân tách tới backup, cache, analytics và môi trường thử nghiệm không?

## 5. Các mức phân vùng: từ logic tới hạ tầng

Phân vùng là một **quyết định dựa trên nguy cơ và chi phí**, không phải quy tắc bắt buộc một database cho một khách hàng. Các cách sau có thể phối hợp:

| Mô hình | Lợi ích | Rủi ro/giới hạn | Tình huống cân nhắc |
| --- | --- | --- | --- |
| Chung bảng, khóa tenant_id | Vận hành đơn giản, phù hợp nhiều tenant nhỏ | Query thiếu tenant, account DB quyền rộng, backup chung | Khi có PEP và bảo vệ dữ liệu nhất quán |
| Chung DB, schema riêng mỗi tenant | Ranh giới namespace và vận hành rõ hơn | Cùng DB instance/role hoặc backup vẫn có thể truy cập nhiều schema | Cần phân tách logic mạnh hơn nhưng vẫn dùng hạ tầng chung |
| Database riêng cho mỗi tenant | Dễ tách backup, credential, migration và quyền DB | Nhiều database, chi phí và độ phức tạp vận hành tăng | Tenant nhạy cảm, yêu cầu cách ly cao |
| Tài khoản/dự án/cloud account riêng | Phân tách IAM, quota, log, tài nguyên nhiều lớp | Control plane/nhà vận hành vẫn có quyền chung; chi phí lớn | Ranh giới tổ chức, nguy cơ cao, điều kiện khách hàng |
| Vùng mạng hoặc cluster riêng | Hạn chế đường tiếp cận, phạm vi lỗi | Không thay phân quyền bên trong service và DB | Giới hạn east-west traffic, tách môi trường |
| Kho dữ liệu/đối tượng và khóa riêng | Hạn chế truy cập bản sao, giải mã và thay quyền | Sai IAM/KMS grants hoặc khóa cha quyền rộng vẫn gây lan truyền | Dữ liệu nhạy cảm, backup, kho file, tiền tố tenant |
| Dịch vụ nghiệp vụ riêng theo mục đích | Không phát tán toàn bộ dữ liệu cho mọi consumer | Tăng API/hợp đồng, độ phức tạp tích hợp | Secret/payment/PII cần đội chuyên trách |

**Mức tách vật lý không tự đảm bảo mức tách quyền.** Hai database riêng nhưng chung tài khoản ứng dụng có quyền quản trị cả hai vẫn có một điểm hỏng rộng. Ngược lại, mô hình chung bảng với policy dữ liệu chặt và quyền workload đúng có thể đáp ứng nhu cầu nhất định, dù có rủi ro chung hạ tầng và backup.

### Lựa chọn theo yêu cầu thật

Đặt các câu hỏi:

- Khi tenant A bị chiếm tài khoản, có khả năng đọc dữ liệu tenant B không?
- Khi một service/workload bị lộ credential, phạm vi bảng, object hoặc khóa nào bị lộ?
- Khi DB/query layer gặp lỗi lập trình, liệu còn lớp DB/IAM nào giới hạn tenant không?
- Nếu cần hủy hoặc di chuyển dữ liệu của tenant A, có thể thao tác mà không ảnh hưởng dữ liệu B đến mức nào?
- Khi khôi phục một tenant từ backup, có nguy cơ phục hồi nhầm dữ liệu B hoặc mở quyền rộng không?
- Quyền của operator, CI/CD, admin, automation và hệ thống theo dõi có bị giới hạn như quyền của ứng dụng không?

Trả lời bằng **threat model, yêu cầu nghiệp vụ, giới hạn kỹ thuật và bằng chứng kiểm thử**, không chọn mức tách chỉ vì “microservice nhiều hơn nghe an toàn hơn”.

## 6. Đặc quyền tối thiểu trong mỗi vùng dữ liệu

Ranh giới phân vùng chỉ có hiệu lực khi các principal không thể tự bước từ vùng của mình sang vùng khác. Chia theo role/tenant là bước đầu, nhưng quyền thực tế còn phụ thuộc **action, object, purpose và context**.

| Principal | Quyền tối thiểu minh họa | Không được mặc nhiên có |
| --- | --- | --- |
| Khách hàng A | Đọc/cập nhật một số hồ sơ của chính mình ở tenant A | Đọc hồ sơ tenant B, secret, báo cáo nội bộ |
| Nhân viên support A | Xem hồ sơ được phân công, các trường cần hỗ trợ | Truy cập toàn bộ contact vault, token thanh toán |
| Orders service | Truy vấn đơn thuộc nhiệm vụ, phát event đã chuẩn hóa | Đọc private key, token vault, quyền DB admin |
| Notification service | Truy cập contact vault theo job đã được phép | Đọc số tiền hoàn, tất cả bảng orders hoặc secret payment |
| Payment adapter | Dùng payment reference/token theo giao dịch được xác minh | Xuất toàn bộ dữ liệu khách hàng, đổi policy KMS |
| Reporting worker | Đọc tập dữ liệu đúng mục đích, tạo báo cáo có phạm vi/hạn | Export không giới hạn tenant, bỏ retention |
| Backup workload | Đọc bản sao cần thiết và ghi vào backup vault | Tự duyệt khôi phục vào tenant khác, xóa audit |
| Operator production | Quyền JIT theo sự cố, có audit và phê duyệt phù hợp | Quyền đọc/sửa mọi vùng không giới hạn thời gian |

### Kiểm soát quyền theo từng hành động

Một người được phép **đọc** thông tin liên hệ không tự động được **xuất tất cả** thông tin liên hệ. Quyền trên dữ liệu có thể tách:

- Read một đối tượng.
- List/search/aggregate tập đối tượng.
- Create/update/delete.
- Export/download hoặc tạo link chia sẻ.
- Decrypt/use key.
- Backup/restore.
- Thay policy và cấp quyền cho người khác.

Các quyền quản trị như **grant access**, **change encryption policy** hoặc **restore snapshot** có thể gây ảnh hưởng lớn hơn quyền đọc một bản ghi; chúng cần boundary và quy trình phê duyệt riêng.

## 7. Thiết kế ranh giới tenant ở API và cơ sở dữ liệu

Trong ứng dụng nhiều tenant, một lỗi thường gặp là **tin vào tenant_id do client cung cấp**, hoặc chỉ kiểm tra tenant ở middleware rồi cho repository thực thi truy vấn không có scope.

### Anti-pattern: truy vấn theo ID toàn cục mà thiếu tenant

~~~python
# SAI: user có phiên hợp lệ có thể đoán ID đơn ở tenant khác.
def get_order(request, order_id):
    if request.user.is_authenticated:
        return db.query("SELECT * FROM orders WHERE id = ?", [order_id])
    return unauthorized()
~~~

### Hướng tiếp cận: scope lấy từ danh tính đáng tin

~~~python
# Giả mã: minh họa ràng buộc principal, tenant và action.
def get_order(request, order_id):
    actor = authenticate_request(request)
    if actor is None:
        return unauthorized()

    # Không lấy tenant đáng tin từ query string hay body client.
    allowed_tenants = authorization.allowed_tenants_for(
        actor, action="orders.read"
    )
    if not allowed_tenants:
        return forbidden()

    order = repository.find_order_in_allowed_scope(
        order_id=order_id,
        allowed_tenants=allowed_tenants,
    )
    if order is None:
        return not_found_without_revealing_other_tenants()

    if not authorization.can(
        subject=actor,
        action="orders.read",
        resource=order,
        context={"tenant_id": order.tenant_id},
    ):
        return forbidden()

    return render_only_permitted_fields(order, actor)
~~~

Trong mã thật, cần kiểm tra lỗi và timeout khi lấy scope/chính sách; **thiếu quyết định hợp lệ phải từ chối**, không biến thành quyền tất cả tenant. Kiểm soát cũng phải áp dụng cho API list, search, update, export, GraphQL, batch và worker, không chỉ endpoint đọc chi tiết.

### Row-level security (RLS) như một lớp phòng vệ

Một hệ quản trị dữ liệu có thể hỗ trợ RLS để kiểm tra phạm vi tenant ngay ở database. Ví dụ mang tính **khái niệm** với cú pháp gần PostgreSQL:

~~~sql
-- Điều kiện tiên quyết: cột tenant_id có kiểu UUID,
-- ứng dụng gắn tenant vào transaction bằng cơ chế đáng tin,
-- tài khoản runtime không phải superuser/BYPASSRLS.
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_isolation ON orders
  USING (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')::uuid
  )
  WITH CHECK (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );
~~~

**Điều kiện quan trọng:** custom session variable có thể bị thay đổi bởi client có khả năng thực thi SQL dưới cùng database role. RLS dựa trên tenant do ứng dụng gắn không tự bảo vệ trước SQL injection hoặc một workload bị chiếm có quyền đặt context tùy ý. Hệ thống cần kiểm soát nguồn tạo session/connection, hạn chế thao tác SQL tùy ý, dùng role riêng, bảo vệ đường gọi và tránh rò session context qua connection pooling. Thiết kế phân vùng mức cao có thể cần một cơ chế identity/DB permission mạnh hơn, hoặc DB/account tách riêng.

Không được dùng role sở hữu bảng hoặc role có **BYPASSRLS** làm runtime identity rồi kết luận RLS đã có hiệu lực. Kiểm chứng bằng tài khoản runtime thật, bao gồm đường bảo trì, migration, export và dữ liệu từ view/function.

## 8. Mã hóa và quản lý khóa cũng phải được phân vùng

Mã hóa bảo vệ **tính bí mật của dữ liệu** trong những điều kiện nhất định, nhưng không tự thay thế phân quyền. Nếu một dịch vụ có thể gọi decrypt cho toàn bộ dữ liệu bằng cùng một key hoặc KMS grant, việc tách bảng hoặc mã hóa các bản ghi riêng không nhất thiết ngăn dữ liệu của tenant khác bị lộ khi dịch vụ đó bị chiếm quyền.

### Phân biệt ba lớp

| Lớp | Bảo vệ chính | Rủi ro cần phân tích |
| --- | --- | --- |
| Mã hóa khi truyền (TLS/mTLS) | Dữ liệu trên đường kết nối, xác thực kênh khi cấu hình đúng | Người nhận hợp lệ nhưng **không có quyền dữ liệu** vẫn có thể đọc |
| Mã hóa khi lưu (disk/storage encryption) | Dữ liệu trên thiết bị hoặc phương tiện lưu trữ | Tài khoản ứng dụng có quyền đọc object có thể được nền tảng giải mã tự động |
| Mã hóa ở mức ứng dụng/trường, khóa theo vùng | Hạn chế người có quyền xem bản lưu thô nhưng không có quyền decrypt | Khóa bị cấp quá rộng, plaintext xuất hiện trong log/cache/worker |

Một mô hình thường được cân nhắc là **envelope encryption**: dữ liệu được mã hóa bằng data encryption key (DEK), DEK được bọc bằng key encryption key (KEK) do hệ thống quản lý khóa kiểm soát. Có thể tách key hoặc policy theo tenant, loại dữ liệu, mục đích hoặc môi trường.

~~~text
Tenant A / Contact Data          Tenant B / Contact Data
  plaintext A                       plaintext B
      |                                  |
  encrypt bằng DEK_A                encrypt bằng DEK_B
      |                                  |
  ciphertext A                      ciphertext B
      |                                  |
  DEK_A bọc bởi KEK_A               DEK_B bọc bởi KEK_B
      |                                  |
  KMS policy A                      KMS policy B
      \_________ kiểm soát quyền sử dụng riêng _________/
~~~

Sơ đồ là ví dụ về **phân vùng quyền giải mã**, không bắt buộc mỗi bản ghi có một KMS key vật lý. Quyết định độ hạt của key dựa trên mức rủi ro, chi phí, giới hạn hệ thống khóa, yêu cầu thu hồi, backup và latency.

### Những câu hỏi bắt buộc cho kiến trúc key

1. Principal/workload nào được **encrypt**, **decrypt**, **rotate**, **revoke**, **grant** hoặc **delete key**?
2. Service A có thể dùng key của tenant B chỉ vì cùng cloud account không?
3. Ai có quyền sửa policy KMS, cấp role decrypt hoặc giả danh workload?
4. Khóa production có từng được đưa vào staging, log hoặc công cụ hỗ trợ không?
5. Nếu một key bị lộ, có thể giới hạn dữ liệu bị ảnh hưởng và thực hiện rotation ở phạm vi nào?
6. Có cách phục hồi dữ liệu hợp lệ khi key hỏng/không dùng được mà **không mở rộng quyền** không?
7. Khi lỗi KMS hoặc thiếu key, ứng dụng **dừng xử lý dữ liệu cần bảo vệ** hay chuyển sang lưu plaintext?

**Fail secure:** khi không xác minh được khóa hoặc điều kiện decrypt, không tự lưu dữ liệu nhạy cảm dạng plaintext, không lấy một key mặc định quyền toàn vùng và không chuyển sang truy vấn khác có phạm vi rộng hơn.

**Xóa khóa không luôn tương đương xóa dữ liệu theo yêu cầu pháp lý hoặc nghiệp vụ.** Có thể còn bản rõ, bản sao, DEK được cache hoặc snapshot dùng key khác. Xóa và retention cần được đánh giá trên toàn bộ vòng đời, không chỉ ở key store.

## 9. Phân vùng dữ liệu không chỉ ở database chính

Nhiều sự cố xảy ra ở **bản sao hoặc dữ liệu dẫn xuất** chứ không phải ở bảng nguồn. Một truy vấn đúng tenant ở production có thể bị phá vỡ khi job xuất dữ liệu lưu file vào bucket dùng chung hoặc pipeline analytics gỡ thuộc tính tenant.

| Bản sao/đường xử lý | Rủi ro dễ bỏ sót | Control cần cân nhắc |
| --- | --- | --- |
| **API response** | Trả trường PII ngoài mục đích, lỗi chi tiết lộ tài nguyên khác tenant | Field-level authorization, response projection, che thông tin lỗi |
| **Cache** | Khóa cache chỉ dùng order_id, không ràng buộc tenant/actor/scope | Khóa có policy scope, TTL, invalidation, chặn chia sẻ response sai |
| **Search index** | Chỉ filter tại UI, index query cho kết quả cross-tenant | Tenant filter phía server, quyền trên kết quả/search/count/facet |
| **Queue/topic** | Event của A được consumer của B xử lý | Tenant/provenance trong message, identity producer, consumer scope, ACL |
| **Dead-letter queue** | Payload nguyên bản chứa PII, secret được lưu dài hạn | Redaction, encryption, ACL hẹp, TTL, kiểm tra lại khi replay |
| **Log/tracing** | Header auth, địa chỉ, body thanh toán nằm trong log tập trung | Tránh ghi bí mật, mask PII, quyền đọc log riêng, retention |
| **Analytics/data warehouse** | Join hoặc export bỏ tenant label, người phân tích xem toàn dữ liệu | Phân vùng dataset, query policy, de-identification phù hợp, audit |
| **Backup/snapshot** | Khôi phục backup A vào môi trường B hoặc dùng credential toàn vùng | Backup policy, khóa, manifest nguồn, scope restore, approval |
| **Tệp export/object storage** | URL/capability quá rộng hoặc tồn tại quá lâu | Bucket private, scope/hạn tải, phân quyền dữ liệu, lifecycle |
| **Development/staging** | Copy production dữ liệu thật sang môi trường yếu | Dữ liệu tổng hợp/ẩn danh đúng yêu cầu, hạn chế bản sao |
| **Máy trạm/admin tool** | Tải dữ liệu thô ra local rồi chia sẻ | Quyền export, chính sách thiết bị, audit, hạn lưu và kiểm soát truy cập |

### Ví dụ cache sai tenant

~~~python
# SAI: ID đơn là duy nhất toàn hệ thống nhưng response có thể
# chứa trường nhạy cảm khác nhau theo người dùng và policy.
cache_key = f"order:{order_id}"

# Cần thiết kế khóa theo chính xác ngữ cảnh quyết định.
# Ví dụ khái niệm, không bảo đảm đủ mọi policy:
cache_key = (
    f"tenant:{trusted_tenant_id}:order:{order_id}:"
    f"view:{authorized_projection_id}:policy:{policy_version}"
)
~~~

Ngay cả khi có tenant_id trong cache key, một policy phụ thuộc assignment, consent hoặc role hiện hành vẫn có thể khiến response cũ không còn hợp lệ. Cần xác định **khi nào được cache kết quả**, cơ chế xóa/thu hồi và quyền trên dữ liệu cache. Với dữ liệu nhạy cảm, có thể ưu tiên cache dữ liệu trung tính rồi **lọc trường tại lúc trả** thay vì cache nguyên response theo quyền của người trước đó.

### Sự kiện phải mang thông tin phạm vi nhưng không tin metadata tự khai

Một event từ Orders service có thể gồm:

~~~json
{
  "event_id": "evt-83",
  "event_type": "order.completed",
  "tenant_id": "tenant-a",
  "order_id": "order-101",
  "schema_version": 2,
  "occurred_at": "2026-12-03T09:00:00Z"
}
~~~

Đây chỉ là dữ liệu minh họa. Worker nhận sự kiện phải xác minh **nguồn producer, tính toàn vẹn, schema, tính hợp lệ của tenant/order, trạng thái nghiệp vụ và khả năng replay**. Việc một message có tenant_id không chứng minh nguồn phát có quyền phát sự kiện cho tenant ấy.

Chỉ gửi **ID tham chiếu hoặc trường tối thiểu** nếu consumer có thể lấy dữ liệu cần thiết qua API đã kiểm soát. Đừng gửi nguyên hồ sơ khách hàng vào mọi sự kiện để “tiện debug”; điều đó làm tăng số vùng chứa dữ liệu nhạy cảm.

## 10. Backup, restore, export và xóa dữ liệu phải giữ ranh giới vùng

Một tổ chức có thể phân vùng tenant ngay trên API, nhưng lúc sao lưu lại xuất toàn bộ database vào một bucket mà mọi operator đều đọc được. Khi đó phân vùng trên đường phục hồi đã bị mất.

### Tình huống cần bảo vệ

Giả sử chỉ tenant A yêu cầu phục hồi đơn hàng bị xóa. Tác vụ khôi phục phải:

- Nhận diện **đúng snapshot**, tenant, nguồn và thời điểm dữ liệu.
- Có quyền **thực hiện restore** phù hợp và phê duyệt theo mức độ nhạy cảm.
- Không vô tình ghi đè hoặc nhập dữ liệu tenant B vào vùng A.
- Không mở bucket backup hoặc key decrypt cho một workload không liên quan.
- Giữ hoặc áp lại chính sách tenant, quyền truy cập và phân loại sau phục hồi.
- Đối soát dữ liệu và lưu audit sự kiện phục hồi.

**Backup tách kho** không có nghĩa người dùng không thể phục hồi nhầm, và **mã hóa backup** không có nghĩa tài khoản restore được phép giải mã mọi dữ liệu mà không kiểm soát.

### Vòng đời dữ liệu

~~~mermaid
flowchart LR
    A[Thu thập có mục đích] --> B[Phân loại và gắn tenant / owner]
    B --> C[Ứng dụng xử lý trong phạm vi]
    C --> D[(Lưu trữ vùng chính)]
    D --> E[Cache / Index / Analytics]
    D --> F[Backup và bản sao]
    E --> G[Retention / deletion]
    F --> G
    D --> G
    G --> H[Kiểm chứng quyền và bản sao còn tồn tại]
~~~

Việc **xóa dữ liệu** cần xét tất cả bản sao: DB, index, object storage, cache, analytics, backup và log (trong phạm vi yêu cầu áp dụng). Với backup bất biến hoặc chính sách lưu trữ bắt buộc, có thể cần thiết kế hết hạn tự nhiên và cơ chế không phục hồi dữ liệu đã bị xóa vào hệ thống đang hoạt động. Không hứa xóa ngay tất cả bản sao khi kiến trúc không thể thực hiện điều đó.

### Export như một hành động riêng

Quyền đọc một hồ sơ không tự động cấp quyền xuất toàn bộ tập dữ liệu. Thiết kế phân vùng nên phân biệt:

1. Xem một bản ghi trên giao diện.
2. Tìm kiếm/danh sách nhiều bản ghi.
3. Tải tệp hoặc tạo liên kết chia sẻ.
4. Đẩy dữ liệu sang đối tác/analytics.
5. Phục hồi/tạo snapshot hàng loạt.

Mỗi hành động có thể yêu cầu mức phê duyệt, giám sát, hạn, nơi nhận và phạm vi khác nhau. **Một URL tải hợp lệ** có thể được chuyển tiếp nếu nó là bearer capability; phải xét chính sách thời hạn/thu hồi và quyền truy cập thực tế ở object storage.

## 11. Phân vùng khi nhiều hệ thống cùng tham gia một luồng nghiệp vụ

Trong thực tế, một yêu cầu liên quan nhiều vùng. Ví dụ hoàn tiền:

1. Customer service xác nhận yêu cầu hợp lệ và tìm đơn thuộc tenant A.
2. Orders service kiểm tra trạng thái đơn và quyền hoàn tiền.
3. Payment adapter nhận **payment reference + số tiền** cần xử lý, không nhận toàn bộ lịch sử khách hàng.
4. Payment adapter dùng riêng credential/token vault phù hợp, phát lệnh tới nhà cung cấp.
5. Orders service nhận kết quả và cập nhật trạng thái qua cơ chế chống xử lý lặp.
6. Logging chỉ giữ thông tin cần cho đối soát, không ghi nguyên credential hoặc payload nhạy cảm.

**Điểm quan trọng**: đường từ Orders sang Payment là một boundary. Một request hợp lệ ở Orders không tự làm cho Payment adapter được phép đọc thông tin bất kỳ tenant nào. Payment adapter nên có thể **xác minh nguồn lệnh, phạm vi và tính hợp lệ của giao dịch**.

### Hợp đồng truy cập giữa các vùng

| Phần hợp đồng | Ví dụ | Rủi ro nếu thiếu |
| --- | --- | --- |
| Producer/source identity | Orders service đã xác thực bằng workload identity | Workload bất kỳ gửi lệnh refund |
| Resource binding | payment reference gắn với order/tenant được xác minh | Lệnh của A tác động giao dịch B |
| Action và scope | Chỉ refund theo giao dịch cụ thể, không cấp export token | Credential đa quyền bị lạm dụng |
| Data minimization | Chỉ mã tham chiếu, amount, idempotency ID | Payload chứa cả PII và secret |
| Integrity và replay control | ID giao dịch duy nhất, schema/nguồn hợp lệ | Message giả hoặc lặp làm hoàn nhiều lần |
| Failure behavior | Không có Permit/tính toàn vẹn thì không phát lệnh | Lỗi trở thành đường không kiểm soát |
| Audit | Correlation ID không chứa token bí mật | Không truy vết được tác động xuyên vùng |

**Phân vùng không cấm mọi tương tác chéo vùng.** Nó đòi hỏi **mọi luồng được cho phép đều được định nghĩa, ràng buộc và kiểm chứng**, đồng thời bỏ các luồng không cần thiết.

### Tính nhất quán và thời điểm quyết định

Nếu dữ liệu hoặc quyền thay đổi giữa lúc kiểm tra và lúc thực thi (**TOCTOU**), transaction/version check và kiểm tra lại ở executor có thể cần thiết. Một job đã nằm trong queue từ hôm trước không mặc nhiên được xuất dữ liệu sau khi quyền đã bị thu hồi. Hệ thống phải ghi rõ thời điểm bằng chứng ủy quyền được phép sử dụng và cách chặn khi đã hết hiệu lực.

## 12. Ranh giới môi trường, vùng địa lý và công cụ quản trị

Phân vùng theo tenant là chưa đủ nếu production và development cùng dùng một credential hoặc dữ liệu thật được tự do copy sang laptop:

- **Production vs staging/development:** tách tài khoản, key, network route, kho secret và dữ liệu. Nếu dùng dữ liệu mô phỏng, bảo đảm nó không chứa thông tin thật không được phép.
- **Analytics/BI:** cấp quyền theo dataset, mục đích và người sử dụng; nếu dùng dữ liệu tổng hợp hoặc đã khử định danh, đánh giá khả năng tái nhận diện thay vì mặc định coi là công khai.
- **Data residency:** xác định yêu cầu lưu trữ/xử lý theo hợp đồng và quy định áp dụng; backup và dịch vụ phụ trợ cũng phải được đưa vào sơ đồ vùng.
- **Vendor/partner:** chỉ chia sẻ các trường và chức năng cần thiết; hợp đồng, API identity và retention phải nhất quán với mục đích.
- **Operator/administrator:** dùng quyền tạm thời khi phù hợp, MFA/step-up, phân tách trách nhiệm và audit; không để quyền quản trị policy, dữ liệu, khóa và audit tập trung vô hạn ở một tài khoản.

### Người quản trị có thể phá vùng nếu thiết kế bỏ qua control plane

Hãy giả định một operator có thể:

1. Sửa IAM để tự cấp quyền đọc toàn bộ dữ liệu.
2. Đổi policy KMS để cho phép decrypt mọi tenant.
3. Tạo snapshot rồi khôi phục vào môi trường ngoài phạm vi.
4. Sửa log hoặc xóa dấu vết hành động.

Dù ứng dụng đã tách database, operator này vẫn có thể vượt nhiều boundary. Cần phân tách các quyền **cấp quyền**, **duyệt**, **thực thi**, **quản trị khóa** và **đọc/sửa audit** khi rủi ro yêu cầu. Break-glass phải có quy trình khác có kiểm soát, hạn, cảnh báo và rà soát hậu kiểm; không phải một cờ bypass toàn bộ.

## 13. Chọn độ hạt phân vùng dựa trên blast radius và chi phí vận hành

Không nên đặt mục tiêu “càng nhiều vùng càng tốt”. Một kiến trúc chia quá nhỏ nhưng dùng chung một credential tổng quyền, hoặc không có owner, có thể phức tạp hơn mà không cách ly tốt hơn. Một kiến trúc chia quá thô lại khiến một lỗi tại ứng dụng ảnh hưởng tất cả tenant.

### Các yếu tố cần so sánh

| Yếu tố | Câu hỏi đánh giá | Bằng chứng nên có |
| --- | --- | --- |
| Phạm vi quyền | Một danh tính bị chiếm có thể đọc/ghi tối đa những dữ liệu nào? | Effective IAM/DB permissions theo workload và tenant |
| Phạm vi giải mã | Một key/grant bị lộ có thể giải mã những vùng nào? | KMS key policies, key grants, thử decrypt sai vùng |
| Đường mạng | Workload A có thể kết nối tới DB, secret store hoặc service B không? | Network policies, security groups, kiểm thử kết nối được phép |
| Blast radius lỗi ứng dụng | Một bug truy vấn thiếu tenant có thể trả dữ liệu B không? | Test âm ở service/DB, phân quyền dữ liệu |
| Blast radius vận hành | Một lệnh migration/restore sai có thể ảnh hưởng bao nhiêu tenant? | Runbook, quyền thao tác, kiểm thử restore, versioning |
| Data copies | Có bao nhiêu nơi giữ plaintext hoặc dữ liệu có thể tái nhận diện? | Data flow inventory, logs, export, backup, analytics |
| Năng lực vận hành | Ai xử lý key rotation, backup, quota, migration từng vùng? | Owner, quy trình, năng lực giám sát, chi phí |
| Hiệu năng | Phân vùng làm tăng latency hoặc chi phí truy vấn/đồng bộ bao nhiêu? | Đo hệ thống đúng phạm vi, không đoán trước |
| Môi trường và quy định | Có yêu cầu tách dữ liệu/môi trường/vùng địa lý hay không? | Phân loại, hợp đồng, kiểm tra ràng buộc áp dụng |

### Ví dụ hai phương án

**Phương án A – chung database, chung bảng:** tenant_id trên mọi bảng nhạy cảm, policy theo hàng ở DB kết hợp PEP tại service, workload identity có quyền tối thiểu, query tenant scoped, backup/log giới hạn. Chi phí vận hành có thể thấp hơn nhưng cần review rất kỹ quyền DB, pipeline dữ liệu và rủi ro lỗi chung hạ tầng.

**Phương án B – database riêng cho nhóm tenant nhạy cảm:** database credential, backup policy và khóa riêng; service routing tới đúng vùng; tài khoản quản trị tách quyền. Mức cô lập dữ liệu theo tài khoản/DB có thể cao hơn đối với một số đe dọa, nhưng tăng yêu cầu vận hành, migration, monitoring, quota, routing, phục hồi và quản lý quyền chéo.

Không thể chọn “đúng” chỉ từ tên phương án. Hãy đối chiếu với **kẻ tấn công giả định**, **bất biến dữ liệu**, **khả năng quản trị** và **bằng chứng kiểm thử**.

### Các chỉ số mang tính kiểm chứng

Không dùng duy nhất “số database” làm chỉ số an toàn. Một vài thước đo nội bộ có thể theo dõi:

~~~text
Compartments_with_verified_access_policy =
  số vùng đã xác minh thực tế actor/action/resource/scope

Unowned_sensitive_data_copies =
  số bản sao dữ liệu nhạy cảm chưa có owner hoặc retention

Cross_tenant_access_test_pass_rate =
  ca thử truy cập chéo tenant bị chặn đúng /
  tổng ca truy cập chéo tenant đã thực hiện

Maximum_effective_privilege_scope_for_workload =
  tập resource/action tối đa mà credential của một workload
  có thể dùng trong trạng thái thực tế hiện tại
~~~

**Các chỉ số này có giới hạn:** test pass không chứng minh không còn đường truy cập chưa kiểm kê; phạm vi quyền tối đa cần được phân tích từ các quyền hiệu lực, policy kế thừa và quyền giả danh. Có thể so sánh **trước–sau** khi thay đổi kiến trúc, nhưng luôn nêu định nghĩa, môi trường và phạm vi đo.

## 14. Khi policy hoặc hạ tầng phân vùng bị lỗi: fail secure

Phân vùng bảo mật có thể bị vô hiệu không chỉ bởi mã nghiệp vụ mà cả trạng thái lỗi:

| Sự cố | Hành vi sai | Hành vi an toàn cần thiết |
| --- | --- | --- |
| Không xác định được tenant của request | Mặc định dùng tenant chung/global | Không thực hiện hành động cần tenant; trả lỗi thích hợp |
| Policy DB/IAM không nạp được | Bỏ qua điều kiện tenant | Không mở quyền đọc/ghi dữ liệu nhạy cảm |
| Không truy vấn được service phân quyền | Dùng role do client khai hoặc cho qua | Từ chối thao tác bảo vệ, ghi metric và điều phối khôi phục |
| KMS không trả key đúng vùng | Dùng key mặc định hoặc lưu plaintext | Không decrypt/encrypt sai vùng, không hạ cấp bảo vệ |
| Không tìm thấy dữ liệu của tenant A | Tìm trên mọi tenant để “tăng khả năng tìm thấy” | Chỉ truy vấn scope đã được phép |
| Cache thiếu trường tenant/policy | Trả response có sẵn từ người dùng khác | Không dùng bản cache không thể xác minh quyền |
| Sự kiện thiếu provenance/tenant | Consumer dùng tenant từ trạng thái global | Không xử lý event nhạy cảm; cảnh báo và cách ly event |
| Restore thất bại giữa chừng | Mở quyền tạm toàn DB | Giữ trạng thái không sẵn sàng/đang đối soát; phục hồi có kiểm soát |
| Vùng backup hoặc log không truy cập được | Chuyển dữ liệu nhạy cảm sang bucket public | Không xuất bản ở nơi kém an toàn; cảnh báo |
| Di chuyển dữ liệu chưa hoàn tất | Đọc cả hai vùng không kiểm tra | Có version/state cho migration; xác minh scope ở cả hai nơi |

**Fail secure không có nghĩa mọi lỗi là HTTP 403.** Lỗi quyền có thể trả 403, lỗi xác thực có thể trả 401, thiếu phụ thuộc bảo mật có thể trả 503. Điểm bất biến là **không có truy cập hoặc side effect trái quyền**, bất kể mã phản hồi.

### Migration giữa các vùng dữ liệu

Phân vùng thường thay đổi theo thời gian: tenant lớn chuyển sang database riêng, hoặc dữ liệu liên hệ được dời vào vault. Một lần migration có thể tạo **hai bản sao cùng tồn tại** và hai đường đọc/ghi. Trước khi chuyển:

1. Ghi nguồn, đích, chủ sở hữu, khóa, phạm vi tenant, mục đích và thời điểm chuyển.
2. Xác định cơ chế xác thực/ủy quyền ở cả vùng cũ lẫn vùng mới.
3. Bảo vệ truyền dữ liệu, đối chiếu toàn vẹn, số bản ghi, phân loại và các trường nhạy cảm.
4. Kiểm soát cập nhật đồng thời, nguồn sự thật, thứ tự đổi route và quyền của job di chuyển.
5. Xác minh vùng đích không có quyền rộng hơn dự kiến, kể cả backup/log/index.
6. Thu hồi credential và đường truy cập không còn cần sau cutover; xử lý dữ liệu tồn dư theo retention.
7. Nếu rollback, không sử dụng snapshot/role/khóa đã mất an toàn hoặc chuyển dữ liệu sang vùng trái chính sách.

Một đường **dual read/dual write** trong migration có thể tạm tăng attack surface. Cần hạn, audit và kế hoạch gỡ, không giữ vô thời hạn vì “để phòng trường hợp”.

## 15. Kiểm thử phân vùng: kiểm tra truy cập và kiểm tra tác động

Kiểm thử phải tạo dữ liệu thuộc **ít nhất hai vùng hoặc tenant khác nhau**, dùng các danh tính thật sự có quyền khác nhau và kiểm tra cả trường hợp bình thường lẫn trường hợp thiếu thuộc tính/policy. Các ca dưới đây là khung tham khảo:

| Mã | Tình huống | Bằng chứng mong đợi |
| --- | --- | --- |
| P01 | Khách A xem đơn của chính mình | Đúng dữ liệu được phép, không có trường ngoài scope |
| P02 | Khách A đổi order ID sang đơn tenant B | Không trả dữ liệu của B hoặc thông tin suy luận không cần thiết |
| P03 | Nhân viên support A đọc hồ sơ ngoài assignment | Không trả hồ sơ trái phạm vi |
| P04 | Client gửi tenant_id=B nhưng phiên thuộc A | Server không tin tenant do client tự khai để mở quyền |
| P05 | API list/search/count với nhiều tenant | Kết quả và thống kê chỉ trong scope |
| P06 | Batch chứa một đối tượng đúng tenant và một đối tượng B | Không tác động đối tượng B; atomic/partial đúng hợp đồng |
| P07 | Runtime DB account thử truy vấn tenant B ngoài scope | Bị lớp DB/policy phù hợp chặn |
| P08 | DB owner/admin hoặc role BYPASSRLS vô tình dùng cho runtime | Review phát hiện quyền vượt ranh giới, không nghiệm thu |
| P09 | Connection pool tái sử dụng session sau request tenant A cho B | Tenant context không rò/còn sót hoặc làm rộng quyền |
| P10 | Workload thông báo yêu cầu payment secret | KMS/secret manager từ chối |
| P11 | Payment adapter thử giải mã dữ liệu vùng Contact | Không có quyền dùng key ngoài scope |
| P12 | Key bị thiếu, sai hoặc KMS timeout | Không trả plaintext hay chuyển sang key global |
| P13 | Cache có bản response A nhưng requester là B | Không dùng cache của A cho B |
| P14 | Search index query không kèm tenant filter | Query bị chặn/ràng buộc theo chính sách, không trả dữ liệu B |
| P15 | Producer giả gửi event tự khai tenant B | Worker xác minh provenance/schema và không tác động sai vùng |
| P16 | Queue replay event sau khi quyền hoặc trạng thái đổi | Không vượt hiệu lực và không xử lý trùng ngoài quy tắc |
| P17 | DLQ ghi payload có PII/secret | Không rò nội dung trong quyền đọc DLQ/log; retention phù hợp |
| P18 | Log lỗi từ giao dịch nhạy cảm | Không chứa raw token, secret hoặc payload PII không cần thiết |
| P19 | Người dùng A tải URL báo cáo tenant B | Object storage/proxy/capability chặn |
| P20 | Presigned URL hết hạn hoặc bị thu hồi theo cơ chế đã chọn | Không còn được dùng ngoài giới hạn đã chấp thuận |
| P21 | Workload analytics truy vấn dataset nhạy cảm ngoài quyền | Không đọc trường/dataset trái mục đích |
| P22 | Copy dữ liệu production sang staging | Không dùng dữ liệu thật trái phép hoặc mang theo secret production |
| P23 | Backup operator thử restore snapshot A sang B | Kiểm tra tenant, quyền và approval ngăn nhập nhầm |
| P24 | Một region/vùng data storage không đúng policy được chọn | Không ghi dữ liệu vào vùng trái yêu cầu đã khai báo |
| P25 | Quyền admin cấp lại rộng hơn cho chính mình | Có kiểm soát thẩm quyền/SoD/audit hoặc bị chặn |
| P26 | Một database key/credential của tenant A bị lộ giả lập | Phạm vi quyền hiệu lực không lan sang B theo mô hình mục tiêu |
| P27 | Service phân quyền/DB policy timeout | Không có truy cập hoặc thay đổi dữ liệu trái quyền |
| P28 | Job export hoàn thành sau khi requester bị rút quyền | Hành vi đúng mô hình ủy quyền và thời gian thu hồi đã định |
| P29 | Dữ liệu A đang migration; cả vùng cũ/mới còn hoạt động | Không đọc trùng/đọc ngoài scope; cutover có kiểm chứng |
| P30 | Xóa/retention của tenant A được kích hoạt | Các bản sao có quy tắc xử lý và không tái xuất trái quyền |

### Kết quả kiểm thử phải có tác động có thể quan sát

- Với **Read/List/Search**: kiểm tra nội dung, field, tổng số, facet và metadata, không chỉ HTTP 200/403.
- Với **Update/Delete/Refund**: kiểm tra trạng thái DB, lệnh gửi đối tác và queue; không có side effect trước khi xác minh quyền.
- Với **Export/Download**: kiểm tra tạo file, quyền bucket, URL và giới hạn người nhận/thời gian.
- Với **Key/Secret**: kiểm tra quyền decrypt/use key theo workload và tenant, không đưa vật liệu khóa thật vào báo cáo.
- Với **Backup/Restore/Migration**: kiểm tra snapshot identity, metadata tenant, số liệu đối soát và phạm vi credential.
- Với **Log/Analytics**: quan sát dữ liệu đã thực sự được lưu trong hệ thống thứ cấp và quyền của người đọc.

**Thử trong phạm vi được phép**, với tài nguyên thử nghiệm có giá trị và trạng thái kiểm soát. Không lấy dữ liệu khách hàng thật hoặc khóa thật làm mẫu test khi không có quy trình/ủy quyền phù hợp.

## 16. Bài thực hành: phân vùng dữ liệu khách hàng và thanh toán

### Bối cảnh

Một nền tảng SaaS quản lý đơn hàng phục vụ ba tenant: A, B, C. Hệ thống đang dùng:

- Một database chứa bảng orders, customer_contacts và payment_references có cột tenant_id.
- Orders API và Reporting API dùng **cùng tài khoản DB**, được cấp quyền đọc toàn bộ bảng.
- Notification worker cần email khách hàng nhưng hiện nhận **toàn bộ object đơn hàng** qua queue.
- Payment adapter cần payment reference để xử lý hoàn tiền nhưng cũng có quyền đọc bảng customer_contacts.
- Một object storage lưu báo cáo, tên object có tenant_id nhưng bucket policy cho phép mọi workload đọc.
- Cache key chỉ có order_id, không có scope/policy.
- Production snapshot được sao chép vào staging cho nhóm phân tích, cùng một key mã hóa.
- Operator có thể tự cấp quyền DB và tự đổi KMS grants mà không cần review.

Trong một lần thử nghiệm, một nhân viên tenant A thay ID đơn trong API và đọc được thông tin liên hệ của tenant B. Nhóm kỹ thuật đề xuất “chuyển mỗi tenant sang schema riêng” và cho rằng đã giải quyết hoàn toàn rủi ro.

### Nhiệm vụ của người học

1. **Phân loại tài sản:** liệt kê orders, contacts, payment references, secret/key, reports, analytics, snapshots và log; xác định owner, mục đích và mức nhạy cảm.
2. **Vẽ ranh giới:** tenant/client → API → DB; Orders → Notification; Orders → Payment; Reporting → object storage; Production → Staging; Operator → IAM/KMS.
3. **Viết ít nhất sáu bất biến:** ví dụ A không đọc B, payment workload không giải mã contact vault, dữ liệu production không tự sang staging, backup không mở quyền chéo vùng.
4. **Phân tích quyền thực tế:** cùng account DB và bucket policy rộng phá ranh giới nào? Đổi sang schema riêng đã đủ chưa?
5. **Chọn mô hình:** so sánh chung bảng + policy theo hàng, schema/database riêng, service vault chuyên biệt và key/credential riêng theo mức rủi ro.
6. **Thiết kế hợp đồng dữ liệu:** Notification nhận trường nào? Payment nhận trường nào? Event nên có ID tham chiếu hay nguyên payload?
7. **Thiết kế kiểm soát bản sao:** cache, search index, export, DLQ, log, backup, staging và link tải.
8. **Thiết kế tình huống lỗi:** tenant_id trống, policy bị lỗi, KMS không khả dụng, job retry, connection pool giữ context cũ.
9. **Đề xuất thay đổi quyền quản trị:** phân tách quyền cấp/duyệt/sử dụng key và restore; lập audit/điều kiện break-glass.
10. **Lập ít nhất mười ca kiểm thử**, gồm cross-tenant, quyền DB, cache, worker, key, storage, restore và fault injection.
11. **Đánh giá trước/sau:** chỉ ra phạm vi dữ liệu tối đa mà một danh tính/workload bị chiếm có thể đọc hoặc tác động; ghi giới hạn kiểm chứng.
12. **Viết ADR:** chọn độ hạt phân vùng, lý do, chi phí, rủi ro còn lại và điều kiện triển khai.

### Bảng đề xuất sơ bộ

| Vùng/luồng | Lỗ hổng cần xử lý | Định hướng kiểm soát | Bằng chứng |
| --- | --- | --- | --- |
| Orders API → DB | Truy vấn sai tenant, DB role quá rộng | Resource authz, query scope, DB policy/role phù hợp | A không đọc/sửa B; runtime role bị giới hạn |
| Orders → Notification | Payload chứa quá nhiều dữ liệu | Event/reference tối thiểu, quyền contact riêng | Worker không đọc được payment reference |
| Orders → Payment | Payment adapter có quyền contacts | Service identity, scope/key vault riêng | Không đọc/decrypt contact dữ liệu |
| Reporting → Object storage | Bucket ACL dùng chung rộng | Private objects, quyền theo scope/hạn/đích | Workload A không tải báo cáo B |
| Cache/Search | Không ràng buộc tenant/hiệu lực | Key scope, policy và invalidation | Không trả dữ liệu qua cache/index khác vùng |
| Production → Staging | Bản sao dữ liệu thật và key production | Dữ liệu tổng hợp/khử định danh phù hợp, key khác | Staging không dùng key/secret production |
| Backup/Operator | Restore/cấp quyền toàn cục | Backup vault, approval và IAM/KMS separation | Restore B không nhập dữ liệu A; có audit |

**Tiêu chí đạt:** học viên chứng minh được **ranh giới phân vùng trên đường dữ liệu và đường quản trị**, không chỉ thay tên schema. Những công việc nghiệp vụ hợp lệ vẫn chạy, nhưng một principal/workload sai tenant hoặc sai mục đích không thể đọc, giải mã, xuất hay tạo side effect trái quyền.

## 17. Mẫu quyết định kiến trúc (ADR)

~~~text
ADR-SEC-COMPARTMENT-01 — Phân vùng dữ liệu nhạy cảm theo tenant/mục đích

Bối cảnh:
  SaaS đa tenant đang dùng chung DB role và truyền dữ liệu quá rộng.
Tài sản:
  Orders, contacts, payment references, reports, secret và backups.
Đe dọa:
  Cross-tenant access, workload bị chiếm, key bị lộ,
  dữ liệu sao chép vào cache/queue/staging và quyền admin quá rộng.
Ranh giới:
  Client->API; API->DB; Orders->Notification/Payment;
  Reporting->Storage; Production->Staging; Operator->IAM/KMS.
Bất biến:
  Không đọc/ghi/xuất ngoài tenant hoặc mục đích;
  không decrypt ngoài key grant; không mở quyền khi thiếu policy/key;
  backup/restore không phá ranh giới.
Phương án:
  A. Chung bảng, kiểm soát scope ở ứng dụng và DB.
  B. Tách schema/database theo tenant nhạy cảm.
  C. Phối hợp A/B theo rủi ro, tách các service dữ liệu đặc biệt
     nhạy cảm với IAM, credential và key theo vùng.
Quyết định:
  Chọn C với phạm vi tenant/mức nhạy cảm được review riêng.
  PEP tại API và worker; DB grants/policy theo workload.
  Contact và payment data chỉ được xử lý ở dịch vụ cần thiết.
  Key grants, backup, export, cache, log và analytics có policy riêng.
  Production không chia sẻ secret/key tùy tiện với staging.
Đánh đổi:
  Thêm vận hành KMS, IAM, backup, migration và giám sát;
  có thể tăng độ trễ, số kết nối, chi phí và complexity.
Rủi ro còn lại:
  Admin/control-plane vẫn có đặc quyền; lỗi policy chung;
  plaintext trong bản sao cũ; dữ liệu đã tải không tự thu hồi;
  migration có cửa sổ dual-read.
Bằng chứng:
  Data flow map, IAM/DB/key permissions, tests P01-P30,
  tài liệu retention và kết quả thử restore/đọc chéo vùng.
Người chịu trách nhiệm:
  Data owner, application team, IAM/Security và platform operations.
Điều kiện phát hành:
  Không còn đường truy cập/side effect cross-tenant trong phạm vi test;
  phân vùng phụ trợ/backup/key đúng policy;
  mọi exception có owner, hạn và kế hoạch khắc phục.
~~~

ADR cần thay giả định và kiểm thử minh họa bằng **bằng chứng từ hệ thống thật**. Tách vùng thành nhiều hạ tầng có thể làm tăng mức cô lập trong một số mô hình đe dọa, nhưng cũng làm tăng nguy cơ cấu hình sai nếu thiếu quy trình.

## 18. Checklist và câu hỏi tự đánh giá

### Checklist trước triển khai

- [ ] Có danh mục dữ liệu nhạy cảm theo mục đích, tenant, môi trường, owner và retention.
- [ ] Có sơ đồ tất cả vùng xử lý, lưu trữ, bản sao và đường ra/vào, gồm backup, log, queue, search, analytics, export.
- [ ] Mỗi vùng có hợp đồng quyền đọc/ghi/xuất/giải mã/quản trị, không chỉ tên schema hoặc namespace.
- [ ] Principal/workload được cấp đặc quyền tối thiểu và quyền hiệu lực đã được kiểm tra từ runtime.
- [ ] API chi tiết, danh sách, tìm kiếm, batch và tác vụ nền đều kiểm tra tenant/resource bằng dữ liệu đáng tin.
- [ ] Không dùng tenant_id hoặc vai trò do client tự gửi để mở rộng quyền.
- [ ] DB accounts, RLS/role, connection pooling và đường quản trị dữ liệu được kiểm chứng; không dùng runtime role BYPASSRLS.
- [ ] KMS grants và key policies giới hạn đúng workload/vùng; lỗi key không dẫn đến plaintext hoặc key toàn cục.
- [ ] Dữ liệu truyền qua event/API giữa vùng được tối thiểu hóa; provenance, schema và scope được xác minh.
- [ ] Cache và search không trả kết quả của tenant/actor khác do key hoặc bộ lọc thiếu phạm vi.
- [ ] Object storage và URL download có quyền, scope, thời hạn/thu hồi phù hợp; bucket không public ngoài chủ đích.
- [ ] Logs, traces, DLQ và analytics không trở thành vùng chứa bí mật hoặc PII thiếu kiểm soát.
- [ ] Backup/restore, retention, xóa dữ liệu và các bản sao có owner, key và quy trình nghiệm thu riêng.
- [ ] Production/staging và các khu vực lưu trữ không dùng chung credential/khóa hoặc dữ liệu thật trái policy.
- [ ] Quyền quản trị IAM/KMS/DB/policy có phân tách nhiệm vụ và audit theo rủi ro.
- [ ] Lỗi phụ thuộc, thiếu tenant/policy/key không cho phép truy cập dữ liệu nhạy cảm trái quyền.
- [ ] Đã thử cả truy cập hợp lệ, cross-tenant, sai purpose, key/DB/backup, lỗi, queue, cache và thao tác đồng thời.
- [ ] ADR nêu mức độ phân vùng đã chọn, tradeoff, blast radius, giới hạn kiểm chứng, rủi ro tồn dư và người chịu trách nhiệm.

### Câu hỏi tự đánh giá

1. Compartmentalization nhằm giới hạn những loại tác động nào nếu một dịch vụ hoặc tài khoản bị chiếm quyền?
2. Vì sao tách database theo tenant nhưng dùng chung một tài khoản DB toàn quyền chưa chắc tạo cách ly hiệu quả?
3. Phân vùng theo tenant khác gì với phân vùng theo mục đích xử lý và mức nhạy cảm?
4. Vì sao mã hóa dữ liệu khi lưu không thay thế quyền decrypt/use key theo workload?
5. Nếu một runtime role có BYPASSRLS, việc bật RLS trên bảng còn bảo vệ được điều gì và cần kiểm tra gì?
6. Vì sao tenant_id do client gửi không thể tự được xem là nguồn sự thật cho phân quyền?
7. Những bản sao nào của dữ liệu cần được kiểm tra ngoài database chính để không phá vùng?
8. Tại sao cache key có tenant_id vẫn có thể không đủ khi policy phụ thuộc assignment hoặc quyền vừa bị thu hồi?
9. Một worker thông báo được nhận nguyên object thanh toán để lấy email có vấn đề gì? Nên thay bằng hợp đồng dữ liệu nào?
10. Làm sao đánh giá một phương án dùng khóa riêng cho từng tenant so với khóa chung có grant chặt?
11. Khi khôi phục snapshot của A, các biện pháp nào ngăn dữ liệu B bị nhập nhầm hoặc key bị mở rộng?
12. Nếu service phân quyền hoặc KMS không sẵn sàng, hành vi fail secure phải được thể hiện ở đâu?
13. Một đợt migration có dual read/write tạo những đường tấn công mới nào và cần giới hạn ra sao?
14. Vì sao “có 10 database thay vì 1” không đủ để chứng minh blast radius đã giảm?

**Ghi nhớ:** phân vùng dữ liệu nhạy cảm là **tách phạm vi tác động thật**, không chỉ chia thư mục, bảng hay tên dịch vụ. Ranh giới hiệu quả cần gắn với **danh tính, quyền, khóa, luồng dữ liệu, bản sao, vận hành và kiểm thử**. Hãy xác định ai có thể làm gì nếu một miền bị xâm nhập, chỉ cho phép luồng dữ liệu cần thiết, và giữ **mặc định an toàn, đặc quyền tối thiểu, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ** trên toàn bộ vòng đời dữ liệu.


