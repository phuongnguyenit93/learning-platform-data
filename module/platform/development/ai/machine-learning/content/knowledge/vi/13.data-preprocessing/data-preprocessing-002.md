# Phân biệt các cơ chế dữ liệu thiếu và lựa chọn cách xử lý

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **giá trị thiếu** với giá trị 0, giá trị không áp dụng, lỗi ghi nhận và nhãn chưa được quan sát.
2. Giải thích ba cơ chế thiếu dữ liệu **MCAR, MAR và MNAR** bằng xác suất và tình huống thực tế.
3. Phân tích tỷ lệ, mẫu hình thiếu và mối liên hệ giữa trạng thái thiếu với các biến đã quan sát.
4. Lựa chọn có căn cứ giữa loại bỏ bản ghi, điền giá trị, thêm cờ thiếu, mô hình hóa trực tiếp hoặc phân tích độ nhạy.
5. Xây dựng pipeline tiền xử lý tránh **data leakage**, chỉ học tham số điền thiếu từ tập huấn luyện.
6. Đánh giá tác động của cách xử lý dữ liệu thiếu lên chất lượng dự đoán, độ ổn định và khả năng khái quát hóa.

Bài thuộc chương **Tiền xử lý dữ liệu** của module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Dữ liệu thiếu không chỉ là một vấn đề kỹ thuật cần lấp ô trống: cơ chế tạo ra sự thiếu vắng có thể mang thông tin về đối tượng, quy trình thu thập và chính biến mục tiêu.

## 1. Dữ liệu thiếu là gì?

Một trường dữ liệu được xem là **thiếu (missing)** khi giá trị đúng của nó không có sẵn trong bản ghi tại thời điểm phân tích. Ví dụ trong nền tảng học trực tuyến:

- Học viên chưa từng làm bài kiểm tra nên chưa có điểm.
- Thiết bị mất kết nối nên không gửi được sự kiện hoạt động.
- Người học bỏ qua câu hỏi về thời gian tự học.
- Một nguồn dữ liệu mới chưa đồng bộ thông tin của một số khóa học.

Các tình huống trên đều có thể được biểu diễn bằng `NaN`, `NULL` hoặc một mã đặc biệt, nhưng **không có cùng ý nghĩa**. Cần xác định nguyên nhân trước khi quyết định xử lý.

### 1.1. Phân biệt thiếu với những giá trị hợp lệ khác

| Giá trị trong dữ liệu | Ý nghĩa có thể có | Cách hiểu |
|---|---|---|
| `0` | Không có lần truy cập, số bài hoàn thành bằng 0 | Giá trị số hợp lệ nếu hệ thống xác nhận đã đo |
| `NaN` / `NULL` | Không biết, không được ghi nhận hoặc không áp dụng | Cần tìm nguyên nhân |
| `-1` | Mã quy ước cho thiếu hoặc một giá trị thực | Chỉ coi là thiếu khi hợp đồng dữ liệu xác nhận |
| Chuỗi rỗng `""` | Người dùng bỏ trống, lỗi import hoặc dữ liệu rỗng hợp lệ | Cần chuẩn hóa theo schema |
| `N/A` | Không áp dụng hoặc không có câu trả lời | Có thể khác với “đáng lẽ có nhưng không thu được” |
| `0.0` phút | Có đo và kết quả thực sự bằng 0 | Không được tự đổi thành thiếu |

Ví dụ: số phút học bằng 0 có thể nghĩa là hệ thống ghi nhận người học không học trong ngày. Nhưng nếu log bị mất thì số phút học **không được biết**. Gán cả hai về 0 khiến mô hình không thể phân biệt hành vi thật với lỗi thu thập.

### 1.2. Phân loại nguyên nhân trước khi xử lý

Một checklist nguyên nhân ban đầu:

- **Không thu thập:** trường không được hỏi hoặc cảm biến không được bật.
- **Người dùng không trả lời:** bỏ qua câu hỏi hoặc từ chối cung cấp.
- **Không áp dụng:** đối tượng không có thuộc tính đó theo nghiệp vụ.
- **Không phát sinh:** sự kiện chưa từng xảy ra.
- **Lỗi kỹ thuật:** đồng bộ, parsing, logging, join hoặc ETL bị lỗi.
- **Chưa đến thời điểm có thể biết:** dữ liệu tương lai hoặc nhãn chưa đủ thời gian quan sát.

Không phải mọi loại thiếu đều nên được điền bằng trung vị. Ví dụ một trường “điểm bài thi cuối khóa” bị thiếu vì học viên **chưa đến kỳ thi** khác với trường bị mất do lỗi nhập liệu.

## 2. Ba cơ chế thiếu dữ liệu MCAR, MAR và MNAR

Để mô tả cơ chế thiếu, gọi:

- \(X\): giá trị cần phân tích, có thể đang bị thiếu.
- \(Z\): các biến khác đã quan sát được.
- \(R\): chỉ báo thiếu, quy ước \(R=1\) nếu \(X\) được quan sát và \(R=0\) nếu \(X\) bị thiếu.

Phân biệt ba cơ chế dựa trên việc **xác suất được quan sát** phụ thuộc vào thông tin nào.

### 2.1. MCAR — Missing Completely At Random

**MCAR (thiếu hoàn toàn ngẫu nhiên)** có nghĩa việc một giá trị bị thiếu không phụ thuộc vào giá trị đó và cũng không phụ thuộc các biến khác trong mô hình:

\[
P(R\mid X,Z)=P(R).
\]

Ví dụ gần với MCAR: một số bản ghi bị mất ngẫu nhiên do một sự cố truyền tải ngắn, và sự cố này không liên quan đến học viên, khóa học, thiết bị, điểm số hay hành vi.

Hệ quả:

- Tập bản ghi đầy đủ có thể vẫn đại diện cho quần thể về mặt kỳ vọng nếu giả định MCAR thực sự đúng.
- Phân tích chỉ trên bản ghi đầy đủ thường không gây sai lệch do cơ chế thiếu, nhưng **giảm cỡ mẫu và hiệu quả thống kê**.
- MCAR không có nghĩa dữ liệu bị thiếu ít, cũng không có nghĩa việc bỏ bản ghi luôn là lựa chọn tốt nhất.

### 2.2. MAR — Missing At Random

**MAR (thiếu ngẫu nhiên có điều kiện)** nghĩa là sau khi đã biết các biến quan sát được \(Z\), xác suất thiếu không còn phụ thuộc vào giá trị đang thiếu \(X\):

\[
P(R\mid X,Z)=P(R\mid Z).
\]

Ví dụ: học viên dùng điện thoại đời cũ có tỷ lệ không đồng bộ được trường “thời lượng học” cao hơn; nhưng trong từng nhóm thiết bị đã biết, việc thiếu không phụ thuộc vào thời lượng học thực tế. Khi đó trạng thái thiết bị là biến quan sát giúp giải thích cơ chế thiếu.

Hệ quả:

- Bỏ toàn bộ bản ghi thiếu có thể làm sai lệch phân phối nếu trạng thái thiếu liên quan đến các biến đã quan sát.
- Có thể cân nhắc điền thiếu có điều kiện, multiple imputation, inverse probability weighting hoặc mô hình hóa thích hợp.
- MAR là **giả định về cơ chế dữ liệu**, không thể được chứng minh chắc chắn chỉ bằng một kiểm định trên dữ liệu quan sát.

### 2.3. MNAR — Missing Not At Random

**MNAR (thiếu không ngẫu nhiên)** xảy ra khi xác suất thiếu còn phụ thuộc vào chính giá trị đang thiếu, ngay cả sau khi đã điều kiện hóa trên những biến quan sát:

\[
P(R\mid X,Z)\ \text{vẫn phụ thuộc vào }X.
\]

Ví dụ: học viên có thời gian tự học rất thấp ngại khai báo thời lượng học, nên người có thời lượng thấp có xác suất bỏ trống câu hỏi cao hơn ngay cả khi đã biết khóa học và thiết bị.

Hệ quả:

- Trung bình của nhóm quan sát được có thể khác đáng kể nhóm bị thiếu.
- Điền trung vị hoặc hồi quy từ những biến quan sát có thể không sửa được sai lệch.
- Cần giả định bổ sung, dữ liệu kiểm chứng bên ngoài, mô hình selection/pattern-mixture, phân tích độ nhạy hoặc quy trình thu thập bổ sung.

**Không thể kết luận MNAR chỉ vì tỷ lệ thiếu cao.** Cơ chế MNAR nói về mối liên hệ giữa trạng thái thiếu và giá trị không quan sát; tỷ lệ thiếu cao hay thấp không tự xác định cơ chế.

### 2.4. Bảng so sánh nhanh

| Cơ chế | Xác suất thiếu phụ thuộc vào | Ví dụ | Hướng xử lý thường cân nhắc |
|---|---|---|---|
| **MCAR** | Không phụ thuộc \(X\) hay \(Z\) | Lỗi truyền tải ngẫu nhiên | Complete-case có thể không lệch nhưng mất dữ liệu; điền nếu cần hiệu quả |
| **MAR** | Biến đã quan sát \(Z\), không phụ thuộc \(X\) sau khi biết \(Z\) | Thiếu theo loại thiết bị đã biết | Điền có điều kiện, MI, IPW hoặc mô hình hóa |
| **MNAR** | Còn phụ thuộc giá trị thiếu \(X\) | Người có thời lượng thấp ngại khai báo | Mô hình MNAR, thu thập bổ sung, phân tích độ nhạy |

Không có một thuật toán điền thiếu nào tự động biến MNAR thành MAR. Cách xử lý chỉ đáng tin khi **giả định được nêu rõ và kiểm tra được mức độ nhạy của kết luận**.

## 3. Ví dụ trực quan về ba cơ chế

Giả sử trường `study_minutes` là số phút tự học mỗi ngày, còn `device_type` là loại thiết bị.

### 3.1. MCAR

Một lỗi ngẫu nhiên làm mất 5% bản ghi thời lượng tự học, phân bố như nhau ở mọi thiết bị và mọi mức thời lượng. Tỷ lệ thiếu không đổi theo `device_type` và không liên quan `study_minutes`.

Nếu giả định này hợp lý, bỏ các dòng thiếu có thể giảm số mẫu nhưng không làm nhóm quan sát bị lệch có hệ thống theo các biến nói trên.

### 3.2. MAR

Điện thoại đời cũ có ứng dụng thường bị đóng nền, nên trường thời lượng học thiếu thường xuyên hơn. Nếu `device_type` đã được quan sát đầy đủ, ta có thể mô hình hóa xác suất thiếu theo thiết bị và ước lượng thời lượng dựa trên các biến liên quan trong nhóm thiết bị.

Trong ví dụ này, cần kiểm tra thêm liệu `study_minutes` có còn ảnh hưởng tới xác suất thiếu **sau khi đã biết thiết bị và các biến quan sát khác** hay không. Nếu có, giả định MAR đơn giản chưa đủ.

### 3.3. MNAR

Người học có thời lượng tự học thấp thường không muốn khai báo; người học nhiều phút lại dễ trả lời. Ngay cả trong cùng loại thiết bị, xác suất để trống vẫn cao hơn ở nhóm thời lượng thực thấp. `study_minutes` vừa là giá trị thiếu vừa liên quan tới cơ chế thiếu.

Điền trung vị theo thiết bị có thể khiến nhóm thời lượng thấp bị ước lượng quá cao. Cần dữ liệu xác minh độc lập, khảo sát nhắc lại, hoặc phân tích độ nhạy với giả định về chênh lệch giữa nhóm thiếu và nhóm quan sát.

### 3.4. Một DAG minh họa cơ chế thiếu

~~~mermaid
flowchart LR
    Z["Loại thiết bị Z"] --> R["Được quan sát R"]
    Z --> X["Thời lượng học X"]
    X --> Rm["Giá trị X quan sát được"]
~~~

Đồ thị trên chỉ gợi ý cơ chế MAR nếu trạng thái quan sát \(R\) phụ thuộc vào \(Z\), còn \(X\) không có mũi tên vào \(R\) sau khi biết \(Z\). Với MNAR có thể có thêm mũi tên \(X\to R\). Đồ thị là **giả định mô hình hóa**, không phải kết luận tự động từ một biểu đồ tỷ lệ thiếu.

## 4. Chẩn đoán mức độ và mẫu hình thiếu

Trước khi điền, cần trả lời: **thiếu ở đâu, bao nhiêu, theo nhóm nào, cùng xuất hiện với những trường nào, và thay đổi ra sao theo thời gian?**

### 4.1. Tỷ lệ thiếu theo cột

Với bảng \(n\) dòng và \(p\) cột, tỷ lệ thiếu của cột \(j\):

\[
m_j=\frac{\#\{i:X_{ij}\text{ bị thiếu}\}}{n}.
\]

Ví dụ:

| Đặc trưng | Số dòng | Số thiếu | Tỷ lệ thiếu |
|---|---:|---:|---:|
| `study_minutes` | 1.000 | 120 | 12% |
| `quiz_score` | 1.000 | 80 | 8% |
| `device_type` | 1.000 | 15 | 1,5% |
| `age` | 1.000 | 300 | 30% |

Tỷ lệ thiếu giúp ưu tiên kiểm tra, nhưng **không quyết định cách điền**. Một cột thiếu 1% nhưng là biến mục tiêu hoặc biến pháp lý quan trọng vẫn cần xử lý cẩn trọng hơn cột thiếu 30% nhưng ít ý nghĩa.

### 4.2. Mẫu hình thiếu theo dòng

Hai cột có thể thường cùng thiếu trong một nhóm bản ghi. Ví dụ `study_minutes` và `device_type` cùng thiếu vì toàn bộ sự kiện từ một SDK không đồng bộ. Khi đó, việc điền độc lập từng cột có thể che giấu nguyên nhân chung.

Nên kiểm tra:

- Tỷ lệ dòng không thiếu trường nào.
- Tỷ lệ dòng thiếu ít nhất một trường.
- Các tổ hợp thiếu thường gặp.
- Số cột thiếu trên mỗi dòng.
- Tỷ lệ thiếu theo ngày, nguồn, khóa học, thiết bị hoặc nhóm người dùng.

### 4.3. Missingness indicator

Với mỗi cột \(X_j\), tạo chỉ báo:

\[
R_j=
\begin{cases}
1,&X_j\text{ được quan sát},\\
0,&X_j\text{ bị thiếu}.
\end{cases}
\]

Hoặc tạo `is_missing_j = 1` khi thiếu, miễn là quy ước nhất quán.

Sau đó so sánh tỷ lệ thiếu theo biến đã quan sát. Ví dụ:

| Loại thiết bị | Số mẫu | Tỷ lệ thiếu `study_minutes` |
|---|---:|---:|
| Điện thoại đời cũ | 200 | 28% |
| Điện thoại đời mới | 500 | 7% |
| Máy tính | 300 | 5% |

Chênh lệch này cho thấy trạng thái thiếu có liên quan tới loại thiết bị. Nó gợi ý cơ chế MAR nếu thiết bị giải thích được quá trình thiếu, nhưng **không chứng minh MAR**, vì thời lượng thực tế vẫn có thể ảnh hưởng xác suất trả lời.

### 4.4. Có thể kiểm định MCAR không?

Một số kiểm định như **Little's MCAR test** có thể giúp đánh giá liệu dữ liệu có mâu thuẫn với giả định MCAR hay không, trong phạm vi giả định và dữ liệu của kiểm định. Nhưng:

- Không bác bỏ MCAR **không chứng minh** MCAR đúng.
- Bác bỏ MCAR không cho biết chắc dữ liệu là MAR hay MNAR.
- Không thể phân biệt MAR với MNAR một cách tổng quát chỉ từ dữ liệu đã quan sát; cần giả định, thiết kế thu thập hoặc dữ liệu bổ sung.

Đừng biến một p-value thành nhãn cơ chế thiếu. Hãy kết hợp hiểu biết quy trình, biểu đồ, phân tích theo nhóm và kiểm tra độ nhạy.

## 5. Chọn cách xử lý theo nguyên nhân và mục tiêu

Không có chiến lược tốt nhất cho mọi loại dữ liệu. Quyết định cần dựa trên:

1. Cơ chế thiếu có khả năng xảy ra.
2. Tỷ lệ và mẫu hình thiếu.
3. Loại biến: số, phân loại, thời gian, biến mục tiêu.
4. Mục tiêu phân tích: dự đoán, ước lượng tham số, giải thích hay ra quyết định.
5. Yêu cầu triển khai: độ trễ, tính ổn định, khả năng giải thích và mức độ an toàn.

### 5.1. Loại bỏ dòng (listwise/complete-case deletion)

Loại các dòng thiếu ở một hoặc nhiều trường cần dùng.

**Ưu điểm:** đơn giản, dễ kiểm tra, không phải tự điền giá trị.

**Hạn chế:** giảm cỡ mẫu; có thể gây sai lệch khi dữ liệu không MCAR hoặc khi việc chọn dòng đầy đủ phụ thuộc vào biến mục tiêu/nhóm đối tượng.

Chỉ cân nhắc khi:

- Tỷ lệ thiếu thấp và không có dấu hiệu lệch quan trọng.
- Cơ chế MCAR hợp lý hoặc phương pháp phân tích xử lý việc chọn mẫu đúng.
- Sau khi loại bỏ, các nhóm quan trọng vẫn đủ đại diện.

Không nên dùng quy tắc “thiếu trên 20% thì xóa cột” như một luật phổ quát. Cột có tỷ lệ thiếu cao có thể vẫn rất có giá trị, còn cột thiếu thấp có thể chứa thông tin thiết yếu.

### 5.2. Loại bỏ cột

Có thể bỏ cột khi:

- Cột gần như không có thông tin trong quần thể triển khai.
- Nguồn dữ liệu không đáng tin hoặc không thể khôi phục.
- Chi phí thu thập và duy trì lớn hơn giá trị đem lại.
- Cột gây leakage hoặc không có sẵn tại thời điểm dự đoán.

Trước khi bỏ, hãy kiểm tra vai trò nghiệp vụ, mức độ thiếu theo nhóm và khả năng khôi phục. Nếu một trường thiếu vì chỉ một nguồn không đồng bộ, sửa nguồn có thể tốt hơn loại bỏ đặc trưng.

### 5.3. Điền hằng số (constant imputation)

Ví dụ:

- Số phút học thiếu được điền bằng 0 **chỉ khi** thiếu thực sự mang nghĩa “không có hoạt động” theo hợp đồng dữ liệu.
- Trường phân loại thiếu được điền thành `__MISSING__`.
- Trường “số lần nhắc” không có sự kiện có thể là 0 nếu nguồn đã xác nhận không phát sinh.

Điền hằng số giúp giữ lại dòng và làm rõ một trạng thái đặc biệt, nhưng có thể tạo ra một cụm giả trong phân phối. Với biến số liên tục, điền 0 có thể làm thay đổi trung bình, phương sai và khoảng cách giữa các mẫu.

### 5.4. Điền trung bình, trung vị hoặc mode

**Mean:** phù hợp khi phân phối tương đối đối xứng và ngoại lệ không chi phối; nhạy với outlier.

**Median:** bền vững hơn khi phân phối lệch hoặc có ngoại lệ.

**Mode:** thường dùng cho biến phân loại hoặc biến rời rạc.

Ví dụ:

| Thống kê | Giá trị (phút) |
|---|---:|
| Trung bình | 62 |
| Trung vị | 30 |

Nếu một giá trị bị thiếu trong phân phối này, điền mean sẽ đưa nó về 62 phút, còn median đưa về 30 phút. Không có lựa chọn nào tự động khôi phục giá trị thật của cá nhân; median thường ít bị chi phối bởi ngoại lệ 200.

**Hạn chế chung:** điền một giá trị duy nhất làm giảm phương sai và có thể làm suy yếu tương quan giữa các biến. Nếu mục tiêu là suy luận thống kê, không nên xem dữ liệu sau single imputation như thể giá trị điền được quan sát thật.

### 5.5. Điền theo nhóm

Ví dụ điền trung vị `study_minutes` theo `device_type` hoặc theo `course_level`. Phương pháp này có thể phản ánh sự khác biệt giữa nhóm tốt hơn median toàn cục.

Rủi ro:

- Nhóm quá nhỏ làm ước lượng không ổn định.
- Nhóm có thể không có giá trị quan sát nào.
- Dùng nhóm được tạo từ thông tin tương lai sẽ gây leakage.
- Nhóm có thể mã hóa nhạy cảm hoặc tạo khác biệt không mong muốn trong quyết định.

Nếu dùng, cần quy tắc fallback rõ ràng: median nhóm nếu đủ dữ liệu, nếu không thì median train toàn cục, hoặc một giá trị hằng số được nghiệp vụ phê duyệt.

### 5.6. Điền bằng mô hình

Một giá trị thiếu có thể được dự đoán từ những cột quan sát khác:

- **KNN imputation:** tìm các mẫu gần nhau trên các biến quan sát và dùng trung bình/giá trị phổ biến của láng giềng.
- **Iterative imputation / MICE:** lần lượt mô hình hóa từng biến thiếu theo các biến còn lại, cập nhật nhiều vòng.
- **Regression imputation:** dự đoán giá trị thiếu bằng mô hình hồi quy từ các biến khác.
- **Mô hình có xử lý thiếu trực tiếp:** một số cây tăng cường hoặc thuật toán có nhánh riêng cho giá trị thiếu.

Các phương pháp này có thể tận dụng cấu trúc dữ liệu nhưng cần nhiều giả định hơn, chi phí cao hơn và dễ rò rỉ nếu mô hình điền được fit trên toàn bộ dữ liệu.

### 5.7. Multiple imputation

**Multiple imputation (MI)** tạo nhiều bộ dữ liệu đã điền khác nhau để phản ánh bất định của giá trị bị thiếu. Sau đó thực hiện phân tích trên từng bộ và kết hợp ước lượng cùng phương sai theo quy tắc phù hợp (ví dụ Rubin's rules trong bối cảnh suy luận thống kê).

MI thường hữu ích khi mục tiêu là **ước lượng tham số và độ bất định** dưới giả định MAR phù hợp. Nó phức tạp hơn điền một lần và cần thiết kế mô hình điền đúng; không phải chỉ chạy thuật toán nhiều lần rồi lấy trung bình là đã làm MI đúng.

## 6. Lựa chọn phương pháp theo loại biến và mục tiêu

| Trường hợp | Hướng khởi đầu có thể cân nhắc | Cần tránh |
|---|---|---|
Biến số liên tục, thiếu ít, MCAR có cơ sở | Complete-case hoặc median/mean theo mục tiêu | Tự động điền 0 |
Biến số lệch mạnh, có ngoại lệ | Median, biến đổi hoặc mô hình hóa phân phối | Dùng mean mà không kiểm tra |
Biến phân loại | Mode hoặc mức `__MISSING__` | Gán mã số giả có thứ tự |
Biến đếm, số lần sự kiện | 0 nếu xác nhận không phát sinh; nếu không, indicator và mô hình phù hợp | Nhầm “không ghi nhận” với “không xảy ra” |
Chuỗi thời gian | Forward fill/interpolation chỉ khi phù hợp với thời điểm và khoảng cách; mô hình theo thời gian | Backfill từ tương lai vào quá khứ |
Biến mục tiêu \(y\) | Loại/giữ trạng thái chưa có nhãn hoặc dùng phương pháp phù hợp bài toán | Điền nhãn bằng mean/mode rồi coi là ground truth |
MNAR có khả năng cao | Thu thập bổ sung, mô hình MNAR, sensitivity analysis | Giả định median/mean đã loại hết sai lệch |
Biến có cấu trúc “không áp dụng” | Mã hóa trạng thái riêng hoặc thiết kế lại schema | Ép thành giá trị số bình thường |

## 7. Missingness indicator: khi nào trạng thái thiếu cũng mang thông tin?

Giả sử thời lượng học thiếu thường xuyên hơn ở người dùng điện thoại đời cũ. Khi điền median, mô hình chỉ thấy một giá trị được điền và có thể mất tín hiệu rằng bản ghi ban đầu đã thiếu.

Tạo thêm:

\[
M_{\text{study}}=
\begin{cases}
1,&\text{study\_minutes bị thiếu},\\
0,&\text{study\_minutes được quan sát}.
\end{cases}
\]

Sau đó mô hình dùng cả `study_minutes_imputed` và `study_minutes_missing`.

**Ưu điểm:** giữ thông tin về quy trình quan sát; đôi khi cải thiện dự đoán khi trạng thái thiếu liên quan tới mục tiêu.

**Rủi ro:** trạng thái thiếu có thể là proxy cho thiết bị, vùng địa lý, khả năng tiếp cận hoặc nhóm nhạy cảm. Mô hình có thể học cách đối xử khác biệt với những nhóm này. Cần kiểm tra hiệu năng và tác động theo nhóm, quyền riêng tư và tính hợp lệ nghiệp vụ.

Indicator không tự sửa sai lệch MNAR. Nó chỉ cung cấp thêm thông tin về **việc có quan sát hay không**; giá trị thực vẫn chưa được biết.

## 8. Xử lý dữ liệu thiếu trong chuỗi thời gian

Với dữ liệu theo thời gian, vị trí của giá trị thiếu quan trọng không kém giá trị của nó.

### 8.1. Forward fill

Lấy giá trị quan sát gần nhất trong quá khứ để điền:

~~~text
Thời gian:  t1   t2   t3   t4   t5
Giá trị:    10   12   NA   NA   15
Forward:    10   12   12   12   15
~~~

Có thể phù hợp với trạng thái tồn tại liên tục (ví dụ trạng thái đăng ký) nếu nghiệp vụ cho phép giữ trạng thái cho đến lần cập nhật mới. Không nên áp dụng cho số phút học mỗi ngày nếu không có hoạt động mới; forward fill sẽ tạo ra hành vi giả.

### 8.2. Interpolation

Nội suy tuyến tính giữa hai điểm quan sát:

~~~text
Thời gian:       t1   t2   t3   t4   t5
Giá trị:         10   NA   NA   NA   18
Nội suy:         10   12   14   16   18
~~~

Phương pháp này sử dụng **điểm tương lai t5** để điền các giá trị ở t2–t4. Điều đó có thể hợp lý trong phân tích mô tả offline khi toàn bộ chuỗi đã hoàn tất, nhưng **không hợp lệ** nếu mô phỏng dự đoán trực tuyến tại t2 hoặc t3. Khi dự đoán theo thời gian thực, chỉ được dùng dữ liệu đã biết tại cutoff.

### 8.3. Giới hạn khoảng điền

Ngay cả forward fill cũng nên có giới hạn thời gian:

- Trạng thái cập nhật cách đây 1 giờ có thể còn đáng tin.
- Trạng thái cập nhật cách đây 90 ngày có thể đã lỗi thời.

Lưu thêm `age_of_last_observation` hoặc indicator quá hạn có thể giúp mô hình phân biệt dữ liệu mới và dữ liệu cũ. Quy tắc giới hạn phải dựa trên chu kỳ cập nhật của nguồn.

## 9. Tránh data leakage trong bước điền thiếu

Một lỗi rất phổ biến là tính median trên toàn bộ dữ liệu trước khi tách train/test:

~~~python
# SAI: thống kê điền thiếu đã nhìn cả validation/test.
median_all = df["study_minutes"].median()
df["study_minutes"] = df["study_minutes"].fillna(median_all)
~~~

Nếu validation/test có phân phối khác train, giá trị median đã mang thông tin từ tập đánh giá. Ngay cả khi không dùng nhãn, đây vẫn là một dạng **rò rỉ từ tập đánh giá vào quy trình tiền xử lý**, làm phép đánh giá không còn phản ánh đúng tình huống triển khai.

Quy trình đúng:

1. Chia train/validation/test theo thiết kế phù hợp bài toán.
2. **Fit** imputer trên train.
3. Dùng cùng imputer đã fit để **transform** train, validation và test.
4. Mọi lựa chọn chiến lược, tham số, số láng giềng hoặc mô hình điền được quyết định bằng train/validation; không tinh chỉnh theo test.

~~~mermaid
flowchart TD
    A["Dữ liệu thô"] --> B["Tách train / validation / test"]
    B --> C["Fit imputer chỉ trên train"]
    C --> D["Transform train"]
    C --> E["Transform validation"]
    C --> F["Transform test"]
    D --> G["Huấn luyện mô hình"]
    E --> H["Chọn cấu hình"]
    G --> H
    H --> I["Khóa pipeline"]
    I --> J["Đánh giá test một lần theo kế hoạch"]
~~~

Với cross-validation, imputer phải được fit lại **bên trong từng fold**. Dùng `Pipeline` giúp thao tác này nhất quán hơn so với tự điền trước rồi mới gọi cross-validation.

## 10. Thực hành với Python và scikit-learn

Ví dụ dưới đây dự đoán học viên có nguy cơ ngừng hoạt động. Dữ liệu là minh họa, các trường số đã được giả định là đặc trưng có thể sử dụng tại thời điểm dự đoán. Trong ứng dụng thật, cần kiểm tra thời điểm khả dụng và định nghĩa nhãn trước khi chạy pipeline.

### 10.1. Quan sát tỷ lệ thiếu bằng pandas

~~~python
import pandas as pd
import numpy as np

df = pd.DataFrame({
    "study_minutes": [20, np.nan, 35, 10, np.nan, 50, 25, 40],
    "overdue_tasks": [0, 2, np.nan, 1, 3, 0, 1, np.nan],
    "device_type": [
        "mobile", "mobile", "desktop", None,
        "mobile", "desktop", "desktop", "mobile"
    ],
    "inactive_next_7d": [0, 1, 0, 1, 1, 0, 0, 1],
})

missing_rate = df.isna().mean().sort_values(ascending=False)
print(missing_rate)

row_missing_count = df.isna().sum(axis=1)
print(row_missing_count)

# So sánh tỷ lệ thiếu theo một biến quan sát được.
print(
    df.assign(study_missing=df["study_minutes"].isna())
      .groupby("device_type", dropna=False)["study_missing"]
      .mean()
)
~~~

Các phép tính trên chỉ mô tả dữ liệu quan sát; chúng không đủ để kết luận MCAR, MAR hay MNAR. Cần kết hợp quy trình thu thập và kiến thức miền.

### 10.2. Điền số và biến phân loại bằng Pipeline

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression

numeric_features = ["study_minutes", "overdue_tasks"]
categorical_features = ["device_type"]

numeric_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(
        strategy="median",
        add_indicator=True,
    )),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(
        strategy="constant",
        fill_value="__MISSING__",
        add_indicator=True,
    )),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(transformers=[
    ("num", numeric_pipeline, numeric_features),
    ("cat", categorical_pipeline, categorical_features),
])

model = Pipeline(steps=[
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(max_iter=1000)),
])

X = df[numeric_features + categorical_features]
y = df["inactive_next_7d"]
~~~

Pipeline trên:

- Điền số bằng **median của train** và thêm indicator cho những cột số có thiếu trong lúc fit.
- Điền cột phân loại bằng một mức riêng `__MISSING__`, sau đó one-hot encode.
- Chuẩn hóa biến số sau khi điền.
- Fit bộ phân loại cùng các bước tiền xử lý trong một pipeline.

`add_indicator=True` của `SimpleImputer` tạo indicator cho những đặc trưng **đã có giá trị thiếu khi fit**. Nếu một cột hoàn toàn không thiếu trong train nhưng bắt đầu thiếu ở production, indicator tương ứng có thể không được tạo. Với hệ thống cần schema indicator cố định, hãy tạo các cột cờ thiếu tường minh trong transformer hoặc pipeline riêng và kiểm tra đầu vào.

### 10.3. Chia dữ liệu và fit pipeline

Với ví dụ nhỏ, có thể minh họa chia train/test ngẫu nhiên:

~~~python
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score

X_train, X_test, y_train, y_test = train_test_split(
    X, y,
    test_size=0.25,
    random_state=42,
    stratify=y,
)

model.fit(X_train, y_train)

predictions = model.predict(X_test)
probabilities = model.predict_proba(X_test)[:, 1]

print(classification_report(y_test, predictions))
if y_test.nunique() == 2:
    print("ROC-AUC:", roc_auc_score(y_test, probabilities))
else:
    print("ROC-AUC không xác định: test chỉ có một lớp")
~~~

**Không dùng cách chia ngẫu nhiên này cho mọi bài toán.** Với dự đoán hành vi tương lai, cần chia theo thời gian và bảo đảm nhãn của mẫu train đã đủ trưởng thành trước mốc huấn luyện. Với nhiều snapshot trên cùng học viên, cần cân nhắc phụ thuộc theo người học và cách chia phản ánh đúng mục tiêu triển khai.

Tập ví dụ chỉ có 8 dòng nên metric có thể rất bất ổn; đoạn mã minh họa cách nối pipeline, **không phải bằng chứng** mô hình đạt chất lượng tốt. Khi test chỉ có một lớp, ROC-AUC không xác định; cần kiểm tra số mẫu và phân phối nhãn trước khi tính.

### 10.4. So sánh một vài chiến lược điền thiếu

Để so sánh, giữ nguyên:

- Cùng cách chia train/validation/test.
- Cùng thuật toán dự đoán và thước đo.
- Cùng ngân sách tìm kiếm siêu tham số.
- Imputer luôn fit trong từng fold train.

Ví dụ các ứng viên:

~~~python
imputers = {
    "median": SimpleImputer(strategy="median"),
    "mean": SimpleImputer(strategy="mean"),
    "constant_zero": SimpleImputer(
        strategy="constant", fill_value=0
    ),
}
~~~

Không nên so sánh median điền trên train với mean điền trên toàn bộ dữ liệu. Khác biệt điểm số khi đó có thể đến từ leakage chứ không phải phương pháp.

### 10.5. Mã kiểm tra đầu vào thiếu trong production

~~~python
def validate_missingness(data, allowed_columns, max_missing_rate=0.30):
    if list(data.columns) != list(allowed_columns):
        raise ValueError("Schema hoặc thứ tự cột không đúng")

    rates = data.isna().mean()
    too_missing = rates[rates > max_missing_rate]
    if not too_missing.empty:
        raise ValueError(
            "Tỷ lệ thiếu vượt ngưỡng: "
            + too_missing.to_dict().__str__()
        )
    return rates

allowed = numeric_features + categorical_features
rates = validate_missingness(X, allowed, max_missing_rate=0.50)
print(rates)
~~~

Ngưỡng 50% ở lời gọi trên chỉ là **giá trị minh họa**. Trong vận hành, ngưỡng cảnh báo phải được đặt theo baseline của nguồn, mức độ quan trọng của trường và tác động nếu thiếu tăng đột biến. Một cột có tỷ lệ thiếu thấp nhưng là khóa định danh hoặc trường kiểm soát quan trọng có thể cần kiểm tra nghiêm ngặt hơn.

## 11. Đánh giá tác động của cách xử lý thiếu

Không chỉ hỏi mô hình có điểm số cao hơn không. Hãy đánh giá ít nhất bốn mặt.

### 11.1. Hiệu quả dự đoán

Với phân loại, có thể theo dõi:

- Precision, recall, F1 theo lớp.
- ROC-AUC và PR-AUC khi có điểm dự đoán liên tục và tập đánh giá phù hợp.
- Log loss hoặc Brier score nếu chất lượng xác suất quan trọng.
- Confusion matrix tại ngưỡng quyết định thực tế.

Với hồi quy:

- MAE, RMSE.
- Sai số theo nhóm có tỷ lệ thiếu khác nhau.
- Sai số theo thời gian hoặc nguồn dữ liệu.

Một chiến lược có thể tăng accuracy nhưng làm recall nhóm cần hỗ trợ giảm; cần chọn metric theo chi phí nghiệp vụ.

### 11.2. Độ ổn định

Thử nhiều seed hoặc nhiều lần chia dữ liệu phù hợp để xem kết quả có biến động không. Nếu cách điền KNN thay đổi mạnh khi tập train thay đổi nhẹ, cần cân nhắc tính ổn định và chi phí duy trì.

### 11.3. Tác động theo nhóm

So sánh:

- Tỷ lệ thiếu theo thiết bị, khóa học, thời gian, khu vực hoặc nhóm liên quan.
- Tỷ lệ loại bỏ mẫu theo từng nhóm.
- Sai số dự đoán và calibration theo nhóm.
- Tỷ lệ cờ thiếu và cách mô hình sử dụng chúng.

Không nên xem chênh lệch là lỗi của cá nhân; có thể đó là tín hiệu về **nguồn dữ liệu không công bằng hoặc quy trình thu thập không đồng đều**.

### 11.4. Chi phí vận hành

| Cách xử lý | Chi phí thường gặp |
|---|---|
Constant/mean/median | Thấp, dễ chạy và giám sát |
Group imputation | Cần quản lý thống kê theo nhóm và fallback |
KNN | Có thể tốn thời gian và bộ nhớ khi dữ liệu lớn |
Iterative/MICE | Nhiều lần fit, cần kiểm tra hội tụ và tính ổn định |
Model-native missing | Phụ thuộc thuật toán, phiên bản và cách xử lý nội bộ |
Thu thập bổ sung | Tốn chi phí sản phẩm/nguồn dữ liệu nhưng có thể cải thiện chất lượng nền tảng |

Một cách điền có điểm số tốt hơn một chút nhưng tăng độ trễ và làm khó giải thích có thể không phù hợp hệ thống thời gian thực.

## 12. Phân tích sâu hơn khi nghi ngờ MNAR

Với MNAR, phân phối của nhóm bị thiếu không thể được khôi phục đầy đủ chỉ từ các giá trị quan sát nếu không có giả định bổ sung. Một số hướng:

### 12.1. Thu thập xác minh một phần nhóm thiếu

Chọn ngẫu nhiên một phần người không trả lời để liên hệ lại bằng kênh khác. Nếu nhóm này cung cấp giá trị, có thể đánh giá xem người không trả lời ban đầu khác nhóm trả lời ra sao.

Mẫu xác minh cần được chọn và ghi nhận đúng quy trình; nếu chỉ liên hệ những người dễ tiếp cận, sai lệch có thể vẫn tồn tại.

### 12.2. Selection model

Mô hình hóa đồng thời:

\[
P(X,R)=P(X)P(R\mid X).
\]

Phần \(P(R\mid X)\) biểu diễn xác suất một giá trị được quan sát phụ thuộc vào chính giá trị đó. Cần tham số hoặc thông tin bổ sung để nhận dạng mô hình; dữ liệu quan sát đơn thuần thường không đủ.

### 12.3. Pattern-mixture model

Mô hình hóa phân phối \(X\) riêng theo mẫu hình thiếu \(R\), ví dụ:

\[
P(X\mid R=1)\quad\text{và}\quad P(X\mid R=0).
\]

Nhóm \(R=0\) không có dữ liệu trực tiếp về \(X\), nên cần giả định cách phân phối của họ khác nhóm quan sát bao nhiêu. Những giả định này phải được kiểm tra bằng phân tích độ nhạy.

### 12.4. Sensitivity analysis

Một cách đơn giản là giả định trung bình nhóm thiếu thấp hơn nhóm quan sát một lượng \(\delta\), rồi thử nhiều giá trị \(\delta\):

\[
E[X\mid R=0]=E[X\mid R=1]-\delta.
\]

Nếu kết luận thay đổi mạnh chỉ với một \(\delta\) nhỏ, kết luận phụ thuộc đáng kể vào giả định về MNAR. Hãy báo cáo khoảng kết quả qua nhiều kịch bản thay vì chọn một giả định thuận tiện nhất.

**Không có một phép điền tự động nào loại bỏ được sự không nhận dạng của MNAR.** Trong nhiều tình huống, thu thập bổ sung hoặc thiết kế nghiên cứu tốt hơn là giải pháp có giá trị nhất.

## 13. Checklist chọn cách xử lý

Trước khi chốt pipeline, hãy trả lời:

1. **Trường nào thiếu?** Tỷ lệ theo cột, dòng và nhóm ra sao?
2. **Vì sao thiếu?** Không thu thập, không áp dụng, chưa xảy ra, lỗi kỹ thuật hay người dùng không trả lời?
3. **Cơ chế nào hợp lý?** MCAR, MAR hay MNAR; giả định dựa trên dữ liệu và kiến thức nào?
4. **Biến có đúng thời điểm?** Có được biết tại thời điểm dự đoán không?
5. **Mục tiêu phân tích là gì?** Dự đoán, suy luận thống kê, ước lượng nhân quả hay quyết định?
6. **Có cần giữ mẫu?** Loại dòng/cột có làm lệch nhóm hoặc giảm quá nhiều dữ liệu không?
7. **Cách điền có giả định gì?** Mean, median, KNN, MICE hay model-native có phù hợp?
8. **Có indicator không?** Việc thiếu có mang thông tin và có rủi ro proxy không?
9. **Fit ở đâu?** Imputer có được fit chỉ trên train và bên trong từng fold không?
10. **Đánh giá ra sao?** Có baseline, metric theo mục tiêu, phân tích nhóm và nhiều lần thử phù hợp không?
11. **Có xử lý MNAR?** Có dữ liệu xác minh hoặc sensitivity analysis khi cần không?
12. **Vận hành thế nào?** Có giám sát tỷ lệ thiếu, schema, nguồn, độ trễ và cơ chế fallback không?

## 14. Bài tập thực hành

### Bài tập 1 — Nhận diện MCAR, MAR, MNAR

Với trường `study_minutes`, hãy phân loại cơ chế có khả năng phù hợp nhất cho từng tình huống và nêu giả định:

1. Một lỗi ngẫu nhiên của mạng làm mất 3% bản ghi, không liên quan đến học viên hay thời lượng học.
2. Ứng dụng trên một loại thiết bị cụ thể không đồng bộ thời lượng; loại thiết bị luôn được ghi nhận đầy đủ.
3. Người có thời lượng học rất thấp thường bỏ qua câu hỏi tự khai báo, kể cả khi đã biết thiết bị và khóa học.
4. Tỷ lệ thiếu của một trường tăng từ 2% lên 40% trong tuần triển khai phiên bản SDK mới. Chỉ từ dữ kiện này có thể kết luận MAR hay MNAR không?

### Bài tập 2 — Chọn chiến lược điền

Một tập dữ liệu có:

- `study_minutes`: số thực lệch phải, thiếu 18%.
- `device_type`: phân loại, thiếu 2%.
- `completed_lessons`: số nguyên, thiếu do nguồn log gián đoạn.
- `final_exam_score`: điểm thi cuối khóa, nhiều học viên chưa đến kỳ thi.

Đề xuất cách xử lý cho từng trường. Giải thích vì sao không nên điền tất cả bằng median hoặc 0.

### Bài tập 3 — Phát hiện leakage

Một nhóm thực hiện:

1. Tính median `study_minutes` trên toàn bộ dữ liệu.
2. Điền thiếu.
3. Chia train/test ngẫu nhiên.
4. Huấn luyện mô hình và báo cáo F1.

Chỉ ra ít nhất hai rủi ro. Hãy viết lại thứ tự bước đúng và nêu cách xử lý nếu dữ liệu có nhiều snapshot hằng ngày trên cùng học viên.

### Bài tập 4 — Đánh giá missingness indicator

Trong tập train, tỷ lệ thiếu `study_minutes` là 5% ở máy tính và 30% ở điện thoại đời cũ. Sau khi điền median, nhóm phát triển thêm `study_minutes_missing`.

1. Indicator có thể mang thông tin gì?
2. Vì sao nó có thể trở thành proxy không mong muốn?
3. Đề xuất ít nhất ba phép kiểm tra trước khi triển khai.

### Bài tập 5 — Nghi ngờ MNAR

Một khảo sát thời gian tự học có tỷ lệ bỏ trống cao hơn ở người tự học rất ít. Dữ liệu quan sát không có biến nào giải thích đầy đủ trạng thái bỏ trống.

1. Vì sao không thể khẳng định MAR chỉ bằng cách kiểm tra tương quan với các cột hiện có?
2. Đề xuất một thiết kế thu thập bổ sung để kiểm chứng nhóm không trả lời.
3. Mô tả một sensitivity analysis với tham số \(\delta\).
4. Vì sao single imputation bằng median có thể làm sai kết luận?

## 15. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

1. **MCAR** nếu sự cố thực sự ngẫu nhiên và không liên quan bất kỳ biến quan sát hay giá trị thiếu nào.
2. Có thể là **MAR** nếu thiết bị giải thích xác suất thiếu và sau khi biết thiết bị, thời lượng học không còn ảnh hưởng xác suất thiếu. Cần kiểm tra giả định này.
3. Có khả năng **MNAR** vì xác suất thiếu còn phụ thuộc chính thời lượng học chưa quan sát.
4. Chưa đủ cơ sở kết luận MAR hay MNAR. Đây là dấu hiệu thay đổi quy trình nguồn, cần điều tra SDK, thiết bị, thời điểm và các biến liên quan.

### Đáp án Bài tập 2

- `study_minutes`: median là baseline hợp lý cho phân phối lệch phải, nhưng cần xem nguyên nhân thiếu và có thể thêm indicator.
- `device_type`: có thể dùng mức `__MISSING__` hoặc mode; nếu thiếu do lỗi nguồn cần sửa/giám sát nguồn.
- `completed_lessons`: không điền 0 nếu log gián đoạn; dùng UNKNOWN/indicator hoặc loại khỏi một số phân tích cho tới khi có dữ liệu đáng tin.
- `final_exam_score`: chưa thi là trạng thái chưa phát sinh/không áp dụng tại thời điểm hiện tại, không phải điểm 0. Có thể loại khỏi mô hình dự đoán trước kỳ thi hoặc thiết kế biến trạng thái phù hợp.

### Đáp án Bài tập 3

Rủi ro:

- Median fit trên cả test làm tiền xử lý nhìn thấy phân phối tập đánh giá.
- Chia ngẫu nhiên snapshot liên tiếp của cùng học viên có thể đưa thông tin gần trùng và cửa sổ thời gian chồng lấn vào cả train/test.

Quy trình: xác định cutoff/nhãn → chia theo thời gian hoặc nhóm phù hợp → fit imputer trên train trong pipeline → transform validation/test → chọn cấu hình trên validation → đánh giá test cuối. Với nhiều snapshot, phải xét `student_id`, thời điểm nhãn sẵn sàng và cửa sổ quan sát chồng lấn.

### Đáp án Bài tập 4

Indicator cho biết nguồn thông tin có sẵn hay không; nó có thể phản ánh vấn đề đồng bộ, loại thiết bị hoặc thói quen sử dụng. Nó có thể trở thành proxy cho nhóm người dùng hoặc điều kiện tiếp cận. Kiểm tra:

1. Hiệu năng và calibration theo thiết bị.
2. Tỷ lệ thiếu và tỷ lệ lỗi theo thời gian/phiên bản ứng dụng.
3. Độ thay đổi hiệu năng khi bỏ indicator hoặc dùng cách thu thập khác.
4. Tác động quyết định theo nhóm và nguy cơ dùng biến proxy không phù hợp.

### Đáp án Bài tập 5

Tương quan trên dữ liệu quan sát không cho biết xác suất thiếu còn phụ thuộc giá trị chưa thấy hay không. Có thể chọn ngẫu nhiên một phần người không trả lời, liên hệ lại bằng kênh khác và ghi nhận xác suất được chọn/được phản hồi. Phân tích độ nhạy có thể giả định:

\[
E[X\mid R=0]=E[X\mid R=1]-\delta
\]

với nhiều giá trị \(\delta\) hợp lý, rồi tính lại ước lượng hoặc kết luận. Median single imputation có thể kéo nhóm thiếu về giữa phân phối quan sát, làm giảm phương sai và che đi sự khác biệt thực sự của nhóm không trả lời.

## 16. Checklist cuối cùng trước khi huấn luyện

- [ ] Đã phân biệt thiếu, 0, không áp dụng và chưa đến thời điểm có thể biết.
- [ ] Đã thống kê tỷ lệ và mẫu hình thiếu theo cột, dòng, thời gian và nhóm quan trọng.
- [ ] Đã ghi rõ giả định MCAR/MAR/MNAR và giới hạn của bằng chứng.
- [ ] Đã chọn phương pháp xử lý theo mục tiêu, loại biến và cơ chế thiếu.
- [ ] Không điền nhãn chưa biết thành ground truth.
- [ ] Đã cân nhắc missingness indicator và rủi ro proxy.
- [ ] Imputer được fit chỉ trên train, trong từng fold của cross-validation.
- [ ] Đã đánh giá chất lượng, độ ổn định, tác động theo nhóm và chi phí vận hành.
- [ ] Có sensitivity analysis hoặc kế hoạch thu thập bổ sung nếu nghi ngờ MNAR.
- [ ] Có giám sát tỷ lệ thiếu và thay đổi schema sau triển khai.

**Dữ liệu thiếu không chỉ là những ô trống cần lấp.** Nó phản ánh cách dữ liệu được tạo, thu thập và quan sát. Phân biệt đúng MCAR, MAR và MNAR giúp chọn cách xử lý phù hợp; kiểm soát thời điểm fit giúp tránh leakage; đánh giá theo nhóm và phân tích độ nhạy giúp biết kết luận phụ thuộc vào giả định đến mức nào. Đây là nền tảng để pipeline tiền xử lý hỗ trợ mô hình học máy có kết quả đáng tin cậy hơn.
