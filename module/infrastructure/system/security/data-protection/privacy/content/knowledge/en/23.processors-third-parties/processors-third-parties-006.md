# Quản lý subprocessor

## 1. Vì sao phải quản lý cả những bên mà tổ chức không trực tiếp ký hợp đồng?

Một nền tảng học trực tuyến thuê nhà cung cấp SaaS để gửi thông báo học tập. Nhà cung cấp SaaS lại sử dụng dịch vụ cloud để lưu danh sách địa chỉ, nhà cung cấp giám sát để nhận log lỗi và một dịch vụ hỗ trợ khách hàng có khả năng xem ticket. Nếu nền tảng chỉ kiểm tra hợp đồng với nhà cung cấp SaaS ban đầu mà không biết **ai thực sự tiếp nhận, lưu trữ, truy cập hoặc xử lý dữ liệu ở các tầng tiếp theo**, chương trình quyền riêng tư có thể bỏ sót rủi ro đáng kể.

Những nhà cung cấp được một **processor** thuê để thực hiện hoạt động xử lý dữ liệu cá nhân thay mặt cho **controller**, theo một chuỗi xử lý cụ thể, thường được gọi là **subprocessor** (bên xử lý phụ). Quản lý subprocessor không có nghĩa tổ chức phải tự kiểm soát từng máy chủ của mọi công ty trong chuỗi; nó có nghĩa phải có **khả năng nhận biết, đánh giá, quy định nghĩa vụ, kiểm soát thay đổi, giám sát và giải trình** tương xứng với rủi ro của việc xử lý được giao.

Một đối tác mới trong chuỗi có thể làm thay đổi **nơi dữ liệu được xử lý, ai có thể tiếp cận, dữ liệu nào bị lưu trong log, thời gian lưu giữ và khả năng thực hiện yêu cầu của người dùng**. Vì vậy, quản lý subprocessor là một phần của **Privacy by Design, quản trị chia sẻ dữ liệu và đánh giá tác động**, không chỉ là bước mua sắm/pháp chế.

Bài **Quản lý subprocessor** thuộc chương **Bên xử lý và bên thứ ba** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**. Bài đặt vấn đề trong toàn bộ vòng đời dữ liệu: xác định mục đích, tối thiểu hóa khi thu và chia sẻ, thông báo minh bạch, quyền của chủ thể, retention/xóa, chuyển dữ liệu và các kiểm soát kỹ thuật/tổ chức.

### Kết quả học tập

Sau bài học, người đọc có thể:

1. Phân biệt **controller, processor, subprocessor, sub-subprocessor, nhà cung cấp khác và controller độc lập** theo hoạt động thực tế.
2. Mô tả chuỗi trách nhiệm và dữ liệu từ controller đến nhiều tầng cung cấp dịch vụ.
3. Hiểu điều kiện **chấp thuận trước bằng văn bản, thông báo thay đổi và cơ hội phản đối** theo GDPR Điều 28(2) khi áp dụng, không suy rộng cho mọi hệ thống pháp luật.
4. Xây **danh mục subprocessor** theo mục đích, tập dữ liệu, vị trí, quyền truy cập, thời gian lưu và hợp đồng.
5. Tổ chức **due diligence, hợp đồng flow-down, kiểm tra chuyển dữ liệu và rủi ro bên nhận**.
6. Thiết kế quy trình **đề xuất → đánh giá → phê duyệt → triển khai → giám sát → thay đổi → chấm dứt**.
7. Áp dụng các kiểm soát **field allowlist, tenant isolation, IAM, JIT, logging an toàn, key management, API scopes và egress gates**.
8. Phối hợp với subprocessor khi có **DSAR, rút lựa chọn, hạn chế/xóa dữ liệu, sự cố và khôi phục backup**.
9. Phân biệt **bằng chứng tài liệu** với **bằng chứng kỹ thuật hệ thống đang hoạt động**.
10. Xử lý các trường hợp khó: SDK nhúng, AI model provider, subprocessor nhiều tầng, thay đổi thầm lặng và quyền phản đối.

> **Lưu ý phạm vi pháp lý:** GDPR được dùng như khung tham khảo điển hình cho quan hệ controller–processor–subprocessor. Quy định tại Việt Nam, các nước và lĩnh vực khác có thuật ngữ, điều kiện hợp đồng, chuyển dữ liệu, thông báo và trách nhiệm riêng; phải kiểm tra văn bản hiện hành cho từng hoạt động. Một subprocessor được phê duyệt theo quy trình nội bộ **không tự làm hoạt động xử lý hợp pháp**, và việc không có tên một bên trong danh sách cũng **không tự chứng minh bên đó không xử lý dữ liệu**.

## 2. Subprocessor được hiểu theo hoạt động, không theo tên gọi công ty

Một tổ chức có thể đóng vai trò khác nhau trong các hoạt động:

- Là **processor** khi thực hiện một tác vụ xử lý dữ liệu theo chỉ dẫn của controller.
- Là **controller độc lập** đối với một hoạt động tự xác định mục đích/phương tiện, nếu pháp luật và thực tế cho thấy như vậy.
- Là **subprocessor** khi được một processor khác thuê xử lý dữ liệu cá nhân thuộc chuỗi dịch vụ của controller.
- Là **nhà cung cấp không tham gia xử lý dữ liệu cá nhân trong hoạt động đang xét**, ví dụ cung ứng một loại vật tư không tiếp xúc dữ liệu.

**Tên hợp đồng “vendor”, “partner”, “subcontractor”, “reseller” hoặc “cloud provider” chưa đủ để kết luận vai trò.** Cần xem dữ liệu nào đi qua, ai quyết định mục đích/phương tiện thiết yếu, chỉ dẫn từ ai, ai có quyền truy cập và nhiệm vụ xử lý thực tế.

### 2.1. Ví dụ phân loại

| Tình huống | Khả năng vai trò trong luồng cụ thể | Cần xác minh |
| --- | --- | --- |
| Trường học quyết định mục đích vận hành nền tảng cho học viên | Có thể là controller của hoạt động | Vai trò thực tế và luật áp dụng |
| Công ty nền tảng xử lý hồ sơ theo chỉ dẫn của trường | Có thể là processor | Hợp đồng, quyền quyết định mục đích |
| Nền tảng thuê cloud host lưu hồ sơ của trường | Có thể là subprocessor | Truy cập/lưu/backup và hợp đồng |
| Cloud host thuê dịch vụ hạ tầng phụ để thực hiện cùng chuỗi | Có thể là sub-subprocessor | Chuỗi hợp đồng, quyền, dữ liệu |
| Nền tảng dùng công cụ analytics cho mục đích riêng do mình quyết định | Không tự là subprocessor của trường | Ai là controller của analytics? |
| Người học chủ động chia sẻ hồ sơ với một dịch vụ ngoài qua chức năng riêng | Có thể là controller độc lập/bên nhận khác | Quy trình chuyển, quyền và nghĩa vụ |
| Nhà cung cấp văn phòng phẩm không chạm dữ liệu cá nhân | Không mặc nhiên là subprocessor của luồng dữ liệu | Thực tế có quyền vào hệ thống không? |

Một dịch vụ SaaS có thể là **processor với dữ liệu cung cấp dịch vụ** nhưng **controller độc lập cho một số hoạt động quản trị/tài khoản**. Phải tách các hoạt động và dữ liệu, không chỉ gắn một nhãn duy nhất cho toàn pháp nhân.

### 2.2. Các dấu hiệu kỹ thuật hữu ích nhưng không quyết định toàn bộ

- Có tài khoản dịch vụ hoặc nhân viên nhà cung cấp truy cập hệ thống?
- Có nhận request chứa dữ liệu cá nhân?
- Có lưu, truyền, sửa đổi, xóa, sắp xếp hoặc phân tích dữ liệu?
- Có thể thấy metadata như IP, URL, ID hoặc nội dung log?
- Có được phép dùng dữ liệu cho mục đích thứ cấp?
- Có bên khác thực hiện công việc thay họ?
- Ai quyết định retention và bên nhận?

**Không thể chỉ dùng khả năng xem plaintext để xác định một bên có “xử lý” hay không.** Lưu trữ hoặc truyền dữ liệu đã mã hóa có thể vẫn thuộc hoạt động xử lý dữ liệu cá nhân; vai trò phải đánh giá theo luật và điều kiện thực tế.

## 3. Chuỗi controller → processor → subprocessor

~~~mermaid
flowchart TD
    C[Controller: quyết định mục đích/phương tiện] -->|Hợp đồng xử lý và chỉ dẫn| P[Processor: nền tảng học tập]
    P -->|Hợp đồng và ủy quyền phù hợp| S1[Subprocessor A: cloud hosting]
    P -->|Hợp đồng và ủy quyền phù hợp| S2[Subprocessor B: email delivery]
    P -->|Hợp đồng và ủy quyền phù hợp| S3[Subprocessor C: support tooling]
    S1 -->|Theo chuỗi thầu phụ nếu liên quan| SS[Sub-subprocessor: dịch vụ hạ tầng phụ]
    S2 -->|Theo chuỗi thầu phụ nếu liên quan| SM[Sub-subprocessor: delivery network]
    C -.->|Giám sát, phê duyệt/điều kiện hợp đồng| S1
    C -.->|Giám sát, phê duyệt/điều kiện hợp đồng| S2
    C -.->|Giám sát, phê duyệt/điều kiện hợp đồng| S3
~~~

Trong sơ đồ, mũi tên về nghĩa vụ là **minh họa dòng trách nhiệm/hợp đồng**. Không mặc định controller phải trực tiếp ký hợp đồng với mọi subprocessor; trách nhiệm và điều kiện ủy quyền phụ thuộc hợp đồng và luật.

### 3.1. Chuỗi nghĩa vụ phải được nối tiếp

Nếu processor cam kết rằng dữ liệu chỉ được dùng để gửi email giao dịch, việc processor thuê subprocessor **không được tự biến dữ liệu thành dữ liệu marketing hoặc huấn luyện mô hình ngoài phạm vi**. Điều kiện liên quan cần đi xuống hợp đồng, thiết kế dịch vụ và cấu hình thực tế.

### 3.2. Chuỗi có thể sâu hơn hai tầng

Một subprocessor A có thể dùng subprocessor B để cung cấp hạ tầng. Trách nhiệm quản trị cần xem **chuỗi cho phép thuê lại** và cách các nghĩa vụ cần thiết được chuyển tiếp, không chỉ danh sách tầng một nếu những tầng sau xử lý dữ liệu trong phạm vi.

### 3.3. Không nhầm “truy cập gián tiếp” với “không có rủi ro”

Một nhà cung cấp dùng dashboard quản trị hoặc kênh hỗ trợ từ xa có thể chạm dữ liệu dù không tự sở hữu database. Ngược lại, hệ thống tự động truyền dữ liệu có thể xử lý ở quy mô lớn dù không có nhân viên nào đọc bằng mắt.

## 4. Tại sao tổ chức cần biết subprocessor đang làm gì?

Quản trị subprocessor nhằm tránh các tình trạng:

- **Shadow processing:** một bên mới xử lý dữ liệu nhưng không được đưa vào danh mục.
- **Purpose creep:** bên nhận dùng dữ liệu cho mục đích mới.
- **Data over-sharing:** gửi full profile thay vì vài trường cần thiết.
- **Geographic drift:** thay vùng lưu hoặc truy cập từ nơi khác mà chưa đánh giá.
- **Hidden sub-subprocessors:** chuỗi bên nhận sâu hơn công bố ban đầu.
- **Access creep:** tài khoản nhà cung cấp giữ quyền vĩnh viễn.
- **Retention gap:** dữ liệu bị xóa ở processor nhưng còn ở logs/backup của bên phụ.
- **DSAR failure:** không tìm, sửa, hạn chế hoặc xóa dữ liệu đúng phạm vi.
- **Incident coordination failure:** nhà cung cấp cấp dưới phát hiện sự cố nhưng cấp trên biết quá muộn.
- **Vendor lock-in:** kết thúc hợp đồng không thể trả/xóa dữ liệu theo điều kiện.
- **Policy-to-implementation gap:** DPA nói đúng nhưng SDK/config gửi thêm dữ liệu.
- **Chain transparency gap:** thông báo/bản đồ dữ liệu không còn khớp hoạt động.

Mục tiêu không phải gán nhãn mọi subprocessor là rủi ro cao. Mục tiêu là **biết, giới hạn và giám sát đúng mức** theo loại dữ liệu, tác động, quyền và vai trò thực.

## 5. Nghĩa vụ theo GDPR Điều 28: điểm cần hiểu chính xác

Khi GDPR áp dụng cho quan hệ đang xét, **Điều 28(2)** quy định processor không thuê processor khác nếu chưa có **sự ủy quyền trước bằng văn bản của controller**, có thể **cụ thể** hoặc **chung**. Nếu có ủy quyền chung bằng văn bản, processor phải **thông báo cho controller về những thay đổi dự định liên quan bổ sung hoặc thay thế processors khác**, để controller có cơ hội phản đối thay đổi đó.

**Điều 28(4)** quy định khi processor thuê processor khác thực hiện hoạt động xử lý cụ thể thay mặt controller, **các nghĩa vụ bảo vệ dữ liệu tương đương về cơ bản với những nghĩa vụ trong hợp đồng controller–processor theo Điều 28(3)** phải được đặt lên processor mới bằng hợp đồng hoặc văn bản pháp lý phù hợp; đặc biệt cung cấp bảo đảm đầy đủ về biện pháp kỹ thuật/tổ chức. Nếu processor mới không thực hiện nghĩa vụ, processor ban đầu **tiếp tục chịu trách nhiệm đầy đủ với controller về việc thực hiện nghĩa vụ của processor mới**, theo cấu trúc Điều 28(4).

### 5.1. Những ý nghĩa vận hành

1. **Không tự thêm** bên xử lý phụ ngoài cách được controller ủy quyền theo luật/hợp đồng.
2. Xác định mô hình **specific authorization** hay **general written authorization**.
3. Với ủy quyền chung, có cơ chế **thông báo thay đổi dự định** và **cơ hội phản đối** có hiệu quả.
4. Hợp đồng với subprocessor phải phản ánh nghĩa vụ xử lý dữ liệu cần thiết.
5. Có **bằng chứng về authorization, thông báo, phản hồi, hợp đồng và thực thi**.
6. Processor không thể chỉ nói “mọi lỗi là của subprocessor, chúng tôi hết trách nhiệm” trong quan hệ chịu sự điều chỉnh của Điều 28(4).

### 5.2. Không tự suy ra một deadline cố định cho mọi trường hợp

GDPR Điều 28(2) không quy định một con số ngày báo trước chung cho mọi hợp đồng. Thời gian thông báo, cách phản đối, xử lý phản đối và cơ chế chấm dứt cần được **quy định rõ, khả thi trong hợp đồng và đáp ứng luật áp dụng**. Không tự quảng bá “mặc định 7/15/30 ngày” là tiêu chuẩn pháp lý phổ quát.

### 5.3. Không dùng chấp thuận của controller để bỏ nghĩa vụ khác

Controller ủy quyền cho một subprocessor không tự làm hợp pháp việc mở rộng mục đích, truyền thêm trường nhạy cảm hoặc chuyển quốc tế trái điều kiện. Cần đánh giá đầy đủ **cơ sở, giới hạn mục đích, hợp đồng, biện pháp bảo vệ, minh bạch và chuyển dữ liệu**.

### 5.4. Không áp máy móc Điều 28 cho mọi pháp nhân

Nếu đối tác là một controller độc lập với hoạt động riêng, không thể giải quyết toàn bộ quan hệ bằng phụ lục subprocessor. Phải xác định đúng vai trò, cơ chế tiết lộ và nghĩa vụ tương ứng.

## 6. Specific authorization và general written authorization

| Tiêu chí | Ủy quyền cụ thể | Ủy quyền chung bằng văn bản |
| --- | --- | --- |
| Bản chất | Controller chấp thuận subprocessor cụ thể trước khi giao hoạt động | Controller chấp thuận một cơ chế tổng quát về việc thuê processor khác |
| Khi thêm bên mới | Thường cần chấp thuận cụ thể theo điều kiện đã thỏa thuận | Processor thông báo dự định bổ sung/thay thế, cho cơ hội phản đối theo Điều 28(2) |
| Bằng chứng | Request, due diligence, approval theo bên/hoạt động | Văn bản ủy quyền, danh sách/cơ chế thông báo, lịch sử thay đổi và phản đối |
| Rủi ro governance | Chậm hoặc bỏ sót approval nếu workflow yếu | Thông báo không tới đúng người, không rõ cơ hội phản đối |
| Điểm cần xác minh | Phạm vi chấp thuận có đúng hoạt động? | Cơ chế thông báo và phản đối có thực chất, theo luật/hợp đồng? |

### 6.1. Specific authorization không nhất thiết là thủ tục giấy hàng tháng

Có thể dùng một workflow điện tử có **bằng chứng bằng văn bản, người có thẩm quyền, bên nhận, mục đích, hiệu lực và phiên bản** theo điều kiện hợp lệ. Không nên ngầm hiểu chỉ chữ ký mực mới có giá trị; hình thức cụ thể theo luật/hợp đồng.

### 6.2. General authorization không phải phép bổ sung bí mật

Một khoản hợp đồng cho phép dùng subprocessor chung **không có nghĩa có thể không thông báo những thay đổi dự định** khi Điều 28(2) áp dụng. Cần cơ chế để controller nhận thông tin và có cơ hội phản đối có ý nghĩa.

### 6.3. Objection cần có quy trình thực tế

Nếu controller phản đối, các bên cần biết ai tiếp nhận, thời hạn phản hồi theo hợp đồng, tác động tới dịch vụ, phương án kỹ thuật thay thế và cơ chế xử lý tranh chấp/chấm dứt nếu có. Không nên “đánh dấu đã thông báo” rồi coi phản đối là lỗi hỗ trợ thông thường.

## 7. Mẫu chu trình quản lý subprocessor

~~~mermaid
flowchart TD
    A[Nhu cầu kinh doanh / đề xuất vendor] --> B[Phân loại vai trò và data flow]
    B --> C[Due diligence theo rủi ro]
    C --> D[Kiểm tra hợp đồng / transfer / control]
    D --> E[Authorization / notification theo cơ chế áp dụng]
    E --> F{Đủ điều kiện sử dụng?}
    F -->|Chưa| G[Dừng hoặc thay phương án]
    F -->|Có| H[Onboard giới hạn quyền và dữ liệu]
    H --> I[Test dữ liệu, quyền và đích gửi]
    I --> J[Monitoring và đánh giá định kỳ]
    J --> K{Thay đổi / sự cố / chấm dứt?}
    K -->|Thay đổi| B
    K -->|Sự cố| L[Incident coordination]
    K -->|Chấm dứt| M[Offboarding / return / delete / revoke]
    L --> J
    M --> N[Evidence và closure]
~~~

### 7.1. Các cổng kiểm soát bắt buộc phân biệt

- **Contract gate:** Điều kiện hợp đồng, authorization và trách nhiệm đã đủ?
- **Privacy gate:** Mục đích, tập trường, chủ thể, retention và chuyển dữ liệu có phù hợp?
- **Security gate:** Bảo vệ truy cập, dữ liệu và hệ thống đã kiểm tra?
- **Technical gate:** Tích hợp chỉ gửi/nhận đúng những gì được phê duyệt?
- **Operational gate:** Có owner, cảnh báo, DSAR, incident và offboarding?

Không để việc hợp đồng đã ký tự động bật **production API key** khi chưa kiểm tra dữ liệu thực.

## 8. Bắt đầu bằng sổ hoạt động xử lý và data flow

Để xác định một công ty có là subprocessor trong hoạt động nào, cần biết **nguồn, loại dữ liệu, mục đích, hệ thống, người nhận và vòng đời**.

~~~mermaid
flowchart LR
    U[Người học] --> A[Ứng dụng]
    A --> P[Processor: nền tảng]
    P --> C1[Subprocessor: cloud/database]
    P --> C2[Subprocessor: transactional email]
    P --> C3[Subprocessor: ticket support]
    P --> C4[Subprocessor: error monitoring]
    C2 --> C5[Sub-subprocessor: mail infrastructure]
    C3 --> C6[Sub-subprocessor: hosting]
    C1 --> C7[Backup/location khác]
    C4 --> C8[Log and retention store]
~~~

### 8.1. Mỗi cạnh phải có metadata

Không đủ để vẽ “Platform → Cloud”. Cần biết:

- Dữ liệu nào hoặc loại dữ liệu nào đi qua?
- Hoạt động xử lý cụ thể gì?
- Principal nào gửi/nhận, trong bối cảnh nào?
- Có định danh trực tiếp, gián tiếp hoặc dữ liệu nhạy cảm không?
- Bên nhận ở đâu, ai có thể hỗ trợ từ xa?
- Có subprocessor tiếp theo?
- Điều kiện/ủy quyền nào cho phép luồng này?
- Quyền/xóa/hạn chế được thực hiện qua đâu?
- Bằng chứng vận hành nào chứng minh?

### 8.2. Mũi tên chỉ dữ liệu cá nhân, không chỉ tiền

Một công ty do vendor thuê để thiết kế logo nhưng không tiếp cận dữ liệu cá nhân của khách hàng thường **không phải subprocessor của chính luồng dữ liệu đó**. Một công cụ APM miễn phí nhận stacktrace chứa email lại có thể tham gia xử lý dữ liệu cá nhân dù không có hóa đơn đáng kể.

### 8.3. Lập bản đồ theo phiên bản

Kiến trúc thay đổi với SDK, khu vực cloud, dịch vụ support, AI và hợp đồng. Bản đồ cần **owner, lần xác minh, thời điểm cập nhật và trigger thay đổi**, không phải sơ đồ cố định lưu một lần.

## 9. Danh mục subprocessor tối thiểu cần có

| Trường quản trị | Câu hỏi cần trả lời |
| --- | --- |
| Subprocessor ID và pháp nhân | Bên nào thực hiện hoạt động? |
| Parent processor | Được ai thuê ở tầng nào? |
| Dịch vụ và mục đích | Xử lý dữ liệu để làm gì? |
| Nhóm dữ liệu | Liên hệ, tiến độ, log, hỗ trợ, dữ liệu nhạy cảm? |
| Subject categories | Học viên, giáo viên, trẻ em, nhân viên? |
| Access model | Lưu trữ, truyền, xem plaintext, hỗ trợ từ xa? |
| Dòng dữ liệu | First-party→processor→subprocessor→tầng tiếp theo |
| Locations | Vùng lưu, backup, hỗ trợ, remote access |
| Authorization | Specific/general, văn bản, phạm vi và hiệu lực |
| DPA/contract version | Văn bản nào ràng buộc, điều khoản flow-down |
| Security assurances | Đánh giá nào và giới hạn đánh giá |
| Transfer mechanism | Điều kiện chuyển quốc tế khi áp dụng |
| Retention/deletion | Lịch và cơ chế return/delete, backups |
| Rights support | API/quy trình hỗ trợ DSAR, hạn chế, xóa |
| Incident process | Contact, cách thông báo và phối hợp |
| Owner | Business/data owner và vendor manager |
| Criticality/risk | Mức tổn hại và độ phụ thuộc dịch vụ |
| Status | Proposed, authorized, active, suspended, offboarded |
| Change history | Bổ sung, thay thế, region/subprocessor mới |
| Last review/next trigger | Bằng chứng còn mới đến đâu |

### 9.1. Không giữ raw dữ liệu cá nhân trong danh mục

Sổ quản trị chỉ cần **nhóm dữ liệu, subject categories, field names, data-flow IDs và tham chiếu bảo mật**. Không tạo một bảng chứa thông tin sức khỏe hoặc danh sách email học viên chỉ để chứng minh đã kiểm tra vendor.

### 9.2. Một pháp nhân có nhiều service cần nhiều record theo hoạt động

Cùng một nhà cung cấp cloud cung cấp object storage và session replay là hai luồng khác nhau về dữ liệu, mục đích, thời hạn và quyền. Có thể liên kết chung entity ID nhưng phải **phân tách phạm vi xử lý**.

## 10. Data flow record mẫu cho một subprocessor

~~~yaml
# Mẫu minh họa, không là hồ sơ đã phê duyệt.
record_id: SUBPROC-EMAIL-01
controller_context: customer_school_as_assessed
parent_processor: learning_platform
subprocessor:
  legal_entity: example_email_provider
  service: transactional_delivery
  role_assessment: processor_under_parent_in_this_activity
purpose: send_approved_course_notifications
data_subject_categories:
  - enrolled_learners
allowed_data_fields:
  - approved_email_destination
  - approved_template_identifier
  - minimal_template_variables
forbidden_data_fields:
  - learning_grades
  - health_information
  - raw_support_messages
  - persistent_device_identifier
  - authentication_secrets
data_flows:
  source: platform_email_gateway
  destination: provider_approved_api
  downstream: must_be_disclosed_and_reviewed
locations:
  processing: to_be_verified
  support_access: to_be_verified
  backups: to_be_verified
authorization:
  model: general_or_specific_as_contract
  evidence_ref: approved_document_reference
contract:
  dpa_ref: signed_or_approved_reference
  flow_down_verified: pending_legal_review
  transfer_assessment: pending_if_applicable
security:
  credential_scope: send_approved_messages_only
  payload_allowlist: enabled_when_implemented
  audit: metadata_only
rights:
  deletion_and_access_process: documented_if_applicable
retention:
  at_recipient: approved_schedule_required
change_triggers:
  - new_data_field
  - new_subprocessor
  - new_country_or_remote_access
  - new_purpose
  - new_retention
  - incident
lifecycle_status: proposed_not_active
owners:
  business: product_data_owner
  technical: integrations_engineering
  privacy: privacy_team_review_role
~~~

Các giá trị **pending** hoặc **to_be_verified** là **khoảng trống cần giải quyết**, không được biến thành trường mặc định “đã đáp ứng”. Khi phạm vi chưa rõ, ưu tiên chưa mở dữ liệu thật.

## 11. Xác định những vendor nào cần đánh giá như subprocessor

Nhóm thường bị bỏ sót:

1. Cloud database, compute, object storage, backup và CDN.
2. Email/SMS/push notification provider.
3. Log/APM/error tracking và session replay.
4. Support ticketing, remote access và customer success tooling.
5. Payment processing theo vai trò thực tế từng hoạt động.
6. OCR, media processing, transcription hoặc video hosting.
7. AI model APIs, embedding, vector search và data annotation.
8. Data warehouse, ETL, BI và conversion tracking.
9. Identity services và MFA providers.
10. Fraud detection, anti-abuse và risk scoring services.
11. Backup restoration, incident response contractors.
12. Software maintenance contractors có quyền production.
13. External storage/collaboration tools được tự động đồng bộ dữ liệu.
14. Sub-subprocessors của các dịch vụ trên khi có liên quan.
15. Các đơn vị liên kết (affiliate) tham gia xử lý thuộc chuỗi.

### 11.1. Thanh toán không phải lúc nào cũng cùng vai trò

Một payment provider có thể là controller độc lập cho một số nghĩa vụ/phương tiện của họ hoặc xử lý thay mặt trong hoạt động khác. Đừng tự đưa mọi đối tác thanh toán vào subprocessor register mà không **role assessment**.

### 11.2. Dịch vụ chống gian lận không mặc nhiên miễn privacy

Xử lý vì bảo mật có thể có căn cứ/điều kiện khác marketing, nhưng vẫn cần **tối thiểu hóa, quyền, retention, bên nhận và đánh giá tác động** phù hợp.

### 11.3. Kể cả log metadata cũng có thể là dữ liệu cá nhân

IP, request ID liên kết, route có user ID, email trong query và session traces có thể cho phép nhận dạng. Không loại APM provider khỏi danh mục chỉ vì “không gửi bảng customers”.

## 12. Phân loại mức rủi ro subprocessor

Không phải tất cả các subprocessor cần cùng mức kiểm tra. Phân loại theo **tác động với cá nhân và khả năng mất kiểm soát dữ liệu**, không chỉ giá trị hợp đồng.

| Yếu tố | Thấp hơn khi | Cao hơn khi |
| --- | --- | --- |
| Loại dữ liệu | Dữ liệu kỹ thuật tổng hợp, không thể nhận dạng hợp lý | Dữ liệu nhạy cảm, trẻ em, chat riêng tư |
| Quy mô | Số lượng giới hạn | Rất nhiều cá nhân, nhiều tenant |
| Khả năng liên kết | ID ngắn hạn, purpose-scoped | ID toàn cục, raw dữ liệu từ nhiều nguồn |
| Truy cập | Mã hóa/quyền kiểm soát, ít nhân sự cần | Plaintext, quyền hỗ trợ rộng và thường xuyên |
| Mục đích | Tác vụ hẹp, minh bạch | Profiling/suy diễn, mục đích thứ cấp |
| Chuỗi cung ứng | Ít tầng, dễ xác minh | Nhiều tầng, khó truy vết |
| Vị trí | Được đánh giá và có bảo vệ phù hợp | Vùng/remote access chưa rõ, chuyển phức tạp |
| Vòng đời | Xóa và chứng minh theo lịch | Dữ liệu nằm ở log/backup không kiểm soát |
| Khả năng thay thế | Có kế hoạch chuyển và hủy dữ liệu | Vendor lock-in cao |
| Quyền & incident | Hỗ trợ nhanh, có bằng chứng | Không có contact/process, khó điều phối |
| Lịch sử vấn đề | Có khắc phục, thông tin cập nhật | Sai lệch lặp hoặc không minh bạch |

### 12.1. Rủi ro lớn không đồng nghĩa chắc chắn cấm

Có thể có hoạt động cần thiết với dữ liệu nhạy cảm được xử lý bởi đối tác có kiểm soát và điều kiện phù hợp. Đánh giá cần **tính cần thiết, biện pháp, rủi ro còn lại, vai trò và khả năng đáp ứng luật**. Nhưng nếu không đủ điều kiện bắt buộc, không thể thay bằng điểm xếp hạng đẹp.

### 12.2. Tránh “điểm trung bình” che thiếu sót bắt buộc

Một nhà cung cấp có 95% checklist PASS nhưng **không có ủy quyền theo mô hình luật áp dụng** hoặc **gửi dữ liệu sức khỏe cho mục đích độc lập không được phép** có thể vẫn phải dừng. Phân biệt **mandatory gates** với các điểm đánh giá tối ưu.

## 13. Due diligence trước khi thêm subprocessor

Một quy trình due diligence có thể chia thành các nhóm:

| Nhóm | Nội dung hỏi/kiểm tra |
| --- | --- |
| Vai trò và mục đích | Xử lý thay ai, theo chỉ dẫn nào? Có mục đích riêng? |
| Nhóm dữ liệu và scope | Nhận field nào, của những ai, từ nguồn nào? |
| Chuỗi thầu phụ | Danh sách, chức năng, thông báo thay đổi, flow-down |
| Kiểm soát bảo mật | Xác thực, phân quyền, mã hóa, log, backup, giám sát |
| Khả năng cô lập | Tenant isolation, support access, sandbox/production |
| Vị trí và chuyển dữ liệu | Lưu, remote access, DR, subprocessor location |
| Retention & deletion | TTL, return/delete, logs, backup, bằng chứng |
| Rights support | Hỗ trợ tìm, xuất, sửa, xóa, hạn chế theo điều kiện |
| Incident response | Cách phát hiện, thông báo, điều tra, khắc phục |
| Contract | Nghĩa vụ DPA/flow-down, audit/info, chấm dứt |
| Chứng cứ độc lập | Báo cáo kiểm toán/chứng nhận có phạm vi phù hợp |
| Khả năng vận hành | Owner, contact, SLA hợp đồng, khả năng thay thế |

### 13.1. Câu hỏi “ai thấy dữ liệu?” phải hỏi theo vai trò nhân sự

Một service có thể lưu ở vùng A nhưng nhân viên support từ vùng B được quyền remote access. Chỉ biết **data center region** chưa đủ mô tả luồng dữ liệu và các điều kiện chuyển/tiếp cận.

### 13.2. Bảo đảm dữ liệu không dùng cho mục đích thứ cấp

Hỏi rõ: Bên nhận có dùng payload cho **analytics riêng, advertising, AI training, product improvement hoặc kết hợp với dữ liệu khách hàng khác** không? Câu trả lời cần khớp vai trò, hợp đồng, cấu hình và kiểm thử, không chỉ một khẩu hiệu marketing.

### 13.3. Khả năng cung cấp tài liệu không bằng hiệu quả thực tế

Bản SOC 2, chứng nhận ISO 27001 hoặc chính sách nội bộ có thể hỗ trợ đánh giá nhưng phải xem **scope, thời kỳ, exceptions, hệ thống và controls đang áp dụng cho luồng dữ liệu này**. Chúng không tự chứng minh chấp thuận controller, mục đích hợp lệ hoặc retention đúng.

## 14. Các mức bằng chứng và cách đọc

| Bằng chứng | Có thể chứng minh | Chưa đủ để kết luận |
| --- | --- | --- |
| Chính sách công khai | Cam kết của vendor | Cấu hình cụ thể tài khoản khách hàng |
| Subprocessor list | Danh sách vendor công bố | Danh sách đầy đủ của flow thực tế nếu không đối chiếu |
| DPA đã ký | Nghĩa vụ theo văn bản | Control kỹ thuật đang chạy đúng |
| Third-party audit | Một phạm vi controls tại thời kỳ cụ thể | Mọi hệ thống, địa điểm, dữ liệu/điều kiện pháp lý |
| Pen-test summary | Một số kiểm thử kỹ thuật | Không lộ PII ở logs/SDK |
| Encryption architecture | Khả năng bảo vệ theo thiết kế | Bên nào có khóa và plaintext access |
| Network payload test | Dữ liệu trên tuyến đã kiểm | Server-to-server/backup ngoài tuyến |
| Retention/deletion report | Hoạt động job hoặc xác nhận | Mọi bản sao đã xử lý nếu scope không rõ |
| Incident response drill | Khả năng phối hợp giả lập | Phản ứng chắc chắn ở mọi sự cố |
| Authorization/change log | Quy trình duyệt/thông báo | Dữ liệu không bị chia sẻ ngoài phạm vi nếu thiếu kiểm tra kỹ thuật |

### 14.1. Đánh giá độ mới

Một báo cáo kiểm toán từ năm trước có thể không phản ánh **SDK mới, subprocessor mới, đội hỗ trợ mới hoặc vùng xử lý mới**. Cần trigger đánh giá lại dựa trên thay đổi, không chỉ chu kỳ cố định.

### 14.2. Báo cáo bị che nhiều thông tin không mặc nhiên vô dụng

Một số nhà cung cấp chỉ cho xem báo cáo dưới NDA. Có thể đánh giá bằng **mục tiêu kiểm soát, phạm vi, kết quả, ngoại lệ và các biện pháp bù trừ**, nhưng cần ghi rõ điều chưa thể xác minh. Không tự đánh dấu PASS khi chứng cứ không có.

## 15. Hợp đồng subprocessor: “flow-down” nghĩa vụ như thế nào?

Nếu processor có nghĩa vụ xử lý dữ liệu theo chỉ dẫn của controller, việc thuê subprocessor cần đưa **nghĩa vụ bảo vệ dữ liệu tương đương, phù hợp với hoạt động được giao** xuống chuỗi như luật/hợp đồng yêu cầu.

Những nội dung thường cần pháp lý và vendor owner xem:

1. Mục đích, bản chất, thời gian và phạm vi hoạt động xử lý.
2. Loại dữ liệu cá nhân và nhóm chủ thể liên quan.
3. Chỉ xử lý theo chỉ dẫn hợp lệ được quy định; giới hạn dùng thứ cấp.
4. Bảo mật của người được phép xử lý.
5. Biện pháp kỹ thuật/tổ chức thích hợp theo rủi ro.
6. Điều kiện thuê thêm subprocessor tiếp theo.
7. Hỗ trợ quyền của chủ thể dữ liệu.
8. Hỗ trợ đánh giá an toàn, thông báo sự cố và DPIA khi phù hợp.
9. Hỗ trợ cung cấp thông tin/chứng cứ hoặc kiểm toán theo luật/hợp đồng.
10. Trả lại/xóa dữ liệu khi kết thúc dịch vụ, xét nghĩa vụ giữ hợp lệ.
11. Vị trí/chuyển dữ liệu và các biện pháp theo luật khi áp dụng.
12. Trách nhiệm, thông báo, khắc phục và liên hệ khẩn cấp.
13. Quy trình thay đổi và kết thúc/thoát dịch vụ.
14. Cách giải quyết mâu thuẫn giữa điều khoản chuỗi cấp dưới và cam kết cấp trên.

### 15.1. “Same data protection obligations” không có nghĩa copy hợp đồng nguyên xi

Hoạt động cấp dưới có thể khác về dịch vụ và hạ tầng. Nghĩa vụ cần có hiệu lực bảo vệ tương đương, thích ứng với phạm vi để processor có thể đáp ứng cam kết với controller. Việc áp dụng Điều 28(4) phải được luật sư/hợp đồng đánh giá, không chỉ đối chiếu tiêu đề điều khoản.

### 15.2. Không dùng điều khoản “chúng tôi toàn quyền dùng mọi nhà cung cấp”

Một điều khoản quá rộng, không có cơ chế chấp thuận/thông báo phù hợp hoặc thiếu giới hạn dữ liệu có thể không đáp ứng yêu cầu quan hệ đang áp dụng. Cần liên kết **authorization model, danh sách, chức năng, thay đổi và quyền phản đối**.

### 15.3. Flow-down phải tới sub-subprocessors

Nếu subprocessor thuê bên xử lý phụ tiếp theo, hợp đồng cấp dưới cần giữ những nghĩa vụ cần thiết xuyên chuỗi. Processor nên có **khả năng truy vết và cam kết cơ chế kiểm soát việc thuê lại**, thay vì dừng trách nhiệm ở tầng một.

## 16. Một mẫu yêu cầu trước khi thuê mới subprocessor

~~~yaml
# Ví dụ request nội bộ, không là chứng nhận/phê duyệt.
request_id: SUBREQ-2026-041
requested_by: platform_integrations
parent_processor: learning_platform
proposed_subprocessor: provider_example
service: document_text_extraction
business_need: extract_text_for_accessibility_feature
purpose_id: approved_accessibility_support
data:
  categories:
    - learner_uploaded_documents
  possible_sensitive_content: true
  subject_scope: selected_users_only
proposed_fields:
  - necessary_document_content
  - scoped_request_identifier
not_proposed:
  - complete_learner_profile
  - marketing_identifiers
  - unrelated_chat_history
processing:
  destinations: to_be_verified
  remote_access_locations: to_be_verified
  subprocessors_below: to_be_verified
  retention_and_logs: to_be_verified
controller_authorization:
  model: check_current_dpa
  notification_or_specific_approval: required_before_activation
checks:
  necessity: pending
  security: pending
  contract_flow_down: pending
  international_transfer: pending_if_applicable
  rights_support: pending
  incident_contact: pending
implementation:
  strict_payload_contract: planned
  tenant_scope: required
  test_with_synthetic_documents: required
  feature_flag: disabled_until_approved
risk_owner: responsible_data_owner
status: proposed
~~~

### 16.1. Mẫu nên phân biệt “thiếu dữ liệu” với “không có”

Nếu không biết khu vực support, ghi **UNKNOWN/pending**, không ghi “none”. Một câu trả lời rỗng của vendor không thể xem là chứng minh không có subprocessor cấp dưới.

### 16.2. Không thu tài liệu người học thật để làm due diligence

Có thể dùng **mẫu giả, dữ liệu tổng hợp và hợp đồng**, tránh chuyển dữ liệu nhạy cảm thật sang vendor chưa được duyệt chỉ để thử tính năng.

## 17. Danh sách subprocessor công khai và hồ sơ nội bộ

Nhiều nhà cung cấp duy trì trang danh sách subprocessor. Tổ chức có thể cần **bản dùng cho thông báo/khách hàng** và **register nội bộ** chi tiết hơn.

### 17.1. Danh sách công khai nên đủ hiểu

Những mục có thể hữu ích:

- Tên pháp nhân.
- Chức năng/dịch vụ.
- Nhóm hoạt động xử lý.
- Khu vực xử lý theo phạm vi đã được kiểm chứng.
- Cách đăng ký nhận thông báo thay đổi.
- Ngày cập nhật và liên hệ phản đối theo cơ chế hợp đồng.

Không buộc mỗi bản công khai tiết lộ secrets, cấu hình nhạy cảm hoặc thông tin không cần, nhưng danh sách phải **trung thực và đủ phục vụ nghĩa vụ minh bạch/ủy quyền áp dụng**.

### 17.2. Register nội bộ cần thêm gì?

Contract ID, dữ liệu và quyền thực, sub-subprocessor, owner, kết quả due diligence, gaps, incidents, retention, transfers, thử nghiệm payload và evidence. Không dùng trang marketing của vendor làm nguồn sự thật duy nhất cho data flow.

### 17.3. Đồng bộ hai phiên bản

Nếu register nội bộ đã có một vendor mới nhưng trang thay đổi cho controller chưa cập nhật, đó là **gap governance**. Cần quy trình đánh dấu proposal chưa active, công bố/thông báo theo luật/hợp đồng rồi chỉ mở luồng khi đủ điều kiện.

## 18. Thông báo thay đổi: controller phải thực sự có cơ hội biết và phản đối

Quản trị thay đổi subprocessor có hai hướng:

- **Processor → controller:** bên xử lý thông báo dự định thêm/thay thế bên xử lý phụ theo cơ chế luật/hợp đồng.
- **Subprocessor → processor:** bên xử lý phụ thông báo thay đổi chuỗi bên dưới, vùng xử lý hoặc chức năng ảnh hưởng cam kết.

### 18.1. Nội dung thông báo nên đủ cho đánh giá

| Thông tin | Lý do |
| --- | --- |
| Bên được thêm/thay | Biết pháp nhân cụ thể |
| Chức năng và purpose | Biết loại xử lý mới |
| Dữ liệu/nhóm chủ thể | Biết ảnh hưởng tới ai |
| Vị trí và chuyển | Đánh giá điều kiện địa lý |
| Ngày dự kiến hiệu lực | Có thời gian phản đối/chuẩn bị |
| Sub-subprocessor liên quan | Kiểm soát chuỗi |
| Biện pháp bảo vệ | Đánh giá tương xứng |
| Contract/DPA thay đổi | Biết nghĩa vụ thay đổi |
| Kênh/phương thức phản đối | Quyền phản đối có ý nghĩa |
| Liên hệ/owner | Tổ chức phối hợp xử lý |
| Tác động khi phản đối | Lựa chọn thay thế hoặc phương án hợp đồng |

### 18.2. “Đã sửa trang web” chưa chắc là cơ chế thông báo đủ

Phải xem **hợp đồng quy định phương thức nào**, controller có đăng ký/có được gửi đúng đầu mối không, thời điểm thông báo có trước thay đổi dự định không và có kênh phản đối thực tế. Đừng mặc định một website im lặng đáp ứng mọi trường hợp.

### 18.3. Không áp đặt một thời hạn thông báo tưởng tượng

Khi không có thời hạn cụ thể trong đầu vào/hợp đồng/luật, ghi **theo điều kiện đã thỏa thuận và đủ cho cơ hội phản đối**, không tự gán con số được gọi là “quy định GDPR”.

## 19. Vòng đời một thay đổi subprocessor

~~~mermaid
sequenceDiagram
    participant SP as Subprocessor
    participant P as Processor
    participant C as Controller
    participant T as Technical owner
    SP->>P: Thông báo dự định thay đổi/thêm tầng dưới
    P->>P: Xác định ảnh hưởng, legal và security review
    P->>C: Thông báo/đề nghị chấp thuận theo cơ chế áp dụng
    C->>C: Đánh giá và phản hồi/ phản đối nếu cần
    alt Không đáp ứng điều kiện/ phản đối chưa xử lý
        P->>T: Không kích hoạt luồng mới
        P->>C: Trao đổi phương án thay thế
    else Đủ điều kiện theo cơ chế hợp lệ
        P->>T: Cập nhật hợp đồng, quyền, schema, region, monitoring
        T->>T: Kiểm thử bằng dữ liệu tổng hợp
        T->>P: Evidence và phiên bản triển khai
        P->>C: Ghi nhận trạng thái và điều kiện đã đáp ứng
    end
~~~

### 19.1. Đừng kích hoạt trước rồi mới xin duyệt

Một SDK mới có thể tự gọi endpoint của nhà cung cấp ngay khi package được deploy. Nếu approval/notification chưa xong, luồng đã hình thành. Cần **feature flag, egress allowlist, credentials chưa cấp và release gate**.

### 19.2. Đảm bảo thay thế không làm rơi nghĩa vụ với bên cũ

Khi đổi cloud/log/email processor, cần xử lý **return/delete dữ liệu cũ, cache, queue, backups, access revocation và incident contact**. Một dịch vụ bị gỡ khỏi code chưa chắc đã dừng lưu giữ dữ liệu.

### 19.3. Thay vùng xử lý có thể quan trọng ngang thay pháp nhân

Ngay cả khi giữ cùng subprocessor, thay data center/remote access/location hoặc model-provider policy có thể ảnh hưởng các điều kiện đang áp dụng. Cần xem **trigger contract** thay vì chỉ theo dõi tên công ty.

## 20. Controller phản đối subprocessor mới: xử lý thế nào?

Một học viện thuê nền tảng có thể phản đối việc nhà cung cấp gửi dữ liệu học viên tới một nhà cung cấp mới ở khu vực chưa được chấp nhận theo thỏa thuận hoặc do rủi ro.

### 20.1. Quy trình đề xuất

1. Nhận và ghi rõ phản đối theo đúng hợp đồng/kênh.
2. Đối chiếu **subprocessor, luồng, trường dữ liệu và ngày dự kiến**.
3. Không tự chuyển dữ liệu liên quan nếu chưa đáp ứng điều kiện bắt buộc.
4. Trao đổi về lý do, biện pháp giảm rủi ro hoặc phương án thay thế.
5. Xem có thể **không dùng subprocessor cho controller đó** bằng vùng/service riêng hay không.
6. Xem khả năng cấu hình **opt-out hoặc chuyển nhà cung cấp** mà không phá dữ liệu và quyền.
7. Nếu không giải quyết được, áp dụng cơ chế hợp đồng và luật cho tranh chấp, dịch vụ và chấm dứt.
8. Lưu bằng chứng về quyết định, hệ thống áp dụng và quyền dữ liệu.

### 20.2. Không giả định “không trả lời = đồng ý” trong mọi mô hình

Cơ chế phản hồi theo ủy quyền chung phải xem **hợp đồng, luật và cách bảo đảm cơ hội phản đối**. Không tự đặt quy tắc im lặng là chấp thuận để né sự thay đổi đáng kể, đặc biệt khi có dữ liệu nhạy cảm/khách hàng bị ảnh hưởng.

### 20.3. Không nhầm phản đối subprocessor với quyền phản đối xử lý của cá nhân

Quyền controller phản đối thay đổi bên xử lý phụ theo cơ chế hợp đồng/Điều 28 **khác với** quyền phản đối một số hoạt động xử lý của data subject theo pháp luật. Cần quy trình riêng dù có thể liên quan cùng dữ liệu.

## 21. Quản trị chuyển dữ liệu quốc tế qua chuỗi subprocessor

Một processor và subprocessor có thể ở các nước khác nhau, hoặc dữ liệu được lưu một nơi nhưng support từ nơi khác.

### 21.1. Phải xác định những điểm có thể liên quan đến chuyển dữ liệu

- Nơi lưu chính và backup.
- Nơi nhân viên được phép truy cập từ xa.
- Điểm xử lý log/APM, session replay và error reports.
- Khu vực của AI model/training/inference khi có.
- Sub-subprocessors và CDN/DR sites.
- Nơi cấp phát/support của credentials và dữ liệu phục vụ điều tra.
- Các kênh export/văn phòng/công cụ hỗ trợ.
- Mô hình vai trò pháp lý của mỗi bên và luồng chuyển.

### 21.2. Đánh giá đúng cơ chế pháp luật

Trong các trường hợp GDPR Chương V áp dụng, cần xem cơ chế chuyển thích hợp, chẳng hạn **quyết định adequacy hoặc safeguards phù hợp**, các điều kiện hợp đồng tiêu chuẩn khi thích hợp, và đánh giá/biện pháp cần thiết trong bối cảnh cụ thể. Không mặc định có DPA nghĩa là đáp ứng đủ điều kiện chuyển quốc tế.

### 21.3. Không gọi mọi request xuyên mạng là “cross-border transfer” một cách máy móc

Việc xác định có thuộc cơ chế chuyển quốc tế theo luật áp dụng phụ thuộc **các bên, vai trò và tình huống cụ thể**, không chỉ IP hoặc hostname. Mặt khác, chỉ nhìn domain nội địa không đủ chứng minh không có truy cập/chuyển quốc tế qua vendor.

### 21.4. Dữ liệu mã hóa không mặc nhiên giải quyết mọi điều kiện

Cần xem **bên nào có khóa, có quyền đọc plaintext, mô hình mã hóa, cách truy cập support và khả năng khôi phục**. Pseudonymization, encryption và location controls là các biện pháp hữu ích, không thay đánh giá chuyển dữ liệu và mục đích.

## 22. Kiểm soát chia sẻ tối thiểu cho subprocessor

Một subprocessor được phép xử lý một tác vụ không có nghĩa họ cần **tất cả dữ liệu mà processor đang giữ**.

### 22.1. Những lớp giới hạn

| Lớp | Ví dụ |
| --- | --- |
| Mục đích | Chỉ gửi email giao dịch, không marketing khác |
| Chủ thể | Chỉ người học cần gửi thông báo |
| Tenant | Chỉ trường/tổ chức trong phạm vi dịch vụ |
| Trường | Email và template, không điểm hay sức khỏe |
| Độ chính xác | Thời gian học dạng hiển thị, không timestamp mili giây |
| Thời điểm | Chỉ khi trigger được duyệt |
| Tần suất | Không gửi cả clickstream mỗi giây nếu không cần |
| Recipient | Endpoint/vendor đã được ủy quyền |
| Action | Send, not bulk-read all profiles |
| Retention | Lịch lưu theo mục đích và hợp đồng |
| Downstream | Chỉ sub-subprocessor được phép cho hoạt động |
| Evidence | Field paths/metadata thay raw profile |

### 22.2. Ví dụ email provider

~~~json
{
  "recipient_address": "learner041@example.invalid",
  "template_id": "approved_lesson_reminder",
  "variables": {
    "display_time": "Thứ Hai, 09:00"
  }
}
~~~

Không tự gửi **email, tên đầy đủ, điểm, chẩn đoán hỗ trợ, lịch sử bài và marketing segments** trừ khi từng trường thật sự cần và đã được đánh giá cho mục đích.

### 22.3. Giảm dữ liệu tại nguồn

Ưu tiên **server-side projection/DTO riêng cho từng vendor**, strict schema, egress check và không serialize full ORM object. Tránh đẩy dữ liệu thừa vào vendor rồi yêu cầu họ tự lọc, vì dữ liệu đã có thể đi qua logs và backups.

### 22.4. Giới hạn metadata

Dù payload ít field, bên nhận có thể thấy IP, header, URL, token, user agent hoặc referrer. Cần xem **trường do SDK/vendor tự bổ sung**; không coi request body là toàn bộ dữ liệu bên nhận xử lý.

## 23. Quản trị quyền truy cập và danh tính của subprocessor

Một nhà cung cấp không nên có quyền đọc toàn bộ production database chỉ để hỗ trợ một ticket.

### 23.1. Những biện pháp gợi ý

- Workload identity/API key riêng cho từng dịch vụ và purpose.
- Endpoint/action/tenant/data scope giới hạn.
- MFA hoặc xác thực phù hợp cho nhân sự support có quyền.
- **Just-in-time** và quyền có hạn cho truy cập nhạy cảm.
- Không dùng chung tài khoản admin giữa nhân sự và nhiều vendor.
- Thu hồi quyền khi kết thúc case/hợp đồng.
- Logging/audit **không chứa raw dữ liệu nhạy cảm không cần**.
- Kiểm soát truy cập từ xa và phân vùng môi trường.
- Rate limit và cảnh báo export bất thường.
- Review quyền khi nhân sự vendor thay đổi.
- Chặn truy cập vào DSAR/retention/legal hold ngoài nhiệm vụ.

### 23.2. Zero trust không chỉ là “đã có VPN”

Một kết nối mạng riêng hoặc IP allowlist không tự quyết được người gọi có quyền **đọc dữ liệu của tenant nào và mục đích gì**. Cần authorization phía ứng dụng/dataset.

### 23.3. SoD khi cho vendor truy cập dữ liệu nhạy cảm

Người yêu cầu truy cập, người phê duyệt scope và người thực thi có thể cần phân vai theo rủi ro. Tổ chức nhỏ có thể sử dụng **biện pháp bù trừ và hậu kiểm độc lập** khi không đủ người, thay vì bỏ kiểm soát.

## 24. Logging, telemetry và dữ liệu tình cờ tới subprocessor

Một APM/error tracker có thể nhận dữ liệu cá nhân qua **stacktrace, URL query, request body, tracing baggage, session replay hoặc crash report** mà đội sản phẩm không chủ động xem là chia sẻ.

### 24.1. Test dữ liệu thực, không chỉ xem mô tả SDK

Các ca cần thử với tài khoản giả:

1. First page load, trước khi chọn mục đích tùy chọn khi liên quan.
2. Gửi form chứa marker giả nhạy cảm.
3. Kích hoạt validation error hoặc crash thử.
4. Bật/tắt feature flag, cập nhật SDK.
5. Đăng xuất/chuyển tài khoản.
6. Thử offline/retry/background events.
7. Xem request trực tiếp tới vendor và server-to-server.
8. Kiểm tra workspace thử nhận trường nào.
9. So contract với metadata vendor tự bổ sung.
10. Ghi khoảng trống quan sát của production và subprocessor tầng sau.

### 24.2. Tránh đẩy dữ liệu thật vào công cụ test chưa duyệt

Dùng email miền **example.invalid**, token giả, hồ sơ tổng hợp và endpoint test. Tệp HAR/capture có thể chứa cookie thật của môi trường; bảo vệ và giảm nhạy cảm trước khi gửi reviewer.

### 24.3. Không chỉ bật “redact PII” mặc định rồi kết luận đủ

Bộ lọc có thể bỏ sót **free text, nhãn suy diễn, tên khóa học nhạy cảm, ID gián tiếp và dữ liệu trong nested object**. Cần source-side allowlist và kiểm thử payload với dữ liệu giả lập.

## 25. Subprocessor trong dịch vụ AI và model providers

Sử dụng AI có thể tạo thêm lớp bên nhận: model API, vector database, logging/monitoring, moderation, retrieval, GPU infrastructure và các đối tác hỗ trợ. Một model provider có thể giữ vai trò khác nhau tùy hợp đồng/hoạt động.

### 25.1. Những câu hỏi cốt lõi

- Model provider là processor/subprocessor cho **inference**, hay có mục đích riêng?
- Dữ liệu nào vào prompt và context: câu hỏi, lịch sử chat, hồ sơ, dữ liệu người khác?
- Nhà cung cấp có giữ request/output, dùng cho safety monitoring hoặc training theo điều kiện nào?
- Có subprocessor cloud/GPU/log/moderation nào?
- Dữ liệu được xử lý/được support từ những địa điểm nào?
- Retrieval có chặn cross-tenant và dữ liệu ngoài quyền **trước prompt** không?
- Có embeddings, features hoặc output suy diễn về cá nhân không?
- Retention, delete và DSAR được hỗ trợ ra sao?
- Có khả năng chuyển sang phương án ít dữ liệu hoặc xử lý nội bộ không?

### 25.2. Gửi toàn bộ chat để gợi ý một bài học thường là dấu hiệu cần xem lại

Nếu người dùng hỏi “bài tiếp theo là gì?”, có thể đủ dữ liệu về **bài đã hoàn thành và mục tiêu học**. Không nên gửi **toàn bộ hồ sơ, ghi chú sức khỏe hay chat support** chỉ vì model API cho phép.

### 25.3. Training khác inference

Một dịch vụ dùng dữ liệu để **trả lời request hiện tại** khác với **dùng dữ liệu cải tiến mô hình chung**. Cần xác định purpose, role, căn cứ, hợp đồng, cấu hình và quyền của chủ thể riêng; không suy từ quảng cáo vendor.

### 25.4. Retrieval đã sai trước khi output bị che

Nếu vector index trả tài liệu của học viên khác vào prompt, việc model không hiển thị nội dung trong câu trả lời **không xóa việc dữ liệu đã được chuyển vào model pipeline**. Cần authorization/field minimization trước retrieval và prompt.

## 26. Phối hợp thực hiện quyền của chủ thể dữ liệu qua chuỗi

Người học có thể gửi yêu cầu truy cập, sửa, xóa, hạn chế hoặc thực hiện quyền khác theo luật áp dụng. Processor có thể giữ dữ liệu ở database chính, nhưng subprocessor lưu **log, email delivery records, chat tickets, embeddings hoặc bản sao** liên quan.

### 26.1. Nghĩa vụ hỗ trợ trong quan hệ GDPR

Trong phạm vi GDPR, hợp đồng theo **Điều 28(3)(e)** cần quy định processor, xét đến bản chất xử lý, hỗ trợ controller bằng biện pháp kỹ thuật/tổ chức phù hợp, trong khả năng có thể, để controller thực hiện nghĩa vụ đáp ứng yêu cầu quyền. Việc đưa hoạt động xuống subprocessor cần thiết kế **khả năng hỗ trợ tương ứng qua chuỗi**, theo Điều 28(4) và hợp đồng phù hợp.

Điều này **không đồng nghĩa subprocessor tự quyết định** người yêu cầu có quyền xóa tất cả dữ liệu trong mọi trường hợp. Phải có **vai trò, chỉ dẫn, xác minh, giới hạn, ngoại lệ và điều kiện hợp pháp**.

### 26.2. Luồng phối hợp mẫu

~~~mermaid
sequenceDiagram
    participant DS as Data subject
    participant C as Controller
    participant P as Processor
    participant S as Subprocessor
    DS->>C: Yêu cầu quyền theo kênh hợp lệ
    C->>C: Xác minh/scope/legal assessment
    C->>P: Chỉ dẫn trong phạm vi nghĩa vụ
    P->>P: Tìm dữ liệu các hệ thống thuộc quyền
    P->>S: Yêu cầu hỗ trợ qua kênh được duyệt
    S->>S: Thực hiện theo chỉ dẫn/ngoại lệ hợp lệ
    S->>P: Kết quả + evidence tối thiểu
    P->>C: Tổng hợp + trạng thái còn tồn đọng
    C->>DS: Phản hồi theo luật áp dụng
~~~

### 26.3. Không gửi raw yêu cầu DSAR xuống mọi vendor

Một ticket chứa bản sao giấy tờ định danh hoặc nội dung riêng tư không nên được chuyển nguyên cho mọi subprocessor. Dùng **case reference, subject mapping, action, scope và các bằng chứng tối thiểu** cần để bên phụ thực thi tác vụ.

### 26.4. Khó khăn về ID mapping

Subprocessor có thể biết người học theo **external_contact_id**, còn processor dùng **learner_ref**, controller dùng số hồ sơ. Không nên gửi toàn bộ bảng định danh để “cho dễ tìm”. Xây một ánh xạ **có kiểm soát theo case, mục đích, quyền và retention**.

### 26.5. Đừng đánh dấu completed chỉ vì đã gửi request

Một DSAR workflow có thể ghi “vendor deletion requested” nhưng subprocessor chưa thực hiện. Phải phân biệt trạng thái **requested, acknowledged, executed, verified, excepted và failed**, với người phụ trách xử lý các lỗi.

## 27. Xóa, trả lại dữ liệu và chấm dứt xử lý

Khi chấm dứt hoạt động xử lý trong chuỗi, có thể cần **trả lại hoặc xóa dữ liệu** theo chỉ dẫn và hợp đồng, xét nghĩa vụ pháp luật giữ lại hợp lệ.

### 27.1. Tham chiếu GDPR Điều 28(3)(g)

Trong phạm vi GDPR, hợp đồng controller–processor theo Điều 28(3)(g) yêu cầu, theo lựa chọn của controller, xóa hoặc trả lại toàn bộ dữ liệu cá nhân sau khi kết thúc cung cấp dịch vụ liên quan, và xóa các bản sao, **trừ khi luật Liên minh hoặc quốc gia thành viên yêu cầu lưu giữ**. Với subprocessor, cần chuyển các nghĩa vụ phù hợp xuống chuỗi theo Điều 28(4).

### 27.2. Offboarding checklist theo dữ liệu

- Xác định dữ liệu gốc và dữ liệu dẫn xuất liên quan.
- Ngừng API/SDK/queue/webhook gửi dữ liệu mới.
- Thu hồi service accounts, nhân sự support và credentials.
- Hoàn tất **return/export** khi thuộc phạm vi được chỉ dẫn.
- Xử lý dữ liệu trong operational storage.
- Xử lý log, search index, cache, file tạm, dead-letter.
- Đối chiếu backup lifecycle và khả năng restore.
- Điều phối sub-subprocessors.
- Ghi ngoại lệ giữ lại theo luật và giới hạn sử dụng.
- Nhận chứng cứ xóa/trả ở mức phù hợp, nêu phạm vi và giới hạn.
- Kiểm tra lại sau offboarding/restore nếu rủi ro yêu cầu.

### 27.3. “Deleted in primary DB” chưa đủ

Dữ liệu có thể còn trong **audit logs, debug dumps, APM, warehouse, backup, email delivery history và queue**. Cần biết nơi nào thuộc phạm vi, phương pháp xử lý và nghĩa vụ giữ lại; không hứa “xóa vĩnh viễn ngay lập tức ở mọi nơi” nếu không chứng minh được.

### 27.4. Không tự xóa dữ liệu thuộc legal hold hợp lệ

Một số hồ sơ có thể phải giữ theo pháp luật/tranh chấp. Khi đó cần **giới hạn quyền và mục đích**, không dùng tiếp dữ liệu cho các hoạt động tùy ý.

## 28. Sự cố bảo vệ dữ liệu xảy ra tại subprocessor

Một sự cố tại subprocessor có thể ảnh hưởng dữ liệu của hàng nghìn học viên dù processor chính không bị tấn công. Ví dụ APM tool để lộ raw error log chứa email và nội dung form.

### 28.1. Chuỗi thông tin cần thông suốt

~~~mermaid
flowchart TD
    A[Subprocessor phát hiện dấu hiệu] --> B[Containment và giữ chứng cứ]
    B --> C[Thông báo processor theo hợp đồng/luật]
    C --> D[Processor đánh giá scope, phối hợp khắc phục]
    D --> E[Thông báo controller theo luật/hợp đồng]
    E --> F[Controller đánh giá tác động và nghĩa vụ]
    F --> G[Thông báo cơ quan/cá nhân khi có điều kiện]
    G --> H[Khắc phục, DSAR, audit và kiểm thử lại]
~~~

### 28.2. GDPR Điều 33(2) làm ví dụ

Khi GDPR áp dụng, **processor phải thông báo controller không chậm trễ không cần thiết** sau khi biết có vi phạm dữ liệu cá nhân, theo Điều 33(2). Cơ chế processor–subprocessor và trách nhiệm thông báo/hỗ trợ cần được ràng buộc hợp đồng để processor có thể thực hiện nghĩa vụ này. **Không tự lấy thời hạn của controller báo cơ quan giám sát** áp y hệt cho mọi notification giữa subprocessor và processor.

### 28.3. Nội dung thông báo ban đầu

Không cần chờ điều tra hoàn hảo mới thông báo trong trường hợp phải báo. Một thông báo sơ bộ có thể gồm:

- Thời điểm phát hiện và tình trạng containment.
- Loại hệ thống/subprocessor và hoạt động liên quan.
- Nhóm dữ liệu và chủ thể có thể bị ảnh hưởng.
- Khoảng thời gian và quy mô ước tính, phân biệt đã xác minh/chưa rõ.
- Khả năng bị truy cập, tiết lộ, mất, sửa hoặc phá hủy.
- Đã thực hiện bước giảm thiểu nào.
- Người liên hệ và thời gian cập nhật tiếp theo theo quy trình.
- Yêu cầu trợ giúp về truy vết/thu hồi/khắc phục.

### 28.4. Không gửi toàn bộ raw incident dump qua email thường

Bằng chứng sự cố có thể chứa thông tin nhạy cảm. Dùng **kênh bảo vệ, quyền theo nhiệm vụ, khả năng truy vết và giới hạn bản sao**, đồng thời cung cấp dữ kiện đủ để processor/controller đánh giá nghĩa vụ.

### 28.5. Sự cố không tự đồng nghĩa luôn phải thông báo mọi người

Nghĩa vụ thông báo phụ thuộc **loại sự cố, luật áp dụng, mức rủi ro, dữ liệu, hậu quả và quy định**. Không kết luận chỉ từ việc có một alert hay một ticket “security incident”.

## 29. Hợp đồng và năng lực ứng phó sự cố qua chuỗi

Một incident playbook tốt cần có:

1. Contact chính và dự phòng ở từng tầng.
2. Kênh thông báo khẩn cấp được kiểm tra định kỳ.
3. Mức phân loại sự cố và tiêu chí escalation.
4. Điều khoản thông báo đủ sớm cho nghĩa vụ của processor/controller.
5. Nghĩa vụ phối hợp điều tra, giữ chứng cứ và cập nhật.
6. Quy tắc truy cập hệ thống và bảo vệ dữ liệu điều tra.
7. Khả năng xác định từng tenant, subject, field và recipient bị ảnh hưởng.
8. Quy trình thu hồi quyền, token, link và chặn luồng.
9. Cách xử lý sub-subprocessor liên quan.
10. Trách nhiệm đánh giá hậu quả và các biện pháp thông báo theo luật.
11. Post-incident review và kiểm tra lại remediation.
12. Không dùng điều khoản bảo mật hợp đồng làm lý do chặn thông báo bắt buộc theo luật.

### 29.1. Thử nghiệm bằng tabletop

Đặt tình huống: một vendor mới trong chuỗi báo đã lưu **access tokens trong log 48 giờ**. Yêu cầu các bên chứng minh **ai nhận thông tin, ai thu hồi token, làm sao xác định tenant, nơi bản sao tồn tại và ai chịu trách nhiệm báo khách hàng**.

### 29.2. Không chỉ chọn SLA dựa trên giá tiền

Khả năng thông báo/phối hợp phải đủ cho hậu quả và nghĩa vụ. Một vendor rẻ nhưng không có đầu mối sự cố và không truy ra dữ liệu bị ảnh hưởng có thể không phù hợp với luồng rủi ro cao.

## 30. Kiểm tra tính cô lập giữa tenant và khách hàng

Một subprocessor có thể phục vụ nhiều controller và nhiều trường học. **Shared infrastructure** không tự là vi phạm, nhưng cần cơ chế cô lập quyền/data.

### 30.1. Những lớp rủi ro

- API cho phép lấy dữ liệu tenant khác bằng ID.
- Session/cookie dùng chung giữa khách hàng.
- Query hoặc analytics dashboard không filter tenant.
- Object storage key hoặc bucket ACL sai.
- Support agent nhìn toàn bộ account mà không có case.
- Data warehouse/ETL trộn ID trường.
- AI vector index không kiểm tra metadata tenant.
- Backup/export phục hồi vào workspace sai.
- Webhook gửi event của một khách hàng sang endpoint khách hàng khác.

### 30.2. Bài kiểm thử giả lập

Tạo **tenant A** và **tenant B** với hồ sơ giả, yêu cầu subprocessor hoặc tích hợp chứng minh A không đọc/sửa/xuất dữ liệu B qua **API, portal, search, file link, queue, analytics và support tool** theo phạm vi kiểm tra.

### 30.3. Encryption at rest chưa đủ

Nếu ứng dụng của vendor có quyền giải mã và truy xuất mọi tenant, encryption không thay authorization. Cần xem **khóa, quyền, policy enforcement và kiểm thử đường bypass**.

## 31. Kiểm soát SDK và subprocessor phát sinh ngoài API chính

Nhiều ứng dụng nhúng analytics, chat widget, video player, captcha, error tracker hoặc AI widget trực tiếp trong client. Các bên này có thể nhận dữ liệu mà backend chính không quan sát.

### 31.1. Câu hỏi khi tích hợp SDK mới

- Có trực tiếp truyền dữ liệu cá nhân từ trình duyệt/mobile không?
- Script/SDK có auto-capture sự kiện hoặc form không?
- Có IP, cookie, device ID hoặc referrer ngoài payload tùy chỉnh?
- Khởi tạo trước khi người dùng đưa lựa chọn bắt buộc trong trường hợp áp dụng không?
- Có link tới subprocessor và sub-subprocessor nào?
- Có cập nhật cấu hình từ xa hoặc thay điểm đến không?
- Có ghi payload vào log/error monitor của SDK không?
- Có cách chỉ bật trong tính năng/điều kiện cần thiết?
- Có hướng test với tài khoản giả và môi trường vendor thử?
- Ai chịu trách nhiệm theo dõi changes của SDK và subprocessor list?

### 31.2. Server-to-server cũng cần xem

Ngược lại, không thấy request từ trình duyệt tới vendor **không chứng minh backend không gọi một subprocessor** qua queue hoặc API server. Cần data-flow test xuyên nhiều tầng.

### 31.3. Unknown destination phải được phân loại

Domain lạ không tự có nghĩa vi phạm, nhưng không nên tự đánh dấu “vô hại” vì nó thuộc CDN hoặc monitoring. Xác minh **bên nhận, loại dữ liệu, vai trò, mục đích và authorization**.

## 32. Quyền truy cập hỗ trợ từ xa và nhân sự subprocessor

Trong nhiều dịch vụ, người vận hành support hoặc incident response có thể được cấp truy cập dữ liệu khi khách hàng mở ticket.

### 32.1. Kiểm soát phù hợp

| Khía cạnh | Gợi ý |
| --- | --- |
| Đề nghị | Ticket/case có mục đích rõ |
| Xác thực | Identity, MFA/step-up theo rủi ro |
| Scope | Dataset, tenant, hệ thống và hành động cần thiết |
| Thời hạn | JIT và tự thu hồi |
| Bảo mật | Need-to-know và nghĩa vụ nhân sự |
| Audit | Người truy cập, thời điểm, action, rule/case |
| Giám sát | Cảnh báo export/sử dụng ngoài scope |
| Review | Hậu kiểm khi rủi ro cao |
| Vị trí | Remote access locations được đánh giá |
| Kết thúc | Thu hồi quyền và xử lý bản sao hỗ trợ |

### 32.2. Không đưa production dump qua ticket nếu có thể tránh

Một bộ phận hỗ trợ có thể giải quyết lỗi bằng **request ID, error code, dữ liệu thử và thống kê**. Không nên yêu cầu bản export đầy đủ người học như bước chẩn đoán mặc định.

### 32.3. Một công ty có cam kết bảo mật nhân viên vẫn cần authorization

NDA hoặc chính sách nhân sự chỉ là một lớp tổ chức, không thay **scope, quyền kỹ thuật, giám sát và cơ chế thu hồi**.

## 33. Giám sát vendor thay đổi bằng chứng và cấu hình

Một subprocessor đã được phê duyệt có thể thay đổi:

- Hạ tầng cloud hoặc vùng backup.
- Sub-subprocessor.
- Chính sách lưu log hoặc giữ request.
- Cấu hình AI training/usage.
- SDK auto-tracking mặc định.
- Quy trình support và nguồn remote access.
- Encryption/key custody.
- Authentication/API scopes.
- Điều khoản hợp đồng hoặc retention.
- Khả năng DSAR/deletion API.
- Chứng nhận hoặc phạm vi audit.
- Tình trạng sự cố ảnh hưởng dữ liệu.

### 33.1. Trigger review quan trọng hơn chỉ lịch review

Có thể đánh giá định kỳ theo mức rủi ro, nhưng **thay đổi thực chất** phải kích hoạt review sớm hơn. Một vendor chuyển vùng xử lý ngày hôm nay không thể được bỏ qua chỉ vì kỳ kiểm tra tiếp theo còn xa.

### 33.2. Cần nguồn phát hiện thay đổi

- Thông báo chính thức của vendor theo hợp đồng.
- Subprocessor list và version history.
- Change feeds, release notes và SDK dependency updates.
- Network/egress monitoring trong phạm vi được phép.
- Cloud configuration and IAM drift checks.
- Điều khoản và báo cáo bảo đảm cập nhật.
- Incident notifications.
- Phản hồi controller/khách hàng về tính năng và quyền.

### 33.3. Thông báo vendor là dữ kiện chưa xác minh đầy đủ

Nếu vendor nói “chúng tôi không gửi dữ liệu mới”, có thể cần kiểm tra **payload, đích, bản build, cấu hình và phạm vi dữ liệu**. Kết luận phải ghi phần đã quan sát và phần phụ thuộc vào cam kết.

## 34. Kiểm soát thay đổi trong CI/CD và procurement

Nguy cơ subprocessor mới có thể phát sinh ở cả **mua sắm** và **mã nguồn**. Một developer thêm SDK bằng package manager có thể tạo luồng xử lý mới trước khi bộ phận mua sắm biết.

~~~mermaid
flowchart TD
    A[Đề nghị tích hợp / dependency / contract] --> B[Vendor classification & data flow]
    B --> C{Có xử lý dữ liệu cá nhân?}
    C -->|Không trong phạm vi đang xét| D[Ghi kết luận và review trigger]
    C -->|Có| E[Processor/subprocessor role assessment]
    E --> F[Security/privacy/legal due diligence]
    F --> G[Authorization + contract + transfers]
    G --> H[Approved field/purpose/recipient contract]
    H --> I[CI tests + SDK egress checks]
    I --> J{Các điều kiện bắt buộc đạt?}
    J -->|Không| K[Block / remediation]
    J -->|Có| L[Deploy + runtime monitoring]
    L --> M[Change, incident, rights, exit]
~~~

### 34.1. Những PR nên tự kích hoạt review

- Package mới có network egress hoặc SDK tracking.
- Thêm hostname/vendor destination.
- Thêm event chứa dữ liệu cá nhân.
- Cập nhật model provider.
- Thay storage/backup location.
- Thay IAM role của service account vendor.
- Bật session replay.
- Thêm export/report tự động tới hệ thống ngoài.
- Đổi field trong payload subprocessor.
- Thay retention hoặc queue replay.
- Thay legal entity/tenant routing.

### 34.2. Một gate không nên tự khẳng định tính hợp pháp

CI có thể kiểm tra **vendor ID, contract/authorization state, field allowlist, deployment version và tests**. Nó không tự quyết mọi điều kiện pháp lý hoặc DPIA; cần kết quả review chuyên môn có owner.

### 34.3. Phân biệt library kỹ thuật và dịch vụ xử lý dữ liệu

Không phải mọi thư viện open-source đều là subprocessor. Một package chạy nội bộ không gọi bên ngoài có thể không tạo bên nhận mới, nhưng code vẫn cần đánh giá security/privacy. Một SDK gửi dữ liệu tới bên ngoài lại có thể là một hoạt động xử lý mới.

## 35. Pseudocode cho cổng kích hoạt subprocessor

~~~javascript
// Mã minh họa logic quản trị, chưa phải dịch vụ thực thi production.
async function authorizeSubprocessorUse(request, deployment) {
  const record = await inventory.findByServiceAndRecipient(
    request.serviceId,
    request.recipientId
  );

  if (!record || record.status !== "approved_active") {
    return { allow: false, reason: "SUBPROCESSOR_NOT_APPROVED" };
  }

  if (!record.authorization.isValidFor(request.controllerScope)) {
    return { allow: false, reason: "CONTROLLER_AUTHORIZATION_MISSING" };
  }

  if (!record.contract.isEffectiveFor(request.purposeId)) {
    return { allow: false, reason: "CONTRACT_SCOPE_MISMATCH" };
  }

  if (!subsetOf(request.fieldPaths, record.allowedFieldPaths)) {
    return { allow: false, reason: "DATA_CONTRACT_VIOLATION" };
  }

  if (!subsetOf(request.tenants, record.allowedTenantScopes)) {
    return { allow: false, reason: "TENANT_SCOPE_VIOLATION" };
  }

  if (!record.locations.allCurrentLocationsReviewed) {
    return { allow: false, reason: "LOCATION_REVIEW_REQUIRED" };
  }

  if (deployment.contractVersion !== record.contractVersion) {
    return { allow: false, reason: "STALE_CONTRACT_VERSION" };
  }

  return {
    allow: true,
    recipient: record.approvedEndpoint,
    payloadContract: record.payloadContractId
  };
}
~~~

### 35.1. Cổng kỹ thuật chỉ bảo vệ những gì đã được mô hình hóa

Nếu inventory bỏ sót một SDK direct-to-vendor, cổng server không thấy luồng đó. Cần **asset discovery, egress controls, SDK inventory và kiểm tra runtime**.

### 35.2. Đừng tin hoàn toàn dữ liệu người gọi cung cấp

Principal, purpose, tenant và contract version phải lấy từ **workflow hoặc identity có kiểm chứng**, không chỉ query parameters tự khai để đạt trạng thái APPROVED.

### 35.3. Có ngoại lệ khẩn cấp được quản trị

Khi sự cố cần chặn ngay, hệ thống có thể có **quyền containment** không phụ thuộc vào quy trình onboard thông thường. Không nhầm quyền chặn với quyền **mở chia sẻ dữ liệu mới**; mọi ngoại lệ cần được giới hạn, ghi nhận và hậu kiểm.

## 36. Kiểm thử thay đổi subprocessor trong pipeline

Một ma trận kiểm thử cần bao phủ cả **đường tích hợp và governance workflow**.

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| SUB-01 | Vendor không có trong register | Không cho bật luồng cá nhân |
| SUB-02 | Vendor có record nhưng status proposed | Không gửi dữ liệu thật |
| SUB-03 | DPA chưa có hiệu lực | Chặn hoặc review theo rule |
| SUB-04 | General authorization nhưng thiếu thông báo dự định theo cơ chế áp dụng | Không tự giả định đã đáp ứng |
| SUB-05 | Controller phản đối thay đổi chưa giải quyết | Không tự kích hoạt luồng ảnh hưởng |
| SUB-06 | Specific approval cho A nhưng triển khai B | Không cho B dùng approval A |
| SUB-07 | Bên nhận đúng nhưng mục đích sai | DENY |
| SUB-08 | Payload có health_note ngoài allowlist | Chặn trước gửi |
| SUB-09 | Nested debug field chứa email | Không forward sang vendor |
| SUB-10 | Server SDK dùng endpoint lạ | Phát hiện egress drift |
| SUB-11 | Mobile SDK gửi trực tiếp | Kiểm tra trạng thái và luồng thực |
| SUB-12 | Vendor đổi processing region | Trigger review/transfer assessment |
| SUB-13 | Vendor thay sub-subprocessor | Chuỗi thông báo/đánh giá cập nhật |
| SUB-14 | Vendor support truy cập tenant khác | Từ chối và audit |
| SUB-15 | Support JIT hết hạn | Access bị thu hồi |
| SUB-16 | Controller yêu cầu xóa theo phạm vi hợp lệ | Có thực thi và evidence |
| SUB-17 | Một vendor deletion job thất bại | Case không bị đóng sai |
| SUB-18 | Restore backup sau yêu cầu xóa | Không tái kích hoạt dữ liệu sai |
| SUB-19 | Incident tại subprocessor | Escalation đúng kênh và timeframe áp dụng |
| SUB-20 | Chấm dứt hợp đồng | Dừng egress, revoke credentials, exit process |
| SUB-21 | Vendor đổi retention cho logs | Trigger policy/contract review |
| SUB-22 | AI provider bật dùng dữ liệu cho training | Không tự coi là được phép |
| SUB-23 | Subprocessor dùng endpoint khách hàng khác | Cô lập tenant đúng |
| SUB-24 | Queue phát event sau khi purpose/choice đổi | Xử lý theo điều kiện hiện hành |
| SUB-25 | Controller muốn xem danh sách hiện tại | Cung cấp thông tin đúng scope/phiên bản |
| SUB-26 | Lỗi 5xx ghi raw personal data vào tracker | Phát hiện và khắc phục tại nguồn |
| SUB-27 | Một request batch chứa nhiều hơn phạm vi duyệt | Chặn cả field và row scope |
| SUB-28 | Policy engine timeout | Luồng rủi ro cao không fail-open |
| SUB-29 | Token vendor cũ còn sống sau offboard | Revocation test phải FAIL nếu dùng được |
| SUB-30 | Contract version đổi nhưng release cũ vẫn chạy | Version mismatch được giám sát/chặn |

### 36.1. Không chạy mọi test trên dữ liệu thật

Tạo **tenant A/B, accounts, logs và văn bản nhạy cảm giả lập**. Việc kiểm chứng khả năng cross-tenant bằng hồ sơ người khác trên hệ thống không được cấp phép không phải một phương pháp QA phù hợp.

### 36.2. Cần test phạm vi không nhìn thấy ở browser

Browser network không thấy server-to-server, và unit test của platform không thấy vendor logs/backup. Cần mô tả **điểm quan sát** và những gì chỉ có thể xác minh qua báo cáo/kiểm toán của nhà cung cấp.

## 37. Chứng cứ về authorization, contract và thực thi

Một bộ evidence đủ dùng để chứng minh:

- Subprocessor nào được dùng, phiên bản pháp nhân/dịch vụ.
- Hoạt động và phạm vi dữ liệu nào.
- Controller authorization cụ thể/chung theo điều kiện áp dụng.
- Thông báo thay đổi và cơ hội phản đối đã được thực hiện ra sao.
- DPA/flow-down, transfer assessments khi cần.
- Các kiểm soát và điểm triển khai thực tế.
- Bằng chứng kiểm thử dữ liệu/trường, người nhận, tenant.
- Việc xử lý quyền, sự cố và retention có kết quả.
- Bản phát hành/cấu hình nào đã dùng vendor.
- Gaps/ngoại lệ và người chịu trách nhiệm.
- Trạng thái offboarding hoặc thay thế.

### 37.1. Evidence index mẫu

~~~yaml
evidence_pack: SUBPROC-EMAIL-01-REVIEW-2026
scope:
  controller_set: contract_defined_scope
  service: transactional_notification
  environment: production_configuration_under_review
review:
  controller_authorization_ref: protected_reference
  subprocessor_contract_ref: protected_reference
  transfer_assessment_ref: protected_reference_if_needed
technical:
  payload_contract_version: email-v3
  network_test_ref: sanitized_test_report
  tenant_isolation_test_ref: synthetic_test_report
  credential_scope_ref: configuration_reference
  log_redaction_test_ref: evidence_reference
operations:
  rights_test_ref: synthetic_dsar_drill
  incident_contact_test_ref: drill_reference
  deletion_exit_plan_ref: reviewed_plan
limitations:
  - downstream_backup_scope_requires_vendor_assurance
owners:
  primary: vendor_governance_owner
  technical: integration_owner
status: review_completed_only_if_required_gates_pass
~~~

Không tự coi các giá trị **protected_reference** là chứng cứ có thật. Trong sản xuất phải dùng ID và kết quả thực, quyền truy cập bảo vệ.

### 37.2. Không sao chép hợp đồng/bằng chứng nhạy cảm tùy ý

DPA, báo cáo kiểm toán và pentest có thể chứa thông tin bảo mật hoặc NDA. Dùng kho tài liệu có quyền, metadata và liên kết tham chiếu; tránh đẩy bản thô vào ticket hoặc nhóm chat không phù hợp.

## 38. Quyền kiểm toán, thông tin và bảo đảm liên tục

Trong phạm vi GDPR, Điều 28(3)(h) yêu cầu những nội dung liên quan **cung cấp thông tin cần thiết để chứng minh tuân thủ nghĩa vụ tại Điều 28 và cho phép/đóng góp vào kiểm toán, kể cả kiểm tra khi có điều kiện**, trong quan hệ controller–processor. Điều 28(4) yêu cầu flow-down các nghĩa vụ bảo vệ tương ứng ở hoạt động subprocessing.

### 38.1. Kiểm toán không phải lúc nào cũng cần truy cập vật lý mọi trung tâm dữ liệu

Có thể đánh giá dựa trên **third-party audit, attestation, hồ sơ kỹ thuật, kiểm thử, báo cáo ngoại lệ và quyền kiểm tra theo hợp đồng**, tùy rủi ro và nghĩa vụ. Đừng dùng hạn chế “không cho đến data center” làm lý do loại bỏ mọi khả năng kiểm chứng.

### 38.2. Chứng nhận không chuyển trách nhiệm pháp lý

Một chứng nhận an toàn thông tin có thể là bằng chứng hữu ích về một phạm vi controls, nhưng **không thay ủy quyền subprocessor, căn cứ xử lý, tính cần thiết, hỗ trợ DSAR hoặc nghĩa vụ thông báo**.

### 38.3. Giới hạn kiểm toán phải được ghi

Một báo cáo audit bao phủ nền tảng cloud nhưng không bao phủ **AI inference service mới** không thể được dùng làm kết luận service AI đó đã được đánh giá.

## 39. RACI giữa controller, processor, subprocessor và các nhóm nội bộ

Bảng sau chỉ là **mô hình quản trị gợi ý**, không thay phân bổ trách nhiệm pháp lý theo luật/hợp đồng.

| Hoạt động | Controller | Processor/vendor owner | Privacy/legal | Security/engineering | Subprocessor |
| --- | --- | --- | --- | --- | --- |
| Xác định mục đích/phạm vi xử lý thay mặt | **A/R** theo vai trò | C | C | C | I/C |
| Đề xuất subprocessor | I/C theo cơ chế | **A/R** | C | C | C |
| Đánh giá role và nghĩa vụ | A cho quyết định controller | R | **R/C** | C | C |
| Authorization/notification theo Điều 28 khi áp dụng | **A/R** đối với ủy quyền/phản hồi | **R** tổ chức quy trình | C | I | I/C |
| Hợp đồng flow-down | I/C | **A/R** | **R/C** | C | **R** ký/thi hành trong scope |
| Kiểm tra field/recipient/tenant | I/C | A | C | **R** | R/C theo lớp |
| Kiểm tra chuyển quốc tế | A trong scope controller | R | **R/C** | C | C |
| Triển khai/tắt tích hợp | I | A | C | **R** | C |
| Monitoring và incident | C/A cho nghĩa vụ của controller | **R** điều phối | C | **R** khắc phục | **R** theo nghĩa vụ của mình |
| Hỗ trợ DSAR/deletion | **A** theo luật | **R** điều phối | C | R | **R** theo chỉ dẫn |
| Offboarding/return/delete | A cho lựa chọn khi áp dụng | **R** | C | R | **R** thực hiện |
| Kiểm tra độc lập | A/owner governance | C | C | C | C/ cung cấp evidence |

**A = Accountable, R = Responsible, C = Consulted, I = Informed.** Một hoạt động có thể do nhiều pháp nhân chịu trách nhiệm pháp lý theo bối cảnh; trong **một workflow nội bộ cụ thể** nên gán rõ người cuối cùng có thẩm quyền ra quyết định.

### 39.1. Vendor owner không được chỉ có nhiệm vụ thanh toán

Người quản lý nhà cung cấp cần theo dõi **hợp đồng, thay đổi, contacts, đánh giá, quyền, incident và exit**. Engineering owner cần biết điểm gửi thật; privacy/legal xem nghĩa vụ; controller được cung cấp thông tin và quyết định theo mô hình ủy quyền.

### 39.2. DPO không tự động là người ký mọi hợp đồng

Nếu có DPO theo luật, vai trò giám sát/tư vấn phải được tôn trọng và tránh xung đột lợi ích theo yêu cầu thích hợp. Không tự giao toàn bộ quyết định mục đích hoặc mua sắm cho DPO.

## 40. Incident, DSAR và deletion SLA: chọn như thế nào?

Không nên sao chép một bộ con số cố định cho mọi vendor mà chưa xem nghĩa vụ và rủi ro.

### 40.1. Thiết lập từ nghĩa vụ ngược lên chuỗi

1. Xác định deadline nghĩa vụ của controller theo luật/hợp đồng trong trường hợp cụ thể.
2. Tính thời gian controller cần để xác minh, đánh giá, phản hồi và khắc phục.
3. Xác định processor cần thời gian phối hợp các subprocessor.
4. Đặt **thời gian cung cấp thông tin/hành động ở tầng subprocessor** đủ sớm trong hợp đồng/quy trình.
5. Có cơ chế escalation khi không đủ dữ kiện ban đầu.
6. Thử bằng tình huống thực tế/diễn tập.
7. Theo dõi độ trễ và xử lý root cause.

### 40.2. Không nhầm các đồng hồ

- Thông báo sự cố subprocessor→processor.
- Thông báo processor→controller.
- Đánh giá và thông báo controller→cơ quan giám sát/cá nhân khi luật yêu cầu.
- Thời hạn xử lý yêu cầu quyền.
- Thời hạn return/delete khi offboarding.
- Thời điểm được thay subprocessor theo cơ chế authorization.

Các mốc có thể khác nhau; **không biến một hạn luật của một quan hệ thành SLA phổ quát cho mọi tầng**.

### 40.3. Thử tình huống rơi vào cuối tuần/ngày lễ

Liên hệ khẩn cấp, quyền JIT, quyền ký quyết định, hệ thống ticket và hỗ trợ đa múi giờ cần đủ để thực hiện nghĩa vụ. Không chỉ có mailbox không ai trực.

## 41. Bài toán controller có nhiều nhà cung cấp, và processor có nhiều khách hàng

Một nền tảng SaaS xử lý cho nhiều trường/công ty. Subprocessor mới có thể phù hợp với một khách hàng nhưng bị khách hàng khác phản đối hoặc có điều kiện khu vực riêng.

### 41.1. Per-controller configuration

Có thể cần:

- Customer-specific processor/subprocessor restrictions.
- Tách data region hoặc destination theo hợp đồng.
- Tách tài khoản vendor/workspace.
- Chỉ bật feature khi khách hàng có đủ authorization/conditions.
- Consent/purpose gates cho một số hoạt động.
- Khả năng dùng provider thay thế.
- Chặn cross-customer data flows.
- Báo cáo danh sách bên nhận **đúng phạm vi của controller đó**.

### 41.2. Không gắn một cờ global để nói mọi khách hàng đồng ý

Một trạng thái **subprocessor_approved=true** có thể sai nếu chỉ một nhóm khách hàng chấp thuận. Cần ràng buộc **authorization model, tenant/controller scope, contract version và ngày hiệu lực**.

### 41.3. Feature availability khác legal permission

Bản build có nút bật AI summarization không tự làm tính năng hợp lệ ở mọi tenant. **Flag phải phụ thuộc quyết định/điều kiện** và tắt khi chưa đáp ứng.

## 42. Exit strategy và khả năng chuyển sang nhà cung cấp khác

Một kế hoạch tốt phải tính **sự kiện dừng** ngay từ khi onboard.

### 42.1. Trước khi chọn vendor

- Dữ liệu có thể xuất/trả trong format nào?
- Có phương án xóa sau hoàn tất?
- Bên nhận xử lý logs, backup và sub-subprocessors ra sao?
- Có thể thu hồi credentials và remote access?
- Có thời gian phụ thuộc/hạn chót hợp đồng?
- Có khả năng tiếp tục dịch vụ trong khi chuyển?
- Có thể dừng dữ liệu tùy chọn mà không làm hỏng chức năng chính?
- Có bên thay thế hoặc giải pháp in-house phù hợp không?
- Những tập dữ liệu dẫn xuất cần xử lý thế nào?
- Ai sở hữu việc test sau khi chuyển?

### 42.2. Offboarding theo từng lớp

~~~mermaid
flowchart TD
    A[Quyết định chấm dứt/thay vendor] --> B[Freeze new data flows]
    B --> C[Inventory datasets and replicas]
    C --> D[Return/export theo chỉ dẫn]
    D --> E[Delete/restrict theo nghĩa vụ]
    E --> F[Revoke identity/keys/links]
    F --> G[Verify logs, queues, backup handling]
    G --> H[Sub-subprocessor confirmations]
    H --> I[Update inventory, notice, contracts]
    I --> J[Evidence và closure]
~~~

### 42.3. Một chứng nhận xóa chung có thể không đủ

Hỏi **dữ liệu nào, hệ thống nào, thời kỳ nào, bản sao nào, retention exceptions nào, phương pháp và hạn khắc phục**. Nếu chỉ nhận câu “we comply with industry standards”, chưa có bằng chứng cho case cụ thể.

### 42.4. Tránh chuyển dữ liệu thừa khi đổi vendor

Khi migrate, không copy toàn bộ log hoặc historical data nếu vendor mới chỉ cần dữ liệu hoạt động hiện tại. **Migrate cũng là một hoạt động chia sẻ** cần giới hạn trường/subject/purpose.

## 43. Hậu quả với cá nhân: khung phân tích rủi ro

Đánh giá subprocessor không chỉ ghi “vendor risk score 7/10”. Cần viết những tình huống ảnh hưởng thật:

| Kịch bản | Tác động có thể xảy ra |
| --- | --- |
| Nhà cung cấp email nhận điểm số và ghi chú sức khỏe | Tiết lộ riêng tư, kỳ thị, mất tin cậy |
| Support vendor có thể tìm học viên mọi trường | Xem dữ liệu ngoài nhiệm vụ, tiết lộ liên khách hàng |
| AI provider giữ toàn bộ lịch sử chat | Hồ sơ suy diễn, dùng thứ cấp, khó thực hiện quyền |
| Log vendor lưu token và URL nhạy cảm | Chiếm quyền phiên, lộ thông tin riêng |
| Backup tồn tại lâu hơn dự kiến | Tăng thời gian rủi ro và nợ xóa |
| Vendor chuyển dữ liệu sang vùng chưa được đánh giá | Thay đổi pháp lý/quyền tiếp cận và bảo vệ |
| Sub-subprocessor mới có quyền admin | Mở thêm đường truy cập khó giám sát |
| Vendor không báo sự cố kịp | Chậm containment và thông báo |
| Vendor không cô lập tenant | Lộ chéo hồ sơ học viên/đơn vị |
| Inference model dùng nhầm dữ liệu trẻ em | Rủi ro suy diễn và sử dụng ngoài mục đích |
| Email delivery records gắn với chủ đề học nhạy cảm | Suy đoán sở thích hoặc hoàn cảnh |
| Service credential không thu hồi sau offboard | Tiếp tục truy cập ngoài thẩm quyền |

### 43.1. Phương pháp ghi risk statement

~~~text
Trong [hoạt động và subprocessor],
[nếu sự kiện/thiếu kiểm soát xảy ra],
[dữ liệu/nhóm chủ thể] có thể bị [xử lý/tiết lộ/hạn chế quyền],
dẫn đến [hậu quả cụ thể],
vì [đường dữ liệu/cơ chế kỹ thuật/điều kiện].
~~~

### 43.2. Xem khả năng phát hiện và khắc phục

Một dữ liệu đã gửi cho nhiều bên khó thu hồi có thể có hậu quả cao hơn một request sai bị chặn tại gateway. Đánh giá **đường dữ liệu, bản sao, khả năng phát hiện, quyền hỗ trợ, quy mô và mức nhạy cảm**.

## 44. PIA/DPIA và subprocessor mới

Nếu hoạt động có thể có rủi ro cao theo luật áp dụng, tổ chức có thể cần **DPIA**; PIA nội bộ là công cụ rộng hơn để đánh giá tác động quyền riêng tư trước thay đổi.

### 44.1. Những trigger cần sàng lọc

- Dữ liệu của trẻ em hoặc người dễ bị tổn thương.
- Dữ liệu sức khỏe hoặc loại nhạy cảm.
- Quy mô lớn hoặc theo dõi hành vi liên tục.
- Profiling/AI có thể tác động đáng kể.
- Liên kết nhiều nguồn, ID ổn định xuyên dịch vụ.
- Dữ liệu có khả năng bị đối tác dùng thứ cấp.
- Chuyển quốc tế hoặc location thay đổi đáng kể.
- Subprocessor nhiều tầng, thiếu kiểm soát truy vết.
- Không có khả năng thực hiện quyền, hạn chế/xóa.
- Đối tác có quyền truy cập raw data diện rộng.
- Sự cố lặp hoặc bằng chứng kiểm soát yếu.

### 44.2. Phân tích phương án ít dữ liệu hơn

Trong đánh giá, so:

1. Không dùng subprocessor; xử lý trong hệ thống hiện có.
2. Dùng subprocessor nhưng chỉ gửi **kết quả hoặc field tối thiểu**.
3. Dùng pseudonymization/aggregation hiệu quả theo mục đích.
4. Chọn nhà cung cấp có quyền, location/retention phù hợp hơn.
5. Chia xử lý giữa service nội bộ và ngoài để hạn chế dữ liệu.
6. Không triển khai tính năng nếu không chứng minh tính cần thiết và điều kiện.

### 44.3. Due diligence không thay DPIA

Một vendor có báo cáo security tốt vẫn có thể tham gia hoạt động **theo dõi hành vi hoặc suy diễn nhạy cảm** gây tác động tới cá nhân. PIA/DPIA đánh giá hoạt động xử lý và tổn hại, không chỉ năng lực bảo mật nhà cung cấp.

## 45. Một bộ chỉ số giám sát chương trình subprocessor

| Chỉ số | Giúp phát hiện | Lưu ý |
| --- | --- | --- |
| Tỷ lệ subprocessors active có record và owner | Coverage | Phải đối chiếu egress thật |
| Tỷ lệ luồng có authorization state rõ | Quy trình phê duyệt | Không đồng nghĩa hợp pháp |
| Số thay đổi dự định được thông báo đúng cơ chế | Minh bạch với controller | Cần bằng chứng thực nhận/điều kiện |
| Số phản đối chưa được giải quyết | Rủi ro thay đổi bị kích hoạt sai | Theo scope khách hàng |
| Tỷ lệ DPA flow-down được kiểm tra | Ràng buộc chuỗi | Hợp đồng phải đi với hiệu lực thực |
| Số destinations chưa duyệt quan sát được | Shadow vendors | Không lưu raw payload thừa |
| Số trường ngoài contract bị chặn | Data minimization | Xem có lọt trước khi chặn không |
| Tỷ lệ vendor response cho DSAR đúng nghĩa vụ | Quyền | Closed ticket chưa đủ |
| Số yêu cầu xóa thất bại/quá hạn | Lifecycle gap | Cần xem dữ liệu và bản sao |
| Thời gian phát hiện→thông báo incident | Khả năng phối hợp | Xem nghĩa vụ và tác động |
| Số service accounts quá quyền/hết hạn | IAM risk | Phải test revocation thực |
| Tỷ lệ review locations/sub-subprocessors còn mới | Chuỗi chuyển dữ liệu | Một tên vendor có nhiều luồng |
| Số ngoại lệ hết hạn | Governance debt | Phân loại theo rủi ro |
| Tỷ lệ exit có bằng chứng return/delete | Offboarding | Chứng cứ cần nêu phạm vi |
| Số incident tác động thực tới cá nhân | Outcome | Không làm đẹp bằng cách giấu báo cáo |

### 45.1. Đừng dùng một điểm compliance để che failure pháp lý

Nếu 99% tích hợp có contract nhưng 1% còn lại chứa dữ liệu nhạy cảm gửi chưa được ủy quyền, điểm tổng vẫn không chứng minh tuân thủ. Báo cáo cần phân loại **mandatory controls, mức ảnh hưởng và tình trạng khắc phục**.

### 45.2. Monitoring phải tối thiểu hóa

Không thu mọi request body của vendor vào một data lake kiểm toán mới để tìm trường sai. Có thể dùng **field names, payload schema results, purpose, recipient IDs, event counts, phiên bản và test markers giả lập**.

## 46. Tình huống xuyên suốt: nền tảng LearnNet thay subprocessor gửi email

### 46.1. Bối cảnh

Trường học **North Campus** sử dụng **LearnNet** để quản lý tiến độ học. Giả định quan hệ đang đánh giá: North Campus quyết định một số mục đích xử lý học viên; LearnNet xử lý thay mặt cho mục đích đó. LearnNet thuê **MailPilot** để gửi email giao dịch. MailPilot dùng **QueueCloud** để vận chuyển và lưu hàng đợi thông báo.

LearnNet định thay MailPilot bằng **SendNova** vì chi phí thấp hơn. SendNova dùng thêm **ErrorProbe** để giám sát lỗi và có đội support tại khu vực khác. Dữ liệu có thể gồm email, tên khóa học, lịch hẹn và ID account; trong một số email về hỗ trợ tiếp cận, tên khóa học có thể nhạy cảm.

### 46.2. Những lỗ hổng ban đầu

| Finding | Hiện trạng | Rủi ro |
| --- | --- | --- |
| LN-01 | Vendor owner chỉ xét giá và SLA giao thư | Thiếu necessity/privacy assessment |
| LN-02 | Contract cho ủy quyền chung nhưng không có workflow thông báo thay đổi | Controller mất cơ hội phản đối theo điều kiện áp dụng |
| LN-03 | SendNova dùng ErrorProbe nhưng danh sách chưa có | Chuỗi xử lý không rõ |
| LN-04 | Email SDK gửi full learner profile | Tiết lộ điểm, sức khỏe, ID không cần |
| LN-05 | Support dùng tài khoản admin không hết hạn | Quyền rộng và khó kiểm soát |
| LN-06 | Vùng hỗ trợ của SendNova chưa rõ | Khó đánh giá chuyển/truy cập |
| LN-07 | QueueCloud có retries/log dài hơn contract | Retention mismatch |
| LN-08 | Chưa có DSAR/deletion process ở vendor mới | Không bảo đảm hỗ trợ quyền |
| LN-09 | Bản hợp đồng cũ không nói sub-subprocessor | Flow-down gap |
| LN-10 | Code bật SendNova khi PR merge | Không có release authorization gate |

### 46.3. Bước xử lý 1: xác định vai trò và hoạt động

- North Campus–LearnNet: đánh giá controller/processor **theo mục đích cụ thể**, không tự tổng quát mọi hoạt động.
- LearnNet–SendNova: SendNova có thể là subprocessor của LearnNet cho gửi thư.
- SendNova–ErrorProbe: ErrorProbe có thể là bên xử lý phụ tầng tiếp nếu nhận dữ liệu liên quan trong hoạt động.
- SendNova–QueueCloud: cần xác minh xem dịch vụ nào được dùng và nhận dữ liệu nào.
- Nếu SendNova có hoạt động riêng đối với dữ liệu nào đó: cần **role/purpose assessment riêng**, không tự gộp vào subprocessor.

### 46.4. Bước xử lý 2: data contract tối thiểu

~~~json
{
  "recipient_email": "synthetic_learner@example.invalid",
  "template_id": "course_reminder_v2",
  "variables": {
    "time_label": "09:00 Thứ Hai"
  }
}
~~~

Không tự đưa **health_note, grade, complete_learning_history, global_device_id, raw_support_ticket** vào request. Với thông báo về chủ đề nhạy cảm, xem dùng template chung và link vào app thay vì để tên chủ đề trong email bên nhận.

### 46.5. Bước xử lý 3: authorization và thông báo

Trước kích hoạt, LearnNet cần xem **mô hình chấp thuận theo hợp đồng và luật**, cập nhật thông báo thay đổi dự định cho North Campus nếu cơ chế ủy quyền chung yêu cầu, để controller có cơ hội phản đối. Đồng thời kiểm tra **DPA/flow-down**, vùng xử lý, quyền nhân viên và lịch retention, không tự coi “ngày PR merge” là ngày được phép.

### 46.6. Bước xử lý 4: kiểm thử kỹ thuật

- Chỉ có endpoint SendNova được duyệt trong egress.
- Payload chỉ có các trường contract.
- ErrorProbe không tự lưu email/raw request ngoài phạm vi.
- Queue retry không phát trùng hoặc gửi theo purpose đã mất điều kiện.
- Tài khoản support không truy cập tenant khác.
- Không có token vendor trong logs.
- Vendor test workspace dùng dữ liệu giả.
- Bằng chứng test gắn build, config và contract version.

### 46.7. Bước xử lý 5: cutover và exit

- Dừng luồng mới sang MailPilot sau cutover thích hợp.
- Xem request đang nằm trong QueueCloud và các bản sao cũ.
- Thu hồi credential, account và automation cũ.
- Return/delete theo nghĩa vụ và có bằng chứng phạm vi.
- Cập nhật danh mục, controller notifications và data flow.
- Giám sát SendNova trong các tình huống production đã được phép.

### 46.8. Câu hỏi quyết định Go/No-go

**Không nên go-live** nếu chưa có authorization cần thiết, vai trò/bên nhận không rõ, DPA/flow-down bắt buộc chưa được đáp ứng, trường nhạy cảm bị gửi thừa hoặc không thể kiểm soát dữ liệu đã đi qua ErrorProbe. Việc thư tới inbox thành công **không phải test privacy đầy đủ**.

## 47. Case phụ: cloud provider thay hạ tầng backup

Một processor chạy dịch vụ ở khu vực đã được đánh giá. Cloud provider thông báo chuyển bản backup qua dịch vụ phụ ở khu vực khác, vẫn dưới cùng thương hiệu.

### 47.1. Cần kiểm tra

- Bên lưu backup mới là cùng pháp nhân hay subprocessor khác?
- Dữ liệu nào/tenant nào chuyển?
- Có thay đổi về khả năng tiếp cận remote support?
- Có transfer implications theo luật không?
- Encryption keys thuộc ai?
- Retention/restore và DSAR thay thế nào?
- Cơ chế authorization/notification của controller có bị kích hoạt?
- Có cách cấu hình region cố định hoặc không sử dụng dịch vụ đó không?

### 47.2. Không kết luận chỉ từ logo và thương hiệu

Cùng nhãn thương mại có thể gồm nhiều pháp nhân/đơn vị thực hiện hoạt động. Ngược lại, thay đổi kỹ thuật nhỏ trong cùng dịch vụ không mặc nhiên luôn là **thêm processor khác**; phải đánh giá điều kiện thực tế và hợp đồng.

## 48. Case phụ: công cụ APM thu dữ liệu nhạy cảm dù “không gửi PII”

Một vendor monitoring được processor thuê chỉ để thu **latency và error codes**. Nhưng kỹ sư thêm raw request body vào exception log; một số request có ghi chú hỗ trợ sức khỏe.

### 48.1. Vấn đề

- Dữ liệu thực chuyển khác mô tả contract.
- Subprocessor có thể nhận thông tin nhạy cảm ngoài mục đích.
- Bản ghi APM có retention và quyền hỗ trợ riêng.
- Dữ liệu đã có thể được gửi đến sub-subprocessor hosting.
- Có thể phải đánh giá sự cố/khắc phục và cập nhật inventory.

### 48.2. Khắc phục phù hợp

1. Chặn hoặc giảm logging tại nguồn.
2. Giữ evidence tối thiểu trong kênh bảo vệ.
3. Xác định khoảng thời gian, loại dữ liệu, recipient và bản sao.
4. Thông báo/phối hợp theo quan hệ và nghĩa vụ liên quan.
5. Giải quyết dữ liệu đã chuyển theo hợp đồng và luật.
6. Test bằng payload tổng hợp trên đường lỗi/crash.
7. Đặt log contract cho fields được phép.
8. Rà soát tính cần thiết và security/privacy review của tool.

### 48.3. Đừng chỉ dựa vào regex của vendor

Thông tin nhạy cảm có thể tồn tại trong **free text, course title, field ẩn hoặc định danh gián tiếp** mà regex PII thường không phát hiện.

## 49. Case phụ: subprocessor AI sử dụng dữ liệu cho huấn luyện

Nền tảng gửi câu hỏi để model trả lời. Sau thay đổi cấu hình/điều khoản, dịch vụ thông báo rằng một số dữ liệu có thể được dùng cho **model improvement**.

### 49.1. Phân tích

- Đó có phải hoạt động xử lý mới với mục đích khác?
- Ai quyết định mục đích mới và vai trò controller/processor?
- Data contract ban đầu cho phép điều gì?
- Có dữ liệu cá nhân/nhạy cảm/người khác trong prompt?
- Điều kiện pháp lý, notice, consent/choice nếu áp dụng ra sao?
- Có thể tắt data usage hoặc dùng endpoint/provider khác không?
- Subprocessors/locations/retention có thay không?
- Đã gửi dữ liệu trước thời điểm phát hiện chưa?
- Quyền của chủ thể với dữ liệu đã lưu và dẫn xuất được xử lý thế nào?

### 49.2. Quyết định an toàn hơn

Không tự bật training chỉ vì vendor nói “cải thiện chất lượng” hoặc vì cấu hình mặc định mới. **Tạm dừng luồng bị ảnh hưởng nếu điều kiện cần chưa đáp ứng**, xác định phương án giảm dữ liệu và đánh giá trước khi mở lại.

## 50. Checklist quản lý subprocessor theo vòng đời

### A. Trước khi giao dữ liệu

- [ ] Đã xác định controller/processor/subprocessor đúng theo hoạt động.
- [ ] Có nguồn dữ liệu, mục đích, nhóm chủ thể và trường được phép.
- [ ] Đã đánh giá phương án không dùng subprocessor/không chuyển dữ liệu cá nhân.
- [ ] Có danh sách các bên cấp dưới và chức năng của họ trong phạm vi cần.
- [ ] Đã đánh giá nơi lưu, backup, support, subprocessor cấp tiếp theo.
- [ ] Đã xem cơ sở/điều kiện xử lý và quyền chủ thể theo luật.
- [ ] Có due diligence security/privacy theo mức rủi ro.
- [ ] Có authorization trước/chấp thuận và thông báo thay đổi theo cơ chế áp dụng.
- [ ] Có DPA/contract flow-down phù hợp.
- [ ] Có transfer assessment/safeguards khi cần.
- [ ] Có owner và phê duyệt đúng thẩm quyền.
- [ ] Có phương án DSAR, incident, retention và exit.

### B. Khi triển khai

- [ ] Field allowlist theo purpose và recipient.
- [ ] Scope chủ thể/tenant/action được thực thi.
- [ ] API key, service account và JIT access được giới hạn.
- [ ] Egress chỉ tới destination đã duyệt.
- [ ] Frontend SDK và server-to-server đều được kiểm thử.
- [ ] Không forward raw logs/token/sensitive free text ngoài contract.
- [ ] Có cơ chế điều kiện/choice cho hoạt động cần.
- [ ] Có test vendor workspace bằng dữ liệu tổng hợp.
- [ ] Release gắn contract/authorization version.
- [ ] Có audit tối thiểu, privacy-safe monitoring và cách dừng luồng.

### C. Khi đang hoạt động

- [ ] Danh mục subprocessor được cập nhật và có owner.
- [ ] Có trigger thay đổi vendor, location, SDK, purpose, retention.
- [ ] Thông báo thay đổi và phản đối được theo dõi theo hợp đồng.
- [ ] Có bằng chứng security/privacy assurances còn phù hợp.
- [ ] Có kiểm tra quyền/tenant/field và log vendor khi áp dụng.
- [ ] Có quy trình hỗ trợ DSAR theo scope, deadline và evidence.
- [ ] Có incident contacts, diễn tập và khả năng xác định dữ liệu bị ảnh hưởng.
- [ ] Có retention/backup/restore controls.
- [ ] Có cơ chế xử lý ngoại lệ và đóng gaps.
- [ ] Có cập nhật notice, data mapping và PIA/DPIA khi cần.

### D. Khi thay thế/chấm dứt

- [ ] Có quyết định exit và phạm vi dữ liệu.
- [ ] Đã dừng dữ liệu mới vào dịch vụ cũ đúng thời điểm.
- [ ] Đã thu hồi credentials, support/JIT access và tokens.
- [ ] Đã giải quyết queued jobs, integrations và file exports.
- [ ] Đã return/delete theo chỉ dẫn hợp lệ và hợp đồng.
- [ ] Có bằng chứng cho operational stores, logs và backup scope.
- [ ] Đã xem sub-subprocessors và retention exceptions.
- [ ] Đã cập nhật inventory, controller notifications và hợp đồng.
- [ ] Đã test không có egress/permission cũ còn hoạt động.
- [ ] Có owner kiểm tra closure và các tồn đọng.

## 51. Các hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Chỉ vendor trực tiếp mới cần kiểm tra.” | Chuỗi subprocessor/sub-subprocessor có thể xử lý dữ liệu. |
| “Nhà cung cấp cloud không thấy plaintext thì không có xử lý.” | Vai trò và hoạt động phải đánh giá theo luật; lưu/truyền mã hóa vẫn có thể là xử lý. |
| “Mọi third-party đều là subprocessor.” | Có thể là controller độc lập hoặc nhà cung cấp không tham gia luồng dữ liệu. |
| “Hợp đồng gọi là subprocessor thì mặc nhiên là subprocessor.” | Vai trò xác định từ thực tế hoạt động. |
| “Controller đã ký DPA với processor thì processor tự dùng ai cũng được.” | Khi GDPR áp dụng, cần authorization và cơ chế Điều 28(2). |
| “General authorization nghĩa là khỏi cần thông báo thay đổi.” | Điều 28(2) đòi thông tin về bổ sung/thay thế dự định để có cơ hội phản đối. |
| “GDPR luôn bắt báo trước chính xác 30 ngày.” | Không có một con số mặc định như vậy tại Điều 28(2); xem hợp đồng và luật. |
| “Subprocessor có hợp đồng nên có thể dùng dữ liệu cho mục đích mới.” | Purpose và điều kiện xử lý vẫn phải được đánh giá. |
| “Processor không còn trách nhiệm nếu subprocessor làm sai.” | Trong quan hệ thuộc Điều 28(4), processor ban đầu còn chịu trách nhiệm với controller về nghĩa vụ của processor phụ. |
| “DPA ký rồi thì không cần test payload.” | DPA không chặn tự động trường nhạy cảm từ SDK/API/log. |
| “SOC 2/ISO 27001 nghĩa là chắc chắn phù hợp GDPR.” | Chứng nhận/audit có phạm vi và không thay toàn bộ nghĩa vụ privacy. |
| “Dữ liệu chỉ là log nên không phải cá nhân.” | IP, URL, token, ID và nội dung form có thể liên quan cá nhân. |
| “Chỉ cần xem website danh sách vendor.” | Cần kiểm tra data flow, phạm vi, authorization và luồng thực. |
| “Cùng thương hiệu thì không có thay đổi bên nhận.” | Có thể đổi pháp nhân, vùng, remote access, subprocessor tầng sau. |
| “Mã hóa là đủ cho chuyển quốc tế.” | Phải đánh giá các điều kiện chuyển, vai trò và biện pháp cần thiết. |
| “Chỉ SDK ở client mới có rủi ro.” | Server-to-server, queue, ETL và support có thể chuyển dữ liệu. |
| “Không thấy request ở browser nghĩa là không có subprocessor.” | Backend/vùng xử lý hoặc service account có thể gọi bên ngoài. |
| “Controller phản đối là vấn đề hợp đồng, cứ deploy trước.” | Cần đáp ứng cơ chế authorization/notification/objection áp dụng trước khi xử lý mới. |
| “Một cờ approved=true áp cho mọi khách hàng.” | Scope/contract theo controller có thể khác nhau. |
| “Vendor xóa DB chính nghĩa là đã xóa hết.” | Logs, backups, queue, sub-subprocessor và ngoại lệ cần xem. |
| “Một ticket DSAR closed chứng minh vendor hoàn thành.” | Cần kết quả và evidence đúng phạm vi. |
| “Sự cố tại subprocessor chỉ cần vendor tự xử lý.” | Processor/controller có nghĩa vụ và cần được thông báo/hỗ trợ. |
| “Mọi incident đều phải báo mọi người ngay.” | Nghĩa vụ phụ thuộc loại sự cố và luật; cần đánh giá tác động. |
| “Báo cáo kiểm toán năm ngoái bảo đảm mọi feature mới.” | Scope/phiên bản/region có thể thay đổi. |
| “Càng nhiều vendors càng hiện đại.” | Mỗi lớp tăng rủi ro và nghĩa vụ quản trị; chỉ dùng khi cần. |
| “Rút consent tức là mọi bản sao ở mọi subprocessor biến mất.” | Phải điều phối theo nghĩa vụ và xử lý riêng dữ liệu đã chia sẻ. |
| “Không có hợp đồng thu tiền thì không thể là subprocessor.” | Công cụ miễn phí vẫn có thể xử lý dữ liệu cá nhân. |
| “Nếu vendor hết hợp đồng thì token tự chết.” | Phải thu hồi và kiểm tra kỹ thuật thực tế. |
| “Chỉ cần nhiều KPI compliance là đủ.” | Mục tiêu là bảo vệ thực tế và đáp ứng nghĩa vụ bắt buộc. |

## 52. Câu hỏi tự kiểm tra

**Câu 1.** Nền tảng thuê email processor, và processor này thuê nhà cung cấp log nhận raw email. Nhà cung cấp log có thể là sub-subprocessor không?

**Gợi ý:** Có thể nếu họ xử lý dữ liệu cá nhân trong chuỗi hoạt động được giao. Cần phân loại theo thực tế và xem hợp đồng/authorization.

**Câu 2.** Một công ty chỉ cung cấp vật tư không tiếp xúc dữ liệu cá nhân. Có mặc nhiên là subprocessor không?

**Gợi ý:** Không. Vai trò phụ thuộc hoạt động xử lý cụ thể.

**Câu 3.** GDPR Điều 28(2) đòi gì trước khi processor thuê processor khác?

**Gợi ý:** Sự ủy quyền trước bằng văn bản, cụ thể hoặc chung, và với ủy quyền chung có thông báo thay đổi dự định thêm/thay thế để controller có cơ hội phản đối.

**Câu 4.** Processor có thể tuyên bố hết trách nhiệm nếu subprocessor làm sai nghĩa vụ trong phạm vi GDPR Điều 28(4) không?

**Gợi ý:** Không; Điều 28(4) quy định processor ban đầu tiếp tục chịu trách nhiệm đầy đủ với controller về việc thực hiện nghĩa vụ của processor mới.

**Câu 5.** Có một thời hạn 30 ngày thông báo thay đổi chung bắt buộc theo Điều 28(2) không?

**Gợi ý:** Không có con số mặc định tại Điều này; xem điều khoản và luật áp dụng, bảo đảm cơ hội phản đối có ý nghĩa.

**Câu 6.** Một DPA đầy đủ đã đủ chứng minh SDK không gửi dữ liệu nhạy cảm không?

**Gợi ý:** Không. Cần network/payload test, điểm egress và kiểm chứng vendor khi phù hợp.

**Câu 7.** Vì sao phải xét remote support location ngoài data center region?

**Gợi ý:** Dữ liệu có thể được truy cập từ nơi khác, thay đổi rủi ro/điều kiện pháp lý.

**Câu 8.** Nếu controller phản đối vendor mới nhưng feature flag đã bật, lỗi ở đâu?

**Gợi ý:** Workflow authorization/notification không ràng buộc với deployment; cần gate theo controller scope.

**Câu 9.** Khi xóa tài khoản ở processor, vì sao subprocessor vẫn liên quan?

**Gợi ý:** Có thể còn email records, logs, backup, ticket, embeddings và dữ liệu dẫn xuất; cần hỗ trợ theo nghĩa vụ.

**Câu 10.** Khi một subprocessor biết có sự cố vi phạm dữ liệu cá nhân, ai cần điều phối thông báo?

**Gợi ý:** Chuỗi hợp đồng và luật quyết định; theo GDPR Điều 33(2) processor phải thông báo controller không chậm trễ không cần thiết sau khi biết vi phạm.

**Câu 11.** Một SOC 2 report có tự làm hợp pháp việc đưa dữ liệu trẻ em sang AI training không?

**Gợi ý:** Không. Cần mục đích, căn cứ/điều kiện, hợp đồng, transparency, quyền và PIA/DPIA nếu áp dụng.

**Câu 12.** Dữ liệu được mã hóa nhưng subprocessor có thể lưu và khôi phục nó. Có cần đánh giá subprocessor không?

**Gợi ý:** Có thể có; không dựa vào khả năng nhìn plaintext để loại khỏi toàn bộ nghĩa vụ xử lý.

**Câu 13.** Vì sao một lần approval của controller A không được tự áp cho controller B?

**Gợi ý:** Contract, dữ liệu, vị trí, scope và cơ chế authorization có thể khác nhau.

**Câu 14.** Khi vendor không hỗ trợ xóa ngay mọi bản sao backup, nên làm gì?

**Gợi ý:** Đánh giá nghĩa vụ và điều kiện giữ, giới hạn truy cập, lịch backup/restore, reconciliation, biện pháp bù trừ và evidence thay vì hứa xóa tuyệt đối.

**Câu 15.** Một provider AI dùng prompt để trả lời, rồi muốn dùng lại để huấn luyện. Có phải luôn cùng mục đích xử lý?

**Gợi ý:** Không. Cần xem hoạt động mới, vai trò, căn cứ, thông báo, hợp đồng, quyền, retention và điều kiện.

**Câu 16.** Dữ liệu health_note bị gateway chặn nhưng đã được ghi raw trong proxy log của subprocessor. Test toàn luồng có PASS không?

**Gợi ý:** Không nên PASS toàn bộ; vẫn có bản sao thừa và cần xử lý.

**Câu 17.** Vì sao phải hỏi về subprocessor tầng hai?

**Gợi ý:** Dữ liệu và nghĩa vụ có thể đi xuống nhiều tầng; flow-down, địa điểm, quyền, sự cố và xóa phải được quản trị.

**Câu 18.** Khi offboard, chỉ tắt SDK ở frontend đã đủ chưa?

**Gợi ý:** Chưa; còn server-to-server, queue, service tokens, lưu trữ, logs, backups, support, sub-subprocessors và bản sao cũ.

## 53. Bài tập thực hành: thiết kế chương trình quản lý subprocessor cho EduSphere

**Bối cảnh giả định:** **EduSphere** vận hành một nền tảng học đa tenant cho các trường. Trong một nhóm hoạt động, từng trường được đánh giá là controller và EduSphere là processor. Dữ liệu gồm tài khoản học viên, tiến độ, điểm, ghi chú hỗ trợ tiếp cận, chat, email notifications, logs, AI suggestions, warehouse và backups.

EduSphere hiện dùng hoặc dự định dùng:

1. **CloudGrid** cho database và object storage.
2. **MailPilot** cho email giao dịch.
3. **CrashWatch** cho error monitoring.
4. **TutorAI** cho trả lời câu hỏi và gợi ý bài.
5. **TicketDesk** cho ticket support.
6. **DataVista** cho báo cáo thống kê.
7. **QueueServe** cho hàng đợi email, do MailPilot thuê.
8. **MetricsHost** cho logs, do CrashWatch thuê.
9. **NewCloudRegion** cho backup do CloudGrid đề nghị.
10. Một SDK mới trong mobile tự gửi session analytics đến dịch vụ chưa được phân loại.

### Những vấn đề đã biết

- Hợp đồng với một số trường dùng ủy quyền cụ thể; một số khác dùng ủy quyền chung.
- MailPilot muốn thay QueueServe bằng dịch vụ mới nhưng chưa có thông báo kịp theo quy trình đã thỏa thuận.
- CrashWatch nhận full request body chứa ghi chú hỗ trợ và một số token giả trong test.
- TutorAI được cấu hình có thể lưu request để cải thiện mô hình.
- TicketDesk support có tài khoản admin production không hết hạn.
- CloudGrid backup ở một vùng khác với vùng dữ liệu được đội kỹ thuật ghi trong tài liệu.
- Một job DSAR chỉ xóa ở database chính, không gọi các vendor.
- MailPilot có thể giữ lịch sử giao thư lâu hơn bảng retention của EduSphere.
- DataVista có quyền truy vấn raw scores và email dù báo cáo chỉ cần tỷ lệ hoàn thành.
- Một controller phản đối dùng TutorAI nhưng feature flag hiện bật cho mọi trường.
- SDK mới chưa có data-flow entry nhưng đã sẵn sàng merge.
- Bằng chứng audit chỉ là một bảng “Vendor Approved”, không có phiên bản hợp đồng và dữ liệu thực.

### Nhiệm vụ

1. **Role assessment:** Phân loại từng tổ chức theo hoạt động; chỉ rõ những trường hợp chưa đủ dữ liệu để kết luận.
2. **Lập sơ đồ chuỗi:** Controller–EduSphere–subprocessors–sub-subprocessors và các mũi tên dữ liệu.
3. **Inventory:** Thiết kế register gồm legal entity, purpose, data fields, subject categories, locations, rights, retention, contract, owner, status.
4. **Purpose mapping:** Tách học tập cốt lõi, email giao dịch, analytics tùy chọn, AI suggestions, support và security logging.
5. **Field minimization:** Với mỗi bên nhận, chọn các trường cần và các trường phải loại.
6. **Controller-specific authorization:** Thiết kế cách hỗ trợ khách hàng dùng ủy quyền cụ thể/chung mà không trộn trạng thái.
7. **Notice and objection:** Lập luồng thông báo thay đổi trước activation và cơ chế giải quyết phản đối.
8. **Flow-down:** Soạn checklist nghĩa vụ hợp đồng cho subprocessor và sub-subprocessor.
9. **Transfer assessment:** Xác định các vị trí lưu, backup, hỗ trợ từ xa, AI processing cần xem.
10. **Due diligence:** Lập câu hỏi an toàn và quyền riêng tư theo mức rủi ro.
11. **IAM/JIT:** Giới hạn quyền support và API keys theo tenant/purpose/case.
12. **Data contracts:** Viết schema riêng cho email, logs, BI và AI; không chia sẻ full learner object.
13. **SDK discovery:** Xác định điểm quan sát web/mobile và cách kiểm tra vendor direct-to-vendor.
14. **CI/CD gate:** Không cho merge/deploy luồng mới khi authorization/contract còn pending.
15. **Runtime monitoring:** Chọn ít nhất tám chỉ số về vendor drift, dữ liệu, quyền và bản sao.
16. **Subprocessor change:** Xử lý yêu cầu MailPilot thay QueueServe với lịch thông báo và phản đối theo cơ chế đang áp dụng.
17. **Region change:** Đánh giá NewCloudRegion và khả năng chuyển dữ liệu/remote access.
18. **DSAR:** Thiết kế case xóa một người học ở database, logs, email, ticket, AI, warehouse và backup theo phạm vi hợp lệ.
19. **Incident tabletop:** Mô tả luồng phối hợp khi CrashWatch phát hiện dữ liệu nhạy cảm nằm trong log bị truy cập sai.
20. **RACI:** Phân vai controller, EduSphere vendor owner, privacy/legal, security, engineering và nhà cung cấp.
21. **PIA/DPIA:** Nêu ít nhất năm tổn hại có thể xảy ra với cá nhân và các phương án giảm dữ liệu.
22. **Offboarding:** Đề xuất cách thay MailPilot/TutorAI, thu hồi quyền, return/delete và xác minh bản sao.
23. **Evidence package:** Đề xuất bằng chứng về contract, authorization, data-flow, tests, rights/incident và exit.
24. **Go/no-go:** Chỉ ra các điều kiện buộc tạm dừng một vendor dù feature hoạt động đúng về chức năng.

### Gợi ý sản phẩm bàn giao

- Một **sơ đồ chuỗi xử lý** (Mermaid hoặc hình có giải thích).
- Một **subprocessor register** có ít nhất mười mục hoặc quan hệ cần xác minh.
- Một **ma trận nhiệm vụ–purpose–field–recipient–location–controller scope**.
- Một **bộ test** gồm tối thiểu 15 ca negative/edge cho thay đổi, disclosure, quyền, incident và offboarding.
- Một **mẫu change notice** có ngày dự định, mục đích, địa điểm và kênh phản đối.
- Một **checklist hợp đồng flow-down**.
- Một **quy trình DSAR/incident** có owner, case và bằng chứng an toàn.
- Một **risk register** sắp thứ tự theo hậu quả với người học.
- Một **quyết định go/no-go** giải thích điều kiện pháp lý và kỹ thuật.

### Tiêu chí đạt

Bài làm phải chứng minh **mỗi bên xử lý phụ là ai, được thuê bởi ai, xử lý nhóm dữ liệu nào vì mục đích nào, ở đâu, theo ủy quyền và hợp đồng nào, có những điểm truy cập và bản sao nào, và có thể phối hợp quyền/sự cố/xóa ra sao**. Phải phân biệt **subprocessor thật với controller độc lập**, không suy định danh chỉ theo nhãn “vendor”. Một phương án tốt sẽ **giảm số trường và bên nhận**, kiểm tra dữ liệu thực và có giải pháp ngăn triển khai khi những điều kiện bắt buộc chưa đáp ứng.

## 54. Ghi nhớ

**Quản lý subprocessor** là quản trị **trách nhiệm và dòng dữ liệu xuyên một chuỗi cung ứng xử lý**, từ controller qua processor đến các tầng cung cấp dịch vụ tiếp theo. Một đối tác không thể được coi là an toàn chỉ vì đã ký hợp đồng với processor, và không thể bị loại khỏi đánh giá chỉ vì dữ liệu được mã hóa hoặc được gọi là “metadata”.

Trong các quan hệ thuộc phạm vi GDPR Điều 28, điểm trọng yếu là **ủy quyền trước bằng văn bản theo mô hình cụ thể/chung; thông báo dự định thêm hoặc thay subprocessor để controller có cơ hội phản đối khi dùng ủy quyền chung; các nghĩa vụ bảo vệ dữ liệu được flow-down; processor ban đầu tiếp tục chịu trách nhiệm với controller về việc thực hiện nghĩa vụ của bên xử lý phụ**. Những điều kiện pháp lý khác, kể cả mục đích, chuyển dữ liệu và quyền của chủ thể, vẫn phải được xem riêng.

Trên thực tế, hãy duy trì **danh mục và data-flow versioned, due diligence theo rủi ro, contract/authorization gates, field minimization, quyền có hạn, test SDK/API/server-to-server, giám sát thay đổi, DSAR, incident coordination, retention và exit verification**. Mỗi lần đổi nhà cung cấp, sub-subprocessor, nơi xử lý, trường dữ liệu hoặc mục đích đều có thể thay đổi rủi ro và nghĩa vụ.

**Đích đến không phải một danh sách vendor dài với trạng thái APPROVED, mà là khả năng chứng minh dữ liệu cá nhân chỉ đi đến đúng bên, phục vụ đúng mục đích, trong đúng phạm vi và thời hạn, với trách nhiệm rõ ràng ở mọi tầng của chuỗi.**


