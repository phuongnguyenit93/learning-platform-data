# Phân biệt chỉ số cộng được, bán cộng được và không cộng được

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vì sao cùng một phép cộng có thể hợp lệ với doanh thu nhưng sai với số dư tồn kho, tỷ lệ chuyển đổi hoặc số khách hàng duy nhất.
2. Phân biệt **chỉ số cộng được (additive)**, **bán cộng được (semi-additive)** và **không cộng được (non-additive)** theo từng **chiều phân tích**.
3. Xác định mức hạt dữ liệu, phép tổng hợp và công thức tính lại chỉ số khi đổi bộ lọc hoặc cấp độ thời gian.
4. Thiết kế quy tắc tổng hợp cho báo cáo trong Excel, Power BI, Tableau hoặc Looker và kiểm tra kết quả bằng số liệu mẫu.

## 1. Vì sao BI phải phân loại chỉ số theo khả năng cộng?

Trong hệ thống **Business Intelligence (BI)**, báo cáo phục vụ quyết định kinh doanh thường cho phép người dùng xem từ chi tiết đến tổng hợp: từng đơn hàng, cửa hàng, khu vực, ngày, tháng hay cả công ty. Khi thay đổi cấp độ xem, hệ thống phải biết **nên cộng, chọn giá trị tại một thời điểm, hay tính lại bằng công thức khác**.

Ví dụ:

- Doanh thu thuần của hai cửa hàng có tập giao dịch không trùng nhau có thể cộng để ra doanh thu toàn công ty.
- Số lượng hàng tồn cuối ngày của hai cửa hàng có thể cộng để ra tồn kho toàn công ty **ở cùng thời điểm**. Nhưng cộng tồn kho ngày thứ Hai với tồn kho ngày thứ Ba không tạo thành “tồn kho hai ngày”.
- Hai cửa hàng có tỷ lệ chuyển đổi 10% và 20% không có nghĩa tỷ lệ chuyển đổi chung là 30%, hoặc mặc định là 15%. Phải xem **số phiên chuyển đổi** và **tổng số phiên** của từng cửa hàng.

Phân loại chỉ số là một phần của công việc **chuẩn hóa KPI, lập mô hình dữ liệu, thiết kế báo cáo và kiểm tra số liệu** trong module **BUSINESS_INTELLIGENCE**. Chọn sai phép tổng hợp có thể làm dashboard trông hợp lý nhưng dẫn đến quyết định phân bổ nguồn lực sai.

## 2. Hai khái niệm cần chốt trước: mức hạt và chiều phân tích

**Mức hạt (grain)** cho biết **mỗi dòng dữ liệu đại diện cho điều gì**. Ví dụ: một dòng là một sản phẩm trong một đơn hàng, một đơn hàng hoàn chỉnh, một cửa hàng trong một ngày hoặc một bản chụp tồn kho của một sản phẩm tại một cửa hàng ở cuối ngày.

**Chiều phân tích (dimension)** là cách người dùng nhóm và lọc dữ liệu: thời gian, cửa hàng, vùng, sản phẩm, kênh bán, khách hàng. Câu hỏi “cộng được hay không?” chỉ có ý nghĩa khi chỉ rõ **cộng qua chiều nào, trong phạm vi nào**.

Chẳng hạn, chỉ số “tồn kho cuối ngày” thường cộng được qua chiều cửa hàng và sản phẩm **nếu mỗi đơn vị hàng chỉ nằm trong một nhóm được cộng**, nhưng không cộng được qua chiều thời gian. Cũng một chỉ số ấy có thể hợp lệ ở một trục phân tích và không hợp lệ ở trục khác.

Đối với một đại lượng M và hai nhóm dữ liệu **không chồng lặp** A, B, tính cộng được có nghĩa:

~~~text
M(A hợp B) = M(A) + M(B)
~~~

Điều kiện **không chồng lặp** rất quan trọng. Nếu một đơn hàng xuất hiện nhiều lần vì nối bảng sai, ngay cả phép SUM cho doanh thu vốn cộng được cũng tạo kết quả sai. Một chỉ số có thể bị nhân bản khi nối bảng đơn hàng với nhiều dòng sản phẩm, nhiều sự kiện giao hàng hoặc nhiều mã khuyến mại.

## 3. Ba loại chỉ số

| Loại | Bản chất | Ví dụ | Phép tổng hợp thường dùng |
|---|---|---|---|
| **Cộng được (additive)** | Cộng được qua các chiều áp dụng khi dữ liệu cấu thành không trùng nhau và cùng đơn vị | Doanh thu giao dịch, giá vốn, số lượng hàng bán, lợi nhuận gộp tính bằng tiền | **SUM** theo nhóm và thời gian |
| **Bán cộng được (semi-additive)** | Cộng được qua **một số chiều**, nhưng không cộng được qua ít nhất một chiều quan trọng, thường là thời gian | Tồn kho tại thời điểm chốt, số dư tài khoản, dư nợ, số nhân viên đang có mặt tại ngày chốt | **SUM** qua nhóm cùng thời điểm; **giá trị cuối kỳ/đầu kỳ** hoặc cách tổng hợp thời gian được định nghĩa riêng |
| **Không cộng được (non-additive)** | Phép SUM các giá trị đã tổng hợp không tạo ra KPI đúng ở cấp cao hơn | Tỷ lệ chuyển đổi, biên lợi nhuận %, giá bán trung bình, số khách duy nhất, trung vị | **Tính lại từ dữ liệu cấu thành** hoặc từ tập bản ghi; không SUM KPI đã tính |

**Không phải kiểu dữ liệu quyết định loại chỉ số.** “Số khách duy nhất” là số nguyên nhưng vẫn không cộng được tùy chiều vì một khách có thể nằm trong nhiều nhóm. “Doanh thu” là số tiền nhưng vẫn cần tỷ giá, đơn vị và quy tắc hoàn/hủy thống nhất trước khi cộng.

### 3.1. Chỉ số cộng được: dòng phát sinh trong một kỳ

Chỉ số cộng được thường mô tả **dòng phát sinh (flow)**, ví dụ tổng tiền bán hàng hoặc tổng số đơn hoàn thành trong một khoảng thời gian. Khi các nhóm độc lập, tổng toàn công ty bằng tổng các cửa hàng; doanh thu tháng bằng tổng doanh thu các ngày trong tháng.

Giả sử một cửa hàng bán hai nhóm hàng trong ngày:

| Nhóm hàng | Doanh thu thuần (triệu đồng) | Giá vốn (triệu đồng) | Lợi nhuận gộp (triệu đồng) |
|---|---:|---:|---:|
| X | 24 | 15 | 9 |
| Y | 36 | 27 | 9 |
| **Tổng** | **60** | **42** | **18** |

Trong ví dụ này, doanh thu thuần và giá vốn đã được ghi nhận theo cùng kỳ, cùng loại tiền tệ, cùng quy tắc xử lý hoàn trả. Lợi nhuận gộp bằng doanh thu thuần trừ giá vốn nên cũng cộng được theo các nhóm không trùng.

**Cần lưu ý:**

- “Số đơn” chỉ cộng được khi các nhóm là **phân hoạch không trùng** của các đơn; một đơn có nhiều dòng sản phẩm không được đếm nhiều lần khi tổng qua sản phẩm.
- Giá trị tiền tệ phải cùng đơn vị và quy tắc tỷ giá trước khi cộng. Không trực tiếp cộng 100 USD với 100 VND.
- Lợi nhuận gộp tính bằng tiền **cộng được**, nhưng **biên lợi nhuận gộp tính bằng phần trăm** là KPI khác, không cộng được.
- Một chỉ số tính lũy kế sẵn từ đầu năm không được cộng các giá trị lũy kế từng tháng; cần dùng doanh thu phát sinh của từng tháng hoặc lấy đúng giá trị lũy kế ở mốc cuối.

### 3.2. Chỉ số bán cộng được: trạng thái tại một thời điểm

Chỉ số bán cộng được thường mô tả **tồn tại một thời điểm (stock/snapshot)**: số dư ngân hàng, tồn kho, dư nợ, số nhân viên đang làm việc. Ta có thể cộng những đơn vị độc lập ở **cùng thời điểm chốt**, nhưng không cộng các bản chụp nhiều thời điểm như cộng giao dịch.

Giả sử số lượng hàng tồn cuối ngày như sau (đơn vị: sản phẩm):

| Ngày chốt | Cửa hàng Bắc | Cửa hàng Nam | Tổng tồn cuối ngày |
|---|---:|---:|---:|
| 01/11/2026 | 40 | 70 | **110** |
| 02/11/2026 | 35 | 55 | **90** |

Đúng: tồn kho toàn công ty **cuối ngày 02/11 = 35 + 55 = 90 sản phẩm**.

Sai: **110 + 90 = 200 sản phẩm** và gọi đó là “tồn kho của hai ngày”. Cùng một sản phẩm có thể tồn tại trong cả hai bản chụp, nên cách cộng ấy đếm lặp theo thời gian.

Tùy câu hỏi kinh doanh, có thể dùng các phép tổng hợp thời gian khác nhau:

| Câu hỏi | Cách tính phù hợp | Kết quả từ bảng mẫu |
|---|---|---:|
| Tồn kho **cuối kỳ** là bao nhiêu? | Lấy bản chụp tại ngày chốt cuối kỳ, sau đó cộng các cửa hàng | **90** |
| Tồn kho **đầu kỳ** là bao nhiêu nếu có bản chụp đầu kỳ? | Lấy bản chụp đúng thời điểm bắt đầu kỳ theo định nghĩa | Cần xác định ngày/giờ bắt đầu kỳ |
| Trung bình của **hai bản chụp cuối ngày** là bao nhiêu? | Trung bình các tổng snapshot ở hai mốc, khi cùng thời điểm chốt và cả hai đầy đủ | **(110 + 90) / 2 = 100** |
| Tồn kho thay đổi giữa hai ngày chốt? | Tồn cuối mốc sau − tồn cuối mốc trước | **90 − 110 = −20** |

Giá trị **100** chỉ là trung bình của **hai bản chụp**, không mặc nhiên là tồn kho bình quân theo toàn bộ thời gian nếu hàng nhập/xuất thay đổi giữa các thời điểm. Nếu các bản chụp không cách đều nhau, hoặc KPI đòi hỏi bình quân theo thời gian, phải dùng định nghĩa trung bình có trọng số thời lượng phù hợp.

**Bẫy điển hình:** dashboard chọn cả tháng rồi dùng SUM trên cột tồn kho cuối ngày. Một thiết kế đúng phải chọn **mốc chốt cuối cùng có dữ liệu hợp lệ, đầy đủ** trong kỳ hoặc áp dụng công thức bình quân đã thống nhất. Đừng mặc nhiên lấy bản ghi mới nhất của mỗi cửa hàng tại các ngày khác nhau rồi gộp thành một “tổng tồn kho ngày X”.

Ngoài ra, tồn kho cộng được qua sản phẩm hoặc địa điểm chỉ khi không có nhóm trùng nhau, ví dụ không cộng đồng thời “kho tổng” đã bao gồm các chi nhánh với số tồn riêng của từng chi nhánh.

### 3.3. Chỉ số không cộng được: tỷ lệ, bình quân và tập hợp duy nhất

Một tỷ lệ mô tả **mối quan hệ giữa hai đại lượng**. Để tổng hợp tỷ lệ ở cấp cao hơn, thông thường phải **cộng tử số và mẫu số phù hợp trước rồi mới chia**:

~~~text
Tỷ lệ chung = Tổng tử số / Tổng mẫu số
            = SUM(tử số) / SUM(mẫu số)
~~~

Tỷ lệ chuyển đổi có thể định nghĩa là **số phiên có chuyển đổi / tổng số phiên đủ điều kiện**. Nếu gộp hai nhóm có số phiên khác nhau, tỷ lệ chung là trung bình **có trọng số theo số phiên**, không phải trung bình giản đơn của hai tỷ lệ. Tương tự, biên lợi nhuận gộp chung = tổng lợi nhuận gộp / tổng doanh thu thuần; đơn giá bình quân = tổng doanh thu phù hợp / tổng số lượng bán.

Các chỉ số không cộng được thường gặp:

- **Tỷ lệ phần trăm:** tỷ lệ chuyển đổi, tỷ lệ hoàn đơn, biên lợi nhuận gộp, tỷ lệ lỗi. Phải thống nhất tập tử số/mẫu số; nếu mẫu số bằng 0 hoặc chưa có dữ liệu, báo “không xác định”, không tự gán 0%.
- **Bình quân:** giá bán trung bình theo sản phẩm, doanh thu trung bình trên đơn (AOV). Bình quân chung thường cần **tổng giá trị và số đối tượng đóng góp**, không phải trung bình các bình quân con.
- **Số khách hàng duy nhất (distinct count):** khách xuất hiện ở cả hai ngày hoặc cả hai cửa hàng phải được đếm một lần trong phạm vi tổng. Cần đếm từ mã khách hàng hoặc dùng cấu trúc hợp nhất tập hợp thích hợp, không SUM các số khách duy nhất của nhóm.
- **Trung vị, phân vị (median, percentile):** không thể lấy SUM hoặc trung bình trung vị các nhóm để suy ra trung vị toàn tập trong trường hợp chung; cần dữ liệu phân phối hoặc cấu trúc tổng hợp phù hợp.
- **Tăng trưởng phần trăm:** không cộng tăng trưởng từng giai đoạn. Ví dụ tăng 2% rồi giảm 1% liên tiếp cho hệ số tổng 1,02 × 0,99 = 1,0098, tức **tăng 0,98%**, không phải đúng 1%.

**Lưu ý về ngoại lệ:** số khách duy nhất có thể cộng từ các nhóm **được chứng minh tách biệt hoàn toàn về khách hàng**. Tuy nhiên, khi người dùng tự do lọc chéo ngày, sản phẩm, kênh và vùng, tính tách biệt thường không được bảo đảm; vì vậy cấu hình KPI an toàn là **đếm duy nhất lại trong ngữ cảnh lọc**, không mặc định SUM các số đếm đã tổng hợp.

## 4. Tình huống số liệu: điều gì xảy ra khi chuyển từ ngày/cửa hàng lên toàn công ty?

Giả sử nhóm BI có một bảng tổng hợp bán hàng theo **một cửa hàng trong một ngày**, thuộc doanh nghiệp giả định. Hai cửa hàng **Bắc** và **Nam** là hai nhóm độc lập; đơn hàng và phiên truy cập được phân vào duy nhất một cửa hàng/ngày. Trong bộ dữ liệu **giả định** này, mỗi phiên có chuyển đổi tạo đúng **một đơn thành công**, nên số đơn bằng số phiên chuyển đổi; đây **không phải giả định mặc định của mọi doanh nghiệp**.

Thời gian: **01–02/11/2026**, múi giờ Asia/Ho_Chi_Minh. Doanh thu thuần và giá vốn tính bằng **triệu đồng**, đã cùng phạm vi ghi nhận.

| Ngày | Cửa hàng | Doanh thu thuần | Giá vốn | Đơn thành công | Phiên chuyển đổi | Tổng phiên |
|---|---|---:|---:|---:|---:|---:|
| 01/11 | Bắc | 40 | 28 | 20 | 20 | 200 |
| 01/11 | Nam | 30 | 24 | 10 | 10 | 50 |
| 02/11 | Bắc | 20 | 16 | 10 | 10 | 100 |
| 02/11 | Nam | 60 | 45 | 30 | 30 | 250 |
| **Tổng** | | **150** | **113** | **70** | **70** | **600** |

### 4.1. Tính chỉ số đúng ở cấp dòng

| Ngày / cửa hàng | Lợi nhuận gộp (triệu đồng) | Biên lợi nhuận gộp | Tỷ lệ chuyển đổi | Doanh thu / đơn (triệu đồng) |
|---|---:|---:|---:|---:|
| 01/11 Bắc | 12 | 30,00% | 10,00% | 2,00 |
| 01/11 Nam | 6 | 20,00% | 20,00% | 3,00 |
| 02/11 Bắc | 4 | 20,00% | 10,00% | 2,00 |
| 02/11 Nam | 15 | 25,00% | 12,00% | 2,00 |

Lợi nhuận gộp bằng doanh thu thuần trừ giá vốn; biên lợi nhuận gộp bằng lợi nhuận gộp chia doanh thu thuần; tỷ lệ chuyển đổi bằng phiên chuyển đổi chia tổng phiên; doanh thu trung bình mỗi đơn bằng doanh thu thuần chia số đơn thành công.

### 4.2. Khi xem tổng hai ngày, hai cửa hàng

~~~text
Doanh thu thuần          = 40 + 30 + 20 + 60             = 150 triệu
Giá vốn                  = 28 + 24 + 16 + 45             = 113 triệu
Lợi nhuận gộp            = 150 - 113                     = 37 triệu
Số đơn thành công        = 20 + 10 + 10 + 30             = 70 đơn

Biên lợi nhuận gộp chung = 37 / 150 * 100%               = 24,67%
Tỷ lệ chuyển đổi chung   = 70 / 600 * 100%               = 11,67%
Doanh thu / đơn chung    = 150 / 70                      = 2,14 triệu/đơn
~~~

Nếu lấy trung bình giản đơn bốn giá trị hiển thị:

- Biên gộp trung bình của bốn dòng = (30% + 20% + 20% + 25%) / 4 = **23,75%**, khác **24,67%** thực tế chung.
- Tỷ lệ chuyển đổi trung bình của bốn dòng = (10% + 20% + 10% + 12%) / 4 = **13,00%**, khác **11,67%** thực tế chung.
- Doanh thu/đơn trung bình của bốn dòng = (2 + 3 + 2 + 2) / 4 = **2,25 triệu/đơn**, khác **2,14 triệu/đơn** thực tế chung.

Các giá trị trung bình giản đơn không trả lời câu hỏi “tỷ lệ hoặc bình quân chung là bao nhiêu?” vì bốn nhóm có **mẫu số khác nhau**. Khi gộp nhóm, phải dùng tử số và mẫu số cùng phạm vi, cùng kỳ.

### 4.3. Minh họa số khách duy nhất

Một ví dụ nhỏ khác, độc lập với bảng doanh thu ở trên:

| Ngày | Mã khách có phát sinh mua | Số khách duy nhất của ngày |
|---|---|---:|
| 01/11 | KH01, KH02 | 2 |
| 02/11 | KH02, KH03 | 2 |

Hai số đếm theo ngày cộng lại là **4**, nhưng toàn kỳ chỉ có **3 khách duy nhất** (KH01, KH02, KH03). Khách KH02 xuất hiện trong cả hai ngày. Muốn có KPI “khách duy nhất trong khoảng thời gian đang lọc”, phải đếm theo tập mã khách duy nhất của cả kỳ, không cộng số đã distinct theo ngày.

### 4.4. Ghép với dữ liệu tồn kho

Giả sử cùng doanh nghiệp có bản chụp tồn kho 01/11 và 02/11 ở mục 3.2. Mỗi dòng doanh thu là **một cửa hàng/ngày**, và mỗi dòng tồn kho là **một cửa hàng/cuối ngày**. Nếu nối hai bảng chỉ theo cửa hàng (bỏ qua ngày), mỗi dòng bán hàng có thể lặp theo số bản chụp tồn kho, làm tăng doanh thu giả. Nếu nối theo cửa hàng và ngày nhưng bảng tồn kho có nhiều sản phẩm mỗi ngày, doanh thu cấp cửa hàng/ngày cũng có thể bị nhân bản.

Thiết kế dữ liệu nên giữ **fact doanh thu** và **fact tồn kho snapshot** đúng mức hạt, liên hệ với các dimension dùng chung (ngày, cửa hàng, sản phẩm khi phù hợp). Tính measure trên fact tương ứng, sau đó hiển thị cùng ngữ cảnh lọc mà không vô tình nhân bản bản ghi.

## 5. Cách chọn phép tổng hợp khi xây dựng mô hình dữ liệu

### 5.1. Bắt đầu từ câu hỏi người dùng

Người ra quyết định có thể hỏi:

- “Doanh thu thuần quý này của toàn vùng là bao nhiêu?” → **SUM dòng doanh thu** theo kỳ/vùng phù hợp.
- “Tồn kho còn lại tại ngày 30/11 là bao nhiêu?” → **chọn snapshot ngày 30/11**, sau đó **SUM các kho không trùng**.
- “Biên lợi nhuận của cả vùng là bao nhiêu?” → **SUM lợi nhuận gộp / SUM doanh thu thuần**.
- “Có bao nhiêu khách khác nhau đã mua trong ba tháng?” → **COUNT DISTINCT mã khách** trên cả ba tháng.
- “Giá bán trung bình một sản phẩm của cả vùng là bao nhiêu?” → **SUM doanh thu phù hợp / SUM số lượng sản phẩm**.

### 5.2. Tạo hợp đồng chỉ số (metric contract)

Mỗi KPI nên có từ điển định nghĩa để nhất quán giữa Excel, Power BI, Tableau và Looker:

| Trường | Cần ghi rõ | Ví dụ |
|---|---|---|
| Tên và mục đích | KPI trả lời câu hỏi kinh doanh nào? | Tồn kho cuối kỳ |
| Đơn vị | Tiền tệ, số lượng, %, số ngày... | Sản phẩm |
| Mức hạt nguồn | Một dòng thể hiện điều gì? | Một sản phẩm / một kho / một ngày chốt |
| Loại chỉ số | Additive, semi-additive, non-additive | Semi-additive |
| Chiều cộng hợp lệ | Cộng theo đâu khi nhóm không trùng? | Kho, sản phẩm |
| Quy tắc theo thời gian | SUM, snapshot cuối, bình quân có trọng số, tính lại từ tập dữ liệu... | Snapshot cuối kỳ đủ dữ liệu |
| Ngoại lệ | Thiếu snapshot, số âm, hoàn trả, mẫu số 0... | Không có snapshot thì đánh dấu thiếu, không suy là 0 |
| Chủ sở hữu và lịch cập nhật | Ai phê duyệt công thức? Chốt dữ liệu khi nào? | Quản lý kho, 23:59 mỗi ngày |
| Tiêu chí kiểm thử | Dữ liệu mẫu và kết quả mong đợi | Ngày 02/11: 35 + 55 = 90 |

**Ghi chú về mẫu số:** nếu doanh thu thuần bao gồm một số loại giao dịch nhưng số đơn không bao gồm chúng, KPI doanh thu/đơn có thể sai về ý nghĩa dù phép chia đúng. Cần khớp các tập đối tượng, kỳ và bộ lọc giữa tử số/mẫu số.

### 5.3. Quy tắc thực thi trong công cụ

Trong **Excel/PivotTable**, chọn SUM cho thành phần cộng được; nếu cần biên gộp, hãy tính từ tổng lợi nhuận gộp và tổng doanh thu, không chọn phép **Average** trên cột biên gộp dòng. Khi tổng hợp khách duy nhất, phải dựa trên danh sách mã khách duy nhất, không SUM các Pivot distinct count cấp con.

Trong **Power BI, Tableau hoặc Looker**, ưu tiên định nghĩa measure tại lớp mô hình/ngữ nghĩa, để phép tính thích ứng với bộ lọc và drill-down. Với bảng tổng hợp bán hàng minh họa, các quy tắc SQL sau thể hiện đúng logic:

~~~sql
-- fact_sales_daily có một dòng cho mỗi (sale_date, store_id).
-- Các nhóm đơn/phiên không trùng và dùng cùng phạm vi theo quy ước ví dụ.
SELECT
    SUM(net_revenue_million) AS revenue_million,
    SUM(cost_million) AS cost_million,
    SUM(order_count) AS orders,
    ROUND(
        100.0 * (SUM(net_revenue_million) - SUM(cost_million))
        / NULLIF(SUM(net_revenue_million), 0), 2
    ) AS gross_margin_pct,
    ROUND(
        100.0 * SUM(converted_sessions)
        / NULLIF(SUM(sessions), 0), 2
    ) AS conversion_pct,
    ROUND(
        SUM(net_revenue_million)
        / NULLIF(SUM(order_count), 0), 2
    ) AS revenue_per_order_million
FROM fact_sales_daily
WHERE sale_date BETWEEN DATE '2026-11-01' AND DATE '2026-11-02';
~~~

Hàm NULLIF ở mẫu số tránh phép chia cho 0; kết quả khi mẫu số bằng 0 là NULL, cần hiển thị rõ “không có dữ liệu/không xác định” theo quy ước báo cáo. SQL mẫu chỉ áp dụng nếu nguồn đã thống nhất mức hạt, điều kiện lọc và quan hệ giữa đơn với phiên.

Với tồn kho cuối kỳ, lọc **một ngày snapshot cụ thể** trước khi SUM theo kho:

~~~sql
-- fact_stock_snapshot có một dòng cho mỗi
-- (snapshot_date, store_id, product_id) và không trùng bản ghi.
SELECT
    snapshot_date,
    SUM(end_quantity) AS closing_stock
FROM fact_stock_snapshot
WHERE snapshot_date = DATE '2026-11-02'
GROUP BY snapshot_date;
~~~

Khi người dùng chọn một khoảng ngày, ứng dụng cần xác định **ngày chốt theo quy định** và xác nhận bản chụp đủ đơn vị cần cộng. Không nên thay truy vấn bằng SUM của mọi ngày trong khoảng. Đối với khách duy nhất, cần truy vấn COUNT(DISTINCT customer_id) từ các bản ghi chi tiết hoặc hệ thống tổng hợp tập hợp thích hợp.

## 6. Những lỗi tổng hợp thường gặp và cách nhận ra

| Biểu hiện | Nguyên nhân khả dĩ | Cách kiểm tra hoặc sửa |
|---|---|---|
| Tồn kho quý lớn bất thường, tăng theo số ngày | SUM số tồn cuối mỗi ngày | Dùng snapshot cuối kỳ hoặc định nghĩa bình quân tồn kho |
| Biên gộp chung không khớp báo cáo tài chính | Cộng/trung bình tỷ lệ % theo nhóm | Tính SUM lợi nhuận / SUM doanh thu cùng phạm vi |
| Tổng khách duy nhất theo tháng vượt tổng khách quý | Cộng các nhóm distinct count có khách trùng | Distinct lại trên tập khách toàn quý |
| Doanh thu tăng gấp đôi sau khi nối bảng | Quan hệ nhiều-một sai hoặc nối vào bảng nhiều bản ghi | Kiểm tra grain, khóa nối, đối soát trước/sau join |
| Tỷ lệ thay đổi khi chỉ thêm dimension vào báo cáo | Nhân bản tử số/mẫu số hoặc thay đổi phạm vi lọc | Kiểm tra logic điều kiện đếm và filter context |
| Tồn kho tại ngày chốt quá thấp | Thiếu snapshot của một số kho hoặc lấy mốc khác nhau | Kiểm tra độ đầy đủ và đồng nhất timestamp |
| Tỷ lệ hiện 0% dù không có đơn hay phiên | Mẫu số bằng 0 bị thay bằng 0% | Phân biệt 0% thực tế với tỷ lệ không xác định |
| Tổng tiền sai khi gộp quốc gia | Cộng các đơn vị tiền tệ khác nhau | Quy đổi theo chính sách tỷ giá được phê duyệt |

Một cách kiểm tra hữu ích là đổi giữa **xem chi tiết và xem tổng**:

1. Với chỉ số cộng được, tổng các nhóm không trùng phải khớp tổng khi không chia nhóm.
2. Với chỉ số bán cộng được, tổng theo các đơn vị không trùng phải khớp ở **một ngày chốt**; khi đổi khoảng thời gian, hiển thị phải tuân theo quy tắc kỳ.
3. Với tỷ lệ, tổng phải được tính lại từ tử số/mẫu số; không trông đợi cộng hoặc trung bình các tỷ lệ.
4. Với distinct count, tổng duy nhất của tập hợp phải **không lớn hơn tổng số distinct của các nhóm có thể chồng lặp**, nhưng có thể nhỏ hơn đáng kể.
5. Với bất kỳ loại chỉ số nào, cần đối soát với dữ liệu nguồn, ghi phiên bản công thức và kiểm thử tình huống ngoại lệ.

## 7. Bài thực hành

Một doanh nghiệp giả định có dữ liệu bán hàng **ngày 03/11/2026**:

| Cửa hàng | Doanh thu thuần (triệu đồng) | Giá vốn (triệu đồng) | Đơn thành công | Phiên chuyển đổi | Tổng phiên |
|---|---:|---:|---:|---:|---:|
| Bắc | 16 | 11 | 8 | 8 | 100 |
| Nam | 54 | 39 | 36 | 36 | 200 |

Giả định mỗi phiên chuyển đổi tạo đúng một đơn; hai cửa hàng và phiên/đơn độc lập trong dữ liệu mẫu. Tồn kho cuối ngày **03/11** lần lượt là 25 và 45 sản phẩm; cuối ngày **04/11** lần lượt là 20 và 55 sản phẩm. Các snapshot có cùng cách chốt.

Hãy trả lời trước khi xem phần đối chiếu:

1. Phân loại **doanh thu thuần**, **tồn kho cuối ngày**, **tỷ lệ chuyển đổi** và **khách hàng duy nhất** thành ba nhóm. Chỉ rõ chiều nào có thể cộng, chiều nào không.
2. Tính **doanh thu thuần**, **lợi nhuận gộp**, **biên lợi nhuận gộp** và **tỷ lệ chuyển đổi** toàn công ty ngày 03/11. Vì sao không lấy trung bình tỷ lệ của Bắc và Nam?
3. Tính **tồn kho cuối ngày 04/11** và giải thích vì sao không cộng cả hai ngày. Nếu muốn đo tồn kho bình quân, cần chốt điều gì về các bản chụp?
4. Giả sử ngày 03/11 có khách KH01, KH02, KH03 và ngày 04/11 có KH02, KH04. Hai ngày có bao nhiêu **khách duy nhất**?
5. Đề xuất một quy tắc kiểm tra dữ liệu trước khi đưa dashboard cho trưởng kinh doanh.

### Gợi ý tự đối chiếu

- **Doanh thu thuần** cộng được theo hai cửa hàng và ngày không trùng; **tồn kho cuối ngày** bán cộng được, cộng được theo cửa hàng cùng thời điểm nhưng không cộng theo thời gian; **tỷ lệ chuyển đổi** và **khách hàng duy nhất** nhìn chung không cộng được theo các chiều có thể giao nhau.
- Doanh thu toàn công ty = **16 + 54 = 70 triệu đồng**; giá vốn = **11 + 39 = 50 triệu**; lợi nhuận gộp = **20 triệu**; biên gộp = **20/70 = 28,57%**. Tỷ lệ chuyển đổi = **(8 + 36)/(100 + 200) = 44/300 = 14,67%**. Trung bình giản đơn 8% và 18% bằng 13%, không đúng với tỷ lệ chung vì quy mô phiên khác nhau.
- Tồn kho cuối 04/11 = **20 + 55 = 75 sản phẩm**. Tổng của 03/11 là 70; phép cộng **70 + 75 = 145** không phải tồn kho cuối kỳ. Trung bình hai snapshot bằng **72,5 sản phẩm**, nhưng chỉ được gọi là trung bình hai mốc, chưa chắc là tồn kho bình quân liên tục.
- Khách duy nhất của cả hai ngày gồm KH01, KH02, KH03, KH04: **4 khách**, không phải 3 + 2 = 5.
- Có thể kiểm tra **tổng doanh thu theo cửa hàng bằng doanh thu toàn công ty**, dữ liệu tồn kho có đủ hai cửa hàng tại cùng giờ chốt, hoặc mẫu số của tỷ lệ không bị nhân bản khi nối bảng.

## Ghi nhớ

**Khả năng cộng là đặc tính của một KPI trong mối quan hệ với mức hạt và chiều phân tích.** Chỉ số cộng được thường dùng SUM trên các nhóm độc lập. Chỉ số bán cộng được như tồn kho cần xác định mốc thời gian trước khi cộng qua kho/sản phẩm. Chỉ số không cộng được như tỷ lệ, bình quân, số khách duy nhất phải được tính lại từ thành phần hoặc tập đối tượng đúng phạm vi. Ghi rõ các quy tắc này trong từ điển chỉ số và mô hình dữ liệu là điều kiện để bảng tính và dashboard BI cho kết quả chính xác khi người dùng lọc, nhóm hoặc mở rộng góc nhìn.
