# Chạy pipeline thủ công với đầu vào được kiểm soát

## Mục tiêu

Sau bài này, bạn có thể khởi chạy pipeline từ giao diện GitLab với các tham số được giới hạn rõ ràng, chẳng hạn môi trường triển khai và phiên bản phát hành. Bạn sẽ biết cách khai báo CI/CD inputs, chọn ref phù hợp, kiểm tra đầu vào ở thời điểm chạy job và kết hợp với protected branch, protected environment cùng quyền người dùng.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Pipeline thủ công hữu ích khi cần chạy một tác vụ theo yêu cầu, kiểm tra một phiên bản cụ thể hoặc triển khai staging/production sau khi có người quyết định. Đầu vào cần có phạm vi rõ ràng để người chạy không vô tình chọn ref, môi trường hoặc thao tác ngoài chính sách.

## Chạy pipeline thủ công khác với chạy một manual job

GitLab có hai khái niệm dễ nhầm:

- **Run pipeline:** người dùng mở giao diện CI/CD, chọn branch hoặc tag, nhập các tham số rồi bấm chạy. Pipeline được tạo với nguồn `CI_PIPELINE_SOURCE=web`.
- **Manual job:** pipeline đã được tạo, nhưng một job có `when: manual` chờ người dùng bấm nút Play để tiếp tục.

Run pipeline quyết định pipeline mới nào được tạo và nhận đầu vào nào. Manual job là một bước chờ phê duyệt hoặc thao tác trong một pipeline đã tồn tại. Có thể kết hợp cả hai, ví dụ người dùng chạy pipeline thủ công với môi trường `production`, sau đó job deploy production tiếp tục chờ người có quyền bấm Play.

## Chọn ref trước khi chạy

Trong trang **Build > Pipelines > New pipeline** hoặc mục tương đương của phiên bản GitLab đang dùng, người chạy chọn branch hoặc tag. Ref đó xác định revision mà pipeline sẽ kiểm tra và sử dụng.

Trước khi bấm Run pipeline, hãy xác nhận:

- Branch hoặc tag có tồn tại và trỏ tới commit mong muốn.
- Commit đã qua review và các kiểm tra bắt buộc phù hợp với quy trình phát hành.
- Với production, ref được bảo vệ theo chính sách repository.
- Người chạy có quyền tạo pipeline và quyền deploy vào môi trường đích.
- Các CI/CD inputs được chọn đúng mục đích.

Không cho phép một tham số tự do quyết định branch hoặc commit tùy ý trong script. Ref được chọn ở giao diện pipeline là một phần của ngữ cảnh thực thi; quyền truy cập branch/tag và protected ref cần được quản lý trong GitLab.

## Dùng CI/CD inputs để giới hạn giá trị

CI/CD inputs cho phép khai báo kiểu dữ liệu, giá trị mặc định, danh sách lựa chọn hoặc biểu thức chính quy. Khi người dùng tạo pipeline, GitLab có thể hiển thị các input này trong biểu mẫu và kiểm tra giá trị trước khi tạo pipeline.

Ví dụ phần đầu của `.gitlab-ci.yml` khai báo hai input:

```yaml
spec:
  inputs:
    target_environment:
      description: "Môi trường cần triển khai"
      type: string
      options:
        - staging
        - production
      default: staging
    release_version:
      description: "Phiên bản phát hành theo dạng vMAJOR.MINOR.PATCH"
      type: string
      regex: '^v[0-9]+\.[0-9]+\.[0-9]+$'
---

variables:
  DEPLOY_ENV: "$[[ inputs.target_environment ]]"
  RELEASE_VERSION: "$[[ inputs.release_version ]]"
```

Trong ví dụ:

- `target_environment` chỉ nhận `staging` hoặc `production`; mặc định là `staging`.
- `release_version` phải theo dạng như `v2.4.1`.
- Dấu `---` phân tách phần khai báo inputs với cấu hình pipeline.
- Cấu hình đưa input vào biến có tên rõ ràng để các job sử dụng.

Input `release_version` không có default nên người chạy phải cung cấp giá trị. Nếu muốn cho phép một giá trị mặc định, hãy khai báo rõ và bảo đảm nó phù hợp chính sách phát hành.

CI/CD inputs cần phiên bản GitLab hỗ trợ pipeline inputs. Cú pháp và khả năng hiển thị trong giao diện có thể phụ thuộc phiên bản instance; hãy xác nhận bằng CI Lint và biểu mẫu New pipeline của chính project.

## Chọn kiểu và ràng buộc input phù hợp

Chọn loại input theo dữ liệu thực tế:

| Kiểu hoặc ràng buộc | Khi sử dụng | Ví dụ |
| --- | --- | --- |
| `string` | Tên môi trường, phiên bản, tên component. | `staging`, `v2.4.1` |
| `number` | Số lần thử, số worker hoặc giới hạn số lượng. | `3`, `8` |
| `boolean` | Bật/tắt một hành vi đã được định nghĩa. | `true`, `false` |
| `array` | Danh sách thành phần hoặc lựa chọn có cấu trúc. | `['api', 'web']` |
| `options` | Một tập giá trị được phép. | `staging`, `production` |
| `regex` | Chuỗi theo một định dạng xác định. | `^v[0-9]+\.[0-9]+\.[0-9]+$` |

Ưu tiên `options` cho tập lựa chọn hữu hạn và `regex` cho định dạng có thể biểu diễn bằng pattern. Không dùng regex quá rộng như `.*` nếu mục tiêu là giới hạn đầu vào.

Không dùng CI/CD inputs để truyền password, access token, private key hoặc dữ liệu bí mật. Inputs có thể xuất hiện trong cấu hình đã mở rộng, chi tiết pipeline hoặc log do job ghi ra. Secrets cần được lưu trong CI/CD variables được bảo vệ hoặc secret manager phù hợp.

## Xác thực lại trước khi thực hiện thao tác

GitLab kiểm tra input theo khai báo, nhưng job vẫn nên xác thực điều kiện nghiệp vụ trước khi deploy. Ví dụ:

```yaml
validate_manual_request:
  stage: validate
  image: alpine:3.21
  script:
    - |
      set -eu
      case "$DEPLOY_ENV" in
        staging|production) ;;
        *) echo "Unsupported deployment environment" >&2; exit 1 ;;
      esac
      printf '%s' "$RELEASE_VERSION" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$'
      if [ "$DEPLOY_ENV" = "production" ] && [ "$CI_COMMIT_REF_PROTECTED" != "true" ]; then
        echo "Production deployment requires a protected ref" >&2
        exit 1
      fi
      echo "Manual request validation passed"
```

Job này kiểm tra lại allowlist, định dạng phiên bản và yêu cầu protected ref đối với production. Không in secrets hoặc toàn bộ môi trường vào log.

Validation và authorization là hai việc khác nhau. `DEPLOY_ENV=production` có thể là giá trị hợp lệ, nhưng người chạy vẫn cần quyền deploy production. Protected environments và quyền người dùng của GitLab là lớp kiểm soát quyền; script không thể tự cấp quyền bằng một biến đầu vào.

## Ví dụ pipeline chỉ khởi chạy từ giao diện

Ví dụ hoàn chỉnh dưới đây chỉ cho phép tạo pipeline từ thao tác Run pipeline trong giao diện. Staging được deploy sau khi validation thành công; production có thêm một manual job chờ người có quyền kích hoạt.

```yaml
spec:
  inputs:
    target_environment:
      description: "Môi trường cần triển khai"
      type: string
      options:
        - staging
        - production
      default: staging
    release_version:
      description: "Phiên bản theo dạng vMAJOR.MINOR.PATCH"
      type: string
      regex: '^v[0-9]+\.[0-9]+\.[0-9]+$'
---

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - when: never

variables:
  DEPLOY_ENV: "$[[ inputs.target_environment ]]"
  RELEASE_VERSION: "$[[ inputs.release_version ]]"

stages:
  - validate
  - deploy

validate_manual_request:
  stage: validate
  image: alpine:3.21
  script:
    - |
      set -eu
      case "$DEPLOY_ENV" in
        staging|production) ;;
        *) echo "Unsupported environment" >&2; exit 1 ;;
      esac
      printf '%s' "$RELEASE_VERSION" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$'
      if [ "$DEPLOY_ENV" = "production" ] && [ "$CI_COMMIT_REF_PROTECTED" != "true" ]; then
        echo "Production requires a protected ref" >&2
        exit 1
      fi

deploy_staging:
  stage: deploy
  image: alpine:3.21
  needs:
    - validate_manual_request
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web" && $DEPLOY_ENV == "staging"'
    - when: never
  environment:
    name: staging
  resource_group: staging
  script:
    - ./ci/deploy.sh staging "$RELEASE_VERSION"

deploy_production:
  stage: deploy
  image: alpine:3.21
  needs:
    - validate_manual_request
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web" && $DEPLOY_ENV == "production" && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  environment:
    name: production
  resource_group: production
  script:
    - ./ci/deploy.sh production "$RELEASE_VERSION"
```

Trong cấu hình này:

- `workflow:rules` chỉ tạo pipeline khi nguồn là `web`, tức người dùng khởi chạy từ giao diện.
- Người chạy chọn môi trường và phiên bản trong biểu mẫu inputs.
- `validate_manual_request` kiểm tra đầu vào và từ chối production trên ref không được bảo vệ.
- `deploy_staging` chỉ xuất hiện khi chọn staging.
- `deploy_production` chỉ xuất hiện khi chọn production trên protected ref; job là manual và blocking vì `allow_failure: false`.
- `resource_group` tuần tự hóa các lần deploy cùng môi trường.

Protected environment `production` cần được cấu hình trong project để giới hạn người được phép deploy. Nếu project dùng approval rules hoặc deployment approvals, hãy bật theo chính sách tổ chức. Manual job không tự thay thế việc cấu hình quyền.

Ví dụ giả định image deploy có sẵn script `./ci/deploy.sh` và các công cụ cần thiết. Trong project thực tế, dùng image deploy đã kiểm tra và ghim phiên bản/digest; cấp credential qua protected variables hoặc secret manager với environment scope phù hợp.

## Manual pipeline không phải là manual job

Ba trường hợp sau có hành vi khác nhau:

| Trường hợp | Cách khởi chạy | Nguồn hoặc trạng thái |
| --- | --- | --- |
| Run pipeline từ giao diện | Người dùng chọn ref và inputs rồi bấm Run pipeline. | Pipeline source thường là `web`. |
| Pipeline do API tạo | Hệ thống gọi Pipelines API. | Pipeline source là `api`. |
| Manual job trong pipeline | Người dùng bấm Play trên job đã được tạo. | Job có `when: manual`; không tạo pipeline mới. |

Nếu `workflow:rules` chỉ cho `web`, pipeline từ API hoặc schedule sẽ không được tạo. Nếu project cần các nguồn đó, hãy thêm rule riêng và xác định input nào được phép sử dụng trong từng nguồn.

Manual job có thể là optional hoặc blocking tùy vị trí khai báo và `allow_failure`. Khi manual job nằm trong `rules`, hãy đặt rõ `allow_failure` để tránh hiểu nhầm trạng thái pipeline. Với production approval, thường cần `allow_failure: false` để pipeline chờ quyết định.

## Pipeline variables trong các phiên bản chưa hỗ trợ inputs

Nếu GitLab instance chưa hỗ trợ pipeline inputs, project có thể dùng pipeline variables làm tham số khi chạy pipeline thủ công. Tuy nhiên, variables thường ít ràng buộc kiểu và giá trị hơn; người chạy có thể nhập chuỗi tùy ý.

Nếu buộc phải dùng variables:

- Kiểm tra allowlist và định dạng trong job trước khi sử dụng.
- Giới hạn vai trò tối thiểu được phép truyền pipeline variables trong project settings nếu phiên bản hỗ trợ.
- Không cho phép biến đầu vào ghi đè các giá trị điều khiển quan trọng như tên script, executable hoặc quyền deploy.
- Không truyền secrets qua form biến đầu vào; dùng CI/CD variables được bảo vệ hoặc secret manager.
- Ghi rõ biến nào là tham số công khai và biến nào là cấu hình do administrator quản lý.

Pipeline variables có quy tắc precedence riêng và có thể ghi đè giá trị ở các phạm vi khác nhau. Khi một giá trị có kết quả bất ngờ, kiểm tra nguồn của biến và thứ tự precedence thay vì giả định biến khai báo trong YAML luôn thắng.

## Kiểm soát secrets và quyền deploy

Không đặt các giá trị sau trong inputs hoặc tham số do người dùng tự nhập:

- Password database hoặc registry.
- Personal access token, project access token hoặc trigger token.
- Private SSH key, signing key hoặc cloud secret.
- Credential production hay thông tin kết nối nội bộ.

Đặt secrets trong CI/CD variables hoặc secret manager. Với GitLab variables, cân nhắc thuộc tính protected, masked/hidden và environment scope theo nhu cầu. Protected variables chỉ được cấp trong ngữ cảnh ref được bảo vệ; environment scope giới hạn job theo môi trường được cấu hình.

Để deploy production, kiểm tra đồng thời:

1. Ref được bảo vệ và commit đã qua required checks.
2. Người chạy pipeline có quyền cần thiết.
3. Protected environment giới hạn đúng người được deploy.
4. Deployment approval đã hoàn tất nếu project yêu cầu.
5. Job chỉ nhận secrets production trong đúng environment.
6. Script deploy kiểm tra phiên bản và artifact trước khi thay đổi hệ thống.

Không dùng một input như `SKIP_APPROVAL=true` hoặc `FORCE_DEPLOY=true` để bỏ qua chính sách GitLab. Quyền phê duyệt phải nằm ở cơ chế authorization, không nằm trong dữ liệu do người gọi cung cấp.

## Ghi nhận và truy vết lần chạy thủ công

Để điều tra hoặc kiểm toán, hãy ghi lại metadata không nhạy cảm:

- Pipeline ID và URL pipeline.
- Commit SHA, branch hoặc tag được chọn.
- Người khởi chạy pipeline.
- Input môi trường và phiên bản đã chọn.
- Job deploy, environment và kết quả.
- Artifact version hoặc checksum được triển khai.

Ví dụ log an toàn:

```sh
echo "Pipeline: $CI_PIPELINE_ID"
echo "Commit: $CI_COMMIT_SHA"
echo "Environment: $DEPLOY_ENV"
echo "Release version: $RELEASE_VERSION"
```

Không in token, password, private key hoặc output chứa secret. Nếu cần ghi nhận input, chỉ ghi các trường đã được phân loại là không nhạy cảm.

## Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Không thấy input trong form Run pipeline | Instance chưa hỗ trợ pipeline inputs, khai báo `spec:inputs` sai hoặc file cấu hình không hợp lệ. | Kiểm tra phiên bản, CI Lint, dấu `---` và vị trí phần `spec`. |
| Pipeline không được tạo từ giao diện | `workflow:rules` không cho phép nguồn `web`. | Kiểm tra rule và pipeline creation error. |
| Pipeline được tạo nhưng không có job deploy | Job `rules` không khớp input hoặc ref; môi trường không hợp lệ. | Kiểm tra giá trị đã resolve, `CI_PIPELINE_SOURCE` và protected ref. |
| Production job bị bỏ qua | Chọn production trên ref không được bảo vệ hoặc rule không khớp. | Chạy từ protected ref được phép và kiểm tra validation job. |
| Production job chờ Play | Đây là manual blocking job theo thiết kế. | Người có quyền deploy cần kiểm tra rồi kích hoạt job. |
| Job bị từ chối dù input hợp lệ | Người chạy không có quyền deploy hoặc protected environment yêu cầu approval. | Kiểm tra environment permissions và approval settings. |
| Giá trị biến khác với giá trị nhập | Pipeline variable có thể ghi đè biến theo precedence. | Kiểm tra nguồn biến, cấu hình project/group và input mapping. |
| Script xử lý sai giá trị có khoảng trắng | Biến chưa được quote hoặc bị ghép thành command string. | Quote từng đối số, dùng allowlist và tránh `eval`/`sh -c`. |

Khi điều tra, đối chiếu pipeline source, ref, input đã chọn, biến sau khi resolve, protected-ref status và quyền environment. Không yêu cầu người dùng gửi lại secrets hoặc dán giá trị nhạy cảm vào log.

## Bài thực hành

1. Khai báo input `target_environment` với `options` gồm staging và production, mặc định staging.
2. Khai báo input `release_version` với regex cho dạng `vMAJOR.MINOR.PATCH`.
3. Tạo pipeline chỉ chạy khi `CI_PIPELINE_SOURCE` là `web`.
4. Thêm job validation kiểm tra môi trường, phiên bản và protected ref.
5. Thêm staging job chạy tự động và production job dạng manual blocking.
6. Cấu hình protected environment production và giới hạn người được phép deploy.
7. Chạy pipeline từ branch không được bảo vệ với input production; xác nhận validation từ chối.
8. Chạy từ protected ref với input staging; xác nhận staging job được tạo.
9. Chạy từ protected ref với input production; xác nhận production job chờ người có quyền bấm Play.
10. Nếu instance chưa hỗ trợ inputs, thử phương án pipeline variables có allowlist và giới hạn vai trò, đồng thời ghi nhận hạn chế.

Khi hoàn thành, bạn có thể khởi chạy pipeline thủ công với các tham số có kiểu và giới hạn rõ ràng, xác thực chúng trước khi hành động và để GitLab kiểm soát quyền truy cập vào môi trường. Inputs giúp giảm lỗi nhập liệu; protected refs, protected environments và approvals mới quyết định ai được phép phát hành.
