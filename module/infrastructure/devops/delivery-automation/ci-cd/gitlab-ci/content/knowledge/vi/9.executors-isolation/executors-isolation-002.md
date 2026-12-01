# Shell executor và hệ quả của việc dùng chung máy chủ

## Mục tiêu

Sau bài này, bạn có thể mô tả cách GitLab Runner dùng Shell executor để thực thi job trực tiếp trên máy chủ, nhận biết những tài nguyên job có thể truy cập và đánh giá rủi ro khi nhiều project dùng chung một máy. Bạn cũng sẽ biết khi nào Shell executor phù hợp và cách giới hạn phạm vi ảnh hưởng bằng tài khoản, runner, quyền truy cập và chính sách pipeline.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`. Executor quyết định môi trường mà runner dùng để chạy script của job. Chọn executor ảnh hưởng trực tiếp đến mức độ cô lập, tính lặp lại của build, tốc độ thực thi và trách nhiệm vận hành máy chủ.

## Shell executor hoạt động như thế nào?

Với Shell executor, GitLab Runner lấy job từ GitLab rồi thực thi các lệnh `script` trực tiếp bằng shell được cấu hình trên máy cài runner. Runner không tạo container hoặc máy ảo riêng cho từng job. Các lệnh chạy dưới tài khoản hệ điều hành mà dịch vụ GitLab Runner sử dụng.

Trên Linux, tài khoản dịch vụ mặc định thường là `gitlab-runner`; trên Windows, job chạy dưới tài khoản được cấu hình cho dịch vụ runner. Tài khoản này quyết định job có thể đọc, ghi, chạy chương trình hoặc truy cập tài nguyên nào trên máy chủ.

Ví dụ, job sau dùng Shell executor để chạy lệnh trên host:

```yaml
stages:
  - verify

host_check:
  stage: verify
  tags:
    - shell-linux
  script:
    - whoami
    - uname -a
    - node --version
    - npm ci
    - npm test
```

Trong ví dụ, `whoami` cho biết tài khoản thực thi, `uname -a` hiển thị thông tin hệ điều hành và `node --version` kiểm tra công cụ có sẵn trên máy. Các lệnh `npm` dùng Node.js được cài trên host. Job không nhận một image Node.js riêng như khi dùng Docker executor.

Luồng thực thi cơ bản:

```mermaid
flowchart TD
    A[GitLab tạo job] --> B[Runner nhận job]
    B --> C[Shell executor tạo script]
    C --> D[Shell chạy script trên host]
    D --> E[Job dùng quyền của tài khoản runner]
    E --> F[Log và trạng thái gửi về GitLab]
```

Shell executor phù hợp với các công việc đơn giản, cần truy cập trực tiếp hệ điều hành hoặc triển khai lên máy đã cài runner. Cấu hình ban đầu tương đối gọn và không cần dịch vụ container runtime. Đổi lại, runner quản lý môi trường thực thi và mức độ cô lập thấp hơn các executor tạo container hoặc máy ảo.

## Workspace riêng không đồng nghĩa với cô lập bảo mật

GitLab Runner thường tạo thư mục làm việc cho job và project. Điều đó giúp tổ chức source code, build output và log theo từng lần chạy. Tuy nhiên, thư mục làm việc riêng không biến job thành một môi trường bảo mật độc lập.

Vì job chạy trực tiếp trên cùng hệ điều hành và dưới tài khoản dịch vụ runner, job có thể truy cập mọi tài nguyên mà tài khoản đó được phép truy cập. Nếu nhiều job dùng chung tài khoản runner, chúng có cùng phạm vi quyền hệ điều hành, dù thư mục build của chúng khác nhau.

Ví dụ, nếu tài khoản runner được phép đọc `/opt/deploy/config.yml`, thì script của bất kỳ job nào chạy dưới tài khoản đó cũng có thể đọc tệp này. Nếu tài khoản có quyền ghi vào thư mục dùng chung, job có thể thay đổi nội dung mà một job khác sử dụng sau đó.

Shell executor không tự tạo ranh giới filesystem, process, network hoặc kernel giữa các job. Những giới hạn này phải được thiết kế bằng quyền hệ điều hành, cấu hình máy chủ, firewall, tài khoản riêng hoặc một cơ chế cô lập khác.

## Hệ quả khi nhiều project dùng chung máy chủ

Khi nhiều project hoặc nhóm người dùng cùng sử dụng một Shell runner, các job chia sẻ một host và thường chạy dưới cùng tài khoản dịch vụ. Điều này tạo ra một số hệ quả cần tính đến:

| Tài nguyên dùng chung | Hệ quả có thể xảy ra |
| --- | --- |
| Filesystem | Job có thể đọc hoặc sửa các tệp khác mà tài khoản runner được phép truy cập; dữ liệu ngoài workspace có thể tồn tại sau job. |
| Process | Job có thể nhìn thấy hoặc tác động đến process mà tài khoản runner có quyền quản lý, chẳng hạn dừng process hoặc chiếm tài nguyên. |
| Network | Job có thể kết nối tới các dịch vụ mà host truy cập được, bao gồm endpoint nội bộ hoặc dịch vụ quản trị nếu mạng cho phép. |
| Công cụ và dependency | Job dùng phiên bản compiler, runtime, package manager và thư viện cài trên host; thay đổi môi trường có thể ảnh hưởng job tiếp theo. |
| Cache và thư mục tạm | Nhiều job có thể dùng chung cache hoặc vùng lưu trữ theo cấu hình; dữ liệu cũ hoặc quyền truy cập rộng có thể gây xung đột hay lộ thông tin. |
| CPU, RAM và disk | Các job đồng thời cạnh tranh tài nguyên, làm build chậm, hết dung lượng hoặc ảnh hưởng dịch vụ khác trên máy. |
| Secrets và credentials | Nếu tài khoản runner có thể đọc khóa hoặc biến môi trường lưu trên host, nhiều job có thể tiếp cận chúng. |

Runner có thể tạo thư mục build khác nhau cho từng job, nhưng không nên coi đường dẫn đó là ranh giới bảo mật. Việc dọn workspace phụ thuộc chiến lược Git và cấu hình runner; các thay đổi ở nơi khác trên host, process nền, package cài toàn hệ thống hoặc dữ liệu trong thư mục dùng chung có thể vẫn còn.

Ví dụ, một job chạy `npm install -g` có thể thay đổi package toàn cục nếu tài khoản runner có quyền ghi vào vị trí cài đặt. Job sau có thể sử dụng phiên bản package mới và cho kết quả khác trước đó. Tương tự, một script ghi vào thư mục tạm chung với tên cố định có thể ghi đè dữ liệu của job chạy đồng thời.

## Rủi ro khi chạy mã không đáng tin cậy

Job CI thực thi mã do repository cung cấp. Nếu runner Shell dùng chung cho nhiều project, mã trong một project có thể chạy với quyền của tài khoản runner trên host. Một pipeline từ nhánh hoặc merge request không đáng tin cậy có thể đọc tệp mà tài khoản runner được phép đọc, sửa dữ liệu dùng chung hoặc gọi dịch vụ nội bộ mà host truy cập được.

Vì vậy, không nên dùng một Shell runner có quyền rộng cho cả mã nguồn đáng tin cậy và mã nguồn bên ngoài. Đặc biệt, không dùng runner chứa credentials triển khai production để chạy job từ fork hoặc merge request chưa được tin cậy.

Trước khi cho job chạy trên Shell runner, hãy xác định:

- Ai có quyền tạo pipeline hoặc đưa thay đổi vào ref mà runner phục vụ?
- Job có thể đọc được tệp, biến môi trường, SSH key hoặc credential nào trên host?
- Tài khoản runner có quyền `sudo`, quyền ghi vào thư mục hệ thống hoặc quyền điều khiển service không?
- Host có kết nối đến production, database nội bộ hoặc hệ thống quản trị nào?
- Nhiều project có cùng dùng runner và cùng tài khoản dịch vụ hay không?

Phạm vi quyền của tài khoản runner càng rộng thì hậu quả của một job độc hại hoặc bị xâm nhập càng lớn.

## Biện pháp vận hành an toàn

### Tách runner theo mức độ tin cậy

Ưu tiên runner riêng cho project hoặc nhóm project có cùng mức độ tin cậy. Tách runner phục vụ build thông thường khỏi runner có quyền triển khai production. Không dùng một Shell runner dùng chung cho mã nguồn công khai và các công việc có quyền truy cập hệ thống nhạy cảm.

Dùng tags để định tuyến job đến đúng runner, ví dụ `shell-build` cho build trên host và `shell-deploy-prod` cho job triển khai. Tags chỉ là cơ chế chọn runner; cần kết hợp với phạm vi runner, quyền project, protected runner và quy tắc bảo vệ branch/tag.

```yaml
build_on_shell:
  stage: build
  tags:
    - shell-build
  script:
    - ./ci/build.sh

deploy_production:
  stage: deploy
  tags:
    - shell-deploy-prod
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./ci/deploy-production.sh
```

Ví dụ minh họa việc định tuyến. Để bảo vệ production, cần cấu hình thêm protected branch/tag, quyền sử dụng runner và protected environment theo chính sách của project. Điều kiện branch trong `rules` tự nó không tạo ranh giới bảo mật.

### Giới hạn quyền của tài khoản dịch vụ

Chạy GitLab Runner bằng tài khoản riêng, không dùng tài khoản quản trị máy chủ. Chỉ cấp quyền đọc/ghi vào thư mục build, cache và những thư mục mà job thật sự cần. Tránh cấp `sudo` không giới hạn hoặc quyền sửa cấu hình runner cho job thông thường.

Nếu job cần thao tác đặc quyền, hãy tách thao tác đó thành một quy trình được kiểm soát riêng. Không cấp quyền quản trị host cho toàn bộ job chỉ vì một bước triển khai cần quyền cao.

### Giới hạn tài nguyên và kết nối mạng

Đặt runner trên máy dành riêng cho CI khi có thể. Dùng firewall để giới hạn kết nối đi tới dịch vụ cần thiết, tránh để runner truy cập rộng vào mạng nội bộ. Theo dõi dung lượng disk, CPU, RAM và số job chạy đồng thời; đặt concurrency phù hợp với năng lực host.

Với job có thể ghi dữ liệu vào thư mục dùng chung, dùng đường dẫn riêng theo project hoặc pipeline ID, đặt quyền truy cập tối thiểu và dọn dữ liệu theo chính sách. Tránh dùng tên tệp cố định trong thư mục tạm cho các job chạy song song.

### Quản lý secrets và dữ liệu nhạy cảm

Không lưu SSH private key, token hoặc mật khẩu trực tiếp trong repository hay file trên host mà mọi job đều có thể đọc. Dùng CI/CD variables hoặc secret manager tích hợp với quyền truy cập phù hợp. Đánh dấu biến nhạy cảm bằng các thuộc tính masked/hidden khi được hỗ trợ, dùng protected cho ref được bảo vệ và chỉ cung cấp secret cho job thực sự cần.

Ngay cả khi secret được inject vào một job, các job khác chạy dưới cùng tài khoản hệ điều hành vẫn có thể có quyền truy cập vào process hoặc tệp nếu host và quyền hệ thống không cô lập chúng. Vì vậy, quản lý secret cần đi cùng việc tách runner và giảm quyền hệ điều hành.

### Dọn dẹp và duy trì môi trường

Giữ phiên bản GitLab Runner, hệ điều hành và công cụ build được cập nhật. Dùng cấu hình cài đặt có thể tái tạo, ghi nhận phiên bản compiler/runtime và kiểm tra định kỳ các thư mục build, cache, log và tệp tạm. Khi job cài hoặc thay đổi công cụ trên host, cần có quy trình quản lý thay đổi để tránh ảnh hưởng ngoài dự kiến.

## Khi nào nên dùng Shell executor?

| Tình huống | Mức độ phù hợp | Lý do |
| --- | --- | --- |
| Build đơn giản trên máy CI chuyên dụng, chỉ chạy mã đáng tin cậy | Phù hợp | Cấu hình gọn và dùng trực tiếp công cụ trên host. |
| Triển khai lên chính máy chủ cài runner | Có thể phù hợp | Job cần truy cập trực tiếp service hoặc tệp trên host; cần giới hạn quyền triển khai. |
| Nhiều project không liên quan hoặc có mức độ tin cậy khác nhau dùng chung runner | Rủi ro cao | Job chia sẻ tài khoản và tài nguyên host, khó tạo ranh giới bảo mật. |
| Chạy mã từ fork hoặc merge request bên ngoài | Không phù hợp trên runner có quyền rộng | Mã chưa tin cậy có thể truy cập tài nguyên mà tài khoản runner được phép dùng. |
| Cần môi trường sạch, lặp lại và cô lập theo job | Nên cân nhắc executor khác | Container hoặc VM có thể cung cấp ranh giới và môi trường tái tạo rõ hơn khi cấu hình đúng. |

Docker executor thường tạo môi trường container cho job; Kubernetes executor chạy job trong pod; các executor dựa trên máy ảo có thể cung cấp ranh giới mạnh hơn tùy cấu hình. Tuy nhiên, container và VM cũng cần được cấu hình an toàn, cập nhật và giới hạn quyền. Việc đổi executor không tự động giải quyết mọi rủi ro nếu vẫn chia sẻ secret, volume hoặc quyền truy cập rộng.

## Bài thực hành

1. Tạo một Shell runner trên máy thử nghiệm và xác định tài khoản hệ điều hành mà dịch vụ runner sử dụng.
2. Tạo job in ra `whoami`, thư mục hiện tại và phiên bản một công cụ có sẵn trên host.
3. Tạo hai job chạy trên cùng runner; quan sát chúng sử dụng cùng môi trường hệ điều hành và đánh giá ảnh hưởng khi cả hai cùng ghi vào một thư mục tạm.
4. Kiểm tra tags, phạm vi runner, tùy chọn nhận job không tag và quyền của tài khoản dịch vụ.
5. Tạo một runner riêng cho job triển khai thử nghiệm; dùng tag và protected ref để giới hạn job có thể được định tuyến tới runner đó.
6. Kiểm tra log, cache, workspace và các tệp tạm sau khi job hoàn tất; xác định dữ liệu nào được dọn và dữ liệu nào còn trên host.

Khi hoàn thành, bạn có thể quyết định Shell executor có phù hợp với workload hay không và giải thích hệ quả của việc nhiều project dùng chung máy chủ. Điểm cần kiểm soát là tài khoản hệ điều hành, tài nguyên host, mã nguồn được phép chạy và quyền truy cập mà runner mang theo.
