# Đọc độ lệch và ngoại lệ qua histogram và boxplot

## Mục tiêu học tập

Một dashboard cho thấy **thời gian phản hồi trung bình** của kênh tiếp nhận yêu cầu thuê A cao hơn B. Có phải mọi yêu cầu đi qua kênh A đều chậm hơn? Sự khác biệt đến từ phần lớn yêu cầu, hay chỉ từ một vài yêu cầu rất lâu mới được trả lời? Nếu chỉ đọc con số trung bình, người ra quyết định có thể tối ưu sai chỗ.

**Histogram** cho thấy **hình dạng phân phối**: dữ liệu tập trung ở vùng nào, lệch về phía nào, có nhiều đỉnh hay khoảng trống không. **Boxplot** tóm tắt **trung vị, tứ phân vị, độ trải giữa 50% quan sát** và các điểm nằm ngoài quy tắc râu biểu đồ (*whiskers*). Hai biểu đồ bổ trợ nhau nhưng **không thay thế nhau**.

Sau bài học, bạn có thể:

1. Đọc đúng **trục, bin, tần số, tỷ lệ và mật độ** của histogram; giải thích vì sao đổi bin width có thể đổi hình ảnh về phân phối.
2. Nhận diện và phân biệt **lệch phải, lệch trái, gần đối xứng**, phân phối nhiều đỉnh và phân phối chứa nhiều số 0.
3. Tính **median, Q1, Q3, IQR, hàng rào 1,5×IQR** và xác định những điểm được boxplot đánh dấu ngoại lệ.
4. Biết rằng **điểm ngoài râu không đồng nghĩa dữ liệu sai**, và **không có chấm ngoài râu cũng không chứng minh không có bất thường**.
5. So sánh hai nhóm theo **cùng bin edges, cùng thang đo, đúng mẫu số**, tránh để nhóm nhỏ/lớn hoặc trục thiếu trung thực gây hiểu nhầm.
6. Kiểm tra **grain, đơn vị, dữ liệu thiếu, số 0, thời gian chờ chưa kết thúc, bản ghi trùng** trước khi vẽ.
7. Vẽ và kiểm chứng kết quả bằng **Python/pandas/Matplotlib** và **R base**, rồi chuyển phát hiện thành câu hỏi kinh doanh có thể hành động.

Bài thuộc chương **Trực quan hóa dữ liệu** của **DATA_ANALYTICS**. Phạm vi dịch vụ là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. **Toàn bộ số liệu và ví dụ nghiệp vụ trong bài là giả định phục vụ học tập; không phải dữ liệu thực tế của doanh nghiệp.**

## 1. Trước khi vẽ: xác định câu hỏi và đại lượng

### 1.1. Câu hỏi kinh doanh cần trả lời

Giả sử nhóm chăm sóc khách hàng muốn đánh giá **thời gian từ lúc một yêu cầu thuê được tạo đến phản hồi đầu tiên**.

Những câu hỏi khác nhau dẫn đến cách đọc biểu đồ khác nhau:

| Câu hỏi | Thước đo nên xem | Vai trò của biểu đồ |
|---|---|---|
| Thời gian phản hồi **điển hình** là bao lâu? | Median, Q1–Q3 | Boxplot cho trung tâm và khoảng giữa; histogram cho độ tập trung. |
| Có một số yêu cầu **chờ rất lâu** không? | Đuôi trên, số/vị trí điểm cao | Histogram cho đuôi phải; boxplot gắn cờ điểm ngoài râu. |
| Hai kênh xử lý **khác nhau về phân phối** không? | Histogram dùng bin chung; boxplot cùng trục | Thấy khác ở trung vị, độ phân tán hay đuôi. |
| Bao nhiêu yêu cầu **vượt SLA 15 phút**? | Số yêu cầu > 15 phút / số yêu cầu trong population đã chốt | Cần tính trực tiếp từ dữ liệu, không ước lượng bằng mắt từ boxplot. |
| Có bằng chứng kênh A **gây ra** thời gian phản hồi cao hơn B không? | Cần thiết kế nhận diện nhân quả riêng | Histogram/boxplot chỉ mô tả; không tự nhận diện tác động. |

**Hai kênh A/B ở đây chỉ là nhãn của hai luồng vận hành, không phải nhóm được phân ngẫu nhiên trong A/B test.** Chênh lệch có thể còn phụ thuộc loại yêu cầu, giờ làm việc, độ khó hoặc nguồn cung.

### 1.2. Data contract trước biểu đồ

Chốt định nghĩa:

| Trường/thuộc tính | Quy ước minh họa |
|---|---|
| **Đơn vị `grain`** | **Một yêu cầu thuê duy nhất**, khóa `request_id`. |
| **Nhóm** | `channel` ∈ `{A,B}`, phân theo kênh tiếp nhận đã chốt ở thời điểm yêu cầu được tạo. |
| **Biến liên tục** | `response_min` = số **phút** từ `created_at` đến `first_response_at`. |
| **Population toy** | 20 yêu cầu của A, 20 yêu cầu của B; đều đã có phản hồi đầu tiên. |
| **Cửa sổ quan sát** | Cùng một giai đoạn nghiệp vụ đủ điều kiện, giả định không thiếu/không trùng. |
| **Giá trị hợp lệ** | `response_min ≥ 0` nếu timestamp và quy tắc phản hồi đúng. |
| **SLA giả định** | Chờ **quá 15 phút** là vượt ngưỡng; `15` phút đúng bằng ngưỡng **không** tính là vượt. |

Ở hệ thống thực, một yêu cầu **chưa có phản hồi đầu tiên** khác với một yêu cầu **đã phản hồi sau 0 phút**. Không gán giá trị 0 cho thiếu dữ liệu hay yêu cầu vẫn đang chờ. Đây là điểm quan trọng của kiểm soát dữ liệu trước khi dùng histogram hoặc boxplot.

## 2. Bộ dữ liệu giả định: 40 yêu cầu thuê

### 2.1. Hai dãy dữ liệu cùng đơn vị phút

Trong bảng dưới, mỗi cột là **một nhóm 20 yêu cầu độc lập**; các dòng cùng số thứ tự **không phải cặp cùng người và không có matching**. Sắp theo thời gian tăng dần chỉ để dễ kiểm tra phép tính.

| Thứ tự trong nhóm | Kênh A: phút | Kênh B: phút |
|---:|---:|---:|
| 1 | 1 | 2 |
| 2 | 2 | 2 |
| 3 | 2 | 3 |
| 4 | 3 | 3 |
| 5 | 3 | 4 |
| 6 | 3 | 4 |
| 7 | 4 | 5 |
| 8 | 5 | 5 |
| 9 | 5 | 5 |
| 10 | 6 | 6 |
| 11 | 6 | 6 |
| 12 | 7 | 6 |
| 13 | 7 | 7 |
| 14 | 8 | 7 |
| 15 | 8 | 8 |
| 16 | 8 | 8 |
| 17 | 9 | 9 |
| 18 | 10 | 10 |
| 19 | 12 | 11 |
| 20 | **40** | 12 |

Tổng hợp ban đầu:

- Kênh A có **20 yêu cầu**, tổng **149 phút**, trung bình `149/20=\mathbf{7{,}45}` phút.
- Kênh B có **20 yêu cầu**, tổng **123 phút**, trung bình `123/20=\mathbf{6{,}15}` phút.
- Chênh lệch trung bình **A−B = +1,30 phút**.
- Cả hai kênh có **trung vị 6 phút** vì quan sát thứ 10 và 11 đều bằng 6.
- Kênh A có một yêu cầu **40 phút**, trong khi kênh B có giá trị lớn nhất **12 phút**.

**Nhận xét ban đầu:** Trung bình A cao hơn **không có nghĩa tất cả các yêu cầu A chậm hơn B**, hoặc “kênh A kém hơn” theo nghĩa nhân quả. Cần quan sát **hình dạng phân phối** và kiểm tra yêu cầu 40 phút.

### 2.2. Ba thước đo không thay thế cho nhau

**Trung bình (mean)**:

\[
\bar x=\frac{1}{n}\sum_{i=1}^{n}x_i.
\]

Nhạy với các giá trị lớn/nhỏ cực đoan; phù hợp khi muốn đo **tổng số phút tiêu tốn bình quân mỗi yêu cầu**, nhưng có thể không đại diện cho yêu cầu điển hình khi phân phối lệch mạnh.

**Trung vị (median)**: giá trị ở giữa khi sắp xếp; với `n=20`:

\[
\operatorname{median}
=\frac{x_{(10)}+x_{(11)}}{2}.
\]

Ít nhạy hơn với một điểm cực đoan; phù hợp để mô tả **thời gian phản hồi điển hình**.

**Phân vị (quantile)**: `Q_p` là mốc tương ứng một mức tích lũy `p` theo quy ước nội suy đã chốt. `Q_{0.25}` và `Q_{0.75}` tạo thành khoảng chứa 50% quan sát giữa:

\[
IQR=Q_3-Q_1.
\]

**Không có một đại lượng duy nhất** cho biết mọi điều về phân phối. Histogram và boxplot giúp xem trung tâm, phân tán, đuôi và các điểm riêng biệt **trong cùng bối cảnh**.

## 3. Histogram: đọc hình dạng thay vì nhìn mỗi con số

### 3.1. Histogram là gì?

Histogram chia trục số liên tục thành những **khoảng (bins)**, rồi tính số quan sát rơi vào từng khoảng. Các cột đứng **liền nhau** vì khoảng giá trị liên tục, khác với bar chart của các danh mục rời rạc.

Ví dụ chọn độ rộng bin **5 phút**:

\[
[0,5),[5,10),[10,15),\ldots,[40,45).
\]

Quy ước `[a,b)` nghĩa là **bao gồm `a` và không bao gồm `b`**. Vì vậy một yêu cầu **10 phút** thuộc `[10,15)`, còn **40 phút** thuộc `[40,45)`.

### 3.2. Bảng tần số với các bin chung

| Khoảng thời gian phản hồi | A: số yêu cầu | B: số yêu cầu |
|---|---:|---:|
| `[0,5)` phút | **7** | **6** |
| `[5,10)` phút | **10** | **11** |
| `[10,15)` phút | **2** | **3** |
| `[15,20)` phút | **0** | **0** |
| `[20,25)` phút | **0** | **0** |
| `[25,30)` phút | **0** | **0** |
| `[30,35)` phút | **0** | **0** |
| `[35,40)` phút | **0** | **0** |
| `[40,45)` phút | **1** | **0** |
| **Tổng** | **20** | **20** |

Kiểm tra:

\[
n_A=7+10+2+1=20,\qquad
n_B=6+11+3=20.
\]

Cả hai kênh đều có **17/20 = 85%** yêu cầu phản hồi trong **dưới 10 phút** (tức thuộc `[0,10)`). Nhưng kênh A còn một điểm **40 phút** ở xa phần lớn dữ liệu.

### 3.3. Đọc histogram theo năm câu hỏi

1. **Trung tâm:** Các cột cao nhất ở đâu? Ở đây cả A và B tập trung trong khoảng **5–10 phút**.
2. **Độ trải:** Các quan sát phân tán trên khoảng nào? A trải từ 1 đến 40 phút; B từ 2 đến 12 phút.
3. **Độ lệch:** Đuôi kéo dài về bên phải hay trái? A có **đuôi phải dài**, nổi bật ở 40 phút.
4. **Đỉnh và khoảng trống:** Có một hay nhiều cụm rõ ràng? A có **khoảng trống lớn** giữa 12 và 40 phút; đó là dấu hiệu nên điều tra nguồn gốc điểm xa.
5. **Số quan sát:** Cột đơn lẻ đó đại diện **một yêu cầu**, không phải bằng chứng tần suất lớn. Với `n=20`, một điểm đã chiếm **5%** mẫu.

**Không dùng hình ảnh để kết luận chắc chắn rằng phân phối tổng thể thực sự có hai nhóm chế độ hoạt động.** Mẫu toy quá nhỏ; khoảng trống có thể xuất hiện do lấy mẫu, binning hoặc một sự kiện hiếm.

### 3.4. Độ lệch phải (right skew / positive skew)

Một phân phối **lệch phải** thường có:

- Nhiều quan sát nhỏ hoặc trung bình.
- Một đuôi ít quan sát kéo dài về phía giá trị **lớn**.
- Trung bình có xu hướng **bị kéo lên** bởi đuôi phải.

Kênh A có median **6** và mean **7,45**, cùng điểm xa **40 phút**. Đó là bằng chứng mô tả hợp lý cho **đuôi phải dài trong mẫu này**.

**Đừng dùng `mean > median` như điều kiện cần và đủ của lệch phải.** Trung bình/trung vị có thể bị ảnh hưởng bởi nhiều đỉnh, cỡ mẫu, zero-inflation và dạng đuôi; nên xem **phân phối và các phân vị**.

### 3.5. Lệch trái (left skew / negative skew)

Phân phối lệch trái có phần lớn dữ liệu ở vùng cao và **đuôi kéo dài về giá trị thấp**. Một ví dụ độc lập là điểm đánh giá chất lượng nằm phần lớn ở 4–5 sao, nhưng một số ít đánh giá rất thấp.

**Lưu ý về giới hạn thang đo:** Nếu biến chỉ nhận 0–5 sao, phân phối có thể bị **ceiling effect** ở 5 sao; histogram giúp nhận ra, nhưng không nên suy tự động một mô hình chuẩn hoặc định lượng mức skew chỉ bằng hình.

### 3.6. Phân phối gần đối xứng và phân phối nhiều đỉnh

- **Gần đối xứng:** Hai bên vùng giữa có hình dạng tương đối giống nhau; không đồng nghĩa là **phân phối chuẩn (normal)**.
- **Bimodal/multimodal:** Có hai/nhiều vùng tập trung tách biệt; có thể do trộn người dùng mới và lâu năm, ngày thường và cuối tuần, thị trường khác nhau.
- **Zero-inflated:** Nhiều người có **0** phiên, 0 đơn hoặc 0 lần phản hồi, còn phần dương có hình dạng riêng. Cần phân biệt **số 0 hợp lệ** với event bị thiếu.

Một histogram có hai đỉnh không đủ để kết luận “hai phân khúc khách hàng thật sự” nếu chưa thử **bin widths khác** và đối chiếu những biến giải thích khác.

## 4. Đọc histogram đúng: bin width, density và mẫu số

### 4.1. Đổi bin có thể làm câu chuyện đổi theo

Nếu thay bin 5 phút bằng **10 phút**:

| Khoảng thời gian | A | B |
|---|---:|---:|
| `[0,10)` | **17** | **17** |
| `[10,20)` | **2** | **3** |
| `[20,30)` | **0** | **0** |
| `[30,40)` | **0** | **0** |
| `[40,50)` | **1** | **0** |
| **Tổng** | **20** | **20** |

Khi gộp bin rộng hơn, các chi tiết nhỏ trong khoảng 0–10 phút biến mất. Nhưng sự tồn tại của điểm 40 vẫn có thể nhìn thấy nếu giữ đầy đủ trục.

Ở chiều ngược lại, bin quá hẹp trên `n=20` sẽ tạo nhiều cột 0 hoặc 1, khiến biểu đồ trông như rất nhiều “đỉnh” ngẫu nhiên.

**Cách làm tốt:** thử một số bin widths có ý nghĩa nghiệp vụ, chẳng hạn **2, 5 và 10 phút**, nhưng luôn ghi rõ bin width cuối cùng và **không chọn độ rộng chỉ để hỗ trợ một câu chuyện đã định sẵn**.

### 4.2. Các quy tắc chọn bin width là điểm khởi đầu, không phải luật

Một số heuristic:

- **Sturges:** `k=\lceil1+\log_2 n\rceil` bin; với `n=20`, xấp xỉ **6 bins**.
- **Freedman–Diaconis:** `h=2\,IQR\,n^{-1/3}`; với `n=20` và A có `IQR=5`, `h\approx3,68` phút; với B có `IQR=4`, `h\approx2,95` phút.
- **Scott:** dùng độ lệch chuẩn của mẫu; nhạy hơn với điểm cực đoan.

Các quy tắc giả định một bài toán ước lượng mật độ nào đó; trong mẫu nhỏ và đuôi dài, chúng có thể cho biểu đồ khó đọc. Bài dùng **bin 5 phút chung cho hai nhóm** vì đây là mức dễ hiểu đối với nghiệp vụ phản hồi, **không phải quy tắc tối ưu thống kê**.

### 4.3. Count, proportion và density khác nhau

Nếu trục `y` là **count**, chiều cao cột là số yêu cầu trong bin. Nếu hai nhóm có cỡ mẫu khác nhau, cột cao hơn có thể chỉ vì nhóm đó có **nhiều yêu cầu hơn**.

Với **proportion** theo bin:

\[
p_j=\frac{n_j}{n}.
\]

Ví dụ A có một yêu cầu trong `[40,45)`:

\[
p_{[40,45),A}=\frac1{20}=0{,}05=5\%.
\]

Với các bin **cùng độ rộng `h`**, mật độ histogram trên bin:

\[
d_j=\frac{n_j}{n\,h}.
\]

Ví dụ với A ở `[40,45)` và `h=5` phút:

\[
d_{[40,45),A}
=\frac1{20\times5}
=0{,}01\ \text{phút}^{-1}.
\]

**Diện tích** dưới các cột density bằng 1:

\[
\sum_j d_j h_j=1.
\]

**Chiều cao density không phải phần trăm** và có thể lớn hơn 1 nếu đơn vị/bins đủ nhỏ. Với bins **không cùng độ rộng**, diện tích cột mới tỷ lệ với tần suất; **so chiều cao count thuần giữa bins rộng/hẹp là dễ gây hiểu nhầm**.

### 4.4. Để so hai nhóm, dùng cùng bin edges

Đúng:

- Cùng biến và **cùng đơn vị phút**.
- Cùng **đầu mút từng bin**, ví dụ `0,5,10,\ldots,45`.
- Cùng khoảng nhìn trên trục `x`.
- Cùng cách định nghĩa trục `y`: count hoặc density hoặc proportion.
- Có nhãn **`n_A=20`**, **`n_B=20`**.

Không nên cho A auto-bins riêng rồi B auto-bins riêng, đặt hai hình cạnh nhau và suy ra nhóm nào “tập trung hơn” chỉ từ chiều cao cột. **Khoảng bins khác nhau có thể tạo ấn tượng khác nhau ngay khi dữ liệu tương tự.**

### 4.5. Phần đuôi dễ bị che mất khi zoom

Nếu đặt trục `x` từ 0–15 phút, điểm 40 phút của A **không còn hiển thị**. Người đọc có thể nghĩ hai phân phối giống nhau hơn thực tế.

Nếu cần zoom để xem phần dữ liệu đông nhất:

1. Giữ một biểu đồ tổng quan đầy đủ **0–45 phút**.
2. Thêm biểu đồ riêng cho **0–15 phút**, ghi rõ “zoom” và **bao nhiêu quan sát bị nằm ngoài khung**.
3. Hoặc dùng ECDF, thang log được chú thích hay bảng phân vị/tỷ lệ vượt SLA.

**Không âm thầm bỏ outlier chỉ để histogram trông đẹp.**

## 5. Boxplot: năm số tóm tắt và quy tắc râu

### 5.1. Thành phần của boxplot

Boxplot chuẩn theo quy tắc **Tukey 1,5×IQR** thường thể hiện:

- **Đáy hộp:** `Q_1`, phân vị 25%.
- **Đường trong hộp:** **median**, phân vị 50%.
- **Đỉnh hộp:** `Q_3`, phân vị 75%.
- **Chiều cao hộp:** `IQR=Q_3-Q_1`.
- **Râu dưới/trên:** điểm dữ liệu **nhỏ/lớn nhất vẫn nằm trong hàng rào 1,5×IQR**.
- **Chấm ngoài râu:** các điểm ngoài hàng rào, thường gọi là *fliers* hay *candidate outliers*.

**Râu không phải lúc nào cũng tới min/max của toàn dữ liệu.** Nhiều thư viện cho phép đổi cách vẽ râu: 1,5×IQR, min/max, hoặc phân vị như 5th–95th. Khi đọc một boxplot, phải biết **định nghĩa whiskers** của hình.

### 5.2. Chọn quy ước tứ phân vị trước khi tính

Có **nhiều quy ước xác định quartiles** trên mẫu hữu hạn:

- **Median-of-halves/Tukey hinges:** chia dãy đã sắp thành nửa dưới và nửa trên, lấy median mỗi nửa.
- **Quantile nội suy tuyến tính:** ví dụ `numpy.quantile` hoặc `pandas.Series.quantile` ở cấu hình mặc định thông dụng.
- Một số phần mềm chọn **cách nội suy khác** hoặc định nghĩa râu khác.

Ở bộ dữ liệu này, các giá trị tại **ranh giới tính quartile** được lặp lại nên **hai cách phổ biến trên cho cùng `Q_1,Q_3`**. Trong dữ liệu khác, Q1/Q3 và nhãn outlier có thể đổi nhẹ theo thuật toán. Khi so kết quả giữa Python, R và dashboard, cần ghi rõ **quantile method và whisker rule**.

### 5.3. Tính bằng tay cho kênh A

Kênh A sắp tăng:

```text
1, 2, 2, 3, 3, 3, 4, 5, 5, 6,
6, 7, 7, 8, 8, 8, 9, 10, 12, 40
```

Với 20 quan sát:

\[
\operatorname{median}_A
=\frac{x_{(10)}+x_{(11)}}{2}
=\frac{6+6}{2}
=\mathbf{6}.
\]

Nửa dưới có 10 quan sát, giá trị thứ 5 và thứ 6 đều bằng 3:

\[
Q_{1,A}=\frac{3+3}{2}=\boxed{3}.
\]

Nửa trên có 10 quan sát, giá trị thứ 5 và 6 đều bằng 8:

\[
Q_{3,A}=\frac{8+8}{2}=\boxed{8}.
\]

\[
IQR_A=8-3=\boxed{5}.
\]

Hàng rào dưới và trên:

\[
L_A=Q_{1,A}-1{,}5IQR_A
=3-7{,}5
=\boxed{-4{,}5},
\]

\[
U_A=Q_{3,A}+1{,}5IQR_A
=8+7{,}5
=\boxed{15{,}5}.
\]

Kết luận:

- **40 > 15,5** nên được đánh dấu là **một outlier theo quy tắc 1,5×IQR**.
- Không có quan sát nhỏ hơn `-4,5`.
- **Râu dưới** chạm điểm nhỏ nhất hợp lệ trong hàng rào, bằng **1**.
- **Râu trên** chạm điểm lớn nhất trong hàng rào, bằng **12**, **không phải 15,5**.
- **40** được vẽ thành **chấm riêng** phía trên râu.

**Chú ý:** Hàng rào dưới âm **không có nghĩa có thời gian âm**. Hàng rào là **ngưỡng toán học**, còn quan sát thực tế của biến thời gian đều ≥0.

### 5.4. Tính bằng tay cho kênh B

Kênh B sắp tăng:

```text
2, 2, 3, 3, 4, 4, 5, 5, 5, 6,
6, 6, 7, 7, 8, 8, 9, 10, 11, 12
```

\[
\operatorname{median}_B=\frac{6+6}{2}=6,
\]

\[
Q_{1,B}=\frac{4+4}{2}=4,\qquad
Q_{3,B}=\frac{8+8}{2}=8,
\]

\[
IQR_B=8-4=\boxed{4}.
\]

Hàng rào:

\[
L_B=4-1{,}5(4)=\boxed{-2},
\]

\[
U_B=8+1{,}5(4)=\boxed{14}.
\]

Mọi quan sát B đều nằm trong `[-2,14]`:

- **Không có điểm bị gắn cờ** theo quy tắc 1,5×IQR.
- Râu dưới tại **2**, râu trên tại **12**.
- Hộp từ **4 đến 8**, đường median tại **6**.

### 5.5. Bảng boxplot so sánh hai kênh

| Đại lượng | Kênh A | Kênh B |
|---|---:|---:|
| `n` | 20 | 20 |
| Min quan sát | **1** | **2** |
| Q1 | **3** | **4** |
| Median | **6** | **6** |
| Q3 | **8** | **8** |
| IQR | **5** | **4** |
| Hàng rào dưới | **−4,5** | **−2** |
| Hàng rào trên | **15,5** | **14** |
| Râu dưới | **1** | **2** |
| Râu trên | **12** | **12** |
| Điểm ngoài râu | **40** | **Không có** |
| Max quan sát | **40** | **12** |
| Mean (không phải đường mặc định của boxplot) | **7,45** | **6,15** |

**Đọc đúng:** Hai kênh có **cùng median 6 phút**, nửa giữa của A trải **3–8 phút**, của B trải **4–8 phút**; A có một điểm **40 phút** vượt hẳn râu trên. **Đừng kết luận B tốt hơn trên mọi quan sát hoặc A có phần lớn yêu cầu chậm hơn**.

### 5.6. Ngoại lệ theo IQR có phải lỗi dữ liệu?

**Không.** Nhãn *outlier* ở đây là **kết quả của một quy tắc phát hiện giá trị xa**, không phải kết luận:

- Bản ghi sai.
- Người dùng có hành vi bất thường theo nghĩa tiêu cực.
- Hệ thống hỏng.
- Một khác biệt có **ý nghĩa thống kê** theo kiểm định giả thuyết.
- Một quan sát **được phép xóa** khỏi báo cáo.

Điểm 40 phút có thể xuất phát từ:

1. Yêu cầu thuê thật sự khó xử lý và chờ lâu.
2. Nhân viên nghỉ giữa ca, thiếu người trực.
3. Hệ thống phản hồi chậm hoặc chờ phụ thuộc bên thứ ba.
4. Timestamp trễ/sai timezone, event duplicate hoặc response đầu tiên không được ghi nhận.
5. Một điều kiện nghiệp vụ ngoài giờ làm việc cần định nghĩa riêng.

Chỉ sau khi đối soát **request_id, created_at, first_response_at, timezone, event lineage và bối cảnh vận hành** mới có thể quyết định đó là ngoại lệ **hợp lệ** hay lỗi **cần sửa theo quy tắc dữ liệu**.

### 5.7. 1,5×IQR không phải một ngưỡng SLA

Trong ví dụ:

- **Ngưỡng nghiệp vụ:** SLA >15 phút, do chính sách giả định định nghĩa.
- **Ngưỡng outlier A:** >15,5 phút, tính từ **dữ liệu kênh A**.
- **Ngưỡng outlier B:** >14 phút, tính từ **dữ liệu kênh B**.

Ba ngưỡng này có **mục đích khác nhau**. Không được nói “ngoài râu tức vi phạm SLA” hoặc “trong râu tức đạt SLA” trong mọi dữ liệu.

**KPI SLA** cần tính theo **một ngưỡng chung** đã chốt cho các nhóm; **hàng rào IQR** có thể khác giữa nhóm vì phân phối khác nhau.

## 6. Độ lệch nhìn từ boxplot: có những giới hạn

### 6.1. Vị trí median trong hộp

Nếu median nằm sát **Q1**, phần từ median đến Q3 dài hơn, có thể gợi ý **bất đối xứng ở 50% dữ liệu giữa**; nếu median nằm sát Q3, chiều bất đối xứng bên trong hộp đổi chiều.

Nhưng đây **không phải cách kết luận duy nhất** về skew toàn bộ phân phối. Ở A:

\[
\operatorname{median}-Q_1=6-3=3,\qquad
Q_3-\operatorname{median}=8-6=2.
\]

Nếu chỉ nhìn **bên trong hộp**, phần từ Q1 đến median còn **dài hơn** phần từ median đến Q3. Trong khi đó, A có **outlier 40** ở đuôi phải và mean lớn hơn median.

**Bài học:** Hình dạng bên trong hộp, độ dài râu và các điểm ngoài râu có thể cho tín hiệu khác nhau; đừng lấy một tỷ lệ hình học của hộp để tuyên bố toàn bộ phân phối lệch trái/phải.

### 6.2. Boxplot không cho biết mật độ và nhiều đỉnh

Hai phân phối có thể có:

- Cùng Q1, median, Q3.
- Cùng min/max và số điểm ngoài râu.
- Nhưng một phân phối **tập trung gần median**, phân phối kia có **hai cụm** quanh Q1/Q3.

Boxplot có thể trông rất giống nhau trong khi histogram khác rõ ràng. Vì thế, khi muốn kiểm tra **mixture, nhiều đỉnh, zero inflation hoặc khoảng trống**, histogram hoặc dot/strip plot bổ sung nhiều thông tin.

### 6.3. Không có outlier theo boxplot không có nghĩa không có rủi ro

Kênh B không có chấm ngoài râu nhưng vẫn có thời gian **12 phút**. Nếu chính sách nghiệp vụ đặt SLA **≤10 phút**, một số yêu cầu B đã vượt ngưỡng dù **không phải outlier IQR**.

Ngược lại, một phân phối quá hẹp có thể gắn cờ giá trị chỉ khác vài đơn vị rất nhỏ. Cần xét **đơn vị, tầm quan trọng kinh doanh và độ chính xác đo lường**.

### 6.4. Không lấy số chấm ngoài râu làm tỷ lệ lỗi của hệ thống

Với dữ liệu đuôi dài, nhiều chấm ngoài râu là tính chất của **phân phối**; 1,5×IQR không được thiết kế để bảo đảm “luôn 1%” hay “luôn 5%” quan sát bị gắn cờ.

Trong một mô hình **normal liên tục lý tưởng**, quy tắc 1,5×IQR xấp xỉ gắn cờ khoảng **0,7%** điểm ở hai đuôi, nhưng tỷ lệ thực tế có thể cao/thấp hơn nhiều khi phân phối lệch, có nhiều đỉnh hoặc chỉ có ít quan sát. **Không dùng con số tham khảo đó như mục tiêu QA**.

## 7. Kết hợp histogram và boxplot để rút ra phát hiện

### 7.1. Đọc từ rộng đến hẹp

Một quy trình đọc hợp lý:

1. **Histogram tổng quan:** cả hai kênh chủ yếu ở 0–10 phút; A có một giá trị 40 phút và khoảng trống lớn.
2. **Boxplot cùng trục:** median A/B đều 6; IQR A=5, B=4; 40 nằm ngoài râu A.
3. **Bảng số liệu:** mean A=7,45 so với B=6,15; kiểm tra tỷ lệ vượt SLA và cỡ mẫu.
4. **Drill-down:** tìm `request_id` tương ứng điểm 40 phút; xác minh tracking và điều kiện nghiệp vụ.
5. **Phân khúc có cơ sở:** so theo giờ làm việc, thị trường, loại yêu cầu, đội trực nếu có.
6. **Báo cáo giới hạn:** mô tả mẫu, không tự quy kết nguyên nhân hay khẳng định khác biệt tổng thể.

### 7.2. Cùng median nhưng tail risk khác

Trong dữ liệu toy:

\[
\operatorname{median}_A
=\operatorname{median}_B
=6\text{ phút}.
\]

Nhưng:

\[
\max(A)=40,\qquad \max(B)=12.
\]

Với SLA **quá 15 phút**:

\[
\widehat p_{A,>15}=\frac1{20}=5\%,
\qquad
\widehat p_{B,>15}=\frac0{20}=0\%.
\]

Chênh lệch quan sát A−B là **+5 điểm phần trăm** về tỷ lệ vượt SLA. Với chỉ **20 yêu cầu mỗi nhóm**, chênh lệch có thể **rất bất định** nếu suy rộng ra hoạt động dài hạn. Không được lấy 1/20 vs 0/20 làm một kết luận chắc chắn về hiệu năng của kênh trong tương lai.

### 7.3. Một điểm 40 phút ảnh hưởng mean ra sao?

Nếu **chỉ để chẩn đoán độ nhạy**, tạm tính mean của **19 giá trị A còn lại**:

\[
\bar x_{A,\ \mathrm{không\ gồm\ 40}}
=\frac{149-40}{19}
=\frac{109}{19}
\approx\boxed{5{,}74\text{ phút}}.
\]

Khi giữ nguyên tất cả 20 yêu cầu:

\[
\bar x_A=\frac{149}{20}=7{,}45\text{ phút}.
\]

Hai mean chênh nhau khoảng **1,71 phút**, nhưng lưu ý **cỡ mẫu và đối tượng tính cũng đã đổi (20→19)**.

**Không diễn giải mean của 19 yêu cầu là “mean đúng” rồi tự xóa yêu cầu 40 phút.** Nếu yêu cầu đó thật sự chờ 40 phút, loại bỏ nó sẽ che mất trải nghiệm xấu và làm sai metric gốc.

### 7.4. Cẩn thận với percentile trên mẫu nhỏ

Nếu dùng **nội suy tuyến tính mặc định thông dụng** trên n=20:

\[
P_{95,A}=13{,}4\text{ phút},\qquad
P_{95,B}=11{,}05\text{ phút}.
\]

Điểm `P_{95,A}=13{,}4` có thể làm người đọc ngạc nhiên vì **max A=40**: theo cách nội suy này, `P_{95}` nằm **giữa quan sát thứ 19 (12) và thứ 20 (40)**:

\[
12+0{,}05(40-12)=13{,}4.
\]

**Phân vị mẫu phụ thuộc quy ước và không ổn định khi n nhỏ**. Khi báo p95/p99 vận hành thực tế, cần ghi phương pháp tính, quy mô mẫu, cửa sổ thời gian và uncertainty; không nên dựa trên p95 của chỉ 20 yêu cầu để tự tin về SLA tail.

### 7.5. Kết luận mô tả phù hợp

> “Trong **40 yêu cầu thuê giả định**, cả kênh A và B có **median 6 phút**, và **17/20 (85%)** yêu cầu của mỗi kênh được phản hồi trong dưới 10 phút. Mean A là **7,45 phút**, cao hơn B **6,15 phút**, chủ yếu chịu ảnh hưởng của một yêu cầu A mất **40 phút**. Quy tắc boxplot 1,5×IQR đánh dấu **40 phút** là điểm ngoài râu của A; B không có điểm bị gắn cờ. Cần kiểm tra tính hợp lệ và điều kiện vận hành của yêu cầu 40 phút, đồng thời theo dõi tỷ lệ vượt SLA trên mẫu đủ lớn trước khi đưa ra kết luận về sự khác biệt dài hạn.”

**Không viết:** “Histogram chứng minh kênh A khiến khách hàng phải chờ lâu hơn.” Biểu đồ phân phối không xác định nhân quả.

## 8. Chọn biểu đồ theo bài toán, tránh ngụy tạo khác biệt

### 8.1. Khi nào ưu tiên histogram, khi nào ưu tiên boxplot?

| Mục tiêu | Histogram | Boxplot | Bổ sung nên cân nhắc |
|---|---|---|---|
| Phân phối có một hay nhiều cụm? | **Mạnh:** thấy đỉnh, khoảng trống | **Yếu:** hộp không thể hiện số đỉnh | Dot/strip plot khi mẫu nhỏ. |
| Độ lệch phải/trái và đuôi | **Mạnh** nếu chọn bin phù hợp | Thấy râu/chấm, nhưng mất chi tiết mật độ | ECDF và các phân vị đuôi. |
| So trung vị hai nhóm | Chỉ xấp xỉ bằng mắt | **Mạnh:** đường median rõ | Bảng median + uncertainty. |
| So IQR, quartiles | Khó đọc chính xác | **Mạnh:** hộp Q1–Q3 | Bảng Q1/median/Q3. |
| Tìm yêu cầu cực xa | Có thể thấy bin xa | Đánh dấu ngoài râu | Truy `request_id` và xác minh nguồn. |
| So 10 nhóm | Các histogram chồng nhau khó đọc | **Gọn:** nhiều hộp cạnh nhau | Facet hoặc ECDF theo nhóm. |
| Đo tỷ lệ vượt SLA cố định | Cần đặt vạch ngưỡng; đếm từ dữ liệu | **Không cho tỷ lệ chính xác** | Bảng `n_{\mathrm{vượt}}/n`, CI theo mục tiêu. |
| Dữ liệu có nhiều số 0 | **Mạnh:** thấy cột 0 nếu bin phù hợp | Có thể ép Q1/median xuống 0 | Tỷ lệ bằng 0 + phần dương. |

Đối với **20 quan sát mỗi nhóm**, biểu đồ điểm (*strip/dot plot*) cũng hữu ích vì có thể hiển thị **từng yêu cầu** thay vì tóm tắt quá sớm. Không nên dùng boxplot như một công cụ che mất số người rất nhỏ.

### 8.2. Một quy trình quyết định biểu đồ

```mermaid
flowchart TD
    A["Câu hỏi kinh doanh + định nghĩa metric"] --> B["Kiểm tra grain, missing, đơn vị và censoring"]
    B --> C["Phân phối 1 biến số"]
    C --> D["Histogram với bin rõ ràng"]
    C --> E["Boxplot + quartiles/IQR"]
    D --> F["Kiểm tra skew, nhiều đỉnh, zero inflation"]
    E --> G["Kiểm tra median, IQR, chấm ngoài râu"]
    F --> H["So mẫu số, cùng trục và phân khúc"]
    G --> H
    H --> I["Drill-down các điểm xa và tính KPI/SLA"]
    I --> J["Báo phát hiện, giới hạn, hành động kiểm chứng"]
```

### 8.3. Lỗi về thang đo và trục

**Trục tung count** của histogram nên có gốc **0** để chiều cao cột không bị phóng đại bằng cách cắt trục. Khi so nhiều nhóm:

- Hai hình cần **cùng thang `x` và `y`** nếu so chiều cao count.
- Nếu dùng density/percentage, nhãn trục phải nói **density** hay **% yêu cầu**.
- Nếu dùng **log scale**, phải ghi rõ; giá trị bằng 0 không hiển thị trực tiếp trên log thường.
- Nếu dùng **`log(1+x)`** để giữ cả số 0, giải thích trục đã biến đổi; khoảng cách hình ảnh không còn là khoảng phút gốc.
- Nếu dùng “broken axis”, cảnh báo phần trục bị bỏ và không để che điểm 40.

**Boxplot** cũng cần cùng trục giá trị khi so A/B. Nếu dùng **hai hình với giới hạn y khác nhau**, chiều cao hộp có thể gây ấn tượng sai về độ phân tán. Boxplot không bắt buộc luôn khởi trục ở 0 như histogram dạng cột; điểm quan trọng là **trung thực về thang đo và so sánh**.

### 8.4. Nên hiện số người

Nếu nhóm A có 20 yêu cầu, B có 20.000 yêu cầu, histogram count của B sẽ cao hơn rất nhiều **chỉ do quy mô**. Khi so hình dạng:

- Dùng **percentage theo nhóm** hoặc **density** với bins chung.
- Đồng thời hiển thị **`n_A`, `n_B`**.
- Với mẫu nhỏ, hiển thị các điểm dữ liệu hoặc số lượng trong từng bin.
- Đừng so xác suất đuôi cao của nhóm 20 người với nhóm 20.000 người mà không nói về **độ bất định**.

### 8.5. Chọn màu và chú thích

Để biểu đồ dễ đọc và dễ tiếp cận:

- Mỗi nhóm dùng **màu sắc và/hoặc nét/marker khác nhau**, không dựa vào màu duy nhất.
- Chú thích **đơn vị phút**, định nghĩa ngưỡng SLA và giai đoạn dữ liệu.
- Với histogram chồng nhau, dùng cột trong suốt hoặc **outline/step histogram**, tránh lớp sau bị che.
- Với boxplot, nếu hiển thị mean, dùng **dấu và chú thích riêng**; đường giữa hộp thường là **median**, không phải mean.
- Thêm chú thích “n=20” giúp người đọc không suy diễn từ một điểm quá xa.

## 9. Kiểm tra chất lượng dữ liệu trước khi kết luận outlier

### 9.1. Tám câu hỏi QA cần trả lời

1. **Grain đúng?** Một `request_id` chỉ tính một lần hay nhiều event đã nhân bản một yêu cầu?
2. **Đơn vị đúng?** Có bản ghi lưu **giây** nhưng bị hiểu là **phút** không?
3. **Timestamp đúng?** `first_response_at≥created_at` và cùng chuẩn timezone?
4. **Phản hồi đầu tiên là gì?** Tin nhắn tự động có tính? Chỉ phản hồi của nhân viên? Có thay đổi quy tắc theo kênh không?
5. **Missing có ý nghĩa gì?** Yêu cầu chưa được phản hồi, event bị mất, hay thực sự thời gian bằng 0?
6. **Cửa sổ dữ liệu đủ trưởng thành?** Yêu cầu tạo sát lúc chụp snapshot có thể đang chờ; không bỏ khỏi tập mà không báo.
7. **Có giá trị bị giới hạn/cắt ngọn không?** Hệ thống chỉ lưu tối đa 60 phút hoặc rounding làm mất đuôi?
8. **Kênh có cùng điều kiện quan sát?** Giờ hoạt động, loại yêu cầu, thị trường, nguồn cung và độ phức tạp có khác?

Boxplot là **bộ phát hiện ứng viên để kiểm tra**, không thay thế QA bằng log và định nghĩa nghiệp vụ.

### 9.2. Phân biệt ba tình huống dễ nhầm

| Giá trị lưu | Ý nghĩa khả dĩ | Xử lý đúng |
|---|---|---|
| `response_min=0` | Trả lời ngay trong cùng thời điểm/độ phân giải timestamp | Giữ nếu hợp lệ; phân biệt rounding. |
| `response_min=NULL` | Chưa có phản hồi hoặc thiếu sự kiện | Phân loại theo trạng thái, không tự đổi thành 0 hoặc xóa im lặng. |
| `response_min<0` | Sai thứ tự timestamp/clock skew hoặc mapping | Gắn cờ lỗi dữ liệu; đối soát trước khi tính metric. |
| `response_min=40` | Có thể thực sự phản hồi chậm hoặc log sai | Kiểm tra chi tiết `request_id`; chưa xóa chỉ vì ngoài râu. |

**Nếu chỉ tính thời gian trên các yêu cầu đã được trả lời**, median có thể **đánh giá thấp thời gian chờ trải nghiệm của toàn bộ yêu cầu** vì những yêu cầu còn chờ lâu nhất chưa có kết quả.

### 9.3. Dữ liệu đang chờ: right censoring

Giả sử tại snapshot 18:00 có yêu cầu tạo lúc 17:50 nhưng chưa được phản hồi. Ta biết thời gian chờ đã ít nhất **10 phút**, không biết tổng thời gian đến phản hồi đầu tiên.

Trường hợp này là **right-censored** nếu chỉ số được định nghĩa là thời gian đến phản hồi:

\[
T_i=\text{thời gian đến phản hồi đầu tiên};
\]

ta chỉ quan sát:

\[
\min(T_i,C_i)
\quad\text{và}\quad
\delta_i=\mathbf{1}\{T_i\le C_i\},
\]

với `C_i` là thời gian quan sát/censoring phù hợp.

Nếu bỏ tất cả yêu cầu chưa được trả lời khỏi histogram, ta đang vẽ phân phối **“thời gian trong số yêu cầu đã phản hồi”**, không phải thời gian của **mọi yêu cầu đã tạo**. Nếu câu hỏi nghiệp vụ liên quan toàn bộ chờ đợi, cần:

- Báo **tỷ lệ chưa phản hồi** và độ trễ snapshot.
- Giới hạn cohort đã đủ thời gian theo dõi hoặc dùng **time-to-event/survival analysis** phù hợp.
- Đảm bảo hai kênh có cùng cửa sổ quan sát.
- Không ép missing/censored thành 0, 15 hoặc 40 phút mà không có mô hình/cơ sở.

**Histogram/boxplot thông thường không tự xử lý censoring.** Phân tích survival (Kaplan–Meier hoặc mô hình thích hợp) có thể phù hợp hơn khi nhiều yêu cầu chưa có phản hồi; cần xem giả định censoring và định nghĩa event.

### 9.4. Phân khúc có thể giải thích đuôi dài

Nếu phát hiện A có một yêu cầu 40 phút, có thể điều tra:

- Giờ tạo yêu cầu: trong hay ngoài ca trực?
- Loại listing: thông thường, đặc thù hay yêu cầu xác thực bổ sung?
- Thị trường/khu vực: nguồn cung nhiều hay ít?
- Ngày thường/cuối tuần, số lượng yêu cầu đồng thời.
- Phiên bản công cụ hỗ trợ và nhân viên tiếp nhận.
- Ưu tiên ticket, quy tắc SLA và thời điểm tạo phản hồi đầu tiên.

**Cẩn thận với Simpson's paradox:** Dù trong mỗi thị trường A và B có phân phối gần nhau, nếu tỷ trọng thị trường khó khác nhau, biểu đồ gộp có thể khác rõ. Phân tầng theo **biến được xác định trước** và công bố mẫu số; không chọn phân khúc chỉ vì cho kết quả đẹp.

### 9.5. Khi nào có thể loại một điểm khỏi dữ liệu?

Chỉ loại khỏi **metric chuẩn** khi có lý do chất lượng dữ liệu hoặc tiêu chí eligibility **được định nghĩa rõ**; ví dụ:

- Bản ghi duplicate của cùng `request_id`.
- Timestamp sai đơn vị đã được xác minh và không sửa được.
- Yêu cầu test/sandbox không thuộc population.
- Event không phải phản hồi đầu tiên theo định nghĩa nghiệp vụ.

Nếu 40 phút là thời gian chờ **hợp lệ**, việc loại nó khỏi metric chính chỉ vì quá lớn sẽ làm **bias** và che khuất tail risk. Có thể thêm **phân tích độ nhạy**:

- Mean/median gốc.
- Mean giả định loại/capping theo một quy tắc **được công bố**, để cho thấy độ nhạy.
- Tỷ lệ vượt SLA và số điểm bị tác động.

**Luôn giữ số liệu gốc cùng lý do xử lý**, không sửa dữ liệu để biểu đồ “đẹp”.

## 10. SQL minh họa chuẩn bị dữ liệu biểu đồ

Đây là ví dụ **PostgreSQL** với bảng nghiệp vụ giả định `rental_requests`, không phải truy vấn đã chạy trên cơ sở dữ liệu thật. Cần thay tên trường và quy tắc phản hồi theo data contract.

### 10.1. Kiểm tra chất lượng trước khi lọc

```sql
-- Một hàng phải tương ứng một request_id duy nhất.
-- created_at và first_response_at cần cùng chuẩn timestamp/tz.
SELECT
    channel,
    COUNT(*) AS request_rows,
    COUNT(DISTINCT request_id) AS unique_requests,
    COUNT(*) FILTER (
        WHERE first_response_at IS NULL
    ) AS missing_first_response,
    COUNT(*) FILTER (
        WHERE first_response_at < created_at
    ) AS negative_duration_rows,
    COUNT(*) FILTER (
        WHERE created_at IS NULL
    ) AS missing_created_at
FROM rental_requests
WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND channel IN ('A','B')
GROUP BY channel
ORDER BY channel;
```

**Lưu ý:** Bộ lọc `WHERE created_at≥...` loại các dòng `created_at IS NULL` trước khi đếm, nên cột `missing_created_at` ở truy vấn trên **sẽ bằng 0 trong tập đã lọc**; để audit missing timestamp toàn bộ bảng, cần một truy vấn **riêng không có bộ lọc theo created_at**. Không hiểu nhầm “0” trong kết quả đã lọc là không có missing trong nguồn.

Để kiểm tra duplicate **ở phạm vi dữ liệu đã chọn**:

```sql
SELECT request_id, COUNT(*) AS rows_per_request
FROM rental_requests
WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND channel IN ('A','B')
GROUP BY request_id
HAVING COUNT(*) > 1;
```

Nếu có duplicate, phải tìm **nguyên nhân và quy tắc source of truth** trước khi tạo một dòng/request. Không được lấy `MIN(first_response_at)` một cách máy móc nếu trong log có cả tin nhắn tự động và phản hồi thật.

### 10.2. Tính số phút cho yêu cầu đã phản hồi

```sql
WITH eligible AS (
    SELECT
        request_id,
        channel,
        created_at,
        first_response_at
    FROM rental_requests
    WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND channel IN ('A','B')
),
valid_completed AS (
    SELECT
        request_id,
        channel,
        EXTRACT(
            EPOCH FROM (first_response_at - created_at)
        ) / 60.0 AS response_min
    FROM eligible
    WHERE first_response_at IS NOT NULL
      AND first_response_at >= created_at
)
SELECT
    channel,
    COUNT(*) AS completed_requests,
    AVG(response_min) AS mean_minutes,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY response_min
    ) AS median_minutes,
    PERCENTILE_CONT(0.25) WITHIN GROUP (
        ORDER BY response_min
    ) AS q1_minutes,
    PERCENTILE_CONT(0.75) WITHIN GROUP (
        ORDER BY response_min
    ) AS q3_minutes,
    COUNT(*) FILTER (
        WHERE response_min > 15
    ) AS requests_over_15_min
FROM valid_completed
GROUP BY channel
ORDER BY channel;
```

**Không coi output này là KPI cho toàn bộ yêu cầu** nếu có yêu cầu chưa phản hồi. Tập `valid_completed` chỉ chứa **completed requests** và dùng phương pháp phân vị nội suy của PostgreSQL. Tùy nguồn/tập dữ liệu, quartiles có thể khác cách tính **Tukey hinges** của một boxplot khác.

### 10.3. Tại sao SQL tổng hợp chưa đủ để vẽ histogram?

Để vẽ histogram, bạn cần **các giá trị response_min ở grain yêu cầu** hoặc histogram counts theo **bins đã chốt**. Một bảng chỉ có mean/median theo nhóm không thể khôi phục histogram hay outlier chi tiết.

Có thể xuất các dòng `(request_id,channel,response_min)` hợp lệ từ CTE, hoặc tính bin:

```sql
WITH completed AS (
    SELECT
        request_id,
        channel,
        EXTRACT(
            EPOCH FROM (first_response_at - created_at)
        ) / 60.0 AS response_min
    FROM rental_requests
    WHERE first_response_at IS NOT NULL
      AND first_response_at >= created_at
      AND channel IN ('A','B')
)
SELECT
    channel,
    FLOOR(response_min / 5.0) * 5 AS bin_start_min,
    COUNT(*) AS n_requests
FROM completed
WHERE response_min >= 0
GROUP BY channel, FLOOR(response_min / 5.0) * 5
ORDER BY channel, bin_start_min;
```

**Cẩn thận:** CTE trên **không có bộ lọc thời gian của ví dụ trước**; trong dự án thật phải thêm **đúng cohort/cửa sổ giống nhau** trước khi so. Truy vấn này chỉ minh họa biểu thức bin `FLOOR(response_min/5)\times5`. Một bảng histogram đầy đủ còn phải bổ sung **những bin có count=0** để khoảng trống không biến mất khỏi đồ thị.

## 11. Python: tái tạo thống kê, histogram và boxplot

Ví dụ sau dùng **numpy**, **pandas** và **matplotlib**, với chính các số liệu giả định ở mục 2. Mã tự chứa, không cần đọc dữ liệu nội bộ. Khi chạy riêng từng đoạn, hãy chạy đoạn tạo dữ liệu trước.

### 11.1. Tạo hai nhóm và kiểm tra tổng/đơn vị

```python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# 20 yêu cầu ở mỗi kênh, đơn vị PHÚT, đã có phản hồi.
a = np.array([
    1, 2, 2, 3, 3, 3, 4, 5, 5, 6,
    6, 7, 7, 8, 8, 8, 9, 10, 12, 40
], dtype=float)

b = np.array([
    2, 2, 3, 3, 4, 4, 5, 5, 5, 6,
    6, 6, 7, 7, 8, 8, 9, 10, 11, 12
], dtype=float)

df = pd.DataFrame({
    "request_id": (
        [f"A{i:02d}" for i in range(1, 21)]
        + [f"B{i:02d}" for i in range(1, 21)]
    ),
    "channel": ["A"]*20 + ["B"]*20,
    "response_min": np.r_[a, b],
})

assert len(df) == 40
assert df["request_id"].is_unique
assert set(df["channel"]) == {"A", "B"}
assert df.groupby("channel").size().to_dict() == {
    "A": 20, "B": 20
}
assert df["response_min"].notna().all()
assert np.isfinite(df["response_min"]).all()
assert (df["response_min"] >= 0).all()
assert np.isclose(a.sum(), 149)
assert np.isclose(b.sum(), 123)

print(df.head())
```

Nếu thay bộ toy bằng dữ liệu thật, **không được dùng `dropna()` mà không đo số người bị rơi**; phải phân loại no-response, missing log và invalid timestamps theo quy định.

### 11.2. Đọc mean, median và quartiles

```python
summary = (
    df.groupby("channel")["response_min"]
      .agg(
          n="size",
          mean="mean",
          median="median",
          min="min",
          max="max",
      )
)

summary["q1"] = df.groupby("channel")[
    "response_min"
].quantile(0.25)

summary["q3"] = df.groupby("channel")[
    "response_min"
].quantile(0.75)

summary["iqr"] = summary["q3"] - summary["q1"]
summary["lower_fence"] = (
    summary["q1"] - 1.5*summary["iqr"]
)
summary["upper_fence"] = (
    summary["q3"] + 1.5*summary["iqr"]
)

assert np.isclose(summary.loc["A", "mean"], 7.45)
assert np.isclose(summary.loc["B", "mean"], 6.15)
assert np.isclose(summary.loc["A", "median"], 6)
assert np.isclose(summary.loc["B", "median"], 6)
assert np.isclose(summary.loc["A", "q1"], 3)
assert np.isclose(summary.loc["A", "q3"], 8)
assert np.isclose(summary.loc["B", "q1"], 4)
assert np.isclose(summary.loc["B", "q3"], 8)
assert np.isclose(summary.loc["A", "lower_fence"], -4.5)
assert np.isclose(summary.loc["A", "upper_fence"], 15.5)
assert np.isclose(summary.loc["B", "lower_fence"], -2)
assert np.isclose(summary.loc["B", "upper_fence"], 14)

print(summary.round(3))
```

**Vì sao hai phương pháp Q1/Q3 trùng ở đây?** Các phần tử tại ranh giới nội suy đều có cùng giá trị (A: 3 và 8; B: 4 và 8), nên quartiles theo **pandas linear quantile** trùng với cách **median-of-halves** đã tính bằng tay. Với dữ liệu khác, cần thống nhất phương pháp.

### 11.3. Tìm điểm ngoài râu theo từng nhóm

```python
def iqr_outlier_summary(values):
    x = np.asarray(values, dtype=float)
    q1, med, q3 = np.quantile(
        x, [0.25, 0.5, 0.75]
    )
    iqr = q3-q1
    lower = q1-1.5*iqr
    upper = q3+1.5*iqr
    mask = (x < lower) | (x > upper)
    inside = x[~mask]
    return {
        "n": len(x),
        "q1": q1,
        "median": med,
        "q3": q3,
        "iqr": iqr,
        "lower_fence": lower,
        "upper_fence": upper,
        "whisker_low": inside.min(),
        "whisker_high": inside.max(),
        "fliers": x[mask].tolist(),
    }

out_a = iqr_outlier_summary(a)
out_b = iqr_outlier_summary(b)

assert out_a["fliers"] == [40]
assert out_b["fliers"] == []
assert np.isclose(out_a["whisker_low"], 1)
assert np.isclose(out_a["whisker_high"], 12)
assert np.isclose(out_b["whisker_low"], 2)
assert np.isclose(out_b["whisker_high"], 12)

print("A:", out_a)
print("B:", out_b)
```

Trong thực tế, cần xử lý trường hợp **`IQR=0`** khi rất nhiều giá trị giống nhau. Quy tắc 1,5×IQR lúc đó có thể gắn cờ nhiều điểm chỉ lệch nhẹ. Có thể bổ sung logic kiểm tra **MAD, độ phân giải đo, ngưỡng nghiệp vụ và phân tích phân khúc**, thay vì coi danh sách `fliers` là các lỗi phải xóa.

### 11.4. Tính tần số bằng cùng bin edges

```python
bin_edges = np.arange(0, 46, 5)  # 0,5,10,...,45
counts_a, _ = np.histogram(a, bins=bin_edges)
counts_b, _ = np.histogram(b, bins=bin_edges)

assert np.array_equal(
    counts_a, [7, 10, 2, 0, 0, 0, 0, 0, 1]
)
assert np.array_equal(
    counts_b, [6, 11, 3, 0, 0, 0, 0, 0, 0]
)
assert counts_a.sum() == len(a)
assert counts_b.sum() == len(b)

freq_table = pd.DataFrame({
    "bin_left_min": bin_edges[:-1],
    "bin_right_min": bin_edges[1:],
    "count_A": counts_a,
    "count_B": counts_b,
})
freq_table["pct_A"] = (
    100*freq_table["count_A"]/len(a)
)
freq_table["pct_B"] = (
    100*freq_table["count_B"]/len(b)
)

assert np.isclose(freq_table["pct_A"].sum(), 100)
assert np.isclose(freq_table["pct_B"].sum(), 100)
print(freq_table)
```

**Kiểm tra biên:** `np.histogram` dùng bins nửa mở ở phần lớn khoảng, nên **40 phút** thuộc bin `[40,45)` như bảng. Với các phần mềm khác, kiểm tra quy tắc xử lý **giá trị đúng ở biên** trước khi so tần số.

### 11.5. Vẽ histogram đầy đủ trên cùng trục

```python
fig, ax = plt.subplots(figsize=(9, 4.5))

ax.hist(
    a, bins=bin_edges,
    histtype="step", linewidth=2,
    label="Kênh A (n=20)",
)
ax.hist(
    b, bins=bin_edges,
    histtype="step", linewidth=2,
    label="Kênh B (n=20)",
)

ax.axvline(
    15, linestyle="--",
    label="SLA: quá 15 phút"
)
ax.set_xlim(0, 45)
ax.set_ylim(bottom=0)
ax.set_xticks(bin_edges)
ax.set(
    xlabel="Thời gian đến phản hồi đầu tiên (phút)",
    ylabel="Số yêu cầu trong bin 5 phút",
    title="Histogram cùng bin: thấy đuôi phải 40 phút ở A",
)
ax.legend()
plt.tight_layout()
plt.show()
```

**Tại sao dùng `histtype="step"`?** Hai nhóm vẽ trên cùng trục và các đường viền khác nhau giúp không che lẫn các cột. Nếu dùng density, cần đổi `ylabel` và giải thích **diện tích**, không gọi đó là count.

### 11.6. Vẽ boxplot với râu 1,5×IQR

```python
fig, ax = plt.subplots(figsize=(6, 5))

ax.boxplot(
    [a, b],
    whis=1.5,
    showfliers=True,
    showmeans=False,
)
ax.set_xticks([1, 2])
ax.set_xticklabels(["Kênh A (n=20)", "Kênh B (n=20)"])
ax.axhline(
    15, linestyle="--",
    label="SLA: quá 15 phút"
)
ax.set_ylim(0, 45)
ax.set(
    ylabel="Thời gian phản hồi (phút)",
    title="Boxplot: median 6 ở cả hai; A có một flier 40",
)
ax.legend()
plt.tight_layout()
plt.show()
```

**Cách đọc đúng hình:** vạch trong mỗi hộp là **median 6**, không phải mean. Râu trên A tới **12**; **40** là điểm riêng nằm ngoài râu. Vì khoảng 0–45 khá rộng, các hộp có thể nhìn nhỏ; có thể bổ sung **dot plot/zoom có ghi rõ** chứ không che điểm 40.

### 11.7. Vẽ bằng phần trăm khi hai nhóm có n khác nhau

Trong toy `n_A=n_B=20`, so count là hợp lý. Nếu số lượng khác nhau, dùng tỷ lệ theo nhóm:

```python
fig, ax = plt.subplots(figsize=(9, 4.5))

weights_a = np.full(len(a), 100.0/len(a))
weights_b = np.full(len(b), 100.0/len(b))

ax.hist(
    a, bins=bin_edges, weights=weights_a,
    histtype="step", linewidth=2,
    label="A (% trong kênh)",
)
ax.hist(
    b, bins=bin_edges, weights=weights_b,
    histtype="step", linewidth=2,
    label="B (% trong kênh)",
)

ax.set_xlim(0, 45)
ax.set_ylim(bottom=0)
ax.set(
    xlabel="Thời gian phản hồi (phút)",
    ylabel="% yêu cầu của mỗi kênh trong bin",
    title="Histogram theo tỷ lệ, cùng bin 5 phút"
)
ax.legend()
plt.tight_layout()
plt.show()
```

**Đây là phần trăm theo bin** (cộng các cột của một nhóm được 100%), **không phải probability density**. Khi dùng `density=True` thì tổng **diện tích** của các cột, không phải tổng chiều cao, bằng 1.

### 11.8. Kiểm tra tail, p95 và độ nhạy mean

```python
sla = 15.0
over_sla_a = int((a > sla).sum())
over_sla_b = int((b > sla).sum())

p90_a, p95_a = np.quantile(a, [0.90, 0.95])
p90_b, p95_b = np.quantile(b, [0.90, 0.95])

mean_a_without_40 = a[a != 40].mean()

assert over_sla_a == 1
assert over_sla_b == 0
assert np.isclose(over_sla_a/len(a), 0.05)
assert np.isclose(over_sla_b/len(b), 0.0)
assert np.isclose(p90_a, 10.2)
assert np.isclose(p90_b, 10.1)
assert np.isclose(p95_a, 13.4)
assert np.isclose(p95_b, 11.05)
assert np.isclose(mean_a_without_40, 109/19)

print({
    "SLA_over_15_pct_A": 100*over_sla_a/len(a),
    "SLA_over_15_pct_B": 100*over_sla_b/len(b),
    "P90_A": p90_a,
    "P90_B": p90_b,
    "P95_A": p95_a,
    "P95_B": p95_b,
    "mean_A_all_20": a.mean(),
    "mean_A_excluding_40_diagnostic_only": mean_a_without_40,
})
```

**Không suy rộng p95 của 20 người sang toàn thị trường một cách chắc chắn.** Một lần quan sát 40 phút có thể làm P95/P99 thay đổi đáng kể; các phân vị mẫu cần sample size, convention và uncertainty rõ ràng.

### 11.9. Lưu bảng có `request_id` để drill-down chứ không xóa

```python
fence_by_group = {
    "A": out_a["upper_fence"],
    "B": out_b["upper_fence"],
}

df["upper_fence"] = df["channel"].map(fence_by_group)
df["flag_high_iqr"] = (
    df["response_min"] > df["upper_fence"]
)
flagged = df.loc[
    df["flag_high_iqr"],
    ["request_id", "channel", "response_min", "upper_fence"]
]

assert flagged["request_id"].tolist() == ["A20"]
assert flagged["response_min"].tolist() == [40.0]

print(flagged)
```

Trong thực tế, bảng flagged nên được nối với **metadata nghiệp vụ hợp lệ** để kiểm tra nguyên nhân; việc lấy `A20` từ toy chỉ cho biết đây là **ứng viên cần xem**, không phải đã chứng minh có lỗi dữ liệu.

## 12. Thực hành R base: histogram, boxplot và IQR

Các đoạn R dưới đây dùng **base R**, không cần gói ngoài. Chạy phần dựng dữ liệu trước những phần tiếp theo.

### 12.1. Dựng hai dãy và kiểm tra số liệu

```r
a <- c(
  1,2,2,3,3,3,4,5,5,6,
  6,7,7,8,8,8,9,10,12,40
)

b <- c(
  2,2,3,3,4,4,5,5,5,6,
  6,6,7,7,8,8,9,10,11,12
)

dat <- data.frame(
  request_id=c(
    sprintf("A%02d",1:20),
    sprintf("B%02d",1:20)
  ),
  channel=c(rep("A",20),rep("B",20)),
  response_min=c(a,b),
  stringsAsFactors=FALSE
)

stopifnot(
  nrow(dat)==40L,
  !anyDuplicated(dat$request_id),
  length(a)==20L, length(b)==20L,
  sum(a)==149, sum(b)==123,
  all(is.finite(dat$response_min)),
  all(dat$response_min>=0)
)

print(head(dat))
```

### 12.2. Quartiles và outliers

```r
stats_group <- function(x) {
  qs <- quantile(
    x, probs=c(.25,.5,.75), type=7,
    names=FALSE
  )
  q1 <- qs[1]
  med <- qs[2]
  q3 <- qs[3]
  iqr <- q3-q1
  lo <- q1-1.5*iqr
  hi <- q3+1.5*iqr
  fliers <- x[x<lo | x>hi]
  inside <- x[x>=lo & x<=hi]
  list(
    mean=mean(x), q1=q1, median=med, q3=q3,
    iqr=iqr, lower_fence=lo, upper_fence=hi,
    whisker_low=min(inside),
    whisker_high=max(inside),
    fliers=fliers
  )
}

sa <- stats_group(a)
sb <- stats_group(b)

stopifnot(
  isTRUE(all.equal(sa$mean,7.45)),
  isTRUE(all.equal(sb$mean,6.15)),
  isTRUE(all.equal(sa$median,6)),
  isTRUE(all.equal(sb$median,6)),
  isTRUE(all.equal(sa$q1,3)),
  isTRUE(all.equal(sa$q3,8)),
  isTRUE(all.equal(sb$q1,4)),
  isTRUE(all.equal(sb$q3,8)),
  isTRUE(all.equal(sa$upper_fence,15.5)),
  isTRUE(all.equal(sb$upper_fence,14)),
  identical(as.numeric(sa$fliers),40),
  length(sb$fliers)==0L
)

print(sa)
print(sb)

# boxplot.stats() của R dùng Tukey hinges;
# bộ toy này cho cùng Q1/Q3 với type=7.
stopifnot(
  identical(as.numeric(boxplot.stats(a,coef=1.5)$out),40),
  length(boxplot.stats(b,coef=1.5)$out)==0L
)
```

**Lưu ý về R:** `quantile(...,type=7)` dùng nội suy kiểu 7; `boxplot.stats()` theo **Tukey hinges**. Bộ toy được chọn sao cho chúng trùng quartiles. Với dữ liệu khác, không nên mặc định hai hàm luôn đồng nhất.

### 12.3. Histogram cùng bin width và trục

```r
edges <- seq(0,45,by=5)

hist_a <- hist(
  a, breaks=edges, right=FALSE,
  include.lowest=TRUE, plot=FALSE
)
hist_b <- hist(
  b, breaks=edges, right=FALSE,
  include.lowest=TRUE, plot=FALSE
)

stopifnot(
  identical(as.integer(hist_a$counts),
            c(7L,10L,2L,0L,0L,0L,0L,0L,1L)),
  identical(as.integer(hist_b$counts),
            c(6L,11L,3L,0L,0L,0L,0L,0L,0L)),
  sum(hist_a$counts)==20L,
  sum(hist_b$counts)==20L
)

# Hai hình vẽ riêng nhưng giữ cùng xlim, ylim và breaks.
hist(
  a, breaks=edges, right=FALSE,
  include.lowest=TRUE, freq=TRUE,
  xlim=c(0,45), ylim=c(0,11),
  main="Kênh A (n=20)",
  xlab="Thời gian phản hồi (phút)",
  ylab="Số yêu cầu"
)
abline(v=15,lty=2)

hist(
  b, breaks=edges, right=FALSE,
  include.lowest=TRUE, freq=TRUE,
  xlim=c(0,45), ylim=c(0,11),
  main="Kênh B (n=20)",
  xlab="Thời gian phản hồi (phút)",
  ylab="Số yêu cầu"
)
abline(v=15,lty=2)
```

**Cảnh báo về quy ước cạnh bin:** Các thư viện đôi khi có quy tắc riêng đối với giá trị **đúng ở điểm biên**. Trong R, `right=FALSE` biểu thị các khoảng đóng trái; cần bảo đảm dùng cùng quy ước khi đối chiếu với Python.

### 12.4. Boxplot với râu 1,5×IQR

```r
boxplot(
  list("Kênh A (n=20)"=a,"Kênh B (n=20)"=b),
  range=1.5, outline=TRUE,
  ylim=c(0,45),
  ylab="Thời gian phản hồi (phút)",
  main="Cùng median, khác đuôi phải"
)
abline(h=15,lty=2)
```

**Không đọc đường trong hộp là mean**. Nếu muốn so mean, hãy dùng thêm bảng số liệu hoặc đánh dấu mean với chú thích riêng.

### 12.5. Percentile và SLA

```r
stopifnot(
  isTRUE(all.equal(quantile(a,.90,names=FALSE),10.2)),
  isTRUE(all.equal(quantile(b,.90,names=FALSE),10.1)),
  isTRUE(all.equal(quantile(a,.95,names=FALSE),13.4)),
  isTRUE(all.equal(quantile(b,.95,names=FALSE),11.05)),
  sum(a>15)==1L,
  sum(b>15)==0L,
  isTRUE(all.equal(mean(a[a!=40]),109/19))
)

print(list(
  sla_over_15_pct_A=100*mean(a>15),
  sla_over_15_pct_B=100*mean(b>15),
  p95_A=unname(quantile(a,.95)),
  p95_B=unname(quantile(b,.95))
))
```

**Điểm cần nhớ khi viết báo cáo:** percentile từ 20 quan sát có tính bất định lớn; gắn nhãn `n=20` và cách nội suy, không suy ra một quy luật tail ổn định của thị trường chỉ từ một nhóm nhỏ.

## 13. Cách đọc biểu đồ qua những câu hỏi phản biện

### 13.1. “Vì sao A có mean lớn hơn khi median bằng B?”

Vì mean nhạy với một giá trị cực lớn **40 phút** trong A. Trung vị ở giữa dãy không đổi khi một quan sát cuối tăng từ 12 lên 40. Histogram thể hiện điểm xa; boxplot gắn cờ điểm 40 theo IQR.

### 13.2. “Đỉnh histogram cao hơn có nghĩa phần lớn người dùng ở đó?”

Không phải lúc nào. Cột cao nhất chỉ cho biết **bin đông nhất theo cách chia đã chọn**. Nếu A có 20 yêu cầu, B có 2.000, count không so trực tiếp được. Nếu bin width khác nhau, count càng khó so. Cần dùng **% theo nhóm/density** và cùng bin edges khi mục tiêu là **so hình dạng**.

### 13.3. “B không có outlier thì B không có vấn đề?”

Không. B có thể có yêu cầu **12 phút**, vẫn vi phạm nếu SLA là ≤10 phút. Và một nhóm có toàn bộ yêu cầu **đều rất chậm nhưng giống nhau** có thể không có chấm ngoài râu. Outlier detection đo **độ xa tương đối theo phân phối**, không thay quy tắc kinh doanh.

### 13.4. “Boxplot có thể kết luận phân phối chuẩn?”

Không. Hộp và râu giống nhau có thể đến từ nhiều phân phối khác nhau; boxplot không kiểm tra được tính chuẩn, nhiều đỉnh hay zero inflation một cách đầy đủ. Cần histogram, Q–Q plot/kiểm định phù hợp nếu giả định phân phối chuẩn thật sự cần cho phương pháp tiếp theo.

### 13.5. “Có nên vẽ boxplot sau log transform?”

Có thể hữu ích khi thời gian dương lệch mạnh, nhưng:

- Phải ghi trục là **`\log(x)`** hoặc **`\log(1+x)`**, không ghi đơn giản “phút”.
- Với log thông thường, `x=0` không xác định.
- **Hàng rào IQR trên thang log** có thể gắn cờ **khác** hàng rào trên thang phút gốc.
- Nếu mục tiêu là SLA **15 phút**, cần đánh dấu trên thang tương ứng hoặc dùng biểu đồ gốc kèm bảng tỷ lệ vượt SLA.

**Không dùng log transform để khiến đuôi dài trông nhỏ rồi bỏ qua những yêu cầu phản hồi thật sự chậm.**

### 13.6. “Có thể biết kênh nào tốt hơn chỉ từ hai boxplot?”

Chỉ có thể nói về **phân phối quan sát trong mẫu**. Muốn kết luận kênh nào **gây ra** phản hồi nhanh hơn, phải xét cơ chế phân tuyến, độ phức tạp yêu cầu, khung giờ, randomization hoặc các giả định nhận diện nhân quả. Muốn kết luận khác biệt **trong tổng thể**, cần xét thiết kế lấy mẫu, uncertainty và cỡ mẫu, không chỉ vị trí hai median.

## 14. Những sai lầm phổ biến khi đọc histogram và boxplot

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Nhìn mean rồi kết luận phần lớn quan sát cao | Mean bị đuôi dài kéo lên | Xem histogram, median, Q1/Q3 và các điểm xa. |
| Nhầm **lệch phải** với “phần lớn giá trị lớn” | Đảo nghĩa của hướng đuôi | Lệch phải nghĩa **đuôi kéo về phía giá trị lớn**, không phải mọi điểm lớn. |
| Coi `mean>median` là bằng chứng chắc chắn phân phối lệch phải | Có thể có nhiều đỉnh hoặc cấu trúc khác | Xem hình phân phối và quantiles, không một bất đẳng thức duy nhất. |
| Dùng bins khác nhau cho A và B | Cột cao/thấp có thể do bin width | Dùng **cùng bin edges** và cùng quy tắc biên. |
| So count khi cỡ mẫu rất khác | Nhầm quy mô với hình dạng | Dùng %/density, kèm cỡ mẫu. |
| Cho rằng density bằng % | Sai thang đo; density có thể vượt 1 | Nhớ **diện tích dưới histogram density bằng 1**. |
| Dùng bins có độ rộng khác rồi so chiều cao count | Bin rộng tự đếm nhiều hơn | Dùng density hoặc tần suất chia độ rộng nếu cần so hình dạng. |
| Zoom đến 15 phút và không nhắc điểm 40 | Che mất đuôi phải | Luôn có hình tổng quan; ghi số điểm bị cắt ở hình zoom. |
| Nhầm đường giữa hộp là mean | Diễn giải sai trung tâm | Đường giữa hộp thường là **median**. |
| Coi râu boxplot luôn là min/max | Không thấy rằng 40 nằm ngoài râu | Đọc quy tắc râu: 1,5×IQR hay cách khác. |
| Coi hàng rào IQR là whisker endpoint | Vẽ râu đến 15,5 dù không có điểm ở đó | Râu tới **quan sát thực cuối** còn trong hàng rào. |
| Q1/Q3 của hai công cụ khác nhau rồi cho rằng dữ liệu sai | Có nhiều quantile conventions | Ghi **percentile method/Tukey hinges** và so quy ước. |
| Tự xóa mọi outlier | Xóa trường hợp nghiệp vụ quan trọng, bias mean/tail | Xác minh nguồn, chỉ sửa lỗi đã chứng minh; báo độ nhạy. |
| Coi outlier là anomaly theo nghĩa business | Một điểm có thể hợp lệ dù rất xa | Kết hợp SLA, ngưỡng domain và drill-down. |
| Không có chấm ngoài râu nên kết luận không có sự cố | Phân phối có thể đều chậm hoặc SLA khác IQR | Tính trực tiếp tỷ lệ vượt ngưỡng nghiệp vụ. |
| Nói kênh A “gây ra” chậm hơn từ boxplot | Không có nhận diện nhân quả | Xem selection, lịch ca, loại yêu cầu, thiết kế thử nghiệm phù hợp. |
| Dùng `NULL=0` cho thời gian chưa phản hồi | Tạo đỉnh giả tại 0 và giảm mean | Phân biệt missing, no-response, censoring và true zero. |
| Bỏ yêu cầu chưa được trả lời khỏi dashboard mà không chú thích | Chỉ đo successful/completed requests | Báo tỷ lệ chưa phản hồi, maturity và phân tích time-to-event nếu cần. |
| Không xử lý duplicate `request_id` | Histogram bị đếm một yêu cầu nhiều lần | Kiểm tra khóa và event lineage. |
| Trộn giây và phút | Điểm cực đoan giả tạo | Chuẩn hóa đơn vị và timestamp trước khi vẽ. |
| Đánh giá p95 trên 20 quan sát là chỉ số ổn định | Một điểm đuôi có thể làm p95 thay đổi mạnh | Báo n, phương pháp nội suy và uncertainty. |
| Coi 1/20 vượt SLA là tỷ lệ chính xác của toàn thị trường | Mẫu rất nhỏ, có selection/time effects | Tăng mẫu theo kế hoạch và đánh giá tính đại diện. |
| Log-transform rồi không đổi nhãn trục | Người đọc hiểu sai đơn vị/khoảng cách | Ghi `log`/`log1p` và giữ bảng metric trên thang gốc. |
| Vẽ boxplot nhưng không chỉ rõ n theo nhóm | Hộp của n=5 dễ bị đọc như n=5.000 | Hiện `n` và thêm điểm dữ liệu khi mẫu nhỏ. |

## 15. Quy trình đưa phát hiện thành hành động DATA_ANALYTICS

### 15.1. Trình tự đề xuất

1. **Xác định câu hỏi:** “Thời gian phản hồi điển hình thế nào?”, “Có tail risk không?”, “Nhóm nào vượt SLA nhiều hơn?”.
2. **Chốt metric và đơn vị:** `response_min` là thời gian từ tạo yêu cầu tới phản hồi đầu tiên, phút/yêu cầu, với quy tắc trạng thái phản hồi.
3. **Kiểm tra dữ liệu:** `request_id`, trùng, timestamp, đơn vị, giá trị âm, missing, yêu cầu còn chờ và ingestion lag.
4. **Báo số mẫu:** tổng yêu cầu, số đã phản hồi, số chưa phản hồi và số bị loại vì không hợp lệ — tách theo kênh.
5. **Vẽ histogram đầy đủ:** cùng bins và cùng thang; thử bin widths hợp lý để kiểm tra cấu trúc.
6. **Vẽ boxplot:** cùng trục, nêu quy tắc quartile/whisker và số chấm ngoài râu.
7. **Báo số đo gốc:** mean, median, Q1/Q3/IQR, tỷ lệ vượt SLA và một vài phân vị tail phù hợp.
8. **Drill-down điểm xa:** xác minh nguyên nhân và bối cảnh, không xóa theo cảm tính.
9. **Đánh giá độ nhạy:** xem kết quả có bị một điểm chi phối không; nếu có, nói rõ.
10. **Lựa chọn hành động:** điều tra lỗi tracking, thiếu nhân sự ca trực, SLA theo phân khúc hoặc thu thập thêm dữ liệu — đúng với bằng chứng hiện có.

### 15.2. Một bảng báo cáo tối thiểu

| Chỉ tiêu | Kênh A | Kênh B | Cách diễn giải |
|---|---:|---:|---|
| Số yêu cầu đã phản hồi trong toy | **20** | **20** | Cỡ mẫu rất nhỏ. |
| Mean (phút) | **7,45** | **6,15** | Nhạy với điểm 40 của A. |
| Median (phút) | **6** | **6** | Thời gian điển hình giống nhau trong mẫu. |
| Q1–Q3 (phút) | **3–8** | **4–8** | 50% quan sát giữa của A rộng hơn chút. |
| IQR (phút) | **5** | **4** | Thước đo phân tán robust. |
| Nhóm <10 phút | **17/20 (85%)** | **17/20 (85%)** | Giống nhau theo ngưỡng này. |
| Vượt SLA >15 phút | **1/20 (5%)** | **0/20 (0%)** | Khác trong mẫu; chưa suy rộng chắc chắn. |
| Ngoại lệ 1,5×IQR | **1: 40 phút** | **0** | Nhãn chẩn đoán, không phải lỗi tự động. |

### 15.3. Một câu hỏi tiếp theo có thể kiểm chứng

Thay vì kết luận “kênh A vận hành kém”, có thể đặt giả thuyết:

> “Yêu cầu A mất 40 phút có rơi vào giờ ngoài ca trực hoặc luồng xác thực bổ sung không? Nếu có, tỷ lệ vượt SLA theo **giờ tạo, loại yêu cầu và mức ưu tiên** có khác giữa kênh A/B trên số mẫu đủ lớn hay không?”

Đây là **bước tiếp theo có căn cứ** từ biểu đồ: tận dụng phát hiện tail risk để kiểm tra cơ chế, thay vì biến một chấm ngoài râu thành quyết định nhân quả.

## 16. Bài tập tự luyện

**Bài 1–11 và bài 15** dùng **duy nhất bảng 40 yêu cầu toy ở mục 2**, trừ khi bài ghi rõ thay đổi giả định để tính độ nhạy. **Bài 12–14 là tình huống độc lập**, không cộng dữ liệu của chúng vào bảng chính. Trước khi mở đáp án, hãy thử tính bằng tay hoặc chạy lại mã Python/R.

### Bài 1 — Trung bình và trung vị

Tính mean và median của hai kênh. Vì sao mean A cao hơn B nhưng median lại bằng nhau? Viết câu mô tả **không dùng từ nhân quả**.

### Bài 2 — Đếm histogram bin 5 phút

Với bins `[0,5)`, `[5,10)`, `[10,15)`, ..., `[40,45)`, đếm tần số của A/B cho từng bin. Kiểm tra tổng từng nhóm bằng 20.

### Bài 3 — Thay bin width thành 10 phút

Đếm lại các bins `[0,10)`, `[10,20)`, `[20,30)`, `[30,40)`, `[40,50)`. Những chi tiết nào mất khi dùng bin rộng hơn? Giá trị 40 thuộc bin nào?

### Bài 4 — Đọc count và density

Kênh A có đúng một yêu cầu ở bin `[40,45)`, độ rộng 5 phút. Tính **count**, **proportion**, **phần trăm** và **density height** của bin. Tổng chiều cao tất cả cột density có nhất thiết bằng 1 không?

### Bài 5 — Quartiles, IQR và râu của A

Tính `Q_1`, median, `Q_3`, `IQR`, hàng rào dưới/trên và vị trí râu dưới/trên của A theo quy tắc 1,5×IQR. Vì sao râu trên không tới 15,5?

### Bài 6 — Quartiles và điểm ngoài râu của B

Tính `Q_1, Q_3, IQR`, hai hàng rào và số điểm ngoài râu của B. Có thể suy ra B không bao giờ gặp phản hồi chậm không?

### Bài 7 — Hình dạng và hướng lệch

Histogram A có một điểm tại 40 phút và nhiều quan sát ở 0–10. Đó là đuôi trái hay đuôi phải? Tại sao **chỉ vị trí median trong hộp** có thể gây hiểu nhầm về hướng skew của toàn bộ A?

### Bài 8 — Ảnh hưởng của điểm 40 phút

Tính mean A khi **loại riêng điểm 40 chỉ để đánh giá độ nhạy**. Cỡ mẫu còn bao nhiêu? Có nên dùng mean mới làm KPI chính mà không có lý do QA không?

### Bài 9 — Phần trăm vượt SLA

Ngưỡng giả định là **>15 phút**. Tính tỷ lệ vượt SLA của A và B. Nếu thay ngưỡng thành **>10 phút**, tỷ lệ của mỗi kênh là bao nhiêu? Vì sao ngưỡng SLA và ngưỡng outlier khác nhau?

### Bài 10 — P95 phụ thuộc cách tính

Với công thức nội suy tuyến tính thường dùng `h=(n-1)p` (vị trí bắt đầu từ 0), tính `P_{95}` của A và B. Giải thích vì sao `P_{95,A}` nhỏ hơn 40 và tại sao n=20 có thể làm percentile rất thiếu ổn định.

### Bài 11 — Viết kết luận bằng hai biểu đồ

Viết đoạn 4–6 câu gồm: (i) `n`, (ii) median, (iii) mean, (iv) ngoại lệ 40 phút, (v) một giới hạn suy luận, (vi) một hành động cần kiểm tra.

### Bài 12 — Nhóm có kích thước khác nhau (ví dụ độc lập)

Trong một báo cáo khác, kênh C có **7 yêu cầu trong một bin trên tổng 20**, kênh D có **60 yêu cầu trong bin tương ứng trên tổng 200**. So sánh count và tỷ lệ theo nhóm. Kênh nào **tập trung hơn theo tỷ lệ** trong bin? Nêu cách vẽ so công bằng.

### Bài 13 — Dữ liệu chưa phản hồi (ví dụ độc lập)

Một hệ thống có 100 yêu cầu, chỉ 80 đã có phản hồi; 20 yêu cầu khác vẫn chờ ở snapshot. Analyst tạo histogram của 80 thời gian và báo “thời gian phản hồi của 100 yêu cầu”. Sai ở đâu? Cần ghi báo cáo gì thêm hoặc dùng cách phân tích nào?

### Bài 14 — IQR bằng 0 (ví dụ độc lập)

Một nhóm có 20 số đo: 19 giá trị bằng 5 phút và một giá trị bằng 6 phút. Tính Q1, Q3, IQR, hàng rào trên; điểm 6 có bị gắn cờ theo `x>Q_3+1,5IQR` không? Có nên khẳng định 6 phút là lỗi không?

### Bài 15 — Kiểm chứng tính trung thực của hình

Một đồng nghiệp chỉ đăng histogram kênh A với trục 0–15 phút và xóa chấm 40 trên boxplot; đồng nghiệp khác dùng bins rộng 2 phút cho A và 10 phút cho B. Chỉ ra ít nhất **ba vấn đề** và đề xuất phiên bản biểu đồ công bằng hơn.

## 17. Gợi ý tự đối chiếu

<details>
<summary>Mở đáp án và cách lập luận</summary>

**Bài 1.** Tổng A **149 phút**, mean `149/20=7,45`; tổng B **123 phút**, mean `123/20=6,15`. Quan sát thứ 10 và 11 đều là **6** ở cả hai nhóm, nên median đều **6 phút**. Điểm 40 của A kéo mean lên nhưng không đổi median. Câu đúng: “Trong mẫu toy, mean A cao hơn B 1,30 phút, còn median bằng nhau; cần xem đuôi phải của A.”

**Bài 2.** Theo thứ tự bins 5 phút từ `[0,5)` đến `[40,45)`:

- **A:** `(7,10,2,0,0,0,0,0,1)`, tổng **20**.
- **B:** `(6,11,3,0,0,0,0,0,0)`, tổng **20**.

**Bài 3.** Với bins 10 phút:

- A: `(17,2,0,0,1)`.
- B: `(17,3,0,0,0)`.

Chi tiết trong 0–10 phút bị gộp, nhưng điểm **40** vẫn nằm trong **`[40,50)`**. Các kết quả thuộc cùng bộ toy, không phải dữ liệu mới.

**Bài 4.** Count=**1**; proportion `1/20=0,05`; phần trăm **5%**. Density height với bin width 5: `1/(20\times5)=0,01` trên một phút. Tổng **diện tích** `\sum_j density_j\times width_j=1`, **không phải** tổng chiều cao luôn bằng 1.

**Bài 5.** A có `Q_1=3`, median `6`, `Q_3=8`, `IQR=5`; hàng rào **−4,5** và **15,5**. Râu dưới **1**, râu trên **12** vì **12 là quan sát lớn nhất trong hàng rào**. Giá trị **40** là chấm ngoài râu. Không có quan sát ở 15,5 để vẽ râu tới đó.

**Bài 6.** B có `Q_1=4`, median `6`, `Q_3=8`, `IQR=4`; hàng rào **−2** và **14**. Min=2, max=12, tất cả ở trong hàng rào nên **không có flier theo 1,5×IQR**. Điều này không nói B không có thời gian phản hồi chậm theo **ngưỡng SLA khác** hoặc ở những lần lấy mẫu khác.

**Bài 7.** **Lệch phải/đuôi phải dài**: một yêu cầu 40 phút nằm xa các giá trị 1–12. Bên trong hộp A, median=6 cách Q1=3 là **3**, cách Q3=8 là **2**, có thể nhìn như phần dưới hộp rộng hơn; nhưng **hình dạng đuôi toàn bộ** còn bao gồm chấm 40, nên không kết luận chỉ từ vị trí median.

**Bài 8.** Bỏ 40 **chỉ để tính độ nhạy**, tổng còn `149-40=109` phút, `n=19`, mean `109/19≈5,74` phút. Cần giữ số gốc **7,45** nếu 40 là thời gian thật; chỉ loại khi có lý do dữ liệu/eligibility rõ ràng.

**Bài 9.** Với ngưỡng **>15**, A **1/20=5%**, B **0/20=0%**. Với ngưỡng **>10**, A có hai giá trị **12 và 40** → **2/20=10%**; B có **11 và 12** → **2/20=10%**. SLA do nghiệp vụ định nghĩa chung; hàng rào IQR tùy phân phối từng nhóm và chỉ là quy tắc đánh dấu điểm xa.

**Bài 10.** Với `n=20` và `p=0,95`, chỉ số vị trí `(n-1)p=19(0,95)=18,05` (zero-based). A có giá trị tại index 18 bằng 12, index 19 bằng 40:

\[
P_{95,A}=12+0{,}05(40-12)=\mathbf{13{,}4}.
\]

B có giá trị tại index 18 bằng 11, index 19 bằng 12:

\[
P_{95,B}=11+0{,}05(12-11)=\mathbf{11{,}05}.
\]

P95 không phải max. Với 20 điểm, thay một quan sát lớn có thể làm phân vị đuôi thay đổi mạnh; những quy ước percentile khác có thể cho số khác.

**Bài 11.** Ví dụ: “Hai kênh A/B đều có 20 yêu cầu thuê đã phản hồi. Histogram cho thấy phần lớn yêu cầu nằm trong 0–10 phút và A có một điểm 40 phút ở đuôi phải. Boxplot cho median **6 phút** ở cả hai, IQR A=5 và B=4, trong đó 40 phút của A được gắn cờ ngoài râu. Mean A=7,45 phút, B=6,15 phút, chịu ảnh hưởng của điểm đuôi của A. Cỡ mẫu nhỏ và luồng phân tuyến không ngẫu nhiên nên chưa thể kết luận kênh A gây chậm hơn. Nên đối soát request 40 phút và phân tích SLA trên cohort lớn hơn theo giờ/loại yêu cầu.”

**Bài 12.** Count C=7 và D=60 nhưng tỷ lệ C `7/20=35\%`, D `60/200=30\%`. Theo **tỷ lệ trong bin**, C tập trung hơn; histogram count của D cao chỉ vì n lớn. Dùng phần trăm/density với **bin edges chung**, hiển thị `n_C=20` và `n_D=200`.

**Bài 13.** Histogram của 80 yêu cầu đã phản hồi chỉ mô tả **completed requests**, không mô tả thời gian chờ của cả 100; 20 yêu cầu có thể bị **right-censored**. Phải báo **80/100 đã phản hồi, 20/100 chưa**, thời điểm snapshot/cửa sổ đo; nếu mục tiêu là thời gian đến phản hồi của mọi yêu cầu, cân nhắc **survival analysis** với thông tin censoring và các giả định thích hợp.

**Bài 14.** Với 19 điểm 5 và một điểm 6, `Q_1=Q_3=5`, `IQR=0`; hàng rào trên bằng **5**. Vì `6>5`, điểm 6 sẽ được gắn cờ theo quy tắc số học. **Không chứng minh 6 phút là lỗi**: dữ liệu có độ phân giải thấp/nhiều ties, nên quy tắc IQR phải kết hợp QA và ngưỡng nghiệp vụ.

**Bài 15.** Ít nhất ba vấn đề: (i) cắt trục 0–15 che điểm 40, (ii) xóa chấm trên boxplot che ngoại lệ quan sát, (iii) dùng bin widths 2 và 10 khác nhau làm cột không so trực tiếp được; thêm các vấn đề có thể là thiếu n, thiếu định nghĩa trục y và không nêu đơn vị. Cần **histogram tổng quan 0–45 với bin edges chung**, boxplot đầy đủ có chấm 40 và median, có bảng mean/median/IQR/n và SLA.

</details>

## Checklist kiểm tra trước khi công bố trực quan hóa

- [ ] Đã viết rõ **câu hỏi kinh doanh**, biến muốn phân tích và loại kết luận được phép.
- [ ] Dữ liệu ở đúng **grain** một `request_id`/quan sát; không có join nhân bản.
- [ ] Đã ghi **đơn vị phút**, cửa sổ thời gian và điều kiện eligibility.
- [ ] Đã phân biệt **zero hợp lệ**, **NULL**, dữ liệu sai và **chưa có phản hồi**.
- [ ] Đã đối soát timestamp, timezone, clock skew, đơn vị giây/phút và sự kiện phản hồi đầu tiên.
- [ ] Nếu có right censoring, đã ghi rõ histogram chỉ gồm completed requests hoặc dùng phương pháp phù hợp.
- [ ] Đã báo **`n` và missing** của từng nhóm; không chỉ đưa ra hình.
- [ ] Histogram dùng **bins có ý nghĩa và đúng quy ước biên**, không chọn chỉ để tạo kết quả mong muốn.
- [ ] Khi so nhóm, đã dùng **cùng bin edges và cùng thang giá trị**.
- [ ] Trục tung nói rõ **count**, **% theo nhóm** hay **density**.
- [ ] Không âm thầm **cắt trục** để che đuôi; nếu có zoom, ghi số quan sát ngoài khung.
- [ ] Đã xem **trung tâm, độ trải, đuôi, nhiều đỉnh, zero inflation và khoảng trống**.
- [ ] Boxplot nêu **median, Q1, Q3, IQR, whisker rule và flier definition**.
- [ ] Đã kiểm tra **quantile method** khi so Python, R và dashboard.
- [ ] Không đọc **đường median** như mean hay **hàng rào IQR** như vị trí đầu râu.
- [ ] Đã tính các giá trị ngoài râu từ **dữ liệu gốc**, không chỉ nhìn chấm bằng mắt.
- [ ] Các điểm ngoài râu được **xác minh bằng request_id** trước khi quyết định xử lý.
- [ ] Không tự xóa outlier thật; nếu thay đổi tập phân tích, công bố **mẫu số và lý do**.
- [ ] Đã tính **KPI SLA theo một ngưỡng nghiệp vụ chung**, không lấy hàng rào IQR làm SLA.
- [ ] Các phân vị đuôi đi kèm **cỡ mẫu, phương pháp tính và giới hạn uncertainty**.
- [ ] Khi so kênh vận hành, tránh suy diễn **nhân quả** khi chưa có thiết kế nhận diện.
- [ ] Kết luận nêu rõ **phát hiện mô tả**, **điều chưa biết** và **bước điều tra tiếp theo**.

## Ghi nhớ

**Histogram trả lời “phân phối có hình dạng gì?”, boxplot trả lời “trung vị, khoảng giữa và các điểm ngoài râu ở đâu?”** Với hai kênh 20 yêu cầu giả định, cả A và B có **median 6 phút** và đều có **17/20 yêu cầu phản hồi dưới 10 phút**. Nhưng A có một thời gian phản hồi **40 phút** ở đuôi phải, làm mean A đạt **7,45 phút** so với **6,15 phút** ở B. Theo quy tắc **1,5×IQR**, A có `Q_1=3`, `Q_3=8`, `IQR=5`, hàng rào trên **15,5**; râu trên chỉ tới **12**, còn **40** được vẽ riêng như một flier. Kênh B có `Q_1=4`, `Q_3=8`, `IQR=4` và **không có flier** theo quy tắc đó. **Điểm ngoài râu không tự là dữ liệu sai, không phải ngưỡng SLA và không tự chứng minh quan hệ nhân quả.** Trong **DATA_ANALYTICS**, hãy dùng histogram và boxplot cùng với kiểm tra chất lượng dữ liệu, mẫu số, phân vị, SLA và bước drill-down để chuyển hình ảnh phân phối thành **khuyến nghị có căn cứ**, không biến một chấm ngoại lệ thành kết luận vội vàng.


