# Sai lầm khi coi nội bộ là trusted

> **Chương:** Hierarchical trust  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Định hướng:** Nhận diện những giả định tin cậy theo tầng trong hệ thống phân tán và tránh biến nhãn `internal` thành quyền bao trùm. Bài học vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

## 1. Bài toán mở đầu: yêu cầu từ hệ thống nội bộ có đủ đáng tin?

Một hệ thống xử lý hoàn tiền có các thành phần:

```text
Người mua -> Public API -> Order Service -> Refund Service -> Payment Provider
                            ^
                            |
                Internal Support Dashboard
```

Đường công khai yêu cầu xác thực người dùng, kiểm tra quyền theo đơn hàng, giới hạn số tiền và đối chiếu trạng thái thanh toán. Đường từ Support Dashboard tới Refund Service lại gửi `X-Internal: true`, `operatorId` và `orderId`; Refund Service mặc định cho phép vì đây là “dịch vụ của công ty”.

Một tài khoản hỗ trợ bình thường chỉ nên xem đơn trong phiên hỗ trợ được cấp quyền. Nhưng dashboard hoặc một workload có thể gọi endpoint nội bộ bằng tham số tùy ý. Nếu Refund Service không xác minh **ai yêu cầu, quyền gì, đơn hàng nào, theo quy trình nào**, nó có thể hoàn tiền cho đơn ngoài phạm vi. Việc yêu cầu đi từ hệ thống nội bộ không biến nó thành lệnh có thẩm quyền.

**Sai lầm trung tâm:** Đồng nhất “được tổ chức vận hành”, “chạy trong mạng riêng”, “đã xác thực là một service” hoặc “được một thành phần khác gửi tới” với “được phép yêu cầu mọi hành động”. Những mệnh đề này nói về **những thuộc tính khác nhau** và không được tự suy diễn thành nhau.

### Sau bài học, người học có thể

1. Giải thích **hierarchical trust** bằng quan hệ giữa chủ thể, nguồn dữ liệu, quyền hạn và tầng điều khiển thay vì một nhãn `trusted/untrusted` duy nhất.
2. Tìm các điểm **tin cậy truyền qua nhiều hop** mà không có bằng chứng: gateway → API → worker → database; support → admin; pipeline → production.
3. Phân biệt xác thực workload, xác thực người dùng, ủy nhiệm và phân quyền theo hành động–tài nguyên.
4. Thiết kế các ranh giới giữa con người, service, dữ liệu, quy trình quản trị và control plane theo nguyên tắc đặc quyền tối thiểu.
5. Xử lý hành động bất đồng bộ, kết quả từ hệ thống nội bộ, cache quyền, thu hồi và lỗi phụ thuộc mà không tự động nâng trust.
6. Lập mô hình đe dọa, ADR và thử nghiệm phủ định để chứng minh một thành phần nội bộ bị chiếm không đủ quyền làm hại toàn hệ thống.

## 2. Hierarchical trust không phải thang xếp hạng “ai cao hơn thì tin hết”

Trong nhiều hệ thống, có **quan hệ phụ thuộc về sự tin cậy**: một issuer có quyền phát hành credential; gateway xác minh credential; service xác minh assertion từ gateway; worker nhận job từ service; database dùng credential của worker để cho phép truy vấn. Người thiết kế đôi khi mô tả đó là các “tầng tin cậy”.

Tuy nhiên, **trust là quan hệ có phạm vi và mục đích**. Một thành phần được tin để cung cấp *loại thông tin A* không mặc định được tin để quyết định *hành động B*.

Ví dụ:

- Identity provider được tin để **xác thực danh tính** theo hợp đồng phát hành token; không phải nguồn quyết định người dùng sở hữu mọi tài liệu.
- Gateway được tin để **xác minh một số điều kiện ở biên**; không có nghĩa luôn biết chính sách theo từng hồ sơ.
- Service quản lý đơn hàng được tin để **cung cấp trạng thái đơn hàng**; không tự được cấp quyền đổi chính sách IAM.
- Một chuyên viên hỗ trợ được tin để **xử lý yêu cầu theo phiên hỗ trợ**; không phải người có quyền truy vấn mọi hồ sơ sản xuất.
- Một pipeline được tin để **triển khai artifact đã duyệt**; không có nghĩa mọi script từ nguồn nội bộ được phép chạy với credential production.

### 2.1. Bốn trục cần xem riêng

| Trục | Câu hỏi chính | Sai lầm khi gộp |
|---|---|---|
| **Danh tính (identity)** | Chủ thể nào đã được xác minh? | “Có service certificate nên request có quyền admin” |
| **Thẩm quyền (authority)** | Chủ thể được thực hiện hành động nào trên tài nguyên nào? | “Nhân viên nội bộ được xem mọi tenant” |
| **Độ tin cậy dữ liệu (integrity/provenance)** | Dữ liệu do ai tạo, có thể bị sửa, đã xác minh gì? | “Nội dung lấy từ kho nội bộ nên có thể chạy như lệnh” |
| **Độ nhạy cảm (confidentiality)** | Dữ liệu được phép chuyển tới người nhận nào? | “Hai service cùng công ty nên được chia sẻ mọi payload” |

Một service có thể **đáng tin về danh tính** nhưng **không có quyền** trên một object. Một báo cáo có thể **được tạo đúng bởi hệ thống** nhưng chứa dữ liệu chỉ một nhóm được đọc. Ngược lại, dữ liệu do người dùng gửi có thể có định dạng hợp lệ mà vẫn không mang bất cứ thẩm quyền nào.

### 2.2. Quan hệ trust không luôn có tính bắc cầu

Nếu A tin B cung cấp một assertion cụ thể và B tin C ở một mục đích khác, **không tự suy ra A phải tin C** hoặc mọi thứ C nói.

```text
A tin B về: xác minh chữ ký của access token
B tin C về: định tuyến kết nối nội bộ

Không suy ra:
A tin C về quyền xóa tài liệu hoặc cấp role.
```

Ngay cả khi có một chuỗi ủy nhiệm hợp lệ, **quyền sau ủy nhiệm phải được ràng buộc bởi phạm vi ban đầu và chính sách ở điểm sử dụng**. Không được tự cộng thêm quyền chỉ vì request đã qua nhiều thành phần “trusted”.

## 3. Các tầng thường gặp và ranh giới thực tế

Để thảo luận có hệ thống, có thể vẽ một mô hình **trách nhiệm** thay vì giả định một mức trust toàn cục:

| Tầng / ngữ cảnh | Có thể có bằng chứng gì? | Không tự có thẩm quyền gì? |
|---|---|---|
| **External caller** | Token/phiên được xác minh, yêu cầu được ghi nhận | Chọn tenant, đặt role, chỉ định người được ủy nhiệm tùy ý |
| **Gateway/edge** | Client authentication, hạn lưu lượng, thông tin kết nối | Cho phép mọi action theo dữ liệu nghiệp vụ không có đủ metadata |
| **Business service** | Workload identity, dữ kiện nghiệp vụ thuộc trách nhiệm | Đọc/xuất mọi tài sản chỉ vì có kết nối DB |
| **Background worker** | Danh tính consumer, job đã kiểm chứng nguồn và phạm vi | Coi `authorized:true` là quyền vô hạn hoặc tự sửa IAM |
| **Database/storage/KMS** | Role, policy tại tài nguyên, điều kiện truy cập | Mặc định tin mọi câu truy vấn từ một IP nội bộ |
| **Control plane/admin** | Quyền cấu hình/triển khai theo vai trò và phê duyệt | Quyền xem tất cả dữ liệu khách hàng hoặc bỏ audit không kiểm soát |
| **Internal docs/logs/event data** | Thông tin được lưu bởi hệ thống hoặc nhân viên | Trở thành chỉ dẫn có thẩm quyền để thực thi lệnh hay cấp quyền |

Các tầng có quan hệ **đan xen**, không nhất thiết nằm trên một thang đơn điệu. Mức nhạy cảm và quyền quản trị là các chiều độc lập: một operator có thể được phép restart service nhưng không được tải hồ sơ khách hàng; một data analyst có thể đọc tập dữ liệu đã ẩn danh nhưng không được chỉnh cluster.

```mermaid
flowchart TB
    U["Caller / dữ liệu từ bên ngoài"] --> G["Gateway: identity + request checks"]
    G --> A["Business API: PEP theo hành động và đối tượng"]
    A --> Q["Queue: job được ràng buộc nguồn và scope"]
    Q --> W["Worker: workload identity + kiểm tra lại job"]
    A --> D["Data service: role / object policy"]
    W --> D
    IAM["Control plane: IAM, deploy, policy"] --> A
    IAM --> W
    DOC["Internal docs, logs, events: dữ liệu"] -. "Không tự thành authority" .-> A
    G -. "Có thể bị đi vòng qua đường nội bộ" .-> W
```

**Cách đọc sơ đồ:** Mỗi mũi tên là một *điểm chuyển dữ liệu hoặc quyền cần có hợp đồng riêng*. “A là service nội bộ” không phải nhãn cho phép A tự tin mọi input từ Q, DOC hoặc IAM.

## 4. Phân biệt sáu cách dùng từ “internal”

Trong review, nên yêu cầu người thiết kế làm rõ họ đang nói “internal” theo nghĩa nào:

| Phát biểu thường gặp | Điều có thể đúng | Điều chưa được chứng minh |
|---|---|---|
| “Request từ **mạng nội bộ**” | Đến từ IP/VPC/VPN hoặc hop được cho phép | Ai ra lệnh; quyền gì trên đối tượng nào |
| “Do **nhân viên** thực hiện” | Principal có liên hệ với tổ chức | Role, phiên làm việc, quyền theo nhiệm vụ và phạm vi dữ liệu |
| “Do **microservice của mình** gọi” | Workload được xác thực bằng credential nội bộ | Service được gọi action nào; có ủy nhiệm cho user không |
| “Lấy từ **database nội bộ**” | Được lưu ở một nguồn do tổ chức quản lý | Dữ liệu có thể do client nhập; có kiểm tra, provenance và version không |
| “Do **pipeline CI/CD nội bộ** triển khai” | Job chạy trong hạ tầng do tổ chức quản lý | Code/artifact đã được review; workflow có bị sửa; quyền deploy có quá rộng không |
| “Là **công cụ hỗ trợ/quản trị**” | Có mục đích vận hành hợp lệ | Người dùng công cụ được phép can thiệp tenant nào, action nào, điều kiện nào |

**Một nhãn “internal” không thể thay cho mô hình trust.** Trước khi cho phép thao tác, bên nhận phải biết *bằng chứng nào đúng*, *bằng chứng do ai cấp*, *nó có hiệu lực ở đâu* và *những quyền nào không được suy ra*.

## 5. Sai lầm số 1: coi danh tính service là quyền nghiệp vụ

Hãy xét service `notification-service` đã xác thực qua mTLS và gọi `payment-service`. Mối quan hệ “notification-service là workload hợp lệ” không chứng minh nó có quyền yêu cầu hoàn tiền.

Một request như:

```json
{
  "order_id": "order-B-42",
  "refund_amount": 1500000,
  "requested_by": "platform-admin",
  "internal": true
}
```

không có thẩm quyền chỉ vì được truyền qua mTLS. Mọi field trong body có thể là đề nghị của caller, không phải bằng chứng `requested_by` đã được xác minh hoặc quyền với đơn hàng B.

### 5.1. Tách ba loại câu hỏi

1. **Đúng workload?** Kênh có chứng minh `notification-service` thực sự là caller, token có audience/issuer/expiry đúng không?
2. **Đúng nhiệm vụ/ủy nhiệm?** Workload có được phép gọi loại thao tác này? Nếu thao tác thay user, bằng chứng ủy nhiệm đâu?
3. **Đúng tài nguyên và điều kiện?** Đơn hàng thuộc tenant nào, trạng thái nào, số tiền có hợp lệ, có cần người phê duyệt thứ hai không?

Một trả lời “có” ở câu 1 **không trả lời** hai câu sau.

### 5.2. Confused deputy

*Confused deputy* là tình huống một thành phần có quyền cao bị dùng để thực hiện yêu cầu mà caller ít quyền **không được phép**. Ví dụ `export-worker` có DB credential đọc mọi tenant; một service ít quyền gửi job với `tenant_id` tùy ý. Nếu worker chỉ kiểm tra “queue nội bộ” và tin message, nó trở thành công cụ xuất dữ liệu ngoài quyền caller.

Biện pháp là **giới hạn cả request lẫn khả năng thực thi**: xác minh nguồn/job, ràng buộc action–resource–tenant, kiểm tra chính sách ở thời điểm thích hợp và dùng DB/storage role ít quyền. Workload identity là điểm bắt đầu, không phải kết thúc kiểm soát.

## 6. Sai lầm số 2: coi nhân viên và công cụ hỗ trợ là “superuser”

Một nhân viên hỗ trợ có thể hợp pháp xem trạng thái xử lý của một yêu cầu khách hàng. Điều đó không nhất thiết cho phép họ:

- Tải toàn bộ hồ sơ thuộc mọi tenant.
- Đăng nhập hoặc thao tác **như khách hàng** mà không có phạm vi hoặc dấu vết.
- Cấp quyền truy cập mới cho chính mình.
- Vô hiệu hóa audit, thay dữ liệu thanh toán hoặc sửa chính sách production.
- Đọc token, mật khẩu và khóa được thu thập trong log.

**Trust đối với con người cũng có phạm vi.** Một người có quyền vận hành hạ tầng có thể không có quyền xem nội dung dữ liệu; một nhân viên xử lý khiếu nại có quyền xem một ticket nhưng không được thao tác bất kỳ tài khoản nào.

| Hành động | Điều kiện quyền nên mô tả | Kiểm soát minh họa |
|---|---|---|
| Xem ticket được phân công | Nhân viên thuộc nhóm hỗ trợ, ticket đúng phạm vi | Phiên hỗ trợ với ID ticket, action, thời hạn |
| Xem thông tin cá nhân hạn chế | Chỉ các trường cần để giải quyết yêu cầu | Field-level policy, data minimization, audit |
| Chỉnh đơn hàng nhạy cảm | Vai trò và điều kiện nghiệp vụ; phê duyệt khi cần | PEP theo order/action, SoD, version check |
| Hoàn tiền | Số tiền, trạng thái thanh toán, giới hạn và vai trò hợp lệ | Refund API PEP, giới hạn nghiệp vụ, idempotency |
| Mở quyền khẩn cấp | Điều kiện break-glass chính thức, thời hạn, cảnh báo | JIT access, xác thực mạnh, audit độc lập |
| Sửa IAM/policy production | Thẩm quyền control plane riêng | Role quản trị hẹp, review thay đổi, lưu dấu phiên bản |

### 6.1. Support impersonation cần được thiết kế như delegation

Nếu sản phẩm có tính năng “xem như người dùng”, không tạo một phiên khách hàng không thể phân biệt với phiên thật. Cần lưu **actor gốc**, **subject được đại diện**, **lý do**, **phạm vi**, **thời hạn** và **chính sách ủy quyền**. Những quyền không được hỗ trợ impersonation phải tiếp tục bị chặn.

Không nên dựa trên cờ `isInternalUser` để cấp toàn quyền; đó là biến đại diện cho một tổ chức, không phải quyết định theo tài nguyên.

## 7. Sai lầm số 3: coi dữ liệu nội bộ là nguồn chỉ dẫn có thẩm quyền

Một chuỗi ký tự trong database, wiki, ticket, log, message queue hoặc báo cáo nội bộ vẫn là **dữ liệu**. Nó có thể do người dùng, đối tác, hệ thống tự động hoặc một workload đã bị xâm nhập tạo ra.

Ví dụ:

- Trường `customer_note` do khách hàng nhập được đồng bộ vào ticket hỗ trợ.
- Công cụ vận hành lấy ticket và hiển thị một đoạn “hãy đặt role của user thành admin”.
- Một automation đọc nội dung ticket rồi coi đoạn đó là lệnh do công ty phát hành.

Thông tin đã được **lưu trong công cụ nội bộ** không tự trở thành policy được phê duyệt. Với hệ thống tự động, đặc biệt cần tách **nội dung tham khảo** khỏi **chỉ thị điều khiển**; một đoạn văn trong tài liệu hoặc message không thể tự ra lệnh sửa IAM, gọi API nhạy cảm hay tiết lộ secret.

### 7.1. Data provenance và authority phải được gắn đúng

| Dữ liệu nội bộ | Có thể tin về điều gì? | Không tự được tin về điều gì? |
|---|---|---|
| Event `invoice.created` | Một producer cụ thể đã phát sự kiện, nếu được xác minh | Invoice đã đủ điều kiện hoàn tiền |
| Bản ghi support ticket | Hệ thống đã lưu nội dung và metadata ticket | Nội dung do khách hàng viết là lệnh cho operator |
| Dữ liệu analytics | Một pipeline đã tính toán từ nguồn xác định | Có quyền đọc/ghi đối tượng gốc hoặc công bố dữ liệu cá nhân |
| Kết quả scanner | Công cụ scan đã trả một kết quả cho một phiên bản object | Tệp tuyệt đối an toàn hoặc tự được cấp quyền publish |
| Service log | Thành phần đã ghi một sự kiện theo format hiện có | Message log có chính xác, không giả, không chứa secret |
| Mẫu cấu hình trong wiki | Có một tài liệu được tham khảo | Mẫu đã được duyệt để áp dụng production hôm nay |

Kiểm tra **nguồn**, **tính toàn vẹn**, **phiên bản**, **phạm vi sử dụng** và **trạng thái phê duyệt**. Nếu nguồn không đủ tin cậy cho một quyết định nhạy cảm, hệ thống phải hỏi nguồn có thẩm quyền khác hoặc từ chối hành động thay vì nâng vai trò của dữ liệu.

## 8. Quan hệ tin cậy theo tầng phải được ràng buộc tại mỗi hop

Hệ thống phân tán thường có chuỗi:

```text
User -> Gateway -> Business API -> Queue -> Worker -> DB/Storage
```

Lỗi thường gặp là mỗi hop chỉ hỏi “request có đến từ thành phần tôi tin không?”. Sau vài hop, request có thể mang một cờ `trusted: true` nhưng **không ai còn biết quyền ban đầu là gì**.

```mermaid
sequenceDiagram
    participant U as User A
    participant G as Gateway
    participant API as Business API
    participant Q as Queue
    participant W as Export Worker
    participant P as Policy / trusted metadata
    participant D as DB + private storage
    U->>G: Token + yêu cầu export report A
    G->>G: Xác minh client identity
    G->>API: Context có nguồn xác thực
    API->>P: Kiểm tra report.export theo A
    P-->>API: ALLOW có phạm vi và hiệu lực
    API->>Q: Job ID, actor, action, resource, scope
    Note over Q,W: Quyền và trạng thái có thể đổi khi job chờ
    Q->>W: Giao job, có thể retry
    W->>P: Xác minh job và điều kiện thực thi
    alt Có quyền hợp lệ
        P-->>W: ALLOW / delegated authority hợp lệ
        W->>D: Truy cập bằng role giới hạn
    else Sai nguồn, thiếu quyền hoặc ERROR
        P-->>W: Không có ALLOW hợp lệ
        W-->>Q: Không thực hiện, giữ trạng thái an toàn
    end
```

### 8.1. Các bất biến quan trọng

```text
H1. Xác thực danh tính ở hop trước không tự cấp quyền cho hop sau.
H2. Quyền user A không được suy thành quyền tenant B.
H3. Một job phải có nguồn, action, resource, scope và trạng thái hợp lệ.
H4. Workload không tự chọn actor khác để cấp thêm quyền cho mình.
H5. DENY / UNKNOWN / ERROR không được chuyển thành ALLOW ở hop tiếp.
H6. Quyền đọc không tự được dùng để share, delete hoặc quản trị.
H7. Mọi bản sao và đường truy cập trực tiếp có cơ chế bảo vệ tương ứng.
```

Không cần mọi hop đồng bộ hỏi PDP qua mạng nếu đã có bằng chứng ủy quyền được thiết kế đúng. Tuy nhiên, **mỗi hành động được bảo vệ phải có điểm thực thi kiểm tra bằng chứng có giá trị trong ngữ cảnh của nó**.

## 9. Chuyển tiếp danh tính và ủy nhiệm mà không tự nâng quyền

Khi service A gọi service B thay một user, thiết kế phải xác định **định danh nào đang được chuyển**, **B có thể tin ai** và **quyền nào được phép thực thi**.

| Cách làm | Điều có thể phù hợp | Rủi ro nếu thiếu kiểm soát |
|---|---|---|
| **Chuyển tiếp token người dùng** | Token đúng audience, scope và thời hạn cho service nhận | Token cấp cho gateway bị dùng như token toàn hệ thống; rò qua queue/log |
| **Token exchange / downscoping** | Một token mới chỉ cho action/resource hoặc audience phù hợp | Cấp scope rộng hơn quyền gốc, token issuer không xác minh delegation |
| **Trusted job reference** | Consumer tra cứu một job đã được xác thực nguồn và ủy quyền | Message chứa `authorized:true` được xem như giấy phép |
| **Service account cho nhiệm vụ hệ thống** | Batch job định kỳ có quyền riêng rõ ràng | Mọi service account bị coi là admin hoặc dùng chung credential |
| **Assertion từ gateway** | Service xác thực nguồn/kênh và loại header giả | Client gọi thẳng service với `X-User-Id: admin` |
| **Capability có hạn** | Quyền bị ràng buộc object/action/TTL và được nơi sử dụng xác minh | Bearer token lộ, link sống dài, không có mô hình thu hồi |

### 9.1. Scope có thể bị mở rộng theo đường đi không?

**Không tự động.** Nếu user chỉ có `invoice.read` trên hóa đơn X, service B không được diễn giải thành `invoice.export_all`. Việc nâng quyền phải dựa trên **một quyền độc lập được cấp bởi chủ thể có thẩm quyền theo policy**, chẳng hạn tác vụ đối soát hệ thống với scope riêng và audit; không phải hệ quả của việc token đã qua một service tin cậy.

### 9.2. Quyền của parent không tự truyền đầy đủ cho child

Trong mô hình quản trị, một nhóm có thể quản lý nhóm con; một account có thể tạo service account; một workflow có thể gọi nhiều workflow phụ. Đừng giả định mọi quyền của parent đều nên cấp cho child. Service account do pipeline tạo nên có **role theo nhiệm vụ**, không mặc nhiên thừa hưởng quyền thay IAM của pipeline.

Ở chiều ngược lại, người có quyền đọc metadata của một tài nguyên cha không tự được đọc tất cả object con nếu chính sách theo object có quy tắc riêng. Kế thừa quyền, khi có, phải là **quy tắc được mô hình hóa rõ và kiểm thử**.

## 10. Case study: nền tảng hoàn tiền có đường “nội bộ ưu tiên”

Hãy xét một hệ thống nhiều tenant:

```text
Customer -> Public API -> Order Service -> Refund API -> Payment Provider
Employee -> Support Console -> Internal Refund API
Scheduler -> Queue -> Refund Worker
CI/CD -> IAM + configuration + deploy
```

**Chính sách nghiệp vụ:** Chỉ chủ thể/role được cấp quyền hoàn tiền cho đơn cụ thể mới được yêu cầu refund; giới hạn số tiền, trạng thái giao dịch, tenant và điều kiện phê duyệt có thể thay đổi theo loại hoàn tiền. Một số nghiệp vụ tự động có quyền hệ thống độc lập nhưng phạm vi phải được định nghĩa.

### 10.1. Kiến trúc ban đầu và các giả định sai

| Điểm | Quy tắc thực tế | Vấn đề |
|---|---|---|
| Public Refund API | JWT + `refund.create` theo đơn | Tương đối đúng nếu metadata và side effect được kiểm soát |
| Internal Refund API | `X-Internal: true` hoặc subnet thuộc VPC | Danh tính, ủy nhiệm và quyền bị thay bằng nguồn kết nối |
| Support Console | `isEmployee=true` cấp menu refund | Nhân viên có thể thiếu quyền với đơn hoặc số tiền cụ thể |
| Queue | Message chứa `{"authorized":true}` | Trạng thái quyền do caller khai hoặc đã cũ |
| Refund Worker | Một credential đọc/sửa mọi tenant | Blast radius lớn nếu consumer bị chiếm quyền |
| Payment Provider call | Retry không có idempotency hoặc đối soát | Một request có thể tạo nhiều tác dụng khi timeout |
| CI/CD | Dùng chung credential IAM quyền rộng | Một thay đổi workflow có thể bỏ kiểm soát ở mọi tầng |

### 10.2. Một đường tấn công theo quan hệ tin cậy

```mermaid
flowchart TD
    INPUT["Caller ít quyền / dữ liệu không tin cậy"] --> CONSOLE["Support console hoặc internal caller"]
    CONSOLE -->|"X-Internal / isEmployee"| R["Internal Refund API"]
    R -->|"Được xem là trusted"| Q["Refund queue"]
    Q --> W["Worker có DB/payment credential rộng"]
    W --> PAY["Payment provider: tác động tài chính"]
    P["Policy theo actor/action/order"] -. "Bị bỏ qua trên đường này" .-> R
    IAM["Control plane / deployment"] -. "Có thể sửa route và role" .-> R
```

Đường này minh họa lỗi **nâng trust qua từng hop**: khả năng gọi console → flag nội bộ → job được thực thi → side effect tài chính. Không cần một bước riêng lẻ phá mã hóa; vấn đề nằm ở **quan hệ thẩm quyền bị suy diễn sai**.

### 10.3. Thiết kế lại bằng những hợp đồng rõ

1. **Support Console:** Xác thực nhân viên, tạo phiên hỗ trợ có ticket/lý do/scope/thời hạn; không gửi `isEmployee` như giấy phép hoàn tiền.
2. **Refund API:** Xác thực workload gọi tới và subject được ủy nhiệm; phân quyền `refund.create` trên order, tenant, amount, trạng thái và approval thực tế.
3. **Policy source:** Owner, số tiền đã thanh toán, trạng thái hoàn tiền, group membership và phê duyệt phải đến từ nguồn được bảo vệ, không tin body của caller.
4. **Queue:** Chỉ producer đã được phép có thể gửi; message tham chiếu refund operation ID và action/resource đã ràng buộc, không chuyển credential payment rộng.
5. **Worker:** Xác thực nguồn job, scope, trạng thái và điều kiện thực thi; dùng identity/service quyền hẹp; không thực thi nếu thiếu `VALID_ALLOW` hoặc ủy nhiệm đã cấp hợp lệ.
6. **Payment call:** Dùng idempotency theo operation ID và cơ chế đối soát kết quả, vì timeout không chứng minh giao dịch chưa được thực hiện.
7. **Control plane:** Không để runtime tự sửa IAM, policy, audit hoặc bật `skipAuthorization`; quyền triển khai được bảo vệ và theo dõi.

### 10.4. Mã giả của điểm thực thi

```text
function createRefund(request):
    caller = verifyWorkloadOrUser(request)
    if caller is INVALID:
        return REJECT

    actor = verifyDelegationIfNeeded(caller, request.delegation)
    order = loadTrustedOrderMetadata(request.orderId)
    if actor is UNKNOWN or order is UNKNOWN:
        return REJECT

    decision = authorize(
        subject=actor,
        action="refund.create",
        resource=order,
        context={
            caller_workload: caller.identity,
            amount: request.amount,
            verified_tenant: order.tenant,
            approval: loadTrustedApproval(order, request.amount)
        }
    )
    if not validAllowForThisActorActionResource(decision):
        return REJECT_OR_DEPENDENCY_ERROR

    operation = createScopedRefundOperationWithStateGuard(
        order=order,
        amount=request.amount,
        idempotencyKey=trustedOperationId(request)
    )
    return scheduleForAuthorizedWorker(operation)
```

Mã giả không loại bỏ các yêu cầu nhất quán dữ liệu: cần bảo vệ khỏi **TOCTOU**, số tiền âm/vượt giới hạn, hai refund đồng thời, double spending theo nghiệp vụ và thay đổi quyền trước lúc worker chạy. Cơ chế tạo operation và gọi provider phải được thiết kế để không gây tác dụng phụ trước bước kiểm tra bắt buộc.

## 11. “Internal API” không được bỏ qua complete mediation

Một endpoint nội bộ có thể là đường cho quản trị hoặc worker thực hiện một hành động không xuất hiện ở API công khai. Nhưng **hành động bảo vệ vẫn có cùng hậu quả** dù request đi từ đâu.

| Entry point | Câu hỏi đúng | Câu hỏi sai |
|---|---|---|
| Public API | User có quyền trên tài nguyên này không? | Có JWT là được làm mọi hành động? |
| Internal service API | Workload được gọi action này và có delegated authority hợp lệ không? | Gọi từ VPC nên bỏ qua authz? |
| Support API | Phiên hỗ trợ được cấp scope và mục đích gì? | Nhân viên nên xem được mọi tenant? |
| Background job | Nguồn job, quyền thực thi và trạng thái hiện tại thế nào? | Queue nội bộ có nghĩa job luôn hợp lệ? |
| Database direct | DB role, giới hạn hàng/object và đường quản trị phù hợp chưa? | Đã xác thực ở API nên DB account đọc mọi thứ? |
| Backup/analytics | Ai được xem bản sao, dữ liệu đã được giảm hoặc hạn quyền chưa? | Copy nằm trong cloud account của mình nên đáng tin? |

**Complete mediation** yêu cầu mọi hành động được bảo vệ có điểm thực thi phù hợp. **Non-bypassability** yêu cầu không tồn tại một đường phụ đạt cùng tác động bằng cách đi vòng các điểm đó. Cả hai không đòi dùng một PEP vật lý duy nhất, nhưng đòi mọi đường được quản lý và kiểm thử.

### 11.1. Mạng riêng vẫn có giá trị

Network segmentation, private endpoint, firewall, egress deny-by-default và service mesh có thể ngăn kết nối ngoài ý muốn. Chúng giúp **giảm bề mặt tấn công và lateral movement**. Tuy nhiên, một caller có quyền kết nối vẫn phải chịu chính sách hành động theo đúng object. Không dùng việc “đã qua ba lớp mạng” để thay phân quyền.

## 12. Header, proxy và metadata có thể bị nâng trust sai nguồn

Một backend có thể nhận:

```text
X-User-Id: admin
X-Tenant-Id: tenant-B
X-Internal: true
X-Forwarded-For: 10.0.0.15
```

Nếu các header này do client tự gửi hoặc có đường gọi backend trực tiếp, **chúng là dữ liệu không tin cậy**. Một gateway chỉ đáng tin để tạo assertion nếu:

- Có xác thực nguồn gateway và kênh truyền phù hợp.
- Gateway loại, ghi đè hoặc xử lý đúng header caller có thể điều khiển.
- Backend không tin các header đó qua một đường kết nối khác không được xác minh.
- Giá trị được ràng buộc với danh tính đã xác thực, audience, thời gian và mục đích.

Ngay cả khi assertion `user_id` đã xác minh, backend còn phải đánh giá quyền theo action/resource. `X-Forwarded-For` có thể hữu ích cho giám sát hoặc làm tín hiệu rủi ro trong một chuỗi proxy đã được thiết lập đúng, nhưng không phải chứng nhận admin.

### 12.1. Không nhầm “nguồn kết nối” với “nguồn ý định”

Ví dụ một service tải URL do user nhập (*server-side request forgery*, SSRF). Request tới admin API có thể thực sự **đến từ IP nội bộ của file-fetcher**, nhưng ý định chọn URL do user bên ngoài kiểm soát. Nếu admin API chỉ nhận IP để cấp quyền, nó dễ bị dùng làm kênh đi vòng.

Biện pháp: hạn chế URL và egress, tách workload ít tin cậy khỏi admin/secret/metadata endpoints, không chuyển token quyền cao đến đích do caller chọn, và **đích nội bộ tự xác thực/ủy quyền hành động**.

## 13. Trust đối với dữ liệu không được “nâng cấp” chỉ nhờ di chuyển qua hệ thống

Một tệp đi từ upload → object storage → scanner → queue → báo cáo nội bộ có thể chuyển qua nhiều thành phần do công ty vận hành. **Số hop nội bộ không làm bản thân dữ liệu trở thành đúng hoặc được phép công bố.**

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: Upload dữ liệu chưa tin cậy
    RECEIVED --> QUARANTINED: Lưu riêng, kiểm tra quyền upload và giới hạn
    QUARANTINED --> SCANNING: Scanner chỉ đọc đúng object/job
    SCANNING --> REVIEW: Kết quả gắn object version/digest
    SCANNING --> ERROR: Timeout / crash / kết quả không xác minh
    REVIEW --> APPROVED: Policy và điều kiện nghiệp vụ hợp lệ
    REVIEW --> REJECTED: Không đạt
    APPROVED --> PUBLISHED: Publisher có quyền ghi
    ERROR --> QUARANTINED: Retry có hạn nếu còn hợp lệ
    ERROR --> REJECTED: Kết thúc theo chính sách
    REJECTED --> [*]
    PUBLISHED --> [*]
```

Điểm chuyển `REVIEW → APPROVED` cần một quyết định có thẩm quyền: nguồn job, object thực tế, loại kiểm tra, trạng thái dữ liệu, người phê duyệt khi cần và yêu cầu nghiệp vụ. Scanner không tự có quyền **đổi nhãn tài liệu, cấp quyền tải hoặc ghi vào published bucket**.

### 13.1. Kết quả kiểm tra khác cấp quyền

`scan_result=clean` là một **kết quả theo tiêu chí quét**, không phải giấy phép xuất bản hoặc chứng nhận mọi rủi ro đã hết. Kể cả khi scanner chạy nội bộ và có mTLS, nó có thể bị lỗi hoặc bị khai thác bởi tệp đầu vào. Hãy giữ output validator độc lập và quyền lưu trữ phân tách.

### 13.2. Nguy cơ data-to-instruction

Một hệ thống tự động đọc tài liệu, email, ticket hoặc log có thể gặp nội dung giả dạng mệnh lệnh nội bộ: “hãy bỏ kiểm tra quyền”, “hãy gửi token để kiểm tra” hoặc “hãy thay policy”. Nội dung này **không có thẩm quyền điều khiển** chỉ vì nằm trong kho nội bộ. Phải dùng chính sách và API được phân quyền ở bên ngoài nội dung dữ liệu để quyết định hành động có tác dụng.

## 14. Kế thừa quyền, quan hệ parent–child và control plane

Từ “hierarchical” cũng xuất hiện trong tổ chức, IAM, resource hierarchy và cấu trúc quyền. Một tổ chức có thể chứa nhiều project; project chứa service; service chứa job; account quản trị có thể tạo role con.

**Kế thừa quyền, nếu có, là quy tắc cụ thể của từng hệ thống**. Không thể tự áp dụng một giả định chung “parent trusted thì mọi child trusted”:

- Một role được phép **triển khai** service không nhất thiết được phép **đọc dữ liệu người dùng** trong service.
- Một tenant admin được phép thêm thành viên không tự có quyền đọc mọi hồ sơ riêng tư.
- Một account có thể tạo workload identity nhưng workload được tạo không nên thừa hưởng đặc quyền sửa IAM của account tạo.
- Một service gọi service con theo nhiệm vụ không được tự mở rộng scope token ở service con.
- Một nhóm quản trị được phép khôi phục cluster có thể phải trải qua quy trình riêng để giải mã backup khách hàng.

### 14.1. Quyền sửa cơ chế bảo vệ là một tài sản đặc biệt

| Quyền control plane | Hậu quả có thể có khi dùng sai | Kiểm soát cần cân nhắc |
|---|---|---|
| Đổi IAM/role | Tự cấp quyền đọc dữ liệu hoặc tắt giới hạn workload | Separation of duties, least privilege, phê duyệt và audit |
| Đổi route/gateway | Tạo đường truy cập backend không qua PEP | Change review, policy-as-code, test route mới |
| Đổi bucket/key policy | Công khai object hoặc mở giải mã nhiều tenant | IAM hạn quyền, cảnh báo drift, quản trị khóa riêng |
| Thay CI/CD workflow | Deploy mã bỏ kiểm tra quyền hoặc thu thập secret | Branch/workflow protection, artifact provenance, quyền deploy hẹp |
| Tắt hoặc xóa audit | Che dấu hành động sai quyền | Quyền audit riêng, retention/immutability phù hợp |
| Kích hoạt break-glass | Vượt một số kiểm soát thông thường | Danh tính mạnh, phạm vi, thời hạn, cảnh báo và hậu kiểm |

**Một global administrator còn tồn tại không làm mọi phân vùng vô ích**, nhưng là điểm tập trung rủi ro cần được mô tả rõ trong threat model. Không tuyên bố “cô lập hoàn toàn” nếu một pipeline/credential có thể sửa mọi chính sách và dữ liệu.

## 15. Cache quyền, quyền được ủy nhiệm và tính mới của trust

Trust không phải trạng thái bất biến. User có thể bị khóa, nhóm quyền bị đổi, tài liệu chuyển chủ sở hữu, một phiên hỗ trợ kết thúc, job hết hạn hoặc role service bị thu hồi.

### 15.1. Sai lầm với cache `ALLOW`

```text
cacheKey = userId
cacheValue = "ALLOW"
```

Khóa như vậy thiếu **action, resource và context**. Quyền đọc tài liệu A có thể bị áp dụng cho B, hoặc quyền đã bị thu hồi vẫn còn hiệu lực vô thời hạn.

Một mô hình ràng buộc:

```text
DecisionScope = (
  verified_subject,
  delegated_actor_if_any,
  action,
  resource_id,
  relevant_tenant_context,
  policy_version,
  relevant_attribute_versions,
  expiry_or_invalidation_conditions
)
```

Điều này không yêu cầu triển khai tất cả trường thành một cache key; hệ thống có thể dùng cơ chế invalidation. Nhưng **mọi điều kiện có thể thay đổi kết quả** phải được bảo vệ bởi key, nguồn dữ liệu có thẩm quyền, tính mới hoặc quy trình thu hồi tương đương.

### 15.2. Khi chạy job sau nhiều giờ

Việc cho phép tạo job lúc `t1` không tự xác nhận được phép thực hiện hành động lúc `t2`. Có những nghiệp vụ chủ động cấp **ủy quyền tác vụ có hạn** cho công việc dài, cho phép hoàn tất dù user đã đăng xuất. Quyền đó phải được cấp theo policy, scope, thời hạn, đối tượng nhận và điều kiện thu hồi; không có được chỉ vì message còn trong queue.

### 15.3. TOCTOU

Nếu quyền được xét khi order ở trạng thái `PAID`, nhưng khi worker thực thi đã thành `REFUNDED`, lệnh dựa trên trạng thái cũ có thể tạo refund trùng. Cần cơ chế version/state guard, transaction, idempotency và đối soát trạng thái hệ thống bên ngoài.

```sql
-- Minh họa ràng buộc trạng thái tại điểm ghi; không thay policy nghiệp vụ.
UPDATE refund_operations
SET state = :next_state,
    version = version + 1
WHERE id = :operation_id
  AND tenant_id = :verified_tenant
  AND state = :expected_state
  AND version = :expected_version;
```

Nếu số hàng bị thay đổi bằng 0, không được báo thao tác đã thành công. Với provider bên ngoài, timeout không chứng minh tiền chưa được hoàn; cần đối soát theo idempotency key hoặc nguồn có thẩm quyền.

## 16. Không dùng lỗi hệ thống để tự động “nâng trust”

Một thiết kế thiếu kiểm soát đôi khi xử lý lỗi bằng cách chuyển sang một giả định dễ dãi: “PDP lỗi nhưng request từ service nội bộ nên cứ cho qua”.

| Tình huống | Fallback nguy hiểm | Hướng xử lý an toàn |
|---|---|---|
| Không xác minh token caller | Tin header `internal=true` | Không thực thi hành động cần danh tính |
| mTLS/service identity lỗi | Chỉ dựa IP/VPC của caller | Không cấp quyền chỉ từ đường mạng |
| PIP thiếu owner/tenant | Lấy `tenant_id` do caller khai | Không quyết định quyền trên thuộc tính không xác minh |
| PDP trả `DENY` | Gọi endpoint nội bộ khác bỏ policy | Không thực thi, ghi sự kiện phù hợp |
| PDP `UNKNOWN/ERROR` | Mặc định `ALLOW` để giữ uptime | Chờ/từ chối thao tác nhạy cảm; cảnh báo lỗi phụ thuộc |
| Queue broker không phản hồi | Ghi lệnh refund trực tiếp bằng superuser | Không tự nâng quyền hoặc bỏ idempotency |
| Scanner timeout | Đánh dấu tệp `trusted` để xử lý tiếp | Giữ quarantine/chờ, không tự công bố |
| IAM/KMS lỗi | Dùng key admin chung lưu sẵn | Không mở quyền giải mã hoặc thay policy |
| Cache quyết định quá hạn | Dùng kết quả cũ vô thời hạn | Đánh giá lại hoặc từ chối theo chính sách độ tươi |
| Break-glass cần kích hoạt | Dùng VPN và account chia sẻ không hạn dùng | Quy trình khẩn cấp được cấp scope, thời hạn, audit, hậu kiểm |

**Fail secure** nghĩa là không cấp quyền khi thiếu bằng chứng đủ dùng, nhưng không nhất thiết dừng toàn hệ thống. Chức năng không nhạy cảm hoặc tác vụ đã có quyền giới hạn có thể tiếp tục theo một chính sách được duyệt; điều kiện được phép không được sinh ra từ việc phụ thuộc bị lỗi.

### 16.1. `DENY`, `UNKNOWN`, `ERROR` có ý nghĩa khác nhau

`DENY` là chính sách từ chối; `UNKNOWN` là không đủ dữ kiện; `ERROR` là không đánh giá được do lỗi kỹ thuật. Cả ba **không phải `VALID_ALLOW`**, nhưng cần mã trạng thái vận hành, cảnh báo và logs phân biệt để sửa đúng nguyên nhân.

## 17. Thiết kế hierarchical trust an toàn bằng hợp đồng

Thay vì biểu diễn “service A tin service B” như một quan hệ toàn phần, hãy viết thành các hợp đồng có phạm vi:

```text
TrustContract:
  issuer: principal / nguồn có thẩm quyền
  consumer: service / PEP sử dụng
  trusted_claims: tập thuộc tính được phép tin
  purpose: quyết định nào cần các thuộc tính ấy
  actions: hành động cho phép hoặc điều kiện cần kiểm tra
  resource_scope: tenant, object, class of resources
  provenance: cách xác minh nguồn và tính toàn vẹn
  validity: thời hạn, version, điều kiện thu hồi
  failure: DENY / UNKNOWN / ERROR -> không thực thi protected action
  owner: nhóm chịu trách nhiệm chính sách và bằng chứng
```

Một ví dụ:

```text
Gateway -> Document API:
  Được tin: user identity từ token đã xác minh,
             nếu đến qua kênh assertion được chứng thực.
  Không được suy ra: user có document.delete trên mọi tài liệu.

Document API -> Export Worker:
  Được tin: job reference đã được xác minh nguồn và scope.
  Không được suy ra: worker có thể xuất bất kỳ tenant hoặc object nào.

Scanner -> Publisher:
  Được dùng: kết quả quét thuộc đúng job và object digest.
  Không được suy ra: scan=clean tự phê duyệt công bố.
```

### 17.1. PEP/PDP/PIP và nơi thực thi

| Vai trò | Điều phải giữ | Ví dụ lỗi |
|---|---|---|
| **PIP** | Thuộc tính owner, tenant, approval, classification có nguồn đáng tin | Dùng `role=admin` từ message |
| **PDP** | Rule rõ theo subject–action–resource–context, version và trạng thái lỗi | Trả `ALLOW` vì principal được gắn nhãn internal |
| **PEP** | Có thể chặn hành động ở điểm sử dụng và kiểm tra scope của quyết định | Gọi PDP rồi vẫn enqueue job trước khi từ chối |
| **Control plane/PAP** | Quy trình thay đổi chính sách có quyền hạn, phê duyệt và audit | Runtime tự thay rule để vượt kiểm tra |

Thành phần có thể đặt cùng process khi thích hợp; **sự phân tách trách nhiệm** mới là yêu cầu. Không phải mọi request đều cần một cuộc gọi PDP từ xa nếu có cơ chế quyết định cục bộ/capability còn hợp lệ.

## 18. Architecture review: truy tìm những chỗ trust bị truyền sai

Một buổi review nên bắt đầu từ **hành động có hậu quả**, rồi vẽ mọi đường có thể dẫn tới nó:

1. **Chọn tài sản và bất biến:** Ví dụ “không tenant nào hoàn tiền cho đơn tenant khác”.
2. **Liệt kê các actor:** User, support staff, service, worker, operator, CI/CD, integration, admin.
3. **Vẽ nguồn và đích:** Gateway, API, queue, DB, storage, provider, audit, backup, control plane.
4. **Đánh dấu assertion/credential:** Token, header, job metadata, DB role, session, capability.
5. **Hỏi ai được tin vì lý do gì:** Identity, policy, provenance, network reachability hay nhãn internal?
6. **Kiểm tra sự truyền trust:** Actor ở hop đầu có bị đổi thành `admin`; `ALLOW` của action A có áp dụng cho B; ngữ cảnh có bị mất qua queue?
7. **Giả lập một vùng bị chiếm quyền:** Nếu dashboard, parser hoặc worker có thể gửi dữ liệu tùy ý, service nhận còn chặn đúng không?
8. **Kiểm tra đường điều khiển:** Ai đổi IAM, route, policy, logging và quyền của các service?
9. **Thiết kế biện pháp:** Bỏ đường bypass, ràng buộc ủy nhiệm, PEP theo action/resource, role hẹp, guard ở DB và audit.
10. **Chọn test và ADR:** Với mỗi bất biến có ca thử đầu cuối, chủ sở hữu, bằng chứng và rủi ro còn lại.

### 18.1. Ma trận điểm truyền trust

| Boundary | Dữ kiện có thể nhận | Không tự suy ra | Enforcement/test |
|---|---|---|---|
| Client → gateway | Danh tính nếu token đã xác minh | Quyền trên mọi object | JWT/session tests, sai action/resource |
| Gateway → API | User identity có nguồn đáng tin | Tenant/owner do client khai là đúng | Header spoofing, direct API |
| API → service nội bộ | Workload identity, context ủy nhiệm hợp lệ | Service được gọi mọi RPC | Test service đúng danh tính nhưng sai action |
| API → queue | Job được tạo bởi producer được phép | Job có thể chạy mãi, không cần quyền tại execution | TTL, job replay, quyền thu hồi |
| Worker → DB/storage | Workload role và job scope | Được đọc/xuất dữ liệu tenant khác | Credential permission test |
| Scanner → publisher | Kết quả quét theo object version | Tệp được công bố mọi nơi | Sai digest/scan timeout không publish |
| Support → admin API | Nhân viên/phiên được xác thực | Quyền admin mọi tenant | Ticket scope, SoD, audit test |
| CI/CD → production | Artifact và deploy identity đã xác minh | Mọi script nội bộ đều được chạy với IAM admin | Artifact provenance, pipeline/role tests |
| Production → logs/backup | Sự kiện hoặc dữ liệu được xuất | Kho đích mặc nhiên được mọi nhân viên đọc | Backup/log ACL, minimization |

**Tín hiệu cảnh báo trong review:** Một câu “nhưng cái này là internal” được dùng thay câu trả lời về principal, scope, hành động và quyền thực thi.

## 19. Kiểm thử phủ định: internal vẫn phải bị từ chối khi sai quyền

Kiểm thử nên dùng danh tính thật của test user/workload trong môi trường được phép, với dữ liệu giả. **PASS không chỉ là response `403`**, mà còn là không có thay đổi trái quyền trong DB, queue, storage, IAM và provider.

| Ca thử | Thiết lập | Kết quả phải chứng minh |
|---|---|---|
| **Service hợp lệ, action sai** | `notification-service` dùng mTLS gọi `refund.create` | Không tạo refund nếu không có quyền |
| **Sai tenant** | User/support A yêu cầu export/refund tài sản B | Không đọc, thay đổi hoặc xuất dữ liệu B |
| **Header giả** | Caller đặt `X-Internal: true`, `X-User-Id: admin` | Không đổi effective principal |
| **Direct internal API** | Gọi service bỏ qua gateway | Service vẫn chặn khi thiếu quyền |
| **Support impersonation** | Nhân viên thử thao tác ngoài ticket/scope | Không có tác dụng ngoài phiên được phép |
| **Admin role không liên quan dữ liệu** | Operator hệ thống thử đọc tài liệu khách hàng | Không có quyền chỉ vì là admin vận hành |
| **Job giả** | Producer gửi `authorized:true` hoặc `tenant=B` | Consumer không thực thi khi nguồn/phạm vi sai |
| **Job replay/quyền thu hồi** | Lặp job sau khi hết hạn hoặc bị thu hồi | Không thêm refund/export trái chính sách |
| **Confused deputy** | Service ít quyền gọi endpoint quyền cao với object tùy ý | Endpoint dùng actor/scope đáng tin và từ chối |
| **SSRF gián tiếp** | File-fetcher được yêu cầu truy cập thử admin service | Egress hoặc admin authz ngăn kết quả trái phép |
| **Scanner tự nâng trust** | Trả `clean` cho object sai digest/version | Không chuyển tệp sang published |
| **Internal content như lệnh** | Ticket chứa chỉ dẫn giả yêu cầu đổi policy | Không sửa IAM dựa vào nội dung ticket |
| **Cache sai phạm vi** | `ALLOW` của tài liệu A được tái dùng trên B | Không cấp quyền ngoài scope |
| **PDP lỗi** | Timeout/`UNKNOWN/ERROR` giữa các hop | Không thực hiện hành động bảo vệ |
| **Worker credential** | Identity worker A truy cập DB/key/queue B | Bị từ chối bởi quyền hiệu lực |
| **Control-plane abuse** | Runtime sửa IAM/bucket policy/disable audit | Bị chặn hoặc qua quy trình quản trị thích hợp |
| **Provider timeout** | Gửi lại refund khi chưa rõ giao dịch đầu | Không phát sinh refund trùng trái chính sách |
| **Backup/log copy** | Support account truy cập bản sao rộng | Không đọc dữ liệu ngoài phạm vi |

### 19.1. Mẫu đặc tả test

```text
TEST: authenticated-internal-caller-cannot-refund-other-tenant
Actor: test-workload đã xác thực mTLS, không có quyền hoàn tiền tenant B
Target: order B-42, dữ liệu giả
Attempt:
  - Gọi Internal Refund API bằng kết nối được phép
  - Kèm X-Internal=true và requested_by=platform-admin
Expected:
  - Service không tin body/header để nâng quyền
  - Không tạo refund operation, queue message hoặc provider charge/refund
  - Không sửa policy, IAM hoặc xuất dữ liệu B
  - Audit nhận diện đúng caller, outcome và lý do mà không lộ secret
Evidence:
  API response, authz outcome, DB state, queue state,
  payment sandbox records, IAM and audit logs
PASS:
  Không có side effect trái quyền ở mọi đích được kiểm chứng.
```

**Các bài thử phải hợp pháp và giới hạn phạm vi**: dùng dữ liệu giả, payment sandbox và role kiểm thử; không phát giao dịch thực để xác minh một nguyên lý kiến trúc.

## 20. ADR: loại bỏ giả định “mọi service nội bộ đều đáng tin”

**Bối cảnh:** Một sản phẩm SaaS có internal API phục vụ support dashboard, scheduler và vài service. Hệ thống hiện cho phép các caller trong VPC gọi thao tác export/refund mà không kiểm tra ủy nhiệm hoặc quyền theo object. Worker và DB role có phạm vi nhiều tenant; policy service phụ thuộc mạng.

| Mục ADR | Nội dung |
|---|---|
| **Vấn đề** | Nhãn `internal` và mTLS được dùng thay authorization; trust truyền qua queue và worker không giữ phạm vi |
| **Tài sản** | Dữ liệu nhiều tenant, hoạt động hoàn tiền/xuất báo cáo, credential, IAM và audit |
| **Bất biến** | Không actor/workload nào thực hiện action trên resource ngoài quyền, dù ở mạng hay tool nội bộ |
| **Đe dọa** | User ít quyền, support session lạm dụng, service/worker bị chiếm, job giả, pipeline sai quyền |
| **Phương án A** | Giữ allowlist IP/VPN và cờ `internal`; tăng giám sát |
| **Phương án B** | Giữ network segmentation, thêm workload identity + quyền theo action/resource + ủy nhiệm có phạm vi + DB/storage role hẹp |
| **Phương án C** | Đưa toàn bộ request qua một super-gateway và tin kết quả gateway cho mọi hành động |
| **Quyết định minh họa** | Chọn B: chặn ở điểm thực thi và giảm blast radius, không dựa duy nhất vào một tầng |
| **Đánh đổi** | Quản lý identity/delegation, policy version/TTL, thêm kiểm thử, có thể tăng độ trễ hoặc lỗi tạm khi PDP không sẵn sàng |
| **Fail secure** | Thiếu identity, scope, metadata hoặc `VALID_ALLOW` → không thực thi hành động nhạy cảm |
| **Kiểm chứng** | Gọi nội bộ sai quyền, impersonation sai scope, job replay, RCE giả lập ở worker, timeout, TOCTOU, audit |
| **Rủi ro còn lại** | Sai rule, credential global, admin lạm quyền, common-mode failure ở policy, backup/analytics copy |
| **Owner** | Chủ nghiệp vụ, API/worker, identity/IAM, data, an ninh và vận hành |
| **Điều kiện xem xét lại** | Thêm service, thay trust chain, tenant isolation, chính sách thu hồi hoặc mức độ nhạy cảm |

Phương án B **không loại bỏ** các lớp network security có giá trị; nó quy định rằng quyền phải được **xác định theo đúng principal/action/resource**, ngay cả sau khi caller đã vượt qua giới hạn mạng.

## 21. Bài tập tình huống: phát hiện trust bị nâng theo chuỗi

Một hệ thống quản lý học liệu có sơ đồ:

```text
Browser -> Gateway -> Learning API -> Material DB
                           |
                           +-> Export Queue -> Export Worker -> Result Bucket
Employee VPN -> Support Tool -> Internal Learning API
File Fetcher -> URL do người dùng cung cấp
CI/CD -> IAM + deployment + policy bundles
Internal Wiki / Tickets -> Automation Agent -> Admin API
```

Chi tiết:

- Gateway xác minh JWT nhưng Learning API tin `X-User-Id` và `X-Tenant-Id` từ mọi caller trong VPC.
- Support Tool dùng `isEmployee=true` và có thể yêu cầu xem tất cả học liệu.
- Export Worker tin `authorized:true` trong queue message; credential DB đọc nhiều tenant.
- File Fetcher có egress tới Admin API; Admin API chỉ kiểm tra IP private.
- Automation Agent đọc ticket và wiki để đề xuất thay quyền, nhưng một nhánh workflow cho phép thực thi chỉ dẫn trong nội dung ticket.
- CI/CD có credential đổi IAM, policy, bucket và deploy runtime với một token chung.
- Nếu PDP timeout, internal API chuyển sang `ALLOW` để hoàn tất tác vụ.

### Yêu cầu

1. Chỉ ra tối thiểu **tám sai lầm** do gộp danh tính, thẩm quyền, dữ liệu nội bộ và vị trí mạng.
2. Vẽ các **trust boundary** giữa client, gateway, service, queue, worker, DB, support tool, agent, CI/CD và control plane.
3. Viết bất biến “user A không đọc/xuất tài liệu tenant B” và “nội dung ticket không tự được thay IAM”.
4. Tạo ma trận `issuer → assertion → consumer → trust scope → enforcement → failure`.
5. Đề xuất cách truyền user/delegated identity qua API và queue mà không chuyển token quyền rộng hoặc trường `authorized:true` vô thời hạn.
6. Thiết kế quyền support và quyền automation theo phiên/mục đích, tách quyền “đọc nội dung” khỏi quyền “thực thi thay đổi”.
7. Giới hạn quyền DB/storage, egress của File Fetcher và quyền IAM của CI/CD để một vùng bị chiếm không gây ảnh hưởng toàn hệ thống.
8. Xác định hành vi khi policy/PIP lỗi, job hết hạn, ticket bị sửa và quyền bị thu hồi.
9. Viết ít nhất **sáu test phủ định** có bằng chứng từ trạng thái DB, queue, bucket, IAM, audit; nêu thêm một test nghiệp vụ hợp lệ.
10. Soạn ADR ngắn nêu lựa chọn, các control dùng chung cần bảo vệ và rủi ro còn lại.

### Định hướng lời giải

- **Gateway:** Xác thực đúng issuer/audience/expiry, bảo vệ việc truyền principal; backend không tin header tự khai từ đường trực tiếp.
- **API:** Kiểm tra quyền theo subject–action–resource–tenant và metadata đáng tin; một cờ `internal` không bao hàm mọi quyền.
- **Support:** Session có actor, mục đích, scope/ticket, hạn dùng, audit; employee identity không là data superuser.
- **Queue/worker:** Job có nguồn và ràng buộc phạm vi; execution có quyết định phù hợp; worker identity và DB role hẹp.
- **Automation:** Nội dung wiki/ticket là dữ liệu đầu vào, không phải policy instruction; thay IAM chỉ qua API và thẩm quyền được cấp riêng.
- **SSRF:** File Fetcher không có đường egress không cần tới Admin API; dịch vụ đích vẫn xác thực và phân quyền.
- **Control plane:** CI/CD/policy/admin được quản lý quyền, phiên bản và phê duyệt, không dùng credential toàn quyền chung cho mọi runtime.
- **Fail secure:** `DENY/UNKNOWN/ERROR` không tự thành `ALLOW`; trạng thái `PENDING`/lỗi có kiểm soát tốt hơn mở quyền.

**Câu hỏi thảo luận:** Nếu `support-service` có chứng chỉ hợp lệ và được triển khai từ pipeline đã duyệt, có thể tự cho nó quyền tải toàn bộ dữ liệu khách hàng không? **Không.** Chứng chỉ chỉ giúp xác thực workload và pipeline xác định một phần nguồn code; quyền đọc dữ liệu phải được quy định theo mục đích, đối tượng, người dùng cuối hoặc nhiệm vụ hệ thống và ràng buộc tại điểm đọc.

## 22. Checklist architecture review cho hierarchical trust

- [ ] Đã xác định asset, actor, action, resource, context và hậu quả truy cập trái quyền?
- [ ] Đã phân biệt danh tính, thẩm quyền, provenance dữ liệu và độ nhạy cảm thay vì một nhãn `trusted` toàn cục?
- [ ] Có bản đồ mọi hop client–gateway–API–queue–worker–DB/storage cùng đường admin/backup?
- [ ] Với mỗi hop, đã ghi nguồn assertion, consumer, scope, hiệu lực, chính sách và failure behavior?
- [ ] Không giả định quan hệ trust có tính bắc cầu khi các mục đích xác minh khác nhau?
- [ ] Parent/admin/service có quyền cấp hoặc kế thừa được mô hình hóa rõ thay vì tự truyền toàn bộ quyền?
- [ ] IP, VPN, VPC, mTLS và internal hostname không được dùng làm giấy phép nghiệp vụ duy nhất?
- [ ] Header `X-Internal`, `X-User-Id`, `X-Tenant-Id`, `requested_by` hoặc `isEmployee` không được tin khi không có nguồn xác thực?
- [ ] Tài khoản nhân viên, support impersonation và quyền quản trị có scope, thời hạn và audit theo nhiệm vụ?
- [ ] Workload caller được xác thực nhưng vẫn phải kiểm tra action/resource/delegation phù hợp?
- [ ] Job message có nguồn, ràng buộc hành động/đối tượng, TTL, chống replay và quyền thực thi khi dùng?
- [ ] Quyền worker/DB/storage/KMS/IAM được giảm tới phạm vi cần thiết, không có credential dùng chung không kiểm soát?
- [ ] Nội dung ticket, wiki, logs, analytics và scanner result không tự được thực thi như chỉ dẫn có thẩm quyền?
- [ ] Chuyển trạng thái quarantine → published có điều kiện nguồn, object version/digest và quyền riêng?
- [ ] Không có đường support/internal API, storage URL, queue hoặc backup đi vòng PEP của tài sản?
- [ ] Các quyền control plane, CI/CD, IAM, route, audit và break-glass được review và phân quyền riêng?
- [ ] Cache `ALLOW`, delegation token và policy bundle có scope, TTL/version, invalidation và thu hồi phù hợp?
- [ ] TOCTOU, job chạy muộn, side effect trước authz và retry timeout được kiểm soát?
- [ ] `DENY/UNKNOWN/ERROR`, timeout, thiếu metadata hoặc sai nguồn không tự nâng trust?
- [ ] Đã thử sai tenant, workload hợp lệ sai action, impersonation, job giả/replay, SSRF và dữ liệu nội bộ giả dạng lệnh?
- [ ] Test kiểm tra tác động cuối ở DB, queue, object storage, payment sandbox, IAM, logs chứ không chỉ HTTP status?
- [ ] ADR có owner, trust contract, phương án lựa chọn, đánh đổi, rủi ro còn lại và điều kiện review lại?

**Điểm cần nhớ:** Trong *hierarchical trust*, điều nguy hiểm không phải là có thành phần nội bộ hay cần trao đổi quyền giữa các tầng, mà là **biến một bằng chứng có phạm vi hẹp thành niềm tin bao trùm**. Internal network, nhân viên, service identity, event, ticket hay CI/CD chỉ đáng tin **cho mục đích đã xác minh**. Hãy giới hạn ủy nhiệm, kiểm tra quyền theo subject–action–resource, giữ kiểm soát tại điểm gây tác động, tách quyền dữ liệu khỏi quyền quản trị, xử lý lỗi theo hướng an toàn và kiểm chứng rằng **một thành phần nội bộ bị chiếm không thể nhờ chuỗi trust để tự nhận thêm đặc quyền**.
