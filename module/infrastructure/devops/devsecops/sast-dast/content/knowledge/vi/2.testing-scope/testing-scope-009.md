# Khoanh vùng dịch vụ bên thứ ba, miền ngoài và tài nguyên không được quét

## Mục tiêu bài học

Một hệ thống hiện đại hiếm khi chỉ gồm mã nguồn và máy chủ do một nhóm tự quản lý. Ứng dụng có thể gọi cổng thanh toán, dịch vụ định danh, CDN, API đối tác, kho lưu trữ, nền tảng SaaS và nhiều miền do nhà cung cấp vận hành. Khi chạy **SAST** hoặc **DAST**, việc xác định đúng phạm vi quan trọng ngang với việc chọn công cụ: quét nhầm tài sản có thể vi phạm thỏa thuận, ảnh hưởng dịch vụ của bên khác hoặc làm lộ dữ liệu; bỏ sót tài sản thuộc quyền kiểm soát lại tạo ra điểm mù bảo mật.

Bài học này hướng dẫn cách khoanh vùng **dịch vụ bên thứ ba, miền ngoài và tài nguyên không được phép hoặc không phù hợp để quét**. Sau bài học, bạn có thể:

- Phân biệt tài sản thuộc quyền kiểm soát của tổ chức với dịch vụ chỉ được tích hợp hoặc thuê sử dụng.
- Xây dựng phạm vi bao gồm và loại trừ cụ thể cho SAST và DAST.
- Xác minh chủ sở hữu, quyền kiểm thử, môi trường, đường dẫn, tài khoản và giới hạn kỹ thuật trước khi chạy.
- Xử lý redirect, CNAME, CDN, API dùng chung, miền con và các phụ thuộc bên ngoài mà không mở rộng phạm vi một cách vô tình.
- Ghi nhận ngoại lệ, phê duyệt, bằng chứng và ngày hết hạn để phạm vi luôn có thể kiểm toán.

## 1. Vì sao phải xác định ranh giới trước khi quét?

SAST thường phân tích repository, workspace, gói mã hoặc cấu hình được đưa vào công cụ. DAST gửi yêu cầu đến một ứng dụng đang chạy. Hai kỹ thuật có ranh giới khác nhau:

- Với **SAST**, ranh giới thường là repository, nhánh/commit, thư mục, package, submodule, mã sinh tự động, thư viện vendored và loại tệp được phân tích. Việc một repository chứa URL của nhà cung cấp không có nghĩa tổ chức có quyền quét máy chủ ở URL đó.
- Với **DAST**, ranh giới là các đích mạng và hành vi được cho phép: scheme, hostname, cổng, đường dẫn, phương thức, môi trường, tài khoản, nguồn phát sinh lưu lượng và loại kiểm thử. Một trang có thể chuyển hướng sang miền khác; công cụ không được tự động đi theo redirect ra ngoài phạm vi đã duyệt.

Một miền xuất hiện trong cấu hình DNS, mã frontend, file cấu hình hoặc danh sách tích hợp chỉ cho biết có mối liên hệ kỹ thuật. Nó **không chứng minh quyền sở hữu hoặc quyền kiểm thử**. Tương tự, quyền quản trị một tài khoản SaaS không đồng nghĩa với quyền thực hiện kiểm thử xâm nhập trên hạ tầng dùng chung của nhà cung cấp.

### Rủi ro khi phạm vi không rõ

1. **Tác động tới bên thứ ba:** phép thử tải cao, fuzzing hoặc gửi dữ liệu bất thường có thể làm gián đoạn API đối tác hoặc hệ thống đa khách hàng.
2. **Vi phạm điều khoản và cam kết:** nhà cung cấp có thể giới hạn hoạt động kiểm thử, yêu cầu đăng ký trước, thời gian kiểm thử hoặc văn bản cho phép.
3. **Rò rỉ dữ liệu:** báo cáo có thể chứa token, cookie, thông tin khách hàng, URL nội bộ, payload hoặc dữ liệu phản hồi thuộc một tenant khác.
4. **Kết quả sai lệch:** WAF, CDN, reverse proxy, sandbox và dịch vụ giả lập có thể phản hồi khác ứng dụng thật; scanner có thể gán nhầm phát hiện cho hệ thống sở hữu.
5. **Điểm mù kiểm thử:** loại trừ quá rộng khiến các endpoint do chính tổ chức kiểm soát bị bỏ sót, đặc biệt khi chúng được triển khai qua nền tảng hoặc tên miền dùng chung.

Nguyên tắc cốt lõi là: **chỉ quét tài sản có chủ sở hữu xác định, quyền kiểm thử rõ ràng và phạm vi kỹ thuật được ghi cụ thể**. Khi chưa xác minh được, giữ tài sản ở trạng thái chờ làm rõ và tìm cách kiểm thử an toàn thay thế.

## 2. Phân loại tài sản theo quyền kiểm soát và quyền kiểm thử

Không nên phân loại chỉ theo việc tên miền có thuộc công ty hay không. Cần xem đồng thời quyền sở hữu, quyền quản trị, quyền vận hành, hợp đồng và phạm vi cho phép.

| Nhóm tài sản | Ví dụ | Cách xử lý mặc định |
| --- | --- | --- |
| Tài sản do tổ chức sở hữu và vận hành | Repository ứng dụng, API nội bộ, staging do nhóm quản lý | Có thể đưa vào phạm vi sau khi chủ sở hữu xác nhận và ghi rõ môi trường |
| Tài sản thuê hạ tầng nhưng tổ chức quản lý workload | VM, container, cluster hoặc bucket trong tài khoản cloud của tổ chức | Chỉ quét tài nguyên cụ thể được phê duyệt; kiểm tra chính sách cloud và ranh giới dùng chung |
| Dịch vụ SaaS/managed service của bên thứ ba | Cổng thanh toán, CRM, IdP, email, analytics | Mặc định không chạy DAST chủ động lên hạ tầng nhà cung cấp; dùng tài liệu assurance, API test sandbox hoặc thỏa thuận kiểm thử |
| API/miền do đối tác sở hữu | API vận chuyển, webhook của đối tác, miền xác thực bên ngoài | Loại khỏi target DAST trừ khi có văn bản cho phép đúng hostname, hành vi và thời gian |
| Tài nguyên dùng chung hoặc không rõ chủ sở hữu | CDN đa tenant, IP cloud dùng chung, hostname không xác định | Không quét cho đến khi xác minh được chủ sở hữu và quyền |
| Tài nguyên không còn hoạt động hoặc đã chuyển giao | Miền cũ, endpoint ngừng sử dụng, môi trường của đơn vị tiền nhiệm | Xác minh trạng thái, quyền và nguy cơ tái sử dụng trước khi đưa vào hoặc loại trừ |

**Quyền truy cập không đồng nghĩa với quyền kiểm thử.** Có thể được cấp API key để tích hợp dịch vụ nhưng không được phép gửi payload thử SQL injection đến endpoint của nhà cung cấp. Có thể quản lý DNS cho một miền nhưng một hostname lại trỏ tới hạ tầng do nhà cung cấp vận hành. Mỗi trường hợp cần căn cứ quyền cụ thể.

### Các câu hỏi cần trả lời cho từng tài sản

- Ai sở hữu tài sản và ai chịu trách nhiệm kỹ thuật?
- Ai vận hành hệ thống, và hạ tầng có được chia sẻ với khách hàng khác không?
- Tổ chức có quyền quét theo hợp đồng, chính sách nhà cung cấp hoặc văn bản phê duyệt nào?
- Tên miền, địa chỉ IP, cổng và đường dẫn nào được phép kiểm tra?
- Được phép thực hiện loại kiểm tra nào: thụ động, xác thực, kiểm tra chủ động, fuzzing hay kiểm thử tải?
- Môi trường và khung thời gian nào được phê duyệt? Có đầu mối liên hệ khi phát sinh sự cố không?
- Dữ liệu thử nghiệm nào được phép sử dụng và báo cáo được lưu ở đâu?

Nếu không thể trả lời những câu hỏi quyết định quyền kiểm thử, tài sản chưa sẵn sàng cho DAST.

## 3. Khoanh vùng cho SAST: repository và mã nguồn phụ thuộc

SAST không tạo lưu lượng đến miền ngoài chỉ vì quét mã, nhưng phạm vi mã nguồn vẫn cần được quản lý. Repository có thể chứa mã của đối tác, thư viện bên thứ ba, bản build sinh tự động, mã mẫu hoặc bản sao được vendor cung cấp.

### Thành phần thường nên được đưa vào

- Mã ứng dụng do tổ chức phát triển và duy trì.
- Cấu hình bảo mật, IaC và manifest triển khai thuộc phạm vi của dự án, nếu công cụ được cấu hình để phân tích các định dạng đó.
- Script build, pipeline và mã glue kết nối tới dịch vụ bên ngoài.
- Các adapter, wrapper, client và xử lý callback/webhook do nhóm phát triển viết.
- Tệp cấu hình định tuyến, xác thực, phân quyền và quản lý bí mật có liên quan.

### Thành phần cần xác định cách xử lý riêng

| Thành phần | Câu hỏi cần xem xét | Cách làm phù hợp |
| --- | --- | --- |
| Thư viện bên thứ ba trong package manager | Có phiên bản và nguồn gốc rõ không? | Quản lý bằng SCA/SBOM và cập nhật dependency; SAST vẫn phân tích cách ứng dụng gọi thư viện |
| Mã vendor được sao chép vào repository | Có được phép sửa/quét và ai chịu trách nhiệm cập nhật? | Đánh dấu rõ nguồn; áp dụng rule phù hợp, theo dõi phiên bản và cảnh báo bảo mật của nhà cung cấp |
| Generated code | Mã có thể tái sinh từ schema hay generator không? | Ưu tiên quét nguồn sinh ra và cấu hình generator; chỉ loại trừ phần sinh tự động khi có lý do, có thể tái lập |
| Test fixture, sample, mock | Có được đóng gói hoặc triển khai vào sản phẩm không? | Loại trừ có kiểm soát khỏi một số rule nếu không đi vào artifact; giữ kiểm tra để tránh mẫu nguy hiểm bị đưa vào runtime |
| Submodule hoặc repository lồng nhau | Có thuộc cùng tổ chức và cùng quyền truy cập không? | Ghi rõ repository, commit và chủ sở hữu; không tự mở rộng sang nguồn ngoài |
| Artifact build, file minified | Có mã nguồn gốc để phân tích không? | Ưu tiên source; nếu cần phân tích artifact, cấu hình riêng và tránh báo cáo trùng lặp không hữu ích |

Loại trừ thư mục không nên trở thành cách làm sạch báo cáo. Trước khi thêm vendor/, generated/, examples/ hoặc test/ vào danh sách bỏ qua, cần biết nội dung đó có thể được build, đóng gói hoặc chạy trong production hay không. Một đoạn mã bị đánh dấu “chỉ dùng test” vẫn có thể nguy hiểm nếu vô tình được đưa vào image phát hành.

### URL bên ngoài trong mã nguồn

Khi tìm thấy hostname của đối tác trong source:

1. Xác định đoạn mã dùng hostname cho mục đích gì: API call, OAuth/OIDC redirect, webhook, CDN, telemetry hay tải script.
2. Xác định adapter và logic xử lý dữ liệu do tổ chức sở hữu; đây là phần cần SAST kỹ lưỡng.
3. Kiểm tra cách xác thực, xác minh TLS, kiểm tra chữ ký webhook, validate redirect URI, timeout và xử lý lỗi.
4. Không chuyển hostname sang target DAST chỉ vì nó xuất hiện trong source.
5. Nếu cần đánh giá dịch vụ đối tác, dùng sandbox, tài liệu bảo mật, báo cáo assurance hoặc quy trình kiểm thử có thỏa thuận.

## 4. Khoanh vùng cho DAST: miền, host, endpoint và redirect

Phạm vi DAST phải đủ cụ thể để công cụ biết chính xác đích nào được phép nhận request. Chỉ nhập một tên miền gốc rồi bật crawl không giới hạn là không đủ an toàn cho ứng dụng có nhiều subdomain và tích hợp bên ngoài.

### Xác định phạm vi theo nhiều lớp

| Lớp | Thông tin cần ghi | Ví dụ |
| --- | --- | --- |
| Giao thức | Scheme được phép | https |
| Hostname | Tên đầy đủ hoặc wildcard đã duyệt | staging-api.example.internal |
| Cổng | Cổng được phép | 443 |
| Đường dẫn | Prefix hoặc endpoint nằm trong phạm vi | /api/v1/, /account/ |
| Phương thức | GET, POST, PUT... được phép | GET/POST trên dữ liệu thử |
| Môi trường | Dev, test, staging hay production | Staging cô lập |
| Danh tính | Tài khoản/role và tenant thử nghiệm | security-test-user, tenant riêng |
| Cường độ | Crawl, passive scan, active scan và giới hạn tốc độ | Crawl giới hạn; active scan theo profile đã duyệt |
| Thời gian | Cửa sổ thực hiện và đầu mối trực | Theo change window |
| Nguồn quét | Runner, IP egress hoặc agent được phép | CI runner có IP cố định |

Tên miền gốc, miền con, hostname và IP không thể thay thế cho nhau. example.com, api.example.com và một địa chỉ IP đang phục vụ CDN có thể có chủ sở hữu hoặc chính sách khác nhau. Wildcard như *.example.com có thể bao phủ hostname được thuê cho bên thứ ba; chỉ dùng wildcard khi tổ chức đã xác minh toàn bộ tập con và quyền kiểm thử.

### Redirect và điều hướng ra miền khác

Một endpoint đăng nhập có thể chuyển hướng người dùng tới nhà cung cấp định danh; trang thanh toán có thể chuyển sang cổng của đối tác; frontend có thể tải JavaScript từ CDN. Scanner có thể phát hiện URL này trong HTML hoặc theo redirect HTTP.

Quy tắc xử lý:

- Giới hạn redirect ở hostname đã duyệt; khi redirect ra ngoài, ghi nhận URL đích như một phụ thuộc và dừng crawl tại ranh giới.
- Không tự thêm hostname đích vào allowlist chỉ vì ứng dụng chuyển hướng tới đó.
- Xác minh redirect URI của OAuth/OIDC và callback có khớp danh sách cấu hình hợp lệ không.
- Kiểm tra phần ứng dụng do tổ chức sở hữu trước và sau redirect: tạo yêu cầu, truyền tham số, kiểm tra state/nonce, xử lý callback và lưu phiên.
- Nếu đối tác cung cấp sandbox riêng có văn bản cho phép, tạo phạm vi kiểm thử độc lập với hostname, tài khoản, dữ liệu và giới hạn riêng.

### DNS, CNAME, CDN và địa chỉ IP

Hostname có thể trỏ qua CNAME tới CDN, WAF, dịch vụ hosting hoặc nền tảng SaaS. DNS trả về IP không chứng minh tổ chức sở hữu IP đó. Một IP có thể phục vụ nhiều khách hàng, còn cùng hostname có thể thay đổi IP theo vùng hoặc thời điểm.

Trước khi quét:

1. Đối chiếu bản ghi DNS với inventory tài sản và hồ sơ nhà cung cấp.
2. Xác minh ai kiểm soát origin, CDN distribution, WAF và cấu hình routing.
3. Kiểm tra xem target có dùng chung IP/tenant với khách hàng khác hay không.
4. Ghi rõ hostname là đối tượng được phê duyệt; không mở rộng quét sang toàn bộ IP range hoặc các virtual host cùng địa chỉ.
5. Nếu CNAME trỏ tới dịch vụ bên thứ ba, dừng ở hostname đã được xác nhận quyền; yêu cầu nhà cung cấp phê duyệt trước khi kiểm thử sâu hơn.

Không dựa vào một lần tra cứu DNS hay kết quả DNS cache để kết luận quyền sở hữu. DNS là dữ liệu định tuyến, không phải giấy phép kiểm thử.

## 5. Tài nguyên nên loại khỏi DAST hoặc cần phê duyệt riêng

Một số tài nguyên cần được loại trừ mặc định vì có thể gây tác động hoặc vượt quyền. “Loại trừ” phải chỉ rõ phạm vi và lý do; tránh dùng một quy tắc rộng làm mất độ phủ của toàn ứng dụng.

| Tài nguyên/hành vi | Lý do cần giới hạn | Cách xử lý |
| --- | --- | --- |
| API, miền và IP do đối tác sở hữu | Không có quyền kiểm thử hoặc dùng chung hạ tầng | Exclude khỏi target; đánh giá qua sandbox/thỏa thuận riêng |
| Trang thanh toán và giao dịch thật | Có thể tạo đơn, thu tiền hoặc hoàn tiền | Dùng sandbox và dữ liệu giả; loại thao tác giao dịch thật |
| Chức năng gửi email/SMS/push | Có thể gửi tin thật hoặc phát sinh chi phí | Mock/sink nội bộ; giới hạn tài khoản nhận thử |
| Xóa tài khoản, xóa dữ liệu, hủy đơn | Hành động khó đảo ngược | Chặn trong DAST; kiểm thử bằng fixture hoặc môi trường riêng |
| Đăng xuất toàn hệ thống, đổi mật khẩu, khóa tài khoản | Có thể ảnh hưởng người dùng và tài khoản chia sẻ | Tài khoản thử riêng, giới hạn phiên và test case được duyệt |
| API quản trị hạ tầng hoặc control plane | Tác động rộng, quyền cao | Kiểm tra có kiểm soát, chủ sở hữu phê duyệt riêng |
| Endpoint health check/metrics/debug | Có thể gây tải, lộ dữ liệu vận hành hoặc chứa bí mật | Chỉ kiểm tra thụ động hoặc theo profile đã thống nhất |
| File upload, import/export và xử lý hàng đợi | Có thể lưu payload, kích hoạt xử lý nền hoặc chiếm tài nguyên | Giới hạn kích thước, dùng dữ liệu vô hại và dọn dẹp sau test |
| Hệ thống production có dữ liệu thật | Rủi ro sẵn sàng và tính toàn vẹn dữ liệu | Ưu tiên staging; nếu bắt buộc, cần phê duyệt và profile an toàn riêng |
| Miền con không rõ chủ sở hữu hoặc hostname cũ | Có thể đã chuyển giao hoặc bị bên khác chiếm quyền | Không quét đến khi xác minh quyền và trạng thái |

Loại trừ một đường dẫn khỏi active scan không nhất thiết có nghĩa bỏ qua mọi kiểm tra. Ví dụ, endpoint thanh toán thật không được gửi payload chủ động nhưng vẫn có thể được kiểm tra qua review mã SAST, cấu hình, kiểm tra quyền và sandbox. Mục tiêu là duy trì đánh giá rủi ro bằng phương pháp phù hợp.

## 6. Quy trình lập, duyệt và duy trì phạm vi

~~~mermaid
flowchart TD
    A["Lập inventory ứng dụng và phụ thuộc"] --> B["Gắn chủ sở hữu, môi trường và nhà cung cấp"]
    B --> C["Xác minh quyền kiểm thử và điều khoản"]
    C --> D{"Quyền và target đã rõ?"}
    D -->|Chưa| E["Để ngoài phạm vi, yêu cầu xác minh hoặc sandbox"]
    D -->|Rõ| F["Tạo allowlist và danh sách loại trừ"]
    F --> G["Đánh giá tác động, giới hạn và cửa sổ quét"]
    G --> H["Chủ sở hữu + Security + Ops phê duyệt"]
    H --> I["Cấu hình scanner và kiểm tra target"]
    I --> J["Chạy thử có kiểm soát"]
    J --> K{"Có vượt phạm vi hoặc tác động?"}
    K -->|Có| L["Dừng quét, bảo toàn log, thông báo đầu mối"]
    K -->|Không| M["Chạy theo kế hoạch và lưu kết quả"]
    M --> N["Rà soát thay đổi, hết hạn và cập nhật phạm vi"]
    N --> A
~~~

### Bước 1 — Lập inventory

Tập hợp hostname, endpoint, repository, môi trường, cloud account, API tích hợp và chủ sở hữu từ các nguồn được tổ chức quản lý. Ghi rõ nguồn dữ liệu và thời điểm cập nhật. Không tự suy ra tài sản từ một danh sách URL thu thập ngẫu nhiên rồi coi tất cả là mục tiêu hợp lệ.

### Bước 2 — Xác định quyền và điều kiện của nhà cung cấp

Đọc điều khoản dịch vụ, chính sách vulnerability disclosure/penetration testing, hợp đồng và hướng dẫn của nhà cung cấp. Nếu yêu cầu thông báo trước, đăng ký IP nguồn, thời gian hoặc ticket phê duyệt, hoàn tất trước khi chạy. Lưu bằng chứng phê duyệt ở nơi có kiểm soát truy cập.

### Bước 3 — Viết allowlist và exclusion

Allowlist mô tả chính xác target được phép; exclusion mô tả tài nguyên hoặc hành vi phải tránh. Mỗi mục loại trừ nên có:

- Tên tài sản/hostname/đường dẫn hoặc pattern đủ hẹp.
- Chủ sở hữu và lý do loại trừ.
- Nguồn xác nhận (hợp đồng, ticket, tài liệu nhà cung cấp hoặc phê duyệt nội bộ).
- Phương pháp đánh giá thay thế nếu rủi ro vẫn cần được kiểm tra.
- Người phê duyệt, ngày bắt đầu và ngày hết hạn rà soát.

### Bước 4 — Phê duyệt và kiểm tra cấu hình

Chủ sở hữu ứng dụng xác nhận tài sản; Security xác nhận mục tiêu, rule và mức kiểm thử; Ops xác nhận môi trường, nguồn quét, tài khoản, giới hạn và cơ chế dừng. Kiểm tra cấu hình bằng một lần crawl hoặc request giới hạn để xác nhận scanner chỉ tiếp cận đúng target.

### Bước 5 — Chạy và giám sát

Theo dõi redirect, hostname mới, mã phản hồi, lưu lượng, lỗi dịch vụ và dấu hiệu scanner chạm ngoài phạm vi. Có người trực hoặc đầu mối có thể dừng job. Nếu phát hiện target ngoài allowlist, dừng tại ranh giới và điều tra cách nó được đưa vào crawl.

### Bước 6 — Rà soát định kỳ và khi có thay đổi

Phạm vi cần được xem lại khi thêm miền, chuyển CDN, đổi nhà cung cấp, mở API mới, thay đổi tenant, di chuyển cloud, thay đổi hợp đồng hoặc chuyển quyền sở hữu. Đừng giữ exclusion vĩnh viễn chỉ vì một lần phê duyệt cũ. Mục đã hết hạn phải được rà soát, gia hạn có lý do hoặc gỡ bỏ.

## 7. Ví dụ manifest phạm vi kiểm thử

Một manifest giúp Dev, Security, Ops và CI/CD dùng cùng một định nghĩa. Cấu trúc dưới đây là **mẫu minh họa**, cần chuyển thành schema và cơ chế enforcement phù hợp với scanner thực tế của tổ chức.

~~~yaml
scope:
  id: checkout-staging-2026-01
  application: checkout
  environment: staging
  owner: checkout-platform
  approval:
    ticket: SEC-APPROVAL-142
    approved_by: application-owner-and-security
    valid_until: 2026-12-31

dast:
  allowed_targets:
    - scheme: https
      host: staging-checkout.example.internal
      ports: [443]
      paths:
        - /api/v1/
        - /account/
      methods: [GET, POST]
      test_identity: checkout-security-test
      profile: staging-safe-active
  excluded_targets:
    - target: pay.partner.example
      reason: third-party payment provider
      alternative: provider-sandbox-and-assurance-report
      approval_reference: vendor-policy-review
    - target: /api/v1/orders/real-payment
      reason: creates real financial transactions
      alternative: isolated-payment-sandbox
    - target: /admin/production/
      reason: production administration outside this test
  limits:
    max_requests_per_second: 2
    follow_redirects_outside_allowlist: false
    stop_on_unexpected_host: true
    use_synthetic_data_only: true

sast:
  repositories:
    - name: checkout-api
      ref: release-candidate
      commit: approved-commit
  include:
    - src/
    - config/
    - infrastructure/
  review_separately:
    - vendor/
    - generated/
  exclusions:
    - path: test/fixtures/large-synthetic-data/
      reason: generated test data; no executable application code
      expires: 2026-12-31
~~~

Các giá trị như hostname, ticket, commit và thời hạn ở trên chỉ minh họa. Không sao chép nguyên mẫu vào pipeline thật nếu chưa thay bằng tài sản và phê duyệt thực tế.

Một manifest chỉ có tác dụng khi scanner hoặc lớp điều phối **thực sự thực thi** nó. Tùy công cụ, có thể cấu hình target URL, context, include/exclude, authentication, crawl depth, policy và rate limit. Không giả định một file YAML bất kỳ sẽ tự động được Semgrep, CodeQL hay ZAP hiểu. Cần kiểm tra cấu hình cuối cùng và log target mà job đã truy cập.

## 8. Áp dụng ranh giới trong CI/CD và công cụ

### Semgrep và CodeQL

- Chạy trên repository, commit và đường dẫn đã xác định. Gắn kết quả với commit để biết cảnh báo thuộc phiên bản nào.
- Quản lý submodule, monorepo và repository ngoài như các nguồn riêng có chủ sở hữu. Chỉ checkout/quét khi có quyền truy cập và mục tiêu rõ.
- Dùng ignore/exclude hẹp, có lý do và review; tránh bỏ qua cả thư mục ứng dụng chỉ vì có một số file generated hoặc vendor.
- Theo dõi dependency bên thứ ba bằng quy trình SCA/SBOM phù hợp. SAST giúp đánh giá cách mã ứng dụng sử dụng dependency; nó không thay thế việc kiểm tra tình trạng phiên bản và advisory.
- Không đưa secret thật vào fixture, ví dụ hoặc artifact quét. Giới hạn quyền đọc báo cáo và log.

### OWASP ZAP

- Chỉ cấu hình context gồm hostname và URL đã được phê duyệt; giới hạn include/exclude regex cẩn thận để không match nhầm host khác.
- Kiểm tra chính sách xử lý redirect và URL ngoài context. Xác nhận hành vi thực tế bằng log hoặc báo cáo request, không chỉ dựa vào cấu hình hiển thị.
- Sử dụng tài khoản kiểm thử riêng, ít quyền nhất nhưng đủ bao phủ chức năng cần kiểm tra; tách tenant và dữ liệu thử khỏi người dùng thật.
- Chọn profile scan, giới hạn request và thời gian theo môi trường. Passive scan thường ít tác động hơn; active scan gửi payload nên phải có phê duyệt và kiểm soát riêng.
- Không coi việc spider không tìm thấy endpoint là bằng chứng endpoint không tồn tại. Bổ sung URL từ tài liệu API và kiểm tra độ phủ theo vai trò/luồng nghiệp vụ.

### Phân biệt lỗi phạm vi với lỗi scanner

| Tình huống | Diễn giải | Cách xử lý |
| --- | --- | --- |
| Job chạy thành công, target đúng, không có finding | Chưa phát hiện vấn đề trong phạm vi và độ phủ đã chạy | Ghi phạm vi/độ phủ; không kết luận toàn hệ thống an toàn |
| Job không truy cập được target do DNS, TLS hoặc quyền | Scan không hoàn thành hoặc độ phủ thiếu | Sửa cấu hình/quyền và chạy lại; không báo PASS bảo mật |
| Scanner đi theo redirect ra miền đối tác | Có nguy cơ vượt phạm vi | Dừng/giới hạn redirect, rà soát log và cấu hình context |
| Một hostname wildcard trỏ sang tenant khác | Phạm vi quá rộng hoặc ownership chưa rõ | Thu hẹp target, xác minh hostname và quyền |
| Endpoint bị exclude vì tạo dữ liệu thật | Active scan có giới hạn | Kiểm thử bằng sandbox/mock hoặc review mã và cấu hình |
| Báo cáo thiếu một phần repository do submodule không được checkout | Độ phủ SAST không đầy đủ | Ghi nhận phần chưa quét, cấp quyền đúng hoặc đánh giá riêng |

## 9. Xử lý khi phát hiện scanner chạm ngoài phạm vi

Nếu log cho thấy scanner đã gửi request đến hostname, IP hoặc chức năng không được duyệt:

1. **Dừng job hoặc ngăn request tiếp theo** theo cơ chế dừng đã chuẩn bị.
2. Ghi nhận thời gian, target, request metadata cần thiết, job ID, cấu hình scanner và người vận hành; bảo vệ log khỏi lộ cookie, token hoặc dữ liệu cá nhân.
3. Thông báo chủ sở hữu ứng dụng, Security, Ops và đầu mối nhà cung cấp nếu chính sách yêu cầu.
4. Đánh giá tác động: có làm thay đổi dữ liệu, tạo giao dịch, khóa tài khoản, gây tải hoặc truy cập dữ liệu tenant khác không?
5. Thực hiện biện pháp khôi phục/ứng cứu theo quy trình tổ chức và thỏa thuận nhà cung cấp; không tự tiếp tục thử để “xem có sao không”.
6. Sửa allowlist, redirect policy, authentication, crawler hoặc giới hạn request; kiểm tra lại bằng target an toàn trước lần chạy tiếp theo.
7. Lưu bài học và cập nhật manifest, runbook, kiểm tra cấu hình để ngăn lặp lại.

Nếu có dấu hiệu truy cập trái phép, lộ dữ liệu hoặc gián đoạn dịch vụ, chuyển sang quy trình ứng cứu sự cố. Báo cáo scanner không thay thế việc đánh giá và xử lý sự cố.

## 10. Checklist trước khi khởi chạy

**Quyền và chủ sở hữu**

- [ ] Có chủ sở hữu kỹ thuật cho từng repository, hostname và môi trường.
- [ ] Có bằng chứng quyền kiểm thử cho tài sản của tổ chức và phê duyệt riêng cho dịch vụ bên thứ ba nếu cần.
- [ ] Đã kiểm tra điều khoản nhà cung cấp, yêu cầu thông báo, cửa sổ kiểm thử và đầu mối liên hệ.
- [ ] Đã xác định các tài sản dùng chung, wildcard, CNAME, CDN và IP không thuộc quyền kiểm soát.

**Phạm vi kỹ thuật**

- [ ] SAST có repository, commit, submodule và include/exclude rõ ràng.
- [ ] DAST có scheme, hostname, cổng, path, method, môi trường, tài khoản và nguồn quét.
- [ ] Redirect ra miền ngoài bị giới hạn; hostname chưa xác minh không tự động được crawl.
- [ ] Tài nguyên tạo giao dịch, gửi thông báo, xóa dữ liệu hoặc tác động production được xử lý riêng.
- [ ] Rate limit, thời gian chạy, profile và cơ chế dừng đã được xác định.

**Dữ liệu và vận hành**

- [ ] Chỉ dùng tài khoản, tenant và dữ liệu thử phù hợp.
- [ ] Log và báo cáo được bảo vệ; bí mật và dữ liệu cá nhân được giảm thiểu/ẩn.
- [ ] Có người giám sát job và biết cách dừng khi vượt phạm vi.
- [ ] Có phương án đánh giá thay thế cho tài sản không được quét.
- [ ] Allowlist/exclusion có người phê duyệt, căn cứ và ngày rà soát.

## 11. Bài tập áp dụng

Một ứng dụng thương mại điện tử có các thành phần:

- shop.example.com: frontend do công ty quản lý, đặt trên CDN.
- api.shop.example.com: API do nhóm nội bộ vận hành trong cloud account của công ty.
- login.identity-vendor.com: trang đăng nhập của nhà cung cấp định danh.
- pay.partner-payments.com: cổng thanh toán đối tác.
- legacy.shop.example.com: hostname cũ, CNAME trỏ tới một nền tảng hosting chưa xác định chủ sở hữu.
- Repository shop-web chứa mã frontend, adapter OAuth, client thanh toán và thư mục vendor/.

Hãy lập phạm vi cho một đợt SAST và DAST trên staging. Một cách tiếp cận hợp lý:

| Thành phần | SAST | DAST |
| --- | --- | --- |
| shop-web và adapter OAuth | Quét mã nội bộ, chú ý kiểm tra state/nonce, redirect URI và xử lý callback | Kiểm tra frontend staging và callback thuộc công ty; không tự crawl sang miền IdP |
| api.shop.example.com | Quét repository API và cấu hình thuộc nhóm sở hữu | Đưa staging API vào allowlist sau khi xác nhận hostname, quyền, tài khoản và dữ liệu thử |
| login.identity-vendor.com | Không quét mã/hạ tầng nhà cung cấp nếu không có quyền; review tích hợp nội bộ | Loại khỏi target mặc định; dùng sandbox hoặc bằng chứng assurance của nhà cung cấp |
| pay.partner-payments.com | Quét client/adapter thanh toán do công ty viết | Loại khỏi target mặc định; chỉ kiểm thử sandbox đối tác khi có phê duyệt |
| legacy.shop.example.com | Không ảnh hưởng phạm vi mã hiện tại trừ khi còn source liên quan | Không quét cho đến khi xác minh quyền sở hữu và trạng thái DNS/CNAME |
| vendor/ | Phân loại nguồn gốc và trách nhiệm; dùng SCA cho dependency, SAST theo chính sách dự án | Không phải target DAST chỉ vì có trong repository |

Trước khi khởi chạy, nhóm cần xác nhận CDN và origin của frontend thuộc phạm vi được phép, staging không dùng dữ liệu giao dịch thật, redirect ra miền đối tác bị giới hạn và hostname legacy được giữ ngoài phạm vi cho đến khi xác minh xong. Nếu không thể kiểm thử dịch vụ định danh hoặc thanh toán, vẫn đánh giá được phần mã tích hợp và luồng callback do tổ chức sở hữu.

## Ghi nhớ

Phạm vi kiểm thử là một quyết định về **quyền, tài sản và giới hạn kỹ thuật**. SAST phải xác định rõ repository và thành phần mã được phân tích; DAST phải xác định rõ hostname, đường dẫn, môi trường, danh tính và hành vi được phép. Dịch vụ bên thứ ba, miền ngoài, tài nguyên dùng chung và chức năng có tác động phải được loại trừ hoặc phê duyệt riêng. Mọi ngoại lệ cần có lý do, bằng chứng, người chịu trách nhiệm và thời điểm rà soát. Chỉ khi scanner thực sự tuân thủ allowlist và exclusion đã duyệt, kết quả quét mới có thể được tin cậy.
