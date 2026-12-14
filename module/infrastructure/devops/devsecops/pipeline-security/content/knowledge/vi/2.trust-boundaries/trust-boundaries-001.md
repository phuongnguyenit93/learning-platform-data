# Các thành phần: kho mã, bộ điều phối, máy chạy và hệ thống đích

Trong `DEVSECOPS_PIPELINE_SECURITY`, bảo vệ pipeline CI/CD bắt đầu từ việc hiểu thành phần nào đang nắm giữ mã nguồn, thành phần nào quyết định công việc được chạy, nơi nào thực thi lệnh và hệ thống nào nhận bản phát hành. Mỗi thành phần có quyền hạn và mức độ tin cậy khác nhau. Một pipeline chỉ an toàn khi các quyền đó được giới hạn tại từng ranh giới, dữ liệu đi qua ranh giới được kiểm chứng và mọi hành động quan trọng đều có bằng chứng kiểm toán.

**Ranh giới tin cậy** là điểm mà mã, dữ liệu, danh tính hoặc quyền thực thi đi từ một miền kiểm soát sang miền khác. Ranh giới có thể nằm giữa hai hệ thống, giữa hai job, giữa workflow do người dùng khác nhau kiểm soát, hoặc giữa môi trường kiểm thử và môi trường sản xuất. Tên sản phẩm hay việc một bước nằm trong cùng một file pipeline không làm mất đi ranh giới đó.

## 1. Bốn thành phần chính và trách nhiệm của chúng

| Thành phần | Trách nhiệm | Đầu vào cần xem là chưa tin cậy | Tài sản và quyền cần bảo vệ |
|---|---|---|---|
| Kho mã nguồn (source repository) | Lưu mã ứng dụng, cấu hình build, định nghĩa workflow, nhánh, tag và lịch sử thay đổi. | Pull request, commit, workflow mới hoặc đã sửa, dependency manifest, script build và nội dung từ fork. | Tính toàn vẹn của nhánh phát hành, lịch sử thay đổi, quyền ghi mã và quyền sửa pipeline. |
| Bộ điều phối (pipeline orchestrator) | Tiếp nhận sự kiện, đánh giá điều kiện, tạo job, chọn runner, cấp danh tính hoặc thông tin xác thực và quản lý phê duyệt. | Sự kiện kích hoạt, tham số đầu vào, metadata của commit, biểu thức điều kiện và định nghĩa workflow. | Quyền gọi job, token, secret, cấu hình quyền, chính sách môi trường và quyết định triển khai. |
| Máy chạy (runner/agent) | Thực thi checkout, build, test, scan, đóng gói và lệnh triển khai theo job được giao. | Mã nguồn, script, dependency, action/plugin, image build và artifact do job trước tạo ra. | Workspace, cache, token, secret, thông tin đăng nhập registry, quyền mạng và quyền truy cập máy chủ. |
| Hệ thống đích (target system) | Tiếp nhận và vận hành phần mềm, ví dụ registry, cluster, máy chủ, tài khoản cloud hoặc môi trường production. | Artifact, manifest triển khai, lệnh deploy, cấu hình runtime và yêu cầu thay đổi trạng thái. | Dữ liệu vận hành, tài nguyên cloud, workload đang chạy, quyền quản trị và tính sẵn sàng của dịch vụ. |

Các hệ thống hỗ trợ như kho artifact, registry container, dịch vụ quản lý secret, nhà cung cấp danh tính và hệ thống lưu log cũng tạo thành miền tin cậy riêng. Chúng thường nối nhiều thành phần với nhau nên cần được đưa vào sơ đồ luồng dữ liệu và mô hình đe dọa, dù không phải là một trong bốn thành phần chính ở trên.

### Kho mã nguồn: nơi lưu cả ứng dụng lẫn chỉ thị thực thi

Kho mã không chỉ chứa mã ứng dụng. Workflow YAML, script build, file cấu hình và tham chiếu tới action hoặc plugin đều có thể quyết định lệnh nào sẽ chạy và quyền nào được sử dụng. Vì vậy, người có quyền sửa workflow có thể tác động trực tiếp đến pipeline ngay cả khi họ không có quyền truy cập production.

Các kiểm soát thường cần có gồm bảo vệ nhánh phát hành, yêu cầu review độc lập cho thay đổi nhạy cảm, giới hạn quyền ghi, kiểm tra bắt buộc trước khi merge và lưu lịch sử thay đổi. Quy tắc review cần bao phủ cả thư mục workflow, script build, file dependency và cấu hình triển khai. Nếu chỉ bảo vệ mã ứng dụng mà bỏ trống cấu hình pipeline, kẻ tấn công có thể sửa cách kiểm thử hoặc cách phát hành mà không cần thay đổi chức năng ứng dụng.

Không phải mọi commit đều có cùng mức tin cậy. Ví dụ, pull request từ fork hoặc thay đổi chưa được review có thể chứa mã và workflow do bên ngoài kiểm soát. Hệ thống cần nhận diện nguồn gốc của thay đổi trước khi cấp quyền ghi, secret hoặc runner có kết nối tới mạng nội bộ.

### Bộ điều phối: điểm quyết định ai được chạy việc gì

Bộ điều phối diễn giải sự kiện như push, pull request, tag phát hành hoặc yêu cầu triển khai. Nó quyết định workflow và job nào được chạy, runner nào nhận việc, token nào được cấp và có cần phê duyệt môi trường hay không. Một lỗi trong điều kiện kích hoạt hoặc cấu hình quyền có thể biến một sự kiện ít tin cậy thành hành động có đặc quyền.

Hãy giới hạn quyền mặc định của token ở mức tối thiểu, cấp quyền theo từng job khi nền tảng hỗ trợ, ràng buộc quyền ghi với nhánh hoặc môi trường phù hợp và tách quyền build khỏi quyền deploy. Các action, plugin hoặc thành phần mở rộng nên được ghim vào phiên bản bất biến hoặc mã tham chiếu đã xác minh; việc tự động lấy phiên bản mới nhất khiến hành vi pipeline có thể đổi mà không có thay đổi tương ứng trong kho mã.

Điều kiện kích hoạt cũng phải được xem là một phần của chính sách bảo mật. Một job deploy không nên chạy chỉ vì một workflow được kích hoạt từ bất kỳ nhánh nào. Cần kiểm tra nguồn sự kiện, nhánh hoặc tag, danh tính người yêu cầu, trạng thái kiểm tra và phê duyệt môi trường trước khi cấp quyền triển khai.

### Máy chạy: nơi mã có thể thực thi quyền được cấp

Runner thực thi mã và script, do đó phải được xem là miền có thể bị xâm nhập trong quá trình xử lý đầu vào không tin cậy. Khi job chạy, mã độc có thể đọc workspace, biến môi trường, token mà job nhìn thấy, dữ liệu cache và những tài nguyên mạng mà runner truy cập được. Quyền của runner vì thế không nên rộng hơn yêu cầu thực tế của job.

Ưu tiên runner dùng một lần hoặc môi trường thực thi được tái tạo sạch sau mỗi job. Nếu cần runner dài hạn, phải tách biệt job theo mức độ tin cậy, xóa workspace và credential sau khi chạy, kiểm soát quyền quản trị máy và giám sát thay đổi bất thường. Không dùng chung runner có quyền production cho pull request không tin cậy. Cũng cần hạn chế quyền truy cập mạng, quyền chạy container đặc quyền, socket của container engine và khả năng truy cập metadata service của cloud.

Cache và workspace là dữ liệu có thể tồn tại qua nhiều lần chạy. Nếu job ít tin cậy có thể ghi dữ liệu mà job phát hành tin cậy đọc lại, dữ liệu đó trở thành đường truyền mã độc qua ranh giới. Phải tách cache theo nhánh hoặc miền tin cậy, kiểm soát quyền ghi/đọc và tránh dùng lại workspace giữa các job có mức quyền khác nhau.

### Hệ thống đích: chỉ chấp nhận bản phát hành có căn cứ

Hệ thống đích có thể là registry lưu image, cluster Kubernetes, máy chủ ứng dụng hoặc tài khoản cloud. Đây là nơi tác động của một pipeline bị xâm nhập trở thành thay đổi vận hành thực tế. Hệ thống đích cần tự xác thực danh tính triển khai và kiểm tra điều kiện chấp nhận; không nên mặc định tin một yêu cầu chỉ vì nó đến từ runner thuộc cùng tổ chức.

Sử dụng danh tính triển khai riêng cho từng môi trường, giới hạn phạm vi tài nguyên và thời hạn credential, ưu tiên danh tính liên kết hoặc credential ngắn hạn khi có thể. Production nên có bước phê duyệt phù hợp, chính sách kiểm tra artifact và cấu hình, cùng log ghi lại người yêu cầu, danh tính thực thi, phiên bản được triển khai và kết quả. Tách quyền tạo artifact khỏi quyền đưa artifact vào production giúp giảm khả năng một job build bị chiếm quyền tự phát hành.

## 2. Nhìn pipeline như các miền tin cậy nối tiếp

Sơ đồ dưới đây mô tả luồng phổ biến. Các đường nối biểu diễn sự chuyển giao dữ liệu hoặc quyền; mỗi lần chuyển giao cần có cơ chế xác thực và kiểm chứng tương ứng.

```mermaid
flowchart LR
    Dev[Nhà phát triển / Pull request] -->|Commit và workflow| Repo[Kho mã nguồn]
    Repo -->|Sự kiện và định nghĩa job| Orch[Bộ điều phối]
    Orch -->|Job, token có giới hạn| Build[Runner build và test]
    Build -->|Artifact theo digest| Registry[Artifact registry]
    Orch -->|Job deploy được phê duyệt| Deploy[Runner triển khai]
    Registry -->|Artifact đã xác minh| Deploy
    Deploy -->|Yêu cầu triển khai có xác thực| Target[Hệ thống đích]
    Orch -.-> Audit[Log và bằng chứng kiểm toán]
    Build -.-> Audit
    Deploy -.-> Audit
```

Trong triển khai thực tế, runner build và runner deploy có thể là cùng một nhóm máy hoặc các nhóm khác nhau. Nếu dùng chung, cần chứng minh được workspace, credential, quyền mạng và trạng thái máy đã được làm sạch giữa các job. Tách runner theo nhiệm vụ và môi trường thường giúp giới hạn phạm vi ảnh hưởng khi một job bị xâm nhập.

## 3. Những lần vượt ranh giới cần kiểm soát

| Luồng chuyển giao | Rủi ro chính | Kiểm soát cần đặt tại ranh giới |
|---|---|---|
| Kho mã → Bộ điều phối | Workflow hoặc điều kiện kích hoạt bị sửa để chạy lệnh ngoài dự kiến; sự kiện từ nguồn không tin cậy được cấp quyền quá mức. | Review thay đổi workflow; kiểm tra nguồn sự kiện và ref; quyền token tối thiểu; giới hạn secret và runner theo loại sự kiện. |
| Bộ điều phối → Runner | Job nhận token, secret hoặc quyền mạng không cần thiết; runner bị chọn sai nhóm. | Nhãn và chính sách chọn runner; danh tính ngắn hạn; quyền theo job; cách ly job không tin cậy; ghi log quyết định cấp quyền. |
| Runner → Registry | Artifact bị thay thế, đẩy nhầm tag hoặc ghi đè phiên bản đã phát hành. | Quyền ghi theo repository và môi trường; tag bất biến khi phù hợp; định danh artifact bằng digest; xác minh nguồn gốc trước khi dùng. |
| Registry → Runner triển khai | Job triển khai lấy nhầm artifact hoặc artifact không có bằng chứng build đáng tin cậy. | Lấy artifact theo digest; xác minh chữ ký và provenance; kiểm tra chính sách trước khi triển khai. |
| Runner triển khai → Hệ thống đích | Credential bị lộ hoặc job có thể thay đổi tài nguyên ngoài phạm vi được duyệt. | Danh tính riêng theo môi trường; quyền tài nguyên tối thiểu; phê duyệt; kiểm tra admission/policy; audit log và khả năng rollback. |
| Các thành phần → Hệ thống log | Bằng chứng bị thiếu, bị sửa hoặc chứa secret. | Gửi log tập trung với quyền ghi hạn chế; bảo vệ tính toàn vẹn và thời hạn lưu; che dữ liệu nhạy cảm; đồng bộ danh tính và mã lần chạy. |

Mỗi ranh giới nên trả lời được năm câu hỏi: **Ai khởi tạo việc chuyển giao?** Danh tính đó được xác thực thế nào? **Quyền nào được mang qua?** Dữ liệu hoặc artifact được kiểm chứng bằng gì? **Bằng chứng nào** cho phép điều tra lại quyết định và kết quả? Nếu không trả lời được một câu hỏi, ranh giới đó chưa có kiểm soát đủ rõ.

## 4. Ví dụ: pull request không tin cậy đi vào pipeline

Giả sử một pull request từ fork đề xuất thay đổi mã và thêm một bước chạy script. Nếu bộ điều phối chạy workflow với token có quyền ghi repository, cấp secret triển khai và đặt job lên runner nội bộ, mã trong pull request có thể sử dụng những quyền đó. Vấn đề nằm ở chuỗi chuyển giao: dữ liệu do bên ngoài kiểm soát đã đi qua bộ điều phối và được thực thi trong một môi trường có đặc quyền.

Một cách xử lý an toàn hơn là phân loại nguồn sự kiện ngay khi tiếp nhận. Job kiểm tra pull request chỉ nhận quyền đọc cần thiết, không được truy cập secret và chạy trên runner cách ly không có đường tới mạng nội bộ. Các bước yêu cầu quyền ghi hoặc triển khai chỉ chạy sau khi thay đổi được review và đáp ứng điều kiện nhánh, kiểm tra, danh tính cùng phê duyệt môi trường. Nếu nền tảng có cơ chế workflow riêng cho sự kiện pull request từ fork, cần hiểu chính xác token và secret nào được cấp trong cơ chế đó thay vì dựa vào tên sự kiện.

## 5. Ví dụ: bảo vệ đường đi từ build tới production

Runner build tạo image và đẩy lên registry. Nếu job triển khai chỉ lấy tag như `latest`, một tag có thể bị ghi đè hoặc trỏ sang image khác sau khi build. Hệ thống đích khi đó không có căn cứ chắc chắn rằng image đang chạy chính là artifact đã được kiểm thử.

Pipeline nên ghi nhận digest của artifact sau khi tạo, lưu artifact trong registry với quyền ghi phù hợp và tạo bằng chứng nguồn gốc gắn với lần build, mã commit, workflow và danh tính thực thi. Job deploy lấy đúng digest, xác minh chữ ký hoặc attestation theo chính sách, rồi dùng danh tính chỉ có quyền trên môi trường đích đã được phê duyệt. Log cần liên kết mã lần chạy, digest, người phê duyệt và kết quả triển khai để có thể truy vết từ workload đang chạy về commit tạo ra nó.

## 6. Cách lập bản đồ ranh giới cho một pipeline

Khi khảo sát một pipeline cụ thể, hãy lập bản đồ theo trình tự sau:

1. **Liệt kê thành phần và chủ sở hữu.** Ghi rõ repository, orchestrator, nhóm runner, registry, secret store, identity provider, hệ thống log và từng môi trường đích. Xác định nhóm nào có thể thay đổi cấu hình hoặc cấp quyền cho mỗi thành phần.
2. **Vẽ luồng mã, dữ liệu và danh tính.** Theo dõi commit, workflow, tham số, secret, token, cache, artifact và yêu cầu deploy. Đánh dấu nơi dữ liệu được tạo, nơi được lưu, nơi được đọc lại và nơi quyền được cấp.
3. **Phân loại nguồn đầu vào.** Tách thay đổi đã review khỏi thay đổi chưa review, nhánh phát hành khỏi nhánh thử nghiệm, artifact đã xác minh khỏi artifact chưa có provenance. Ghi rõ giả định tin cậy và điều kiện chuyển trạng thái.
4. **Đối chiếu quyền tại từng ranh giới.** Kiểm tra quyền ghi repository, quyền điều phối, quyền runner, quyền registry và quyền trên hệ thống đích. Xác nhận từng job chỉ nhận đúng quyền cần thiết và credential không tồn tại lâu hơn thời gian cần dùng.
5. **Xác minh bằng chứng.** Đảm bảo có thể nối sự kiện nguồn, commit, định nghĩa workflow, danh tính runner, digest artifact, phê duyệt và hành động trên hệ thống đích qua log hoặc attestation có thể kiểm tra.
6. **Thử tình huống thất bại.** Kiểm tra pull request không tin cậy, runner bị tái sử dụng, artifact sai digest, credential hết hạn và yêu cầu deploy ngoài môi trường cho phép. Xác nhận pipeline từ chối đúng chỗ và tạo bằng chứng đủ để điều tra.

Một bản đồ ranh giới tốt cho thấy rõ điểm nào đang tin cậy ai, vì lý do gì và trong phạm vi nào. Từ đó có thể đặt security gate đúng nơi quyền được cấp hoặc dữ liệu được chấp nhận, đồng thời kiểm toán được toàn bộ đường đi từ thay đổi mã nguồn đến phần mềm đang chạy.
