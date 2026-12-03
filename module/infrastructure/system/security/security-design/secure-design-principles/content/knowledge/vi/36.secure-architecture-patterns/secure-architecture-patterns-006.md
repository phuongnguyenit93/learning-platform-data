# Brokered capability

> **Chương:** Secure architecture patterns  
> **Chủ đề:** Brokered capability (cấp phát năng lực có kiểm soát qua broker)  
> **Bối cảnh:** Security Design — Secure Design Principles. Áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống; phân định ranh giới tin cậy, giảm bề mặt tấn công và kiểm tra quyết định kiến trúc trước triển khai.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **capability**, **capability broker**, **brokered capability** và vai trò của chúng trong kiến trúc bảo mật.
2. Phân biệt capability-based authorization với quyền môi trường (ambient authority), RBAC/ABAC, API key rộng quyền và access token thường gặp.
3. Thiết kế ranh giới tin cậy để client hoặc service không tự ý lấy quyền, mà phải nhận một khả năng được broker cấp cho đúng mục đích.
4. Giới hạn capability theo **đối tượng, hành động, tenant, bên sử dụng, đối tượng nhận, thời hạn, số lần dùng và ngữ cảnh** khi chính sách yêu cầu.
5. Phân tích nguy cơ confused deputy, lộ bearer token, replay, giả mạo broker, mở rộng quyền và quyền tồn tại sau khi người dùng bị thu hồi.
6. So sánh capability dạng token ngẫu nhiên có trạng thái, token ký có thể xác minh và mô hình broker trung gian cho mọi lần sử dụng.
7. Xây dựng hợp đồng API, luồng cấp phát/sử dụng/thu hồi, cơ chế audit và xử lý lỗi fail secure.
8. Thực hiện threat modeling, kiểm thử negative cases và review kiến trúc trước khi triển khai.

## 1. Brokered capability là gì?

**Capability** là một tham chiếu hoặc chứng từ quyền cho phép bên nắm giữ thực hiện một nhóm thao tác xác định trên một tài nguyên cụ thể, theo các ràng buộc đã định. Một capability hữu ích về bảo mật cần **khó hoặc không thể giả mạo theo cơ chế thiết kế**, có phạm vi quyền rõ và được hệ thống kiểm tra tại điểm sử dụng.

**Brokered capability** là mẫu kiến trúc trong đó một **broker** có thẩm quyền thay mặt hệ thống đánh giá yêu cầu và **cấp phát, chuyển giao hoặc thực thi một capability bị giới hạn**. Thành phần yêu cầu quyền không được cấp sẵn quyền rộng tới mọi tài nguyên; nó nhận quyền chỉ khi có nhu cầu hợp lệ và trong phạm vi được cấp.

Ví dụ: một ứng dụng cho người dùng tải báo cáo từ object storage. Thay vì đưa khóa truy cập bucket có quyền đọc tất cả báo cáo xuống trình duyệt, backend xác minh tài khoản, tenant và quyền trên báo cáo; sau đó một broker tạo đường tải chỉ có thể đọc **một object**, trong **một khoảng thời gian ngắn**. Trình duyệt dùng khả năng tạm thời này để tải nội dung.

~~~text
Không dùng brokered capability:
  Browser -> nhận secret storage có quyền đọc cả bucket
  Browser -> tự chọn bất kỳ object key nào

Dùng brokered capability:
  Browser -> Report API: yêu cầu tải report R7
  Report API -> Broker: kiểm tra actor + tenant + R7 + action=read
  Broker -> Browser: grant ngắn hạn cho object cụ thể
  Browser -> Storage/Redemption endpoint: sử dụng grant theo scope
~~~

**Cốt lõi:** broker giúp chuyển từ “service này có quyền mạnh luôn luôn” sang “một hành động cụ thể chỉ được thực hiện qua khả năng được cấp có kiểm soát”.

### 1.1. Phân biệt "được cấp quyền" và "an toàn tuyệt đối"

Brokered capability giảm quyền được trao và giới hạn thiệt hại khi bị lạm dụng, nhưng không đảm bảo mọi thứ an toàn:

- Broker có thể sai hoặc bị chiếm quyền.
- Token dạng bearer có thể bị đánh cắp và dùng trong hạn.
- Đường truy cập có thể bị cache, log, gửi qua referrer hoặc chia sẻ.
- Tài nguyên đã được đọc và tải xuống thì không thể tự động thu hồi bản sao.
- Một quyền nhỏ nếu được dùng nhiều lần có thể vẫn gây hại lớn.

Vì vậy cần bảo vệ **cả nơi cấp phát và nơi thực thi**, đo lường, kiểm tra điều kiện thu hồi và giới hạn quyền bổ sung.

## 2. Nền tảng: capability là quyền gắn với tài nguyên

Trong mô hình capability, quyền truy cập được biểu diễn bởi một đối tượng, handle hoặc token có khả năng được **trình ra** để thực hiện thao tác. Capability có thể là:

- Một tham chiếu đối tượng không thể tự ý chế tạo trong một runtime object-capability.
- Một opaque token ngẫu nhiên mà server tra trong cơ sở dữ liệu.
- Một chứng từ ký số với claims về action, resource, audience và expiry.
- Một đường dẫn URL được ký, áp dụng cho thao tác có phạm vi cụ thể.
- Một file descriptor hoặc handle do hệ điều hành/broker cung cấp cho một process bị sandbox.

### 2.1. Ba thành phần của một capability

| Thành phần | Nội dung | Câu hỏi |
|---|---|---|
| **Đối tượng** | Tài nguyên hoặc dịch vụ đích. | Đọc file nào, báo cáo nào, object key nào? |
| **Quyền** | Tập thao tác có thể thực hiện. | Read, append, write, delete hay sign? |
| **Bằng chứng/năng lực gọi** | Handle, reference, token hoặc ràng buộc mật mã. | Điểm sử dụng làm sao biết quyền không bị giả mạo? |

Trong thực tế cần thêm ràng buộc như tenant, thời hạn, audience, người giữ, policy version hoặc số lần sử dụng. Không phải mọi capability đều cần mọi ràng buộc; chọn theo threat model.

### 2.2. Capability không chỉ là một tên tài nguyên

Một object ID như report_id=R7 **không tự động là capability**. Nếu API cho phép bất cứ ai biết R7 là đọc được báo cáo, API có thể đã vô tình biến ID thành một bí mật truy cập. Thiết kế capability hợp lệ phải nói rõ:

- ID có thể đoán được không?
- Có bằng chứng cấp quyền tách khỏi ID không?
- Có kiểm tra quyền trên tài nguyên, tenant và hành động không?
- Nếu ID bị lộ, hậu quả có vượt điều được phép không?

Một GUID hoặc UUID khó đoán không phải biện pháp thay thế authorization trong mô hình truy cập thông thường.

## 3. Broker là gì và kiểm soát ở đâu?

**Capability broker** là thành phần trung gian có trách nhiệm lựa chọn hoặc kiểm tra quyền rồi cấp capability. Nó có thể:

1. Xác minh principal và yêu cầu nghiệp vụ.
2. Kiểm tra quyền gốc (authority) của người yêu cầu.
3. Quyết định resource/action/scope tối thiểu cần cấp.
4. Phát một capability không thể tự ý sửa hoặc giả mạo.
5. Truy vết việc phát, giới hạn và thu hồi khi mô hình hỗ trợ.
6. Hỗ trợ consumer sử dụng quyền mà không phải nhận credential quản trị dài hạn.

### 3.1. Hai kiểu broker phổ biến

**Issuance broker:** broker chỉ cấp grant, còn consumer xuất trình grant trực tiếp cho resource server. Ví dụ token quyền đọc một object trong thời gian ngắn.

**Mediating broker:** broker giữ quyền mạnh và thực hiện hành động thay consumer sau khi kiểm tra từng request. Ví dụ một sandbox chỉ được mở một file qua file-access broker, không được truy cập filesystem tùy ý.

| Thuộc tính | Issuance broker | Mediating broker |
|---|---|---|
| Điểm kiểm soát cấp quyền | Lúc phát capability. | Lúc consumer yêu cầu và khi broker thực thi. |
| Đường truy cập dữ liệu | Consumer có thể tới resource server trực tiếp. | Consumer thông qua broker. |
| Thu hồi tức thời | Tùy dạng token và trạng thái verifier. | Có thể kiểm tra chính sách ở mỗi lần sử dụng, nếu broker được thiết kế như vậy. |
| Độ phụ thuộc availability | Broker có thể không cần online khi token còn hiệu lực. | Broker thường phải sẵn sàng cho mọi thao tác. |
| Rủi ro chính | Token bị lộ, phạm vi/TTL sai, revoke chậm. | Broker thành điểm đặc quyền và nút thắt hiệu năng. |

Không nên gộp hai mô hình thành một lời hứa về “quyền luôn có thể thu hồi ngay”. Revocation phụ thuộc kiến trúc thực tế.

## 4. Vì sao mẫu này phù hợp secure architecture patterns?

Các nguyên tắc secure design thường đặt ra yêu cầu:

- **Least privilege:** chỉ cấp khả năng cần thiết cho một nhiệm vụ.
- **Secure defaults:** không có capability hợp lệ thì không được truy cập.
- **Fail secure:** không thể xác minh thì từ chối hoặc hoãn, không mở quyền mặc định.
- **Defense in depth:** cả broker và resource server có kiểm soát phù hợp.
- **Complete mediation:** không có đường trực tiếp bỏ qua kiểm tra.
- **Minimize attack surface:** bỏ credential rộng quyền khỏi client hoặc plugin không tin cậy.
- **Separation of duties:** phân tách người yêu cầu, nơi phê duyệt, nơi cấp và nơi thực thi khi cần.

Brokered capability giúp hiện thực các nguyên tắc đó bằng **cấp phát quyền có kiểm soát**, nhưng chỉ khi đường dùng capability và các đường truy cập khác được quản lý nhất quán.

### 4.1. Một quyền mạnh chỉ xuất hiện ở đâu?

Trong kiến trúc tốt, credential có quyền truy cập rộng chỉ nằm tại miền rất hạn chế như broker hoặc service có thẩm quyền. Consumer nhận một quyền hẹp hơn.

Ví dụ:

| Thành phần | Quyền nên có | Quyền không cần mặc định |
|---|---|---|
| Browser | Đọc đúng object trong grant ngắn hạn. | Đọc tất cả bucket, liệt kê object của tenant khác. |
| Report API | Xác thực user, tra report, yêu cầu phát grant. | Phát grant cho mọi resource mà không kiểm tra policy. |
| Broker | Kiểm tra/cấp grant theo policy, dùng signing key được bảo vệ. | Thay role người dùng ngoài mục đích hoặc truy cập data không liên quan. |
| Storage/resource server | Xác minh grant rồi trả đúng object. | Tin object key do client đổi hoặc chấp nhận mọi grant đã hết hạn. |
| Notification service | Gửi thông báo kết quả. | Giữ storage admin credential hoặc ký grant tùy ý. |

## 5. Từ ambient authority đến quyền cấp theo nhu cầu

**Ambient authority** là quyền có sẵn trong môi trường chạy mà code có thể sử dụng mà không cần nhận ủy quyền cụ thể cho từng hành động. Ví dụ một process có cloud credential đọc mọi object hoặc một plugin chạy trong ứng dụng có quyền đọc toàn bộ filesystem của user.

Khi process nhận input từ nguồn ít tin cậy, ambient authority tạo nguy cơ **confused deputy**: một bên có quyền thấp dẫn dắt service có quyền cao thực hiện việc trái phép.

### 5.1. Ví dụ confused deputy

Một service tạo bản xem trước tài liệu có quyền đọc toàn bộ kho dữ liệu. Client gửi tên object bất kỳ và service đọc bằng quyền của mình.

~~~text
Attacker -> Preview API:
  object_key = tenant-B/private/report.pdf

Preview API:
  có quyền storage.read(all)
  tin object_key từ request
  trả dữ liệu cho attacker
~~~

Service đóng vai deputy, dùng quyền mạnh của chính mình theo tham số do người gọi điều khiển. Đổi object_key sang một chuỗi ngẫu nhiên không giải quyết lỗi cốt lõi.

### 5.2. Sửa bằng brokered capability

- API xác định user principal từ nguồn xác thực.
- API tra resource R7 trong đúng tenant.
- Policy kiểm tra user được phép preview R7.
- Broker phát capability action=read_preview, resource=R7, tenant=T9, audience=preview-service, thời hạn ngắn.
- Preview service chỉ chấp nhận capability hợp lệ và đối chiếu object thực.
- Service không nhận arbitrary object path như bằng chứng đủ để đọc.

Broker **không tự ngăn confused deputy** nếu nó cho caller xin capability tới mọi object, hoặc nếu preview service vẫn có một endpoint khác sử dụng credential rộng.

## 6. Thiết kế ranh giới tin cậy

~~~mermaid
flowchart LR
    C["Client / plugin ít tin cậy"] --> A["Ứng dụng/API"]
    A --> I["Identity verifier"]
    A --> P["Policy engine"]
    A --> B["Capability broker"]
    B --> K[("KMS hoặc grant store")]
    B --> C
    C --> R["Resource server"]
    R --> K
    R --> D[("Object / dữ liệu")]
    B --> AUD[("Issuance audit")]
    R --> USE[("Redemption audit")]
~~~

Sơ đồ minh họa kiểu issuance broker. Grant từ broker tới client có thể đi qua ứng dụng/API hoặc một kênh trả kết quả có kiểm soát. Không phải đường nào cũng cần gọi trực tiếp KMS ở mỗi lần sử dụng; đó là một lựa chọn theo cách xác minh capability.

### 6.1. Ranh giới và điều kiện tin cậy

| Ranh giới | Dữ kiện đáng nghi | Kiểm soát |
|---|---|---|
| Client → API | user_id, tenant_id, resource_id, action do client gửi. | Authentication, validate, authorization theo resource thực. |
| API → Broker | Yêu cầu tạo grant từ một service. | Workload identity, quyền được phép mint, scope, policy binding. |
| Broker → Grant store/KMS | Secret, signing key, mapping grants. | Least privilege, bảo vệ khóa, transaction, audit và rotation. |
| Client → Resource server | Token/grant, HTTP method, path, headers. | Token verification, scope/audience/action/expiry, resource binding. |
| Resource server → Data store | Object key/path, dữ liệu cần trả. | Storage IAM, tenant isolation, không cho path traversal. |
| Các service → Audit | Actor, decision, grant_id, outcome. | Chống sửa/xóa tùy tiện, lọc token và thông tin nhạy cảm. |

Điều quan trọng là ranh giới **cấp** và ranh giới **dùng** không nhất thiết trùng nhau. Chỉ kiểm tra quyền ở lúc phát grant có thể không đủ nếu resource hoặc chính sách thay đổi trước lúc sử dụng.

## 7. Xác định phạm vi quyền (capability scope)

Một capability hẹp thường cần xác định nhiều chiều:

~~~text
Capability =
  issuer,
  audience,
  subject hoặc holder binding (nếu có),
  tenant,
  resource,
  action,
  constraints,
  issued_at,
  not_before,
  expires_at,
  grant_id hoặc nonce,
  policy/version context (khi cần)
~~~

Không phải mọi trường bắt buộc xuất hiện trực tiếp trong token. Với token opaque, nhiều thông tin có thể lưu phía server. Bất kể cách biểu diễn nào, resource server phải hiểu và thực thi chúng.

### 7.1. Phạm vi quyền tối thiểu

| Chiều | Quyền quá rộng | Quyền được thu hẹp |
|---|---|---|
| Resource | bucket tất cả báo cáo | đúng report R7 / object O9 |
| Action | read, write, delete | read/download |
| Tenant | mọi tổ chức | tenant T9 |
| Recipient | mọi service | audience=download-service |
| Time | không hết hạn | một khoảng ngắn theo threat model |
| Usage | sử dụng vô hạn | một lần hoặc quota nếu có cơ chế thực thi |
| Data scope | toàn file/DB | phần dữ liệu cần thiết, nếu hạ tầng cho phép |
| Delegation | tự ủy quyền tiếp không giới hạn | cấm hoặc chỉ được thu hẹp |
| Environment | mọi môi trường | production resource cụ thể |

Cần hiểu rằng **TTL ngắn không tự sửa scope rộng**. Một token cho phép đọc toàn bộ bucket trong 60 giây có thể đủ để tải lượng lớn dữ liệu.

### 7.2. Không nhầm scope với metadata mô tả

Một claim như purpose=report-export có ích để định danh mục đích nhưng chỉ có giá trị bảo vệ khi validator **thực thi policy dựa trên nó**. Nếu resource server bỏ qua claim, nó chỉ là dữ liệu.

Tương tự, tenant_id trong token không bảo vệ tenant isolation nếu resource server không đối chiếu nó với object đang đọc.

## 8. Capability có thể được biểu diễn như thế nào?

### 8.1. Opaque random token

Broker tạo token ngẫu nhiên đủ entropy và lưu metadata grant tại kho có quyền riêng. Client chỉ nhìn thấy chuỗi khó đoán. Resource server tra token hoặc một digest token rồi kiểm tra trạng thái/quyền.

**Điểm mạnh:** dễ thu hồi riêng từng grant, kiểm soát use count và cập nhật trạng thái khi có hệ thống trạng thái đáng tin.

**Đánh đổi:** cần lookup, high availability, lưu trạng thái và bảo vệ kho grant; service xác minh có thể phụ thuộc broker/store.

### 8.2. Signed self-contained token

Broker ký các claims về issuer, audience, resource, action và expiry. Resource server xác minh signature, cấu hình trust anchor và ràng buộc; không nhất thiết gọi broker ở mọi lần.

**Điểm mạnh:** có thể xác minh cục bộ, giảm lookup và phụ thuộc đường phát grant khi sử dụng.

**Đánh đổi:** thu hồi trước hạn có thể đòi hỏi denylist, kiểm tra trạng thái, TTL ngắn hoặc rotation; cần quản lý khóa và chống chấp nhận token sai issuer/audience/algorithm.

### 8.3. Object reference hoặc descriptor

Trong hệ có sandbox/process, broker có thể cấp **handle** như file descriptor chỉ tới tài nguyên đã được mở trong đúng quyền. Code bị sandbox không nhận toàn quyền filesystem, mà chỉ nhận descriptor được cấp.

**Điểm mạnh:** giảm quyền môi trường và giảm nhu cầu tự xử lý đường dẫn từ input. **Giới hạn:** phụ thuộc cơ chế hệ điều hành/runtime; cần bảo đảm descriptor không bị chuyển giao ngoài chủ đích.

### 8.4. Mediated invocation

Consumer không nhận token trực tiếp tới resource server, mà gửi yêu cầu broker thực hiện action. Broker giữ credential hạ tầng và kiểm tra quyền khi dùng.

**Điểm mạnh:** có thể kiểm soát từng lần, áp dụng audit và chính sách động. **Đánh đổi:** broker phải chịu tải, availability và trách nhiệm bảo vệ dữ liệu đi qua.

### 8.5. Bảng so sánh

| Tính chất | Opaque token | Signed token | Mediated broker |
|---|---|---|---|
| Kiểm tra grant khi dùng | Lookup state. | Verify signature/claims, tùy policy có thêm state lookup. | Broker kiểm tra trước thực thi. |
| Thu hồi nhanh | Khả thi khi mọi consumer tra trạng thái đúng. | Tùy denylist/introspection/TTL/rotation. | Có thể kiểm tra policy mỗi lần. |
| Rò token có thể bị dùng lại? | Có nếu bearer. | Có nếu bearer. | Tùy session/capability tới broker. |
| Phụ thuộc kho trạng thái online | Thường có. | Không nhất thiết có. | Broker thường phải online. |
| Dễ quota/use count | Có thể lưu transaction state. | Cần state nếu muốn đếm chính xác. | Có thể đếm tại broker. |
| Blast radius | Theo scope từng token và quyền store. | Theo scope token và signing key. | Theo quyền broker và kiểm soát thực thi. |

## 9. Brokered capability và các mô hình phân quyền khác

Capability-based security không nhất thiết thay thế RBAC hoặc ABAC. Nhiều hệ thống dùng **RBAC/ABAC để quyết định có cấp capability hay không**, rồi dùng capability để thực thi quyền hẹp ở bước tiếp theo.

| Mô hình | Điểm tập trung | Ví dụ phối hợp |
|---|---|---|
| **RBAC** | Vai trò chủ thể. | Người có vai trò report-viewer được xin grant tải report được phép. |
| **ABAC** | Thuộc tính actor, resource, action, context. | Chỉ cấp grant nếu tenant khớp, report chưa bị khóa và policy cho phép. |
| **ACL** | Danh sách quyền gắn với tài nguyên. | Broker kiểm tra ACL rồi mint capability đọc đúng object. |
| **Capability** | Chứng từ/handle mang quyền trên tài nguyên. | Resource server chỉ chấp nhận grant phù hợp resource/action. |
| **Brokered capability** | Một điểm có thẩm quyền cấp hoặc trung gian thực thi capability. | Client không có storage key rộng, chỉ nhận grant ngắn hạn. |

Một service có capability hợp lệ có thể **không phải user đã khởi tạo**; nếu cần xác minh người dùng, phải ràng buộc với holder identity hoặc delegation context theo chính sách. Capability bearer chứng minh quyền xuất trình token, không tự chứng minh danh tính người đang cầm nó.

## 10. Ví dụ trung tâm: tải báo cáo bằng broker

Giả sử một SaaS quản lý báo cáo cho nhiều tenant. User U42 thuộc tenant T9, được quyền đọc báo cáo R7. Object storage lưu dữ liệu ở object O7, trong vùng lưu trữ được kiểm soát.

### 10.1. Luồng cấp và sử dụng

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as Report API
    participant P as Policy
    participant B as Capability broker
    participant G as Grant store / Signer
    participant D as Download endpoint
    participant S as Object storage
    U->>API: Xin tải R7
    API->>API: Xác thực session và tenant
    API->>P: authorize U42, read, R7
    P-->>API: allow hoặc deny
    alt allow
        API->>B: Mint scoped read grant for O7/T9
        B->>B: Verify workload caller và requested scope
        B->>G: Create grant / sign claims
        B-->>API: Short-lived capability
        API-->>U: Capability + expiry
        U->>D: Redeem capability for download
        D->>D: Verify scope, audience, state, expiry
        D->>S: Read authorized object O7
        S-->>D: Data
        D-->>U: Authorized bytes
    else deny
        API-->>U: Không cấp quyền tải
    end
~~~

Đường cấp quyền có nhiều điểm kiểm soát:

1. **API** nhận danh tính người dùng từ authentication context đã được xác minh.
2. **API/Policy** xác định quyền trên **báo cáo thực R7**, không chỉ tin report_id của client.
3. **Broker** xác nhận caller có quyền mint và grant không rộng hơn quyền gốc.
4. **Grant store/signer** tạo chứng từ khó giả mạo, giới hạn resource/action/tenant/audience/expiry.
5. **Download endpoint** kiểm tra capability thật sự phù hợp với object hiện tại.
6. **Storage IAM** chỉ cho endpoint đọc phạm vi object cần thiết khi có thể; không cấp access key rộng cho browser.
7. **Audit** ghi quyết định cấp và việc sử dụng/không thành công mà không ghi giá trị token bí mật.

### 10.2. Khi nào lưu ý về signed URL?

Một URL được ký sẵn tới object storage là ví dụ gần với brokered capability nếu backend chỉ phát nó sau authorization và giới hạn object, HTTP method, TTL, chính sách phù hợp.

Tuy nhiên:

- URL thường là **bearer capability**: ai có URL hợp lệ có thể sử dụng trong giới hạn.
- Một số hệ lưu trữ không hỗ trợ thu hồi riêng từng URL ngay tức thời; có thể phải dựa vào credential expiry, policy, object version hoặc thay đổi quyền tùy nền tảng.
- URL có thể lộ qua log, analytics, screenshot, clipboard, browser history hoặc referrer trong một số luồng.
- Nếu người nhận đã tải file, xóa URL không xóa bản sao.
- Nếu quyền bị thu hồi sau khi URL được cấp, mô hình cần xác định grant cũ còn hiệu lực đến bao giờ.

Do đó không hứa “thu hồi quyền tức thời” nếu redemption đi thẳng đến storage và không có cơ chế kiểm soát tương ứng.

## 11. Threat model dành riêng cho brokered capability

| Đe dọa | Tác nhân/cách khai thác | Kiểm soát |
|---|---|---|
| **Unauthorized minting** | Service không đủ quyền yêu cầu broker cấp capability quản trị. | Workload identity, authorization theo action/resource/scope, rate limit. |
| **Scope escalation** | Caller xin read_all thay vì read R7. | Broker không cấp rộng hơn quyền gốc; policy validation. |
| **Confused deputy** | Service có storage admin quyền đọc theo object key từ user. | Kiểm tra resource binding và capability đúng đối tượng. |
| **Token theft** | Bearer token lộ qua log, URL, telemetry, crash dump. | Redaction, TLS, TTL ngắn, audience và holder binding khi khả thi. |
| **Replay** | Token dùng lại hoặc event phát lại. | Hạn dùng, nonce/jti, state chống replay khi cần, idempotency. |
| **Cross-tenant** | Capability T9 được dùng lấy object T12. | Tenant binding ở cả grant và resource server/DB. |
| **Cross-service** | Token cho download được gửi tới delete API. | Audience/action binding và policy của từng endpoint. |
| **Resource substitution** | Client đổi object key sau khi được grant cho R7. | Resource ID/object key được server ràng buộc; không dùng path tùy ý. |
| **Grant lifetime too long** | Token cũ tiếp tục được dùng sau khi quyền thay đổi. | TTL, revocation strategy, recheck phù hợp rủi ro. |
| **Broker compromise** | Kẻ tấn công chiếm signing key và mint hàng loạt. | KMS/HSM, least privilege, approvals, audit, rotation, incident playbook. |
| **Verifier misconfiguration** | Chấp nhận token từ issuer khác hoặc sai algorithm. | Allowlist algorithms/issuers, kiểm tra signature/audience/expiry. |
| **Information leakage** | Error trả tên object hoặc xác nhận report của tenant khác. | Response tối thiểu, thống nhất 403/404 theo threat model. |
| **Availability abuse** | Request mint hoặc redeem hàng loạt làm cạn tài nguyên. | Rate limits, quotas, circuit breaker, backpressure. |
| **Internal bypass** | Service còn đường truy cập trực tiếp bằng admin credential. | Network/IAM, complete mediation, tests cho các đường phụ. |

Threat model phải bao quát **broker, grant, resource server, hệ thống khóa, dữ liệu, đường logging và các thành phần còn được cấp quyền rộng**.

## 12. Bearer capability và proof-of-possession

Nhiều capability dạng URL hoặc opaque token là **bearer**: người nắm token có quyền xuất trình. Chúng dễ sử dụng nhưng phải coi là thông tin nhạy cảm.

### 12.1. Bearer không tự nhận diện người dùng

Nếu người dùng U42 gửi URL cho U99, và hệ thống cho phép mọi người có URL tải, resource server có thể không phân biệt U42 với U99. Đây có thể là hành vi **đúng theo chủ đích chia sẻ** hoặc **sai theo chính sách**, cần xác định rõ trước khi chọn dạng capability.

### 12.2. Sender-constrained capability

Một số giao thức hỗ trợ ràng buộc token với bằng chứng bên giữ khóa, ví dụ mutual TLS hoặc cơ chế proof-of-possession như DPoP khi triển khai đúng. Khi đó, kẻ có token nhưng thiếu private key tương ứng không thể dễ dàng sử dụng trong phạm vi verifier yêu cầu.

Cần lưu ý:

- Resource server phải kiểm tra bằng chứng holder tại **mỗi lần sử dụng cần bảo vệ**.
- Token và proof phải ràng buộc đúng audience, method, endpoint và các ràng buộc của giao thức.
- Không dùng proof-of-possession như cách bỏ kiểm tra quyền tài nguyên.
- Trong browser, cách quản lý khóa, đồng bộ thiết bị và cross-origin cần đánh giá riêng.
- Không phải mọi object storage presigned URL đều hỗ trợ ràng buộc holder theo ý muốn.

### 12.3. Thiết kế theo mục đích

| Tình huống | Khả năng phù hợp |
|---|---|
| Chia sẻ link xem tài liệu công khai có thời hạn | Bearer grant rất hẹp có thể phù hợp nếu chính sách cho phép chia sẻ lại. |
| Tải báo cáo nhạy cảm theo user | Broker-mediated download hoặc grant ràng buộc session/holder khi khả thi. |
| Service-to-service thực thi job nhạy cảm | Scoped delegation gắn workload identity, action và job state. |
| Plugin ít tin cậy đọc một file được chọn | Broker cấp handle cụ thể, tránh toàn bộ filesystem. |

## 13. Thu hẹp quyền khi delegation (attenuation)

**Attenuation** nghĩa là chuyển một capability thành một quyền **không mạnh hơn** quyền ban đầu. Ví dụ người có quyền read/write trên một tài liệu có thể cấp cho một service quyền **read trong 2 phút**, chứ không thể tùy tiện cấp quyền admin trên tất cả tài liệu.

### 13.1. Quan hệ quyền dạng tập con

Nếu quyền cấp ban đầu là:

~~~text
Parent capability:
  resource = report R7
  actions = {read, export}
  tenant = T9
  expires_at = 10:30
~~~

Capability được ủy nhiệm hợp lệ có thể là:

~~~text
Child capability:
  resource = report R7
  actions = {read}
  tenant = T9
  expires_at = 10:20
  audience = preview-service
~~~

Không hợp lệ nếu child cho resource=all_reports, action=delete, tenant=T12 hoặc expiry sau parent mà chưa có authority độc lập.

### 13.2. Các quy tắc khi phát grant con

- Phạm vi resource là tập con hoặc chính resource của grant cha.
- Actions được thu hẹp, không được thêm hành động nhạy cảm không có quyền.
- Hạn dùng không vượt hạn dùng của grant gốc nếu policy dựa trên chain.
- Tenant và audience phải phù hợp quyền ủy nhiệm.
- Không tạo vòng delegation vô hạn hoặc cho consumer tự mint không có broker/check.
- Có khả năng truy vết grant cha/con khi cần audit hoặc revocation.
- Không tin thông tin parent_grant_id do caller tự khai mà không xác minh quyền thực.

Mẫu này hữu ích cho agent, worker, plugin và các hệ tích hợp; nhưng càng cho phép chuyển giao, cần càng rõ ai có thể giữ và dùng capability.

## 14. Vòng đời grant: phát, dùng, hết hạn, thu hồi

~~~mermaid
flowchart TD
    R["Request grant"] --> V["Verify caller và quyền trên resource"]
    V --> A{"Được phép?"}
    A -->|Không| D["Deny; không mint"]
    A -->|Có| M["Mint capability scope hẹp"]
    M --> S["Lưu metadata/audit và trả grant"]
    S --> U["Redeem capability"]
    U --> C{"Valid scope + state + expiry?"}
    C -->|Không| X["Deny; ghi outcome an toàn"]
    C -->|Có| E["Thực thi action đã cấp"]
    E --> T{"Còn hiệu lực hoặc lượt dùng?"}
    T -->|Có| U
    T -->|Không| Z["Expire/revoke/consume"]
~~~

### 14.1. Hết hạn khác thu hồi

**Expiry**: token không được chấp nhận sau thời điểm đã định, tính theo quy tắc xử lý clock skew phù hợp.

**Revocation**: chấm dứt quyền trước lúc hết hạn. Cách thực hiện phụ thuộc:

- Opaque token: verifier tra trạng thái và từ chối grant bị revoke.
- Signed token offline: cần denylist, state introspection, rotation, TTL hoặc một giải pháp tương đương để thu hồi trước hạn.
- Mediating broker: có thể kiểm tra policy/trạng thái mỗi lần dùng.
- Object storage signed URL: cơ chế thu hồi phụ thuộc dịch vụ lưu trữ và cách ký; không giả định hỗ trợ revoke từng URL.

### 14.2. Quyền user thay đổi giữa hai bước

Ví dụ U42 mất quyền xem R7 sau khi đã được cấp grant. Có ba hướng cần quyết định:

1. **Grant giữ hiệu lực đến hạn ngắn:** chấp nhận cửa sổ rủi ro đã phê duyệt.
2. **Kiểm tra lại trạng thái quyền tại redemption:** chặn ngay khi chính sách cập nhật và verifier có nguồn tin.
3. **Grant theo session/holder hoặc có sự kiện revoke:** giảm rủi ro nhưng tăng phụ thuộc trạng thái và độ phức tạp.

Không có lựa chọn đúng cho mọi độ nhạy. Contract phải nói rõ hành vi, window of exposure và trách nhiệm vận hành.

## 15. Thiết kế opaque capability có trạng thái

Trong ví dụ này, broker phát token ngẫu nhiên có entropy cao. Kho chỉ lưu **digest của token** để đối chiếu, cùng thông tin quyền. Truy cập đến kho và trạng thái grant được bảo vệ.

### 15.1. Grant metadata

~~~text
grant_id            g-817
token_digest        SHA256(token_256bit_random)
issuer              capability-broker
tenant_id           T9
resource_id         R7
action              report.read
audience            download-service
issued_to           U42 (nếu có holder binding)
issued_at           2026-11-07T10:00Z
expires_at          2026-11-07T10:05Z
status              ACTIVE
max_uses            1 (nếu yêu cầu one-time)
policy_version      p23
created_by          report-api workload
~~~

Digest của token **có entropy cao** hỗ trợ tra cứu mà không cần lưu chuỗi bearer plaintext. Với token có entropy thấp, chỉ hash token không đủ để chống dò giá trị; vì vậy khả năng sinh CSPRNG là bắt buộc.

### 15.2. Pseudocode phát grant

~~~python
# Pseudocode minh họa; chưa đầy đủ error handling, IAM/KMS và transaction details.
import hashlib
import secrets

def issue_download_capability(request, broker_identity):
    require_workload_permission(
        broker_identity,
        action="capability.issue",
        purpose="report.download",
    )
    principal = verified_end_user_context(request)
    report = load_report_with_tenant_scope(
        report_id=request.report_id,
        tenant_id=principal.tenant_id,
    )
    if report is None:
        raise NotFound()

    require_authorization(
        actor=principal,
        action="report.read",
        resource=report,
    )
    if report.state != "READY":
        raise Conflict("Report is not available")

    token = secrets.token_urlsafe(32)  # high-entropy bearer secret
    digest = hashlib.sha256(token.encode("ascii")).hexdigest()
    expiry = trusted_clock_now_plus_minutes(5)

    with grant_database.transaction() as tx:
        tx.create_grant(
            token_digest=digest,
            grant_id=new_grant_id(),
            tenant_id=report.tenant_id,
            resource_id=report.id,
            action="report.read",
            audience="download-service",
            expires_at=expiry,
            state="ACTIVE",
            issued_for=principal.id,
        )
        tx.append_issuance_audit(
            actor_id=principal.id,
            resource_id=report.id,
            action="report.read",
            outcome="issued",
        )

    return {"capability": token, "expires_at": expiry}
~~~

### 15.3. Pseudocode kiểm tra khi dùng

~~~python
def redeem_download_capability(token, requested_report_id, caller_context):
    digest = sha256_ascii(token)

    with grant_database.transaction() as tx:
        grant = tx.find_grant_by_digest_for_update(digest)
        if grant is None or grant.state != "ACTIVE":
            raise Forbidden()
        if trusted_clock_now() >= grant.expires_at:
            raise Forbidden()
        if grant.audience != "download-service":
            raise Forbidden()
        if grant.action != "report.read":
            raise Forbidden()
        if grant.resource_id != requested_report_id:
            raise Forbidden()

        report = tx.load_report(grant.resource_id, grant.tenant_id)
        if report is None or report.state != "READY":
            raise Forbidden()

        # Nếu policy yêu cầu ràng buộc holder hoặc reauthorization,
        # xác minh caller_context tại đây.
        enforce_optional_holder_or_revocation_policy(grant, caller_context)

        # One-time grant phải có quy tắc atomic consume/idempotency.
        tx.mark_consumed_if_one_time(grant)

    # Kênh tới storage có IAM quyền hẹp và resource binding.
    return stream_authorized_report(grant.tenant_id, grant.resource_id)
~~~

### 15.4. Các giới hạn trong pseudocode

- Nếu mark consumed xảy ra trước khi stream hoàn tất và đường mạng đứt, user có thể mất quyền tải lại. Cần định nghĩa rõ semantics “one-time redemption” và recovery.
- Nếu đọc report ngoài transaction, resource có thể thay đổi giữa kiểm tra và sử dụng (**TOCTOU**); cần snapshot/version, khóa hoặc cách ràng buộc object phù hợp.
- Caller có thể tìm cách đổi report ID hoặc tenant trong request; resource server phải luôn đối chiếu grant và đối tượng thực.
- Không ghi token plaintext vào log, audit hoặc database.
- Rate limit và chống dò grant là lớp bổ sung.
- Một hệ thống lớn có thể cần cơ chế không lưu token plaintext trong application telemetry và xử lý zeroization/secret exposure theo ngôn ngữ/runtime.
- Thông báo lỗi không nên tiết lộ token tồn tại hay thuộc tenant nào nếu điều đó gây rủi ro.

**Mã trên là minh họa thiết kế**, không phải dịch vụ bảo mật hoàn chỉnh có thể sao chép trực tiếp vào production.

## 16. Signed capability: xác minh claims và thuật toán

Với token ký, resource server cần xác minh toàn bộ contract mật mã và semantic:

- Signature đúng thuật toán được allowlist, với khóa issuer tin cậy.
- Issuer đúng nhà cấp capability được phép.
- Audience là resource server hiện tại.
- Expiry, not-before, issued-at theo chính sách thời gian.
- Action, resource, tenant và những constraints bắt buộc hợp lệ.
- Không chấp nhận token thiếu field bắt buộc hoặc unknown security version.
- Không chấp nhận key ID điều khiển truy xuất khóa từ nguồn tùy ý trái cấu hình tin cậy.
- Kiểm soát replay/revocation nếu threat model yêu cầu.
- Nếu có delegation, xác minh chain và quyền không bị mở rộng.

### 16.1. Claims minh họa

~~~json
{
  "iss": "capability-broker.prod",
  "aud": "download-service.prod",
  "sub": "U42",
  "tenant_id": "T9",
  "resource_id": "R7",
  "action": "report.read",
  "jti": "g-817",
  "iat": 1794045600,
  "nbf": 1794045600,
  "exp": 1794045900,
  "policy_version": "p23"
}
~~~

Các số timestamp là ví dụ để mô tả cấu trúc; không dùng trực tiếp khi triển khai. Claims chỉ có ý nghĩa khi resource server xác minh **chữ ký cùng mọi ràng buộc cần thiết**. Đọc JSON trong token mà không xác minh không phải kiểm soát.

### 16.2. Signed không đồng nghĩa với an toàn cho mọi hành động

Token ký đúng vẫn có thể:

- Do một broker bị chiếm quyền phát.
- Cho action quá rộng.
- Không ràng buộc tenant hoặc resource.
- Bị dùng lại khi là bearer token.
- Tiếp tục hợp lệ đến hạn dù quyền user đã bị thu hồi.
- Bị resource server chấp nhận sai audience/issuer.

Chữ ký bảo vệ tính xác thực và toàn vẹn claims theo mô hình khóa, không thay thế quyết định quyền ở lúc cấp và việc giới hạn action ở lúc dùng.

## 17. Capability cho tác vụ bất đồng bộ

Trong hệ phân tán, user có thể tạo job export nhưng worker chạy sau vài phút. Không nên để worker cầm token user rộng quyền, sống lâu hơn session và không có scope job.

### 17.1. Grant theo operation

~~~text
operation_id = OP-81
issuer = capability-broker
subject = export-worker.production
tenant = T9
resource = report R7
action = report.export.once
audience = export-resource-service
expires_at = policy-defined deadline
replay_scope = OP-81
~~~

Worker có thể sử dụng một scoped capability hoặc gửi operation ID cho broker thực thi, tùy yêu cầu. Hợp đồng phải mô tả:

1. Ai được enqueue job và chứng cứ ủy quyền gốc.
2. Worker lấy principal/resource từ record đã commit ở đâu.
3. Khi quyền user bị thu hồi, worker kiểm tra lại hoặc dùng grant đã phê duyệt tới khi nào.
4. Nếu job đến sau expiry, hủy/hoãn/yêu cầu lại thế nào.
5. Nếu event bị deliver hai lần, thao tác có idempotency ra sao.
6. Nếu token hoặc capability bị đánh cắp, có thể được dùng từ service khác không.
7. Khi output sẵn sàng, capability tải file có phải được phát **mới**, tách khỏi capability tạo file không.

### 17.2. Không nhầm job ID với quyền

Job ID là khóa định danh nghiệp vụ, thường có thể xuất hiện trong logs. Nó không nên tự cho phép tải dữ liệu nhạy cảm. Endpoint xem job cần authentication và authorization hoặc capability riêng có scope phù hợp.

## 18. One-time capability, replay và idempotency

Một token chỉ dùng một lần có vẻ an toàn hơn, nhưng triển khai phân tán cần định nghĩa chính xác “một lần” nghĩa là gì.

### 18.1. Ba cách hiểu khác nhau

- **One attempt:** token bị tiêu thụ ngay khi request bắt đầu.
- **One successful authorization:** token bị tiêu thụ sau khi điều kiện quyền được chấp nhận.
- **One committed effect:** token được tính là dùng khi tác động nghiệp vụ đã được commit.

Các nghĩa này tạo hành vi khác nhau khi timeout, stream bị cắt hoặc dependency không khả dụng.

### 18.2. Một lần không có nghĩa exactly-once end-to-end

Nếu consumer gửi request redeem, server commit hiệu ứng rồi response thất lạc, consumer có thể retry. Từ chối retry vì token đã consumed có thể làm consumer không biết kết quả. Chấp nhận retry không idempotent có thể tạo hiệu ứng hai lần.

Thiết kế nên có:

- Operation ID riêng để tra trạng thái.
- Atomic state transition cho trạng thái grant nếu dùng one-time.
- Idempotent side effect hoặc lookup kết quả khi retry.
- Quản lý expiry và tối đa số lần thử theo chính sách.
- Replay detection chỉ là một phần; cần bảo đảm resource operation không nhân đôi ngoài ý muốn.

### 18.3. Ví dụ download và cập nhật quyền

Download streaming có thể không có điểm commit dễ xác định như transaction DB. Cần nêu rõ “được phép bắt đầu một phiên tải” hay “chỉ tải đúng một lần thành công” và khả năng chứng minh điều đó. Đừng xây một kỳ vọng không thể bảo đảm.

## 19. Thu hồi, rotation và sự cố lộ capability

Capability có thể phải vô hiệu hóa trước hạn vì:

- Người dùng mất quyền.
- Tài nguyên thay đổi phân loại dữ liệu.
- Link bị chia sẻ nhầm.
- Thiết bị hoặc workload bị xâm nhập.
- Broker signing key bị lộ.
- Chính sách tenant hoặc hợp đồng đối tác thay đổi.

### 19.1. Ma trận khả năng thu hồi

| Cơ chế | Có thể làm gì? | Điều cần xác minh |
|---|---|---|
| Opaque token + state lookup | Đặt revoked, từ chối lần dùng tiếp theo. | Mọi verifier có lookup state mới đủ nhanh không? |
| JWT/signed capability offline | Đợi expiry, denylist, introspection hoặc rotate key. | Cache, token lifetime và ảnh hưởng revoke key chung. |
| Mediated broker | Chặn tại broker khi dùng. | Có đường bypass trực tiếp tới resource không? |
| Signed storage URL | Thay đổi credential/policy/object theo khả năng provider. | Có hỗ trợ revoke từng URL không? Có ảnh hưởng token khác không? |
| OS handle | Đóng/thu hồi theo cơ chế runtime/hệ điều hành. | Handle đã được copy/chuyển giao hoặc resource đã được đọc chưa? |

### 19.2. Quy trình ứng phó lộ signing key

1. Xác định grant types, issuers, audiences và môi trường chịu ảnh hưởng.
2. Ngăn phát grant mới từ key bị nghi ngờ.
3. Rotate/thay trust anchor trong kiểm soát, xử lý token đang tồn tại.
4. Review audit issuance/redeem, tìm bất thường, xác định scope thực.
5. Giới hạn đường truy cập còn có thể bị lạm dụng; revoke/deny theo khả năng.
6. Thông báo và phục hồi hệ thống theo playbook.
7. Bổ sung kiểm soát nguồn lộ như IAM, logging, môi trường build và vận hành.

**Key rotation không tự thu hồi token ký bởi khóa cũ nếu verifier vẫn tiếp tục chấp nhận khóa đó.** Việc loại khóa cũ phải phối hợp với availability và chính sách chuyển phiên bản.

## 20. Fail secure khi broker hoặc policy lỗi

Một broker là thành phần nhạy cảm; đường xử lý lỗi không được mở quyền rộng để giữ dịch vụ hoạt động.

| Lỗi | Hành vi đề xuất | Anti-pattern |
|---|---|---|
| Không xác minh caller | Không mint grant, từ chối. | Phát token anonymous có quyền nội bộ. |
| Policy service timeout | Deny/hoãn mint quyền mới cho thao tác nhạy cảm. | Coi timeout là allow. |
| KMS/signing unavailable | Không ký token bằng khóa dự phòng lưu plaintext. | Dùng hard-coded key cũ. |
| Grant store unavailable | Không bỏ trạng thái revoke/use count khi bắt buộc. | Chấp nhận token bất kỳ nếu DB lỗi. |
| Resource server không kiểm tra được grant | Từ chối hoặc hoãn theo chính sách. | Cho phép đọc object nhờ URL có ID. |
| Unknown token version/algorithm | Reject và ghi sự kiện. | Thử mọi thuật toán, bỏ qua signature. |
| Capability hết hạn | Không thực thi; hướng user xin cấp lại. | Tự kéo dài TTL trong request. |
| Broker trả scope rộng hơn đã yêu cầu | Consumer nên từ chối hoặc không dùng grant bất thường; điều tra. | Sử dụng vì “đã được broker cấp”. |
| Audit pipeline lỗi | Dùng đường lưu bền/queue theo yêu cầu, có thể hoãn thao tác. | Im lặng không ghi bằng chứng bắt buộc. |
| Download storage lỗi giữa chừng | Không khẳng định tải hoàn tất; cung cấp retry an toàn nếu được phép. | Tự cấp quyền bucket rộng để retry. |

### 20.1. Degraded mode phải được thiết kế sẵn

Có thể cho một số grant đã phát và còn hiệu lực tiếp tục hoạt động nếu verifier cục bộ vẫn xác minh được. Nhưng đó là **chính sách có chủ đích** và phải tính tới stale revocation. Không mở rộng từ một grant đã tồn tại thành quyền mint mới không cần broker.

### 20.2. Clock skew

Token nbf/exp phụ thuộc đồng hồ. Một khoảng chấp nhận sai lệch nhỏ có thể cần thiết để tránh false deny, nhưng càng nới lỏng thì cửa sổ hiệu lực có thể rộng hơn dự kiến. Quy tắc clock skew phải được đặt trong contract và kiểm thử; không tự cộng thêm nhiều giờ để “tránh lỗi hết hạn”.

## 21. Bảo mật broker như một thành phần TCB

**Trusted Computing Base (TCB)** gồm các thành phần mà sự đúng đắn của chúng là điều kiện cho một thuộc tính bảo mật. Broker và các khóa của nó thường thuộc phần TCB khi chúng có quyền phát grant.

### 21.1. Kiểm soát cần có

- Quyền mint theo workload identity riêng, hạn chế resource/action/purpose.
- Tách môi trường dev, staging, production và không dùng chung signing key không cần thiết.
- Các thao tác quản trị grant, key và policy có phân quyền/tách nhiệm vụ khi phù hợp.
- KMS/HSM hoặc key service bảo vệ material nhạy cảm.
- Hạn chế network egress; không cho broker gọi endpoint tùy ý.
- Logging có schema và filter, không ghi bearer token, secret hoặc signed URL.
- Giám sát mint volume, grant scope bất thường, audit gaps và issuer changes.
- Review dependency, artifact provenance, CI/CD và quyền deploy.
- Backup/restore grant state, key version và revocation policy có kiểm soát.
- Chaos/failure tests và kế hoạch HA phù hợp yêu cầu độ sẵn sàng.

### 21.2. Tách role

| Role | Quyền cần thiết |
|---|---|
| Grant requester (Report API) | Xin cấp đúng loại grant theo resource user có quyền. |
| Broker issuer | Kiểm tra scope, cấp phát/grant metadata, không truy xuất mọi dữ liệu nghiệp vụ. |
| Policy engine | Đánh giá policy theo dữ kiện đáng tin. |
| Resource verifier | Kiểm tra và thực thi grant; không tự mint. |
| Security operations | Revoke/điều tra theo quy trình; không mặc định được mint tùy ý. |
| Key administrator | Quản lý vòng đời key, không tự cấp dữ liệu tenant nếu không có quyền riêng. |
| Auditor | Xem dấu vết phù hợp, không thấy plaintext token. |

Tách trách nhiệm giảm nguy cơ một tài khoản đơn lẻ vừa tạo quyền không giới hạn vừa che giấu mọi dấu vết.

## 22. Observability và audit của capability

Brokered capability tạo một chuỗi quyết định: **yêu cầu → cấp phát → chuyển giao → sử dụng → hết hạn/thu hồi**. Muốn điều tra cần quan sát cả chuỗi mà không làm lộ token.

### 22.1. Sự kiện cần thiết

| Event | Thông tin phù hợp |
|---|---|
| grant.requested | request ID, verified initiator, purpose, resource, requested action. |
| grant.issued | grant ID không phải bearer secret, issuer, scope, expiry, decision. |
| grant.denied | actor/workload, action, reason code an toàn. |
| grant.redeemed | grant ID, verifier, resource, action, outcome, timestamp. |
| grant.rejected | reason=expired/revoked/wrong-audience/wrong-resource. |
| grant.revoked | actor có quyền, grant ID, reason, kết quả. |
| signing_key.rotated | key version và actor; không ghi private key. |
| policy.changed | policy version, scope, phê duyệt và effect. |

### 22.2. Số liệu vận hành

- Grant issuance rate và tỷ lệ bị từ chối theo purpose.
- Số grant scope lớn hoặc TTL dài ngoài baseline.
- Số redemption thất bại theo lỗi khác audience/resource/expiry.
- Tỷ lệ token bị replay hoặc dùng từ holder/ngữ cảnh bất thường.
- Thời gian từ revoke đến khi verifier từ chối thực tế.
- Tình trạng broker/KMS/grant store và độ trễ.
- Mất nguồn audit hoặc gap giữa grant issued và redeemed.
- Rate limit, retry, unknown outcomes và backlog job.

Tránh cho grant ID, user ID hoặc token vào nhãn metrics có cardinality cực cao. Event/audit có phân quyền phục vụ truy vấn theo grant cụ thể; metrics tập trung xu hướng tổng hợp.

### 22.3. Không ghi secrets vào log

Bearer capability hoặc signed URL là quyền có thể bị lạm dụng. Không đưa giá trị đầy đủ vào:

- Application access logs.
- HTTP proxy logs và trace attributes.
- Error reporting/crash dumps.
- Browser analytics.
- Chat hỗ trợ, email hoặc ticket không được kiểm soát.
- Dead-letter queue có quyền rộng.

Thay bằng một **grant ID không mang quyền** và trường outcome phù hợp. Nếu cần correlating, dùng ID được phát riêng có kiểm soát thay vì token plaintext.

## 23. Kiểm thử kiến trúc brokered capability

Một kiểm thử thành công không chỉ xác nhận “broker trả token”. Nó phải chứng minh người không có quyền **không mint hoặc sử dụng được** khả năng.

| Bài test | Input/tình huống | Kết quả mong đợi |
|---|---|---|
| Mint không có auth | Caller không có session/workload identity hợp lệ. | Từ chối; không phát grant. |
| Mint sai role | User không có quyền đọc R7. | Từ chối; không tạo grant trong store. |
| Cross-tenant mint | U42/T9 xin quyền đọc resource T12. | Từ chối; không lộ metadata T12. |
| Request scope rộng | Caller xin read_all khi chỉ có read R7. | Không cấp vượt quyền gốc. |
| Cross-audience redemption | Dùng grant download cho API delete. | Verifier từ chối. |
| Resource substitution | Dùng grant R7 để lấy R8. | Từ chối. |
| Wrong tenant on redemption | Đổi tenant trong path/header. | Từ chối, resource binding vẫn được giữ. |
| Bearer token stolen | Token dùng ở holder khác trong mô hình không ràng buộc holder. | Ghi nhận được rủi ro; dùng holder binding nếu policy yêu cầu. |
| Token expired | Sử dụng sau exp. | Từ chối. |
| Token before nbf | Sử dụng trước hiệu lực. | Từ chối theo clock policy. |
| Grant revoked | Revoke rồi redeem. | Từ chối theo SLA thu hồi đã cam kết. |
| Unknown issuer/algorithm | Token ký từ issuer lạ hoặc algorithm không hợp lệ. | Reject. |
| Broken signature | Sửa action hoặc resource trên token. | Reject, không mở quyền. |
| Replay one-time token | Gửi hai request đồng thời. | Không nhân đôi tác động; semantics theo contract. |
| Concurrent grant creation | Nhiều request cùng intent. | Không mint ngoài quota hoặc quyền cho phép. |
| Policy outage | Không xác minh authorization. | Không phát grant rộng/không fail open. |
| KMS/grant store outage | Phát và kiểm tra token trong lỗi mạng. | Hành vi fail secure theo thiết kế. |
| Stale permission | Revoke quyền user trước redemption. | Tuân thủ policy về cửa sổ hiệu lực. |
| Direct storage bypass | Client/plugin truy cập endpoint phụ không qua kiểm tra. | Bị IAM/network/authorization chặn. |
| Secret in logs | Gây lỗi tại broker và redemption endpoint. | Không có plaintext capability trong logs/traces/DLQ. |
| Key rotation | Token cũ/mới trong cửa sổ chuyển đổi. | Chấp nhận/từ chối chính xác theo key policy. |
| Resource changed | Report bị xóa hoặc chuyển tenant sau issuance. | Không trả dữ liệu ngoài scope hoặc state được phép. |
| High-volume abuse | Mint/redeem hàng loạt. | Rate limit/quota và giám sát kích hoạt. |

### 23.1. Property-based testing

Thay vì chỉ vài giá trị cố định, sinh nhiều tổ hợp subject/resource/action/tenant/expiry để kiểm tra bất biến:

- Mọi grant được sử dụng chỉ cho tập quyền là **tập con** của quyền gốc.
- Không thể mở action bằng việc thay field/token.
- Token sai audience không tạo side effect.
- Không có fallback từ lỗi xác minh sang allow.
- Việc dùng token đã revoked không tạo tác động trái policy.
- Một operation idempotent không tạo side effect trùng.

### 23.2. Kiểm tra thực tế trên storage

Nếu test chỉ kiểm tra HTTP 403 nhưng object storage vẫn trả file qua URL khác, bất biến chưa được chứng minh. Cần kiểm tra cả endpoint chính, CDN/cache, direct object path, admin/batch và các service accounts còn quyền rộng.

## 24. Case study: plugin cần đọc một tài liệu

**Bối cảnh:** Một nền tảng học tập cho phép plugin bên thứ ba phân tích tệp người dùng chọn. Plugin chạy trong sandbox không được đọc toàn bộ tài liệu và không được nhận credential của user.

### 24.1. Thiết kế kém

~~~text
User chọn file R7
Host app trao access token đầy đủ cho plugin
Plugin có thể gọi Document API với quyền của user
Plugin có thể đọc bất kỳ tài liệu user xem được
~~~

Rủi ro: plugin bị lỗi hoặc độc hại có thể dùng ambient authority rộng và thu thập tài liệu ngoài lựa chọn.

### 24.2. Thiết kế brokered capability

1. Người dùng chọn file cụ thể bằng giao diện đáng tin của host.
2. Host xác thực principal và kiểm tra quyền trên tài liệu R7.
3. Broker cấp handle/capability chỉ cho action=read_selected_file, resource=R7, audience=plugin-instance-123, thời hạn/ngữ cảnh phù hợp.
4. Plugin gọi một API giới hạn, không nhận raw user access token.
5. Resource server kiểm tra capability, giới hạn dữ liệu và phạm vi.
6. Khi session/plugin kết thúc, grant hết hạn hoặc được revoke theo chính sách.
7. Audit ghi plugin instance, resource, outcome mà không ghi giá trị token.

### 24.3. Vì sao vẫn cần kiểm soát sandbox?

Capability có thể bị lộ từ plugin sang network hoặc plugin có thể chuyển bản sao dữ liệu đi nơi khác. Cần xem xét network egress, quyền clipboard/file, chính sách dữ liệu, consent và nguy cơ exfiltration. **Cấp quyền đọc một tài liệu không kiểm soát được cách plugin sử dụng những bytes đã nhận**, nếu plugin nằm ngoài miền tin cậy của hệ thống.

### 24.4. Khả năng chuyển giao quyền

Nếu plugin chuyển capability cho plugin khác, mô hình bearer có thể cho phép sử dụng ngoài chủ đích. Có thể ràng buộc audience, plugin identity hoặc sử dụng mediating broker để giới hạn việc chuyển giao. Khả năng có thực thi được hay không phụ thuộc runtime và giao thức.

## 25. Case study: xuất dữ liệu trong SaaS nhiều tenant

Một nền tảng đa tenant cần cho nhân viên xuất báo cáo nhưng không muốn export-worker có quyền đọc mọi bảng dữ liệu mà không kiểm soát.

### 25.1. Bất biến cần duy trì

- Không xuất dữ liệu ngoài tenant của người dùng.
- Không thực hiện nếu không có quyền report.export hợp lệ.
- Job được thực thi theo authority scope đã phê duyệt.
- Một operation không tạo tác động nhân đôi ngoài contract.
- Nếu tài liệu chưa sẵn sàng hoặc bị xóa, không trả dữ liệu thay thế.
- Download grant chỉ cho đúng output, không mở bucket khác.
- Log/audit không chứa raw bearer token hay signed URL.

### 25.2. Hai capability khác nhau

~~~text
Capability A: execute-export-job
  holder = export-worker
  resource = report R7
  tenant = T9
  action = export
  operation = OP-81
  expiry = policy-defined

Capability B: download-export-output
  holder = U42 or bearer link per policy
  resource = output object O9
  tenant = T9
  action = read
  expiry = short
~~~

Không dùng capability A để tải file, và không dùng capability B để tái thực thi job. Mỗi quyền được cấp tại một ranh giới nghiệp vụ có chính sách riêng.

### 25.3. Luồng trạng thái đúng

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Report API
    participant B as Broker
    participant Q as Job queue
    participant W as Export worker
    participant S as Storage
    U->>A: Request export R7
    A->>A: Verify identity, tenant, authorization
    A->>B: Request scoped execution grant
    B-->>A: Execution grant
    A->>Q: Persist job with scoped authority reference
    A-->>U: Accepted + operation ID
    Q->>W: Deliver job (possibly duplicate)
    W->>W: Verify job, grant and current policy
    W->>S: Create scoped output
    W->>A: Mark completed and output reference
    U->>A: Request download
    A->>A: Recheck right to download output
    A->>B: Mint separate short read grant
    B-->>A: Download grant
    A-->>U: Grant for output object
~~~

### 25.4. Một lỗi phổ biến

Nếu API tạo grant thực thi trước khi job commit rồi crash, có thể tồn tại capability không gắn với job hợp lệ. Cần xác định issuance/commit order, grant binding với operation ID, TTL, idempotency, cleanup/revocation và cách worker xác minh job đã commit. Không giả định việc mint grant, ghi database và publish queue là **một transaction ACID** nếu chúng nằm ở các hệ khác nhau.

### 25.5. Kiểm thử bền vững

- Policy đổi giữa tạo job và chạy worker.
- Broker cấp grant thành công nhưng job transaction rollback.
- Queue phát lại message nhiều lần.
- Worker đã tạo output nhưng response mất.
- Link tải được phát nhưng user mất quyền hoặc output bị xóa.
- Storage trả sai tenant vì key mapping sai.
- Broker/KMS lỗi trong lúc sản phẩm còn vận hành.

Mọi tình huống cần kết quả an toàn, trạng thái rõ và khả năng reconciliation.

## 26. Khi nào không nên chọn brokered capability?

Mẫu này hữu ích nhưng không phải giải pháp mặc định cho mọi chức năng.

### 26.1. Những trường hợp cần cân nhắc

- Hệ thống đơn giản có một service sở hữu cả policy và dữ liệu, đã kiểm tra authorization đầy đủ tại mỗi request; thêm broker có thể làm tăng TCB và độ phức tạp không đáng.
- Tài nguyên thay đổi quyền liên tục và yêu cầu revoke gần như ngay lập tức: token offline dài hạn có thể không phù hợp; nên chọn broker-mediated hoặc stateful verification.
- Một thao tác cần biết chủ thể thật và kiểm tra trạng thái mới nhất: bearer capability không ràng buộc holder có thể không đáp ứng yêu cầu.
- Resource server không có khả năng kiểm tra hoặc giới hạn scope/action chính xác: broker phát token cũng không bảo vệ được đường thực thi.
- Dữ liệu được tiết lộ ra ngoài miền tin cậy không thể thu hồi; capability chỉ giới hạn **việc truy cập**, không thể xóa kiến thức đã được nhận.
- Broker trở thành service có credential cực rộng nhưng thiếu isolation, tests hoặc vận hành: kiến trúc có thể còn rủi ro hơn trước.

### 26.2. Các phương án khác

| Yêu cầu | Phương án có thể phù hợp |
|---|---|
| Tác vụ thông thường trong một service | Authorization tại resource boundary, RBAC/ABAC/ACL. |
| Cấp quyền ngắn cho tài nguyên cụ thể | Issued scoped capability. |
| Kiểm soát/revoke tại mỗi hành động | Mediated broker hoặc stateful authorization. |
| Chia sẻ dữ liệu cho đối tác không tin cậy | Capability scope hẹp + kiểm soát dữ liệu/retention và hợp đồng xử lý. |
| Plugin sandbox muốn mở file user chọn | Host/broker cấp file handle hoặc API capability theo tài nguyên. |
| Job nền cần một hành động giới hạn | Scoped delegation / capability kèm operation state. |

Chọn mẫu dựa trên threat model và các thuộc tính cần bảo đảm, không dựa vào thuật ngữ “capability” có vẻ hiện đại.

## 27. Mẫu Architecture Decision Record

~~~text
Tên: Brokered capability cho tải và xuất báo cáo

Tài sản:
  Báo cáo nhạy cảm theo tenant, object storage, danh tính user.

Bất biến:
  - Không user/plugin/worker nào đọc dữ liệu tenant khác.
  - Không tạo grant nếu thiếu authorization.
  - Token chỉ cấp action/resource/audience được duyệt.
  - Không có đường bypass qua storage key hoặc admin API.
  - Lỗi xác minh không trở thành allow.

Actors:
  - User request từ browser
  - Report API (workload đã xác thực)
  - Capability Broker
  - Download verifier / Export Worker
  - Policy Service và Object Storage

Thiết kế:
  - Broker cấp grant theo action + resource + tenant + expiry.
  - Grant dùng opaque random token hoặc signed token theo use case.
  - Storage không cấp broad credential cho browser/plugin.
  - Export execution grant và download grant tách biệt.

Authorization:
  - API kiểm tra user trên resource thực.
  - Broker kiểm tra quyền mint, resource binding, policy.
  - Resource server kiểm tra audience/action/resource/tenant và state.
  - Quy tắc revoke/reauthorize được xác định theo risk tier.

Failure:
  - Policy/KMS/verification error => deny hoặc defer.
  - Không fallback raw storage key.
  - Retry và unknown outcome theo operation_id/idempotency.

Protection:
  - TLS, key isolation, no bearer secrets in telemetry.
  - Workload least privilege, rate limits, quota, audit, alerts.

Lifecycle:
  - TTL, grant state, revoke, key rotation, backup/restore policy.
  - Phân biệt file đã tải và quyền tải mới được thu hồi.

Validation:
  - Cross-tenant, forged/expired token, wrong audience.
  - Bearer leakage, replay, policy outage, job duplicate.
  - Direct storage bypass, key rotation, revoked user.

Owner:
  Product/Data owner + Application + Security + Platform.

Residual risks:
  - Bearer link bị chuyển tiếp trong thời hạn.
  - Dữ liệu đã tải không thể thu hồi.
  - Broker và signing key là TCB quan trọng.
~~~

Một ADR tốt phải ghi rõ **các giả định và kiểm thử xác thực**. Chỉ mô tả “dùng JWT/signed URL” chưa đủ cho quyết định an toàn.

## 28. Checklist review trước triển khai

- [ ] Đã xác định tài sản, nguồn dữ liệu, actor và threat model.
- [ ] Đã phân biệt capability bearer, holder-bound, signed, opaque và mediated.
- [ ] Đã xác định quyền môi trường nào cần được loại bỏ hoặc thu hẹp.
- [ ] Broker có trách nhiệm, quyền, owner và ranh giới tin cậy rõ ràng.
- [ ] Caller của broker được xác thực; không có endpoint mint công khai không kiểm soát.
- [ ] Quyền mint bị giới hạn theo purpose, action, tenant và resource.
- [ ] Broker xác minh authority gốc; không cấp scope vượt quyền người yêu cầu.
- [ ] Grant gắn với đúng audience, resource, action, expiry và tenant.
- [ ] Resource server xác minh capability, không chỉ giải mã claims.
- [ ] Không tin resource ID, object key, actor/tenant do client tự khai.
- [ ] Có quy tắc delegation/attenuation, không vô tình cho cấp quyền mạnh hơn.
- [ ] Có chính sách rõ về bearer transfer và holder binding khi cần.
- [ ] Có chống replay/one-time semantics và idempotency theo loại tác vụ.
- [ ] Có kế hoạch revoke, expiry, clock skew và xử lý quyền thay đổi.
- [ ] Có quyền storage/IAM và network chặn các đường bypass.
- [ ] Broker signing key/grant store có bảo vệ, audit, rotation, backup theo chính sách.
- [ ] Có cảnh báo khi mint scope rộng/TTL dài, issued/redeemed mismatch và lỗi xác minh.
- [ ] Không log plaintext bearer token hoặc signed URL.
- [ ] Endpoint error không lộ resource tenant khác hoặc thông tin key.
- [ ] Broker/KMS/policy outage không tạo fallback mở quyền.
- [ ] Job/queue/worker không giữ token user rộng, có scope operation.
- [ ] Có test cross-tenant, forged token, tampering, stale permission và token theft.
- [ ] Có test trực tiếp trên object storage, CDN, admin/batch và các đường phụ.
- [ ] Đã đánh giá chi phí, bottleneck, availability và lựa chọn thay thế.
- [ ] Rủi ro còn lại cùng người chịu trách nhiệm đã được ghi trong ADR.

## 29. Bài tập vận dụng

**Bối cảnh:** Bạn xây một nền tảng quản lý tài liệu và đào tạo. Người dùng có thể xem tài liệu riêng tư; plugin bên thứ ba chỉ được phân tích tài liệu người dùng chọn; export-worker tạo báo cáo qua queue; bộ phận hỗ trợ có thể cấp quyền truy cập khẩn cấp theo quy trình. Nền tảng phục vụ nhiều tenant.

Hãy trả lời:

1. Đâu là các ambient authorities có thể gây nguy hiểm cho browser, plugin và worker?
2. Khi nào cần issuance broker, khi nào nên chọn broker-mediated invocation?
3. Capability đọc tài liệu R7 của T9 nên có resource/action/audience/TTL như thế nào?
4. Nếu plugin cần đọc hai tài liệu, nên dùng một grant toàn workspace hay hai grant hẹp? Vì sao?
5. Làm sao ngăn capability của R7 được dùng với object R8 hoặc tenant T12?
6. Bearer token bị lộ trong log thì có thể bị lợi dụng theo cách nào, và cách xử lý ra sao?
7. Nếu quyền của user bị thu hồi sau lúc cấp grant, bạn chọn chiến lược nào và nêu tradeoff?
8. Nếu worker nhận cùng job hai lần, cần kết hợp capability với idempotency thế nào?
9. Nếu broker KMS không hoạt động, có được fallback sang storage admin key không?
10. Bạn sẽ kiểm thử direct storage bypass và confused deputy bằng những trường hợp nào?
11. Một signed URL có thu hồi ngay tức thời được không? Điều gì quyết định khả năng đó?
12. Nếu người dùng đã tải dữ liệu, capability có thể bảo đảm gì và không thể bảo đảm gì?

### 29.1. Gợi ý đáp án

- Đừng trao credential storage toàn bucket cho browser hoặc plugin; worker cũng chỉ cần quyền thực thi job trong resource/tenant được giao.
- Plugin có thể nhận handle hoặc grant hẹp theo từng tài liệu; tránh quyền rộng cố định.
- Broker kiểm tra principal/workload, resource thật, tenant và policy trước khi cấp.
- Resource server không chỉ xác minh chữ ký mà còn phải kiểm tra action, resource, audience, expiry và policy về holder/revocation.
- Bearer link cần bảo vệ khỏi log, referrer, gửi nhầm và telemetry; có TTL ngắn và cách thu hồi theo nền tảng.
- Nếu cần revoke nhanh, cân nhắc stateful introspection hoặc mediated broker. Signed token offline không tự đáp ứng yêu cầu này.
- Dùng operation ID, idempotency và trạng thái job để xử lý duplicate; one-time grant không thay toàn bộ tính nhất quán.
- Khi thiếu quyền hoặc không xác minh được, không mở rộng quyền, không dùng admin key fallback.
- Kiểm thử từng đường truy cập thực và hậu quả trên storage, không chỉ response của broker.
- Khả năng cấp/thu hồi quyền truy cập mới không đồng nghĩa thu hồi bytes người nhận đã lấy.

## 30. Tổng kết

**Brokered capability** là mẫu kiến trúc cấp phát quyền truy cập thông qua một broker có thẩm quyền. Thay vì trao credential rộng và lâu dài cho mọi client, plugin hoặc worker, hệ thống cấp **khả năng được giới hạn theo đúng tài nguyên, hành động, tenant, thời hạn và đối tượng sử dụng** trong phạm vi nghiệp vụ cần thiết.

Mẫu này phát huy tác dụng khi cả **đường cấp phát** lẫn **điểm sử dụng** thực thi các ràng buộc; mọi đường truy cập thay thế đều được kiểm soát; sự cố token/key được phát hiện và xử lý; và hành vi fail secure được xác định trước. Nó kết hợp với RBAC/ABAC, authentication, tenant isolation, complete mediation, least privilege và defense in depth — chứ không thay thế các kiểm soát đó.

Khi review kiến trúc, hãy hỏi: **“Thành phần ít tin cậy này thực sự cần khả năng gì, ai có thẩm quyền cấp, capability ràng buộc với điều gì, nếu bị đánh cắp sẽ gây hại tới đâu, và lúc quyền thay đổi hoặc broker gặp lỗi thì hệ thống còn bảo vệ được gì?”** Câu trả lời sẽ quyết định brokered capability có giảm quyền và giảm bề mặt tấn công trong hệ thống cụ thể hay không.
