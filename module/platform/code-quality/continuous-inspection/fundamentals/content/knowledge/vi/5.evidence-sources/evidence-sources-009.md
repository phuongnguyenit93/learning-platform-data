# Phân biệt dữ liệu đo được, suy luận của công cụ và đánh giá thủ công

Trong đánh giá chất lượng mã liên tục, một cảnh báo hoặc một con số chỉ có ý nghĩa khi nhóm hiểu **nó được tạo ra từ bằng chứng nào và giới hạn của bằng chứng đó là gì**. Báo cáo coverage, tỷ lệ duplication, chỉ số complexity, issue do static analyzer phát hiện và nhận xét của reviewer không phải cùng một loại thông tin. Chúng trả lời những câu hỏi khác nhau và cần được diễn giải theo cách khác nhau.

Có thể chia bằng chứng thành ba nhóm chính:

- **Dữ liệu đo được** ghi lại điều đã quan sát hoặc đếm được trong một lần chạy, chẳng hạn dòng lệnh đã được thực thi, số dòng được phân tích hoặc số lần kiểm thử thất bại.
- **Suy luận của công cụ** là kết luận mà scanner hoặc bộ phân tích rút ra từ mã, cấu hình và mô hình của nó, chẳng hạn cảnh báo có thể gây null dereference, đoạn mã trùng lặp hoặc vi phạm quy tắc phụ thuộc.
- **Đánh giá thủ công** là nhận định của con người dựa trên ngữ cảnh nghiệp vụ, kiến trúc, rủi ro vận hành và bằng chứng mà công cụ có thể không nhìn thấy.

Ba nhóm này bổ sung cho nhau. Dữ liệu đo được cho biết điều gì đã xảy ra trong phạm vi quan sát; suy luận của công cụ giúp tìm những vấn đề có khả năng tồn tại; đánh giá thủ công quyết định ý nghĩa và mức độ quan trọng trong bối cảnh thực tế. Một quy trình tốt ghi nhận rõ nguồn, thời điểm, phạm vi và người chịu trách nhiệm cho từng kết luận, sau đó dùng rule, quality profile và quality gate để áp dụng chính sách nhất quán.

## 1. Ba loại bằng chứng trả lời ba câu hỏi

| Loại bằng chứng | Câu hỏi chính | Ví dụ | Giới hạn thường gặp |
|---|---|---|---|
| Dữ liệu đo được | Điều gì đã được quan sát hoặc đếm trong lần chạy? | Test pass/fail, dòng/nhánh được thực thi, số dòng mã, thời gian build | Chỉ phản ánh phạm vi, dữ liệu đầu vào và môi trường đã chạy |
| Suy luận của công cụ | Từ mã và mô hình phân tích, công cụ cho rằng điều gì có thể sai hoặc vi phạm? | Cảnh báo null dereference, issue bảo trì, duplication, dependency có lỗ hổng, vi phạm kiến trúc | Có thể thiếu ngữ cảnh, bỏ sót vấn đề hoặc báo nhầm; phụ thuộc rule và phiên bản công cụ |
| Đánh giá thủ công | Vấn đề có ý nghĩa gì trong nghiệp vụ và hệ thống cụ thể? | Reviewer đánh giá luồng thanh toán, chấp nhận ngoại lệ có thời hạn, xác định mức độ ảnh hưởng | Phụ thuộc chuyên môn, thông tin sẵn có và tính nhất quán giữa người đánh giá |

Một số kết quả có cả phần đo và phần suy luận. Ví dụ, công cụ có thể đếm số dòng được thực thi từ coverage report rồi tính tỷ lệ coverage; tỷ lệ là metric được tính từ dữ liệu đo. Công cụ cũng có thể phân tích cấu trúc mã và suy ra rằng một đoạn có độ phức tạp cao. Vì vậy, khi cần độ chính xác, hãy ghi rõ dữ liệu đầu vào, phép tính và kết luận thay vì gọi tất cả là “số đo”.

## 2. Dữ liệu đo được: ghi nhận điều đã quan sát

Dữ liệu đo được xuất phát từ một hoạt động có thể quan sát, như chạy test, build, instrumentation hoặc đếm cấu trúc mã. Giá trị của nó phụ thuộc vào cách thu thập, phạm vi và điều kiện thực thi.

### Các ví dụ thường gặp

- **Kết quả kiểm thử:** số test được chạy, pass, fail, skipped hoặc error; thời lượng chạy; log và stack trace của test thất bại.
- **Coverage:** tập dòng hoặc nhánh được thực thi trong một lần chạy test, số dòng/nhánh được phủ và tổng số dòng/nhánh nằm trong phạm vi tính.
- **Quy mô mã:** số file, số dòng mã, số module hoặc số thành phần được phân tích theo bộ quy tắc đếm của công cụ.
- **Thời gian pipeline:** thời điểm bắt đầu/kết thúc, thời lượng build, test và phân tích; số lần retry.
- **Dependency inventory:** danh sách package, phiên bản được resolve và quan hệ phụ thuộc được đọc từ manifest/lockfile hoặc môi trường build.
- **Kết quả chạy quy tắc kiểm tra:** số lần một điều kiện kiểm tra được kích hoạt hoặc số vị trí được công cụ đếm theo định nghĩa đã cấu hình.

### Đo lường cần có ngữ cảnh

Một con số không kèm phạm vi rất dễ gây hiểu nhầm. Coverage 82% có thể là line coverage của toàn repository, branch coverage của một module, hoặc coverage riêng của mã mới. Ba giá trị này không thể thay thế cho nhau. Khi lưu metric, hãy ghi:

1. Tên metric và định nghĩa chính xác.
2. Giá trị, đơn vị và dữ liệu thành phần nếu có, ví dụ tử số và mẫu số.
3. Phạm vi: repository, module, file, mã mới hay toàn bộ mã.
4. Commit SHA, baseline, thời điểm và lần chạy tương ứng.
5. Công cụ, phiên bản, cấu hình và các đường dẫn bị loại trừ.
6. Điều kiện thực thi, ví dụ bộ test nào đã chạy và môi trường nào đã tạo báo cáo.

Ví dụ, thay vì chỉ ghi `coverage = 82%`, một bản ghi có thể thể hiện rõ:

```json
{
  "metric": "line_coverage",
  "covered_lines": 820,
  "coverable_lines": 1000,
  "value": 82.0,
  "unit": "percent",
  "scope": "new_code",
  "commit_sha": "8f2c1a7d...",
  "test_suite": "required-pr-tests",
  "report_status": "present"
}
```

Đây là ví dụ cấu trúc, không phải ngưỡng chất lượng khuyến nghị. Khi report thiếu, không thể kết luận coverage bằng 0 hoặc đạt 100%; trạng thái đúng là thiếu dữ liệu hoặc chưa đánh giá được.

## 3. Suy luận của công cụ: kết luận theo rule và mô hình phân tích

Static analyzer, linter, dependency scanner và công cụ kiểm tra kiến trúc không chỉ ghi lại sự kiện. Chúng áp dụng rule, mô hình dữ liệu và thuật toán để xác định những cấu trúc đáng nghi hoặc vi phạm chính sách.

Ví dụ:

- Static analyzer phát hiện một biến có thể là null tại thời điểm gọi phương thức.
- Rule complexity cảnh báo một hàm có nhiều nhánh điều khiển hoặc khó theo dõi.
- Duplication detector kết luận một số khối mã giống nhau theo thuật toán so khớp của nó.
- Dependency scanner đối chiếu package và phiên bản với cơ sở dữ liệu lỗ hổng, sau đó báo một dependency thuộc dải phiên bản bị ảnh hưởng.
- Architecture test nhận diện module `domain` import trực tiếp package `infrastructure`, trái với quy tắc phụ thuộc.

Kết quả này là một **finding cần được xác minh trong ngữ cảnh**, không mặc nhiên là bằng chứng rằng lỗi đã xảy ra trong production. Công cụ có thể phân tích tĩnh mà không chạy chương trình; do đó, nó thường dự báo khả năng hoặc chỉ ra vi phạm cấu trúc. Mặt khác, công cụ cũng có thể bỏ sót lỗi nếu rule không bao phủ mẫu triển khai, dữ liệu đầu vào hoặc luồng thực thi.

### Vì sao công cụ có thể báo nhầm hoặc bỏ sót?

- **Thiếu ngữ cảnh:** công cụ không biết một giá trị đã được validate ở tầng trước, một nhánh chỉ chạy sau khi có quyền, hoặc một API có hợp đồng đặc thù.
- **Giới hạn mô hình:** phân tích luồng dữ liệu, reflection, dynamic dispatch, macro, generated code hoặc framework có thể không đầy đủ.
- **Cấu hình chưa phù hợp:** rule bị tắt, tham số quá lỏng/quá chặt, đường dẫn bị loại trừ hoặc profile chưa áp dụng đúng module.
- **Dữ liệu tham chiếu chưa cập nhật:** dependency scanner có thể sử dụng feed lỗ hổng chưa đồng bộ hoặc chưa nhận diện đúng package/phiên bản.
- **Định danh hoặc mapping không chính xác:** file được đổi tên, source map sai hoặc parser diễn giải báo cáo không đúng có thể làm finding trỏ sai vị trí.
- **Khác biệt phiên bản:** scanner hoặc rule thay đổi thuật toán có thể làm kết quả khác dù commit không đổi.

Một finding nên giữ rule ID, mô tả, vị trí, severity, fingerprint, scanner version, profile và artifact nguồn. Các thông tin này giúp reviewer hiểu công cụ đã suy luận từ đâu và tái kiểm tra khi cần.

### Severity không đồng nghĩa với xác suất hay rủi ro thực tế

Severity thường biểu thị mức độ nghiêm trọng mà rule hoặc công cụ gán cho một loại vấn đề theo cách phân loại của nó. Severity không nhất thiết là xác suất lỗi xảy ra, mức độ dễ khai thác hay tác động cụ thể trong hệ thống hiện tại. Một cảnh báo mức cao vẫn cần xem điều kiện thực thi và phạm vi ảnh hưởng; một cảnh báo mức thấp cũng có thể quan trọng nếu nằm trên luồng nghiệp vụ nhạy cảm.

Nhóm nên tách các thuộc tính như `severity`, `confidence`, `exploitability` hoặc `business_impact` nếu công cụ và quy trình có cung cấp. Không tự suy ra confidence từ severity. Nếu scanner không đưa ra confidence, để trống hoặc ghi rõ không có dữ liệu.

## 4. Đánh giá thủ công: đặt kết quả vào bối cảnh hệ thống

Con người có thể xem xét thông tin mà công cụ không có, ví dụ quy tắc nghiệp vụ, cam kết với khách hàng, mức độ nhạy cảm của dữ liệu, cách vận hành và lý do kiến trúc. Đánh giá thủ công thường xuất hiện trong code review, phân tích nguyên nhân, threat/risk review, quyết định ngoại lệ và xác nhận false positive.

Một đánh giá thủ công tốt cần nêu:

- **Đối tượng được xem xét:** commit/PR, file, finding, metric hoặc quyết định cụ thể.
- **Bằng chứng đã xem:** đoạn mã, test, log, tài liệu hợp đồng, sơ đồ kiến trúc hoặc kết quả kiểm tra liên quan.
- **Ngữ cảnh:** luồng nghiệp vụ, điều kiện triển khai, dữ liệu đầu vào và thành phần bị ảnh hưởng.
- **Nhận định:** vấn đề có thật hay không, mức độ ảnh hưởng, khả năng khai thác hoặc tác động vận hành.
- **Quyết định và lý do:** sửa ngay, tạo việc theo dõi, chấp nhận rủi ro có thời hạn, hoặc đánh dấu false positive.
- **Người đánh giá và thời điểm:** ai chịu trách nhiệm và khi nào nhận định được đưa ra.

Ví dụ, scanner báo một dependency có lỗ hổng. Reviewer kiểm tra cây phụ thuộc và xác định gói đó được kéo vào gián tiếp. Nhóm kiểm tra thêm đường đi thực thi và xác nhận chức năng bị ảnh hưởng có nhận dữ liệu từ đầu vào không tin cậy. Nhận định cuối cùng cần lưu các bằng chứng và điều kiện đã kiểm tra. Nếu nhóm quyết định tạm hoãn nâng cấp, ngoại lệ cần có người chịu trách nhiệm, biện pháp giảm thiểu và thời điểm xem xét lại.

Đánh giá thủ công cũng có thể sai. Reviewer có thể bỏ qua nhánh hiếm, hiểu nhầm hợp đồng hoặc dựa vào thông tin đã lỗi thời. Với quyết định có tác động lớn, nên yêu cầu người có chuyên môn phù hợp, kiểm tra chéo hoặc bằng chứng chạy được như test và reproduction steps.

## 5. Phân biệt bằng chứng, metric và kết luận

Trong báo cáo chất lượng, thường có nhiều tầng thông tin. Cần tách chúng để tránh trình bày một kết luận như thể nó là quan sát trực tiếp.

```mermaid
flowchart TD
    A[Dữ liệu đầu vào và quan sát] --> B[Phép tính / tổng hợp metric]
    A --> C[Rule và mô hình phân tích]
    B --> D[Chỉ số chất lượng]
    C --> E[Finding / suy luận của công cụ]
    D --> F[Đánh giá theo chính sách]
    E --> F
    G[Ngữ cảnh và đánh giá thủ công] --> F
    F --> H[Quyết định: sửa, chấp nhận, theo dõi hoặc chặn]
```

Ví dụ với coverage:

1. **Dữ liệu quan sát:** báo cáo test ghi nhận những dòng/nhánh nào đã được thực thi.
2. **Metric:** công cụ tính tỷ lệ dòng/nhánh được phủ trong phạm vi được chọn.
3. **Đánh giá theo chính sách:** quality gate so metric với điều kiện đã cấu hình.
4. **Đánh giá thủ công:** reviewer xem các nhánh chưa được kiểm thử có ảnh hưởng đến hành vi quan trọng hay không và test hiện tại có assertion phù hợp không.

Coverage là chỉ số về mức thực thi, không phải bằng chứng trực tiếp rằng test đã kiểm tra đúng kết quả. Test có thể chạy qua một dòng nhưng không có assertion có ý nghĩa. Ngược lại, một nhánh ít được thực thi có thể không quan trọng trong thay đổi hiện tại, nhưng cần quyết định dựa trên phân tích rủi ro thay vì bỏ qua chỉ vì tỷ lệ tổng thể cao.

Ví dụ với duplication:

1. **Dữ liệu đầu vào:** scanner đọc các file thuộc phạm vi phân tích.
2. **Suy luận của công cụ:** thuật toán nhận diện hai hoặc nhiều khối mã tương đồng theo ngưỡng đã cấu hình.
3. **Metric:** hệ thống tính số dòng hoặc tỷ lệ duplication trên tổng phạm vi có thể phân tích.
4. **Đánh giá thủ công:** reviewer xác định các đoạn giống nhau có cùng ý nghĩa nghiệp vụ hay chỉ trùng hình thức; việc trích xuất abstraction có làm thiết kế dễ hiểu hơn không.

Một cảnh báo duplication không tự chứng minh rằng cần tạo một hàm dùng chung. Có trường hợp đoạn mã giống nhau nhưng thuộc hai chính sách nghiệp vụ khác nhau và nên thay đổi độc lập.

Ví dụ với complexity:

1. **Dữ liệu đầu vào:** cấu trúc hàm và luồng điều khiển trong source code.
2. **Suy luận/đo lường của công cụ:** tính cyclomatic complexity hoặc cognitive complexity theo định nghĩa của công cụ.
3. **Finding:** cảnh báo hàm vượt ngưỡng cấu hình.
4. **Đánh giá thủ công:** xem nhánh nào đại diện cho quy tắc nghiệp vụ, có thể tách trách nhiệm hay cần giữ cùng nhau để logic dễ theo dõi.

Complexity cao là tín hiệu để xem xét, không tự động chứng minh hàm có lỗi. Complexity thấp cũng không đảm bảo logic đúng hoặc dễ hiểu.

## 6. Dùng bằng chứng để phân loại cảnh báo

Khi một cảnh báo xuất hiện, hãy kiểm tra theo trình tự để tránh quyết định vội vàng:

1. **Xác định nguồn:** đây là dữ liệu đo, finding do công cụ suy luận, hay nhận xét của người review? Nếu là kết quả tổng hợp, tìm dữ liệu đầu vào và phép tính.
2. **Xác nhận đúng phiên bản:** kiểm tra commit SHA, scanner version, rule/profile version, baseline và thời điểm chạy.
3. **Đọc phạm vi:** xác định module, file, mã mới hay toàn bộ mã; xem exclusions và dữ liệu có bị thiếu không.
4. **Kiểm tra bằng chứng gốc:** mở dòng mã, test report, dependency tree, log hoặc artifact liên quan thay vì chỉ dựa vào thông báo tóm tắt.
5. **Tái hiện khi cần:** chạy test mục tiêu, tạo reproduction nhỏ hoặc chạy lại scanner với cùng cấu hình nếu kết quả chưa rõ.
6. **Bổ sung ngữ cảnh thủ công:** xác định luồng nghiệp vụ, điều kiện thực thi, tác động và biện pháp hiện có.
7. **Ghi quyết định:** sửa, theo dõi, chấp nhận ngoại lệ, false positive hoặc yêu cầu thêm dữ liệu; nêu rõ lý do và người chịu trách nhiệm.

| Phân loại | Bằng chứng cần có | Cách xử lý phù hợp |
|---|---|---|
| Vấn đề xác nhận được | Finding có vị trí và đường đi hợp lý; test hoặc reproduction hỗ trợ khi phù hợp | Sửa, bổ sung test và xác minh lại trên commit mới |
| False positive | Bằng chứng cho thấy điều kiện cảnh báo không thể xảy ra hoặc rule không áp dụng trong ngữ cảnh này | Ghi lý do, người xác nhận và suppression có phạm vi hẹp nếu cần |
| Cảnh báo chưa đủ dữ liệu | Thiếu report, dependency tree, source mapping hoặc ngữ cảnh cần thiết | Thu thập thêm dữ liệu; giữ trạng thái chưa đánh giá |
| Rủi ro được chấp nhận | Đánh giá tác động, biện pháp giảm thiểu, chủ sở hữu và thời hạn xem xét | Tạo ngoại lệ có kiểm soát, lưu vết và rà soát đúng hạn |
| Vấn đề cũ ngoài thay đổi | Lịch sử run hoặc baseline chứng minh issue đã tồn tại trước PR | Ghi nhận và ưu tiên theo kế hoạch; tránh quy kết sai cho thay đổi mới |

Không dùng nhãn false positive chỉ vì việc sửa tốn thời gian hoặc vì gate đang chặn PR. False positive có nghĩa là cảnh báo không phản ánh vấn đề trong ngữ cảnh đã kiểm tra; quyết định đó cần có lý do kỹ thuật.

## 7. Kết nối bằng chứng với rule, quality profile và quality gate

**Rule** xác định điều kiện cần tìm. **Quality profile** chọn tập rule và cấu hình áp dụng cho ngôn ngữ hoặc phạm vi. **Quality gate** đánh giá kết quả theo các điều kiện chất lượng đã thống nhất. Ba thành phần này tạo chính sách tự động, nhưng không làm biến mất nhu cầu kiểm tra nguồn bằng chứng.

Ví dụ, profile bật rule phát hiện việc bỏ qua kết quả lỗi từ một API. Scanner báo finding ở một dòng mã. Gate được cấu hình để chặn issue mới ở mức độ nhất định. Khi gate thất bại, nhóm cần xem finding, rule ID, đoạn mã và luồng xử lý để xác nhận mức độ ảnh hưởng. Gate cung cấp quyết định theo chính sách; nó không thay reviewer thực hiện phân tích ngữ cảnh.

Với metric, quality gate cần ghi rõ metric nào, phạm vi nào, baseline nào và điều kiện nào. Nếu gate xét coverage mã mới, báo cáo phải chứng minh phạm vi mã mới được xác định đúng. Nếu gate xét duplication, phải biết công cụ loại trừ generated code hoặc file nào. Nếu gate xét complexity, phải biết loại complexity và đơn vị được đo.

Không phải mọi đánh giá thủ công đều có thể chuyển thành rule. Các nhận định phụ thuộc nghiệp vụ hoặc mức độ chấp nhận rủi ro thường cần con người quyết định. Tuy nhiên, những phần có thể chuẩn hóa nên được tự động hóa: ví dụ yêu cầu có owner và ngày hết hạn khi chấp nhận ngoại lệ, hoặc yêu cầu liên kết issue với PR trước khi đóng cảnh báo.

## 8. Ghi nhận nguồn gốc và mức độ tin cậy

Mỗi kết quả nên có provenance (nguồn gốc) để người khác biết ai hoặc thành phần nào tạo ra nó, từ dữ liệu nào và trong điều kiện nào.

Với dữ liệu đo được, lưu công cụ thu thập, thời điểm, phạm vi, phiên bản và report gốc. Với suy luận công cụ, lưu scanner, rule ID, profile, tham số, fingerprint và vị trí. Với đánh giá thủ công, lưu người đánh giá, thời điểm, bằng chứng tham chiếu, nhận định và quyết định.

Có thể biểu diễn một bản ghi đánh giá như sau:

```yaml
assessment:
  subject:
    repository: payments-service
    commit: 8f2c1a7d
    pull_request: 248
  evidence:
    type: tool_finding
    source: static-analyzer
    scanner_version: x.y.z
    rule_id: error-handling-required
    profile_version: backend-profile-17
    artifact: reports/static-analysis.json
  review:
    status: confirmed
    rationale: "Kết quả lỗi từ cổng thanh toán bị bỏ qua ở luồng xử lý chính."
    reviewer_role: code-owner
    reviewed_at: "2026-04-18T09:10:00Z"
  decision:
    action: fix_required
```

Ví dụ chỉ minh họa cấu trúc. Trong hệ thống thực tế, tránh ghi thông tin cá nhân không cần thiết; có thể lưu ID người đánh giá hoặc vai trò theo chính sách audit. Nếu sử dụng nhãn confidence, định nghĩa rõ cách tạo và ý nghĩa của nó. Không gán một con số confidence chủ quan chỉ để báo cáo trông có vẻ định lượng.

## 9. Theo dõi xu hướng mà không đánh đồng các loại bằng chứng

Dashboard chất lượng nên trình bày riêng dữ liệu đo, finding tự động và đánh giá thủ công. Có thể kết hợp chúng trong một màn hình nhưng phải cho biết nguồn và thời điểm cập nhật.

Ví dụ các góc nhìn hữu ích:

- **Dữ liệu đo:** coverage line/branch, số test pass/fail, thời lượng pipeline và phạm vi file được phân tích.
- **Suy luận của công cụ:** issue mới theo rule/severity, duplication được phát hiện, hàm vượt ngưỡng complexity, dependency bị cảnh báo và vi phạm kiến trúc.
- **Đánh giá thủ công:** số finding đã xác nhận, false positive, ngoại lệ đang có hiệu lực, ngoại lệ quá hạn và quyết định đang chờ owner.
- **Kết quả chính sách:** tỷ lệ PR đạt gate, các điều kiện gate thường thất bại và thời gian từ lúc phát hiện đến khi xử lý.

Khi so sánh theo thời gian, giữ cùng định nghĩa metric, scanner version hoặc ghi lại mốc thay đổi. Nếu thay quality profile, rule hoặc baseline, cần đánh dấu sự kiện đó trên biểu đồ. Một đợt tăng số issue có thể do code mới kém chất lượng, nhưng cũng có thể do scanner nâng cấp và bật thêm rule. Dữ liệu lịch sử cấu hình giúp phân biệt hai nguyên nhân.

Không nên dùng một điểm tổng hợp duy nhất để xếp hạng chất lượng giữa các nhóm nếu cách đo, loại ứng dụng và phạm vi kiểm tra khác nhau. Nếu cần score, công bố công thức, trọng số, dữ liệu đầu vào và giới hạn diễn giải. Các chỉ số nên hỗ trợ quyết định cải tiến thay vì trở thành mục tiêu khiến nhóm tối ưu con số mà bỏ qua rủi ro thật.

## 10. Ví dụ tổng hợp: PR bổ sung chức năng thanh toán

Một PR bổ sung chức năng thanh toán. CI chạy test và tạo coverage report; báo cáo ghi nhận 840 trên 1.000 dòng có thể phủ được thực thi. Đây là dữ liệu đầu vào cho metric line coverage 84% trong phạm vi đã chọn. Cùng lần chạy, static analyzer phát hiện kết quả lỗi từ API thanh toán có thể bị bỏ qua. Dependency scanner cảnh báo thư viện HTTP thuộc dải phiên bản có lỗ hổng. Reviewer nhận thấy module nghiệp vụ gọi thẳng adapter của nhà cung cấp, trái với ranh giới kiến trúc đã thống nhất.

Nhóm phân loại từng bằng chứng:

1. **Coverage:** kiểm tra report và baseline để xác nhận phạm vi; xem nhánh quan trọng nào chưa được test. Nếu test chỉ chạy qua dòng mà không xác nhận kết quả nghiệp vụ, bổ sung assertion.
2. **Finding xử lý lỗi:** đọc rule và luồng mã; chạy test cho trường hợp API trả lỗi. Nếu đường đi thực sự bỏ qua lỗi, xác nhận finding và sửa.
3. **Cảnh báo dependency:** kiểm tra dependency tree, phiên bản bị ảnh hưởng và bản vá; đánh giá cách ứng dụng sử dụng thư viện rồi nâng cấp hoặc ghi nhận ngoại lệ có kiểm soát nếu chưa thể cập nhật.
4. **Nhận xét kiến trúc:** đối chiếu quy tắc phụ thuộc và sơ đồ module; chuyển giao tiếp sang interface/cổng được phép và để adapter triển khai hợp đồng đó.

Sau khi sửa, CI chạy trên commit mới và lưu một inspection run mới. Nhóm so sánh metric và findings giữa hai run, xem cấu hình có giữ nguyên không, rồi đánh giá quality gate. Lịch sử vẫn giữ report và quyết định trước đó để giải thích tại sao PR từng bị chặn.

Ví dụ cho thấy không nên gộp mọi kết quả thành “scanner nói mã xấu”. Coverage là metric dựa trên dữ liệu thực thi; finding là suy luận theo rule; nhận xét kiến trúc là đánh giá dựa trên quy ước của hệ thống. Mỗi loại cần cách xác minh riêng, nhưng cùng đóng góp vào quyết định chất lượng cuối cùng.

## 11. Nguyên tắc áp dụng trong nhóm

- Gắn mọi metric và finding với commit, inspection run, phạm vi, phiên bản công cụ và cấu hình đã áp dụng.
- Phân biệt dữ liệu gốc, phép tính, suy luận và quyết định của con người trong báo cáo.
- Không xem coverage cao là bằng chứng kiểm thử đúng; không xem finding tự động là lỗi đã xác nhận; không xem nhận xét thủ công là đúng nếu thiếu căn cứ.
- Khi phân loại cảnh báo, mở artifact và ngữ cảnh liên quan; tái hiện vấn đề khi mức độ ảnh hưởng hoặc tính đúng chưa rõ.
- Ghi lý do, người chịu trách nhiệm và thời điểm xem xét lại cho false positive hoặc ngoại lệ.
- Giữ lịch sử run và snapshot cấu hình để có thể giải thích thay đổi kết quả theo thời gian.
- Dùng quality gate cho điều kiện có thể tự động kiểm chứng; chuyển các quyết định cần ngữ cảnh nghiệp vụ đến đúng người có trách nhiệm.
- Xem xu hướng như tín hiệu cải tiến, đồng thời kiểm tra thay đổi scanner, rule, baseline và phạm vi trước khi kết luận chất lượng đã thay đổi.

Khi phân biệt rõ điều được đo, điều công cụ suy luận và điều con người đánh giá, nhóm có thể đọc báo cáo chính xác hơn, giảm tranh luận dựa trên cảm tính và đưa ra quyết định có thể giải thích. Đó là nền tảng để tích hợp đánh giá chất lượng mã vào commit, PR và CI một cách nhất quán và cải tiến theo bằng chứng.
