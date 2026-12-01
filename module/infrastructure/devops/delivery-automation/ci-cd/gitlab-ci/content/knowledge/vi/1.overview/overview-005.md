# GitLab.com, GitLab Self-Managed và trách nhiệm vận hành

GitLab cung cấp môi trường quản lý mã nguồn và tự động hóa vòng đời phần mềm. Trong quy trình CI/CD, nhóm phát triển khai báo pipeline bằng `.gitlab-ci.yml`; GitLab tiếp nhận thay đổi, lập lịch job và hiển thị kết quả; GitLab Runner thực thi các lệnh build, kiểm thử, đóng gói hoặc triển khai.

GitLab.com và GitLab Self-Managed khác nhau chủ yếu ở cách cung cấp và vận hành nền tảng. Lựa chọn này quyết định ai chịu trách nhiệm cho máy chủ GitLab, dữ liệu nền tảng, cập nhật, sao lưu và năng lực vận hành. Nó cũng ảnh hưởng đến cách tổ chức runner và kết nối tới các hệ thống cần triển khai. Dù chọn mô hình nào, nhóm phát triển vẫn phải thiết kế pipeline, quản lý quyền truy cập dự án và bảo vệ thông tin xác thực.

Bài học này thuộc module **Thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`**, nơi người học đi từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Hiểu ranh giới trách nhiệm giúp nhóm thiết kế pipeline phù hợp với nền tảng, quản trị artifact, cache, secrets, merge request và môi trường phát hành một cách an toàn.

## 1. Hai mô hình cung cấp GitLab

### GitLab.com: dịch vụ SaaS do GitLab vận hành

GitLab.com là dịch vụ GitLab được cung cấp qua Internet. Tổ chức tạo namespace, group và project trên nền tảng do GitLab lưu trữ và vận hành. GitLab chịu trách nhiệm vận hành dịch vụ nền tảng, bao gồm hạ tầng phục vụ ứng dụng và các hoạt động bảo trì dịch vụ theo điều khoản cung cấp.

Với mô hình này, tổ chức không phải tự cài đặt và duy trì máy chủ GitLab. Đội ngũ vẫn cần quản lý danh tính người dùng, quyền trong group và project, chính sách repository, cấu hình CI/CD, biến môi trường, secrets và cách sử dụng runner. Nếu tổ chức tự triển khai GitLab Runner trên máy hoặc trong mạng riêng, tổ chức vẫn chịu trách nhiệm vận hành những runner đó.

GitLab.com có thể được sử dụng cùng runner do GitLab cung cấp hoặc runner do tổ chức tự quản lý, tùy khả năng của dịch vụ và cấu hình tài khoản. Khi dùng runner do GitLab cung cấp, GitLab quản lý hạ tầng thực thi tương ứng. Khi dùng runner tự quản lý, tổ chức quản lý máy chạy runner, executor, phiên bản, mở rộng năng lực và quyền truy cập mạng của máy đó.

### GitLab Self-Managed: tổ chức tự vận hành nền tảng

GitLab Self-Managed là mô hình tổ chức cài đặt và vận hành GitLab trong hạ tầng do mình kiểm soát. Hạ tầng có thể nằm tại trung tâm dữ liệu nội bộ hoặc trên một nền tảng đám mây. Vì vậy, “self-managed” mô tả trách nhiệm quản trị GitLab, không đồng nghĩa bắt buộc phải đặt máy chủ tại văn phòng hay phải ngắt kết nối Internet.

Đội ngũ vận hành của tổ chức chịu trách nhiệm triển khai và duy trì ứng dụng GitLab cùng các thành phần phụ trợ theo kiến trúc đã chọn. Công việc thường bao gồm quản lý máy chủ hoặc cụm chạy GitLab, cơ sở dữ liệu, lưu trữ, mạng, chứng chỉ, sao lưu, giám sát, cập nhật phiên bản, vá bảo mật, dung lượng và kế hoạch khôi phục sau sự cố. Phạm vi cụ thể phụ thuộc kiến trúc triển khai và thỏa thuận hỗ trợ.

Tổ chức cũng quản lý group, project, người dùng, quyền truy cập và chính sách CI/CD. GitLab Runner có thể được triển khai tách biệt với máy chủ GitLab; nhóm vận hành phải xác định nơi chạy runner, cách cô lập job, cách cấp quyền và cách kết nối tới registry, kho artifact hoặc môi trường triển khai.

### Điểm giống và khác nhau

| Khía cạnh | GitLab.com | GitLab Self-Managed |
|---|---|---|
| Cách cung cấp | Dịch vụ SaaS do GitLab vận hành | Phần mềm GitLab do tổ chức triển khai và vận hành |
| Hạ tầng GitLab | GitLab quản lý nền tảng dịch vụ | Tổ chức quản lý hạ tầng và các thành phần vận hành theo kiến trúc |
| Cập nhật nền tảng | GitLab quản lý lịch và quy trình cập nhật dịch vụ | Tổ chức lập kế hoạch, kiểm thử và thực hiện nâng cấp |
| Sao lưu và khôi phục nền tảng | Theo cơ chế và cam kết dịch vụ của GitLab | Tổ chức thiết kế, thực hiện và kiểm tra quy trình sao lưu, khôi phục |
| Quản trị dự án | Tổ chức quản lý người dùng, group, project và quyền | Tổ chức quản lý người dùng, group, project và quyền; có thêm quyền quản trị instance |
| Runner | Có thể dùng runner do GitLab cung cấp hoặc runner tự quản lý | Tổ chức thường thiết kế và vận hành runner phù hợp với instance |
| Tùy biến và tích hợp | Theo khả năng, cấu hình và giới hạn của dịch vụ | Có thể kiểm soát sâu hơn cấu hình instance và kết nối hạ tầng |

Khả năng cụ thể còn phụ thuộc phiên bản, gói dịch vụ, cấu hình, hợp đồng và chính sách của tổ chức. Không nên suy ra rằng hai mô hình luôn có cùng tính năng hoặc giới hạn chỉ vì cùng sử dụng GitLab.

## 2. Phân chia trách nhiệm vận hành

Có thể phân tích trách nhiệm theo bốn lớp: nền tảng GitLab, cấu hình dự án, môi trường thực thi job và dữ liệu được đưa vào pipeline. Việc tách lớp giúp tránh bỏ sót công việc khi có sự cố hoặc khi chuyển mô hình triển khai.

### Nền tảng GitLab

Ở GitLab.com, GitLab vận hành dịch vụ nền tảng. Tổ chức theo dõi thông báo dịch vụ, lựa chọn cấu hình phù hợp và quản lý cách người dùng khai thác nền tảng. Ở Self-Managed, tổ chức phải có chủ sở hữu vận hành cho toàn bộ thành phần nằm trong phạm vi triển khai: máy chủ hoặc cụm, cơ sở dữ liệu, lưu trữ, mạng, chứng chỉ, giám sát, sao lưu, nâng cấp và khôi phục.

Nếu Self-Managed chạy trên hạ tầng đám mây, nhà cung cấp đám mây có trách nhiệm với những lớp dịch vụ mà hợp đồng của họ bao phủ. Điều đó không tự động chuyển trách nhiệm quản trị ứng dụng GitLab, dữ liệu, cấu hình, quyền truy cập và quy trình khôi phục sang nhà cung cấp đám mây. Nhóm cần xác định rõ ranh giới giữa nhà cung cấp hạ tầng, đội vận hành GitLab và đội phát triển.

### Group, project và quyền truy cập

Trong cả hai mô hình, tổ chức chịu trách nhiệm thiết kế cấu trúc group và project, cấp quyền theo vai trò, rà soát thành viên, bảo vệ nhánh và thiết lập quy tắc làm việc với merge request. Quyền quản trị instance ở Self-Managed bổ sung một lớp trách nhiệm: quản trị viên phải quản lý cấu hình toàn cục, tích hợp danh tính, chính sách instance và quyền của các nhóm quản trị.

Quyền truy cập cần tuân theo nguyên tắc đặc quyền tối thiểu. Người dùng chỉ nên có quyền cần thiết cho nhiệm vụ; runner chỉ nên nhận quyền và secrets cần thiết cho job; tài khoản triển khai nên được giới hạn theo môi trường và phạm vi tài nguyên.

### Pipeline và cấu hình CI/CD

Nhóm phát triển hoặc nhóm sở hữu dự án chịu trách nhiệm với nội dung `.gitlab-ci.yml`. Họ quyết định stage, job, dependency, điều kiện chạy, script, image, artifact, cache, biến và môi trường triển khai. Họ cũng phải xem xét tác động của thay đổi pipeline trong merge request, kiểm soát nguồn script được thực thi và duy trì khả năng tái lập của quy trình build.

GitLab cung cấp cơ chế phân tích cấu hình, lập lịch và hiển thị kết quả. Cơ chế này không thay thế trách nhiệm thiết kế pipeline của nhóm. Một pipeline có thể hợp lệ về cú pháp nhưng vẫn có thứ tự job sai, kiểm thử thiếu, lưu artifact quá lâu hoặc triển khai nhầm môi trường.

### Runner và môi trường thực thi

GitLab Runner là thành phần nhận job từ GitLab và thực thi job trong executor được cấu hình, chẳng hạn shell, Docker hoặc Kubernetes. Runner là môi trường thực thi riêng với dịch vụ GitLab. Việc chọn runner ảnh hưởng đến hệ điều hành, công cụ có sẵn, khả năng truy cập mạng, mức cô lập và tài nguyên dành cho job.

Trách nhiệm phụ thuộc nơi vận hành runner:

- **Runner do GitLab cung cấp:** GitLab quản lý hạ tầng runner thuộc dịch vụ đó. Nhóm dự án vẫn chịu trách nhiệm chọn job phù hợp, giới hạn dữ liệu và secrets gửi vào job, cũng như xử lý lỗi do script hoặc cấu hình của mình.
- **Runner do tổ chức tự quản lý:** tổ chức chịu trách nhiệm cài đặt và cập nhật GitLab Runner, bảo vệ máy thực thi, quản lý executor, phân bổ CPU và bộ nhớ, mở rộng số runner, giám sát, xử lý sự cố và kiểm soát kết nối mạng.
- **Runner dùng chung:** quản trị viên cần quy định dự án nào được phép sử dụng, job nào có thể chạy trên runner và cách ngăn một dự án truy cập tài nguyên của dự án khác.

Runner có thể thực thi mã do repository hoặc merge request cung cấp. Vì thế, runner cần được cô lập phù hợp với mức độ tin cậy của mã. Không nên cấp runner có quyền truy cập production hoặc secrets nhạy cảm cho pipeline từ nguồn chưa được tin cậy.

### Secrets, artifact và cache

Trong cả hai mô hình, nhóm dự án chịu trách nhiệm quyết định secrets nào được dùng, job nào được phép nhận chúng, phạm vi biến, thời điểm luân chuyển và cách thu hồi khi có rò rỉ. Nền tảng có thể cung cấp cơ chế lưu biến và bảo vệ giá trị, nhưng không thể tự quyết định một secret có được cấp quá rộng hay bị in ra log bởi script hay không.

Nhóm cũng phải xác định artifact nào cần lưu, thời hạn lưu, ai được tải xuống và liệu artifact có chứa dữ liệu nhạy cảm hay không. Cache chủ yếu phục vụ tăng tốc và có thể được tạo lại; không nên dùng cache làm nơi lưu trữ dữ liệu cần bảo toàn lâu dài. Trên Self-Managed, đội vận hành còn phải quản lý dung lượng và tính sẵn sàng của hệ thống lưu trữ artifact, cache và bản sao lưu theo kiến trúc. Trên GitLab.com, việc lưu trữ nền tảng do GitLab vận hành theo chính sách dịch vụ, trong khi cấu hình và nội dung mà dự án đưa lên vẫn thuộc trách nhiệm của tổ chức.

## 3. Trách nhiệm thay đổi thế nào theo runner?

Mô hình cung cấp GitLab và mô hình runner là hai quyết định liên quan nhưng độc lập. Một tổ chức dùng GitLab.com vẫn có thể tự vận hành runner để truy cập mạng riêng. Một tổ chức dùng Self-Managed cũng có thể triển khai runner trên máy riêng với vòng đời và quyền hạn được quản lý độc lập.

| Nền tảng | Runner | Bên vận hành nền tảng GitLab | Bên vận hành môi trường runner |
|---|---|---|---|
| GitLab.com | Runner do GitLab cung cấp | GitLab | GitLab |
| GitLab.com | Runner tự quản lý | GitLab | Tổ chức |
| Self-Managed | Runner do tổ chức triển khai | Tổ chức | Tổ chức |

Ví dụ, một nhóm lưu mã nguồn trên GitLab.com nhưng cần triển khai vào máy chủ chỉ truy cập được qua mạng nội bộ. Runner do GitLab cung cấp có thể không có đường mạng tới máy chủ đó. Nhóm có thể triển khai runner trong mạng riêng, đăng ký runner với project hoặc group phù hợp, rồi giới hạn job có quyền sử dụng runner. Khi đó GitLab vẫn là dịch vụ do GitLab vận hành, còn máy chạy runner và kết nối tới mạng nội bộ do tổ chức quản lý.

Với Self-Managed, đội vận hành có thể đặt GitLab và runner trong các vùng mạng khác nhau. Cần xác định luồng kết nối, DNS, chứng chỉ, firewall, registry, kho artifact và đích triển khai. Không nên mở quyền truy cập mạng rộng hơn mức job cần dùng.

## 4. Pipeline `.gitlab-ci.yml` nằm ở đâu trong ranh giới trách nhiệm?

File `.gitlab-ci.yml` mô tả công việc cần thực hiện khi có sự kiện như push hoặc cập nhật merge request. GitLab đọc cấu hình, tạo pipeline và lập lịch job. Runner nhận job phù hợp, chuẩn bị môi trường thực thi, chạy script rồi gửi trạng thái, log và artifact trở lại GitLab.

Ví dụ sau yêu cầu job build chạy trên runner có tag `linux-docker`:

```yaml
stages:
  - build

build_application:
  stage: build
  tags:
    - linux-docker
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 7 days
```

Trong ví dụ này, nhóm dự án chịu trách nhiệm về stage, script, tag runner và chính sách lưu artifact. Tag `linux-docker` chỉ giúp job chọn runner có tag tương ứng; khai báo tag không tự tạo máy runner, không cài Docker và không cấp quyền truy cập vào môi trường triển khai. Đội vận hành runner phải bảo đảm có runner phù hợp, hoạt động và được phép nhận job đó.

Có thể hình dung luồng trách nhiệm như sau:

```mermaid
flowchart TD
    A[Push hoặc cập nhật merge request] --> B[GitLab đọc .gitlab-ci.yml]
    B --> C[GitLab tạo pipeline và lập lịch job]
    C --> D[Runner phù hợp nhận job]
    D --> E[Runner thực thi script]
    E --> F[Trả log, trạng thái và artifact]
    F --> G[GitLab hiển thị kết quả]
    H[Nhóm dự án quản lý YAML, quyền và secrets] -.-> B
    I[Đội vận hành quản lý nền tảng GitLab] -.-> B
    J[Đội vận hành runner quản lý máy và executor] -.-> D
```

Khi pipeline thất bại, cần xác định lớp gây lỗi trước khi chuyển xử lý. Lỗi cú pháp hoặc logic script thường thuộc nhóm sở hữu pipeline. Job không tìm thấy runner có thể liên quan đến tag, trạng thái runner hoặc quyền sử dụng. Runner hết dung lượng, mất kết nối hay executor lỗi thuộc phạm vi vận hành runner. GitLab Self-Managed không truy cập được do cơ sở dữ liệu hoặc lưu trữ gặp sự cố thuộc phạm vi vận hành nền tảng. Với GitLab.com, cần kiểm tra trạng thái dịch vụ và thông tin sự cố do GitLab công bố, đồng thời kiểm tra cấu hình dự án của mình.

## 5. Chọn mô hình theo nhu cầu vận hành

GitLab.com phù hợp khi tổ chức muốn sử dụng dịch vụ GitLab được quản lý sẵn và không muốn tự duy trì toàn bộ nền tảng. Đội ngũ có thể tập trung nhiều hơn vào repository, pipeline và quy trình phát hành. Tuy vậy, cần đánh giá chính sách dữ liệu, tích hợp danh tính, giới hạn dịch vụ, yêu cầu mạng và cách runner truy cập các hệ thống nội bộ.

GitLab Self-Managed phù hợp khi tổ chức cần kiểm soát sâu hơn vị trí triển khai, cấu hình instance, kết nối mạng hoặc lịch nâng cấp, đồng thời có năng lực vận hành nền tảng. Đổi lại, tổ chức phải đầu tư nhân lực và quy trình cho bảo trì, giám sát, sao lưu, khôi phục, bảo mật và lập kế hoạch dung lượng.

Trước khi quyết định, nhóm nên làm rõ các câu hỏi sau:

1. Dữ liệu repository, artifact, log và metadata được phép lưu ở đâu? Có yêu cầu về lưu trú dữ liệu hoặc thời hạn lưu không?
2. Tổ chức cần kết nối tới hệ thống nội bộ nào? Runner cần truy cập mạng riêng, registry hoặc môi trường production ra sao?
3. Ai chịu trách nhiệm trực vận hành, nâng cấp, vá lỗi, sao lưu và khôi phục? Có mục tiêu thời gian khôi phục (RTO) và điểm khôi phục (RPO) cụ thể không?
4. Cần tích hợp danh tính, quản lý khóa, kiểm toán hoặc cấu hình instance ở mức nào?
5. Có đủ năng lực cô lập runner, quản lý secrets và xử lý pipeline từ nhánh hoặc nguồn mã chưa được tin cậy không?
6. Tổng chi phí nào phù hợp hơn khi tính cả dịch vụ, hạ tầng, nhân lực vận hành, hỗ trợ và thời gian gián đoạn?

Không có mô hình nào tự động bảo đảm pipeline an toàn. Kết quả phụ thuộc vào cách tổ chức phân quyền, cô lập runner, quản lý secrets, kiểm soát thay đổi và vận hành quy trình phát hành.

## 6. Ví dụ thực tế

### Tình huống A: nhóm nhỏ dùng GitLab.com và runner do GitLab cung cấp

Một nhóm phát triển ứng dụng web lưu repository trên GitLab.com. Pipeline chạy kiểm thử và build trên runner do GitLab cung cấp, sau đó lưu artifact để phục vụ bước phát hành.

- GitLab vận hành dịch vụ GitLab và hạ tầng runner thuộc dịch vụ.
- Nhóm dự án viết `.gitlab-ci.yml`, duy trì script kiểm thử và build, xem xét thay đổi pipeline trong merge request.
- Nhóm quản lý thành viên, quyền project, biến CI/CD và nội dung artifact.
- Nhóm kiểm tra giới hạn sử dụng, chính sách lưu trữ và khả năng kết nối của runner tới các dịch vụ đích.

Nhóm giảm được công việc quản trị máy chủ GitLab và runner, nhưng vẫn phải chịu trách nhiệm với cấu hình, mã nguồn và dữ liệu mà pipeline xử lý.

### Tình huống B: GitLab.com kết hợp runner trong mạng riêng

Một tổ chức dùng GitLab.com để quản lý repository, nhưng môi trường staging chỉ cho phép kết nối từ mạng riêng. Tổ chức triển khai runner trong mạng đó và gắn runner với phạm vi project cần thiết.

GitLab tiếp tục vận hành nền tảng SaaS. Đội hạ tầng của tổ chức quản lý máy runner, cập nhật runner, executor, firewall, giám sát và khả năng truy cập staging. Nhóm dự án gắn tag phù hợp vào job, giới hạn biến triển khai và chỉ cho phép pipeline đáng tin cậy sử dụng runner có quyền vào staging. Nếu runner có thể truy cập production, quyền đó cần được bảo vệ chặt hơn và tách khỏi job kiểm thử thông thường.

### Tình huống C: Self-Managed trong hạ tầng doanh nghiệp

Một doanh nghiệp triển khai GitLab Self-Managed trên hạ tầng đám mây riêng của mình. Đội nền tảng quản lý instance, cơ sở dữ liệu, lưu trữ, chứng chỉ, sao lưu, giám sát và nâng cấp. Đội CI/CD vận hành runner trong các vùng mạng tương ứng với build, kiểm thử và triển khai. Các nhóm phát triển quản lý `.gitlab-ci.yml`, chất lượng script, artifact và secrets ở cấp dự án theo chính sách chung.

Doanh nghiệp cần kiểm tra định kỳ khả năng khôi phục từ bản sao lưu, tương thích khi nâng cấp, dung lượng lưu trữ, phân quyền quản trị và mức cô lập giữa runner. Chỉ có bản sao lưu thành công chưa đủ; quy trình khôi phục cần được thử nghiệm để xác nhận dữ liệu và dịch vụ có thể hoạt động trở lại.

## 7. Những nhầm lẫn thường gặp

- **“Dùng GitLab.com nghĩa là không cần vận hành gì.”** Tổ chức vẫn quản lý người dùng, quyền, pipeline, runner tự quản lý, secrets, artifact và quy trình phát hành.
- **“Self-Managed chỉ cần cài GitLab một lần.”** Nền tảng cần được cập nhật, giám sát, sao lưu, kiểm tra khôi phục, vá bảo mật và mở rộng theo tải.
- **“GitLab Runner chính là máy chủ GitLab.”** GitLab điều phối pipeline; Runner thực thi job. Hai thành phần có thể chạy trên hạ tầng khác nhau và có chủ sở hữu vận hành khác nhau.
- **“Thêm tag vào YAML sẽ tạo runner.”** Tag chỉ là tiêu chí chọn runner. Runner phù hợp phải được cài đặt, đăng ký, cấu hình và cấp quyền trước đó.
- **“Runner có thể truy cập mọi hệ thống nếu pipeline cần.”** Quyền mạng và quyền thông tin xác thực phải được cấp theo nhu cầu tối thiểu của từng job và môi trường.
- **“Artifact và cache có thể dùng thay cho bản sao lưu.”** Artifact phục vụ lưu kết quả pipeline; cache phục vụ tăng tốc. Cả hai không thay thế chiến lược sao lưu và khôi phục nền tảng.

## 8. Kết luận

GitLab.com chuyển phần vận hành nền tảng SaaS cho GitLab; GitLab Self-Managed đặt phần lớn trách nhiệm vận hành instance vào tổ chức. Trong cả hai mô hình, tổ chức vẫn chịu trách nhiệm quản trị dự án, thiết kế pipeline, bảo vệ secrets và kiểm soát cách mã được thực thi. Runner tạo thêm một ranh giới quan trọng: bên sở hữu máy thực thi phải bảo vệ, cập nhật, giám sát và kiểm soát quyền của môi trường đó.

Khi thiết kế quy trình GitLab CI/CD, hãy xác định rõ chủ sở hữu của nền tảng, project, runner, secrets, artifact và môi trường phát hành. Ranh giới trách nhiệm rõ ràng giúp nhóm chọn runner đúng, xử lý sự cố nhanh và tự động hóa giao phần mềm an toàn.
