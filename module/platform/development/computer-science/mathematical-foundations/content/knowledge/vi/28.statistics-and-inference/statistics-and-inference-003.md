# Trung bình, trung vị, phân vị và các thước đo phân tán

Khi mô tả một tập dữ liệu, một con số đơn lẻ hiếm khi đủ. Ta cần biết dữ liệu tập trung quanh đâu và các quan sát cách xa nhau đến mức nào. **Trung bình** phản ánh tổng mức độ theo giá trị, **trung vị** cho biết vị trí giữa của dữ liệu đã sắp xếp, **phân vị** mô tả các mốc chia dữ liệu theo tỷ lệ, còn **thước đo phân tán** cho biết độ biến thiên như khoảng biến thiên, khoảng tứ phân vị, phương sai và độ lệch chuẩn.

Các thước đo này là nền tảng của thống kê mô tả và suy luận thống kê. Chúng được dùng để tóm tắt thời gian phản hồi của hệ thống, mức sử dụng tài nguyên, điểm kiểm thử, lưu lượng mạng và chất lượng dữ liệu. Bài học thuộc chương **Thống kê và suy luận** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, nơi các ký hiệu và cấu trúc toán học hỗ trợ mô hình hóa, lập luận và phân tích dữ liệu. Ta sẽ định nghĩa từng thước đo, so sánh độ nhạy với ngoại lệ, rồi thực hiện một ví dụ đầy đủ.

## 1. Dữ liệu và mục tiêu của thống kê mô tả

Giả sử ta quan sát `n` giá trị số:

\[
x_1,x_2,\ldots,x_n.
\]

Đây có thể là toàn bộ tổng thể đang quan tâm hoặc một mẫu lấy từ tổng thể. Trước khi tính toán, cần phân biệt:

- **Tổng thể** (*population*): toàn bộ đối tượng hoặc quan sát thuộc phạm vi nghiên cứu.
- **Mẫu** (*sample*): một phần dữ liệu được thu thập để mô tả hoặc suy luận về tổng thể.
- **Quan sát**: một giá trị đo được, chẳng hạn thời gian phản hồi của một yêu cầu.
- **Ngoại lệ** (*outlier*): quan sát khác biệt đáng kể so với phần lớn dữ liệu theo một tiêu chí xác định.

Thống kê mô tả thường trả lời hai câu hỏi:

1. **Xu hướng trung tâm:** một giá trị đại diện cho vị trí hoặc mức điển hình của dữ liệu là gì?
2. **Độ phân tán:** các quan sát trải rộng quanh vị trí đó đến mức nào?

Hai tập dữ liệu có thể có cùng trung bình nhưng mức phân tán rất khác nhau. Ngược lại, hai tập có cùng trung vị vẫn có thể khác nhau về phạm vi, độ lệch và số lượng ngoại lệ. Vì vậy, nên xem thước đo trung tâm cùng với ít nhất một thước đo phân tán.

## 2. Trung bình cộng

Với `n` quan sát `x₁,...,xₙ`, **trung bình cộng mẫu** là:

\[
\boxed{\bar{x}=\frac1n\sum_{i=1}^{n}x_i.}
\]

Nếu các giá trị là toàn bộ tổng thể, **trung bình tổng thể** thường ký hiệu `μ`:

\[
\boxed{\mu=\frac1N\sum_{i=1}^{N}x_i.}
\]

Trong đó `N` là số quan sát của tổng thể. Công thức giống nhau; ký hiệu nhấn mạnh ta đang mô tả mẫu hay tổng thể.

Trung bình cộng có thể hiểu là tổng giá trị được chia đều cho số quan sát. Nó sử dụng mọi giá trị nên phản ánh thông tin của toàn bộ dữ liệu.

### Ví dụ

Thời gian xử lý của năm yêu cầu là `10, 12, 13, 15, 20` mili giây. Trung bình:

\[
\bar{x}=\frac{10+12+13+15+20}{5}=14\text{ ms}.
\]

### Tính chất cân bằng

Tổng độ lệch của các quan sát quanh trung bình bằng 0:

\[
\boxed{\sum_{i=1}^{n}(x_i-\bar{x})=0.}
\]

Thật vậy:

\[
\sum_{i=1}^{n}(x_i-\bar{x})
=\sum_{i=1}^{n}x_i-n\bar{x}=0.
\]

Trung bình là điểm làm tổng bình phương sai lệch `Σ(xᵢ-c)²` nhỏ nhất khi `c` thay đổi trên trục số. Tính chất này giải thích vai trò của trung bình trong phương sai và phương pháp bình phương tối thiểu.

## 3. Trung bình có trọng số

Khi mỗi quan sát đại diện cho số lượng hoặc mức quan trọng khác nhau, ta dùng **trung bình có trọng số**. Với giá trị `xᵢ` và trọng số không âm `wᵢ`, trong đó tổng trọng số dương:

\[
\boxed{\bar{x}_w=\frac{\sum_{i=1}^{n}w_ix_i}
{\sum_{i=1}^{n}w_i}.}
\]

Nếu `wᵢ` là tần số, công thức tính trung bình từ bảng tần số. Nếu trọng số là tỷ lệ và tổng bằng 1, trung bình có trọng số là `Σwᵢxᵢ`.

**Ví dụ:** một bài kiểm tra có điểm thành phần 8 với trọng số 40% và điểm thành phần 6 với trọng số 60%:

\[
\bar{x}_w=0.4(8)+0.6(6)=6.8.
\]

Không nên dùng trung bình cộng đơn giản `(8+6)/2=7` vì hai thành phần không có trọng số ngang nhau.

## 4. Trung vị

**Trung vị** (*median*) là giá trị ở giữa sau khi sắp xếp dữ liệu theo thứ tự tăng dần. Ký hiệu thường dùng là `m` hoặc `\tilde{x}`.

Viết dữ liệu đã sắp xếp:

\[
x_{(1)}\le x_{(2)}\le\cdots\le x_{(n)},
\]

trong đó `x_(i)` là thống kê thứ tự thứ `i`.

- Nếu `n` lẻ, trung vị là giá trị ở vị trí `(n+1)/2`:

\[
\boxed{\tilde{x}=x_{((n+1)/2)}.}
\]

- Nếu `n` chẵn, trung vị là trung bình của hai giá trị giữa:

\[
\boxed{\tilde{x}=\frac{x_{(n/2)}+x_{(n/2+1)}}2.}
\]

### Ví dụ số quan sát lẻ

Dữ liệu đã sắp xếp `3, 5, 7, 9, 12` có trung vị bằng 7.

### Ví dụ số quan sát chẵn

Dữ liệu `2, 4, 8, 10` có hai giá trị giữa là 4 và 8, nên:

\[
\tilde{x}=\frac{4+8}{2}=6.
\]

Giá trị trung vị 6 không cần phải là một quan sát có trong dữ liệu.

Trung vị ít nhạy với một số giá trị cực lớn hoặc cực nhỏ hơn trung bình. Vì vậy, nó thường phù hợp khi dữ liệu lệch hoặc có ngoại lệ.

## 5. Phân vị và percentile

**Phân vị** (*quantile*) là các giá trị chia phân phối thành những phần theo tỷ lệ xác định. Phân vị mức `p`, với `0<p<1`, có thể định nghĩa qua hàm phân phối tích lũy `F`:

\[
\boxed{Q(p)=\inf\{x:F(x)\ge p\}.}
\]

Ý nghĩa: `Q(p)` là một ngưỡng sao cho ít nhất tỷ lệ `p` của phân phối nằm không vượt quá ngưỡng đó, theo định nghĩa phân vị tổng quát.

Một số mốc thường dùng:

| Tên | Mức phân vị | Ý nghĩa gần đúng |
|---|---:|---|
| Tứ phân vị thứ nhất `Q₁` | 0.25 | Mốc 25% |
| Trung vị `Q₂` | 0.50 | Mốc 50% |
| Tứ phân vị thứ ba `Q₃` | 0.75 | Mốc 75% |
| Bách phân vị thứ 90 | 0.90 | Mốc 90% |
| Bách phân vị thứ 99 | 0.99 | Mốc 99% |

Percentile là cách biểu diễn phân vị theo phần trăm. Chẳng hạn, percentile thứ 90 (P90) là một ngưỡng mà khoảng 90% quan sát không vượt quá nó, tùy quy ước nội suy được sử dụng.

### Phân vị trong dữ liệu mẫu

Với dữ liệu hữu hạn, có nhiều quy ước nội suy phân vị. Các phần mềm thống kê có thể dùng những phương pháp khác nhau, đặc biệt khi cỡ mẫu nhỏ. Vì vậy, khi báo cáo `Q₁`, `Q₃` hoặc P90, cần ghi rõ quy ước nếu kết quả cần so sánh chính xác.

Trong các ví dụ tính tay của bài này, ta dùng **quy tắc trung vị của hai nửa dữ liệu**:

1. Sắp xếp dữ liệu tăng dần.
2. Tìm trung vị của toàn bộ dữ liệu.
3. Nếu số quan sát lẻ, bỏ trung vị khỏi hai nửa; nếu chẵn, chia thành hai nửa bằng nhau.
4. `Q₁` là trung vị nửa dưới; `Q₃` là trung vị nửa trên.

Đây là một quy ước hợp lệ, nhưng không phải quy ước duy nhất.

## 6. Tứ phân vị và khoảng tứ phân vị

Ba tứ phân vị chia dữ liệu thành bốn phần:

- `Q₁`: khoảng 25% quan sát nằm ở hoặc dưới mốc này.
- `Q₂`: trung vị, khoảng 50% quan sát nằm ở hoặc dưới mốc này.
- `Q₃`: khoảng 75% quan sát nằm ở hoặc dưới mốc này.

**Khoảng tứ phân vị** (*interquartile range*, IQR) là:

\[
\boxed{IQR=Q_3-Q_1.}
\]

IQR mô tả độ rộng của 50% dữ liệu trung tâm. Nó ít bị ảnh hưởng bởi các giá trị cực đoan ở hai đầu hơn khoảng biến thiên và phương sai.

Ví dụ, nếu `Q₁=12` và `Q₃=20`, thì `IQR=8`. Khoảng từ 12 đến 20 chứa phần giữa của dữ liệu theo các quy ước phân vị đã chọn.

## 7. Khoảng biến thiên

**Khoảng biến thiên** (*range*) là hiệu giữa giá trị lớn nhất và nhỏ nhất:

\[
\boxed{R=x_{\max}-x_{\min}.}
\]

Đây là thước đo phân tán đơn giản nhất. Nó cho biết toàn bộ dữ liệu trải rộng bao nhiêu đơn vị, nhưng chỉ sử dụng hai quan sát ở hai đầu.

Ví dụ, dữ liệu `4, 5, 6, 8, 20` có:

\[
R=20-4=16.
\]

Nếu giá trị 20 bị thay bằng 200, khoảng biến thiên tăng mạnh dù bốn quan sát còn lại không đổi. Vì vậy, range nhạy với ngoại lệ và thường nên được báo cáo cùng IQR hoặc độ lệch chuẩn.

## 8. Độ lệch tuyệt đối trung bình và MAD

Tên gọi “độ lệch tuyệt đối trung bình” có thể chỉ hai đại lượng khác nhau; cần nói rõ đại lượng đang dùng.

### Mean absolute deviation quanh trung bình

Độ lệch tuyệt đối trung bình quanh trung bình là:

\[
\boxed{MAD_{mean}=\frac1n\sum_{i=1}^{n}|x_i-\bar{x}|.}
\]

Đại lượng này lấy trung bình các khoảng cách tuyệt đối từ quan sát đến trung bình.

### Median absolute deviation quanh trung vị

Một thước đo bền vững thường cũng được viết tắt là MAD là **độ lệch tuyệt đối trung vị** (*median absolute deviation*):

\[
\boxed{MAD_{median}
=\operatorname{median}_i\left(|x_i-\tilde{x}|\right).}
\]

Quy trình tính:

1. Tìm trung vị `\tilde{x}`.
2. Tính độ lệch tuyệt đối `|xᵢ-\tilde{x}|` của từng quan sát.
3. Lấy trung vị của các độ lệch tuyệt đối đó.

MAD trung vị ít nhạy với ngoại lệ hơn độ lệch chuẩn. Một số phần mềm gọi đại lượng này là MAD mà không thêm chữ “median”; khi đọc tài liệu hoặc API, cần kiểm tra định nghĩa.

Với dữ liệu gần phân phối chuẩn, người ta đôi khi dùng MAD đã hiệu chỉnh:

\[
\boxed{MAD_{scaled}\approx1.4826\,MAD_{median}.}
\]

Hệ số `1.4826` giúp thước đo có cùng mức quy mô với độ lệch chuẩn của phân phối chuẩn trong điều kiện mô hình chuẩn. Không nên mặc định hệ số này phù hợp cho mọi phân phối.

## 9. Phương sai của tổng thể

Phương sai đo mức độ phân tán bằng trung bình bình phương độ lệch quanh trung bình. Với tổng thể gồm `N` giá trị và trung bình `μ`:

\[
\boxed{\sigma^2=\frac1N\sum_{i=1}^{N}(x_i-\mu)^2.}
\]

Với biến ngẫu nhiên `X`, phương sai tổng thể được viết:

\[
\boxed{\operatorname{Var}(X)=E[(X-E[X])^2].}
\]

Phương sai luôn không âm vì là kỳ vọng của bình phương. Phương sai bằng 0 khi biến bằng hằng số với xác suất 1.

Một công thức tương đương hữu ích khi tính toán:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2.}
\]

Với tổng thể hữu hạn:

\[
\sigma^2=\frac1N\sum_{i=1}^{N}x_i^2-\mu^2.
\]

Phương sai có đơn vị bình phương. Nếu dữ liệu đo bằng mili giây, phương sai có đơn vị mili giây bình phương, nên khó diễn giải trực tiếp hơn độ lệch chuẩn.

## 10. Phương sai mẫu và hiệu chỉnh n−1

Khi chỉ có một mẫu `x₁,...,xₙ` và muốn ước lượng phương sai tổng thể, ta thường dùng **phương sai mẫu**:

\[
\boxed{s^2=\frac1{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2,\quad n\ge2.}
\]

Mẫu số `n-1` là hiệu chỉnh Bessel. Khi các quan sát là mẫu ngẫu nhiên độc lập cùng phân phối từ tổng thể có phương sai hữu hạn, `s²` là ước lượng không chệch của phương sai tổng thể.

Nếu dữ liệu là toàn bộ tổng thể đang mô tả, dùng mẫu số `N` thay vì `N-1`. Hai công thức trả lời hai câu hỏi khác nhau:

| Mục tiêu | Mẫu số | Ký hiệu thường dùng |
|---|---:|---|
| Mô tả phương sai của toàn bộ tổng thể | `N` | `σ²` |
| Ước lượng phương sai tổng thể từ mẫu | `n-1` | `s²` |

Không phải mọi bộ dữ liệu đều cần dùng `n-1`. Cần xác định dữ liệu là toàn bộ tổng thể hay mẫu dùng để suy luận.

## 11. Độ lệch chuẩn

**Độ lệch chuẩn** là căn bậc hai không âm của phương sai:

\[
\boxed{\sigma=\sqrt{\sigma^2},\qquad s=\sqrt{s^2}.}
\]

Độ lệch chuẩn có cùng đơn vị với dữ liệu ban đầu. Nếu độ lệch chuẩn thời gian phản hồi là 5 mili giây, có thể diễn giải mức phân tán quanh trung bình ở quy mô khoảng vài mili giây, nhưng không nên hiểu rằng mọi quan sát đều nằm trong khoảng `\bar{x}±5`.

Độ lệch chuẩn nhạy với ngoại lệ vì sai lệch được bình phương. Một quan sát cách trung bình 20 đơn vị đóng góp bình phương 400, lớn hơn nhiều so với quan sát cách trung bình 2 đơn vị có bình phương sai lệch 4.

## 12. Ví dụ đầy đủ: dữ liệu có một giá trị lớn

Xét thời gian phản hồi (ms) của tám yêu cầu đã sắp xếp:

\[
2,\ 3,\ 3,\ 5,\ 7,\ 10,\ 10,\ 40.
\]

### Trung bình

\[
\bar{x}=\frac{2+3+3+5+7+10+10+40}{8}
=\frac{80}{8}=10\text{ ms}.
\]

### Trung vị

Có tám quan sát, hai giá trị giữa là 5 và 7:

\[
\tilde{x}=\frac{5+7}{2}=6\text{ ms}.
\]

Trung bình bằng 10 lớn hơn trung vị 6 do giá trị 40 kéo trung bình về phía phải.

### Tứ phân vị và IQR

Theo quy tắc trung vị của hai nửa:

- Nửa dưới: `2,3,3,5`, nên `Q₁=(3+3)/2=3`.
- Nửa trên: `7,10,10,40`, nên `Q₃=(10+10)/2=10`.

Do đó:

\[
IQR=10-3=7\text{ ms}.
\]

### Khoảng biến thiên

\[
R=40-2=38\text{ ms}.
\]

### MAD trung vị

Các độ lệch tuyệt đối quanh trung vị 6 là:

\[
4,3,3,1,1,4,4,34.
\]

Sắp xếp:

\[
1,1,3,3,4,4,4,34.
\]

Trung vị của các độ lệch là:

\[
MAD_{median}=\frac{3+4}{2}=3.5\text{ ms}.
\]

### Phương sai tổng thể và độ lệch chuẩn

Trung bình là 10. Tổng bình phương sai lệch:

\[
\begin{aligned}
\sum_{i=1}^{8}(x_i-10)^2
={}&(-8)^2+(-7)^2+(-7)^2+(-5)^2\\
&+(-3)^2+0^2+0^2+30^2\\
={}&1096.
\end{aligned}
\]

Nếu tám giá trị là toàn bộ tổng thể đang xét:

\[
\sigma^2=\frac{1096}{8}=137,
\qquad \sigma=\sqrt{137}\approx11.70\text{ ms}.
\]

Nếu tám giá trị là một mẫu dùng để ước lượng phương sai tổng thể:

\[
s^2=\frac{1096}{7}\approx156.57,
\qquad s\approx12.51\text{ ms}.
\]

Ví dụ cho thấy cần ghi rõ mẫu số nào được sử dụng. Trung bình và độ lệch chuẩn chịu ảnh hưởng đáng kể của giá trị 40; trung vị, IQR và MAD trung vị ít bị kéo hơn.

## 13. Quy tắc 1.5 IQR để gắn cờ ngoại lệ

Một quy tắc mô tả phổ biến dùng IQR để xác định các điểm cần xem xét:

\[
\text{Ngưỡng dưới}=Q_1-1.5IQR,
\]

\[
\text{Ngưỡng trên}=Q_3+1.5IQR.
\]

Quan sát nằm ngoài hai ngưỡng được **gắn cờ** là điểm ngoại lệ tiềm năng theo quy tắc này.

Với dữ liệu ở phần trước, `Q₁=3`, `Q₃=10`, `IQR=7`:

\[
\text{Ngưỡng dưới}=3-10.5=-7.5,
\]

\[
\text{Ngưỡng trên}=10+10.5=20.5.
\]

Giá trị 40 vượt ngưỡng trên nên được gắn cờ. Điều này không tự động chứng minh dữ liệu sai hoặc phải bị xóa. Nó chỉ báo hiệu cần kiểm tra nguồn dữ liệu, quy trình đo hoặc khả năng có một nhóm hành vi khác.

Quy tắc 1.5 IQR là quy tắc thăm dò, không phải định luật xác suất và không phải phép kiểm định có mức ý nghĩa cố định cho mọi phân phối.

## 14. So sánh độ bền vững của các thước đo

Một thước đo **bền vững** (*robust*) nếu ít thay đổi khi một số ít quan sát bị thay bằng giá trị cực đoan.

| Thước đo | Sử dụng dữ liệu | Độ nhạy với ngoại lệ | Điểm mạnh |
|---|---|---|---|
| Trung bình | Tất cả giá trị | Cao | Dùng toàn bộ thông tin, thuận tiện cho đại số |
| Trung vị | Thứ tự dữ liệu | Thấp | Đại diện tốt cho dữ liệu lệch |
| Range | Min và max | Rất cao | Đơn giản, mô tả toàn độ rộng |
| IQR | `Q₁`, `Q₃` | Thấp hơn range | Mô tả độ rộng 50% trung tâm |
| Phương sai/độ lệch chuẩn | Sai lệch quanh trung bình | Cao | Phù hợp mô hình bình phương và nhiều phương pháp suy luận |
| MAD trung vị | Sai lệch tuyệt đối quanh trung vị | Thấp | Thước đo phân tán bền vững |

Không có thước đo tốt nhất cho mọi tình huống. Trung bình và độ lệch chuẩn hữu ích khi phân phối không quá lệch và mục tiêu phù hợp với mô hình bình phương. Trung vị và IQR thường dễ diễn giải hơn khi dữ liệu lệch hoặc có ngoại lệ. Cần hiểu cơ chế sinh dữ liệu trước khi chọn cách tóm tắt.

## 15. Hình dạng phân phối và lựa chọn thước đo

### Phân phối đối xứng

Với phân phối đơn đỉnh, đối xứng và không có đuôi quá nặng, trung bình và trung vị thường gần nhau. Trung bình và độ lệch chuẩn là cặp tóm tắt thường dùng.

### Phân phối lệch phải

Phân phối lệch phải có đuôi dài về phía các giá trị lớn. Một số giá trị lớn có thể kéo trung bình lên trên trung vị. Thời gian phản hồi dịch vụ thường có dạng này: phần lớn yêu cầu nhanh, một số ít yêu cầu rất chậm.

### Phân phối lệch trái

Phân phối lệch trái có đuôi dài về phía các giá trị nhỏ. Các giá trị nhỏ cực đoan có thể kéo trung bình xuống dưới trung vị.

Trong dữ liệu lệch, nên xem trung vị và các phân vị như P90, P95, P99 thay vì chỉ nhìn trung bình. Chẳng hạn, thời gian phản hồi trung bình thấp không đảm bảo 99% yêu cầu cũng nhanh.

## 16. Phân vị trong đo hiệu năng hệ thống

Khi đo độ trễ (*latency*), các phân vị cao thường quan trọng:

- **P50:** trung vị; một nửa quan sát không vượt ngưỡng này.
- **P90:** khoảng 90% quan sát không vượt ngưỡng này.
- **P95:** khoảng 95% quan sát không vượt ngưỡng này.
- **P99:** khoảng 99% quan sát không vượt ngưỡng này.

Ví dụ, một API có P50 bằng 40 ms và P99 bằng 900 ms. Điều đó cho thấy phần lớn yêu cầu nhanh nhưng một nhóm nhỏ có độ trễ rất lớn. Chỉ báo cáo trung bình có thể che khuất trải nghiệm của nhóm yêu cầu chậm.

Khi so sánh P99 giữa hai phiên bản hệ thống, cần dùng cùng cách thu thập dữ liệu, cùng cửa sổ thời gian, cùng quy tắc tính phân vị và đủ số lượng quan sát. Phân vị cao được ước lượng từ rất ít mẫu có thể dao động mạnh.

## 17. Trung bình từ bảng tần số hoặc dữ liệu nhóm

Nếu một giá trị `xᵢ` xuất hiện `fᵢ` lần, tổng số quan sát là:

\[
n=\sum_i f_i.
\]

Trung bình:

\[
\boxed{\bar{x}=\frac{\sum_i f_ix_i}{\sum_i f_i}.}
\]

Với dữ liệu được gom thành khoảng lớp, thường dùng trung điểm lớp `mᵢ` làm đại diện:

\[
\bar{x}\approx\frac{\sum_i f_im_i}{\sum_i f_i}.
\]

Kết quả chỉ là xấp xỉ vì ta không biết vị trí chính xác của từng quan sát bên trong khoảng. Khoảng lớp càng rộng hoặc phân bố bên trong lớp càng không đều, sai số xấp xỉ có thể càng đáng kể.

## 18. Hệ số biến thiên

Khi cần so sánh độ phân tán tương đối giữa các đại lượng có thang đo khác nhau, có thể dùng **hệ số biến thiên** (*coefficient of variation*, CV):

\[
\boxed{CV=\frac{\sigma}{|\mu|}}
\]

cho tổng thể, hoặc `s/|\bar{x}|` cho mẫu. Có thể nhân 100% để biểu diễn theo phần trăm.

CV không có đơn vị. Ví dụ, nếu trung bình thời gian xử lý là 100 ms và độ lệch chuẩn 10 ms, CV bằng 10%. Nếu trung bình là 20 ms và độ lệch chuẩn 8 ms, CV bằng 40%; hệ thống thứ hai có độ phân tán tương đối lớn hơn.

CV chỉ có ý nghĩa diễn giải phù hợp khi trung bình khác 0 và thang đo có gốc 0 có ý nghĩa (thang đo tỷ lệ). Với trung bình gần 0, CV có thể rất lớn hoặc không ổn định; với dữ liệu có thể âm hoặc gốc đo tùy ý, CV thường không phù hợp.

## 19. Liên hệ giữa phương sai và độ lệch tuyệt đối

Phương sai dùng bình phương sai lệch:

\[
\operatorname{Var}(X)=E[(X-E[X])^2].
\]

Độ lệch tuyệt đối dùng trị tuyệt đối:

\[
E[|X-E[X]|].
\]

Bình phương làm các sai lệch lớn đóng góp mạnh hơn. Trị tuyệt đối tăng tuyến tính theo khoảng cách và ít khuếch đại ngoại lệ hơn.

Trung bình là tâm làm nhỏ nhất tổng bình phương sai lệch; trung vị là một điểm làm nhỏ nhất tổng độ lệch tuyệt đối:

\[
\bar{x}\in\arg\min_c\sum_{i=1}^{n}(x_i-c)^2,
\]

\[
\tilde{x}\in\arg\min_c\sum_{i=1}^{n}|x_i-c|.
\]

Nếu có nhiều trung vị trong một số cấu hình dữ liệu, tập nghiệm của bài toán tối thiểu hóa trị tuyệt đối có thể là cả một đoạn giữa hai quan sát trung tâm.

## 20. Mã Python tính các thước đo cơ bản

Thư viện `statistics` của Python cung cấp các hàm cho trung bình, trung vị, phương sai và độ lệch chuẩn. Ví dụ sau dùng dữ liệu ở phần 12:

```python
import statistics as stats

data = [2, 3, 3, 5, 7, 10, 10, 40]
ordered = sorted(data)

mean_value = stats.mean(data)
median_value = stats.median(data)
range_value = max(data) - min(data)

# Quy tắc trung vị của hai nửa, n chẵn trong ví dụ này.
lower_half = ordered[:len(ordered) // 2]
upper_half = ordered[len(ordered) // 2:]
q1 = stats.median(lower_half)
q3 = stats.median(upper_half)
iqr = q3 - q1

absolute_deviations = [abs(x - median_value) for x in data]
median_abs_deviation = stats.median(absolute_deviations)

population_variance = stats.pvariance(data)
sample_variance = stats.variance(data)

print(mean_value)             # 10
print(median_value)           # 6
print(q1, q3, iqr)            # 3, 10, 7
print(range_value)            # 38
print(median_abs_deviation)   # 3.5
print(population_variance)    # 137
print(sample_variance)        # approximately 156.5714
```

`statistics.pvariance` chia cho `n` để mô tả phương sai của dữ liệu như toàn bộ tổng thể; `statistics.variance` chia cho `n-1` để tính phương sai mẫu. Đoạn mã tính tứ phân vị theo quy tắc trung vị của hai nửa, trong khi các hàm `quantiles` hoặc phần mềm khác có thể dùng quy ước nội suy khác.

## 21. Biểu đồ hộp và cách đọc

Biểu đồ hộp (*box plot*) tóm tắt phân phối bằng năm mốc:

1. Giá trị nhỏ nhất không bị gắn cờ.
2. `Q₁`.
3. Trung vị `Q₂`.
4. `Q₃`.
5. Giá trị lớn nhất không bị gắn cờ.

Hộp kéo dài từ `Q₁` đến `Q₃`; đường bên trong hộp là trung vị. Chiều dài hộp bằng IQR. Râu thường kéo đến các giá trị cực trị còn nằm trong ngưỡng `1.5 IQR`; các điểm vượt ngưỡng được vẽ riêng như điểm tiềm năng ngoại lệ.

Biểu đồ hộp giúp so sánh trung vị, độ rộng 50% trung tâm, độ lệch và các điểm cực đoan giữa nhiều nhóm. Nó không hiển thị mọi chi tiết của phân phối, chẳng hạn nhiều đỉnh hoặc khoảng trống bên trong dữ liệu.

## 22. Những lỗi thường gặp

**Tính trung bình trước khi sắp xếp không sai, nhưng tính trung vị mà không sắp xếp là sai.** Trung vị phụ thuộc vị trí giữa trong thứ tự tăng dần.

**Nhầm trung bình với trung vị.** Trung bình dùng tổng giá trị; trung vị dùng thứ tự. Ngoại lệ thường tác động mạnh hơn đến trung bình.

**Không ghi quy ước phân vị.** Với mẫu hữu hạn, các phương pháp nội suy khác nhau có thể cho `Q₁`, `Q₃` hoặc P90 khác nhau.

**Nhầm IQR với range.** IQR là `Q₃-Q₁` và mô tả 50% dữ liệu giữa; range là `max-min` và mô tả toàn bộ độ rộng.

**Nhầm hai loại MAD.** Mean absolute deviation lấy trung bình độ lệch tuyệt đối; median absolute deviation lấy trung vị độ lệch tuyệt đối quanh trung vị.

**Dùng mẫu số `n` khi đang ước lượng phương sai tổng thể từ mẫu.** Trong cách ước lượng không chệch thông dụng, dùng `n-1`; nếu mô tả toàn bộ tổng thể, dùng `N`.

**So sánh phương sai trực tiếp với dữ liệu gốc.** Phương sai có đơn vị bình phương; độ lệch chuẩn có cùng đơn vị với quan sát.

**Xóa mọi điểm bị quy tắc 1.5 IQR gắn cờ.** Điểm đó chỉ cần được kiểm tra; có thể là lỗi đo, nhưng cũng có thể là một quan sát hợp lệ thuộc đuôi phân phối.

**Dùng CV khi trung bình bằng hoặc gần 0.** Tỷ số trở nên không xác định hoặc rất không ổn định.

**Chỉ báo cáo trung bình cho dữ liệu lệch.** Với độ trễ hoặc thời gian chờ có đuôi dài, nên xem thêm trung vị và các phân vị cao.

## 23. Quy trình chọn và báo cáo thước đo

1. **Xác định loại dữ liệu và đơn vị:** dữ liệu định lượng, số quan sát, có trọng số hay không.
2. **Kiểm tra chất lượng:** giá trị thiếu, trùng lặp, lỗi nhập và ngoại lệ cần được xem xét theo ngữ cảnh.
3. **Quan sát hình dạng phân phối:** sắp xếp, vẽ histogram hoặc biểu đồ hộp nếu phù hợp.
4. **Chọn thước đo trung tâm:** trung bình khi cần dùng mọi giá trị và dữ liệu phù hợp; trung vị khi dữ liệu lệch hoặc có ngoại lệ.
5. **Chọn thước đo phân tán:** độ lệch chuẩn/phương sai cho phân tích dựa trên bình phương; IQR/MAD cho tóm tắt bền vững; range khi cần toàn độ rộng.
6. **Ghi rõ quy ước:** mẫu hay tổng thể, mẫu số `n` hay `n-1`, phương pháp tính phân vị, cách xử lý giá trị thiếu.
7. **Báo cáo theo cặp:** ví dụ trung bình ± độ lệch chuẩn hoặc trung vị [Q₁,Q₃].
8. **Diễn giải theo mục tiêu:** với hiệu năng hệ thống, bổ sung P90/P95/P99 nếu độ trễ đuôi quan trọng.
9. **Không xóa ngoại lệ máy móc:** xác minh nguồn và ý nghĩa của quan sát trước khi loại bỏ hoặc biến đổi.

## 24. Tự kiểm tra

1. Tính trung bình của dữ liệu `2,4,6,8`.
2. Tính trung vị của dữ liệu `3,5,7,9,12`.
3. Tính trung vị của dữ liệu `2,4,8,10`.
4. Với dữ liệu đã sắp xếp `1,2,3,4,5,6,7,8`, tính `Q₁`, `Q₂`, `Q₃` theo quy tắc trung vị hai nửa.
5. Tính IQR nếu `Q₁=12` và `Q₃=20`.
6. Tính range của `4,5,6,8,20`.
7. Cho dữ liệu `1,2,3`; tính MAD trung vị quanh trung vị.
8. Phân biệt phương sai tổng thể và phương sai mẫu qua mẫu số.
9. Nếu tổng bình phương sai lệch của tám quan sát quanh trung bình là 1096, phương sai tổng thể và phương sai mẫu là bao nhiêu?
10. Vì sao độ lệch chuẩn có cùng đơn vị với dữ liệu còn phương sai có đơn vị bình phương?
11. Nếu `Q₁=3`, `Q₃=10`, hãy tính hai ngưỡng `1.5 IQR`.
12. Khi dữ liệu thời gian phản hồi lệch phải, vì sao P99 có thể hữu ích hơn chỉ báo cáo trung bình?

**Gợi ý trả lời:**

1. `(2+4+6+8)/4=5`.
2. `7`.
3. `(4+8)/2=6`.
4. Hai nửa là `1,2,3,4` và `5,6,7,8`; `Q₁=2.5`, `Q₂=4.5`, `Q₃=6.5`.
5. `20-12=8`.
6. `20-4=16`.
7. Trung vị là 2; độ lệch tuyệt đối là `1,0,1`; MAD trung vị bằng 1.
8. Tổng thể chia cho `N`; phương sai mẫu thông dụng chia cho `n-1`.
9. Tổng thể: `1096/8=137`; mẫu: `1096/7≈156.57`.
10. Vì phương sai bình phương độ lệch nên bình phương đơn vị; căn bậc hai đưa về đơn vị gốc.
11. `IQR=7`; ngưỡng dưới `3-10.5=-7.5`, ngưỡng trên `10+10.5=20.5`.
12. P99 cho biết ngưỡng mà khoảng 99% yêu cầu không vượt qua, giúp nhìn thấy nhóm yêu cầu rất chậm mà trung bình có thể che khuất.

## Kết luận

Trung bình là tổng các giá trị chia cho số quan sát; trung vị là vị trí giữa sau khi sắp xếp; phân vị mô tả các ngưỡng theo tỷ lệ của phân phối. Khoảng biến thiên đo toàn độ rộng, IQR đo độ rộng 50% dữ liệu giữa, MAD trung vị đo độ lệch tuyệt đối quanh trung vị, còn phương sai và độ lệch chuẩn đo bình phương sai lệch quanh trung bình. Trung bình và độ lệch chuẩn sử dụng mọi giá trị nhưng nhạy với ngoại lệ; trung vị, IQR và MAD thường bền vững hơn với dữ liệu lệch. Khi báo cáo, cần ghi rõ dữ liệu là mẫu hay tổng thể, mẫu số phương sai, quy ước phân vị và bối cảnh đo. Với hiệu năng hệ thống, các phân vị cao như P95 và P99 thường bổ sung thông tin quan trọng về trải nghiệm ở phần đuôi phân phối.
