# So sánh nhóm bằng biểu đồ cột và theo dõi xu hướng bằng biểu đồ đường

Trong **Data Analytics**, cùng một bảng số liệu có thể dẫn đến hai câu hỏi hoàn toàn khác nhau: **“Kênh nào đang có tỷ lệ chuyển đổi cao hơn?”** và **“Tỷ lệ chuyển đổi thay đổi ra sao theo thời gian?”** Câu hỏi đầu cần so sánh **các nhóm rời rạc**, thường phù hợp với **biểu đồ cột (*bar chart*)**. Câu hỏi sau cần giữ **thứ tự thời gian**, thường phù hợp với **biểu đồ đường (*line chart*)**. Chọn sai biểu đồ, sai mẫu số hoặc sai trục có thể khiến người đọc hiểu nhầm mức chênh lệch, bỏ qua xu hướng thật hoặc suy diễn nguyên nhân không có bằng chứng.

Ví dụ giả định: một nền tảng ghi nhận **số phiên đủ điều kiện** và **số phiên có chuyển đổi** theo ba kênh **Web, Ứng dụng và Đối tác** trong sáu tuần. Cộng tất cả kỳ, **Web có nhiều phiên chuyển đổi nhất (680)**, nhưng **Ứng dụng có tỷ lệ chuyển đổi cao nhất (12,25%)**. Trên toàn nền tảng, tỷ lệ chuyển đổi từng tuần tăng từ khoảng **10,35% lên 13,61%**, dù có một tuần giảm giữa chừng. Một **biểu đồ cột theo tỷ lệ** và một **biểu đồ đường theo tuần** sẽ trả lời hai câu hỏi đó rõ hơn một biểu đồ chứa nhiều đại lượng không cùng ý nghĩa.

Bài thuộc chương **Trực quan hóa dữ liệu**, phục vụ năng lực **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành phân tích dữ liệu bằng Python hoặc R, kiểm tra giả thuyết, đánh giá kết quả và đưa ra khuyến nghị có căn cứ. Nội dung hướng dẫn xác định chỉ số, chọn biểu đồ, thiết kế trục/nhãn, tính số liệu từ bảng nguồn, trực quan hóa bằng **pandas và Matplotlib**, phát hiện bẫy của việc gộp nhóm hay chuỗi thời gian, và kể một câu chuyện dữ liệu **đúng với mức độ bằng chứng**.

> **Dữ liệu trong bài là giả định cho mục đích học tập, không phải dữ liệu nội bộ của doanh nghiệp.** Những ví dụ riêng về cơ cấu kênh, khoảng tin cậy và tỷ lệ thiếu dữ liệu đều được chỉ rõ; không cộng số liệu của các ví dụ riêng vào bảng chính. Bài có các đoạn mã Python tự chứa để người học thực hành, nhưng không giả định rằng biểu đồ đã được chạy, kiểm định hoặc đưa vào hệ thống báo cáo thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt câu hỏi **so sánh giữa nhóm** với câu hỏi **biến động theo thời gian** để chọn biểu đồ cột hoặc đường.
2. Xác định đúng **đơn vị quan sát, tử số, mẫu số, kỳ thời gian, đối tượng đủ điều kiện** trước khi dựng biểu đồ.
3. Tính tỷ lệ tổng hợp bằng **tổng tử số / tổng mẫu số**, tránh lấy trung bình tỷ lệ không trọng số khi các nhóm có quy mô khác nhau.
4. Thiết kế biểu đồ cột với **trục hợp lý, nhóm rời rạc, thứ tự, nhãn đơn vị và tiêu đề nêu đúng thông điệp**.
5. Thiết kế biểu đồ đường với **trục thời gian thật, khoảng cách thời gian đúng, điểm dữ liệu, quy tắc xử lý kỳ thiếu** và so sánh cùng định nghĩa KPI.
6. Biết khi nào dùng **cột nhóm, cột chồng, cột chồng 100%, nhiều biểu đồ nhỏ**; tránh những dạng khiến người đọc so sánh khó.
7. Đọc mức chênh **điểm phần trăm**, thay đổi **phần trăm tương đối**, xu hướng và biến động ngắn hạn mà không nhầm thành nguyên nhân.
8. Bổ sung **mẫu số, khoảng bất định, ghi chú dữ liệu thiếu và kiểm tra chất lượng** vào trực quan hóa khi cần.
9. Tạo hai biểu đồ tái lập bằng **Python/pandas/Matplotlib**, biết kiểm tra đầu vào và quy tắc tổng hợp.
10. Viết được một nhận xét kinh doanh gồm **phát hiện, giới hạn và hành động kiểm chứng tiếp theo**.

## 2. Chọn biểu đồ từ câu hỏi, không từ dạng file

Trước khi mở thư viện vẽ, hãy viết câu hỏi thành một câu có **đối tượng, chỉ số, kỳ đo và mục tiêu so sánh**.

| Câu hỏi | Trục phân loại hoặc thời gian | Biểu đồ thường phù hợp | Lý do |
| --- | --- | --- | --- |
| Kênh nào có tỷ lệ chuyển đổi cao nhất trong sáu tuần? | **Tên kênh**: Web, Ứng dụng, Đối tác | **Cột ngang hoặc cột đứng** | Cần so mức độ của các **nhóm rời rạc**. |
| Tổng số phiên chuyển đổi của từng kênh là bao nhiêu? | **Tên kênh** | **Cột** | Cùng là đếm, so độ dài từ mốc 0 dễ hiểu. |
| Tỷ lệ chuyển đổi toàn nền tảng biến động theo từng tuần ra sao? | **Ngày bắt đầu tuần** | **Đường** | Thứ tự và khoảng cách thời gian có ý nghĩa. |
| Từng kênh biến động qua sáu tuần như thế nào? | **Ngày bắt đầu tuần × kênh** | **Nhiều đường hoặc small multiples** | Cần theo dõi các chuỗi cùng thang đo. |
| Mỗi kênh đóng góp bao nhiêu vào tổng số phiên chuyển đổi? | **Kênh × tổng chuyển đổi** | **Cột thường; cột chồng khi cần thành phần** | So khối lượng và cơ cấu đóng góp. |
| Cơ cấu số phiên của các kênh biến đổi theo thời gian? | **Tuần × kênh** | **Cột chồng 100% hoặc area chart có lý do** | Câu hỏi về **tỷ trọng**, không phải tỷ lệ chuyển đổi. |

**Quy tắc ngắn:** nếu câu hỏi có dạng **“nhóm nào?”**, hãy cân nhắc cột; nếu có dạng **“qua thời gian?”**, hãy cân nhắc đường. Nhưng vẫn kiểm tra **biến đích và đơn vị**: trục thời gian không tự biến mọi chỉ số thành chuỗi đáng nối, còn tên nhóm không bắt buộc phải dùng cột nếu có quá nhiều nhóm hoặc cần thể hiện khoảng bất định.

### 2.1. Biểu đồ không thay thế định nghĩa KPI

Một biểu đồ được vẽ đẹp không thể sửa KPI bị định nghĩa sai. Với tỷ lệ chuyển đổi:

\[
\mathrm{CVR}
=\frac{\text{số phiên chuyển đổi}}{\text{số phiên đủ điều kiện}}.
\]

Mẫu số phải cùng phạm vi với tử số: cùng điều kiện đủ, cùng kênh, cùng cửa sổ và cùng quy tắc chuyển đổi. Nếu tử số đếm **đơn hàng** nhưng một phiên có thể đặt nhiều đơn, công thức trên không còn là **tỷ lệ phiên chuyển đổi**; lúc đó có thể cần **đơn hàng/phiên** hoặc đếm phiên có ít nhất một đơn.

## 3. Bộ dữ liệu xuyên suốt: ba kênh trong sáu tuần

Giả định mỗi dòng dữ liệu có grain **một tuần × một kênh**. Một phiên (*session*) được gắn với **đúng một kênh** theo quy tắc nguồn truy cập đã định, và được xem là chuyển đổi nếu có **ít nhất một đơn thành công trong chính phiên đó**. Mỗi phiên có tối đa một nhãn chuyển đổi 0/1; một người có thể tạo nhiều phiên ở nhiều tuần, nên KPI là **chuyển đổi theo phiên**, không phải theo người dùng.

Sáu tuần bắt đầu vào các ngày thứ Hai từ **05/10/2026** đến **09/11/2026**. Để ví dụ dễ đối chiếu, mỗi tuần có **1.000 phiên Web, 800 phiên Ứng dụng và 500 phiên Đối tác**. Trong dữ liệu thật, mẫu số thường **thay đổi theo tuần**; không nên giả định cố định nếu hệ thống không cho thấy điều đó.

| Tuần bắt đầu | Phiên Web | Web chuyển đổi | Phiên Ứng dụng | Ứng dụng chuyển đổi | Phiên Đối tác | Đối tác chuyển đổi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **05/10/2026** | 1.000 | 100 | 800 | 88 | 500 | 50 |
| **12/10/2026** | 1.000 | 110 | 800 | 92 | 500 | 60 |
| **19/10/2026** | 1.000 | 105 | 800 | 96 | 500 | 45 |
| **26/10/2026** | 1.000 | 120 | 800 | 100 | 500 | 55 |
| **02/11/2026** | 1.000 | 115 | 800 | 104 | 500 | 65 |
| **09/11/2026** | 1.000 | 130 | 800 | 108 | 500 | 75 |
| **Tổng** | **6.000** | **680** | **4.800** | **588** | **3.000** | **350** |

Tổng toàn bảng:

\[
\text{Phiên đủ điều kiện}=6000+4800+3000=\boxed{13.800},
\]

\[
\text{Phiên chuyển đổi}=680+588+350=\boxed{1.618}.
\]

Tỷ lệ chuyển đổi chung:

\[
\widehat{\mathrm{CVR}}_{\mathrm{all}}
=\frac{1618}{13800}
\approx\boxed{11{,}72\%}.
\]

**Đây là sáu tuần quan sát mô tả**, không có thông tin về phân bổ ngẫu nhiên hay thay đổi sản phẩm. Không được suy ra rằng một kênh hoặc một thay đổi giao diện **gây ra** tỷ lệ cao hơn từ bảng này.

## 4. Phải gộp tỷ lệ đúng trước khi vẽ

Với một nhóm \(g\) qua nhiều kỳ \(t\), đặt \(x_{gt}\) là số phiên chuyển đổi và \(n_{gt}>0\) là số phiên đủ điều kiện. Tỷ lệ tổng hợp của nhóm:

\[
\boxed{
\widehat p_g
=\frac{\sum_t x_{gt}}{\sum_t n_{gt}}.
}
\]

Có thể viết tương đương là **trung bình có trọng số** các tỷ lệ từng kỳ:

\[
\widehat p_g
=\sum_t
\underbrace{\frac{n_{gt}}{\sum_s n_{gs}}}_{w_{gt}}
\frac{x_{gt}}{n_{gt}},
\qquad \sum_t w_{gt}=1.
\]

**Không mặc định** tính tỷ lệ tổng hợp bằng:

\[
\frac1T\sum_t\frac{x_{gt}}{n_{gt}},
\]

vì công thức này cho **mỗi kỳ cùng trọng số**, bất kể kỳ có 50 hay 5.000 phiên. Hai cách chỉ trùng nhau trong những trường hợp đặc biệt, ví dụ **mẫu số bằng nhau** như bảng minh họa.

### 4.1. Một ví dụ riêng cho thấy trung bình tỷ lệ dễ sai

Giả sử kênh X trong hai tuần có:

| Tuần | Phiên đủ điều kiện | Phiên chuyển đổi | Tỷ lệ tuần |
| --- | ---: | ---: | ---: |
| A | 100 | 20 | 20% |
| B | 900 | 90 | 10% |

Trung bình tỷ lệ không trọng số:

\[
(20\%+10\%)/2=\boxed{15\%}.
\]

Tỷ lệ đúng **trên toàn bộ 1.000 phiên**:

\[
(20+90)/(100+900)
=110/1000
=\boxed{11\%}.
\]

**11%** trả lời “một phiên bất kỳ trong hai tuần có xác suất chuyển đổi ước lượng bao nhiêu?”, còn **15%** trả lời “tỷ lệ của **một tuần được chọn đều** trung bình là bao nhiêu?”. Cả hai là đại lượng có định nghĩa, nhưng **không được tráo đổi** khi báo tỷ lệ theo phiên.

### 4.2. So nhóm bằng count hay rate?

Từ bảng chính, **Web có 680 phiên chuyển đổi**, Ứng dụng có 588 và Đối tác có 350. Nếu vẽ **số phiên chuyển đổi**, cột Web cao nhất. Nhưng Web còn có **6.000 phiên** trong khi Đối tác chỉ 3.000. Đối với câu hỏi về **hiệu quả chuyển đổi trên một phiên**, phải vẽ **tỷ lệ**, không phải count.

Đối với câu hỏi **tổng khối lượng đơn thành công cần xử lý**, count có thể là chính chỉ số phù hợp. Vì vậy mỗi biểu đồ cần ghi rõ: đang so **quy mô** hay **hiệu suất chuẩn hóa**.

## 5. Biểu đồ cột: so sánh tỷ lệ chuyển đổi giữa ba kênh

Tỷ lệ chuyển đổi của từng kênh trong sáu tuần:

\[
\widehat p_{\mathrm{Web}}
=680/6000
\approx\boxed{11{,}33\%},
\]

\[
\widehat p_{\mathrm{Ứng\ dụng}}
=588/4800
=\boxed{12{,}25\%},
\]

\[
\widehat p_{\mathrm{Đối\ tác}}
=350/3000
\approx\boxed{11{,}67\%}.
\]

Bảng dùng để dựng **biểu đồ cột ngang**:

| Kênh | Phiên chuyển đổi | Phiên đủ điều kiện | CVR sáu tuần | Thứ hạng theo CVR |
| --- | ---: | ---: | ---: | ---: |
| **Ứng dụng** | 588 | 4.800 | **12,25%** | **1** |
| **Đối tác** | 350 | 3.000 | **11,67%** | **2** |
| **Web** | 680 | 6.000 | **11,33%** | **3** |

**Thông điệp đúng của biểu đồ:** “Ứng dụng có tỷ lệ chuyển đổi ghi nhận cao nhất trong sáu tuần, **12,25%**, trong khi Web thấp nhất, **11,33%**.” Chênh lệch **Ứng dụng − Web** là:

\[
12{,}25\%-11{,}333\ldots\%
=\boxed{+0{,}92\text{ điểm phần trăm (làm tròn)}}.
\]

Thay đổi tương đối so với Web:

\[
\frac{12{,}25\%}{11{,}333\ldots\%}-1
\approx\boxed{+8{,}09\%}.
\]

**+0,92 điểm phần trăm** và **+8,09% tương đối** là hai cách đo cùng khác biệt, không được viết “Ứng dụng cao hơn Web 0,92%” mà không xác định đơn vị.

### 5.1. Những quyết định thiết kế nên thực hiện

1. **Chọn một KPI cho một trục:** ở đây trục ngang là **CVR (%)**, không đồng thời là số phiên.
2. **Đặt mốc 0 cho trục giá trị của cột:** chiều dài cột mã hóa giá trị từ 0; cắt trục ở 10% có thể phóng đại chênh lệch nhỏ.
3. **Sắp xếp có mục đích:** nếu câu hỏi là **xếp hạng**, đặt kênh theo CVR tăng/giảm; nếu so với tháng trước, giữ thứ tự nhất quán giữa nhiều biểu đồ.
4. **Gắn nhãn trực tiếp:** ví dụ “Ứng dụng — 12,25% (588/4.800)”.
5. **Ghi kỳ và định nghĩa KPI:** “Tỷ lệ phiên có ít nhất một đơn thành công, giai đoạn 05/10–15/11/2026 theo tuần bắt đầu”.
6. **Dùng màu tiết chế:** không bắt người xem nhớ rằng một màu có ý nghĩa gì nếu có thể ghi trực tiếp tên kênh.
7. **Không dùng cột 3D hoặc hiệu ứng thể tích:** chúng khiến người xem khó ước lượng chiều dài và so mốc 0.

### 5.2. Cột ngang hay cột đứng?

**Cột ngang (*barh*)** thường tốt khi tên nhóm dài, có nhiều nhóm hoặc cần đọc thứ hạng. **Cột đứng** phù hợp khi ít nhóm, nhãn ngắn và thứ tự tự nhiên. Không có quy tắc “mọi so sánh nhóm đều phải là cột đứng”; mục tiêu là giúp người đọc **so độ dài chính xác**.

Với ba kênh ở đây, cả hai đều có thể dùng, nhưng cột ngang thuận tiện để hiện trực tiếp **tên kênh, tỷ lệ và mẫu số**.

## 6. Trục, thứ tự và nhãn có thể làm biểu đồ cột gây hiểu nhầm

### 6.1. Trục cột nên bắt đầu tại 0

Nếu cột Web dài từ 10% đến 11,33% và Ứng dụng từ 10% đến 12,25%, phần cột nhìn thấy của Ứng dụng có thể gần **gấp 1,7 lần** phần của Web, dù **tỷ lệ thực** chỉ là 12,25% so với 11,33% — khác nhau khoảng 0,92 điểm phần trăm.

Trục bắt đầu tại **0%** giúp giữ đúng mã hóa độ dài cột. Nếu người dùng cần soi khác biệt rất nhỏ, cân nhắc **dot plot với trục ghi rõ hoặc bảng chênh lệch** thay vì cắt đáy cột mà không giải thích.

**Không cắt trục ngầm** để tạo ấn tượng rằng chênh lệch 0,92 điểm phần trăm là một bước nhảy rất lớn.

### 6.2. Ghi tỷ lệ phần trăm đúng thang

Trong pandas, tỷ lệ có thể lưu là **0.1225**. Trên biểu đồ, nếu format trục dạng phần trăm, giá trị hiển thị là **12,25%**. Lỗi thường gặp:

- Dữ liệu lưu **12.25** nhưng tiếp tục áp dụng định dạng kỳ vọng thang **0–1**, khiến hiển thị **1.225%**.
- Một biểu đồ dùng CVR 0–1, biểu đồ khác dùng CVR 0–100 nhưng chú giải không nói rõ.
- Nhãn “Tăng 2,5%” khi thực chất là **+2,5 điểm phần trăm**.

**Quy tắc:** chỉ lưu một chuẩn tỷ lệ trong xử lý (khuyến nghị **0–1**), chuyển sang phần trăm **ở tầng hiển thị**, và đặt tên cột như `cvr`, `cvr_pct`, `uplift_pp` để không trộn đơn vị.

### 6.3. Nhóm nhỏ cần có mẫu số

Tỷ lệ **50% từ 2 phiên** không có cùng độ chính xác với **50% từ 20.000 phiên**. Mẫu số giúp người xem không tin quá mức vào một cột cao do **mẫu rất nhỏ**.

Có thể hiển thị `n` ngay dưới tên kênh hoặc sau nhãn giá trị, hoặc tạo bảng phụ. Không nên đặt hàng chục chữ số sau dấu phẩy vì nó gợi độ chính xác giả.

## 7. Khoảng bất định khi so sánh các nhóm

Biểu đồ cột thể hiện **ước lượng điểm**. Nếu mục tiêu là **so sánh hiệu quả có ý nghĩa thống kê**, cần thêm **khoảng tin cậy, cỡ mẫu và thiết kế đo lường** phù hợp. Với giả định mỗi phiên độc lập Bernoulli, CI Wald xấp xỉ cho tỷ lệ \(p\) có dạng:

\[
\hat p\pm1{,}96
\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Đối với Ứng dụng:

\[
\hat p_{\mathrm{App}}=588/4800=0{,}1225,
\]

\[
SE\approx\sqrt{\frac{0{,}1225(0{,}8775)}{4800}}
\approx0{,}00473.
\]

Do đó:

\[
\boxed{
CI_{\mathrm{Wald},95\%}(p_{\mathrm{App}})
\approx[11{,}32\%;13{,}18\%].
}
\]

**Chú ý:** một người có thể tạo nhiều phiên, nên các phiên trong cùng người có thể **tương quan**. Khoảng Wald tính trên phiên độc lập ở trên chỉ là **xấp xỉ minh họa**, không phải CI đáng tin mặc định cho dữ liệu có người dùng lặp, cụm theo khách hoặc mùa vụ. Muốn suy luận cần xem **đơn vị lấy mẫu/đơn vị randomize**, kiểm tra định nghĩa biến và cân nhắc **cluster bootstrap, cluster-robust SE** hoặc mô hình thích hợp.

### 7.1. Cột cao nhất chưa chắc khác biệt đáng tin

Nếu tạm giả định **phiên độc lập giữa hai kênh**, chênh tỷ lệ Ứng dụng − Web là khoảng **+0,92 điểm phần trăm**. CI Wald xấp xỉ 95% cho **chính chênh lệch** là:

\[
\hat p_{\mathrm{App}}-\hat p_{\mathrm{Web}}
\pm1{,}96
\sqrt{
\frac{\hat p_{\mathrm{App}}(1-\hat p_{\mathrm{App}})}{4800}
+
\frac{\hat p_{\mathrm{Web}}(1-\hat p_{\mathrm{Web}})}{6000}
}.
\]

Thay số và làm tròn:

\[
\boxed{
CI_{95\%}(\mathrm{App}-\mathrm{Web})
\approx[-0{,}31;+2{,}14]\text{ điểm phần trăm}.
}
\]

Khoảng **chứa 0** theo giả định minh họa này, nên việc cột Ứng dụng cao hơn Web **không tự đủ để kết luận sự khác biệt đã được xác nhận ở mức 5% hai phía**. Hơn nữa đây còn là **so sánh kênh quan sát**, không phải A/B randomize; cơ cấu khách giữa kênh có thể khác, nên dù CI hẹp hơn cũng không chứng minh kênh **gây ra** chênh lệch.

Nếu có nhiều kênh/so sánh, cần lưu ý **đa kiểm định**; không chọn cặp có chênh đẹp nhất sau khi xem hàng chục cặp mà vẫn nói đã kiểm định xác nhận từ trước.

## 8. Biểu đồ đường: theo dõi tỷ lệ chuyển đổi qua sáu tuần

Với câu hỏi **“Tỷ lệ chuyển đổi toàn nền tảng thay đổi như thế nào qua các tuần?”**, trước hết gộp **cả ba kênh trong từng tuần**:

\[
\mathrm{CVR}_t
=\frac{\sum_g x_{gt}}{\sum_g n_{gt}}.
\]

Trong dữ liệu chính, mỗi tuần có:

\[
\sum_g n_{gt}=1000+800+500=\boxed{2300\text{ phiên}}.
\]

Bảng để dựng biểu đồ đường:

| Tuần bắt đầu | Phiên đủ điều kiện | Phiên chuyển đổi | CVR toàn nền tảng |
| --- | ---: | ---: | ---: |
| **05/10** | 2.300 | 238 | **10,35%** |
| **12/10** | 2.300 | 262 | **11,39%** |
| **19/10** | 2.300 | 246 | **10,70%** |
| **26/10** | 2.300 | 275 | **11,96%** |
| **02/11** | 2.300 | 284 | **12,35%** |
| **09/11** | 2.300 | 313 | **13,61%** |
| **Tổng sáu tuần** | **13.800** | **1.618** | **11,72%** |

Trục ngang là **thời gian** (ngày bắt đầu tuần), trục dọc là **CVR (%)**. Nối các điểm theo thứ tự thời gian để thể hiện sự thay đổi từ tuần trước sang tuần sau.

### 8.1. Đọc xu hướng, không chỉ điểm cuối

Tuần đầu:

\[
\widehat p_{\mathrm{first}}=238/2300
\approx\boxed{10{,}35\%}.
\]

Tuần cuối:

\[
\widehat p_{\mathrm{last}}=313/2300
\approx\boxed{13{,}61\%}.
\]

Chênh tuyệt đối:

\[
\frac{313-238}{2300}
=\frac{75}{2300}
\approx\boxed{+3{,}26\text{ điểm phần trăm}}.
\]

Thay đổi tương đối so với tuần đầu:

\[
\frac{313/2300}{238/2300}-1
=\frac{313}{238}-1
\approx\boxed{+31{,}51\%}.
\]

**Điểm đáng chú ý:** tuần 19/10 có CVR **10,70%**, thấp hơn tuần 12/10 là **11,39%**. Vì vậy không nói “CVR tăng liên tục qua từng tuần”. Nói chính xác hơn: **“tỷ lệ tuần cuối cao hơn tuần đầu, với một vài biến động ngắn hạn ở giữa”**.

### 8.2. Đường nối các điểm đang ngụ ý gì?

Với dữ liệu **theo tuần**, đường nối giúp mắt đọc hướng biến động theo thứ tự kỳ. Nó **không có nghĩa** doanh nghiệp đã đo chính xác CVR tại mọi phút hoặc mọi ngày giữa hai điểm. Nếu dữ liệu chỉ là tổng theo tuần, các giá trị nằm giữa điểm tuần chỉ có vai trò **hình học của đường nối**, không phải kết quả quan sát thực.

Gắn **marker** ở các tuần giúp người đọc phân biệt những điểm dữ liệu đã đo với đoạn nối.

## 9. Thiết kế trục thời gian đúng: sắp xếp, khoảng cách và kỳ thiếu

Khác với danh mục kênh, trục thời gian có **thứ tự và khoảng cách**. Một tuần bị thiếu giữa hai tuần khác không nên tự động coi như “hai tuần liên tiếp” chỉ vì đó là hai dòng kề nhau trong DataFrame.

### 9.1. Dùng ngày thật, không dùng chuỗi ngày chưa sắp xếp

Với ngày bắt đầu tuần như `2026-10-05`, nên chuyển sang **kiểu datetime** và sắp xếp tăng dần. Không dựa vào thứ tự dòng xuất ra từ SQL/API, hoặc sort chuỗi `05/10`, `02/11`, `12/10` như thể chúng là số ngày được chuẩn hóa.

Trong pandas:

~~~python
import pandas as pd

dates = pd.to_datetime([
    "2026-11-02", "2026-10-05",
    "2026-10-19", "2026-10-12",
], format="%Y-%m-%d")

ordered_dates = dates.sort_values()
assert ordered_dates[0] == pd.Timestamp("2026-10-05")
assert ordered_dates[-1] == pd.Timestamp("2026-11-02")
print(ordered_dates)
~~~

Nếu tuần bắt đầu khác nhau theo khu vực, phải thống nhất **múi giờ**, định nghĩa “tuần bắt đầu thứ Hai” hay Chủ nhật và cách quy đổi event nằm sát biên ngày. Một ngày log thiếu có thể gây giảm CVR giả nếu tử số và mẫu số bị thiếu không đồng đều.

### 9.2. Phân biệt kỳ có 0 với kỳ thiếu dữ liệu

Một kỳ có **0 phiên chuyển đổi trên 500 phiên đủ điều kiện** cho CVR bằng **0%** — đây có thể là dữ liệu hợp lệ. Nhưng một kỳ **không có bản ghi do pipeline lỗi** phải được đánh dấu **missing/unknown**, không được tự ghi tỷ lệ 0%.

| Tình huống | Tử số | Mẫu số | Cách diễn giải |
| --- | ---: | ---: | --- |
| Có dữ liệu, không phiên nào chuyển đổi | 0 | 500 | **CVR = 0%**. |
| Chưa nhận dữ liệu của tuần | `NA` | `NA` | **Không biết CVR**, cần kiểm tra pipeline. |
| Có 0 phiên đủ điều kiện | 0 | 0 | **CVR không xác định**, không phải 0%. |
| Có 4 phiên chuyển đổi nhưng 0 phiên đủ điều kiện | 4 | 0 | **Mâu thuẫn dữ liệu**, phải đối soát event/mẫu số. |

Với **biểu đồ đường**, nếu thiếu một tuần, nên **để trống/gãy đường hoặc thể hiện ký hiệu thiếu rõ ràng**. Việc nối hai điểm hai bên **không có nghĩa** ta biết kết quả ở tuần giữa. Nếu dùng nội suy cho một phân tích cụ thể, phải ghi nhãn **giá trị ước đoán**, không trộn với giá trị đo thực.

### 9.3. Không so kỳ chưa hoàn tất với kỳ đã chốt

Nếu tuần cuối chỉ mới có **3 ngày dữ liệu**, không được đặt cạnh các tuần đủ 7 ngày như thể cùng điều kiện mà không chú thích. Có thể:

- Chỉ vẽ các tuần **đã chốt và đủ dữ liệu**.
- Hoặc hiển thị kỳ đang chạy với **nhãn “chưa hoàn tất”** và quy tắc riêng, không dùng để ra kết luận như một tuần hoàn chỉnh.
- Cân nhắc dữ liệu chậm đến (*late arriving data*) và thay đổi số liệu khi backfill.

Biểu đồ không thể tự phát hiện một kỳ dữ liệu có độ trễ đồng bộ.

## 10. Biểu đồ đường có cần bắt đầu trục tung ở 0?

**Đường** mã hóa **vị trí và biến động** theo thời gian, khác với **chiều dài cột từ mốc 0**. Vì vậy không có một quy tắc tuyệt đối rằng **mọi biểu đồ đường** đều phải bắt đầu tại 0.

- Nếu mục tiêu là thấy **toàn bộ quy mô KPI** hoặc so với ngưỡng cố định, trục **0–mức hợp lý** giúp tránh phóng đại.
- Nếu mục tiêu là quan sát **sự thay đổi nhỏ trên một chỉ số rất ổn định**, có thể thu hẹp trục với điều kiện **ghi rõ cận trục, đơn vị, điểm tham chiếu và tỷ lệ thay đổi**. Tránh giấu trục hoặc thêm hiệu ứng thị giác khiến biến động nhỏ trông như đột biến.
- Khi so nhiều đường ở **nhiều biểu đồ nhỏ**, dùng **cùng thang y** nếu muốn so độ lớn giữa kênh; nếu buộc đổi thang để nhìn đặc tính riêng, phải ghi rõ **không so trực tiếp chiều cao**.

Với CVR 10–14%, một lựa chọn an toàn là hiển thị **trục từ 0 đến 16%**, có nhãn trực tiếp các mốc đầu/cuối. Nếu muốn dùng trục **9–15%** để kiểm tra độ dốc, cần ghi rõ đây là **cửa sổ phóng đại** và không dùng hình ảnh đó như bằng chứng độ lớn tác động vượt trội.

### 10.1. Đường không chứng minh nguyên nhân

Tỷ lệ tăng sau một đợt quảng cáo **không tự chứng minh** quảng cáo là nguyên nhân. Có thể có mùa vụ, thay đổi cơ cấu kênh, chương trình khuyến mãi khác hoặc tracking được sửa. Một line chart chỉ mô tả **dữ liệu đã ghi nhận theo thời gian**. Để khẳng định tác động cần thiết kế nhận diện như **A/B test**, chuỗi thời gian có đối chứng hoặc một phương pháp suy luận nhân quả phù hợp.

## 11. Làm mượt xu hướng: trung bình trượt và giới hạn

Chuỗi tuần có thể có dao động ngắn hạn do traffic, vận hành hoặc ngẫu nhiên. Một cách nhìn xu hướng là tính **tỷ lệ trượt ba tuần (*3-week rolling rate*)**.

Với ba tuần liên tiếp kết thúc tại tuần \(t\), dùng:

\[
\boxed{
\mathrm{RollingCVR}_{t,3}
=\frac{x_{t-2}+x_{t-1}+x_t}
{n_{t-2}+n_{t-1}+n_t}.
}
\]

Đây là tỷ lệ **trên toàn bộ số phiên của cửa sổ ba tuần**, không mặc định là trung bình cộng của ba phần trăm tuần.

Ví dụ ba tuần đầu:

\[
\mathrm{RollingCVR}_{3}
=\frac{238+262+246}{2300+2300+2300}
=\frac{746}{6900}
\approx\boxed{10{,}81\%}.
\]

Ba tuần cuối:

\[
\mathrm{RollingCVR}_{6}
=\frac{275+284+313}{6900}
=\frac{872}{6900}
\approx\boxed{12{,}64\%}.
\]

Chênh lệch hai giai đoạn không trùng nhau:

\[
\frac{872-746}{6900}
\approx\boxed{+1{,}83\text{ điểm phần trăm}}.
\]

Vì mỗi tuần trong ví dụ có đúng 2.300 phiên, tỷ lệ trượt theo **tổng đếm/tổng mẫu số** tình cờ trùng **trung bình số học ba tỷ lệ tuần**. Khi traffic thay đổi, nên dùng công thức có trọng số như trên.

### 11.1. Rolling 3 tuần nói gì và không nói gì?

- Giúp giảm tác động của một tuần bất thường và thấy **định hướng dài hơn**.
- Làm tín hiệu **phản ứng chậm hơn**; một thay đổi đột ngột có thể bị làm mờ.
- Các cửa sổ trượt **chồng lấn**, nên điểm rolling của tuần này **không độc lập** với điểm rolling tuần trước.
- Với ít hơn 3 tuần đầu, cần quy tắc `min_periods`: có thể để `NA` cho tới khi đủ ba tuần, thay vì dùng cửa sổ ngắn hơn mà không ghi chú.
- Không tự coi đường làm mượt là **dự báo** hoặc **kết quả kiểm định xu hướng**.

Nếu KPI dùng cho cảnh báo vận hành, hãy trình bày **đường gốc** cùng hoặc bên cạnh **đường làm mượt** để người xem vẫn thấy biến cố cần điều tra.

## 12. Rủi ro Simpson: đường gộp đổi vì cơ cấu nhóm đổi

Một xu hướng tổng hợp có thể thay đổi chỉ do **tỷ trọng nhóm có mức nền khác nhau** thay đổi, dù **CVR của từng nhóm không đổi**.

Xét **một tình huống riêng**, hoàn toàn độc lập với bộ dữ liệu sáu tuần. Có hai kênh:

- Kênh H có CVR cố định **20%**.
- Kênh L có CVR cố định **5%**.

| Kỳ | Phiên H | H chuyển đổi | Phiên L | L chuyển đổi | Tổng chuyển đổi / tổng phiên |
| --- | ---: | ---: | ---: | ---: | --- |
| **Kỳ 1** | 900 | 180 | 100 | 5 | **185/1.000 = 18,5%** |
| **Kỳ 2** | 100 | 20 | 900 | 45 | **65/1.000 = 6,5%** |

CVR từng kênh **không hề đổi** (H luôn 20%, L luôn 5%), nhưng **CVR gộp giảm từ 18,5% xuống 6,5%**, tức giảm **12 điểm phần trăm**, chỉ vì cơ cấu traffic chuyển từ kênh H sang kênh L.

Nếu chỉ vẽ một **đường CVR tổng**, người xem có thể diễn giải nhầm rằng “hiệu quả trong mọi kênh đang giảm mạnh”. Đây là **hiệu ứng cơ cấu/khả năng nghịch lý Simpson**, lý do cần xem cả **đường theo kênh** và **tỷ trọng mẫu số** trước khi quy nguyên nhân cho thay đổi KPI.

### 12.1. Ba cách kiểm tra cấu phần

1. Vẽ **CVR của từng kênh** theo thời gian (tách theo kênh hoặc nhiều đường nếu đủ ít).
2. Vẽ **số phiên hoặc tỷ trọng traffic từng kênh** để biết cơ cấu có đổi.
3. Nếu cần so mức hiệu quả trong một cơ cấu chuẩn, có thể tính **CVR chuẩn hóa cơ cấu** theo trọng số kênh cố định đã chọn trước và giải thích rõ quần thể mục tiêu.

Trong bộ dữ liệu sáu tuần **chính**, mỗi tuần kênh Web có 1.000 phiên, Ứng dụng 800 và Đối tác 500, nên **cơ cấu kênh cố định** theo giả định. Vì vậy tăng CVR gộp trong chính ví dụ đó **không xuất phát từ thay đổi tỷ trọng ba kênh**. Điều này vẫn không loại trừ các yếu tố khác như mùa vụ hoặc chất lượng nguồn truy cập.

## 13. Cột nhóm, cột chồng và nhiều đường: dùng khi nào?

### 13.1. Grouped bar: so kênh giữa hai kỳ

Nếu muốn hỏi “CVR của từng kênh ở kỳ đầu và kỳ cuối khác nhau thế nào?”, có thể dựng **cột nhóm (*grouped bar*)** với **hai cột cho mỗi kênh**. Điều kiện:

- Mỗi cột là **cùng KPI và mẫu số tương ứng**.
- Nhóm A/B (hoặc kỳ đầu/cuối) có nhãn/legend rõ.
- Trục giá trị cột bắt đầu ở 0.
- Không nhét quá nhiều kỳ vào một nhóm khiến biểu đồ thành rừng cột.

Với sáu tuần, việc vẽ **sáu cột ở mỗi kênh** thường khó đọc hơn **ba đường theo thời gian** hoặc **ba biểu đồ nhỏ**.

### 13.2. Stacked bar: cho tổng và phần đóng góp

**Cột chồng** hữu ích khi các phần là **thành phần cộng được của cùng một tổng**, ví dụ **phiên chuyển đổi theo kênh** trong một tuần. Chiều cao toàn cột bằng **tổng phiên chuyển đổi**, các phần biểu thị đóng góp của kênh.

Không được **chồng các tỷ lệ CVR của ba kênh** và gọi tổng của chúng là CVR nền tảng. Tổng **11,33% + 12,25% + 11,67%** không có nghĩa vì ba tỷ lệ có **mẫu số khác nhau**.

### 13.3. Cột chồng 100%: cho cơ cấu, không cho mức hiệu quả

Nếu muốn so **tỷ trọng phiên đến từ Web/Ứng dụng/Đối tác**, chia phiên mỗi kênh cho **tổng phiên trong cùng tuần**, lúc đó các tỷ trọng **cộng thành 100%**. Ví dụ ở bộ dữ liệu chính, mỗi tuần:

\[
\text{Web share}=1000/2300\approx43{,}48\%,
\]

\[
\text{Ứng dụng share}=800/2300\approx34{,}78\%,
\qquad
\text{Đối tác share}=500/2300\approx21{,}74\%.
\]

Ba tỷ trọng cộng lại **100%**, nhưng đây là **cơ cấu traffic**, không phải CVR.

### 13.4. Nhiều đường hay small multiples?

Khi theo dõi ba kênh qua sáu tuần, ba đường có thể đọc được nếu:

- Dùng **cùng thang y** và kiểu nét/marker hoặc nhãn trực tiếp để phân biệt.
- Không dùng chỉ màu khi người đọc có thể khó nhận diện màu.
- Không đặt quá nhiều điểm dữ liệu hoặc quá nhiều chú giải.

Nếu có 20 kênh, cân nhắc **small multiples** theo kênh, top nhóm chính hoặc lọc tương tác; không vẽ 20 đường giao cắt rồi chỉ dựa vào legend để người đọc giải mã.

## 14. Thực hành Python: chuẩn bị dữ liệu và kiểm tra grain

Các khối mã Python sau dùng **pandas, NumPy và Matplotlib**, theo đúng bảng minh họa ở mục 3. Mã giả định các thư viện đã được cài trong môi trường người học, **không truy cập nguồn ngoài** và không tự ghi file. Có thể chạy tuần tự trong cùng một phiên Python.

### 14.1. Tạo bảng 18 dòng từ dữ kiện đầu vào

~~~python
import numpy as np
import pandas as pd

# Mỗi hàng nguồn là một tuần; mỗi cặp (tuần, kênh) sẽ thành một dòng.
weekly_input = [
    ("2026-10-05", 100,  88, 50),
    ("2026-10-12", 110,  92, 60),
    ("2026-10-19", 105,  96, 45),
    ("2026-10-26", 120, 100, 55),
    ("2026-11-02", 115, 104, 65),
    ("2026-11-09", 130, 108, 75),
]

denominator = {
    "Web": 1000,
    "Ứng dụng": 800,
    "Đối tác": 500,
}

rows = []
for date, web_conv, app_conv, partner_conv in weekly_input:
    conversions = {
        "Web": web_conv,
        "Ứng dụng": app_conv,
        "Đối tác": partner_conv,
    }
    for channel, n in denominator.items():
        rows.append({
            "week_start": date,
            "channel": channel,
            "eligible_sessions": n,
            "converted_sessions": conversions[channel],
        })

df = pd.DataFrame(rows)
df["week_start"] = pd.to_datetime(
    df["week_start"], format="%Y-%m-%d"
)
df = df.sort_values(
    ["week_start", "channel"], kind="stable"
).reset_index(drop=True)

# Grain, loại dữ liệu và hợp đồng KPI.
assert len(df) == 18
assert not df.duplicated(["week_start", "channel"]).any()
assert df["week_start"].nunique() == 6
assert df["channel"].nunique() == 3
assert df.groupby("week_start").size().eq(3).all()
assert df["eligible_sessions"].notna().all()
assert df["converted_sessions"].notna().all()
assert (df["eligible_sessions"] > 0).all()
assert (df["converted_sessions"] >= 0).all()
assert (df["converted_sessions"] <= df["eligible_sessions"]).all()

df["cvr"] = (
    df["converted_sessions"] / df["eligible_sessions"]
)
assert df["cvr"].between(0, 1).all()
print(df.head(9).to_string(index=False))
~~~

`assert` ở đây xác nhận **tính hợp lệ số học** của bảng học tập, chưa xác minh log gốc không bị thiếu, phiên không trùng hoặc quy tắc attribution đúng. Dữ liệu thật cần đối soát upstream.

### 14.2. Tổng hợp đúng theo kênh và theo tuần

~~~python
# Tỷ lệ tổng hợp = tổng converted / tổng eligible.
by_channel = (
    df.groupby("channel", as_index=False)
      .agg(
          eligible=("eligible_sessions", "sum"),
          converted=("converted_sessions", "sum"),
      )
)
by_channel["cvr"] = (
    by_channel["converted"] / by_channel["eligible"]
)

by_week = (
    df.groupby("week_start", as_index=False)
      .agg(
          eligible=("eligible_sessions", "sum"),
          converted=("converted_sessions", "sum"),
      )
      .sort_values("week_start")
      .reset_index(drop=True)
)
by_week["cvr"] = by_week["converted"] / by_week["eligible"]

totals = {
    "Web": (6000, 680),
    "Ứng dụng": (4800, 588),
    "Đối tác": (3000, 350),
}
for channel, (n, x) in totals.items():
    row = by_channel.set_index("channel").loc[channel]
    assert row["eligible"] == n
    assert row["converted"] == x

np.testing.assert_array_equal(
    by_week["converted"].to_numpy(),
    [238, 262, 246, 275, 284, 313]
)
assert by_week["eligible"].eq(2300).all()
assert by_week["converted"].sum() == 1618
assert by_week["eligible"].sum() == 13800
assert np.isclose(
    by_week["converted"].sum() / by_week["eligible"].sum(),
    1618 / 13800
)

print("Theo kênh:\n", by_channel.to_string(index=False))
print("Theo tuần:\n", by_week.to_string(index=False))
~~~

**Điểm quan trọng:** không thực hiện `df.groupby("channel")["cvr"].mean()` làm tỷ lệ tổng hợp trên tập dữ liệu có mẫu số mỗi kỳ không đồng đều. Ở ví dụ này nó tình cờ trùng vì mỗi kênh có mẫu số hằng số qua sáu tuần; đoạn mã chủ động dùng **tổng đếm** để không tạo thói quen sai.

## 15. Thực hành Python: dựng biểu đồ cột ngang

Mục tiêu: xếp hạng các kênh theo **CVR sáu tuần**. Cột biểu thị **tỷ lệ chuyển đổi trên phiên đủ điều kiện**, nhãn cạnh cột ghi **tử số/mẫu số**.

~~~python
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

# Dùng lại by_channel từ mục 14.
bars = by_channel.sort_values(
    "cvr", ascending=True
).reset_index(drop=True)

fig, ax = plt.subplots(figsize=(9, 4))
positions = np.arange(len(bars))
ax.barh(positions, bars["cvr"])
ax.set_yticks(positions, bars["channel"])

# Cột mã hóa chiều dài nên trục giá trị bắt đầu tại 0.
ax.set_xlim(0, 0.17)
ax.xaxis.set_major_formatter(PercentFormatter(xmax=1.0))
ax.set_xlabel("Tỷ lệ phiên chuyển đổi trong sáu tuần")
ax.set_title("CVR theo kênh — 05/10 đến 15/11/2026")
ax.grid(axis="x", alpha=0.2)
ax.set_axisbelow(True)

for i, row in bars.iterrows():
    label = (
        f"{row['cvr']:.2%} "
        f"({int(row['converted']):,}/"
        f"{int(row['eligible']):,})"
    )
    ax.text(row["cvr"] + 0.0025, i, label, va="center")

fig.tight_layout()
plt.show()
~~~

Đọc biểu đồ: **Ứng dụng** xếp cao nhất **12,25%**; **Web** có CVR thấp nhất **11,33%**. Nếu đổi biểu đồ thành số phiên chuyển đổi, **Web** sẽ có cột cao nhất; đó là **một câu hỏi khác**, không phải biểu đồ hiện tại bị tính sai.

### 15.1. Những biến thể thiết kế cần cân nhắc

- Nếu chỉ cần **thứ hạng**, có thể sắp xếp giảm dần và đặt nhóm cao nhất ở trên cùng.
- Nếu các nhóm có **thứ tự nghiệp vụ cố định**, giữ đúng thứ tự đó giữa các báo cáo.
- Nếu nhiều tên nhóm dài, cột ngang dễ đọc hơn cột đứng.
- Nếu hiệu ứng chênh rất nhỏ, **bảng hiệu số điểm phần trăm** hoặc **dot plot** có thể giúp phân tích chính xác hơn, nhưng không phóng đại chiều dài cột bằng cắt trục.
- Nếu người xem không có dữ liệu nguồn, chú thích thời gian và định nghĩa tỷ lệ phải nằm trong chart hoặc ngay bên cạnh.

## 16. Thực hành Python: dựng biểu đồ đường theo tuần

Mục tiêu: theo dõi biến động CVR nền tảng qua sáu tuần, thể hiện **đúng khoảng thời gian bằng cột datetime**.

~~~python
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import PercentFormatter

fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(
    by_week["week_start"],
    by_week["cvr"],
    marker="o",
    linewidth=2,
)

ax.set_ylim(0, 0.16)
ax.yaxis.set_major_formatter(PercentFormatter(xmax=1.0))
ax.xaxis.set_major_locator(
    mdates.WeekdayLocator(byweekday=mdates.MO, interval=1)
)
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
ax.set_xlabel("Tuần bắt đầu")
ax.set_ylabel("Tỷ lệ phiên chuyển đổi")
ax.set_title("Xu hướng CVR toàn nền tảng — sáu tuần")
ax.grid(axis="y", alpha=0.2)

# Nhãn ở điểm đầu/cuối, không gắn nhãn dày đặc vào mọi điểm.
ax.annotate(
    f"Đầu kỳ {by_week['cvr'].iloc[0]:.2%}",
    (by_week["week_start"].iloc[0], by_week["cvr"].iloc[0]),
    xytext=(8, 12), textcoords="offset points",
)
ax.annotate(
    f"Cuối kỳ {by_week['cvr'].iloc[-1]:.2%}",
    (by_week["week_start"].iloc[-1], by_week["cvr"].iloc[-1]),
    xytext=(-110, 12), textcoords="offset points",
)

fig.autofmt_xdate()
fig.tight_layout()
plt.show()
~~~

**Mẫu số theo tuần** trong ví dụ cố định 2.300, nhưng phải **luôn kiểm tra** điều đó trước khi kết luận “tăng chuyển đổi” từ đường. Với traffic thay đổi, đường **CVR** vẫn có thể so hiệu suất theo phiên nếu mẫu số đúng, trong khi đường **count chuyển đổi** có thể tăng chỉ vì nhiều phiên hơn.

### 16.1. Kiểm tra chỉ số đầu/cuối bằng mã

~~~python
first = by_week.iloc[0]
last = by_week.iloc[-1]
change_pp = 100 * (last["cvr"] - first["cvr"])
change_relative_pct = 100 * (last["cvr"] / first["cvr"] - 1)

assert np.isclose(first["cvr"], 238 / 2300)
assert np.isclose(last["cvr"], 313 / 2300)
assert np.isclose(change_pp, 3.2608695652)
assert np.isclose(change_relative_pct, 31.512605042)

print("Chênh đầu-cuối (điểm phần trăm):", change_pp)
print("Thay đổi tương đối đầu-cuối (%):", change_relative_pct)

# Chú ý: tuần thứ ba thấp hơn tuần thứ hai.
assert by_week.loc[2, "cvr"] < by_week.loc[1, "cvr"]
~~~

Không viết “CVR tăng đều từng tuần”; code xác nhận tuần 19/10 **thấp hơn** tuần 12/10. Mỗi điểm là **một tuần quan sát**, không phải một ước lượng tác động nhân quả.

## 17. Thực hành Python: lịch đủ tuần, rolling và nhiều đường

### 17.1. Kiểm tra không thiếu tuần và tính rolling 3 tuần

~~~python
# Thống nhất lịch 1 tuần, bắt đầu thứ Hai.
expected_weeks = pd.date_range(
    start=by_week["week_start"].min(),
    end=by_week["week_start"].max(),
    freq="W-MON",
)
assert list(by_week["week_start"]) == list(expected_weeks)

rolling_n = (
    by_week["eligible"].rolling(window=3, min_periods=3).sum()
)
rolling_x = (
    by_week["converted"].rolling(window=3, min_periods=3).sum()
)
by_week["cvr_rolling_3w"] = rolling_x / rolling_n

assert by_week["cvr_rolling_3w"].iloc[:2].isna().all()
assert np.isclose(
    by_week["cvr_rolling_3w"].iloc[2], 746 / 6900
)
assert np.isclose(
    by_week["cvr_rolling_3w"].iloc[-1], 872 / 6900
)
print(by_week[[
    "week_start", "cvr", "cvr_rolling_3w"
]])
~~~

Để xử lý tuần thiếu **trong dữ liệu thật**, trước hết tạo calendar của các kỳ mong đợi, kiểm tra kỳ nào vắng, rồi mới quyết định cách hiển thị. **Không tạo giá trị `0` cho conversion và eligible** khi pipeline chưa trả dữ liệu; đó là missing, không phải zero đúng nghĩa.

### 17.2. Vẽ đường gốc và đường rolling cùng đơn vị

~~~python
fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(
    by_week["week_start"], by_week["cvr"],
    marker="o", label="CVR theo tuần"
)
ax.plot(
    by_week["week_start"], by_week["cvr_rolling_3w"],
    marker="s", linestyle="--", label="CVR trượt 3 tuần"
)
ax.set_ylim(0, 0.16)
ax.yaxis.set_major_formatter(PercentFormatter(xmax=1))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
ax.set_xlabel("Tuần bắt đầu")
ax.set_ylabel("Tỷ lệ phiên chuyển đổi")
ax.set_title("CVR hàng tuần và tỷ lệ trượt ba tuần")
ax.legend()
ax.grid(axis="y", alpha=0.2)
fig.autofmt_xdate()
fig.tight_layout()
plt.show()
~~~

**Hai điểm rolling đầu để trống** vì chưa có đủ ba tuần. Các đoạn nối ở đường rolling là biến đổi thống kê của cửa sổ ba tuần, không phải quan sát độc lập mới hoặc dự báo.

### 17.3. Ba đường CVR theo kênh

~~~python
# Mỗi tuần × kênh phải duy nhất (đã kiểm ở mục 14).
wide_rate = (
    df.pivot(
        index="week_start", columns="channel", values="cvr"
    ).sort_index()
)
assert wide_rate.shape == (6, 3)
assert not wide_rate.isna().any().any()

fig, ax = plt.subplots(figsize=(10, 4))
markers = ["o", "s", "^"]
for marker, channel in zip(markers, wide_rate.columns):
    ax.plot(
        wide_rate.index, wide_rate[channel],
        marker=marker, label=channel
    )
ax.set_ylim(0, 0.18)
ax.yaxis.set_major_formatter(PercentFormatter(xmax=1))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
ax.set_xlabel("Tuần bắt đầu")
ax.set_ylabel("CVR theo phiên")
ax.set_title("CVR theo kênh — cùng thang đo")
ax.legend(title="Kênh")
ax.grid(axis="y", alpha=0.2)
fig.autofmt_xdate()
fig.tight_layout()
plt.show()
~~~

Nếu ba đường cắt nhau nhiều, người xem khó đọc hoặc kênh có xu hướng quá khác, cân nhắc **small multiples với cùng giới hạn trục y**. Đừng chọn trục y khác nhau một cách âm thầm rồi so “độ dốc” bằng mắt giữa các kênh.

## 18. Kiểm tra tự động và quy tắc bàn giao biểu đồ

### 18.1. Checklist trước khi tạo hình

| Nhóm kiểm tra | Điều cần xác nhận |
| --- | --- |
| **Grain** | Một dòng cho **tuần × kênh**, không trùng sau JOIN. |
| **Tử số** | `converted_sessions` đếm phiên có ít nhất một đơn thành công, không đếm tổng đơn. |
| **Mẫu số** | `eligible_sessions` gồm các phiên đủ điều kiện, mỗi phiên thuộc đúng một kênh. |
| **Giới hạn** | \(0\le\mathrm{converted}\le\mathrm{eligible}\); mẫu số bằng 0 cần xử lý riêng. |
| **Thời gian** | Tuần theo cùng múi giờ/lịch; đủ sáu tuần hoặc đánh dấu missing. |
| **Gộp** | `sum(converted)/sum(eligible)`, không mặc định `mean(cvr)`. |
| **Trục và đơn vị** | Cột bắt đầu từ 0; đường ghi ngày và %; không trộn % với điểm phần trăm. |
| **Nhãn** | Tên kênh, thời gian, tử số/mẫu số hoặc số quan sát, phương pháp CI nếu có. |
| **Độ chính xác** | Làm tròn phù hợp, không dùng quá nhiều chữ số. |
| **Bất định** | Nếu đưa ra kết luận thống kê, SE/CI theo đúng đơn vị và cấu trúc phụ thuộc. |
| **Kinh doanh** | Phân biệt mô tả với suy luận nhân quả; có giới hạn và hành động tiếp theo. |

### 18.2. Thêm kiểm tra độ đầy đủ của các cặp tuần–kênh

~~~python
expected_grid = pd.MultiIndex.from_product(
    [expected_weeks, sorted(denominator)],
    names=["week_start", "channel"]
)
actual_grid = pd.MultiIndex.from_frame(
    df[["week_start", "channel"]]
)

missing_pairs = expected_grid.difference(actual_grid)
unexpected_pairs = actual_grid.difference(expected_grid)

assert len(missing_pairs) == 0
assert len(unexpected_pairs) == 0
assert not actual_grid.has_duplicates

# Không bỏ qua bất nhất totals.
assert int(df["eligible_sessions"].sum()) == 13800
assert int(df["converted_sessions"].sum()) == 1618
print("Calendar × channel QA: PASS")
~~~

Nếu có tuần–kênh **không có bản ghi**, trước tiên phải phân biệt **không có phiên thật** với **thiếu dữ liệu từ pipeline**. Không tự `fillna(0)` trên cả tử số và mẫu số để vừa số học, vì nó có thể tạo tỷ lệ sai hoặc chia 0.

## 19. Truyền tải câu chuyện dữ liệu mà không phóng đại kết luận

Một báo cáo ngắn có thể bố trí thành **hai hình và một nhận xét**:

**Hình A — So nhóm theo kênh:** biểu đồ cột ngang CVR sáu tuần, hiển thị **Ứng dụng 12,25%**, **Đối tác 11,67%**, **Web 11,33%** cùng số phiên. Chú thích Web có nhiều chuyển đổi nhất theo **count (680)** vì nhiều phiên nhất, còn Ứng dụng dẫn đầu theo **rate**.

**Hình B — Theo dõi xu hướng:** biểu đồ đường CVR theo tuần toàn nền tảng, từ **10,35%** đến **13,61%**, không tăng đơn điệu; có tuần giảm ở giữa. Có thể thêm đường CVR trượt ba tuần hoặc ba đường kênh nếu người đọc cần hiểu cơ cấu.

**Nhận xét gắn với câu hỏi kinh doanh:**

> Trong bộ dữ liệu giả định gồm **13.800 phiên đủ điều kiện qua sáu tuần**, tỷ lệ phiên chuyển đổi toàn nền tảng là **11,72%**. **Ứng dụng** có CVR tổng hợp cao nhất **12,25%**, so với **11,33%** ở **Web**, chênh **+0,92 điểm phần trăm**; **Web** vẫn mang số phiên chuyển đổi lớn nhất **680**. CVR nền tảng theo tuần cao hơn từ **10,35% ở tuần đầu** lên **13,61% ở tuần cuối**, nhưng có giảm giữa các tuần nên không mô tả là tăng đều. Những số liệu này **chỉ mô tả xu hướng và khác biệt quan sát**, chưa chứng minh kênh hay sản phẩm gây ra chênh lệch. Bước tiếp theo là đối soát log/định nghĩa mẫu số, xem cơ cấu khách và kiểm tra độ bền khác biệt theo tuần trước khi khuyến nghị thay phân bổ nguồn lực.

### 19.1. Không nhất thiết “cao nhất” là kênh đáng tăng ngân sách

Để quyết định tăng ngân sách cho kênh, còn cần:

- **Chi phí cho mỗi phiên đủ điều kiện**, chi phí chuyển đổi tăng thêm và biên lợi nhuận.
- Giá trị đơn, tỷ lệ hủy/hoàn và chất lượng khách hàng sau chuyển đổi.
- **Khả năng mở rộng traffic** mà không làm CVR suy giảm.
- Khác biệt **cơ cấu khách** giữa kênh, đóng góp gia tăng (*incrementality*) và cách attribution.
- Bất định do mẫu, mùa vụ và thay đổi chính sách.

Biểu đồ CVR chỉ trả lời “kênh nào có tỷ lệ phiên chuyển đổi **quan sát** cao hơn trong mẫu này”. Nó không đủ để giải bài toán **phân bổ ngân sách tối ưu** hoặc hiệu ứng nhân quả.

## 20. Những sai lầm thường gặp

1. **Dùng biểu đồ đường để xếp hạng danh mục không có thứ tự.** Đường nối có thể ngụ ý quan hệ liên tục không tồn tại giữa Web, Ứng dụng và Đối tác.
2. **Dùng biểu đồ cột cho 52 tuần với nhãn chồng chéo**, trong khi mục tiêu là đọc xu hướng theo thời gian; biểu đồ đường thường rõ hơn.
3. **So count khi câu hỏi là rate.** Web có 680 chuyển đổi nhưng không có CVR cao nhất.
4. **Lấy trung bình không trọng số của tỷ lệ nhóm/kỳ** khi mẫu số khác nhau. Hãy tính tổng tử số/tổng mẫu số cho tỷ lệ phiên gộp.
5. **Cắt trục giá trị biểu đồ cột** khiến khác biệt nhỏ trông rất lớn.
6. **Không ghi đơn vị 0–1 hay 0–100**, làm 0,1225 bị hiểu sai là 0,1225% hoặc 12,25%.
7. **Gọi +0,92 điểm phần trăm là +0,92% tương đối.** Cần phân biệt pp và %.
8. **Không hiển thị n/tử số** khiến một nhóm cỡ mẫu nhỏ trông chắc chắn như nhóm lớn.
9. **Vẽ đường từ các ngày dạng chuỗi chưa sort** và xem thứ tự dòng như thứ tự thời gian.
10. **Điền kỳ missing thành 0** dù dữ liệu chưa đến, làm xuất hiện một đợt “sụt giảm” giả.
11. **Đặt tuần hiện tại ba ngày bên cạnh tuần đủ bảy ngày** mà không nói rõ tình trạng chốt dữ liệu.
12. **Chồng các CVR riêng của kênh thành một cột 100%.** CVR có mẫu số khác nhau, không phải các phần của một tổng 100%.
13. **Dùng hai trục y** để gợi hai chuỗi có tương quan nhân quả dù thang đã được chọn tùy ý.
14. **Làm mượt rồi giấu đường gốc**, khiến sự cố thật hoặc sự thay đổi đột ngột biến mất.
15. **Vẽ 20 đường chồng nhau**, khiến legend và màu là cách duy nhất nhận diện; nên chọn lọc hoặc chia small multiples.
16. **Thấy đường tăng và tuyên bố thay đổi sản phẩm có tác dụng**, dù không có nhóm đối chứng hay thiết kế nhân quả.
17. **So CI riêng từng kênh bằng mắt rồi suy kiểm định chênh.** Muốn suy luận về chênh cần CI/kiểm định cho chính chênh, xét cấu trúc phụ thuộc.
18. **Coi một điểm dữ liệu thống kê là kết quả dự báo.** Rolling mean mô tả dữ liệu quá khứ; nó không tự là forecast.

## 21. Bài tập vận dụng

**Bài 1–13** dùng bảng chính **3 kênh × 6 tuần** ở mục 3. **Bài 14–17** là tình huống độc lập được nêu riêng; không cộng dữ liệu các tình huống đó vào bảng chính. Tự làm trước khi đọc phần đối chiếu.

1. Với câu hỏi “Kênh nào có CVR cao nhất trong sáu tuần?”, chọn **biểu đồ cột hay đường**? Nêu KPI và trục cần dùng.
2. Với câu hỏi “CVR toàn nền tảng thay đổi ra sao qua sáu tuần?”, chọn **biểu đồ cột hay đường**? Nêu ý nghĩa của trục thời gian.
3. Tính tổng phiên đủ điều kiện, phiên chuyển đổi của Web, Ứng dụng, Đối tác và toàn nền tảng.
4. Tính CVR tổng hợp của mỗi kênh. Xếp hạng theo **count chuyển đổi** và theo **CVR**; thứ hạng có giống nhau không?
5. Tính chênh CVR giữa Ứng dụng và Web theo **điểm phần trăm**, và mức chênh **% tương đối** so với Web.
6. Vì sao không được dùng \((\mathrm{CVR}_{1}+\cdots+\mathrm{CVR}_{6})/6\) làm tỷ lệ tổng hợp trong mọi trường hợp?
7. Lập tử số/mẫu số và CVR của toàn nền tảng cho từng tuần; tuần nào **giảm** so với tuần trước?
8. Tính chênh **điểm phần trăm** và **thay đổi tương đối** của CVR tuần cuối so với tuần đầu.
9. Tính tỷ lệ trượt **ba tuần đầu** và **ba tuần cuối** bằng tổng phiên chuyển đổi chia tổng phiên đủ điều kiện. Chênh hai giai đoạn bao nhiêu điểm phần trăm?
10. Nếu dùng biểu đồ cột cho CVR ba kênh, vì sao trục giá trị nên bắt đầu ở **0%**? Nếu dùng biểu đồ đường, có khi nào không cần mốc 0 không?
11. Tính tỷ trọng traffic của ba kênh trong một tuần. Có thể đưa ba tỷ trọng vào **cột chồng 100%** không? Có thể chồng ba CVR riêng kênh như vậy không?
12. Nếu một người dùng tạo ba phiên và có hai phiên chuyển đổi, KPI **tỷ lệ phiên chuyển đổi** đóng góp vào tử số/mẫu số thế nào? Kết quả có giống KPI “người dùng có chuyển đổi” không?
13. Từ ví dụ Ứng dụng có CVR 12,25%, CI Wald 95% xấp xỉ **[11,32%; 13,18%]** dưới giả định phiên độc lập, nêu hai giới hạn làm CI đó không tự đáng tin với dữ liệu thật.
14. **Tình huống riêng:** hai tuần có 20/100 và 90/900 phiên chuyển đổi. Trung bình tỷ lệ hai tuần là bao nhiêu; tỷ lệ gộp trên tổng phiên là bao nhiêu? Đại lượng nào trả lời câu hỏi tỷ lệ một phiên bất kỳ?
15. **Tình huống riêng:** kênh H có CVR luôn 20%, L luôn 5%, cơ cấu traffic đổi từ **900 H/100 L** sang **100 H/900 L**. Tính CVR gộp hai kỳ; có thể nói CVR từng kênh đã giảm không?
16. **Tình huống riêng:** tuần thứ tư không có record trong pipeline. Nên hiển thị CVR bằng 0% hay missing? Cần làm gì trước khi nối đường?
17. Giải thích vì sao ba đường mỗi kênh với trục y khác nhau có thể gây hiểu nhầm khi so biến động. Đề xuất cách trình bày khác.
18. Viết một đoạn báo cáo ngắn có **phát hiện từ cột, phát hiện từ đường, giới hạn và bước tiếp theo**, tránh khẳng định nhân quả không có căn cứ.

### Tự đối chiếu

1. **Biểu đồ cột**, nên dùng cột ngang nếu muốn xếp hạng. Trục nhóm: **kênh**; trục giá trị: **CVR sáu tuần (%)**, kèm tử số/mẫu số.
2. **Biểu đồ đường**; trục x là **ngày bắt đầu tuần** dạng thời gian được sort đúng, trục y là **CVR toàn nền tảng (%)**.
3. Web **6.000 phiên/680 chuyển đổi**; Ứng dụng **4.800/588**; Đối tác **3.000/350**; tổng **13.800/1.618**.
4. CVR Web \(680/6000\approx\mathbf{11,33\%}\); Ứng dụng \(588/4800=\mathbf{12,25\%}\); Đối tác \(350/3000\approx\mathbf{11,67\%}\). **Count:** Web > Ứng dụng > Đối tác. **CVR:** Ứng dụng > Đối tác > Web. Hai thứ hạng **khác nhau**.
5. Chênh **Ứng dụng − Web ≈ +0,9167 điểm phần trăm**, làm tròn **+0,92 điểm phần trăm**; chênh tương đối \((12,25/11,333\ldots-1)\times100\approx\mathbf{+8,09\%}\).
6. Khi mẫu số khác nhau, trung bình đơn giản cho **mỗi tuần cùng trọng số**; tỷ lệ trên tất cả phiên phải dùng \(\sum x/\sum n\), tức trung bình có trọng số theo mẫu số. Ở bảng này các mẫu số của một kênh cố định theo tuần nên hai cách tình cờ trùng.
7. Tuần **05/10: 238/2300 = 10,35%**; **12/10: 262/2300 = 11,39%**; **19/10: 246/2300 = 10,70%**; **26/10: 275/2300 = 11,96%**; **02/11: 284/2300 = 12,35%**; **09/11: 313/2300 = 13,61%**. Tuần **19/10** giảm so với **12/10**.
8. Chênh \( (313-238)/2300 = 75/2300\approx\mathbf{+3,26\text{ điểm phần trăm}}\); thay đổi tương đối \((313/238-1)\times100\approx\mathbf{+31,51\%}\).
9. Ba tuần đầu \(746/6900\approx\mathbf{10,81\%}\); ba tuần cuối \(872/6900\approx\mathbf{12,64\%}\); chênh \((872-746)/6900\approx\mathbf{+1,83\text{ điểm phần trăm}}\).
10. Cột mã hóa **độ dài từ đáy**, nên trục 0 giúp không phóng đại chênh 0,92 điểm phần trăm. Biểu đồ đường có thể thu hẹp trục **nếu ghi rõ thang và lý do**, vì nó chủ yếu mã hóa vị trí/sự thay đổi, nhưng không được giấu việc phóng đại.
11. Trong mỗi tuần Web \(1000/2300\approx\mathbf{43,48\%}\), Ứng dụng \(800/2300\approx\mathbf{34,78\%}\), Đối tác \(500/2300\approx\mathbf{21,74\%}\); cộng thành 100%, nên có thể dùng cột chồng 100% để diễn tả **cơ cấu phiên**. **Không** cộng/chồng ba CVR vì chúng có mẫu số riêng.
12. Nếu mọi phiên đều đủ điều kiện và cùng quy tắc, người đó góp **2 phiên chuyển đổi/3 phiên** vào KPI theo phiên. KPI theo người dùng sẽ là **1 người có chuyển đổi/1 người**, không phải 2/3; không tráo mẫu số.
13. Ví dụ: nhiều phiên của **cùng người dùng** không độc lập; có **mùa vụ/phụ thuộc theo tuần**, sai tracking, hoặc cơ cấu khách khác nhau. CI Wald đơn giản giả định phiên độc lập và không giải quyết confounding khi so kênh.
14. Trung bình không trọng số \((20\%+10\%)/2=\mathbf{15\%}\); tỷ lệ gộp \((20+90)/(100+900)=\mathbf{11\%}\). **11%** là tỷ lệ trên một phiên bất kỳ trong tập 1.000 phiên.
15. Kỳ 1 \( (180+5)/1000=\mathbf{18,5\%}\); kỳ 2 \( (20+45)/1000=\mathbf{6,5\%}\). Hai kênh vẫn giữ **20% và 5%**; mức giảm gộp do **chuyển cơ cấu traffic**, không phải CVR từng kênh giảm.
16. Hiển thị **missing/NA**, không tự điền 0%. Kiểm tra thiếu data/log, xác nhận ngày/kỳ đã chốt rồi mới quyết định nối/gãy đường hoặc cách nội suy có chú thích.
17. Nếu trục khác nhau, đường có cùng độ dốc hình học có thể là biến động **độ lớn khác nhau**; nên dùng **cùng thang y**, small multiples có trục nhất quán hoặc bảng chênh điểm phần trăm.
18. Ví dụ: “Trong dữ liệu giả định sáu tuần có **13.800 phiên**, Web chiếm số phiên chuyển đổi lớn nhất **680**, nhưng Ứng dụng có CVR cao nhất **12,25%**, cao hơn Web **0,92 điểm phần trăm**. CVR nền tảng theo tuần tăng từ **10,35%** lên **13,61%** ở hai đầu kỳ, nhưng có giảm ở tuần 19/10 nên không phải xu hướng tăng đều. Các quan sát này chưa chứng minh kênh hay một thay đổi sản phẩm tạo ra hiệu ứng; cần kiểm tra mẫu số, chất lượng log, cơ cấu traffic và bất định trước khi ra quyết định ngân sách.”

## Ghi nhớ

**Chọn biểu đồ theo câu hỏi và định nghĩa KPI trước khi vẽ.** Dùng **biểu đồ cột** để so các nhóm rời rạc trên **cùng chỉ số và trục giá trị xuất phát từ 0**, dùng **biểu đồ đường** để đọc diễn biến theo thời gian với **lịch đầy đủ, khoảng cách ngày đúng, kỳ thiếu được đánh dấu** và mẫu số nhất quán. Với tỷ lệ, hãy tính **tổng tử số chia tổng mẫu số**, không tự lấy trung bình tỷ lệ không trọng số hoặc chồng các phần trăm khác mẫu số. **Web có thể dẫn đầu số phiên chuyển đổi nhưng Ứng dụng dẫn đầu CVR**, còn một đường CVR tăng chưa chứng minh nguyên nhân. Một trực quan hóa phục vụ quyết định tốt phải có **đơn vị, thời gian, tử số/mẫu số, nhãn rõ, mức bất định phù hợp, đối soát dữ liệu và kết luận đúng phạm vi**.
