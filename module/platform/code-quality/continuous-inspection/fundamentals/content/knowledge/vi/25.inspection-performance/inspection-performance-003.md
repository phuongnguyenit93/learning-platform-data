# Chạy song song các kiểm tra độc lập

Khi số repository, module và pull request tăng, thời gian chờ CI có thể trở thành điểm nghẽn. Một pipeline chạy tuần tự mọi bước sẽ buộc các kiểm tra không phụ thuộc nhau phải chờ, dù runner còn tài nguyên và kết quả của chúng có thể được tạo đồng thời. Chạy song song đúng cách giúp developer nhận phản hồi sớm hơn, rút ngắn thời gian từ commit đến quyết định Quality Gate và tăng khả năng kiểm tra nhiều khía cạnh của thay đổi trong cùng một lần chạy.

Tuy nhiên, không phải bước nào cũng có thể chạy cùng lúc. Unit test cần build output; coverage report chỉ có sau khi test chạy; một số analyzer Java cần bytecode và classpath; Quality Gate cần chờ các kết quả bắt buộc. Nếu song song hóa mà bỏ qua quan hệ phụ thuộc, pipeline có thể tạo report thiếu, phân tích sai snapshot hoặc trả trạng thái xanh khi một kiểm tra chưa hoàn tất.

Thiết kế hiệu quả bắt đầu bằng cách mô hình hóa pipeline thành đồ thị phụ thuộc. Những kiểm tra không có quan hệ dữ liệu hoặc thứ tự thực thi có thể chạy đồng thời. Những bước cần output của bước khác phải chờ artifact tương ứng. Cuối cùng, một bước tổng hợp đánh giá đầy đủ build, test, coverage, findings và Quality Gate trên cùng commit.

## Mục tiêu của chạy song song

Chạy song song trong CI có ba mục tiêu chính:

- **Giảm thời gian chờ:** các công việc độc lập bắt đầu cùng lúc thay vì xếp hàng tuần tự.
- **Tăng tốc độ phản hồi:** developer nhận được kết quả lint, test, security scan và phân tích mã gần nhau hơn.
- **Giữ chất lượng quyết định:** mọi kết quả vẫn gắn với đúng commit, đúng cấu hình và được tổng hợp trước khi cho phép merge.

Thời gian pipeline không nhất thiết bằng tổng thời gian của mọi job. Nếu các job độc lập chạy đồng thời, thời gian hoàn thành gần với job chậm nhất trên đường phụ thuộc dài nhất, cộng thời gian xếp hàng, khởi tạo runner, tải dependency và tổng hợp kết quả.

Ví dụ, nếu lint mất 2 phút, unit test mất 8 phút và dependency scan mất 4 phút, chạy tuần tự cần khoảng 14 phút chưa tính overhead. Nếu cả ba độc lập và chạy cùng lúc, thời gian thực thi gần 8 phút cộng overhead. Nhưng nếu unit test phải chờ build 3 phút, còn analyzer phải chờ bytecode 3 phút, thời gian thực tế cần tính theo các nhánh phụ thuộc chứ không thể chỉ lấy job nhanh nhất.

## Xác định kiểm tra nào độc lập

Hai bước có thể chạy song song khi:

1. Không cần kết quả đầu ra của nhau.
2. Không ghi vào cùng một file, thư mục hoặc tài nguyên dùng chung theo cách gây xung đột.
3. Không phụ thuộc vào thứ tự thay đổi trạng thái bên ngoài.
4. Có thể chạy trên cùng snapshot source và cùng cấu hình.
5. Tài nguyên và quyền truy cập của runner cho phép thực thi đồng thời.

Ví dụ, lint source có thể chạy đồng thời với unit test nếu lint không cần output build và cả hai dùng workspace riêng. Dependency scan dựa trên manifest/lockfile có thể chạy song song với test. Nhưng bước import coverage cần đợi test report được tạo; bước analyzer cần bytecode phải đợi compile.

### Ma trận phụ thuộc thường gặp

| Kiểm tra | Có thể chạy độc lập với | Thường phải chờ |
|---|---|---|
| Format/lint source | Unit test, dependency scan, một số static checks | Checkout source và cấu hình lint. |
| Dependency/lockfile scan | Lint, unit test, coverage nếu chỉ đọc manifest | Checkout và lockfile; có thể cần network/registry. |
| Secret scan trên diff | Unit test, build, coverage | Diff/commit metadata và rule set. |
| Unit test | Lint, dependency scan, một số analyzer | Build/compile output và test dependency. |
| Integration test | Lint, static scan độc lập | Build artifact, service/container phụ trợ và môi trường test. |
| Coverage report | Có thể xử lý song song với phân tích khác sau khi report đã có | Test đã chạy và sinh execution data. |
| Java static analysis cần bytecode | Test có thể chạy đồng thời sau compile nếu workspace/artifact tách biệt | Compile, class files, classpath và cấu hình analyzer. |
| Source-only static analysis | Unit test và dependency scan nếu không cần build output | Source, rule/profile và metadata SCM. |
| Quality Gate tổng hợp | Không nên chạy trước các kiểm tra bắt buộc | Tất cả kết quả cần thiết và report hợp lệ. |

Ma trận này chỉ là điểm bắt đầu. Khả năng phụ thuộc thực tế do tool và cách cấu hình quyết định. Hãy đọc yêu cầu của analyzer, test runner và build system thay vì suy luận chỉ từ tên job.

## Mô hình hóa pipeline thành đồ thị phụ thuộc

Đồ thị phụ thuộc (Directed Acyclic Graph - DAG) mô tả job nào cần hoàn tất trước job nào. Mỗi node là một công việc; mỗi cạnh thể hiện quan hệ cần chờ hoặc cần artifact.

Ví dụ một pipeline PR:

```mermaid
flowchart TD
    A[Checkout đúng commit] --> B[Build và compile]
    A --> C[Lint và format check]
    A --> D[Dependency và secret scan]
    B --> E[Unit test]
    B --> F[Java analyzer cần bytecode]
    E --> G[Coverage report]
    C --> H[Tổng hợp kết quả]
    D --> H
    F --> H
    G --> H
    H --> I[Quality Gate và required status]
```

Trong sơ đồ này, lint và dependency scan không cần chờ build. Unit test và analyzer Java cùng chờ compile nhưng có thể chạy song song sau khi class files được cung cấp. Coverage report chờ test. Quality Gate chỉ đánh giá sau khi các kết quả bắt buộc đã có.

Nếu scanner cần đọc coverage report để nhập metric, bước phân tích cuối hoặc bước tổng hợp report phải chờ cả coverage report và dữ liệu source/bytecode. Có thể tách source analysis khỏi coverage import nếu công cụ hỗ trợ, nhưng không được báo gate pass trước khi metric bắt buộc được nhập.

### Phân biệt thứ tự thực thi với thứ tự hiển thị

Dashboard có thể hiển thị các job theo thứ tự cố định, nhưng điều đó không có nghĩa chúng chạy tuần tự. Ngược lại, hai job xuất hiện cùng lúc trên giao diện chưa chắc độc lập nếu một job đang chờ artifact từ job kia.

Hãy dùng dependency khai báo trong CI để mô tả quan hệ thật. Tránh tạo dependency chỉ để ép thứ tự hiển thị hoặc bỏ dependency vì muốn job bắt đầu sớm hơn.

## Tổ chức pipeline theo các tầng

Một cấu trúc thường dùng có thể chia thành các tầng sau:

### Tầng chuẩn bị chung

Các bước ban đầu gồm xác định commit, checkout, khôi phục cache và tạo metadata chạy. Cần bảo đảm mọi job dùng cùng source SHA, target/base SHA và phiên bản cấu hình. Không nên để mỗi job tự checkout một nhánh di động có thể đã thay đổi giữa các lần khởi chạy.

Nếu job chạy trên runner riêng, mỗi job cần checkout đúng SHA từ event hoặc tải source artifact đã được xác minh. Với PR, ghi lại source SHA và base SHA để findings, coverage và Quality Gate cùng tham chiếu một snapshot.

### Tầng kiểm tra độc lập

Sau bước chuẩn bị, chạy các kiểm tra không phụ thuộc nhau:

- Lint và format check.
- Secret scan trên diff hoặc repository.
- Dependency/SCA scan dựa trên manifest và lockfile.
- License policy check nếu có.
- Kiểm tra cấu hình pipeline, IaC hoặc schema.
- Source-only static analysis.

Các job này nên có timeout, tài nguyên và quyền riêng. Nếu cùng đọc source, chúng vẫn nên tránh ghi đè file do nhau tạo ra.

### Tầng build và kiểm thử

Build/compile tạo class files, package hoặc artifact trung gian. Sau khi build hoàn tất, có thể phân nhánh:

- Unit test theo module hoặc test suite.
- Java analyzer cần bytecode/classpath.
- Integration test dùng artifact build.
- Test compatibility trên các runtime được hỗ trợ.
- Kiểm tra packaging hoặc metadata artifact.

Nếu unit test và analyzer cùng chạy sau compile, chúng cần nhận cùng build output nhưng không sửa output của nhau. Có thể upload artifact build một lần rồi mỗi job tải về bản riêng; hoặc build riêng trong workspace độc lập nếu chi phí và tính nhất quán cho phép.

### Tầng report và tổng hợp

Sau khi test hoàn tất, tạo coverage report, hợp nhất report từ các shard nếu có và nhập metric vào scanner. Các bước tổng hợp đọc kết quả của tất cả job bắt buộc, xác định trạng thái cuối và công bố Quality Gate cho PR.

Không dùng `always()` hoặc cơ chế tương đương để biến một job tổng hợp thành pass bất kể kết quả upstream. Job tổng hợp cần chạy ngay cả khi một job thất bại để cung cấp báo cáo đầy đủ, nhưng phải trả failure nếu điều kiện bắt buộc thất bại hoặc thiếu dữ liệu.

## Ví dụ: fan-out và fan-in

Fan-out là chia một công việc thành nhiều nhánh kiểm tra độc lập. Fan-in là gom kết quả về một bước tổng hợp.

```text
                         +--> Lint -------------------+
                         |                             |
Checkout + metadata -----+--> Dependency scan --------+--> Aggregate --> Gate
                         |                             |
                         +--> Build --> Unit tests ----+
                                      |                |
                                      +--> Coverage ----+
```

Trong thực tế, bước build có thể là prerequisite của cả unit test và analyzer. Nếu analyzer chỉ cần source, có thể đặt nó ở nhánh độc lập với build. Nếu analyzer cần bytecode, nó phải nằm sau build.

Fan-in không chỉ là gom trạng thái màu xanh/đỏ. Nó cần xác minh:

- Mỗi job bắt buộc đã chạy hoặc được đánh dấu không áp dụng theo policy.
- Mỗi kết quả thuộc đúng repository, PR, source SHA và base SHA.
- Report bắt buộc có tồn tại và đọc được.
- Không có job nào bị hủy hoặc timeout mà bị diễn giải thành success.
- Findings và metric được tổng hợp theo đúng rule/profile.
- Status check được công bố cho đúng commit đang được review.

## Ví dụ cấu hình DAG bằng GitHub Actions

Ví dụ dưới đây minh họa các job độc lập và job tổng hợp. Cấu hình thực tế cần điều chỉnh theo build tool, runner, quyền token và yêu cầu scanner của repository.

```yaml
name: PR quality

on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]

permissions:
  contents: read

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./scripts/lint.sh

  dependency-scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./scripts/dependency-scan.sh

  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./mvnw -B -DskipTests package
      - uses: actions/upload-artifact@v4
        with:
          name: compiled-output
          path: target/classes

  unit-tests:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/download-artifact@v4
        with:
          name: compiled-output
          path: target/classes
      - run: ./mvnw -B test
      - uses: actions/upload-artifact@v4
        with:
          name: test-reports
          path: target/surefire-reports

  bytecode-analysis:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/download-artifact@v4
        with:
          name: compiled-output
          path: target/classes
      - run: ./scripts/analyze-bytecode.sh

  quality-summary:
    if: ${{ always() }}
    needs: [lint, dependency-scan, build, unit-tests, bytecode-analysis]
    runs-on: ubuntu-latest
    steps:
      - name: Evaluate required jobs
        env:
          LINT_RESULT: ${{ needs.lint.result }}
          DEPENDENCY_RESULT: ${{ needs.dependency-scan.result }}
          BUILD_RESULT: ${{ needs.build.result }}
          TEST_RESULT: ${{ needs.unit-tests.result }}
          ANALYSIS_RESULT: ${{ needs.bytecode-analysis.result }}
        run: |
          test "$LINT_RESULT" = "success"
          test "$DEPENDENCY_RESULT" = "success"
          test "$BUILD_RESULT" = "success"
          test "$TEST_RESULT" = "success"
          test "$ANALYSIS_RESULT" = "success"
```

Đây là ví dụ cấu trúc, không phải workflow hoàn chỉnh cho mọi dự án. Trong GitHub Actions, các job không khai báo `needs` có thể chạy song song; job có `needs` chờ các job được chỉ định. `if: always()` giúp job tổng hợp có cơ hội chạy sau khi upstream thất bại hoặc bị bỏ qua. Các điều kiện kiểm tra kết quả trong script làm job tổng hợp thất bại nếu bất kỳ job bắt buộc nào không thành công.

Một số điểm cần điều chỉnh trước khi dùng:

- Pin action theo full commit SHA nếu chính sách yêu cầu bất biến; `@v4` ở ví dụ chỉ để dễ đọc.
- `mvn package -DskipTests` cần tạo đúng output mà các job sau cần. Nếu plugin hoặc project có task khác, hãy thay bằng bước compile phù hợp.
- Job test cần đúng test dependencies và có thể cần chạy `test` mà không lặp compile; cấu hình Maven multi-module có thể cần điều chỉnh.
- Nếu coverage cần execution data, test job phải tạo và upload cả file coverage, không chỉ Surefire reports.
- Analyzer có thể cần dependency classpath, generated sources hoặc metadata SCM; cung cấp đủ dữ liệu.
- Upload/download artifact phải giữ đúng cấu trúc thư mục và không để job khác ghi đè cùng tên.
- Job tổng hợp cần xử lý trạng thái `skipped` có chủ đích riêng nếu có path filters; không mặc định coi skipped là success.
- Thêm timeout, concurrency và xử lý cancellation theo chính sách repository.

## Chạy song song test theo module hoặc ma trận

Với monorepo hoặc dự án nhiều module, có thể chia test thành các job theo module, runtime hoặc nhóm test. Mỗi job chạy một phần độc lập rồi fan-in kết quả.

Ví dụ:

| Job | Phạm vi | Phụ thuộc |
|---|---|---|
| `test-orders` | Unit test module Orders | Build output và test dependency của Orders. |
| `test-identity` | Unit test module Identity | Build output và test dependency của Identity. |
| `test-reporting` | Unit test module Reporting | Build output và test dependency của Reporting. |
| `integration-contracts` | Contract test giữa các module | Artifact của các module và môi trường test. |
| `coverage-merge` | Hợp nhất execution data | Các test shard đã hoàn tất. |

Chỉ chia module thành các job độc lập nếu build graph cho phép. Nếu module Reporting cần module Orders được build trước, có thể dùng build stage chung hoặc dependency giữa job. Không nên chia matrix chỉ theo thư mục nếu dependency graph và test fixture dùng chung phức tạp.

### Test sharding

Sharding chia một test suite lớn thành nhiều nhóm nhỏ. Có thể chia theo class, package, file test, thời gian chạy lịch sử hoặc danh sách test đã xác định. Mỗi shard cần:

- Chạy đúng một tập test không trùng hoặc có quy tắc overlap rõ.
- Dùng cùng source SHA và toolchain.
- Có timeout phù hợp và ghi rõ shard ID.
- Xuất report riêng để không ghi đè nhau.
- Được tổng hợp để phát hiện shard bị thiếu hoặc không chạy.

Nếu shard 2 bị skip nhưng các shard còn lại pass, tổng hợp không được kết luận toàn bộ test suite đã đạt. Cần kiểm tra số shard dự kiến, số shard thực chạy và số test được phát hiện.

### Hợp nhất coverage từ nhiều shard

Coverage thường cần kết hợp execution data từ các shard trước khi tạo report tổng. Với JaCoCo, có thể lưu các file `.exec` riêng và dùng bước merge/report sau khi tất cả test job hoàn tất. Không nên cho các shard ghi đồng thời vào cùng một file execution data hoặc report path.

Sau khi hợp nhất, kiểm tra:

- Tất cả shard bắt buộc đã đóng góp report.
- Class files dùng để tạo report khớp build của cùng commit.
- Source mapping đúng module và source set.
- Không tính trùng dữ liệu ngoài ý muốn.
- Report được scanner nhập đúng project/branch/new-code scope.

Coverage tổng chỉ có ý nghĩa nếu tập test và class files tương ứng cùng snapshot. Không gộp report từ các commit hoặc build khác nhau chỉ vì chúng có cùng tên module.

## Cô lập workspace và artifact giữa các job

Job song song thường chạy trên runner hoặc workspace riêng. Không giả định file được tạo trong job này tự xuất hiện trong job khác. Cần truyền dữ liệu qua artifact hoặc cache có chủ đích.

### Artifact và cache có vai trò khác nhau

- **Artifact** truyền output của một lần chạy, ví dụ class files, test report, coverage report hoặc package. Nó cần gắn với run ID và commit SHA.
- **Cache** tái sử dụng dữ liệu để tăng tốc, ví dụ dependency cache hoặc compiler cache. Cache không nên là nguồn sự thật cho kết quả test hoặc artifact phát hành.

Không dùng cache thay cho artifact cần xác minh. Cache có thể bị eviction, stale hoặc được tạo bởi job có mức tin cậy khác. Nếu job sau cần output chính xác từ job trước, hãy dùng artifact có định danh và metadata rõ ràng.

### Tránh xung đột file

Các job không nên ghi đồng thời vào cùng đường dẫn dùng chung như `coverage.xml`, `analysis-report.json` hoặc `target/classes` trên một filesystem dùng chung. Có thể:

- Dùng workspace riêng cho mỗi job.
- Đặt output path theo module, shard ID hoặc run ID.
- Upload artifact riêng rồi merge ở bước sau.
- Dùng lock nếu công cụ bắt buộc thao tác trên tài nguyên dùng chung.
- Chỉ có một job chịu trách nhiệm tạo file tổng hợp cuối cùng.

Nếu hai job chạy cùng một lệnh build trong cùng workspace dùng chung, chúng có thể xóa hoặc ghi đè output của nhau. Cô lập workspace thường đơn giản và an toàn hơn việc cố chia sẻ thư mục build mutable.

## Quản lý tài nguyên và giới hạn mức song song

Chạy tất cả job cùng lúc có thể làm CI chậm hơn nếu chúng tranh chấp CPU, RAM, disk I/O, network hoặc quota runner. Một số analyzer Java tiêu thụ nhiều bộ nhớ; nhiều test suite đồng thời có thể làm database test quá tải; nhiều job tải dependency cùng lúc có thể làm registry hoặc network nghẽn.

Hãy đo tài nguyên và đặt giới hạn:

- Số job tối đa đồng thời theo repository/team.
- CPU và memory cho analyzer/test runner.
- Số worker/fork bên trong test framework.
- Số lần tải dependency đồng thời và cách dùng cache.
- Giới hạn database/container/service phụ trợ.
- Concurrency riêng cho PR, main branch, release và scheduled scan.
- Timeout và thời gian chờ runner trong queue.

Không nên tăng số runner mà không đo nút thắt. Nếu thời gian chờ chủ yếu do build hoặc một integration test chậm, thêm nhiều job lint có thể không cải thiện critical path.

### Chọn số worker hợp lý

Mức song song phù hợp phụ thuộc kích thước job và tài nguyên runner. Có thể bắt đầu từ mức vừa phải, đo CPU/memory/IO và thời gian hoàn thành, rồi điều chỉnh. Với test suite có tác dụng phụ dùng chung, chạy nhiều worker có thể tạo flaky test do xung đột dữ liệu hoặc thứ tự thực thi.

Một test độc lập cần quản lý dữ liệu, port, file tạm và tài nguyên dịch vụ riêng. Nếu test phụ thuộc trạng thái toàn cục, cần cô lập fixture hoặc chạy tuần tự phần đó cho đến khi có thể làm cho test an toàn khi chạy đồng thời.

## Tối ưu critical path thay vì chỉ tăng số job

Critical path là chuỗi phụ thuộc dài nhất quyết định thời điểm pipeline có thể hoàn tất. Để giảm thời gian tổng thể, hãy tìm job nằm trên đường này.

Ví dụ:

```text
Checkout (1m)
   |
Build (5m)
   |
   +--> Unit tests (8m) --> Coverage merge (1m) --+
   |                                               |
   +--> Bytecode analysis (6m) -------------------+--> Gate (1m)
   |                                               |
   +--> Integration tests (10m) -----------------+
```

Trong ví dụ, đường build → integration tests → gate có thể chi phối thời gian. Tối ưu lint từ 2 phút xuống 30 giây không thay đổi nhiều nếu lint không nằm trên critical path. Các cơ hội thường hữu ích:

- Giảm thời gian build hoặc dùng build cache có kiểm soát.
- Chạy test song song theo shard cân bằng.
- Giảm thời gian khởi tạo runner và tải dependency.
- Tách test nhanh để phản hồi sớm, test dài chạy ở nhánh chính hoặc lịch phù hợp.
- Tối ưu integration test và service phụ trợ.
- Chạy analyzer source-only song song với build nếu không cần bytecode.
- Tạo compile artifact một lần rồi dùng lại có xác minh ở các job phụ thuộc.

Đừng loại bỏ test hoặc rule quan trọng chỉ để rút ngắn critical path. Hãy giảm công việc dư thừa, tối ưu dữ liệu và cải thiện cách phân phối.

## Thứ tự phản hồi: fail-fast hay thu thập đầy đủ kết quả?

Fail-fast dừng pipeline sớm khi một điều kiện quan trọng thất bại. Nó tiết kiệm tài nguyên nhưng có thể làm developer phải chạy lại nhiều lần để biết các lỗi khác.

Ngược lại, cho các kiểm tra độc lập tiếp tục chạy sau một failure có thể cung cấp phản hồi đầy đủ trong một lần push. Ví dụ, build thất bại thì analyzer cần bytecode không thể chạy, nhưng secret scan và dependency scan vẫn có thể hoàn tất.

Một chính sách cân bằng:

- Dừng các bước phụ thuộc vào output không hợp lệ.
- Cho phép các nhánh độc lập tiếp tục nếu chi phí hợp lý.
- Hủy run cũ khi commit mới thay thế và kết quả cũ không còn hữu ích.
- Luôn chạy bước tổng hợp để báo rõ job nào pass, fail, skipped hoặc chưa có dữ liệu.
- Dùng fail-fast cho lỗi môi trường nền tảng khiến mọi nhánh đều không thể tin cậy.

Không để `continue-on-error` che giấu lỗi bắt buộc. Nếu một scanner được phép cảnh báo nhưng không chặn, hãy thể hiện nó là advisory trong policy và báo trạng thái riêng. Không chuyển failure thành success chỉ để các bước sau tiếp tục.

## Tổng hợp findings và Quality Gate

Các job phân tích có thể tạo kết quả khác nhau: lint, static analyzer, dependency scan, coverage, duplication và complexity. Bước tổng hợp cần biết điều kiện nào bắt buộc và điều kiện nào chỉ cung cấp thông tin.

### Gắn kết quả với cùng snapshot

Mỗi job nên ghi metadata tối thiểu:

- Repository/project key.
- PR ID hoặc branch.
- Source/head SHA và base SHA nếu có.
- Run ID và job ID.
- Phiên bản tool, rule/profile và cấu hình.
- Artifact/report name cùng digest hoặc định danh.
- Trạng thái hoàn tất và thời gian.

Nếu job lint phân tích SHA `A` nhưng test chạy SHA `B`, không được tổng hợp hai kết quả thành một quyết định cho PR mà không xác minh quan hệ. Với PR cập nhật liên tục, run cũ có thể bị superseded; chỉ kết quả của head hiện tại mới được dùng để quyết định merge.

### Xử lý kết quả thiếu hoặc không áp dụng

Quality Gate phải phân biệt:

| Trạng thái | Cách diễn giải |
|---|---|
| Pass | Kiểm tra đã chạy, dữ liệu hợp lệ và điều kiện đạt. |
| Fail | Kiểm tra đã chạy và phát hiện điều kiện không đạt. |
| Error | Công cụ không hoàn tất hoặc không thể đưa ra kết luận. |
| Missing | Report hoặc kết quả bắt buộc không tồn tại. |
| Skipped | Job không chạy; cần biết do policy hợp lệ hay do lỗi cấu hình. |
| Not applicable | Điều kiện không áp dụng theo quy tắc đã định nghĩa và được ghi nhận. |
| Cancelled/superseded | Run không còn là kết quả có thẩm quyền cho snapshot hiện tại. |

Missing, error và cancelled không đồng nghĩa pass. Nếu coverage report thiếu, không thể coi coverage bằng 100% hoặc bỏ qua gate mà không có chính sách. Nếu analyzer lỗi, cần báo lỗi pipeline hoặc trạng thái chưa đủ bằng chứng.

### Gate theo mã mới

Với PR, nên đánh giá findings và metric theo đúng new-code reference. Có thể yêu cầu:

- Không thêm vulnerability hoặc bug mới thuộc mức chặn.
- Coverage mã mới đạt mục tiêu.
- Duplication mới trong giới hạn.
- Complexity mới không vượt ngưỡng mà không có review.
- Các test bắt buộc hoàn tất.
- Scanner/report có đủ dữ liệu.

Findings legacy có thể được quản lý bằng baseline và backlog riêng. Không nên để job song song chỉ gửi metric tổng của toàn repository rồi dùng nó làm gate cho PR nếu chính sách yêu cầu new code.

## Quan sát và đo hiệu quả song song hóa

Sau khi triển khai, cần đo cả thời gian và chất lượng kết quả.

Các chỉ số vận hành hữu ích:

- Thời gian từ event đến khi runner bắt đầu.
- Thời gian thực thi từng job và thời gian chờ dependency.
- Tổng thời gian pipeline và critical path.
- Mức sử dụng CPU, RAM, disk, network và runner quota.
- Số job chạy song song trung bình và cao nhất.
- Số lần job retry, timeout, cancelled hoặc flaky.
- Tỷ lệ job bị bỏ qua hoặc thiếu artifact.
- Thời gian từ commit đến khi Quality Gate có kết quả.

Các chỉ số chất lượng cần theo dõi cùng:

- Số findings mới theo loại và severity.
- Coverage, duplication và complexity trên đúng new-code scope.
- Tỷ lệ report được nhập thành công.
- Số PR được merge khi mọi required checks đã hoàn tất.
- Số regression hoặc lỗi lọt qua sau khi rút ngắn pipeline.

Không đánh giá thành công chỉ bằng thời gian pipeline giảm. Nếu test shard bị bỏ sót hoặc scanner không còn chạy, pipeline có thể nhanh hơn nhưng chất lượng quyết định kém hơn. So sánh trước/sau trên cùng loại repository và cùng workload để tránh kết luận sai.

## Những lỗi thường gặp khi chạy song song

| Lỗi | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Analyzer chạy trước khi có bytecode | Thiếu dependency `needs` hoặc artifact chưa được chuyển. | Đặt build làm prerequisite và xác minh classpath. |
| Coverage thấp bất thường hoặc report rỗng | Test chưa hoàn tất, report sai path hoặc merge thiếu shard. | Kiểm tra test execution data, artifact và bước merge. |
| Report bị ghi đè | Nhiều job dùng chung output path. | Tách workspace và đặt tên theo module/shard/run ID. |
| Test flaky khi tăng worker | Dữ liệu, port hoặc fixture dùng chung. | Cô lập test resource, dùng dữ liệu riêng hoặc giảm song song cho nhóm test đó. |
| Pipeline nhanh nhưng gate pass sai | Job lỗi bị bỏ qua hoặc tổng hợp không kiểm tra trạng thái. | Kiểm tra mọi required result; missing/error không được coi là pass. |
| Runner quá tải | Quá nhiều job hoặc mỗi job dùng nhiều worker nội bộ. | Đặt giới hạn concurrency và đo tài nguyên. |
| Hai job phân tích hai commit khác nhau | Checkout nhánh di động hoặc run cũ chưa bị loại. | Pin source SHA từ event và xác minh trước khi tổng hợp. |
| Cache tạo kết quả không nhất quán | Cache dùng chung hoặc key không phản ánh toolchain/lockfile. | Điều chỉnh cache key và không dùng cache thay artifact. |
| Job tổng hợp không chạy sau failure | Điều kiện mặc định chỉ chạy khi upstream thành công. | Dùng cơ chế always/finally của CI nhưng vẫn đánh giá upstream result. |
| Matrix xanh dù thiếu shard | Không xác minh số job/test dự kiến. | Tổng hợp danh sách shard và xác nhận tất cả đã hoàn tất. |

## Quy trình thiết kế và triển khai

1. **Đo baseline thời gian:** lưu thời gian tổng, thời gian từng job, thời gian chờ và mức sử dụng runner.
2. **Liệt kê kiểm tra:** ghi rõ input, output, tool, report và điều kiện pass/fail của từng job.
3. **Xác định phụ thuộc:** phân biệt cần source, build output, test execution data, coverage report hay artifact.
4. **Vẽ DAG:** chỉ thêm cạnh khi thực sự có phụ thuộc dữ liệu hoặc thứ tự.
5. **Tách workspace và artifact:** xác định job nào tạo output, job nào tiêu thụ, cách đặt tên và metadata.
6. **Chọn mức song song:** dựa trên CPU/RAM, runner quota, thời gian và tính độc lập của test.
7. **Thiết kế tổng hợp:** chờ đủ kết quả bắt buộc, phân biệt missing/error/skipped và trả trạng thái đúng.
8. **Thử các tình huống lỗi:** một job fail, timeout, bị hủy, thiếu report, run cũ hoàn tất muộn và PR được cập nhật.
9. **So sánh hiệu quả:** đo critical path, tổng thời gian, độ ổn định và độ đầy đủ của findings/metrics.
10. **Triển khai dần:** áp dụng trên repository thí điểm, điều chỉnh concurrency rồi mở rộng.

## Ví dụ tổng hợp: PR trong monorepo Java

Một monorepo có ba module `identity`, `orders` và `reporting`. PR chỉ thay đổi module Orders nhưng có thể ảnh hưởng thư viện dùng chung. Pipeline cần kiểm tra nhanh mà vẫn giữ bằng chứng cho Quality Gate.

Nhóm thiết kế:

1. Checkout source SHA và xác định diff/base SHA.
2. Chạy lint, secret scan và dependency scan song song vì chúng đọc source/manifest và không cần bytecode.
3. Build module dùng chung và Orders theo dependency graph.
4. Sau build, chạy unit test Orders và bytecode analyzer song song trên workspace/artifact riêng.
5. Chạy contract test với module Identity nếu thay đổi API dùng chung; chạy Reporting nếu dependency graph hoặc contract cho thấy bị ảnh hưởng.
6. Hợp nhất JaCoCo execution data sau khi các test shard hoàn tất.
7. Nhập coverage, findings, duplication và complexity vào phân tích PR.
8. Bước tổng hợp xác nhận mọi job bắt buộc đã chạy trên cùng source SHA, report hợp lệ và Quality Gate đạt.

Nếu dependency scan phát hiện vulnerability mới, job vẫn hoàn tất và gửi finding dù unit test thất bại. Nếu build thất bại, bytecode analyzer và test phụ thuộc build được đánh dấu blocked; lint và dependency scan vẫn cung cấp phản hồi. Quality Gate tổng hợp thất bại vì build/test không đạt, đồng thời hiển thị các finding độc lập đã phát hiện.

Khi developer push commit mới, run cũ được đánh dấu superseded. Artifact và report cũ không được dùng cho head mới. Pipeline mới chạy lại trên SHA mới và chỉ công bố required status sau khi fan-in hoàn tất.

## Checklist chạy song song an toàn và hiệu quả

- [ ] Mỗi job có input/output và mục tiêu rõ ràng.
- [ ] DAG phản ánh đúng phụ thuộc dữ liệu, không tạo dependency thừa.
- [ ] Lint, dependency scan và source-only checks chạy độc lập khi phù hợp.
- [ ] Compile hoàn tất trước test hoặc analyzer cần bytecode.
- [ ] Coverage chỉ được tổng hợp sau khi test/report bắt buộc hoàn tất.
- [ ] Mọi job phân tích cùng source SHA và đúng base/new-code reference.
- [ ] Workspace và output path không xung đột giữa các job.
- [ ] Artifact gắn với run ID, module/shard và commit SHA.
- [ ] Cache không được dùng thay artifact hoặc chia sẻ không an toàn giữa trust level.
- [ ] Matrix/shard được xác minh đầy đủ; thiếu một shard không được coi là pass.
- [ ] Concurrency phù hợp với CPU, RAM, network và runner quota.
- [ ] Test dùng dữ liệu/port/tài nguyên riêng khi chạy đồng thời.
- [ ] Job tổng hợp chạy sau cả success/failure nhưng vẫn trả đúng trạng thái upstream.
- [ ] Missing report, analysis error, skipped và cancelled được phân biệt với pass.
- [ ] Quality Gate chỉ đánh giá khi đủ dữ liệu bắt buộc và gắn đúng commit.
- [ ] Run cũ bị superseded không thể ghi đè trạng thái hoặc report của run mới.
- [ ] Đã đo critical path, tổng thời gian, độ ổn định và chất lượng findings sau tối ưu.

Chạy song song các kiểm tra độc lập giúp rút ngắn phản hồi CI khi pipeline được tổ chức theo đúng quan hệ phụ thuộc. Hãy mô hình hóa công việc thành DAG, cho các nhánh độc lập chạy đồng thời, truyền build output và report bằng artifact có định danh, rồi tổng hợp mọi kết quả bắt buộc trước Quality Gate. Khi snapshot, workspace, resource và trạng thái lỗi được kiểm soát, nhóm có thể tăng tốc pipeline mà vẫn giữ coverage, findings và quyết định merge đáng tin cậy.
