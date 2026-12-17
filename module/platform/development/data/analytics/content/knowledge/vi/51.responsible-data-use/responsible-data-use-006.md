# Nhận diện xung đột lợi ích và áp lực chọn kết quả có lợi

Một phân tích có thể đúng về mặt tính toán nhưng vẫn dẫn đến quyết định sai nếu người thực hiện chịu áp lực chỉ trình bày kết quả có lợi cho một cá nhân, nhóm hoặc nhà tài trợ. Áp lực đó có thể xuất hiện dưới dạng yêu cầu bỏ một chỉ số bất lợi, đổi mẫu phân tích sau khi xem kết quả, chỉ chọn phân khúc có uplift cao, hoặc trì hoãn công bố cho đến khi có con số “đẹp” hơn.

Trong DATA_ANALYTICS, trách nhiệm của người phân tích không dừng ở việc chạy đúng Python hoặc R. Người phân tích phải nhận diện lợi ích có thể làm lệch phán đoán, công khai xung đột phù hợp, bảo vệ tính toàn vẹn của phương pháp và trình bày đầy đủ bằng chứng để người ra quyết định hiểu cả lợi ích lẫn rủi ro. Một quyết định kinh doanh có thể chấp nhận đánh đổi; báo cáo phân tích không được làm sai lệch bằng chứng để hợp thức hóa quyết định đó.

Bài **“Nhận diện xung đột lợi ích và áp lực chọn kết quả có lợi”** thuộc chương **Trách nhiệm với dữ liệu**, module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Tình huống, số liệu, vai trò và tên chỉ số trong bài đều là ví dụ giả định, được tạo để học tập.** Không có dữ liệu khách hàng hoặc dữ liệu nội bộ thật được sử dụng. Đoạn mã Python minh họa cách kiểm tra tính đầy đủ của báo cáo; chưa được thực thi trong lượt soạn bài. Nội dung này là hướng dẫn phân tích có trách nhiệm, không thay thế quy trình pháp lý, nhân sự hoặc khiếu nại chính thức của tổ chức.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt xung đột lợi ích thực tế, tiềm ẩn và cảm nhận.
2. Nhận diện lợi ích tài chính, nghề nghiệp, quan hệ và danh tiếng có thể ảnh hưởng đến phân tích.
3. Nhận ra áp lực chọn chỉ số, phân khúc, thời gian hoặc mô hình có lợi cho một kết luận định trước.
4. Phân biệt phân tích xác nhận với phân tích khám phá sau khi xem dữ liệu.
5. Giải thích các hành vi như p-hacking, cherry-picking, optional stopping và selective reporting.
6. Khóa câu hỏi, metric chính, guardrail, mẫu phân tích và quy tắc dừng trước khi xem kết quả.
7. Ghi lại thay đổi kế hoạch, lý do, thời điểm và người phê duyệt.
8. Báo cáo kết quả dương, âm, không rõ ràng và không có ý nghĩa thống kê một cách cân bằng.
9. Công khai xung đột phù hợp và đề xuất biện pháp giảm thiểu.
10. Phản hồi chuyên nghiệp khi bị yêu cầu loại bỏ hoặc diễn giải sai bằng chứng.
11. Biết khi nào cần reviewer độc lập, data owner, quản lý rủi ro hoặc kênh escalation.
12. Tạo dấu vết kiểm toán để người khác có thể tái lập và đánh giá quyết định.

## 2. Xung đột lợi ích là gì?

Xung đột lợi ích xảy ra khi một lợi ích riêng hoặc trách nhiệm khác có thể làm ảnh hưởng, hoặc tạo cảm nhận hợp lý rằng nó ảnh hưởng, đến sự khách quan trong một nhiệm vụ chuyên môn. Có xung đột không tự động chứng minh một người đã hành xử sai. Điều quan trọng là nhận diện, công khai theo quy định và quản lý xung đột trước khi nó làm suy giảm chất lượng quyết định.

### 2.1. Ba trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Ví dụ trong phân tích |
| --- | --- | --- |
| **Thực tế (actual)** | Lợi ích đang trực tiếp cạnh tranh với trách nhiệm hiện tại | Analyst được thưởng theo uplift của chiến dịch mà mình tự đánh giá |
| **Tiềm ẩn (potential)** | Chưa tác động trực tiếp nhưng có thể phát sinh khi vai trò hoặc lợi ích thay đổi | Analyst đang tham gia tuyển chọn vendor và sắp đánh giá hiệu quả vendor đó |
| **Cảm nhận (perceived)** | Người quan sát hợp lý có thể nghi ngờ tính độc lập dù chưa có bằng chứng thiên vị | Báo cáo do chính nhóm xây sản phẩm duy nhất xác nhận, trong khi kết quả ảnh hưởng đến đánh giá nhóm |

Không nên chỉ xử lý xung đột khi đã chứng minh được thiên vị. Việc công khai sớm giúp nhóm lựa chọn biện pháp phù hợp mà không quy kết động cơ cá nhân.

### 2.2. Nguồn xung đột thường gặp

- **Tài chính:** thưởng, hoa hồng, cổ phần, phí tư vấn, hợp đồng vendor hoặc ngân sách phụ thuộc kết quả.
- **Nghề nghiệp:** thăng chức, đánh giá hiệu suất, quyền sở hữu dự án, cam kết đã trình bày với lãnh đạo.
- **Quan hệ:** bạn bè, người thân, quan hệ quản lý, nhóm đã cùng xây dựng giải pháp hoặc vendor quen biết.
- **Danh tiếng:** muốn bảo vệ một dự án đã quảng bá, tránh thừa nhận giả định trước đây sai.
- **Quyền lực:** người yêu cầu phân tích cũng là người quyết định lương, đánh giá hoặc cơ hội của analyst.
- **Vai trò kép:** cùng một người thiết kế metric, triển khai can thiệp, chọn dữ liệu và tự xác nhận kết quả.
- **Thời hạn:** deadline công bố, ra mắt hoặc họp điều hành tạo áp lực bỏ qua kiểm tra cần thiết.

Một lợi ích không cần phải là khoản tiền trực tiếp mới tạo ra xung đột. Mong muốn bảo vệ uy tín, quan hệ hoặc cam kết cũng có thể làm thay đổi cách đặt câu hỏi và lựa chọn bằng chứng.

## 3. Áp lực chọn kết quả có lợi xuất hiện như thế nào?

Áp lực đôi khi được diễn đạt thẳng: “Chỉ đưa số tích cực vào slide.” Nhưng thường nó xuất hiện qua những yêu cầu tưởng như hợp lý:

- “Thử một cửa sổ thời gian khác; cửa sổ này chưa thể hiện hết tác động.”
- “Chỉ báo cáo nhóm khách hàng phản hồi tốt.”
- “Tạm bỏ chỉ số hủy vì nó không thuộc mục tiêu chính.”
- “Chạy thêm vài biến thể cho đến khi có kết quả rõ ràng.”
- “Đừng đưa khoảng tin cậy vào, lãnh đạo chỉ cần một con số.”
- “Chuyển kết quả của phân tích khám phá thành headline của toàn bộ thử nghiệm.”
- “Không cần ghi rằng phân khúc được chọn sau khi xem kết quả.”
- “Nếu kết quả chưa có ý nghĩa, tiếp tục lấy mẫu cho đến khi đạt.”

Một yêu cầu thay đổi phân tích có thể có lý do chính đáng. Vấn đề nằm ở việc thay đổi có được ghi nhận, có được áp dụng nhất quán và có bị trình bày như thể đã được xác định từ trước hay không.

### 3.1. Phân biệt thay đổi hợp lệ và thay đổi có nguy cơ thiên vị

| Thay đổi | Có thể hợp lệ khi | Có nguy cơ khi |
| --- | --- | --- |
| Sửa lỗi dữ liệu | Có bằng chứng nguồn sai và quy tắc sửa được ghi lại | Chỉ sửa các dòng làm giảm hiệu quả |
| Đổi metric | Câu hỏi kinh doanh hoặc metric contract thực sự thay đổi | Đổi sau khi thấy metric cũ bất lợi |
| Thêm phân khúc | Có giả thuyết mới, ghi là exploratory và kiểm chứng tiếp | Chỉ chọn phân khúc có kết quả đẹp rồi khái quát |
| Kéo dài thời gian | Có kế hoạch sequential hoặc quy tắc dừng hợp lệ | Liên tục xem p-value rồi dừng khi có ý nghĩa |
| Loại ngoại lệ | Có tiêu chí chất lượng độc lập, áp dụng cho cả hai nhóm | Loại quan sát bất lợi của riêng một nhóm |
| Đổi mô hình | Có lý do phương pháp, kiểm tra độ nhạy và báo phiên bản | Thử nhiều mô hình rồi chỉ công bố mô hình thuận lợi |

**Không suy đoán động cơ chỉ từ một thay đổi.** Hãy yêu cầu lý do, bằng chứng, thời điểm và cách ghi nhận. Cùng một thay đổi có thể là sửa lỗi cần thiết hoặc là lựa chọn có nguy cơ thiên vị tùy vào hoàn cảnh.

## 4. Tình huống thực hành: thử nghiệm nhắc chủ nhà xác nhận yêu cầu

Một nhóm giả định thử nghiệm tính năng nhắc chủ nhà phản hồi yêu cầu đặt chỗ. Nhóm Product muốn tăng tỷ lệ booking; Operations quan tâm đến hủy và khiếu nại. Một nhà cung cấp thông báo có thể giúp tăng chuyển đổi. Nhà tài trợ dự án đã cam kết với lãnh đạo rằng thử nghiệm sẽ tạo uplift.

Một analyst tham gia từ đầu: cùng nhóm chọn vendor, thiết kế metric, phân tích thử nghiệm và chuẩn bị báo cáo. Trong kỳ đánh giá hiệu suất, analyst cũng được giao mục tiêu chứng minh dự án có tác động tích cực.

Đây là xung đột cần được công khai và giảm thiểu. Nó chưa chứng minh analyst đã làm sai, nhưng có thể ảnh hưởng đến việc lựa chọn chỉ số, phân tích phân khúc hoặc cách diễn giải kết quả.

### 4.1. Kế hoạch thử nghiệm đã chốt trước khi xem kết quả

Giả sử thử nghiệm ngẫu nhiên theo người dùng đủ điều kiện, chia đều vào hai nhóm:

- Control: 10.000 người dùng đủ điều kiện.
- Treatment: 10.000 người dùng đủ điều kiện.
- Primary metric: confirmed booking trong 7 ngày trên tổng số người dùng được phân nhóm đủ điều kiện.
- Guardrail 1: yêu cầu bị hủy trong 14 ngày trên tổng số người dùng đủ điều kiện.
- Guardrail 2: phát sinh liên hệ hỗ trợ trong 7 ngày trên tổng số người dùng đủ điều kiện.
- Cửa sổ enrollment, outcome, timezone, quy tắc loại trừ và thời điểm chốt dữ liệu được khóa trước khi đọc kết quả.
- Phân tích chính theo nhóm được phân ngẫu nhiên (intention-to-treat); mức độ thực sự nhận được thông báo được báo cáo riêng.

### 4.2. Kết quả tổng hợp của ví dụ

| Metric | Control | Treatment | Chênh lệch Treatment − Control |
| --- | ---: | ---: | ---: |
| Eligible users | 10.000 | 10.000 | — |
| Confirmed booking trong 7 ngày | 2.000/10.000 = 20,00% | 2.120/10.000 = 21,20% | **+1,20 điểm phần trăm** |
| Hủy trong 14 ngày | 100/10.000 = 1,00% | 159/10.000 = 1,59% | **+0,59 điểm phần trăm** |
| Liên hệ hỗ trợ trong 7 ngày | 80/10.000 = 0,80% | 110/10.000 = 1,10% | **+0,30 điểm phần trăm** |

Các tỷ lệ trong bảng đều dùng mẫu số 10.000 người dùng đủ điều kiện. Đây là số liệu mô tả giả định; trước khi kết luận phải tính khoảng bất định, kiểm tra randomization, maturity, chất lượng dữ liệu và phương pháp suy luận phù hợp.

### 4.3. Phân khúc theo trạng thái người dùng

Sau khi nhìn kết quả tổng, nhóm thử phân tách người dùng mới và người dùng quay lại:

| Phân khúc | Control | Treatment | Chênh lệch |
| --- | ---: | ---: | ---: |
| Người dùng mới | 600/4.000 = 15,00% | 760/4.000 = 19,00% | **+4,00 điểm phần trăm** |
| Người dùng quay lại | 1.400/6.000 = 23,33% | 1.360/6.000 = 22,67% | **−0,67 điểm phần trăm** |

Hai phân khúc cộng lại đúng tổng số booking ở bảng trên. Nhưng giả sử phân khúc này không nằm trong kế hoạch phân tích đã khóa. Khi đó kết quả phân khúc là **khám phá hậu nghiệm**, không phải bằng chứng xác nhận rằng tính năng chắc chắn chỉ hiệu quả với người dùng mới.

Không kết luận có khác biệt giữa hai phân khúc chỉ vì một phân khúc có kết quả “có ý nghĩa” còn phân khúc kia “không có ý nghĩa”. Cần ước lượng trực tiếp chênh lệch hiệu ứng giữa các phân khúc (interaction/effect modification), xem khoảng bất định và xử lý việc đã thử nhiều phân khúc. Nếu phân khúc được chọn sau khi xem dữ liệu, kết quả vẫn là exploratory và cần được kiểm chứng độc lập.

### 4.4. Áp lực và xung đột trong tình huống

Nhà tài trợ yêu cầu slide chỉ trình bày uplift +4,00 điểm phần trăm ở người dùng mới. Nhóm đề nghị bỏ chỉ số hủy và liên hệ hỗ trợ vì “đó không phải KPI tăng trưởng”. Analyst có thể nhận thưởng nếu dự án được công nhận thành công. Vendor cũng muốn dùng kết quả để quảng bá dịch vụ.

Có ít nhất bốn vấn đề:

1. **Lợi ích nghề nghiệp:** analyst có thể được lợi khi báo cáo kết quả tích cực.
2. **Vai trò kép:** analyst vừa tham gia lựa chọn vendor vừa đánh giá hiệu quả vendor.
3. **Selective reporting:** chỉ chọn phân khúc có kết quả thuận lợi và bỏ guardrail.
4. **Khái quát quá mức:** kết quả hậu nghiệm được trình bày như kết luận đã xác nhận trước.

Cách xử lý là công khai xung đột, giữ nguyên báo cáo primary và guardrail, gắn nhãn phân tích phân khúc là exploratory, yêu cầu review độc lập và thiết kế thử nghiệm xác nhận nếu muốn ra quyết định nhắm riêng người dùng mới.

## 5. Những cách làm sai lệch bằng chứng cần nhận diện

### 5.1. Cherry-picking — chỉ chọn kết quả thuận lợi

Cherry-picking là chỉ trình bày các chỉ số, nhóm hoặc khoảng thời gian ủng hộ kết luận mong muốn, trong khi bỏ qua các kết quả liên quan khác.

Ví dụ: báo cáo booking uplift ở người dùng mới nhưng không nêu kết quả người dùng quay lại và guardrail hủy. Cách trình bày đó tạo ấn tượng tính năng có hiệu quả rộng hơn bằng chứng thực tế.

Cách xử lý:

- Công bố primary metric đã định trước.
- Liệt kê toàn bộ guardrail liên quan.
- Đánh dấu rõ kết quả exploratory.
- Nêu các kết quả bất lợi hoặc không rõ ràng.
- Không chọn headline chỉ dựa trên phân khúc có estimate lớn nhất.

### 5.2. P-hacking và thử nhiều biến thể

P-hacking xảy ra khi người phân tích thử nhiều cách lọc, metric, mô hình hoặc khoảng thời gian rồi chỉ giữ cách cho kết quả có ý nghĩa hoặc thuận lợi. Nếu mỗi phép thử dùng ngưỡng sai lầm riêng mà không điều chỉnh, xác suất có ít nhất một kết quả dương tính giả tăng lên.

Các lựa chọn có thể bị thử lặp lại:

- Nhiều định nghĩa booking thành công.
- Nhiều cửa sổ 1, 3, 7, 14 hoặc 30 ngày.
- Nhiều phân khúc theo thiết bị, khu vực, loại chủ nhà.
- Nhiều cách xử lý ngoại lệ.
- Nhiều mô hình và tập biến.
- Nhiều ngày chốt dữ liệu.

Không phải mọi phân tích nhiều biến thể đều sai. Phân tích khám phá hữu ích để tạo giả thuyết. Nhưng số lượng phép thử, tiêu chí lựa chọn và cách xử lý multiple comparisons phải được ghi rõ; kết quả được chọn sau khám phá cần xác nhận trên dữ liệu độc lập hoặc thử nghiệm mới.

Với một họ kiểm định xác nhận, có thể dùng điều chỉnh kiểm soát family-wise error như Holm/Bonferroni; với mục tiêu khám phá nhiều tín hiệu, có thể cân nhắc kiểm soát false discovery rate như Benjamini–Hochberg. Chọn phương pháp theo mục tiêu và kế hoạch trước khi diễn giải; không chọn phương pháp sau khi xem cách nào giữ lại nhiều kết quả thuận lợi hơn.

### 5.3. Optional stopping — dừng khi thấy kết quả mong muốn

Nếu liên tục xem p-value hoặc khoảng tin cậy rồi dừng ngay khi kết quả đạt ngưỡng, sai số loại I của phương pháp kiểm định cố định có thể không còn được kiểm soát như dự định.

Giải pháp:

- Chốt sample size và thời điểm kết thúc trước.
- Nếu cần xem dữ liệu định kỳ, thiết kế sequential testing với alpha-spending hoặc phương pháp phù hợp.
- Không dùng quy tắc dừng chưa được định nghĩa.
- Ghi số lần xem kết quả và mọi quyết định dừng.
- Nếu đã dừng không theo kế hoạch, báo rõ và coi kết quả là exploratory.

### 5.4. HARKing — tạo giả thuyết sau khi biết kết quả

HARKing là trình bày một giả thuyết được tạo ra sau khi xem dữ liệu như thể nó đã được đặt ra trước đó.

Ví dụ: sau khi thấy người dùng mới có uplift lớn, nhóm viết rằng “ngay từ đầu chúng tôi dự đoán tính năng chỉ hiệu quả với người dùng mới”, dù tài liệu kế hoạch không hề có giả thuyết đó.

Cách xử lý: lưu timestamp của analysis plan; tách giả thuyết xác nhận và giả thuyết phát sinh; không sửa lịch sử tài liệu. Một giả thuyết mới có thể có giá trị, nhưng cần được kiểm chứng trong lần phân tích hoặc thử nghiệm tiếp theo.

### 5.5. Thay denominator, loại mẫu và đổi metric sau khi xem kết quả

Một số thao tác làm kết quả trông tốt hơn:

- Loại người dùng không nhận được thông báo khỏi nhóm treatment nhưng vẫn giữ họ trong control.
- Chỉ tính request có đủ event booking thay vì toàn bộ eligible requests.
- Chỉ giữ người dùng hoạt động sau khi treatment bắt đầu.
- Đổi từ conversion per eligible user sang conversion per exposed user mà không nói rõ.
- Thay cửa sổ 7 ngày bằng 3 ngày vì metric 3 ngày cho kết quả cao hơn.

Một thay đổi có thể hợp lệ trong một estimand khác, nhưng phải nêu rõ population, denominator, thời điểm và lý do. Phân tích chính theo random assignment không được âm thầm thay bằng phân tích chỉ trên người thực sự exposed.

### 5.6. Chọn cách xử lý missing/outlier có lợi

Loại missing, winsorize, capping hoặc thay giá trị có thể ảnh hưởng đến kết quả. Không được chọn quy tắc chỉ vì nó tạo uplift mong muốn.

Cần lưu:

- Quy tắc xử lý được xác định trước hay sau khi xem kết quả.
- Số dòng bị ảnh hưởng theo từng arm.
- Kết quả trước và sau xử lý trong sensitivity analysis.
- Lý do nghiệp vụ hoặc kỹ thuật.
- Người phê duyệt nếu thay đổi metric contract.

## 6. Bảo vệ tính toàn vẹn của kế hoạch phân tích

### 6.1. Khóa analysis plan trước khi xem outcome

Một analysis plan tối thiểu nên có:

| Nội dung | Cần ghi |
| --- | --- |
| Câu hỏi quyết định | Quyết định nào sẽ dùng kết quả |
| Hypothesis | Treatment dự kiến tác động gì, theo hướng nào |
| Primary metric | Một metric chính, định nghĩa và đơn vị |
| Guardrails | Chỉ số rủi ro và ngưỡng chấp nhận |
| Population | Điều kiện eligibility và đơn vị phân tích |
| Randomization | Đơn vị phân nhóm và cách assignment |
| Denominator | Tập đối tượng được tính |
| Time windows | Enrollment, outcome, maturity và as-of |
| Exclusions | Quy tắc loại trừ được định trước |
| Sample size/stopping | Cỡ mẫu, power, alpha và quy tắc dừng |
| Subgroups | Phân khúc xác nhận đã định trước |
| Statistical method | Estimand, estimator, interval và multiple-testing plan |
| Ownership | Analyst, reviewer, data owner và approver |
| Version | Timestamp, người phê duyệt và phiên bản |

Analysis plan không phải tài liệu bất biến trước lỗi dữ liệu hoặc thay đổi kinh doanh. Nếu cần sửa, lưu bản cũ, tạo version mới, nêu lý do và đánh dấu thay đổi là trước hay sau khi xem outcome.

### 6.2. Tách confirmatory và exploratory

| Loại phân tích | Mục đích | Cách báo cáo |
| --- | --- | --- |
| **Confirmatory** | Kiểm tra giả thuyết và phương pháp đã chốt | Nêu rõ plan, primary, guardrails và phương pháp |
| **Exploratory** | Tìm pattern, tạo giả thuyết mới | Gắn nhãn exploratory, nêu số phép thử và giới hạn |
| **Sensitivity** | Kiểm tra độ bền trước giả định hợp lý | Báo toàn bộ kịch bản đã định nghĩa và kết quả |
| **Post-hoc subgroup** | Khám phá khác biệt theo phân khúc sau khi thấy dữ liệu | Không khái quát thành kết luận xác nhận nếu chưa kiểm chứng |

Một kết quả khám phá tốt không cần bị loại bỏ. Nó chỉ cần được gọi đúng tên và không bị nâng cấp thành bằng chứng mạnh hơn thiết kế cho phép.

### 6.3. Quản lý thay đổi bằng decision log

Mỗi thay đổi nên ghi:

- Mã thay đổi.
- Thời điểm yêu cầu và thời điểm thực hiện.
- Giá trị/quy tắc cũ và mới.
- Lý do và bằng chứng hỗ trợ.
- Kết quả đã được xem tại thời điểm thay đổi hay chưa.
- Người đề xuất, người review và người phê duyệt.
- Phân tích nào bị ảnh hưởng.
- Thay đổi có làm kết quả chuyển từ confirmatory sang exploratory không.

Ví dụ một dòng decision log:

| Change ID | Thời điểm | Thay đổi | Đã xem outcome? | Phân loại | Review |
| --- | --- | --- | --- | --- | --- |
| CHG-02 | Sau lần đọc kết quả đầu tiên | Bổ sung phân tích người dùng mới | Có | Exploratory/post-hoc | Reviewer độc lập xác nhận nhãn và giới hạn |

Không ghi đè analysis plan ban đầu. Nếu thay đổi sau khi đã xem outcome, phải giữ dấu vết đó trong báo cáo.

## 7. Công khai và quản lý xung đột lợi ích

### 7.1. Khi nào cần công khai?

Cần công khai theo quy trình của tổ chức khi một lợi ích hoặc quan hệ có thể ảnh hưởng đến vai trò phân tích, ví dụ:

- Có lợi ích tài chính hoặc thưởng gắn với kết quả.
- Tham gia lựa chọn hoặc đánh giá nhà cung cấp.
- Có quan hệ cá nhân với người đề xuất giải pháp.
- Là chủ sở hữu hoặc người trực tiếp triển khai tính năng được đánh giá.
- Đã cam kết công khai kết quả trước khi phân tích hoàn tất.
- Đang chịu áp lực từ người có quyền đánh giá công việc.

Công khai không có nghĩa phải phổ biến thông tin cá nhân cho mọi người. Chia sẻ đúng người có trách nhiệm xử lý xung đột, đúng mức cần thiết và qua kênh được tổ chức quy định.

### 7.2. Biện pháp giảm thiểu

| Xung đột/rủi ro | Biện pháp có thể áp dụng |
| --- | --- |
| Analyst nhận thưởng theo uplift | Reviewer độc lập xác nhận phương pháp và kết luận |
| Analyst chọn vendor rồi đánh giá vendor | Tách người chọn vendor và người review hiệu quả |
| Sponsor yêu cầu bỏ guardrail | Giữ metric contract; yêu cầu ghi nhận thay đổi bằng văn bản |
| Analyst sở hữu tính năng | Thêm reviewer không tham gia triển khai |
| Nhóm chỉ công bố kết quả tích cực | Bắt buộc báo cáo primary, guardrails và kết quả liên quan |
| Quyết định đã cam kết trước | Ghi rõ quyết định quản trị riêng với kết luận phân tích |
| Áp lực deadline | Báo cáo trạng thái preliminary và phần chưa đủ bằng chứng |

Không phải xung đột nào cũng cần loại analyst khỏi dự án. Biện pháp có thể là disclosure, review độc lập, phân tách quyền phê duyệt, chuyển một phần nhiệm vụ hoặc rút khỏi quyết định cụ thể. Người có thẩm quyền theo chính sách nội bộ quyết định cách xử lý phù hợp.

### 7.3. Ví dụ nội dung disclosure

Một disclosure ngắn có thể nêu sự kiện và biện pháp kiểm soát, không tự kết luận rằng bản thân đã hoặc chưa bị thiên vị:

> “Tôi đã tham gia nhóm đánh giá nhà cung cấp của giải pháp đang được phân tích trong giai đoạn lựa chọn. Kết quả thử nghiệm có thể ảnh hưởng đến đánh giá dự án và mục tiêu công việc của tôi. Tôi đề nghị một reviewer không tham gia lựa chọn vendor kiểm tra độc lập analysis plan, metric, exclusions và kết luận trước khi báo cáo được phê duyệt.”

Điều chỉnh nội dung theo sự kiện thực tế và quy trình disclosure của tổ chức. Chỉ chia sẻ với người có trách nhiệm xử lý xung đột; không đưa thông tin cá nhân không cần thiết vào báo cáo rộng.

## 8. Phản hồi khi bị yêu cầu chọn kết quả có lợi

Mục tiêu của phản hồi là giữ sự chính xác, bình tĩnh và có thể kiểm tra. Tránh quy kết động cơ hoặc tranh luận cá nhân. Hãy quay về metric contract, bằng chứng và dấu vết quyết định.

### 8.1. Một số cách phản hồi

| Yêu cầu | Cách phản hồi phù hợp |
| --- | --- |
| “Chỉ đưa phân khúc có uplift cao vào slide.” | “Tôi có thể trình bày phân khúc này như kết quả khám phá, đồng thời giữ kết quả tổng và các phân khúc liên quan để tránh khái quát quá mức.” |
| “Bỏ chỉ số hủy vì làm xấu câu chuyện.” | “Hủy là guardrail đã chốt. Tôi sẽ giữ nó trong phần kết quả và có thể tách mức độ ưu tiên trong phần tóm tắt.” |
| “Chạy thêm cho đến khi p-value dưới 0,05.” | “Nếu cần kéo dài mẫu, ta cần quy tắc sequential hoặc kế hoạch mới được phê duyệt trước lần xem tiếp theo.” |
| “Đổi denominator sang người đã nhận thông báo.” | “Đó là estimand khác với phân tích theo assignment. Tôi có thể báo cáo riêng, ghi rõ selection risk và không thay thế kết quả chính.” |
| “Đừng nhắc kết quả không thuận lợi.” | “Báo cáo cần phản ánh các kết quả liên quan. Tôi có thể trình bày ngắn gọn và giải thích tác động đến quyết định.” |
| “Hãy ghi giả thuyết này là đã định trước.” | “Tài liệu kế hoạch hiện tại không có giả thuyết đó. Tôi sẽ đánh dấu đây là giả thuyết hậu nghiệm và đề xuất kiểm chứng.” |

### 8.2. Khi áp lực tiếp tục

1. Lặp lại định nghĩa và kế hoạch đã được phê duyệt.
2. Gửi bản tóm tắt bằng văn bản về thay đổi được yêu cầu và ảnh hưởng đến kết luận.
3. Đề nghị reviewer độc lập hoặc người sở hữu phương pháp xem xét.
4. Nếu có nguy cơ làm sai lệch báo cáo, sử dụng kênh quản lý, ethics, risk, compliance hoặc speak-up theo chính sách nội bộ.
5. Lưu tài liệu, phiên bản và quyết định trong phạm vi được phép; không sao chép dữ liệu nhạy cảm sang nơi cá nhân.
6. Nếu chưa thể giải quyết, không ký xác nhận cho một kết luận mà mình biết là mô tả sai bằng chứng.

Nếu có nguy cơ trả đũa hoặc áp lực vượt thẩm quyền, hãy dùng kênh bảo vệ người báo cáo và tìm hướng dẫn từ bộ phận phù hợp. Không tự điều tra hoặc thu thập dữ liệu cá nhân ngoài phạm vi được giao.

## 9. Báo cáo cân bằng: không che kết quả bất lợi

Một báo cáo có trách nhiệm nên cho người đọc thấy:

- Câu hỏi kinh doanh và quyết định cần hỗ trợ.
- Analysis plan đã chốt, phiên bản và mọi thay đổi.
- Population, số lượng, denominator và exclusions.
- Primary metric và khoảng bất định.
- Guardrails, metric phụ và kết quả không thuận lợi.
- Phân tích phân khúc đã định trước và phân khúc khám phá.
- Mức độ hoàn chỉnh của dữ liệu, maturity và missingness.
- Phân tích sensitivity và giới hạn.
- Xung đột lợi ích đã được công khai theo đúng kênh.
- Kết luận, khuyến nghị, điều kiện và người phê duyệt.

### 9.1. Ngôn ngữ nên dùng

| Tránh viết | Nên viết |
| --- | --- |
| “Tính năng chắc chắn tăng booking.” | “Estimate booking tăng; cần xem interval, thiết kế và giới hạn suy luận.” |
| “Người dùng mới là phân khúc hiệu quả nhất.” | “Phân tích hậu nghiệm cho thấy estimate ở người dùng mới cao hơn; cần kiểm chứng xác nhận.” |
| “Không có tác động tiêu cực.” | “Chưa quan sát thấy bằng chứng rõ theo metric này; interval và power cần được xem xét.” |
| “Kết quả thất bại.” | “Primary chưa đạt tiêu chí đã định; các giả thuyết và nguyên nhân cần được đánh giá riêng.” |
| “Dữ liệu đã chứng minh ROI.” | “Ước lượng giá trị phụ thuộc giả định volume, contribution, chi phí và mức độ nhân quả.” |
| “Đã loại ngoại lệ.” | “Đã loại N dòng theo quy tắc X; số lượng theo arm và sensitivity được báo cáo.” |

Không dùng từ “không có tác động” chỉ vì kiểm định không có ý nghĩa thống kê. Không dùng “đã chứng minh” khi interval còn rộng hoặc thiết kế không nhận diện được tác động nhân quả.

## 10. Ví dụ định lượng: giữ cả primary, guardrail và economics

Dùng lại số liệu tổng hợp ở mục4. Primary point estimate tăng1,20 điểm phần trăm, tương đương 120 booking tăng thêm trên 10.000 người dùng treatment so với tỷ lệ control nếu áp dụng counterfactual đơn giản. Nhưng guardrail hủy tăng0,59 điểm phần trăm và liên hệ hỗ trợ tăng0,30 điểm phần trăm.

Giả sử thêm các giả định tài chính minh họa:

- Contribution sau chi phí biến đổi cho mỗi booking tăng thêm: 200.000 VND.
- Chi phí chiến dịch: 30.000.000 VND.
- Số booking tăng thêm theo point estimate: 10.000 × 1,20% = 120.
- Contribution tăng thêm ước lượng: 120 × 200.000 = 24.000.000 VND.
- Giá trị ròng sơ bộ: 24.000.000 − 30.000.000 = **−6.000.000 VND**.

Đây là kịch bản point estimate, chưa phải lợi nhuận kế toán hoặc ROI đầy đủ. Nó chưa đưa vào chi phí phát sinh do hủy, liên hệ hỗ trợ, capacity, khác biệt mix, uncertainty của effect và các giả định về khả năng mở rộng.

Nếu chỉ trình bày uplift booking mà không có guardrails và economics, người đọc có thể hiểu nhầm chiến dịch đã tạo giá trị ròng dương. Nếu chỉ trình bày net point âm mà không có interval, người đọc cũng có thể hiểu nhầm rằng giá trị chắc chắn âm. Báo cáo phải thể hiện cả estimate, bất định, giả định và những phần chưa biết.

## 11. Dùng Python để kiểm tra báo cáo có bỏ sót metric đã định trước không

Đoạn mã sau là ví dụ tổng hợp. Mục đích là kiểm tra báo cáo có chứa primary metric và tất cả guardrail trong analysis plan hay không; nó không tự xác định xung đột lợi ích, không chứng minh kết quả không thiên vị và không thay thế review con người.

### Ô 1 — Khai báo metric plan đã khóa

~~~python
import pandas as pd

planned_metrics = pd.DataFrame([
    {"metric": "booking_7d", "role": "primary", "prespecified": True},
    {"metric": "cancel_14d", "role": "guardrail", "prespecified": True},
    {"metric": "support_7d", "role": "guardrail", "prespecified": True},
    {"metric": "new_user_booking_7d", "role": "exploratory", "prespecified": False},
    {"metric": "returning_user_booking_7d", "role": "exploratory", "prespecified": False},
])

assert planned_metrics["metric"].is_unique
assert (planned_metrics["role"] == "primary").sum() == 1
assert planned_metrics.loc[
    planned_metrics["role"].isin(["primary", "guardrail"]),
    "prespecified",
].all()
~~~

### Ô 2 — Lưu kết quả tổng hợp với numerator và denominator

~~~python
results = pd.DataFrame([
    {
        "metric": "booking_7d",
        "control_num": 2000,
        "control_den": 10000,
        "treatment_num": 2120,
        "treatment_den": 10000,
    },
    {
        "metric": "cancel_14d",
        "control_num": 100,
        "control_den": 10000,
        "treatment_num": 159,
        "treatment_den": 10000,
    },
    {
        "metric": "support_7d",
        "control_num": 80,
        "control_den": 10000,
        "treatment_num": 110,
        "treatment_den": 10000,
    },
    {
        "metric": "new_user_booking_7d",
        "control_num": 600,
        "control_den": 4000,
        "treatment_num": 760,
        "treatment_den": 4000,
    },
    {
        "metric": "returning_user_booking_7d",
        "control_num": 1400,
        "control_den": 6000,
        "treatment_num": 1360,
        "treatment_den": 6000,
    },
])

assert results["metric"].is_unique
assert (results["control_den"] > 0).all()
assert (results["treatment_den"] > 0).all()
assert (results["control_num"] <= results["control_den"]).all()
assert (results["treatment_num"] <= results["treatment_den"]).all()

results["control_rate"] = (
    results["control_num"] / results["control_den"]
)
results["treatment_rate"] = (
    results["treatment_num"] / results["treatment_den"]
)
results["effect_pp"] = (
    results["treatment_rate"] - results["control_rate"]
) * 100

assert abs(
    results.loc[results["metric"].eq("booking_7d"), "effect_pp"].iloc[0]
    - 1.2
) < 1e-9
~~~

### Ô 3 — Kiểm tra tính đầy đủ của báo cáo

~~~python
def validate_report_completeness(
    plan: pd.DataFrame,
    reported: pd.DataFrame,
) -> None:
    required = set(
        plan.loc[
            plan["role"].isin(["primary", "guardrail"]),
            "metric",
        ]
    )
    present = set(reported["metric"])

    missing = required - present
    if missing:
        raise ValueError(
            f"Missing primary/guardrail metrics: {sorted(missing)}"
        )

    if reported["metric"].duplicated().any():
        raise ValueError("Duplicate metric rows in report")


validate_report_completeness(
    planned_metrics,
    results,
)
~~~

### Ô 4 — Phát hiện báo cáo chỉ giữ metric thuận lợi

~~~python
selected_report = results.loc[
    results["metric"].eq("booking_7d")
].copy()

try:
    validate_report_completeness(
        planned_metrics,
        selected_report,
    )
except ValueError as exc:
    completeness_error = str(exc)
else:
    raise AssertionError(
        "Report selection should have failed completeness check"
    )

assert "cancel_14d" in completeness_error
assert "support_7d" in completeness_error
print(completeness_error)
~~~

Kiểm tra này chỉ bắt lỗi thiếu metric theo danh sách đã khai báo. Nó không chứng minh rằng metric plan ban đầu đầy đủ, denominator đúng hoặc dữ liệu không bị thao túng. Người review vẫn phải kiểm tra nguồn, phiên bản plan, exclusions, kết quả và thay đổi.

### Ô 5 — Đánh dấu rõ phân tích hậu nghiệm

~~~python
results = results.merge(
    planned_metrics[["metric", "role", "prespecified"]],
    on="metric",
    how="left",
    validate="one_to_one",
)

results["evidence_label"] = results.apply(
    lambda row: (
        "CONFIRMATORY"
        if row["prespecified"]
        and row["role"] in ["primary", "guardrail"]
        else "EXPLORATORY"
    ),
    axis=1,
)

assert results.loc[
    results["metric"].eq("new_user_booking_7d"),
    "evidence_label",
].iloc[0] == "EXPLORATORY"
assert results.loc[
    results["metric"].eq("booking_7d"),
    "evidence_label",
].iloc[0] == "CONFIRMATORY"
~~~

Không gán nhãn confirmatory chỉ vì một kết quả có ý nghĩa thống kê. Nhãn phụ thuộc vào thời điểm và nội dung kế hoạch đã được khóa, không phụ thuộc kết quả có đẹp hay không.

## 12. Review độc lập và dấu vết kiểm toán

Một reviewer độc lập nên được cung cấp:

- Analysis plan và lịch sử version.
- Định nghĩa metric, schema và nguồn dữ liệu.
- Quy tắc eligibility, exclusions và cách xử lý missing.
- Code/commit và môi trường chạy.
- Bảng kết quả đủ primary, guardrails và phân tích liên quan.
- Khoảng bất định và phương pháp kiểm định.
- Decision log cho thay đổi sau khi xem outcome.
- Disclosure xung đột theo mức được phép.
- Bản báo cáo cuối cùng và người phê duyệt.

Reviewer không nhất thiết phải chạy lại toàn bộ pipeline trong mọi trường hợp. Nhưng họ cần đủ thông tin để chọn kiểm tra trọng yếu, tái tạo kết quả quan trọng hoặc xác nhận quy trình đã được tuân thủ.

### 12.1. Phân tách trách nhiệm

| Vai trò | Trách nhiệm chính |
| --- | --- |
| Analyst | Thiết kế và thực hiện phân tích; công khai xung đột; báo cáo đầy đủ |
| Data owner | Xác nhận nguồn, grain, định nghĩa trường và chất lượng dữ liệu |
| Method reviewer | Review thiết kế, thống kê, robustness và diễn giải |
| Product/Business owner | Đặt câu hỏi và quyết định kinh doanh trong phạm vi thẩm quyền |
| Finance | Xác nhận giả định contribution, chi phí và giá trị tài chính |
| Approver | Chấp nhận rủi ro/đánh đổi và lưu lý do quyết định |

Người phê duyệt kinh doanh có thể chọn hành động dù bằng chứng chưa chắc chắn, nhưng phải ghi đó là quyết định chấp nhận rủi ro, không yêu cầu analyst đổi kết luận dữ liệu.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm có trách nhiệm |
| --- | --- | --- |
| Không khai báo lợi ích cá nhân | Người review không biết rủi ro thiên vị | Disclosure theo quy trình |
| Cho rằng chỉ tiền mới là xung đột | Bỏ qua quyền lực, danh tiếng, quan hệ | Xem cả lợi ích tài chính và phi tài chính |
| Chỉ báo cáo primary khi guardrail bất lợi | Che rủi ro cho quyết định | Báo primary và guardrails |
| Chọn phân khúc tốt nhất sau khi xem dữ liệu | Cherry-picking | Gắn nhãn exploratory và kiểm chứng tiếp |
| Thử nhiều cách rồi giữ p-value đẹp | Tăng false positive | Ghi số phép thử và điều chỉnh phù hợp |
| Dừng khi vừa đạt ngưỡng | Sai lệch kiểm định | Dùng stopping rule hợp lệ |
| Đổi denominator sau khi xem kết quả | Thay estimand mà không công khai | Báo riêng, giải thích và version |
| Xóa ngoại lệ chỉ ở một nhóm | Tạo sai lệch có hệ thống | Quy tắc đối xứng và sensitivity |
| Sửa giả thuyết cũ thành giả thuyết đã định trước | Làm sai lịch sử | Gắn nhãn post-hoc |
| Không lưu decision log | Không truy được ai đổi gì và khi nào | Version, timestamp, approver |
| Để sponsor tự review kết quả của dự án mình | Thiếu độc lập | Reviewer không có lợi ích liên quan |
| Gọi không có ý nghĩa là không có tác động | Diễn giải quá mức | Báo interval, power và giới hạn |
| Dùng estimate point làm ROI chắc chắn | Che uncertainty và assumptions | Scenario, interval và Finance review |
| Công khai quá mức thông tin cá nhân | Tạo rủi ro riêng tư | Chỉ chia sẻ đúng kênh, đúng phạm vi |

## 14. Bài tập thực hành

**Bài 1 — Phân loại xung đột.** Analyst được thưởng nếu chiến dịch đạt uplift; analyst đã tham gia chọn vendor; trưởng nhóm có cam kết ra mắt. Hãy phân loại các lợi ích thực tế, tiềm ẩn hoặc cảm nhận và đề xuất disclosure.

**Bài 2 — Nhận diện áp lực.** Sponsor yêu cầu chỉ đưa phân khúc người dùng mới vào slide và bỏ chỉ số hủy. Nêu các rủi ro về cherry-picking và selective reporting.

**Bài 3 — Đọc kết quả tổng.** Tính chênh lệch booking, cancellation và support trong bảng thử nghiệm. Chỉ ra metric nào là primary, metric nào là guardrail.

**Bài 4 — Phân khúc hậu nghiệm.** Người dùng mới tăng4,00 điểm phần trăm, người dùng quay lại giảm0,67 điểm phần trăm. Vì sao không được kết luận tính năng chỉ hiệu quả với người dùng mới nếu phân khúc không được định trước?

**Bài 5 — Economics.** Tính booking tăng thêm, contribution tăng thêm và net point scenario từ giả định ở mục10. Nêu ít nhất ba khoản chưa được tính vào.

**Bài 6 — P-hacking.** Một analyst thử năm cửa sổ conversion và ba cách loại outlier rồi chỉ báo cáo tổ hợp có p-value nhỏ nhất. Phân tích rủi ro và cách báo cáo đúng.

**Bài 7 — Optional stopping.** Nhóm xem kết quả mỗi ngày và dừng ngay khi p-value nhỏ hơn0,05. Vì sao điều này có thể làm sai kiểm soát false positive? Nêu cách thiết kế thay thế.

**Bài 8 — HARKing.** Sau khi xem dữ liệu, nhóm tuyên bố đã dự đoán trước uplift ở người dùng mới. Cần kiểm tra hồ sơ nào và báo cáo thế nào?

**Bài 9 — Thay denominator.** Treatment có nhiều người không nhận được thông báo; sponsor muốn loại họ khỏi mẫu số. Phân biệt ITT với phân tích exposed và nêu selection risk.

**Bài 10 — Disclosure.** Viết một disclosure ngắn về việc analyst từng tham gia đánh giá vendor, đồng thời đề xuất biện pháp review độc lập.

**Bài 11 — Phản hồi áp lực.** Soạn câu trả lời khi quản lý yêu cầu bỏ guardrail hủy khỏi báo cáo điều hành.

**Bài 12 — Decision log.** Một lỗi dữ liệu được phát hiện sau khi đã xem kết quả. Liệt kê các trường cần ghi trong decision log và cách phân loại phiên bản phân tích.

**Bài 13 — Reviewer độc lập.** Chọn tài liệu và bằng chứng cần cung cấp cho reviewer để họ đánh giá tính đầy đủ, phương pháp và xung đột lợi ích.

**Bài 14 — Python completeness.** Giải thích vì sao hàm validate_report_completeness từ chối báo cáo chỉ có booking_7d. Hàm này chưa thể phát hiện những loại thiên vị nào?

**Bài 15 — Quyết định kinh doanh.** Nếu leadership vẫn quyết định triển khai dù cancellation tăng và economics point scenario âm, báo cáo nên ghi thế nào để phân biệt quyết định chấp nhận rủi ro với kết luận phân tích?

**Bài 16 — Thiết kế quy trình.** Đề xuất luồng từ khóa analysis plan đến công bố báo cáo, gồm disclosure, reviewer, versioning, guardrails và escalation.

## 15. Đáp án tự đối chiếu

1. **Bài 1:** Thưởng theo uplift là xung đột thực tế nếu đang trực tiếp đánh giá chiến dịch. Tham gia chọn vendor tạo xung đột thực tế hoặc tiềm ẩn tùy quyền lợi và vai trò hiện tại. Cam kết ra mắt tạo áp lực nghề nghiệp/danh tiếng và có thể tạo xung đột cảm nhận. Công khai với người có thẩm quyền, đề nghị reviewer độc lập và phân tách đánh giá vendor khỏi lựa chọn vendor.

2. **Bài 2:** Chỉ đưa người dùng mới là cherry-picking nếu phân khúc được chọn sau khi xem kết quả. Bỏ cancellation guardrail là selective reporting và che rủi ro. Báo cáo phải giữ primary, guardrails, phân khúc tổng và nhãn exploratory.

3. **Bài 3:** Booking: 21,20%−20,00%=+1,20 điểm phần trăm. Cancellation:1,59%−1,00%=+0,59 điểm phần trăm. Support:1,10%−0,80%=+0,30 điểm phần trăm. Booking là primary; cancellation và support là guardrails trong ví dụ.

4. **Bài 4:** Phân khúc được xem sau kết quả là post-hoc. Ước lượng có thể bị ảnh hưởng bởi multiple testing và không có giả thuyết định trước. Gắn nhãn exploratory, báo tất cả phân khúc liên quan, kiểm tra multiplicity và chạy thử nghiệm xác nhận nếu muốn nhắm riêng người dùng mới.

5. **Bài 5:** Incremental booking point =10.000×1,20%=120. Contribution =120×200.000=24.000.000 VND. Net point scenario=24.000.000−30.000.000=−6.000.000 VND. Chưa gồm chi phí hủy, support, capacity, uncertainty, thay đổi mix và giả định scale.

6. **Bài 6:** 15 tổ hợp có thể làm tăng xác suất tìm được kết quả thuận lợi ngẫu nhiên. Ghi số phép thử, giữ metric/phương pháp xác nhận đã định trước, dùng điều chỉnh multiple comparisons phù hợp nếu cần và đánh dấu tổ hợp được chọn là exploratory. Xác nhận trên dữ liệu độc lập.

7. **Bài 7:** Kiểm định cố định không tự điều chỉnh cho việc xem kết quả lặp lại và dừng theo p-value; false positive có thể tăng. Dùng fixed horizon hoặc thiết kế sequential với alpha-spending/ranh giới dừng được xác định trước, lưu số lần xem và quy tắc.

8. **Bài 8:** Kiểm tra timestamp/version của analysis plan, tài liệu hypothesis, email/decision log và thời điểm analyst truy cập outcome. Nếu giả thuyết phát sinh sau khi xem dữ liệu, gắn nhãn post-hoc/exploratory; không sửa ngược lịch sử.

9. **Bài 9:** ITT giữ người dùng theo nhóm được randomize, bảo toàn lợi ích của randomization. Phân tích exposed có thể hữu ích để hiểu fidelity nhưng người nhận thông báo có thể khác người không nhận; so sánh này chịu selection bias. Báo riêng và không thay ITT.

10. **Bài 10:** Nêu vai trò đã tham gia đánh giá vendor, thời gian/phạm vi liên quan và lợi ích nếu có; không tiết lộ quá mức dữ liệu cá nhân. Đề xuất reviewer không tham gia lựa chọn vendor xác nhận thiết kế, metric, dữ liệu và diễn giải.

11. **Bài 11:** Có thể trả lời: “Cancellation là guardrail đã chốt trước thử nghiệm và ảnh hưởng đến chất lượng booking. Tôi sẽ giữ chỉ số trong báo cáo, giải thích mẫu số và độ bất định; nếu cần, có thể đưa vào phần guardrail riêng thay vì bỏ khỏi bằng chứng.”

12. **Bài 12:** Ghi mã thay đổi, thời điểm, field/rows, giá trị cũ/mới, nguồn xác minh, lý do, người đề xuất/reviewer/approver, outcome đã được xem chưa, metric và phiên bản bị ảnh hưởng. Nếu sửa sau khi xem kết quả, giữ bản cũ và gắn nhãn phân tích mới là sensitivity/post-hoc tùy mục tiêu.

13. **Bài 13:** Cung cấp plan/version, metric contract, data lineage, exclusions, code/commit, environment, results đầy đủ, intervals, decision log, disclosure và báo cáo. Chỉ chia sẻ dữ liệu cá nhân ở mức cần thiết, theo quyền được cấp.

14. **Bài 14:** Plan yêu cầu booking_7d, cancel_14d và support_7d; báo cáo chỉ có booking nên thiếu hai guardrails và hàm phải từ chối. Hàm chưa phát hiện metric plan bị định nghĩa sai, dữ liệu bị sửa, kết quả tính sai, reviewer có xung đột, hoặc metric không nằm trong plan bị bỏ qua.

15. **Bài 15:** Ghi rõ leadership quyết định triển khai dù guardrails/economics còn rủi ro; nêu người phê duyệt, lý do kinh doanh, điều kiện rollout, giới hạn phạm vi, theo dõi và rollback. Không đổi kết luận phân tích thành “đã chứng minh hiệu quả” hoặc “không có rủi ro”.

16. **Bài 16:** Khóa plan và disclosure; kiểm tra data/metric contract; thực hiện phân tích chính; review độc lập; báo primary, guardrails, exploratory và uncertainty; ghi mọi thay đổi; phê duyệt quyết định; lưu version và audit trail; dùng escalation nếu có yêu cầu làm sai lệch kết quả.

## 16. Checklist trước khi công bố kết quả

### Xung đột lợi ích
- [ ] Đã xem xét lợi ích tài chính, nghề nghiệp, quan hệ, danh tiếng và vai trò kép.
- [ ] Xung đột thực tế, tiềm ẩn hoặc cảm nhận đã được công khai đúng kênh.
- [ ] Có biện pháp giảm thiểu và người chịu trách nhiệm.
- [ ] Reviewer có đủ độc lập với sponsor, vendor và nhóm triển khai.

### Phương pháp và lựa chọn kết quả
- [ ] Analysis plan có version và timestamp trước khi xem outcome.
- [ ] Primary metric, guardrails, denominator và stopping rule được khóa.
- [ ] Exclusions và xử lý missing/outlier áp dụng theo quy tắc nhất quán.
- [ ] Phân tích confirmatory tách khỏi exploratory/post-hoc.
- [ ] Multiple testing và optional stopping được xem xét.
- [ ] Không sửa giả thuyết hậu nghiệm thành giả thuyết định trước.
- [ ] Mọi thay đổi có decision log, lý do và approver.

### Báo cáo và quyết định
- [ ] Có numerator, denominator, sample size và khoảng bất định.
- [ ] Báo cáo đầy đủ primary, guardrails và kết quả bất lợi liên quan.
- [ ] Không chỉ chọn phân khúc hoặc mô hình có kết quả thuận lợi.
- [ ] Assumptions, limitations và sensitivity được nêu.
- [ ] Giá trị kinh tế tách khỏi causal impact và realized accounting result.
- [ ] Quyết định kinh doanh ghi rõ người phê duyệt và mức rủi ro chấp nhận.
- [ ] Có action, monitoring, checkpoint và rollback khi cần.
- [ ] Audit trail được lưu đúng quyền truy cập.

## 17. Ghi nhớ

- Xung đột lợi ích có thể thực tế, tiềm ẩn hoặc cảm nhận; nhận diện không đồng nghĩa kết tội.
- Lợi ích có thể là tiền, thưởng, quan hệ, danh tiếng, quyền lực hoặc cam kết dự án.
- Cherry-picking, p-hacking, optional stopping và HARKing làm suy yếu độ tin cậy của bằng chứng.
- Khóa analysis plan, primary metric, guardrails, denominator, exclusions và stopping rule trước khi xem outcome.
- Thay đổi hợp lệ cần có lý do, timestamp, version, reviewer và dấu vết; thay đổi sau khi xem outcome phải được gắn nhãn.
- Phân tích exploratory có giá trị tạo giả thuyết, nhưng không tự trở thành kết luận confirmatory.
- Báo cáo đầy đủ cả kết quả thuận lợi, bất lợi, không rõ ràng và giới hạn.
- Công khai xung đột đúng người, đúng kênh; dùng reviewer độc lập hoặc phân tách vai trò khi cần.
- Quyết định kinh doanh có thể chấp nhận rủi ro; analyst không được thay đổi bằng chứng để làm quyết định trông chắc chắn hơn.
- Nếu bị yêu cầu trình bày sai kết quả, giữ bình tĩnh, quay về contract, ghi lại yêu cầu và dùng kênh escalation phù hợp.
- Tính toàn vẹn phân tích là trách nhiệm xuyên suốt từ thiết kế, xử lý dữ liệu, lựa chọn mô hình đến báo cáo và lưu trữ.

Quy trình **“nhận diện lợi ích → công khai xung đột → khóa kế hoạch → lưu thay đổi → phân tích theo phương pháp đã định → báo cáo đủ primary và guardrails → review độc lập → quyết định có ghi nhận rủi ro”** giúp DATA_ANALYTICS bảo vệ tính khách quan và duy trì niềm tin vào các khuyến nghị dựa trên dữ liệu.

