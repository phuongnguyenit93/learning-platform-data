# Thiết kế để giảm tác động khi lỗi xảy ra

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **ngăn lỗi xảy ra** với **giới hạn hậu quả khi lỗi đã xảy ra**, đồng thời xác định phạm vi ảnh hưởng (*blast radius*) của một sự cố.
2. Chọn phản ứng **an toàn khi thất bại** (*fail securely*) cho các thao tác bảo mật quan trọng mà không đánh đồng mọi trường hợp với việc dừng toàn hệ thống.
3. Dùng đặc quyền tối thiểu, cô lập thành phần và dữ liệu, phòng vệ chiều sâu, giới hạn tài nguyên và dự phòng để hạn chế lỗi lan truyền.
4. Thiết kế các trạng thái suy giảm chức năng, phục hồi, ghi nhận sự kiện và kiểm thử lỗi ở những ranh giới tin cậy.
5. Đánh giá các đánh đổi giữa bí mật, toàn vẹn và sẵn sàng **trước khi triển khai**.

## 1. Vì sao phải thiết kế cho tình huống thất bại?

Trong **Security by Design**, một hệ thống an toàn cần giả định rằng lỗi sẽ xảy ra: phần mềm có bug, cấu hình có thể sai, mạng có thể chậm hoặc mất kết nối, con người có thể thao tác nhầm, quyền truy cập có thể bị lộ và một thành phần có thể bị tấn công thành công.

Mục tiêu thực tế không thể là “không bao giờ có lỗi”. Mục tiêu là:

- **Ngăn ngừa:** giảm khả năng lỗi hoặc cuộc tấn công thành công.
- **Chứa đựng:** khi một phần thất bại, ngăn lỗi mở rộng thành mất an toàn trên toàn hệ thống.
- **Phát hiện:** nhận biết sự cố đủ sớm và có bằng chứng để điều tra.
- **Khôi phục:** đưa hệ thống về trạng thái an toàn, có kiểm soát và không tạo ra lỗ hổng mới trong quá trình xử lý.

Ví dụ, một hệ thống lưu tài liệu cho nhiều doanh nghiệp có thể gặp lỗi trong bộ xử lý xem trước tệp. Thiết kế kém có thể để tiến trình này dùng tài khoản cơ sở dữ liệu toàn quyền, truy cập được tài liệu của tất cả doanh nghiệp và lưu khóa bí mật chung với API chính. Nếu tiến trình bị xâm phạm, lỗi ở một chức năng nhỏ có thể chuyển thành sự cố toàn nền tảng.

Thiết kế tốt cấp cho tiến trình chỉ quyền cần thiết trên tệp được giao, giới hạn tài nguyên và mạng, giữ khóa nhạy cảm tách biệt, ghi dấu vết truy cập và cho phép dừng riêng tiến trình đó. Khi lỗi xảy ra, hệ thống có thể mất chức năng xem trước một thời gian nhưng vẫn bảo vệ tài liệu và các chức năng khác.

> **Tư duy chính:** Không chỉ hỏi “làm sao ngăn thành phần này hỏng?”, mà còn hỏi “nếu nó hỏng hoặc bị chiếm quyền, điều tồi tệ nhất có thể lan đến đâu, trong bao lâu và qua những đường nào?”.

## 2. Hiểu đúng phạm vi ảnh hưởng (*blast radius*)

*Blast radius* là phạm vi người dùng, dữ liệu, dịch vụ và thao tác có thể bị ảnh hưởng bởi một sự cố. Phạm vi này không phải là một con số duy nhất; cần xét ít nhất bốn chiều:

| Chiều ảnh hưởng | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Dữ liệu** | Sự cố có thể đọc, sửa, xóa hoặc làm lộ bao nhiêu dữ liệu? | Một tệp của một khách hàng hay toàn bộ kho tài liệu? |
| **Quyền hạn** | Quyền bị lộ cho phép làm gì? | Chỉ đọc tệp tạm hay tạo thêm tài khoản quản trị? |
| **Phụ thuộc** | Bao nhiêu hệ thống khác phụ thuộc vào thành phần lỗi? | Chỉ xem trước ảnh hay cả đăng nhập, thanh toán và báo cáo? |
| **Thời gian** | Sự cố có thể kéo dài và mất bao lâu để cô lập, phục hồi? | Một tác vụ tự hủy sau 5 phút hay khóa tồn tại không thời hạn? |

Một tài khoản dịch vụ có quyền giới hạn, token sống ngắn và đường mạng chỉ tới một dịch vụ sẽ có phạm vi ảnh hưởng nhỏ hơn một tài khoản quản trị dùng chung với khóa dài hạn. Tương tự, phân vùng dữ liệu theo tổ chức hoặc vùng xử lý có thể giúp hạn chế sự cố nếu các điểm kiểm soát truy cập cũng được thực thi đúng.

Không nên chỉ đánh giá phạm vi ảnh hưởng theo sơ đồ máy chủ. Hai dịch vụ chạy riêng vẫn có thể chung cơ sở dữ liệu, khóa bí mật, tài khoản quản trị hoặc cơ chế triển khai. **Phụ thuộc chung** có thể biến một lỗi cục bộ thành lỗi dây chuyền.

## 3. Ba điều phải bảo vệ khi lỗi xảy ra

Phản ứng lỗi phải được quyết định dựa trên tài sản và tác động đối với ba thuộc tính bảo mật:

| Thuộc tính | Khi lỗi xảy ra, điều gì phải tránh? | Hành vi thiết kế phù hợp |
| --- | --- | --- |
| **Bí mật** (*confidentiality*) | Trả dữ liệu cho người chưa được cấp quyền; rò rỉ token hoặc thông tin nội bộ trong thông báo lỗi | Từ chối truy cập chưa xác minh, giới hạn trường trả về, bảo vệ log |
| **Toàn vẹn** (*integrity*) | Ghi dữ liệu khi không chắc chắn về quyền hoặc tính hợp lệ; thực hiện giao dịch hai lần | Kiểm tra quyền trước ghi, giao dịch/điều kiện nguyên tử, khóa idempotency |
| **Sẵn sàng** (*availability*) | Lỗi một dịch vụ làm cạn tài nguyên và khiến toàn hệ thống dừng | Cô lập tài nguyên, giới hạn tải, timeout, dự phòng và chế độ suy giảm được phê duyệt |

Các thuộc tính có thể mâu thuẫn. Ví dụ, dịch vụ phân quyền không phản hồi: tiếp tục cho tải tài liệu có thể giữ trải nghiệm nhưng tạo nguy cơ lộ dữ liệu; từ chối truy cập bảo vệ bí mật nhưng giảm sẵn sàng. Một thiết kế tốt **xác định trước cách xử lý theo loại thao tác**, thay vì để mỗi lập trình viên tự quyết khi viết `catch`.

## 4. Nguyên tắc kiến trúc để chứa đựng lỗi

### 4.1. Fail securely: thất bại không được biến thành cấp quyền

Khi không thể xác minh danh tính, chữ ký, quyền truy cập, tính toàn vẹn hoặc trạng thái của một thao tác nhạy cảm, hệ thống cần chuyển về trạng thái **không cấp quyền** cho thao tác đó.

- **Đúng:** dịch vụ phân quyền trả “không có quyết định” hoặc timeout thì yêu cầu xuất dữ liệu bị từ chối có kiểm soát.
- **Sai:** mã nguồn bắt mọi ngoại lệ và trả `true` cho `isAllowed` để “không ảnh hưởng người dùng”.
- **Đúng:** khóa giải mã không dùng được thì trả lỗi tạm thời và ghi sự kiện phù hợp.
- **Sai:** khi giải mã thất bại thì thử đọc bản sao dữ liệu chưa mã hóa nằm trong thư mục công khai.

Khái niệm này thường liên quan đến *fail closed*, nhưng không có nghĩa mọi lỗi đều phải tắt toàn bộ ứng dụng. Một trang trợ giúp công khai có thể tiếp tục phục vụ khi dịch vụ phân quyền tài liệu lỗi, vì nó không yêu cầu quyết định truy cập dữ liệu riêng tư. Cần phân loại chức năng và xây dựng phản ứng riêng cho từng loại.

### 4.2. Đặc quyền tối thiểu: khóa phạm vi quyền bị lộ

Mỗi service, job, người vận hành và token nên có quyền hẹp theo **tài nguyên, hành động, phạm vi tổ chức và thời gian**.

Một job chuyển đổi tài liệu không cần quyền đọc mọi tệp, thay đổi chính sách chia sẻ hoặc truy cập kho khóa quản trị. Nếu job chỉ nhận quyền đọc một tệp đầu vào và ghi một kết quả đầu ra, việc job hỏng hay bị chiếm quyền có tác động hạn chế hơn nhiều.

Đặc quyền tối thiểu cần được thực thi tại nơi sử dụng dữ liệu, không chỉ dựa trên giao diện hoặc tên vai trò. Định danh nội bộ, tác vụ nền và webhook cũng cần được xác thực và phân quyền.

### 4.3. Mặc định an toàn: thiếu cấu hình thì không mở rộng quyền

Tài nguyên mới tạo nên ở trạng thái riêng tư. Chính sách thiếu trường, thiếu vai trò hoặc không tải được không được diễn giải thành “cho phép tất cả”. Dịch vụ mới triển khai không nên mặc định mở cổng quản trị hoặc bật debug chứa thông tin bí mật.

Mặc định an toàn cũng áp dụng cho **đường phục hồi**: môi trường dự phòng, công cụ khôi phục và quy trình xử lý khẩn cấp phải được bảo vệ bởi kiểm soát truy cập có thể kiểm toán.

### 4.4. Phòng vệ chiều sâu: không phụ thuộc duy nhất vào một chốt

Ví dụ với yêu cầu xem tài liệu, nhiều lớp độc lập có thể gồm: xác thực người dùng, kiểm tra quyền trên tài liệu, truy vấn ràng buộc tổ chức, tài khoản cơ sở dữ liệu có quyền giới hạn, mã hóa dữ liệu và ghi nhật ký kiểm toán.

Nếu gateway vô tình bỏ qua kiểm tra, lớp kiểm tra quyền ở dịch vụ vẫn hoạt động. Nếu một dịch vụ bị chiếm quyền, tài khoản cơ sở dữ liệu bị giới hạn và phân vùng dữ liệu giúp giảm thiệt hại. Tuy nhiên, các lớp cùng chia sẻ một khóa quản trị tuyệt đối hoặc chung cách kiểm tra sai không tạo ra phòng vệ độc lập thực sự.

### 4.5. Cô lập lỗi: không để thành phần yếu làm hỏng tất cả

Cô lập có thể diễn ra ở nhiều mức: tài khoản và quyền, mạng, tiến trình, container, vùng dữ liệu, tài nguyên CPU/RAM, hàng đợi, quota và đường triển khai. Kỹ thuật **bulkhead** (ngăn khoang) phân tách tài nguyên để khi một nhóm tác vụ dùng hết phần được cấp, các nhóm còn lại vẫn có thể hoạt động.

Ví dụ: xử lý tài liệu tải CPU cao nên có pool worker và quota riêng; không dùng chung toàn bộ năng lực xử lý với API xác thực hoặc API tra cứu thông tin. Một khách hàng gửi lượng lớn tệp cũng không được tiêu thụ hết số tác vụ đang chạy của mọi khách hàng.

### 4.6. Giảm bề mặt tấn công và thời gian phơi nhiễm

Đường truy cập không cần thiết là cơ hội để lỗi lan rộng. Hãy loại bỏ endpoint cũ, cổng quản trị công khai, tài khoản dùng chung, dữ liệu sao chép không cần, token sống quá lâu và quyền truy cập mạng rộng. Khi một sự cố đã xảy ra, những giới hạn này giảm khả năng kẻ tấn công di chuyển sang thành phần khác.

## 5. Thiết kế ranh giới tin cậy để lỗi không lan truyền

Giả sử hệ thống SaaS nhận tệp, lưu trữ tài liệu theo tổ chức (*tenant*) và xử lý xem trước bất đồng bộ:

```mermaid
flowchart LR
    U["Người dùng / trình duyệt"]
    G["API Gateway"]
    A["Document API<br/>xác thực và phân quyền"]
    Q[("Hàng đợi công việc")]
    W["Worker xem trước<br/>quyền và tài nguyên giới hạn"]
    D[("Kho tài liệu<br/>cô lập theo tenant")]
    R[("Kho kết quả xem trước")]
    DLQ[("Hàng đợi lỗi<br/>giới hạn truy cập")]
    O["Giám sát và cảnh báo"]

    U -->|"HTTPS: dữ liệu chưa tin cậy"| G
    G -->|"Ngữ cảnh danh tính được xác minh"| A
    A -->|"Đọc/ghi với kiểm tra quyền"| D
    A -->|"Job chỉ rõ tenant, document, quyền cần thiết"| Q
    Q -->|"Nhận job giới hạn"| W
    W -->|"Đọc đúng tài liệu được cấp"| D
    W -->|"Ghi kết quả đúng phạm vi"| R
    W -.->|"Lỗi quá ngưỡng retry"| DLQ
    A -.-> O
    W -.-> O
```

Trong sơ đồ này, các đường cần được xem là **ranh giới tin cậy**:

1. **Trình duyệt → API:** client có thể tự sửa tham số, mã tài liệu hoặc `tenantId`. API chỉ dùng danh tính và phạm vi tổ chức lấy từ thông tin đã xác minh phía server.
2. **API → hàng đợi:** một thông điệp không tự trở nên đáng tin chỉ vì đến từ hàng đợi nội bộ. Worker phải kiểm tra tính hợp lệ, ngữ cảnh cấp quyền và giới hạn tài nguyên trước khi thực hiện.
3. **Worker → kho dữ liệu:** worker dùng định danh và quyền riêng. Không được có quyền quản trị toàn bộ kho, trừ khi có lý do được đánh giá và kiểm soát đặc biệt.
4. **Thành phần xử lý lỗi → hệ thống vận hành:** log, dead-letter queue và bản dump lỗi có thể chứa dữ liệu nhạy cảm; chúng phải có quyền truy cập, thời hạn lưu và phương án xử lý phù hợp.

**Điểm mấu chốt:** “chạy trong mạng riêng” không phải là bằng chứng một yêu cầu đã được xác thực hoặc được cấp quyền. Ranh giới mạng chỉ là một lớp trong kiến trúc.

## 6. Phụ thuộc gặp lỗi: phản ứng an toàn theo từng loại

Trước khi triển khai, phải liệt kê các phụ thuộc quan trọng và quyết định rõ **hệ thống làm gì khi phụ thuộc bị chậm, trả lỗi, trả dữ liệu bất thường hoặc không còn tin cậy**.

| Thành phần hoặc sự cố | Phản ứng thiết kế | Hậu quả cần tránh |
| --- | --- | --- |
| **Dịch vụ xác thực không khả dụng** | Từ chối phiên mới không thể xác thực; chỉ duy trì phiên cũ nếu còn hợp lệ theo chính sách đã định | Bỏ xác thực hoặc tin token không thể kiểm chứng |
| **Dịch vụ phân quyền timeout** | Không cho phép thao tác nhạy cảm khi không có quyết định hợp lệ; trả lỗi tạm thời thích hợp | Biến lỗi thành `allow` |
| **Kho khóa/mã hóa lỗi** | Ngừng thao tác cần khóa; bảo vệ dữ liệu và báo lỗi | Ghi dữ liệu không mã hóa để “tạm dùng” |
| **Cơ sở dữ liệu mất kết nối giữa giao dịch** | Không tự đoán giao dịch đã thành công; kiểm tra trạng thái bằng định danh bất biến trước khi thử lại | Ghi trùng hoặc thông báo thành công sai |
| **Worker xử lý tệp lỗi liên tiếp** | Giới hạn retry, cô lập job, gửi hàng đợi lỗi có kiểm soát | Job lỗi làm cạn toàn bộ tài nguyên |
| **Dịch vụ ngoài chậm hoặc trả dữ liệu sai** | Timeout, giới hạn đồng thời, kiểm tra đầu vào và dùng circuit breaker khi thích hợp | Lỗi dây chuyền sang mọi dịch vụ nội bộ |
| **Hệ thống kiểm toán lỗi** | Với hành động bắt buộc phải có bằng chứng kiểm toán: từ chối hoặc lưu sự kiện trong cơ chế bền vững được thiết kế trước | Tiếp tục thao tác nhạy cảm nhưng mất dấu vết |
| **Quá tải bất thường từ một tenant** | Giới hạn tốc độ, quota và mức đồng thời theo tenant | Một tenant làm gián đoạn tất cả tenant |

Không nên chép nguyên một phương án cho mọi sản phẩm. Chẳng hạn, nghiệp vụ thanh toán, quản lý hồ sơ sức khỏe và xem trang nội dung công khai có yêu cầu bí mật, toàn vẹn, sẵn sàng khác nhau. Mỗi phản ứng phải có **chính sách, chủ sở hữu quyết định và kiểm thử**.

### 6.1. Timeout, retry, circuit breaker và bulkhead

Các kỹ thuật sau giới hạn lỗi dây chuyền trong hệ thống phân tán:

- **Timeout:** mọi lời gọi mạng quan trọng cần giới hạn thời gian chờ; một request không bị treo vô hạn vì dependency không phản hồi.
- **Retry có giới hạn:** chỉ thử lại những lỗi có khả năng tạm thời; sử dụng backoff và jitter, có giới hạn tổng số lần hoặc thời gian, không khiến hệ thống đang lỗi bị quá tải thêm.
- **Circuit breaker:** tạm ngừng gọi dependency đang thất bại quá nhiều, cho phép hệ thống trả lỗi nhanh và phục hồi có kiểm soát. Circuit breaker không phải cơ chế cấp quyền.
- **Bulkhead/quota:** tách pool kết nối, worker, hàng đợi hoặc mức đồng thời theo loại công việc/tenant.
- **Backpressure:** khi nhận công việc nhanh hơn khả năng xử lý, từ chối hoặc trì hoãn có chủ đích để tránh hết bộ nhớ và làm nghẽn các dịch vụ khác.

Một API có timeout 2 giây nhưng tự động thử lại vô hạn qua ba tầng dịch vụ vẫn có thể gây lỗi dây chuyền. Phải thiết kế **ngân sách retry của cả chuỗi** và quan sát tải thực tế. Các con số giới hạn chỉ nên được chọn dựa trên đặc tính phụ thuộc, mức độ quan trọng của thao tác và thử nghiệm tải.

### 6.2. Idempotency giúp tránh gây hại trong phục hồi

Sau timeout, phía gọi có thể không biết phía nhận đã xử lý xong chưa. Gửi lại một lệnh “tạo thanh toán” hoặc “cấp quyền” có thể tạo tác động gấp đôi nếu không được thiết kế.

Một thao tác có thể dùng **idempotency key** để liên kết nhiều lần thử với cùng một yêu cầu nghiệp vụ. Server lưu kết quả/tiến trình theo khóa và phạm vi hợp lệ, bảo đảm xử lý nguyên tử ở điểm cần thiết, rồi trả lại kết quả tương ứng khi nhận lại yêu cầu.

Idempotency key không thay thế phân quyền, không tự ngăn race condition và cần cơ chế hết hạn cùng phạm vi định danh phù hợp. Đây là thành phần của thiết kế phục hồi an toàn, đặc biệt với các thao tác ghi quan trọng.

### 6.3. Graceful degradation không được phá vỡ ranh giới bảo mật

*Graceful degradation* là duy trì những khả năng còn an toàn khi một phần hệ thống không sẵn sàng. Ví dụ:

- Dịch vụ xem trước tệp lỗi: vẫn cho tải bản gốc **nếu người dùng được kiểm tra quyền hợp lệ**, tạm ẩn bản xem trước.
- Dịch vụ gợi ý nội dung lỗi: tắt gợi ý, giữ tính năng chính.
- Phân quyền tài liệu lỗi: có thể tiếp tục cho xem nội dung công khai, nhưng không cấp quyền mới hoặc cho đọc tài liệu riêng tư chưa được xác minh.

Không dùng dữ liệu quyền lưu trong cache đã hết hạn làm “ngoại lệ cứu hệ thống” nếu chính sách yêu cầu quyền phải hiện hành. Cache có thể là một phần của kiến trúc sẵn sàng, nhưng độ mới, điều kiện thu hồi, chữ ký và phạm vi áp dụng cần được xác định từ trước.

## 7. Mẫu triển khai: chỉ cấp quyền khi có quyết định rõ ràng

Giả sử API cho phép xuất tài liệu thuộc một tổ chức. Dịch vụ phân quyền có thể trả một trong ba trạng thái: `ALLOW`, `DENY` hoặc `INDETERMINATE` (không đủ thông tin/không thể quyết định).

Đoạn TypeScript sau là **mã giả minh họa một điểm quyết định kiến trúc**, không phải thư viện có thể đưa trực tiếp vào production:

```ts
type Decision = "ALLOW" | "DENY" | "INDETERMINATE";

type VerifiedPrincipal = {
  userId: string;
  tenantId: string; // Lấy từ danh tính đã được xác minh phía server
};

async function exportDocument(
  principal: VerifiedPrincipal,
  documentId: string
): Promise<ExportResult> {
  if (!principal.userId || !principal.tenantId) {
    throw new UnauthorizedError();
  }

  // Việc tìm kiếm luôn ràng buộc tổ chức ngay ở tầng dữ liệu.
  const document = await documentRepository.findByIdAndTenant(
    documentId,
    principal.tenantId
  );
  if (!document) {
    throw new NotFoundError();
  }

  let decision: Decision;
  try {
    decision = await authorizationService.check({
      subject: principal.userId,
      action: "document:export",
      resource: document.id,
      tenantId: principal.tenantId
    }); // Client phải cấu hình timeout và ngân sách retry phù hợp.
  } catch (error) {
    // Phụ thuộc lỗi không thể chuyển thành quyền truy cập.
    recordAuthorizationDependencyFailure(error);
    throw new ServiceUnavailableError();
  }

  if (decision === "DENY") {
    throw new ForbiddenError();
  }
  if (decision !== "ALLOW") {
    // Bao gồm INDETERMINATE hoặc kết quả không thuộc giao thức cho phép.
    throw new ServiceUnavailableError();
  }

  return exportService.exportAuthorizedDocument(document, principal);
}
```

Trong ví dụ này, phân quyền được thực thi bằng **giá trị `ALLOW` tường minh**. Khi dependency thất bại, hệ thống không vô tình mở quyền. Tuy vậy, triển khai thực tế còn phải bảo đảm:

- Ngữ cảnh `VerifiedPrincipal` được tạo sau khi xác minh token/phiên, không từ dữ liệu client tự gửi.
- Kho dữ liệu và dịch vụ xuất tệp tiếp tục giới hạn quyền, không thể bypass bằng endpoint khác.
- Nếu quyền có thể bị thu hồi trong lúc xử lý job dài, thiết kế phải quy định khi nào cần kiểm tra lại và thời hạn hiệu lực của quyết định.
- Sự kiện từ chối/lỗi được ghi có kiểm soát; không đưa token, khóa hoặc nội dung tài liệu vào log.
- Hạn chế khả năng một lần gọi thất bại khiến tài nguyên, tệp tạm hoặc bộ nhớ chưa được giải phóng.

**Phản ví dụ nguy hiểm:**

```ts
// Sai: fail-open khi dịch vụ phân quyền bị lỗi.
async function unsafeCanExport(input: CheckInput): Promise<boolean> {
  try {
    return await authorizationService.canExport(input);
  } catch {
    return true;
  }
}
```

Trong thiết kế này, kẻ tấn công có thể tận dụng một giai đoạn quá tải hoặc gián đoạn phụ thuộc để truy cập tài nguyên trái phép. Việc xử lý lỗi phải được xem như một phần của **chính sách bảo mật**, không chỉ là kỹ thuật bắt ngoại lệ.

## 8. Tình huống xuyên suốt: worker xử lý tệp bị xâm phạm

### Bối cảnh

Một nền tảng lưu trữ tài liệu của nhiều tổ chức cho phép tạo bản xem trước PDF. API đẩy công việc vào hàng đợi và worker đọc tệp gốc, tạo ảnh xem trước rồi lưu kết quả.

Giả sử một tệp đầu vào độc hại khai thác lỗi của thư viện xử lý PDF, khiến kẻ tấn công điều khiển worker. Ta so sánh hai kiến trúc:

| Quyết định | Thiết kế dễ lan sự cố | Thiết kế giới hạn tác động |
| --- | --- | --- |
| Danh tính worker | Dùng chung tài khoản quản trị với API | Danh tính riêng, quyền hạn chế theo nhiệm vụ |
| Quyền dữ liệu | Đọc mọi tệp và sửa mọi metadata | Chỉ đọc tệp được cấp, ghi kết quả đúng phạm vi |
| Mạng | Truy cập tự do database và các dịch vụ nội bộ | Chính sách mạng chỉ cho phép các đích cần thiết |
| Tài nguyên | Worker dùng chung CPU/bộ nhớ với API chính | Pool xử lý, quota và giới hạn thời gian riêng |
| Bí mật | Khóa toàn hệ thống nằm trong biến môi trường của worker | Không cấp bí mật không cần thiết; bí mật có phạm vi và vòng đời rõ |
| Lỗi lặp lại | Retry vô hạn cùng một tệp | Retry có giới hạn, cô lập job và điều tra qua hàng đợi lỗi |
| Phát hiện | Chỉ ghi thông báo “job failed” | Theo dõi lỗi bất thường, truy cập ngoài phạm vi, quota và sự kiện bảo mật |

### Diễn tiến khi thiết kế đã cô lập lỗi

1. Worker bị xâm phạm có thể tác động tới tài nguyên mà nó đang được phép dùng, nhưng bị hạn chế quyền với các tài liệu khác.
2. Giới hạn mạng và danh tính giảm khả năng truy cập dịch vụ quản trị, kho khóa hoặc những tenant không liên quan.
3. Quota và timeout ngăn tiến trình chiếm toàn bộ CPU/bộ nhớ. Các API chính vẫn có tài nguyên dự phòng.
4. Cảnh báo từ hành vi bất thường giúp đội vận hành dừng riêng nhóm worker, thu hồi thông tin xác thực và chặn loại job liên quan.
5. Công việc hợp lệ có thể được xử lý lại khi đã khắc phục và xác minh môi trường, dựa trên trạng thái job và quy tắc chống lặp phù hợp.

Thiết kế này không khẳng định worker bị chiếm quyền “không thể gây hại”. Nó giảm **quyền tiếp cận, tốc độ lan truyền và thời gian phơi nhiễm**, đồng thời làm rõ cách phát hiện và phục hồi.

### Câu hỏi phản biện

Nếu worker được quyền gọi trực tiếp một API có khóa quản trị toàn hệ thống, liệu việc chạy nó trong container riêng đã đủ cô lập chưa? **Chưa**: ranh giới tiến trình tồn tại nhưng quyền truy cập ở tầng ứng dụng vẫn quá rộng. Phải kiểm tra đồng thời ranh giới mạng, danh tính, dữ liệu, bí mật và quyền hạn.

## 9. Phục hồi an toàn: không biến biện pháp cứu hộ thành lỗ hổng

Một kiến trúc có khả năng chịu lỗi phải có đường phục hồi được chuẩn bị trước:

1. **Phát hiện:** cảnh báo theo hành vi bất thường, số lỗi phân quyền, tỷ lệ timeout, hàng đợi tồn đọng, mức sử dụng tài nguyên và truy cập vượt phạm vi.
2. **Cô lập:** tạm dừng chức năng bị ảnh hưởng, giới hạn tenant/job, chặn token hoặc phiên đã lộ, thu hẹp quyền mạng; có quyền và quy trình thực hiện rõ ràng.
3. **Bảo toàn bằng chứng:** ghi nhận sự kiện cần thiết và bảo vệ log, nhưng không thu gom bí mật hoặc dữ liệu cá nhân quá mức.
4. **Khắc phục:** vá thành phần, thay khóa hoặc thông tin xác thực, sửa cấu hình, loại bỏ nguyên nhân lỗi.
5. **Phục hồi:** chạy lại tác vụ có kiểm soát, kiểm tra tính toàn vẹn và quyền truy cập trước khi mở dịch vụ, theo dõi nguy cơ tái phát.
6. **Rút kinh nghiệm:** cập nhật threat model, kiểm thử và các quyết định kiến trúc nếu giả định cũ không còn đúng.

Hãy phân biệt **RTO** (thời gian mục tiêu để khôi phục dịch vụ) với **RPO** (mức mất dữ liệu tối đa chấp nhận được tính theo thời gian). Đạt RTO nhanh không đủ nếu phục hồi từ bản sao bị sửa trái phép, mất sự kiện quan trọng hoặc mở rộng quyền để hoạt động trở lại.

Bản sao lưu cũng là tài sản nhạy cảm. Nó cần phân quyền, bảo vệ trước sửa/xóa trái phép và kiểm tra khả năng khôi phục. Quy trình “emergency access” nếu có phải được kiểm soát, có thời hạn, ghi nhận và thu hồi sau sự cố.

## 10. Đánh giá quyết định kiến trúc trước khi triển khai

Để kiểm tra một thiết kế đã giảm phạm vi ảnh hưởng đủ tốt chưa, hãy lập các **kịch bản thất bại** cụ thể. Mỗi kịch bản gồm: nguồn lỗi, tài sản bị đe dọa, ranh giới bị vượt qua, phản ứng dự kiến, mức ảnh hưởng còn lại và bằng chứng kiểm thử.

| Kịch bản kiểm tra | Hành vi mong đợi | Bằng chứng |
| --- | --- | --- |
| Dịch vụ phân quyền timeout khi xuất tài liệu | Không xuất tài liệu khi chưa có quyết định cho phép | Kiểm thử tích hợp ép timeout |
| Worker tài liệu bị cấp quyền đọc tenant khác | Không thể đọc ngoài phạm vi quyền đã cấp | Kiểm thử quyền và cấu hình tài khoản |
| Một tenant gửi lượng lớn job lỗi | Không làm tê liệt API/worker của tenant khác | Kiểm thử tải, quota và giới hạn đồng thời |
| Gửi lại yêu cầu ghi sau timeout | Không tạo hành động nghiệp vụ trùng không mong muốn | Kiểm thử retry và idempotency |
| Log hoặc dead-letter queue bị truy cập sai quyền | Không tiết lộ bí mật hoặc toàn bộ nội dung nhạy cảm | Rà soát định dạng log, quyền truy cập và lưu giữ |
| Dừng worker xem trước | Chức năng cốt lõi vẫn hoạt động trong phạm vi an toàn | Diễn tập cô lập lỗi và khôi phục |
| Dùng bản sao lưu để phục hồi | Dữ liệu và quyền sau phục hồi được xác minh | Diễn tập restore và kiểm tra tính toàn vẹn |

Các bước thực hiện trước triển khai:

1. **Vẽ luồng dữ liệu và ranh giới tin cậy:** mô tả chính xác ai gọi ai, bằng danh tính nào, với dữ liệu và quyền gì.
2. **Lập threat model và giả định lỗi:** xét lỗi tình cờ, phụ thuộc mất kết nối, cấu hình sai và thành phần bị chiếm quyền.
3. **Ước lượng phạm vi ảnh hưởng:** theo dữ liệu, quyền, tenant, dịch vụ và thời gian.
4. **Chọn biện pháp chứa đựng:** nguyên tắc mặc định an toàn, phân quyền, cô lập, quota, giới hạn mạng, phòng vệ nhiều lớp.
5. **Định nghĩa hành vi khi lỗi và đường phục hồi:** nêu rõ thao tác nào bị từ chối, thao tác nào tiếp tục an toàn, ai có quyền khôi phục.
6. **Ghi nhận và kiểm chứng:** lưu quyết định bằng ADR hoặc tài liệu thiết kế; thêm kiểm thử tích hợp, fault injection và kiểm thử vận hành.

### Mẫu ghi quyết định kiến trúc (ADR)

```text
ADR-012: Cô lập dịch vụ tạo bản xem trước tài liệu

Bối cảnh:
- Worker xử lý tệp người dùng tải lên, có nguy cơ gặp nội dung độc hại.
- Lỗi worker không được làm lộ dữ liệu tenant khác hoặc làm dừng API chính.

Quyết định:
- Dùng danh tính riêng và quyền truy cập tối thiểu cho worker.
- Chỉ cấp quyền thao tác với tài liệu/job cụ thể; không dùng khóa quản trị chung.
- Tách pool tài nguyên, đặt timeout và quota theo tenant.
- Retry có giới hạn; đưa job lỗi vào hàng đợi có kiểm soát.
- Khi không xác minh được quyền, không đọc/ghi dữ liệu.

Đánh đổi:
- Tăng số chính sách và thành phần vận hành.
- Có thể phải chờ lâu hơn khi quota bị giới hạn.

Kiểm chứng:
- Thử truy cập chéo tenant và truy cập dịch vụ ngoài danh sách cho phép.
- Tạo job lỗi liên tục, đo tác động lên API chính.
- Diễn tập dừng, thu hồi quyền và phục hồi worker.

Rủi ro còn lại:
- Dữ liệu trong đúng job đã cấp cho worker có thể bị ảnh hưởng;
  cần bổ sung giám sát, giới hạn vòng đời và quy trình phản ứng.
```

### Checklist khi review thiết kế

- [ ] Đã liệt kê tài sản quan trọng, các tác nhân và ranh giới tin cậy.
- [ ] Đã mô tả tình huống thành phần lỗi, quá tải và bị chiếm quyền.
- [ ] Mọi thao tác nhạy cảm có phản ứng *fail securely* được xác định.
- [ ] Quyền của mỗi người dùng, dịch vụ, job và tài khoản dữ liệu được giới hạn.
- [ ] Lỗi một tenant/worker/dependency không mặc nhiên làm cạn tài nguyên toàn hệ thống.
- [ ] Timeout, retry, circuit breaker và quota được dùng đúng mục đích và có giới hạn.
- [ ] Cache, đường fallback và bản sao lưu không bỏ qua kiểm tra quyền.
- [ ] Có cơ chế chống lặp với thao tác ghi có thể bị retry.
- [ ] Log, dữ liệu tạm, hàng đợi lỗi và bản sao lưu đều có kiểm soát truy cập.
- [ ] Có cách cô lập, thu hồi quyền và phục hồi được diễn tập.
- [ ] Đã ghi nhận đánh đổi về sẵn sàng, toàn vẹn, bí mật và rủi ro còn lại.

## 11. Bài tập tình huống

Một hệ thống đặt lịch trực tuyến có ba thành phần: API đặt lịch, dịch vụ phân quyền theo doanh nghiệp và worker gửi thông báo. Để tránh chậm trễ, nhóm phát triển đề xuất:

- Nếu dịch vụ phân quyền không phản hồi, API vẫn cho tạo lịch.
- Worker gửi thông báo dùng tài khoản có quyền sửa tất cả lịch.
- Khi gửi thông báo lỗi, worker thử lại không giới hạn.
- Mỗi doanh nghiệp dùng chung pool worker, không giới hạn mức đồng thời.

**Yêu cầu:**

1. Xác định ít nhất ba cách lỗi có thể lan truyền hoặc dẫn đến mất an toàn.
2. Đề xuất phản ứng an toàn khi dịch vụ phân quyền lỗi. Nêu rõ thao tác nào phải từ chối và chức năng nào có thể tiếp tục.
3. Thiết kế lại quyền của worker gửi thông báo, retry và quota để một doanh nghiệp không làm gián đoạn các doanh nghiệp khác.
4. Viết hai kịch bản kiểm thử lỗi có đầu vào, phản ứng mong đợi và tiêu chí đạt.

**Gợi ý đối chiếu:** Không cấp quyền tạo lịch nếu chính sách yêu cầu kiểm tra mà chưa có quyết định hợp lệ; worker chỉ cần đọc thông tin tối thiểu để gửi thông báo và cập nhật trạng thái gửi, không cần quyền sửa lịch; retry giới hạn và có hàng đợi lỗi; quota và pool xử lý riêng giúp tránh lỗi dây chuyền.

## 12. Câu hỏi tự kiểm tra

1. *Blast radius* khác với xác suất xảy ra lỗi ở điểm nào?
2. Vì sao một dịch vụ nằm trong mạng nội bộ vẫn cần danh tính và quyền hạn riêng?
3. Khi dịch vụ phân quyền lỗi, trong trường hợp nào ứng dụng vẫn có thể phục vụ một phần chức năng mà không vi phạm bảo mật?
4. Retry vô hạn có thể gây tác động tới tính sẵn sàng và tính toàn vẹn như thế nào?
5. Circuit breaker và bulkhead giải quyết hai vấn đề khác nhau ra sao?
6. Vì sao một bản sao lưu chưa chắc đã là phương án phục hồi an toàn?
7. Làm sao kiểm chứng rằng worker bị chiếm quyền không thể tự ý đọc dữ liệu của tenant khác?

**Ghi nhớ:** Thiết kế giảm tác động khi lỗi xảy ra là thực hành **security by design**: xác định ranh giới, thu hẹp đặc quyền, giữ mặc định an toàn, bố trí các lớp phòng vệ độc lập, quản lý lỗi phụ thuộc và chuẩn bị phục hồi. Khi kiểm tra từng quyết định bằng kịch bản thất bại cụ thể, nhóm có thể chứng minh rằng **một sự cố cục bộ không dễ trở thành sự cố bảo mật trên toàn hệ thống**.
