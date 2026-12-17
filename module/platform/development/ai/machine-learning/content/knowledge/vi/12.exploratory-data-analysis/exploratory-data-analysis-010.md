# Ghi nhận giả thuyết từ EDA để kiểm chứng trong thực nghiệm

Trong chương **Khám phá dữ liệu** của học phần **AI_MACHINE_LEARNING**, phân tích khám phá dữ liệu (*exploratory data analysis – EDA*) giúp người học hiểu dữ liệu trước khi xây dựng mô hình: phân phối của từng biến, mối liên hệ giữa các biến, nhóm bất thường, dữ liệu thiếu và những thay đổi theo thời gian. Nhưng một biểu đồ cho thấy hai biến cùng tăng **chưa đủ để kết luận** về nguyên nhân, cũng chưa chứng minh một đặc trưng mới sẽ cải thiện mô hình.

Giá trị quan trọng của EDA là giúp hình thành **giả thuyết có thể kiểm chứng**. Một giả thuyết tốt chuyển quan sát ban đầu thành dự đoán cụ thể, nêu rõ dữ liệu và cách đo, sau đó được kiểm tra bằng một thí nghiệm hoặc một tập dữ liệu độc lập. Cách làm này giúp tránh việc chỉ chọn những kết quả thuận mắt sau khi đã xem dữ liệu.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này kết nối EDA với thiết kế thí nghiệm, kiểm định giả thuyết và đánh giá mô hình.

Sau bài học, bạn có thể:

1. Phân biệt quan sát mô tả, giả thuyết nghiên cứu, dự đoán và kết luận nhân quả.
2. Chuyển một phát hiện từ EDA thành giả thuyết có biến đo, đối tượng, chiều tác động và tiêu chí kiểm chứng.
3. Xác định giả thuyết không, giả thuyết đối, effect size và tiêu chí thực tiễn.
4. Thiết kế phép chia dữ liệu hoặc thí nghiệm để kiểm chứng mà hạn chế rò rỉ và thiên lệch lựa chọn.
5. Nhận diện yếu tố gây nhiễu, kiểm định nhiều lần và hiện tượng “chọn kết quả đẹp”.
6. Ghi nhật ký giả thuyết và báo cáo kết quả kể cả khi giả thuyết không được ủng hộ.
7. Sử dụng Python để minh họa quá trình từ EDA đến kiểm chứng trên dữ liệu phù hợp.

## 1. Từ biểu đồ EDA đến một câu hỏi có thể kiểm chứng

Giả sử nhóm phân tích dữ liệu giao hàng và quan sát thấy:

- Đơn có khoảng cách giao xa thường có tỷ lệ giao trễ cao hơn.
- Đơn tạo vào giờ cao điểm có vẻ trễ nhiều hơn đơn tạo ngoài giờ cao điểm.
- Trong những ngày mưa, thời gian giao trung vị có vẻ dài hơn.

Đây là **quan sát mô tả**. Chúng có thể giúp đặt câu hỏi, nhưng chưa cho biết:

- Chênh lệch có lớn đến mức đáng quan tâm hay không?
- Chênh lệch có ổn định ở các tuần hoặc khu vực khác nhau không?
- Các nhóm có khác nhau về khoảng cách, loại cửa hàng, khối lượng đơn hay không?
- Mối liên hệ có còn khi xem xét những biến khác không?
- Nếu thêm biến này vào mô hình, khả năng dự đoán trên dữ liệu chưa thấy có cải thiện không?
- Nếu thay đổi quy trình vận hành, kết quả có thực sự thay đổi vì chính can thiệp đó không?

Một EDA tốt không dừng ở câu “biểu đồ trông có vẻ khác”. Nó dẫn tới câu hỏi như:

> Trên các đơn đủ điều kiện trong giai đoạn kiểm tra, tỷ lệ giao trễ có cao hơn ở nhóm có khoảng cách dự kiến trên 8 km so với nhóm không quá 8 km không, và chênh lệch có đủ lớn để ảnh hưởng đến quyết định điều phối không?

Câu hỏi này đã xác định sơ bộ **đối tượng**, **hai nhóm so sánh**, **kết quả cần đo** và **ý nghĩa thực tiễn**. Nhóm vẫn cần quy định thời gian, tiêu chí đủ điều kiện, cách xử lý dữ liệu thiếu và ngưỡng chênh lệch đáng quan tâm.

### 1.1. Bốn khái niệm cần phân biệt

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Quan sát (observation)** | Mô tả điều nhìn thấy trong dữ liệu đã xem. | Nhóm đơn trên 8 km có tỷ lệ trễ quan sát cao hơn. |
| **Giả thuyết (hypothesis)** | Phát biểu có thể bị dữ liệu kiểm chứng hoặc bác bỏ. | Trong quần thể đơn đủ điều kiện, tỷ lệ trễ của nhóm trên 8 km cao hơn ít nhất 3 điểm phần trăm. |
| **Dự đoán (prediction)** | Giá trị hoặc kết quả mô hình ước tính cho trường hợp chưa biết. | Mô hình dự đoán đơn mới có xác suất trễ 0,72. |
| **Kết luận nhân quả (causal conclusion)** | Phát biểu về điều gì xảy ra nếu chủ động thay đổi một yếu tố. | Giảm thời gian chuẩn bị ở cửa hàng làm giảm tỷ lệ giao trễ. |

Một quan sát có thể gợi ý giả thuyết; một phép kiểm định có thể đánh giá bằng chứng về mối liên hệ. Nhưng **mối liên hệ không tự động chứng minh nguyên nhân**. Kết luận nhân quả cần thiết kế phù hợp, chẳng hạn thử nghiệm ngẫu nhiên hoặc phương pháp suy luận nhân quả với các giả định được nêu rõ.

### 1.2. Vì sao phải ghi giả thuyết trước khi kiểm chứng?

Khi xem rất nhiều biểu đồ, thử nhiều ngưỡng và tính nhiều chỉ số, gần như chắc chắn sẽ có vài kết quả trông nổi bật chỉ do dao động ngẫu nhiên. Nếu sau đó ta chỉ ghi lại kết quả đẹp nhất, báo cáo sẽ đánh giá quá cao bằng chứng.

Ghi lại giả thuyết **trước khi mở tập kiểm chứng** giúp:

- Xác định câu hỏi đã định kiểm tra là gì.
- Phân biệt giả thuyết đặt trước với ý tưởng nảy sinh sau khi xem kết quả.
- Giảm việc thay ngưỡng, nhóm hoặc chỉ số chỉ để có kết quả mong muốn.
- Giữ lại cả kết quả không ủng hộ giả thuyết.
- Cho phép người khác lặp lại phân tích với cùng quy tắc.

Không phải mọi câu hỏi từ EDA đều phải kiểm định thống kê. Một số phát hiện có thể chỉ dẫn tới kiểm tra chất lượng dữ liệu hoặc tạo feature; điều quan trọng là ghi rõ **mục đích và loại bằng chứng** cần có.

## 2. Viết một giả thuyết có thể kiểm chứng

Một giả thuyết đủ rõ nên trả lời được ít nhất sáu câu hỏi:

1. **Đối tượng:** mẫu nào thuộc phạm vi phân tích?
2. **Biến giải thích hoặc điều kiện so sánh:** biến nào được chia nhóm hoặc thay đổi?
3. **Kết quả:** đại lượng nào sẽ đo?
4. **Chiều dự kiến:** tăng, giảm, khác nhau hay tương đương?
5. **Mức tác động có ý nghĩa:** chênh lệch nhỏ nhất nào đáng quan tâm về nghiệp vụ?
6. **Cách kiểm chứng:** tập dữ liệu, phép đo, mô hình hoặc thiết kế thí nghiệm nào sẽ được sử dụng?

### 2.1. Mẫu câu giả thuyết

**Giả thuyết về khác biệt:**

> Trong quần thể [đối tượng] ở [giai đoạn], [nhóm A] có [kết quả] cao/thấp hơn [nhóm B] ít nhất [mức tác động có ý nghĩa], được đo bằng [định nghĩa chỉ số].

**Giả thuyết về mối liên hệ:**

> Sau khi kiểm soát [các biến đã xác định], [biến X] có mối liên hệ [cùng chiều/ngược chiều] với [kết quả Y] trong [quần thể].

**Giả thuyết về khả năng dự đoán:**

> Thêm [nhóm feature] vào baseline làm cải thiện [metric chính] ít nhất [mức cải thiện định trước] trên [tập validation/test được giữ độc lập], trong khi [metric bảo vệ] không suy giảm quá [ngưỡng].

**Giả thuyết về can thiệp:**

> Với các đơn đủ điều kiện được phân ngẫu nhiên vào hai nhóm, áp dụng [can thiệp] làm thay đổi [kết quả] trung bình so với quy trình hiện tại trong [thời gian thử nghiệm].

Ba dạng đầu có thể liên quan đến phân tích quan sát hoặc dự đoán; dạng cuối hướng tới kiểm tra tác động của một can thiệp. Không dùng cách diễn đạt nhân quả cho một phân tích tương quan đơn thuần.

### 2.2. Giả thuyết không và giả thuyết đối

Trong kiểm định thống kê, ta thường mô tả:

- **Giả thuyết không $H_0$:** không có khác biệt hoặc hiệu ứng theo tiêu chí đang xét.
- **Giả thuyết đối $H_1$:** có khác biệt hoặc hiệu ứng theo chiều/phạm vi đã định.

Ví dụ, gọi $p_{\text{far}}$ là tỷ lệ giao trễ của nhóm khoảng cách trên 8 km, $p_{\text{near}}$ là tỷ lệ của nhóm không quá 8 km:

$$
H_0:p_{\text{far}}-p_{\text{near}}=0,
\qquad
H_1:p_{\text{far}}-p_{\text{near}}>0.
$$

Đây là kiểm định một phía vì câu hỏi đã xác định trước chiều tăng. Nếu nhóm chỉ muốn kiểm tra “có khác nhau hay không” mà không có lý do định trước về chiều, dùng giả thuyết hai phía:

$$
H_0:p_{\text{far}}-p_{\text{near}}=0,
\qquad
H_1:p_{\text{far}}-p_{\text{near}}\ne0.
$$

Không nên nhìn thấy nhóm xa có tỷ lệ cao hơn rồi mới đổi kiểm định hai phía thành một phía để làm kết quả có ý nghĩa. **Chiều kiểm định cần được xác định trước khi xem kết quả xác nhận.**

### 2.3. Định nghĩa effect size trước khi xem p-value

**Effect size** mô tả độ lớn của khác biệt hoặc mối liên hệ. Với hai tỷ lệ:

$$
\Delta p=p_{\text{far}}-p_{\text{near}}.
$$

Nếu tỷ lệ nhóm xa là 0,24 và nhóm gần là 0,19 thì:

$$
\Delta p=0{,}24-0{,}19=0{,}05,
$$

tức chênh lệch **5 điểm phần trăm**. Cách diễn đạt “tăng 5%” có thể mơ hồ: đây là tăng 5 điểm phần trăm, còn mức tăng tương đối là $0,05/0,19\approx26,3\%$.

Một kết quả có p-value nhỏ vẫn có thể có effect size rất nhỏ khi mẫu lớn. Ngược lại, hiệu ứng có vẻ lớn nhưng mẫu nhỏ có thể cho khoảng tin cậy rộng. Vì vậy, báo cáo nên có **effect size, khoảng tin cậy và ý nghĩa thực tiễn**, không chỉ một p-value.

Giả sử nhóm quy định mức tác động tối thiểu đáng quan tâm là $\delta_{\min}=0{,}03$ (3 điểm phần trăm). Kiểm định $H_0:\Delta p=0$ với $H_1:\Delta p>0$ chỉ kiểm tra bằng chứng về **khác biệt dương**, không trực tiếp chứng minh hiệu ứng vượt 3 điểm phần trăm. Muốn đưa ra kết luận mạnh hơn về ngưỡng thực tiễn, cần kiểm tra $H_0:\Delta p\le0{,}03$ so với $H_1:\Delta p>0{,}03$, hoặc đặt tiêu chí khoảng tin cậy phù hợp, chẳng hạn cận dưới của khoảng tin cậy vượt 0,03. **Không được diễn giải p-value của kiểm định bằng 0 là bằng chứng cho ngưỡng 0,03.**

## 3. Ví dụ chuyển phát hiện EDA thành giả thuyết

Giả sử EDA trên dữ liệu đơn giao hàng của các tháng trước cho thấy nhóm có khoảng cách dự kiến lớn thường có tỷ lệ trễ cao hơn. Ta muốn kiểm chứng trên giai đoạn mới, không dùng chính dữ liệu đã khám phá để khẳng định kết quả.

### 3.1. Ghi giả thuyết

| Thành phần | Quy định trước |
| --- | --- |
| Đối tượng | Đơn giao hàng đã hoàn tất, có thời điểm cam kết tại thời điểm xác nhận và thời điểm giao thực tế hợp lệ. |
| Thời điểm dự đoán | Ngay sau khi xác nhận đơn (T0). |
| Nhóm A | Khoảng cách dự kiến tại T0 lớn hơn 8 km. |
| Nhóm B | Khoảng cách dự kiến tại T0 không quá 8 km. |
| Kết quả | Tỷ lệ đơn giao trễ hơn 15 phút so với cam kết tại T0. |
| Giả thuyết | Nhóm A có tỷ lệ trễ cao hơn nhóm B. |
| Effect size quan tâm | Chênh lệch tối thiểu 3 điểm phần trăm, do nhóm nghiệp vụ đặt trước. |
| Kiểm chứng | So sánh trên giai đoạn thời gian giữ riêng; báo cáo chênh lệch tỷ lệ và khoảng tin cậy. |
| Biến cần xem xét | Giờ cao điểm, thời tiết, khu vực lấy hàng, loại cửa hàng và số món. |

**3 điểm phần trăm là ngưỡng minh họa do nhóm giả định chọn**, không phải ngưỡng phổ quát. Trong dự án thật, ngưỡng cần dựa trên chi phí điều phối, năng lực xử lý và lợi ích nếu phát hiện nhóm rủi ro.

### 3.2. Quy tắc tạo kết quả phải cố định

Định nghĩa nhãn:

$$
y=
\begin{cases}
1,&\text{nếu đơn đã giao và }t_{\text{actual}}-t_{\text{promised,T0}}>15\text{ phút},\\
0,&\text{nếu đơn đã giao và }t_{\text{actual}}-t_{\text{promised,T0}}\le15\text{ phút},\\
\text{thiếu},&\text{nếu đơn chưa có kết quả giao hợp lệ.}
\end{cases}
$$

Chỉ đưa vào phép so sánh các đơn có nhãn hợp lệ theo chính sách đã định. Không mặc định đơn hủy hoặc chưa giao là nhãn 0. Nếu thời gian cam kết bị sửa sau T0, vẫn sử dụng giá trị được lưu tại T0 để phản ánh đúng bài toán dự đoán ban đầu.

Khoảng cách cũng phải là giá trị **có sẵn tại T0**. Không dùng quãng đường thực tế sau khi tài xế hoàn tất giao hàng làm feature nếu mô hình cần dự đoán ngay lúc xác nhận.

### 3.3. Bảng kết quả giả định để luyện cách diễn giải

Giả sử trên tập kiểm chứng có:

| Nhóm | Số đơn đủ điều kiện | Số đơn trễ | Tỷ lệ trễ |
| --- | ---: | ---: | ---: |
| Trên 8 km | 500 | 120 | 24% |
| Không quá 8 km | 1.000 | 190 | 19% |

Chênh lệch tỷ lệ:

$$
\widehat{\Delta p}=0{,}24-0{,}19=0{,}05.
$$

Tỷ lệ nhóm xa lớn hơn 5 điểm phần trăm trong **mẫu giả định này**. Tuy nhiên, để kết luận về quần thể, còn phải xét độ bất định thống kê, thiết kế lấy mẫu, tính độc lập của các đơn và yếu tố gây nhiễu. Bảng mô tả không chứng minh khoảng cách xa là nguyên nhân khiến đơn trễ.

Nếu các đơn cùng tài xế, cùng cửa hàng hoặc cùng ngày có phụ thuộc, phép kiểm định giả định các quan sát độc lập có thể đánh giá sai độ bất định. Khi đó có thể cần bootstrap theo cụm, mô hình phân cấp hoặc cách chia/kiểm định phù hợp với cấu trúc dữ liệu.

## 4. Thiết kế kiểm chứng: dùng dữ liệu nào và theo trình tự nào?

Một giả thuyết chỉ có thể được kiểm tra đáng tin khi dữ liệu dùng để xác nhận **không bị lựa chọn dựa trên chính kết quả cần kiểm chứng**.

### 4.1. Phân biệt dữ liệu khám phá và dữ liệu xác nhận

Trong một dự án học máy, có thể tổ chức:

| Tập | Vai trò | Cách sử dụng |
| --- | --- | --- |
| **Train** | Phát triển mô hình và khám phá cấu trúc ban đầu. | EDA, tạo feature, fit preprocessing và model. |
| **Validation** | Kiểm chứng các lựa chọn trong quá trình phát triển. | Chọn feature, siêu tham số, ngưỡng và giả thuyết dự đoán. |
| **Test** | Đánh giá cuối cùng sau khi khóa lựa chọn. | Chỉ dùng khi đã chốt mô hình và kế hoạch đánh giá. |

EDA sâu trên toàn bộ dữ liệu có thể khiến người phân tích vô tình ghi nhớ đặc điểm của test. Khi test đã được xem để tạo giả thuyết hoặc chọn feature, nó không còn là một phép đánh giá cuối độc lập nữa. Nếu đã sử dụng test nhiều lần, cần minh bạch điều đó và cân nhắc một **tập kiểm tra mới**.

Với dữ liệu thời gian, không nên chia ngẫu nhiên một cách máy móc nếu mục tiêu là dự đoán tương lai. Có thể dùng giai đoạn cũ cho train, giai đoạn kế tiếp cho validation và giai đoạn mới nhất cho test. Nhãn cũng phải đủ thời gian hoàn thiện trước khi đưa vào tập tương ứng.

### 4.2. Quy trình kiểm chứng có thể tái tạo

~~~text
EDA tren tap phat trien
          |
   Ghi nhan quan sat
          |
   Dat gia thuyet + metric
          |
   Xac dinh effect size can thiet
          |
   Khoa quy tac va tap kiem chung
          |
   Chay phep phan tich / experiment
          |
   Effect size + confidence interval
          |
   Dien giai theo y nghia thuc tien
          |
   Ghi ket qua, ke ca khong ung ho
~~~

Trước khi chạy, lưu **phiên bản dữ liệu, định nghĩa nhãn, code, cấu hình, cách chia và kế hoạch phân tích**. Nếu một thay đổi được thực hiện sau khi xem kết quả, ghi nó là một giả thuyết mới hoặc phân tích hậu nghiệm (*post hoc*), không sửa ngược kế hoạch ban đầu.

### 4.3. Kiểm tra chất lượng trước khi kiểm định

Một kết quả kiểm định có thể rất chính xác về mặt toán học nhưng vô nghĩa nếu dữ liệu sai. Hãy kiểm tra:

- **Đơn vị và kiểu:** km hay mét, phút hay giây, số hay chuỗi?
- **Khóa và trùng lặp:** một đơn có xuất hiện nhiều lần không?
- **Missingness:** thiếu dữ liệu có tập trung ở nhóm xa hoặc nhóm trễ không?
- **Eligibility:** có đưa đơn hủy hoặc chưa hoàn tất vào mẫu không?
- **Thời điểm:** feature có thực sự tồn tại tại T0 không; nhãn đã hoàn thiện chưa?
- **Đại diện:** các nhóm có đủ số lượng và bao phủ thời gian/khu vực liên quan không?
- **Phụ thuộc:** nhiều đơn có cùng tài xế, cửa hàng hoặc ngày tạo thành cụm không?

Nếu loại bỏ một nhóm bản ghi, phải ghi lý do và số lượng. Không nên liên tục thử nhiều cách lọc rồi chỉ báo cáo cách cho kết quả thuận lợi.

## 5. Kiểm định thống kê: bằng chứng không phải phán quyết tuyệt đối

### 5.1. p-value nói gì và không nói gì?

Trong kiểm định theo giả thuyết không, **p-value** là xác suất (theo mô hình kiểm định và giả định của nó) quan sát được thống kê kiểm định ít nhất cực đoan như giá trị đã thấy, **nếu $H_0$ đúng**.

p-value **không phải**:

- Xác suất $H_0$ đúng.
- Xác suất kết quả chỉ do ngẫu nhiên theo cách diễn giải thông thường.
- Độ lớn của hiệu ứng.
- Bằng chứng nhân quả.
- Bảo đảm kết quả sẽ lặp lại trên dữ liệu mới.

Nếu chọn mức ý nghĩa $\alpha=0{,}05$, ta thường bác bỏ $H_0$ khi p-value nhỏ hơn 0,05 theo kế hoạch kiểm định. Điều đó vẫn không cho biết hiệu ứng có đủ lớn hoặc có ích trong vận hành hay không.

### 5.2. Khoảng tin cậy và effect size

Một khoảng tin cậy 95% cho chênh lệch tỷ lệ biểu diễn một khoảng giá trị tương thích với dữ liệu và phương pháp ước lượng theo quy trình lặp mẫu. Không nên diễn giải rằng sau khi đã tính xong, có 95% xác suất tham số cố định nằm trong khoảng ấy theo định nghĩa frequentist.

Ví dụ báo cáo tốt hơn:

> Chênh lệch tỷ lệ trễ ước lượng là +5 điểm phần trăm; khoảng tin cậy 95% từ +1 đến +9 điểm phần trăm; p-value của kiểm định hai phía là 0,02. Kết quả phù hợp với một khác biệt dương trong mẫu/quần thể được mô hình hóa, nhưng chưa chứng minh khoảng cách gây ra việc giao trễ.

Các con số trong câu trên là **minh họa cách viết**, không phải kết quả tính từ bảng 500/1.000 đơn ở phần 3.3.

### 5.3. Chọn phép kiểm định phù hợp

| Câu hỏi | Phương pháp có thể cân nhắc | Điều kiện/lưu ý |
| --- | --- | --- |
| So sánh hai tỷ lệ trên các mẫu độc lập | Kiểm định hai tỷ lệ, chi-square hoặc Fisher exact | Cần xem cỡ mẫu, số đếm kỳ vọng và tính độc lập. |
| So sánh trung bình hai nhóm độc lập | Welch t-test | Kiểm tra thiết kế mẫu và tính phù hợp; không mặc định phương sai bằng nhau. |
| So sánh phân phối hoặc dữ liệu lệch | Mann–Whitney hoặc phương pháp bootstrap | Mann–Whitney không tự động là kiểm định chênh lệch trung vị trong mọi trường hợp. |
| So sánh hai mô hình trên cùng mẫu | Phân tích ghép cặp, bootstrap ghép cặp hoặc kiểm định phù hợp với metric | Không coi hai tập dự đoán trên cùng đơn là hai mẫu độc lập. |
| Có cụm theo tài xế/cửa hàng/ngày | Bootstrap theo cụm hoặc mô hình có cấu trúc phân cấp | Phải phản ánh đơn vị độc lập thực sự. |
| Quan sát trước/sau can thiệp | Thiết kế có đối chứng, phân tích chuỗi thời gian hoặc phương pháp nhân quả | Trước/sau đơn thuần dễ bị ảnh hưởng bởi mùa vụ và xu hướng. |

Không có phép kiểm định duy nhất đúng cho mọi dữ liệu. Chọn phương pháp sau khi hiểu **đơn vị lấy mẫu, loại kết quả, cấu trúc phụ thuộc và giả định**.

### 5.4. Nhiều giả thuyết làm tăng nguy cơ phát hiện dương tính giả

Nếu thực hiện nhiều kiểm định độc lập ở mức ý nghĩa 0,05, xác suất có ít nhất một kết quả dương tính giả sẽ tăng. Với $m$ kiểm định độc lập có cùng xác suất dương tính giả $\alpha$:

$$
P(\text{ít nhất một false positive})
=1-(1-\alpha)^m.
$$

Ví dụ $m=20$, $\alpha=0{,}05$:

$$
1-(1-0{,}05)^{20}\approx0{,}642.
$$

Tức khoảng 64,2% theo giả định độc lập và mọi giả thuyết không đều đúng. Các kiểm định thực tế có thể phụ thuộc nhau, nhưng nguy cơ chọn được một kết quả “có ý nghĩa” do thử quá nhiều vẫn cần được xử lý.

Một số cách:

- **Bonferroni:** dùng ngưỡng $\alpha/m$ cho mỗi kiểm định, kiểm soát family-wise error rate nhưng có thể bảo thủ.
- **Holm:** điều chỉnh tuần tự, thường ít bảo thủ hơn Bonferroni mà vẫn kiểm soát family-wise error rate.
- **Benjamini–Hochberg:** kiểm soát false discovery rate trong những điều kiện áp dụng phù hợp, hữu ích khi có nhiều giả thuyết khám phá.
- **Ưu tiên giả thuyết chính:** định trước một số ít câu hỏi quan trọng; phân loại các phân tích còn lại là khám phá.

Không nên chỉ áp dụng điều chỉnh p-value mà bỏ qua effect size, khoảng tin cậy và ý nghĩa nghiệp vụ.

## 6. Yếu tố gây nhiễu và giới hạn của kết luận

### 6.1. Mối liên hệ có thể do biến thứ ba

Giả sử EDA cho thấy đơn xa thường trễ. Một yếu tố có thể ảnh hưởng cả khoảng cách lẫn tỷ lệ trễ là **khu vực giao hàng**:

~~~text
Khu vuc
   | \
   |  \
   v   v
Khoang cach   Ty le giao tre
                 ^
                 |
             Gio cao diem
~~~

Sơ đồ chỉ minh họa một khả năng gây nhiễu; nó chưa phải một mô hình nhân quả đã được xác minh. Khu vực xa trung tâm có thể có khoảng cách lớn hơn và hạ tầng giao thông khác. Nếu không xem xét khu vực, ta có thể quy chênh lệch cho khoảng cách trong khi một phần liên quan tới khác biệt địa lý.

Có thể kiểm tra:

- So sánh trong từng khu vực hoặc từng nhóm giờ.
- Dùng hồi quy với các biến điều chỉnh đã xác định trước.
- Kiểm tra tính ổn định của effect size giữa các nhóm.
- Nếu mục tiêu là nhân quả, lập sơ đồ giả định nhân quả và thiết kế nhận diện phù hợp.

Điều chỉnh nhiều biến không tự động loại bỏ mọi nhiễu: biến đo thiếu, biến không quan sát, sai dạng mô hình hoặc điều chỉnh nhầm biến trung gian/collider đều có thể làm kết luận sai.

### 6.2. Tương quan, dự đoán và nhân quả

| Câu hỏi | Bằng chứng phù hợp |
| --- | --- |
| Hai biến có liên hệ trong dữ liệu không? | Phân tích mô tả và kiểm định/mô hình liên hệ với giả định rõ. |
| Biến có giúp dự đoán dữ liệu mới không? | So sánh pipeline trên validation/test độc lập, theo metric đã định. |
| Can thiệp vào biến có làm kết quả thay đổi không? | Thử nghiệm ngẫu nhiên hoặc thiết kế suy luận nhân quả đáng tin cậy. |

Ví dụ, biến **is_raining** có thể cải thiện dự đoán giao trễ. Điều đó không chứng minh “tạo mưa” làm giao trễ; nó chỉ có thể là tín hiệu hữu ích. Tương tự, một feature có tương quan cao với nhãn chưa chắc nên dùng nếu feature chỉ xuất hiện sau thời điểm dự đoán.

### 6.3. Chọn ngưỡng sau khi nhìn kết quả

Nếu thử các ngưỡng khoảng cách 5, 6, 7, 8, 9, 10 km rồi chỉ báo cáo ngưỡng cho p-value nhỏ nhất, mức ý nghĩa ban đầu không còn phản ánh đúng quá trình lựa chọn. Có thể:

- Xác định ngưỡng bằng kiến thức nghiệp vụ trước khi kiểm chứng.
- Nếu ngưỡng là tham số cần chọn, chọn trên train/validation và đánh giá cuối trên test mới.
- Nếu tìm ngưỡng từ dữ liệu khám phá, ghi rõ đây là kết quả tạo giả thuyết và xác nhận trên mẫu độc lập.

## 7. Giả thuyết về đặc trưng và cải thiện mô hình

Không phải giả thuyết từ EDA nào cũng cần kiểm định chênh lệch trung bình hoặc tỷ lệ. Trong học máy, nhiều giả thuyết thực chất là **giả thuyết về ích lợi dự đoán của feature hoặc pipeline**.

Ví dụ:

> Thêm đặc trưng giờ cao điểm được tạo từ thời điểm xác nhận sẽ cải thiện Average Precision ít nhất 0,02 so với baseline trên các đơn thuộc giai đoạn validation, trong khi recall tại ngưỡng vận hành không giảm.

Giả thuyết này cần xác định:

- **Baseline:** danh sách feature và thuật toán nào?
- **Candidate:** chỉ thêm feature giờ cao điểm hay thay đổi thêm điều gì khác?
- **Metric chính:** Average Precision (AP), vì lớp trễ có thể hiếm.
- **Metric bảo vệ:** recall ở ngưỡng đã định hoặc số cảnh báo mỗi giờ.
- **Cách chia:** cùng train/validation, theo thời gian, không để đơn liên quan rơi vào các tập khác nhau.
- **Mức cải thiện đáng quan tâm:** AP tăng ít nhất 0,02 là ngưỡng minh họa, cần xác định theo ứng dụng.

### 7.1. So sánh ghép cặp trên cùng các quan sát

Khi hai mô hình được đánh giá trên **cùng tập đơn**, kết quả dự đoán của chúng có quan hệ ghép cặp. So sánh AP, log loss hoặc metric khác nên giữ cùng tập, cùng nhãn và cùng quy tắc đánh giá. Có thể dùng bootstrap theo mẫu hoặc theo cụm để ước lượng khoảng tin cậy của **chênh lệch metric**.

Không nên huấn luyện mỗi mô hình trên một phép chia ngẫu nhiên khác nhau rồi quy chênh lệch điểm số cho feature. Khi so sánh, cố định dữ liệu và split trước; nếu có nhiều seed, báo cáo phân phối kết quả trên các seed đã định.

### 7.2. Feature mới phải có mặt tại thời điểm dự đoán

Một phát hiện EDA có thể chỉ ra rằng **thời gian tài xế thực sự chờ tại cửa hàng** liên quan mạnh tới giao trễ. Nhưng nếu thời gian chờ chỉ biết sau khi tài xế đến cửa hàng, nó không dùng được để dự đoán ngay tại T0.

Trước khi tạo feature, hỏi:

1. Giá trị này đến từ hệ thống nào?
2. Thời điểm sự kiện xảy ra và thời điểm dữ liệu được ghi nhận là khi nào?
3. Hệ thống dự đoán có thể truy xuất giá trị ở thời điểm T0 không?
4. Giá trị có được tính từ nhãn hoặc sự kiện tương lai không?
5. Quy tắc tính có giống nhau giữa train và triển khai không?

Feature có tín hiệu dự đoán rất mạnh nhưng không khả dụng khi triển khai là **rò rỉ dữ liệu**, không phải cải thiện thực chất.

## 8. Ghi nhật ký giả thuyết và báo cáo kết quả

Một **hypothesis log** giúp biến phát hiện EDA thành kế hoạch kiểm chứng có thể truy vết.

### 8.1. Mẫu ghi nhận

| Trường | Nội dung cần ghi |
| --- | --- |
| Hypothesis ID | Mã duy nhất, ví dụ HYP-DELIVERY-004. |
| Ngày tạo/người tạo | Thời điểm và người ghi nhận. |
| Nguồn EDA | Dataset snapshot, notebook/biểu đồ hoặc phân tích dẫn tới câu hỏi. |
| Quan sát | Điều thực sự nhìn thấy, không viết thành nguyên nhân. |
| Giả thuyết | Phát biểu có thể bị dữ liệu kiểm chứng. |
| Population | Đối tượng, thời gian và tiêu chí đủ điều kiện. |
| Variables | Biến giải thích, kết quả, biến điều chỉnh và đơn vị đo. |
| H0/H1 | Giả thuyết không và đối. |
| Primary metric | Chỉ số chính, chiều kiểm định và effect size. |
| Guardrail | Chỉ số không được suy giảm hoặc giới hạn vận hành. |
| Data/split | Snapshot ID, split ID, khoảng thời gian, nhãn version. |
| Method | Phép kiểm định, mô hình hoặc thiết kế thực nghiệm. |
| Decision rule | Mức ý nghĩa, khoảng tin cậy, ngưỡng thực tiễn và cách xử lý nhiều kiểm định. |
| Result | Effect size, CI, p-value nếu phù hợp, cỡ mẫu, lỗi và giới hạn. |
| Status | Proposed, planned, running, supported, not supported, inconclusive. |

### 8.2. Ví dụ nhật ký giả thuyết

~~~yaml
hypothesis_id: HYP-DELIVERY-004
title: Khoang cach du kien lien he voi ty le giao tre
created_from: EDA/train_snapshot_2026_09
population: Don da giao, co nhan hop le, tao trong validation_period
prediction_time: order_confirmed_at
exposure:
  feature: estimated_distance_km_at_T0
  groups:
    far: "> 8 km"
    near: "<= 8 km"
outcome:
  label_definition: late_over_15m_v1
  positive_condition: "actual_delivery - promised_at_T0 > 15 minutes"
hypotheses:
  null: "p_far - p_near = 0"
  alternative: "p_far - p_near > 0"
minimum_effect_of_interest: 0.03
primary_metric: risk_difference
validation:
  split_id: time_split_2026q4_v1
  method: two_proportion_comparison
  report: effect_size_and_95_percent_CI
notes:
  - "Association is not a causal claim"
  - "Do not use post-T0 distance or realized travel time"
~~~

Đây là **mẫu metadata giả định**, không phải một kết quả đã chạy. Trong thực tế, tên trường, định dạng và công cụ lưu nhật ký có thể khác; quan trọng là thông tin cần thiết không bị mất.

### 8.3. Kết quả không ủng hộ giả thuyết vẫn là kết quả

Khi kiểm chứng không cho thấy hiệu ứng:

- Không xóa giả thuyết khỏi nhật ký.
- Kiểm tra khoảng tin cậy có loại trừ effect size đáng quan tâm hay không.
- Xem cỡ mẫu và độ mạnh thống kê (*power*) có đủ không.
- Xem giả thuyết có bị đo sai do dữ liệu thiếu, nhãn không ổn định hoặc feature không khả dụng không.
- Ghi rõ kết quả là **không được ủng hộ** hay **chưa đủ bằng chứng để kết luận**.

Không bác bỏ $H_0$ **không đồng nghĩa đã chứng minh $H_0$ đúng**. Nếu khoảng tin cậy rất rộng, dữ liệu có thể chưa đủ để phân biệt hiệu ứng có ý nghĩa với không có hiệu ứng.

## 9. Ví dụ Python: từ EDA tới phép kiểm chứng

Đoạn mã dưới minh họa cách:

1. Tạo tỷ lệ trễ theo nhóm khoảng cách.
2. Tính chênh lệch tỷ lệ.
3. Dùng kiểm định hai tỷ lệ để đánh giá bằng chứng thống kê.
4. Ước lượng khoảng tin cậy Wald minh họa cho chênh lệch.

**Giả định:** DataFrame orders có một hàng cho mỗi đơn đã đủ điều kiện và nhãn hợp lệ, gồm distance_km_at_T0 và late_over_15m với giá trị 0/1. Dữ liệu này đã được chọn theo một split xác nhận được định trước. Mã dùng statsmodels và scipy; không phải pipeline hoàn chỉnh cho mọi cấu trúc phụ thuộc.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm
from statsmodels.stats.proportion import proportions_ztest

# Kiem tra du lieu dau vao truoc khi phan tich.
required = {"distance_km_at_T0", "late_over_15m"}
missing = required - set(orders.columns)
if missing:
    raise ValueError(f"Missing columns: {sorted(missing)}")

data = orders.dropna(
    subset=["distance_km_at_T0", "late_over_15m"]
).copy()
if not data["late_over_15m"].isin([0, 1]).all():
    raise ValueError("late_over_15m must contain only 0 and 1")

# Nguong 8 km da duoc xac dinh truoc khi kiem chung.
data["distance_group"] = np.where(
    data["distance_km_at_T0"] > 8, "far", "near"
)

summary = data.groupby("distance_group")["late_over_15m"].agg(
    events="sum", n="count", rate="mean"
)
if not {"far", "near"}.issubset(summary.index):
    raise ValueError("Both groups must be present")

far_events = int(summary.loc["far", "events"])
near_events = int(summary.loc["near", "events"])
far_n = int(summary.loc["far", "n"])
near_n = int(summary.loc["near", "n"])
far_rate = far_events / far_n
near_rate = near_events / near_n
risk_difference = far_rate - near_rate

# H1 mot phia: p_far > p_near; chi dung neu da xac dinh truoc.
z_stat, p_value_greater = proportions_ztest(
    count=np.array([far_events, near_events]),
    nobs=np.array([far_n, near_n]),
    alternative="larger",
)

# Khoang tin cay Wald minh hoa cho chenh lech hai ty le doc lap.
se = np.sqrt(
    far_rate * (1 - far_rate) / far_n
    + near_rate * (1 - near_rate) / near_n
)
z_critical = norm.ppf(0.975)
ci_low = risk_difference - z_critical * se
ci_high = risk_difference + z_critical * se

print(summary)
print(f"Risk difference: {risk_difference:.3f}")
print(f"Approx. 95% CI: [{ci_low:.3f}, {ci_high:.3f}]")
print(f"One-sided p-value (pre-specified H1): {p_value_greater:.4f}")
~~~

### 9.1. Cách đọc kết quả và giới hạn

- **rate** là tỷ lệ trễ quan sát được trong mỗi nhóm.
- **risk_difference** là chênh lệch tỷ lệ far trừ near, có thể âm hoặc dương.
- **p_value_greater** kiểm tra giả thuyết một phía $p_{\text{far}}>p_{\text{near}}$; chỉ phù hợp nếu chiều này đã được định trước.
- Khoảng tin cậy Wald là xấp xỉ đơn giản; khi tỷ lệ gần 0/1 hoặc cỡ mẫu nhỏ, có thể dùng khoảng score/Newcombe hoặc bootstrap phù hợp hơn.

Kiểm định hai tỷ lệ cơ bản giả định quan sát độc lập và dùng xấp xỉ chuẩn. Nếu nhiều đơn cùng tài xế/cửa hàng/ngày, cần xem xét cấu trúc cụm. Nếu dữ liệu có phân tầng mạnh, có thể cần hồi quy hoặc thiết kế phân tích khác.

Mã không điều chỉnh biến gây nhiễu và **không chứng minh quan hệ nhân quả**. Để điều chỉnh một số biến đã xác định trước, có thể sử dụng hồi quy logistic:

~~~python
import numpy as np
import statsmodels.formula.api as smf

fit = smf.logit(
    "late_over_15m ~ distance_km_at_T0 + is_raining_at_T0 "
    "+ rush_hour + C(pickup_zone)",
    data=train_data,
).fit()

# He so distance la lien he tren log-odds, khong phai
# muc tang truc tiep cua xac suat hay tac dong nhan qua.
odds_ratio = np.exp(fit.params["distance_km_at_T0"])
ci = fit.conf_int().loc["distance_km_at_T0"].apply(np.exp)
print("Adjusted odds ratio per km:", odds_ratio)
print("95% CI:", ci.tolist())
~~~

Mô hình logistic trên là một **mô hình liên hệ đã điều chỉnh theo các biến đưa vào**, không tự biến dữ liệu quan sát thành bằng chứng nhân quả. Việc chọn biến điều chỉnh cần dựa vào hiểu biết bài toán và sơ đồ nhân quả nếu mục tiêu là causal inference.

## 10. Thực nghiệm can thiệp khác với kiểm định quan sát

Nếu câu hỏi là “đưa ra cảnh báo sớm có làm giảm tỷ lệ giao trễ không?”, chỉ phân tích dữ liệu lịch sử giữa nhóm được cảnh báo và không được cảnh báo là chưa đủ. Những đơn có rủi ro cao có thể được cảnh báo nhiều hơn, vì vậy hai nhóm khác nhau ngay từ đầu.

Một thử nghiệm can thiệp có thể:

1. Xác định đơn vị phân nhóm: đơn hàng, cửa hàng hoặc khu vực.
2. Phân ngẫu nhiên các đơn vị đủ điều kiện vào nhóm can thiệp và nhóm đối chứng.
3. Nhóm can thiệp nhận cảnh báo theo quy tắc đã xác định; nhóm đối chứng giữ quy trình hiện tại.
4. Định nghĩa trước kết quả chính, thời gian theo dõi và cách xử lý đơn hủy/thiếu kết quả.
5. Đo chênh lệch theo nguyên tắc phân nhóm ban đầu (*intention-to-treat*) nếu thiết kế yêu cầu.
6. Kiểm tra tác động phụ như số cảnh báo, quá tải điều phối và trải nghiệm khách hàng.

Nếu các đơn cùng khu vực ảnh hưởng lẫn nhau, ngẫu nhiên từng đơn có thể gây **nhiễm chéo** (*interference*). Khi đó có thể cần ngẫu nhiên theo cửa hàng hoặc khu vực, nhưng phải tính đến số cụm và độ biến thiên giữa cụm.

**Thử nghiệm ngẫu nhiên không tự giải quyết mọi vấn đề:** vẫn cần cỡ mẫu đủ, tuân thủ phân nhóm, xử lý mất dữ liệu, giám sát an toàn và phân tích đã định trước.

### 10.1. Phân biệt thử nghiệm A/B với so sánh hai model

| Mục tiêu | Đối tượng được phân nhóm | Kết quả |
| --- | --- | --- |
| **A/B can thiệp** | Người dùng, đơn hàng, cửa hàng hoặc cụm được phân ngẫu nhiên vào quy trình khác nhau. | Đo tác động của chính sách/can thiệp. |
| **So sánh mô hình** | Hai model dự đoán trên cùng tập đánh giá. | So hiệu năng dự đoán, không đo tác động vận hành của việc triển khai. |
| **Phân tích feature** | Các quan sát được phân nhóm theo feature đã có. | Mô tả/kiểm tra liên hệ, không có phân nhóm ngẫu nhiên. |

Một mô hình có AP cao hơn không chứng minh rằng đưa mô hình đó vào vận hành sẽ cải thiện kết quả nghiệp vụ. Cần đánh giá quy trình sử dụng dự đoán và phản ứng của con người/hệ thống.

## 11. Những sai lầm thường gặp

| Sai lầm | Vì sao gây vấn đề? | Cách làm tốt hơn |
| --- | --- | --- |
| Xem tương quan trong EDA là quan hệ nhân quả | Bỏ qua biến gây nhiễu và lựa chọn mẫu. | Dùng ngôn ngữ “liên hệ”; thiết kế nhân quả nếu câu hỏi cần. |
| Viết giả thuyết sau khi xem test rồi gọi là xác nhận | Test đã ảnh hưởng việc hình thành giả thuyết. | Ghi rõ post hoc hoặc dùng tập mới để xác nhận. |
| Chỉ báo cáo p-value | Không thấy độ lớn và bất định của hiệu ứng. | Báo effect size, CI, cỡ mẫu và ý nghĩa thực tiễn. |
| Thử nhiều ngưỡng, chỉ giữ kết quả đẹp | Tăng nguy cơ dương tính giả và overfitting vào dữ liệu. | Định trước hoặc xác nhận trên dữ liệu độc lập; điều chỉnh multiple testing. |
| Đổi kiểm định hai phía thành một phía sau khi thấy chiều kết quả | Làm thay đổi quy tắc kiểm định hậu nghiệm. | Định trước chiều kiểm định và lý do nghiệp vụ. |
| Bỏ qua cụm theo tài xế/cửa hàng/ngày | Sai số chuẩn và p-value có thể không đáng tin. | Bootstrap theo cụm hoặc mô hình hóa phụ thuộc. |
| Nhầm “không có ý nghĩa” với “không có hiệu ứng” | Có thể do mẫu nhỏ hoặc khoảng tin cậy rộng. | Xem CI, power và effect size quan tâm. |
| Chọn feature sau khi xem test | Test bị dùng để tối ưu mô hình. | Phát triển trên train/validation, giữ test kín. |
| Dùng feature chỉ có sau T0 | Rò rỉ dữ liệu tương lai, không thể triển khai. | Kiểm tra point-in-time availability. |
| Đổi nhãn hoặc cách lọc giữa hai lần chạy | Metrics không còn cùng chuẩn so sánh. | Ghi version label, eligibility và snapshot. |
| Chỉ báo cáo giả thuyết được ủng hộ | Tạo thiên lệch công bố và làm người đọc quá tin kết quả. | Lưu toàn bộ hypothesis log, kể cả kết quả âm tính/không kết luận. |

## 12. Bài tập tự luyện

### Bài 1 — Viết lại quan sát thành giả thuyết

EDA cho thấy các đơn tạo trong khoảng 17:00–19:00 có thời gian giao trung vị cao hơn các đơn tạo trong khoảng 13:00–15:00.

Hãy viết:

- Một giả thuyết về **khác biệt mô tả**.
- $H_0$ và $H_1$ cho một kết quả cụ thể.
- Một effect size có ý nghĩa thực tiễn mà nhóm có thể định trước.
- Hai biến gây nhiễu cần xem xét.

### Bài 2 — Chọn tập kiểm chứng

Bạn đã xem toàn bộ biểu đồ train, validation và test rồi phát hiện một ngưỡng khoảng cách cho chênh lệch tỷ lệ trễ lớn nhất. Bạn có thể dùng p-value tính trên test để tuyên bố giả thuyết đã được xác nhận độc lập không? Hãy giải thích và đề xuất cách tiếp tục.

### Bài 3 — Diễn giải effect size

Trên tập xác nhận giả định, nhóm xa có tỷ lệ trễ 24%, nhóm gần 19%.

a. Chênh lệch tỷ lệ là bao nhiêu điểm phần trăm?

b. Mức tăng tương đối so với nhóm gần là bao nhiêu phần trăm?

c. Hai cách diễn đạt có giống nhau không?

### Bài 4 — Kiểm định nhiều lần

Một người phân tích thử 20 giả thuyết độc lập, mỗi giả thuyết dùng $\alpha=0{,}05$, trong khi tất cả giả thuyết không đều đúng.

a. Xác suất có ít nhất một dương tính giả xấp xỉ bao nhiêu?

b. Nêu một phương pháp điều chỉnh phù hợp nếu mục tiêu là kiểm soát family-wise error rate và một phương pháp nếu mục tiêu là kiểm soát false discovery rate.

### Bài 5 — Tương quan hay nhân quả?

Các khu vực có nhiều đơn xa cũng có tỷ lệ giao trễ cao. Nhóm kết luận “khoảng cách xa gây ra giao trễ”. Hãy nêu ít nhất hai lý do kết luận này chưa đủ căn cứ và đề xuất một thiết kế có thể kiểm chứng tác động của một can thiệp cụ thể.

### Bài 6 — Giả thuyết cải thiện mô hình

Bạn muốn thêm feature rush_hour vào mô hình dự báo giao trễ. Hãy xác định baseline, candidate, metric chính, metric bảo vệ, split và điều kiện để feature được xem là có ích. Vì sao phải đánh giá trên cùng các quan sát?

### Bài 7 — Đọc kết quả không có ý nghĩa thống kê

Một phép kiểm định cho p-value = 0,18; effect size ước lượng +4 điểm phần trăm; khoảng tin cậy 95% từ -2 đến +10 điểm phần trăm. Có thể kết luận “hai nhóm giống hệt nhau” không? Hãy diễn giải thận trọng.

### Gợi ý tự đối chiếu

1. Ví dụ giả thuyết: nhóm 17:00–19:00 có thời gian giao trung bình hoặc trung vị cao hơn nhóm 13:00–15:00 ít nhất 5 phút (ngưỡng 5 phút là giả định cần nhóm nghiệp vụ chốt). $H_0:\Delta=0$, $H_1:\Delta>0$ nếu chiều đã được định trước. Yếu tố gây nhiễu có thể gồm khu vực, khoảng cách, thời tiết, loại cửa hàng hoặc số đơn cùng lúc.
2. **Không** thể gọi là xác nhận độc lập vì test đã được dùng để chọn ngưỡng. Cần ghi nhận đây là phân tích khám phá/hậu nghiệm và dùng một giai đoạn dữ liệu mới hoặc tập kiểm tra chưa từng xem để xác nhận.
3. (a) $24\%-19\%=5$ điểm phần trăm. (b) $5/19\approx26,3\%$ tăng tương đối. (c) Không: một đại lượng là chênh lệch tuyệt đối, đại lượng kia là tỷ lệ tăng so với nhóm gần.
4. (a) $1-0,95^{20}\approx64,2\%$. (b) Bonferroni hoặc Holm để kiểm soát family-wise error rate; Benjamini–Hochberg để kiểm soát false discovery rate trong điều kiện áp dụng phù hợp.
5. Khu vực có thể liên quan đồng thời đến khoảng cách và điều kiện giao thông; giờ cao điểm hoặc loại cửa hàng cũng có thể gây nhiễu. Muốn đo tác động của một biện pháp như thay đổi quy trình điều phối, có thể thiết kế A/B ngẫu nhiên theo đơn hoặc theo cụm phù hợp, giữ quy tắc nhãn và kết quả chính cố định.
6. Baseline dùng các feature hiện có; candidate chỉ thêm rush_hour; metric chính có thể là AP; metric bảo vệ là recall ở ngưỡng vận hành hoặc số cảnh báo mỗi giờ; dùng cùng split theo thời gian và cùng nhãn. Cùng quan sát giúp giảm biến động do phép chia và tạo so sánh ghép cặp.
7. **Không.** Dữ liệu chưa cho bằng chứng đủ mạnh để bác bỏ $H_0$ ở mức 0,05; khoảng tin cậy còn bao gồm 0 và các hiệu ứng dương có ý nghĩa thực tiễn. Kết quả có thể chưa đủ chính xác, không chứng minh hai nhóm giống hệt nhau.

## 13. Checklist trước khi kết luận từ EDA

- [ ] Quan sát ban đầu được ghi riêng, không viết như kết luận nhân quả.
- [ ] Giả thuyết có đối tượng, biến, kết quả, chiều và đơn vị đo rõ ràng.
- [ ] Định nghĩa nhãn, điều kiện đủ mẫu và thời điểm dự đoán đã cố định.
- [ ] Effect size có ý nghĩa nghiệp vụ được xác định trước khi xem kết quả xác nhận.
- [ ] Tập kiểm chứng chưa bị dùng để chọn ngưỡng, feature hoặc mô hình.
- [ ] Cách chia phản ánh mục tiêu triển khai, đặc biệt với dữ liệu thời gian và dữ liệu theo nhóm.
- [ ] Feature có sẵn tại thời điểm dự đoán; không rò rỉ thông tin tương lai.
- [ ] Biến gây nhiễu và cấu trúc phụ thuộc đã được xem xét.
- [ ] Phương pháp kiểm định phù hợp với loại dữ liệu và đơn vị lấy mẫu.
- [ ] Nhiều giả thuyết/so sánh đã được ghi nhận và xử lý phù hợp.
- [ ] Báo cáo có effect size, khoảng tin cậy, cỡ mẫu và p-value khi phù hợp.
- [ ] Kết quả không ủng hộ giả thuyết và giới hạn cũng được lưu lại.

## 14. Tổng kết

EDA giúp phát hiện cấu trúc và đặt câu hỏi; **giả thuyết** biến câu hỏi thành một phát biểu có thể kiểm chứng; **thực nghiệm hoặc phép phân tích xác nhận** cung cấp bằng chứng theo một kế hoạch rõ ràng. Để làm được điều đó, cần xác định đối tượng, biến, kết quả, effect size, tập dữ liệu, phép đo và cách xử lý nhiều kiểm định trước khi xem kết quả xác nhận.

Một biểu đồ đẹp không tự chứng minh nguyên nhân; một p-value nhỏ không tự chứng minh hiệu ứng quan trọng; một feature tương quan mạnh không tự bảo đảm cải thiện mô hình trên dữ liệu mới. Ghi nhận giả thuyết, giữ tập kiểm chứng độc lập, phân tích yếu tố gây nhiễu và báo cáo cả kết quả không ủng hộ giúp chuyển EDA từ việc quan sát dữ liệu thành **quy trình học hỏi có thể tái tạo và kiểm chứng**.
