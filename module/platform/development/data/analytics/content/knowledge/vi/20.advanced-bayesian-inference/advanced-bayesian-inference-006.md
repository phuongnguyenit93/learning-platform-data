# Tính xác suất đạt ngưỡng có ý nghĩa kinh doanh

> **Chương:** Suy luận Bayes nâng cao  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** chuyển điều kiện triển khai thành ngưỡng tác động có ý nghĩa kinh doanh, tính xác suất hậu nghiệm rằng tác động đạt ngưỡng, phân biệt xác suất “tốt hơn 0” với “đủ tốt để triển khai”, so sánh quy tắc xác suất với kỳ vọng lợi ích, kiểm tra độ nhạy prior và diễn giải giới hạn của dữ liệu thử nghiệm.

## 1. “Có tốt hơn” và “có đáng triển khai” là hai câu hỏi khác nhau

Một ứng dụng thử **giao diện B** so với **giao diện A**. A có tỷ lệ chuyển đổi quan sát 10%, B có tỷ lệ quan sát 15%. Chỉ nhìn chênh lệch **+5 điểm phần trăm**, người quản lý có thể muốn triển khai B cho toàn bộ người dùng.

Tuy nhiên triển khai cần thêm chi phí thiết kế, vận hành và hỗ trợ. Một mức tăng rất nhỏ có thể **có xác suất lớn hơn 0**, nhưng **không đủ bù chi phí**. Ngược lại, một phương án có lợi nhuận kỳ vọng dương vẫn có thể chứa rủi ro không đạt yêu cầu mà doanh nghiệp chưa sẵn lòng chấp nhận.

Ba đại lượng cần phân biệt:

1. **Xác suất tốt hơn:** `P(p_B-p_A>0\mid D)` — với dữ liệu `D` đã quan sát, xác suất hậu nghiệm B có tỷ lệ chuyển đổi thật cao hơn A.
2. **Xác suất đạt ngưỡng:** `P(p_B-p_A\ge\delta_{\text{business}}\mid D)` — xác suất mức tăng **ít nhất bằng** ngưỡng có ý nghĩa kinh doanh đã định trước.
3. **Kỳ vọng lợi ích ròng:** `E[G\mid D]` — giá trị trung bình hậu nghiệm của lợi ích ròng theo một mô hình kinh tế xác định.

Một kết luận có căn cứ phải nêu **ngưỡng xuất phát từ đâu**, **mô hình hậu nghiệm dựa trên giả định nào** và **quy tắc ra quyết định đã được chốt như thế nào**. Không lấy xác suất tốt hơn 0 thay cho xác suất đủ bù chi phí.

## 2. Định nghĩa KPI, đại lượng cần ước lượng và ngưỡng kinh doanh

Trong bài, mỗi người dùng đủ điều kiện được phân ngẫu nhiên vào **đúng một** giao diện A hoặc B. Một người được tính **một lần**, và `converted=1` nếu hoàn thành giao dịch trong cửa sổ theo dõi đã định; ngược lại bằng 0. Ta giả định dữ liệu đủ thời gian chốt kết quả, không có bản ghi trùng, và quy tắc ghi nhận chuyển đổi giống nhau ở hai nhóm.

Gọi:

- `p_A` = xác suất chuyển đổi thật của một người thuộc tổng thể mục tiêu khi sử dụng A;
- `p_B` = xác suất chuyển đổi thật tương ứng khi sử dụng B;
- `\Delta=p_B-p_A` = **chênh lệch tuyệt đối** tỷ lệ chuyển đổi. Ví dụ `\Delta=0,03` tương ứng **+3 điểm phần trăm (pp)**, không phải “tăng 3% tương đối”;
- `D` = số người và số người chuyển đổi trong thử nghiệm;
- `\delta_{\text{business}}` = ngưỡng cải thiện đủ ý nghĩa kinh doanh.

### 2.1. Chuyển bài toán tiền thành ngưỡng tỷ lệ

**Giả định kinh tế riêng của ví dụ học tập** khi cân nhắc triển khai B thay A cho một tháng tương lai:

| Tham số | Ký hiệu | Giá trị giả định |
|:--|:--|--:|
| Số người dùng đủ điều kiện mỗi tháng | `N_{\text{future}}` | **100.000 người** |
| Biên đóng góp **tăng thêm trên một lượt chuyển đổi**, sau chi phí biến đổi đã quy định | `M` | **50.000 VND/chuyển đổi** |
| Chi phí triển khai/vận hành B tăng thêm so với A trong tháng | `C` | **150.000.000 VND** |

Ta giả sử **không có thay đổi nào khác** về cấu trúc người dùng, giá trị chuyển đổi, công suất, tỷ lệ hoàn tiền hoặc tính ổn định của kết quả khi mở rộng. Đây là giả định để minh họa phép chuyển đổi ngưỡng, không phải cam kết thực tế.

Lợi ích ròng **kỳ vọng có điều kiện trên hai tỷ lệ chuyển đổi**:

\[
G(p_A,p_B)=N_{\text{future}}\times M\times(p_B-p_A)-C.
\]

Để `G\ge0`, cần:

\[
\Delta\ge\delta_{\text{business}}
=\frac{C}{N_{\text{future}}M}.
\]

Thay số:

```text
N × M = 100.000 × 50.000 = 5.000.000.000 VND
trên mỗi 1,00 đơn vị thay đổi xác suất chuyển đổi.

Ngưỡng hòa vốn = 150.000.000 / 5.000.000.000
               = 0,03
               = 3 điểm phần trăm.

Nếu tăng 3 pp trên 100.000 người:
  thêm 100.000 × 0,03 = 3.000 chuyển đổi kỳ vọng;
  biên đóng góp thêm = 3.000 × 50.000 = 150 triệu VND;
  vừa đủ bù 150 triệu VND chi phí tăng thêm.
```

**Câu hỏi chính của bài:** Với kết quả thử nghiệm, xác suất hậu nghiệm rằng `\Delta\ge0,03` là bao nhiêu?

**Quan trọng:** `P(G(p_A,p_B)\ge0\mid D)` ở đây là xác suất **lợi ích kỳ vọng có điều kiện theo tỷ lệ chuyển đổi** không âm. Nó **không đồng nhất** với xác suất lợi nhuận **thực hiện trong tháng tương lai** không âm, vì doanh số thực còn dao động ngẫu nhiên và các tham số `N,M,C` cũng có thể không chắc chắn. Muốn dự báo tiền thực cần mô hình hậu nghiệm dự báo riêng.

## 3. Mô hình Beta–Binomial cho A/B

**Dữ liệu thử nghiệm giả định**, độc lập hoàn toàn với các bài khác:

| Giao diện | Người dùng `n` | Chuyển đổi `x` | Không chuyển đổi | Tỷ lệ mẫu |
|:--|--:|--:|--:|--:|
| A | **200** | **20** | **180** | **10,00%** |
| B | **200** | **30** | **170** | **15,00%** |
| **Tổng** | **400** | **50** | **350** | **12,50%** toàn mẫu |

Chênh lệch **quan sát được** là `30/200-20/200=0,05`, tức **+5 pp**. Đây là thống kê mẫu, **không** phải xác suất chắc chắn rằng `\Delta=0,05` trong tổng thể.

### 3.1. Likelihood và prior

Giả định có điều kiện trên xác suất `p_A,p_B`, số chuyển đổi tuân theo phân bố nhị thức:

\[
X_A\mid p_A\sim\mathrm{Binomial}(200,p_A),
\qquad
X_B\mid p_B\sim\mathrm{Binomial}(200,p_B).
\]

Giả sử hai nhóm được tạo và đo sao cho likelihood có thể nhân với nhau có điều kiện trên `p_A,p_B`; chưa có phụ thuộc theo hộ gia đình, người dùng lặp, cửa hàng, tài xế hoặc cùng cụm chưa được xử lý.

Chọn prior yếu, công bố trước phân tích:

\[
p_A\sim\mathrm{Beta}(1,1),\qquad
p_B\sim\mathrm{Beta}(1,1),
\]

và giả định hai prior **độc lập**. `Beta(1,1)` là phân bố đều trên (0,1), thuận tiện để minh họa, **không phải prior “hoàn toàn không mang thông tin”** trong mọi phép biến đổi tham số. Người phân tích phải kiểm tra liệu prior này có hợp lý với tỷ lệ chuyển đổi nghiệp vụ hay không.

Với `p\sim\mathrm{Beta}(a,b)` và `x` chuyển đổi từ `n` người, ta có tính chất liên hợp:

\[
p\mid x,n\sim\mathrm{Beta}(a+x,b+n-x).
\]

### 3.2. Hậu nghiệm của hai giao diện

| Giao diện | Prior | Dữ liệu | Hậu nghiệm | Trung bình hậu nghiệm |
|:--|:--|:--|:--|--:|
| A | Beta(1,1) | 20/200 | **Beta(21,181)** | `21/202≈10,396%` |
| B | Beta(1,1) | 30/200 | **Beta(31,171)** | `31/202≈15,347%` |

Từ tuyến tính của kỳ vọng:

\[
E(\Delta\mid D)
=E(p_B\mid D)-E(p_A\mid D)
=\frac{31-21}{202}
=\frac{10}{202}
\approx0,049505.
\]

Đó là **+4,9505 điểm phần trăm** theo trung bình hậu nghiệm, không đúng bằng +5 pp của tỷ lệ mẫu vì prior có tác dụng điều chỉnh nhỏ.

**Kiểm tra độc lập mô hình:** công thức Beta–Binomial này giả định biến kết quả nhị phân được định nghĩa đúng và người dùng trong từng nhóm có tính trao đổi phù hợp. Nếu phân nhóm không ngẫu nhiên, dữ liệu chỉ cho **quan hệ có điều kiện theo mô hình**, chưa tự khẳng định tác động nhân quả của giao diện. Nếu đơn vị phân bổ là cửa hàng/địa bàn, mô hình cần xử lý **cấu trúc cụm**.

## 4. Tính xác suất hậu nghiệm đạt ngưỡng bằng cách nào?

Khác với việc chỉ lấy trung bình hậu nghiệm `E(\Delta\mid D)`, ta muốn tích phân trên **toàn bộ phân bố chung** của `p_A,p_B`:

\[
P(\Delta\ge\delta\mid D)
=P(p_B-p_A\ge\delta\mid D).
\]

Với giả định hai hậu nghiệm độc lập trong mô hình ở mục 3, có thể viết thành tích phân một chiều:

\[
P(\Delta\ge\delta\mid D)=
\int_{0}^{1-\delta}
f_A(a\mid D)\,[1-F_B(a+\delta\mid D)]\,da,
\]

với `0\le\delta\le1`, `f_A` là mật độ hậu nghiệm của `p_A` và `F_B` là hàm phân phối tích lũy hậu nghiệm của `p_B`.

**Trực giác:** xét một giá trị khả dĩ `a` của tỷ lệ A; để B vượt A ít nhất `\delta`, tỷ lệ B phải lớn hơn hoặc bằng `a+\delta`. Lấy xác suất B đạt điều kiện đó và **trung bình theo mọi giá trị khả dĩ của A**.

Trong bài thực hành, cách đơn giản hơn là **Monte Carlo hậu nghiệm**:

1. Rút nhiều giá trị `p_A^{(s)}` từ Beta(21,181).
2. Rút đồng thời `p_B^{(s)}` từ Beta(31,171), với giả định độc lập đã nói.
3. Tính `\Delta^{(s)}=p_B^{(s)}-p_A^{(s)}`.
4. Đếm tỷ lệ lượt có `\Delta^{(s)}>0` và lượt có `\Delta^{(s)}\ge0,03`.

Với nhiều lượt đủ lớn, các tỷ lệ đó xấp xỉ xác suất hậu nghiệm tương ứng. **Không** chỉ so hai trung bình hậu nghiệm với ngưỡng; điều đó bỏ qua độ bất định của `\Delta`.

### 4.1. Kết quả của bộ dữ liệu giả định

Các giá trị dưới đây là **xấp xỉ từ tích phân của mô hình Beta–Binomial đã khai báo**; mã ở mục 7 giúp người học tự đối chiếu bằng mô phỏng:

| Đại lượng | Giá trị xấp xỉ | Diễn giải |
|:--|--:|:--|
| Chênh lệch quan sát B − A | **+5,00 pp** | Thống kê của mẫu 400 người. |
| Trung bình hậu nghiệm của `\Delta` | **+4,95 pp** | Kỳ vọng chênh lệch theo mô hình/prior. |
| **`P(\Delta>0\mid D)`** | **93,33%** | Xác suất B có tỷ lệ thật cao hơn A. |
| **`P(\Delta\ge3\text{ pp}\mid D)`** | **72,23%** | Xác suất đạt mức cải thiện đủ bù chi phí giả định. |
| `P(\Delta\le0\mid D)` | **6,67%** | Xác suất B không tốt hơn A theo tỷ lệ chuyển đổi. |
| `P(\Delta<3\text{ pp}\mid D)` | **27,77%** | Xác suất **không đạt ngưỡng kinh doanh**, gồm cả cải thiện nhỏ nhưng chưa hòa vốn. |
| Khoảng có xác suất hậu nghiệm 95% **hai phía, hai đuôi bằng nhau** của `\Delta` | **[−1,53; +11,50] pp** | Khoảng khả dĩ của chênh lệch trong mô hình; chứa cả 0 và +3 pp. |

**Đọc đúng kết quả:** 93,33% là **cao hơn A theo tỷ lệ chuyển đổi**, nhưng chỉ 72,23% là **đủ tăng 3 pp** để hòa vốn theo các giả định kinh tế. Hai phần trăm không mâu thuẫn: tồn tại một lượng xác suất ở khoảng `0<\Delta<0,03` — B tốt hơn một chút nhưng **chưa đủ tốt**.

Khoảng tin cậy Bayes thường được gọi là **khoảng khả tín (*credible interval*)**. Cách diễn giải Bayes có điều kiện trên dữ liệu, prior và mô hình: phân bố hậu nghiệm gán khoảng 95% xác suất cho `\Delta` nằm trong khoảng nêu trên. **Không** đồng nhất trực tiếp với khoảng tin cậy tần suất học 95%; mỗi loại có cách xây dựng và giả định riêng.

**Ngưỡng kinh doanh phải được chốt trước khi nhìn các xác suất.** Không được thử nhiều giá trị `\delta` rồi chỉ công bố ngưỡng tạo ra câu chuyện triển khai mong muốn.

## 5. Từ xác suất đạt ngưỡng đến quyết định

### 5.1. Quy tắc xác suất rủi ro đã chốt trước

Giả sử trước thử nghiệm, chủ dự án đặt quy tắc nội bộ:

> Chỉ đề xuất triển khai B nếu `P(\Delta\ge3\text{ pp}\mid D)\ge95\%`, đồng thời các chỉ số an toàn và chất lượng dữ liệu đều đạt yêu cầu.

Trong bộ dữ liệu mẫu:

```text
Xác suất hậu nghiệm đạt ngưỡng = 72,23%.
Mức yêu cầu đã chốt         = 95,00%.

72,23% < 95,00% → chưa đủ điều kiện triển khai theo quy tắc này.
```

**Kết luận phù hợp:** “Có tín hiệu B cải thiện chuyển đổi, nhưng bằng chứng hiện tại **chưa đạt mức chắc chắn đã yêu cầu** về lợi ích đủ hòa vốn. Có thể tiếp tục thu thập dữ liệu, kiểm tra độ nhạy prior, chi phí và chỉ số an toàn trước khi quyết định.”

Không nói “B vô hiệu quả”, bởi `P(\Delta>0\mid D)≈93,33\%` trong cùng mô hình.

**Lưu ý:** mức 95% ở đây là **ngưỡng quyết định do doanh nghiệp đặt**, không phải một hằng số bắt buộc của Bayes; nó **không tự bảo đảm** tỷ lệ dương tính giả 5% của một quy trình liên tục quan sát hoặc của hàng trăm thử nghiệm. Nếu cần cam kết rủi ro vận hành về dài hạn, hãy kiểm tra quy tắc bằng mô phỏng, nghiên cứu A/A và đánh giá thiết kế.

### 5.2. Kỳ vọng lợi nhuận ròng có thể dương dù chưa đạt ngưỡng xác suất

Từ công thức `G=N M\Delta-C` ở mục 2:

\[
E(G\mid D)=N M E(\Delta\mid D)-C.
\]

```text
Doanh thu biên tăng thêm theo kỳ vọng mô hình:
  100.000 × 50.000 × (10/202)
  ≈ 247.524.752 VND/tháng.

Trừ chi phí tăng thêm:
  247.524.752 − 150.000.000
  ≈ +97.524.752 VND/tháng.
```

Giá trị kỳ vọng ròng **+97,5 triệu VND/tháng** là **dương** theo mô hình, trong khi `P(G\ge0\mid D)≈72,23\%` **chưa đạt 95%**. Không có mâu thuẫn: **kỳ vọng lợi ích** và **xác suất vượt ngưỡng** trả lời các câu hỏi khác nhau, phản ánh các lựa chọn khác nhau về rủi ro.

- Tổ chức **trung lập với rủi ro** và chỉ có hai lựa chọn đơn giản có thể quan tâm tới **lợi ích kỳ vọng**.
- Tổ chức có chi phí thất bại rất lớn, hạn chế ngân sách, tổn hại uy tín hoặc chi phí khó đảo ngược có thể ưu tiên **xác suất thành công, mức lỗ ở đuôi phân bố hoặc expected regret**.
- Nếu tổ chức có thể **chạy thử quy mô nhỏ thêm**, lựa chọn tiếp tục học hỏi có **giá trị thông tin** riêng; không phải chỉ có “triển khai toàn bộ” hoặc “hủy B”.

**Đừng trình bày 97,5 triệu VND là lợi nhuận đã xảy ra.** Đây là kỳ vọng được tính **từ prior, dữ liệu thử nghiệm và các giả định về lượng người, biên đóng góp và chi phí**. Nếu chuyển đổi tăng làm giảm giá trị đơn, tăng hoàn tiền, nghẽn vận hành hoặc thay đổi thành phần người dùng, mô hình tài chính phải được cập nhật.

### 5.3. Kỳ vọng và rủi ro dưới cách nhìn Bayes

Ví dụ một lựa chọn có thể được ra quyết định bằng **tổn thất kỳ vọng**:

\[
a^\star=\arg\max_a E[U(a,\theta)\mid D],
\]

trong đó `a` là hành động (giữ A, triển khai B, thử thêm), `\theta` chứa tham số chưa biết, và `U` là lợi ích hay tiện ích. Khi chi phí thất bại lớn hơn phần lãi tương ứng, có thể dùng hàm tiện ích phi tuyến thay vì chỉ lợi nhuận kỳ vọng.

Với hai hành động đơn giản **giữ A** (lợi ích tăng thêm quy ước bằng 0) và **triển khai B** (lợi ích tăng thêm `G`), **trung lập rủi ro** dẫn tới chọn B khi `E(G\mid D)>0`. Quy tắc yêu cầu `P(G\ge0\mid D)\ge95\%` là **một chính sách thận trọng khác**. Phải lựa chọn rõ ràng, không suy rằng một chính sách **suy ra toán học** từ chính sách kia.

## 6. Độ nhạy với prior và giả định mô hình

Kết quả Bayes phải ghi **prior** và có kiểm tra độ nhạy; cùng dữ liệu có thể dẫn tới xác suất hậu nghiệm khác nếu thông tin ban đầu khác.

### 6.1. Prior mạnh hơn quanh tỷ lệ chuyển đổi 10%

Giả sử một kịch bản **khác** có prior độc lập cho cả A và B:

\[
p_A,p_B\sim\mathrm{Beta}(10,90).
\]

Mỗi prior có trung bình `10/(10+90)=10%` và tổng tham số 100, thể hiện mức độ tập trung **mạnh hơn** prior Beta(1,1). Đây chỉ là **kịch bản độ nhạy**, không tự tuyên bố doanh nghiệp thực sự có dữ liệu lịch sử hỗ trợ prior này.

Với **cùng** dữ liệu 20/200 và 30/200:

| Giao diện | Posterior với Beta(10,90) | Trung bình hậu nghiệm |
|:--|:--|--:|
| A | **Beta(30,270)** | **10,00%** |
| B | **Beta(40,260)** | **13,33%** |

Kết quả tích phân xấp xỉ của kịch bản này:

| Chỉ số | Prior Beta(1,1) hai nhóm | Prior Beta(10,90) hai nhóm |
|:--|--:|--:|
| `E(\Delta\mid D)` | **+4,95 pp** | **+3,33 pp** |
| `P(\Delta>0\mid D)` | **93,33%** | **89,99%** |
| `P(\Delta\ge3\text{ pp}\mid D)` | **72,23%** | **55,00%** |
| `E(G\mid D)` với chi phí/khối lượng giữ nguyên | **+97,5 triệu VND** | **+16,7 triệu VND** |

**Bài học:** câu “xác suất đủ bù chi phí là 72,23%” **không có nghĩa đó là thuộc tính thuần túy của dữ liệu**. Nó là kết quả **có điều kiện trên prior và likelihood**. Nếu prior mạnh không có cơ sở nghiệp vụ, việc dùng nó chỉ để đưa xác suất qua ngưỡng là không phù hợp.

Độ nhạy cần kiểm tra thêm cả **cấu trúc mô hình**: nếu một số khách có nhiều phiên, nếu phân bổ theo cụm, nếu các phân khúc khác nhau hoặc nếu dữ liệu đến muộn, Beta–Binomial đơn giản có thể đánh giá thiếu độ bất định. Khi cần, cân nhắc mô hình phân cấp (*hierarchical*) hoặc mô hình chuyển đổi có biến giải thích và hiệu ứng nhóm, nhưng phải định nghĩa rõ estimand.

### 6.2. Ngưỡng kinh doanh cũng có bất định

Ngưỡng `3\text{ pp}` được suy ra từ `N=100.000`, `M=50.000` và `C=150` triệu VND. Nếu chi phí thực cao hơn, hoặc biên đóng góp trên mỗi chuyển đổi thấp hơn, **ngưỡng hòa vốn tăng**. Nếu quy mô người dùng tương lai nhỏ hơn, ngưỡng cũng tăng.

Đối với `N,M,C` còn bất định, nên mô hình hóa chúng bằng các phân bố hoặc các kịch bản có căn cứ; ở mỗi lượt mô phỏng tính:

\[
\delta^{(s)}=\frac{C^{(s)}}{N^{(s)}M^{(s)}},
\qquad
G^{(s)}=N^{(s)}M^{(s)}\Delta^{(s)}-C^{(s)}.
\]

Sau đó lấy tỷ lệ lượt có `G^{(s)}\ge0`. Không được thay tất cả biến ngẫu nhiên bằng giá trị trung bình rồi khẳng định xác suất đạt được từ đó luôn chính xác; đặc biệt khi các biến có tương quan, rủi ro đuôi có thể thay đổi.

### 6.3. Xác suất hậu nghiệm và dự báo kết quả thực tế

Trong bài, `P(\Delta\ge0,03\mid D)` đo **độ bất định về hiệu ứng tỷ lệ thật**, còn một dự báo doanh thu tháng tới cần tính thêm **dao động của số chuyển đổi tương lai**. Trong mô hình Beta–Binomial, khi biết `p_B`, số chuyển đổi mới của B trong `N` người có thể mô phỏng `X^{\text{new}}_B\sim\mathrm{Binomial}(N,p_B)`, rồi lấy trung bình trên posterior `p_B`.

Muốn dự báo **chênh lệch doanh thu thực giữa B và thế giới giả định giữ A**, phải mô hình hóa cả kết quả A tương ứng cùng các giả định về đối tượng, đối chứng, ràng buộc công suất và tính ổn định của hiệu ứng. Không được xem hai thế giới cùng một người là hai kết quả đã quan sát đồng thời.

## 7. Python: tính xác suất và kiểm tra tích phân

Đoạn Python dưới đây dùng `numpy` và `scipy`, tạo đúng dữ liệu tổng hợp giả định và **tự tính** xác suất hậu nghiệm qua hai cách: Monte Carlo và tích phân số. Đây là **mã để người học tự chạy**, không phải tuyên bố đã thực thi mã trong quá trình biên soạn.

```python
import numpy as np
from scipy.stats import beta
from scipy.integrate import quad

# Một người = một kết quả nhị phân, hai nhóm thử nghiệm độc lập
# theo giả định sư phạm của bài.
n_a, x_a = 200, 20
n_b, x_b = 200, 30
assert 0 <= x_a <= n_a
assert 0 <= x_b <= n_b

# Prior Beta(1,1), cùng quy tắc ở hai nhóm.
prior_a = (1, 1)
prior_b = (1, 1)
post_a = (prior_a[0] + x_a, prior_a[1] + n_a - x_a)
post_b = (prior_b[0] + x_b, prior_b[1] + n_b - x_b)
assert post_a == (21, 181)
assert post_b == (31, 171)

mean_a = post_a[0] / sum(post_a)
mean_b = post_b[0] / sum(post_b)
mean_delta = mean_b - mean_a
assert np.isclose(mean_delta, 10 / 202)

# Ngưỡng hòa vốn trên mỗi người dùng, quy đổi từ tiền.
future_users = 100_000
margin_per_conversion_vnd = 50_000
deployment_cost_vnd = 150_000_000
business_delta = deployment_cost_vnd / (
    future_users * margin_per_conversion_vnd
)
assert np.isclose(business_delta, 0.03)

# 1) Monte Carlo trên hậu nghiệm độc lập.
rng = np.random.default_rng(2026)
draws = 300_000
p_a = rng.beta(*post_a, size=draws)
p_b = rng.beta(*post_b, size=draws)
delta = p_b - p_a

prob_positive_mc = float(np.mean(delta > 0))
prob_business_mc = float(np.mean(delta >= business_delta))
credible_95 = np.quantile(delta, [0.025, 0.975])
assert abs(prob_positive_mc - 0.9333) < 0.01
assert abs(prob_business_mc - 0.7223) < 0.01
assert credible_95[0] < 0 < business_delta < credible_95[1]

# 2) Tích phân một chiều, không có sai số Monte Carlo.
def probability_delta_at_least(threshold, params_a, params_b):
    if threshold < 0 or threshold >= 1:
        raise ValueError("Ví dụ chỉ nhận ngưỡng trong [0, 1).")
    a1, b1 = params_a
    a2, b2 = params_b

    def integrand(p_a_value):
        # P(p_B >= p_A+threshold) = survival function của Beta B
        return (
            beta.pdf(p_a_value, a1, b1)
            * beta.sf(p_a_value + threshold, a2, b2)
        )

    answer, numerical_error = quad(
        integrand, 0, 1 - threshold,
        epsabs=1e-10, epsrel=1e-9
    )
    return answer

prob_positive_exact = probability_delta_at_least(
    0.0, post_a, post_b
)
prob_business_exact = probability_delta_at_least(
    business_delta, post_a, post_b
)
assert abs(prob_positive_exact - 0.9333053) < 1e-5
assert abs(prob_business_exact - 0.7223054) < 1e-5
assert abs(prob_business_mc - prob_business_exact) < 0.01

# 3) Kỳ vọng lợi ích ròng, không phải doanh thu đã thực hiện.
expected_net_vnd = (
    future_users * margin_per_conversion_vnd * mean_delta
    - deployment_cost_vnd
)
assert np.isclose(expected_net_vnd, 97_524_752.47524755)

# 4) Kịch bản nhạy cảm: prior mạnh hơn quanh 10%.
strong_post_a = (10 + x_a, 90 + n_a - x_a)    # (30, 270)
strong_post_b = (10 + x_b, 90 + n_b - x_b)    # (40, 260)
strong_prob = probability_delta_at_least(
    business_delta, strong_post_a, strong_post_b
)
assert abs(strong_prob - 0.5499711) < 1e-5

print(f"Trung bình A: {mean_a:.4%}, B: {mean_b:.4%}")
print(f"Chênh trung bình hậu nghiệm: {mean_delta * 100:.2f} pp")
print(f"P(B>A) từ tích phân: {prob_positive_exact:.2%}")
print(f"P(chênh >= 3 pp): {prob_business_exact:.2%}")
print("Khoảng khả tín 95% của chênh (pp):", credible_95 * 100)
print(f"Lợi ích ròng kỳ vọng: {expected_net_vnd:,.0f} VND")
print(f"P(đạt 3 pp) với prior mạnh hơn: {strong_prob:.2%}")
```

**Vì sao nên có hai cách tính?**

- Monte Carlo giúp dễ mở rộng sang biểu thức kinh doanh phức tạp và lấy **phân bố chênh lệch**, nhưng có **sai số mô phỏng**. Tăng số lượt hoặc thay hạt giống có thể làm vài chữ số cuối thay đổi.
- Tích phân số cho sự kiện `p_B-p_A\ge\delta` là một phép **đối chiếu độc lập về cách tính xác suất** trong mô hình Beta hậu nghiệm độc lập. `beta.sf` (survival function) giúp tính phần đuôi ổn định hơn so với luôn lấy `1-\mathrm{cdf}` bằng phép trừ máy tính.
- Mã chỉ tính **xác suất theo mô hình đã khai báo**. Các phép `assert` kiểm tra số học và giả định đầu vào minh họa, **không chứng minh** kết quả có thể suy rộng sang mọi người dùng hoặc tác động nhân quả.

### 7.1. Ngưỡng tăng trưởng tương đối không bằng ngưỡng điểm phần trăm

Đôi khi người quản lý yêu cầu “B tăng ít nhất **20% tương đối** so với A”. Khi đó sự kiện là:

\[
\frac{p_B-p_A}{p_A}\ge0,20
\quad\Longleftrightarrow\quad p_B\ge1,20p_A.
\]

Đây **không giống** sự kiện `p_B-p_A\ge0,02`. Chúng chỉ trùng tại một số mức `p_A` nhất định, ví dụ khi `p_A=10\%`. Nhưng trong mô hình Bayes, `p_A` cũng **không chắc chắn**, nên không được thay bằng 10% cố định rồi áp cho tất cả lượt mô phỏng.

```python
# Tiếp nối các mảng posterior p_a, p_b đã tạo ở mục 7.
# Với Beta có hỗ trợ trên (0,1), p_a > 0 gần như chắc chắn;
# vẫn kiểm tra để không chia cho 0 do xử lý số.
assert np.all(p_a > 0)
relative_lift = (p_b - p_a) / p_a
prob_relative_20pct = np.mean(relative_lift >= 0.20)

# Đây là hai tiêu chí KHÁC NHAU:
prob_absolute_2pp = np.mean((p_b - p_a) >= 0.02)
print(f"P(tăng ít nhất 20% tương đối): {prob_relative_20pct:.2%}")
print(f"P(tăng ít nhất 2 pp tuyệt đối): {prob_absolute_2pp:.2%}")
```

Khi doanh thu gắn với **số lượt chuyển đổi tăng thêm** trên lượng người dùng cố định, ngưỡng **điểm phần trăm tuyệt đối** thường dễ quy đổi ra tiền hơn. Tuy nhiên nếu mục tiêu là tăng trưởng theo phần trăm từ một nền thay đổi theo phân khúc, cần dùng đúng **ngưỡng tương đối** và mô hình kinh tế tương ứng.

## 8. R: mô phỏng cùng xác suất hậu nghiệm

Đoạn R sau sử dụng **base R**, cùng bộ số liệu và prior Beta(1,1). Với một số lượt mô phỏng hữu hạn, kết quả sẽ gần giá trị tích phân; **không nhất thiết trùng hoàn toàn** với Python vì khác thuật toán sinh số ngẫu nhiên.

```r
set.seed(2026)
n_draws <- 300000L

# Posterior A = Beta(21,181), B = Beta(31,171).
p_a <- rbeta(n_draws, shape1 = 21, shape2 = 181)
p_b <- rbeta(n_draws, shape1 = 31, shape2 = 171)
delta <- p_b - p_a

future_users <- 100000
margin_vnd <- 50000
cost_vnd <- 150000000
business_delta <- cost_vnd / (future_users * margin_vnd)

p_b_better <- mean(delta > 0)
p_break_even <- mean(delta >= business_delta)
credible_95 <- quantile(delta, probs = c(0.025, 0.975))
mean_delta <- 31/202 - 21/202
expected_net <- future_users * margin_vnd * mean_delta - cost_vnd

stopifnot(
  abs(business_delta - 0.03) < 1e-12,
  abs(p_b_better - 0.9333) < 0.01,
  abs(p_break_even - 0.7223) < 0.01,
  credible_95[1] < 0,
  credible_95[2] > business_delta,
  abs(expected_net - 97524752.47524755) < 0.01
)

# Kịch bản độ nhạy prior Beta(10,90).
strong_a <- rbeta(n_draws, shape1 = 30, shape2 = 270)
strong_b <- rbeta(n_draws, shape1 = 40, shape2 = 260)
strong_p_business <- mean((strong_b - strong_a) >= business_delta)
stopifnot(abs(strong_p_business - 0.55) < 0.01)

cat("P(B tốt hơn A):", sprintf("%.2f%%", 100 * p_b_better), "\n")
cat("P(đạt ngưỡng 3 pp):", sprintf("%.2f%%", 100 * p_break_even), "\n")
cat("95% credible interval (pp):", 100 * credible_95, "\n")
cat("Expected net (VND):", expected_net, "\n")
cat("Ngưỡng 3 pp, prior mạnh hơn:",
    sprintf("%.2f%%", 100 * strong_p_business), "\n")
```

**Lưu ý về tính tái lập:** cùng số lượng `n`, số chuyển đổi `x`, prior và định nghĩa ngưỡng là chưa đủ nếu thay đổi cách xử lý dữ liệu, phân nhóm hoặc quãng thời gian theo dõi. Nên lưu **snapshot, phiên bản công thức tiền, phiên bản prior, seed, số lượt rút và môi trường thư viện**. Không gộp kết quả mô phỏng của các kịch bản prior khác nhau thành một xác suất duy nhất.

## 9. Khi dữ liệu thực không còn đơn giản như Beta–Binomial

### 9.1. Phân khúc và cấu trúc nhóm

Nếu thử nghiệm có nhiều phân khúc (khách mới, khách cũ, thiết bị, vùng), posterior tổng thể có thể che khác biệt đáng kể giữa nhóm. Phân tích cần phân biệt:

- **Mức tăng trung bình trên tổng thể đã định**, có trọng số theo cơ cấu khách hàng mục tiêu;
- **Mức tăng của từng phân khúc**, thường có ít dữ liệu hơn và độ bất định lớn hơn;
- **Giá trị biên đóng góp**, có thể khác theo phân khúc;
- **Rủi ro chỉ số an toàn**, ví dụ tỷ lệ lỗi hoặc hoàn tiền tăng ở một nhóm.

Với nhiều nhóm, mô hình Bayes **phân cấp** có thể chia sẻ thông tin theo giả định hợp lý và thực hiện *partial pooling*. Nhưng không có bảo đảm rằng một câu lệnh “Bayesian” tự động loại hết rủi ro do lựa chọn phân khúc sau khi nhìn kết quả. Nếu tìm hàng chục nhóm rồi chỉ công bố nhóm có xác suất cao nhất, cần quản lý **selection, multiplicity, prior và tính lặp lại**.

### 9.2. Phân bổ ngẫu nhiên và nhân quả

Trong thử nghiệm A/B ngẫu nhiên, để coi `\Delta=p_B-p_A` là tác động chuyển đổi của giao diện trên tổng thể mục tiêu, cần:

1. Phân nhóm được thực thi đúng, tỷ lệ phân bổ và khóa người dùng được đối soát.
2. Kết quả đo cùng cửa sổ theo dõi, không có sai lệch ghi nhận theo arm.
3. Không có can thiệp giữa người dùng hoặc hiệu ứng lan truyền làm vi phạm mô hình đơn giản.
4. Không loại người sau phân bổ theo một biến chịu ảnh hưởng từ phương án mà không có kế hoạch estimand thích hợp.
5. Tổng thể rollout tương đồng hợp lý với tổng thể thử nghiệm hoặc có mô hình vận chuyển hiệu ứng.

**Bayes không thay thế thiết kế thực nghiệm tốt.** Một xác suất hậu nghiệm tính từ dữ liệu có selection bias vẫn có thể rất cao nhưng không đại diện cho tác động nhân quả.

### 9.3. Xem dữ liệu nhiều lần và quy tắc dừng

Về lý thuyết, một số suy luận hậu nghiệm Bayes với prior và likelihood được chốt có thể diễn giải theo nguyên lý likelihood khi dừng dựa trên quy tắc thích hợp. Nhưng **quyết định triển khai tự động khi xác suất vượt 95% sau bất cứ lần kiểm tra nào** không đồng nghĩa bảo đảm tỷ lệ báo động giả 5% hoặc rủi ro dài hạn theo cách nghĩ tần suất học.

Đối với thử nghiệm vận hành, cần chốt:

- Mốc quan sát và quãng thời gian chuyển đổi hoàn tất;
- Cách xử lý việc xem dữ liệu nhiều lần hoặc dừng sớm;
- Quy tắc lợi ích và chỉ số an toàn;
- Cách hiệu chỉnh/đánh giá hiệu năng chính sách bằng **mô phỏng, A/A test hoặc dữ liệu lịch sử phù hợp**, không chỉ xem một posterior ở thời điểm đạt ngưỡng.

### 9.4. Prior cần được bảo vệ khỏi việc chọn theo kết quả

Prior nên phản ánh hiểu biết **có trước** về tỷ lệ nền, mức tăng thường gặp, khả năng khác biệt giữa phân khúc và độ bất định. Không nên chọn Beta(1,1), Beta(10,90) hoặc tham số bất kỳ **sau khi xem kết quả** chỉ vì nó đưa `P(\Delta\ge\delta)` vượt mức triển khai.

Khi có prior từ thử nghiệm lịch sử, cần kiểm tra **mức tương đồng quần thể, thời gian, giao diện và cách đo**, tránh nhân đôi dữ liệu lịch sử đã có trong likelihood mới. Có thể thực hiện **prior predictive checks** và độ nhạy với nhiều prior có cơ sở để trình bày trung thực mức phụ thuộc vào giả định.

## 10. Sai lầm thường gặp khi báo xác suất đạt ngưỡng

| Sai lầm | Hậu quả | Cách khắc phục |
|:--|:--|:--|
| Chỉ báo `P(B>A)`, không xét chi phí | Có thể khuyến nghị triển khai khi tác động dương quá nhỏ để hòa vốn. | Quy đổi chi phí thành `\delta_{\text{business}}`, báo cả hai xác suất. |
| Dùng ngưỡng “3%” không rõ tuyệt đối hay tương đối | Nhầm 3 pp với tăng trưởng 3% từ tỷ lệ nền. | Viết rõ `p_B-p_A\ge0,03` hoặc `p_B/p_A\ge1,03`. |
| So chênh lệch **trung bình posterior** với ngưỡng rồi kết luận xác suất bằng 100% | Bỏ qua độ bất định và phần phân bố dưới ngưỡng. | Tính `P(\Delta\ge\delta\mid D)` từ **toàn phân bố hậu nghiệm**. |
| Gọi `P(\Delta\ge\delta)` là xác suất tháng tới chắc chắn có lãi | Quên biến thiên doanh số thực, biên, lưu lượng, chi phí. | Tách **lợi ích kỳ vọng có điều kiện** khỏi posterior predictive về tiền thực. |
| Nói credible interval = frequentist confidence interval | Diễn giải sai về xác suất và điều kiện mô hình. | Ghi loại khoảng, prior và cách diễn giải phù hợp. |
| Chọn prior sau khi thấy dữ liệu | Có thể thao túng xác suất hậu nghiệm và quyết định. | Ghi prior từ trước, kiểm tra độ nhạy và lý do chọn. |
| Bỏ qua phân nhóm, lỗi tracking hoặc dữ liệu đến muộn | Posterior rất “chắc chắn” về một estimand sai. | Đối soát ngẫu nhiên hóa, grain, cửa sổ và tính hoàn tất. |
| Chọn ngưỡng xác suất sau khi thấy kết quả | Quy tắc triển khai mất khả năng kiểm tra khách quan. | Chốt `q`, `\delta` và chỉ số an toàn trong kế hoạch. |
| Lấy nhiều người dùng lặp làm quan sát nhị thức độc lập | Ước lượng thiếu tương quan và độ bất định. | Điều chỉnh đơn vị phân bổ/cụm hoặc mô hình phân cấp phù hợp. |
| Xem `P>95\%` là “sai lầm chỉ 5%” trong mọi lần xem | Không xét dừng sớm, nhiều thử nghiệm, sự phụ thuộc và độ chuẩn của mô hình. | Kiểm tra hiệu năng quyết định bằng thiết kế và mô phỏng phù hợp. |
| Báo ROI mà không định nghĩa “biên lợi ích trên mỗi chuyển đổi” | Nhân doanh thu gộp thay vì biên thực tạo ảo giác lời. | Sử dụng biên đóng góp **tăng thêm**, xét hoàn tiền và chi phí biến đổi. |

## 11. Quy trình triển khai cho một phân tích DATA_ANALYTICS

1. **Chốt câu hỏi kinh doanh:** quyết định giữ A, triển khai B, tiếp tục thử hay lựa chọn khác; ngưỡng lợi ích có ý nghĩa và chi phí thất bại.
2. **Định nghĩa estimand và mẫu số:** người dùng đủ điều kiện, tỷ lệ chuyển đổi trong bao lâu, một người một kết quả hay nhiều phiên, tác động tuyệt đối hay tương đối.
3. **Chốt giả định mô hình/prior:** Beta–Binomial có hợp lý không, có phân cụm/phân khúc/covariate hay không, prior dựa vào bằng chứng gì?
4. **Đối soát dữ liệu:** số phân bổ theo arm, trùng ID, trạng thái chuyển đổi, người mất theo dõi, thời điểm chốt và sự khác biệt tracking.
5. **Quy đổi lợi ích sang ngưỡng:** `\delta=C/(NM)` khi đúng mô hình kinh tế đơn giản; với chi phí/phân khúc phức tạp, xây hàm lợi ích phù hợp.
6. **Tính posterior và độ bất định:** trung bình, khoảng khả tín, `P(\Delta>0)`, `P(\Delta\ge\delta)` và nếu cần xác suất bất lợi hoặc regret.
7. **Kiểm tra độ nhạy:** prior hợp lý khác, giả định doanh số/chi phí, biến thiên phân khúc, dữ liệu đến muộn và cấu trúc phụ thuộc.
8. **Đối chiếu quy tắc quyết định:** ngưỡng xác suất hoặc tiện ích kỳ vọng **đã chốt**, chỉ số an toàn và giới hạn ngân sách; không thay đổi mục tiêu sau khi thấy posterior.
9. **Báo phạm vi suy luận:** posterior là **có điều kiện trên dữ liệu/prior/mô hình**, không tự chứng minh nhân quả hoặc bảo đảm kỳ sau.
10. **Lưu toàn bộ khả năng tái lập:** snapshot, mã, tham số prior, ngưỡng chi phí, hạt giống và số mô phỏng, phiên bản mô hình, tiêu chí kiểm thử và kết quả nhạy cảm.

### Mẫu trình bày kết quả cho người ra quyết định

> Trong thử nghiệm giả định 200 người mỗi giao diện, B đạt 30/200 chuyển đổi so với A 20/200. Với prior Beta(1,1) độc lập và mô hình Beta–Binomial, xác suất hậu nghiệm B có tỷ lệ chuyển đổi thật cao hơn A khoảng **93,33%**, nhưng xác suất tăng ít nhất **3 điểm phần trăm** để bù chi phí vận hành giả định chỉ khoảng **72,23%**. Kỳ vọng lợi ích ròng theo mô hình khoảng **+97,5 triệu VND/tháng**; tuy nhiên quy tắc triển khai yêu cầu xác suất hòa vốn từ **95%** trở lên chưa được đáp ứng. Cần kiểm tra thêm tính đại diện, độ nhạy prior, chi phí và an toàn trước khi ra quyết định.

Đoạn tóm tắt này **không** khẳng định giao diện B đã tạo ra tiền thật hoặc khuyến nghị chắc chắn phải trì hoãn ở mọi doanh nghiệp: quyết định phụ thuộc cả **mô hình lợi ích, mức chấp nhận rủi ro và khả năng thu thập thêm thông tin**.

## 12. Bài tập tự kiểm tra

**Tình huống độc lập với ví dụ chính:** một đội phân tích thử giao diện A và B trên **100 người dùng mỗi nhóm**. Một người được ghi đúng một kết quả nhị phân trong cùng thời gian theo dõi.

| Giao diện | Người dùng | Người chuyển đổi |
|:--|--:|--:|
| A | **100** | **10** |
| B | **100** | **16** |

Giả sử prior độc lập `p_A,p_B\sim\mathrm{Beta}(1,1)`. Trong một tháng mở rộng B thay A, ước tính có **50.000 người dùng**, biên đóng góp tăng thêm trên một chuyển đổi là **40.000 VND**, chi phí triển khai tăng thêm là **80.000.000 VND**. Nhóm đã chốt quy tắc: chỉ triển khai nếu `P(\Delta\ge\delta_{\text{business}}\mid D)\ge90\%` và các chỉ số an toàn đạt.

**Hãy tự làm trước khi xem đáp án:**

1. Tính tỷ lệ chuyển đổi mẫu của A và B, chênh lệch **điểm phần trăm tuyệt đối**.
2. Viết phân bố hậu nghiệm Beta cho A/B; tính trung bình hậu nghiệm của mỗi nhóm và `E(\Delta\mid D)`.
3. Từ `N,M,C`, tính `\delta_{\text{business}}` theo điểm phần trăm. Giải thích đây là ngưỡng **hòa vốn** chứ không phải ấn định p-value.
4. Dùng mô phỏng Beta hoặc tích phân để ước lượng `P(\Delta>0\mid D)` và `P(\Delta\ge\delta_{\text{business}}\mid D)`. Xác suất nào cần so với điều kiện triển khai?
5. Tính `E(G\mid D)`; một kỳ vọng ròng dương có buộc nhóm triển khai theo quy tắc đã chốt không?
6. Nêu **ít nhất hai** giả định cần kiểm tra trước khi suy rộng kết quả thử nghiệm ra tháng triển khai.

### Đáp án tự đối chiếu

**1. Tỷ lệ quan sát:** A = `10/100=10%`; B = `16/100=16%`; chênh **+6 điểm phần trăm**.

**2. Hậu nghiệm:**

```text
p_A | D ~ Beta(1+10, 1+90) = Beta(11,91).
p_B | D ~ Beta(1+16, 1+84) = Beta(17,85).

E(p_A|D) = 11/102 ≈ 10,78%.
E(p_B|D) = 17/102 ≈ 16,67%.
E(Δ|D) = (17−11)/102 = 6/102 ≈ 5,88 pp.
```

**3. Ngưỡng hòa vốn:**

```text
N × M = 50.000 × 40.000 = 2.000.000.000 VND.
δ_business = 80.000.000 / 2.000.000.000
           = 0,04 = 4 điểm phần trăm.
```

**4. Xác suất hậu nghiệm (xấp xỉ theo tích phân Beta độc lập):**

- `P(\Delta>0\mid D)≈89,29\%`.
- `P(\Delta\ge0,04\mid D)≈65,32\%`.
- Quy tắc triển khai quan tâm **65,32%** so với **90%**, không phải chỉ xem xác suất B tốt hơn 0. Kết luận: **chưa đạt quy tắc triển khai đã chốt**.

**5. Kỳ vọng ròng:**

```text
E(G|D) = 50.000 × 40.000 × (6/102) − 80.000.000
       ≈ 117.647.059 − 80.000.000
       ≈ +37.647.059 VND/tháng.
```

Kỳ vọng dương không tự thay thế chính sách cần **xác suất đạt hòa vốn ≥90%**. Nó phản ánh **mục tiêu quyết định khác**.

**6. Ví dụ giả định cần kiểm tra:** kết quả thử nghiệm được phân bổ ngẫu nhiên và đo giống nhau ở A/B; mỗi người chỉ đếm một lần; cửa sổ chuyển đổi đã hoàn tất; người dùng tháng tới có cấu trúc và hành vi đủ tương đồng; số lượng 50.000 người, biên 40.000 VND và chi phí 80 triệu là các ước tính có cơ sở; không có rủi ro chi phí/hoàn tiền hoặc phân khúc bị che trong KPI tổng.

### Mã Python ngắn tự đối chiếu bài tập

```python
import numpy as np

rng = np.random.default_rng(2026)
n_draws = 400_000
pa = rng.beta(11, 91, n_draws)
pb = rng.beta(17, 85, n_draws)
delta = pb - pa

assert abs(np.mean(delta > 0) - 0.8929) < 0.01
assert abs(np.mean(delta >= 0.04) - 0.6532) < 0.01

expected_net = 50_000 * 40_000 * (6 / 102) - 80_000_000
assert abs(expected_net - 37_647_058.82352941) < 0.01

print(f"P(B>A)≈{np.mean(delta > 0):.2%}")
print(f"P(đạt ít nhất 4 pp)≈{np.mean(delta >= 0.04):.2%}")
print(f"E(lợi ích ròng)≈{expected_net:,.0f} VND")
```

## 13. Checklist trước khi ra quyết định dựa trên posterior

- [ ] Đã xác định **tổng thể, đơn vị phân tích, KPI, cửa sổ đo, ngẫu nhiên hóa và cách đối soát dữ liệu**.
- [ ] Đã định nghĩa rõ `\Delta` là **điểm phần trăm tuyệt đối** hay **tỷ lệ tương đối**; không tráo hai đơn vị.
- [ ] Đã ghi mô hình likelihood, prior, lý do chọn prior và **kiểm tra độ nhạy**.
- [ ] Đã chuyển chi phí/lợi ích thành **ngưỡng kinh doanh** có đơn vị, mẫu số và giả định hợp lệ.
- [ ] Đã báo **cả `P(\Delta>0)` và `P(\Delta\ge\delta)`**, không nhầm cải thiện nhỏ với đủ hòa vốn.
- [ ] Đã so xác suất với **quy tắc quyết định chốt trước**, phân biệt xác suất đạt ngưỡng với lợi ích kỳ vọng.
- [ ] Đã báo phân bố hoặc khoảng khả tín của tác động và **không diễn giải sai** thành bảo đảm kết quả tháng tới.
- [ ] Đã tách **lợi ích kỳ vọng có điều kiện** khỏi **lợi nhuận thực hiện ngẫu nhiên** trong dự báo.
- [ ] Đã kiểm tra chỉ số an toàn, phân khúc, hiệu ứng theo cụm và nguồn sai lệch đo lường.
- [ ] Nếu xem dữ liệu nhiều lần hoặc làm nhiều thử nghiệm, đã đánh giá hiệu năng chính sách dừng/triển khai và rủi ro ra quyết định.
- [ ] Đã lưu **snapshot, seed, giả định, mã và các kịch bản kinh tế** để tái chạy và kiểm toán.

**Ghi nhớ:** Suy luận Bayes cho phép trả lời trực tiếp câu hỏi **“Với dữ liệu và mô hình hiện có, xác suất hiệu ứng đạt ngưỡng kinh doanh là bao nhiêu?”**. Nhưng muốn biến con số đó thành khuyến nghị có căn cứ, phải **định nghĩa ngưỡng từ lợi ích/chi phí thực tế, phân biệt ngưỡng có lãi với chỉ cần tốt hơn 0, kiểm tra prior và chất lượng thử nghiệm, đồng thời chốt tiêu chí quyết định trước khi nhìn kết quả**. Đây là cầu nối giữa thống kê, mô hình hóa và quyết định trong DATA_ANALYTICS.
