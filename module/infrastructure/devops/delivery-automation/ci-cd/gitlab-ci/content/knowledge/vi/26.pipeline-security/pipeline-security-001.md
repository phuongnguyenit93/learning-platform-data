# Xác định ranh giới tin cậy giữa mã nguồn, cấu hình CI và runner

## Mục tiêu

Sau bài này, bạn có thể xác định thành phần nào trong pipeline được tin cậy, thành phần nào có thể do contributor hoặc hệ thống bên ngoài kiểm soát, và dữ liệu hay quyền nào được phép đi qua mỗi ranh giới. Bạn sẽ biết cách bảo vệ CI configuration, giới hạn secrets và job token, phân tách runner theo mức độ tin cậy, và xử lý an toàn artifact, cache cùng pipeline từ merge request.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Pipeline thực thi mã nguồn và cấu hình tự động. Vì vậy, người có thể sửa source code, `.gitlab-ci.yml`, script build hoặc image chạy job có thể tác động tới những lệnh được thực thi và dữ liệu mà job truy cập.

## Bắt đầu bằng mô hình ranh giới tin cậy

Không phải mọi commit, job, runner và artifact đều có cùng mức độ tin cậy. Một mô hình đơn giản có thể chia pipeline thành các vùng:

```mermaid
flowchart LR
    A[Contributor / source code] --> B[CI configuration]
    B --> C[Runner và job environment]
    C --> D[Artifacts / cache]
    C --> E[Secrets và job token]
    C --> F[Registry / deployment target]
    G[Protected branch, review, approvals] --> B
    G --> E
    G --> F
```

- **Mã nguồn:** có thể đến từ contributor nội bộ, fork hoặc branch chưa được review. Test và build thường phải thực thi mã này.
- **CI configuration:** `.gitlab-ci.yml`, file include, Dockerfile và script được pipeline gọi. Chúng quyết định lệnh, runner, biến, artifact và quyền của job.
- **Runner:** máy hoặc môi trường thực thi script. Runner có thể có quyền truy cập filesystem, network, container runtime, credential hoặc tài nguyên dùng chung.
- **Artifact và cache:** dữ liệu được chuyển giữa job hoặc pipeline. Chúng có thể chứa đầu ra do mã nguồn chưa tin cậy tạo ra.
- **Secrets và token:** credential cho registry, cloud, API hoặc deployment. Chúng cần được cấp theo job, ref, môi trường và quyền tối thiểu.
- **Hệ thống đích:** package registry, container registry, cloud account và production environment. Đây là nơi side effect có thể ảnh hưởng người dùng hoặc dữ liệu thật.

Ranh giới tin cậy là nơi dữ liệu hoặc quyền chuyển từ một vùng sang vùng khác. Ví dụ, khi job từ merge request tải artifact do pipeline khác tạo, hoặc khi runner chạy script do contributor sửa, cần xác định nguồn, quyền và cách xác minh trước khi tiếp tục.

## Xem CI configuration là mã thực thi

`.gitlab-ci.yml` không chỉ là tệp mô tả quy trình. Nó có thể chỉ định shell command, image, services, runner tags, variables, artifact, trigger và môi trường deploy. Một thay đổi trong cấu hình có thể làm pipeline thực hiện lệnh mới hoặc đưa dữ liệu tới nơi khác.

Review bảo mật cần xem cả những tệp mà cấu hình gọi tới:

- `.gitlab-ci.yml` và các file được `include`.
- Script shell, Makefile, build file và task runner.
- Dockerfile hoặc image build được dùng trong job.
- Script cài dependency và các hook chạy trong quá trình build/test.
- Các template, component và project CI dùng chung.

Ví dụ, một thay đổi nhỏ có thể thêm lệnh gửi biến môi trường tới một endpoint bên ngoài, thay runner tag sang runner có quyền production hoặc upload một thư mục nhạy cảm thành artifact. Reviewer cần hiểu job sẽ chạy ở đâu, với credential nào và có thể truy cập tài nguyên nào.

### Kiểm soát nguồn cấu hình dùng chung

Khi dùng `include:project`, hãy ghim ref tới commit SHA đã review hoặc release tag được bảo vệ. Branch như `main` có thể di chuyển và khiến nội dung pipeline thay đổi khi pipeline mới được tạo.

```yaml
include:
  - project: 'platform/ci-templates'
    ref: '0123456789abcdef0123456789abcdef01234567'
    file: '/templates/build-and-test.yml'
```

SHA trong ví dụ là placeholder; thay bằng commit thực đã được xác minh. Với remote include, dùng URL phiên bản cố định và cơ chế integrity nếu GitLab instance hỗ trợ. Giới hạn quyền ghi repository template và quyền phát hành component.

Đừng cho phép cấu hình từ một nguồn ít tin cậy quyết định job được cấp secrets production hoặc chạy trên runner đặc quyền. Nếu cần nhận cấu hình từ contributor, hãy review diff và kiểm tra cấu hình đã hợp nhất trước khi cho phép pipeline truy cập tài nguyên nhạy cảm.

## Phân biệt pipeline từ branch tin cậy và mã nguồn chưa review

Pipeline từ protected branch hoặc protected tag thường có thể được cấp quyền khác với pipeline từ branch không được bảo vệ. Tuy nhiên, protected ref không tự bảo đảm mọi mã nguồn trong đó an toàn; quyền merge, review và bảo vệ tag vẫn cần được thiết lập.

Đặc biệt chú ý:

- **Merge request từ branch nội bộ:** người tạo MR có thể thay đổi source và cả CI configuration. Pipeline thực thi những thay đổi đó.
- **Merge request từ fork:** mã nguồn và cấu hình có thể đến từ repository ngoài quyền quản trị của project đích. Không mặc định cấp secrets hoặc runner có quyền cao cho pipeline này.
- **Branch chưa được bảo vệ:** contributor có thể push thay đổi chưa qua review. Không cấp credential production hoặc quyền ghi registry phát hành.
- **Protected branch/tag:** chỉ cấp quyền phát hành sau khi quyền push/merge và review được kiểm soát.

GitLab có các điều kiện và cài đặt riêng cho việc cho phép MR pipeline truy cập protected variables hoặc protected runners, tùy phiên bản và quan hệ source/target project. Không giả định mọi MR pipeline đều có quyền này. Hãy kiểm tra thiết lập của project và không bật quyền truy cập protected resources cho MR chỉ để làm pipeline chạy thuận tiện.

## Giới hạn secrets theo ref, job và môi trường

Secrets có thể bị lộ nếu một job chạy mã không tin cậy có thể đọc biến môi trường, in log, tạo artifact hoặc gửi dữ liệu ra network. Masking giúp che một số giá trị trong log nhưng không ngăn script chủ động gửi secret tới nơi khác.

Nguyên tắc cấp secrets:

1. Chỉ tạo credential mà pipeline thực sự cần.
2. Dùng protected variables cho credential chỉ được cấp trong protected refs theo chính sách GitLab.
3. Dùng environment scope để giới hạn biến theo `staging`, `production` hoặc môi trường tương ứng.
4. Tách credential staging và production; không dùng chung một token cho mọi môi trường.
5. Chọn thời hạn ngắn, scope hẹp và quyền tối thiểu ở hệ thống đích.
6. Không truyền secrets qua pipeline inputs, commit message, artifact, dotenv report hoặc cache.
7. Không in `env`, `printenv`, `set -x` hoặc nội dung file secret trong log.

Ví dụ khai báo environment để GitLab áp dụng protected environment và environment-scoped variables:

```yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
  script:
    - ./ci/deploy.sh staging

deploy_production:
  stage: deploy
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - ./ci/deploy.sh production
```

Project cần cấu hình protected environment `production`, giới hạn người được deploy và thiết lập biến có environment scope phù hợp. Rule trong YAML chọn ngữ cảnh job; nó không thay thế quyền truy cập được cấu hình trong GitLab.

### Ưu tiên credential ngắn hạn

Nếu cloud provider hỗ trợ OpenID Connect, có thể dùng GitLab ID token để đổi lấy credential ngắn hạn thay cho lưu access key dài hạn. Chỉ cấp token cho job cần thiết, giới hạn audience, subject/project/ref/environment trong trust policy của cloud và không ghi token vào log.

Ví dụ khai báo ID token ở job:

```yaml
deploy_cloud:
  stage: deploy
  id_tokens:
    CLOUD_ID_TOKEN:
      aud: https://cloud.example.com
  script:
    - ./ci/exchange-oidc-token.sh
    - ./ci/deploy-cloud.sh
```

Script trao đổi token cần dùng endpoint và audience đúng theo cloud provider. Trust policy phía cloud phải xác minh issuer, audience, project, ref và các claim cần thiết. Chỉ khai báo `id_tokens` không tự giới hạn quyền ở cloud; quyền thực tế do trust policy và role phía cloud quyết định.

## CI_JOB_TOKEN và quyền truy cập project khác

`CI_JOB_TOKEN` là token ngắn hạn do GitLab cấp cho job. Nó có thể truy cập một số API hoặc tài nguyên GitLab trong phạm vi được hỗ trợ. Quyền cụ thể phụ thuộc project, endpoint và cấu hình allowlist job token.

Áp dụng các nguyên tắc:

- Chỉ bật quyền truy cập cross-project cho project thực sự cần.
- Dùng job token allowlist để giới hạn project nào có thể truy cập tài nguyên.
- Kiểm tra quyền endpoint và quyền của người dùng đã khởi chạy pipeline khi cơ chế yêu cầu.
- Không coi job token là token quản trị hoặc credential có thể dùng ở mọi project.
- Không in token hoặc truyền nó vào artifact.
- Khi gọi API, giới hạn project ID, ref và endpoint đích; không lấy các giá trị này tùy ý từ input chưa xác thực.

Nếu một job chỉ cần tải package, cấp quyền đọc package. Không cấp quyền ghi repository hoặc deploy chỉ vì một script dùng chung đang yêu cầu token rộng.

## Phân tách runner theo mức độ tin cậy

Runner thực thi mã nguồn. Nếu runner xử lý cả pipeline từ contributor chưa review và job phát hành production, một job ít tin cậy có thể trở thành đường truy cập tới tài nguyên của job tin cậy sau đó.

Thiết kế runner nên phân tách theo workload:

| Nhóm runner | Công việc phù hợp | Quyền và yêu cầu |
| --- | --- | --- |
| Runner cho MR/untrusted code | Lint, unit test, kiểm tra source từ branch hoặc fork. | Không có secrets production; không có quyền ghi registry phát hành; môi trường cô lập. |
| Runner build tin cậy | Build từ protected branch/tag sau review. | Chỉ quyền đọc dependency và ghi artifact/package cần thiết. |
| Runner deploy | Deploy staging hoặc production. | Tách theo môi trường, quyền truy cập hẹp, protected runner/environment khi phù hợp. |
| Runner đặc quyền | Build container cần privileged mode hoặc thao tác host-level. | Dành riêng cho workload tin cậy; hạn chế người dùng và không nhận mã MR không review. |

Runner tags như `linux`, `docker` hoặc `production` chỉ định tuyến job tới runner có tag phù hợp. Tag không phải cơ chế authorization. Người có quyền sửa `.gitlab-ci.yml` có thể thêm tag vào job; quyền truy cập runner phải được cấu hình trong GitLab bằng protected runners, project/group assignment và các chính sách liên quan.

### So sánh executor và mức cô lập

| Executor | Mô hình thực thi | Điểm cần bảo vệ |
| --- | --- | --- |
| Shell | Script chạy trực tiếp trên host runner dưới tài khoản runner. | Job có thể đọc file và tiến trình mà tài khoản đó được phép truy cập; không dùng chung host cho workload tin cậy và không tin cậy. |
| Docker | Job chạy trong container. | Tránh mount Docker socket hoặc host paths nhạy cảm; không bật privileged nếu không cần; kiểm soát image và network. |
| Kubernetes | Job chạy trong pod. | Giới hạn service account/RBAC, network policy, secret mounts, hostPath và quyền namespace. |

Docker container không tự động là ranh giới bảo mật tuyệt đối. Nếu mount `/var/run/docker.sock`, chạy privileged hoặc mount filesystem host, job có thể tác động tới host hoặc container khác. Kubernetes pod cũng cần cấu hình quyền và network phù hợp.

Shell executor đặc biệt nhạy cảm vì script chạy trực tiếp trên máy host. Nếu dùng Shell executor cho job từ nhiều mức độ tin cậy, cần tách runner/host và tài khoản hệ điều hành; không dựa vào thư mục làm việc riêng như một biện pháp cô lập.

### Runner dùng chung và runner riêng

Shared runner thuận tiện nhưng cần xem xét mô hình multi-tenant: ai có thể gửi job tới runner, job có thể truy cập network nào và runner có lưu lại dữ liệu giữa các job không. Với workload nhạy cảm, dùng runner riêng hoặc runner ephemeral được tạo mới cho job, rồi hủy sau khi hoàn tất.

Runner manager, host và image cần được cập nhật thường xuyên. Không lưu cloud key, SSH key hoặc token dài hạn trên filesystem của runner nếu job không cần. Giới hạn outbound network khi có thể để giảm khả năng exfiltration từ script không tin cậy.

## Không để cache hoặc artifact trở thành kênh vượt ranh giới

Artifact và cache thường được xem là dữ liệu phụ trợ, nhưng nội dung của chúng do job tạo ra. Nếu job từ branch không tin cậy có thể ghi dữ liệu mà job release tin cậy tải lại, pipeline có nguy cơ dùng nhầm hoặc thực thi nội dung đã bị thay đổi.

Với artifact:

- Kiểm tra project, pipeline, commit và job tạo artifact.
- Chỉ tải artifact từ pipeline/ref đã được xác minh.
- Xác minh checksum hoặc chữ ký khi artifact được dùng để phát hành.
- Không chạy script hoặc binary chỉ vì nó đến từ upstream job.
- Giới hạn quyền tải và thời hạn lưu phù hợp; không đưa secrets vào artifact.

Với cache:

- Cache chỉ dùng để tăng tốc; pipeline phải đúng khi cache rỗng.
- Không cache credential, private key, file cấu hình bí mật hoặc dữ liệu production.
- Tách cache key theo trust boundary khi cần; tránh dùng chung cache có thể bị ghi bởi job không tin cậy và đọc bởi job release.
- Dùng `policy: pull` cho consumer khi chỉ cần đọc cache; giới hạn job được phép ghi cache.
- Không xem cache hit là bằng chứng dữ liệu cache đáng tin.

Ví dụ, không để job MR ghi cache dùng chung với job deploy production nếu job deploy có thể thực thi nội dung từ cache đó. Có thể dùng prefix riêng cho MR và protected refs, hoặc không chia sẻ cache giữa hai nhóm.

## Bảo vệ dependency và image dùng trong pipeline

Job phụ thuộc vào image, package, component và file include. Nếu các nguồn này bị thay đổi hoặc bị chiếm quyền, pipeline có thể chạy mã không mong muốn.

- Ghim image bằng version cụ thể; với workload nhạy cảm, cân nhắc ghim digest.
- Dùng registry được quản lý và kiểm tra nguồn image.
- Ghim CI/CD component hoặc include tới version/commit đã review.
- Bảo vệ lock file và kiểm tra thay đổi dependency trong merge request.
- Hạn chế script cài công cụ động từ URL không được xác minh.
- Không chạy `curl | sh` từ nguồn không tin cậy trong job có secrets.
- Dùng dependency scanning và container scanning theo phạm vi phù hợp.

Không dùng tag mutable như `latest` làm bằng chứng image không thay đổi. Nếu bắt buộc dùng tag, cần kiểm soát quyền ghi và ghi nhận digest thực tế trong log/metadata build.

## Quy tắc cho merge request từ fork và contributor bên ngoài

Merge request từ fork có thể chứa thay đổi ở source code và CI configuration. Pipeline có thể chạy mã do contributor kiểm soát, vì vậy:

1. Không cấp secrets production hoặc credential có quyền ghi vào hệ thống phát hành.
2. Dùng runner dành cho untrusted code, không mount Docker socket hoặc host credential.
3. Không tự động deploy hoặc publish package từ fork pipeline.
4. Review `.gitlab-ci.yml`, include, Dockerfile và script trước khi merge.
5. Nếu cần kiểm tra tích hợp, dùng dữ liệu giả lập và dịch vụ thử nghiệm không chứa dữ liệu thật.
6. Chỉ cấp protected resources sau khi source đã đi qua quy trình review và đáp ứng điều kiện GitLab.

Project có thể có tùy chọn cho phép pipeline của fork chạy trong project đích hoặc cho phép protected resources trong một số trường hợp. Hãy kiểm tra chính xác cài đặt và người khởi chạy; không bật chỉ để làm cho pipeline bên ngoài nhận được secrets.

## Ví dụ tách job kiểm tra không tin cậy và deploy tin cậy

Ví dụ sau chạy test cho merge request và chỉ tạo deploy job trên protected release tag. Runner tag trong YAML chỉ minh họa định tuyến; protected runner và quyền environment phải được cấu hình riêng trong GitLab.

```yaml
stages:
  - test
  - deploy

mr_tests:
  stage: test
  image: node:22-alpine
  tags:
    - untrusted-linux
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - npm ci
    - npm test

deploy_production:
  stage: deploy
  image: alpine:3.21
  tags:
    - protected-deploy
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  environment:
    name: production
  resource_group: production
  script:
    - ./ci/deploy-production.sh
```

Trong cấu hình này, MR job dùng runner dành cho mã không tin cậy và không cần secrets production. Deploy job chỉ xuất hiện trên protected tag và chờ thao tác manual. Để ví dụ thực sự an toàn, cần cấu hình `protected-deploy` là protected runner chỉ nhận protected refs, bảo vệ tag release, protected environment `production`, và cấp secrets theo environment scope.

Không dùng cùng runner có quyền cao cho `mr_tests` chỉ vì job deploy và test cần cùng công cụ. Nếu cần image hoặc công cụ giống nhau, có thể dùng cùng image đã kiểm tra nhưng chạy trên runner và quyền khác nhau.

## Kiểm tra cấu hình trước khi merge

Trước khi chấp nhận thay đổi pipeline, reviewer có thể dùng checklist:

- Job mới chạy từ những nguồn pipeline nào?
- Job có thể chạy mã do contributor kiểm soát không?
- Runner/executor nào nhận job và runner đó có quyền host/network gì?
- Job nhận những variables, secrets và token nào?
- Có lệnh `eval`, `sh -c`, `curl | sh` hoặc ghép input thành command không?
- Artifact/cache được ghi ở đâu và job nào có thể đọc?
- Include, image, component và dependency có được ghim hoặc xác minh nguồn không?
- Job có thể deploy, publish hoặc trigger project khác không?
- `rules`, `workflow`, `protected refs` và `environment` có khớp chính sách không?
- Có đường nào để pipeline MR truy cập credential hoặc runner production không?

CI Lint giúp kiểm tra cú pháp và cấu trúc YAML, nhưng không chứng minh cấu hình an toàn. Cần review hành vi, quyền và luồng dữ liệu của từng job.

## Chẩn đoán dấu hiệu vượt ranh giới

| Dấu hiệu | Rủi ro có thể có | Việc cần kiểm tra |
| --- | --- | --- |
| MR job nhìn thấy biến production | Protected variable scope hoặc MR protected-resource settings quá rộng. | Kiểm tra variable protection, environment scope, source/target project và điều kiện protected refs. |
| Job MR chạy trên runner deploy | Runner assignment/tag hoặc protected runner policy cấu hình sai. | Kiểm tra runner scope, protected setting và job tags. |
| Job có thể truy cập Docker socket | Container boundary bị suy yếu; job có thể tác động host/container runtime. | Kiểm tra mounts, privileged mode và tách runner. |
| Job tải script từ URL động rồi chạy | Nguồn thực thi không được xác minh. | Ghim nguồn, xác minh checksum/chữ ký và bỏ cách pipe trực tiếp vào shell. |
| Release job tải artifact từ branch không tin cậy | Có thể triển khai binary không qua kiểm soát. | Ràng buộc project/ref/pipeline, xác minh checksum/provenance và protected tag. |
| Cache protected bị thay đổi sau MR job | Cache writer và reader vượt qua trust boundary. | Tách key/prefix, giới hạn writer và không thực thi cache như mã tin cậy. |
| Job token truy cập project ngoài dự kiến | Allowlist hoặc quyền cross-project quá rộng. | Rà soát job token permissions, endpoint và project allowlist. |
| Log chứa giá trị credential | Script in biến, bật trace hoặc công cụ ghi request headers. | Thu hồi/rotate credential, xóa log theo quy trình và sửa script để không lặp. |

Nếu nghi ngờ credential đã bị lộ, dừng luồng phát hành liên quan, thu hồi hoặc rotate credential theo quy trình tổ chức, rồi kiểm tra log truy cập ở hệ thống đích. Masked variable không làm credential đã bị gửi ra ngoài trở nên an toàn.

## Bài thực hành

1. Tạo một merge request thử nghiệm thay đổi `.gitlab-ci.yml` và một script build; review các lệnh mà pipeline sẽ thực thi.
2. Chạy MR pipeline bằng runner `untrusted-linux` không có secrets production và xác nhận job không thể truy cập protected deploy runner.
3. Tạo protected release tag trong project thử nghiệm và chạy job deploy trên runner riêng.
4. Cấu hình protected environment `production` cùng environment-scoped variable; xác nhận chỉ người được phép mới kích hoạt deploy.
5. Thử thay đổi job để in biến môi trường; kiểm tra log và sửa để không xuất secrets.
6. Tạo cache riêng cho MR và protected refs; xác nhận job untrusted không thể ghi cache mà job release tin cậy sử dụng.
7. Kiểm tra `CI_JOB_TOKEN` chỉ truy cập project/package cần thiết; thu hẹp allowlist nếu quyền rộng hơn yêu cầu.
8. Ghim CI include và image theo revision/version đã review; kiểm tra diff trước khi nâng cấp.
9. Vẽ lại luồng source → CI config → runner → artifact/cache → secret → deployment target cho project của bạn và đánh dấu quyền tại từng ranh giới.

Khi hoàn thành, bạn có thể xác định rõ ai kiểm soát mã nguồn, cấu hình nào được thực thi, runner nào nhận job và credential nào được cấp. Tách workload theo mức độ tin cậy, giới hạn quyền và xác minh artifact giúp pipeline vẫn hỗ trợ contributor mà không mở đường tới tài nguyên phát hành nhạy cảm.
