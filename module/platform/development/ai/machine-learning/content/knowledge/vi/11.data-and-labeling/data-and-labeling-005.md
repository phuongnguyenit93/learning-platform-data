# Đo mức đồng thuận giữa người gán nhãn và kiểm tra nhãn sai

## Mục tiêu học tập

Trong học máy có giám sát, mô hình học từ những ví dụ có **nhãn**. Nhưng nhãn không nhất thiết là sự thật khách quan: nhiều nhãn do con người đọc văn bản, xem ảnh, nghe âm thanh hoặc đánh giá sự kiện rồi đưa ra quyết định. Hai người có thể hiểu cùng một trường hợp theo hai cách khác nhau; cả hai thậm chí có thể **đồng ý với nhau nhưng cùng gán sai**. Vì vậy, cần đo **độ đồng thuận** và tiến hành **kiểm tra nhãn sai** như hai công việc bổ trợ nhưng không đồng nhất.

Sau bài này, bạn có thể:

1. Thiết kế quy trình gán nhãn độc lập và ghi nhận dữ liệu cần thiết để đo độ tin cậy của nhãn.
2. Tính **tỷ lệ đồng thuận quan sát** (percent agreement), **Cohen's kappa** cho hai người gán nhãn và đọc đúng ma trận bất đồng.
3. Hiểu khi nào nên dùng **weighted kappa**, **Fleiss' kappa**, **Krippendorff's alpha** hoặc các chỉ số theo từng lớp, từng loại dữ liệu.
4. Phân biệt **đồng thuận (agreement)** với **độ đúng của nhãn (validity/accuracy)**, nhận diện các kiểu nhãn lỗi và tình huống mơ hồ thật sự.
5. Xây dựng quy trình phát hiện, lấy mẫu kiểm tra, phân xử và sửa nhãn có **truy vết**, đồng thời tránh làm rò rỉ dữ liệu khi huấn luyện và đánh giá mô hình.
6. Đưa ra báo cáo chất lượng nhãn có số liệu theo lớp, theo nhóm và **ước lượng sai số có trọng số** khi chủ động lấy nhiều trường hợp nghi ngờ.

Bài thuộc chương **Dữ liệu và gán nhãn** của module **AI_MACHINE_LEARNING**. Chất lượng nhãn ảnh hưởng trực tiếp tới việc xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích lỗi và đo khả năng khái quát hóa. Đo đồng thuận giúp phát hiện nơi định nghĩa bài toán hoặc hướng dẫn gán nhãn chưa ổn định, trước khi lỗi nhãn trở thành lỗi đánh giá mô hình.

## 1. Bắt đầu từ một định nghĩa nhãn rõ ràng

Giả sử một hệ thống hỗ trợ khách hàng cần phân loại phản hồi thành hai nhãn:

- **1 — Cần xử lý khẩn:** có dấu hiệu sự cố đang ảnh hưởng nghiêm trọng tới khả năng sử dụng và cần được chuyển ngay theo tiêu chí vận hành.
- **0 — Không khẩn:** phản hồi không đáp ứng tiêu chí của lớp 1 tại thời điểm đánh giá.

Đây là **tình huống giả định** cho bài học, không phải định nghĩa áp dụng mặc định cho mọi tổ chức. Trước khi giao dữ liệu cho người gán nhãn, nhóm dự án cần thống nhất thế nào là “nghiêm trọng”, thời điểm nào là “ngay”, thông tin nào được phép xem, và cách xử lý trường hợp thiếu dữ kiện.

Ví dụ:

| Phản hồi giả định | Câu hỏi khi gán nhãn | Hướng xử lý |
| --- | --- | --- |
| “Toàn bộ hệ thống thanh toán ngừng hoạt động từ sáng, không nhận được giao dịch.” | Có ảnh hưởng nghiêm trọng đang diễn ra không? | Có thể gán 1 nếu hướng dẫn bao gồm sự cố này |
| “Tôi muốn đổi màu nút trên trang thanh toán.” | Có sự cố hoặc cần can thiệp ngay không? | Có thể gán 0 |
| “Không đăng nhập được, nhưng không rõ là một người hay toàn tổ chức.” | Thiếu dữ kiện để quyết định? | Chuyển trạng thái cần bổ sung thông tin/xem xét, không đoán |
| “Khách hàng nói ‘rất gấp’ nhưng nội dung là câu hỏi về hóa đơn kỳ sau.” | “Gấp” có đồng nghĩa với khẩn theo chính sách không? | Theo tiêu chí nghiệp vụ, không chỉ theo từ khóa |

Nếu hướng dẫn không phân biệt lời nói cảm tính với sự cố nghiệp vụ, mỗi người sẽ tự tạo một quy tắc riêng. Khi ấy **đồng thuận thấp** có thể là vấn đề **định nghĩa bài toán**, không phải do người gán nhãn “làm việc kém”.

### Thiết kế phiếu gán nhãn tối thiểu

Một bản ghi gán nhãn nên chứa:

| Trường | Vai trò |
| --- | --- |
| `item_id` | Định danh ổn định của ví dụ, không dựa vào thứ tự hàng |
| `item_version` | Phiên bản nội dung đã đưa cho người gán nhãn |
| `annotator_id` | Mã người gán nhãn (phân quyền dữ liệu cá nhân phù hợp) |
| `label` | Nhãn theo bộ nhãn và hướng dẫn đã định nghĩa |
| `guideline_version` | Phiên bản quy tắc được áp dụng |
| `annotation_time` | Thời điểm thực hiện |
| `reason_code` | Lý do, dấu hiệu, hoặc quy tắc liên quan nếu cần |
| `uncertainty_flag` | Người gán nhãn thấy mơ hồ/thiếu dữ kiện hay không |
| `source_partition` | Lô, nguồn, nhóm dữ liệu, thời kỳ để kiểm tra dịch chuyển |

Với những trường hợp **không đủ thông tin**, cần quy định trước cách thể hiện như “cần kiểm tra thêm” hoặc “không thể gán nhãn”, đồng thời phân biệt chúng với nhãn 0. Nếu cho phép bỏ qua mục mà không ghi lý do, dữ liệu đo đồng thuận sẽ bị lệch vì các ví dụ khó có thể biến mất khỏi mẫu.

## 2. Đo đồng thuận đúng cách: phải gán nhãn độc lập

Để đo độ đồng thuận giữa hai người, cả hai phải đánh giá **cùng một tập ví dụ** trong điều kiện so sánh được, lý tưởng là **độc lập và chưa biết nhãn của nhau**. Sau khi gán, mới đối chiếu và phân xử bất đồng. Nếu họ thảo luận trước mỗi nhãn, tỷ lệ trùng nhau phản ánh cả quá trình thương lượng, không còn là phép đo độc lập ban đầu.

Một quy trình cơ bản:

1. Cố định bộ nhãn, tài liệu hướng dẫn và ví dụ minh họa.
2. Lấy một tập đủ đại diện cho lớp phổ biến, lớp hiếm và tình huống khó.
3. Phân cùng một `item_id` cho ít nhất hai người, ẩn nhãn của người còn lại.
4. Thu lại **nhãn ban đầu** kèm các trường hợp cần làm rõ.
5. Tính thống kê đồng thuận và phân loại các bất đồng.
6. Phân xử theo tiêu chí đã công bố; sửa hướng dẫn nếu phát hiện cách hiểu mâu thuẫn.
7. Ghi kết quả phân xử riêng, **không ghi đè mất nhãn ban đầu**, để còn đo chất lượng thực của quy trình.

**Lưu ý:** độ đồng thuận cao không đồng nghĩa nhãn đúng. Nếu cả hai cùng học một quy tắc sai, họ vẫn có thể đồng ý gần như tuyệt đối. Ngược lại, với bài toán bản chất mơ hồ (ví dụ cảm xúc người viết), sự khác biệt có thể phản ánh **nhiều cách diễn giải hợp lý**, thay vì một lỗi cần cưỡng ép thành “sự thật” duy nhất.

## 3. Percent agreement: phép đo dễ hiểu nhất

Giả sử có `N` ví dụ đã được hai người A và B gán đủ nhãn, và `n_{\mathrm{same}}` ví dụ họ chọn cùng nhãn. **Tỷ lệ đồng thuận quan sát** là:

\[
\boxed{
P_o=\frac{n_{\mathrm{same}}}{N}.
}
\]

### Ví dụ: 100 phản hồi được gán nhãn hai lần

Giả sử kết quả gán nhãn **độc lập** như sau. Hàng là người A, cột là người B:

| Nhãn A \ Nhãn B | B: Khẩn (1) | B: Không khẩn (0) | Tổng hàng |
| --- | ---: | ---: | ---: |
| **A: Khẩn (1)** | 35 | 15 | 50 |
| **A: Không khẩn (0)** | 5 | 45 | 50 |
| **Tổng cột** | **40** | **60** | **100** |

Số trường hợp đồng thuận là hai ô trên đường chéo: `35+45=80`. Do đó:

\[
P_o=\frac{35+45}{100}=\boxed{0{,}80=80\%}.
\]

Số trường hợp **bất đồng** là `15+5=20`, nhưng cần xem cả hướng bất đồng:

- **15** phản hồi A đánh dấu khẩn, B đánh dấu không khẩn.
- **5** phản hồi A đánh dấu không khẩn, B đánh dấu khẩn.

Chênh lệch giữa 15 và 5 gợi ý A có xu hướng dùng nhãn khẩn **nhiều hơn** B (50 so với 40 phản hồi). Đây là dấu hiệu cần xem lại quy tắc ranh giới hoặc cách hướng dẫn, chưa chứng minh ai đúng.

### Các phép đo theo lớp

Trong bài toán hai nhãn, có thể dùng **positive percent agreement (PPA)** và **negative percent agreement (NPA)**, là những tỷ lệ đồng thuận đối xứng:

\[
\begin{aligned}
\mathrm{PPA}&=\frac{2n_{11}}{2n_{11}+n_{10}+n_{01}},\\
\mathrm{NPA}&=\frac{2n_{00}}{2n_{00}+n_{10}+n_{01}}.
\end{aligned}
\]

Với ma trận trên:

\[
\begin{aligned}
\mathrm{PPA}&=\frac{2(35)}{2(35)+15+5}
=\frac{70}{90}\approx\boxed{77{,}78\%},\\
\mathrm{NPA}&=\frac{2(45)}{2(45)+15+5}
=\frac{90}{110}\approx\boxed{81{,}82\%}.
\end{aligned}
\]

Chỉ số theo lớp giúp phát hiện loại nhãn khó được hai người xác nhận nhất. **Đừng gọi 15 trường hợp A=1, B=0 là false positive của A** nếu chưa có nhãn tham chiếu đáng tin cậy. A và B lúc này là **hai người đánh giá ngang hàng**, không phải mô hình dự đoán và ground truth.

### Giới hạn của percent agreement

Đồng thuận quan sát không phân biệt được hai tình huống:

- Hai người thật sự hiểu các tình huống khó theo cùng tiêu chí.
- Hai người cùng thường chọn lớp chiếm đa số, nên có thể trùng nhãn nhiều dù chưa giải quyết tốt lớp hiếm.

Vì vậy, bên cạnh `P_o` thường cần một chỉ số điều chỉnh mức đồng thuận kỳ vọng từ phân bố nhãn, và nhất thiết phải báo cáo **ma trận đối chiếu**.

## 4. Cohen's kappa: điều chỉnh đồng thuận kỳ vọng theo phân bố nhãn

**Cohen's kappa**, ký hiệu `\kappa`, thường dùng cho **hai người gán nhãn** cùng các mục được đánh giá theo những loại nhãn **rời rạc**. Chỉ số này so sánh mức trùng nhãn quan sát `P_o` với mức trùng kỳ vọng `P_e` nếu hai người chọn nhãn **độc lập theo phân bố nhãn biên của mỗi người**.

\[
\boxed{
\kappa=\frac{P_o-P_e}{1-P_e}
}
\qquad \text{khi }P_e<1.
\]

Với `K` lớp, nếu `p_{A,k}` và `p_{B,k}` là tỷ lệ nhãn k do mỗi người dùng, thì:

\[
\boxed{
P_e=\sum_{k=1}^{K}p_{A,k}p_{B,k}.
}
\]

**Chú ý bản chất của `P_e`:** đây không phải ước lượng tỷ lệ “các nhãn thật sự được gán đúng do may rủi”, mà là mức đồng thuận kỳ vọng **trong một mô hình tham chiếu dùng các tỷ lệ nhãn biên**. Nếu quy trình tuyển chọn người gán nhãn hoặc cách lấy mẫu thay đổi, `P_e` và kappa cũng có thể thay đổi.

### 4.1. Tính kappa cho ma trận 100 phản hồi

Tỷ lệ nhãn theo mỗi người:

- A: `p_{A,1}=50/100=0{,}50`; `p_{A,0}=0{,}50`.
- B: `p_{B,1}=40/100=0{,}40`; `p_{B,0}=0{,}60`.

Do đó:

\[
\begin{aligned}
P_e
&=0{,}50\cdot0{,}40+0{,}50\cdot0{,}60\\
&=0{,}20+0{,}30=\boxed{0{,}50}.
\end{aligned}
\]

Với `P_o=0{,}80`:

\[
\boxed{
\kappa=\frac{0{,}80-0{,}50}{1-0{,}50}
=\frac{0{,}30}{0{,}50}=0{,}60.
}
\]

Như vậy nhóm có **80% đồng thuận thô** và **Cohen's kappa = 0,60**. Một số bảng phân loại quy ước gọi các khoảng kappa là “trung bình”, “khá” hoặc “rất tốt”, nhưng **các ngưỡng ấy không phải tiêu chuẩn phổ quát**. Với một nhãn có hậu quả nghiệp vụ nghiêm trọng, kappa 0,60 có thể không đáp ứng yêu cầu. Cần xem lỗi thực tế, lớp hiếm và mục đích sử dụng trước khi quyết định.

### 4.2. Cách hiểu các giá trị đặc biệt

| Giá trị | Cách hiểu thận trọng |
| --- | --- |
| `\kappa=1` | Hai người gán nhãn trùng hoàn toàn trong điều kiện kappa xác định |
| `\kappa=0` | Mức đồng thuận đúng bằng kỳ vọng theo phân bố nhãn biên |
| `\kappa<0` | Mức trùng nhãn thấp hơn kỳ vọng của mô hình tham chiếu |
| `\kappa` cao | Phối hợp gán nhãn nhất quán hơn theo phép đo, **không chứng minh nhãn đúng** |
| `P_e=1` | Mẫu số bằng 0; kappa **không xác định** theo công thức thường dùng |

Nếu cả hai người gán **toàn bộ ví dụ vào cùng một lớp**, `P_o=P_e=1`. Không nên tự báo kappa bằng 1; phép tính cho dạng `0/0`. Hãy ghi **100% agreement và kappa không xác định**, đồng thời cảnh báo không có dữ liệu kiểm tra khả năng phân biệt các lớp khác.

## 5. Vì sao tỷ lệ trùng cao nhưng kappa lại thấp?

**Hiệu ứng phân bố lớp (prevalence effect)** là vấn đề quan trọng khi lớp “khẩn” rất hiếm.

Giả sử hai người đánh giá 100 phản hồi khác và có bảng:

| Nhãn A \ Nhãn B | B: Khẩn (1) | B: Không khẩn (0) | Tổng |
| --- | ---: | ---: | ---: |
| A: Khẩn (1) | 1 | 4 | 5 |
| A: Không khẩn (0) | 4 | 91 | 95 |
| **Tổng** | **5** | **95** | **100** |

Ở đây:

\[
P_o=\frac{1+91}{100}=0{,}92.
\]

Hai người đều dùng nhãn khẩn cho 5% ví dụ, nên:

\[
P_e=0{,}05^2+0{,}95^2
=0{,}0025+0{,}9025=0{,}905.
\]

\[
\boxed{
\kappa=\frac{0{,}92-0{,}905}{1-0{,}905}
=\frac{0{,}015}{0{,}095}
\approx0{,}158.
}
\]

Mặc dù **92% nhãn giống nhau**, kappa chỉ khoảng **0,158** vì hầu hết đồng thuận đến từ lớp “không khẩn” rất phổ biến. Đây không phải lỗi tính toán. Nó phản ánh sự phụ thuộc của kappa vào phân bố nhãn và mô hình đồng thuận kỳ vọng.

Điểm cần báo cáo thêm trong ví dụ này là:

\[
\mathrm{PPA}
=\frac{2}{2+4+4}
=0{,}20=20\%,
\]

trong khi `\mathrm{NPA}=182/190\approx95{,}79\%`. Vấn đề nghiệp vụ có thể chính là **hai người không thống nhất được những ca hiếm có nhãn khẩn**.

Khi lớp cực kỳ mất cân bằng, không nên dựa duy nhất vào kappa hay percent agreement. Nên trình bày **ma trận đầy đủ, tỷ lệ từng lớp, PPA/NPA, tỷ lệ bất đồng theo nhóm**, và có thể cân nhắc chỉ số thay thế (chẳng hạn Gwet's AC1) khi lý do lựa chọn được ghi rõ. Không có một chỉ số duy nhất thay thế được việc kiểm tra nhãn đối với lớp quan trọng.

## 6. Chọn chỉ số theo số người và loại nhãn

Không phải mọi bài toán gán nhãn đều là **hai người, hai lớp không có thứ tự**.

| Tình huống | Chỉ số/cách trình bày thường phù hợp | Điều cần chú ý |
| --- | --- | --- |
| 2 người, nhãn phân loại không thứ tự | Percent agreement, ma trận đối chiếu, **Cohen's kappa** | Kappa phụ thuộc phân bố nhãn của từng người |
| 2 người, nhãn có thứ tự (ví dụ nhẹ/vừa/nặng) | **Weighted Cohen's kappa** | Cần nêu trọng số cho sai lệch 1 bậc so với 2 bậc |
| Nhiều người, mỗi ví dụ có cùng số `m` lượt gán | **Fleiss' kappa** | Mô hình nhiều người, giả định và cách tính khác Cohen |
| Nhiều người, số lượt gán mỗi ví dụ có thể khác nhau, có dữ liệu thiếu | **Krippendorff's alpha** | Chọn hàm khoảng cách hợp thang đo; điều kiện đủ dữ liệu để tính |
| Nhiều nhãn có thể đồng thời đúng cho một ví dụ (multi-label) | Exact-set agreement, Jaccard theo ví dụ, các kappa theo nhãn | Không ép các tập nhãn thành một nhãn duy nhất khi không phù hợp |
| Nhãn liên tục (điểm số, chiều dài, thời lượng) | **ICC** theo thiết kế đánh giá hoặc Krippendorff alpha với khoảng cách phù hợp | Không dùng kappa danh mục nguyên bản cho giá trị liên tục |
| Gán nhãn theo đoạn văn, khung ảnh, thời gian | Thêm chỉ số mức độ trùng vị trí như IoU, span overlap | Cần quy tắc ghép các đoạn/đối tượng trước khi tính đồng thuận |

### 6.1. Weighted kappa cho nhãn có thứ tự

Giả sử nhãn là 0 = nhẹ, 1 = vừa, 2 = nặng. Sai lệch từ 0 sang 2 có thể nghiêm trọng hơn từ 1 sang 2. Weighted kappa dùng **ma trận mức bất đồng** `w_{ij}`, với `w_{ii}=0` và `w_{ij}\ge0`:

\[
\boxed{
\kappa_w=
1-\frac{\sum_{i,j}w_{ij}O_{ij}}
{\sum_{i,j}w_{ij}E_{ij}},
}
\]

trong đó `O_{ij}` là **tỷ lệ quan sát** ở ô i,j và `E_{ij}=p_{A,i}p_{B,j}` là tỷ lệ kỳ vọng theo các phân bố biên. Có thể dùng trọng số **tuyến tính** hoặc **bình phương** theo khoảng cách giữa thứ tự nhãn; phải nêu lựa chọn cụ thể vì hai cách cho kết quả khác nhau.

Nếu các lớp là “đỏ”, “xanh”, “vàng” mà không có thứ tự về độ nghiêm trọng, đặt trọng số 0–1 tùy ý có thể tạo ra cách diễn giải sai. Với nhãn không thứ tự, dùng kappa không trọng số hoặc cách đánh giá danh mục phù hợp.

### 6.2. Fleiss' kappa cho nhiều người

Giả sử có `N` ví dụ, mỗi ví dụ được **`m\ge2` lượt đánh giá**, tất cả cùng bộ `K` lớp. Gọi `n_{ik}` là số lượt mà ví dụ i nhận nhãn k.

Mức đồng thuận ở ví dụ i:

\[
P_i=
\frac{\sum_{k=1}^{K}n_{ik}(n_{ik}-1)}
{m(m-1)}.
\]

Đặt:

\[
\bar P=\frac1N\sum_{i=1}^{N}P_i,\qquad
p_k=\frac{1}{Nm}\sum_{i=1}^{N}n_{ik},\qquad
\bar P_e=\sum_{k=1}^{K}p_k^2.
\]

Khi `\bar P_e<1`:

\[
\boxed{
\kappa_{\mathrm{Fleiss}}=
\frac{\bar P-\bar P_e}{1-\bar P_e}.
}
\]

Fleiss' kappa được thiết kế cho số lượt đánh giá trên mỗi ví dụ cố định, và người đánh giá có thể **không phải đúng cùng một nhóm người** ở mọi ví dụ (tùy thiết kế). Nó **không đơn giản luôn bằng Cohen's kappa khi m=2**, vì cách ước lượng đồng thuận kỳ vọng khác nhau.

### 6.3. Krippendorff's alpha và dữ liệu thiếu

Krippendorff's alpha dùng mức **bất đồng quan sát** và **bất đồng kỳ vọng**, khái quát theo nhiều loại thang đo:

\[
\boxed{
\alpha=1-\frac{D_o}{D_e}
}
\qquad \text{khi }D_e>0.
\]

Ở đây `D_o` là bất đồng quan sát giữa những lượt gán cùng một ví dụ, còn `D_e` là bất đồng kỳ vọng được xác định theo phân bố nhãn và khoảng cách đã chọn. Alpha phù hợp khi số lượt gán có thể khác nhau giữa các ví dụ hoặc tồn tại dữ liệu thiếu, nhưng **không phải cứ thiếu nhãn thì luôn tính được**: cần đủ lượt gán và biến thiên nhãn để ước lượng bất đồng. Ví dụ chỉ có một nhãn cho một mục không cung cấp cặp để so đồng thuận của mục đó.

Muốn so sánh alpha giữa các bộ dữ liệu, phải ghi rõ thang đo (**nominal, ordinal, interval...**), hàm khoảng cách, quy tắc xử lý nhãn thiếu và cách lấy mẫu người gán nhãn.

## 7. Độ đồng thuận không phải độ đúng: hai mục tiêu kiểm tra khác nhau

**Agreement** trả lời: “Những người gán nhãn có đưa ra kết luận giống nhau không?”

**Label correctness/validity** trả lời: “Nhãn cuối cùng có phù hợp với định nghĩa và bằng chứng đáng tin cậy không?”

Để nói một nhãn **sai**, cần có một cơ sở tham chiếu: hướng dẫn nghiệp vụ rõ, hồ sơ xác minh, chuyên gia phân xử độc lập hoặc nhãn chuẩn được kiểm tra. Mức đồng thuận của hai người không tự sinh ra **ground truth**.

| Tình huống | Đồng thuận | Có chắc nhãn đúng? | Cách xử lý |
| --- | --- | --- | --- |
| A=1, B=1; chuyên gia xác nhận 1 | Có | Có cơ sở kiểm chứng | Có thể giữ, ghi nguồn xác nhận |
| A=0, B=0; hồ sơ nghiệp vụ xác nhận 1 | Có | **Sai theo tham chiếu** | Sửa nhãn và điều tra quy tắc sai chung |
| A=1, B=0; hồ sơ xác nhận 1 | Không | A phù hợp, B sai theo tham chiếu | Phân xử và xem lại hướng dẫn |
| A=1, B=0; thiếu bằng chứng | Không | **Chưa xác định** | Gán cờ cần bổ sung dữ liệu, không ép đoán |
| A=1, B=1; định nghĩa “khẩn” còn mơ hồ | Có | Khó xác định | Sửa chính sách nhãn trước khi đánh giá tiếp |

Nếu hai người sử dụng cùng một tài liệu hướng dẫn sai, cả hai vẫn có thể đạt `P_o=1`. Vì vậy, kế hoạch **audit nhãn** phải kiểm tra cả những ví dụ **đã đồng thuận**, không chỉ những ví dụ bất đồng.

### Phân loại nguyên nhân nhãn lỗi

- **Lỗi thao tác:** chọn nhầm ô, nhập sai mã, gắn nhãn nhầm `item_id`.
- **Lỗi định nghĩa:** hướng dẫn không rõ ranh giới, ví dụ tiêu chí thay đổi giữa các lô.
- **Thiếu ngữ cảnh:** phản hồi bị cắt bớt thông tin, file hỏng hoặc không có dữ liệu cần thiết.
- **Mơ hồ thật sự:** nhiều diễn giải hợp lý, cần nhãn mềm hoặc cơ chế xử lý bất định nếu bài toán cho phép.
- **Lỗi chuẩn hóa:** đổi tên lớp, mã hóa 0/1 bị đảo, lệch thời gian giữa nội dung và nhãn.
- **Lỗi do nguồn dữ liệu:** nhãn kế thừa từ hệ thống cũ, nhãn tự sinh hoặc nhãn suy từ hành động nghiệp vụ có thiên lệch.
- **Lỗi phân phối:** nhãn đúng ở thời điểm cũ nhưng quy trình/khái niệm nghiệp vụ đã thay đổi (*concept drift*).

Những nguyên nhân này cần phương pháp sửa khác nhau. Không thể chỉ “bỏ mọi dòng bất đồng” mà không làm mất các ví dụ khó và lớp hiếm quan trọng.

## 8. Quy trình audit nhãn: từ phát hiện nghi ngờ tới sửa dữ liệu

Một quy trình thực tế cần tách **phát hiện trường hợp có nguy cơ lỗi** với **xác nhận nhãn nào là đúng**.

```mermaid
flowchart TD
    A["Gán nhãn ban đầu độc lập"] --> B["Đo đồng thuận và phân tích bất đồng"]
    B --> C["Chọn ví dụ kiểm tra: bất đồng + đồng thuận + lớp hiếm"]
    C --> D["Người kiểm tra độc lập xem nội dung và hướng dẫn"]
    D --> E{"Có đủ bằng chứng để phân xử?"}
    E -->|"Có"| F["Ghi nhãn xác nhận, nguồn và lý do"]
    E -->|"Không"| G["Đánh dấu thiếu dữ kiện/mơ hồ, bổ sung thông tin"]
    F --> H["Sửa phiên bản nhãn, giữ lịch sử"]
    G --> H
    H --> I["Đo lại thống kê và đánh giá mô hình"]
```

### Bước 1 — Khóa quy tắc và tạo tập gán nhãn kiểm tra

Chốt phiên bản hướng dẫn, bộ nhãn, điều kiện “không xác định” và ví dụ ranh giới. Chọn tập đánh giá đại diện cho dữ liệu triển khai; nếu chủ động đưa nhiều ca khó vào mẫu thì cần ghi tỷ lệ từng nhóm để không hiểu nhầm kết quả thành tỷ lệ lỗi chung.

### Bước 2 — Gán nhãn độc lập, tính các chỉ số

Chọn chỉ số đúng loại dữ liệu, lưu ma trận đối chiếu, tỷ lệ nhãn của từng người và các trường hợp không đủ thông tin. Báo cáo theo **lớp quan trọng**, thời kỳ, nguồn dữ liệu và nhóm tình huống. Một con số kappa chung có thể che giấu bất đồng nghiêm trọng ở một phân nhóm nhỏ.

### Bước 3 — Đưa các trường hợp có nguy cơ vào hàng đợi audit

Những dấu hiệu nên xem xét:

1. Hai hoặc nhiều người gán nhãn **bất đồng**.
2. Người gán nhãn đánh dấu **không chắc chắn** hoặc để trống có lý do.
3. Các bản ghi **gần trùng nội dung nhưng nhãn mâu thuẫn**; cần kiểm tra bối cảnh và thời gian vì nội dung giống nhau vẫn có thể có nhãn đúng khác nhau.
4. Nhãn của lớp hiếm, quan trọng hoặc có chi phí sai cao.
5. Mô hình học máy **dự đoán khác nhãn** hoặc có bất thường trong mức mất mát — dùng như **tín hiệu gợi ý**, không phải bằng chứng người gán nhãn sai.
6. Các nhóm xuất hiện biến động bất thường về tỷ lệ lớp, thời gian gán, hoặc người gán nhãn.

Nếu dùng dự đoán của mô hình để phát hiện lỗi, nên ưu tiên **dự đoán ngoài mẫu hoặc out-of-fold**. Một mô hình đã học từ chính nhãn cần kiểm tra có thể lặp lại sai lệch hoặc quá khớp, khiến việc chọn ca nghi ngờ kém tin cậy.

### Bước 4 — Phân xử và ghi nguồn của quyết định

Người phân xử cần xem **nội dung gốc và hướng dẫn**, tránh bị “neo” bởi một kết quả mô hình hoặc một nhãn đang gây tranh cãi khi có thể. Tùy mức độ quan trọng, cần chuyên gia miền, tài liệu xác minh hoặc một hội đồng thay vì một ý kiến duy nhất.

Ghi ít nhất: `item_id`, nhãn trước, nhãn sau hoặc trạng thái chưa xác định, người xác nhận, thời điểm, căn cứ/rule ID và phiên bản hướng dẫn. Cần có khả năng giải thích **vì sao nhãn được sửa**, đồng thời giữ nguyên lịch sử nhãn ban đầu phục vụ audit.

### Bước 5 — Sửa nguyên nhân, không chỉ sửa từng dòng

Nếu hàng trăm bất đồng đều xoay quanh cùng một mẫu câu, cần cải tiến định nghĩa nhãn, thêm ví dụ trong hướng dẫn và huấn luyện lại người gán nhãn bằng một bộ kiểm tra mới. Chỉ sửa lẻ từng dòng trong khi quy tắc vẫn mơ hồ sẽ làm lỗi tái diễn ở các lô tiếp theo.

### Bước 6 — Đánh giá ảnh hưởng lên mô hình

Sau khi sửa nhãn, có thể huấn luyện lại mô hình và kiểm tra khác biệt về:

- Ma trận nhầm lẫn, precision/recall và F1 theo từng lớp trên **tập tham chiếu độc lập**.
- Log loss, Brier score hoặc calibration nếu đầu ra là xác suất.
- Hiệu năng theo nhóm dữ liệu và giai đoạn thời gian, nhất là nhóm có tỷ lệ nhãn sai cao.
- Mức ổn định giữa các phiên bản nhãn và các lần chia dữ liệu.

Không dùng những nhãn do một mô hình đoán ra làm **chân lý tự động** để “chứng minh” mô hình ấy tốt hơn sau khi sửa. Cần tránh **rò rỉ giữa train/validation/test**: mỗi tập phải được quản lý rõ quyền truy cập và lịch sử sửa nhãn; dùng dữ liệu test để tinh chỉnh quy tắc hoặc mô hình có thể làm mất tính độc lập của đánh giá cuối.

## 9. Lấy mẫu kiểm tra nhãn sai: tránh sai lệch do chọn ca khó

Audit thường ưu tiên các trường hợp bất đồng, nhưng **tỷ lệ lỗi trong mẫu audit được chọn chủ động** không bằng tỷ lệ lỗi toàn bộ dữ liệu.

Giả sử tập dữ liệu có **1.000** phản hồi đã có **nhãn chính thức ban đầu** và hai người gán nhãn độc lập dùng để phát hiện nguy cơ:

- **800** phản hồi hai người đồng thuận.
- **200** phản hồi hai người bất đồng.

Để tiết kiệm chi phí, nhóm lấy mẫu **ngẫu nhiên trong từng tầng** và gửi chuyên gia kiểm tra:

| Tầng | Số mục trong toàn bộ dữ liệu `N_h` | Số mục được audit `n_h` | Số nhãn ban đầu khác nhãn được xác minh `e_h` | Tỷ lệ sai trong tầng được audit |
| --- | ---: | ---: | ---: | ---: |
| Đồng thuận | 800 | 20 | 2 | `2/20=10\%` |
| Bất đồng | 200 | 80 | 32 | `32/80=40\%` |
| **Tổng** | **1.000** | **100** | **34** | — |

Số liệu minh họa giả định chuyên gia áp dụng cùng một chuẩn kiểm tra cho các mục. Ta đo **mức không phù hợp của nhãn chính thức ban đầu so với nhãn được xác minh**, chứ không khẳng định người phân xử không thể sai.

Nếu lấy `34/100=34\%` rồi báo “toàn bộ dữ liệu sai 34%” là **sai cách suy rộng**: mẫu audit gồm tới **80% trường hợp bất đồng**, trong khi bất đồng chỉ chiếm **20% tổng dữ liệu**.

Với lấy mẫu ngẫu nhiên có xác suất được biết trong từng tầng, ước lượng tỷ lệ sai **có trọng số theo kích thước tầng** là:

\[
\boxed{
\widehat e=
\sum_{h=1}^{H}\frac{N_h}{N}\frac{e_h}{n_h}.
}
\]

Thay số:

\[
\begin{aligned}
\widehat e
&=\frac{800}{1000}\frac{2}{20}
+\frac{200}{1000}\frac{32}{80}\\
&=0{,}8\cdot0{,}10+0{,}2\cdot0{,}40\\
&=0{,}08+0{,}08=\boxed{0{,}16=16\%}.
\end{aligned}
\]

Ước lượng **16%** là khác biệt rõ với tỷ lệ thô **34%** trong mẫu audit. Nếu mục tiêu là đo tỷ lệ lỗi toàn tập, tốt hơn nữa cần nêu **độ bất định/khoảng tin cậy** theo thiết kế mẫu, vì tầng đồng thuận chỉ được kiểm tra 20 mục. Không nên diễn giải 16% như một con số chính xác tuyệt đối.

### Điều kiện để dùng công thức có trọng số

1. Các tầng **không chồng lấn** và **bao trùm toàn bộ** tập dữ liệu được suy rộng.
2. Biết chính xác `N_h` hoặc tỷ trọng các tầng.
3. Mục audit được chọn theo cơ chế **ngẫu nhiên/được thiết kế rõ** trong mỗi tầng. Nếu chọn toàn các ca “trông rất sai” ngay trong tầng, `e_h/n_h` cũng bị thiên lệch.
4. Quy trình phân xử có tiêu chí nhất quán, có thể lặp lại và phù hợp mục đích dùng nhãn.
5. Kết quả báo cáo đi kèm thời điểm, nguồn và phiên bản dữ liệu; tỷ lệ lỗi có thể đổi theo thời gian.

Nếu chỉ có một danh sách ca nghi ngờ do mô hình hoặc người quản trị tuyển chọn không ngẫu nhiên, ta có thể tính **tỷ lệ phát hiện lỗi trong hàng đợi kiểm tra**, nhưng **không thể tự suy ra tỷ lệ lỗi của toàn bộ dữ liệu** nếu thiếu thông tin về cơ chế lấy mẫu.

## 10. Python: tính đồng thuận và ước lượng tỷ lệ lỗi có trọng số

Đoạn mã dưới dùng **Python chuẩn**, không cần thư viện học máy. Nó tái hiện ma trận 100 phản hồi của mục 3, rồi tính percent agreement, kappa, PPA/NPA và ước lượng sai lỗi có trọng số của mục 9.

```python
from collections import Counter


def measure_agreement(labels_a: list[int], labels_b: list[int]):
    if len(labels_a) != len(labels_b) or not labels_a:
        raise ValueError("Hai danh sách phải cùng độ dài và không rỗng")
    if any(x not in (0, 1) for x in labels_a + labels_b):
        raise ValueError("Chỉ dùng nhãn nhị phân 0/1 trong ví dụ")

    n = len(labels_a)
    cells = Counter(zip(labels_a, labels_b))
    both_1 = cells[(1, 1)]
    a1_b0 = cells[(1, 0)]
    a0_b1 = cells[(0, 1)]
    both_0 = cells[(0, 0)]

    observed = (both_1 + both_0) / n
    pa1 = (both_1 + a1_b0) / n
    pb1 = (both_1 + a0_b1) / n
    expected = pa1 * pb1 + (1 - pa1) * (1 - pb1)
    kappa = (
        (observed - expected) / (1 - expected)
        if expected < 1
        else None  # Ví dụ cả hai người luôn chọn đúng một lớp.
    )

    ppa_den = 2 * both_1 + a1_b0 + a0_b1
    npa_den = 2 * both_0 + a1_b0 + a0_b1
    ppa = 2 * both_1 / ppa_den if ppa_den else None
    npa = 2 * both_0 / npa_den if npa_den else None
    return {
        "observed_agreement": observed,
        "expected_agreement": expected,
        "kappa": kappa,
        "positive_agreement": ppa,
        "negative_agreement": npa,
        "disagreements": a1_b0 + a0_b1,
    }


# Mỗi bộ (A, B, count) biểu diễn số mục nhận cặp nhãn tương ứng.
pairs = [(1, 1, 35), (1, 0, 15), (0, 1, 5), (0, 0, 45)]
a = []
b = []
for label_a, label_b, count in pairs:
    a.extend([label_a] * count)
    b.extend([label_b] * count)

m = measure_agreement(a, b)
print(f"Agreement: {m['observed_agreement']:.1%}")
print(f"Expected:  {m['expected_agreement']:.1%}")
print(f"Kappa:     {m['kappa']:.3f}")
print(f"PPA:       {m['positive_agreement']:.2%}")
print(f"NPA:       {m['negative_agreement']:.2%}")
print(f"Disagreements: {m['disagreements']}")


# Mẫu audit được lấy ngẫu nhiên bên trong từng tầng.
audit = {
    "agreement":    {"population": 800, "reviewed": 20, "errors": 2},
    "disagreement": {"population": 200, "reviewed": 80, "errors": 32},
}
total_population = sum(s["population"] for s in audit.values())
total_reviewed = sum(s["reviewed"] for s in audit.values())
total_errors = sum(s["errors"] for s in audit.values())

weighted_error = sum(
    (s["population"] / total_population) * (s["errors"] / s["reviewed"])
    for s in audit.values()
)
naive_audit_rate = total_errors / total_reviewed
print(f"Weighted label-error estimate: {weighted_error:.1%}")
print(f"Unweighted audit error rate:   {naive_audit_rate:.1%}")
```

Kết quả dự kiến:

```text
Agreement: 80.0%
Expected:  50.0%
Kappa:     0.600
PPA:       77.78%
NPA:       81.82%
Disagreements: 20
Weighted label-error estimate: 16.0%
Unweighted audit error rate:   34.0%
```

Mã cố ý tách rõ **cặp nhãn A/B** khỏi **kết quả audit nhãn chính thức**. Hai nhiệm vụ này cần những bảng dữ liệu khác nhau trong hệ thống thật. Khi số lượt gán không đầy đủ, không nên tự điền nhãn bị thiếu bằng lớp 0 chỉ để chạy được mã: phải định nghĩa trước cách chọn tập mục có đủ hai lượt và báo cáo tỷ lệ bị thiếu.

## 11. Đánh giá độ ổn định và phát hiện sai khác theo nhóm

Một kappa đo trên một mẫu là **ước lượng có sai số lấy mẫu**. Nếu 100 mục được lấy từ cùng một tập lớn, kết quả có thể thay đổi khi lấy 100 mục khác. Để báo cáo có cơ sở:

- Nêu số mục có đủ lượt gán, số người tham gia, đơn vị phân tích, cách chọn mẫu và thời kỳ dữ liệu.
- Báo cáo **ma trận đối chiếu**, `P_o`, kappa và các chỉ số của lớp quan trọng; tách tình huống không xác định.
- Có thể dùng **bootstrap theo mục dữ liệu**: lấy mẫu lại các `item_id` có hoàn trả, giữ nguyên cặp nhãn A/B của từng mục, tính lại kappa cho mỗi mẫu rồi lập khoảng phần trăm thực nghiệm. Không lấy mẫu độc lập từng nhãn A/B vì sẽ phá vỡ quan hệ cặp cần đo.
- Nếu nhiều mục thuộc cùng một cuộc trò chuyện, khách hàng hoặc thiết bị và có phụ thuộc với nhau, nên cân nhắc **bootstrap theo nhóm (cluster)** tương ứng, không giả định từng dòng hoàn toàn độc lập.
- Phân tích theo lớp hiếm, người gán nhãn, nguồn dữ liệu, loại trường hợp và giai đoạn thời gian. Số mục ở từng nhóm cần được nêu, vì một tỷ lệ phần trăm từ 5 mục rất thiếu ổn định.
- Nếu người gán nhãn được phân công theo độ khó khác nhau, các kappa theo nhóm chưa chắc so sánh công bằng; cần xem **thiết kế phân công** trước khi kết luận ai làm tốt hơn.

Tỷ lệ đồng thuận thay đổi cũng có thể do **thành phần dữ liệu** thay đổi. Ví dụ lô tháng này nhiều câu hỏi đơn giản, lô tháng sau nhiều khiếu nại khẩn cấp mơ hồ; kappa giảm không nhất thiết chứng minh người gán nhãn xuống tay nghề. Để xác định nguyên nhân, kiểm tra **sự thay đổi tỷ lệ lớp và độ khó** cùng ví dụ cụ thể.

### Quy trình giám sát qua các phiên bản

Một dashboard chất lượng nhãn nên tách:

1. **Chất lượng của quy trình gán nhãn:** tỷ lệ đủ hai lượt, `P_o`, kappa, PPA/NPA, tỷ lệ “không xác định”.
2. **Chất lượng so với tham chiếu:** tỷ lệ nhãn phải sửa sau audit, sai theo lớp, lỗi nghiệp vụ nghiêm trọng.
3. **Chất lượng dữ liệu đầu vào:** phần thiếu, trùng, lỗi định dạng, mẫu không đại diện, nhãn và nội dung lệch thời điểm.
4. **Ảnh hưởng tới mô hình:** biến động precision, recall, F1, calibration, log loss trên tập đánh giá thích hợp.

Không nên cộng các chỉ số này thành một “điểm chất lượng” duy nhất nếu chưa có định nghĩa và lý do rõ ràng; những loại rủi ro khác nhau cần quyết định xử lý khác nhau.

## 12. Những lỗi phổ biến khi đo đồng thuận và sửa nhãn

| Sai lầm | Vì sao sai? | Cách khắc phục |
| --- | --- | --- |
| Chỉ báo cáo percent agreement | Có thể cao do lớp đa số | Cung cấp ma trận, kappa và chỉ số theo lớp |
| Diễn giải kappa là “% nhãn đúng” | Kappa đo đồng thuận hiệu chỉnh, không có nhãn chuẩn | Phân biệt agreement và validity |
| Dùng Cohen's kappa cho nhiều người mà không nói cách gộp | Công thức Cohen dành cho hai người | Dùng phương pháp nhiều người phù hợp hoặc báo cáo từng cặp |
| Áp dụng kappa không trọng số cho mức độ nghiêm trọng có thứ tự mà không xét tác hại | Lỗi lệch 1 bậc và 2 bậc bị xem như nhau | Cân nhắc weighted kappa kèm quy tắc trọng số |
| Cho người gán nhãn xem đáp án của nhau rồi đo “đồng thuận độc lập” | Tạo ảnh hưởng lẫn nhau | Đo trên nhãn ban đầu trước phân xử |
| Kiểm tra chỉ những mục bất đồng | Bỏ sót lỗi mà hai người cùng mắc | Audit cả mẫu ngẫu nhiên trong nhóm đồng thuận |
| Lấy tỷ lệ lỗi trong mẫu nghi ngờ làm tỷ lệ lỗi toàn bộ | Chọn mẫu có thiên lệch | Thiết kế lấy mẫu xác suất và tính trọng số theo tầng |
| Tự động đổi nhãn theo dự đoán mô hình | Mô hình cũng có thể sai và bị overfit | Dùng mô hình để ưu tiên kiểm tra, không làm trọng tài cuối |
| Xóa hết mục mơ hồ mà không báo cáo | Tạo sai lệch vì loại các trường hợp khó | Ghi lý do thiếu thông tin, báo tỷ lệ loại và tác động |
| Ghi đè toàn bộ nhãn cũ sau phân xử | Mất lịch sử phục vụ đo và kiểm toán | Lưu nhãn ban đầu, nhãn phân xử, lý do và phiên bản |
| Sửa nhãn test để đạt chỉ số tốt hơn trong lúc tinh chỉnh | Test không còn độc lập | Tách quy trình làm sạch và đánh giá với quản trị nghiêm ngặt |
| Cho rằng đồng thuận cao chứng minh mô hình sẽ khái quát tốt | Nhãn có thể lệch, dữ liệu không đại diện | Đánh giá dữ liệu/mô hình ngoài mẫu theo thời gian và nhóm |

## 13. Bài tập thực hành

### Bài 1 — Ma trận đồng thuận

Hai người gán 100 phản hồi, có bảng:

| | B=1 | B=0 |
| --- | ---: | ---: |
| A=1 | 35 | 15 |
| A=0 | 5 | 45 |

Hãy tính `P_o`, `P_e`, Cohen's kappa và số trường hợp bất đồng theo từng hướng. Có thể kết luận người A đúng hơn B không?

### Bài 2 — Mất cân bằng lớp

Hai người đánh giá một mẫu khác: cùng gán 1 ở 1 mục, A=1/B=0 ở 4 mục, A=0/B=1 ở 4 mục, cùng gán 0 ở 91 mục.

1. Tính percent agreement và kappa.
2. Tính PPA cho lớp 1.
3. Giải thích tại sao nên xem PPA và ma trận thay vì chỉ báo 92% đồng thuận.

### Bài 3 — Chọn chỉ số

Chọn cách đánh giá phù hợp và lý giải:

1. Hai người gán ba nhãn **không có thứ tự**: lỗi giao diện, lỗi thanh toán, hỏi đáp.
2. Hai chuyên gia đánh giá mức độ **nhẹ/vừa/nặng**.
3. Năm người gán cùng bộ nhãn, mỗi mục có ba lượt đánh giá; không phải lúc nào cũng cùng ba người.
4. Mỗi mục có số lượt gán khác nhau và một số thiếu nhãn.
5. Hai người có thể chọn **nhiều chủ đề** cho mỗi phản hồi.

### Bài 4 — Tính tỷ lệ lỗi từ mẫu audit

Tập có 800 mục đồng thuận và 200 mục bất đồng. Lấy mẫu ngẫu nhiên riêng mỗi tầng:

- 20 mục từ tầng đồng thuận, có 2 nhãn ban đầu bị sửa sau audit.
- 80 mục từ tầng bất đồng, có 32 nhãn ban đầu bị sửa sau audit.

1. Tính tỷ lệ nhãn bị sửa thô trong **100 mục audit**.
2. Ước lượng tỷ lệ phải sửa trong **1.000 mục** theo trọng số tầng.
3. Vì sao không thể xem con số ước lượng là tỷ lệ lỗi chắc chắn chính xác của toàn tập?

### Bài 5 — Phân biệt lỗi nhãn với bất đồng

Một nhóm chỉ gửi **20 mục bất đồng** cho người kiểm tra và bỏ qua **80 mục đồng thuận**. Người kiểm tra phát hiện 8 nhãn chính thức cần sửa và kết luận tỷ lệ lỗi của tập 100 mục là `8/20=40\%`.

Chỉ ra ít nhất ba vấn đề trong kết luận. Thiết kế lại quy trình audit để có thể ước lượng tỷ lệ lỗi toàn tập.

### Bài 6 — Nhãn và đánh giá mô hình

Một mô hình phân loại “khẩn” dự đoán khác nhãn ở 120 phản hồi. Nhóm định đổi tất cả 120 nhãn theo dự đoán mô hình, huấn luyện lại, rồi đánh giá bằng chính tập đã dùng để quyết định đổi nhãn.

1. Những rủi ro học máy và quản trị dữ liệu là gì?
2. Đề xuất một luồng làm việc để phát hiện **nhãn sai thực sự**.
3. Nên lưu thông tin gì để so sánh chất lượng mô hình trước và sau sửa nhãn?

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1.** `P_o=(35+45)/100=0{,}80`. Tỷ lệ A chọn 1 là 0,50, B chọn 1 là 0,40; `P_e=0{,}50\cdot0{,}40+0{,}50\cdot0{,}60=0{,}50`. `\kappa=(0{,}8-0{,}5)/(1-0{,}5)=0{,}60`. Có 15 trường hợp A=1/B=0 và 5 trường hợp A=0/B=1. **Không thể kết luận ai đúng hơn** vì chưa có nhãn tham chiếu độc lập.

**Bài 2.** `P_o=0{,}92`, `P_e=0{,}05^2+0{,}95^2=0{,}905`, `\kappa\approx0{,}158`. `PPA=2/(2+4+4)=0{,}20`; lớp khẩn hiếm nhưng cực kỳ quan trọng và hai người gần như không thống nhất ở lớp này.

**Bài 3.** (1) Ma trận ba lớp, percent agreement và Cohen's kappa. (2) Weighted kappa, nêu trọng số. (3) Fleiss' kappa cho thiết kế số lượt mỗi mục cố định. (4) Krippendorff's alpha nếu dữ liệu đủ điều kiện. (5) Exact-set agreement và mức trùng tập nhãn như Jaccard, có thể thêm kappa cho từng chủ đề.

**Bài 4.** (1) `(2+32)/(20+80)=34\%`. (2) `0{,}8(2/20)+0{,}2(32/80)=16\%`. (3) Đó là ước lượng mẫu, có bất định vì chỉ audit một phần và phụ thuộc độ đáng tin của nhãn xác minh; còn cần thiết kế và khoảng tin cậy.

**Bài 5.** Mẫu chỉ gồm ca bất đồng nên không đại diện, không biết lỗi trong 80 mục đồng thuận, `8/20` chỉ là tỷ lệ trong hàng đợi đã chọn; “nhãn sai” còn cần tham chiếu đáng tin cậy. Nên lấy mẫu ngẫu nhiên từ cả nhóm đồng thuận và bất đồng, phân xử độc lập, sau đó ước lượng có trọng số theo kích thước nhóm và báo bất định.

**Bài 6.** Mô hình có thể sai, nhãn sửa tự động có thể khuếch đại thiên lệch/confirmation bias, và dùng cùng dữ liệu vừa chỉnh để đánh giá làm rò rỉ thông tin. Nên ưu tiên ca nghi ngờ bằng dự đoán ngoài mẫu, audit độc lập dựa trên nội dung gốc và hướng dẫn, lưu nhãn cũ/mới/lý do/phiên bản, rồi đo trên tập đánh giá độc lập với quy tắc sử dụng đã chốt.

</details>

## Tổng kết

- **Đồng thuận giữa người gán nhãn** mô tả tính nhất quán của quá trình tạo dữ liệu; **độ đúng của nhãn** cần cơ sở tham chiếu độc lập và không suy ra trực tiếp từ đồng thuận.
- **Percent agreement** dễ hiểu nhưng có thể cao khi một lớp phổ biến. **Cohen's kappa** điều chỉnh theo đồng thuận kỳ vọng từ phân bố nhãn của hai người; cần xem ma trận, kappa và chỉ số theo lớp cùng nhau.
- Với **nhiều người, nhãn thứ bậc, đa nhãn hoặc dữ liệu thiếu**, phải chọn thước đo phù hợp và công bố các giả định về thang đo, số lượt gán và cách xử lý dữ liệu.
- **Audit nhãn sai** cần kiểm tra cả ví dụ bất đồng lẫn ví dụ đồng thuận, có người phân xử, bằng chứng, lịch sử phiên bản và cách lấy mẫu có thể suy rộng. Nếu lấy nhiều ca nghi ngờ hơn tỷ lệ thật trong dữ liệu, phải **dùng trọng số theo thiết kế mẫu** để ước lượng tỷ lệ lỗi chung.
- Sửa nhãn chỉ thực sự hữu ích khi còn kiểm soát được **rò rỉ dữ liệu, thiên lệch xác nhận và đánh giá ngoài mẫu**. Chất lượng nhãn cuối cùng phải được kiểm chứng qua cả quy trình gán nhãn lẫn tác động tới chất lượng mô hình.

Khi triển khai một hệ thống AI, hãy coi hướng dẫn gán nhãn, thống kê đồng thuận, bằng chứng phân xử và báo cáo audit là **những thành phần có phiên bản và kiểm toán được**. Làm tốt các bước này giúp mô hình học từ dữ liệu đáng tin cậy hơn và giúp phân tích lỗi có cơ sở thay vì đổ mọi vấn đề cho thuật toán.
