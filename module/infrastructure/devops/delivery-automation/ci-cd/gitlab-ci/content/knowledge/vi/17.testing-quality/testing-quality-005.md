# Tách dữ liệu thử nghiệm và làm sạch tài nguyên sau kiểm thử

Kiểm thử trong pipeline CI/CD cần dữ liệu có thể dự đoán, môi trường độc lập và khả năng dọn dẹp sau khi hoàn tất. Nếu nhiều job hoặc nhiều pipeline cùng ghi vào một database, bucket hay hàng đợi dùng chung, kết quả test có thể phụ thuộc thứ tự chạy. Một job thất bại giữa chừng cũng có thể để lại schema, file hoặc tài nguyên cloud làm ảnh hưởng lần chạy sau.

Với GitLab CI/CD, mỗi job thường có workspace và service containers riêng, nhưng điều đó không tự động cô lập những hệ thống bên ngoài như database dùng chung, Kubernetes cluster, object storage hoặc dịch vụ test từ xa. Cần thiết kế vòng đời dữ liệu theo từng test, job hoặc pipeline, đặt tên tài nguyên có thể truy vết và thực hiện cleanup an toàn cả khi test thất bại.

## 1. Vì sao phải cô lập dữ liệu kiểm thử?

Một bộ test đáng tin cậy cần thỏa mãn các đặc điểm:

- **Độc lập**: kết quả không phụ thuộc test khác chạy trước hay sau.
- **Có thể tái lập**: cùng commit và cấu hình tạo ra cùng trạng thái đầu vào cần thiết.
- **An toàn khi chạy song song**: hai job không ghi đè dữ liệu hoặc xóa tài nguyên của nhau.
- **Có thể dọn dẹp**: dữ liệu và tài nguyên tạm được xóa khi hoàn tất hoặc được thu hồi theo thời hạn.
- **Không ảnh hưởng dữ liệu thật**: test dùng dữ liệu tổng hợp hoặc bản sao đã được xử lý, không thao tác trên production.

Ví dụ, hai pipeline cùng dùng bảng `orders` trong một database test dùng chung. Pipeline A tạo đơn hàng rồi kiểm tra tổng tiền; pipeline B xóa toàn bộ đơn hàng để chuẩn bị test. Nếu B chạy giữa lúc A đang kiểm tra, A có thể thất bại dù code không đổi. Đây là lỗi do chia sẻ trạng thái, không nhất thiết là lỗi của ứng dụng.

## 2. Chọn phạm vi cô lập phù hợp

Không phải test nào cũng cần một database hoặc cluster hoàn toàn mới. Chọn phạm vi nhỏ nhất vẫn bảo đảm độc lập:

| Phạm vi | Cách cô lập | Phù hợp với |
|---|---|---|
| Test case | Transaction rollback, fixture riêng hoặc dữ liệu được tạo/xóa trong test. | Unit test và integration test đồng bộ trong một transaction. |
| Test worker | Schema, database hoặc namespace riêng theo worker. | Test chạy song song trong cùng job. |
| Job | Service container hoặc database riêng cho từng job. | Integration test chạy trên GitLab CI với PostgreSQL, Redis hoặc broker tạm. |
| Pipeline | Namespace, database hoặc resource prefix riêng theo pipeline. | Nhiều job trong cùng pipeline cần dùng chung một môi trường test tạm. |
| Environment dùng chung | Khóa truy cập, dữ liệu được reset và cleanup có kiểm soát. | Hệ thống test khó tạo mới hoặc có chi phí cao; cần giới hạn concurrency. |

Mỗi job GitLab thường có service containers riêng nếu khai báo `services`. Tuy nhiên, nếu nhiều job kết nối đến cùng một database bên ngoài, chúng vẫn cần schema/database riêng hoặc cơ chế khóa và reset phù hợp.

`resource_group` có thể tuần tự hóa các job dùng chung một tài nguyên, nhưng không tạo ra dữ liệu độc lập. Đây là biện pháp điều phối khi không thể tạo môi trường riêng, không phải phương án thay thế cho isolation.

## 3. Dùng dữ liệu thử nghiệm tổng hợp và có thể tái lập

Test nên tạo dữ liệu phù hợp với mục tiêu kiểm tra thay vì phụ thuộc dữ liệu đang tồn tại trong một hệ thống dùng chung.

### Fixture và factory

Fixture là tập dữ liệu chuẩn bị trước; factory tạo dữ liệu theo tham số của từng test. Nên thiết kế dữ liệu có ý nghĩa, tối thiểu và xác định rõ quan hệ giữa các bản ghi.

Ví dụ một bộ test đơn hàng có thể tạo:

- Một khách hàng tổng hợp với ID riêng cho test.
- Hai sản phẩm có giá cố định.
- Một đơn hàng ở trạng thái `pending`.
- Các dòng đơn hàng với số lượng và đơn giá đã biết.

Test kiểm tra tổng tiền từ những giá trị này, không truy vấn một đơn hàng “mới nhất” do test khác tạo. Cách làm đó tránh phụ thuộc thời gian, thứ tự chạy và dữ liệu còn sót.

### Dữ liệu xác định và idempotent

Script seed dữ liệu nên có thể chạy lại mà không tạo ra nhiều bản ghi trùng ngoài dự kiến. Có thể dùng khóa nghiệp vụ duy nhất hoặc namespace riêng cho mỗi lượt chạy. Nếu phải tạo mới, hãy lưu ID tài nguyên để cleanup chính xác.

Không dùng dữ liệu ngẫu nhiên không có seed khi kết quả test cần tái lập. Nếu cần random để kiểm tra nhiều trường hợp, ghi seed vào log để có thể chạy lại cùng dữ liệu.

### Không dùng dữ liệu production trực tiếp

Không kết nối test pipeline tới database production để chạy migration, seed hoặc cleanup. Nếu cần kiểm tra trên dữ liệu gần thực tế, dùng bản sao đã ẩn danh hoặc dữ liệu tổng hợp trong môi trường được kiểm soát. Loại bỏ thông tin định danh và bí mật trước khi đưa dữ liệu vào CI.

## 4. Tạo namespace duy nhất cho mỗi pipeline hoặc job

Tên tài nguyên cần chứa định danh đủ để các pipeline chạy đồng thời không đụng nhau. GitLab cung cấp các predefined variables hữu ích:

| Biến | Ý nghĩa | Ứng dụng |
|---|---|---|
| `CI_PROJECT_ID` | ID project hiện tại. | Phân biệt tài nguyên của các project. |
| `CI_PIPELINE_ID` | ID pipeline. | Tạo namespace dùng chung trong một pipeline. |
| `CI_JOB_ID` | ID job. | Tạo schema hoặc tài nguyên riêng cho từng job. |
| `CI_COMMIT_REF_SLUG` | Tên ref đã chuẩn hóa. | Thêm ngữ cảnh branch/tag vào tên tài nguyên. |
| `CI_NODE_INDEX` | Chỉ số job trong cấu hình parallel. | Tách dữ liệu cho từng node/job song song. |
| `CI_NODE_TOTAL` | Tổng số node trong cấu hình parallel. | Biết quy mô nhóm test song song. |

Ví dụ tạo schema PostgreSQL riêng cho mỗi job:

```yaml
integration_tests:
  stage: test
  image: registry.example.com/ci/java-postgres:21
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: ci_user
    POSTGRES_PASSWORD: test_only_password
    DB_HOST: db
    DB_PORT: "5432"
  script:
    - TEST_SCHEMA="ci_${CI_PROJECT_ID}_${CI_PIPELINE_ID}_${CI_JOB_ID}"
    - ./ci/create-test-schema.sh "$TEST_SCHEMA"
    - ./gradlew integrationTest -Dtest.db.schema="$TEST_SCHEMA"
  after_script:
    - TEST_SCHEMA="ci_${CI_PROJECT_ID}_${CI_PIPELINE_ID}_${CI_JOB_ID}"
    - ./ci/drop-test-schema.sh "$TEST_SCHEMA" || echo "Schema cleanup needs review"
```

Ví dụ giả định image CI có Java, PostgreSQL client và các script `create-test-schema.sh`/`drop-test-schema.sh`. Mật khẩu ở đây chỉ dành cho database tạm trong job, không được dùng lại ở môi trường thật. Với Kubernetes executor, host của service thường là `localhost` thay cho alias `db`; cần điều chỉnh theo executor đang chạy.

`CI_PROJECT_ID`, `CI_PIPELINE_ID` và `CI_JOB_ID` tạo namespace riêng theo job. Job cleanup tính lại cùng tên thay vì dựa vào biến shell được export trong `script`, vì `after_script` chạy trong shell context riêng.

## 5. Tách dữ liệu khi test chạy song song

GitLab có thể tạo nhiều job từ một job bằng `parallel` hoặc `parallel:matrix`. Các job song song có `CI_NODE_INDEX` khác nhau và có thể dùng nó để chia dữ liệu.

```yaml
parallel_integration_tests:
  stage: test
  image: registry.example.com/ci/java-postgres:21
  parallel: 4
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: ci_user
    POSTGRES_PASSWORD: test_only_password
  script:
    - TEST_SCHEMA="ci_${CI_PROJECT_ID}_${CI_PIPELINE_ID}_${CI_JOB_ID}"
    - ./ci/create-test-schema.sh "$TEST_SCHEMA"
    - ./gradlew integrationTest -Dtest.db.schema="$TEST_SCHEMA" -Dtest.partition="$CI_NODE_INDEX"
  after_script:
    - TEST_SCHEMA="ci_${CI_PROJECT_ID}_${CI_PIPELINE_ID}_${CI_JOB_ID}"
    - ./ci/drop-test-schema.sh "$TEST_SCHEMA" || echo "Schema cleanup needs review"
```

Trong ví dụ, mỗi parallel job có schema riêng theo `CI_JOB_ID`; `CI_NODE_INDEX` được dùng để ánh xạ partition test. Cách này vẫn tránh trùng nếu project có nhiều nhóm parallel job trong cùng pipeline. Nếu mỗi job đã có PostgreSQL service container riêng, schema riêng vẫn hữu ích khi nhiều test worker bên trong job cùng truy cập database đó.

Không để một job cleanup xóa toàn bộ schema có tiền tố `ci_` trong database dùng chung. Chỉ xóa schema được tạo cho đúng project/pipeline/job hoặc worker của mình.

## 6. Chọn transaction rollback hay tạo schema riêng

Transaction rollback có thể làm sạch dữ liệu nhanh khi test chạy trên cùng một database connection và mọi thay đổi nằm trong transaction đó.

| Phương án | Ưu điểm | Giới hạn |
|---|---|---|
| Transaction rollback | Nhanh, không cần xóa từng bản ghi; phù hợp test thao tác dữ liệu đồng bộ. | Không bao phủ side effect đã commit qua connection khác, message queue, file hoặc dịch vụ bên ngoài. |
| Xóa fixture theo ID | Rõ ràng, có thể dọn dữ liệu đã commit. | Cần lưu ID và xóa đúng thứ tự phụ thuộc; cleanup có thể lỗi. |
| Schema/database riêng | Cô lập mạnh giữa job/test worker, dễ xóa cả vùng dữ liệu. | Tốn thời gian tạo, cần quyền quản trị database và giới hạn số schema/database. |
| Database service riêng theo job | Môi trường gần độc lập, dễ bỏ toàn bộ sau job. | Tốn tài nguyên và thời gian khởi động; không áp dụng cho mọi dịch vụ ngoài. |

Transaction rollback không đủ nếu ứng dụng gửi message, gọi API, ghi object storage hoặc commit qua một connection khác. Trong các trường hợp đó, cần namespace riêng cho side effect và cleanup tương ứng.

## 7. Dọn dẹp trong cùng job bằng `after_script`

`after_script` chạy sau `script` và được dùng cho các thao tác hậu kiểm như thu thập thông tin, xóa dữ liệu tạm hoặc đóng kết nối. GitLab chạy `after_script` trong shell context riêng; các biến shell được tạo bằng `export` trong `script` không tự động còn hiệu lực. Tuy nhiên, workspace của job vẫn có thể được sử dụng, nên có thể đọc file đã ghi trong `script`.

Ví dụ:

```yaml
integration_tests:
  stage: test
  script:
    - TEST_RUN_ID="${CI_PROJECT_ID}-${CI_PIPELINE_ID}-${CI_JOB_ID}"
    - printf '%s\n' "$TEST_RUN_ID" > .test-run-id
    - ./ci/create-test-data.sh "$TEST_RUN_ID"
    - ./ci/run-integration-tests.sh "$TEST_RUN_ID"
  after_script:
    - |
      if [ -f .test-run-id ]; then
        TEST_RUN_ID="$(cat .test-run-id)"
        ./ci/cleanup-test-data.sh "$TEST_RUN_ID" || echo "Cleanup failed for $TEST_RUN_ID"
      fi
```

`after_script` được thực hiện cho job thành công hoặc thất bại trong các trường hợp Runner còn có thể thực thi phần hậu xử lý. Nó không bảo đảm chạy được nếu runner/host mất đột ngột hoặc job bị kết thúc trước khi phần này có thể chạy. Ngoài ra, lỗi trong `after_script` không làm thay đổi exit status của `script`; vì vậy đây là cleanup best-effort, không phải cơ chế duy nhất để bảo đảm tài nguyên bên ngoài được thu hồi.

Không phụ thuộc vào biến shell được tạo trong `script` khi viết `after_script`. Hãy tính lại từ predefined variables, đọc file trong workspace hoặc dùng một cơ chế truyền dữ liệu có chủ đích.

## 8. Cleanup job riêng khi tài nguyên tồn tại qua nhiều job

Nếu pipeline tạo một môi trường test dùng chung cho nhiều job, có thể tách cleanup thành job ở stage cuối. Job này cần được cấu hình để chạy ngay cả khi test thất bại.

```yaml
stages:
  - prepare
  - test
  - cleanup

prepare_test_environment:
  stage: prepare
  script:
    - RESOURCE_KEY="ci-${CI_PROJECT_ID}-${CI_PIPELINE_ID}"
    - ./ci/create-test-environment.sh "$RESOURCE_KEY"

integration_tests:
  stage: test
  needs:
    - job: prepare_test_environment
      artifacts: false
  script:
    - RESOURCE_KEY="ci-${CI_PROJECT_ID}-${CI_PIPELINE_ID}"
    - ./ci/run-tests-against-environment.sh "$RESOURCE_KEY"

cleanup_test_environment:
  stage: cleanup
  when: always
  needs:
    - job: prepare_test_environment
      artifacts: false
    - job: integration_tests
      artifacts: false
  script:
    - RESOURCE_KEY="ci-${CI_PROJECT_ID}-${CI_PIPELINE_ID}"
    - ./ci/destroy-test-environment.sh "$RESOURCE_KEY"
```

`RESOURCE_KEY` dựa trên project và pipeline nên setup, test và cleanup có thể tính lại cùng một giá trị. `when: always` yêu cầu cleanup job chạy kể cả khi job phụ thuộc thất bại; `needs` xác định các job mà cleanup phải đợi. Script destroy nên idempotent: nếu resource chưa được tạo hoặc đã bị xóa, lệnh vẫn kết thúc theo cách được kiểm soát.

Ví dụ giả định runner có credential giới hạn để tạo/xóa môi trường test và project đã cấu hình các script tương ứng. Nếu setup thất bại trước khi tạo resource, cleanup vẫn có thể chạy; lệnh destroy cần xử lý trường hợp không tìm thấy resource. Cần kiểm tra hành vi pipeline khi job bị cancel hoặc runner mất kết nối, vì cleanup job chưa bắt đầu không thể được bảo đảm chạy trong mọi tình huống hạ tầng.

Khi cleanup thất bại, nên để job cleanup thể hiện lỗi rõ ràng và cảnh báo người vận hành. Không che mọi lỗi bằng `|| true` trong một cleanup job độc lập, vì điều đó khiến tài nguyên bị bỏ lại mà pipeline vẫn xanh.

## 9. Dọn dẹp tài nguyên ngoài database

Integration test có thể tạo nhiều loại tài nguyên tạm:

| Tài nguyên | Cách cô lập | Cách cleanup |
|---|---|---|
| Redis key | Prefix theo project/pipeline/job. | Xóa key theo prefix đã tạo, không chạy `FLUSHALL` trên instance dùng chung. |
| Message queue/topic | Tên queue/topic riêng theo lượt test. | Xóa queue/topic đúng namespace sau khi test kết thúc. |
| Object storage | Bucket riêng hoặc prefix riêng theo pipeline. | Xóa đúng object/prefix do pipeline tạo; kiểm tra pagination khi có nhiều object. |
| Kubernetes namespace | Namespace riêng theo project/pipeline hoặc label. | Xóa đúng namespace; chờ resource bên trong được thu hồi và xác nhận kết quả. |
| Cloud resource | Tag chứa project, pipeline, job và thời điểm tạo. | Xóa theo ID/tag đã ghi nhận, có kiểm tra phạm vi và quyền. |
| File tạm | Thư mục riêng trong workspace hoặc volume. | Xóa thư mục riêng sau test; workspace của job sẽ được Runner thu hồi theo executor. |

Với tài nguyên cloud hoặc cluster có chi phí, nên có thêm cơ chế thu hồi định kỳ (janitor) dựa trên tag và thời hạn. Cơ chế này xử lý trường hợp pipeline bị hủy hoặc runner biến mất trước khi cleanup chạy. Janitor phải giới hạn phạm vi theo project/owner và chỉ xóa tài nguyên có dấu hiệu sở hữu rõ ràng; không dùng quy tắc xóa theo tên gần đúng hoặc wildcard quá rộng.

## 10. Làm cho cleanup an toàn và idempotent

Một cleanup script tốt cần có thể chạy nhiều lần và không xóa nhầm tài nguyên khác.

Các nguyên tắc:

1. Gắn owner label/tag với project, pipeline, job và loại test.
2. Lưu resource ID hoặc tính lại một resource key duy nhất, không tìm rồi xóa theo tên chung.
3. Kiểm tra tài nguyên thuộc project/pipeline hiện tại trước khi xóa.
4. Xóa theo thứ tự ngược với lúc tạo nếu tài nguyên có quan hệ phụ thuộc.
5. Xử lý trường hợp tài nguyên không tồn tại như một kết quả đã được cleanup.
6. Giới hạn timeout và retry; tránh cleanup treo vô hạn làm pipeline bị kẹt.
7. Ghi log tên/ID tài nguyên đã xóa và lỗi không thể khắc phục.
8. Không ghi secret hoặc dữ liệu cá nhân vào log cleanup.

Ví dụ shell minh họa:

```bash
#!/usr/bin/env bash
set -euo pipefail

resource_key="${1:?resource key is required}"

if ! [[ "$resource_key" =~ ^ci-[0-9]+-[0-9]+$ ]]; then
  echo "Refusing unexpected resource key: $resource_key" >&2
  exit 2
fi

if ./ci/resource-exists.sh "$resource_key"; then
  ./ci/destroy-resource.sh "$resource_key"
  echo "Removed test resource: $resource_key"
else
  echo "Test resource already absent: $resource_key"
fi
```

Đây là ví dụ minh họa; `resource-exists.sh` và `destroy-resource.sh` phải kiểm tra owner metadata ở hệ thống đích, không chỉ kiểm tra tên. Điều kiện regex chỉ là lớp bảo vệ đầu vào ban đầu, không thay thế xác minh quyền sở hữu tài nguyên.

## 11. Quản lý tài nguyên khi pipeline bị hủy hoặc timeout

Không có một hook cleanup nào bảo đảm chạy trong mọi sự cố. Runner có thể mất kết nối, node có thể bị dừng hoặc pipeline bị cancel khi job chưa bắt đầu cleanup. Vì vậy, tài nguyên tạm cần có phương án thu hồi ngoài luồng chạy bình thường.

Nên kết hợp:

- `after_script` cho cleanup nhanh trong cùng job.
- Cleanup job với `when: always` cho tài nguyên cần tồn tại qua nhiều job.
- TTL hoặc janitor định kỳ để thu hồi tài nguyên mồ côi.
- Owner labels/tags để truy vết tài nguyên do pipeline tạo.
- Timeout cho test và cleanup để pipeline không giữ tài nguyên vô hạn.
- Cảnh báo khi cleanup job thất bại hoặc tài nguyên vượt tuổi thọ dự kiến.

TTL phải được đặt phù hợp với thời gian test dài nhất và nhu cầu điều tra. Nếu TTL quá ngắn, tài nguyên có thể bị xóa khi test vẫn đang chạy; nếu quá dài, chi phí và dữ liệu rác tăng lên.

## 12. Tránh race condition và xóa nhầm dữ liệu

Race condition thường xuất hiện khi hai job cùng cập nhật hoặc cleanup một vùng dữ liệu dùng chung.

Ví dụ nguy hiểm:

```bash
psql "$DATABASE_URL" -c "DELETE FROM orders;"
```

Lệnh này xóa mọi đơn hàng trong database mà credential truy cập được. Nếu database được dùng chung, nó có thể phá dữ liệu của job khác hoặc môi trường không phải test.

Thay vào đó, hãy giới hạn theo namespace/ID của lượt chạy:

```bash
psql "$DATABASE_URL" -v run_id="$TEST_RUN_ID" \
  -c "DELETE FROM test_orders WHERE test_run_id = :'run_id';"
```

Ví dụ cần được điều chỉnh theo schema và cách bind parameter của PostgreSQL client đang dùng. Với dữ liệu quan trọng, ưu tiên prepared statement hoặc script ứng dụng có parameter binding thay vì ghép chuỗi trực tiếp vào SQL.

Nếu không thể tách dữ liệu, có thể dùng `resource_group` để tuần tự hóa job:

```yaml
shared_environment_tests:
  stage: test
  resource_group: shared-test-environment
  script:
    - ./ci/reset-shared-test-environment.sh
    - ./ci/run-integration-tests.sh
```

`resource_group` ngăn các job cùng resource group chạy đồng thời theo chính sách xử lý của GitLab. Tuy nhiên, nó không ngăn một hệ thống bên ngoài hoặc một pipeline khác không dùng cùng resource group thay đổi dữ liệu. Môi trường dùng chung vẫn cần quyền truy cập và reset được kiểm soát.

## 13. Lưu báo cáo và dấu vết cleanup

Khi test thất bại, báo cáo và log giúp xác định lỗi chức năng hay lỗi môi trường. Có thể thu thập JUnit report kể cả khi test fail:

```yaml
integration_tests:
  stage: test
  script:
    - ./ci/run-integration-tests.sh
  artifacts:
    when: always
    reports:
      junit: "reports/junit/**/*.xml"
    paths:
      - reports/
    expire_in: 1 week
```

Chỉ lưu báo cáo và file cần cho điều tra. Không upload database dump chứa dữ liệu nhạy cảm, file `.env`, access token hoặc private key. Log cleanup nên ghi resource ID, thời gian và kết quả nhưng không in credential.

Cache không phải cơ chế lưu trạng thái test bắt buộc. Không dùng cache để truyền ID resource duy nhất giữa các job; nếu cần truyền giá trị runtime, dùng dotenv report artifact hoặc tính lại từ predefined variables khi có thể.

## 14. Ví dụ pipeline hoàn chỉnh: tạo, kiểm thử và dọn môi trường

Ví dụ sau tạo một môi trường test theo pipeline, chạy integration test rồi xóa môi trường kể cả khi test thất bại:

```yaml
stages:
  - prepare
  - test
  - cleanup

prepare_test_environment:
  stage: prepare
  image: registry.example.com/ci/test-env-cli:stable
  script:
    - RESOURCE_KEY="ci-${CI_PROJECT_ID}-${CI_PIPELINE_ID}"
    - ./ci/create-test-environment.sh "$RESOURCE_KEY"

integration_tests:
  stage: test
  image: registry.example.com/ci/test-runner:stable
  needs:
    - job: prepare_test_environment
      artifacts: false
  script:
    - RESOURCE_KEY="ci-${CI_PROJECT_ID}-${CI_PIPELINE_ID}"
    - ./ci/load-fixtures.sh "$RESOURCE_KEY"
    - ./ci/run-integration-tests.sh "$RESOURCE_KEY"
  artifacts:
    when: always
    reports:
      junit: "reports/junit/**/*.xml"
    paths:
      - reports/
    expire_in: 1 week

cleanup_test_environment:
  stage: cleanup
  image: registry.example.com/ci/test-env-cli:stable
  when: always
  needs:
    - job: prepare_test_environment
      artifacts: false
    - job: integration_tests
      artifacts: false
  script:
    - RESOURCE_KEY="ci-${CI_PROJECT_ID}-${CI_PIPELINE_ID}"
    - ./ci/destroy-test-environment.sh "$RESOURCE_KEY"
```

Ví dụ giả định các image và script CLI đã được xây dựng, runner có quyền tạo/xóa tài nguyên test trong phạm vi giới hạn, và các script dùng `RESOURCE_KEY` để gắn owner metadata. Job cleanup phải xử lý trường hợp môi trường chưa từng được tạo hoặc đã bị thu hồi. Nếu môi trường được tạo ở hệ thống cloud, credential chỉ nên có quyền trên tài nguyên test có tag phù hợp.

Luồng thực thi:

1. `prepare_test_environment` tạo môi trường có key riêng cho project và pipeline.
2. `integration_tests` đợi job prepare, nạp fixture riêng rồi chạy test trên môi trường đó.
3. GitLab lưu JUnit report và file báo cáo ngay cả khi test thất bại nếu file được tạo.
4. `cleanup_test_environment` đợi cả hai job và dùng `when: always` để cố gắng thu hồi môi trường.
5. Một janitor định kỳ xử lý tài nguyên mồ côi nếu pipeline bị hủy hoặc runner gặp sự cố trước cleanup.

Nếu cần chạy nhiều test job song song trong cùng môi trường, hãy cấp namespace riêng theo job/worker hoặc thiết kế fixture không xung đột. Không để các job song song cùng xóa hoặc reset toàn bộ môi trường dùng chung.

## 15. Checklist trước khi bật integration test trên CI

- Dữ liệu đầu vào là dữ liệu tổng hợp hoặc đã được xử lý an toàn.
- Mỗi test/job/pipeline có namespace hoặc khóa tài nguyên phù hợp.
- Fixture có thể tái lập và seed có tính idempotent.
- Test song song không chia sẻ bản ghi hoặc schema có thể ghi đè lẫn nhau.
- Transaction rollback chỉ được dùng khi bao phủ đầy đủ side effect của test.
- Cleanup chạy sau test thành công và thất bại.
- Cleanup script idempotent, có timeout và xác minh quyền sở hữu tài nguyên.
- Cleanup job được cấu hình `when: always` nếu tài nguyên tồn tại qua nhiều job.
- Có janitor/TTL cho trường hợp pipeline bị hủy hoặc runner mất kết nối.
- Không dùng wildcard hoặc lệnh xóa toàn cục trên database/cluster dùng chung.
- Báo cáo test được lưu nhưng không chứa secret hoặc dữ liệu nhạy cảm.
- Có log/cảnh báo khi cleanup thất bại hoặc tài nguyên tồn tại quá thời hạn.

## 16. Ghi nhớ

Tách dữ liệu theo test, worker, job hoặc pipeline để các lần chạy không phụ thuộc trạng thái của nhau. Dùng fixture tổng hợp, khóa định danh duy nhất và seed idempotent; chọn transaction rollback khi toàn bộ thay đổi nằm trong transaction, hoặc schema/namespace riêng khi có side effect bên ngoài. `after_script` phù hợp cho cleanup best-effort trong cùng job, còn cleanup job với `when: always` xử lý tài nguyên tồn tại qua nhiều job. Vì runner hoặc pipeline có thể gặp sự cố trước cleanup, hãy gắn owner metadata và có TTL/janitor thu hồi tài nguyên mồ côi. Cleanup phải giới hạn đúng tài nguyên của lượt chạy, có thể chạy lặp lại an toàn và không bao giờ xóa dữ liệu production hoặc dữ liệu của job khác.
