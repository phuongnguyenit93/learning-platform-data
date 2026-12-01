# Phân phối kiểm thử song song và hợp nhất báo cáo

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Khi bộ kiểm thử lớn dần, chạy toàn bộ test trong một job có thể kéo dài thời gian phản hồi. GitLab cho phép tạo nhiều instance của cùng một job bằng `parallel`, để các phần kiểm thử được thực thi đồng thời trên các runner. Mỗi phần có thể tạo báo cáo riêng, sau đó GitLab tổng hợp kết quả để hiển thị trong pipeline và merge request.

Bài học này hướng dẫn cách chia test suite thành các shard, thu thập JUnit XML riêng cho từng shard và hợp nhất kết quả. Sau bài học, người học có thể:

- Phân biệt chạy song song theo shard với chạy ma trận môi trường bằng `parallel:matrix`.
- Dùng `CI_NODE_INDEX` và `CI_NODE_TOTAL` để phân phối test suite.
- Chọn chiến lược chia test cân bằng và có tính lặp lại.
- Tạo JUnit XML riêng cho từng job song song.
- Cấu hình `artifacts:reports:junit` để GitLab thu thập báo cáo từ nhiều job.
- Tránh ghi đè artifact khi một job downstream cần tải kết quả từ tất cả shard.
- Phân biệt GitLab tổng hợp báo cáo trong giao diện với việc ghép file XML vật lý.
- Xử lý shard thất bại, báo cáo thiếu, test trùng lặp và giới hạn kích thước.

## 1. Vì sao cần phân phối kiểm thử?

Một bộ kiểm thử có thể chứa hàng trăm hoặc hàng nghìn test. Khi chạy tuần tự trong một job, thời gian phản hồi tăng theo tổng thời gian thực thi của tất cả test. Nếu các test độc lập, có thể chia chúng thành nhiều nhóm và chạy cùng lúc.

Ví dụ, một bộ test mất 40 phút khi chạy tuần tự. Nếu chia đều thành bốn shard và có đủ runner, mỗi shard có thể mất khoảng 10 phút. Thời gian thực tế còn phụ thuộc thời gian khởi tạo môi trường, tải dependency, độ cân bằng giữa các nhóm và khả năng cấp runner.

GitLab có hai cơ chế thường dùng:

| Cơ chế | Mục tiêu | Cách hoạt động |
| --- | --- | --- |
| `parallel` | Chia một bộ công việc thành nhiều instance giống nhau | Tạo N bản sao của cùng job; script dùng chỉ số shard để chạy một phần test suite. |
| `parallel:matrix` | Kiểm thử nhiều tổ hợp cấu hình | Tạo các job với các giá trị biến khác nhau, ví dụ JDK 17/21 hoặc PostgreSQL/MySQL. |

`parallel` không tự chia test. Nếu script của mọi instance vẫn chạy toàn bộ test suite, GitLab sẽ chạy lặp lại toàn bộ suite N lần. Muốn tăng tốc, script hoặc test framework phải nhận thông tin shard và chỉ chạy phần test được phân công.

## 2. GitLab tạo các job song song như thế nào?

Khai báo `parallel` bằng một số nguyên:

```yaml
test:
  stage: test
  parallel: 4
  script:
    - ./ci/run-tests.sh
```

GitLab tạo bốn job có tên lần lượt `test 1/4`, `test 2/4`, `test 3/4` và `test 4/4`. Mỗi instance nhận hai biến predefined:

- `CI_NODE_INDEX`: chỉ số của instance, bắt đầu từ 1.
- `CI_NODE_TOTAL`: tổng số instance được tạo cho job.

Với ví dụ trên, các cặp giá trị lần lượt là `(1, 4)`, `(2, 4)`, `(3, 4)` và `(4, 4)`. Script có thể dùng hai giá trị này để quyết định test nào thuộc shard hiện tại.

```mermaid
flowchart TD
    A[Job test, parallel: 4] --> B[Shard 1/4]
    A --> C[Shard 2/4]
    A --> D[Shard 3/4]
    A --> E[Shard 4/4]
    B --> F[JUnit report 1]
    C --> G[JUnit report 2]
    D --> H[JUnit report 3]
    E --> I[JUnit report 4]
    F --> J[GitLab Test summary]
    G --> J
    H --> J
    I --> J
```

Các job chỉ thực sự chạy đồng thời khi có đủ runner slot. Nếu pipeline tạo bốn shard nhưng chỉ có hai slot, hai job còn lại chờ ở trạng thái pending cho đến khi có tài nguyên. Giá trị `parallel` được GitLab hỗ trợ từ 1 đến 200, nhưng số shard nên dựa trên dung lượng runner và thời gian thực thi thực tế.

## 3. Chia test suite thành các shard

Phân phối test là trách nhiệm của test framework hoặc script điều phối. Có một số chiến lược phổ biến:

| Chiến lược | Cách chia | Ưu điểm | Điểm cần chú ý |
| --- | --- | --- | --- |
| Chia theo số lượng | Sắp xếp danh sách test rồi chia đều số lượng cho từng shard. | Dễ triển khai và dễ kiểm tra. | Test có thời gian chạy khác nhau khiến một shard có thể lâu hơn nhiều. |
| Chia theo thời lượng | Dùng lịch sử thời gian chạy để phân test sao cho tổng thời lượng các shard gần nhau. | Giảm thời gian chờ shard cuối cùng. | Cần cập nhật dữ liệu thời lượng và xử lý test mới. |
| Chia theo hash | Tính hash ổn định từ tên test/class rồi lấy phần dư theo số shard. | Không cần lưu danh sách phân công thủ công. | Thay đổi số shard có thể làm nhiều test chuyển shard. |
| Sharding do framework hỗ trợ | Dùng tính năng phân phối tích hợp của công cụ kiểm thử. | Ít phải tự viết logic. | Cần kiểm tra cách framework đánh số shard và xuất báo cáo. |

Một cách gọi script tổng quát:

```yaml
test_shard:
  stage: test
  parallel: 4
  script:
    - mkdir -p reports
    - ./ci/run-test-shard.sh --index "$CI_NODE_INDEX" --total "$CI_NODE_TOTAL" --junit "reports/junit-${CI_NODE_INDEX}.xml"
```

Script `run-test-shard.sh` là phần của repository. Nó cần:

1. Thu thập danh sách test có thể chạy.
2. Phân test vào các shard theo chiến lược đã chọn.
3. Chỉ thực thi test thuộc shard hiện tại.
4. Ghi JUnit XML vào đúng đường dẫn được truyền qua `--junit`.
5. Trả mã thoát khác 0 nếu có test thất bại, để job phản ánh đúng kết quả.

Không nên chỉ dùng `CI_NODE_INDEX` để tạo tên file mà không phân chia test. Tên report khác nhau không làm cho nội dung test tự động được chia.

## 4. Bảo đảm phân phối ổn định và không bỏ sót test

Một chiến lược sharding tốt cần bảo đảm mỗi test được thực thi đúng một lần trong một lượt kiểm thử đầy đủ. Nếu test xuất hiện ở hai shard, báo cáo có thể đếm trùng. Nếu không shard nào nhận một test, pipeline có thể xanh dù test đó chưa chạy.

Với cách chia theo hash, một nguyên tắc khái niệm là:

```text
shard_index = hash(test_identifier) modulo shard_total
```

Sau đó chuyển chỉ số từ hệ 0-based sang hệ 1-based để so sánh với `CI_NODE_INDEX`. Nên dùng hash ổn định, không dùng hàm hash có kết quả thay đổi ngẫu nhiên giữa các tiến trình. Nếu dùng dữ liệu thời lượng, cần có bước kiểm tra rằng tất cả test trong manifest đều được phân vào một shard.

Các kiểm tra hữu ích:

- Tổng số test được phân công bằng tổng số test dự kiến.
- Không có test identifier xuất hiện ở nhiều shard.
- Không có test nào bị bỏ khỏi manifest.
- Test có tên duy nhất trong báo cáo hoặc có định danh suite/class rõ ràng.
- Thay đổi số shard không làm mất test.
- Khi một shard thất bại, pipeline thể hiện trạng thái thất bại dù các shard khác thành công.

Với test phụ thuộc dữ liệu dùng chung, cần cô lập dữ liệu theo shard. Ví dụ, tạo schema hoặc database riêng có hậu tố `CI_NODE_INDEX`, dùng port riêng hoặc namespace riêng cho mỗi shard. Nếu các shard ghi cùng một record, xóa cùng một thư mục hoặc dùng chung tài khoản có trạng thái thay đổi, kết quả có thể chập chờn và khó tái hiện.

## 5. Xuất JUnit XML riêng cho từng shard

GitLab dùng định dạng JUnit XML để hiển thị test results trong merge request và trang chi tiết pipeline. Mỗi shard nên ghi báo cáo riêng, có tên file chứa chỉ số shard:

```yaml
test_shard:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  parallel: 4
  script:
    - mkdir -p reports
    - ./ci/run-test-shard.sh --index "$CI_NODE_INDEX" --total "$CI_NODE_TOTAL" --junit "reports/junit-${CI_NODE_INDEX}.xml"
  artifacts:
    when: always
    expire_in: 1 week
    reports:
      junit: "reports/junit-*.xml"
    paths:
      - reports/
```

Trong ví dụ:

- Mỗi instance tạo một file như `reports/junit-1.xml` hoặc `reports/junit-4.xml`.
- `artifacts:reports:junit` yêu cầu GitLab phân tích JUnit XML.
- Pattern `reports/junit-*.xml` khớp file report được tạo trong job hiện tại.
- `artifacts:paths` giúp người dùng duyệt hoặc tải file báo cáo như artifact thông thường.
- `when: always` áp dụng cho artifact thông thường trong `paths`, để lưu file khi test job thất bại nếu job vẫn hoàn tất bước upload. Report được khai báo trong `artifacts:reports` vốn được tải lên bất kể kết quả job.
- `expire_in` xác định thời hạn lưu report artifact; chọn thời hạn đủ dài để review và điều tra.

Đường dẫn trong `reports:junit` phải trỏ tới file XML, không phải chỉ tới thư mục. Có thể dùng một filename, glob pattern hoặc danh sách file. GitLab không chấp nhận khai báo một thư mục chung thay cho đường dẫn file.

## 6. GitLab hợp nhất kết quả báo cáo như thế nào?

Khi nhiều job trong cùng pipeline công bố `artifacts:reports:junit`, GitLab thu thập các báo cáo và hiển thị kết quả tổng hợp trong:

- Test summary của merge request.
- Tab Tests trong trang chi tiết pipeline.

Vì vậy, nếu mục tiêu chỉ là xem kết quả của tất cả shard trong giao diện GitLab, thông thường không cần tạo thêm một job để nối các file XML thành một file duy nhất. Mỗi shard công bố report riêng là đủ để GitLab thu thập kết quả từ nhiều job.

Điều này cũng giúp điều tra lỗi theo shard: có thể xem job nào thất bại, mở log của job đó và truy cập report tương ứng. Các report được tải lên bất kể job thành công hay thất bại, miễn là file đã được tạo và runner hoàn tất thao tác upload.

JUnit report không tự quyết định trạng thái thành công/thất bại của job. Script kiểm thử phải trả mã thoát khác 0 khi test thất bại. Report phục vụ hiển thị và phân tích; exit code của script điều khiển trạng thái job.

## 7. Phân biệt tổng hợp trong GitLab với ghép file XML

Hai nhu cầu thường bị nhầm lẫn:

| Nhu cầu | Cách thực hiện |
| --- | --- |
| Xem tất cả kết quả test từ các shard trong GitLab | Mỗi shard khai báo `artifacts:reports:junit`; GitLab thu thập các report trong pipeline. |
| Tạo một file XML tổng hợp để gửi sang hệ thống khác | Tải các file từ shard, dùng công cụ merge JUnit tương thích rồi lưu file kết quả thành artifact. |
| Lưu bản sao tất cả report gốc để tải xuống | Dùng job collector tải artifact của mọi shard và đóng gói các file gốc. |

Không nên tạo thêm một report JUnit tổng hợp rồi công bố cùng toàn bộ report gốc nếu không cần thiết, vì cùng test case có thể xuất hiện nhiều lần trong các báo cáo được GitLab xử lý. Nếu cần file tổng hợp vật lý, hãy xác định rõ hệ thống tiêu thụ và tránh gửi lặp cùng dữ liệu vào giao diện GitLab.

## 8. Thu thập artifact từ tất cả shard bằng needs

Một job downstream có thể khai báo `needs` tới job gốc có `parallel`. Khi đó, dependency mặc định bao gồm tất cả instance được tạo bởi `parallel`, và GitLab tải artifact từ các instance đó. Điều này hữu ích nếu cần đóng gói các báo cáo gốc hoặc tạo một báo cáo ngoài GitLab.

Ví dụ job test đã tạo file riêng `reports/junit-1.xml` đến `reports/junit-4.xml`. Job collector:

```yaml
collect_test_reports:
  stage: report
  image: alpine:3.20
  needs:
    - job: test_shard
      artifacts: true
  script:
    - mkdir -p collected
    - cp reports/junit-*.xml collected/
    - tar -czf junit-shards.tar.gz -C collected .
  artifacts:
    paths:
      - junit-shards.tar.gz
    expire_in: 1 week
```

Job `collect_test_reports` chờ tất cả instance của `test_shard` và tải artifact từ từng instance. Vì mỗi shard tạo tên file khác nhau, các report không ghi đè lẫn nhau trong workspace của collector.

Nếu tất cả shard cần tạo file cùng tên như `reports/junit.xml`, khi collector tải nhiều artifact, các file trùng đường dẫn có thể ghi đè nhau và chỉ còn một file được lưu. Vì vậy, luôn đưa `CI_NODE_INDEX` hoặc một định danh duy nhất vào đường dẫn report và file output khác.

Ví dụ collector trên chạy theo luồng thành công mặc định. Nếu muốn thu thập các file từ shard thất bại, cần thiết kế điều kiện chạy collector và kiểm tra sự hiện diện của từng file; GitLab vẫn có thể hiển thị các JUnit report do shard đã upload mà không cần collector chạy thành công.

## 9. `parallel:matrix` dùng cho ma trận kiểm thử

`parallel:matrix` tạo nhiều job với các giá trị biến khác nhau. Nó phù hợp khi muốn kiểm tra tương thích giữa nhiều phiên bản runtime, hệ điều hành hoặc dịch vụ phụ trợ.

Ví dụ kiểm thử ứng dụng với hai phiên bản JDK và hai loại database:

```yaml
compatibility_test:
  stage: test
  parallel:
    matrix:
      - JDK_VERSION: ["17", "21"]
        DATABASE: ["postgres", "mysql"]
  script:
    - ./ci/run-compatibility-tests.sh "$JDK_VERSION" "$DATABASE"
```

GitLab tạo bốn tổ hợp:

- JDK 17 với PostgreSQL.
- JDK 17 với MySQL.
- JDK 21 với PostgreSQL.
- JDK 21 với MySQL.

Mỗi job chạy cùng script nhưng nhận giá trị biến khác nhau. Script hoặc image/runner phải thực sự chọn đúng JDK và database tương ứng. Ma trận không tự cài hoặc khởi động dịch vụ nếu cấu hình job chưa làm điều đó.

Nếu muốn vừa chia test suite vừa kiểm thử nhiều môi trường, cần thiết kế ma trận và sharding cẩn thận để tránh tạo quá nhiều job. Ví dụ 4 môi trường nhân với 5 shard sẽ tạo 20 job. Tính toán số job và năng lực runner trước khi mở rộng.

## 10. Phân phối công việc và năng lực runner

Tăng số shard không luôn làm pipeline nhanh hơn. Thời gian hoàn tất phụ thuộc vào số runner slot, tài nguyên CPU/RAM, thời gian tải dependency và shard lâu nhất.

Một cách ước lượng ban đầu:

```text
Số shard cần chạy đồng thời <= Số runner slot dành cho pipeline
```

Nếu tạo 12 shard nhưng chỉ có 4 runner slot, các job sẽ chạy thành nhiều đợt. Nếu mỗi job lại tốn thời gian khởi tạo môi trường đáng kể, việc tăng shard có thể không đem lại lợi ích.

Hãy theo dõi:

- Queue time của từng shard.
- Thời gian thực thi của từng shard.
- Shard có thời gian lâu nhất (straggler).
- CPU, RAM và thời gian khởi tạo container.
- Thời gian tải dependency và tải artifact.
- Tổng thời gian thực thi cộng dồn so với thời gian pipeline thực tế.

Nếu một shard dài hơn hẳn các shard còn lại, hãy cân bằng lại test theo thời lượng thay vì chỉ chia đều số lượng. Nếu queue time lớn, có thể runner đang thiếu năng lực; thêm shard chỉ làm tăng số job chờ.

## 11. Bảo đảm báo cáo không bị ghi đè và không trùng test

Khi dùng `needs` với một job `parallel`, GitLab tải artifact từ tất cả instance theo mặc định. Nếu các artifact có file cùng tên và cùng đường dẫn, chúng có thể ghi đè lẫn nhau khi tải. Hãy thiết kế output duy nhất cho mỗi shard:

```text
reports/
├── junit-1.xml
├── junit-2.xml
├── junit-3.xml
└── junit-4.xml
```

Ngoài việc tránh ghi đè file, cần tránh trùng test case giữa các shard. GitLab có thể bỏ qua các test trùng tên trong kết quả hiển thị; chỉ test đầu tiên được sử dụng khi gặp duplicate test names. Vì vậy:

- Đảm bảo test suite được phân hoạch không giao nhau.
- Dùng tên suite/class và test case có định danh rõ ràng.
- Kiểm tra danh sách test được thực thi ở từng shard.
- Không chạy lại toàn bộ suite trên mọi shard nếu mục tiêu là phân phối.
- Nếu một test được retry, phân biệt lần retry với test case độc lập trong báo cáo theo khả năng của framework.

## 12. Giới hạn và yêu cầu của JUnit report

GitLab yêu cầu report dùng JUnit XML và file có phần mở rộng `.xml`. Một số giới hạn quan trọng:

- Mỗi file JUnit phải nhỏ hơn 30 MB.
- Tổng dung lượng tất cả file JUnit trong một job phải dưới 100 MB.
- GitLab chỉ phân tích một tập con của cấu trúc JUnit XML; cần dùng định dạng mà GitLab hỗ trợ.
- File không khớp pattern hoặc không được tạo sẽ gây cảnh báo `no matching files` và report không xuất hiện.
- Report artifact có thời hạn lưu; sau khi hết hạn, test summary có thể không còn dữ liệu để hiển thị.

Nếu một shard tạo report quá lớn, có thể chia nhỏ file XML, giảm nội dung `system-out`/`system-err`, hoặc xuất báo cáo gọn hơn. Nếu tổng file của một job vượt giới hạn, cân nhắc phân phối test thành nhiều shard hợp lý hơn.

Khi thêm `artifacts:paths` để duyệt report file, GitLab lưu file theo cơ chế artifact thông thường bên cạnh report artifact. Chỉ thêm `paths` khi cần tải hoặc kiểm tra file trực tiếp; nếu không, `artifacts:reports:junit` đã đủ để GitLab phân tích.

## 13. Ví dụ pipeline hoàn chỉnh: shard, báo cáo và collector

Ví dụ sau phân phối test thành bốn shard, công bố JUnit report từ từng shard và có một job tùy chọn để đóng gói các file báo cáo gốc:

```yaml
stages:
  - test
  - report

test_shard:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  parallel: 4
  script:
    - mkdir -p reports
    - ./ci/run-test-shard.sh --index "$CI_NODE_INDEX" --total "$CI_NODE_TOTAL" --junit "reports/junit-${CI_NODE_INDEX}.xml"
  artifacts:
    when: always
    expire_in: 1 week
    reports:
      junit: "reports/junit-*.xml"
    paths:
      - reports/

collect_test_reports:
  stage: report
  image: alpine:3.20
  needs:
    - job: test_shard
      artifacts: true
  script:
    - mkdir -p collected
    - cp reports/junit-*.xml collected/
    - tar -czf junit-shards.tar.gz -C collected .
  artifacts:
    paths:
      - junit-shards.tar.gz
    expire_in: 1 week
```

Luồng xử lý:

1. GitLab tạo bốn instance của `test_shard`.
2. Mỗi instance nhận chỉ số shard và tổng số shard.
3. Script chạy phần test được phân công và tạo một file JUnit XML riêng.
4. GitLab nhận report từ từng job và tổng hợp kết quả trong giao diện pipeline/merge request.
5. `collect_test_reports` chờ tất cả shard và tải artifact của chúng.
6. Collector đóng gói các file XML gốc thành một archive để tải xuống hoặc chuyển cho công cụ ngoài.

Collector ở ví dụ là bước bổ sung, không phải điều kiện để GitLab hiển thị Test summary. Nếu chỉ cần xem kết quả trong GitLab, có thể bỏ job collector. Nếu cần collector chạy ngay cả khi shard thất bại, hãy thiết kế `when` phù hợp và xử lý trường hợp một số shard không tạo được file report.

## 14. Troubleshooting khi phân phối và hợp nhất báo cáo

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Thời gian test không giảm | Mọi shard vẫn chạy toàn bộ suite hoặc runner không đủ slot. | Kiểm tra logic sharding và số runner concurrency. |
| Một shard chạy lâu hơn hẳn | Test được chia không đều theo thời lượng. | Dùng lịch sử thời gian hoặc chiến lược cân bằng shard. |
| GitLab không hiển thị Test summary | Thiếu `reports:junit`, sai path hoặc XML không hợp lệ. | Kiểm tra log `no matching files`, tên file và cấu trúc XML. |
| Báo cáo chỉ có kết quả một shard | Các shard tạo file cùng đường dẫn và bị ghi đè trong collector. | Đặt tên file chứa `CI_NODE_INDEX`. |
| Test xuất hiện trùng lặp | Các shard có tập test giao nhau hoặc report chứa tên test trùng. | Kiểm tra manifest phân phối và định danh test. |
| Một số test không xuất hiện | Test bị bỏ khỏi shard hoặc report vượt giới hạn. | So sánh danh sách test với XML; kiểm tra kích thước từng file và tổng file. |
| Collector không chạy | Job test thất bại theo luồng `on_success` mặc định hoặc dependency không được tạo. | Kiểm tra `when`, `rules`, trạng thái shard và `needs`. |
| Collector tải thiếu file | Shard không tạo report, path sai hoặc artifact hết hạn. | Xác minh từng job, `artifacts:paths` và thời hạn lưu. |
| Pipeline tạo quá nhiều job | Kết hợp nhiều chiều matrix và nhiều shard. | Tính số tổ hợp trước, giảm matrix hoặc shard không cần thiết. |

Khi điều tra, hãy kiểm tra lần lượt: GitLab đã tạo đủ instance chưa; mỗi instance có nhận chỉ số riêng không; script có chạy đúng phần test không; XML có được tạo và hợp lệ không; artifact có upload không; và collector có tải đúng artifact từ mọi instance không.

## 15. Nguyên tắc phân phối kiểm thử và hợp nhất báo cáo

- Dùng `parallel` để tạo shard và bảo đảm script thực sự chia test suite.
- Dùng `CI_NODE_INDEX` và `CI_NODE_TOTAL` để xác định phần việc của từng shard.
- Chọn chiến lược phân phối ổn định, không bỏ sót và không chạy trùng test.
- Cô lập dữ liệu, port, schema và tài nguyên dùng chung theo shard.
- Tạo JUnit XML riêng cho mỗi shard, có tên file chứa chỉ số shard.
- Khai báo `artifacts:reports:junit` bằng đường dẫn file hoặc glob khớp output thực tế.
- Nhớ rằng GitLab tự thu thập report từ nhiều job trong cùng pipeline; không cần job ghép XML chỉ để hiển thị Test summary.
- Dùng `needs` tới job parallel khi cần tải artifact từ tất cả shard; đặt tên file khác nhau để tránh ghi đè.
- Dùng `parallel:matrix` cho kiểm thử nhiều tổ hợp môi trường, không nhầm với sharding.
- Theo dõi queue time, shard lâu nhất và giới hạn dung lượng JUnit report.
- Bảo đảm script trả mã lỗi khi test thất bại; JUnit report không tự làm job failed.

Phân phối kiểm thử đúng cách giúp rút ngắn thời gian phản hồi mà vẫn giữ độ tin cậy của bộ test. Khi mỗi shard có phạm vi rõ ràng, báo cáo riêng và GitLab thu thập đầy đủ, nhóm có thể xem kết quả tổng thể trong pipeline, truy vết lỗi tới shard cụ thể và mở rộng năng lực kiểm thử theo nhu cầu.

## Tài liệu tham khảo

- [GitLab Docs: Parallel and parallel:matrix](https://docs.gitlab.com/ci/yaml/#parallel)
- [GitLab Docs: Unit test reports](https://docs.gitlab.com/ci/testing/unit_test_reports/)
- [GitLab Docs: CI/CD artifacts reports types](https://docs.gitlab.com/ci/yaml/artifacts_reports/)
- [GitLab Docs: Make jobs start earlier with needs](https://docs.gitlab.com/ci/yaml/needs/)
- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
