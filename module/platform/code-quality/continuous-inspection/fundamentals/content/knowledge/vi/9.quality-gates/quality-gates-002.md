# Cấu trúc điều kiện gồm chỉ số, toán tử, ngưỡng và phạm vi

Quality Gate là tập hợp điều kiện dùng để đánh giá kết quả phân tích chất lượng có đáp ứng chính sách của nhóm hay không. Một điều kiện có ý nghĩa khi người đọc hiểu được bốn thành phần: **chỉ số nào được đo, toán tử so sánh nào được dùng, ngưỡng là bao nhiêu và phép đo áp dụng cho phạm vi nào**.

Ví dụ, điều kiện “coverage của mã mới phải đạt ít nhất 80%” chứa đủ bốn thành phần:

- **Chỉ số:** coverage.
- **Toán tử:** nhỏ hơn là điều kiện thất bại.
- **Ngưỡng:** 80%.
- **Phạm vi:** mã mới trong pull request hoặc nhánh đang được phân tích.

Nếu bỏ qua phạm vi, con số 80% có thể bị hiểu nhầm là coverage của toàn dự án. Nếu không làm rõ toán tử, người cấu hình có thể nhầm “nhỏ hơn 80%” với “nhỏ hơn hoặc bằng 80%”. Những chi tiết này quyết định gate có phản ánh đúng chính sách chất lượng hay không.

## 1. Quality Gate và điều kiện đánh giá

Quality Gate thường gồm nhiều điều kiện. Mỗi điều kiện kiểm tra một khía cạnh của kết quả phân tích, chẳng hạn coverage, duplication, số lượng bug mới hoặc mức độ nghiêm trọng của phát hiện bảo mật.

Một mô hình khái niệm cho mỗi điều kiện là:

**Condition = (Metric, Operator, Threshold, Scope)**

Trong đó:

- **Metric (chỉ số):** đại lượng hoặc thuộc tính cần đánh giá.
- **Operator (toán tử):** quy tắc so sánh giá trị thực tế với ngưỡng.
- **Threshold (ngưỡng):** giá trị hoặc mức chuẩn được nhóm chọn.
- **Scope (phạm vi):** tập mã, nhánh hoặc khoảng thời gian mà chỉ số được tính.

Ví dụ một Quality Gate có thể gồm ba điều kiện:

| Chỉ số | Điều kiện thất bại minh họa | Phạm vi |
|---|---|---|
| Coverage | Nhỏ hơn 80% | Mã mới |
| Duplication | Lớn hơn 3% | Mã mới |
| Vulnerability mức Critical | Lớn hơn 0 phát hiện | Mã mới |

Các ngưỡng 80% và 3% chỉ là ví dụ để minh họa cấu trúc. Nhóm cần xác định giá trị phù hợp với ngôn ngữ, loại dự án, rủi ro và năng lực kiểm thử.

Trong mô hình phổ biến, gate đạt khi tất cả điều kiện bắt buộc đều đạt. Chỉ cần một điều kiện thất bại, trạng thái gate tổng thể có thể chuyển sang Failed. Cách xử lý trạng thái không có dữ liệu, ngoại lệ hoặc điều kiện cảnh báo phụ thuộc vào công cụ và chính sách đã cấu hình.

## 2. Chỉ số (Metric): đo điều gì?

Metric là đại lượng được công cụ tính toán hoặc tổng hợp từ mã nguồn, báo cáo kiểm thử và kết quả phân tích. Chọn đúng metric là bước đầu tiên để xây dựng gate hữu ích.

Một số nhóm metric thường gặp:

| Nhóm metric | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Kiểm thử | Coverage, branch coverage | Mã mới có được kiểm thử ở mức phù hợp không? |
| Trùng lặp | Duplicated lines, duplication percentage | Có quá nhiều mã bị lặp trong phạm vi đo không? |
| Phát hiện chất lượng | Bug count, code smell count | Có phát hiện mới thuộc loại cần kiểm soát không? |
| Bảo mật | Vulnerability count theo mức độ | Có lỗ hổng mới vượt mức rủi ro cho phép không? |
| Khả năng bảo trì | Maintainability rating, technical debt ratio | Mức bảo trì có nằm trong giới hạn nhóm chấp nhận không? |
| Độ phức tạp | Cyclomatic complexity, cognitive complexity | Cấu trúc mã có vượt ngưỡng cần review không? |

### Xác định đúng ý nghĩa metric

Tên metric có thể giống nhau nhưng cách tính khác nhau giữa các công cụ. Trước khi dùng trong gate, cần kiểm tra:

- Metric đo dòng lệnh, câu lệnh, nhánh hay đơn vị khác?
- Tỷ lệ được tính trên tổng số nào?
- Phát hiện được đếm theo issue, file, dòng hay rule occurrence?
- Metric được tính từ mã nguồn, test report hay kết quả phân tích?
- Có loại trừ file sinh tự động, mã vendor hoặc thư mục đặc biệt không?

Ví dụ, coverage dòng lệnh và coverage nhánh không thể thay thế trực tiếp cho nhau. Coverage 80% theo dòng lệnh không có nghĩa 80% nhánh logic đã được kiểm tra. Tương tự, duplicated lines và duplication percentage là hai dạng metric khác nhau; một giá trị đếm tuyệt đối không thể so sánh với một tỷ lệ phần trăm.

### Metric số và metric phân loại

Metric có thể là số liên tục, số đếm hoặc giá trị phân loại:

- **Số liên tục:** coverage 82,5%, duplication 2,4%, technical debt ratio.
- **Số đếm:** số bug mới, số vulnerability Critical, số code smell.
- **Giá trị phân loại:** rating A, B, C hoặc trạng thái tương đương do công cụ định nghĩa.

Toán tử và ngưỡng phải phù hợp với kiểu metric. Không nên so sánh một rating phân loại như thể đó là tỷ lệ phần trăm. Cần đọc thứ tự xếp hạng mà công cụ quy định, ví dụ A tốt hơn B hay ngược lại trong hệ thống cụ thể.

## 3. Toán tử (Operator): xác định điều kiện đạt hay thất bại

Toán tử quy định cách so sánh giá trị metric với ngưỡng. Các toán tử thường gặp:

| Toán tử | Ý nghĩa | Ví dụ điều kiện thất bại |
|---|---|---|
| Nhỏ hơn | Giá trị thấp hơn ngưỡng | Coverage nhỏ hơn 80% |
| Nhỏ hơn hoặc bằng | Giá trị không vượt ngưỡng theo chiều thấp | Coverage nhỏ hơn hoặc bằng 80% |
| Lớn hơn | Giá trị cao hơn ngưỡng | Duplication lớn hơn 3% |
| Lớn hơn hoặc bằng | Giá trị đạt hoặc vượt ngưỡng theo chiều cao | Số bug mới lớn hơn hoặc bằng 1 |
| Bằng | Giá trị trùng khớp | Số lỗi cấu hình bằng 0 hoặc một trạng thái cụ thể |
| Khác | Giá trị không trùng khớp | Trạng thái khác giá trị mong đợi |
| So sánh thứ hạng | Tốt hơn, xấu hơn hoặc bằng một mức | Rating maintainability xấu hơn mức B |

Một số giao diện công cụ hiển thị điều kiện theo cách “metric is less than threshold”. Khi đó, điều kiện hiển thị thường mô tả tình huống làm gate thất bại. Cần đọc tài liệu hoặc phần trợ giúp của công cụ để biết toán tử đang biểu thị điều kiện đạt hay điều kiện vi phạm.

### Chọn đúng chiều so sánh

Không phải metric nào cũng có cùng chiều tốt/xấu:

- Coverage thường tốt hơn khi tăng, vì vậy gate có thể thất bại khi coverage thấp hơn ngưỡng.
- Duplication thường cần được giữ thấp, vì vậy gate có thể thất bại khi tỷ lệ vượt ngưỡng.
- Số lượng bug hoặc vulnerability mới thường cần bằng 0 ở mức bị chặn, nên gate thất bại khi số lượng lớn hơn 0.
- Rating có thể dùng thứ hạng chữ hoặc số; cần hiểu thứ tự trước khi cấu hình điều kiện.

Ví dụ:

| Metric | Ngưỡng mục tiêu | Điều kiện làm gate thất bại |
|---|---:|---|
| Coverage | Ít nhất 80% | Nhỏ hơn 80% |
| Duplication | Không quá 3% | Lớn hơn 3% |
| Critical vulnerabilities mới | Bằng 0 | Lớn hơn 0 |
| Bug mới ở mức bị chặn | Bằng 0 | Lớn hơn 0 |

### Chú ý dấu bằng tại ranh giới

Nếu chính sách yêu cầu “ít nhất 80%”, giá trị đúng bằng 80% phải đạt. Vì vậy, điều kiện thất bại phù hợp là nhỏ hơn 80%, không phải nhỏ hơn hoặc bằng 80%.

Nếu chính sách yêu cầu “không quá 3%”, giá trị đúng bằng 3% phải đạt. Điều kiện thất bại phù hợp là lớn hơn 3%, không phải lớn hơn hoặc bằng 3%.

Các trường hợp ở ranh giới cần được kiểm tra khi cấu hình gate, đặc biệt khi công cụ làm tròn giá trị hiển thị. Giá trị nội bộ có thể có nhiều chữ số thập phân dù giao diện chỉ hiển thị một hoặc hai chữ số.

## 4. Ngưỡng (Threshold): đặt mức chấp nhận

Threshold là giá trị chuẩn mà metric được so sánh. Một ngưỡng hữu ích phải gắn với mục tiêu chất lượng và có thể giải thích được.

Nhóm nên xem xét:

- **Rủi ro nghiệp vụ:** Thành phần xử lý thanh toán hoặc quyền truy cập có thể cần tiêu chí nghiêm ngặt hơn tiện ích nội bộ ít quan trọng.
- **Đặc điểm công nghệ:** Ngôn ngữ, framework và khả năng tạo báo cáo của công cụ ảnh hưởng cách đo.
- **Hiện trạng mã nguồn:** Hệ thống cũ có thể mang nhiều nợ kỹ thuật; cần đặt mục tiêu cho mã mới và kế hoạch riêng cho mã cũ.
- **Năng lực kiểm thử:** Ngưỡng coverage cần đi cùng khả năng xây dựng test có assertion hữu ích.
- **Chi phí phản hồi:** Gate quá nhiều điều kiện hoặc đặt ngưỡng thiếu thực tế có thể làm pipeline chậm và tạo ngoại lệ liên tục.
- **Bằng chứng lịch sử:** Dữ liệu từ các lần phân tích và sự cố giúp nhóm hiệu chỉnh ngưỡng.

Không nên chọn ngưỡng chỉ vì một con số phổ biến trên Internet. Một dự án có coverage 75% nhưng test bao phủ đúng các luồng rủi ro có thể đáng tin cậy hơn dự án có coverage 95% nhưng thiếu assertion quan trọng.

### Ngưỡng tuyệt đối và ngưỡng theo thay đổi

Có hai cách nhìn thường gặp:

- **Ngưỡng tuyệt đối:** Đánh giá toàn bộ giá trị metric của dự án hoặc nhánh. Ví dụ, coverage tổng thể phải đạt một mức nhất định.
- **Ngưỡng trên mã mới:** Đánh giá phần mã được thêm hoặc thay đổi trong khoảng thời gian/baseline đã xác định. Ví dụ, coverage của mã mới phải đạt ít nhất 80%.

Với dự án lâu năm, gate trên mã mới thường giúp ngăn chất lượng suy giảm thêm trong khi nhóm cải thiện nợ kỹ thuật cũ theo kế hoạch. Tuy nhiên, metric toàn dự án vẫn cần được theo dõi để hiểu hiện trạng và xu hướng.

### Hiệu chỉnh ngưỡng theo thời gian

Ngưỡng không nhất thiết cố định vĩnh viễn. Nhóm có thể:

1. Thu thập số liệu baseline và phân tích phân bố metric hiện tại.
2. Chọn ngưỡng ban đầu có thể đạt được và phù hợp với rủi ro.
3. Áp dụng trên mã mới trước để quan sát tác động.
4. Theo dõi số lần gate thất bại, loại phát hiện và thời gian xử lý.
5. Điều chỉnh khi có bằng chứng rằng ngưỡng quá lỏng, quá chặt hoặc metric chưa phản ánh đúng mục tiêu.

Mỗi thay đổi ngưỡng cần có lý do, người phê duyệt và thời điểm áp dụng để kết quả giữa các lần phân tích có thể giải thích được.

## 5. Phạm vi (Scope): chỉ số được tính trên phần nào?

Scope xác định tập mã hoặc đối tượng mà metric áp dụng. Đây là thành phần rất dễ bị bỏ sót khi cấu hình gate.

Các phạm vi thường gặp:

| Phạm vi | Nội dung | Trường hợp sử dụng |
|---|---|---|
| Overall code | Toàn bộ mã thuộc dự án hoặc nhánh được phân tích | Theo dõi sức khỏe tổng thể và nợ kỹ thuật |
| New code | Mã được thêm hoặc thay đổi so với baseline | Ngăn thay đổi mới làm suy giảm chất lượng |
| Pull request | Phần thay đổi trong một pull request hoặc merge request | Phản hồi trực tiếp cho người tạo thay đổi |
| Branch | Mã của một nhánh cụ thể | So sánh nhánh phát triển, release hoặc main |
| Project/module | Một dự án con hoặc module trong hệ thống lớn | Áp dụng tiêu chí theo mức rủi ro hoặc trách nhiệm thành phần |

Tên và khả năng hỗ trợ từng scope phụ thuộc công cụ. Một số nền tảng có thể đánh giá trực tiếp trên pull request; nền tảng khác dùng nhánh tham chiếu hoặc khoảng thời gian để xác định mã mới.

### Định nghĩa “mã mới” và baseline

Mã mới không phải lúc nào cũng đơn giản là các dòng được thêm trong diff. Công cụ có thể xác định new code dựa trên:

- So sánh với nhánh tham chiếu.
- Khoảng thời gian kể từ lần phát hành hoặc mốc baseline.
- Phạm vi thay đổi được nhận diện từ SCM.
- Cấu hình riêng của dự án hoặc nhánh.

Nếu baseline thay đổi, cùng một commit có thể được đánh giá trên phạm vi khác. Nhóm cần xác định cách chọn baseline, quyền thay đổi và thời điểm cập nhật. Khi so sánh xu hướng, phải bảo đảm các lần phân tích dùng cùng cách định nghĩa scope hoặc ghi lại thay đổi.

### Scope của metric phải khớp với mục tiêu

Ví dụ, nhóm muốn bảo đảm mã mới được kiểm thử đầy đủ. Nếu cấu hình coverage trên toàn bộ mã, một hệ thống có coverage lịch sử thấp có thể làm gate thất bại dù pull request đã có test tốt. Ngược lại, nếu mục tiêu là không để chất lượng tổng thể tụt xuống dưới một mức tối thiểu, chỉ đo mã mới sẽ không phản ánh toàn bộ hiện trạng.

Câu hỏi trước khi chọn scope là: **nhóm muốn kiểm soát rủi ro của thay đổi hiện tại hay sức khỏe của toàn bộ hệ thống?** Có thể theo dõi cả hai, nhưng nên tách điều kiện và mục đích rõ ràng.

## 6. Kết hợp bốn thành phần thành một điều kiện hoàn chỉnh

Mỗi điều kiện nên được mô tả đủ để người cấu hình, người review và người xử lý đều hiểu giống nhau.

Ví dụ:

| Thành phần | Ví dụ điều kiện coverage |
|---|---|
| Metric | New code coverage |
| Operator | Nhỏ hơn |
| Threshold | 80% |
| Scope | Mã mới của pull request so với nhánh tham chiếu |
| Ý nghĩa | Gate thất bại nếu coverage của mã mới thấp hơn 80% |

Ví dụ khác với duplication:

| Thành phần | Ví dụ điều kiện duplication |
|---|---|
| Metric | Duplicated lines percentage |
| Operator | Lớn hơn |
| Threshold | 3% |
| Scope | Mã mới |
| Ý nghĩa | Gate thất bại nếu tỷ lệ dòng mã trùng lặp trong mã mới vượt 3% |

Ví dụ với phát hiện bảo mật:

| Thành phần | Ví dụ điều kiện vulnerability |
|---|---|
| Metric | New Critical vulnerabilities |
| Operator | Lớn hơn |
| Threshold | 0 |
| Scope | Mã mới của nhánh đang được phân tích |
| Ý nghĩa | Gate thất bại nếu có ít nhất một vulnerability Critical mới |

Ba ví dụ này cho thấy chỉ số và ngưỡng chưa đủ; cần chỉ rõ toán tử và scope để tránh đánh giá sai.

### Mẫu mô tả điều kiện

Trước khi nhập vào công cụ, nhóm có thể ghi điều kiện theo mẫu ngôn ngữ tự nhiên:

> Với **[phạm vi]**, nếu **[chỉ số] [toán tử] [ngưỡng]**, Quality Gate sẽ **[đạt/thất bại theo chính sách]**.

Ví dụ:

> Với mã mới của pull request, nếu coverage nhỏ hơn 80%, Quality Gate thất bại.

Mẫu này giúp review chính sách trước khi cấu hình kỹ thuật. Khi công cụ có giao diện riêng, người cấu hình ánh xạ bốn thành phần sang các trường tương ứng.

## 7. Cách Quality Gate đánh giá nhiều điều kiện

Giả sử gate có ba điều kiện:

1. Coverage mã mới phải đạt ít nhất 80%.
2. Duplication mã mới không vượt quá 3%.
3. Không có vulnerability Critical mới.

Một kết quả phân tích giả định:

| Điều kiện | Giá trị thực tế | Điều kiện thất bại | Kết quả |
|---|---:|---|---|
| Coverage mã mới | 84% | Nhỏ hơn 80% | Đạt |
| Duplication mã mới | 2,1% | Lớn hơn 3% | Đạt |
| Vulnerability Critical mới | 1 | Lớn hơn 0 | Thất bại |

Dù hai điều kiện đầu đạt, gate tổng thể vẫn thất bại vì điều kiện bảo mật chưa đạt. Kết quả này giúp nhóm biết chính xác cần xử lý điều gì thay vì chỉ nhận trạng thái pipeline màu đỏ.

### Mô hình đánh giá khái niệm

Quy trình đánh giá có thể được mô tả như sau:

1. Với mỗi điều kiện, lấy giá trị metric trong đúng scope.
2. Kiểm tra giá trị có sẵn và phép đo đã hoàn tất hay chưa.
3. So sánh giá trị với operator và threshold.
4. Ghi trạng thái Passed hoặc Failed cho điều kiện.
5. Tổng hợp các điều kiện bắt buộc để xác định trạng thái Quality Gate.

Đây là mô hình giải thích logic, không phải cú pháp của một sản phẩm cụ thể. Công cụ có thể đánh giá bất đồng bộ, tính metric phía máy chủ hoặc có quy tắc riêng cho dữ liệu thiếu và điều kiện ngoại lệ.

## 8. Dữ liệu thiếu, không áp dụng và giá trị ở ranh giới

Một điều kiện có thể không được đánh giá vì thiếu báo cáo hoặc metric không áp dụng cho phạm vi hiện tại. Không nên tự động coi dữ liệu thiếu là 0.

Ví dụ:

- Không có báo cáo coverage có thể có nghĩa bước test chưa tạo dữ liệu, đường dẫn báo cáo sai hoặc scanner không đọc được file.
- Một pull request không có dòng mã có thể đo coverage theo cách riêng của công cụ hoặc trả về trạng thái không áp dụng.
- Một module không hỗ trợ một metric có thể không có giá trị tương ứng.
- Một phân tích chưa hoàn tất có thể chưa có kết quả Quality Gate cuối cùng.

Nhóm cần xác định chính sách cho các trường hợp này:

| Tình huống | Cách xử lý nên cân nhắc |
|---|---|
| Metric không có dữ liệu do cấu hình sai | Báo lỗi pipeline hoặc trạng thái cần điều tra; không coi là đạt mặc định |
| Metric không áp dụng cho phạm vi | Dùng trạng thái không áp dụng nếu công cụ hỗ trợ và chính sách cho phép |
| Phân tích đang xử lý | Chờ kết quả cuối cùng trước khi đưa ra quyết định |
| Báo cáo đầu vào thiếu | Kiểm tra test job, đường dẫn và định dạng báo cáo |
| Giá trị nằm đúng ngưỡng | Áp dụng chính xác toán tử đã chọn, tính cả quy tắc làm tròn của công cụ |

Không nên đặt điều kiện để “né” dữ liệu thiếu bằng cách tăng ngưỡng hoặc loại trừ rộng. Cần tìm nguyên nhân vì metric không có dữ liệu có thể là dấu hiệu pipeline chưa thực hiện đúng bước bắt buộc.

## 9. Những lỗi cấu hình Quality Gate thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chọn sai metric | Gate kiểm soát điều nhóm không thực sự quan tâm | Đọc định nghĩa metric và ví dụ đầu ra của công cụ |
| Chọn ngược toán tử | Điều kiện đạt bị đánh dấu thất bại hoặc ngược lại | Viết rõ điều kiện thất bại bằng ngôn ngữ tự nhiên và kiểm tra giá trị biên |
| Đặt ngưỡng thiếu cơ sở | Gate quá dễ hoặc quá khó đạt | Dựa trên baseline, rủi ro và dữ liệu lịch sử |
| Chọn sai scope | Đánh giá toàn dự án khi muốn kiểm soát mã mới hoặc ngược lại | Ghi rõ new code, overall, branch hoặc pull request |
| Không quản lý baseline | Kết quả thay đổi giữa các lần chạy dù mã không đổi | Quản lý nhánh tham chiếu và thời điểm baseline |
| Coi dữ liệu thiếu là 0 | Pipeline có thể báo đạt dù chưa có phép đo | Định nghĩa chính sách missing-data và kiểm tra báo cáo đầu vào |
| Thêm quá nhiều điều kiện | Khó hiểu, khó bảo trì và nhiều ngoại lệ | Chỉ giữ điều kiện gắn với mục tiêu và rủi ro rõ ràng |
| Không kiểm tra thay đổi cấu hình | Gate có thể thay đổi hành vi ngoài dự kiến | Review, lưu lịch sử và kiểm thử cấu hình trước khi áp dụng |

## 10. Thiết kế Quality Gate theo mục tiêu

Một gate tốt nên dễ hiểu, có thể kiểm chứng và tập trung vào các điều kiện quan trọng. Có thể bắt đầu bằng các bước:

1. **Xác định mục tiêu:** Ví dụ bảo vệ mã mới khỏi bug nghiêm trọng, lỗ hổng bảo mật và thiếu kiểm thử ở luồng quan trọng.
2. **Chọn metric:** Chọn chỉ số phản ánh trực tiếp mục tiêu và có dữ liệu đáng tin cậy.
3. **Chọn operator:** Xác định chiều tốt/xấu và hành vi tại ranh giới.
4. **Đặt threshold:** Dùng baseline, rủi ro và dữ liệu lịch sử để chọn mức hợp lý.
5. **Chọn scope:** Quy định đo trên mã mới, toàn dự án, nhánh hoặc pull request.
6. **Định nghĩa dữ liệu thiếu:** Nêu rõ khi nào fail, không áp dụng hoặc cần điều tra.
7. **Kiểm thử gate:** Chạy trên một số kết quả đại diện: thấp hơn ngưỡng, đúng ngưỡng, cao hơn ngưỡng và không có dữ liệu.
8. **Quản trị thay đổi:** Lưu lý do, người phê duyệt, ngày hiệu lực và tác động dự kiến.

### Ví dụ chính sách ban đầu

| Mục tiêu | Metric | Điều kiện thất bại | Scope |
|---|---|---|---|
| Không thêm lỗ hổng nghiêm trọng | Critical vulnerabilities | Lớn hơn 0 | Mã mới |
| Kiểm thử mã mới ở mức phù hợp | Coverage | Nhỏ hơn 80% | Mã mới |
| Hạn chế mã lặp mới | Duplication percentage | Lớn hơn 3% | Mã mới |
| Không thêm bug nghiêm trọng | New blocker/critical bugs | Lớn hơn 0 | Mã mới |

Đây chỉ là bộ ví dụ để bắt đầu thảo luận. Ngưỡng cần được điều chỉnh theo đặc thù dự án. Một dịch vụ xử lý dữ liệu nhạy cảm có thể cần điều kiện bảo mật nghiêm ngặt hơn; một dự án có đặc điểm sinh mã tự động cần xác định exclusion rõ ràng.

## 11. Checklist review một điều kiện Quality Gate

- [ ] Metric được chọn có định nghĩa rõ và phù hợp mục tiêu.
- [ ] Kiểu dữ liệu và đơn vị của metric đã được xác nhận.
- [ ] Operator phản ánh đúng chiều tốt/xấu.
- [ ] Hành vi tại giá trị bằng ngưỡng đã được kiểm tra.
- [ ] Threshold có căn cứ từ rủi ro, baseline hoặc dữ liệu lịch sử.
- [ ] Scope được ghi rõ: mã mới, toàn bộ mã, branch, pull request hay module.
- [ ] Baseline và nhánh tham chiếu được quản lý nhất quán.
- [ ] Dữ liệu thiếu và trạng thái không áp dụng có chính sách cụ thể.
- [ ] Gate có thông báo giải thích điều kiện thất bại.
- [ ] Thay đổi cấu hình được review và có lịch sử.
- [ ] Các trường hợp dưới ngưỡng, đúng ngưỡng, trên ngưỡng và thiếu dữ liệu đã được kiểm tra.

## Kết luận

Một điều kiện Quality Gate được cấu thành từ chỉ số, toán tử, ngưỡng và phạm vi. Chỉ số xác định điều cần đo; toán tử xác định cách so sánh; ngưỡng biểu thị mức chấp nhận; phạm vi cho biết phép đo áp dụng cho phần mã nào. Thiếu một thành phần có thể khiến gate đánh giá sai hoặc tạo ra kết quả khó giải thích.

Khi chọn metric đúng, xác định chiều toán tử, đặt ngưỡng có căn cứ và quản lý scope/baseline nhất quán, Quality Gate trở thành chính sách kiểm soát chất lượng có thể hiểu, kiểm chứng và duy trì. Nhóm có thể dùng gate để bảo vệ mã mới, ưu tiên rủi ro và đưa ra quyết định merge dựa trên bằng chứng.

