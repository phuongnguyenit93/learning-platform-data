# Kết hợp kiểm tra chuẩn mã, mẫu lỗi và kiểm thử tự động

Kiểm tra chất lượng mã liên tục có hiệu quả khi nhiều lớp kiểm soát cùng hoạt động trên một thay đổi: chuẩn mã giúp phát hiện cách viết không nhất quán, rule phân tích tìm bug và rủi ro tiềm ẩn, mẫu lỗi đã biết kiểm chứng khả năng phát hiện của công cụ, còn kiểm thử tự động xác nhận hành vi của phần mềm. Các kết quả này được tổng hợp trong pipeline để nhóm đánh giá coverage, duplication, complexity, finding mới và quality gate trước khi merge.

Bài thực hành này kết hợp các lớp kiểm tra đó trong một quy trình từ commit đến pull request và CI. Người học sẽ thiết lập một repository mẫu, chọn quality profile, tạo fixture có lỗi và fixture an toàn, viết test tự động, tạo report coverage, chạy scanner, phân loại cảnh báo và xử lý quality gate. Mỗi bước đều yêu cầu lưu bằng chứng để có thể giải thích kết quả và tái lập lần chạy.

Mục tiêu không phải làm cho mọi công cụ cùng báo một loại cảnh báo. Mỗi lớp có nhiệm vụ riêng: formatter và linter kiểm tra quy ước; static analysis tìm vấn đề trong cấu trúc và luồng dữ liệu; fixture đã biết kiểm chứng rule; unit/integration test xác nhận hành vi; coverage cho biết phần mã được test thực thi; duplication và complexity hỗ trợ đánh giá khả năng bảo trì. Quality gate kết hợp các điều kiện phù hợp để đưa ra quyết định nhất quán.

## Kết quả cần đạt sau bài thực hành

Sau khi hoàn thành, người học có thể:

1. Xây dựng một luồng kiểm tra từ commit đến PR và CI.
2. Áp dụng formatter, linter và quality profile phù hợp với ngôn ngữ.
3. Tạo positive case, negative control và regression fixture để kiểm chứng rule.
4. Viết và chạy unit test cùng integration test cho thay đổi.
5. Tạo, xác minh và nhập coverage report từ đúng commit.
6. Đọc metric coverage, duplication và complexity theo đúng định nghĩa.
7. Phân loại finding theo loại vấn đề, độ tin cậy, tác động và trạng thái.
8. Thiết lập quality gate tập trung vào mã mới và xử lý riêng backlog cũ.
9. Điều tra pipeline fail, report thiếu hoặc kết quả phân tích không nhất quán.
10. Lưu evidence đủ để reviewer hiểu vì sao thay đổi được chấp nhận hoặc bị chặn.

## Bối cảnh thực hành

Ta giả định nhóm đang phát triển một dịch vụ xử lý đơn hàng. API nhận yêu cầu tạo đơn, kiểm tra dữ liệu đầu vào, tính tổng tiền và lưu đơn hàng. Repository có một số module cũ và một thay đổi mới bổ sung kiểm tra mã giảm giá.

Trong bài lab, nhóm muốn bảo đảm:

- Mã mới tuân theo quy ước đặt tên, định dạng và cấu trúc đã thống nhất.
- Dữ liệu đầu vào không thể tạo truy vấn SQL không an toàn.
- Quy tắc tính giá và mã giảm giá hoạt động đúng.
- Các nhánh nghiệp vụ quan trọng được kiểm thử.
- Coverage report phản ánh đúng source và test của commit đang phân tích.
- Không thêm duplication hoặc complexity vượt ngưỡng đã chọn.
- Finding có độ tin cậy và tác động cao trên mã mới được xử lý trước khi merge.
- Những issue lịch sử không làm toàn bộ pipeline ngừng hoạt động, nhưng vẫn có owner và kế hoạch xử lý.

Đây là một kịch bản minh họa. Khi áp dụng vào dự án thật, thay ngôn ngữ, framework, build tool, test runner và scanner bằng công nghệ mà repository đang sử dụng.

## Kiến trúc của luồng kiểm tra

Luồng thực hành gồm các bước chính:

~~~mermaid
flowchart TD
    A[Developer sửa mã] --> B[Format và lint]
    B --> C[Unit và integration tests]
    C --> D[Build và tạo coverage report]
    D --> E[Known-defect fixtures]
    E --> F[Static analysis và metrics]
    F --> G[Đối chiếu finding và report]
    G --> H[Quality gate trên mã mới]
    H --> I{Gate đạt?}
    I -->|Có| J[Review và merge]
    I -->|Không| K[Triage, sửa hoặc bổ sung bằng chứng]
    K --> B
    J --> L[Phân tích nhánh chính và cập nhật baseline]
~~~

Các lớp kiểm tra có thể chạy ở những thời điểm khác nhau:

| Lớp | Thời điểm phù hợp | Kết quả chính |
|---|---|---|
| Formatter | Khi lưu file, pre-commit hoặc CI | Source được định dạng nhất quán |
| Linter và rule chuẩn mã | IDE, commit, PR | Vi phạm quy ước và lỗi đơn giản |
| Unit test | Commit và PR | Hành vi của hàm hoặc module nhỏ |
| Integration test | PR hoặc pipeline có môi trường phù hợp | Tương tác giữa module và dependency |
| Known-defect fixtures | Khi đổi rule/profile/scanner hoặc theo lịch | Độ chính xác và regression của rule |
| Static analysis | PR và nhánh chính | Bug, security issue, code smell và finding |
| Coverage/duplication/complexity | Sau build và test | Metric chất lượng theo phạm vi đã định nghĩa |
| Quality gate | Sau khi phân tích hoàn tất | Pass, fail hoặc error theo policy |

Không nhất thiết chạy toàn bộ test tích hợp hoặc toàn bộ corpus trên mọi commit. Có thể phân tầng kiểm tra để phản hồi nhanh ở bước đầu và thực hiện phân tích đầy đủ trong CI.

## Chuẩn bị repository và phạm vi

Trước khi chạy công cụ, xác định rõ repository, module, source root, test root và công nghệ được sử dụng. Nếu scope không rõ, các metric và finding sẽ khó diễn giải.

### Cấu trúc repository minh họa

~~~text
order-service/
  src/
    main/
      java/
        com/example/orders/
          OrderController.java
          OrderService.java
          DiscountPolicy.java
          OrderRepository.java
    test/
      java/
        com/example/orders/
          OrderServiceTest.java
          DiscountPolicyTest.java
  quality/
    known-cases/
      positive/
      negative/
      regression/
    manifest.yml
  reports/
  pom.xml
  quality-config.properties
  .editorconfig
  .gitignore
~~~

Đây là một cách tổ chức ví dụ. Không đưa report sinh ra vào source scope nếu scanner không yêu cầu. Thư mục report nên được quản lý như artifact của pipeline hoặc được loại khỏi source analysis để tránh quét nhầm dữ liệu sinh ra.

### Ghi nhận baseline trước khi thay đổi

Trước khi thêm rule hoặc thay quality gate, chạy một lần phân tích baseline trên nhánh chính và lưu:

- Repository và commit SHA.
- Scanner, analyzer và plugin version.
- Quality profile và quality gate đang áp dụng.
- Source/test scope và exclusions.
- Build tool, compiler và dependency snapshot.
- Test status và coverage report status.
- Finding theo rule, severity và trạng thái.
- Coverage, duplication và complexity cùng định nghĩa metric.
- Module bị skip hoặc dữ liệu thiếu.

Baseline cho biết vấn đề nào đã tồn tại trước thay đổi. Không nên gán mọi finding xuất hiện trên PR là do PR tạo ra nếu chúng đã có từ trước.

## Bước 1 — Thiết lập chuẩn mã

Chuẩn mã cần đủ cụ thể để công cụ kiểm tra được và developer hiểu cách sửa. Nhóm nên thống nhất:

- Quy tắc định dạng và thụt lề.
- Cách đặt tên package, class, method, biến và hằng số.
- Quy ước import và thứ tự khai báo.
- Cách xử lý exception và resource.
- Giới hạn kích thước method/class nếu có.
- Quy ước logging và xử lý dữ liệu nhạy cảm.
- Quy tắc kiến trúc giữa controller, service và repository.

Không nên tạo một bộ quy tắc quá dài mà không có lý do. Chọn những quy tắc giúp mã dễ đọc, dễ review, an toàn và nhất quán với kiến trúc hiện tại.

### Phân biệt formatter và linter

Formatter tự động điều chỉnh cách trình bày theo cấu hình. Linter kiểm tra các pattern hoặc quy tắc có thể vi phạm chuẩn mã. Static analyzer có thể thực hiện phân tích sâu hơn về kiểu, luồng điều khiển hoặc dataflow.

| Công cụ/lớp | Ví dụ việc kiểm tra | Có nên tự sửa? |
|---|---|---|
| Formatter | Indentation, whitespace, line wrapping | Thường có thể tự động |
| Linter | Import thừa, biến không dùng, quy ước đặt tên | Có thể nếu quick fix an toàn |
| Static analysis | Null dereference, resource leak, dataflow | Cần review hướng sửa |
| Security analysis | Taint flow, authorization flaw, unsafe API | Cần xác minh ngữ cảnh và test |

### Cấu hình formatter nhất quán

Ví dụ một file EditorConfig:

~~~ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
trim_trailing_whitespace = true

[*.java]
indent_style = space
indent_size = 4
~~~

File này chỉ minh họa một số quy ước. Nếu dự án đã có formatter chuyên biệt, hãy dùng cấu hình chuẩn của nhóm và tránh để EditorConfig mâu thuẫn với formatter.

### Cấu hình linter và static rules

Với mỗi rule, cần ghi:

- Rule ID hoặc rule family.
- Mô tả hành vi cần phát hiện.
- Ngôn ngữ/framework được hỗ trợ.
- Severity và confidence nếu công cụ cung cấp.
- Tham số hoặc ngưỡng.
- Phạm vi áp dụng và exclusions.
- Cách khắc phục và ví dụ đúng/sai.
- Owner quản lý rule.

Ví dụ bảng quy tắc ban đầu:

| Nhóm | Rule minh họa | Mục tiêu |
|---|---|---|
| Correctness | Không bỏ qua kết quả null có thể xảy ra | Tránh lỗi runtime |
| Reliability | Đóng resource trong mọi đường thực thi | Tránh rò rỉ tài nguyên |
| Security | Không nối trực tiếp input vào SQL | Ngăn injection |
| Maintainability | Giới hạn complexity theo metric đã chọn | Giữ logic dễ hiểu |
| Duplication | Phát hiện block lặp vượt ngưỡng | Giảm chi phí sửa đổi |
| Style | Quy tắc naming/import/format | Tăng tính nhất quán |

Chỉ bật các rule đã được kiểm tra với ngôn ngữ và framework của repository. Rule chưa đủ tin cậy có thể bắt đầu ở chế độ observe hoặc warn.

## Bước 2 — Xây dựng quality profile theo mục tiêu

Quality profile là tập rule được áp dụng cho một ngôn ngữ hoặc project. Profile cần phản ánh mục tiêu kiểm soát của nhóm, không chỉ bật mọi rule có sẵn.

### Chia rule theo nhóm

Một profile thực hành có thể chia thành:

1. **Security:** secret, injection, access control, unsafe cryptography và dependency risk.
2. **Bug/correctness:** null handling, logic sai, resource leak và exception misuse.
3. **Reliability:** concurrency, timeout, resource exhaustion và lỗi xử lý trạng thái.
4. **Maintainability:** complexity, duplication, method/class size và readability.
5. **Style:** naming, formatting, import và quy ước nội bộ.

### Chọn chế độ phản hồi

| Chế độ | Ý nghĩa | Ví dụ |
|---|---|---|
| Block | Finding mới làm gate fail | Secret đã xác nhận hoặc injection có dataflow rõ |
| Require review | Cần người có chuyên môn xác nhận | Cảnh báo tác động cao nhưng confidence trung bình |
| Warn | Hiển thị cảnh báo và hướng dẫn | Complexity mới vượt ngưỡng |
| Observe | Thu thập dữ liệu để đánh giá | Rule heuristic mới chưa hiệu chỉnh |
| Exclude with rationale | Không áp dụng trong phạm vi được giải thích | Generated code không thuộc source cần kiểm tra |

Không nên dùng một chế độ cho tất cả rule. Confidence và impact cần được xem riêng. Finding có impact cao nhưng confidence thấp vẫn cần triage sớm, dù chưa phù hợp để tự động block.

### Mẫu profile nội bộ

~~~yaml
quality_profile:
  name: order-service-pr
  version: 1
  scope:
    language: java
    source: src/main/java
    tests: src/test/java
    exclusions:
      - "**/generated/**"
      - "**/build/**"
  rules:
    - family: confirmed-secret
      mode: block-new
      confidence: high
      impact: critical
    - family: sql-injection-dataflow
      mode: block-new
      confidence: high
      impact: high
    - family: null-dereference
      mode: require-review
      confidence: medium
      impact: high
    - family: cognitive-complexity
      mode: warn-new
      confidence: high
      impact: medium
    - family: duplicate-block
      mode: warn-new
      confidence: high
      impact: medium
~~~

Đây là policy minh họa, không phải schema của một sản phẩm scanner. Khi cấu hình thật, dùng rule key, severity và cú pháp được công cụ hỗ trợ.

## Bước 3 — Tạo bộ mẫu lỗi đã biết

Một bộ mẫu lỗi giúp kiểm chứng scanner có phát hiện đúng vấn đề và tránh báo nhầm trên mã an toàn hay không. Bộ mẫu phải độc lập với kết quả của công cụ đang đánh giá.

### Bốn nhóm fixture

| Nhóm | Mô tả | Vai trò |
|---|---|---|
| Positive | Có vấn đề đã được xác nhận | Đo khả năng phát hiện |
| Negative control | Mã an toàn cho rule mục tiêu | Đo false positive |
| Boundary | Gần ngưỡng hoặc phụ thuộc ngữ cảnh | Kiểm tra điều kiện biên |
| Regression | Lỗi từng bị bỏ sót hoặc báo nhầm | Ngăn lỗi cũ quay lại |

### Positive case: truy vấn SQL không an toàn

~~~java
public List<Order> findByCustomer(String customerId) {
    String sql = "SELECT * FROM orders WHERE customer_id = '" + customerId + "'";
    Statement statement = connection.createStatement();
    ResultSet result = statement.executeQuery(sql);
    return mapOrders(result);
}
~~~

Ground truth cần mô tả input không tin cậy, sink là truy vấn SQL và việc nối chuỗi không được tham số hóa. Rule kỳ vọng phải thuộc nhóm SQL injection hoặc taxonomy tương đương.

### Negative control: truy vấn có tham số

~~~java
public List<Order> findByCustomer(String customerId) {
    String sql = "SELECT * FROM orders WHERE customer_id = ?";
    PreparedStatement statement = connection.prepareStatement(sql);
    statement.setString(1, customerId);
    ResultSet result = statement.executeQuery();
    return mapOrders(result);
}
~~~

Scanner không nên báo SQL injection cho đường truy vấn này nếu framework/API được hỗ trợ và tham số được bind đúng. Negative control giúp phát hiện rule chỉ tìm chuỗi SQL mà không hiểu cách dữ liệu được truyền.

### Boundary case: complexity

Tạo hai method có complexity ở hai phía của ngưỡng đã thống nhất. Tính complexity theo đúng định nghĩa mà công cụ sử dụng. Không dùng một con số Cyclomatic Complexity để làm ground truth cho rule Cognitive Complexity.

### Regression case

Lưu lại một mẫu từng gây false positive hoặc false negative, kèm phiên bản scanner/profile và kết luận review. Khi nâng cấp analyzer, chạy lại toàn bộ regression cases.

### Manifest ground truth

~~~yaml
case_id: SEC-ORDER-001
label: positive
category: security
language: java
framework: jdbc
fixture_path: quality/known-cases/positive/sql-injection
expected:
  rule_family: sql-injection
  severity_minimum: high
  symbol: OrderRepository.findByCustomer
  evidence:
    - untrusted-input
    - dynamic-sql-concatenation
review:
  status: verified
  owner: application-security
  version: 1
~~~

Manifest là cấu trúc minh họa. Ground truth cần có reviewer độc lập, lý do và evidence. Không lưu secret hoặc dữ liệu khách hàng trong fixture.

### Đánh giá precision và recall

Ở cấp fixture hoặc finding, có thể phân loại:

- True Positive (TP): phát hiện đúng vấn đề đã biết.
- False Positive (FP): báo vấn đề mục tiêu trên mẫu an toàn.
- False Negative (FN): bỏ sót vấn đề đã biết.
- True Negative (TN): không báo rule mục tiêu trên negative control.

\[
\text{Precision} = \frac{TP}{TP + FP}
\]

\[
\text{Recall} = \frac{TP}{TP + FN}
\]

Ví dụ, scanner phát hiện đúng 18 trong 20 positive cases và báo nhầm 3 trong 30 negative controls:

- TP = 18
- FN = 2
- FP = 3
- Precision = 18 / 21 ≈ 85,7%.
- Recall = 18 / 20 = 90%.

Phải công bố đơn vị đếm là case hay finding instance. Không dùng accuracy làm chỉ số duy nhất vì số negative control có thể lớn và che khuất recall thấp. Nếu scanner không phân tích được một fixture, đánh dấu not evaluated thay vì tính thành false negative.

## Bước 4 — Viết kiểm thử tự động cho hành vi nghiệp vụ

Static analysis tìm các pattern và vấn đề có thể suy ra từ mã. Test tự động kiểm tra hành vi thực tế theo input/output và trạng thái hệ thống. Hai lớp bổ sung cho nhau.

Với chức năng mã giảm giá, xác định các trường hợp:

- Mã hợp lệ làm giảm đúng tỷ lệ.
- Mã không tồn tại bị từ chối.
- Mã hết hạn không được áp dụng.
- Tổng tiền không âm.
- Giá trị giảm không vượt quá tổng tiền.
- Mã không được áp dụng hai lần nếu policy cấm.
- Input rỗng hoặc sai định dạng được xử lý rõ ràng.

### Unit test

Unit test tập trung vào logic của DiscountPolicy, không cần database hoặc network thật.

~~~java
class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void appliesValidDiscount() {
        Money subtotal = Money.of(100);
        DiscountCode code = DiscountCode.validPercent("SAVE10", 10);

        Money result = policy.apply(subtotal, code);

        assertEquals(Money.of(90), result);
    }

    @Test
    void neverReturnsNegativeTotal() {
        Money subtotal = Money.of(50);
        DiscountCode code = DiscountCode.validFixed("SAVE80", 80);

        Money result = policy.apply(subtotal, code);

        assertEquals(Money.zero(), result);
    }
}
~~~

Đoạn mã chỉ minh họa ý tưởng. Cần điều chỉnh constructor, kiểu Money, assertion library và API theo dự án. Test nên xác minh hành vi quan sát được, không khóa chặt implementation nội bộ.

### Test biên và test âm

Một bộ test có ích cần bao gồm cả dữ liệu hợp lệ và không hợp lệ:

| Trường hợp | Input | Kết quả mong đợi |
|---|---|---|
| Discount phần trăm hợp lệ | 10% trên 100 | Tổng còn 90 |
| Discount bằng 0 | 0% | Tổng không đổi |
| Discount vượt 100% | 120% | Bị từ chối hoặc chuẩn hóa theo policy |
| Discount cố định lớn hơn subtotal | 120 trên 100 | Tổng không âm, theo policy |
| Code hết hạn | Ngày hiện tại sau expiry | Không áp dụng |
| Code không tồn tại | Unknown code | Lỗi nghiệp vụ rõ ràng |
| Subtotal âm | -10 | Bị từ chối |
| Input rỗng | Empty code | Không áp dụng và trả trạng thái phù hợp |

Kết quả mong đợi phải được xác định từ yêu cầu nghiệp vụ. Không tự chọn hành vi cho trường hợp biên nếu product rule chưa rõ.

### Integration test

Integration test kiểm tra sự phối hợp giữa controller, service, repository và database/test container. Nên xác minh:

- API trả đúng status code và response schema.
- Repository lưu đơn hàng và discount metadata đúng.
- Transaction rollback khi lưu thất bại.
- Authorization được áp dụng ở endpoint.
- Không có truy vấn động không an toàn.

Test tích hợp cần dữ liệu cô lập và cleanup rõ ràng. Tránh phụ thuộc database dùng chung có dữ liệu thay đổi giữa các lần chạy.

### Kiểm tra test có thực sự hữu ích

Một test pass không tự chứng minh logic đúng. Hãy xem:

- Assertion có kiểm tra kết quả quan trọng không?
- Test có thất bại khi cố tình thay đổi logic sai không?
- Test có kiểm tra cả positive và negative path không?
- Test có phụ thuộc thứ tự hoặc thời gian không?
- Test có bỏ qua assertion bằng điều kiện hoặc annotation không?
- Test report có ghi nhận test skip và failure không?

Mutation testing có thể hỗ trợ đánh giá chất lượng assertion nếu dự án có công cụ phù hợp. Đây là lớp bổ sung, không phải điều kiện bắt buộc cho mọi pipeline.

## Bước 5 — Build, test và tạo coverage report

Coverage phải được tạo từ test run của đúng commit và được ánh xạ vào đúng source. Trước khi nhập report, xác định metric cần dùng:

- Line coverage: tỷ lệ dòng có thể thực thi đã được chạy.
- Branch coverage: tỷ lệ nhánh điều kiện đã được thực thi.
- Condition coverage: mức bao phủ các điều kiện con nếu công cụ hỗ trợ.

Không so sánh hai số coverage nếu định nghĩa hoặc phạm vi khác nhau.

### Chạy build và test

Với ví dụ Maven:

~~~bash
./mvnw clean verify
~~~

Lệnh này chỉ là ví dụ. Dùng wrapper và task chuẩn của repository. Xác nhận build thực sự clean, test được thực thi và report được tạo sau khi test hoàn tất.

### Ví dụ cấu hình JaCoCo

Một dự án Java có thể dùng JaCoCo để tạo XML report. Cấu hình plugin phụ thuộc phiên bản Maven/JaCoCo và cách dự án quản lý lifecycle. Điều cần xác minh là report XML được tạo ở đúng module, sau test, và có thể được scanner nhập.

Đường dẫn ví dụ:

~~~text
target/site/jacoco/jacoco.xml
~~~

Không nên chỉ kiểm tra file tồn tại. Hãy kiểm tra report có dữ liệu, source path hợp lệ, module đúng và được tạo từ revision hiện tại.

### Tính coverage bằng ví dụ

Giả sử module có 200 dòng executable và 160 dòng được test thực thi:

\[
\text{Line coverage} = \frac{160}{200} \times 100 = 80\%
\]

Nếu 24 trong 30 branch được thực thi:

\[
\text{Branch coverage} = \frac{24}{30} \times 100 = 80\%
\]

Hai metric cùng bằng 80% trong ví dụ nhưng đo hai điều khác nhau. Một module có thể có line coverage cao mà branch coverage thấp nếu test chỉ đi qua một phía của các điều kiện.

### Kiểm tra provenance của report

Ghi nhận:

- Commit SHA của test checkout.
- Test run ID và trạng thái.
- Coverage tool/version.
- Report path và checksum nếu cần.
- Module và file nằm trong report.
- Thời điểm tạo report.
- Analysis ID nhận report.

Nếu report thiếu hoặc sai revision, không gán coverage bằng 0. Đánh dấu report missing/invalid và xử lý như lỗi dữ liệu đầu vào.

## Bước 6 — Chạy static analysis và các metric maintainability

Sau khi build và report sẵn sàng, chạy scanner với source, binary, test và report paths đúng. Ghi lại scanner version, project key, branch/PR metadata và quality profile.

### Kiểm tra duplication

Duplication có thể được đo bằng duplicated blocks, duplicated lines hoặc density. Cần hiểu:

- Ngưỡng token/dòng tối thiểu.
- File type nào được phân tích.
- Test/generated code có bị loại trừ không.
- Denominator dùng để tính density.
- Cách công cụ nhận diện block tương tự.

Ví dụ, nếu 90 dòng được xác định là duplicated trên tổng 3.000 dòng thuộc phạm vi:

\[
\text{Duplication density} = \frac{90}{3000} \times 100 = 3\%
\]

Chỉ so sánh với lần chạy khác nếu scope và định nghĩa duplication giống nhau. Không phải mọi đoạn lặp đều cần refactor; cần xem trách nhiệm module, coupling và khả năng thay đổi cùng nhau.

### Kiểm tra complexity

Complexity có thể là Cyclomatic Complexity, Cognitive Complexity hoặc số method vượt ngưỡng. Ghi rõ metric, ngưỡng và cấp tổng hợp.

Ví dụ:

- Cyclomatic Complexity ước lượng số đường đi độc lập trong luồng điều khiển.
- Cognitive Complexity chú trọng độ khó đọc hiểu của cấu trúc điều khiển.

Một method vượt ngưỡng là tín hiệu review, không tự động chứng minh thiết kế sai. Xem cả logic nghiệp vụ, test, phân phối complexity và khu vực thường xuyên thay đổi.

### Phân biệt metric với finding

Coverage, duplication và complexity thường là metric tổng hợp. Finding là một vị trí hoặc vấn đề cụ thể có thể được triage. Không cộng chúng thành một điểm duy nhất nếu không có mô hình được định nghĩa và kiểm chứng.

| Dữ liệu | Câu hỏi trả lời |
|---|---|
| Finding | Vấn đề cụ thể nằm ở đâu và cần xử lý thế nào? |
| Coverage | Test đã thực thi phần mã nào theo định nghĩa metric? |
| Duplication | Bao nhiêu mã trong scope bị xác định là trùng lặp? |
| Complexity | Luồng điều khiển hoặc cấu trúc mã có độ phức tạp ra sao? |
| Quality gate | Các điều kiện chính sách đã đạt hay chưa? |

## Bước 7 — Đối chiếu kết quả scanner với mẫu lỗi và test

Ở bước này, nhóm kiểm tra các lớp kết quả có nhất quán không.

### Đối chiếu fixture

Với mỗi known case:

1. Xác nhận fixture đã được build hoặc đưa vào scanner scope.
2. Kiểm tra analysis run complete.
3. So sánh finding thực tế với expected rule family.
4. Kiểm tra file, symbol và vùng mã.
5. Xác định false positive, false negative hoặc partial match.
6. Lưu kết quả theo corpus version và scanner version.

Không tính một fixture bị bỏ qua do build failure thành false negative. Hãy phân biệt not evaluated với missed detection.

### Đối chiếu test với finding

Một test có thể chứng minh lỗi được tái hiện, nhưng không thay thế static analysis. Ví dụ, test SQL injection có thể xác nhận input gây ra truy vấn sai trong môi trường test; scanner có thể tìm đường đi dữ liệu tương tự trên nhiều call path khác.

Ngược lại, static analysis báo một null dereference tiềm tàng nhưng test chưa tái hiện được. Cần xem luồng điều khiển, precondition và khả năng xảy ra trong runtime. Kết hợp hai nguồn evidence giúp triage tốt hơn.

### Đối chiếu coverage với test suite

Nếu test mới thêm nhưng coverage không thay đổi:

- Test có thực sự chạy không?
- Assertion có đi qua code path mới không?
- Coverage report có được tạo lại không?
- Report có đúng revision và module không?
- Scanner có nhập đúng report không?

Nếu coverage tăng nhưng test không có assertion hữu ích, cần xem test quality. Coverage chỉ cho biết mã đã được thực thi theo metric, không chứng minh kết quả được kiểm tra đúng.

## Bước 8 — Phân loại cảnh báo và triage

Một finding cần được phân loại trước khi quyết định sửa, chấp nhận rủi ro hay tạo ngoại lệ.

### Nhóm loại finding

| Loại | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Bug | Logic có thể sai, null, resource leak hoặc exception handling | Tái hiện bằng test và sửa nguyên nhân |
| Vulnerability | Có đường khai thác hoặc vi phạm ranh giới tin cậy | Review bảo mật và xử lý theo rủi ro |
| Code smell | Cấu trúc khó hiểu hoặc dễ gây lỗi khi sửa | Đánh giá thiết kế và kế hoạch refactor |
| Duplication | Block lặp vượt ngưỡng | Xem trách nhiệm và khả năng dùng chung |
| Complexity | Method/logic vượt ngưỡng | Xem cách tách nhánh và khả năng test |
| Coverage gap | Code path chưa được test thực thi | Bổ sung test có assertion phù hợp |
| Configuration/data issue | Thiếu report, sai scope hoặc phân tích partial | Sửa pipeline, không xử lý như bug trong source |

### Confidence và impact

Confidence cho biết mức chắc chắn của bằng chứng finding. Impact mô tả hậu quả nếu vấn đề tồn tại. Severity là nhãn phân loại của công cụ hoặc policy; priority là thứ tự xử lý trong bối cảnh dự án.

| Confidence | Impact | Phản hồi gợi ý |
|---|---|---|
| Cao | Cao | Ưu tiên xử lý; cân nhắc block finding mới |
| Trung bình/thấp | Cao | Triage sớm, bổ sung test hoặc review chuyên môn |
| Cao | Thấp/trung bình | Warn hoặc đưa vào backlog có kế hoạch |
| Thấp | Thấp | Observe, hiệu chỉnh rule hoặc loại trừ có lý do |

Finding confidence thấp nhưng impact tiềm tàng cao không được bỏ qua. Nó cần người có chuyên môn xác minh. Ngược lại, một metric complexity được đo chính xác nhưng tác động thấp không nhất thiết phải chặn merge.

### Quy trình triage

1. Mở finding và kiểm tra rule description.
2. Xác nhận file, symbol, line range và commit.
3. Kiểm tra source/sink hoặc điều kiện gây vấn đề nếu có.
4. Đối chiếu với test và fixture đã biết.
5. Đánh giá confidence, impact, exposure và phạm vi ảnh hưởng.
6. Chọn hành động: fix, review, warn, accept risk có thời hạn hoặc false positive.
7. Gán owner và deadline.
8. Sau sửa, chạy test và scanner lại để xác nhận finding được giải quyết.

Không đóng finding chỉ vì code đã thay đổi. Cần có bằng chứng sau sửa và kiểm tra không tạo regression.

## Bước 9 — Thiết lập quality gate cho PR

Quality gate là tập điều kiện để quyết định chất lượng của một analysis run. Trong thực hành với mã cũ, nên ưu tiên kiểm soát mã mới để không tạo thêm nợ kỹ thuật trong khi backlog lịch sử được xử lý dần.

### Ví dụ điều kiện gate

Một gate thực hành có thể yêu cầu:

- Không có vulnerability mới thuộc nhóm block đã xác minh.
- Không có bug mới ở mức nghiêm trọng theo policy.
- Coverage trên mã mới đạt ngưỡng của nhóm.
- Không tạo duplication mới vượt giới hạn đã thống nhất.
- Không thêm method mới vượt ngưỡng complexity nếu policy yêu cầu.
- Analysis run hoàn tất và report bắt buộc hợp lệ.

Ngưỡng phải dựa trên baseline và khả năng của dự án. Không chọn con số chỉ vì một tài liệu hoặc sản phẩm đưa ra mặc định.

### Ví dụ bảng quality gate

| Điều kiện | Phạm vi | Kết quả mong đợi |
|---|---|---|
| New critical/high security finding | Mã mới | 0 finding chưa được xử lý |
| New blocker/critical bug | Mã mới | 0 finding chưa được xử lý |
| New code line coverage | Mã mới | Đạt ngưỡng đã thống nhất |
| New duplication | Mã mới | Không vượt ngưỡng policy |
| New complexity | Method mới/thay đổi | Không vượt ngưỡng hoặc có review |
| Analysis status | Toàn bộ scope bắt buộc | Complete |
| Coverage report | Module cần coverage | Valid và đúng revision |

Quality gate không nên pass khi scanner chưa hoàn tất hoặc report bắt buộc bị thiếu. Trạng thái error khác với fail chất lượng: fail nghĩa là phân tích đã hoàn tất nhưng điều kiện không đạt; error nghĩa là không thể đánh giá đáng tin cậy.

### Phân biệt mã mới và mã cũ

Baseline cần được xác định rõ, ví dụ reference branch, previous version hoặc PR diff. Ghi lại base SHA, head SHA và cách xác định new code. Không thay baseline tùy tiện để làm gate pass.

Issue cũ nên được quản lý bằng backlog, owner, priority và kế hoạch xử lý. Khi một PR chạm vào module cũ, nhóm có thể yêu cầu xử lý thêm issue liên quan theo policy, nhưng cần phân biệt rõ issue lịch sử với issue mới do PR tạo ra.

## Bước 10 — Tích hợp các bước vào CI

Một pipeline có thể được tổ chức theo thứ tự:

1. Checkout commit chính xác.
2. Cài dependency bằng lockfile hoặc wrapper.
3. Chạy formatter check và linter.
4. Build sạch hoặc build theo chiến lược đã kiểm soát.
5. Chạy unit test.
6. Chạy integration test theo phạm vi.
7. Tạo test và coverage reports.
8. Build/run known-defect validation khi pipeline cần kiểm chứng rule.
9. Chạy scanner với source, binary, SCM metadata và report paths đúng.
10. Đợi quality gate và đọc trạng thái.
11. Lưu log, report và manifest làm evidence.

### Pseudocode pipeline

~~~yaml
stages:
  - validate
  - test
  - build
  - analyze
  - quality-gate

format-and-lint:
  stage: validate
  script:
    - ./mvnw spotless:check
    - ./mvnw checkstyle:check

unit-tests:
  stage: test
  script:
    - ./mvnw test
  artifacts:
    reports:
      junit: target/surefire-reports/*.xml

build-and-coverage:
  stage: build
  script:
    - ./mvnw clean verify
  artifacts:
    paths:
      - target/classes/
      - target/site/jacoco/jacoco.xml

static-analysis:
  stage: analyze
  needs:
    - build-and-coverage
  script:
    - ./scripts/verify-analysis-inputs.sh
    - ./scripts/run-scanner.sh

gate:
  stage: quality-gate
  needs:
    - static-analysis
  script:
    - ./scripts/wait-for-quality-gate.sh
~~~

Đây là ví dụ gần với cấu trúc pipeline phổ biến, không phải cấu hình dùng được nguyên trạng trên mọi CI provider. Cần thay syntax, plugin và lệnh bằng cấu hình thực tế. Nếu build task đã chạy test và coverage, tránh chạy lặp lại không cần thiết; nhưng phải xác nhận report được tạo đúng.

### Giữ revision nhất quán

Mọi artifact cần được gắn với commit SHA và pipeline ID. Scanner phải đọc source/bytecode và report từ cùng revision. Không tải artifact theo tên latest nếu có nhiều pipeline đồng thời.

Preflight nên kiểm tra:

- Checkout SHA đúng với revision dự kiến.
- Build artifact thuộc pipeline hiện tại.
- Source/binary paths tồn tại.
- Coverage report đúng commit và module.
- SCM metadata có đủ head/base/merge base theo nhu cầu.
- Scanner version và project identity đúng.

Nếu một điều kiện bắt buộc không đạt, dừng hoặc đánh dấu run invalid theo policy. Không tạo kết quả xanh giả khi dữ liệu đầu vào không đáng tin.

## Bước 11 — Xử lý tình huống pipeline thất bại

Không phải mọi pipeline fail đều là lỗi code. Phân loại nguyên nhân trước khi chuyển việc cho developer.

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Format/lint fail | Vi phạm chuẩn mã | Sửa source hoặc cập nhật policy sau review |
| Unit test fail | Hành vi không đạt expected result | Điều tra logic và test |
| Integration test fail | Tương tác module/dependency lỗi | Kiểm tra môi trường và contract |
| Build fail | Source hoặc dependency không build được | Sửa compile/build hoặc xác minh runner |
| Coverage report missing | Không có dữ liệu coverage hợp lệ | Sửa test/report path; không coi là 0 |
| Scanner error | Không thể hoàn tất phân tích | Kiểm tra token, server, input và log |
| Quality gate fail | Phân tích hoàn tất nhưng điều kiện không đạt | Triage finding/metric và sửa hoặc review |
| Quality gate pending/timeout | Chưa có kết quả cuối | Kiểm tra task ID, kết nối và timeout |
| Partial analysis | Một phần module bị bỏ qua | Xác minh scope và build; không coi là complete |

Khi pipeline fail, lưu job log và report trước khi retry. Nếu chạy lại, ghi attempt number để phân biệt kết quả ban đầu và kết quả sau khắc phục.

## Bước 12 — Đọc kết quả và lập evidence package

Một reviewer cần có đủ thông tin để trả lời:

- Commit nào được phân tích?
- Rule profile và quality gate nào có hiệu lực?
- Build/test có hoàn tất không?
- Coverage report có đúng revision không?
- Known cases được phát hiện ra sao?
- Finding mới nào còn mở?
- Metric thay đổi như thế nào so với baseline?
- Có ngoại lệ hoặc dữ liệu partial nào không?

### Evidence package đề xuất

~~~text
evidence/
  run-manifest.yml
  commit-and-scm.txt
  format-lint.log
  unit-test-report.xml
  integration-test-report.xml
  coverage-report.xml
  known-case-results.json
  scanner-summary.json
  findings.sarif
  quality-gate-result.json
  triage-notes.md
~~~

Tên và định dạng phụ thuộc công cụ. Không phải dự án nào cũng cần mọi file. Lưu artifact theo retention policy và tránh chứa secret, dữ liệu khách hàng hoặc source nhạy cảm không cần thiết.

### Manifest run minh họa

~~~yaml
run:
  pipeline_id: "1842"
  repository: order-service
  commit_sha: "4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6"
  branch: feature/discount-validation
  pull_request: "PR-142"
  status: complete
tools:
  formatter: "configured-version"
  linter: "configured-version"
  scanner: "configured-version"
  coverage: "JaCoCo configured-version"
policy:
  quality_profile: order-service-pr-v1
  quality_gate: new-code-gate-v1
  baseline: main
tests:
  unit: passed
  integration: passed
  coverage_report: valid
  known_cases: passed
metrics:
  line_coverage: 82.0
  branch_coverage: 76.0
  duplication_density: 2.4
  complexity_metric: cognitive
gate:
  status: passed
~~~

Các giá trị chỉ minh họa. Trong pipeline thật, lấy metadata từ công cụ và report; không tự điền số liệu giả vào báo cáo vận hành.

## Bài lab thực hành theo từng lượt

Phần này có thể được dùng như bài tập có hướng dẫn. Mỗi lượt tạo một thay đổi nhỏ để người học thấy tác động của từng lớp kiểm tra.

### Lượt A — Thiết lập chuẩn mã

1. Checkout nhánh thực hành từ commit đã xác định.
2. Thêm hoặc xác minh formatter config.
3. Chạy formatter check.
4. Tạo một vi phạm định dạng có chủ đích.
5. Chạy lại và ghi nhận lỗi.
6. Sửa định dạng và xác nhận bước kiểm tra pass.

**Bằng chứng cần lưu:** commit SHA, formatter version, command, log trước/sau và diff.

### Lượt B — Thêm rule và profile

1. Chọn một nhóm rule correctness và một nhóm security.
2. Xác minh rule hỗ trợ ngôn ngữ/framework.
3. Tạo positive case và negative control.
4. Chạy scanner trên fixture.
5. Đối chiếu finding với ground truth.
6. Ghi false positive, false negative và location accuracy.
7. Chọn rule nào có thể block, rule nào chỉ warn/observe.

**Bằng chứng cần lưu:** profile version, rule list, fixture manifest, scanner version và kết quả đối chứng.

### Lượt C — Bổ sung unit test

1. Viết test cho mã giảm giá hợp lệ.
2. Viết test cho mã hết hạn và mã không tồn tại.
3. Viết test biên cho subtotal bằng 0 và discount vượt subtotal.
4. Chạy test và xác nhận report.
5. Cố ý thay đổi logic để test thất bại.
6. Khôi phục implementation và chạy lại.

**Bằng chứng cần lưu:** test report, assertion quan trọng, log fail/pass và commit.

### Lượt D — Tạo coverage report

1. Chạy test với coverage collector.
2. Xác nhận XML report được tạo.
3. Kiểm tra module và file trong report.
4. So sánh line và branch coverage.
5. Thêm test cho nhánh chưa được thực thi.
6. Chạy lại và xác nhận metric thay đổi đúng.

**Bằng chứng cần lưu:** report gốc, generator version, commit SHA, test run ID và metric definition.

### Lượt E — Đánh giá duplication và complexity

1. Chạy scanner trên source scope đã xác định.
2. Mở một finding duplication và xác minh block.
3. Mở một method complexity cao và xác định metric.
4. Đánh giá có nên refactor hay không.
5. Nếu refactor, giữ nguyên hành vi bằng test.
6. Chạy lại và so sánh metric cùng finding.

**Bằng chứng cần lưu:** finding trước/sau, test result, metric definition và lý do refactor.

### Lượt F — PR quality gate

1. Tạo PR từ nhánh thực hành.
2. Xác nhận CI checkout đúng head/base SHA.
3. Chạy format, lint, tests, coverage và scanner.
4. Đợi quality gate hoàn tất.
5. Nếu gate fail, phân loại nguyên nhân.
6. Sửa finding mới hoặc bổ sung evidence.
7. Chạy lại và xác nhận gate.
8. Lưu evidence package cho reviewer.

**Bằng chứng cần lưu:** PR link/ID, pipeline ID, analyzed revision, analysis ID, gate result và triage notes.

## Bài tập tình huống: gate fail dù test pass

Một PR có tất cả unit test pass nhưng quality gate fail vì một finding SQL injection mới và coverage mã mới thấp hơn ngưỡng.

Hãy xử lý theo trình tự:

1. Xác nhận analysis run complete và finding thuộc đúng commit.
2. Mở finding, kiểm tra source, sink, dataflow và vị trí.
3. Đối chiếu với positive/negative fixtures.
4. Xác định input có thể bị kiểm soát từ bên ngoài không.
5. Sửa truy vấn bằng parameter binding nếu phù hợp với framework.
6. Bổ sung test cho hành vi truy vấn và dữ liệu biên.
7. Kiểm tra test thực sự đi qua code path mới.
8. Xác nhận coverage report được tạo lại từ commit mới.
9. Chạy scanner và kiểm tra finding đã biến mất.
10. Xác nhận gate pass và lưu evidence.

Nếu finding chỉ là heuristic và chưa có bằng chứng dataflow, không tự động đóng nó. Giao review bảo mật để xác minh. Nếu report coverage thiếu, sửa pipeline trước; không thêm test một cách mù quáng khi chưa biết dữ liệu coverage có hợp lệ hay không.

## Bài tập tình huống: scanner báo finding trên mã an toàn

Một negative control dùng PreparedStatement nhưng scanner vẫn báo SQL injection.

Các bước:

1. Xác nhận scanner đã phân tích đúng module và dependency.
2. Kiểm tra rule ID, message và source/sink được nhận diện.
3. Xác minh parameter binding thực sự được dùng ở đường gọi.
4. Kiểm tra framework version có được analyzer hỗ trợ không.
5. Chạy fixture tối thiểu với scanner version và profile hiện tại.
6. Ghi nhận false positive nếu được reviewer xác nhận.
7. Tạo issue hiệu chỉnh rule hoặc exception hẹp có expiry.
8. Giữ fixture trong regression suite để kiểm tra phiên bản sau.

Không loại trừ toàn bộ thư mục repository chỉ vì một finding sai. Exclusion phải hẹp và có lý do.

## Bài tập tình huống: coverage tăng nhưng gate vẫn fail

Coverage tổng tăng từ 78% lên 84%, nhưng gate vẫn fail vì coverage mã mới chỉ đạt 62%.

Điều này có thể hợp lý nếu gate đo riêng new code. Hãy kiểm tra:

- Metric gate dùng line hay branch coverage?
- New code baseline là reference branch hay PR diff?
- Report có bao phủ đúng module thay đổi không?
- Test mới có thực thi và assert hành vi của mã mới không?
- Generated/test code có bị đưa sai vào denominator không?

Không nên kết luận gate sai chỉ vì coverage tổng tăng. Cần hiểu metric và scope mà gate đang đánh giá.

## Bài tập tình huống: duplication giảm nhưng test thất bại

Sau refactor, duplication density giảm nhưng một integration test thất bại.

Không nên chấp nhận thay đổi chỉ vì metric tốt hơn. Ưu tiên xác minh hành vi:

1. Đọc assertion và dữ liệu test thất bại.
2. Xác định refactor có làm thay đổi contract hoặc transaction behavior không.
3. Kiểm tra các caller và module phụ thuộc.
4. Sửa implementation để giữ hành vi mong muốn.
5. Chạy lại unit và integration tests.
6. Chạy scanner và so sánh duplication/complexity.

Metric maintainability không được dùng để biện minh cho regression chức năng.

## Cách đọc kết quả tổng hợp

Một kết quả tốt cần được diễn giải theo từng lớp:

| Lớp | Kết quả | Câu hỏi review |
|---|---|---|
| Chuẩn mã | Pass | Có quy tắc nào bị disable hoặc bỏ qua không? |
| Unit test | Pass | Test có assertion đủ mạnh và bao phủ nhánh quan trọng không? |
| Integration test | Pass | Tương tác và contract có được kiểm tra không? |
| Known cases | Pass | Positive, negative và regression cases có được chạy đầy đủ không? |
| Coverage | Đạt ngưỡng | Đúng metric, scope và commit không? |
| Duplication | Trong giới hạn | Có block trùng quan trọng cần review không? |
| Complexity | Trong giới hạn | Có method quan trọng vượt ngưỡng không? |
| Static findings | Không còn finding block mới | Finding có bị suppress hoặc rule bị tắt không? |
| Quality gate | Passed | Run có complete và dữ liệu bắt buộc hợp lệ không? |

Gate pass là một tín hiệu chính sách đã đạt, không thay thế code review. Reviewer vẫn cần kiểm tra thiết kế, logic nghiệp vụ, khả năng vận hành, bảo mật và chất lượng test.

## Tiêu chí hoàn thành bài lab

Bài lab được xem là hoàn thành khi:

- Formatter và linter chạy trên đúng source scope.
- Quality profile có danh sách rule và chế độ phản hồi rõ.
- Known-case corpus có positive, negative và regression fixtures.
- Ground truth có reviewer và evidence.
- Unit test và integration test chạy được.
- Coverage report thuộc đúng commit và được scanner nhập hợp lệ.
- Duplication và complexity được diễn giải theo metric đã xác định.
- Finding được phân loại theo loại, confidence, impact và owner.
- Quality gate đánh giá mã mới theo baseline đã thống nhất.
- Pipeline phân biệt fail chất lượng với lỗi phân tích hoặc thiếu dữ liệu.
- Evidence package cho phép reviewer tái lập kết quả.

## Những lỗi thực hành thường gặp

- Chỉ chạy scanner mà không chạy test.
- Chỉ có positive fixture, không có negative control.
- Dùng output scanner làm ground truth.
- Coi coverage cao là bằng chứng test tốt.
- Không phân biệt line coverage và branch coverage.
- So sánh duplication hoặc complexity khác định nghĩa.
- Bật toàn bộ rule ở chế độ block khi chưa hiệu chỉnh.
- Dùng một severity để quyết định priority mà không xem confidence và impact.
- Để issue lịch sử làm PR mới bị chặn ngoài policy.
- Dùng report cũ hoặc artifact latest không gắn commit.
- Coi report missing là coverage bằng 0.
- Đánh dấu analysis complete khi một module bị skip.
- Suppress finding mà không có owner, lý do và thời hạn.
- Chỉ nhìn trạng thái gate mà không xem evidence.
- Refactor để giảm metric nhưng làm thay đổi hành vi nghiệp vụ.

## Checklist trước khi merge

- [ ] Commit SHA, branch và PR metadata đã được xác minh.
- [ ] Formatter và linter chạy thành công.
- [ ] Quality profile và rule version đúng với project.
- [ ] Positive, negative và regression fixtures đã chạy.
- [ ] Unit test pass và có assertion cho hành vi quan trọng.
- [ ] Integration test cần thiết đã hoàn tất.
- [ ] Coverage report được tạo từ đúng commit và đúng test run.
- [ ] Line/branch coverage được hiểu theo định nghĩa chính xác.
- [ ] Duplication và complexity được đánh giá theo scope đã thống nhất.
- [ ] Finding mới được triage và gán owner.
- [ ] False positive có evidence và xử lý theo phạm vi hẹp.
- [ ] Issue lịch sử được phân biệt với issue mới.
- [ ] Scanner analysis hoàn tất trên toàn bộ scope bắt buộc.
- [ ] Quality gate pass theo policy hiện hành.
- [ ] Không có report missing, invalid hoặc artifact sai revision.
- [ ] Evidence package và triage notes được lưu.
- [ ] Reviewer đã xem các thay đổi chức năng và rủi ro còn lại.

## Kết luận

Kết hợp chuẩn mã, mẫu lỗi đã biết và kiểm thử tự động tạo ra một quy trình kiểm tra nhiều lớp từ commit đến PR và CI. Formatter/linter giữ quy ước; quality profile tổ chức rule; positive, negative và regression fixtures kiểm chứng độ chính xác; unit/integration tests xác nhận hành vi; coverage, duplication và complexity cung cấp metric theo phạm vi đã định nghĩa; quality gate áp dụng chính sách nhất quán cho mã mới. Để kết quả đáng tin, mọi report phải gắn với đúng commit, test run và scope; finding cần được phân loại bằng evidence; dữ liệu thiếu hoặc analysis partial phải được xử lý như lỗi phân tích. Khi lưu manifest, report, log và quyết định triage, nhóm có thể tái lập kết quả, review thay đổi có căn cứ và cải thiện chất lượng mã liên tục mà không để backlog cũ che khuất rủi ro mới.
