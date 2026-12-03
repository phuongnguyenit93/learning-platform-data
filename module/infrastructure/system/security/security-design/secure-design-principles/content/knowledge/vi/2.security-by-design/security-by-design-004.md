# Gắn principle với risk và control

## 1. Vì sao cần nối ba khái niệm này?

Một cuộc họp thiết kế có thể kết thúc với kết luận: “Áp dụng **least privilege**, **defense in depth** và **secure by default**”. Những nguyên tắc này đúng, nhưng đội phát triển vẫn chưa biết phải thay đổi API nào, quyền nào cần thu hẹp, cần kiểm thử điều gì hoặc cách đánh giá rủi ro sau khi triển khai.

Ở chiều ngược lại, một nhóm có thể thêm xác thực đa yếu tố, tường lửa, mã hóa và cảnh báo chỉ vì đó là các biện pháp bảo mật phổ biến. Nếu rủi ro chính của tính năng là **API trả dữ liệu của tenant khác**, các biện pháp đó không thay thế được kiểm tra quyền ở lớp nghiệp vụ và ràng buộc dữ liệu theo tenant.

Trong cách tiếp cận **security by design**, mỗi quyết định bảo mật cần có đường liên kết giải thích được:

```text
Bối cảnh và tài sản cần bảo vệ
        ↓
Risk: điều gì có thể xảy ra, qua đường nào, gây hậu quả gì?
        ↓
Principle: quy tắc thiết kế nào định hướng cách giảm rủi ro?
        ↓
Control: cơ chế cụ thể nào thực thi quy tắc ấy ở đúng ranh giới?
        ↓
Verification: bằng chứng nào chứng minh control có hiệu lực?
        ↓
Residual risk: còn rủi ro gì, ai chấp nhận hoặc cần xử lý tiếp?
```

Chuỗi này giúp biến nguyên tắc trừu tượng thành công việc kỹ thuật có thể rà soát, triển khai và kiểm thử. Bài học nằm trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, tập trung vào vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá lựa chọn kiến trúc **trước khi viết code**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chính xác **risk**, **security principle**, **control** và **evidence**; tránh nhầm nguyên tắc với cấu hình cụ thể.
2. Tạo một chuỗi truy vết từ tình huống rủi ro đến nguyên tắc, kiểm soát và tiêu chí kiểm chứng.
3. Chọn điểm thực thi kiểm soát theo ranh giới tin cậy và trách nhiệm thành phần.
4. So sánh hiệu lực các kiểm soát, phát hiện lỗ hổng trong chuỗi bảo vệ và đánh giá rủi ro còn lại.
5. Viết bảng ánh xạ có thể dùng trong review kiến trúc, kế hoạch triển khai hoặc kiểm thử bảo mật.

## 2. Phân biệt risk, principle, control và evidence

| Thành phần | Trả lời câu hỏi | Bản chất | Ví dụ |
| --- | --- | --- | --- |
| **Risk (rủi ro)** | Chuyện xấu nào có thể xảy ra, với ai và hậu quả gì? | Kịch bản gắn tài sản, mối đe dọa, điều kiện và tác động | Giảng viên trường A tải được điểm trường B khi thay ID trong yêu cầu |
| **Principle (nguyên tắc)** | Khi thiết kế, nên tuân theo quy tắc tổng quát nào? | Định hướng tương đối bền vững, áp dụng ở nhiều hệ thống | Least privilege; complete mediation; secure defaults |
| **Control (kiểm soát)** | Cơ chế nào, ở đâu, do ai vận hành để giảm rủi ro? | Quy tắc/chức năng/cấu hình/quy trình có thể triển khai | API kiểm tra quyền trên lớp và tenant; truy vấn luôn giới hạn theo tenant |
| **Evidence (bằng chứng)** | Chúng ta biết cơ chế hoạt động nhờ đâu? | Kết quả kiểm thử, cấu hình, log kiểm toán hoặc bằng chứng vận hành | Test đổi `courseId` sang tenant khác và nhận kết quả từ chối |
| **Residual risk (rủi ro còn lại)** | Sau kiểm soát, điều gì vẫn có thể xảy ra? | Phần rủi ro chưa bị loại bỏ, cần được đánh giá | Tài khoản giảng viên bị chiếm vẫn có thể xuất dữ liệu thuộc lớp của họ |

**Risk không đồng nghĩa với vulnerability.** “Không kiểm tra quyền theo tenant” là một *điểm yếu*. Kịch bản “người dùng đổi mã lớp và đọc dữ liệu tenant khác, làm lộ điểm số” mới mô tả rủi ro và hậu quả. Thiếu cách diễn đạt kịch bản, nhóm có thể sửa một đường đi mà bỏ sót những đường khác.

**Principle không đồng nghĩa với control.** “Áp dụng least privilege” là hướng thiết kế; “worker dùng tài khoản chỉ có quyền đọc bảng điểm trong phạm vi được cấp” mới là kiểm soát có thể triển khai và xem xét hiệu lực.

**Control không đồng nghĩa với evidence.** Viết “đã có phân quyền” trong tài liệu chưa chứng minh rằng đường tải báo cáo hay job nền đều bị chặn khi không có quyền. Phải có điều kiện kiểm tra và kết quả phù hợp.

### Một công thức viết rủi ro hữu ích

> Nếu **[tác nhân hoặc sự kiện]** khai thác **[đường đi / điều kiện]** đối với **[tài sản]** thì có thể dẫn đến **[hậu quả]**.

Ví dụ:

> Nếu người dùng đã đăng nhập sửa `courseId` khi gọi API xuất bảng điểm và máy chủ không ràng buộc quyền với lớp, họ có thể lấy điểm của người học ngoài phạm vi được cấp, gây lộ dữ liệu cá nhân.

Mô tả này làm rõ tài sản, điều kiện, tác động và nơi cần đặt kiểm soát. Các mức khả năng xảy ra và tác động được đánh giá sau khi hiểu ngữ cảnh thực tế, không tự động suy ra từ tên lỗ hổng.

## 3. Một risk có thể cần nhiều principle và nhiều control

Quan hệ giữa ba khái niệm **không phải một-một**:

- Một rủi ro có thể cần nhiều nguyên tắc. Rủi ro lộ dữ liệu chéo tenant liên quan **kiểm tra quyền nhất quán**, **đặc quyền tối thiểu**, **mặc định từ chối** và **phòng vệ chiều sâu**.
- Một nguyên tắc có thể dẫn đến nhiều kiểm soát. **Least privilege** áp dụng cho vai trò người dùng, danh tính dịch vụ, quyền kết nối CSDL, quyền truy cập kho tệp và công cụ vận hành.
- Một kiểm soát có thể giảm nhiều rủi ro. Ràng buộc truy vấn theo tenant giúp giảm truy cập chéo trong màn hình xem, báo cáo, API tìm kiếm và thao tác theo lô, miễn là mọi đường truy cập đều sử dụng đúng cơ chế ấy.
- Một kiểm soát có thể không đủ hiệu quả nếu điểm thực thi sai. Giới hạn quyền ở giao diện không ngăn được người dùng gọi trực tiếp API.

Một sơ đồ quan hệ:

```mermaid
flowchart TD
    R["R-01: Lộ điểm của tenant khác"]
    R --> P1["Complete mediation"]
    R --> P2["Least privilege"]
    R --> P3["Defense in depth"]
    P1 --> C1["Kiểm tra quyền trên từng tài nguyên tại API"]
    P2 --> C2["Thu hẹp quyền của worker / tài khoản dữ liệu"]
    P3 --> C3["Giới hạn truy vấn theo tenant tại lớp dữ liệu"]
    C1 --> E1["Test truy cập chéo lớp và chéo tenant"]
    C2 --> E2["Kiểm tra quyền dịch vụ thực tế"]
    C3 --> E3["Test truy vấn và phân vùng dữ liệu"]
```

Trong bảng truy vết, có thể ghi nhiều nguyên tắc hoặc kiểm soát cho cùng một rủi ro, nhưng phải nêu rõ **vai trò của từng kiểm soát** và tránh tính nhiều lần tác dụng của các lớp không độc lập.

## 4. Các nguyên tắc và dạng rủi ro thường gặp

Bảng sau là **gợi ý đặt câu hỏi**, không phải danh sách công cụ bắt buộc. Một lựa chọn đúng còn tùy thuộc tài sản, mô hình triển khai và đối tượng có thể tấn công.

| Principle | Loại rủi ro giúp giảm | Control có thể cân nhắc | Điều cần kiểm chứng |
| --- | --- | --- | --- |
| **Least privilege — đặc quyền tối thiểu** | Khóa dịch vụ hoặc tài khoản bị lộ gây tác động diện rộng | Quyền theo hành động/tài nguyên, vai trò CSDL hẹp, tách quyền đọc/ghi, quyền có thời hạn | Danh tính chỉ làm được thao tác được cấp, kể cả khi gọi trực tiếp |
| **Secure defaults / deny by default — mặc định an toàn** | Tài nguyên mới được mở quyền ngoài ý muốn; thiếu cấu hình dẫn đến cho phép | Tệp riêng tư mặc định, chính sách từ chối khi không khớp rule, tính năng quản trị tắt nếu chưa cấu hình | Người dùng mới, tài nguyên mới và trường hợp thiếu rule không có quyền ngoài dự kiến |
| **Defense in depth — phòng vệ chiều sâu** | Một lớp bảo vệ bị qua mặt dẫn đến mất toàn bộ tài sản | Quyền tại API, giới hạn ở truy vấn, mạng phân đoạn, giới hạn quyền kho tệp, giám sát | Khi mô phỏng một lớp lỗi, lớp khác còn hạn chế được tác động nào |
| **Fail securely / fail closed — lỗi theo hướng an toàn** | Timeout hoặc lỗi kiểm tra quyền biến thành cấp quyền | Không trả dữ liệu khi không xác minh được quyền; thông báo lỗi an toàn; circuit breaker/khôi phục phù hợp | Mất kết nối policy service không làm API cho phép thêm |
| **Complete mediation — kiểm tra mọi lần truy cập** | Đường tải phụ, API mới hoặc tác vụ nền đi vòng qua phân quyền | Điểm kiểm tra quyền nhất quán khi đọc/sửa/xuất/tải; xác minh lại khi quyền thay đổi | Mọi đường tới cùng tài sản áp dụng chính sách phù hợp |
| **Minimize attack surface — giảm bề mặt tấn công** | Cổng, endpoint hoặc tính năng dư thừa tạo thêm cơ hội tấn công | Tắt debug, đóng cổng không dùng, giới hạn quyền API, loại bỏ tích hợp thừa | Danh mục điểm vào và cấu hình môi trường vận hành khớp thiết kế |
| **Separation of duties — phân tách trách nhiệm** | Một danh tính có thể tự tạo và phê duyệt thao tác nhạy cảm | Phân vai yêu cầu/phê duyệt; tách quyền triển khai và cấp quyền | Một tài khoản đơn lẻ không tự hoàn thành cả quy trình bị kiểm soát |
| **Economy of mechanism — cơ chế đơn giản** | Nhiều ngoại lệ và lối đi khiến chính sách khó đánh giá | Cơ chế ủy quyền thống nhất, ít trường hợp đặc biệt, thư viện chuẩn | Đường đi kiểm tra quyền có thể truy vết và kiểm thử dễ dàng |

Một số phân biệt quan trọng:

**Secure defaults** nói về **trạng thái trước khi cấp quyền hoặc cấu hình đầy đủ**. **Fail securely** nói về **hành vi khi quá trình xử lý hoặc kiểm tra thất bại**. Một API có thể mặc định từ chối người dùng chưa có vai trò nhưng vẫn mở quyền khi dịch vụ ủy quyền timeout; khi đó chỉ đạt một trong hai nguyên tắc.

**Least privilege** giới hạn quyền mà danh tính *có thể sử dụng*; **complete mediation** yêu cầu mọi thao tác truy cập đều qua kiểm tra thích hợp. Một tài khoản worker chỉ được đọc một nhóm dữ liệu vẫn cần được xác minh khi yêu cầu vượt phạm vi.

**Defense in depth** đòi hỏi các lớp bảo vệ có giá trị bổ sung. Hai bộ lọc giống hệt nhau cùng tin một `tenantId` do client tự khai báo không nhất thiết tạo thành hai lớp độc lập. Cần xem xét khả năng cùng thất bại vì một giả định chung.

## 5. Đi từ risk đến control theo một quy trình có thể lặp lại

### Bước 1 — Mô tả bối cảnh và tài sản

Ghi ai sử dụng tính năng, dữ liệu di chuyển qua đâu, ai sở hữu dữ liệu, điểm vào và ranh giới tin cậy. Chỉ cần sơ đồ đủ để review; không cần vẽ tất cả chi tiết hạ tầng.

Ví dụ: người dùng gửi yêu cầu xuất điểm → API → hàng đợi → worker → CSDL → kho tệp → người tải. Các ranh giới cần xem gồm client/API, API/worker, worker/CSDL, API/kho tệp và giữa các tenant.

### Bước 2 — Viết risk scenario có hậu quả

Tránh ghi “SQL injection”, “IDOR”, “thiếu xác thực” như kết luận cuối cùng. Những nhãn này là manh mối để tìm điểm yếu; mô tả rủi ro cần có đường đi và hậu quả.

Ví dụ: “Nếu người dùng đổi ID của job xuất báo cáo và API chỉ kiểm tra đăng nhập, họ có thể tải báo cáo của người khác, dẫn đến lộ điểm số”.

### Bước 3 — Chọn principle trả lời đúng nguyên nhân

Hỏi: Điều gì trong thiết kế cần thay đổi để chặn kịch bản? Với job có ID đoán được, nguyên tắc trung tâm là **complete mediation** và **default deny**; giảm khả năng đoán ID có thể hữu ích nhưng không thay thế quyền.

### Bước 4 — Thiết kế control cụ thể

Mỗi control nên mô tả đủ:

1. **Điểm thực thi:** API, policy service, worker, cơ sở dữ liệu, kho tệp hay quy trình vận hành?
2. **Dữ liệu tin cậy dùng ra quyết định:** danh tính được xác thực, tenant từ phía server, quan hệ sở hữu được xác minh hay tham số từ client?
3. **Quy tắc cho phép/từ chối:** điều kiện nào cho phép; thiếu thông tin thì làm gì?
4. **Chủ sở hữu:** nhóm phát triển, nền tảng, bảo mật, vận hành hoặc chủ dữ liệu chịu trách nhiệm?
5. **Giới hạn hiệu lực:** đường đi hay tình huống nào control chưa bao phủ?

Ví dụ control đủ cụ thể:

> Trước mỗi yêu cầu `GET /exports/{jobId}/download`, API xác thực người gọi, tra cứu job trong phạm vi tenant phía server, kiểm tra người gọi còn quyền xem dữ liệu gốc và chỉ sau đó đọc tệp riêng tư. Khi tra cứu quyền thất bại, không cấp đường tải.

### Bước 5 — Chọn verification chứng minh điều đã hứa

Phát biểu bằng điều kiện kiểm thử trước khi triển khai:

- Chủ sở hữu hợp lệ tải được báo cáo.
- Người dùng không được phân quyền nhưng biết `jobId` không thể tải báo cáo.
- Người dùng thuộc tenant khác không thể truy xuất job qua API.
- Quyền bị thu hồi thì các lượt tải tiếp theo bị từ chối theo chính sách.
- Nếu dịch vụ quyền timeout, API không trả nội dung hoặc URL tải.

**Tăng độ tin cậy của bằng chứng:** thử cả đường cho phép và đường từ chối; với ranh giới quan trọng, kiểm thử tích hợp là thiết yếu để chứng minh chính sách thực thi qua nhiều thành phần. Unit test của một hàm `canDownload()` không chứng minh endpoint thực tế luôn gọi hàm đó.

### Bước 6 — Đánh giá residual risk và quyết định xử lý tiếp

Ngay cả khi kiểm tra quyền đúng, tài khoản có quyền thật vẫn có thể bị chiếm; người được phép tải có thể tự chia sẻ tệp. Cần xem xét xác thực mạnh hơn, theo dõi xuất dữ liệu bất thường, giới hạn lưu giữ và trách nhiệm quản trị dữ liệu. Không nên tuyên bố “đã loại bỏ rủi ro” chỉ vì một control đã được thêm.

## 6. Ví dụ xuyên suốt: bảo vệ chức năng xuất bảng điểm

### 6.1. Kiến trúc ban đầu và các ranh giới tin cậy

Giả sử hệ thống hỗ trợ nhiều cơ sở đào tạo trên cùng nền tảng. Giảng viên có thể tạo job xuất bảng điểm; worker tạo CSV vào kho tệp; API cung cấp đường tải.

```mermaid
flowchart LR
    U["Giảng viên / người dùng"] -->|"courseId, jobId"| A["API"]
    A -->|"Tạo job"| Q[("Hàng đợi")]
    Q --> W["Export worker"]
    W --> D[("CSDL đa tenant")]
    W --> O[("Kho lưu trữ báo cáo")]
    U -->|"Yêu cầu tải"| A
    A -->|"Đọc khi đã kiểm tra quyền"| O
```

Để tạo bảng risk–principle–control, nhóm cần tìm các điểm có thể làm sai **bí mật dữ liệu**, **toàn vẹn quy trình** và **tính sẵn sàng**, bao gồm cả đường xử lý bất đồng bộ.

### 6.2. Bảng ánh xạ hoàn chỉnh

| Risk ID và kịch bản | Principle chủ đạo | Control cụ thể | Bằng chứng cần có |
| --- | --- | --- | --- |
| **R-01:** Giảng viên sửa `courseId` và xuất điểm lớp khác | Complete mediation, least privilege | API kiểm tra quyền `exportGrades` trên lớp thuộc tenant từ phiên xác thực; truy vấn giới hạn theo tenant/lớp | Test truy cập chéo lớp và chéo tenant tại API, kiểm tra phạm vi truy vấn |
| **R-02:** Người dùng biết `jobId` tải báo cáo của người khác | Default deny, complete mediation | Mỗi lần tải xác thực, kiểm tra quyền trên job và dữ liệu gốc; bucket không công khai | Test ID đoán được, quyền bị thu hồi, bucket không trả nội dung trực tiếp |
| **R-03:** Worker bị chiếm và đọc toàn bộ dữ liệu hoặc sửa điểm | Least privilege, defense in depth | Danh tính worker chỉ được thực hiện các thao tác cần thiết; phạm vi dữ liệu hạn chế; tách quyền sửa điểm | Test quyền bị từ chối, rà soát IAM/CSDL và kiểm thử truy vấn ngoài phạm vi |
| **R-04:** Policy service timeout, API tự động chấp nhận | Fail securely, secure defaults | Quy tắc quyết định quyền trả lỗi/từ chối an toàn; tính sẵn sàng của policy service được thiết kế riêng | Test timeout, mất kết nối, phản hồi không hợp lệ và trạng thái fallback |
| **R-05:** URL công khai bị chia sẻ dẫn đến lộ điểm | Secure defaults, minimize attack surface | Kho tệp riêng tư; API tải có quyền hoặc URL ký giới hạn thời hạn và phạm vi theo yêu cầu nghiệp vụ | Kiểm tra cấu hình kho, thử URL không xác thực, URL hết hạn và trường hợp thu hồi quyền |
| **R-06:** Spam tạo job khiến CSDL/CPU quá tải | Minimize attack surface, defense in depth | Hạn mức tạo job theo danh tính/tenant, giới hạn độ lớn báo cáo, quota worker và hàng đợi | Load test vượt quota, thử nhiều job đồng thời, đo mức ảnh hưởng các tenant |
| **R-07:** Báo cáo cũ còn tồn tại sau khi hết nhu cầu | Secure defaults, least privilege | Chính sách giữ/xóa báo cáo, hạn chế thời hạn truy cập và quyền đọc của dịch vụ | Kiểm tra vòng đời tệp, đối tượng hết hạn và quyền đọc sau khi xóa |
| **R-08:** Cơ chế debug công khai làm lộ tên tệp hoặc token | Minimize attack surface, fail securely | Tắt debug ở production; lọc bí mật khỏi log/phản hồi; giới hạn truy cập log | Soát cấu hình môi trường, kiểm tra mẫu log và phản hồi lỗi |

Các dòng phải gắn với **rủi ro thực tế của hệ thống**. Nếu sản phẩm không có nhiều tenant, R-01 cần điều chỉnh theo phạm vi sở hữu khác (người dùng, nhóm, lớp); không duy trì một hàng rủi ro chỉ vì mẫu có sẵn.

### 6.3. Phân tích sâu một hàng: R-01

**Risk:** Người dùng vượt quyền bằng cách gửi `courseId` của lớp khác.

**Principle:** *Complete mediation* yêu cầu kiểm tra quyền tại mỗi đường truy cập; *least privilege* giới hạn phạm vi dữ liệu và quyền mà dịch vụ có thể sử dụng; *defense in depth* bổ sung ràng buộc ở lớp truy cập dữ liệu.

**Control tại API:** xác định tenant từ danh tính đã xác thực; chỉ chấp nhận thao tác `exportGrades` nếu chính sách cho phép người đó xuất dữ liệu của lớp cụ thể.

**Control tại dữ liệu:** truy vấn phải giới hạn theo cả lớp và tenant đã được hệ thống xác định; quyền của danh tính kết nối dữ liệu được thu hẹp nếu kiến trúc cho phép. Có thể cân nhắc cơ chế chính sách cấp CSDL khi phù hợp, nhưng vẫn cần xem cách truyền ngữ cảnh và thử nghiệm tránh truy cập chéo.

```ts
// Pseudocode: tên hàm và cơ chế xác thực tùy ứng dụng.
async function requestExport(request) {
  const actor = requireAuthenticatedUser(request);

  // Tenant lấy từ ngữ cảnh đã xác thực, không tin trường do client gửi.
  const course = await courseRepo.findByTenantAndId(
    actor.tenantId,
    request.params.courseId
  );
  if (!course) return notFound();

  const permission = await policy.can(actor, "exportGrades", course);
  if (!permission) return forbidden();

  const job = await exportRepo.create({
    tenantId: actor.tenantId,
    courseId: course.id,
    requestedBy: actor.id
  });
  return accepted({ jobId: job.id });
}
```

Đoạn mã chỉ minh họa kiểm tra trước khi tạo job. Nó **không chứng minh toàn bộ quy trình an toàn**: worker còn phải giới hạn phạm vi đọc và xử lý quyền có thể thay đổi trong thời gian chờ; API tải cần kiểm tra quyền riêng; việc tạo job và đưa vào hàng đợi cần có phương án xử lý lỗi và trùng lặp.

**Evidence:** API trả từ chối khi actor thử lớp không thuộc phạm vi; truy vấn CSDL không thể trả bản ghi của tenant khác; worker không thể dùng job bị sửa để mở rộng phạm vi; API tải không truy cập được báo cáo nếu không còn quyền.

**Residual risk:** Người có quyền hợp lệ vẫn có thể cố ý hoặc vô ý tiết lộ báo cáo sau khi tải. Cân nhắc kiểm soát xuất dữ liệu, chính sách lưu giữ và giám sát theo yêu cầu bảo vệ thông tin.

### 6.4. Phân tích sâu một hàng khác: R-04

**Risk:** Dịch vụ xác minh quyền trả timeout; API coi mọi yêu cầu là được phép để tránh gián đoạn. Đây là rủi ro **do thiết kế đường lỗi**.

**Principle:** *Fail securely* và *secure defaults*. Nếu không đủ dữ liệu để cho phép thao tác nhạy cảm thì không được mặc định cấp quyền.

**Control:** client nhận phản hồi lỗi có kiểm soát; API không tạo job hoặc cấp URL tải; sự cố được ghi nhận ở kênh vận hành; áp dụng timeout, dự phòng, cơ chế khôi phục và chính sách cache quyền được thiết kế rõ.

**Evidence:** mô phỏng các tình huống dịch vụ quyền trả timeout, lỗi 5xx, dữ liệu không hợp lệ hoặc mất kết nối. Xác minh không có đường nào cấp quyền ngoài ý muốn.

**Đánh đổi:** từ chối thao tác nhạy cảm khi không kiểm tra được quyền có thể giảm tính sẵn sàng. Cần giải bài toán sẵn sàng bằng thiết kế dự phòng và xử lý sự cố, không giải bằng cách bỏ qua kiểm tra quyền.

## 7. Phân loại control để không nhầm phòng ngừa với phát hiện

Kiểm soát có thể có các mục đích khác nhau:

| Loại control | Mục đích | Ví dụ với xuất bảng điểm | Giới hạn |
| --- | --- | --- | --- |
| **Preventive — phòng ngừa** | Ngăn hành động không được phép xảy ra | Kiểm tra quyền trên lớp/tenant; bucket riêng tư | Có thể bị cấu hình sai hoặc bỏ sót đường đi |
| **Detective — phát hiện** | Nhận biết hành vi bất thường hoặc sự cố | Cảnh báo lượng xuất báo cáo tăng đột biến | Có thể chỉ phát hiện sau khi dữ liệu đã được đọc |
| **Corrective / recovery — khắc phục, phục hồi** | Giảm thiệt hại hoặc đưa hệ thống về trạng thái an toàn | Thu hồi quyền/token, xóa đường tải, xử lý và phục hồi sau sự cố | Không nhất thiết thu hồi được dữ liệu đã bị tiết lộ |

Ví dụ, ghi log truy cập chéo tenant là cần thiết cho điều tra nhưng không thay thế việc **từ chối truy cập**. Khi lập bảng truy vết, hãy chỉ rõ kiểm soát nào chặn, kiểm soát nào phát hiện và kiểm soát nào hỗ trợ phục hồi, để tránh đánh giá một hệ thống được bảo vệ quá mức.

Ngoài ra, phân biệt:

- **Design control:** quy định kiến trúc cần có, ví dụ mọi tải báo cáo đi qua cổng kiểm tra quyền.
- **Implementation control:** hiện thực cơ chế ấy, ví dụ middleware/policy trong API và chính sách kho tệp.
- **Operational control:** bảo đảm cơ chế duy trì đúng, ví dụ giám sát cấu hình công khai, rà soát quyền định kỳ và phản ứng khi cảnh báo.

Một design control chưa được triển khai hoặc không được duy trì không nên được tính là đã giảm rủi ro trong môi trường vận hành.

## 8. Đánh giá hiệu lực của chuỗi risk → principle → control

### 8.1. Kiểm tra coverage: đường đi nào chưa được bảo vệ?

Với một tài sản nhạy cảm, liệt kê các đường truy cập thực tế: xem trên UI, API tìm kiếm, API xuất tệp, endpoint tải, worker chạy nền, báo cáo quản trị và tích hợp đối tác. Sau đó kiểm tra từng đường đã có control phù hợp hay chưa.

Ví dụ, một báo cáo được tạo sau khi API kiểm tra quyền nhưng lưu với URL công khai chưa đáp ứng mục tiêu bí mật dữ liệu; đường tải có thể bỏ qua hoàn toàn kiểm soát ở API tạo báo cáo.

**Câu hỏi kiểm tra:** Control này bảo vệ *mọi đường* có thể dẫn đến tài sản hay chỉ đường đi mà nhóm đang demo?

### 8.2. Kiểm tra independence: các lớp có thể thất bại cùng lúc không?

Hai lớp kiểm soát cùng lấy tenant từ tham số `tenantId` client gửi có cùng giả định đầu vào và cùng có thể cho phép truy cập chéo tenant. Tăng số lớp trên sơ đồ chưa chắc làm giảm rủi ro nếu cả hai cùng tin nguồn chưa được xác minh.

**Câu hỏi kiểm tra:** Khi một giả định hoặc một thành phần bị xâm nhập, lớp bảo vệ khác có còn độc lập để hạn chế hậu quả?

### 8.3. Kiểm tra failure: trạng thái khi xác minh không thành công

Không chỉ thử đúng/sai quyền. Cần thử policy service timeout, mất kết nối CSDL, phản hồi không hợp lệ, đối tượng đã bị xóa, thông điệp trong hàng đợi bị phát lại hoặc quyền thay đổi khi job đang chờ.

**Câu hỏi kiểm tra:** Trường hợp thiếu thông tin có vô tình đi vào nhánh “cho phép” không?

### 8.4. Kiểm tra operation: control có được duy trì?

Ngay cả cơ chế thiết kế đúng cũng có thể mất hiệu lực vì sai cấu hình, quyền dịch vụ mở rộng theo thời gian, endpoint mới không áp dụng kiểm tra hoặc log không được theo dõi.

**Câu hỏi kiểm tra:** Có người chịu trách nhiệm, điều kiện giám sát và thời điểm xem xét lại control khi thay đổi kiến trúc?

### 8.5. Đánh giá rủi ro còn lại

Sau khi chọn và kiểm chứng kiểm soát, đánh giá lại **khả năng xảy ra** và **tác động** với giả định kiểm soát đang hoạt động. Không tự động ghi mức rủi ro còn lại là “thấp”; cần nêu lý do.

Ví dụ:

- Trước kiểm soát: người dùng đã đăng nhập có thể thay ID để tải báo cáo của bất kỳ lớp nào; tác động có thể lớn.
- Sau kiểm soát: thao tác ngoài lớp và ngoài tenant bị chặn, kho tệp mặc định riêng tư; rủi ro vượt quyền trực tiếp giảm.
- Phần còn lại: tài khoản được phép có thể bị chiếm, người dùng có quyền có thể chia sẻ báo cáo, hoặc một lỗi triển khai mới làm rò đường tải.

Nếu rủi ro còn lại vượt ngưỡng chấp nhận của tổ chức, cần bổ sung hoặc thay đổi kiểm soát, thay đổi tính năng, giới hạn phạm vi hoặc trình chủ sở hữu rủi ro ra quyết định. Ngưỡng chấp nhận không nên do lập trình viên tự giả định khi thiếu yêu cầu nghiệp vụ.

## 9. Mẫu risk–principle–control matrix dùng trong review

Một mẫu thực tế cần giúp reviewer **theo dấu được từ lý do đến bằng chứng**:

| Trường | Cách ghi | Ví dụ |
| --- | --- | --- |
| **Risk ID** | Định danh ổn định để nối ticket/decision/test | R-02 |
| **Asset & scenario** | Tài sản, tác nhân, đường lạm dụng, hậu quả | Job ID bị đoán, báo cáo điểm của người khác bị tải |
| **Likelihood & impact** | Mức và lý do theo bối cảnh | Khả năng trung bình, tác động cao: dữ liệu nhạy cảm |
| **Principle** | Quy tắc định hướng, nói rõ vì sao phù hợp | Complete mediation: kiểm tra mọi lần tải |
| **Control ID & placement** | Cơ chế cụ thể, điểm thực thi | C-02: API xác minh quyền theo job và tenant |
| **Owner** | Người/nhóm chịu trách nhiệm triển khai, vận hành | Nhóm backend; nhóm platform quản lý bucket |
| **Verification** | Test/config/evidence mong đợi | T-02: user khác gọi URL tải bị từ chối |
| **Residual risk** | Phần chưa được giải quyết; phương án xử lý | Người được cấp quyền có thể chia sẻ tệp đã tải |
| **Status** | Đề xuất / triển khai / đã kiểm chứng | Đã kiểm chứng sau test và kiểm tra cấu hình |

Khi nhiều rủi ro dùng chung một control, cùng một Control ID có thể được tham chiếu ở nhiều hàng. Khi một rủi ro cần nhiều control, hãy liệt kê rõ từng control và bằng chứng liên quan; không dùng câu chung như “đã bảo mật”.

### Quy tắc đặt tên và tiêu chí chấp nhận

Ví dụ về một hàng đủ rõ để đưa vào công việc triển khai:

```text
RISK R-02
Asset: Tệp bảng điểm đã xuất.
Scenario: Người không được cấp quyền biết jobId và gọi API tải.
Impact: Lộ điểm số ngoài phạm vi cho phép.

PRINCIPLE
Complete mediation; secure defaults.

CONTROL C-02
API xác thực và kiểm tra quyền trên job + dữ liệu gốc mỗi lần tải;
bucket riêng tư, không có ACL công khai.
Owner: Backend (API), Platform (bucket/IAM).

VERIFICATION T-02
- Chủ sở hữu còn quyền tải được tệp.
- Tài khoản khác tenant hoặc đã mất quyền không tải được.
- URL kho tệp trực tiếp không cho truy cập công khai.
- Lỗi policy service không trả dữ liệu hoặc cấp URL tải.

RESIDUAL RISK
Người có quyền có thể chia sẻ bản sao tệp đã tải.
Đánh giá thêm chính sách kiểm soát xuất dữ liệu và thời gian lưu giữ.
```

## 10. Lỗi thường gặp khi ánh xạ

### Lỗi 1: Gắn principle theo khẩu hiệu

**Sai:** “Rủi ro rò rỉ dữ liệu → defense in depth → có nhiều lớp bảo mật”.

**Tốt hơn:** “Rủi ro lộ dữ liệu chéo tenant → complete mediation và defense in depth → API kiểm tra quyền trên lớp, truy vấn giới hạn theo tenant, kho báo cáo riêng tư; kiểm thử truy cập chéo ở cả ba đường”.

Nguyên tắc chỉ có giá trị khi ảnh hưởng đến một **quyết định thiết kế cụ thể**.

### Lỗi 2: Chọn control theo công nghệ đang có

**Sai:** “Đã triển khai WAF, vậy rủi ro truy cập sai tài nguyên được xử lý”.

WAF có thể hữu ích với một số mẫu tấn công, nhưng không thay thế quyền trên đối tượng nghiệp vụ. Hãy quay về điều kiện gây rủi ro: người gọi có được phép đọc **đối tượng này** không?

### Lỗi 3: Chỉ có kiểm thử cho đường thành công

**Sai:** “Giảng viên được phân công xuất điểm thành công”.

Kết quả này chứng minh một phần tính năng hoạt động, chưa chứng minh rằng học viên, giảng viên lớp khác, người ngoài tenant hoặc người bị thu hồi quyền đều bị từ chối.

### Lỗi 4: Coi logging là biện pháp ngăn chặn

Log và cảnh báo phát hiện dấu hiệu sự cố; chúng không sửa việc API cấp dữ liệu sai. Hãy đặt **preventive control** tại đường truy cập, sau đó bổ sung **detective control** nếu cần.

### Lỗi 5: Không xét rủi ro phát sinh từ control

Một giải pháp kiểm soát tập trung có thể tạo điểm lỗi chung; cache quyền có thể bị cũ; cơ chế tải qua API có thể gây quá tải. Cần đánh giá ảnh hưởng tới tính sẵn sàng, vận hành và vòng đời quyền khi chọn phương án.

### Lỗi 6: Kết luận đã an toàn vì control “đã được viết”

Control có thể tồn tại trong tài liệu nhưng chưa được triển khai, có thể có code nhưng chưa được gọi, hoặc được triển khai đúng nhưng cấu hình production mở quyền. Trạng thái “đã kiểm chứng” chỉ phù hợp khi có bằng chứng từ đường đi và môi trường liên quan.

## 11. Bài tập thực hành: ánh xạ cho webhook chấm bài

Một ứng dụng học tập gửi bài nộp tới dịch vụ chấm tự động bên ngoài. Đối tác gửi kết quả về `POST /webhooks/grading`; dịch vụ nội bộ cập nhật điểm trong CSDL.

Nhóm nhận diện ba tình huống:

- **A:** Kẻ tấn công tự gửi webhook giả để đổi điểm học viên.
- **B:** Đối tác gửi lại một kết quả cũ sau khi bài đã được chấm lại, làm ghi đè điểm mới.
- **C:** Danh tính dịch vụ nhận webhook có quyền sửa toàn bộ dữ liệu trong CSDL, nên khi bị xâm nhập có thể sửa nhiều tài sản khác ngoài điểm.

Hãy điền cho từng tình huống: **risk scenario**, **principle**, **control đặt ở đâu**, **verification** và **residual risk**. Với mỗi control, xác định đó là phòng ngừa, phát hiện hay khắc phục.

### Gợi ý lời giải

| Risk | Principle | Control và điểm thực thi | Verification | Residual risk |
| --- | --- | --- | --- | --- |
| **A:** Webhook giả dẫn đến sửa điểm | Complete mediation, secure defaults | Tại cổng webhook: xác minh nguồn bằng chữ ký hoặc cơ chế xác thực phù hợp; liên kết kết quả với job hợp lệ; mặc định từ chối nguồn không xác minh được | Gửi webhook thiếu chữ ký/sai chữ ký/không có job; điểm không đổi | Thông tin xác thực webhook có thể bị lộ; cần bảo vệ và xoay vòng khóa |
| **B:** Sự kiện cũ ghi đè kết quả mới | Fail securely, defense in depth | Tại xử lý nghiệp vụ: kiểm tra trạng thái/version của job và bài nộp; áp dụng idempotency và ràng buộc cập nhật hợp lệ | Phát lại webhook và gửi kết quả cũ sau kết quả mới; điểm cuối cùng giữ đúng quy tắc | Tranh chấp giữa các lần cập nhật; cần quy tắc ưu tiên có thẩm quyền |
| **C:** Thành phần webhook bị chiếm làm sửa dữ liệu diện rộng | Least privilege, separation of duties | Tại dịch vụ và CSDL: tách quyền nhận sự kiện khỏi quyền quản trị; định danh dịch vụ chỉ dùng được các thao tác nghiệp vụ cần thiết | Thử thao tác sửa bảng khác, thao tác quản trị và dữ liệu ngoài phạm vi; phải bị từ chối | Quyền hợp lệ của thành phần vẫn có thể bị lạm dụng; cần theo dõi bất thường |

Ví dụ A cho thấy một chữ ký hợp lệ chứng minh thông điệp phù hợp với cơ chế xác thực đã cấu hình, **không tự chứng minh** rằng job, học viên, thời điểm hoặc giá trị điểm đều hợp lệ. Kiểm soát nghiệp vụ vẫn phải xác minh các điều kiện này.

## 12. Checklist khi review tài liệu thiết kế

- [ ] Mỗi rủi ro có **kịch bản, tài sản và hậu quả** cụ thể, không chỉ tên lỗ hổng?
- [ ] Mỗi principle có giải thích vì sao nó giảm được rủi ro tương ứng?
- [ ] Mỗi control có **điểm thực thi, dữ liệu tin cậy, quy tắc cho phép/từ chối và owner**?
- [ ] Có kiểm soát đối với đường xử lý nền, đường tải dữ liệu và các ranh giới giữa tenant?
- [ ] Đã phân biệt kiểm soát **phòng ngừa, phát hiện và khắc phục**?
- [ ] Các lớp phòng vệ có giá trị bổ sung hay cùng phụ thuộc một giả định sai?
- [ ] Thiếu cấu hình, timeout hoặc dữ liệu không hợp lệ có dẫn đến trạng thái an toàn?
- [ ] Có kiểm thử cả **được phép** và **bị từ chối** trên đường đi thực tế?
- [ ] Control đã triển khai có bằng chứng từ cấu hình và môi trường vận hành cần bảo vệ?
- [ ] Rủi ro còn lại, đánh đổi và trách nhiệm chấp nhận hoặc xử lý đã được ghi nhận?

### Kết luận

**Risk** cho biết *vì sao phải bảo vệ*; **principle** chỉ ra *cách tư duy khi thiết kế*; **control** là *cơ chế thực thi ở đúng vị trí*; **verification** cho biết *liệu cơ chế có thực sự hoạt động*; **residual risk** buộc nhóm nhìn vào phần chưa được giải quyết. Khi nối được năm phần này thành một đường truy vết, những nguyên tắc thiết kế an toàn sẽ trở thành quyết định kiến trúc cụ thể, có thể triển khai và đánh giá trước khi phần mềm được đưa vào sử dụng.
