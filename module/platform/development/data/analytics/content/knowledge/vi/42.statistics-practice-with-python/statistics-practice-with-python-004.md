# Ước lượng khoảng tin cậy bootstrap cho chênh lệch trung vị

## 1. Bài toán: hai quy trình có chênh lệch thời gian xử lý điển hình bao nhiêu?

Một nhóm vận hành dịch vụ cho thuê muốn so **thời gian từ lúc nhận yêu cầu hợp lệ tới khi có quyết định xử lý đầu tiên**, đơn vị **phút**. Quy trình **A** là quy trình đang dùng; **B** là quy trình thay thế được quan sát trên một tập yêu cầu khác. Thời gian **càng nhỏ càng tốt**.

Các quan sát thử nghiệm:

- **A:** 12, 14, 15, 17, 18, 20, 70 phút.
- **B:** 8, 9, 10, 11, 12, 13, 50 phút.

Cả hai nhóm đều có một giá trị rất cao, nên chỉ so trung bình có thể bỏ sót câu chuyện **mức thời gian điển hình**. Với trung vị, câu hỏi là:

> **Trung vị thời gian A lớn hơn B bao nhiêu phút, và mức chênh lệch đó bất định thế nào nếu các yêu cầu chỉ là một mẫu từ quần thể mục tiêu?**

Trung vị mẫu là **17 phút** với A và **11 phút** với B; chênh **A − B = +6 phút**. Một khoảng tin cậy có thể phản ánh dao động lấy mẫu của **chênh lệch trung vị**, thay vì chỉ báo một số điểm duy nhất.

Trong chương **Thực hành thống kê với Python**, mô-đun **DATA_ANALYTICS** giúp chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, khám phá và kiểm định giả thuyết bằng Python hoặc R, phân khúc/dự báo rồi đưa ra khuyến nghị có căn cứ. Bài này tập trung **bootstrap không tham số** cho chênh trung vị, nêu rõ thiết kế độc lập hay ghép cặp, đơn vị lấy mẫu, định nghĩa khoảng tin cậy và tính hợp lệ của dữ liệu.

**Mọi thời gian, nhóm, số tiền và tình huống trong bài là dữ liệu giả định để học tập**, không phải kết quả thực tế của tổ chức nào. Hai nhóm A/B **không được giả định ngẫu nhiên phân bổ**; khoảng tin cậy không tự tạo ra kết luận tác động nhân quả.

## 2. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa chính xác tham số \(\Delta=\operatorname{median}(T_A)-\operatorname{median}(T_B)\) với **thứ tự dấu cố định**.
2. Phân biệt **trung vị của nhóm**, **chênh hai trung vị**, **trung vị chênh lệch ghép cặp**, trung bình và phân vị cao P90.
3. Chọn đơn vị lấy mẫu đúng: yêu cầu độc lập, **cặp yêu cầu** hay **cluster customer/location**.
4. Thực hiện **bootstrap lấy mẫu lại có hoàn lại trong từng nhóm**, giữ n của từng nhóm.
5. Tính **percentile bootstrap 95% CI** từ phân phối các chênh lệch được lấy mẫu lại.
6. Hiểu khác biệt giữa **percentile, basic/reverse-percentile và BCa**, điểm mạnh và giới hạn.
7. Hiểu vì sao **mẫu quá nhỏ, phân phối rời rạc/ties, outliers và phụ thuộc** có thể làm coverage của bootstrap median CI lệch đáng kể.
8. Sử dụng seed, số lần bootstrap \(B\), phương pháp quantile và kiểm tra Monte Carlo stability để tái lập báo cáo.
9. Kiểm tra dữ liệu, cửa sổ quan sát, missing/censoring và cấu trúc lấy mẫu trước khi diễn giải khoảng.
10. Giải bài tập độc lập, tự đối chiếu kết quả bằng Python và trình bày readout không thổi phồng độ chắc chắn.

## 3. Chốt đại lượng cần ước lượng trước khi bootstrap

Với hai quần thể yêu cầu xử lý theo quy trình A và B, gọi:

\[
m_A=\operatorname{median}_{F_A}(T),\quad
m_B=\operatorname{median}_{F_B}(T).
\]

Trong bài, **estimand** là:

\[
\boxed{\Delta=m_A-m_B\quad\text{(phút)}.}
\]

Từ dữ liệu mẫu độc lập có kích thước \(n_A\) và \(n_B\), **ước lượng điểm** là:

\[
\boxed{\widehat\Delta
=\operatorname{median}(A_1,\ldots,A_{n_A})
-\operatorname{median}(B_1,\ldots,B_{n_B}).}
\]

Quy ước dấu:

| Giá trị | Nghĩa với metric “thời gian xử lý” |
| --- | --- |
| \(\Delta>0\) | Quy trình A có trung vị **chậm hơn B** |
| \(\Delta=0\) | Hai trung vị quần thể bằng nhau theo estimand |
| \(\Delta<0\) | Quy trình A có trung vị **nhanh hơn B** |

**Không đổi thứ tự A−B thành B−A giữa các bảng/biểu đồ.** Nếu mong muốn diễn giải “số phút tiết kiệm khi dùng B” thì \(A-B\) là một đại lượng phù hợp về mặt mô tả, nhưng chưa phải số phút **do B gây ra** nếu hai nhóm không được gán ngẫu nhiên.

## 4. Trung vị khác trung bình và khác “trung vị của hiệu”

Với dãy được sắp tăng \(x_{(1)}\le\cdots\le x_{(n)}\):

\[
\operatorname{median}(x)=
\begin{cases}
x_{((n+1)/2)},&n\text{ lẻ};\\[2pt]
\dfrac{x_{(n/2)}+x_{(n/2+1)}}{2},&n\text{ chẵn}.
\end{cases}
\]

Trung vị không phải trung bình cộng. Với A:

\[
\operatorname{median}(A)=17,
\quad
\operatorname{mean}(A)=\frac{166}{7}
\approx23{,}71\ \text{phút}.
\]

Với B:

\[
\operatorname{median}(B)=11,
\quad
\operatorname{mean}(B)=\frac{113}{7}
\approx16{,}14\ \text{phút}.
\]

Chênh **trung bình** \((166-113)/7\approx7{,}57\) phút, khác chênh **trung vị** là 6 phút. Một yêu cầu 70/50 phút làm mean nhạy hơn, nhưng median vẫn phụ thuộc vào hình dạng phân phối và không “miễn nhiễm” với mọi sai lệch lấy mẫu.

**Với dữ liệu ghép cặp**, \(\operatorname{median}(A_i-B_i)\) thường **không bằng** \(\operatorname{median}(A_i)-\operatorname{median}(B_i)\). Đây là hai estimand khác nhau; bài sẽ tính riêng ở phần ghép cặp.

## 5. Hợp đồng dữ liệu cho ví dụ hai nhóm

| Thuộc tính | Hợp đồng của tình huống giả định |
| --- | --- |
| **Đơn vị quan sát** | Một **request_id hợp lệ** với một thời gian xử lý đầu tiên, đơn vị phút |
| **Nhóm** | A hoặc B, loại trừ nhau theo nhãn ghi nhận trước outcome |
| **Outcome** | \(\mathrm{first\_decision\_at}-\mathrm{request\_received\_at}\) theo timestamp chuẩn, không âm |
| **Bảng A/B** | 7 yêu cầu mỗi nhóm, giả định **độc lập giữa và trong nhóm** cho minh họa |
| **Thiết kế** | **Hai mẫu độc lập**, không có ghép cặp, không có một request xuất hiện hai nhóm |
| **Missing/censoring** | Giả định không có yêu cầu chưa hoàn thành hay thiếu timestamp |
| **Target population** | Các yêu cầu tương tự đủ điều kiện tại giai đoạn/quy trình được mô tả |
| **Bootstrap unit** | **Request** trong từng nhóm; giữ \(n_A=n_B=7\) mỗi lần |
| **Estimand** | Median A − Median B, đơn vị phút |
| **Khoảng chính** | Percentile nonparametric bootstrap **95% hai phía** |
| **Bổ trợ** | Conditional exact distribution trên empirical samples nhỏ để đối chiếu |
| **Rủi ro ứng dụng thật** | Nhiều yêu cầu một khách, chọn mẫu không ngẫu nhiên, demand mix khác nhóm |

Để suy luận ra quần thể, ta cần giả định các quan sát đại diện cho quá trình sinh dữ liệu mục tiêu và cơ chế lấy mẫu phù hợp. Chỉ có một bảng 14 quan sát **không chứng minh tính đại diện hoặc độc lập**.

## 6. Dữ liệu gốc: 14 yêu cầu và chênh trung vị +6 phút

| Thứ tự tăng | Nhóm A (phút) | Nhóm B (phút) |
| --- | ---: | ---: |
| 1 | 12 | 8 |
| 2 | 14 | 9 |
| 3 | 15 | 10 |
| **4 — trung vị** | **17** | **11** |
| 5 | 18 | 12 |
| 6 | 20 | 13 |
| 7 | 70 | 50 |
| **Tổng** | **166** | **113** |
| **Trung bình** | **23,71** | **16,14** |
| **Trung vị** | **17** | **11** |

\[
\boxed{\widehat\Delta=17-11=+6\ \text{phút}.}
\]

Nếu B xử lý một nhóm request dễ hơn A, chênh 6 phút có thể do **request complexity hoặc channel mix**, không nhất thiết do bản thân quy trình B. Bootstrap trả lời câu hỏi **ước lượng biến thiên lấy mẫu quanh con số này** theo mô hình, **không tự loại confounding**.

## 7. Vì sao bootstrap phù hợp để ước lượng độ bất định của trung vị?

Khoảng tin cậy quen thuộc cho **chênh trung bình** dựa trên standard error của mean không trực tiếp cho CI của **chênh trung vị**. Trung vị là một **thống kê phi tuyến**, có phân phối lấy mẫu khó ước lượng chuẩn xác với dữ liệu lệch/nhiều ngoại lệ.

**Bootstrap** gần đúng phân phối của ước lượng bằng cách:

1. Coi phân phối thực nghiệm của mỗi nhóm là **đại diện ước lượng** cho phân phối quần thể nhóm đó.
2. Lấy mẫu ngẫu nhiên **có hoàn lại** từ từng nhóm, đúng kích thước nhóm.
3. Tính lại chênh trung vị ở mỗi lần lấy mẫu.
4. Dùng phân bố các chênh giả lập để mô tả độ bất định của ước lượng.

Điểm mạnh: mã đơn giản, ít yêu cầu giả định về **hình dạng phân phối tham số**, linh hoạt với thống kê median. Điểm yếu: bootstrap **không tạo thêm thông tin mới**, và khi n nhỏ, phân phối rời rạc hoặc phụ thuộc, độ phủ thực của CI có thể lệch đáng kể khỏi 95%.

**Bootstrap nonparametric không có nghĩa hoàn toàn không có giả định.** Nó thường dựa trên sự phù hợp của empirical distribution với cơ chế lấy mẫu và cấu trúc độc lập/cluster/paired đã chọn.

## 8. Thuật toán bootstrap cho hai nhóm độc lập

Gọi \(A^\star_b\) và \(B^\star_b\) là hai mẫu bootstrap ở lần \(b\), \(b=1,\ldots,B\):

\[
A^\star_b\overset{\mathrm{iid}}{\sim}\widehat F_A,
\qquad |A^\star_b|=n_A;
\]

\[
B^\star_b\overset{\mathrm{iid}}{\sim}\widehat F_B,
\qquad |B^\star_b|=n_B.
\]

Trong **mỗi lần b**, lấy mẫu hai nhóm **độc lập với nhau**, không gộp 14 request rồi chia ngẫu nhiên và cũng không tráo nhãn A/B:

\[
\boxed{
\widehat\Delta_b^\star=
\operatorname{median}(A^\star_b)
-\operatorname{median}(B^\star_b).
}
\]

Tập \(\{\widehat\Delta_1^\star,\ldots,\widehat\Delta_B^\star\}\) tạo **bootstrap distribution**. Dùng \(B\) lớn (ví dụ **50.000 hoặc 100.000**) để giảm **Monte Carlo error**, với seed cố định để tái lập.

Số lần bootstrap **không làm n tăng**. 100.000 bản lấy mẫu lại từ 7 request vẫn không tương đương có 100.000 request thật.

## 9. Một vài mẫu có hoàn lại để hiểu thao tác

Ví dụ các vị trí trong **mỗi nhóm** là chỉ số **1–7** trên bảng đã sắp tăng, và **được phép lặp**:

| Lần | A lấy lại theo vị trí | Median A* | B lấy lại theo vị trí | Median B* | \(\Delta^\star\) |
| --- | --- | ---: | --- | ---: | ---: |
| 1 | 1,2,4,4,5,5,7 | **17** | 1,3,3,4,5,6,7 | **11** | **6** |
| 2 | 1,1,2,3,4,5,6 | **15** | 1,2,3,4,5,6,6 | **11** | **4** |
| 3 | 2,3,4,5,6,6,7 | **18** | 2,3,4,5,6,7,7 | **12** | **6** |

Cả ba dòng đều có **7 giá trị A và 7 giá trị B**; giá trị có thể lặp trong cùng bootstrap sample. Mỗi dòng chỉ là một minh họa thủ công **không đủ để tạo CI 95%**.

**Không dùng cùng một vector chỉ số b cho A và B** khi hai nhóm là mẫu độc lập: làm vậy áp một tương quan ghép cặp nhân tạo giữa các mẫu bootstrap. Nếu dữ liệu thật có ghép cặp, phải chuyển sang phương pháp resample các cặp nguyên vẹn (phần sau).

## 10. Percentile CI hai phía và định nghĩa quantile

Với mức danh nghĩa \(1-\alpha=95\%\), percentile bootstrap CI là:

\[
\boxed{
CI_{percentile,95\%}
=\left[
Q^\star_{0.025}(\widehat\Delta^\star),
\ Q^\star_{0.975}(\widehat\Delta^\star)
\right].
}
\]

Trong bài, quy ước quantile rời rạc là **inverse empirical CDF**:

\[
\boxed{
Q_p(X)=\inf\{x:F_X(x)\ge p\}.
}
\]

Với NumPy hiện đại, có thể chọn **method="inverted_cdf"** trong hàm quantile để khớp quy ước này. Các mặc định **linear interpolation** có thể tạo đầu mút **không trùng giá trị resample quan sát được**; không phải hai cách tính có cùng output trên dữ liệu rời rạc.

**Không buộc percentile CI đối xứng quanh điểm ước lượng.** Phân phối bootstrap của median có thể lệch, nhiều mốc rời rạc, và khoảng [lower, upper] có thể không cách \(\widehat\Delta\) đều nhau.

## 11. Đối chiếu chính xác phân phối bootstrap có điều kiện trong ví dụ nhỏ

Vì mỗi nhóm có **7 quan sát phân biệt**, có thể tính **phân phối lý thuyết của median bootstrap dưới empirical distribution** mà không cần chạy 100.000 lần lấy mẫu. Đây là **phân phối bootstrap có điều kiện theo 14 giá trị đã quan sát**, không phải phân phối lấy mẫu thật ngoài quần thể.

Với nhóm gồm bảy giá trị khác nhau \(x_{(1)}<\cdots<x_{(7)}\), median của một bootstrap sample gồm 7 phần tử là **thống kê thứ tự thứ 4**. Gọi:

\[
F_k^\star
=P(M^\star\le x_{(k)})
=P\{\mathrm{Binomial}(7,k/7)\ge 4\},
\]

và:

\[
P(M^\star=x_{(k)})
=F_k^\star-F_{k-1}^\star,\quad F_0^\star=0.
\]

Xác suất để median bootstrap bằng từng giá trị **theo vị trí xếp hạng** như sau:

| Thứ hạng \(k\) | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Xác suất xấp xỉ | 1,015% | 9,812% | 23,863% | 30,620% | 23,863% | 9,812% | 1,015% |

Ghép **mọi khả năng median A\*** và **median B\*** với tích xác suất (hai nhóm resample độc lập) tạo phân phối có điều kiện của \(\Delta^\star=M_A^\star-M_B^\star\).

Đối với dãy A và B của bài, với quy ước inverse CDF:

\[
\boxed{
Q^\star_{0.025}(\Delta^\star)=1\ \mathrm{phút},
\qquad
Q^\star_{0.975}(\Delta^\star)=10\ \mathrm{phút}.
}
\]

Tức **percentile interval lý thuyết có điều kiện trên empirical samples** là:

\[
\boxed{CI^\star_{95\%,percentile}=[1;\ 10]\ \mathrm{phút}.}
\]

Ở biên dưới, \(F_{\Delta^\star}(0)\approx0{,}013465\) và \(F_{\Delta^\star}(1)\approx0{,}026201\), nên 2,5th percentile là **1**. Ở biên trên, \(F_{\Delta^\star}(9)\approx0{,}953389\) và \(F_{\Delta^\star}(10)\approx0{,}979226\), nên 97,5th percentile là **10**.

**Đừng suy “CI chứa 6 nên xác suất true difference nằm trong [1,10] là 95%”.** Theo suy luận tần suất, 95% là đặc tính của **quy trình dựng khoảng khi lặp lại phép lấy mẫu**, dưới những giả định và điều kiện thích hợp. Với n=7 mỗi nhóm, percentile median bootstrap có thể **không đạt 95% coverage thực** dù kết quả tính đúng tuyệt đối trên empirical distribution.

## 12. Từ số liệu nhỏ đến câu hỏi kinh doanh

| Báo cáo | Giá trị | Diễn giải đúng |
| --- | ---: | --- |
| **Median A** | **17 phút** | Trung vị của 7 yêu cầu nhóm A |
| **Median B** | **11 phút** | Trung vị của 7 yêu cầu nhóm B |
| **Chênh A − B** | **+6 phút** | A có thời gian trung vị mẫu lớn hơn B 6 phút |
| **Percentile bootstrap CI có điều kiện** | **[1; 10] phút** | Khoảng từ empirical bootstrap theo quy ước inverse CDF |
| **n** | **7 + 7** | Mẫu rất nhỏ, khó bảo đảm coverage |
| **Kết luận được** | Mô tả chênh và độ nhạy lấy mẫu | Không chứng minh B gây giảm thời gian |
| **Chưa kết luận được** | Hiệu quả nhân quả, SLA/tail, quần thể lớn | Cần thiết kế và dữ liệu bổ sung |

Vì toàn bộ 14 quan sát được cho sẵn, con số chênh mẫu 6 phút là **xác định**, không cần CI để biết đúng phép tính. Khoảng tin cậy chỉ hữu ích nếu muốn **suy luận về quần thể mục tiêu** dựa trên một cơ chế lấy mẫu hợp lệ.

## 13. Những giả định cốt lõi của bootstrap hai mẫu

| Giả định | Hệ quả nếu vi phạm |
| --- | --- |
| **Mỗi nhóm đại diện cho target population tương ứng** | CI không sửa selection bias |
| **Independent sampling unit là request** | Nếu nhiều request cùng khách, CI có thể quá hẹp |
| **Hai nhóm độc lập** | Cùng đối tượng xuất hiện ở hai nhóm cần paired/cluster design |
| **Dữ liệu outcome complete** | Request chưa xử lý có thể bị loại có hệ thống |
| **Cùng metric/cửa sổ và đơn vị** | Chênh median không cùng nghĩa |
| **Cơ chế dữ liệu tương đối ổn định** | Time drift, thay đổi mix hoặc seasonality làm suy rộng khó |
| **Bootstrap approximation phù hợp với median** | Discreteness, ties và điểm khối tại median có thể làm coverage lệch |

Quan trọng nhất: **lấy mẫu lại phải phản ánh cách lấy mẫu dữ liệu thật**. Nếu hệ thống được randomize theo **nhân viên xử lý**, nhưng bootstrap theo từng request, giả định độc lập bị sai. Nếu hai phương án cùng được thử trên **từng request được ghép cặp**, không được bootstrap hai mảng A/B như độc lập.

## 14. Python: kiểm tra dữ liệu trước khi ước lượng

Mã dùng **Python 3 + NumPy + pandas**, không yêu cầu file riêng. **Đây là mã để người học thực hành, không được thực thi trong bước biên soạn tài liệu**.

~~~python
import numpy as np
import pandas as pd

a = np.array([12, 14, 15, 17, 18, 20, 70], dtype=float)
b = np.array([8, 9, 10, 11, 12, 13, 50], dtype=float)

# Thời gian: đơn vị phút, không có thiếu/censoring trong toy.
assert a.ndim == 1 and b.ndim == 1
assert len(a) == 7 and len(b) == 7
assert np.isfinite(a).all() and np.isfinite(b).all()
assert (a >= 0).all() and (b >= 0).all()

median_a = float(np.median(a))
median_b = float(np.median(b))
delta_hat = median_a - median_b

assert median_a == 17
assert median_b == 11
assert delta_hat == 6
assert a.sum() == 166
assert b.sum() == 113

summary = pd.DataFrame({
    "group": ["A", "B"],
    "n": [len(a), len(b)],
    "median_min": [median_a, median_b],
    "mean_min": [a.mean(), b.mean()],
    "min_min": [a.min(), b.min()],
    "max_min": [a.max(), b.max()],
})
print(summary)
print("Observed median A minus B (minutes):", delta_hat)
~~~

**Không làm sạch outlier bằng cách tự xóa 70 và 50 chỉ vì chúng lớn.** Cần xác minh trước xem timestamp sai, long-running request thật hay là một population khác. Nếu loại những request lâu chỉ vì kéo lệch ước lượng, bootstrap sẽ trình bày một target population đã thay đổi mà không báo.

## 15. Python: bootstrap percentile bằng vectorized resampling

Để giữ đúng hai mẫu độc lập:

- Mỗi vòng lấy **7 chỉ số có hoàn lại cho A**, **7 chỉ số có hoàn lại cho B**.
- Giữ \(n_A\), \(n_B\) cố định, không gộp hai tập.
- Mỗi vòng tính **median A\* − median B\***.
- Lấy quantile 2,5% và 97,5%, dùng **method="inverted_cdf"**.

Code dưới tạo **100.000 bootstrap replicates**. Dùng một RNG có seed và không dùng chung mảng chỉ số cho hai nhóm.

~~~python
import numpy as np

B_REPS = 100_000
RNG_SEED = 20261215
rng = np.random.default_rng(RNG_SEED)

# Chỉ số khác nhau cho hai nhóm.
idx_a = rng.integers(
    0, len(a), size=(B_REPS, len(a))
)
idx_b = rng.integers(
    0, len(b), size=(B_REPS, len(b))
)
medians_a_star = np.median(a[idx_a], axis=1)
medians_b_star = np.median(b[idx_b], axis=1)
delta_star = medians_a_star - medians_b_star

assert delta_star.shape == (B_REPS,)
assert np.isfinite(delta_star).all()
assert np.isclose(np.median(a)-np.median(b), 6.0)

ci_pct = np.quantile(
    delta_star,
    [0.025, 0.975],
    method="inverted_cdf",
)
print("Point estimate (A-B) =", delta_hat)
print("Percentile bootstrap 95% CI =", ci_pct)
print("Bootstrap median(delta*) =", np.median(delta_star))
print("Bootstrap draws =", B_REPS, "seed =", RNG_SEED)
~~~

Với dữ liệu toy, finite bootstrap thường gần **[1, 10] phút**; kết quả **chính xác của phân phối bootstrap có điều kiện** theo quantile quy ước là **[1, 10]** như phần 11. **Không assert rằng 100.000 draws luôn khớp 2 đầu mút**: đó là mẫu Monte Carlo hữu hạn, ranh quantile rời rạc có thể nhảy theo seed và B.

**Yêu cầu phiên bản:** tùy chọn quantile **method="inverted_cdf"** có trong những phiên bản NumPy hiện đại. Nếu môi trường dùng NumPy cũ, cần tra API phiên bản đó và ghi rõ lựa chọn tương ứng; không âm thầm đổi sang mặc định linear rồi so cứng hai đầu mút.

## 16. Python: phân phối bootstrap có điều kiện chính xác cho mẫu n lẻ, không trùng giá trị

Vì toy có **7 số phân biệt mỗi nhóm**, ta có thể dùng phân phối thứ tự để dựng pmf cho median bootstrap của **từng nhóm**, sau đó chập hiệu hai nhóm:

~~~python
from collections import defaultdict
from math import comb

def bootstrap_median_pmf_for_unique_odd_sample(sample):
    x = sorted(float(v) for v in sample)
    n = len(x)
    if n % 2 != 1 or len(set(x)) != n:
        raise ValueError("Only distinct observations with odd n")
    k_median = (n+1)//2
    probs = []
    last_cdf = 0.0
    for rank in range(1, n+1):
        p = rank/n
        this_cdf = sum(
            comb(n, j) * p**j * (1-p)**(n-j)
            for j in range(k_median, n+1)
        )
        probs.append((x[rank-1], this_cdf-last_cdf))
        last_cdf = this_cdf
    assert abs(sum(prob for _, prob in probs)-1.0) < 1e-9
    return probs

pmf_a = bootstrap_median_pmf_for_unique_odd_sample(a)
pmf_b = bootstrap_median_pmf_for_unique_odd_sample(b)

# Hai lần lấy mẫu bootstrap độc lập => tích xác suất.
delta_pmf = defaultdict(float)
for median_value_a, pa in pmf_a:
    for median_value_b, pb in pmf_b:
        delta_pmf[median_value_a-median_value_b] += pa*pb

def inverse_cdf_quantile(pmf, quantile):
    total = 0.0
    for value, prob in sorted(pmf.items()):
        total += prob
        if total >= quantile:
            return value
    return max(pmf.keys())

ci_exact_conditional = (
    inverse_cdf_quantile(delta_pmf, .025),
    inverse_cdf_quantile(delta_pmf, .975),
)
assert ci_exact_conditional == (1.0, 10.0)
assert abs(sum(delta_pmf.values())-1.0) < 1e-9
print("Exact conditional percentile CI:", ci_exact_conditional)
~~~

**Phương pháp đếm chính xác này chỉ áp dụng cho mẫu lẻ với từng giá trị trong nhóm phân biệt**, như dữ liệu đã cho. Với n chẵn, median là trung bình của hai order statistics; với ties, cần cộng gộp xác suất tại giá trị trùng. **Đừng dùng hàm này mù quáng cho dữ liệu production**. Bootstrap Monte Carlo hoặc thuật toán phù hợp khác là lựa chọn phổ biến hơn.

## 17. Vì sao bootstrap median có “bậc thang” và nhạy với n nhỏ?

Mỗi median bootstrap của **n=7** chỉ có thể bằng **một trong bảy giá trị gốc** của cùng nhóm. Vì vậy:

- Chênh bootstrap \(\Delta^\star\) chỉ có thể nằm trong **một tập hữu hạn** các hiệu A-value − B-value.
- Histogram có **các cột rời rạc**, không trơn như đường chuẩn.
- Hai quantiles có thể **nhảy một giá trị nguyên** khi số draws tăng/seed thay đổi.
- Một extreme value có thể thành bootstrap median nếu được chọn lặp đủ nhiều lần. Tính chống nhiễu của median mẫu không có nghĩa **mọi bootstrap replicate đều bỏ qua outlier**.

Với n=7, xác suất median bootstrap bằng giá trị cực đại (thứ hạng 7) chỉ khoảng **1,015%**, nhưng **không phải bằng 0**. Vì vậy các tail bootstrap có thể bị ảnh hưởng bởi giá trị 70/50; finite-sample coverage còn phụ thuộc hình dạng phân phối thật ở vùng median.

Kết luận học thuật: **nhiều bootstrap replicates chỉ giúp tính chính xác hơn một phân phối thực nghiệm rất rời rạc**. Không có cơ chế sửa thông tin bị thiếu ở n=7 bằng cách tăng B lên một triệu.

## 18. Python: histogram chênh lệch và giới hạn khoảng tin cậy

Sau khi có **delta_star** và **ci_pct** từ mục 15:

~~~python
import matplotlib.pyplot as plt
import numpy as np

fig, ax = plt.subplots(figsize=(9, 5))
ax.hist(delta_star, bins=30, edgecolor="white", alpha=.8)
ax.axvline(
    delta_hat, linewidth=2, linestyle="-",
    label="Quan sát: A-B = 6 phút",
)
ax.axvline(
    ci_pct[0], linewidth=2, linestyle="--",
    label=f"Percentile lower: {ci_pct[0]:.2f}",
)
ax.axvline(
    ci_pct[1], linewidth=2, linestyle="--",
    label=f"Percentile upper: {ci_pct[1]:.2f}",
)
ax.axvline(0, linewidth=1, linestyle=":", label="H0 delta=0")
ax.set_xlabel("Chênh trung vị bootstrap A-B (phút)")
ax.set_ylabel("Số bootstrap replicates")
ax.set_title("Phân phối bootstrap có điều kiện: n=7+7")
ax.legend()
ax.grid(alpha=.15)
plt.tight_layout()
plt.show()
~~~

Biểu đồ là **histogram của phân phối bootstrap trong dữ liệu mẫu**, không phải posterior của tham số \(\Delta\) và không phải phân phối **kết quả cá nhân**. Đường \(\widehat\Delta=6\) là **point estimate gốc**; CI có thể bất đối xứng và tồn tại nhiều bậc thang.

## 19. Kiểm tra Monte Carlo stability: tăng B và đổi seed

Để tránh một khoảng CI phụ thuộc ngẫu nhiên vào 500 lần resampling:

1. Chạy **B=2.000** để thử pipeline, không dùng ngay làm kết luận quan trọng.
2. Chạy **B=10.000, 50.000, 100.000** với các seed kiểm tra.
3. Lưu **số B, seed, phương pháp quantile, versions NumPy và business data snapshot**.
4. So hai biên CI, histogram và tỷ lệ replicates tại các giá trị sát percentile.
5. Nếu biên dao động nhiều dù B lớn, cân nhắc **tính chất rời rạc** và robustness to empirical sample, không cố tăng B vô hạn để che vấn đề.

Code tự chứa về một hàm chạy lại:

~~~python
def percentile_bootstrap_ci(a, b, reps, seed):
    if reps < 100:
        raise ValueError("Insufficient resamples for a stable CI")
    rng_local = np.random.default_rng(seed)
    idx_a = rng_local.integers(
        0, len(a), size=(reps, len(a))
    )
    idx_b = rng_local.integers(
        0, len(b), size=(reps, len(b))
    )
    deltas = (
        np.median(a[idx_a], axis=1)
        - np.median(b[idx_b], axis=1)
    )
    return np.quantile(
        deltas, [.025, .975],
        method="inverted_cdf"
    )

for count in [2000, 10000, 50000, 100000]:
    for trial_seed in [101, 202, 303]:
        print(
            count,
            trial_seed,
            percentile_bootstrap_ci(a, b, count, trial_seed)
        )
~~~

Mẫu n cực nhỏ vẫn khiến CI **không trơn**; thay seed/batch có thể tạo biên thay đổi giữa các giá trị rời rạc. Nếu số quan sát lớn, cần **batching** để tránh tạo mảng \(B\times n\) lớn trong RAM. Seed cố định giúp tái lập, **không bảo đảm bootstrap model đúng**.

## 20. Percentile, basic và BCa không phải một loại khoảng

Từ tập chênh bootstrap:

| Phương pháp | Quy tắc ý tưởng | Điểm cần cẩn trọng |
| --- | --- | --- |
| **Percentile** | Hai percentile trực tiếp của \(\Delta^\star\) | Có thể lệch coverage ở n nhỏ, median rời rạc |
| **Basic/reverse-percentile** | Phản chiếu quantiles quanh point estimate | Không invariant với mọi biến đổi phi tuyến |
| **BCa** | Điều chỉnh bias-correction và acceleration, thường qua jackknife | Có thể suy biến với ties, n nhỏ hoặc jackknife influence bất thường |
| **Studentized/bootstrap-t** | Chuẩn hóa \(\Delta^\star\) bằng SE của replicate | Cần ước lượng SE ổn định, thường nested bootstrap |
| **Subsampling/m-out-of-n** | Resample ít hơn n theo rule đặc biệt | Cần chọn m/scale, không tự bảo đảm coverage |
| **Permutation/randomization** | Dựa trên phân bổ ngẫu nhiên để đánh giá null | Khác mục tiêu CI bootstrap; yêu cầu exchangeability/design |

Với ví dụ \(\widehat\Delta=6\) và exact conditional percentile \([1;10]\):

\[
\boxed{
CI_{basic}
=\left[2\widehat\Delta-Q^\star_{.975},
\ 2\widehat\Delta-Q^\star_{.025}\right]
=\left[12-10,\ 12-1\right]
=[2;11]\ \text{phút}.
}
\]

**[1;10] và [2;11] khác nhau** vì hai quy tắc khác. Không dùng hai khoảng thay thế mà vẫn gọi chung một “95% CI” thiếu tên. **Không chọn phương pháp sau khi xem khoảng nào loại 0 thuận lợi hơn.**

## 21. BCa: nâng cao nhưng không phải nút sửa mọi dữ liệu xấu

**Bias-corrected and accelerated (BCa)** dùng hai thông tin:

- **Bias-correction \(z_0\):** vị trí của \(\widehat\Delta\) trong bootstrap distribution, thường qua \(\Phi^{-1}(P(\Delta^\star<\widehat\Delta))\).
- **Acceleration \(a\):** độ nhạy không đều của statistic đối với từng quan sát, thường ước lượng bằng **jackknife leave-one-out**.

Các mức percentile hiệu chỉnh phụ thuộc \(\Phi(z_0+\cdots)\) và \(a\). BCa có thể cải thiện approximation khi thống kê trơn và mẫu đủ lớn dưới điều kiện phù hợp.

**Đối với trung vị ở n rất nhỏ, ties hoặc các mẫu jackknife có median không thay đổi**, acceleration có thể không ổn định/không xác định. Nếu thư viện cảnh báo degenerate/NaN, **không che lỗi bằng cách ép CI trở lại percentile rồi báo BCa đã thành công**.

Trong thực tế nên:

1. Pre-specify percentile hay BCa và lý do.
2. Kiểm tra sample support, quantile jumps, bootstrap distribution và warnings.
3. Thực hiện **sensitivity** bằng phương pháp khác hợp lý và n lớn hơn nếu có thể.
4. Báo kết quả chính có limitations, không coi BCa luôn vượt trội cho mọi phân phối.

## 22. Khoảng tin cậy và p-value có liên quan nhưng không hoán đổi

Một percentile CI 95% **không chứa 0** có thể gợi ý rằng median difference khác 0, nhưng **không tự bảo đảm tương đương một kiểm định hai phía 5% cụ thể**. Để có duality chính xác cần một **quy trình CI/test được xây đồng bộ** với null, transformation và sampling design.

Với tình huống observational:

- **Định nghĩa null:** \(H_0:\operatorname{median}(F_A)=\operatorname{median}(F_B)\).
- **Permutation test tráo nhãn A/B** thường đòi hỏi exchangeability mạnh hơn equality of medians; hai nhóm có hình dạng/variance khác nhau có thể có **cùng median nhưng không exchangeable**.
- Mann–Whitney U kiểm tra các giả thuyết về **phân bố/rank** (và diễn giải location shift dưới giả định hình dạng tương tự), **không mặc định là test equality of medians**.
- Bootstrap percentile CI suy luận về **estimand median difference** theo quy tắc đã chọn; cần xem coverage của phương pháp trước khi suy từ nó thành test.

**Không diễn giải chênh A−B=6 như “B chắc chắn thắng”** chỉ vì interval empirical là dương, nhất là n=7 và có khả năng lệch case mix.

## 23. Paired design: một đối tượng được đo cả trước và sau

Nếu cùng **7 khách hàng hoặc 7 tác vụ tương đương ghép cặp** được đo cả **Before** và **After**, cần giữ đúng **cặp** khi bootstrap.

Ví dụ độc lập, thời gian phút:

| Cặp | Before | After | Before−After |
| --- | ---: | ---: | ---: |
| P1 | 12 | 10 | 2 |
| P2 | 15 | 12 | 3 |
| P3 | 11 | 9 | 2 |
| P4 | 40 | 25 | 15 |
| P5 | 19 | 18 | 1 |
| P6 | 20 | 19 | 1 |
| P7 | 18 | 11 | 7 |

Hai đại lượng khác nhau:

\[
\widehat\Delta_{\mathrm{marginal}}
=\operatorname{median}(Before)
-\operatorname{median}(After)
=18-12=\boxed{6\ \text{phút}}.
\]

\[
\widehat\Delta_{\mathrm{paired\ differences}}
=\operatorname{median}(Before_i-After_i)
=\operatorname{median}(2,3,2,15,1,1,7)
=\boxed{2\ \text{phút}}.
\]

**Cả hai đều có thể là estimand**, nhưng nói “trung vị mỗi khách cải thiện” phù hợp với median của **within-pair differences**, trong khi “trung vị toàn phân phối Before trừ trung vị toàn phân phối After” là **chênh marginal medians**.

**Quan trọng:** paired bootstrap **không bắt buộc sử dụng median of differences**; nếu estimand là chênh hai marginal medians, vẫn resample **các cặp** nhưng tính median(Before\*) − median(After\*) trên các cặp đã resample. Đơn vị resample và định nghĩa statistic là **hai quyết định khác nhau**.

## 24. Python: paired bootstrap đúng cách

Với paired data, mỗi lần lấy lại **cùng chỉ số cặp** cho hai cột, để giữ cấu trúc phụ thuộc:

~~~python
import numpy as np

before = np.array([12, 15, 11, 40, 19, 20, 18])
after  = np.array([10, 12,  9, 25, 18, 19, 11])
assert before.shape == after.shape

within_pair_diff = before-after
assert np.median(within_pair_diff) == 2
assert np.median(before)-np.median(after) == 6

pair_rng = np.random.default_rng(20261216)
rep_count = 50_000
pair_idx = pair_rng.integers(
    0, len(before), size=(rep_count, len(before))
)
before_star = before[pair_idx]
after_star = after[pair_idx]

# Estimand 1: median of paired differences.
delta_within_star = np.median(
    before_star-after_star, axis=1
)

# Estimand 2: difference of marginal medians.
delta_marginal_star = (
    np.median(before_star, axis=1)
    - np.median(after_star, axis=1)
)

ci_within = np.quantile(
    delta_within_star, [.025,.975],
    method="inverted_cdf"
)
ci_marginal = np.quantile(
    delta_marginal_star, [.025,.975],
    method="inverted_cdf"
)
print("Paired median(diff):", 2, "CI:", ci_within)
print("Paired diff(medians):", 6, "CI:", ci_marginal)
~~~

Hai vector CI được tạo từ **cùng các cặp resampled**, nhưng estimator khác. Nếu dữ liệu được ghép cặp một–một, resample riêng before/after như hai nhóm độc lập sẽ **phá tương quan** và thường ước lượng SE sai.

## 25. Cluster bootstrap khi một khách có nhiều yêu cầu

Trong hệ thống cho thuê, một khách hàng có thể gửi **nhiều request** hoặc một nhân viên có thể xử lý nhiều yêu cầu. Nếu kết quả trong cùng khách/nhân viên tương quan, coi mọi request là quan sát độc lập có thể cho CI **quá hẹp**.

Ví dụ khác về cấu trúc:

| Group | Cluster/customer | Request durations |
| --- | --- | --- |
| A | A01 | 12, 14 |
| A | A02 | 15, 17 |
| A | A03 | 18, 20, 70 |
| B | B01 | 8, 9 |
| B | B02 | 10, 11 |
| B | B03 | 12, 13, 50 |

Nếu **đơn vị lấy mẫu/điều trị là customer**, một cách bootstrap là:

1. Trong A, lấy lại có hoàn lại **3 customer IDs** của A.
2. Trong B, lấy lại có hoàn lại **3 customer IDs** của B.
3. Với mỗi customer được chọn, **giữ toàn bộ requests** của cluster đó; một customer được chọn hai lần sẽ đóng góp dữ liệu hai lần.
4. Tính median durations trên request rows của mỗi bootstrap arm, rồi chênh A−B.

Số request bootstrap trong một arm **có thể thay đổi** vì cluster sizes 2,2,3; đây là một đặc tính của resampling cluster nguyên vẹn, không phải lỗi. Nếu estimand muốn **customer-weighted median** thay vì **request-weighted median**, cần đổi thống kê cấp customer, không chỉ đổi kỹ thuật bootstrap.

**Lưu ý:** Chỉ có **3 independent clusters mỗi arm** trong bảng minh họa nên cluster bootstrap rất kém tin cậy; một pilot sản xuất cần nhiều clusters thật và đánh giá cả **cross-cluster dependence**.

## 26. Python: cluster bootstrap minh họa

Code sau dùng dữ liệu 3 cluster/arm để dạy **đơn vị lấy lại**, không dùng khoảng thu được làm khuyến nghị vận hành:

~~~python
import numpy as np

clusters_a = [
    np.array([12, 14], dtype=float),
    np.array([15, 17], dtype=float),
    np.array([18, 20, 70], dtype=float),
]
clusters_b = [
    np.array([8, 9], dtype=float),
    np.array([10, 11], dtype=float),
    np.array([12, 13, 50], dtype=float),
]

def cluster_sample_full_requests(clusters, rng):
    # Sample whole clusters, not independent requests.
    draw = rng.integers(
        0, len(clusters), size=len(clusters)
    )
    return np.concatenate([clusters[j] for j in draw])

cluster_rng = np.random.default_rng(20261217)
cluster_deltas = np.empty(20_000, dtype=float)
for k in range(len(cluster_deltas)):
    a_star = cluster_sample_full_requests(
        clusters_a, cluster_rng
    )
    b_star = cluster_sample_full_requests(
        clusters_b, cluster_rng
    )
    cluster_deltas[k] = (
        np.median(a_star)-np.median(b_star)
    )

cluster_ci = np.quantile(
    cluster_deltas, [.025,.975],
    method="inverted_cdf"
)
print("Cluster-bootstrap teaching example:", cluster_ci)
~~~

Không lấy **CI naive của 7 requests** rồi ghi là cluster-robust. Trên dữ liệu thật, nếu **nhân viên** được randomize chứ không phải customer, phải xác định đúng treatment/sampling clusters (có thể nhân viên hoặc warehouse) và xử lý các tầng nested/crossed tương ứng.

## 27. Stratified bootstrap và nhóm có kích thước khác nhau

Nếu dữ liệu có phân tầng được định trước như **kênh yêu cầu** hoặc **độ phức tạp** và muốn giữ cơ cấu mỗi arm theo thiết kế, có thể:

- Lấy có hoàn lại **trong từng arm × stratum**, giữ số quan sát của từng ô.
- Ghép các resampled observations của một arm và tính median arm đó; nếu estimand là **marginal median tại cơ cấu đã chuẩn**, có thể cần trọng số.
- Hoặc ước lượng các **group-specific medians** thay vì một overall median nếu case mix không so được.

Tuy nhiên, nếu một arm có tỷ lệ request phức tạp nhiều hơn và mục tiêu là đánh giá **tập request thực tế** của arm đó, resample stratified cố định mix của từng arm có thể hợp lý cho uncertainty conditional on observed mix. Nếu mục tiêu là **so median tại một mix tham chiếu chung**, cần standardization của **toàn phân phối** rồi lấy median: **không được** lấy trung bình có trọng số các median nhóm và gọi đó là median quần thể.

**Đẳng thức sai phổ biến:**

\[
\operatorname{median}\left(\sum_g w_g F_g\right)
\ \not\equiv\
\sum_g w_g\,\operatorname{median}(F_g).
\]

Median của **mixture distribution** không phải weighted average of component medians. Bootstrap stratified cần gắn với estimand đã chọn, không tự lấy median từng stratum rồi AVG.

## 28. Vì sao phải phân biệt bootstrap theo treatment unit và theo outcome unit?

| Thiết kế thực tế | Sampling/resampling unit hợp lý | Statistic có thể dùng |
| --- | --- | --- |
| Hai nhóm request độc lập iid | Request trong từng arm | Median(A)−Median(B) |
| Cùng request/cùng customer được đo trước–sau | Cặp nguyên vẹn | Median paired differences hoặc diff marginal medians |
| Randomize theo nhân viên | Nhân viên (cluster) | Median request outcome, cluster-aware |
| Nhiều ngày quan sát liên tiếp của một quy trình | Time blocks phù hợp | Median difference của chuỗi có autocorrelation |
| Thử nghiệm có nhiều địa điểm và phân tầng | Unit randomization + strata phù hợp | Stratum-adjusted target statistic |
| Chọn nhiều requests của một user | User cluster nếu suy rộng qua users | Request-weighted hoặc user-weighted median |

Không có một nút bootstrap chung cho mọi bảng. **Cách tạo bootstrap replicates phải phản ánh nguồn biến thiên mà ta muốn ước lượng**, và chọn đúng **đơn vị độc lập thực tế** quan trọng hơn chọn B thật lớn.

## 29. Nhiều ngày liên tiếp và tương quan thời gian

Nếu dữ liệu thời gian xử lý được lấy trên **nhiều ca/tuần liên tiếp**, các request trong cùng ngày có thể chịu cùng queue, hệ thống hoặc staffing. Một request thứ 100 trong ca cao điểm không độc lập với request thứ 99.

Giải pháp tùy thiết kế:

- **Cluster theo ngày/ca** nếu dữ liệu có nhiều ngày độc lập tương đối và câu hỏi về quần thể ca.
- **Block bootstrap** cho một chuỗi thời gian đủ dài khi autocorrelation có ý nghĩa và block length được kiểm tra độ nhạy.
- **Hierarchical bootstrap** khi có tầng nhân viên → ca → request, nhưng cần chọn phân cấp và target population đúng.
- **Randomization-based inference** khi có thử nghiệm với đơn vị gán can thiệp rõ.

Đối với chỉ **một tuần** hoặc rất ít clusters, các kỹ thuật trên cũng có thể thiếu precision. Không coi block bootstrap là phép sửa thần kỳ cho sự thiếu dữ liệu và seasonal shocks.

## 30. Missing outcome và right-censoring: lấy median của request hoàn tất có thể sai

Thực tế còn các yêu cầu **chưa được xử lý tại ngày chốt**, hoặc log ghi thời gian đến khi hoàn thành nhưng những yêu cầu quá lâu vẫn mở. Nếu chỉ chọn **completed requests**, mẫu có thể bị **thiên lệch về các yêu cầu nhanh**.

Ví dụ:

- Request R1 đã chờ **20 phút**, vẫn chưa có quyết định ở snapshot.
- Dữ liệu đúng không phải R1 có duration **0** và cũng không phải duration **20 phút hoàn chỉnh**.
- Ta chỉ biết thời gian hoàn thành **lớn hơn hoặc bằng 20 phút**, nên đây là **right-censored time-to-event** tại cutoff.

Khi censoring đáng kể, cần mô hình time-to-event phù hợp (ví dụ Kaplan–Meier dưới assumptions censoring thích hợp), rồi xác định estimand median xử lý theo quần thể, điều kiện median có được nhận dạng và chọn bootstrap resample **đúng unit + censoring mechanism**.

**Không tự điền missing duration bằng 0, hay loại tất cả incomplete rồi báo bootstrap CI không thiên lệch**. Bootstrap một bộ dữ liệu biased chỉ tái lập bias đó.

## 31. Source QA: thời gian xử lý cần đúng mốc sự kiện

| Điều kiện | Tại sao quan trọng? |
| --- | --- |
| **Một request_id duy nhất** | Duplicate webhook có thể nhân số quan sát |
| **received_at là event nhận yêu cầu hợp lệ** | Không lẫn thời điểm mở trang |
| **decision_at là quyết định xử lý đầu tiên hợp lệ** | Không đếm retry hoặc trạng thái intermediate |
| **Thời gian tính theo UTC timestamps rồi đổi phút** | DST/timezone hiển thị không làm sai delta |
| **decision_at >= received_at** | Durations âm là sai hoặc cần audit |
| **Chưa hoàn thành có flag censoring** | Không xem thiếu event là 0 hay exclude tùy ý |
| **Chỉ một arm/request** | Nếu đổi arm giữa chừng, cần ITT/status policy |
| **Case mix và source coverage tương đương** | Khó suy “quy trình” nếu nhóm khác loại request |
| **Duration precision** | Làm tròn phút/second tạo ties, median discrete |
| **Known SLA changes** | Threshold/censoring có thể khác theo kỳ |

Những điều này là **điều kiện cần trước thống kê**. CI đẹp không thay thế lineage, source completeness và nguyên tắc đo outcome đúng.

## 32. SQL: xây duration một request, kiểm tra cardinality và incomplete

Ví dụ **PostgreSQL-style** ở mức yêu cầu thật. Giả sử:

- **eligible_requests**: một dòng trên request_id, group_label, received_at, customer_id và cờ eligible tại lúc nhận.
- **request_decision_events**: có thể nhiều events trên request_id (retry, update), nhưng first valid decision phải được chọn đúng **theo decision_at**. Có **event_id** để khử duplicate business events ở ingestion.
- **as-of cutoff** đã được chốt; nếu request chưa có valid decision tới cutoff, trạng thái **CENSORED/INCOMPLETE** cần được xử lý ở bước survival analysis hoặc sample definition riêng.

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-10-15 00:00:00+07' AS cutoff
),
dedup_events AS (
    SELECT
        d.*,
        ROW_NUMBER() OVER (
          PARTITION BY d.event_id
          ORDER BY d.ingested_at ASC
        ) AS id_rank
    FROM request_decision_events d
),
first_valid_decision AS (
    SELECT request_id, decision_at
    FROM (
        SELECT
            d.request_id,
            d.decision_at,
            ROW_NUMBER() OVER (
              PARTITION BY d.request_id
              ORDER BY d.decision_at ASC, d.event_id ASC
            ) AS request_rank
        FROM dedup_events d
        CROSS JOIN params p
        WHERE d.id_rank = 1
          AND d.event_type = 'FIRST_VALID_DECISION'
          AND d.decision_at < p.cutoff
    ) ranked
    WHERE request_rank = 1
),
request_outcomes AS (
    SELECT
        r.request_id,
        r.customer_id,
        r.group_label,
        r.received_at,
        f.decision_at,
        (f.decision_at IS NOT NULL) AS complete,
        EXTRACT(EPOCH FROM (
          f.decision_at - r.received_at
        ))/60.0 AS duration_minutes
    FROM eligible_requests r
    CROSS JOIN params p
    LEFT JOIN first_valid_decision f
      ON f.request_id = r.request_id
    WHERE r.is_eligible IS TRUE
      AND r.received_at < p.cutoff
)
SELECT
    group_label,
    COUNT(*) AS n_eligible,
    COUNT(*) FILTER (WHERE complete) AS n_completed,
    COUNT(*) FILTER (WHERE NOT complete) AS n_incomplete,
    COUNT(*) FILTER (
        WHERE complete AND duration_minutes < 0
    ) AS n_negative_durations,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY duration_minutes
    ) FILTER (WHERE complete) AS median_completed_only
FROM request_outcomes
GROUP BY group_label
ORDER BY group_label;
~~~

**Chú ý SQL:** median_completed_only chỉ dùng các durations complete, **chưa phải median của toàn bộ eligible requests** khi có censoring. Không đưa CI bootstrap hai mẫu đơn giản vào production trước khi biết **n_incomplete = 0** hoặc có phương pháp xử lý censoring được phê duyệt.

Phải kiểm tra unique **eligible_requests.request_id**, uniqueness của event_id, correctness của first-decision semantics, source watermarks và khách lặp nhiều request. CTE lọc quyết định trước cutoff; trong môi trường có backfill late event cần versioned as-of logic.

Nếu dùng **PERCENTILE_CONT** cho duration, PostgreSQL nội suy median khi n chẵn, phù hợp định nghĩa trung vị trong bài; nhưng nên ghi rõ phép đo timestamp và policy rounding để output khớp Python.

## 33. R base: ước lượng bootstrap percentile không cần package ngoài

Trong R, hàm quantile với **type=1** tương ứng inverse ECDF (đã mô tả ở phần 10). Code dùng cùng toy A/B, resample hai nhóm độc lập; **không thực thi trong bước biên soạn**.

~~~r
A <- c(12,14,15,17,18,20,70)
B <- c(8,9,10,11,12,13,50)
stopifnot(
  length(A)==7,
  length(B)==7,
  all(is.finite(A)),
  all(is.finite(B)),
  median(A)==17,
  median(B)==11
)

delta_hat <- median(A)-median(B)
set.seed(20261215)
n_resamples <- 100000
deltas <- replicate(n_resamples, {
  As <- sample(A, length(A), replace=TRUE)
  Bs <- sample(B, length(B), replace=TRUE)
  median(As)-median(Bs)
})

ci <- quantile(
  deltas,
  probs=c(.025,.975),
  type=1,
  names=FALSE
)
stopifnot(delta_hat==6)
cat("Observed median difference A-B:", delta_hat, "\n")
cat("R percentile bootstrap CI:", ci, "\n")
~~~

Một seed của R **không tạo cùng chuỗi random draws** với NumPy dù số seed giống nhau. Vì vậy R/Python có thể cho biên xấp xỉ khác ở mẫu rời rạc, nhưng phải dùng **cùng dữ liệu, cùng estimand, cùng quantile convention** và xem xét Monte Carlo stability.

## 34. Robustness: biến đổi đơn vị và log không luôn bảo toàn chênh trên thang gốc

**Chuyển phút sang giây** bằng phép nhân dương 60:

\[
\Delta_{seconds}=60\Delta_{minutes}.
\]

Nếu \(\widehat\Delta=6\) phút, điểm ước lượng = **360 giây** và percentile CI [1;10] phút đổi thành **[60;600] giây**. Đây là **biến đổi tuyến tính**, nên không cần resample lại nếu đã có exact interval.

Với **log duration**, log-transform median của mỗi nhóm có quan hệ đơn điệu, nhưng:

\[
\operatorname{median}(\log A)-\operatorname{median}(\log B)
=\log\left(\frac{\operatorname{median}(A)}
{\operatorname{median}(B)}\right)
\]

**không bằng** \(\operatorname{median}(A)-\operatorname{median}(B)\). Đẳng thức qua log ở trên áp dụng cho **phân vị trung vị khi biến đổi đơn điệu**, và cho **trung vị mẫu n lẻ** như toy; nếu n chẵn và phần mềm định nghĩa median bằng trung bình số học của hai số giữa, median(log X) nói chung **không bằng** log(median(X)). Phép biến đổi log liên quan **tỷ số trung vị**, một estimand khác. Muốn báo **% relative median change**, có thể dùng tỷ số \(m_A/m_B\) và bootstrap tỷ số (chú ý mẫu số >0), không lấy CI hiệu phút chia một số bất kỳ rồi gọi CI tỷ lệ.

## 35. Khi nào dùng trung vị, khi nào cần thêm tail metrics?

Median rất hữu ích với **thời gian xử lý lệch phải** và dễ diễn giải “mức điển hình”. Nhưng đối với vận hành:

- Median giảm nhưng **P90/P95** có thể tăng, làm một số khách chờ rất lâu.
- Median không phản ánh **tổng giờ xử lý** và chi phí lao động tốt bằng những phép tổng/mean phù hợp.
- Một SLA “95% yêu cầu được xử lý dưới 30 phút” cần **tỷ lệ đạt SLA** hoặc P95, không thể thay median.
- Nếu n quá nhỏ, median bootstrap có nhiều bậc thang; CI có thể rất thiếu ổn định.

Nên báo median cùng **n, P75/P90, tỷ lệ đáp ứng SLA, distribution/histogram, case mix và completeness**. Đừng thay thế toàn bộ đánh giá vận hành bằng một chênh trung vị duy nhất.

## 36. Bootstrap CI là thống kê mô tả có bất định, không phải tác động nhân quả

Nếu A được sử dụng vào **giờ cao điểm**, B vào **giờ vắng**, hai nhóm có thể khác nhau vì:

- Request complexity.
- Ngày trong tuần và giờ.
- Tỷ lệ khách lần đầu hoặc quay lại.
- Năng lực nhân viên/khối lượng backlog.
- Thiết bị, channel, thị trường, service level.

Bootstrap độc lập **không cân bằng confounders**, không sửa selection/measurement bias. Muốn đánh giá “B **gây** giảm median bao nhiêu”, cần một estimand treatment effect với **randomization** thích hợp, hoặc quasi-experimental design có assumptions. Nếu randomize theo customer/agent, bootstrap và confidence intervals phải tôn trọng đơn vị phân bổ.

**Một ghi chú quan trọng về thống kê nhân quả:** chênh trung vị của hai phân phối outcome khi được gán điều trị ngẫu nhiên là **quantile treatment effect ở mức phân phối**, **không** bằng median của individual treatment effects nói chung. Không diễn giải “khách điển hình tiết kiệm 6 phút” như median individual causal effect khi chỉ có group medians.

## 37. Bài tập thực hành độc lập: chênh trung vị thời gian hỗ trợ

Một nhóm chăm sóc khách hàng muốn so thời gian **từ lúc ticket được nhận hợp lệ tới phản hồi xử lý đầu tiên** giữa hai tuyến hỗ trợ **C** và **D**.

Đây là **bộ dữ liệu giả định độc lập**, không cộng với 14 request của A/B hoặc dữ liệu ghép cặp bên trên. Giả sử **5 tickets mỗi tuyến được lấy mẫu độc lập**, không trùng customer, không có censoring, có source COMPLETE, đơn vị **phút**.

| Ticket thứ tự | C (phút) | D (phút) |
| --- | ---: | ---: |
| 1 | **10** | **7** |
| 2 | **12** | **8** |
| 3 | **13** | **9** |
| 4 | **14** | **10** |
| 5 | **18** | **12** |

Tham số cần ước lượng:

\[
\Delta_{C-D}
=\operatorname{median}(T_C)
-\operatorname{median}(T_D).
\]

Nếu \(\Delta_{C-D}>0\), tuyến C có trung vị chậm hơn D. Từng dòng trong bảng **chỉ là thứ tự sắp tăng theo nhóm, không phải cặp ticket tương ứng**.

### Câu hỏi

1. Tính **median C**, **median D**, \(\widehat\Delta_{C-D}\); nêu ý nghĩa dấu và đơn vị.
2. Tính **mean C**, **mean D** và chênh mean; vì sao kết quả khác trung vị?
3. Một lần bootstrap C có các vị trí lấy lại **1,1,2,3,5**; D có vị trí **1,2,2,4,5**. Tính hai median bootstrap và \(\Delta^\star\).
4. Nêu chính xác **đơn vị resample** và vì sao không được tráo nhãn C/D để dựng sampling distribution cho chênh median theo bootstrap thông thường.
5. Viết **pseudocode/Python** thực hiện \(B=50.000\) independent resamples và percentile CI 95%, quantile inverse empirical CDF.
6. Vì mỗi nhóm có **5 giá trị phân biệt**, median bootstrap là **order statistic thứ 3**. Tính \(P(M^\star\le x_{(k)})=P(\mathrm{Binomial}(5,k/5)\ge 3)\) và xác suất tại các thứ hạng.
7. Ghép hai phân phối median bootstrap độc lập để tìm **exact conditional percentile interval**. Kiểm tra xem 0 có nằm trong khoảng không.
8. Tính **basic CI** từ percentile bounds, với point estimate ở câu 1.
9. Vì sao **100.000 bootstrap replicates không tương đương thêm 100.000 tickets thật**, và vì sao **n=5** là một giới hạn lớn?
10. Nếu C có thêm 3 ticket vẫn mở chưa phản hồi vào ngày chốt, có thể dùng nguyên 5 ticket đã hoàn tất như một random sample của toàn bộ requests không? Cần thêm thông tin gì?
11. Nếu cùng khách hàng gửi nhiều ticket ở C hoặc D, điều chỉnh đơn vị resampling ra sao?
12. Một manager nói: “CI có 0 nên hai tuyến bằng nhau”. Đây có phải kết luận hợp lệ không?
13. Một manager khác nói: “Tuyến D chắc chắn làm giảm thời gian 4 phút vì median C−D=4”. Chỉ ra ít nhất hai lỗi suy luận.
14. Viết readout 4–6 câu có **point estimate, CI, caveats và đề xuất lấy mẫu tiếp**.

**Hãy tự giải trước khi đọc đáp án.** Bài tập không yêu cầu thực thi Python trong bước tạo nội dung; các code blocks dành cho người học chạy khi thực hành trên môi trường riêng.

## 38. Đáp án đối chiếu: bộ độc lập C/D

### 38.1. Trung vị và chênh lệch

Vì mỗi nhóm n=5 (lẻ), trung vị là phần tử thứ 3:

\[
\operatorname{median}(C)=\boxed{13\ \mathrm{phút}},
\qquad
\operatorname{median}(D)=\boxed{9\ \mathrm{phút}}.
\]

\[
\boxed{\widehat\Delta_{C-D}=13-9=+4\ \mathrm{phút}}.
\]

Theo dấu C−D đã chốt, **C có trung vị mẫu chậm hơn D 4 phút**. Không đảo lại thành D−C=+4.

### 38.2. Trung bình so với trung vị

\[
\overline C=\frac{10+12+13+14+18}{5}
=\frac{67}{5}
=\boxed{13{,}4\ \mathrm{phút}},
\]

\[
\overline D=\frac{7+8+9+10+12}{5}
=\frac{46}{5}
=\boxed{9{,}2\ \mathrm{phút}}.
\]

Chênh mean \(13{,}4-9{,}2=\boxed{4{,}2\ \mathrm{phút}}\), còn chênh median là 4 phút. Khác biệt do hai statistic đo hai aspects khác nhau của phân bố; với datasets lệch mạnh hơn, chênh có thể lớn.

### 38.3. Một bootstrap replicate thủ công

C positions **1,1,2,3,5** tạo mẫu \([10,10,12,13,18]\) → median **12**.

D positions **1,2,2,4,5** tạo mẫu \([7,8,8,10,12]\) → median **8**.

\[
\boxed{\Delta^\star=12-8=+4\ \mathrm{phút}.}
\]

Lấy mẫu có hoàn lại cho phép một giá trị được chọn **nhiều lần**. Một \(\Delta^\star=4\) riêng lẻ không cung cấp CI; cần phân phối của nhiều bootstrap replicates hoặc tính phân phối điều kiện chính xác.

### 38.4. Đơn vị resample và xử lý nhãn

**5 tickets trong C** được lấy lại có hoàn lại từ 5 tickets C; **5 tickets trong D** từ 5 tickets D, **độc lập** ở mỗi vòng. Giữ labels và sizes theo thiết kế.

**Permutation/tráo nhãn** là cơ chế khác, dùng cho một null hypothesis và điều kiện exchangeability/randomization phù hợp. Nó **không** thay thế bước bootstrap phân phối ước lượng \(\Delta_{C-D}\) dưới hai quần thể nhóm đã quan sát.

### 38.5. Python tự chứa cho bài tập

~~~python
import numpy as np

c = np.array([10,12,13,14,18], dtype=float)
d = np.array([7,8,9,10,12], dtype=float)

delta_observed = np.median(c)-np.median(d)
assert delta_observed == 4

rng_ex = np.random.default_rng(20261218)
reps_ex = 50_000
ii_c = rng_ex.integers(
    0, len(c), size=(reps_ex, len(c))
)
ii_d = rng_ex.integers(
    0, len(d), size=(reps_ex, len(d))
)
boot_delta_cd = (
    np.median(c[ii_c], axis=1)
    - np.median(d[ii_d], axis=1)
)
ci_cd = np.quantile(
    boot_delta_cd, [.025,.975],
    method="inverted_cdf"
)
print("Median C-D:", delta_observed)
print("Percentile CI from 50k draws:", ci_cd)
~~~

Kết quả Monte Carlo finite B **thường gần [0;9] phút**; để xác nhận **exact conditional quantiles**, dùng công thức order-statistic bên dưới. Không hard-code assert CI của finite random draws luôn bằng [0,9].

### 38.6. Xác suất của median bootstrap với n=5

Vì median sample bootstrap là **thống kê thứ tự thứ 3**, với rank \(k\):

\[
F^\star_k
=P\{\mathrm{Binomial}(5,k/5)\ge3\}.
\]

Mass tại thứ hạng k là \(F^\star_k-F^\star_{k-1}\). Kết quả:

| Rank k | 1 | 2 | 3 | 4 | 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Median bootstrap PMF | **0,05792** | **0,25952** | **0,36512** | **0,25952** | **0,05792** |

Các xác suất cộng bằng 1. C và D cùng có phân phối xác suất theo **rank**, nhưng các giá trị median cụ thể khác nhau theo hai bộ durations.

### 38.7. Exact conditional percentile 95% CI

Phân phối hiệu hai median độc lập có xác suất:

\[
P(\Delta^\star=v)
=\sum_{x-y=v}P(M_C^\star=x)P(M_D^\star=y).
\]

Sau khi ghép các khả năng:

- \(F_{\Delta^\star}(-2)\approx0{,}003355\).
- \(F_{\Delta^\star}(0)\approx0{,}033418\).
- \(F_{\Delta^\star}(8)\approx0{,}960466\).
- \(F_{\Delta^\star}(9)\approx0{,}981614\).

Vì quantile được định nghĩa bởi inverse CDF, ta có:

\[
\boxed{
Q^\star_{.025}=0,\qquad Q^\star_{.975}=9.
}
\]

\[
\boxed{CI^\star_{percentile,95\%}=[0;\ 9]\ \mathrm{phút}.}
\]

**0 nằm trong khoảng này**, nhưng đây không có nghĩa xác suất hai quần thể bằng nhau đã được chứng minh, cũng không có nghĩa hai nhóm tương đương theo **equivalence margin**. Chỉ cho biết phương pháp bootstrap toy không tách rõ khỏi 0 với mức CI danh nghĩa, và coverage thật ở n=5 cần được nghi ngờ.

### 38.8. Basic CI

\[
CI_{basic}
=\left[
2(4)-9,\ 2(4)-0
\right]
=\boxed{[-1;\ 8]\ \mathrm{phút}}.
\]

Basic CI **khác percentile CI**, và cũng chứa 0. Đừng gọi [−1;8] là output của percentile method; ghi đúng tên phương pháp.

### 38.9. Tại sao tăng B không thay thế tăng n?

Bootstrap resamples chỉ gồm **5 durations gốc của mỗi nhóm**. Khi B tăng, ta giảm lỗi **Monte Carlo quantile approximation**, không biết thêm về **vùng duration chưa từng quan sát**, đặc biệt khi có unseen tail/case mix. Discrete empirical median có ít giá trị khả dĩ; nominal CI coverage có thể không đúng 95%.

Để tăng precision thật, thu thập thêm **independent tickets hoặc clusters**, đa dạng ngày/ca/channel, giữ measurement contract; có thể dùng simulation dựa trên pilot để lập kế hoạch cỡ mẫu cho median-difference estimand.

### 38.10. Còn yêu cầu mở hoặc khách lặp

Nếu C có 3 tickets vẫn chờ phản hồi, chỉ chọn 5 completed tickets có thể bị **completion-time selection bias**. Cần biết received_at, cutoff, status và thời gian đã chờ, có **censoring-aware method** nếu cần suy median của tất cả eligible tickets. Không tự coi 3 tickets là 0 hoặc loại chúng rồi giả định independent random sampling.

Nếu cùng customer có nhiều tickets, bootstrap **theo customer clusters** (giữ mọi tickets của khách được resample) hoặc thiết kế thích hợp, không bootstrap từng ticket như iid khi within-user correlation có ý nghĩa.

### 38.11. Diễn giải CI và quan hệ nhân quả

Phát biểu **“CI có 0 nên hai tuyến bằng nhau”** là sai. Không đủ bằng chứng phân biệt khác **không bằng** chứng về equivalence; để kết luận tương đương, cần **margins thực tế định trước** và thiết kế/CI method có đủ precision.

Phát biểu **“D chắc chắn làm giảm thời gian 4 phút”** cũng sai, vì:

1. **+4 phút là sample statistic**, không phải sự thật chắc chắn về quần thể.
2. **Nhóm C/D không randomize** trong toy, nên có thể khác case mix.
3. **Mẫu chỉ 5+5**, bootstrap median CI coverage có thể kém.
4. Còn cần kiểm tra SLA/P90, censoring, customer clustering nếu báo vận hành.

### 38.12. Readout mẫu

> “Ở bộ dữ liệu giả định 5 tickets độc lập mỗi tuyến, trung vị C là **13 phút** và D là **9 phút**, chênh **C−D=+4 phút**. Theo nonparametric percentile bootstrap với quantile inverse CDF, phân phối bootstrap có điều kiện chính xác trên mẫu nhỏ cho khoảng **[0;9] phút**; 50.000 draws có thể xấp xỉ khoảng này với dao động Monte Carlo. Khoảng chứa 0 và vì n rất nhỏ, **không nên** coi đây là chứng minh hai tuyến bằng nhau hay tuyến D tốt hơn do bản thân quy trình. Để ra quyết định, cần thu thêm các tickets đại diện, kiểm tra request mix, censoring và customer clusters; nếu mục tiêu causal, dùng phân bổ/đối chứng phù hợp.”

## 39. Bài kiểm tra bổ sung: paired estimand và bootstrap unit

Một nhóm khác theo dõi **5 tác vụ giống nhau trước và sau cải tiến**:

| Task pair | Before (phút) | After (phút) |
| --- | ---: | ---: |
| T1 | 9 | 8 |
| T2 | 14 | 10 |
| T3 | 18 | 15 |
| T4 | 40 | 24 |
| T5 | 25 | 20 |

Hãy tính:

1. Median Before−Median After.
2. Median of five within-pair differences.
3. Vì sao hai kết quả khác nhau dù cùng dữ liệu?
4. Phải resample như thế nào để dựng CI cho từng estimand?

**Đáp án:** Median Before là **18**, median After là **15**, nên **chênh marginal medians = 3 phút**. Chênh từng cặp **1,4,3,16,5**, median của chúng là **4 phút**. Hai estimands khác vì phép median phi tuyến, và **cả hai** đều phải bootstrap **5 cặp nguyên vẹn** nhưng statistic tính trên mỗi replicate khác nhau. Không resample cột Before và cột After độc lập.

## 40. Khi mẫu nhỏ: cần cân nhắc điều gì ngoài percentile bootstrap?

Bootstrap median có thể cho khoảng dễ tính nhưng **không đảm bảo nominal coverage** ở n=5 hoặc n=7. Những lựa chọn cần cân nhắc:

| Tình huống | Hướng xem xét | Giới hạn |
| --- | --- | --- |
| **Rất ít quan sát, dữ liệu liên tục iid** | Khoảng dựa trên **order statistics/sign-test inversion** cho từng median | CI cho **hiệu hai median** cần phương pháp kết hợp phù hợp; không tự coi hiệu hai CI là CI đúng 95% |
| **Hai mẫu độc lập đủ lớn** | Percentile/bootstrap-t/BCa hoặc phương pháp asymptotic quantile | Density tại median và regularity assumptions |
| **Mẫu lệch, có ties/điểm mass** | Exact/discrete-aware hoặc simulation coverage cho phân phối plausible | Không có giải pháp phân phối tự do thần kỳ |
| **Cùng đối tượng trước/sau** | Paired bootstrap theo đúng statistic | Median of differences khác diff of medians |
| **Số clusters nhỏ** | Thu thêm clusters, small-sample-adjusted design inference | Cluster bootstrap thông thường có thể không tin cậy |
| **Có censoring** | Survival quantile estimation và resampling censoring-aware | Median có thể không nhận dạng nếu chưa đủ người hoàn thành |
| **Cần kiểm định không kém hơn/tương đương** | Pre-specified practical margin, valid one-/two-sided CI | CI chứa 0 không là bằng chứng equivalence |
| **Cần tác động nhân quả** | Randomization/causal design cho distributional quantile effect | Bootstrap không thay treatment assignment |

**Không lấy CI cho từng median A và B rồi “lấy cận trên A trừ cận dưới B” mà mặc định được CI 95% cho chênh.** Covariance, mức phủ đồng thời, cách phối hợp khoảng và sampling design phải được xét. Trong tình huống mẫu rất nhỏ, báo **point estimate, sample distribution và sensitivity** minh bạch có thể hữu ích hơn tuyên bố quá chắc chắn.

## 41. Sơ đồ lựa chọn bootstrap theo thiết kế dữ liệu

~~~mermaid
flowchart TD
    A["Câu hỏi: chênh median nào? A-B hay paired differences?"] --> B["Định nghĩa sampling unit, thời gian, median convention"]
    B --> C["QA outcome, ID, completeness, censoring và group labels"]
    C --> D{"Có requests chưa hoàn thành/censored?"}
    D -->|"Có"| E["Survival quantile hoặc thiết kế xử lý censoring"]
    D -->|"Không"| F{"Hai nhóm độc lập hay có ghép cặp?"}
    F -->|"Paired"| G["Resample nguyên cặp, chọn statistic"]
    F -->|"Independent"| H{"Nhiều request cùng customer/agent?"}
    H -->|"Có"| I["Cluster bootstrap đúng sampling unit"]
    H -->|"Không"| J["Bootstrap trong từng nhóm độc lập"]
    G --> K["Distribution của statistic*"]
    I --> K
    J --> K
    K --> L["Percentile CI, seed/B/method đã versioned"]
    L --> M{"Support, n, ties và diagnostics hợp lệ?"}
    M -->|"Không"| N["Sensitivity, thêm dữ liệu, method phù hợp"]
    M -->|"Có"| O["Readout kèm limitations và next step"]
    E --> O
    N --> O
~~~

Sơ đồ là hướng dẫn chọn **kỹ thuật uncertainty**, không thay thế việc kiểm chứng cơ chế lấy mẫu và business question. Với observational group labels, ngay cả CI rất hẹp vẫn **không là causal evidence**.

## 42. Những sai lầm thường gặp khi bootstrap chênh trung vị

| Sai lầm | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| **Lấy mean A−mean B thay cho median difference** | Đổi estimand và nhạy với outliers | Tính median từng nhóm trước |
| **Tính median của mọi pairwise A−B** | Không bằng median A−median B nói chung | Chốt statistic và sampling design |
| **Ghép A1/B1 chỉ vì nằm cùng hàng bảng** | Biến hai nhóm độc lập thành cặp giả | Chỉ ghép khi có pair ID thật |
| **Resample 14 observations gộp lại** | Xóa phân phối riêng mỗi arm | Sample independently within arm |
| **Bootstrap A và B cùng chỉ số random** | Thêm tương quan nhân tạo khi independent | Hai independent index draws |
| **Resample before/after riêng khi paired** | Phá cấu trúc within-pair | Sample pair IDs chung |
| **Nhiều request cùng user nhưng iid bootstrap** | SE có thể quá hẹp | Customer-cluster/bootstrap phù hợp |
| **Bootstrap 100k lần coi như có n=100k** | Chỉ lặp lại dữ liệu cũ | Tăng independent sample units |
| **Dùng 100 replicates để tin 2,5% percentile** | Biên không ổn định do MC error | Tăng B và kiểm tra seed |
| **Không ghi seed/B/quantile method** | Khó tái lập và so kết quả | Version full analytic contract |
| **NumPy default linear quantile = exact discrete inverse CDF** | Hai quy ước khác nhau | Ghi method="inverted_cdf" |
| **Tự chọn percentile/basic/BCa sau khi thấy dấu** | Selective reporting | Pre-specify primary method |
| **BCa NaN vẫn báo một interval** | Degenerate jackknife/distribution | Xử lý cảnh báo và sensitivity |
| **Vẽ histogram rồi gọi posterior** | Frequentist bootstrap không phải posterior | Gọi bootstrap sampling approximation |
| **CI 95% nghĩa P(true delta trong interval)=95%** | Nhầm diễn giải tần suất | Phân biệt repeated-sampling coverage |
| **CI có 0 chứng minh hai nhóm bằng nhau** | Failure to reject ≠ equivalence | Predefined equivalence margin |
| **CI không có 0 luôn tương đương p<0,05 test bất kỳ** | CI/test có thể không dual | Match method/null/design |
| **Mann–Whitney mặc định kiểm định equality of medians** | Rank tests cần assumptions diễn giải | Chốt null/estimand cụ thể |
| **Outlier lớn bị xóa không có lý do** | Thay đổi population/sample selection | QA event và sensitivity |
| **Completed-only khi còn pending requests** | Right-censoring selection bias | Time-to-event method |
| **Missing duration được điền 0** | Tạo thời gian xử lý giả thấp | UNKNOWN/censoring flag |
| **Datetime khác timezone bị trừ sai** | Duration âm/lệch | Chuẩn hóa UTC event timestamps |
| **Một decision retry đếm nhiều requests** | Nhân sample size | Stable request/event ID và dedup |
| **Median từ n chẵn luôn là một observed value** | Có thể trung bình hai số giữa | Ghi median convention |
| **Log CI diff được gọi CI phút** | Khác đơn vị và estimand | Rõ additive vs ratio metric |
| **Percentile discrete có coverage luôn đúng 95%** | n nhỏ, atoms/ties làm coverage lệch | Diagnostics, sample size, alternatives |
| **Cùng quy trình nhưng case mix khác bị gọi causal lift** | Selection/confounding không được giải quyết | Balanced design/counterfactual |
| **Chỉ xem median, bỏ P95/SLA** | Che long-tail customer experience | Nhiều KPI đúng mục tiêu |
| **Nhiều KPI/nhóm nhưng CI 95% không chỉnh** | Multiple comparisons risk | Predefine primary, multiplicity policy |
| **Không công bố sample size và complete share** | Không biết precision/selection | n, censoring, group composition |

## 43. Mẫu báo cáo một trang cho Product, Operations và Data

| Trường báo cáo | Kết quả bộ ví dụ A/B giả định |
| --- | --- |
| **Business question** | Chênh thời gian xử lý trung vị giữa quy trình A và B |
| **Metric** | First valid request-to-decision duration, **phút** |
| **Estimand** | Median(A) − Median(B) |
| **Design trong toy** | Hai mẫu **độc lập**, không ghép cặp, không censoring |
| **Số quan sát** | **A n=7**, **B n=7** |
| **Quan sát A** | 12, 14, 15, 17, 18, 20, 70 |
| **Quan sát B** | 8, 9, 10, 11, 12, 13, 50 |
| **Trung vị A/B** | **17 / 11 phút** |
| **Chênh mẫu** | **A−B=+6 phút** |
| **Phương pháp CI chính** | Nonparametric independent bootstrap, **percentile 95%** |
| **Quantile convention** | Inverse empirical CDF, **2,5% và 97,5%** |
| **Conditional exact toy CI** | **[1; 10] phút**, từ phân phối bootstrap có điều kiện |
| **Finite Monte Carlo** | Gợi ý **B=100.000**, seed lưu với code; biên có thể dao động |
| **Basic CI để sensitivity** | **[2; 11] phút**, khác phương pháp chính |
| **Giới hạn** | n=7+7, percentile median coverage không được bảo đảm; unknown population sampling |
| **Không được suy** | “B gây giảm 6 phút” hay “95% probability true delta nằm trong khoảng” |
| **Next checks** | Source completeness, case mix, customer clustering, outstanding/censored requests, P90/SLA |
| **Đề xuất tiếp** | Thu thêm sample/cluster đại diện và nghiên cứu thiết kế gán ngẫu nhiên nếu cần causal |

Một readout tốt:

> “Trong bộ dữ liệu giả định có **7 yêu cầu ở A và 7 ở B**, trung vị thời gian quyết định đầu tiên là **17 phút** so với **11 phút**, chênh **A−B=+6 phút**. Bootstrap percentile 95% dựa trên empirical distribution hai nhóm, theo quantile inverse CDF, cho **[1;10] phút** trong phép đối chiếu chính xác có điều kiện của toy. Vì n mỗi nhóm rất nhỏ, khoảng này **không bảo đảm 95% coverage thật**, và cũng chưa xử lý khả năng hai quy trình có nhóm yêu cầu khác nhau. Trước khi khẳng định B thực sự tốt hơn trong vận hành, cần kiểm tra request/censoring logs, customer clusters, case mix và SLA/P90; muốn kết luận tác động, cần thiết kế có đối chứng.”

**Không chuyển 6 phút thành phần trăm tiết kiệm mà không nêu denominator và estimand tỷ lệ.** Nếu business question là tỷ lệ giảm thời gian điển hình, hãy định nghĩa tỷ số median hoặc phần trăm theo baseline, tính CI phù hợp trên statistic mới.

## 44. Checklist nghiệm thu trước khi công bố bootstrap CI chênh trung vị

### 44.1. Câu hỏi kinh doanh và đại lượng cần báo

- [ ] Đã xác định rõ **Median(A)−Median(B)**, dấu, đơn vị và target population.
- [ ] Biết “thời gian thấp hơn tốt hơn” hay KPI có chiều ngược.
- [ ] Không nhầm chênh mean, chênh marginal medians và median paired differences.
- [ ] Nếu muốn tỷ số hoặc % improvement, chọn statistic tương ứng, không ép chênh phút thành %.
- [ ] Có xem P75/P90/SLA hoặc guardrails nếu median không mô tả toàn bộ chất lượng.

### 44.2. Dữ liệu và thiết kế

- [ ] Tất cả durations theo cùng start/end event semantics, UTC/timezone, đơn vị phút.
- [ ] Không có duplicate request_id, outcome retry trùng hay arm label sai.
- [ ] Nhãn group được xác định trước outcome và không bị thay tùy theo thành công.
- [ ] Source completeness/late events được kiểm tra.
- [ ] Incomplete requests có censoring flag; không điền 0 hoặc drop tùy ý.
- [ ] Đã audit durations âm, cực lớn và outliers trước khi quyết định xử lý.
- [ ] Chốt independent, paired, cluster, stratified hay time-block sampling design.
- [ ] Với nhiều request/user hoặc task/agent, định nghĩa independent unit chính xác.
- [ ] Có sample size \(n_A,n_B\) hoặc số pairs/clusters và balance diagnostics.
- [ ] Phân khúc case mix, demand level và timeframe có được xem để tránh diễn giải sai.

### 44.3. Bootstrap và phương pháp khoảng

- [ ] Từng independent arm được lấy mẫu có hoàn lại **trong arm của mình**.
- [ ] Mỗi replicate giữ sample size của arm như thiết kế, trừ cluster-bootstrap quy ước khác.
- [ ] Paired bootstrap giữ nguyên cặp và tính đúng statistic đã chốt.
- [ ] Cluster/bootstrap theo thời gian phù hợp với thực tế dependence.
- [ ] Dùng cùng estimand trên original sample và mọi resamples.
- [ ] CI method được chọn trước: **percentile/basic/BCa**, không chọn sau khi thấy kết quả.
- [ ] \(\alpha=0{,}05\), hai phía, lấy percentiles 0,025 và 0,975 nếu percentile.
- [ ] Ghi quantile convention (inverse empirical CDF hay linear interpolation).
- [ ] Ghi B, random seed, phiên bản code/thư viện, data snapshot.
- [ ] Có stability check theo B/seed và diagnostic của bootstrap distribution.
- [ ] Với n nhỏ, ties/atoms hoặc rare extremes, đánh giá coverage limitation và alternatives.
- [ ] Không coi B lớn là sample size lớn.
- [ ] Không dùng BCa khi jackknife degenerate mà không ghi cảnh báo.

### 44.4. Diễn giải và quyết định

- [ ] Công bố point estimate, CI, n, đơn vị, thiết kế và dữ liệu giả định/thực tế.
- [ ] Phân biệt conditional empirical bootstrap CI và actual repeated-sampling coverage.
- [ ] Không diễn giải 95% CI như xác suất posterior của một fixed parameter.
- [ ] CI bao gồm 0 không tự là bằng chứng equivalence.
- [ ] CI không bao gồm 0 không thay kiểm định bất kỳ nếu method/test không dual.
- [ ] Không tự gắn nhãn causal khi không có randomization hoặc assumptions xác đáng.
- [ ] Kết luận có **thực tiễn kinh doanh**: +6 phút có đáng kể với SLA/cost không?
- [ ] Nếu so nhiều cohorts/arms/KPIs, có primary estimand và multiplicity policy.
- [ ] Có kế hoạch thu thêm independent sampling units nếu n/cluster quá ít.
- [ ] Có owner chịu trách nhiệm metric, method version, kiểm định nguồn và review date.

## 45. Kết luận: bootstrap trung vị cần đúng cả estimand lẫn đơn vị lấy mẫu

Với hai mẫu độc lập, thống kê gốc là:

\[
\boxed{
\widehat\Delta
=\operatorname{median}(A)-\operatorname{median}(B)
=17-11=+6\ \text{phút}.
}
\]

Bootstrap tạo nhiều lần:

\[
\widehat\Delta^\star_b
=\operatorname{median}(A_b^\star)
-\operatorname{median}(B_b^\star),
\]

trong đó **mỗi nhóm lấy lại có hoàn lại và độc lập**, với cùng cỡ mẫu ban đầu. Percentile CI dùng hai quantiles của \(\widehat\Delta^\star\), không phải quantiles của dữ liệu gốc hoặc hai CI median làm trừ trực tiếp.

Trong bộ dữ liệu giả định, **95% percentile bootstrap conditional interval [1;10] phút** theo quantile inverse CDF là một **minh họa tính toán có thể kiểm tra chính xác**. Nhưng nó **không bảo đảm 95% coverage trên quần thể** khi chỉ có n=7+7, chưa chứng minh tính đại diện, độc lập, không thiếu dữ liệu hay quan hệ nhân quả.

**Ghi nhớ:** **Ước lượng khoảng tin cậy bootstrap cho chênh lệch trung vị phải bắt đầu bằng estimand rõ ràng; resample đúng independent group, pair hay cluster; tính statistic ở từng replicate; công bố method, quantile, B, seed và diagnostics; cuối cùng diễn giải giới hạn lấy mẫu, censoring, sample size và ý nghĩa kinh doanh.** Kết quả bootstrap tốt không thay thế dữ liệu tốt hoặc thiết kế đánh giá phù hợp.
