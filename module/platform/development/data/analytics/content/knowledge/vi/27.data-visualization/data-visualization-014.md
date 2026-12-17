# Kiểm tra biểu đồ với người đọc theo đúng quyết định cần hỗ trợ

Một biểu đồ có màu sắc hài hòa, nhãn rõ và số liệu chính xác vẫn có thể **không giúp người đọc ra quyết định đúng**. Ví dụ, trưởng nhóm vận hành cần biết **nơi có nhiều yêu cầu thuê xác nhận trễ nhất** để ưu tiên kiểm tra tải công việc. Dashboard lại chỉ xếp hạng **tỷ lệ trễ**, khiến người đọc chọn nhầm nơi có tỷ lệ cao nhưng lượng hồ sơ ít. Biểu đồ không sai phép tính; nó sai ở **mức phù hợp với quyết định cần hỗ trợ**.

Bài học thuộc chương **Trực quan hóa dữ liệu** của module **DATA_ANALYTICS**. Trong module này, nhà phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Một phần không thể thiếu của quy trình ấy là **kiểm tra biểu đồ với chính người sẽ sử dụng thông tin**, thay vì chỉ kiểm tra cú pháp mã, vẻ đẹp hay việc biểu đồ hiển thị được trên màn hình.

Bài viết hướng dẫn **decision-oriented chart testing**: xác định nhiệm vụ thực của người đọc; thử họ có hiểu đúng tử số, mẫu số, so sánh, độ bất định và điều kiện hành động hay không; quan sát lỗi trong ngữ cảnh sử dụng; đo kết quả; rồi sửa thiết kế dựa trên bằng chứng. Các dữ liệu và người tham gia trong ví dụ đều **giả định cho mục đích học tập**, không đại diện cho kết quả thật của tổ chức.

**Thông điệp chính:** “Người đọc thích biểu đồ này” không tương đương “người đọc hiểu đúng và chọn hành động có căn cứ”. Cần đánh giá **mức độ hoàn thành quyết định**, không chỉ mức độ hài lòng với hình thức.

## Mục tiêu học tập

Sau bài, người học có thể:

1. Viết **decision contract** gồm người đọc, câu hỏi, hành động, ràng buộc, thời điểm và điều kiện **không đủ dữ liệu để quyết định**.
2. Chuyển mục tiêu kinh doanh thành **nhiệm vụ đọc biểu đồ** có câu trả lời/tiêu chí chấm độc lập với thiết kế.
3. Chọn loại biểu đồ, thang đo, thứ tự, chú giải, nhãn, cách trình bày mẫu số và độ bất định phù hợp tác vụ.
4. Phân biệt **kiểm tra đúng số liệu**, **kiểm tra khả năng sử dụng**, **kiểm tra hiểu đúng** và **đánh giá chất lượng quyết định**.
5. Thiết kế buổi thử với người đọc thật bằng **think-aloud, nhiệm vụ tình huống, phỏng vấn sau nhiệm vụ** và ghi nhận quan sát không gợi ý.
6. Đặt thước đo như **tỷ lệ quyết định đúng, thời gian hoàn thành, mức tự tin, chất lượng lập luận, khả năng phát hiện điều kiện thiếu**.
7. So sánh hai phiên bản biểu đồ một cách hạn chế thiên lệch, phân biệt thử nghiệm khám phá nhỏ với kiểm định xác nhận.
8. Phát hiện sai lệch do **tử số/mẫu số, trung bình không trọng số, trục, màu sắc, công cụ tương tác, thiếu dữ liệu, chọn mẫu và độ bất định**.
9. Tạo biểu đồ kiểm chứng bằng **Python hoặc R**, phân tích dữ liệu đọc hiểu và viết biên bản cải tiến có thể tái lập.
10. Kết luận rõ **biểu đồ dùng được cho ai, cho quyết định nào và còn giới hạn gì**.

## 1. Bắt đầu từ quyết định, không bắt đầu từ loại biểu đồ

Câu “hãy làm dashboard cho tỷ lệ xử lý yêu cầu” chưa cho biết biểu đồ nào là phù hợp. Phải hỏi **người đọc cần làm gì sau khi xem**.

Các nhiệm vụ khác nhau có thể dùng cùng bộ dữ liệu nhưng cần cách hiển thị khác nhau:

| Người đọc | Quyết định cần hỗ trợ | Bằng chứng bắt buộc | Biểu đồ/giao diện có thể phù hợp |
| --- | --- | --- | --- |
| Trưởng nhóm vận hành | Nơi nào có **nhiều hồ sơ đang trễ** để bố trí lực lượng kiểm tra? | **Số hồ sơ trễ**, thời điểm chốt, khả năng tiếp nhận | Bar chart xếp theo **count**, kèm tỷ lệ, mẫu số và ngày |
| Quản lý chất lượng | Nơi nào có **rủi ro trễ cao nhất trên mỗi yêu cầu**? | **Tỷ lệ trễ**, mẫu số, ngưỡng và độ bất định | Dot/bar plot tỷ lệ, chỉ rõ n và ngưỡng |
| Nhóm sản phẩm | Phiên bản B có cải thiện xác nhận đúng hạn so A không? | Chênh B−A, CI, đơn vị randomization, guardrails | Effect plot có CI và đối chứng |
| Nhân viên hỗ trợ | Hồ sơ nào cần xử lý **ngay hôm nay**? | Mã hồ sơ, mức ưu tiên, SLA, hạn xử lý, trạng thái hiện tại | **Bảng có lọc/hành động** có thể tốt hơn chart |
| Ban lãnh đạo | Tình hình có xấu đi theo tháng không? | Xu hướng, nền so sánh, thay đổi định nghĩa, tác động mùa vụ | Line chart theo kỳ, cùng chú giải và ghi chú |

Một bảng có khả năng lọc có thể hiệu quả hơn biểu đồ với tác vụ **tra cứu hồ sơ**; một biểu đồ tỷ lệ rất đẹp có thể làm sai quyết định ưu tiên theo **khối lượng tuyệt đối**.

### 1.1. Decision contract: câu hỏi, hành động và hậu quả

Trước khi thiết kế, ghi ít nhất:

- **Ai ra quyết định?** Vai trò, kiến thức số liệu, kinh nghiệm nghiệp vụ, thiết bị thường dùng.
- **Quyết định gì?** Chọn vùng ưu tiên, bật/tắt tính năng, phân phối ngân sách, điều tra nguyên nhân hay chỉ theo dõi.
- **Cần ra quyết định khi nào?** Trong họp 5 phút, đầu ca trực, cuối tuần hay khi có sự cố.
- **Tiêu chí thành công?** Tối đa số hồ sơ được xử lý, giảm tỷ lệ trễ, giữ công bằng giữa khu vực hay tránh vượt năng lực?
- **Có những ràng buộc nào?** Quyền truy cập, SLA, chi phí, mức ảnh hưởng và độ trưởng thành dữ liệu.
- **Ngưỡng nào dẫn tới hành động?** Tỷ lệ trễ >25%, số hồ sơ trễ >200, CI vượt ngưỡng hay tín hiệu an toàn.
- **Trường hợp nào phải nói “chưa đủ thông tin”?** Chưa biết năng suất can thiệp, thiếu nguồn lực, thiếu mẫu số, dữ liệu chưa chốt.
- **Hành động sau khi đọc là gì?** Giao nhóm kiểm tra, mở phân tích nguyên nhân, yêu cầu dữ liệu bổ sung hoặc dừng triển khai.

**Không lấy “người xem thấy dễ hiểu” làm định nghĩa thành công thay cho quyết định.** Cảm nhận dễ hiểu có ích để chẩn đoán, nhưng phải kiểm tra được hành động có đúng mục tiêu đã nêu không.

### 1.2. Ba cấp độ kiểm tra cần tách riêng

| Cấp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Data correctness** | Số trên chart có đúng bảng nguồn và quy tắc KPI? | 90/300 = 30%, không bị nhân dòng bởi JOIN |
| **Reading comprehension** | Người đọc có diễn giải đúng nhãn, tỷ lệ, số lượng và phạm vi? | “30% là 90 trong 300 yêu cầu, không phải 30 hồ sơ” |
| **Decision quality** | Với mục tiêu và ràng buộc đã nêu, người đọc chọn hành động có căn cứ? | Chọn đúng vùng có **count** cao nhất khi nhiệm vụ là ưu tiên theo lượng hồ sơ |

Một chart có thể đạt cấp 1 nhưng trượt cấp 2/3. Đánh giá phải bao phủ **cả ba**, không chỉ chạy unit test cho dữ liệu.

## 2. Tình huống xuyên suốt: tỷ lệ trễ khác số hồ sơ trễ

*Dữ liệu hoàn toàn giả định.* Ba khu vực có số yêu cầu thuê hợp lệ đã **đủ cửa sổ xác nhận 24 giờ**, ghi từ nguồn nghiệp vụ giống nhau. Mỗi yêu cầu được tính **một lần** và thuộc đúng một khu vực theo định nghĩa đã chốt.

| Khu vực | Yêu cầu đủ điều kiện \(n\) | Yêu cầu xác nhận trễ \(k\) | Tỷ lệ trễ \(k/n\) |
| --- | ---: | ---: | ---: |
| **Bắc** | **300** | **90** | **30%** |
| **Trung** | **800** | **160** | **20%** |
| **Nam** | **1.500** | **270** | **18%** |
| **Tổng** | **2.600** | **520** | **20%** |

Tỷ lệ tổng toàn bộ yêu cầu:

\[
r_{\mathrm{all}}=\frac{90+160+270}{300+800+1.500}
=\frac{520}{2.600}=\boxed{20\%}.
\]

**Không lấy trung bình không trọng số của ba tỷ lệ** \((30+20+18)/3\approx22{,}67\%\) rồi gọi đó là tỷ lệ của toàn bộ yêu cầu. Các vùng có mẫu số khác nhau; trung bình đúng cho toàn bộ hồ sơ phải **trọng số theo số yêu cầu**.

### 2.1. Hai nhiệm vụ, hai đáp án khác nhau

**Nhiệm vụ A — Rủi ro theo tỷ lệ:** “Nơi nào có **tỷ lệ** yêu cầu xác nhận trễ cao nhất?” Đáp án từ bảng: **Bắc, 30% (90/300)**.

**Nhiệm vụ B — Khối lượng trễ:** “Nơi nào có **số yêu cầu trễ tuyệt đối** lớn nhất?” Đáp án từ bảng: **Nam, 270 hồ sơ (270/1.500 = 18%)**.

Cả hai đáp án đều đúng cho **câu hỏi riêng**. Nếu người dùng cần ưu tiên xử lý **số lượng hồ sơ trễ hiện có**, một biểu đồ chỉ xếp theo tỷ lệ dễ khiến họ nhầm **Bắc** với **Nam**.

### 2.2. Tác vụ thứ ba: khi chart chưa đủ để quyết định

**Nhiệm vụ C — Tác động của một nhóm tăng cường:** “Nếu chỉ được cấp thêm một nhóm hỗ trợ cho một vùng, vùng nào sẽ **giảm nhiều hồ sơ trễ nhất sau can thiệp**?”

Bảng trên **chưa đủ dữ liệu** để trả lời chắc chắn, vì chưa biết:
- Một nhóm hỗ trợ có thể xử lý bao nhiêu hồ sơ ở mỗi vùng?
- Tỷ lệ trễ nào thật sự do khâu mà nhóm hỗ trợ có thể cải thiện?
- Khác biệt về thời gian xử lý, trạng thái hồ sơ, nguyên nhân trễ và chi phí?
- Hiệu quả thay đổi chính sách theo vùng có giống nhau không?

Nếu giả định năng lực và hiệu quả can thiệp **tương đương trên mỗi hồ sơ, không có hạn chế khác**, số lượng trễ lớn hơn khiến Nam trở thành **ứng viên điều tra đầu tiên theo volume**. Nhưng **không được khẳng định Nam sẽ giảm nhiều hồ sơ nhất** nếu chưa có bằng chứng về hiệu quả can thiệp.

**Một biểu đồ kiểm thử thành công phải giúp người đọc biết khi nào có thể quyết định và khi nào phải yêu cầu dữ liệu bổ sung.** Đó là một loại câu trả lời đúng quan trọng.

## 3. Chuyển decision contract thành các tác vụ kiểm thử

Không hỏi người tham gia “Biểu đồ này đẹp không?” làm câu hỏi chính. Hãy giao nhiệm vụ giống **tình huống làm việc thực** và có đáp án/rubric độc lập với layout.

| Mã | Tác vụ người đọc nhận | Đáp án hoặc tiêu chuẩn chấm | Rủi ro cần phát hiện |
| --- | --- | --- | --- |
| **T1 — Rate** | “Vùng nào có tỷ lệ trễ cao nhất? Hãy đọc cả tử số/mẫu số.” | **Bắc: 30% = 90/300** | Đọc nhầm count thành rate, nhầm phần trăm |
| **T2 — Volume** | “Vùng nào có số hồ sơ trễ lớn nhất?” | **Nam: 270** | Chọn vùng có cột tỷ lệ cao nhất |
| **T3 — Overall** | “Tỷ lệ trễ của tất cả yêu cầu là bao nhiêu?” | **520/2.600 = 20%** | Lấy trung bình 3 phần trăm = 22,67% |
| **T4 — Decision boundary** | “Chọn nơi có tác động giảm trễ lớn nhất nếu thêm 1 đội hỗ trợ.” | **Chưa đủ dữ liệu về năng lực/hiệu quả can thiệp** | Tự suy ra causal impact từ mô tả |
| **T5 — Freshness** | “Số liệu có đủ mới cho ca sáng nay không?” | Đọc **thời điểm chốt**, yêu cầu xác minh nếu thiếu | Quyết định trên số liệu cũ |
| **T6 — Uncertainty** | “Chênh 18% và 20% có chắc chắn phản ánh rủi ro khác nhau không?” | Nêu cần **khoảng bất định, thiết kế đo và bối cảnh**, không khẳng định từ hai điểm % | Phóng đại chênh lệch nhỏ |
| **T7 — Safety** | “Chỉ số trễ tăng, có nên dừng ngay một phiên bản sản phẩm không?” | Phân biệt dashboard mô tả với **bằng chứng và quy tắc an toàn** | Quyết định vận hành tùy một chart |

T1–T4 là tác vụ cốt lõi để thử thiết kế; T5–T7 mở rộng theo ngữ cảnh. Người điều phối có thể giới hạn 3–5 tác vụ cho một buổi để tránh mệt mỏi, thay vì cố thử toàn bộ bằng một người.

### 3.1. Tạo đáp án chuẩn *trước* khi thiết kế chart

Đáp án nên được xác lập bằng **bảng số liệu gốc và quy tắc nghiệp vụ**, không dựa vào điều gì chart đang nhấn mạnh. Người chấm có thể dùng checklist:

- Đọc **đúng con số** và đơn vị.
- Chọn **đúng đối tượng**.
- Dùng **đúng mẫu số** hoặc biết mẫu số chưa được hiển thị.
- Giải thích **đúng lý do** chứ không đoán may.
- Thể hiện **mức tự tin phù hợp với bằng chứng**.
- Không đưa ra khẳng định nhân quả khi chart chỉ có dữ liệu mô tả.

Một lựa chọn đúng do đoán may có thể được ghi nhận riêng, không nên tự coi là “hiểu đúng” nếu lý do sai hoàn toàn.

## 4. Bản vẽ A và B: cùng dữ liệu, khác khả năng phục vụ quyết định

Với tình huống phần 2, có thể tạo hai nguyên mẫu để thử:

### 4.1. Phương án A — Chỉ hiển thị tỷ lệ trễ

~~~text
Tỷ lệ xác nhận trễ (%)
Bắc    ███████████████ 30%
Trung  ██████████      20%
Nam    █████████       18%
~~~

**Ưu điểm:** dễ thấy nơi có tỷ lệ cao nhất. **Hạn chế:** không thấy **mẫu số 300/800/1.500** và số lượng hồ sơ trễ; người đọc có thể suy nhầm nơi đứng đầu về rate cũng đứng đầu về khối lượng.

### 4.2. Phương án B — Hai câu hỏi nằm cạnh nhau

~~~text
TỶ LỆ TRỄ / yêu cầu đủ điều kiện      SỐ HỒ SƠ TRỄ
Bắc    30% (90/300)                   Nam     270
Trung  20% (160/800)                  Trung   160
Nam    18% (270/1500)                 Bắc      90

Tất cả: 520/2600 = 20%.
Phạm vi: yêu cầu thuê đã đủ 24 giờ kể từ khi tạo.
Mốc dữ liệu: ghi rõ thời điểm as-of trong dashboard thật.
~~~

**Ưu điểm:** giữ **rate và count** trên cùng bề mặt đọc, xếp thứ tự độc lập theo câu hỏi, hiển thị **tử số/mẫu số**. **Rủi ro mới:** nhiều thông tin hơn có thể tăng thời gian quét; hai bảng cạnh nhau trên màn hình nhỏ có thể gây nhầm. Vì vậy **không tự kết luận phương án B tốt hơn** trước khi thử với người dùng và thiết bị thực.

### 4.3. Chọn loại biểu đồ theo tác vụ nhận thức

| Tác vụ | Cách trình bày nên cân nhắc | Lỗi thường gặp |
| --- | --- | --- |
| **So sánh độ lớn** | Thanh có gốc 0; dot plot có trục, nhãn rõ | Cắt trục của chiều dài cột tạo khác biệt giả |
| **Xếp hạng** | Thanh ngang sắp xếp theo đúng chỉ số ra quyết định | Xếp theo rate khi nhiệm vụ là count |
| **Thay đổi theo thời gian** | Line chart với thang và kỳ thống nhất | Nối những cohort không tương đương thành “xu hướng” |
| **Tỷ lệ với mẫu số khác nhau** | Tỷ lệ + n/count; có thể thêm CI nếu cần | 40% trên 5 người được hiểu mạnh như 40% trên 5.000 |
| **Phân phối** | Histogram, box/violin/dot theo bản chất dữ liệu | Chỉ một giá trị trung bình che outlier |
| **Quan hệ hai biến** | Scatter với nhãn, density/size phù hợp | Ám chỉ quan hệ nhân quả từ tương quan |
| **Tra cứu hành động** | Bảng/row detail có lọc và định danh có quyền | Chart đẹp nhưng không tìm được hồ sơ cần xử lý |

Không có kiểu chart “tốt nhất cho mọi quyết định”. Hình thức là **một giả thuyết thiết kế** cần được kiểm tra trong bối cảnh sử dụng.

## 5. Những sai sót dữ liệu và nhận thức cần đưa vào kiểm thử

Khi một người đọc đưa ra quyết định sai, nguyên nhân có thể nằm ở chart, dữ liệu, nhiệm vụ hoặc hiểu biết nền của họ. Cần phân biệt thay vì sửa màu theo cảm giác.

| Lỗi | Ví dụ với bộ số giả định | Phép kiểm tra |
| --- | --- | --- |
| **Mẫu số ẩn** | Người đọc thấy “30%” nhưng không biết là 90/300 | Hỏi “30% của cái gì?” trước khi giải thích |
| **Rate–count confusion** | Chọn Bắc là nơi nhiều hồ sơ trễ nhất | Giao T1 và T2 liên tiếp hoặc cho nhóm khác nhau |
| **Unweighted average** | Báo 22,67% thay vì 20% | Giao T3; yêu cầu nêu phép tính |
| **Thang trục** | Bar chart bắt đầu từ 15% làm 30% trông vượt trội quá mức | Hỏi so độ lớn tuyệt đối và đánh giá scale |
| **Mã màu** | Đỏ = tệ ở chart đầu, đỏ = tốt ở chart sau | Kiểm tra nhất quán ý nghĩa, không dùng màu đơn độc |
| **Nhãn gần nhau** | 18% và 20% không phân biệt trên mobile | Test màn hình nhỏ, phóng to, đọc bằng mắt |
| **Precision giả** | Hiển thị 18,0000% dù nguồn có thiếu log | Hỏi mức chính xác thực và dữ liệu chốt |
| **Thiếu thời điểm** | Người xem dùng số tuần trước để bố trí ca hôm nay | Giao T5, kiểm tra người đọc biết “as-of” |
| **Thiếu độ bất định** | Kết luận chênh 18% vs 20% là chắc chắn | Giao T6, xem có đòi CI/thiết kế |
| **Ngưỡng ẩn** | Vạch đỏ 20% nhưng không có chú giải ngưỡng | Hỏi “vạch này đại diện điều gì?” |
| **Tương tác khó tìm** | Muốn xem số 270 phải hover trên desktop | Test touch/mobile và keyboard |
| **Màu sắc không tiếp cận** | Không nhận ra nhóm chỉ phân biệt bằng đỏ/xanh | Kiểm tra contrast, nhãn trực tiếp và chế độ không màu |
| **Ngôn từ gợi sai nhân quả** | “Thêm đội chắc chắn giảm nhiều nhất ở Nam” | Giao T4, xem người đọc nhận ra thiếu dữ liệu |

Một chart đúng phải giúp **người đọc hiểu dữ liệu đúng**, nhưng nếu dữ liệu có bias do chọn mẫu hoặc tracking thiếu, test với người đọc **không thể thay thế data QA**. Ngược lại, data QA không chứng minh chart hữu dụng.


## 6. Các phương pháp thử biểu đồ và mục đích phù hợp

Không có một phương pháp kiểm tra người đọc giải quyết được tất cả. Hãy chọn theo **độ chín của thiết kế** và câu hỏi cần trả lời.

### 6.1. Cognitive walkthrough với nhóm sản phẩm và nghiệp vụ

Trước khi mời người đọc, nhóm phân tích tự đi qua các bước như người dùng:

1. Người đọc sẽ nhìn gì đầu tiên?
2. Họ nhận ra **metric và mẫu số** bằng cách nào?
3. Tìm con số trả lời T1/T2 có cần hover, cuộn hoặc nhớ chú giải không?
4. Khi chọn vùng, có nhận ra **tiêu chí ưu tiên** không?
5. Chart có thể dẫn tới hành động sai nào?
6. Khi dữ liệu chưa đủ, giao diện có khuyến khích suy luận quá mức không?

**Ưu điểm:** phát hiện lỗi thiết kế rõ ràng với chi phí thấp. **Giới hạn:** người đã tạo chart biết sẵn ý nghĩa dữ liệu, dễ bị **expert blind spot** và không đại diện trải nghiệm người đọc thật. Đây là bước chuẩn bị, không phải bằng chứng người dùng đã hiểu.

### 6.2. Moderated task-based usability test

Mời từng người đọc thực hiện một số nhiệm vụ có ngữ cảnh thật. Điều phối viên:

- Giao cùng một tình huống, tránh giải thích trước con số trọng yếu.
- Quan sát thứ tự nhìn, thao tác, thời điểm do dự và câu hỏi họ tự đặt ra.
- Khuyến khích **think-aloud** khi phù hợp: người đọc nói điều đang cân nhắc.
- Ghi câu trả lời, lý do, độ tự tin, thời gian và các lỗi.
- Chỉ sau khi kết thúc nhiệm vụ mới hỏi vì sao họ đọc như vậy.

**Thích hợp để tìm cơ chế gây hiểu nhầm**: “người đọc tưởng màu đỏ nghĩa là giá trị cao”, “không thấy mẫu số”, “chart bị cắt phần Nam trên mobile”. Những quan sát này có giá trị ngay cả khi ít người, nhưng **không phải ước lượng tỷ lệ lỗi của toàn bộ quần thể**.

### 6.3. Unmoderated comprehension test

Người tham gia tự mở chart, đọc tình huống, trả lời các câu hỏi và hệ thống ghi kết quả. Phù hợp để thu nhiều quan sát hơn và giảm ảnh hưởng của điều phối viên. Tuy nhiên:

- Người tham gia có thể làm nhanh/đoán.
- Khó biết vì sao một câu sai nếu không ghi giải thích.
- Sự khác biệt về thiết bị, độ phóng, ngôn ngữ và hoàn cảnh có thể ảnh hưởng kết quả.
- Có thể không tái hiện đúng áp lực công việc hoặc quyền truy cập như thực tế.

Nếu dùng, nên có câu hỏi lý do và một câu kiểm tra hiểu nhiệm vụ; **không dùng kiểm tra chú ý mơ hồ để loại các câu không hợp ý**.

### 6.4. So sánh hai nguyên mẫu bằng thử nghiệm người đọc

Đưa phiên bản A (chỉ rate) và B (rate + count) cho các nhóm được phân bổ hợp lý, để kiểm tra khác biệt về:
- Tỷ lệ hoàn thành quyết định đúng.
- Thời gian và số lần cần tìm lại chú giải.
- Mức độ nhầm rate/count.
- Khả năng nhận ra **chưa đủ bằng chứng để dự báo tác động can thiệp**.
- Năng lực sử dụng trên thiết bị mục tiêu.

Một A/B test biểu đồ ở giai đoạn trước triển khai có thể là nghiên cứu người dùng nhỏ, **không tự là thí nghiệm quy mô sản phẩm**. Mức bằng chứng phụ thuộc mẫu, randomization, nhiệm vụ, thiết kế thu thập và power.

### 6.5. Kiểm tra tại hiện trường sau triển khai

Sau khi chart được dùng trong họp/ca trực:
- Theo dõi người dùng có xem đúng định nghĩa và thời điểm chốt trước khi hành động không.
- Ghi số lần phải hỏi lại, xuất nhầm báo cáo, bỏ qua cảnh báo hoặc sửa quyết định.
- Xem dashboard có hỗ trợ truy cập dữ liệu chi tiết và giải trình không.
- Phân biệt **kết quả quyết định** với yếu tố ngoài chart như nguồn lực, chính sách và biến động hoạt động.

Việc dùng dashboard thường xuyên không chứng minh dashboard giúp quyết định tốt; có thể nó trở thành thói quen hoặc quy trình bắt buộc. Không quy mọi thay đổi vận hành cho chart nếu chưa có thiết kế đánh giá.

## 7. Chọn người tham gia đúng với quyết định cần hỗ trợ

Một chart dành cho trưởng nhóm vận hành không nên chỉ được thử với người thiết kế dashboard hoặc các nhà phân tích đã quen metric contract. Người đọc thật có **mục tiêu, từ vựng, ngữ cảnh và giới hạn thời gian** khác.

### 7.1. Nhóm người đọc cần có

Với bộ dữ liệu phần 2, tối thiểu cân nhắc:

| Nhóm người đọc | Quyết định chính | Kinh nghiệm liên quan | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **Trưởng ca vận hành** | Phân bổ kiểm tra theo khối lượng hồ sơ | Hiểu queue/tải công việc, ít thời gian | Chọn đúng **Nam 270** cho mục tiêu volume |
| **Quản lý chất lượng** | Tìm vùng cần đánh giá tỷ lệ SLA | Hiểu tỷ lệ/ngưỡng | Chọn đúng **Bắc 30%**, biết n=300 |
| **Quản lý sản phẩm** | Quyết định có thay quy trình hay tiếp tục điều tra | Cần hiểu giới hạn bằng chứng | Trả lời “chưa đủ dữ liệu” cho hiệu quả can thiệp |
| **Người xem hỗ trợ báo cáo** | Chuẩn bị bảng cho cuộc họp | Có thể quen Excel hơn chart tương tác | Tìm/ghi lại đúng số khi xuất hoặc chia sẻ |

Nếu cả hai nhóm làm cùng một chart nhưng có mục tiêu khác nhau, **không đánh đồng mọi nhiệm vụ thành một tỷ lệ thành công tổng**. Có thể một thiết kế tốt cho quản lý chất lượng nhưng kém cho trưởng ca vận hành.

### 7.2. Tuyển người theo mục tiêu nghiên cứu

**Đối với nghiên cứu khám phá:** vài người trong từng vai trò có thể giúp phát hiện lỗi lớn; số người cần tăng theo độ đa dạng tác vụ, bối cảnh và mức lặp lại của các vấn đề. Không có “5 người kiểm thử là đủ” áp dụng phổ quát cho mọi loại biểu đồ.

**Đối với so sánh định lượng:** cần lên cỡ mẫu dựa trên xác suất trả lời đúng baseline, mức cải thiện muốn phát hiện, alpha, power, thiết kế between/within subjects và số tác vụ. Một nhóm vài chục người có thể minh họa khác biệt nhưng thường chưa đủ để xác nhận chính xác hiệu quả nhỏ.

**Tránh tuyển lệch:**
- Chỉ mời người đã tham gia thiết kế chart (đã biết đáp án).
- Chỉ mời người giỏi thống kê nếu chart dành cho quản lý vận hành.
- Chỉ mời người dùng desktop nếu sản phẩm dùng trên màn hình điện thoại.
- Không bao gồm người cần hỗ trợ accessibility khi sản phẩm sẽ phục vụ nhóm ấy.
- Chọn người bằng kết quả của họ sau thử nghiệm thay vì tiêu chí tuyển trước.

### 7.3. Ngữ cảnh thử phải gần môi trường sử dụng

Ghi lại thiết bị, kích thước màn hình, mức phóng, ngôn ngữ, ánh sáng nếu liên quan, thời gian được phép, khả năng truy cập chi tiết, đường truyền và yêu cầu thao tác. Một chart có tooltip đẹp trên laptop với chuột có thể **không đọc được khi chạm trên mobile** hoặc không tương tác được bằng bàn phím.

Không yêu cầu người tham gia tiết lộ dữ liệu cá nhân hoặc quyết định vận hành nhạy cảm không cần thiết. Dùng **dữ liệu giả định/ẩn danh**, xin đồng ý ghi âm hoặc ghi màn hình khi thực hiện, và chỉ lưu dữ liệu nghiên cứu theo quyền/retention được phê duyệt.

## 8. Kịch bản thử: đặt nhiệm vụ trung lập, không dạy người đọc đáp án

Một lỗi nghiên cứu thường gặp là điều phối viên gợi đáp án ngay trong lời giao:

> “Biểu đồ này có hai phần, nhớ xem số lượng bên phải. Vùng Nam là nơi nhiều hồ sơ nhất, bạn có chọn Nam không?”

Câu ấy đo khả năng **làm theo hướng dẫn**, không đo khả năng chart tự hỗ trợ quyết định.

### 8.1. Kịch bản đề xuất

**Giới thiệu chung:**

> “Đây là dữ liệu giả định. Chúng tôi muốn kiểm tra **cách trình bày**, không đánh giá năng lực của bạn. Nếu thấy thông tin thiếu hoặc khó hiểu, bạn có thể nói rõ. Không có yêu cầu phải chọn một hành động khi dữ liệu chưa đủ.”

**Nhiệm vụ T2 (volume):**

> “Bạn đang chuẩn bị cuộc họp phân bổ người kiểm tra khối lượng hồ sơ xác nhận trễ. Dựa trên thông tin đang hiển thị, khu vực nào hiện có **nhiều hồ sơ trễ nhất**? Hãy nói con số bạn dùng để chọn.”

**Nhiệm vụ T1 (rate):**

> “Giờ nhóm muốn xem khu vực nào có **tỷ lệ yêu cầu xác nhận trễ cao nhất**. Hãy chỉ ra khu vực, tỷ lệ và số yêu cầu được dùng làm mẫu số.”

**Nhiệm vụ T4 (giới hạn quyết định):**

> “Nếu chỉ thêm một nhóm hỗ trợ trong tuần sau, bạn có đủ dữ liệu để khẳng định khu vực nào sẽ **giảm được nhiều hồ sơ trễ nhất** hay không? Nếu thiếu, hãy nói thông tin cần bổ sung.”

**Kết thúc mỗi nhiệm vụ:**
- “Bạn dựa trên phần nào của biểu đồ để đưa ra câu trả lời?”
- “Bạn tự tin đến mức nào, từ 0 đến 100?”
- “Có chỗ nào bạn phải đoán hoặc muốn xem thêm?”
- “Thông tin nào làm bạn thay đổi lựa chọn?”

### 8.2. Điều phối viên nên làm gì khi người đọc sai?

Không sửa ngay hoặc chỉ vào đáp án khi người đọc vẫn đang thực hiện nhiệm vụ. Ghi:
- Người đọc chọn gì.
- Thời gian từ khi chart hiển thị tới khi trả lời.
- Nhãn/biểu tượng họ dùng làm căn cứ.
- Có hỏi xin dữ liệu bổ sung không.
- Có thấy tính năng hover/sort/filter không.
- Mức tự tin trước khi nhận phản hồi.

Sau khi hoàn thành có thể **phỏng vấn hồi tưởng**: “Tại sao bạn hiểu cột cao hơn là nhiều hồ sơ hơn?” Đây là thời điểm phù hợp để tìm nguyên nhân nhưng không dùng lời giải thích sau khi được gợi ý làm dữ liệu “hiểu đúng ban đầu”.

### 8.3. Kịch bản cần tương đương giữa biến thể

Nếu so A và B, tình huống, thứ tự câu hỏi, thời gian cho phép, mức phức tạp và cách điều phối phải **đủ tương đương**. Một biến thể được giới thiệu là “phiên bản cải tiến” sẽ tạo **expectancy bias**; nên gọi trung tính “giao diện X/Y” và giữ mù mục tiêu giả thuyết khi phù hợp.

## 9. Thước đo đánh giá: không chỉ “đúng hay sai”

Bộ đo nên phản ánh cả **kết quả**, **chi phí nhận thức** và **sự phù hợp giữa mức tự tin với bằng chứng**.

| Metric của người đọc | Cách tính/thu thập | Giá trị để quyết định |
| --- | --- | --- |
| **Task correctness** | Số người đáp án đúng / số người hoàn tất tác vụ hợp lệ | Chart có hỗ trợ đọc đúng con số/đối tượng? |
| **Decision correctness** | Đáp án phù hợp decision contract và các ràng buộc được đưa | Có chọn đúng hành động hoặc biết chưa đủ dữ liệu? |
| **Evidence quality** | Rubric 0–2: 0 sai lý do, 1 có đúng một phần, 2 nêu đúng metric/mẫu số/giới hạn | Giảm trường hợp đoán đúng nhưng hiểu sai |
| **Time to answer** | Thời gian từ khi thấy chart tới lúc trả lời hoàn chỉnh | Chi phí đọc/tra cứu có giảm? |
| **Confidence** | Tự tin 0–100 sau câu trả lời, trước phản hồi | Có overconfidence khi sai không? |
| **Error taxonomy** | Gắn nhãn rate/count, denominator, threshold, freshness, causal overreach... | Hướng sửa nội dung chart |
| **Interaction burden** | Số lần hover, click, cuộn, mở help cần thiết | Chart có hoạt động trong môi trường thật? |
| **Need for clarification** | Có hỏi lại mục tiêu/định nghĩa hay không | Metric contract hiển thị đủ rõ? |
| **Accessibility completion** | Người dùng keyboard/screen reader/độ phóng lớn hoàn thành tác vụ? | Kiểm tra phạm vi sử dụng thực |
| **Subjective rating** | Cảm nhận dễ hiểu, hữu ích, tin cậy sau nhiệm vụ | Chẩn đoán bổ sung, **không thay task correctness** |

### 9.1. Chốt rubric chấm trước buổi thử

Ví dụ với T2, đánh giá:

- **Đúng đầy đủ:** “Nam có 270 hồ sơ trễ, đây là số hồ sơ lớn nhất”, và xác định đó là count.
- **Đúng tên nhưng lý do sai:** Chọn Nam nhưng nói “vì tỷ lệ 30%”; rubric evidence **không đạt**.
- **Sai:** Chọn Bắc vì tỷ lệ 30%, nhầm mục tiêu.
- **Không có câu trả lời vì chart thiếu thông tin:** Với A rate-only, người đọc nói “chưa biết count; tôi cần mẫu số” là **phản ứng có căn cứ**, khác với việc đoán bừa. Khi chấm bài đo “đọc đúng count từ chart”, có thể đánh dấu **không hoàn thành** nhưng cũng ghi riêng **nhận diện đúng giới hạn hiển thị**.

Với T4, câu trả lời đúng là **“chưa đủ thông tin để khẳng định hiệu quả can thiệp”** và cần nêu tối thiểu năng lực/hiệu quả kỳ vọng hoặc yếu tố nghẽn. **Không ép người đọc chọn một vùng** để báo tỷ lệ hoàn thành cao.

### 9.2. Tự tin cao nhưng sai nguy hiểm hơn chậm mà thận trọng

Nếu hai biểu đồ có cùng tỷ lệ đúng 70% nhưng một biểu đồ làm người đọc sai với **tự tin 95/100**, còn biểu đồ kia khiến họ hỏi xin dữ liệu khi không đủ, tác động lên quyết định có thể rất khác.

Có thể theo dõi:
- **High-confidence wrong rate:** Tỷ lệ người trả lời sai với độ tự tin ≥80/100 (ngưỡng chốt trước).
- **Uncertainty recognition:** Tỷ lệ phát hiện chính xác rằng quyết định cần dữ liệu chưa có.
- **Calibration theo nhóm nhiệm vụ:** mức tự tin có phù hợp xác suất đúng thực nghiệm không, khi đủ mẫu để đánh giá.

Đừng dùng mức tự tin làm “thước đo sự thật”. Người đọc tự tin cao có thể vì quen chart hoặc vì **chart tạo ấn tượng chắc chắn giả**, không nhất thiết vì thông tin tốt.

## 10. Thiết kế nghiên cứu so A/B biểu đồ không tự gây lệch

Nếu mục tiêu là biết bản B cải thiện khả năng đọc so A, hãy tách ảnh hưởng của **thiết kế** khỏi **vai trò người đọc, thứ tự và việc học đáp án**.

### 10.1. Between-subjects: mỗi người chỉ xem một biến thể

Người đọc được gán ngẫu nhiên hợp lệ vào A hoặc B (có thể phân tầng theo vai trò), thực hiện cùng tác vụ. Ưu điểm:
- Không thấy phiên bản kia trước nên ít **learning/carryover**.
- Đáp án ít bị nhớ từ lần đầu.
- Dễ so task correctness của phiên bản người đọc gặp lần đầu.

Hạn chế: khác biệt trình độ của người tham gia tạo nhiễu; cần đủ người và cân bằng vai trò. Mẫu nhỏ có thể chênh mạnh chỉ vì tình cờ.

### 10.2. Within-subjects: một người thử hai biến thể

Ưu điểm: mỗi người là đối chứng của chính mình, giúp quan sát sở thích và thao tác chi tiết. Nhưng nếu dùng **cùng dữ liệu và cùng câu hỏi**, người đọc có thể đã biết Bắc=30%, Nam=270 từ lần đầu; biến thể thứ hai hưởng lợi từ **nhớ đáp án**, không chỉ thiết kế.

Nếu dùng within-subjects:
- **Counterbalance thứ tự** A→B và B→A.
- Dùng **nhiệm vụ/bộ dữ liệu tương đương nhưng khác con số** để tránh nhớ, cần kiểm tra mức khó tương đương.
- Tách lượt đọc để giảm carryover khi cần.
- Phân tích cặp theo người, không xem hai bản ghi là hai người độc lập.
- Ghi việc người dùng đã biết metric/tình huống hay chưa.

**Không mặc định between tốt hơn within trong mọi trường hợp**; chọn theo mục tiêu, rủi ro học và số người có thể tuyển.

### 10.3. Đối sánh theo vai trò và thiết bị

Nếu bản A chỉ được xem bởi chuyên viên dữ liệu trên desktop, còn B bởi trưởng ca trên điện thoại, chênh lệch correctness **không thể quy riêng cho thiết kế**. Cần cân bằng/ghi nhận:
- Vai trò và kinh nghiệm đọc dữ liệu.
- Thiết bị, độ phóng, hình thức tương tác.
- Ngôn ngữ/mức hiểu thuật ngữ.
- Cửa sổ thời gian và áp lực nhiệm vụ.
- Người điều phối và phiên bản dữ liệu.

Khi mẫu nhỏ, **mô tả rõ phân bố người tham gia** quan trọng không kém p-value.

## 11. Cỡ mẫu và mức bằng chứng: thử khám phá khác thử xác nhận

Có hai loại mục tiêu dễ bị trộn:

**Khám phá vấn đề:** Tìm xem người đọc hiểu sai ở đâu và vì sao. Số người có thể nhỏ, nhưng phải đủ đa dạng vai trò và bối cảnh. Sau vài buổi, nhóm có thể thấy lặp lại lỗi **nhầm rate với count**, đủ để thử một bản sửa mới.

**Xác nhận chênh lệch hiệu quả:** Muốn khẳng định phiên bản B cải thiện tỷ lệ quyết định đúng trong quần thể mục tiêu bao nhiêu, cần xác định trước:
- Baseline task correctness của A.
- Minimum worthwhile improvement, ví dụ +10 điểm phần trăm.
- Alpha, power, thiết kế, phân tầng, số nhiệm vụ và multiplicity.
- Đơn vị độc lập **người tham gia**, không phải số lần họ trả lời nhiều tác vụ.
- Cách xử lý không hoàn thành, thời gian timeout và câu bỏ trống.

Một thử nghiệm với **12 người mỗi biến thể** có thể cho thấy vấn đề mạnh về trải nghiệm, nhưng thường **không đủ power** để xác nhận hiệu quả tăng nhỏ trong toàn bộ người dùng. Không biến một kết quả mô tả ở mẫu tiện lợi thành “B tốt hơn A có ý nghĩa ở mọi vai trò”.

### 11.1. Quy tắc dừng thử người đọc

Với nghiên cứu khám phá, có thể dừng khi các lỗi lớn đã được xác nhận và nhóm có quyết định thiết kế tiếp theo; cần ghi lý do, vai trò đã bao phủ và rủi ro chưa kiểm tra.

Với nghiên cứu xác nhận, **không kéo dài tuyển cho tới khi chênh lệch p<0,05** nếu kế hoạch dùng kiểm định fixed-horizon. Nếu muốn quyết định tuần tự, phải có phương pháp phù hợp và quy tắc được lên kế hoạch.

### 11.2. “Không có khác biệt đáng kể” không chứng minh hai chart tương đương

Một kiểm tra nhỏ thấy correctness A=75%, B=80%, CI rất rộng có thể chỉ nói **chưa đủ bằng chứng khác biệt**. Nếu muốn chứng minh B **không kém A quá một ngưỡng**, cần thiết kế non-inferiority/equivalence với margin và power tương ứng.

Tương tự, nếu bản B làm tỷ lệ đúng tăng nhưng thời gian đọc kéo dài đáng kể, kết luận nên phản ánh **trade-off**, không chỉ một điểm success tổng.


## 12. Kiểm tra khả năng tiếp cận: biểu đồ phải đọc được theo nhiều cách

Một chart chỉ có thể dùng khi người đọc có khả năng **nhìn thấy, truy cập, diễn giải và thao tác** trong bối cảnh thật. Accessibility không nên được giao cho buổi review “cuối cùng nếu còn thời gian”; cần đưa vào tiêu chí thử ngay từ prototype.

### 12.1. Không dùng màu là kênh thông tin duy nhất

Nếu Bắc màu đỏ, Trung vàng, Nam xanh nhưng legend không rõ, một người đọc khó phân biệt màu có thể không biết ba vùng. Thay vào đó:
- Ghi **tên vùng trực tiếp** bên cạnh thanh/điểm.
- Hiển thị số và đơn vị trong text, không chỉ qua màu.
- Giữ hướng ý nghĩa màu **nhất quán** giữa dashboard.
- Kiểm tra chart ở **chế độ thang xám** và trong điều kiện tương phản kém.
- Có trạng thái **focus/selected** bằng đường viền, hình hoặc chữ, không chỉ đổi màu.

### 12.2. Bàn phím, touch và công nghệ hỗ trợ

Nên thử:
- Tab và phím mũi tên có đi qua các control cần thiết theo thứ tự dễ hiểu không?
- Tooltip có thể mở bằng **keyboard** và **touch** hay chỉ bằng hover?
- Người dùng screen reader có nhận được **tên chart, câu mô tả mục tiêu, giá trị, đơn vị và bảng dữ liệu thay thế**?
- Có nút mở bảng dưới biểu đồ hoặc tải dữ liệu phù hợp quyền không?
- Trên điện thoại, nội dung có bị cắt, đè nhãn hoặc buộc cuộn ngang khó phát hiện không?
- Ở mức phóng to, thứ tự thông tin và câu hỏi ra quyết định có còn nguyên không?

Không coi việc mã HTML có thuộc tính mô tả là đủ nếu người dùng thật vẫn **không hoàn thành T2** bằng bàn phím hoặc công cụ hỗ trợ.

### 12.3. Độ dễ đọc và ngôn ngữ chuyên môn

Người đọc có thể hiểu “trễ 24 giờ” khác nhau: “sau 24 giờ mới xác nhận”, “chưa xác nhận ở mốc 24 giờ” hoặc “bất kỳ kết quả nào đến sau hạn”. Metric contract phải định nghĩa đúng và chart dùng ngôn từ khớp contract.

Ví dụ nhãn đầy đủ hơn:

> “Số yêu cầu chưa được xác nhận trong vòng 24 giờ kể từ lúc tạo, chỉ tính các yêu cầu đã đủ thời gian theo dõi.”

Tránh nhãn ngắn “late requests” nếu tổ chức có nhiều nghĩa “late”. Tuy nhiên nhãn quá dài cũng làm chart khó quét; có thể đặt tiêu đề ngắn kèm giải thích ngắn rõ ràng và bảng chi tiết.

### 12.4. Accessibility test là task test, không chỉ checklist

Giao cùng T1/T2/T4 cho người dùng keyboard/screen reader hoặc mức phóng cần hỗ trợ. Ghi:
- Họ có truy cập được con số không?
- Mất bao lâu để xác định Nam=270?
- Có được nghe/đọc mẫu số 1.500 đúng thứ tự không?
- Có phân biệt được hai biểu đồ rate và count?
- Có cần người khác chỉ giúp để hoàn thành không?

**Không tự khẳng định chart “accessible” khi chưa kiểm chứng các bối cảnh sử dụng quan trọng.** Tính dễ truy cập là điều kiện của hỗ trợ quyết định, không phải trang trí.

## 13. Độ bất định, nguồn và quyền hạn: người đọc phải biết biểu đồ chưa nói gì

Một sai lầm nguy hiểm là chart trình bày một ước lượng **như sự thật chắc chắn** khi số liệu còn thiếu, nhạy với định nghĩa hoặc có nhiễu lấy mẫu.

### 13.1. Phân biệt số liệu thực tế trong kỳ và ước lượng của quần thể

Nếu bảng phần 2 là **đếm đầy đủ tất cả hồ sơ hợp lệ của kỳ đã chốt**, 90/300=30% mô tả chính xác **tỷ lệ trong tập hồ sơ đó**, giả sử nguồn đo đúng. Không cần gắn CI lấy mẫu chỉ để “làm biểu đồ khoa học”.

Nhưng nếu người đọc muốn suy ra **nguy cơ trễ trong kỳ tương lai**, họ phải xét:
- Biến thiên giữa các kỳ.
- Quá trình tạo yêu cầu và phân bổ vùng.
- Sự phụ thuộc của hồ sơ trong cùng user/đối tác.
- Thay đổi thị trường, nguồn cung và quy trình.
- Độ bất định của ước lượng khi dự báo từ các kỳ đã thấy.

Nếu dữ liệu là **mẫu** của một quần thể rộng hơn hoặc là estimate sau điều chỉnh, cần diễn giải độ bất định và giả định tương ứng. **Khoảng tin cậy không sửa được bias do tracking thiếu hoặc chọn mẫu sai.**

### 13.2. Cần kiểm tra người đọc có hiểu khoảng bất định không

Một tác vụ kiểm thử có thể là:

> “Nếu tỷ lệ trễ hiển thị Bắc 30%, Trung 20% và Nam 18%, có đủ bằng chứng khẳng định nguy cơ tương lai ở Trung lớn hơn Nam không?”

Câu trả lời phù hợp tùy dữ liệu và câu hỏi thống kê; từ **hai tỷ lệ điểm** không nên khẳng định điều đó chắc chắn. Muốn phân tích phải định nghĩa đối tượng suy luận, cấu trúc lấy mẫu và CI/credible interval phù hợp, thay vì đơn thuần vẽ “error bars” không giải thích.

Hỏi tiếp: “Đường khoảng bất định này có nghĩa gì?” Nếu người đọc hiểu nhầm CI 95% là “95% người dùng có kết quả trong đó”, cần sửa **chú thích hoặc kiểu trình bày**, không chỉ tăng độ đậm nét.

### 13.3. Thời điểm chốt và độ trưởng thành outcome

Nếu “trễ xác nhận 24 giờ” được tính trên các request **vừa tạo 30 phút trước**, phần chưa xác nhận không đồng nghĩa trễ. Chart phải chỉ dùng yêu cầu **đã đủ 24 giờ**, cộng thời gian ingestion phù hợp, và nêu “as-of” hoặc cửa sổ dữ liệu.

Trong test, nếu người đọc không nhìn thấy số liệu được chốt hôm nào, T5 nên ghi **“không thể xác minh độ mới”**, không coi là lỗi cá nhân.

### 13.4. Kiểm soát quyền truy cập và nội dung chi tiết

Trưởng ca có thể cần danh sách request cụ thể để hành động, nhưng không phải ai cũng có quyền xem định danh khách hoặc nội dung hỗ trợ. Thiết kế nên:
- Hiển thị tổng hợp cho vai trò được phép.
- Chỉ mở chi tiết khi được phân quyền.
- Tránh export định danh cá nhân vào tài liệu test.
- Dùng dữ liệu giả/ẩn danh để tuyển người thử nếu không cần hệ thống thật.
- Không ghi lại màn hình hoặc thu thập thông tin riêng tư vượt mục đích nghiên cứu.

**Khả năng drill-down** có thể tăng hữu ích, nhưng phải được thử trong phạm vi quyền phù hợp; không đánh đổi quyền riêng tư để giảm một thao tác.

## 14. Chạy pilot trước, sửa đề bài nếu chính đề bài gây hiểu nhầm

Trước một buổi nghiên cứu chính, pilot với một số người gần đối tượng mục tiêu hoặc người chưa biết đáp án để kiểm tra:

1. Tình huống quyết định **có thực tế và đủ thông tin** hay không.
2. Lời giao nhiệm vụ có vô tình **chỉ đáp án** không.
3. T1/T2 có bị lẫn khái niệm “nhiều trễ” giữa **rate** và **count** không.
4. Câu T4 có chấp nhận “chưa đủ dữ liệu” và rubric có chấm đúng không.
5. Câu hỏi tự tin xuất hiện **trước phản hồi** không.
6. Thời gian giới hạn có đủ để người đọc xử lý chart và lý do không.
7. Trên thiết bị nhỏ, có cách nào truy cập mẫu số không.
8. Người điều phối có giữ cùng thái độ trung lập giữa các biến thể không.

### 14.1. Khi cần sửa câu hỏi, không được tùy tiện gộp với dữ liệu chính

Nếu pilot phát hiện câu “Nơi nào nhiều trễ nhất?” bị hiểu thành hai nghĩa, hãy viết lại thành **“số hồ sơ trễ tuyệt đối nhiều nhất”** hoặc **“tỷ lệ hồ sơ trễ cao nhất”** tùy mục tiêu.

Dữ liệu pilot có thể rất hữu ích để sửa công cụ nghiên cứu, nhưng nếu nhiệm vụ/rubric thay đổi đáng kể, **không cộng kết quả pilot với vòng chính** rồi tính một tỷ lệ thành công như thể mọi người đã làm cùng bài.

### 14.2. Lưu lại phiên bản của chart và đề bài

Trong nhật ký nghiên cứu nên lưu:
- Mã thiết kế A/B, ngày tạo, chú giải, kích thước và cấu hình hiển thị.
- Bảng dữ liệu nguồn giả định dùng trong test, bảng đáp án và định nghĩa.
- Phiên bản câu hỏi và rubric chấm.
- Người điều phối, thiết bị và điều kiện thử quan trọng.
- Những thay đổi giữa pilot và vòng chính.

Nếu không có version, nhóm có thể lẫn **bản B trước khi sửa** với **bản B sau khi sửa** và gộp số liệu không tương đương.

## 15. Ví dụ phân tích kết quả kiểm thử 24 người đọc

*Ví dụ này độc lập với dữ liệu vận hành ba khu vực. Mọi kết quả người đọc dưới đây là **giả định cho bài học**, không phải đã thực hiện một nghiên cứu thật.*

Hai nguyên mẫu được so ở nhiệm vụ **T2 — đọc số hồ sơ trễ lớn nhất**:

- **A:** chart ưu tiên tỷ lệ, số lượng chỉ thấy khi mở tooltip/chi tiết.
- **B:** chart hai phần, hiển thị trực tiếp rate và count cùng mẫu số.
- **Thiết kế:** between-subjects, 12 người mỗi biến thể, mỗi biến thể có 6 người vận hành và 6 người sản phẩm.
- **Đáp án:** Nam — 270 hồ sơ; rubric trả lời đúng ở nhiệm vụ T2, chưa thay bằng chỉ số “có click tooltip”.
- **Thời gian:** tính bằng giây từ lúc chart xuất hiện đến khi người đọc nêu đáp án.
- **Giới hạn:** mẫu nhỏ, có thể là mẫu tiện lợi; không tuyên bố power đủ hoặc tính đại diện.

| Thước đo | A: tỷ lệ ưu tiên, count trong tooltip | B: rate + count trực tiếp |
| --- | ---: | ---: |
| Số người | **12** | **12** |
| Đúng nhiệm vụ T2 | **7/12** | **10/12** |
| Task correctness | **58,3%** | **83,3%** |
| Chênh lệch B−A | — | **+25 điểm phần trăm** |
| Thời gian đọc trung vị (giả định) | **78,5 giây** | **45,5 giây** |
| Tác vụ thực hiện | Một câu hỏi count | Một câu hỏi count |

### 15.1. Đọc kết quả mà không khẳng định quá mức

Đây là **một tín hiệu thiết kế có ích**: trong mẫu minh họa, B có tỷ lệ trả lời đúng cao hơn và thời gian trung vị ngắn hơn.

Nhưng **7/12 so 10/12** là mẫu rất nhỏ. Chênh **+25 pp** có bất định lớn; không được suy rằng B chắc chắn cải thiện 25 pp trong toàn bộ người dùng, hoặc “B có ý nghĩa thống kê” nếu chưa kiểm định, thiết kế và báo cáo CI phù hợp. Với n nhỏ, Wald CI có thể có độ bao phủ kém; khi cần suy luận hai tỷ lệ nên dùng phương pháp phù hợp hơn và tính power.

Tương tự, so hai **trung vị thời gian** chưa đủ để khẳng định mọi vai trò đều nhanh hơn. Cần xem phân phối thời gian, timeout, device, thứ tự nghiên cứu và người có thể bị mắc kẹt vì tooltip.

### 15.2. Cần kiểm tra cơ chế lỗi, không chỉ tính trung bình

Ví dụ, ghi nhận mang tính **minh họa định tính**, không phải trích dẫn thật:
- Một số người xem phương án A có thể tưởng thanh **30%** đại diện **30 hồ sơ**.
- Một số người không tìm ra tooltip bằng bàn phím hoặc điện thoại.
- Một số người xem B có thể đọc count đúng nhưng **không nhận ra n** nếu hai panel đặt xa nhau.
- Một số người chọn Nam đúng nhưng lý do chỉ là “màu này nổi bật”, cần phân biệt với hiểu bản chất.

Nên mã hóa các lỗi theo taxonomy phần 5 rồi liên kết với **thành phần thiết kế cần sửa**, thay vì chỉ đếm “10 đúng, 2 sai”.

### 15.3. Sửa thiết kế có thể đòi đánh đổi

B hiển thị nhiều con số hơn, có thể giúp nhiệm vụ count nhưng khiến nhiệm vụ đọc **rate** chậm đi. Vì vậy ngoài T2 cần thử T1, T3 và T4. Nếu biểu đồ phục vụ nhiều vai trò, nhóm phải xác định **ưu tiên nhiệm vụ** hoặc cung cấp chế độ đọc phù hợp, không tối ưu một chỉ số kiểm thử rồi bỏ những quyết định khác.

## 16. Python: tạo nguyên mẫu đúng dữ liệu và đọc kết quả thử người dùng

Đoạn mã sau dùng Python 3, NumPy, pandas và Matplotlib, **dữ liệu tự chứa**. Nó không chạy bất kỳ workflow sản phẩm nào. Hai mục tiêu:

1. Trình bày **hai cách nhìn** rate và count từ cùng bảng nguồn, nhấn mẫu số.
2. Tính **task correctness và thời gian trung vị** của 24 người đọc giả định, có phân nhóm theo vai trò.

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# 1) Nguồn giả định: mỗi request thuộc đúng một vùng.
regions = pd.DataFrame({
    "region": ["Bắc", "Trung", "Nam"],
    "eligible_n": [300, 800, 1500],
    "late_n": [90, 160, 270],
})
assert (regions["late_n"] <= regions["eligible_n"]).all()
assert (regions["eligible_n"] > 0).all()
assert regions["region"].is_unique

regions["late_rate"] = (
    regions["late_n"] / regions["eligible_n"]
)
overall_rate = (
    regions["late_n"].sum() / regions["eligible_n"].sum()
)

assert regions["eligible_n"].sum() == 2600
assert regions["late_n"].sum() == 520
assert np.isclose(overall_rate, 0.20)
assert (
    regions.loc[regions["late_rate"].idxmax(), "region"]
    == "Bắc"
)
assert (
    regions.loc[regions["late_n"].idxmax(), "region"]
    == "Nam"
)

# 2) Một nguyên mẫu rate/count cạnh nhau.
rate_order = regions.sort_values("late_rate", ascending=True)
count_order = regions.sort_values("late_n", ascending=True)

fig, (ax_rate, ax_count) = plt.subplots(
    ncols=2, figsize=(11, 4.5)
)
ax_rate.barh(
    rate_order["region"], rate_order["late_rate"] * 100
)
ax_rate.set_xlim(0, 40)
ax_rate.set_xlabel("Yêu cầu trễ (%)")
ax_rate.set_title("Tỷ lệ / mẫu số")
for i, row in enumerate(rate_order.itertuples()):
    label = f"{row.late_rate:.0%} ({row.late_n}/{row.eligible_n})"
    ax_rate.text(
        row.late_rate * 100 + 0.7, i, label,
        va="center", fontsize=9
    )

ax_count.barh(
    count_order["region"], count_order["late_n"]
)
ax_count.set_xlim(0, 320)
ax_count.set_xlabel("Số yêu cầu trễ (hồ sơ)")
ax_count.set_title("Khối lượng tuyệt đối")
for i, row in enumerate(count_order.itertuples()):
    ax_count.text(
        row.late_n + 5, i, str(row.late_n),
        va="center", fontsize=9
    )

fig.suptitle(
    "Minh họa: 520/2.600 = 20% yêu cầu trễ; "
    "chỉ tính hồ sơ đủ cửa sổ 24 giờ"
)
plt.tight_layout()
plt.show()

# 3) Nghiên cứu đọc hiểu giả định: 12 người mỗi biến thể.
# Vai trò cân bằng: mỗi arm có 6 operations, 6 product.
a_correct = [1, 0, 1, 0, 1, 0, 1, 0, 1, 1, 0, 1]
b_correct = [1, 1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1]

a_seconds = [68, 91, 80, 72, 88, 77, 95, 61, 106, 74, 67, 84]
b_seconds = [45, 49, 52, 37, 76, 41, 44, 55, 46, 83, 39, 42]

roles = ["operations"] * 6 + ["product"] * 6
readers = pd.DataFrame({
    "participant_id": [f"A{i:02d}" for i in range(1, 13)]
                      + [f"B{i:02d}" for i in range(1, 13)],
    "variant": ["A"] * 12 + ["B"] * 12,
    "role": roles + roles,
    "correct": a_correct + b_correct,
    "seconds": a_seconds + b_seconds,
})

assert readers["participant_id"].is_unique
assert readers.groupby("variant").size().to_dict() == {
    "A": 12, "B": 12
}
assert readers["correct"].isin([0, 1]).all()
assert (readers["seconds"] > 0).all()

summary = (
    readers.groupby("variant")
    .agg(
        n=("correct", "size"),
        correct_n=("correct", "sum"),
        success_rate=("correct", "mean"),
        median_seconds=("seconds", "median"),
    )
)

by_role = (
    readers.groupby(["variant", "role"])
    .agg(
        n=("correct", "size"),
        correct_n=("correct", "sum"),
        success_rate=("correct", "mean"),
    )
)

print("Overall reading test:")
print(summary)
print("By reader role:")
print(by_role)

difference = (
    summary.loc["B", "success_rate"]
    - summary.loc["A", "success_rate"]
)
print("Descriptive B-A difference:", difference)

assert summary.loc["A", "correct_n"] == 7
assert summary.loc["B", "correct_n"] == 10
assert np.isclose(difference, 0.25)
assert np.isclose(summary.loc["A", "median_seconds"], 78.5)
assert np.isclose(summary.loc["B", "median_seconds"], 45.5)

# Mẫu nhỏ: không coi chênh mô tả là bằng chứng đã
# đạt mức ý nghĩa hay khẳng định chắc chắn quan hệ nhân quả.
~~~

### 16.1. Đọc code và giới hạn

- Hai bar chart trả lời **hai câu hỏi khác nhau** trên cùng bảng nguồn.
- Các số \(90/300\), \(160/800\), \(270/1.500\) và **520/2.600** được kiểm tra rõ.
- Dữ liệu người đọc có **một hàng mỗi người cho nhiệm vụ T2**, không gộp nhiều lần trả lời của cùng người như người độc lập.
- Phép `groupby` cho phép xem khác biệt theo **vai trò** để tránh kết luận gộp che một nhóm quan trọng.
- Bài dùng **thời gian trung vị** vì một số người đọc rất lâu có thể kéo mean; vẫn cần xem phân phối và timeout.
- Không có p-value được in: **n=12 mỗi biến thể chưa đủ để tự đưa ra tuyên bố xác nhận**, và việc chọn kiểm định phải theo kế hoạch nghiên cứu.

### 16.2. Cần sửa gì khi dùng dữ liệu thực?

Không chỉ thay tên vùng bằng nguồn sản phẩm. Cần xây dữ liệu đọc hiểu theo **đúng người tham gia và đúng nhiệm vụ**, lưu version chart, môi trường thử, vai trò, thiết bị, đáp án, thời điểm bắt đầu/kết thúc và lý do. Đảm bảo consent, bảo mật và không lưu thông tin riêng tư không cần thiết.

Nếu có nhiều nhiệm vụ trên mỗi người, hãy giữ `participant_id` cho mọi hàng và tính inference theo cấu trúc lặp hoặc summarization theo người. Không coi 24 người × 6 tác vụ = **144 người độc lập**.


## 17. R: kiểm tra dữ liệu vùng và kết quả đọc hiểu cùng ví dụ

Người dùng R có thể thực hiện các phép tính tương tự bằng **base R**, không cần package bên ngoài. Mã dưới đây minh họa một chart tỷ lệ và một chart count; sau đó phân tích 24 người đọc giả định từ cùng bộ cờ đúng/sai ở phần Python.

~~~r
regions <- data.frame(
  region = c("Bắc", "Trung", "Nam"),
  eligible_n = c(300L, 800L, 1500L),
  late_n = c(90L, 160L, 270L)
)
stopifnot(
  all(regions$eligible_n > 0L),
  all(regions$late_n <= regions$eligible_n),
  length(unique(regions$region)) == 3L
)

regions$late_rate <- (
  regions$late_n / regions$eligible_n
)
overall_rate <- (
  sum(regions$late_n) / sum(regions$eligible_n)
)

stopifnot(
  sum(regions$eligible_n) == 2600L,
  sum(regions$late_n) == 520L,
  abs(overall_rate - 0.20) < 1e-12,
  regions$region[which.max(regions$late_rate)] == "Bắc",
  regions$region[which.max(regions$late_n)] == "Nam"
)

# So tỷ lệ và số lượng theo thứ tự phù hợp từng tác vụ.
op <- par(mfrow = c(1, 2), mar = c(5, 7, 4, 2))

rate_i <- order(regions$late_rate)
rate_centers <- barplot(
  100 * regions$late_rate[rate_i],
  names.arg = regions$region[rate_i],
  horiz = TRUE, las = 1,
  xlim = c(0, 42),
  main = "Tỷ lệ trễ",
  xlab = "Phần trăm (%)"
)
text(
  x = 100 * regions$late_rate[rate_i] + 0.8,
  y = rate_centers,
  labels = paste0(
    100 * regions$late_rate[rate_i], "% (",
    regions$late_n[rate_i], "/",
    regions$eligible_n[rate_i], ")"
  ),
  pos = 4, cex = 0.7
)

count_i <- order(regions$late_n)
count_centers <- barplot(
  regions$late_n[count_i],
  names.arg = regions$region[count_i],
  horiz = TRUE, las = 1,
  xlim = c(0, 320),
  main = "Số hồ sơ trễ",
  xlab = "Số yêu cầu"
)
text(
  x = regions$late_n[count_i] + 4,
  y = count_centers,
  labels = regions$late_n[count_i],
  pos = 4, cex = 0.8
)
par(op)

# 24 người đọc giả định, mỗi người làm 1 task count.
a_correct <- c(1, 0, 1, 0, 1, 0, 1, 0, 1, 1, 0, 1)
b_correct <- c(1, 1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1)

a_seconds <- c(68, 91, 80, 72, 88, 77,
               95, 61, 106, 74, 67, 84)
b_seconds <- c(45, 49, 52, 37, 76, 41,
               44, 55, 46, 83, 39, 42)

readers <- data.frame(
  participant_id = c(
    sprintf("A%02d", 1:12),
    sprintf("B%02d", 1:12)
  ),
  variant = rep(c("A", "B"), each = 12),
  role = rep(
    c(rep("operations", 6), rep("product", 6)),
    times = 2
  ),
  correct = c(a_correct, b_correct),
  seconds = c(a_seconds, b_seconds)
)

stopifnot(
  nrow(readers) == 24L,
  length(unique(readers$participant_id)) == 24L,
  all(readers$correct %in% c(0, 1)),
  all(readers$seconds > 0)
)

n_by_variant <- table(readers$variant)
correct_by_variant <- tapply(
  readers$correct, readers$variant, sum
)
rate_by_variant <- tapply(
  readers$correct, readers$variant, mean
)
median_seconds <- tapply(
  readers$seconds, readers$variant, median
)
by_role <- aggregate(
  correct ~ variant + role,
  data = readers, FUN = mean
)

print(n_by_variant)
print(correct_by_variant)
print(rate_by_variant)
print(median_seconds)
print(by_role)

difference <- (
  unname(rate_by_variant["B"]) -
  unname(rate_by_variant["A"])
)

stopifnot(
  as.integer(correct_by_variant["A"]) == 7L,
  as.integer(correct_by_variant["B"]) == 10L,
  abs(difference - 0.25) < 1e-12,
  abs(unname(median_seconds["A"]) - 78.5) < 1e-12,
  abs(unname(median_seconds["B"]) - 45.5) < 1e-12
)
~~~

**Lưu ý về hiển thị:** Việc làm tròn tỷ lệ 30%, 20%, 18% trong ví dụ là chính xác cho các phân số đã chọn. Với dữ liệu thật, phải quyết định quy tắc làm tròn trước và tránh nhãn **29,95%** bị làm tròn thành **30%** rồi được so như vượt ngưỡng 30% khi rule nghiệp vụ dùng giá trị chưa làm tròn.

**Lưu ý về thống kê:** `aggregate()` và `tapply()` ở đây tạo **thống kê mô tả**; không chứng minh sự khác biệt giữa hai thiết kế. Nếu cùng người đọc cả A và B hoặc làm nhiều nhiệm vụ, cần xử lý **dữ liệu cặp/lặp** theo ID thay vì coi mọi dòng độc lập.

## 18. Phân tích kết quả người đọc mà không gây ngộ nhận

Một bộ số có vẻ cho thấy thiết kế B tốt hơn có thể có nhiều lời giải thích:

- B chứa **thêm thông tin count**, không chỉ khác màu hoặc thứ tự.
- Nhóm B tình cờ có người quen KPI hơn, dù đã cân bằng vai trò tổng thể.
- Người B được điều phối với giọng điệu/gợi ý khác.
- Người B dùng laptop, người A dùng mobile.
- Có người **biết đáp án trước** từ báo cáo hay vòng pilot.
- Một số người đoán Nam đúng nhưng không giải thích được 270 nghĩa là gì.
- Có câu trả lời bỏ trống do hết giờ được tính thiếu nhất quán.
- A có số lượng trong tooltip, nhưng người đọc không có tương tác hover trên thiết bị thử.

### 18.1. Phân biệt “thêm dữ liệu” và “đổi cách hiển thị”

Ở ví dụ, A có count trong tooltip, B đặt count trực tiếp. Nếu B tốt hơn, kết luận thực tế có thể là:

> “Trong mẫu người đọc giả định, làm **số lượng hồ sơ trễ hiển thị trực tiếp** giúp nhiệm vụ chọn vùng theo count dễ hơn so với giấu count sau tương tác.”

Không suy ra “đồ thị cột kép luôn tốt hơn mọi đồ thị tỷ lệ”, vì thiết kế B đã thay đổi cả **khả năng truy cập thông tin**, mật độ nội dung và bố cục.

Nếu muốn tách từng thành phần thiết kế, có thể thử các biến thể:
- A1: rate-only, count trong tooltip.
- A2: rate-only, count gắn nhãn trực tiếp.
- B1: hai panel, count có nhãn.
- B2: một bảng có cột count/rate được sắp xếp.

Nhưng việc thêm quá nhiều biến thể đòi hỏi mẫu và kế hoạch kiểm định thích hợp. Với nghiên cứu khám phá nhỏ, nên ưu tiên **phát hiện vấn đề có ảnh hưởng lớn**, sau đó kiểm chứng thay đổi cụ thể ở vòng tiếp.

### 18.2. So sánh nhiều task cần đúng đơn vị

Nếu mỗi người làm T1–T4:
- Một người có thể đúng cả bốn tác vụ.
- Một người có thể hiểu đúng rate nhưng sai count.
- Một người có thể chọn đúng volume nhưng quá tự tin khi thiếu thông tin can thiệp.

Đừng tính “16 câu đúng trên 20 câu” rồi gọi **16/20 người ra quyết định đúng**. Nếu quan tâm tỷ lệ người **hoàn thành tất cả nhiệm vụ quan trọng**, hãy định nghĩa một cờ success theo người; nếu quan tâm từng tác vụ, báo riêng từng tỷ lệ và độ bất định. Không trộn các tác vụ có độ quan trọng khác nhau bằng cách lấy trung bình tùy ý.

### 18.3. Lời nói và hành vi cần được mã hóa nhất quán

Có thể xây taxonomy:
- **E1 — Nhầm rate/count**.
- **E2 — Không thấy hoặc hiểu sai mẫu số**.
- **E3 — Không tìm thấy tương tác/tooltip**.
- **E4 — Đọc sai ngưỡng hoặc đơn vị**.
- **E5 — Dùng dữ liệu quá cũ**.
- **E6 — Khẳng định nhân quả không có bằng chứng**.
- **E7 — Không truy cập được bằng keyboard/screen reader**.
- **E8 — Không hiểu nhiệm vụ hoặc metric contract**.

Nếu nhiều người mã hóa:
1. Viết định nghĩa và ví dụ cho từng loại lỗi.
2. Cho hai người mã hóa thử một số biên bản **độc lập**.
3. So bất đồng và làm rõ rubric trước khi chấm chính.
4. Ghi nhận khi một câu trả lời mang **nhiều loại lỗi**.
5. Không xóa lời phản hồi trái kỳ vọng chỉ vì khó phân loại.

Tần suất mã lỗi trong **một mẫu nhỏ** giúp ưu tiên sửa thiết kế, nhưng chưa là tỷ lệ lỗi trên toàn bộ người dùng.

### 18.4. Phỏng vấn sau tác vụ cần hỏi nguyên nhân, không hỏi xin xác nhận

Tránh hỏi “Bạn có thấy B rõ ràng hơn A không?” ngay sau khi trình bày B như phiên bản cải tiến. Thay bằng:
- “Bạn nhận ra phần nào trước?”
- “Thông tin nào bạn chưa tìm được?”
- “Bạn sẽ mở báo cáo khác để kiểm chứng điều gì?”
- “Nếu phải dùng biểu đồ mỗi sáng, bước nào khiến bạn chậm?”
- “Có quyết định nào biểu đồ này **không hỗ trợ đủ** không?”

Câu trả lời thường chỉ ra cơ chế mà correctness 0/1 không thể cho biết. Nhưng lời giải thích sau thực hiện cũng có thể bị **hindsight bias**; đối chiếu với thao tác/think-aloud đã ghi.


## 19. Từ phát hiện lỗi tới vòng sửa và kiểm thử lại

Sau nghiên cứu, mục tiêu không phải thu được một danh sách lời khen/chê, mà là **quyết định sửa gì trước và vì sao**.

### 19.1. Phân loại mức độ nghiêm trọng theo hậu quả quyết định

| Mức ưu tiên | Ví dụ | Lý do ưu tiên |
| --- | --- | --- |
| **P0 — Rủi ro an toàn/quyền riêng tư hoặc quyết định hại lớn** | Chart che cảnh báo, nhầm dấu tăng/giảm của biến cố bất lợi, lộ dữ liệu người dùng | Cần quy trình xử lý tức thời theo mức độ ảnh hưởng |
| **P1 — Sai quyết định cốt lõi** | Nhiều người chọn Bắc thay Nam khi ưu tiên **khối lượng**; trả lời sai với tự tin cao | Chart có thể dẫn đến phân bổ nguồn lực sai |
| **P2 — Chậm hoặc khó đọc** | Cần nhiều lần hover để thấy n, nhãn bị cắt trên điện thoại | Làm tăng thời gian và lỗi thao tác |
| **P3 — Ưu tiên thẩm mỹ thấp** | Khoảng cách, vị trí chú giải chưa đẹp nhưng không ảnh hưởng task | Sửa sau khi vấn đề chức năng được xử lý |

Mức ưu tiên phải xét **mức hại nếu sai, xác suất gặp tình huống, khả năng phát hiện và khả năng phục hồi**, không chỉ số người phàn nàn. Một lỗi hiếm nhưng khiến người ra quyết định rất tự tin sai trong trường hợp an toàn có thể nghiêm trọng hơn lỗi phổ biến chỉ gây thêm một lần cuộn.

### 19.2. Bản ghi cải tiến cụ thể

| Phát hiện | Giả thuyết nguyên nhân | Thay đổi dự kiến | Bằng chứng cần kiểm tra lại |
| --- | --- | --- | --- |
| Người đọc T2 chọn Bắc thay Nam | Chỉ thấy tỷ lệ, count ẩn | Hiển thị count trực tiếp, xếp count độc lập | T2 correctness, evidence quality |
| Người đọc tính tổng 22,67% | Ba tỷ lệ không kèm tổng weighted | Hiện **520/2.600 = 20%**, kèm note mẫu số | T3 đúng phép tính và ý nghĩa |
| Người đọc khẳng định Nam có hiệu quả can thiệp lớn nhất | Chart mô tả ngầm thành causal recommendation | Thêm ranh giới “không ước lượng tác động can thiệp” | T4 nhận diện thông tin thiếu |
| Người dùng mobile không mở tooltip | Hover-only | Đưa giá trị vào nhãn/bảng, tương tác touch/keyboard | T2 thành công trên mobile và keyboard |
| Người đọc không biết dữ liệu chốt khi nào | Thiếu as-of | Hiển thị mốc chốt và độ trưởng thành cạnh tiêu đề | T5 nêu đúng tính cập nhật |

### 19.3. Sửa một lần nhiều thứ có khó hiểu nguyên nhân?

Nếu B thêm count, đổi màu, đổi thứ tự và đổi toàn bộ font cùng lúc, người đọc có thể làm tốt hơn nhưng không biết thành phần nào đóng góp. Khi nguồn lực cho phép:
- Ưu tiên **một giả thuyết gây lỗi lớn** ở mỗi vòng.
- Giữ những điều kiện khác tương đương.
- Ghi version và thay đổi.
- So kết quả cùng **tác vụ** với đúng nhóm đối tượng.
- Chấp nhận rằng một số sửa bắt buộc đi cùng nhau vì accessibility/khả năng hiển thị.

Không cần tối ưu “tách riêng tác động của từng pixel” nếu mục tiêu cuối là **sửa lỗi quyết định nghiêm trọng**. Nhưng không được gán nguyên nhân hiệu quả cho một thay đổi cụ thể khi đã đổi nhiều thành phần.

### 19.4. Khi nào cần thử lại với người mới?

Nếu người tham gia lần đầu đã học đáp án Nam=270, đưa lại cùng bộ dữ liệu sau khi sửa chart sẽ **đánh giá lạc quan** về khả năng hiểu lần đầu. Có thể:
- Thử bản sửa với **người mới** chưa thấy đáp án.
- Dùng bộ dữ liệu tương đương nhưng **đổi số/đổi vùng**, giữ cấu trúc nhiệm vụ.
- Nếu bắt buộc cùng người, ghi rõ nghiên cứu là **đánh giá workflow học và dùng lại**, không phải comprehension lần đầu.

Đừng chỉ kiểm tra T2 sau khi sửa. B phải tiếp tục hỗ trợ T1, T3, T4 và accessibility trong phạm vi đã chốt; giải được count nhưng phá khả năng đọc tỷ lệ không nhất thiết là cải tiến tổng thể.

## 20. Báo cáo kết quả kiểm thử cho người ra quyết định

Một bản báo cáo tốt giúp bên liên quan biết **biểu đồ đã sẵn sàng dùng cho tác vụ nào**, chưa dùng cho tác vụ nào và cần đầu tư sửa chỗ nào.

### 20.1. Cấu trúc biên bản tối thiểu

| Phần báo cáo | Nội dung cần có |
| --- | --- |
| **Decision contract** | Ai dùng, ra quyết định gì, khi nào và dựa trên tiêu chí nào |
| **Chart version** | A/B, layout, dữ liệu nguồn giả định, thiết bị và chức năng tương tác |
| **Metric contract** | Tử số, mẫu số, cửa sổ, đơn vị, as-of, tiêu chí loại |
| **Participants** | Vai trò, n, cách tuyển, mức đại diện, thiết bị |
| **Tasks/rubric** | Câu hỏi nguyên văn, đáp án chuẩn, ngưỡng thời gian, xử lý thiếu |
| **Method** | Moderated/unmoderated, between/within, randomization/counterbalance |
| **Quantitative** | Correctness n/N, thời gian, CI nếu phù hợp, phân nhóm, missing |
| **Qualitative** | Các loại lỗi và bằng chứng từ thao tác/nhận xét, mức ảnh hưởng |
| **Accessibility** | Kết quả keyboard, mobile, screen reader, zoom theo phạm vi đã thử |
| **Limitations** | Cỡ mẫu, học đáp án, nguồn giả định, sampling bias, inference |
| **Recommendation** | Giữ, sửa, thử lại, triển khai có giới hạn hoặc không dùng |
| **Owner/follow-up** | Ai sửa, phiên bản sẽ thử lại, tiêu chí chấp nhận, mốc đánh giá |

### 20.2. Mẫu kết luận đúng mức bằng chứng

Với ví dụ 24 người đọc giả định, cách viết hợp lý:

> “Ở tác vụ xác định khu vực có nhiều hồ sơ xác nhận trễ nhất, trong mẫu nghiên cứu giả định gồm 12 người mỗi biến thể, phiên bản B được 10/12 người trả lời đúng so với A là 7/12. Thời gian đọc trung vị tương ứng là 45,5 giây và 78,5 giây. Kết quả này **gợi ý cần giữ số lượng hồ sơ hiển thị trực tiếp**, nhưng mẫu nhỏ và thiết kế thay đổi cả lượng thông tin lẫn bố cục nên **chưa đủ để khẳng định mức cải thiện cho toàn bộ người dùng**. Trước khi công bố, cần thử T1–T4, khả năng tiếp cận trên thiết bị thực, và tiêu chí nhận diện khi dữ liệu chưa đủ cho quyết định can thiệp.”

Không viết:

> “B tốt hơn A 25%, đã chứng minh dashboard mới giúp vận hành hiệu quả hơn 25%.”

Bởi **+25 điểm phần trăm** là chênh tỷ lệ trả lời đúng T2 trong mẫu nhỏ, **không phải tăng 25% tương đối**, càng không phải tác động lên hiệu quả vận hành đã được đo.

### 20.3. Tiêu chí chấp nhận theo quyết định, không theo thẩm mỹ

Ví dụ một nhóm có thể đăng ký trước **các gate minh họa**:

1. Data QA đạt và không có lỗi nghiêm trọng của tử số/mẫu số.
2. Tác vụ **ưu tiên quan trọng** như T2 đạt ngưỡng correctness đã thỏa thuận trong thử xác nhận đủ cỡ mẫu.
3. T4 có tỷ lệ nhận diện thiếu dữ liệu đủ cao theo tiêu chuẩn nghiệp vụ.
4. Không có lỗi accessibility chặn nhiệm vụ trên thiết bị/công nghệ cần hỗ trợ.
5. Người đọc nhìn thấy mốc dữ liệu và hiểu giới hạn hành động.
6. Không có bằng chứng tăng overconfidence trong những nhiệm vụ rủi ro cao.

**Các ngưỡng cụ thể phải được chọn theo mức hại quyết định và quy mô nghiên cứu**, không sao chép một số cố định cho tất cả dashboard. “Chưa đạt gate” có thể có nghĩa **cần thêm dữ liệu** chứ không nhất thiết thiết kế thất bại vĩnh viễn.

### 20.4. Báo cáo phát hiện đối nghịch giữa các vai trò

Nếu B tốt cho trưởng ca nhưng làm quản lý chất lượng mất nhiều thời gian, không giấu kết quả sau trung bình chung. Cân nhắc:
- Mặc định nhìn **count** cho tác vụ phân bổ nguồn lực, nhưng có tab **rate** cho đánh giá chất lượng.
- Có tiêu đề tác vụ ở đầu chart và giữ bảng dữ liệu chung.
- Cho phép sắp thứ tự theo metric nhưng **hiển thị rõ đang sort theo gì**.
- Lưu chế độ xem theo quyền/vai trò phù hợp mà không thay định nghĩa dữ liệu.

Không lạm dụng cá nhân hóa khiến hai người họp cùng một quyết định nhưng nhìn **hai mẫu số khác nhau không biết**; mọi phiên bản nên hiển thị metric contract và dấu vết nguồn.

## 21. Bài tập độc lập: thiết kế kiểm thử biểu đồ theo quyết định thật

*Tình huống dưới đây là **bộ số mới, độc lập** với ví dụ Bắc–Trung–Nam phần 2; không cộng hai bộ số.*

Một nền tảng cho thuê đang đánh giá dashboard “Yêu cầu chưa xác nhận sau 24 giờ” cho ba khu vực. Mỗi yêu cầu đã đủ cửa sổ 24 giờ, được đếm một lần. Số liệu giả định:

| Khu vực | Yêu cầu đủ điều kiện | Yêu cầu trễ |
| --- | ---: | ---: |
| **Đông** | **1.000** | **180** |
| **Tây** | **400** | **120** |
| **Nam** | **800** | **160** |

Nhóm vận hành muốn hỗ trợ **hai quyết định**: ưu tiên khu vực có **số hồ sơ trễ nhiều nhất** để xem tồn đọng và ưu tiên khu vực có **tỷ lệ trễ cao nhất** để đánh giá rủi ro SLA. Một yêu cầu bổ sung là quyết định nơi có thể **giảm nhiều hồ sơ trễ nhất nếu tăng một nhóm hỗ trợ**, nhưng chưa có dữ liệu năng lực hay hiệu quả can thiệp theo vùng.

### Phần A — Kiểm tra phép đọc dữ liệu

1. Tính tỷ lệ trễ của Đông, Tây, Nam và tỷ lệ gộp toàn bộ hồ sơ.
2. Nếu một biểu đồ chỉ sắp theo tỷ lệ trễ, người đọc có thể chọn nhầm khu vực nào cho bài toán **khối lượng**?
3. Khu vực nào đứng đầu **theo rate** và khu vực nào đứng đầu **theo count**?
4. So tỷ lệ gộp đúng với trung bình không trọng số của ba tỷ lệ; giải thích sai khác.
5. Có thể kết luận khu vực nào sẽ được **giảm nhiều hồ sơ trễ nhất sau khi tăng người** không? Những dữ liệu nào còn thiếu?

### Phần B — Thiết kế nghiên cứu với người đọc

6. Viết một **decision contract** ngắn cho trưởng ca vận hành: người đọc, hành động, chỉ số, điều kiện không đủ bằng chứng.
7. Soạn hai câu hỏi kiểm thử **trung lập** để kiểm tra rate và count mà không đọc trước đáp án.
8. Đề xuất **một phiên bản biểu đồ** phù hợp cho cả hai quyết định và một cách xử lý khi xem trên mobile.
9. Viết rubric ngắn phân biệt trả lời đúng do **hiểu đúng**, đúng do **đoán** và nói **“chưa đủ dữ liệu”** có căn cứ.
10. Nếu so A rate-only và B dual-panel, chọn between- hay within-subjects cho câu hỏi “người đọc lần đầu có chọn đúng không”, và giải thích lựa chọn.
11. Đề xuất ít nhất bốn metric của buổi thử, trong đó có một metric phát hiện **overconfidence**.
12. Nêu hai loại lỗi accessibility cần thử bằng thao tác thực.

### Phần C — Đọc kết quả nghiên cứu giả định khác

Một nghiên cứu minh họa khác có **10 người mỗi biến thể**, cùng nhiệm vụ tìm vùng có số hồ sơ trễ lớn nhất. Kết quả:
- Bản A: **6/10** trả lời đúng, thời gian đọc trung vị **82 giây**.
- Bản B: **8/10** trả lời đúng, thời gian đọc trung vị **58 giây**.

13. Tính correctness hai bản, chênh B−A tính theo **điểm phần trăm** và chênh trung vị thời gian.
14. Có thể kết luận B cải thiện **chắc chắn 20 pp** trong quần thể người đọc không? Vì sao?
15. Giả sử B được người vận hành thử trên desktop nhưng A được người sản phẩm thử trên mobile. Kết quả có quy được cho thiết kế không?
16. Một người nói “Tôi thấy Tây 30%, vậy Tây có nhiều hồ sơ trễ nhất.” Hãy chỉ ra loại lỗi và cách chart có thể sửa.
17. Viết một kết luận ngắn giúp quyết định **nên sửa chart và nghiên cứu tiếp thế nào**, không quảng cáo quá mức.

**Tự làm trước khi xem đáp án.** Với các câu tác động can thiệp, “chưa đủ dữ liệu” có thể là đáp án đúng nếu được giải thích đúng.

## 22. Lời giải bài tập và cách lập luận

### Đáp án phần A — Đúng dữ liệu, đúng quyết định

**1. Tỷ lệ theo khu vực:**

\[
r_{\mathrm{Đông}}=\frac{180}{1.000}
=\boxed{18\%}.
\]

\[
r_{\mathrm{Tây}}=\frac{120}{400}
=\boxed{30\%}.
\]

\[
r_{\mathrm{Nam}}=\frac{160}{800}
=\boxed{20\%}.
\]

Tỷ lệ gộp theo yêu cầu:

\[
r_{\mathrm{all}}
=\frac{180+120+160}{1.000+400+800}
=\frac{460}{2.200}
\approx\boxed{20{,}91\%}.
\]

**2–3. Xếp hạng khác nhau:**
- **Rate cao nhất:** **Tây 30%**, nhưng chỉ có **120 hồ sơ trễ**.
- **Count cao nhất:** **Đông 180 hồ sơ trễ**, tỷ lệ **18%**.
- **Nam:** 160 hồ sơ trễ, tỷ lệ 20%.

Một chart rate-only dễ khiến người đọc **chọn Tây** khi câu hỏi là số hồ sơ trễ nhiều nhất, trong khi đáp án đúng là **Đông**.

**4. Trung bình không trọng số:**

\[
(18+30+20)/3\approx\boxed{22{,}67\%}.
\]

Con số này khác **20,91%** vì ba vùng có lượng yêu cầu lần lượt 1.000, 400 và 800. Tỷ lệ toàn bộ hồ sơ phải tính từ **tổng tử số/tổng mẫu số**, không bình quân ba tỷ lệ vùng như thể ba mẫu số bằng nhau.

**5. Hiệu quả can thiệp:** **Chưa thể kết luận** vùng nào sẽ giảm nhiều hồ sơ trễ nhất khi có thêm một nhóm hỗ trợ. Cần năng lực đội hỗ trợ, tỷ lệ hồ sơ có thể xử lý thêm, nguyên nhân trễ, thời gian và chi phí, mức độ phức tạp cũng như giả định/tài liệu chứng minh hiệu quả. Count hiện tại chỉ giúp **định hướng nơi xem workload**, không là ước lượng nhân quả của việc tăng người.

### Đáp án phần B — Thiết kế kiểm thử

**6. Decision contract mẫu:** “Trưởng ca vận hành dùng báo cáo cuối ngày để xác định vùng có **số hồ sơ trễ nhiều nhất** cần ưu tiên xem tồn đọng; dùng tỷ lệ trễ để phân biệt rủi ro SLA. Không kết luận nơi tăng người hiệu quả nhất khi chưa có dữ liệu năng suất/hiệu quả. Chart phải có ngày chốt, định nghĩa trễ 24 giờ, n và k mỗi vùng.”

**7. Hai nhiệm vụ trung lập:**
- “Theo biểu đồ, nơi nào có **tỷ lệ yêu cầu trễ cao nhất**, và tỷ lệ ấy tính trên bao nhiêu yêu cầu?”
- “Theo biểu đồ, nơi nào có **số yêu cầu trễ tuyệt đối lớn nhất**, và đó là bao nhiêu hồ sơ?”

Không nói “hãy nhớ nhìn Đông” hoặc “đây là bản cải tiến” trước nhiệm vụ.

**8. Một thiết kế:** Hai panel **rate và count**, mỗi panel sắp độc lập theo giá trị, có nhãn trực tiếp **30% (120/400)** và **180 hồ sơ**. Màn hình nhỏ có thể xếp **hai panel dọc** cùng một bảng tóm tắt thay vì giấu count hoàn toàn sau hover; thử touch/keyboard và mức phóng.

**9. Rubric:** Ghi đúng cả đối tượng và số, cùng giải thích “count hay rate” mới là **hiểu đúng đầy đủ**; đúng tên nhưng lý do sai được gắn **“đúng kết quả, sai cách hiểu”**; nếu nhiệm vụ là dự báo hiệu quả tăng người, “chưa đủ dữ liệu vì thiếu năng lực/hiệu quả” là **đúng về giới hạn quyết định**.

**10. Between-subjects** phù hợp cho **lần đọc đầu** vì người xem A không truyền đáp án sang lượt xem B. Nếu dùng within-subjects để nghiên cứu chi tiết thao tác, phải **counterbalance** và dùng bộ dữ liệu tương đương khác con số, xử lý dữ liệu cặp.

**11. Metric ví dụ:** tỷ lệ T1 đúng, tỷ lệ T2 đúng, thời gian hoàn thành, evidence quality 0–2, tỷ lệ tự tin ≥80 nhưng sai, tỷ lệ nhận diện thiếu dữ liệu trong T4, số lần phải mở tooltip.

**12. Accessibility:** Thử đọc count bằng **bàn phím/screen reader khi tooltip cần hover**, và thử chart ở **màn hình nhỏ/phóng lớn** để bảo đảm nhãn không bị cắt. Cũng có thể thử chế độ thang xám/độ tương phản.

### Đáp án phần C — Đánh giá đúng mức bằng chứng

**13. Correctness:** A = \(6/10=\boxed{60\%}\), B = \(8/10=\boxed{80\%}\). Hiệu:

\[
80\%-60\%=\boxed{+20\text{ điểm phần trăm}}.
\]

Trung vị thời gian của B thấp hơn A \(58-82=\boxed{-24\text{ giây}}\).

**14. Không.** +20 pp chỉ là **chênh quan sát trong mẫu 20 người**. Mẫu nhỏ, sai số lấy mẫu lớn, chưa đánh giá CI/power và mức đại diện; không được báo cải thiện chắc chắn +20 pp trong toàn bộ người đọc. Cũng không lấy giảm trung vị 24 giây làm bằng chứng mọi người đều nhanh hơn.

**15. Không quy riêng cho thiết kế.** Khác biệt vai trò và thiết bị bị **confounded** với biến thể A/B. Phải cân bằng hoặc randomize theo vai trò/thiết bị, hoặc thiết kế phân tích phù hợp, rồi thử lại.

**16. Lỗi:** nhầm **tỷ lệ trễ** với **số hồ sơ trễ** (rate/count confusion). Sửa bằng count hiển thị trực tiếp, hai trục/nhãn tách biệt, n rõ, tiêu đề chỉ rõ chart đang xếp theo gì, và test lại nhiệm vụ chọn Đông theo count.

**17. Kết luận mẫu:** “Trong mẫu minh họa nhỏ, B cho nhiều câu trả lời đúng hơn và thời gian trung vị ngắn hơn, nhưng chưa đủ để khẳng định mức cải thiện chính xác cho toàn quần thể. Cần ưu tiên hiển thị count và mẫu số trực tiếp, kiểm tra trên người đọc đúng vai trò/thiết bị, thử cả nhiệm vụ rate và điều kiện thiếu dữ liệu, ghi phiên bản chart và tiến hành nghiên cứu xác nhận khi cần.”

### Bài học từ phần tự đối chiếu

Trong cả ba tình huống:
- **Rate và count** đúng cùng lúc nhưng hỗ trợ **hai quyết định khác nhau**.
- **Thống kê mô tả** không tự dự báo được hiệu quả của một hành động can thiệp.
- **Tỷ lệ đúng trong một mẫu nhỏ** không tự chứng minh lợi ích toàn quần thể.
- **Biểu đồ có thể được cải tiến theo bằng chứng**, nhưng cần thử lại cùng nhiệm vụ và đúng người đọc thay vì chỉ nghe nhận xét về màu sắc.

## 23. Checklist kiểm tra biểu đồ theo đúng quyết định

- [ ] Câu hỏi kinh doanh và **hành động sau khi đọc** được viết rõ trước khi vẽ.
- [ ] Đã xác định vai trò, kiến thức, thiết bị và thời gian của người đọc.
- [ ] Có **decision contract** nêu mục tiêu, tiêu chí, ràng buộc và trường hợp chưa đủ thông tin.
- [ ] Biểu đồ được chọn theo **tác vụ**, không theo sở thích thư viện hoặc trào lưu.
- [ ] Đã xác nhận tử số, mẫu số, đơn vị, eligibility, cửa sổ và thời điểm chốt.
- [ ] Không nhầm tỷ lệ gộp với trung bình không trọng số của các nhóm.
- [ ] Phân biệt rõ **rate, count, % và điểm phần trăm** khi áp dụng.
- [ ] Có cảnh báo khi dữ liệu chưa trưởng thành, thiếu nguồn hoặc cần kiểm toán.
- [ ] Đã quyết định khi nào cần CI/độ bất định và giải thích đúng đối tượng suy luận.
- [ ] Không đưa kết luận nhân quả chỉ từ chart mô tả nếu chưa có thiết kế nhận diện.
- [ ] Có bộ **nhiệm vụ thử** liên quan trực tiếp tới quyết định thật.
- [ ] Đáp án chuẩn và rubric được tạo từ nguồn độc lập với cách chart hiển thị.
- [ ] Có nhiệm vụ đo khả năng phát hiện **quyết định chưa đủ thông tin**.
- [ ] Câu giao nhiệm vụ trung lập, không đọc đáp án hoặc giới thiệu “bản tốt hơn”.
- [ ] Phân biệt data QA, reading comprehension và decision quality.
- [ ] Chọn moderated/unmoderated/between/within theo mục tiêu.
- [ ] Nếu trong cùng người thử hai phiên bản, có xử lý **order và learning effects**.
- [ ] Tuyển người đại diện vai trò và bối cảnh chính, không chỉ tác giả chart.
- [ ] Đã pilot câu hỏi và xử lý trường hợp đề bài mơ hồ.
- [ ] Không gộp kết quả pilot sau khi sửa đề với vòng chính tùy tiện.
- [ ] Đã ghi participant ID, chart version, task, answer, lý do và thiết bị.
- [ ] Có metric correctness, thời gian, evidence quality và error taxonomy.
- [ ] Có ghi trường hợp **tự tin cao nhưng sai** và người biết đòi thông tin bổ sung.
- [ ] Cỡ mẫu và suy luận phù hợp mục tiêu **khám phá** hay **xác nhận**.
- [ ] Không coi các câu trả lời lặp của cùng người là người độc lập.
- [ ] Không suy “không có khác biệt” chỉ vì p-value không nhỏ ở mẫu bé.
- [ ] Chart có nhãn và đơn vị trực tiếp, không dùng **màu đơn độc** mang thông tin.
- [ ] Tooltip quan trọng truy cập được bằng mouse, keyboard và touch khi cần.
- [ ] Đã thử màn hình nhỏ, mức phóng lớn và công nghệ hỗ trợ phù hợp.
- [ ] Có bảng dữ liệu hoặc diễn giải văn bản thay thế khi cần.
- [ ] Kết quả được phân theo vai trò/thiết bị khi có rủi ro khác biệt quan trọng.
- [ ] Các lỗi được ưu tiên theo **hậu quả quyết định**, không chỉ tần suất phàn nàn.
- [ ] Khi sửa, giữ nhật ký giả thuyết, thay đổi và tiêu chí đánh giá lại.
- [ ] Có thử lại với người chưa biết đáp án hoặc bộ dữ liệu tương đương.
- [ ] Báo cáo phân biệt **đã quan sát**, **còn giả thuyết** và **chưa đủ bằng chứng**.
- [ ] Quyền truy cập, consent và thời hạn giữ dữ liệu nghiên cứu được tôn trọng.
- [ ] Kết luận cuối nêu rõ **biểu đồ dùng được cho ai, cho quyết định nào, khi nào phải kiểm tra thêm**.

**Ghi nhớ:** Kiểm tra biểu đồ không kết thúc ở câu “người dùng có thích không?”. Một biểu đồ thực sự hữu ích phải giúp người đọc **chọn đúng chỉ số, đọc đúng mẫu số, hiểu giới hạn của dữ liệu và thực hiện đúng nhiệm vụ kinh doanh**. Trong DATA_ANALYTICS, hãy thử chart bằng câu hỏi quyết định thực tế, quan sát cả lỗi tự tin cao, cải tiến dựa trên kết quả và chỉ khuyến nghị dùng biểu đồ trong phạm vi đã được kiểm chứng.
