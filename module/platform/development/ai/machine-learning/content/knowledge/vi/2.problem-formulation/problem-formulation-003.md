# Lựa chọn biểu diễn bằng luật, ràng buộc, xác suất hoặc dữ liệu gán nhãn

## Mục tiêu học tập

Khi chuyển một nhu cầu thực tế thành bài toán trí tuệ nhân tạo (AI), bước đầu tiên không phải là chọn thuật toán. Ta cần xác định **điều gì phải được biểu diễn**, **đầu ra nào cần tạo ra** và **bằng chứng nào cho phép hệ thống đưa ra kết quả**. Bài học này giúp bạn:

- Nhận biết khi nào nên mô tả tri thức bằng **luật**, bài toán bằng **ràng buộc**, sự không chắc chắn bằng **xác suất**, hoặc quy luật thực nghiệm bằng **dữ liệu gán nhãn**.
- Viết được biểu diễn tối thiểu cho mỗi cách tiếp cận, phân biệt điều kiện bắt buộc với mục tiêu tối ưu.
- Chọn hướng giải quyết phù hợp với tri thức chuyên gia, dữ liệu sẵn có, yêu cầu giải thích, sai số và khả năng khái quát hóa.
- Biết cách kết hợp nhiều cách biểu diễn trong một hệ thống thực tế, rồi thiết kế phép kiểm tra để xác nhận lựa chọn đó.

Đây là một bước quan trọng của **mô hình hóa bài toán** trong học máy: cùng một yêu cầu có thể trở thành bài toán suy luận, tìm kiếm, tối ưu, ước lượng xác suất hoặc học có giám sát, tùy thứ mà hệ thống cần quyết định.

## 1. Biểu diễn bài toán là quyết định về bản chất của lời giải

Xét yêu cầu: “Hệ thống cần hỗ trợ giao đơn hàng đúng hạn”. Câu này chưa đủ để xây dựng mô hình. Bốn câu hỏi cụ thể hơn tạo ra bốn kiểu bài toán khác nhau:

| Câu hỏi cần trả lời | Đầu ra mong muốn | Biểu diễn khởi đầu phù hợp |
| --- | --- | --- |
| Đơn nào được hưởng chính sách miễn phí giao hàng? | Quyết định có/không theo chính sách đã công bố | **Luật** (if–then) |
| Giao đơn nào cho nhân viên nào để không vượt năng lực vận chuyển? | Một phương án phân công hợp lệ | **Ràng buộc** (bài toán thỏa mãn hoặc tối ưu ràng buộc) |
| Một đơn có bao nhiêu khả năng đến muộn khi trời mưa? | Xác suất sự kiện, kèm mức không chắc chắn | **Xác suất** |
| Từ lịch sử đơn hàng, có thể dự đoán đơn nào đến muộn? | Nhãn dự đoán, điểm rủi ro hoặc thời gian dự kiến | **Dữ liệu gán nhãn** (học có giám sát) |

Điểm cần phân biệt: bốn lựa chọn **không loại trừ nhau**. Xác suất là cách biểu diễn bất định; dữ liệu gán nhãn là nguồn bằng chứng để *học* một hàm dự đoán. Một mô hình học có giám sát hoàn toàn có thể xuất ra xác suất. Tương tự, luật có thể quyết định một số điều kiện, còn bộ giải ràng buộc tìm phương án đáp ứng toàn bộ điều kiện ấy.

Trước khi chọn biểu diễn, hãy ghi lại sáu yếu tố:

1. **Đơn vị quyết định:** một đơn hàng, một khách hàng, một lượt phân công hay toàn bộ lịch giao?
2. **Đầu ra:** kết luận đúng/sai, phương án hợp lệ, phân phối xác suất, lớp dự đoán hay giá trị số?
3. **Kiến thức đã có:** chính sách cố định, quan hệ logic, giới hạn nguồn lực, hay dữ liệu lịch sử?
4. **Yêu cầu bắt buộc:** điều gì tuyệt đối không được vi phạm? Có điều kiện nào chỉ là ưu tiên?
5. **Sai số được chấp nhận:** kết quả sai có hậu quả gì, có cần giải thích và kiểm toán không?
6. **Thời điểm suy luận:** ở lúc ra quyết định, hệ thống thực sự biết những biến nào?

Câu trả lời cho sáu câu hỏi này thường quyết định cách biểu diễn phù hợp hơn tên của một thuật toán phổ biến.

## 2. Biểu diễn bằng luật: tri thức rõ ràng và kết luận có điều kiện

### 2.1. Cấu trúc

Luật có dạng:

> **NẾU** các điều kiện được thỏa mãn **THÌ** suy ra kết luận hoặc thực hiện hành động.

Ví dụ giả định về chính sách một cửa hàng:

> Nếu khách hàng là thành viên và tổng giá trị đơn từ 300.000 đồng trở lên, phí giao hàng bằng 0 đồng; ngược lại, phí giao hàng là 25.000 đồng.

Có thể diễn tả thành mã giả:

```python
def phi_giao_hang(la_thanh_vien: bool, gia_tri_don: int) -> int:
    if la_thanh_vien and gia_tri_don >= 300_000:
        return 0
    return 25_000
```

Đầu vào là sự kiện đã biết; đầu ra là kết luận suy ra từ chính sách. Chẳng hạn, với đơn giá trị 300.000 đồng của thành viên, kết quả là 0 đồng. Giá trị đúng bằng ngưỡng phải được kiểm thử vì toán tử `>=` khác `>`.

Hệ thống dùng luật có thể vận hành bằng suy diễn tiến (từ các sự kiện để rút ra kết luận) hoặc suy diễn lùi (từ kết luận cần chứng minh để truy tìm các điều kiện). Khi có nhiều luật, cần quy định thứ tự ưu tiên và cách xử lý khi hai luật cùng áp dụng nhưng cho kết quả xung đột.

### 2.2. Khi nào nên dùng?

Luật phù hợp nếu tri thức nghiệp vụ đã **rõ, tương đối ổn định và có thể phát biểu tường minh**. Ví dụ: điều kiện tiếp nhận hồ sơ, kiểm tra đầu vào, áp dụng biểu phí hoặc xác minh một tiêu chí bắt buộc.

**Ưu điểm:** dễ giải thích, truy vết luật được áp dụng, có thể kiểm thử bằng ví dụ biên, không cần một tập dữ liệu lớn để học quy tắc đã biết.

**Giới hạn:** số luật và ngoại lệ có thể tăng nhanh; điều kiện không đầy đủ có thể khiến hệ thống không kết luận được; luật giòn khi áp dụng sang tình huống chưa được mã hóa. Nếu “đến muộn” phụ thuộc nhiều biến ngẫu nhiên như thời tiết và giao thông, tự viết hàng trăm luật thường khó đạt độ bao phủ và độ chính xác mong muốn.

**Cách kiểm tra:** dùng bảng trường hợp đúng/sai, thử các giá trị ở ngưỡng, kiểm tra mâu thuẫn giữa luật và xem kết quả có khớp chính sách hiện hành hay không.

## 3. Biểu diễn bằng ràng buộc: tìm một phương án hợp lệ

Khi câu hỏi là “Sắp xếp thế nào để đồng thời thỏa nhiều điều kiện?”, ta đang đứng trước một **bài toán thỏa mãn ràng buộc** (Constraint Satisfaction Problem, CSP) hoặc bài toán tối ưu có ràng buộc.

Một CSP có ba thành phần:

- **Biến quyết định:** thứ hệ thống cần chọn.
- **Miền giá trị:** các phương án mà mỗi biến được phép nhận.
- **Ràng buộc:** các quan hệ mà mọi phương án hợp lệ phải thỏa.

### 3.1. Ví dụ phân công đơn hàng

Giả sử có ba đơn **A, B, C** và hai nhân viên giao hàng **X, Y**. Đây là ví dụ minh họa, không phải số liệu vận hành thực tế:

- X chỉ nhận được các đơn A và B; Y chỉ nhận được các đơn B và C.
- Mỗi đơn phải giao cho đúng một nhân viên.
- Mỗi nhân viên có thể nhận tối đa hai đơn.

Đặt biến nhị phân `x[o,t]` bằng 1 khi đơn `o` được giao cho nhân viên `t`, bằng 0 nếu không.

Các ràng buộc có thể viết như sau:

```text
Mỗi đơn đúng một người:
  x[A,X] + x[A,Y] = 1
  x[B,X] + x[B,Y] = 1
  x[C,X] + x[C,Y] = 1

Năng lực mỗi người:
  x[A,X] + x[B,X] + x[C,X] <= 2
  x[A,Y] + x[B,Y] + x[C,Y] <= 2

Khả năng phục vụ:
  x[A,Y] = 0
  x[C,X] = 0

Với mọi o,t: x[o,t] thuộc {0,1}
```

Một nghiệm hợp lệ là **A → X, B → X, C → Y**. Phương án **A → X, B → Y, C → Y** cũng hợp lệ. Bộ giải không thể trả về **A → Y** vì vi phạm điều kiện khả năng phục vụ. Bước đầu tiên là kiểm tra *có nghiệm hay không*; nếu vô nghiệm, phải tìm nguyên nhân, không tùy tiện phá một giới hạn bắt buộc.

### 3.2. Ràng buộc cứng và mục tiêu mềm

**Ràng buộc cứng** là điều không được phép vi phạm: chỉ phân công nhân viên có quyền nhận đơn, không vượt năng lực, mỗi đơn có một người phụ trách.

**Mục tiêu mềm** dùng để xếp hạng các phương án đã hợp lệ: tổng quãng đường nhỏ, chi phí thấp, phân bổ công việc cân bằng hoặc tổng rủi ro giao muộn nhỏ. Ví dụ:

\[
\min \sum_{o,t} c_{o,t}x_{o,t}
\]

với `c[o,t]` là chi phí dự kiến khi giao đơn `o` cho nhân viên `t`. Hàm mục tiêu trên chỉ có ý nghĩa khi nghiệm vẫn thỏa **tất cả ràng buộc cứng**. Khi có nhiều mục tiêu, cần xác định trọng số, đơn vị đo hoặc thứ tự ưu tiên trước khi tối ưu.

Các bộ giải thông dụng có thể dùng quay lui và cắt tỉa, SAT, quy hoạch ràng buộc (CP) hoặc quy hoạch tuyến tính nguyên hỗn hợp (MILP), tùy cấu trúc bài toán. Việc dùng bộ giải nào là quyết định *sau khi* biến và ràng buộc đã được mô tả đúng.

**Khi nên dùng:** lập lịch, phân công, xếp tuyến, cấp phát tài nguyên, xếp phòng hoặc cấu hình đáp ứng nhiều điều kiện đồng thời.

**Cách kiểm tra:** kiểm tra tính khả thi, từng ràng buộc của nghiệm, khả năng phát hiện vô nghiệm, chất lượng mục tiêu so với phương án gốc và thời gian giải khi số biến tăng.

## 4. Biểu diễn bằng xác suất: mô hình hóa điều chưa chắc chắn

Trong nhiều hệ thống, cùng một trạng thái quan sát có thể dẫn đến nhiều kết quả. Trời mưa không **bảo đảm** giao muộn, nhưng có thể làm tăng rủi ro. Khẳng định tất định “nếu mưa thì luôn giao muộn” sẽ mô tả sai bản chất bài toán.

Đặt:

- `L = 1`: đơn đến muộn; `L = 0`: đơn đến đúng hạn.
- `X`: thông tin biết được trước khi ra quyết định (ví dụ dự báo thời tiết, khoảng cách, thời điểm giao, tình trạng giao thông dự báo).

Ta có thể tìm:

\[
P(L=1\mid X=x)
\]

Đó là **xác suất giao muộn có điều kiện** khi những đặc trưng đã quan sát nhận giá trị `x`. Ví dụ minh họa: `P(L=1 | mưa, giờ cao điểm) = 0,65`. Con số 0,65 là giả định cho bài học; không được dùng làm kết luận cho một hệ thống thực tế nếu chưa có dữ liệu hoặc cơ sở ước lượng.

### 4.1. Xác suất giúp trả lời điều gì?

- **Đánh giá rủi ro:** khả năng xảy ra giao muộn, lỗi thiết bị hay nhu cầu tăng.
- **Cập nhật niềm tin:** thay đổi đánh giá khi nhận thêm bằng chứng, chẳng hạn thông tin thời tiết mới.
- **Lựa chọn dưới bất định:** so sánh chi phí kỳ vọng của nhiều hành động.

Chẳng hạn, giả sử mỗi đơn giao muộn tạo ra chi phí ước tính 60.000 đồng và một biện pháp phòng ngừa chắc chắn loại bỏ được chi phí đó với giá 10.000 đồng. Trong giả định lý tưởng này, chi phí kỳ vọng nếu không phòng ngừa là `60.000 × p`; nên phòng ngừa khi `60.000 × p > 10.000`, tức `p > 1/6`. Trong thực tế, biện pháp có thể chỉ *giảm* xác suất; lúc đó phải so sánh chi phí kỳ vọng trước và sau can thiệp. Đầu ra xác suất có ý nghĩa vì giúp quyết định theo **tác hại và chi phí**, không chỉ theo nhãn có/không.

### 4.2. Xác suất đến từ đâu?

Xác suất có thể được mô tả từ kiến thức chuyên gia có kiểm chứng, tần suất quan sát, mô hình thống kê hoặc mô hình học máy. Mạng Bayes diễn tả phụ thuộc có điều kiện giữa các biến; các mô hình như hồi quy logistic có thể ước lượng xác suất một nhãn từ dữ liệu. Chọn mô hình nào còn tùy giả định, dạng biến, độ lớn dữ liệu và khả năng giải thích.

**Đừng nhầm điểm số với xác suất đáng tin cậy.** Một bộ phân loại cho điểm `0,9` chưa chắc có nghĩa 90% trường hợp tương tự sẽ xảy ra sự kiện. Cần đo chất lượng xác suất bằng các chỉ số như **Brier score**, **log loss** và biểu đồ hiệu chỉnh (calibration). Với các nhóm được dự báo gần 0,7, ta kỳ vọng tần suất xảy ra quan sát được xấp xỉ 70% nếu hệ thống được hiệu chỉnh tốt và điều kiện đánh giá phù hợp.

**Khi nên dùng:** kết quả ngẫu nhiên, thông tin thiếu hoặc nhiễu, có nhiều kịch bản hợp lý, và quyết định phụ thuộc vào mức độ rủi ro.

**Giới hạn:** xác suất ước lượng phụ thuộc dữ liệu, giả định và môi trường. Phân phối có thể thay đổi theo mùa vụ, địa bàn hoặc quy trình vận hành; mô hình cần được kiểm tra lại khi đưa vào tình huống mới.

## 5. Biểu diễn bằng dữ liệu gán nhãn: học quan hệ từ ví dụ

Khi chính sách không mô tả đầy đủ quy luật, nhưng có nhiều ví dụ lịch sử với kết quả đã biết, ta có thể xây dựng **bài toán học có giám sát**.

Tập dữ liệu gán nhãn được biểu diễn:

\[
D=\{(x_i,y_i)\}_{i=1}^{n}
\]

Trong đó:

- `x_i` là vector đặc trưng của ví dụ thứ `i` (những thông tin có thể sử dụng khi dự đoán).
- `y_i` là nhãn đúng hoặc giá trị mục tiêu được xác định từ thực tế.
- `f_\theta(x)` là hàm dự đoán học được từ dữ liệu.

Ví dụ dự đoán giao muộn, nếu quy định “muộn” là giao sau thời hạn đã cam kết, ta có:

\[
y_i =
\begin{cases}
1 & \text{nếu thời điểm giao thực tế vượt thời hạn cam kết},\\
0 & \text{nếu giao không muộn}.
\end{cases}
\]

Tất cả đặc trưng dùng khi dự đoán phải **có sẵn tại thời điểm dự đoán**. Có thể sử dụng quãng đường dự kiến, giờ xuất phát, loại tuyến, thông tin thời tiết *dự báo* và tải công việc hiện tại. Không được đưa **thời điểm giao thực tế** hoặc trạng thái “đã giao muộn” vào đặc trưng của mô hình dự đoán trước lúc giao: đó là **rò rỉ dữ liệu** (data leakage).

### 5.1. Xác định đúng loại bài toán

| Câu hỏi | Biến mục tiêu `y` | Loại học có giám sát |
| --- | --- | --- |
| Đơn có đến muộn không? | 0 hoặc 1 | Phân loại nhị phân |
| Đơn thuộc nhóm rủi ro nào? | Thấp / trung bình / cao theo định nghĩa nhãn | Phân loại nhiều lớp hoặc có thứ tự |
| Giao hàng mất bao nhiêu phút? | Số phút thực tế | Hồi quy |
| Xác suất đơn sẽ đến muộn là bao nhiêu? | Nhãn 0/1 dùng để học xác suất của lớp 1 | Phân loại có đầu ra xác suất và kiểm tra hiệu chỉnh |

Chất lượng nhãn quan trọng không kém thuật toán. Nếu một số đơn hủy bị ghi nhầm là giao muộn, hoặc “thời hạn cam kết” không nhất quán, mô hình sẽ học một mục tiêu nhiễu hoặc sai. Cần thống nhất đơn vị quan sát, cách xác định nhãn, cách xử lý giá trị thiếu và trường hợp không xác định được kết quả.

### 5.2. Huấn luyện và đánh giá

Một quy trình tối thiểu:

1. **Định nghĩa biến mục tiêu** bằng quy tắc có thể kiểm chứng; xác định thời điểm và nguồn ghi nhận nhãn.
2. **Chọn đặc trưng** có ích nhưng chỉ gồm thông tin sẵn có trước lúc dự đoán; mã hóa biến phân loại, xử lý dữ liệu thiếu và chuẩn hóa nếu thuật toán cần.
3. **Chia dữ liệu** thành huấn luyện, hiệu chỉnh/lựa chọn mô hình và kiểm tra độc lập. Với dữ liệu giao hàng theo thời gian, nên dùng các khoảng thời gian liên tiếp để mô phỏng dự đoán tương lai; không để thông tin từ tương lai lọt vào quá khứ.
4. **Thiết lập mô hình gốc (baseline)** đơn giản, chẳng hạn dự đoán theo tỷ lệ giao muộn lịch sử hoặc hồi quy logistic.
5. **Huấn luyện và so sánh** một vài thuật toán phù hợp như hồi quy logistic, cây quyết định hoặc rừng ngẫu nhiên; chọn siêu tham số trên tập phát triển, không tối ưu trực tiếp theo tập kiểm tra cuối.
6. **Phân tích sai số** theo từng khu vực, khung giờ, mức tải, mùa vụ và nhóm hiếm; kiểm tra thay đổi phân phối khi triển khai.

Với phân loại, accuracy một mình có thể gây hiểu lầm nếu giao muộn là sự kiện hiếm. Chọn **precision**, **recall**, **F1** hoặc **PR-AUC** tùy chi phí bỏ sót và cảnh báo nhầm; nếu dùng xác suất để ra quyết định, đánh giá thêm **log loss**, **Brier score** và độ hiệu chỉnh. Với dự đoán số phút, cân nhắc **MAE**, **RMSE** và phân tích sai số ở các trường hợp giao cực muộn.

**Khi nên dùng:** có nhiều trường hợp thực tế đủ đại diện, kết quả quá khứ được gán nhãn đáng tin cậy, quan hệ đầu vào–đầu ra khó diễn đạt hết bằng luật cố định và mục tiêu là dự đoán cho ví dụ chưa thấy.

**Giới hạn:** dữ liệu không đại diện dẫn đến dự đoán kém ở nhóm mới; rò rỉ dữ liệu cho kết quả đánh giá quá lạc quan; tương quan học được không tự chứng minh quan hệ nhân quả. Mô hình huấn luyện tốt vẫn cần được đánh giá trên dữ liệu độc lập và giám sát sau triển khai.

## 6. So sánh và chọn cách biểu diễn

| Tiêu chí | Luật | Ràng buộc | Xác suất | Dữ liệu gán nhãn |
| --- | --- | --- | --- | --- |
| Tri thức đầu vào chính | Quy tắc do con người xác định | Biến, miền giá trị, điều kiện hợp lệ | Sự kiện bất định, phân phối và bằng chứng | Các cặp đặc trưng–nhãn lịch sử |
| Câu hỏi điển hình | “Điều kiện này dẫn đến kết luận gì?” | “Có phương án nào thỏa tất cả điều kiện?” | “Sự kiện có khả năng xảy ra bao nhiêu?” | “Từ ví dụ cũ, dự đoán kết quả mới ra sao?” |
| Kết quả | Kết luận hoặc hành động theo luật | Một hoặc nhiều nghiệm hợp lệ, có thể tối ưu | Xác suất, phân phối hoặc kỳ vọng | Lớp, điểm số, xác suất hoặc giá trị dự đoán |
| Điểm mạnh | Minh bạch, dễ truy vết | Bảo đảm điều kiện cứng nếu có nghiệm đúng | Thể hiện rủi ro, hỗ trợ quyết định | Học quan hệ phức tạp từ dữ liệu |
| Rủi ro chính | Thiếu ngoại lệ, xung đột luật | Vô nghiệm, chi phí giải lớn | Giả định sai, xác suất kém hiệu chỉnh | Nhãn kém, rò rỉ dữ liệu, khó khái quát |
| Kiểm tra trọng tâm | Đúng chính sách và ca biên | Tính khả thi và chất lượng mục tiêu | Độ hiệu chỉnh và sai số xác suất | Chất lượng trên dữ liệu chưa thấy, theo nhóm và theo thời gian |

### Quy trình lựa chọn trong thực hành

Hãy hỏi theo thứ tự:

1. **Có quy định rõ, bắt buộc và xác định được đầu ra bằng suy luận không?** Hãy mã hóa phần đó thành luật và kiểm thử các ngoại lệ.
2. **Có phải đồng thời lựa chọn nhiều biến dưới giới hạn nguồn lực và quan hệ phụ thuộc không?** Hãy lập biến, miền giá trị và ràng buộc; xác định bài toán cần nghiệm bất kỳ hay nghiệm tối ưu.
3. **Có kết quả không chắc chắn, nhiều kịch bản hoặc chi phí phụ thuộc rủi ro không?** Hãy mô tả sự kiện ngẫu nhiên và đại lượng xác suất cần ước lượng.
4. **Có lịch sử đầu vào–kết quả đủ tin cậy để học quy luật không?** Hãy định nghĩa nhãn, đặc trưng, cách chia dữ liệu và phép đánh giá ngoài mẫu.
5. **Có nhiều câu trả lời “có” không?** Hãy kết hợp các biểu diễn theo chức năng: luật kiểm tra tính hợp lệ, bộ giải tìm phương án, mô hình học máy ước lượng rủi ro, và tiêu chí kinh doanh lựa chọn cuối cùng.

Không nên ép mọi yêu cầu vào học máy. Nếu phí giao hàng hoàn toàn theo biểu phí đã biết, huấn luyện mô hình đoán phí tạo ra sai số không cần thiết. Ngược lại, nếu dự đoán giao muộn trong môi trường biến động, một bộ luật cố định có thể không nắm được các mối quan hệ phức tạp từ dữ liệu. Cũng không nên để mô hình dự đoán tự do “học” một ràng buộc cứng mà hệ thống buộc phải tuân thủ.

## 7. Ví dụ tích hợp: từ yêu cầu giao hàng đến hệ thống hỗ trợ quyết định

Giả sử doanh nghiệp muốn vừa phân công đơn hợp lệ vừa giảm nguy cơ giao trễ. Ta có thể thiết kế các bước:

1. **Luật nghiệp vụ:** nếu địa chỉ chưa được xác minh thì chuyển đơn sang trạng thái cần kiểm tra; các đơn đã hợp lệ mới được đưa vào kế hoạch giao.
2. **Ràng buộc:** mỗi đơn đã hợp lệ được phân cho một nhân viên đủ điều kiện; không vượt số đơn, ca làm hoặc năng lực vận chuyển.
3. **Dữ liệu gán nhãn:** từ các chuyến giao đã hoàn tất, tạo nhãn trễ/đúng hạn và đặc trưng có tại thời điểm lập kế hoạch.
4. **Xác suất:** với từng phương án phân công ứng viên, mô hình đã đánh giá trên dữ liệu tương lai giả lập ước lượng `p_o = P(đơn o đến muộn | phương án và thông tin hiện có)`.
5. **Quyết định:** trong số các phương án thỏa ràng buộc cứng, chọn phương án có chi phí vận hành và chi phí giao muộn kỳ vọng phù hợp mục tiêu.

```mermaid
flowchart TD
    A["Đơn hàng và thông tin hiện có"] --> B["Áp luật để xác định đơn đủ điều kiện"]
    B --> C["Tạo phương án thỏa các ràng buộc cứng"]
    C --> D["Dùng mô hình học từ nhãn lịch sử để ước lượng xác suất trễ"]
    D --> E["So sánh chi phí và rủi ro của các phương án"]
    E --> F["Chọn phương án hợp lệ, theo dõi kết quả thực tế"]
    F --> G["Ghi nhận kết quả để đánh giá và cập nhật mô hình"]
```

Với ví dụ phân công ở mục 3, cả hai phương án **(A → X, B → X, C → Y)** và **(A → X, B → Y, C → Y)** đều hợp lệ. Giả sử mô hình đã được đánh giá phù hợp và dự đoán rủi ro giao muộn của đơn B là **0,40 nếu giao cho X** và **0,15 nếu giao cho Y**; chi phí vận hành và các rủi ro khác bằng nhau. Khi đó phương án giao B cho Y đáng ưu tiên hơn, và vẫn thỏa giới hạn mỗi nhân viên tối đa hai đơn. Các giá trị 0,40 và 0,15 ở đây chỉ để minh họa phép so sánh.

Nếu muốn quy rủi ro về tiền, có thể đặt chi phí kỳ vọng:

\[
\text{Chi phí kỳ vọng} =
\text{Chi phí vận hành}
+ \sum_o P(L_o=1\mid\text{phương án})\times C_o
\]

trong đó `C_o` là chi phí phát sinh khi đơn `o` đến muộn. Công thức dùng tính tuyến tính của kỳ vọng cho tổng chi phí giao muộn; không cần giả định các đơn độc lập để cộng kỳ vọng. Tuy nhiên, phải bảo đảm dự đoán có tính đến **phương án phân công đang xét**, đặc trưng tồn tại ở thời điểm lập kế hoạch và xác suất được kiểm chứng trên dữ liệu phù hợp. Nếu một nhân viên nhận thêm đơn khiến thời gian giao thay đổi, mô hình cần phản ánh tác động này; nếu không, tối ưu trên điểm dự đoán có thể chọn sai.

### Cần kiểm tra điều gì trước khi vận hành?

- **Luật:** áp dụng đúng phiên bản chính sách, xử lý ca thiếu dữ liệu và trường hợp sát ngưỡng.
- **Ràng buộc:** mọi phương án được chọn đều hợp lệ; khi vô nghiệm, trả nguyên nhân hoặc gợi ý thay đổi điều kiện mềm.
- **Mô hình học:** nhãn và đặc trưng không rò rỉ thông tin tương lai; hiệu năng được đo trên khoảng thời gian chưa dùng huấn luyện và theo các nhóm quan trọng.
- **Xác suất:** kiểm tra hiệu chỉnh và chi phí quyết định ở các ngưỡng; đo lại khi mô hình hoạt động trong điều kiện mới.
- **Toàn hệ thống:** so sánh với quy trình phân công gốc trên dữ liệu thực tế; theo dõi chi phí, tỷ lệ giao muộn và trường hợp ngoại lệ. Thay đổi cách phân công có thể làm phân phối dữ liệu tương lai khác với lịch sử.

## 8. Các nhầm lẫn thường gặp

**“Có nhiều điều kiện thì cứ viết nhiều luật.”** Nếu cần tìm tổ hợp thỏa đồng thời hàng trăm điều kiện, đây thường là bài toán ràng buộc. Luật phù hợp để phát biểu những điều kiện đã biết; bộ giải phù hợp để tìm tổ hợp thỏa tất cả điều kiện.

**“Mô hình ra nhãn 0/1 thì chắc chắn đúng hoặc sai.”** Một nhãn là kết quả quyết định ở một ngưỡng; độ tin cậy và chi phí của sai lầm vẫn cần được xem xét. Mô hình xác suất giúp chọn ngưỡng theo rủi ro, nhưng xác suất đó phải được kiểm chứng.

**“Có dữ liệu nghĩa là phải dùng học máy.”** Nếu một quy tắc nghiệp vụ là chính xác và bắt buộc, diễn đạt thẳng bằng luật thường đơn giản và đáng tin cậy hơn. Học máy phù hợp để ước lượng mối quan hệ không được quy định sẵn từ những ví dụ đủ chất lượng.

**“Dữ liệu lịch sử phản ánh đầy đủ tương lai.”** Hành vi người dùng, thời tiết, quy trình phân công và địa bàn có thể đổi. Cần tách dữ liệu theo thời gian khi phù hợp, xem sai số trên nhóm mới và theo dõi độ lệch khi vận hành.

**“Tối ưu sẽ tự đảm bảo công bằng hoặc an toàn.”** Bộ giải chỉ tối ưu điều được mô tả. Nếu tính hợp lệ, giới hạn an toàn hay yêu cầu phân bổ công bằng chưa được phát biểu thành ràng buộc hoặc mục tiêu có thể đo được, hệ thống không thể tự bảo đảm chúng.

## 9. Tự luyện tập và đối chiếu

**Bài 1 — Chọn biểu diễn chính.** Với mỗi yêu cầu, hãy chọn điểm xuất phát phù hợp nhất:

1. Nhà trường cần xếp các lớp vào phòng, mỗi phòng không vượt sức chứa và một giảng viên không dạy hai lớp cùng giờ.
2. Ứng dụng chỉ cho phép tạo tài khoản khi người dùng đã xác nhận địa chỉ email.
3. Nhà kho muốn biết khả năng thiếu hàng trong tuần tới khi nhu cầu chưa chắc chắn.
4. Doanh nghiệp có dữ liệu lịch sử gồm thuộc tính giao dịch và nhãn gian lận/không gian lận; muốn nhận diện giao dịch mới.

**Bài 2 — Tách thành phần.** Với hệ thống phân công giao hàng ở mục 7, hãy nêu một ràng buộc cứng, một mục tiêu tối ưu, một đặc trưng được biết trước lúc phân công và một biến không được dùng làm đặc trưng vì gây rò rỉ dữ liệu.

**Bài 3 — Phản biện mô hình.** Một nhóm huấn luyện bộ phân loại giao muộn và đạt accuracy 98%. Trong tập kiểm tra chỉ 2% đơn thực sự giao muộn. Có thể kết luận mô hình tốt không? Bạn cần thêm chỉ số và kiểm tra nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** (1) ràng buộc; (2) luật; (3) xác suất; (4) học có giám sát trên dữ liệu gán nhãn. Bài (3) cũng có thể dùng dữ liệu gán nhãn để học xác suất nếu có lịch sử.
- **Bài 2:** Ràng buộc cứng: mỗi đơn đúng một nhân viên phù hợp. Mục tiêu: giảm tổng quãng đường hoặc chi phí giao muộn kỳ vọng. Đặc trưng hợp lệ: quãng đường dự kiến tại thời điểm lập kế hoạch. Đặc trưng rò rỉ: thời điểm giao thực tế của chính đơn đang cần dự đoán.
- **Bài 3:** Chưa thể kết luận. Mô hình dự đoán mọi đơn “không muộn” cũng đạt accuracy 98% nhưng không phát hiện được đơn giao muộn nào. Cần xem ma trận nhầm lẫn, recall/precision của lớp giao muộn, PR-AUC và phép đo hiệu chỉnh nếu dùng xác suất; đồng thời kiểm tra chia dữ liệu theo thời gian, các nhóm hiếm và chi phí của cảnh báo nhầm/bỏ sót.

</details>

## Kết luận

Lựa chọn biểu diễn là bước nối giữa **bài toán thực tế** và **kỹ thuật giải quyết**:

- **Luật** khi tri thức quyết định đã rõ và có thể diễn đạt tường minh.
- **Ràng buộc** khi cần tìm hoặc tối ưu một tổ hợp quyết định phải thỏa nhiều điều kiện.
- **Xác suất** khi cần biểu diễn bất định và quyết định theo rủi ro.
- **Dữ liệu gán nhãn** khi muốn học quan hệ từ ví dụ để dự đoán trên trường hợp mới.

Một cách mô hình hóa tốt chỉ được xem là phù hợp khi đầu ra trả lời đúng nhu cầu, ràng buộc bắt buộc được bảo vệ, nguồn dữ liệu đáng tin cậy và cách đánh giá phản ánh điều kiện sẽ gặp trong thực tế.
