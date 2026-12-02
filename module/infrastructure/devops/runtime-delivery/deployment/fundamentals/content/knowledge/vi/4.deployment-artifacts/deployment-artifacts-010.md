# Tránh sửa trực tiếp tệp hoặc cài thêm phụ thuộc trên bản đang phục vụ

Khi một ứng dụng đang phục vụ người dùng, mỗi thay đổi đối với mã nguồn, tệp thực thi hoặc dependency đều có thể làm thay đổi hành vi của phiên bản đang chạy. Sửa trực tiếp một tệp trên máy chủ, chép một bản build mới đè lên thư mục hiện tại hoặc chạy lệnh cài thêm thư viện ngay trên production có vẻ là cách xử lý nhanh, nhưng kết quả thường không còn khớp với artifact đã kiểm thử. Một máy chủ có thể chạy một trạng thái mà nhóm phát triển không thể tái tạo, kiểm tra hoặc khôi phục chính xác.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bài học này đặt nguyên tắc quản lý artifact vào đúng vòng đời triển khai: tạo một gói phát hành có thể nhận diện, kiểm thử và lưu trữ; đưa gói đó vào môi trường đích bằng quy trình có kiểm soát; sau đó thay phiên bản bằng một lần triển khai mới. Khi phát hiện lỗi, nhóm sửa mã nguồn hoặc cấu hình trong quy trình phát triển, tạo artifact mới và phát hành nó. Bản đang phục vụ không nên trở thành nơi biên tập mã nguồn hay cài đặt dependency.

## 1. Bản đang phục vụ phải có trạng thái có thể tái tạo

Một ứng dụng production không chỉ là thư mục chứa mã nguồn. Trạng thái thực tế của nó được tạo thành từ nhiều phần:

- **Artifact:** gói mã đã biên dịch, gói ứng dụng, image container hoặc image máy ảo được tạo từ một lần build.
- **Runtime:** tiến trình, container, function instance hoặc máy chủ đang thực thi artifact.
- **Cấu hình:** biến môi trường, tham số khởi chạy, feature flag, cấu hình kết nối và giới hạn tài nguyên.
- **Dữ liệu:** dữ liệu nghiệp vụ, file người dùng, trạng thái xử lý và các bản ghi cần tồn tại qua nhiều lần triển khai.
- **Phụ thuộc nền tảng:** runtime, hệ điều hành, thư viện hệ thống, dịch vụ mạng và các thành phần mà artifact cần để hoạt động.

Khi triển khai có kiểm soát, các phần này được quản lý theo cách có thể truy vết. Artifact có phiên bản hoặc digest xác định; cấu hình được cấp theo môi trường; dữ liệu bền vững nằm ở dịch vụ lưu trữ phù hợp; runtime được tạo ra từ artifact và cấu hình đã khai báo.

Nếu kỹ sư sửa trực tiếp một file trên máy chủ đang phục vụ, trạng thái runtime sẽ khác với artifact gốc. Nếu cài thêm dependency bằng package manager trên máy đó, danh sách thư viện thực tế cũng có thể khác lockfile và manifest. Từ thời điểm đó, tên phiên bản hiển thị trong dashboard có thể vẫn là phiên bản cũ trong khi nội dung đang chạy đã thay đổi.

Đó là hiện tượng **configuration drift** hoặc **runtime drift**: môi trường thực tế lệch khỏi trạng thái được mô tả trong mã nguồn, artifact và cấu hình triển khai. Drift khiến việc điều tra lỗi, mở rộng thêm instance và rollback trở nên khó tin cậy.

## 2. Vì sao không sửa tệp hoặc cài dependency trên production?

### Trạng thái giữa các instance không còn đồng nhất

Một ứng dụng có thể chạy trên nhiều máy chủ, container hoặc instance. Nếu chỉ sửa một instance, các yêu cầu tiếp theo có thể được xử lý bởi một instance khác vẫn giữ phiên bản cũ. Người dùng vì vậy có thể gặp hành vi không nhất quán: cùng một thao tác lúc thành công, lúc thất bại; một node trả về giao diện mới nhưng API lại xử lý theo logic cũ.

Khi nền tảng tự động thay instance bị lỗi hoặc mở rộng số lượng instance, thay đổi thủ công thường không được sao chép sang instance mới. Bản sửa có thể biến mất ngay sau khi instance được thay thế.

### Artifact đã kiểm thử không còn là artifact đang chạy

CI có thể đã kiểm thử một commit và một tập dependency cụ thể. Việc thay file hoặc cài thư viện sau khi phát hành tạo ra một tổ hợp mới mà pipeline chưa kiểm thử. Không thể dùng kết quả kiểm thử của artifact ban đầu để khẳng định trạng thái đã bị chỉnh sửa vẫn an toàn.

### Khó rollback và tái tạo sự cố

Rollback thường dựa trên việc triển khai lại artifact của phiên bản trước. Nếu production chứa thay đổi thủ công, triển khai lại có thể xóa thay đổi đó, còn giữ lại thì không biết chính xác cần giữ những gì. Khi lỗi xảy ra, nhóm khó tái hiện trạng thái để tìm nguyên nhân.

### Có thể gây gián đoạn tiến trình đang xử lý yêu cầu

Ghi đè thư viện hoặc file thực thi trong khi tiến trình đang dùng chúng có thể dẫn đến hành vi không nhất quán. Một số file được nạp vào bộ nhớ, một số được đọc khi có yêu cầu; một số worker có thể đang chạy code cũ trong khi worker mới khởi động dùng code mới. Thay đổi dependency cũng có thể làm hỏng ABI, phiên bản runtime hoặc thư viện native mà tiến trình cần.

### Rủi ro bảo mật và nguồn gốc phần mềm

Cài package trực tiếp trên production có thể tải nhầm phiên bản, lấy package từ nguồn không được phê duyệt hoặc bỏ qua kiểm tra lỗ hổng. Một dependency mới cũng có thể kéo theo dependency bắc cầu khác. Nếu không lưu lại manifest, lockfile, checksum và nguồn tải, nhóm khó chứng minh thành phần nào đã được đưa vào môi trường chạy.

### Không có lịch sử thay đổi đầy đủ

Một lệnh sửa file qua SSH hoặc thao tác thủ công trong container có thể không tạo ra commit, pull request, build record hay deployment record. Người trực ca sau không biết thay đổi được thực hiện khi nào, bởi ai, vì lý do gì và cần hoàn tác bằng cách nào.

## 3. Phân biệt artifact, cấu hình và dữ liệu

Muốn tránh sửa trực tiếp bản đang phục vụ, trước hết cần biết mỗi loại thay đổi thuộc lớp nào.

| Thành phần | Ví dụ | Cách quản lý |
|---|---|---|
| Mã nguồn và dependency | Source code, package, thư viện, binary | Thay đổi trong repository; build và kiểm thử lại |
| Artifact | JAR, ZIP, executable, container image, VM image | Tạo phiên bản bất biến, lưu ở artifact registry |
| Cấu hình môi trường | Endpoint, timeout, feature flag, số worker | Quản lý bằng cấu hình triển khai hoặc hệ thống cấu hình có kiểm soát |
| Bí mật | Password, token, private key | Secret manager hoặc cơ chế cấp credential an toàn |
| Dữ liệu nghiệp vụ | Đơn hàng, tài khoản, trạng thái thanh toán | Database hoặc dịch vụ dữ liệu bền vững |
| File do người dùng tạo | Ảnh, tài liệu, tệp tải lên | Object storage hoặc volume bền vững được quản lý riêng |
| Dữ liệu tạm | Cache cục bộ, file trung gian, scratch space | Thư mục tạm hoặc vùng lưu trữ có thể xóa và tạo lại |

Artifact nên được xem như một đầu vào phát hành bất biến. Nếu cần đổi mã hoặc dependency, hãy tạo artifact mới. Nếu cần đổi cấu hình, hãy thay đổi cấu hình đã khai báo và triển khai nó qua quy trình có kiểm soát. Nếu cần thay đổi dữ liệu, hãy dùng migration hoặc quy trình nghiệp vụ tương ứng. Không dùng thao tác sửa file trong thư mục ứng dụng để thay thế cho các quy trình này.

Không phải mọi file có thể ghi đều là file cần giữ. Một số nền tảng cung cấp thư mục tạm hoặc filesystem tạm thời cho runtime. Có thể ghi cache hay file trung gian vào vùng đó nếu thiết kế cho phép, nhưng không được coi vùng tạm là nơi lưu dữ liệu nghiệp vụ duy nhất. Khi instance bị thay thế, dữ liệu tạm có thể mất.

## 4. Quy trình đúng khi cần thay đổi mã nguồn hoặc dependency

Khi cần sửa lỗi hoặc nâng cấp thư viện, quy trình nên đi theo chuỗi có thể kiểm chứng:

1. Tạo nhánh thay đổi hoặc commit trong repository.
2. Sửa mã nguồn, manifest và lockfile tại môi trường phát triển.
3. Chạy unit test, integration test, kiểm tra tương thích và kiểm tra bảo mật dependency.
4. Tạo artifact từ commit đã xác định.
5. Gắn phiên bản hoặc digest; lưu metadata build và kết quả kiểm tra.
6. Đưa artifact vào registry có kiểm soát quyền truy cập.
7. Triển khai artifact vào môi trường kiểm thử hoặc staging.
8. Xác minh hành vi bằng smoke test, kiểm thử tích hợp và các chỉ số cần thiết.
9. Phát hành cùng artifact đã kiểm thử vào production bằng chiến lược rollout phù hợp.
10. Theo dõi kết quả; nếu có lỗi, dừng rollout hoặc chuyển về artifact ổn định trước đó.

Luồng này bảo đảm production nhận đúng gói đã được kiểm thử. Nếu cần hotfix khẩn cấp, vẫn tạo một thay đổi có commit, chạy các kiểm tra tối thiểu phù hợp với mức độ khẩn cấp, build artifact mới và phát hành qua cơ chế triển khai. Sau đó cần bổ sung các kiểm tra còn thiếu và cập nhật tài liệu sự cố.

~~~mermaid
flowchart TD
    A[Phát hiện cần sửa lỗi hoặc dependency] --> B[Sửa repository và lockfile]
    B --> C[Review và kiểm thử]
    C --> D[Build artifact mới]
    D --> E[Gắn version hoặc digest]
    E --> F[Lưu artifact vào registry]
    F --> G[Deploy staging]
    G --> H[Smoke test và xác minh]
    H --> I{Đạt tiêu chí phát hành?}
    I -- Không --> B
    I -- Có --> J[Deploy production]
    J --> K[Theo dõi sức khỏe và lưu lượng]
    K --> L{Có lỗi nghiêm trọng?}
    L -- Có --> M[Rollback hoặc dừng rollout]
    L -- Không --> N[Xác nhận phiên bản đang phục vụ]
~~~

## 5. Đóng gói dependency trước khi phát hành

Dependency cần được khai báo trong manifest và khóa phiên bản bằng lockfile hoặc cơ chế tương đương. Pipeline build phải cài đặt đúng tập dependency đã khóa, kiểm tra tương thích runtime và đóng gói chúng theo yêu cầu của nền tảng.

Ví dụ với một ứng dụng Python, file khai báo dependency có thể ghi rõ phiên bản:

~~~text
requests==2.32.3
pydantic==2.9.2
~~~

Pipeline cài đặt dependency trong môi trường build được kiểm soát, chạy kiểm thử rồi đóng gói ứng dụng. Khi cần nâng cấp thư viện, nhóm sửa manifest/lockfile trong một thay đổi có review và tạo artifact mới.

Không nên chạy lệnh kiểu sau trên máy chủ production:

~~~bash
pip install requests --upgrade
~~~

Lệnh này có thể cài phiên bản mới nhất tương thích theo điều kiện hiện tại, nhưng không đảm bảo cùng phiên bản mà môi trường build đã kiểm thử. Nó cũng có thể thay đổi dependency bắc cầu hoặc xung đột với package đang được ứng dụng khác sử dụng trên cùng máy chủ.

Với container, dependency thường được cài trong lúc build image. Ví dụ:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --requirement requirements.txt

COPY src/ ./src/

CMD ["python", "-m", "src.main"]
~~~

Image được build và gắn tag hoặc digest trong pipeline. Khi cần nâng cấp package, thay đổi requirements, build image mới, kiểm thử và triển khai image đó. Container đang chạy không cần được mở vào để cài thêm package.

Với ứng dụng Java, .NET, Node.js hoặc runtime khác, nguyên tắc tương tự: dependency được khai báo và khóa trong hệ thống build tương ứng; artifact hoàn chỉnh được tạo ra trước khi phát hành. Không dùng thư mục dependency được cài thủ công trên một instance như nguồn chuẩn cho các instance còn lại.

## 6. Sử dụng artifact bất biến và nhận diện chính xác phiên bản

Artifact bất biến là artifact sau khi được tạo và phát hành sẽ không bị chỉnh sửa nội dung tại chỗ. Nếu có thay đổi, pipeline tạo artifact mới với định danh mới. Cách làm này giúp mọi môi trường có thể tham chiếu đến đúng nội dung đã kiểm thử.

Định danh artifact có thể là:

- Phiên bản phát hành như **2.4.1**.
- Commit SHA hoặc build ID.
- Digest của container image.
- Checksum của file gói.
- Metadata liên kết giữa phiên bản, source revision và kết quả build.

Tag có thể hữu ích cho con người, nhưng nếu tag có thể bị ghi đè thì nó không bảo đảm nội dung bất biến. Với container registry, dùng digest để xác định chính xác image. Với gói ứng dụng, lưu checksum và kiểm tra checksum trước khi triển khai.

Một hồ sơ phát hành nên trả lời được:

- Artifact nào đang chạy?
- Artifact được build từ commit nào?
- Dependency và runtime nào đã được sử dụng?
- Build chạy qua những kiểm thử nào?
- Ai hoặc pipeline nào đã phê duyệt phát hành?
- Artifact được triển khai vào môi trường nào và thời điểm nào?
- Phiên bản trước đó có thể triển khai lại ở đâu?

Nhờ đó, khi cần mở rộng thêm instance, thay máy chủ hoặc phục hồi sau sự cố, nền tảng có thể tạo lại runtime từ cùng artifact thay vì phụ thuộc vào một máy đã được chỉnh sửa thủ công.

## 7. Cấu hình và bí mật không nên được đóng cứng vào artifact

Dùng cùng một artifact cho nhiều môi trường đòi hỏi tách cấu hình môi trường khỏi mã thực thi. Ví dụ, URL của dịch vụ thanh toán ở staging khác production; tên queue, giới hạn concurrency hoặc chế độ feature flag cũng có thể khác.

Cấu hình có thể được truyền qua biến môi trường, tham số triển khai, ConfigMap hoặc hệ thống quản lý cấu hình tương ứng. Cấu hình cần được review, lưu lịch sử và triển khai có kiểm soát. Một thay đổi cấu hình có thể làm thay đổi hành vi ứng dụng tương tự thay đổi mã nguồn, vì vậy cần có khả năng truy vết và rollback.

Bí mật như password, API token và private key nên được lưu trong secret manager. Runtime nhận quyền truy cập bí mật cần thiết theo danh tính của workload. Không đưa bí mật vào image, commit, file cấu hình công khai hoặc lệnh thủ công được lưu trong shell history.

Tách cấu hình khỏi artifact không có nghĩa là được chỉnh sửa tùy tiện trực tiếp trên production. Thay đổi cấu hình vẫn cần đi qua nguồn chuẩn và cơ chế triển khai được kiểm soát để tránh drift giữa các instance.

## 8. Tách dữ liệu bền vững khỏi filesystem của phiên bản ứng dụng

Một lý do thường khiến kỹ sư sửa file trực tiếp trên production là ứng dụng đang lưu file người dùng, báo cáo hoặc trạng thái vào thư mục cài đặt. Cách bố trí này khiến việc thay artifact có thể xóa dữ liệu, hoặc dữ liệu chỉ tồn tại trên một instance.

Nên phân loại file theo vòng đời:

- **File thuộc ứng dụng:** mã nguồn, thư viện, template mặc định và tài nguyên tĩnh được đóng gói trong artifact. Khi thay đổi, tạo artifact mới.
- **File tạm:** file tải xuống để xử lý, cache hoặc kết quả trung gian có thể tạo lại. Lưu trong vùng tạm có giới hạn và có chính sách dọn dẹp.
- **File nghiệp vụ:** ảnh người dùng, tài liệu, bản xuất hoặc dữ liệu cần giữ. Lưu ở object storage, database hoặc volume bền vững được quản lý riêng.
- **File cấu hình:** giá trị môi trường và tham số vận hành. Quản lý qua hệ thống cấu hình.

Trong container, filesystem của container thường được xem là lớp có thể thay thế. Không nên ghi dữ liệu duy nhất cần giữ vào writable layer của container. Với VM hoặc máy chủ, thư mục ứng dụng cũng nên được xem là nội dung do triển khai quản lý; dữ liệu cần giữ phải nằm ở volume hoặc dịch vụ dữ liệu có vòng đời độc lập.

Khi thay phiên bản, runtime mới gắn với dữ liệu bền vững theo cách đã khai báo. Điều này cho phép thay instance mà không làm mất dữ liệu và giúp nhiều instance cùng truy cập một nguồn dữ liệu nhất quán.

## 9. Thay đổi schema dữ liệu và dependency có thể ảnh hưởng đến rollback

Tạo artifact mới giúp thay mã ứng dụng, nhưng không tự giải quyết tương thích dữ liệu. Một phiên bản mới có thể thêm cột database, đổi định dạng message hoặc ghi file theo schema mới. Nếu rollback mã về phiên bản cũ, phiên bản cũ vẫn phải đọc được dữ liệu đã được phiên bản mới tạo ra.

Một chiến lược thường dùng cho database là **expand-and-contract**:

1. Mở rộng schema theo cách tương thích với phiên bản cũ, ví dụ thêm cột mới có giá trị mặc định hoặc cho phép null.
2. Triển khai ứng dụng mới có thể làm việc với cả cấu trúc cũ và mới.
3. Chuyển dữ liệu dần và xác minh kết quả.
4. Chỉ sau khi không còn phiên bản cũ sử dụng cấu trúc cũ mới loại bỏ cột hoặc bảng không còn cần thiết.

Đối với message hoặc file, nên version schema và duy trì khả năng đọc trong giai đoạn chuyển tiếp. Với dependency, cần kiểm tra thay đổi API, định dạng dữ liệu và giao thức mà ứng dụng trao đổi với dịch vụ phụ trợ.

Không nên gộp migration phá hủy dữ liệu vào một thao tác phát hành không có đường phục hồi. Nếu migration không thể rollback, cần có backup, kiểm tra khôi phục, kế hoạch forward-fix hoặc thao tác bù trừ được đánh giá trước.

## 10. Triển khai phiên bản mới mà không chỉnh sửa bản đang chạy

Có nhiều chiến lược thay phiên bản mà không cần sửa trực tiếp nội dung trên instance đang phục vụ:

| Chiến lược | Cách thực hiện | Đặc điểm |
|---|---|---|
| Rolling update | Tạo instance mới theo từng nhóm và thay dần instance cũ | Duy trì một phần năng lực phục vụ trong quá trình cập nhật |
| Blue-green | Dựng môi trường mới song song, kiểm tra rồi chuyển lưu lượng | Có thể chuyển nhanh về môi trường cũ nếu vẫn giữ nó sẵn sàng |
| Canary | Chuyển một tỷ lệ nhỏ lưu lượng sang phiên bản mới, theo dõi rồi tăng dần | Giới hạn phạm vi ảnh hưởng khi phát hiện lỗi |
| Recreate | Dừng phiên bản cũ và tạo phiên bản mới | Đơn giản nhưng có thể gây gián đoạn nếu không có lớp dự phòng |

Dù chọn chiến lược nào, bản phát hành phải tham chiếu artifact đã tạo. Bộ điều phối triển khai chịu trách nhiệm tạo runtime mới, kiểm tra sức khỏe và thay đổi định tuyến. Khi rollout không đạt tiêu chí, dừng chuyển lưu lượng và triển khai lại artifact ổn định.

~~~mermaid
flowchart LR
    Old[Phiên bản ổn định] --> LB[Bộ điều phối lưu lượng]
    New[Artifact mới được triển khai] --> Check[Kiểm tra sức khỏe]
    Check -->|Đạt| LB
    Check -->|Không đạt| Stop[Dừng rollout]
    LB --> Users[Người dùng]
    Stop --> Old
~~~

Không phải mọi ứng dụng đều hỗ trợ chuyển lưu lượng không gián đoạn. Cần xem xét thời gian khởi động, readiness check, xử lý kết nối đang mở, job đang chạy và khả năng tương thích dữ liệu. Nếu chỉ có một instance, việc thay phiên bản có thể tạo khoảng gián đoạn. Kế hoạch triển khai phải phản ánh năng lực thực tế của hệ thống.

## 11. Nếu cần xử lý khẩn cấp trên production

Có tình huống cần thao tác khẩn cấp để khôi phục dịch vụ, ví dụ tắt một tính năng gây lỗi, chặn một endpoint hoặc điều chỉnh tạm thời một tham số. Các thao tác ứng cứu cần được phân biệt với việc sửa nội dung artifact tại chỗ.

Nếu nền tảng hỗ trợ, ưu tiên các cơ chế có thể kiểm soát và ghi nhận như feature flag, cấu hình runtime có version, traffic switch hoặc rollback. Các thay đổi này vẫn phải có người chịu trách nhiệm, thời điểm, lý do, phạm vi ảnh hưởng và thời hạn rà soát.

Trong trường hợp buộc phải truy cập trực tiếp để ứng cứu:

1. Xác nhận người có quyền thực hiện và ghi lại lý do sự cố.
2. Thu thập thông tin phiên bản, log và trạng thái hiện tại trước khi thao tác.
3. Giới hạn thay đổi vào phạm vi nhỏ nhất; tránh cài package hoặc ghi đè thư viện đang được tiến trình dùng.
4. Ghi lại lệnh, file và giá trị đã thay đổi để có thể đối chiếu.
5. Theo dõi sức khỏe dịch vụ ngay sau thao tác.
6. Chuyển thay đổi tạm thời thành commit/cấu hình có review trong repository hoặc nguồn cấu hình chuẩn.
7. Tạo artifact hoặc bản cấu hình được kiểm thử và triển khai lại qua pipeline.
8. Xác minh runtime đã trở về trạng thái được quản lý; loại bỏ drift và đóng hồ sơ ứng cứu.

Thao tác khẩn cấp là biện pháp khôi phục có kiểm soát. Nó không nên trở thành quy trình phát hành thông thường hoặc lý do để giữ một phiên bản không thể tái tạo.

## 12. Phát hiện và xử lý runtime drift

Để biết production có khác với artifact đã phát hành hay không, cần có cơ chế đối chiếu trạng thái thực tế với trạng thái mong muốn.

Một số cách thực hiện:

- Ghi nhận digest hoặc checksum của artifact khi triển khai và hiển thị trong metadata của workload.
- Kiểm tra định kỳ phiên bản image, package manifest hoặc binary checksum ở môi trường cần giám sát.
- Quản lý hạ tầng và cấu hình bằng Infrastructure as Code.
- Hạn chế quyền ghi trực tiếp vào thư mục cài đặt ứng dụng.
- Theo dõi audit log cho thao tác shell, thay đổi package và chỉnh sửa tài nguyên.
- Dùng policy hoặc admission control để chặn image không được phê duyệt.
- Đưa cảnh báo khi phiên bản runtime không khớp release record.
- Thay thế instance bị drift bằng instance mới từ artifact chuẩn sau khi đánh giá dữ liệu và trạng thái đang xử lý.

Không phải mọi thay đổi filesystem đều là drift cần báo động: log, cache và file tạm có thể được tạo trong lúc chạy. Cần xác định rõ những đường dẫn nào thuộc artifact, những đường dẫn nào là dữ liệu hoặc vùng tạm. Việc đối chiếu phải tập trung vào thành phần thực thi và cấu hình được quản lý.

## 13. Ví dụ thực tế: nâng cấp một thư viện đang có lỗ hổng

Giả sử dịch vụ production đang dùng thư viện phiên bản 1.8 và nhóm bảo mật phát hiện lỗ hổng. Một kỹ sư có thể nghĩ rằng chỉ cần SSH vào máy chủ và chạy package manager để cài phiên bản 1.9. Cách này tạo ra trạng thái khó kiểm soát: instance hiện tại có thể thay đổi, các instance khác vẫn dùng 1.8, lockfile không phản ánh 1.9 và pipeline không có artifact đã kiểm thử tương ứng.

Quy trình có thể thực hiện như sau:

1. Tạo thay đổi trong nhánh bảo mật, cập nhật manifest và lockfile lên phiên bản đã được đánh giá.
2. Kiểm tra advisory, changelog và tương thích API của dependency.
3. Chạy unit test, integration test và quét dependency.
4. Build artifact mới và gắn commit SHA cùng digest.
5. Lưu artifact vào registry và tạo release record.
6. Triển khai vào staging, xác minh chức năng sử dụng thư viện.
7. Phát hành theo canary hoặc rolling update tùy năng lực hệ thống.
8. Theo dõi tỷ lệ lỗi, độ trễ và các luồng nghiệp vụ liên quan.
9. Nếu đạt tiêu chí, hoàn tất rollout; nếu lỗi, chuyển về artifact ổn định trước đó và điều tra.
10. Xác nhận mọi instance đang phục vụ đều tham chiếu đến artifact mới đã phê duyệt.

Kết quả là phiên bản dependency được thay đổi đồng nhất, có lịch sử, có thể tái tạo và có phương án rollback. Nhóm cũng có bằng chứng rằng artifact production đã đi qua các kiểm tra đã định.

## 14. Checklist trước và sau khi phát hành

Trước khi phát hành:

- [ ] Mã nguồn và dependency được thay đổi trong repository có kiểm soát phiên bản.
- [ ] Manifest và lockfile phản ánh chính xác dependency cần dùng.
- [ ] Artifact được build trong pipeline và có version, digest hoặc checksum.
- [ ] Kiểm thử và quét bảo mật được thực hiện trên artifact sẽ phát hành.
- [ ] Artifact đã được lưu trong registry và có thể triển khai lại.
- [ ] Cấu hình môi trường và secret được quản lý tách biệt, có kiểm soát.
- [ ] Dữ liệu bền vững không phụ thuộc vào thư mục cài đặt ứng dụng.
- [ ] Migration và schema tương thích với kế hoạch rollback.
- [ ] Chiến lược rollout, health check và tiêu chí dừng đã được xác định.

Sau khi phát hành:

- [ ] Production đang chạy đúng version/digest đã phê duyệt.
- [ ] Không có thao tác sửa mã hoặc cài dependency ngoài pipeline.
- [ ] Các instance đã nhận cùng phiên bản mong muốn.
- [ ] Smoke test và kiểm tra nghiệp vụ đạt yêu cầu.
- [ ] Log, metric, trace và cảnh báo đang hoạt động.
- [ ] Không phát hiện runtime drift ngoài các vùng ghi tạm được cho phép.
- [ ] Artifact phiên bản trước vẫn sẵn sàng để rollback theo chính sách lưu giữ.
- [ ] Release record ghi nhận thời điểm, người/phê duyệt, artifact và kết quả xác minh.

## Kết luận

Không sửa trực tiếp tệp thực thi và không cài thêm dependency trên bản đang phục vụ là nguyên tắc giúp giữ production nhất quán với artifact đã kiểm thử. Khi mã hoặc thư viện cần thay đổi, cập nhật repository, khóa dependency, build artifact mới, kiểm thử và phát hành qua pipeline. Cấu hình, bí mật và dữ liệu bền vững cần được quản lý theo vòng đời riêng. Nếu có ứng cứu khẩn cấp, ghi nhận đầy đủ và đưa thay đổi trở lại nguồn chuẩn. Nhờ đó, mỗi phiên bản có thể nhận diện, tái tạo, mở rộng và rollback bằng một quy trình đáng tin cậy.
