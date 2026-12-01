# Phân quyền tối thiểu cho xuất bản và triển khai

Trong GitLab CI/CD, một pipeline có thể tạo gói phần mềm, đẩy image lên container registry, phát hành package hoặc triển khai ứng dụng lên staging và production. Mỗi thao tác cần một danh tính có quyền phù hợp. Nếu mọi job đều dùng chung một token có quyền quản trị rộng, một lỗi trong script hoặc một pipeline từ nguồn không đáng tin cậy có thể làm lộ credential và ảnh hưởng đến nhiều hệ thống.

**Phân quyền tối thiểu (least privilege)** nghĩa là mỗi job chỉ nhận đúng quyền, đúng tài nguyên và trong đúng khoảng thời gian cần thiết để hoàn thành công việc. Job build không cần quyền triển khai production; job publish image không cần quyền sửa cấu hình project; job triển khai staging không cần credential production. Tách danh tính theo mục đích giúp giới hạn phạm vi sự cố, dễ kiểm tra và thu hồi quyền.

## 1. Bắt đầu từ thao tác cần thực hiện

Trước khi tạo token hoặc cấp quyền, hãy xác định chính xác job cần làm gì và truy cập tài nguyên nào.

| Công việc | Tài nguyên cần truy cập | Quyền tối thiểu cần xem xét |
|---|---|---|
| Build và chạy test | Repository, dependency registry, artifact của job | Đọc source và dependency; ghi artifact của chính pipeline nếu cần. |
| Publish container image | Container registry của project đích | Đẩy image vào đúng repository và tag được phép. |
| Publish package | Package registry của project hoặc group | Ghi package vào đúng phạm vi; chỉ đọc dependency cần thiết. |
| Deploy staging | Cluster hoặc nền tảng staging | Cập nhật ứng dụng trong namespace/resource staging được chỉ định. |
| Deploy production | Cluster hoặc nền tảng production | Cập nhật đúng workload production; quyền được bảo vệ và kiểm soát riêng. |
| Quản trị GitLab project | API hoặc thiết lập project | Chỉ cấp cho tác vụ quản trị thật sự cần; không đưa quyền này vào job build thông thường. |

Không nên bắt đầu bằng câu hỏi “cần token nào có quyền rộng nhất để lệnh chạy được?”. Hãy bắt đầu từ API, registry, namespace hoặc môi trường cụ thể mà job cần truy cập. Sau đó chọn danh tính có quyền hẹp nhất trên tài nguyên đó.

## 2. Tách danh tính theo vai trò của pipeline

Một quy trình phát hành thường có ít nhất ba nhóm job:

1. **Build và kiểm thử**: đọc mã nguồn, tải dependency, tạo artifact. Nhóm này thường không cần credential ghi registry hoặc triển khai.
2. **Publish**: nhận đầu ra đã được kiểm tra và đẩy image/package lên registry. Nhóm này cần quyền ghi đúng registry đích.
3. **Deploy**: lấy phiên bản đã publish và triển khai vào môi trường. Nhóm này cần danh tính được phép cập nhật đúng môi trường, với quyền staging và production tách biệt.

```mermaid
flowchart TD
    SRC["Repository và commit"] --> BUILD["Build / Test job<br/>Đọc source, tạo artifact"]
    BUILD --> ART["Artifact hoặc package"]
    ART --> PUB["Publish job<br/>Chỉ ghi registry đích"]
    PUB --> IMG["Image/package có version"]
    IMG --> STG["Deploy staging<br/>Danh tính staging"]
    IMG --> GATE["Protected environment<br/>Quyền deploy / approval"]
    GATE --> PROD["Deploy production<br/>Danh tính production"]
```

Mỗi nhóm job nên có credential riêng. Một token publish bị lộ chỉ nên cho phép ghi vào registry được chỉ định; nó không nên có quyền xóa project hoặc triển khai production. Credential production cũng không nên xuất hiện trong job build, test hoặc merge request pipeline.

Nếu staging và production dùng chung một cluster, vẫn nên tách service account, namespace và quyền RBAC. Nếu hai môi trường nằm ở hai tài khoản cloud hoặc cluster khác nhau, hãy dùng hai danh tính riêng tương ứng.

## 3. Chọn đúng loại credential

GitLab và hệ thống bên ngoài cung cấp nhiều loại danh tính. Mỗi loại phù hợp với phạm vi và vòng đời khác nhau.

| Cơ chế | Phù hợp khi | Lưu ý về quyền |
|---|---|---|
| `CI_JOB_TOKEN` | Job truy cập các tài nguyên GitLab được hỗ trợ trong phạm vi job/pipeline. | Token tồn tại trong thời gian job; quyền phụ thuộc project, endpoint, người khởi chạy và allowlist khi truy cập project khác. |
| Deploy token | Đọc/ghi repository, registry hoặc package registry theo các scope được hỗ trợ. | Tạo token riêng cho project/group và chỉ bật scope cần thiết. |
| Project access token | Tự động hóa cần danh tính bot gắn với một project và các scope API/repository tương ứng. | Có thể tạo quyền rộng nếu chọn role/scope không phù hợp; đặt ngày hết hạn và thu hồi khi không còn dùng. |
| Group access token | Tự động hóa cần truy cập nhiều project trong một group. | Phạm vi rộng hơn project token; chỉ dùng khi thật sự cần quản lý tập trung. |
| Personal access token | Tác vụ đặc biệt gắn với tài khoản cá nhân khi không có lựa chọn phù hợp hơn. | Phụ thuộc danh tính người dùng và có thể tồn tại lâu; tránh dùng trong pipeline dùng chung. |
| OIDC ID token | Job cần xác thực với cloud hoặc dịch vụ bên ngoài hỗ trợ workload identity federation. | Cấp token ngắn hạn; trust policy của bên nhận phải giới hạn project, ref, môi trường và audience. |
| Service account của nền tảng đích | Job cần thao tác trong Kubernetes hoặc hệ thống triển khai. | Cấp quyền tối thiểu ở namespace/resource cần thiết; không dùng tài khoản quản trị cluster cho mọi job. |

Không có một loại token phù hợp cho mọi thao tác. Nếu chỉ cần push image vào registry của project hiện tại, hãy kiểm tra khả năng dùng job token hoặc credential registry được GitLab cấp cho job trước khi tạo access token có scope API rộng. Nếu cần triển khai lên cloud, OIDC federation thường giúp tránh lưu cloud access key dài hạn trong GitLab.

## 4. Dùng `CI_JOB_TOKEN` trong đúng phạm vi

`CI_JOB_TOKEN` là token ngắn hạn do GitLab cấp cho mỗi job. Token được tạo khi job chạy và hết hiệu lực sau khi job kết thúc. Nó có thể truy cập một số tài nguyên GitLab được hỗ trợ, chẳng hạn repository, package registry, container registry hoặc API endpoint nhất định, tùy tính năng và cấu hình của GitLab.

Các giới hạn cần hiểu:

- Token không tương đương personal access token và không có toàn bộ quyền API của người dùng.
- Quyền truy cập phụ thuộc endpoint được hỗ trợ, quyền của người khởi chạy pipeline và cấu hình của project đích.
- Khi job ở project A truy cập project B, project B có thể cần đưa project A vào job token allowlist và cho phép loại truy cập tương ứng.
- Một số thao tác ghi registry hoặc package có thể cần bật quyền tương ứng trong project settings và còn phụ thuộc phiên bản GitLab.
- Không nên truyền `CI_JOB_TOKEN` ra ngoài job hoặc lưu nó trong artifact, cache hay log.

Ví dụ đăng nhập vào container registry của project hiện tại bằng credential job được GitLab cấp:

```yaml
publish_image:
  stage: publish
  script:
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    - docker build --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
```

Ví dụ giả định runner có Docker CLI và Docker daemon phù hợp, project đã bật container registry và job được phép ghi vào registry. Không in token hoặc password ra log. Với các thao tác vượt phạm vi job token, hãy chọn credential khác có scope cụ thể thay vì nâng quyền job token một cách không kiểm soát.

## 5. Deploy token và access token: giới hạn scope và vòng đời

Deploy token thích hợp cho một số thao tác tự động hóa với repository, container registry hoặc package registry. Khi tạo token, chỉ bật scope cần thiết. Ví dụ, job chỉ tải image thì cần quyền đọc registry; job publish image cần quyền ghi registry tại nơi phát hành.

Project/group access token phù hợp khi cần một danh tính bot thực hiện các thao tác API hoặc repository mà job token không hỗ trợ. Khi tạo, hãy chọn role tối thiểu, scope tối thiểu và thời hạn ngắn nhất phù hợp với quy trình. Không cấp `api` chỉ vì một lệnh đơn lẻ cần một endpoint đọc; hãy xem scope hẹp hơn như `read_api` hoặc scope chuyên biệt nếu endpoint hỗ trợ.

Thực hành quản lý token:

- Tạo token riêng cho từng mục đích, project và môi trường.
- Đặt tên mô tả được job hoặc hệ thống sử dụng token.
- Đặt ngày hết hạn và lịch thay mới trước khi token hết hạn.
- Không dùng chung token cá nhân của developer cho pipeline production.
- Thu hồi token ngay khi job, project hoặc tích hợp không còn cần nó.
- Ghi nhận chủ sở hữu, scope, nơi lưu và quy trình xoay vòng token.

Nếu một token cần quyền trên nhiều project, hãy xác nhận rằng phạm vi group là cần thiết. Một token có thể dùng ở nhiều project tiện cho vận hành nhưng cũng làm tăng số tài nguyên bị ảnh hưởng nếu token bị lộ.

## 6. Dùng OIDC để triển khai mà không lưu cloud key dài hạn

Khi cloud provider hoặc nền tảng đích hỗ trợ OpenID Connect (OIDC) workload identity federation, GitLab job có thể nhận ID token và dùng token đó để xin credential ngắn hạn. Hệ thống đích xác minh chữ ký, issuer, audience và claims của token trước khi cấp quyền.

Ví dụ khai báo ID token trong job:

```yaml
deploy_staging:
  stage: deploy
  image: registry.example.com/ci/cloud-cli:stable
  environment:
    name: staging
  id_tokens:
    CLOUD_ID_TOKEN:
      aud: https://identity.example.com
  script:
    - cloud-cli auth federated --token "$CLOUD_ID_TOKEN" --role "$STAGING_DEPLOY_ROLE"
    - cloud-cli deploy --environment staging --artifact "$PACKAGE_URI"
```

Tên CLI, endpoint và lệnh xác thực trong ví dụ là placeholder, cần thay bằng cú pháp của cloud provider. `aud` phải khớp audience mà bên nhận cấu hình. Biến `STAGING_DEPLOY_ROLE` chỉ là định danh role, không phải secret; trust policy phía cloud phải kiểm tra claims để chỉ nhận token từ project, ref và môi trường được phép.

### Giới hạn trust policy

Không nên chỉ kiểm tra rằng token đến từ GitLab. Trust policy của cloud nên giới hạn tối thiểu:

- Issuer đúng instance GitLab tin cậy.
- Audience đúng dịch vụ xác thực dự kiến.
- Project hoặc namespace đúng.
- Branch/tag hoặc loại ref được phép, ưu tiên ref được bảo vệ.
- Môi trường triển khai đúng, ví dụ `staging` hoặc `production`.
- Trạng thái protected của ref/environment nếu claim đó được phát hành và nền tảng đích hỗ trợ kiểm tra.

Tách role staging và production. Token của job staging không được phép đổi thành role production chỉ bằng cách sửa một biến trong YAML. Điều kiện cấp role production phải được khóa trong trust policy của cloud và kết hợp với protected environment của GitLab.

OIDC token có thời hạn ngắn nhưng vẫn là credential trong thời gian hiệu lực. Không in token, không lưu vào artifact/cache và không truyền sang job không cần sử dụng.

## 7. Bảo vệ branch, tag và biến nhạy cảm

Credential có scope hẹp vẫn có thể bị lộ nếu được cấp cho pipeline chạy từ mã nguồn không đáng tin cậy. Cần kết hợp quyền của credential với chính sách bảo vệ nguồn chạy.

### Protected branches và protected tags

Protected branch/tag giới hạn ai được push, merge hoặc tạo ref phát hành theo chính sách project. Đây là cơ sở để bảo vệ pipeline có quyền publish hoặc deploy. Job phát hành nên chỉ chạy trên branch/tag đã được bảo vệ, với rule kiểm tra ref phù hợp.

Ví dụ chỉ cho phép job triển khai trên ref được bảo vệ:

```yaml
deploy_production:
  stage: deploy
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_TAG'
      when: manual
    - when: never
  script:
    - ./ci/deploy-production.sh
```

Rule giúp chọn pipeline/job theo ngữ cảnh. Nó không thay thế cấu hình protected tag trong GitLab, quyền của người tạo tag hoặc quyền của môi trường production. Cần cấu hình cả hai phía để bảo vệ đường phát hành.

### Protected và environment-scoped variables

Các biến chứa credential nên được khai báo trong CI/CD settings, đánh dấu masked và protected khi phù hợp, đồng thời giới hạn environment scope. Ví dụ, `STAGING_DEPLOY_TOKEN` chỉ có scope `staging`, còn `PRODUCTION_DEPLOY_TOKEN` chỉ có scope `production`.

Protected variable chỉ được cấp trong ngữ cảnh ref được bảo vệ theo quy tắc của GitLab. Environment scope giới hạn job nào nhận biến theo tên environment. Hãy kiểm tra cả hai điều kiện: một job có thể chạy trên branch đúng nhưng không khai báo environment phù hợp, hoặc ngược lại.

Masking giúp giảm khả năng giá trị xuất hiện nguyên văn trong log; nó không ngăn script được cấp biến đọc và gửi giá trị ra ngoài. Không chạy mã không tin cậy trong job có credential nhạy cảm, kể cả khi biến được đánh dấu masked.

## 8. Protected environments và quyền deploy

GitLab environment mô tả nơi ứng dụng được triển khai, chẳng hạn `staging` hoặc `production`. Protected environment cho phép giới hạn ai được phép triển khai vào môi trường đó. Đây là lớp kiểm soát quyền quan trọng cho production.

Trong `.gitlab-ci.yml`, job khai báo environment:

```yaml
deploy_production:
  stage: deploy
  environment:
    name: production
    url: https://app.example.com
  resource_group: production
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_TAG'
      when: manual
    - when: never
  script:
    - ./ci/deploy-production.sh
```

Sau đó, người quản trị cấu hình `production` là protected environment trong GitLab và chọn nhóm/người được phép deploy theo chính sách của tổ chức. Nếu quy trình yêu cầu phê duyệt, cấu hình deployment approvals hoặc bước phê duyệt tương ứng theo khả năng của phiên bản và gói GitLab đang sử dụng.

`when: manual` chỉ tạo bước chạy thủ công; bản thân nó không chứng minh người bấm có quyền production. Quyền deploy phải được kiểm soát bằng protected environment và quyền người dùng. `resource_group` giúp tuần tự hóa các job triển khai cùng resource để tránh hai lần deploy đồng thời; nó không phải cơ chế phân quyền.

## 9. Giới hạn quyền của runner và job không tin cậy

Runner cũng là một phần của ranh giới bảo mật. Một runner dùng chung cho cả job từ merge request không tin cậy và job release production có thể làm tăng rủi ro nếu workload có quyền truy cập host, network hoặc credential rộng.

Thực hành phù hợp:

- Dùng protected runner cho job chỉ được phép chạy trên protected branch/tag.
- Tách runner hoặc runner pool cho workload tin cậy và không tin cậy khi cần.
- Không mount Docker socket, file cấu hình cloud hoặc credential host vào job không cần quyền đó.
- Giới hạn network egress và quyền truy cập nội bộ theo nhu cầu job.
- Dùng image CI được kiểm soát và ghim version.
- Tránh privileged mode trừ khi có lý do kỹ thuật đã được đánh giá.
- Không cấp secret production cho pipeline từ fork hoặc merge request không tin cậy.

Một job có thể chạy trên runner phù hợp nhưng vẫn không được cấp credential nếu ref/environment không thỏa điều kiện bảo vệ. Hãy thiết kế nhiều lớp kiểm soát độc lập: nguồn pipeline, protected ref, runner, biến bí mật, quyền registry/cloud và protected environment.

## 10. Ví dụ phân tách quyền publish và deploy

Ví dụ sau minh họa ba giai đoạn. Build tạo artifact; publish đẩy image lên registry của project; deploy staging dùng role riêng. Job production có protected environment và ID token riêng.

```yaml
stages:
  - build
  - publish
  - deploy

build_app:
  stage: build
  image: node:22-alpine
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

publish_image:
  stage: publish
  image: docker:27-cli
  needs:
    - job: build_app
      artifacts: true
  services:
    - name: docker:27-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "$DOCKER_TLS_CERTDIR/client"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    - docker build --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"

deploy_staging:
  stage: deploy
  image: registry.example.com/ci/cloud-cli:stable
  environment:
    name: staging
  id_tokens:
    CLOUD_ID_TOKEN:
      aud: https://identity.example.com
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - cloud-cli auth federated --token "$CLOUD_ID_TOKEN" --role "$STAGING_DEPLOY_ROLE"
    - cloud-cli deploy --environment staging --image "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"

deploy_production:
  stage: deploy
  image: registry.example.com/ci/cloud-cli:stable
  environment:
    name: production
    url: https://app.example.com
  resource_group: production
  id_tokens:
    CLOUD_ID_TOKEN:
      aud: https://identity.example.com
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_TAG'
      when: manual
    - when: never
  script:
    - cloud-cli auth federated --token "$CLOUD_ID_TOKEN" --role "$PRODUCTION_DEPLOY_ROLE"
    - cloud-cli deploy --environment production --image "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
```

Đây là ví dụ cấu trúc, cần điều chỉnh theo runner, cloud provider và registry thực tế. Ví dụ Docker-in-Docker giả định runner đã cấu hình privileged mode cùng volume chia sẻ chứng thư TLS client tại `/certs/client`; đây là quyền bổ sung cần được giới hạn cho runner/job tin cậy. Không bật privileged mode một cách mặc định nếu kiến trúc khác có thể đáp ứng. Lệnh `cloud-cli` là placeholder. Các role staging/production phải được giới hạn bằng trust policy riêng phía cloud; production environment phải được đánh dấu protected trong GitLab.

Các lớp quyền trong ví dụ:

1. `build_app` chỉ đọc source/dependency và tạo artifact, không nhận deploy credential.
2. `publish_image` dùng credential job để ghi image vào registry của project; rule giới hạn vào protected ref. Cần bảo đảm job token/registry permission và runner được cấu hình đúng.
3. `deploy_staging` nhận ID token có audience phù hợp và chỉ được cloud cấp role staging.
4. `deploy_production` chỉ xuất hiện trên protected tag, dùng environment production, có thể chạy thủ công và nhận role production qua trust policy riêng.
5. `resource_group` tuần tự hóa deploy production, tránh hai job cập nhật cùng môi trường đồng thời.

Trong môi trường thật, cần cấu hình protected runner, protected tag, protected environment, quyền người được phép deploy, trust policy OIDC và registry access trong GitLab/cloud settings. YAML một mình không thể thay thế toàn bộ thiết lập quyền ở các hệ thống này.

## 11. Artifact, cache và log cũng cần được bảo vệ

Quyền truy cập không chỉ nằm ở token. Artifact, cache và log có thể chứa file cấu hình, metadata triển khai hoặc dữ liệu nhạy cảm.

- Chỉ lưu file cần thiết trong artifact; tránh đưa `.env`, private key, kubeconfig hoặc credential vào thư mục được upload.
- Hạn chế quyền tải artifact theo khả năng cấu hình của GitLab và chỉ giữ trong thời gian cần thiết.
- Không lưu token trong cache; cache có thể được chia sẻ hoặc khôi phục trong những pipeline khác tùy key và chính sách runner.
- Không in biến môi trường hoặc command line chứa secret vào log.
- Tách artifact build khỏi dữ liệu bí mật; job deploy lấy credential riêng khi chạy.
- Dùng image/package digest hoặc tag bất biến để deploy đúng nội dung đã được publish và kiểm tra.

Nếu artifact có chứa file nhạy cảm, hãy sửa nguồn tạo artifact và kiểm tra quyền truy cập ngay; xóa file khỏi workspace không tự động thu hồi mọi bản artifact đã được upload.

## 12. Theo dõi, xoay vòng và thu hồi quyền

Phân quyền tối thiểu cần được duy trì trong suốt vòng đời tích hợp:

1. Ghi nhận token/role nào được dùng bởi job nào, project nào và môi trường nào.
2. Theo dõi lần sử dụng, lịch hết hạn và chủ sở hữu credential.
3. Xoay vòng token theo chu kỳ hoặc khi có thay đổi nhân sự, runner, project hay hệ thống đích.
4. Thu hồi ngay credential không còn cần thiết hoặc có dấu hiệu bị lộ.
5. Kiểm tra audit events, deployment history và log của hệ thống đích để xác định ai đã phát hành hoặc triển khai phiên bản nào.
6. Định kỳ rà soát quyền vượt nhu cầu, token không còn sử dụng và service account có role quá rộng.

Khi xảy ra sự cố, thu hồi hoặc vô hiệu hóa credential bị ảnh hưởng trước, sau đó xác định job, pipeline, artifact và tài nguyên đích có thể đã bị truy cập. Với OIDC, kiểm tra trust policy và khả năng thu hồi session/role phía cloud; với token dài hạn, thu hồi token tại nơi phát hành.

## 13. Những nhầm lẫn thường gặp

- **Dùng một personal access token cho mọi job**: quyền gắn với người dùng và thường rộng hơn nhu cầu của từng job; chọn job token, deploy token, access token bot hoặc OIDC theo tác vụ.
- **Cho rằng `CI_JOB_TOKEN` có toàn bộ quyền API**: token chỉ truy cập các endpoint/tài nguyên được hỗ trợ và chịu giới hạn của project, allowlist cùng quyền người khởi chạy.
- **Dùng chung credential staging và production**: tách role/token, namespace và protected environment theo từng môi trường.
- **Cho rằng `when: manual` là đủ bảo vệ production**: cần protected environment và quyền deploy của người dùng; manual chỉ điều khiển cách khởi chạy job.
- **Cho rằng protected variable an toàn trước mọi script**: job được cấp biến vẫn có thể đọc và gửi giá trị ra ngoài; không cấp cho pipeline không tin cậy.
- **Coi `resource_group` là phân quyền**: nó chỉ điều phối việc chạy tuần tự, không kiểm soát ai được phép deploy.
- **Lưu credential trong dotenv/artifact/cache**: những cơ chế này dùng để truyền hoặc tái sử dụng dữ liệu, không phải secret store.
- **Chỉ giới hạn quyền trong `.gitlab-ci.yml`**: còn phải cấu hình protected refs, runner, environment, registry, RBAC và trust policy ở hệ thống đích.

## 14. Ghi nhớ

Phân quyền tối thiểu bắt đầu từ việc tách build, publish và deploy thành các công việc có danh tính riêng. Dùng job token cho tài nguyên GitLab trong phạm vi được hỗ trợ; deploy token hoặc access token với scope hẹp khi cần; OIDC để xác thực ngắn hạn với cloud; service account có RBAC tối thiểu cho Kubernetes. Kết hợp credential với protected branch/tag, protected variables, protected runner và protected environment. Không lưu secret trong artifact, cache hoặc log; định kỳ rà soát, xoay vòng và thu hồi quyền. Nhờ đó, mỗi job chỉ có thể tác động đến tài nguyên cần thiết và sự cố ở một bước không tự động mở rộng thành quyền kiểm soát toàn bộ quy trình phát hành.
