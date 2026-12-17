# Thiết kế kiểm định tương đương với biên chênh lệch có ý nghĩa thực tế

Một nhóm kỹ thuật chuẩn bị chuyển luồng đặt thuê thiết bị sang phiên bản mới. Câu hỏi không phải “phiên bản mới có **nhanh hơn** không?” mà là: **“Sau khi thay hệ thống, thời gian hoàn tất một đơn có còn đủ gần với bản cũ để xem như không thay đổi đáng kể về vận hành?”** Nếu chỉ chạy kiểm định sự khác biệt thông thường và thấy `p > 0.05`, nhóm có thể tuyên bố “hai phiên bản tương đương”. Đó là một kết luận **không hợp lệ**: không đủ bằng chứng về khác biệt có thể chỉ do dữ liệu quá ít hoặc độ biến động quá lớn.

Để kiểm tra mức **tương đương thực tế (practical equivalence)**, nhóm cần thống nhất trước **biên chênh lệch có ý nghĩa thực tế** rồi sử dụng một kiểm định được thiết kế để tìm **bằng chứng rằng hiệu ứng nằm trong biên đó**. Cách tiếp cận phổ biến là **TOST – Two One-Sided Tests** (*hai kiểm định một phía*). Đây là nội dung của bài học **“Thiết kế kiểm định tương đương với biên chênh lệch có ý nghĩa thực tế”** trong chương **Kiểm định nâng cao** của học phần **DATA_ANALYTICS**.

Học phần DATA_ANALYTICS hướng đến việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Trong bài này, ta thực hành **định nghĩa đại lượng cần so sánh, ấn định biên tương đương, chọn thiết kế mẫu, lập giả thuyết đúng hướng, tính TOST, đọc khoảng tin cậy và báo cáo kết quả không phóng đại**.

**Ghi nhớ từ đầu:** “Không phát hiện sự khác biệt” **không đồng nghĩa** “đã chứng minh đủ gần”. Tương đương thống kê luôn là **tương đương trong một biên đã được biện minh**, đối với **một đại lượng đích và một quần thể đã xác định**, dưới các giả định của phép kiểm định.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **kiểm định khác biệt**, **kiểm định tương đương** và **kiểm định không kém hơn (non-inferiority)**.
2. Định nghĩa đúng **estimand**: ai được so sánh, phép đo gì, chênh lệch theo hướng nào, ở thời điểm nào.
3. Đề xuất và biện minh **biên tương đương `−Δ` đến `+Δ`** bằng tác động thực tế, không chọn biên sau khi thấy dữ liệu.
4. Viết đúng cặp giả thuyết của **TOST** với hai kiểm định một phía ở mức `α`.
5. Kiểm tra tính tương đương bằng **khoảng tin cậy hai phía `100(1−2α)%`** cho cùng đại lượng; hiểu tại sao với `α=0.05` thường dùng **CI 90%**.
6. Tính TOST cho **hai nhóm độc lập** bằng Python/SciPy, đối soát thống kê `t`, bậc tự do, p-value và khoảng tin cậy.
7. Nhận diện khi nào cần **thiết kế ghép cặp**, **thử nghiệm theo cụm**, thang **log/tỷ số** hoặc thước đo bền vững thay vì áp dụng một t-test máy móc.
8. Thiết kế cỡ mẫu dựa trên **biên, độ biến động, hiệu ứng kỳ vọng, α và power**, đồng thời xét dữ liệu thiếu và nhiều tiêu chí.
9. Trình bày đúng các kết quả “tương đương”, “không kết luận được” và “có khác biệt”, tránh suy luận nhân quả khi thiết kế không cho phép.

## 2. Tại sao kiểm định khác biệt thông thường không đủ?

Với hai phiên bản A và B, ký hiệu chênh lệch trung bình quần thể:

\[
\delta=\mu_B-\mu_A.
\]

**Kiểm định khác biệt hai phía** thường đặt:

\[
H_0:\delta=0,\qquad H_1:\delta\ne0.
\]

Nếu `p≥0.05`, ta **không bác bỏ** giả thuyết không khác biệt tuyệt đối; **không được chấp nhận rằng `δ=0` đã được chứng minh**.

Ví dụ: với 4 người mỗi nhóm, thời gian hoàn tất dao động rất lớn; chênh lệch 30 giây có thể cho p-value không nhỏ. Việc không bác bỏ `δ=0` chỉ nói dữ liệu chưa đủ mạnh để bác bỏ điểm 0 theo phép thử, **không nói 30 giây nhỏ về nghiệp vụ**.

Kiểm định tương đương **đảo lại câu hỏi**:

> Có đủ bằng chứng cho rằng `δ` nằm hoàn toàn trong một **vùng được chấp nhận trước** về mặt thực tế hay không?

Nếu một thay đổi trong khoảng **−10 đến +10 giây** được xác định trước là đủ nhỏ, mục tiêu là chứng minh sự khác biệt nằm **bên trong** khoảng ấy, thay vì chỉ không phát hiện sự khác biệt với 0.

### 2.1. Ba câu hỏi, ba loại giả thuyết

| Mục tiêu | Câu hỏi | Ví dụ | Kiểu kiểm định |
|---|---|---|---|
| **Khác biệt (difference)** | Có bằng chứng chênh lệch khác 0? | “Thời gian của bản B có khác bản A?” | Hai phía `δ=0` |
| **Tương đương (equivalence)** | Có bằng chứng chênh lệch **đủ nhỏ theo cả hai chiều**? | “Bản B không nhanh/chậm hơn A quá mức ±10 giây?” | TOST, hai biên |
| **Không kém hơn (non-inferiority)** | B có kém A quá một ngưỡng theo **chiều bất lợi** không? | “B không chậm hơn A quá 10 giây?” | Một phía với một biên |
| **Vượt trội (superiority)** | B cải thiện so với A theo một hướng? | “B nhanh hơn A?” | Một phía/hai phía theo kế hoạch |

**Đừng dùng equivalence khi câu hỏi thật chỉ là không kém hơn.** Nếu phiên bản B nhanh hơn rất nhiều, thay đổi ấy có thể là **tốt** cho người dùng nhưng **không nằm trong vùng ±10 giây**; đó không phải thất bại kinh doanh, mà là dấu hiệu mục tiêu phù hợp hơn có thể là non-inferiority hoặc superiority. Cần thống nhất **mục tiêu nghiên cứu** trước khi nhìn kết quả.

## 3. Bước quan trọng nhất: định nghĩa estimand và biên thực tế

### 3.1. Estimand của ví dụ

Giả sử mục tiêu là giữ **khả năng so sánh thời gian hoàn tất đơn** khi triển khai luồng mới. Ta định nghĩa:

| Thành phần | Định nghĩa trong ví dụ |
|---|---|
| **Đối tượng** | Những người tham gia thử nghiệm đủ điều kiện, mỗi người đóng góp một lần đặt thuê |
| **Can thiệp/nhóm** | Phiên bản **A (cũ)** hoặc **B (mới)**, được phân ngẫu nhiên |
| **Biến kết quả** | Số giây từ lúc bắt đầu luồng đặt đến khi **xác nhận thành công** |
| **Đơn vị** | **Giây**, thời gian càng nhỏ càng nhanh |
| **Thời điểm** | Một kỳ thử nghiệm đã được chốt trước |
| **Đại lượng so sánh** | `δ = mean(B) − mean(A)`, tính bằng giây |
| **Chiều hiệu ứng** | `δ>0`: B chậm hơn; `δ<0`: B nhanh hơn |
| **Biên tương đương** | `−10 < δ < +10` giây |
| **Mức kiểm định** | Mỗi kiểm định một phía ở `α=0.05` |

**Định nghĩa chỉ nhằm học tập.** Không có dữ liệu hoặc tiêu chuẩn sản phẩm thực nào trong đề bài quy định ±10 giây là ngưỡng đúng; **biên này là quyết định minh họa được giả định là đã chốt trước phân tích**.

### 3.2. Chọn biên `Δ` từ ý nghĩa thực tế, không từ p-value

Giả sử các bên liên quan thống nhất: với mục tiêu **bảo toàn trải nghiệm trong đợt chuyển hệ thống**, mức chênh lệch trung bình **từ 10 giây trở lên theo bất kỳ hướng nào** được coi là thay đổi đủ lớn để cần điều tra và báo cáo như một thay đổi đáng kể. Khi đó `Δ=10` giây là ví dụ về **smallest effect size of interest (SESOI)** hoặc **giới hạn chấp nhận thực tế** cho estimand đã chọn.

Quy trình chốt biên đáng tin:

1. **Xác định thiệt hại/ảnh hưởng**: thêm 10 giây có ảnh hưởng tới bỏ dở, khối lượng hỗ trợ hoặc SLA không?
2. **Xét nhu cầu đo lường**: thiết bị, luồng và log có đo chênh lệch chính xác tới 1 giây không?
3. **Kiểm tra sự nhất quán với sản phẩm**: biên chấp nhận theo trung bình có đủ, hay còn phải kiểm tra P95 và tỷ lệ bỏ dở?
4. **Ghi nguồn ra quyết định**: họp với owner, tiêu chuẩn chất lượng, số liệu pilot trước nghiên cứu nếu có.
5. **Ghi đơn vị, hướng, thời điểm và phiên bản biên** trong kế hoạch thử nghiệm **trước** khi mở kết quả so sánh.
6. **Kiểm tra tính khả thi về cỡ mẫu**; nếu thiếu lực thống kê, cần thêm quan sát hoặc xác định lại mục tiêu, **không nới biên sau khi thấy p-value**.

**Không chọn `Δ=2×SD` chỉ vì muốn tính dễ.** SD mô tả độ dao động; không xác định mức thay đổi **có ý nghĩa đối với khách hàng**. Có thể dùng SD để **lập cỡ mẫu**, nhưng ngưỡng thực tế phải có lý do nghiệp vụ độc lập.

### 3.3. Biên tuyệt đối và biên tương đối

| Loại biên | Ví dụ | Khi phù hợp |
|---|---|---|
| **Tuyệt đối** | `−10` đến `+10` giây | Chênh lệch số giây có ý nghĩa ổn định giữa nhóm |
| **Tương đối** | Tỷ số trung bình B/A từ `0.95` đến `1.05` | Mức thay đổi theo phần trăm quan trọng hơn số đơn vị |
| **Bất đối xứng** | `−5 < δ < +10` giây | Hai hướng có mức chấp nhận khác nhau và được biện minh trước |
| **Theo phân khúc** | Mỗi nhóm thiết bị có ngưỡng khác nhau | Khi quần thể có chính sách/ngưỡng vận hành khác nhau |

**Tỷ lệ 5% không luôn tương đương biên ±5% trên thang chênh lệch tuyệt đối.** Nếu dùng thang log, cần đặc tả rõ tham số:

\[
\theta=\log\left(\frac{\mu_B}{\mu_A}\right),
\]

với `\mu_A,\mu_B>0`. Biên cho `\theta` là `[\log(L),\log(U)]` nếu mục tiêu là tỷ số `\mu_B/\mu_A\in(L,U)`. Không lẫn với chênh lệch trung bình **của log thời gian**, vốn liên quan tới **tỷ số trung bình hình học** chứ không nhất thiết tỷ số trung bình số học.

### 3.4. Biên cho trung bình không tự kiểm soát phần đuôi

Hai phiên bản có thể có **mean tương đương ±10 giây**, nhưng bản B có nhiều phiên cực chậm hơn. Tương đương trung bình **không chứng minh tương đương phân phối, P95, tỷ lệ lỗi, tính an toàn hay trải nghiệm của mọi phân khúc**.

Nếu rủi ro nghiệp vụ nằm ở P95 latency hoặc tỷ lệ thất bại, cần thiết kế **tiêu chí riêng** và phương pháp phù hợp; không được gọi kiểm định mean TOST là phép kiểm chứng toàn bộ trải nghiệm.

## 4. Đặt giả thuyết tương đương đúng chiều

Với biên đối xứng `−Δ` và `+Δ`, `Δ>0`:

\[
\begin{aligned}
H_0 &: \delta\le-\Delta\quad\text{hoặc}\quad\delta\ge+\Delta,\\
H_1 &: -\Delta<\delta<+\Delta.
\end{aligned}
\]

**Giả thuyết gốc của equivalence là “chưa đủ gần”**, chứa cả hai vùng bên ngoài. Mục tiêu là tìm đủ bằng chứng bác bỏ **cả hai** khả năng không tương đương.

TOST thực hiện:

**Kiểm định biên dưới:**

\[
H_{0,L}:\delta\le-\Delta
\quad\text{đối lại}\quad
H_{1,L}:\delta>-\Delta.
\]

**Kiểm định biên trên:**

\[
H_{0,U}:\delta\ge+\Delta
\quad\text{đối lại}\quad
H_{1,U}:\delta<+\Delta.
\]

Chỉ kết luận tương đương khi **cả hai kiểm định một phía bác bỏ giả thuyết gốc**, mỗi kiểm định tại `α`. P-value tổng hợp thường báo:

\[
p_{\mathrm{TOST}}=\max(p_L,p_U).
\]

Quy tắc ra quyết định:

\[
p_{\mathrm{TOST}}<\alpha
\quad\Longrightarrow\quad
\text{đủ bằng chứng tương đương theo biên đã chốt}.
\]

Tại ranh giới đúng `p=\alpha`, một số phần mềm dùng `≤` và làm tròn có thể gây khác biệt nhỏ; báo p chưa làm tròn cùng quy tắc tiền đăng ký, tránh quyết định từ `p=0.05` đã làm tròn.

### 4.1. Vì sao không cần chia `α/2` cho hai kiểm định?

TOST là **intersection–union test**: chỉ tuyên bố tương đương khi **đều vượt qua** hai kiểm định một phía. Dưới giả thuyết gốc gộp, **ít nhất một** giả thuyết gốc thành phần đúng. Vì vậy yêu cầu bác bỏ cả hai ở cùng mức `α` khống chế xác suất tuyên bố tương đương sai ở mức mục tiêu trong điều kiện mô hình.

Không áp dụng chia Bonferroni `α/2` **chỉ vì nhìn thấy hai kiểm định**. Nhưng nếu dự án có **nhiều tiêu chí, nhiều nhóm hoặc nhiều lần nhìn dữ liệu** với quy tắc công bố phức tạp, cần có chiến lược kiểm soát sai lầm phù hợp; nguyên tắc TOST một metric không tự giải quyết mọi multiplicity.

## 5. Mối quan hệ TOST và khoảng tin cậy 90%

Nếu hai kiểm định một phía dùng **cùng mô hình, cùng SE, cùng thang đo** và `α=0.05`, TOST tương đương với yêu cầu **CI hai phía `100(1−2α)% = 90%`** của `\delta` **nằm hoàn toàn bên trong** `(−Δ,+Δ)`.

\[
\boxed{
\mathrm{CI}_{90\%}(\delta)
\subset(-\Delta,+\Delta)
}
\]

Có nghĩa:

\[
\text{CI}_{\text{lower}} > -\Delta
\quad\text{và}\quad
\text{CI}_{\text{upper}} < +\Delta.
\]

**Điểm then chốt:** kiểm định khác biệt hai phía thường đối chiếu **CI 95%** với số 0, còn TOST ở `α=0.05` tương ứng **CI 90%** so với **hai biên**. Dùng CI 95% để đòi nằm trong biên sẽ là tiêu chí **nghiêm ngặt hơn TOST 5%**, không phải phép kiểm định đã đăng ký.

### 5.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Chốt estimand và biên L,U trước khi xem dữ liệu"] --> B["Thiết kế lấy mẫu, cỡ mẫu, quy tắc thiếu"]
    B --> C["Ước lượng hiệu ứng và CI 90% cùng mô hình"]
    C --> D{"Cận dưới > L và cận trên < U?"}
    D -- "Có" --> E["TOST đạt: tương đương trong biên"]
    D -- "Không" --> F["Chưa chứng minh tương đương"]
    F --> G["Xem CI: còn chồng biên hay nằm hoàn toàn bên ngoài?"]
    E --> H["Báo effect, CI, pTOST, n và giới hạn"]
    G --> H
~~~

Nếu CI cắt biên, kết quả thường là **không đủ bằng chứng tương đương**, không có nghĩa đã chứng minh **không tương đương**. Muốn khẳng định chênh lệch nằm ngoài ngưỡng một cách có bằng chứng, cần xem khoảng tin cậy/kiểm định phù hợp và mục tiêu đã đặt trước.

## 6. Dữ liệu ví dụ: hai nhóm độc lập trong một cuộc thử nghiệm giả định

**Toàn bộ dữ liệu của bài là giả định để học**, không phản ánh hệ thống Rental App thực tế. Ta mô phỏng thí nghiệm hai nhánh A và B, mỗi người dùng tham gia đúng **một lần**, phân ngẫu nhiên độc lập theo người và có đo được thời gian hoàn tất đơn (giây).

- **Nhánh A (cũ):** 40 người, thời gian lần lượt nhận một trong các giá trị **100, 110, 120, 130, 140 giây**, mỗi giá trị xuất hiện 8 lần.
- **Nhánh B (mới):** 40 người, thời gian lần lượt nhận **104, 114, 124, 134, 144 giây**, mỗi giá trị xuất hiện 8 lần.
- **Mục tiêu đã chốt:** tương đương về **chênh lệch trung bình B−A** trong phạm vi `(−10,+10)` giây.
- **Mức ý nghĩa TOST:** mỗi phía `α=0.05`.
- **Phương pháp phân tích:** hai mẫu độc lập, dùng **Welch t-based TOST**. Vì phương sai và cỡ mẫu hai nhóm bằng nhau trong ví dụ, bậc tự do Welch bằng **78**.

Số liệu được tạo theo các mức rời rạc để có thể **tự tính và đối soát**. Dữ liệu thời gian thực thường không đúng dạng cân đối này; ứng dụng thật cần kiểm tra phân phối, cơ chế đo và sự phụ thuộc.

### 6.1. Tóm tắt dữ liệu

| Chỉ số | A (cũ) | B (mới) |
|---|---:|---:|
| **n** | 40 | 40 |
| Mean | **120 giây** | **124 giây** |
| Trung vị | 120 giây | 124 giây |
| Sample variance | `8000/39≈205,13` giây² | `8000/39≈205,13` giây² |
| Sample SD | **≈14,32 giây** | **≈14,32 giây** |

Do đó:

\[
\widehat\delta=124-120=\boxed{+4\ \text{giây}}.
\]

Dấu dương cho thấy **B chậm hơn A** trong mẫu, không tự kết luận mức chậm này có ý nghĩa thực tế.

### 6.2. Dựng DataFrame pandas

~~~python
import numpy as np
import pandas as pd
from scipy.stats import t

a = np.repeat(
    [100.0, 110.0, 120.0, 130.0, 140.0], 8
)
b = np.repeat(
    [104.0, 114.0, 124.0, 134.0, 144.0], 8
)

df = pd.concat([
    pd.DataFrame({
        "group": "A",
        "duration_sec": a,
        "participant_id": [f"A{i:02d}" for i in range(1, 41)],
    }),
    pd.DataFrame({
        "group": "B",
        "duration_sec": b,
        "participant_id": [f"B{i:02d}" for i in range(1, 41)],
    }),
], ignore_index=True)

assert df.shape == (80, 3)
assert df["participant_id"].is_unique
assert df.groupby("group").size().to_dict() == {"A": 40, "B": 40}

print(df.groupby("group")["duration_sec"].agg(
    ["count", "mean", "std", "median"]
))
~~~

**Không coi cùng một người đóng góp nhiều dòng độc lập** nếu thiết kế thực tế cho họ làm nhiều lượt: khi đó cần ghép cặp hoặc mô hình có cụm. Trước khi tính kiểm định, cũng cần quy định xử lý người bỏ dở luồng: chỉ lấy các phiên **đã hoàn tất** có thể gây **thiên lệch chọn mẫu**, vì phiên rất lâu hoặc thất bại không có thời gian hoàn tất quan sát được.

## 7. Tính TOST từng bước trên hai nhóm độc lập

### 7.1. Ước lượng và sai số chuẩn

Với mẫu độc lập và phương pháp Welch:

\[
\widehat\delta=\bar X_B-\bar X_A.
\]

Sai số chuẩn của chênh lệch:

\[
\widehat{\mathrm{SE}}(\widehat\delta)
=\sqrt{\frac{s_A^2}{n_A}+\frac{s_B^2}{n_B}}.
\]

Bậc tự do Welch–Satterthwaite:

\[
\nu=
\frac{
\left(s_A^2/n_A+s_B^2/n_B\right)^2
}{
\frac{(s_A^2/n_A)^2}{n_A-1}
+
\frac{(s_B^2/n_B)^2}{n_B-1}
}.
\]

Ở dữ liệu này, mỗi nhóm có phương sai mẫu `8000/39≈205.128205`, n=40:

\[
\begin{aligned}
\widehat{\mathrm{SE}}
&=\sqrt{\frac{8000/39}{40}+\frac{8000/39}{40}}\\
&=\sqrt{\frac{400}{39}}
\approx\boxed{3.2026\ \text{giây}}.
\end{aligned}
\]

Do hai nhóm cân đối, `\nu=78`.

**Giới hạn:** Welch không yêu cầu phương sai hai nhóm bằng nhau, nhưng kết quả t/CI vẫn dựa trên các giả định về lấy mẫu, độc lập và xấp xỉ phân phối; với mẫu nhỏ, dữ liệu lệch nặng hoặc ngoại lệ cực đoan cần xem tính bền vững.

### 7.2. Hai thống kê kiểm định

Biên tương đương đã chốt: `L=−10`, `U=+10` giây.

**Biên dưới:** kiểm tra `\delta > -10`:

\[
t_L=\frac{\widehat\delta-L}{SE}
=\frac{4-(-10)}{3.2026}
\approx\boxed{4.3715}.
\]

P-value phía **phải**:

\[
p_L=P(T_{78}\ge t_L)\approx\boxed{0.0000188}.
\]

**Biên trên:** kiểm tra `\delta < +10`:

\[
t_U=\frac{\widehat\delta-U}{SE}
=\frac{4-10}{3.2026}
\approx\boxed{-1.8735}.
\]

P-value phía **trái**:

\[
p_U=P(T_{78}\le t_U)\approx\boxed{0.03237}.
\]

TOST dùng điều kiện **cả hai** p-value dưới `α=0.05`:

\[
p_{\mathrm{TOST}}=\max(p_L,p_U)
=\boxed{0.03237}<0.05.
\]

**Kết luận của minh họa:** có đủ bằng chứng thống kê ở mức ý nghĩa 5% để xem chênh lệch **trung bình B−A** nằm trong biên **±10 giây** cho quần thể/điều kiện mà thiết kế mô hình hướng tới.

### 7.3. Đối soát bằng khoảng tin cậy 90%

Khoảng tin cậy hai phía 90% của chênh lệch trung bình:

\[
\mathrm{CI}_{90\%}=
\widehat\delta\ \pm\ t_{0.95,78}\,SE.
\]

Với `t_{0.95,78}≈1.6646`:

\[
\mathrm{CI}_{90\%}
=4\pm1.6646\times3.2026
\approx\boxed{[-1.331,\ 9.331]\ \text{giây}}.
\]

Vì:

\[
-10<-1.331
\quad\text{và}\quad
9.331<10,
\]

**toàn bộ CI 90% nằm trong biên tương đương**. Điều này khớp với kết quả của hai kiểm định một phía.

Để đối chiếu phương pháp:

\[
\mathrm{CI}_{95\%}
\approx[-2.376,\ 10.376]\ \text{giây}.
\]

CI **95%** này **không nằm hoàn toàn** trong ±10, nhưng TOST ở `α=0.05` **vẫn đạt**, vì tiêu chí đúng là **CI 90%**. Đừng đổi giữa CI 90 và CI 95 sau khi thấy kết quả mà không nói rõ đây là hai tiêu chí có mức độ nghiêm ngặt khác nhau.

### 7.4. Python/SciPy: tính đúng hai phía, đúng dấu

~~~python
from scipy.stats import t

n_a, n_b = len(a), len(b)
mean_a, mean_b = a.mean(), b.mean()
var_a, var_b = a.var(ddof=1), b.var(ddof=1)

effect = mean_b - mean_a                 # B - A
se = np.sqrt(var_a/n_a + var_b/n_b)

part_a = var_a/n_a
part_b = var_b/n_b
df_welch = (part_a + part_b)**2 / (
    part_a**2/(n_a-1) + part_b**2/(n_b-1)
)

lower_margin = -10.0
upper_margin = 10.0
alpha = .05

t_lower = (effect - lower_margin) / se
t_upper = (effect - upper_margin) / se

# Phía dưới: H1 effect > lower_margin => đuôi phải.
p_lower = t.sf(t_lower, df_welch)

# Phía trên: H1 effect < upper_margin => đuôi trái.
p_upper = t.cdf(t_upper, df_welch)

p_tost = max(p_lower, p_upper)
critical90 = t.ppf(1-alpha, df_welch)
ci90 = (
    effect - critical90 * se,
    effect + critical90 * se,
)
ci95 = (
    effect - t.ppf(.975, df_welch) * se,
    effect + t.ppf(.975, df_welch) * se,
)

equivalent_by_tost = (p_lower < alpha) and (p_upper < alpha)
equivalent_by_ci = (
    ci90[0] > lower_margin
    and ci90[1] < upper_margin
)

print("A mean, B mean:", mean_a, mean_b)
print("Effect B-A:", effect)
print("SE và Welch df:", se, df_welch)
print("t_lower, t_upper:", t_lower, t_upper)
print("p_lower, p_upper, p_TOST:", p_lower, p_upper, p_tost)
print("CI90:", ci90)
print("CI95:", ci95)
print("TOST đạt?", equivalent_by_tost)

assert np.isclose(effect, 4.0)
assert np.isclose(se, 3.2025630761017427)
assert np.isclose(df_welch, 78.0)
assert np.isclose(p_tost, 0.0323725633, atol=1e-7)
assert np.allclose(ci90, [-1.33106542, 9.33106542])
assert equivalent_by_tost and equivalent_by_ci
~~~

Đoạn mã dùng **chính các giá trị giả định ở mục 6**; không tải dữ liệu ngoài. Bước quan trọng là **cố định `effect=B−A`** rồi nhất quán cả biên, dấu của `t` và đuôi p-value. Đảo nhóm mà không đảo nghĩa biên có thể dẫn tới diễn giải sai.

### 7.5. Kiểm định khác biệt thường sẽ nói gì?

Cùng dữ liệu, thử giả thuyết **`δ=0`**:

~~~python
t_difference = effect / se
p_difference_two_sided = 2 * t.sf(
    abs(t_difference), df_welch
)

print("p khác biệt hai phía:", p_difference_two_sided)
# ≈ 0.2154: chưa phát hiện khác 0 ở mức 5%
~~~

Ta có:

- **Difference test**: `p≈0.2154` → **chưa bác bỏ** `δ=0`.
- **TOST**: `p≈0.03237` → đủ bằng chứng **tương đương trong ±10 giây**.

Hai kết quả không mâu thuẫn: chúng kiểm tra **hai giả thuyết gốc khác nhau**. Không dùng p khác biệt 0.2154 làm bằng chứng thay thế cho TOST. Trong chính ví dụ này, TOST đạt nhờ **độ chính xác của CI và biên đã chốt**, không phải vì p khác biệt lớn.

## 8. Bốn tình huống kết quả cần phân biệt

| Kết quả difference test `δ=0` | Kết quả TOST | Diễn giải |
|---|---|---|
| **Có khác biệt thống kê** | **Tương đương thực tế** | Có bằng chứng hiệu ứng **khác 0 nhưng đủ nhỏ** để nằm trong biên |
| **Chưa thấy khác biệt thống kê** | **Tương đương thực tế** | Có bằng chứng đủ gần, dù chưa thấy khác 0 |
| **Có khác biệt thống kê** | **Chưa chứng minh tương đương** | Chênh lệch có thể lớn hoặc CI còn vắt qua biên |
| **Chưa thấy khác biệt thống kê** | **Chưa chứng minh tương đương** | **Không kết luận được** cả hai câu hỏi; thường do CI quá rộng |

**Quan trọng:** “TOST không đạt” **không tự chứng minh** hai nhóm “không tương đương”. Ví dụ CI 90% `[−15, +5]` giây vắt qua `−10`: dữ liệu vẫn cho phép vừa một hiệu ứng nằm trong biên, vừa hiệu ứng nằm ngoài biên. Muốn nói có bằng chứng thay đổi **vượt biên**, cần một phép suy luận phù hợp với mục tiêu ấy.

### 8.1. Thử biên hẹp hơn như phân tích độ nhạy

Nếu **biên đã chốt trước** chỉ là `±8` giây, CI 90% `[-1.331,9.331]` **không** nằm hoàn toàn trong `(-8,+8)`; TOST sẽ **không đạt** ở mức 5%. Vì vậy quyết định **phụ thuộc vào biên có ý nghĩa thực tế**.

**Không được thấy dữ liệu rồi đổi từ ±8 lên ±10 để lấy kết quả đạt** và trình bày như kế hoạch ban đầu. Có thể báo phân tích độ nhạy với nhiều biên **được mô tả rõ là thăm dò**, nhưng kết luận chính phải dựa trên biên và quy tắc đã đăng ký.

## 9. Cỡ mẫu và power: thiết kế trước khi thu thập

Một nghiên cứu tương đương với **ít dữ liệu** thường không đạt TOST dù hiệu ứng ước lượng gần 0, vì khoảng tin cậy quá rộng. Do đó cần tính cỡ mẫu dựa trên **biên thực tế** chứ không chỉ hỏi “bao nhiêu người đủ để thấy khác biệt?”.

Các đầu vào quan trọng:

- **Biên** `Δ` (ví dụ 10 giây), đơn vị và hướng.
- **Hiệu ứng thật kỳ vọng** `δ_0` trong biên (ví dụ B chậm hơn 4 giây), ước lượng từ pilot hoặc căn cứ trước nghiên cứu.
- **Độ biến động** `σ_A,\sigma_B`, không chỉ lấy từ một lần thử nhỏ với ngoại lệ.
- **Mức ý nghĩa** `α` cho TOST, thường 0,05.
- **Power mục tiêu**: ví dụ 80% hoặc 90%, được chốt trước.
- **Tỷ lệ chia nhóm**, rơi rụng, đo thiếu, lặp lại theo người và hiệu ứng cụm.
- **Phân phối/kiểm định dự kiến**, đặc biệt nếu dùng log ratio, median, quantile hoặc thiết kế ghép cặp.

### 9.1. Xấp xỉ power theo mô hình chuẩn, hai nhóm cân bằng

Để hình dung, giả sử mỗi nhóm có `n` người **độc lập**, SD chung **`σ=15` giây**, chênh lệch thật dự kiến `δ_0=4` giây, biên đối xứng **`Δ=10`** và TOST `α=.05`.

Sai số chuẩn xấp xỉ:

\[
SE(n)=\sigma\sqrt{\frac{2}{n}}.
\]

Nếu dùng chuẩn `z_{1-\alpha}=z_{0.95}≈1.645`, vùng giá trị ước lượng dẫn đến TOST đạt xấp xỉ:

\[
-\Delta+z_{1-\alpha}SE(n)
<
\widehat\delta
<
\Delta-z_{1-\alpha}SE(n).
\]

Giả sử `\widehat\delta\sim N(\delta_0,SE(n)^2)`, power xấp xỉ:

\[
\begin{aligned}
\mathrm{Power}(n)
\approx{}&
\Phi\left(
\frac{\Delta-z_{1-\alpha}SE(n)-\delta_0}{SE(n)}
\right)\\
&-\Phi\left(
\frac{-\Delta+z_{1-\alpha}SE(n)-\delta_0}{SE(n)}
\right).
\end{aligned}
\]

Nếu biên quá hẹp so với SE làm vùng chấp nhận rỗng, power là 0 theo xấp xỉ này. Công thức giúp thiết kế **minh họa**, không thay cho phép tính power TOST dùng **phân phối t và mô hình thực tế** trong nghiên cứu chính.

### 9.2. Ví dụ tính power với SciPy

~~~python
from scipy.stats import norm

def approximate_tost_power(
    n_per_arm,
    true_effect=4.0,
    sd=15.0,
    margin=10.0,
    alpha=.05,
):
    se_n = sd * np.sqrt(2.0/n_per_arm)
    zcrit = norm.ppf(1-alpha)

    accept_low = -margin + zcrit*se_n
    accept_high = margin - zcrit*se_n

    if accept_low >= accept_high:
        return 0.0

    return float(
        norm.cdf((accept_high-true_effect)/se_n)
        - norm.cdf((accept_low-true_effect)/se_n)
    )

for n in [40, 60, 80, 100]:
    print(n, round(approximate_tost_power(n), 3))
# Theo xấp xỉ chuẩn:
# n=40: ~0.552
# n=60: ~0.707
# n=80: ~0.812
# n=100: ~0.882

min_n_approx = next(
    n for n in range(2, 501)
    if approximate_tost_power(n) >= .80
)
print("n mỗi nhóm (xấp xỉ) =", min_n_approx)  # 78
~~~

**Diễn giải:** trong giả định `σ=15`, hiệu ứng thật `+4` giây, một nghiên cứu **40 người mỗi nhóm** có power xấp xỉ **55%** theo công thức chuẩn, dù dữ liệu minh họa cụ thể ở mục 7 đã đạt TOST. **Một lần mẫu đạt không chứng minh nghiên cứu có power cao theo thiết kế.** Xấp xỉ gợi ý khoảng **78 người mỗi nhóm** để đạt power ~80%, **trước** khi cộng dự phòng cho thiếu dữ liệu; cần xác nhận bằng tính power theo t hoặc mô phỏng phản ánh chính sách phân tích đã đăng ký.

Không tính “observed power” từ p-value rồi dùng nó thay cỡ mẫu. Khi lập kế hoạch, nên dùng **hiệu ứng kỳ vọng có căn cứ**, nhiều kịch bản `δ_0`, SD và mức thiếu, thay vì giả định chắc chắn `δ_0=0` chỉ vì mong phiên bản mới giống hệt bản cũ.

### 9.3. Thiết kế gần biên khó đạt tương đương hơn

Nếu hiệu ứng thật dự kiến `δ_0` rất gần `+Δ`, phải có **độ chính xác lớn** để CI không vượt biên. Với cùng n, `δ_0=0` thường dễ đạt TOST hơn `δ_0=+9` khi `Δ=10`.

Nếu `δ_0` đã **ngoài biên**, tăng n sẽ làm CI chính xác hơn quanh hiệu ứng ngoài biên và xác suất tuyên bố tương đương đúng nghĩa sẽ **không tiến tới 1**. Không tăng n với kỳ vọng “cứ đủ dữ liệu sẽ chứng minh tương đương” nếu hệ thống thực sự khác quá ngưỡng.

## 10. Thiết kế ghép cặp: so cùng một đơn, cùng một người

Không phải mọi nghiên cứu có hai cột A/B đều là **hai nhóm độc lập**. Ví dụ nếu hệ thống cũ và mới **tính phí dự kiến cho cùng một đơn thuê**, ta có thể so **cặp cùng booking_id**. Khi đó biến phân tích là:

\[
D_i=B_i-A_i,
\]

tức **chênh lệch trong cùng đơn**; estimand là `\mu_D=E[D]`.

Với `n` cặp độc lập, thống kê:

\[
\bar D,\qquad
SE(\bar D)=\frac{s_D}{\sqrt n},
\]

và kiểm định TOST dùng **t trên các chênh lệch**, bậc tự do `n−1` trong mô hình t ghép cặp.

### 10.1. Ví dụ 12 đơn giả định, đơn vị nghìn VND

Các chênh lệch phí **B−A** của **12 đơn khác nhau**:

\[
D=(-3,-2,-1,0,0,1,1,2,2,3,3,4)
\quad \text{(nghìn VND)}.
\]

Giả định biên đã chốt **±3 nghìn VND** cho **chênh lệch trung bình theo đơn**; các chênh lệch riêng lẻ lớn hơn 3 nghìn VND vẫn có thể xảy ra. Mục tiêu là **mean của sai khác**, không phải buộc **từng đơn** nằm trong ±3 nghìn VND. Nếu chính sách đòi mọi đơn có chênh lệch dưới ngưỡng, kiểm định trung bình **không đủ**.

Các trị số tính được:

- `n=12`; tổng các chênh lệch = 10 nghìn VND.
- Mean chênh lệch `10/12≈0.8333` nghìn VND.
- Sample SD khoảng `2.1249` nghìn VND.
- SE khoảng `0.6134` nghìn VND.
- Với `df=11`, CI 90% xấp xỉ **[−0.268, 1.935] nghìn VND**, nằm trong **(−3,+3)**.

~~~python
from scipy.stats import t

diff_thousand_vnd = np.array([
    -3, -2, -1, 0, 0, 1,
     1,  2,  2, 3, 3, 4,
], dtype="float64")

n_pairs = len(diff_thousand_vnd)
mean_diff = diff_thousand_vnd.mean()
sd_diff = diff_thousand_vnd.std(ddof=1)
se_paired = sd_diff / np.sqrt(n_pairs)
paired_df = n_pairs - 1

lower, upper = -3.0, 3.0
paired_t_l = (mean_diff-lower) / se_paired
paired_t_u = (mean_diff-upper) / se_paired

paired_p_l = t.sf(paired_t_l, paired_df)
paired_p_u = t.cdf(paired_t_u, paired_df)

crit = t.ppf(.95, paired_df)
paired_ci90 = (
    mean_diff-crit*se_paired,
    mean_diff+crit*se_paired,
)

print(mean_diff, sd_diff, se_paired)
print(paired_ci90)
print("TOST đạt?", max(paired_p_l, paired_p_u) < .05)

assert np.isclose(mean_diff, 10/12)
assert paired_ci90[0] > -3 and paired_ci90[1] < 3
~~~

**Không đưa 12 giá trị A và 12 giá trị B vào `ttest_ind()` như hai mẫu độc lập** khi mỗi A được ghép với đúng một B. Làm vậy bỏ qua covariance trong cặp; SE có thể lớn hơn hoặc nhỏ hơn đáng kể, tùy tương quan.

### 10.2. Ghép cặp phải bảo đảm đúng khóa

Trong dữ liệu thật:

- Ghép theo **booking_id đúng duy nhất** và phiên bản kết quả cùng thời điểm, không ghép hai bảng theo thứ tự dòng.
- Chỉ so cùng **loại phí, đơn vị VND, chính sách giảm giá và cách làm tròn**.
- Nếu một thuật toán không trả kết quả cho một số đơn, cần quy tắc xử lý **missing cặp** đã đăng ký.
- Nếu nhiều đơn thuộc cùng khách/cửa hàng, các `D_i` có thể phụ thuộc nhau; cần xét cụm.

Cũng phải phân biệt **kiểm định tương đương của mean sai khác** với **đánh giá độ đồng thuận phương pháp đo**. Hai hệ thống có mean chênh lệch gần 0 nhưng sai số từng đơn cực lớn và bù trừ nhau. Khi mục tiêu là đồng thuận **từng đơn**, nên kiểm tra phân phối `D_i`, tỷ lệ vượt ngưỡng, limits of agreement hoặc tiêu chí khác phù hợp.

## 11. Biên bất đối xứng và non-inferiority

### 11.1. TOST với hai biên bất đối xứng

Nếu nhóm nghiệp vụ quyết định **tăng tối đa 10 giây** là chấp nhận được nhưng **giảm quá 5 giây** cũng làm sai yêu cầu so sánh phép đo, có thể đặt:

\[
L=-5,\qquad U=+10.
\]

Giả thuyết:

\[
H_0:\delta\le-5\ \text{hoặc}\ \delta\ge10
\]

và TOST vẫn dùng hai phía với `L` và `U` tương ứng. Không cần ép biên thành `±10` nếu chính sách thực sự bất đối xứng. Tuy nhiên, phải giải thích **vì sao giảm hơn 5 giây lại bị coi là ngoài tương đương**; với mục tiêu hiệu năng, giảm mạnh thường là điều tốt, cho thấy non-inferiority/superiority có thể hợp lý hơn.

### 11.2. Non-inferiority chỉ bác bỏ một hướng bất lợi

Với thời gian thấp hơn là tốt hơn và `δ=B−A`:

\[
H_0:\delta\ge+10
\quad\text{vs}\quad
H_1:\delta<+10.
\]

Đây là câu **“B không chậm hơn A từ 10 giây trở lên”**. Chỉ cần **cận trên một phía 95% <10** (tương ứng một kiểm định một phía `α=.05`). Không phải chứng minh cận dưới cao hơn −10.

Nếu thay đổi quá nhanh được đánh giá **tốt** và không hề bị cấm, non-inferiority thường diễn tả yêu cầu thực tế hơn. **Equivalence mạnh hơn yêu cầu không kém hơn** vì giới hạn cả hai hướng.

### 11.3. Đừng trộn lẫn biên tương đương với MDE

- **Equivalence margin `Δ`**: khoảng hiệu ứng được xem là **không quan trọng về thực tế**; tham gia trực tiếp vào giả thuyết.
- **MDE trong thiết kế phát hiện khác biệt** (*minimum detectable effect*): độ lớn hiệu ứng mà một nghiên cứu với n/α/power có khả năng phát hiện ở mức thiết kế.

Hai khái niệm có thể có cùng đơn vị nhưng **không thay thế nhau**. Chọn biên tương đương bằng MDE sau khi thấy cỡ mẫu hiện tại là cách làm dễ **đảo ngược logic khoa học**: để kích thước mẫu quyết định điều gì là quan trọng với khách thay vì ngược lại.

## 12. Nếu metric là tỷ lệ hoặc tỷ số, không dùng TOST trung bình nguyên xi

### 12.1. Tương đương của tỷ lệ chuyển đổi

Với tỷ lệ chuyển đổi của hai nhóm `p_A`, `p_B`, đại lượng cần quan tâm có thể là:

\[
\delta_p=p_B-p_A.
\]

Một biên như **±1 điểm phần trăm** có ý nghĩa khác rất lớn với biên **±1% tương đối**. Ví dụ tăng từ 10% lên 11% là tăng **1 điểm phần trăm** nhưng tăng **10% tương đối**.

Nếu thử equivalence cho **risk difference**, cần dùng phép ước lượng/CI phù hợp với **hai tỷ lệ** và cấu trúc mẫu, không dùng SE của thời gian liên tục. Với tỷ lệ gần 0 hoặc 1, n nhỏ, dữ liệu có trọng số hoặc cụm, khoảng Wald đơn giản có thể sai bao phủ. Các phương pháp dựa trên score hoặc mô hình nhị thức có thể phù hợp hơn.

**Không dùng**:
- `p_difference>0.05` để nói hai tỷ lệ tương đương.
- CI 95% chồng lấn của hai nhóm để chứng minh tương đương.
- Hai CI riêng lẻ rồi so độ chồng lấn thay cho **CI của chính `p_B−p_A`**.

### 12.2. Tương đương tỷ số với biên log

Với các đại lượng **dương** và mục tiêu tỷ số:

\[
R=\frac{\mu_B}{\mu_A},
\quad \theta=\log R.
\]

Nếu giới hạn tỷ số được chốt là `L_R=0.90`, `U_R=1.10`, TOST trên `\theta` sử dụng `\log(0.90)` và `\log(1.10)` làm biên. **Chú ý:** `1/1.10≈0.9091`, **không bằng 0.90**; các biên 0.90 và 1.10 đối xứng trên **thang phần trăm tăng/giảm so với 1**, nhưng **không đối xứng trên thang log**. Nếu mong đối xứng nhân theo log, có thể chọn `1/c` và `c` với `c>1`.

Nếu chỉ lấy log từng thời gian rồi dùng t-test, estimand thường liên quan `E[\log X_B]-E[\log X_A]` và tỷ số **trung bình hình học**, không mặc nhiên là tỷ số **trung bình số học** `E[X_B]/E[X_A]`. Phải thống nhất metric và giả thuyết trước khi áp công thức.

### 12.3. Phân vị, median và khác biệt phân phối

Nếu mục tiêu là tương đương về **median** hoặc **P95** thời gian, không thay `\bar X_B-\bar X_A` bằng `median(B)-median(A)` rồi giữ nguyên công thức SE Welch. Phân phối của ước lượng phân vị có thể phi chuẩn, nhiều ties và chịu ảnh hưởng lớn ở đuôi.

Các lựa chọn có thể gồm:

- CI cho **chênh lệch phân vị** được xây theo phương pháp chuyên biệt.
- Bootstrap **theo đúng đơn vị lấy mẫu/cụm**, kiểm tra bao phủ.
- Hồi quy phân vị với SE phù hợp thiết kế.
- Mô hình đuôi/thời gian đến sự kiện nếu có kiểm duyệt.

Chỉ có thể sử dụng nguyên tắc “CI của estimand nằm trong biên” khi **CI thực sự hợp lệ cho estimand và mức tin cậy đúng**.

## 13. Chẩn đoán giả định trước khi công bố TOST

### 13.1. Độc lập và ngẫu nhiên hóa

Ở thí nghiệm hai nhóm độc lập, những điều cần kiểm tra:

- Đơn vị gán nhóm là **người** hay phiên/lượt? Một người có thể xuất hiện ở cả hai nhóm không?
- Các sự kiện của cùng người có **tương quan** không?
- Có thay đổi đồng thời theo ngày, thiết bị, khu vực hay nguồn traffic không?
- Có **can thiệp chéo** hoặc log bị trùng không?
- Việc chỉ giữ những đơn hoàn tất có thay đổi cơ cấu hai nhóm không?

Nếu A/B được gán ngẫu nhiên theo **chi nhánh** chứ không theo người, phép phân tích t hai mẫu trên hàng triệu đơn như thể độc lập có thể cho CI rất hẹp nhưng **sai độ bất định**. Cần phương pháp theo cụm và số cụm thực sự.

### 13.2. Phân phối, ngoại lệ và phương sai

Welch t-based TOST hỗ trợ phương sai khác nhau, nhưng không tự sửa:

- Phân phối **lệch phải mạnh** do một số luồng mất hàng phút.
- Dữ liệu **đa đỉnh** vì khách mới/cũ khác quy trình.
- Ngoại lệ đến từ lỗi đo hoặc timeout.
- Cỡ mẫu nhỏ khiến xấp xỉ phân phối trung bình kém.
- Cắt ngưỡng thời gian (*winsorize*) hoặc lọc ngoại lệ **sau khi thấy kết quả**.

Để đánh giá, xem histogram/boxplot theo nhóm, tỷ lệ missing, SD, median/P95 và phân phối theo phân khúc; xác định trước **quy tắc xử lý giá trị lỗi**. Nếu chọn biến đổi log hoặc ước lượng bền vững, cần bảo đảm estimand, biên và cách giải thích được xác định nhất quán.

### 13.3. Dữ liệu thiếu và attrition

Ví dụ đo “thời gian từ bắt đầu đến xác nhận thành công” chỉ có kết quả ở **những lượt hoàn tất**. Nếu B khiến nhiều người bỏ dở, phân tích **chỉ những người hoàn tất** có thể cho thời gian rất đẹp dù sản phẩm tệ hơn.

Các câu hỏi phải chốt:

1. Quần thể mục tiêu gồm **mọi lượt được randomize** hay chỉ các đơn hoàn tất?
2. Người bỏ dở được tính là missing, thất bại, thời gian kiểm duyệt hay outcome riêng?
3. Timeout và lỗi logging có xảy ra khác nhau giữa A và B không?
4. Có cần tiêu chí phụ **completion rate, crash rate, support tickets** cùng biên chất lượng không?
5. Có kế hoạch **intention-to-treat**, phân tích độ nhạy hoặc xử lý dữ liệu kiểm duyệt không?

Tính tương đương **trong subset đã hoàn tất** không chứng minh toàn bộ trải nghiệm người dùng tương đương. Đặc biệt, trong thử nghiệm non-inferiority/equivalence, vi phạm thiết kế và mất dữ liệu có thể khiến hai nhóm **trông giống nhau giả tạo**.

## 14. Nhiều tiêu chí: điều kiện kết luận toàn bộ sản phẩm tương đương

Giả sử một đợt chuyển hệ thống cần duy trì đồng thời:

- **Thời gian hoàn tất trung bình** trong ±10 giây.
- **Tỷ lệ hoàn tất đơn** trong ±1 điểm phần trăm.
- **Tỷ lệ lỗi thanh toán** không vượt mức cho phép đã xác nhận.
- **Sai khác tiền dự kiến** theo từng đơn được đối soát.

Không nên chỉ chạy TOST cho thời gian rồi tuyên bố **“sản phẩm tương đương”** trên mọi mặt. Cần xác định trước **mỗi metric là tiêu chí chính, tiêu chí đồng chính hay guardrail**.

Nếu yêu cầu **tất cả `K` tiêu chí tương đương** mới kết luận một tuyên bố giao nhau, có thể sử dụng tư duy **intersection–union** cho mục tiêu toàn bộ, với giả thuyết/phương pháp phù hợp từng metric; tuy nhiên việc báo cáo **từng kết quả riêng, chọn tiêu chí đạt, hoặc thử rất nhiều subgroup** có thể tạo multiplicity và thiên lệch lựa chọn. Phải đăng ký trước cách diễn giải, phân cấp metric, giới hạn phát biểu và phương pháp kiểm soát sai lầm khi cần.

Đồng thời, có thể có một số **sự cố cực hiếm nhưng nghiêm trọng** mà nghiên cứu mean TOST hoàn toàn không đủ power để phát hiện. Tương đương thống kê về KPI không thay thế kiểm thử an toàn, dữ liệu tiền và yêu cầu pháp lý.

## 15. Checklist thiết kế trước khi thử nghiệm

Đây là giai đoạn phải hoàn thành **trước khi nhìn kết quả theo nhóm**.

| Hạng mục | Câu hỏi bắt buộc | Ví dụ trong bài |
|---|---|---|
| **Mục tiêu** | Cần tương đương, không kém hơn hay vượt trội? | Tương đương về mean thời gian |
| **Estimand** | Chênh lệch gì, hướng nào, quần thể nào? | Mean(B)−Mean(A) theo người |
| **Đơn vị** | Giây, phút, điểm %, tỷ số hay log? | Giây |
| **Biên** | Ai chốt, vì sao đủ nhỏ, ghi khi nào? | ±10 giây, giả định đã đồng thuận |
| **Ngẫu nhiên hóa** | Gán người/đơn/cửa hàng? | Gán theo người |
| **Số phép đo** | Một người bao nhiêu dòng? | Một lượt mỗi người |
| **Mẫu và power** | SD kỳ vọng, δ0, n, α, power, rơi rụng? | Phải tính trước |
| **Mô hình** | Welch, paired, cluster, log, score...? | Welch t-based TOST |
| **Missing** | Chưa hoàn tất, timeout, lỗi log? | Quy tắc được định nghĩa trước |
| **Nhiều chỉ số** | Tiêu chí chính, guardrail, điều kiện toàn bộ? | Kiểm mean và theo dõi tỷ lệ hoàn tất |
| **Phân tích độ nhạy** | Biên khác, ngoại lệ, missing có được xem riêng? | Ghi rõ exploratory |
| **Báo cáo** | Effect, CI, pTOST, n, giới hạn? | Cùng một estimand |

Nếu chưa xác định **biên** hoặc cách xử lý **missing outcome**, chưa nên “chạy t-test trước rồi quyết định sẽ gọi kết quả gì”. Sự chủ động trong thiết kế là yếu tố quyết định tính đáng tin của một kiểm định equivalence.

## 16. Các lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| `p_difference>0.05` nên “tương đương” | Có thể chỉ thiếu cỡ mẫu | Dùng TOST hoặc CI tương đương đã đăng ký |
| Chọn `Δ` theo kết quả để pTOST <0.05 | Đảo mục tiêu khoa học theo dữ liệu | Chốt/biện minh biên trước khi mở nhóm |
| Gọi biên ±10 là “sai khác tuyệt đối từng đơn ≤10” | Nhầm tương đương **mean** với từng quan sát | Ghi rõ estimand và mức tổng hợp |
| Chỉ thử biên trên khi mục tiêu là equivalence | Bỏ qua một hướng ngoài ngưỡng | Chạy cả hai kiểm định TOST |
| Chạy non-inferiority khi cần hai phía mà không nói rõ | Tuyên bố tương đương quá mức | Dùng đúng giả thuyết theo quyết định |
| Chia α/2 cho hai phía TOST một metric như Bonferroni | Thay đổi mức kiểm định và power ngoài kế hoạch | Dùng `α` cho mỗi phía của intersection–union test |
| Dùng CI 95% thay CI 90% cho TOST α=.05 | Áp tiêu chí nghiêm ngặt hơn có thể dẫn kết quả khác | Dùng CI `1−2α` của cùng mô hình |
| So hai CI riêng của A/B có chồng lấn không | Không phải CI cho `B−A` | Dựng CI của **chênh lệch** |
| Đảo dấu `B−A` hoặc p-tail | Có thể ra quyết định sai | Khai báo hướng và kiểm code có ví dụ tính tay |
| So cặp cùng booking_id bằng t-test độc lập | Bỏ covariance trong cặp | Kiểm `D_i=B_i−A_i` và paired TOST |
| Người có nhiều lượt nhưng coi mọi lượt iid | SE có thể quá nhỏ | Mô hình cụm/ghép theo đơn vị randomize |
| Chỉ phân tích đơn thành công, bỏ mọi timeout | Tạo tương đương giả | Định nghĩa quần thể, attrition, guardrail |
| Tự bỏ outlier sau khi thấy kết quả | Làm méo estimand, kiểm định sai kế hoạch | Quy tắc trước, báo độ nhạy minh bạch |
| Dùng mean t-TOST cho median/P95 | SE/CI không phù hợp | Phương pháp quantile chuyên biệt |
| Dùng biên ±5% thô cho log ratio | Có thể đổi thang, biên không đối xứng | Chốt tham số tỷ số và biên log tương ứng |
| Dùng observed p/SD để đặt power sau thử nghiệm | Dễ tạo ảo giác đủ power | Thiết kế từ pilot/kịch bản trước phân tích |
| TOST không đạt nên “khác biệt có ý nghĩa” | Chưa đủ bằng chứng tương đương ≠ chứng minh vượt ngưỡng | Đọc toàn bộ CI và mục tiêu kiểm định |
| TOST đạt cho mean nên “mọi khách tương đương” | Tail, subgroup, failure rate có thể khác | Giới hạn tuyên bố và theo dõi guardrail |
| Thử hàng chục metric, chỉ báo kết quả tốt | Lựa chọn sau dữ liệu, nguy cơ kết luận sai | Pre-register primary endpoints và multiplicity |
| Gọi equivalence là bằng chứng nhân quả trong quan sát | Các nhóm có thể khác yếu tố nền | Thiết kế randomize hoặc phân tích nhân quả phù hợp |

## 17. Bài tập thực hành

### Đề bài

Dùng **đúng bộ dữ liệu giả định ở mục 6** (A/B mỗi nhóm 40 người, trung bình 120/124 giây, phương sai mẫu mỗi nhóm `8000/39`) và các giả định riêng ở mỗi câu. **Không cần tải tệp**.

1. Vì sao **không bác bỏ `H0:δ=0`** không đồng nghĩa chứng minh **`−10<δ<10`**?
2. Với `δ=mean(B)−mean(A)`, chênh lệch **+4 giây** nghĩa là phiên bản nào chậm hơn?
3. Viết giả thuyết gốc và đối cho hai kiểm định một phía khi biên **±10 giây**.
4. Giải thích **vì sao biên phải được chốt trước** và vì sao biên không nên bằng một bội số SD chọn sau dữ liệu.
5. Tính `SE` chênh lệch của hai nhóm độc lập từ `nA=nB=40`, `sA²=sB²=8000/39`.
6. Tính thống kê `t_L` và `t_U` với biên `−10,+10`, bậc tự do Welch bằng 78.
7. Tính `p_L`, `p_U` và `p_TOST`, kết luận ở `α=.05`.
8. Tính CI 90% của chênh lệch và giải thích vì sao nó phù hợp với TOST ở `α=.05`.
9. Tính CI 95% của chênh lệch; nếu CI 95% chưa nằm hết trong ±10 nhưng CI 90% nằm trong, kết luận TOST có đổi không?
10. Tính p-value kiểm định khác biệt hai phía `δ=0`; phân biệt kết quả với pTOST.
11. Nếu **biên gốc** là ±8 giây, TOST có đạt không? Có được nới từ ±8 lên ±10 sau khi thấy số không?
12. Nếu mục tiêu là chỉ bảo đảm B **không chậm hơn A quá 10 giây**, nên dùng equivalence hay non-inferiority?
13. Với dữ liệu cùng booking_id được tính giá bởi A và B, vì sao cần **paired TOST** thay vì xem hai cột là hai nhóm độc lập?
14. Với `D=(-3,-2,-1,0,0,1,1,2,2,3,3,4)` nghìn VND, hãy tính mean, SE và CI 90% cho trung bình chênh lệch; so với biên ±3 nghìn VND.
15. Một nghiên cứu TOST mean đạt ±10 giây nhưng P95 latency của B lớn hơn nhiều. Điều này có mâu thuẫn không?
16. Nếu mỗi khách được ghi 10 phiên đặt thuê, vấn đề gì xảy ra khi coi 10 phiên là độc lập và dùng n rất lớn?
17. Nêu đầu vào phải có để lập cỡ mẫu cho TOST với power 80%. Tại sao một lần TOST đạt không chứng minh thiết kế có power 80%?
18. Với xấp xỉ mục 9 `σ=15, δ0=4, Δ=10, α=.05`, hãy dùng code ước lượng power ở **n=40** và **n=80** mỗi nhóm.
19. Nếu chỉ những người xác nhận thành công mới có thời gian hoàn tất, thiếu dữ liệu có thể làm kết quả TOST thiên lệch như thế nào?
20. Viết một đoạn kết luận nghiệp vụ 4–6 câu gồm **estimand, biên, effect, CI, pTOST, giới hạn và bước kiểm tra tiếp theo**.

### Gợi ý tự đối chiếu

1. Kiểm định khác biệt đặt `H0:δ=0`, p lớn có thể do ít dữ liệu; tương đương cần **bằng chứng CI nằm trong biên**, không chỉ “chưa phát hiện” khác biệt.
2. `δ=+4` nghĩa là trong mẫu **B chậm hơn A 4 giây theo trung bình**.
3. Biên dưới `H0,L:δ≤−10` vs `H1,L:δ>−10`; biên trên `H0,U:δ≥+10` vs `H1,U:δ<+10`. Tương đương khi bác bỏ cả hai.
4. Biên là quyết định **thực tế/kinh doanh**, không là sản phẩm của p-value. Chọn sau kết quả tạo nguy cơ chỉ điều chỉnh đến khi đạt.
5. `SE=sqrt((8000/39)/40+(8000/39)/40)=sqrt(400/39)≈3.2026` giây.
6. `tL=(4+10)/3.2026≈4.3715`; `tU=(4−10)/3.2026≈−1.8735`.
7. `pL≈0.0000188`, `pU≈0.03237`, `pTOST≈0.03237<.05`; **đạt tương đương** cho mean theo biên ±10 giây và các giả định.
8. `t_0.95,78≈1.6646`, CI 90% ≈ **[−1.331,9.331] giây**. Hai cận nằm trong (−10,+10).
9. CI 95% ≈ **[−2.376,10.376] giây** chưa nằm trong biên, nhưng TOST α=.05 liên quan **CI 90%**, nên kết luận chính **không đổi**.
10. `p_difference≈0.2154`, không bác bỏ `δ=0`; pTOST kiểm tra **một giả thuyết khác** và đạt.
11. Với ±8, cận trên CI 90% **9.331>8**, nên **chưa chứng minh tương đương**. Không được nới biên sau dữ liệu để lấy kết quả đạt.
12. Nếu chỉ giới hạn **chiều chậm hơn**, dùng **non-inferiority** với biên trên +10, không cần bác bỏ biên dưới −10.
13. Cùng đơn tạo cặp `D_i=B_i−A_i` có tương quan; SE phải tính trên **phân phối của chênh lệch cặp**.
14. Mean `10/12≈0.8333` nghìn VND, SE ≈ `0.6134`, CI 90% **[−0.268,1.935]** nghìn VND, nằm trong ±3; mean khác biệt tương đương theo biên.
15. Không. **Mean** và **P95** là estimand khác nhau, một phân phối có thể giữ mean nhưng đuôi thay đổi rất mạnh.
16. Các phiên trong khách có thể tương quan → giả định độc lập sai, SE có thể quá nhỏ. Phải tính theo đơn vị randomize hoặc mô hình cụm phù hợp.
17. Cần `Δ`, SD, hiệu ứng thật kỳ vọng, α, power, phương pháp, chia nhóm, thiếu dữ liệu/cụm. Một mẫu tình cờ đạt TOST không cho biết power tiền thiết kế.
18. Xấp xỉ chuẩn: `n=40` → power **≈0.552**; `n=80` → **≈0.812**; giá trị chỉ là minh họa với giả định đã chọn.
19. Nếu bản B khiến nhiều phiên chậm đến mức bỏ dở, chỉ giữ đơn thành công có thể làm mean đo được giảm giả tạo. Cần theo dõi completion rate, timeout, missing và thiết kế estimand.
20. Ví dụ: “Trên hai nhóm 40 người độc lập của dữ liệu giả định, chênh lệch mean B−A là +4 giây. Biên tương đương ±10 giây được giả định đã chốt trước. TOST α=.05 đạt (pTOST≈.0324), CI 90% [−1.33,9.33] nằm hoàn toàn trong biên, nên có bằng chứng mean tương đương dưới giả định mô hình. Kết quả không chứng minh P95 hay tỷ lệ hoàn tất tương đương, và ví dụ chỉ mô tả một mẫu nhân tạo. Cần đối soát dữ liệu timeout, đánh giá phân khúc và lập cỡ mẫu theo power trước khi áp dụng thật.”

## 18. Checklist trước khi công bố kết quả tương đương

- [ ] Câu hỏi nghiên cứu thật sự là **equivalence**, không chỉ **non-inferiority** hoặc superiority.
- [ ] Estimand nêu đủ **đối tượng, metric, hướng B−A, thời gian và bộ lọc**.
- [ ] Biên `L,U` có **đơn vị, căn cứ thực tế và ngày chốt trước khi mở dữ liệu**.
- [ ] Không dùng `p_difference>0.05` để tuyên bố tương đương.
- [ ] Giả thuyết gốc tương đương chứa **ít nhất một phía nằm ngoài biên**.
- [ ] TOST thực hiện **hai kiểm định một phía**, đúng dấu `t` và p-tail.
- [ ] Báo **p_lower, p_upper, p_TOST=max(...)**, không chỉ một p làm tròn.
- [ ] Sử dụng **CI 90%** cho TOST với `α=.05` trên cùng estimand/mô hình.
- [ ] CI tương đương phải **nằm hoàn toàn** trong vùng `(L,U)`.
- [ ] Báo hiệu ứng điểm, SE/CI, n, phương sai và cách đo cùng đơn vị.
- [ ] Có kiểm tra **ngẫu nhiên hóa, độc lập, ghép cặp, cụm và dữ liệu thiếu**.
- [ ] Welch/paired/log/quantile test phù hợp **đúng loại dữ liệu**.
- [ ] Đã kiểm tra **outlier, phân phối lệch, timeout, lựa chọn chỉ đơn thành công**.
- [ ] Có kế hoạch power/cỡ mẫu **trước thử nghiệm**, gồm SD, δ0, Δ, α và rơi rụng.
- [ ] Phân biệt **TOST không đạt** với **đã chứng minh không tương đương**.
- [ ] Không nới biên hoặc đổi metric sau khi thấy p-value để có kết luận đẹp.
- [ ] Các tiêu chí đồng chính và guardrail có **quy tắc kết luận và multiplicity**.
- [ ] Không suy “mọi khách tương đương” chỉ từ tương đương trung bình.
- [ ] Không suy hiệu ứng nhân quả nếu hai nhóm không được so sánh bằng thiết kế phù hợp.
- [ ] Báo rõ kết quả từ dữ liệu **giả định**, giới hạn và hành động cần xác minh.

**Ghi nhớ:** kiểm định tương đương **không phải** một kiểm định khác biệt với p-value lớn. Nó là một quyết định suy luận riêng: xác định trước **vùng hiệu ứng đủ nhỏ về mặt thực tế**, rồi kiểm tra có đủ bằng chứng cho rằng hiệu ứng nằm **hoàn toàn trong vùng ấy** hay không. Với TOST ở `α=.05`, cách đọc tương đương thường là **CI hai phía 90% nằm trọn trong hai biên**. Chọn đúng estimand, biên, thiết kế lấy mẫu và cách xử lý dữ liệu là điều kiện để kết luận có thể phục vụ quyết định kinh doanh có căn cứ.
