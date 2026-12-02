# Source code classification: phân loại mã nguồn và kiểm soát dữ liệu nhạy cảm trong repository

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **source code classification** (phân loại mã nguồn) và phân biệt **độ nhạy của mã nguồn** với **dữ liệu nhạy cảm bị nhúng trong mã, cấu hình, tài liệu hoặc lịch sử thay đổi**.
2. Nhận diện tài sản mã nguồn ở repository, branch, commit, pull request, bản sao cục bộ, pipeline CI/CD, artifact, gói phát hành và nguồn gửi cho bên thứ ba.
3. Thiết lập tiêu chí phân loại mã nguồn theo **tài sản trí tuệ, tác động bảo mật, thông tin cá nhân, bí mật xác thực, mục đích sử dụng và phạm vi chia sẻ**.
4. Gắn nhãn, đặt quyền và thực thi chính sách đối với source code, file sinh tự động, test fixture, source map, log và bản sao mà không chỉ dựa vào tên thư mục hoặc phần mở rộng tệp.
5. Kết hợp phát hiện **secret**, dữ liệu cá nhân, cấu hình nhạy cảm và nguy cơ lộ mã với **data minimization, masking/redaction, retention, xóa, thu hồi quyền và kiểm soát xuất**.
6. Thiết kế quy trình kiểm tra, phê duyệt, kiểm thử và xử lý sự cố khi phát hiện mã nguồn hoặc dữ liệu đi kèm đã bị chia sẻ sai phạm vi.

> **Nguyên tắc:** Source code không chỉ là văn bản để biên dịch. Nó có thể chứa **bí mật hệ thống, logic nghiệp vụ, thiết kế an ninh, dữ liệu thử, dữ liệu cá nhân và tài sản trí tuệ**. Phân loại đúng phải gắn với **nội dung, bối cảnh, hậu quả khi lộ và đường lan truyền thực tế**, không chỉ dựa vào đuôi file.

Bài thuộc chương **Dữ liệu phi cấu trúc** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, tập trung vào kiểm kê, phân loại, gắn nhãn, xác định mục đích và giới hạn chia sẻ, masking, giới hạn thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong suốt vòng đời.

## 1. Source code classification là gì?

**Source code classification** là hoạt động xác định **loại dữ liệu, độ nhạy và yêu cầu bảo vệ đối với mã nguồn cùng các thành phần liên quan**, để tổ chức quyết định **ai có thể đọc, sửa, sao chép, xây dựng, phát hành và chia sẻ chúng**.

Có hai bài toán liên quan nhưng không đồng nhất.

### 1.1. Bài toán A — Phân loại bản thân mã nguồn như một tài sản

Ví dụ:

- Mã một thư viện nguồn mở đã được phê duyệt công bố có thể thuộc **PUBLIC**.
- Mã dịch vụ nghiệp vụ nội bộ có thuật toán định giá chưa công bố có thể thuộc **CONFIDENTIAL**.
- Logic quản trị khóa, chính sách truy cập hoặc mã mô tả hạ tầng trọng yếu có thể cần bảo vệ ở mức cao hơn, tùy tác động.
- Mã chứa thông tin có tính bí mật thương mại cần hạn chế chia sẻ, dù không chứa một dòng dữ liệu cá nhân.

Câu hỏi cần trả lời: **Nếu người không có quyền xem hoặc sửa mã này, hậu quả đối với tổ chức, người sử dụng và hệ thống là gì?**

### 1.2. Bài toán B — Phát hiện dữ liệu nhạy cảm nằm *trong* tài sản mã

Ví dụ:

- Khóa API vô tình được ghi cứng trong tệp cấu hình.
- Private key được commit lên Git.
- Ghi chú hỗ trợ có địa chỉ thật được sao chép vào test fixture.
- Log debug chứa JWT hoặc cookie xác thực được lưu dưới dạng artifact.
- File môi trường chứa endpoint riêng, tài khoản và secret.
- Tệp SQL seed hoặc JSON mẫu chứa dữ liệu khách hàng thật.

Câu hỏi cần trả lời: **Mã, tài liệu hoặc fixture này đang chứa những loại dữ liệu nào, có cần giữ chúng không và phải xử lý ra sao?**

**Quan trọng:** Việc gắn nhãn **HIGHLY_SENSITIVE** cho file chứa secret **không khiến việc lưu secret trong Git trở nên phù hợp**. Thường cần loại secret khỏi mã, chuyển sang giải pháp quản lý bí mật, thu hồi hoặc luân chuyển secret đã lộ và xử lý bản sao theo quy trình.

### 1.3. Vì sao mã nguồn nằm trong chương dữ liệu phi cấu trúc?

Source code có cú pháp và cấu trúc kỹ thuật rõ ràng, nên **không phải dữ liệu hoàn toàn phi cấu trúc theo nghĩa cú pháp**. Nhưng trong góc nhìn **data discovery, DLP và quản trị nội dung**, repository gồm nhiều loại tệp bán cấu trúc hoặc văn bản tự do: code, comment, README, JSON/YAML, SQL, notebook, ảnh, tài liệu và artifact.

Bộ kiểm kê dữ liệu không thể dựa vào một schema database thống nhất để biết mọi file chứa gì. Vì vậy phân loại mã nguồn cần **kết hợp metadata của repository, phân tích nội dung và ngữ cảnh nghiệp vụ**.

## 2. Những tài sản cần được đưa vào phạm vi

Không chỉ những tệp .java, .py hoặc .js mới là source code có giá trị bảo vệ.

| Nhóm tài sản | Ví dụ | Điều cần xem xét |
|---|---|---|
| **Mã ứng dụng** | Controller, service, repository, frontend | Tài sản trí tuệ, quyền truy cập, dữ liệu mẫu vô tình nhúng |
| **Cấu hình** | YAML, JSON, properties, dotenv mẫu | Secret, thông tin hạ tầng, mặc định cấu hình không an toàn |
| **Infrastructure as Code** | Terraform, manifest, pipeline config | Sơ đồ mạng, chính sách IAM, vị trí tài nguyên, tham chiếu bí mật |
| **Database/SQL** | Migration, seed, dump dùng cho test | Cấu trúc nhạy cảm, dữ liệu thật, giá trị định danh |
| **Tests và fixtures** | Unit test, snapshot test, CSV, mock JSON | Mã người dùng thật, token, nội dung riêng tư |
| **Notebook / script** | Notebook phân tích, script bảo trì | Query và dữ liệu đính kèm, output đã lưu trong notebook |
| **Tài liệu kỹ thuật** | README, ADR, Runbook, API examples | Endpoint nội bộ, sơ đồ luồng, hướng dẫn đặc quyền |
| **Lịch sử Git** | Commit, tag, branch, pull request | Secret đã xóa ở HEAD vẫn còn trong lịch sử |
| **CI/CD** | Build logs, workspace, cache, test report | Môi trường build, token, artifact có mã và dữ liệu |
| **Build artifact** | Source archive, debug symbol, source map | Có thể cho tái tạo mã và lộ thông tin build |
| **Bản sao** | Clone cục bộ, mirror, fork, backup | Có thể tồn tại ngoài repository chính |
| **Công cụ hỗ trợ** | Issue, chat, paste, AI coding assistant | Đoạn mã và context gửi sang dịch vụ khác |

Một tổ chức có thể có **hàng trăm repository**. Chỉ kiểm tra mặc định branch chính có thể bỏ sót nhiều nơi đã chứa thông tin nhạy cảm.

## 3. Phân biệt các nhãn cần quản lý

Nên tách nhiều loại metadata thay vì gộp vào một giá trị duy nhất.

| Thuộc tính | Câu hỏi | Ví dụ minh họa |
|---|---|---|
| **data_category** | Nội dung thuộc loại nào? | SOURCE_CODE, AUTHENTICATION_SECRET, PERSONAL_CONTACT |
| **classification** | Cần bảo vệ ở mức nào? | INTERNAL, CONFIDENTIAL, HIGHLY_SENSITIVE |
| **asset_owner** | Ai quyết định phạm vi sử dụng? | Payments Engineering Owner |
| **purpose** | Mã hoặc dữ liệu được dùng để làm gì? | APPLICATION_DEVELOPMENT, BUILD_RELEASE |
| **license / distribution status** | Có quyền phát hành hoặc tái phân phối không? | PROPRIETARY, APPROVED_OPEN_SOURCE |
| **security_findings** | Có secret, dữ liệu cá nhân hoặc cấu hình nguy hiểm? | SECRET_EXPOSURE, REAL_TEST_DATA |
| **allowed_recipients** | Ai được đọc hoặc nhận bản sao? | Nhóm phát triển, CI runner, đối tác đã duyệt |
| **retention_policy_id** | Mã và bản sao được giữ đến khi nào? | RET_DEV_ARTIFACT_V1 |
| **review_state** | Quyết định đã được xác minh chưa? | NEEDS_REVIEW, APPROVED |
| **provenance** | Nội dung đến từ đâu và đã biến đổi thế nào? | Repo, commit, artifact ID |

**License không thay thế phân loại bảo mật.** Một thư viện nguồn mở có giấy phép tái phân phối nhưng nhánh nội bộ chưa công bố vẫn có thể chứa dữ liệu độc quyền hoặc secret. Ngược lại, một repository đặt tên **private** không bảo đảm không chứa dữ liệu bị thu thập quá mức.

## 4. Thang phân loại mã nguồn theo rủi ro

Tổ chức có thể xây taxonomy riêng. Bảng sau là **ví dụ học thuật**, không phải chuẩn bắt buộc.

| Mức | Mô tả | Ví dụ | Yêu cầu bảo vệ điển hình |
|---|---|---|---|
| **PUBLIC** | Được phê duyệt chia sẻ công khai | Mã nguồn mở đã rà soát và phát hành | Kiểm tra license, secret, dữ liệu cá nhân, tính toàn vẹn |
| **INTERNAL** | Dùng trong tổ chức, tác động thấp-vừa khi chia sẻ sai | Công cụ nội bộ không có nội dung nhạy cảm cao | Xác thực, quyền theo nhóm, kiểm soát chia sẻ |
| **CONFIDENTIAL** | Chia sẻ sai có thể gây thiệt hại đáng kể | Logic sản phẩm chưa ra mắt, thuật toán thương mại | Repo hạn chế, review quyền, kiểm soát export/đối tác |
| **HIGHLY_SENSITIVE / RESTRICTED** | Lộ hoặc sửa sai có thể gây hậu quả đặc biệt nghiêm trọng | Mã điều khiển an ninh trọng yếu kèm tài liệu cấu hình nhạy cảm | Quyền cực hẹp, môi trường phù hợp, phê duyệt và audit tăng cường |

**Lưu ý:** Một chuỗi secret có thể khiến file cần xử lý như dữ liệu mức cao nhất **trong lúc ứng phó**, nhưng quyết định đúng lâu dài có thể là **loại hẳn secret khỏi repository**, không giữ nó trong repo được “nâng cấp phân loại”.

### 4.1. Đánh giá dựa trên hậu quả

Một số câu hỏi thực tiễn:

1. Mã tiết lộ thuật toán, chiến lược kinh doanh hoặc thông tin chưa được công bố đến mức nào?
2. Kẻ tấn công đọc mã có thể tăng khả năng khai thác hệ thống không? Có sơ đồ, endpoint, quyền hoặc thông tin thực thi nhạy cảm?
3. Có bí mật xác thực, tài liệu ký hoặc dữ liệu người dùng thật không?
4. Mã có liên quan tới hệ thống quan trọng, tài sản an toàn hoặc nghiệp vụ thiết yếu?
5. Nếu bị sửa trái phép, bản build hoặc hệ thống triển khai có thể bị ảnh hưởng ra sao?
6. Repository có chứa nhiều phần với độ nhạy khác nhau không?
7. Đã có quyết định chia sẻ công khai, hay chỉ đang xem xét phát hành?
8. Có khả năng thu hồi hậu quả khi bản sao đã được phát hành hoặc fork?

Việc một đoạn mã mô tả cơ chế bảo mật **không tự động** làm nó thành HIGHLY_SENSITIVE. Nhiều thư viện bảo mật công khai vẫn có thể an toàn khi thiết kế đúng. Cần đánh giá **thông tin vận hành, bí mật kèm theo, khả năng khai thác và tác động** chứ không dựa vào tên lớp.

### 4.2. Phân loại ở cấp nào?

| Cấp | Tác dụng | Giới hạn |
|---|---|---|
| **Tổ chức/nhóm sản phẩm** | Xác định chính sách mặc định | Quá rộng để xử lý từng file |
| **Repository** | Thiết lập quyền, vùng làm việc, chia sẻ mặc định | Có thể chứa file có mức cao hơn |
| **Path/directory** | Phân chia module nghiệp vụ hoặc bảo mật | File có thể được chuyển, copy hoặc nhúng |
| **File** | Gắn nhãn và chính sách từng tài sản | Không luôn nhìn ra nội dung lịch sử |
| **Đoạn/code block** | Nhận diện secret và nội dung cực nhạy | Dễ khó quản lý khi sửa code, cần gắn với file |
| **Commit/PR** | Phát hiện thay đổi và nội dung gửi để review | Diff có thể chứa phần đã được xóa ở HEAD |
| **Artifact/snapshot** | Kiểm soát file thực sự được tải/phân phối | Mất metadata nhãn nếu pipeline không kế thừa |

**Chính sách phòng vệ** thường áp theo mức phù hợp với **nội dung nhạy cảm nhất có thể truy cập qua đường đó**, song vẫn cần xử lý tách biệt từng file và từng secret, tránh biến cả repository thành nơi giữ bí mật vô thời hạn.

## 5. Phân loại mã nguồn và phân loại dữ liệu bên trong mã

### 5.1. Mã độc quyền nhưng không chứa dữ liệu cá nhân

Ví dụ một thuật toán định tuyến nội bộ được thiết kế riêng có thể có giá trị thương mại. Dù không chứa PII, nó vẫn có thể thuộc CONFIDENTIAL và chỉ được chia sẻ theo license/hợp đồng/phê duyệt phù hợp.

### 5.2. Mã công khai nhưng bị lẫn secret

Một dự án dự định open-source có các file mã thông thường phù hợp công khai, nhưng lại có token môi trường staging bị commit trong lịch sử. Trước khi công bố:

- **Không phát hành ngay** chỉ vì phần lớn mã có thể công khai.
- Thu hồi/luân chuyển token nếu có nguy cơ bị lộ hoặc theo quy trình ứng phó thích hợp.
- Xóa secret khỏi phiên bản phân phối và đánh giá bản sao/lịch sử có thể truy cập.
- Kiểm tra các secret khác, dữ liệu test và thông tin nội bộ.
- Chỉ phát hành sau khi quyết định phân loại, điều kiện pháp lý/license và kiểm soát đã được xác minh.

### 5.3. Không dùng dữ liệu khách thật để minh họa code

Ví dụ một bài unit test chứa bản ghi khách hàng thực tế nhằm tái hiện lỗi giao hàng. Tác giả có thể cho rằng “chỉ là test data”, nhưng khi đó repository đã thành **một nơi lưu dữ liệu cá nhân mới** với nhiều người có quyền clone, CI có thể sao chép và các bản mirror khó kiểm soát.

Giải pháp ưu tiên là **synthetic fixture** có tính chất tương đương: độ dài trường, ký tự đặc biệt, trường hợp biên, trạng thái bất thường nhưng không chứa định danh thật.

## 6. Nhận diện thông tin nhạy cảm trong repository

Một quy trình discovery nên kết hợp nhiều tín hiệu:

- **Loại file và đường dẫn:** config, env, SQL, notebook, fixture, script, docs.
- **Từ khóa và định dạng:** secret, token, private key, credential, email, phone, address; không dựa đơn thuần vào tên.
- **Secret scanning:** mẫu token, chuỗi có cấu trúc, kiểm tra entropy khi phù hợp.
- **Phân tích cú pháp/ngữ nghĩa:** biến được truyền vào logger, kết nối DB, endpoint, hàm xuất.
- **Data discovery/DLP:** trường hoặc chuỗi có khả năng là dữ liệu cá nhân.
- **Metadata và bối cảnh:** owner, repo public/private, branch, phạm vi dịch vụ, mục đích.
- **Lịch sử và bản sao:** commit cũ, tag, PR patch, cache, artifact và mirror.

### 6.1. Nhận biết secret không đơn giản là tìm một chuỗi “password”

Ví dụ cấu hình **không nên commit với giá trị thật**:

~~~yaml
# Anti-pattern minh họa - không chứa secret thật
payment:
  endpoint: "https://payments.example.invalid"
  api-key: "PLACEHOLDER_DO_NOT_USE_AS_CREDENTIAL"
~~~

Tệp ví dụ này dùng placeholder, không phải bí mật thật. Vấn đề trong hệ thống thực là **giá trị credential có hiệu lực bị nhúng vào nguồn**, khiến người xem repository, build log hoặc bản sao có thể dùng nó ngoài mục đích.

Phiên bản thiết kế theo hướng tách bí mật:

~~~yaml
# Config mẫu không giữ raw secret trong mã nguồn
payment:
  endpoint: "https://payments.example.invalid"
  credential-ref: "PAYMENT_API_CREDENTIAL_REF"
~~~

Ứng dụng thực tế phải lấy secret từ **nguồn quản lý bí mật được kiểm soát**, phân quyền theo workload, hạn chế log và quản lý vòng đời/luân chuyển. **Environment variable** có thể là phương tiện truyền cấu hình trong một số kiến trúc, nhưng cũng cần tránh làm lộ qua dump, process environment, CI log hoặc debug.

### 6.2. Dữ liệu cá nhân thường xuất hiện ở đâu?

| Vị trí | Ví dụ | Rủi ro |
|---|---|---|
| **Test fixture** | JSON chứa tên, địa chỉ, email thật | Sao chép vào mọi clone và artifact |
| **Comment** | Mô tả sự cố có thông tin khách thật | Khó phát hiện qua schema |
| **SQL seed** | Dữ liệu mẫu lấy từ production | Lan sang máy và môi trường phát triển |
| **Notebook output** | Bảng dữ liệu hiện trong output của cell | Commit cả dữ liệu đầu ra dù code không chứa |
| **Snapshot test** | Response chứa header/cookie, PII | Diff và PR có thể công bố giá trị |
| **Documentation** | Curl example với token hoặc payload thật | Gây lộ qua trang tài liệu và bản sao |
| **Screenshot/image** | Ảnh giao diện hiển thị thông tin khách | Không phát hiện chỉ bằng quét văn bản |
| **Commit message/PR** | Dán log lỗi đầy đủ | Tồn tại ở hệ thống review và thông báo |
| **CI log** | In biến môi trường hoặc request body | Được giữ tại nơi có quyền và TTL khác |

**File ảnh, PDF hay binary** cũng có thể chứa dữ liệu nhạy cảm; công cụ quét chỉ dựa vào văn bản sẽ không bao phủ chúng. Các ngoại lệ phải được quản lý như khoảng trống kiểm soát, không đánh dấu “sạch” chỉ vì scanner không đọc được.

### 6.3. False positive và false negative

**False positive:** chuỗi mẫu trông giống khóa nhưng thực chất là placeholder. **False negative:** secret có định dạng lạ, đã được mã hóa theo cách scanner không nhận diện, hoặc nằm trong artifact chưa được quét.

Cần quy trình:

1. Nhận diện và ghi **loại phát hiện**, không xuất raw secret vào ticket/log.
2. Xác minh trong môi trường và quyền kiểm soát phù hợp.
3. Phân biệt placeholder/test token không có hiệu lực với secret thực.
4. Nếu nguy cơ lộ là có thật, ưu tiên **vô hiệu hóa hoặc luân chuyển** trước khi xử lý lịch sử.
5. Điều chỉnh rule hoặc exception có thời hạn và reviewer, tránh tắt scanner toàn cục.
6. Theo dõi khả năng quét bỏ sót file lớn, binary, lịch sử hoặc đường sao chép.

Không coi kết quả scanner “không phát hiện” là bằng chứng tuyệt đối repository không có thông tin nhạy cảm.

## 7. Những luồng khiến mã nguồn lan ra ngoài repository

Source code có thể xuất hiện ở nhiều nơi sau lần commit đầu tiên.

~~~mermaid
flowchart LR
    DEV["Developer workspace"] -->|"Commit / push"| REPO[("Source Repository")]
    REPO -->|"PR diff, review comments"| PR["Pull Request System"]
    REPO -->|"Checkout"| CI["CI Runner"]
    CI -->|"Test / package"| ART[("Build Artifacts")]
    CI -->|"Build/test log"| LOG[("CI Logs")]
    CI -->|"Cache / workspace"| CACHE[("CI Cache")]
    ART -->|"Phát hành theo policy"| RELEASE["Artifact Registry / Release"]
    REPO -->|"Clone, mirror, backup"| COPY[("Clone / Mirror / Backup")]
    REPO -.->|"Chỉ khi được duyệt"| EXT["External Partner / Vendor"]
    DEV -.->|"Chỉ nội dung được phép"| AI["Code Assistant / AI Tool"]
~~~

Mỗi cạnh cần xác định **source, destination, loại dữ liệu, purpose, recipient, quyền, retention và khả năng xóa**. Sơ đồ trên là mẫu học tập; trong thực tế cần kiểm chứng bằng cấu hình, hợp đồng kỹ thuật và dấu vết truy cập phù hợp.

### 7.1. Các điểm thường bị bỏ sót

- Fork hoặc mirror của repository.
- Branch thử nghiệm và tag cũ.
- Pull request đã đóng nhưng patch và bình luận còn tồn tại.
- Gói source archive được đính kèm release.
- Sourcemap ở frontend có thể giúp khôi phục mã nguồn hoặc nội dung debug.
- Bản build có **debug symbol**, script đóng gói kèm mã, file cấu hình chưa lọc.
- Cache dependency và workspace của runner còn dữ liệu.
- Terminal history, bản sao ở máy cá nhân hoặc ổ chia sẻ.
- Paste vào issue/chat, tài liệu hỗ trợ khách hàng hoặc hệ thống AI.
- Email thông báo chứa nội dung diff nhạy cảm.

Khi một file bị xóa khỏi nhánh chính, các đường trên **không tự biến mất**.

## 8. Lập inventory và data map cho source code

Bản đồ cần đủ chi tiết để truy tìm ai có thể nhận mã và dữ liệu kèm theo.

### 8.1. Bảng kiểm kê ví dụ

| Asset ID | Tài sản | Owner | Nhạy cảm dự kiến | Bên nhận | Cần kiểm chứng |
|---|---|---|---|---|---|
| SRC-PAY-01 | Payment Service repository | Payments Team | CONFIDENTIAL | Nhóm phát triển và CI | Quyền repo, PR, branch protection |
| SRC-CFG-02 | Payment config template | Payments Team | INTERNAL/CONFIDENTIAL tùy nội dung | Dev, CI | Không chứa secret thực |
| SRC-IAC-03 | Infrastructure manifests | Platform Team | CONFIDENTIAL hoặc cao hơn theo bối cảnh | Platform, CI | IAM, endpoint và access metadata |
| SRC-TEST-04 | Test fixture đơn hàng | QA Owner | INTERNAL nếu synthetic hợp lệ | Dev, CI | Nguồn dữ liệu giả, không có PII thật |
| SRC-NB-05 | Analytics notebook | Data Team | Theo output và nguồn | Data Team | Output cell, file đính kèm |
| SRC-LOG-06 | CI job logs | DevOps | Theo nội dung thực tế | Người xem pipeline | Masking, TTL, quyền export |
| SRC-ART-07 | Build artifact | Release Owner | Theo thành phần chứa trong artifact | Release registry | Source map, config, debug |
| SRC-COPY-08 | Backup/mirror | Repo Admin | Kế thừa yêu cầu nguồn | Nhóm phục hồi được phép | Encryption, retention, restore |
| SRC-EXT-09 | Vendor source package | Vendor Owner | Theo nội dung được duyệt | Đối tác hợp đồng | Phạm vi, license, thời hạn, cấm dùng lại nếu cần |

**Không dùng repository là nguồn sự thật duy nhất.** Khi secret từng được commit, cần truy theo đường phát tán và phiên bản cụ thể để có kế hoạch xử lý bản sao.

### 8.2. Bảng luồng đi kèm

| Flow ID | Nguồn → đích | Payload | Purpose | Điều kiện xử lý |
|---|---|---|---|---|
| CODE-01 | Dev → Repo | Code + diff | DEVELOPMENT | Identity, signed/reviewed workflow theo chính sách |
| CODE-02 | Repo → CI | Source checkout | BUILD_TEST | Runner và token quyền tối thiểu |
| CODE-03 | CI → Registry | Package | SOFTWARE_RELEASE | Kiểm tra artifact và điều kiện công bố |
| CODE-04 | CI → Logs | Metadata build/test | DIAGNOSTICS | Không in secret, PII hoặc source không cần |
| CODE-05 | Repo → Mirror | Bản sao versioned | RECOVERY | Backup policy, encryption, quyền |
| CODE-06 | Repo → Vendor | Tập source tối thiểu đã duyệt | CONTRACT_DELIVERY | Đúng recipient, purpose, license, expiry |
| CODE-07 | Workspace → AI tool | Đoạn mã được phép | ASSISTED_DEVELOPMENT | Đánh giá công cụ, dữ liệu gửi, lưu giữ và dùng lại |

Chủ sở hữu dữ liệu, người phê duyệt phát hành và quản trị viên repository có thể là **ba vai trò khác nhau**. Cần ghi rõ ai chịu trách nhiệm đối với từng quyết định.

## 9. Nguyên tắc minimization cho mã nguồn và dữ liệu kèm theo

Tối thiểu hóa trong source code classification không chỉ là “rút ngắn số dòng mã”. Nó là **giảm phần thông tin nhạy cảm được giữ, truyền và truy cập khi mục đích không đòi hỏi**.

### 9.1. Giữ bí mật ra khỏi source

Không nhúng private key, token, mật khẩu production hoặc dữ liệu truy cập có hiệu lực. Đưa chúng sang hệ quản lý bí mật phù hợp; CI và ứng dụng chỉ được cấp quyền cần thiết, khi cần.

**Một secret đã lộ không được xem là an toàn chỉ vì đã xóa dòng code.** Phải đánh giá việc thu hồi/luân chuyển, các bản sao và khả năng sử dụng tiếp.

### 9.2. Fixture giả thay cho production

Ví dụ:

~~~json
{
  "order_id": "DEMO_ORDER_001",
  "customer": {
    "name": "Test User",
    "email": "test-user@example.invalid",
    "shipping_address": "DEMO_ADDRESS"
  },
  "payment_reference": "DEMO_PAYMENT_REF"
}
~~~

Các giá trị trên là **dữ liệu giả**, không đại diện người thật hoặc thông tin giao dịch có hiệu lực.

Dữ liệu thử cần giữ **tính chất cần cho bài test** như trường hợp biên, Unicode, độ dài, cấu trúc và trạng thái; không cần giữ danh tính hoặc lịch sử khách thật.

### 9.3. Cắt phần mã trước khi chia sẻ

Nếu đối tác chỉ cần **API contract**, có thể gửi bản mô tả interface đã rà soát thay vì toàn bộ repository với logic, test fixtures và cấu hình nhạy cảm.

Nếu người review chỉ cần xem một patch, nên cấp quyền theo workflow và chỉ xuất dữ liệu đủ cho nhiệm vụ, tránh mặc định gửi cả bundle repository hoặc lịch sử Git.

Nếu công cụ AI cần hỗ trợ viết một hàm, nên xem có thể **loại bỏ secret, payload khách, cấu hình nội bộ và phần context không liên quan** trước khi gửi nội dung.

### 9.4. Giảm sự tồn tại ngoài mục đích

- TTL cho artifact thử nghiệm và log pipeline theo chính sách.
- Không lưu bản dump dữ liệu thật trong workspace sau debug.
- Không giữ file diff nhạy cảm trong issue/chat nếu chỉ cần kết luận.
- Xóa hoặc hạn chế bản xuất source khi hợp đồng hoặc nhiệm vụ kết thúc.
- Gắn quy trình thu hồi quyền sau khi nhân viên/nhà thầu rời nhiệm vụ.
- Phân biệt việc giữ **lịch sử mã cần thiết** với việc giữ **secret và dữ liệu cá nhân không nên nằm trong đó**.

## 10. Gắn nhãn metadata cho repository và tài sản mã

Nhãn nên rõ ràng, có trạng thái review và gắn với chính sách thực thi.

~~~yaml
asset_id: src.payment-service
asset_type: SOURCE_REPOSITORY
data_category: SOURCE_CODE
classification: CONFIDENTIAL
owner: payment_engineering_owner
purposes:
  - APPLICATION_DEVELOPMENT
  - SECURITY_MAINTENANCE
  - BUILD_AND_RELEASE
distribution:
  status: INTERNAL_ONLY
  external_share_requires_review: true
content_requirements:
  production_secrets_allowed: false
  real_customer_fixtures_allowed: false
  required_scans:
    - SECRET_DISCOVERY
    - PERSONAL_DATA_DISCOVERY
    - DEPENDENCY_AND_LICENSE_REVIEW
access_policy_id: REPO_PAYMENT_ACCESS_V1
artifact_policy_id: PAYMENT_BUILD_ARTIFACT_V1
retention_policy_id: SOURCE_REPOSITORY_LIFECYCLE_V1
review:
  state: NEEDS_REVIEW
  triggers:
    - PUBLIC_RELEASE
    - NEW_EXTERNAL_RECIPIENT
    - SECRET_OR_PII_FINDING
    - NEW_ARTIFACT_TYPE
    - MAJOR_ACCESS_CHANGE
~~~

Đây là **schema minh họa**. Không có một YAML tiêu chuẩn duy nhất cho mọi công cụ. Các giá trị policy ID phải dẫn tới chính sách thực tế; **NEEDS_REVIEW** nghĩa là chưa được tự coi là APPROVED.

### 10.1. Vì sao cần nhãn riêng cho file?

Giả sử repository có mã nguồn CONFIDENTIAL và một file fixture vô tình chứa dữ liệu cá nhân thật:

- Nhãn **repository=CONFIDENTIAL** quyết định quyền mặc định.
- Nhãn **file content finding=REAL_PERSONAL_DATA** kích hoạt xử lý cụ thể.
- Nhãn **purpose/test fixture** giúp xác định dữ liệu thật không cần.
- Quyết định phù hợp có thể là thay file bằng synthetic, điều tra lịch sử, xử lý bản sao và kiểm tra xem dữ liệu có được chia sẻ.

Không dùng một nhãn độ nhạy để thay thế **phát hiện vi phạm nội dung**.

### 10.2. Metadata phải có lịch sử và người duyệt

Nên giữ:

- Người đề xuất và owner phê duyệt classification.
- Lý do và phạm vi hiệu lực.
- Quyền đọc/sửa/xuất theo nhóm và môi trường.
- Bằng chứng quét, kiểm tra thủ công và ngoại lệ.
- Ngày review, phiên bản policy, thay đổi quyền hoặc distribution.
- Asset/commit/artifact có liên quan tới một sự cố hoặc quyết định xóa.

Không đặt giá trị secret thật hoặc dữ liệu khách vào tag, tên issue hoặc báo cáo phát hiện.

## 11. Phân quyền cho repository, PR, CI và artifact

### 11.1. Repository và pull request

Áp dụng theo nguyên tắc:

- Quyền **read** dựa trên nhu cầu công việc, không mở mặc định cho mọi nhân viên nếu không cần.
- Quyền **write/merge** tách khỏi quyền read theo rủi ro.
- Nhánh quan trọng có quy tắc review, kiểm thử và bảo vệ phù hợp.
- Thay đổi file nhạy cảm có owner/reviewer phù hợp.
- Khi cần, bảo đảm tính toàn vẹn của commit và quy trình phát hành theo cơ chế tổ chức lựa chọn.
- Quyền admin/repo owner được quản lý chặt, có audit và rà soát định kỳ.
- Người chuyển nhóm/rời công việc được thu hồi quyền theo quy trình.

**CODEOWNERS** hoặc tương đương có thể hỗ trợ yêu cầu review, nhưng **không phải cơ chế chặn đọc source code**. Phân quyền repository, branch protection và dữ liệu cần tiếp cận phải được cấu hình độc lập.

### 11.2. CI/CD

Môi trường build có thể đọc toàn bộ mã và secret được cấp cho job. Cần:

- Tách job có quyền nhạy cảm với job chạy trên nội dung không tin cậy.
- Token của runner có scope tối thiểu và tuổi thọ phù hợp.
- Không lộ secret qua lệnh debug, echo, stack trace hoặc build log.
- Chỉ cấp secret cho những job và nhánh thực sự cần.
- Xem chính sách chạy pull request từ fork hoặc nguồn không tin cậy.
- Kiểm soát quyền tải artifact và cache sau khi build.
- Giới hạn artifact source archive/source map nếu không phục vụ phát hành.

Dù repository là private, **build artifact có thể được phân phối rộng hơn repository**. Cần kiểm tra nội dung và độ nhạy của mỗi loại đầu ra.

### 11.3. Đối tác và nhà thầu

Trước khi chia sẻ source:

1. Xác định mục đích và phạm vi mã cần chuyển.
2. Xác định ai sở hữu quyền đối với mã và điều kiện license/hợp đồng.
3. Rà soát secret, dữ liệu cá nhân, cấu hình và tài liệu nội bộ.
4. Chọn phương thức chia sẻ hạn chế, có kiểm soát quyền và audit phù hợp.
5. Thỏa thuận việc lưu, sao chép, dùng lại, xóa/trả và kiểm soát nhà thầu phụ khi cần.
6. Lập danh sách các bản sao và thời hạn đánh giá lại.

**Thỏa thuận bảo mật không thay thế biện pháp kỹ thuật** và không làm dữ liệu nhúng trong mã trở nên cần thiết cho bên nhận.

## 12. Source code classification và quy trình open-source

Một repository có kế hoạch công khai cần **review phát hành** riêng, không được chuyển toàn bộ quyền repo sang PUBLIC chỉ vì sắp phát hành.

### 12.1. Các hạng mục kiểm tra trước khi công bố

| Hạng mục | Câu hỏi |
|---|---|
| **Quyền sở hữu và license** | Tổ chức có quyền công bố toàn bộ nội dung và phần phụ thuộc không? |
| **Secret** | Có credential, private key, token hoặc cấu hình truy cập có hiệu lực không? |
| **PII/test data** | Fixture, log, notebook hoặc ví dụ có chứa dữ liệu thật không? |
| **Kiến trúc nhạy cảm** | Có sơ đồ, endpoint hoặc thông tin vận hành không nên phát hành? |
| **Lịch sử Git** | Những commit cũ có secret hoặc nội dung chưa được phép công bố không? |
| **Nội dung đính kèm** | Ảnh, tài liệu, artifact và source map đã được rà soát chưa? |
| **Bản phát hành** | Archive thực tế có chứa đúng tập file đã được duyệt? |
| **Quy trình tiếp nhận lỗi** | Có cơ chế xử lý phát hiện bảo mật khi mã đã công khai? |

**Đánh dấu OPEN_SOURCE** chỉ có ý nghĩa sau khi tổ chức phê duyệt phạm vi công bố và điều kiện tương ứng. Không tự động hiểu một thư viện phụ thuộc nguồn mở là mọi mã ứng dụng sử dụng nó cũng phải hoặc được phép công khai.

### 12.2. Mã công khai không đồng nghĩa dữ liệu bên trong được công khai

Một file mã có thể được phát hành hợp lệ nhưng chứa **ví dụ thực tế của người dùng** bị sao chép trái phạm vi. Cần xử lý riêng dữ liệu cá nhân, không lấy giấy phép phần mềm làm căn cứ cho việc sử dụng dữ liệu đó.

## 13. AI coding assistant và môi trường phát triển có công cụ bên ngoài

Công cụ AI có thể được cấp quyền đọc tệp, index repository, nhận prompt hoặc trích đoạn mã. Từ góc nhìn quản trị dữ liệu, đây có thể là **một luồng xuất source code tới hệ thống nhận mới**.

### 13.1. Câu hỏi cần xác minh

- Công cụ hoạt động hoàn toàn trong vùng tổ chức hay gửi nội dung tới bên xử lý khác?
- Nội dung nào thực sự được gửi: file đang mở, workspace, snippet, issue, prompt hay toàn bộ repo?
- Có secret, dữ liệu cá nhân, cấu hình nhạy cảm hoặc tài sản trí tuệ không được phép chia sẻ?
- Nhà cung cấp lưu prompt/source, nhật ký, cache hoặc dùng lại dữ liệu ra sao theo sản phẩm và cấu hình được sử dụng?
- Người dùng có thể kiểm soát project/repo được phép và loại trừ path nhạy cảm không?
- Ai phê duyệt tích hợp và xem log truy cập?
- Nếu không thể đáp ứng chính sách, có công cụ nội bộ hoặc quy trình xử lý thủ công thay thế không?

Không giả định **“AI không huấn luyện trên dữ liệu”** đồng nghĩa công cụ không lưu, không log hoặc không chuyển dữ liệu; cần kiểm tra **đúng điều khoản và cấu hình thực tế**. Cũng không tự khẳng định mọi công cụ AI đều nhận và giữ cùng một loại dữ liệu.

### 13.2. Nguyên tắc gửi context tối thiểu

Với nhu cầu giải thích một hàm xử lý giá:

- Cung cấp **hàm/đoạn code liên quan** nếu được phép.
- Bỏ token, endpoint nhạy cảm, dữ liệu cá nhân và config không cần.
- Có thể tạo ví dụ giả hoặc giao diện trừu tượng thay đoạn mã độc quyền quá chi tiết.
- Không đưa toàn bộ log production hoặc lịch sử Git chỉ vì công cụ có khả năng nhận tệp.
- Kiểm tra đầu ra để tránh vô tình xuất lại dữ liệu bị chặn.

Phân loại mã nguồn phải được đưa vào **chính sách chọn công cụ và quyền chia sẻ**, không chỉ dán nhãn trong wiki.

## 14. Quy trình CI kiểm tra classification và dữ liệu nhạy cảm

Pipeline nên chặn những thay đổi hoặc bản phát hành vi phạm chính sách trong khả năng kiểm soát, đồng thời cho phép review những trường hợp cần ngữ cảnh.

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Xác định repo, branch, file thay đổi"]
    B --> C["Tải policy và phân loại hiện hành"]
    C --> D["Scan secret, dữ liệu cá nhân và nội dung rủi ro"]
    D --> E["Đối chiếu quyền, đường phát hành và bên nhận"]
    E --> F{"Có phát hiện cấm / chưa duyệt?"}
    F -- "Có" --> G["Block hoặc quarantine; tạo finding đã redacted"]
    G --> H["Owner xác minh, xử lý và đánh giá bản sao"]
    H --> D
    F -- "Không" --> I["Build/test trong môi trường được phép"]
    I --> J["Kiểm tra artifact, log và file phát hành"]
    J --> K{"Đủ điều kiện publish?"}
    K -- "Chưa" --> G
    K -- "Có" --> L["Release và lưu bằng chứng review"]
~~~

### 14.1. Những cổng kiểm soát nên xem xét

| Gate | Kiểm tra | Khi fail |
|---|---|---|
| **Repository inventory** | Repo có owner, classification và purpose? | Yêu cầu metadata/review |
| **Changed file scan** | Diff có credential hoặc PII không? | Chặn merge và xử lý finding |
| **History/initial import review** | Mã mới nhập có secret trong commit cũ? | Đánh giá trước khi mirror/share |
| **Policy check** | Tệp hoặc branch mức cao có đi sai đích không? | Chặn export hoặc chuyển phê duyệt |
| **Dependency/license review** | Nội dung phát hành có điều kiện license phù hợp? | Review tương thích và quyền |
| **CI log check** | Có secret/PII bị in ra không? | Hạn chế truy cập log, xử lý và sửa source |
| **Artifact inspection** | Có file cấu hình, source map, dump ngoài ý muốn? | Không phát hành artifact |
| **Release approval** | Owner đã duyệt đúng tập file/phiên bản? | Giữ trạng thái chưa phát hành |

Có thể dùng secret scanner, DLP, CI policy hoặc công cụ tương đương, nhưng **không công cụ nào có thể quyết định mọi ngoại lệ nghiệp vụ/pháp lý**. Đánh giá kết hợp bằng chứng quét với owner và quy trình có thẩm quyền.

### 14.2. Pseudocode cho quyết định phát hành

~~~text
function canDistributeCode(asset, destination, purpose, context):
    classification = classificationRegistry.lookup(asset)
    decision = distributionPolicy.lookup(asset, destination, purpose)

    if classification is missing or classification.state != APPROVED:
        return DENY_AND_REVIEW

    if decision is missing or decision.state != APPROVED:
        return DENY_AND_REVIEW

    if containsUnresolvedActiveSecretFinding(asset):
        return DENY_AND_INCIDENT_REVIEW

    if containsUnapprovedRealPersonalData(asset):
        return DENY_AND_DATA_REVIEW

    if not hasApprovedScopeOfFiles(asset, destination, context):
        return DENY

    if not licenseAndOwnershipReviewPassed(asset, destination):
        return DENY

    return ALLOW_WITH_AUDIT_AND_MINIMAL_EXPORT
~~~

Đây là pseudocode minh họa quyết định chính sách, **không phải thư viện bảo mật hoàn chỉnh**. Trong triển khai, identity, scope, finding và approvals phải đến từ các nguồn đáng tin cậy; không chấp nhận client tự truyền chuỗi **PUBLIC** để vượt kiểm soát.

### 14.3. Kiểm soát false positive mà không tắt bảo vệ

Một test có chuỗi placeholder trông giống secret có thể tạo false positive. Cách xử lý:

1. Reviewer xem finding bằng quyền và giao diện đã che.
2. Chứng minh nội dung thực sự là dữ liệu giả và không có hiệu lực.
3. Chọn exception hẹp theo file/rule/phiên bản và thời hạn nếu công cụ hỗ trợ.
4. Ghi owner, lý do và ngày rà soát.
5. Giữ cơ chế phát hiện cho các file khác.

**Không đặt exception trên toàn repository mãi mãi** vì một chuỗi mẫu trong một test.

## 15. Quản lý incident khi secret hoặc dữ liệu khách đã được commit

Đây là tình huống mà **xử lý rủi ro thực tế** quan trọng hơn thao tác đổi nhãn.

### 15.1. Phân biệt loại sự cố

| Phát hiện | Mối nguy | Hành động định hướng |
|---|---|---|
| Secret production có hiệu lực | Có thể dùng trực tiếp để truy cập hệ thống | Thu hồi/luân chuyển, điều tra mức phơi lộ, sửa cách cấp secret |
| Private key ký | Có thể dẫn tới giả mạo hoặc ảnh hưởng niềm tin | Xử lý quản lý khóa, thu hồi/thay thế theo hệ thống áp dụng |
| Fixture chứa PII thật | Lan truyền dữ liệu cá nhân | Ngừng sao chép, thay bằng synthetic, đánh giá bản sao và nghĩa vụ |
| Cấu hình hạ tầng nhạy cảm | Tiết lộ kiến trúc/điểm truy cập | Xem lại quyền, đường chia sẻ, bổ sung biện pháp bảo vệ phù hợp |
| Thuật toán độc quyền bị công bố | Lộ tài sản trí tuệ | Khoanh vùng phạm vi, thông báo owner và xử lý theo hợp đồng/quyền |
| Artifact chứa source map hoặc dump không dự kiến | Phát hành thông tin vượt phạm vi | Dừng phát hành, thay artifact, rà soát nơi đã tải |

### 15.2. Trình tự ứng phó đề xuất

1. **Xác minh và phân loại sự cố**, không sao chép giá trị secret thật vào ticket/chat.
2. **Ngăn phát tán tiếp**: tạm dừng export/build/release liên quan khi cần.
3. **Vô hiệu hóa/luân chuyển bí mật** có rủi ro; kiểm tra các hệ thống đang sử dụng để tránh gián đoạn không kiểm soát.
4. **Đánh giá phạm vi phơi lộ**: repo, nhánh, commit, PR, fork, mirror, log, cache, artifact, máy cục bộ, đối tác.
5. **Thay dữ liệu thật bằng dữ liệu giả** hoặc thay cơ chế truy xuất để không cần lưu trong code.
6. **Xử lý lịch sử và bản sao** theo quy trình đã được phê duyệt, ghi nhận giới hạn thực tế.
7. **Đánh giá nghĩa vụ pháp lý và thông báo** nếu có dữ liệu cá nhân hoặc tình huống thuộc phạm vi quy định.
8. **Kiểm thử và ngăn tái diễn** bằng secret scanner, fixture review, quyền và policy gate.

### 15.3. Vì sao xóa commit chưa đủ?

Git có thể lưu nội dung ở các commit cũ, branch, tag và bản clone. Việc sửa lịch sử của repository chính có thể **không xóa**:

- Bản fork/clone mà người khác đã có.
- Artifact được build trước đó.
- Patch, attachment hoặc thông báo chứa đoạn mã.
- Mirror, backup, CI log và cache.
- Bí mật đã được kẻ khác dùng hoặc ghi lại.

Do đó, với **credential bị lộ**, ưu tiên **vô hiệu hóa/luân chuyển** thay vì coi “xóa khỏi HEAD” là hoàn thành. Với dữ liệu cá nhân, cần phối hợp xử lý bản sao, kiểm soát tiếp cận và các nghĩa vụ áp dụng; không hứa xóa tức thì mọi bản sao ngoài khả năng tổ chức.

### 15.4. Không tự ý sửa lịch sử chung khi chưa điều phối

Rewrite history có thể ảnh hưởng tới mọi clone, release và quy trình phát triển. Nếu cần xử lý, phải có kế hoạch, owner và thông báo tới người quản trị liên quan. Mục tiêu là **ngăn truy cập/sử dụng trái phạm vi và giảm rủi ro còn lại**, không chỉ khiến một lệnh tìm kiếm tại nhánh hiện tại không còn thấy giá trị.

## 16. Retention, xóa và các bản sao mã nguồn

Mã nguồn là tài sản có thể cần lịch sử lâu dài để bảo trì và kiểm toán. Nhưng **không có nghĩa secret, dữ liệu thử thật, log chứa credential hoặc artifact lỗi** phải được giữ vô thời hạn.

### 16.1. Phân biệt vòng đời từng loại

| Tài sản | Mục đích | Câu hỏi retention/xóa |
|---|---|---|
| Source code đã phê duyệt | Phát triển/bảo trì, lịch sử thay đổi | Repo/branch/tag nào còn cần theo chính sách? |
| Build artifact | Phát hành, rollback, đối chiếu | Giữ phiên bản nào, bao lâu, quyền tải? |
| CI log | Chẩn đoán và audit build | Có giữ phần thông tin cần thiết và TTL? |
| Secret trong repo | Không nên lưu như dữ liệu ứng dụng | Cần revoke/rotate, xử lý lịch sử/bản sao thế nào? |
| Production-derived fixture | Kiểm thử ngoại lệ nếu được duyệt | Có lý do, quyền, thời hạn và xóa sau test? |
| Source export cho đối tác | Thực hiện nhiệm vụ/hợp đồng | Khi hết hạn, bên nhận trả/xóa hoặc hạn chế ra sao? |
| Repo backup/mirror | Phục hồi | Chu kỳ, quyền restore, retention và rà soát rủi ro? |
| AI tool prompt/cache | Hỗ trợ phát triển nếu được phép | Công cụ nhận gì, giữ bao lâu và xóa theo điều kiện nào? |

**Không gán một số ngày duy nhất** cho mọi bản sao. Thời hạn cụ thể cần dựa trên mục đích, nghĩa vụ, loại dữ liệu và chính sách đã được phê duyệt.

### 16.2. Quy trình kết thúc quyền và dữ liệu

Khi kết thúc dự án hoặc hợp đồng:

- Thu hồi quyền repository, artifact registry và CI.
- Rà soát clone, mirror, bản export, workspace và hệ thống đối tác trong khả năng kiểm soát.
- Xác định lịch sử mã nào phải được giữ theo nghĩa vụ hợp lệ.
- Xử lý secret/credential không còn dùng hoặc đã cấp cho bên nhận.
- Xử lý dữ liệu cá nhân hoặc fixture không cần tiếp tục tồn tại.
- Ghi bằng chứng phần nào đã xóa/giới hạn và phần nào còn theo chính sách backup/ngoại lệ.

Đừng coi việc vô hiệu hóa tài khoản Git là đã xóa bản clone trên thiết bị từng có quyền.

## 17. Source code và các artifact dẫn xuất

### 17.1. Build không tự loại bỏ độ nhạy

Một tệp được biên dịch không còn source text nguyên dạng nhưng có thể mang:

- Chuỗi cấu hình, endpoint hoặc token bị nhúng.
- Debug symbol, stack trace hoặc tên đường dẫn nội bộ.
- Metadata build hoặc tài nguyên thử nghiệm.
- Source map giúp khôi phục phần mã đã chuyển đổi.
- Các file đóng gói ngoài dự kiến.

Do đó artifact cần kiểm tra như **tài sản riêng**, với owner, classification và distribution policy; không mặc định “binary = an toàn công bố”.

### 17.2. Frontend và source map

Mã frontend chạy ở trình duyệt được phân phối cho người dùng cuối, nên không nên thiết kế bảo mật dựa vào giả định mã client là bí mật tuyệt đối. Source map, debug bundles và file cấu hình có thể làm lộ thêm thông tin nội bộ nếu phát hành không chủ đích.

- Không nhúng secret có hiệu lực vào client bundle.
- Không đặt quyết định phân quyền ở client nếu server không kiểm tra.
- Rà soát gói production và source map được công bố.
- Quản lý dữ liệu debug/test tách khỏi artifact phát hành.

### 17.3. Dependency và thành phần bên thứ ba

Source code của thư viện phụ thuộc, mã do nhà thầu cung cấp và mã tự viết có thể có **quyền sở hữu, giấy phép, yêu cầu chia sẻ và rủi ro khác nhau**. Nên phân biệt metadata nguồn gốc và quyền tái phân phối với độ nhạy của nội dung.

Việc dùng thư viện nguồn mở không làm repo ứng dụng tự động PUBLIC; đồng thời nhãn CONFIDENTIAL không cho phép tổ chức bỏ qua các điều kiện license của thành phần đi kèm.

## 18. Ví dụ xuyên suốt: repository Spring Boot chứa dữ liệu vượt phạm vi

**Tình huống giả định:** một nhóm phát triển dịch vụ Spring Boot xử lý đơn hàng có repository **order-platform-service**. Khi review một pull request, nhóm phát hiện:

1. File cấu hình có một credential được nhúng trực tiếp.
2. Test fixture chứa địa chỉ giao hàng và email của khách thật.
3. Middleware debug in request body khi gặp lỗi.
4. Job CI upload toàn bộ thư mục làm việc thành artifact.
5. Nhóm hỗ trợ muốn gửi nguyên repository cho đối tác để họ hiểu API.

Các phát hiện trên có **mục đích và mức rủi ro khác nhau**.

### 18.1. Ma trận phân loại ban đầu

| Tài sản | Category | Độ nhạy cần đánh giá | Hành động |
|---|---|---|---|
| Mã Order Service | SOURCE_CODE | CONFIDENTIAL theo giả định nghiệp vụ | Hạn chế read/merge/export theo nhóm |
| Credential trong config | AUTHENTICATION_SECRET | HIGHLY_SENSITIVE theo rủi ro truy cập | Revoke/rotate và loại khỏi source |
| Fixture chứa email, địa chỉ thật | PERSONAL_CONTACT / PERSONAL_LOCATION | Theo rủi ro và chính sách | Thay synthetic, rà soát lịch sử/bản sao |
| Log request body | APPLICATION_LOG_WITH_PERSONAL_DATA | Kế thừa yêu cầu từ nội dung thực | Redact/không log body, xử lý log cũ |
| Artifact chứa workspace | SOURCE_AND_BUILD_ARTIFACT | Theo nội dung gói | Chỉ đóng gói file cần phát hành |
| API contract chia sẻ với đối tác | DOCUMENTATION / INTERFACE_SPEC | Đánh giá riêng | Chỉ xuất contract đã duyệt |

Một quyết định **“mức repository = CONFIDENTIAL”** không giải quyết được credential hay PII. Phải xử lý **căn nguyên dữ liệu thừa**.

### 18.2. Thiết kế được cải thiện

**Cấu hình:** thay việc nhúng credential bằng tham chiếu tới secret được cấp ở runtime/CI với quyền tối thiểu; không log và không đưa vào artifact.

**Test fixture:** xây bộ dữ liệu giả phục vụ đủ trường hợp biên; không tái sử dụng địa chỉ/emails thật. Với mã nguồn cũ chứa dữ liệu thật, điều tra phiên bản và nơi đã sao chép.

**Logging:** ghi route chuẩn hóa, thời gian, mã lỗi, trace ID và trạng thái cần chẩn đoán. Tránh request body; kiểm tra framework filter, exception handler và log collector.

**CI artifact:** định nghĩa danh sách đầu ra được phép (allowlist) thay vì upload cả workspace. Kiểm tra content phát hành; cache và log có retention và quyền riêng.

**Đối tác:** nếu chỉ cần tích hợp API, cung cấp hợp đồng API và dữ liệu giả với điều kiện chia sẻ phù hợp, không chuyển nguyên Git history hoặc mã logic nội bộ.

### 18.3. Kết quả mong muốn

- Hệ thống không giữ raw credential trong repository hoặc bản build.
- Unit test không phụ thuộc dữ liệu khách thật.
- Thao tác lỗi không ghi địa chỉ/email hoặc token vào log.
- CI chỉ tạo artifact đúng phạm vi, có kiểm soát tải và thời hạn.
- Người nhận ngoài tổ chức chỉ nhận nội dung cần thiết và đã được phê duyệt.
- Data map chỉ ra nơi có bản sao cũ cần xử lý.
- Quyết định phân loại, sửa lỗi và kiểm thử có owner, bằng chứng, phiên bản.

## 19. Kiểm thử chính sách source code classification

### 19.1. Kiểm thử secret scanning và quyền

~~~text
GIVEN a proposed commit contains a controlled fake secret marker
WHEN  the scanning pipeline evaluates the commit
THEN  the policy detects the marker based on the relevant test rule
AND   blocks or routes the change to review
AND   does not expose the marker's raw value in public logs

GIVEN a repository is CONFIDENTIAL
AND   an unapproved external account requests read access
WHEN  authorization is evaluated
THEN  access is denied
AND   a safe audit event is recorded
~~~

Một marker giả **không chứng minh scanner phát hiện mọi secret thực**; cần dùng bộ test đa dạng và xem false negatives, file binary và lịch sử.

### 19.2. Kiểm thử giảm dữ liệu và artifact

~~~text
GIVEN a synthetic order fixture is checked in
WHEN  repository data validation runs
THEN  the fixture uses approved fake values
AND   no known production customer reference is present

GIVEN build job creates a release artifact
WHEN  artifact contents are inspected
THEN  only approved files are present
AND   no unapproved source archive, environment file or debug dump exists
~~~

### 19.3. Kiểm thử log và đường chia sẻ

~~~text
GIVEN an application request contains fake sensitive test markers
WHEN  application handles success and failure
THEN  markers do not appear in approved log sinks
AND   no raw request payload is included in the error response

GIVEN a vendor requests the entire source repository
WHEN  sharing policy is evaluated
THEN  the request is denied unless scope, ownership,
      recipients and distribution approval are verified
~~~

### 19.4. Kiểm thử lịch sử và vòng đời

~~~text
GIVEN a credential was found in an earlier commit
WHEN  remediation status is checked
THEN  closure requires evidence of credential invalidation
AND   historical copies and exposure scope were assessed

GIVEN a vendor contract has ended
WHEN  offboarding workflow runs
THEN  source access is revoked
AND   copies are handled according to the approved retention
      and return/deletion obligations
~~~

Các ví dụ là **kiểm thử yêu cầu thiết kế**. Không chạy kiểm thử bằng secret hoặc dữ liệu khách production thật; dùng dữ liệu giả và kết nối môi trường được kiểm soát.

## 20. Đánh giá hiệu quả và quản trị thay đổi

### 20.1. Chỉ số theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ repository có owner, classification và trạng thái review | Mức bao phủ quản trị |
| Số repository public hoặc chia sẻ ngoài chưa có phê duyệt | Rủi ro xuất mã vượt phạm vi |
| Số secret đang có hiệu lực phát hiện trong code/lịch sử | Rủi ro cần ưu tiên xử lý |
| Thời gian từ phát hiện tới revoke/rotate | Năng lực giảm nguy cơ từ secret bị lộ |
| Số fixture có dữ liệu cá nhân thật | Mức giảm sử dụng dữ liệu production trong test |
| Tỷ lệ CI job có quyền phù hợp với nhiệm vụ | Phạm vi truy cập mã và secret |
| Tỷ lệ artifact qua kiểm tra nội dung trước phát hành | Hiệu quả distribution control |
| Số phát hiện ở log, PR hoặc notebook output | Đường lan truyền dữ liệu ngoài mã chính |
| Tỷ lệ exception có owner, lý do, ngày hết hạn | Tránh bỏ qua cảnh báo vĩnh viễn |
| Số bản sao không rõ owner hoặc retention | Khoảng trống data map |
| Số thay đổi classification/distribution chưa được review | Chất lượng quản trị thay đổi |

Chỉ số quét “100% repository” **không chứng minh 100% dữ liệu nhạy cảm đã được kiểm soát** nếu scanner bỏ qua binary, fork, artifacts, PR history hoặc nếu policy không được thực thi.

### 20.2. Khi nào phải phân loại lại?

Nên kích hoạt review khi:

- Repository từ private dự kiến trở thành public.
- Thêm nhà thầu, công cụ AI hoặc hệ thống mirror mới.
- Mã bắt đầu xử lý nhóm dữ liệu nhạy cảm mới.
- Thêm config, script, test fixture hoặc notebook có nguồn production.
- CI/CD thay runner, vùng lưu, quyền hoặc quy trình xuất artifact.
- Thêm source map, debug bundle hoặc file phân phối mới.
- Mã được dùng trong hệ thống có tác động vận hành/bảo mật lớn hơn trước.
- Phát hiện secret, PII hoặc nội dung không được phép trong lịch sử.
- Dự án kết thúc, chuyển owner hoặc thay chính sách retention.

Không chỉ đổi nhãn mà không xem **quyền, bản sao, phạm vi chia sẻ và biện pháp kiểm soát thực tế**.

### 20.3. Trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| **Code/Repository Owner** | Quản trị nội dung, đề xuất nhãn, review thay đổi và chia sẻ |
| **Data Owner** | Quyết định phạm vi sử dụng dữ liệu cá nhân/nhạy cảm xuất hiện trong mã hoặc fixture |
| **Security** | Tư vấn phân loại, secret handling, quyền, rủi ro và ứng phó sự cố |
| **Privacy/Compliance/Legal** | Xem điều kiện sử dụng/chia sẻ dữ liệu, nghĩa vụ và license/hợp đồng liên quan |
| **DevOps/Platform** | CI permissions, artifact, log, cache, repository backup và phục hồi |
| **Engineering/QA** | Thiết kế synthetic data, ngăn debug log và sử dụng secret an toàn |
| **Vendor/Release Owner** | Phê duyệt phạm vi source gửi ngoài và đảm bảo quy trình offboarding |

Vai trò pháp lý và trách nhiệm có thể thay đổi theo tổ chức; đừng suy luận rằng một người có quyền merge đồng nghĩa có quyền công khai hoặc cấp source cho bất kỳ bên nhận nào.

## 21. Sai lầm thường gặp

| Sai lầm | Hậu quả | Khắc phục |
|---|---|---|
| “Private repository thì không cần classification” | Không biết mức bảo vệ, owner và giới hạn chia sẻ | Gắn nhãn và policy ngay từ inventory |
| “Mọi source code phải HIGHLY_SENSITIVE” | Khó phân biệt rủi ro và kiểm soát đúng | Đánh giá theo tác động, nội dung và purpose |
| “Source code không phải dữ liệu cá nhân” | Bỏ sót fixture, comment, notebook, dump | Phát hiện nội dung nhạy cảm trong mọi loại file |
| “Đã xóa secret khỏi HEAD là xong” | Lịch sử và bản sao vẫn có thể chứa secret đang có hiệu lực | Revoke/rotate và đánh giá phạm vi phơi lộ |
| “Gắn nhãn RESTRICTED để giữ secret trong Git” | Không xử lý căn nguyên secret bị nhân bản | Loại secret khỏi source và quản lý chuyên dụng |
| “Scanner không báo lỗi nghĩa là an toàn” | Bỏ sót binary, định dạng lạ, false negatives | Kết hợp kiểm tra thủ công và nhiều nguồn bằng chứng |
| “Tắt scan để merge test fixture” | Tạo lỗ hổng kiểm soát lâu dài | Exception hẹp, có owner và hạn review |
| “README và comment không nhạy cảm” | Lộ cấu hình, endpoint, dữ liệu khách | Kiểm tra mọi nội dung được commit |
| “PR đóng rồi là không còn dữ liệu” | Diff, bình luận, thông báo vẫn tồn tại | Đưa PR history vào phạm vi xử lý |
| “Binary không có source” | Artifact có thể chứa source map, debug, config | Kiểm tra nội dung và metadata artifact |
| “Có hợp đồng NDA thì gửi cả repo được” | Chia sẻ quá mức và không kiểm soát bản sao | Xuất tập cần thiết, quyền và retention |
| “Dữ liệu thật giúp test chính xác hơn” | Tăng rủi ro PII ở repo và môi trường phát triển | Synthetic fixtures và ngoại lệ có đánh giá |
| “Mã dùng cho AI luôn không bị lưu” | Không kiểm tra phạm vi nhận, cache hoặc mục đích dùng lại | Xác minh chính sách/cấu hình công cụ |
| “Mã hóa repository đủ để chia sẻ tùy ý” | Bên có quyền giải mã vẫn nhận tài sản ngoài phạm vi | Authorization, purpose và distribution policy |
| “Xóa repo là mọi clone biến mất” | Bản sao bên ngoài còn tồn tại | Data map, offboarding, revoke và xử lý bản sao |
| “License open source = được công khai mọi dữ liệu” | Lẫn quyền phần mềm với quyền riêng tư và secret | Review nội dung, license, PII và điều kiện công bố |

## 22. Bài tập thực hành

Một nhóm phát triển hệ thống đặt hàng có:

- Repository **order-api**, mức phân loại hiện tại chưa được quyết định.
- File application config chứa credential môi trường production.
- Test JSON lấy từ một đơn hàng khách thật để tái hiện lỗi Unicode.
- CI pipeline upload cả workspace và log chi tiết.
- Notebook phân tích lưu output có email/địa chỉ.
- Đối tác thanh toán muốn xem “toàn bộ source để tích hợp”.
- Nhóm kỹ thuật dự định dùng AI coding assistant để giải thích một hàm trong repository.

### 22.1. Yêu cầu

1. Thiết lập **data inventory** gồm ít nhất sáu asset liên quan tới code, cấu hình, fixture, CI, notebook và bản sao.
2. Đề xuất mức classification cho repository và từng asset nhạy cảm; nêu giả định và thông tin còn thiếu.
3. Phân biệt **tài sản trí tuệ** với **secret** và **dữ liệu cá nhân**, chỉ rõ quyết định nào phải xử lý dữ liệu bằng cách loại bỏ thay vì nâng nhãn.
4. Đề xuất cách xây bộ fixture giả vẫn tái hiện lỗi Unicode.
5. Phác họa luồng Repo → PR → CI → Artifact/Log và các luồng ra đối tác hoặc AI.
6. Đề xuất field/file allowlist để đối tác chỉ nhận tài liệu cần tích hợp.
7. Viết ba kiểm thử: secret scanning, log/artifact và quyền chia sẻ.
8. Thiết kế kế hoạch xử lý credential đã commit trong lịch sử, cùng cách kiểm tra các bản sao.
9. Nêu cơ chế retention/xóa cho log CI, artifact thử nghiệm, fixture không phù hợp và quyền đối tác.

### 22.2. Gợi ý lời giải

| Vấn đề | Quyết định cần có | Hành động khả thi |
|---|---|---|
| Repository chứa mã sản phẩm | Classification theo giá trị IP và ảnh hưởng bảo mật | Chủ repo duyệt CONFIDENTIAL nếu phù hợp, quyền theo nhóm |
| Credential production | Finding mức nghiêm trọng cao | Revoke/rotate, tách secret manager, xử lý lịch sử/bản sao |
| Fixture khách thật | Dữ liệu cá nhân dùng ngoài mục đích | Thay bằng JSON giả có Unicode tương đương, rà soát nơi sao chép |
| CI artifact cả workspace | Chứa source/config ngoài mục đích phát hành | Chỉ upload output đã duyệt, giới hạn quyền và TTL |
| Notebook output | Có dữ liệu đính kèm ngoài code | Xóa/sửa output theo chính sách, thay dữ liệu tổng hợp/giả |
| Đối tác muốn toàn repo | Yêu cầu chia sẻ quá rộng | Cung cấp API contract và dữ liệu giả theo thỏa thuận |
| Công cụ AI | Có thể tạo luồng nhận source mới | Đánh giá công cụ, giới hạn context, loại thông tin nhạy cảm |

**Ví dụ fixture giả tái hiện Unicode:**

~~~json
{
  "order_id": "DEMO_UNICODE_001",
  "customer": {
    "display_name": "Người dùng thử Ánh",
    "shipping_note": "Tầng 2 - cửa bên trái - thử ký tự đ/Đ, ă/Ă"
  },
  "status": "TEST_ONLY"
}
~~~

Giá trị này được tạo cho kiểm thử, không lấy từ khách hàng thật. Bài test có thể kiểm tra chuẩn hóa, encoding, giới hạn byte và rendering bằng dữ liệu giả tương ứng.

**Kịch bản kiểm thử mẫu:**

~~~text
GIVEN a controlled fake credential marker is committed in test
WHEN  pull request secret check executes
THEN  finding is raised and merge policy is enforced

GIVEN release artifact is built
WHEN  artifact contents are inspected
THEN  no environment secrets, raw customer fixtures or workspace dump exist

GIVEN external_vendor requests repository source
WHEN  distribution authorization runs
THEN  access is denied unless scope, purpose and approval are verified
~~~

Học viên cần chỉ rõ **bằng chứng** như kết quả scan, lịch sử phân quyền, cấu hình CI, danh sách file artifact, biên bản review và kết quả revoke/rotate (không ghi giá trị secret).

## 23. Checklist cho Source code classification

- [ ] Có inventory repository, branch, commit history, PR, CI, artifact, mirror, backup và bản sao liên quan.
- [ ] Mỗi repository/asset có owner, classification, purpose, recipient và trạng thái review.
- [ ] Đã phân biệt **độ nhạy của mã** với **secret, PII và dữ liệu thật trong mã**.
- [ ] Đã kiểm tra cả code, comment, doc, config, SQL seed, notebook, screenshot và test fixture.
- [ ] Có đánh giá tác động của lộ IP, bị sửa source và rủi ro security/privacy cho người dùng.
- [ ] Secret có hiệu lực không được giữ trong source; có cơ chế quản lý, thu hồi/luân chuyển phù hợp.
- [ ] Dữ liệu thử ưu tiên synthetic; ngoại lệ production có mục đích, quyền và thời hạn.
- [ ] Secret scanning và data discovery được áp dụng theo đường commit, PR, lịch sử/import và release phù hợp.
- [ ] Kết quả quét có owner, xử lý false positive/negative và ngoại lệ giới hạn.
- [ ] Repo, branch, CI runner, secret store và registry có quyền theo least privilege.
- [ ] Artifact, log, cache, debug bundle và source map được kiểm tra trước khi chia sẻ/phát hành.
- [ ] Open-source review kiểm tra license, quyền sở hữu, dữ liệu cá nhân, secret và phạm vi công bố.
- [ ] Quyết định chia sẻ cho đối tác hoặc công cụ AI dựa trên purpose, trường/file tối thiểu và điều kiện thực tế.
- [ ] Có chính sách retention, xóa, thu hồi quyền, xử lý bản sao và restore phù hợp.
- [ ] Sự cố lộ secret không được đóng chỉ vì sửa file ở HEAD; có bằng chứng xử lý hiệu lực và phơi lộ.
- [ ] Có kiểm thử kiểm soát PR, CI, export, log, artifact, fixture và offboarding.
- [ ] Có review trigger khi thay classification, mục đích, recipient, AI tool, CI, quyền hoặc hình thức phát hành.

**Ghi nhớ:** **Source code classification** không chỉ là gắn nhãn repository **PUBLIC/INTERNAL/CONFIDENTIAL**. Nó còn là kiểm soát **dữ liệu và bí mật vô tình đi cùng mã nguồn** qua commit history, CI/CD, artifact, log, bản sao, công cụ AI và đối tác. Chính sách tốt bảo vệ tài sản mã theo mức tác động, **loại bỏ secret và dữ liệu thật không cần thiết**, giới hạn quyền/chia sẻ, thực thi retention và xử lý bản sao, rồi dùng kiểm thử và bằng chứng để xác minh hiệu lực.
