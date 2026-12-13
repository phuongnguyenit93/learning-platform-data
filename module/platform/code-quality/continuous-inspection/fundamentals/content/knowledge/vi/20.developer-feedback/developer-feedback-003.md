# Thông báo cần chỉ rõ vấn đề, bằng chứng và hành động tiếp theo

Phản hồi từ Continuous Inspection chỉ hữu ích khi người nhận hiểu được ba điều: **vấn đề là gì, bằng chứng nằm ở đâu và cần làm gì tiếp theo**. Một thông báo chỉ ghi “Quality Gate failed” hoặc “có code smell” cho biết trạng thái nhưng chưa giúp lập trình viên xác định nguyên nhân, đánh giá tác động hay bắt đầu sửa.

Thông báo tốt cần đưa người nhận tới đúng finding, đúng commit và đúng đoạn mã; giải thích rule hoặc điều kiện nào bị vi phạm; cung cấp bằng chứng đủ để kiểm tra; rồi gợi ý hành động tiếp theo phù hợp. Thông báo cũng cần phân biệt vấn đề thực tế, cảnh báo cần review và lỗi hạ tầng, để người nhận không phải đoán xem họ cần sửa mã, bổ sung test, xác minh rủi ro hay chạy lại pipeline.

Trong quy trình đánh giá liên tục tại commit, pull request và CI, phản hồi càng gần thời điểm tạo thay đổi thì chi phí sửa thường càng thấp. Tuy nhiên, gửi quá nhiều cảnh báo trùng lặp hoặc thiếu ngữ cảnh có thể khiến lập trình viên bỏ qua cả những thông tin quan trọng.

## 1. Ba câu hỏi mà mọi thông báo cần trả lời

Một thông báo có thể ngắn hoặc dài tùy kênh, nhưng nên trả lời được ba câu hỏi cốt lõi:

| Câu hỏi | Nội dung cần có | Ví dụ |
|---|---|---|
| Vấn đề là gì? | Tên finding, rule, metric hoặc điều kiện Quality Gate bị vi phạm | Dữ liệu request được nối trực tiếp vào câu SQL |
| Bằng chứng ở đâu? | File, dòng, commit, trace, giá trị đo và phạm vi phân tích | `OrderRepository.java:42`, source-to-sink trace, commit SHA |
| Cần làm gì tiếp theo? | Hành động cụ thể, người xử lý hoặc bước xác minh | Dùng prepared statement, thêm test đầu vào đặc biệt và chạy lại analysis |

Thông báo có thể bổ sung severity, tác động, owner, thời hạn, liên kết tới rule hoặc hướng dẫn nội bộ. Nhưng những thông tin này cần hỗ trợ quyết định, không làm loãng ba câu hỏi chính.

### Thông báo trạng thái và thông báo hành động

Hai dạng thông báo thường gặp:

- **Thông báo trạng thái:** cho biết pipeline đang chạy, build hoàn tất hoặc Quality Gate thất bại.
- **Thông báo hành động:** chỉ ra điều kiện cụ thể, bằng chứng và bước tiếp theo để xử lý.

Ví dụ “Build failed” là thông báo trạng thái. “Unit test `OrderServiceTest.shouldRejectExpiredOrder` thất bại tại assertion X; kiểm tra thay đổi xử lý thời hạn trong commit Y” là thông báo hành động.

Một hệ thống tốt thường có cả hai: trạng thái giúp theo dõi luồng CI, còn chi tiết finding giúp lập trình viên giải quyết vấn đề.

## 2. Những thành phần nên có trong một thông báo finding

Một finding có thể được trình bày với các thành phần sau:

| Thành phần | Mục đích |
|---|---|
| Tiêu đề ngắn | Tóm tắt vấn đề bằng ngôn ngữ cụ thể |
| Loại finding / Rule ID | Cho biết bug, vulnerability, code smell hoặc rule nào đã kích hoạt |
| Severity / Priority | Hỗ trợ xác định mức độ cần xử lý |
| Vị trí chính | File, dòng hoặc symbol nơi vấn đề được đánh dấu |
| Commit / PR context | Xác định phiên bản mã và pull request liên quan |
| Bằng chứng | Snippet, dataflow trace, giá trị metric, test output hoặc điều kiện gate |
| Tác động | Giải thích hậu quả có thể xảy ra trong ngữ cảnh hệ thống |
| Hành động tiếp theo | Gợi ý sửa, xác minh, bổ sung test hoặc yêu cầu review |
| Owner / Due date | Làm rõ trách nhiệm và thời hạn nếu quy trình cần |
| Liên kết | Mở finding, rule description, log hoặc tài liệu liên quan |

Không phải kênh nào cũng hiển thị đầy đủ tất cả trường. Một comment inline trên PR nên ngắn và tập trung vào đoạn mã; báo cáo CI có thể chứa summary và liên kết tới trang chi tiết. Điều quan trọng là thông tin không bị mất: người nhận phải có cách đi từ thông báo ngắn tới bằng chứng đầy đủ.

## 3. Viết tiêu đề nêu vấn đề cụ thể

Tiêu đề nên giúp người đọc hiểu ngay loại vấn đề và vị trí hoặc tác động chính. Tránh tiêu đề chung chung như:

- “Code quality issue”
- “Something went wrong”
- “Please fix this”
- “Quality Gate failed”

Có thể viết cụ thể hơn:

- “SQL query ghép trực tiếp dữ liệu từ request”
- “Coverage mã mới thấp hơn ngưỡng 80%”
- “Nhánh xử lý đơn hàng hết hạn chưa có test”
- “Hàm `calculateTotal` vượt ngưỡng complexity của dự án”
- “Pull request có một vulnerability Critical mới”

Nếu có nhiều finding, tiêu đề nên phân biệt được từng loại thay vì lặp cùng một câu chung. Với thông báo tổng hợp, tiêu đề có thể nêu trạng thái và số lượng, còn chi tiết từng finding nằm ở phần dưới.

## 4. Cung cấp vị trí đủ chính xác

Một thông báo cần giúp người nhận mở đúng đoạn mã đã được phân tích. Vị trí nên gắn với:

- Repository và module.
- File path tương đối trong repository.
- Dòng hoặc khoảng dòng.
- Symbol, hàm hoặc class nếu công cụ hỗ trợ.
- Commit SHA hoặc liên kết tới phiên bản cụ thể.
- Pull request ID khi finding thuộc PR.

Ví dụ:

~~~text
Repository: order-service
Pull request: #184
Commit: a1b2c3d
File: src/main/java/com/example/OrderRepository.java
Location: line 42
Rule: java:S2077 (ví dụ mã rule)
~~~

Mã rule ở đây chỉ minh họa định dạng; ID thực tế phải lấy từ công cụ đang sử dụng.

### Vị trí có thể thay đổi sau commit mới

Số dòng có thể dịch chuyển khi tác giả sửa hoặc rebase. Vì vậy, thông báo nên liên kết với commit đã được phân tích hoặc finding ID, thay vì chỉ ghi “dòng 42”. Nếu thông báo cũ được mở trên commit mới, giao diện cần cho biết finding thuộc phiên bản nào và liệu nó còn tồn tại hay không.

Với dataflow finding, một dòng đơn lẻ có thể không đủ. Hãy cung cấp secondary locations hoặc trace để người đọc lần theo source, các bước truyền dữ liệu và sink. Với complexity hoặc coverage, liên kết tới hàm, file hoặc report có phạm vi rõ ràng thường hữu ích hơn một dòng không có ngữ cảnh.

## 5. Bằng chứng phải giúp người nhận tự kiểm tra

Bằng chứng là phần quan trọng nhất để biến một cảnh báo thành thông tin có thể xác minh. Loại bằng chứng phụ thuộc loại finding:

| Loại finding | Bằng chứng nên hiển thị |
|---|---|
| Bug | Vị trí có khả năng lỗi, điều kiện thực thi, kiểu dữ liệu hoặc test tái hiện |
| Vulnerability | Source, propagator, sink, dataflow trace và ngữ cảnh kiểm soát |
| Security hotspot | Thao tác nhạy cảm, ngữ cảnh sử dụng và câu hỏi cần reviewer xác minh |
| Code smell | Cấu trúc cụ thể, rule và lý do ảnh hưởng khả năng bảo trì |
| Coverage | Metric, giá trị hiện tại, ngưỡng, phạm vi mã mới và báo cáo test |
| Duplication | Các vị trí/block liên quan, số dòng trùng và phạm vi mẫu số |
| Complexity | Hàm/module, metric được đo, giá trị hiện tại và ngưỡng |
| Build/test failure | Job, test case, log lỗi, thời điểm và commit |

Không nên chỉ gửi kết luận như “có thể không an toàn” nếu công cụ có trace cụ thể. Ngược lại, không nên gửi một đoạn log rất dài mà không chỉ ra dòng lỗi hoặc phần cần xem.

### Phân biệt sự kiện quan sát được và suy luận

Thông báo cần nói rõ điều gì đã được công cụ quan sát và điều gì là đánh giá:

- Quan sát: “Coverage của mã mới là 72%.”
- Chính sách: “Quality Gate yêu cầu ít nhất 80%.”
- Kết luận: “Điều kiện coverage không đạt.”
- Hành động: “Bổ sung test cho các nhánh chưa được thực thi hoặc xác minh lại phạm vi báo cáo.”

Tránh khẳng định “mã có bug” nếu scanner chỉ phát hiện một pattern có thể rủi ro. Dùng cách diễn đạt phù hợp với mức độ chắc chắn: “có khả năng”, “cần xác minh”, hoặc “đã xác nhận” khi có bằng chứng tương ứng.

## 6. Giải thích tác động thay vì chỉ lặp lại tên rule

Tên rule thường có ích cho người đã quen công cụ nhưng chưa chắc giải thích hậu quả. Thông báo nên trả lời vì sao người nhận cần quan tâm.

Ví dụ:

**Chưa đủ thông tin**

~~~text
Rule S2077 violated.
Please fix.
~~~

**Thông báo có ngữ cảnh**

~~~text
Vấn đề: Giá trị customerId lấy từ HTTP request được nối trực tiếp vào câu SQL.

Vị trí: OrderRepository.java, line 42.
Bằng chứng: request parameter -> string concatenation -> executeQuery(sql).

Tác động: Dữ liệu đầu vào có thể ảnh hưởng cấu trúc câu truy vấn.

Hành động: Chuyển sang PreparedStatement và truyền customerId qua placeholder. Bổ sung test với dữ liệu chứa ký tự đặc biệt, sau đó chạy lại inspection.
~~~

Thông báo thứ hai giải thích được vì sao finding xuất hiện và hướng sửa đúng ranh giới giữa dữ liệu với cú pháp truy vấn.

Tác động cần gắn với bối cảnh thực tế. Không nên dùng một câu hậu quả phóng đại cho mọi finding. Một code smell thường ảnh hưởng khả năng đọc hoặc chi phí thay đổi; một vulnerability có thể ảnh hưởng tính bảo mật; coverage thấp có nghĩa thiếu bằng chứng thực thi chứ không tự chứng minh có lỗi.

## 7. Hành động tiếp theo phải cụ thể và vừa đủ

Một thông báo tốt không nên yêu cầu chung chung “cải thiện chất lượng”. Hành động cần mô tả bước mà người nhận có thể thực hiện.

Ví dụ:

| Finding | Hành động hữu ích |
|---|---|
| SQL injection | Dùng parameterized query; kiểm tra các đường truy vấn khác dùng cùng dữ liệu; thêm test |
| Null dereference | Xác định hợp đồng trả về; xử lý trường hợp null; test cả nhánh có và không có dữ liệu |
| Coverage thấp | Mở report để tìm nhánh chưa chạy; thêm test có assertion cho hành vi tương ứng |
| Duplication | Review các block; xác minh cùng quy tắc nghiệp vụ trước khi trích xuất logic chung |
| Complexity cao | Tách predicate hoặc trách nhiệm có ý nghĩa; giữ nguyên thứ tự và hành vi; chạy test hồi quy |
| Quality Gate failed | Xem điều kiện cụ thể không đạt và metric trong đúng scope |
| Scanner unavailable | Kiểm tra kết nối, token, service và retry theo chính sách; không sửa mã chỉ để xử lý lỗi hạ tầng |

Gợi ý nên dựa trên bằng chứng và không ép một giải pháp duy nhất khi còn nhiều cách hợp lệ. Ví dụ, với duplication, không nên tự động yêu cầu tạo một abstraction chung nếu hai đoạn mã chỉ giống cú pháp nhưng thuộc hai chính sách khác nhau.

### Nêu rõ bước xác minh sau khi sửa

Hành động nên kết thúc bằng cách xác nhận kết quả:

- Chạy test liên quan.
- Chạy lại scanner trên commit mới.
- Xác nhận finding đã biến mất hoặc có resolution phù hợp.
- Kiểm tra Quality Gate trên đúng commit.
- Cập nhật trạng thái và ghi bằng chứng nếu finding cần review thủ công.

Không nên yêu cầu lập trình viên chỉ đánh dấu finding là Resolved mà không có bằng chứng tương ứng.

## 8. Phản hồi tại IDE, pull request và CI

Mỗi kênh phù hợp với một loại thông tin và thời điểm khác nhau.

| Kênh | Thời điểm | Nội dung nên ưu tiên |
|---|---|---|
| IDE / local analysis | Trong khi viết mã hoặc trước commit | Vị trí chính xác, rule, gợi ý sửa ngắn và liên kết tài liệu |
| Commit check | Sau khi push commit | Kết quả của đúng commit, finding mới và trạng thái check |
| Pull request inline | Trong code review | Vấn đề gắn với diff, bằng chứng và hành động cụ thể |
| PR summary | Khi pipeline hoàn tất | Tổng hợp gate, số finding mới, metric và các điều kiện chưa đạt |
| CI job summary | Cuối pipeline | Build/test/analysis state, link tới report và cách xử lý lỗi |
| Dashboard / digest | Theo chu kỳ | Xu hướng, finding tồn đọng, tuổi finding và khu vực cần ưu tiên |

Thông báo tại IDE nên nhanh và gần vị trí sửa. PR inline nên chỉ hiển thị vấn đề liên quan đến phần thay đổi. CI summary cần cho biết toàn bộ lần chạy có hoàn tất không và Quality Gate có đạt không. Dashboard phù hợp để theo dõi xu hướng hơn là thay thế thông báo hành động tại thời điểm phát sinh.

## 9. Chỉ gửi finding mới hoặc thay đổi có ý nghĩa

Nếu mỗi lần pipeline chạy đều gửi lại toàn bộ finding cũ, người nhận sẽ bị quá tải. Cần phân biệt:

- Finding mới xuất hiện trong commit hoặc PR.
- Finding cũ vẫn còn tồn tại nhưng không thay đổi.
- Finding đã được sửa.
- Finding được tái mở.
- Finding thay đổi severity, vị trí hoặc bằng chứng.
- Quality Gate chuyển trạng thái.
- Pipeline thất bại do lỗi hạ tầng.

Một chính sách thông báo hợp lý có thể:

- Gửi thông báo ngay cho finding mới có severity cao.
- Hiển thị finding cũ trong dashboard hoặc báo cáo định kỳ.
- Chỉ thông báo lại khi finding được tái mở hoặc thay đổi đáng kể.
- Gộp nhiều finding cùng loại trong một bản tóm tắt.
- Không gửi comment mới nếu cùng một finding đã có comment hiện hành.
- Gửi một thông báo riêng khi Quality Gate chuyển từ Passed sang Failed hoặc ngược lại.

Cách deduplicate phải dùng định danh finding hoặc khóa ổn định theo rule, component, vị trí và phiên bản mã tùy khả năng công cụ. Không nên chỉ so sánh nội dung message vì message có thể thay đổi theo phiên bản rule.

## 10. Phân biệt Quality Gate failure với lỗi pipeline

Một pipeline có thể thất bại vì nhiều nguyên nhân. Thông báo cần chỉ ra đúng loại thất bại để người nhận hành động chính xác.

| Tình huống | Trạng thái cần thể hiện | Hành động tiếp theo |
|---|---|---|
| Build lỗi | Build Failed | Xem compile error và dependency |
| Test thất bại | Tests Failed | Xem test case và assertion |
| Scanner không kết nối được | Analysis Error / Infrastructure Failure | Kiểm tra service, token, network hoặc retry |
| Scanner hoàn tất, gate không đạt | Analysis Completed, Quality Gate Failed | Xem điều kiện và finding không đạt |
| Phân tích đang chạy | Pending / In Progress | Chờ kết quả cuối |
| Báo cáo đầu vào thiếu | Analysis Incomplete hoặc lỗi import | Kiểm tra test/coverage report và đường dẫn |
| Kết quả thuộc commit cũ | Stale / Superseded | Chạy hoặc chờ phân tích cho commit hiện tại |

Không nên hiển thị tất cả tình huống trên thành một trạng thái “CI failed”. Nếu scanner không chạy được, chưa có bằng chứng để nói mã không đạt Quality Gate. Nếu gate thất bại do finding thực tế, retry không thay thế việc xử lý vấn đề.

## 11. Viết thông báo về Coverage, Duplication và Complexity

Các metric cần thông báo đủ giá trị, ngưỡng, toán tử và scope.

### Coverage

**Thông báo thiếu ngữ cảnh**

~~~text
Coverage too low: 72%.
~~~

**Thông báo có thể hành động**

~~~text
Điều kiện không đạt: New code coverage = 72%, yêu cầu >= 80%.

Phạm vi: mã mới của pull request #184.
Commit: a1b2c3d.

Hành động: Mở coverage report, xác định nhánh hoặc dòng chưa được test, bổ sung test có assertion cho hành vi tương ứng và chạy lại CI.
~~~

### Duplication

~~~text
Điều kiện không đạt: Duplication trên mã mới = 4,2%, ngưỡng tối đa 3%.

Phạm vi: pull request #184.
Bằng chứng: 18 dòng thuộc các duplicate blocks được liệt kê trong report.

Hành động: Review các block để xác định logic nào thực sự dùng chung. Nếu cùng quy tắc nghiệp vụ, cân nhắc trích xuất; nếu khác trách nhiệm, ghi rõ lý do giữ riêng.
~~~

### Complexity

~~~text
Finding: Hàm calculateInvoice có cognitive complexity vượt ngưỡng của profile.

Vị trí: InvoiceService.java, calculateInvoice().
Bằng chứng: nhiều tầng điều kiện và nhánh xử lý ngoại lệ.

Hành động: Review các điều kiện loại trừ, xem xét guard clauses hoặc tách predicate có tên. Giữ nguyên thứ tự kiểm tra và bổ sung test cho các nhánh quan trọng.
~~~

Các số liệu và ngưỡng trên chỉ là ví dụ. Thông báo thực tế phải lấy metric và policy từ kết quả phân tích đã gắn với commit.

## 12. Thông báo cho Security Hotspot và finding cần review

Security Hotspot thường cần người có chuyên môn xác minh ngữ cảnh. Thông báo không nên khẳng định đó là vulnerability đã được xác nhận nếu công cụ chỉ đánh dấu một thao tác nhạy cảm.

Một thông báo phù hợp nên nêu:

- Thao tác nhạy cảm và vị trí.
- Dữ liệu hoặc đầu vào có liên quan.
- Ngữ cảnh sử dụng.
- Câu hỏi reviewer cần xác minh.
- Tài liệu hoặc hướng dẫn kiểm soát tương ứng.
- Owner hoặc nhóm chịu trách nhiệm review.

Ví dụ:

~~~text
Cần review: Endpoint tạo đường dẫn file từ tham số request.

Vị trí: FileExportService.java, line 68.
Bằng chứng: request parameter được dùng trong thao tác mở file.
Cần xác minh: Có kiểm tra đường dẫn nằm trong thư mục được phép và ngăn path traversal không?

Hành động: Review canonicalization, allowlist và quyền truy cập file; ghi quyết định cùng bằng chứng trong finding.
~~~

Nếu review xác nhận vấn đề thực tế, chuyển sang quy trình sửa vulnerability. Nếu không, ghi rõ biện pháp bảo vệ và lý do phân loại theo workflow của công cụ.

## 13. Giữ thông báo ngắn, dễ đọc và có thể truy nguyên

Một thông báo không cần chứa toàn bộ trace hoặc log. Nó cần hiển thị phần quan trọng nhất và liên kết tới chi tiết.

Một cấu trúc gọn:

~~~text
[Severity] [Loại vấn đề] — [Vị trí]

Vấn đề:
[Mô tả cụ thể]

Bằng chứng:
[Rule/metric/trace/giá trị và phạm vi]

Tác động:
[Hậu quả có thể xảy ra]

Hành động:
[Bước sửa hoặc xác minh]

Ngữ cảnh:
[Commit/PR/branch] · [Finding ID] · [Link report]
~~~

Với thông báo tổng hợp cho PR:

~~~text
Quality Gate: FAILED

Commit: a1b2c3d
New findings:
- 1 vulnerability High
- 2 code smells
- New code coverage: 72% (required: 80%)

Next actions:
1. Review vulnerability at [file:line].
2. Add tests for uncovered new-code paths.
3. Re-run checks on the updated commit.

View full analysis: [report link]
~~~

Các placeholder trong ví dụ cần được thay bằng dữ liệu thật từ hệ thống. Không tạo liên kết giả hoặc hiển thị finding ID, commit SHA không thuộc lần phân tích đó.

### Tránh lộ dữ liệu nhạy cảm

Log, trace hoặc snippet có thể chứa token, dữ liệu cá nhân, SQL chứa thông tin thật hoặc đường dẫn nội bộ. Chỉ hiển thị phần cần thiết để giải thích finding; che hoặc loại bỏ secrets và dữ liệu nhạy cảm. Quyền xem báo cáo chi tiết cần tuân theo quyền truy cập của repository và hệ thống phân tích.

## 14. Tông giọng và cách diễn đạt

Thông báo nên mô tả mã và hành vi, không phán xét người viết. Tránh các câu như “Bạn viết sai”, “Mã này rất tệ” hoặc “Hãy làm tốt hơn”. Thay vào đó, nêu điều kiện và bằng chứng:

- “Giá trị từ request được nối vào câu SQL tại vị trí này.”
- “Nhánh xử lý đơn hàng hết hạn chưa được thực thi trong test hiện tại.”
- “Hàm này có nhiều tầng điều kiện; xem xét tách các điều kiện loại trừ.”
- “Báo cáo coverage chưa được nhập nên điều kiện chưa thể đánh giá.”

Không nên dùng severity để gây áp lực hoặc biến mọi finding thành sự cố khẩn cấp. Severity phải phản ánh tác động theo rule và chính sách; priority có thể được điều chỉnh dựa trên bối cảnh dự án và khả năng xử lý.

## 15. Ai nhận thông báo và ai chịu trách nhiệm?

Không phải finding nào cũng cần gửi tới toàn bộ nhóm. Routing nên dựa trên module ownership, CODEOWNERS, assignee, loại finding hoặc quy tắc của tổ chức.

| Loại thông tin | Người nhận phù hợp |
|---|---|
| Finding trong diff PR | Tác giả và reviewer của PR |
| Vulnerability nghiêm trọng | Owner thành phần và nhóm bảo mật theo quy trình |
| Test failure | Người thay đổi mã và owner test liên quan |
| Gate policy thay đổi | Người quản lý chất lượng hoặc repository owner |
| Finding cũ tồn đọng | Owner module hoặc backlog maintainer |
| Hạ tầng scanner/CI lỗi | Owner pipeline hoặc platform team |

Thông báo cần chỉ rõ người chịu trách nhiệm tiếp theo khi có thể. Nếu chưa biết owner, hãy route tới nhóm chịu trách nhiệm của module thay vì gán tùy tiện cho người tạo commit.

Cần tránh gửi cùng một finding qua quá nhiều kênh mà không có mục đích. PR comment, email, chat và dashboard có thể cùng tồn tại, nhưng nên có một nguồn chính thức để cập nhật trạng thái và lịch sử.

## 16. Đo chất lượng của hệ thống phản hồi

Không chỉ đo số finding được gửi. Nhóm cần biết thông báo có giúp người nhận hành động nhanh và đúng hay không.

| Chỉ số | Ý nghĩa |
|---|---|
| Time to first action | Thời gian từ thông báo tới hành động đầu tiên |
| Time to triage | Thời gian từ phát hiện tới quyết định phân loại |
| Time to resolve | Thời gian từ phát hiện hoặc xác nhận tới khi xử lý |
| Notification duplication rate | Tỷ lệ thông báo trùng lặp |
| False-positive feedback rate | Tỷ lệ finding được phản hồi là báo nhầm |
| Reopen rate | Tỷ lệ finding đã đóng nhưng xuất hiện lại |
| Actionability feedback | Đánh giá của người nhận về việc thông báo có đủ thông tin để xử lý không |
| Gate failure recovery time | Thời gian từ gate thất bại tới khi có kết quả hợp lệ tiếp theo |

Các chỉ số cần định nghĩa mốc thời gian và mẫu số nhất quán. Ví dụ, time to resolve có thể tính từ lúc scanner phát hiện hoặc từ lúc finding được xác nhận. Không nên dùng số lượng comment hoặc số thông báo như thước đo duy nhất cho hiệu quả phản hồi.

Có thể thu thập phản hồi từ lập trình viên qua review định kỳ: thông báo nào hữu ích, thông báo nào lặp, rule nào thiếu ngữ cảnh và hành động gợi ý nào chưa phù hợp. Dùng phản hồi để cải thiện rule, template và routing.

## 17. Checklist review một thông báo Continuous Inspection

- [ ] Tiêu đề mô tả vấn đề cụ thể.
- [ ] Loại finding và Rule ID được xác định khi có.
- [ ] Severity/priority phù hợp với chính sách và bằng chứng.
- [ ] File, dòng, symbol và commit/PR context chính xác.
- [ ] Bằng chứng có thể kiểm tra: trace, snippet, metric, test output hoặc gate condition.
- [ ] Phạm vi metric được ghi rõ: mã mới, PR, branch hay toàn dự án.
- [ ] Tác động được giải thích đúng mức, không phóng đại.
- [ ] Hành động tiếp theo cụ thể và phù hợp loại finding.
- [ ] Có owner hoặc nhóm nhận xử lý khi cần.
- [ ] Có liên kết tới finding/report/rule documentation.
- [ ] Không gửi lặp finding cũ nếu không có thay đổi đáng kể.
- [ ] Phân biệt Quality Gate failure với build, test hoặc infrastructure failure.
- [ ] Không lộ secret hoặc dữ liệu nhạy cảm trong snippet/log.
- [ ] Người nhận có thể xác minh bản sửa bằng test và analysis mới.

## Kết luận

Thông báo Continuous Inspection có giá trị khi nêu rõ vấn đề, bằng chứng và hành động tiếp theo. Vị trí phải gắn với đúng commit; bằng chứng phải đủ để người nhận xác minh; tác động phải phù hợp với mức độ chắc chắn; và hành động phải chỉ ra cách sửa hoặc bước điều tra cụ thể.

Kết hợp phản hồi đúng kênh, đúng người nhận, deduplication và liên kết tới báo cáo chi tiết giúp giảm thời gian xử lý mà không làm người phát triển quá tải. Khi nhóm đo time to triage, time to resolve, reopen rate và phản hồi về tính hữu ích, hệ thống thông báo có thể được cải thiện liên tục cùng với chất lượng mã.

