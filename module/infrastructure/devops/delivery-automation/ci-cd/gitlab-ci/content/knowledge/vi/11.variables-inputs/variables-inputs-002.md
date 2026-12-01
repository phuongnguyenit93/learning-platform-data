# Biến cấp instance, group, project, pipeline và job

Một pipeline GitLab CI/CD thường cần các giá trị cấu hình như tên môi trường, phiên bản runtime, địa chỉ registry, cờ bật tính năng hoặc thông tin xác thực. GitLab cung cấp nhiều nơi để khai báo biến: cấp instance, group, project, pipeline và từng job. Chọn đúng phạm vi giúp tái sử dụng cấu hình, giới hạn quyền truy cập và tránh việc một giá trị bị ghi đè ngoài dự kiến.

Bài học thuộc chương **Biến và đầu vào** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào phạm vi áp dụng và thứ tự ưu tiên của biến trong pipeline.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt biến cấp instance, group, project, pipeline và job.
- Xác định project/job nào nhận được biến từ từng phạm vi.
- Giải thích thứ tự ưu tiên khi cùng tên biến được khai báo ở nhiều nơi.
- Khai báo biến mặc định ở cấp pipeline YAML và ghi đè ở cấp job.
- Giới hạn biến theo environment và protected refs.
- Chọn nơi lưu cấu hình thông thường, secrets và tham số đầu vào pipeline.

## 1. Phạm vi biến và thời điểm sử dụng

CI/CD variable là một cặp tên và giá trị được đưa vào môi trường của job để script sử dụng. Ví dụ:

```yaml
build_app:
  stage: build
  script:
    - echo "Building for $APP_ENV"
```

Nếu `APP_ENV` đã được khai báo và được cấp cho job, shell có thể đọc giá trị bằng cú pháp `$APP_ENV`. GitLab đánh giá cấu hình pipeline trước khi runner chạy job; biến có thể được lấy từ thiết lập GitLab, khai báo YAML hoặc truyền vào lúc tạo pipeline.

Hai khái niệm cần tách biệt:

- **Phạm vi (scope):** biến được cấu hình ở đâu và project/job nào có thể nhận biến đó.
- **Thứ tự ưu tiên (precedence):** nếu nhiều biến cùng tên cùng có mặt trong một job, giá trị nào được dùng.

Một biến cấp group có thể được kế thừa bởi nhiều project, nhưng biến cấp project cùng tên có độ ưu tiên cao hơn. Một biến truyền vào lúc tạo pipeline có thể ghi đè biến cấp project. Vì vậy, biết biến được khai báo ở đâu chưa đủ; cần hiểu cả thứ tự ưu tiên.

## 2. Biến cấp instance

Instance-level variables được quản trị viên GitLab cấu hình ở cấp toàn instance. Chúng có thể được cung cấp cho nhiều project trong instance theo chính sách và điều kiện áp dụng. Đây là nơi phù hợp với giá trị cấu hình dùng chung cho tổ chức, chẳng hạn URL dịch vụ nội bộ không nhạy cảm hoặc tên registry chuẩn.

Ví dụ, quản trị viên cấu hình:

| Key | Value minh họa | Mục đích |
| --- | --- | --- |
| `ORG_CONTAINER_REGISTRY` | `registry.example.internal` | Registry dùng chung |
| `ORG_BUILD_REGION` | `ap-southeast-1` | Khu vực build mặc định |

Các project có thể sử dụng biến trong job:

```yaml
inspect_environment:
  script:
    - echo "Registry: $ORG_CONTAINER_REGISTRY"
    - echo "Build region: $ORG_BUILD_REGION"
```

**Khi nên dùng:** giá trị thực sự dùng chung cho nhiều group/project và được quản trị viên kiểm soát tập trung.

**Cần lưu ý:** phạm vi rộng làm tăng số project có thể nhận biến. Không đặt một secret chỉ dành cho một ứng dụng ở cấp instance nếu không cần thiết. Quản trị viên cần xem xét quyền project, environment scope và protected setting trước khi cấp biến nhạy cảm.

## 3. Biến cấp group

Group-level variables được cấu hình tại một GitLab group và được kế thừa bởi các project thuộc group đó cùng các subgroup. Đây là phạm vi phù hợp khi nhiều repository trong cùng một đơn vị hoặc sản phẩm cần chung một giá trị.

Ví dụ group `payments` có các project `checkout-api`, `billing-worker` và subgroup `fraud`. Group có thể khai báo:

| Key | Value minh họa | Project sử dụng |
| --- | --- | --- |
| `PAYMENTS_TEST_ENDPOINT` | `https://test.payments.internal` | Các project thuộc group nếu environment scope khớp |
| `PAYMENTS_IMAGE_PREFIX` | `registry.example.internal/payments` | Các project cần đóng gói image |

Nếu group cha và subgroup cùng khai báo một key, giá trị ở subgroup gần project hơn có độ ưu tiên cao hơn giá trị ở group cha. Điều này cho phép một nhóm con tùy chỉnh cấu hình trong phạm vi của mình.

**Khi nên dùng:** nhiều project cùng một nhóm cần cấu hình chung, nhưng không cần chia sẻ với toàn instance.

**Cần lưu ý:** project thuộc group có thể nhận biến được kế thừa. Hãy kiểm tra cấu trúc group/subgroup, quyền thành viên và environment scope trước khi lưu secrets ở cấp này.

## 4. Biến cấp project

Project-level variables được cấu hình trong phần Settings của một project. Chúng chỉ áp dụng cho project đó (và job của project theo điều kiện biến). Đây là nơi phù hợp với cấu hình đặc thù như tên ứng dụng, endpoint riêng, token triển khai của project hoặc credential cho một registry riêng.

Ví dụ project `checkout-api` có thể khai báo:

| Key | Value minh họa | Mục đích |
| --- | --- | --- |
| `SERVICE_NAME` | `checkout-api` | Tên service |
| `STAGING_NAMESPACE` | `checkout-staging` | Namespace triển khai staging |
| `STAGING_DEPLOY_TOKEN` | giá trị bí mật | Credential triển khai staging |

Job sử dụng các biến:

```yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
  script:
    - ./scripts/deploy.sh "$SERVICE_NAME" "$STAGING_NAMESPACE"
```

Project variable có độ ưu tiên cao hơn group và instance variable cùng tên. Do đó, project có thể tùy chỉnh giá trị mặc định của tổ chức mà không phải sửa cấu hình ở cấp cao hơn.

**Khi nên dùng:** giá trị chỉ thuộc về một repository hoặc một ứng dụng.

**Cần lưu ý:** đặt secrets ở project thay vì group/instance khi chỉ project đó cần dùng. Đặt `Protected`, `Masked` hoặc `Hidden` phù hợp với mục đích, đồng thời giới hạn environment scope và quyền quản lý variable. Masking che giá trị trong log theo điều kiện GitLab hỗ trợ; nó không ngăn script trong job đọc biến được cấp.

## 5. Biến cấp pipeline

Pipeline variables là các biến được cung cấp khi tạo hoặc điều khiển một pipeline. Chúng thường đến từ:

- Người dùng nhập khi chạy pipeline thủ công trên giao diện GitLab.
- API tạo pipeline.
- Trigger token.
- Pipeline schedule.
- Pipeline upstream truyền biến cho downstream pipeline.
- Giá trị người dùng nhập khi chạy một manual job.

Ví dụ, người vận hành chạy pipeline và truyền `TARGET_ENV=staging`. Job có thể dùng giá trị đó:

```yaml
deploy:
  stage: deploy
  script:
    - echo "Deploy target: $TARGET_ENV"
    - ./scripts/deploy.sh "$TARGET_ENV"
```

Pipeline variable có độ ưu tiên cao hơn project, group, instance và các biến khai báo trong `.gitlab-ci.yml`. Vì vậy, người có quyền truyền biến có thể thay đổi hành vi pipeline nếu script sử dụng giá trị đó. Cần giới hạn quyền sử dụng pipeline variables bằng thiết lập phù hợp của project/group và kiểm tra quyền người dùng có thể chạy pipeline, trigger hoặc API.

Không dùng pipeline variables như một cách truyền secrets tùy tiện. Nếu một tham số chỉ cho phép một tập giá trị, hãy xác thực giá trị trước khi dùng trong script. Với pipeline được thiết kế mới, cân nhắc dùng CI/CD inputs để khai báo tham số có kiểu, mô tả và lựa chọn hợp lệ thay vì cho phép người gọi truyền tên biến tùy ý. Inputs và variables là hai cơ chế khác nhau; input được tham chiếu theo cú pháp inputs trong cấu hình, còn variable được đưa vào môi trường job.

## 6. Biến cấp job và biến mặc định trong `.gitlab-ci.yml`

Trong YAML, có thể khai báo `variables` ở cấp cao nhất để tạo giá trị mặc định cho các job. Một job có thể khai báo `variables` riêng để thay đổi giá trị dùng trong phạm vi job đó.

```yaml
variables:
  NODE_ENV: "test"
  LOG_LEVEL: "info"
  BUILD_CONFIGURATION: "Release"

unit_tests:
  stage: test
  variables:
    LOG_LEVEL: "debug"
  script:
    - echo "Environment: $NODE_ENV"
    - echo "Log level: $LOG_LEVEL"
    - npm test

package_app:
  stage: package
  variables:
    NODE_ENV: "production"
  script:
    - echo "Environment: $NODE_ENV"
    - npm run package
```

Trong ví dụ:

- `NODE_ENV`, `LOG_LEVEL` và `BUILD_CONFIGURATION` ở cấp cao nhất là giá trị mặc định cho job.
- `unit_tests` ghi đè `LOG_LEVEL` thành `debug` chỉ trong job đó.
- `package_app` ghi đè `NODE_ENV` thành `production` chỉ trong job đóng gói.
- Các job khác tiếp tục dùng giá trị mặc định nếu không có biến cùng tên ở phạm vi ưu tiên cao hơn.

Biến khai báo trong job chỉ áp dụng cho job đó. Nó không tự động được chia sẻ sang job khác. Nếu cần truyền giá trị được tạo khi pipeline đang chạy, dùng artifact dạng dotenv report hoặc một cơ chế truyền dữ liệu phù hợp; không giả định biến shell của job này sẽ xuất hiện trong job tiếp theo.

### Không kế thừa biến YAML mặc định

Một job có thể tắt việc kế thừa các biến mặc định được khai báo ở cấp cao nhất của `.gitlab-ci.yml`:

```yaml
variables:
  GLOBAL_LOG_LEVEL: "info"
  GLOBAL_REGION: "ap-southeast-1"

deploy_isolated:
  inherit:
    variables: false
  variables:
    DEPLOY_REGION: "ap-southeast-1"
  script:
    - ./scripts/deploy.sh
```

`inherit:variables: false` ngăn job nhận các biến mặc định khai báo ở cấp cao nhất trong YAML. Nó không phải cơ chế tắt mọi biến: predefined variables và các biến được cấp từ Settings hoặc pipeline vẫn có thể được đưa vào job theo quyền và điều kiện của chúng. Hãy dùng tùy chọn này khi muốn job chỉ kế thừa một tập biến YAML được chọn hoặc không cần các giá trị mặc định toàn cục.

## 7. Thứ tự ưu tiên khi trùng tên biến

Nếu cùng một tên biến xuất hiện ở nhiều nơi, GitLab chọn giá trị theo thứ tự ưu tiên. Bảng dưới đây tóm tắt thứ tự phổ biến từ cao xuống thấp trong cấu hình GitLab CI/CD hiện hành; các policy variables được quản trị ở cấp cao hơn các nguồn thông thường.

| Thứ tự | Nguồn biến | Ví dụ |
| ---: | --- | --- |
| 1 | Pipeline execution policy variables | Biến do pipeline execution policy áp dụng |
| 2 | Scan execution policy variables | Biến do scan execution policy áp dụng |
| 3 | Pipeline variables | Biến truyền qua UI, API, trigger, schedule, downstream hoặc manual job |
| 4 | Project variables | Settings của project |
| 5 | Group variables | Settings của group; subgroup gần project hơn được ưu tiên hơn group cha |
| 6 | Instance variables | Settings cấp instance |
| 7 | Dotenv report variables | Biến được xuất từ artifact report dạng dotenv |
| 8 | Job-level YAML variables | `variables` trong định nghĩa job |
| 9 | Top-level YAML variables | `variables` ở cấp cao nhất của `.gitlab-ci.yml` |
| 10 | Deployment variables | Biến do GitLab cung cấp cho deployment job/environment |
| 11 | Predefined variables | Ví dụ `CI_COMMIT_SHA`, `CI_PIPELINE_ID`, `CI_JOB_ID` |

Một số ví dụ giúp hiểu thứ tự:

**Ví dụ 1: project ghi đè group và instance.** Nếu `DEPLOY_REGION` có giá trị `global` ở instance, `asia` ở group và `singapore` ở project, job nhận `singapore` nếu không có nguồn ưu tiên cao hơn ghi đè.

**Ví dụ 2: pipeline variable ghi đè project.** Nếu project khai báo `TARGET_ENV=staging` nhưng người chạy pipeline truyền `TARGET_ENV=review`, job nhận `review`. Điều này có thể hữu ích cho tham số hợp lệ nhưng nguy hiểm nếu script tin tưởng giá trị mà không xác thực.

**Ví dụ 3: job YAML không ghi đè project variable.** Nếu project Settings có `LOG_LEVEL=warn` còn job YAML khai báo `LOG_LEVEL=debug`, giá trị project có độ ưu tiên cao hơn. Job-level YAML chỉ ghi đè top-level YAML khi không có nguồn ưu tiên cao hơn cùng tên.

Thứ tự này nói về việc chọn giá trị khi các nguồn cùng cung cấp một key. Nó không có nghĩa mọi nguồn biến đều luôn có mặt trong mọi job. Điều kiện protected, environment scope, quyền truy cập, pipeline source và cấu hình kế thừa vẫn quyết định biến có được cấp hay không.

## 8. Environment scope và protected variables

Một variable có thể được giới hạn theo environment scope. Ví dụ, cùng key `DEPLOY_TOKEN` có thể có giá trị khác nhau cho `staging` và `production`:

| Key | Environment scope | Value |
| --- | --- | --- |
| `DEPLOY_TOKEN` | `staging` | Token staging |
| `DEPLOY_TOKEN` | `production` | Token production |

Job cần khai báo environment tương ứng để GitLab áp dụng biến có scope khớp:

```yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
  script:
    - ./scripts/deploy.sh "$DEPLOY_TOKEN"

deploy_production:
  stage: deploy
  environment:
    name: production
  script:
    - ./scripts/deploy.sh "$DEPLOY_TOKEN"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

Khai báo environment scope không tự tạo quyền phê duyệt hoặc bảo vệ runner. Với production, hãy kết hợp protected variables, protected branch/tag, protected environment và deployment approval theo chính sách của tổ chức. Tránh để job kiểm thử không tin cậy khai báo environment `production` nhằm lấy credential production.

## 9. Chọn nơi khai báo biến

| Nhu cầu | Phạm vi phù hợp | Lý do |
| --- | --- | --- |
| Giá trị chuẩn dùng chung toàn GitLab instance | Instance | Quản trị tập trung, phạm vi rộng |
| Cấu hình dùng chung cho các project cùng đơn vị | Group | Kế thừa cho project và subgroup |
| Endpoint hoặc token riêng cho một ứng dụng | Project | Giới hạn trong một project |
| Tham số thay đổi theo lần chạy pipeline | Pipeline | Người gọi cung cấp giá trị lúc tạo pipeline |
| Giá trị mặc định cho mọi job trong repository | Top-level YAML | Đặt gần cấu hình pipeline, dễ xem cùng `.gitlab-ci.yml` |
| Giá trị chỉ dùng trong một job | Job-level YAML | Giới hạn phạm vi và tránh ảnh hưởng job khác |
| Credential khác nhau theo môi trường | Variable có environment scope | Cấp đúng giá trị cho staging/production |

Một nguyên tắc hữu ích là đặt biến ở phạm vi nhỏ nhất đáp ứng nhu cầu sử dụng. Giá trị dùng chung nên ở group hoặc instance; cấu hình riêng của ứng dụng nên ở project; giá trị mặc định cho job nên ở YAML; tham số theo lần chạy nên dùng pipeline variables hoặc CI/CD inputs phù hợp.

## 10. Thực hành: theo dõi một biến qua nhiều phạm vi

Giả sử một project có các cấu hình sau:

| Nơi khai báo | Key | Value |
| --- | --- | --- |
| Instance | `APP_ENV` | `shared` |
| Group | `APP_ENV` | `team` |
| Project | `APP_ENV` | `project` |
| Top-level `.gitlab-ci.yml` | `APP_ENV` | `yaml-default` |
| Job `unit_tests` | `APP_ENV` | `test` |
| Pipeline run | `APP_ENV` | `review` |

Job:

```yaml
variables:
  APP_ENV: "yaml-default"

unit_tests:
  stage: test
  variables:
    APP_ENV: "test"
  script:
    - echo "$APP_ENV"
```

Nếu pipeline run truyền `APP_ENV=review`, job in `review` vì pipeline variables có ưu tiên cao hơn project, group, instance và YAML. Nếu không truyền biến từ pipeline, job nhận `project` vì project variable đứng trên group, instance và YAML. Nếu xóa project variable, group variable được dùng; nếu không có group variable, instance variable được dùng. Chỉ khi không có nguồn Settings hoặc nguồn ưu tiên cao hơn, job mới dùng giá trị `test` từ YAML job.

Để thực hành, hãy thử bỏ từng nguồn theo thứ tự và quan sát log job. Không dùng giá trị nhạy cảm trong ví dụ; log chỉ nên in biến kiểm thử không bí mật.

## 11. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể có | Cách kiểm tra |
| --- | --- | --- |
| Job nhận giá trị khác YAML | Project/group/instance hoặc pipeline variable cùng tên có ưu tiên cao hơn | Kiểm tra key trùng trong Settings và nguồn tạo pipeline |
| Project không nhận biến group | Project không thuộc group, environment scope không khớp hoặc biến bị giới hạn bởi protected setting | Kiểm tra group membership, scope và protected refs |
| Biến group bị ghi đè ngoài dự kiến | Project hoặc subgroup gần project hơn khai báo cùng key | Rà soát các cấp kế thừa và đổi tên biến nếu hai ý nghĩa khác nhau |
| Job không thấy biến top-level YAML | Job đặt `inherit:variables: false` hoặc biến không được khai báo trong cấu hình được áp dụng | Kiểm tra `inherit` và cấu hình job |
| Manual pipeline làm thay đổi hành vi job | Người chạy truyền pipeline variable cùng tên với biến Settings | Giới hạn quyền pipeline variables và xác thực tham số |
| Production credential xuất hiện trong job test | Secret được khai báo ở phạm vi quá rộng hoặc environment/protected scope không phù hợp | Thu hẹp scope, bảo vệ ref và tách runner/job phát hành |
| Biến không được mở rộng như mong đợi | Giá trị chứa tham chiếu biến khác hoặc cơ chế expansion không được bật/hỗ trợ ở nguồn đó | Kiểm tra cách expansion của loại variable và dùng shell expansion khi phù hợp |

Đừng dùng cùng một key cho hai ý nghĩa khác nhau nếu không cần ghi đè. Các tên như `APP_ENV`, `DEPLOY_TARGET` hoặc `REGISTRY_HOST` nên có ý nghĩa nhất quán. Nếu một job cần giá trị riêng, có thể dùng key riêng hoặc ghi đè có chủ đích và ghi rõ lý do.

## Checklist hoàn thành

- [ ] Phân biệt được instance, group, project, pipeline và job variables.
- [ ] Biết group variable được kế thừa xuống subgroup/project và subgroup gần project hơn được ưu tiên.
- [ ] Giải thích được project và pipeline variables có thể ghi đè giá trị ở phạm vi thấp hơn.
- [ ] Biết top-level YAML variables là giá trị mặc định và job-level YAML có thể ghi đè chúng.
- [ ] Hiểu `inherit:variables: false` chỉ kiểm soát việc kế thừa biến mặc định YAML.
- [ ] Biết chọn environment scope và protected setting cho biến theo môi trường.
- [ ] Phân biệt CI/CD variables với CI/CD inputs.
- [ ] Xác định được nguồn gây ghi đè khi job nhận giá trị không như dự kiến.

Khi hiểu phạm vi và thứ tự ưu tiên của biến, bạn có thể tổ chức cấu hình pipeline theo đúng đơn vị sử dụng, giảm ghi đè ngoài ý muốn và giới hạn secrets trong các job thực sự cần chúng.
