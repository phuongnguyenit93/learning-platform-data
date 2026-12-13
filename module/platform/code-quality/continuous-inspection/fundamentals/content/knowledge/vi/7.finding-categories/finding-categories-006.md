# Ưu tiên theo rủi ro, khả năng khai thác và phạm vi ảnh hưởng

Hệ thống đánh giá chất lượng mã liên tục có thể tạo ra nhiều finding sau mỗi commit hoặc pull request (PR): lỗi tiềm ẩn, code smell, hàm phức tạp, đoạn mã trùng lặp, dependency có lỗ hổng và vi phạm ranh giới kiến trúc. Không phải finding nào cũng cần xử lý cùng lúc. Nhóm cần ưu tiên dựa trên **rủi ro thực tế**, xem xét khả năng vấn đề xảy ra hoặc bị khai thác, hậu quả nếu xảy ra và phạm vi thành phần bị ảnh hưởng.

Một finding có severity cao theo rule chưa chắc là rủi ro cao nhất trong hệ thống hiện tại. Ngược lại, một cảnh báo có severity trung bình vẫn có thể đáng ưu tiên nếu nằm trên luồng xử lý dữ liệu nhạy cảm, có thể được kích hoạt từ bên ngoài hoặc ảnh hưởng nhiều dịch vụ. Vì vậy, hãy kết hợp phân loại của công cụ với bằng chứng về khả năng khai thác, mức độ phơi lộ, tác động nghiệp vụ và phạm vi ảnh hưởng. Quyết định cuối cùng cần có lý do, người chịu trách nhiệm và dấu vết để xem lại.

## 1. Phân biệt severity, khả năng khai thác và rủi ro

Ba khái niệm này liên quan nhưng không đồng nghĩa:

- **Severity (mức độ nghiêm trọng)** mô tả mức hậu quả hoặc mức nghiêm trọng mà rule hay hệ thống phân loại gán cho một loại vấn đề. Đây thường là thuộc tính do scanner, rule hoặc chính sách cung cấp.
- **Exploitability (khả năng khai thác)** mô tả mức độ một tác nhân có thể lợi dụng vấn đề trong điều kiện thực tế. Cần xem đường vào, quyền cần có, điều kiện tiên quyết, khả năng tiếp cận và các biện pháp bảo vệ hiện hữu.
- **Risk (rủi ro)** kết hợp khả năng xảy ra hoặc bị khai thác với hậu quả trong bối cảnh cụ thể. Rủi ro còn phụ thuộc vào phạm vi ảnh hưởng, mức phơi lộ và giá trị của tài sản hoặc quy trình bị tác động.

Ví dụ, một dependency scanner có thể gán severity cao cho lỗ hổng trong một thư viện. Nếu ứng dụng không gọi đến phần mã bị ảnh hưởng và thành phần đó không thể được kích hoạt theo cấu hình hiện tại, khả năng khai thác có thể thấp hơn trường hợp thư viện được dùng trực tiếp trên luồng nhận dữ liệu không tin cậy. Dù vậy, kết luận phải dựa trên dependency tree, đường đi thực thi, cấu hình và thông tin lỗ hổng; không thể chỉ tuyên bố “không dùng” dựa trên tên package.

Với một code smell, không có khái niệm khai thác bảo mật theo nghĩa thông thường. Nhóm có thể đánh giá **khả năng lỗi xuất hiện** hoặc **khả năng gây sự cố**, cùng tác động khi logic đó sai. Vì thế, không nên áp dụng máy móc một thang exploitability bảo mật cho mọi loại finding.

| Thuộc tính | Câu hỏi cần trả lời | Nguồn bằng chứng thường dùng |
|---|---|---|
| Severity | Nếu vấn đề được kích hoạt, hậu quả thuộc mức nào theo phân loại? | Rule metadata, scanner, chính sách phân loại |
| Exploitability | Có thể kích hoạt vấn đề bằng cách nào, từ đâu và cần quyền gì? | Luồng dữ liệu, cấu hình, dependency path, kiểm thử, threat model |
| Likelihood | Khả năng điều kiện gây lỗi hoặc khai thác xuất hiện thường xuyên đến đâu? | Tần suất đầu vào, lịch sử sự cố, điều kiện vận hành, mức phơi lộ |
| Impact | Dữ liệu, dịch vụ, người dùng hoặc quy trình nào bị ảnh hưởng? | Phân loại dữ liệu, kiến trúc, luồng nghiệp vụ, yêu cầu vận hành |
| Scope/blast radius | Vấn đề giới hạn ở một hàm hay lan qua nhiều module/dịch vụ? | Dependency graph, kiến trúc, danh sách consumer và deployment topology |
| Confidence | Bằng chứng có đủ chắc để xác nhận finding không? | Độ tin cậy của rule, reproduction, review và artifact gốc |

Confidence cũng khác severity. Một cảnh báo có hậu quả tiềm tàng nghiêm trọng nhưng bằng chứng yếu cần được xác minh nhanh; không nên hạ severity chỉ vì chưa tái hiện được. Ngược lại, một finding có confidence cao nhưng tác động nhỏ có thể được xếp sau các rủi ro nghiêm trọng hơn.

## 2. Đánh giá khả năng khai thác

Với finding liên quan đến bảo mật hoặc dependency vulnerability, cần xác định vấn đề có thể được kích hoạt trong cách hệ thống đang sử dụng thành phần hay không. Việc đánh giá không dừng ở điểm CVSS hoặc severity do scanner hiển thị.

### Các yếu tố cần kiểm tra

- **Đường tiếp cận (attack vector):** vấn đề có thể được kích hoạt từ mạng, request bên ngoài, file do người dùng tải lên, dữ liệu hàng đợi, tác vụ nội bộ hay chỉ từ thao tác quản trị?
- **Quyền cần có:** tác nhân có cần tài khoản, vai trò đặc biệt, quyền ghi hoặc quyền truy cập máy chủ trước đó không?
- **Điều kiện tiên quyết:** tính năng bị ảnh hưởng có bật không, cấu hình có sử dụng đường mã liên quan không, đầu vào có thể đạt tới điểm dễ tổn thương không?
- **Reachability:** package hoặc hàm bị ảnh hưởng có thực sự nằm trên đường thực thi của ứng dụng không? Dependency trực tiếp hay bắc cầu? Có phiên bản khác ghi đè dependency không?
- **Biện pháp bảo vệ:** xác thực, phân quyền, kiểm tra đầu vào, sandbox, network segmentation hoặc cấu hình giảm thiểu có làm thay đổi khả năng khai thác không?
- **Tình trạng khai thác:** có bằng chứng khai thác thực tế, mã khai thác công khai hoặc cảnh báo từ nguồn đáng tin cậy không? Thông tin này có thể thay đổi theo thời gian.

Không có một yếu tố đơn lẻ nào đủ để kết luận. Ví dụ, việc một package không được gọi trực tiếp trong mã ứng dụng chưa chứng minh nó không thể được framework hoặc plugin gọi gián tiếp. Hãy kiểm tra dependency tree, API được framework sử dụng, cấu hình runtime và bằng chứng từ công cụ phân tích reachability nếu có.

### Khả năng khai thác trong lỗi logic

Với lỗi không phải lỗ hổng bảo mật, hãy hỏi:

- Điều kiện nào khiến lỗi xảy ra: dữ liệu rỗng, số lượng lớn, timeout, trạng thái đồng thời hay thao tác hiếm?
- Điều kiện đó có xuất hiện trong vận hành bình thường không?
- Test hiện tại có bao phủ điều kiện và xác nhận kết quả đúng không?
- Lỗi có thể tự phục hồi hay gây sai dữ liệu, mất giao dịch hoặc dừng dịch vụ?
- Có thể tái hiện bằng test hoặc reproduction nhỏ không?

Ví dụ, một nhánh xử lý null bị bỏ sót trong API công khai có khả năng được kích hoạt thường xuyên hơn một nhánh chỉ xuất hiện khi dữ liệu migration nội bộ không hợp lệ. Cả hai đều cần được đánh giá theo hợp đồng đầu vào và hậu quả, thay vì chỉ dựa vào số dòng code hoặc severity mặc định.

## 3. Đánh giá tác động và phạm vi ảnh hưởng

Tác động (impact) cho biết điều gì xảy ra nếu finding trở thành sự cố hoặc bị khai thác. Phạm vi ảnh hưởng (scope hoặc blast radius) cho biết có bao nhiêu thành phần, dữ liệu, người dùng hoặc quy trình có thể bị tác động.

### Các chiều tác động

1. **Bảo mật và quyền riêng tư:** truy cập trái phép, lộ dữ liệu, sửa dữ liệu hoặc vượt qua kiểm soát truy cập.
2. **Tính đúng đắn của dữ liệu:** tính sai phí, cập nhật sai trạng thái, mất bản ghi, xử lý giao dịch hai lần hoặc làm hỏng dữ liệu liên quan.
3. **Tính sẵn sàng:** dịch vụ ngừng hoạt động, tăng lỗi, tiêu thụ tài nguyên bất thường hoặc làm chậm các luồng quan trọng.
4. **Nghiệp vụ và khách hàng:** ảnh hưởng thanh toán, đăng nhập, xử lý đơn hàng, báo cáo hoặc trải nghiệm người dùng.
5. **Tuân thủ và hợp đồng:** vi phạm yêu cầu lưu trữ, quyền riêng tư, giấy phép phần mềm hoặc cam kết dịch vụ.
6. **Khả năng bảo trì:** làm thay đổi nhỏ khó thực hiện, tăng xác suất regression hoặc buộc nhiều module phải sửa đồng thời.

### Xác định blast radius

Để xác định phạm vi ảnh hưởng, xem xét:

- Finding nằm trong một hàm, một module, một dịch vụ hay một thư viện dùng chung?
- Bao nhiêu consumer gọi API hoặc sử dụng package bị ảnh hưởng?
- Thành phần đó có chạy trong mọi request hay chỉ một tác vụ định kỳ?
- Có bao nhiêu môi trường hoặc phiên bản đang triển khai thành phần này?
- Lỗi có thể lan sang dữ liệu hoặc dịch vụ phụ thuộc không?
- Có cơ chế giới hạn tác động như transaction, retry policy, circuit breaker hoặc feature flag không?

Một bug trong thư viện dùng chung có thể ảnh hưởng nhiều dịch vụ dù chỉ một dòng mã bị cảnh báo. Một hàm complexity cao trong công cụ nội bộ ít được sử dụng có thể có blast radius nhỏ hơn, dù cần được đưa vào backlog bảo trì. Phạm vi mã và phạm vi tác động là hai khái niệm khác nhau.

## 4. Ước lượng rủi ro theo bối cảnh

Một mô hình đơn giản có thể biểu diễn rủi ro như sau:

\[
\text{Risk} \approx \text{Likelihood} \times \text{Impact}
\]

Trong đó, likelihood có thể phản ánh xác suất lỗi hoặc khả năng khai thác trong điều kiện thực tế; impact phản ánh hậu quả. Đây là mô hình tư duy để so sánh tương đối, không phải phép tính chính xác nếu các đầu vào không có thang đo được hiệu chuẩn.

Nhóm có thể dùng ma trận định tính để hỗ trợ phân loại:

| Khả năng xảy ra / Tác động | Thấp | Trung bình | Cao |
|---|---|---|---|
| Thấp | Thấp | Thấp đến trung bình | Trung bình |
| Trung bình | Thấp đến trung bình | Trung bình | Cao |
| Cao | Trung bình | Cao | Rất cao |

Ma trận này chỉ là ví dụ. Tổ chức cần định nghĩa tiêu chí cho từng mức và cách chuyển mức thành hành động. Ví dụ, “khả năng cao” có thể dựa trên đường vào công khai, điều kiện kích hoạt phổ biến hoặc lịch sử sự cố; “tác động cao” có thể dựa trên mất dữ liệu quan trọng, gián đoạn luồng kinh doanh cốt lõi hoặc ảnh hưởng nhiều khách hàng.

Không nên tạo ra một điểm số giả chính xác bằng cách nhân các nhãn tùy ý như 1, 2, 3 nếu chưa có hướng dẫn hiệu chuẩn. Nếu sử dụng điểm số, hãy công bố thang đo, nguồn dữ liệu, trọng số, cách xử lý dữ liệu thiếu và người có quyền phê duyệt. Giữ cả các thuộc tính gốc để reviewer hiểu vì sao một finding được xếp hạng.

### Khi nào cần ưu tiên khẩn cấp?

Một finding thường cần được chuyển lên mức ưu tiên cao khi có bằng chứng đáng tin cậy về hậu quả nghiêm trọng, khả năng kích hoạt thực tế, phạm vi ảnh hưởng lớn hoặc khai thác đang diễn ra. Các tín hiệu này cần được đánh giá theo quy trình ứng phó của tổ chức. Không chờ đến khi có đủ mọi trường dữ liệu nếu bằng chứng hiện tại đã cho thấy rủi ro cấp thiết; đồng thời ghi rõ điều gì đã xác nhận và điều gì vẫn đang được điều tra.

## 5. Phân loại finding theo loại vấn đề

Phân loại theo loại finding giúp chọn đúng cách xác minh và đúng người xử lý. Một số nhóm thường gặp:

| Nhóm finding | Ví dụ | Bằng chứng cần xem | Cách đánh giá ưu tiên |
|---|---|---|---|
| Bug / correctness | Null dereference, sai điều kiện, lỗi xử lý ngoại lệ | Luồng dữ liệu, test, reproduction, điều kiện biên | Khả năng tái hiện, hậu quả dữ liệu và dịch vụ |
| Security issue | Injection, kiểm soát truy cập thiếu, lộ thông tin | Entry point, luồng dữ liệu, quyền cần có, cấu hình và phạm vi dữ liệu | Khả năng khai thác, độ nhạy dữ liệu và mức phơi lộ |
| Dependency vulnerability | Package có phiên bản bị ảnh hưởng | Dependency tree, phiên bản, reachability, bản vá | Khả năng sử dụng thành phần dễ tổn thương và điều kiện khai thác |
| Reliability / performance | Rò rỉ tài nguyên, retry không giới hạn, truy vấn tốn kém | Metrics runtime, log, tải, vòng đời tài nguyên | Tần suất, khả năng gây gián đoạn và phạm vi dịch vụ |
| Architecture violation | Sai chiều phụ thuộc, vòng phụ thuộc, truy cập nội bộ | Dependency graph, interface, consumer, quy tắc kiến trúc | Khả năng lan truyền thay đổi và tác động đến nhiều module |
| Maintainability | Complexity cao, duplication, code smell | Vị trí mã, lịch sử thay đổi, test, phân bố metric | Tần suất thay đổi, khả năng gây regression và chi phí bảo trì |
| Style / convention | Định dạng, tên biến, import thừa | Rule, formatter, phạm vi áp dụng | Thường xử lý tự động hoặc gom theo thay đổi; nâng mức nếu vi phạm quy ước quan trọng |

Một finding có thể thuộc nhiều nhóm. Ví dụ, xử lý ngoại lệ sai vừa là bug vừa ảnh hưởng reliability; dependency vulnerability có thể tác động đến bảo mật và availability. Có thể gắn nhiều nhãn, nhưng cần xác định một owner chính và một mức ưu tiên tổng hợp để tránh hai nhóm xử lý chồng chéo.

## 6. Tách mức độ ưu tiên khỏi severity do scanner gán

Severity từ scanner là đầu vào quan trọng, nhưng mức ưu tiên (priority) là quyết định vận hành của nhóm. Priority trả lời: **cần xử lý việc này khi nào so với các finding khác?**

Khi xác định priority, kết hợp:

- Severity và loại finding do rule/công cụ cung cấp.
- Khả năng khai thác hoặc khả năng lỗi xuất hiện.
- Tác động và blast radius.
- Độ tin cậy của bằng chứng.
- Finding thuộc mã mới của PR hay đã tồn tại trong baseline.
- Có biện pháp giảm thiểu tạm thời hay không.
- Chi phí sửa, phụ thuộc triển khai và rủi ro của việc trì hoãn.

Ví dụ, hai finding cùng severity cao:

- Finding A nằm trong dependency được sử dụng trên endpoint công khai, có dữ liệu không tin cậy đi vào thành phần bị ảnh hưởng và đã có bản vá.
- Finding B nằm trong một tool nội bộ không triển khai ở production, không có đường vào từ bên ngoài và chỉ được dùng trong quy trình giới hạn.

Finding A có thể cần ưu tiên xử lý trước vì khả năng tiếp cận và tác động thực tế cao hơn. Tuy nhiên, cần xác minh các giả định về môi trường, cách sử dụng và phiên bản trước khi đưa ra kết luận. Không nên hạ mức của B vĩnh viễn chỉ vì hiện tại ít được dùng; trạng thái triển khai có thể thay đổi.

Một thang priority minh họa:

| Priority | Diễn giải | Hành động tham khảo |
|---|---|---|
| P0 – Khẩn cấp | Có bằng chứng về rủi ro nghiêm trọng đang hiện hữu hoặc khả năng gây tác động lớn cần xử lý ngay | Kích hoạt quy trình sự cố/rủi ro; owner và người quyết định được thông báo theo chính sách |
| P1 – Cao | Khả năng khai thác hoặc lỗi đáng kể, tác động lớn hay ảnh hưởng luồng quan trọng | Ưu tiên sửa trước khi phát hành hoặc theo thời hạn chính sách |
| P2 – Trung bình | Rủi ro có thật nhưng điều kiện kích hoạt hoặc tác động có giới hạn | Đưa vào kế hoạch gần, gắn owner và theo dõi |
| P3 – Thấp | Tác động nhỏ, khả năng xảy ra thấp hoặc chủ yếu là chi phí bảo trì | Xử lý khi phù hợp với công việc liên quan hoặc backlog cải tiến |

Tên mức và thời hạn cụ thể phải theo chính sách của tổ chức. Bảng trên chỉ minh họa cách diễn đạt, không đặt SLA chung cho mọi nhóm.

## 7. Ưu tiên finding trên mã mới và finding cũ

Finding mới do PR tạo ra cần được chú ý vì nhóm có ngữ cảnh thay đổi và có thể sửa trước khi merge. Với finding cũ, nhóm cần đánh giá lại mức rủi ro hiện tại và ưu tiên theo tác động, tần suất thay đổi, mức phơi lộ và chi phí duy trì.

### Finding mới trong PR

- Xác định finding có thực sự được giới thiệu bởi diff hiện tại không.
- Kiểm tra vị trí, rule, severity và bằng chứng gốc.
- Đánh giá liệu nó có ảnh hưởng đến luồng nghiệp vụ hoặc thành phần đang thay đổi không.
- Ưu tiên sửa trong PR nếu finding có rủi ro đáng kể và phạm vi sửa hợp lý.
- Nếu cần ngoại lệ, ghi người phê duyệt, lý do, biện pháp giảm thiểu và thời hạn xem lại.

### Finding tồn tại từ trước

- Xác nhận finding còn tồn tại trong commit hiện tại; issue có thể đã được sửa nhưng scanner chưa cập nhật hoặc fingerprint đã thay đổi.
- Xác định phạm vi triển khai và mức rủi ro hiện tại; không giả định finding cũ là ít nguy hiểm.
- Ưu tiên vùng mã thường xuyên thay đổi, nằm trên luồng quan trọng hoặc có lịch sử sự cố.
- Tạo backlog có owner và tiêu chí hoàn tất; xem xét xử lý khi PR tiếp theo chạm đến vùng mã đó.

Baseline giúp tách trách nhiệm của PR, nhưng không phải lý do để bỏ qua lỗ hổng hoặc lỗi nghiêm trọng trong mã cũ. Khi phát hiện rủi ro cấp thiết, nhóm cần xử lý theo mức rủi ro dù finding không thuộc mã mới.

## 8. Phân loại false positive và chấp nhận rủi ro

Hai quyết định này có ý nghĩa khác nhau:

- **False positive:** finding không phản ánh vấn đề trong ngữ cảnh đã xác minh, ví dụ điều kiện bảo đảm khiến đường đi bị cảnh báo không thể xảy ra. Cần có bằng chứng kỹ thuật, rule ID, người xác nhận và phạm vi suppression hẹp nếu cần.
- **Risk accepted:** vấn đề có thật hoặc chưa thể loại trừ, nhưng tổ chức quyết định tạm chấp nhận rủi ro dựa trên tác động, biện pháp giảm thiểu và lý do nghiệp vụ. Cần người có thẩm quyền phê duyệt, owner, thời hạn và điều kiện xem xét lại.

Không đánh dấu false positive chỉ vì finding khó sửa hoặc không muốn gate chặn PR. Cũng không dùng risk accepted để che một finding chưa được điều tra. Nếu thiếu dữ liệu, giữ trạng thái cần xác minh và bổ sung thông tin.

Một bản ghi ngoại lệ có thể gồm:

```yaml
risk_decision:
  finding_id: finding-123
  classification: risk_accepted
  priority: P2
  rationale: "Chức năng liên quan đang bị giới hạn sau feature flag; kế hoạch thay dependency đã được tạo."
  impact: "Ảnh hưởng giới hạn đến một luồng nội bộ."
  mitigations:
    - "Giữ feature flag ở trạng thái tắt trong môi trường production."
    - "Theo dõi cảnh báo runtime liên quan."
  owner: team-payments
  approved_by: service-owner
  review_by: "2026-07-15"
```

Đây là cấu trúc minh họa. Thông tin phê duyệt, thời hạn và quyền chấp nhận rủi ro cần tuân theo quy trình nội bộ. Khi hết hạn, ngoại lệ phải được xem lại; không tự động gia hạn chỉ vì finding vẫn tồn tại.

## 9. Kết nối phân loại với Rule, Quality Profile và Quality Gate

**Rule** phát hiện một điều kiện hoặc mẫu vấn đề. **Quality profile** chọn rule, tham số và mức độ phân loại áp dụng cho ngôn ngữ hoặc phạm vi. **Quality gate** áp dụng các điều kiện đã thống nhất lên kết quả phân tích để quyết định trạng thái PR hoặc lần kiểm tra.

Để hỗ trợ ưu tiên theo rủi ro:

- Rule cần có mô tả, loại finding, severity mặc định, điều kiện kích hoạt và hướng dẫn xác minh.
- Profile cần nhất quán giữa local và CI; các thay đổi rule hoặc severity cần được version hóa.
- Gate nên chặn các điều kiện bắt buộc có thể kiểm chứng, ví dụ finding mới thuộc nhóm nghiêm trọng đã định nghĩa hoặc vi phạm kiến trúc cốt lõi.
- Các đánh giá phụ thuộc bối cảnh như reachability, business impact hoặc chấp nhận rủi ro có thể cần bước review của owner thay vì suy ra tự động từ severity.
- Kết quả gate cần lưu từng điều kiện, giá trị, phạm vi, phiên bản cấu hình và lý do pass/fail/not evaluated.

Không nên xây gate chỉ dựa trên tổng số issue hoặc một điểm severity tổng hợp. Hai PR có cùng số finding có thể có rủi ro rất khác nhau. Điều kiện gate nên chỉ rõ loại finding, phạm vi mã mới, severity hoặc thuộc tính rủi ro nào đang được kiểm soát.

## 10. Quy trình ưu tiên và xử lý finding

Một quy trình có thể thực hiện theo các bước sau:

```mermaid
flowchart TD
    A[Finding từ scanner hoặc review] --> B[Xác nhận commit, rule và nguồn bằng chứng]
    B --> C{Đủ dữ liệu để đánh giá?}
    C -- Chưa --> D[Bổ sung report, ngữ cảnh hoặc reproduction]
    D --> B
    C -- Đủ --> E[Đánh giá likelihood / exploitability]
    E --> F[Đánh giá impact và blast radius]
    F --> G[Đối chiếu severity, confidence và baseline]
    G --> H[Chọn priority và owner]
    H --> I{Có rủi ro cần chặn?}
    I -- Có --> J[Sửa hoặc áp dụng quy trình ngoại lệ có phê duyệt]
    I -- Không --> K[Đưa vào kế hoạch và theo dõi]
    J --> L[Chạy lại kiểm tra và lưu bằng chứng]
    K --> M[Rà soát theo thời hạn / khi bối cảnh đổi]
    L --> N[Cập nhật trạng thái finding]
    M --> N
```

Với mỗi finding, nên lưu tối thiểu:

1. Finding ID, rule ID, loại vấn đề và mô tả.
2. Commit SHA, PR, file/vị trí, baseline và inspection run.
3. Severity do công cụ cung cấp, confidence nếu có và phiên bản scanner/profile.
4. Bằng chứng về khả năng khai thác hoặc điều kiện lỗi.
5. Tác động, blast radius và các thành phần/dữ liệu bị ảnh hưởng.
6. Priority, owner, trạng thái và thời hạn xử lý.
7. Quyết định false positive hoặc risk accepted, lý do và người phê duyệt nếu có.
8. Kết quả xác minh sau sửa và liên kết đến run mới.

## 11. Ví dụ thực tế: ưu tiên cảnh báo trong PR thanh toán

Một PR thêm chức năng thanh toán và CI tạo ba finding:

| Finding | Dữ liệu ban đầu | Đánh giá theo ngữ cảnh |
|---|---|---|
| A – Xử lý lỗi API | Scanner báo kết quả lỗi từ payment provider có thể bị bỏ qua | Endpoint được gọi trong luồng thanh toán chính; nếu lỗi bị nuốt, hệ thống có thể hiển thị trạng thái sai. Cần xác minh bằng test và ưu tiên cao nếu đường đi được xác nhận. |
| B – Dependency vulnerability | Dependency scanner báo thư viện HTTP thuộc dải phiên bản bị ảnh hưởng | Cần kiểm tra dependency tree, reachability, endpoint có nhận dữ liệu không tin cậy và bản vá. Nếu thành phần dễ tổn thương được gọi trên luồng công khai, khả năng khai thác và impact tăng. |
| C – Complexity | Rule báo hàm định dạng biên nhận vượt ngưỡng complexity | Hàm chạy ở tác vụ nội bộ, không xử lý quyền hoặc dữ liệu nhạy cảm; complexity làm tăng chi phí bảo trì nhưng có thể lên kế hoạch nếu chưa ảnh hưởng độ tin cậy hiện tại. |

Nhóm không chỉ sắp xếp theo severity mặc định. Họ xác minh finding A bằng test để xem lỗi có thể làm sai trạng thái giao dịch; phân tích finding B bằng dependency graph và cách sử dụng thư viện; xem finding C cùng lịch sử thay đổi và khả năng gây regression. Sau đó, owner chọn thứ tự sửa, ghi lý do và cập nhật PR. Nếu một finding cần được chấp nhận tạm thời, ngoại lệ có thời hạn và biện pháp giảm thiểu được lưu cùng kết quả kiểm tra.

Sau khi sửa, CI chạy lại trên commit mới. Finding đã được giải quyết phải được xác nhận bằng kết quả phân tích mới; không đóng chỉ vì người phát triển đánh dấu hoàn tất. Nếu scanner vẫn báo do fingerprint hoặc cấu hình, nhóm điều tra sự khác biệt và lưu bằng chứng trước khi cập nhật trạng thái.

## 12. Theo dõi và hiệu chỉnh cách ưu tiên

Ưu tiên không phải quyết định một lần. Rủi ro có thể thay đổi khi dịch vụ được mở ra bên ngoài, dependency được nâng cấp, dữ liệu mới được phân loại nhạy cảm hoặc kiến trúc chuyển sang mô hình triển khai khác.

Nhóm nên theo dõi:

- Thời gian từ lúc phát hiện đến lúc xác nhận, sửa và đóng finding.
- Số finding P0/P1/P2/P3 còn mở và tuổi của từng finding.
- Finding mới trên mã mới so với finding tồn tại từ baseline.
- Tỷ lệ false positive và nguyên nhân báo nhầm theo rule/profile.
- Số ngoại lệ đang hiệu lực, quá hạn và được gia hạn.
- Các finding tái xuất hiện sau khi đã đóng.
- Sự cố hoặc regression có liên quan đến finding từng bị đánh giá thấp.

Nếu một rule tạo nhiều false positive, nhóm nên xem lại cấu hình, phạm vi hoặc cách diễn giải rule. Nếu nhiều lỗi nghiêm trọng lọt qua kiểm tra, cần xem lại profile, test, dữ liệu đầu vào và bước kiểm tra bị thiếu. Nếu ngoại lệ liên tục quá hạn, cần xem lại quyền phê duyệt và khả năng thực hiện biện pháp khắc phục.

Không dùng số lượng finding đã đóng làm thước đo duy nhất cho hiệu quả. Đóng nhiều finding mức thấp trong khi rủi ro lớn còn tồn tại có thể làm dashboard đẹp hơn mà không cải thiện an toàn hay độ tin cậy. Hãy kết hợp tuổi finding, mức rủi ro, chất lượng bằng chứng và kết quả vận hành.

## 13. Nguyên tắc thực hành

- Dùng severity của công cụ làm đầu vào; đánh giá priority theo khả năng xảy ra/khai thác, impact và blast radius.
- Kiểm tra đường tiếp cận, quyền cần có, điều kiện kích hoạt và reachability trước khi kết luận về exploitability.
- Đánh giá tác động đến dữ liệu, bảo mật, availability, nghiệp vụ và khả năng bảo trì.
- Tách confidence khỏi severity; ghi rõ điều gì đã xác minh và điều gì còn chưa chắc chắn.
- Ưu tiên finding mới trong PR khi có rủi ro đáng kể, đồng thời duy trì backlog có owner cho finding cũ.
- Phân biệt false positive với risk accepted; cả hai cần lý do và dấu vết phù hợp.
- Thiết kế quality gate theo điều kiện cụ thể và bằng chứng có thể kiểm chứng, không chỉ theo tổng số cảnh báo.
- Rà soát lại priority khi bối cảnh triển khai, dependency, dữ liệu hoặc phạm vi ảnh hưởng thay đổi.

Khi nhóm ưu tiên finding theo bằng chứng về khả năng khai thác, tác động và phạm vi ảnh hưởng, CI trở thành công cụ hỗ trợ quyết định có căn cứ. Nhóm có thể tập trung xử lý những vấn đề đe dọa dữ liệu, dịch vụ và nghiệp vụ trước, đồng thời quản lý nợ kỹ thuật còn lại bằng kế hoạch rõ ràng và có thể truy nguyên.
