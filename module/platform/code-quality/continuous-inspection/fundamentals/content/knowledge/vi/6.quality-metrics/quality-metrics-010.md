# Tránh xem một điểm tổng hợp là bằng chứng đầy đủ về chất lượng

Một dashboard có thể hiển thị điểm chất lượng mã là 92/100 và dùng màu xanh để báo trạng thái tốt. Con số đó dễ đọc, thuận tiện để so sánh và hữu ích khi theo dõi xu hướng. Tuy nhiên, cùng một điểm tổng hợp có thể che giấu những tình trạng rất khác nhau: một dự án có coverage cao nhưng còn lỗ hổng nghiêm trọng, một dự án có ít duplication nhưng complexity tập trung ở một module quan trọng, hoặc một dự án có điểm thấp chủ yếu vì nợ kỹ thuật cũ không liên quan đến thay đổi hiện tại.

Chất lượng phần mềm có nhiều chiều cạnh và phụ thuộc vào mục tiêu, rủi ro cùng bối cảnh sử dụng. Một điểm tổng hợp chỉ là cách tóm tắt một tập chỉ số theo công thức và trọng số nhất định. Nó không tự giải thích nguyên nhân, không chứng minh hành vi đúng và không thay thế việc đọc bằng chứng gốc. Trong phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, bài học này hướng dẫn cách đọc điểm tổng hợp một cách thận trọng, phân tích các chỉ số coverage, duplication, complexity, issue và kết quả kiểm thử, từ đó đưa ra quyết định cải tiến có căn cứ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích điểm tổng hợp được tạo ra như thế nào và vì sao nó không đại diện đầy đủ cho chất lượng.
- Nhận diện rủi ro do trọng số, chuẩn hóa, dữ liệu thiếu và hiệu ứng bù trừ giữa các chỉ số.
- Đọc riêng coverage, duplication, complexity và issue trong đúng phạm vi đo.
- Kết hợp số liệu với test report, architecture test, review và bối cảnh sản phẩm.
- Phân biệt tín hiệu cảnh báo, bằng chứng xác minh và quyết định quality gate.
- Xây dựng cách báo cáo giúp nhóm cải tiến chất lượng mã mới mà không chạy theo một con số duy nhất.

## 2. Điểm tổng hợp là gì?

Điểm tổng hợp (composite score hoặc quality score) là một giá trị được tính từ nhiều chỉ số thành phần. Mỗi chỉ số có thể được chuẩn hóa về cùng một thang điểm, sau đó kết hợp bằng trọng số hoặc một quy tắc tổng hợp khác.

Một công thức minh họa:

\[
S = w_1M_1 + w_2M_2 + \cdots + w_nM_n
\]

Trong đó:

- \(S\) là điểm tổng hợp.
- \(M_i\) là chỉ số thành phần sau khi được chuẩn hóa.
- \(w_i\) là trọng số của chỉ số tương ứng, thường được chọn sao cho tổng trọng số bằng 1.

Ví dụ, một nhóm có thể xây dựng chỉ số nội bộ từ coverage, duplication và complexity:

\[
S = 0.4C + 0.3(100-D) + 0.3K
\]

Trong ví dụ này, \(C\) là coverage theo thang 0–100, \(D\) là duplication đã biểu diễn theo thang phần trăm 0–100 và \(K\) là điểm complexity đã được chuẩn hóa, trong đó điểm cao hơn biểu thị complexity thuận lợi hơn. Đây chỉ là công thức giả định để minh họa cách tổng hợp; nó không phải chuẩn chung và không nên được dùng làm quality gate mặc định.

Điểm số chỉ có ý nghĩa khi người đọc biết:

- Những chỉ số nào được đưa vào và chỉ số nào bị bỏ qua.
- Cách chuẩn hóa từng chỉ số và chiều tốt/xấu của chúng.
- Trọng số, ngưỡng và quy tắc xử lý giá trị thiếu.
- Phạm vi dữ liệu: toàn bộ codebase hay mã mới, module nào, branch nào và thời điểm nào.
- Phiên bản công cụ, quality profile và công thức được sử dụng.

Nếu thiếu thông tin này, điểm số khó giải thích và không thể so sánh đáng tin cậy giữa dự án hoặc giữa các giai đoạn.

## 3. Vì sao một điểm số không thể mô tả đầy đủ chất lượng?

### Chất lượng có nhiều chiều cạnh

Coverage, duplication và complexity đo các đặc điểm khác nhau. Coverage cho biết mã được thực thi trong test ở mức nào theo phương pháp đo. Duplication cho biết công cụ nhận diện bao nhiêu mã trùng lặp. Complexity phản ánh độ phức tạp của luồng điều khiển hoặc cấu trúc theo một thước đo cụ thể. Không chỉ số nào tự chứng minh tính đúng đắn, bảo mật, khả năng phục hồi, hiệu năng hay mức độ phù hợp với nghiệp vụ.

Một dự án có thể có coverage 95% nhưng test thiếu assertion quan trọng. Một module có duplication thấp nhưng chứa một hàm xử lý thanh toán quá phức tạp. Một codebase có complexity trung bình tốt nhưng vẫn tồn tại một lỗ hổng nghiêm trọng. Điểm tổng hợp có thể làm các khác biệt này biến mất.

### Điểm cao có thể che một vấn đề nghiêm trọng

Trong phép cộng có trọng số, một chỉ số rất tốt có thể bù cho một chỉ số rất xấu. Điều đó hợp lý khi các chỉ số có thể đánh đổi, nhưng không phù hợp với những điều kiện bắt buộc như lỗ hổng nghiêm trọng, lỗi dữ liệu hoặc vi phạm ranh giới bảo mật.

Ví dụ, một dự án có coverage tốt và duplication thấp có thể đạt điểm tổng hợp cao dù còn một issue bảo mật critical. Nếu công thức không đưa issue đó vào hoặc chỉ gán trọng số nhỏ, màu xanh của dashboard tạo cảm giác an toàn sai lệch. Một rủi ro không thể chấp nhận cần có điều kiện chặn riêng, không nên để điểm trung bình bù trừ nó.

### Các chỉ số không cùng bản chất

Một số chỉ số là tỷ lệ, một số là số đếm, một số là phân loại theo mức độ, một số là kết quả pass/fail. Việc đưa tất cả về thang 0–100 không làm chúng trở nên tương đương. Chuẩn hóa có thể thuận tiện về mặt tính toán nhưng không xóa đi khác biệt về ý nghĩa và độ tin cậy.

### Công thức chứa giả định của người thiết kế

Trọng số phản ánh điều mà nhóm thiết kế cho là quan trọng. Ngưỡng chuẩn hóa phản ánh mức nào được coi là tốt. Quy tắc loại trừ phản ánh phần nào được đưa vào phép đo. Những quyết định này có thể hợp lý trong một dự án nhưng sai với dự án khác. Điểm tổng hợp vì thế là một mô hình quản trị, không phải sự thật khách quan độc lập với bối cảnh.

### Điểm số có thể thay đổi vì cách đo

Điểm có thể tăng hoặc giảm khi nhóm đổi scanner, quality profile, baseline, cách tính coverage, quy tắc loại trừ hoặc trọng số. Sự thay đổi đó chưa chắc phản ánh mã nguồn tốt lên hay xấu đi. Muốn đánh giá xu hướng, phải kiểm tra xem cách đo có giữ ổn định hay không.

## 4. Rủi ro khi tổng hợp các chỉ số

| Rủi ro | Cách xảy ra | Hệ quả |
|---|---|---|
| **Hiệu ứng bù trừ** | Chỉ số tốt bù cho chỉ số xấu trong công thức cộng. | Một vấn đề nghiêm trọng bị che bởi điểm cao ở chiều khác. |
| **Trọng số tùy ý** | Trọng số được chọn theo cảm tính hoặc để đạt mục tiêu mong muốn. | Điểm số phản ánh ưu tiên của người lập công thức hơn là rủi ro thực tế. |
| **Chuẩn hóa sai** | Tỷ lệ, số đếm và thang đo khác nhau được chuyển đổi mà không xét phân phối hoặc mẫu số. | So sánh gây hiểu lầm; thay đổi nhỏ có thể làm điểm nhảy lớn. |
| **Dữ liệu thiếu** | Một chỉ số không được thu thập nhưng bị xem như 0, 100 hoặc bị bỏ qua mà không thông báo. | Điểm tổng hợp không còn so sánh được giữa các dự án. |
| **Phạm vi không đồng nhất** | Điểm của toàn bộ codebase được so với điểm của mã mới hoặc module khác. | Kết luận sai về xu hướng và hiệu quả của PR. |
| **Đếm trùng** | Hai chỉ số cùng phản ánh một vấn đề nhưng đều có trọng số lớn. | Một khía cạnh bị tính quá mức. |
| **Tối ưu để đạt điểm** | Nhóm sửa số đo thay vì cải thiện hành vi hoặc thiết kế. | Metric gaming, test yếu hoặc ngoại lệ được tạo để làm đẹp dashboard. |
| **Mất thông tin phân bố** | Điểm trung bình che khuất một module hoặc nhóm file có rủi ro cao. | Vùng nguy hiểm không được ưu tiên xử lý. |

### Hiệu ứng bù trừ: ví dụ số học

Giả sử một công thức nội bộ cho điểm 0–100 từ ba thành phần: coverage, duplication score và complexity score. Hai dự án có thể có kết quả sau:

| Chỉ số | Dự án A | Dự án B |
|---|---:|---:|
| Coverage | 95 | 70 |
| Điểm duplication | 90 | 98 |
| Điểm complexity | 85 | 100 |
| Điểm tổng hợp với trọng số 40% / 30% / 30% | 90.5 | 87.4 |

Dự án B vẫn đạt điểm khá dù coverage thấp hơn đáng kể. Nếu coverage thấp nằm ở luồng thanh toán hoặc xử lý quyền truy cập, rủi ro có thể cao hơn nhiều so với những gì điểm 87.4 thể hiện. Người đọc cần mở từng chỉ số, xem module và kiểm tra các trường hợp chưa được test.

### Dữ liệu thiếu không phải dữ liệu tốt

Nếu dự án chưa thu thập coverage, không được tự hiểu là coverage bằng 100 vì “không có lỗi đo”. Cũng không nên mặc định bằng 0 nếu chưa có test report. Hãy biểu diễn rõ trạng thái như `N/A`, `not collected` hoặc `measurement failed`, giữ nguyên lý do và quy định cách xử lý trong báo cáo. Điểm tổng hợp cần đánh dấu không đầy đủ nếu thiếu một thành phần quan trọng.

## 5. Đọc từng chỉ số trước khi nhìn điểm tổng hợp

### Coverage

Coverage cho biết phần mã được thực thi trong các lần chạy test, tùy công cụ đo line, statement, branch hoặc condition coverage. Khi đọc chỉ số, cần biết mẫu số, loại coverage và phạm vi được tính.

Những câu hỏi nên đặt ra:

- Đây là line coverage, branch coverage hay một loại khác?
- Chỉ số tính trên toàn bộ codebase hay mã mới?
- Test report có đầy đủ và thuộc đúng commit không?
- Những nhánh quan trọng, trường hợp biên và đường lỗi đã được kiểm tra chưa?
- Test có assertion để xác nhận kết quả đúng hay chỉ chạy qua dòng mã?
- Các file generated, test utility hoặc mã khó kiểm thử có được tính hoặc loại trừ không?

Coverage cao là tín hiệu về độ rộng thực thi, không phải bằng chứng độc lập về chất lượng test. Coverage thấp cũng cần được xem theo rủi ro: một nhánh xử lý tiền, quyền truy cập hoặc dữ liệu nhạy cảm có thể quan trọng hơn nhiều dòng mã adapter đơn giản.

### Duplication

Duplication thường được công cụ xác định dựa trên đoạn mã lặp và ngưỡng cấu hình. Cần xem thuật toán nhận diện, loại file được tính và cách tính tỷ lệ. Hai đoạn mã giống nhau về cú pháp chưa chắc cùng trách nhiệm nghiệp vụ.

Hãy xem:

- Đoạn lặp có cùng logic và thay đổi cùng nhau không?
- Việc sửa một bản có dễ làm sót bản còn lại không?
- Tách abstraction có giúp rõ trách nhiệm hay tạo ra một lớp dùng chung khó hiểu?
- Duplication nằm ở mã mới hay đã tồn tại từ trước?
- Công cụ có tính mã sinh tự động hoặc file test vào tỷ lệ không?

Mục tiêu là giảm sự lặp gây chi phí bảo trì hoặc rủi ro sửa lỗi. Không nên refactor mọi đoạn giống nhau chỉ để giảm một con số.

### Complexity

Complexity có nhiều cách đo, ví dụ cyclomatic complexity, cognitive complexity hoặc các thước đo kích thước. Chúng không thể thay thế lẫn nhau. Một hàm có ít dòng vẫn có thể khó hiểu nếu có nhiều nhánh lồng nhau; một hàm dài có thể tuần tự và dễ đọc hơn.

Khi đọc complexity, hãy xác định loại metric, đơn vị đo, ngưỡng cảnh báo và vị trí phân bố. Xem các hàm/module có giá trị cao nhất, thay đổi gần đây và số đường đi cần kiểm thử. Đánh giá thiết kế, trách nhiệm và khả năng đọc cùng với con số. Đừng tách hàm một cách máy móc chỉ để giảm điểm nếu kết quả làm luồng xử lý khó theo dõi hơn.

### Issues và cảnh báo

Phân tích tĩnh có thể phân loại phát hiện thành bug, vulnerability, code smell hoặc nhóm tương đương của công cụ. Số lượng issue không cho biết đầy đủ mức rủi ro. Cần xem loại, severity, vị trí, khả năng xảy ra, tác động, độ tin cậy và trạng thái xác minh.

Đặc biệt phân biệt:

- **Severity:** mức độ nghiêm trọng mà quy tắc hoặc công cụ gán cho phát hiện.
- **Priority:** thứ tự xử lý do nhóm quyết định dựa trên ảnh hưởng sản phẩm, khả năng xảy ra, phạm vi tác động và thời hạn.
- **Quality gate:** điều kiện tự động để quyết định một phân tích có đạt chính sách hay không.

Một issue critical có thể cần chặn merge dù điểm tổng hợp rất cao. Ngược lại, nhiều code smell nhỏ có thể được đưa vào backlog nếu không làm tăng rủi ro đáng kể trong thay đổi hiện tại.

## 6. Phân tích theo phạm vi và bối cảnh

Một số liệu chỉ có thể được diễn giải đúng khi biết nó đo trên phạm vi nào.

| Phạm vi | Câu hỏi cần trả lời | Cách sử dụng |
|---|---|---|
| **Toàn bộ codebase** | Hệ thống hiện có những điểm mạnh, điểm yếu và nợ kỹ thuật nào? | Lập kế hoạch cải tiến, ưu tiên module và theo dõi xu hướng. |
| **Mã mới trong PR** | Thay đổi này có đưa thêm rủi ro hoặc làm giảm chất lượng không? | Review, quality gate và phản hồi trước merge. |
| **Một module** | Module nào có complexity, duplication hoặc issue tập trung? | Xác định owner và phạm vi refactor. |
| **Một luồng nghiệp vụ quan trọng** | Các đường xử lý rủi ro cao có test và kiểm soát phù hợp không? | Đánh giá rủi ro theo tác động sản phẩm. |

Ví dụ, coverage toàn repository có thể là 62% do nhiều mã cũ chưa có test, trong khi coverage của mã mới trong PR đạt 90%. Hai số liệu không mâu thuẫn: chúng mô tả hai phạm vi khác nhau. Ngược lại, coverage mã mới 90% không chứng minh phần cũ đã an toàn hoặc toàn bộ luồng nghiệp vụ được kiểm thử đầy đủ.

### Chú ý đến mẫu số và quy mô

Tỷ lệ 80% trên một module nhỏ có thể đại diện cho rất ít dòng mã; tỷ lệ 80% trên một module lớn có thể che một khu vực quan trọng chưa được test. Khi so sánh, hãy xem cả số lượng tuyệt đối, mẫu số, quy mô và mức độ quan trọng của thành phần.

### Chú ý đến phân bố

Điểm trung bình có thể tốt trong khi một module quan trọng có kết quả rất xấu. Hãy xem phân bố theo module, package, loại issue và mức độ rủi ro. Những giá trị cực đoan thường hữu ích hơn điểm trung bình khi cần quyết định nơi điều tra trước.

## 7. Kết hợp metric với bằng chứng khác

Chất lượng mã nên được đánh giá qua nhiều loại bằng chứng độc lập hoặc bổ sung nhau:

| Nguồn bằng chứng | Điều nó giúp xác minh | Giới hạn |
|---|---|---|
| **Static analysis report** | Quy tắc mã, bug tiềm ẩn, vulnerability và code smell theo profile. | Có thể có false positive; không hiểu đầy đủ nghiệp vụ. |
| **Unit/integration/contract test** | Hành vi và giao tiếp của thành phần trong các tình huống được kiểm tra. | Chỉ bao phủ trường hợp đã thiết kế; test pass không chứng minh mọi trường hợp đúng. |
| **Architecture test** | Hướng phụ thuộc, module boundary, layer và contract cấu trúc. | Không chứng minh toàn bộ hành vi runtime hoặc chất lượng nghiệp vụ. |
| **Code review** | Tính rõ ràng, thiết kế, ngữ cảnh nghiệp vụ và khả năng bảo trì. | Phụ thuộc năng lực reviewer và phạm vi review. |
| **Runtime/production evidence** | Lỗi thực tế, latency, error rate, sự cố và hành vi trong môi trường chạy. | Chỉ phản ánh workload, môi trường và thời gian quan sát cụ thể. |
| **Change history** | Tần suất sửa đổi, hotspot, bug fix và khu vực thường xuyên phát sinh lỗi. | Tần suất thay đổi không tự chứng minh chất lượng kém. |
| **Issue triage** | Mức rủi ro, trạng thái xác minh và quyết định xử lý. | Chất lượng phụ thuộc quy trình phân loại và cập nhật. |

Một điểm tổng hợp có thể là chỉ báo cấp cao để định hướng sự chú ý. Khi cần quyết định, hãy đi từ chỉ báo đến bằng chứng gốc: mở báo cáo, xác định commit, kiểm tra rule, xem test và đối chiếu ngữ cảnh sản phẩm.

```mermaid
flowchart TD
    A[Điểm tổng hợp / Dashboard] --> B[Xác định chỉ số thành phần bất thường]
    B --> C[Kiểm tra phạm vi, mẫu số và cách đo]
    C --> D[Đọc báo cáo tĩnh, test và architecture test]
    D --> E[Đối chiếu review, issue và bối cảnh sản phẩm]
    E --> F[Đánh giá rủi ro và nguyên nhân]
    F --> G[Quyết định sửa, theo dõi hoặc ngoại lệ có căn cứ]
    G --> H[Chạy lại và lưu bằng chứng]
```

## 8. Điểm tổng hợp, quality gate và dashboard có vai trò khác nhau

### Điểm tổng hợp

Điểm tổng hợp tóm tắt nhiều chỉ số thành một giá trị để hỗ trợ quan sát hoặc phân tích xu hướng. Nó có thể hữu ích cho dashboard điều hành, nhưng phải công khai công thức và luôn cho phép truy cập các thành phần bên dưới.

### Quality gate

Quality gate là tập hợp điều kiện đạt/không đạt được định nghĩa rõ. Gate có thể kiểm tra trực tiếp điều kiện không thể đánh đổi, chẳng hạn không có vulnerability critical mới, coverage mã mới đạt ngưỡng, duplication mới không vượt giới hạn hoặc architecture test bắt buộc phải pass.

Không nên dùng một điểm trung bình duy nhất để thay thế mọi điều kiện gate. Điều kiện chặn cần gắn với rủi ro cụ thể. Nếu gate dùng composite score, phải kiểm tra xem một chỉ số tốt có thể bù cho vi phạm nghiêm trọng khác hay không và có các điều kiện chặn riêng cho rủi ro không thể chấp nhận không.

### Dashboard

Dashboard nên cho thấy:

- Điểm tổng hợp và công thức/phiên bản tính điểm.
- Chỉ số thành phần, xu hướng và phạm vi đo.
- Các issue nghiêm trọng, trạng thái và owner.
- Kết quả test, architecture test và quality gate.
- Module hoặc khu vực có giá trị bất thường.
- Mức độ đầy đủ và thời điểm cập nhật dữ liệu.

Màu sắc và nhãn như “Good”, “Excellent” hoặc “Healthy” cần gắn với định nghĩa rõ. Không nên hiển thị màu xanh nếu một chỉ số bắt buộc chưa được thu thập hoặc kết quả phân tích đã cũ.

## 9. Thiết kế báo cáo chất lượng có trách nhiệm

Nếu tổ chức vẫn cần một điểm tổng hợp, hãy xem nó như một chỉ báo có giới hạn và thiết kế báo cáo để người đọc có thể kiểm tra các giả định.

1. **Công bố công thức.** Nêu metric thành phần, chiều tốt/xấu, trọng số, ngưỡng và phương pháp chuẩn hóa.
2. **Tách điều kiện bắt buộc.** Các rủi ro không thể bù trừ cần có gate riêng.
3. **Hiển thị dữ liệu thiếu.** Phân biệt `N/A`, lỗi thu thập và giá trị bằng 0.
4. **Gắn phạm vi và thời điểm.** Hiển thị branch, commit, module, baseline, ngày phân tích và phiên bản công cụ.
5. **Cho phép đi sâu.** Từ điểm tổng hợp có thể mở metric, issue, test report và bằng chứng liên quan.
6. **Giữ lịch sử công thức.** Khi đổi trọng số, rule hoặc cách tính, ghi nhận phiên bản và không so sánh trực tiếp các điểm không cùng phương pháp.
7. **Xem lại tác dụng phụ.** Kiểm tra xem nhóm có bắt đầu tối ưu metric bằng cách làm test yếu, loại trừ file quá rộng hoặc tạo ngoại lệ hay không.
8. **Gắn với hành động.** Mỗi xu hướng bất thường cần có người xem xét và cách xác minh nguyên nhân.

### Không biến metric thành mục tiêu duy nhất

Khi một chỉ số trở thành mục tiêu duy nhất, nhóm có thể tìm cách cải thiện con số mà không cải thiện chất lượng thật. Ví dụ:

- Tăng coverage bằng test chỉ gọi code mà không kiểm tra kết quả.
- Giảm duplication bằng cách tạo abstraction dùng chung khó hiểu.
- Giảm complexity bằng cách chia nhỏ quá mức, làm luồng điều khiển phân tán.
- Giảm số issue bằng cách tắt rule hoặc loại trừ thư mục rộng.
- Tăng điểm tổng hợp bằng cách thay đổi trọng số sau khi kết quả thấp.

Để hạn chế hành vi này, hãy kết hợp metric với review, test chất lượng, rủi ro và kết quả thực tế. Mục tiêu là cải thiện khả năng thay đổi và độ tin cậy của phần mềm, không phải tối ưu một biểu đồ.

## 10. Ví dụ: hai PR có cùng điểm nhưng rủi ro khác nhau

Giả sử dashboard của một nhóm dùng điểm tổng hợp từ coverage, duplication và complexity. Hai PR cùng đạt 88 điểm.

**PR A** thay đổi một màn hình hiển thị. Coverage mã mới đạt 92%, duplication thấp và complexity vừa phải. Không có issue nghiêm trọng mới. Test kiểm tra các trường hợp dữ liệu rỗng, định dạng và lỗi API.

**PR B** thay đổi luồng phân quyền. Coverage mã mới đạt 65%, duplication rất thấp và complexity score cao vì phần lớn logic đơn giản. Công cụ phân tích phát hiện một issue security mức cao; architecture test cũng cho thấy module nghiệp vụ import trực tiếp adapter xác thực.

Hai PR có thể có cùng điểm nếu công thức cho phép duplication và complexity bù cho coverage thấp, đồng thời không tính issue và architecture test. Tuy nhiên, PR B có rủi ro lớn hơn vì thay đổi nằm ở luồng phân quyền, coverage thấp ở một khu vực quan trọng và có vi phạm kiến trúc. Quyết định cần dựa trên các bằng chứng cụ thể: issue security, test report, đường phụ thuộc và đánh giá reviewer.

Nhóm nên yêu cầu PR B xử lý issue, bổ sung test cho các nhánh cho phép/từ chối truy cập và sửa hướng phụ thuộc trước khi merge theo chính sách. Điểm 88 chỉ giúp phát hiện rằng cần mở báo cáo chi tiết; nó không đủ để phê duyệt PR.

## 11. Quy trình điều tra khi điểm thay đổi bất thường

Khi điểm tổng hợp tăng hoặc giảm mạnh, hãy làm theo trình tự:

1. **Xác nhận nguồn dữ liệu.** Điểm thuộc commit, branch, module và thời điểm nào? Báo cáo có mới và đầy đủ không?
2. **Kiểm tra thay đổi phương pháp.** Có đổi scanner, profile, rule, baseline, công thức, trọng số hoặc phạm vi loại trừ không?
3. **Tách chỉ số thành phần.** Xác định metric nào tạo ra biến động lớn nhất.
4. **Xem phân bố.** Module, file hoặc nhóm issue nào đóng góp vào thay đổi? Có outlier hoặc mẫu số nhỏ không?
5. **Mở bằng chứng gốc.** Đọc issue, test report, architecture test, diff và review.
6. **Đánh giá bối cảnh.** Thay đổi có ảnh hưởng tới luồng nghiệp vụ hoặc vùng rủi ro cao không?
7. **Ghi quyết định và hành động.** Sửa mã, bổ sung test, điều chỉnh rule có căn cứ hoặc tạo backlog với owner.
8. **Chạy lại và so sánh.** Xác minh thay đổi cải thiện vấn đề thật và không tạo tác động phụ.

Nếu điểm thay đổi chỉ vì công thức hoặc cấu hình, hãy ghi rõ đây là thay đổi phương pháp đo. Không báo cáo nó như một cải thiện hoặc suy giảm của mã nguồn.

## 12. Checklist trước khi sử dụng điểm tổng hợp

### Hiểu cách tính

- [ ] Biết metric thành phần, trọng số và cách chuẩn hóa.
- [ ] Biết cách xử lý dữ liệu thiếu và lỗi thu thập.
- [ ] Biết phiên bản công thức, công cụ và quality profile.
- [ ] Xác định rõ các chỉ số có thể bù trừ và các điều kiện bắt buộc không được bù trừ.

### Đọc đúng phạm vi

- [ ] Phân biệt số liệu toàn codebase với mã mới trong PR.
- [ ] Kiểm tra branch, commit, module, baseline và thời điểm phân tích.
- [ ] Xem mẫu số, số lượng tuyệt đối và phân bố theo module.
- [ ] Không so sánh các điểm được tạo bởi phương pháp đo khác nhau mà không ghi chú.

### Xác minh bằng chứng

- [ ] Đọc riêng coverage, duplication, complexity và issue.
- [ ] Kiểm tra test assertion và các trường hợp rủi ro cao.
- [ ] Xem architecture test, dependency graph hoặc contract report khi phù hợp.
- [ ] Đối chiếu review, runtime evidence và bối cảnh sản phẩm.
- [ ] Có owner và hành động rõ ràng cho vấn đề được phát hiện.

### Quản trị và cải tiến

- [ ] Quality gate có điều kiện rõ ràng cho rủi ro không thể chấp nhận.
- [ ] Điểm tổng hợp không che khuất issue nghiêm trọng.
- [ ] Công thức và thay đổi trọng số được ghi lại, có người phê duyệt.
- [ ] Không tạo động cơ tối ưu metric bằng cách làm yếu test hoặc loại trừ quá rộng.
- [ ] Xu hướng được dùng để đặt câu hỏi và điều tra, không thay thế bằng chứng gốc.

Điểm tổng hợp có thể giúp quan sát nhanh, nhưng chất lượng phần mềm phải được đánh giá bằng nhiều nguồn bằng chứng và trong đúng bối cảnh. Hãy dùng điểm số để biết nơi cần xem xét, dùng metric thành phần để xác định tín hiệu, rồi xác minh bằng test, phân tích tĩnh, kiểm thử kiến trúc, review và dữ liệu vận hành trước khi quyết định.
