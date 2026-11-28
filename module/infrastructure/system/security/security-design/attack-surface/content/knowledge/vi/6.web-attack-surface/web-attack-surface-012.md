# Download endpoint

Endpoint tải xuống là giao diện web cho phép người dùng lấy tệp hoặc dữ liệu được tạo từ ứng dụng. Ví dụ gồm tải hóa đơn, báo cáo, ảnh, tài liệu đính kèm, bản sao dữ liệu cá nhân, tệp xuất từ dashboard hoặc artifact phục vụ vận hành. Những endpoint này thường được xem là chức năng tiện ích, nhưng chúng có thể mở đường truy cập trực tiếp tới dữ liệu nhạy cảm và vì vậy là một phần quan trọng của bề mặt tấn công web.

Một yêu cầu tải xuống có thể đi qua nhiều thành phần: trình duyệt, API, dịch vụ nghiệp vụ, hàng đợi tạo báo cáo, object storage, CDN và hệ thống ghi log. Nếu chỉ bảo vệ nút tải trên giao diện mà không kiểm tra quyền ở backend, người dùng có thể thay mã tệp hoặc URL để lấy dữ liệu của người khác. Nếu URL ký có thời hạn quá dài, được ghi vào log hoặc bị chia sẻ, người không có tài khoản vẫn có thể truy cập tệp. Nếu CDN cache nhầm nội dung riêng tư, dữ liệu của một người dùng có thể được trả cho người khác.

Bài học này hướng dẫn cách nhận diện và bảo vệ download endpoint trong toàn bộ luồng dữ liệu. Trọng tâm là xác thực và phân quyền theo từng đối tượng, cách xử lý định danh tệp, URL tải có chữ ký, lưu trữ và CDN, HTTP response header, cache, giới hạn truy cập, ghi nhận kiểm toán và kiểm thử có phạm vi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao download endpoint là một phần của web attack surface.
- Vẽ luồng tải xuống từ người dùng tới ứng dụng, storage và CDN.
- Xác định dữ liệu, danh tính, ranh giới tin cậy và các điểm kiểm soát trong luồng.
- Thiết kế kiểm tra quyền theo người dùng, tenant, đối tượng và thao tác.
- Quản lý file ID, đường dẫn lưu trữ và URL ký để hạn chế truy cập trái phép.
- Cấu hình response header và cache phù hợp với loại dữ liệu.
- Giảm nguy cơ lộ dữ liệu qua enumeration, tải hàng loạt, log và liên kết chia sẻ.
- Lập kế hoạch kiểm thử download endpoint trong phạm vi được phê duyệt.

## 1. Download endpoint trong bề mặt tấn công web

Download endpoint là endpoint trả về nội dung tệp hoặc dữ liệu cho client. Nó có thể được triển khai theo nhiều cách:

- Backend đọc tệp từ storage rồi truyền nội dung qua response HTTP.
- Backend xác minh quyền và tạo URL ký để trình duyệt tải trực tiếp từ object storage.
- Một tác vụ nền tạo báo cáo, lưu kết quả và cung cấp endpoint để tải khi hoàn tất.
- CDN phân phối tệp tĩnh hoặc tệp được cấp quyền truy cập.
- API xuất dữ liệu tạo CSV, PDF, JSON hoặc archive từ dữ liệu nghiệp vụ.

Mỗi kiểu triển khai có bề mặt tấn công khác nhau. Với luồng truyền qua backend, cần bảo vệ quyền truy cập và dung lượng xử lý của ứng dụng. Với URL ký, cần quản lý quyền bearer, thời hạn, phạm vi URL và nguy cơ rò rỉ. Với CDN, cần bảo đảm cache key và chính sách cache không làm lẫn nội dung giữa người dùng hoặc tenant.

Một download endpoint thường xử lý dữ liệu có giá trị cao: hồ sơ khách hàng, báo cáo tài chính, hợp đồng, bản sao lưu, tệp hỗ trợ, dữ liệu xuất hàng loạt hoặc tài liệu nội bộ. Vì vậy, mức bảo vệ phải dựa trên phân loại dữ liệu và tác động nếu tệp bị truy cập sai đối tượng.

### 1.1. Các thành phần trong một luồng tải xuống

| Thành phần | Vai trò | Câu hỏi bảo mật |
|---|---|---|
| Browser hoặc mobile client | Gửi yêu cầu tải và nhận tệp | Có thể sửa file ID, tenant ID hoặc URL không? |
| Authentication layer | Xác minh người gọi | Phiên, token và audience có hợp lệ không? |
| Application/API | Kiểm tra quyền và điều phối tải | Backend có kiểm tra quyền trên từng tệp không? |
| Metadata database | Lưu quan hệ file, owner, tenant và trạng thái | Metadata có thể bị sửa để trỏ tới tệp khác không? |
| Object storage | Lưu nội dung tệp | Bucket có private-by-default và quyền tối thiểu không? |
| Signed URL service | Cấp URL tải có chữ ký | URL có giới hạn đúng object, method và thời hạn không? |
| CDN/cache | Phân phối nội dung | Cache có thể trả nhầm dữ liệu giữa các danh tính không? |
| Audit/logging | Ghi nhận hoạt động | Có ghi được ai tải tệp nào mà không làm lộ token hoặc nội dung không? |

### 1.2. Luồng tham chiếu

Sơ đồ sau minh họa cách ứng dụng xác minh quyền trước khi cấp quyền tải trực tiếp từ storage. Đây là mô hình khái niệm; hệ thống thực tế cần xác minh cấu hình và ranh giới tin cậy.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Browser
    participant A as Download API
    participant M as Metadata DB
    participant S as Object Storage
    U->>B: Chọn tệp cần tải
    B->>A: GET /downloads/{file_id}
    A->>A: Xác thực phiên và danh tính
    A->>M: Đọc metadata của file
    M-->>A: Owner, tenant, object key, trạng thái
    A->>A: Kiểm tra quyền theo object và tenant
    alt Được phép
        A->>S: Tạo URL ký giới hạn cho object
        S-->>A: URL ký có thời hạn
        A-->>B: Trả URL tải
        B->>S: GET object bằng URL ký
        S-->>B: Nội dung tệp
    else Không được phép
        A-->>B: 403 hoặc phản hồi từ chối phù hợp
    end
~~~

Điểm kiểm soát quan trọng nằm ở API trước khi cấp URL ký. Storage xác minh chữ ký và giới hạn kỹ thuật của URL, nhưng thường không biết đầy đủ quyền nghiệp vụ như người dùng có thuộc tenant sở hữu tệp hay không. Vì vậy, không nên dựa vào việc URL khó đoán hoặc bucket riêng tư để thay thế phân quyền ở ứng dụng.

## 2. Phân loại download endpoint và dữ liệu

Trước khi thiết kế kiểm soát, hãy phân loại chức năng tải xuống và dữ liệu mà nó cung cấp.

| Loại endpoint | Ví dụ | Đặc điểm cần kiểm soát |
|---|---|---|
| Tải tệp đơn lẻ | Ảnh đại diện, hóa đơn, hợp đồng | Quyền trên từng file và người sở hữu |
| Tải tài liệu đính kèm | Tệp trong ticket hoặc hồ sơ | Quyền truy cập theo bản ghi cha và tenant |
| Xuất báo cáo | CSV hoặc PDF từ dashboard | Quyền trên tập dữ liệu, giới hạn hàng và lọc trường |
| Tải bản sao dữ liệu | Gói dữ liệu cá nhân của người dùng | Xác minh danh tính, phạm vi và thời hạn liên kết |
| Tải archive | ZIP chứa nhiều tài liệu | Kiểm tra quyền với mọi thành phần trước khi đóng gói |
| Tải artifact | Build artifact, log hoặc gói cài đặt | Quyền theo dự án, repository và môi trường |
| Tải qua CDN | Tệp phân phối toàn cầu | Cache key, token, origin access và thời hạn |

Phân loại dữ liệu có thể gồm công khai, nội bộ, bí mật và dữ liệu nhạy cảm theo quy định của tổ chức. Một endpoint có thể trả về các loại dữ liệu khác nhau tùy tham số hoặc vai trò. Khi đó, cần xác định quyền theo từng đối tượng và từng loại nội dung, không chỉ theo tên endpoint.

Đối với export nhiều bản ghi, quyền phải được áp dụng cho toàn bộ tập dữ liệu. Một người có quyền xem dashboard không nhất thiết có quyền xuất mọi bản ghi hoặc tải dữ liệu thô. Hãy kiểm tra các bộ lọc tenant, phạm vi thời gian, trường được xuất và số lượng bản ghi.

## 3. Mô hình đe dọa cho download endpoint

Khi đánh giá endpoint, hãy xác định tài sản cần bảo vệ, tác nhân có thể gọi, ranh giới tin cậy và kết quả không mong muốn.

### 3.1. Tài sản cần bảo vệ

- Nội dung tệp và bản xuất dữ liệu.
- Metadata như tên tệp, chủ sở hữu, tenant, loại dữ liệu và object key.
- URL ký, token, cookie và thông tin xác thực.
- Quyền truy cập tới storage và CDN.
- Khả năng sẵn sàng của API, worker và storage.
- Bằng chứng kiểm toán về người tạo, người tải và thời điểm tải.

### 3.2. Tác nhân và hành vi cần xem xét

- Người dùng đã đăng nhập cố truy cập tệp của người dùng khác.
- Người dùng thuộc tenant A thay file ID để truy cập tenant B.
- Người nhận URL ký chia sẻ URL cho người khác.
- Người dùng tự động hóa nhiều yêu cầu để tải hàng loạt.
- Bot hoặc tác nhân bên ngoài dò file ID và endpoint.
- Tài khoản dịch vụ bị xâm nhập có quyền đọc storage quá rộng.
- Người dùng nội bộ có quyền hợp lệ nhưng tải dữ liệu vượt nhu cầu công việc.

### 3.3. Các rủi ro phổ biến

| Rủi ro | Nguyên nhân thường gặp | Tác động |
|---|---|---|
| IDOR/BOLA | Chỉ kiểm tra đăng nhập, không kiểm tra quyền trên file | Đọc tệp của người khác hoặc tenant khác |
| Enumeration | ID tuần tự hoặc phản hồi tiết lộ file tồn tại | Dò tìm và thu thập danh sách tệp |
| Path traversal | Ghép đường dẫn từ input không tin cậy | Đọc tệp ngoài thư mục dự kiến |
| Signed URL leakage | URL bearer bị ghi log, chia sẻ hoặc lưu trong lịch sử | Người khác tải được tệp trong thời hạn URL |
| Cache leakage | Cache dùng sai key hoặc cache nội dung riêng tư công khai | Nội dung một người dùng được trả cho người khác |
| Excessive export | Không giới hạn kích thước, số bản ghi hoặc tần suất | Rò rỉ dữ liệu hàng loạt và cạn tài nguyên |
| Unsafe content handling | MIME type hoặc tên tệp không được kiểm soát | Trình duyệt hiển thị nội dung chủ động không an toàn |
| Stale access | URL hoặc quyền còn hiệu lực sau khi thu hồi | Truy cập tiếp tục sau khi người dùng mất quyền |
| Overprivileged storage role | Backend có quyền đọc quá rộng | Một lỗi ứng dụng có thể ảnh hưởng nhiều bucket hoặc tenant |

Mô hình đe dọa cần gắn mỗi rủi ro với endpoint, dữ liệu, danh tính và kiểm soát hiện có. Không phải rủi ro nào cũng áp dụng cho mọi kiểu triển khai; hãy ghi rõ giả định và bằng chứng.

## 4. Xác thực và phân quyền theo từng đối tượng

Đăng nhập thành công chỉ xác nhận danh tính. Trước khi trả tệp hoặc cấp URL tải, backend cần xác minh người gọi được phép truy cập đúng đối tượng đó.

### 4.1. Kiểm tra quyền ở phía server

Với mỗi yêu cầu tải, backend nên:

1. Xác minh phiên hoặc access token còn hiệu lực.
2. Xác định principal, tenant và vai trò từ danh tính đã được xác thực.
3. Tìm metadata tệp bằng định danh nội bộ.
4. Kiểm tra trạng thái tệp: đã sẵn sàng, chưa xóa, không bị cách ly hoặc thu hồi.
5. Xác minh người gọi có quyền trên chính tệp đó hoặc bản ghi nghiệp vụ sở hữu tệp.
6. Xác minh tenant và các điều kiện bổ sung như mục đích, thời gian hoặc trạng thái hồ sơ.
7. Ghi nhận quyết định truy cập và chỉ sau đó mới truyền nội dung hoặc cấp URL ký.

Không tin user_id, tenant_id, owner_id, storage_key hoặc role do client gửi trong query hay request body. Những giá trị này cần được lấy từ danh tính đã xác thực hoặc metadata được quản lý phía server.

### 4.2. Kiểm soát theo object và tenant

Ví dụ, API nhận file_id để tải hóa đơn. Backend cần tìm bản ghi hóa đơn, xác định tenant sở hữu và kiểm tra quyền của principal trên hóa đơn đó. Chỉ so sánh tenant ID do client gửi với một giá trị khác cũng chưa đủ nếu cả hai đều do client kiểm soát.

Với hệ thống đa tenant, mọi truy vấn metadata cần ràng buộc tenant từ ngữ cảnh xác thực. Kiểm tra tenant ở API gateway hoặc giao diện không thay thế kiểm tra trong lớp nghiệp vụ và truy vấn dữ liệu.

### 4.3. Phân biệt quyền xem và quyền xuất

Một người dùng có thể được xem dữ liệu trong giao diện nhưng không được phép tải bản xuất chứa toàn bộ dữ liệu. Nên định nghĩa quyền riêng cho các thao tác như:

- Xem trước một tệp.
- Tải một tệp đơn lẻ.
- Tải nhiều tệp.
- Xuất báo cáo.
- Tạo bản sao dữ liệu.
- Chia sẻ tệp cho người khác.
- Tải artifact hoặc dữ liệu quản trị.

Quyền cần phù hợp với mục đích nghiệp vụ và được rà soát theo chu kỳ.

### 4.4. Phản hồi khi bị từ chối

Dùng mã phản hồi và nội dung phù hợp với thiết kế API. Thông thường, 401 Unauthorized phù hợp khi thiếu hoặc không hợp lệ thông tin xác thực; 403 Forbidden phù hợp khi đã xác định danh tính nhưng không có quyền. Một số hệ thống chọn 404 Not Found để giảm khả năng dò sự tồn tại của đối tượng. Quyết định này cần nhất quán và không làm mất khả năng ghi log kiểm toán ở phía server.

Không trả stack trace, storage key, đường dẫn nội bộ hoặc thông tin về người sở hữu tệp trong lỗi.

## 5. Định danh tệp và bảo vệ đường dẫn

### 5.1. Không dùng đường dẫn do client quyết định

Endpoint không nên nhận một đường dẫn filesystem hoặc object key tùy ý rồi đọc trực tiếp. Ví dụ thiết kế rủi ro là cho client truyền path, folder hoặc tên bucket để backend ghép thành vị trí tệp. Điều này có thể tạo đường dẫn ngoài dự kiến hoặc truy cập tài nguyên không thuộc người gọi.

Thay vào đó, dùng một file ID do ứng dụng quản lý. Backend tra cứu metadata và lấy object key từ bản ghi đã được xác minh. Client không cần biết đường dẫn vật lý, tên bucket hoặc cấu trúc lưu trữ nội bộ.

### 5.2. Dùng định danh khó đoán nhưng vẫn kiểm tra quyền

UUID hoặc định danh ngẫu nhiên giúp giảm khả năng dò tuần tự, nhưng không phải cơ chế phân quyền. Nếu người dùng lấy được ID qua log, email hoặc URL chia sẻ, backend vẫn phải xác minh quyền trên object.

Không dựa vào tính bí mật của file ID để bảo vệ dữ liệu. Đây là defense in depth bổ sung cho authorization.

### 5.3. Chuẩn hóa và kiểm tra tên tệp

Nếu ứng dụng cho phép tên tệp hiển thị hoặc tải về do người dùng đặt:

- Loại bỏ ký tự điều khiển và ký tự phân cách nguy hiểm.
- Không cho tên tệp quyết định thư mục lưu trữ.
- Xử lý Unicode và phần mở rộng nhất quán.
- Tránh tên gây nhầm lẫn như tên có nhiều phần mở rộng hoặc ký tự điều khiển.
- Đặt tên tải xuống từ metadata đã được kiểm tra.
- Không phản chiếu trực tiếp input vào HTTP header.

Đường dẫn storage nên được tạo từ ID nội bộ hoặc cơ chế lưu trữ do server quản lý. Nếu phải thao tác với filesystem, cần chuẩn hóa đường dẫn, giới hạn trong thư mục gốc được cấu hình và xác minh đường dẫn cuối cùng vẫn nằm trong thư mục đó. Tuy nhiên, dùng mapping từ file ID sang object key thường dễ kiểm soát hơn.

## 6. URL ký và liên kết tải tạm thời

Nhiều ứng dụng dùng pre-signed URL hoặc signed URL để cho trình duyệt tải trực tiếp từ object storage/CDN. URL này thường chứa chữ ký và thông tin xác thực tạm thời. Ai sở hữu URL có thể sử dụng nó trong phạm vi chữ ký, nên URL cần được xem như một bearer credential.

### 6.1. Các thuộc tính cần giới hạn

Một URL ký an toàn nên được ràng buộc với:

- Một object cụ thể.
- Một thao tác cụ thể, thường chỉ là GET hoặc HEAD nếu cần.
- Thời hạn ngắn phù hợp với trải nghiệm sử dụng.
- Content disposition và content type được kiểm soát nếu nhà cung cấp hỗ trợ.
- Phương thức và header bắt buộc nếu có.
- Điều kiện truy cập bổ sung được nền tảng hỗ trợ, chẳng hạn mạng hoặc policy.
- Quyền của danh tính tạo chữ ký chỉ đủ để cấp quyền cho object cần thiết.

Không tạo URL ký với quyền đọc toàn bucket hoặc thời hạn dài hơn nhu cầu. Tránh dùng một URL chung cho nhiều tệp hoặc nhiều người dùng nếu không có cơ chế kiểm soát riêng.

### 6.2. Xem URL ký như credential

URL ký có thể bị lộ qua:

- Access log hoặc application log.
- Browser history, clipboard hoặc ảnh chụp màn hình.
- Hệ thống analytics và công cụ theo dõi lỗi.
- Header Referer khi trang tải điều hướng tới một miền khác.
- Email hoặc ứng dụng chat khi người dùng chia sẻ liên kết.
- Ticket hỗ trợ hoặc bản ghi kiểm toán không được che dữ liệu.

Không ghi đầy đủ URL ký vào log. Có thể ghi file ID, người tạo URL, thời điểm, thời hạn và mã tương quan. Nếu cần lưu dấu vết, dùng fingerprint hoặc tham chiếu an toàn thay cho query string chứa chữ ký.

### 6.3. Thu hồi quyền và thời hạn

URL ký thường vẫn dùng được cho tới khi hết hạn hoặc điều kiện chữ ký không còn hợp lệ. Việc thu hồi quyền người dùng trong ứng dụng không nhất thiết vô hiệu hóa URL đã cấp trước đó.

Nếu cần thu hồi tức thời, cân nhắc một trong các mô hình:

- Truyền nội dung qua backend để backend kiểm tra quyền mỗi lần tải.
- Dùng proxy hoặc download gateway có thể xác minh trạng thái hiện tại.
- Cấp URL có thời hạn rất ngắn và chỉ tạo khi người dùng yêu cầu.
- Dùng cơ chế thu hồi hoặc policy của storage/CDN nếu nền tảng hỗ trợ.
- Tách object hoặc credential theo phạm vi nhỏ để giảm ảnh hưởng khi phải thu hồi.

Cần xác định rõ thời gian quyền có thể tiếp tục tồn tại sau khi người dùng bị thu hồi. Đây là một quyết định bảo mật và trải nghiệm cần được ghi nhận.

## 7. Bảo vệ storage và CDN

### 7.1. Storage private-by-default

Bucket hoặc container chứa tệp riêng tư nên mặc định không cho truy cập công khai. Chỉ ứng dụng hoặc workload identity được phép mới có quyền cần thiết. Rà soát:

- Public access block và policy ở cấp bucket/account.
- ACL, role và quyền liên tài khoản.
- Quyền đọc/ghi/xóa tách biệt.
- Mã hóa khi lưu và quản lý khóa.
- Versioning, retention và quy trình xóa.
- Backup và bản sao ở region hoặc account khác.
- Audit log cho truy cập và thay đổi policy.

Không cấp quyền đọc toàn bộ storage cho một dịch vụ chỉ cần tải tệp trong một prefix hoặc nhóm object. Nếu nền tảng hỗ trợ, giới hạn quyền theo bucket, prefix, object và thao tác.

### 7.2. Danh tính workload

Backend hoặc dịch vụ ký URL nên dùng workload identity hoặc role chuyên dụng với quyền tối thiểu. Tránh nhúng access key dài hạn trong mã nguồn, image, cấu hình hoặc pipeline.

Tách quyền tạo URL ký khỏi quyền quản trị storage nếu kiến trúc cho phép. Theo dõi việc sử dụng role, xoay vòng credential và thu hồi quyền khi workload không còn cần.

### 7.3. CDN và cache

CDN có thể cải thiện hiệu năng nhưng cũng tạo rủi ro nếu nội dung riêng tư bị cache sai cách.

Với nội dung nhạy cảm:

- Không cho cache công khai theo mặc định.
- Dùng Cache-Control: private hoặc no-store theo yêu cầu dữ liệu và chính sách.
- Xác minh cache key bao gồm mọi yếu tố cần thiết hoặc tắt cache cho nội dung theo danh tính.
- Không giả định CDN tự kiểm tra quyền nghiệp vụ.
- Bảo vệ origin để client không thể bỏ qua lớp xác thực và gọi trực tiếp storage.
- Xác minh purge/invalidation khi tệp bị thu hồi hoặc thay thế.
- Kiểm tra cách CDN xử lý query string chứa chữ ký và header xác thực.

Một cache key thiếu tenant hoặc danh tính có thể khiến response của người dùng A được tái sử dụng cho người dùng B. Với nội dung riêng tư, kiến trúc cần bảo đảm cache không chia sẻ response giữa các ngữ cảnh quyền khác nhau.

## 8. HTTP response và xử lý nội dung tệp

Response header quyết định cách trình duyệt xử lý tệp và cách các intermediary cache phản hồi.

### 8.1. Content-Disposition

Với tệp cần tải về, thường dùng header Content-Disposition với giá trị attachment và tên tệp đã được làm sạch, ví dụ filename là report.pdf.

Tên tệp phải được tạo hoặc làm sạch ở server. Nếu cần hỗ trợ tên Unicode, dùng filename dự phòng và filename* theo chuẩn phù hợp. Không đưa trực tiếp chuỗi do người dùng nhập vào header.

Chỉ dùng inline khi có nhu cầu hiển thị trong trình duyệt và loại nội dung đã được đánh giá. Với HTML, SVG hoặc các định dạng có thể chứa nội dung chủ động, cân nhắc phân phối từ origin riêng biệt, sandbox hoặc bắt buộc tải xuống tùy yêu cầu.

### 8.2. Content-Type và chống MIME sniffing

Đặt Content-Type theo loại nội dung đã xác minh từ metadata hoặc quy trình kiểm tra tệp. Không tin hoàn toàn phần mở rộng hoặc MIME type do client khai báo lúc upload.

Có thể dùng header X-Content-Type-Options với giá trị nosniff.

Header này yêu cầu trình duyệt không tự suy đoán loại nội dung trong những trường hợp được hỗ trợ. Nó bổ sung cho việc xác định MIME type đúng và chọn cách phân phối phù hợp.

### 8.3. Cache-Control

Chọn chính sách theo độ nhạy cảm và yêu cầu lưu cache:

- no-store: phù hợp khi không muốn browser hoặc intermediary lưu response.
- private: response chỉ dành cho cache riêng của client, không dùng cache chia sẻ.
- public: chỉ dùng khi nội dung thực sự công khai và không phụ thuộc danh tính.

Không dùng một chính sách cache chung cho mọi file. Đặc biệt, response riêng tư đi qua CDN cần được kiểm tra end-to-end.

### 8.4. Range request và tải tiếp tục

HTTP Range cho phép tải một phần nội dung hoặc tiếp tục tải. Khi hỗ trợ Range, cần bảo đảm quyền được xác minh cho cả request ban đầu và các request tiếp tục. Không để Range request bỏ qua authorization, trả dữ liệu từ object khác hoặc vượt giới hạn kích thước.

Nếu dùng ETag hoặc If-Range, cần bảo đảm validator gắn với đúng phiên bản object. Khi tệp bị thay thế hoặc quyền bị thu hồi, xác định hành vi đối với các request tiếp tục đang mở.

### 8.5. Content-Length và phản hồi lỗi

Nếu biết kích thước, trả Content-Length chính xác. Giới hạn kích thước tối đa và thời gian truyền theo nhu cầu nghiệp vụ. Không trả một phần nội dung nhạy cảm khi quá trình xác minh hoặc truyền tải thất bại theo cách có thể làm lộ dữ liệu.

Không để lỗi storage, đường dẫn nội bộ, object key hoặc thông tin cấu hình xuất hiện trong response cho client.

## 9. An toàn nội dung trước khi cho tải

Download endpoint thường cung cấp nội dung do người dùng hoặc hệ thống khác tải lên trước đó. Nếu tệp được lưu và phân phối mà không kiểm tra, ứng dụng có thể trở thành kênh phân phối nội dung độc hại hoặc nội dung không phù hợp.

Một quy trình xử lý tệp có thể gồm:

1. Nhận tệp vào vùng quarantine hoặc vùng lưu tạm có quyền hạn chế.
2. Kiểm tra kích thước, loại tệp và cấu trúc thực tế.
3. Quét malware bằng công cụ được tổ chức phê duyệt.
4. Thực hiện CDR hoặc sandbox nếu loại dữ liệu và mức rủi ro yêu cầu.
5. Ghi trạng thái kiểm tra vào metadata.
6. Chỉ chuyển tệp sang vùng có thể tải sau khi đạt điều kiện.
7. Cách ly hoặc từ chối tệp khi kiểm tra thất bại, đồng thời ghi nhận lý do.

Không chỉ dựa vào phần mở rộng. Một tệp có tên .pdf vẫn có thể chứa định dạng hoặc nội dung khác. ZIP và archive cần giới hạn kích thước giải nén, số lượng file, độ sâu lồng nhau và tỷ lệ nén để tránh tiêu thụ tài nguyên quá mức.

Với tệp do hệ thống tạo, vẫn cần kiểm soát dữ liệu đầu vào, thư viện tạo file, kích thước và quyền truy cập. Không giả định file do backend sinh ra luôn an toàn.

## 10. Giới hạn truy cập và chống tải hàng loạt

Download endpoint có thể bị lạm dụng để thu thập dữ liệu quy mô lớn hoặc làm cạn tài nguyên. Cần giới hạn theo người dùng, tenant, loại thao tác và mức độ nhạy cảm.

Các biện pháp thường dùng:

- Rate limit theo principal, tenant và endpoint.
- Giới hạn số lượt tải đồng thời.
- Giới hạn kích thước tệp, số bản ghi export và tổng dung lượng theo thời gian.
- Phân trang hoặc chia lô có kiểm soát cho báo cáo lớn.
- Yêu cầu quyền riêng cho export hoặc bulk download.
- Xác minh lại danh tính hoặc yêu cầu phê duyệt cho thao tác đặc biệt nhạy cảm.
- Cảnh báo khi một tài khoản tải nhiều tệp bất thường hoặc truy cập nhiều đối tượng không liên quan.
- Dùng hàng đợi và quota cho tác vụ tạo báo cáo lớn.

Không chỉ giới hạn theo IP vì nhiều người dùng hợp lệ có thể dùng chung NAT hoặc proxy. Rate limit nên kết hợp danh tính, tenant, IP và đặc điểm hành vi, đồng thời có cơ chế xử lý ngoại lệ được phê duyệt.

## 11. Ghi log và kiểm toán hoạt động tải xuống

Log giúp điều tra khi có nghi ngờ rò rỉ dữ liệu và xác minh ai đã truy cập tệp. Một sự kiện audit hữu ích có thể ghi:

- Principal ID và tenant đã xác thực.
- File ID hoặc report ID nội bộ.
- Chủ sở hữu hoặc tenant của object.
- Hành động: yêu cầu tải, được phép, bị từ chối, URL ký được cấp hoặc tải hoàn tất nếu có thể xác nhận.
- Thời điểm, request ID và nguồn truy cập ở mức cần thiết.
- Kết quả kiểm tra quyền và policy áp dụng.
- Kích thước hoặc số lượng bản ghi đã tải khi phù hợp.
- Phiên bản endpoint hoặc dịch vụ xử lý.

Không ghi nội dung tệp, access token, cookie, mật khẩu, private key hoặc URL ký đầy đủ. Tránh ghi query string nhạy cảm vào access log. Nếu cần liên kết sự kiện giữa API và storage, dùng correlation ID hoặc mã tham chiếu không chứa credential.

Phân biệt các trạng thái:

- Download requested: người dùng đã yêu cầu tải.
- Authorization passed: backend đã cho phép.
- Signed URL issued: URL ký đã được tạo.
- Transfer started/completed: chỉ ghi nếu hệ thống thực sự có bằng chứng đáng tin cậy.

Việc cấp URL ký không chứng minh người dùng đã tải xong nội dung. Nếu storage cung cấp access log, có thể liên kết sự kiện tải với request ID hoặc thông tin tương quan phù hợp.

## 12. Kiểm thử download endpoint trong phạm vi được duyệt

Kiểm thử phải sử dụng tài khoản, tenant, tệp và môi trường đã được phê duyệt. Ưu tiên dữ liệu tổng hợp. Không truy cập dữ liệu thật ngoài mục tiêu hoặc mở rộng sang storage, CDN và hệ thống bên thứ ba nếu chưa được cho phép.

### 12.1. Kiểm thử xác thực và phân quyền

- Gọi endpoint khi chưa đăng nhập hoặc token hết hạn.
- Dùng tài khoản A yêu cầu file thuộc tài khoản B trong bộ dữ liệu thử nghiệm.
- Dùng người dùng tenant A yêu cầu file của tenant B.
- Kiểm tra quyền xem so với quyền export hoặc bulk download.
- Thử truy cập file đã bị xóa, thu hồi hoặc cách ly.
- Xác minh backend không tin owner_id hoặc tenant_id do client gửi.

Kết quả mong đợi là backend chỉ trả nội dung hoặc cấp URL cho đối tượng mà principal được phép truy cập. Kiểm thử cần xác minh cả phản hồi HTTP và log quyết định ở server.

### 12.2. Kiểm thử định danh và đường dẫn

- Thay file ID bằng một ID thử nghiệm khác trong cùng môi trường.
- Kiểm tra ID không tồn tại và ID không thuộc người gọi.
- Xác minh endpoint không nhận đường dẫn filesystem hoặc object key tùy ý.
- Kiểm tra tên tệp chứa ký tự điều khiển hoặc ký tự đặc biệt được xử lý an toàn.
- Kiểm tra lỗi không tiết lộ đường dẫn nội bộ hoặc storage key.

Chỉ dùng các giá trị thử nghiệm đã chuẩn bị; không thử đường dẫn trên hệ thống thật ngoài phạm vi.

### 12.3. Kiểm thử URL ký

- Xác minh URL hết hạn không còn dùng được.
- Xác minh URL chỉ cho phép object và method đã định.
- Kiểm tra URL không xuất hiện đầy đủ trong application log hoặc analytics.
- Kiểm tra hành vi khi quyền người dùng bị thu hồi sau khi URL được cấp.
- Xác minh URL không cấp quyền tới object khác hoặc bucket khác.
- Kiểm tra redirect và domain tải có đúng phạm vi đã duyệt.

Nếu kiến trúc không hỗ trợ thu hồi tức thời, ghi nhận thời gian quyền còn hiệu lực và xác minh thời hạn phù hợp với yêu cầu.

### 12.4. Kiểm thử header, cache và nội dung

- Xác minh Content-Disposition phù hợp với loại tệp.
- Xác minh Content-Type đúng và có X-Content-Type-Options: nosniff khi phù hợp.
- Kiểm tra Cache-Control cho nội dung riêng tư.
- Xác minh CDN không trả response của tài khoản A cho tài khoản B.
- Kiểm tra Range request vẫn áp dụng authorization.
- Xác minh nội dung bị quarantine không thể tải qua endpoint thông thường.
- Kiểm tra lỗi không trả stack trace, object key hoặc dữ liệu nhạy cảm.

### 12.5. Kiểm thử giới hạn và giám sát

- Xác minh rate limit theo tài khoản và tenant.
- Kiểm tra giới hạn kích thước và số lượng bản ghi export.
- Xác minh hành vi khi có nhiều request đồng thời trong mức thử nghiệm đã duyệt.
- Kiểm tra audit log có đủ principal, file ID, kết quả và correlation ID.
- Xác minh cảnh báo khi có hành vi tải bất thường trong bộ dữ liệu thử nghiệm.

Không thực hiện kiểm thử tải lớn hoặc tạo tải ngoài giới hạn đã phê duyệt. Nếu xuất hiện lỗi dịch vụ hoặc dữ liệu ngoài dự kiến, dừng theo Rules of Engagement.

## 13. Ví dụ: thiết kế endpoint tải hóa đơn

Giả sử một ứng dụng quản lý hóa đơn cung cấp endpoint GET /api/v1/invoices/{invoice_id}/download.

Mỗi hóa đơn thuộc một tenant và có thể chứa tên khách hàng, địa chỉ, mã số thuế và số tiền. Tệp được lưu trong object storage riêng tư. Ứng dụng dùng URL ký để trình duyệt tải trực tiếp.

Thiết kế nên thực hiện:

1. Xác thực access token và lấy principal cùng tenant từ ngữ cảnh đã xác minh.
2. Tra cứu hóa đơn theo invoice_id trong phạm vi tenant.
3. Kiểm tra vai trò và quyền tải hóa đơn, trạng thái hóa đơn và quyền truy cập dữ liệu.
4. Lấy object key từ metadata phía server; không nhận key từ client.
5. Kiểm tra object đã sẵn sàng, không bị cách ly hoặc thu hồi.
6. Tạo URL ký chỉ cho object đó, chỉ cho phép GET và có thời hạn ngắn theo chính sách.
7. Trả URL qua HTTPS, đặt response không cache nếu nội dung hoặc URL nhạy cảm.
8. Ghi audit event gồm principal, tenant, invoice ID, thời điểm và trạng thái cấp URL; không ghi URL ký đầy đủ.
9. Storage chỉ cho phép workload identity có quyền cần thiết tạo hoặc sử dụng chữ ký.
10. Theo dõi log tải từ storage nếu cần xác nhận transfer.

Một số trường hợp cần kiểm tra:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Người dùng tenant A tải hóa đơn của tenant A và có quyền | Được cấp quyền tải |
| Người dùng tenant A thay ID thành hóa đơn tenant B | Bị từ chối |
| Token hết hạn | Yêu cầu xác thực lại |
| Hóa đơn đã bị thu hồi hoặc cách ly | Không cấp URL |
| URL ký hết hạn | Storage từ chối tải |
| URL ký bị ghi vào log | Không xảy ra; log chỉ chứa tham chiếu an toàn |
| CDN nhận request cho nội dung riêng tư | Chỉ trả nội dung khi policy xác minh đúng quyền |
| Người dùng không có quyền export | Không thể dùng endpoint download để vượt quyền |

## 14. Mẫu cấu hình và hồ sơ kiểm soát

Bản ghi sau minh họa các thuộc tính bảo mật của một download endpoint. Nó không phải cấu hình triển khai cho một nền tảng cụ thể; tên trường cần được ánh xạ sang framework và cloud provider đang sử dụng.

~~~yaml
download_endpoint:
  id: invoice-download-v1
  route:
    method: GET
    path: /api/v1/invoices/{invoice_id}/download
    environment: production
  data:
    classification: confidential
    tenant_scoped: true
    object_type: invoice
  authentication:
    required: true
    accepted_identity: user_access_token
  authorization:
    server_side: true
    checks:
      - principal_can_access_invoice
      - invoice_belongs_to_authenticated_tenant
      - invoice_status_allows_download
      - file_is_available_and_not_quarantined
    client_supplied_storage_key: forbidden
  storage:
    public_access: disabled
    identity: dedicated_workload_identity
    permissions:
      - sign_or_read_specific_object
  signed_url:
    enabled: true
    allowed_method: GET
    ttl_seconds: 300
    scope: single_object
    log_full_url: false
  response:
    content_disposition: attachment
    content_type: verified_metadata
    x_content_type_options: nosniff
    cache_control: private_no_store
  limits:
    per_user_rate_limit: enabled
    per_tenant_quota: enabled
    max_file_size: defined_by_policy
  audit:
    log_principal_id: true
    log_file_id: true
    log_authorization_result: true
    log_signed_url: false
    log_file_content: false
  review:
    owner: billing_application_team
    last_verified: "2026-11-28"
~~~

Các giá trị như thời hạn URL, kích thước tệp và quota phải dựa trên yêu cầu nghiệp vụ, khả năng nền tảng và đánh giá rủi ro. Ví dụ 300 giây chỉ minh họa một giá trị ngắn; không nên sao chép thành mặc định chung cho mọi hệ thống.

## 15. Giám sát và chỉ số vận hành

Theo dõi download endpoint cần kết hợp chỉ số kỹ thuật và dấu hiệu truy cập dữ liệu bất thường.

| Chỉ số | Điều cần quan sát |
|---|---|
| Download request volume | Số yêu cầu tải theo endpoint, principal và tenant |
| Authorization denial rate | Tỷ lệ yêu cầu bị từ chối và xu hướng tăng bất thường |
| Cross-tenant denial events | Các lần thử truy cập sai tenant trong bộ dữ liệu hợp lệ |
| Signed URL issuance | Số URL ký được cấp, thời hạn và phạm vi |
| Expired URL attempts | Yêu cầu sử dụng URL đã hết hạn |
| Bulk download volume | Số tệp, số bản ghi hoặc dung lượng tải theo thời gian |
| Download failure rate | Lỗi API, storage, CDN và timeout |
| Data transfer volume | Lưu lượng truyền theo tenant, người dùng và loại dữ liệu |
| Cache behavior | Cache hit/miss và kiểm tra phân tách nội dung riêng tư |
| Audit coverage | Tỷ lệ yêu cầu có sự kiện audit đầy đủ |

Cần xây dựng baseline theo loại người dùng và chức năng. Một nhân viên kế toán có thể tải nhiều hóa đơn theo nhiệm vụ; một tài khoản người dùng thông thường tải hàng nghìn hồ sơ trong thời gian ngắn có thể cần điều tra. Cảnh báo cần dựa trên ngữ cảnh, không chỉ một ngưỡng số lượng chung.

## 16. Sai lầm thường gặp

**Chỉ ẩn nút tải trên giao diện.** Người dùng có thể gọi API trực tiếp. Quyền phải được kiểm tra ở backend cho từng đối tượng.

**Dùng file ID khó đoán như cơ chế bảo mật duy nhất.** ID ngẫu nhiên làm giảm khả năng dò nhưng không thay thế authorization.

**Cho client gửi object key hoặc đường dẫn.** Backend có thể bị dẫn tới tệp ngoài phạm vi. Dùng file ID nội bộ và mapping server-side.

**URL ký có thời hạn quá dài.** Liên kết bị chia sẻ hoặc lộ có thể tiếp tục hoạt động lâu. Giới hạn thời hạn và phạm vi, đồng thời xác định cách thu hồi.

**Ghi URL ký vào log.** Chữ ký trong URL có thể là credential bearer. Che query string và lưu tham chiếu an toàn.

**Cache response riêng tư như nội dung công khai.** CDN có thể trả dữ liệu của người này cho người khác. Kiểm soát cache key, policy và quyền truy cập origin.

**Cho phép mọi người dùng export dữ liệu giống quyền xem.** Export có thể chứa nhiều trường hoặc bản ghi hơn màn hình. Cấp quyền riêng và giới hạn tập dữ liệu.

**Không kiểm tra Range request.** Các request tiếp tục tải có thể đi qua nhánh xử lý khác. Xác minh quyền và object version cho mọi request.

**Tin phần mở rộng tệp.** Tên .pdf hoặc .jpg không chứng minh nội dung đúng định dạng. Kiểm tra loại nội dung và xử lý tệp trước khi phân phối.

**Không ghi audit event.** Khi có sự cố, tổ chức không biết ai đã yêu cầu, được cấp quyền hoặc tải tệp nào. Ghi sự kiện tối thiểu có thể truy vết mà không lưu secret hay nội dung.

## 17. Quy trình rà soát download endpoint

Một vòng rà soát có thể thực hiện theo trình tự:

1. Lập danh sách endpoint tải, export, chia sẻ và URL ký từ API catalog, gateway, repository và log.
2. Xác định loại dữ liệu, tenant, chủ sở hữu và mức quan trọng của từng endpoint.
3. Vẽ luồng từ client qua API, metadata, storage, CDN và audit log.
4. Xác minh authentication và authorization ở cấp principal, tenant, object và action.
5. Kiểm tra file ID, object key, đường dẫn, tên tệp và trạng thái tệp.
6. Rà soát thời hạn, phạm vi, khả năng rò rỉ và thu hồi URL ký.
7. Kiểm tra storage policy, workload identity, origin access và CDN cache.
8. Xác minh response header, MIME type, Range request và cache policy.
9. Kiểm tra rate limit, quota, export size và audit coverage.
10. Thực hiện kiểm thử bằng tài khoản và dữ liệu đã được phê duyệt.
11. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục.
12. Kiểm tra lại sau khi sửa và cập nhật attack surface inventory.

Mỗi endpoint cần có chủ sở hữu, môi trường, dữ liệu, loại xác thực, chính sách phân quyền, storage đích, cache policy, giới hạn tải và bằng chứng kiểm thử. Những thông tin này giúp nhóm phát triển, nền tảng và bảo mật duy trì một mô hình thống nhất.

## Kết luận

Download endpoint có thể làm lộ dữ liệu trực tiếp nếu ứng dụng chỉ kiểm tra đăng nhập hoặc dựa vào URL khó đoán. Cần xác minh quyền trên từng đối tượng và tenant trước khi truyền tệp hoặc cấp URL ký, quản lý object key ở phía server, giới hạn thời hạn và phạm vi URL, bảo vệ storage cùng CDN, cấu hình response và cache phù hợp, giới hạn tải hàng loạt và ghi audit event an toàn. Khi toàn bộ luồng từ client tới storage được kiểm kê và kiểm thử trong phạm vi được duyệt, tổ chức có thể giảm nguy cơ truy cập sai đối tượng, rò rỉ liên kết và phân phối nhầm dữ liệu qua cache.
