# Deprecate control đúng cách

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **deprecate**, **disable**, **retire** và **remove** đối với một kiểm soát bảo mật; giải thích tại sao tắt một cấu hình không đồng nghĩa với hoàn tất quá trình thay thế.
2. Kiểm kê phạm vi, phụ thuộc, mô hình đe dọa và các bảo đảm an toàn mà kiểm soát cũ đang cung cấp, kể cả tác dụng không được tài liệu hóa.
3. Thiết kế lộ trình chuyển sang kiểm soát thay thế theo đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và ranh giới tin cậy rõ ràng.
4. Lập kế hoạch chuyển đổi từng giai đoạn với tiêu chí đầu vào/đầu ra, phép đo, kiểm thử tình huống lỗi, ngoại lệ có thời hạn và cơ chế dừng.
5. Xác định khi nào rollback là an toàn, khi nào phải giữ chính sách từ chối, và bằng chứng nào đủ để gỡ bỏ kiểm soát cũ khỏi hệ thống.

## 1. Vì sao ngừng sử dụng một security control là thay đổi kiến trúc?

Một hệ thống nội bộ từng bảo vệ API bằng danh sách địa chỉ IP được phép truy cập (`IP allowlist`). Khi chuyển workload sang Kubernetes và thêm xác thực danh tính dịch vụ bằng mTLS, đội kỹ thuật muốn xóa allowlist để giảm công bảo trì. Họ xác nhận request từ service mới hoạt động, xóa rule firewall cũ rồi hoàn tất triển khai.

Hai tuần sau, một công cụ batch chưa chuyển sang mTLS vẫn gọi API qua một proxy cũ; quy tắc proxy vẫn cho phép đường gọi cũ hoặc bỏ qua kiểm tra danh tính. Đội kỹ thuật đã xóa một hàng rào ở lớp mạng trong khi chưa chứng minh **tất cả đường truy cập** đều được kiểm soát ở lớp danh tính.

Điều này minh họa vấn đề cốt lõi: **security control là một phần của tập hợp giả định an toàn**, không chỉ là một cờ bật/tắt. Thay thế nó phải giữ được những thuộc tính bảo vệ cần thiết ở mọi đường đi chịu ảnh hưởng, kể cả đường lỗi, đường legacy, tác vụ nền và hệ thống của đối tác.

Trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, deprecate control là một bài toán **secure evolvability**: khả năng thay đổi kiến trúc mà vẫn duy trì đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn, ranh giới tin cậy và bề mặt tấn công nhỏ nhất có thể.

### 1.1. Các thuật ngữ không nên đánh đồng

| Thuật ngữ | Ý nghĩa trong vòng đời control | Ví dụ |
| --- | --- | --- |
| **Deprecated** | Control được công bố sẽ không còn được dùng trong thiết kế mới; có thời hạn và lộ trình chuyển đổi | Không cấp mới API key dài hạn; yêu cầu workload mới dùng identity ngắn hạn |
| **Disabled** | Cơ chế còn tồn tại nhưng tạm thời không thực thi ở một phạm vi | Tắt feature flag của một bộ kiểm tra ở môi trường thử nghiệm |
| **Retired** | Control kết thúc vai trò bảo vệ theo quyết định chính thức sau khi chứng minh đủ điều kiện | Một nhóm workload không còn dựa vào IP allowlist |
| **Removed** | Gỡ phần mã, cấu hình, quyền, route, secret hoặc hạ tầng liên quan | Xóa code path xác thực legacy, revoke key cũ và bỏ listener không dùng |
| **Compensating control** | Kiểm soát khác giảm rủi ro khi mục tiêu bảo vệ chưa được đáp ứng đầy đủ theo cách cũ | Giới hạn mạng và thời hạn truy cập trong khi chuyển sang mTLS |

Một control có thể **được đánh dấu deprecated nhưng vẫn đang thực thi** để bảo vệ các client cũ. Ngược lại, việc disabled không chứng minh nó an toàn để remove. Gỡ bỏ code nhưng để lại secret, cổng mạng hoặc quyền IAM cũ cũng chưa phải một lần loại bỏ hoàn chỉnh.

### 1.2. Khi nào cần deprecate?

Các lý do phổ biến gồm:

- Thuật toán hoặc giao thức không còn đáp ứng mức an toàn được yêu cầu; ví dụ một phiên bản TLS cũ cần được loại bỏ theo chính sách.
- Control khó vận hành, dễ cấu hình sai, phụ thuộc đặc quyền rộng hoặc tạo hành vi mặc định không an toàn.
- Kiến trúc thay đổi: chuyển từ ranh giới mạng cố định sang identity của workload, từ secret tĩnh sang credential ngắn hạn, từ kiểm tra quyền ở gateway sang policy tại điểm sử dụng tài nguyên.
- Control bị trùng lặp, gây xung đột với kiểm soát mới, hoặc không còn kiểm soát bất kỳ đường truy cập hợp lệ nào.
- Yêu cầu sản phẩm, nghĩa vụ bảo mật hoặc rủi ro đã thay đổi; cần thay bằng thiết kế có khả năng kiểm toán và bảo trì tốt hơn.

Mục tiêu của deprecation là **giảm rủi ro trong tương lai mà không tạo rủi ro mới ngoài ý muốn**. “Không thấy ai dùng” là giả thuyết cần kiểm chứng bằng dữ liệu và kiến trúc, chưa phải chứng cứ chắc chắn.

## 2. Kiểm kê control cũ trước khi chạm vào cấu hình

### 2.1. Bản ghi sở hữu và mục đích bảo vệ

Mỗi control cần có một bản ghi tối thiểu:

| Trường | Câu hỏi phải trả lời |
| --- | --- |
| `control_id` và owner | Kiểm soát nào, đội nào chịu trách nhiệm? |
| Mục đích bảo vệ | Ngăn đe dọa nào, bảo vệ tài sản/luồng dữ liệu nào? |
| Phạm vi thực thi | Ứng dụng, môi trường, vùng, API, service account, client và tenant nào? |
| Enforcement point | Kiểm soát nằm ở WAF, gateway, mesh, ứng dụng, database hay endpoint? |
| Chính sách hiện hành | Điều kiện cho phép/từ chối, giá trị mặc định và ngoại lệ là gì? |
| Các thành phần phụ thuộc | Client, batch, webhook, thiết bị, SDK, bên thứ ba hoặc công cụ hỗ trợ nào đang dựa vào nó? |
| Bằng chứng sử dụng | Audit, logs, metrics, configuration inventory và kiểm thử nào chứng minh phạm vi thực tế? |
| Mức quan trọng | Mất control gây ảnh hưởng tới bảo mật, toàn vẹn, tính sẵn sàng và khả năng điều tra ra sao? |
| Yêu cầu liên quan | Cam kết hợp đồng, chính sách tổ chức, tiêu chuẩn hoặc nghĩa vụ pháp lý cần được đánh giá? |
| Replacement và ngày chuyển | Kiểm soát nào sẽ đảm nhiệm nhiệm vụ, tiêu chí nào cho phép từng giai đoạn? |

Tránh chỉ nhìn vào dashboard của control cũ. Một kiểm soát có thể chặn lưu lượng **trước** khi request tới ứng dụng, nên application log không hiển thị những lần bị chặn. Trong hệ thống nhiều tầng, phải đối chiếu firewall/gateway, service mesh, ứng dụng, IAM và nguồn audit độc lập.

### 2.2. Vẽ đường đi và ranh giới tin cậy

```mermaid
flowchart LR
    C["Client / partner / batch"] --> E["Edge / firewall"]
    E --> G["API gateway"]
    G --> M["Service mesh"]
    M --> A["Business service"]
    A --> D[("Data store")]

    E -. "Network rules cũ" .-> G
    M -. "mTLS / workload identity mới" .-> A
    A -. "Resource authorization" .-> D
    G --> Q["Audit / telemetry"]
    A --> Q
```

Đánh dấu các đường chính, đường ngoại lệ, retry, fallback và đường quản trị. Với mỗi cạnh, trả lời:

1. Ai bắt đầu yêu cầu và danh tính được kiểm chứng ở đâu?
2. Ai cấp quyền truy cập tài nguyên, theo chính sách và ngữ cảnh nào?
3. Nếu một kiểm soát bị mất, kiểm soát nào khác còn thực sự hiệu lực?
4. Có đường nào bỏ qua enforcement point dự kiến (direct service access, admin endpoint, proxy, webhook, task nền)?
5. Tín hiệu nào cho phép phân biệt **đường chưa chuyển** với **đường đã chuyển nhưng lỗi**?

Một service có endpoint bảo vệ bởi mTLS ở mesh nhưng lại có cổng debug truy cập trực tiếp từ mạng nội bộ vẫn tồn tại đường tấn công. Thay đổi phải xem xét toàn bộ bề mặt, không chỉ tuyến chính.

## 3. Định nghĩa bảo đảm an toàn cần giữ nguyên

### 3.1. Từ control sang security invariant

Control là cách hiện thực; **security invariant** là điều bắt buộc phải luôn đúng. Ví dụ:

> Chỉ workload đã được xác thực và được ủy quyền cho chức năng xử lý đơn hàng mới có thể gọi API ghi trạng thái đơn hàng, ở mọi môi trường production và mọi đường truy cập được hỗ trợ.

Invariant này không phụ thuộc riêng vào IP allowlist hay mTLS. Khi thay control, ta kiểm tra kết quả bảo vệ thay vì so sánh tên công nghệ.

Các nhóm invariant thường gặp:

- **Authentication:** danh tính chủ thể không thể tự khai tùy ý; credential được xác minh và có thể thu hồi.
- **Authorization:** đặc quyền tối thiểu theo principal, action, resource, điều kiện và tenant; default deny ở ranh giới thích hợp.
- **Confidentiality:** dữ liệu và secret chỉ tới đúng bên nhận được phép; kênh truyền có mức bảo vệ yêu cầu.
- **Integrity:** thao tác thay đổi được kiểm tra nguồn và quyền; dữ liệu được bảo vệ chống chỉnh sửa không hợp lệ.
- **Availability:** lỗi của control mới không tạo deadlock hoặc gián đoạn vượt ngân sách; có phương án ứng phó an toàn.
- **Accountability:** quyết định cho phép/từ chối và hành động đặc quyền vẫn có audit có thể kiểm chứng.
- **Isolation:** một tenant, môi trường hoặc service bị lỗi không tự cấp quyền truy cập phạm vi khác.

### 3.2. Phân tích rủi ro theo thay đổi

| Tình huống | Control cũ đang làm gì? | Control mới cần chứng minh gì? |
| --- | --- | --- |
| Client bên ngoài kết nối trực tiếp | Firewall chặn theo mạng nguồn | Edge vẫn có ranh giới rõ; client phải có danh tính và quyền hợp lệ |
| Workload bị xâm phạm | IP allowlist có thể không phát hiện trong mạng được phép | Identity ngắn hạn, policy hẹp, phát hiện hành vi và khả năng revoke |
| Token/credential bị lộ | Có thể chỉ giới hạn theo mạng | Chống replay theo cơ chế thích hợp, TTL ngắn và revoke; tránh lộ trong logs |
| Service phụ trợ thiếu cập nhật | Luồng legacy có thể vẫn phụ thuộc control cũ | Phát hiện theo owner và xử lý migration hoặc ngoại lệ có hạn |
| Policy service lỗi | Control cũ vẫn có thể giới hạn đường vào | Cách xử lý khi không thể xác thực/phân quyền không làm mở rộng quyền |
| Đối tác chưa nâng cấp | Control cũ bảo vệ endpoint dùng chung | Có lộ trình thay đổi hợp đồng hoặc cổng tương thích bị cô lập |

Điều chỉnh phân tích theo tài sản và môi trường. Không phải mọi control cũ đều yếu; đôi khi giữ một lớp phòng vệ độc lập sau khi có lớp mới là có lợi. Nhưng một lớp trùng lặp không được bảo trì có thể tạo rủi ro vận hành và hiểu nhầm về mức bảo vệ.

### 3.3. Tránh lỗ hổng trong phép thay thế

Nguy hiểm nhất là có khoảng thời gian mà **control cũ đã ngừng thực thi còn control mới chưa bao phủ đủ**. Vì thế, thông thường cần xác nhận replacement đã thực thi trong phạm vi mục tiêu trước khi loại bỏ lớp cũ.

```text
Trước chuyển đổi:
  Request -> [Control cũ] -> [Ứng dụng]

Trong chuyển đổi:
  Request -> [Control cũ] -> [Control mới] -> [Ứng dụng]
             (phòng vệ)       (đã kiểm chứng)

Sau khi đủ điều kiện:
  Request -> [Control mới] -> [Ứng dụng]
```

Sơ đồ là mô hình đơn giản. Việc xếp hai control nối tiếp có thể thay đổi semantics, chi phí, độ trễ và tính sẵn sàng; cần kiểm tra cả **đường cho phép** lẫn **đường từ chối**. Với control mới chỉ quan sát ở chế độ shadow, nó chưa tạo lớp bảo vệ thực thi.

## 4. Vòng đời deprecation có cổng kiểm soát rõ ràng

```mermaid
stateDiagram-v2
    [*] --> Inventoried
    Inventoried --> Planned: Có owner, invariant và risk assessment
    Planned --> Parallel: Replacement sẵn sàng, có kế hoạch
    Parallel --> Enforced: Canary và test đạt
    Enforced --> Deprecated: Phạm vi mới mặc định dùng replacement
    Deprecated --> Retired: Không còn client phụ thuộc + đủ bằng chứng
    Retired --> Removed: Xóa code/config/credential và xác minh
    Parallel --> Paused: Phát hiện sai lệch
    Enforced --> Paused: Phát hiện sai lệch
    Paused --> Parallel: Sửa và thử lại
    Removed --> [*]
```

Tên trạng thái chỉ là mô hình tham khảo. Tổ chức có thể đặt thứ tự công bố deprecated sớm hơn; yếu tố quan trọng là **mỗi bước có tiêu chí và người chịu trách nhiệm**.

| Giai đoạn | Kết quả cần có | Cổng chuyển tiếp |
| --- | --- | --- |
| **Inventory** | Sơ đồ đường đi, client, owner, cấu hình hiện hành, log và rủi ro | Không còn đường chính chưa được xác định |
| **Plan** | Replacement, invariant, phép đo, thời hạn, ngoại lệ và runbook | Security review và vận hành thống nhất điều kiện |
| **Parallel / shadow** | Control mới chạy song song hoặc chỉ đánh giá; so sánh quyết định | Độ lệch được giải thích; không có lỗi nghiêm trọng chưa xử lý |
| **Enforce/canary** | Mở thực thi cho nhóm nhỏ có thể rollback an toàn | Kiểm thử từ chối/cho phép và SLO đạt |
| **Deprecated** | Dừng onboarding đường cũ, hỗ trợ migration theo lịch | Client và đường ngoại lệ đều có owner, hạn chuyển |
| **Retire** | Xác nhận không còn phụ thuộc cần thiết; phê duyệt loại bỏ | Có bằng chứng quan sát đủ lâu và kế hoạch khẩn cấp |
| **Remove** | Thu hồi quyền, secret, cấu hình, code và tài liệu legacy | Kiểm tra lại không còn đường truy cập cũ hoạt động |

**Không đặt “đã qua ngày dự kiến” là tiêu chí duy nhất để remove.** Tiến độ tạo áp lực hoàn thành; bảo đảm bảo mật cần bằng chứng thực tế.

## 5. Chọn chiến lược thay thế control

### 5.1. Dual enforcement, shadow và progressive enforcement

| Chiến lược | Cơ chế | Phù hợp khi | Lưu ý |
| --- | --- | --- | --- |
| **Dual enforcement** | Cả hai control cùng quyết định; chỉ cho phép khi đáp ứng chính sách phù hợp | Cần giữ bảo vệ cũ trong lúc kiểm chứng mới | Có thể gây từ chối nhầm, tăng độ trễ hoặc phụ thuộc mới |
| **Shadow evaluation** | Control mới đánh giá và ghi kết quả nhưng chưa chặn | Muốn đo độ lệch quyết định trước thực thi | Shadow **không** bảo vệ thực tế; dữ liệu đánh giá phải được bảo vệ |
| **Canary** | Chỉ một tập client/workload áp dụng policy mới | Có thể phân đoạn tác động và đo được | Chọn cohort đủ đa dạng, có đường ngắt/giới hạn rõ |
| **Strangler migration** | Di chuyển dần endpoint, client hoặc luồng từ đường cũ sang mới | Hệ thống nhiều bên phụ thuộc | Kiểm soát chặt tuyến chuyển tiếp và route còn tồn tại |
| **Hard cutoff** | Ngừng hỗ trợ một giao thức/credential tại thời điểm cố định | Rủi ro khẩn cấp, yêu cầu bảo mật bắt buộc hoặc không thể cùng tồn tại | Cần truyền thông, kế hoạch gián đoạn và quyết định có thẩm quyền |

Không thể chỉ chọn một chiến lược theo sở thích. Ví dụ, dual enforcement phù hợp cho authorization nhưng có thể không thực hiện được với giao thức mã hóa cũ và mới trên cùng kết nối. Khi cần hard cutoff, phải nêu rõ rủi ro gián đoạn và tránh tạo fallback không an toàn.

### 5.2. Cẩn thận với thứ tự allow và deny

Nếu control cũ và mới cùng chạy:

- Với chính sách **deny nếu bất kỳ lớp nào từ chối**, bảo vệ có thể chặt nhưng cần xử lý từ chối nhầm và đường khôi phục.
- Với chính sách **allow nếu một trong hai lớp cho phép**, có nguy cơ control cũ tiếp tục mở đường truy cập mà replacement muốn cấm.
- Với **shadow**, mọi quyết định của control mới chỉ là bằng chứng so sánh; không được báo rằng nó đã chặn nguy cơ.
- Với chính sách có ngoại lệ, phải hiểu rõ thứ tự ưu tiên, chủ thể, phạm vi, tài nguyên và cách policy version được áp dụng.

Một thử nghiệm “tỷ lệ allow của hai hệ thống bằng nhau” không chứng minh chính sách an toàn: hai quyết định có thể cùng cho phép nhưng trên những tập tài nguyên khác nhau. Cần so sánh trên **cặp principal–action–resource–context**, có dữ liệu kiểm thử âm tính và trường hợp ranh giới.

### 5.3. Mặc định an toàn khi replacement gặp lỗi

Giả sử policy service mới không trả kết quả. Với API thay đổi quyền hoặc dữ liệu quan trọng, cho phép toàn bộ request để “giữ uptime” có thể tạo lỗ hổng nghiêm trọng. Cần định nghĩa trước hành vi **fail closed** hoặc phương án giảm chức năng có kiểm soát.

Mặt khác, fail closed trên toàn bộ sản phẩm khi chỉ một luồng phụ không liên quan gặp lỗi có thể gây gián đoạn không cần thiết. Xác định ranh giới chính xác: **từ chối những hành động không thể xác minh đủ quyền**, còn các hành động độc lập vẫn thực hiện theo chính sách của chúng.

## 6. Ví dụ xuyên suốt: thay IP allowlist bằng workload identity

### 6.1. Kiến trúc trước và sau

**Trước:** một API nội bộ cho phép request từ mạng nguồn đã cấu hình; service A, batch B và webhook C có đường kết nối. Định danh caller dựa chủ yếu vào nguồn mạng; lớp ứng dụng vẫn kiểm tra quyền trên dữ liệu nếu được thiết kế đúng.

**Mục tiêu:** chỉ workload hợp lệ với identity đã xác thực (ví dụ chứng chỉ mTLS hoặc danh tính workload được cấp bởi trust domain phù hợp) mới được gọi đúng method và tài nguyên. Các policy cần áp dụng tại enforcement point mà đường gọi không thể bỏ qua.

Tập bất biến mong muốn:

1. Client không có danh tính đã xác minh bị từ chối.
2. Một workload hợp lệ nhưng không có quyền với action/resource vẫn bị từ chối.
3. Mọi endpoint nội bộ, đường debug/admin, batch và tuyến bên thứ ba được kiểm soát hoặc cô lập rõ.
4. Không tự động chuyển sang allow khi mesh, CA, policy engine hoặc đường truy vấn identity lỗi.
5. Audit phản ánh principal, action, resource class, decision và policy version mà không ghi bí mật.

### 6.2. Ví dụ mô tả policy (không phải cấu hình sản phẩm cụ thể)

```yaml
# Policy minh họa để thảo luận, không phải cú pháp chuẩn của một engine.
policy_id: order-write-workload-v2
effect: allow
principals:
  - spiffe://prod.example.invalid/ns/orders/sa/payment-worker
actions:
  - orders:update-payment-status
resource_scope:
  service: order-api
  environment: prod
conditions:
  workload_identity_verified: true
  tenant_boundary_enforced: true
default_decision: deny
audit:
  include: [principal_id, action, resource_class, decision, policy_version]
  exclude: [access_token, credential, request_body]
```

`default_decision: deny` là yêu cầu kiến trúc; hệ thống thực tế còn cần xác minh policy đã được gắn ở đúng enforcement point và không tồn tại lối vào đi vòng. Identity của service cũng chưa đủ cấp quyền đối với dữ liệu của mọi tenant; authorization tại tài nguyên phải tiếp tục thực hiện.

### 6.3. Lộ trình minh họa

1. **Inventory:** truy dấu đường từ A, B và C; xác nhận proxy, ingress, job và rule mạng đang thực sự được dùng.
2. **Cấp identity:** đưa danh tính ngắn hạn và kênh TLS phù hợp cho những workload do tổ chức kiểm soát. Với đối tác không hỗ trợ mTLS, thiết kế gateway thích hợp thay vì cấp ngoại lệ vô hạn.
3. **Shadow:** policy mới nhận đủ principal và resource context, so sánh allow/deny với kỳ vọng; điều tra sai lệch, không coi shadow là đã chặn.
4. **Dual enforcement:** với nhóm A, request phải qua cả network boundary và identity/policy; kiểm chứng cả request trái phép.
5. **Mở rộng:** chuyển B, C theo owner, có lịch và hướng dẫn. Theo dõi cả lỗi do thiếu identity và lỗi nghiệp vụ.
6. **Đóng đường legacy:** từ chối client mới không có identity, loại bỏ từng ngoại lệ theo cổng nghiệm thu.
7. **Retire và remove:** khi không còn đường cần allowlist cũ, gỡ rule, secret, proxy route dư thừa; kiểm thử lại đường truy cập trực tiếp, route debug và batch.

Giữ lại firewall/network segmentation có thể vẫn là lựa chọn đúng như một lớp phòng vệ bổ sung. Deprecate **allowlist theo địa chỉ IP động** không đồng nghĩa phải xóa mọi phân đoạn mạng.

### 6.4. Pseudocode kiểm soát trạng thái chuyển đổi

```text
function authorize_order_update(request):
    identity = verify_workload_identity(request.channel)
    if identity.invalid:
        return DENY

    resource = load_authorized_resource_context(request.order_id)
    decision = evaluate_new_policy(
        identity.principal,
        "orders:update-payment-status",
        resource
    )
    if decision != ALLOW:
        audit_decision(identity.principal, "deny", policy_version)
        return DENY

    # Giai đoạn dual: vẫn phải qua lớp cũ tại đúng điểm áp dụng.
    if rollout_state == "dual":
        if not legacy_network_control_satisfied(request.connection):
            return DENY

    # rollout_state do máy chủ/cấu hình đáng tin xác định, không lấy từ client.
    require_tenant_and_business_invariants(request, resource)
    return ALLOW
```

Đây là pseudocode chỉ diễn giải thứ tự kiểm tra. Trong hệ thống thật, hãy đặt enforcement trước khi có side effect và tránh race do tài nguyên đổi quyền giữa lúc kiểm tra và cập nhật. Việc audit không được ghi credential hoặc dữ liệu nhạy cảm vào log. Không cho phép client điều khiển `rollout_state` thông qua header hoặc query.

## 7. Triển khai từng giai đoạn và đo điều đúng

### 7.1. Chọn cohort an toàn

Một rollout nên phân theo **dịch vụ, môi trường, vùng hoặc nhóm client đã xác định**, có owner và cách đảo chiều trong phạm vi cho phép. Không chia ngẫu nhiên 1% request nếu hệ thống cần quyết định nhất quán theo session, tài nguyên hoặc tenant. Chuyển từng workload có thể giảm tình trạng cùng một chủ thể nhận kết quả trái ngược giữa hai lần gọi.

Trước production, cần thử trên môi trường đại diện và hành vi thực; dữ liệu thử nghiệm phải được giới hạn và bảo vệ tương ứng.

### 7.2. Chỉ số bảo mật và vận hành

| Nhóm | Ví dụ chỉ báo | Diễn giải cần thận trọng |
| --- | --- | --- |
| **Độ phủ replacement** | Tỷ lệ request ở các đường được biết đã đi qua enforcement mới | Không chứng minh đường chưa biết đã được bảo vệ |
| **Legacy dependency** | Số client chưa chuyển, số request vào route legacy, ngày hoạt động gần nhất | “0 request hôm nay” không chứng minh batch theo tháng đã hết dùng |
| **Chất lượng quyết định** | So sánh allow/deny, policy mismatch, false deny đã xác minh | Không chỉ tối ưu tỉ lệ allow; cần kiểm thử deny đúng |
| **Khả năng đáp ứng** | Auth latency p95/p99, error rate, timeouts, tỷ lệ kết nối thất bại | Tăng từ chối có thể do policy chặt đúng hoặc lỗi migration |
| **Tính toàn vẹn** | Số request thiếu identity nhưng vẫn tới business handler | Phải hướng tới 0; kiểm chứng trực tiếp |
| **Khả năng điều tra** | Tỷ lệ quyết định có principal/policy version và audit phù hợp | Audit có thể mất khi pipeline lỗi; cần kiểm tra mất dữ liệu |
| **Ngoại lệ** | Số miễn trừ đang hiệu lực, thời gian còn lại, owner và lý do | Ngoại lệ tăng liên tục là tín hiệu migration bị đình trệ |

Không chọn mỗi “không có lỗi 5xx” làm điều kiện thông qua. Một policy cho phép quá rộng có thể làm hệ thống vận hành rất trơn tru và đồng thời mở lỗ hổng.

### 7.3. Cổng nghiệm thu trước khi retire

Có thể mô tả tiêu chí bằng văn bản có thể kiểm tra:

```text
RETIRE_GATE(control_id):
  1. Replacement đang enforce ở toàn bộ đường trong phạm vi đã xác nhận.
  2. Test cho phép hợp lệ và từ chối trái phép đều PASS.
  3. Không còn client legacy chưa có owner/kế hoạch đóng.
  4. Cửa sổ quan sát bao phủ chu kỳ vận hành, kể cả batch hiếm.
  5. Không còn ngoại lệ quá hạn hoặc policy bypass chưa xử lý.
  6. Audit/telemetry chứng minh quyết định và sức khỏe enforcement.
  7. Owner vận hành và security reviewer chấp nhận rủi ro còn lại.
  8. Có runbook sự cố và kế hoạch đóng đường cũ sau remove.

  Nếu bất kỳ điều kiện bắt buộc nào không đạt: KHÔNG RETIRE.
```

Đây là checklist định hướng quyết định; tỷ lệ, thời gian cửa sổ, ngưỡng lỗi và người phê duyệt phải được xác lập theo tổ chức và mức rủi ro thực tế.

## 8. Rollback và emergency change phải an toàn

### 8.1. “Bật lại control cũ” chưa chắc là rollback an toàn

Giả sử đang bỏ một thuật toán mã hóa yếu hoặc phương thức đăng nhập chỉ dùng mật khẩu để chuyển sang cơ chế an toàn hơn. Khi replacement lỗi, bật lại giao thức yếu có thể tái mở một lỗ hổng đã biết. Vì thế, **rollback cần đánh giá đồng thời tính sẵn sàng và bảo mật**, không mặc định phiên bản cũ luôn là nơi an toàn để quay về.

Bảng quyết định minh họa:

| Sự cố | Hướng xử lý ưu tiên | Điều không nên làm |
| --- | --- | --- |
| Control mới lỗi với nhóm canary, lớp cũ vẫn đủ bảo vệ | Dừng mở rộng, đưa cohort về đường cũ trong phạm vi đã được phê duyệt, sửa và thử lại | Cho phép request bỏ qua cả hai lớp |
| Policy engine mới không trả kết quả | Fail closed cho hành động yêu cầu quyền, dùng chế độ vận hành giới hạn hoặc dự phòng đã kiểm thử | Thêm “allow all khi timeout” |
| Giao thức legacy đã được đánh giá không an toàn nghiêm trọng | Giữ chặn truy cập tương ứng, dùng kênh khôi phục hoặc cách kết nối an toàn thay thế | Bật lại giao thức yếu trên toàn production |
| Client đối tác chưa được chuyển đúng hạn | Tách vùng tương thích, hạn chế quyền/phạm vi và giới hạn thời gian nếu rủi ro được chấp nhận | Ngoại lệ vĩnh viễn, không owner, không giám sát |
| Việc remove để lại route/certificate không dùng | Đóng route, revoke secret, xác minh không có đường truy cập ngầm | Cho rằng xóa source code là đã xóa mọi bề mặt |

### 8.2. Điều kiện dừng rollout (*stop conditions*)

Trước mỗi lần mở rộng phạm vi, xác định điều kiện tự động hoặc thủ công **tạm dừng** như:

- Một request không có identity hợp lệ được xử lý thành công ở endpoint cần bảo vệ.
- Có chênh lệch policy không giải thích được trên hành động đặc quyền hoặc tài nguyên tenant khác.
- Tỷ lệ deny sai, timeout xác thực hoặc độ trễ vượt ngưỡng chấp nhận theo SLO.
- Mất audit quyết định bảo mật hoặc không biết replacement có đang enforce hay không.
- Đường fallback bypass bất ngờ được sử dụng.
- Có sự cố bảo mật mới ảnh hưởng trực tiếp tới chiến lược migration.

Khi dừng, thực hiện runbook đã định: giới hạn cohort, khôi phục một **trạng thái được chứng minh an toàn**, liên hệ owner/security, bảo toàn audit và điều tra trước khi tiếp tục. Không tạo bypass thủ công không có review dưới áp lực khôi phục dịch vụ.

### 8.3. Feature flag có thể là một phần của bề mặt tấn công

Feature flag điều khiển enforcement phải được bảo vệ như cấu hình bảo mật: quyền ghi hẹp, thay đổi có phê duyệt/audit, phiên bản, khả năng hoàn tác và chính sách mặc định khi kho cấu hình lỗi. Không lấy flag từ đầu vào do client kiểm soát; không để hệ thống tự động tắt kiểm tra quyền chỉ vì cấu hình không đọc được.

## 9. Ngoại lệ và nợ kỹ thuật trong giai đoạn chuyển đổi

Trong thực tế có client không thể chuyển ngay: thiết bị cũ, tác vụ theo tháng, đối tác chưa hỗ trợ giao thức hoặc hệ thống chưa thể nâng thư viện. Ngoại lệ có thể được xem xét khi được **giới hạn, quản trị và có điểm kết thúc**.

Một ngoại lệ tối thiểu nên mô tả:

- Ai yêu cầu, ai sở hữu tài sản và ai chấp nhận rủi ro.
- Tài sản/đường đi, principal, action, môi trường, tenant được áp dụng.
- Vì sao replacement hiện chưa áp dụng; tác động và rủi ro còn lại.
- Compensating control và cách phát hiện việc lạm dụng ngoại lệ.
- Ngày hết hạn, điều kiện gia hạn và kế hoạch chuyển đổi.
- Cách thu hồi, runbook sự cố và điều kiện cắt ngay nếu xuất hiện rủi ro mới.

Ví dụ: một batch đối tác được đi qua gateway tương thích trong 14 ngày, chỉ gọi một endpoint read-only, ở một môi trường xác định, với identity và rate limit riêng; endpoint được giám sát và gateway sẽ từ chối sau thời hạn. Con số **14 ngày chỉ là minh họa**, không phải chuẩn chung.

Ngoại lệ không nên là một danh sách IP hoặc tài khoản đặc quyền “tạm thời” tồn tại vô thời hạn mà không ai còn nhớ lý do tạo ra.

## 10. Bằng chứng, truyền thông và hoàn tất cleanup

### 10.1. Ai cần biết điều gì?

| Bên liên quan | Thông tin tối thiểu |
| --- | --- |
| Owner của control | Invariant, phạm vi, mốc chuyển đổi, cổng nghiệm thu, đường xử lý sự cố |
| Nhóm phát triển client | API/giao thức thay thế, cách lấy credential, thông báo lỗi, thời hạn chuyển |
| SRE / on-call | Dashboard, alert, điều kiện dừng, runbook, ngưỡng SLO và người liên hệ |
| Security / IAM | Threat model, policy change, audit và rủi ro còn lại |
| Đối tác | Mức hỗ trợ bị deprecate, môi trường thử nghiệm, cách chuyển, ngày ngừng hỗ trợ, kênh hỗ trợ |
| Nhóm quản trị/chất lượng | Quyết định thay đổi, bằng chứng phê duyệt, ngoại lệ và trạng thái sau remove |

Thông báo cần nêu khác biệt giữa **“không khuyến khích dùng mới”** và **“sẽ bị chặn từ ngày cụ thể”**, tránh làm client cũ hiểu nhầm rằng đã bị ngắt ngay. Với thay đổi có ảnh hưởng người dùng, sản phẩm phải làm rõ hành vi mới và thời điểm tác động.

### 10.2. Không bỏ sót phần “đuôi” của control

Sau khi retire, kiểm tra và loại bỏ có kiểm soát những thành phần không còn cần:

1. Enforcement code path và feature flag chuyển đổi.
2. Firewall/routing rule, listener, ingress, proxy, ACL, role/IAM policy dư thừa.
3. API key, secret, certificate, service account và quyền đặc biệt chỉ phục vụ đường legacy.
4. SDK/endpoint cũ, cấu hình client, scheduler và tác vụ batch đã nghỉ.
5. Runbook cũ, dashboard/alert không còn ý nghĩa; vẫn giữ thông tin lịch sử cần thiết.
6. Kho telemetry và audit còn cần retention đúng chính sách; không xóa bằng chứng sự cố đang được lưu giữ hợp lệ.

Không xóa cả những control còn đóng vai trò phòng vệ độc lập mà chưa được đánh giá. Quyền truy cập và credential dư thừa mới là những thành phần nên được thu hồi khi không còn cần.

### 10.3. Hồ sơ quyết định kiến trúc (ADR) ngắn

Một ADR cho deprecation có thể dùng cấu trúc:

```text
Title: Retire legacy IP allowlist for order-write API
Context: IP allowlist không phù hợp workload động; mTLS và policy mới đã triển khai.
Security invariant: chỉ principal đã xác thực và đủ quyền được ghi order.
Options: giữ allowlist; chạy song song; thay thế theo cohort.
Decision: chuyển theo cohort; còn network segmentation độc lập.
Evidence: đường đi đã kiểm kê, thử deny/allow, số client cũ, audit.
Risks: batch/đối tác chưa chuyển, outage của identity provider.
Mitigations: gateway tương thích có hạn, fail closed, runbook.
Retirement gate: mọi điều kiện tại mục 7.3 đạt, có xác nhận owner.
Post-removal: revoke credential/route dư, kiểm thử bypass, cập nhật tài liệu.
```

ADR nên ghi **lý do và bằng chứng tại thời điểm quyết định**; không chỉ ghi “đã hoàn tất” sau triển khai. Người vận hành cần biết vì sao một control còn được giữ hoặc đã bị thay.

## 11. Kiểm thử thực tế: chứng minh cả cho phép và từ chối

### 11.1. Ma trận kiểm thử tối thiểu

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Principal hợp lệ, action/resource đúng | Request thành công và audit ghi đúng policy |
| Principal không có identity hoặc identity không xác minh được | Bị từ chối tại enforcement point |
| Principal hợp lệ nhưng sai tenant hoặc sai resource | Bị từ chối; không rò rỉ dữ liệu |
| Client cũ chưa chuyển | Phát hiện được, được định tuyến vào đường hợp lệ có kiểm soát hoặc bị chặn đúng kế hoạch |
| Truy cập trực tiếp qua cổng/route phụ | Không bypass identity và authorization |
| Policy service timeout hoặc mất cấu hình | Không tự chuyển thành allow; lỗi được xử lý theo chính sách |
| Quy tắc mới và cũ khác quyết định | Có dấu vết so sánh, nguyên nhân và xử lý trước khi mở rộng |
| Key/chứng chỉ bị thu hồi | Không tiếp tục được dùng vượt cửa sổ cho phép |
| Batch dài hạn, retry và message đến trễ | Không dùng đường legacy đã đóng hoặc resurrect permission |
| Một vùng bị lỗi và traffic failover | Policy tại vùng dự phòng tương đương, không mở quyền |
| Bật/tắt rollout flag trái quyền | Bị từ chối; thao tác hợp lệ được audit |
| Remove control cũ | Không còn route/secret/quyền thừa; chức năng hợp lệ vẫn đáp ứng SLO |
| Collector audit ngừng hoạt động | Có cảnh báo; không diễn giải im lặng là “không có truy cập bất thường” |

Kiểm thử cần bao phủ **negative paths**, vì các lỗi bảo mật quan trọng thường là request *đáng ra bị từ chối nhưng lại thành công*. Phần này không được thay thế bằng kiểm thử API trả 200 hay latency p95.

### 11.2. Thử tình huống lỗi (*fault injection*)

Trong môi trường kiểm soát, mô phỏng CA không cấp chứng chỉ, policy engine chậm, mất liên kết tới IAM, cache còn quyết định cũ, audit pipeline nghẽn, client lỗi DNS, gateway failover và event revoke đến trễ. Với mỗi tình huống hãy kiểm tra:

- Invariant nào vẫn phải đúng? 
- Ứng dụng thực tế cho phép hay từ chối hành động nào?
- Có mất bằng chứng audit hoặc tạo fallback bất ngờ không?
- Tác động có được giới hạn trong cohort hoặc chức năng dự kiến không?
- Hệ thống có phục hồi theo runbook mà không cần tạo bypass tạm nguy hiểm không?

Không nhất thiết chạy kiểm thử phá hoại trên production. Có thể thử ở staging đại diện, rồi xác nhận những tín hiệu và điều kiện dừng phù hợp khi triển khai canary production.

## 12. Tình huống thực hành: loại bỏ API key dài hạn

**Bối cảnh:** một nền tảng học tập dùng API key không hết hạn để cho phép worker xuất tài liệu ra kho lưu trữ. Các key nằm trong biến môi trường, một số được sao chép sang job cũ. Nhóm bảo mật muốn thay bằng workload identity và token ngắn hạn. Đội phát triển đề xuất xóa ngay bước kiểm tra API key vì “đã có token mới”.

### 12.1. Yêu cầu

1. Nêu security invariant cần được giữ trong suốt quá trình chuyển đổi.
2. Kiểm kê những đường sử dụng API key và cách thu bằng chứng không lộ secret.
3. Thiết kế lộ trình từ shadow/dual enforcement tới deprecate và remove.
4. Xử lý một job chạy theo tháng chưa chuyển và tình huống token mới bị lỗi cấp phát.
5. Đưa ra tiêu chí nghiệm thu cuối cùng và việc phải dọn sau khi remove.

### 12.2. Hướng giải tham khảo

**Invariant:** chỉ workload đã xác thực với quyền `documents:export` trên đúng kho/tài nguyên mới được xuất dữ liệu; quyền không kéo dài ngoài phạm vi cần thiết; sự kiện xuất có audit và có thể revoke.

**Kiểm kê:** tìm theo identity và chủ sở hữu của client, endpoint và metadata sử dụng không chứa giá trị key; đối chiếu API gateway, worker, scheduler, secret inventory được phân quyền và audit. Tài khoản/job không có request trong tuần vẫn có thể chạy theo tháng, nên cần cửa sổ đủ chu kỳ hoặc xác nhận trực tiếp với owner.

**Migration:** cấp workload identity cho client đã biết, kiểm tra danh tính và scope; đo quyết định shadow nếu phù hợp; chạy dual enforcement cho cohort trong khi key cũ vẫn giới hạn đường truy cập. Khi đã chứng minh enforcement mới hoạt động, dừng cấp key dài hạn mới, đặt hạn chuyển; gỡ theo phạm vi có chủ sở hữu.

**Job chưa chuyển:** nếu nghiệp vụ buộc phải tiếp tục, đánh giá ngoại lệ có hạn ở một endpoint/permission nhỏ, có giám sát và mốc kết thúc. Nếu token service mới lỗi, không nên “cho xuất tài liệu mà không cần xác thực”; dùng backoff có giới hạn, queue an toàn hoặc dừng chức năng tạm thời theo runbook.

**Kết thúc:** chứng minh các client hợp lệ đã chuyển, request không có identity bị từ chối, action khác scope bị từ chối, audit đầy đủ và không còn ngoại lệ quá hạn. Thu hồi toàn bộ API key, xóa code path kiểm tra key, secret/config/route cũ và kiểm thử lại. Nếu đã có dấu hiệu key bị rò rỉ, xử lý sự cố theo quy trình riêng chứ không chỉ đợi ngày deprecation.

### 12.3. Câu hỏi tự luyện

Một ngày sau khi xóa rule firewall legacy, tỷ lệ HTTP 403 tăng nhưng không xuất hiện 5xx. Chủ dự án muốn rollback ngay toàn bộ thay đổi để “đưa dashboard về xanh”. Bạn cần kiểm tra những gì trước khi quyết định?

Gợi ý: tìm nhóm principal bị từ chối, phân biệt quyền đúng và sai, xem route bị bypass hay không, đối chiếu mTLS/policy version, kiểm tra đường batch hiếm và tác động người dùng. Nếu 403 phản ánh những truy cập vốn không hợp lệ trước đây, giảm số 403 bằng cách mở lại quyền không phải giải pháp an toàn. Nếu 403 là false deny có bằng chứng, chọn phương án phục hồi đã được đánh giá thay vì “allow all”.

## 13. Checklist trước khi ký quyết định retire control

- [ ] Control cũ có owner, mục tiêu bảo vệ và phạm vi được kiểm kê.
- [ ] Security invariant được viết rõ theo principal, action, resource và context.
- [ ] Đã xác định tất cả đường vào, đường ngoại lệ, đường quản trị, batch, webhook và ranh giới tin cậy liên quan.
- [ ] Đã xem rủi ro bảo mật, vận hành, nghĩa vụ và phụ thuộc trước khi thay đổi.
- [ ] Replacement được kiểm tra thực thi ở đúng enforcement point, không chỉ chạy shadow.
- [ ] Đã kiểm thử cho phép hợp lệ, từ chối trái phép, lỗi policy/identity, replay, bypass và multi-tenant.
- [ ] Có cohort, chỉ số, ngưỡng dừng, người quyết định và runbook rõ ràng.
- [ ] Không có logic `allow` khi xảy ra lỗi hoặc fallback bí mật ngoài chính sách.
- [ ] Ngoại lệ có owner, phạm vi, lý do, kiểm soát bù, hạn kết thúc và bằng chứng giám sát.
- [ ] Cửa sổ quan sát đã bao phủ các chu kỳ xử lý hiếm và client đã biết.
- [ ] Đã phân biệt rollback vận hành với việc tái mở giao thức/quyền không an toàn.
- [ ] Audit và telemetry chứng minh hoạt động của control mới, đồng thời không làm lộ credential.
- [ ] Có quyết định/phê duyệt theo vai trò và hồ sơ ADR, kế hoạch thông báo phù hợp.
- [ ] Đã gỡ code path, route, secret, key, IAM policy và cấu hình legacy không còn cần thiết.
- [ ] Đã kiểm thử lại sau remove; tiếp tục theo dõi để phát hiện đường truy cập và phụ thuộc bỏ sót.

## Kết luận

**Deprecate control đúng cách** là giữ được các bảo đảm an toàn của hệ thống trong lúc thay đổi công nghệ và cấu hình. Quá trình phải bắt đầu từ mục đích bảo vệ, mô hình đe dọa và ranh giới tin cậy, sau đó dùng kiểm soát thay thế có thể kiểm chứng, triển khai theo từng giai đoạn và dựa vào bằng chứng để đưa ra quyết định retire. Một control chỉ thực sự được loại bỏ khi những đường phụ thuộc đã được xử lý, quyền và bí mật dư thừa đã được thu hồi, tình huống lỗi vẫn giữ hành vi an toàn và đội vận hành biết cách ứng phó khi có vấn đề. Đây là cách áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và giảm bề mặt tấn công vào tiến hóa kiến trúc.
