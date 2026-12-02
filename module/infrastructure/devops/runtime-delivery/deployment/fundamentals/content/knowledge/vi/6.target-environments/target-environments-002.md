# Cách ly tài khoản, mạng, danh tính và dữ liệu giữa các môi trường

Một ứng dụng thường đi qua nhiều môi trường trước khi phục vụ người dùng: development, test, staging và production. Mỗi môi trường có mục đích, dữ liệu, quyền truy cập và mức độ rủi ro khác nhau. Nếu các môi trường dùng chung tài khoản cloud, mạng, danh tính hoặc kho dữ liệu mà không có ranh giới rõ ràng, một thao tác thử nghiệm có thể ảnh hưởng đến production; credential bị lộ ở môi trường ít tin cậy cũng có thể trở thành đường truy cập vào hệ thống thật.

**Cách ly môi trường (environment isolation)** là việc thiết kế các ranh giới kỹ thuật và quyền hạn để thay đổi, lỗi hoặc truy cập trái phép ở một môi trường không dễ lan sang môi trường khác. Trong DEVOPS_DEPLOYMENT_FUNDAMENTALS, cách ly là nền tảng để triển khai đúng đích, kiểm soát blast radius và bảo vệ dữ liệu trong suốt vòng đời phát hành.

## 1. Vì sao cần cách ly các môi trường?

Mỗi môi trường phục vụ một giai đoạn khác nhau:

- **Development:** nơi lập trình viên phát triển và kiểm tra thay đổi thường xuyên. Môi trường này có thể được tạo, xóa hoặc thay đổi liên tục.
- **Test/QA:** nơi chạy kiểm thử chức năng, tích hợp, bảo mật và hiệu năng theo dữ liệu hoặc kịch bản được kiểm soát.
- **Staging:** nơi xác minh bản phát hành gần với production về cấu hình, topology, quyền và quy trình triển khai.
- **Production:** môi trường phục vụ người dùng và xử lý dữ liệu thực, thường có yêu cầu cao nhất về tính sẵn sàng, bảo mật, kiểm toán và kiểm soát thay đổi.

Nếu các môi trường không được cách ly, một số sự cố có thể xảy ra:

**Triển khai nhầm đích:** pipeline dùng sai project, cluster hoặc credential và đưa bản thử nghiệm vào production.

**Truy cập vượt quyền:** tài khoản phát triển có quyền đọc dữ liệu production hoặc sửa tài nguyên dùng thật.

**Rò rỉ bí mật:** token, mật khẩu hoặc khóa của production được sao chép vào log, biến môi trường hoặc kho cấu hình của development.

**Ảnh hưởng chéo qua mạng:** workload ở test gọi nhầm database production, hoặc một dịch vụ bị xâm nhập dùng kết nối nội bộ để di chuyển sang hệ thống khác.

**Nhiễm dữ liệu:** dữ liệu thử nghiệm ghi vào hệ thống thật, hoặc dữ liệu production được sao chép nguyên trạng sang môi trường có nhiều người truy cập.

Cách ly giúp giảm khả năng những sự cố này lan rộng. Nó cũng làm rõ trách nhiệm: ai được phép thay đổi môi trường nào, pipeline nào có quyền triển khai và dữ liệu nào được phép sử dụng.

## 2. Thiết kế ranh giới tài khoản và project

Ranh giới tài khoản cloud, subscription hoặc project là một trong những lớp cách ly mạnh. Tùy nhà cung cấp, tổ chức có thể tạo tài khoản hoặc subscription riêng cho production, non-production, security, logging và shared services. Tài nguyên trong mỗi phạm vi được quản lý bằng chính sách IAM, quota, billing và audit riêng.

Một mô hình đơn giản có thể là:

```mermaid
flowchart TD
    O[Organization] --> N[Non-production account]
    O --> P[Production account]
    O --> S[Security and audit account]
    N --> D[Development project]
    N --> T[Test and staging projects]
    P --> R[Production workloads]
    S --> L[Central logs and security findings]
```

Mô hình này tạo ranh giới rõ giữa tài nguyên thử nghiệm và tài nguyên production, đồng thời cho phép đội bảo mật quản lý log và phát hiện tập trung. Cách chia cụ thể phụ thuộc quy mô, yêu cầu tuân thủ và khả năng quản trị của tổ chức.

Các nguyên tắc thiết kế quan trọng:

- Tách production khỏi development và test ở cấp account/subscription/project khi mức rủi ro yêu cầu ranh giới mạnh.
- Đặt tên và gắn nhãn môi trường nhất quán để dễ nhận diện trong console, pipeline, log và hóa đơn.
- Áp dụng policy ở cấp tổ chức để ngăn cấu hình nguy hiểm, ví dụ vô hiệu hóa audit log, mở public storage hoặc tạo tài nguyên ở region không được phép.
- Dùng quota và budget riêng để workload thử nghiệm không tiêu thụ hết tài nguyên hoặc ngân sách của production.
- Tách quyền quản trị và quy trình phê duyệt đối với production; quyền rộng chỉ cấp cho vai trò thực sự cần thiết.
- Giữ shared services ở phạm vi được quản trị riêng, chỉ chia sẻ những dịch vụ đã được đánh giá như DNS, logging hoặc artifact registry.

Tách tài khoản không tự động bảo đảm an toàn nếu cùng một danh tính có quyền quản trị trên mọi tài khoản hoặc pipeline có thể tùy ý chọn đích triển khai. Ranh giới tài khoản cần đi cùng IAM, kiểm soát pipeline và audit.

## 3. Cách ly mạng và luồng kết nối

Mạng xác định workload nào có thể giao tiếp với workload nào. Mỗi môi trường nên có network boundary riêng, chẳng hạn VPC, VNet hoặc network segment, cùng bảng định tuyến, subnet, firewall/security group và chính sách DNS phù hợp.

Một cấu trúc thường gặp là tách mạng development, staging và production. Kết nối giữa chúng bị từ chối theo mặc định; chỉ mở luồng cần thiết qua gateway, proxy hoặc dịch vụ trung gian có kiểm soát. Ví dụ, pipeline có thể truy cập endpoint triển khai của staging từ runner được quản lý, nhưng máy chủ development không được kết nối trực tiếp đến database production.

Khi thiết kế mạng, cần xác định:

- **Ingress:** nguồn nào được phép truy cập ứng dụng, cổng nào được mở và có cần WAF, load balancer hoặc API gateway không?
- **Egress:** workload có thể kết nối đến đâu, có cần proxy hoặc danh sách đích cho phép, và cách ngăn kết nối đến dịch vụ nhạy cảm là gì?
- **East-west traffic:** dịch vụ trong cùng môi trường giao tiếp với nhau bằng rule nào? Có cần phân đoạn theo namespace, subnet hoặc security group không?
- **Kết nối dùng chung:** DNS, registry, logging, monitoring và identity provider được chia sẻ qua đường nào, với quyền nào?
- **Quản trị:** người vận hành truy cập qua VPN, bastion, zero-trust access hoặc cơ chế được phê duyệt nào? Truy cập có được ghi nhận không?

Không nên coi subnet riêng là ranh giới bảo mật duy nhất. Một workload vẫn có thể truy cập môi trường khác qua peering, transit gateway, VPN, public endpoint hoặc credential có quyền rộng. Cần kiểm tra đường đi thực tế của gói tin và chính sách ở cả hai đầu kết nối.

## 4. Cách ly danh tính và quyền truy cập

Danh tính quyết định ai hoặc thành phần nào có thể thực hiện hành động trên tài nguyên. Cần phân biệt danh tính con người, danh tính workload và danh tính pipeline.

**Danh tính con người:** lập trình viên có thể cần quyền đọc log hoặc triển khai lên development; người trực production có thể cần quyền vận hành production theo vai trò và quy trình phê duyệt. Không nên dùng một tài khoản chia sẻ cho cả nhóm. Quyền cần gắn với người dùng, nhóm, vai trò và được thu hồi khi không còn cần.

**Workload identity:** ứng dụng hoặc service account cần danh tính riêng để truy cập database, queue, object storage hoặc dịch vụ khác. Không dùng chung một service account có quyền rộng cho mọi môi trường. Cấp quyền theo tài nguyên và hành động tối thiểu cần thiết.

**Pipeline identity:** runner hoặc deployment agent cần quyền để tải artifact, cập nhật tài nguyên và đọc cấu hình. Nên tạo danh tính riêng cho từng môi trường hoặc từng phạm vi triển khai. Pipeline staging không nên giữ credential có thể thay đổi production.

Một số thực hành nên áp dụng:

- Dùng role-based access control và nguyên tắc least privilege.
- Ưu tiên workload identity hoặc token ngắn hạn thay cho khóa truy cập dài hạn được lưu trong biến môi trường.
- Tách danh tính giữa các môi trường và giới hạn phạm vi của credential.
- Bật MFA cho truy cập quản trị của con người và dùng cơ chế phê duyệt phù hợp cho thay đổi production.
- Ghi audit log cho hành động cấp quyền, thay đổi policy, đăng nhập và thao tác triển khai.
- Rà soát định kỳ quyền không sử dụng, quyền tạm thời và danh tính không còn chủ sở hữu.

Ví dụ, pipeline của staging chỉ nhận role `deploy-staging` có quyền cập nhật tài nguyên staging. Pipeline production dùng role riêng `deploy-production`, chỉ được cấp trong job đã qua phê duyệt và có thời hạn ngắn. Nếu runner staging bị xâm nhập, credential của nó không đủ quyền để thay đổi production.

## 5. Cách ly secrets và cấu hình

Mỗi môi trường thường có endpoint, database, API key và tham số vận hành khác nhau. Các giá trị này cần được quản lý theo môi trường, có quyền truy cập riêng và có thể xoay vòng mà không phải đóng gói lại artifact.

**Secrets** như mật khẩu, token, certificate và private key nên được lưu trong secret manager hoặc hệ thống quản lý khóa. Không commit secrets vào Git, không nhúng chúng vào container image và không ghi giá trị nhạy cảm vào log. Cấp quyền đọc secret theo workload identity và chỉ cho phép ứng dụng lấy secret của môi trường mà nó đang chạy.

**Cấu hình không bí mật** như feature setting, endpoint hoặc giới hạn tài nguyên có thể được quản lý trong repository cấu hình hoặc hệ thống config riêng. Dù không phải bí mật, cấu hình production vẫn cần quyền ghi hạn chế và lịch sử thay đổi vì một giá trị sai có thể gây sự cố.

Đối với pipeline, cần tránh dùng một tập biến toàn cục chứa credential của mọi môi trường. Hãy phân tách secret theo môi trường, chỉ nạp chúng vào job cần thiết và che giá trị nhạy cảm trong log. Quy trình build artifact không nên cần quyền đọc secrets production.

## 6. Cách ly dữ liệu giữa các môi trường

Dữ liệu production thường chứa thông tin khách hàng, giao dịch hoặc dữ liệu nghiệp vụ có giá trị cao. Sao chép nguyên dữ liệu này sang development hoặc test làm tăng số nơi lưu trữ và số người có thể truy cập, đồng thời mở rộng nguy cơ rò rỉ.

Các môi trường nên dùng database, schema, bucket, queue và tài khoản lưu trữ riêng. Quyền truy cập dữ liệu cần được giới hạn theo workload và môi trường. Với dữ liệu kiểm thử, ưu tiên dữ liệu tổng hợp (synthetic data) tạo từ kịch bản; nếu cần dữ liệu gần thực tế, phải áp dụng quy trình masking hoặc pseudonymization phù hợp trước khi chuyển ra khỏi production.

Một số điểm cần kiểm soát:

- Không để test hoặc development ghi vào database production.
- Không dùng chung database credential giữa các môi trường.
- Tách encryption key và quyền quản lý khóa theo môi trường khi yêu cầu bảo mật cần ranh giới độc lập.
- Giới hạn bản sao backup, export và snapshot; kiểm soát ai được khôi phục dữ liệu vào môi trường khác.
- Ẩn danh hoặc thay thế dữ liệu định danh trước khi sử dụng bản sao cho kiểm thử.
- Đặt thời hạn lưu và quy trình xóa cho dữ liệu test, log và bản export.
- Kiểm tra webhook, email, SMS và tích hợp bên ngoài để môi trường test không gửi thông báo hoặc giao dịch thật.

Masking cần giữ được đặc tính cần cho kiểm thử mà không tiết lộ giá trị gốc. Ví dụ, mã khách hàng có thể được thay bằng mã giả ổn định để kiểm thử quan hệ dữ liệu; email có thể chuyển sang miền không thể gửi ra ngoài. Với dữ liệu có thể tái nhận dạng qua kết hợp nhiều trường, chỉ xóa tên hoặc email là chưa đủ.

## 7. Cách ly trong quy trình CI/CD

Ranh giới môi trường cần được phản ánh trong pipeline. Một quy trình điển hình build artifact một lần, kiểm tra, sau đó promote cùng artifact qua các môi trường. Cấu hình và credential được cung cấp riêng cho từng đích.

```mermaid
flowchart LR
    A[Source] --> B[Build artifact]
    B --> C[Verify and scan]
    C --> D[Deploy to development]
    D --> E[Test and approval]
    E --> F[Deploy to staging]
    F --> G[Production approval]
    G --> H[Deploy to production]
    D -. dev identity .-> I[Dev secrets]
    F -. staging identity .-> J[Staging secrets]
    H -. prod identity .-> K[Production secrets]
```

Pipeline nên kiểm tra đích triển khai bằng các thuộc tính có thể xác minh như account/project ID, cluster, namespace và environment label. Không nên chỉ dựa vào tên hiển thị dễ nhập nhầm. Job production cần điều kiện phê duyệt hoặc policy tương ứng với mức rủi ro; job test không được tự nâng quyền sang production.

Một số kiểm soát hữu ích:

1. Dùng runner hoặc execution pool tách biệt cho job nhạy cảm nếu yêu cầu tin cậy khác nhau.
2. Dùng credential ngắn hạn và cấp ngay trước bước triển khai.
3. Kiểm tra artifact digest và chữ ký trước khi promote.
4. Chỉ nạp cấu hình và secrets của đúng môi trường đích.
5. Áp dụng policy kiểm tra account/project, region và cluster trước khi thay đổi tài nguyên.
6. Ghi lại người phê duyệt, pipeline run, artifact, đích triển khai và kết quả.
7. Có cơ chế dừng pipeline khi phát hiện sai đích, thiếu quyền hoặc cấu hình không hợp lệ.

## 8. Ví dụ: tách biệt staging và production

Giả sử một nhóm vận hành `orders-api` với ba môi trường development, staging và production. Mỗi môi trường có project cloud riêng, VPC riêng, database riêng và service account riêng. Staging sử dụng dữ liệu tổng hợp; production lưu dữ liệu giao dịch thật và dùng secret manager riêng.

Lập trình viên có quyền triển khai development và đọc log staging. Nhóm QA có quyền chạy test trên staging nhưng không đọc dữ liệu production. Pipeline staging sử dụng role chỉ có quyền cập nhật staging. Job production cần artifact đã được kiểm thử, xác nhận digest, phê duyệt release và credential ngắn hạn cho project production.

Mạng staging không có đường kết nối trực tiếp đến database production. Các dịch vụ dùng chung như artifact registry và hệ thống log được truy cập qua endpoint riêng với quyền đọc/ghi phân tách. Nếu kiểm thử cần xác minh tích hợp, nhóm dùng sandbox của nhà cung cấp bên ngoài thay cho endpoint giao dịch thật.

Khi một lập trình viên triển khai nhầm cấu hình staging, thay đổi chỉ tác động đến project staging và dữ liệu tổng hợp. Khi runner staging bị xâm nhập, danh tính của runner không có quyền cập nhật production. Đây là kết quả của nhiều lớp kiểm soát cùng phối hợp: tài khoản, mạng, danh tính, dữ liệu và pipeline.

## 9. Kiểm tra hiệu quả cách ly

Cách ly cần được kiểm chứng bằng hành vi thực tế thay vì chỉ dựa vào sơ đồ kiến trúc hoặc nhãn môi trường. Có thể xây dựng các phép kiểm tra định kỳ:

- Xác nhận danh tính development/test không thể đọc hoặc ghi tài nguyên production ngoài các ngoại lệ đã phê duyệt.
- Kiểm tra đường mạng từ workload non-production đến endpoint dữ liệu production phải bị chặn.
- Xác minh secret của môi trường này không thể được đọc bởi workload ở môi trường khác.
- Kiểm tra pipeline từ chối triển khai khi account/project/cluster không khớp với môi trường đã chọn.
- Kiểm tra log và audit trail ghi nhận đầy đủ hành động truy cập, cấp quyền và triển khai.
- Kiểm tra dữ liệu test không chứa dữ liệu production chưa được xử lý theo chính sách.
- Rà soát định kỳ kết nối peering, firewall rule, role trust, service account và ngoại lệ chia sẻ.

Khi có shared service, cần ghi rõ dữ liệu nào được chia sẻ, môi trường nào được truy cập, danh tính nào được phép và cách giới hạn tác động. Ngoại lệ nên có chủ sở hữu, lý do, thời hạn và ngày rà soát lại.

## 10. Checklist trước khi đưa thay đổi vào production

Trước khi triển khai, người phụ trách cần xác nhận:

- Đích triển khai đã được xác minh bằng account/project và cluster ID.
- Pipeline và workload dùng danh tính riêng với quyền tối thiểu cho production.
- Secrets và cấu hình được lấy từ nguồn đúng môi trường.
- Mạng chỉ mở các luồng cần thiết; không có đường truy cập ngoài dự kiến từ non-production.
- Database, storage và queue production được tách khỏi dữ liệu test.
- Dữ liệu dùng trong staging/test đã được tổng hợp hoặc xử lý bảo vệ phù hợp.
- Artifact đã được xác minh và cùng một bản đã đi qua các bước kiểm thử cần thiết.
- Thay đổi có audit trail, phê duyệt và phương án phục hồi phù hợp.
- Các ngoại lệ chia sẻ tài nguyên có chủ sở hữu và phạm vi rõ ràng.

Cách ly tài khoản, mạng, danh tính và dữ liệu tạo ra các ranh giới độc lập nhưng bổ trợ lẫn nhau. Khi những ranh giới này được phản ánh trong pipeline và được kiểm tra định kỳ, nhóm có thể thử nghiệm và phát hành nhanh hơn mà giảm nguy cơ thao tác, lỗi hoặc truy cập ở một môi trường làm ảnh hưởng đến môi trường khác.
