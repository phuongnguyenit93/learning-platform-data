# Lập kế hoạch xử lý điểm nóng và nợ cũ theo rủi ro

## 1. Vì sao cần lập kế hoạch theo rủi ro?

Trong một hệ thống đã phát triển nhiều năm, không phải mọi phần mã cũ đều có mức nguy hiểm như nhau. Có module ít thay đổi, đã ổn định và có test tốt; cũng có module thường xuyên được sửa, phức tạp, thiếu kiểm thử và từng gây sự cố. Nếu cố gắng làm sạch toàn bộ codebase cùng lúc, nhóm có thể tiêu tốn nhiều tháng mà không giảm được rủi ro quan trọng nhất.

Continuous inspection cung cấp bằng chứng như complexity, duplication, findings, coverage và lịch sử thay đổi. Những chỉ số này giúp nhận diện nơi cần xem xét, nhưng không tự quyết định phần nào phải xử lý trước. Một class có complexity cao nhưng gần như không thay đổi có thể ít cấp bách hơn một module có complexity vừa phải nhưng liên tục gây lỗi trong luồng thanh toán.

Vì vậy, cần lập kế hoạch xử lý mã cũ theo **rủi ro thực tế và bằng chứng**. Kế hoạch tốt tập trung vào những vùng mã có khả năng gây tác động lớn, thường xuyên thay đổi hoặc cản trở công việc hiện tại. Mục tiêu là giảm xác suất và mức độ ảnh hưởng của lỗi, giảm chi phí thay đổi trong tương lai và giữ tiến độ sản phẩm.

Bài học này thuộc phạm vi continuous inspection: dùng kết quả phân tích cùng lịch sử thay đổi, lỗi vận hành và bối cảnh nghiệp vụ để nhận diện điểm nóng, chọn cách xử lý, lập thứ tự ưu tiên và đo hiệu quả cải tiến.

## 2. Phân biệt mã cũ, điểm nóng và nợ kỹ thuật

Ba khái niệm có liên quan nhưng không đồng nghĩa.

- **Mã cũ (legacy code):** phần mã đã tồn tại trong hệ thống và có thể mang theo giả định, kiến trúc, dependency hoặc cách kiểm thử từ giai đoạn trước. Mã cũ không tự động là mã kém chất lượng.
- **Điểm nóng (hotspot):** vùng mã có sự kết hợp đáng chú ý giữa mức độ thay đổi, độ phức tạp, lịch sử lỗi hoặc mức độ ảnh hưởng. Hotspot là nơi đáng điều tra vì nhiều rủi ro có thể tập trung.
- **Nợ kỹ thuật (technical debt):** lựa chọn hoặc tình trạng kỹ thuật làm tăng chi phí thay đổi, vận hành hoặc bảo trì trong tương lai. Nợ có thể là chủ ý để đáp ứng deadline hoặc phát sinh ngoài dự kiến.

Ví dụ:

| Vùng mã | Đặc điểm | Cách nhìn phù hợp |
|---|---|---|
| Module cũ, ít thay đổi, có test tốt | Lịch sử ổn định | Có thể theo dõi, chưa cần refactor lớn |
| Module phức tạp, thay đổi thường xuyên, nhiều bug | Nhiều tín hiệu rủi ro cùng xuất hiện | Hotspot cần ưu tiên đánh giá |
| Module có duplication nhưng không còn được dùng | Có nợ cấu trúc nhưng ít tác động hiện tại | Xác minh vòng đời trước khi đầu tư |
| Module mới nhưng thiếu test và xử lý dữ liệu nhạy cảm | Chưa phải legacy nhưng rủi ro cao | Cần xử lý theo rủi ro ngay |
| Thành phần dùng chung có API không ổn định | Nhiều module phụ thuộc | Rủi ro lan truyền cao |

Không nên dùng tuổi của file hoặc số lượng code smell làm định nghĩa duy nhất cho hotspot. Một vùng mã mới có thể là hotspot; một vùng mã lâu năm có thể vận hành ổn định.

## 3. Mục tiêu của kế hoạch xử lý

Trước khi chọn module để refactor, cần xác định kết quả mong muốn. Các mục tiêu thường gặp:

- Giảm lỗi production và sự cố lặp lại.
- Giảm rủi ro bảo mật hoặc lỗi xử lý dữ liệu quan trọng.
- Giảm thời gian cần thiết để thực hiện thay đổi thường xuyên.
- Tăng khả năng kiểm thử và độ tin cậy của các thay đổi.
- Giảm coupling hoặc phạm vi ảnh hưởng khi sửa code.
- Loại bỏ dependency lỗi thời hoặc không còn được hỗ trợ.
- Làm rõ ownership để issue không bị bỏ quên.
- Giảm chi phí vận hành và bảo trì dài hạn.

Mục tiêu cần có phạm vi và bằng chứng. Ví dụ, “làm sạch module order” quá rộng. Một mục tiêu tốt hơn là “giảm lỗi regression trong luồng tính tổng đơn hàng bằng cách bổ sung characterization tests, tách quy tắc tính tiền khỏi persistence và theo dõi defect trong các release tiếp theo”.

Không phải mọi nợ kỹ thuật đều cần xóa. Một số khoản nợ có thể chấp nhận nếu chi phí xử lý lớn hơn lợi ích dự kiến và rủi ro được kiểm soát. Quyết định chấp nhận cũng cần owner, lý do và thời điểm xem xét lại.

## 4. Tạo inventory các vùng mã cần đánh giá

Bước đầu tiên là lập danh sách module, package hoặc thành phần nghiệp vụ trong phạm vi hệ thống. Không nên bắt đầu bằng một danh sách finding rời rạc vì một finding riêng lẻ chưa cho biết vùng mã đó quan trọng đến đâu.

Inventory có thể ghi:

- Tên module/service và chức năng nghiệp vụ.
- Owner hoặc team chịu trách nhiệm.
- Mức độ quan trọng đối với hoạt động sản phẩm.
- Các module phụ thuộc vào nó và dependency mà nó sử dụng.
- Ngôn ngữ, framework, runtime và trạng thái hỗ trợ.
- Mức độ thay đổi trong một khoảng thời gian.
- Lịch sử bug, incident và rollback.
- Measures từ continuous inspection.
- Test coverage và loại test hiện có.
- Trạng thái vận hành, tải và mức độ phơi lộ.
- Kế hoạch thay thế hoặc vòng đời dự kiến.

Ví dụ inventory:

| Module | Vai trò | Thay đổi gần đây | Lịch sử lỗi | Tín hiệu phân tích | Owner |
|---|---|---|---|---|---|
| payment | Xử lý giao dịch | Cao | Nhiều regression | Complexity cao, test thiếu | Payments |
| catalog | Quản lý danh mục | Trung bình | Thấp | Duplication vừa | Commerce |
| reporting | Tạo báo cáo | Thấp | Một số timeout | Query phức tạp | Data Platform |
| common | Thư viện dùng chung | Cao | Lỗi lan nhiều module | Coupling cao | Platform |

Đây là ví dụ minh họa. Các mức Cao/Trung bình/Thấp cần được xác định từ dữ liệu và quy ước của tổ chức.

## 5. Thu thập bằng chứng từ nhiều nguồn

Không có một metric đơn lẻ nào đủ để xác định ưu tiên. Hãy kết hợp dữ liệu kỹ thuật, vận hành và nghiệp vụ.

| Nguồn bằng chứng | Thông tin có thể lấy | Giá trị khi đánh giá rủi ro |
|---|---|---|
| Git history | Tần suất commit, file/module thường thay đổi, số tác giả | Xác định vùng thay đổi liên tục và phụ thuộc vào ít người |
| Issue/bug tracker | Bug theo module, severity, thời gian mở/đóng | Xác định lỗi lặp lại và chi phí xử lý |
| Incident/postmortem | Sự cố, nguyên nhân gốc, tác động người dùng | Nhận diện rủi ro đã xảy ra thực tế |
| CI/test reports | Test failure, flaky tests, coverage | Đánh giá khả năng phát hiện regression |
| Static analysis | Complexity, duplication, code smells, findings | Nhận diện cấu trúc khó bảo trì |
| Dependency/SCA | Thành phần lỗi thời, vulnerability, license | Đánh giá rủi ro từ dependency |
| Runtime telemetry | Error rate, latency, saturation, retry | Hiểu tác động khi code chạy thực tế |
| Architecture/dependency graph | Fan-in, fan-out, coupling, critical path | Ước lượng phạm vi lan truyền |
| Product/business context | Giá trị giao dịch, dữ liệu nhạy cảm, SLA | Đánh giá hậu quả nghiệp vụ |

Mỗi nguồn có giới hạn. Git churn cao có thể do refactor hoặc generated code; số finding cao có thể do scanner mới bật rule; coverage thấp không tự chứng minh module gây lỗi. Cần đọc dữ liệu trong bối cảnh và xác minh các giả thuyết quan trọng.

### 5.1. Dùng khoảng thời gian nhất quán

Khi so sánh thay đổi hoặc defect giữa module, hãy dùng khoảng thời gian phù hợp và ghi rõ. Một module vừa có release lớn có thể có churn tăng đột biến; một module lâu không thay đổi có thể không có đủ mẫu để kết luận.

Không so sánh số bug tuyệt đối giữa module có quy mô rất khác nhau mà không xem xét số lần thay đổi, số release, mức sử dụng hoặc độ quan trọng.

### 5.2. Gắn dữ liệu với phiên bản

Measures, findings và dependency advisories thay đổi theo scanner, profile và thời điểm. Khi tạo inventory, ghi commit, analysis ID, thời điểm và phiên bản policy/công cụ nếu có. Dùng snapshot mới nhất hợp lệ cho quyết định hiện tại, nhưng giữ lịch sử để xem xu hướng.

## 6. Nhận diện hotspot bằng sự kết hợp tín hiệu

Một hotspot thường có một số dấu hiệu cùng xuất hiện:

- Thay đổi thường xuyên hoặc nhiều lần sửa cùng một vùng.
- Complexity cao hoặc nhiều nhánh logic.
- Lịch sử bug, incident hoặc rollback đáng kể.
- Test thiếu, flaky hoặc khó tạo dữ liệu kiểm thử.
- Coupling cao, nhiều caller hoặc nhiều module phụ thuộc.
- Dependency cũ hoặc có rủi ro bảo mật.
- Ownership không rõ hoặc chỉ một vài người hiểu code.
- Thời gian sửa lỗi hoặc review kéo dài.
- Vùng mã nằm trên luồng nghiệp vụ quan trọng.

Một cách trực quan là xem churn và complexity cùng nhau:

| | Complexity thấp | Complexity cao |
|---|---|---|
| Churn thấp | Có thể ổn định; theo dõi | Khó hiểu nhưng ít thay đổi; xem xét theo tác động |
| Churn cao | Thay đổi nhiều nhưng cấu trúc có thể đơn giản | Hotspot đáng chú ý; ưu tiên điều tra |

Ma trận này chỉ là bước sàng lọc. Một module có churn thấp nhưng nằm trên ranh giới bảo mật hoặc xử lý dữ liệu nhạy cảm vẫn có thể cần ưu tiên cao.

### 6.1. Hotspot cần được xác minh

Metric giúp chỉ ra nơi cần xem xét, không tự đưa ra quyết định refactor. Developer hoặc owner cần kiểm tra:

- Có thực sự khó thay đổi không?
- Bug có tập trung ở vùng code này không?
- Có test đủ để bảo vệ hành vi không?
- Dependency có làm thay đổi một nơi ảnh hưởng nhiều nơi không?
- Mức độ quan trọng nghiệp vụ là gì?
- Có kế hoạch thay thế module trong thời gian gần không?

Nếu bằng chứng không đủ, ghi nhận độ tin cậy thấp và thu thập thêm dữ liệu trước khi đầu tư lớn.

## 7. Đánh giá xác suất và tác động

Một mô hình dễ giải thích là đánh giá hai chiều:

- **Likelihood (khả năng xảy ra):** khả năng vùng mã tiếp tục gây lỗi hoặc tạo chi phí thay đổi trong khoảng thời gian quan tâm.
- **Impact (mức độ tác động):** hậu quả nếu lỗi xảy ra hoặc vùng mã tiếp tục cản trở thay đổi.

Có thể dùng thang ordinal 1–5:

| Điểm | Likelihood | Impact |
|---:|---|---|
| 1 | Hiếm, ít thay đổi, ít tín hiệu lỗi | Ảnh hưởng nhỏ, dễ khôi phục |
| 2 | Thấp, có ít tín hiệu đáng chú ý | Giới hạn trong một chức năng nhỏ |
| 3 | Có thể xảy ra, có thay đổi/lỗi lặp lại | Ảnh hưởng một module hoặc nhóm người dùng |
| 4 | Cao, thường xuyên thay đổi hoặc có incident | Ảnh hưởng nhiều module hoặc chức năng quan trọng |
| 5 | Rất cao hoặc đã có sự cố lặp lại | Ảnh hưởng nghiêm trọng tới giao dịch, dữ liệu, bảo mật hoặc SLA |

Định nghĩa chi tiết phải được điều chỉnh theo domain. Thang điểm không phải xác suất thống kê nếu chưa được hiệu chuẩn bằng dữ liệu lịch sử.

### 7.1. Ma trận rủi ro

Có thể tính điểm sàng lọc:

\[
R = L \times I
\]

Trong đó L là likelihood và I là impact, mỗi giá trị từ 1 đến 5. Điểm nằm trong khoảng 1–25.

| R (tham khảo) | Nhóm ưu tiên | Hành động gợi ý |
|---:|---|---|
| 1–4 | Thấp | Theo dõi, xử lý khi có thay đổi phù hợp |
| 5–9 | Trung bình | Lập backlog và xử lý theo cơ hội |
| 10–15 | Cao | Có owner, kế hoạch và mốc thời gian |
| 16–25 | Rất cao | Đánh giá sớm, giảm phơi lộ hoặc lập kế hoạch xử lý ưu tiên |

Ngưỡng trên chỉ là ví dụ để nhóm thống nhất cách thảo luận. Không nên coi 15 và 16 là hai mức rủi ro khác biệt khách quan nếu dữ liệu đầu vào chỉ là đánh giá định tính.

### 7.2. Không để phép nhân che lấp điều kiện bắt buộc

Một vulnerability nghiêm trọng, nguy cơ mất dữ liệu hoặc vi phạm nghĩa vụ bảo mật có thể cần hành động ngay dù likelihood được đánh giá thấp. Hãy định nghĩa các trigger bắt buộc riêng thay vì để mọi trường hợp phụ thuộc vào điểm tích.

## 8. Bổ sung độ lan truyền và khả năng phát hiện

Likelihood × impact là nền tảng đơn giản, nhưng với hệ thống nhiều module nên xem thêm hai khía cạnh:

- **Blast radius:** lỗi có thể lan sang bao nhiêu module, dịch vụ hoặc luồng nghiệp vụ.
- **Detectability:** test, monitoring và alert có khả năng phát hiện lỗi trước khi người dùng bị ảnh hưởng hay không.

Ví dụ, một hàm common có thể ít phức tạp nhưng được nhiều service gọi. Một lỗi trong đó có thể lan rộng. Một module có coverage cao nhưng chỉ có assertion yếu cũng có thể khó phát hiện regression.

Có thể dùng các câu hỏi định tính:

| Khía cạnh | Câu hỏi |
|---|---|
| Blast radius | Có bao nhiêu caller, service hoặc workflow phụ thuộc? |
| Detectability | Có test, alert và telemetry phát hiện lỗi sớm không? |
| Recoverability | Có rollback, feature flag hoặc cách khôi phục an toàn không? |
| Exposure | Code có xử lý dữ liệu nhạy cảm hoặc endpoint công khai không? |

Không nhất thiết biến tất cả thành một công thức nhiều trọng số. Ghi chúng như các yếu tố điều chỉnh và giải thích rõ lý do ưu tiên thường hữu ích hơn một điểm phức tạp khó kiểm chứng.

## 9. Phân biệt rủi ro kỹ thuật và chi phí nợ kỹ thuật

Rủi ro và nợ kỹ thuật liên quan nhưng cần được quản lý riêng:

- **Rủi ro:** khả năng xảy ra một sự kiện bất lợi và hậu quả của nó.
- **Nợ kỹ thuật:** chi phí bổ sung phải trả do cấu trúc hoặc lựa chọn kỹ thuật hiện tại.
- **Interest (lãi nợ):** chi phí phát sinh lặp lại mỗi lần sửa, kiểm thử, vận hành hoặc tích hợp vùng mã đó.

Ví dụ, một module có duplication cao nhưng ít thay đổi có thể mang nợ kỹ thuật mà chưa tạo chi phí đáng kể trong quý hiện tại. Một module có duplication thấp nhưng nằm trong luồng xử lý giao dịch, thường xuyên gây regression và khó kiểm thử có thể có rủi ro cao.

Kế hoạch nên cân nhắc cả hai:

1. Xử lý rủi ro có hậu quả lớn hoặc đang hiện hữu.
2. Xử lý nợ làm chậm công việc thường xuyên.
3. Không đầu tư refactor chỉ để cải thiện metric nếu không có lợi ích cụ thể.

## 10. Xây dựng risk register cho hotspot

Risk register là danh sách có cấu trúc để theo dõi vùng mã, bằng chứng, mức rủi ro, quyết định và tiến độ.

Các trường hữu ích:

| Trường | Nội dung |
|---|---|
| ID | Mã hotspot hoặc risk item |
| Component | Module/package/class liên quan |
| Business function | Luồng nghiệp vụ bị ảnh hưởng |
| Evidence | Churn, defects, incidents, metrics, dependencies |
| Likelihood/Impact | Đánh giá và lý do |
| Blast radius | Phạm vi ảnh hưởng |
| Confidence | Mức tin cậy của bằng chứng |
| Proposed action | Hành động dự kiến |
| Owner | Người/team chịu trách nhiệm |
| Priority/target date | Mức ưu tiên và thời điểm xem xét |
| Status | Open, planned, in progress, mitigated, accepted |
| Verification | Cách xác nhận rủi ro đã giảm |

Ví dụ:

~~~yaml
risk_item:
  id: HOT-014
  component: payment-calculation
  business_function: transaction-total
  evidence:
    change_frequency: high
    defect_history: repeated_regressions
    complexity: high
    test_confidence: low
  assessment:
    likelihood: 4
    impact: 5
    score: 20
    confidence: medium
  action:
    strategy: characterize_then_refactor
    owner: payments-team
    target: next_two_iterations
  status: planned
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc. Không đưa dữ liệu nhạy cảm hoặc thông tin sự cố bị hạn chế vào backlog công khai. Link tới bằng chứng theo quyền truy cập phù hợp.

## 11. Xác định thứ tự ưu tiên

Khi có nhiều hotspot, không nên chỉ sắp xếp theo complexity cao nhất. Một cách ưu tiên thực tế là xét lần lượt:

1. Rủi ro an toàn, bảo mật, mất dữ liệu hoặc nghĩa vụ bắt buộc.
2. Vùng có incident hoặc defect nghiêm trọng lặp lại.
3. Vùng thường xuyên thay đổi và đang gây chậm delivery.
4. Thành phần dùng chung có blast radius lớn.
5. Nợ kỹ thuật làm tăng chi phí của roadmap sắp tới.
6. Vùng ít thay đổi, tác động thấp và có thể theo dõi.

Sau khi phân nhóm, cân nhắc effort và dependency. Một thay đổi nhỏ có thể giảm rủi ro cao ngay; một rewrite lớn có thể mất nhiều quý và tạo rủi ro chuyển đổi mới.

### 11.1. Ma trận ưu tiên và effort

| Rủi ro | Effort nhỏ | Effort vừa | Effort lớn |
|---|---|---|---|
| Rất cao | Làm sớm, giảm phơi lộ ngay | Lập kế hoạch ưu tiên | Chia thành các bước giảm rủi ro trước |
| Cao | Xếp vào iteration gần | Có owner và milestone | Đánh giá phương án cô lập/thay thế |
| Trung bình | Xử lý khi có thay đổi | Lập backlog có thứ tự | So sánh lợi ích với chi phí |
| Thấp | Không gián đoạn công việc chính | Theo dõi | Thường hoãn hoặc chấp nhận có điều kiện |

Effort không được dùng để bỏ qua rủi ro nghiêm trọng. Nếu xử lý toàn bộ quá lớn, hãy tìm bước giảm thiểu tức thời như thêm kiểm soát đầu vào, feature flag, monitoring, giới hạn truy cập hoặc cô lập module.

## 12. Chọn chiến lược xử lý phù hợp

Không phải mọi hotspot đều cần cùng một cách làm.

| Chiến lược | Khi phù hợp | Lưu ý |
|---|---|---|
| Refactor khi có thay đổi | Vùng mã đang được sửa thường xuyên | Chia nhỏ, giữ hành vi và thêm test |
| Characterization tests | Hành vi cũ phức tạp hoặc tài liệu thiếu | Ghi lại hành vi thực tế trước khi sửa |
| Encapsulation/wrapper | Dependency cũ khó thay trực tiếp | Tạo ranh giới để thay dần |
| Modularization | Coupling và trách nhiệm quá rộng | Xác định API và ownership |
| Strangler pattern | Có thể thay một phần hệ thống từng bước | Định tuyến và đối chiếu hành vi |
| Replace component | Thành phần hết hỗ trợ hoặc rủi ro không chấp nhận được | Lập kế hoạch migration và rollback |
| Containment | Chưa thể refactor ngay | Giới hạn input, quyền, traffic hoặc blast radius |
| Accept and monitor | Rủi ro thấp, chi phí xử lý lớn | Ghi owner, lý do và ngày review |

Chọn chiến lược dựa trên mục tiêu, khả năng kiểm thử, dependency và thời gian. Không nên mặc định rewrite là cách tốt nhất. Một wrapper và test contract có thể giảm rủi ro nhanh hơn thay thế toàn bộ hệ thống.

## 13. Bắt đầu bằng characterization tests

Mã cũ có thể chứa hành vi không được mô tả đầy đủ. Trước khi refactor, cần hiểu hành vi hiện tại, kể cả các trường hợp kỳ lạ mà hệ thống đang phụ thuộc.

Characterization tests ghi nhận hành vi quan sát được:

- Input và output của các luồng quan trọng.
- Quy tắc làm tròn, timezone và định dạng.
- Side effect và thứ tự tương tác với hệ thống ngoài.
- Xử lý lỗi, retry và timeout.
- Hành vi tương thích với dữ liệu lịch sử.
- Boundary cases và dữ liệu không hợp lệ.

Không nên coi mọi hành vi hiện tại đều đúng về nghiệp vụ. Hãy phân loại behavior thành “cần giữ tương thích”, “được xác nhận là lỗi cần sửa” hoặc “chưa rõ, cần owner quyết định”.

### 13.1. Test trước, refactor sau

Một trình tự an toàn:

1. Chọn một luồng có giá trị và phạm vi giới hạn.
2. Thu thập ví dụ input/output từ test, log hoặc dữ liệu đã được phép sử dụng.
3. Viết characterization tests.
4. Chạy test trên implementation hiện tại để xác nhận baseline.
5. Refactor từng bước.
6. Chạy lại test và các regression tests liên quan.
7. So sánh output và telemetry.
8. Triển khai có kiểm soát và theo dõi.

Với hệ thống có dữ liệu thật, không đưa dữ liệu cá nhân hoặc bí mật production vào test fixture. Tạo dữ liệu đã ẩn danh hoặc tổng hợp theo policy.

## 14. Refactor theo lát cắt nhỏ

Một kế hoạch an toàn chia thay đổi thành các lát cắt có thể review và rollback.

Ví dụ với module payment-calculation:

- Tách hàm tính thuế khỏi hàm lưu giao dịch.
- Đặt tên rõ cho các quy tắc làm tròn.
- Thêm test cho boundary values.
- Đưa dependency tới clock/rate provider qua interface.
- Cô lập persistence sau một adapter.
- Đo lại complexity và thời gian sửa bug sau một số iteration.

Mỗi lát cắt nên có:

- Mục tiêu cụ thể.
- Phạm vi file/module rõ.
- Test bảo vệ hành vi.
- Điều kiện hoàn thành.
- Người review.
- Phương án rollback hoặc feature flag nếu ảnh hưởng runtime.

Tránh kết hợp refactor lớn với thay đổi nghiệp vụ không liên quan. Nếu test thất bại, nhóm cần phân biệt regression do refactor hay do behavior change.

## 15. Xử lý hotspot theo thay đổi thực tế

Một cách giảm chi phí là áp dụng nguyên tắc “touch it, improve it” có kiểm soát: khi một vùng mã cũ được thay đổi vì feature hoặc bug fix, thực hiện cải tiến nhỏ liên quan trực tiếp nếu có thể chứng minh an toàn.

Ví dụ:

- Thêm test cho nhánh logic vừa sửa.
- Giảm duplication trong đoạn code đang được chỉnh.
- Tách điều kiện phức tạp thành hàm có tên.
- Loại bỏ dependency không cần thiết trong module đang thay đổi.
- Cập nhật comment hoặc tài liệu sai.
- Ghi nhận phần nợ lớn hơn vào backlog thay vì mở rộng PR.

Không biến mỗi PR thành một đợt refactor không giới hạn. Phần cải tiến phải tương xứng với phạm vi và rủi ro của thay đổi, được review riêng nếu làm tăng đáng kể diff.

## 16. Dùng baseline để không biến toàn bộ legacy thành blocker

Một codebase lâu năm có thể đã có nhiều findings. Nếu bật quality gate nghiêm ngặt cho toàn bộ mã ngay lập tức, hàng loạt PR sẽ bị chặn vì nợ lịch sử không liên quan tới thay đổi hiện tại.

Có thể áp dụng:

- Quality gate trên new code để không tạo thêm nợ.
- Baseline hoặc snapshot cho findings cũ đã biết.
- Backlog riêng cho hotspot cũ có mức rủi ro cao.
- Quy tắc không cho phép tăng severity hoặc thêm finding mới ở vùng được kiểm soát.
- Mục tiêu giảm dần số finding cũ theo thời gian.

Baseline phải minh bạch và có thể truy nguyên. Không nên dùng suppression hoặc exclusion rộng để làm dashboard đẹp hơn. Finding cũ vẫn cần được quản lý và có owner nếu rủi ro đáng kể.

### 16.1. Ratchet policy

Ratchet là cách nâng dần tiêu chuẩn khi nhóm có khả năng đáp ứng:

1. Ghi nhận baseline hiện tại.
2. Chặn nợ mới trong code mới.
3. Chọn một nhóm hotspot để giảm nợ cũ.
4. Khi kết quả cải thiện ổn định, nâng ngưỡng hoặc mở rộng phạm vi.
5. Ghi lại mốc policy để so sánh lịch sử.

Ví dụ, coverage của new code có thể được giữ trên ngưỡng hiện tại, sau đó tăng dần theo quý. Không nâng threshold đột ngột nếu test infrastructure chưa đáp ứng.

## 17. Lập roadmap theo năng lực và dependency

Backlog nợ kỹ thuật cần được chuyển thành roadmap có thể thực hiện. Một roadmap nên thể hiện:

- Nhóm hotspot ưu tiên.
- Kết quả rủi ro cần giảm.
- Work item cụ thể và dependency.
- Owner chịu trách nhiệm.
- Effort ước tính theo khoảng, không giả vờ chính xác.
- Milestone và tiêu chí xác minh.
- Công việc feature/maintenance liên quan.
- Rủi ro còn lại sau mỗi giai đoạn.

Có thể chia thành các horizon:

| Horizon | Mục tiêu | Ví dụ |
|---|---|---|
| Ngay lập tức | Giảm phơi lộ rủi ro cao | Thêm validation, alert, feature flag, giới hạn quyền |
| 1–2 iteration | Tạo khả năng sửa an toàn | Characterization tests, tách dependency, sửa finding nghiêm trọng |
| 1–2 quý | Cải thiện cấu trúc hotspot | Modularize, giảm coupling, thay component có kiểm soát |
| Dài hạn | Giảm nợ mang tính kiến trúc | Thay thế service, chuẩn hóa API hoặc data model |

Horizon chỉ là ví dụ. Cần căn cứ vào release cadence, năng lực team và mức độ rủi ro.

### 17.1. Không lập roadmap chỉ bằng danh sách refactor

Mỗi mục nên gắn với kết quả quan sát được. “Refactor class A” là hoạt động; “giảm lỗi regression ở luồng hoàn tiền và rút thời gian xác minh thay đổi” là mục tiêu. Hoạt động cần phục vụ mục tiêu và có cách xác nhận.

## 18. Dành năng lực cho nợ kỹ thuật

Nếu mọi sprint chỉ chứa feature work, nợ kỹ thuật thường tiếp tục tăng. Nếu dành quá nhiều thời gian cho refactor không có ưu tiên, delivery cũng bị ảnh hưởng.

Nhóm có thể dành một phần năng lực cố định hoặc phân bổ theo rủi ro. Không có tỷ lệ chung cho mọi team. Ví dụ, một nhóm có thể dành một phần capacity mỗi iteration cho hotspot đang gây incident; khi rủi ro cao được xử lý, phần capacity có thể chuyển sang nợ tiếp theo.

Cách quản lý:

- Ước lượng capacity thực tế sau support/on-call.
- Đưa work item nợ kỹ thuật vào cùng backlog với feature.
- Ghi rõ trade-off nếu hoãn xử lý.
- Theo dõi WIP để tránh mở quá nhiều đợt refactor.
- Dừng hoặc thu nhỏ công việc nếu bằng chứng cho thấy lợi ích thấp.
- Xem lại ưu tiên khi có incident hoặc thay đổi roadmap.

Không dùng một tỷ lệ cố định làm KPI cho mọi team. Mức đầu tư nên phản ánh rủi ro, chi phí hiện tại và giá trị thay đổi trong tương lai.

## 19. Quản lý dependency và rủi ro thay thế

Một hotspot có thể phụ thuộc vào thư viện cũ hoặc framework đã hết hỗ trợ. Khi đó, refactor nội bộ có thể không đủ.

Đánh giá:

- Phiên bản còn được hỗ trợ hay không.
- Có vulnerability hoặc license concern không.
- Dependency có được dùng trực tiếp hay qua nhiều lớp.
- API thay thế có tương thích không.
- Dữ liệu hoặc protocol có cần migration không.
- Có thể chạy song song phiên bản cũ/mới không.
- Có kế hoạch rollback và kiểm tra tính toàn vẹn dữ liệu không.

Với thay thế lớn, có thể dùng adapter, strangler pattern hoặc dual-run để giảm rủi ro. Tuy nhiên, dual-write hoặc đồng bộ hai hệ thống có thể tạo inconsistency; cần thiết kế idempotency, reconciliation và ownership rõ ràng.

Không cập nhật dependency chỉ để làm sạch số liệu mà bỏ qua compatibility và release risk.

## 20. Xác minh kết quả sau khi xử lý

Hoàn thành refactor không tự chứng minh rủi ro đã giảm. Cần kiểm tra cả chỉ số kỹ thuật lẫn kết quả vận hành.

Trước và sau khi xử lý, có thể so sánh:

- Findings mới và findings đã đóng theo severity.
- Complexity của vùng được sửa.
- Duplication trong phạm vi liên quan.
- Coverage và loại test được bổ sung.
- Test failure/flaky rate.
- Defect/incident liên quan trong các release tiếp theo.
- Thời gian thực hiện thay đổi hoặc review.
- Số module bị ảnh hưởng bởi một thay đổi.
- Hiệu năng, latency và resource usage nếu code nằm trên đường chạy nóng.

Dùng cùng scope và định nghĩa metric khi so sánh. Nếu scanner version, profile hoặc baseline thay đổi, ghi rõ vì kết quả có thể không còn tương đương.

### 20.1. Không dùng một metric làm bằng chứng duy nhất

Complexity giảm nhưng defect không giảm có thể do nguyên nhân nằm ở thiết kế dữ liệu hoặc test. Coverage tăng nhưng test assertion yếu không nhất thiết giảm rủi ro. Duplication giảm do chuyển code sang module khác cũng không chứng minh maintainability tốt hơn.

Kết hợp measures với review, test behavior và telemetry.

## 21. Ví dụ: ưu tiên hotspot trong hệ thống thương mại điện tử

Giả sử nhóm có ba vùng cần xem xét:

| Vùng | Bằng chứng | Rủi ro | Hành động đầu tiên |
|---|---|---|---|
| Payment calculation | Thay đổi thường xuyên, nhiều regression, complexity cao, test thiếu | Rất cao | Characterization tests, giới hạn thay đổi và refactor theo lát cắt |
| Catalog import | Duplication vừa, ít incident, thay đổi theo đợt | Trung bình | Ghi backlog, gom logic validate khi có feature tiếp theo |
| Reporting query | Timeout định kỳ, query phức tạp, phụ thuộc dữ liệu lớn | Cao | Đo query/telemetry, bổ sung test dữ liệu biên, tối ưu truy vấn có kiểm chứng |

Một kế hoạch có thể là:

1. Xử lý payment calculation trước vì kết hợp lịch sử regression và tác động giao dịch.
2. Điều tra reporting query bằng telemetry để xác định bottleneck trước khi refactor.
3. Đưa catalog import vào backlog và cải thiện khi có thay đổi phù hợp.
4. Theo dõi defect, latency, test stability và measures sau mỗi lần triển khai.
5. Đánh giá lại thứ tự nếu xuất hiện incident hoặc thay đổi business priority.

Điểm quan trọng là thứ tự xuất phát từ bằng chứng và tác động, không phải module có số complexity cao nhất.

## 22. Ví dụ: kế hoạch một iteration cho hotspot

Một iteration có thể được chia thành các work item:

| Work item | Mục tiêu | Điều kiện hoàn thành |
|---|---|---|
| Phân tích lịch sử lỗi payment | Xác định nhánh logic gây regression | Có danh sách defect và root-cause evidence |
| Bổ sung characterization tests | Bảo vệ behavior hiện tại | Test tái lập các case quan trọng |
| Tách tax calculation | Giảm coupling | Interface rõ, test pass |
| Thêm telemetry cho reporting | Xác định nguyên nhân timeout | Có latency/query metrics theo workload |
| Chặn nợ mới | Không tăng finding nghiêm trọng | PR gate hoạt động trên new code |

Không nhất thiết hoàn tất toàn bộ refactor trong một iteration. Có thể đặt mục tiêu đầu tiên là tăng khả năng quan sát và kiểm thử, sau đó tiếp tục tách module.

## 23. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Chọn hotspot chỉ vì complexity cao | Đầu tư vào vùng ít tác động | Kết hợp churn, defects, blast radius và business criticality |
| Refactor toàn bộ legacy cùng lúc | Rủi ro regression và chi phí lớn | Chia nhỏ theo hotspot và mục tiêu |
| Rewrite không có characterization tests | Mất hành vi tương thích | Ghi nhận behavior trước khi thay |
| Dùng coverage làm đại diện cho chất lượng test | Test có thể chạy code nhưng không kiểm tra kết quả | Review assertion và scenario quan trọng |
| Đóng finding để giảm số lượng | Rủi ro thực tế còn nguyên | Xác minh nguyên nhân và trạng thái |
| Suppress hàng loạt issue cũ | Che mất hotspot quan trọng | Baseline minh bạch, backlog có owner |
| Không có owner cho nợ kỹ thuật | Work item liên tục bị hoãn | Gán owner và mốc review |
| Ưu tiên theo effort thấp | Bỏ qua rủi ro nghiêm trọng | Rủi ro quyết định mức khẩn cấp; effort quyết định cách chia nhỏ |
| Refactor lẫn thay đổi nghiệp vụ lớn | Khó xác định nguồn regression | Tách thay đổi hoặc có kiểm soát rõ |
| Đo trước/sau bằng scope khác nhau | Kết luận cải thiện sai | Giữ định nghĩa và ghi mốc policy |
| Đặt KPI số finding đóng | Khuyến khích xử lý bề mặt | Đo rủi ro và kết quả vận hành |

## 24. Checklist lập kế hoạch xử lý hotspot và nợ cũ

### Inventory và bằng chứng

- [ ] Đã xác định module, chức năng nghiệp vụ và owner.
- [ ] Có lịch sử thay đổi, defect và incident liên quan.
- [ ] Có measures static analysis và test/coverage.
- [ ] Đã xem dependency graph và blast radius.
- [ ] Dữ liệu gắn với commit, analysis và thời điểm rõ ràng.
- [ ] Giả thuyết hotspot đã được owner xác minh.

### Đánh giá và ưu tiên

- [ ] Likelihood và impact có lý do cụ thể.
- [ ] Rủi ro bảo mật/dữ liệu bắt buộc có trigger riêng.
- [ ] Có xem xét detectability, recoverability và business criticality.
- [ ] Effort và dependency được ước lượng.
- [ ] Quyết định accept/mitigate/refactor/replace có owner.
- [ ] Risk register có confidence và ngày review.

### Kế hoạch xử lý

- [ ] Có mục tiêu kết quả, không chỉ tên hoạt động refactor.
- [ ] Chia việc thành lát cắt nhỏ và có thể review.
- [ ] Characterization/regression tests được bổ sung khi cần.
- [ ] Có phương án containment trong lúc chờ xử lý sâu.
- [ ] Baseline và new-code gate được quản lý minh bạch.
- [ ] Roadmap phù hợp capacity và release cadence.
- [ ] Có rollback/feature flag cho thay đổi rủi ro cao.

### Xác minh và cải tiến

- [ ] Có số liệu trước/sau cùng scope.
- [ ] Đã chạy test và analysis phù hợp.
- [ ] Theo dõi incident/defect sau triển khai.
- [ ] Xác nhận metric cải thiện không do thay đổi exclusions hoặc baseline.
- [ ] Risk register được cập nhật và đánh giá lại.
- [ ] Bài học được đưa vào rule, test hoặc quy trình để tránh tái diễn.

## 25. Nguyên tắc vận hành lâu dài

Hotspot và nợ kỹ thuật thay đổi theo thời gian. Một module ít thay đổi hôm nay có thể trở thành điểm nóng khi roadmap đưa thêm chức năng vào; một vùng từng gây sự cố có thể giảm ưu tiên sau khi được cô lập và có test tốt.

Nên cập nhật inventory và risk register theo chu kỳ, đồng thời kích hoạt đánh giá lại khi có incident, thay đổi kiến trúc, dependency advisory hoặc roadmap lớn. Giữ lịch sử assessment để biết vì sao một hotspot từng được ưu tiên và bằng chứng nào làm mức rủi ro thay đổi.

Kết hợp kiểm soát new code với kế hoạch giảm nợ cũ. New-code gate giúp không tạo thêm nợ; roadmap hotspot xử lý các vùng legacy đã tích lũy rủi ro. Hai cơ chế bổ sung nhau và cần có owner, capacity cùng cách xác minh riêng.

## 26. Kết luận

Lập kế hoạch xử lý điểm nóng và nợ cũ theo rủi ro giúp nhóm đầu tư vào nơi có tác động lớn thay vì cố gắng làm sạch mọi phần mã cũ cùng lúc. Kết hợp lịch sử thay đổi, bug/incident, complexity, duplication, coverage, dependency graph và bối cảnh nghiệp vụ để xác định hotspot; đánh giá likelihood, impact, blast radius và khả năng phát hiện để sắp xếp ưu tiên.

Sau đó, chọn cách xử lý phù hợp: containment, characterization tests, refactor theo lát cắt, modularization hoặc thay thế có kiểm soát. Dùng baseline minh bạch để ngăn nợ mới, lập roadmap có owner và capacity, rồi xác minh bằng test, measures và kết quả vận hành. Kế hoạch tốt không chỉ làm giảm một con số trên dashboard; nó làm cho hệ thống an toàn hơn, dễ thay đổi hơn và ít tạo sự cố hơn theo thời gian.
