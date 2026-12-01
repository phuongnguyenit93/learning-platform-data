# Không chạy mã từ fork bằng runner có quyền truy cập production

Merge request từ fork có thể chứa mã nguồn, script build, test, dependency hoặc cả thay đổi `.gitlab-ci.yml` do người gửi kiểm soát. Khi pipeline chạy, GitLab Runner thực thi những lệnh đó. Nếu runner có quyền truy cập production, Docker socket của host, kubeconfig, cloud credential hoặc secret dùng chung, mã không tin cậy có thể đánh cắp credential hoặc tác động đến hệ thống thật.

Vì vậy, pipeline cho mã từ fork phải nằm trong một **ranh giới tin cậy riêng**: chỉ dùng runner cô lập dành cho kiểm thử không tin cậy, không cấp secret production, không chia sẻ tài nguyên có thể ghi với pipeline phát hành và không cho job từ fork tiếp cận hạ tầng triển khai. Việc kiểm tra mã và quyết định merge phải diễn ra trước khi mã được chạy trong pipeline có quyền cao.

## 1. Vì sao mã từ fork là mã không tin cậy?

Fork là một bản sao repository nằm trong project khác. Người đóng góp có thể thay đổi nội dung mà project nguồn không kiểm soát, bao gồm:

- Source code và test script được gọi bởi pipeline.
- `.gitlab-ci.yml`, file include cục bộ và script trong thư mục `ci/`.
- Dependency manifest, lockfile, package lifecycle script và build plugin.
- Dockerfile, entrypoint và lệnh chạy trong container.
- Git submodule, generator hoặc công cụ tải về trong quá trình build.
- Các file cấu hình được pipeline dùng để quyết định môi trường, artifact hoặc bước deploy.

Một thay đổi trông giống như sửa tài liệu vẫn có thể thay đổi pipeline hoặc script được gọi gián tiếp. Khi runner thực thi pipeline của merge request, mọi lệnh trong pipeline phải được xem là có thể do tác giả MR kiểm soát.

### Các đường tấn công thường gặp

1. Script đọc biến môi trường rồi gửi token ra máy chủ bên ngoài.
2. Job dùng Docker socket hoặc privileged container để thoát khỏi ranh giới container và tác động host.
3. Shell executor chạy script trực tiếp trên máy runner, nơi có thể còn file, credential hoặc process từ job trước.
4. Job đọc kubeconfig/cloud credential được gắn sẵn trên runner và triển khai hoặc sửa tài nguyên production.
5. Pipeline ghi dữ liệu độc hại vào cache dùng chung; pipeline đáng tin cậy khôi phục cache và thực thi payload đó.
6. Artifact do fork tạo ra bị pipeline phát hành tin tưởng và dùng làm binary/image chính thức.
7. Thay đổi `.gitlab-ci.yml` thêm job mới để thu thập secret hoặc gửi dữ liệu ra ngoài.

Do đó, không đánh giá mức độ tin cậy chỉ dựa trên tên branch, nội dung MR hoặc trạng thái pipeline xanh.

## 2. Fork merge request pipeline chạy ở đâu?

Thông thường, khi người dùng tạo merge request từ fork, pipeline chạy trong project fork. Pipeline đó sử dụng cấu hình và tài nguyên CI/CD của fork, không tự động có quyền truy cập protected variables, protected runners hoặc tài nguyên riêng của project đích.

GitLab cũng cho phép thành viên project đích chạy pipeline của fork merge request trong project đích. Thao tác này cần được xem là một quyết định tin cậy có chủ ý: pipeline được đánh giá trong bối cảnh project đích và có thể tiếp cận những tài nguyên không có trong fork, tùy cấu hình và điều kiện bảo vệ của GitLab. Mã `.gitlab-ci.yml` từ source branch vẫn có thể là mã do người gửi MR kiểm soát.

| Tình huống | Rủi ro và cách xử lý |
|---|---|
| Fork MR chạy pipeline trong project fork | Vẫn phải dùng runner không tin cậy. Không giả định code an toàn chỉ vì pipeline chạy ở fork. |
| Thành viên project đích chọn chạy fork MR pipeline trong parent project | Chỉ thực hiện sau khi review cấu hình pipeline và mã sẽ chạy; vẫn không cấp production secrets hoặc runner đặc quyền cho job MR. |
| MR từ branch cùng project | Code vẫn có thể thay đổi script và `.gitlab-ci.yml`; dùng runner kiểm thử không có quyền production. |
| Pipeline trên protected branch/tag sau khi merge hoặc phát hành | Chỉ chạy sau review và áp dụng protected refs, protected runners, protected variables cùng quyền deploy riêng. |

Điểm quan trọng là phân biệt **nơi pipeline được tạo** với **mức độ tin cậy của mã được thực thi**. Chạy một pipeline trong project chính không biến mã từ fork thành mã đáng tin cậy.

## 3. Không cấp quyền production cho job từ fork

Runner production có thể có quyền tới cluster, registry, database, cloud account hoặc mạng nội bộ. Job từ fork không được chạy trên runner này, kể cả khi script chỉ có vẻ như đang chạy test.

Không gắn vào runner dành cho mã không tin cậy:

- Kubeconfig production hoặc service account có quyền deploy.
- Cloud access key, deploy token, signing key hoặc credential registry có quyền ghi release.
- Docker socket của host, container runtime socket hoặc mount thư mục nhạy cảm.
- Shell executor dùng chung máy với deployment process.
- Network route trực tiếp tới control plane, production database hoặc metadata service.
- Cache, workspace hoặc volume có thể ghi/đọc chung với runner phát hành.

Hãy cấp runner riêng cho merge request, với executor và máy thực thi dùng một lần hoặc được reset sạch sau mỗi job. Runner nên chạy trong mạng hạn chế, không có route tới production và không lưu credential dài hạn.

## 4. Thiết kế hai vùng runner theo mức độ tin cậy

Một mô hình thực tế tách runner thành hai nhóm:

| Thuộc tính | Runner cho mã không tin cậy | Runner phát hành đáng tin cậy |
|---|---|---|
| Nguồn job | Fork MR và các pipeline kiểm thử chưa được tin cậy. | Protected branch/tag sau review và pipeline phát hành. |
| Phạm vi | Chỉ build/test/lint với dữ liệu không nhạy cảm. | Build release, ký artifact và deploy theo quyền được cấp. |
| Executor | VM/container cô lập, ephemeral; ưu tiên không có quyền host. | Runner riêng, hardening và kiểm soát truy cập nghiêm ngặt. |
| Credential | Không có production secret; chỉ token tối thiểu cho tác vụ công khai nếu cần. | Protected variables hoặc workload identity có scope giới hạn. |
| Network | Chỉ truy cập dependency mirror, registry đọc và dịch vụ test cần thiết. | Chỉ mở các endpoint deploy/registry cần thiết. |
| Docker | Không privileged, không mount Docker socket host. | Chỉ bật quyền cần thiết trong runner được bảo vệ và có kiểm soát. |
| Workspace/cache | Không chia sẻ với pipeline phát hành; dọn sau job. | Phân vùng theo project và mức tin cậy. |
| Quyền hệ thống | Không có quyền production. | RBAC/role chỉ đủ thao tác phát hành được giao. |

```mermaid
flowchart TD
    A["Fork merge request"] --> B["MR pipeline"]
    B --> C["Untrusted runner pool"]
    C --> D["Lint / unit test / static checks"]
    D --> E["Kết quả kiểm tra, không có production secret"]
    E --> F["Review và merge"]
    F --> G["Protected branch/tag pipeline"]
    G --> H["Trusted release runner"]
    H --> I["Build / sign / publish artifact"]
    I --> J["Protected environment và deploy approval"]
    J --> K["Production"]
    C -. "Không có route hoặc credential" .-> K
```

Ranh giới này phải được thực thi ở cấu hình runner, quyền project, network và credential. Chỉ vẽ hai tag runner khác nhau trong YAML là chưa đủ.

## 5. Runner tag không phải ranh giới bảo mật

Job có thể yêu cầu runner bằng `tags`:

```yaml
mr_checks:
  stage: test
  tags:
    - untrusted-linux
  script:
    - ./ci/test.sh
```

Tag giúp GitLab chọn runner có tag tương ứng. Tag không tự xác thực độ tin cậy của source code và không ngăn job khác yêu cầu tag đó. Nếu một runner production có tag `production`, người có thể sửa `.gitlab-ci.yml` có thể thêm tag này vào job.

Để bảo vệ runner phát hành:

1. Bật thuộc tính **Protected** cho runner trong cấu hình GitLab.
2. Chỉ cho runner protected chạy pipeline từ protected branches/tags theo điều kiện GitLab hỗ trợ.
3. Không cho phép runner protected nhận job từ merge request không đáp ứng điều kiện protected-ref của GitLab.
4. Giới hạn ai có thể thay đổi runner, tag, project/group assignment và cấu hình runner.
5. Không đăng ký runner production ở chế độ shared rộng nếu nó có credential hoặc network đặc quyền.
6. Kiểm tra runner scope và quyền sử dụng ở project/group trước khi bật.

Protected runner là một lớp bảo vệ; vẫn cần protected refs, protected variables, protected environments và review. Theo quy tắc GitLab, việc dùng protected variables/runners trong MR pipeline có các điều kiện chặt chẽ, bao gồm source và target branch được bảo vệ và thuộc cùng project, cùng quyền của người khởi chạy. Fork MR không đáp ứng điều kiện cùng project, vì vậy không được dựa vào protected runner để cho fork chạy mã đặc quyền.

## 6. Cấu hình pipeline: kiểm thử MR và deploy từ protected ref

Ví dụ dưới đây tách job kiểm thử MR khỏi job triển khai production. Runner tag `untrusted-linux` phải trỏ tới runner đã harden và không có credential production. Runner `protected-production` phải là runner protected, chỉ được cấp cho project/ref tin cậy.

```yaml
stages:
  - test
  - package
  - deploy

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG'
    - when: never

mr_checks:
  stage: test
  image: alpine:3.20
  tags:
    - untrusted-linux
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  variables:
    GIT_STRATEGY: fetch
  script:
    - ./ci/lint.sh
    - ./ci/unit-test.sh
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/
    expire_in: 7 days

build_release:
  stage: package
  image: registry.example.com/ci/release-builder:1.0
  tags:
    - protected-release
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - ./ci/build-release.sh
    - ./ci/verify-artifact.sh dist/
  artifacts:
    paths:
      - dist/
    expire_in: 14 days

deploy_production:
  stage: deploy
  image: registry.example.com/ci/deployer:1.0
  tags:
    - protected-production
  needs:
    - job: build_release
      artifacts: true
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - ./ci/deploy.sh dist/
```

Đây là ví dụ cấu trúc; cần điều chỉnh tool image, script và stage theo project. Những điểm bảo mật cần giữ:

- `mr_checks` chỉ chạy trên runner không tin cậy và không nhận biến production.
- `build_release` chỉ chạy trên protected branch/tag; runner phải được đánh dấu protected ở GitLab.
- `deploy_production` chỉ xuất hiện trên protected tag và là manual blocking job.
- `production` phải được cấu hình thành protected environment với nhóm được phép deploy.
- Không đặt credential production ở cấp project/group theo cách khiến MR pipeline có thể đọc được.

`rules` trong YAML giúp điều khiển job xuất hiện, nhưng không thay thế cài đặt Protected của runner/environment. Nếu người dùng có thể sửa pipeline config trong project chính, họ có thể sửa `rules`; các lớp quyền ở GitLab vẫn phải ngăn job không tin cậy lấy runner/secret đặc quyền.

## 7. Điều kiện của protected variables và protected environments

Protected CI/CD variables chỉ được cung cấp cho pipeline đáp ứng điều kiện protected ref và chính sách của GitLab. Không đặt một biến là protected rồi mặc định mọi MR pipeline đều không thể truy cập trong mọi tình huống; hãy kiểm tra phiên bản GitLab, loại pipeline, project nguồn/đích và cài đặt cho phép MR pipeline truy cập protected resources.

Đặc biệt:

- Fork MR không được cấp production secrets.
- Không bật tùy chọn cho MR pipeline truy cập protected variables/runners để tiện chạy test từ fork.
- Masked chỉ giúp che giá trị khớp trong log; script độc hại có thể encode, chia nhỏ hoặc gửi secret qua network. Masking không ngăn exfiltration.
- Protected environment giới hạn ai được deploy, nhưng không tự làm an toàn một runner có credential production nếu runner vẫn nhận job không tin cậy.
- Không lưu secret trong artifact, dotenv report, cache hoặc file workspace.
- Nếu một job chỉ cần đọc registry, dùng credential read-only và repository scope phù hợp.

Với cloud provider hỗ trợ OIDC, cân nhắc job identity/token ngắn hạn với trust policy giới hạn project, ref, environment và audience. Token ngắn hạn giảm rủi ro lưu secret lâu dài, nhưng trust policy vẫn phải từ chối fork MR và ref không được bảo vệ.

## 8. Không để pipeline config từ fork điều khiển runner đặc quyền

GitLab CI đọc cấu hình pipeline từ repository/ref được chạy. Một fork MR có thể thay `.gitlab-ci.yml` để:

- Thêm job chạy lệnh tùy ý.
- Đổi image sang image không tin cậy.
- Thêm `services`, privileged mode nếu runner cho phép hoặc mount không an toàn.
- Thay script được gọi bởi job có tên quen thuộc.
- Thay `rules`, `tags`, `needs`, `include` hoặc artifact paths.
- Gửi request tới endpoint ngoài để lấy dữ liệu.

Vì vậy, không dùng tên job, tag runner hoặc nội dung comment MR làm bằng chứng rằng pipeline an toàn. Hãy review diff của `.gitlab-ci.yml`, file include và script build/test như code có khả năng thực thi.

Nếu cần một pipeline kiểm tra do project đích quản lý, có thể dùng pipeline configuration đã kiểm soát để chạy các bước đọc source MR trong runner cô lập. Cách triển khai cụ thể cần tránh việc thực thi config từ fork với quyền của project đích. Không tạo một job đặc quyền trong parent pipeline rồi checkout và chạy script tùy ý từ fork.

### Kiểm soát `include`

- Pin CI template bên ngoài vào version hoặc commit SHA cụ thể, tránh branch mutable.
- Review thay đổi template như thay đổi mã thực thi.
- Giới hạn quyền sửa template và project cung cấp template.
- Không cho fork tự đổi `include` để nạp template có thể truy cập credential production.
- Theo dõi `include:remote`, component và project include được sử dụng trong pipeline.

## 9. Cô lập Docker và executor

Docker không tự động tạo ranh giới bảo mật hoàn chỉnh. Container vẫn chia sẻ kernel host; cấu hình privileged hoặc socket mount có thể trao quyền gần tương đương host.

Với runner cho mã từ fork:

- Tránh shell executor trên máy có file hoặc credential nhạy cảm.
- Không mount `/var/run/docker.sock` hoặc container runtime socket.
- Không dùng privileged Docker-in-Docker nếu không có nhu cầu được đánh giá và cách ly mạnh.
- Nếu cần build image, cân nhắc builder rootless hoặc dịch vụ build tách biệt không có quyền production.
- Dùng VM/instance ephemeral hoặc executor tạo môi trường riêng cho mỗi job.
- Reset filesystem, process, network namespace và credential sau mỗi job.
- Giới hạn CPU, memory, disk và thời gian chạy để chống cạn tài nguyên.
- Cập nhật runner, kernel, container runtime và base image.

Nếu tổ chức bắt buộc dùng privileged runner để build container image, hãy đặt nó trong pool riêng, không có production credential hoặc network route, và chỉ chạy source đã được tin cậy theo quy trình riêng. Không chia sẻ pool đó với deployment runner.

## 10. Ngăn cache poisoning và artifact bị tin nhầm

Cache giúp tăng tốc dependency/build nhưng có thể trở thành kênh đưa dữ liệu từ pipeline không tin cậy sang pipeline đáng tin cậy.

Ví dụ rủi ro:

1. Fork MR ghi payload vào cache key dùng chung.
2. Pipeline protected branch khôi phục cache đó.
3. Script build hoặc package manager đọc và thực thi payload.
4. Payload chạy trong job có quyền publish hoặc deploy.

Biện pháp:

- Không dùng chung cache ghi được giữa untrusted runner và trusted release runner.
- Phân tách cache theo project, trust level, ref hoặc lockfile; dùng key prefix riêng cho nhóm untrusted.
- Giữ cơ chế tách cache protected/non-protected của GitLab; không bật chia sẻ cache giữa hai nhóm nếu không có kiểm soát.
- Với dữ liệu có thể thực thi, ưu tiên tải dependency từ registry/mirror có xác minh checksum và lockfile.
- Không xem cache là artifact đáng tin cậy hoặc bằng chứng build provenance.
- Artifact do MR tạo chỉ phục vụ review/test; không promote thẳng vào production.
- Build lại hoặc xác minh artifact trong pipeline protected trước khi ký và publish release.
- Ký artifact/image và lưu provenance từ pipeline đáng tin cậy nếu quy trình yêu cầu supply-chain assurance.

Artifact và cache có mục đích khác nhau. Artifact là đầu ra được lưu theo job/pipeline; cache là dữ liệu tái sử dụng để tăng tốc. Cả hai đều cần kiểm soát quyền tải, retention và trust boundary.

## 11. Giới hạn network và dữ liệu mà job không tin cậy có thể truy cập

Ngay cả khi không có secret trong biến môi trường, job vẫn có thể tìm kiếm dữ liệu qua filesystem hoặc network. Runner untrusted nên:

- Chỉ truy cập internet hoặc dependency mirror theo allowlist cần thiết.
- Không truy cập private subnet, production cluster, metadata endpoint của cloud hoặc database thật.
- Không dùng shared volume với runner khác.
- Không lưu credential cloud ở image, home directory hoặc runner config.
- Hạn chế quyền DNS/egress để giảm khả năng gửi dữ liệu ra ngoài nếu môi trường yêu cầu.
- Dùng test service riêng với dữ liệu giả lập, không dùng bản sao production chứa dữ liệu nhạy cảm.
- Dọn workspace, container và volume sau mỗi job.

Nếu job cần truy cập package registry nội bộ, cấp credential read-only và chỉ cho repository cần thiết. Không dùng credential ghi registry release cho bước cài dependency.

## 12. Quản lý `CI_JOB_TOKEN` và các token tự động

Mỗi job GitLab có `CI_JOB_TOKEN` với quyền giới hạn theo endpoint và chính sách project. Dù token ngắn hạn, vẫn phải xem nó là credential có thể bị mã không tin cậy sử dụng trong thời gian job chạy.

- Giữ job token allowlist ở mức tối thiểu.
- Không allowlist project fork hoặc group công khai để truy cập project có package/repository nhạy cảm.
- Không cấp quyền đọc/ghi registry hoặc package vượt nhu cầu của job MR.
- Tránh dùng job token của pipeline không tin cậy để trigger downstream pipeline có quyền cao.
- Nếu job chỉ cần clone source công khai, không cấp token bổ sung.
- Kiểm tra endpoint được job token hỗ trợ và quyền của người khởi chạy.

Các token khác như deploy token, project access token, cloud credential hoặc signing key không nên được tạo sẵn trên runner untrusted. Nếu cần xác thực cho test, dùng token giả lập hoặc credential read-only có phạm vi hẹp và không thể truy cập production.

## 13. Quy trình đưa mã từ fork vào production

Một luồng an toàn có thể tổ chức như sau:

1. Fork MR chạy lint, unit test và static analysis trên runner untrusted.
2. Pipeline tạo test report/artifact phục vụ reviewer, không chứa secret.
3. Reviewer kiểm tra source, `.gitlab-ci.yml`, scripts, Dockerfile, dependency và thay đổi CI template.
4. Chạy kiểm tra bổ sung trên môi trường staging cô lập nếu cần; không dùng production credential.
5. Merge vào protected branch sau khi đạt chính sách review và kiểm tra.
6. Pipeline protected branch build lại artifact từ source đã merge bằng trusted release runner.
7. Kiểm thử artifact, tạo checksum/digest, ký và publish vào registry tin cậy.
8. Tạo release từ protected tag hoặc quy trình phát hành được phê duyệt.
9. Deploy production qua protected environment, runner riêng và credential ngắn hạn/giới hạn.
10. Lưu commit SHA, image digest, pipeline ID, người deploy và kết quả.

```mermaid
sequenceDiagram
    participant C as Contributor fork
    participant M as MR pipeline
    participant U as Untrusted runner
    participant R as Reviewer
    participant P as Protected pipeline
    participant T as Trusted runner
    participant D as Production
    C->>M: Tạo merge request
    M->>U: Chạy lint/test không có secret
    U-->>M: Test reports
    R->>R: Review source và CI config
    R->>P: Merge vào protected branch
    P->>T: Build lại và xác minh artifact
    T->>T: Ký/publish digest
    T->>D: Deploy qua protected environment
```

Điểm chuyển trust xảy ra sau review và merge vào ref được bảo vệ. Artifact từ fork không tự trở thành artifact release; pipeline tin cậy nên build lại từ commit đã được merge hoặc xác minh provenance theo chính sách supply chain.

## 14. Quy trình xử lý khi cần chạy fork pipeline trong parent project

Có thể có tình huống cần dùng runner hoặc dependency của project chính để kiểm tra MR từ fork. Trước khi chọn chạy pipeline trong parent project:

1. Review toàn bộ thay đổi `.gitlab-ci.yml`, include, shell script, Dockerfile và package lifecycle scripts.
2. Xác nhận pipeline chỉ dùng runner untrusted, không có production variables hoặc protected resource.
3. Kiểm tra job không mount Docker socket, host path, kubeconfig hoặc shared workspace.
4. Kiểm tra network egress và endpoint mà script có thể gọi.
5. Không chạy lại pipeline trong parent project chỉ vì pipeline ở fork thiếu runner.
6. Nếu không thể bảo đảm cô lập, yêu cầu contributor cập nhật fork hoặc dùng runner test riêng.

Người có quyền chạy pipeline trong parent project cần hiểu rằng hành động đó có thể đưa mã không tin cậy vào môi trường thực thi của project chính. Review trước khi chạy là bắt buộc theo quy trình nội bộ.

## 15. Những cấu hình không đủ an toàn nếu đứng riêng

| Cấu hình | Vì sao chưa đủ | Cần kết hợp với |
|---|---|---|
| Job dùng tag `untrusted` | Người sửa YAML có thể đổi tag; tag không giới hạn quyền runner. | Runner pool riêng, runner scope, protected runner cho release và quyền project. |
| Biến được đánh dấu masked | Script có thể encode hoặc gửi secret qua network. | Không cấp secret cho job không tin cậy. |
| `rules` loại job deploy trên MR | Pipeline config từ fork có thể thay rules. | Protected runner, protected environment và credential không khả dụng cho MR. |
| Container image riêng | Container vẫn chia sẻ kernel và có thể có mount/privileged. | Executor isolation, không socket/host mount, ephemeral environment. |
| Cache key khác nhau | Key có thể cấu hình sai hoặc dùng chung qua fallback key. | Tách cache storage/trust level và không dùng dữ liệu untrusted trong release. |
| Artifact access hạn chế | Job token/API hoặc project permission có thể là đường tải khác. | Phân quyền project, token allowlist, retention và không chứa secret. |
| Pipeline xanh | Test có thể bị sửa hoặc bỏ qua trong MR. | Review code/config và kiểm tra độc lập trên protected pipeline. |

## 16. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Fork MR không có runner phù hợp | Runner production được bảo vệ hoặc project fork không có runner riêng. | Cấp runner untrusted cho MR; không mở runner production để giải quyết. |
| Fork MR không thấy CI/CD variable | Variable được protected hoặc không thuộc project fork. | Đây là hành vi bảo vệ mong đợi; không chuyển secret production sang fork. |
| Job MR chạy trên runner production | Runner không protected, scope/tag cấu hình rộng hoặc job được chạy trong parent project với runner không phù hợp. | Dừng runner/job, kiểm tra runner assignment, protected flag, scope và audit log. |
| Job MR có thể truy cập cluster | Runner có kubeconfig, network route hoặc token quyền cao. | Thu hồi credential, cách ly runner, rà soát cluster audit và chuyển sang runner untrusted. |
| Release job dùng cache do MR tạo | Cache key/fallback key hoặc storage dùng chung giữa trust levels. | Tách cache, xóa cache bị ảnh hưởng và build lại trong protected pipeline. |
| Artifact từ fork được deploy | Pipeline downstream tin artifact mà không xác minh nguồn. | Chặn promotion, build lại từ protected commit và pin digest/provenance. |
| Masked secret xuất hiện dưới dạng mã hóa | Script biến đổi giá trị trước khi in/gửi. | Coi job đã có quyền secret là bị xâm phạm; thu hồi/rotate credential và điều tra egress. |
| Parent pipeline bị thay đổi bởi MR | `.gitlab-ci.yml` hoặc include từ source branch được thực thi trong project chính. | Review CI config và không chạy parent pipeline với quyền cao. |

Khi nghi ngờ credential đã bị lộ, cần thu hồi/rotate token, kiểm tra log truy cập registry/cloud/cluster, xóa runner/VM bị ảnh hưởng và xác định cache/artifact có chứa dữ liệu bị tác động. Không chỉ sửa YAML rồi tiếp tục deploy.

## 17. Checklist bảo vệ pipeline trước mã từ fork

- Fork MR chỉ chạy trên runner untrusted đã cô lập.
- Runner untrusted không có production secrets, kubeconfig hoặc cloud credential.
- Runner untrusted không có Docker socket, privileged host access hoặc shared volume nhạy cảm.
- Network không thể truy cập production control plane/database/metadata endpoint.
- Protected runners chỉ chạy ref đáp ứng điều kiện bảo vệ của GitLab.
- Protected variables và protected environments không cấp cho fork MR.
- Không bật quyền truy cập protected resources cho MR pipeline chỉ để tiện build.
- Cache và artifact không tạo đường ghi từ untrusted sang trusted pipeline.
- Job token allowlist và quyền registry được giới hạn.
- `.gitlab-ci.yml`, includes, Dockerfile và build scripts được review như mã thực thi.
- Artifact phát hành được build/xác minh lại từ protected commit.
- Production deploy cần protected ref, protected environment và credential tối thiểu.
- Có audit log và quy trình thu hồi credential khi phát hiện rò rỉ.

## 18. Ghi nhớ

Mã từ fork có thể kiểm soát source, test script, dependency và `.gitlab-ci.yml`; vì vậy, mọi job của fork MR phải được xem là không tin cậy. Chạy chúng trên runner riêng, ephemeral, không có production secret, không có Docker socket/host mount và không có network route tới production. Runner tag, masked variables hoặc `rules` riêng lẻ không tạo thành ranh giới bảo mật. Hãy dùng protected runners, protected refs, protected variables và protected environments cho pipeline phát hành; tách cache/artifact theo trust level; review pipeline config; rồi build lại artifact trên protected pipeline sau khi merge. Không chạy mã từ fork bằng runner có quyền truy cập production.
