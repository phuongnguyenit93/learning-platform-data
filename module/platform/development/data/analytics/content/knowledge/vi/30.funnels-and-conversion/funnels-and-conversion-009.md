# Ước lượng quy mô cơ hội tại từng điểm rơi của hành trình

## 1. Vì sao “điểm rơi lớn nhất” chưa chắc là cơ hội tốt nhất?

Một nền tảng đặt thuê có 10.000 người bắt đầu tìm kiếm, nhưng cuối cùng chỉ 1.400 người xác nhận được ít nhất một booking. Có thể nói **8.600 người chưa hoàn tất hành trình**. Tuy nhiên, không thể kết luận doanh nghiệp đang “bỏ lỡ 8.600 booking có thể thu hồi”.

Người dùng có thể chỉ tham khảo, tìm sản phẩm không phù hợp, bị giới hạn tồn kho, không đủ điều kiện thanh toán hoặc quay lại vào một ngày khác. Một số trường hợp trông giống bỏ cuộc thực ra là **mất log, thiếu thời gian theo dõi hoặc lỗi ghép danh tính**. Hơn nữa, cứu thêm người qua bước xem sản phẩm chưa đảm bảo họ sẽ hoàn tất những bước phía sau.

Trong **DATA_ANALYTICS**, việc biến câu hỏi kinh doanh thành khuyến nghị cần tách ba con số:

1. **Số người rơi quan sát được (observed drop-off):** người đã tới bước i nhưng chưa vượt qua bước kế tiếp trong cửa sổ hợp lệ.
2. **Cơ hội tiềm năng ở bước i (potential/recoverable opportunity):** phần người rơi mà can thiệp cụ thể có khả năng giúp vượt bước, dưới giả định được nêu.
3. **Chuyển đổi cuối cùng tăng thêm (incremental final conversions):** phần đi tiếp được cứu **nhân với xác suất hoàn tất các bước còn lại**, hoặc được ước lượng trực tiếp bằng thiết kế thực nghiệm.

**Chênh lệch 2.800 người ở một bước không đồng nghĩa có thể tạo thêm 2.800 booking confirmed.** Bài này hướng dẫn cách đo đúng funnel, tính trần cơ hội và kịch bản khả thi, xếp ưu tiên điểm rơi rồi kiểm định giả thuyết để tránh khuyến nghị chỉ dựa trên biểu đồ.

Các tình huống và số liệu dưới đây là **giả định phục vụ đào tạo**, không phải dữ liệu vận hành của doanh nghiệp cụ thể.

## 2. Mục tiêu học tập

Sau bài học, người học có thể:

- Chốt **câu hỏi kinh doanh, outcome cuối, đơn vị quan sát, cohort, t0, thời gian theo dõi và source chuẩn**.
- Dựng funnel theo **trình tự thời gian**, bảo đảm người ở bước sau thuộc tập đã hoàn thành bước trước.
- Phân biệt **step conversion**, **step drop-off**, **cumulative conversion** và **end-to-end conversion**.
- Ước lượng **trần cơ hội có điều kiện** khi phục hồi toàn bộ drop-off ở một bước và giữ nguyên các bước sau.
- Tính **incremental outcome** từ mức cải thiện chuyển đổi bước giả định hoặc từ hiệu ứng A/B có căn cứ.
- Phân tích **độ nhạy, phân khúc, chất lượng dữ liệu, chi phí, rủi ro và tương tác giữa can thiệp**.
- Dùng Python, SQL hoặc R để tính toán và đối soát.
- Trình bày một **decision memo** có số liệu, giả định, mức độ tin cậy và hành động tiếp theo.

## 3. Điểm bắt đầu: cơ hội cho kết quả kinh doanh nào?

Trước khi chọn điểm rơi, cần hỏi: **muốn tăng điều gì?**

| Câu hỏi kinh doanh | Outcome phù hợp | Cần tránh |
| --- | --- | --- |
| Tăng số người tìm thấy sản phẩm phù hợp | User hoàn tất tìm kiếm, tìm được listing hợp lệ | Đếm API responses thay người thật thấy kết quả |
| Tăng ý định đặt | User bắt đầu luồng booking | Dùng click lặp/session count thay user |
| Tăng booking thành công | **User có ≥1 booking confirmed hợp lệ** | Gọi booking_created/PENDING là confirmed |
| Tăng số booking | Distinct confirmed booking_id | Nhầm số booking với số người có booking |
| Tăng đóng góp tài chính | Contribution margin từ booking hợp lệ | Dùng gross booking value làm lợi nhuận |
| Giảm lỗi trong checkout | Tỷ lệ lỗi theo request/người bị ảnh hưởng | Tính lỗi analytics missing thành user bỏ cuộc |

Bài chọn **user-level confirmed conversion** làm outcome cuối: một người trong cohort có ít nhất một booking chuyển sang trạng thái CONFIRMED hợp lệ trong **7 ngày từ t0**, sau các bước tuần tự của hành trình. Đây không phải số phiên hoặc tổng booking.

Nếu muốn sizing theo **số booking** hoặc **doanh thu**, phải đổi grain và chuyển đổi mọi phép tính nhất quán, không lấy user conversion nhân một giá trị booking trung bình tùy tiện khi người dùng có nhiều booking khác nhau.

## 4. Hợp đồng đo lường cho ví dụ xuyên suốt

| Thành phần | Định nghĩa |
| --- | --- |
| Phạm vi | Một cohort giả định **10.000 người duy nhất** bắt đầu tìm kiếm |
| Đơn vị | **canonical_user_id**, mỗi user thuộc một cohort một lần |
| Bước gốc S0 | **search_started** hợp lệ tại t0 |
| Bước S1 | **search_results_rendered** sau t0, trong hành trình tương ứng |
| Bước S2 | **listing_viewed** sau S1 |
| Bước S3 | **booking_started** sau S2 |
| Bước cuối S4 | **booking_confirmed** từ nguồn trạng thái nghiệp vụ, sau S3 |
| Cửa sổ | Từ t0 đến **trước t0+7 ngày**; tất cả người đã đủ thời gian theo dõi |
| Thứ tự | S0 ≤ S1 ≤ S2 ≤ S3 ≤ S4 về timestamp hợp lệ |
| Chất lượng | Nguồn cả client/backend giả định **COMPLETE** cho 7 ngày của tất cả user |
| Mẫu số KPI chính | 10.000 người thuộc cohort gốc, **không lọc theo những bước sau** |
| Kỳ dùng để sizing | **Một cohort 10.000 người giả định**, không tự đồng nhất một tuần hay một tháng |
| Tiền tệ ví dụ | VNĐ, giả định **250.000 VNĐ contribution margin/confirmed user tăng thêm** |

Trình tự funnel được định nghĩa **strict** để phục vụ một hành trình cụ thể. Người vào booking bằng deep link mà không qua listing có thể **không thuộc funnel strict** này nhưng vẫn tạo booking thật. Phải có báo cáo nhánh hành trình khác nếu mục tiêu là tổng confirmed của toàn sản phẩm.

Để không mâu thuẫn, số liệu xuyên suốt giả định **mọi người confirmed được đếm tại S4 đều đã qua S0–S3 theo thứ tự**, và mọi stage count là **distinct people**, không phải lượt sự kiện.

## 5. Funnel giả định và cách kiểm tra tính lồng nhau

| Bước | Hành động | Unique users hoàn tất bước | Tỷ lệ so với S0 |
| --- | --- | ---: | ---: |
| **S0** | Bắt đầu tìm kiếm | **10.000** | **100%** |
| **S1** | Đã render kết quả tìm kiếm | **8.000** | **80%** |
| **S2** | Xem sản phẩm | **5.600** | **56%** |
| **S3** | Bắt đầu đặt thuê | **2.800** | **28%** |
| **S4** | Có booking confirmed hợp lệ | **1.400** | **14%** |

Sơ đồ:

~~~mermaid
flowchart TD
    S0["S0: 10.000 người bắt đầu tìm kiếm"] -->|"Qua bước: 80%"| S1["S1: 8.000 thấy kết quả"]
    S1 -->|"Qua bước: 70%"| S2["S2: 5.600 xem listing"]
    S2 -->|"Qua bước: 50%"| S3["S3: 2.800 bắt đầu booking"]
    S3 -->|"Qua bước: 50%"| S4["S4: 1.400 người confirmed"]
~~~

Vì funnel là strict-sequential, ta phải kiểm tra:

\[
10.000\ge8.000\ge5.600\ge2.800\ge1.400.
\]

**Điều kiện giảm dần là cần nhưng chưa đủ.** Nếu người xem listing và người bắt đầu booking là **hai tập khác nhau**, count giảm dần vẫn có thể xuất hiện dù funnel không đúng trình tự. Cần kiểm tra user ID và timestamp ở cấp bản ghi.

## 6. Step conversion, cumulative conversion và drop-off

Gọi \(n_0,\ldots,n_4\) là lượng user unique đạt từng bước.

Với chuyển tiếp từ \(S_{i-1}\) sang \(S_i\):

\[
p_i=\frac{n_i}{n_{i-1}},\qquad
d_i=n_{i-1}-n_i,\qquad
r_i=1-p_i.
\]

Ở đây \(p_i\) là **tỷ lệ vượt qua bước trong số đã tới bước trước**, \(d_i\) là **số người chưa vượt**, \(r_i\) là **tỷ lệ rơi ở chuyển tiếp**.

| Chuyển tiếp | Người vào bước | Người qua | **Step conversion** | **Drop-off users** | **Drop-off rate** |
| --- | ---: | ---: | ---: | ---: | ---: |
| S0→S1 | **10.000** | **8.000** | **80%** | **2.000** | **20%** |
| S1→S2 | **8.000** | **5.600** | **70%** | **2.400** | **30%** |
| S2→S3 | **5.600** | **2.800** | **50%** | **2.800** | **50%** |
| S3→S4 | **2.800** | **1.400** | **50%** | **1.400** | **50%** |

Cumulative conversion ở S3 = \(2.800/10.000=28\%\); end-to-end conversion ở S4 = \(1.400/10.000=\boxed{14\%}\).

Do đó:

\[
\frac{1.400}{10.000}
=\frac{8.000}{10.000}
\times\frac{5.600}{8.000}
\times\frac{2.800}{5.600}
\times\frac{1.400}{2.800}
=0{,}8\times0{,}7\times0{,}5\times0{,}5
=0{,}14.
\]

**Không lấy mỗi drop-off rate nhân cho 10.000.** Mẫu số của từng tỷ lệ bước là **người thực sự đi tới bước trước**. Việc ghi cả step conversion và cumulative conversion giúp người xem không nhầm 50% ở bước booking với 50% toàn user base.

## 7. Vì sao tổng drop-off bằng người chưa hoàn tất nhưng không là cơ hội thu hồi?

\[
\sum_{i=1}^{4} d_i
=2.000+2.400+2.800+1.400
=\boxed{8.600}.
\]

Trong một **strict funnel** với cửa sổ hoàn chỉnh và mỗi user chỉ có một vị trí rơi đầu tiên, 8.600 chính bằng:

\[
n_0-n_4=10.000-1.400.
\]

Đây là **số người chưa đạt outcome cuối** sau khi bắt đầu, không phải “8.600 đơn hàng bị mất”. Một số người có nhu cầu tìm kiếm thông tin nhưng chưa muốn thuê; một số gặp điều kiện tồn kho/giá ngoài phạm vi feature; một số có thể thành công trong kênh khác.

Hơn nữa, nếu một user có **nhiều phiên/hành trình**, đếm drop-off theo từng session có thể cho cùng user xuất hiện ở nhiều điểm rơi. Lúc đó tổng drop-off sessions **không thể** so với distinct users ban đầu. Phải nhất quán grain.

## 8. Thế nào là quy mô cơ hội tại điểm rơi?

Để sizing đúng, cần trả lời bốn câu:

1. **Ai đang rơi?** Có bao nhiêu người đến bước, đủ điều kiện qua bước và chưa đi tiếp?
2. **Có lý do khả thi để can thiệp không?** Lỗi UX, latency, thông tin giá, tồn kho, phê duyệt, đo lường?
3. **Can thiệp giúp tăng xác suất vượt bước bao nhiêu?** Một **giả định kịch bản**, benchmark có điều kiện hoặc ước lượng từ A/B test.
4. **Người được cứu còn phải qua bao nhiêu bước?** Cần dự báo xác suất tới confirmed ở phần hành trình còn lại.

Hai cách đặt giả định tương đương về số người được cứu **trong một cohort có cố định số vào bước**:

- **Tăng tuyệt đối step conversion** thêm \(\delta_i\), ví dụ từ 50% lên 54% là **+4 điểm phần trăm**.
- **Cứu tỷ lệ \(q_i\) trong nhóm drop-off**, ví dụ 224/2.800 = **8% người đang rơi** tại S2→S3.

Vì \(d_i=n_{i-1}(1-p_i)\), nếu giả định chỉ cải thiện chuyển tiếp i:

\[
\boxed{\delta_i=q_i(1-p_i)}
\qquad\Longleftrightarrow\qquad
\boxed{q_i=\frac{\delta_i}{1-p_i}}
\]

với \(p_i<1\). Không trộn **+4% tương đối**, **+4 điểm phần trăm**, và **cứu 4% nhóm rơi**. Chúng có thể tạo kết quả rất khác nhau.

## 9. Mô hình cơ hội từ một bước tới outcome cuối

Với \(K=4\) chuyển tiếp, đặt:

\[
Q_i=\prod_{j=i+1}^{K}p_j
\]

là **tích tỷ lệ vượt qua các bước ở sau chuyển tiếp i**, theo funnel nền. Với \(i=K\), quy ước tích rỗng \(Q_K=1\).

Nếu can thiệp tăng chuyển đổi **chỉ ở bước i** thêm \(\delta_i\) điểm xác suất và **các bước còn lại có tỷ lệ giữ nguyên**, số người qua bước i thêm dự kiến:

\[
\mathrm{RescuedStepUsers}_i=n_{i-1}\delta_i.
\]

Số người confirmed cuối tăng thêm **kỳ vọng**, trong mô hình giữ nguyên phần sau:

\[
\boxed{
\Delta C_i
=n_{i-1}\delta_i Q_i
=d_i q_i Q_i.
}
\]

**Đây là mô hình kịch bản, không tự là ước lượng nhân quả.** Nó giả định can thiệp không thay đổi quần thể vào bước i, không làm đổi tỷ lệ các bước trước/sau và người được cứu có cơ hội downstream giống tỷ lệ nền. Nếu những người được cứu khó/chưa có nhu cầu thuê, \(Q_i\) của họ có thể **thấp hơn nhiều**. Nếu vấn đề là lỗi giao diện với người rất có ý định thuê, có thể ngược lại. Cần dữ liệu hoặc thí nghiệm để biện hộ giả định.

## 10. Xác suất đi tiếp sau từng điểm rơi

Từ các bước nền:

\[
p_1=0{,}80,\quad p_2=0{,}70,\quad
p_3=0{,}50,\quad p_4=0{,}50.
\]

| Chuyển tiếp đang cân nhắc | Các bước còn lại | \(Q_i\), xác suất confirmed nếu đã vượt chuyển tiếp i |
| --- | --- | ---: |
| **S0→S1** | S1→S2, S2→S3, S3→S4 | \(0{,}7\times0{,}5\times0{,}5=\boxed{17,5\%}\) |
| **S1→S2** | S2→S3, S3→S4 | \(0{,}5\times0{,}5=\boxed{25\%}\) |
| **S2→S3** | S3→S4 | \(\boxed{50\%}\) |
| **S3→S4** | Không còn bước nào | \(\boxed{100\%}\) |

Cùng cứu 100 người qua một chuyển tiếp, số confirmed thêm kỳ vọng theo mô hình này là **17,5**, **25**, **50** hoặc **100** tùy vị trí bước. Một lượt “đi tiếp” ở bước đầu **không bằng** một confirmed cuối.

Các con số fractional như 17,5 là **giá trị kỳ vọng**, không phải khẳng định có nửa người trong dữ liệu thật.

## 11. Trần có điều kiện: nếu cứu toàn bộ drop-off của một bước?

Để có một **mốc tham chiếu tối đa trong mô hình giữ nguyên downstream**, giả sử chuyển đổi ở **riêng chuyển tiếp i thành 100%**, tức **toàn bộ \(d_i\)** được cứu qua chuyển tiếp đó.

\[
\boxed{
\mathrm{ModelCeiling}_i=d_i Q_i.
}
\]

| Điểm rơi | Drop-off | Downstream \(Q_i\) | **Trần tăng confirmed kỳ vọng nếu cứu hết drop-off của riêng bước đó** |
| --- | ---: | ---: | ---: |
| S0→S1 | **2.000** | **17,5%** | **350** |
| S1→S2 | **2.400** | **25%** | **600** |
| S2→S3 | **2.800** | **50%** | **1.400** |
| S3→S4 | **1.400** | **100%** | **1.400** |

Ví dụ, ở S0→S1, dù cứu đủ **2.000 người** vào trang kết quả, nếu những người đó chuyển tiếp như nền, ta kỳ vọng chỉ có:

\[
2.000\times0{,}7\times0{,}5\times0{,}5
=\boxed{350\ \text{confirmed users thêm}}.
\]

**Tên gọi cần trung thực:** đây là **trần có điều kiện theo mô hình single-step, downstream fixed**, không phải trần nhân quả tuyệt đối của sản phẩm. Nếu can thiệp tác động đồng thời các bước sau, trần này không còn ràng buộc cứng. Nếu người được cứu không giống người vốn qua bước, không thể lấy nó làm số chắc chắn đạt được.

Đừng xếp hạng roadmap chỉ từ bảng trần. Các giả định “cứu 100% nhóm rơi” gần như không khả thi với hành vi tự nguyện, tồn kho hoặc điều kiện nghiệp vụ.

## 12. Kịch bản khả thi: cải thiện step conversion bao nhiêu?

Giả định team product có bốn **phương án thử nghiệm độc lập**, mỗi phương án chỉ tác động một bước, giữ nguyên các bước khác:

| Can thiệp giả định | Step conversion nền → giả định | **Uplift tuyệt đối** | Người vượt bước thêm | Downstream \(Q_i\) | **Confirmed thêm kỳ vọng** |
| --- | --- | ---: | ---: | ---: | ---: |
| Làm rõ trạng thái tải kết quả | **80%→82%** | **+2 đpt** | **200** | **17,5%** | **35** |
| Cải thiện bộ lọc/listing discovery | **70%→73%** | **+3 đpt** | **240** | **25%** | **60** |
| Giảm ma sát bắt đầu đặt thuê | **50%→54%** | **+4 đpt** | **224** | **50%** | **112** |
| Sửa lỗi xác nhận booking | **50%→53%** | **+3 đpt** | **84** | **100%** | **84** |

Kiểm tra phương án S2→S3:

\[
\Delta C_3=5.600\times0{,}04\times0{,}50
=\boxed{112}.
\]

Tỷ lệ người đang rơi mà phương án này cần cứu:

\[
q_3=\frac{224}{2.800}=\boxed{8\%}.
\]

Tác động lên end-to-end rate trong mô hình:

\[
\frac{1.400+112}{10.000}-\frac{1.400}{10.000}
=15{,}12\%-14\%
=\boxed{+1{,}12\ \text{điểm phần trăm}}.
\]

**Uplift 4 đpt ở step conversion không đồng nghĩa end-to-end conversion tăng 4 đpt.** Các bước phía sau làm giảm số người cuối cùng hoàn tất.

Các uplift **+2/+3/+4/+3 đpt là giả định minh họa**, chưa xuất phát từ experiment hoặc benchmark đã kiểm chứng. Không báo các số confirmed thêm này như doanh thu chắc chắn.

## 13. Phân biệt phần trăm tương đối, điểm phần trăm và phần drop-off được cứu

Với S2→S3 có step conversion nền 50%:

| Cách nói | Chuyển đổi giả định | Người thêm qua bước trên 5.600 entrants | Confirmed thêm nếu downstream 50% |
| --- | ---: | ---: | ---: |
| **Tăng 4 điểm phần trăm** | **50%→54%** | **224** | **112** |
| **Tăng 4% tương đối** | **50%→52%** | **112** | **56** |
| **Cứu 4% của 2.800 drop-off** | **50%→52%** | **112** | **56** |
| **Cứu 8% của 2.800 drop-off** | **50%→54%** | **224** | **112** |

Muốn roadmap đáng tin, mọi giả định uplift phải có **đơn vị rõ**: absolute pp, relative percent, hay recoverable share of lost users. Không để chữ “tăng 4%” mơ hồ khiến cơ hội bị ước lượng gấp đôi.

## 14. Quy đổi cơ hội thành giá trị kinh doanh: phải dùng đúng đơn vị

Giả định **mỗi confirmed user tăng thêm trong cohort này** đóng góp trung bình **250.000 VNĐ contribution margin**, đã phù hợp với định nghĩa outcome theo user (mỗi người được tính một lần). Khi ấy:

\[
\mathrm{IncrementalContribution}_i
=\Delta C_i\times250.000\ \mathrm{VNĐ}.
\]

| Phương án | Confirmed users thêm kỳ vọng | **Contribution thêm theo cohort** |
| --- | ---: | ---: |
| Kết quả tìm kiếm | **35** | **8.750.000 VNĐ** |
| Listing discovery | **60** | **15.000.000 VNĐ** |
| Bắt đầu booking | **112** | **28.000.000 VNĐ** |
| Xác nhận booking | **84** | **21.000.000 VNĐ** |

Đây là **gross incremental contribution trước chi phí triển khai, vận hành, ưu đãi và rủi ro**. Không gọi nó là lợi nhuận ròng/ROI khi chưa trừ chi phí.

Không **nhân 28 triệu với 30 ngày** nếu 10.000 người là tổng của một cohort chưa có cadence; trước khi ngoại suy phải biết số cohort mới mỗi ngày, overlap người dùng, mix thị trường, năng lực hàng tồn và rủi ro bão hòa.

Nếu contribution margin thực tế tính theo **booking** chứ không theo **confirmed user**, cần mô hình số booking/user tăng thêm và contribution phân phối, không tự coi một người tương ứng đúng một booking.

## 15. Phân tích độ nhạy: phương án nào vẫn đáng xem nếu uplift thấp?

Một uplift chưa được thực nghiệm xác nhận là **giả định**, nên phải có kịch bản thay vì một điểm dự báo duy nhất.

Cho phương án S2→S3, giữ \(n_2=5.600\), downstream \(p_4=50\%\), contribution 250.000 VNĐ:

| Kịch bản | Step uplift tuyệt đối | Qua bước thêm | Confirmed thêm kỳ vọng | Contribution thêm |
| --- | ---: | ---: | ---: | ---: |
| **Thấp** | **+1 đpt** | **56** | **28** | **7.000.000 VNĐ** |
| **Cơ sở** | **+4 đpt** | **224** | **112** | **28.000.000 VNĐ** |
| **Cao** | **+6 đpt** | **336** | **168** | **42.000.000 VNĐ** |

Đây là **khoảng kịch bản theo các giả định khác nhau**, **không phải khoảng tin cậy 95%**. Kịch bản cao không phải con số có 95% cơ hội đạt được. Khi có kết quả A/B hoặc mô hình có uncertainty, có thể dùng interval có phương pháp/giả định rõ để ước lượng **phân phối hiệu quả**, không tự gắn nhãn thống kê cho bảng này.

Để kiểm tra rủi ro, cũng có thể cho downstream của nhóm được cứu khác 50%, ví dụ 30% hoặc 60%:

\[
224\times30\%=67{,}2,\quad
224\times50\%=112,\quad
224\times60\%=134{,}4.
\]

Đây là kỳ vọng, không phải count quan sát. Vì nhóm được cứu khác nhóm vốn đi tiếp, độ nhạy với **downstream rate** thường quan trọng không kém độ nhạy với uplift ở bước.

## 16. Một can thiệp “tăng bước” có thể không tạo confirmed thật

Không phải mọi biến động step conversion đều là giá trị:

- Tăng click do **nút đặt thuê gây hiểu nhầm** có thể làm S2→S3 tăng nhưng tỷ lệ S3→S4 giảm mạnh.
- Tự động mở checkout khiến nhiều người được tính booking_started mà không có ý định mua.
- Loại sản phẩm hết hàng ra khỏi search results có thể tăng tỷ lệ xem listing nhưng giảm sự đa dạng phù hợp ở tương lai.
- Thay đổi event instrumentation có thể tăng số bước được ghi, dù hành vi không đổi.
- Giảm xác minh gian lận có thể làm confirmed tăng nhưng tăng refund, dispute hoặc rủi ro tuân thủ.

Ví dụ nếu phương án làm S2→S3 từ 50% lên 54% nhưng S3→S4 từ **50% xuống 45%**, số confirmed dự kiến là:

\[
5.600\times0{,}54\times0{,}45
=\boxed{1.360{,}8},
\]

**thấp hơn baseline 1.400**, dù step conversion trước đó tăng. Đây là một kịch bản giả định riêng, không gộp với bảng +112.

Do đó primary success metric nên là **outcome có giá trị cuối**, kèm guardrails: hủy booking, hoàn tiền, lỗi, chất lượng khách, tính công bằng và thời gian xử lý.

## 17. Cải thiện nhiều bước: không cộng cơ hội đơn bước một cách máy móc

Nếu cải thiện **cùng lúc** S1→S2 thêm 3 đpt và S2→S3 thêm 4 đpt, các tỷ lệ mới là:

\[
p_1=0{,}80,\quad p_2=0{,}73,\quad
p_3=0{,}54,\quad p_4=0{,}50.
\]

Confirmed kỳ vọng dưới giả định downstream và reach chỉ thay đổi qua hai bước:

\[
10.000\times0{,}80\times0{,}73\times0{,}54\times0{,}50
=\boxed{1.576{,}8}.
\]

So baseline 1.400:

\[
\boxed{\Delta C_{\mathrm{both}}=176{,}8}.
\]

Nếu tính riêng từng can thiệp trên baseline:

- S1→S2 riêng: **+60** confirmed.
- S2→S3 riêng: **+112** confirmed.
- Cộng đơn giản: **+172**.

Nhưng kết hợp là **+176,8**, chênh **+4,8** do thêm người vào S2 tạo thêm cơ hội hưởng cải thiện ở S2→S3:

\[
10.000\times0{,}80\times0{,}03\times0{,}04\times0{,}50
=4{,}8.
\]

Đây là **tương tác số học trong mô hình nhân xác suất**, không tự là synergy nhân quả đã được quan sát. Trên thực tế có thể có **tác động cạnh tranh hoặc thay đổi downstream mix** làm kết quả nhỏ hơn hoặc âm. Cần factorial test, holdout hoặc các thiết kế phù hợp để tách tác động nếu nhiều can thiệp triển khai cùng kỳ.

## 18. Ưu tiên theo phân khúc: điểm rơi toàn hệ thống che khác biệt

Một cách chia **chính bộ 10.000 user giả định** thành hai phân khúc **App/Web loại trừ nhau**:

| Bước | App users | Web users | Tổng |
| --- | ---: | ---: | ---: |
| S0 tìm kiếm | **4.000** | **6.000** | **10.000** |
| S1 thấy kết quả | **3.600** | **4.400** | **8.000** |
| S2 xem listing | **2.700** | **2.900** | **5.600** |
| S3 bắt đầu booking | **1.350** | **1.450** | **2.800** |
| S4 confirmed | **675** | **725** | **1.400** |

S0→S1:

- App pass \(3.600/4.000=\boxed{90\%}\), rơi **400 người**.
- Web pass \(4.400/6.000\approx\boxed{73{,}33\%}\), rơi **1.600 người**.

Như vậy **80% của 2.000 người rơi tại chuyển tiếp đầu** đến từ Web, trong khi Web chiếm **60% cohort gốc**. Đây là một manh mối điều tra hiệu suất render/compatibility trên Web, **không phải bằng chứng Web gây rơi do lỗi cụ thể**.

Nếu cải thiện S2→S3 **+4 đpt ở cả hai phân khúc** và giữ downstream 50%:

\[
\Delta C_{\mathrm{App}}=2.700\times0{,}04\times0{,}5=\boxed{54},
\]

\[
\Delta C_{\mathrm{Web}}=2.900\times0{,}04\times0{,}5=\boxed{58}.
\]

Tổng **54+58=112** như bảng chung. Khi chia segment phải giữ **cùng định nghĩa cohort/bước, phân khúc không chồng lấn**, và tránh dùng subsegment sau treatment như biến đặc trưng baseline nếu muốn suy hiệu ứng nhân quả.

Số rơi nhiều có thể chỉ vì phân khúc lớn. Khi so cơ hội, xem đồng thời **khối lượng, tỷ lệ, downstream yield, chi phí sửa và mức độ có thể tác động**.

## 19. Đừng đặt tất cả điểm rơi vào cùng một danh sách “ưu tiên”

Một bảng ưu tiên nên có cả **giá trị có thể thu**, **độ tin cậy giả định**, **khả năng can thiệp**, **chi phí** và **rủi ro**:

| Điểm rơi | Confirmed thêm theo kịch bản cơ sở | Có thể can thiệp bằng gì? | Thông tin cần trước khi ưu tiên |
| --- | ---: | --- | --- |
| S0→S1 | **35** | Tốc độ tìm kiếm, render, fallback | Tỷ lệ client telemetry bị chặn, latency, lỗi theo thiết bị |
| S1→S2 | **60** | Discovery, sắp xếp listing, thông tin sản phẩm | Search relevance, availability, tiêu chí trải nghiệm phù hợp |
| S2→S3 | **112** | Giá/chi phí minh bạch, CTA, booking flow | Lý do từ chối bắt đầu booking, tồn kho, ý định thực |
| S3→S4 | **84** | Validation, retry, payment/reliability | Lỗi giao dịch thật, fraud, dispute, rate payment decline |

Nếu chi phí và rủi ro của bốn phương án khác nhau, phương án có **112 confirmed thêm** chưa chắc tối ưu. Ví dụ sửa một validation bug nhỏ có thể rẻ và khẩn cấp hơn thiết kế lại checkout. Một vấn đề privacy hoặc access cũng có thể bắt buộc sửa dù uplift KPI nhỏ.

**Không gán “xác suất thành công 80%” tùy ý** chỉ để có một điểm ranking tổng hợp. Nếu có model xác suất thành công, phải ghi nguồn và cách hiệu chỉnh; nếu chưa có, hãy dùng **dải kịch bản, độ tin cậy định tính có giải thích và kế hoạch học thêm bằng test**.

## 20. Opportunity sizing phải phân biệt người có thể cứu và người có lý do rời

Nhóm rơi ở S2→S3 có **2.800 người** trong ví dụ nhưng không đồng chất:

- **Không còn nhu cầu ở thời điểm này:** hành vi khám phá, không có ý định booking ngay.
- **Không có sản phẩm khả dụng:** giá/tồn kho/vị trí không đáp ứng; giảm ma sát UI không tạo booking.
- **Gặp lỗi kỹ thuật:** timeout, nút không phản hồi, validation hiển thị sai.
- **Còn cần cân nhắc:** xem nhiều sản phẩm, cần phê duyệt, có thể quay lại sau cửa sổ.
- **Thiếu ghi nhận:** client không emit booking_started dù request tới server.

Một can thiệp chỉ tác động được **một hoặc vài nhóm**. Nên ước lượng:

\[
\text{EligibleForFix}_i
=\text{ObservedDropoff}_i
\times\text{fraction truly addressable},
\]

rồi mới đặt recovery rate **trên nhóm có thể can thiệp**, không coi toàn bộ drop-off là addressable.

Ví dụ giả định riêng: nếu trong 2.800 người rơi chỉ 600 người có lỗi hiển thị liên quan đến checkout và fix giúp 20% nhóm lỗi đi tiếp, sẽ có **120 người qua bước thêm**. Nếu downstream yield của nhóm ấy là 50%, dự kiến **60 confirmed thêm** — **không phải 2.800 hay 600**. Nhóm 600 và tỷ lệ 20% trong ví dụ là **giả định riêng**, không lấy cộng vào kịch bản 112 người của mục 12.

Muốn tin phần “addressable”, cần phân loại lý do rời bằng log lỗi, khảo sát có thiết kế, phiên session, phỏng vấn và dữ liệu giao dịch; không thể suy nguyên nhân chỉ từ funnel drop-off.

## 21. Cohort, trình tự và thời gian theo dõi quyết định độ tin cậy

Một funnel có thể được định nghĩa theo **session**, **user**, **journey**, **booking** hoặc **request**. Khác grain dẫn tới những câu hỏi khác nhau:

| Grain | Ý nghĩa | Rủi ro nếu dùng cho ví dụ user confirmed |
| --- | --- | --- |
| **User** | Người đạt bước trong cửa sổ | Cần chọn t0/journey và identity nhất quán |
| **Session** | Một phiên có vượt bước không | Một người nhiều phiên, drop-off lặp |
| **Journey** | Một hành trình có ID và điều kiện kết thúc | Một người có nhiều journeys; cần policy chọn |
| **Booking ID** | Một đơn có vào trạng thái confirmed không | Không thay thế xác suất một user có confirmed |
| **Event** | Tổng log ghi nhận | Retry và nhiều thao tác tạo count lớn |

Đối với user-level funnel này:

1. Xác định **S0 đầu tiên hợp lệ** trên một người trong cohort và lưu t0.
2. Xác định các bước theo **thứ tự xảy ra thật** và trong cửa sổ \([t0,t0+7\ \text{ngày})\).
3. Dùng **journey_id** hoặc khóa liên hệ booking nếu user có nhiều hành trình để không ghép chéo.
4. Mỗi user được tính tối đa **một lần ở mỗi bước**.
5. Chỉ đánh giá final outcome khi user **đủ 7 ngày theo dõi và các nguồn đủ dữ liệu**.
6. Không gọi người chưa qua S4 là drop-off cuối nếu họ **vẫn chưa đủ thời gian có thể confirmed**.

Nếu gộp sự kiện S2 xảy ra **trước S1** chỉ vì cùng user trong cùng tháng, funnel sẽ cho tỷ lệ cao giả. Nếu chọn S0 đầu tiên nhưng ghép confirmed của một hành trình khác, đó là attribution không đúng.

## 22. Rủi ro sai dữ liệu tại từng bước

| Bước | Source cần xác minh | Lỗi thường thấy |
| --- | --- | --- |
| S0 search_started | Client intent, event contract | Double-click, background search, bot, retry |
| S1 results_rendered | Client render/visibility rule | Server trả 200 nhưng UI không render; event bị chặn |
| S2 listing_viewed | Client view/click semantics | Một người xem nhiều listing; thiếu attribution |
| S3 booking_started | Client flow + server request trace | Modal tự mở tạo “start” giả; identity lỗi |
| S4 booking_confirmed | **Booking domain state** có booking_id | Nhầm CREATED/PENDING, webhook retry, trạng thái rollback |

**Nguồn chuẩn thay đổi theo sự thật cần đo.** Client thường có bằng chứng tốt hơn về render/click, backend/domain quyết định booking confirmed. Không kết luận “S1→S2 rơi 30% do UX” trước khi kiểm tra client coverage; không gọi lỗi tracking là mất chuyển đổi thật.

Các kiểm tra tối thiểu:

- Số user unique, event_id unique và event ordering.
- Cohort eligibility trước t0, timezone và identity as-of.
- Source completeness theo app version/platform/market.
- Late-arriving events, watermark và cửa sổ maturity.
- JOIN cardinality, NULL keys và booking_id attribution.
- Trạng thái booking có thể đảo: ever confirmed trong 7 ngày khác confirmed tại snapshot.

Nếu một bước thiếu nguồn, số drop-off quan sát có thể **bị phóng đại**. Khi đó không được sử dụng bảng cơ hội như thực tế chắc chắn; cần khôi phục dữ liệu hoặc sensitivity bounds.

## 23. Missingness, censoring và competing paths

Ba hiện tượng thường trông giống nhau trên biểu đồ nhưng khác về bản chất:

**Source missing:** sự kiện có thể đã xảy ra nhưng collector không ghi/không nhận. Không thể mặc định **Y=0** hoặc “user rơi”.

**Right censoring:** người dùng mới bắt đầu tìm kiếm hai ngày trước snapshot, trong khi cần 7 ngày để hoàn tất. Họ còn thời gian, nên chưa được phân loại là thất bại.

**Competing journey:** người dùng tìm kiếm bằng web rồi đặt qua ứng dụng, deep link hoặc kênh hỗ trợ; nếu funnel không nối được identity/journey, confirmed thật có thể bị bỏ sót trong tuyến strict.

Một cohort phải có trạng thái **eligible, matured, source_complete, in_strict_path**. Có thể trình bày thêm:

| Số lượng cần báo | Ý nghĩa |
| --- | --- |
| **Assigned/eligible** | Quần thể ban đầu; dùng cho ITT nếu có randomization |
| **Matured** | Đã đủ thời gian theo dõi |
| **Source complete** | Có thể đánh giá outcome với độ đầy đủ đã kiểm tra |
| **Strict-path users** | Có thể truy đúng hành trình yêu cầu |
| **Alternative-path confirmed** | Kết quả ở luồng khác, phải báo riêng |

Chỉ dùng số giảm dần 10.000→1.400 để sizing khi điều kiện chất lượng và đo lường **đã được xác minh**. Nếu không đủ, đánh dấu ước lượng là preliminary.

## 24. Kiểm định giả thuyết: từ kịch bản sang hiệu ứng đáng tin

Phương trình funnel giúp **tạo giả thuyết và thiết kế phép thử**; nó không tự chứng minh can thiệp tạo ra uplift.

Ví dụ với phương án giảm ma sát S2→S3:

- **Giả thuyết sản phẩm:** làm rõ chi phí và availability trước CTA sẽ tăng booking_started có chủ đích.
- **Primary outcome:** user có ≥1 booking confirmed trong 7 ngày từ t0.
- **Diagnostic metric:** user đến S2 rồi chuyển S3; nên dùng đúng cửa sổ/grain.
- **Guardrails:** cancellation, refunds, failed payment, khiếu nại, thời gian hoàn thành và lỗi kỹ thuật.
- **Thiết kế:** randomize user từ trước treatment trong quần thể đủ điều kiện, giữ assignment ổn định và tránh chọn mẫu hậu treatment.
- **Phân tích:** đo **ITT end-to-end** trên mọi assigned user; stage conversion để giải thích cơ chế, không thay thế primary outcome.

Nếu test cho thấy step conversion tăng 4 đpt nhưng confirmed end-to-end không tăng, cần kiểm tra downstream quality và khả năng hành vi dịch chuyển, không cố giữ mô hình +112 như “cơ hội đã tạo”.

**Độ bất định:** dùng khoảng tin cậy hoặc posterior interval có phương pháp đúng với đơn vị randomization; nhiều test/segment phải cân nhắc multiple comparisons và repeated looks. Không coi uplift quan sát 4 đpt là hiệu ứng chắc chắn nếu sample nhỏ hoặc nguồn thiếu.

## 25. Python — tính toàn bộ funnel và tỷ lệ theo bước

Code tự chứa, sử dụng pandas và NumPy trên số liệu **giả định tổng hợp**, không cần kết nối warehouse. Mã **không được thực thi trong bước biên soạn bài**.

~~~python
import numpy as np
import pandas as pd

stages = [
    ("S0", "search_started", 10000),
    ("S1", "search_results_rendered", 8000),
    ("S2", "listing_viewed", 5600),
    ("S3", "booking_started", 2800),
    ("S4", "booking_confirmed", 1400),
]
funnel = pd.DataFrame(
    stages, columns=["stage", "event_name", "users"]
)

assert funnel["stage"].is_unique
assert funnel["users"].ge(0).all()
assert funnel["users"].is_monotonic_decreasing
assert len(funnel) == 5

base_users = int(funnel.iloc[0]["users"])
final_users = int(funnel.iloc[-1]["users"])
funnel["cumulative_rate"] = funnel["users"] / base_users
assert base_users == 10000 and final_users == 1400
assert np.isclose(funnel.iloc[-1]["cumulative_rate"], 0.14)

rows = []
for i in range(1, len(funnel)):
    before = int(funnel.iloc[i-1]["users"])
    after = int(funnel.iloc[i]["users"])
    step_rate = after / before
    rows.append({
        "step": f"S{i-1}->S{i}",
        "entered": before,
        "passed": after,
        "dropped": before - after,
        "pass_rate": step_rate,
        "drop_rate": 1 - step_rate,
    })
step = pd.DataFrame(rows)
assert step["dropped"].tolist() == [
    2000, 2400, 2800, 1400
]
assert np.allclose(
    step["pass_rate"], [0.8, 0.7, 0.5, 0.5]
)
assert step["dropped"].sum() == 8600
assert np.isclose(
    step["pass_rate"].prod(), final_users/base_users
)
print(funnel)
print(step)
~~~

**Không chuyển logic này thành COUNT(*) trên bảng event nhiều dòng/người.** Trước khi có các counts, cần dedup user/step, xác nhận thời điểm tuần tự và source complete.

## 26. Python — trần cơ hội và bốn kịch bản uplift

Đoạn này tiếp tục bảng step vừa tạo. Tích downstream được tính **bắt đầu sau bước đang thay đổi**, vì người mới cứu qua bước i vẫn phải hoàn tất các bước còn lại.

~~~python
import numpy as np
import pandas as pd

rates = step["pass_rate"].to_numpy(dtype=float)
entered = step["entered"].to_numpy(dtype=float)
dropped = step["dropped"].to_numpy(dtype=float)

downstream = np.array([
    np.prod(rates[i+1:]) for i in range(len(rates))
])
step["downstream_rate"] = downstream
step["model_ceiling"] = dropped * downstream
assert np.allclose(
    downstream, [0.175, 0.25, 0.5, 1.0]
)
assert np.allclose(
    step["model_ceiling"], [350, 600, 1400, 1400]
)

# Chỉ một chuyển tiếp thay đổi cho mỗi kịch bản.
absolute_uplift = np.array([0.02, 0.03, 0.04, 0.03])
step["uplift_abs"] = absolute_uplift
step["rescued_step_users"] = entered * absolute_uplift
step["rescued_drop_share"] = (
    step["rescued_step_users"] / dropped
)
step["incremental_final"] = (
    step["rescued_step_users"] * downstream
)
step["incremental_final_pp"] = (
    100 * step["incremental_final"] / base_users
)
step["contribution_vnd"] = (
    step["incremental_final"] * 250000
)

assert np.allclose(
    step["rescued_step_users"], [200, 240, 224, 84]
)
assert np.allclose(
    step["rescued_drop_share"], [0.10, 0.10, 0.08, 0.06]
)
assert np.allclose(
    step["incremental_final"], [35, 60, 112, 84]
)
assert np.allclose(
    step["contribution_vnd"],
    [8750000, 15000000, 28000000, 21000000]
)
print(step[[
    "step", "dropped", "downstream_rate",
    "model_ceiling", "uplift_abs", "rescued_step_users",
    "rescued_drop_share", "incremental_final",
    "incremental_final_pp", "contribution_vnd"
]])
~~~

**Không cộng bốn dòng incremental_final thành một forecast** nếu dự kiến triển khai các thay đổi đồng thời: denominator các bước thay đổi và tồn tại tương tác. Các dòng là **bốn kịch bản single-step độc lập trên cùng baseline**.

## 27. Python — sensitivity, phân khúc và tương tác giữa hai bước

~~~python
import numpy as np
import pandas as pd

# Ba kịch bản giả định cho S2->S3.
uplifts = np.array([0.01, 0.04, 0.06])
additional = 5600 * uplifts * 0.50
contributions = additional * 250000
assert np.allclose(additional, [28, 112, 168])
assert np.allclose(
    contributions, [7000000, 28000000, 42000000]
)

# Các phân khúc loại trừ nhau, số gộp khớp funnel chính.
segments = pd.DataFrame({
    "segment": ["App", "Web"],
    "S0": [4000, 6000],
    "S1": [3600, 4400],
    "S2": [2700, 2900],
    "S3": [1350, 1450],
    "S4": [675, 725],
}).set_index("segment")
assert segments.sum().tolist() == [
    10000, 8000, 5600, 2800, 1400
]
app_pass_first = segments.loc["App", "S1"] / (
    segments.loc["App", "S0"]
)
web_pass_first = segments.loc["Web", "S1"] / (
    segments.loc["Web", "S0"]
)
assert np.isclose(app_pass_first, 0.9)
assert np.isclose(web_pass_first, 4400/6000)
segment_incremental = segments["S2"] * 0.04 * 0.50
assert np.allclose(segment_incremental, [54, 58])
assert np.isclose(segment_incremental.sum(), 112)

# Hai bước cùng thay đổi: tính lại từ đầu, không cộng
# các hiệu ứng riêng thành forecast đồng thời.
new_confirmed = 10000 * 0.8 * 0.73 * 0.54 * 0.5
combined_gain = new_confirmed - 1400
individual_sum = 60 + 112
interaction = combined_gain - individual_sum
assert np.isclose(new_confirmed, 1576.8)
assert np.isclose(combined_gain, 176.8)
assert np.isclose(interaction, 4.8)
print({
    "low_base_high_confirmed": additional.tolist(),
    "segment_increments": segment_incremental.to_dict(),
    "combined_gain_expected": combined_gain,
    "model_interaction_expected": interaction,
})
~~~

Code dùng **giá trị kỳ vọng** nên có thể cho phần thập phân của người; không được báo 1.576,8 như số confirmed thật đã quan sát. Khi truyền đạt, có thể nói “khoảng 1.577 theo giả định”, nhưng dữ liệu thực cần kiểm định và báo uncertainty.

## 28. SQL — dựng strict user funnel theo thời gian và khóa hành trình

Ví dụ sau theo **PostgreSQL-style**, dành cho người học chuyển thành truy vấn thật sau khi xác minh schema. Giả định:

- Bảng **journey_cohort** có đúng một **canonical user** và một **journey_id** được chọn tại t0.
- Cờ **source_complete** khẳng định cả cửa sổ và các nguồn đã chốt; trong bộ ví dụ cả 10.000 user đều true.
- Bảng **product_events** chứa occurred_at, event_name, journey_id, user_id, đã có contract và dedup retry.
- Bảng **booking_confirmations** là fact authoritative của trạng thái CONFIRMED, có booking_id và journey_id liên kết được.

~~~sql
WITH cohort AS (
    SELECT
        user_id,
        journey_id,
        started_at AS t0
    FROM journey_cohort
    WHERE eligible_at_t0 = TRUE
      AND source_complete = TRUE
),
strict_path AS (
    SELECT
        c.user_id,
        c.journey_id,
        c.t0,
        s1.at_time AS t1,
        s2.at_time AS t2,
        s3.at_time AS t3,
        s4.at_time AS t4
    FROM cohort AS c
    LEFT JOIN LATERAL (
        SELECT MIN(e.occurred_at) AS at_time
        FROM product_events AS e
        WHERE e.user_id = c.user_id
          AND e.journey_id = c.journey_id
          AND e.event_name = 'search_results_rendered'
          AND e.occurred_at >= c.t0
          AND e.occurred_at < c.t0 + INTERVAL '7 days'
    ) AS s1 ON TRUE
    LEFT JOIN LATERAL (
        SELECT MIN(e.occurred_at) AS at_time
        FROM product_events AS e
        WHERE e.user_id = c.user_id
          AND e.journey_id = c.journey_id
          AND e.event_name = 'listing_viewed'
          AND e.occurred_at >= s1.at_time
          AND e.occurred_at < c.t0 + INTERVAL '7 days'
    ) AS s2 ON TRUE
    LEFT JOIN LATERAL (
        SELECT MIN(e.occurred_at) AS at_time
        FROM product_events AS e
        WHERE e.user_id = c.user_id
          AND e.journey_id = c.journey_id
          AND e.event_name = 'booking_started'
          AND e.occurred_at >= s2.at_time
          AND e.occurred_at < c.t0 + INTERVAL '7 days'
    ) AS s3 ON TRUE
    LEFT JOIN LATERAL (
        SELECT MIN(b.confirmed_at) AS at_time
        FROM booking_confirmations AS b
        WHERE b.user_id = c.user_id
          AND b.journey_id = c.journey_id
          AND b.is_valid_confirmation = TRUE
          AND b.confirmed_at >= s3.at_time
          AND b.confirmed_at < c.t0 + INTERVAL '7 days'
    ) AS s4 ON TRUE
)
SELECT
    COUNT(*) AS s0_users,
    COUNT(t1) AS s1_users,
    COUNT(t2) AS s2_users,
    COUNT(t3) AS s3_users,
    COUNT(t4) AS s4_users
FROM strict_path;
~~~

**Vì sao LEFT JOIN LATERAL?** Mỗi bước truy vấn mốc thời gian hợp lệ đầu tiên **sau bước trước**, không lấy sự kiện cùng tên ở trước hành trình. Một bước trước không có timestamp thì điều kiện bước sau không khớp. Kết quả một dòng/cohort user cho phép tính người duy nhất nếu cohort đảm bảo uniqueness.

**Những giới hạn phải nói rõ:**

- Nếu một người có nhiều booking/journeys, việc dùng cùng journey_id là **điều kiện quan trọng**; nếu nguồn booking không có khóa liên hệ, không được giả làm có.
- Lọc source_complete chỉ hợp lý khi đang lập **funnel của những user có dữ liệu hoàn chỉnh**; trong A/B test, nếu missing phụ thuộc treatment, đó **không tự còn là ITT**. Báo số eligible ban đầu, số bị thiếu và sensitivity riêng.
- Query không tự kiểm tra cờ source_complete được tạo đúng, cũng không tự xác minh identity hay state machine.
- Nếu business muốn đếm **confirmed hiện còn hiệu lực** thay vì **ever confirmed trong 7 ngày**, cần thay điều kiện b.is_valid_confirmation và policy trạng thái tương ứng.
- Với dữ liệu lớn, LATERAL per user có thể tốn chi phí; cân nhắc pre-aggregate theo journey_id, index và pipeline metrics đã đối soát.

## 29. R base — tính tỷ lệ và quy mô cơ hội độc lập

Khối R độc lập với Python, không cần file ngoài:

~~~r
n <- c(10000, 8000, 5600, 2800, 1400)
names(n) <- paste0("S", 0:4)
stopifnot(all(diff(n) <= 0), n[1] == 10000)

entered <- n[1:4]
passed <- n[2:5]
dropped <- entered - passed
p <- passed / entered
downstream <- vapply(seq_along(p), function(i) {
  if (i == length(p)) return(1)
  prod(p[(i+1):length(p)])
}, numeric(1))

uplift <- c(0.02, 0.03, 0.04, 0.03)
rescued <- entered * uplift
incremental <- rescued * downstream
ceiling <- dropped * downstream
margin <- incremental * 250000
tab <- data.frame(
  step = paste0("S",0:3,"-S",1:4),
  entered = entered, passed = passed,
  dropped = dropped, conversion = p,
  downstream = downstream, model_ceiling = ceiling,
  step_uplift = uplift, rescued_step = rescued,
  incremental_confirmed = incremental,
  contribution_vnd = margin
)

stopifnot(
  sum(dropped)==8600,
  isTRUE(all.equal(unname(p), c(.8,.7,.5,.5))),
  isTRUE(all.equal(
    unname(downstream), c(.175,.25,.5,1)
  )),
  isTRUE(all.equal(
    unname(ceiling), c(350,600,1400,1400)
  )),
  isTRUE(all.equal(
    unname(incremental), c(35,60,112,84)
  )),
  isTRUE(all.equal(n[5]/n[1], 0.14))
)
print(tab)
~~~

Kết quả R/Python trùng nhau chỉ cho biết **công thức và bảng tổng hợp phù hợp**; không tự chứng minh trạng thái nguồn hoặc giả định uplift là đúng. Không chạy các đoạn mã này trong giai đoạn biên soạn Knowledge.

## 30. Độ bất định trong phép đo và phép dự báo cần được tách

Có ít nhất ba nguồn bất định khác nhau:

| Nguồn | Câu hỏi | Cách xử lý |
| --- | --- | --- |
| **Measurement uncertainty** | Log có thiếu, replay, sai identity, thay đổi event contract? | Data QA, đối soát source, kiểm tra coverage, bounds cho missing |
| **Sampling/estimation uncertainty** | Tỷ lệ funnel và uplift đo từ mẫu có nhiễu không? | CI/posterior phù hợp unit, clustering, design và selection |
| **Model/behavioral uncertainty** | Người được cứu có cùng downstream rate? Có spillover, stock limits, khác intent? | Kịch bản thay đổi downstream, phân khúc, thử nghiệm, mô hình nhân quả |

Trong ví dụ, \(\widehat p_3=2.800/5.600=50\%\) là **tỷ lệ quan sát trên tập đã tới S2**. Mức **+4 đpt** ở bước S2→S3 là **giả định sản phẩm**, không có nghĩa đã ước lượng hiệu ứng A/B với p-value hoặc CI.

Nếu A/B test được randomize từ S0, **primary ITT** so S4 giữa tất cả user được gán, không mặc định so riêng S3 trên những người đã đến S2 rồi gọi đó là tác động nhân quả không điều kiện: việc đến S2 có thể bị treatment ảnh hưởng.

Khi dùng mô hình xác suất qua các bước, các tỷ lệ lấy trên nhóm đã vượt bước trước có thể phản ánh **selection**. Nhân các tỷ lệ nền là phép rút gọn mô tả hợp lệ của funnel hiện tại, nhưng thay một tỷ lệ bằng uplift giả định chỉ là mô hình **counterfactual có điều kiện mạnh**.

**Không coi bảng low/base/high là khoảng tin cậy.** Nếu phải đưa ra cam kết tài chính, cần trình bày riêng confidence về đo lường, hiệu ứng treatment, tính khả thi triển khai và sai số khi ngoại suy cohort.

## 31. Mẫu decision memo: từ điểm rơi tới đề xuất hành động

| Thành phần | Nội dung trong ví dụ giả định |
| --- | --- |
| **Câu hỏi kinh doanh** | Giảm rời hành trình để tăng người có booking confirmed trong 7 ngày |
| **Cohort & grain** | 10.000 canonical users bắt đầu search, đủ 7 ngày, source COMPLETE |
| **Kết quả nền** | 1.400 confirmed users = **14% end-to-end** |
| **Điểm rơi lớn nhất theo người** | S2→S3: **2.800 người**, pass **50%** |
| **Trần đơn bước theo mô hình** | Cứu hết drop-off S2→S3, downstream 50% ⇒ tối đa **1.400 confirmed thêm kỳ vọng** |
| **Giả thuyết can thiệp** | Làm rõ chi phí và giảm thao tác bắt đầu booking |
| **Kịch bản cơ sở** | Step conversion 50%→54%, tức **+4 đpt** |
| **Người qua S3 thêm** | 5.600×4%=**224** |
| **Confirmed thêm kỳ vọng** | 224×50%=**112** |
| **Giá trị sơ bộ** | 112×250.000 VNĐ = **28 triệu VNĐ contribution trước chi phí** |
| **Dải kịch bản** | Uplift 1/4/6 đpt ⇒ **28/112/168 confirmed** thêm |
| **Các giả định lớn** | Downstream của người được cứu giống baseline, không thay đổi các bước khác, không stock bottleneck |
| **Giới hạn dữ liệu** | Bảng giả định tổng hợp; chưa có bằng chứng uplift, chi phí và uncertainty |
| **Hành động tiếp** | Audit drop-off reason, phỏng vấn, phân khúc, chạy A/B với S4 primary và guardrails |

Đoạn kết luận phù hợp:

> “Trong cohort giả định 10.000 người, 2.800 người đến bước xem listing nhưng chưa bắt đầu booking; tỷ lệ đi tiếp là 50%. Nếu một thay đổi UX làm bước này tăng **4 điểm phần trăm** và nhóm mới qua bước có xác suất confirmed **50%** như baseline, dự kiến có **112 confirmed users tăng thêm**, tương ứng **28 triệu VNĐ contribution trước chi phí** cho cohort. Đây là phép sizing theo giả định, **chưa phải hiệu ứng nhân quả được đo**. Cần kiểm tra nguyên nhân rơi, nguồn dữ liệu và thử nghiệm trước khi quyết định triển khai.”

Đoạn memo nói rõ người rơi, tác động giả định, bước phía sau, kết quả cuối, đơn vị kinh tế và điều cần kiểm định.

## 32. Những sai lầm thường gặp khi sizing cơ hội funnel

| Sai lầm | Tác hại | Cách khắc phục |
| --- | --- | --- |
| **Drop-off = cơ hội thu hồi** | Phóng đại tiềm năng | Phân biệt observed lost, addressable, recoverable |
| **Cứu 100 người qua S1 = 100 confirmed** | Bỏ qua downstream | Nhân xác suất hoàn tất phần sau |
| **Tăng 4% = tăng 4 đpt** | Dự báo có thể gấp đôi | Viết rõ relative %, absolute pp, rescued share |
| **Dùng cùng 10.000 làm denominator mọi bước** | Sai tỷ lệ điều kiện | Dùng entered users của từng bước |
| **Cộng bốn trần đơn bước** | Đếm lợi ích chồng lấn | Mô hình đồng thời và tương tác |
| **Cộng các uplift riêng khi cùng triển khai** | Bỏ qua thay đổi stage reach | Tính lại toàn funnel |
| **Nhầm booking IDs với distinct users** | Sai grain KPI | Chốt unit trước khi tính |
| **Ghép event không theo thứ tự** | Funnel giả | Journey ID và timestamp progression |
| **Một user nhiều sessions bị tính nhiều lần** | Phóng đại drop-off | Policy chọn t0/cohort và unique user |
| **Source missing = user rời** | Phóng đại opportunity | Completeness, watermark, backfill |
| **User mới hai ngày bị gọi thất bại 7D** | Right censoring | Chỉ dùng matured cohorts hoặc survival |
| **S1 server response được gọi là UI viewed** | Sai semantics | Client render/visibility contract |
| **CREATED/PENDING được gọi CONFIRMED** | Thành công giả | Domain state source chuẩn |
| **Bỏ qua channel khác** | Thiếu booking thật | Báo strict-path và alternative-path riêng |
| **Xem App/Web count mà quên quy mô** | Ưu tiên sai | Cùng xem rates và headcounts |
| **Cho rằng downstream nhóm được cứu giống baseline** | Model bias | Sensitivity và đo bằng experiment |
| **Đổi stage event sau release** | Funnel biến động do instrumentation | Schema QA và metric version |
| **Lấy uplift stage làm causal ITT** | Post-treatment selection | ITT theo randomization unit từ t0 |
| **Nhân một cohort với 30 ngày** | Ngoại suy sai | Xác minh cadence, overlap và capacity |
| **Contribution gross gọi ROI/net profit** | Sai kinh tế | Trừ chi phí và ghi margin assumptions |
| **Chọn cửa sổ khiến uplift đẹp** | Selection bias | Pre-specify và snapshot reproducibility |
| **Không báo uncertainty** | Cam kết vượt chứng cứ | Dải kịch bản và CI hợp lệ nếu có |

## 33. Quy trình làm việc từ raw data tới lựa chọn can thiệp

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh và outcome S4"] --> B["Chốt cohort, t0, 7 ngày và unit"]
    B --> C["Làm sạch event, identity, journey, timestamps"]
    C --> D["QA maturity, completeness, source và sequence"]
    D --> E["Tạo user-level strict funnel S0-S4"]
    E --> F["Tính step rates, dropoffs và cumulative conversion"]
    F --> G["Ước lượng downstream yield cho từng điểm rơi"]
    G --> H["Phân nhóm addressable và giả định uplift"]
    H --> I["Tính kịch bản incremental confirmed & contribution"]
    I --> J["Độ nhạy, segments, interaction và cost/risk"]
    J --> K{"Có đủ bằng chứng quyết định?"}
    K -->|"Chưa"| L["Audit lý do, nghiên cứu user, A/B test"]
    L --> J
    K -->|"Có"| M["Readout: số, giả định, hạn chế, owner và hành động"]
~~~

Trước khi đến bước cuối, analyst nên lưu **snapshot date, metric definition version, event sources, data quality results, query/code và bảng giả định**. Nếu dữ liệu bị backfill hoặc sự kiện đổi ý nghĩa, phải có thể tính lại và giải thích sự khác nhau giữa các bản báo cáo.

## 34. Bài tập thực hành độc lập: funnel 5.000 người

Đây là một tình huống **riêng**, không cộng với cohort 10.000 người của ví dụ chính. Giả định funnel strict-sequential theo canonical user, tất cả source COMPLETE và tất cả user đủ bảy ngày theo dõi. Outcome là người có ≥1 booking confirmed hợp lệ trong cửa sổ.

| Bước | Sự kiện | User hoàn tất bước |
| --- | --- | ---: |
| **T0** | Bắt đầu tìm kiếm | **5.000** |
| **T1** | Kết quả đã render | **4.000** |
| **T2** | Xem listing | **3.000** |
| **T3** | Bắt đầu booking | **1.200** |
| **T4** | Booking confirmed | **600** |

Định nghĩa \(q_i\) là tỷ lệ downstream sau chuyển tiếp i theo baseline; contribution margin giả định **120.000 VNĐ trên mỗi confirmed user tăng thêm**, chưa trừ chi phí triển khai.

### Yêu cầu

1. Tính **step conversion**, **drop-off user count**, **drop-off rate** cho bốn chuyển tiếp và **end-to-end conversion**.
2. Xác định chuyển tiếp nào có **drop-off nhiều nhất theo người** và chuyển tiếp nào có **drop-off rate lớn nhất**. Hai câu hỏi có luôn cùng đáp án không?
3. Tính **downstream probability** từ sau từng chuyển tiếp đến T4.
4. Tính **trần confirmed thêm** nếu chuyển đổi **riêng từng bước** thành 100% và downstream cố định.
5. Kịch bản một: cải thiện T2→T3 từ **40% lên 45%**. Tính số người qua T3 thêm, confirmed thêm và uplift end-to-end theo điểm phần trăm.
6. Kịch bản hai: chỉ cải thiện T1→T2 từ **75% lên 77%**. Tính confirmed thêm.
7. Giả sử **cả hai kịch bản 5 và 6 đồng thời**, các tỷ lệ khác giữ nguyên. Tính confirmed cuối và chênh so baseline. So với tổng hai tác động đơn bước.
8. Với kịch bản T2→T3 +5 đpt, quy đổi confirmed thêm sang **contribution VNĐ**. Vì sao chưa phải lợi nhuận ròng?
9. Giả sử T3→T4 cải thiện từ **50% lên 55%**. Tính confirmed thêm nếu **chỉ bước đó đổi**.
10. Viết kết luận ba câu phân biệt **drop-off quan sát**, **cơ hội mô hình** và **bằng chứng cần thu trước quyết định**.

Hãy giải trước khi xem đáp án. Không cộng thêm dữ liệu nào từ ví dụ 10.000 người; mọi uplift là **giả định mô hình**, không phải hiệu ứng đã chứng minh.

## 35. Tự đối chiếu bài tập

### 1. Tỷ lệ, người rơi và end-to-end

| Chuyển tiếp | Entrants | Passed | Conversion | Drop-off users | Drop-off rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| T0→T1 | **5.000** | **4.000** | **80%** | **1.000** | **20%** |
| T1→T2 | **4.000** | **3.000** | **75%** | **1.000** | **25%** |
| T2→T3 | **3.000** | **1.200** | **40%** | **1.800** | **60%** |
| T3→T4 | **1.200** | **600** | **50%** | **600** | **50%** |

Tổng drop-off \(1.000+1.000+1.800+600=\boxed{4.400}\), bằng \(5.000-600\). End-to-end:

\[
\frac{600}{5.000}
=0{,}80\times0{,}75\times0{,}40\times0{,}50
=\boxed{12\%}.
\]

### 2. Điểm rơi lớn nhất

Ở bộ dữ liệu này, T2→T3 vừa có **1.800 người rơi** vừa có **60% drop-off**, đều lớn nhất. **Không phải lúc nào hai tiêu chí trùng nhau**: một bước có lượng entrants lớn có thể rơi nhiều người dù drop-off rate thấp hơn bước nhỏ.

### 3–4. Downstream và trần single-step

| Chuyển tiếp | Downstream \(q_i\) | Drop-off | Trần tăng confirmed theo mô hình |
| --- | ---: | ---: | ---: |
| T0→T1 | \(0{,}75\times0{,}40\times0{,}50=\boxed{15\%}\) | 1.000 | **150** |
| T1→T2 | \(0{,}40\times0{,}50=\boxed{20\%}\) | 1.000 | **200** |
| T2→T3 | \(\boxed{50\%}\) | 1.800 | **900** |
| T3→T4 | \(\boxed{100\%}\) | 600 | **600** |

Đây là **trần có điều kiện nếu cứu hết drop-off ở một bước**, không phải forecast khả thi hay trần nhân quả tuyệt đối.

### 5. Tăng chuyển đổi T2→T3 thêm 5 đpt

\[
\mathrm{Rescued}_{T3}=3.000\times0{,}05=\boxed{150}.
\]

\[
\Delta C=150\times0{,}50=\boxed{75}.
\]

Confirmed cuối kỳ vọng \(600+75=\boxed{675}\), end-to-end \(675/5.000=13{,}5\%\), tăng:

\[
\boxed{+1{,}5\ \text{điểm phần trăm}}
\]

so baseline 12%.

### 6. Tăng chuyển đổi T1→T2 thêm 2 đpt

\[
\Delta C
=4.000\times0{,}02\times0{,}40\times0{,}50
=\boxed{16}.
\]

Đây là **một kịch bản khác tính riêng từ baseline**, không phải cộng ngay với kịch bản 5.

### 7. Hai bước đồng thời

\[
C_{\mathrm{new}}
=5.000\times0{,}80\times0{,}77\times0{,}45\times0{,}50
=\boxed{693}.
\]

Chênh confirmed kỳ vọng \(\boxed{693-600=93}\).

Tổng riêng lẻ \(75+16=91\), thấp hơn kết hợp **2 người kỳ vọng** do tương tác số học:

\[
5.000\times0{,}80\times0{,}02\times0{,}05\times0{,}50
=\boxed{2}.
\]

Đây là forecast dưới mô hình nhân xác suất, không tự là synergy đã kiểm chứng.

### 8. Contribution sơ bộ

\[
75\times120.000
=\boxed{9.000.000\ \text{VNĐ}}.
\]

Số này chưa trừ chi phí thiết kế, vận hành, khuyến mãi, rủi ro hủy/hoàn tiền và chi phí cơ hội; cũng chưa ngoại suy được sang tháng nếu chưa biết cadence cohort.

### 9. Chỉ tăng T3→T4 thêm 5 đpt

\[
\Delta C=1.200\times0{,}05
=\boxed{60}.
\]

Confirmed cuối kỳ vọng **660** nếu các yếu tố khác giữ nguyên.

### 10. Kết luận mẫu

> “Trong 5.000 người bắt đầu hành trình giả định, có 1.800 người tới T2 nhưng chưa bắt đầu booking tại T3 trong thời gian quan sát. Nếu tăng tỷ lệ vượt bước này từ 40% lên 45% và downstream conversion giữ ở 50%, kỳ vọng tạo thêm **75 confirmed users**, tương ứng khoảng **9 triệu VNĐ contribution trước chi phí**. Đây là **kịch bản sizing**, cần xác minh chất lượng sự kiện, khả năng can thiệp và hiệu quả A/B trên confirmed outcome trước khi quyết định triển khai.”

## 36. Checklist trước khi sử dụng opportunity sizing để quyết định

- [ ] Đã xác định outcome kinh doanh cuối và **đơn vị người dùng/booking**.
- [ ] Cohort gốc, eligibility, t0, thời gian theo dõi và timezone rõ.
- [ ] Source event và trạng thái booking có business owner, contract và completeness.
- [ ] Funnel xây theo trình tự thời gian và đúng journey_id/canonical user.
- [ ] Người ở bước sau là tập con của những người qua bước trước trong strict path.
- [ ] Event replay, multi-session, identity merge và JOIN fanout được xử lý.
- [ ] Không trộn missing/censored users thành dropped users.
- [ ] Có báo alternative journeys hoặc các đường thành công ngoài strict path.
- [ ] Đã tính step conversion với **mẫu số của chính bước**, không phải luôn n0.
- [ ] Đã tính cumulative conversion và end-to-end conversion.
- [ ] Có cả **drop-off rate** và **drop-off headcount**.
- [ ] Mỗi điểm rơi có downstream yield đúng các bước còn lại.
- [ ] Đã phân biệt model ceiling 100% rescue với kịch bản có thể đạt được.
- [ ] Uplift mô tả chính xác là **absolute pp**, relative % hay rescue share.
- [ ] Có đánh giá nhóm **addressable**, không coi toàn bộ drop-off là có thể cứu.
- [ ] Số confirmed thêm tính theo mô hình hoặc hiệu ứng có nguồn, không bịa từ drop-off.
- [ ] Có kiểm tra giả định người được cứu có downstream rate giống baseline.
- [ ] Các phương án simultaneous được tính lại cùng nhau, không cộng máy móc.
- [ ] Các phân khúc không chồng lấn, số cộng khớp tổng và có xét composition.
- [ ] Có sensitivity về step uplift, downstream, source missing và quần thể.
- [ ] Đã tách scenario range khỏi confidence/posterior interval.
- [ ] Quy đổi VNĐ dùng đúng **unit margin**, không gọi gross contribution là net ROI.
- [ ] Không ngoại suy một cohort sang tháng mà thiếu cadence, saturation và capacity.
- [ ] Primary A/B outcome là final business result, stage metric là diagnostic.
- [ ] Có guardrails cho cancel, refund, lỗi, fraud và chất lượng trải nghiệm.
- [ ] Report nêu rõ điều quan sát, giả định, độ tin cậy, bước kiểm định và người chịu trách nhiệm.
- [ ] Lưu SQL/Python/R, dữ liệu snapshot, metric version, source lineage để tái lập.

**Ghi nhớ:** Một điểm rơi lớn chỉ cho biết **nơi nhiều người chưa đi tiếp**, không cho biết bao nhiêu kết quả kinh doanh có thể khôi phục. Cần tính **người thực sự có thể tác động × xác suất cứu qua bước × xác suất hoàn tất downstream**, rồi xem chi phí, rủi ro và độ bất định. Hãy dùng opportunity sizing để **ưu tiên điều tra và thiết kế thí nghiệm**, không dùng nó thay bằng chứng nhân quả trước khi đưa ra quyết định sản phẩm.
