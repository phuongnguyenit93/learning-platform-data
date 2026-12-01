# `parallel` để chia công việc thành nhiều job

Bài học thuộc chương **Monorepo và ma trận** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong một pipeline, một job có thể mất nhiều thời gian vì phải chạy hàng nghìn test, kiểm tra nhiều phiên bản runtime hoặc xử lý nhiều thành phần trong monorepo. GitLab CI/CD cung cấp keyword `parallel` để tạo nhiều job từ cùng một định nghĩa. Các job được lập lịch độc lập và có thể chạy đồng thời nếu Runner còn tài nguyên. Khi cần chạy cùng một công việc trên nhiều tổ hợp biến như phiên bản Node.js, hệ điều hành hoặc thành phần, có thể dùng `parallel:matrix`.

`parallel` tạo các job; nó không tự chia dữ liệu hay test suite. Người thiết kế pipeline phải xác định mỗi job xử lý phần việc nào, cách tổng hợp kết quả và cách tránh xung đột artifact hoặc tài nguyên dùng chung.

## 1. Chia một job thành nhiều bản chạy song song

Khai báo `parallel` bằng một số nguyên từ 2 đến 200 để GitLab tạo số lượng job tương ứng từ cùng một định nghĩa:

```yaml
unit_tests:
  stage: test
  parallel: 4
  script:
    - echo "Job ${CI_NODE_INDEX} trên tổng ${CI_NODE_TOTAL}"
    - ./scripts/run-test-shard.sh "$CI_NODE_INDEX" "$CI_NODE_TOTAL"
```

GitLab tạo bốn job từ cấu hình `unit_tests`. Mỗi job có cùng `script`, image, variables và các thuộc tính khác, nhưng có chỉ số riêng:

- `CI_NODE_INDEX`: vị trí của job trong nhóm parallel, bắt đầu từ `1`.
- `CI_NODE_TOTAL`: tổng số job được tạo bởi `parallel`, trong ví dụ là `4`.

Hai biến này giúp script xác định phần việc của job hiện tại. Job thứ nhất có `CI_NODE_INDEX=1`, job thứ tư có `CI_NODE_INDEX=4`; tất cả đều có `CI_NODE_TOTAL=4`.

Nếu chỉ khai báo `parallel: 4` mà script không sử dụng `CI_NODE_INDEX` hoặc một cách phân chia công việc tương đương, cả bốn job có thể chạy cùng một tập test. Pipeline khi đó tiêu tốn tài nguyên gấp bốn lần nhưng không rút ngắn thời gian xử lý hữu ích.

## 2. Chia test suite thành các shard

Một *shard* là một phần của tập test. Để chia test suite, công cụ test hoặc script phải nhận biết job nào đang chạy và tổng số shard. Mỗi test cần được phân vào một shard để tránh bỏ sót hoặc chạy trùng ngoài ý muốn.

Ví dụ với Jest có hỗ trợ tham số `--shard`:

```yaml
jest_tests:
  stage: test
  image: node:22-alpine
  parallel: 4
  script:
    - npm ci
    - npx jest --shard="${CI_NODE_INDEX}/${CI_NODE_TOTAL}"
```

Jest nhận cặp chỉ số shard và tổng số shard, ví dụ `1/4`, `2/4`, `3/4`, `4/4`. Mỗi job chạy phần test được phân công. Cần dùng phiên bản Jest hỗ trợ `--shard` và cấu hình test suite để việc phân chia có thể tái lập.

Nếu công cụ test không có chức năng sharding, có thể viết script chia danh sách test theo chỉ số:

```bash
#!/usr/bin/env bash
set -euo pipefail

index="$1"
total="$2"

mapfile -t tests < <(find tests -name '*_test.py' | sort)
count=${#tests[@]}

for ((i = 0; i < count; i++)); do
  if (( i % total == index - 1 )); then
    pytest "${tests[$i]}"
  fi
done
```

Script minh họa phân phối file test theo thứ tự đã sắp xếp. Với test suite lớn, nên dùng cơ chế sharding của framework hoặc công cụ chuyên dụng để cân bằng thời gian chạy, xử lý test phụ thuộc dữ liệu và bảo đảm mỗi test chỉ được chạy ở một shard.

Đoạn script trên dùng cú pháp Bash (`mapfile`, process substitution và arithmetic loop), vì vậy môi trường job phải có Bash và Runner phải thực thi script bằng Bash. Nếu image chỉ có POSIX `sh`, hãy dùng một script tương thích `sh` hoặc cài Bash trong image.

### Chọn chiến lược phân chia

| Chiến lược | Cách làm | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Chia theo số lượng test | Phân đều số test vào từng shard | Đơn giản, dễ triển khai | Test có thời lượng khác nhau làm shard mất cân bằng |
| Chia theo thời lượng lịch sử | Dùng thời gian chạy trước đây để phân bổ | Có thể cân bằng thời gian tốt hơn | Cần thu thập và cập nhật dữ liệu thời lượng |
| Chia theo thành phần hoặc thư mục | Mỗi job chạy test của một module/service | Ranh giới rõ, dễ chẩn đoán | Kích thước module có thể không đồng đều |
| Chia theo nhóm cố định | Gán test vào nhóm A/B/C | Dễ kiểm soát test đặc biệt hoặc dữ liệu dùng chung | Cần cập nhật khi test được thêm hoặc di chuyển |

Mục tiêu là giảm thời gian hoàn thành của shard chậm nhất, không chỉ làm số test ở mỗi shard bằng nhau. Một shard mất 12 phút trong khi ba shard còn lại mất 2 phút vẫn khiến stage chờ 12 phút.

## 3. `parallel:matrix` để chạy nhiều tổ hợp cấu hình

Khi cần chạy cùng job trên nhiều phiên bản hoặc môi trường, `parallel:matrix` tạo job từ các tổ hợp biến. Mỗi tổ hợp trở thành một job riêng và các biến của tổ hợp được cung cấp cho job đó.

Ví dụ kiểm thử trên hai phiên bản Node.js và hai chế độ test:

```yaml
test_node_matrix:
  stage: test
  image: "node:${NODE_VERSION}-alpine"
  parallel:
    matrix:
      - NODE_VERSION: ["20", "22"]
        TEST_MODE: [unit, integration]
  script:
    - node --version
    - npm ci
    - npm run "test:${TEST_MODE}"
```

GitLab tạo tích Descartes giữa các giá trị trong cùng mục matrix:

| Job | `NODE_VERSION` | `TEST_MODE` |
| --- | --- | --- |
| 1 | `20` | `unit` |
| 2 | `20` | `integration` |
| 3 | `22` | `unit` |
| 4 | `22` | `integration` |

Như vậy có bốn job. Mỗi job dùng image theo phiên bản Node và chạy đúng script test tương ứng. Hãy bảo đảm image tag tồn tại và package script trong `package.json` có tên khớp với các giá trị `TEST_MODE`.

## 4. Hiểu cách GitLab tạo tổ hợp matrix

Trong một mục của `parallel:matrix`, GitLab kết hợp mọi giá trị của các biến thành các tổ hợp. Nếu biến A có hai giá trị, B có ba giá trị và C có hai giá trị, số job được tạo là:

\[
2 \times 3 \times 2 = 12 \text{ job}
\]

Ví dụ:

```yaml
compatibility:
  stage: test
  parallel:
    matrix:
      - OS: [ubuntu, alpine]
        RUNTIME: [node20, node22, node24]
        DATABASE: [postgres]
  script:
    - ./ci/test-compatibility.sh "$OS" "$RUNTIME" "$DATABASE"
```

Matrix này tạo sáu job: hai giá trị `OS` nhân ba giá trị `RUNTIME` nhân một giá trị `DATABASE`.

Một matrix có thể chứa nhiều mục dạng map. Mỗi mục tạo một nhóm tổ hợp riêng; các job từ các mục được cộng lại, không tạo tích Descartes giữa các mục khác nhau:

```yaml
test_components:
  stage: test
  parallel:
    matrix:
      - COMPONENT: [payment, catalog]
        REGION: [ap-southeast-1, eu-west-1]
      - COMPONENT: [identity]
        REGION: [ap-southeast-1]
  script:
    - ./ci/test-component.sh "$COMPONENT" "$REGION"
```

Mục đầu tạo bốn job; mục thứ hai tạo một job. Tổng cộng năm job. Cách viết này hữu ích khi không phải mọi component đều cần chạy trên cùng một tập môi trường.

GitLab giới hạn số tổ hợp matrix tối đa 200 job cho một job định nghĩa. Hãy tính số tổ hợp trước khi mở rộng matrix, vì một thay đổi nhỏ như thêm phiên bản runtime hoặc region có thể làm số job tăng nhanh.

## 5. Phân biệt `parallel` số nguyên và `parallel:matrix`

| Khía cạnh | `parallel: N` | `parallel:matrix` |
| --- | --- | --- |
| Mục tiêu | Tạo N bản chạy của cùng một job | Tạo job cho các tổ hợp biến |
| Cấu hình khác biệt | Thường dùng `CI_NODE_INDEX` và `CI_NODE_TOTAL` để chia dữ liệu | Mỗi job nhận các giá trị biến matrix riêng |
| Trường hợp phù hợp | Chia test suite, xử lý batch, phân tích dữ liệu theo shard | Kiểm tra nhiều phiên bản runtime, OS, database hoặc component |
| Phân chia công việc | Script/công cụ phải tự chia | Job thường chọn hành vi theo biến tổ hợp |
| Số lượng job | Số nguyên từ 2 đến 200 | Số tổ hợp matrix tối đa 200 |

Hai cách này là hai dạng cấu hình của keyword `parallel`. Không khai báo đồng thời một số nguyên và một map `matrix` trong cùng thuộc tính `parallel`.

## 6. Tên job và biến môi trường được tạo

GitLab tạo tên riêng cho các job parallel để phân biệt từng bản chạy. Với `parallel` số nguyên, tên job thường được hiển thị kèm chỉ số; với matrix, tên job chứa các giá trị của tổ hợp. Tên được tạo từ giá trị matrix nên cần giữ ngắn và duy nhất.

Không nên dùng các giá trị matrix quá dài hoặc có nội dung không phù hợp để đưa vào tên job. Các tổ hợp tạo ra tên trùng có thể khiến job bị ghi đè hoặc cấu hình khó tham chiếu. Nếu cần dùng `needs` để tham chiếu một job matrix cụ thể, hãy kiểm tra giới hạn tên job và cú pháp `needs:parallel:matrix` của phiên bản GitLab đang chạy.

Các biến matrix chỉ có phạm vi job tương ứng. Ví dụ, `NODE_VERSION` trong job `test_node_matrix` không tự động trở thành biến cho job khác trong pipeline. Nếu job downstream cần một giá trị, hãy truyền qua artifact/dotenv report, khai báo biến ở phạm vi phù hợp hoặc dùng cơ chế phụ thuộc được hỗ trợ.

## 7. Giới hạn thực tế: parallel không đảm bảo chạy cùng lúc

Khi GitLab tạo nhiều job, Runner sẽ nhận chúng theo năng lực và giới hạn concurrency. Nếu project chỉ có một Runner với concurrency bằng 1, bốn job parallel vẫn có thể chạy lần lượt. Việc tạo nhiều job giúp hệ thống có khả năng phân phối tải; thời gian thực tế phụ thuộc số Runner, số slot, giới hạn project/group/instance và tài nguyên của từng máy.

Trước khi tăng số lượng job, hãy xem xét:

- Số Runner online và số job mà chúng có thể xử lý đồng thời.
- `concurrent` và `limit` trong cấu hình GitLab Runner.
- Giới hạn pipeline/job concurrency ở cấp GitLab hoặc project.
- CPU, RAM, disk I/O và network của Runner.
- Tài nguyên dùng chung như database test, registry, API hoặc dịch vụ bên ngoài.
- Thời gian khởi động container và cài dependency trong từng job.

Nếu tăng từ 4 lên 20 job nhưng Runner chỉ có 4 slot, pipeline có thể không nhanh hơn đáng kể. Việc tạo quá nhiều job còn làm tăng chi phí tạo container, tải dependency, ghi log và upload artifact.

## 8. Lưu ý artifact và report trong job parallel

Các job parallel thường dùng cùng định nghĩa `artifacts:paths`. Nếu tất cả job ghi vào cùng tên file hoặc cùng đường dẫn khi artifact được tải về, kết quả có thể ghi đè lẫn nhau. Hãy tạo đường dẫn hoặc tên file riêng theo `CI_NODE_INDEX` hoặc biến matrix.

Ví dụ với shard test:

```yaml
parallel_tests:
  stage: test
  image: node:22-alpine
  parallel: 4
  script:
    - npm ci
    - mkdir -p reports
    - npx jest --shard="${CI_NODE_INDEX}/${CI_NODE_TOTAL}" --reporters=default --reporters=jest-junit
    - mv junit.xml "reports/junit-${CI_NODE_INDEX}.xml"
  artifacts:
    when: always
    name: "test-shard-${CI_NODE_INDEX}"
    reports:
      junit: reports/junit-*.xml
    paths:
      - reports/junit-*.xml
    expire_in: 1 week
```

Ví dụ giả định cấu hình `jest-junit` xuất file `junit.xml` trong thư mục làm việc. Nếu công cụ xuất file ở đường dẫn khác, hãy điều chỉnh lệnh `mv`. Mỗi shard lưu report với tên riêng, giúp tránh việc nhiều job ghi cùng một đường dẫn khi artifact được tổng hợp hoặc tải về.

Với matrix, dùng giá trị biến để tạo tên đầu ra duy nhất, ví dụ `reports/${OS}-${RUNTIME}.xml`. Không đưa giá trị tùy ý từ input không tin cậy vào đường dẫn file nếu chưa kiểm tra và chuẩn hóa.

## 9. Chia công việc trong monorepo bằng matrix

Trong monorepo, mỗi component có thể cần cùng một bộ kiểm thử nhưng chạy riêng. Matrix giúp định nghĩa một job chung và cung cấp tên component cho từng lần chạy:

```yaml
component_tests:
  stage: test
  image: node:22-alpine
  parallel:
    matrix:
      - COMPONENT: [payment, catalog, identity]
  script:
    - npm ci
    - ./scripts/test-component.sh "$COMPONENT"
  artifacts:
    when: always
    name: "${COMPONENT}-${CI_PIPELINE_ID}"
    paths:
      - "reports/${COMPONENT}/"
    expire_in: 7 days
```

Job được tạo cho `payment`, `catalog` và `identity`. Script chỉ chạy test của component tương ứng. Mỗi component cần ghi báo cáo vào thư mục riêng để artifact không xung đột.

Có thể kết hợp `rules:changes` để chỉ tạo các job khi monorepo có thay đổi liên quan. Tuy nhiên, cần thiết kế cẩn thận vì `rules` được đánh giá khi GitLab tạo pipeline; việc matrix mở rộng số job không tự xác định file nào thay đổi. Với yêu cầu chỉ chạy một tập con component, có thể dùng dynamic child pipeline hoặc cấu hình matrix có điều kiện phù hợp với kiến trúc pipeline.

## 10. Ma trận kiểm thử nhiều phiên bản và môi trường

Một trường hợp khác là kiểm tra thư viện trên nhiều runtime và database. Ví dụ:

```yaml
integration_matrix:
  stage: test
  image: "maven:3.9-eclipse-temurin-${JDK_VERSION}"
  services:
    - name: "postgres:${POSTGRES_VERSION}-alpine"
      alias: db
      variables:
        HEALTHCHECK_TCP_PORT: "5432"
  parallel:
    matrix:
      - JDK_VERSION: ["17", "21"]
        POSTGRES_VERSION: ["15", "16"]
  script:
    - ./mvnw --batch-mode verify
```

Matrix tạo bốn tổ hợp JDK/PostgreSQL. GitLab thay các biến matrix vào cấu hình job, image và service để mỗi job kiểm thử một tổ hợp. Cần bảo đảm các tag image tồn tại, Runner hỗ trợ Docker executor và job có readiness check ở cấp ứng dụng nếu database cần thời gian khởi tạo.

Không nên mở rộng ma trận quá lớn nếu dự án chỉ cần kiểm tra các tổ hợp được hỗ trợ. Hãy xác định ma trận tương thích chính thức, ví dụ JDK 17/21 với PostgreSQL 15/16, rồi chỉ chạy các tổ hợp đó. Các phiên bản không được hỗ trợ không cần trở thành job bắt buộc.

## 11. Quản lý lỗi, retry và tổng hợp kết quả

Các job parallel là các job độc lập. Nếu một shard thất bại, các shard khác vẫn có thể tiếp tục; pipeline chỉ hoàn tất sau khi các job cần thiết kết thúc. Khi một job thất bại, hãy xem log của đúng shard và xác định lỗi có phải do test, môi trường, dịch vụ dùng chung hay phân chia dữ liệu.

Không dùng `allow_failure: true` để che lỗi shard bắt buộc. Nếu một số tổ hợp matrix chỉ mang tính tham khảo hoặc thử nghiệm, hãy đánh dấu rõ vai trò của chúng và tách khỏi quality gate bắt buộc.

Retry có thể hữu ích với lỗi hạ tầng tạm thời, nhưng không nên tự động chạy lại vô hạn để che flaky test. Hãy phân biệt:

- Lỗi test có thể tái hiện: sửa mã hoặc test.
- Lỗi môi trường tạm thời: retry có giới hạn và ghi nhận nguyên nhân.
- Lỗi shard do phân chia sai: sửa thuật toán sharding để bảo đảm test được phân bổ đúng.
- Lỗi thiếu artifact/report: kiểm tra đường dẫn đầu ra và bước upload.

Nếu cần tổng hợp kết quả từ nhiều shard, dùng report có định dạng được GitLab hỗ trợ như JUnit hoặc tạo job tổng hợp tải các artifact cần thiết. Mỗi shard cần có tên file riêng; job tổng hợp phải nhận đúng tất cả artifact mà nó cần.

## 12. Cách ước lượng số job phù hợp

Giả sử test suite mất 40 phút khi chạy tuần tự. Nếu chia thành 4 shard cân bằng và có ít nhất 4 slot Runner, thời gian test lý thuyết có thể gần 10 phút, chưa tính overhead. Nếu shard dài nhất mất 14 phút, thời gian hoàn thành tối thiểu sẽ bị chi phối bởi shard đó.

Có thể ước lượng gần đúng:

\[
T_{pipeline} \approx \max(T_1, T_2, \ldots, T_N) + T_{overhead}
\]

Trong đó `T_i` là thời gian chạy của shard thứ `i`, còn `T_overhead` gồm thời gian chờ Runner, khởi động container, cài dependency và upload artifact. Công thức này giả định các shard có thể chạy đồng thời; nếu số slot Runner ít hơn số shard, cần tính thêm thời gian xếp hàng.

Hãy đo thời gian thực tế của từng job rồi điều chỉnh số shard. Tăng số job có ích khi giảm được thời gian chờ mà không làm hệ thống dùng chung quá tải.

## 13. Lỗi thường gặp khi dùng parallel và matrix

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Pipeline có nhiều job nhưng test chạy trùng | Script không sử dụng chỉ số shard hoặc không chia tập test | Dùng `CI_NODE_INDEX`/`CI_NODE_TOTAL` hoặc sharding của framework |
| Một số test không chạy | Thuật toán phân chia bỏ sót file hoặc filter không bao phủ toàn bộ test | Kiểm tra tổng số test của các shard và đối chiếu với chạy tuần tự |
| Một shard lâu hơn nhiều shard khác | Test duration không cân bằng | Dùng duration history hoặc chia lại nhóm test |
| Job matrix dùng sai phiên bản runtime | Biến matrix không được thay đúng trong image/service hoặc tag không tồn tại | Kiểm tra tên biến, cú pháp và log pull image |
| Số job tăng vượt dự kiến | Tích Descartes tạo nhiều tổ hợp | Tính số giá trị từng trục trước khi chạy; giữ dưới giới hạn 200 |
| Artifact bị ghi đè | Các job ghi cùng đường dẫn/tên file | Đưa index hoặc biến matrix vào tên file và thư mục |
| Pipeline không nhanh hơn | Runner không đủ concurrency hoặc job bị giới hạn tài nguyên | Kiểm tra slot Runner, queue, CPU/RAM và overhead |
| Database test quá tải | Nhiều shard cùng kết nối một service hoặc môi trường dùng chung | Dùng service riêng cho từng job, giảm parallel hoặc cấp tài nguyên phù hợp |
| Một tổ hợp không được hỗ trợ làm pipeline thất bại | Matrix chứa phiên bản không nằm trong ma trận tương thích chính thức | Chỉ khai báo các tổ hợp cần kiểm tra; phân biệt job bắt buộc và advisory |

## 14. Tình huống tự kiểm tra

**Tình huống 1:** Một job khai báo `parallel: 4`. Biến nào cho biết đây là job thứ mấy và tổng số job trong nhóm?

**Trả lời:** `CI_NODE_INDEX` cho biết chỉ số job, bắt đầu từ 1; `CI_NODE_TOTAL` cho biết tổng số job, ở đây là 4.

**Tình huống 2:** Job khai báo `parallel: 5` nhưng script chạy toàn bộ test suite mà không dùng biến shard. Pipeline có thực sự chia test không?

**Trả lời:** Không. GitLab tạo năm bản job, nhưng mỗi bản có thể chạy cùng toàn bộ test. Script hoặc framework phải phân chia test dựa trên index/total.

**Tình huống 3:** Matrix có `OS` gồm 2 giá trị, `JDK` gồm 3 giá trị và `DATABASE` gồm 2 giá trị trong cùng một mục. Có bao nhiêu job được tạo?

**Trả lời:** Có `2 × 3 × 2 = 12` tổ hợp, tương ứng 12 job.

**Tình huống 4:** Bốn shard cùng upload file `reports/junit.xml`. Điều gì có thể xảy ra khi tải hoặc tổng hợp artifact?

**Trả lời:** Các file cùng đường dẫn có thể ghi đè nhau hoặc khó xác định report thuộc shard nào. Hãy dùng tên riêng như `junit-${CI_NODE_INDEX}.xml`.

**Tình huống 5:** Tăng parallel từ 4 lên 16 nhưng Runner chỉ có 4 slot. Vì sao thời gian pipeline có thể không giảm?

**Trả lời:** Các job vượt quá số slot phải chờ trong queue; ngoài ra còn có overhead khởi tạo container, tải dependency và tải tài nguyên dịch vụ dùng chung. Cần đo và điều chỉnh số job theo năng lực Runner.

## Kết luận

`parallel: N` tạo nhiều bản chạy của cùng một job; `CI_NODE_INDEX` và `CI_NODE_TOTAL` giúp script phân chia công việc thành các shard. `parallel:matrix` tạo job theo các tổ hợp biến để kiểm thử nhiều runtime, hệ điều hành, database hoặc component. Cả hai cơ chế đều chỉ tạo và lập lịch job; việc chia dữ liệu, tránh trùng lặp, đặt tên artifact và tổng hợp kết quả vẫn cần được thiết kế rõ ràng. Hãy chọn số job theo thời gian thực tế và năng lực Runner để đạt lợi ích song song mà không làm quá tải hệ thống.
