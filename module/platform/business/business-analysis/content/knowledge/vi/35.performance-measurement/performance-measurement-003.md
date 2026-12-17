# Thiết kế KPI, chỉ số dẫn dắt và chỉ số kiểm soát tác dụng phụ

Một quy trình có thời gian chờ trung bình thấp hơn chưa chắc đã tốt hơn: người nhận đầu có thể sai cấp, phiếu khó có thể vẫn nằm trong hàng đợi, hoặc dữ liệu chưa biết bị ghi thành 0. Thiết kế đo lường phải giúp nhìn thấy **kết quả mong muốn, tín hiệu cho biết cần hành động sớm và hệ quả không muốn tạo ra**.

Trong phạm vi Business Analysis, công việc này nối mục tiêu kinh doanh với quy trình, quy tắc, dữ liệu, trách nhiệm và quyết định sau thay đổi. BA không chỉ đề xuất tên một biểu đồ; cần làm rõ chỉ số được tính thế nào, ai dùng nó để làm gì và khi nào chưa đủ căn cứ kết luận.

Các mã, tập dữ liệu, kết quả và cách thiết kế bổ sung dưới đây là **giả lập để học**. Tình huống chưa cung cấp SLA, mục tiêu định lượng, chu kỳ báo cáo, ngưỡng cảnh báo, mức sai được phép, thời hạn lưu hoặc người có thẩm quyền phê duyệt. Những nội dung đó cần được xác định theo thực tế; không lấy số trong ví dụ làm chính sách.

## 1. Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt số đo, KPI, đường cơ sở, mục tiêu và ngưỡng hành động.
- Thiết kế bộ chỉ số gắn với kết quả, giả thuyết dẫn dắt và tác dụng phụ.
- Viết định nghĩa đo lường gồm đối tượng, tử số/mẫu số, mốc thời gian, nguồn và cách xử lý thiếu dữ liệu.
- Bảo vệ lịch sử sai cấp, dữ kiện đang mở và dữ kiện chưa biết.
- Phát hiện tối ưu một con số làm tổn hại kết quả khác.
- Đọc chênh lệch trước/sau mà không tự quy nguyên nhân cho thay đổi.
- Chuyển kết quả đo thành câu hỏi điều tra và hành động có trách nhiệm.

## 2. Bắt đầu bằng quyết định, không bắt đầu bằng danh sách dữ liệu

### 2.1. Chỉ số này giúp quyết định điều gì?

Trước khi chọn công thức, hỏi:

1. Vấn đề và người chịu tác động là ai?
2. Kết quả nào cần cải thiện trong phạm vi nào?
3. Quy trình hoặc thay đổi nào được kỳ vọng góp phần?
4. Ai có thể hành động khi quan sát chỉ số?
5. Hành động đó có thể tạo tác dụng phụ gì?
6. Dữ liệu nào đủ tin cậy để nhận biết kết quả và giới hạn?

Ví dụ “tăng số lượt bấm xác nhận” chưa phải một kết quả có giá trị tự thân. Người dùng có thể bấm nhiều vì thao tác lỗi. “Giảm chờ nhưng vẫn xử lý đúng điều kiện và đúng cấp” diễn đạt rõ hơn kết quả cần bảo vệ trong tình huống phê duyệt.

GOV.UK khuyến nghị xác định thành công của dịch vụ và dùng số liệu cùng hiểu biết từ người dùng để đánh giá vấn đề có được giải quyết hay không. Đây là nguyên tắc tham khảo; nghĩa vụ báo cáo riêng của dịch vụ công Anh không được áp sang tình huống của bài. [GOV.UK Service Manual — Define what success looks like and publish performance data](https://www.gov.uk/service-manual/service-standard/point-10-define-success-publish-performance-data).

### 2.2. Không phải mọi số đo đều là KPI

| Khái niệm | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| Số đo/chỉ số | Đại lượng được định nghĩa để mô tả hoặc phân tích | Số phiếu đang chờ có trạng thái đã xác minh |
| KPI | Chỉ số then chốt được chọn để theo dõi mục tiêu và hỗ trợ quyết định quản lý | Thời gian chờ theo định nghĩa và phạm vi đã thống nhất |
| Đường cơ sở | Mức quan sát trong giai đoạn/thực trạng làm căn cứ so sánh, với định nghĩa có phiên bản | Giá trị trước thay đổi của cùng phạm vi đo |
| Mục tiêu | Mức mong muốn trong phạm vi và thời hạn được xác định | Chưa có giá trị mục tiêu trong dữ kiện bài |
| Ngưỡng hành động | Điều kiện kích hoạt xem xét hoặc hành động theo cơ chế đã thống nhất | Chưa có ngưỡng thật được cung cấp |
| Kết quả quan sát | Số tính từ dữ liệu của kỳ/tập đang xét | 1 phiếu sai trên 4 phiếu đủ điều kiện, bằng 25% |

Một chỉ số chưa có mục tiêu vẫn có thể được thiết kế và dùng để học đường cơ sở. Nhưng không được tự gắn nhãn “đạt” hoặc “không đạt” nếu chưa có tiêu chí. Đường cơ sở cũng không tự là mức chất lượng được chấp nhận.

### 2.3. KPI là lựa chọn quản lý; kết quả hay dẫn dắt là vai trò phân tích

Không nên tạo ba ngăn loại trừ nhau là “KPI”, “dẫn dắt”, “kiểm soát”. Một KPI có thể là chỉ số kết quả; một chỉ số dẫn dắt cũng có thể được chọn làm KPI nếu có lý do. Một chỉ số chất lượng có thể là kết quả chính của một thay đổi nhưng là chỉ số bảo vệ khi thay đổi khác tập trung vào tốc độ.

Tên gọi không đủ để quyết định vai trò. Cần nêu mục tiêu và quan hệ với thay đổi đang đánh giá.

## 3. Một bộ chỉ số cần trả lời ba câu hỏi và một điều kiện tin cậy

### 3.1. Chỉ số kết quả: điều mong muốn có xảy ra?

Chỉ số kết quả mô tả điều đã đạt được trong phạm vi. Nó thường được quan sát sau một phần công việc hoặc sau khi đủ dữ kiện.

Ví dụ trong luồng phê duyệt:

- Phiếu được giao đúng cấp lần đầu tới đâu?
- Người nhận bắt đầu xử lý sau bao lâu?
- Công việc có tới đúng nơi, thay vì chỉ được hệ thống báo thành công không?

“Đã lập xong bảng DMN”, “đã đào tạo đủ buổi” hoặc “đã triển khai gói phần mềm” là đầu ra/hoạt động của công việc. Chúng chưa tự là kết quả vận hành tốt hơn.

### 3.2. Chỉ số dẫn dắt: tín hiệu nào giúp can thiệp trước kết quả?

Chỉ số dẫn dắt phản ánh yếu tố hoặc trạng thái được kỳ vọng xuất hiện trước và có ích để dự báo/cải thiện kết quả cụ thể. Quan hệ đó là **giả thuyết cần kiểm chứng**, không phải sự thật chỉ vì chỉ số nằm sớm hơn trên sơ đồ.

Một ứng viên cần có:

- Cơ chế giải thích được: vì sao tín hiệu liên quan kết quả?
- Mốc đo đủ sớm để hành động có ích.
- Khả năng ảnh hưởng hoặc phản ứng phù hợp.
- Dữ liệu đo không lấy ngược từ kết quả đã xảy ra.
- Bằng chứng theo thời gian và theo nhóm để kiểm tra quan hệ.

Ví dụ “tỷ lệ phân công đã hiện đúng trong hàng đợi trước lúc người nhận bắt đầu” có thể là ứng viên cho việc giảm chờ. Nhưng nếu chỉ kiểm tra sau khi mọi người đã bắt đầu, nó không còn là tín hiệu đo trước kết quả đó.

Không coi “dễ đo”, “đếm được hoạt động” hoặc “có thể tăng bằng nỗ lực” là đủ để gọi dẫn dắt.

### 3.3. Chỉ số kiểm soát tác dụng phụ: đang làm hại phần nào?

Loại chỉ số này, thường gọi là **guardrail** hoặc chỉ số cân bằng, theo dõi điều không muốn suy giảm khi tối ưu kết quả chính.

Ví dụ:

- Giảm chờ nhưng tăng giao sai cấp.
- Tăng số phiếu xử lý nhưng bỏ kiểm tra chứng từ.
- Tăng tỷ lệ hoàn thành của phiếu dễ bằng cách để phiếu khó chờ lâu.
- Giảm thao tác ở một nhóm nhưng tăng việc sửa lại ở nhóm khác.

IHI phân biệt số đo kết quả, số đo quá trình và số đo cân bằng nhằm nhìn tác động của thay đổi từ nhiều phía. Bài dùng cách nhìn này để thiết kế bộ đo, không đồng nhất mọi số đo quá trình với chỉ số dẫn dắt đã được chứng minh. [IHI — Establishing Measures](https://www.ihi.org/library/model-for-improvement/establishing-measures).

### 3.4. Chỉ số chất lượng dữ liệu: có thể tin kết quả đến đâu?

Đây là lớp cần tách:

- Bao nhiêu đối tượng chưa biết cấp giao đầu?
- Bao nhiêu mốc bắt đầu chưa được xác minh?
- Bao nhiêu bản ghi không nối được định danh?
- Mốc đối soát đã bao phủ tới đâu?
- Có đếm bản sao hoặc lần truyền lại thành giao dịch mới không?

Một tỷ lệ sai thấp hơn vì mất dữ liệu không phải bằng chứng chất lượng nghiệp vụ tốt hơn. Chất lượng dữ liệu cũng không phải bằng chứng trực tiếp không có tác dụng phụ.

Microsoft phân biệt các chỉ số chất lượng dữ liệu, mục tiêu kết quả và guardrail khi đánh giá thử nghiệm. Có thể tham khảo sự tách này để tránh đọc một bộ số mà không kiểm tra độ tin cậy. Bài không yêu cầu mọi thay đổi phải tổ chức A/B test. [Microsoft Research — Patterns of Trustworthy Experimentation: During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/).

| Lớp | Câu hỏi | Ví dụ vai trò |
|---|---|---|
| Kết quả/KPI được chọn | Có cải thiện điều mong muốn? | Chờ tới khi người nhận đầu bắt đầu |
| Dẫn dắt ứng viên | Có tín hiệu sớm để điều chỉnh? | Khả năng tiếp cận đúng công việc trong hàng đợi trước bắt đầu |
| Kiểm soát tác dụng phụ | Có đổi chất lượng lấy tốc độ không? | Sai cấp đầu, vi phạm tiền/chứng từ, tuổi chờ đang mở |
| Chất lượng dữ liệu | Kết luận được tới đâu? | Mức xác minh cấp đầu, tỷ lệ mốc còn chưa biết |

## 4. Vẽ quan hệ trước khi chọn công thức

### 4.1. Từ mục tiêu tới giả thuyết

Tình huống minh họa:

```text
Mục tiêu dự kiến: giảm chờ, giữ đúng quy tắc và đúng cấp
                 |
                 v
Giả thuyết thay đổi trong bài:
cải thiện việc công việc tới đúng hàng đợi + kiểm soát điều kiện chọn cấp
                 |
       +---------+----------+
       |                    |
       v                    v
Tín hiệu sớm ứng viên   Kết quả cần quan sát
- hiển thị đúng việc    - chờ tới bắt đầu
- đúng thứ tự kiểm tra  - sai cấp lần đầu
       |                    |
       +---------+----------+
                 |
                 v
Theo dõi tác dụng phụ + chất lượng dữ liệu
```

Sơ đồ là giả thuyết học tập, chưa khẳng định hệ có hàng đợi cụ thể hoặc hai thay đổi đã được triển khai. Cần xác minh kiến trúc, nguồn dữ liệu và cơ chế thực tế trước khi đo.

### 4.2. Tín hiệu không tốt lên thì làm gì; tốt lên thì chưa biết gì?

Ví dụ với khả năng tiếp cận công việc:

- Nếu công việc chưa hiện ở hàng đợi đúng, điều tra quyền, định tuyến, dữ liệu hoặc tích hợp liên quan.
- Nếu đã hiện đúng nhưng chờ vẫn dài, cần xem tải, khả năng tiếp nhận hoặc nguyên nhân khác.
- Nếu tín hiệu và chờ cùng tốt hơn, vẫn cần xem yếu tố khác trước khi kết luận nguyên nhân.
- Nếu việc kiểm tra chỉ được ghi khi phiếu đã xử lý, dữ liệu không đáp ứng vai trò dẫn dắt theo định nghĩa dự kiến.

Một chỉ số có ích không nhất thiết dự báo hoàn hảo. Nhưng phải biết khi nó lệch kỳ vọng và sẵn sàng sửa giả thuyết, thay vì tiếp tục thưởng cho chỉ số không tạo giá trị.

### 4.3. Vai trò chỉ số thay đổi theo mục tiêu

Nếu thay đổi chính nhắm giảm chờ, sai cấp đầu có thể là KPI chất lượng đi kèm hoặc guardrail. Nếu thay đổi chính sửa chọn cấp sai, sai cấp đầu là chỉ số kết quả trọng tâm; chờ có thể là chỉ số bảo vệ để tránh sửa đúng mà làm công việc ùn lại.

Cần ghi vai trò theo từng sáng kiến. Không cộng “số chỉ số dẫn dắt” thành thước đo chất lượng thiết kế; ít chỉ số có hành động rõ thường dễ dùng hơn một danh sách dài không có trách nhiệm.

## 5. Viết hợp đồng đo lường cho từng chỉ số

### 5.1. Tên chỉ số không thay định nghĩa

Hai báo cáo cùng ghi “thời gian chờ” có thể đo từ lúc người dùng tạo phiếu tới khi duyệt xong, hoặc từ phân công tới bắt đầu. Hai báo cáo “tỷ lệ sai cấp” có thể dùng mẫu số khác nhau. Chưa làm rõ thì không so sánh trực tiếp.

Một thẻ chỉ số có thể gồm:

| Mục | Nội dung cần xác định |
|---|---|
| Mã/tên/phiên bản | Nhận diện và lịch sử định nghĩa |
| Mục tiêu và quyết định | Chỉ số hỗ trợ hiểu/điều chỉnh việc gì |
| Vai trò | Kết quả, dẫn dắt ứng viên, kiểm soát tác dụng phụ hoặc chất lượng dữ liệu |
| Đối tượng/đơn vị đếm | Phiếu, yêu cầu nghiệp vụ, sự kiện duy nhất, người hay lần xử lý |
| Phạm vi | Nhóm, kênh, phiên bản, địa điểm hoặc loại giao dịch nếu có căn cứ |
| Công thức | Tử số/mẫu số hoặc mốc đầu/cuối; đơn vị |
| Bao gồm/loại trừ | Điều kiện tham gia và cách báo phần không đủ điều kiện |
| Thời gian | Cách chọn kỳ, mốc chốt, thời điểm nghiệp vụ/tiếp nhận và dữ liệu tới muộn |
| Nguồn | Nguồn từng dữ kiện, khóa nối, ánh xạ, cách xác minh |
| Thiếu/trùng/sai | Chưa biết, mẫu số 0, giá trị không hợp lệ và bản sao được xử lý ra sao |
| Cách tổng hợp | Trung bình, phân bố, tỷ lệ; luôn giữ số quan sát phù hợp |
| Đường cơ sở/mục tiêu | Giá trị có nguồn hoặc ghi chưa xác lập |
| Trách nhiệm | Ai giữ định nghĩa, cung cấp dữ liệu và xem xét/hành động |
| Giới hạn | Điều chỉ số chưa chứng minh, tác dụng phụ và chất lượng dữ liệu cần đọc cùng |

Không nhất thiết mọi thẻ dài như nhau. Nhưng với tỷ lệ cần biết mẫu số; với thời gian cần biết hai mốc; với tín hiệu dẫn dắt cần biết nó được quan sát trước kết quả hay không.

### 5.2. Chọn đối tượng trước khi đếm

Một phiếu được sửa nhiều lần vẫn có thể là một phiếu, nhưng có nhiều phiên bản đầu vào. Một yêu cầu được truyền lại vẫn có thể là một yêu cầu nghiệp vụ, nhưng có nhiều lần nhận. Một phiếu có bản sao ở hai hệ không trở thành hai phiếu.

Đơn vị đếm cần phù hợp câu hỏi:

- Đo sai cấp đầu: giữ một cấp giao đầu đã xác minh cho từng phiếu trong phạm vi.
- Đo số lần chuyển: cần định nghĩa một lần chuyển và nguồn sự kiện.
- Đo thử lại kỹ thuật: có thể đếm lần truyền nhưng không gọi đó là số khoản hoàn.
- Đo khối lượng ghi nhận sự kiện: tách lần tiếp nhận và sự kiện nghiệp vụ duy nhất.

Không lấy số dòng từ phép nối nhiều bảng làm số phiếu mà chưa kiểm tra một-nhiều. Hai nguồn cùng đáng tin nhưng nối sai vẫn làm mẫu số sai.

### 5.3. Chọn kỳ đo và mốc chốt

Có thể chọn theo thời điểm phân công đầu hoặc một mốc nghiệp vụ khác phù hợp mục tiêu; phải nêu rõ. Ví dụ “nhóm phiếu được phân công trong kỳ K, quan sát tới mốc chốt C” là một cách xác định tập, chưa phải lịch báo cáo thật.

Cần tránh:

- So kỳ có ít thời gian theo dõi với kỳ đã đủ thời gian, rồi kết luận kỳ mới nhanh hơn.
- Chỉ lấy phiếu hoàn tất trong kỳ mà bỏ việc tồn từ trước, khi mục tiêu là toàn hàng đợi.
- Dùng giờ nạp dữ liệu thay giờ nghiệp vụ.
- Coi giá trị lớn nhất đã nhận là bảo đảm mọi dữ liệu trước đó đã có đủ.
- Đổi cách chọn kỳ sau khi xem kết quả thuận lợi.

Nếu dữ liệu tới muộn, cần có cách cập nhật/ghi phiên bản báo cáo và giải thích thay đổi theo cơ chế thực tế. Không tự đặt thời hạn chốt hoặc khoảng trễ cho module.

### 5.4. Giữ dữ kiện “chưa biết” thành một trạng thái

Chưa biết không phải:

- Không có sự kiện.
- Chưa bắt đầu.
- Đã đúng.
- Đã sai.
- Thời gian bằng 0.

Nếu nguồn không xác minh được mốc hoặc trạng thái, thẻ chỉ số phải nói cách báo số lượng và mức bao phủ. Chỉ số chính có thể tính trên phần đủ bằng chứng, nhưng người đọc cần thấy phần chưa xác minh đang nằm ngoài công thức.

Mẫu số 0 phải báo không đủ cơ sở tính tỷ lệ trong phạm vi đó. Một tỷ lệ dựa trên 1 phiếu cũng khác bằng chứng dựa trên nhiều phiếu; luôn hiển thị tử số/mẫu số thay vì chỉ một phần trăm.

## 6. Thiết kế bộ đo cho quy trình phê duyệt

### 6.1. Căn cứ nghiệp vụ

Dữ kiện được cung cấp:

1. **Kiểm tra tiền là số nguyên dương trước tiên.**
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước chọn cấp duyệt**.
3. Tiền hợp lệ, đủ chứng từ:
   - Dưới **20.000.000 VND**: trưởng bộ phận.
   - Từ **20.000.000 VND**, gồm bằng ngưỡng: giám đốc.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Chưa có danh mục chứng từ, cách xác nhận đầy đủ, SLA, kết quả duyệt cuối hoặc thẩm quyền thay quy tắc. Một hồ sơ chưa biết đủ chứng từ không tự được coi là thiếu, và cũng không tự được coi là đủ.

### 6.2. KPI chất lượng: tỷ lệ sai cấp lần đầu

**Định nghĩa dùng cho bài:**

- **Mẫu số:** phiếu có tiền nguyên dương, đã xác nhận đủ chứng từ và cấp giao đầu thực tế đã xác minh.
- **Tử số:** các phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo quy tắc.
- Mỗi phiếu trong phạm vi đếm một lần.
- Giữ cấp giao đầu dù sau đó đã chuyển đúng.
- Dùng cùng phiên bản đầu vào có căn cứ để xác định kỳ vọng ở thời điểm giao đầu.

```text
Tỷ lệ sai cấp đầu = Số phiếu sai cấp đầu trong tập đủ bằng chứng
                   / Số phiếu đủ điều kiện nghiệp vụ và có cấp đầu đã xác minh
                   × 100%
```

Phiếu thiếu chứng từ hoặc tiền không hợp lệ mà vẫn được định tuyến là vi phạm riêng. Không gán cho chúng một “cấp đúng” để nhét vào phép tính hai cấp, vì nguồn yêu cầu không tới bước chọn cấp khi chưa đủ điều kiện.

Đi cùng tỷ lệ phải có:

- Số phiếu đã xác nhận đủ điều kiện nghiệp vụ.
- Số trong đó chưa biết cấp giao đầu.
- Tử số/mẫu số và nhóm quy tắc áp dụng.
- Số vi phạm điều kiện tiền/chứng từ báo riêng.
- Số đối tượng chưa xác minh được tiền/chứng từ nếu có.

Một tỷ lệ tính trên phần đã xác minh không tự đại diện cho phần chưa biết.

### 6.3. KPI thời gian: chờ tới khi người nhận đầu bắt đầu

**Định nghĩa dùng cho bài:**

```text
Chờ hoàn tất = Mốc người nhận đầu bắt đầu xử lý − Mốc phân công lần đầu
```

Phạm vi minh họa là phiếu đã xác nhận tiền nguyên dương và đủ chứng từ. Không yêu cầu phải biết cấp giao đúng hay sai mới có thể đo thời gian, nếu mốc phân công và bắt đầu đã có bằng chứng độc lập. Hai chỉ số có thể có tập đủ dữ kiện khác nhau.

| Tình trạng | Cách báo |
|---|---|
| Có hai mốc đã xác minh | Khoảng chờ hoàn tất |
| Có mốc giao và xác nhận chưa bắt đầu tại mốc chốt | Tuổi chờ mở = mốc chốt − mốc giao |
| Chưa xác minh bắt đầu hay chưa | Chưa xác định |
| Chưa xác minh mốc giao | Chưa đủ dữ kiện tính chờ; không dùng mốc sao chép thay thế |
| Mốc cuối trước mốc đầu | Dữ kiện cần điều tra; không tự đổi thành 0 hoặc lấy trị tuyệt đối |

Trung bình chờ hoàn tất dùng số phiếu có khoảng chờ hoàn tất hợp lệ làm mẫu số. Báo số đó và đọc cùng tập đang mở/chưa xác định để tránh chỉ nhìn phần đã bắt đầu nhanh.

“Hoàn tất” ở đây là **khoảng chờ đã có mốc kết thúc**, không có nghĩa phiếu đã duyệt xong.

### 6.4. Bảo vệ tên chỉ số khi có chuyển lại

Ví dụ giả lập: giao đầu 09:00, người nhận sai cấp bắt đầu 09:04, giao lại 09:10, người đúng cấp bắt đầu 09:18.

- Chờ người nhận đầu: **4 phút**.
- Từ giao đầu tới đúng cấp bắt đầu: **18 phút**.
- Từ giao lại tới đúng cấp bắt đầu: **8 phút**.

Ba khoảng trả lời ba câu hỏi. Không thay chúng cho nhau mà giữ nguyên tên. Nếu mục tiêu thực sự là tới đúng cấp bắt đầu, cần thiết kế phép đo đó và giữ nguồn/mẫu số tương ứng; không sửa ngầm sau khi đã thu dữ liệu.

### 6.5. Chỉ số dẫn dắt ứng viên cho chất lượng

**Đề xuất giả lập:** theo dõi mức có bằng chứng các điều kiện tiền và chứng từ được kiểm tra đúng thứ tự trước khi chọn cấp.

Một thẻ ứng viên có thể xác định:

| Mục | Thiết kế đề xuất |
|---|---|
| Câu hỏi | Luồng chọn cấp có đi qua các điều kiện bắt buộc theo nguồn không? |
| Đối tượng | Lần xử lý đầu của các phiếu trong phạm vi đã chọn |
| Quan sát | Dấu vết tiền được kiểm tra trước; nếu hợp lệ thì xét chứng từ; chỉ chọn cấp khi đủ |
| Mức bao phủ | Có thể dùng toàn bộ nếu nguồn đủ, hoặc mẫu có quy tắc lấy mẫu rõ |
| Tử số/mẫu số | Số lần có bằng chứng tuân thủ / số lần đánh giá được; báo riêng lần không đánh giá được |
| Giả thuyết | Tuân thủ điều kiện giúp tránh định tuyến khi chưa đủ tiền/chứng từ |
| Giới hạn | Không tự chứng minh điều kiện ranh giới hay phân công thật đúng |

Nếu chỉ có một cờ “đã kiểm tra” do cùng luồng tự ghi mà không đủ chứng minh thứ tự/hành vi, cần ghi giới hạn. Không thiết kế chỉ số để chỉ thưởng việc điền cờ.

Đây có thể là chỉ số quá trình và ứng viên dẫn dắt cho một phần chất lượng. Cần kiểm chứng nó có xuất hiện đúng trước kết quả, có phản ánh thực chất và có giúp can thiệp không; chưa tuyên bố quan hệ dự báo đã được chứng minh.

### 6.6. Chỉ số dẫn dắt ứng viên cho chờ

**Đề xuất giả lập:** mức phân công có thể được người nhận đầu tiếp cận trong hàng đợi được chỉ định **trước khi họ bắt đầu xử lý**.

Trước khi đo, phải xác minh hệ có nguồn quan sát phù hợp và thống nhất cách lấy mẫu/thời điểm kiểm tra. Trong thiết kế đề xuất:

- Mẫu số là các lần phân công được kiểm tra trong phạm vi và còn chưa bắt đầu tại lúc kiểm tra.
- Tử số là các lần trong mẫu số mà công việc hiển thị/tiếp cận đúng theo căn cứ đã xác nhận.
- Báo số không kiểm tra được và số đã bắt đầu trước lần kiểm tra.
- Không chỉ kiểm tra những phiếu người dùng báo có vấn đề rồi gọi là đại diện toàn bộ.
- Không coi chưa phản hồi của người dùng là bằng chứng không thấy công việc.

Giả thuyết là khả năng tiếp cận công việc sớm có thể giúp giảm chờ. Nó chưa chứng minh người nhận có năng lực tiếp nhận, không quá tải hoặc thực sự bắt đầu sớm. Nếu cơ chế kiểm tra không đủ sớm để hành động, cần xem lại giá trị dẫn dắt.

Không đặt “trong 5 phút” hoặc một tỷ lệ mục tiêu khi chưa có nguồn. Không dùng đề xuất này như khẳng định hệ đã có chức năng và dữ liệu cần thiết.

### 6.7. Các chỉ số bảo vệ khi ưu tiên giảm chờ

| Nguy cơ tác dụng phụ | Chỉ số cần xem xét | Điểm định nghĩa cần rõ |
|---|---|---|
| Giao nhanh nhưng sai cấp | Sai cấp đầu | Cấp đầu thật, không thay bằng cấp đã sửa |
| Bỏ điều kiện trước chọn cấp | Số/tỷ lệ phiếu thiếu chứng từ hoặc tiền không hợp lệ vẫn được định tuyến | Hai miền điều kiện báo riêng, giữ phần chưa xác minh |
| Chỉ xử lý phiếu dễ | Số và tuổi chờ đang mở, xem theo nhóm có căn cứ | Không trộn vào chờ hoàn tất |
| Tăng việc chuyển/sửa lại | Số lần chuyển hoặc công việc xử lý lại nếu có nguồn | Phân biệt chuyển cần thiết và chuyển do lỗi; chưa có thì ghi chưa đo |
| Đẩy gánh nặng sang người gửi | Lần bổ sung/tiếp xúc hoặc thời gian thao tác nếu có nguồn | Không coi mọi bổ sung là lỗi; cần căn cứ đầy đủ |
| Che khó khăn ở nhóm nhỏ | Phân tích theo nhánh/đường sử dụng phù hợp | Nhóm đủ nhỏ phải báo số quan sát và giới hạn |

Tuổi chờ đang mở là chỉ số bảo vệ trước thiên lệch nhìn phần đã bắt đầu. Nó cũng có thể là tín hiệu điều phối sớm cho kết quả công việc về sau; vai trò tùy mục tiêu được nêu.

Các quy tắc tiền/chứng từ và cấp duyệt là căn cứ nghiệp vụ, không phải đại lượng được tự bù bằng tốc độ. Tình huống chưa đặt một mức vi phạm được phép. Nếu phát hiện vi phạm, ghi và xử lý theo trách nhiệm; không tuyên bố nó chấp nhận được chỉ vì KPI chờ giảm.

## 7. Tính thử bộ đo trên một tập dữ liệu tự chứa

### 7.1. Dữ liệu giả lập

Cùng ngày/cùng quy ước thời gian, mốc chốt **10:00**. Mỗi dòng là **một phiếu nghiệp vụ duy nhất**. “Đủ”, “thiếu” và “chưa xác minh” là trạng thái bằng chứng khác nhau.

| Phiếu | Tiền VND | Chứng từ | Cấp giao đầu | Giao đầu | Bằng chứng bắt đầu người nhận đầu |
|---|---:|---|---|---|---|
| M01 | 19.999.999 | Đủ | Trưởng bộ phận, đã xác minh | 09:00 | Bắt đầu 09:06 |
| M02 | 20.000.000 | Đủ | Trưởng bộ phận, đã xác minh | 09:10 | Bắt đầu 09:14 |
| M03 | 30.000.000 | Đủ | Giám đốc, đã xác minh | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| M04 | 5.000.000 | Đủ | Trưởng bộ phận, đã xác minh | 09:30 | Chưa xác minh bắt đầu |
| M05 | 25.000.000 | Thiếu | Giám đốc, đã xác minh | 09:15 | Bắt đầu 09:18 |
| M06 | 0 | Đủ | Trưởng bộ phận, đã xác minh | 09:05 | Bắt đầu 09:09 |
| M07 | 18.000.000 | Đủ | Chưa xác minh | Chưa xác minh mốc giao | Chưa xác minh |
| M08 | 20.000.000 | Chưa xác minh | Giám đốc, đã xác minh | 09:40 | Chưa xác minh |

Các mốc và cấp giao là dữ kiện giả lập để luyện tính, không phải kết quả kiểm thử thực tế. Bài chưa có quan sát cho hai chỉ số dẫn dắt ứng viên ở mục 6.5–6.6; không tự suy ra chúng từ bảng này.

### 7.2. KPI sai cấp đầu và mức bao phủ

Đã xác nhận đủ điều kiện tiền/chứng từ: **M01, M02, M03, M04, M07**, tổng **5**.

Trong nhóm đó:

- Cấp giao đầu đã xác minh: M01–M04, tổng **4**.
- Cấp giao đầu chưa xác minh: M07, tổng **1**.
- M02 đúng 20 triệu phải tới giám đốc nhưng giao đầu trưởng bộ phận: **1 sai**.
- Tỷ lệ sai cấp trên phần đủ bằng chứng: **1/4 = 25%**.
- Mức xác minh cấp đầu trong nhóm đủ điều kiện nghiệp vụ: **4/5 = 80%**; phần chưa xác minh **1/5 = 20%**.

Không báo 1/5 = 20% sai cấp bằng cách tự coi M07 là đúng. Cũng không ghi 25% là tỷ lệ đã biết của mọi phiếu, vì phần chưa xác minh còn tồn tại.

M08 chưa xác nhận chứng từ nên chưa vào nhóm đủ điều kiện nghiệp vụ. Kết quả giao giám đốc tại ngưỡng chưa chứng minh M08 đã được xử lý đúng thứ tự; cần làm rõ tiền đề.

### 7.3. KPI chờ và phần đang mở/chưa biết

Trong **5 phiếu đủ điều kiện nghiệp vụ** M01–M04/M07:

| Phiếu | Phân loại chờ | Kết quả |
|---|---|---|
| M01 | Có hai mốc xác minh | 6 phút hoàn tất |
| M02 | Có hai mốc xác minh | 4 phút hoàn tất |
| M03 | Có mốc giao, xác nhận chưa bắt đầu tại chốt | 40 phút đang mở |
| M04 | Có mốc giao nhưng chưa xác minh bắt đầu | Chưa xác định |
| M07 | Chưa xác minh mốc giao và bắt đầu | Chưa đủ dữ kiện tính chờ |

Trung bình chờ hoàn tất: **(6 + 4)/2 = 5 phút trên 2 phiếu**.

Đi cùng số trung bình:

- Có khoảng chờ hoàn tất: **2 phiếu**.
- Đang mở đã xác minh: **1 phiếu**, tuổi chờ **40 phút**.
- Chưa xác định/thiếu dữ kiện: **2 phiếu**.

Không cộng 40 vào trung bình hoàn tất, không đưa M04/M07 vào với giá trị 0. Trong tập này, chỉ **2/5** phiếu có khoảng hoàn tất để tính trung bình; đó là giới hạn quan trọng khi diễn giải.

### 7.4. Chỉ số vi phạm điều kiện và chất lượng dữ liệu

- M05: tiền hợp lệ nhưng thiếu chứng từ, vẫn được giao cấp → vi phạm điều kiện chứng từ trong mẫu.
- M06: tiền 0, vẫn được giao cấp → vi phạm kiểm tra tiền trong mẫu.
- M08: chưa xác minh chứng từ → nhóm cần bổ sung bằng chứng, không tự gộp với M05.
- Trong 7 phiếu tiền nguyên dương, trạng thái đủ/thiếu chứng từ đã xác minh ở **6/7**; M08 là **1/7** chưa xác minh.
- Trong 5 phiếu đã xác nhận đủ điều kiện nghiệp vụ, **2/5** chưa đủ dữ kiện phân loại/tính chờ như định nghĩa.

Có thể báo số vi phạm trước khi có đủ mẫu số để thiết kế một tỷ lệ ổn định. Nếu dùng tỷ lệ vi phạm chứng từ, mẫu số phải là nhóm tiền hợp lệ đã xác nhận thiếu chứng từ trong phạm vi; ở tập này chỉ có **1 phiếu**. Không dùng cả 8 phiếu làm mẫu số mà vẫn gọi là “tỷ lệ phiếu thiếu chứng từ bị định tuyến”.

Một trường hợp vi phạm vẫn có ý nghĩa điều tra; nó không cho phép ước lượng chất lượng toàn hệ thống từ mẫu nhỏ. Chưa có mức chấp nhận được cung cấp để gắn nhãn đạt/không đạt tổng thể.

### 7.5. Viết kết luận đúng giới hạn

Có thể viết:

> Trong tập giả lập, sai cấp đầu là 1/4 phiếu đủ bằng chứng, tương ứng 25%; còn 1/5 phiếu đã xác nhận đủ điều kiện nghiệp vụ chưa biết cấp giao đầu. Chờ hoàn tất trung bình là 5 phút trên 2 phiếu; 1 phiếu đang mở 40 phút và 2 phiếu chưa đủ dữ kiện chờ. Có một vi phạm chứng từ và một vi phạm tiền cần ghi riêng; một phiếu chưa xác minh chứng từ. Chưa có dữ liệu cho chỉ số dẫn dắt, mục tiêu hay SLA để kết luận toàn bộ hiệu quả đã đạt.

Không viết “chờ trung bình 5 phút, sai cấp 25%, hệ thống hoạt động tốt” mà bỏ mức bao phủ, phần đang mở và vi phạm điều kiện.

## 8. Chọn đường cơ sở, mục tiêu và cách đọc thay đổi

### 8.1. Đường cơ sở cần cùng định nghĩa và phạm vi

Ghi rõ:

- Phiên bản chỉ số và nguồn dữ liệu.
- Cách chọn nhóm/kỳ và mốc chốt.
- Số quan sát và mức xác minh.
- Phần đang mở/chưa biết.
- Cơ cấu nhóm và thay đổi vận hành liên quan.
- Bản quy tắc có hiệu lực cho đối tượng được đo.

Nếu trước đây báo thời gian từ tạo phiếu đến duyệt xong, còn sau thay đổi đo từ giao tới bắt đầu, hai số không phải một chuỗi liên tục. Cần tách hoặc tính lại theo căn cứ có thể truy được, giữ lịch sử phiên bản; không nối biểu đồ rồi gọi là cải thiện.

Nếu đường cơ sở chứa lỗi đo, việc sửa cách đo có thể làm số thay đổi mà hành vi chưa đổi. Cần nêu điều đó trong báo cáo.

### 8.2. Mục tiêu không được suy từ số mẫu thuận lợi

Mục tiêu nên gắn với giá trị cần đạt, khả năng thực hiện, tác dụng phụ, phạm vi và người quyết định theo cơ chế thực tế. Có thể cần thu đường cơ sở trước khi đề xuất mức cụ thể.

Tình huống chỉ yêu cầu đo chờ và sai cấp, chưa cho ngưỡng. Vì vậy, có thể ghi “mục tiêu định lượng: chưa xác lập”, thay vì tự đặt “chờ dưới 5 phút” hoặc “sai cấp dưới 1%”.

Một ngưỡng điều tra, một mục tiêu cải thiện và một SLA là các cam kết khác nhau. Vượt ngưỡng điều tra không tự chứng minh đã vi phạm SLA nếu chưa có SLA áp dụng.

### 8.3. Phần trăm và điểm phần trăm

**Ví dụ số học độc lập:** tỷ lệ sai được tính trên các tập so sánh phù hợp giảm từ 20% xuống 10%.

- Chênh lệch tuyệt đối: **giảm 10 điểm phần trăm**.
- Mức giảm tương đối: **(20% − 10%)/20% = 50%**.

Không gọi đó là “giảm 10%” mà không nói rõ cách hiểu. Nếu mức cơ sở bằng 0 thì không chia cho 0 để tính mức thay đổi tương đối. Các số này chỉ minh họa cách diễn đạt, không phải mục tiêu thật.

### 8.4. Cơ cấu giao dịch có thể làm số chung đẹp hơn

**Ví dụ giả lập khác**, mọi khoảng chờ trong bảng đều hoàn tất và có dữ kiện đủ. Hai nhóm G-Ngắn/G-Dài là nhóm phân loại đã xác định trước theo đặc điểm đầu vào phù hợp; chúng không phải hai cấp duyệt và không thêm quy tắc phê duyệt mới.

| Nhóm | Kỳ A: số phiếu | Kỳ A: chờ trung bình | Kỳ B: số phiếu | Kỳ B: chờ trung bình |
|---|---:|---:|---:|---:|
| G-Ngắn | 10 | 2 phút | 90 | 3 phút |
| G-Dài | 90 | 20 phút | 10 | 25 phút |

Tổng hợp có trọng số theo số phiếu:

```text
Kỳ A = (10 × 2 + 90 × 20)/100 = 18,2 phút
Kỳ B = (90 × 3 + 10 × 25)/100 = 5,2 phút
```

Số chung giảm từ 18,2 xuống 5,2 phút, trong khi **cả hai nhóm đều chờ lâu hơn**. Kỳ B có nhiều phiếu thuộc nhóm ngắn hơn. Không được kết luận mọi nhóm được cải thiện chỉ từ số chung.

Không lấy trung bình đơn giản của hai trung bình nhóm khi kích thước khác nhau. Việc phân nhóm phải có căn cứ, tránh chỉ chia sau khi đã thấy kết quả để tạo câu chuyện thuận lợi.

### 8.5. Chỉ nhìn phần hoàn tất có thể che tồn đọng

**Ví dụ giả lập độc lập:**

- Đợt A có hai khoảng chờ hoàn tất 8 và 12 phút → trung bình **10 phút**; một phiếu đang mở 60 phút.
- Đợt B có hai khoảng hoàn tất 2 và 4 phút → trung bình **3 phút**; ba phiếu đang mở 40, 50, 70 phút và một phiếu chưa xác định.

Có thể nói phần hoàn tất được quan sát ở B có trung bình thấp hơn. Chưa thể nói toàn bộ hàng đợi tốt hơn, vì trạng thái/mức bao phủ và cơ cấu khác nhau. Tuổi chờ mở không được cộng vào trung bình hoàn tất; nó cần được đọc cùng để thấy phần chưa kết thúc.

Muốn so sánh chặt hơn cần thiết kế nhóm và thời gian theo dõi phù hợp. Bài không đưa một phương pháp thống kê để tự suy kết quả toàn hệ thống từ hai tập nhỏ.

## 9. Kiểm chứng giá trị của chỉ số dẫn dắt

### 9.1. Đo sớm hơn chưa đủ để nói gây ra kết quả

Ví dụ một nhóm có nhiều người sẵn sàng nhận việc có thể vừa giữ hàng đợi rõ ràng vừa bắt đầu nhanh. Khi đó, quan hệ giữa hiển thị đúng công việc và chờ có thể chịu ảnh hưởng từ năng lực nhận việc.

Cần xem:

- Trình tự thời gian có đúng không?
- Định nghĩa và nguồn có thay đổi không?
- Nhóm nào có tín hiệu, nhóm nào không; cơ cấu có khác không?
- Tín hiệu có giúp dự báo kết quả tiếp theo trong các giai đoạn khác không?
- Khi tác động vào yếu tố dự kiến, kết quả có thay đổi phù hợp cơ chế không?
- Có yếu tố hoặc tác dụng phụ nào khác giải thích chênh lệch?

Không có một phép tương quan đơn lẻ tự chứng minh quan hệ nhân quả. Nếu cần kết luận nguyên nhân để quyết định đầu tư, thiết kế đánh giá phù hợp với bối cảnh và năng lực phân tích, có thể gồm thử nghiệm kiểm soát khi khả thi. Không gọi bảng trước/sau là thử nghiệm ngẫu nhiên.

### 9.2. Một hoạt động dễ đo có thể chỉ là chỉ số phụ

Số buổi đào tạo, số người mở tài liệu, số cảnh báo gửi hoặc số lượt bấm không tự là chỉ số dẫn dắt tốt:

- Mở tài liệu không chứng minh áp dụng đúng.
- Nhiều cảnh báo có thể là nhiễu, chưa phải phát hiện sớm tốt hơn.
- Nhiều lượt bấm có thể do người dùng gặp lỗi.
- Tự ghi cờ hoàn tất kiểm tra không chứng minh kiểm tra có hiệu lực.

Có thể giữ các số đó làm thông tin triển khai/chẩn đoán nếu có ích. Muốn dùng làm tín hiệu dẫn dắt, cần nêu cơ chế, thời điểm, cách xác minh và bằng chứng quan hệ với kết quả.

### 9.3. Khi nào cần sửa hoặc bỏ một chỉ số?

Cân nhắc khi:

- Không có hành động nào thay đổi theo kết quả.
- Chi phí thu quá lớn so với giá trị thông tin.
- Nguồn quá thiếu hoặc dễ bị làm đẹp.
- Đo sau kết quả nhưng vẫn bị gọi là tín hiệu sớm.
- Tốt lên mà kết quả cần đạt không đổi qua nhiều bối cảnh phù hợp.
- Tạo động lực né phiếu khó hoặc ghi dữ liệu hình thức.
- Trùng vai trò với chỉ số khác mà không thêm quyết định.

Không sửa công thức chỉ để tránh kết quả xấu. Đổi chỉ số cần có lý do, phiên bản và cách đọc chuỗi cũ/mới; giữ được bài học của giả thuyết không được ủng hộ.

## 10. Dùng bộ chỉ số để hành động

### 10.1. Không gộp tất cả thành một điểm bù trừ

Một điểm tổng có thể che việc chờ giảm nhưng sai cấp tăng. Trong tình huống này, quy tắc tiền/chứng từ và cấp đúng vẫn phải được giữ; tốc độ không làm vi phạm trở thành đúng.

Có thể đọc bộ chỉ số theo trình tự:

1. Dữ liệu có đủ để tin và so sánh không?
2. Kết quả chính thay đổi thế nào trong phạm vi đã biết?
3. Guardrail và các nhóm quan trọng có suy giảm không?
4. Tín hiệu dẫn dắt/chẩn đoán gợi ý điều gì cần điều tra?
5. Quyết định nào thuộc quyền hiện tại, phần nào phải trình làm rõ?

Không tự đặt công thức “1 phút chờ đổi được 1 điểm sai cấp”. Nếu có quyết định đánh đổi giữa các kết quả được phép, cần căn cứ, giới hạn và thẩm quyền thực tế; bài chưa cung cấp điều đó.

### 10.2. Một số mẫu diễn biến

| Diễn biến | Kết luận phù hợp | Việc xem xét |
|---|---|---|
| Chờ thấp hơn, sai cấp/vi phạm tăng | Có dấu hiệu đổi chất lượng lấy tốc độ trong dữ liệu đang xét | Kiểm tra hành vi, phạm vi và phương án xử lý |
| Tín hiệu dẫn dắt tốt hơn, kết quả chưa đổi | Giả thuyết chưa được xác nhận từ dữ kiện này | Xem độ trễ, mức bao phủ, yếu tố khác và giá trị tín hiệu |
| Kết quả tốt hơn, mức xác minh giảm | Chưa đủ tin thay đổi là cải thiện thật | Điều tra thiếu dữ liệu và sai lệch chọn mẫu |
| Cả kết quả/guardrail ổn hơn trong nhóm so sánh phù hợp | Có bằng chứng thuận lợi trong phạm vi | Vẫn nêu giới hạn nguyên nhân và theo dõi tiếp theo cơ chế thực tế |
| Tổng chung tốt hơn, một nhóm xấu đi | Không kết luận mọi đối tượng hưởng lợi | Xem nhóm, cơ cấu, tác động và trách nhiệm |
| Không đủ mẫu số hoặc chưa có dữ liệu | Chưa thể tính/kết luận | Bổ sung nguồn; không gắn nhãn đạt bằng số 0 |

Bảng gợi ý cách suy nghĩ, không tự ra lệnh dừng hệ thống hoặc cho triển khai. Những hành động có tác động thật cần theo trách nhiệm đã có.

### 10.3. Giao trách nhiệm cho chỉ số, không giao lỗi cho người bị đo

Cần biết ai:

- Giữ định nghĩa và phiên bản.
- Cung cấp/xác minh dữ kiện.
- Đọc diễn biến và làm rõ nguyên nhân.
- Tiếp nhận hành động nghiệp vụ/kỹ thuật.
- Quyết định thay mục tiêu hoặc phạm vi theo cơ chế thực tế.

Không quy kết người nhận làm chậm chỉ từ trung bình nhóm của họ nếu cơ cấu, tải và dữ kiện chưa tương đương. Không dùng một KPI chưa đủ bằng chứng làm căn cứ thưởng/phạt cá nhân.

### 10.4. Chu kỳ đọc số gắn với cơ hội hành động

Thu nhanh không tự có ích nếu dữ liệu chưa tới đủ hoặc không có người phản ứng. Thu quá thưa có thể bỏ lỡ tác động. Cần chọn nhịp thu, mốc chốt và nhịp xem theo công việc thực tế.

Bài không đặt chu kỳ ngày/tuần hoặc ngưỡng cảnh báo. Khi xác định, cần biết:

- Kết quả cần bao lâu mới quan sát được?
- Tín hiệu dẫn dắt còn kịp can thiệp trong khoảng nào?
- Dữ liệu tới trễ bao nhiêu và có biết phần chưa đủ không?
- Ai giữ việc khi chỉ số có diễn biến cần điều tra?
- Hành động nào được phép và bằng chứng nào cần thêm?

## 11. Áp dụng vào các tình huống độc lập

### 11.1. Hoàn tiền: số truyền không phải giá trị nghiệp vụ

Dữ kiện riêng:

- Đơn **900.000 đồng**.
- Hai yêu cầu hoàn nghiệp vụ riêng **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai truyền hai lần.

Kết quả cần bảo vệ là tổng hoàn duy nhất **500.000 đồng**, còn **400.000 đồng**. Một lần truyền lại không tạo khoản thứ ba.

Bộ đo đề xuất cần được thiết kế theo cơ chế thật:

| Vai trò | Ứng viên/câu hỏi | Giới hạn |
|---|---|---|
| Kết quả | Yêu cầu hoàn được thực hiện đúng tác động và đối soát đúng tổng | Một đơn không đủ để ước lượng hiệu quả toàn quy trình |
| Dẫn dắt ứng viên | Trạng thái/nhận diện ý định được xác minh trước tiếp tục xử lý | Chưa có khóa hay hợp đồng thử lại; cần làm rõ |
| Guardrail | Tác động trùng hoặc yêu cầu mới hợp lệ bị gộp/bỏ | Không chỉ đếm lần truyền trùng |
| Chất lượng dữ liệu | Yêu cầu chưa xác minh tác động hoặc không nối được nguồn | Chưa biết không tự là thất bại |

Nếu KPI là tỷ lệ xử lý thành công, không dùng ba lần truyền làm ba yêu cầu rồi tính số thành công trên đó. Ngược lại, cũng không lấy số tiền khác nhau làm định danh yêu cầu: hai yêu cầu mới có thể cùng số tiền.

SUM(DISTINCT số tiền) có thể tình cờ cho 500.000 trong mẫu nhưng không chứng minh quy tắc nhận diện đúng. Cần nguồn xác minh tác động phù hợp; màn hình tổng đúng chưa tự chứng minh không có khoản hoàn trùng ở một bên khác.

Không mượn khóa giao hàng để điền khoảng thiếu của hoàn tiền.

### 11.2. Giao hàng: tách nhận, áp dụng và tác động

Dữ kiện riêng: sự kiện API có thể **sai thứ tự, gửi trùng hoặc thất lạc**, đối soát theo **mã vận đơn + mã sự kiện**.

Một bộ đo cần tách:

- Số lần tiếp nhận.
- Sự kiện duy nhất theo khóa ghép.
- Sự kiện đã áp dụng/đang chờ/chưa xác minh theo cơ chế thực tế.
- Tác động trùng nếu có.
- Khóa thiếu trong phạm vi đối soát đã được xác nhận.

Không coi mọi lần truyền trùng là thất bại nghiệp vụ; có thể cơ chế đã xử lý đúng. Guardrail cần nhìn tác động của trùng và việc không gộp nhầm sự kiện mới.

Không tự chọn sự kiện tới sau làm trạng thái cuối: chưa có quy tắc thứ tự/trạng thái. Một sự kiện chưa thấy ở đích không tự là chưa xảy ra. “Tỷ lệ mất sự kiện” chỉ có nghĩa khi có tập nguồn kỳ vọng, khóa, mốc bao phủ và cách xác minh phù hợp; nếu chưa đủ, gọi đúng là nhóm chưa đối soát được.

Một ứng viên dẫn dắt như số khóa chưa khớp đang chờ xử lý chỉ giúp can thiệp khi phạm vi, tuổi và trách nhiệm đã rõ. Nó chưa tự dự báo trạng thái giao hàng cuối.

### 11.3. Hai CRM: điểm Fit-Gap không phải KPI vận hành

Fit-Gap so sánh **hai phương án CRM**. Điểm phù hợp hỗ trợ lựa chọn theo tiêu chí và căn cứ của bài tương ứng; nó không tự chứng minh người dùng làm việc nhanh hoặc chất lượng dữ liệu tốt sau triển khai.

Nếu có một phương án được triển khai theo giả định học tập, cần thiết kế kết quả vận hành riêng, ví dụ gắn với công việc người dùng thực sự hoàn thành, dữ liệu và tác dụng phụ. Chưa có hồ sơ, mục tiêu hoặc quyết định chọn trong dữ kiện này; không tự xếp hạng hai CRM hoặc bịa tỷ lệ cải thiện.

Số tài khoản tạo hoặc số lần đăng nhập có thể là thông tin sử dụng, chưa đủ gọi giá trị kinh doanh hay dẫn dắt được chứng minh.

### 11.4. Ba hồ sơ nhà cung cấp: điều kiện không bị bù bằng điểm

Bài lựa chọn nhà cung cấp có **ba hồ sơ độc lập với hai CRM**. Bên **chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm** trong phạm vi đang xét.

Nếu theo dõi công việc lựa chọn:

- Hoàn thành nhanh nhiều hồ sơ không được bù việc chấm hồ sơ chưa đủ điều kiện.
- “Tỷ lệ hồ sơ được chấm” cao chưa tự là thành công nếu một số hồ sơ lẽ ra chưa được vào chấm.
- Cần phân biệt chưa có bằng chứng, đã xác nhận không đạt và đã chứng minh đủ.
- Nếu được phép bổ sung, cần xác minh hoàn tất trước chấm theo cơ chế có nguồn.

Một chỉ số bảo vệ có thể xem số hồ sơ bị đưa vào chấm khi chưa chứng minh đủ điều kiện, với định nghĩa và bằng chứng rõ. Không đặt mục tiêu phải chấm cả ba. Không cộng hai CRM thành năm hồ sơ để tính một tỷ lệ lựa chọn chung.

## 12. Sai lầm thiết kế thường gặp

| Sai lầm | Vấn đề | Cách sửa |
|---|---|---|
| Đặt chỉ số từ dữ liệu sẵn có rồi tự gọi là giá trị | Thiếu nối với mục tiêu/quyết định | Bắt đầu từ công việc và kết quả cần đạt |
| Mọi hoạt động sớm đều gọi dẫn dắt | Chưa có cơ chế/thời gian/bằng chứng dự báo | Ghi là ứng viên, kiểm chứng quan hệ |
| Chỉ đo tốc độ | Có thể bỏ quy tắc hoặc phiếu khó | Đọc cùng chất lượng, việc đang mở và tác dụng phụ |
| Chỉ đo phần hoàn tất | Bỏ tồn đọng khỏi câu chuyện | Báo phần đang mở và chưa xác định |
| Đổi mẫu số để số đẹp hơn | Không còn so cùng khái niệm | Giữ hợp đồng đo và ghi phiên bản thay đổi |
| Đếm dòng kỹ thuật làm giao dịch | Trùng do bản sao/lần truyền/phép nối | Xác định đơn vị và khóa phù hợp |
| Gán thiếu mốc bằng 0 | Tạo dữ kiện giả | Giữ trạng thái chưa biết và mức bao phủ |
| Ghi đè sai cấp đầu bằng cấp đã sửa | Xóa tác động đã xảy ra | Giữ lịch sử và phép đo riêng |
| Coi trung bình chung đại diện mọi nhóm | Che cơ cấu và khác biệt nhóm | Phân tích nhóm có căn cứ, giữ số quan sát |
| Đặt mục tiêu từ một mẫu nhỏ thuận lợi | Không có căn cứ giá trị/khả năng | Thu đường cơ sở và trình mục tiêu phù hợp |
| Tất cả chỉ số tốt hơn thì khẳng định nguyên nhân | Quan sát chưa chứng minh quan hệ nhân quả | Nêu giới hạn, thiết kế đánh giá khi cần |
| Không ai thay quyết định theo số | Chi phí đo không tạo hành động | Gắn chỉ số với người dùng và công việc cụ thể |

## 13. Bài tập thực hành

Các dữ kiện dưới đây là giả lập, độc lập khi được ghi riêng. Hãy làm trước khi đọc mục 14.

### Bài 1. Thiết kế bộ đo tối thiểu

Một nhóm muốn giảm chờ trong luồng phê duyệt mà vẫn giữ đúng tiền/chứng từ và đúng cấp. Quy tắc nguồn là tiền nguyên dương kiểm tra trước; hợp lệ nhưng thiếu chứng từ trả bổ sung trước chọn cấp; đủ điều kiện thì dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc.

Nhóm đang đề xuất chỉ theo dõi “số phiếu đã xử lý” và “số lần mở hướng dẫn”.

Hãy:

1. Nêu hai điểm còn thiếu của đề xuất.
2. Chọn một chỉ số kết quả, một dẫn dắt ứng viên, hai chỉ số kiểm soát tác dụng phụ và một chỉ số chất lượng dữ liệu.
3. Viết thẻ rút gọn cho chỉ số kết quả: đối tượng, mốc/tử số-mẫu số, nguồn và cách xử lý chưa biết.
4. Nêu cơ chế và điều chưa chứng minh của chỉ số dẫn dắt.
5. Giải thích vì sao chưa được tự gắn SLA hoặc mục tiêu số.

### Bài 2. Tính từ bảng M01–M08

Dùng bảng và định nghĩa ở mục 7, không có thêm phiếu hay sự kiện.

Hãy tính và giải thích:

1. Tập đã xác nhận đủ điều kiện nghiệp vụ và tập đủ bằng chứng tính sai cấp đầu.
2. Tử số/mẫu số, tỷ lệ sai cấp đầu và mức xác minh cấp đầu.
3. Trung bình chờ hoàn tất, số hoàn tất, số đang mở/tuổi mở và số chưa đủ dữ kiện.
4. Cách báo M05/M06/M08.
5. Nếu người báo cáo loại M02 vì đã chuyển đúng, gán M04 bằng 0 và coi M07 đúng cấp, số liệu có giữ hợp đồng đo không?
6. Có tính được hai chỉ số dẫn dắt ứng viên từ bảng này không?

### Bài 3. Một chỉ số quá trình chưa tự là dẫn dắt đã chứng minh

**Tập đánh giá giả lập độc lập:** chọn 6 lần xử lý đầu theo phạm vi đã nêu trước khi quan sát kết quả. Trong đó:

- 4 lần có bằng chứng đủ để đánh giá thứ tự kiểm tra tiền/chứng từ/chọn cấp.
- 3 trong 4 lần tuân thủ.
- 1 trong 4 lần tiền hợp lệ thiếu chứng từ nhưng vẫn chọn cấp.
- 2 lần còn lại không đủ dấu vết để đánh giá.

Chưa có dữ liệu về kết quả tương lai hoặc thời gian chờ. Nhóm đề xuất báo “đạt 100% dẫn dắt vì cả 6 đều có cờ đã kiểm tra”.

Hãy:

1. Tính tỷ lệ tuân thủ trên phần đánh giá được và mức bao phủ.
2. Nêu cách báo hai lần chưa đánh giá được.
3. Giải thích vì sao cờ đã kiểm tra không thay kết quả đánh giá thực chất.
4. Nêu điều cần thêm trước khi gọi nó là dẫn dắt có giá trị cho kết quả cụ thể.
5. Có được kết luận thời gian chờ đã giảm không?

### Bài 4. Số chung giảm nhưng từng nhóm xấu hơn

Dùng bảng G-Ngắn/G-Dài ở mục 8.4:

- Kỳ A: 10 phiếu chờ trung bình 2 phút; 90 phiếu chờ trung bình 20 phút.
- Kỳ B: 90 phiếu chờ trung bình 3 phút; 10 phiếu chờ trung bình 25 phút.

Mọi khoảng trong tập này hoàn tất và đủ bằng chứng; đây là dữ liệu độc lập với M01–M08.

Hãy tính trung bình toàn kỳ và viết kết luận không che thay đổi cơ cấu. Nếu ai lấy (2 + 20)/2 và (3 + 25)/2 làm hai số chung thì sai ở đâu? Nêu một thông tin cần báo cùng số chung.

### Bài 5. Xác định vai trò trong bốn ca độc lập

**a. Hoàn tiền:** đơn 900.000 đồng; hai yêu cầu riêng 300.000 và 200.000 đồng; yêu cầu thứ hai truyền hai lần. Hãy nêu kết quả duy nhất, đơn vị đếm không được nhầm và một guardrail bảo vệ khỏi tác dụng phụ của việc khử trùng.

**b. Giao hàng:** nguồn đối soát có (VA, E1), (VA, E2), (VB, E1). Đích có hai bản cùng nội dung của (VA, E1) và một bản (VB, E1). Bài tập xác nhận phạm vi chuyển phải bao phủ cả ba khóa. Hãy nêu số khóa duy nhất tại đích, khóa thiếu và điều chưa thể kết luận về trạng thái cuối.

**c. CRM:** hai phương án Fit-Gap chưa có quyết định triển khai. Có thể dùng số phương án được chấm để tuyên bố KPI vận hành tốt lên không? Vì sao?

**d. Nhà cung cấp:** ba hồ sơ riêng, hai hồ sơ chứng minh đủ điều kiện; hồ sơ còn lại chưa chứng minh đủ nhưng đã bị đưa vào chấm. Người báo cáo coi “3/3 được chấm” là thành công. Hãy nêu vấn đề và cách ghi một chỉ số bảo vệ có căn cứ.

## 14. Gợi ý tự đối chiếu

### Bài 1

Hai thiếu sót chính:

- Số phiếu đã xử lý chưa cho biết chờ, đúng cấp, đúng điều kiện hoặc công việc đang tồn.
- Số lần mở hướng dẫn chưa chứng minh áp dụng đúng hay tạo kết quả tốt hơn; chưa đủ để gọi dẫn dắt.

Một bộ đo có thể đề xuất:

| Vai trò | Lựa chọn minh họa |
|---|---|
| Kết quả | Chờ tới người nhận đầu bắt đầu, kèm số khoảng hoàn tất |
| Dẫn dắt ứng viên | Khả năng tiếp cận đúng công việc trước lúc bắt đầu, nếu có nguồn kiểm chứng |
| Guardrail 1 | Sai cấp đầu |
| Guardrail 2 | Vi phạm điều kiện tiền/chứng từ, báo theo miền riêng |
| Chất lượng dữ liệu | Mức đủ dữ kiện phân loại/tính chờ; tách chưa biết bắt đầu và thiếu mốc giao |

Cần đọc thêm phần chờ đang mở để tránh chỉ nhìn phần hoàn tất. Việc chọn KPI chính hay đồng KPI tùy mục tiêu và trách nhiệm thực tế, không có đúng một danh sách bắt buộc.

Thẻ rút gọn cho chờ có thể là: phiếu đã xác nhận tiền nguyên dương và đủ chứng từ trong phạm vi/kỳ đã định nghĩa; mốc đầu phân công lần đầu, mốc cuối người nhận đầu bắt đầu; nguồn là bằng chứng nghiệp vụ phù hợp và định danh phiếu, chưa phải giờ sao chép; thiếu mốc hoặc chưa rõ bắt đầu giữ thành trạng thái chưa biết, đã xác nhận chưa bắt đầu báo tuổi mở riêng. Trung bình chỉ tính trên khoảng hoàn tất hợp lệ, kèm số quan sát.

Cơ chế giả thuyết của khả năng tiếp cận công việc là người nhận có thể biết/tới công việc sớm hơn để bắt đầu. Chưa chứng minh có quan hệ dự báo, nhân quả hoặc dữ liệu đủ sớm; tải và khả năng nhận việc còn có thể tác động.

Dữ kiện chưa cung cấp SLA, mức chất lượng được chấp nhận, mục tiêu hay thẩm quyền quyết định. Thiết kế phép đo trước được; gắn mức đạt phải có căn cứ tiếp theo.

### Bài 2

**Tập và sai cấp:**

- Đủ điều kiện nghiệp vụ: M01, M02, M03, M04, M07 → **5**.
- Có cấp đầu đã xác minh trong nhóm này: M01–M04 → **4**.
- Sai cấp đầu: M02 → **1/4 = 25%** trên phần đủ bằng chứng.
- Mức xác minh cấp đầu: **4/5 = 80%**; chưa xác minh **1/5 = 20%**.

**Chờ:**

- M01: 6 phút; M02: 4 phút.
- Trung bình: **5 phút trên 2 khoảng hoàn tất**.
- M03: đang mở **40 phút** tại chốt.
- M04: có mốc giao, chưa xác minh bắt đầu.
- M07: chưa xác minh mốc giao và bắt đầu.
- Tổng nhóm đủ điều kiện: **2 hoàn tất, 1 mở đã xác minh, 2 chưa đủ dữ kiện**.

**Điều kiện và chất lượng dữ liệu:**

- M05: vi phạm chứng từ, báo riêng.
- M06: vi phạm kiểm tra tiền, báo riêng.
- M08: chưa xác minh chứng từ; không tự đưa vào đủ hoặc thiếu.
- Trạng thái chứng từ đã xác minh trong nhóm tiền nguyên dương: **6/7**, chưa xác minh **1/7**.

Loại M02, gán M04 bằng 0 hoặc coi M07 đúng đều đổi ý nghĩa hợp đồng đo. Không tính được các chỉ số dẫn dắt ở mục 6.5–6.6 vì bảng không cho dấu vết thứ tự kiểm tra hoặc quan sát hàng đợi trước bắt đầu.

### Bài 3

- Tuân thủ trên phần đánh giá được: **3/4 = 75%**.
- Mức bao phủ đánh giá: **4/6**, tương đương khoảng **66,7%**.
- Chưa đánh giá được: **2/6**, khoảng **33,3%**.
- Có **1 lần vi phạm** trong phần đánh giá được.

Hai lần thiếu dấu vết không được coi là tuân thủ, cũng chưa có căn cứ gọi là không tuân thủ. Báo số lượng và lý do thiếu nếu có; không giấu bằng cách bỏ khỏi thông tin mức bao phủ.

Cờ “đã kiểm tra” không thay bằng chứng thứ tự và hành vi. Tập đã có một trường hợp được đánh giá là vi phạm, nên báo 100% sẽ trái quan sát.

Muốn đánh giá giá trị dẫn dắt cần xác định kết quả cụ thể mà chỉ số được kỳ vọng hỗ trợ, chứng minh thời điểm trước kết quả, kiểm tra cơ chế và quan hệ trên dữ liệu phù hợp qua thời gian/nhóm. Cần xem tín hiệu có giúp hành động và không chỉ là thao tác ghi cờ.

Chưa có dữ liệu chờ hoặc kết quả tương lai nên không kết luận chờ đã giảm, càng không kết luận chính sự tuân thủ gây ra cải thiện.

### Bài 4

```text
Kỳ A: (10 × 2 + 90 × 20)/100 = 18,2 phút
Kỳ B: (90 × 3 + 10 × 25)/100 = 5,2 phút
```

Kết luận phù hợp:

> Trung bình chung của các khoảng hoàn tất trong mẫu thấp hơn ở kỳ B, nhưng mỗi nhóm đều có thời gian chờ trung bình cao hơn. Cơ cấu kỳ B chuyển mạnh sang nhóm chờ ngắn, nên không dùng số chung để nói từng nhóm được cải thiện.

Lấy trung bình đơn giản của hai trung bình nhóm cho mỗi nhóm trọng số bằng nhau dù một nhóm có 10, nhóm kia 90 phiếu. Nó không trả lời trung bình theo phiếu của toàn tập.

Cần báo số phiếu và trung bình từng nhóm, hoặc cơ cấu nhóm tương ứng. Việc nhóm nào tăng/giảm và điều đó có do thay đổi đang xét hay không vẫn cần điều tra; số học không tự chứng minh nguyên nhân.

### Bài 5

**a. Hoàn tiền**

Hai yêu cầu nghiệp vụ riêng tạo tổng duy nhất **300.000 + 200.000 = 500.000 đồng**, còn **900.000 − 500.000 = 400.000 đồng**.

Không nhầm lần truyền với yêu cầu nghiệp vụ hoặc tác động hoàn thật. Guardrail cần cân nhắc là **yêu cầu mới hợp lệ bị gộp/bỏ khi khử trùng**, bên cạnh tác động trùng. Không khử trùng chỉ bằng số tiền; hai yêu cầu mới có thể cùng giá trị. Khóa kỹ thuật và nguồn đối chiếu tác động còn cần xác nhận.

**b. Giao hàng**

Đích có **2 khóa duy nhất**: (VA, E1) và (VB, E1). Bản truyền lại cùng nội dung của (VA, E1) không thêm khóa mới. Thiếu **(VA, E2)** trong phạm vi đã xác nhận phải bao phủ.

Không gộp hai vận đơn theo E1. Chưa có quy tắc thứ tự/trạng thái; các mã E1/E2 không tự được định nghĩa là số thứ tự. Không suy trạng thái cuối hoặc gọi sự kiện chưa xảy ra vì nó chưa thấy ở đích.

**c. CRM**

Không. Hai phương án được chấm là đầu ra của so sánh Fit-Gap, chưa chứng minh phương án đã được triển khai hoặc công việc người dùng được cải thiện. Cần mục tiêu, phạm vi và dữ liệu vận hành riêng. Không tự chọn một CRM theo tên/điểm chưa được cung cấp.

**d. Nhà cung cấp**

Việc chấm hồ sơ chưa chứng minh đủ điều kiện trái quy tắc sàng lọc. “3/3 được chấm” không phải thành công cần tối ưu trong tình huống này.

Có thể ghi **1 hồ sơ đã bị đưa vào chấm khi chưa chứng minh đủ điều kiện**, kèm hồ sơ, phiên bản bằng chứng và căn cứ. Nếu thiết kế tỷ lệ trên tập đã chấm trong bài, có thể báo **1/3** không đáp ứng điều kiện vào chấm; phải giữ định nghĩa đó, không nhầm với tỷ lệ đủ điều kiện của mọi hồ sơ trong tương lai. Bài chưa có ngưỡng chấp nhận; điểm cao không bù điều kiện.

## 15. Checklist thiết kế bộ chỉ số

- [ ] Mục tiêu và quyết định cần hỗ trợ được diễn đạt rõ?
- [ ] Đơn vị đếm là đối tượng nghiệp vụ hay lần kỹ thuật đã được xác định?
- [ ] KPI được chọn vì vai trò quan trọng, thay vì chỉ vì dữ liệu dễ lấy?
- [ ] Chỉ số kết quả gắn với giá trị/công việc cần cải thiện?
- [ ] Chỉ số dẫn dắt có cơ chế, mốc trước kết quả và cách kiểm chứng giả thuyết?
- [ ] Số đo quá trình chưa bị gọi thành dẫn dắt đã chứng minh?
- [ ] Guardrail phản ánh tác dụng phụ có thể xảy ra?
- [ ] Quy tắc bắt buộc không bị bù bằng tốc độ hoặc điểm tổng?
- [ ] Tử số, mẫu số hoặc hai mốc thời gian có định nghĩa?
- [ ] Bao gồm/loại trừ và phần không đủ điều kiện được báo rõ?
- [ ] Nguồn, khóa nối, phiên bản đầu vào và lịch sử có căn cứ?
- [ ] Bản sao/lần truyền/phép nối không gây đếm đôi?
- [ ] Chưa biết, chưa bắt đầu và không có dữ liệu được tách?
- [ ] Mẫu số 0 không bị ghi thành tỷ lệ 0%?
- [ ] Chờ hoàn tất, tuổi mở và chưa xác định được đọc cùng?
- [ ] Sai cấp đầu còn được giữ sau chuyển lại?
- [ ] Đường cơ sở dùng định nghĩa và phạm vi so sánh được?
- [ ] Số chung được xem cùng cơ cấu và các nhóm phù hợp?
- [ ] Mục tiêu/ngưỡng/SLA có nguồn hoặc được ghi chưa xác lập?
- [ ] Người giữ định nghĩa, dữ liệu và hành động đã được xác định?
- [ ] Đổi chỉ số có lý do, phiên bản và cách đọc lịch sử?
- [ ] Kết luận mô tả không bị biến thành khẳng định nhân quả vượt bằng chứng?

Checklist hỗ trợ chuẩn bị; nó không tự tạo mục tiêu, tiêu chuẩn nghiệm thu hoặc quyền điều chỉnh vận hành thật.

## Tài liệu tham khảo

- [IHI — Establishing Measures](https://www.ihi.org/library/model-for-improvement/establishing-measures): tham khảo cách kết hợp số đo kết quả, quá trình và cân bằng.
- [Microsoft Research — Patterns of Trustworthy Experimentation: During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/): tham khảo sự phân biệt mục tiêu kết quả, guardrail và chất lượng dữ liệu trong đánh giá thử nghiệm.
- [GOV.UK Service Manual — Define what success looks like and publish performance data](https://www.gov.uk/service-manual/service-standard/point-10-define-success-publish-performance-data): tham khảo việc gắn số đo với thành công của dịch vụ và hiểu biết từ người dùng.
- Quy tắc tiền/chứng từ, số liệu hoàn tiền, hai CRM, ba hồ sơ nhà cung cấp và khóa đối soát giao hàng là dữ kiện học tập được cung cấp cho module. Mã, tập số liệu, giả thuyết và phép thiết kế bổ sung trong bài là giả lập; không phải chính sách, mục tiêu hay bằng chứng vận hành thật.
