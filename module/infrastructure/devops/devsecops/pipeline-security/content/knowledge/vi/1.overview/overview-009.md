# Trình tự học từ mô hình đe dọa đến kiểm chứng biện pháp bảo vệ

## Mục tiêu và phạm vi

Bài học này trình bày cách xây dựng năng lực bảo vệ pipeline CI/CD theo một trình tự có thể kiểm chứng: hiểu pipeline và tài sản cần bảo vệ, lập mô hình đe dọa, chuyển từng rủi ro thành yêu cầu bảo mật, triển khai kiểm soát, rồi kiểm tra bằng bằng chứng kỹ thuật và kiểm toán triển khai.

Phạm vi thuộc module **DEVSECOPS_PIPELINE_SECURITY**. Nội dung bao quát ranh giới tin cậy từ mã nguồn và định nghĩa workflow đến danh tính thực thi, runner, dependency, secret, artifact và môi trường phát hành. Mục tiêu là bảo vệ tính bí mật, tính toàn vẹn, tính sẵn sàng và khả năng truy vết của toàn bộ chuỗi cung ứng phần mềm.

Sau khi học, người học có thể:

- Vẽ luồng dữ liệu và xác định ranh giới tin cậy của một pipeline thực tế.
- Mô tả tài sản, tác nhân, điểm vào và đường tấn công có ý nghĩa với pipeline.
- Ưu tiên rủi ro dựa trên tác động và khả năng khai thác trong bối cảnh cụ thể.
- Ánh xạ rủi ro thành yêu cầu và kiểm soát ở đúng lớp của pipeline.
- Thiết kế security gate có tiêu chí rõ ràng, có thể kiểm tra và có cơ chế xử lý ngoại lệ.
- Xác minh nguồn gốc, tính toàn vẹn của artifact trước khi triển khai.
- Thu thập bằng chứng để chứng minh kiểm soát hoạt động, thay vì chỉ dựa vào cấu hình hoặc trạng thái pipeline màu xanh.

## 1. Bắt đầu bằng việc hiểu pipeline

Mô hình đe dọa chỉ hữu ích khi mô tả đúng hệ thống đang vận hành. Trước khi chọn công cụ quét hoặc thêm một bước kiểm tra, hãy lập bản đồ pipeline từ lúc thay đổi mã được đề xuất cho đến khi phần mềm được triển khai.

Một luồng điển hình có thể gồm:

1. Nhà phát triển tạo commit hoặc pull request.
2. Nền tảng quản lý mã nhận sự kiện và đánh giá chính sách nhánh.
3. Bộ điều phối đọc workflow và quyết định job nào được chạy.
4. Runner lấy mã, cài dependency, biên dịch và chạy kiểm thử.
5. Các bước kiểm tra phân tích mã, cấu hình, dependency và image.
6. Pipeline đóng gói artifact, tạo metadata hoặc attestation và đẩy lên registry.
7. Quy trình phát hành phê duyệt phiên bản, xác minh artifact và triển khai vào môi trường đích.
8. Hệ thống ghi log, lưu bằng chứng và hỗ trợ truy vết khi có sự cố.

Không nên coi các bước trên là một vùng tin cậy duy nhất. Mỗi lần dữ liệu, quyền hoặc kết quả được chuyển từ một thành phần sang thành phần khác đều có thể tạo ra ranh giới cần bảo vệ.

### 1.1. Lập danh mục tài sản

Ghi rõ tài sản nào có giá trị và hậu quả nếu tài sản đó bị đọc, sửa, thay thế hoặc làm gián đoạn.

| Tài sản | Giá trị cần bảo vệ | Ví dụ hậu quả khi bị xâm phạm |
|---|---|---|
| Mã nguồn và lịch sử commit | Tính toàn vẹn, quyền sở hữu | Chèn mã độc hoặc thay đổi trái phép |
| Workflow và cấu hình pipeline | Tính toàn vẹn, quyền thực thi | Tự cấp quyền cao hoặc bỏ qua kiểm tra |
| Danh tính và token của job | Quyền truy cập, thời hạn, phạm vi | Đọc repository khác hoặc phát hành trái phép |
| Runner và môi trường build | Cô lập, tính toàn vẹn | Job độc hại chiếm runner hoặc lấy dữ liệu của job khác |
| Dependency và công cụ build | Tính xác thực, tính toàn vẹn | Cài gói bị thay thế hoặc mã độc trong chuỗi cung ứng |
| Secret và khóa ký | Tính bí mật, quyền sử dụng | Lộ thông tin đăng nhập hoặc giả mạo chữ ký |
| Artifact và metadata build | Tính toàn vẹn, nguồn gốc | Phát hành binary khác với binary đã kiểm tra |
| Registry và môi trường triển khai | Quyền ghi, quyền triển khai | Thay thế gói hoặc triển khai phiên bản chưa được duyệt |
| Log và bằng chứng kiểm toán | Tính đầy đủ, chống sửa đổi | Không thể xác định ai đã làm gì và khi nào |

Danh mục cần chỉ ra chủ sở hữu, nơi lưu trữ, thời gian lưu giữ, quyền đọc/ghi và các hệ thống phụ thuộc. Ví dụ, một token có thể được tạo bởi nền tảng CI nhưng lại có quyền truy cập registry; khi đó cả nơi phát hành token lẫn registry đều thuộc phạm vi mô hình.

### 1.2. Vẽ luồng dữ liệu và ranh giới tin cậy

Trên sơ đồ, thể hiện ít nhất:

- **Thành phần:** kho mã, hệ thống CI, runner, kho dependency, secret manager, registry, hệ thống phê duyệt và môi trường triển khai.
- **Luồng dữ liệu:** commit, tham số workflow, dependency, secret, log, artifact, chữ ký và attestation.
- **Danh tính:** người dùng, service account, job token, workload identity và tài khoản triển khai.
- **Ranh giới:** từ Internet vào nền tảng mã; từ pull request vào runner; giữa job và runner; từ runner đến registry; giữa pipeline build và pipeline deploy; giữa môi trường staging và production.
- **Điểm quyết định:** ai có quyền phê duyệt, cấp token, ghi artifact, ký bản dựng và triển khai.

Một sơ đồ tối giản có thể biểu diễn như sau:

```mermaid
flowchart LR
    Dev["Nhà phát triển"] --> Repo["Kho mã và review"]
    Repo --> CI["Bộ điều phối CI và workflow"]
    CI --> Runner["Runner cô lập"]
    Runner --> Deps["Kho dependency"]
    Runner --> Scan["Kiểm tra bảo mật"]
    Runner --> Build["Build và đóng gói"]
    Build --> Attest["Metadata và attestation"]
    Attest --> Registry["Artifact registry"]
    Registry --> Gate["Phê duyệt và xác minh"]
    Gate --> Deploy["Môi trường triển khai"]
    CI --> Logs["Log và audit"]
    Runner --> Logs
    Gate --> Logs
```

Sơ đồ này là điểm bắt đầu, không phải bản thiết kế triển khai hoàn chỉnh. Bổ sung các đường truyền secret, token, cache, artifact trung gian và kết nối mạng thực tế. Đặc biệt, đánh dấu luồng nào chứa dữ liệu do người dùng bên ngoài kiểm soát, chẳng hạn nội dung pull request, tên nhánh, tiêu đề commit hoặc tham số build.

## 2. Xây dựng mô hình đe dọa

Mô hình đe dọa trả lời bốn câu hỏi: cần bảo vệ gì, ai có thể tác động, họ có thể đi vào bằng đường nào và điều gì xảy ra nếu kiểm soát thất bại.

### 2.1. Xác định tác nhân và giả định

Các tác nhân có thể gồm:

- Người dùng bên ngoài tạo pull request hoặc issue chứa dữ liệu được đưa vào workflow.
- Tài khoản nhà phát triển bị chiếm quyền.
- Người có quyền ghi mã nhưng không có quyền phát hành.
- Dependency hoặc action bên thứ ba bị xâm phạm.
- Job độc hại chạy trên runner dùng chung hoặc runner tự quản lý.
- Người vận hành có quyền thay đổi cấu hình CI, registry hoặc môi trường triển khai.
- Kẻ tấn công đã lấy được token hoặc secret từ log, cache hay máy build.

Ghi rõ giả định của mô hình. Ví dụ: runner có được tái sử dụng giữa các job không; pull request từ fork có được chạy với secret không; token có thời hạn bao lâu; artifact có thể bị ghi đè không; người phê duyệt có thể tự phê duyệt thay đổi của mình không. Giả định sai thường làm mô hình bỏ sót đường tấn công quan trọng.

### 2.2. Tìm điểm vào và đường tấn công

Điểm vào không chỉ là giao diện đăng nhập. Với pipeline, chúng còn bao gồm:

- Sự kiện kích hoạt workflow và các trường dữ liệu do sự kiện cung cấp.
- Tệp workflow, script build, Dockerfile, Makefile và cấu hình IaC.
- Action, plugin, image, package và script cài đặt từ bên ngoài.
- Cache, workspace, volume và thư mục dùng chung giữa các job.
- Token, secret, biến môi trường và thông tin xác thực cloud.
- API của registry, kho lưu trữ artifact và hệ thống triển khai.
- Quyền phê duyệt, quy tắc bảo vệ nhánh và quy tắc bảo vệ môi trường.

Hãy lần theo một đường tấn công từ điểm vào đến tài sản đích. Ví dụ: dữ liệu pull request được nội suy vào lệnh shell; lệnh bị thao túng; job đọc được token có quyền ghi package; token được dùng để thay thế artifact. Mô hình phải ghi nhận cả điều kiện cần thiết, quyền mà job có và bằng chứng có thể phát hiện hành vi đó.

### 2.3. Phân loại mối đe dọa

Có thể dùng STRIDE như một danh sách gợi ý, kết hợp với phân tích luồng dữ liệu và quyền thực tế:

| Nhóm | Câu hỏi dành cho pipeline | Ví dụ |
|---|---|---|
| Giả mạo danh tính (Spoofing) | Thành phần có thể giả danh người, job hoặc nguồn build không? | Job dùng credential của service account khác |
| Sửa đổi (Tampering) | Mã, workflow, dependency hoặc artifact có thể bị thay đổi không? | Artifact bị thay thế sau bước kiểm thử |
| Chối bỏ (Repudiation) | Có thể chứng minh ai kích hoạt, phê duyệt và triển khai không? | Thiếu log liên kết commit với lần deploy |
| Lộ thông tin (Information Disclosure) | Secret, token hoặc dữ liệu nội bộ có thể thoát ra không? | Secret xuất hiện trong log hoặc cache |
| Từ chối dịch vụ (Denial of Service) | Một job có thể làm cạn runner, quota hoặc registry không? | Workflow tạo nhiều job hoặc tải dữ liệu không giới hạn |
| Leo thang đặc quyền (Elevation of Privilege) | Job có thể lấy quyền cao hơn quyền cần thiết không? | Job kiểm thử có token phát hành production |

Không cần ép mọi rủi ro vào một nhãn. Một tình huống có thể đồng thời liên quan đến sửa đổi, lộ thông tin và leo thang đặc quyền.

### 2.4. Viết kịch bản đe dọa có thể kiểm tra

Mỗi kịch bản nên có cấu trúc:

- **Tài sản đích:** thứ cần bảo vệ.
- **Điều kiện ban đầu:** quyền và trạng thái cần có.
- **Đường tấn công:** các bước có thể dẫn đến xâm phạm.
- **Tác động:** hậu quả với mã, artifact, secret hoặc môi trường.
- **Kiểm soát hiện có:** biện pháp đang được dùng.
- **Bằng chứng cần có:** dữ liệu chứng minh kiểm soát thực sự hoạt động.

Ví dụ:

| Kịch bản | Đường tấn công | Tác động | Câu hỏi kiểm chứng |
|---|---|---|---|
| Workflow bị sửa để lấy quyền cao | Thay đổi workflow qua pull request và kích hoạt job có quyền ghi | Phát hành gói trái phép | Thay đổi workflow có bắt buộc review? Quyền job có bị giới hạn? |
| Dependency bị thay thế | Phiên bản hoặc nguồn package thay đổi giữa hai lần build | Build chứa mã không mong muốn | Lockfile và checksum có được xác minh? |
| Runner lưu lại dữ liệu | Job không tin cậy ghi dữ liệu vào workspace hoặc cache dùng chung | Job sau đọc được token hoặc mã nội bộ | Runner có được hủy hoặc làm sạch sau job? |
| Secret bị lộ | Job in biến môi trường hoặc gửi dữ liệu ra mạng | Mất quyền truy cập cloud hoặc registry | Secret có được cấp theo job và có thể thu hồi? |
| Artifact bị tráo | Artifact khác được đưa vào bước deploy | Mã chưa kiểm tra được phát hành | Deploy có xác minh digest và attestation? |

### 2.5. Ưu tiên rủi ro

Đánh giá tối thiểu hai chiều:

- **Tác động:** mức thiệt hại nếu kịch bản thành công, xét đến phạm vi hệ thống, dữ liệu, khách hàng và khả năng khôi phục.
- **Khả năng xảy ra:** mức độ dễ tiếp cận điểm vào, độ phức tạp khai thác, quyền sẵn có và mức phơi bày của thành phần.

Có thể dùng ma trận định tính thấp / trung bình / cao để thống nhất thứ tự xử lý. Ghi rõ lý do và giả định cho từng đánh giá; không coi một điểm số đơn lẻ là sự thật khách quan. Các đường tấn công có thể dẫn tới quyền phát hành production, lộ khóa ký hoặc thay thế artifact thường cần được ưu tiên cao vì phạm vi ảnh hưởng rộng.

## 3. Chuyển rủi ro thành yêu cầu bảo mật

Một rủi ro chỉ trở thành công việc kỹ thuật khi có yêu cầu và tiêu chí chấp nhận. Viết yêu cầu theo kết quả mong muốn, có thể quan sát và kiểm tra được.

| Mục tiêu | Yêu cầu có thể kiểm chứng |
|---|---|
| Giảm quyền | Mỗi job chỉ nhận quyền đọc/ghi cần cho nhiệm vụ; quyền phát hành chỉ xuất hiện ở job phát hành |
| Cô lập thực thi | Job không tin cậy không thể đọc workspace, secret hoặc credential của job khác |
| Bảo vệ nguồn | Thay đổi workflow và cấu hình nhạy cảm phải được review theo chính sách |
| Kiểm soát dependency | Dependency được khóa phiên bản, xác định nguồn và kiểm tra theo chính sách |
| Bảo vệ secret | Secret chỉ được cấp cho job và môi trường cần thiết, có thời hạn và có thể thu hồi |
| Bảo đảm artifact | Artifact có digest bất biến, nguồn build và bằng chứng xác thực có thể kiểm tra |
| Ngăn phát hành sai | Deploy chỉ chấp nhận artifact đã vượt qua gate và thỏa chính sách provenance |
| Truy vết | Có thể liên kết commit, workflow, danh tính, lần build, artifact và lần triển khai |

Mỗi yêu cầu nên có chủ sở hữu, phạm vi áp dụng, cách kiểm tra, bằng chứng lưu lại và cách xử lý khi không đạt. Nếu không thể xác định bằng chứng nào chứng minh yêu cầu đã được đáp ứng, yêu cầu đó chưa đủ cụ thể.

## 4. Bảo vệ từng lớp của pipeline

### 4.1. Mã nguồn và định nghĩa workflow

Workflow là mã có quyền điều khiển môi trường build. Người có quyền sửa workflow có thể thay đổi lệnh chạy, quyền token, nơi gửi dữ liệu và điều kiện phát hành.

Các biện pháp chính:

- Bảo vệ nhánh chính bằng review bắt buộc, kiểm tra trạng thái và quy tắc từ chối force push.
- Dùng CODEOWNERS hoặc cơ chế tương đương để yêu cầu người có trách nhiệm xem xét thay đổi ở workflow, script build, cấu hình triển khai và chính sách bảo mật.
- Kiểm tra thay đổi quyền, secret, runner, action và điều kiện kích hoạt như một phần của review.
- Khai báo quyền mặc định ở mức tối thiểu; cấp quyền ghi hoặc quyền phát hành riêng cho job thực sự cần.
- Khóa action, plugin và image bên ngoài bằng phiên bản bất biến hoặc commit digest đáng tin cậy; cập nhật có review.
- Tắt việc lưu credential không cần thiết sau bước checkout nếu nền tảng hỗ trợ.
- Không đưa dữ liệu pull request không tin cậy trực tiếp vào lệnh shell hoặc biểu thức có thể thực thi.
- Không cấp secret phát hành cho workflow chạy từ fork hoặc ngữ cảnh chưa được tin cậy.
- Tách workflow kiểm thử mã không tin cậy khỏi workflow phát hành có quyền cao.

Một lỗi phổ biến là nội suy trực tiếp tên nhánh, tiêu đề pull request hoặc nội dung commit vào chuỗi lệnh. Dữ liệu đó phải được coi là đầu vào không tin cậy. Ưu tiên truyền qua biến môi trường đã được xử lý phù hợp, kiểm tra định dạng và tránh ghép thành câu lệnh shell. Với dữ liệu phức tạp, dùng tham số hoặc tệp đầu vào có cấu trúc thay vì tạo lệnh động.

### 4.2. Danh tính, token và quyền của job

Không dùng một credential dài hạn, quyền rộng cho mọi job. Quyền nên gắn với danh tính của job, phạm vi repository hoặc tài nguyên cần truy cập, và thời gian thực thi.

- Dùng token ngắn hạn do nền tảng hoặc nhà cung cấp danh tính cấp khi có thể.
- Ưu tiên workload identity / OIDC để đổi danh tính job lấy credential cloud ngắn hạn, thay cho lưu khóa cloud lâu dài trong secret.
- Giới hạn audience, subject, repository, nhánh, môi trường và điều kiện phát hành trong chính sách tin cậy của nhà cung cấp.
- Tách danh tính build, ký artifact và triển khai. Một job build thông thường không nên có quyền triển khai production.
- Thu hồi hoặc hết hạn credential sau job; không ghi token vào artifact, cache hay log.
- Rà soát quyền định kỳ và kiểm tra cả quyền kế thừa từ tổ chức, project, runner group và service account.

Cần kiểm tra quyền thực tế được cấp cho job, không chỉ đọc cấu hình mong muốn. Một quyền mặc định từ cấp tổ chức có thể làm phạm vi quyền rộng hơn cấu hình cục bộ.

### 4.3. Runner và môi trường build

Runner thực thi mã từ repository và dependency. Vì vậy, runner là một ranh giới tin cậy quan trọng.

- Ưu tiên runner dùng một lần hoặc môi trường build tạm thời, được hủy sau khi job kết thúc.
- Cô lập job không tin cậy khỏi job phát hành và khỏi runner có quyền truy cập mạng nội bộ.
- Không dùng chung workspace, process, credential, Docker socket hoặc volume nhạy cảm giữa các job có mức tin cậy khác nhau.
- Làm sạch dữ liệu tạm, cache và credential; hiểu rõ cache nào có thể bị ghi bởi mã không tin cậy.
- Cập nhật hệ điều hành, image runner, compiler và công cụ build; chỉ cài thành phần cần thiết.
- Hạn chế quyền quản trị trên runner; không chạy job thông thường với quyền root nếu không cần.
- Giới hạn kết nối mạng đi ra theo nhu cầu. Ghi nhận và điều tra các kết nối bất thường.
- Với self-hosted runner, phân tách nhóm runner theo mức tin cậy và quyền truy cập; không nhận job từ nguồn không tin cậy trên runner có quyền truy cập hệ thống nội bộ.

Kiểm tra sau job cần xác minh runner đã được hủy hoặc làm sạch đúng cách. Chỉ xóa thư mục checkout không đủ nếu tiến trình nền, credential, container hoặc cache còn tồn tại.

### 4.4. Dependency và công cụ build

Dependency là một phần của mã được thực thi trong quá trình build. Bảo vệ dependency cần kiểm soát cả danh tính gói, phiên bản, nguồn tải và thời điểm cập nhật.

- Dùng lockfile và chế độ cài đặt tái lập để hạn chế việc tự chọn phiên bản mới ngoài dự kiến.
- Ưu tiên phiên bản cụ thể và checksum hoặc digest khi hệ sinh thái hỗ trợ.
- Giới hạn registry và nguồn package được phép; tránh cấu hình fallback sang nguồn không xác định.
- Quét lỗ hổng dependency và theo dõi thông báo bảo mật sau khi đã phát hành.
- Dùng SBOM để liệt kê thành phần của artifact, phiên bản và quan hệ dependency.
- Kiểm tra script cài đặt và plugin có khả năng thực thi mã trong quá trình resolve hoặc build.
- Cập nhật dependency qua pull request có review, kiểm thử và khả năng rollback.
- Lưu lại phiên bản compiler, base image, action và công cụ đóng gói để có thể tái dựng hoặc điều tra.

Quét lỗ hổng không chứng minh dependency là an toàn tuyệt đối. Nó giúp nhận diện vấn đề đã biết. Kiểm soát nguồn, tính toàn vẹn, quyền thực thi và khả năng truy vết vẫn cần được áp dụng.

### 4.5. Secret và dữ liệu nhạy cảm

Secret bao gồm token, mật khẩu, khóa API, chứng thư, khóa ký và credential cloud. Việc che giá trị trong giao diện log không thay thế cho kiểm soát quyền.

- Lưu secret trong secret manager hoặc kho bí mật do nền tảng quản lý; không commit vào repository hoặc đóng gói trong image.
- Chỉ cấp secret cho job và môi trường cần sử dụng; giới hạn quyền đọc và thời gian tồn tại.
- Không cấp secret production cho job chạy trên mã chưa được tin cậy.
- Tránh truyền secret qua tham số dòng lệnh, URL, output hoặc artifact.
- Không in toàn bộ môi trường; không bật chế độ debug có thể tiết lộ biến nhạy cảm.
- Dùng OIDC hoặc credential ngắn hạn thay cho secret tĩnh khi hệ thống đích hỗ trợ.
- Quét secret trong lịch sử mã và pull request; khi phát hiện lộ lọt, thu hồi và xoay vòng credential ngay.
- Ghi nhận danh tính đã sử dụng secret và tài nguyên được truy cập, nhưng không ghi giá trị secret vào log.

Coi secret đã bị lộ nếu nó xuất hiện trong log, artifact, cache, ticket hoặc bản ghi chia sẻ, kể cả khi sau đó nội dung bị xóa. Xử lý sự cố phải bắt đầu bằng thu hồi credential và đánh giá phạm vi truy cập, sau đó mới làm sạch bản lưu.

### 4.6. Artifact, provenance và chữ ký

Artifact là kết quả được đưa qua ranh giới từ build sang phát hành. Cần chứng minh artifact nào được tạo ra, từ mã nào, bằng workflow nào và đã vượt qua những kiểm tra nào.

- Tạo digest mật mã cho artifact và dùng digest để tham chiếu phiên bản bất biến.
- Lưu metadata liên kết commit, repository, workflow, lần chạy, builder, dependency và thời điểm build.
- Tạo provenance hoặc attestation bằng cơ chế có thể xác minh; bảo vệ danh tính và khóa ký.
- Ký artifact hoặc attestation bằng khóa được quản lý an toàn; giới hạn ai hoặc workload nào có quyền ký.
- Lưu artifact trong registry có kiểm soát quyền ghi, khả năng kiểm toán và chính sách lưu giữ.
- Không ghi đè tag phát hành đã công bố; tag chỉ là nhãn, digest mới là định danh nội dung.
- Thúc đẩy cùng một artifact đã kiểm tra qua các môi trường thay vì build lại một bản khác cho production.
- Ở bước deploy, xác minh chữ ký, digest, nguồn build, workflow và chính sách provenance trước khi cho phép triển khai.

Chữ ký chỉ chứng minh dữ liệu được ký bởi một khóa nhất định và chưa bị thay đổi sau khi ký. Nó không tự chứng minh mã nguồn an toàn hoặc builder đáng tin cậy. Vì vậy, chính sách xác minh cần kiểm tra cả danh tính signer, nguồn repository, workflow được phép, commit, môi trường build và kết quả gate.

### 4.7. Security gate

Security gate là điểm quyết định có điều kiện rõ ràng. Mỗi gate cần xác định đầu vào, chính sách, ngưỡng đạt, người sở hữu và bằng chứng.

Các gate thường gặp:

| Gate | Nội dung kiểm tra | Ví dụ điều kiện chặn |
|---|---|---|
| Review nguồn | Nhánh, người phê duyệt, thay đổi workflow | Thiếu review bắt buộc hoặc vi phạm chính sách nhánh |
| Secret scanning | Secret trong thay đổi hoặc lịch sử được quét | Phát hiện credential chưa được xử lý |
| SAST | Mẫu lỗi bảo mật trong mã nguồn | Lỗi nghiêm trọng vượt ngưỡng đã định |
| Dependency scanning | Lỗ hổng và chính sách gói | Dependency bị cấm hoặc rủi ro vượt ngưỡng |
| IaC / container scanning | Cấu hình cloud, image và quyền | Cấu hình mở công khai hoặc image có lỗi nghiêm trọng |
| Kiểm thử | Unit, integration, security test | Kiểm thử bắt buộc thất bại |
| Artifact policy | Digest, chữ ký, provenance, SBOM | Thiếu bằng chứng hoặc nguồn build không được phép |
| Deploy policy | Phê duyệt, môi trường, danh tính | Không đủ phê duyệt hoặc artifact không hợp lệ |

Đặt ngưỡng theo rủi ro và khả năng xử lý. Không nên tạo quá nhiều cảnh báo không có người sở hữu vì chúng làm giảm độ tin cậy của gate. Với ngoại lệ, yêu cầu lý do, phạm vi, người chấp thuận, biện pháp bù trừ và ngày hết hạn. Ngoại lệ phải có thể kiểm toán và tự hết hiệu lực; không biến thành một đường bỏ qua vĩnh viễn.

## 5. Kiểm chứng kiểm soát bằng thử nghiệm và bằng chứng

Sau khi triển khai kiểm soát, cần chứng minh chúng ngăn được đường tấn công đã mô hình hóa. Có ba mức bằng chứng:

1. **Bằng chứng cấu hình:** chính sách, quyền job, branch protection, cấu hình runner và registry.
2. **Bằng chứng vận hành:** log job, kết quả scan, audit event, chữ ký và attestation.
3. **Bằng chứng thử nghiệm:** tình huống kiểm thử chứng minh hành vi bị chặn hoặc được phát hiện như dự kiến.

Cấu hình đúng là cần thiết nhưng chưa đủ. Ví dụ, cấu hình khai báo quyền chỉ đọc không chứng minh token thực tế không có quyền ghi nếu quyền được kế thừa từ cấp cao hơn.

### 5.1. Lập ma trận truy vết rủi ro – kiểm soát – bằng chứng

| Rủi ro | Kiểm soát | Cách kiểm tra | Bằng chứng đạt |
|---|---|---|---|
| Pull request không tin cậy lấy secret | Tách workflow, không cấp secret cho ngữ cảnh không tin cậy | Tạo pull request thử nghiệm từ fork và quan sát quyền job | Job không nhận secret; truy cập bị từ chối |
| Job có quyền vượt nhu cầu | Quyền tối thiểu và token ngắn hạn | Kiểm tra quyền token trong job và thử thao tác ngoài phạm vi | Thao tác bị từ chối; quyền được ghi nhận |
| Runner giữ dữ liệu giữa job | Runner tạm thời, làm sạch workspace và cache | Chạy job kiểm tra dấu vết sau job trước | Job tiếp theo không đọc được dữ liệu cũ |
| Dependency bị thay đổi | Lockfile, checksum, registry được phép | Thay phiên bản hoặc checksum trong môi trường thử | Build thất bại hoặc cảnh báo được tạo theo chính sách |
| Artifact bị thay thế | Digest bất biến và xác minh chữ ký | Thay một byte hoặc dùng digest khác trước deploy | Bước xác minh từ chối artifact |
| Deploy không có phê duyệt | Environment gate và audit | Thử deploy khi thiếu người phê duyệt | Deploy bị chặn và sự kiện được ghi lại |

Mỗi kiểm tra cần chạy trong môi trường thử nghiệm an toàn, có dữ liệu giả và quyền giới hạn. Không thực hiện thử nghiệm phá hoại trên production hoặc dùng secret thật để chứng minh khả năng rò rỉ.

### 5.2. Kiểm tra theo chiều âm

Một pipeline an toàn phải từ chối hành động không hợp lệ. Hãy chủ động kiểm tra các trường hợp thất bại:

- Workflow bị thay đổi nhưng thiếu review bắt buộc.
- Job kiểm thử cố truy cập registry phát hành.
- Pull request từ fork cố gọi bước cần secret.
- Dependency không nằm trong lockfile hoặc đến từ registry ngoài chính sách.
- Artifact có digest không khớp.
- Attestation thiếu builder hoặc repository được phép.
- Chữ ký được tạo bởi danh tính không được tin cậy.
- Người không có quyền cố phê duyệt hoặc triển khai.
- Job cố truy cập tài nguyên mạng ngoài danh sách cho phép.

Kết quả mong muốn cần được định nghĩa trước: chặn job, từ chối token, từ chối deploy, tạo cảnh báo hay mở sự cố. Một kiểm tra chỉ tạo log nhưng vẫn cho phép hành động nguy hiểm không được tính là gate chặn.

### 5.3. Ví dụ cấu hình quyền tối thiểu

Ví dụ sau minh họa một job kiểm thử theo phong cách GitHub Actions. Đây là đoạn tham khảo để đọc và thảo luận; thay action placeholder bằng commit SHA đã được tổ chức xác minh, đồng thời điều chỉnh tên lệnh theo repository thực tế.

```yaml
name: verify-pull-request

on:
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<VERIFIED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Run tests
        run: ./scripts/test.sh
```

Các điểm cần kiểm chứng:

- Workflow chỉ nhận quyền đọc nội dung repository.
- Action được ghim vào commit SHA đã xác minh thay vì tham chiếu nhánh hoặc tag có thể thay đổi.
- Credential checkout không được lưu lại sau bước lấy mã.
- Job kiểm thử không nhận secret phát hành.
- Runner được cô lập và không chia sẻ dữ liệu nhạy cảm với job khác.

Một workflow phát hành riêng có thể cần quyền định danh workload để lấy credential ngắn hạn. Chỉ cấp quyền đó trong job deploy hoặc ký artifact có nhu cầu, giới hạn điều kiện tin cậy ở phía nhà cung cấp cloud, và yêu cầu phê duyệt môi trường trước khi cấp quyền triển khai. Không sao chép quyền phát hành vào workflow kiểm thử thông thường.

### 5.4. Xác minh chuỗi nguồn gốc trước deploy

Một quy trình xác minh artifact có thể thực hiện theo thứ tự:

1. Nhận digest artifact từ registry hoặc manifest phát hành đã được phê duyệt.
2. Tải attestation và xác minh chữ ký bằng trust root đã cấu hình.
3. Kiểm tra signer hoặc builder có thuộc danh sách tin cậy.
4. Kiểm tra repository, commit và workflow nằm trong chính sách phát hành.
5. Kiểm tra artifact digest trong attestation trùng với digest sẽ triển khai.
6. Kiểm tra kết quả gate, SBOM và các chính sách dependency cần thiết.
7. Kiểm tra phê duyệt, môi trường đích và danh tính triển khai.
8. Ghi lại quyết định, bằng chứng và định danh phiên bản đã triển khai.

Nếu bất kỳ bước bắt buộc nào thất bại, quy trình phải từ chối deploy hoặc chuyển sang luồng xử lý ngoại lệ đã được phê duyệt. Không tự động bỏ qua xác minh chỉ vì registry có tag mang tên release hoặc vì lần build trước đã thành công.

## 6. Kiểm toán bước triển khai và khả năng truy vết

Bảo vệ pipeline chưa kết thúc khi build thành công. Bước triển khai có quyền tác động trực tiếp đến môi trường vận hành nên cần chính sách và bằng chứng riêng.

Một bản ghi triển khai nên liên kết được:

- Người hoặc hệ thống khởi tạo yêu cầu phát hành.
- Người phê duyệt và thời điểm phê duyệt.
- Repository, commit và phiên bản workflow.
- Danh tính builder và lần chạy CI.
- Artifact digest, chữ ký, provenance và SBOM.
- Kết quả security gate và các ngoại lệ đã được duyệt.
- Danh tính triển khai, môi trường đích và kết quả thực thi.
- Thời điểm, trạng thái, mã tương quan và hành động rollback nếu có.

Áp dụng phân tách nhiệm vụ phù hợp: người thay đổi mã không nhất thiết có quyền tự phê duyệt và triển khai thay đổi đó. Với hệ thống có rủi ro cao, dùng phê duyệt theo môi trường, quyền triển khai riêng và chính sách chỉ cho phép artifact đã xác minh.

Log cần có khả năng truy vấn và bảo vệ khỏi sửa đổi trái phép. Đồng bộ thời gian giữa các hệ thống, giới hạn quyền xóa log và xác định thời gian lưu giữ. Tránh ghi secret hoặc dữ liệu nhạy cảm vào log. Khi có sự cố, nhóm vận hành phải có thể lần từ một deployment ngược về artifact, build, workflow, commit và thay đổi đã được review.

## 7. Quy trình học và triển khai theo từng vòng

Có thể tổ chức việc học và áp dụng thành sáu vòng. Mỗi vòng tạo ra một đầu ra để vòng sau sử dụng.

| Vòng | Việc thực hiện | Đầu ra cần lưu |
|---|---|---|
| 1. Khảo sát | Lập sơ đồ pipeline, tài sản, danh tính và luồng dữ liệu | Sơ đồ kiến trúc và danh mục tài sản |
| 2. Mô hình đe dọa | Xác định tác nhân, ranh giới, điểm vào, kịch bản và mức ưu tiên | Threat model có giả định và chủ sở hữu |
| 3. Thiết kế kiểm soát | Viết yêu cầu, chọn kiểm soát và tiêu chí chấp nhận | Ma trận rủi ro – yêu cầu – kiểm soát |
| 4. Triển khai | Cấu hình quyền, runner, dependency, secret, artifact và gate | Cấu hình được review và phiên bản hóa |
| 5. Kiểm chứng | Chạy kiểm tra dương, kiểm tra âm và thu thập bằng chứng | Kết quả test, log, scan, chữ ký và attestation |
| 6. Kiểm toán và cải tiến | Kiểm tra deployment, ngoại lệ, sự cố và thay đổi rủi ro | Hồ sơ phát hành và kế hoạch khắc phục |

Không nên hoàn thành mô hình đe dọa một lần rồi để nguyên. Mỗi thay đổi lớn về nền tảng CI, runner, registry, nhà cung cấp cloud, cách cấp token hoặc quy trình phát hành đều có thể làm thay đổi ranh giới tin cậy. Cập nhật mô hình và ma trận kiểm soát khi kiến trúc hoặc giả định thay đổi.

### 7.1. Tiêu chí hoàn thành một vòng bảo vệ

Một vòng chỉ được xem là hoàn thành khi:

- Kịch bản đe dọa có phạm vi, điều kiện và tác động rõ ràng.
- Có ít nhất một yêu cầu bảo mật tương ứng với từng rủi ro cần xử lý.
- Kiểm soát có chủ sở hữu và được cấu hình trong đúng thành phần.
- Có phép thử cho cả hành vi hợp lệ lẫn hành vi phải bị từ chối.
- Bằng chứng được lưu và liên kết với commit hoặc phiên bản cấu hình.
- Ngoại lệ có người phê duyệt, lý do, thời hạn và biện pháp bù trừ.
- Quy trình deploy xác minh đúng artifact đã được build và kiểm tra.
- Có cách phát hiện, thu hồi credential và rollback khi kiểm soát thất bại.

## 8. Những sai lầm thường gặp

**Bắt đầu bằng công cụ thay vì rủi ro.** Cài nhiều scanner không giải quyết được việc job có quyền ghi registry hoặc runner dùng chung chứa secret. Hãy xác định đường tấn công trước, sau đó chọn công cụ để kiểm soát hoặc tạo bằng chứng.

**Coi pipeline xanh là bằng chứng an toàn.** Trạng thái thành công chỉ cho biết các bước đã chạy theo logic hiện tại. Nếu workflow thiếu bước kiểm tra, bị sửa hoặc kiểm tra sai artifact, kết quả xanh không có ý nghĩa bảo đảm.

**Dùng một credential cho toàn bộ pipeline.** Khi một job bị xâm phạm, quyền rộng có thể biến sự cố nhỏ thành quyền phát hành. Tách danh tính và quyền theo nhiệm vụ, môi trường và thời hạn.

**Tin vào tag artifact.** Tag có thể bị di chuyển hoặc ghi đè. Dùng digest bất biến và xác minh attestation ở phía triển khai.

**Chỉ quét dependency tại thời điểm build.** Lỗ hổng mới có thể được công bố sau khi phát hành. Duy trì SBOM và khả năng truy vấn các artifact đã triển khai để đánh giá ảnh hưởng khi có cảnh báo mới.

**Coi che log là đủ để bảo vệ secret.** Secret có thể bị mã hóa, chia nhỏ, gửi qua mạng hoặc ghi vào artifact. Giảm quyền và không cấp secret cho job không cần thiết mới là lớp bảo vệ chính.

**Cho phép ngoại lệ không thời hạn.** Ngoại lệ không có ngày hết hạn thường trở thành cấu hình mặc định. Theo dõi chủ sở hữu và tự động yêu cầu xem xét lại khi đến hạn.

## 9. Danh sách tự kiểm tra

Trước khi đưa pipeline vào sử dụng hoặc thay đổi lớn, hãy xác nhận:

- [ ] Đã vẽ luồng từ commit đến deployment và xác định ranh giới tin cậy.
- [ ] Đã lập danh mục tài sản, danh tính, token và secret.
- [ ] Đã mô tả tác nhân, điểm vào và kịch bản đe dọa.
- [ ] Đã ghi giả định về pull request, runner, cache, token và registry.
- [ ] Workflow và cấu hình nhạy cảm có review bắt buộc.
- [ ] Quyền mặc định của job là tối thiểu; quyền cao chỉ cấp ở job cần thiết.
- [ ] Job không tin cậy không truy cập được secret hoặc runner nhạy cảm.
- [ ] Runner được cô lập, cập nhật và làm sạch sau khi chạy.
- [ ] Dependency được khóa, xác định nguồn và quét theo chính sách.
- [ ] Secret có phạm vi hẹp, thời hạn ngắn và quy trình thu hồi.
- [ ] Artifact có digest, metadata nguồn gốc và chữ ký hoặc attestation có thể xác minh.
- [ ] Security gate có ngưỡng, chủ sở hữu và cách xử lý ngoại lệ.
- [ ] Đã thử các tình huống phải bị từ chối, gồm artifact sai digest và deploy thiếu phê duyệt.
- [ ] Bước deploy xác minh đúng artifact đã được kiểm tra.
- [ ] Log và audit liên kết được commit, build, artifact, phê duyệt và deployment.

## Kết luận

Trình tự bảo vệ pipeline CI/CD bắt đầu từ việc hiểu hệ thống và các ranh giới tin cậy, tiếp tục bằng mô hình đe dọa, rồi chuyển rủi ro thành yêu cầu, kiểm soát và phép thử. Chất lượng bảo vệ được thể hiện qua khả năng ngăn hành động vượt quyền, phát hiện thay đổi trái phép, xác minh nguồn gốc artifact và truy vết quyết định triển khai. Khi mỗi kiểm soát đều gắn với một kịch bản đe dọa và có bằng chứng kiểm chứng được, pipeline trở thành một chuỗi phát hành có thể giải thích, kiểm toán và cải tiến liên tục.

