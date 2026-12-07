# Đặt giới hạn tốc độ, mức đồng thời và ngân sách tài nguyên

## Mục tiêu bài học

Một phép quét bảo mật có thể phát hiện lỗ hổng nhưng cũng có thể làm môi trường kiểm thử chậm, hết tài nguyên, khóa tài khoản hoặc tạo ra nhiều dữ liệu ngoài ý muốn. Vì thế, trước khi chạy **SAST** (Static Application Security Testing) và **DAST** (Dynamic Application Security Testing), nhóm DevSecOps cần xác định rõ tốc độ, số tác vụ thực hiện đồng thời và tổng ngân sách tài nguyên mà hoạt động quét được phép tiêu thụ.

Bài học này thuộc chủ đề **Môi trường an toàn** của module **DEVSECOPS_SAST_DAST**. Sau bài học, bạn có thể:

- Phân biệt giới hạn số yêu cầu/giây, số yêu cầu đồng thời, thời gian, CPU, RAM, dung lượng và tổng số yêu cầu.
- Tính toán một ngân sách quét DAST có kiểm soát dựa trên môi trường, độ trễ và lượng truy cập nền.
- Giới hạn mức dùng tài nguyên khi chạy SAST bằng Semgrep hoặc CodeQL trong CI/CD.
- Thiết lập quy tắc giám sát, giảm tốc độ và dừng quét khi ứng dụng có dấu hiệu quá tải.
- Phân tích tình huống nhiều scanner dùng chung một môi trường và lựa chọn cách phân bổ tài nguyên phù hợp.

## 1. Vì sao kiểm thử bảo mật phải có ngân sách?

SAST và DAST tạo tải theo những cách khác nhau:

| Kỹ thuật | Nguồn tải chính | Thành phần có thể bị ảnh hưởng |
| --- | --- | --- |
| **SAST với Semgrep** | Phân tích nhiều file, áp dụng nhiều quy tắc, chạy nhiều tác vụ song song | CPU, RAM, I/O, đĩa và thời gian của runner CI |
| **SAST với CodeQL** | Tạo cơ sở dữ liệu phân tích mã, truy vấn luồng dữ liệu, lưu kết quả trung gian | CPU, RAM, I/O, dung lượng đĩa và giới hạn của runner |
| **DAST với OWASP ZAP** | Crawl, gửi yêu cầu HTTP, thử nhiều tham số và payload | Web server, API gateway, WAF, database, cache, hàng đợi, dịch vụ bên thứ ba |

SAST thường không gửi HTTP đến ứng dụng cần kiểm tra, nhưng có thể chiếm hết tài nguyên runner khiến các job build, test hoặc deploy bị chậm. DAST gửi lưu lượng thực đến ứng dụng đang chạy; các yêu cầu có thể gây ghi dữ liệu, kích hoạt tác vụ nền hoặc tạo chi phí dịch vụ.

Ví dụ, một lượt active scan trên endpoint tìm kiếm có thể gửi hàng nghìn tổ hợp tham số. Nếu endpoint đó truy vấn database phức tạp, chỉ vài yêu cầu đồng thời cũng có thể tạo tải lớn hơn nhiều so với cùng số yêu cầu tới trang tĩnh.

**Mục tiêu của giới hạn không phải làm scanner chạy càng nhanh càng tốt**, mà là duy trì hoạt động kiểm thử đủ sâu trong phạm vi được phép mà hệ thống, người dùng thử nghiệm và pipeline vẫn vận hành ổn định.

## 2. Ba loại giới hạn cần phân biệt

### 2.1. Giới hạn tốc độ (rate limit)

**Tốc độ yêu cầu** thể hiện số HTTP request được khởi tạo trong một khoảng thời gian, thường dùng đơn vị **RPS (requests per second)** hoặc request/phút.

- 2 RPS nghĩa là trung bình tối đa hai yêu cầu được phát sinh mỗi giây theo chính sách đã cấu hình.
- Giới hạn **theo host** bảo vệ một origin cụ thể.
- Giới hạn **toàn chiến dịch** kiểm soát tổng lưu lượng từ nhiều scanner, runner hoặc phiên chạy.
- Giới hạn **theo tài khoản hoặc route** bảo vệ các chức năng nhạy cảm như đăng nhập, gửi thông báo, tìm kiếm hoặc tạo đơn hàng.

Một mức trung bình 2 RPS vẫn có thể cho phép nhiều yêu cầu dồn vào cùng thời điểm nếu cơ chế điều tiết cho phép burst. Vì vậy cần định nghĩa **mức burst tối đa** thay vì chỉ ghi tốc độ trung bình.

### 2.2. Giới hạn đồng thời (concurrency limit)

**Đồng thời** là số tác vụ hoặc request đang được xử lý cùng một thời điểm. Với DAST, đây thường là số request **đang chờ phản hồi**; với SAST, có thể là số worker/process đang phân tích cùng lúc.

Nếu giới hạn tốc độ là 2 RPS nhưng mỗi request mất 10 giây mới kết thúc, scanner không giới hạn đồng thời có thể tích lũy nhiều kết nối đang mở. Ngược lại, giới hạn hai request đồng thời vẫn có thể tạo số request/giây cao nếu máy chủ phản hồi rất nhanh.

Do đó, **rate limit và concurrency limit là hai hàng rào khác nhau**; cần sử dụng đồng thời.

### 2.3. Ngân sách tài nguyên (resource budget)

Ngân sách là mức tiêu thụ tối đa cho **một lượt quét hoặc cả đợt kiểm thử**, gồm một hoặc nhiều chỉ số sau:

| Ngân sách | Ví dụ đơn vị | Áp dụng |
| --- | --- | --- |
| Tổng số yêu cầu | request/lượt | DAST, giới hạn lượng tương tác |
| Thời lượng quét | phút, giờ | Cả SAST và DAST |
| CPU | vCPU, CPU-seconds | SAST, scanner DAST, môi trường đích |
| RAM | MiB, GiB | SAST, scanner và ứng dụng |
| Đĩa và artifact | GiB, số ngày giữ kết quả | Database CodeQL, báo cáo ZAP, log và cache |
| Lưu lượng mạng | MiB/GiB, băng thông | DAST, proxy, API gateway |
| Số lần thử lại | retry/request, retry/toàn job | DAST và kết nối scanner |
| Tài nguyên nghiệp vụ | Số email thử, bản ghi tạo mới, job nền, đơn hàng giả | DAST có thao tác ghi |
| Chi phí cloud | Mức chi phí hoặc quota đã duyệt | Môi trường dùng tài nguyên tính phí |

Giới hạn thời gian không thay thế giới hạn request: một scanner có thể gây tải rất cao chỉ trong một phút. Ngược lại, giới hạn 500 request không ngăn một request treo quá lâu hoặc sử dụng quá nhiều bộ nhớ. Phải xét cả **tốc độ tức thời, mức đồng thời và tổng tiêu thụ**.

## 3. Xây dựng ngân sách DAST theo cách có thể kiểm chứng

### 3.1. Đo trạng thái nền trước khi quét

Trước khi chọn một con số RPS, cần biết môi trường đang vận hành ra sao:

1. Xác nhận đây là staging, test hoặc môi trường được chủ sở hữu phê duyệt để quét; ưu tiên dữ liệu tổng hợp và tenant thử nghiệm.
2. Thu thập lưu lượng nền, độ trễ p50/p95, tỷ lệ HTTP 5xx, tỷ lệ HTTP 429, CPU/RAM, số kết nối database và độ dài queue.
3. Xác định thời điểm có batch job, lịch đồng bộ, backup, deployment hoặc kiểm thử hiệu năng khác; tránh chồng thời gian.
4. Phân loại endpoint theo chi phí: trả dữ liệu tĩnh, truy vấn database, xác thực, ghi dữ liệu, upload hoặc gọi dịch vụ ngoài.
5. Thống nhất mức tải bổ sung mà chủ sở hữu môi trường chấp thuận. Không suy ra “còn 50% CPU” nghĩa là có thể tăng 50% request.

Trong môi trường production, yêu cầu phải chặt hơn: được phép quét gì, ai trực vận hành, có quyền dừng hay không và tác động tối đa chấp nhận được. Mọi mức ở bài này là **ví dụ để học**, không phải ngưỡng an toàn chung cho mọi hệ thống.

### 3.2. Tính ngân sách sơ bộ

Gọi:

- **R**: giới hạn tốc độ trung bình, request/giây.
- **T**: thời lượng quét tối đa, giây.
- **N**: tổng số request cho phép trong cả lượt quét.
- **C**: số request đồng thời tối đa.
- **L**: thời gian xử lý trung bình một request, giây.

Trong trường hợp phát request liên tục ở tốc độ cố định, số request theo giới hạn tốc độ và thời gian bị chặn bởi:

\[
N_{rate} \le R \times T
\]

Ngân sách thực tế nên áp dụng cả hạn mức tổng:

\[
N_{effective} = \min(N_{max},\ R\times T)
\]

Nếu cơ chế rate limit cho phép một lượng burst ban đầu, cần cộng hoặc quản lý riêng phần burst theo cách triển khai token bucket; không coi biểu thức trên là bảo đảm tuyệt đối khi không có bộ đếm request toàn cục.

Theo định luật Little, trong một hệ thống tương đối ổn định, số request đang xử lý trung bình xấp xỉ **tốc độ xử lý nhân với thời gian xử lý trung bình**:

\[
C_{avg} \approx R_{actual}\times L_{avg}
\]

Đây là quan hệ dùng để **ước lượng**, không phải công thức bảo đảm không vượt ngưỡng. Độ trễ biến động, retry, timeout và request chậm có thể làm concurrency tăng đột ngột. Vì thế phải đặt **C tối đa** trực tiếp.

**Ví dụ:** Nhóm vận hành phê duyệt một lượt DAST bổ sung không quá **2 RPS** lên staging trong **15 phút**, giới hạn **2 request đồng thời** và tối đa **600 request**. Nếu chỉ dùng tốc độ và thời gian, 2 × 900 = 1.800 request; nhưng do có giới hạn tổng, job phải dừng khi đạt **600 request**, dù còn thời gian. Job cũng phải dừng khi hết 15 phút hoặc khi chạm điều kiện an toàn khác, tùy điều kiện nào đến trước.

### 3.3. Đặt giới hạn theo nhiều cấp

Một cấu hình thực tế nên có các cấp độc lập:

| Cấp | Ví dụ | Lý do |
| --- | --- | --- |
| Toàn chiến dịch | Tối đa 2 request/giây từ mọi runner | Tránh nhiều job cộng dồn tải |
| Theo origin | Tối đa 2 request/giây tới staging API | Bảo vệ một dịch vụ |
| Theo route nhạy cảm | Tối đa 1 request mỗi 10 giây tới endpoint đăng nhập | Tránh khóa tài khoản, tăng chi phí xác thực |
| Theo phiên quét | Tối đa 600 request và 15 phút | Đảm bảo ngân sách hữu hạn |
| Theo in-flight | Tối đa 2 request đang chờ | Chặn số kết nối tích lũy khi server chậm |
| Theo retry | Không quá 1 lần thử lại cho một request an toàn | Tránh khuếch đại lỗi thành bão request |

Nếu ba runner đều tự giới hạn 2 RPS mà không có bộ điều tiết dùng chung, tốc độ cộng lại có thể lên đến 6 RPS. **Giới hạn mỗi job không đồng nghĩa với giới hạn toàn chiến dịch**. Có thể dùng hàng đợi chung, distributed rate limiter hoặc cấu hình các job chạy tuần tự khi chưa có công cụ điều tiết tập trung.

## 4. Điều tiết tốc độ, burst và timeout

### 4.1. Fixed pacing và token bucket

Hai cách phổ biến:

- **Fixed pacing:** dãn cách thời điểm bắt đầu request. Ví dụ mức 2 RPS có thể đặt khoảng cách tối thiểu 500 ms giữa hai lần phát request, nếu chỉ có một nguồn gửi.
- **Token bucket:** token được bổ sung theo tốc độ R; mỗi request lấy một token. Bucket capacity quyết định số request có thể tạo thành burst. Ví dụ R = 2 token/giây, capacity = 2 cho phép tối đa hai request dồn trong một thời điểm sau lúc đầy token. Điều này khác nhịp cố định 500 ms.

Không nên cấu hình burst cao với endpoint nhạy cảm. Đối với API có chi phí cao, khoảng cách phát request và concurrency thấp thường an toàn hơn tốc độ trung bình tương đương nhưng nhiều burst.

### 4.2. Semaphore cho số request đồng thời

Rate limiter quyết định **khi nào được gửi**; semaphore quyết định **có bao nhiêu request đang chạy**. Một lượt quét chỉ được phát request khi đồng thời đáp ứng cả hai điều kiện, đồng thời chưa vượt tổng số request và thời gian được duyệt.

~~~text
trước khi phát một request:
  nếu đã quá thời hạn hoặc hết ngân sách request: dừng
  nếu host/route nằm ngoài phạm vi: bỏ qua
  chờ token của bộ giới hạn tốc độ toàn chiến dịch
  chờ token của bộ giới hạn tốc độ theo host/route
  lấy một suất từ semaphore giới hạn đồng thời
  ghi tăng bộ đếm tổng request trước khi gửi
  phát request với timeout đã cấu hình
  lưu phản hồi, mã lỗi và độ trễ
  giải phóng suất semaphore trong mọi trường hợp
  nếu chạm điều kiện dừng an toàn: dừng chiến dịch
~~~

Đây là **pseudocode**, không phải cấu hình trực tiếp của ZAP. Công cụ hoặc lớp điều phối CI/CD cần thực thi cơ chế tương ứng. Nếu dùng nhiều worker phân tán, bộ đếm request và limiter phải được đồng bộ, tránh vượt ngưỡng do mỗi worker giữ một bộ đếm riêng.

### 4.3. Timeout và retry

Mỗi request nên có **timeout kết nối** và **timeout nhận phản hồi** phù hợp. Timeout phải đủ cho hành vi bình thường nhưng có giới hạn để job không treo mãi.

Khi gặp HTTP **429 Too Many Requests**, cần giảm tốc độ và tôn trọng header Retry-After nếu phản hồi cung cấp giá trị hợp lệ. Khi gặp **503 Service Unavailable**, timeout hoặc độ trễ tăng bất thường, không nên mặc định retry ngay lập tức.

Quy tắc retry an toàn:

- Thử lại có giới hạn, dùng backoff và jitter khi thực sự cần.
- Chỉ tự động retry với thao tác đủ điều kiện **idempotent**, hoặc khi có cơ chế bảo đảm không tạo hiệu ứng trùng lặp.
- Mọi request retry vẫn tính vào tổng ngân sách.
- Không dùng retry vô hạn hoặc tăng concurrency để “bù” cho server đang chậm.
- Nếu xuất hiện chuỗi 429/5xx hoặc dấu hiệu bất thường, giảm tốc hoặc dừng theo quy tắc an toàn đã duyệt.

Đặc biệt, retry POST tạo đơn hoặc gửi email có thể gây thao tác trùng nếu ứng dụng không hỗ trợ khóa idempotency. Với DAST, tốt nhất dùng dữ liệu và hành vi không tác động người dùng thật.

## 5. Đặt điều kiện giảm tốc và dừng quét

**Rate limit là biện pháp chủ động; điều kiện dừng là hàng rào bảo vệ khi tải thực tế vượt dự kiến.** Không chỉ xem thành công/thất bại của scanner. Phải quan sát cả ứng dụng và hạ tầng mục tiêu.

### Ví dụ bộ ngưỡng dành cho staging

Các ngưỡng sau là **minh họa do nhóm sở hữu môi trường cần điều chỉnh** sau khi đo baseline:

| Tín hiệu | Mức cảnh báo ví dụ | Hành động |
| --- | --- | --- |
| Tỷ lệ HTTP 5xx tăng so với nền | Cao hơn baseline 3 điểm phần trăm trong 60 giây | Giảm RPS và đánh giá; dừng nếu kéo dài |
| Độ trễ p95 | Vượt 2 lần baseline trong 60 giây | Giảm tốc, kiểm tra DB và các dependency |
| CPU ứng dụng hoặc database | Duy trì trên 85% trong 2 phút | Tạm ngừng hoặc dừng theo runbook |
| HTTP 429 liên tục | Xuất hiện nhiều lần sau khi đã giảm tốc | Tạm dừng, xem chính sách quota và Retry-After |
| Queue tăng không được xử lý kịp | Vượt ngưỡng vận hành do chủ hệ thống định nghĩa | Dừng tải quét gây ra công việc nền |
| Lỗi nghiệp vụ hoặc thay đổi dữ liệu bất thường | Phát hiện giao dịch thật, khóa tài khoản, xóa dữ liệu | **Dừng ngay** và chuyển quy trình xử lý sự cố phù hợp |
| Hết ngân sách N, T hoặc dung lượng | Chạm giới hạn đã phê duyệt | Kết thúc job, lưu trạng thái quét chưa hoàn tất |

Hệ thống theo dõi nên so sánh chỉ số với **baseline ngay trước quét**, có xét biến động theo thời gian. Một lần request chậm không nhất thiết chứng minh quá tải, nhưng điều kiện nghiêm trọng như mất dữ liệu hoặc truy cập ngoài phạm vi cần dừng ngay.

~~~mermaid
flowchart TD
    A["Kiểm tra phạm vi, quyền và ngân sách"] --> B["Đo baseline, bật giám sát"]
    B --> C["Bắt đầu quét ở tốc độ thấp"]
    C --> D["Quan sát RPS, concurrency, độ trễ, lỗi, CPU/RAM"]
    D --> E{"Vi phạm phạm vi, tác động dữ liệu hoặc sự cố nghiêm trọng?"}
    E -->|Có| F["Dừng ngay, lưu bằng chứng, thông báo chủ hệ thống"]
    E -->|Không| G{"Vượt ngưỡng tải hoặc nhiều 429/5xx?"}
    G -->|Có| H["Giảm tốc hoặc tạm dừng"]
    H --> I{"Tình trạng phục hồi và được phép tiếp tục?"}
    I -->|Không| F
    I -->|Có| D
    G -->|Không| J{"Đã hết thời gian hoặc ngân sách?"}
    J -->|Chưa| D
    J -->|Rồi| K["Dừng có kiểm soát và xuất báo cáo"]
~~~

Khi scanner dừng do chạm giới hạn hoặc vì sự cố, cần đánh dấu kết quả **không đủ độ phủ** nếu chưa hoàn thành phạm vi dự định. Không nên hiển thị “không có lỗ hổng” chỉ vì một lượt quét kết thúc sớm.

## 6. Quản lý ngân sách cho SAST trên runner CI/CD

SAST không tiêu thụ RPS đến ứng dụng, nhưng có thể ảnh hưởng thời gian phản hồi của pipeline và các job cùng chạy nếu vượt CPU, RAM hoặc I/O. Cấu hình cho SAST phải phù hợp với **khả năng runner**, kích thước mã nguồn và loại phân tích.

### 6.1. Giới hạn cấp runner

- Quy định số **vCPU** và **GiB RAM** cấp cho job; dùng quota container/runner nếu hệ thống hỗ trợ.
- Đặt giới hạn thời gian chạy cho job và giới hạn kích thước log/artifact.
- Tránh nhiều SAST job nặng tranh tài nguyên trong cùng một runner, đặc biệt khi chạy build và test đồng thời.
- Dành đủ dung lượng cho cơ sở dữ liệu CodeQL, cache, file tạm và báo cáo; theo dõi hiện tượng hết đĩa.
- Theo dõi tình trạng **OOM (out of memory)**, quá thời gian hoặc database chưa hoàn tất; phân biệt “scanner lỗi” với “không tìm thấy vấn đề”.

Một runner 4 vCPU không nhất thiết xử lý hiệu quả bốn job CodeQL đồng thời mà mỗi job dùng bốn luồng. Khi số luồng sử dụng vượt tài nguyên thực, có thể xảy ra tranh CPU, áp lực RAM và thời gian chạy tăng đáng kể.

### 6.2. Điều chỉnh Semgrep và CodeQL

| Công cụ | Điểm điều chỉnh | Kiểm tra cần có |
| --- | --- | --- |
| **Semgrep** | Số worker/job phân tích song song; phạm vi file và bộ quy tắc; timeout/bộ nhớ theo phiên bản | CPU/RAM đỉnh, thời gian quét, file hoặc rule bị bỏ qua do timeout |
| **CodeQL** | Số luồng phân tích, giới hạn RAM, dung lượng database, thời gian build/trích xuất | Database có tạo xong không, truy vấn có chạy hết không, SARIF có đầy đủ không |
| **CI runner** | Số job được phép đồng thời, CPU/RAM quota, timeout và artifact retention | Không có job khác bị nghẽn hoặc báo cáo bị cắt vì hết tài nguyên |

Ví dụ minh họa hai lệnh SAST có chủ đích giới hạn tài nguyên:

~~~bash
# Quét Semgrep với bộ quy tắc nội bộ đã có trong repository.
# Kiểm tra cú pháp tùy phiên bản CLI được sử dụng.
semgrep scan --config .semgrep/rules --jobs 2 src/

# Quét cơ sở dữ liệu CodeQL đã tạo với giới hạn luồng và RAM.
# Thay DB_PATH, QUERY_SUITE và đường dẫn kết quả bằng giá trị thật.
codeql database analyze DB_PATH QUERY_SUITE \
  --threads=2 --ram=4096 \
  --format=sarif-latest --output=codeql-results.sarif
~~~

Các tham số minh họa cần được đối chiếu với phiên bản Semgrep/CodeQL đang cài và cách tạo database của dự án. Dòng CodeQL chỉ thể hiện giai đoạn **analyze**; giai đoạn **database create** và build/trích xuất mã cũng cần ngân sách riêng.

Lưu ý: tăng số worker đôi khi tăng tiêu thụ RAM nhiều hơn mức tăng tốc độ. Hãy bắt đầu với hạn mức nhỏ, đo thời gian và tài nguyên thực tế, sau đó điều chỉnh có bằng chứng.

### 6.3. Tách lớp kiểm tra nhanh và đầy đủ

| Loại job | Tần suất phù hợp | Chiến lược ngân sách |
| --- | --- | --- |
| SAST trên pull request | Mỗi PR hoặc khi có thay đổi mã | Ưu tiên feedback nhanh; bộ quy tắc cần thiết, số worker có giới hạn, timeout rõ |
| SAST toàn repository | Sau merge hoặc theo lịch | Runner đủ RAM/đĩa, thời gian dài hơn, hạn chế trùng lịch với job nặng khác |
| Phân tích sâu bằng CodeQL | Theo chính sách dự án và độ lớn codebase | Dành slot riêng, đảm bảo database và truy vấn hoàn tất |
| DAST trên staging | Sau deploy/đúng khung kiểm thử | Hạn mức request, concurrency, thời lượng và giám sát ứng dụng |

Không vì tiết kiệm thời gian mà bỏ qua toàn bộ bộ quy tắc cần thiết hoặc tự động coi job hết thời gian là đã đạt yêu cầu bảo mật. Nếu job không hoàn tất, báo rõ phạm vi và phần kiểm tra còn thiếu.

## 7. Quản lý tải khi dùng OWASP ZAP

ZAP có nhiều hoạt động khác nhau: **spider/crawl** khám phá đường dẫn và tạo request; **active scan** gửi các phép thử chủ động; **passive scan** phân tích những HTTP message đã đi qua ZAP mà không tự tạo payload kiểm thử chủ động. Vì vậy, một quy trình gọi là “passive” vẫn có thể tạo tải nếu đồng thời chạy spider.

Khi tổ chức sử dụng ZAP, nên kiểm tra và cấu hình các yếu tố:

1. **Target và context:** chỉ những URL, phương thức, tài khoản và môi trường được phê duyệt. Không cho crawler tùy tiện đi theo redirect đến miền ngoài.
2. **Số luồng, kết nối hoặc request đồng thời:** giới hạn theo host và profile quét; kiểm tra các tùy chọn sẵn có trong phiên bản ZAP đang dùng.
3. **Thời gian chờ và tốc độ gửi:** định cấu hình delay/pacing hoặc dùng lớp proxy/điều phối được phê duyệt nếu cần giới hạn RPS chính xác.
4. **Thời gian tối đa cho spider/active scan và từng quy tắc:** để job không chạy vô hạn khi endpoint phản hồi chậm.
5. **Loại quy tắc:** giảm hoặc loại bỏ phép thử có tác động cao trên môi trường không cho phép; chỉ bật khi đã có phê duyệt phù hợp.
6. **Giám sát từ bên ngoài scanner:** dùng metrics ứng dụng, gateway và database làm tín hiệu để tạm dừng/dừng job khi quá tải.

**Không giả định số luồng chính là RPS.** Nếu ZAP hỗ trợ thiết lập một số luồng trên host, thao tác đó chỉ giới hạn concurrency của thành phần tương ứng; tốc độ thực tế còn phụ thuộc độ trễ và số thành phần khác cũng gửi request. Muốn bảo đảm ngưỡng RPS toàn hệ thống, cần đo request thực tế và có bộ điều tiết tại đúng điểm phát lưu lượng, nhất là khi nhiều job cùng chạy.

### Ví dụ manifest chính sách cho một đợt DAST

Đây là **schema minh họa cho đội ngũ vận hành**, không phải YAML mà ZAP/Semgrep/CodeQL tự động hiểu. CI/CD hoặc bộ điều phối cần chuyển những giá trị này thành tùy chọn và cơ chế giám sát thực tế.

~~~yaml
scan_plan:
  application: shop-api
  environment: isolated-staging
  approved_host: staging-api.example.internal
  owner: shop-platform
  approval_reference: SEC-DAST-042

  rate_limits:
    campaign_rps: 2
    per_host_rps: 2
    burst_requests: 2
    sensitive_route_rps: 0.1

  concurrency:
    campaign_max_in_flight: 2
    per_host_max_in_flight: 2
    parallel_active_scans: 1

  budgets:
    max_total_requests: 600
    max_duration_minutes: 15
    max_retry_per_safe_request: 1
    test_accounts: 2
    max_created_test_records: 20

  stop_policy:
    stop_at_budget: true
    stop_on_unapproved_target: true
    stop_on_real_transaction: true
    reduce_rate_on_repeated_429: true
    stop_on_sustained_error_or_latency_regression: true

  observability:
    metrics: [requests_per_second, in_flight_requests, http_429,
              http_5xx, latency_p95, cpu, memory, db_connections]
    on_call: staging-service-owner
~~~

Manifest này chưa mô tả mọi yếu tố của một cuộc quét an toàn, ví dụ cửa sổ thời gian, endpoint tạo dữ liệu và quyền nhà cung cấp. Cần dùng cùng tài liệu xác nhận phạm vi, tài khoản thử và runbook dừng quét của dự án.

## 8. Phân bổ ngân sách khi nhiều job cùng chạy

### Bài toán 1 — Hai DAST job cùng quét staging

Chủ sở hữu staging phê duyệt **tổng cộng 3 RPS**, trong khi hai pipeline độc lập đều dự kiến chạy ZAP ở 2 RPS. Nếu chạy đồng thời, chúng có thể phát 4 RPS, vượt mức phê duyệt.

Có ít nhất hai cách xử lý:

- **Chạy tuần tự** hai job bằng một nhóm khóa chung. Khi job A hoàn tất hoặc dừng, job B mới bắt đầu. Cách này đơn giản và dễ kiểm toán.
- **Chia sẻ bộ điều tiết toàn cục** giữ tổng tốc độ tối đa 3 RPS và giới hạn in-flight dùng chung; mỗi job có thể được cấp quota nhỏ hơn, nhưng phải tránh burst cộng dồn.

Chỉ giảm mỗi job về 1,5 RPS mà không kiểm soát burst vẫn có thể xuất hiện các đỉnh cao. Nếu không có limiter dùng chung, nên chọn chạy tuần tự hoặc sử dụng mức an toàn thấp và giám sát thật chặt.

### Bài toán 2 — Nhiều job SAST trên runner 4 vCPU

Một runner có 4 vCPU và 8 GiB RAM. Pipeline chạy đồng thời:

- CodeQL sử dụng hai luồng và yêu cầu giới hạn RAM 4 GiB.
- Semgrep sử dụng hai worker.
- Build/test ứng dụng cũng đang cần CPU và RAM.

Tổng tài nguyên có thể vượt khả năng của runner khi tính cả build, cache, tiến trình hệ thống và đỉnh tiêu thụ thực tế. Phương án hợp lý là tách runner, đặt các job phân tích nặng vào hàng đợi hoặc phân bổ thời gian chạy khác nhau. Không coi 8 GiB là RAM trống hoàn toàn và không suy ra số thread bằng số vCPU sẽ bảo đảm an toàn về bộ nhớ.

### Bài toán 3 — API phản hồi chậm bất thường

Scanner đặt R = 2 RPS, C = 2. Độ trễ endpoint tăng từ 300 ms lên 8 giây do database chậm. Dù không vượt C = 2, tốc độ xử lý thực tế giảm mạnh; request chờ lâu, timeout tăng và scanner có thể retry.

Việc tăng số kết nối để giữ đúng 2 RPS sẽ gây thêm tải cho hệ thống đang chậm. Cách xử lý đúng là **giữ C tối đa, giảm tốc hoặc tạm dừng**, ghi lại metric và điều tra. Không cố hoàn thành ngân sách request bằng mọi giá.

## 9. Thiết kế cổng kiểm soát trong CI/CD

Trong CI/CD, giới hạn tài nguyên chỉ hiệu quả khi được thực thi tự động và kết quả có thể đọc được.

~~~mermaid
flowchart LR
    PR["PR hoặc lịch chạy"] --> POLICY["Đọc chính sách phạm vi và ngân sách"]
    POLICY --> SLOT{"Có slot runner / staging?"}
    SLOT -->|Không| QUEUE["Đưa vào hàng đợi"]
    QUEUE --> SLOT
    SLOT -->|Có| SCAN["Chạy scanner với quota"]
    SCAN --> MONITOR["Giám sát budget và health"]
    MONITOR --> DECISION{"Quá tải / vượt budget / hết giờ?"}
    DECISION -->|Có| STOP["Dừng, đánh dấu chưa hoàn tất nếu thiếu độ phủ"]
    DECISION -->|Không| FINISH["Xuất finding + coverage + metrics"]
    STOP --> REPORT["Báo chủ hệ thống, lưu lý do"]
    FINISH --> GATE["Đánh giá policy bảo mật"]
~~~

Một pipeline nên có:

1. **Preflight:** xác nhận tài sản và môi trường được phép, nguồn quét, cửa sổ thời gian, bộ quy tắc, tài khoản thử và các mức giới hạn.
2. **Concurrency control:** khóa tài nguyên cho từng staging/cluster/runner để các pipeline không vượt quota tổng.
3. **Scanner limits:** đặt số luồng, thời lượng, số request và timeout ở cấp công cụ hoặc bộ điều phối.
4. **Observability:** thu thập RPS, in-flight, độ trễ, 429/5xx, CPU/RAM, số request và lượng dữ liệu phát sinh.
5. **Stop conditions:** dừng khi hết ngân sách, vượt phạm vi, suy giảm sức khỏe hoặc tác động dữ liệu không được phép.
6. **Báo cáo trung thực:** phân biệt *completed*, *stopped by budget*, *environment unhealthy*, *scanner failed* và *findings detected*.

Một job DAST hoàn thành với 0 finding nhưng chỉ bao phủ 15% endpoint quan trọng cần được ghi đúng là **độ phủ thấp**. Một job SAST bị OOM cũng cần được ghi là **scan incomplete**, không được diễn giải là “pass”.

### Các chỉ số nên lưu cùng báo cáo

| Chỉ số | Giá trị giúp trả lời |
| --- | --- |
| Tổng request thực tế và theo host/route | Scanner đã dùng bao nhiêu ngân sách? |
| RPS đỉnh và trung bình | Có vượt ngưỡng tốc độ hoặc burst không? |
| In-flight đỉnh | Có vượt ngưỡng đồng thời không? |
| Tổng retry, 429, 5xx và timeout | Hệ thống có bắt đầu từ chối hoặc xử lý chậm không? |
| p95 latency trước/trong/sau quét | Quét có tác động hiệu năng không? |
| CPU/RAM/đĩa của runner và dịch vụ | Có tranh chấp tài nguyên hoặc OOM không? |
| Thời lượng và lý do kết thúc | Job hoàn tất, hết ngân sách hay bị dừng? |
| Số URL/file thực sự được phân tích | Độ phủ so với phạm vi dự định là bao nhiêu? |

Phần lớn chỉ số của môi trường đích phải được thu từ hệ thống giám sát độc lập; scanner không nhất thiết đo được CPU database hoặc queue nội bộ. Log và báo cáo cần hạn chế tiết lộ cookie, token và dữ liệu cá nhân.

## 10. Hướng dẫn đặt ngân sách theo từng giai đoạn

Có thể áp dụng cách tăng dần sau khi quyền kiểm thử và phạm vi đã được xác nhận:

**Giai đoạn A — Quét thử nhỏ:** dùng ít endpoint không làm thay đổi dữ liệu, một tài khoản thử, RPS và concurrency thấp. Đo lưu lượng thực tế, tình trạng dịch vụ, request timeout và các hiệu ứng không mong muốn.

**Giai đoạn B — Quét theo kế hoạch:** mở rộng độ phủ trong phạm vi và ngân sách được duyệt; tăng rất ít mỗi lần, quan sát một khoảng đủ dài để thấy job nền và tác động đến database. Không tăng chỉ vì CPU đang thấp ở một thời điểm.

**Giai đoạn C — Quét chuyên sâu có kiểm soát:** chỉ thực hiện khi đã có sự đồng ý của chủ sở hữu, đủ tài nguyên và giám sát; áp dụng chính sách riêng cho endpoint đắt hoặc dễ gây tác động.

**Giai đoạn D — Đánh giá lại:** đối chiếu số request, thời gian, sức khỏe hệ thống, độ phủ và finding. Khi thêm endpoint, thay đổi kiến trúc, đổi nhà cung cấp hay tăng số job, phải đánh giá lại ngân sách.

Quy trình tăng dần không có nghĩa được phép tự động tăng tốc vô hạn. **Các mức tối đa vẫn là giới hạn cứng** và chỉ thay đổi qua phê duyệt chính sách.

## 11. Bài tập thực hành có lời giải

Giả sử nhóm có staging cho hệ thống đặt hàng. Chủ sở hữu cho phép một lượt ZAP active scan trong **10 phút**, tối đa **1 RPS**, **2 request đồng thời**, **300 request tổng**, và tối đa **một job active scan**. Ngoài ra, runner SAST có 4 vCPU, 8 GiB RAM; quy trình PR cần phản hồi nhanh, còn CodeQL phân tích sâu được chạy theo lịch.

**Câu hỏi 1:** Tính tổng request tối đa nếu scanner cố giữ 1 RPS liên tục trong 10 phút. Hạn mức nào thực sự giới hạn?

**Đáp án:** Theo rate và thời gian: 1 × 600 = 600 request. Tuy nhiên, ngân sách tổng là 300 request nên scanner phải dừng khi đếm đủ **300 request**, dù chưa hết 10 phút. Nếu quota hoặc tín hiệu sức khỏe bị chạm trước, dừng sớm hơn.

**Câu hỏi 2:** Vì sao chỉ đặt hai request đồng thời vẫn chưa đủ để bảo đảm tối đa 1 RPS?

**Đáp án:** Với API phản hồi trong 100 ms, hai request có thể hoàn thành rất nhanh và được thay thế liên tục, tạo tốc độ cao hơn 1 RPS. Phải có rate limiter độc lập để kiểm soát nhịp gửi.

**Câu hỏi 3:** Hai pipeline staging cùng khởi chạy active scan sẽ vi phạm giới hạn nào? Sửa thế nào?

**Đáp án:** Vi phạm giới hạn một active scan cùng lúc và có nguy cơ vượt RPS, concurrency và tổng request toàn đợt. Cần khóa chạy tuần tự hoặc bộ scheduler điều phối tập trung; mỗi job không tự quyết định quota độc lập.

**Câu hỏi 4:** CodeQL cần thêm RAM và hết hạn thời gian CI khi đang phân tích. Có được coi kết quả là “đạt” vì chưa tìm ra lỗ hổng không?

**Đáp án:** Không. Job chưa hoàn tất nên cần trạng thái **scan incomplete**, ghi nguyên nhân thiếu RAM/hết giờ và bố trí runner hoặc lịch chạy phù hợp. Không kết luận an toàn từ một phép phân tích dở dang.

**Câu hỏi 5:** ZAP phát hiện nhiều HTTP 429 sau khi đăng nhập thử. Có nên tăng worker để hoàn thành nhanh?

**Đáp án:** Không. Cần giảm tốc, xem Retry-After, hạn chế hoặc dừng retry, kiểm tra quota theo tài khoản/endpoint và xác nhận không có khóa tài khoản. Tăng worker sẽ làm rủi ro cao hơn.

## 12. Checklist trước khi chạy quét

- [ ] Môi trường, target, tài khoản và loại kiểm thử đã được người có thẩm quyền phê duyệt.
- [ ] Có baseline lưu lượng, độ trễ, tỷ lệ lỗi và trạng thái tài nguyên trước quét.
- [ ] Có hạn mức RPS **toàn chiến dịch** và theo host/route; burst được kiểm soát.
- [ ] Có hạn mức concurrency, thời gian, tổng request, retry và tài nguyên nghiệp vụ.
- [ ] SAST có CPU/RAM/đĩa/timeout và số job đồng thời phù hợp với runner.
- [ ] DAST có profile, request timeout và chính sách không đụng dữ liệu thật.
- [ ] Có cơ chế dừng, người giám sát, ngưỡng cảnh báo và runbook xử lý sự cố.
- [ ] Nhiều scanner không thể cộng dồn vượt mức đã duyệt.
- [ ] Có cách lưu số liệu đã tiêu thụ và độ phủ thực tế cùng kết quả quét.
- [ ] Job bị dừng, lỗi hoặc thiếu độ phủ được báo rõ, không bị hiểu nhầm là đã quét đạt.

## Ghi nhớ

**Rate limit** kiểm soát nhịp phát yêu cầu; **concurrency limit** kiểm soát số tác vụ đang chạy; **resource budget** kiểm soát tổng chi phí mà phép quét có thể sử dụng. Cả ba cần phối hợp với phạm vi được phép, giám sát sức khỏe và điều kiện dừng rõ ràng. Với Semgrep và CodeQL, tập trung ngân sách CPU, RAM, đĩa và thời gian runner; với ZAP, tập trung request, concurrency, tác động tới ứng dụng và dữ liệu thử. Một kết quả bảo mật đáng tin cậy phải đi kèm bằng chứng rằng phép quét đã hoàn tất **trong giới hạn an toàn và độ phủ đã biết**.
