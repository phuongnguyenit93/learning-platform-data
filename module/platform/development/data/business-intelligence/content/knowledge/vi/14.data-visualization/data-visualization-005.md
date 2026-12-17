# Thiết lập thang đo, trục, đơn vị và mốc tham chiếu trung thực

> **Chương:** Trực quan hóa  
> **Phạm vi:** Business Intelligence (BI) phục vụ quyết định kinh doanh: chuẩn hóa chỉ số, xây dựng mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu, tổ chức cập nhật báo cáo trong Excel, Power BI, Tableau hoặc Looker.

Một biểu đồ có thể dùng **dữ liệu đúng và công thức đúng** nhưng vẫn khiến người đọc đưa ra kết luận sai. Khi hai cửa hàng đạt doanh thu 980 và 1.020 triệu VND, nếu cột biểu đồ bắt đầu từ 950 thay vì 0, cột thứ hai sẽ nhìn cao hơn cột thứ nhất hơn hai lần. Trong khi đó, doanh thu thực tế chỉ cao hơn khoảng **4,08%**. Vấn đề không phải “biểu đồ có sai số” mà là **cách mã hóa số thành độ dài, vị trí và phạm vi trục đã làm người xem phóng đại khác biệt**.

Thiết lập thang đo, trục, đơn vị và mốc tham chiếu trung thực nghĩa là: **mỗi khoảng cách trên đồ thị có ý nghĩa rõ, đơn vị có thể đối chiếu, điểm gốc phù hợp với loại biểu đồ, và đường mục tiêu/chuẩn so sánh cùng định nghĩa với số đang đo**. Người xem phải biết mình đang so sánh **giá trị tuyệt đối**, **mức chênh lệch**, **tốc độ thay đổi** hay **tỷ lệ**, thay vì suy ra từ hình dạng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn trục số, trục thời gian, thang tuyến tính hoặc thang log phù hợp với **câu hỏi và đặc tính dữ liệu**.
2. Giải thích vì sao biểu đồ cột/thanh mô tả độ lớn thường cần **mốc 0**, còn biểu đồ đường có thể dùng khoảng trục hẹp khi mục đích là phân tích biến động.
3. Đặt **đơn vị, dấu phân cách, tiền tệ, phần trăm, điểm phần trăm và mốc thời gian** nhất quán.
4. Thiết kế **mốc tham chiếu** như kế hoạch, ngưỡng, số kỳ trước, trung bình và đường 0 mà không trộn dữ liệu khác phạm vi.
5. Tránh sai lệch do hai trục Y, trục không đều, thay đổi thang khi lọc, điểm thiếu và nhóm có quy mô khác nhau.
6. Viết đặc tả biểu đồ, triển khai trong Excel, Power BI, Tableau, Looker và kiểm thử kết quả bằng dữ liệu có đáp án độc lập.

## 2. Đọc biểu đồ như một phép mã hóa dữ liệu

Mỗi biểu đồ nên có một **hợp đồng hiển thị**: giá trị nào được đưa lên trục, mỗi điểm đại diện cho đơn vị nào và người xem phải diễn giải khoảng cách ra sao.

| Thành phần | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| **Dấu biểu diễn (mark)** | Độ dài thanh, vị trí điểm, diện tích hay màu biểu thị điều gì? | Chiều dài thanh = doanh thu thực tế |
| **Trục danh mục** | Một nhãn là cửa hàng, tháng hay nhóm sản phẩm? | CH-A, CH-B, CH-C, CH-D |
| **Trục số** | Một khoảng bằng nhau có nghĩa là chênh lệch tuyệt đối bằng nhau hay tỷ số bằng nhau? | Tuyến tính: +100 triệu VND ở mọi vị trí |
| **Miền trục (domain)** | Trục bắt đầu/kết thúc ở đâu, có giấu dữ liệu ngoài khoảng không? | 0–1.200 triệu VND |
| **Đơn vị** | VND, triệu VND, đơn hàng, %, điểm phần trăm hay chỉ số? | “Doanh thu (triệu VND)” |
| **Mốc tham chiếu** | Đường ngang có nghĩa là 0, kế hoạch, SLA hay giá trị trung bình? | Kế hoạch 1.000 triệu VND/cửa hàng |
| **Mức hạt** | Một điểm là một ngày, tháng, giao dịch hay tổng theo đơn vị? | Một điểm / cửa hàng / tháng / snapshot |
| **Bộ lọc và mốc dữ liệu** | Người xem có so hai biểu đồ với cùng kỳ, phạm vi, phiên bản không? | Tháng 11/2026, snapshot đã chốt |

**Quy tắc:** nếu người đọc không thể nói thành câu “trục này đo …, bằng đơn vị …, trong phạm vi …, từ mốc …”, thiết kế chưa đủ rõ để ra quyết định.

### 2.1. Tách ba câu hỏi kinh doanh khác nhau

Với doanh thu cửa hàng:

- **Độ lớn:** “CH-B tạo ra bao nhiêu doanh thu?” → cột/thanh có mốc 0, đơn vị tiền.
- **Chênh lệch so kế hoạch:** “CH-B vượt kế hoạch bao nhiêu?” → thanh lệch hai phía của **đường 0**, đơn vị tiền hoặc phần trăm so mục tiêu.
- **Xu hướng:** “Doanh thu tăng giảm qua thời gian thế nào?” → biểu đồ đường theo tháng; khoảng trục phục vụ việc thấy biến động và ghi rõ mốc.

Không nên bắt một biểu đồ duy nhất làm cả ba việc bằng cách tùy tiện phóng to trục.

## 3. Trục bắt đầu từ 0: quan trọng nhất với cột và thanh biểu diễn độ lớn

Trong biểu đồ thanh/cột, **độ dài** của hình là tín hiệu chính. Khi vẽ một thanh từ đáy lên một giá trị, người xem thường so **chiều dài các thanh** như so tỷ lệ giữa giá trị.

Giả sử báo cáo doanh thu thuần **tháng 11/2026**, đơn vị **triệu VND**, cho hai cửa hàng:

| Cửa hàng | Doanh thu |
|---|---:|
| CH-A | 980 |
| CH-B | 1.020 |

Chênh lệch thật:

\[
1020-980=40\ \text{triệu VND}
\]

\[
\frac{1020-980}{980}\times100\%\approx 4,08\%
\]

### 3.1. Nếu trục cột bắt đầu tại 950

Chiều cao phần thanh nhìn thấy được (tính từ mốc 950):

- CH-A: \(980-950=30\) đơn vị chiều cao.
- CH-B: \(1020-950=70\) đơn vị chiều cao.
- Tỷ số chiều cao nhìn thấy: \(70/30\approx2,33\), trong khi tỷ số doanh thu thật chỉ \(1020/980\approx1,04\).

Người xem có thể tưởng CH-B gần như **gấp đôi** CH-A, dù chênh lệch thực tế chỉ khoảng **4,08%**. Khi nội dung muốn cho biết **độ lớn tuyệt đối**, đây là thiết kế dễ gây hiểu lầm.

### 3.2. Hai cách trực quan trung thực

**Cách A — So độ lớn thực tế:** dùng biểu đồ thanh với trục **0 đến 1.200 triệu VND**, khoảng chia đều và nhãn giá trị 980/1.020. Chênh lệch nhìn nhỏ tương ứng với tỷ lệ thật.

**Cách B — Nhấn vào chênh lệch:** thay đại lượng trên trục bằng **doanh thu − kế hoạch**, sử dụng thanh lệch quanh **0 triệu VND**, ghi nhãn “Chênh lệch so kế hoạch”. Lúc đó thanh biểu diễn **một đại lượng khác có ý nghĩa** chứ không phải cắt đáy thanh doanh thu gốc.

Không có nguyên tắc bắt tất cả biểu đồ phải mở đầu ở 0. Nhưng với **độ dài hoặc diện tích biểu thị chính giá trị tuyệt đối**, mốc 0 thường cần được giữ. Nếu buộc phải cắt trục do mục đích chuyên biệt, cần nêu rõ đó là đoạn phóng đại, tránh dùng nó làm biểu đồ cột mặc định cho người xem không chuyên.

## 4. Biểu đồ đường: có thể phóng trục nhưng phải công bố phạm vi

Khác với thanh, biểu đồ đường thường giúp đọc **vị trí các điểm và hình dạng thay đổi** theo một trục thời gian có thứ tự. Khi giá trị biến động trong khoảng hẹp, trục Y có thể không cần 0 để làm rõ sự khác biệt nhỏ — **nếu ghi rõ miền và không diễn giải độ dốc như mức tăng trưởng khổng lồ**.

**Ví dụ độc lập:** Doanh thu kênh X theo tháng, đơn vị triệu VND:

| Tháng 2026 | 01 | 02 | 03 | 04 | 05 | 06 |
|---|---:|---:|---:|---:|---:|---:|
| Doanh thu | 98 | 101 | 99 | 103 | 105 | 104 |

- Nếu cần **tổng quan độ lớn**, trục 0–110 triệu VND cho thấy các tháng khá gần nhau.
- Nếu cần **kiểm tra dao động**, trục **95–110 triệu VND** giúp nhìn rõ mức tăng giảm nhỏ, với tiêu đề phụ như “Trục Y phóng khoảng 95–110 triệu VND”.
- Từ tháng 01 tới tháng 06 tăng \(104-98=6\) triệu VND, tương đương \(6/98\approx6,12\%\); **không nên mô tả “tăng gấp nhiều lần”** chỉ vì đường nhìn dốc.

Để trung thực, cần bảo đảm:

1. Trục Y có **nhãn số đủ để nhận ra khoảng cắt**, nhất là khi không bắt đầu ở 0.
2. Các mốc thời gian cách đều **chỉ khi khoảng thời gian thực sự đều**; nếu tháng thiếu, phải thể hiện thiếu hoặc dùng trục ngày đúng khoảng cách.
3. Độ rộng, chiều cao và tỷ lệ khung của đồ thị không bị điều chỉnh để tạo ấn tượng giả về tốc độ biến động.
4. Nếu có vài điểm rất nhỏ hoặc rất lớn, không âm thầm loại dữ liệu ngoài miền; giải thích cách xử lý ngoại lệ.
5. Khi đặt các biểu đồ con cạnh nhau để so độ biến động, xem xét **dùng cùng thang**, hoặc ghi rất rõ mỗi biểu đồ đang có miền riêng.

**Quy tắc dễ nhớ:** trục Y hẹp có thể thích hợp để **đọc biến động của đường**; trục Y hẹp với **cột độ lớn** rất dễ tạo tỷ lệ chiều dài gây hiểu lầm.

## 5. Xác định đơn vị: tiền, số lượng, phần trăm và điểm phần trăm

Số `1.020` chỉ có nghĩa khi biết đó là **1.020 VND**, **1.020 triệu VND**, **1.020 đơn hàng** hay **1.020%**. Một biểu đồ dùng chung ở nhiều quốc gia cần rõ tiền tệ, đơn vị thời gian và chính sách chuyển đổi.

| Đại lượng | Nhãn trục đề xuất | Ngộ nhận cần tránh |
|---|---|---|
| Doanh thu lưu bằng VND | `Doanh thu (triệu VND)` khi chia 1.000.000 để trình bày | Hiển thị “980” nhưng người đọc tưởng 980 VND |
| Số đơn | `Số đơn (đơn)` | Dùng chữ K không rõ là nghìn đơn hay nghìn VND |
| Tỷ lệ hủy | `Tỷ lệ hủy (%)` | Dữ liệu lưu `0,08` nhưng biểu đồ ghi `0,08%` thay vì `8%` |
| Tỷ lệ đạt kế hoạch | `Đạt kế hoạch (%)` | Nhầm 102% đạt mục tiêu với tăng trưởng 102% |
| Chênh lệch tỷ lệ | `Chênh lệch (điểm phần trăm)` | Viết “tăng 1%” cho mức từ 5% lên 6% |
| Chỉ số chuẩn hóa | `Chỉ số (tháng gốc = 100)` | Cho rằng 110 là 110 triệu VND |
| Thời gian | `Ngày hoàn tất (giờ Việt Nam)` | So ngày UTC với ngày địa phương như cùng kỳ |

### 5.1. Phần trăm khác điểm phần trăm

Nếu tỷ lệ hủy tăng từ **5% lên 6%**:

\[
6\%-5\%=\boxed{+1\ \text{điểm phần trăm}}
\]

\[
\frac{6\%-5\%}{5\%}\times100\%=\boxed{+20\%\ \text{tương đối}}
\]

Hai phát biểu khác nhau: **+1 điểm phần trăm** là chênh lệch tuyệt đối của hai tỷ lệ; **+20%** là thay đổi tương đối so với tỷ lệ gốc. Không ghi “tăng 1%” khi ý là một điểm phần trăm.

### 5.2. Quy đổi đơn vị có kiểm soát

Trong dashboard VND:

- **Lưu số liệu gốc** theo đơn vị chuẩn (ví dụ VND), chỉ định dạng triệu/tỷ tại tầng hiển thị.
- Hiển thị chữ **“triệu VND”** một lần gần trục hoặc trong tiêu đề, nhất quán với tooltip và bảng dữ liệu.
- Nếu hiển thị tiền USD hoặc đơn vị khác, phải có **tỷ giá, ngày tỷ giá, nguồn và quy tắc quy đổi** đã được duyệt; không trộn VND với USD dưới cùng nhãn “Doanh thu”.
- Dùng số chữ số thập phân phù hợp: ví dụ **980 triệu VND** không nên hiển thị **980,000000**; KPI sát ngưỡng có thể cần nhiều chữ số hơn.
- Với ký pháp Việt Nam, nêu rõ dấu chấm thường dùng cho nhóm nghìn và dấu phẩy cho phần thập phân, tránh tệp xuất có định dạng địa phương khác gây hiểu sai.

**Không che chênh lệch quan trọng bằng làm tròn:** hai cửa hàng đều hiện “1,0 tỷ” có thể đang là 980 và 1.020 triệu. Nếu cần so khác biệt, hiện thêm giá trị chi tiết hoặc chênh lệch 40 triệu.

## 6. Trục thời gian và trục danh mục phải có thứ tự hợp lý

### 6.1. Thời gian: khoảng cách, mốc tháng và kỳ thiếu

Nếu biểu đồ dùng ngày liên tục, vị trí X nên tương ứng **khoảng thời gian thực**. Nếu chỉ dùng các tháng rời rạc, một trục tháng dạng danh mục theo thứ tự thời gian có thể phù hợp, nhưng không được sắp theo doanh thu rồi khiến đồ thị trông như xu hướng.

Phải phân biệt:

- **Ngày phát sinh** đơn, ngày **hoàn tất** đơn và ngày **ghi nhận kế toán**; lựa chọn tùy KPI.
- **Ngày địa phương** với thời điểm UTC, nhất là ở ranh giới tháng.
- **Tháng đã chốt** và **tháng đang chạy**; không so tháng đang chạy với tháng đủ ngày nếu chưa chuẩn hóa.
- **Không phát sinh = 0** và **không có dữ liệu/refresh lỗi = NULL**; không tự nối đường về 0 khi dữ liệu bị thiếu.

Nếu tháng 03 bị mất dữ liệu, nối thẳng điểm tháng 02 tới tháng 04 như thể đã có quan sát tháng 03 là không trung thực trừ khi có quy tắc nội suy được ghi rõ. Có thể hiển thị **khoảng trống, nhãn missing hoặc đường nét đứt cho giá trị ước lượng**.

### 6.2. Danh mục: thứ tự phục vụ quyết định

Biểu đồ thanh cửa hàng có thể sắp **theo doanh thu giảm dần** để tìm cửa hàng cao/thấp; nhưng khi so cùng nhóm qua nhiều kỳ, cân nhắc **giữ thứ tự nhất quán** để người xem không phải tìm nhãn ở vị trí mới. Với chiều có thứ tự nghiệp vụ (mức độ ưu tiên, nhóm tuổi), không được sắp tùy ý chỉ vì giá trị số lớn hơn.

Số danh mục quá nhiều nên dùng thanh ngang, nhóm Top N kèm **Others** được tính đúng, hoặc bổ sung bộ lọc. Mục tiêu là đọc nhãn và thấy dữ liệu đầy đủ, không phải nén hàng chục cột đến mức không đọc được.

## 7. Thang tuyến tính, logarit và các kiểu trục khác

### 7.1. Tuyến tính (linear)

Với trục tuyến tính, hai vị trí cách nhau cùng một khoảng hình học biểu thị **cùng một mức chênh lệch tuyệt đối**. Ví dụ khoảng 900–1.000 triệu VND bằng khoảng 1.000–1.100 triệu VND, đều là **100 triệu VND**.

Thang tuyến tính là lựa chọn mặc định phù hợp cho phần lớn báo cáo doanh thu, số lượng, chi phí và tỷ lệ. Khi dùng biểu đồ cột/thanh để so độ lớn, nên đặt mốc 0.

### 7.2. Logarit (log scale)

Trục log giúp xem dữ liệu **trải qua nhiều bậc độ lớn**. Khoảng cách từ 10 đến 100 tương đương khoảng cách từ 100 đến 1.000 trên log cơ số 10 vì cả hai đều **nhân 10 lần**, không phải cùng cộng một lượng.

| Giá trị | Vị trí diễn giải trên log cơ số 10 |
|---|---|
| 10 | \(10^1\) |
| 100 | \(10^2\) |
| 1.000 | \(10^3\) |

**Điều kiện và cảnh báo:**

- Log chuẩn không áp dụng trực tiếp cho **0 hoặc số âm**; không tự thêm 1 vào dữ liệu để “cho chạy” nếu chưa giải thích biến đổi và hệ quả.
- Ghi rõ **“trục log”**, dấu tick 10–100–1.000 hoặc cơ số và đơn vị.
- Không diễn giải khoảng cách bằng mức chênh lệch tuyệt đối trên log; đây là so **tỷ số**.
- Với biểu đồ thanh độ lớn, log có thể phá vỡ trực giác chiều dài từ 0; thường cân nhắc **scatter/đường/điểm** thay cho cột log.
- So ngưỡng tuyệt đối (ví dụ 1.000 đơn) cần đặt đường tham chiếu theo **giá trị gốc** và biến đổi vị trí đúng cùng thang.

Trục log **không** phải cách khắc phục việc hai nhóm có mức gần nhau như 980 và 1.020 triệu. Chỉ dùng khi câu hỏi liên quan tỷ lệ nhân và khoảng dữ liệu phù hợp.

### 7.3. Trục phân nhóm và trục phần trăm

Với biểu đồ **100% stacked bar**, trục 0–100% thể hiện **cơ cấu**, nhưng che **quy mô mẫu/tổng**. Một cửa hàng có 90% đơn đúng giờ trong 10 đơn và một cửa hàng có 90% trong 10.000 đơn sẽ có thanh bằng nhau dù mức ảnh hưởng và độ tin cậy khác nhau. Nên hiển thị số lượng hoặc mẫu số.

Với tỷ lệ phần trăm nói chung, 0–100% có ý nghĩa rõ cho tỷ lệ bị chặn trong khoảng ấy. Tuy nhiên có thể phóng trục đường từ 4% đến 8% nếu mục tiêu là thấy biến động nhỏ, kèm nhãn rõ; không nên dùng trục 4–8% trên **cột tỷ lệ** rồi khiến 8% trông gấp nhiều lần 5% theo chiều dài bị cắt.

## 8. Một hay hai trục Y? Khi nào phải chuẩn hóa

Một biểu đồ hay gặp là doanh thu và tỷ lệ hủy đơn theo tháng:

- Doanh thu đo bằng **triệu VND**.
- Tỷ lệ hủy đo bằng **%**.

Nếu đặt hai thước đo này trên **hai trục Y độc lập**, ta có thể điều chỉnh hai miền trục để hai đường cùng lên hoặc ngược nhau, tạo ấn tượng tương quan mạnh dù dữ liệu không có mối liên hệ được kiểm chứng.

**Ưu tiên:**

1. **Hai biểu đồ xếp dọc dùng chung trục thời gian**, mỗi biểu đồ có một trục Y và đơn vị rõ.
2. Một biểu đồ chính cùng **chú thích giá trị** của KPI phụ, nếu không cần so dạng đường.
3. **Chuẩn hóa thành chỉ số** khi câu hỏi là tốc độ tăng trưởng tương đối chứ không phải số tiền tuyệt đối.
4. Chỉ cân nhắc hai trục Y khi có lý do phân tích rõ, nhãn và đường biểu diễn phân biệt tốt, không che mốc, người dùng được hướng dẫn cách đọc.

### 8.1. Chỉ số hóa cùng mốc: so diễn biến, không so giá trị tuyệt đối

Giả sử **tháng gốc** của hai chỉ số đều có giá trị khác 0. Tạo:

\[
\text{Index}_t=
\frac{\text{Giá trị}_t}{\text{Giá trị tháng gốc}}\times 100
\]

Khi tháng gốc = 100, một điểm 110 nghĩa là **cao hơn 10% so tháng gốc**, không phải 110 triệu VND hay 110 đơn. Nếu tháng gốc bằng 0 hoặc không có dữ liệu, cách chỉ số hóa này **không xác định**; cần phương án khác hoặc loại khỏi so sánh có ghi chú.

Không cộng **doanh thu index** với **tỷ lệ hủy index** thành một tổng. Hai chỉ số chuẩn hóa chỉ để **so hình dạng thay đổi**, không thay thế thước đo gốc.

## 9. Mốc tham chiếu: đường 0, mục tiêu, ngưỡng, trung bình và kỳ trước

Một đường ngang rất dễ tạo cảm giác “chuẩn” dù không đúng. Trước khi thêm mốc, hãy hỏi:

| Loại mốc | Dùng để trả lời | Phải xác minh |
|---|---|---|
| **Đường 0** | Chênh lệch là dương/âm? | Cùng đơn vị với đại lượng chênh lệch; luôn thấy 0 trên biểu đồ lệch |
| **Mục tiêu/kế hoạch** | Đạt mục tiêu chưa? | Mục tiêu có cùng kỳ, cửa hàng, đơn vị, chính sách ghi nhận không? |
| **Ngưỡng cảnh báo/SLA** | Đã vi phạm điều kiện hành động? | Toán tử `>` hay `>=`, mẫu tối thiểu, thời điểm, phiên bản quy tắc |
| **Giá trị kỳ trước** | Đã thay đổi so cùng kỳ? | Kỳ so sánh đủ dài, cùng phạm vi và định nghĩa chỉ số |
| **Trung bình/median** | Giá trị tương đối với phân bố của nhóm? | Thành phần nhóm, cách tính, trọng số, outlier và bộ lọc |
| **Benchmark bên ngoài** | Kết quả có khác chuẩn thị trường? | Nguồn, phương pháp, định nghĩa, đối tượng và thời gian benchmark |

### 9.1. Đường mục tiêu cần đúng hạt

Nếu bốn cửa hàng đều có mục tiêu **1.000 triệu VND/tháng**, một đường ngang 1.000 trên biểu đồ doanh thu từng cửa hàng là hợp lệ.

Nhưng nếu CH-A có mục tiêu 800, CH-B 1.200, CH-C 900 và CH-D 1.100 triệu, **không thể** dùng cùng đường 1.000 rồi gọi là “mục tiêu của mỗi cửa hàng”. Khi mục tiêu thay đổi theo cửa hàng, nên dùng **dấu mục tiêu theo từng cửa hàng** (ví dụ bullet chart), hoặc hiển thị **chênh lệch so mục tiêu** với đường 0.

Nếu mục tiêu được phân bổ theo ngày, phải kiểm tra **số ngày trong kỳ và ngày làm việc**; không tự dùng `mục tiêu tháng/30` cho mọi tháng.

### 9.2. Ngưỡng khác trung bình

**Ngưỡng** là điều kiện nghiệp vụ có thể kích hoạt hành động; **trung bình** là thống kê mô tả. Nếu tỷ lệ hủy trung bình các cửa hàng là 5%, đó không tự động là “mức đạt chuẩn 5%”. Khi vẽ đường benchmark cần nêu:

- Ai phê duyệt? Mục đích so sánh là gì?
- Trung bình tính từ **giá trị các cửa hàng**, hay tính từ **tổng số đơn hủy / tổng số đơn**?
- Benchmark dùng kỳ hiện tại hay lịch sử? Có cập nhật khi người xem lọc?

Với tỷ lệ, **trung bình tỷ lệ nhóm không trọng số** có thể khác tỷ lệ toàn bộ. Nếu mục tiêu là tỷ lệ toàn hệ thống, nên tính lại bằng tổng tử số/tổng mẫu số ở đúng phạm vi.

### 9.3. Đường tham chiếu tĩnh hay động khi lọc?

Một đường “Mục tiêu 1.000 triệu” cố định là dễ hiểu nếu **mọi cửa hàng dùng cùng mục tiêu**. Đường “Trung bình các cửa hàng đang xem” phải được tính lại khi người dùng lọc nhóm (và không vượt quyền). Đường “Trung bình toàn công ty” chỉ phù hợp khi người dùng **có quyền** biết thống kê toàn công ty và nhãn ghi rõ phạm vi.

**Bắt buộc ghi nhãn:** “Mục tiêu tháng 11: 1.000 triệu VND/cửa hàng”, “Trung bình các cửa hàng đang lọc” hoặc “Số kỳ trước” — không đặt ba đường đều tên “Benchmark”.

## 10. Ví dụ xuyên suốt: một bộ số, ba cách kể câu chuyện

**Dữ liệu giả lập độc lập.** Mỗi dòng là **một cửa hàng trong tháng 11/2026** tại **một snapshot đã chốt**. Tất cả là **doanh thu thuần và kế hoạch**, đơn vị **triệu VND**, không gồm dòng trùng, không xét tỷ giá.

| Cửa hàng | Thực tế (triệu VND) | Kế hoạch (triệu VND) | Chênh lệch (triệu VND) | Đạt kế hoạch |
|---|---:|---:|---:|---:|
| CH-A | 980 | 1.000 | −20 | 98% |
| CH-B | 1.020 | 1.000 | +20 | 102% |
| CH-C | 990 | 1.000 | −10 | 99% |
| CH-D | 1.010 | 1.000 | +10 | 101% |
| **Tổng** | **4.000** | **4.000** | **0** | **100%** |

Các tỷ lệ:

\[
\text{Chênh lệch}=\text{Thực tế}-\text{Kế hoạch}
\]

\[
\text{Đạt kế hoạch}=
\frac{\text{Thực tế}}{\text{Kế hoạch}}\times100\%
\quad (\text{khi kế hoạch}>0)
\]

Tổng đạt kế hoạch là **4.000/4.000 = 100%**. Trong trường hợp mục tiêu từng cửa hàng đều bằng nhau, trung bình bốn tỷ lệ cũng bằng 100%; **không được suy rộng** quy tắc này nếu mục tiêu giữa các cửa hàng khác nhau.

### 10.1. Biểu đồ A — So doanh thu tuyệt đối

**Đề xuất thiết kế:** thanh ngang theo CH-A…CH-D, trục **0–1.200 triệu VND** (tuyến tính), nhãn số cuối thanh và đường tham chiếu **1.000 triệu VND/cửa hàng**.

- Câu hỏi được trả lời: **doanh thu thực tế của cửa hàng và mức so với kế hoạch**.
- Người xem thấy bốn cửa hàng có quy mô doanh thu khá gần nhau, phù hợp thực tế.
- Đường mục tiêu chính xác vì trong dữ liệu mẫu mỗi cửa hàng có cùng kế hoạch 1.000.
- Không dùng trục 950–1.050 cho **thanh mô tả doanh thu tuyệt đối**, vì sẽ làm chênh lệch nhỏ trông như chênh lệch nhiều lần.

**Đặc tả có thể bàn giao:**

~~~yaml
chart_id: store_net_revenue_2026_11
business_question: "Doanh thu tháng 11 so với mục tiêu từng cửa hàng?"
grain: "một cửa hàng / tháng / snapshot đã chốt"
measure: net_revenue_million_vnd
dimension: store_id
visual: horizontal_bar
numeric_axis:
  scale: linear
  min: 0
  max: 1200
  unit: "triệu VND"
reference:
  type: target_per_store
  value: 1000
  label: "Kế hoạch: 1.000 triệu VND/cửa hàng"
filters:
  report_month: "2026-11"
  approval_status: "APPROVED"
notes: "Nhãn số hiển thị giá trị gốc; khi đổi kỳ phải đối soát lại mục tiêu."
~~~

YAML này là **mẫu đặc tả minh họa**, không phải cấu hình dùng nguyên văn cho mọi công cụ.

### 10.2. Biểu đồ B — Nhấn chênh lệch với kế hoạch

**Đề xuất:** biểu đồ thanh lệch (*diverging bar*) với trục nằm ngang **−25 đến +25 triệu VND**, đường **0** ở giữa, mỗi cửa hàng có một giá trị:

~~~text
Chênh lệch doanh thu so kế hoạch (triệu VND)
                         âm  |  dương
CH-A: −20   <----------------| 
CH-B: +20                   |---------------->
CH-C: −10          <--------|
CH-D: +10                  |-------->
                             0
~~~

Sơ đồ chữ chỉ diễn đạt **chiều của chênh lệch**; khi triển khai thật, độ dài và tick phải được tạo từ số liệu theo thang tuyến tính đều, không dựa vào số ký tự ở đây.

- Câu hỏi được trả lời: **cửa hàng nào vượt hoặc hụt mục tiêu, bao nhiêu triệu?**
- Mốc **0 bắt buộc hiện rõ** vì phân biệt vượt/hụt.
- Có thể dùng thêm nhãn `−2%, +2%, −1%, +1%` nếu muốn biểu diễn chênh lệch tương đối.
- Không vẽ chênh lệch âm như một thanh bắt đầu từ một mốc dương hoặc dùng màu mà không có dấu âm.

### 10.3. Biểu đồ C — Tỷ lệ đạt kế hoạch

Nếu người xem cần so **hiệu quả tương đối** giữa cửa hàng có mục tiêu khác nhau, dùng thanh hoặc điểm với **đường chuẩn 100%**:

| Cửa hàng | Tỷ lệ đạt kế hoạch | So chuẩn 100% |
|---|---:|---|
| CH-A | 98% | Dưới 2 điểm phần trăm |
| CH-B | 102% | Trên 2 điểm phần trăm |
| CH-C | 99% | Dưới 1 điểm phần trăm |
| CH-D | 101% | Trên 1 điểm phần trăm |

Tỷ lệ đạt kế hoạch **có thể vượt 100%**, vì thực tế có thể vượt mục tiêu. Không tự giới hạn trục trên ở 100% khiến các cửa hàng vượt mục tiêu bị cắt. Để nhấn mức vượt/hụt nhỏ, dùng **điểm/đường hoặc thanh độ lệch quanh chuẩn 100%**, có chú thích thang; nếu dùng thanh độ lớn **98–102%**, nên cân nhắc mốc 0 để tránh phóng đại chiều dài.

### 10.4. Kiểm tra chéo cách diễn giải

Một bản báo cáo trung thực sẽ cho thấy:

- **Quy mô:** bốn cửa hàng gần nhau; CH-B cao hơn CH-A 40 triệu, khoảng 4,08% so với CH-A.
- **Chênh lệch:** CH-B tốt nhất **+20 triệu**; CH-A thấp nhất **−20 triệu**.
- **Tổng:** hệ thống **đạt kế hoạch 100%**, dù hai cửa hàng hụt và hai cửa hàng vượt — tổng không được hiểu là “mọi cửa hàng đều đạt”.

Ba biểu đồ được thiết kế cho ba **câu hỏi**, nhưng phải dùng **cùng snapshot và một định nghĩa doanh thu**. Nếu tổng của chúng không hòa giải được, cần điều tra mô hình dữ liệu/bộ lọc, không điều chỉnh trục để che sai lệch.

## 11. Ví dụ SQL: tạo số đo và mốc tham chiếu từ cùng phạm vi

Giả sử bảng `store_monthly_kpis` đã chuẩn hóa có khóa duy nhất `(snapshot_id, report_month, store_id)`, với các trường `actual_million_vnd`, `target_million_vnd` cùng đơn vị, cùng định nghĩa kỳ. Trước khi dựng biểu đồ, cần kiểm tra đúng **snapshot đã duyệt**, không thiếu cửa hàng và không có bản ghi trùng. SQL dưới đây là ví dụ khái niệm; cú pháp `DATE 'YYYY-MM-DD'`, tham số snapshot có thể khác theo nền tảng.

~~~sql
WITH approved_scope AS (
    SELECT
        store_id,
        actual_million_vnd,
        target_million_vnd
    FROM store_monthly_kpis
    WHERE report_month = DATE '2026-11-01'
      AND snapshot_id = :approved_snapshot_id
),
store_metrics AS (
    SELECT
        store_id,
        actual_million_vnd,
        target_million_vnd,
        actual_million_vnd - target_million_vnd AS variance_million_vnd,
        1.0 * actual_million_vnd
            / NULLIF(target_million_vnd, 0) AS attainment_rate
    FROM approved_scope
)
SELECT *
FROM store_metrics
ORDER BY store_id;
~~~

Trong ví dụ này, `attainment_rate` là **0,98; 1,02; 0,99; 1,01** khi lưu dưới dạng tỷ số và được định dạng thành **98%, 102%, 99%, 101%** trên biểu đồ. Mục tiêu bằng 0 cần định nghĩa cách xử lý riêng, không coi phép chia vô nghĩa là 0%.

**Đối soát dòng tổng** từ chính nguồn đã chọn:

~~~sql
SELECT
    SUM(actual_million_vnd) AS total_actual_million_vnd,
    SUM(target_million_vnd) AS total_target_million_vnd,
    SUM(actual_million_vnd) - SUM(target_million_vnd)
        AS total_variance_million_vnd,
    1.0 * SUM(actual_million_vnd)
        / NULLIF(SUM(target_million_vnd), 0)
        AS total_attainment_rate
FROM store_monthly_kpis
WHERE report_month = DATE '2026-11-01'
  AND snapshot_id = :approved_snapshot_id;
-- 4000; 4000; 0; 1.0
~~~

**Không lấy `AVG(attainment_rate)` để tính tỷ lệ đạt chung** khi các cửa hàng có mục tiêu khác nhau. Tính **tổng thực tế/tổng mục tiêu** trên đúng phạm vi. Một biểu đồ đẹp nhưng tổng hiển thị khác kết quả này là **lỗi dữ liệu hoặc logic**, không phải vấn đề định dạng.

## 12. Thiết lập và kiểm tra trong Excel, Power BI, Tableau, Looker

| Công cụ | Cách thiết lập hợp lý | Kiểm tra quan trọng |
|---|---|---|
| **Excel** | Dùng bảng nguồn có cột thực tế, mục tiêu, chênh lệch và tỷ lệ; định dạng trục số/đơn vị thủ công theo mục đích; thêm đường mục tiêu khi có dữ liệu tham chiếu | Pivot/biểu đồ không tự thay trục 0 khi refresh; nhãn “triệu VND” khớp dữ liệu đã chia đơn vị |
| **Power BI** | Dùng measure trong semantic model, đặt format VND/%; chọn visual phù hợp; kiểm tra phạm vi trục, đường chuẩn/reference, tooltip và slicer | Khi đổi cửa hàng/kỳ, mốc mục tiêu và tổng được tính đúng filter context, RLS không bị vô hiệu |
| **Tableau** | Dùng calculated field được quản trị; kiểm tra miền trục liên tục, đường reference và cách dùng chung/trục riêng trong small multiples | Reference line tính theo toàn bảng hay từng pane? Khi filter, giá trị trung bình/target có biến đổi đúng? |
| **Looker** | Định nghĩa measure/Explore đáng tin; chọn visualization có nhãn trục và reference phù hợp; giữ thống nhất đơn vị, bộ lọc và format | Có dùng cùng measure và đúng aggregation? Khi thêm dimension, JOIN có gây fanout hoặc thay tổng? |

### 12.1. Excel: ví dụ bảng và công thức

Giả sử bảng tháng 11 đặt:

- Cột **A**: `store_id`.
- Cột **B**: `actual_million_vnd`.
- Cột **C**: `target_million_vnd`.
- Cột **D**: `variance_million_vnd`.
- Cột **E**: `attainment_rate`.
- Hàng **2–5**: CH-A…CH-D theo dữ liệu mục 10.

Trong D2:

~~~excel
=B2-C2
~~~

Trong E2:

~~~excel
=IF(C2=0,NA(),B2/C2)
~~~

Sao chép xuống các dòng khác. Định dạng E theo phần trăm. Dòng tổng **không dùng `AVERAGE(E2:E5)` làm tỷ lệ đạt chung**; tính:

~~~excel
=SUM(B2:B5)/SUM(C2:C5)
~~~

Trong tình huống tổng mục tiêu bằng 0, cần kiểm tra trước khi chia. Khi tạo biểu đồ cột doanh thu thực tế, chọn **trục giá trị 0–1.200** theo đơn vị triệu VND; khi tạo biểu đồ chênh lệch, dùng cột D và **trục đối xứng quanh 0**. Đường mục tiêu có thể triển khai bằng **chuỗi dữ liệu mục tiêu** hoặc tính năng đường tham chiếu thích hợp; kiểm tra sau khi làm mới.

### 12.2. Power BI: measure cho thực tế, mục tiêu và chênh lệch

Giả sử bảng `StoreMonth` chỉ chứa **snapshot được chọn đúng** (hoặc có bộ lọc snapshot đáng tin) và hạt một dòng/cửa hàng/tháng; số đo lưu theo **triệu VND**. DAX minh họa:

~~~dax
Actual (million VND) =
    SUM('StoreMonth'[actual_million_vnd])

Target (million VND) =
    SUM('StoreMonth'[target_million_vnd])

Variance (million VND) =
    [Actual (million VND)] - [Target (million VND)]

Attainment % =
    DIVIDE([Actual (million VND)], [Target (million VND)])
~~~

Định dạng measure Attainment thành phần trăm; thực tế và kế hoạch cùng đơn vị tiền. Trên trang doanh thu, **giữ mốc 0 của biểu đồ thanh/cột**; nếu có điều kiện đổi phạm vi, đặt mục tiêu thành **measure trong cùng filter context** thay vì vẽ một đường 1.000 cố định cho kỳ khác.

Thận trọng: nếu bảng có **nhiều snapshot cho cùng cửa hàng/tháng** mà báo cáo không lọc snapshot, `SUM()` sẽ đếm lặp. Đó là lỗi mô hình/bộ lọc, không thể sửa bằng định dạng trục.

### 12.3. Tableau: đường tham chiếu và thang dùng chung

Khi vẽ doanh thu theo cửa hàng:

1. Bảo đảm giá trị là **SUM(actual)** ở hạt cần so sánh, cửa hàng là dimension.
2. Đặt đơn vị trục thành **triệu VND**, tuyến tính; với cột độ lớn, giữ mốc 0.
3. Nếu mục tiêu mỗi cửa hàng khác nhau, dùng **measure mục tiêu** hoặc dấu mốc riêng, không gọi một hằng số là mục tiêu cho mọi cửa hàng.
4. Với reference line kiểu trung bình, xác nhận nó tính **toàn bảng, theo từng pane hay theo nhóm đang lọc**; ba cách khác nhau có thể cho giá trị khác nhau.
5. Khi chia thành nhiều ô nhỏ theo vùng, chọn **thang dùng chung** nếu mục đích là so mức độ lớn giữa các vùng; nếu dùng trục độc lập để thấy dao động, phải cho người xem biết rõ.

### 12.4. Looker: metric trước, trục sau

Trong một Explore/visualization, ưu tiên dùng measure đã được quản lý cho actual, target và variance. Phải xác nhận:

- Mỗi measure được tổng hợp ở **đúng mức hạt**.
- Khi thêm dimension mới, tổng vẫn đối soát, không phát sinh fanout.
- Trục hiển thị **đúng đơn vị**, mốc 0 hoặc mốc mục tiêu theo ý nghĩa visual.
- Reference line tính trên **phạm vi đúng của câu hỏi**, không nhầm tổng hiện tại với toàn công ty.
- Biểu đồ và báo cáo tải xuống có cùng giá trị/định nghĩa và trong **phạm vi quyền** của người xem.

Tên mục cài đặt có thể khác theo phiên bản và loại biểu đồ; yêu cầu ở đây là **kiểm tra miền trục và số liệu sau khi cấu hình**, không phụ thuộc vào một nút giao diện cụ thể.

## 13. Tương tác, so sánh nhiều biểu đồ và khả năng tiếp cận

### 13.1. Trục tự động khi người dùng lọc

Giả sử dashboard hiển thị bốn cửa hàng với miền Y **0–1.200 triệu VND**. Nếu người dùng chỉ chọn CH-A và CH-B, công cụ có thể **tự co miền trục** khi số liệu thay đổi. Điều này có thể hữu ích cho khám phá, nhưng nếu dashboard dùng để **so hai màn hình hoặc hai kỳ**, thay thang liên tục có thể khiến người xem tưởng dữ liệu biến động mạnh.

Giải pháp:

- Với so sánh độ lớn quan trọng, **khóa cùng miền trục phù hợp** cho các đồ thị cạnh nhau hoặc lưu miền trong đặc tả.
- Nếu dùng **auto-scale**, ghi nhãn miền hiện tại và tránh để người dùng tưởng các biểu đồ có cùng thang.
- Đừng khóa trần quá thấp (ví dụ max 1.000 trong khi thực tế 1.020), làm cắt mất cột mới; cần có kiểm tra ngoại lệ, nhãn dữ liệu hoặc tự mở rộng theo chính sách.
- Với dữ liệu phân quyền khác nhau, không dùng dữ liệu ngoài quyền để tính benchmark hiển thị hoặc ngầm suy ra số bị ẩn.

### 13.2. Small multiples và trục chung

Khi xem doanh thu theo bốn vùng bằng bốn biểu đồ nhỏ, cùng độ cao thanh chỉ thể hiện cùng giá trị **nếu bốn trục có cùng thang**. Nếu một vùng có miền 0–100 và vùng khác 0–1.000, hai cột bằng chiều cao **không có nghĩa** hai vùng bằng doanh thu. Ghi rõ trục riêng nếu mục đích là so **hình dạng biến động trong từng vùng**.

### 13.3. Nhãn, màu và tiêu đề đủ thông tin

Một biểu đồ phục vụ quyết định cần có:

- **Tiêu đề nói rõ câu hỏi**: “Doanh thu thuần theo cửa hàng — tháng 11/2026” thay vì “Revenue Chart”.
- **Phụ đề/nhãn**: đơn vị, snapshot/refresh, trạng thái số chốt hay tạm thời.
- **Giá trị và dấu**: nếu chênh lệch âm/dương, hiển thị cả dấu và số; không chỉ màu đỏ/xanh.
- **Đường tham chiếu**: ghi nguồn, ngưỡng, kỳ, đối tượng áp dụng.
- **Tooltip hoặc bảng bổ trợ**: giá trị gốc, mục tiêu, chênh lệch, đơn vị và phạm vi.
- **Khả năng đọc**: độ tương phản, kích thước chữ, nhãn cho màu sắc và bảng dữ liệu thay thế; tránh biểu đồ 3D tạo cảm giác chiều dài/diện tích sai lệch.

Không thay thế **số liệu kiểm chứng** bằng hiệu ứng hình ảnh. Gradient, đổ bóng và phối cảnh 3D có thể làm người xem so sai chiều cao/thể tích. Nếu dùng diện tích hoặc kích thước bong bóng, phải kiểm tra **diện tích** (không phải bán kính) có tỷ lệ tương ứng với giá trị.

## 14. Các lỗi thường gặp và cách sửa

| Sai lầm | Vì sao dễ gây hiểu sai | Cách sửa |
|---|---|---|
| Cột doanh thu dùng trục 950–1.050 | Độ dài thanh phóng đại khác biệt nhỏ | Dùng trục bắt đầu 0; hoặc chuyển hẳn sang biểu đồ **chênh lệch** với mốc 0 |
| Đường xu hướng không bắt đầu 0 nhưng thiếu nhãn miền | Người xem tưởng mức biến động lớn hơn thực tế | Ghi rõ 95–110, số gốc và thay đổi %; thêm khung tổng quan khi cần |
| Trộn “triệu VND” và “tỷ VND” | Sai hệ số 1.000 | Chuẩn hóa đơn vị, kiểm tra nhãn/tooltip/bảng xuất |
| Trục phần trăm ghi 0,05% cho tỷ lệ 0,05 | Sai hệ số 100 | Định dạng 0,05 thành **5%** hoặc hiển thị dạng tỷ số 0,05 có chú thích |
| Ghi từ 5% lên 6% là tăng 1% | Nhầm điểm phần trăm và thay đổi tương đối | Ghi **+1 điểm phần trăm** hoặc **+20% tương đối**, theo mục đích |
| Biểu đồ hai trục Y tùy chỉnh để hai đường cùng dốc | Có thể tạo tương quan thị giác giả | Hai đồ thị dùng chung thời gian, hoặc index hóa có nhãn |
| Mốc 1.000 áp cho cửa hàng có mục tiêu khác | So với kế hoạch sai | Dùng target per store hoặc variance per store |
| Trung bình tỷ lệ nhóm dùng làm tỷ lệ chung | Không tính theo trọng số/mẫu số | Tổng tử số / tổng mẫu số ở cùng phạm vi |
| Trục log không ghi nhãn, hoặc chứa 0/âm | Không thể diễn giải đúng phép nhân và giá trị không xác định | Chọn thang phù hợp, gắn nhãn log, xử lý ngoại lệ minh bạch |
| Tự đổi miền trục giữa các biểu đồ con | So chiều cao giữa nhóm bị sai | Dùng common scale cho so độ lớn, hoặc ghi rõ independent scales |
| Tháng thiếu hiển thị thành 0 | Tạo giảm sâu giả | Hiển thị `Missing`/khoảng trống; quy tắc ước lượng phải được ghi rõ |
| Biểu đồ 100% stacked không có số lượng | Che mẫu nhỏ và quy mô tác động | Bổ sung `n`, tổng lượng hoặc biểu đồ số lượng |
| Cắt bỏ outlier mà không nói | Che rủi ro kinh doanh | Hiển thị điểm bất thường hoặc dùng inset/ghi rõ phạm vi cắt |
| Đường benchmark không khớp quyền/kỳ | So hai phạm vi khác nhau, có thể lộ dữ liệu | Tính reference trên cùng snapshot/kỳ/quyền theo hợp đồng KPI |

## 15. Bộ kiểm thử tiêu chí chấp nhận

Các AC sử dụng dữ liệu giả lập mục 10 hoặc tình huống nêu rõ, nhằm phát hiện lỗi **trình bày gây hiểu lầm** và lỗi **tính KPI**:

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Vẽ cột/thanh doanh thu thực tế của CH-A…CH-D | Trục tuyến tính bắt đầu **0**, giới hạn trên bao phủ **1.020 triệu VND**, nhãn đơn vị là **triệu VND** |
| **AC-02** | Thử đặt min trục doanh thu tuyệt đối thành 950 | Không chấp nhận làm biểu đồ thanh so độ lớn mặc định; đổi về 0 hoặc dùng biểu đồ chênh lệch được gắn nhãn |
| **AC-03** | So CH-A và CH-B trong bộ mẫu | 980 và 1.020 triệu VND; chênh **40 triệu**, CH-B cao hơn CH-A khoảng **4,08%**, không phải 2,33 lần |
| **AC-04** | Vẽ biểu đồ chênh lệch `actual − target` | Có trục **0**, giá trị CH-A **−20**, CH-B **+20**, CH-C **−10**, CH-D **+10** triệu VND |
| **AC-05** | Dùng đường tham chiếu kế hoạch tháng 11 | Đường **1.000 triệu VND/cửa hàng** đúng phạm vi mẫu; không áp sai cho kỳ/cửa hàng có mục tiêu khác |
| **AC-06** | Kiểm tra dòng tổng doanh thu và đạt kế hoạch | Thực tế **4.000**, kế hoạch **4.000** triệu VND, chênh **0**, đạt **100%** |
| **AC-07** | Kiểm tra định dạng `attainment_rate = 1.02` | Hiển thị **102%**, không phải **1,02%**; không cắt phần vượt trên 100% |
| **AC-08** | So tỷ lệ từ 5% lên 6% | Hiển thị **+1 điểm phần trăm** hoặc **+20% tương đối**, không ghi mơ hồ “+1%” |
| **AC-09** | Dùng dữ liệu đường Jan–Jun với thang 95–110 | Biểu đồ ghi rõ **trục Y phóng 95–110 triệu VND**, mốc thời gian đều, thay đổi Jan→Jun là **+6,12%** |
| **AC-10** | Dùng thang log cho bộ 10, 100, 1.000 | Nhãn rõ “log”; khoảng tick tương ứng **nhân 10**; không thêm 0 hoặc số âm lên log chuẩn |
| **AC-11** | Hiển thị bốn biểu đồ con theo vùng và so độ lớn | Cùng miền trục hoặc ghi rõ mỗi miền khác nhau; không so chiều cao như cùng đơn vị nếu thang khác |
| **AC-12** | Giả lập một tháng thiếu dữ liệu sau refresh lỗi | Không tự vẽ thành doanh thu 0; hiển thị missing/lỗi/cutoff theo chính sách |
| **AC-13** | Chọn người dùng chỉ được xem CH-A rồi hiển thị benchmark | Không suy ra doanh thu CH-B/C/D từ tooltip, mẫu số hoặc file xuất khi quyền không cho phép |
| **AC-14** | Đổi kỳ/cửa hàng hoặc thêm snapshot mới | Mục tiêu, đơn vị, trục, KPI và số tổng được tính đúng ngữ cảnh; không nhân đôi snapshot |
| **AC-15** | Chuyển dashboard sang ảnh/PDF và bảng dữ liệu tải xuống | Tiêu đề, trục, đơn vị, kỳ, mục tiêu và giá trị vẫn có thể đối chiếu; không mất dấu âm hoặc chỉ dựa vào màu |

Lưu bằng chứng cho mỗi AC: **tập dữ liệu, snapshot/metric version, bộ lọc, quyền, biểu đồ xuất, miền trục, giá trị KPI mong đợi, thực tế và PASS/FAIL/BLOCKED**. Đừng chỉ kiểm tra SQL trả đúng số; một trục bị cắt cũng là lỗi nghiệm thu **ngữ nghĩa trình bày**.

## 16. Bài tập vận dụng: thiết kế biểu đồ theo dõi đơn hoàn tất

**Dữ liệu thực hành độc lập**, không cộng với bộ doanh thu mục 10. Một nhóm vận hành theo dõi **số đơn hoàn tất theo tuần** trong bốn tuần liên tiếp của một kỳ báo cáo. Mỗi tuần có 7 ngày, dữ liệu đã chốt, một đơn được tính đúng một lần. Mục tiêu là **200 đơn/tuần**.

| Tuần | Số đơn hoàn tất | Mục tiêu |
|---|---:|---:|
| W1 | 180 | 200 |
| W2 | 200 | 200 |
| W3 | 190 | 200 |
| W4 | 210 | 200 |

**Yêu cầu:**

1. Đề xuất **biểu đồ cột** cho quy mô số đơn tuần: đặt đơn vị, miền trục, nhãn và đường mục tiêu. Vì sao không dùng trục 170–220 làm mặc định cho cột?
2. Đề xuất **biểu đồ đường** để đọc biến động tuần: có thể dùng trục Y 170–220 không? Phải ghi chú những gì để không phóng đại biến động?
3. Tính **tổng số đơn**, trung bình mỗi tuần, chênh so mục tiêu từng tuần và tổng kỳ; tính tỷ lệ đạt mục tiêu của cả kỳ.
4. Nếu vẽ một biểu đồ chênh lệch `thực tế − 200`, hãy thiết lập mốc 0 và miền trục đề xuất; tính mỗi giá trị chênh lệch.
5. Tính thay đổi tương đối từ W1 tới W4; phân biệt “tăng đơn” với “tăng điểm phần trăm”.
6. Viết hai tiêu chí chấp nhận: một về **độ trung thực của trục cột**, một về **đường tham chiếu và cách xử lý một tuần bị thiếu dữ liệu**.

### Gợi ý tự đối chiếu

- **Biểu đồ cột:** trục tuyến tính **0–250 đơn**, nhãn “Số đơn hoàn tất (đơn/tuần)”, đường mục tiêu **200 đơn/tuần**. Cột 210 chỉ dài hơn cột 180 theo tỷ lệ khoảng **210/180 ≈ 1,17 lần**, không phóng lên nhiều lần bằng mốc 170.
- **Biểu đồ đường:** có thể dùng khoảng **170–220 đơn** khi cần thấy biến động nhỏ, nếu ghi “Trục Y phóng 170–220 đơn/tuần” và hiển thị nhãn/tick rõ. Không trình bày một đường dốc như bằng chứng tăng trưởng nhiều lần.
- **Tổng thực tế:** 180 + 200 + 190 + 210 = **780 đơn**; tổng mục tiêu = 4 × 200 = **800 đơn**; chênh tổng **−20 đơn**; đạt kế hoạch **780/800 = 97,5%**. Bình quân thực tế **195 đơn/tuần**.
- **Chênh từng tuần:** W1 **−20**, W2 **0**, W3 **−10**, W4 **+10** đơn. Có thể đặt trục chênh lệch **−25 đến +25 đơn**, với mốc **0** ở giữa.
- **W1 → W4:** tăng **30 đơn**, tương đương \((210-180)/180\times100\%\approx16,67\%\). Đây là thay đổi **tương đối của số lượng**, không phải “+16,67 điểm phần trăm”.
- Nếu một tuần thiếu dữ liệu, phải hiển thị **thiếu dữ liệu**, không điền 0 trừ khi nguồn xác nhận thật sự không có đơn. Đường mục tiêu phải cùng đơn vị và kỳ với trục, không tự chuyển thành 200 đơn/ngày.

## 17. Checklist trước khi công bố biểu đồ BI

- [ ] Đã xác định **câu hỏi kinh doanh**, mức hạt và loại đại lượng cần mã hóa?
- [ ] Với thanh/cột mô tả độ lớn, **mốc 0** đã được bảo toàn? Với biểu đồ chênh lệch, **đường 0** rõ ràng?
- [ ] Với đường xu hướng phóng trục, **miền trục, kỳ, thay đổi thật và chú thích** đã đủ để tránh hiểu lầm?
- [ ] Thang tuyến tính/log, tick, thứ tự thời gian và danh mục có đúng ý nghĩa?
- [ ] Đơn vị VND/triệu/tỷ, số đơn, %, điểm phần trăm và định dạng số đã nhất quán ở trục, nhãn, tooltip, xuất file?
- [ ] Trục có chứa toàn bộ giá trị hợp lệ, kể cả outlier, số âm, tỷ lệ vượt 100% khi phù hợp?
- [ ] Nếu dùng hai trục Y, đã cân nhắc hai biểu đồ riêng hoặc index hóa có ghi rõ mốc?
- [ ] Đường mục tiêu/benchmark có đúng **kỳ, đơn vị, phạm vi, quyền và định nghĩa KPI**?
- [ ] Reference line tĩnh/động khi lọc đã được mô tả và kiểm tra?
- [ ] Có xử lý **NULL, mẫu số 0, dữ liệu thiếu và tháng đang chạy** minh bạch?
- [ ] Các small multiples và biểu đồ cạnh nhau có thang chung nếu dùng để so mức độ?
- [ ] Đã kiểm tra **JOIN fanout, trùng snapshot, tỷ lệ tổng theo tử/mẫu** trước khi chỉnh hình?
- [ ] Tiêu đề, nhãn, màu, tương phản, bảng thay thế và ảnh/PDF có thể đọc độc lập?
- [ ] Có dữ liệu thử, đáp án độc lập, AC và bằng chứng kiểm thử sau refresh/thay bộ lọc?

**Ghi nhớ:** Trục là một **khẳng định trực quan về khoảng cách và tỷ lệ**, không chỉ là phần trang trí của biểu đồ. Biểu đồ trung thực dùng **đúng loại thang cho câu hỏi**, **đúng đơn vị cho số đo**, **mốc tham chiếu đúng đối tượng** và **giữ rõ bối cảnh khi phóng đại hoặc lọc**. Khi các quyết định hiển thị này được đặc tả và kiểm thử như KPI, báo cáo Excel, Power BI, Tableau hay Looker mới thực sự giúp người xem so sánh và hành động trên số liệu đáng tin.
