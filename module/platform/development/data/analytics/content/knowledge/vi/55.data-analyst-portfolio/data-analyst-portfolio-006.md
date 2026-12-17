# Chọn ảnh dashboard và biểu đồ giải thích trực tiếp quyết định đề xuất

Một portfolio Data Analyst tốt không cần nhiều ảnh dashboard. Nó cần đúng bằng chứng để người xem hiểu câu hỏi kinh doanh, nhìn thấy kết quả, đánh giá được độ tin cậy và hiểu vì sao kết quả dẫn đến một đề xuất cụ thể. Một ảnh đẹp nhưng không cho biết metric, thời gian, cỡ mẫu hoặc điểm cần chú ý sẽ khó giúp người đọc ra quyết định.

Bài học này hướng dẫn cách chọn ảnh dashboard và biểu đồ cho portfolio theo một nguyên tắc: **mỗi hình phải trả lời một câu hỏi quyết định cụ thể**. Người học sẽ đi từ câu hỏi kinh doanh đến metric, chọn dạng biểu đồ, chuẩn bị ảnh dashboard, viết tiêu đề và chú thích, thể hiện độ bất định, kiểm tra khả năng đọc, bảo vệ dữ liệu và sắp xếp các hình thành một câu chuyện có thể thuyết phục người xem.

Tình huống xuyên suốt là thử nghiệm thay đổi luồng onboarding nhằm tăng tỷ lệ kích hoạt trong 7 ngày. Tất cả số liệu trong bài là **dữ liệu tổng hợp để học tập**, không phải kết quả của một sản phẩm hoặc doanh nghiệp có thật.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định quyết định mà một biểu đồ cần hỗ trợ.
2. Chuyển câu hỏi kinh doanh thành metric và bằng chứng trực quan.
3. Chọn biểu đồ phù hợp với loại dữ liệu và mục đích so sánh.
4. Phân biệt biểu đồ kết quả, biểu đồ chẩn đoán và dashboard vận hành.
5. Chọn đúng vùng cần chụp từ dashboard và giữ đủ ngữ cảnh.
6. Viết tiêu đề dạng kết luận, chú thích và nguồn dữ liệu rõ ràng.
7. Thể hiện cỡ mẫu, khoảng tin cậy và giới hạn của dữ liệu.
8. Tránh trục gây hiểu lầm, màu khó phân biệt và biểu đồ quá tải.
9. Tạo biểu đồ có thể tái lập bằng Python.
10. Sắp xếp hình ảnh thành một câu chuyện portfolio ngắn, logic.
11. Bảo vệ dữ liệu nội bộ và thông tin cá nhân khi xuất ảnh.
12. Kiểm tra chất lượng hình trước khi công bố portfolio.

## 2. Tình huống: quyết định có nên mở rộng onboarding mới

Nhóm Product thử nghiệm một luồng onboarding mới. Ban điều hành cần biết liệu thay đổi có cải thiện tỷ lệ kích hoạt hay không, bước nào trong funnel thay đổi nhiều nhất và có dấu hiệu ảnh hưởng xấu đến trải nghiệm hỗ trợ không.

Hai nhánh thử nghiệm được phân bổ ngẫu nhiên:

| Nhánh | Người dùng được phân bổ | Kích hoạt D7 | Tỷ lệ kích hoạt |
| --- | ---: | ---: | ---: |
| Control | 10.000 | 1.200 | 12,0% |
| Treatment | 10.000 | 1.500 | 15,0% |

Chênh lệch tỷ lệ kích hoạt:

\[
\Delta=15{,}0\%-12{,}0\%=+3{,}0\text{ điểm phần trăm}.
\]

Mức tăng tương đối so với control:

\[
\frac{15\%-12\%}{12\%}=25\%.
\]

Guardrail yêu cầu hỗ trợ trong D7:

| Nhánh | Người dùng | Có yêu cầu hỗ trợ | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Control | 10.000 | 200 | 2,00% |
| Treatment | 10.000 | 190 | 1,90% |

Trong tình huống này, đề xuất ban đầu là **mở rộng onboarding theo từng giai đoạn**, với điều kiện kiểm tra data quality, theo dõi các cohort đủ 7 ngày và giữ guardrail hỗ trợ trong giới hạn đã được Product Owner duyệt. Một hình chính cần giúp người xem nhìn thấy uplift kích hoạt; các hình phụ cần giải thích funnel và guardrail.

## 3. Bắt đầu từ quyết định, không bắt đầu từ ảnh

Trước khi mở dashboard, hãy viết một câu trả lời cho mỗi câu hỏi:

- Người xem cần quyết định điều gì?
- Ai là người ra quyết định?
- Họ cần biết điều gì để hành động?
- Bằng chứng nào có thể làm thay đổi quyết định?
- Giới hạn nào có thể khiến kết luận không còn đúng?

Ví dụ:

| Người xem | Quyết định | Bằng chứng trực quan cần có |
| --- | --- | --- |
| Product Owner | Có mở rộng onboarding không? | Activation D7 theo nhánh, effect size và khoảng tin cậy. |
| UX Lead | Bước nào cần cải thiện tiếp? | Funnel theo bước, số người rơi rụng và conversion từng bước. |
| Engineering Lead | Có rủi ro vận hành không? | Crash/error rate theo phiên bản và thời gian. |
| Customer Support Lead | Trải nghiệm hỗ trợ có xấu đi không? | Support request rate theo nhánh và khoảng bất định. |
| Hiring Manager | Ứng viên có biết phân tích để ra quyết định không? | Một câu chuyện ngắn nối câu hỏi, phương pháp, kết quả và khuyến nghị. |

Một hình không thể trả lời mọi câu hỏi cùng lúc. Hãy chọn hình theo quyết định chính, sau đó thêm hình chẩn đoán khi chúng thực sự giúp giải thích hoặc kiểm tra kết luận.

## 4. Chuỗi bằng chứng từ câu hỏi đến khuyến nghị

Một câu chuyện trực quan nên có chuỗi:

~~~mermaid
flowchart LR
    A["Câu hỏi kinh doanh"] --> B["Metric và population"]
    B --> C["Bằng chứng chính"]
    C --> D["Chẩn đoán và guardrail"]
    D --> E["Giới hạn và giả định"]
    E --> F["Khuyến nghị và hành động"]
~~~

Ví dụ:

1. Câu hỏi: onboarding mới có làm tăng kích hoạt D7 không?
2. Metric: tỷ lệ user được phân bổ hoàn thành activation trong 7 ngày.
3. Bằng chứng chính: treatment 15%, control 12%, chênh lệch +3 điểm phần trăm.
4. Chẩn đoán: chuyển đổi từ profile sang first action cải thiện; support request không tăng trong fixture.
5. Giới hạn: kết quả chỉ áp dụng cho population, thời điểm và thiết kế thử nghiệm đã nêu; cần theo dõi sau rollout.
6. Đề xuất: rollout theo giai đoạn và theo dõi activation D7, support request, crash/error cùng data quality.

Nếu hình không giúp trả lời một mắt xích trong chuỗi này, hãy cân nhắc bỏ hình khỏi portfolio.

## 5. Bảng dữ liệu funnel dùng để chọn biểu đồ

Tình huống có số người qua từng bước:

| Bước | Control | Treatment |
| --- | ---: | ---: |
| Được phân bổ / bắt đầu onboarding | 10.000 | 10.000 |
| Hoàn tất đăng ký | 4.000 | 4.100 |
| Hoàn tất hồ sơ | 2.800 | 3.100 |
| Thực hiện hành động đầu tiên | 1.600 | 2.000 |
| Kích hoạt trong D7 | 1.200 | 1.500 |

Tỷ lệ chuyển đổi từng bước:

| Chuyển đổi | Control | Treatment |
| --- | ---: | ---: |
| Bắt đầu → đăng ký | 40,0% | 41,0% |
| Đăng ký → hồ sơ | 70,0% | 75,6% |
| Hồ sơ → hành động đầu tiên | 57,1% | 64,5% |
| Hành động đầu tiên → D7 | 75,0% | 75,0% |

Bảng này cho thấy thay đổi tập trung nhiều ở các bước hoàn tất hồ sơ và thực hiện hành động đầu tiên. Bước cuối không thay đổi theo tỷ lệ trong fixture. Vì vậy, funnel là hình chẩn đoán phù hợp để giải thích *điểm nào trong hành trình* có cải thiện; nó không thay thế biểu đồ effect chính để trả lời câu hỏi thử nghiệm có nâng activation tổng thể hay không.

## 6. Chọn dạng biểu đồ theo câu hỏi

| Câu hỏi | Biểu đồ phù hợp | Vì sao |
| --- | --- | --- |
| Nhóm A và B khác nhau bao nhiêu? | Dot plot hoặc bar có CI | So sánh giá trị và độ bất định. |
| Hiệu quả có vượt ngưỡng không? | Effect plot có đường tham chiếu | Thể hiện estimate, CI và ngưỡng quyết định cùng lúc. |
| Người dùng rơi ở bước nào? | Funnel hoặc grouped bar theo bước | Cho thấy quy mô và chuyển đổi từng bước. |
| Metric thay đổi theo thời gian? | Line chart theo tuần/ngày | Nhìn xu hướng, mùa vụ và thời điểm sự kiện. |
| Nhóm nào có hiệu quả khác? | Forest plot hoặc dot plot theo segment | So sánh nhiều nhóm cùng thang đo. |
| Phân phối đơn hàng/chi tiêu ra sao? | Histogram, box plot hoặc violin plot | Cho thấy độ phân tán, lệch và outlier. |
| Thành phần tổng thay đổi thế nào? | Stacked bar/area có cân nhắc | Theo dõi tỷ trọng các thành phần qua thời gian. |
| Mối quan hệ giữa hai biến? | Scatter plot kèm đường xu hướng phù hợp | Quan sát tương quan và điểm bất thường. |

Đừng chọn biểu đồ vì nó trông hiện đại. Hãy chọn cách mã hóa thị giác giúp người xem so sánh đúng đại lượng cần thiết với ít nỗ lực nhất.

## 7. Biểu đồ chính: estimate và khoảng tin cậy

Để trả lời “onboarding mới có làm tăng activation D7 không?”, nên dùng dot plot hoặc effect plot:

- Trục ngang hoặc dọc thể hiện tỷ lệ activation theo nhánh.
- Mỗi nhánh có một điểm estimate.
- Thanh sai số thể hiện khoảng tin cậy.
- Có thể thêm panel riêng thể hiện chênh lệch treatment − control và đường 0.
- Tiêu đề nêu kết quả, không chỉ ghi tên metric.

Với fixture:

\[
\hat p_C=\frac{1200}{10000}=12\%,\qquad
\hat p_T=\frac{1500}{10000}=15\%.
\]

Sai số chuẩn xấp xỉ cho chênh lệch hai tỷ lệ độc lập:

\[
SE(\hat\Delta)=
\sqrt{\frac{0{,}12(1-0{,}12)}{10000}
+\frac{0{,}15(1-0{,}15)}{10000}}
\approx0{,}00483.
\]

Khoảng tin cậy 95% xấp xỉ:

\[
0{,}03\pm1{,}96(0{,}00483)
\approx[0{,}0205;\ 0{,}0395].
\]

Diễn giải: chênh lệch ước lượng là +3,0 điểm phần trăm; khoảng tin cậy xấp xỉ từ +2,05 đến +3,95 điểm phần trăm. Trong phân tích thật, hãy chọn phương pháp CI phù hợp với thiết kế, ví dụ Newcombe/Wilson cho hai tỷ lệ hoặc estimator đã định trước; công thức Wald ở đây chỉ minh họa.

## 8. Funnel: tìm bước tạo ra thay đổi

Funnel phù hợp khi:

- Các bước có thứ tự rõ ràng.
- Mỗi bước có định nghĩa sự kiện nhất quán.
- Population ở đầu funnel được xác định.
- Cửa sổ chuyển bước được công bố.
- Mỗi người được tính theo quy tắc duy nhất đã định.

Khi so sánh hai nhánh, hãy hiển thị cả số lượng và tỷ lệ. Nếu chỉ vẽ tỷ lệ, người xem có thể bỏ qua mẫu số; nếu chỉ vẽ số lượng, họ có thể nhầm tăng số người do traffic tăng với tăng conversion.

Trong fixture, mỗi nhánh có 10.000 user đầu vào. Treatment tăng từ 2.800 lên 3.100 user hoàn tất hồ sơ và từ 1.600 lên 2.000 user thực hiện hành động đầu tiên. Ghi chú hình nên chỉ rõ conversion là so với bước ngay trước hay so với population đầu vào.

Không dùng funnel nếu các bước không phải một hành trình tuần tự hoặc user có thể đi qua nhiều nhánh khác nhau. Khi đó, flow diagram, Sankey hoặc bảng cohort có thể phù hợp hơn, nhưng phải bảo đảm độ phức tạp không che mất câu hỏi.

## 9. Biểu đồ xu hướng: kiểm tra tính bền vững

Một biểu đồ cột hai nhánh có thể cho thấy kết quả thử nghiệm, nhưng không trả lời liệu tác động có ổn định theo tuần hay chỉ xuất hiện ở vài ngày đầu.

Line chart theo cohort tuần có thể cho thấy:

- Activation D7 của các cohort đã đủ 7 ngày.
- Sự thay đổi theo phiên bản app hoặc rollout percentage.
- Thời điểm bắt đầu chiến dịch hoặc sự cố tracking.
- Mùa vụ và biến động tự nhiên.

Mỗi điểm phải có denominator, ngày cohort và maturation rule. Không đặt cohort chưa đủ 7 ngày lên cùng đường như cohort đã trưởng thành. Nếu số lượng user mỗi tuần khác nhau nhiều, có thể hiển thị CI hoặc cỡ mẫu ở chú thích.

## 10. Biểu đồ phân khúc: tìm nhóm khác biệt

Nếu muốn biết tác động có khác giữa mobile và desktop, có thể dùng dot plot/forest plot:

| Platform | Control | Treatment | Chênh lệch |
| --- | ---: | ---: | ---: |
| Mobile | 12,0% | 16,0% | +4,0 điểm % |
| Desktop | 12,0% | 12,7% | +0,7 điểm % |

Đây là fixture tổng hợp để minh họa. Biểu đồ cần cho thấy cỡ mẫu và khoảng bất định từng nhóm. Không kết luận mobile chắc chắn hưởng lợi nhiều hơn desktop chỉ vì chênh lệch điểm ước lượng khác nhau; cần kiểm định interaction treatment × platform và xem power của từng nhóm.

Ưu tiên các phân khúc có lý do kinh doanh hoặc giả thuyết được xác định trước. Tránh tạo quá nhiều nhóm sau khi xem dữ liệu rồi chỉ chọn nhóm có kết quả đẹp.

## 11. Guardrail: trình bày ngưỡng ra quyết định

Guardrail support request trong fixture là 2,00% ở control và 1,90% ở treatment. Một hình hữu ích nên thể hiện:

- Estimate theo hai nhánh.
- Chênh lệch treatment − control.
- Khoảng tin cậy.
- Biên không kém hơn hoặc ngưỡng rủi ro đã định trước.
- Cỡ mẫu và cửa sổ quan sát.

Nếu biên không kém hơn là +0,5 điểm phần trăm, người xem phải nhìn được cận trên CI so với đường +0,5. Không chỉ ghi “không có ý nghĩa thống kê”; không có ý nghĩa thống kê không chứng minh hai nhóm tương đương hoặc guardrail an toàn.

## 12. Dashboard screenshot hay biểu đồ độc lập?

**Ảnh dashboard** hữu ích khi người xem cần hiểu cách metric được theo dõi, bộ lọc đang áp dụng và các chỉ số liên quan trong cùng ngữ cảnh. **Biểu đồ độc lập** phù hợp hơn khi cần giải thích một phát hiện hoặc một quyết định cụ thể trong portfolio.

| Dùng ảnh dashboard khi | Dùng biểu đồ độc lập khi |
| --- | --- |
| Muốn cho thấy cấu trúc giám sát KPI. | Muốn nhấn mạnh một kết quả chính. |
| Bộ lọc, thời gian và các panel liên quan quan trọng. | Cần kiểm soát nhãn, CI, chú thích và thứ tự đọc. |
| Người xem cần hiểu dashboard phục vụ vận hành. | Người xem cần đọc hình nhanh trong case study hoặc slide. |
| Dashboard là sản phẩm phân tích bạn thực sự thiết kế. | Hình cần đứng độc lập khi được chia sẻ khỏi dashboard. |

Không dùng ảnh toàn màn hình với hàng chục chart nhỏ nếu người xem không thể đọc nhãn và kết quả. Hãy chọn panel liên quan trực tiếp đến đề xuất, nhưng giữ lại tiêu đề, khoảng thời gian, bộ lọc và nguồn dữ liệu cần thiết để người xem hiểu ngữ cảnh.

## 13. Quy tắc chọn ảnh dashboard

Trước khi chụp hoặc xuất ảnh, kiểm tra:

1. Panel có trả lời câu hỏi quyết định chính không?
2. Tiêu đề dashboard và tiêu đề panel có rõ không?
3. Thời gian, timezone, filter và population có hiển thị không?
4. Metric có đơn vị, định nghĩa và denominator không?
5. Trục, legend, nhãn và tooltip quan trọng có đọc được ở kích thước portfolio không?
6. Ảnh có trạng thái loading, error, dữ liệu stale hoặc filter chưa áp dụng không?
7. Có thông tin cá nhân, tên khách hàng, email, ID hoặc dữ liệu nội bộ không được phép công bố không?
8. Người xem có hiểu ảnh là dữ liệu thật đã được phép chia sẻ hay dữ liệu giả lập không?

Nếu cần crop, không cắt mất trục, đơn vị, legend, khoảng thời gian hoặc chú thích ảnh hưởng cách diễn giải. Không crop phần dữ liệu bất lợi chỉ để biểu đồ trông tích cực.

## 14. Tiêu đề biểu đồ nên nêu thông điệp

Tiêu đề trung tính thường không nói rõ điều người xem cần biết:

- Yếu: “Activation theo variant”.
- Tốt hơn: “Onboarding mới tăng activation D7 từ 12% lên 15%”.
- Đầy đủ hơn: “Activation D7 tăng 3 điểm phần trăm; CI 95% xấp xỉ 2,05–3,95 điểm phần trăm”.

Tiêu đề phải đúng với bằng chứng và không phóng đại:

- Dùng “liên quan đến” khi chỉ có quan sát.
- Dùng “tăng trong thử nghiệm ngẫu nhiên” khi thiết kế và phân tích hỗ trợ suy luận nhân quả.
- Không dùng “chắc chắn”, “đảm bảo” hoặc “tăng trưởng bền vững” nếu dữ liệu chưa chứng minh.
- Ghi rõ đây là kết quả giả lập nếu dùng dữ liệu tổng hợp.

## 15. Chú thích, annotation và nguồn dữ liệu

Một chú thích tốt giải thích điều người xem khó tự suy ra từ hình:

- Mốc bắt đầu rollout.
- Đường ngưỡng mục tiêu hoặc guardrail.
- Bước funnel có mức thay đổi lớn.
- Sự cố tracking hoặc thời gian dữ liệu chưa đủ trưởng thành.
- Sự kiện kinh doanh quan trọng ảnh hưởng đến xu hướng.

Tránh đặt quá nhiều mũi tên, hộp chữ hoặc nhãn trên chart. Annotation nên giúp mắt người xem tìm được bằng chứng, không thay thế bằng chứng.

Nguồn và footnote nên có:

- Tên nguồn hoặc mô tả dataset.
- Khoảng thời gian và ngày chốt dữ liệu.
- Đơn vị phân tích và population.
- Metric version hoặc định nghĩa ngắn.
- Cỡ mẫu/denominator.
- Phương pháp CI hoặc estimator nếu hình thể hiện độ bất định.
- Ghi chú dữ liệu tổng hợp hoặc đã ẩn danh.

Ví dụ caption: “Nguồn: event warehouse snapshot 2026-07-14; cohort user đăng ký trong giai đoạn thử nghiệm, D7 đã trưởng thành; activation D7 theo metric v2; n=10.000 mỗi nhánh; CI 95% xấp xỉ theo chênh lệch hai tỷ lệ. Dữ liệu trong portfolio đã được tổng hợp và thay đổi nhận diện.”

## 16. Trục và thang đo không được gây hiểu lầm

Các nguyên tắc quan trọng:

- Với biểu đồ cột biểu diễn độ lớn, thường bắt đầu trục từ 0.
- Với dot plot/line chart thể hiện biến động nhỏ, có thể dùng vùng trục hẹp hơn nhưng phải ghi rõ và không làm người xem phóng đại khác biệt.
- Không thay đổi scale giữa hai panel so sánh nếu không ghi chú.
- Không dùng trục kép khi hai đại lượng không có quan hệ đơn vị rõ; người xem có thể hiểu sai tương quan.
- Ghi rõ đơn vị: %, điểm phần trăm, triệu đồng, số user hay số đơn.
- Không trộn tỷ lệ phần trăm với điểm phần trăm.
- Nếu dùng log scale, ghi nhãn rõ và giải thích lý do.

Với activation 12% lên 15%, chênh lệch là **3 điểm phần trăm**, còn mức tăng tương đối là **25%**. Viết “tăng 3%” là mơ hồ và có thể bị hiểu là tăng tương đối 3%.

## 17. Màu sắc và khả năng tiếp cận

Màu sắc nên có vai trò nhất quán:

- Control và treatment giữ cùng màu xuyên suốt các hình.
- Màu cảnh báo chỉ dành cho ngưỡng hoặc trạng thái cần chú ý.
- Không dùng màu sắc làm tín hiệu duy nhất; bổ sung nhãn, marker hoặc kiểu đường.
- Chọn palette thân thiện với người mù màu.
- Duy trì độ tương phản đủ cao giữa chữ, đường và nền.
- Kiểm tra hình ở grayscale và trên màn hình nhỏ.

Không dùng quá nhiều màu để phân biệt từng cột nếu chúng không đại diện cho nhóm có ý nghĩa. Một palette đơn giản giúp người xem tập trung vào dữ liệu và thông điệp.

## 18. Giảm nhiễu thị giác

Trước khi xuất hình:

- Bỏ gridline dày hoặc không cần thiết.
- Giảm số chữ số thập phân.
- Sắp xếp category theo logic hoặc theo giá trị.
- Tránh legend xa dữ liệu nếu có thể gắn nhãn trực tiếp.
- Bỏ viền, bóng, gradient và 3D không có ý nghĩa dữ liệu.
- Không đặt quá nhiều metric vào cùng một panel.
- Giữ khoảng trắng để nhóm thông tin.
- Dùng font đủ lớn cho slide hoặc trang portfolio.

Một hình chỉ nên có một thông điệp chính. Nếu phải giải thích quá lâu mới hiểu cách đọc, hãy chia thành hai hình hoặc chọn một loại chart đơn giản hơn.

## 19. Thể hiện độ bất định và cỡ mẫu

Portfolio chuyên nghiệp không chỉ trình bày điểm ước lượng. Tùy mục tiêu, hãy thêm:

- Khoảng tin cậy hoặc khoảng credible.
- Số quan sát và denominator.
- Cỡ mẫu theo nhóm.
- Biên quyết định hoặc ngưỡng rủi ro.
- Ghi chú về dữ liệu thiếu hoặc cohort chưa trưởng thành.

Không phải chart nào cũng cần thanh sai số. Nhưng nếu người xem dùng hình để quyết định, hãy cung cấp mức bất định ở hình chính hoặc chú thích đi kèm.

Với nhóm nhỏ, khoảng tin cậy có thể rộng. Đừng xóa nhóm đó chỉ vì hình khó nhìn; hãy trình bày rõ giới hạn hoặc gộp theo quy tắc có lý do từ trước.

## 20. Những biểu đồ dễ gây hiểu lầm

| Cách thể hiện | Vấn đề | Cách thay thế |
| --- | --- | --- |
| Bar chart trục Y bắt đầu ở 11% để nhấn 12% so với 15% | Phóng đại độ chênh bằng chiều cao cột | Bắt đầu từ 0 hoặc dùng dot plot với trục có nhãn rõ. |
| Pie chart có nhiều lát gần nhau | Khó so sánh chính xác | Bar chart sắp xếp theo giá trị. |
| 3D chart | Phối cảnh làm sai cảm nhận diện tích/độ cao | 2D chart đơn giản. |
| Dual axis cho spend và conversion | Có thể tạo tương quan giả qua scale | Hai panel đồng bộ thời gian hoặc scatter có giải thích. |
| Chỉ hiển thị phần trăm, không có n | Che giấu mẫu số nhỏ | Hiển thị n/denominator trong label hoặc caption. |
| Chỉ chọn khoảng thời gian thuận lợi | Cherry-picking | Nêu kỳ phân tích và quy tắc chọn trước. |
| Bỏ nhóm có kết quả xấu | Làm sai câu chuyện tổng thể | Hiển thị toàn bộ nhóm liên quan và giải thích. |
| Ảnh dashboard quá nhỏ | Người xem không đọc được metric | Crop panel liên quan hoặc tái tạo chart độc lập. |

## 21. Chọn số lượng hình cho một case study

Một case study ngắn thường chỉ cần:

1. **Hình chính:** kết quả trực tiếp trả lời câu hỏi.
2. **Hình chẩn đoán:** giải thích nơi thay đổi xảy ra.
3. **Hình guardrail hoặc xu hướng:** cho thấy rủi ro và tính bền vững.

Nếu có dashboard tổng thể, có thể thêm một ảnh overview để cho thấy cách bạn tổ chức theo dõi. Không cần đưa mọi chart đã tạo vào portfolio. Hãy chọn hình có giá trị giải thích cao nhất và bỏ hình lặp thông điệp.

## 22. Ví dụ Python: biểu đồ kết quả chính

Đoạn code sau tạo biểu đồ tỷ lệ activation theo nhánh và thanh sai số 95% xấp xỉ. Dữ liệu là tổng hợp.

~~~python
import numpy as np
import matplotlib.pyplot as plt

successes = np.array([1200, 1500])
sample_sizes = np.array([10000, 10000])
rates = successes / sample_sizes

effect = rates[1] - rates[0]
se_effect = np.sqrt(
    rates[0] * (1 - rates[0]) / sample_sizes[0]
    + rates[1] * (1 - rates[1]) / sample_sizes[1]
)
ci_half_width = 1.96 * se_effect

fig, ax = plt.subplots(figsize=(7, 3.5))
ax.errorbar(
    effect * 100,
    0,
    xerr=ci_half_width * 100,
    fmt="o",
    capsize=5,
)
ax.axvline(0, linestyle="--")
ax.set_yticks([0], ["Treatment - Control"])
ax.set_xlabel("Chênh lệch activation D7 (điểm phần trăm)")
ax.set_xlim(-1, 5)
ax.set_title("Onboarding mới tăng activation D7 khoảng 3 điểm phần trăm")
ax.grid(axis="x", alpha=0.25)
ax.annotate(
    f"+{effect * 100:.1f} pp; CI 95% "
    f"[{(effect - ci_half_width) * 100:.2f}, "
    f"{(effect + ci_half_width) * 100:.2f}]",
    (effect * 100, 0),
    xytext=(0, 18),
    textcoords="offset points",
    ha="center",
)
fig.tight_layout()
plt.show()
~~~

Đây là CI xấp xỉ của chênh lệch hai tỷ lệ độc lập, không phải CI riêng của từng nhánh. Nếu thiết kế có clustering, repeated measures hoặc stratification, cần dùng sai số chuẩn phản ánh cấu trúc đó thay cho công thức độc lập đơn giản.

## 23. Python: biểu đồ chuyển đổi từng bước

Để giải thích funnel, có thể so sánh tỷ lệ chuyển đổi giữa các bước:

~~~python
import numpy as np
import matplotlib.pyplot as plt

steps = [
    "Start to signup",
    "Signup to profile",
    "Profile to first action",
    "First action to D7",
]
control = np.array([40.0, 70.0, 57.1, 75.0])
treatment = np.array([41.0, 75.6, 64.5, 75.0])

y = np.arange(len(steps))
height = 0.36

fig, ax = plt.subplots(figsize=(8, 4.8))
ax.barh(y - height / 2, control, height, label="Control")
ax.barh(y + height / 2, treatment, height, label="Treatment")
ax.set_yticks(y, steps)
ax.set_xlim(0, 100)
ax.set_xlabel("Conversion from previous step (%)")
ax.set_title("Cải thiện tập trung ở bước hồ sơ và hành động đầu tiên")
ax.legend()
ax.grid(axis="x", alpha=0.25)
ax.invert_yaxis()
fig.tight_layout()
plt.show()
~~~

Trong caption, nêu rằng tỷ lệ mỗi bước dùng mẫu số là số user ở bước ngay trước. Nếu tính funnel theo user unique, hãy bảo đảm một user không bị đếm nhiều lần trong cùng bước.

## 24. Tạo caption và alt text

Mỗi hình nên có hai phần mô tả:

**Caption cho người đọc:** giải thích metric, kỳ dữ liệu, thông điệp và giới hạn.

Ví dụ: “Activation D7 tăng từ 12% ở control lên 15% ở treatment (+3 điểm phần trăm; CI 95% xấp xỉ của chênh lệch: +2,05 đến +3,95 điểm phần trăm). Mỗi nhánh có 10.000 user; cohort đã đủ 7 ngày theo dõi.”

**Alt text cho khả năng tiếp cận:** mô tả nội dung và xu hướng chính, không chỉ viết “biểu đồ kết quả”.

Ví dụ: “Biểu đồ điểm so sánh activation D7 của hai nhánh; treatment ở 15%, cao hơn control ở 12%, với khoảng tin cậy của từng tỷ lệ được hiển thị.”

Alt text nên ngắn, nêu loại chart, biến so sánh và kết quả quan trọng. Nếu chart phức tạp, thêm bảng dữ liệu hoặc mô tả dài ở phần nội dung.

## 25. Bảo vệ dữ liệu khi dùng ảnh trong portfolio

Trước khi công bố:

- Xác nhận bạn có quyền chia sẻ dashboard, biểu đồ và số liệu.
- Không để lộ tên khách hàng, email, user ID, account ID, token hoặc URL nội bộ.
- Kiểm tra tooltip, filter, tab, bookmark và metadata của ảnh.
- Không chỉ che một vùng nhạy cảm nhưng để dữ liệu đó xuất hiện ở legend, filename hoặc alt text.
- Dùng dữ liệu giả lập hoặc tổng hợp nếu chưa có quyền công bố.
- Ghi rõ dữ liệu đã được mô phỏng, tổng hợp hoặc thay đổi.
- Không dùng logo/nhận diện công ty nếu chưa được phép.

Làm mờ một trường không luôn đủ để ẩn danh. Các trường còn lại có thể kết hợp để nhận diện cá nhân hoặc khách hàng. Nếu không chắc quyền công bố, hãy thay bằng fixture tổng hợp và tái tạo chart từ đầu.

## 26. Portfolio story: sắp xếp hình theo trình tự đọc

Một case study có thể trình bày như sau:

1. **Bối cảnh và câu hỏi:** điều gì cần quyết định?
2. **Vai trò của bạn:** bạn chịu trách nhiệm phần nào?
3. **Metric và phương pháp:** population, cửa sổ, thiết kế thử nghiệm.
4. **Hình chính:** kết quả effect và khoảng bất định.
5. **Hình chẩn đoán:** funnel hoặc phân khúc giải thích thay đổi.
6. **Guardrail:** rủi ro và giới hạn.
7. **Khuyến nghị:** hành động cụ thể và cách theo dõi.
8. **Tái lập:** nguồn, công cụ, code đã được phép chia sẻ.

Đừng đặt ba ảnh dashboard liên tiếp mà không giải thích mối quan hệ. Mỗi ảnh nên có một câu dẫn: người xem cần nhìn điều gì và điều đó ảnh hưởng quyết định ra sao.

## 27. Gắn biểu đồ với đề xuất cụ thể

| Bằng chứng | Diễn giải | Đề xuất |
| --- | --- | --- |
| Activation D7 12% → 15%, CI của chênh lệch nằm trên 0 | Thử nghiệm hỗ trợ cải thiện activation trong population đã thử | Rollout theo giai đoạn sau khi kiểm tra chất lượng dữ liệu và guardrail. |
| Signup → profile tăng 70,0% → 75,6% | Bước hoàn tất hồ sơ có cải thiện | Giữ thiết kế mới, theo dõi lỗi form và thời gian hoàn tất. |
| Profile → first action tăng 57,1% → 64,5% | Hành động đầu tiên dễ hoàn thành hơn | Kiểm tra event và duy trì hướng dẫn rõ ràng ở bước này. |
| Support request 2,0% → 1,9% | Không thấy tín hiệu tăng trong fixture | Tiếp tục theo dõi support request sau rollout; không suy rộng từ một chỉ số. |

Một đề xuất tốt cần có điều kiện: “Mở rộng theo từng giai đoạn nếu data quality pass, crash/error không vượt SLO và support guardrail nằm trong biên đã phê duyệt.” Cách viết này cho thấy bạn hiểu quyết định phụ thuộc cả lợi ích và rủi ro.

## 28. Kiểm tra chất lượng ảnh trước khi xuất

Thực hiện kiểm tra ở kích thước người xem sẽ đọc:

1. Mở ảnh ở 100% và ở kích thước hiển thị trên trang portfolio.
2. Đọc tiêu đề, trục, legend, nhãn và footnote mà không phóng to.
3. Kiểm tra số liệu và đơn vị có khớp bảng nguồn.
4. Kiểm tra màu trong grayscale hoặc mô phỏng mù màu.
5. Kiểm tra không có tooltip, loading state hoặc filter chưa áp dụng.
6. Kiểm tra crop không cắt mất context.
7. Kiểm tra caption, alt text và nguồn.
8. Kiểm tra quyền công bố và dữ liệu nhạy cảm.
9. Kiểm tra file ảnh không bị nén đến mức chữ mờ.
10. Lưu code và cấu hình đã tạo chart cùng phiên bản dữ liệu được phép chia sẻ.

Nếu một hình chỉ có thể đọc khi phóng lớn nhiều lần, hãy tái tạo nó với ít panel hơn thay vì đưa nguyên ảnh dashboard.

## 29. Những lỗi thường gặp trong portfolio

1. Chọn hình đẹp nhưng không gắn với quyết định.
2. Đưa quá nhiều dashboard screenshot làm người xem không biết nhìn đâu.
3. Cắt mất thời gian, filter, denominator hoặc đơn vị.
4. Chỉ đưa tỷ lệ mà không cho biết cỡ mẫu.
5. Gọi chênh lệch 3 điểm phần trăm là tăng 3%.
6. Trình bày CI của từng nhóm như thể đó là CI của chênh lệch.
7. Không thể hiện guardrail hoặc giới hạn.
8. Dùng trục bị cắt để phóng đại thay đổi.
9. Dùng màu đỏ/xanh mà không có nhãn hoặc marker bổ sung.
10. Dùng quá nhiều màu, gradient, 3D hoặc dual axis.
11. Chọn khoảng thời gian thuận lợi và bỏ phần còn lại.
12. Chỉ hiển thị phân khúc tốt, giấu phân khúc xấu.
13. Dùng chart sau khi xem dữ liệu nhưng trình bày như giả thuyết đăng ký trước.
14. Dùng dữ liệu công ty/khách hàng mà không có quyền công bố.
15. Không ghi nguồn, ngày chốt, metric version hoặc cách tạo lại.

## 30. Checklist chọn ảnh và biểu đồ

| Hạng mục | Câu hỏi |
| --- | --- |
| Quyết định | Hình có hỗ trợ một quyết định cụ thể không? |
| Thông điệp | Người xem có thể nêu kết luận chính sau vài giây không? |
| Metric | Định nghĩa, đơn vị, population và cửa sổ đã rõ chưa? |
| Mẫu số | Có n/denominator và cohort maturity không? |
| Độ bất định | Có CI hoặc giải thích khi cần không? |
| Chart type | Dạng biểu đồ có phù hợp câu hỏi không? |
| Scale | Trục và thang đo có trung thực, nhất quán không? |
| Context | Thời gian, filter, nguồn và metric version có đủ không? |
| Annotation | Chú thích có chỉ ra điều quan trọng mà không che dữ liệu? |
| Readability | Hình có đọc được trên trang portfolio và màn hình nhỏ? |
| Accessibility | Màu, tương phản, nhãn và alt text có phù hợp? |
| Privacy | Ảnh có quyền công bố và không lộ thông tin nhạy cảm? |
| Reproducibility | Có code, query và nguồn dữ liệu được phép để tái tạo? |
| Recommendation | Hình có dẫn đến đề xuất và điều kiện hành động rõ ràng? |

## 31. Bài tập vận dụng

Sử dụng fixture ở mục 2 và 5. Control/treatment mỗi nhánh có 10.000 user; activation D7 lần lượt 1.200/1.500; support request 200/190. Funnel lần lượt là 10.000 → 4.000 → 2.800 → 1.600 → 1.200 ở control và 10.000 → 4.100 → 3.100 → 2.000 → 1.500 ở treatment.

1. Viết câu hỏi quyết định chính mà portfolio cần trả lời.
2. Chọn một biểu đồ chính để thể hiện activation D7 và giải thích lý do.
3. Tính chênh lệch activation theo điểm phần trăm và mức tăng tương đối.
4. Tính SE và CI 95% xấp xỉ của chênh lệch activation.
5. Vì sao không dùng CI riêng của hai tỷ lệ để thay cho CI của chênh lệch?
6. Chọn biểu đồ phù hợp để giải thích bước funnel thay đổi nhiều nhất.
7. Tính conversion từ signup sang profile của hai nhánh.
8. Tính conversion từ profile sang first action của hai nhánh.
9. Chọn một biểu đồ để theo dõi tính bền vững sau rollout.
10. Nêu ba thông tin bắt buộc phải giữ khi crop ảnh dashboard.
11. Viết lại tiêu đề “Activation theo variant” thành tiêu đề dạng kết luận.
12. Nêu bốn thành phần nên có trong caption của biểu đồ chính.
13. Phân biệt 3 điểm phần trăm với mức tăng tương đối 25%.
14. Vì sao biểu đồ phân khúc cần thể hiện cỡ mẫu và khoảng bất định?
15. Nêu hai cách tránh làm người xem hiểu sai khi dùng màu sắc.
16. Vì sao không nên dùng dual axis để kể rằng marketing spend làm activation tăng?
17. Nêu năm kiểm tra privacy trước khi đưa ảnh dashboard vào portfolio.
18. Chọn ba hình tối đa cho case study và mô tả vai trò từng hình.
19. Viết một đề xuất rollout có điều kiện dựa trên primary outcome và guardrail.
20. Viết caption và alt text cho hình activation D7 trong fixture.

### Tự đối chiếu

1. “Onboarding mới có làm tăng activation D7 ở người dùng mới được phân bổ trong thử nghiệm mà không làm xấu đi guardrail hỗ trợ không?”
2. Dot plot hoặc effect plot có CI; nó cho thấy estimate theo nhánh và độ bất định, phù hợp câu hỏi so sánh.
3. \(15\%-12\%=\boxed{+3,0}\) điểm phần trăm; mức tăng tương đối là \((15-12)/12=\boxed{25\%}\).
4. \(SE=\sqrt{0,12(0,88)/10000+0,15(0,85)/10000}\approx0,00483\). CI 95%: \(0,03\pm1,96(0,00483)\approx\boxed{[2,05;\ 3,95]}\) điểm phần trăm.
5. CI của từng tỷ lệ mô tả độ bất định của từng group estimate; CI của chênh lệch cần SE của hiệu và covariance phù hợp với thiết kế. Không thể lấy một CI riêng làm CI của effect.
6. Funnel hoặc grouped bar theo bước, hiển thị số lượng và conversion từng bước.
7. Control \(2800/4000=\boxed{70,0\%}\); treatment \(3100/4100\approx\boxed{75,6\%}\).
8. Control \(1600/2800\approx\boxed{57,1\%}\); treatment \(2000/3100\approx\boxed{64,5\%}\).
9. Line chart theo cohort tuần với D7 đã trưởng thành, có denominator và khoảng bất định hoặc cỡ mẫu.
10. Giữ tiêu đề/metric, thời gian và timezone, filter/population, trục/đơn vị/legend hoặc nguồn cần thiết; không cắt mất phần làm thay đổi cách hiểu.
11. Ví dụ: “Onboarding mới tăng activation D7 từ 12% lên 15% (+3 điểm phần trăm)”.
12. Metric và định nghĩa, kỳ dữ liệu/cohort maturity, population và cỡ mẫu, estimate/effect cùng CI và nguồn.
13. Chênh lệch tuyệt đối là 3 điểm phần trăm; so với mức gốc 12%, tỷ lệ tăng tương đối là 25%.
14. Nhóm nhỏ thường có CI rộng; cỡ mẫu và CI giúp người xem đánh giá độ ổn định, tránh coi khác biệt điểm ước lượng là kết luận chắc chắn.
15. Dùng palette thân thiện với người mù màu; thêm nhãn/marker/kiểu đường để không phụ thuộc màu; bảo đảm tương phản.
16. Hai trục có thể được scale tùy ý tạo cảm giác hai chuỗi đồng biến. Dùng hai panel cùng trục thời gian hoặc phân tích thiết kế phù hợp để đánh giá tác động.
17. Xác nhận quyền chia sẻ; xóa tên/email/ID/token; kiểm tra tooltip/filter/metadata/filename; không để lộ URL nội bộ; dùng dữ liệu tổng hợp nếu chưa được phép.
18. Hình 1: effect plot activation D7; hình 2: funnel theo bước để chẩn đoán; hình 3: guardrail support hoặc trend cohort sau rollout.
19. Ví dụ: “Mở rộng onboarding theo từng giai đoạn nếu data quality và SRM đạt, activation D7 duy trì uplift với CI phù hợp, support request không vượt biên đã duyệt và crash/error không vi phạm SLO; đánh giá lại theo cohort mature hàng tuần.”
20. Caption: “Activation D7 là 12% ở control và 15% ở treatment (+3 điểm phần trăm; CI 95% xấp xỉ của chênh lệch +2,05 đến +3,95 điểm phần trăm); n=10.000 mỗi nhánh, cohort đã đủ 7 ngày theo dõi; dữ liệu tổng hợp.” Alt text: “Dot plot cho thấy activation D7 ở treatment 15%, cao hơn control 12%; khoảng tin cậy được hiển thị cho từng tỷ lệ.”

## Ghi nhớ

**Hãy chọn hình theo quyết định cần hỗ trợ, không theo số lượng chart bạn đã tạo.** Một portfolio mạnh thường có một hình chính thể hiện kết quả và độ bất định, một hình chẩn đoán giải thích nơi thay đổi xảy ra và một hình guardrail hoặc xu hướng cho thấy rủi ro/tính bền vững. Ảnh dashboard phải giữ đủ thời gian, filter, metric và ngữ cảnh; biểu đồ độc lập phải có tiêu đề dạng kết luận, đơn vị, denominator, caption, nguồn và alt text. Trục, màu, thang đo và khoảng tin cậy cần trung thực. Trước khi công bố, kiểm tra quyền chia sẻ và loại bỏ thông tin nhạy cảm. Cuối cùng, nối từng hình với một đề xuất có điều kiện, owner và metric theo dõi để người xem hiểu bằng chứng trực tiếp dẫn đến hành động nào.
