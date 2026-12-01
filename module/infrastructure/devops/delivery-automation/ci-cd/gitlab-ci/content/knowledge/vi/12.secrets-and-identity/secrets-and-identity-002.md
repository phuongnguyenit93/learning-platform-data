# Giới hạn của masking khi mã chạy trong job không đáng tin cậy

GitLab CI/CD có thể che giá trị của CI/CD variable được đánh dấu **Masked** khi giá trị xuất hiện trong job log. Cơ chế này giúp giảm nguy cơ vô tình để lộ mật khẩu hoặc token trong log, nhưng không ngăn chương trình đang chạy trong job đọc biến. Nếu job thực thi mã không đáng tin cậy, mã đó có thể lấy secret từ môi trường, biến đổi giá trị hoặc gửi dữ liệu ra một kênh khác.

Bài học thuộc chương **Bí mật và danh tính** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai; đồng thời quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này giải thích giới hạn của masking và cách bảo vệ secret khi pipeline chạy mã từ merge request, nhánh hoặc dependency chưa được tin cậy.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt masking với mã hóa, kiểm soát quyền truy cập và bảo vệ secret.
- Giải thích vì sao mã trong job vẫn có thể đọc biến được cấp dù biến đã masked.
- Nhận diện các cách secret có thể lọt ra ngoài log, artifact, cache hoặc mạng.
- Phân biệt `Masked`, `Hidden`, `Protected` và environment scope.
- Thiết kế pipeline để job không tin cậy không nhận secrets phát hành.
- Chọn secret manager, token ngắn hạn và identity federation khi phù hợp.

## 1. Masking bảo vệ điều gì?

Khi một CI/CD variable được đánh dấu **Masked**, GitLab cố gắng thay giá trị của biến bằng ký tự che trong job log nếu giá trị xuất hiện theo dạng mà cơ chế masking nhận diện. Ví dụ, nếu biến `DEPLOY_TOKEN` có giá trị bí mật và lệnh trong job vô tình in trực tiếp giá trị đó, job trace có thể hiển thị `[MASKED]` thay cho chuỗi bí mật.

```yaml
diagnostic:
  script:
    - echo "Starting deployment"
    - echo "$DEPLOY_TOKEN"
```

Nếu `DEPLOY_TOKEN` được cấu hình Masked và nội dung log khớp với giá trị được bảo vệ, GitLab có thể che chuỗi đó trong log. Đây là lớp giảm thiểu rò rỉ do lệnh debug hoặc lỗi vô tình ghi biến ra màn hình.

Masking **không**:

- Mã hóa biến trong môi trường của job.
- Ngăn shell hoặc tiến trình con đọc biến.
- Ngăn mã trong job gửi secret qua mạng.
- Ngăn job ghi secret vào file, artifact, cache hoặc báo cáo.
- Bảo đảm mọi dạng đã mã hóa, cắt nhỏ hoặc biến đổi của secret đều được che.
- Ngăn người có quyền xem cấu hình variable hoặc quản trị runner truy cập dữ liệu theo quyền của họ.

Vì vậy, masking là biện pháp bảo vệ đầu ra log, không phải ranh giới bảo mật giữa secret và mã đang chạy trong job.

## 2. Vì sao mã trong job vẫn đọc được secret?

GitLab đưa CI/CD variables đủ điều kiện vào môi trường thực thi của job. Script và các tiến trình con thường có thể đọc chúng như biến môi trường thông thường. Masking tác động lên nội dung job log sau khi lệnh được thực thi; nó không thay đổi giá trị mà chương trình nhận được.

Ví dụ, một script có thể đọc biến trong shell:

```yaml
show_variable:
  script:
    - test -n "$DEPLOY_TOKEN"
    - echo "Token is available to this job"
```

Lệnh `test` kiểm tra biến có giá trị hay không. Chương trình không cần in secret ra log để sử dụng nó. Nếu mã độc được đưa vào script hoặc dependency, nó có thể đọc biến, dùng biến để xác thực với dịch vụ khác hoặc chuyển giá trị ra ngoài nếu môi trường cho phép.

Hãy xem job là một miền thực thi: bất kỳ mã nào được job chạy đều có thể sử dụng dữ liệu và quyền mà job được cấp. Nếu một job không cần production credential, giải pháp đúng là không cấp credential đó cho job.

## 3. Những cách secret có thể thoát khỏi log masking

Masking không thể nhận diện mọi cách chương trình biểu diễn một secret. Một số tình huống thường gặp:

| Tình huống | Vì sao masking không đủ | Cách kiểm soát |
| --- | --- | --- |
| Script đọc biến và gửi qua HTTP/DNS | Secret không cần xuất hiện trong job log | Không cấp secret cho job không tin cậy; giới hạn egress mạng |
| Script mã hóa hoặc biến đổi giá trị trước khi in | Chuỗi đầu ra không còn khớp với giá trị secret ban đầu | Không dựa vào masking; kiểm soát mã được chạy và dữ liệu job nhận |
| Script chia secret thành nhiều phần | Các phần riêng lẻ có thể không khớp giá trị được mask | Không cho mã không tin cậy truy cập secret |
| Secret được ghi vào file | Masking log không che nội dung file | Không ghi secret vào workspace/artifact; giới hạn quyền file và dọn dữ liệu |
| Secret được đưa vào artifact hoặc cache | Người có quyền tải artifact/cache có thể đọc dữ liệu | Không đóng gói secrets; giới hạn đường dẫn và quyền truy cập |
| Secret xuất hiện trong thông báo hoặc log từ công cụ bên ngoài | Đầu ra có thể bị biến đổi hoặc không được xử lý như job trace thông thường | Cấu hình công cụ không in credential; kiểm tra đầu ra và quyền truy cập |

Ví dụ, một lệnh in trực tiếp `$DEPLOY_TOKEN` có thể được che. Nhưng nếu chương trình biến đổi giá trị trước khi ghi ra log, chuỗi mới có thể không còn khớp với secret ban đầu. Không nên dùng việc thử nghiệm masking để kết luận rằng một dạng biến đổi cụ thể sẽ luôn bị che hoặc luôn lọt ra ngoài; hành vi phụ thuộc định dạng giá trị và cơ chế xử lý log. Quy tắc bảo mật vẫn là không cấp secret cho mã không đáng tin cậy.

GitLab cũng áp dụng điều kiện định dạng đối với giá trị được đánh dấu Masked, chẳng hạn yêu cầu về độ dài và ký tự theo phiên bản/cấu hình. Nếu một giá trị không đáp ứng điều kiện, GitLab có thể không cho lưu cấu hình Masked. Không làm giảm entropy hoặc thay đổi credential thành giá trị yếu chỉ để vượt qua kiểm tra masking; hãy giữ secret mạnh và bảo vệ bằng cách giới hạn nơi nó được cấp.

## 4. Phân biệt Masked, Hidden và Protected

Ba thuộc tính này giải quyết các vấn đề khác nhau. Chúng có thể được kết hợp, nhưng không thay thế lẫn nhau.

| Thuộc tính | Mục đích | Không bảo vệ khỏi |
| --- | --- | --- |
| Masked | Che giá trị khi xuất hiện trong job log theo điều kiện masking | Mã trong job đọc biến, biến đổi hoặc gửi secret ra ngoài |
| Hidden | Ẩn giá trị trong giao diện sau khi lưu, nếu tính năng được hỗ trợ và áp dụng | Job đọc biến; người có quyền sử dụng secret trong runtime |
| Protected | Giới hạn việc cấp biến cho pipeline chạy trên protected branch/tag theo điều kiện GitLab | Mã độc chạy trong pipeline protected được cấp biến |
| Environment scope | Giới hạn biến cho environment có tên hoặc pattern phù hợp | Mã trong job thuộc environment đó đọc biến |

Ví dụ một biến production có thể được cấu hình đồng thời là Masked, Hidden và Protected, với environment scope `production`. Cấu hình này giảm việc hiển thị giá trị trong giao diện/log và giới hạn pipeline nhận biến. Tuy nhiên, job deploy được cấp biến vẫn có thể đọc và sử dụng nó. Nếu job deploy chạy script không đáng tin cậy, secret vẫn có nguy cơ bị lấy.

### Protected variable không đồng nghĩa với trusted code

Protected variables thường chỉ được cung cấp cho pipeline trên protected branch/tag. Tuy nhiên, cần kiểm tra chính sách GitLab và loại pipeline của project. Một số cấu hình merge request pipeline có thể cho phép truy cập protected resources khi các điều kiện cụ thể về source/target branch, project và quyền người dùng được đáp ứng.

Không giả định rằng mọi merge request đều không thể nhận protected variables hoặc mọi pipeline trên nhánh bảo vệ đều an toàn. Hãy kiểm tra cài đặt cho phép merge request pipeline truy cập protected variables/runners, bảo vệ nhánh/tag, quyền merge và người có thể chạy pipeline. Khi chưa xác minh được hành vi trên instance, thiết kế job test sao cho không cần secrets.

## 5. Mã không tin cậy có thể đến từ đâu?

Rủi ro không chỉ đến từ merge request của người lạ. Mã không tin cậy có thể xuất hiện qua:

- Merge request từ fork hoặc contributor nội bộ chưa được tin cậy.
- Thay đổi `.gitlab-ci.yml`, shell script, Makefile hoặc file cấu hình build.
- Dependency có lifecycle hook hoặc plugin chạy mã trong quá trình cài đặt.
- Image container hoặc action/tool bên ngoài bị thay đổi hoặc xâm nhập.
- Artifact/cache được tạo bởi pipeline không tin cậy rồi dùng làm đầu vào cho job phát hành.
- Pipeline chạy trên nhánh thử nghiệm có quyền truy cập biến cấp project/group.

Một job `npm ci`, `mvn test`, `docker build` hoặc script kiểm thử đều có thể chạy mã từ dependency hay repository. Vì vậy, không nên coi job test là an toàn chỉ vì mục đích của nó là kiểm thử.

### Merge request từ fork và trong cùng project

Pipeline của merge request từ fork thường chạy trong project fork và không được cấp CI/CD variables của project đích theo hành vi mặc định. Tuy nhiên, nếu người có quyền trong project đích chủ động chạy pipeline của fork trong ngữ cảnh project đích, mã từ fork có thể chạy với quyền và biến mà pipeline đó được phép sử dụng.

Merge request từ nhánh nội bộ cũng cần được xem xét theo quyền của contributor và nội dung thay đổi. Một người có thể sửa script kiểm thử, dependency manifest hoặc `.gitlab-ci.yml` để thay đổi những lệnh sẽ chạy khi pipeline khởi động. Không cấp secret chỉ dựa trên việc source branch thuộc cùng project.

## 6. Tách job không tin cậy khỏi job có secrets

Thiết kế an toàn nên chia pipeline thành các vùng có quyền khác nhau:

| Job | Nguồn mã | Secrets | Runner |
| --- | --- | --- | --- |
| Lint/unit test cho merge request | Mã chưa được duyệt | Không có production secrets | Runner không tin cậy, không truy cập mạng nhạy cảm |
| Build/scan sau review | Mã đã qua điều kiện kiểm tra và review | Chỉ credential cần cho registry/build | Runner tin cậy với quyền tối thiểu |
| Deploy production | Protected branch/tag và quy trình phát hành được duyệt | Credential production giới hạn | Runner chuyên dụng được bảo vệ |

Ví dụ cấu hình minh họa:

```yaml
stages:
  - test
  - deploy

merge_request_tests:
  stage: test
  image: node:22-alpine
  tags:
    - untrusted-ci
  variables:
    NODE_ENV: "test"
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

deploy_production:
  stage: deploy
  image: alpine:3.21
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

YAML chỉ chọn job và yêu cầu tag. Để tạo ranh giới bảo mật, cần cấu hình GitLab và runner tương ứng:

- `untrusted-ci` phải thuộc runner không được cấp production secrets, không mount Docker socket/host path nhạy cảm và không có quyền truy cập mạng production.
- `protected-deploy` phải thuộc runner chuyên dụng, giới hạn project được sử dụng và cấu hình protected phù hợp.
- Nhánh mặc định cần được bảo vệ; quyền merge và review thay đổi pipeline phải được kiểm soát.
- Biến deploy cần được bảo vệ, giới hạn environment scope và chỉ cấp cho job thực sự cần.
- Environment production nên có cơ chế phê duyệt và giới hạn người có quyền deploy.

Không đặt `DEPLOY_TOKEN` ở cấp instance hoặc group rộng nếu chỉ một job phát hành của một project cần nó. Không thêm secret vào top-level `variables` trong `.gitlab-ci.yml`; YAML là nội dung repository và có thể được thay đổi qua merge request.

## 7. Bảo vệ runner và môi trường thực thi

Ngay cả khi job không nhận secret trực tiếp, runner vẫn có thể mở đường tới dữ liệu nhạy cảm nếu cấu hình quá rộng.

**Shell executor:** job chạy trực tiếp trên host dưới tài khoản runner. Mã độc có thể truy cập file, process hoặc credential mà tài khoản đó được phép đọc. Không dùng chung Shell runner giữa mã không tin cậy và job phát hành có quyền cao.

**Docker executor:** container tạo ranh giới thực thi hữu ích nhưng không phải sandbox tuyệt đối. Tắt privileged mode nếu không cần, không mount Docker socket, không mount thư mục chứa credentials và hạn chế host network/capabilities.

**Kubernetes executor:** dùng namespace và service account quyền tối thiểu, giới hạn RBAC, hostPath, privileged pod và network. Áp dụng NetworkPolicy để job không tin cậy chỉ truy cập endpoint cần thiết.

Với workload không tin cậy, ưu tiên runner hoặc worker tạm thời có thể tái tạo sau job. Tách runner theo tag là chưa đủ nếu các runner vẫn dùng chung host, socket, volume, credentials hoặc mạng có quyền tương đương.

## 8. Quản lý secret trong job

Khi một job thực sự cần credential, hãy giảm phạm vi và thời gian credential tồn tại:

1. **Quyền tối thiểu:** token chỉ có quyền thực hiện một hành động cần thiết, chẳng hạn push một image vào một registry cụ thể.
2. **Thời hạn ngắn:** ưu tiên token ngắn hạn hoặc credential được cấp theo từng job thay cho secret tĩnh tồn tại lâu.
3. **Scope hẹp:** đặt variable ở project hoặc environment phù hợp, không chia sẻ ở cấp rộng nếu không cần.
4. **Không in ra log:** tránh `echo`, `env`, `printenv`, shell tracing và debug output khi job có secrets.
5. **Không lưu vào artifact/cache:** chỉ đóng gói file đầu ra cần thiết; loại trừ `.env`, key và file cấu hình có credential.
6. **Thu hồi và xoay vòng:** thay token khi nghi ngờ lộ hoặc khi người/quy trình không còn cần quyền.
7. **Theo dõi sử dụng:** xem log truy cập của hệ thống đích và thu hồi credential bất thường.

### File type variable vẫn là secret

GitLab có thể cung cấp variable kiểu file bằng cách tạo file tạm và đặt biến thành đường dẫn file đó. Cách này hữu ích cho công cụ cần nhận certificate hoặc cấu hình qua file, nhưng không làm nội dung trở nên an toàn trước mã trong job. Tiến trình có quyền đọc file có thể đọc nội dung; do đó vẫn phải giới hạn job nhận biến và không đưa file vào artifact/cache.

## 9. Dùng secret manager và identity federation

Với hệ thống hỗ trợ, có thể tránh lưu credential dài hạn trực tiếp trong CI/CD variables. GitLab CI/CD hỗ trợ tích hợp external secrets providers và OIDC ID tokens để job chứng minh danh tính với hệ thống bên ngoài.

Luồng tổng quát:

1. Job yêu cầu một OIDC ID token với audience được chỉ định.
2. Job gửi token tới identity provider hoặc cloud provider.
3. Hệ thống xác minh issuer, audience, project, namespace, ref hoặc các claim được cấu hình.
4. Nếu danh tính và điều kiện hợp lệ, hệ thống cấp credential ngắn hạn với quyền giới hạn.
5. Job dùng credential trong thời gian cần thiết; credential hết hạn theo chính sách.

Ví dụ khai báo ID token trong GitLab CI:

```yaml
deploy_production:
  stage: deploy
  id_tokens:
    CLOUD_ID_TOKEN:
      aud: https://cloud.example.internal
  script:
    - ./scripts/authenticate-with-oidc.sh
    - ./scripts/deploy-production.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

Ví dụ này chỉ minh họa việc yêu cầu token. Hệ thống đích phải cấu hình trust relationship để xác minh issuer, audience và claims của project/ref phù hợp. Không dùng một audience chung rộng cho mọi workload. ID token cũng là thông tin xác thực trong thời gian hiệu lực; nếu job không tin cậy được cấp token và có thể dùng nó để lấy credential, rủi ro vẫn tồn tại.

Secret manager không tự làm cho job an toàn. Hãy giới hạn job nào có thể yêu cầu secret, policy nào cho phép cấp credential và quyền của credential được cấp.

## 10. Kiểm tra đường rò rỉ qua log, artifact và cache

Trước khi bật secrets cho một job, hãy kiểm tra tất cả đầu ra mà job có thể tạo:

| Đầu ra | Ví dụ rò rỉ | Biện pháp |
| --- | --- | --- |
| Job log | `env`, lệnh debug, stack trace chứa URL/credential | Không in môi trường; tắt debug không cần thiết; hạn chế người xem log |
| Artifact | `.env`, file cấu hình cloud, private key, report chứa header xác thực | Chỉ khai báo đường dẫn cần lưu trong `artifacts:paths`; rà soát file trước upload |
| Cache | Thư mục home, package config, credential helper hoặc file tạm | Cache đúng thư mục dependency; không cache home/config chứa secrets |
| Dotenv report | Biến nhạy cảm được xuất rồi truyền sang job sau | Chỉ xuất dữ liệu không nhạy cảm; giới hạn job nhận report |
| Container image | Secret được copy vào layer hoặc build argument | Không đưa secret vào image/layer; dùng cơ chế secret mount/build secret phù hợp |
| External service | Token gửi trong URL, telemetry hoặc request debug | Dùng header/credential channel an toàn; giới hạn egress và kiểm tra log dịch vụ |

Khi dùng `artifacts: when: always`, hãy nhớ artifact có thể được upload cả khi job thất bại. Đảm bảo script không để secret trong file báo cáo hoặc workspace trước khi bước upload chạy. Không dựa vào `after_script` để xóa secret như biện pháp duy nhất; job có thể bị hủy hoặc runner không hoàn thành được cleanup.

## 11. Xử lý khi nghi ngờ secret bị lộ

Nếu phát hiện secret xuất hiện trong log, artifact, cache hoặc hệ thống ngoài:

1. Thu hồi hoặc vô hiệu hóa credential ngay tại hệ thống đích; không chỉ xóa dòng log.
2. Tạo credential mới với quyền và thời hạn phù hợp.
3. Xác định job, pipeline, commit, runner và project đã có quyền đọc secret.
4. Kiểm tra job trace, artifact, cache, log hệ thống đích và hoạt động mạng trong khoảng thời gian liên quan.
5. Hạn chế quyền truy cập log/artifact và xóa dữ liệu bị lộ theo quy trình lưu trữ của tổ chức.
6. Tìm nguyên nhân: biến được cấp quá rộng, runner dùng chung, pipeline từ fork, dependency, debug trace hay file đầu ra.
7. Sửa phạm vi secret, quyền runner, network policy và quy trình review trước khi chạy lại pipeline.

Masking có thể giúp che chuỗi trong job trace nhưng không thu hồi credential đã bị lấy. Khi có nghi ngờ rò rỉ, cần xử lý secret tại hệ thống xác thực mà nó bảo vệ.

## Checklist hoàn thành

- [ ] Giải thích được masking che log nhưng không ngăn mã trong job đọc biến.
- [ ] Nhận diện được rò rỉ qua biến đổi, mạng, file, artifact, cache và log.
- [ ] Phân biệt Masked, Hidden, Protected và environment scope.
- [ ] Biết vì sao merge request và dependency có thể là nguồn mã không tin cậy.
- [ ] Tách runner kiểm thử khỏi runner phát hành và giới hạn quyền mạng/volume.
- [ ] Không cấp production secrets cho job không cần chúng.
- [ ] Biết giới hạn quyền và thời hạn token, dùng file variable đúng cách.
- [ ] Hiểu OIDC/secret manager giảm credential tĩnh nhưng vẫn cần policy tin cậy.
- [ ] Biết thu hồi và xoay vòng credential khi nghi ngờ bị lộ.

Khi coi masking là lớp giảm rò rỉ log và kiểm soát quyền truy cập ở cấp job là ranh giới chính, bạn có thể thiết kế pipeline để mã chưa được tin cậy vẫn được kiểm thử mà không nhận bí mật phát hành.
