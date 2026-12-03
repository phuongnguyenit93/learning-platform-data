# Compensating control

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **compensating control (kiểm soát bù)**, phân biệt nó với kiểm soát chính, kiểm soát bổ sung, biện pháp khắc phục triệt để và việc đơn thuần chấp nhận rủi ro.
2. Xác định chính xác yêu cầu bảo vệ, mối đe dọa, đường tấn công và **security invariant** mà biện pháp bù phải giúp duy trì.
3. Chọn tổ hợp kiểm soát giảm rủi ro có căn cứ khi một biện pháp chính chưa thể triển khai; nhận diện giới hạn của WAF, segmentation, giám sát, mã hóa và phê duyệt thủ công.
4. Thiết kế kiểm soát bù tại đúng ranh giới tin cậy theo các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giảm bề mặt tấn công** và xử lý lỗi an toàn.
5. Xây dựng bằng chứng về hiệu lực, đo rủi ro còn lại, theo dõi vận hành, quản lý ngoại lệ có chủ sở hữu và ngày hết hạn.
6. Kiểm thử đường đi bị bỏ sót, bypass, sự cố phụ thuộc và quyết định rollback trước khi đưa kiểm soát vào production.

## 1. Compensating control là gì?

Một ứng dụng tài chính sử dụng thư viện xử lý tài liệu có lỗ hổng đã được công bố. Bản vá chưa tương thích với luồng nghiệp vụ quan trọng, nhưng việc tiếp tục nhận tài liệu từ Internet mà không thay đổi gì khiến hệ thống phơi nhiễm đáng kể. Đội kỹ thuật tạm thời chuyển tác vụ xử lý vào worker cô lập, giới hạn loại và kích thước tệp, loại bỏ quyền mạng không cần thiết, giảm quyền của tiến trình, chặn một số đường vào nguy hiểm và theo dõi sự kiện bất thường. Đồng thời, đội lập kế hoạch thay thư viện và xác minh bản vá.

Các biện pháp này có thể được xem là **compensating controls** nếu chúng giảm những đường tấn công liên quan tới lỗ hổng trong lúc chưa thể xử lý tại gốc. Chúng **không tự động biến thư viện thành an toàn** và không có nghĩa lỗ hổng đã được sửa.

**Compensating control** là một kiểm soát thay thế hoặc tổ hợp kiểm soát được áp dụng khi kiểm soát chính được yêu cầu hoặc mong đợi **chưa thể triển khai, chưa hoạt động đủ hoặc phải tạm hoãn**, với mục tiêu giảm rủi ro tới mức có thể được đánh giá và chấp nhận trong phạm vi xác định. Giá trị của nó được đo bằng khả năng giảm đường tấn công hoặc hậu quả **so với mục tiêu bảo vệ ban đầu**, không phải bằng số công cụ được cài.

Trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, đây là một **secure architecture pattern** giúp hệ thống tiến hóa có kiểm soát, nhưng cũng có thể tạo **nợ bảo mật** nếu kiểm soát bù trở thành ngoại lệ vĩnh viễn không ai kiểm chứng.

### 1.1. Phân biệt những khái niệm gần nhau

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Primary control** | Kiểm soát chính đáp ứng trực tiếp mục tiêu bảo vệ | Kiểm tra authorization tại mọi API truy cập tài nguyên |
| **Compensating control** | Kiểm soát khác giảm rủi ro khi kiểm soát chính chưa thể đáp ứng | Cô lập ứng dụng legacy, giới hạn đường vào và kiểm tra quyền tại gateway có kiểm soát |
| **Defense in depth** | Nhiều lớp bảo vệ được thiết kế đồng thời, kể cả khi lớp chính đang tốt | mTLS, authorization theo resource, audit và giới hạn quyền dịch vụ |
| **Mitigation / workaround** | Biện pháp làm giảm rủi ro hoặc tác động, có thể là kiểm soát bù nếu có mục tiêu và bằng chứng phù hợp | Tạm tắt một tính năng dễ tổn thương |
| **Remediation** | Xử lý nguyên nhân, loại bỏ điều kiện gây rủi ro | Nâng phiên bản đã vá; sửa lỗi kiểm tra quyền |
| **Risk acceptance** | Quyết định có thẩm quyền chấp nhận phần rủi ro còn lại | Chủ sở hữu rủi ro phê duyệt ngoại lệ có thời hạn dựa trên bằng chứng |

Một quy tắc firewall mới có thể chỉ là **phòng vệ bổ sung** khi các yêu cầu bảo vệ đã đạt. Nó là **kiểm soát bù** khi được thiết kế để giảm rủi ro từ thiếu hụt cụ thể của kiểm soát chính và được quản lý như một quyết định tạm thời hoặc có điều kiện.

### 1.2. Điều kiểm soát bù có thể và không thể cam kết

Kiểm soát bù có thể:

- Giảm số đường đưa dữ liệu không tin cậy vào thành phần dễ tổn thương.
- Giảm đặc quyền và giới hạn hậu quả nếu một thành phần bị xâm phạm.
- Tăng khả năng phát hiện, cô lập và ứng phó sự kiện.
- Cung cấp một rào cản độc lập khi kiểm soát chính không sẵn sàng.
- Giúp duy trì dịch vụ trong thời gian chuyển đổi với rủi ro đã được đánh giá.

Kiểm soát bù **không đương nhiên**:

- Sửa lỗ hổng gốc hoặc chứng minh không còn khả năng khai thác.
- Đạt cùng mức bảo đảm với kiểm soát chính.
- Thay thế nghĩa vụ pháp lý, hợp đồng hay chính sách mà không có đánh giá/phê duyệt phù hợp.
- Cho phép bỏ qua authentication hoặc authorization vì “đã có giám sát”.
- Xóa nhu cầu kiểm thử, rà soát định kỳ và ngày kết thúc ngoại lệ.

Ví dụ, **logging phát hiện truy cập trái phép** không tương đương **authorization ngăn truy cập trái phép**: log có thể giúp điều tra sau khi dữ liệu đã bị đọc.

## 2. Bắt đầu từ mục tiêu bảo vệ thay vì công cụ

Trước khi chọn kiểm soát, hãy viết rõ **điều gì bắt buộc phải đúng** và điều gì hiện chưa đạt.

### 2.1. Xác định security invariant

**Security invariant** là thuộc tính bảo mật cần được duy trì bất kể triển khai dùng công nghệ nào. Ví dụ:

> Chỉ người dùng đã xác thực và được ủy quyền mới đọc được hóa đơn thuộc tenant của mình, trên mọi đường truy cập production.

Một yêu cầu khác:

> Dữ liệu tài liệu do bên ngoài gửi vào không được khiến tiến trình xử lý có thể đọc secret production hoặc kết nối tới hệ thống quản trị không liên quan.

Các invariant này cụ thể hơn “phải có WAF” hoặc “phải đặt service sau VPN”. WAF và VPN chỉ là một số cách giảm rủi ro; chúng không thay thế việc chứng minh invariant.

Để thiết kế kiểm soát bù, ghi nhận:

1. **Tài sản và giá trị cần bảo vệ**: dữ liệu khách hàng, khả năng ghi tiền, khóa ký, luồng tạo tài khoản.
2. **Mối đe dọa**: vượt quyền, giả mạo danh tính, thực thi mã ngoài ý muốn, lộ dữ liệu, thay đổi trạng thái trái phép.
3. **Kiểm soát chính còn thiếu**: nội dung thiếu, nơi lẽ ra phải thực thi, mức độ phụ thuộc vào nó.
4. **Phạm vi phơi nhiễm**: người gọi nào, endpoint nào, môi trường nào, dữ liệu nào và đường đi nào.
5. **Rào cản hiện có**: các lớp còn hiệu lực và bằng chứng xác minh.
6. **Rủi ro còn lại**: những đường tấn công biện pháp bù chưa chặn được.
7. **Điều kiện kết thúc**: khi nào được gỡ kiểm soát bù, thay control chính hoặc ngừng hỗ trợ hệ thống cũ.

### 2.2. Ví dụ lập bản đồ đường tấn công

```mermaid
flowchart LR
    U["Client bên ngoài"] --> G["Gateway"]
    G --> A["Legacy API"]
    A --> D[("Customer DB")]
    A --> W["File processing worker"]
    W --> S[("Object storage")]
    W -. "Quyền thừa / đường mạng" .-> I["Hệ thống nội bộ"]

    G -. "Rate limit / identity / validation" .-> A
    A -. "Resource authorization" .-> D
    W -. "Sandbox / egress control" .-> I
```

Nếu worker xử lý tệp dễ tổn thương, biện pháp bù cần tập trung vào **đường nhận tệp**, **quyền thực thi của worker**, **mạng outbound**, **truy cập dữ liệu** và **khả năng phát hiện escape**. Chỉ thêm cảnh báo ở gateway có thể bỏ sót tệp được đẩy vào hàng đợi từ một hệ thống nội bộ.

### 2.3. Kiểm tra tất cả ranh giới tin cậy

| Ranh giới | Câu hỏi cần trả lời | Rủi ro nếu bỏ sót |
| --- | --- | --- |
| Internet → gateway | Ai gọi được, đã xác thực chưa, có kênh bypass không? | Endpoint quản trị hoặc direct-origin vẫn mở |
| Gateway → ứng dụng | Danh tính caller có được xác minh và gắn với request đúng cách không? | Tin header `X-User-Id` do client tự gửi |
| Ứng dụng → dữ liệu | Authorization có theo resource/tenant không? | Một người dùng đọc dữ liệu của tenant khác |
| Ứng dụng → worker | Message có thể được sửa, replay hoặc tạo từ đường khác không? | Bỏ qua lớp validation của HTTP |
| Worker → mạng nội bộ | Tiến trình bị xâm phạm có truy cập hệ thống nhạy cảm không? | Lateral movement và lấy secret |
| Control → telemetry | Mất log hoặc policy audit thì hệ thống phản ứng ra sao? | Im lặng bị nhầm là an toàn |
| Control → quản trị | Ai được sửa/tắt rule và chứng cứ thay đổi ở đâu? | Chính kiểm soát bù bị bypass từ control plane |

Một kiểm soát đặt đúng ở **một tuyến** không có ý nghĩa nếu tồn tại tuyến khác tới cùng tài nguyên không đi qua nó.

## 3. Khi nào được xem xét kiểm soát bù?

Không nên bắt đầu bằng câu “có công cụ nào dễ bật?”. Cần có **ràng buộc thực tế** khiến việc dùng kiểm soát chính chưa khả thi ngay lúc này.

Các tình huống thường gặp:

- Thành phần bên thứ ba chưa có bản vá hoặc thay thế an toàn ngay lập tức.
- Hệ thống legacy không hỗ trợ ngay một chức năng bảo mật được yêu cầu như MFA hoặc chính sách phân quyền hạt mịn.
- Chuyển đổi kiến trúc kéo dài qua nhiều dịch vụ, client hoặc đối tác nên có giai đoạn hai control cùng tồn tại.
- Một lớp kiểm soát gặp sự cố tạm thời, cần trạng thái suy giảm chức năng được thiết kế trước.
- Hạn chế về thiết bị, giao thức hoặc khả năng tương thích khiến việc triển khai kiểm soát mới cần nhiều giai đoạn.

**Không phù hợp** để biện minh bằng các lý do như “phức tạp nên tắt authorization”, “để kịp deadline nên cho mọi người vào” hoặc “đã có SOC, không cần vá”. Các đề xuất đó cần đánh giá lại phương án kiến trúc và phạm vi chức năng, không nên mặc định là kiểm soát bù hợp lệ.

### 3.1. Tiêu chí sơ bộ trước khi dùng

| Tiêu chí | Câu hỏi |
| --- | --- |
| **Rủi ro có định danh** | Có biết chính xác thiếu hụt nào cần bù không? |
| **Mục tiêu bảo vệ** | Có invariant và tác động nếu vi phạm không? |
| **Hiệu lực** | Kiểm soát bù thực sự cắt hoặc giảm đường tấn công nào? |
| **Độ phủ** | Có bao phủ mọi đường vào, môi trường và client trong scope không? |
| **Độc lập** | Nếu control chính lỗi, control bù có cùng điểm lỗi hoặc cùng quyền quản trị không? |
| **Khả năng kiểm chứng** | Có test, audit và metric để chứng minh đang hoạt động không? |
| **Rủi ro mới** | Nó tạo thêm đặc quyền, điểm nghẽn, dữ liệu nhạy cảm hoặc phụ thuộc nào? |
| **Giới hạn thời gian** | Có owner, ngày xem lại, kế hoạch sửa gốc và tiêu chí kết thúc không? |

Nếu không chứng minh được hiệu lực hay độ phủ, cần báo cáo đó là **đề xuất chưa được xác minh**, không ghi “đã mitigated” chỉ vì cấu hình được triển khai thành công.

## 4. Các nhóm kiểm soát bù và giới hạn

### 4.1. Ngăn chặn, phát hiện, giới hạn tác động và phục hồi

| Loại | Ví dụ | Đóng góp | Giới hạn |
| --- | --- | --- | --- |
| **Preventive** | Authorization tại gateway, allowlist hành động, sandbox, policy giới hạn egress | Ngăn một số yêu cầu hoặc hậu quả trước khi xảy ra | Có thể bị bypass nếu enforcement không bao phủ toàn bộ |
| **Detective** | Audit quyết định, cảnh báo hành vi bất thường, integrity monitoring | Phát hiện hành vi hoặc điều kiện đáng nghi | Không bảo đảm chặn trước khi dữ liệu bị lộ |
| **Containment** | Network segmentation, ít đặc quyền, cô lập workload | Giới hạn phạm vi xâm nhập | Không khắc phục lỗ hổng bên trong ranh giới còn được phép |
| **Recovery** | Backup có kiểm thử phục hồi, khôi phục cấu hình, rollback an toàn | Giảm hậu quả và thời gian gián đoạn | Không bù cho việc dữ liệu đã bị đọc/lấy cắp |
| **Governance** | Phê duyệt ngoại lệ, rà soát quyền, mốc kết thúc | Giữ rủi ro được nhận diện và có owner | Giấy phê duyệt không tự ngăn tấn công |

Một giải pháp mạnh thường kết hợp **nhiều loại**. Chẳng hạn, sandbox hạn chế hậu quả khi xử lý tệp; gateway validation giảm đầu vào rủi ro; audit/alert phát hiện bất thường; bản vá loại bỏ nguyên nhân về sau.

### 4.2. “Đã có WAF” chưa chứng minh đã bù được lỗ hổng

WAF có thể lọc một số dạng yêu cầu tại HTTP edge, nhưng không nhất thiết thấy hoặc hiểu:

- Nội dung được mã hóa rồi giải mã sau gateway.
- Dữ liệu đi qua broker, batch, webhook hoặc kênh nội bộ.
- Payload có biến thể encoding hoặc đường khai thác chưa được rule nhận diện.
- Logic authorization theo chủ thể/tenant và trạng thái trong database.
- Side effect bên ngoài như gọi API thanh toán bằng credential hợp lệ.

Do đó, một rule WAF chỉ là biện pháp bù có giới hạn khi có bằng chứng rằng **đường khai thác cụ thể** đi qua WAF và rule có hiệu lực đối với điều kiện thử nghiệm phù hợp. Khi không đủ chắc chắn, cần thêm cô lập, giảm quyền, vô hiệu tính năng hoặc hạn chế tiếp cận.

### 4.3. “Đã có VPN” không tự thay MFA hoặc authorization

VPN có thể giới hạn **đường mạng** tới ứng dụng nhưng người vào được VPN không tự có quyền đối với mọi tài nguyên. Để bảo vệ hệ thống legacy thiếu MFA, có thể đặt ứng dụng sau **identity-aware proxy** có MFA, giới hạn nhóm người được phép, chặn đường bypass và tăng giám sát. Tuy nhiên cần đánh giá:

- Tài khoản chia sẻ hoặc API batch có đi vòng proxy không?
- Session legacy có thể bị dùng trực tiếp từ mạng đã được phép không?
- Proxy có kiểm tra quyền theo resource hay chỉ kiểm tra đăng nhập?
- Có điểm lỗi chung khi identity provider không khả dụng không?

**Một lớp mạng hiếm khi thay thế hoàn toàn kiểm soát danh tính hoặc quyền truy cập ở tầng ứng dụng.**

### 4.4. “Có backup” không bù cho mọi rủi ro dữ liệu

Backup giúp phục hồi khi mất hoặc hỏng dữ liệu; nó không thu hồi được bản sao dữ liệu khách hàng đã bị kẻ tấn công xuất ra ngoài. Nếu rủi ro chính là **confidentiality**, backup không đáp ứng mục tiêu bảo vệ. Nếu rủi ro là **availability hoặc integrity**, backup có thể là một phần giải pháp, nhưng vẫn cần bảo vệ backup, kiểm tra RPO/RTO và khả năng phục hồi thực tế.

## 5. Quy trình lựa chọn control theo threat path

### 5.1. Từ thiếu hụt tới kiểm soát tương ứng

Đầu tiên viết một chuỗi đơn giản:

```text
Tài sản
  <- Hậu quả cần tránh
  <- Bước khai thác mà attacker phải hoàn thành
  <- Đường truy cập / điều kiện trước
  <- Thiếu hụt kiểm soát
```

Sau đó xem biện pháp bù có tác động vào bước nào:

- **Chặn đầu vào**: giảm nguồn request hoặc loại bỏ tính năng dễ tổn thương.
- **Chặn quyền thực thi**: áp policy trên identity, action và resource ở một enforcement point đáng tin.
- **Giảm khả năng lan rộng**: ít quyền, cô lập tiến trình, giới hạn network và credential.
- **Giảm thời gian tồn tại**: phát hiện và xử lý nhanh, thu hồi secret bị lộ.
- **Giảm hậu quả**: phân vùng dữ liệu, backup và recovery, nhưng không nhầm chúng với chặn exfiltration.

Nếu đường tấn công vẫn không gặp rào cản nào có hiệu lực, biện pháp đề xuất **không bù** được thiếu hụt đó.

### 5.2. Bảng ánh xạ mục tiêu — biện pháp — bằng chứng

| Thiếu hụt | Mục tiêu bảo vệ | Kiểm soát bù có thể xem xét | Bằng chứng cần kiểm tra |
| --- | --- | --- | --- |
| Thư viện parser có lỗ hổng chưa vá | Input không tin cậy không dẫn tới quyền hệ thống rộng | Cô lập worker, validation, egress deny, ít quyền, tắt nhánh lỗi nếu được | Test input bất thường, quyền filesystem/network, chính sách sandbox |
| Ứng dụng quản trị legacy chưa có MFA | Người không có yếu tố xác thực bổ sung không vào đường quản trị | Proxy xác thực MFA + giới hạn mạng + không có direct-origin | Test truy cập bỏ qua proxy, audit identity, session |
| API cũ thiếu rate limit | Hạn chế lạm dụng và suy giảm tài nguyên | Rate limit ở gateway và theo identity, quota backend, circuit breaker | Kiểm thử nhiều node, key rotation, overload và bypass |
| Cơ chế ghi audit mới chưa bền | Hành động đặc quyền có bằng chứng không thể bỏ qua theo yêu cầu | Audit gateway độc lập, queue bền, đối soát và giới hạn chức năng khi audit lỗi | Fault injection mất sink, kiểm tra completeness và dropped events |
| Chưa phân vùng workload tenant | Giảm khả năng truy cập sai tenant | Authorization theo resource, identity ít quyền, kiểm tra row-level tại DB nếu phù hợp | Negative tests trên nhiều tenant và đường truy cập nội bộ |
| Chưa thể vá một endpoint nhạy cảm | Không thể khai thác qua đường công khai | Ngừng cung cấp endpoint hoặc chỉ mở cho nhóm nhỏ có identity xác thực | Kiểm thử từ Internet, mạng nội bộ, admin path và job nền |

Các biện pháp ở bảng là **ứng viên cần đánh giá**, không phải tuyên bố chúng đủ cho mọi hệ thống. Chẳng hạn, hạn chế mạng không chứng minh authorization theo tenant, còn audit gateway không ghi được thao tác phát sinh trực tiếp ở DB nếu không có đường quan sát phù hợp.

### 5.3. Không chuyển thiếu hụt sang một trust boundary yếu hơn

Ví dụ, đưa xác thực từ backend ra frontend rồi gọi đó là “kiểm soát bù” là sai: frontend thuộc miền do người dùng điều khiển và không thể là nguồn tin cậy cho quyết định quyền. Tương tự, tin một header `X-Authenticated-User` không được bảo vệ từ phía client chỉ thay lỗ hổng này bằng lỗ hổng khác.

Một enforcement point đúng cần có:

- Danh tính của caller được xác minh từ nguồn đáng tin.
- Kết nối/đường gọi mà attacker không thể đi vòng.
- Policy áp dụng theo tài nguyên và trạng thái đủ chi tiết.
- Hành vi mặc định an toàn khi thiếu thông tin.
- Audit và quyền cấu hình được kiểm soát.

## 6. Thiết kế kiến trúc kiểm soát bù có thể kiểm chứng

### 6.1. Ví dụ: xử lý tài liệu chưa có bản vá tương thích

Giả sử một dịch vụ nhận tệp do người dùng tải lên, chuyển qua broker tới thư viện chuyển đổi tài liệu. Bản vá của thư viện chưa hoạt động ổn định với định dạng cũ, nên tạm thời cần cách giảm nguy cơ nếu parser bị khai thác.

```mermaid
flowchart LR
    U["Người dùng"] --> G["Gateway"]
    G --> V["Validate size / format / identity"]
    V --> Q[("Quarantine queue")]
    Q --> W["Isolated conversion worker"]
    W --> O[("Output storage")]
    W --> T["Telemetry / audit"]
    C["Control plane"] --> W
    W -. "Egress mặc định deny" .-> X["Internal services"]
    V -. "Không chuyển payload thô vào log" .-> T
```

Biện pháp bù có thể gồm:

1. **Giảm bề mặt:** chỉ chấp nhận loại và kích thước tệp cần thiết; từ chối chức năng hoặc đường upload không còn cần.
2. **Cô lập:** worker chạy trong container/sandbox với quyền hạn chế, tách mạng/namespace và volume; không mount secrets không liên quan.
3. **Giới hạn truy cập:** worker chỉ đọc object input và ghi object output theo scope của job; không có quyền liệt kê toàn bộ dữ liệu khách hàng.
4. **Giới hạn outbound:** outbound mặc định từ chối, chỉ mở endpoint phụ thuộc thiết yếu; giám sát yêu cầu egress bị chặn.
5. **Hạn chế tài nguyên:** CPU, memory, thời gian xử lý, số file đồng thời, retry và quota để giảm DoS.
6. **Quan sát và đối soát:** theo dõi crash, conversion failures, network denied, job delay và sự kiện vượt policy.
7. **Kế hoạch sửa gốc:** thử bản vá ở staging, kiểm thử regression và chuyển worker theo cohort trước khi gỡ ngoại lệ.

**Không tuyên bố “sandbox chống được mọi RCE”**. Nếu kernel/runtime hoặc quyền host cho phép escape, hoặc worker vẫn đọc được secret quan trọng, mức giảm rủi ro có thể không đủ. Cần kiểm thử khả năng giới hạn hậu quả theo ranh giới thực tế.

### 6.2. Kiến trúc phải giữ được business invariant

Giảm bề mặt có thể ảnh hưởng nghiệp vụ. Nếu từ chối một số định dạng tệp, sản phẩm phải trả thông báo rõ và có quy trình thay thế hợp lệ; không âm thầm xử lý phần lỗi ở một worker legacy không bị giám sát.

Tương tự, nếu giới hạn egress, cần bảo đảm worker vẫn chỉ truy cập đúng object theo tenant đã xác minh. Việc sandbox riêng nhưng **có credential đọc tất cả bucket** có thể khiến một lỗ hổng ở parser vẫn dẫn đến rò rỉ lớn.

### 6.3. Mối phụ thuộc mới cũng cần threat model

Khi thêm gateway, proxy, sandbox hay policy service, hỏi:

- Control mới có tạo **single point of failure** hoặc đường bypass khi lỗi?
- Đội nào giữ quyền sửa policy và có audit thay đổi không?
- Cấu hình có đồng nhất trên các vùng, replica và môi trường không?
- Khi cache cấu hình lỗi, default là `deny`, giữ chính sách cũ hợp lệ hay `allow`?
- Biện pháp có phụ thuộc vào cùng identity service hoặc cùng network path với control chính đang lỗi không?
- Có dữ liệu cá nhân mới được thu vào telemetry của control không?

Đặc biệt, một control bù chỉ hoạt động nếu hệ thống vẫn dùng **đường đi có kiểm soát** khi vận hành bình thường, failover và sự cố.

## 7. Phân tích hiệu lực và rủi ro còn lại

### 7.1. Định nghĩa threat scenarios cụ thể

Đừng viết chung chung “giảm rủi ro từ mức cao xuống thấp”. Hãy lập các kịch bản có thể kiểm chứng:

| Threat scenario | Điểm tác động của biện pháp bù | Giới hạn chưa loại bỏ |
| --- | --- | --- |
| Attacker gửi tệp độc hại qua API công khai | Kiểm tra định dạng, quota, xác thực, tạm chặn format nguy hiểm | Có thể còn biến thể payload hợp lệ nhưng gây lỗi parser |
| Parser bị thực thi mã trong worker | Sandbox, không mount secret, ít quyền, deny egress | Có thể còn rủi ro escape hoặc dữ liệu của job hiện tại bị lộ |
| Request đi vòng gateway | Network policy chặn direct-origin | Misconfiguration ở route quản trị/failover có thể tạo bypass |
| Worker mất kết nối tới policy service | Không thực hiện thao tác ngoài scope đã xác minh | Có nguy cơ ngừng xử lý tệp hợp lệ trong sự cố |
| Attacker cố tắt audit/control | RBAC, xác thực quản trị, audit và alert | Tài khoản có quyền cao bị xâm phạm vẫn là rủi ro cần giám sát |

### 7.2. Phương pháp đánh giá rủi ro định tính

Một quy trình minh bạch:

1. **Trước khi có control bù:** ghi hậu quả, exposure, khả năng khai thác và mức tin cậy của bằng chứng.
2. **Sau khi có control bù:** chỉ ghi mức giảm đối với những bước tấn công đã thực sự được kiểm chứng.
3. **Rủi ro còn lại:** nêu đường bypass, điểm lỗi chung, điều kiện kiểm soát bị vô hiệu và phần rủi ro không thể giảm.
4. **Mức độ chấp nhận:** owner có thẩm quyền quyết định tiếp tục, giới hạn hoạt động hoặc ngừng tính năng.
5. **Điều kiện xem lại:** thay advisory, cấu hình, ranh giới mạng, danh sách người dùng hoặc có bằng chứng khai thác mới.

Có thể dùng ma trận hậu quả × khả năng xảy ra hoặc phương pháp đánh giá rủi ro đã được tổ chức phê duyệt. **Không nên tự gán một tỷ lệ hiệu quả như “WAF giảm 90% rủi ro”** nếu không có đo lường phù hợp; các số liệu thô có thể khiến quyết định sai lệch.

### 7.3. Khi biện pháp không đủ, phải thay đổi phạm vi dịch vụ

Nếu thiếu hụt là **bypass authorization của dữ liệu khách hàng** mà gateway không thể kiểm tra quyền theo resource và tồn tại nhiều đường vào, không nên coi một rule WAF hoặc giám sát log là bù đủ. Có thể cần:

- Tạm dừng endpoint nhạy cảm.
- Chuyển sang quy trình phê duyệt thủ công ở vùng tách biệt với quyền hẹp, nếu phù hợp nghiệp vụ.
- Giới hạn dữ liệu/phạm vi chức năng tới mức kiểm soát hiện hành có thể chứng minh.
- Ưu tiên sửa trực tiếp lỗi phân quyền trước khi tiếp tục.

**Khả năng khôi phục dịch vụ không phải lý do để chấp nhận truy cập trái phép vào dữ liệu** mà không có đánh giá và quyết định phù hợp.

## 8. Vòng đời triển khai và quản lý ngoại lệ

### 8.1. Các giai đoạn triển khai

```mermaid
stateDiagram-v2
    [*] --> GapIdentified
    GapIdentified --> Proposed: Có mục tiêu và phạm vi
    Proposed --> Designed: Threat model + chủ sở hữu
    Designed --> Tested: Kiểm chứng đường chính, bypass và lỗi
    Tested --> Active: Phê duyệt triển khai theo phạm vi
    Active --> Reviewed: Giám sát và đánh giá định kỳ
    Reviewed --> Active: Vẫn cần, còn hiệu lực, được gia hạn hợp lệ
    Reviewed --> Retired: Control chính đã khôi phục và kiểm chứng
    Active --> Paused: Phát hiện thất bại / rủi ro vượt ngưỡng
    Paused --> Designed: Sửa và kiểm thử lại
    Retired --> [*]
```

Một kiểm soát bù chỉ được đưa vào trạng thái `Active` sau khi có tiêu chí kỹ thuật đạt và người có thẩm quyền chấp nhận rủi ro còn lại. Một change request đã merge không tự xác nhận control hoạt động trong production.

### 8.2. Hồ sơ ngoại lệ tối thiểu

| Trường | Nội dung cần có |
| --- | --- |
| `exception_id` | Định danh theo dõi, liên kết change/ticket/ADR |
| `primary_control_gap` | Thiếu hụt kiểm soát chính; lý do chưa thể sửa ngay |
| `security_objective` | Invariant, tài sản và mối đe dọa phải bảo vệ |
| `scope` | Dịch vụ, endpoint, môi trường, tenant, dữ liệu, thời gian |
| `compensating_controls` | Vị trí enforcement, cấu hình và owner của từng lớp |
| `verification_evidence` | Test, kết quả review, log/metric và link bản triển khai |
| `residual_risk` | Rủi ro còn lại, giả định và mức tin cậy |
| `risk_owner` / `approver` | Người chịu trách nhiệm và người có thẩm quyền chấp nhận |
| `expires_at` / `review_at` | Ngày hết hạn và kỳ đánh giá lại |
| `remediation_plan` | Bước sửa gốc, milestone, điều kiện retire |
| `rollback_and_incident_plan` | Cách xử lý khi control bù mất hiệu lực |

Phạm vi phải đủ hẹp: một ngoại lệ cho một endpoint và một môi trường không tự mở rộng sang toàn hệ thống. **Gia hạn ngoại lệ** cần xem lại bằng chứng và rủi ro, không phải kéo dài ngày tự động.

### 8.3. Tách trách nhiệm kỹ thuật và chấp nhận rủi ro

Đội phát triển/sở hữu dịch vụ thực hiện thay đổi và chứng minh control hoạt động; người phụ trách bảo mật đánh giá khả năng giảm rủi ro; chủ sở hữu rủi ro có thẩm quyền quyết định phần rủi ro còn lại có được chấp nhận hay không. Quy trình cụ thể tùy tổ chức.

Một người bật feature flag không đồng nghĩa với việc họ có thẩm quyền **chấp nhận rủi ro đối với dữ liệu của khách hàng khác**. Cần tránh tình huống phê duyệt kỹ thuật bị hiểu thành phê duyệt ngoại lệ.

## 9. Fail-safe: thiết kế khi control bù hoặc phụ thuộc của nó lỗi

Compensating control thường trở thành một **phần quan trọng của đường an toàn**. Khi nó không hoạt động, hệ thống có thể quay lại trạng thái rủi ro trước khi có biện pháp bù.

### 9.1. Chính sách khi control mất khả năng quyết định

| Tình huống | Hướng xử lý tham khảo | Tránh |
| --- | --- | --- |
| Policy gateway không đọc được danh tính | Từ chối thao tác nhạy cảm hoặc dùng chế độ giới hạn đã kiểm thử | Tự đặt `allow=true` để “giữ uptime” |
| Sandbox/worker không khởi chạy được với security profile | Giữ job ở queue, báo lỗi và giám sát | Chạy worker đặc quyền rộng trên host |
| Mạng outbound policy không áp dụng được | Chặn đường xử lý cần cô lập cho đến khi khôi phục | Tự mở outbound Internet cho worker |
| Telemetry/audit bắt buộc thất bại | Hành vi theo chính sách audit/fail-safe đã thiết kế, cảnh báo sự cố | Im lặng tuyên bố đã audit đầy đủ |
| WAF rule gây từ chối nhầm lớn | Dừng rollout và đánh giá trạng thái an toàn đã kiểm chứng | Tắt toàn bộ chặn và để endpoint nguy hiểm công khai |
| Thông tin về bản vá hoặc threat thay đổi | Rà soát lại mitigation và mức ưu tiên | Giữ nguyên ngoại lệ tới ngày hết hạn bất kể rủi ro |

**Fail closed** cần được áp dụng đúng phạm vi. Khi policy của công cụ xử lý tài liệu bị lỗi, có thể tạm dừng **chuyển đổi tệp**, không nhất thiết tắt mọi chức năng tài khoản không liên quan.

### 9.2. Cấu hình là tài sản bảo mật

Một nhóm quản trị có quyền tắt gateway rule, thay namespace policy hoặc bật lại route bypass có thể làm mất tác dụng của toàn bộ control bù. Vì vậy:

- Quyền sửa control theo **least privilege**, tách đọc và ghi cấu hình.
- Thay đổi cấu hình có review, phiên bản, ghi audit và khả năng phục hồi.
- Cấu hình mặc định an toàn khi bị thiếu hoặc không hợp lệ.
- Có phát hiện **configuration drift** giữa vùng, môi trường và replica.
- Không để client trực tiếp điều khiển header/flag làm vô hiệu control.

## 10. Observability: chứng minh kiểm soát bù đang hoạt động

Không thể quản lý ngoại lệ nhiều tuần hoặc nhiều tháng nếu chỉ dựa vào tài liệu được ký lúc đầu. Cần có tín hiệu chứng minh **control vẫn áp dụng và hiệu quả trong phạm vi đã duyệt**.

### 10.1. Chỉ số vận hành

| Chỉ báo | Ý nghĩa | Cách hiểu đúng |
| --- | --- | --- |
| `control_enforced_requests_total{decision}` | Quyết định allow/deny của enforcement point | Không đếm raw user ID hoặc token làm metric label |
| `bypass_probe_failures_total` | Synthetic test tìm route bỏ qua control không đạt | Một probe PASS không chứng minh mọi route đều an toàn |
| `policy_config_revision` | Phiên bản policy hiện hành theo môi trường | Phát hiện lệch cấu hình hoặc rollout chưa đủ |
| `sandbox_denied_operations_total` | Số truy cập filesystem/network bị chặn | Tăng có thể do tấn công hoặc cấu hình sai cần điều tra |
| `temporary_exception_age_days` | Ngoại lệ sắp/đã quá hạn | Có owner và lịch xem lại |
| `security_audit_delivery_lag_seconds` | Độ trễ đưa bằng chứng tới kho audit | Data missing phải được coi là trạng thái cần kiểm tra |
| `denial_false_positive_rate` | Tác động tới người dùng hợp lệ | Phải cân bằng với nguy cơ nới policy quá rộng |
| `primary_remediation_progress` | Tiến độ sửa gốc | Không cho control bù thay thế kế hoạch khắc phục |

Dữ liệu telemetry cũng có rủi ro riêng tư: không ghi credential, payload nhạy cảm hoặc nội dung tệp vào log để “chứng minh WAF đã chặn”. Chỉ lưu lý do quyết định, route chuẩn hóa, operation ID an toàn và metadata đủ điều tra.

### 10.2. Cảnh báo có chủ sở hữu và hành động

Ví dụ:

> **Control bù mất hiệu lực tại worker xử lý tài liệu**  
> Một số replica không có outbound-deny policy theo revision yêu cầu. Tạm ngừng nhận job xử lý mới ở replica bị ảnh hưởng, kiểm tra trạng thái enforcement và đối chiếu cấu hình cluster. Chủ sở hữu: đội Platform/Security theo runbook.

Cảnh báo nên chỉ rõ **control nào, phạm vi nào, thời điểm, mức ảnh hưởng và hành động đầu tiên**. Đừng đặt alert chỉ khi lưu lượng tấn công vượt ngưỡng; ngay cả lúc không có traffic, việc mất control cần được nhận biết.

## 11. Kiểm thử hiệu lực, bypass và trạng thái lỗi

### 11.1. Ma trận thử nghiệm

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Request hợp lệ đi qua gateway/worker có kiểm soát | Chức năng cần thiết chạy đúng, chính sách được áp dụng |
| Input bị chặn theo chính sách | Bị từ chối đúng vị trí, không phát sinh side effect |
| Gọi thẳng origin/port nội bộ bỏ qua gateway | Không tới được tài nguyên nhạy cảm khi không qua enforcement |
| Message từ broker có metadata giả mạo | Consumer không tự tin danh tính hoặc scope do payload khai |
| Một worker thiếu security profile | Không được xử lý job trong trạng thái đặc quyền rộng |
| Policy service timeout / DNS lỗi | Không chuyển thành allow tùy tiện |
| Giảm số replica, failover sang vùng khác | Vùng/replica mới vẫn có cùng invariant bắt buộc |
| Thay đổi role/credential của workload | Không tạo quyền thừa hoặc giữ secret cũ không cần |
| Thử input biến thể/encoded/path bất thường | Bộ lọc không chỉ phụ thuộc một chuỗi cố định |
| Quyền truy cập tenant khác | Không đọc hoặc ghi dữ liệu vượt scope, kể cả đường batch |
| Nguồn audit ngừng gửi hoặc collector đầy | Có cảnh báo data missing; ứng xử theo fail-safe đã định |
| Control bù bị tắt qua feature flag trái quyền | Từ chối, ghi audit và cảnh báo |
| Chuyển đổi sang bản vá chính | Test regression PASS, control chính có hiệu lực trước khi retire ngoại lệ |
| Xóa control bù sau khi không cần | Không tạo lại đường bypass hoặc quyền dư thừa |

### 11.2. Thử cả đường thành công và thất bại

Khi kiểm thử cô lập worker, không chỉ xác nhận “tệp lành chuyển đổi thành công”. Cần thử:

1. Worker bị crash khi đang xử lý; job retry không chạy trong chế độ không có sandbox.
2. Queue delivery lặp; không phát sinh side effect nghiệp vụ không mong muốn.
3. Một container bị thiếu namespace/network policy; hệ thống phát hiện sai lệch.
4. Người dùng đổi tenant/role; worker không sử dụng tham chiếu cũ để đọc object sai quyền.
5. Một tệp vượt giới hạn; hệ thống từ chối sớm, không log nguyên nội dung.
6. Cần cập nhật emergency; rollback không vô tình bỏ mọi lớp bảo vệ.

**Fault injection** phải thực hiện trong môi trường và phạm vi được phép, với dữ liệu giả lập, tránh tác động người dùng thật.

### 11.3. Cần những bằng chứng nào để nói control bù “đạt”?

- **Deployment evidence:** revision cấu hình, artifact digest, enforcement point, phạm vi production.
- **Policy tests:** test allow/deny, tenant isolation, direct-origin, đường bất đồng bộ.
- **Failure tests:** hành vi khi policy không khả dụng, worker crash, network partition và failover.
- **Observability:** metric/audit về hiệu lực, alert về drift hoặc thiếu dữ liệu, quyền truy vấn có giới hạn.
- **Operational evidence:** owner, runbook, lịch rà soát, phản hồi khi có alert.
- **Risk evidence:** còn những đường nào chưa chặn và vì sao tạm chấp nhận.

Một screenshot dashboard “100% healthy” không thay thế được kết quả negative test và chứng cứ cấu hình ở những đường đi thực tế.

## 12. Tình huống thực hành: legacy admin portal chưa thể bật MFA

### 12.1. Bối cảnh

Một cổng quản trị cũ cho phép tài khoản vận hành cập nhật chính sách khuyến mại. Ứng dụng chỉ hỗ trợ username/password và chưa thể thêm MFA trong quý hiện tại. Nhóm đề xuất đặt cổng sau VPN, giữ nguyên session cũ và coi mục “MFA bắt buộc” đã được đáp ứng.

Đánh giá sơ bộ: tài khoản quản trị có quyền sửa dữ liệu sản phẩm; cổng từng được truy cập qua một domain công khai; một số cron job và nhà cung cấp có đường gọi API quản trị. Không có inventory đầy đủ về direct-origin, session và credential.

### 12.2. Yêu cầu

1. Viết một security invariant cho truy cập quản trị.
2. Chỉ ra tối thiểu ba đường có thể bỏ qua VPN.
3. Đề xuất tổ hợp control bù có giới hạn và mục tiêu rõ.
4. Xác định kịch bản fail-safe, metric và negative tests.
5. Viết tiêu chí kết thúc ngoại lệ khi thay hệ thống hoặc tích hợp MFA đầy đủ.

### 12.3. Hướng giải tham khảo

**Invariant:** chỉ người hoặc workload được xác thực theo chính sách mạnh và được cấp quyền phù hợp mới thực hiện action quản trị; mọi đường vào production đều được kiểm soát, sự kiện thay đổi có audit và có thể thu hồi quyền.

**Đường có thể bypass:** domain/direct-origin cũ; API gọi từ cron/đối tác không đi qua proxy; cổng debug; truy cập từ mạng VPN bằng session đã bị đánh cắp; cấu hình failover có listener khác.

**Tổ hợp control bù cần đánh giá:** identity-aware reverse proxy có MFA/step-up cho đường tương tác của con người; chặn direct-origin ở mạng; quy tắc quyền hẹp theo action; tách tài khoản service khỏi tài khoản người; giới hạn IP/mạng cho legacy backend; session TTL phù hợp; audit thay đổi chính sách và cảnh báo truy cập bất thường. Với cron và đối tác, cần phương án workload identity và quyền API riêng hoặc tạm dừng đường chưa kiểm soát.

**Giới hạn:** MFA ở proxy không tự khắc phục session authorization yếu phía backend, không ngăn mọi dạng chiếm tài khoản và không bảo vệ tuyến bypass. Nếu không thể chặn direct-origin hoặc xác thực chính xác hành động đặc quyền, phải đánh giá việc tạm ngừng chức năng hoặc giới hạn hoạt động.

**Kiểm thử:** gọi từ ngoài VPN và từ origin; gửi header identity giả; đăng nhập bằng session cũ không qua proxy; thao tác sai quyền; mất IdP; failover; audit pipeline bị nghẽn; tài khoản bị thu hồi khi đang có session.

**Exit criteria:** MFA/authorization chính được triển khai và kiểm chứng trên mọi đường người dùng; service identity được tách; direct-origin đã đóng; ngoại lệ không còn cần; quyền/secret/vùng tương thích dư thừa được thu hồi và kiểm thử lại sau remove.

### 12.4. Câu hỏi tự luyện

Giả sử trong tuần kiểm thử, log không ghi nhận truy cập trái phép và WAF chặn một số request đáng ngờ. Nhóm muốn hạ rủi ro còn lại xuống “thấp” và gia hạn ngoại lệ thêm một năm. Cần yêu cầu những bằng chứng nào?

**Gợi ý:** xác minh độ phủ log, direct-origin, tính đúng đắn của enforcement, điều kiện lỗi, quyền ở backend, khả năng truy cập qua batch và các kịch bản chưa bị thử. “Không thấy tấn công” không chứng minh không còn đường tấn công; thời hạn gia hạn cần dựa trên rủi ro hiện tại và tiến độ khắc phục, không phải số cảnh báo bằng không.

## 13. Mẫu quyết định kiến trúc (ADR) và điều kiện hết hiệu lực

### 13.1. Hồ sơ mẫu

```text
Title: Temporary compensating controls for legacy document parser
Owner: Document Platform
Primary gap: Chưa thể áp dụng bản parser đã sửa trong release hiện tại.
Security objective: Input không tin cậy không được dẫn tới truy cập secret hoặc mạng nội bộ.
Scope: Worker chuyển đổi tài liệu, production, một nhóm định dạng đã liệt kê.
Controls:
  - Isolated worker identity và quyền đọc/ghi object theo job
  - Network egress mặc định từ chối, chỉ mở dependency cần thiết
  - Giới hạn format, kích thước, số job và thời gian xử lý
  - Cảnh báo sandbox policy drift và hành vi bất thường
Verification: Negative tests, failover, egress tests, telemetry checks.
Residual risk: Parser vẫn có lỗi; khả năng escape chưa được loại hoàn toàn.
Risk owner / approver: Theo phân quyền phê duyệt của tổ chức.
Review date / expiry: Ngày cụ thể theo kế hoạch đã phê duyệt.
Remediation: Nâng thư viện và kiểm thử lại nghiệp vụ, chuyển sang bản sửa.
Stop condition: Mất sandbox/egress policy hoặc xuất hiện khai thác mới chưa giảm thiểu.
Retirement: Bản vá trong production; regression và security tests đạt;
            thu hồi ngoại lệ và dọn cấu hình tạm không còn cần.
```

Bản mẫu chỉ diễn giải cấu trúc. Trong dự án thực, phải điền **ngày, phiên bản, scope, người phê duyệt và bằng chứng cụ thể**; không để các mục ở mức khẩu hiệu.

### 13.2. Khi nào được retire?

Khi kiểm soát chính đã được khôi phục hoặc có thiết kế thay thế chính thức:

1. Chứng minh bản sửa hoặc biện pháp thay thế đã triển khai trên **mọi artifact và workload trong phạm vi**.
2. Kiểm thử invariant với cả luồng cho phép hợp lệ và đường tấn công đã nhận diện.
3. Giám sát đủ cửa sổ vận hành để bao phủ batch, failover và nhánh hiếm.
4. Xác nhận không còn ngoại lệ hoặc client phụ thuộc control bù mà chưa có chủ sở hữu.
5. Xác định lớp nào nên **giữ lại như defense in depth**, lớp nào thực sự cần gỡ để giảm bề mặt tấn công.
6. Thu hồi rule, credential, route, quyền quản trị hoặc tính năng tạm thời không còn cần, có kiểm thử sau thay đổi.
7. Đóng hồ sơ ngoại lệ bằng bằng chứng và chuyển owner sang chính sách bảo mật thường xuyên.

Không nên xóa mọi phòng vệ sau khi vá: một lớp segmentation độc lập và hữu ích vẫn có thể được giữ. Nhưng cũng không nên để lại **rule tạm mở quyền rộng hoặc credential khẩn cấp** mà không ai quản lý.

## 14. Các sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Gọi mọi biện pháp là “compensating control” | Không chỉ ra đang bù thiếu hụt nào | Viết rõ primary gap, threat path và invariant |
| Dùng WAF để tuyên bố đã sửa lỗi authorization | WAF khó hiểu trạng thái quyền theo resource và tenant | Sửa authorization ở nơi có thẩm quyền; tạm hạn chế scope nếu cần |
| Chỉ thêm log và alert | Phát hiện sau vi phạm, không ngăn side effect | Kết hợp preventive/containment và incident response |
| Chỉ giảm quyền trên giấy | Tiến trình vẫn có secret và đường mạng rộng | Kiểm thử effective permissions và egress |
| Có gateway nhưng còn direct-origin | Attacker không gặp enforcement | Khóa đường bypass và thử từ các vùng khác nhau |
| Chỉ thử request hợp lệ | Không chứng minh đường trái phép bị chặn | Thêm negative tests, fault injection và kiểm thử cross-tenant |
| Control lỗi thì mở `allow all` | Tái mở rủi ro ban đầu đúng lúc dễ tổn thương | Xác định fail-safe theo phạm vi và chế độ suy giảm an toàn |
| Không quản lý cấu hình như tài sản bảo mật | Feature flag/policy có thể bị đổi hoặc drift | Least privilege, audit, version và drift detection |
| Không đặt ngày hết hạn | Kiểm soát bù thành nợ bảo mật vĩnh viễn | Owner, review date, expiry, kế hoạch sửa gốc |
| Chỉ đóng ticket khi cấu hình deploy | Không chứng minh control đang enforce | Gắn evidence với revision/digest và negative tests |
| Dùng backup để bù exfiltration | Backup không thu hồi dữ liệu đã bị sao chép | Kiểm soát confidentiality ở đúng đường dữ liệu |
| Hạ rủi ro chỉ vì không có alert | Telemetry có thể thiếu hoặc attacker chưa thử | Kiểm tra coverage, audit freshness và threat model |
| Gỡ toàn bộ các lớp sau khi vá | Có thể mất defense in depth hữu ích | Review riêng từng lớp và thu hồi quyền tạm, giữ lớp cần thiết |

## 15. Checklist thiết kế và vận hành compensating control

- [ ] Đã nêu rõ **primary control gap**, nguyên nhân chưa thể sửa ngay và người chịu trách nhiệm.
- [ ] Có security invariant và mô hình các đường tấn công cần giảm rủi ro.
- [ ] Scope của ngoại lệ được giới hạn theo dịch vụ, tài nguyên, client, môi trường, dữ liệu và thời gian.
- [ ] Biện pháp bù được chọn theo threat path cụ thể, không chỉ vì dễ bật.
- [ ] Phân biệt chặn, phát hiện, cô lập và phục hồi; hiểu chúng không tự thay thế cho nhau.
- [ ] Đã xác minh coverage tại tất cả entry point, async boundary, direct-origin, failover và đường quản trị.
- [ ] Không tin client header, feature flag hoặc dữ liệu bên ngoài làm nguồn xác thực/quyền.
- [ ] Least privilege áp dụng cho workload, proxy, secret, storage và người chỉnh control.
- [ ] Có behavior mặc định an toàn khi policy/config/sandbox/audit không khả dụng.
- [ ] Có test positive, negative, cross-tenant, bypass, race và fault injection phù hợp.
- [ ] Có bảo vệ telemetry để không đưa secrets hoặc payload nhạy cảm vào log/alert.
- [ ] Có chỉ số hiệu lực, phát hiện drift, điều kiện dừng và runbook ứng phó.
- [ ] Đã ghi **residual risk**, giả định, bằng chứng và những điều control không bảo vệ được.
- [ ] Có owner, người phê duyệt rủi ro, ngày review, ngày hết hạn và điều kiện gia hạn.
- [ ] Có kế hoạch sửa gốc hoặc thay thiết kế, milestone và tiêu chí chứng minh hoàn tất.
- [ ] Khi retire, đã đánh giá lớp nào nên giữ như defense in depth và lớp tạm nào phải gỡ.
- [ ] Đã kiểm thử lại sau thay đổi/gỡ control, thu hồi quyền và credential dư thừa.

## Kết luận

**Compensating control** không phải giấy phép bỏ qua yêu cầu bảo mật và cũng không phải tên gọi khác của một biện pháp vá lỗi. Nó là một quyết định kiến trúc có giới hạn: **biết thiếu hụt gì, rủi ro đi qua đâu, kiểm soát bù cắt đường tấn công nào, còn rủi ro gì, ai chịu trách nhiệm và khi nào chấm dứt ngoại lệ**. Khi được đặt tại đúng ranh giới tin cậy, thực thi với đặc quyền tối thiểu, mặc định an toàn, có phòng vệ chiều sâu và được kiểm chứng trong các tình huống lỗi, kiểm soát bù giúp hệ thống duy trì bảo vệ trong giai đoạn chuyển đổi. Giá trị thực sự nằm ở bằng chứng giảm rủi ro và kế hoạch khắc phục gốc, không nằm ở số lượng rule hoặc công cụ được bật.
