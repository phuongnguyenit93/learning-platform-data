# Giới hạn của DAST khi không có mã nguồn hoặc không thấy trạng thái nội bộ

## 1. Vì sao quét DAST thành công vẫn có thể bỏ sót lỗ hổng?

**DAST (Dynamic Application Security Testing)** đánh giá hành vi bảo mật của **ứng dụng đang chạy** bằng cách gửi yêu cầu, theo dõi phản hồi và đôi khi quan sát những tác động có thể kiểm chứng. Công cụ như **OWASP ZAP** có thể khám phá URL, xây dựng request thử nghiệm và phát hiện dấu hiệu của một số lỗi: cấu hình HTTP/cookie chưa an toàn, lỗ hổng đầu vào, phản hồi tiết lộ thông tin hoặc cách xử lý phiên bất thường. Nó thường **không cần đọc mã nguồn** để tạo tín hiệu.

Tuy nhiên, khi chỉ nhìn ứng dụng từ bên ngoài, DAST không biết chắc một request đã chạy qua nhánh mã nào, đã ghi dữ liệu gì trong cơ sở dữ liệu, đã phát sự kiện ra hàng đợi nào hoặc đã kích hoạt điều kiện nghiệp vụ ra sao. Một câu trả lời HTTP `200 OK` có thể che giấu lỗi ở worker phía sau; một phản hồi `500` có thể do lỗi môi trường, không đủ để kết luận SQL injection; một endpoint không được crawler tìm thấy vẫn có thể tồn tại và chứa lỗi nghiêm trọng.

Trong module `DEVSECOPS_SAST_DAST`, chủ đề thuộc chương **Cơ chế DAST** này giúp phân biệt sức mạnh và giới hạn của **DAST** với **SAST** (phân tích mã nguồn bằng Semgrep, CodeQL), đọc và xác minh kết quả, xử lý cảnh báo sai và đưa đúng kiểm tra vào CI/CD. Mục tiêu không phải thu được một báo cáo không có alert, mà là hiểu **đã kiểm thử được phần nào, chưa thấy phần nào và cần bổ sung bằng chứng gì**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt quan sát từ bên ngoài (black-box), có hỗ trợ đặc tả/tài khoản (gray-box) và phân tích mã nguồn (SAST/white-box).
2. Giải thích các giới hạn của DAST khi thiếu mã nguồn, thiếu thông tin đường chạy hoặc không thấy trạng thái nội bộ.
3. Nhận diện những nguyên nhân khiến ZAP không chạm được endpoint, vai trò, nhánh nghiệp vụ hoặc hành vi bất đồng bộ.
4. Xây ma trận trạng thái–vai trò–điểm vào, xác minh độ phủ và phân biệt không tìm thấy lỗ hổng với chưa kiểm thử.
5. Bổ sung SAST, API/integration test, observability có kiểm soát và kiểm thử thủ công để giảm sai dương và bỏ sót.
6. Thiết kế cách ghi bằng chứng và tích hợp DAST trong CI/CD mà không làm ảnh hưởng dữ liệu, hệ thống ngoài phạm vi được phép.

## 2. DAST nhìn thấy gì và không nhìn thấy gì?

### 2.1. Ranh giới quan sát của kiểm thử bên ngoài

| DAST có thể quan sát | DAST thường không thấy trực tiếp | Tác động khi đánh giá |
| --- | --- | --- |
| URL, phương thức, query, header, cookie, body đã gửi/nhận | Cấu trúc Controller → Service → Repository trong mã nguồn | Khó xác định chính xác hàm hoặc vị trí sửa chỉ từ phản hồi |
| HTTP status, redirect, response body, header, thời gian phản hồi | Điều kiện nhánh, biến trong bộ nhớ, transaction chưa commit | Khó biết request có đi tới logic quan trọng hay dừng sớm |
| Thao tác có hiệu ứng rõ trên UI/API và có quyền truy vấn lại | Thay đổi bản ghi ẩn, trạng thái cache, cờ quyền nội bộ | Một phản hồi thành công không bảo đảm trạng thái server đúng |
| Trang/điểm vào crawler hoặc API specification cho biết | Endpoint không được liên kết, consumer queue, cron job, CLI | Bề mặt tấn công chưa khám phá được có thể bị bỏ qua |
| Một số lỗi tái hiện qua input/response HTTP | Lỗi chỉ xuất hiện trong trạng thái hiếm, race condition hoặc luồng dài | Cần test có kiểm soát trạng thái và quan sát bổ sung |
| Bằng chứng hành vi trên môi trường, tài khoản và thời điểm đang chạy | Tất cả phiên bản triển khai hoặc cấu hình production khác staging | Không được suy diễn kết quả từ một môi trường cho mọi môi trường |

DAST có thể được nâng mức hiểu biết bằng **OpenAPI, tài khoản theo vai trò, dữ liệu fixture, script xác thực, ngữ cảnh quét và hỗ trợ từ đội phát triển**. Khi đó hình thức kiểm thử mang tính *gray-box* hơn, nhưng công cụ vẫn không tự biết mọi nhánh mã hoặc toàn bộ trạng thái nghiệp vụ.

### 2.2. SAST, DAST và kiểm thử tích hợp có góc nhìn khác nhau

| Phương pháp | Nhìn từ đâu? | Điểm mạnh | Giới hạn cần bổ sung |
| --- | --- | --- | --- |
| **SAST: Semgrep, CodeQL** | Mã nguồn, biểu diễn chương trình, luồng dữ liệu theo mô hình công cụ | Tìm đường `source → sink` trong code, kể cả nhánh chưa chạy trong DAST | Có thể báo code không đạt tới, hiểu thiếu framework, khó suy ra logic quyền nghiệp vụ |
| **DAST: ZAP** | Giao tiếp HTTP/browser với ứng dụng đang chạy | Xác minh hành vi thực tế, header, session, lỗi đầu vào trên các endpoint truy cập được | Không nhìn đầy đủ trạng thái DB/queue, không biết chắc mọi đường mã |
| **API/integration test** | Gọi API với dữ liệu, fixture và quyền được định nghĩa | Kiểm tra kỳ vọng nghiệp vụ và trạng thái sau thao tác | Cần người thiết kế kịch bản; chỉ phủ những trường hợp đã viết |
| **Unit/security test** | Hàm, service, policy hoặc module cụ thể | Kiểm tra nhánh, điều kiện lỗi và xử lý nội bộ chi tiết | Không thay cho cấu hình bảo mật runtime hoặc tích hợp thật |
| **Observability nội bộ đã giới hạn quyền** | Log, trace, metric, audit event, kiểm tra trạng thái mẫu | Giúp biết request chạm service/queue và kết quả thực tế | Cần bảo vệ dữ liệu nhạy cảm; telemetry thiếu cũng không bảo đảm sự kiện không xảy ra |

**Kết luận phương pháp:** “Không phát hiện qua HTTP” khác với “không có lỗ hổng trong mã”. Chỉ đưa ra kết luận tương ứng với phần được kiểm thử và chứng cứ hiện có.

## 3. Giới hạn thứ nhất: thiếu mã nguồn làm khó suy ra nguyên nhân gốc

Giả sử một endpoint tìm kiếm học viên có phản hồi chậm bất thường khi nhận dữ liệu chứa ký tự đặc biệt. DAST có thể gắn cờ **nghi vấn xử lý input không an toàn**, nhưng không biết ứng dụng đã dùng:

- `EntityManager.createNativeQuery` với chuỗi SQL được ghép trực tiếp;
- JPA parameter binding an toàn nhưng logic tìm kiếm tốn kém;
- truy vấn full-text có chi phí cao;
- một truy vấn chờ lock CSDL;
- reverse proxy/WAF áp dụng xử lý hoặc giới hạn lưu lượng.

Chỉ quan sát chênh lệch thời gian hoặc một HTTP error không đủ để xác nhận SQL injection. Cần đọc code, xem truy vấn đã khử nhạy cảm, kiểm tra đường dữ liệu và/hoặc dùng test có mục tiêu trên staging. Khi được cấp quyền đọc mã, SAST giúp trả lời **input đi qua lớp nào đến sink nào**.

### 3.1. Ví dụ đối chiếu hai triển khai Spring

Hai endpoint có thể trả **HTTP response giống nhau** cho một bộ input bình thường:

```java
// Ví dụ có rủi ro: dữ liệu ngoài bị ghép vào cấu trúc SQL.
String sql = "SELECT * FROM enrollments WHERE email = '" + email + "'";
return em.createNativeQuery(sql, Enrollment.class).getResultList();
```

```java
// Ví dụ phù hợp: giá trị được truyền bằng parameter binding.
return em.createNativeQuery(
        "SELECT * FROM enrollments WHERE email = ?1",
        Enrollment.class)
    .setParameter(1, email)
    .getResultList();
```

Nếu DAST chỉ thử giá trị email bình thường, **cả hai triển khai đều có thể cho cùng kết quả**. SAST có thể nhìn ra phép ghép SQL ở đoạn thứ nhất; một integration test với dữ liệu chứa ký tự đặc biệt hợp lệ giúp kiểm tra tính đúng đắn sau khi sửa. Mức độ lỗ hổng thực tế vẫn cần phân tích ngữ cảnh, đường tới API và quyền CSDL.

### 3.2. Không có mã nguồn vẫn làm được gì?

1. Xác định phạm vi URL, môi trường và phiên bản ứng dụng từ chủ sở hữu.
2. Thu thập OpenAPI hoặc tài liệu giao diện được phép dùng; cấu hình tài khoản mẫu có quyền khác nhau.
3. Ghi request/response, thời điểm và kết quả có thể tái hiện với dữ liệu thử nghiệm.
4. Mô tả **giả thuyết về rủi ro** thay vì đặt tên nguyên nhân code khi chưa có chứng cứ.
5. Chuyển finding cho nhóm có quyền xem mã/trace để xác minh; phân biệt `suspected` và `confirmed` trong báo cáo.

Không dùng các phép thử gây phá hoại hoặc vượt phạm vi để bù cho việc thiếu mã nguồn. Nếu không thể xác minh nguyên nhân, hãy nói rõ giới hạn và đề xuất kiểm tra nội bộ thích hợp.

## 4. Giới hạn thứ hai: crawler không thấy hết bề mặt tấn công

ZAP thường khám phá các request bằng cách theo liên kết, spider, quan sát trình duyệt/luồng truy cập hoặc nhận đặc tả API. **Không phải endpoint nào cũng có liên kết để crawler đi tới**, đặc biệt các API chỉ được gọi bởi JavaScript trong điều kiện đặc biệt, route quản trị, websocket, webhook hoặc thao tác nền.

### 4.1. Vì sao một endpoint có thể bị bỏ qua?

| Trường hợp | Ví dụ | Khoảng trống |
| --- | --- | --- |
| Không có liên kết từ trang được crawl | `POST /api/admin/publish` | Spider chỉ thấy homepage và vài GET |
| Chỉ lộ sau xác thực | `GET /api/teacher/reports` | Cookie/token thiếu hoặc hết hạn nên ZAP thấy login page |
| UI yêu cầu thao tác cụ thể | Button dùng JavaScript để gửi request sau nhiều bước | Spider không chạy đủ luồng hoặc sự kiện giao diện |
| API không có HTML navigation | REST/GraphQL, RPC, WebSocket | Phải import schema/operation hoặc thu thập request phù hợp |
| Endpoint chỉ xuất hiện với role/feature flag | Chức năng beta hoặc vai trò quản trị | Crawler thiếu vai trò hoặc trạng thái feature |
| Luồng sự kiện không HTTP | Worker xử lý queue, scheduled job | ZAP không tự gọi consumer bằng HTTP |
| Request chống tự động hóa | CAPTCHA, OTP, ký request, CSRF token ngắn hạn | Không duy trì được session hoặc token hợp lệ |
| Host/route ngoài scope cấu hình | API ở subdomain riêng | DAST bị giới hạn đúng phạm vi hoặc cấu hình bỏ sót target |

**URL đã được crawler nhìn thấy chưa chắc đã được kiểm thử kỹ.** Có thể công cụ chỉ ghi nhận request thụ động, chưa có dữ liệu đầu vào thích hợp hoặc chưa chạy kiểm thử chủ động với endpoint đó.

### 4.2. Ma trận mức độ bao phủ

| Mức | Mô tả | Bằng chứng |
| --- | --- | --- |
| `discovered` | Công cụ biết URL/operation | Có endpoint trong tree/schema và bản ghi request |
| `reachable` | Request hợp lệ đi đến chức năng | Phản hồi không bị chuyển về login hoặc chặn ngoài ý muốn |
| `exercised` | Đã gửi kịch bản và dữ liệu thử nghiệm thuộc phạm vi | Request, role, phiên, trạng thái dữ liệu, loại phép thử |
| `observed` | Quan sát được hành vi hoặc hiệu ứng cần kiểm tra | Response cùng trạng thái đọc lại/trace/audit có thể truy vết |
| `verified` | Kết luận trên kiểm soát cụ thể đã được kiểm chứng | Tiêu chí chấp nhận, bằng chứng trước/sau, reviewer |

**Một endpoint chỉ ở mức `discovered` chưa được tính là `verified`.** Tỷ lệ `verified / tổng endpoint` cũng cần giải thích mẫu số: route ngoài phạm vi, route không HTTP và nghiệp vụ nhiều trạng thái nên được theo dõi riêng.

## 5. Giới hạn thứ ba: xác thực và phân quyền làm thay đổi “thế giới” mà DAST thấy

Ứng dụng quản lý học tập thường có khách, học viên, giảng viên, quản trị viên và các vai trò dịch vụ. Mỗi vai trò có quyền và dữ liệu khác nhau. DAST sử dụng một tài khoản duy nhất chỉ thấy **một phần** hệ thống.

### 5.1. Cùng URL nhưng kết quả khác nhau

```http
GET /api/students/101/results HTTP/1.1
Host: staging.learning.example.test
Cookie: __Host-sid=<session-of-student-101>
```

Yêu cầu tương tự từ học viên `student-202` phải bị từ chối nếu không có quyền với bản ghi 101. Chỉ quét một tài khoản hợp lệ và nhận `200 OK` không kiểm tra được **BOLA/IDOR**. Một test an toàn cần hai tài khoản thử nghiệm khác nhau và bản ghi mẫu có quyền sở hữu được xác định trước.

| Kịch bản | Tài khoản | Dữ liệu mục tiêu | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| Xem điểm của chính mình | Học viên A | Điểm của A | Được phép theo chính sách |
| Xem điểm của học viên khác | Học viên A | Điểm của B | Bị từ chối, ví dụ `403`/`404` theo hợp đồng API |
| Xem điểm lớp phụ trách | Giảng viên G | Điểm học viên trong lớp G | Được phép nếu chính sách cho phép |
| Xem điểm lớp không phụ trách | Giảng viên G | Điểm học viên ngoài lớp G | Bị từ chối |
| Gọi API khi chưa xác thực | Khách | Điểm của A | Bị từ chối hoặc chuyển về đăng nhập |

**Không suy luận rằng có middleware xác thực thì đã có phân quyền theo bản ghi.** DAST tự động không biết quan hệ giữa học viên, lớp, giảng viên và tenant nếu không được cung cấp fixture/kịch bản.

### 5.2. Những lỗi xác thực làm sai kết quả quét

- DAST hết hạn cookie giữa lượt quét, rồi mọi request nhận `302` về trang đăng nhập. Công cụ có thể tưởng endpoint “không có lỗi”.
- CSRF token được tạo theo trang/phiên nhưng scanner gửi lại token cũ và nhận `403`, nên không kích hoạt chức năng.
- Cơ chế MFA/CAPTCHA/người dùng đăng nhập SSO yêu cầu bước tương tác mà công cụ không tự xử lý được.
- Hệ thống phát hành access token ngắn hạn/refresh token nhưng kịch bản quét không làm mới token.
- Cấu hình cookie `SameSite`, `Domain`, `Path` hoặc nhiều subdomain khiến session không đi cùng request dự kiến.
- Một redirect hoặc trang lỗi chung trả `200` nhưng không phản ánh endpoint gốc được thực thi.

Vì vậy, sau khi cấu hình **ZAP Context/Users/Authentication/Session Management**, cần xác nhận scanner đã vào được **nội dung chỉ xuất hiện sau đăng nhập** và duy trì quyền đúng trong suốt scan. Các script xác thực phải dùng tài khoản mẫu, lưu secret theo phương thức an toàn của hệ thống CI và tránh đưa token thật vào log.

## 6. Giới hạn thứ tư: trạng thái nghiệp vụ nằm ngoài phản hồi HTTP

Nhiều lỗ hổng chỉ xuất hiện ở **một chuỗi trạng thái** chứ không phải tại từng request riêng lẻ. Ví dụ đơn hàng cần `draft → approved → paid → delivered`; bài nộp cần `created → uploaded → submitted → graded`. DAST quét từng URL tách rời có thể không tạo được trạng thái tiền đề để kích hoạt nhánh nhạy cảm.

### 6.1. Ví dụ state machine cho bài nộp

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Tạo bài nộp
    DRAFT --> FILE_UPLOADED: Tải tệp mẫu
    FILE_UPLOADED --> SUBMITTED: Xác nhận nộp
    SUBMITTED --> GRADING: Worker nhận sự kiện
    GRADING --> GRADED: Lưu kết quả
    GRADED --> [*]
```

Giả sử một endpoint `POST /api/submissions/{id}/grade` chỉ được phép gọi bởi worker/giảng viên trong trạng thái `SUBMITTED` hoặc `GRADING`. Nếu ZAP gửi request khi bài còn `DRAFT`, ứng dụng trả `409 Conflict`. Phản hồi đó có thể **đúng ở trạng thái DRAFT**, nhưng không chứng minh endpoint có bảo vệ phân quyền khi bài đang `SUBMITTED`.

| Trạng thái trước | Thao tác | Role | Kỳ vọng an toàn |
| --- | --- | --- | --- |
| `DRAFT` | Xác nhận nộp | Chủ sở hữu bài | Đổi sang `SUBMITTED` khi dữ liệu hợp lệ |
| `DRAFT` | Chấm điểm | Học viên | Bị từ chối; trạng thái và điểm không đổi |
| `SUBMITTED` | Chấm điểm | Worker/giảng viên đúng quyền | Được phép theo chính sách và điều kiện nghiệp vụ |
| `SUBMITTED` | Chấm điểm | Học viên | Bị từ chối; không ghi điểm |
| `GRADED` | Ghi đè điểm | Học viên | Bị từ chối, dù biết ID bài nộp |

Một test có ý nghĩa phải **đặt trạng thái ban đầu**, chạy request và **đọc lại trạng thái cuối** (qua API hoặc fixture/test hook được cho phép). DAST không tự biết trạng thái nào là “đúng” nếu không có hợp đồng nghiệp vụ.

### 6.2. Tại sao chỉ nhìn HTTP status có thể sai?

Một API trả `202 Accepted` vì đã đưa việc xử lý vào queue. Sau đó worker có thể:

- từ chối xử lý vì input không hợp lệ;
- xử lý thất bại nhưng không trả lỗi cho request ban đầu;
- ghi trạng thái hoặc tệp sai quyền;
- chạy hai lần do retry và tạo bản ghi trùng;
- gửi dữ liệu nhạy cảm tới một dịch vụ không phù hợp.

DAST nhìn thấy `202` không biết chắc **hệ quả bất đồng bộ**. Hãy xác minh qua endpoint trạng thái, event/audit có quyền truy cập, test integration hoặc quan sát trong môi trường thử nghiệm. Không đưa nội dung queue thật, credential, hồ sơ người dùng vào báo cáo.

### 6.3. Lỗi đồng thời và thời điểm

Race condition, kiểm tra quyền trước khi ghi (TOCTOU), hết hạn phiên, retry và cache invalidation có thể phụ thuộc vào **thứ tự và thời điểm request**. Scanner gửi từng request độc lập thường không phát hiện đáng tin. Cần các test có đồng bộ, fixture, assertion và quyền kiểm soát tốc độ. Những phép kiểm thử gây tải hoặc thay đổi trạng thái phải được phê duyệt và giới hạn chặt trong staging.

## 7. Giới hạn thứ năm: không có trực tiếp bằng chứng về source–sink và điều kiện khai thác

DAST có thể phát hiện dấu hiệu lỗi injection, nhưng khi không biết mã nguồn, khó trả lời:

- Input đến từ tham số nào, qua các hàm nào và kết thúc ở sink nào?
- Dữ liệu có được parameter binding, HTML encoding hoặc allowlist đúng ngữ cảnh không?
- Code có nhánh xử lý nào chỉ chạy khi feature flag, role hoặc dữ liệu đặc biệt tồn tại không?
- Request đã chạm database, shell, file system hay được proxy chặn ngay tại ingress?
- Một alert do cách quét hiện tại tạo ra hay do lỗ hổng thật của ứng dụng?

### 7.1. Hai nguồn sai lệch đối nghịch

| Tình huống | Phân loại ban đầu | Bước xác minh |
| --- | --- | --- |
| ZAP thấy HTTP `500` khi gửi input đặc biệt và gắn cờ injection | **Suspected finding**; chưa phải bằng chứng injection | So sánh với input đối chứng, log đã khử nhạy cảm, mã truy vấn, kết quả test an toàn |
| ZAP không thấy lỗi ở endpoint tìm kiếm | **No finding trong phạm vi đã chạy** | Kiểm tra endpoint có được reach với dữ liệu/role phù hợp; đối chiếu SAST source–sink |
| ZAP nhận `403` ở mọi request có CSRF token sai | **Coverage bị hạn chế** | Cập nhật cơ chế token/đăng nhập hợp lệ trong test được phép |
| SAST báo code nối chuỗi SQL ở API nội bộ, DAST không tái hiện | **Chưa đủ để gọi false positive** | Kiểm tra code path, ranh giới truy cập và các trạng thái đầu vào |
| DAST xác nhận học viên A đọc được dữ liệu của B, SAST không cảnh báo | **Lỗi runtime đã có bằng chứng** | Test phân quyền, rà service/policy; xác định SAST có rule hỗ trợ loại lỗi đó không |

**False positive** chỉ được kết luận khi chứng minh cảnh báo mô tả sai nguy cơ. **False negative** chỉ được quy cho một quy tắc/phạm vi cụ thể khi lỗi thuộc phạm vi mà nó được kỳ vọng phát hiện. Thiếu coverage do crawler chưa đăng nhập hoặc chưa có test logic nên được ghi riêng, tránh gọi nhầm đó là chất lượng thấp của mọi rule SAST/DAST.

### 7.2. Ví dụ đối chiếu truy vấn SQL

SAST có thể xem code:

```java
// Nguy cơ: query bị ghép với dữ liệu không tin cậy.
String sql = "SELECT * FROM scores WHERE student_id = '" + input + "'";
return entityManager.createNativeQuery(sql).getResultList();
```

DAST có thể kiểm tra API và phản hồi ở staging, nhưng không thể từ một phản hồi thông thường khẳng định chắc chắn **input có được bind an toàn hay không**. Ngược lại, SAST phát hiện phép nối chuỗi không thay cho bằng chứng endpoint có thực sự chạy ở bản deploy hay quyền CSDL của nó thế nào. Hai nguồn bằng chứng cùng cung cấp bức tranh hoàn chỉnh hơn.

## 8. ZAP: hiểu bản chất passive scan và active scan

| Cơ chế | Công việc chính | Có thể thấy | Giới hạn |
| --- | --- | --- | --- |
| **Passive scanning** | Phân tích request/response đã quan sát, không chủ đích tạo payload tấn công vào target | Thiếu header, thuộc tính cookie, thông tin tiết lộ trong response | Không kiểm chứng đầy đủ lỗi injection/logic cần dữ liệu thử |
| **Traditional spider** | Theo liên kết và tài nguyên trên web để khám phá | URL/route và quan hệ liên kết trực tiếp | Khó với SPA, JavaScript và flow nhiều trạng thái |
| **AJAX spider/browser-assisted exploration** | Thực thi hành vi trình duyệt để khám phá route JavaScript khi cấu hình phù hợp | Một số giao diện SPA và request XHR/fetch | Vẫn phụ thuộc UI, role, trạng thái, tương tác được thực hiện |
| **OpenAPI/GraphQL/URL import** | Đưa vào endpoint/operation từ đặc tả hoặc danh sách | Mở rộng discovery API không có liên kết HTML | Không tự có fixture, session, quyền và các trạng thái nghiệp vụ |
| **Active scanning** | Gửi những request có payload kiểm tra đến mục tiêu trong phạm vi | Một số lỗi input, injection và cấu hình runtime | Có thể thay đổi dữ liệu, tạo tải, gây false positive/negative; cần phê duyệt |
| **Manual/API workflow test** | Người kiểm thử tạo kịch bản theo role và trạng thái | Ủy quyền theo đối tượng, logic nghiệp vụ, xác minh hiệu ứng | Phụ thuộc độ chính xác của kịch bản và fixture |

**Active scan không mặc định an toàn để chạy trên production.** Các phép thử có thể gửi dữ liệu lạ, làm tăng tải, kích hoạt workflow hoặc thay đổi bản ghi. Cần xác định allowlist URL, tài khoản hạn quyền, tốc độ, loại trừ route có tác động lớn và môi trường chạy được phê duyệt.

### 8.1. Một cách tổ chức cấu hình quét có kiểm soát

1. Khai báo **đúng hostname/origin** staging mà nhóm sở hữu hoặc được phép kiểm thử.
2. Thiết lập ZAP Context và scope; kiểm tra đường loại trừ để tránh logout, xóa dữ liệu, chuyển tiền hay các thao tác không được phép trong lượt quét.
3. Cấu hình user/role và phiên xác thực; lưu token/credential bằng cơ chế bảo mật của CI hoặc công cụ.
4. Cung cấp OpenAPI hoặc danh mục endpoint, đồng thời cho phép crawler quan sát các luồng cần thiết.
5. Xác nhận các endpoint sau login thực sự trả dữ liệu của tài khoản thử nghiệm và không chỉ `302` về login.
6. Chạy passive/baseline trước để quan sát mà ít gây ảnh hưởng; xem kỹ phạm vi trước khi bật active scan.
7. Bổ sung kịch bản API theo role và state machine mà crawler không thể hiểu.
8. Lưu báo cáo đã che cookie, token, dữ liệu cá nhân; ghi rõ việc gì đã chạy và việc gì chưa chạy.

### 8.2. Ví dụ luồng HTTP và trạng thái

```http
POST /api/submissions HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <test-token>
Content-Type: application/json

{"assignmentId":"sample-101","title":"Exercise"}
```

Phản hồi có thể là:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"submissionId":"sample-501","status":"QUEUED"}
```

DAST có thể quan sát request/response này. Để xác minh nghiệp vụ, test cần chờ **bằng cơ chế polling có thời hạn và tiêu chí rõ ràng** trong môi trường thử nghiệm, sau đó kiểm tra trạng thái cuối qua API:

```http
GET /api/submissions/sample-501 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <test-token>
```

Nếu trạng thái cuối là `FAILED` hoặc dữ liệu được tạo sai quyền, một báo cáo chỉ chứa `202 Accepted` đã bỏ qua thông tin quan trọng. Cần kiểm tra log/trace/worker khi có quyền; không truy cập hệ thống nội bộ hoặc dữ liệu của người khác ngoài phạm vi đã thỏa thuận.

## 9. Ma trận bề mặt–vai trò–trạng thái để phát hiện khoảng trống

Để tránh nhầm “0 alerts” với “đã kiểm thử tất cả”, xây ma trận dựa trên kiến trúc và rủi ro trước khi chạy ZAP. Ví dụ cho hệ thống học tập giả định:

| Đầu vào/luồng | Vai trò | Trạng thái cần có | Phép kiểm tra | Bằng chứng độ phủ |
| --- | --- | --- | --- | --- |
| `POST /login` | Khách | Chưa đăng nhập | Cookie, redirect, chống lạm dụng theo chính sách | Response login, cookie flags, account mẫu |
| `GET /api/me` | Học viên A | Phiên còn hạn | Session/ủy quyền cơ bản | Phản hồi đúng người, không có token thô trong report |
| `GET /api/students/{id}/results` | A và B | Dữ liệu điểm của A/B tồn tại | Object authorization/BOLA | Test hai account, đúng/khác đối tượng |
| `POST /api/submissions` | Học viên | Bài còn hạn nộp | Validation, upload và phân quyền | Yêu cầu, trạng thái sau thao tác |
| `POST /api/submissions/{id}/grade` | Học viên/giảng viên | `SUBMITTED` | Bỏ qua kiểm tra quyền hoặc chuyển trạng thái trái phép | Fixture đúng state, kiểm tra dữ liệu sau request |
| Worker xử lý sự kiện | Worker | Sự kiện `submission.created` | Parser, quyền service, lỗi bất đồng bộ | Integration test, trace có quyền, kết quả queue |
| Admin API | Quản trị viên | Feature flag bật | Phân quyền và an toàn thay đổi dữ liệu | Tài khoản admin mẫu, request thực sự tới route |

Trong báo cáo, trạng thái nên phản ánh thực tế:

- `covered`: kịch bản đã được chạy và đạt tiêu chí kiểm tra có chứng cứ.
- `partial`: khám phá/kiểm tra được một phần role hoặc trạng thái.
- `not-tested`: kịch bản thuộc phạm vi nhưng chưa chạy hoặc không thể tới.
- `out-of-scope`: không có quyền kiểm thử; ghi lý do và owner xác nhận.
- `blocked`: scanner không đăng nhập được, lỗi môi trường hoặc thiếu dữ liệu mẫu.

**Không tính `out-of-scope` hoặc `blocked` như “đã an toàn”.** Khi báo tỷ lệ coverage, công bố mẫu số và phiên bản/role/môi trường tương ứng.

## 10. Phối hợp DAST với SAST, test và observability

### 10.1. Kết hợp bằng chứng theo nơi phát sinh

```mermaid
flowchart TD
    A["Bản đồ asset, entry point, role và state"] --> B["DAST / ZAP trên staging"]
    A --> C["SAST / Semgrep, CodeQL trên commit tương ứng"]
    A --> D["API, integration, security tests"]
    B --> E["HTTP evidence, endpoints đã exercised"]
    C --> F["Code path và source → sink"]
    D --> G["Expected state vs actual state"]
    E --> H["Triage chung với bằng chứng và coverage"]
    F --> H
    G --> H
    H --> I["Sửa đúng nguyên nhân + retest + cập nhật CI/CD"]
```

| Phát hiện/nghi vấn | DAST cung cấp | SAST cung cấp | Test/quan sát bổ sung |
| --- | --- | --- | --- |
| SQL injection | Phản hồi, hành vi nghi vấn qua HTTP | Query ghép chuỗi, đường request đến sink | Test với dữ liệu hợp lệ đặc biệt, database trace có kiểm soát |
| XSS | Hành vi render của trình duyệt trên endpoint kiểm thử | Dữ liệu tới DOM/HTML sink | Test HTML encoding theo ngữ cảnh |
| SSRF | Hành vi gọi tới đích **do nhóm kiểm soát** | URL input đến HTTP client và kiểm soát allowlist | Test giả lập HTTP client, policy egress |
| BOLA/IDOR | Kết quả truy cập chéo A/B | Vị trí kiểm tra quyền, đường code service/repository | Kiểm tra policy theo đối tượng, state fixture |
| Worker parser không an toàn | ZAP có thể không tới consumer | Source queue/file → parser/sink | Unit/integration test worker, log đã ẩn danh |
| Session fixation/logout | Cookie và hành vi truy cập sau logout | Logic tạo/đổi/thu hồi session | Test server-side session store |
| Lỗi retry/idempotency | HTTP `202` hoặc lặp request | Code xử lý sự kiện, transaction | Test bất đồng bộ với assert số bản ghi/transition |

### 10.2. Dùng correlation ID nhưng bảo vệ dữ liệu

Khi triển khai instrumentation trên môi trường thử nghiệm, một **correlation ID không chứa bí mật** có thể nối request HTTP với log, trace và hoạt động của worker. Ví dụ ZAP gửi `X-Test-Trace: test-run-001` nếu hệ thống chấp nhận header thử nghiệm; log nội bộ lưu ID đó để nhóm phát triển đối chiếu. Không nhúng user ID thật, token hoặc thông tin nhạy cảm trong correlation ID.

Thông tin hữu ích:

- HTTP route/method, request ID, thời điểm và mã phản hồi;
- tên service/operation hoặc worker job đã xử lý;
- trạng thái chuyển đổi và kết quả kiểm soát quyền trên dữ liệu mẫu;
- commit/build tương ứng với môi trường quét.

Không bật log toàn bộ request body hoặc cookie chỉ để “dễ debug”: hoạt động đó có thể tạo rò rỉ mới. Chỉ thu thập dữ liệu cần thiết với phân quyền và thời hạn lưu phù hợp.

## 11. Đọc cảnh báo đúng cách khi thiếu trạng thái nội bộ

Một báo cáo ZAP thường mô tả request, response và quy tắc gắn alert. Để đi từ **alert** đến **kết luận**, hãy kiểm tra:

1. **Đích:** host, môi trường, endpoint, phương thức, role, session và phiên bản được quét có đúng không?
2. **Tình trạng quét:** request có thực sự tới tính năng hay bị login, WAF, rate limit, lỗi CSRF hoặc feature flag chặn?
3. **Giả thuyết của alert:** công cụ dựa vào response header, dữ liệu phản chiếu, thời gian hay một hành vi có thể quan sát?
4. **Bằng chứng đối chứng:** có request hợp lệ so sánh với request thử nghiệm không? Dữ liệu trạng thái có được đọc lại không?
5. **Nguyên nhân gốc:** có mã nguồn/trace để xác định logic hoặc sink không? Nếu không, giữ trạng thái `suspected`.
6. **Khả năng tái hiện:** có tái hiện trong staging với tài khoản và dữ liệu thử nghiệm mà không gây ảnh hưởng ngoài phạm vi không?
7. **Khuyến nghị và owner:** ai có thể sửa code, policy, cấu hình hoặc quy trình test; test lại xác minh điều gì?

### 11.1. Phân loại minh bạch

| Trạng thái | Định nghĩa vận hành | Bằng chứng cần có |
| --- | --- | --- |
| `confirmed` | Đã xác minh lỗi đúng phạm vi | Test hành vi hoặc mã/trace chứng minh điều kiện lỗi |
| `suspected / needs-investigation` | Có dấu hiệu nhưng chưa đủ chứng cứ | Request/response đã khử nhạy cảm, giả thuyết còn mở |
| `false-positive` | Alert diễn giải sai hoặc thực tế có kiểm soát loại bỏ nguy cơ được báo | Đối chứng, code/trace hoặc test bác bỏ giả thuyết |
| `not-reproduced` | Chưa tái hiện được trong điều kiện kiểm thử | Điều kiện đã thử và giới hạn, **không mặc định là false positive** |
| `coverage-gap` | Chưa đến được route, role, trạng thái hoặc không nhìn được hiệu ứng | Kịch bản thiếu, nguyên nhân và người xử lý |
| `fixed-and-retested` | Sửa đúng nguyên nhân và kiểm tra lại | Commit/release, test tương đương và kết quả |

Với cảnh báo nghiêm trọng nhưng chưa có chứng cứ, không dùng `false-positive` chỉ vì scanner không đưa ra cách khai thác hoàn chỉnh. Ngược lại, không tuyên bố một lỗi đã được xác nhận chỉ dựa vào phản hồi `500` hoặc thời gian bất thường.

## 12. Thực hành: kiểm chứng khoảng trống DAST trong ứng dụng học tập

**Bối cảnh:** nhóm sở hữu staging của nền tảng học tập, có quyền quét các endpoint `https://staging.learning.example.test` và hai tài khoản học viên thử nghiệm. Worker xử lý điểm chạy qua queue. Toàn bộ dữ liệu là fixture; không kiểm tra production hoặc hệ thống của bên thứ ba.

### Nhiệm vụ A: xác minh authentication coverage

1. Chạy khám phá thụ động/được phê duyệt và ghi danh sách endpoint ZAP nhìn thấy.
2. Xác minh rằng `GET /api/me` dưới tài khoản A trả dữ liệu của A, không phải HTML trang đăng nhập.
3. Với tài khoản B, xác minh session và header riêng; không sử dụng chung cookie hoặc profile.
4. Đối chiếu danh sách route thực tế trong API spec với tree của ZAP; đánh dấu endpoint còn thiếu.
5. Xác định nguyên nhân mỗi endpoint thiếu: không có link, role khác, CSRF token, feature flag hay nằm ngoài scope.

**Kết quả mong đợi:** một bảng `route – role – discovered/reachable/exercised – evidence – gap`, không chỉ một tổng số cảnh báo.

### Nhiệm vụ B: kiểm tra quyền ở trạng thái khác nhau

1. Tạo hai bản ghi điểm thuộc học viên A/B, định nghĩa rõ ID và quyền sở hữu.
2. Gọi API đọc điểm A bằng tài khoản A: kỳ vọng được phép.
3. Gọi API đọc điểm B bằng tài khoản A: kỳ vọng bị từ chối theo hợp đồng ứng dụng.
4. Với kịch bản chấm điểm, tạo bài ở trạng thái `SUBMITTED` bằng API/fixture được phép và thử role không có quyền.
5. Đọc lại dữ liệu mẫu, xác nhận không có thay đổi ngoài ý muốn; ghi response cùng state trước/sau.

**Kết quả mong đợi:** phát hiện được nếu kiểm tra quyền thiếu ở cấp đối tượng hoặc ở trạng thái nghiệp vụ, dù ZAP spider tự động không báo alert tương ứng.

### Nhiệm vụ C: xác minh hành vi bất đồng bộ

1. Gửi một bài nộp mẫu và ghi `submissionId`, correlation ID, HTTP status.
2. Dùng API trạng thái hoặc test hook được phê duyệt để xác nhận job đã được worker xử lý.
3. Kiểm tra dữ liệu cuối, số bản ghi và sự kiện audit liên quan bằng quyền test phù hợp.
4. Gắn kết kết quả với source/sink qua SAST hoặc review mã nếu có quyền.
5. Nếu ZAP chỉ ghi `202` mà chưa kiểm tra trạng thái cuối, đánh dấu coverage là `partial`.

**Kết quả mong đợi:** nhận ra rằng `202 Accepted` cho biết request đã được tiếp nhận theo giao thức, **không bảo đảm job sẽ hoàn thành thành công**.

## 13. Mẫu báo cáo kết quả quét có phần “không quan sát được”

```yaml
assessment_id: "DAST-STAGING-EXAMPLE-001"
service: "learning-api-example"
environment: "staging"
build: "commit-under-test"
tool: "OWASP ZAP"
scope:
  approved_hosts:
    - "staging.learning.example.test"
  roles:
    - "student-A-test"
    - "student-B-test"
  active_scan_permitted: false
coverage:
  - endpoint: "GET /api/me"
    role: "student-A-test"
    state: "authenticated"
    level: "exercised"
    evidence: "sanitized-response-reference"
  - endpoint: "POST /api/submissions/{id}/grade"
    role: "student-A-test"
    state: "submitted"
    level: "not-tested"
    reason: "needs role/state fixture"
  - component: "submission-worker"
    level: "not-covered-by-http-dast"
    follow_up: "integration test and SAST"
findings:
  - id: "OBS-001"
    category: "authorization"
    status: "needs-investigation"
    evidence_redacted: true
    reviewer: "security-team"
limitations:
  - "No internal database or queue state observed by ZAP"
  - "Only test identities and routes above were used"
next_actions:
  - "Confirm role-based API tests"
  - "Link source-code review and worker integration tests"
```

Đây là ví dụ cấu trúc báo cáo, không phải kết quả quét thật. Trên hệ thống thực tế, bổ sung thời gian, phiên bản công cụ, cấu hình context, loại scan, giới hạn số request, artifact ID và bằng chứng đã ẩn secret. Đối với nguồn phát hiện khác (CodeQL, Semgrep, API test), cần lưu liên kết kết quả tương ứng mà không sao chép dữ liệu nhạy cảm.

## 14. Đưa DAST vào CI/CD mà không tạo cảm giác an toàn giả

### 14.1. Phân công đúng việc cho từng giai đoạn

| Giai đoạn | Kiểm tra đề xuất | Điều kiện để báo hoàn thành |
| --- | --- | --- |
| **Pull request** | Semgrep/CodeQL phân tích mã thay đổi, unit/security test cho policy và nguồn–sink | Mã trong phạm vi được phân tích và test chạy thực |
| **Sau deploy staging** | ZAP baseline/passive và khám phá theo scope, có user test nếu cần | Endpoint/role đã được truy cập hợp lệ; không chỉ thấy login |
| **Test API theo vai trò** | BOLA/IDOR, CSRF, session, chuyển trạng thái, thao tác dữ liệu mẫu | Có assert trạng thái đúng sau request |
| **Theo lịch/trước phát hành** | DAST chủ động nếu được phê duyệt, kiểm thử sâu kèm giới hạn tốc độ | Scan thật sự hoàn tất, không bỏ qua route quan trọng |
| **Worker/queue** | SAST, integration test, test retry và quyền service | Consumer và trạng thái nội bộ có test độc lập |
| **Sau sửa lỗi** | Quét lại tìm lỗi, API regression test, đối chiếu code và runtime | Có bằng chứng fix và không mất coverage |

### 14.2. Cơ chế gate không chỉ dựa vào số lượng alert

Một quality gate tốt phân biệt các kết quả:

- **Scanner failure:** ZAP không khởi chạy, thiếu context, không kết nối được target → pipeline cần thể hiện thất bại hoặc `incomplete`.
- **Authentication failure:** chỉ nhận `302` về login hoặc `401` cho tất cả request → đánh dấu coverage bị chặn, không “pass”.
- **No findings in exercised scope:** không có alert ở những route, role và state đã kiểm tra → báo đúng phạm vi, không suy rộng ra cả ứng dụng.
- **Confirmed finding:** kiểm chứng được rủi ro theo policy → tạo việc sửa, chặn phát hành nếu đạt điều kiện gate.
- **Coverage gap:** route/role/state/worker chưa được kiểm thử → ghi owner, hạn bổ sung và test tương ứng.

Nếu tổ chức chưa có kịch bản xác thực ổn định, bắt đầu bằng passive baseline và xây các API test độc lập cho nghiệp vụ quan trọng. Khi mở rộng active scan, cần có chủ sở hữu, mục tiêu được phê duyệt, cấu hình giới hạn tác động và khả năng hoàn nguyên dữ liệu thử nghiệm.

### 14.3. Các chỉ số nên báo cáo

| Chỉ số | Cách hiểu | Điều kiện sử dụng đúng |
| --- | --- | --- |
| **Route coverage** | Tỷ lệ route thuộc scope đã được `exercised` | Công bố mẫu số, role, feature flag và build |
| **State/role coverage** | Bao nhiêu tổ hợp quan trọng đã được test | Dùng ma trận state–role được duyệt trước |
| **Detection rate** | Finding xác minh trên phạm vi đã test | Không diễn giải “ít finding” thành “an toàn” |
| **False-positive rate** | Tỷ lệ cảnh báo đã xác minh là sai trên các cảnh báo được triage | Phân loại có bằng chứng; không lấy alert chưa xử lý làm FP |
| **Time to triage/remediate** | Thời gian xác minh và sửa các lỗi có thật | Tách mức ưu tiên và hoàn cảnh |
| **Unobserved components** | Worker, queue, batch, route nội bộ không được HTTP DAST phủ | Có kế hoạch SAST/integration test thay thế |
| **Scan health** | Quét có đủ quyền, config, phiên và không timeout? | Không đếm kết quả incomplete như thành công |

Không có tỷ lệ nào thay thế việc hiểu **luồng nghiệp vụ và mức độ nhạy cảm của tài sản**. Nên ưu tiên những tổ hợp vai trò/trạng thái xử lý điểm số, hồ sơ cá nhân, token và quyền quản trị.

## 15. Những sai lầm phổ biến khi đọc báo cáo DAST

| Nhận định sai | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “ZAP không có alert nên ứng dụng an toàn” | Crawler có thể không truy cập route/role/state quan trọng | Báo coverage, thêm API test và SAST |
| “HTTP 500 nghĩa là SQL injection” | Có nhiều nguyên nhân gây lỗi máy chủ | Xác minh với code/trace và đối chứng an toàn |
| “Đã quét đường dẫn admin” | Có thể chỉ thấy trang login hoặc `403` | Xác nhận role admin mẫu thực sự vào được chức năng |
| “Cứ bật active scan trên production để có độ phủ cao” | Có thể gây thay đổi dữ liệu, tải và tác động ngoài ý muốn | Ưu tiên staging; cần phê duyệt, scope và giới hạn |
| “Không có source code nên không thể đánh giá gì” | DAST vẫn quan sát hành vi HTTP và kiểm soát runtime | Ghi rõ giới hạn; xin API spec/fixture và phối hợp chủ ứng dụng |
| “DAST đã kiểm tra cả worker” | ZAP không trực tiếp gửi event vào queue chỉ qua spider HTTP | Thêm SAST và integration test cho consumer |
| “Endpoint nhận 202 nghĩa là đã xử lý thành công” | Worker và DB có thể thất bại sau đó | Theo dõi trạng thái cuối và audit trên dữ liệu mẫu |
| “Không tái hiện được thì báo false positive” | Có thể thiếu role, tiền điều kiện, timing hoặc đường truy cập | Dùng `needs-investigation`, ghi bằng chứng và giới hạn |
| “SAST báo lỗi mà DAST không thấy thì SAST sai” | Nhánh mã có thể không reachable trong kịch bản DAST | Kiểm tra code path, deployment và điều kiện kích hoạt |

## 16. Bài tập tự đánh giá

**Tình huống:** ZAP hoàn tất scan trên staging của hệ thống học tập và trả “0 High alerts”. Log xác thực của công cụ cho biết phần lớn request tới `/api/teacher/**` đều nhận `302` về trang đăng nhập. Một công cụ SAST đồng thời báo có thể thiếu kiểm tra quyền ở Service xử lý điểm. Worker nhận sự kiện chấm điểm chưa có test độc lập.

Trả lời:

1. **Có thể kết luận hệ thống an toàn không?** Không. Chưa có độ phủ giảng viên và worker; SAST alert chưa được xác minh.
2. **Chỗ thiếu lớn nhất của DAST là gì?** Không vào được luồng sau xác thực với vai trò phù hợp; không thấy trạng thái nội bộ của job.
3. **Cần làm gì trước khi tăng độ sâu quét?** Thiết lập tài khoản giảng viên mẫu và xác minh ZAP duy trì phiên; đưa API spec/fixture vào phạm vi.
4. **Xác minh alert SAST thế nào?** Đọc Controller → Service → Repository, chính sách quyền theo đối tượng/lớp, tạo API test nhiều role và kiểm tra dữ liệu mẫu.
5. **Worker cần phép kiểm tra nào?** SAST đối với mã xử lý event, integration test queue/DB, test retry/idempotency và kiểm tra trạng thái sau xử lý.
6. **CI/CD nên hiển thị trạng thái gì?** Quét DAST có thể hoàn tất kỹ thuật nhưng **coverage incomplete**, không được dùng “0 alerts” để đạt gate tổng thể.

## 17. Checklist trước khi ký nhận kết quả DAST

- [ ] Có phạm vi được phê duyệt: host, endpoint, role, môi trường, loại scan và giới hạn tác động.
- [ ] Có danh mục tài sản, entry point và API spec để đối chiếu với URL công cụ đã khám phá.
- [ ] Tài khoản/test session hoạt động, không bị redirect/CSRF/OTP làm gián đoạn mà không được báo cáo.
- [ ] Đã phân biệt `discovered`, `reachable`, `exercised`, `observed` và `verified`.
- [ ] Các role và state quan trọng có test với dữ liệu mẫu, không chỉ một tài khoản admin hay user mặc định.
- [ ] Với thao tác bất đồng bộ, có phương pháp kiểm tra trạng thái cuối và consumer/worker riêng.
- [ ] Mỗi alert có bằng chứng request/response được khử nhạy cảm và điều kiện tái hiện.
- [ ] Kết luận `false-positive` hoặc `confirmed` được xác minh bằng nguồn bổ sung khi cần.
- [ ] Những điểm không có mã nguồn/không thấy trạng thái nội bộ đã được ghi là giới hạn quan sát.
- [ ] Đã có SAST Semgrep/CodeQL hoặc review mã cho luồng source–sink quan trọng và integration test cho logic quyền.
- [ ] Báo cáo phân biệt `no findings` trong phạm vi đã chạy với `not-tested`, `blocked` và `out-of-scope`.
- [ ] Pipeline không đánh dấu quét thất bại hoặc authentication failure là pass; có owner xử lý khoảng trống.
- [ ] Sau khi sửa lỗi, đã chạy lại đúng kịch bản với phiên bản và dữ liệu test tương ứng.

**Điểm ghi nhớ:** DAST rất hữu ích để đánh giá **hành vi của ứng dụng đang chạy**, nhưng một cửa sổ quan sát HTTP không bộc lộ hết mã nguồn, đường truyền dữ liệu, quyền theo bản ghi và trạng thái trong CSDL, cache, queue hoặc worker. Để tránh kết luận sai, luôn ghi **đã kiểm thử cái gì, với vai trò/trạng thái nào, đã quan sát được hiệu ứng gì và phần nào chưa thấy**. Kết hợp ZAP với Semgrep, CodeQL, API/integration test và quan sát nội bộ có kiểm soát giúp đánh giá rủi ro có bằng chứng và duy trì độ phủ trong CI/CD.
