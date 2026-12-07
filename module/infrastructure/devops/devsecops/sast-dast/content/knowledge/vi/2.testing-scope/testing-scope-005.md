# Liên hệ CWE, OWASP Top 10 và OWASP ASVS với phạm vi kiểm thử

Trong DevSecOps, câu hỏi “đã quét SAST và DAST chưa?” chưa đủ để trả lời “đã kiểm thử những rủi ro nào?”. Một kết quả Semgrep, CodeQL hay OWASP ZAP chỉ có ý nghĩa khi biết **đối tượng được kiểm thử, yêu cầu bảo mật cần đáp ứng, kỹ thuật xác minh và phần chưa được bao phủ**.

Ba tài liệu thường dùng để lập kế hoạch có vai trò khác nhau:

- **CWE (Common Weakness Enumeration)** mô tả các *kiểu điểm yếu* cụ thể trong thiết kế hoặc triển khai phần mềm: chẳng hạn CWE-89 (SQL injection) hay CWE-639 (vượt qua phân quyền bằng khóa do người dùng kiểm soát).
- **OWASP Top 10** nhóm các *rủi ro bảo mật web có tính ưu tiên nhận thức*: chẳng hạn A05:2025 – Injection và A01:2025 – Broken Access Control.
- **OWASP ASVS (Application Security Verification Standard)** đưa ra các *yêu cầu kiểm chứng có thể đánh giá* cho ứng dụng web/API: chẳng hạn xác nhận truy vấn cơ sở dữ liệu được bảo vệ trước injection hoặc dữ liệu chỉ được truy cập bởi chủ thể có quyền.

Bài học thuộc chương **Phạm vi kiểm thử** của module `DEVSECOPS_SAST_DAST`. Mục tiêu là kết nối các khung trên thành **danh sách kiểm thử có phạm vi rõ ràng**: chọn điểm yếu cần tìm, ưu tiên rủi ro, xác định yêu cầu chấp nhận, phối hợp SAST–DAST–kiểm thử thủ công và theo dõi bằng chứng trong CI/CD.

## 1. Phân biệt ba cách nhìn

| Khung tham chiếu | Đơn vị chính | Trả lời câu hỏi | Cách dùng khi xác định phạm vi | Không nên diễn giải thành |
|---|---|---|---|---|
| **CWE** – MITRE | Điểm yếu có mã `CWE-nnn` và mô tả cơ chế | “Ứng dụng có thể mắc kiểu sai sót nào?” | Gắn nhãn phát hiện, lựa chọn rule và thiết kế test case theo nguyên nhân | Danh sách mọi lỗ hổng thực tế của một ứng dụng; mức nghiêm trọng mặc định |
| **OWASP Top 10:2025** | Nhóm rủi ro `A01:2025`…`A10:2025` | “Những nhóm rủi ro web nào cần được chú ý?” | Xác lập nhóm rủi ro ưu tiên và kiểm tra khoảng trống ở cấp chương trình | Checklist kiểm thử đầy đủ hoặc bằng chứng ứng dụng tuân thủ |
| **OWASP ASVS 5.0.0** | Yêu cầu kiểm chứng riêng lẻ có ID và level | “Kiểm soát cụ thể nào phải được chứng minh?” | Xác định tiêu chí đạt/không đạt, ai kiểm chứng, bằng chứng và mức áp dụng | Một công cụ quét tự động hoặc chứng nhận tự phát sinh sau khi quét |

Hãy nhớ quan hệ:

```mermaid
flowchart TD
  T["Tài sản, luồng nghiệp vụ và rủi ro"] --> O["OWASP Top 10:2025\nNhóm rủi ro cần chú ý"]
  O --> A["ASVS 5.0.0\nYêu cầu cần xác minh"]
  O --> C["CWE\nKiểu điểm yếu liên quan"]
  A --> S["Kịch bản kiểm thử + tiêu chí pass/fail"]
  C --> S
  S --> R["SAST / DAST / manual / SCA / cấu hình"]
  R --> E["Bằng chứng, phát hiện, khoảng trống"]
  E --> T
```

Mũi tên trong sơ đồ là **quy trình lập kế hoạch**, không hàm ý tồn tại phép ánh xạ một–một bắt buộc giữa CWE, Top 10 và ASVS. Một danh mục Top 10 có thể chứa nhiều CWE; một điểm yếu có thể liên quan nhiều yêu cầu ASVS; một yêu cầu ASVS có thể cần hơn một cách kiểm chứng.

### 1.1. CWE là “từ điển điểm yếu”, không phải CVE

- `CWE-89` diễn tả kiểu điểm yếu SQL injection: đầu vào không tin cậy có thể làm thay đổi cấu trúc câu truy vấn.
- `CWE-639` diễn tả lỗi phân quyền khi thay đổi một khóa/ID khiến người dùng truy cập được dữ liệu của người khác.
- **CVE** là mã định danh cho một lỗ hổng cụ thể đã được công bố trong một sản phẩm/phiên bản; **CWE** mô tả kiểu sai sót có thể xuất hiện trong nhiều sản phẩm.

Một cảnh báo SAST gắn `CWE-89` **chưa chứng minh** có khai thác SQL injection trong môi trường đang chạy. Nó là dấu hiệu để điều tra đường dữ liệu và điều kiện thực thi. Tương tự, DAST không phát hiện gì **chưa chứng minh** rằng điểm yếu tương ứng không tồn tại.

### 1.2. OWASP Top 10 giúp định hướng ưu tiên

**Phiên bản phải được ghi rõ.** Trong bài này dùng **OWASP Top 10:2025**, với mười nhóm:

| Mã | Nhóm rủi ro | Câu hỏi hướng phạm vi kiểm thử |
|---|---|---|
| A01:2025 | Broken Access Control | Có endpoint, đối tượng hoặc chức năng nào thiếu kiểm soát quyền theo vai trò/chủ sở hữu không? |
| A02:2025 | Security Misconfiguration | Có cấu hình, endpoint phụ, phản hồi HTTP hoặc lớp triển khai nào làm lộ rủi ro không? |
| A03:2025 | Software Supply Chain Failures | Nguồn, thành phần phụ thuộc, quá trình build và phát hành có được kiểm soát không? |
| A04:2025 | Cryptographic Failures | Dữ liệu nhạy cảm có được bảo vệ đúng khi truyền, lưu và quản lý khóa không? |
| A05:2025 | Injection | Đầu vào không tin cậy có đi vào SQL, command, template hay ngữ cảnh thực thi nguy hiểm không? |
| A06:2025 | Insecure Design | Luồng nghiệp vụ và kiến trúc có thiếu kiểm soát cần thiết ngay từ thiết kế không? |
| A07:2025 | Authentication Failures | Có thể vượt qua hoặc làm suy yếu các biện pháp xác thực không? |
| A08:2025 | Software or Data Integrity Failures | Hệ thống có kiểm tra tính toàn vẹn của phần mềm, dữ liệu và luồng cập nhật không? |
| A09:2025 | Security Logging and Alerting Failures | Sự kiện bảo mật quan trọng có được ghi nhận và cảnh báo để phản ứng không? |
| A10:2025 | Mishandling of Exceptional Conditions | Ngoại lệ, lỗi hoặc trạng thái không mong muốn có khiến ứng dụng lộ thông tin hay “fail open” không? |

Danh sách này là **khung nhận thức rủi ro web**, không thay thế đánh giá nguy cơ theo ngành, kiến trúc, dữ liệu cá nhân, nghiệp vụ hay loại ứng dụng. Ví dụ dịch vụ nhiều tenant cần kịch bản cách ly tenant dù không có một dòng “multi-tenant” riêng trong Top 10.

**Cẩn thận khi dùng tài liệu cũ:** A03:2021 là *Injection*, nhưng A03:2025 là *Software Supply Chain Failures*. Injection chuyển thành **A05:2025**; Security Misconfiguration chuyển từ A05:2021 sang **A02:2025**. SSRF trước đây là A10:2021, được đưa vào A01:2025 theo mô hình phân loại hiện tại. Khi import báo cáo cũ, phải giữ cả mã và năm thay vì so sánh chỉ “A03”.

### 1.3. ASVS biến rủi ro thành yêu cầu có thể kiểm chứng

ASVS 5.0.0 (bản ổn định công bố ngày 30/05/2025) chia các yêu cầu kiểm chứng thành **Level 1, Level 2, Level 3** theo độ sâu/mức đảm bảo tăng dần. Chọn level dựa vào bối cảnh rủi ro, đặc điểm ứng dụng và mục tiêu tổ chức; không lấy số lượng rule của công cụ làm “ASVS level”.

ID của ASVS có dạng `<chương>.<mục>.<yêu cầu>`. Khi ghi vào tài liệu/issue, nên kèm phiên bản, ví dụ:

- `v5.0.0-1.2.4`: xác minh truy vấn và thao tác với cơ sở dữ liệu được bảo vệ trước SQL injection/các dạng database injection, thông qua truy vấn tham số hóa, ORM hoặc cơ chế phù hợp.
- `v5.0.0-8.2.2`: xác minh chỉ chủ thể có quyền mới truy cập được từng đối tượng dữ liệu cụ thể, nhằm ngăn IDOR/BOLA.
- `v5.0.0-3.3.1`: xác minh cookie có thuộc tính `Secure` và áp dụng quy tắc tiền tố tên cookie mà yêu cầu này chỉ định.
- `v5.0.0-15.2.1`: xác minh các thành phần phần mềm không vượt quá thời hạn cập nhật/khắc phục đã được quy định.

**Chỉ kiểm tra một phần yêu cầu không đủ để đánh dấu cả yêu cầu là đạt.** Ví dụ một cookie có `Secure` nhưng tên cookie không đáp ứng phần còn lại của `v5.0.0-3.3.1` thì chưa thể tự động kết luận PASS cho toàn yêu cầu.

Mã ID thay đổi giữa **ASVS 4.0.3** và **5.0.0**; khi nâng phiên bản phải đối chiếu bảng mapping do OWASP cung cấp, không tự ghép các số mục giống nhau.

## 2. Ánh xạ từ rủi ro đến mục tiêu kiểm thử

Thay vì lấy tất cả danh mục để quét đồng loạt, bắt đầu từ **tài sản và luồng có giá trị**, rồi lập đường nối từ điểm yếu đến yêu cầu xác minh. Bảng sau là **ánh xạ thực hành minh họa**, không phải ánh xạ chính thức hoặc đầy đủ giữa ba bộ tiêu chuẩn:

| Kịch bản rủi ro trong phạm vi | CWE phù hợp | Nhóm Top 10:2025 | Yêu cầu ASVS 5.0.0 để định nghĩa tiêu chí | Phương pháp kiểm chứng |
|---|---|---|---|---|
| API ghép `userId` trực tiếp vào SQL | `CWE-89` | **A05 Injection** | `v5.0.0-1.2.4` – ngăn database injection | SAST dataflow (Semgrep/CodeQL), code review; DAST/test trên staging nếu an toàn |
| Người A đổi `orderId` để đọc đơn người B | `CWE-639` | **A01 Broken Access Control** | `v5.0.0-8.2.2` – quyền ở cấp đối tượng dữ liệu | DAST/manual bằng hai người dùng có dữ liệu khác nhau; review kiểm tra phân quyền |
| Cookie phiên gửi qua HTTPS thiếu `Secure` hoặc không đáp ứng quy tắc tên cần thiết | `CWE-614` với trường hợp thiếu `Secure` | Liên quan **A02 Security Misconfiguration** hoặc nhóm phụ thuộc ngữ cảnh | `v5.0.0-3.3.1` – thuộc tính và cách đặt tên cookie | DAST thụ động, kiểm tra header trên từng luồng phát cookie, review config |
| Thư viện phụ thuộc vượt SLA vá lỗi đã xác định | CWE tùy lỗ hổng cụ thể; **không gán một CWE cố định** | **A03 Software Supply Chain Failures** | `v5.0.0-15.2.1` – thành phần đáp ứng thời hạn cập nhật | SCA/SBOM, rà soát phiên bản, nguồn phát hành và quy trình vá |
| Endpoint nhạy cảm không xác minh quyền ở server | `CWE-862` – Missing Authorization | **A01 Broken Access Control** | `v5.0.0-8.2.1` – quyền truy cập ở cấp chức năng | DAST theo vai trò, unit/integration test về quyền, review code |
| API chấp nhận OS command từ đầu vào client | `CWE-78` | **A05 Injection** | `v5.0.0-1.2.5` – phòng chống OS command injection | SAST dataflow, kiểm thử chức năng có kiểm soát trên môi trường riêng |

**Ba quy tắc đọc bảng:**

1. **CWE nói “sai kiểu gì”.** Chọn mã cụ thể nhất mà bằng chứng hỗ trợ; không tự gắn CWE-89 cho một lỗi SQL chung chỉ vì server trả HTTP 500.
2. **Top 10 nói “rủi ro thuộc nhóm nào”.** Nhóm chỉ dùng để định hướng và tổng hợp. Việc gán một phát hiện vào một nhóm có thể khác nhau theo ngữ cảnh; luôn ghi rõ phiên bản.
3. **ASVS nói “phải xác minh điều gì”.** Muốn báo PASS cần bằng chứng đủ cho toàn văn yêu cầu theo level được chọn, kể cả khi không có alert từ công cụ.

Các kỹ thuật **SCA**, **secret scanning**, phân tích cấu hình, threat modeling và kiểm thử thủ công có vai trò riêng. SAST/DAST rất hữu ích nhưng **không thể tự mình chứng minh toàn bộ ASVS hoặc Top 10**.

## 3. Xác định “phạm vi” trước khi lựa chọn rule và công cụ

Phạm vi kiểm thử là một **hợp đồng kỹ thuật có thể tái hiện**: chỉ rõ thành phần được phép kiểm tra, điều kiện, rủi ro, mức kiểm chứng và tiêu chí kết luận.

### 3.1. Xác định tài sản và ranh giới

Với ứng dụng đặt hàng có frontend, API, database và dịch vụ xác thực, tối thiểu cần ghi:

| Thành phần phạm vi | Nội dung cần ghi | Hậu quả khi bỏ sót |
|---|---|---|
| **Tài sản/mã** | Repository, nhánh/commit, service, ngôn ngữ, package, phần mã generated hoặc bỏ qua | SAST báo “không có lỗi” trên phạm vi quá hẹp |
| **Ứng dụng chạy** | Hostname staging, build ID, đường dẫn API, dịch vụ phía sau, cấu hình proxy/WAF | DAST không biết đang kiểm thử bản nào |
| **Điểm vào** | UI flow, API OpenAPI, upload, webhook, background jobs, callback | Không crawl tới chức năng nhạy cảm |
| **Danh tính và quyền** | Guest, user A, user B, admin, tenant A/B; tài khoản và dữ liệu giả | Không đánh giá được phân quyền ngang/dọc |
| **Dữ liệu và nghiệp vụ** | Đơn hàng, hồ sơ, tệp, khóa; mức nhạy cảm và tình huống phủ định | Chọn sai độ ưu tiên của ca kiểm thử |
| **Điều kiện vận hành** | Phạm vi được phép, tốc độ request, giờ chạy, cách reset dữ liệu, endpoint cấm thử | DAST chủ động có thể gây tải hoặc thay đổi dữ liệu ngoài dự tính |
| **Điều kiện loại trừ** | Hệ thống bên thứ ba, production, thao tác thanh toán thật, tài khoản thật, data không được can thiệp | Không rõ ranh giới ủy quyền và kết luận |
| **Tiêu chí dừng/đạt** | Yêu cầu ASVS, test case, evidence, ngưỡng lỗi, người xác nhận | Scan thành công bị nhầm thành kiểm thử hoàn tất |

Một API có 50 endpoint nhưng ZAP chỉ truy cập được `/login` vẫn là **phạm vi DAST chưa đủ**, dù công cụ chạy thành công và không báo vấn đề.

### 3.2. Gắn phạm vi với “đường tấn công” và “đường kiểm soát”

Xét nghiệp vụ “xem đơn hàng”:

- **Tài sản:** dữ liệu đơn hàng có thông tin khách hàng.
- **Điểm vào:** `GET /api/orders/{orderId}`.
- **Ranh giới tin cậy:** client cung cấp `orderId`, server xác minh danh tính và quyền sở hữu.
- **Rủi ro:** user A đọc dữ liệu của user B.
- **Điểm yếu giả định:** `CWE-639`.
- **Nhóm ưu tiên:** `A01:2025`.
- **Yêu cầu chấp nhận:** `v5.0.0-8.2.2`.
- **Bằng chứng:** request cùng endpoint bằng hai phiên đăng nhập, response và quyền thực tế của từng tài khoản; log/trace khi cần.

Nhờ vậy, “test phân quyền” trở thành một kịch bản có thể chạy lại, thay vì một checkbox không rõ phạm vi.

## 4. Từ danh mục rủi ro đến ma trận kiểm thử có thể theo dõi

Một ma trận thực hành có thể lưu ở issue, bảng theo dõi hoặc file quản lý test. Mỗi hàng gắn **một yêu cầu cụ thể** với **một phạm vi xác định** và phương thức xác minh:

| ID ca | Tài sản / đối tượng | Rủi ro và CWE | ASVS | Phương pháp | Tiêu chí đạt và bằng chứng cần lưu | Trạng thái |
|---|---|---|---|---|---|---|
| SC-01 | `POST /api/search`, query DB | A05:2025, CWE-89 | `v5.0.0-1.2.4` | SAST + review + DAST có kiểm soát | Đầu vào không đổi cấu trúc câu SQL; truy vấn tham số hóa; lưu file/dòng cùng request/response thử nghiệm | Chưa chạy |
| AC-01 | `GET /api/orders/{id}` | A01:2025, CWE-639 | `v5.0.0-8.2.2` | Manual/API DAST với user A/B | User A xem đơn A; user A không được xem/sửa đơn B; lưu trạng thái, phiên kiểm thử đã che token | Chưa chạy |
| AC-02 | `POST /api/admin/reports` | A01:2025, CWE-862 | `v5.0.0-8.2.1` | Integration/API test với user/admin | User không có quyền bị từ chối ở server; admin hợp lệ thành công | Chưa chạy |
| CFG-01 | Phản hồi cấp session cookie | A02:2025; CWE-614 nếu thiếu Secure | `v5.0.0-3.3.1` | DAST passive + review header | Tất cả đường phát cookie thuộc phạm vi đáp ứng đủ yêu cầu về Secure và tên cookie | Chưa chạy |
| SC-02 | Dependencies trong build | A03:2025; CWE tùy điểm yếu | `v5.0.0-15.2.1` | SCA + review bản vá | Không có component vượt SLA đã phê duyệt; lưu SBOM/scan và quyết định ngoại lệ | Chưa chạy |

Các trạng thái nên được định nghĩa rõ, ví dụ:

- `NOT_RUN`: chưa được thực hiện.
- `PASS`: đã kiểm tra và đủ bằng chứng đạt **toàn bộ** yêu cầu ở phạm vi này.
- `FAIL`: có vi phạm được xác minh.
- `INCONCLUSIVE`: kết quả chưa đủ để kết luận (không có quyền, lỗi mạng, dữ liệu test sai...).
- `N/A`: không áp dụng; ghi lý do, người phê duyệt và điều kiện để xem lại.

Một kết quả `N/A` hợp lệ khi tính năng/điều kiện mà yêu cầu nhắm tới **thực sự không tồn tại** trong đối tượng kiểm thử; không nên dùng `N/A` chỉ vì scanner chưa hỗ trợ hoặc nhóm chưa kịp chạy.

### 4.1. Chọn mức ASVS và bao phủ theo tính áp dụng

ASVS Level 1 thường là điểm khởi đầu để xây dựng nền tảng kiểm chứng; các ứng dụng có giao dịch giá trị lớn hoặc dữ liệu nhạy cảm có thể cần Level 2/3 tùy đánh giá rủi ro. Quyết định cuối cùng thuộc tiêu chí đảm bảo bảo mật của tổ chức và ứng dụng.

Một cách tính minh bạch:

```text
Applicable = tổng số yêu cầu ASVS được đánh giá là áp dụng
Verified   = số yêu cầu áp dụng đã đủ bằng chứng PASS hoặc FAIL
Coverage   = Verified / Applicable * 100%

Ví dụ:
40 yêu cầu áp dụng; PASS 26; FAIL 4; INCONCLUSIVE 5; NOT_RUN 5
Verified = 26 + 4 = 30  =>  Coverage = 30/40 = 75%
Pass rate trong số yêu cầu đã xác minh = 26/30 ≈ 86,7%
```

**Coverage không đồng nghĩa pass rate.** Ví dụ trên có **4 FAIL**, dù đã đạt coverage 75%. Khi báo cáo phải nêu level/phiên bản ASVS, số N/A và lý do loại trừ. Hãy tách riêng coverage bằng scanner khỏi coverage toàn bộ yêu cầu, vì một số yêu cầu cần review thiết kế và kiểm thử thủ công.

## 5. Chọn SAST, DAST và kỹ thuật bổ trợ cho từng phạm vi

| Mục tiêu kiểm chứng | SAST – Semgrep/CodeQL | DAST – ZAP / test trên runtime | Bổ trợ cần thiết |
|---|---|---|---|
| SQL/command injection | Phát hiện ghép chuỗi, source–sink và thiếu xử lý an toàn | Thử endpoint đang chạy trong môi trường cho phép, lưu request/response | Code review, unit test, kiểm tra truy vấn tham số hóa |
| Phân quyền cấp đối tượng | Có thể tìm luồng gọi thiếu bước kiểm tra quyền, tùy framework/rule | Dùng nhiều danh tính và dữ liệu khác chủ sở hữu để xác minh truy cập | Test nghiệp vụ tự viết; rà soát policy và phân quyền server |
| Header/cookie/config | Tìm cấu hình trong repo nếu rule hỗ trợ | Quan sát header/cookie ở ứng dụng và proxy thật | Review ingress, cấu hình deployment và môi trường |
| Phụ thuộc không được cập nhật | Rule SAST chung không thay cho inventory dependency | DAST thường không nhận diện đầy đủ thành phần | SCA, SBOM, xác minh phiên bản và chính sách vá |
| Quy trình phê duyệt nghiệp vụ nhiều bước | Có thể phát hiện một số bypass trực tiếp | Automated crawler khó suy luận quy tắc nghiệp vụ | Threat modeling, test thủ công và test tích hợp |
| Phát hiện hoạt động đáng ngờ | Có thể xem điểm phát log trong mã | Tạo sự kiện trong môi trường kiểm thử và kiểm tra kết quả | SIEM/log pipeline, cảnh báo, quy trình phản ứng sự cố |

**Nguyên tắc vận hành:** cách kiểm thử được chọn theo *loại bằng chứng cần có*; không chọn kỹ thuật chỉ vì đang sở hữu một công cụ quét.

### 5.1. Bằng chứng SAST cần gì?

Ví dụ Semgrep/CodeQL phát hiện SQL injection:

```text
Finding: Possible SQL injection
Rule/query: <ID + version>
CWE: CWE-89
Asset: order-api, commit abc1234
Location: src/order/search.js:42
Source: req.query.term
Flow: request -> string concatenation -> database query
Sink: db.query(...)
Review: Chưa thấy tham số hóa trong đường xử lý được phân tích
Disposition: Cần xác minh; chưa khẳng định khai thác thành công
```

Người kiểm tra phải xem framework, validation, sanitizer, điều kiện nhánh và khả năng tới được đường gọi. Nếu là false positive, ghi bằng chứng cụ thể trước khi thêm ngoại lệ cục bộ.

### 5.2. Bằng chứng DAST cần gì?

Với kiểm thử phân quyền:

```text
Build: staging-2026.12.07.1
Account A: test-user-a (owner of order 101)
Account B: test-user-b (owner of order 202)
Request A1: GET /api/orders/101 with session A -> 200 (được phép)
Request A2: GET /api/orders/202 with session A -> 403 (bị từ chối)
Request B1: GET /api/orders/202 with session B -> 200 (được phép)
Expectation: không lộ dữ liệu đơn 202 cho A
Evidence: request/response đã che Cookie, Authorization và dữ liệu cá nhân
Limit: chỉ xác minh endpoint và vai trò được ghi trong ca kiểm thử
```

Dữ liệu trên **chỉ mang tính minh họa**: trong hệ thống thật, mã trả về có thể là 404 thay vì 403 để không tiết lộ sự tồn tại của đối tượng. Tiêu chí trọng tâm là **không trả dữ liệu/hành động trái phép**, cùng với hành vi nhất quán theo chính sách. Một ZAP baseline scan ẩn danh không thay thế được kịch bản hai tài khoản này.

## 6. Hai ví dụ liên kết đầy đủ CWE → Top 10 → ASVS → CI/CD

### Ví dụ A: SQL injection tại API tìm kiếm

Ứng dụng nhận query từ request và tạo SQL bằng phép nối chuỗi:

```javascript
// Ví dụ lỗi, chỉ dùng để học trong môi trường cô lập.
app.get("/api/search", async (req, res) => {
  const sql = "SELECT * FROM products WHERE name = '" + req.query.q + "'";
  const rows = await db.query(sql);
  res.json(rows);
});
```

**Lập phạm vi:** repository chứa handler; endpoint `GET /api/search` trên staging; dữ liệu sản phẩm giả; không quét database thật. Nguy cơ được đặt thành `CWE-89`, nhóm `A05:2025 – Injection`, yêu cầu `v5.0.0-1.2.4`.

**SAST:** tạo hoặc chọn rule phát hiện ghép chuỗi đầu vào client vào sink thực thi SQL. Semgrep phù hợp kiểm tra rule nhanh ở PR; CodeQL phù hợp khi cần phân tích dataflow chuyên sâu cho ngôn ngữ/framework được hỗ trợ. Nếu một rule không phát hiện thì **chưa được phép đánh dấu PASS** cho ASVS.

**DAST:** deploy staging, giới hạn endpoint và dữ liệu; kiểm thử đầu vào hợp lệ/bất thường một cách có ủy quyền, quan sát request/response và log đã che thông tin nhạy cảm. Lỗi 500 riêng lẻ chỉ là dấu hiệu; không khẳng định thành công SQL injection khi thiếu bằng chứng cụ thể.

**Khắc phục:** tách dữ liệu khỏi câu lệnh SQL qua truy vấn tham số hóa. Ví dụ với driver hỗ trợ placeholder `?`:

```javascript
app.get("/api/search", async (req, res) => {
  const rows = await db.query(
    "SELECT * FROM products WHERE name = ?",
    [req.query.q]
  );
  res.json(rows);
});
```

Sau sửa, chạy lại SAST và test hồi quy/DAST trên **đúng commit và bản staging mới**. Lưu cả bằng chứng mã đã đổi và hành vi sau sửa; đánh giá yêu cầu ASVS theo đầy đủ phạm vi áp dụng.

### Ví dụ B: IDOR/BOLA khi lấy đơn hàng

Một API `GET /api/orders/{id}` chỉ kiểm tra user đã đăng nhập, rồi trả đơn theo `id` mà không kiểm tra quyền sở hữu.

**Phân loại:** `CWE-639` (đổi khóa/ID để truy cập bản ghi người khác) → `A01:2025 – Broken Access Control` → `v5.0.0-8.2.2` (phân quyền theo từng đối tượng dữ liệu).

**Thiết kế ca kiểm thử:** có ít nhất hai tài khoản và hai đơn hàng của hai chủ thể khác nhau, với các trường hợp: chủ sở hữu đọc đơn mình (positive), người khác đọc đơn (negative), người khác sửa/hủy đơn nếu API hỗ trợ (negative). Nếu dịch vụ nhiều tenant thì thêm trường hợp qua ranh giới tenant.

**Xác minh:** gửi request bằng phiên A/B hợp lệ và kiểm tra cả status, body, dữ liệu thay đổi ở server. Nếu một request trái phép trả 200 nhưng không lộ nội dung, vẫn phải xem chính sách và toàn bộ response; chỉ mã 200 không đủ để kết luận IDOR. Sau khi sửa điều kiện phân quyền ở server, viết test tích hợp làm regression gate.

**Cạm bẫy:** SAST có thể không hiểu policy động hoặc service authorization nằm ở tầng khác; DAST thiếu danh tính cũng khó phát hiện. Vì vậy không được suy ra “A01 đã được kiểm thử đầy đủ” chỉ từ một scan report.

## 7. Tích hợp phạm vi đã chọn vào CI/CD

Đặt kết quả ở từng điểm kiểm tra có ý nghĩa:

```mermaid
flowchart LR
    P["Pull request"] --> S["SAST Semgrep/CodeQL\nCode + rules + CWE"]
    S --> B["Build & deploy staging\nBuild ID + environment"]
    B --> D["DAST ZAP baseline\nHTTP evidence"]
    D --> M["Manual / API tests\nRoles + business logic"]
    M --> G["ASVS test matrix\nPASS / FAIL / Gap"]
    G --> R["Review / sửa / chạy lại"]
```

| Thời điểm | Hoạt động | Dữ liệu phải lưu | Phạm vi kiểm thử được xác định bằng |
|---|---|---|---|
| PR/commit | Semgrep, CodeQL, secure unit/integration tests | Commit, rule/query version, file/dòng, CWE, quyết định triage | Path mã và ngôn ngữ thực sự được quét |
| Sau deploy staging | ZAP baseline/thụ động, test chức năng bảo mật | URL, build ID, header và request/response đã ẩn bí mật, endpoint đã tới | Host/path/scope/context/auth được cấu hình |
| Theo lịch hoặc trước release | DAST chủ động có kiểm soát, API test theo vai trò | Tài khoản giả, dữ liệu, tốc độ, kết quả và các phát hiện đã xác minh | Endpoint, vai trò, hành động có quyền thử |
| Theo lịch build/dependency | SCA/SBOM, review nguồn và chính sách vá | Danh sách thành phần, phiên bản, mức độ phơi lộ, SLA | Artifact và cây phụ thuộc được phân tích |
| Gate/release review | Tổng hợp ASVS và nhóm Top 10 liên quan | Ma trận trạng thái, ngoại lệ có hạn, owner và bằng chứng | Yêu cầu áp dụng, mức ASVS, rủi ro chấp nhận |

Trên CI có thể xuất **SARIF** từ các công cụ hỗ trợ để hiển thị phát hiện theo mã, đồng thời lưu báo cáo JSON/HTML của ZAP. Mỗi finding nên có mã định danh ổn định và mối liên hệ đến CWE, nhóm Top 10 có phiên bản và requirement ASVS **chỉ khi mapping đã được kiểm chứng**. Một nhãn gán tự động không tự biến thành bằng chứng đáp ứng yêu cầu.

Để tránh gate gây nhiễu, các nhóm thường ưu tiên **phát hiện mới có mức độ rủi ro cao và đã triage**, kết hợp đường giải quyết ngoại lệ có lý do, owner và ngày xem lại. Không nên mặc định “không có alert” là gate bảo mật duy nhất.

Với ZAP active scan, chỉ quét các địa chỉ đã được phép, có cấu hình auth và ranh giới chính xác, giới hạn tốc độ/thời gian và phương án khôi phục dữ liệu. Production không mặc nhiên nằm trong phạm vi chỉ vì công cụ truy cập được.

## 8. Xử lý phát hiện, cảnh báo sai và khoảng trống phạm vi

Khi nhận một cảnh báo, đi theo chuỗi:

1. **Xác thực asset và phiên bản:** có thuộc commit/build/host đang được yêu cầu kiểm thử không?
2. **Đọc bằng chứng gốc:** SAST có đường dữ liệu và vị trí mã nào; DAST quan sát request/response gì?
3. **Gán CWE chính xác nhất:** nếu chưa rõ cơ chế, tạm để chưa xác định thay vì đoán theo tên rule.
4. **Gán Top 10 có năm:** dùng để tổng hợp rủi ro, không thay cho kết luận chuyên môn.
5. **Đối chiếu ASVS:** phát hiện này liên quan yêu cầu nào, toàn bộ yêu cầu đã được kiểm tra chưa?
6. **Triage:** `TRUE_POSITIVE`, `FALSE_POSITIVE`, `INCONCLUSIVE` hoặc chấp nhận rủi ro có căn cứ; gắn owner, bằng chứng và hướng sửa.
7. **Chạy lại đúng phạm vi:** xác nhận lỗi biến mất hoặc kiểm soát đáp ứng tiêu chí, đồng thời kiểm tra tác dụng phụ của sửa đổi.

**Ví dụ cảnh báo sai SAST:** một rule đánh dấu nối chuỗi gần truy vấn DB, nhưng truy vấn thực tế dùng API tham số hóa và biến bị gắn cờ không đi vào cú pháp SQL. Kết luận phải dựa trên luồng thực tế và khả năng hiểu framework của analyzer, không chỉ tên CWE.

**Ví dụ DAST thiếu ngữ cảnh:** crawler chỉ được login bằng user thường, không tới API admin, rồi báo không phát hiện lỗi phân quyền. Đây là **coverage gap**, không phải false positive và không phải PASS cho yêu cầu liên quan đến admin.

**Ví dụ chưa đủ bằng chứng:** gửi request bất thường và nhận HTTP 500. Không có bằng chứng dữ liệu bị lộ hoặc câu SQL bị thay đổi. Đánh dấu `INCONCLUSIVE` và bổ sung xác minh an toàn thay vì tuyên bố CWE-89.

Trong báo cáo, tách ít nhất ba trục:

| Trục | Câu hỏi | Ví dụ |
|---|---|---|
| **Coverage** | Đã kiểm tra những thành phần/yêu cầu nào? | 30/40 ASVS requirements áp dụng đã được xác minh |
| **Quality of evidence** | Bằng chứng có đủ đưa ra kết luận không? | Có hai phiên user và response đã đối chiếu; không chỉ crawler ẩn danh |
| **Residual risk** | Rủi ro nào vẫn còn/được chấp nhận? | 2 lỗi phân quyền đang xử lý, 1 ngoại lệ có hạn, 5 yêu cầu chưa kiểm chứng |

Báo cáo “Top 10:2025 coverage 10/10” chỉ có ý nghĩa nếu nêu **kịch bản, phạm vi và tiêu chí kiểm chứng cụ thể trong từng nhóm**; không thể xem đây là chứng nhận “an toàn theo OWASP Top 10”.

## 9. Bài tập áp dụng

**Bối cảnh:** dịch vụ thương mại điện tử có API đăng nhập, đơn hàng, quản trị và upload; dùng mã Java/Spring, reverse proxy và database. Đội có Semgrep hoặc CodeQL để phân tích mã, ZAP cho bản staging.

### Bài 1 – Tạo ba dòng ma trận

Tạo ma trận cho ba tình huống:

1. Tham số `q` từ API tìm kiếm được ghép vào câu SQL.
2. Người dùng A thay `orderId` và nhận dữ liệu của B.
3. Cookie phiên trên staging không có thuộc tính `Secure`.

Trong mỗi dòng phải có **asset, CWE (nếu phù hợp), Top 10:2025, ID ASVS 5.0.0, cách kiểm thử, bằng chứng PASS/FAIL, điều kiện loại trừ và chủ sở hữu kết quả**.

*Gợi ý đáp án:* dùng lần lượt `CWE-89 / A05:2025 / v5.0.0-1.2.4`, `CWE-639 / A01:2025 / v5.0.0-8.2.2` và `CWE-614 / A02:2025 (phân loại theo ngữ cảnh) / v5.0.0-3.3.1`. Ca cookie phải kiểm tra **toàn văn yêu cầu**, không chỉ `Secure`.

### Bài 2 – Đánh giá kết luận scanner

Cho kết quả: “Semgrep: 1 alert CWE-89; ZAP baseline: 0 alert SQL injection; job CI xanh”. Có được kết luận `v5.0.0-1.2.4 = PASS` không?

**Không.** Alert SAST cần triage; ZAP baseline chủ yếu quét thụ động nên không xác minh injection đầy đủ. Cần xác định commit, code path, cấu hình test, endpoint được bao phủ và phương thức xử lý truy vấn trước khi kết luận. Khi chưa đủ bằng chứng, trạng thái phải là `INCONCLUSIVE` hoặc `NOT_RUN` đối với phần chưa được kiểm tra.

### Bài 3 – Kiểm tra coverage

Một đội công bố: “Kiểm tra 10/10 nhóm Top 10 và ASVS level 2 đã đạt vì mọi job xanh”. Hãy yêu cầu các bằng chứng tối thiểu:

- Danh sách yêu cầu ASVS **5.0.0** áp dụng theo level được chọn, các mục N/A và giải trình.
- Ma trận asset/endpoint/vai trò/dữ liệu, kịch bản theo nhóm Top 10:2025 và bằng chứng thực tế.
- Kết quả review manual/test nghiệp vụ bên cạnh SAST/DAST, trạng thái FAIL/INCONCLUSIVE.
- Quyết định triage, ngoại lệ và xác minh lại sau sửa.

Khi thiếu các thành phần trên, có thể nói **các job đã chạy thành công**, nhưng không đủ cơ sở để tuyên bố ASVS level 2 đã được đáp ứng toàn bộ.

## 10. Checklist vận dụng trong dự án

- [ ] Ghi rõ **phiên bản** CWE, OWASP Top 10 và ASVS được dùng (đặc biệt Top 10:2025 và ASVS 5.0.0).
- [ ] Liệt kê tài sản, commit/build, môi trường, endpoint, vai trò, dữ liệu thử và hệ thống nằm ngoài phạm vi.
- [ ] Chọn yêu cầu ASVS áp dụng theo level/rủi ro; lập tiêu chí PASS/FAIL, N/A và người đánh giá.
- [ ] Gắn các nhóm Top 10 cần ưu tiên với **kịch bản thực tế** trên tài sản đó.
- [ ] Sử dụng CWE đủ cụ thể để mô tả nguyên nhân; không gắn mã khi bằng chứng chưa xác định được điểm yếu.
- [ ] Chọn SAST, DAST, review thủ công, SCA và kiểm thử nghiệp vụ theo **bằng chứng cần thu thập**.
- [ ] Kiểm tra coverage mã và endpoint/role; không lấy scan “0 alert” làm bằng chứng bao phủ.
- [ ] Lưu kết quả đã che bí mật, triage false positive và ghi rõ các ca chưa đủ dữ kiện.
- [ ] Đưa kiểm tra vào CI/CD với ngưỡng phát hành dựa trên mức rủi ro và trạng thái xác minh.
- [ ] Sau sửa, chạy lại đúng yêu cầu và môi trường, ghi bằng chứng trước/sau.

**Điểm cốt lõi:** CWE giúp đặt tên **kiểu điểm yếu**, OWASP Top 10 giúp tổ chức **ưu tiên nhóm rủi ro**, còn ASVS giúp định nghĩa **điều kiện phải kiểm chứng**. Phạm vi kiểm thử chất lượng là sự kết hợp giữa ba góc nhìn ấy với tài sản, danh tính, môi trường, phương pháp và bằng chứng thực tế. Quét SAST/DAST là một phần của hoạt động kiểm chứng, không phải toàn bộ phạm vi bảo đảm an toàn ứng dụng.

## Tài liệu tham khảo chính thức

- [MITRE CWE – Common Weakness Enumeration](https://cwe.mitre.org/) và [CWE-639 – Authorization Bypass Through User-Controlled Key](https://cwe.mitre.org/data/definitions/639.html).
- [OWASP Top 10:2025](https://top10.owasp.org/2025/) và [giới thiệu thay đổi từ phiên bản 2021](https://top10.owasp.org/2025/0x00_2025-Introduction/).
- [OWASP ASVS – bản ổn định 5.0.0](https://asvs.owasp.org/) và [mã yêu cầu ASVS chính thức](https://github.com/OWASP/ASVS).
- [Danh sách yêu cầu ASVS 5.0.0 có ID và level](https://github.com/OWASP/ASVS/blob/master/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.xml).
- [Bảng mapping ASVS 4.0.3 ↔ 5.0.0](https://github.com/OWASP/ASVS/tree/master/5.0/mappings).

Các ví dụ ánh xạ và ca kiểm thử trong bài nhằm minh họa cách thiết kế phạm vi; khi áp dụng thật phải đối chiếu phiên bản yêu cầu chính thức, kiến trúc hệ thống và chính sách kiểm thử được cho phép.
