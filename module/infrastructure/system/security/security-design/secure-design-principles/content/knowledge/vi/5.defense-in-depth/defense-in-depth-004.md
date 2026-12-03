# Tránh single point of complete compromise

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **single point of complete compromise** (một điểm bị xâm phạm có thể dẫn tới mất kiểm soát toàn diện) khác gì với *single point of failure* (một điểm hỏng làm gián đoạn dịch vụ).
2. Tìm ra những điểm tập trung đặc quyền, bí mật, dữ liệu và quyền điều khiển khiến nhiều lớp phòng vệ cùng bị vượt qua.
3. Thiết kế **defense in depth** với nhiều rào cản có tính độc lập, giới hạn quyền, phân đoạn tin cậy và thu hẹp phạm vi ảnh hưởng (*blast radius*).
4. Đánh giá những trường hợp **common-mode failure**: các biện pháp tưởng độc lập nhưng dùng chung một danh tính, khóa, hệ thống điều khiển hoặc giả định bảo mật.
5. Kiểm tra bằng kịch bản xâm phạm cụ thể và ghi lại quyết định kiến trúc, đánh đổi và rủi ro còn lại trước khi triển khai.

## 1. Vấn đề kiến trúc: một mắt xích bị chiếm quyền, toàn hệ thống bị chiếm quyền

Trong chương **Defense in depth** của secure design, mục tiêu của nhiều lớp bảo vệ là làm cho cuộc tấn công khó thành công hơn **và** hạn chế hậu quả nếu một lớp đã thất bại.

Giả sử một nền tảng quản lý tài liệu của nhiều doanh nghiệp có ba lớp trông có vẻ an toàn:

- Gateway kiểm tra token đăng nhập.
- API kiểm tra vai trò của người dùng.
- Cơ sở dữ liệu chỉ cho phép kết nối từ mạng riêng.

Nhưng nếu API sử dụng **một tài khoản database có toàn quyền đọc, ghi, xóa dữ liệu của mọi doanh nghiệp**, đồng thời có thể truy cập tất cả bí mật và tài khoản quản trị cloud, thì việc chiếm quyền thực thi mã trên API có thể cho phép kẻ tấn công bỏ qua cả ba lớp. Các lớp này chủ yếu phòng ngừa truy cập trái phép từ bên ngoài; chúng không giới hạn quyền của chính API sau khi bị xâm phạm.

Điểm tập trung đó là một ứng viên **single point of complete compromise**: một thành phần, danh tính, bí mật hoặc vị trí điều khiển mà khi bị xâm phạm có thể trở thành con đường đủ ngắn để phá vỡ phần lớn các bảo đảm bảo mật quan trọng.

Khái niệm này là một **cách phân tích rủi ro kiến trúc**, không phải một nhãn bảo mật chuẩn với ranh giới tuyệt đối. “Complete” phải được định nghĩa theo tài sản và hệ thống cụ thể: toàn bộ tenant, tất cả dữ liệu nhạy cảm, toàn bộ môi trường sản xuất, hay cả chức năng kiểm toán và khôi phục.

> **Câu hỏi cốt lõi:** Nếu chỉ một máy chủ, service account, khóa, bộ điều khiển hoặc quy trình triển khai bị chiếm quyền, kẻ tấn công còn phải vượt qua ranh giới độc lập nào để kiểm soát những tài sản quan trọng nhất?

Nếu câu trả lời là “không còn ranh giới nào”, hệ thống cần được thiết kế lại để giới hạn phạm vi quyền hoặc tăng lớp kiểm soát độc lập.

### 1.1. Phân biệt single point of failure và single point of complete compromise

| Tình huống | Trọng tâm | Ví dụ | Hướng xử lý |
| --- | --- | --- | --- |
| **Single point of failure (SPOF)** | Tính sẵn sàng khi một thành phần ngừng hoạt động | Một máy chủ duy nhất hỏng khiến API không phản hồi | Redundancy, failover, sao lưu, khôi phục |
| **Single point of complete compromise** | Bí mật, toàn vẹn và khả năng kiểm soát khi một điểm bị chiếm quyền | Một khóa quản trị cho phép đọc mọi tenant, sửa IAM và xóa log | Quyền tối thiểu, cô lập, phân tách trách nhiệm, lớp kiểm soát độc lập |
| **Common-mode failure** | Nhiều lớp hỏng cùng lúc vì phụ thuộc chung | Gateway và API cùng tin một bí mật ký JWT bị lộ | Tách phụ thuộc/khóa, giới hạn quyền, giám sát và phản ứng khi bí mật lộ |

Thêm replica cho một API có thể cải thiện sẵn sàng nhưng **không thu hẹp quyền** nếu mọi replica đều dùng cùng một khóa quản trị. Ngược lại, tách quyền và kho dữ liệu có thể giảm phạm vi xâm phạm nhưng chưa đủ để tránh gián đoạn nếu mọi dịch vụ cùng phụ thuộc một control plane không có phương án phục hồi.

## 2. Xác định thế nào là “xâm phạm toàn diện” đối với hệ thống

Trước khi chọn biện pháp bảo vệ, hãy xác định tài sản và tiêu chí mất kiểm soát. Nếu không, nhóm chỉ có thể đếm số lớp bảo vệ mà không biết chúng bảo vệ điều gì.

Với một SaaS nhiều tenant:

| Tài sản / năng lực | Hậu quả khi mất kiểm soát | Câu hỏi kiểm tra |
| --- | --- | --- |
| Dữ liệu tài liệu | Đọc hoặc sửa tài liệu của mọi tenant | Có danh tính nào đọc toàn bộ dữ liệu mà không qua ranh giới bổ sung không? |
| Danh tính và quyền | Tạo tài khoản quản trị, cấp đặc quyền, giả mạo người dùng | Một khóa hoặc tài khoản có thể tự cấp mọi quyền không? |
| Khóa mã hóa và secret | Giải mã dữ liệu, ký token hoặc kết nối tới mọi phụ thuộc | Bí mật sản xuất có bị tập trung ở một tiến trình hoặc một kho không có phân quyền theo mục đích? |
| CI/CD và artifact | Thay mã, cấu hình hoặc image của toàn hệ thống | Một token pipeline có thể deploy mọi dịch vụ và sửa policy không? |
| Hệ thống kiểm toán | Xóa dấu vết, che giấu hành vi | Tác nhân bị nghi ngờ có thể đồng thời tắt và xóa log của chính mình không? |
| Sao lưu và phục hồi | Xóa, mã hóa phá hoại hoặc sửa dữ liệu phục hồi | Tài khoản vận hành thông thường có thể xóa cả dữ liệu chính lẫn bản sao lưu không? |
| Mạng và control plane | Mở đường sang vùng dữ liệu/đặc quyền khác | Một lỗi cấu hình mạng có phá mọi ranh giới còn lại không? |

Một cuộc xâm phạm không nhất thiết phá hủy mọi tài sản mới là nghiêm trọng. Cần ưu tiên theo tác động nghiệp vụ: lộ dữ liệu của một khách hàng nhạy cảm có thể rất nghiêm trọng dù chưa đạt tiêu chí “toàn diện”.

## 3. Defense in depth không đồng nghĩa xếp nhiều lớp cùng chung điểm yếu

Mô hình phòng vệ chiều sâu thường được minh họa bằng nhiều vòng tròn bảo vệ. Nhưng **số lượng lớp không tự động tương đương sức mạnh**. Câu hỏi quan trọng hơn là một lớp bị vượt qua có giúp vượt qua những lớp khác hay không.

### 3.1. Ba tiêu chí đánh giá tính độc lập

Một lớp bảo vệ có ích trong việc giảm nguy cơ xâm phạm toàn diện khi:

1. **Không lệ thuộc hoàn toàn vào cùng một bằng chứng tin cậy.** Ví dụ, hai bộ kiểm tra cùng dùng một chuỗi role do client tự gửi không phải hai kiểm soát độc lập.
2. **Được thực thi tại ranh giới mà thành phần có thể bị xâm phạm khó tự sửa hoặc bỏ qua.** Một service bị chiếm quyền không nên được phép tự thay policy network hoặc database grant của chính nó.
3. **Có phạm vi quyền và cơ chế giám sát riêng.** Việc chiếm một tài khoản không nên mặc nhiên cho quyền đọc tất cả bí mật, cấp vai trò mới và xóa mọi dấu vết.

Độc lập chỉ là **tương đối**: các lớp có thể cùng phụ thuộc hạ tầng vật lý, IdP, hệ thống cấp khóa hoặc đội quản trị. Kiến trúc sư cần ghi rõ phụ thuộc chung và đánh giá rủi ro thay vì tuyên bố các lớp “hoàn toàn độc lập”.

### 3.2. Ví dụ: ba lớp nhưng cùng một điểm thất bại

Giả sử cả Gateway và Document API đều đọc cùng một trường `isAdmin` từ một token có thể bị làm giả do khóa ký chung bị lộ; tài khoản DB của API lại có quyền đọc mọi bản ghi.

```mermaid
flowchart LR
    X["Khóa ký token chung bị lộ"]
    T["Token giả mạo isAdmin"]
    G["Gateway tin token"]
    A["API tin cùng claim"]
    DB[("DB account toàn quyền")]
    ALL["Toàn bộ dữ liệu các tenant"]
    X --> T --> G --> A --> DB --> ALL
```

Hai lần kiểm tra cùng một token không bảo đảm hai bằng chứng độc lập. Mạng riêng không ngăn được một API đã có quyền kết nối database. Phương án khắc phục cần thay đổi **quyền và ranh giới**, không chỉ thêm một lần đọc claim.

### 3.3. Dấu hiệu của common-mode compromise

- Nhiều dịch vụ dùng **cùng một tài khoản quản trị**, secret hoặc vai trò IAM quá rộng.
- Gateway, API và worker đều có thể tự sửa chính sách bảo mật dùng để bảo vệ mình.
- Một repository/pipeline có quyền sửa cả application, IAM, network, chính sách kiểm toán và sao lưu mà không có rào cản kiểm duyệt độc lập.
- Mọi bản sao lưu cùng dùng thông tin xác thực cho phép xóa dữ liệu chính và bản sao.
- Một dịch vụ trung gian phát hành danh tính hoặc khả năng truy cập mà không xác minh quyền trên tài nguyên cuối.
- Nhiều lớp kiểm tra quyền phụ thuộc vào cùng một dữ liệu do bên yêu cầu có thể tự khai hoặc thay đổi.
- Quyền emergency access tồn tại vĩnh viễn, không được theo dõi hoặc thu hồi.

## 4. Thiết kế ranh giới để một thành phần không nắm mọi quyền

Một kiến trúc tài liệu nhiều tenant có thể tách những trách nhiệm sau:

- **Gateway:** xác minh tính hợp lệ của phiên/token, áp dụng giới hạn yêu cầu; không tự quyết quyền với mọi loại dữ liệu nếu thiếu ngữ cảnh tài nguyên.
- **Document Service:** áp dụng chính sách trên hành động và tài liệu cụ thể.
- **Data Access Boundary:** giới hạn cách dịch vụ truy cập dữ liệu, quyền đọc/ghi và phạm vi tenant; nơi phù hợp có thể phân tách database role, schema, database hoặc dịch vụ truy cập dữ liệu.
- **Authorization/Policy Service:** quản lý và tính quyết định quyền từ dữ liệu đáng tin, có quyền thay đổi chính sách được giới hạn.
- **Key Management:** kiểm soát sử dụng khóa với danh tính và mục đích cụ thể; dịch vụ thông thường không được quyền xuất toàn bộ khóa.
- **Audit Pipeline:** lưu sự kiện nhạy cảm trong hệ thống mà tài khoản ứng dụng thông thường không thể tùy ý sửa/xóa.
- **Administration/Deployment Plane:** quyền vận hành và triển khai riêng, có review và kiểm toán.

```mermaid
flowchart LR
    U["Người dùng"]
    G["Gateway<br/>xác thực + quota"]
    S["Document Service<br/>ủy quyền theo đối tượng"]
    P["Policy Service<br/>quyết định quyền"]
    DA["Data Access Boundary<br/>danh tính và phạm vi riêng"]
    DB[("Dữ liệu tài liệu<br/>phân vùng/giới hạn quyền")]
    A[("Audit Store<br/>ghi có kiểm soát")]
    K["Key Service<br/>quyền sử dụng khóa hẹp"]
    CP["Control Plane<br/>quản trị và triển khai"]

    U --> G --> S
    S --> P
    S --> DA --> DB
    S --> K
    S -->|"Sự kiện giới hạn dữ liệu"| A
    CP -. "Thay đổi có review và phân quyền" .-> P
    CP -. "Triển khai có kiểm soát" .-> S
```

Sơ đồ chỉ thể hiện **các điểm kiểm soát đề xuất**, không chứng minh chúng độc lập về mặt vận hành. Khi đánh giá, cần trả lời: Ai quản trị từng thành phần? Ai sở hữu secret? Một service bị chiếm quyền có gọi đường quản trị để cấp thêm quyền cho mình không? Control plane có thể bị điều khiển bằng chính token của ứng dụng không?

### 4.1. Ranh giới tin cậy phải được thực thi, không chỉ được vẽ

Ranh giới như Internet → Gateway, Gateway → API, API → kho dữ liệu, sản xuất → sao lưu, ứng dụng → hệ thống quản trị đều cần cơ chế thực thi: xác thực, phân quyền, giới hạn quyền kết nối, xác minh đối tượng nhận, phân vùng dữ liệu, chính sách mạng hoặc cơ chế kiểm soát độc lập.

Một địa chỉ IP nội bộ **không phải** bằng chứng danh tính. Tương tự, “mọi request đều đi qua Gateway” là giả định cần kiểm chứng; webhook, queue consumer, tác vụ nền, job bảo trì hoặc API cũ có thể đi đường khác.

### 4.2. Đặc quyền tối thiểu theo không gian và thời gian

Đặc quyền tối thiểu phải giới hạn:

| Khía cạnh | Câu hỏi | Hướng thiết kế |
| --- | --- | --- |
| **Ai** | Danh tính nào đang dùng quyền? | Service identity và tài khoản vận hành riêng; không dùng root chung |
| **Làm gì** | Cần đọc, ghi, xóa hay quản trị? | Quyền thao tác theo nhiệm vụ, tránh wildcard |
| **Tài nguyên nào** | Một tài liệu, một tenant, một vùng hay mọi dữ liệu? | Scope theo tài nguyên/tenant, phân đoạn dữ liệu |
| **Khi nào** | Quyền có cần tồn tại lâu không? | Token ngắn hạn, cấp quyền đúng lúc và thu hồi |
| **Từ đâu / bằng cách nào** | Kênh nào được phép? | Xác minh danh tính phía nhận, hạn chế network/egress |
| **Ai có thể sửa quyền** | Có tự nâng quyền được không? | Tách quyền runtime khỏi quyền thay policy, IAM và control plane |

Không phải hệ thống nào cũng có thể dùng cơ chế cấp quyền theo từng tài liệu ở tầng dữ liệu. Nếu chưa thể, nhóm phải nêu rủi ro còn lại của tài khoản DB dùng chung, thêm kiểm soát ở tầng khác và có lộ trình giảm quyền rộng.

## 5. Tình huống xuyên suốt: dịch vụ tạo bản xem trước bị xâm phạm

Giả sử người dùng tải tệp PDF lên. Một worker tạo ảnh xem trước bằng thư viện xử lý tệp. Tệp có thể là đầu vào độc hại và thư viện có thể có lỗ hổng thực thi mã từ xa.

### 5.1. Thiết kế cho phép lan rộng

```text
PDF độc hại
    ↓
Worker bị chiếm quyền
    ↓
Biến môi trường chứa credential của tài khoản dịch vụ toàn quyền
    ↓
Đọc/sửa tất cả tài liệu + truy cập secret khác + tắt/xóa log
    ↓
Ảnh hưởng gần như toàn bộ nền tảng
```

Khi worker là điểm duy nhất cần chiếm, những lớp xác thực ở giao diện và Gateway không còn nhiều tác dụng. Bởi worker **đã đứng sau các lớp đó** và sử dụng danh tính được tin cậy rộng.

### 5.2. Thiết kế để giới hạn phạm vi khi worker bị chiếm quyền

| Vùng kiểm soát | Quyết định kiến trúc | Giới hạn được rủi ro nào? |
| --- | --- | --- |
| Quyền job | Worker chỉ có thể đọc tệp đầu vào và ghi kết quả đúng job | Không tự truy vấn mọi tài liệu |
| Danh tính dịch vụ | Danh tính riêng, không có quyền đổi IAM hoặc policy | Không thể tự cấp quyền quản trị qua API hợp lệ |
| Mạng | Chỉ gọi các dịch vụ/destination cần cho tác vụ | Giảm di chuyển ngang và truy cập control plane |
| Tiến trình | Sandbox và giới hạn quyền OS/container thích hợp | Hạn chế truy cập tài nguyên máy chủ |
| Tài nguyên | Timeout, quota, pool worker riêng, giới hạn concurrency | Giảm lỗi dây chuyền và cạn tài nguyên |
| Khóa/secret | Không phát khóa không cần thiết cho worker | Giảm dữ liệu và năng lực bị lộ khi worker bị xâm phạm |
| Kiểm toán | Lưu log quan trọng ở nơi tài khoản worker không thể xóa | Giữ bằng chứng để phát hiện và điều tra |
| Phục hồi | Có thể dừng, thu hồi quyền và thay worker độc lập | Giảm thời gian bị chiếm quyền và ảnh hưởng tới API chính |

Một lưu ý quan trọng: **quyền phạm vi job chỉ mạnh khi được cưỡng chế bởi bên ngoài worker**. Nếu worker có một khóa toàn quyền và chỉ tự đặt một biến `allowedDocumentId`, kẻ tấn công điều khiển worker có thể sửa biến hoặc bỏ qua kiểm tra. Ranh giới dữ liệu phải thực sự giới hạn credential, grant hoặc yêu cầu truy cập tại nơi lưu dữ liệu.

### 5.3. Grant có phạm vi hẹp và giới hạn thời gian

Một giải pháp có thể là cấp **capability**/grant tạm thời chỉ cho phép đọc một đối tượng hoặc ghi đúng vị trí kết quả:

```json
{
  "audience": "document-store",
  "action": "document:read-for-preview",
  "tenant_id": "tenant-A",
  "document_id": "doc-123",
  "expires_in_seconds": 120
}
```

Đây là **cấu trúc minh họa**, không phải token bảo mật có thể sử dụng trực tiếp. Hệ thống phát hành grant phải xác minh job và quyền của bên yêu cầu; kho dữ liệu phải xác minh chữ ký/tính hợp lệ, đối tượng nhận, hành động, tài nguyên và hạn dùng của grant. Worker không được giữ secret để tự ký grant không giới hạn.

Grant ngắn hạn làm giảm thời gian và phạm vi bị lộ, nhưng nếu worker bị chiếm quyền trong lúc grant còn hiệu lực, kẻ tấn công vẫn có thể truy cập tài nguyên được cấp. Cần kết hợp giới hạn khối lượng, giám sát, thu hồi và xử lý dữ liệu nhạy cảm theo mức rủi ro.

## 6. Ví dụ phân quyền nhiều lớp: biết được tính độc lập tới đâu

Xét endpoint đọc tài liệu trong ứng dụng nhiều tenant. Kiểm tra quyền ở service và ràng buộc tenant trong truy vấn có thể tạo phòng vệ tốt trước lỗi lập trình thông thường:

```ts
type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
};

async function readDocument(
  principal: VerifiedPrincipal,
  documentId: string
) {
  // principal chỉ được tạo từ thông tin xác thực đã được kiểm tra
  // phía server, không lấy trực tiếp từ body/query do client gửi.
  if (!principal.userId || !principal.tenantId) {
    throw new UnauthorizedError();
  }

  const document = await documentRepository.findOne({
    id: documentId,
    tenantId: principal.tenantId
  });

  if (!document || !(await documentPolicy.canRead(principal, document))) {
    throw new NotFoundError(); // Tránh tiết lộ sự tồn tại tài liệu khác quyền
  }

  return document;
}
```

Đoạn code là **mã giả minh họa**. Nó kết hợp hai điều kiện: truy vấn chỉ trong tenant và kiểm tra quyền trên tài nguyên. Nhưng cả hai đều dựa vào cùng `principal.tenantId`, cùng code đang chạy và quyền của repository.

Vì vậy:

- Nếu chỉ có lỗi “quên kiểm tra quyền” ở một nhánh API, ràng buộc tenant ở truy vấn có thể giảm thiệt hại.
- Nếu principal bị tạo từ dữ liệu giả mạo, cả hai kiểm tra có thể cùng bị đánh lừa.
- Nếu tiến trình API đã bị chiếm quyền **và** tài khoản DB có toàn quyền, kẻ tấn công có thể bỏ qua hai phép kiểm tra trong code và truy vấn trực tiếp.

Để bảo vệ trước kịch bản mạnh hơn, có thể cần ranh giới độc lập bổ sung: credential DB giới hạn, phân vùng dữ liệu, dịch vụ truy cập dữ liệu kiểm tra grant không do API tự cấp, hoặc chính sách truy cập ở tầng lưu trữ. Phải đánh giá cơ chế **độc lập thật sự** trong mô hình đe dọa cụ thể.

### 6.1. Khi dùng Row-Level Security cần hiểu giới hạn của nó

Trong hệ quản trị cơ sở dữ liệu hỗ trợ **Row-Level Security (RLS)**, chính sách có thể giới hạn hàng dữ liệu theo tenant. Đây là một lớp hữu ích, nhất là chống lỗi bỏ sót điều kiện lọc trong ứng dụng.

Tuy nhiên, nếu service bị xâm phạm có thể tùy ý đặt tenant context hoặc dùng tài khoản bypass RLS, thì lớp này **không tự tạo cách ly trước toàn bộ kịch bản thực thi mã độc trên service**. Cần xét role owner, quyền bypass, cách đưa danh tính đã xác minh tới tầng dữ liệu, tính cô lập kết nối và cách hạn chế quyền của ứng dụng.

Với dữ liệu rất nhạy cảm, tách database hoặc tài khoản theo tenant/nhóm tenant có thể tạo ranh giới mạnh hơn, nhưng đi kèm chi phí vận hành, di trú dữ liệu và quản lý khóa. Quyết định phải dựa trên rủi ro và khả năng kiểm chứng, không chỉ dựa trên tên tính năng RLS.

## 7. Đừng bỏ quên control plane và quyền thay đổi chính sách

Một hệ thống có thể bảo vệ đường dữ liệu rất tốt nhưng lại để tài khoản CI/CD, hệ thống quản trị hoặc người vận hành có quyền sửa mọi rào chắn. Khi đó, **control plane** trở thành con đường đi vòng qua phòng vệ của **data plane**.

Những thao tác đặc quyền cần xem xét riêng:

- Tạo hoặc sửa IAM role, service account, policy và quyền database.
- Sửa admission policy, network rule, ingress hoặc firewall.
- Triển khai image mới, thay biến môi trường hoặc thay secret.
- Cấp quyền sử dụng, xoay vòng hoặc xóa khóa mã hóa.
- Tắt, sửa/xóa log kiểm toán; sửa chính sách lưu giữ.
- Xóa bản sao lưu, thay cấu hình khôi phục và quyền truy cập vùng dự phòng.

### 7.1. Phân tách trách nhiệm và giới hạn đường quản trị

Các biện pháp có thể kết hợp:

1. **Vai trò tách biệt:** tài khoản runtime không tự sửa quyền IAM, cấu hình bảo mật hoặc pipeline đã cấp quyền cho nó.
2. **Phê duyệt thay đổi nhạy cảm:** thay đổi quyền cao, cấu hình mạng, khóa hoặc policy cần review phù hợp với mức rủi ro; nơi thích hợp yêu cầu hai bên độc lập.
3. **Quyền vừa đủ và có thời hạn:** đặc quyền khẩn cấp được cấp có mục đích, có nhật ký và thu hồi.
4. **Bảo vệ đường triển khai:** giới hạn ai có thể sửa workflow, artifact, biến bảo mật và nhánh dùng để phát hành.
5. **Đường kiểm toán riêng:** hạn chế khả năng tài khoản ứng dụng/CI xóa bằng chứng về chính hành động của mình.
6. **Kiểm tra trạng thái thực tế:** phát hiện khi IAM, mạng hoặc runtime bị sửa ngoài nguồn khai báo.

Không có quy trình nào “không thể bị vượt qua”; yêu cầu là cuộc tấn công phải vượt thêm ranh giới quyền có thể kiểm toán, trong khi vẫn còn cách cô lập và khôi phục.

### 7.2. Lưu ý khi dùng chung nhà cung cấp danh tính

Danh tính tập trung đem lại khả năng quản lý tốt nhưng có thể trở thành phụ thuộc chung. Nếu một tài khoản quản trị IdP có thể cấp quyền cho toàn bộ cloud, CI và kho secrets, cần áp dụng quản trị đặc quyền, xác thực mạnh, phân tách vai trò, hạn chế phạm vi và giám sát.

“Hai hệ thống xác thực” chưa đủ nếu cùng một quản trị viên hoặc bí mật có thể thay đổi cả hai. Khi thêm lớp kiểm soát, hãy hỏi **ai có quyền thay đổi hoặc vô hiệu hóa lớp đó**.

## 8. Sao lưu, khóa và log: ba mục tiêu dễ bị chiếm cùng lúc

Một số cuộc tấn công cố gắng không chỉ đọc dữ liệu mà còn **xóa khả năng khôi phục và dấu vết**. Vì vậy phải đánh giá các tài sản ngoài luồng xử lý chính.

| Tài sản | Thiết kế dễ gây xâm phạm toàn diện | Thiết kế giảm phạm vi |
| --- | --- | --- |
| **Khóa mã hóa** | Tất cả dịch vụ được đọc/xuất cùng master key | Cấp quyền sử dụng khóa theo nhiệm vụ, phân tách vai trò quản lý và sử dụng, vòng đời khóa rõ |
| **Secrets** | Một secret lưu trong mọi container, cấp quyền truy cập toàn hệ thống | Secret riêng theo workload, phạm vi hẹp, kiểm soát truy cập và xoay vòng |
| **Audit logs** | Ứng dụng có quyền ghi, đọc và xóa log lịch sử | Đường ghi sự kiện hạn chế, kho log có quyền và chính sách lưu giữ riêng |
| **Backup** | Cùng credential có thể xóa dữ liệu gốc và mọi bản sao | Tách quyền và miền lưu giữ phù hợp, chống sửa/xóa ngoài ý muốn, diễn tập khôi phục |
| **Hạ tầng dự phòng** | Bản dự phòng dùng chung toàn bộ secret và quyền bị lộ | Xét độc lập của danh tính, khóa, quyền xóa và quy trình kích hoạt |

Không nên tuyên bố rằng dữ liệu mã hóa “an toàn” nếu kẻ tấn công chiếm được cả dữ liệu lẫn quyền giải mã. Tương tự, có backup không đảm bảo phục hồi nếu tài khoản bị chiếm có thể xóa tất cả backup.

Mục tiêu là giảm các **đường tấn công đồng thời**: từ một dịch vụ bị chiếm không được mặc nhiên dẫn tới mất bí mật, mất dấu vết và mất khả năng phục hồi.

## 9. Phương pháp đánh giá: thử giả định chỉ một điểm bị chiếm

Thay vì hỏi chung “đã có đủ lớp phòng vệ chưa?”, hãy thực hiện một buổi **compromise-path review** với sơ đồ luồng dữ liệu và bảng quyền thực tế.

### 9.1. Quy trình sáu bước

1. **Chọn tài sản đích:** dữ liệu mọi tenant, quyền quản trị production, khóa, bản sao lưu hoặc hệ thống log.
2. **Chọn một điểm bắt đầu bị chiếm:** một API, worker, container, pipeline token, service account, người quản trị, máy chủ hoặc secret.
3. **Giả định kẻ tấn công có quyền thực tế của điểm đó:** đọc file, gọi API, dùng credential, truy cập network, sửa cấu hình trong phạm vi cho phép.
4. **Dò đường đi tới tài sản đích:** những quyền và phụ thuộc nào đưa kẻ tấn công sang bước tiếp theo?
5. **Xác định ranh giới còn chặn được:** kiểm soát có độc lập với thành phần đã bị chiếm không? Có bị bỏ qua bằng quyền đang có không?
6. **Ghi kết quả:** phạm vi ảnh hưởng, kiểm soát cần tăng cường, rủi ro còn lại và bài kiểm thử cần thực hiện.

### 9.2. Ma trận kiểm tra một điểm bị chiếm

| Giả định bị chiếm | Mục tiêu của kẻ tấn công | Ranh giới phải ngăn hoặc thu hẹp | Bằng chứng cần có |
| --- | --- | --- | --- |
| Web/API service | Đọc tài liệu mọi tenant | Quyền DB và truy cập dữ liệu có phạm vi; phân quyền theo tài nguyên ở các điểm độc lập | Kiểm thử credential bị giới hạn; thử truy cập chéo tenant |
| Worker xử lý PDF | Lấy secret quản trị và đọc dữ liệu ngoài job | Identity, secret scope, network, quyền job | Kiểm tra quyền runtime và luồng truy cập bị từ chối |
| Token CI/CD | Thay IAM, xóa log và deploy mọi hệ thống | Quyền pipeline hẹp, rào chắn review, tài khoản quản trị tách biệt | Rà soát IAM và kiểm thử hành động bị cấm |
| Tài khoản vận hành | Xóa dữ liệu và tất cả backup | Phân quyền xóa, bản sao lưu tách biệt, kiểm toán độc lập | Diễn tập quyền xóa và khôi phục có kiểm soát |
| Khóa ký token | Giả mạo quyền quản trị toàn nền tảng | Giới hạn audience, scope, thời gian; chính sách tài nguyên; thu hồi/xoay khóa | Kiểm thử token sai phạm vi và diễn tập thu hồi |
| Một node/container | Truy cập workload khác và control plane | Phân đoạn mạng, identity riêng, quyền hệ điều hành/container | Thử luồng network và quyền truy cập trái phép |

Không thể suy ra hiệu quả bảo vệ chỉ từ một hàng trong bảng. Cần đánh giá nhiều điểm khởi đầu và cả **các phụ thuộc chung**. Ví dụ, API được giới hạn tốt nhưng một pipeline token có quyền triển khai image mới và cấp IAM role rộng vẫn có thể dẫn tới ảnh hưởng toàn diện.

### 9.3. Đường tấn công và “điểm cắt” bảo mật

Có thể mô tả mỗi bước mà kẻ tấn công phải vượt qua như một cạnh trong đồ thị. Tìm những **điểm cắt** có khả năng chặn đường từ điểm bị chiếm tới tài sản đích.

```mermaid
flowchart LR
    X["Worker bị chiếm"]
    S["Lấy credential"]
    DB["Truy cập kho dữ liệu"]
    C["Đổi quyền cloud"]
    L["Xóa log / backup"]
    A["Xâm phạm toàn diện"]
    B1["Chặn: secret theo job"]
    B2["Chặn: DB scope theo tài nguyên"]
    B3["Chặn: IAM runtime không được sửa policy"]
    B4["Chặn: log và backup tách quyền"]

    X --> S
    S --> DB --> A
    S --> C --> L --> A
    B1 -. "Giới hạn" .-> S
    B2 -. "Giới hạn" .-> DB
    B3 -. "Giới hạn" .-> C
    B4 -. "Giới hạn" .-> L
```

Trong ví dụ, giới hạn quyền và bí mật giảm một số đường đi sau khi worker bị chiếm; bảo vệ log và backup hạn chế kẻ tấn công che giấu và phá hủy dữ liệu. Nếu một secret chung có thể vô hiệu hóa cả bốn rào chắn, đó vẫn là điểm cần ưu tiên xử lý.

## 10. Xử lý lỗi an toàn và giám sát giúp hạn chế thiệt hại

Defense in depth không chỉ áp dụng khi kẻ tấn công chủ động xâm phạm. Các lỗi xác thực, phân quyền, cấu hình và dependency cũng có thể làm nhiều lớp cùng ngừng hiệu lực.

**Fail securely:** Nếu hệ thống phân quyền trả lỗi hoặc không thể xác minh chữ ký, thao tác nhạy cảm cần bị từ chối theo chính sách. Không sử dụng `catch { return true; }` cho kiểm tra quyền. Có thể duy trì những chức năng không nhạy cảm đã được xác định trước.

**Secure defaults:** Tài nguyên mới mặc định riêng tư; service account không nhận quyền quản trị; cổng vận hành không công khai. Khi thiếu cấu hình, hệ thống không tự động chuyển sang chế độ mở rộng quyền.

**Phát hiện và phản ứng:** Theo dõi thay đổi IAM, sử dụng khóa, truy cập dữ liệu khác phạm vi, kết nối mạng bất thường, thay đổi policy, hành động xóa log hoặc backup. Cảnh báo chỉ hữu ích nếu có người và quy trình cô lập, thu hồi, thay khóa và phục hồi.

**Rà soát drift:** Một thiết kế ban đầu có quyền hẹp có thể suy giảm theo thời gian bởi “tạm cấp admin để khắc phục” hoặc do cấu hình triển khai mới. Cần đối chiếu trạng thái thực tế với baseline và phát hiện đặc quyền tồn tại quá lâu.

Phòng vệ chiều sâu không đòi hỏi hệ thống dừng toàn bộ khi một lớp lỗi. Nó đòi hỏi phân loại chức năng để **những thao tác còn an toàn có thể tiếp tục**, trong khi thao tác không còn bảo đảm được quyền hoặc tính toàn vẹn phải dừng có kiểm soát.

## 11. Đánh đổi kiến trúc và giới hạn

| Quyết định | Lợi ích | Chi phí/giới hạn cần đánh giá |
| --- | --- | --- |
| Tách quyền database theo dịch vụ/tenant | Giảm dữ liệu bị lộ khi credential bị chiếm | Quản lý role, schema, migration và kết nối phức tạp |
| Dùng grant ngắn hạn theo job | Giới hạn phạm vi và thời gian quyền | Thêm dịch vụ phát hành/xác minh, cần xử lý thu hồi và lỗi |
| Tách control plane khỏi runtime | Giảm nguy cơ một service tự nâng quyền | Quy trình vận hành và phê duyệt phức tạp hơn |
| Phân vùng tài nguyên và network | Giới hạn di chuyển ngang và lỗi dây chuyền | Tăng chính sách, chi phí giám sát, nguy cơ cấu hình sai |
| Tách log và backup khỏi quyền runtime | Tăng khả năng điều tra và phục hồi | Chi phí lưu trữ, quản trị quyền và diễn tập |
| Nhiều điểm kiểm tra độc lập | Tăng cơ hội phát hiện/ngăn lạm dụng | Độ trễ và dependency; cần thiết kế lỗi theo hướng an toàn |

Không nên thêm thành phần chỉ để tăng số lượng “lớp”. Mỗi lớp phải có **mối đe dọa cụ thể, quyền sở hữu rõ ràng, hành vi khi lỗi và bằng chứng kiểm chứng**. Nếu một rào chắn làm hệ thống quá phức tạp để quản trị, sự phức tạp đó có thể tạo đường tấn công mới.

### 11.1. Giới hạn của mục tiêu “không có một điểm xâm phạm toàn diện”

Trong thực tế, một số quyền tối cao vẫn tồn tại, ví dụ khóa gốc, nhà cung cấp hạ tầng, quản trị hệ thống danh tính hoặc nhóm ứng phó khẩn cấp. Không thể tuyên bố mọi kiểu xâm phạm một thành phần đều vô hại.

Thiết kế tốt phải:

- Giảm số lượng điểm có quyền ảnh hưởng toàn diện.
- Giới hạn đối tượng có thể dùng các quyền đó và tách trách nhiệm phù hợp.
- Yêu cầu kiểm soát bổ sung cho thao tác rất nhạy cảm.
- Tăng khả năng quan sát, thu hồi và khôi phục khi điểm đặc quyền bị xâm phạm.
- Ghi nhận những trường hợp bất khả kháng như **rủi ro còn lại** để quản lý.

## 12. Viết Architecture Decision Record (ADR)

Ví dụ ADR cho nền tảng quản lý tài liệu:

```text
ADR-014: Worker xử lý tệp không được là đường tới dữ liệu toàn nền tảng

Bối cảnh:
- Worker nhận đầu vào không đáng tin và chạy thư viện xử lý tệp.
- Hệ thống lưu tài liệu riêng của nhiều tổ chức.
- Một lỗi thực thi mã trên worker có thể xảy ra.

Quyết định:
- Tách identity worker khỏi Document API và control plane.
- Không cung cấp credential quản trị DB, IAM, secrets hoặc khóa gốc.
- Cấp grant đọc/ghi theo job với tài nguyên, hành động và thời hạn cụ thể.
- Kho dữ liệu xác minh grant tại chính ranh giới dữ liệu.
- Giới hạn egress, tài nguyên và quyền truy cập log/backup.
- Có thể thu hồi quyền và dừng riêng worker khi phát hiện bất thường.

Lựa chọn đã cân nhắc:
- Dùng cùng service account toàn quyền với API cho thuận tiện.

Lý do không chọn:
- Chiếm một worker sẽ có đường ngắn đến dữ liệu của mọi tenant,
  secrets và các chức năng vận hành quan trọng.

Đánh đổi:
- Phải quản lý cơ chế cấp grant, vòng đời token và các policy mạng.
- Một job có thể bị từ chối nếu dependency xác minh quyền không hoạt động.

Bằng chứng cần đạt:
- Worker không thể đọc tài liệu ngoài job đã cấp.
- Worker không thể sửa IAM, network policy hoặc xóa audit/backup.
- Kiểm thử grant hết hạn, sai audience, sai action và retry.
- Diễn tập cô lập worker và thay credential.

Rủi ro còn lại:
- Tài liệu của job hiện hành vẫn có thể bị lộ khi worker bị chiếm.
- Control plane và hệ thống phát hành grant cần đánh giá độc lập.
```

ADR ghi rõ **điều gì phải được ngăn**, ranh giới nào chịu trách nhiệm và kiểm thử nào chứng minh thiết kế đạt mục tiêu. Tài liệu không thay thế kiểm thử quyền thực tế.

## 13. Bài thực hành: tìm con đường chiếm quyền toàn diện

### Bối cảnh

Một công ty cung cấp dịch vụ phân tích dữ liệu SaaS. Kiến trúc được mô tả:

```text
Web UI → API Gateway → Analytics API → PostgreSQL
                        └─────────────→ Job Worker → Object Storage

CI/CD Pipeline → deploy API + Worker

Audit Log / Backup → chung cloud account với API
```

Các phát hiện ban đầu:

1. Gateway và API đều kiểm tra token do cùng một khóa ký tạo ra; secret ký token cũng nằm trong biến môi trường của worker.
2. Worker đọc tệp CSV do khách hàng tải lên, chạy thư viện parser và dùng database credential có quyền đọc tất cả tenant.
3. Token CI/CD có quyền tạo IAM role, sửa security group và triển khai mọi thành phần production.
4. Cùng một tài khoản vận hành có thể sửa/xóa database chính, xóa backup và tắt audit log.
5. Nhóm gọi kiến trúc này là “defense in depth” vì có gateway, mã hóa TLS, mạng riêng và xác thực người dùng.

**Yêu cầu:**

1. Chọn ít nhất **ba điểm bị chiếm quyền giả định** và mô tả đường đi từ mỗi điểm tới những tài sản quan trọng nhất.
2. Chỉ ra tối thiểu **hai common-mode failure** khiến nhiều lớp cùng bị vượt qua.
3. Đề xuất những ranh giới độc lập để giảm quyền đọc mọi tenant, quyền thay IAM và khả năng xóa bằng chứng.
4. Viết hai kịch bản kiểm thử quyền âm tính: quyền mà một worker hoặc pipeline **không được phép** thực hiện.
5. Ghi rủi ro còn lại sau khi bổ sung các lớp; giải thích vì sao không thể khẳng định “an toàn tuyệt đối”.

### Hướng giải và thảo luận

**Điểm 1 — Worker bị chiếm:** tệp CSV độc hại khai thác parser, lấy database credential để đọc mọi tenant; đồng thời có thể lấy khóa ký token và giả mạo người dùng. Giảm thiểu bằng tách secret, quyền theo job/tenant, xác minh tại ranh giới dữ liệu và cô lập network.

**Điểm 2 — Pipeline token bị lộ:** kẻ tấn công có thể thay image, cấp IAM và mở mạng. Cần thu hẹp quyền pipeline theo sản phẩm/môi trường, giới hạn quyền sửa IAM, bổ sung review và kiểm chứng artifact, bảo vệ đường triển khai.

**Điểm 3 — Tài khoản vận hành bị chiếm:** kẻ tấn công xóa dữ liệu, backup và log cùng lúc. Cần phân tách quyền và nơi lưu, cơ chế bảo vệ bản sao, quản trị đặc quyền có kiểm toán và diễn tập khôi phục.

Hai phụ thuộc chung dễ thấy: **khóa ký token có mặt trong worker** khiến chiếm worker ảnh hưởng luôn ranh giới xác thực; **quyền cloud tập trung** khiến một tài khoản có thể phá cả dữ liệu, nhật ký và đường phục hồi.

Ví dụ tiêu chí kiểm chứng: dùng danh tính worker trong môi trường thử nghiệm, thử đọc tài liệu ngoài phạm vi job và thử API quản trị IAM; cả hai phải bị từ chối. Thử tài khoản CI/CD thay đổi policy audit hoặc xóa backup; thao tác phải bị chặn và tạo dấu vết phù hợp. Những bài thử này kiểm tra **quyền thực** thay vì chỉ dựa trên sơ đồ.

## 14. Checklist review thiết kế trước khi triển khai

- [ ] Đã nêu tài sản nào bị coi là “xâm phạm toàn diện” nếu mất kiểm soát.
- [ ] Có sơ đồ luồng dữ liệu, ranh giới tin cậy, tài khoản và quyền ở mỗi ranh giới.
- [ ] Đã kiểm tra đường từ một API, worker, token, người vận hành và pipeline bị chiếm tới tài sản quan trọng.
- [ ] Không dùng chung credential toàn quyền cho những thành phần có bề mặt tấn công khác nhau.
- [ ] Phân quyền ở service và tầng dữ liệu không cùng phụ thuộc vào một dữ liệu có thể bị giả mạo.
- [ ] Quyền runtime không mặc nhiên cho phép sửa IAM, network, audit, backup hoặc chính sách bảo mật.
- [ ] Dữ liệu nhạy cảm, secrets và khóa có phạm vi sử dụng được xác định, hạn chế thời gian và quyền truy cập.
- [ ] Log và backup được bảo vệ trước tài khoản ứng dụng hoặc tài khoản vận hành thông thường.
- [ ] Có khả năng cô lập, thu hồi, xoay khóa và khôi phục một thành phần mà không phải mở rộng quyền toàn hệ thống.
- [ ] Xác định được common-mode failure và các phụ thuộc chung có thể làm nhiều lớp mất hiệu lực đồng thời.
- [ ] Có kiểm thử quyền âm tính và kịch bản một thành phần bị chiếm quyền.
- [ ] Mọi ngoại lệ quyền cao có chủ sở hữu, thời hạn và biện pháp bù trừ.
- [ ] Đánh đổi và rủi ro còn lại được ghi nhận trong ADR hoặc tài liệu thiết kế.

## 15. Câu hỏi tự đánh giá

1. Vì sao triển khai ba replica cho một API không giải quyết được nguy cơ một credential toàn quyền bị lộ?
2. Gateway và service cùng kiểm tra một token có phải là hai lớp bảo vệ độc lập không? Trong trường hợp nào chúng vẫn mang lại giá trị?
3. Vì sao token DB chỉ được dùng bởi worker xử lý tệp vẫn có thể trở thành đường tấn công tới tất cả tenant?
4. Những quyền nào của CI/CD và tài khoản vận hành có thể làm vô hiệu các lớp kiểm soát ở data plane?
5. Thế nào là *common-mode compromise*? Hãy nêu hai ví dụ khác nhau.
6. Giới hạn theo `tenantId` tại tầng truy vấn có ngăn được mọi kiểu xâm phạm service không? Vì sao?
7. Vì sao bảo vệ backup và audit log là một phần của defense in depth?
8. Bạn sẽ kiểm tra như thế nào để biết một ranh giới đã thực sự hạn chế quyền của thành phần bị chiếm?

**Ghi nhớ:** **Defense in depth hiệu quả khi một lỗi hoặc một thành phần bị chiếm vẫn gặp những ranh giới khác có quyền và cơ chế thực thi riêng.** Giảm “single point of complete compromise” bằng cách thu hẹp đặc quyền, tách quyền điều khiển khỏi quyền sử dụng, phân đoạn dữ liệu và mạng, bảo vệ khóa/log/backup, thiết kế xử lý lỗi an toàn và kiểm tra các đường tấn công thực tế trước khi triển khai. Mục tiêu là giới hạn phạm vi tác động và bảo vệ khả năng phát hiện, khôi phục ngay cả khi một lớp đã thất bại.
