# Nhận diện biểu đồ gây hiểu nhầm và kiểm tra cách người dùng diễn giải

Một biểu đồ BI có thể dùng đúng dữ liệu nhưng vẫn khiến người xem đi đến **kết luận sai**. Hai cột doanh thu cách nhau 10% có thể trông như chênh 60% nếu trục tung bị cắt. Tỷ lệ chuyển đổi 4% tăng lên 6% có thể bị ghi nhầm là “tăng 2%”, trong khi chênh lệch là **2 điểm phần trăm** và mức tăng tương đối là **50%**. Một dashboard có màu sắc bắt mắt cũng có thể bị hiểu nhầm nếu không nói rõ **kỳ dữ liệu, đơn vị, mẫu số, phạm vi lọc và thời điểm cập nhật**.

Với dịch vụ **BUSINESS_INTELLIGENCE**, mục tiêu của trực quan hóa không phải là làm nhiều biểu đồ nhất mà là **giúp người dùng đọc đúng chỉ số và ra quyết định kinh doanh có căn cứ**. Bài này tập trung vào hai năng lực:

1. **Nhận diện và sửa các biểu đồ gây hiểu nhầm** từ khâu chọn dữ liệu, mã hóa trực quan đến cách chú thích và tương tác.
2. **Kiểm tra cách người dùng thực sự diễn giải** bằng nhiệm vụ đọc biểu đồ, quan sát lỗi, đo mức hiểu đúng và chỉnh sửa thiết kế dựa trên bằng chứng.

Những nguyên tắc có thể áp dụng khi xây báo cáo bằng **Excel, Power BI, Tableau hoặc Looker**. Một số giao diện và tính năng cụ thể tùy phiên bản phần mềm; hãy ưu tiên mục tiêu kiểm chứng hơn là một nút bấm cố định.

## 1. Điều gì khiến một biểu đồ gây hiểu nhầm?

Một biểu đồ không cần cố tình gian dối mới gây sai lệch. Các lỗi thường xuất hiện ở ba lớp:

| Lớp | Sai lệch điển hình | Hậu quả |
|---|---|---|
| **Dữ liệu và chỉ số** | JOIN làm nhân doanh thu; kỳ chưa hoàn chỉnh; lấy trung bình các tỷ lệ; mã danh mục chưa ánh xạ | Kết quả số đã sai trước khi vẽ |
| **Mã hóa trực quan** | Trục cột bắt đầu khác 0; độ dài/diện tích không tỷ lệ với số; thang màu khó đọc; thứ tự thời gian lộn xộn | Người xem cảm nhận mức chênh lệch sai |
| **Diễn giải và ngữ cảnh** | Thiếu đơn vị, mốc so sánh, độ mới, nguồn hoặc định nghĩa; dùng từ “gây ra” từ dữ liệu tương quan | Người xem kết luận mạnh hơn mức dữ liệu cho phép |

Vì vậy, cần tách:

- **Đúng dữ liệu:** con số được tính chính xác với grain, công thức và phạm vi đã duyệt.
- **Đúng biểu diễn:** khoảng cách, độ dài, diện tích, màu và vị trí phản ánh đúng ý nghĩa số.
- **Đúng cách hiểu:** người dùng xác định đúng “bao nhiêu”, “của ai”, “ở kỳ nào”, “so với cái gì” và “có thể kết luận tới mức nào”.

**Không có loại biểu đồ tốt nhất cho mọi tình huống.** Một đường biểu diễn rất phù hợp để nhìn xu hướng, nhưng thanh ngang có thể tốt hơn khi so sánh 15 danh mục có tên dài. Vấn đề là biểu đồ có **trả lời đúng câu hỏi** và **không tạo tín hiệu sai** hay không.

## 2. Bộ dữ liệu minh họa xuyên suốt

Một chuỗi bán lẻ giả định có ba cửa hàng, theo dõi **giá trị bán sau chiết khấu, chưa trừ hoàn**, tính bằng **triệu VND**. Các tháng **10/2026** và **11/2026** đều được xác nhận đầy đủ theo **Asia/Ho_Chi_Minh**, cùng chính sách giao dịch hợp lệ và cùng tập ba cửa hàng. Dữ liệu là ví dụ học tập, **không phải số liệu thực của doanh nghiệp**.

| Cửa hàng | Tháng 10/2026 (triệu VND) | Tháng 11/2026 (triệu VND) | Chênh tuyệt đối | Tăng trưởng MoM |
|---|---:|---:|---:|---:|
| CH01 | 1.200 | 1.320 | +120 | +10,00% |
| CH02 | 200 | 240 | +40 | +20,00% |
| CH03 | 100 | 90 | −10 | −10,00% |
| **Toàn chuỗi** | **1.500** | **1.650** | **+150** | **+10,00%** |

Phép đối soát:

- Tổng tháng 10 = 1.200 + 200 + 100 = **1.500 triệu VND**.
- Tổng tháng 11 = 1.320 + 240 + 90 = **1.650 triệu VND**.
- Mức tăng toàn chuỗi = 1.650 − 1.500 = **150 triệu VND**.
- Tăng trưởng toàn chuỗi = 150/1.500 × 100% = **10,00%**.

Chênh lệch theo từng cửa hàng là **+120, +40 và −10 triệu VND**. Chúng cộng lại thành **+150 triệu VND**, nhưng tỷ lệ phần trăm tăng trưởng từng cửa hàng **không cộng hoặc lấy trung bình đơn giản** thành tăng trưởng toàn chuỗi.

### Ba kết luận khác nhau từ cùng bảng

1. **CH02 tăng nhanh nhất theo tỷ lệ:** **+20%**.
2. **CH01 đóng góp mức tăng tuyệt đối lớn nhất:** **+120 triệu VND**.
3. **CH03 giảm:** **−10 triệu VND**, tương ứng **−10%**.

Một biểu đồ chỉ nhấn mạnh CH02 “tăng trưởng tốt nhất” mà không nói rõ đó là **tốc độ tăng, không phải số tiền đóng góp**, có thể dẫn đến quyết định phân bổ nguồn lực sai.

## 3. Kiểm tra trục và tỷ lệ: độ dài có trung thực không?

### 3.1. Cột doanh thu với trục tung bị cắt

Giả sử muốn so tháng 10 và tháng 11 của CH01:

- Tháng 10: **1.200 triệu VND**.
- Tháng 11: **1.320 triệu VND**.
- Thực tế chênh: **120 triệu VND**, tức **+10%**.

Với **biểu đồ cột**, độ dài cột thường được hiểu trực quan là tỷ lệ với giá trị, nên trục định lượng nên **bắt đầu tại 0** trong trường hợp so độ lớn tuyệt đối.

Nếu một biểu đồ cột chỉ hiển thị đoạn trục **1.000–1.350**, phần cột nhìn thấy là:

- Tháng 10: 1.200 − 1.000 = **200 đơn vị chiều cao**.
- Tháng 11: 1.320 − 1.000 = **320 đơn vị chiều cao**.

Người xem có thể cảm thấy cột thứ hai cao hơn **60% so với phần cột đang thấy** (320/200 − 1), trong khi giá trị thực chỉ cao hơn **10%**. Đây là hiệu ứng phóng đại do **cắt trục**.

**Cách sửa:** dùng trục từ 0 khi mục tiêu là so độ lớn bằng cột, hiển thị nhãn 1.200 và 1.320 triệu VND, thêm dòng **“+120 triệu VND (+10%)”**. Nếu cần soi biến động nhỏ, có thể dùng **biểu đồ điểm (dot plot)** hoặc một đồ thị sai khác có ghi rõ baseline và đơn vị, thay vì giả định độ dài cột từ trục cắt vẫn phản ánh giá trị gốc.

### 3.2. Đồ thị đường có bắt buộc từ 0?

**Không phải lúc nào cũng bắt buộc.** Với đồ thị đường, người xem thường đọc **xu hướng/vị trí các điểm trên trục thời gian** hơn là diện tích từ 0. Một trục Y thu hẹp có thể hữu ích để thấy biến động nhỏ, miễn là:

- Mốc tối thiểu và tối đa **hiển thị rõ**, không bị giấu.
- Không dùng ngôn ngữ phóng đại mức tăng.
- Có nhãn hoặc tooltip hiển thị **giá trị thực**.
- Không so độ dốc của hai biểu đồ khác thang Y như thể chúng có cùng mức biến động.
- Khi lựa chọn trục có thể làm thay đổi câu chuyện, nên cho người xem xem thêm **biến động tuyệt đối/%)**.

**Quy tắc thực hành:** cột/thanh mã hóa **độ dài tuyệt đối** thường cần đường gốc 0; đường biểu diễn xu hướng có thể dùng trục thu hẹp có giải thích. Trục không về 0 **không tự động là gian dối** trong mọi biểu đồ.

### 3.3. Khoảng cách trên trục thời gian

Nếu trục X ghi **01/01, 01/02, 01/06** nhưng ba điểm được đặt **cách đều** như thể mỗi điểm cách nhau một tháng, người xem sẽ hiểu sai tốc độ thay đổi.

Nên phân biệt:

- **Trục thời gian liên tục:** khoảng cách vị trí thể hiện thời gian thực đã trôi qua.
- **Trục danh mục:** mỗi nhãn tháng cách đều theo thứ tự danh mục, phù hợp một số bảng nhưng phải biết tháng nào đang thiếu.
- **Tháng không có giao dịch** và **tháng chưa có dữ liệu**: không đồng nhất 0 thật với NULL/chưa hoàn chỉnh.

Một số biểu đồ tự chuyển ngày thành chuỗi ký tự; cần kiểm tra bằng mắt và dữ liệu trục để tránh thứ tự **“Tháng 1, Tháng 10, Tháng 11, Tháng 2”**.

## 4. Phần trăm, mẫu số và “tăng trưởng tốt nhất”

### 4.1. Tốc độ tăng khác đóng góp tăng trưởng

Trong bộ dữ liệu ở mục 2:

| Cửa hàng | Tăng trưởng MoM | Chênh tuyệt đối (triệu VND) | Đóng góp vào chênh lệch toàn chuỗi |
|---|---:|---:|---:|
| CH01 | +10,00% | +120 | 120/150 = **80,00%** |
| CH02 | +20,00% | +40 | 40/150 = **26,67%** |
| CH03 | −10,00% | −10 | −10/150 = **−6,67%** |
| **Tổng** | **+10,00%** | **+150** | **100,00%** trước làm tròn |

Tổng đóng góp của CH01 và CH02 vượt 100% vì CH03 tạo **đóng góp âm**. Đây không phải lỗi nếu mẫu số là **tăng trưởng ròng toàn chuỗi**; nhưng để tránh gây bất ngờ, nên hiển thị cả **giá trị chênh** và nhãn “đóng góp vào thay đổi ròng”.

**Biểu đồ phù hợp:** một bảng xếp hạng hoặc thanh ngang của **chênh triệu VND** (có cả âm/dương) để quyết định nguồn đóng góp; một biểu đồ khác của **MoM%** để so tốc độ tương đối. Không đặt hai số vào cùng trục mà không giải thích.

### 4.2. Mẫu số ẩn trong tỷ trọng

Trong tháng 11:

- Tỷ trọng CH01 = 1.320/1.650 = **80,00%**.
- Tỷ trọng CH02 = 240/1.650 ≈ **14,55%**.
- Tỷ trọng CH03 = 90/1.650 ≈ **5,45%**.

Các tỷ trọng này có mẫu số **tổng doanh thu tháng 11 của ba cửa hàng**. Nếu người dùng lọc bỏ CH03, hệ thống có thể tự tính lại mẫu số thành 1.560 và tỷ trọng của CH01 tăng lên **84,62%**. Đây là một **câu hỏi mới**: tỷ trọng trong **tập cửa hàng còn lại**, không phải tỷ trọng trên toàn chuỗi.

Cần quyết định:

- Tỷ trọng luôn tính **trong phạm vi bộ lọc hiện tại**?
- Hay tỷ trọng của tập lọc so với **toàn chuỗi cố định**?

Cả hai có thể hữu ích; tiêu đề hoặc tooltip phải ghi rõ mẫu số. Không gán chung “% doanh thu” cho hai cách.

### 4.3. Phần trăm và điểm phần trăm

Nếu tỷ lệ chuyển đổi tăng từ **4% lên 6%**:

- Chênh lệch: **+2 điểm phần trăm** (percentage points, pp).
- Mức tăng tương đối: (6 − 4)/4 × 100% = **+50%**.

Viết “tăng 2%” là thiếu nghĩa; người xem có thể hiểu nhầm mức tăng tương đối. Với thay đổi doanh thu từ **1.500 lên 1.650 triệu VND**, mức tăng mới là **+10%** tính trên doanh thu tháng 10.

### 4.4. Không lấy trung bình phần trăm khi mẫu số khác nhau

Tăng trưởng CH01 **10%**, CH02 **20%**, CH03 **−10%**. Trung bình cộng ba tỷ lệ là **6,67%**, không phải tăng trưởng toàn chuỗi **10%**. Để tính đúng toàn chuỗi, dùng **(tổng kỳ mới − tổng kỳ cũ) / tổng kỳ cũ**.

Tương tự, khi xem tỷ lệ hoàn, tỷ lệ chuyển đổi hoặc tỷ lệ lỗi trên nhiều cửa hàng, cần tổng hợp **tử số và mẫu số gốc** ở cấp cần báo cáo rồi mới chia, không dùng AVG các tỷ lệ từ nhóm có quy mô khác nhau.

## 5. Chọn loại biểu đồ đúng câu hỏi

Một vấn đề có thể biểu diễn bằng nhiều biểu đồ, nhưng mỗi loại làm nổi bật một quan hệ khác nhau.

| Câu hỏi cần trả lời | Loại biểu đồ thường phù hợp | Vì sao | Cảnh báo |
|---|---|---|---|
| So doanh thu các cửa hàng | Thanh ngang/cột, có trục 0 | Độ dài phản ánh quy mô | Trục cắt hoặc sắp xếp gây hiểu nhầm |
| Xu hướng doanh thu qua 24 tháng | Đường có trục thời gian liên tục | Theo dõi hướng và nhịp thay đổi | Thiếu kỳ, cắt kỳ, không đánh dấu dữ liệu sơ bộ |
| Phần đóng góp vào tổng | Thanh xếp chồng hoặc bảng tỷ trọng | Thấy cơ cấu và tổng | Khó so các phần không cùng baseline |
| So cơ cấu tỷ trọng giữa các kỳ | Thanh xếp chồng 100% | Mỗi kỳ quy về 100% để so tỷ phần | Che giấu thay đổi tổng doanh thu tuyệt đối |
| Biến động tăng/giảm đóng góp | Waterfall hoặc thanh chênh lệch có dấu | Thấy các phần tạo nên chênh ròng | Chỉ dùng khi các thành phần cộng đúng vào tổng |
| Phân bố giá trị đơn hàng | Histogram hoặc box plot | Thấy độ phân tán, ngoại lệ | Bins và trục ảnh hưởng nhận xét |
| Mối quan hệ doanh thu–chi phí | Scatter plot có nhãn trục và phạm vi | Thấy hướng liên hệ giữa hai biến | Không suy quan hệ nhân quả |
| Tiến độ đạt mục tiêu | Bullet chart, thanh thực tế–mục tiêu | Mục tiêu và thực tế rõ ràng | Cần thống nhất kỳ, đơn vị và phiên bản mục tiêu |

**Pie chart** có thể dùng cho **ít nhóm, phần cộng thành một tổng xác định và tất cả giá trị không âm**. Khi có nhiều lát nhỏ, tên dài, biến động nhỏ hoặc cần so hai thời kỳ, thanh ngang thường dễ đọc hơn. Một biểu đồ tròn với các giá trị **không cộng thành 100%** hoặc gồm các tỷ lệ có mẫu số khác nhau là không phù hợp.

### 5.1. Stacked bar và 100% stacked bar

Giả sử tháng 10/2026 toàn chuỗi là 1.500 triệu, tháng 11 là 1.650 triệu. Nếu đưa cả hai thành **cột xếp chồng 100%**, chiều cao bằng nhau 100%; người xem chỉ thấy **cơ cấu cửa hàng** mà không nhìn được tổng tăng 10%.

- Dùng **stacked bar giá trị tuyệt đối** khi muốn nhìn cả **tổng tiền** và các phần cấu thành, dù khó so những lớp ở giữa.
- Dùng **100% stacked** khi câu hỏi chỉ là **tỷ trọng cơ cấu** và cần ghi tổng kỳ bên cạnh.
- Nếu cần so chính xác từng cửa hàng qua hai tháng, dùng **grouped bars**, small multiples hoặc bảng chênh lệch.

### 5.2. Cột 3D và biểu tượng hình ảnh

Không nên dùng hiệu ứng **3D** làm cột tiền vì phối cảnh và bề mặt che khuất có thể thay đổi độ cao nhìn thấy. Tương tự, hình người, đồng tiền hoặc sản phẩm phóng to cả **chiều ngang lẫn chiều dọc** có thể tạo **diện tích tăng theo bình phương kích thước**, phóng đại khác biệt giá trị.

Nếu phải dùng hình tròn/bubble để mã hóa số, **diện tích** cần tương ứng với giá trị khi người đọc được hướng dẫn hiểu **diện tích**, không phải bán kính. Ví dụ giá trị **gấp đôi** không đồng nghĩa bán kính cần **gấp đôi**; bán kính gấp đôi tạo diện tích gấp bốn. Cần kiểm tra cấu hình size của công cụ.

### 5.3. Trục kép (dual axis)

Ví dụ muốn vẽ **doanh thu (triệu VND)** và **tỷ lệ hoàn (%)** trên hai trục Y. Một thay đổi của giới hạn trục có thể khiến hai đường trông song hành hoặc giao nhau, tạo cảm giác liên hệ mạnh dù giá trị không hỗ trợ.

Biện pháp:

- Ưu tiên **hai biểu đồ nhỏ cùng trục thời gian** hoặc chuẩn hóa có chú thích nếu thực sự muốn so biến động.
- Nếu vẫn dùng trục kép, gắn nhãn **rõ đơn vị và màu từng trục**, hiển thị giới hạn, không suy quan hệ nhân quả từ sự giao nhau của hai đường.
- Không dùng trục kép chỉ để “tạo câu chuyện” rằng chỉ số A đi cùng B.

## 6. Những bẫy ít rõ: log scale, bin và màu

### 6.1. Trục log

Trục log phù hợp khi dữ liệu **dương** trải trên nhiều bậc độ lớn hoặc cần nhìn biến động nhân. Tuy nhiên khoảng cách bằng nhau trên trục log biểu thị **tỷ lệ nhân bằng nhau**, không phải mức tăng tuyệt đối bằng nhau.

Ví dụ trục có các mốc **10, 100, 1.000** cách đều theo log; khoảng 10→100 tăng 90, còn 100→1.000 tăng 900. Nếu người dùng không biết trục log, họ có thể đọc sai quy mô chênh lệch.

Ghi rõ **“Trục Y: log10”**, giải thích mục đích. Với giá trị 0 hoặc âm, log thông thường **không xác định**; không âm thầm bỏ chúng để biểu đồ trông gọn.

### 6.2. Histogram và cỡ khoảng (bin width)

Cùng một tập đơn hàng có thể trông **một đỉnh** hoặc **nhiều đỉnh** nếu chia khoảng giá trị đơn hàng quá rộng hoặc quá hẹp. Khi người dùng đưa ra kết luận về nhóm khách “giá trị cao”, nên kiểm tra với vài cỡ bin hợp lý, hiển thị **số quan sát** và không đánh đồng trực quan hóa phân bố với một kiểm định thống kê.

Với histogram có các bin **khác độ rộng**, nếu muốn so phân bố bằng **diện tích**, cần dùng mật độ thích hợp; chỉ vẽ độ cao bằng số đếm có thể gây nhầm so sánh. Nên ưu tiên bin bằng độ rộng khi đối tượng chưa quen mật độ.

### 6.3. Chọn màu và thang màu

Màu có tác dụng **phân nhóm, mã hóa cường độ hoặc cảnh báo**, nhưng không được tự tạo thứ bậc giả:

| Nhiệm vụ | Màu phù hợp | Điều nên tránh |
|---|---|---|
| Nhóm danh mục không có thứ tự | Bảng màu phân loại, số màu hạn chế | Nhiều sắc gần nhau khó phân biệt |
| Giá trị tăng dần từ thấp đến cao | Thang màu liên tục có độ sáng tăng/giảm có quy luật | Dải màu cầu vồng tạo ranh giới thị giác không có trong dữ liệu |
| Biến động âm–0–dương | Thang phân kỳ có mốc **0** rõ | Mốc giữa không phải 0 khiến âm/dương bị nhầm |
| Trạng thái lỗi/dữ liệu thiếu | Từ ngữ và biểu tượng kèm màu | Chỉ dùng đỏ/xanh khiến người khó phân biệt màu bỏ sót |

Với heatmap doanh thu, kiểm tra giá trị **min/max**, mốc **0**, hướng của thang màu và các ô **NULL**. Một ô chưa có dữ liệu cần được phân biệt với ô đã chốt có 0 doanh thu. Nếu hai heatmap dùng thang min/max khác nhau, cùng một màu không còn thể hiện cùng mức giá trị; cần dùng **thang chung** khi nhiệm vụ là so trực tiếp hai bản đồ nhiệt.

### 6.4. Tương phản và khả năng tiếp cận

- Bảo đảm độ tương phản chữ và nền đủ tốt để đọc trên màn hình và bản in.
- Không dùng **chỉ màu** để phân biệt hai đường; thêm kiểu nét, nhãn hoặc dấu điểm khi cần.
- Hạn chế quá nhiều màu bão hòa trên cùng trang, chỉ dùng màu nhấn cho khác biệt có nghĩa.
- Dùng nhãn thay thế cho biểu đồ quan trọng để người dùng công nghệ hỗ trợ hoặc người xem bản xuất hiểu được.
- Kiểm tra biểu đồ trên màn hình nhỏ và trong bản in đen trắng; tooltip hover không phải nguồn giải thích duy nhất.

## 7. Trục địa lý và biểu đồ bản đồ: so sánh số tuyệt đối hay tỷ lệ?

Nếu tô màu các tỉnh theo **tổng số đơn hàng**, nơi đông dân hoặc quy mô thị trường lớn thường đậm màu. Điều đó không chứng minh **hiệu suất trên mỗi khách hàng** tốt hơn.

Trước khi dùng choropleth (bản đồ tô vùng), hãy hỏi:

- Người dùng cần nhìn **quy mô tuyệt đối** hay **tỷ lệ trên dân số, số cửa hàng, số khách hoặc thị trường tiềm năng**?
- Mẫu số có cùng định nghĩa và cùng kỳ giữa các vùng không?
- Có vùng diện tích rất lớn nhưng hoạt động nhỏ, khiến phần màu chiếm nhiều sự chú ý không?
- Thiếu dữ liệu phải biểu thị khác số 0?
- Có cách xem bảng/biểu đồ thanh theo vùng cho những người khó nhận diện màu và hình dạng không?

Một bản đồ tô màu theo doanh thu tuyệt đối vẫn có thể đúng **nếu câu hỏi là doanh thu theo địa bàn**, nhưng không được gọi đó là “hiệu quả thị trường” khi không chuẩn hóa theo quy mô. Nếu chỉ cần xếp hạng cửa hàng, thanh ngang thường cho phép đọc giá trị chính xác hơn bản đồ.

## 8. Lựa chọn kỳ và phạm vi có thể bóp méo xu hướng

### 8.1. Chọn điểm bắt đầu có chủ ý

Một biểu đồ chỉ hiển thị 3 tháng tăng gần nhất có thể tạo câu chuyện **“tăng liên tục”** trong khi 12 tháng trước xu hướng giảm. Ngược lại, chọn đúng một tháng nền rất cao có thể khiến tốc độ tăng trưởng hiện tại trông yếu bất thường.

Cần:

1. Hiển thị **phạm vi thời gian đã chọn**.
2. Đặt khoảng quan sát đủ liên quan đến quyết định, ví dụ 12 hoặc 24 tháng để xem xu hướng năm.
3. Có điểm đối chiếu **cùng kỳ năm trước** khi mùa vụ quan trọng.
4. Đánh dấu **tháng chưa hoàn chỉnh**, các sự kiện đột biến và thay đổi định nghĩa chỉ số.
5. Nếu dùng phóng to 3 tháng, giữ khả năng xem chuỗi dài hoặc ghi “phần trích”.

### 8.2. So kỳ không tương đương

Nếu doanh thu từ ngày **01–15/12** được đặt cạnh **toàn bộ tháng 11**, biểu đồ có thể khiến tháng 12 có vẻ sụt giảm vì **tháng 12 chưa đủ ngày**. Không mặc định thêm số ngày còn thiếu bằng 0.

Có thể so **cùng 15 ngày đầu tháng**, cùng số ngày hoạt động hoặc theo baseline có điều chỉnh phù hợp, và ghi rõ **“Kỳ đang chạy – dữ liệu sơ bộ”**.

### 8.3. Cộng dồn và không cộng dồn

**Đường doanh thu tích lũy YTD** gần như luôn không giảm nếu chỉ có doanh thu dương; độ dốc mới gợi ý tốc độ. Không dùng đồ thị YTD tăng lên để khẳng định doanh thu **tháng gần nhất** đã tăng.

Nên bổ sung doanh thu từng kỳ, chênh lệch so kỳ trước hoặc tốc độ tăng trưởng. Với **tồn kho cuối ngày**, không cộng các snapshot qua ngày rồi vẽ như tổng lượng tồn thực tế.

## 9. Bộ lọc, tương tác và tooltip có thể thay đổi câu chuyện

Khi người dùng lọc cửa hàng hoặc nhóm sản phẩm, cả **tập dữ liệu** lẫn **mẫu số** có thể thay đổi. Hai biểu đồ trên cùng trang có thể chịu các bộ lọc khác nhau nếu kết nối tương tác không nhất quán.

### Ví dụ tỷ trọng phụ thuộc filter

Tháng 11 CH01 có 1.320 triệu VND trên tổng ba cửa hàng 1.650 triệu VND, tỷ trọng **80%**. Khi loại CH03, mẫu số còn 1.560 và CH01 chiếm **84,62%** trong **hai cửa hàng được giữ**.

Cả hai con số là phép chia hợp lệ, nhưng cần nhãn:

- **“Tỷ trọng CH01 trong toàn chuỗi: 80,00%”** nếu mẫu số cố định theo chuỗi.
- **“Tỷ trọng CH01 trong các cửa hàng đang chọn: 84,62%”** nếu mẫu số đi theo filter.

**Không làm bộ lọc ẩn hoặc dùng tên nhãn cũ sau khi tập dữ liệu đã thay đổi.**

### Mẫu tooltip hữu ích

~~~text
Cửa hàng: CH02
Kỳ: 01–30/11/2026 (đã chốt)
Chỉ số: Giá trị bán sau chiết khấu
Giá trị: 240,0 triệu VND
Kỳ trước: 200,0 triệu VND (01–31/10/2026)
Chênh: +40,0 triệu VND (+20,00%)
Phạm vi: Các giao dịch đã thanh toán của CH02
Nguồn: POS -> data mart bán hàng
~~~

Tooltip không nên chỉ ghi **“240.000.000”** khi trục dùng triệu VND. Thông tin thiết yếu (kỳ, đơn vị, trạng thái) vẫn cần có cách xem **không cần hover**, nhất là trên điện thoại, bản in hoặc báo cáo xuất PDF.

### Cross-filter và drill-down

Khi chọn CH01 trên một biểu đồ, biểu đồ khác có thể:

- Lọc chỉ CH01.
- Tô sáng CH01 nhưng giữ tổng các cửa hàng khác.
- Không thay đổi nếu không kết nối filter.

Cả ba hành vi đều tồn tại trong các công cụ BI, nhưng người dùng cần hiểu **trang đang thể hiện phạm vi nào**. Hiển thị breadcrumb hoặc chip **“Đang lọc: Cửa hàng CH01”**, có thao tác bỏ lọc rõ ràng.

Trong drill-down từ **toàn chuỗi → cửa hàng → nhóm hàng → sản phẩm**, cần kiểm tra **đúng grain** và tổng tại mỗi cấp. Nếu JOIN nhiều phiên bản danh mục sản phẩm mà không xét thời điểm hiệu lực, biểu đồ drill-down có thể nhân giá trị dù tổng trên trang chính đúng.

## 10. Cẩn trọng với so sánh thống kê và bất định

Biểu đồ đôi khi diễn đạt “hiệu quả tăng” chỉ từ chênh lệch của hai mẫu rất nhỏ.

Ví dụ một nhóm có **1 đơn hoàn trên 5 đơn bán** (20%), nhóm khác có **20 đơn hoàn trên 200 đơn** (10%). Biểu đồ phần trăm cho thấy nhóm đầu **gấp đôi**, nhưng số quan sát rất khác; kết quả của nhóm 5 đơn có thể dao động mạnh khi chỉ thêm một sự kiện.

Khi diễn giải tỷ lệ, nên hiển thị:

- **Tử số và mẫu số**, không chỉ phần trăm.
- **Khoảng tin cậy hoặc khoảng bất định** nếu có phương pháp thống kê phù hợp.
- Cách lấy mẫu, dữ liệu thiếu, độ dài kỳ, tính độc lập và sự khác biệt giữa các nhóm.
- Mốc mục tiêu hoặc mức biến động có ý nghĩa kinh doanh, không chỉ “cao hơn” về số học.

**Thanh lỗi (error bars)** phải có chú thích đó là **độ lệch chuẩn, sai số chuẩn, khoảng tin cậy hay khoảng dự đoán**; các loại này không đồng nghĩa nhau. Nếu các điểm chồng lấn khoảng tin cậy, không thể kết luận đơn giản rằng “khác biệt chắc chắn không có ý nghĩa”; phân tích chênh lệch cần phương pháp phù hợp với thiết kế dữ liệu.

### Tương quan không đồng nghĩa với nhân quả

Một scatter plot có thể cho thấy **chi quảng cáo** và **doanh thu** cùng tăng. Nhưng cả hai có thể đồng biến do mùa vụ, số cửa hàng hoạt động hoặc quy mô khách hàng. Không nên viết “quảng cáo khiến doanh thu tăng” nếu chưa có thiết kế đánh giá nhân quả như thí nghiệm hoặc phân tích kiểm soát các yếu tố khác.

## 11. Ví dụ nâng cao: một biểu đồ tỷ lệ tổng có thể đảo ngược kết luận

Hiện tượng **Simpson's paradox** có thể xảy ra khi tỷ lệ toàn bộ đi ngược chiều với tỷ lệ trong từng nhóm vì **cơ cấu mẫu số khác nhau**.

Giả sử hai chương trình A và B có tỷ lệ chuyển đổi trên website theo thiết bị. Đây là dữ liệu giả định, **không kết luận A/B là thử nghiệm ngẫu nhiên**.

| Chương trình | Thiết bị | Phiên truy cập | Chuyển đổi | Tỷ lệ chuyển đổi |
|---|---|---:|---:|---:|
| A | Mobile | 1.000 | 90 | **9,00%** |
| A | Desktop | 400 | 80 | **20,00%** |
| B | Mobile | 300 | 18 | **6,00%** |
| B | Desktop | 2.000 | 320 | **16,00%** |
| **A toàn bộ** | Mọi thiết bị | **1.400** | **170** | **12,14%** |
| **B toàn bộ** | Mọi thiết bị | **2.300** | **338** | **14,70%** |

**Trong từng loại thiết bị**, A cao hơn B:

- Mobile: A 9% so với B 6%.
- Desktop: A 20% so với B 16%.

**Nhưng ở mức toàn bộ**, B lại có tỷ lệ cao hơn: 338/2.300 ≈ **14,70%**, trong khi A là 170/1.400 ≈ **12,14%**. Lý do không mâu thuẫn: B có phần lớn phiên truy cập ở **Desktop**, phân khúc có tỷ lệ chuyển đổi cao hơn ở cả hai chương trình.

Nếu chỉ vẽ hai cột **12,14%** và **14,70%** rồi ghi “B hiệu quả hơn A ở mọi nhóm”, kết luận sai. Nên thêm biểu đồ phân nhóm theo thiết bị cùng **số phiên truy cập và số chuyển đổi**. Nếu cần so “hiệu quả đã điều chỉnh cơ cấu thiết bị”, phải xác định **một cơ cấu trọng số chuẩn** và cách ước lượng được phê duyệt.

**Không suy ra A gây hiệu quả tốt hơn B** từ các tỷ lệ phân nhóm này nếu phân bổ traffic, nguồn khách hoặc điều kiện truy cập khác nhau. Biểu đồ này trước hết minh họa **rủi ro tổng hợp che giấu cơ cấu**.

## 12. Quy trình rà soát biểu đồ gây hiểu nhầm

Trước khi công bố một visual quan trọng, có thể kiểm tra theo sáu lớp.

### 12.1. Lớp A — Định nghĩa dữ liệu

- Tên KPI, grain, tử số/mẫu số, đơn vị, múi giờ và trạng thái nguồn có rõ không?
- Có dữ liệu thiếu, chưa ánh xạ mã, đơn bị nhân bởi JOIN hoặc thời kỳ chưa chốt không?
- Nếu là tỷ lệ, có thể truy về **tử số/mẫu số** ở cấp đang hiển thị không?
- Nếu là distinct khách/đơn, các cấp tổng hợp có được tính lại thay vì cộng distinct con không?

### 12.2. Lớp B — Cách mã hóa trực quan

- Chiều dài cột có bắt đầu từ 0 và tỷ lệ với giá trị không?
- Trục ngày liên tục hay là chuỗi phân loại? Có khoảng thiếu không?
- Kích thước bubble biểu thị diện tích hay bán kính?
- Thang màu, min/max và mốc 0 có thống nhất?
- Có dùng 3D, trục kép hoặc hiệu ứng trang trí che thông tin không?

### 12.3. Lớp C — So sánh và phạm vi

- Hai kỳ có cùng trạng thái hoàn tất và cùng định nghĩa không?
- So giá trị tuyệt đối hay tỷ lệ? Mẫu số nào?
- Mức thay đổi giữa hai biểu đồ có thể so trực tiếp nếu thang trục khác nhau không?
- Bộ lọc và vùng/nhóm có cùng phạm vi không?
- Nếu so hiệu suất, đã xét cơ cấu người dùng, cửa hàng mới hoặc số ngày hoạt động chưa?

### 12.4. Lớp D — Chú thích, đơn vị và độ mới

- Tiêu đề có nêu đủ câu hỏi và phạm vi không?
- Đơn vị như **triệu VND**, **đơn**, **%** hay **điểm phần trăm** xuất hiện gần số không?
- Dữ liệu có gắn **kỳ, năm, múi giờ, trạng thái chốt, nguồn và mốc cập nhật** không?
- Tooltip, bản in, bản tải và màn hình nhỏ còn giữ được những thông tin bắt buộc không?

### 12.5. Lớp E — Khả năng hiểu và tương tác

- Người xem có xác định được kết luận chính trong vài giây không?
- Màu có ý nghĩa nhất quán, hỗ trợ người khó phân biệt màu không?
- Có thể nhận biết filter đang áp dụng, bỏ filter, drill down và quay lại không?
- Một người không biết SQL có thể giải thích đúng KPI và mức tăng không?

### 12.6. Lớp F — Kết luận ra quyết định

- Biểu đồ chỉ cho thấy **liên hệ/mô tả** hay thật sự hỗ trợ kết luận nhân quả?
- Có kích thước mẫu, biến động ngoại lệ và bối cảnh chiến dịch khi cần không?
- Nhận định có tách **số tiền tuyệt đối**, **tốc độ tăng**, **tỷ trọng** và **phần đóng góp**?
- Có phần “Cần kiểm tra thêm” khi dữ liệu chưa đủ căn cứ?

Một visual **không vượt kiểm tra dữ liệu** thì không nên được “cứu” bằng đổi màu hoặc thêm chú thích. Cần sửa đúng tầng lỗi rồi chạy lại các phép đối soát.

## 13. Thử nghiệm cách người dùng diễn giải biểu đồ

Một thiết kế trông rõ ràng đối với người tạo có thể gây hiểu lầm cho người dùng. Cách xác minh là **đặt nhiệm vụ thực tế rồi quan sát người dùng đọc kết quả**, thay vì hỏi chung “Anh/chị thấy biểu đồ đẹp không?”.

### 13.1. Mục tiêu kiểm thử

Bài thử phải đo được **người dùng rút ra kết luận gì**, không chỉ đo tốc độ nhấp chuột:

1. Đọc đúng **giá trị và đơn vị**.
2. Đọc đúng **kỳ, phạm vi và trạng thái hoàn tất**.
3. Phân biệt **chênh tuyệt đối, tốc độ tăng, tỷ trọng**.
4. Nhận diện **mẫu số và tác động bộ lọc**.
5. Không suy nhân quả hoặc kết luận vượt bằng chứng.
6. Biết cách tìm **nguồn, định nghĩa KPI và thời điểm cập nhật** khi cần.

### 13.2. Chọn người tham gia

Một vòng thử khám phá có thể mời khoảng **5–8 người thuộc các vai trò sử dụng thật** như quản lý cửa hàng, quản lý vùng, chuyên viên phân tích và người chỉ xem báo cáo định kỳ. **Con số 5–8 là quy mô thực hành tham khảo cho kiểm thử định tính**, không bảo đảm phát hiện hết lỗi hoặc là mẫu đại diện thống kê.

Cần chọn người có **trình độ số liệu và bối cảnh công việc khác nhau**; kiểm tra cả người dùng chủ yếu trên điện thoại, người sử dụng bàn phím hoặc công nghệ hỗ trợ nếu thuộc nhóm đối tượng mục tiêu.

Để đánh giá **tỷ lệ lỗi có độ tin cậy thống kê** hoặc so sánh hai thiết kế nghiêm ngặt, cần xác định kích thước mẫu và phương pháp phân tích phù hợp; không suy rộng từ 6 người rằng “90% toàn bộ người dùng sẽ hiểu đúng”.

### 13.3. Bộ nhiệm vụ không dẫn dắt

Có thể sử dụng bộ dữ liệu ba cửa hàng tại mục 2 và đưa cho người tham gia một dashboard đang thử nghiệm. Đặt câu hỏi bằng ngôn ngữ nghiệp vụ, không gợi trước đáp án:

| Mã nhiệm vụ | Lời hỏi trung tính | Đáp án cần nhận ra |
|---|---|---|
| T1 | “Doanh thu toàn chuỗi tháng 11 là bao nhiêu, đơn vị gì?” | **1.650 triệu VND** |
| T2 | “Cửa hàng nào có tốc độ tăng trưởng nhanh nhất từ tháng 10 sang 11?” | **CH02, +20%** |
| T3 | “Cửa hàng nào đóng góp nhiều tiền nhất vào mức tăng toàn chuỗi?” | **CH01, +120 triệu VND** |
| T4 | “Cửa hàng nào giảm và giảm bao nhiêu?” | **CH03, −10 triệu VND, −10%** |
| T5 | “Kỳ đang hiển thị và phạm vi so sánh là gì?” | **Tháng 10 và 11/2026, cùng ba cửa hàng, các kỳ hoàn chỉnh** |
| T6 | “Nếu loại CH03 khỏi phạm vi, tỷ trọng CH01 trong các cửa hàng còn lại là bao nhiêu?” | **1.320/1.560 ≈ 84,62%** |
| T7 | “Biểu đồ cho biết chắc điều gì gây tăng trưởng không?” | **Không; cần kiểm tra nguyên nhân ngoài tổng doanh thu** |
| T8 | “Bạn sẽ tìm ở đâu định nghĩa chỉ số và thời điểm cập nhật?” | Khu vực/tooltip metadata có thể truy cập, không suy từ giờ mở trang |

Ở T5, nếu giao diện cho phép bộ lọc động, phải kiểm tra **người tham gia đang nhìn đúng tập ba cửa hàng và đủ kỳ** trước khi chấm đáp án. Nếu thiết kế A và B có cùng dữ liệu, dùng câu hỏi tương đương và giữ điều kiện kiểm thử nhất quán.

**Không hỏi:** “Biểu đồ này rõ ràng hơn khi bắt đầu trục từ 0, đúng không?” Câu hỏi đã gợi câu trả lời và có thể che vấn đề diễn giải thật.

### 13.4. Quy trình quan sát

1. **Đặt bối cảnh:** người tham gia đang chuẩn bị họp để giải thích kết quả tháng 11.
2. **Cho thực hiện độc lập:** yêu cầu đọc dashboard và giải thích theo cách họ hiểu, không hướng dẫn vào đúng biểu đồ.
3. **Ghi nhận hành vi:** nhầm đơn vị, bỏ qua filter, đọc trục, nhầm phần trăm/triệu, tìm chú thích ở đâu.
4. **Hỏi cách họ đi đến kết luận:** “Bạn dựa trên phần nào của biểu đồ?” thay vì thông báo “bạn sai”.
5. **Ghi đáp án và độ tự tin:** người trả lời đúng vì đoán vẫn khác người đọc đúng và giải thích được.
6. **Hỏi thông tin còn thiếu:** kỳ, nguồn, dữ liệu đã chốt hay chưa, khả năng drill-down.
7. **Sửa một hoặc một nhóm lỗi:** thay cách mã hóa hoặc chú thích, rồi thử lại với nhiệm vụ tương đương; tránh học thuộc đáp án từ vòng trước.

Nên ghi **phiên bản prototype, tập dữ liệu, filter mặc định và thiết bị**. Nếu cùng một người thực hiện cả hai thiết kế, thứ tự A/B cần được cân bằng hoặc giải thích khả năng **hiệu ứng học**.

### 13.5. Chỉ số đánh giá sau thử nghiệm

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| **Task accuracy** | Tỷ lệ nhiệm vụ có đáp án đúng theo tiêu chí được ghi trước | Người dùng có đọc đúng không |
| **Critical misunderstanding** | Số lần sai khiến quyết định đảo chiều, ví dụ nhầm CH02 đóng góp tiền lớn nhất | Rủi ro ra quyết định |
| **Completion time** | Thời gian hoàn thành tác vụ, xem cùng độ chính xác | Phản hồi nhanh nhưng sai không phải thành công |
| **Confidence** | Mức tự tin tự đánh giá, ví dụ 1–5 | Nhận biết người dùng sai nhưng quá tự tin |
| **Filter awareness** | Có nhận ra kỳ/cửa hàng đang lọc không | Tránh đổi mẫu số mà không biết |
| **Metadata discoverability** | Có tìm được định nghĩa KPI/nguồn/mốc cập nhật không | Khả năng kiểm chứng |
| **Accessibility observations** | Bàn phím, tương phản, nhãn và bản xuất có dùng được không | Đảm bảo người dùng mục tiêu tiếp cận |

Ví dụ một nhóm đặt tiêu chí thử nghiệm **không có lỗi diễn giải nghiêm trọng ở các nhiệm vụ T1–T4** và phần lớn người tham gia trả lời đúng T5–T8. Đây là **ngưỡng mục tiêu nội bộ minh họa**, cần được chủ báo cáo thống nhất theo rủi ro nghiệp vụ; một số người trả lời đúng không chứng minh thiết kế đã đạt cho mọi người dùng.

### 13.6. Ghi lại lỗi theo nguyên nhân thay vì chỉ “sai”

Một bảng log mẫu:

| Quan sát | Lỗi suy diễn | Nguyên nhân khả dĩ | Điều chỉnh đề xuất |
|---|---|---|---|
| Người dùng nói CH02 tăng nhiều tiền nhất | Nhầm % tăng với triệu VND tăng | Chỉ có biểu đồ MoM% | Bổ sung thanh chênh tuyệt đối + nhãn đơn vị |
| Người dùng đọc CH01 tăng 60% | Phóng đại biến động | Biểu đồ cột cắt trục ở 1.000 | Trục 0 hoặc dot plot; ghi +10% |
| Người dùng nói CH01 chiếm 80% sau khi bỏ CH03 | Nhầm mẫu số sau filter | Tiêu đề “% doanh thu” chung chung | Nhãn “% các cửa hàng đang chọn”, hiển thị phạm vi |
| Người dùng nghĩ dữ liệu cập nhật đến 09:00 | Nhầm viewed_at với nguồn | Dùng đồng hồ trình duyệt | Hiển thị coverage và refresh từ metadata |
| Người dùng không phân biệt hai đường | Không tiếp cận bằng màu | Chỉ dùng hai màu tương tự | Thêm nhãn, nét khác, tăng tương phản |

**Từ quan sát đến thay đổi:** đừng chỉ ghi “nhiều người nhầm”; cần ghi **nhầm ở đâu, lỗi có thể đảo quyết định không, giả thuyết nguyên nhân là gì và phương án sửa nào sẽ được kiểm tra lại**.

## 14. So sánh hai bản thiết kế: trước và sau

Ví dụ cần trình bày thay đổi doanh thu của CH01 và CH02.

### Phiên bản A — Dễ gây hiểu nhầm

~~~text
TIÊU ĐỀ: Cửa hàng tăng trưởng mạnh

Cột doanh thu CH01:
  Tháng 10: 1.200
  Tháng 11: 1.320
  Trục Y bắt đầu tại 1.000

Cột doanh thu CH02:
  Tháng 10: 200
  Tháng 11: 240
  Trục Y từ 0 đến 250

Không ghi đơn vị; hai biểu đồ dùng thang Y khác nhau.
Nhãn kết luận: "CH01 tăng vọt; CH02 đóng góp thấp."
~~~

Vấn đề:

- Trục CH01 bị cắt, khiến mức tăng 10% trông lớn hơn thật.
- Hai biểu đồ có giới hạn khác nhau, không thể so **độ cao hình ảnh** giữa chúng.
- Không có đơn vị hoặc kỳ đủ năm.
- “Đóng góp thấp” chưa nói là **tốc độ** hay **số tiền**.
- Không rõ kỳ đã chốt hoặc dữ liệu đến từ đâu.

### Phiên bản B — Rõ nghĩa hơn

~~~text
DOANH THU SAU CHIẾT KHẤU (triệu VND)
Tháng 10/2026 -> Tháng 11/2026 · Đã chốt

Cửa hàng | T10  | T11  | Chênh     | MoM
CH01     | 1200 | 1320 | +120      | +10,00%
CH02     |  200 |  240 |  +40      | +20,00%
CH03     |  100 |   90 |  -10      | -10,00%
Tổng     | 1500 | 1650 | +150      | +10,00%

Biểu đồ 1: Thanh có mốc 0 so doanh thu T10 và T11.
Biểu đồ 2: Thanh có dấu so chênh triệu VND.
Biểu đồ 3: MoM% có nhãn, nếu nhiệm vụ cần so tốc độ.

Nguồn: POS -> data mart bán hàng.
Ngày nghiệp vụ: Asia/Ho_Chi_Minh.
~~~

Bản B không bắt buộc phải có đủ ba biểu đồ trên một trang; có thể chọn hai biểu đồ và một bảng tùy tác vụ. Điểm cốt lõi là **đơn vị, mốc so sánh, thang đo và định nghĩa của từng kết luận đều được nêu rõ**.

Nếu người dùng trong thử nghiệm vẫn nhầm CH02 là đơn vị đóng góp tiền lớn nhất, hãy xem lại **tiêu đề, thứ tự biểu đồ, nhãn chênh và mức độ nổi bật**, không chỉ thêm chú thích ở cuối trang.

## 15. Áp dụng vào Excel, Power BI, Tableau và Looker

### Excel

- Kiểm tra kiểu dữ liệu và số đã tổng hợp chính xác trước khi chọn biểu đồ; đảm bảo cột tháng được sắp theo **năm–tháng**, không theo chuỗi ký tự.
- Với biểu đồ cột, kiểm tra **giới hạn tối thiểu của trục giá trị**, tránh để trục bị đặt khác 0 do thiết lập thủ công mà không có lý do.
- Nếu tạo waterfall hoặc thanh tăng/giảm, dùng giá trị **chênh triệu VND**, không nhầm với tỷ lệ phần trăm.
- Ghi **đơn vị trong tiêu đề và trục**, gắn mốc dữ liệu, kỳ và nguồn vào sheet “Thông tin báo cáo”.
- Thử bằng cách xuất PDF/ảnh, kiểm tra chú thích và con số không bị cắt hoặc đổi font/kích thước khó đọc.

### Power BI

- Phân biệt measure **tổng doanh thu**, **MoM%**, **chênh tuyệt đối** và **tỷ trọng**, đồng thời kiểm tra ngữ nghĩa của mẫu số dưới **filter context**.
- Khi visual có **cross-filter/cross-highlight**, quan sát cách tổng và tỷ trọng đổi; gắn nhãn phạm vi đang chọn nếu cần.
- Sử dụng tooltip để giải thích kỳ, công thức và mẫu số; giữ đơn vị và trạng thái dữ liệu trong phần luôn nhìn thấy.
- Kiểm tra định dạng trục Y, thứ tự tháng, màu âm/dương, giới hạn visual và cách chúng hiển thị trên điện thoại.
- Với dữ liệu Import hoặc DirectQuery, đưa **mốc nguồn đã bao phủ** và **lần refresh thành công** từ metadata, không dùng giờ mở trang.

### Tableau

- Kiểm tra trường ngày đang ở dạng **liên tục hay rời rạc**, và cách biểu đồ xử lý tháng thiếu.
- Khi dùng **table calculation** cho tỷ lệ phần trăm của tổng hoặc so kỳ trước, xác minh **partitioning và addressing**: bộ lọc hoặc cấp drill-down có thể thay đổi mẫu số.
- Nếu đặt hai trục trên cùng đồ thị, không suy rằng hai đường cùng biến động chỉ vì thang được chỉnh cho giao nhau.
- Kiểm tra tooltip, legend, màu và hành vi filter/highlight trong dashboard; thử bản in và màn hình nhỏ.
- Phân biệt nguồn live/extract và mốc dữ liệu được chốt.

### Looker

- Quản trị tên, định nghĩa, đơn vị và grain của **measure** ở lớp semantic để nhiều dashboard không tự tính khác nhau.
- Với tỷ lệ, dùng tử số và mẫu số đúng theo phạm vi; phân biệt tỷ lệ trong nhóm đang lọc và tỷ lệ toàn chuỗi.
- Kiểm tra **JOIN cardinality**, nhất là khi dimension có lịch sử, để không nhân doanh thu hoặc số khách.
- Xem thời điểm cache hoặc bảng tổng hợp được cập nhật có khớp mốc nguồn và kỳ báo cáo không.
- Cho người dùng biết bộ lọc, đơn vị và nguồn khi tải bảng hoặc xuất báo cáo.

**Không công cụ nào tự bảo đảm người xem hiểu đúng.** Một biểu đồ đúng dữ liệu vẫn cần được kiểm thử với người dùng thật; logic KPI và metadata phải được quản trị đồng nhất giữa công cụ.

## 16. Biểu mẫu kiểm tra và nghiệm thu visual

Có thể dùng mẫu sau cho từng biểu đồ quan trọng:

| Trường ghi nhận | Câu hỏi/giá trị cần điền |
|---|---|
| Visual ID / phiên bản | Biểu đồ nào, trong dashboard nào, bản nào? |
| Quyết định người dùng | Người xem cần so sánh, giám sát hay điều tra điều gì? |
| Câu hỏi hiển thị | “Cửa hàng nào đóng góp lớn nhất vào mức tăng?” |
| KPI và grain | Doanh thu sau chiết khấu; một dòng bán, tổng theo cửa hàng–tháng |
| Nguồn và phạm vi | POS → mart; ba cửa hàng, giao dịch đã thanh toán |
| Kỳ và trạng thái | 10–11/2026; hai tháng đã chốt, giờ Việt Nam |
| Đơn vị/mẫu số | Triệu VND cho chênh; % với mẫu số tháng trước |
| Biểu đồ/trục | Thanh ngang, trục 0, thứ tự xếp theo chênh |
| Filter | Mặc định toàn chuỗi; hiển thị trạng thái chọn cửa hàng |
| Nguy cơ hiểu sai | Nhầm CH02 nhanh nhất với CH01 đóng góp tiền lớn nhất |
| Kiểm tra dữ liệu | Tổng 1.500 → 1.650; thay đổi +150; không nhân JOIN |
| Thử người dùng | T2/T3 đúng chưa, ai nhầm, tốn thời gian bao lâu |
| Điều chỉnh và quyết định | Nhãn/biểu đồ sửa gì, kết quả thử lại, ai phê duyệt |

**Chất lượng visual là điều kiện nghiệm thu BI**, không phải bước trang trí sau khi viết SQL. Khi có rủi ro người dùng ra quyết định sai từ biểu đồ, cần ưu tiên sửa biểu đồ đó ngay cả khi giao diện đang “đẹp” theo đánh giá chủ quan.

### Kiểm tra trước khi phát hành

| Nhóm | Điều kiện tối thiểu |
|---|---|
| Độ đúng số | Giá trị từng nhóm và grand total đối soát nguồn, giữ đúng grain |
| Độ đúng tỷ lệ | Trục, kích thước, đơn vị, thang log, màu và thứ tự không bóp méo ý nghĩa |
| Kỳ và ngữ cảnh | Có năm, kỳ chốt/sơ bộ, nguồn, tiền tệ, refresh/coverage theo yêu cầu |
| Khả năng đọc | Người dùng nhận đúng tốc độ tăng, chênh tiền và mẫu số |
| Tương tác | Bộ lọc, highlight, drill-down và tooltip nhất quán, có cách bỏ lọc |
| Khả năng tiếp cận | Không chỉ dựa vào màu, đủ tương phản, hoạt động trên thiết bị mục tiêu |
| Diễn giải | Không khẳng định nguyên nhân khi chỉ có tương quan |
| Bản xuất | PDF/Excel/ảnh giữ đơn vị, kỳ, nguồn và chú thích thiết yếu |

## 17. Những sai lầm thường gặp

| Sai lầm | Kết luận sai dễ xuất hiện | Cách khắc phục |
|---|---|---|
| Cắt trục cột ở giá trị gần dữ liệu | Mức tăng 10% trông thành tăng rất mạnh | Trục 0 hoặc chọn mã hóa khác, ghi chênh rõ |
| Dùng hai trục Y tùy ý | Hai chỉ số nhìn như có quan hệ chặt | Tách visual hoặc ghi giới hạn và đơn vị rõ |
| Chỉ hiển thị % tăng | CH02 bị hiểu là đóng góp tiền lớn nhất | Hiển thị đồng thời chênh tuyệt đối và tỷ lệ |
| Gọi 2 điểm phần trăm là 2% | Sai quy mô biến động tỷ lệ | Phân biệt pp với tăng tương đối |
| Dùng 100% stacked để nói tổng tăng | Mất quy mô doanh thu thật | Kèm tổng hoặc chuyển sang stacked tuyệt đối |
| Pie quá nhiều lát hoặc tỷ lệ khác mẫu số | Phần/tổng không còn so được | Thanh ngang, bảng và mẫu số chung |
| Bubble tăng bán kính theo giá trị | Diện tích phóng đại khác biệt | Mã hóa kích thước theo diện tích khi phù hợp |
| Kỳ một phần được vẽ cạnh kỳ đủ | Tưởng doanh thu giảm | Gắn nhãn kỳ đang chạy, so tương đương |
| Tháng thiếu dữ liệu được điền 0 | Sinh đáy giả trên đường xu hướng | Phân biệt NULL và 0 đã xác nhận |
| Biểu đồ có filter ngầm | Mẫu số đổi nhưng nhãn giữ nguyên | Hiển thị phạm vi và nhãn mẫu số động |
| Dùng màu đỏ/xanh làm tín hiệu duy nhất | Người dùng khó phân biệt hoặc bản in mất nghĩa | Chữ, nhãn, biểu tượng và màu nhất quán |
| Kết luận “X gây Y” từ scatter | Nhầm tương quan với nhân quả | Ghi giới hạn và đề xuất kiểm chứng |
| Chỉ hỏi “biểu đồ đẹp không?” khi nghiệm thu | Không phát hiện lỗi đọc số/ra quyết định | Test nhiệm vụ có đáp án và ghi lỗi diễn giải |
| Lưu số liệu mới nhưng không đổi metadata | Người xem không biết báo cáo đã điều chỉnh | Version, mốc nguồn và lý do cập nhật |

## 18. Bài tập thực hành

### Bài 1 — Phát hiện phóng đại do trục

Doanh thu CH01 tháng 10 là **1.200 triệu VND**, tháng 11 là **1.320 triệu VND**. Một biểu đồ cột lấy trục Y từ 1.000 đến 1.350.

1. Tính chênh tuyệt đối và tăng trưởng MoM thật.
2. Tính phần cột nhìn thấy nếu đo từ mốc 1.000.
3. Giải thích vì sao chiều cao phần cột có thể gợi ra mức chênh 60% và cách sửa biểu đồ.
4. Trình bày khi nào một đồ thị đường dùng trục thu hẹp có thể chấp nhận được.

### Bài 2 — So đóng góp và tốc độ

Dùng bộ dữ liệu ba cửa hàng ở mục 2.

1. Cửa hàng nào tăng nhanh nhất theo %?
2. Cửa hàng nào đóng góp nhiều tiền nhất vào tổng tăng?
3. Tính tổng chênh và tỷ lệ tăng toàn chuỗi.
4. Tính tỷ lệ đóng góp vào chênh ròng của CH01, CH02 và CH03. Giải thích vì sao một tỷ lệ đóng góp có thể âm.

### Bài 3 — Lựa chọn biểu đồ phù hợp

Chọn loại biểu đồ và nêu cảnh báo quan trọng cho từng tình huống:

1. So doanh thu của 12 nhóm sản phẩm có tên dài.
2. Theo dõi doanh thu theo từng tháng trong 24 tháng, có một tháng chưa nhận dữ liệu.
3. So tỷ trọng ba cửa hàng trong tháng 10 và tháng 11, đồng thời cần nhìn tổng tiền.
4. Xem phân bố giá trị của 2.000 đơn hàng.
5. Xem mức đóng góp của từng cửa hàng vào thay đổi doanh thu toàn chuỗi.

### Bài 4 — Phân biệt hai mẫu số

Tháng 11 CH01 có **1.320 triệu VND**, CH02 **240 triệu** và CH03 **90 triệu**.

1. Tính tỷ trọng CH01 trên toàn bộ ba cửa hàng.
2. Nếu filter chỉ giữ CH01 và CH02, tính tỷ trọng CH01 trong **tập đang chọn**.
3. Viết hai nhãn không gây hiểu nhầm cho hai trường hợp.
4. Giải thích vì sao một thẻ “% doanh thu” không đổi nhãn sau filter là rủi ro.

### Bài 5 — Đọc Simpson's paradox

Dùng bảng A/B theo thiết bị ở mục 11.

1. Tính tỷ lệ chuyển đổi cho A và B trong Mobile và Desktop.
2. Tính tỷ lệ toàn bộ cho mỗi chương trình.
3. Giải thích vì sao A cao hơn trong từng nhóm nhưng thấp hơn khi tổng hợp.
4. Đề xuất cách vẽ để người quản lý nhìn thấy **cả tỷ lệ và mẫu số**, rồi nêu vì sao không thể suy nhân quả.

### Bài 6 — Thiết kế và thực hiện thử nghiệm người dùng

Một dashboard có ba biểu đồ: doanh thu, MoM% và tỷ trọng. Sau khi thử với sáu người thuộc các vai trò khác nhau, **bốn người nói CH02 đóng góp tăng trưởng tuyệt đối lớn nhất** dù CH01 mới đúng.

1. Xác định lỗi diễn giải trọng yếu.
2. Đề xuất ít nhất hai thay đổi trực quan hoặc chú thích.
3. Viết hai nhiệm vụ trung tính để thử bản sửa.
4. Nêu hai chỉ số kiểm tra ngoài mức “thích/không thích” biểu đồ.
5. Giải thích vì sao không thể từ sáu người kết luận một tỷ lệ chính xác cho toàn bộ người dùng.

### Gợi ý tự đối chiếu

- **Bài 1:** Chênh thật **+120 triệu VND**; MoM **+10%**. Phần cột từ mốc 1.000 là 200 và 320, tỷ lệ chiều cao nhìn thấy 320/200 = 1,6, gợi **+60%**. Sửa bằng trục 0 hoặc dot plot/chênh có ghi rõ; đường có thể dùng trục thu hẹp nếu nhãn, thang và ngữ cảnh đều minh bạch.
- **Bài 2:** CH02 có tốc độ lớn nhất **+20%**; CH01 đóng góp tiền lớn nhất **+120 triệu**. Tổng tăng **+150 triệu VND**, toàn chuỗi **+10%**. Đóng góp CH01 **80%**, CH02 **26,67%**, CH03 **−6,67%**; phần âm phản ánh cửa hàng đó làm giảm tăng trưởng ròng.
- **Bài 3:** (1) Thanh ngang có trục 0; (2) đường theo ngày/tháng liên tục, đánh dấu **thiếu dữ liệu**, không nối tháng thiếu như 0; (3) stacked tuyệt đối kèm tỷ trọng hoặc biểu đồ tỷ trọng riêng có tổng tiền; (4) histogram với cỡ bin hợp lý; (5) waterfall hoặc thanh chênh có dấu để đối soát tổng. Tránh 3D, trục kép tùy tiện và màu khó đọc.
- **Bài 4:** Tỷ trọng CH01 trên ba cửa hàng **1.320/1.650 = 80,00%**. Trên hai cửa hàng còn lại **1.320/1.560 ≈ 84,62%**. Nhãn nên phân biệt **“% toàn chuỗi”** và **“% các cửa hàng đang chọn”**; filter thay mẫu số, không chỉ thay hình ảnh.
- **Bài 5:** A Mobile **9%**, Desktop **20%**, toàn bộ **170/1.400 ≈ 12,14%**; B Mobile **6%**, Desktop **16%**, toàn bộ **338/2.300 ≈ 14,70%**. B có nhiều phiên Desktop, nơi tỷ lệ nền cao. Nên dùng grouped bars theo thiết bị, đặt nhãn cả **chuyển đổi/phiên truy cập**, cùng thẻ tổng có chú thích cơ cấu; dữ liệu quan sát chưa chứng minh nguyên nhân.
- **Bài 6:** Người thử nhầm **tốc độ tăng** của CH02 với **mức tiền đóng góp** lớn nhất. Có thể bổ sung thanh chênh triệu VND xếp theo giá trị, nhãn rõ MoM% so với chênh tuyệt đối, đưa hai khái niệm gần nhau và làm nổi bật phạm vi. Nhiệm vụ ví dụ: “Cửa hàng nào có chênh doanh thu lớn nhất, bằng bao nhiêu?” và “Cửa hàng nào tăng nhanh nhất theo phần trăm?”. Theo dõi **độ đúng nhiệm vụ** và **lỗi diễn giải nghiêm trọng**, thêm thời gian/độ tự tin nếu cần. Sáu người là kiểm thử khám phá, chưa đủ để suy tỷ lệ dân số đáng tin.

**Ghi nhớ:** Một visual BI đáng tin phải vượt qua ba bước: **số liệu đúng, cách vẽ trung thực và người dùng diễn giải đúng**. Hãy kiểm tra trục, đơn vị, kỳ, mẫu số, hiệu ứng filter, loại biểu đồ, màu và cách thể hiện dữ liệu thiếu. Sau đó kiểm tra bằng **nhiệm vụ thực tế**, ghi câu trả lời sai và sửa nguyên nhân chứ không chỉ tăng tính trang trí. Khi người dùng phân biệt được **tốc độ tăng, mức đóng góp, tỷ trọng, nguồn và mức chắc chắn của kết luận**, dashboard mới thực sự hỗ trợ quyết định kinh doanh.
