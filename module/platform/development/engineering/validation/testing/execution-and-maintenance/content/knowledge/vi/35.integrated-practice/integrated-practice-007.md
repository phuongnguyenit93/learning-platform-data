# Thiết lập shard và tổng hợp báo cáo không bỏ sót test

Khi test suite lớn, chạy toàn bộ test trên một worker có thể kéo dài pipeline và làm chậm feedback. Chia suite thành nhiều shard giúp chạy song song, nhưng tạo thêm rủi ro: một test bị gán vào hai shard, một shard không khởi chạy, report không được upload hoặc aggregator cộng trùng retry. Tổng số testcase trong report vẫn có thể trông hợp lý dù một phần test bắt buộc chưa từng chạy.

**Thiết lập shard và tổng hợp báo cáo không bỏ sót test** là quy trình xác định phạm vi test bắt buộc, phân chia test thành các shard có assignment kiểm chứng được, thực thi từng shard, thu thập report và hợp nhất kết quả theo định danh test ổn định. Quy trình phải chứng minh rằng mọi test expected đều được xử lý đúng theo policy, mọi retry được ghi riêng, và mọi missing/duplicate/unexpected result đều được giải thích trước khi pipeline pass.

Bài học này hướng dẫn thực hành từ expected manifest đến CI gate: xác định đơn vị đếm, tạo shard manifest, chọn chiến lược phân vùng, quản lý matrix và retry, chuẩn hóa report từ framework, đối chiếu ID set, xử lý shard thiếu hoặc report lỗi, và lưu evidence để truy vết. Kết quả cuối cùng là một báo cáo tổng hợp có thể trả lời test nào được dự kiến, shard nào sở hữu test đó, attempt nào đã chạy và test nào còn thiếu.

Sau bài học, người học có thể:

- Xác định expected logical test set độc lập với kết quả thực thi.
- Phân biệt test definition, invocation, logical test ID, attempt, shard và matrix.
- Chọn chiến lược chia shard phù hợp với quy mô và thời lượng test.
- Tạo assignment ổn định, không overlap và không bỏ sót.
- Ghi shard manifest để biết test nào thuộc shard nào.
- Thực thi test song song và quản lý timeout, cancellation, retry.
- Chuẩn hóa JUnit XML và report từ các framework khác thành một schema chung.
- Hợp nhất report theo logical test ID mà không đếm retry thành test mới.
- Phát hiện missing, duplicate, unexpected và incomplete test.
- Xử lý shard rỗng, shard mất, report thiếu và artifact upload lỗi.
- Đưa reconciliation vào CI/CD gate và giữ evidence khi pipeline fail.
- Theo dõi shard balance, completion, retry amplification và execution coverage.

## 1. Vì sao cần shard và reconciliation?

Sharding chia một tập test thành các phần nhỏ để chạy đồng thời. Nếu có bốn shard và mỗi shard chạy một phần tư suite, thời gian tổng thể có thể giảm đáng kể khi tài nguyên đủ. Tuy nhiên, parallel execution biến một test run thành nhiều job, process và artifact riêng biệt.

### 1.1. Lợi ích của sharding

- Giảm wall-clock time của suite lớn.
- Tăng khả năng tận dụng runner pool.
- Phân tách unit, integration hoặc browser tests theo tải.
- Giới hạn phạm vi điều tra khi một shard gặp sự cố.
- Có thể phân bổ test chậm và test nhanh cân bằng hơn.

### 1.2. Rủi ro khi chỉ cộng số test

Giả sử expected suite có 400 test. Bốn shard báo lần lượt 100, 100, 100 và 100 testcase record. Tổng count là 400, nhưng shard 2 có thể đã chạy trùng 10 test của shard 1 và bỏ sót 10 test khác. Count vẫn khớp trong khi phạm vi thực tế không đầy đủ.

Một trường hợp khác, một test fail rồi retry pass. Nếu report ghi cả hai attempt, cộng testcase record có thể làm số actual lớn hơn expected. Điều đó không có nghĩa suite đã kiểm tra thêm một test độc lập.

### 1.3. Reconciliation là điều kiện để tin report tổng hợp

Reconciliation đối chiếu expected set với assignment, discovery, started events và terminal outcomes. Nó phải phát hiện:

- Expected test không được gán vào shard.
- Test được gán nhưng không discovery.
- Test được discovery nhưng không bắt đầu.
- Test bắt đầu nhưng không có kết quả cuối.
- Một logical test xuất hiện ở nhiều shard ngoài policy.
- Report bị mất hoặc bị upload hai lần.
- Test chạy ngoài expected scope.
- Retry bị tính thành logical test mới.

### 1.4. Mục tiêu không chỉ là tổng count bằng nhau

Điều kiện quan trọng là tập ID và trạng thái phải khớp với policy. Hai tập có cùng số lượng nhưng khác test ID vẫn là lỗi. Pipeline chỉ nên pass khi có thể giải thích đầy đủ expected scope và mọi kết quả thực thi.

## 2. Thống nhất đơn vị được đếm

Trước khi chia shard, nhóm cần thống nhất một test được định danh và đếm như thế nào.

### 2.1. Test definition

Test definition là khai báo trong source, ví dụ một method hoặc một scenario. Một definition có thể tạo nhiều lần chạy nếu dùng parameterized test, data provider hoặc matrix.

### 2.2. Invocation

Invocation là một lần áp dụng test definition với một bộ tham số cụ thể. Ví dụ một method kiểm tra ngày tháng chạy với locale vi-VN và en-US tạo hai invocation nếu cả hai locale là yêu cầu riêng.

### 2.3. Logical test

Logical test là đơn vị kiểm thử ổn định được đối chiếu giữa expected và actual. Logical test ID phải đại diện cho một behavior với input/matrix dimension xác định.

Ví dụ:

`checkout/OrderApiTest/createOrder/currency-VND`

Không đưa attempt number hoặc shard number vào logical test ID vì chúng mô tả cách chạy, không phải identity của behavior.

### 2.4. Attempt

Attempt là một lần bắt đầu thực thi logical test. Nếu test fail rồi retry, một logical test có thể có nhiều attempt.

| Logical test ID | Attempt | Outcome |
|---|---:|---|
| `checkout/create-order/currency-VND` | 1 | FAILED |
| `checkout/create-order/currency-VND` | 2 | PASSED |

Đây là một logical test và hai attempts. Final outcome được xác định theo retry policy; lịch sử attempt phải được giữ lại.

### 2.5. Shard

Shard là một partition của expected logical test set trong một execution context cụ thể. Mỗi shard có ID, assignment manifest, runner/job và report riêng.

### 2.6. Matrix dimension

Matrix dimension là một cấu hình được yêu cầu chạy như browser, OS, runtime hoặc database version. Nếu Chromium và Firefox là hai điều kiện kiểm thử bắt buộc, matrix dimension cần được đưa vào logical test identity hoặc execution scope key.

Không đưa shard ID vào logical ID chỉ vì test được chạy trên shard khác. Nếu matrix dimension không thay đổi behavior và chỉ là cách phân phối hạ tầng, ghi nó trong execution metadata.

## 3. Xác định expected test set

Expected set là nguồn tham chiếu chính để phát hiện missing test. Không tạo expected bằng cách đếm report sau khi chạy.

### 3.1. Nguồn expected

Có thể lấy expected IDs từ:

- Test inventory được version hóa.
- Test management system.
- Suite manifest được review trong repository.
- Tag/category bắt buộc theo quality policy.
- Test selection/impact analysis đã được version hóa.
- Danh sách invocation được mở rộng từ parameter data.
- Matrix dimensions bắt buộc của workflow.

### 3.2. Phân biệt inventory và selection

Inventory có thể có 2.000 test, nhưng pull request chỉ chọn 250 test theo impact analysis. Expected set của run là 250 test sau khi áp dụng policy selection đã duyệt.

Ghi riêng:

- Inventory count: tổng test được quản lý.
- Eligible count: test đủ điều kiện.
- Selected count: test được chọn.
- Expected invocation count: logical invocation sau khi mở rộng parameter và matrix.

### 3.3. Không để filter runtime tự làm giảm expected

Nếu cùng một filter sai được dùng để tạo expected và discovery, cả hai tập có thể cùng rỗng và reconciliation pass giả. Expected phải có nguồn độc lập hoặc baseline được review.

### 3.4. Ghi lý do exclusion

Test bị loại khỏi expected set cần có rule và lý do:

- Tag hoặc marker exclusion.
- Platform không thuộc support matrix.
- Test được quarantine có approval.
- Test chỉ chạy ở nightly/release.
- Impact analysis xác định không liên quan.

Ghi test ID/pattern, policy version, owner và expiry nếu exclusion tạm thời.

### 3.5. Expected manifest tối thiểu

Manifest cần chứa:

- Run ID, commit, branch và workflow.
- Suite/module.
- Test framework và version.
- Selection policy và filter.
- Expected logical test IDs hoặc file tham chiếu.
- Matrix dimensions.
- Dataset/parameter version.
- Số shard dự kiến.
- Generation timestamp.
- Checksum của danh sách IDs.

Nếu danh sách lớn, lưu IDs trong artifact riêng và ghi URI/checksum trong manifest.

## 4. Chuẩn hóa logical test ID

ID không ổn định sẽ làm reconciliation báo false missing hoặc false duplicate.

### 4.1. Thành phần ID

Một logical test ID có thể gồm:

`<module>/<suite>/<test-case>/<invocation>/<required-matrix>`

Ví dụ:

`checkout/api/create-order/currency-vnd/browser-chromium`

Chỉ thêm dimension khi nó tạo ra một trường hợp kiểm thử riêng theo policy.

### 4.2. Không dùng display name đơn lẻ

Tên hiển thị có thể trùng giữa class, module hoặc parameter case. Nên có namespace hoặc stable case key.

### 4.3. Parameterized test

Mỗi parameter case cần key ổn định:

- `tax/country-vn`
- `tax/country-sg`
- `tax/country-us`

Tránh chỉ dùng index nếu thứ tự dataset có thể thay đổi. Không đưa dữ liệu nhạy cảm trực tiếp vào ID.

### 4.4. Dynamic test

Dynamic child cần identity từ parent ID và key ổn định. Nếu child chỉ có display name dựa vào timestamp hoặc random value, việc so sánh giữa run sẽ không đáng tin.

### 4.5. Rename và alias

Khi đổi tên test, expected/actual có thể xuất hiện một missing ID và một unexpected ID. Nếu đây là rename có chủ đích, có thể lưu alias mapping được review để giữ lịch sử; không tự động fuzzy-match tên gần giống rồi coi là cùng test.

### 4.6. Canonicalization

Quy định một cách chuẩn hóa:

- Unicode normalization nếu tên có ký tự đa ngôn ngữ.
- Quy tắc phân biệt hoa/thường.
- Separator.
- Escape ký tự đặc biệt.
- Version của ID schema.

Không thay đổi canonicalization giữa các run mà không version hóa.

## 5. Thiết kế shard manifest

Shard manifest mô tả assignment trước khi test bắt đầu. Nó là bằng chứng để biết test nào phải chạy trên worker nào.

### 5.1. Trường dữ liệu

Mỗi shard record nên có:

- Run ID.
- Shard ID và shard count.
- Commit.
- Matrix key.
- Assignment algorithm/version.
- Expected test IDs.
- Expected count.
- Assignment checksum.
- Runner label hoặc execution pool.
- Timeout/resource class nếu cần.

### 5.2. Ví dụ manifest

~~~yaml
run_id: CI-1842
commit: 7f3a2c1
suite: checkout-regression
assignment_version: hash-v2
matrix:
  browser: chromium
shards:
  - shard_id: shard-1
    expected_count: 3
    test_ids:
      - checkout/api/create-order/currency-vnd
      - checkout/api/cancel-order/valid
      - checkout/ui/apply-coupon/expired
  - shard_id: shard-2
    expected_count: 2
    test_ids:
      - checkout/api/create-order/currency-usd
      - checkout/ui/payment/declined
~~~

Ví dụ chỉ minh họa cấu trúc với năm logical tests. Manifest thật phải được sinh từ expected IDs của commit đang chạy.

### 5.3. Assignment phải disjoint

Nếu không có chủ đích duplicate theo matrix hoặc rerun, mỗi logical test ID chỉ được gán cho đúng một shard:

\[
S_i \cap S_j = \varnothing \quad (i \ne j)
\]

### 5.4. Union phải bằng expected set

Tập hợp các shard assignment phải bao phủ toàn bộ expected set:

\[
\bigcup_{i=1}^{n} S_i = E
\]

Trong đó E là expected logical test ID set. Hai điều kiện disjoint và union đầy đủ chứng minh partition không overlap và không bỏ sót trước khi execution bắt đầu.

### 5.5. Kiểm tra manifest trước khi dispatch

Trước khi khởi chạy worker, validate:

- Không có shard ID trùng.
- Không có logical ID trùng giữa shard.
- Không có expected ID chưa được gán.
- Không có ID ngoài expected.
- Tổng expected count khớp manifest.
- Mỗi shard có checksum và matrix context.
- Số shard hợp lệ với cấu hình workflow.

Nếu validation fail, dừng trước execution và xuất assignment error.

## 6. Chọn chiến lược chia shard

Không có thuật toán tốt nhất cho mọi suite. Chọn theo số lượng test, độ ổn định duration và yêu cầu tái lập.

### 6.1. Chia theo số lượng

Phân phối gần bằng nhau về số test:

- Đơn giản.
- Dễ giải thích.
- Dễ tái lập.

Nhược điểm: test có duration khác nhau lớn có thể làm một shard chậm hơn nhiều.

### 6.2. Chia theo historical duration

Dùng duration trung bình hoặc percentile lịch sử để phân phối tổng tải ước lượng đồng đều.

Ưu điểm: giảm shard tail. Nhược điểm: duration thay đổi theo commit, environment và test data; cần fallback cho test mới.

### 6.3. Hash-based assignment

Tính hash ổn định từ logical test ID rồi gán vào shard:

Trong triển khai, dùng hash xác định như SHA-256 hoặc thuật toán được version hóa; không dùng hàm hash mặc định có thể thay đổi seed giữa các process/run. Chuẩn hóa input ID trước khi hash và ghi algorithm version vào manifest.

`shard = hash(test_id) mod shard_count`

Ưu điểm:

- Assignment tái lập với cùng ID và shard count.
- Không cần historical duration.
- Test ID mới được phân phối tự động.

Nhược điểm: đổi shard count có thể chuyển nhiều test; cân bằng duration không được bảo đảm.

### 6.4. Greedy duration balancing

Sắp xếp test theo duration ước lượng giảm dần rồi lần lượt gán test kế tiếp vào shard có tổng duration thấp nhất.

Cách này thường cân bằng tốt hơn khi duration history đủ tin cậy. Ghi algorithm version và duration snapshot để có thể tái tạo assignment.

### 6.5. Group-aware assignment

Một số test cần chạy cùng shard vì chia sẻ fixture hoặc setup đắt tiền. Nhóm chúng thành một assignment unit trước khi partition. Không dùng group để che shared mutable state không an toàn.

### 6.6. Quyết định chiến lược

| Điều kiện | Chiến lược gợi ý |
|---|---|
| Test có duration tương đương | Round-robin hoặc count-based |
| Duration chênh lệch lớn, có history | Greedy duration balancing |
| Cần assignment ổn định giữa run | Hash-based |
| Có fixture/setup cần gom nhóm | Group-aware rồi balance |
| Test mới chưa có history | Fallback theo hash hoặc median |

## 7. Ví dụ thuật toán phân shard

### 7.1. Count-based round-robin

Với expected IDs đã sort ổn định, phân lần lượt:

~~~text
for index, test_id in enumerate(sorted(expected_ids)):
    shard_index = index mod shard_count
    shards[shard_index].append(test_id)
~~~

Cách này dễ kiểm chứng nhưng không cân bằng duration.

### 7.2. Greedy duration balancing

~~~text
sort tests by estimated_duration descending
initialize each shard load = 0

for test in tests:
    shard = shard with the smallest current load
    assign test to shard
    shard.load += test.estimated_duration
~~~

Nếu duration không có, dùng default estimate có version và ghi rõ test mới. Không giả định missing duration bằng 0 vì nhiều test mới có thể bị dồn vào cùng một shard.

### 7.3. Deterministic tie-break

Khi hai shard có load bằng nhau, chọn shard theo ID thứ tự cố định. Khi hai test có duration bằng nhau, tie-break bằng logical test ID. Điều này giúp assignment lặp lại.

### 7.4. Kiểm tra sau partition

Tính:

- Expected count từng shard.
- Estimated duration từng shard.
- Min/max load.
- Imbalance ratio.
- Duplicate ID count.
- Missing ID count.

Ví dụ imbalance ratio:

\[
Imbalance = \frac{\max(Load_i)}{\operatorname{mean}(Load_i)}
\]

Chỉ số này là 1 khi tải ước lượng cân bằng hoàn hảo. Dùng nó để theo dõi chất lượng phân vùng, không coi là bảo đảm runtime thực tế.

## 8. Quản lý shard count và tài nguyên

Tăng shard count không phải lúc nào cũng làm pipeline nhanh hơn.

### 8.1. Tính toán số shard

Cân nhắc:

- Tổng expected test count.
- Tổng estimated duration.
- Runner concurrency thực tế.
- Queue wait.
- Chi phí container startup.
- Giới hạn database/API sandbox.
- Tải lên artifact và merge.
- Test cần exclusive resource.

Nếu số shard vượt concurrency capacity, nhiều job sẽ xếp hàng và wall-clock time không giảm như mong muốn.

### 8.2. Shard quá nhỏ

Shard có ít test có thể tốn thời gian setup/upload gần bằng execution. Tăng shard quá mức cũng làm tăng số report cần merge và điểm lỗi orchestration.

### 8.3. Shard quá lớn

Shard lớn làm tăng tail duration và blast radius khi runner mất. Một shard không hoàn tất có thể làm thiếu phần lớn suite.

### 8.4. Resource-aware sharding

Nếu một số test cần database lớn hoặc browser memory cao, thêm resource class/constraint vào assignment. Không gán nhiều test nặng vào cùng worker chỉ vì duration ước lượng ngắn.

### 8.5. Ghi lại cấu hình thực tế

Lưu shard count được yêu cầu và shard count thực sự dispatch. Nếu matrix expansion hoặc CI limit làm số job thay đổi, manifest phải phản ánh điều đó.

## 9. Luồng thực thi từ manifest tới report

Một workflow chuẩn có thể mô tả như sau:

~~~mermaid
flowchart TD
    A[Generate expected test manifest] --> B[Normalize logical test IDs]
    B --> C[Partition into shard manifests]
    C --> D{Validate partition}
    D -->|Invalid| E[Fail assignment gate]
    D -->|Valid| F[Dispatch shard jobs]
    F --> G[Run tests and record attempts]
    G --> H[Upload raw reports and artifacts]
    H --> I[Normalize framework reports]
    I --> J[Merge by logical test ID]
    J --> K[Reconcile expected vs actual]
    K --> L{Complete and consistent?}
    L -->|No| M[Fail gate and publish mismatch evidence]
    L -->|Yes| N[Evaluate test quality result]
    N --> O[Publish final run summary]
~~~

### 9.1. Tạo expected trước execution

Expected manifest phải được đóng băng trước khi dispatch. Gắn với commit, suite, filter, data version và matrix.

### 9.2. Tạo shard manifest

Partition expected IDs, validate disjoint/union và upload manifest làm artifact của run.

### 9.3. Dispatch shard jobs

Mỗi job nhận shard ID và manifest reference. Job không tự chọn lại test set bằng một filter khác không được ghi nhận.

### 9.4. Chạy và ghi attempt

Mỗi attempt phải ghi logical test ID, shard ID, attempt number, start/finish time và outcome.

### 9.5. Upload report dù test fail

Dùng always/finally path để upload raw report và logs khi runner còn hoạt động. Test failure không nên ngăn việc thu thập evidence.

### 9.6. Aggregate sau khi mọi job kết thúc

Aggregator cần chạy cả khi shard fail, cancel hoặc skip để tạo mismatch report. Nó phải phân biệt test failure với infrastructure/report failure.

## 10. Canonical execution record

Không nên để aggregator phụ thuộc trực tiếp vào tên field của từng framework. Chuẩn hóa thành một schema nội bộ.

### 10.1. Trường record

Một execution event/record có thể có:

- run_id
- commit
- suite_id
- logical_test_id
- shard_id
- matrix_key
- attempt
- event/status
- started_at
- finished_at
- duration_ms
- failure_category
- report_reference
- framework/version

### 10.2. Ví dụ record

~~~json
{
  "run_id": "CI-1842",
  "commit": "7f3a2c1",
  "suite_id": "checkout-regression",
  "logical_test_id": "checkout/api/create-order/currency-vnd",
  "shard_id": "shard-2",
  "matrix_key": "browser-chromium",
  "attempt": 1,
  "status": "FAILED",
  "duration_ms": 842,
  "failure_category": "assertion",
  "report_reference": "artifacts/shard-2/junit.xml",
  "framework": "JUnit Platform"
}
~~~

### 10.3. Event model và terminal summary

Nếu framework cung cấp started/finished events, có thể lưu event stream rồi tạo final summary. Nếu chỉ có XML report, adapter có thể suy ra terminal records nhưng cần ghi rõ không có start event độc lập.

### 10.4. Không ghi đè raw report

Giữ raw XML/JSON và adapter version. Normalized record là lớp tiện tổng hợp; raw report là bằng chứng gốc để điều tra parser mismatch.

## 11. Chuẩn hóa status và retry

Các framework có cách phân loại khác nhau. Chuẩn hóa trước khi merge.

### 11.1. Status của attempt

Có thể dùng:

- PASSED
- FAILED
- SKIPPED
- ABORTED
- TIMED_OUT
- CANCELED
- INFRA_ERROR
- INCOMPLETE

### 11.2. Final status của logical test

Một logical test có thể có nhiều attempt. Final status phải theo retry policy:

- Pass ngay attempt đầu: PASSED.
- Fail rồi retry pass: PASSED_AFTER_RETRY hoặc FLAKY_RECOVERED.
- Tất cả attempt fail: FAILED.
- Không attempt nào bắt đầu và được skip hợp lệ: SKIPPED.
- Đã bắt đầu nhưng không có terminal event: INCOMPLETE.
- Shard không chạy và không có event: NOT_EXECUTED/SHARD_MISSING.

Giữ attempt history dù final status là pass.

### 11.3. Retry không tăng expected count

Nếu một test có ba attempt, nó vẫn là một logical test. Tổng attempt count và unique started count phải được báo riêng.

### 11.4. Retry policy phải rõ

Ghi:

- Số retry tối đa.
- Loại failure được retry.
- Retry có chạy cùng shard/worker không.
- Có reset fixture/data không.
- Điều kiện dừng.
- Cách tính final status.
- Cách nhận diện flaky recovered.

Không retry assertion failure vô điều kiện nếu điều đó che defect thật.

## 12. Thu thập report từ nhiều framework

Adapter cần hiểu semantics của framework thay vì chỉ đọc một counter tổng.

### 12.1. JUnit Platform/JUnit Jupiter

TestExecutionSummary có các counter như tests found, started, skipped, succeeded, failed và aborted; container count cần tách khỏi test count. Parameterized/dynamic test có thể tạo invocation riêng.

JUnit XML có nhiều biến thể. Adapter nên đọc testcase record, classname/name/unique ID nếu có và child node failure/error/skipped. Không giả định mọi reporter đều dùng cùng semantics cho started.

### 12.2. Maven Surefire/Failsafe

XML report thường có tests, failures, errors, skipped. Cần đọc từng testcase và phân biệt report tổng hợp với report con để không cộng hai lần.

### 12.3. Gradle Test

Gradle có thể tạo XML và binary test result theo task/subproject. Tổng hợp đúng các test task bắt buộc và tránh đọc cả raw report lẫn merged report như hai execution độc lập.

### 12.4. pytest

pytest cung cấp collected count và outcome passed/failed/skipped/xfailed/xpassed. Khi dùng xdist, worker reports được tổng hợp; cần giữ worker metadata nếu muốn điều tra shard/worker.

### 12.5. Playwright/Cypress/Jest

Các framework UI/JS có reporter riêng và retry semantics riêng. Dùng stable test ID hoặc title path đã canonicalize; phân biệt retry result với test case mới.

### 12.6. Cucumber/BDD

Scenario Outline có thể tạo nhiều example invocation. Không cộng step count vào scenario count. Xác định đơn vị expected là scenario, example hay feature theo inventory.

### 12.7. Adapter version

Mỗi adapter nên có version và test fixture report. Khi framework upgrade, chạy adapter trên report mẫu cũ/mới để phát hiện thay đổi semantics.

## 13. Hợp nhất report theo logical test ID

Aggregator không nên chỉ cộng số testcase record.

### 13.1. Thu thập theo run/shard

Chọn đúng report thuộc cùng:

- Run ID.
- Commit.
- Suite.
- Matrix context.
- Shard ID.
- Attempt.

Từ chối hoặc cách ly artifact không khớp run/commit để tránh merge report cũ.

### 13.2. Deduplicate artifact upload

Artifact có thể được upload lại hoặc download trùng. Dùng artifact ID/checksum và report reference để phân biệt duplicate upload với duplicate execution.

### 13.3. Gom attempts theo logical ID

Nhóm records theo:

`(run_id, matrix_key, logical_test_id)`

Sau đó sắp xếp theo attempt và timestamp. Không đưa shard ID vào grouping key nếu policy cho phép retry chuyển shard; nếu retry bắt buộc ở cùng shard, vẫn giữ shard như metadata để kiểm tra.

### 13.4. Tạo final outcome

Áp dụng retry policy một cách xác định. Không dùng “last record wins” nếu report đến không theo thứ tự hoặc một attempt bị mất. Ghi trạng thái reconciliation khi attempt history không đầy đủ.

### 13.5. Giữ raw và normalized count

Summary nên tách:

- Raw testcase records.
- Unique logical tests.
- Unique started logical tests.
- Total attempts.
- Final outcomes.

Các con số này trả lời những câu hỏi khác nhau.

## 14. Reconcile expected, assigned và actual

Đây là bước cốt lõi để chứng minh không bỏ sót test.

### 14.1. So sánh expected với assigned

- Missing assignment: expected ID không thuộc shard nào.
- Unexpected assignment: shard có ID ngoài expected.
- Duplicate assignment: một ID thuộc nhiều shard trong cùng matrix.
- Assignment count mismatch: tổng count không khớp union ID set.

### 14.2. So sánh assigned với discovered

- Missing discovery: test được gán nhưng framework không tìm thấy.
- Unexpected discovery: framework chạy test ngoài shard assignment.
- Duplicate discovery: cùng ID được discovery ở nhiều shard ngoài policy.

### 14.3. So sánh assigned với started

- Missing start: test được gán nhưng không có start event.
- Unexpected start: test bắt đầu ngoài assignment.
- Duplicate start: cùng logical ID có nhiều execution ngoài retry policy.

### 14.4. So sánh started với terminal results

- Missing terminal: đã start nhưng không có kết quả cuối.
- Conflicting terminal: một attempt có nhiều terminal event không tương thích.
- Unknown status: adapter không hiểu status.
- Duplicate terminal: report record bị lặp.

### 14.5. So sánh report với shard state

Một shard có thể success nhưng không có report; hoặc report có một phần test rồi runner bị kill. Kiểm tra job result, process exit code, artifact upload và report parse status riêng.

## 15. Invariant và công thức reconciliation

Gọi:

- \(E\): tập expected logical test IDs.
- \(A_i\): tập IDs được assign cho shard i.
- \(D\): tập expected IDs được discovered.
- \(X\): tập expected IDs có ít nhất một start event.
- \(T\): tập expected IDs có terminal event sau khi đã started; pre-start skip được ghi riêng trong S.
- \(P, F, S, B, I, N\): các tập final PASSED, FAILED, SKIPPED trước start, ABORTED sau start, INCOMPLETE sau start nhưng không có terminal event, và NOT_EXECUTED trước start do missing discovery/shard/cancellation.

### 15.1. Assignment coverage

\[
\bigcup_i A_i = E
\]

Mọi expected ID phải được gán.

### 15.2. Disjoint assignment

\[
A_i \cap A_j = \varnothing \quad \text{for } i \ne j
\]

Điều kiện này áp dụng trong cùng matrix/run khi policy yêu cầu một owner shard cho mỗi logical test.

### 15.3. Discovery coverage

\[
D \subseteq E
\]

\[
MissingDiscovery = E - D
\]

### 15.4. Execution coverage

\[
X \subseteq E
\]

\[
MissingStart = E - X
\]

### 15.5. Terminal coverage

\[
T \subseteq X
\]

Mọi terminal result phải thuộc test đã bắt đầu, trừ status được framework định nghĩa là pre-start skip.

### 15.6. Final outcome partition

Nếu mỗi expected logical test được gán đúng một final status:

\[
E = P \cup F \cup S \cup B \cup I \cup N
\]

Các tập phải disjoint và bao phủ toàn bộ E. Nếu policy tách CANCELED_BEFORE_START hoặc UNCLASSIFIED thành status riêng, thay N bằng các tập con tương ứng; không được bỏ chúng khỏi mẫu số.

### 15.7. Attempts

\[
TotalAttempts \geq |X|
\]

Retry làm tăng attempts nhưng không tăng số unique logical tests.

### 15.8. Count không thay thế set comparison

Ví dụ expected IDs là A, B, C, D; actual IDs là A, B, C, X. Cả hai có count 4 nhưng D bị thiếu và X chạy ngoài kế hoạch. Reconciliation phải fail.

## 16. Xử lý shard bị thiếu, fail hoặc cancel

Không phải mọi shard đều kết thúc thành công. Aggregator vẫn cần tạo summary đầy đủ.

### 16.1. Shard không được dispatch

So expected shard list với job list thực tế. Nếu shard bắt buộc không được tạo do matrix/rules/config, ghi SHARD_NOT_DISPATCHED và fail gate.

### 16.2. Shard bị cancel

Nếu job bị cancel giữa execution:

- Giữ job state là canceled.
- Thu thập report/artifact còn có thể lấy.
- Đánh dấu test chưa start là not executed.
- Đánh dấu test đã start nhưng thiếu terminal là incomplete.
- Không tự động coi test còn lại là skipped hợp lệ.

### 16.3. Shard process crash

Nếu runner crash, attempt có thể không có terminal event. Ghi infrastructure error và giữ raw logs. Có thể retry shard theo policy nhưng attempt trước vẫn phải lưu.

### 16.4. Shard report thiếu

Không có report không đồng nghĩa shard chạy zero test. Dùng runner events, job metadata và manifest để phân loại; nếu không đủ evidence, ghi incomplete.

### 16.5. Retry toàn shard

Nếu retry toàn shard, logical IDs có thể xuất hiện ở hai shard attempt khác nhau. Gắn shard execution attempt ID hoặc rerun ID để phân biệt rerun có chủ đích với duplicate assignment ngoài ý muốn.

### 16.6. Không bỏ phần còn lại khỏi summary

Dù một shard mất, aggregator phải liệt kê expected IDs của shard đó và status thiếu. Không chỉ tổng hợp các shard thành công rồi tuyên bố suite pass.

## 17. Matrix và shard là hai chiều khác nhau

Matrix tạo các cấu hình thực thi; shard chia test trong một cấu hình. Phải xác định đúng thứ tự và identity.

### 17.1. Matrix trước, shard sau

Ví dụ browser matrix có Chromium và Firefox; mỗi browser chạy 4 shard. Mỗi browser có expected set riêng nếu browser là required dimension.

Logical identity có thể là:

`checkout/create-order/currency-vnd/browser-chromium`

và

`checkout/create-order/currency-vnd/browser-firefox`

### 17.2. Không cộng thiếu matrix bằng test dư ở matrix khác

Nếu Firefox thiếu shard 4 nhưng Chromium chạy thêm nhiều test, tổng count có thể vẫn đủ. Gate phải so từng matrix dimension.

### 17.3. Matrix key trong report

Mọi report record phải có matrix key hoặc được gắn từ job metadata có thể kiểm chứng. Không suy đoán matrix chỉ từ tên artifact nếu tên không được version hóa.

### 17.4. Matrix không bắt buộc

Nếu một matrix dimension chỉ chạy nightly hoặc chỉ trên release branch, policy selection cần ghi rõ. Job không-required không được trộn với matrix required.

## 18. Parameterized, dynamic và generated tests

Một test definition có thể sinh nhiều logical invocation. Nếu identity không phản ánh invocation, aggregator có thể gộp mất kết quả.

### 18.1. Parameterized tests

Mở rộng expected set theo stable parameter key. Ghi dataset version hoặc checksum nếu test data thay đổi theo thời gian.

### 18.2. Dynamic tests

Nếu test được sinh runtime, lưu parent ID, child key, generation input và discovery manifest. Nếu không thể biết child IDs trước execution, tách static expected scope và dynamic discovery output; đặt rule kiểm tra số lượng/range và required parent IDs.

### 18.3. Generated test data

Ghi generator version, seed và dataset snapshot. Không dùng random ID không tái lập làm logical test identity.

### 18.4. Data-driven test count

Phân biệt số definition với số data rows. Nếu một data row bị thiếu, tổng count có thể giảm; cần so expected data manifest với actual invocation IDs.

## 19. CI integration và artifact layout

Thiết kế pipeline để report có thể được tổng hợp ngay cả khi test job fail.

### 19.1. Artifact layout tham khảo

~~~text
artifacts/
  CI-1842/
    expected/
      expected-tests.json
      expected-tests.sha256
      shard-manifest.json
    shards/
      shard-1/
        job-metadata.json
        raw/
          junit.xml
        normalized/
          executions.jsonl
        logs/
          runner.log
      shard-2/
        job-metadata.json
        raw/
          junit.xml
        normalized/
          executions.jsonl
        logs/
          runner.log
    aggregate/
      merged-executions.jsonl
      reconciliation.json
      summary.md
~~~

Tên file và folder là gợi ý. Mỗi artifact cần gắn run ID, commit, suite và shard metadata.

### 19.2. GitHub Actions minh họa

~~~yaml
jobs:
  plan:
    runs-on: ubuntu-latest
    outputs:
      shard_matrix: MATRIX_OUTPUT_FROM_PLAN_STEP
    steps:
      - uses: actions/checkout@v4
      - id: plan
        run: node scripts/create-shard-manifest.mjs

  tests:
    needs: plan
    strategy:
      fail-fast: false
      matrix:
        shard: MATRIX_VALUES_FROM_PLAN_JOB
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run assigned shard
        run: node scripts/run-shard.mjs MATRIX_SHARD
      - name: Upload raw report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: report-SHARD_ID
          path: artifacts/SHARD_ID/
          if-no-files-found: error

  aggregate:
    needs: [plan, tests]
    if: always()
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/download-artifact@v4
        with:
          pattern: report-*
          path: collected/
          merge-multiple: false
      - name: Reconcile all shards
        run: node scripts/reconcile-shards.mjs
~~~

Các giá trị MATRIX_* là placeholder cần được thay bằng expression/outputs theo workflow thực tế. Script plan phải tạo manifest trước khi dispatch; script run-shard chỉ chạy IDs được gán; aggregator phải kiểm tra job result và expected shard list. Với workflow thực tế, cần xử lý trường hợp artifact không tồn tại hoặc download thất bại để vẫn xuất mismatch summary.

### 19.3. GitLab CI/Jenkins

Dùng artifacts/reports và always/finally post-step để giữ report sau failure. Gate tổng hợp phải chạy sau tất cả shard jobs và nhận được cả job state lẫn artifact references.

### 19.4. Gate không chỉ kiểm tra exit code

Gate phải kiểm tra:

- Assignment manifest hợp lệ.
- Required shards được dispatch.
- Mọi expected IDs được assign.
- Mọi assigned IDs có discovery/start/terminal status theo policy.
- Không có duplicate/unexpected.
- Report parse được và thuộc đúng run.
- Test quality outcome đạt.

### 19.5. Giữ gate độc lập

Nếu một shard fail, aggregator vẫn cần chạy để báo missing IDs. Nhưng gate cuối cùng phải fail nếu test quality hoặc reconciliation không đạt. Không dùng always để biến failure thành success.

## 20. Thiết kế aggregator và pseudocode

Aggregator nên chia thành các bước nhỏ để dễ kiểm tra.

### 20.1. Pipeline xử lý

~~~text
load run metadata
load expected manifest
load shard assignment manifests
load shard job results
load raw reports

validate run/commit/suite/matrix identity
validate shard assignment:
    missing assigned IDs
    unexpected assigned IDs
    duplicate assignments

for each raw report:
    parse with framework adapter
    validate report metadata
    normalize test records
    preserve raw artifact reference

merge normalized records by:
    run_id + matrix_key + logical_test_id

group attempts and calculate final status

reconcile:
    expected vs assigned
    assigned vs discovered
    assigned vs started
    started vs terminal
    terminal vs final outcome

write reconciliation report and evidence links
return non-zero when any required invariant fails
~~~

### 20.2. Không dùng một lần sum(tests)

Tổng tests từ report có thể chứa duplicate, retry, container hoặc test invocation khác nhau. Hãy merge theo stable logical ID rồi mới tính unique count.

### 20.3. Xử lý report parser failure

Nếu một report không parse được:

- Ghi report reference và parser error.
- Giữ raw artifact.
- Đánh dấu shard/report incomplete.
- Không bỏ report khỏi tổng hợp rồi tiếp tục pass.
- Có thể tiếp tục parse các shard khác để tạo mismatch list đầy đủ.

### 20.4. Tính final status xác định

Final status phải được tính theo retry policy version. Nếu hai terminal event mâu thuẫn trong cùng attempt, không chọn tùy tiện; ghi conflicting event và fail reconciliation.

### 20.5. Xuất summary có thể đọc

Summary cần có expected/assigned/discovered/started/attempts/final outcomes, shard state, mismatch IDs và links tới raw evidence.

## 21. Ví dụ tổng hợp một run

Giả sử expected suite có 12 logical tests, chia thành ba shard, mỗi shard bốn test.

### 21.1. Expected assignment

| Shard | Expected IDs |
|---|---:|
| shard-1 | 4 |
| shard-2 | 4 |
| shard-3 | 4 |
| Tổng | 12 |

Assignment được kiểm tra disjoint và union bằng expected set.

### 21.2. Kết quả shard

- Shard 1: bốn test start; ba pass, một fail.
- Shard 2: bốn test start; bốn pass.
- Shard 3: chỉ hai test start; một pass, một fail; hai test còn lại không có start vì runner bị kill.

Một test ở shard 1 được retry và pass ở attempt thứ hai.

### 21.3. Summary theo logical test

| Chỉ số | Giá trị |
|---|---:|
| Expected logical tests | 12 |
| Assigned unique IDs | 12 |
| Started unique IDs | 10 |
| Total attempts | 11 |
| Final passed | 9 |
| Final failed | 1 |
| Not started / not executed | 2 |

Số attempt 11 gồm 10 logical test đã bắt đầu và một retry thêm. Test fail ở attempt đầu rồi pass ở attempt thứ hai được tính là một logical test PASSED ở final outcome; vì vậy tổng final outcome là chín pass, một fail và hai test chưa bắt đầu. Retry không tăng expected hoặc started unique count.

### 21.4. Kết luận

Reconciliation phải fail vì hai expected IDs của shard 3 chưa bắt đầu và shard không hoàn tất. Dù có chín test pass cuối cùng và một test fail, suite chưa thực thi đủ 12 logical tests.

### 21.5. Evidence cần giữ

- Expected manifest và checksum.
- Shard assignment manifest.
- Job state và runner log của shard 3.
- Raw reports của cả ba shard.
- Attempt history của test retry.
- Danh sách hai missing IDs.
- Reconciliation summary.

## 22. Troubleshooting theo loại mismatch

| Triệu chứng | Nguyên nhân cần kiểm tra | Hành động |
|---|---|---|
| Expected IDs chưa assign | Partition algorithm hoặc filter | Rebuild manifest, kiểm tra union |
| Duplicate assignment | Shard overlap hoặc retry bị coi là shard mới | Kiểm tra assignment key và run metadata |
| Assigned nhưng không discovery | Filter/framework engine sai | So effective command và discovery log |
| Discovered nhưng không start | Scheduler, condition hoặc cancellation | Kiểm tra skip/abort/start events |
| Started nhưng thiếu terminal | Runner crash hoặc reporter mất event | Kiểm tra process/timeout và raw logs |
| Report parse lỗi | XML truncate/schema mới | Giữ raw, cập nhật adapter và fixture |
| Shard missing | CI rules, matrix hoặc runner outage | Kiểm tra expected jobs và job state |
| Count đúng nhưng IDs sai | Duplicate bù missing | So sánh set, không chỉ count |
| Attempts lớn bất thường | Retry storm hoặc rerun toàn shard | Phân tích retry policy và failure category |
| Duration lệch lớn | Partition theo count không cân bằng | Dùng duration history và greedy balance |

### 22.1. Ưu tiên điều tra theo evidence

Bắt đầu từ manifest và job metadata để xác định test được giao ở đâu. Sau đó kiểm tra runner log, discovery output và raw report. Không bắt đầu bằng cách rerun toàn bộ suite nếu chưa biết shard nào mất hoặc ID nào thiếu.

### 22.2. Không sửa manifest sau khi thấy kết quả

Không loại missing ID khỏi expected manifest để làm reconciliation pass. Nếu scope thay đổi hợp lệ, tạo manifest mới có version/reason và liên kết với run decision.

### 22.3. Rerun phải tạo attempt mới

Rerun shard hoặc test cần có attempt/rerun ID riêng. Giữ report cũ để điều tra failure và so sánh kết quả.

## 23. Metrics vận hành sharding

Theo dõi hiệu quả sharding bằng metric có mẫu số rõ.

| Metric | Công thức/ý nghĩa | Cách sử dụng |
|---|---|---|
| Assignment coverage | Assigned unique IDs / Expected IDs | Kiểm tra partition |
| Execution coverage | Started unique IDs / Expected IDs | Đo phạm vi thực sự bắt đầu |
| Terminal coverage | IDs có terminal result / Started unique IDs | Phát hiện incomplete |
| Shard completion rate | Shard có state/report hợp lệ / Expected shards | Đo độ đầy đủ orchestration |
| Duplicate assignment count | Logical IDs được gán nhiều shard | Phát hiện overlap |
| Missing ID count | Expected IDs không có terminal result hợp lệ | Phát hiện bỏ sót |
| Unexpected execution count | Started IDs ngoài expected/assignment | Phát hiện scope drift |
| Attempt amplification | Total attempts / Started unique IDs | Theo dõi retry overhead |
| Shard imbalance | Max shard duration / Mean shard duration | Theo dõi cân bằng |
| Aggregation duration | Thời gian từ shard finish tới summary | Đo bottleneck reporting |
| Report availability | Reports hợp lệ / Reports dự kiến | Theo dõi evidence |
| Reconciliation failure rate | Run có mismatch / Required runs | Đánh giá độ ổn định quy trình |

Không tối ưu shard imbalance bằng cách làm giảm test scope. Đọc cùng execution coverage, failure rate, report completeness và runner cost.

## 24. Checklist triển khai từ đầu tới cuối

### Expected và identity

- [ ] Expected test set được tạo trước execution.
- [ ] Expected source độc lập với runtime filter.
- [ ] Logical test ID ổn định và có version.
- [ ] Parameterized/dynamic/matrix invocation được xử lý rõ.
- [ ] Exclusion có lý do và approval.

### Shard assignment

- [ ] Shard manifest được lưu.
- [ ] Mọi expected ID được assign.
- [ ] Assignment không overlap ngoài policy.
- [ ] Algorithm/version và checksum được ghi.
- [ ] Shard count phù hợp runner capacity.
- [ ] Estimated duration và resource constraints được xét.

### Execution và evidence

- [ ] Mỗi shard ghi run/shard/matrix/attempt metadata.
- [ ] Test chỉ chạy IDs thuộc assignment.
- [ ] Retry được ghi riêng.
- [ ] Raw report được upload sau failure khi có thể.
- [ ] Job state, exit code và artifact state được lưu.
- [ ] Shard cancel/crash/missing được phân loại.

### Aggregation và gate

- [ ] Report được normalize bằng adapter có version.
- [ ] Merge theo logical test ID.
- [ ] Raw record, unique test và attempt count tách riêng.
- [ ] Missing/duplicate/unexpected được kiểm tra bằng ID set.
- [ ] Started test thiếu terminal result bị đánh dấu incomplete.
- [ ] Mọi required shard/matrix có kết quả.
- [ ] Reconciliation gate fail khi invariant không đạt.
- [ ] Summary có mismatch IDs và evidence links.

### Vận hành

- [ ] Có metrics về coverage, shard balance và retry.
- [ ] Có quy trình xử lý parser/framework upgrade.
- [ ] Có negative test cho missing shard/report và duplicate.
- [ ] Rerun giữ attempt history.
- [ ] Manifest/report được lưu theo retention policy.

## 25. Nguyên tắc vận hành cần ghi nhớ

- Expected manifest là nguồn tham chiếu trước execution.
- Logical test ID đại diện behavior; shard và attempt là execution metadata.
- Shard assignment phải vừa disjoint vừa phủ hết expected set.
- Chọn thuật toán partition theo duration, stability và resource constraint.
- Ghi assignment manifest để có thể tái tạo cách phân phối.
- Mỗi shard phải upload raw report và job metadata.
- Chuẩn hóa framework report trước khi merge.
- Merge theo logical test ID, giữ attempt history riêng.
- Không dùng tổng testcase record để thay thế ID reconciliation.
- Shard missing, report missing và test incomplete phải làm gate fail theo policy.
- Matrix dimension bắt buộc phải được đối chiếu riêng.
- Retry không bù cho test khác bị thiếu.
- Giữ raw evidence, manifest, checksum và mismatch summary để truy vết.

Sharding chỉ giúp tăng tốc khi việc phân vùng và tổng hợp có thể kiểm chứng. Khi expected set được đóng băng, assignment được xác thực, từng attempt được ghi nhận và aggregator đối chiếu đầy đủ ID cùng trạng thái, nhóm có thể chạy song song mà vẫn chứng minh không có test bắt buộc nào bị bỏ sót.
