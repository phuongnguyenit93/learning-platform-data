# Job thủ công và sự khác nhau giữa bước tùy chọn với bước chặn

Trong GitLab CI/CD, một số thao tác không nên tự chạy ngay khi pipeline đến stage tương ứng. Ví dụ, nhóm có thể muốn người kiểm thử chủ động chạy smoke test trên môi trường preview, hoặc yêu cầu người có quyền phát hành xác nhận trước khi triển khai production. GitLab hỗ trợ job thủ công bằng `when: manual`; người dùng khởi chạy job từ giao diện bằng thao tác Play khi đã sẵn sàng.

Một job thủ công có thể là **bước tùy chọn** hoặc **bước chặn**. Khác biệt này được điều khiển bởi `allow_failure`. Job tùy chọn cho phép pipeline tiếp tục dù chưa được chạy. Job chặn giữ pipeline ở trạng thái blocked cho đến khi có người chạy và job hoàn tất. Chọn sai chế độ có thể khiến pipeline phát hành bị dừng ngoài ý muốn hoặc bỏ qua một bước phê duyệt quan trọng.

## 1. Tạo job thủ công bằng `when: manual`

Job thủ công được khai báo với `when: manual`:

```yaml
deploy_preview:
  stage: deploy
  script:
    - ./ci/deploy-preview.sh
  when: manual
```

GitLab tạo job ở trạng thái chờ thao tác thủ công. Người dùng có quyền phù hợp mở pipeline và chọn Play để bắt đầu. Job không tự chạy chỉ vì các job trước đó đã thành công.

Job thủ công thường dùng cho:

- Triển khai lên môi trường preview hoặc demo khi có người yêu cầu.
- Chạy smoke test hoặc kiểm tra hồi quy tốn tài nguyên.
- Tạo bản phát hành khi đã sẵn sàng.
- Triển khai production sau bước review hoặc phê duyệt.
- Thực hiện thao tác vận hành cần người kiểm soát thời điểm.

`when: manual` chỉ điều khiển cách khởi chạy job. Nó không tự xác thực người bấm Play có phải người phê duyệt được chỉ định hay không; quyền thực thi còn phụ thuộc quyền project, protected environment và cấu hình liên quan.

## 2. `allow_failure` quyết định job có chặn pipeline hay không

Thuộc tính `allow_failure` quy định pipeline có xem lỗi của job là lỗi làm thất bại pipeline hay không. Với job thủ công, nó còn quyết định pipeline có phải đợi người chạy job hay có thể tiếp tục mà không cần job đó.

| Cấu hình | Ý nghĩa | Hành vi pipeline |
|---|---|---|
| `when: manual` và `allow_failure: true` | Manual job tùy chọn. | Pipeline có thể tiếp tục và hoàn tất dù job chưa được chạy. Nếu job được chạy nhưng thất bại, lỗi đó không làm pipeline thất bại. |
| `when: manual` và `allow_failure: false` | Manual job chặn pipeline. | Pipeline ở trạng thái blocked và chờ người chạy job; lỗi của job làm pipeline thất bại. |

`allow_failure` là điểm phân biệt quan trọng. Không nên suy luận rằng mọi job có nút Play đều tự động chặn pipeline.

## 3. Manual job tùy chọn

Job thủ công tùy chọn phù hợp khi thao tác có ích nhưng không bắt buộc để pipeline được coi là thành công.

```yaml
smoke_test_preview:
  stage: verify
  image: alpine:3.20
  script:
    - ./ci/smoke-test-preview.sh
  when: manual
  allow_failure: true
```

Trong ví dụ này:

- Pipeline tạo job `smoke_test_preview` nhưng không tự chạy.
- Người dùng có thể bấm Play để chạy smoke test khi cần.
- Nếu không ai chạy job, pipeline vẫn có thể tiếp tục qua các stage sau và kết thúc thành công.
- Nếu job được chạy nhưng thất bại, pipeline vẫn không bị đánh dấu failed vì `allow_failure: true`.

Các trường hợp phù hợp:

- Kiểm tra thủ công trên preview sau khi build hoàn tất.
- Tạo báo cáo phụ để nhóm tham khảo.
- Chạy một bộ test bổ sung tốn thời gian nhưng không thuộc điều kiện merge bắt buộc.
- Tạo môi trường demo theo yêu cầu.

Không dùng job tùy chọn cho bước tạo artifact bắt buộc mà job sau cần. Nếu job không được chạy, đầu ra có thể không tồn tại. Một job downstream phải có logic xử lý trường hợp không có artifact, hoặc bước tạo artifact cần được thiết kế thành job tự động/bắt buộc.

## 4. Manual job chặn pipeline

Job thủ công chặn pipeline phù hợp khi cần một quyết định hoặc thao tác phải hoàn tất trước khi pipeline đi tiếp.

```yaml
deploy_production:
  stage: deploy
  image: alpine:3.20
  environment:
    name: production
    url: https://app.example.com
  when: manual
  allow_failure: false
  script:
    - ./ci/deploy-production.sh
```

Với cấu hình này:

- Pipeline dừng ở job `deploy_production` sau khi các job trước hoàn tất.
- Trạng thái pipeline là blocked cho đến khi người có quyền bấm Play.
- Khi job chạy thành công, pipeline có thể tiếp tục và hoàn tất.
- Nếu job thất bại, pipeline chuyển sang failed.

Các trường hợp phù hợp:

- Triển khai production cần người có trách nhiệm chủ động bắt đầu.
- Phát hành package hoặc image sau khi review.
- Chạy migration cần kiểm soát thời điểm.
- Bước xác nhận bắt buộc trước một thao tác ảnh hưởng hệ thống thật.

Một bước chặn làm rõ rằng pipeline chưa hoàn tất quy trình phát hành. Người xem pipeline có thể nhận biết đang chờ thao tác thay vì nhầm pipeline đã hoàn thành.

## 5. Sơ đồ trạng thái tùy chọn và chặn

```mermaid
flowchart TD
    A["Các job tự động hoàn tất"] --> B{"Manual job có allow_failure?"}
    B -->|"true"| C["Job tùy chọn: chờ Play"]
    C --> D["Pipeline tiếp tục"]
    D --> E["Pipeline có thể Success dù job chưa chạy"]
    B -->|"false"| F["Job chặn: Pipeline Blocked"]
    F --> G{"Người có quyền chọn Play?"}
    G -->|"Chưa"| F
    G -->|"Có"| H["Job chạy"]
    H --> I{"Kết quả?"}
    I -->|"Thành công"| J["Pipeline tiếp tục"]
    I -->|"Thất bại"| K["Pipeline Failed"]
```

Sơ đồ mô tả hành vi cơ bản. Pipeline thực tế còn chịu ảnh hưởng của các job khác, `rules`, `needs`, trạng thái cancel và các điều kiện thành công/thất bại.

## 6. Điểm dễ nhầm: mặc định `allow_failure` khác nhau

GitLab có mặc định khác nhau tùy cách khai báo manual job:

| Cách khai báo | Mặc định của `allow_failure` |
|---|---|
| `when: manual` ở cấp job, bên ngoài `rules` | `true` — manual job tùy chọn. |
| `when: manual` trong một rule khớp của `rules` | `false` — manual job chặn pipeline. |

Đây là khác biệt rất dễ gây lỗi khi chuyển một job từ cấu hình cấp job sang `rules`.

Ví dụ manual job bên ngoài `rules`:

```yaml
review_preview:
  stage: verify
  script:
    - ./ci/review-preview.sh
  when: manual
```

Job này mặc định là tùy chọn vì `allow_failure` mặc định là `true`.

Ví dụ manual job được chọn bởi `rules`:

```yaml
deploy_production:
  stage: deploy
  script:
    - ./ci/deploy-production.sh
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
    - when: never
```

Khi rule đầu khớp, manual job mặc định là bước chặn vì manual được khai báo trong `rules`. Nếu muốn job này tùy chọn, phải đặt `allow_failure: true` trong rule phù hợp. Nếu muốn bảo đảm hành vi chặn, nên khai báo `allow_failure: false` một cách tường minh.

## 7. Đặt `allow_failure` bên trong `rules`

Một rule có thể định nghĩa `when` và `allow_failure` ngay tại nơi điều kiện được chọn. Giá trị ở rule khớp có ưu tiên cho lần chọn đó.

Manual job tùy chọn khi chạy trên branch mặc định:

```yaml
publish_preview:
  stage: deploy
  script:
    - ./ci/publish-preview.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: true
    - when: never
```

Manual job chặn khi chạy trên Git tag:

```yaml
publish_release:
  stage: release
  script:
    - ./ci/publish-release.sh
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
      allow_failure: false
    - when: never
```

Khi dùng `rules`, hãy đặt `allow_failure` cạnh `when: manual` trong rule để người đọc thấy rõ ý định. Điều này tránh dựa vào mặc định khác nhau giữa job-level manual và rules-level manual.

## 8. Kết hợp manual job với `needs`

`needs` cho phép job phụ thuộc trực tiếp vào job khác thay vì đợi toàn bộ stage trước. Khi một manual job là dependency, cần xác định nó có bắt buộc tạo đầu ra cho downstream hay không.

Ví dụ job deploy phụ thuộc vào bước phê duyệt thủ công:

```yaml
stages:
  - build
  - approval
  - deploy

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/

approve_release:
  stage: approval
  when: manual
  allow_failure: false
  script:
    - echo "Release approval recorded"

deploy_app:
  stage: deploy
  needs:
    - job: build_app
      artifacts: true
    - job: approve_release
      artifacts: false
  script:
    - ./ci/deploy.sh dist/app.tar.gz
```

Job `deploy_app` cần artifact từ `build_app` và chờ `approve_release` hoàn tất. Vì manual job là blocking, pipeline không thể đi qua bước phê duyệt khi chưa có người chạy job.

Nếu manual job là tùy chọn nhưng downstream cần artifact do nó tạo, thiết kế đó có rủi ro: downstream có thể không có file cần thiết khi manual job không được chạy. Hãy chuyển việc tạo artifact bắt buộc thành job tự động, hoặc để downstream kiểm tra sự hiện diện của artifact và xử lý rõ trường hợp không có.

`needs:optional: true` có mục đích khác: nó cho phép pipeline được tạo khi job được tham chiếu có thể không tồn tại do `rules` hoặc cấu hình pipeline. Nó không thay thế `allow_failure` và không biến một blocking manual job thành optional.

## 9. Manual job không đồng nghĩa với phê duyệt có phân quyền

Một job có nút Play chỉ cho biết cần thao tác thủ công. Nếu mọi Developer đều có quyền chạy job, thì job đó không tự tạo ra quy trình phê duyệt chỉ dành cho Release Manager.

Với production, nên kết hợp:

- Protected environment để giới hạn ai được phép deploy.
- Protected branch/tag để giới hạn nguồn code được phát hành.
- CI/CD variables hoặc credential được bảo vệ và chỉ cấp cho môi trường phù hợp.
- Deployment approvals nếu quy trình và GitLab tier hỗ trợ.
- Audit/deployment history để ghi lại ai triển khai và phiên bản nào.
- `resource_group` để tuần tự hóa các job cùng triển khai một môi trường.

Ví dụ khai báo môi trường production:

```yaml
deploy_production:
  stage: deploy
  environment:
    name: production
    url: https://app.example.com
  resource_group: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - ./ci/deploy-production.sh
```

Ngoài YAML, cần đánh dấu environment `production` là protected trong GitLab và cấu hình nhóm/người được phép deploy. `resource_group` chỉ ngăn các deployment job cùng nhóm chạy đồng thời; nó không quyết định ai có quyền bấm Play.

## 10. Manual job trong pipeline release

Một pipeline release có thể tự động build, test và publish candidate, sau đó chờ người có quyền triển khai production:

```yaml
stages:
  - verify
  - package
  - staging
  - production

unit_tests:
  stage: verify
  script:
    - ./ci/test.sh

build_release:
  stage: package
  script:
    - ./ci/build-release.sh
  artifacts:
    paths:
      - dist/
    expire_in: 14 days

deploy_staging:
  stage: staging
  needs:
    - job: build_release
      artifacts: true
  environment:
    name: staging
  script:
    - ./ci/deploy.sh staging dist/

deploy_production:
  stage: production
  needs:
    - job: build_release
      artifacts: true
    - job: deploy_staging
      artifacts: false
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - ./ci/deploy.sh production dist/
```

Trong luồng này, production deploy là bước chặn. Pipeline không được xem là hoàn tất trước khi người có quyền bắt đầu và job triển khai thành công. Staging phải hoàn tất trước khi production được phép chạy do quan hệ `needs`.

Artifact `dist/` cần có thời hạn đủ dài cho thời gian review và chờ phê duyệt. Với release cần giữ lâu hoặc rollback, nên dùng package/container registry có version hoặc digest ổn định thay vì phụ thuộc artifact có thể hết hạn.

## 11. Điều gì xảy ra khi manual job thất bại?

Kết quả phụ thuộc `allow_failure`:

- Với `allow_failure: true`, lỗi job được xem là được phép. Pipeline có thể vẫn thành công nhưng giao diện có thể thể hiện job failed với trạng thái cảnh báo.
- Với `allow_failure: false`, lỗi job làm pipeline thất bại. Những job phụ thuộc hoặc stage sau không được tiếp tục theo luồng thành công thông thường.

Nếu job đã chạy nhưng thất bại, người có quyền có thể dùng Retry sau khi đã xử lý nguyên nhân. Retry khác Play: Play bắt đầu một manual job chưa chạy; Retry chạy lại một job đã hoàn tất.

Không đặt `allow_failure: true` chỉ để pipeline luôn xanh khi thao tác deploy hoặc migration thất bại. Điều đó có thể che giấu việc hệ thống chưa được cập nhật đúng.

## 12. Manual job và các loại điều khiển khác

| Cơ chế | Mục đích | Có phải manual approval không? |
|---|---|---|
| `when: manual` | Chờ người dùng chủ động chạy job. | Không tự tạo phân quyền phê duyệt. |
| `allow_failure` | Xác định lỗi job có làm pipeline thất bại hay không; với manual job, xác định có chặn pipeline hay không. | Không. |
| `rules` | Chọn job và thuộc tính theo nguồn pipeline/ref/biến/changes. | Không. |
| `needs` | Khai báo dependency và điều phối job. | Không. |
| Protected environment | Giới hạn người được phép deploy vào môi trường. | Có thể là một phần của quy trình kiểm soát deploy. |
| Deployment approvals | Yêu cầu phê duyệt deployment theo chính sách được cấu hình. | Có, nếu tính năng được hỗ trợ và thiết lập. |
| `resource_group` | Tuần tự hóa job thao tác cùng tài nguyên. | Không. |

Phân biệt các cơ chế này giúp pipeline thể hiện đúng ba điều: khi nào job xuất hiện, ai có thể chạy nó và pipeline có thể đi tiếp khi job chưa chạy hay không.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Pipeline bị blocked dù manual job tưởng là tùy chọn | `when: manual` được khai báo trong `rules`, mặc định `allow_failure` là false. | Đặt `allow_failure: true` ngay trong rule phù hợp. |
| Pipeline tiếp tục dù production job chưa được chạy | Manual job bên ngoài `rules` mặc định `allow_failure: true`, hoặc rule đặt true. | Đặt `allow_failure: false` rõ ràng cho bước production. |
| Job không xuất hiện trong pipeline | Không có rule nào khớp hoặc rule cuối là `when: never`. | Kiểm tra `CI_PIPELINE_SOURCE`, ref và thứ tự rules. |
| Không ai bấm được Play | Người dùng không có quyền chạy job hoặc environment được bảo vệ. | Kiểm tra quyền project, protected environment và vai trò được phép deploy. |
| Downstream thiếu artifact | Artifact được tạo bởi manual job tùy chọn nhưng job chưa chạy. | Đưa artifact vào job tự động/bắt buộc hoặc xử lý trường hợp thiếu. |
| Pipeline vẫn chạy hai deployment cùng lúc | Các job không dùng cùng `resource_group` hoặc resource group khác tên. | Dùng cùng resource group cho các job cập nhật cùng môi trường. |
| Manual job thất bại nhưng pipeline vẫn xanh | `allow_failure: true`. | Chuyển sang false nếu lỗi phải chặn quy trình. |
| Pipeline chờ lâu ở trạng thái blocked | Manual job bắt buộc chưa được chạy. | Xác định người chịu trách nhiệm và quy trình xử lý job đang chờ. |

## 14. Checklist thiết kế manual job

- Xác định thao tác là tùy chọn hay bắt buộc.
- Khai báo `allow_failure` tường minh cho manual job.
- Nếu dùng `rules`, đặt `allow_failure` ngay trong rule có `when: manual`.
- Không để downstream phụ thuộc artifact từ một job tùy chọn mà không có phương án dự phòng.
- Dùng protected environment cho thao tác production cần giới hạn người thực hiện.
- Giới hạn nguồn release bằng protected branch/tag và rule phù hợp.
- Dùng `resource_group` khi nhiều job có thể cập nhật cùng môi trường.
- Đặt thời hạn artifact đủ cho thời gian chờ thao tác/phê duyệt.
- Phân biệt Play (bắt đầu job thủ công) với Retry (chạy lại job đã kết thúc).
- Theo dõi job blocked và xác định rõ người chịu trách nhiệm thao tác.

## 15. Ghi nhớ

`when: manual` tạo job chờ người dùng chủ động chạy; `allow_failure` quyết định job đó có chặn pipeline hay không. Manual job ngoài `rules` mặc định là tùy chọn (`allow_failure: true`), còn manual job được chọn bên trong `rules` mặc định chặn (`allow_failure: false`). Hãy đặt giá trị rõ ràng để tránh pipeline bị blocked ngoài ý muốn hoặc bỏ qua bước phát hành bắt buộc. Với production, kết hợp manual job với protected environment, protected refs, credential phù hợp và deployment approvals nếu có. Manual job là cách điều khiển thời điểm chạy; quyền phê duyệt và quyền triển khai cần được cấu hình riêng.
