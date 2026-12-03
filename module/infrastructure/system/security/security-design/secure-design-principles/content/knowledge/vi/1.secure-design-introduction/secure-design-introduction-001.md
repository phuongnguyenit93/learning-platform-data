# Secure design giải quyết vấn đề gì?

## 1. Bối cảnh: một hệ thống chạy đúng chức năng vẫn có thể không an toàn

Một ứng dụng có thể đáp ứng đầy đủ yêu cầu nghiệp vụ, vượt qua kiểm thử chức năng và hoạt động ổn định nhưng vẫn để lộ dữ liệu hoặc cho phép người dùng thực hiện thao tác vượt quyền. Nguyên nhân không nhất thiết nằm ở một dòng mã sai: nhiều lỗ hổng xuất phát từ **quyết định thiết kế ban đầu**, chẳng hạn tin tưởng dữ liệu từ trình duyệt, gom quá nhiều quyền vào một dịch vụ, mặc định công khai tài nguyên hoặc không xác định ai được truy cập dữ liệu nào.

**Secure design (thiết kế an toàn)** là quá trình đưa yêu cầu bảo mật vào cách hệ thống được tổ chức và vận hành: xác định tài sản cần bảo vệ, các bên tương tác, ranh giới tin cậy, quyền hạn, luồng dữ liệu và cách hệ thống phản ứng trước hành vi không mong muốn hoặc sự cố. Thiết kế an toàn bắt đầu trước khi lập trình và tiếp tục được xem xét khi kiến trúc thay đổi.

Ví dụ, trong một nền tảng học tập:

- Học viên xem được điểm của **chính mình**, giảng viên xem được điểm của lớp mình phụ trách, quản trị viên được phân quyền theo phạm vi quản lý.
- Giao diện ẩn nút “Xem điểm lớp khác” với học viên, nhưng API lại trả dữ liệu dựa trên mã lớp do trình duyệt gửi lên.
- Một học viên sửa mã lớp trong yêu cầu HTTP và nhận được điểm của lớp khác. Giao diện hoạt động đúng như thiết kế chức năng, nhưng **thiết kế phân quyền ở phía máy chủ đã thiếu**.

Đổi màu nút, ẩn đường dẫn hoặc thêm một bộ lọc ở giao diện không xử lý tận gốc vấn đề. Hệ thống phải quyết định và thực thi quyền truy cập tại nơi thực sự kiểm soát dữ liệu.

### Sau bài học, bạn có thể

1. Giải thích những nhóm rủi ro mà secure design hướng tới và phân biệt quyết định kiến trúc với biện pháp cài đặt.
2. Xác định tài sản, tác nhân, ranh giới tin cậy và đường tấn công của một chức năng.
3. Áp dụng các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng an toàn** và giảm bề mặt tấn công.
4. Đặt câu hỏi bảo mật cho một quyết định kiến trúc trước khi triển khai và đưa ra cách kiểm chứng.

## 2. Secure design bảo vệ điều gì?

Thiết kế an toàn không chỉ nhằm “ngăn hacker”. Nó bảo vệ dữ liệu, thao tác nghiệp vụ và khả năng duy trì dịch vụ trong cả tình huống thông thường lẫn tình huống bất lợi.

| Mục tiêu | Câu hỏi cần trả lời | Ví dụ trong nền tảng học tập |
| --- | --- | --- |
| **Bí mật (Confidentiality)** | Ai được phép đọc thông tin? | Học viên không đọc được điểm hoặc dữ liệu cá nhân của người khác. |
| **Toàn vẹn (Integrity)** | Ai được phép tạo, sửa, xóa; thay đổi nào là hợp lệ? | Học viên không thể tự nâng điểm; bản ghi thay đổi điểm có dấu vết kiểm tra. |
| **Sẵn sàng (Availability)** | Hệ thống có còn phục vụ khi gặp lỗi hoặc bị lạm dụng? | API chấm điểm có giới hạn tài nguyên và không làm sập toàn bộ dịch vụ khi quá tải. |
| **Xác thực và trách nhiệm giải trình** | Hành động thuộc về danh tính nào; có truy vết được không? | Yêu cầu sửa điểm gắn với tài khoản, quyền, thời điểm và kết quả xử lý. |

Các mục tiêu này có thể xung đột với nhau trong một số quyết định. Ví dụ, kiểm tra quyền qua một dịch vụ bên ngoài giúp quản lý tập trung nhưng có thể gây gián đoạn nếu dịch vụ đó không sẵn sàng. Secure design yêu cầu xác định **cách xử lý lỗi mà không vô tình cấp quyền**, đồng thời dự kiến khả năng chịu lỗi cần thiết cho nghiệp vụ.

### Những vấn đề thường gặp và vai trò của secure design

| Vấn đề | Nguyên nhân ở mức thiết kế | Hướng giải quyết |
| --- | --- | --- |
| Truy cập trái phép | Chỉ xác thực đăng nhập, thiếu kiểm tra quyền trên từng tài nguyên | Xây dựng mô hình quyền theo người dùng, hành động và tài nguyên; kiểm tra ở phía máy chủ |
| Lộ dữ liệu giữa các tổ chức/nhóm | Không ràng buộc truy vấn theo phạm vi sở hữu | Thiết kế cách ly tenant, ràng buộc dữ liệu theo tổ chức và kiểm thử truy cập chéo |
| Một thành phần bị chiếm quyền kéo theo toàn hệ thống | Tài khoản dịch vụ có quyền quá rộng, kết nối tự do giữa các thành phần | Đặc quyền tối thiểu, tách vai trò, hạn chế kết nối và cô lập phạm vi ảnh hưởng |
| Dữ liệu mới tạo bị công khai | Quyền truy cập mặc định quá thoáng | Mặc định riêng tư, chỉ cấp quyền thông qua thao tác cho phép rõ ràng |
| Lỗi hệ thống biến thành lỗ hổng | Khi không tra được quyền, chương trình cho phép tiếp tục hoặc trả chi tiết nhạy cảm | Từ chối thao tác nhạy cảm khi chưa xác minh được quyền; thông báo lỗi có kiểm soát |
| Quá nhiều điểm có thể bị tấn công | API thử nghiệm, cổng quản trị, quyền và tích hợp thừa | Loại bỏ hoặc giới hạn điểm truy cập không cần thiết ngay từ kiến trúc |

Secure design **giảm khả năng xuất hiện lỗi hệ thống và giới hạn thiệt hại khi một lớp bảo vệ bị vượt qua**. Nó không đảm bảo hệ thống miễn nhiễm với mọi tấn công và không thay thế lập trình an toàn, kiểm thử, quản lý bản vá hay giám sát vận hành.

## 3. Vì sao cần thiết kế an toàn từ đầu?

### 3.1. Một lỗi kiến trúc có thể lặp lại ở mọi tính năng

Nếu một ứng dụng chọn cơ chế “người dùng đã đăng nhập thì được gọi mọi API”, lỗi phân quyền sẽ xuất hiện ở nhiều màn hình dù từng hàm được viết rất cẩn thận. Khi đó, sửa từng endpoint có thể mất nhiều công sức và vẫn sót trường hợp. Ngược lại, một **chính sách ủy quyền rõ ràng**, có điểm thực thi nhất quán, giúp các tính năng mới kế thừa quy tắc đúng ngay từ đầu.

### 3.2. Bảo mật phụ thuộc vào luồng dữ liệu và sự phân quyền

Một API có thể kiểm tra định dạng đầu vào hoàn hảo nhưng vẫn trả dữ liệu sai người. Mã lớp học có định dạng hợp lệ không có nghĩa là người yêu cầu sở hữu lớp học đó. Cần phân biệt:

- **Xác thực (authentication):** yêu cầu đến từ danh tính nào?
- **Ủy quyền (authorization):** danh tính đó có quyền thực hiện hành động này **trên tài nguyên cụ thể này** không?
- **Kiểm tra dữ liệu (validation):** dữ liệu gửi lên có đúng kiểu, phạm vi và quy tắc nghiệp vụ không?

Ba kiểm tra bổ trợ nhau; một kiểm tra không thay thế hai kiểm tra còn lại.

### 3.3. Sửa cấu trúc sau khi triển khai thường đắt hơn

Việc bổ sung cách ly dữ liệu giữa nhiều tổ chức sau khi bảng dữ liệu và toàn bộ API đã được xây dựng có thể đòi hỏi sửa truy vấn, di chuyển dữ liệu, phân tách quyền và kiểm thử lại nhiều chức năng. Xác định ranh giới và cách quản lý quyền từ đầu giúp giảm số quyết định phải làm lại. Điều đó không có nghĩa phải dự đoán mọi mối đe dọa, mà là **chủ động xử lý các giả định có ảnh hưởng lớn**.

## 4. Nhìn hệ thống qua ranh giới tin cậy

**Ranh giới tin cậy (trust boundary)** là nơi dữ liệu hoặc yêu cầu chuyển giữa các vùng có mức kiểm soát, danh tính hoặc quyền hạn khác nhau. Đi qua ranh giới này thường cần xác thực, kiểm tra quyền, xác minh dữ liệu hoặc giới hạn truy cập phù hợp.

Một sơ đồ đơn giản:

```mermaid
flowchart LR
    U["Trình duyệt / ứng dụng của người dùng"] -->|"Yêu cầu, tham số chưa tin cậy"| API["API: xác thực và kiểm tra dữ liệu"]
    API -->|"Danh tính và yêu cầu đã kiểm tra"| SVC["Dịch vụ nghiệp vụ: kiểm tra quyền trên tài nguyên"]
    SVC -->|"Truy vấn có giới hạn phạm vi"| DB[("Cơ sở dữ liệu")]
    SVC -->|"Tác vụ được cấp quyền"| STORE[("Kho lưu trữ tệp")]
```

Sơ đồ mô tả các điểm cần đánh giá, không mặc định rằng mọi thứ phía sau API đều an toàn. Một dịch vụ nội bộ có thể bị xâm nhập; một yêu cầu đã xác thực vẫn có thể chứa dữ liệu độc hại hoặc yêu cầu truy cập sai đối tượng. Mỗi thành phần cần kiểm soát phù hợp với quyền của nó.

Khi rà soát kiến trúc, hãy chỉ rõ:

1. **Tài sản:** dữ liệu cá nhân, điểm số, tài khoản, khóa truy cập, tệp tải lên, khả năng sửa dữ liệu.
2. **Tác nhân:** học viên, giảng viên, quản trị viên, dịch vụ nền, bên cung cấp tích hợp và người tấn công.
3. **Điểm vào:** API công khai, URL tải tệp, webhook, cổng quản trị, hàng đợi, công cụ triển khai.
4. **Ranh giới:** từ client sang máy chủ; từ dịch vụ này sang dịch vụ khác; giữa các tổ chức; từ ứng dụng tới kho dữ liệu.
5. **Giả định và sự cố:** nếu người dùng sửa mã tài nguyên, token bị đánh cắp, dịch vụ quyền bị lỗi hoặc tài khoản nội bộ bị chiếm thì chuyện gì xảy ra?

**Ví dụ về ranh giới dữ liệu giữa tenant:** một trường học A và một trường học B cùng dùng nền tảng. Dù cả hai nằm trong cùng cơ sở dữ liệu, truy vấn của trường A chỉ được phép đọc đối tượng thuộc trường A. Ranh giới quyền này phải được phản ánh trong API, truy vấn và kiểm thử, thay vì dựa vào việc giao diện không hiển thị lựa chọn trường B.

## 5. Các nguyên tắc giúp giải quyết rủi ro

### 5.1. Đặc quyền tối thiểu (Least Privilege)

Mỗi người dùng hoặc thành phần chỉ được cấp những quyền cần thiết cho nhiệm vụ của mình, trong phạm vi và khoảng thời gian phù hợp.

Ví dụ: dịch vụ gửi email thông báo chỉ cần đọc thông tin phục vụ gửi thông báo, không cần quyền cập nhật điểm hoặc xóa người dùng; tài khoản vận hành xem nhật ký không mặc nhiên được sửa dữ liệu học tập. Khi một khóa truy cập bị lộ, phạm vi tác động sẽ nhỏ hơn.

**Câu hỏi thiết kế:** Nếu quyền này bị lợi dụng, đối tượng nào có thể bị ảnh hưởng? Có thể thu hẹp theo tài nguyên, hành động hoặc thời gian không?

### 5.2. Mặc định an toàn (Secure Defaults / Default Deny)

Tài nguyên và thao tác mới phải ở trạng thái an toàn khi chưa có quyết định cấp quyền rõ ràng. Không có quy tắc cho phép thì từ chối.

Ví dụ: tệp bài tập mới tải lên là riêng tư; endpoint quản trị chỉ dành cho vai trò được cấp quyền; quyền mới bổ sung không tự động áp dụng cho toàn bộ người dùng. Một tính năng “chia sẻ công khai” nếu có phải là lựa chọn chủ động của người có quyền.

**Câu hỏi thiết kế:** Người triển khai quên cấu hình một quyền, một tham số hoặc một nhóm người dùng thì hệ thống sẽ mở quyền hay giữ quyền ở trạng thái hạn chế?

### 5.3. Phòng vệ chiều sâu (Defense in Depth)

Không dựa vào một lớp bảo vệ duy nhất. Các lớp độc lập cùng hạn chế khả năng bị tấn công và phạm vi thiệt hại:

- Cổng vào xác thực và giới hạn lưu lượng yêu cầu.
- Dịch vụ nghiệp vụ thực thi quyền trên từng thao tác và tài nguyên.
- Quyền kết nối cơ sở dữ liệu chỉ cho phép truy cập cần thiết; mạng và dịch vụ được phân vùng hợp lý.
- Dữ liệu nhạy cảm được bảo vệ khi truyền và khi lưu; hành động quan trọng có nhật ký để phát hiện, điều tra.

Các lớp không thay thế lẫn nhau. Mã hóa dữ liệu khi truyền không khắc phục API trả điểm cho sai người; tường lửa cũng không thay thế kiểm tra quyền nghiệp vụ.

**Câu hỏi thiết kế:** Nếu một tài khoản hoặc một thành phần bị xâm nhập, cơ chế nào còn có thể giới hạn thiệt hại?

### 5.4. Xử lý lỗi theo hướng an toàn (Fail Securely / Fail Closed)

Khi thiếu thông tin để cho phép một thao tác nhạy cảm, hệ thống không được tự coi thao tác đó là hợp lệ.

Ví dụ: nếu dịch vụ kiểm tra quyền bị gián đoạn, API sửa điểm trả lỗi có kiểm soát hoặc tạm dừng thao tác; nó không bỏ qua kiểm tra quyền để “giữ trải nghiệm”. Thông báo lỗi cho người dùng không chứa khóa bí mật, câu lệnh truy vấn hoặc cấu trúc nội bộ; thông tin chẩn đoán phù hợp được ghi vào kênh nhật ký có kiểm soát.

Từ chối khi không xác minh được quyền có thể ảnh hưởng tính sẵn sàng. Vì vậy, cần thiết kế khả năng chịu lỗi, chính sách cache quyền an toàn và cách khôi phục phù hợp, **không biến tình huống lỗi thành quyền truy cập ngoài ý muốn**.

**Câu hỏi thiết kế:** Điều gì xảy ra nếu xác thực, tra cứu quyền hoặc kết nối cơ sở dữ liệu gặp timeout?

### 5.5. Kiểm tra quyền nhất quán trên mọi yêu cầu (Complete Mediation)

Mỗi lần truy cập tài nguyên nhạy cảm đều phải đi qua kiểm soát quyền phù hợp. Quyền có thể thay đổi giữa hai yêu cầu; việc đã xem được trang trước đó không tự cho phép truy cập tài nguyên khác.

Ví dụ: đường dẫn tải PDF điểm thi, API xuất Excel và trang xem điểm đều phải áp dụng cùng quy tắc phân quyền, kể cả khi một URL được đoán ra hoặc gửi trực tiếp ngoài giao diện.

### 5.6. Giảm bề mặt tấn công (Minimize Attack Surface)

Mỗi endpoint, cổng mạng, chức năng quản trị, quyền dịch vụ, thư viện và tích hợp đều có thể tạo thêm đường tấn công. Chỉ giữ những gì có nhu cầu nghiệp vụ; giới hạn truy cập và duy trì kiểm soát đối với phần bắt buộc.

Ví dụ: tắt endpoint debug trên môi trường vận hành, không để kho lưu trữ riêng tư ở chế độ công khai, tách cổng quản trị khỏi đường truy cập đại chúng và thu hẹp quyền của các khóa API.

**Câu hỏi thiết kế:** Thành phần này có cần hiện diện trong môi trường vận hành không? Ai thực sự cần gọi nó?

### 5.7. Thiết kế đơn giản, có khả năng kiểm chứng

Một cơ chế bảo mật quá phức tạp thường khó rà soát, dễ cấu hình sai và dễ xuất hiện đường đi ngoại lệ. Ưu tiên cơ chế đã được kiểm chứng, chính sách quyền minh bạch và số lượng ngoại lệ có kiểm soát. Không tự thiết kế thuật toán mật mã khi có giải pháp chuẩn phù hợp.

Ví dụ: thay vì rải điều kiện kiểm tra quyền khác nhau trên hàng chục API, chuẩn hóa cách xác định người dùng, tài nguyên, hành động và phạm vi; viết kiểm thử từ chối cho các trường hợp truy cập trái phép.

## 6. Ví dụ xuyên suốt: thiết kế API xem điểm

### 6.1. Cách thiết kế dễ gây lộ dữ liệu

Giả sử yêu cầu **GET /api/courses/:courseId/grades** trả danh sách điểm của lớp. Phần xử lý sau chỉ kiểm tra người gọi đã đăng nhập:

```ts
// Minh họa lỗ hổng về ủy quyền, không phải mã để triển khai.
app.get("/api/courses/:courseId/grades", requireLogin, async (req, res) => {
  const grades = await gradesRepo.findByCourse(req.params.courseId);
  res.json(grades);
});
```

Nếu học viên đổi **courseId** thành mã lớp khác mà vẫn nhận được dữ liệu, hệ thống gặp lỗi **kiểm soát truy cập đối tượng**. Mã lớp không phải bằng chứng về quyền. Việc bảo vệ bằng giao diện, xác thực đăng nhập hoặc chỉ kiểm tra mã lớp có tồn tại đều chưa đủ.

### 6.2. Thiết kế có ràng buộc tài nguyên và phạm vi

Ở mức ý tưởng, API cần thực hiện tuần tự: xác định danh tính, xác minh lớp thuộc phạm vi tổ chức hợp lệ, kiểm tra người đó có quyền xem loại điểm nào, rồi chỉ truy vấn đúng phần dữ liệu được phép trả.

```ts
// Pseudocode minh họa luồng kiểm soát; tên hàm phụ thuộc hệ thống thực tế.
app.get("/api/courses/:courseId/grades", requireLogin, async (req, res) => {
  const user = req.user;
  const course = await coursesRepo.findInTenant(
    req.params.courseId,
    user.tenantId
  );
  if (!course) return res.sendStatus(404);

  const scope = await policy.resolveGradeReadScope(user, course);
  if (!scope) return res.sendStatus(403);

  const grades = await gradesRepo.findWithinScope({
    tenantId: user.tenantId,
    courseId: course.id,
    scope
  });
  return res.json(grades);
});
```

Trong ví dụ này, **scope** phải là phạm vi được hệ thống xác định từ danh tính và quy tắc quyền: học viên chỉ thấy điểm của mình; giảng viên chỉ thấy điểm các lớp mình được phân công; vai trò quản trị chỉ xem dữ liệu thuộc phạm vi quản lý. Không lấy scope từ một tham số do client tự khai báo. Các hàm trong mã trên chỉ mang tính minh họa: hệ thống thực tế cần triển khai, kiểm thử chính sách và truy vấn theo mô hình dữ liệu của mình.

### 6.3. Các lớp bảo vệ liên quan

| Vị trí | Thiết kế cần có | Tình huống cần thử |
| --- | --- | --- |
| Client | Không hiển thị thao tác ngoài quyền để giảm nhầm lẫn | Gọi trực tiếp API bằng công cụ HTTP, bỏ qua giao diện |
| API | Xác thực; giới hạn đầu vào và lưu lượng; không tin mã tài nguyên do client gửi | ID hợp lệ nhưng thuộc người khác |
| Nghiệp vụ | Kiểm tra hành động trên tài nguyên; ràng buộc vai trò, lớp và tenant | Học viên xem toàn lớp; giảng viên xem lớp không phụ trách |
| Truy cập dữ liệu | Truy vấn chỉ trong phạm vi đã cấp; dịch vụ dùng quyền CSDL phù hợp | Truy vấn chéo tenant, truy vấn thiếu bộ lọc |
| Vận hành | Nhật ký truy cập nhạy cảm, cảnh báo bất thường, kiểm soát quyền quản trị | Nhiều yêu cầu bị từ chối, token bị lạm dụng |

Kiểm thử có giá trị ở đây không chỉ là “giảng viên xem được điểm”, mà còn là **“học viên không xem được điểm người khác”, “giảng viên không xem được lớp khác”, “người dùng của tenant A không xem được dữ liệu tenant B”**. Các trường hợp từ chối phản ánh trực tiếp những ranh giới mà kiến trúc cần bảo vệ.

## 7. Đánh giá một quyết định kiến trúc trước khi triển khai

Một cách làm thực tiễn là lập mô hình đe dọa ở mức vừa đủ cho tính năng, thay vì chỉ hỏi “đã dùng HTTPS chưa?”.

1. **Xác định mục tiêu và tài sản.** Chức năng làm gì? Dữ liệu và hành động nào gây hậu quả nếu bị lộ, sửa hoặc gián đoạn?
2. **Vẽ luồng dữ liệu và ranh giới tin cậy.** Ai gửi yêu cầu, đến thành phần nào, lưu ở đâu; dữ liệu có đi qua tổ chức hoặc nhà cung cấp bên ngoài không?
3. **Xác định tình huống lạm dụng.** Người dùng sửa ID, dùng token bị lộ, giả mạo webhook, gửi tệp độc hại, gọi API quá nhiều, hay lợi dụng lỗi dịch vụ sẽ xảy ra điều gì?
4. **Chọn kiểm soát theo nguyên tắc.** Thiết kế quyền tối thiểu, mặc định từ chối, kiểm soát tại ranh giới, giới hạn tác động và đường xử lý lỗi.
5. **Đánh giá rủi ro còn lại và đánh đổi.** Xem xét mức tác động, khả năng xảy ra và chi phí kiểm soát. Với rủi ro cao, ưu tiên thay đổi thiết kế hoặc thêm lớp bảo vệ.
6. **Ghi lại quyết định và tiêu chí kiểm thử.** Nêu giả định, phương án đã chọn, lý do và điều kiện kiểm chứng. Có thể dùng tài liệu quyết định kiến trúc (ADR) ngắn.
7. **Đánh giá lại khi thay đổi hệ thống.** Khi thêm API, vai trò, tích hợp hoặc luồng dữ liệu mới, các giả định tin cậy và phạm vi quyền có thể thay đổi.

### Minh họa một quyết định thiết kế

**Yêu cầu:** Cho phép giảng viên tải báo cáo điểm của lớp.

| Câu hỏi | Quyết định được cân nhắc |
| --- | --- |
| Ai được tải? | Chỉ giảng viên được phân công lớp hoặc vai trò được cấp quyền xuất báo cáo |
| Ai quyết định quyền? | Máy chủ tra cứu quyền theo danh tính, lớp và tenant; không dựa vào nút tải ở giao diện |
| Báo cáo lưu ở đâu? | Kho riêng tư; không đặt URL công khai cố định |
| Nếu dùng URL tải tạm thời? | URL có thời hạn và phạm vi hẹp; tránh đưa vào nhật ký/các kênh không được kiểm soát |
| Nếu kiểm tra quyền thất bại? | Không tạo hoặc trả báo cáo; ghi nhận lỗi thích hợp để xử lý |
| Làm thế nào để chứng minh đúng? | Kiểm thử truy cập chéo lớp/tenant, thay đổi quyền sau khi tạo báo cáo và thử tải URL hết hạn |

Thiết kế này làm rõ **quyền trên cả thao tác tạo báo cáo và thao tác nhận tệp**. Nếu chỉ bảo vệ API tạo báo cáo nhưng để tệp kết quả công khai vô thời hạn, lỗ hổng vẫn tồn tại ở một ranh giới khác.

## 8. Các ngộ nhận thường gặp

**“Hệ thống ở trong mạng nội bộ nên đáng tin.”** Tài khoản và dịch vụ nội bộ vẫn có thể bị chiếm quyền hoặc cấu hình sai. Cần xác định và kiểm soát danh tính, quyền cùng luồng dữ liệu giữa các dịch vụ theo mức rủi ro.

**“Có đăng nhập là đủ an toàn.”** Đăng nhập trả lời ai đang gọi, chưa trả lời họ được phép làm gì với đối tượng cụ thể. Quyền phải gắn với hành động và tài nguyên.

**“Dùng HTTPS hoặc mã hóa dữ liệu sẽ ngăn truy cập trái phép.”** Mã hóa bảo vệ dữ liệu trên đường truyền hoặc khi lưu trữ trong những điều kiện nhất định; nó không sửa lỗi ủy quyền trong ứng dụng.

**“Chỉ cần kiểm tra bảo mật trước ngày phát hành.”** Một lỗ hổng nằm trong cách chia sẻ tài nguyên, quản lý tenant hoặc cấp quyền dịch vụ có thể cần thay đổi kiến trúc. Phát hiện sớm giúp tránh lan rộng lỗi sang nhiều chức năng.

**“Mặc định từ chối sẽ khiến hệ thống không thể hoạt động khi gặp lỗi.”** Đây là một rủi ro về tính sẵn sàng cần thiết kế trước: có thể dùng dự phòng, giới hạn quyền của dữ liệu cache và quy trình khôi phục. Không nên giải quyết bằng cách tự động bỏ qua kiểm soát quyền.

## 9. Tự kiểm tra khi xem một bản thiết kế

Hãy dùng các câu hỏi sau trong buổi review kiến trúc hoặc trước khi triển khai tính năng:

- [ ] Đã xác định dữ liệu, tác vụ quan trọng và tác nhân có thể truy cập?
- [ ] Đã vẽ luồng dữ liệu và chỉ ra các ranh giới tin cậy?
- [ ] Mọi thao tác nhạy cảm có kiểm tra **quyền trên đúng tài nguyên** ở phía máy chủ?
- [ ] Quyền người dùng, dịch vụ, kho dữ liệu và môi trường được giới hạn theo nhu cầu?
- [ ] Khi thiếu cấu hình hoặc không xác minh được quyền, hệ thống có giữ trạng thái an toàn?
- [ ] Có nhiều lớp kiểm soát phù hợp để hạn chế hậu quả khi một lớp bị vượt qua?
- [ ] Có endpoint, cổng mạng, tích hợp, khóa truy cập hay chức năng debug không cần thiết?
- [ ] Các tình huống truy cập trái phép, chéo tenant và sự cố phụ thuộc đã có tiêu chí kiểm thử?
- [ ] Những giả định và đánh đổi bảo mật quan trọng đã được ghi lại để đánh giá khi hệ thống thay đổi?

### Bài tập suy nghĩ

Một ứng dụng lưu bài nộp của học viên trên kho đối tượng. API kiểm tra người dùng đã đăng nhập trước khi tải tệp lên, sau đó trả về một URL truy cập tệp. Hãy xác định: (1) tài sản và ranh giới tin cậy; (2) những cách URL hoặc tệp có thể bị lạm dụng; (3) quyền tối thiểu của dịch vụ; (4) cấu hình mặc định của tệp; (5) hành vi khi kiểm tra quyền hoặc quét tệp thất bại.

**Gợi ý đối chiếu:** Tệp bài nộp và dữ liệu gắn với học viên là tài sản cần bảo vệ; trình duyệt, API và kho tệp là các vùng kiểm soát khác nhau. Cần phân quyền cho cả tải lên và tải xuống, giới hạn loại/kích thước tệp theo nghiệp vụ, không tin tên tệp hoặc nội dung do client khai báo, giữ tệp riêng tư theo mặc định, cấp quyền đọc trong phạm vi cần thiết và xử lý các bước kiểm tra thất bại theo chính sách an toàn. Nếu cần đường dẫn truy cập tạm thời, phạm vi và thời hạn phải được kiểm soát.

---

**Điểm cần ghi nhớ:** Secure design giải quyết các rủi ro bắt nguồn từ **cấu trúc, ranh giới tin cậy, phạm vi quyền và giả định vận hành** của hệ thống. Thiết kế tốt khiến đường đi hợp lệ rõ ràng, hành vi ngoài quyền bị từ chối, điểm tấn công được thu hẹp và hậu quả của một sự cố được giới hạn. Đây là nền tảng để các biện pháp lập trình, kiểm thử và vận hành an toàn phát huy tác dụng.
