# Khác biệt giữa secure design và secure coding

Một hệ thống có thể viết mã đúng chuẩn, dùng thư viện đã cập nhật và vượt qua các bài kiểm tra bảo mật thông thường nhưng vẫn để lộ dữ liệu. Nguyên nhân đôi khi nằm ở **cách hệ thống được thiết kế**: ai được phép làm gì, dữ liệu đi qua những ranh giới tin cậy nào, dịch vụ nào giữ quyền truy cập và hệ thống phải ứng xử ra sao khi một thành phần gặp sự cố.

**Secure design (thiết kế an toàn)** giải quyết những quyết định này ở cấp kiến trúc và hành vi hệ thống. **Secure coding (lập trình an toàn)** biến các quyết định đó thành mã nguồn đúng đắn, đồng thời tránh các lỗ hổng nảy sinh trong quá trình hiện thực. Hai hoạt động bổ sung cho nhau; làm tốt một hoạt động không thể thay thế hoạt động còn lại.

Trong chủ đề *Nhập môn secure design*, việc phân biệt hai khái niệm giúp ta áp dụng các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống** đúng cấp độ; đồng thời biết khi nào cần xác định ranh giới tin cậy, giảm bề mặt tấn công hoặc xem xét lại một quyết định kiến trúc trước khi triển khai.

## 1. Hai khái niệm tập trung vào điều gì?

### Secure design: hệ thống phải được tổ chức và kiểm soát ra sao?

Secure design là quá trình xác định các yêu cầu, ranh giới, giả định tin cậy, luồng dữ liệu và cơ chế bảo vệ ngay từ lúc phân tích và thiết kế, rồi tiếp tục xem xét chúng khi hệ thống thay đổi. Các câu hỏi điển hình:

- Dữ liệu nào nhạy cảm? Ai là chủ sở hữu và ai thực sự có quyền truy cập?
- Người dùng, trình duyệt, API, dịch vụ nội bộ và cơ sở dữ liệu nằm ở những **ranh giới tin cậy** nào?
- Việc xác thực và phân quyền được thực hiện ở đâu? Quyền truy cập có bị giới hạn theo tài nguyên, tenant và hành động hay không?
- Nếu dịch vụ xác thực không phản hồi, cấu hình bị thiếu hoặc một thành phần bị chiếm quyền, hệ thống có **từ chối an toàn** và hạn chế tác động lan truyền không?
- Những API, cổng mạng, quyền dịch vụ và dữ liệu nào thực sự cần được mở ra?

Đầu ra của secure design có thể là mô hình luồng dữ liệu, mô hình đe dọa, quy tắc phân quyền, quyết định kiến trúc (ADR), yêu cầu bảo mật và tiêu chí kiểm thử. Secure design không chỉ là một tài liệu tạo một lần; các giả định phải được kiểm tra lại khi bổ sung tính năng hoặc thay đổi hạ tầng.

### Secure coding: hiện thực từng cơ chế như thế nào cho đúng?

Secure coding là việc viết, kiểm tra và duy trì mã nguồn để bảo vệ tính bí mật, tính toàn vẹn và tính sẵn sàng của hệ thống. Các công việc tiêu biểu gồm:

- Kiểm tra và chuẩn hóa dữ liệu tại đúng điểm tiếp nhận; dùng truy vấn có tham số để tránh SQL injection.
- Mã hóa hoặc xác minh mật khẩu bằng cơ chế phù hợp; sử dụng thư viện mật mã được bảo trì thay vì tự tạo thuật toán.
- Kiểm tra phiên, token, quyền truy cập và thời hạn trên từng thao tác cần bảo vệ.
- Xử lý ngoại lệ, timeout và lỗi theo hướng không vô tình cấp thêm quyền hoặc trả dữ liệu nhạy cảm.
- Viết kiểm thử, rà soát mã, phân tích phụ thuộc và xử lý các lỗi như XSS, path traversal, race condition.

Secure coding trả lời câu hỏi **“cơ chế được hiện thực đúng và khó bị khai thác đến đâu?”**. Nhưng nếu bản thiết kế cho phép sai đối tượng truy cập dữ liệu, mã nguồn thực hiện chính xác bản thiết kế ấy vẫn có thể không an toàn.

## 2. So sánh theo quyết định và bằng chứng

| Góc nhìn | Secure design | Secure coding |
| --- | --- | --- |
| Câu hỏi chính | *Có nên cho phép luồng tương tác hoặc quyền này tồn tại?* | *Triển khai và kiểm soát luồng tương tác đó thế nào?* |
| Phạm vi | Kiến trúc, thành phần, ranh giới tin cậy, chính sách và luồng dữ liệu | Hàm, API handler, truy vấn, thư viện, cấu hình và xử lý lỗi cụ thể |
| Thời điểm nổi bật | Trước khi triển khai; xem lại mỗi lần thay đổi kiến trúc hoặc yêu cầu | Trong và sau khi triển khai; qua review, kiểm thử, vận hành |
| Kết quả thường có | Threat model, sơ đồ dữ liệu, ma trận quyền, yêu cầu an toàn, ADR | Mã nguồn, kiểm thử tự động, kết quả review/SAST, bản vá |
| Lỗi điển hình | Tin rằng mạng nội bộ luôn an toàn; cấp quyền quá rộng; không tách tenant | Bỏ sót kiểm tra quyền ở endpoint; ghép chuỗi SQL; lộ stack trace |
| Cách đánh giá | Đe dọa có được nhận diện và kiểm soát ngay trong luồng thiết kế không? | Cơ chế đã được hiện thực đúng và có kiểm thử cho các trường hợp sai/lỗi không? |

Ranh giới này không tuyệt đối: một đoạn mã có thể bộc lộ lỗi thiết kế, còn một quyết định thiết kế có thể liên quan trực tiếp đến cách viết hàm. Điều cốt lõi là **xác định đúng cấp cần sửa** để tránh chỉ vá triệu chứng.

## 3. Ví dụ xuyên suốt: API báo cáo cho nhiều doanh nghiệp

Giả sử một nền tảng SaaS lưu báo cáo của nhiều doanh nghiệp (*tenant*). Người dùng của doanh nghiệp A được xem báo cáo của A, nhưng tuyệt đối không được xem báo cáo của B chỉ bằng cách thay một ID trên URL.

Yêu cầu bảo mật cần diễn đạt thành bất biến:

> Với mọi yêu cầu đọc báo cáo, máy chủ chỉ trả dữ liệu nếu danh tính đã được xác thực có quyền `read` đối với **chính báo cáo đó**, trong đúng ngữ cảnh tenant; nếu không xác minh được quyền thì từ chối.

### 3.1. Mã nguồn có vẻ sạch nhưng thiết kế phân quyền còn thiếu

Ví dụ giả lập sau không ghép SQL thủ công, không dùng đầu vào để chạy lệnh hệ thống và có xử lý trường hợp không tìm thấy bản ghi:

```ts
// Ví dụ thiếu kiểm tra phân quyền: KHÔNG dùng trong production.
app.get('/reports/:id', async (req, res) => {
  const report = await reportRepository.findById(req.params.id);
  if (!report) return res.sendStatus(404);
  return res.json(report);
});
```

Lỗ hổng chính ở đây là **Broken Object Level Authorization (BOLA/IDOR)**: endpoint quyết định trả dữ liệu chỉ dựa vào việc bản ghi tồn tại, chưa dựa vào quyền của người đang gọi đối với tài nguyên. Dùng ID ngẫu nhiên, HTTPS, ORM hay công cụ kiểm tra cú pháp tốt không giải quyết được thiếu sót này.

**Việc cần làm ở cấp design:** xác định chủ thể, tài nguyên, hành động và quy tắc cấp quyền; thiết kế nơi thực thi chính sách và quy định rõ trường hợp từ chối. Một mô hình đơn giản:

```text
Chủ thể (user/service identity)
    + hành động (read/update/delete)
    + tài nguyên (report thuộc tenant nào)
    + ngữ cảnh (vai trò, trạng thái, phạm vi được ủy quyền)
    → Quyết định Allow / Deny
```

Ví dụ hiện thực ở cấp coding, sử dụng API minh họa thay cho một thư viện cụ thể:

```ts
app.get('/reports/:id', async (req, res) => {
  const actor = requireAuthenticatedPrincipal(req); // Server xác minh danh tính
  const report = await reportRepository.findById(req.params.id);

  if (!report) return res.sendStatus(404);
  if (!(await authorization.can(actor, 'read', report))) {
    return res.sendStatus(404); // Không tiết lộ sự tồn tại của báo cáo
  }

  return res.json(toAuthorizedResponse(report));
});
```

Trong môi trường thực tế, `requireAuthenticatedPrincipal`, `authorization.can` và `toAuthorizedResponse` phải là các thành phần đã được triển khai, kiểm thử và áp dụng nhất quán; việc lọc dữ liệu theo tenant nên được bảo vệ thêm tại tầng truy vấn hoặc truy cập dữ liệu. Trả `404` thay `403` là một **lựa chọn chính sách** để hạn chế tiết lộ sự tồn tại của tài nguyên; cần áp dụng nhất quán và vẫn ghi log nội bộ phù hợp.

### 3.2. Ranh giới tin cậy và quyết định kiến trúc

```mermaid
flowchart LR
    U[Người dùng / trình duyệt] -->|Yêu cầu không đáng tin mặc định| A[API]
    A --> I[Xác minh danh tính]
    I --> P[Kiểm tra chính sách theo tài nguyên và tenant]
    P -->|Allow| S[Dịch vụ báo cáo]
    P -->|Deny hoặc không xác định| X[Từ chối]
    S --> D[(Kho dữ liệu báo cáo)]
    D --> S
    S --> A
    A --> U
```

Những điểm cần quyết định **trước khi viết handler**:

1. **Phân loại dữ liệu:** báo cáo và metadata nào là nhạy cảm? Có trường nào không bao giờ được đưa vào response?
2. **Ranh giới tin cậy:** mọi tham số từ trình duyệt, kể cả `tenantId`, `role` hoặc `reportId`, đều không tự chứng minh quyền truy cập. Tenant được chọn phải được đối chiếu với danh tính và phạm vi được phép ở máy chủ.
3. **Nguồn quyết định quyền:** định nghĩa một chính sách chung cho quyền đối với tài nguyên; phân định trách nhiệm giữa API, dịch vụ nghiệp vụ và tầng dữ liệu. Không để một endpoint tự chọn cách diễn giải quyền trái với endpoint khác.
4. **Đặc quyền của dịch vụ:** tài khoản chạy API chỉ có quyền dữ liệu và tác vụ cần thiết. Nếu có nhiều dịch vụ, dùng danh tính và quyền riêng cho từng dịch vụ.
5. **Chế độ lỗi:** nếu không xác minh được danh tính/quyền hoặc bộ đánh giá chính sách không phản hồi, yêu cầu phải bị từ chối; ứng dụng không được mặc định “cho qua”.
6. **Phòng vệ chiều sâu:** giới hạn truy vấn theo tenant, dùng kiểm tra quyền tại ranh giới truy cập, giám sát hành vi bất thường và hạn chế dữ liệu trả về theo nhu cầu.

Ví dụ cho thấy một bản vá handler chỉ xử lý một đường đi cụ thể; một quy tắc phân quyền được thiết kế rõ ràng còn giúp bảo vệ các API mới, tác vụ nền, tính năng xuất dữ liệu và truy cập giữa dịch vụ với dịch vụ.

## 4. Cùng một nguyên tắc, hai cấp áp dụng

| Nguyên tắc | Ở cấp secure design | Ở cấp secure coding |
| --- | --- | --- |
| **Least privilege — đặc quyền tối thiểu** | Phân tách tài khoản dịch vụ; xác định rõ quyền cho từng vai trò và tài nguyên | Chỉ dùng quyền cần thiết; kiểm tra quyền theo từng thao tác; tránh khóa/API token đặc quyền rộng |
| **Secure by default — mặc định an toàn** | Tính năng nhạy cảm, endpoint quản trị và quyền chia sẻ bị đóng nếu chưa được cho phép rõ ràng | Giá trị mặc định không mở quyền; không tự bật chế độ debug, không bỏ qua xác thực khi thiếu cấu hình |
| **Defense in depth — phòng vệ chiều sâu** | Kết hợp xác thực, phân quyền, cô lập tenant, giới hạn mạng, ghi nhận sự kiện và kiểm soát dữ liệu | Kiểm tra đầu vào, truy vấn có tham số, kiểm tra quyền, mã hóa vận chuyển và log có kiểm soát |
| **Fail securely — lỗi theo hướng an toàn** | Quy định khi dịch vụ chính sách, secret store hoặc thành phần bắt buộc gặp lỗi thì phải từ chối hoặc suy giảm chức năng an toàn | Không dùng `catch` để tự động cho phép; thông báo lỗi không rò rỉ bí mật; timeout trả lỗi phù hợp |
| **Minimize attack surface — giảm bề mặt tấn công** | Bỏ API không cần, tách chức năng quản trị, giảm quyền truy cập mạng và dữ liệu được công khai | Xóa endpoint/đường xử lý thừa, tắt debug, tránh đưa thư viện hoặc chức năng không dùng vào bản phát hành |
| **Explicit trust boundaries — ranh giới tin cậy rõ ràng** | Xác định dữ liệu/định danh đi từ trình duyệt, đối tác, hàng đợi và dịch vụ khác vào hệ thống | Xác minh danh tính và tính hợp lệ tại ranh giới; không coi header, claim hoặc tham số chưa được kiểm chứng là nguồn tin cậy |

Phòng vệ chiều sâu không có nghĩa là thêm cơ chế một cách tùy tiện: mỗi lớp phải xử lý một rủi ro xác định, có chủ sở hữu và có thể kiểm thử. Ví dụ, TLS bảo vệ dữ liệu trên đường truyền nhưng **không thay thế** kiểm tra quyền truy cập đối với từng báo cáo.

## 5. Nhìn một quyết định từ kiến trúc đến mã nguồn

Xét yêu cầu “người dùng chỉ được tải tệp do chính tổ chức của họ sở hữu”. Ta có thể chuyển yêu cầu thành chuỗi bằng chứng sau:

| Bước | Câu hỏi/bằng chứng cần có | Sai sót nếu bỏ qua |
| --- | --- | --- |
| Xác định tài sản và đối tượng | Tệp thuộc tenant nào; những vai trò nào được đọc/xóa/chia sẻ? | Không có định nghĩa chính xác về “được phép” |
| Phân tích luồng dữ liệu | Yêu cầu tải đi qua gateway, API, dịch vụ lưu trữ và CDN nào? | Một đường tải tệp phụ bỏ qua kiểm tra quyền |
| Đặt chính sách và ranh giới | Ai ra quyết định, tại điểm nào, bằng thuộc tính đáng tin nào? | Tin `tenantId` do người dùng gửi hoặc mặc định cho phép |
| Chọn cơ chế bảo vệ | Phân quyền theo đối tượng, URL tải tạm có thời hạn/phạm vi hẹp, giới hạn quyền storage | URL tải dùng chung quá lâu hoặc storage công khai ngoài ý muốn |
| Hiện thực | Kiểm tra danh tính/quyền, ký URL an toàn, xử lý lỗi và log | Sai điều kiện `if`, URL không giới hạn thời gian, lộ token |
| Xác minh | Test đúng tenant, sai tenant, hết hạn, thiếu danh tính và lỗi dịch vụ quyền | Chỉ kiểm thử đường đi hợp lệ, bỏ sót trường hợp bị từ chối |

Một cách thực dụng để phân loại khi review:

- Nếu mọi handler đều thực hiện đúng yêu cầu nhưng người không có quyền vẫn được cấp quyền theo yêu cầu ấy, đó chủ yếu là **vấn đề design/chính sách**.
- Nếu chính sách “chỉ chủ sở hữu được đọc” đã rõ nhưng handler bỏ qua hoặc tính sai điều kiện, đó chủ yếu là **vấn đề coding/hiện thực**.
- Nếu không tồn tại nơi thực thi chính sách nhất quán và một số handler bỏ kiểm tra, thường phải **sửa cả hai**: xác lập cơ chế ở cấp kiến trúc và vá các điểm gọi cụ thể.

## 6. Đưa secure design và secure coding vào quy trình phát triển

Đừng đợi đến cuối dự án mới chạy công cụ quét mã. Một chu trình phù hợp cho tính năng mới hoặc thay đổi quan trọng:

1. **Làm rõ yêu cầu an toàn.** Liệt kê tài sản, chủ thể, hành động và các bất biến như “không truy cập chéo tenant”. Định nghĩa điều kiện từ chối, giới hạn dữ liệu và tác động khi phụ thuộc bên ngoài gặp lỗi.
2. **Vẽ luồng dữ liệu và ranh giới tin cậy.** Chỉ rõ nguồn dữ liệu không đáng tin, nơi xác minh danh tính, nơi quyết định quyền, các kho lưu trữ và kết nối ra ngoài.
3. **Mô hình hóa đe dọa.** Xem xét giả mạo danh tính, thay đổi dữ liệu, lộ thông tin, từ chối dịch vụ và leo thang đặc quyền (có thể dùng STRIDE như một khung gợi ý). Xếp ưu tiên theo khả năng xảy ra và tác động thực tế.
4. **Chọn và ghi lại biện pháp.** Thiết kế quyền tối thiểu, cách cô lập, chính sách mặc định, đường đi khi lỗi và các lớp bảo vệ bổ sung. Ghi lý do cho quyết định quan trọng trong tài liệu kiến trúc hoặc ADR.
5. **Triển khai và review mã.** Sử dụng cơ chế bảo mật dùng chung đã được kiểm thử; tránh tự nhân bản logic xác thực/phân quyền. Review cả luồng hợp lệ và luồng bị từ chối.
6. **Xác minh và vận hành.** Kết hợp kiểm thử đơn vị, tích hợp, trường hợp lạm dụng (*abuse cases*), kiểm thử ranh giới tenant, kiểm tra cấu hình, dependency scanning và giám sát sau triển khai. Khi yêu cầu thay đổi, cập nhật threat model và kiểm thử liên quan.

### Mẫu tiêu chí chấp nhận cho API nhiều tenant

Các tiêu chí dưới đây nối trực tiếp một quyết định thiết kế với bài kiểm thử có thể thực thi:

```text
Given người dùng A đã xác thực và chỉ thuộc tenant A
When A yêu cầu đọc báo cáo thuộc tenant B
Then API không trả nội dung/metadata nhạy cảm của báo cáo B
And sự kiện bị từ chối được ghi nhận theo chính sách log

Given bộ kiểm tra quyền không phản hồi hoặc trả trạng thái không xác định
When người dùng yêu cầu đọc báo cáo được bảo vệ
Then API từ chối, không tự suy ra quyền mặc định

Given người dùng A có quyền đọc báo cáo R nhưng không có quyền sửa
When A gửi yêu cầu cập nhật R
Then API từ chối cập nhật và dữ liệu R không đổi
```

Kiểm thử chỉ có giá trị khi bao phủ **quyền theo tài nguyên và điều kiện lỗi**, không chỉ xác nhận rằng một tài khoản đăng nhập thành công. Review thiết kế cũng phải diễn ra ở các lần mở rộng API, mở luồng đồng bộ dữ liệu hoặc thay đổi quyền IAM, vì những thay đổi này có thể tạo đường truy cập mới mà unit test của endpoint cũ không thấy.

## 7. Các ngộ nhận thường gặp

**“Code đã qua SAST nên thiết kế chắc chắn an toàn.”** Công cụ phân tích mã có thể phát hiện nhiều lỗi triển khai, nhưng thường không tự biết quy tắc kinh doanh như “nhân viên chi nhánh A không được duyệt khoản chi của chi nhánh B”. Quy tắc này cần được mô hình hóa và kiểm thử riêng.

**“Hệ thống nội bộ không cần kiểm tra quyền từng tài nguyên.”** Mạng nội bộ, gateway và tài khoản đã đăng nhập không bảo đảm mọi lời gọi đều có quyền như nhau. Một thành phần bị chiếm quyền hoặc cấu hình sai có thể lợi dụng quyền quá rộng.

**“Dùng HTTPS và mã hóa cơ sở dữ liệu là đủ.”** Hai cơ chế bảo vệ các lớp khác nhau. Chúng không quyết định ai được đọc một bản ghi hợp lệ qua API.

**“Secure design chỉ dành cho kiến trúc sư, secure coding chỉ dành cho lập trình viên.”** Kiến trúc sư cần hiểu giới hạn triển khai; lập trình viên cần hiểu mô hình đe dọa, các bất biến và ranh giới tin cậy. Người làm kiểm thử và vận hành phải xác nhận cơ chế còn đúng trong cấu hình thực tế.

**“Đã phân quyền ở giao diện thì API được phép tin giao diện.”** Ẩn nút hoặc màn hình chỉ giúp trải nghiệm người dùng. Máy chủ vẫn phải kiểm tra quyền cho mỗi thao tác cần bảo vệ.

## 8. Tự kiểm tra khả năng phân biệt

**Tình huống A.** Một dịch vụ có quyền `admin` trên toàn bộ cơ sở dữ liệu dù chỉ cần đọc hai bảng. Đây là vấn đề gì?

*Gợi ý:* quyết định cấp quyền cho danh tính dịch vụ thuộc secure design (đặc quyền tối thiểu); cấu hình thực tế và việc dùng credential đúng phạm vi là phần hiện thực/vận hành cần kiểm tra.

**Tình huống B.** Chính sách bắt buộc từ chối khi thiếu token, nhưng một handler dùng `if (!token) return next()` khiến yêu cầu đi tiếp. Đây là vấn đề gì?

*Gợi ý:* yêu cầu thiết kế đã đúng, còn mã nguồn hiện thực sai nguyên tắc mặc định an toàn. Cần sửa handler, bổ sung test cho thiếu token và rà soát các handler dùng cùng cơ chế.

**Tình huống C.** Một tính năng xuất báo cáo mới dùng tài khoản dịch vụ đặc quyền để lấy toàn bộ dữ liệu, rồi lọc theo tenant sau khi nhận kết quả. Đội phát triển đề xuất chỉ thêm một câu lệnh `filter`.

*Gợi ý:* cần xem lại thiết kế luồng dữ liệu và phạm vi quyền; ưu tiên giảm dữ liệu được phép truy xuất từ đầu nguồn, giới hạn quyền service và bảo vệ tại tầng truy vấn. Kiểm tra mã lọc là cần thiết nhưng chưa giải quyết hết hậu quả nếu dịch vụ bị lỗi hoặc bị chiếm quyền.

## Ghi nhớ

- **Secure design** xác định các ranh giới, chính sách và cơ chế để hệ thống **chỉ cho phép điều đúng và giới hạn hậu quả khi có sự cố**.
- **Secure coding** hiện thực những quyết định đó một cách đúng đắn, kiểm thử được và tránh lỗi phát sinh trong mã.
- Một tính năng an toàn cần cả **bất biến bảo mật rõ ràng**, **thực thi nhất quán** và **bằng chứng kiểm thử** cho tình huống hợp lệ, bị từ chối và khi thành phần phụ thuộc gặp lỗi.

Khi chuẩn bị triển khai một API mới, hãy bắt đầu bằng ba câu hỏi: **Ai được làm gì với tài nguyên nào? Ranh giới tin cậy nằm ở đâu? Khi không xác minh được điều kiện cho phép thì hệ thống sẽ làm gì?** Câu trả lời dẫn đến thiết kế an toàn; mã nguồn và kiểm thử phải chứng minh thiết kế đó thực sự được tuân thủ.
