# Economy of mechanism là gì?

## 1. Khái niệm và mục tiêu

**Economy of mechanism** là nguyên tắc thiết kế an toàn khuyến khích **giữ cơ chế bảo vệ đơn giản, nhỏ gọn và dễ hiểu ở mức có thể**, đồng thời vẫn đáp ứng đầy đủ yêu cầu bảo mật. Đây là một trong những nguyên tắc thiết kế bảo vệ hệ thống kinh điển thường được nhắc đến trong công trình của Saltzer và Schroeder.

“Economy” ở đây không chỉ là tiết kiệm tiền hoặc tối ưu số dòng mã. Ý nghĩa cốt lõi là **tránh đưa vào những trạng thái, nhánh quyết định, ngoại lệ, cơ chế và quan hệ phụ thuộc không cần thiết**, bởi mỗi yếu tố như vậy làm tăng công sức chứng minh rằng hệ thống thật sự an toàn. Một thiết kế có thể ngắn nhưng khó hiểu; một thiết kế có nhiều thành phần nhưng lại có ranh giới rõ ràng và dễ kiểm chứng hơn.

Ví dụ: một dịch vụ tải tài liệu có quy tắc “người dùng chỉ tải được tài liệu thuộc tenant và dự án mà họ được phân quyền”. Nếu hệ thống triển khai quy tắc này bằng một API policy rõ ràng, áp tại mỗi đường tải và có test truy cập trái quyền, việc suy luận tương đối đơn giản. Nếu quyền tải lại được quyết định bởi **một số header, ba biến môi trường, hai lớp middleware, cookie cũ, một danh sách ngoại lệ và một chế độ dự phòng không được mô tả**, xác suất có đường bỏ qua chính sách sẽ tăng.

**Mục tiêu cuối cùng:** có một cơ chế đủ nhỏ để nhóm phát triển, bảo mật và vận hành có thể trả lời chính xác:

1. Cơ chế này bảo vệ **tài sản nào** và chống **kịch bản đe dọa nào**?
2. Những **đầu vào đáng tin** nào quyết định cho phép hoặc từ chối?
3. **Có bao nhiêu đường thực thi** có thể đi đến tài nguyên hoặc hành động nhạy cảm?
4. Nếu cơ chế không hoạt động, hệ thống **thất bại theo hướng nào**?
5. Có thể **kiểm tra và chứng minh** hành vi hợp lệ/trái quyền bằng phép thử nào?

Economy of mechanism hỗ trợ mục tiêu của thiết kế an toàn: đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giảm bề mặt tấn công và đánh giá quyết định kiến trúc **trước khi triển khai**.

### 1.1. Không đồng nghĩa với “ít bảo vệ nhất”

Một hệ thống chỉ có một lớp mật khẩu và không kiểm tra quyền đối tượng có thể rất ngắn gọn, nhưng **không phải** ví dụ tốt về economy of mechanism. Lược bỏ một kiểm soát cần thiết để có ít code hơn là **làm thiếu cơ chế bảo vệ**, không phải làm cơ chế đơn giản hơn.

Ngược lại, một hệ thống vẫn có TLS, xác thực, kiểm tra quyền, IAM cho workload, audit và backup nhưng **mỗi lớp có trách nhiệm rõ, đầu vào/đầu ra rõ, ít chế độ đặc biệt**, có thể vừa phù hợp phòng vệ chiều sâu vừa tuân theo economy of mechanism.

| Quyết định | Nhìn có vẻ đơn giản | Đánh giá đúng theo nguyên tắc |
| --- | --- | --- |
| Dùng một tài khoản `admin` cho mọi dịch vụ | Ít role và dễ cấu hình | Thường sai: mở rộng đặc quyền và bán kính ảnh hưởng. |
| Tắt kiểm tra quyền trên các endpoint “nội bộ” | Giảm số lần gọi policy | Sai nếu tồn tại đường truy cập trái quyền; tạo ngoại lệ khó kiểm chứng. |
| Định nghĩa một interface kiểm tra quyền cho mọi đường tải tài liệu | Có thêm abstraction nhỏ | Có thể tốt: giảm số cách diễn giải cùng chính sách. |
| Tách account của worker khỏi account API | Thêm danh tính và policy | Có thể tốt: làm rõ quyền và ranh giới tin cậy, giảm rủi ro. |
| Dùng một engine mã hóa đã được kiểm chứng thay vì tự viết thuật toán | Ít mã đặc thù hơn | Tốt: giảm phần cơ chế cần tự bảo trì và kiểm thử. |
| Bỏ audit của thay đổi quyền vì “không ảnh hưởng chức năng” | Ít event hơn | Sai nếu audit là điều kiện bảo vệ và điều tra bắt buộc. |

Nguyên tắc không thay thế việc phân tích rủi ro. Nó giúp **chọn cách thực hiện các kiểm soát cần thiết sao cho có ít cơ hội sai và dễ đánh giá nhất**.

## 2. Vì sao độ phức tạp làm tăng rủi ro bảo mật?

Sự phức tạp tạo nhiều **đường trạng thái và tương tác** mà người kiểm tra khó bao phủ hết. Lỗi bảo mật không chỉ xuất hiện trong đoạn code “security”; chúng thường nằm ở nơi nhiều thành phần hiểu khác nhau về một quyết định.

### 2.1. Các nguồn phức tạp thường gặp

| Nguồn | Ví dụ | Hậu quả có thể xảy ra |
| --- | --- | --- |
| **Nhiều quyết định phân quyền** | Gateway, controller, worker và database dùng các quy tắc không thống nhất | Một endpoint bị bỏ qua hoặc hiểu khác quyền. |
| **Nhiều chế độ cấu hình** | `legacy_mode`, `debug_mode`, `allow_unsafe`, nhiều fallback | Có nhánh cho phép ngoài dự kiến ở production. |
| **Nhiều nguồn sự thật** | Role trong JWT, trong cache, trong DB và trong header | Quyền cũ hoặc dữ liệu giả được tin. |
| **Trạng thái quá phức tạp** | Workflow có nhiều cạnh chuyển trạng thái không rõ guard | Có đường nhảy trực tiếp tới `APPROVED` hoặc `EXECUTED`. |
| **Tích hợp đồng bộ nối tiếp** | Mỗi request gọi nhiều dịch vụ kiểm tra có timeout/retry riêng | Lỗi dây chuyền, giảm khả dụng, khó xử lý fail securely. |
| **Ngoại lệ thao tác thủ công** | “Chỉ riêng admin” được bỏ qua xác minh hoặc thay đổi DB trực tiếp | Lối tắt khó audit và khó thu hồi. |
| **Nhiều phiên bản cơ chế cũ/mới** | Cùng tồn tại endpoint kiểm tra và endpoint không kiểm tra | Đường cũ trở thành nơi bypass chính sách mới. |
| **Mã bảo mật tự xây** | Tự tạo crypto, token format hoặc parser không cần thiết | Khó review những thuộc tính an ninh tinh vi. |

Cần phân biệt **độ phức tạp cần thiết** và **độ phức tạp do thiết kế**. Một hệ thống nhiều tenant có thể thực sự cần kiểm tra quyền theo đối tượng và điều kiện trạng thái. Không thể loại bỏ những điều kiện này chỉ để giữ một hàm `if` ngắn hơn. Ta có thể làm **cách biểu diễn, điểm áp dụng và kiểm thử** của chúng rõ hơn.

### 2.2. Phần lõi tin cậy (Trusted Computing Base)

**Trusted Computing Base (TCB)** là tập các thành phần mà tính an toàn của hệ thống phụ thuộc vào việc chúng hoạt động đúng và duy trì những giả định cần thiết. Tùy phạm vi và mô hình đe dọa, TCB có thể gồm code cưỡng chế quyền, phần mềm hệ thống, quản lý khóa, nền tảng runtime và những thành phần liên quan.

Nguyên tắc economy of mechanism hướng tới **thu nhỏ hoặc đơn giản hóa phần phải được tin cậy và đánh giá**. Chẳng hạn:

- Chỉ một số module được quyền giải mã dữ liệu đặc biệt nhạy cảm, thay vì mọi service đều giữ khóa.
- Logic cấp quyền đặt ở cơ chế được quản lý, có hợp đồng rõ, thay vì nhiều bản sao tùy biến.
- Danh tính service tách biệt, để một lỗi ở worker không mặc nhiên trao quyền của administrator.
- Đường thay đổi chính sách có quyền và review riêng, để code nghiệp vụ không tự sửa luật bảo vệ nó.

**Giảm TCB không có nghĩa là tập trung toàn bộ quyền vào một process superuser.** Một điểm quyết định chung có thể giảm trùng lặp policy nhưng đồng thời tạo phụ thuộc và điểm lỗi chung; cần giữ điểm cưỡng chế (enforcement) tại nơi truy cập tài nguyên, giới hạn đặc quyền và thiết kế phục hồi.

## 3. Ranh giới tin cậy là điểm bắt đầu để đơn giản hóa

Không thể tối giản đúng một cơ chế nếu chưa biết nó đang bảo vệ đường đi nào. **Trust boundary** là nơi dữ liệu, danh tính hoặc quyền chuyển giữa các miền tin cậy. Một luồng có thể gồm client, Gateway, API, service nền, database, queue, object storage và đối tác.

```mermaid
flowchart LR
    U["Người học / Client"]
    G["Gateway: TLS và xác thực"]
    A["Document API: PEP"]
    P["Chính sách truy cập: PDP"]
    D[("Document Store")]
    W["Preview Worker"]
    Q[("Job Queue")]
    L[("Audit")]

    U --> G --> A
    A -->|"Hỏi quyền: subject/action/resource"| P
    P -->|"ALLOW hoặc DENY"| A
    A -->|"Chỉ khi được phép"| D
    A --> Q
    Q --> W
    W -->|"Quyền workload riêng"| D
    A -.-> L
    W -.-> L
```

**PEP (Policy Enforcement Point)** là nơi thực thi quyết định, chặn hành động sai; **PDP (Policy Decision Point)** là nơi đánh giá chính sách. Chúng có thể cùng nằm trong một service hoặc tách riêng. Dù dùng mô hình nào, **mọi đường truy xuất nhạy cảm phải được cưỡng chế quyền**, bao gồm download, export, batch, worker và API quản trị.

Để tối giản:

1. Xác định **mỗi quyết định bảo mật** nằm ở đâu, ai sở hữu và dùng nguồn dữ liệu nào.
2. Loại bỏ các đường bypass thừa, không để một tài nguyên có “đường chính” bảo vệ và “đường phụ” bỏ kiểm tra.
3. Chuẩn hóa contract giữa các thành phần: token nào được tin, tenant nào được xác minh, ai quyết định quyền đối tượng.
4. Tránh sao chép logic chính sách không được kiểm soát nhưng vẫn giữ **kiểm soát bổ sung độc lập** ở các lớp thích hợp.
5. Đảm bảo khi phụ thuộc lỗi, phần còn lại không tự chuyển sang `ALLOW` hoặc dùng thông tin do client tự khai.

Một sơ đồ kiến trúc tốt không cần “vẽ càng ít hộp càng hay”; nó giúp thấy rõ **đường tấn công, điểm kiểm soát và trách nhiệm**.

## 4. Phân biệt sự đơn giản ở mã nguồn và sự đơn giản trong hành vi

Đếm số dòng code, thư viện hay service không đủ để kết luận thiết kế an toàn hơn. Hãy xem ví dụ mô tả quyền truy cập file.

### 4.1. Mẫu ngắn nhưng nguy hiểm

```python
# Pseudocode CÓ LỖ HỔNG: minh họa điều KHÔNG nên làm.
def download_file(request, file_id):
    if request.user.is_authenticated:
        return storage.download(file_id)
    raise Unauthorized()
```

Hàm trông ngắn gọn nhưng giả định sai: **đăng nhập đồng nghĩa với quyền tải mọi file**. Nếu biết `file_id` của người khác, actor có thể tải dữ liệu ngoài phạm vi. Đó là ví dụ Broken Object Level Authorization (BOLA/IDOR).

“Đơn giản” ở đây chỉ là **ít điều kiện**, không phải biểu diễn chính xác mục tiêu bảo mật.

### 4.2. Mẫu tường minh, có thể kiểm chứng

```python
# Pseudocode: mô tả trách nhiệm và nguồn dữ liệu đáng tin.
def download_file(request, file_id):
    actor = verify_identity(request)
    if actor is None:
        raise Unauthorized()

    # Tenant là ngữ cảnh đã được xác minh, không lấy nguyên từ query/header.
    file = repository.find_scoped(
        file_id=file_id,
        tenant_id=actor.active_tenant_id,
    )
    if file is None:
        raise NotFound()

    decision = authorization.can(
        subject=actor,
        action="file:download",
        resource=file,
    )

    # UNKNOWN, ERROR, DENY và trường hợp không có rule đều không phải ALLOW.
    if decision is not True:
        raise Forbidden()

    audit.record_download(actor.id, file.id)
    return storage.download_by_id(file.storage_key)
```

Đoạn thứ hai dài hơn nhưng trách nhiệm rõ:

- **Xác thực** chủ thể và tenant từ nguồn tin cậy.
- **Tìm tài nguyên đúng phạm vi**, giảm nguy cơ truy cập chéo tenant.
- **Kiểm tra quyền trên đối tượng cụ thể**, không chỉ vai trò chung.
- **Mặc định từ chối** khi chính sách không trả ALLOW rõ ràng.
- **Ghi nhận hành động nhạy cảm** theo chính sách không tiết lộ dữ liệu riêng.

Trong triển khai thực tế, cần xử lý lỗi truy vấn, audit, download stream, thời gian hiệu lực quyền, cache, quyền storage và các đường export/preview. Ví dụ không nói rằng một hàm tự thân bảo đảm mọi yêu cầu an toàn; nó chỉ làm rõ một **hợp đồng bảo mật** có thể đưa vào kiểm thử.

### 4.3. Đơn giản hóa ở đâu mới có giá trị?

| Có thể đơn giản hóa | Không được lược bỏ |
| --- | --- |
| Hợp nhất tên permission thành từ điển nhất quán | Phân biệt quyền đọc, sửa, xuất hàng loạt và xóa khi rủi ro khác nhau |
| Dùng một interface đánh giá quyền có tham số rõ ràng | Kiểm tra đối tượng, tenant và trạng thái nghiệp vụ |
| Loại bỏ endpoint legacy không dùng | Đường được yêu cầu cho khôi phục hoặc trường hợp nghiệp vụ hợp lệ |
| Loại bỏ config flag không còn cần | Hành vi `deny by default` khi thông tin không đáng tin |
| Dùng primitive mã hóa và thư viện đã kiểm chứng | Xác minh khóa, nonce, quyền sử dụng khóa và xử lý lỗi |
| Đơn giản hóa số bước của một workflow | Tính độc lập maker–checker và điều kiện phê duyệt được yêu cầu |

## 5. Những cách áp dụng economy of mechanism

### 5.1. Một trách nhiệm rõ cho mỗi kiểm soát

Một lớp bảo vệ nên có đầu vào, đầu ra và phạm vi quyết định được mô tả. Ví dụ:

| Thành phần | Trách nhiệm chính | Không nên tự nhận làm |
| --- | --- | --- |
| **Gateway** | TLS, xác thực bước đầu, kiểm soát biên và định tuyến | Tự khẳng định mọi user có quyền trên mọi file trong database |
| **Identity service** | Xác minh principal, phiên, claim/credential theo chính sách | Quyết định mọi quan hệ sở hữu nghiệp vụ mà nó không quản lý |
| **Document API** | Phân quyền tài nguyên, giới hạn tenant, lọc dữ liệu trả về | Cấp quyền database quản trị cho người dùng |
| **Policy service/library** | Đánh giá permission và điều kiện đã định nghĩa | Suy đoán `ALLOW` khi dữ liệu quan hệ thiếu hoặc lỗi |
| **Storage** | Cưỡng chế quyền của workload, lưu trữ và bảo vệ dữ liệu | Tin `user_id` trong đường dẫn như chứng cứ phân quyền |
| **Audit service** | Thu nhận và bảo vệ bằng chứng truy cập theo chính sách | Chứa token/password vì “sau này cần debug” |

**Ranh giới trách nhiệm rõ** giúp thay đổi một thành phần mà không vô tình thay đổi chính sách ở nơi khác. Nhưng không nên hiểu là mỗi trách nhiệm luôn phải có một microservice; chia nhỏ quá mức sẽ tạo network hop và cấu hình vận hành dư thừa.

### 5.2. Ưu tiên cơ chế đã được kiểm chứng

Bảo mật thường có những vấn đề khó và dễ sai như mật mã, xác thực chứng chỉ, mật khẩu, token, session, parser, kiểm soát quyền và kiểm tra đầu vào. Tự tạo ra một giải pháp mới chỉ vì trông đơn giản có thể làm **tăng lượng mã bảo mật cần đánh giá**.

Các thực hành nên ưu tiên:

- Dùng TLS với thư viện và cấu hình được hỗ trợ, không tự viết handshake hoặc tắt xác minh chứng chỉ.
- Dùng thuật toán/hash mật khẩu phù hợp và thư viện đáng tin cậy; không tự “mã hóa mật khẩu” để sau này giải mã.
- Dùng cơ chế IAM/workload identity và KMS/secret manager thích hợp thay vì cùng một khóa admin nằm trong config của mọi service.
- Dùng policy/role có ngữ nghĩa rõ khi framework hỗ trợ; vẫn xác minh đặc quyền trên đối tượng thật ở tầng nghiệp vụ.
- Dùng serializer/parameterized query và các cơ chế xử lý đầu vào đã được kiểm chứng cho công nghệ đang sử dụng.

**Dùng thư viện có sẵn không có nghĩa là tự động an toàn.** Phải xem phiên bản được bảo trì, cấu hình, mô hình tin cậy, quyền tích hợp, lộ trình nâng cấp và test hành vi thực.

### 5.3. Giảm số trạng thái và đường ngoại lệ không cần thiết

Một workflow duyệt có thể có trạng thái `DRAFT → PENDING → APPROVED/REJECTED → EXECUTED`. Nếu thêm nhiều nhánh `TEMP_APPROVED`, `ADMIN_OVERRIDE`, `LEGACY_APPROVED` và `AUTO_APPROVED` mà không có semantics được thẩm định, việc chứng minh SoD và fail securely trở nên khó khăn.

Đơn giản hóa theo hướng:

1. Mô tả **tất cả trạng thái hợp lệ** và các transition được phép.
2. Đặt một guard thống nhất cho các chuyển trạng thái có cùng điều kiện.
3. Loại bỏ đường API có thể cập nhật trực tiếp trường server-owned.
4. Quy định rõ ngoại lệ khẩn cấp với người sở hữu, thời hạn, kiểm toán và đối soát.
5. Kiểm tra cạnh không hợp lệ và lỗi phụ thuộc; không nhảy vào trạng thái tác động khi thiếu bằng chứng.

“Ít trạng thái” chỉ đúng nếu vẫn mô tả đủ những khác biệt nghiệp vụ và rủi ro, chẳng hạn `APPROVED` khác `EXECUTED`: một bên ghi nhận quyền thực hiện, một bên đã có side effect.

### 5.4. Giảm số chế độ cấu hình và mặc định an toàn

Các cờ như `skip_auth`, `verify_tls=false`, `admin_mode=true` và `allow_everything_on_timeout` có thể tạo những nhánh nguy hiểm dễ bị vô tình bật lại.

Cần phân loại:

- **Cấu hình bắt buộc an toàn** không được tắt trong production, hoặc chỉ đổi qua quy trình rủi ro được phê duyệt.
- **Tính năng có thể bật/tắt** nhưng mọi trạng thái vẫn giữ kiểm soát tài nguyên và bảo vệ dữ liệu.
- **Chế độ chẩn đoán** được cô lập, không làm lộ secret hoặc mở quyền trên dữ liệu thật.
- **Ngoại lệ** có giới hạn tài nguyên, người chịu trách nhiệm, lý do và thời hạn.

Mỗi cờ mới làm tăng số tổ hợp hành vi cần kiểm tra. Nếu có bốn cờ Boolean độc lập, có thể có tới **16 tổ hợp cấu hình** về mặt lý thuyết; thêm hai cờ tạo thành **64 tổ hợp**. Không phải mọi tổ hợp đều hợp lệ hay được dùng, nhưng ví dụ cho thấy lý do phải hạn chế nhánh cấu hình, khai báo các cấu hình được hỗ trợ và kiểm tra cấu hình thực tế.

### 5.5. Giới hạn quyền và phạm vi dữ liệu được xử lý

Đơn giản hóa không chỉ ở code. Một workload chỉ đọc một queue và ghi một vùng lưu thường dễ đánh giá hơn workload có quyền truy cập mọi database, secret và cổng mạng.

Đặc quyền tối thiểu và giới hạn tài nguyên tạo **hợp đồng tin cậy nhỏ hơn**:

- Mỗi worker có identity riêng theo nhiệm vụ.
- Quyền trên database/queue/object storage được cấp theo hành động và tài nguyên.
- Service không cần Kubernetes API không tự gắn service account token.
- Không thu thập hoặc sao chép dữ liệu cá nhân không cần thiết.
- Endpoint debug, cổng thử nghiệm và tài khoản demo được tắt ở môi trường thật.

Điều này giảm cả **bề mặt tấn công** lẫn số trường hợp an toàn phải xem xét.

## 6. Ví dụ kiến trúc: từ nhiều đường kiểm tra tới một hợp đồng quyền nhất quán

Giả sử một ứng dụng hỗ trợ tải giáo trình qua REST, GraphQL, link tải tạm, batch export và Preview Worker. Thiết kế ban đầu như sau:

- REST kiểm tra role `student`, nhưng không kiểm tra enrollment của khóa học.
- GraphQL chỉ kiểm tra `isLoggedIn`.
- Link tải tạm được cấp bằng endpoint cho phép truyền `tenant_id` tự do.
- Batch export chạy bằng tài khoản admin và không gọi policy nghiệp vụ.
- Worker nhận `file_id` trong queue và tự tải file mà không đối chiếu job được ủy quyền.

Có **năm cách diễn giải quyền tải tài liệu**, đồng nghĩa nhiều đường bypass. Việc thêm một middleware “chặn thêm một lần” không tự giải quyết sự không nhất quán.

### 6.1. Mục tiêu thiết kế

> **OBJ-DOC-01:** Mọi đường đọc hoặc xuất tài liệu riêng tư phải chỉ cho phép chủ thể có quyền trên tài nguyên cụ thể trong tenant đã xác minh; khi không thể xác định quyền, không phát dữ liệu hoặc URL cấp quyền. Workload chỉ có khả năng thao tác trong phạm vi nhiệm vụ được ủy quyền.

Thiết kế lại theo một **hợp đồng kiểm tra quyền**:

```text
authorize(
  verified_subject,
  action,
  resolved_resource,
  trusted_context
) -> ALLOW | DENY | ERROR

Quy tắc thực thi:
- Chỉ ALLOW rõ ràng mới cho phép tiếp tục.
- DENY hoặc ERROR không tạo side effect nhạy cảm.
- Resource/tenant lấy từ nguồn đã xác minh.
- Không kênh nào có đường bypass khi gọi cùng tài nguyên.
```

Đây là *contract*, không nhất thiết một dịch vụ trung tâm. Các adapter REST, GraphQL, export và link tạm có thể dùng cùng thư viện hoặc engine đã được review; nơi thực thi thực sự vẫn phải xác nhận đối tượng và ngữ cảnh.

### 6.2. Thiết kế luồng mới

```mermaid
flowchart TD
    REST["REST / GraphQL / Export"]
    API["Document API: PEP"]
    RULE["Policy contract"]
    DB[("Metadata + permissions")]
    BLOB[("Private object storage")]
    JOB["Authorized job record"]
    QUEUE[("Queue")]
    WORKER["Preview Worker"]
    AUDIT[("Audit")]

    REST --> API
    API --> DB
    API --> RULE
    RULE --> DB
    API -->|"ALLOW: cấp dữ liệu / URL giới hạn"| BLOB
    API -->|"Tạo job được kiểm tra quyền"| JOB
    JOB --> QUEUE
    QUEUE --> WORKER
    WORKER -->|"Đối chiếu job/tenant/quyền workload"| JOB
    WORKER -->|"Truy cập có scope"| BLOB
    API -.-> AUDIT
    WORKER -.-> AUDIT
```

**Quan trọng:** Queue không phải nguồn sự thật cho quyền. Nếu có event giả hoặc event trùng, worker cần kiểm tra job có hiệu lực và danh tính workload của nó không có quyền vượt phạm vi lưu trữ. URL được ký chỉ cấp quyền trong phạm vi/tác vụ/thời hạn cụ thể; người sở hữu URL có thể dùng nó cho đến khi hết hiệu lực hoặc bị chặn theo khả năng nền tảng, nên phải xem xét rủi ro chia sẻ và thu hồi.

### 6.3. Ma trận so sánh trước/sau

| Đặc tính | Thiết kế phân tán, thiếu nhất quán | Thiết kế economy of mechanism |
| --- | --- | --- |
| Nguồn quyền | Role, header và logic riêng mỗi endpoint | Danh tính/quan hệ/tài nguyên có nguồn kiểm chứng |
| Hợp đồng quyền | Nhiều tên và semantics không đồng nhất | Permission/action và quyết định có nghĩa thống nhất |
| Điểm cưỡng chế | Một số đường đi bỏ qua | Mọi đường nhạy cảm có PEP rõ |
| Tài khoản workload | Một credential admin dùng chung | Credential theo nhiệm vụ, scope hẹp |
| Lỗi policy | Có đường cho phép khi timeout | Từ chối hoặc lỗi an toàn, có tín hiệu vận hành |
| Tài nguyên export | Có thể lấy cả tenant không kiểm soát | Chỉ phạm vi đã được duyệt và được audit |
| Khả năng kiểm thử | Nhiều kịch bản ngầm, khó liệt kê | Ma trận actor/action/resource và đường truy cập |
| Chi phí đổi policy | Sửa nhiều nơi, dễ lệch | Đổi policy theo contract, kiểm thử hồi quy các adapter |

Đây là **giảm độ phức tạp của hành vi và quyền**, không nhất thiết giảm số service. Vẫn cần kiểm tra tương thích, độ trễ và độ tin cậy của policy dependency dùng chung.

## 7. Phòng vệ chiều sâu không mâu thuẫn với economy of mechanism

Một lo ngại thường gặp: nếu economy of mechanism khuyến khích đơn giản, có nên bỏ bớt lớp bảo vệ để tránh kiến trúc phức tạp? Câu trả lời là **không bỏ lớp chỉ vì nó là một lớp**.

**Defense in depth** muốn nhiều kiểm soát bổ sung để một lỗi không làm sụp toàn bộ phòng vệ. **Economy of mechanism** muốn mỗi kiểm soát cần thiết được triển khai **rõ, nhỏ, dễ kiểm toán**, không chồng chéo chức năng vô ích. Cần đánh giá theo rủi ro và cách thất bại.

| Tình huống | Nhiều lớp có giá trị? | Cách giảm phức tạp |
| --- | --- | --- |
| API kiểm tra quyền đối tượng và DB credential chỉ được đọc một view | Có: hạn chế rủi ro theo hai cơ chế khác nhau | Rõ contract API, quyền DB, dữ liệu và test âm tính |
| Ba middleware đều kiểm tra cùng header `X-Admin` do client gửi | Không: cùng tin nguồn không đáng tin | Bỏ nguồn tự khai, xác minh danh tính và quyền theo một policy đúng |
| TLS từ client đến Gateway và TLS/mTLS giữa các service | Có nếu threat model yêu cầu bảo vệ các chặng tin cậy | Chuẩn hóa cấp/đổi chứng chỉ, kiểm tra peer và observability |
| Hai hệ thống WAF có rule trùng lặp, không có owner và không đo false positive | Chưa chắc: có thể gây rối và chặn nhầm | Xác định vai trò mỗi lớp, hợp nhất rule trùng, giữ lớp có giá trị |
| Audit và backup bên cạnh kiểm soát truy cập | Có: phục vụ phát hiện, điều tra và phục hồi | Tối giản dữ liệu log, phân quyền truy cập, rõ retention/restore |

Một thiết kế chỉ nên được gọi là “đơn giản hơn” sau khi kiểm tra **khả năng bảo vệ, phạm vi lỗi, phụ thuộc, khả năng vận hành và khả năng hồi phục**, không chỉ nhìn sơ đồ ít thành phần.

### 7.1. Đặc biệt cảnh giác với shared failure

Nếu nhiều lớp cùng dựa vào một JWT claim chưa xác minh, một cache có quyền cũ hoặc một policy engine cấu hình sai, chúng có thể cùng thất bại. Đơn giản hóa nên làm rõ **điểm phụ thuộc chung**, và lựa chọn cơ chế bù trừ tương ứng với rủi ro.

Ví dụ API kiểm tra đối tượng bằng policy engine, trong khi tài khoản DB giới hạn chỉ một tập bảng/view; khi API bị chiếm quyền, DB không nên tự có quyền sửa IAM hay xóa backup. Hai lớp phục vụ trách nhiệm khác nhau và tạo giới hạn độc lập tương đối.

## 8. Quy trình áp dụng nguyên tắc trong thiết kế hệ thống

### Bước 1. Viết tài sản, threat scenario và yêu cầu an toàn

Đừng bắt đầu bằng “hãy giảm số service”. Hãy ghi rõ tài sản nhạy cảm, actor, hành động được phép, hậu quả nếu lộ/sửa/xóa dữ liệu và các yêu cầu bảo vệ không thể thiếu.

Ví dụ: *Học viên chỉ được xem bài nộp thuộc mình hoặc được chia sẻ hợp lệ, không thể tải bài thuộc tenant khác dù biết ID hoặc URL.*

### Bước 2. Vẽ toàn bộ đường dữ liệu và điểm thực thi quyền

Dựng sơ đồ client → Gateway → API → service → database/storage, cả worker, queue, webhook, job, export, admin và CI/CD. Đánh dấu ranh giới tin cậy, nơi xác thực và nơi thực thi phân quyền.

Lập danh mục các đường có thể gây **cùng side effect**. Nếu có nhiều endpoint có thể sửa một trạng thái bảo mật, việc dọn một endpoint nhưng bỏ sót đường khác không làm hệ thống an toàn.

### Bước 3. Kiểm kê các quyết định và cơ chế bị lặp

Tìm những cách quyết định quyền, kiểm chứng input, tạo token, truy cập secret, xử lý lỗi và ghi audit đang tồn tại. Với mỗi cơ chế, hỏi:

- Nó bảo vệ rủi ro riêng nào?
- Có dùng cùng nguồn thông tin nhưng diễn giải khác nhau không?
- Có tài nguyên nào được phép bypass do cấu hình legacy/debug không?
- Có thể dùng một hợp đồng rõ ràng mà không mở điểm lỗi chung không?
- Có cần giữ nhiều lớp độc lập để giảm bán kính ảnh hưởng không?

### Bước 4. Đơn giản hóa contract và phạm vi quyền

Định nghĩa permission, tài nguyên, điều kiện, `ALLOW/DENY/ERROR`, quy tắc fail securely và owner. Loại bỏ chế độ thừa, hạn chế trạng thái không được thẩm định và giảm quyền wildcard.

Có thể sử dụng **policy-as-code** hoặc interface chung để quản lý quyết định, nhưng việc cưỡng chế vẫn phải ở đúng điểm tài nguyên được truy cập. “Một policy trung tâm” sẽ không giải quyết vấn đề nếu endpoint vẫn có đường bỏ qua PEP.

### Bước 5. Dùng cấu hình mặc định an toàn

Trước khi nhận traffic/dữ liệu thật, tài nguyên mới cần có quyền tối thiểu, khóa truy cập công khai không cần thiết, mã hóa/kết nối bảo vệ theo policy và cơ chế xử lý lỗi rõ ràng.

Kiểm tra rõ từng ngoại lệ. Mọi `skip_auth` và `allow_on_error` trong môi trường thật cần được xem là chỉ báo nguy hiểm; không được giả định chúng “không bao giờ được bật”.

### Bước 6. Chứng minh bằng test dương tính, âm tính và lỗi

Các phép thử cần cho thấy cả **tác vụ hợp lệ thành công** và **đường sai quyền bị chặn**. Không chỉ test hàm policy, hãy test đường API, export, queue, worker và cập nhật trạng thái cuối.

Hãy thử các tình huống policy engine không phản hồi, credential bị thu hồi, resource đổi tenant, trạng thái thay đổi đồng thời, event bị lặp và dữ liệu đầu vào thiếu/không tin cậy. Kiểm tra không có side effect khi phải từ chối.

### Bước 7. Đo gánh nặng vận hành và duy trì

Theo dõi p95/p99 độ trễ kiểm tra quyền, lỗi phụ thuộc, cấu hình không nhất quán, số đường truy cập chưa được kiểm chứng, khối lượng log, cảnh báo nhiễu và công sức thay đổi policy. Khi thêm chức năng mới, đánh giá nguy cơ tạo thêm một đường bypass trước khi phát hành.

Nếu một cải tiến giảm số thành phần nhưng khiến đội vận hành không xác định được lỗi hoặc người duyệt quyền, đó có thể là **đơn giản về biểu đồ nhưng phức tạp trong thực tế**.

## 9. Đo thế nào để biết thiết kế thực sự đơn giản hơn?

Không có một “điểm economy of mechanism” chuẩn áp dụng cho mọi hệ thống. Có thể sử dụng một tập tín hiệu **định lượng và định tính** để so sánh thiết kế trước/sau trong cùng phạm vi.

| Tín hiệu | Cách quan sát | Cảnh báo khi |
| --- | --- | --- |
| **Số điểm có thể cấp quyền trên tài nguyên nhạy cảm** | Kiểm kê API, job, admin tool, DB procedure | Có đường chưa được mô tả hoặc không có PEP. |
| **Số nguồn dữ liệu quyết định quyền** | Vẽ nguồn role, owner, tenant, relation, cache | Các nguồn mâu thuẫn hoặc có claim tự khai từ client. |
| **Số chế độ đặc biệt và nhánh fallback** | Rà config flag, legacy mode, error handling | Có nhánh production bypass kiểm tra hoặc dùng `ALLOW` khi lỗi. |
| **Phạm vi TCB và đặc quyền** | Kiểm kê service có khả năng giải mã/sửa IAM/DB | Quá nhiều service hoặc người có quyền rộng không cần thiết. |
| **Độ bao phủ test** | Ma trận actor × action × resource × entry path | Chỉ test UI hoặc luồng thành công, thiếu case trái quyền. |
| **Độ trễ và availability khi có lỗi** | Tracing policy, timeout, dependency, p95/p99 | Một phụ thuộc mới gây lỗi dây chuyền hoặc tạo fallback không an toàn. |
| **Chi phí thay đổi chính sách** | Số nơi sửa, thời gian review, số lỗi hồi quy | Một thay đổi phải sửa nhiều bản sao logic không đồng nhất. |
| **Auditability** | Khả năng giải thích vì sao allow/deny và ai thay policy | Không xác định được owner, không có log hoặc log không đáng tin. |

**Số dòng code giảm** có thể là kết quả tốt nhưng không phải KPI bảo mật tự thân. Cần giải thích vì sao bảo vệ tương đương hoặc tốt hơn sau khi thay đổi. Cũng không nên cố giảm số lớp bắt buộc chỉ để có sơ đồ “đẹp”.

### 9.1. Ví dụ so sánh có tiêu chí rõ

Giả sử thiết kế cũ có sáu đường đọc tài liệu, ba bộ rule và hai cờ bypass, còn thiết kế mới có sáu đường nhưng chung contract đánh giá quyền, một nguồn dữ liệu sở hữu được xác minh và không có cờ bypass production.

Có thể báo cáo:

- **Đường nghiệp vụ:** vẫn sáu, không làm mất chức năng.
- **Nguồn quyết định quyền:** ba kiểu diễn giải → một contract nhất quán.
- **Cờ bỏ kiểm tra:** hai → không còn trên đường production.
- **Test:** trước chỉ kiểm tra user đăng nhập; sau có truy cập chéo tenant, đối tượng ngoài quyền, URL hết hạn, event giả, policy timeout và kiểm tra thu hồi.
- **Chi phí vận hành:** kiểm tra p95/p99, lỗi PDP và các sự kiện bị từ chối để xác định tác động mới.

Kết luận tốt không phải “giảm ba xuống một nên chắc chắn an toàn”. Kết luận tốt là **có ít cách diễn giải và bypass hơn, đồng thời kiểm thử xác nhận những điều kiện bảo vệ quan trọng vẫn được thực thi**.

## 10. Rủi ro của việc đơn giản hóa quá mức

Một số thiết kế được gọi là “tối giản” thực chất là bỏ qua sự khác biệt quan trọng.

### 10.1. Dùng role quá rộng để khỏi phải quản lý quyền

Chỉ có `admin` và `user` giúp mô hình RBAC ngắn, nhưng khi một người chỉ cần công bố điểm của lớp được phân công thì hệ thống có thể buộc cấp `admin`. Thiết kế tốt hơn là role ổn định kết hợp binding theo tài nguyên/tenant, dùng điều kiện nghiệp vụ khi cần, tránh sinh role riêng cho từng bản ghi.

### 10.2. Dùng một “security gateway” cho tất cả

Gateway có thể xử lý xác thực và kiểm soát biên, nhưng thường không biết quyền sở hữu của từng đối tượng trong database. Nếu backend tin rằng yêu cầu đã qua Gateway là được phép làm mọi việc, lỗi BOLA vẫn tồn tại. Một điểm quyết định tập trung có thể hữu ích nhưng **PEP tại thành phần sở hữu tài nguyên** vẫn cần kiểm tra hành động đúng ngữ cảnh.

### 10.3. Bỏ exception handling để có ít nhánh

Nếu code không xử lý timeout của KMS hay policy engine, hệ thống có thể trả lỗi không kiểm soát hoặc tự đi vào fallback nguy hiểm. Số nhánh tối thiểu **phải bao gồm hành vi khi lỗi an toàn**, phân biệt trạng thái hợp lệ với trạng thái không xác minh được.

### 10.4. Tự viết mật mã hoặc token vì “nhẹ hơn”

Một thuật toán tự chế có thể chỉ vài dòng nhưng thiếu các thuộc tính bảo mật quan trọng. Thiết kế an toàn thường dùng primitive, thư viện và giao thức đã được thẩm định, đồng thời giảm logic đặc thù xung quanh chúng.

### 10.5. Dồn tất cả quyền và bí mật vào một nơi

Một “service bảo mật tổng” có thể giúp cấu hình tập trung, nhưng nếu có quyền dùng mọi khóa, thay mọi policy và đọc mọi tenant thì tác động khi bị chiếm quyền rất lớn. Cần tách quyền chức năng, quản trị và khả năng giải mã khi threat model yêu cầu; quan sát và dự phòng đối với điểm phụ thuộc chung.

### 10.6. Bỏ log/backup vì không thuộc luồng chính

Audit và backup thường không tham gia mọi response đồng bộ nhưng cần thiết cho phát hiện, điều tra và phục hồi. Tối giản đúng nghĩa là **ghi đủ bằng chứng cần, không ghi secret; giữ bản sao phù hợp, không cho phép mọi tài khoản xóa**, chứ không loại bỏ khả năng biết và sửa sự cố.

## 11. Tình huống chi tiết: duyệt thay đổi quyền trên production

Một tổ chức có workflow thay đổi IAM production. Quy trình yêu cầu người đề xuất tạo bản thay đổi, người duyệt độc lập chấp thuận và pipeline thực thi đúng policy đã được duyệt.

### 11.1. Thiết kế phức tạp và khó chứng minh

- UI có nút `Approve` chỉ cho reviewer, nhưng một endpoint `PATCH /requests/{id}` vẫn cập nhật `status`.
- Hai service tự kiểm tra “reviewer khác maker” bằng hai kiểu ID khác nhau.
- Pipeline cho phép nhận policy trực tiếp từ request thay vì snapshot được duyệt.
- Có cờ `emergency=true` để bỏ qua kiểm tra, không giới hạn người dùng hoặc thời gian.
- Service account pipeline có quyền sửa IAM cho mọi môi trường.

Sơ đồ có thể chỉ vài service, nhưng tồn tại nhiều **cách để đạt một kết quả nguy hiểm** mà không cần phê duyệt thực sự.

### 11.2. Thiết kế đơn giản hóa có kiểm soát

Xác định một invariant dễ kiểm chứng:

> Chỉ được triển khai IAM production nếu có approval hợp lệ của principal độc lập, gắn với `policy_digest`, môi trường, quyền và revision cụ thể; executor chỉ thực hiện snapshot đó. Thiếu điều kiện hoặc không thể xác minh thì không phát sinh thay đổi IAM.

Thiết kế:

1. Lưu yêu cầu và snapshot policy bất biến theo revision.
2. Một command `approve` có guard về quyền reviewer, quan hệ độc lập, môi trường và digest.
3. Không cho client cập nhật trực tiếp trạng thái và trường phê duyệt.
4. Pipeline chỉ được đọc snapshot đã duyệt và có IAM scope giới hạn theo môi trường.
5. Thao tác khẩn cấp có quy trình break-glass riêng, thời hạn, cảnh báo, audit và hậu kiểm.
6. Log thể hiện actor, revision, quyết định, người duyệt và kết quả, không chứa token hoặc secret.

### 11.3. Bảng phép thử trọng yếu

| Ca | Kết quả yêu cầu |
| --- | --- |
| Người tạo yêu cầu gọi thẳng endpoint duyệt | Không có approval hợp lệ và không thay IAM. |
| Reviewer ngoài phạm vi production duyệt | Bị từ chối. |
| Đổi `policy_digest` sau khi duyệt | Buộc tạo revision mới hoặc không deploy bản thay đổi. |
| Pipeline nhận event `Approved` giả | Không thực thi khi không có trạng thái/approval bền vững hợp lệ. |
| Hai request duyệt và sửa policy chạy đồng thời | Không kết hợp approval revision cũ với payload mới. |
| Policy service không phản hồi | Không bỏ qua kiểm tra hoặc deploy không đủ bằng chứng. |
| Break-glass được kích hoạt hợp lệ | Theo đúng phạm vi, có thời hạn, audit và đối soát. |
| Worker thử thay IAM ngoài scope | Bị nền tảng IAM từ chối. |
| Triển khai hợp lệ bởi reviewer độc lập | Thành công và có thể truy vết digest đã triển khai. |

**Bài học:** thay vì bổ sung nhiều kiểm tra rời rạc quanh một quy trình mơ hồ, hãy tạo một **hợp đồng bất biến nhỏ và tường minh**, rồi bảo đảm mọi đường gây side effect phải tuân thủ nó. Đây là cách phối hợp economy of mechanism với SoD, least privilege và defense in depth.

## 12. Bài tập thực hành: tối giản cơ chế mà không giảm bảo vệ

Một nền tảng học tập có dịch vụ phát hành chứng chỉ. Học viên hoàn thành khóa, giảng viên xác nhận kết quả, `Certificate API` tạo chứng chỉ và `Delivery Worker` gửi email. Hệ thống cũ có:

- `GET /certificates/{id}` chỉ kiểm tra đã đăng nhập.
- `GET /legacy/download/{id}` không kiểm tra tenant để hỗ trợ ứng dụng cũ.
- `POST /certificates/issue` cho phép client gửi `verified=true`.
- Hai service giữ cùng khóa ký chứng chỉ trong biến môi trường.
- `Delivery Worker` có quyền ghi/sửa tất cả chứng chỉ.
- Ba cờ `legacy`, `debug`, `skip_validation` có thể được bật độc lập.
- Audit ghi nguyên token để thuận tiện truy vết.

**Yêu cầu:**

1. Chỉ ra tối thiểu **bảy điểm làm TCB/bề mặt tấn công lớn hơn cần thiết**.
2. Viết một security objective cho thao tác phát hành và một objective cho thao tác tải chứng chỉ.
3. Đề xuất cách thống nhất contract và xác minh quyền, không làm mất chức năng người học hợp lệ.
4. Nêu những lớp **không được bỏ** dù làm kiến trúc dài hơn.
5. Viết ba negative tests, một failure test và một test kiểm tra hai đường tải cùng áp chính sách.
6. Chọn ba số liệu để đánh giá thiết kế mới sau triển khai.

### Gợi ý đáp án

| Vấn đề | Thiết kế cải thiện | Bằng chứng |
| --- | --- | --- |
| Endpoint download chính chỉ kiểm tra đăng nhập | Kiểm tra quyền trên chứng chỉ, tenant và người sở hữu | User A không lấy được chứng chỉ riêng của user B. |
| Endpoint legacy bỏ kiểm tra | Loại bỏ/điều hướng qua cùng PEP hoặc áp policy tương đương | Cả hai đường tải từ chối sai tenant. |
| Client tự khai `verified=true` | Kiểm tra bằng chứng hoàn thành từ nguồn nghiệp vụ đáng tin | Client giả claim không thể tự phát hành. |
| Hai service cùng có khóa ký | Thu hẹp dịch vụ có quyền ký, quản lý khóa và tách quyền | Worker không thể giả lập chứng chỉ mới. |
| Worker có quyền sửa toàn bộ | Chỉ quyền đọc job cần gửi và lấy tệp đã được phát hành | Worker không được cập nhật/cấp chứng chỉ. |
| Ba cờ với nhiều tổ hợp | Giảm chế độ hỗ trợ, cấm bypass validation ở production | Cấu hình mới không cho `skip_validation` trên dữ liệu thật. |
| Audit ghi token thô | Log actor/action/resource/outcome đã lọc và có retention | Test token giả không xuất hiện trong log. |

**Mục tiêu phát hành:** chỉ thành phần được ủy quyền mới ký/cấp chứng chỉ dựa trên kết quả hoàn thành đã được xác minh; người học không thể tự tạo chứng chỉ hợp lệ bằng tham số client. **Mục tiêu tải:** người dùng chỉ được tải chứng chỉ được chia sẻ hợp lệ với mình hoặc được công khai có chủ đích, không thể tải chứng chỉ riêng của tenant khác.

**Negative tests:** user A tải chứng chỉ B; client gửi `verified=true` khi chưa hoàn thành; worker thử ký/sửa chứng chỉ. **Failure test:** service xác minh hoàn thành không sẵn sàng thì không tự cấp chứng chỉ. **So sánh hai đường tải:** cùng danh tính/tài nguyên phải có cùng quyết định quyền, không phụ thuộc tên endpoint.

**Số liệu:** tỷ lệ test quyền âm tính đạt, số cấu hình bỏ kiểm tra còn tồn tại, độ trễ p95 phát hành/tải và số service có quyền dùng khóa ký. Chọn ít nhất ba chỉ số có owner và cách thu thập phù hợp.

## 13. Checklist review kiến trúc theo economy of mechanism

- [ ] Tài sản, kịch bản đe dọa và security objective đã được xác định trước khi chọn cơ chế.
- [ ] Đường dữ liệu và trust boundary từ client tới API, worker, queue, database, storage và đối tác đã được vẽ.
- [ ] Mỗi kiểm soát có trách nhiệm, chủ sở hữu, nguồn dữ liệu tin cậy và hành vi khi lỗi rõ ràng.
- [ ] Mọi đường truy cập hoặc thay đổi tài sản nhạy cảm có điểm cưỡng chế quyền tương ứng.
- [ ] Không có endpoint legacy/debug/admin bỏ qua kiểm tra mà không có thiết kế ngoại lệ được kiểm soát.
- [ ] Cấu hình mặc định không tự cấp quyền rộng, không công khai dữ liệu và không chuyển `ERROR` thành `ALLOW`.
- [ ] Logic phân quyền dùng semantics/permission nhất quán, không dựa vào role/tenant do client tự khai.
- [ ] Phần mã tự phát triển liên quan crypto, token, session và parser được giảm khi có thư viện/cơ chế đã được kiểm chứng phù hợp.
- [ ] Các trạng thái workflow, transition guard và hành động có side effect được mô tả tường minh; không có lối tắt tùy tiện.
- [ ] Quyền workload, database, secret, khóa và CI/CD giới hạn đúng tác vụ, không dồn mọi quyền vào credential dùng chung.
- [ ] Kiểm soát độc lập có giá trị cho phòng vệ chiều sâu vẫn được giữ, không loại bỏ chỉ để giảm số lớp.
- [ ] Có positive tests, negative tests và failure tests đối với các đường vào và ranh giới quan trọng.
- [ ] Có cách thu hồi quyền, cập nhật chính sách, kiểm tra drift và khôi phục khi phụ thuộc bảo mật gặp sự cố.
- [ ] Chỉ số về lỗi, độ trễ, quyền dư, chi phí thay đổi và bằng chứng audit được theo dõi sau triển khai.
- [ ] Rủi ro còn lại và điểm phụ thuộc chung được ghi nhận để người có thẩm quyền quyết định.

**Kết luận:** Economy of mechanism không yêu cầu hệ thống bảo mật phải “càng ít thành phần càng tốt”. Nguyên tắc yêu cầu **cơ chế đủ đơn giản để giải thích, đánh giá, kiểm thử và vận hành**, trong khi các điều kiện bảo vệ cần thiết vẫn được thực thi ở đúng ranh giới tin cậy. Khi loại bỏ đường thừa, chính sách mâu thuẫn và đặc quyền dư, đội phát triển có thể giảm bề mặt tấn công mà vẫn giữ phòng vệ chiều sâu và khả năng phục hồi trước lỗi hoặc sự cố.
