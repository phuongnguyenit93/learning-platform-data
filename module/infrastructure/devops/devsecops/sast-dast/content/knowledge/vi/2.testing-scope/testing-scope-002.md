# Lập danh mục tài sản, điểm vào, dữ liệu nhạy cảm và ranh giới tin cậy

## 1. Vì sao cần lập bản đồ phạm vi trước khi quét bảo mật?

Một lệnh quét chạy thành công không có nghĩa là toàn bộ hệ thống đã được kiểm tra. **SAST (Static Application Security Testing)** phân tích mã nguồn hoặc biểu diễn trung gian của chương trình nên chỉ nhìn thấy những kho mã, nhánh và ngôn ngữ đã đưa vào phạm vi. **DAST (Dynamic Application Security Testing)** tương tác với ứng dụng đang chạy nên chỉ tiếp cận được những địa chỉ, luồng nghiệp vụ, trạng thái xác thực và điểm vào mà cấu hình kiểm thử cho phép.

Ví dụ, một công cụ DAST quét trang đăng nhập có thể không bao giờ đi tới API dành cho quản trị viên. Một công cụ SAST quét kho mã API chính có thể bỏ sót dịch vụ xử lý tệp được triển khai từ kho khác. Ngược lại, quét mọi địa chỉ tìm thấy mà không biết chủ sở hữu và dữ liệu bên trong có thể gây ảnh hưởng tới hệ thống ngoài phạm vi được phép.

Vì vậy, trước khi dùng **Semgrep**, **CodeQL** hoặc **OWASP ZAP**, nhóm DevSecOps cần trả lời bốn câu hỏi liên kết với nhau:

1. **Tài sản nào** thuộc hệ thống và cần được bảo vệ hoặc kiểm thử?
2. **Điểm vào nào** tiếp nhận dữ liệu hoặc hành động từ bên ngoài một thành phần?
3. **Dữ liệu nhạy cảm nào** được thu thập, xử lý, lưu trữ và truyền đi?
4. **Ranh giới tin cậy nào** bị vượt qua trong các luồng dữ liệu và thao tác?

Kết quả mong đợi là một danh mục có chủ sở hữu, sơ đồ luồng dữ liệu, ma trận phạm vi SAST/DAST và các kiểm thử ưu tiên có thể đưa vào CI/CD. Đây là công việc nền tảng của chương **Phạm vi kiểm thử** trong module `DEVSECOPS_SAST_DAST`.

### Mục tiêu học tập

Sau bài này, bạn có thể phân biệt bốn khái niệm trên; tạo một danh mục đủ để người khác tái hiện phạm vi kiểm thử; nhận diện nơi dữ liệu vượt ranh giới tin cậy; quyết định trường hợp nào dùng SAST, DAST hoặc kiểm thử thủ công; và xác định những khoảng trống cần bổ sung vào quy trình CI/CD.

## 2. Bốn thành phần của bản đồ phạm vi

| Thành phần | Câu hỏi trọng tâm | Ví dụ trong nền tảng học tập | Điều cần ghi nhận |
| --- | --- | --- | --- |
| **Tài sản (asset)** | Ta sở hữu/vận hành/bảo vệ thứ gì? | API học viên, dịch vụ chấm bài, kho tệp, cơ sở dữ liệu, kho mã | ID, chủ sở hữu, môi trường, địa chỉ/kho mã, mức quan trọng |
| **Điểm vào (entry point)** | Đầu vào nào có thể tác động đến tài sản? | `POST /api/submissions`, webhook, sự kiện hàng đợi, tải tệp lên | Phương thức/kênh, dữ liệu nhận, xác thực, vai trò, thành phần xử lý |
| **Dữ liệu nhạy cảm (sensitive data)** | Thông tin nào cần bảo vệ đặc biệt? | Hồ sơ học viên, điểm số chưa công bố, access token, tệp bài nộp | Phân loại, nơi lưu/truyền, quyền truy cập, yêu cầu lưu giữ |
| **Ranh giới tin cậy (trust boundary)** | Dữ liệu/quyền đi từ miền tin cậy nào sang miền nào? | Internet → API; học viên A → dữ liệu học viên B; API → kho tệp | Bên gửi/nhận, giả định tin cậy, kiểm soát bắt buộc |

**Tài sản không đồng nghĩa với điểm vào.** Cơ sở dữ liệu là tài sản; câu SQL do ứng dụng tạo ra là một luồng tương tác với tài sản đó. Endpoint là điểm vào; chính dịch vụ sở hữu endpoint cũng là tài sản. Một thành phần có thể đồng thời là đích của luồng này và nguồn của luồng khác.

**Ranh giới tin cậy không chỉ là tường lửa.** Hai người dùng đã đăng nhập vẫn ở hai phạm vi quyền khác nhau; tài khoản quản trị và tài khoản học viên có mức đặc quyền khác nhau; một webhook có chữ ký hợp lệ cũng không tự động được phép cập nhật mọi bản ghi. Mỗi lần thay đổi chủ thể, mức quyền, vùng mạng hoặc nơi lưu dữ liệu đều có thể tạo ra ranh giới cần kiểm tra.

## 3. Lập danh mục tài sản có thể kiểm chứng

### 3.1. Xác định hệ thống và phạm vi được phép

Trước tiên, ghi lại tên dịch vụ, mục đích nghiệp vụ, người chịu trách nhiệm, môi trường (`development`, `staging`, `production`) và giới hạn kiểm thử được phê duyệt. Với DAST, cần có **địa chỉ đích chính xác** và tài khoản thử nghiệm có quyền phù hợp. Nếu có tài sản của bên thứ ba, xác nhận rõ phần nào nhóm có quyền kiểm tra; sở hữu tích hợp không đồng nghĩa với quyền quét hệ thống đối tác.

Thu thập danh mục từ nhiều nguồn và đối chiếu chéo: kho mã cùng cấu hình build; sơ đồ triển khai; ingress/API gateway; tài liệu OpenAPI; cấu hình DNS và tên miền; danh sách dịch vụ, hàng đợi, tác vụ định kỳ, kho dữ liệu; tài nguyên cloud và bản kê thành phần phần mềm. Log hoặc telemetry đã loại bỏ dữ liệu nhạy cảm có thể giúp phát hiện các tuyến được gọi thực tế. Không xem một nguồn đơn lẻ là đầy đủ, vì API cũ, dịch vụ nền hoặc tài nguyên tạm thời dễ bị bỏ quên.

### 3.2. Chuẩn hóa trường thông tin

Ví dụ danh mục rút gọn cho một **hệ thống quản lý học tập giả định**:

| ID | Tài sản và chức năng | Nguồn kiểm chứng | Chủ sở hữu | Phạm vi quét đề xuất |
| --- | --- | --- | --- | --- |
| `APP-01` | Giao diện web học viên | Repo `learning-web`, danh sách deployment | Nhóm Web | SAST mã web; DAST các trang công khai và có đăng nhập |
| `API-01` | API hồ sơ và bài nộp | Repo `learning-api`, OpenAPI, ingress | Nhóm Backend | SAST handler/service; DAST các route và vai trò |
| `JOB-01` | Worker xử lý tệp bài nộp | Repo `submission-worker`, cấu hình hàng đợi | Nhóm Backend | SAST parser, xử lý tệp và consumer; kiểm thử tích hợp |
| `DATA-01` | CSDL học viên và kết quả học tập | Sơ đồ dữ liệu, cấu hình kết nối | Nhóm Dữ liệu | Kiểm tra luồng truy cập, quyền và cấu hình; không quét trực tiếp nếu chưa được phép |
| `STORE-01` | Kho lưu tệp bài nộp | Cấu hình object storage | Nhóm Hạ tầng | Kiểm soát quyền truy cập, URL ký và luồng tải lên/xuống |
| `INT-01` | Tích hợp webhook từ đối tác | Cấu hình gateway, tài liệu tích hợp | Nhóm Tích hợp | SAST xác minh chữ ký/đầu vào; DAST endpoint của **chính ứng dụng** |
| `CICD-01` | Pipeline build và tài khoản triển khai | Cấu hình CI/CD, quyền runner | Nhóm DevOps | Rà soát quyền, secret, artifact, nguồn mã được quét |

Tên kho mã và dịch vụ trong bảng chỉ là **dữ liệu minh họa**, không phải tài sản có thật. Khi triển khai, mỗi bản ghi phải trỏ về nguồn kiểm chứng thực tế và có ngày cập nhật. Thêm trạng thái `in-scope`, `out-of-scope` hoặc `pending-approval` cùng lý do để tránh tự suy diễn quyền kiểm thử.

Với tài sản có mã nguồn, cần ghi **repo, nhánh/commit được kiểm tra và thành phần build**. Với ứng dụng chạy, ghi **host, môi trường, phiên bản triển khai, cơ chế xác thực và tuyến mạng có thể truy cập**. Hai mô tả này phải liên kết được với nhau, nếu không nhóm có thể quét mã phiên bản A nhưng DAST lại kiểm tra bản triển khai B.

## 4. Nhận diện điểm vào và dòng dữ liệu

### 4.1. Không chỉ có HTTP API

Một danh mục điểm vào thường cần xét:

- **Web/API:** đường dẫn, HTTP method, path/query parameter, JSON body, header, cookie, WebSocket, GraphQL operation.
- **Tệp và nội dung người dùng:** upload, import CSV, ảnh/tài liệu, dữ liệu metadata, tên tệp, liên kết tải tệp từ URL.
- **Tích hợp bất đồng bộ:** webhook, message queue, event bus, consumer, scheduled job, dữ liệu từ bên cung cấp danh tính (IdP).
- **Quản trị và vận hành:** admin console, endpoint debug/health/metrics, job trigger, callback xác thực, giao diện quản trị nội bộ.
- **Chuỗi build và triển khai:** pull request, dependency, pipeline variable, artifact, container image, secret hoặc cấu hình đưa vào build/deploy.

Đối với mỗi điểm vào, xác định ai có thể gọi, dùng chứng thực gì, dữ liệu nằm ở đâu, ứng dụng kiểm tra những gì và dữ liệu đi tiếp tới thành phần nào. Một route không được mô tả trong OpenAPI vẫn có thể hoạt động; ngược lại, một route trong tài liệu có thể đã bị loại khỏi bản triển khai đang quét.

### 4.2. Mẫu ghi nhận điểm vào

| ID | Điểm vào | Chủ thể gọi | Dữ liệu tiếp nhận | Xác thực và quyền cần có | Đích xử lý |
| --- | --- | --- | --- | --- | --- |
| `EP-01` | `POST /api/login` | Khách chưa đăng nhập | Định danh, mật khẩu | Kiểm tra thông tin đăng nhập; giới hạn tốc độ | Dịch vụ xác thực |
| `EP-02` | `GET /api/students/{id}/results` | Học viên/giảng viên | `id` trong URL, token | Xác thực **và** ủy quyền theo đối tượng | API → CSDL |
| `EP-03` | `POST /api/submissions` | Học viên | Metadata, tệp, mã bài tập | Quyền nộp đúng lớp/bài; kiểm tra loại, kích thước, nội dung tệp | API → kho tệp → worker |
| `EP-04` | `POST /api/webhooks/grading` | Hệ thống đối tác | JSON điểm/kết quả, chữ ký | Xác minh nguồn và chữ ký; kiểm tra quyền cập nhật | API → CSDL |
| `EP-05` | Sự kiện `submission.created` | Dịch vụ phát sự kiện | ID tệp và bài nộp | Định danh producer, định dạng sự kiện, quyền consumer | Queue → worker |

Một mục `GET /api/students/{id}/results` có thể vượt ranh giới **người dùng A → dữ liệu của người dùng B**, ngay cả khi hai người đã đăng nhập hợp lệ. Do đó kiểm thử chỉ xác minh rằng API yêu cầu token là chưa đủ; còn phải xác minh quyền với **từng bản ghi** (BOLA/IDOR).

### 4.3. Vẽ sơ đồ luồng dữ liệu và miền tin cậy

Sơ đồ sau chia hệ thống thành các miền; **mũi tên cắt qua đường biên miền là nơi phải xét kiểm soát bảo mật**:

```mermaid
flowchart LR
    subgraph External["Miền ngoài: không mặc định tin cậy"]
        Browser["Trình duyệt học viên"]
        Partner["Hệ thống đối tác"]
    end
    subgraph AppZone["Miền ứng dụng"]
        Gateway["Ingress / API Gateway"]
        API["API học tập"]
        Worker["Worker xử lý tệp"]
    end
    subgraph DataZone["Miền dữ liệu"]
        DB[("CSDL học viên")]
        Storage[("Kho tệp bài nộp")]
        Queue["Hàng đợi sự kiện"]
    end
    Browser -->|"HTTPS, token, JSON, tệp"| Gateway
    Partner -->|"HTTPS, webhook"| Gateway
    Gateway -->|"Yêu cầu đã định tuyến"| API
    API -->|"Truy vấn có kiểm soát quyền"| DB
    API -->|"Ghi tệp"| Storage
    API -->|"Phát sự kiện"| Queue
    Queue -->|"Lấy thông điệp"| Worker
    Worker -->|"Đọc tệp"| Storage
    Worker -->|"Ghi trạng thái"| DB
```

Những câu hỏi cần đặt tại từng điểm giao cắt:

| Ranh giới | Nguy cơ điển hình | Kiểm soát cần xác minh |
| --- | --- | --- |
| Internet → Gateway/API | Đầu vào giả mạo, lạm dụng, injection | TLS; xác thực thích hợp; rate limiting; validation tại máy chủ |
| Người dùng/tenant A → tài nguyên của B | BOLA/IDOR, vượt quyền | Kiểm tra ủy quyền theo đối tượng và tenant ở mọi thao tác |
| Đối tác → webhook | Giả mạo sự kiện, gửi lại bản tin | Chữ ký/HMAC hoặc cơ chế tương đương; timestamp, chống replay; schema validation |
| API/worker → CSDL | Truy vấn không an toàn, quyền DB quá rộng | Parameterized query; tài khoản DB tối thiểu; kiểm soát truy cập dữ liệu |
| API/worker → object storage | Lộ tệp, thay đổi tệp của người khác | Phân quyền bucket/object; giới hạn URL ký; kiểm tra ownership |
| Hàng đợi → worker | Dữ liệu không hợp lệ, mã thực thi qua parser | Kiểm tra schema; xử lý tệp an toàn; quyền consumer tối thiểu |
| CI runner → hệ thống triển khai | Secret bị lộ hoặc runner lạm quyền | Quyền token tối thiểu, kiểm soát nguồn chạy, cô lập môi trường |

*Quan trọng:* Gateway hoặc WAF không thay cho bước ủy quyền trong ứng dụng. Kiểm tra dữ liệu tại điểm vào cũng không thay cho kiểm tra an toàn ở nơi sử dụng dữ liệu, chẳng hạn truy vấn SQL, HTML renderer hoặc trình xử lý tệp.

## 5. Xác định và phân loại dữ liệu nhạy cảm

Không cần thu thập giá trị thật của mật khẩu, token hay hồ sơ học viên để lập danh mục. Chỉ ghi **loại dữ liệu**, **vị trí**, **đường đi**, **vai trò được phép truy cập** và **chính sách xử lý**. Dữ liệu kiểm thử nên là dữ liệu tổng hợp hoặc đã ẩn danh phù hợp.

Có thể sử dụng thang phân loại nội bộ đơn giản sau (cần ánh xạ với chính sách thực tế của tổ chức):

| Lớp | Ý nghĩa | Ví dụ | Hướng kiểm soát |
| --- | --- | --- | --- |
| `C0 – Công khai` | Được phép công bố | Danh sách khóa học công khai | Bảo vệ tính toàn vẹn; chống sửa trái phép |
| `C1 – Nội bộ` | Dùng trong tổ chức/nhóm được cấp quyền | Cấu hình vận hành không chứa secret, tài liệu nội bộ | Phân quyền, hạn chế truy cập ngoài tổ chức |
| `C2 – Nhạy cảm` | Gắn với cá nhân hoặc nghiệp vụ cần bảo vệ | Email/hồ sơ học viên, điểm số, bài nộp, dữ liệu thanh toán | Phân quyền đối tượng, mã hóa phù hợp, hạn chế ghi log, thời hạn lưu giữ |
| `C3 – Bí mật cấp quyền` | Có thể mở khóa quyền truy cập hoặc thực hiện hành động | Mật khẩu, private key, API key, access/refresh token | Quản lý secret, cấp quyền tối thiểu, vòng đời ngắn khi khả thi, xoay vòng khi lộ |

Một bản ghi dữ liệu nên có tối thiểu: `data_id`, `classification`, `origin`, `processing_assets`, `storage_location`, `receivers`, `authorized_roles`, `retention_rule`, `logging_rule` và `owner`. Nếu chưa biết, ghi `UNKNOWN` và người chịu trách nhiệm xác minh; không điền theo phỏng đoán.

Ví dụ theo dõi dữ liệu `submission_file`:

1. Học viên tải tệp qua `EP-03`, mang theo token và mã bài tập.
2. API xác minh học viên thuộc lớp, còn thời hạn nộp và được nộp cho bài tập đó.
3. API lưu tệp vào kho giới hạn quyền; chỉ ghi **định danh tệp** cần thiết vào sự kiện.
4. Worker đọc tệp qua quyền riêng, xử lý nội dung như **dữ liệu không tin cậy**, sau đó ghi kết quả và trạng thái vào CSDL.
5. Endpoint tải xuống kiểm tra quyền người yêu cầu đối với bài nộp trước khi cấp nội dung hoặc URL ký thời hạn ngắn.

Những vị trí có nguy cơ rò rỉ gồm log request/response, URL query, báo cáo quét, artifact CI, message queue, hệ thống giám sát và bản sao lưu. Khi dùng DAST, phải xem **bản ghi kết quả kiểm thử** cũng có thể chứa dữ liệu nhạy cảm: giới hạn quyền xem, ẩn token và thiết lập thời gian lưu phù hợp.

## 6. Từ bản đồ phạm vi đến quyết định SAST, DAST

Đầu tiên, ánh xạ mỗi điểm vào tới **đoạn mã xử lý (source → transformation → sink)** và **địa chỉ/luồng đang chạy**. Từ đó xác định phương pháp kiểm tra thực tế:

| Rủi ro/câu hỏi kiểm thử | SAST (Semgrep/CodeQL) hỗ trợ gì? | DAST (ZAP) hỗ trợ gì? | Phần cần bổ sung |
| --- | --- | --- | --- |
| SQL injection trong tham số tìm kiếm | Tìm dòng dữ liệu không tin cậy đi đến truy vấn SQL hoặc mẫu nối chuỗi nguy hiểm | Gửi payload an toàn trong phạm vi cho phép; quan sát phản hồi ứng dụng | Xem code path, quyền DB, xác nhận bằng chứng trước khi kết luận |
| XSS trong nội dung hiển thị | Tìm cách đưa dữ liệu người dùng vào HTML/DOM sink không an toàn | Kiểm tra hành vi phản hồi/render khi có điểm vào tương ứng | Xem ngữ cảnh encode và chính sách CSP; đánh giá kết quả thật |
| IDOR/BOLA ở endpoint kết quả học viên | Rà soát nơi thiếu/không nhất quán kiểm tra quyền; rule tĩnh có thể bỏ sót logic nghiệp vụ | Thử **hai tài khoản thử nghiệm khác nhau** trên cùng loại tài nguyên | Kịch bản thủ công hoặc API test có kiểm tra kỳ vọng theo role/tenant |
| Tệp tải lên bị xử lý không an toàn | Kiểm tra parser, loại tệp, ghi đường dẫn, gọi lệnh và luồng dữ liệu | Kiểm tra giới hạn upload và phản hồi ở staging với tệp mẫu vô hại | Phân tích pipeline xử lý tệp và sandbox của worker |
| Webhook giả mạo | Kiểm tra logic xác minh chữ ký và xử lý replay trong mã | Kiểm tra request thiếu/sai chữ ký và kết quả trả về | Xác nhận chính sách xác thực và chống replay bằng test tích hợp |
| Secret hard-code hoặc lộ trong log | Rà soát mã và cách ghi log; dùng thêm **secret scanning** chuyên dụng | Có thể quan sát dữ liệu vô tình lộ qua HTTP, nếu endpoint truy cập được | Kiểm tra CI artifact, cấu hình và quyền truy cập log |
| API/quản trị bị công khai ngoài dự kiến | Phân tích route, middleware và cấu hình phân quyền trong mã | Khám phá endpoint và kiểm tra response/khả năng truy cập trong phạm vi | Đối chiếu ingress, API catalog và cấu hình triển khai |
| Lỗ hổng thư viện phụ thuộc | SAST có thể phát hiện một số mẫu sử dụng nguy hiểm; không đủ để kiểm kê CVE | Có thể thấy biểu hiện ở runtime nhưng không nhận diện đầy đủ phụ thuộc | **SCA/dependency scanning**, SBOM và quản lý bản vá |

**SAST và DAST bổ trợ nhau, không chứng minh thay cho nhau.** SAST có thể thấy nhánh mã ít được thực thi nhưng khó khẳng định một đầu vào thực sự truy cập được hoặc người dùng có quyền nào. DAST quan sát hệ thống thật nhưng có thể không đi qua một tuyến, vai trò, trạng thái hoặc xử lý nền. Kiểm thử logic phân quyền thường cần test có hiểu biết về nghiệp vụ.

### 6.1. Ma trận kiểm soát phạm vi

Thiết kế bảng truy vết để mỗi phát hiện hoặc khoảng trống đều có đích cụ thể:

| Tài sản | Điểm vào/luồng | Ranh giới | Rủi ro ưu tiên | SAST | DAST hoặc test hành vi |
| --- | --- | --- | --- | --- | --- |
| `API-01` | `EP-02` – đọc điểm | User A → bản ghi B | Vượt quyền đọc điểm | CodeQL/Semgrep kiểm tra middleware và service | Test hai học viên và một giảng viên; xác nhận `403/404` theo hợp đồng API |
| `API-01` | `EP-03` – nộp bài | Browser → API → storage | Tải tệp không hợp lệ, lộ tệp | Quét handler upload và xử lý đường dẫn | Kiểm thử giới hạn tệp, vai trò, quyền tải xuống |
| `JOB-01` | `EP-05` – sự kiện queue | Producer → worker | Dữ liệu event và parser không tin cậy | Quét consumer và thư viện parse | Test tích hợp với sự kiện lỗi định dạng, không chỉ dựa vào crawl HTTP |
| `INT-01` | `EP-04` – webhook | Đối tác → API | Sự kiện giả mạo/replay | Rà soát verify signature, timestamp | Test request không hợp lệ trong môi trường cho phép |

Ma trận này giúp phát hiện **lỗ hổng phạm vi**: `JOB-01` có mã cần SAST nhưng không có HTTP endpoint để ZAP crawl; `EP-02` có thể hiển thị trong OpenAPI nhưng ZAP không đi vào nếu chưa đăng nhập; một route admin có thể cần tài khoản riêng.

### 6.2. Lập mức ưu tiên theo rủi ro

Để triage đơn giản, cho mỗi dòng kiểm thử ba đánh giá từ 1 đến 3: **E – mức phơi lộ** (ít → Internet), **D – độ nhạy dữ liệu** (thấp → rất nhạy), **I – tác động nếu bị lạm dụng** (nhỏ → nghiêm trọng). Dùng `E × D × I` như **chỉ báo xếp hàng nội bộ**, không phải thước đo CVSS hay xác suất xảy ra lỗ hổng. Ghi giả định của điểm số, sau đó điều chỉnh theo bối cảnh và yêu cầu pháp lý.

Ví dụ: route đọc điểm của học viên có `E=3`, `D=3`, `I=3` nên điểm sàng lọc là `27`; endpoint health chỉ trả trạng thái tối giản có thể là `E=3`, `D=1`, `I=1` nên được xếp sau. Điểm cao giúp ưu tiên **kiểm tra**, không phải kết luận hệ thống đang có lỗ hổng.

## 7. Thực hành lập phạm vi trên một trường hợp cụ thể

**Tình huống:** hệ thống học tập chuẩn bị đưa chức năng nộp bài lên môi trường staging. Có `learning-web`, `learning-api`, `submission-worker`, object storage và một webhook nhận kết quả chấm bài. Nhóm được phép kiểm tra ứng dụng staging và ba kho mã của mình, nhưng **không** được quét hệ thống đối tác.

**Bước 1 — Khoanh vùng.** Xác nhận commit tương ứng với bản staging, các hostname được phép kiểm tra, tài khoản mẫu của học viên/giảng viên, thời gian chạy DAST và loại phép thử được chấp thuận. Ghi rõ thành phần ngoài phạm vi cùng lý do.

**Bước 2 — Lập danh mục.** Điền ít nhất năm tài sản: web, API, worker, kho tệp, CSDL. Thêm chủ sở hữu, môi trường, liên kết nguồn thông tin và mức độ nhạy cảm. Với tài sản không có URL công khai như worker, ghi kênh tương tác qua queue hoặc job trigger.

**Bước 3 — Đi theo một luồng dữ liệu.** Bắt đầu từ upload bài, ghi trường request, vị trí tệp sau lưu, sự kiện phát đến worker, kết quả ghi CSDL, nơi người học/giảng viên tải tệp. Đánh dấu ít nhất ba ranh giới: trình duyệt → API, API → storage, queue → worker. Bổ sung ranh giới *học viên này → dữ liệu học viên khác*.

**Bước 4 — Chỉ định kiểm thử.** Đối với mã upload/parser dùng Semgrep hoặc CodeQL để tìm luồng dữ liệu và thao tác nguy hiểm; đối với endpoint staging dùng ZAP để quan sát và kiểm tra phản hồi HTTP trong phạm vi. Kiểm tra quyền tải xuống bằng tài khoản thử nghiệm A/B. Đối với webhook, gửi các request giả lập có/không có chữ ký tới **endpoint staging do nhóm sở hữu**, không tác động vào máy chủ của đối tác.

**Bước 5 — Ghi kết quả có thể tái hiện.** Mỗi dòng có `asset_id`, `entry_point_id`, phiên bản/commit, môi trường, công cụ, cấu hình/role, kết quả, bằng chứng đã khử nhạy cảm, người xử lý và trạng thái (`covered`, `partial`, `not-tested`). Không ghi `covered` chỉ vì công cụ chạy thành công: phải có bằng chứng điểm vào hoặc đoạn mã mục tiêu đã thực sự nằm trong lượt quét.

Một biểu diễn YAML có thể lưu cùng tài liệu phạm vi của dự án (chỉ là **mẫu minh họa**, không cần đưa bí mật vào file):

```yaml
service: learning-platform-example
environment: staging
release: "commit-sha-or-release-id"
approved_targets:
  - "https://staging.learning.example.test"
assets:
  - id: API-01
    owner: backend-team
    repository: learning-api
    data_classes: [C2, C3]
    entry_points:
      - id: EP-02
        method: GET
        path: /api/students/{id}/results
        roles: [student, instructor]
        trust_boundary: "authenticated-user -> student-record"
        security_checks:
          - "object-level authorization"
          - "role/tenant isolation"
        sast: [semgrep, codeql]
        dast: [zap-authenticated, role-based-api-test]
        coverage: partial
        gap: "chua co test hai tai khoan hoc vien"
```

Trong bản làm thật, bổ sung phiên bản công cụ, đường dẫn báo cáo đã giới hạn quyền, ngày cập nhật và phê duyệt phạm vi. Không nhúng access token hoặc mật khẩu vào YAML; cấp thông tin thử nghiệm qua secret manager của CI.

## 8. Đưa danh mục vào CI/CD và duy trì độ phủ

Danh mục có giá trị khi nó được sử dụng để chọn mục tiêu quét và cập nhật cùng thay đổi kiến trúc:

| Thời điểm | Hoạt động đề xuất | Điều kiện để coi là có độ phủ |
| --- | --- | --- |
| Pull request | Chạy Semgrep và/hoặc CodeQL trên kho mã, ngôn ngữ, thư mục đã xác định; xét thay đổi route và dữ liệu | Repo/module cần quét xuất hiện trong cấu hình, kết quả gắn với commit |
| Sau khi deploy staging | Chạy ZAP baseline hoặc kiểm tra HTTP được phép trên host staging; cấu hình xác thực cho khu vực cần đăng nhập | Kết quả chỉ ra host, tài khoản vai trò, route thực sự được khám phá/kiểm tra |
| Theo lịch hoặc trước phát hành quan trọng | Quét DAST sâu hơn khi được phép; test API theo vai trò; bổ sung integration/security test cho queue/worker | Có bằng chứng cho các luồng quan trọng, không chỉ trang đăng nhập |
| Khi thêm endpoint, dịch vụ, tenant, nguồn dữ liệu | Cập nhật asset/entry point/boundary trong cùng quá trình review thay đổi | Bản đồ, ma trận kiểm thử và chủ sở hữu được cập nhật trước phát hành |
| Khi xử lý phát hiện | Xác minh với code path/HTTP evidence, triage cảnh báo sai và kiểm thử lại | Có trạng thái, người chịu trách nhiệm, bằng chứng và ngày kiểm tra lại |

Ví dụ lệnh SAST thực hiện trong một kho mã đã được cấp phép:

```bash
# Chạy trong thư mục repository cần kiểm tra.
semgrep scan --config auto --json --output semgrep-results.json
```

Với CodeQL, cấu hình code scanning phải bao gồm **đúng ngôn ngữ, kho mã và bước build cần phân tích**; phân tích thành công trên một repo không suy ra độ phủ của mọi repo khác. Với ZAP, cấu hình target, context, cơ chế đăng nhập, loại spider/scan và những đường dẫn loại trừ phải được review theo phạm vi đã thống nhất. Một baseline scan thiên về quan sát thụ động không thay thế các kịch bản quét chủ động hay kiểm thử logic nghiệp vụ.

Nên tách các phép kiểm tra ít gây ảnh hưởng chạy ở PR khỏi những phép thử DAST chủ động có thể thay đổi trạng thái ứng dụng. Các phép thử có khả năng tạo/sửa/xóa dữ liệu phải dùng staging với dữ liệu mẫu, tài khoản giới hạn quyền, giới hạn tốc độ và phương án hoàn nguyên. Không đưa target production vào danh sách quét chủ động nếu chưa được cho phép rõ ràng.

Khi thiết lập *quality gate*, không nên chặn build chỉ dựa trên số lượng cảnh báo thô. Xác minh mức độ nghiêm trọng, khả năng khai thác, bằng chứng, trùng lặp và quy định nội bộ; một cảnh báo sai cần có lý do, phạm vi ngoại lệ, người duyệt và thời hạn xem lại. Tương tự, báo cáo “0 findings” **không** thể coi là an toàn nếu vẫn tồn tại nhiều asset/route ở trạng thái `not-tested`.

### Cách đo độ phủ mà không gây hiểu lầm

Có thể báo cáo các số riêng biệt:

- **Độ phủ tài sản:** số tài sản trong phạm vi đã được gắn với phép kiểm tra phù hợp / tổng tài sản trong phạm vi.
- **Độ phủ điểm vào:** số điểm vào đã kiểm tra đúng vai trò và kịch bản / tổng điểm vào dự kiến kiểm tra.
- **Độ phủ luồng rủi ro cao:** số luồng ưu tiên có bằng chứng test / tổng số luồng ưu tiên.
- **Khoảng trống còn mở:** các tài sản không có owner, route không được crawler chạm tới, role thiếu tài khoản test, scanner không hỗ trợ ngôn ngữ hoặc luồng bất đồng bộ.

Mọi tỷ lệ cần nêu rõ **mẫu số, phiên bản và điều kiện được tính là covered**. Phần bị loại khỏi phạm vi phải được ghi riêng; không âm thầm bỏ khỏi bảng để tỷ lệ có vẻ tốt hơn.

## 9. Các lỗi lập phạm vi thường gặp

| Sai sót | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ liệt kê domain/trang chủ | Bỏ sót API, worker, webhook, admin route | Đối chiếu repo, gateway, OpenAPI, queue và deployment |
| Đồng nhất “đăng nhập được” với “được truy cập mọi tài nguyên” | Bỏ sót IDOR/BOLA, lỗi phân tách tenant | Đánh dấu ranh giới quyền giữa người dùng và kiểm thử theo đối tượng |
| Chỉ chạy DAST với tài khoản khách | Không thấy các chức năng sau đăng nhập | Khai báo context/session hợp lệ và kịch bản theo role |
| Quét kho mã nhưng không đối chiếu bản đang chạy | Kết luận sai về mức độ phơi lộ của phát hiện | Ghi commit, release và mapping repo → deployment |
| Đưa secret hoặc PII thật vào tệp scope/report | Tự tạo điểm rò rỉ qua CI và artifact | Dùng tên loại dữ liệu, dữ liệu mẫu, che giá trị và giới hạn quyền đọc |
| Quên tài nguyên đối tác và quyền được kiểm thử | Kiểm thử vượt phạm vi được phép | Ghi allowlist, owner, hệ thống ngoài phạm vi và yêu cầu phê duyệt |
| Cho rằng “ZAP không phát hiện” nghĩa là “không có lỗi” | Bỏ sót luồng không crawl được, nghiệp vụ và worker | Theo dõi coverage/gaps; bổ sung SAST và test thủ công/integration |
| Giữ một danh mục không cập nhật | Tài sản mới xuất hiện ngoài kiểm soát | Gắn cập nhật danh mục với thay đổi route, hạ tầng và release |

## 10. Checklist bàn giao phạm vi kiểm thử

Trước khi chuyển sang cấu hình quét, người lập phạm vi cần xác nhận:

- [ ] Có tên dịch vụ, môi trường, owner, danh sách mục tiêu **được phép** kiểm thử và danh sách loại trừ.
- [ ] Mỗi tài sản quan trọng có ID, chức năng, repo hoặc địa chỉ triển khai, phiên bản và nguồn kiểm chứng.
- [ ] Đã kê khai các endpoint HTTP cùng điểm vào không phải HTTP (queue, webhook, upload, job, admin).
- [ ] Mỗi dữ liệu nhạy cảm có loại/phân lớp, nơi phát sinh, lưu trữ, bên được phép nhận và quy tắc log/lưu giữ.
- [ ] Đã vẽ các luồng dữ liệu chính và xác định ranh giới mạng, định danh, role, tenant và dịch vụ.
- [ ] Có ma trận nối tài sản/điểm vào/rủi ro với **SAST**, **DAST** hoặc security test bổ sung.
- [ ] Có tài khoản dữ liệu mẫu và phương án chạy DAST an toàn trong môi trường được duyệt.
- [ ] Phạm vi SAST khớp mã nguồn cần kiểm tra; phạm vi DAST khớp bản triển khai cần đánh giá.
- [ ] Các thiếu sót coverage, trường `UNKNOWN`, ngoại lệ và người xử lý được ghi nhận công khai trong nhóm.
- [ ] Kết quả quét, bằng chứng kiểm tra lại và tài liệu phạm vi được lưu trữ có phân quyền phù hợp.

**Tự kiểm tra:** Nếu pipeline báo “SAST: 0 cảnh báo, DAST: 0 cảnh báo” nhưng dịch vụ worker xử lý tệp chưa có trong danh sách repo quét và ZAP chỉ truy cập trang login, bạn có thể kết luận hệ thống an toàn không? **Không.** Cần bổ sung `JOB-01` vào SAST, kiểm tra parser/luồng queue bằng test thích hợp và cấp kịch bản/tài khoản xác thực để DAST đi tới các điểm vào cần kiểm tra. Chỉ khi danh mục và bằng chứng độ phủ khớp nhau mới có cơ sở diễn giải kết quả quét.

Việc lập danh mục tài sản, điểm vào, dữ liệu nhạy cảm và ranh giới tin cậy biến một hoạt động “chạy công cụ” thành **kế hoạch kiểm thử có chủ đích, truy vết được và lặp lại được**. Nó giúp tìm đúng lỗ hổng trong mã nguồn và hành vi ứng dụng, xử lý cảnh báo sai trên cơ sở bằng chứng, đồng thời xác định chính xác phép kiểm tra nào cần xuất hiện trong CI/CD.
