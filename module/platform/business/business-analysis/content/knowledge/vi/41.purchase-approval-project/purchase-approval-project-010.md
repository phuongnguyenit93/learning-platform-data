# Định nghĩa KPI thời gian chờ và tỷ lệ chuyển sai cấp duyệt

## 1. Đo đúng thay đổi mà dự án cần tạo ra

Dự án phê duyệt mua hàng đặt hai mục tiêu: giảm ít nhất **30% thời gian chờ trung bình** và **không chuyển sai cấp duyệt trong mẫu nghiệm thu**. Business Analyst (BA) phải biến hai câu này thành đặc tả đo có thể kiểm tra lại, không chỉ đặt tên cho hai biểu đồ.

Quy trình hiện tại chọn cấp duyệt thủ công rồi người duyệt mới kiểm tra chứng từ. Phiếu thiếu bị trả về và đi lại từ đầu. Quy trình mục tiêu kiểm tra chứng từ trước khi chọn cấp. Nếu chỉ đo từ lần gửi lại cuối cùng, phần thời gian mà thay đổi cần cải thiện sẽ biến mất khỏi báo cáo.

Bài này tập trung vào hai KPI:

1. **Thời gian chờ trung bình từ lần gửi đầu đến quyết định cuối cùng**, gồm cả thời gian bổ sung chứng từ.
2. **Tỷ lệ phiếu được chuyển sai cấp ở lần nhận đầu tiên sau khi đủ chứng từ**.

KPI thứ nhất phản ánh tốc độ xử lý đầu cuối. KPI thứ hai phản ánh độ đúng của việc phân cấp. Kết quả nhanh hơn nhưng chuyển nhầm cấp không đáp ứng mục tiêu dự án.

> “Thời gian chờ” trong bài là thời gian trôi qua từ gửi đến quyết định cuối, không phải riêng thời gian nằm trong hàng chờ của người duyệt. Nó cũng không phải thời gian nhân viên thao tác chủ động.

## 2. Cố định quy tắc trước khi định nghĩa phép đo

Cấp duyệt kỳ vọng phải được suy ra từ quy tắc đã chốt, không lấy cấp mà hệ thống đã chọn làm đáp án:

| Thứ tự | Điều kiện | Cách xử lý |
|---|---|---|
| 1 | Thiếu số tiền, số tiền không nguyên hoặc không dương | Dừng và yêu cầu sửa số tiền, kể cả khi đồng thời thiếu chứng từ |
| 2 | Số tiền hợp lệ nhưng thiếu chứng từ | Trả bổ sung; chưa chọn và chưa chuyển cấp duyệt |
| 3 | Số tiền hợp lệ, đủ chứng từ, dưới 20.000.000 đồng | Trưởng bộ phận duyệt |
| 4 | Số tiền hợp lệ, đủ chứng từ, từ 20.000.000 đồng | Giám đốc duyệt |

Người đề nghị không được tự duyệt. Nếu trùng vai trò, phải chuyển bộ phận mua hàng xử lý ủy quyền trước khi tiếp tục giao quyền thao tác. Đúng tên cấp chưa đủ để chứng minh đúng người có quyền duyệt.

Các điểm cần phân biệt:

- **Trả bổ sung** là trạng thái trung gian, không phải quyết định cuối cùng.
- **Gửi lại** vẫn thuộc cùng một phiếu và không làm đặt lại mốc gửi đầu.
- **Sửa cấp sau khi chuyển nhầm** không xóa lỗi chuyển sai cấp ở lần đầu.
- **Chọn cấp khi chưa đủ chứng từ** là lỗi quy trình cần phát hiện riêng, không được hợp thức hóa bằng việc phiếu cuối cùng đã đủ chứng từ.
- Các ca đầu vào không hợp lệ hoặc chờ xử lý ủy quyền không được gán tùy tiện vào một trong hai cấp duyệt.

Với dữ liệu của bài, cột “Cấp nhận đầu tiên” đã được định nghĩa là nơi nhận đầu tiên **sau khi đủ chứng từ**. Không dùng cột này để kết luận rằng quy trình cũ đã kiểm tra chứng từ trước khi chuyển phiếu.

## 3. Phiếu đặc tả KPI 1: thời gian chờ trung bình

### 3.1. Công thức và đơn vị

Với mỗi phiếu hoàn tất:

```text
Thời gian chờ của phiếu i
  = thời điểm quyết định cuối cùng i − thời điểm gửi đầu tiên i

Thời gian chờ trung bình
  = tổng thời gian chờ của các phiếu trong mẫu / số phiếu hoàn tất trong mẫu

Mức giảm (%)
  = (trung bình trước − trung bình sau) / trung bình trước × 100
```

Đơn vị báo cáo trong bài là **giờ/phiếu**. Khi lưu thời điểm chi tiết, nên tính chênh lệch bằng giây hoặc phút rồi quy đổi sang giờ để tránh mất phần lẻ. Chỉ làm tròn ở bước trình bày cuối.

Mức giảm chỉ tính được khi trung bình trước lớn hơn 0. Không thay mẫu số bằng trung bình sau: câu hỏi là giảm bao nhiêu so với đường cơ sở.

### 3.2. Hợp đồng đo

| Trường đặc tả | Quy định cho bài thực hành |
|---|---|
| Mã đề xuất | KPI-WAIT-01 |
| Ý nghĩa | Đo thời gian trôi qua mà người đề nghị phải chờ đến khi phiếu có quyết định cuối |
| Đơn vị quan sát | Một mã phiếu nghiệp vụ duy nhất |
| Điểm bắt đầu | Lần gửi đầu tiên của phiếu trong chu trình đang xét |
| Điểm kết thúc | Quyết định cuối cùng, không phải lần trả bổ sung hoặc lần chuyển hàng chờ |
| Tử số | Tổng số giờ chờ của các phiếu hoàn tất thuộc mẫu |
| Mẫu số | Số mã phiếu hoàn tất khác nhau thuộc cùng mẫu |
| Thời gian được tính | Toàn bộ thời gian trôi qua, gồm bổ sung chứng từ; không tự trừ giờ nghỉ |
| Đường cơ sở | P01–P04, đều hoàn tất trong cùng ngày của từng phiếu |
| Thí điểm | P05–P08, cùng định nghĩa thời gian như đường cơ sở |
| Mục tiêu | Trung bình thí điểm giảm ít nhất 30% so với đường cơ sở |
| Chủ sở hữu nghiệp vụ đề xuất | Trưởng bộ phận mua hàng |
| Người thực hiện đo đề xuất | Người phụ trách dữ liệu hoặc báo cáo vận hành |
| Người xác nhận định nghĩa đề xuất | Chủ quy trình phối hợp BA và đại diện các cấp duyệt |

Các vai trò trong bảng là **đề xuất để chốt kế hoạch đo**, không phải thông tin về người đã được bổ nhiệm. Khi triển khai, phải thay bằng người chịu trách nhiệm cụ thể và ghi nhận sự đồng ý của họ.

### 3.3. Không làm mất thời gian bổ sung

Ví dụ P08 gửi lúc 08h00, ban đầu thiếu chứng từ và có quyết định cuối lúc 14h00 sau khi đã bổ sung. Thời gian chờ là **6 giờ**. Dữ liệu không cung cấp thời điểm gửi lại, và cũng không cần mốc đó để tính KPI đầu cuối.

Nếu tạo mã phiếu mới mỗi lần gửi lại, báo cáo có thể tách một quá trình chờ dài thành nhiều quá trình ngắn. Đặc tả dữ liệu phải giữ được mã gốc và liên kết các lần bổ sung. Nếu hệ thống buộc tạo bản ghi mới, cần một khóa nghiệp vụ chung để khôi phục đúng chu trình.

Không đổi sang “giờ làm việc” chỉ ở giai đoạn thí điểm. Nếu tổ chức muốn theo dõi thêm giờ làm việc, hãy định nghĩa một chỉ số phụ với lịch nghỉ rõ ràng; giữ nguyên KPI đã dùng cho đường cơ sở hoặc tính lại cả hai giai đoạn theo cùng định nghĩa.

## 4. Phiếu đặc tả KPI 2: tỷ lệ chuyển sai cấp duyệt

### 4.1. Xác định sai cấp theo từng phiếu

Một phiếu được đánh giá sai cấp khi:

1. Số tiền đã hợp lệ và chứng từ đã đủ.
2. Đã xác định được nơi nhận đầu tiên sau khi đủ chứng từ.
3. Nơi nhận đó khác cấp phải duyệt theo phiên bản chính sách áp dụng.

Trong mẫu đo, phiếu đúng 20.000.000 đồng phải chuyển giám đốc. Chuyển trưởng bộ phận rồi sửa lại vẫn là một phiếu sai cấp.

```text
Số phiếu sai cấp
  = số mã phiếu có cấp nhận đầu tiên khác cấp kỳ vọng

Tỷ lệ chuyển sai cấp (%)
  = số phiếu sai cấp / tổng số phiếu đủ điều kiện đánh giá cấp × 100
```

Mẫu số là **số phiếu**, không phải số lần chuyển, số bản ghi nhật ký hay số quyết định cuối. Một phiếu phát sinh nhiều sự kiện kỹ thuật vẫn chỉ là một đơn vị quan sát.

### 4.2. Hợp đồng đo

| Trường đặc tả | Quy định cho bài thực hành |
|---|---|
| Mã đề xuất | KPI-ROUTE-01 |
| Ý nghĩa | Đo độ đúng của lần chuyển cấp đầu tiên sau khi phiếu đủ điều kiện |
| Tử số | Số mã phiếu khác nhau được xác định chuyển sai cấp |
| Mẫu số | Số mã phiếu khác nhau có số tiền hợp lệ, đủ chứng từ, đã chuyển cấp và có đủ bằng chứng để đánh giá |
| Giá trị kỳ vọng | Trưởng bộ phận nếu dưới 20 triệu; giám đốc nếu từ 20 triệu theo chính sách gốc |
| Trường thực tế | Cấp nhận đầu tiên sau khi đủ chứng từ |
| Cửa sổ trong bài | Hai nhóm P01–P04 và P05–P08; không trộn các ca kiểm thử riêng |
| Mục tiêu thí điểm | 0 phiếu sai cấp trong toàn bộ mẫu nghiệm thu đã đối soát |
| Chủ sở hữu nghiệp vụ đề xuất | Trưởng bộ phận mua hàng |
| Người xác nhận quy tắc đề xuất | Chủ chính sách phân quyền và đại diện các cấp duyệt |
| Bằng chứng cần giữ | Mã phiếu, đầu vào hợp lệ, trạng thái chứng từ, chính sách, cấp kỳ vọng, cấp nhận thực tế và sự kiện chuyển |

Không tính “0%” khi mẫu số bằng 0. Khi chưa có phiếu đủ điều kiện, báo **chưa có dữ liệu để tính**.

Thiếu bằng chứng cũng không có nghĩa là đúng cấp. Ví dụ có 20 phiếu cần đánh giá nhưng chỉ 18 phiếu có nhật ký cấp nhận: phải công bố cả **18/20 phiếu đánh giá được và 2 phiếu chưa kết luận**. Không được dùng 0/18 để tuyên bố toàn bộ 20 phiếu không có lỗi.

### 4.3. Độ đúng của cấp và độ đúng của quyền là hai kiểm tra khác nhau

Một phiếu 12 triệu chuyển trưởng bộ phận có thể đúng cấp nhưng vẫn vi phạm nếu người đề nghị cũng chính là trưởng bộ phận và được tự duyệt.

KPI-ROUTE-01 không thay thế kiểm thử phân quyền. Hồ sơ nghiệm thu cần giữ thêm bằng chứng chặn tự duyệt và xử lý ủy quyền. Tương tự, 0% sai cấp không chứng minh rằng hệ thống đã chặn phiếu thiếu chứng từ hoặc số tiền không hợp lệ.

Đây là các kiểm soát bổ trợ, không phải lý do để thay đổi công thức KPI giữa chừng.

## 5. Cửa sổ đo, phiếu đang chờ và cách so sánh công bằng

### 5.1. Cửa sổ của dữ liệu giả lập

Đề bài không cung cấp ngày lịch cho P01–P08. Vì vậy:

- Đường cơ sở được xác định đúng bằng tập P01–P04.
- Thí điểm được xác định đúng bằng tập P05–P08.
- Mọi phiếu trong hai tập đều đã hoàn tất trong cùng ngày.
- Không tự gán ngày, tháng hay số tuần cho mẫu.
- P09–P12 là ca kiểm thử riêng, không thuộc mẫu đo thời gian hoặc mẫu tỷ lệ sai cấp của tám phiếu.

Trong tình huống này, không có phiếu đang mở làm thiếu mốc kết thúc. Hai mẫu có thể tính trực tiếp từ dữ liệu đã cho.

### 5.2. Thiết kế cửa sổ khi đưa vào vận hành

Một phương án đo có thể đề xuất là **gom phiếu theo tuần gửi đầu tiên**. Trước khi áp dụng cần chốt ngày bắt đầu, ngày kết thúc, múi giờ và thời điểm khóa số liệu. Không để bộ lọc tự hiểu khác nhau trên từng báo cáo.

Ví dụ cách đặc tả cửa sổ, chưa phải lịch đo đã được phê duyệt:

```text
Một nhóm đo gồm các phiếu có lần gửi đầu tiên trong [T0, T1).
T0 được tính; T1 không được tính để tránh đếm trùng hai kỳ liền nhau.
Báo cáo tại thời điểm C, ghi rõ số phiếu đã đóng và số phiếu còn chờ.
```

Nếu nhóm có 100 phiếu mà chỉ 70 phiếu đã hoàn tất, trung bình của 70 phiếu có thể thiên về các phiếu xử lý nhanh. Không âm thầm bỏ 30 phiếu còn chờ rồi so với một nhóm đã đóng đầy đủ.

Cách xử lý:

- Báo số phiếu của cả nhóm, số đã hoàn tất và số còn chờ.
- Có thể công bố trung bình **tạm thời của phần đã hoàn tất**, nhưng phải gắn nhãn tạm thời.
- Chưa dùng kết quả đó để kết luận đạt mục tiêu của toàn nhóm.
- Tiếp tục theo dõi các phiếu còn mở; số tuổi chờ hiện tại là thông tin vận hành bổ trợ, không giả làm thời gian chờ đã hoàn tất.
- Chỉ chốt so sánh khi điều kiện đóng mẫu và mức đầy đủ dữ liệu đã được đáp ứng như kế hoạch đo.

Nếu tổ chức chọn nhóm theo ngày quyết định cuối thay vì ngày gửi đầu, đó là một định nghĩa khác. Phải dùng nhất quán và nêu rõ ảnh hưởng của phiếu tồn đọng từ trước. Không đổi cách gom nhóm chỉ để làm kết quả thí điểm đẹp hơn.

### 5.3. Giữ điều kiện so sánh

BA cần ghi nhận các khác biệt có thể giải thích kết quả: cơ cấu giá trị phiếu, tỷ lệ thiếu chứng từ, số người duyệt, khối lượng công việc và phiên bản quy trình. Không có dữ liệu thì ghi là chưa biết, không tự suy ra rằng các điều kiện này giống nhau.

Trong mẫu này, cả trước và thí điểm đều có một phiếu ban đầu thiếu chứng từ. Điều đó hỗ trợ mô tả mẫu, nhưng tám phiếu chưa đủ chứng minh các nhóm tương đương về mọi yếu tố.

## 6. Dữ liệu tối thiểu và kiểm soát chất lượng

### 6.1. Từ nhật ký đến bảng tính KPI

Đề xuất tập dữ liệu đối soát ở mức **một dòng cho một phiếu**:

| Trường | Dùng để làm gì |
|---|---|
| Mã phiếu gốc | Chống đếm trùng khi gửi lại hoặc khi nhật ký có nhiều dòng |
| Giai đoạn hoặc nhóm đo | Tách đường cơ sở với thí điểm |
| Thời điểm gửi đầu | Mốc bắt đầu KPI thời gian |
| Thời điểm quyết định cuối | Mốc kết thúc; để trống nếu còn chờ |
| Loại quyết định hoặc trạng thái cuối | Phân biệt quyết định cuối với trả bổ sung |
| Số tiền và phiên bản dữ liệu liên quan | Kiểm tra đầu vào và xác định cấp kỳ vọng |
| Thời điểm đủ chứng từ | Chọn đúng sự kiện chuyển cấp sau khi đủ chứng từ |
| Cấp nhận đầu tiên sau khi đủ chứng từ | Giá trị thực tế để đánh giá sai cấp |
| Chính sách áp dụng | Xác định ngưỡng và quy tắc đúng cho phiếu |
| Người đề nghị, người được giao quyền | Đối soát việc chặn tự duyệt, xử lý ủy quyền |
| Thời điểm trích xuất, trạng thái đối soát | Biết số liệu được chốt khi nào và còn thiếu gì |

Bảng này là **đề xuất dữ liệu cần có trong hệ thống thật**. Dữ liệu giả lập chỉ cung cấp một phần các trường, đủ cho phép tính của bài; không giả nhận rằng các trường nhật ký còn lại đã được thu thập.

Nếu số tiền hoặc chứng từ có thể thay đổi, phải giữ được giá trị tại thời điểm quyết định chọn cấp. Không đối chiếu lịch sử bằng một giá trị hiện tại đã bị sửa mà không có dấu vết.

### 6.2. Kiểm tra trước khi tính

1. **Mã phiếu:** mỗi phiếu chỉ đóng góp một dòng tổng hợp; các lần bổ sung được nối về mã gốc.
2. **Thời điểm:** đầy đủ ngày và giờ khi vận hành thật, cùng cách hiểu múi giờ; quyết định cuối không được trước gửi đầu.
3. **Trạng thái:** trả bổ sung chưa phải hoàn tất; phiếu còn chờ không bị gán thời gian bằng 0.
4. **Cấp nhận:** lấy lần nhận đầu tiên sau khi đủ chứng từ, không lấy lần nhận cuối sau khi đã sửa lỗi.
5. **Đầu vào:** số tiền phải là số nguyên dương trước khi đánh giá quy tắc phân cấp.
6. **Độ đầy đủ:** công bố số phiếu cần đánh giá, số đánh giá được và số thiếu dữ liệu.
7. **Tính nhất quán:** không cộng cùng một phiếu hai lần chỉ vì có hai bản ghi gửi lại hoặc chuyển cấp.

Khi phát hiện một mốc thời gian sai, không tự sửa cho “hợp lý”. Giữ giá trị nguồn, ghi lỗi đối soát, xin xác nhận từ người sở hữu dữ liệu và lưu căn cứ điều chỉnh.

### 6.3. Không làm trôi chính sách khi đổi ngưỡng

Ca kiểm soát thay đổi dùng một bản sao chính sách có hiệu lực từ **01/07**, đổi ngưỡng lên **25 triệu đồng**, đồng thời giữ phiên bản cũ cho phiếu đã nộp trước đó.

Cùng phiếu đủ chứng từ trị giá 22 triệu:

| Ngày gửi | Chính sách phải dùng | Cấp kỳ vọng |
|---|---|---|
| 30/06 | Ngưỡng 20 triệu của phiên bản cũ | Giám đốc |
| 01/07 | Ngưỡng 25 triệu của phiên bản mới | Trưởng bộ phận |

Không lấy ngưỡng hiện tại rồi tính lại mọi phiếu lịch sử. Cần lưu phiên bản áp dụng cho từng phiếu và kiểm tra các ca ở hai phía ngày hiệu lực. Nếu không lưu được phiên bản, kết quả “sai cấp” có thể là sai phép đo chứ chưa chứng minh sai vận hành.

## 7. Bài thực hành: viết đặc tả và tính hai KPI

### 7.1. Đề bài và dữ liệu

Bộ phận mua hàng muốn giảm ít nhất 30% thời gian chờ trung bình và không chuyển sai cấp trong mẫu nghiệm thu.

Quy tắc: xác thực số tiền nguyên dương trước; nếu hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước khi chọn cấp. Khi đủ chứng từ, dưới 20 triệu chuyển trưởng bộ phận; từ đúng 20 triệu chuyển giám đốc. Người đề nghị không được tự duyệt.

Thời gian chờ tính từ lần gửi đầu đến quyết định cuối, gồm thời gian bổ sung. Mỗi phiếu hoàn tất trong cùng ngày. Các phiếu ban đầu thiếu chứng từ đều đã bổ sung trước quyết định cuối. Cấp nhận trong bảng là nơi nhận đầu tiên sau khi đủ chứng từ.

| Giai đoạn | Phiếu | Số tiền (đồng) | Đủ chứng từ lần đầu | Gửi đầu | Quyết định cuối | Cấp nhận đầu tiên |
|---|---|---:|---|---|---|---|
| Trước | P01 | 19.999.999 | Có | 08h00 | 16h00 | Trưởng bộ phận |
| Trước | P02 | 20.000.000 | Có | 07h00 | 19h00 | Trưởng bộ phận |
| Trước | P03 | 20.000.001 | Có | 08h00 | 18h00 | Giám đốc |
| Trước | P04 | 12.000.000 | Không | 07h00 | 21h00 | Trưởng bộ phận |
| Thí điểm | P05 | 19.999.999 | Có | 08h00 | 13h00 | Trưởng bộ phận |
| Thí điểm | P06 | 20.000.000 | Có | 08h00 | 15h00 | Giám đốc |
| Thí điểm | P07 | 20.000.001 | Có | 08h00 | 14h00 | Giám đốc |
| Thí điểm | P08 | 12.000.000 | Không | 08h00 | 14h00 | Trưởng bộ phận |

Các ca kiểm thử riêng, **không cộng vào hai mẫu KPI trên**:

- P09 thiếu chứng từ và đúng 20 triệu đồng.
- P10 đủ chứng từ nhưng số tiền bằng 0.
- P11 đủ chứng từ, 12 triệu đồng, người đề nghị cũng là trưởng bộ phận.
- P12 vừa thiếu chứng từ vừa có số tiền bằng 0; lần gửi lại thứ hai chỉ sửa số tiền thành 20 triệu; lần gửi cuối mới bổ sung đủ chứng từ.

### 7.2. Sản phẩm cần nộp

1. Hai phiếu đặc tả KPI có công thức, đơn vị, tử số, mẫu số, cửa sổ đo, nguồn dữ liệu và người chịu trách nhiệm.
2. Bảng tính một dòng cho mỗi phiếu P01–P08, bổ sung thời gian chờ, cấp kỳ vọng và kết luận sai/đúng cấp.
3. Kết quả từng giai đoạn và mức giảm so với đường cơ sở.
4. Quy tắc xử lý phiếu đang chờ, dữ liệu thiếu, gửi lại và chính sách đổi ngưỡng.
5. Một kết luận ngắn về việc đạt mục tiêu **trong mẫu**, kèm giới hạn và kiểm soát cần giữ trước khi mở rộng.

Với bảng tính, cần nhập giờ thành giá trị thời gian có thể tính toán, không chỉ chuỗi “08h00”. Trong dữ liệu cùng ngày, có thể lấy chênh lệch thời gian nhân 24 để ra giờ. Khi đưa vào vận hành, phải dùng đầy đủ ngày và giờ để không sai với phiếu qua đêm.

Dừng ở đây để tự tính trước khi xem phần đối chiếu.

## 8. Tự đối chiếu

### 8.1. Kết quả từng phiếu

| Phiếu | Thời gian chờ (giờ) | Cấp kỳ vọng | Sai cấp? |
|---|---:|---|---|
| P01 | 8 | Trưởng bộ phận | Không |
| P02 | 12 | Giám đốc | Có |
| P03 | 10 | Giám đốc | Không |
| P04 | 14 | Trưởng bộ phận | Không |
| P05 | 5 | Trưởng bộ phận | Không |
| P06 | 7 | Giám đốc | Không |
| P07 | 6 | Giám đốc | Không |
| P08 | 6 | Trưởng bộ phận | Không |

P02 sai vì đúng 20 triệu phải chuyển giám đốc. P04 và P08 vẫn được tính toàn bộ thời gian từ lần gửi đầu, không bỏ phần bổ sung chứng từ.

### 8.2. Kết quả tổng hợp

| Chỉ tiêu | Trước: P01–P04 | Thí điểm: P05–P08 |
|---|---:|---:|
| Số phiếu hoàn tất | 4 | 4 |
| Tổng thời gian chờ | 44 giờ | 24 giờ |
| Thời gian chờ trung bình | 11 giờ/phiếu | 6 giờ/phiếu |
| Số phiếu sai cấp | 1 | 0 |
| Số phiếu đủ điều kiện đánh giá cấp | 4 | 4 |
| Tỷ lệ chuyển sai cấp | 25% | 0% |

```text
Mức giảm thời gian chờ
  = (11 − 6) / 11 × 100
  ≈ 45,45%

Trung bình tối đa để đạt mục tiêu giảm 30%
  = 11 × (1 − 30%)
  = 7,7 giờ/phiếu

Thí điểm: 6 giờ/phiếu ≤ 7,7 giờ/phiếu
```

Tỷ lệ sai cấp giảm từ 25% xuống 0%, tức **giảm 25 điểm phần trăm**. Không gọi đây là “giảm 25%” vì cách nói đó lẫn mức giảm tuyệt đối của tỷ lệ với mức giảm tương đối.

Kết luận đúng phạm vi:

> Trong mẫu giả lập, thời gian chờ trung bình giảm từ 11 xuống 6 giờ/phiếu, tương đương khoảng 45,45%, vượt mục tiêu giảm ít nhất 30%. Không có phiếu chuyển sai cấp trong 4 phiếu thí điểm được đánh giá. Mẫu nhỏ chưa đủ khẳng định kết quả sẽ giữ nguyên khi triển khai rộng.

Không suy từ 0/4 rằng hệ thống sẽ luôn không mắc lỗi. Cũng không dùng kết quả hai KPI thay cho toàn bộ quyết định triển khai: kiểm thử quyền, chất lượng dữ liệu và các điều kiện nghiệm thu khác vẫn cần bằng chứng riêng.

### 8.3. Đối chiếu các kiểm soát ngoài mẫu KPI

| Ca | Hành vi phải quan sát | Ý nghĩa với phép đo |
|---|---|---|
| P09 | Trả bổ sung, chưa chuyển giám đốc dù đúng 20 triệu | Không dùng số tiền để bỏ qua kiểm tra chứng từ |
| P10 | Dừng ở kiểm tra số tiền | Không chạy bảng chọn cấp với đầu vào không hợp lệ |
| P11 | Chờ xử lý ủy quyền, không cho người đề nghị tự duyệt | Đúng cấp không đồng nghĩa đúng quyền thao tác |
| P12 lần đầu | Yêu cầu sửa số tiền trước | Số tiền không hợp lệ có ưu tiên xử lý trước thiếu chứng từ |
| P12 sau khi chỉ sửa tiền | Trả bổ sung | Chưa đủ chứng từ thì chưa chuyển cấp |
| P12 sau khi đủ chứng từ | Chuyển giám đốc theo ngưỡng gốc 20 triệu | Gửi lại không tạo ba phiếu độc lập |

Các ca này kiểm tra khả năng ngăn lỗi, không có dữ liệu thời điểm để cộng vào mẫu thời gian và không thuộc tập P01–P08 đã chốt.

## 9. Vận hành báo cáo và phản ứng khi KPI lệch mục tiêu

Kế hoạch đo nên giao trách nhiệm theo đầu việc, không chỉ ghi chung “BA theo dõi”:

| Công việc | Người chịu trách nhiệm đề xuất | Kết quả cần lưu |
|---|---|---|
| Chốt định nghĩa, cửa sổ và mục tiêu | Chủ quy trình mua hàng với BA | Phiên bản đặc tả KPI được xác nhận |
| Bảo đảm ghi nhận mốc và sự kiện | Đội vận hành hệ thống hoặc phụ trách dữ liệu | Kiểm tra nguồn, danh sách trường thiếu hoặc bất thường |
| Tổng hợp và đối soát | Phụ trách báo cáo | Bảng chi tiết theo mã phiếu và phép tính có thể chạy lại |
| Xác nhận sai cấp, tự duyệt hoặc xử lý ủy quyền | Chủ chính sách phân quyền với bộ phận mua hàng | Bằng chứng kiểm tra và kết luận cho từng ngoại lệ |
| Đọc kết quả và quyết định điều chỉnh | Chủ quy trình hoặc người bảo trợ dự án | Quyết định, người xử lý và thời điểm kiểm tra lại |

Nhịp báo cáo có thể đề xuất là hằng tuần trong thí điểm; ngày khóa mẫu và điều kiện kết thúc theo dõi phải được chốt trước. Trong bài giả lập, chỉ báo cáo hai nhóm đã cho, không dựng thêm lịch sử vận hành.

Nếu thời gian chưa giảm đủ 30%, hãy tách nguyên nhân bằng dữ liệu bổ trợ: chờ bổ sung, chờ xử lý ủy quyền, chờ người duyệt hoặc lỗi ghi nhận. Không bỏ thời gian bổ sung khỏi KPI để đạt mục tiêu.

Nếu phát hiện một phiếu sai cấp, ghi lại mã phiếu, chính sách, cấp kỳ vọng và cấp nhận thực tế; xử lý quyền theo quy trình được phê duyệt, sửa nguyên nhân rồi chạy lại đúng ca đã để lọt lỗi. Không chỉ chuyển lại đúng cấp và xóa dấu vết khỏi báo cáo.

Nếu thiếu dữ liệu, việc đầu tiên là khôi phục hoặc xác nhận bằng chứng. Không biến vấn đề chất lượng dữ liệu thành thành tích nghiệp vụ.

## 10. Truy vết và tự kiểm tra bài làm

Một chuỗi truy vết ngắn có thể là:

```text
Mục tiêu: giảm ít nhất 30% thời gian chờ
  → KPI-WAIT-01
  → yêu cầu giữ mốc gửi đầu qua các lần bổ sung
  → kiểm tra P04 và P08
  → bảng thời gian chờ và báo cáo mức giảm

Quy tắc BR-03: từ 20 triệu do giám đốc duyệt
  → REQ-04: chuyển đúng cấp và chặn trưởng bộ phận duyệt thay
  → UAT-03: phiếu đủ chứng từ đúng 20 triệu
  → KPI-ROUTE-01 và bằng chứng cấp nhận đầu tiên
```

Không dùng KPI tổng hợp thay cho kiểm thử. Một tỷ lệ có thể chỉ ra vấn đề, nhưng bản ghi chi tiết mới giúp xác định yêu cầu hoặc ca nghiệm thu nào cần sửa.

Trước khi nộp, tự kiểm tra:

- Người khác có tính lại được 11 giờ, 6 giờ, 45,45%, 25% và 0% từ bảng chi tiết không?
- Mẫu số là số phiếu duy nhất hay đang vô tình là số dòng nhật ký?
- Có giữ thời gian bổ sung và lỗi chuyển đầu tiên sau khi đủ chứng từ không?
- Phiếu thiếu dữ liệu, chưa hoàn tất hoặc chưa đủ điều kiện có được công bố rõ không?
- Có phân biệt đúng cấp với đúng quyền, và ngưỡng hiện tại với phiên bản áp dụng cho phiếu không?
- Có nêu giới hạn của mẫu và người chịu trách nhiệm tiếp tục đo không?

Cuối cùng, không quy đổi toàn bộ số giờ chờ giảm được thành tiền công tiết kiệm. Thời gian chờ đầu cuối khác thời gian thao tác chủ động. Muốn đánh giá lợi ích tiền tệ, cần phép đo và giả định riêng cho phần công việc thực sự được giảm.
