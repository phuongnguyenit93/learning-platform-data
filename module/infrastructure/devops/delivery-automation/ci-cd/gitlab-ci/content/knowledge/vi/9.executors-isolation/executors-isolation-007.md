# Cô lập job từ mã không tin cậy và tránh dùng chung bí mật

Pipeline CI/CD thường chạy mã do nhiều người đóng góp: commit từ nhánh feature, merge request từ fork, script build, test và các dependency bên ngoài. Một job có thể thực thi lệnh tùy ý trong repository. Nếu job đó chạy trên máy có quyền truy cập secrets, Docker socket, mạng nội bộ hoặc file của project khác, mã không tin cậy có thể sử dụng những quyền này để đọc dữ liệu hoặc tác động đến hệ thống.

Bài học thuộc chương **Executor và cô lập** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai; đồng thời quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào cách cô lập job từ mã không tin cậy và giữ bí mật trong đúng phạm vi cần thiết.

## Mục tiêu

Sau bài học, bạn có thể:

- Nhận diện rủi ro khi job từ merge request hoặc nhánh không tin cậy chạy trên runner dùng chung.
- So sánh mức cô lập của Shell, Docker và Kubernetes executor.
- Tách workload không tin cậy khỏi runner và môi trường có secrets.
- Giới hạn quyền của CI/CD variables, job token, cache và artifact.
- Thiết kế pipeline có vùng kiểm thử không bí mật và vùng phát hành được bảo vệ.
- Kiểm tra cấu hình runner, quyền truy cập mạng và luồng dữ liệu trước khi cho phép chạy job.

## 1. Vì sao mã CI có thể trở thành rủi ro bảo mật?

GitLab Runner thực thi các lệnh được định nghĩa trong `.gitlab-ci.yml` và những script mà repository gọi tới. Một thay đổi trong file pipeline, shell script, package lifecycle hook hoặc dependency có thể làm job chạy lệnh ngoài dự kiến.

Ví dụ, một merge request thay đổi script kiểm thử để đọc biến môi trường rồi gửi nội dung ra một máy chủ bên ngoài. Nếu pipeline của merge request có quyền đọc deployment token, mã độc có thể lấy token ngay cả khi biến được đánh dấu masked. Masking chủ yếu giúp che giá trị trong log; nó không ngăn chương trình đang chạy đọc biến trong môi trường.

Các tài sản thường cần bảo vệ:

- **Secrets:** deployment token, cloud credentials, signing key, registry password, private key và thông tin kết nối dịch vụ.
- **Runner host:** file cấu hình, Docker socket, thư mục mount, credentials của hệ điều hành và dữ liệu job khác.
- **Mạng nội bộ:** registry riêng, database, hệ thống quản trị, metadata endpoint hoặc dịch vụ chỉ dành cho production.
- **Dữ liệu pipeline:** artifact, cache, log và dotenv report có thể chứa thông tin nhạy cảm hoặc nội dung bị sửa đổi.
- **Project khác:** token, workspace hoặc tài nguyên mà runner dùng chung có thể truy cập.

Mô hình đe dọa cần xét cả mã nguồn do contributor gửi, dependency bị xâm nhập và script pipeline bị thay đổi. Một job kiểm thử thông thường cũng là mã thực thi và cần được cấp quyền tối thiểu.

## 2. Ranh giới tin cậy trong một pipeline

Hãy chia pipeline theo mức độ tin cậy và quyền mà job cần. Một mô hình thực tế gồm hai vùng:

| Vùng | Loại công việc | Quyền nên có |
| --- | --- | --- |
| Kiểm thử mã không tin cậy | Lint, unit test, static analysis cho merge request hoặc nhánh feature | Không có production secrets, không truy cập mạng nội bộ nhạy cảm, runner cô lập và có thể tái tạo |
| Phát hành mã đã được duyệt | Đóng gói release, ký, deploy staging/production | Chỉ chạy trên ref được bảo vệ, runner chuyên dụng, secrets giới hạn và phê duyệt phù hợp |

Luồng công việc minh họa:

```mermaid
flowchart TD
    A["Merge request / mã chưa tin cậy"] --> B["Runner kiểm thử cô lập"]
    B --> C["Lint, test, scan không dùng secrets"]
    C --> D["Review và merge vào protected branch"]
    D --> E["Pipeline phát hành"]
    E --> F["Protected runner"]
    F --> G["Secrets tối thiểu và phê duyệt"]
    G --> H["Deploy môi trường được bảo vệ"]
```

Ranh giới này cần được thực thi bằng quyền project, runner, protected refs, CI/CD variables và chính sách phê duyệt. Chỉ chia job thành hai stage hoặc đặt tên runner là `secure` chưa tạo ra ranh giới bảo mật.

## 3. Hiểu mức cô lập của từng executor

Executor xác định runner thực thi job trong môi trường nào. Mỗi loại có đặc tính và giới hạn riêng:

| Executor | Cách thực thi | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Shell | Lệnh chạy trực tiếp trên máy cài GitLab Runner, thường dưới tài khoản dịch vụ runner | Job có thể truy cập file và tiến trình mà tài khoản runner được phép dùng; các job cùng tài khoản có thể ảnh hưởng lẫn nhau |
| Docker | Job chạy trong container | Cần kiểm soát privileged mode, Docker socket, host volume, host network, quyền container và kernel dùng chung |
| Kubernetes | Job chạy trong pod trên cluster | Cần giới hạn namespace, service account, RBAC, pod security, network policy, volume và resource quota |

### Shell executor

Shell executor có ít lớp cách ly hơn vì job chạy trực tiếp trên host. Nếu một job độc hại có thể đọc thư mục làm việc, biến môi trường hoặc file mà tài khoản runner truy cập được, dữ liệu đó có thể bị lấy đi. Việc GitLab tạo thư mục build riêng không phải ranh giới bảo mật giữa các workload không tin cậy.

Không nên dùng cùng một Shell runner cho mã không tin cậy và job có secrets hoặc quyền production. Nếu buộc phải dùng Shell executor, hãy dành máy riêng cho một ranh giới tin cậy, dùng tài khoản hệ điều hành quyền thấp, không chia sẻ thư mục nhạy cảm và tái tạo máy sau workload không tin cậy.

### Docker executor

Docker executor cung cấp môi trường container riêng cho job và thường giảm khả năng truy cập trực tiếp file host. Tuy nhiên, container không tự động là sandbox an toàn tuyệt đối. Rủi ro tăng mạnh nếu runner bật privileged mode, mount thư mục host nhạy cảm, gắn Docker socket hoặc cấp quyền mạng và thiết bị rộng.

Đối với job từ merge request không tin cậy:

- Tắt privileged mode trừ khi có lý do kỹ thuật đã được đánh giá.
- Không mount `/var/run/docker.sock` hoặc thư mục host chứa secrets.
- Không dùng host network hoặc thêm Linux capabilities ngoài nhu cầu.
- Dùng image tin cậy, cập nhật thường xuyên và cố định phiên bản phù hợp.
- Dùng runner host riêng hoặc worker tạm thời cho workload không tin cậy.

### Kubernetes executor

Kubernetes executor thường tạo pod cho mỗi job, giúp tách workspace và giới hạn tài nguyên. Tuy nhiên, pod cùng cluster vẫn có thể chia sẻ kernel và hạ tầng. Cấu hình sai service account, RBAC, hostPath hoặc network policy có thể cho phép job truy cập tài nguyên ngoài namespace.

Hãy dùng namespace và service account có quyền tối thiểu; áp dụng Pod Security Standards hoặc chính sách tương đương; giới hạn hostPath, host networking và privileged containers; cấu hình network policy để chặn đường truy cập không cần thiết. Không gắn service account quản trị cluster vào pod job thông thường.

## 4. Cô lập runner theo mức độ tin cậy

Runner là ranh giới thực thi quan trọng. Runner dành cho mã không tin cậy nên có cấu hình và quyền khác runner dành cho phát hành.

Một cách tổ chức:

| Nhóm runner | Project/job được phép dùng | Đặc điểm |
| --- | --- | --- |
| `untrusted-ci` | Merge request, nhánh feature, fork pipeline | Runner riêng, không secrets, không quyền truy cập production, executor có giới hạn |
| `trusted-build` | Build sau khi mã được duyệt hoặc nhánh bảo vệ | Có thể truy cập registry cần thiết với quyền ghi/đọc tối thiểu |
| `protected-deploy` | Job phát hành trên protected branch/tag | Runner được bảo vệ, phạm vi project hẹp, mạng và secrets chỉ đủ cho môi trường đích |

Trong GitLab, cần cấu hình runner ở cấp phù hợp, giới hạn project được phép sử dụng, bật protected cho runner phát hành khi cần, và gán tag riêng. Ví dụ:

```yaml
merge_request_tests:
  stage: test
  tags:
    - untrusted-ci
  image: node:22-alpine
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'

deploy_production:
  stage: deploy
  tags:
    - protected-deploy
  environment:
    name: production
  script:
    - ./scripts/deploy-production.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

Ví dụ chỉ minh họa cách định tuyến và chọn điều kiện job. Tag không phải cơ chế cấp quyền: project có thể khai báo tag tùy ý. Cần cấu hình runner chỉ phục vụ project phù hợp và thiết lập protected runner trong GitLab; nhánh mặc định cũng phải được bảo vệ. Đừng cấp secrets production cho `merge_request_tests`.

Nếu project cho phép fork hoặc contributor bên ngoài tạo merge request, hãy xem xét tách runner kiểm thử không tin cậy khỏi runner phát hành ở cấp máy, namespace hoặc cluster. Việc chỉ dùng hai tag trên cùng một host có thể chưa đủ cô lập nếu cả hai runner manager vẫn dùng chung Docker socket, thư mục, credentials hoặc mạng.

## 5. Bảo vệ CI/CD variables và secrets

CI/CD variables có thể được khai báo ở cấp project, group hoặc instance. Phạm vi khai báo càng rộng thì càng nhiều project có thể nhận biến đó; hãy đặt secret ở phạm vi hẹp nhất có thể.

Các thuộc tính cần hiểu:

- **Masked:** che giá trị trong log khi đáp ứng điều kiện masking. Nó không ngăn job đọc biến hoặc gửi giá trị ra ngoài.
- **Protected:** chỉ cung cấp biến cho pipeline trên protected branch/tag theo điều kiện và cấu hình GitLab áp dụng. Hãy kiểm tra chính sách protected refs và khả năng sử dụng biến trong loại merge request pipeline của instance.
- **Hidden:** ẩn giá trị trong giao diện sau khi lưu nếu tính năng và phiên bản GitLab hỗ trợ. Nó không ngăn job đọc biến khi biến được cấp vào job.
- **Environment scope:** giới hạn biến theo environment phù hợp, chẳng hạn chỉ cấp credential production cho environment `production`.
- **File type variable:** cung cấp đường dẫn tới file tạm chứa nội dung biến; vẫn cần bảo vệ quyền truy cập file và xóa dữ liệu phù hợp.

Không có thuộc tính nào ở trên biến mã độc thành an toàn. Nếu job được cấp secret, script chạy trong job có thể đọc secret đó. Vì vậy:

1. Không cấp production secrets cho job kiểm thử merge request.
2. Dùng protected variables cho ref được bảo vệ và chỉ cho job phát hành cần chúng.
3. Dùng environment scope để giới hạn credential theo môi trường.
4. Tạo token riêng cho từng mục đích, giới hạn quyền và thời hạn; xoay vòng hoặc thu hồi khi không còn cần.
5. Ưu tiên secret manager hoặc cơ chế cấp credential ngắn hạn khi hạ tầng hỗ trợ.
6. Không in biến ra log, không đưa secret vào command argument, file artifact hoặc cache.

### Merge request từ fork

Pipeline của merge request từ fork thường chạy trong project fork và không được cấp CI/CD variables của project đích. Tuy nhiên, nếu người có quyền trong project đích chủ động chạy pipeline của fork trong ngữ cảnh project đích, mã từ fork có thể chạy với quyền và biến mà pipeline đó được phép sử dụng. Hãy xem hành động này là thực thi mã không tin cậy trong project đích và chỉ thực hiện khi đã đánh giá rủi ro, quyền và cấu hình runner.

Merge request nội bộ cũng có thể đến từ contributor chưa được tin cậy. Đừng giả định mọi merge request đều an toàn chỉ vì source branch nằm trong cùng project. Cần xem xét quyền của người tạo, thay đổi `.gitlab-ci.yml`, script được gọi và dependency có thể thực thi mã.

## 6. Giới hạn quyền của `CI_JOB_TOKEN`

`CI_JOB_TOKEN` được GitLab tạo cho job và có thời hạn gắn với job. Token này hữu ích khi job cần truy cập một số tài nguyên GitLab, nhưng không nên xem nó là token không có rủi ro.

- Chỉ bật quyền và endpoint mà pipeline cần.
- Kiểm tra job token permissions và allowlist project/group khi truy cập tài nguyên cross-project.
- Không ghi token vào log, artifact hoặc cache.
- Không truyền token cho script bên ngoài không cần quyền GitLab.
- Không thay `CI_JOB_TOKEN` bằng personal access token có quyền rộng chỉ để tránh cấu hình allowlist.

Khi một job không tin cậy có thể đọc `CI_JOB_TOKEN`, mã trong job có thể sử dụng các quyền mà token đó được cấp. Giới hạn quyền token và phạm vi truy cập là một phần của thiết kế cô lập.

## 7. Cache, artifact và log cũng là luồng dữ liệu

Cache và artifact thường được dùng để tăng tốc hoặc chuyển kết quả giữa các job. Chúng không phải kho secrets.

| Thành phần | Rủi ro | Cách bảo vệ |
| --- | --- | --- |
| Cache | Có thể chứa file cấu hình, dependency hoặc dữ liệu do job không tin cậy sửa đổi | Không cache secrets; phân tách cache theo trust boundary; không dùng cache từ mã không tin cậy làm đầu vào thực thi cho job phát hành |
| Artifact | Có thể chứa token, file cấu hình, log nhạy cảm hoặc gói bị thay đổi | Chỉ lưu file cần thiết; giới hạn thời gian và quyền tải; kiểm tra nguồn artifact trước deploy |
| Dotenv report | Biến được xuất có thể được job nhận artifact sử dụng | Chỉ xuất giá trị không nhạy cảm và giới hạn job nhận report |
| Job log | Lệnh có thể vô tình in token, URL chứa credential hoặc dữ liệu người dùng | Không bật debug không cần thiết; không echo secrets; giới hạn quyền xem log |

Một job phát hành không nên tin cậy artifact chỉ vì artifact đến từ cùng pipeline. Hãy bảo đảm artifact được tạo bởi job tin cậy, từ commit đã được duyệt và các kiểm tra bắt buộc đã thành công. Nếu pipeline dùng cache chung giữa nhánh không tin cậy và nhánh phát hành, hãy xem xét tách key hoặc tắt việc chia sẻ cache qua ranh giới đó.

## 8. Hạn chế mạng và quyền truy cập hệ thống

Ngay cả khi job không có biến secret, nó vẫn có thể gây hại nếu truy cập được hệ thống nội bộ. Runner cho merge request không nên có đường mạng tới database production, control plane, metadata service hoặc endpoint quản trị nếu công việc không cần các tài nguyên đó.

Các biện pháp nên cân nhắc:

- Chạy runner không tin cậy trong subnet hoặc namespace riêng.
- Dùng firewall, security group hoặc Kubernetes NetworkPolicy để chỉ cho phép endpoint cần thiết.
- Chặn truy cập metadata endpoint và mạng quản trị từ workload không tin cậy.
- Không mount thư mục host hoặc volume chứa credential, SSH key và file cấu hình cloud.
- Giới hạn quyền Linux capabilities, privileged container, host PID/IPC/network và thiết bị được gắn.
- Dùng máy hoặc pod tạm thời, hủy môi trường sau job khi phù hợp.

Nếu job cần tải dependency từ Internet, hãy cho phép egress theo nhu cầu và theo dõi lưu lượng. Đừng mở toàn bộ mạng nội bộ chỉ để pipeline tải package hoặc image.

## 9. Ví dụ thiết kế hai vùng pipeline

Ví dụ dưới đây thể hiện một quy trình kiểm thử cho merge request và triển khai production có kiểm soát:

```yaml
stages:
  - test
  - deploy

untrusted_tests:
  stage: test
  image: node:22-alpine
  tags:
    - untrusted-ci
  interruptible: true
  variables:
    NODE_ENV: "test"
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'

deploy_production:
  stage: deploy
  image: alpine:3.21
  tags:
    - protected-deploy
  environment:
    name: production
  resource_group: production
  script:
    - ./scripts/deploy-production.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

Để mẫu này tạo ra ranh giới bảo mật như mong muốn, cần cấu hình ngoài YAML:

- `untrusted-ci` phải trỏ tới runner dành cho mã không tin cậy, không có production secrets, Docker socket hoặc quyền truy cập mạng nội bộ nhạy cảm.
- `protected-deploy` phải trỏ tới runner chuyên dụng được bảo vệ, chỉ phục vụ project cần thiết và chỉ nhận job từ protected refs theo chính sách.
- Nhánh mặc định cần được bảo vệ; deployment variables phải được đánh dấu protected, giới hạn environment và chỉ cấp cho job deploy.
- Thiết lập quyền merge, review thay đổi CI và phê duyệt environment để mã chưa được duyệt không thể tự đưa lệnh tùy ý vào vùng phát hành.
- Xác minh script deploy, dependency và artifact đầu vào. Ví dụ không cấp `CI_JOB_TOKEN` hoặc production credential cho job test.

Trong project thực tế, hãy điều chỉnh điều kiện `rules` theo nguồn pipeline được hỗ trợ. Nếu chỉ muốn job test chạy cho merge request và nhánh thông thường, cần kiểm tra các loại pipeline trùng và chính sách `workflow:rules` của project. Các điều kiện YAML giúp chọn job; quyền runner và secret phải được kiểm soát bằng cấu hình GitLab và hạ tầng.

## 10. Checklist rà soát trước khi chạy mã không tin cậy

Trước khi cho merge request hoặc mã từ contributor bên ngoài chạy pipeline, hãy xác nhận:

- [ ] Job kiểm thử không nhận production secrets hoặc token có quyền rộng.
- [ ] Runner dùng cho mã không tin cậy được tách khỏi runner phát hành.
- [ ] Executor không bật privileged mode và không mount Docker socket hoặc host path nhạy cảm.
- [ ] Runner không truy cập mạng nội bộ, metadata endpoint hoặc hệ thống production ngoài nhu cầu.
- [ ] CI/CD variables có scope hẹp, protected và environment scope phù hợp.
- [ ] `CI_JOB_TOKEN` có quyền tối thiểu và allowlist được kiểm soát.
- [ ] Cache, artifact, dotenv report và log không chứa secrets.
- [ ] Artifact dùng cho deploy đến từ job và commit đáng tin cậy.
- [ ] Protected branch/tag, quyền merge và phê duyệt environment được thiết lập.
- [ ] Runner hoặc worker có thể được làm sạch/tái tạo sau khi chạy mã không tin cậy.

## Checklist hoàn thành

- [ ] Giải thích được vì sao script CI từ merge request có thể đọc hoặc gửi dữ liệu mà job được phép truy cập.
- [ ] So sánh được rủi ro của Shell, Docker và Kubernetes executor.
- [ ] Thiết kế được runner riêng cho mã không tin cậy và job phát hành.
- [ ] Phân biệt masking với giới hạn quyền truy cập secret.
- [ ] Biết kiểm soát protected variables, environment scope và `CI_JOB_TOKEN`.
- [ ] Bảo vệ cache, artifact, dotenv report và log khỏi rò rỉ hoặc đầu vào bị đầu độc.
- [ ] Giới hạn quyền mạng, volume và quyền hệ điều hành của job.
- [ ] Biết kết hợp runner, protected refs, review và phê duyệt để tạo ranh giới tin cậy.

Khi tách mã không tin cậy khỏi runner và secrets phát hành, pipeline vẫn có thể kiểm tra thay đổi sớm mà không trao cho mỗi job quyền truy cập vượt quá nhiệm vụ của nó.
