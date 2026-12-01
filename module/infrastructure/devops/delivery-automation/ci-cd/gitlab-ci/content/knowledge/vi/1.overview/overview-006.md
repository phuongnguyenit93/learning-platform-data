# Mô hình thực thi: GitLab điều phối, runner nhận và chạy job

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Để hiểu một pipeline chạy như thế nào, cần phân biệt hai vai trò: **GitLab điều phối vòng đời pipeline và quyết định job nào đủ điều kiện chạy; GitLab Runner nhận job được giao và thực thi các lệnh trong môi trường do executor cung cấp.** Runner thường chủ động kết nối đến GitLab để hỏi việc. GitLab phản hồi bằng một job phù hợp khi runner đáp ứng các điều kiện của job đó.

Sau bài học, người học có thể mô tả đường đi của một job từ lúc pipeline được tạo đến khi kết quả quay về GitLab, giải thích cách GitLab ghép job với runner, phân biệt runner với executor, và xác định các nguyên nhân phổ biến khiến job ở trạng thái `pending`.

## 1. Các thành phần trong mô hình

### GitLab: nơi điều phối

GitLab nhận sự kiện khởi chạy pipeline, đọc cấu hình `.gitlab-ci.yml`, xác định job nào được tạo và khi nào chúng đủ điều kiện thực thi. Tùy cấu hình, pipeline có thể được khởi chạy bởi thao tác push, merge request, lịch chạy, trigger hoặc thao tác thủ công.

GitLab quản lý quan hệ phụ thuộc giữa các job. Với pipeline dùng `stages`, các stage được xử lý theo thứ tự và job ở stage sau thường chờ stage trước hoàn tất. Với `needs`, một job có thể bắt đầu khi các job được khai báo phụ thuộc đã hoàn tất, thay vì phải chờ toàn bộ stage trước. Các thuộc tính như `rules`, `only/except` trong cấu hình cũ, `when` và trạng thái phụ thuộc quyết định job có được tạo hoặc có thể bắt đầu hay không.

Khi một job đã sẵn sàng nhưng chưa có runner nhận, GitLab giữ job ở trạng thái `pending`. GitLab tiếp tục theo dõi trạng thái, kết quả, thời gian chạy và quan hệ phụ thuộc để cập nhật pipeline cũng như mở khóa các job tiếp theo.

### GitLab Runner: tác nhân nhận và thực thi job

GitLab Runner là chương trình chạy trên máy chủ, máy ảo, máy cá nhân hoặc hạ tầng container/Kubernetes. Runner xác thực với GitLab, liên tục yêu cầu công việc và nhận job khi được GitLab phân công. Runner thực hiện các bước cần thiết để chuẩn bị mã nguồn, khôi phục cache, tải artifact đầu vào, chạy script, tải kết quả lên và báo trạng thái về GitLab.

Runner không tự quyết định toàn bộ thứ tự của pipeline và cũng không tự tạo ra các job từ `.gitlab-ci.yml`. Nó thực thi job mà GitLab đã tạo và giao. Vì vậy, có một runner đang hoạt động chưa chắc mọi job đều chạy được: runner đó còn phải thuộc phạm vi được phép nhận job, thỏa mãn tags và các điều kiện bảo vệ, đồng thời còn năng lực xử lý.

Một máy có thể chạy một hoặc nhiều tiến trình/worker runner tùy cách cài đặt. Một runner có thể xử lý nhiều job đồng thời nếu cấu hình giới hạn và tài nguyên cho phép. Runner tự quản lý thường kết nối ra ngoài đến GitLab qua mạng; GitLab không cần mở kết nối vào máy runner để gửi lệnh trực tiếp trong mô hình polling thông thường.

### Executor: môi trường chạy job

Runner sử dụng một **executor** để tạo hoặc chọn môi trường thực thi. Executor quyết định script chạy ở đâu, mã nguồn được đặt ở đâu và môi trường được chuẩn bị, dọn dẹp như thế nào. Những executor thường gặp gồm:

| Executor | Cách chạy | Điểm cần cân nhắc |
| --- | --- | --- |
| Shell | Chạy lệnh trực tiếp trên máy cài Runner | Đơn giản, nhưng job có thể nhìn thấy tài nguyên và filesystem mà tài khoản hệ điều hành được cấp quyền truy cập |
| Docker | Chạy job trong container | Dễ chuẩn hóa môi trường theo image; vẫn cần bảo vệ Docker daemon, quyền mount và cấu hình privileged |
| Kubernetes | Tạo pod để chạy job trong cluster | Phù hợp với hạ tầng điều phối container; cần cấu hình quyền, namespace, tài nguyên và dọn pod hợp lý |
| SSH | Chạy job trên máy đích qua SSH | Phụ thuộc kết nối và quyền trên máy từ xa; cần quản lý khóa và môi trường đích cẩn thận |

Runner quản lý việc nhận job và điều khiển vòng đời thực thi; executor đảm nhiệm việc cung cấp môi trường phù hợp. Một GitLab Runner có thể được cấu hình với executor khác nhau tùy nhu cầu triển khai.

## 2. Đường đi của một job

Sơ đồ dưới đây mô tả luồng phổ biến của một job trong pipeline. Các bước chi tiết có thể khác đôi chút theo executor và cấu hình dự án.

```mermaid
flowchart TD
    A[Push, merge request hoặc trigger] --> B[GitLab đọc .gitlab-ci.yml]
    B --> C[GitLab tạo pipeline và xác định job]
    C --> D{Job đã đủ điều kiện chạy?}
    D -- Chưa --> E[Chờ điều kiện hoặc job phụ thuộc]
    E --> D
    D -- Rồi --> F[Job ở trạng thái pending]
    F --> G[Runner yêu cầu job từ GitLab]
    G --> H{Runner có đủ điều kiện?}
    H -- Không --> I[GitLab giữ job pending]
    I --> G
    H -- Có --> J[GitLab giao job cho Runner]
    J --> K[Executor chuẩn bị môi trường]
    K --> L[Checkout mã nguồn, cache và artifact đầu vào]
    L --> M[Chạy before_script và script]
    M --> N[Chạy after_script, tải artifact/cache và dọn dẹp]
    N --> O[Runner báo kết quả về GitLab]
    O --> P[GitLab cập nhật pipeline và job phụ thuộc]
```

### Bước 1: GitLab tạo pipeline và xác định job

Sự kiện khởi chạy khiến GitLab đọc cấu hình CI/CD của ref tương ứng. GitLab đánh giá các điều kiện tạo pipeline và job, sau đó xây dựng đồ thị phụ thuộc. Một job có thể chưa được tạo vì không khớp `rules`; cũng có thể đã được tạo nhưng chưa đến lượt chạy vì còn phụ thuộc vào job khác hoặc đang chờ thao tác thủ công.

Điều này giải thích vì sao không phải mọi job được viết trong file cấu hình đều xuất hiện trong mọi pipeline. Runner chỉ có thể nhận một job đã tồn tại và đang đủ điều kiện thực thi.

### Bước 2: Runner yêu cầu công việc

Runner sử dụng thông tin xác thực đã cấu hình để gửi yêu cầu đến GitLab. Cơ chế polling cho phép Runner hỏi GitLab xem có job nào phù hợp hay không. Với long polling, yêu cầu có thể được giữ mở trong một khoảng thời gian để GitLab phản hồi khi có công việc, giúp giảm số lần hỏi liên tục.

GitLab kiểm tra các điều kiện của job và runner. Nếu chưa tìm được runner phù hợp, job tiếp tục ở trạng thái `pending`; Runner không thể tự lấy một job chỉ vì nó nhìn thấy pipeline.

### Bước 3: GitLab ghép job với runner

Một runner chỉ nhận được job khi thỏa mãn các điều kiện liên quan. Những điều kiện thường cần kiểm tra gồm:

- **Phạm vi runner:** runner cấp project, group hoặc instance phải được bật và có quyền phục vụ project chứa job.
- **Tags:** mọi tag khai báo trong `tags` của job phải có trong danh sách tag của runner. Ví dụ, job yêu cầu `linux` và `docker` cần runner có cả hai tag.
- **Job không có tag:** runner phải được cấu hình cho phép nhận job không gắn tag (`run untagged`).
- **Protected runner:** nếu runner được đánh dấu protected, runner chỉ nhận job từ ref được bảo vệ theo quy tắc của GitLab.
- **Trạng thái và năng lực:** runner phải hoạt động, không bị pause hoặc vô hiệu hóa, và còn chỗ theo các giới hạn đồng thời đã cấu hình.

Ví dụ, một runner có tags `linux`, `docker`, `amd64` có thể đáp ứng job yêu cầu `linux` và `docker`. Runner chỉ có tag `linux` không đáp ứng job này. Tags thể hiện loại môi trường hoặc năng lực mà job cần; chúng không tự cài đặt phần mềm hay tạo ra môi trường đó. Quản trị viên phải cấu hình máy runner và executor sao cho tags phản ánh đúng năng lực thực tế.

### Bước 4: Runner chuẩn bị môi trường

Sau khi nhận job, Runner yêu cầu executor chuẩn bị môi trường. Tùy executor, đây có thể là một thư mục làm việc trên máy, một container hoặc một pod. Runner chuẩn bị mã nguồn theo chiến lược checkout của job, khôi phục cache nếu có và tải artifact từ các job phụ thuộc đã khai báo.

Cache và artifact có mục đích khác nhau. Cache thường giúp tái sử dụng dữ liệu như thư viện đã tải để rút ngắn những lần chạy sau; artifact là đầu ra của job được lưu để tải xuống hoặc chuyển cho job khác. Việc một job có tải artifact nào hay không phụ thuộc vào cấu hình quan hệ phụ thuộc và artifact của pipeline.

### Bước 5: Runner chạy các lệnh của job

Runner thực thi các phần script theo thứ tự của vòng đời job. Trong cấu hình thông thường, `before_script` chạy trước các lệnh trong `script`; `after_script` chạy ở giai đoạn sau script. Sau đó Runner xử lý việc tải artifact/cache được cấu hình và dọn dẹp tài nguyên của executor.

Ví dụ, cấu hình dưới đây yêu cầu một runner có đủ hai tag `linux` và `docker`:

```yaml
build-app:
  stage: build
  tags:
    - linux
    - docker
  image: node:22
  before_script:
    - npm ci
  script:
    - npm run build
  artifacts:
    paths:
      - dist/
```

GitLab tạo job `build-app` khi các điều kiện pipeline cho phép. Runner phù hợp nhận job, executor Docker chuẩn bị môi trường theo image, rồi Runner thực hiện các lệnh. Thư mục `dist/` được khai báo là artifact để GitLab lưu kết quả sau job. Việc job có thực sự chạy được còn phụ thuộc runner có executor Docker hoạt động và có thể tải image cũng như truy cập các tài nguyên cần thiết.

### Bước 6: Runner gửi kết quả về GitLab

Khi các bước thực thi kết thúc, Runner gửi trạng thái và thông tin kết quả về GitLab. Job có thể thành công (`success`), thất bại (`failed`) hoặc bị hủy (`canceled`). GitLab cập nhật giao diện pipeline, ghi nhận log và artifact, rồi đánh giá các job phụ thuộc tiếp theo. Nếu job thất bại, các job phía sau sẽ được xử lý theo quan hệ phụ thuộc và chính sách `when` tương ứng.

Runner giải phóng môi trường thực thi theo cách executor hỗ trợ. Với môi trường tạm thời, chẳng hạn container hoặc pod dành riêng cho job, bước dọn dẹp giúp tránh để lại tài nguyên không cần thiết. Với Shell executor, thư mục và tài nguyên trên máy chủ cần được quản lý cẩn thận vì môi trường thường tồn tại lâu hơn một job.

## 3. Phạm vi và cách chọn runner

GitLab hỗ trợ nhiều phạm vi runner để tổ chức năng lực thực thi:

- **Project runner** phục vụ một project cụ thể. Cách này phù hợp khi project cần môi trường chuyên biệt hoặc cần giới hạn quyền truy cập.
- **Group runner** có thể phục vụ các project trong group theo cấu hình và quyền được bật. Cách này giúp chia sẻ hạ tầng cho nhiều project cùng nhóm.
- **Instance runner** được quản trị ở cấp GitLab instance và có thể phục vụ các project được phép sử dụng loại runner này.

Một project có thể có nhiều runner với năng lực khác nhau. Ví dụ, runner Linux dùng Docker có thể chạy build và test thông thường; runner chuyên dụng có quyền truy cập môi trường triển khai chỉ nên nhận các job được giới hạn rõ ràng. Việc chọn runner là kết quả của phạm vi được phép, tags, cờ protected, trạng thái và năng lực còn trống.

Ví dụ cấu hình job:

```yaml
test-linux:
  stage: test
  tags: [linux, docker]
  script:
    - ./run-tests.sh

deploy-production:
  stage: deploy
  tags: [production-deploy]
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./deploy-production.sh
```

Job kiểm thử yêu cầu runner có cả tag `linux` và `docker`. Job triển khai yêu cầu tag `production-deploy` và chỉ được tạo khi điều kiện nhánh mặc định đúng. Để giới hạn quyền triển khai, quản trị viên có thể dùng runner protected và biến CI/CD protected phù hợp với ref được bảo vệ. Tag chỉ giúp chọn runner; bản thân tag không phải cơ chế phân quyền bảo mật. Quyền truy cập thật sự phải được thiết lập bằng phạm vi runner, protected runner, protected variables, quyền project và cấu hình hạ tầng.

## 4. Năng lực xử lý và tính đồng thời

Một runner không nhất thiết chỉ chạy một job tại một thời điểm. GitLab Runner có các giới hạn điều khiển số job có thể xử lý đồng thời. Trong cấu hình `config.toml`, ba tham số thường gặp là:

- `concurrent`: giới hạn tổng số job có thể chạy đồng thời trên tiến trình Runner.
- `limit`: giới hạn số job đồng thời của một cấu hình runner cụ thể.
- `request_concurrency`: giới hạn số yêu cầu đồng thời dùng để hỏi GitLab cấp job.

Tăng số job đồng thời có thể rút ngắn thời gian chờ của pipeline, nhưng cũng làm tăng nhu cầu CPU, RAM, dung lượng đĩa và băng thông. Nếu executor tạo container hoặc pod, hạ tầng bên dưới còn phải đủ tài nguyên để khởi tạo và chạy chúng. Vì vậy, cấu hình concurrency cần dựa trên năng lực thực tế của máy và đặc điểm job; tăng giới hạn quá cao có thể làm nhiều job cùng chậm hoặc thất bại do thiếu tài nguyên.

Khi có nhiều job pending, hãy kiểm tra cả số runner phù hợp lẫn giới hạn đồng thời. Một runner online nhưng đã đạt giới hạn vẫn chưa thể nhận thêm job. Tương tự, `request_concurrency` quá thấp có thể làm giảm tốc độ runner phát hiện job mới trong một số cấu hình polling.

## 5. Ranh giới bảo mật khi chạy job

Job thực thi các lệnh do repository và cấu hình pipeline cung cấp. Vì vậy, bất kỳ ai có thể thay đổi script được chạy trên một runner đều có thể tác động đến tài nguyên mà runner đó truy cập được. Mức độ rủi ro phụ thuộc executor, tài khoản hệ điều hành, quyền container/pod, mạng, filesystem và thông tin xác thực được đưa vào job.

Một số nguyên tắc cần áp dụng:

1. Chỉ cấp cho runner quyền truy cập project và tài nguyên cần thiết. Tách runner chuyên dụng cho build/test khỏi runner có quyền triển khai production.
2. Dùng protected runner và protected variables cho công việc chỉ được phép chạy trên branch hoặc tag được bảo vệ. Kiểm soát kỹ pipeline từ fork và merge request không đáng tin cậy trước khi cho chúng chạy trên runner có secrets.
3. Không bật privileged mode hoặc mount thư mục nhạy cảm nếu job không thực sự cần. Với Shell executor, giới hạn quyền tài khoản chạy Runner và tránh dùng chung máy với dữ liệu quan trọng.
4. Không ghi secrets vào script, artifact hoặc log. Dùng biến CI/CD có phạm vi và quyền phù hợp; che giá trị trong log là một lớp hỗ trợ, không thay thế việc bảo vệ quyền truy cập.
5. Cập nhật GitLab Runner và image thực thi, giới hạn quyền mạng, đồng thời dọn dẹp môi trường sau job.

Executor tạo ra ranh giới vận hành, nhưng không tự động bảo đảm job an toàn. Container thông thường vẫn dùng chung kernel của máy chủ; cấu hình Docker privileged hoặc mount socket Docker có thể mở rộng đáng kể quyền của job. Kubernetes cũng cần giới hạn service account, quyền pod và truy cập secret. Hãy xem runner là một phần của vùng tin cậy trong hệ thống CI/CD.

## 6. Chẩn đoán job không được thực thi

Khi job ở trạng thái `pending` lâu, hãy kiểm tra theo thứ tự sau:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không có runner phù hợp | Project chưa được bật runner hoặc runner nằm ngoài phạm vi phục vụ | Kiểm tra runner được gán cho project, group hoặc instance và quyền sử dụng |
| Job có tags nhưng runner không nhận | Thiếu ít nhất một tag cần thiết | So sánh toàn bộ `tags` của job với tags của runner |
| Job không có tags nhưng vẫn pending | Runner không cho phép nhận job untagged | Kiểm tra tùy chọn `run untagged` của runner |
| Job chạy trên protected ref nhưng runner không nhận | Trạng thái protected hoặc điều kiện ref không khớp | Kiểm tra cờ protected của runner và trạng thái branch/tag |
| Runner không xuất hiện online hoặc không nhận việc | Runner bị pause, lỗi xác thực, mất mạng hoặc không liên lạc được với GitLab | Kiểm tra trạng thái runner, log tiến trình, token và kết nối mạng |
| Runner online nhưng job vẫn chờ | Đã đạt giới hạn job đồng thời hoặc thiếu tài nguyên | Kiểm tra `concurrent`, `limit`, `request_concurrency` và tài nguyên máy |
| Job đã chạy nhưng thất bại khi chuẩn bị | Executor, image, quyền truy cập, checkout hoặc kết nối đến dịch vụ phụ thuộc có vấn đề | Đọc log job và log Runner tại bước chuẩn bị môi trường |

Hãy phân biệt job `pending` với job đã `running` nhưng thất bại. `pending` thường chỉ ra vấn đề về điều kiện ghép runner hoặc năng lực xử lý. Khi job đã chạy, log của job thường cho biết lỗi xảy ra trong bước checkout, khởi tạo executor, tải image, tải dependency hay thực thi script.

## 7. Những nhầm lẫn thường gặp

- **“Runner tự đọc file `.gitlab-ci.yml` rồi quyết định job tiếp theo.”** GitLab đọc và điều phối pipeline; Runner nhận job đã được GitLab giao.
- **“Runner online thì mọi job đều có thể chạy.”** Job còn phải khớp phạm vi, tags, trạng thái protected và giới hạn năng lực.
- **“Tag là một cơ chế bảo mật.”** Tag là tiêu chí ghép job với runner. Muốn giới hạn quyền cần cấu hình phạm vi, protected runner, biến bảo vệ và quyền hạ tầng.
- **“Docker executor bảo đảm job được cách ly hoàn toàn.”** Container có ranh giới riêng nhưng vẫn phụ thuộc kernel và cấu hình máy chủ; privileged mode và mount nhạy cảm có thể phá vỡ kỳ vọng cách ly.
- **“Artifact và cache là một.”** Artifact lưu đầu ra của job để dùng hoặc tải về; cache chủ yếu tái sử dụng dữ liệu nhằm tăng tốc các lần chạy.

Khi đọc log pipeline, hãy lần theo ba câu hỏi: **GitLab đã tạo job và cho phép job chạy chưa? Runner nào đủ điều kiện nhận job? Executor đã chuẩn bị và thực thi job đến bước nào?** Cách tách ba câu hỏi này giúp khoanh vùng lỗi nhanh hơn và làm rõ trách nhiệm giữa GitLab, Runner và hạ tầng thực thi.
