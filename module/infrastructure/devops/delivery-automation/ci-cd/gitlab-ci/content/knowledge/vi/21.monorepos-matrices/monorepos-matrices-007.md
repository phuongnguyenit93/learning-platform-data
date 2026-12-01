# Đặt tên và truy vết kết quả của từng phần tử ma trận

Trong monorepo, một thay đổi có thể cần được kiểm tra trên nhiều phiên bản runtime, hệ điều hành, kiến trúc CPU, database hoặc package. GitLab CI/CD hỗ trợ `parallel:matrix` để mở rộng một job thành nhiều job con, mỗi job nhận một tổ hợp biến khác nhau. Cách này giúp mô tả ma trận kiểm thử gọn, nhưng số job tăng nhanh và mỗi job cần có danh tính rõ ràng để người vận hành biết nó đang kiểm tra tổ hợp nào.

Nếu tên phần tử ma trận không nhất quán, log và artifact dễ bị nhầm; nếu nhiều job ghi cùng đường dẫn khi tổng hợp artifact, kết quả có thể ghi đè nhau. Một quy ước tốt cần có mã tổ hợp ổn định, metadata truy vết theo pipeline/job/commit, đường dẫn kết quả riêng cho từng lần chạy và báo cáo tổng hợp có thể lần ngược về job gốc.

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, ma trận thường được dùng để chạy cùng một bộ kiểm thử trên nhiều môi trường build/test. Bài này tập trung vào cách đặt tên, lưu metadata và truy vết từng phần tử từ pipeline graph tới report và artifact.

## 1. `parallel:matrix` tạo nhiều job từ một định nghĩa

Một job có thể được mở rộng thành nhiều job bằng `parallel:matrix`:

```yaml
test:
  stage: test
  parallel:
    matrix:
      - OS: [linux, macos]
        NODE_VERSION: ["20", "22"]
        DATABASE: [postgres16, postgres17]
  script:
    - ./ci/test.sh
```

Với ba trục có lần lượt 2, 2 và 2 giá trị, GitLab tạo 8 job từ một job definition. Mỗi job nhận một tổ hợp biến, ví dụ `OS=linux`, `NODE_VERSION=20`, `DATABASE=postgres16`. Các giá trị ma trận được dùng như biến môi trường trong job, nên script có thể chọn image, dependency hoặc cấu hình tương ứng.

Job con được GitLab hiển thị với tên gốc cộng các giá trị matrix. Ví dụ tên hiển thị có dạng `test: [linux, 20, postgres16]`. Tên thực tế phụ thuộc tên job, thứ tự biến trong cấu hình và giá trị của từng phần tử.

Ma trận làm giảm lặp YAML nhưng không làm giảm số job được thực thi. Mỗi phần tử vẫn tiêu thụ runner slot, thời gian, log và có thể tạo artifact riêng.

## 2. Đặt mã định danh ổn định cho từng tổ hợp

Không nên chỉ dựa vào vị trí job trong pipeline graph hoặc tên hiển thị dài. Hãy thêm một biến định danh như `MATRIX_ID` vào mỗi tổ hợp. Mã này cần:

- Duy nhất trong phạm vi ma trận của job.
- Ngắn, dễ đọc và có quy tắc đặt tên thống nhất.
- Không chứa dấu cách, dấu `/` hoặc ký tự gây khó dùng trong đường dẫn.
- Thể hiện các chiều quan trọng, ví dụ hệ điều hành, runtime và database.
- Không thay đổi giữa các pipeline nếu tổ hợp kỹ thuật không thay đổi.

Ví dụ quy ước:

| Tổ hợp | `MATRIX_ID` |
|---|---|
| Linux, Node 20, PostgreSQL 16 | `linux-node20-pg16` |
| Linux, Node 22, PostgreSQL 16 | `linux-node22-pg16` |
| macOS, Node 20, PostgreSQL 17 | `macos-node20-pg17` |
| Windows, Java 21, MySQL 8 | `windows-java21-mysql8` |

Mã nên được tạo từ các chiều có ý nghĩa với việc phân biệt kết quả. Không đưa giá trị bí mật, tên người dùng hoặc dữ liệu nhạy cảm vào `MATRIX_ID` vì mã này có thể xuất hiện trong job name, log, artifact path và report.

### Khai báo ma trận với `MATRIX_ID`

```yaml
matrix_tests:
  stage: test
  parallel:
    matrix:
      - MATRIX_ID: [linux-node20-pg16]
        PLATFORM: [linux]
        NODE_VERSION: ["20"]
        DB_IMAGE: [postgres:16]
      - MATRIX_ID: [linux-node22-pg16]
        PLATFORM: [linux]
        NODE_VERSION: ["22"]
        DB_IMAGE: [postgres:16]
      - MATRIX_ID: [macos-node20-pg17]
        PLATFORM: [macos]
        NODE_VERSION: ["20"]
        DB_IMAGE: [postgres:17]
```

Mỗi mapping mô tả một nhóm giá trị; các giá trị dạng mảng trong cùng mapping được nhân Cartesian với nhau. Ở ví dụ trên, mỗi mapping chỉ có một giá trị cho mỗi biến nên tạo đúng một phần tử. Nếu thêm nhiều giá trị vào `NODE_VERSION` hoặc `DB_IMAGE`, GitLab sẽ tạo thêm tổ hợp trong mapping đó.

Đặt `MATRIX_ID` cùng các biến cấu hình giúp người đọc nhìn thấy danh tính tổ hợp trong pipeline graph và script. Khi thay đổi trục ma trận, hãy cập nhật mã theo quy ước và kiểm tra không có hai tổ hợp dùng cùng một ID.

## 3. Hiểu cách GitLab tạo tên job ma trận

GitLab tự sinh tên cho từng job con bằng tên job gốc và các giá trị matrix. Điều này hữu ích để xem nhanh tổ hợp, nhưng tên có thể dài khi có nhiều trục hoặc giá trị dài.

Các điểm cần nhớ:

- Tên job con được tạo từ tên job gốc và giá trị matrix theo thứ tự biến trong cấu hình.
- Thay đổi tên job gốc hoặc giá trị matrix có thể làm thay đổi tên job được sinh ra.
- Tên job cần duy nhất; các tổ hợp tạo ra tên trùng có thể ghi đè định nghĩa/job khác trong pipeline.
- Tên job tối đa 255 ký tự; khi dùng `needs`, giới hạn tên job là 128 ký tự.
- `parallel:matrix` hiện có giới hạn tối đa 200 job được tạo từ một cấu hình job.

Vì vậy, nên dùng giá trị matrix ngắn, có ý nghĩa và không nhồi metadata dài vào tên. Thông tin đầy đủ như commit SHA, pipeline URL, image digest, runner hoặc test command nên lưu trong metadata report.

Không dựa vào chuỗi tên job làm khóa lưu trữ duy nhất cho mọi lần chạy. Tên job mô tả loại tổ hợp; `CI_JOB_ID` mới phân biệt từng lần thực thi cụ thể.

## 4. Danh tính tổ hợp và danh tính lần chạy

Một phần tử ma trận có danh tính ổn định ở cấp cấu hình và danh tính riêng ở mỗi lần chạy.

| Trường | Phạm vi | Dùng để |
|---|---|---|
| `MATRIX_ID` | Tổ hợp ma trận | Nhận biết cấu hình runtime/platform/database cụ thể. |
| `CI_PROJECT_ID` | Project | Xác định project chứa pipeline. |
| `CI_PROJECT_PATH` | Project path | Hiển thị namespace/project dễ đọc. |
| `CI_PIPELINE_ID` | Pipeline | Xác định lần chạy pipeline trên GitLab instance. |
| `CI_PIPELINE_IID` | Pipeline trong project | Mã pipeline tăng theo project, thuận tiện hiển thị. |
| `CI_JOB_ID` | Job attempt | Phân biệt job cụ thể, bao gồm lần retry mới. |
| `CI_JOB_NAME` | Job | Tên job trong cấu hình/pipeline graph. |
| `CI_COMMIT_SHA` | Source revision | Xác định chính xác source code được kiểm tra. |
| `CI_COMMIT_REF_NAME` | Branch/tag | Xác định ref tạo pipeline. |
| `CI_JOB_URL` | Job | Link trực tiếp tới log và trạng thái job. |
| `CI_PIPELINE_URL` | Pipeline | Link tới toàn bộ pipeline graph. |

Một khóa truy vết thực tế có thể gồm:

```text
project_id / pipeline_id / matrix_id / job_id / commit_sha
```

`MATRIX_ID` giữ nguyên khi cùng tổ hợp chạy lại; `CI_PIPELINE_ID` đổi khi tạo pipeline mới; `CI_JOB_ID` đổi khi job được retry. Nhờ vậy, có thể trả lời cả hai câu hỏi: “Tổ hợp này đã chạy ở những pipeline nào?” và “Kết quả này đến từ attempt nào?”.

## 5. Tạo thư mục artifact riêng cho từng matrix job

Mỗi job ma trận có workspace riêng, nhưng khi tải artifact của nhiều job vào một job downstream, các file có cùng relative path có thể ghi đè nhau. Ví dụ, nếu mọi job cùng tạo `reports/junit.xml`, job tổng hợp có thể chỉ giữ được một file tùy thứ tự tải.

Tạo thư mục theo pipeline, matrix ID và job ID:

```text
results/
  <pipeline-id>/
    <matrix-id>/
      <job-id>/
        metadata.json
        junit.xml
        test.log
        coverage.xml
```

Mẫu đường dẫn:

```bash
RESULT_DIR="results/${CI_PIPELINE_ID}/${MATRIX_ID}/${CI_JOB_ID}"
mkdir -p "$RESULT_DIR"
```

Lợi ích:

- Kết quả của hai tổ hợp không đụng nhau.
- Retry tạo `CI_JOB_ID` mới nên có thể giữ lại lịch sử attempt nếu artifact được lưu.
- Pipeline mới có thư mục riêng, tránh trộn kết quả của commit khác.
- Job downstream có thể duyệt toàn bộ `results/` để tổng hợp.

Không dùng branch name làm thành phần duy nhất của đường dẫn vì branch có thể chứa ký tự cần escape, có thể bị xóa/đổi và không phân biệt các pipeline của cùng branch. Dùng ID số do GitLab cấp cho pipeline/job sẽ ổn định hơn.

## 6. Ghi metadata có thể truy vết

Mỗi matrix job nên ghi một file metadata cùng report. Metadata giúp xác định report được tạo từ tổ hợp nào, commit nào, image/service version nào và job URL nào.

Ví dụ dùng `jq` để tạo JSON an toàn:

```bash
jq -n \
  --arg matrix_id "$MATRIX_ID" \
  --arg platform "$PLATFORM" \
  --arg node_version "$NODE_VERSION" \
  --arg db_image "$DB_IMAGE" \
  --arg project_id "$CI_PROJECT_ID" \
  --arg project_path "$CI_PROJECT_PATH" \
  --arg pipeline_id "$CI_PIPELINE_ID" \
  --arg pipeline_iid "$CI_PIPELINE_IID" \
  --arg job_id "$CI_JOB_ID" \
  --arg job_name "$CI_JOB_NAME" \
  --arg commit_sha "$CI_COMMIT_SHA" \
  --arg ref_name "$CI_COMMIT_REF_NAME" \
  --arg job_url "$CI_JOB_URL" \
  --arg pipeline_url "$CI_PIPELINE_URL" \
  '{
    matrix_id: $matrix_id,
    platform: $platform,
    node_version: $node_version,
    database_image: $db_image,
    project_id: $project_id,
    project_path: $project_path,
    pipeline_id: $pipeline_id,
    pipeline_iid: $pipeline_iid,
    job_id: $job_id,
    job_name: $job_name,
    commit_sha: $commit_sha,
    ref_name: $ref_name,
    job_url: $job_url,
    pipeline_url: $pipeline_url
  }' > "$RESULT_DIR/metadata.json"
```

`jq --arg` xử lý việc escape chuỗi JSON, tránh lỗi khi branch hoặc job name có ký tự đặc biệt. Có thể bổ sung tool version, image digest, test suite, exit code, runner description hoặc timestamp nếu các trường đó có sẵn và cần cho điều tra. Không ghi token, password, private key hoặc nội dung biến bí mật vào metadata.

Metadata cần mô tả đúng artifact được kiểm tra. Nếu job tải image từ registry, hãy ghi image digest thực tế thay vì chỉ ghi tag mutable như `latest`.

## 7. Ví dụ pipeline ma trận có report và metadata

Ví dụ sau chạy cùng bộ test trên hai phiên bản Node và một phiên bản PostgreSQL. Script `ci/test-matrix.sh` là script của project, nhận tham số và ghi JUnit XML vào đường dẫn được truyền.

```yaml
stages:
  - test
  - report

matrix_tests:
  stage: test
  image: "node:${NODE_VERSION}-alpine"
  services:
    - name: "$DB_IMAGE"
      alias: db
  variables:
    DB_HOST: db
    DB_PORT: "5432"
  parallel:
    matrix:
      - MATRIX_ID: [linux-node20-pg16]
        PLATFORM: [linux]
        NODE_VERSION: ["20"]
        DB_IMAGE: [postgres:16]
      - MATRIX_ID: [linux-node22-pg16]
        PLATFORM: [linux]
        NODE_VERSION: ["22"]
        DB_IMAGE: [postgres:16]
  script:
    - apk add --no-cache jq
    - |
      case "$MATRIX_ID" in
        *[!a-z0-9-]*|'')
          echo "Invalid MATRIX_ID: $MATRIX_ID" >&2
          exit 2
          ;;
      esac

      RESULT_DIR="results/${CI_PIPELINE_ID}/${MATRIX_ID}/${CI_JOB_ID}"
      mkdir -p "$RESULT_DIR"

      jq -n \
        --arg matrix_id "$MATRIX_ID" \
        --arg platform "$PLATFORM" \
        --arg node_version "$NODE_VERSION" \
        --arg db_image "$DB_IMAGE" \
        --arg project_id "$CI_PROJECT_ID" \
        --arg pipeline_id "$CI_PIPELINE_ID" \
        --arg job_id "$CI_JOB_ID" \
        --arg commit_sha "$CI_COMMIT_SHA" \
        --arg job_url "$CI_JOB_URL" \
        '{matrix_id:$matrix_id, platform:$platform, node_version:$node_version,
          database_image:$db_image, project_id:$project_id, pipeline_id:$pipeline_id,
          job_id:$job_id, commit_sha:$commit_sha, job_url:$job_url}' \
        > "$RESULT_DIR/metadata.json"

      set +e
      ./ci/test-matrix.sh \
        --platform "$PLATFORM" \
        --node-version "$NODE_VERSION" \
        --database "$DB_IMAGE" \
        --junit "$RESULT_DIR/junit.xml" \
        > "$RESULT_DIR/test.log" 2>&1
      test_exit_code=$?
      set -e

      jq --arg exit_code "$test_exit_code" \
        '. + {test_exit_code: ($exit_code | tonumber)}' \
        "$RESULT_DIR/metadata.json" > "$RESULT_DIR/metadata.tmp"
      mv "$RESULT_DIR/metadata.tmp" "$RESULT_DIR/metadata.json"

      exit "$test_exit_code"
  artifacts:
    when: always
    paths:
      - results/
    reports:
      junit: "results/**/junit.xml"
    expire_in: 14 days

aggregate_matrix_results:
  stage: report
  when: always
  needs:
    - job: matrix_tests
      artifacts: true
  image: alpine:3.20
  script:
    - mkdir -p results summary
    - find results -type f -name metadata.json -print | sort
    - ./ci/summarize-matrix-results.sh results/ summary/
  artifacts:
    when: always
    paths:
      - summary/
    expire_in: 30 days
```

Các điểm quan trọng:

- `MATRIX_ID` phân biệt tổ hợp và được kiểm tra chỉ chứa chữ thường, số và dấu gạch ngang.
- `CI_PIPELINE_ID` phân biệt pipeline; `CI_JOB_ID` phân biệt từng job attempt.
- Metadata được ghi trước khi chạy test và cập nhật exit code sau khi test kết thúc.
- `artifacts: when: always` giữ report/log kể cả khi test thất bại.
- Đường dẫn `results/` khác nhau giữa các matrix job nên khi tải nhiều artifact không bị ghi đè.
- Job tổng hợp dùng `needs` để tải artifact từ các phần tử ma trận; `when: always` cho phép tổng hợp cả khi test job thất bại.

Đây là ví dụ cấu trúc; image Node, service PostgreSQL, package manager và tham số của `ci/test-matrix.sh` phải khớp project thực tế. Trong môi trường production, nên pin image/service theo digest nếu cần khả năng tái lập chặt chẽ. Nếu cài `jq` ở mỗi job làm tăng thời gian, có thể dùng CI image đã đóng gói sẵn `jq` và các công cụ cần thiết.

## 8. Tổng hợp kết quả mà không làm mất nguồn gốc

Job tổng hợp nên tạo một bảng hoặc JSON index có một dòng cho mỗi `MATRIX_ID` và một record cho mỗi attempt. Tối thiểu cần các cột:

| Trường | Mục đích |
|---|---|
| Matrix ID | Tổ hợp đang được kiểm tra. |
| Platform/runtime/database | Các biến matrix thực tế. |
| Commit SHA | Source revision. |
| Pipeline ID/URL | Lần chạy pipeline. |
| Job ID/URL | Attempt và log cụ thể. |
| Exit code/status | Kết quả test. |
| Artifact path | Vị trí report/log. |
| Image/package digest | Thành phần thực tế được kiểm tra. |

Ví dụ một record tổng hợp:

```json
{
  "matrix_id": "linux-node20-pg16",
  "platform": "linux",
  "node_version": "20",
  "database_image": "postgres:16",
  "commit_sha": "abc123...",
  "pipeline_id": "81234",
  "job_id": "90127",
  "test_exit_code": 0,
  "job_url": "https://gitlab.example.com/group/project/-/jobs/90127",
  "artifact_path": "results/81234/linux-node20-pg16/90127/"
}
```

Không chỉ tổng hợp một con số “7/8 tests passed”. Khi một tổ hợp thất bại, reviewer phải biết đó là runtime nào, platform nào, database nào và mở đúng job log được ngay.

## 9. Phân biệt kết quả matrix và retry

Khi retry một matrix job, GitLab tạo một lần thực thi mới với `CI_JOB_ID` mới. `MATRIX_ID`, `CI_PIPELINE_ID` và `CI_COMMIT_SHA` vẫn đại diện cho cùng tổ hợp trong cùng pipeline/source revision.

| Tình huống | MATRIX_ID | Pipeline ID | Job ID |
|---|---|---|---|
| Lần chạy đầu | `linux-node20-pg16` | `81234` | `90127` |
| Retry cùng job | `linux-node20-pg16` | `81234` | `90188` |
| Pipeline mới trên commit khác | `linux-node20-pg16` | `81302` | `90240` |

Đưa `CI_JOB_ID` vào artifact path để hai attempt không ghi đè nhau nếu cần giữ cả kết quả cũ và mới. Nếu chính sách chỉ giữ artifact của attempt cuối, vẫn nên ghi job ID trong metadata để report không bị hiểu nhầm.

Khi phân tích flaky test, cần giữ lịch sử attempt và trạng thái retry. Không gộp kết quả của attempt thất bại với attempt thành công thành một kết quả không có dấu vết; ghi rõ attempt nào là lần cuối và vì sao retry.

## 10. Dùng `needs:parallel:matrix` khi phụ thuộc vào một phần tử cụ thể

Một job downstream có thể cần kết quả của đúng một matrix element thay vì đợi toàn bộ ma trận. `needs:parallel:matrix` cho phép chỉ định tổ hợp cần phụ thuộc.

```yaml
stages:
  - build
  - publish

build_images:
  stage: build
  parallel:
    matrix:
      - OS: [linux, windows]
        ARCH: [amd64, arm64]
  script:
    - ./ci/build-image.sh "$OS" "$ARCH"

publish_linux_amd64:
  stage: publish
  needs:
    - job: build_images
      parallel:
        matrix:
          - OS: linux
            ARCH: amd64
  script:
    - ./ci/publish-image.sh linux amd64
```

Trong `needs:parallel:matrix`, thứ tự identifier phải khớp với thứ tự identifier trong khai báo `parallel:matrix` của job nguồn. Nếu đổi thứ tự `OS` và `ARCH` ở job nguồn, phải đổi thứ tự ở dependency tương ứng. Giá trị được chỉ định ở dependency phải xác định đúng một phần tử ma trận.

Nếu downstream cần tất cả phần tử, có thể khai báo `needs` tới job ma trận mà không lọc `parallel:matrix`; khi đó cần lưu artifact vào các đường dẫn riêng như ví dụ trước để tránh ghi đè. Cân nhắc giới hạn kích thước artifact và chỉ tải các file cần thiết.

## 11. Tránh va chạm tên job và artifact

Các lỗi phổ biến thường đến từ việc tên hoặc đường dẫn không đủ duy nhất:

| Lỗi | Nguyên nhân | Cách phòng tránh |
|---|---|---|
| Job matrix bị ghi đè/mất một phần tử | Hai tổ hợp sinh cùng job name do giá trị trùng hoặc cấu hình không phân biệt được. | Đảm bảo mọi tổ hợp có tên duy nhất và `MATRIX_ID` duy nhất. |
| Job name quá dài | Quá nhiều trục hoặc giá trị dài; `needs` có giới hạn tên chặt hơn. | Rút gọn giá trị, dùng mã ngắn; chuyển metadata dài sang JSON. |
| Artifact mất file của phần tử khác | Nhiều job ghi cùng relative path khi downstream tải artifact. | Thêm pipeline ID, matrix ID và job ID vào đường dẫn. |
| Report không biết thuộc tổ hợp nào | JUnit/XML/coverage file không kèm metadata hoặc tên file chung. | Đặt report trong thư mục matrix-specific và lưu metadata bên cạnh. |
| Retry ghi đè kết quả trước | Artifact path chỉ chứa matrix ID, không chứa job ID. | Thêm `CI_JOB_ID` nếu cần lưu nhiều attempt. |
| Downstream tải quá nhiều artifact | `needs` lấy toàn bộ ma trận dù chỉ cần một tổ hợp. | Dùng `needs:parallel:matrix` để chọn đúng phần tử. |
| Report tổng hợp chỉ có trạng thái cuối | Script chỉ giữ pass/fail và bỏ mất job URL, commit, attempt. | Giữ record metadata cho từng job/attempt. |

## 12. Không dùng dotenv làm kho dữ liệu ma trận

`artifacts:reports:dotenv` hữu ích để chuyển một số biến môi trường từ job trước sang job sau. Tuy nhiên, nó không phải định dạng phù hợp để lưu nhiều record matrix độc lập.

Nếu nhiều matrix job cùng xuất một biến như `MATRIX_ID` trong dotenv rồi một job tải tất cả artifact, các biến trùng tên có thể gây ghi đè/ưu tiên không như mong đợi. Dotenv cũng không biểu diễn tốt danh sách nhiều tổ hợp, nested data hoặc lịch sử attempt.

Nên dùng:

- `metadata.json` riêng cho từng matrix job để lưu cấu hình và provenance.
- JUnit XML, coverage XML hoặc report chuẩn theo từng job.
- JSON/CSV index được job tổng hợp tạo ra từ metadata của tất cả phần tử.
- Dotenv chỉ cho những giá trị downstream cần dùng như một biến duy nhất, có nguồn xác định rõ.

Không đặt secret trong dotenv report vì artifact có thể được tải theo quyền project/job.

## 13. Truy vết trong giao diện GitLab

Khi điều tra một phần tử ma trận, đi theo đường dẫn:

1. Mở pipeline theo `CI_PIPELINE_ID` hoặc `CI_PIPELINE_URL`.
2. Tìm job con theo `MATRIX_ID` hoặc các giá trị matrix hiển thị trong tên job.
3. Mở job bằng `CI_JOB_URL` hoặc `CI_JOB_ID`.
4. Đối chiếu commit SHA, ref, runtime/database image và metadata.
5. Tải artifact của đúng job attempt.
6. Nếu có retry, so sánh job ID, exit code và artifact path của từng attempt.
7. Nếu lỗi chỉ xuất hiện ở một phần tử, chạy lại đúng tổ hợp đó thay vì chạy toàn bộ ma trận khi quy trình cho phép.

Job URL là liên kết trực tiếp tới log và trạng thái; pipeline URL giúp xem toàn bộ graph. Khi gửi báo cáo lỗi, đính kèm cả hai URL cùng matrix ID và commit SHA.

## 14. Ma trận lớn và cách kiểm soát quy mô

Số job của ma trận là tích số lượng giá trị trên các trục trong từng mapping, cộng lại giữa các mapping. Ví dụ 3 runtime × 2 database × 2 platform tạo 12 job. Nếu tăng lên 8 runtime × 5 database × 3 platform, số job thành 120.

Trước khi mở rộng ma trận:

- Tính số tổ hợp dự kiến và đối chiếu giới hạn GitLab.
- Ưu tiên các tổ hợp có ý nghĩa hỗ trợ thực tế thay vì mọi tổ hợp lý thuyết.
- Tách smoke matrix nhỏ cho mỗi commit và full matrix theo schedule/nightly nếu phù hợp.
- Dùng `rules` hoặc child pipeline có kiểm soát để chạy nhóm ma trận theo nhu cầu.
- Đảm bảo runner pool có đủ concurrency và mỗi job không giữ tài nguyên lâu hơn cần thiết.
- Giới hạn artifact/report chỉ giữ file cần cho debug và audit.
- Đặt `expire_in` phù hợp; kết quả release quan trọng nên lưu trong hệ thống artifact/registry có retention riêng.

`parallel:matrix` có giới hạn tối đa 200 job cho một job definition. Ngoài số lượng, cần chú ý độ dài tên job, tổng số job trong pipeline và khả năng xử lý artifact/report của downstream.

## 15. Quy ước naming khuyến nghị

Một quy ước thực tế có thể dùng:

```text
<platform>-<runtime><version>-<database><version>-<arch>
```

Ví dụ:

- `linux-node20-pg16-amd64`
- `linux-node22-pg17-arm64`
- `windows-java21-mysql8-amd64`
- `macos-python312-sqlite`

Không nhất thiết phải đưa mọi trục vào ID nếu chúng không làm thay đổi kết quả. Nhưng nếu hai tổ hợp có thể có hành vi khác nhau, ID phải phân biệt được. Đừng dùng `matrix-1`, `matrix-2` nếu thứ tự ma trận có thể thay đổi; mã theo thuộc tính sẽ ổn định hơn.

## 16. Checklist trước khi dùng ma trận trong pipeline

- Mỗi tổ hợp có `MATRIX_ID` duy nhất và dễ đọc.
- Giá trị matrix ngắn, ổn định và không chứa dữ liệu nhạy cảm.
- Job name không vượt giới hạn và không trùng sau khi GitLab mở rộng.
- Số tổ hợp được tính trước và không vượt giới hạn `parallel:matrix`.
- Metadata ghi project, pipeline, job, commit, matrix ID và job URL.
- Artifact path có pipeline ID, matrix ID và job ID khi cần giữ lịch sử retry.
- JUnit/coverage/log được lưu riêng theo từng phần tử.
- Job tổng hợp tải artifact có đường dẫn duy nhất, tránh overwrite.
- `needs:parallel:matrix` dùng đúng thứ tự identifier của job nguồn.
- Dotenv không được dùng để gộp nhiều record matrix có cùng tên biến.
- Report tổng hợp giữ trạng thái, exit code và link tới job gốc.
- Retention artifact phù hợp với nhu cầu debug, review và audit.

## 17. Ghi nhớ

`parallel:matrix` tạo nhiều job con từ một job definition; GitLab sinh tên từ job gốc và giá trị matrix. Để truy vết bền vững, hãy gán `MATRIX_ID` duy nhất cho mỗi tổ hợp, kết hợp với `CI_PROJECT_ID`, `CI_PIPELINE_ID`, `CI_JOB_ID`, `CI_COMMIT_SHA` và `CI_JOB_URL`. Lưu report/metadata trong đường dẫn riêng theo pipeline, matrix và job để tránh ghi đè khi tổng hợp artifact hoặc retry. Dùng `needs:parallel:matrix` khi downstream chỉ cần một tổ hợp, và giữ JSON/JUnit/coverage riêng cho từng job thay vì gộp nhiều record vào dotenv. Khi đó, mỗi kết quả đều có thể lần ngược từ báo cáo về đúng tổ hợp, commit, pipeline và lần thực thi trong GitLab.

## Tài liệu tham khảo

- [GitLab CI/CD YAML syntax: `parallel:matrix`](https://docs.gitlab.com/ci/yaml/#parallelmatrix)
- [GitLab CI/CD YAML syntax: `needs:parallel:matrix`](https://docs.gitlab.com/ci/yaml/#needsparallelmatrix)
- [GitLab predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
