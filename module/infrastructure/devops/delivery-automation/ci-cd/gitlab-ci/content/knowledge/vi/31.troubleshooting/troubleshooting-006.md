# Biến bị thiếu do phạm vi, nguồn pipeline hoặc nhánh không được bảo vệ

Trong GitLab CI/CD, một biến có thể xuất hiện trong pipeline này nhưng lại không có trong pipeline khác, hoặc chỉ có ở một số job. Tình huống thường gặp là job triển khai đọc được `DEPLOY_TOKEN` khi chạy trên nhánh chính nhưng không đọc được khi chạy trong merge request; một job có biến cấu hình còn job kế tiếp thì không; hoặc biến chỉ dành cho môi trường production bị thiếu trong job chạy ở staging.

Để xử lý đúng, cần xác định ba điều: biến được khai báo ở đâu, pipeline được tạo từ sự kiện nào và job đang chạy trên ref hoặc environment nào. GitLab chỉ đưa một biến vào job khi nguồn khai báo, phạm vi áp dụng và điều kiện bảo vệ đều phù hợp.

## Phân biệt biến không tồn tại và biến có giá trị rỗng

Trong script, hai trường hợp này có thể tạo ra cùng một biểu hiện: lệnh sử dụng biến nhận chuỗi rỗng. Tuy nhiên nguyên nhân khác nhau:

- **Không tồn tại:** biến không được cung cấp cho job, thường do sai scope, protected ref, pipeline source hoặc cơ chế truyền biến.
- **Có tồn tại nhưng rỗng:** biến đã được khai báo nhưng giá trị lưu trong GitLab hoặc giá trị được truyền vào là chuỗi rỗng.
- **Có giá trị nhưng dùng sai cách:** biến kiểu `File` chứa đường dẫn đến file tạm, không phải nội dung file; hoặc script tham chiếu sai tên biến.

Có thể kiểm tra trạng thái mà không in giá trị bí mật:

```sh
if [ "${DEPLOY_TOKEN+x}" != "x" ]; then
  echo "DEPLOY_TOKEN chưa được cung cấp cho job"
elif [ -z "$DEPLOY_TOKEN" ]; then
  echo "DEPLOY_TOKEN đã được cung cấp nhưng có giá trị rỗng"
else
  echo "DEPLOY_TOKEN đã có giá trị"
fi
```

Không dùng `echo "$DEPLOY_TOKEN"`, `env`, `printenv` hoặc bật trace shell để chẩn đoán secret. Những cách đó có thể đưa thông tin nhạy cảm vào log của job.

## Những phạm vi quyết định biến có mặt trong job

GitLab có nhiều nguồn khai báo biến. Mỗi nguồn có phạm vi và cách truyền riêng.

| Nguồn biến | Phạm vi áp dụng | Điều cần kiểm tra |
| --- | --- | --- |
| Instance, group hoặc project CI/CD variables | Các project hoặc pipeline nằm trong phạm vi cấu hình tương ứng | Biến có được tạo ở đúng cấp không; group variable có áp dụng cho project con không |
| Biến YAML cấp pipeline | Các job kế thừa biến mặc định của cấu hình pipeline | Có bị giới hạn bởi `inherit:variables` hoặc cấu hình `include` không |
| Biến YAML cấp job | Chỉ job khai báo biến đó | Job đang chạy có khai báo biến không; tên có bị viết khác chữ hoa/thường không |
| `rules:variables` | Job khi rule tương ứng khớp | Rule nào đã khớp và có đặt biến trong nhánh rule đó không |
| Biến có environment scope | Job có environment khớp với scope | `environment:name` có đúng tên hoặc mẫu scope không |
| Biến từ dotenv report | Job nhận artifact dotenv từ job tạo ra nó | Artifact có được truyền qua `needs` hoặc `dependencies` không |
| Predefined variables | Theo loại pipeline, ref và ngữ cảnh GitLab | Biến đó có tồn tại trong loại pipeline hiện tại không |

Các biến trùng tên có thể ghi đè nhau theo thứ tự ưu tiên của GitLab. Khi một tên biến được khai báo ở nhiều cấp, hãy kiểm tra nguồn nào đang thắng theo tài liệu của phiên bản GitLab đang dùng. Cách dễ bảo trì nhất là tránh dùng cùng một tên cho các giá trị có mục đích khác nhau.

### Biến ở cấp pipeline và cấp job

Biến cấp pipeline phù hợp với cấu hình dùng chung:

```yaml
variables:
  APP_MODE: test
  IMAGE_NAME: registry.example.com/team/app

unit_test:
  stage: test
  script:
    - ./run-tests.sh "$APP_MODE"

build_image:
  stage: build
  variables:
    APP_MODE: build
  script:
    - ./build.sh "$APP_MODE" "$IMAGE_NAME"
```

Trong ví dụ này, `unit_test` dùng `APP_MODE=test`; `build_image` có giá trị cấp job là `APP_MODE=build`. Biến cấp job không tự động trở thành biến của mọi job khác. Nếu cần truyền dữ liệu được tạo trong lúc chạy, hãy dùng artifact dotenv hoặc một cơ chế truyền biến phù hợp.

Một job có thể chủ động ngừng kế thừa các biến YAML mặc định:

```yaml
deploy_isolated:
  inherit:
    variables: false
  variables:
    DEPLOY_REGION: ap-southeast-1
  script:
    - ./deploy.sh "$DEPLOY_REGION"
```

`inherit:variables: false` kiểm soát việc kế thừa các biến mặc định trong YAML. Khi gặp job có cấu hình này, hãy kiểm tra xem biến mà job cần có đang chỉ được khai báo ở cấp pipeline hay không. Các biến được cấu hình riêng trong project, group hoặc instance vẫn chịu quy tắc phạm vi và ưu tiên riêng của chúng.

### Biến chỉ được đặt khi một rule khớp

`rules:variables` chỉ đặt biến cho job khi rule tương ứng được chọn:

```yaml
deploy:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      variables:
        TARGET_ENV: production
    - if: '$CI_COMMIT_BRANCH'
      variables:
        TARGET_ENV: staging
    - when: never
  script:
    - ./deploy.sh "$TARGET_ENV"
```

Nếu pipeline chạy từ tag hoặc merge request, hai điều kiện trên có thể không khớp theo cách mong đợi. Khi đó job có thể không được tạo, hoặc biến `TARGET_ENV` không được đặt bởi rule dự kiến. Hãy xem cả kết quả chọn job lẫn giá trị biến trong cấu hình đã hợp nhất.

## Kiểm tra nguồn tạo pipeline

`CI_PIPELINE_SOURCE` cho biết pipeline được tạo từ đâu. Các nguồn phổ biến gồm `push`, `merge_request_event`, `schedule`, `web`, `api`, `trigger`, `parent_pipeline` và `pipeline`. Cùng một commit có thể được chạy trong các loại pipeline khác nhau, vì vậy không nên giả định mọi predefined variable đều tồn tại ở mọi nơi.

| Ngữ cảnh | Biến nên kiểm tra | Lưu ý |
| --- | --- | --- |
| Pipeline nhánh được tạo bởi push | `CI_COMMIT_BRANCH`, `CI_COMMIT_REF_NAME` | `CI_COMMIT_BRANCH` có trong pipeline nhánh; nó không có trong pipeline tag hoặc merge request |
| Pipeline tag | `CI_COMMIT_TAG`, `CI_COMMIT_REF_NAME` | Không dùng `CI_COMMIT_BRANCH` để xác định tag |
| Merge request pipeline | `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME`, `CI_MERGE_REQUEST_TARGET_BRANCH_NAME`, `CI_PIPELINE_SOURCE` | Dùng biến dành cho merge request thay vì giả định `CI_COMMIT_BRANCH` có mặt |
| Scheduled pipeline | `CI_PIPELINE_SOURCE`, `CI_COMMIT_BRANCH` hoặc `CI_COMMIT_TAG` tùy ref được chọn | Kiểm tra ref mà schedule đã cấu hình |
| Child pipeline | `CI_PIPELINE_SOURCE=parent_pipeline` | Điều kiện chỉ chấp nhận `push` sẽ không khớp trong child pipeline |
| Multi-project downstream pipeline | `CI_PIPELINE_SOURCE=pipeline` | Biến cần thiết phải được truyền qua cấu hình trigger hoặc được khai báo ở project đích |

Ví dụ, một job chỉ hỗ trợ pipeline nhánh và merge request có thể khai báo điều kiện rõ ràng:

```yaml
inspect_ref:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - |
      case "$CI_PIPELINE_SOURCE" in
        merge_request_event)
          echo "Merge request source: ${CI_MERGE_REQUEST_SOURCE_BRANCH_NAME:-unknown}"
          echo "Merge request target: ${CI_MERGE_REQUEST_TARGET_BRANCH_NAME:-unknown}"
          ;;
        push)
          echo "Branch: ${CI_COMMIT_BRANCH:-unknown}"
          ;;
      esac
```

Nếu một job được mong đợi chạy trong child pipeline, cần bổ sung rule cho `parent_pipeline` và xác định rõ biến mà child cần nhận. Không nên đổi mọi điều kiện thành rule rộng chỉ để job chạy được, vì điều đó có thể khiến job triển khai chạy ở pipeline không phù hợp.

## Protected variables và protected branches

Một CI/CD variable được đánh dấu **Protected** chỉ được cung cấp trong những pipeline đủ điều kiện chạy trên protected branch hoặc protected tag. Đây thường là nơi lưu token triển khai production, khóa ký hoặc thông tin truy cập hệ thống phát hành.

Nếu job chạy trên nhánh feature chưa được bảo vệ, biến protected sẽ không xuất hiện. Điều này có thể khiến script báo thiếu token dù biến vẫn tồn tại trong Settings của project hoặc group.

Khi kiểm tra, hãy xác nhận:

1. Biến được đánh dấu Protected ở đúng cấp project hoặc group.
2. Ref mà pipeline đang chạy đã được cấu hình là protected branch hoặc protected tag.
3. Pipeline thực sự dùng ref dự kiến; pipeline tag và pipeline nhánh có quy tắc bảo vệ riêng.
4. Nếu là merge request pipeline, hãy kiểm tra điều kiện cho phép truy cập protected variables theo phiên bản GitLab và cấu hình bảo mật của project. Việc truy cập này có thể phụ thuộc vào trạng thái bảo vệ của cả nhánh nguồn và nhánh đích, project sở hữu nhánh và quyền của người tạo pipeline.

**Masked** và **Protected** có mục đích khác nhau. Masked giúp che giá trị khi GitLab nhận diện giá trị đó trong log; Protected giới hạn pipeline được phép nhận biến. Đánh dấu Masked không làm biến tự động có mặt trên nhánh chưa được bảo vệ.

Với secret production, nên giữ biến ở trạng thái Protected và chỉ chạy job triển khai trên protected ref đã được phê duyệt. Không bỏ bảo vệ secret chỉ để làm cho pipeline của nhánh thử nghiệm chạy qua.

## Environment scope phải khớp với job

CI/CD variable có thể được giới hạn theo environment scope, chẳng hạn `production`, `staging` hoặc `review/*`. Khi đó job cần khai báo environment có tên khớp với scope. Một job chỉ chạy script triển khai nhưng không khai báo `environment` có thể không nhận được biến dành riêng cho environment.

```yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
  script:
    - ./deploy.sh "$STAGING_ENDPOINT"

deploy_review:
  stage: deploy
  environment:
    name: review/$CI_COMMIT_REF_SLUG
  script:
    - ./deploy-review.sh "$REVIEW_ENDPOINT"
```

Ví dụ, biến `STAGING_ENDPOINT` có scope `staging` sẽ phù hợp với job đầu. Biến `REVIEW_ENDPOINT` có scope `review/*` có thể áp dụng cho environment review có tên bắt đầu bằng `review/`. Nếu job dùng `environment:name: test` hoặc không khai báo environment, biến có scope `staging` sẽ không được chọn.

Khi chẩn đoán, so sánh chính xác giá trị environment của job với scope của biến trong Settings. Chú ý dấu gạch chéo, tiền tố, wildcard và tên environment được tạo động.

## Truyền biến giữa các job và pipeline

### Truyền dữ liệu được tạo trong job bằng dotenv artifact

Biến được tạo trong một lệnh shell chỉ tồn tại trong tiến trình hoặc job đó. Muốn job sau sử dụng, hãy ghi biến vào dotenv report và truyền artifact:

```yaml
build_image:
  stage: build
  script:
    - echo "IMAGE_TAG=$CI_COMMIT_SHORT_SHA" > build.env
  artifacts:
    reports:
      dotenv: build.env

deploy_image:
  stage: deploy
  needs:
    - job: build_image
      artifacts: true
  script:
    - test -n "${IMAGE_TAG:-}"
    - ./deploy.sh "$IMAGE_TAG"
```

Job `deploy_image` nhận `IMAGE_TAG` từ dotenv artifact của `build_image`. Nếu thiếu `needs` hoặc `dependencies` phù hợp, artifact có thể không được tải về job nhận. Hãy kiểm tra tên file, định dạng `KEY=value`, artifact report và quan hệ giữa hai job.

Không ghi secret vào dotenv artifact trừ khi đã thiết kế rõ quyền truy cập, thời hạn lưu và luồng bảo vệ artifact. Thông thường, secret nên được cấp trực tiếp từ kho CI/CD variables hoặc secret manager phù hợp.

### Truyền biến sang child pipeline

Child pipeline là một pipeline riêng. Một điều kiện dựa trên `CI_PIPELINE_SOURCE=push` ở cấu hình child sẽ không khớp như trong pipeline cha. Ngoài ra, biến cần thiết phải được chuyển tiếp hoặc được khai báo ở nơi child pipeline có thể truy cập.

```yaml
run_child:
  trigger:
    include: child-pipeline.yml
    forward:
      yaml_variables: true
      pipeline_variables: false
  variables:
    CHILD_TARGET: test
```

`forward` điều khiển nhóm biến YAML và pipeline variables được chuyển tiếp. Chọn đúng nhóm biến mà child cần; chuyển tiếp quá rộng có thể làm lộ hoặc ghi đè giá trị ngoài dự kiến. Với multi-project pipeline, kiểm tra thêm biến được khai báo ở project đích và quyền truy cập của pipeline trigger.

## Quy trình chẩn đoán có hệ thống

Khi một job báo biến không tồn tại hoặc nhận giá trị rỗng, thực hiện lần lượt các bước sau:

1. **Xác nhận job có chạy hay không.** Kiểm tra `workflow:rules`, `rules`, `only/except` cũ và trạng thái job. Job không được tạo hoặc bị bỏ qua là vấn đề điều kiện pipeline, không phải lỗi đọc biến trong script.
2. **Xác định loại pipeline và ref.** Xem `CI_PIPELINE_SOURCE`, nhánh hoặc tag đang chạy. Đối chiếu với predefined variable mà script sử dụng; đặc biệt kiểm tra merge request, tag và child pipeline.
3. **Kiểm tra nguồn khai báo biến.** Tìm biến ở project, group, instance hoặc YAML. Xác nhận tên chính xác, chữ hoa/thường, loại biến và giá trị đã được lưu.
4. **Kiểm tra Protected.** Nếu biến là protected, xác nhận ref pipeline được bảo vệ và điều kiện riêng của merge request pipeline.
5. **Kiểm tra environment scope.** So sánh scope của biến với `environment:name` trong job. Xác nhận job thực sự khai báo environment khi cần.
6. **Kiểm tra kế thừa và truyền biến.** Xem `inherit:variables`, `rules:variables`, `trigger:forward`, `needs`, `dependencies` và dotenv artifact.
7. **Kiểm tra ghi đè và cách dùng.** Tìm biến cùng tên ở nhiều cấp, phân biệt không tồn tại với rỗng, kiểm tra cú pháp shell và xác định biến kiểu `File` có đang được dùng như một đường dẫn hay không.
8. **Xác minh bằng log an toàn.** Chỉ in tên biến, trạng thái tồn tại hoặc thông báo đã kiểm soát. Không in secret, toàn bộ môi trường hay bật `CI_DEBUG_TRACE` trên pipeline chứa dữ liệu nhạy cảm.

CI Lint và chế độ xem cấu hình pipeline đã hợp nhất giúp phát hiện lỗi cú pháp, nội dung `include`, rule và biến YAML. Chúng không thay thế việc kiểm tra biến được cấu hình trong Settings, trạng thái protected, environment scope hoặc quyền truy cập thực tế tại thời điểm job chạy.

## Các biểu hiện thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Secret có trên nhánh chính nhưng thiếu trên feature branch | Biến được đánh dấu Protected | Kiểm tra trạng thái protected của ref; giữ secret production giới hạn ở ref tin cậy |
| Biến có trong pipeline push nhưng thiếu trong merge request | Script dùng `CI_COMMIT_BRANCH` hoặc rule chỉ khớp `push` | Dùng biến `CI_MERGE_REQUEST_*` và viết rule riêng cho `merge_request_event` |
| Biến có ở job deploy nhưng thiếu ở job test | Biến chỉ khai báo ở cấp job hoặc được tạo trong shell của job deploy | Đưa cấu hình dùng chung lên cấp pipeline hoặc truyền dữ liệu bằng dotenv artifact |
| Biến theo môi trường bị thiếu | Environment scope không khớp hoặc job không khai báo environment | Đồng bộ scope với `environment:name` |
| Biến có trong pipeline cha nhưng thiếu ở child | Biến không được forward hoặc child có nguồn pipeline khác | Cấu hình `trigger:forward` và kiểm tra `CI_PIPELINE_SOURCE` của child |
| Biến có tên nhưng script nhận chuỗi rỗng | Giá trị được lưu rỗng, nguồn khác ghi đè hoặc tham chiếu sai | Kiểm tra nguồn và thứ tự ưu tiên; dùng phép thử trạng thái mà không in giá trị |
| Lệnh không đọc được nội dung biến kiểu File | Biến chứa đường dẫn file tạm | Truyền đường dẫn biến cho công cụ cần file, ví dụ `--config "$CONFIG_FILE"` |

## Thực hành: sửa job triển khai thiếu token

Giả sử project có biến `PROD_DEPLOY_TOKEN` được cấu hình là Protected và có environment scope `production`. Job sau thất bại khi được chạy từ merge request:

```yaml
deploy_production:
  stage: deploy
  script:
    - ./deploy.sh "$PROD_DEPLOY_TOKEN"
```

Job chưa khai báo environment `production`, nên biến có scope production không được chọn. Đồng thời, pipeline merge request có thể không đáp ứng điều kiện truy cập protected variable. Sửa cấu hình để job chỉ chạy trên push đến nhánh mặc định đã được bảo vệ và khai báo environment rõ ràng:

```yaml
deploy_production:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
  environment:
    name: production
  script:
    - |
      if [ -z "${PROD_DEPLOY_TOKEN:-}" ]; then
        echo "Thiếu PROD_DEPLOY_TOKEN; kiểm tra protected ref và environment scope"
        exit 1
      fi
      ./deploy.sh "$PROD_DEPLOY_TOKEN"
```

Sau khi sửa, xác nhận nhánh mặc định thực sự được đánh dấu protected, biến được tạo ở đúng project hoặc group, cờ Protected được bật và environment scope là `production`. Chạy thử pipeline trên nhánh mặc định đã bảo vệ. Pipeline merge request nên chạy kiểm thử và không cần nhận token triển khai production.

## Nguyên tắc vận hành an toàn

- Đặt secret ở cấp project hoặc group phù hợp với quyền sở hữu và phạm vi sử dụng; giới hạn bằng Protected và environment scope khi cần.
- Dùng tên biến riêng cho từng môi trường, chẳng hạn `STAGING_API_URL` và `PRODUCTION_API_URL`, để giảm ghi đè ngoài ý muốn.
- Dùng predefined variable đúng loại pipeline; không giả định biến của push luôn tồn tại trong merge request, tag hoặc child pipeline.
- Truyền dữ liệu giữa job bằng artifact có phạm vi rõ ràng; chỉ forward các biến downstream thực sự cần.
- Kiểm tra trạng thái tồn tại và độ rỗng mà không in giá trị bí mật. Hạn chế quyền đọc log và artifact theo chính sách của project.
- Khi thay đổi scope hoặc protected setting, kiểm tra lại pipeline ở từng ngữ cảnh có liên quan: push, merge request, tag, schedule và downstream.

## Câu hỏi tự kiểm tra

1. Vì sao `CI_COMMIT_BRANCH` có thể không tồn tại trong merge request pipeline? Nên dùng biến nào để đọc tên nhánh nguồn và nhánh đích?
2. Một biến được đánh dấu Protected có thể bị thiếu trong pipeline chạy trên feature branch vì lý do gì? Masked có thay thế được Protected không?
3. Vì sao job cần khai báo `environment:name` khi sử dụng biến có environment scope?
4. Nếu job A tạo `IMAGE_TAG` trong shell và job B cần sử dụng, vì sao `export IMAGE_TAG=...` trong job A chưa đủ? Hãy mô tả cách dùng dotenv artifact.
5. Khi child pipeline không nhận được biến của pipeline cha, cần kiểm tra những cấu hình nào?

Khi trả lời, hãy nêu rõ nguồn biến, loại pipeline, ref, environment và cơ chế truyền dữ liệu. Đây là năm điểm giúp khoanh vùng phần lớn lỗi biến bị thiếu trong GitLab CI/CD.
