# Xây dựng phép hoán vị phù hợp với cách phân nhóm ban đầu

> **Nguyên tắc:** Trong kiểm định hoán vị (*permutation test*) cho một thử nghiệm, ta không tùy ý xáo trộn nhãn `treatment` và `control`. Ta chỉ xét những cách gán nhóm **có thể thực sự xuất hiện theo cơ chế gán ban đầu**. Nếu ban đầu phân ngẫu nhiên trong từng khối, hoán vị trong từng khối; nếu gán theo cụm, hoán vị **cả cụm**; nếu mỗi cặp có đúng một đơn vị treatment, đổi nhãn **trong từng cặp**. Hoán vị sai đơn vị hoặc sai ràng buộc có thể cho p-value sai dù mã chạy thành công.

Bài thuộc chương **Kiểm định nâng cao** của module **DATA_ANALYTICS**. Trong lộ trình chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, Python hoặc R được dùng để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đề xuất khuyến nghị có căn cứ. Kiểm định hoán vị đặc biệt hữu ích khi ta muốn tận dụng **cơ chế phân nhóm đã biết** để tính độ bất định, thay vì mặc định dùng một phân phối tham chiếu tiệm cận. Tuy vậy, một phép hoán vị chỉ đáng tin khi **không gian các cách gán và xác suất của chúng khớp thiết kế thực tế**.

**Sau bài học, bạn có thể:**

1. Xác định **đơn vị ngẫu nhiên hóa**, **ràng buộc phân bổ** và **không gian phép gán hợp lệ**.
2. Phân biệt hoán vị hoàn toàn, **hoán vị trong khối**, **đổi nhãn trong cặp** và **hoán vị theo cụm**.
3. Nêu giả thuyết không sắc nét của Fisher (*Fisher's sharp null*) và các điều kiện để cố định kết quả quan sát trong randomization test.
4. Xây phép kiểm định chính xác cho ví dụ **hai khối, mỗi khối bốn người, gán 2 treatment/2 control**, có tổng cộng **36** cách gán hợp lệ.
5. Cài đặt liệt kê chính xác và mô phỏng Monte Carlo bằng Python và R; hiểu p-value hai phía và hiệu chỉnh `(b+1)/(B+1)`.
6. Kiểm tra nguy cơ sai khi trộn khối, tách người trong cùng cụm, xử lý kết quả đến muộn, đổi thống kê sau khi nhìn dữ liệu hoặc diễn giải quá mức.

## 1. Bắt đầu từ thiết kế thử nghiệm chứ không từ hàm permutation

Giả sử một ứng dụng cho thuê thử một bước xác nhận đặt chỗ mới. Đội sản phẩm muốn biết thay đổi đó có tác động đến **điểm trải nghiệm hoàn tất đặt chỗ** hay không. Mỗi người dùng được gán đúng một phiên bản, rồi có một kết quả số đã đo sau cửa sổ theo dõi.

Trước khi viết một dòng mã, cần trả lời:

| Câu hỏi | Vì sao quan trọng? |
|---|---|
| **Ai/đơn vị nào nhận treatment?** | Người dùng, chủ nhà, cửa hàng, thành phố hay khung thời gian? Đây là đơn vị có thể đổi nhãn hợp lệ. |
| **Cách gán ban đầu là gì?** | 50/50 toàn mẫu, cố định số treatment theo từng thị trường, một treatment mỗi cặp, hay ngẫu nhiên ở cấp cụm? |
| **Các cách gán có đồng xác suất không?** | Không phải mọi cơ chế đều cho các phương án gán cùng xác suất. |
| **Khối/cặp được tạo khi nào?** | Các tiêu chí điều kiện hóa phải được xác định **trước khi có kết quả**, không lựa chọn vì thấy hiệu ứng đẹp. |
| **Đơn vị đo kết quả khác đơn vị gán không?** | Một chủ nhà có nhiều đơn không tạo nhiều lần gán ngẫu nhiên. |
| **Giả thuyết không là gì?** | Không hiệu ứng cho **từng đơn vị** (sharp null), hay chỉ bằng nhau về trung bình? |
| **Thống kê kiểm định là gì?** | Chênh lệch trung bình theo người, hiệu ứng có trọng số theo khối, tỷ lệ hay thống kê được chuẩn hóa? |
| **Một phía hay hai phía?** | Quy tắc xác định mức cực đoan phải cố định trước khi xem kết quả. |

**Dữ liệu trong bài đều là giả định phục vụ học tập**, không phải số liệu hoạt động thực tế. Việc dùng tên thị trường hoặc KPI minh họa không ngụ ý đã có thử nghiệm thực tại một doanh nghiệp.

### 1.1. Từ câu hỏi kinh doanh đến estimand

Ví dụ có thể đặt câu hỏi:

> “Nếu gán người dùng đủ điều kiện vào quy trình mới thay vì quy trình cũ, điểm trải nghiệm sau bảy ngày có thay đổi không?”

Cần xác định **điểm trải nghiệm** đo ra sao, phạm vi người dùng, thời gian chốt và hướng “tốt hơn”. Một chênh lệch trung bình quan sát `+4` điểm là **ước lượng**; một p-value từ hoán vị cho biết dữ liệu có cực đoan thế nào **dưới giả thuyết không và cơ chế gán**; hai đại lượng không thay thế nhau.

Nếu mục tiêu là **tác động trung bình nhân quả**, phải nói rõ quần thể và cách tổng hợp trọng số; p-value của Fisher cho **sharp null** không tự là CI cho tác động trung bình khi hiệu ứng có thể khác nhau giữa các đơn vị.

## 2. Cơ sở suy luận: phép gán, kết quả tiềm năng và sharp null

Với mỗi đơn vị `i`, ký hiệu:

- `Z_i\in\{0,1\}`: nhãn được gán, `1` = treatment, `0` = control.
- `Y_i(1)`: kết quả nếu đơn vị `i` được gán treatment.
- `Y_i(0)`: kết quả nếu đơn vị `i` được gán control.
- `Y_i^{obs}=Z_iY_i(1)+(1-Z_i)Y_i(0)`: kết quả quan sát khi có **consistency**, và khi can thiệp của người khác không tác động đến kết quả đơn vị này theo định nghĩa kết quả tiềm năng đơn giản.

**Giả thuyết không sắc nét của Fisher:**

\[
H_0^{F}:Y_i(1)=Y_i(0)\quad\text{cho mọi đơn vị }i.
\]

Dưới giả thuyết này, **kết quả mỗi người không đổi dù nhãn gán đổi**. Vì vậy khi thử các phương án gán hợp lệ, ta có thể **giữ cố định `Y_i^{obs}`** và chỉ thay `Z` để tái tính thống kê kiểm định.

Đây là nền tảng của **randomization inference**: xác suất đến từ **cơ chế gán nhóm**, được biết hoặc kiểm soát trong thử nghiệm, thay vì buộc phải giả định phân phối chuẩn của kết quả cá thể.

### Sharp null khác với weak null

**Giả thuyết không về tác động trung bình** có thể là:

\[
H_0^{avg}:\frac1N\sum_{i=1}^N
\left[Y_i(1)-Y_i(0)\right]=0.
\]

Điều này **không yêu cầu** từng người có hiệu ứng bằng 0. Nếu người A được lợi và người B bị hại với mức triệt tiêu nhau, weak null có thể đúng còn Fisher sharp null sai.

Do đó, một randomization test hoán vị **kết quả giữ nguyên** theo `H_0^F` là phép kiểm định chính xác cho **sharp null** trong điều kiện phù hợp, không mặc định là kiểm định chính xác cho mọi weak null. Để suy luận về tác động trung bình khi hiệu ứng dị biệt, có thể cần thống kê chuẩn hóa (*studentized*), sai số chuẩn theo thiết kế hoặc phương pháp suy luận khác.

### Điều kiện không thể bỏ qua

- **Gán ngẫu nhiên theo cơ chế đã ghi nhận:** các phương án trong không gian gán phải phản ánh cách thử nghiệm thật sự đã vận hành.
- **Không can thiệp lẫn nhau theo mô hình sử dụng:** ví dụ nhóm treatment của một người không làm thay đổi kết quả người control qua mạng xã hội, quảng cáo hoặc nguồn cung dùng chung; nếu có spillover, cần mô hình/phép kiểm định thiết kế cho interference.
- **Kết quả được định nghĩa ổn định:** không đổi cửa sổ hoặc chỉ giữ người có kết quả thuận lợi sau khi biết nhãn.
- **Đơn vị và khóa đúng:** một người có nhiều event vẫn chỉ là một đơn vị được gán, trừ khi thiết kế thật sự gán theo event.
- **Thống kê và hướng kiểm định đã xác định:** không chọn phép thống kê hoặc phân khúc sau khi nhìn kết quả để tối ưu p.

## 3. Bản đồ phép hoán vị theo thiết kế ban đầu

| Thiết kế thực tế | Không gian gán hợp lệ dưới `H_0^F` | **Không được** làm |
|---|---|---|
| **Completely randomized**, cố định `n_T` trong `N` đơn vị | Chọn đúng `n_T` đơn vị treatment trong `N`; có `\binom N{n_T}` phương án đồng xác suất nếu thiết kế là chọn đều. | Gán treatment/control độc lập Bernoulli trong mỗi lần nếu thiết kế đã cố định chính xác `n_T`. |
| **Bernoulli randomization** với `P(Z_i=1)=p_i` | Mô phỏng từng nhãn theo xác suất gán đã biết, hoặc điều kiện hóa hợp lệ nếu có lý do; phương án có thể không đồng xác suất. | Xem mặc định mọi tập nhãn có cùng số treatment là cùng một thiết kế, hoặc hoán vị tùy ý bỏ xác suất không đều. |
| **Randomized blocks / stratification** | Hoán vị **trong từng khối**, giữ đúng số treatment của mỗi khối đã được thiết kế. | Xáo nhãn xuyên khối làm thay đổi số treatment theo khối. |
| **Matched pairs**, đúng 1 treatment trong mỗi cặp | Với mỗi cặp, chỉ đổi ai là treatment; `2^K` cách gán cho `K` cặp nếu xác suất mỗi lựa chọn 1/2 độc lập. | Hoán vị xuyên cặp hoặc tự xem hai người một cặp như hai quan sát độc lập trong phép randomization. |
| **Cluster-randomized**, gán theo chủ nhà/cửa hàng | Hoán vị **nhãn của cả cụm** theo cơ chế gán cụm; các thành viên trong cụm giữ cùng nhãn. | Hoán vị nhãn từng người hoặc từng đơn trong cùng cụm. |
| **Blocked cluster randomization** | Hoán vị **cụm trong từng khối cụm** và giữ quota theo khối. | Hoán vị cá nhân, hoặc chuyển cụm từ khối này sang khối khác. |
| **Restricted / rerandomization** | Chỉ lấy các phân bổ thỏa **quy tắc cân bằng đã được dùng khi gán**, với đúng xác suất của thiết kế thực. | Đưa cả các phân bổ vốn đã bị từ chối vào phân phối tham chiếu. |

Đừng nhầm **khối** với **cụm**: “chia khối theo thành phố, rồi ngẫu nhiên hóa **người dùng trong từng thành phố**” khác hoàn toàn “ngẫu nhiên hóa **cả thành phố**”. Hai thiết kế có số đơn vị độc lập, khả năng suy luận và không gian gán khác nhau.

### Nguyên tắc tổng quát

Gọi `\Omega` là tập các phép gán `z` có thể sinh ra từ thiết kế thực, và `P(Z=z)` là xác suất gán đó. Với thống kê `T(z,y)` và dữ liệu quan sát `(z_{obs},y_{obs})`, dưới Fisher sharp null:

\[
p_{\mathrm{rand}}
=\sum_{z\in\Omega}P(Z=z)\,
\mathbf1\!\left(
T(z,y_{obs})\text{ ít nhất cực đoan như }T_{obs}
\right).
\]

Nếu mọi phương án trong `\Omega` **đồng xác suất**, công thức là **tỷ lệ đếm** số phương án ít nhất cực đoan trong toàn bộ phương án hợp lệ. Nếu xác suất **không đều**, phải tính trọng số theo cơ chế hoặc **mô phỏng từ chính cơ chế gán đó**.

## 4. Ví dụ chính: thử nghiệm chia khối theo thị trường

Giả sử trong một đợt nghiên cứu nhỏ, có **8 người dùng khác nhau** thuộc **hai thị trường A và B**. Mỗi thị trường có bốn người; hệ thống đã gán ngẫu nhiên **chính xác 2 người treatment và 2 người control trong mỗi thị trường**. Việc chọn ai trong bốn người là treatment **đồng xác suất**, độc lập giữa hai thị trường.

Trong ví dụ, mỗi người có một điểm kết quả số sau đo lường. Để tránh nhầm lẫn giữa khối với đơn vị gán, hãy nhớ **người dùng** được ngẫu nhiên hóa, không phải thị trường.

| unit_id | market (khối) | outcome_score | Nhãn gán quan sát |
|---|---|---:|---|
| A01 | A | 1 | control |
| A02 | A | 3 | control |
| A03 | A | 5 | treatment |
| A04 | A | 7 | treatment |
| B01 | B | 10 | control |
| B02 | B | 12 | control |
| B03 | B | 14 | treatment |
| B04 | B | 16 | treatment |

**Dữ liệu giả định:** các điểm này được chọn để việc liệt kê dễ tính; không phải minh chứng treatment đã gây thay đổi điểm. Ta tạm dùng `H_0^F` để xem phân bổ quan sát cực đoan đến mức nào nếu treatment hoàn toàn không có tác động lên từng điểm.

### 4.1. Thống kê quan sát theo khối

Trong thị trường A:

\[
\bar Y_{A,T}=(5+7)/2=6,\quad
\bar Y_{A,C}=(1+3)/2=2,
\quad D_A=6-2=+4.
\]

Trong thị trường B:

\[
\bar Y_{B,T}=(14+16)/2=15,\quad
\bar Y_{B,C}=(10+12)/2=11,
\quad D_B=15-11=+4.
\]

Với mục tiêu **trung bình có trọng số theo số người**, chọn trọng số `w_b=N_b/N`. Hai khối cùng có bốn người nên `w_A=w_B=1/2`:

\[
T_{\mathrm{obs}}
=\sum_{b\in\{A,B\}}w_b
(\bar Y_{b,T}-\bar Y_{b,C})
=\tfrac12(4)+\tfrac12(4)
=\boxed{+4\text{ điểm}}.
\]

**Ý nghĩa:** Chênh lệch **quan sát** là +4 điểm. Đây không tự chứng minh treatment gây +4. Statistic dùng trong phép kiểm định phải được cố định **trước khi** liệt kê các cách gán; nếu muốn dùng trọng số khác, phải nêu estimand và nguyên tắc trọng số.

Khi các khối khác kích thước, `w_b=N_b/N` là một lựa chọn để phản ánh trung bình **theo đơn vị**; nếu mục tiêu của báo cáo là “mỗi thị trường có trọng số ngang nhau” thì trọng số có thể khác, nhưng đó là **một estimand khác**.

## 5. Liệt kê tất cả phép gán hợp lệ: 36 thay vì 70

### 5.1. Một khối bốn người: chọn 2 treatment

Trong một thị trường bốn người, số cách chọn hai người treatment là:

\[
\binom42=6.
\]

Với thị trường A, dãy kết quả cố định dưới sharp null là `[1,3,5,7]`. Chênh lệch trung bình treatment trừ control cho sáu tổ hợp:

| Hai vị trí treatment trong A | Điểm treatment | Điểm control | `D_A` |
|---|---|---|---:|
| (1, 2) | 1, 3 | 5, 7 | **−4** |
| (1, 3) | 1, 5 | 3, 7 | **−2** |
| (1, 4) | 1, 7 | 3, 5 | **0** |
| (2, 3) | 3, 5 | 1, 7 | **0** |
| (2, 4) | 3, 7 | 1, 5 | **+2** |
| (3, 4) | 5, 7 | 1, 3 | **+4** |

Thị trường B có điểm `[10,12,14,16]`, chỉ khác A bởi một hằng số cộng 9, nên sáu chênh lệch cũng là **−4, −2, 0, 0, +2, +4**.

### 5.2. Ghép các phương án của hai khối

Hai thị trường gán độc lập theo quota, nên tổng số phương án hợp lệ:

\[
|\Omega|=\binom42\times\binom42
=6\times6=\boxed{36}.
\]

Thống kê của mỗi phương án:

\[
T(z)=\frac12D_A(z_A)+\frac12D_B(z_B).
\]

Chênh lệch quan sát `+4` là **giá trị lớn nhất** trong 36 phương án. Khi kiểm định **hai phía**, quy tắc cực đoan được chốt là `|T(z)|\geq|T_{obs}|`:

- Chỉ có **1** phương án cho `T=+4`: chọn hai kết quả cao nhất làm treatment ở **cả hai khối**.
- Chỉ có **1** phương án cho `T=-4`: chọn hai kết quả thấp nhất làm treatment ở **cả hai khối**.
- Không có phương án nào vượt `|4|`.

Do đó:

\[
p_{\mathrm{exact,2s}}
=\frac{1+1}{36}
=\frac2{36}
=\boxed{0{,}05556\ \text{(xấp xỉ)}}.
\]

**Kết luận kiểm định:** Với `\alpha=0,05` định trước, p-value hai phía **lớn hơn 0,05**, nên **không bác bỏ Fisher sharp null** theo phép kiểm định này. Dù chênh lệch quan sát +4 là cực đại theo hướng dương, không được kết luận “không có tác động”; thiết kế chỉ có 36 phương án nên **độ phân giải p-value hạn chế**.

Nếu `H_1` tăng **một phía** thực sự đã được xác định trước, p-value cho hướng `T\geq T_{obs}` trong ví dụ là `1/36\approx0,02778`. **Không được** nhìn kết quả +4 rồi chuyển từ hai phía sang một phía để đạt ngưỡng 0,05.

### 5.3. Vì sao không chọn 4 treatment từ cả 8 người?

Nếu bỏ ràng buộc thị trường và hoán vị 4 nhãn treatment trên 8 người, sẽ có:

\[
\binom84=\boxed{70}
\]

phương án. Nhiều phương án trong 70 phương án này có **0, 1, 3 hoặc 4 người treatment ở một thị trường** — những phân bổ **không thể xảy ra** theo thiết kế đã ghi.

Vì thị trường A và B còn có **mức điểm nền khác nhau rõ**, việc hoán vị xuyên khối tạo phân phối tham chiếu khác. Dù kết quả là một con số p-value hợp cú pháp, đó là p-value cho **cơ chế gán khác**, không phải thử nghiệm này.

**Quy tắc không thể thay thế:** Khóa thị trường làm block, giữ 2 treatment/2 control **trong từng block** ở **mọi phương án**, thay vì chỉ giữ 4 treatment/4 control toàn bộ.

## 6. Python: kiểm định hoán vị chính xác theo khối

Đoạn mã sau dùng Python, `itertools` và NumPy; **không cần file ngoài**. Dữ liệu chính xác là tám dòng ở mục 4. Các phép `assert` giúp đối chiếu số phương án và p-value khi chạy trong môi trường học.

```python
from itertools import combinations, product

import numpy as np

# Outcome cố định dưới Fisher sharp null.
y_a = np.array([1.0, 3.0, 5.0, 7.0])
y_b = np.array([10.0, 12.0, 14.0, 16.0])

# Trong mỗi khối: chính xác 2/4 người nhận treatment.
choices_a = list(combinations(range(4), 2))
choices_b = list(combinations(range(4), 2))


def block_mean_difference(y, treated_indices):
    """Mean(treatment) - Mean(control) trong một khối."""
    treated = np.zeros(len(y), dtype=bool)
    treated[list(treated_indices)] = True

    assert treated.sum() == 2
    assert (~treated).sum() == 2

    return float(y[treated].mean() - y[~treated].mean())


def blocked_statistic(idx_a, idx_b):
    """Thống kê có trọng số khối 4/8 và 4/8."""
    d_a = block_mean_difference(y_a, idx_a)
    d_b = block_mean_difference(y_b, idx_b)
    return 0.5 * d_a + 0.5 * d_b


# Nhãn quan sát: hai vị trí cuối mỗi khối là treatment.
obs_idx_a = (2, 3)  # Python dùng chỉ số 0-based.
obs_idx_b = (2, 3)
t_observed = blocked_statistic(obs_idx_a, obs_idx_b)

# Liệt kê CHỈ những phân bổ hợp lệ trong từng khối.
all_stats = np.array([
    blocked_statistic(idx_a, idx_b)
    for idx_a, idx_b in product(choices_a, choices_b)
])

extreme = np.abs(all_stats) >= abs(t_observed) - 1e-12
p_exact_two_sided = np.mean(extreme)

assert len(choices_a) == 6
assert len(choices_b) == 6
assert len(all_stats) == 36
assert np.isclose(t_observed, 4.0)
assert np.count_nonzero(extreme) == 2
assert np.isclose(p_exact_two_sided, 2 / 36)

print("Số phương án hợp lệ:", len(all_stats))
print("Thống kê quan sát:", t_observed)
print("Số phương án ít nhất cực đoan:", np.count_nonzero(extreme))
print("Exact randomization p (two-sided):", p_exact_two_sided)
```

**Phân tích từng phần:**

- `combinations(range(4), 2)` tạo **6** cách chọn hai vị trí treatment trong mỗi khối.
- `product(choices_a, choices_b)` tạo tích Descartes **36** phương án, đúng cách hai khối được ngẫu nhiên hóa độc lập.
- `blocked_statistic()` được tính **giống hệt** cho phân bổ thực tế và mọi phân bổ giả định.
- `np.abs()` thể hiện quy tắc **hai phía** đã chọn. Nếu thống kê không có đối xứng hoặc một phía, cần xác định “ít nhất cực đoan” theo mục tiêu và thiết kế, không mặc định dùng trị tuyệt đối.
- `1e-12` chỉ là dung sai để tránh loại nhầm giá trị cực đại khi dùng số thực dấu phẩy động; nó **không thay đổi** cơ chế ngẫu nhiên.
- Khi liệt kê toàn bộ 36 phương án đồng xác suất, `2/36` là **p-value chính xác có điều kiện theo thiết kế và Fisher sharp null**. “Chính xác” ở đây không có nghĩa dữ liệu hay giả định nhân quả chắc chắn đúng.

### 6.1. Đối soát thiết kế ngay từ dữ liệu đầu vào

Trong dữ liệu sản xuất, cần kiểm tra đơn vị và quota trước khi tạo không gian gán:

```python
import pandas as pd

experiment = pd.DataFrame({
    "user_id": ["A01", "A02", "A03", "A04",
                "B01", "B02", "B03", "B04"],
    "market": ["A"] * 4 + ["B"] * 4,
    "group": (["control", "control", "treatment", "treatment"]
              * 2),
    "outcome_score": [1, 3, 5, 7, 10, 12, 14, 16],
})

assert experiment["user_id"].is_unique
assert experiment["outcome_score"].notna().all()
assert experiment.groupby("market").size().to_dict() == {
    "A": 4, "B": 4
}

quota = pd.crosstab(experiment["market"], experiment["group"])
assert quota.loc["A", "treatment"] == 2
assert quota.loc["A", "control"] == 2
assert quota.loc["B", "treatment"] == 2
assert quota.loc["B", "control"] == 2

print(quota)
```

Các kiểm tra trên chỉ chứng minh **bảng đầu vào trùng với mô tả**. Không chứng minh mã phân bổ thực tế đã chọn đều 6 cách trong từng khối; điều đó cần đối chiếu tài liệu/cơ chế assignment, log tạo nhóm và nguyên tắc loại trừ.

## 7. Khi có quá nhiều phương án: hoán vị Monte Carlo

Khi `\Omega` rất lớn, liệt kê hết có thể tốn tài nguyên. Có thể lấy ngẫu nhiên `B` phép gán **từ cơ chế gán ban đầu** và tính thống kê mỗi lần.

Trong ví dụ hai khối, phép liệt kê chính xác chỉ có 36 phương án nên **nên ưu tiên exact**. Đoạn sau chỉ minh họa Monte Carlo; trong thực tế nó hữu ích khi số phương án rất lớn.

```python
import numpy as np

rng = np.random.default_rng(2026)
B = 9_999

simulated_stats = np.empty(B)

for b in range(B):
    # Lấy 2 trong 4 ở MỖI khối, không xáo nhãn xuyên khối.
    idx_a = tuple(rng.choice(4, size=2, replace=False))
    idx_b = tuple(rng.choice(4, size=2, replace=False))
    simulated_stats[b] = blocked_statistic(idx_a, idx_b)

count_extreme = np.count_nonzero(
    np.abs(simulated_stats) >= abs(t_observed) - 1e-12
)

# Quy tắc p Monte Carlo bảo thủ và tránh p=0 từ mẫu hữu hạn.
p_mc = (count_extreme + 1) / (B + 1)

print("Estimated randomization p:", p_mc)
print("Exact reference:", p_exact_two_sided)
```

### Hiểu đúng `(b+1)/(B+1)`

Trong đó `b` là số lần mô phỏng cho thống kê ít nhất cực đoan như quan sát, `B` là tổng lần mô phỏng. Công thức

\[
\widehat p_{MC}=\frac{b+1}{B+1}
\]

là một cách hiệu chỉnh thường dùng cho **Monte Carlo permutation/randomization p-value**, tránh báo p = 0 chỉ vì chưa gặp phương án cực đoan trong `B` lần rút. Nó cũng có thể cho một kiểm định Monte Carlo hợp lệ theo thiết lập hoán vị phù hợp khi quan sát và các mẫu mô phỏng được trao đổi theo đúng giả thuyết và thiết kế.

**Lưu ý:**

- Nếu `B` hữu hạn, p ước lượng có **sai số mô phỏng**; cùng seed và quy trình sẽ tái lập được kết quả, nhưng kết quả không nhất thiết trùng `2/36`.
- Khi p sát ngưỡng `\alpha`, cần tăng `B` hoặc liệt kê chính xác nếu có thể, và công bố **B, seed, phương pháp lấy mẫu, hướng kiểm định**.
- Không dùng `b/B` rồi báo **p=0** như một xác suất bằng 0 tuyệt đối.
- Không thay `B` bằng số lượng dòng của dữ liệu. Số phép mô phỏng là số lần rút gán; cỡ mẫu nghiên cứu và số đơn vị được gán là chuyện khác.
- Nếu thiết kế gán **không đồng xác suất**, các phép Monte Carlo phải được tạo theo **xác suất đúng của thiết kế**, không lấy hoán vị đều đơn giản.

## 8. R: liệt kê đúng không gian gán theo khối

R tiêu chuẩn có `combn()` để chọn tổ hợp và `expand.grid()` để tạo các cặp lựa chọn giữa khối. Ví dụ tương đương Python ở mục 6:

```r
# Hai khối có 4 người, mỗi khối đúng 2 treatment.
y_a <- c(1, 3, 5, 7)
y_b <- c(10, 12, 14, 16)

choices_a <- combn(1:4, 2, simplify = FALSE)
choices_b <- combn(1:4, 2, simplify = FALSE)

block_diff <- function(y, treated_idx) {
  stopifnot(length(treated_idx) == 2)
  mean(y[treated_idx]) - mean(y[-treated_idx])
}

blocked_stat <- function(idx_a, idx_b) {
  0.5 * block_diff(y_a, idx_a) +
    0.5 * block_diff(y_b, idx_b)
}

# Trong R, chỉ số của vị trí treatment bắt đầu từ 1.
obs_stat <- blocked_stat(c(3L, 4L), c(3L, 4L))

grid <- expand.grid(
  ia = seq_along(choices_a),
  ib = seq_along(choices_b)
)

all_stats <- vapply(
  seq_len(nrow(grid)),
  function(k) {
    blocked_stat(
      choices_a[[grid$ia[k]]],
      choices_b[[grid$ib[k]]]
    )
  },
  numeric(1)
)

extreme <- abs(all_stats) >= abs(obs_stat) - 1e-12
p_exact <- mean(extreme)

stopifnot(
  length(choices_a) == 6L,
  length(choices_b) == 6L,
  length(all_stats) == 36L,
  isTRUE(all.equal(obs_stat, 4)),
  sum(extreme) == 2L,
  isTRUE(all.equal(p_exact, 2 / 36))
)

print(list(
  n_assignments = length(all_stats),
  observed_stat = obs_stat,
  n_extreme = sum(extreme),
  p_two_sided = p_exact
))
```

### 8.1. Mô phỏng Monte Carlo bằng R

```r
set.seed(2026)
B <- 9999L

sim_stats <- replicate(
  B,
  blocked_stat(
    sample.int(4, 2, replace = FALSE),
    sample.int(4, 2, replace = FALSE)
  )
)

b <- sum(abs(sim_stats) >= abs(obs_stat) - 1e-12)
p_mc <- (b + 1) / (B + 1)

print(c(p_exact = p_exact, p_monte_carlo = p_mc))
```

R và Python có **cơ chế sinh số ngẫu nhiên khác nhau**, nên dù cùng seed 2026, danh sách hoán vị và p Monte Carlo không nhất thiết trùng từng chữ số. Điều cần tương đương là **không gian gán, thống kê, công thức p và giả định**, không phải từng lần rút mô phỏng. Giá trị **exact 2/36** thì phải trùng khi triển khai đúng.

## 9. Thiết kế ghép cặp: chỉ đổi nhãn trong từng cặp

Giả sử đội sản phẩm ghép mỗi người thuộc treatment với một người control **trước khi gán**, dựa trên đặc điểm cơ bản. Trong **mỗi cặp**, một người được chọn ngẫu nhiên làm treatment và người còn lại làm control; xác suất chọn một trong hai người là 1/2.

Với `K` cặp độc lập, không gian gán có:

\[
|\Omega|=2^K.
\]

### 9.1. Ví dụ bốn cặp độc lập với ví dụ hai thị trường

Đây là **một bộ dữ liệu giả định mới**, không gộp vào tám người mục 4:

| Cặp | Điểm người treatment quan sát | Điểm người control quan sát | Hiệu `d_k=T-C` |
|---|---:|---:|---:|
| P1 | 8 | 10 | −2 |
| P2 | 11 | 13 | −2 |
| P3 | 9 | 10 | −1 |
| P4 | 12 | 13 | −1 |

Trung bình hiệu quan sát:

\[
\bar d_{obs}=(-2-2-1-1)/4=-1{,}5.
\]

Dưới **Fisher sharp null**, nếu đổi nhãn ai là treatment trong một cặp, hiệu `d_k` đổi dấu nhưng trị tuyệt đối không đổi. Do đó phép hoán vị hợp lệ là **lật dấu từng cặp** `d_k\mapsto\pm d_k`, không hoán vị nhãn xuyên cặp.

Với bốn cặp, có `2^4=16` cách lật dấu. Thống kê hai phía `|\bar d|` lớn nhất 1,5 ở hai cấu hình mọi hiệu cùng dấu; vì vậy:

\[
p_{\mathrm{exact,paired,2s}}=\frac{2}{16}=\boxed{0{,}125}.
\]

**Đây không phải kết quả “cặp không khác nhau”.** Nó chỉ cho thấy bằng chứng theo phép kiểm định và mẫu bốn cặp là chưa đủ để bác bỏ sharp null ở mức 5%.

### 9.2. Python: lật dấu theo cặp

```python
from itertools import product

import numpy as np

pair_diffs = np.array([-2.0, -2.0, -1.0, -1.0])
observed_paired = float(pair_diffs.mean())

stats_paired = np.array([
    np.mean(pair_diffs * np.array(signs))
    for signs in product([-1, 1], repeat=len(pair_diffs))
])

p_paired_two_sided = np.mean(
    np.abs(stats_paired) >= abs(observed_paired) - 1e-12
)

assert len(stats_paired) == 16
assert np.isclose(observed_paired, -1.5)
assert np.count_nonzero(
    np.abs(stats_paired) >= 1.5 - 1e-12
) == 2
assert np.isclose(p_paired_two_sided, 2 / 16)
```

**Không lạm dụng phép lật dấu:** Nếu dữ liệu là **trước/sau của cùng người** và tất cả đều nhận thay đổi ở cùng thời điểm, không có ngẫu nhiên hóa ai nhận phiên bản nào trong từng cặp, thì lật dấu **không tự là randomization test chính xác**. Có thể có giả định đối xứng/trao đổi khác hỗ trợ một phép kiểm định hoán vị, nhưng cần nêu và biện hộ riêng; xu hướng thời gian, mùa vụ và học hỏi có thể phá giả định.

## 10. Gán theo cụm: không bao giờ tách nhãn từng người trong cụm

Giả sử thử nghiệm triển khai giao diện mới **theo chủ nhà**: tất cả đơn của một chủ nhà đều nhận một phiên bản. Một chủ nhà có 30 đơn tạo **30 kết quả**, nhưng chỉ có **một đơn vị được gán ngẫu nhiên**.

Nếu có sáu chủ nhà, chọn đều ba chủ nhà treatment và ba chủ nhà control:

\[
|\Omega|=\binom63=20.
\]

**Phương án gán hợp lệ:** chọn ba **chủ nhà** treatment, giữ toàn bộ đơn thuộc mỗi chủ nhà cùng nhãn. Không hoán vị treatment ở cấp **đơn** rồi xem đó là hàng nghìn đơn vị độc lập.

Nếu chỉ có sáu cụm với ba/ba, một kiểm định hai phía dựa trên thống kê chênh lệch trung bình cụm với phân bổ đối xứng có **độ phân giải rất thô**: nếu cặp phương án cực đoan đối nhau là duy nhất, p hai phía nhỏ nhất là `2/20=0,10`. Hàng nghìn giao dịch trong sáu cụm **không tạo thêm phương án gán cụm**.

### 10.1. Chọn thống kê theo mục tiêu

- Nếu **mỗi chủ nhà có trọng số như nhau**, dùng chênh lệch trung bình giữa **điểm tổng hợp mỗi chủ nhà**. Khi đó chủ nhà có 5 đơn và 50 đơn đóng góp ngang nhau.
- Nếu mục tiêu là **mỗi đơn có trọng số như nhau**, phải có định nghĩa estimand và cách xử lý kích thước cụm khác nhau; không mặc định hiệu ứng bằng trung bình đơn giản của sáu chủ nhà.
- Nếu kích thước cụm khác nhau và liên quan đến outcome/treatment, lựa chọn trọng số và mô hình bất định cần được quyết định cẩn thận. Khi có ít cụm, các phương pháp tiệm cận thông thường có thể kém tin cậy.
- Nếu **gán cả thành phố**, không được chia hàng nghìn người thành các “đơn vị gán” mới; độ tin cậy chịu ràng buộc bởi số thành phố.

### 10.2. Phân biệt khối và cụm bằng hai câu hỏi

1. **Có thể có một người trong nhóm treatment và người khác control trong cùng thành phố/chủ nhà không, theo cơ chế gán thật?** Nếu có, có thể thành phố là **khối** còn người dùng là đơn vị gán. Nếu không, thành phố/chủ nhà có thể là **cụm được gán**.
2. **Số người treatment trong mỗi khối/cụm có được cố định khi gán không?** Nếu cố định, phải giữ quota; nếu dùng Bernoulli hoặc cơ chế phức tạp hơn, phải mô phỏng chính xác cơ chế đó.

Đừng suy đơn vị ngẫu nhiên hóa chỉ từ tên cột `market` hoặc `host_id`; phải đối chiếu thiết kế sản phẩm và log assignment.

## 11. Hoán vị khi xác suất gán không đều hoặc có ràng buộc nâng cao

### 11.1. Phân bổ với xác suất khác nhau

Giả sử nhóm VIP chỉ có xác suất nhận treatment 20%, còn nhóm khác 50%, và nhãn được sinh độc lập theo xác suất từng người. Không gian gán có thể gồm nhiều số lượng treatment khác nhau; mỗi phương án không nhất thiết đồng xác suất.

Khi đó, nếu thực hiện randomization inference dưới sharp null, phải tính p-value bằng **trọng số xác suất gán** hoặc tạo các lần gán Monte Carlo theo chính các xác suất và ràng buộc. **Hoán vị đều các nhãn giữ nguyên số treatment toàn mẫu** không tự khớp thiết kế.

### 11.2. Rerandomization / giới hạn cân bằng trước triển khai

Một số thử nghiệm liên tục sinh phân bổ đến khi đạt tiêu chuẩn cân bằng covariate xác định trước. Khi đó **cơ chế gán thực** chỉ chấp nhận những phân bổ thỏa tiêu chuẩn; permutation test phải tính đến **bộ lọc được định trước** đó và xác suất của các phân bổ được chấp nhận.

Không được tự đặt điều kiện “chỉ các phân bổ có p-value đẹp” sau khi nhìn outcome; điều kiện ràng buộc phải đến từ thiết kế ban đầu, không phải tối ưu kết quả.

### 11.3. Chạy theo ngày, ca làm hoặc switchback

Trong thử nghiệm *switchback*, mỗi cửa hàng/thị trường luân phiên treatment/control theo **khung thời gian được thiết kế**, nhưng kết quả giữa các khung gần nhau có thể phụ thuộc và có *carryover*. Phép hoán vị phải tôn trọng **đơn vị khung thời gian được gán**, lịch cân bằng và bất kỳ ràng buộc thứ tự nào.

Không xáo nhãn từng giao dịch trong chuỗi thời gian. Cũng không tự giả định đổi nhãn tùy ý giữa các ngày là hợp lệ nếu assignment thật được phân bổ theo tuần, theo chuỗi luân phiên bắt buộc hoặc chịu ảnh hưởng mùa vụ.

## 12. Lựa chọn thống kê và cách đánh giá hiệu ứng

### 12.1. Thống kê hai phía không nhất thiết chỉ có một cách

Ví dụ chính dùng:

\[
T=\sum_b w_b(\bar Y_{b,T}-\bar Y_{b,C}).
\]

Với outcome có phương sai rất khác giữa các nhóm hoặc kích thước khối không đều, có thể cân nhắc **thống kê chuẩn hóa**:

\[
T_{\mathrm{stud}}
=\frac{\widehat{\Delta}}{\widehat{SE}(\widehat{\Delta})}.
\]

Khi tính phân phối randomization, phải tính **lại cùng một công thức thống kê**, bao gồm thành phần SE nếu đó là thống kê đã chọn, cho mỗi phân bổ. Không so `T_{obs}` đã chuẩn hóa với các `T(z)` chưa chuẩn hóa.

Đặc biệt khi muốn kiểm định **weak null về tác động trung bình**, một permutation test đổi nhãn đơn giản dùng chênh lệch thô có thể không kiểm soát lỗi theo mong muốn dưới hiệu ứng dị biệt và phương sai khác nhau. Cần phương pháp dựa trên thiết kế và thống kê có hiệu chỉnh phù hợp, không tự gắn nhãn “exact” cho một bài toán khác sharp null.

### 12.2. Randomization p-value không phải kích thước tác động

Trong ví dụ hai khối:

- `\widehat{\Delta}=+4` điểm là **thống kê chênh lệch quan sát**.
- `p_{\mathrm{exact,2s}}=2/36\approx0,0556` là **độ cực đoan của thống kê nếu sharp null đúng và gán theo khối đúng**.
- P-value **không** là xác suất hiệu ứng thật bằng 0 hay xác suất treatment có lợi.
- P-value không cho biết liệu **+4 điểm** đủ tạo giá trị kinh doanh so với chi phí, rủi ro hoặc các KPI guardrail.

Có thể xây khoảng ước lượng bằng cách **đảo các phép kiểm định randomization dưới các sharp null giả định có hiệu ứng cố định** (ví dụ `Y_i(1)-Y_i(0)=\tau` cho mọi đơn vị), khi các giả định đó phù hợp. Nhưng khoảng cho **một hiệu ứng hằng** không tự là CI không điều kiện cho **tác động trung bình với hiệu ứng dị biệt**. Trường hợp này cần phương pháp suy luận được chọn theo estimand và thiết kế.

### 12.3. Khi nào p-value rất nhỏ vẫn không đáng tin?

- Chọn lại thống kê hoặc hướng kiểm định sau khi thấy dữ liệu.
- Thử nhiều KPI/phân khúc và chỉ báo một p-value thuận lợi.
- Nhìn dashboard liên tục rồi dừng khi đạt `p<0,05` mà không điều chỉnh thiết kế tuần tự.
- Dữ liệu bị lọc theo **biến hậu can thiệp** như chỉ những ai đã nhấp vào giao diện.
- Một người tạo nhiều dòng khiến dữ liệu bị đếm như nhiều đơn vị gán.
- Có **spillover**, gán nhầm nhóm hoặc không tuân thủ phiên bản.
- Quá trình gán thực có ràng buộc không được đưa vào phép mô phỏng.

Các vấn đề này **không biến mất** chỉ vì dùng phép kiểm định phi tham số hoặc chạy 100.000 lần hoán vị.

## 13. Kiểm soát chất lượng trước và sau khi tính phép hoán vị

Một quy trình kiểm định hoán vị có thể kiểm toán được nên lưu **hợp đồng thiết kế**, **danh mục đơn vị**, **hàm thống kê**, **cách lấy mẫu các phân bổ** và **kết quả đối soát**.

### 13.1. Trước khi chạy

| Kiểm tra | Cách xác minh |
|---|---|
| **Đơn vị gán** | `user_id`/`host_id`/`cluster_id` duy nhất ở cấp được gán; không đếm nhiều event như nhiều đơn vị. |
| **Cơ chế gán** | Tài liệu hoặc log cho biết block, quota, xác suất, đơn vị cụm, thời gian và cơ chế ngẫu nhiên. |
| **Quota quan sát** | Ví dụ chính có đúng 2 treatment và 2 control trong mỗi thị trường. |
| **Độ đầy đủ kết quả** | Cửa sổ theo dõi như nhau, người chưa đủ thời gian không được âm thầm xem là 0; outcome thiếu theo nhóm được kiểm tra. |
| **Tính nhất quán can thiệp** | Người được gán có thực sự nhận treatment không? Muốn đo tác động *assignment* hay tác động *treatment nhận được*? |
| **Phân khúc và trọng số** | Khối được xác định trước, trọng số hợp lý với quần thể mục tiêu. |
| **Null và thống kê** | Fisher sharp null hay weak null; một/hai phía; thang đo hiệu ứng đã chốt. |
| **Lý do dùng Monte Carlo** | Số phép gán quá lớn hay không; nếu nhỏ, dùng exact để tránh sai số mô phỏng. |

### 13.2. Sau khi chạy

- Đối soát số phương án đúng công thức: ví dụ **`6\times6=36`**.
- Kiểm tra mọi phương án giữ **quota và đơn vị gán**, không có nhãn sai block hoặc tách cụm.
- Đảm bảo thống kê quan sát được tính bằng **cùng hàm** với các thống kê giả định.
- Kiểm tra quy tắc hai phía/một phía và việc xử lý **giá trị bằng nhau (ties)**: dạng thường dùng là **ít nhất cực đoan `\geq`**, bao gồm ties, không chỉ `>`.
- Nếu exact, so số phương án cực đoan `b` với số phương án `|\Omega|`; nếu Monte Carlo, báo `B`, số cực đoan, công thức `+1`, seed và độ ổn định theo số lần mô phỏng.
- Lưu **ước lượng hiệu ứng và đơn vị** bên cạnh p-value, không tự biến “bác bỏ/không bác bỏ” thành quyết định triển khai.
- Nếu có kiểm định nhiều metric, nhiều lần xem hoặc kết thúc sớm, xác minh quy tắc **kiểm soát lỗi toàn quy trình**, không chỉ lỗi của một kiểm định.

### 13.3. Khi chất lượng dữ liệu không đạt

Một số lỗi không thể sửa bằng cách “hoán vị lại”:

- **Không tìm được tài liệu phân nhóm ban đầu:** cần hỏi người phụ trách thử nghiệm, không suy từ số lượng nhãn hiện tại mà mặc định cơ chế gán đều.
- **Mất kết quả phụ thuộc nhóm:** không còn dữ liệu `Y` cố định cho mọi đơn vị theo cơ chế ban đầu; việc loại người sau khi gán có thể phá tính hợp lệ. Cần chính sách missingness và phương pháp suy luận phù hợp.
- **Có người đổi nhóm hoặc không tuân thủ:** randomization inference cho *intention-to-treat* dựa trên **nhóm được gán ban đầu** có thể vẫn thích hợp với định nghĩa outcome nhất quán; suy luận tác động nhận treatment thực tế cần thiết kế khác.
- **Nhiều đơn vị bị ảnh hưởng lẫn nhau:** giả định potential outcome đơn giản dưới sharp null có thể không đúng; cần mô hình interference hoặc thiết kế đo spillover.
- **Hoán vị bỏ qua điều kiện xác suất:** p-value không còn đại diện cho quy trình thử nghiệm thật; phải dựng lại cơ chế và chạy lại, không chỉ thêm số lần mô phỏng.

## 14. Mẫu báo cáo gửi nhóm sản phẩm

> “Trong bộ dữ liệu giả định 8 người, quá trình phân nhóm được thực hiện **riêng trong hai thị trường**, mỗi thị trường gán đúng **2/4 người vào treatment**. Chênh lệch điểm kết quả treatment trừ control có trọng số theo số người là **+4 điểm**. Dưới Fisher sharp null và cơ chế gán theo khối đã nêu, có **36** phân bổ hợp lệ đồng xác suất; **2/36** cho thống kê hai phía ít nhất cực đoan như quan sát, nên **p-value chính xác ≈0,0556**. Ở ngưỡng 5% đã xác định trước, phép kiểm định **chưa bác bỏ sharp null**. Kết quả không có nghĩa treatment vô hiệu; số cách gán ít làm giới hạn độ phân giải. Cần xem quy mô hiệu ứng, độ đầy đủ dữ liệu, guardrail và thiết kế với nhiều đơn vị độc lập hơn trước khi quyết định triển khai.”

Đối với thử nghiệm thật, hãy ghi thêm mục tiêu kinh doanh, định nghĩa KPI, quần thể, cơ chế randomization, thời điểm chốt, phiên bản mã phân tích, mức ý nghĩa, số phương án hoán vị và những sai lệch so với kế hoạch đã được phê duyệt.

## 15. Bài tập tự kiểm tra

Các bài dưới đây là tình huống học tập **độc lập**, không cộng số người, số cặp hoặc số cụm giữa các bài. Hãy giải trước rồi đối chiếu đáp án.

**Bài 1 — Hoán vị theo khối.** Có hai thị trường A/B, mỗi thị trường bốn người và gán cố định hai treatment. Có bao nhiêu cách gán hợp lệ? Tại sao `\binom84` không phải đáp án cho thiết kế này?

**Bài 2 — Liệt kê trong một khối.** Với điểm cố định `[1,3,5,7]` và đúng hai người treatment, hãy liệt kê sáu chênh lệch trung bình treatment trừ control.

**Bài 3 — Exact p-value.** Trong hai khối ở mục 4, thống kê quan sát `T=+4`; chỉ một phương án cho +4 và một phương án cho −4. P hai phía là bao nhiêu? Kết luận ở `\alpha=0,05`?

**Bài 4 — Phía kiểm định.** Nếu từ trước đã xác định kiểm định **một phía hướng tăng**, p-value của ví dụ +4 là bao nhiêu? Nếu ban đầu định hai phía, có được đổi sau khi xem số không?

**Bài 5 — Khối khác cụm thế nào?** Thử nghiệm 10 thành phố, mỗi thành phố ngẫu nhiên hóa người dùng độc lập vào hai giao diện, khác gì thử nghiệm chọn **5 thành phố treatment và 5 thành phố control** về đơn vị hoán vị?

**Bài 6 — Theo cặp.** Có bốn cặp, mỗi cặp đúng một treatment, với hiệu số quan sát `[-2,-2,-1,-1]`. Có bao nhiêu cách đổi nhãn hợp lệ? P hai phía dựa trên trị tuyệt đối trung bình hiệu là bao nhiêu?

**Bài 7 — Cluster test.** Sáu chủ nhà, ba nhận treatment và ba control; mỗi chủ nhà có 50 đơn. Có bao nhiêu cách gán hợp lệ nếu chọn đều ba chủ nhà? Vì sao không được hoán vị nhãn 300 đơn?

**Bài 8 — Monte Carlo.** Chạy `B=999` lần gán hợp lệ, có `b=54` thống kê ít nhất cực đoan. Tính `(b+1)/(B+1)`. Có nên nói “p-value thật chính xác bằng kết quả mô phỏng” không?

**Bài 9 — Null thích hợp.** Phân biệt Fisher sharp null “không tác động đến **từng người**” với weak null “**tác động trung bình** bằng 0”. Hoán vị kết quả cố định dưới sharp null có phải tự động chính xác với weak null không?

**Bài 10 — Xác suất gán không đều.** Nếu một nhóm người có xác suất treatment 0,2 và nhóm khác 0,5, vì sao lấy mọi hoán vị đều nhau có thể sai? Phải lấy mẫu các phép gán từ đâu?

**Bài 11 — Giá trị thiếu.** Một số người treatment không có outcome vì giao diện bị lỗi logging. Nếu xóa tất cả người không có outcome rồi hoán vị các nhãn còn lại, nguy cơ là gì?

**Bài 12 — Thiết kế thử nghiệm.** Viết checklist ngắn trước phân tích: đơn vị gán, block/cụm/cặp, quota, null, thống kê, một/hai phía, số phép gán, độ đầy đủ, cách báo hiệu ứng và điều kiện ra quyết định.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** `\binom42\binom42=6\times6=36`. `\binom84=70` gồm nhiều phân bổ sai quota 2/2 trong từng thị trường.
- **Bài 2:** `-4,-2,0,0,+2,+4` theo các cặp vị trí (1,2), (1,3), (1,4), (2,3), (2,4), (3,4).
- **Bài 3:** `p=2/36\approx0,05556`; với `\alpha=0,05` **không bác bỏ** Fisher sharp null.
- **Bài 4:** Nếu hướng tăng đã định trước, `p=1/36\approx0,02778`. Không đổi từ hai phía sang một phía dựa trên dấu quan sát.
- **Bài 5:** Ngẫu nhiên hóa người dùng **trong thành phố** → hoán vị nhãn người dùng **trong từng khối thành phố** theo thiết kế; ngẫu nhiên hóa **thành phố** → hoán vị **cả thành phố**, giữ nguyên nhãn của mọi người trong một thành phố.
- **Bài 6:** Có `2^4=16` cấu hình lật dấu trong cặp. Hai cấu hình cực trị ±1,5 ⇒ p hai phía `2/16=0,125`.
- **Bài 7:** `\binom63=20` phương án theo **chủ nhà**. Có 300 đơn nhưng chỉ 6 đơn vị được gán; hoán vị đơn phá cơ chế gán và tính phụ thuộc nội cụm.
- **Bài 8:** `(54+1)/(999+1)=55/1000=0,055`; đây là **ước lượng Monte Carlo** có sai số mô phỏng, không phải p exact.
- **Bài 9:** Sharp null là `Y_i(1)=Y_i(0)` cho mọi người; weak null là trung bình `Y_i(1)-Y_i(0)` bằng 0. Không tự động có suy luận exact cho weak null khi hiệu ứng dị biệt.
- **Bài 10:** Các phân bổ có xác suất **khác nhau** theo thiết kế; cần mô phỏng từ **cơ chế gán xác suất thật** hoặc tính trọng số phù hợp.
- **Bài 11:** Thiếu outcome phụ thuộc treatment có thể gây **thiên lệch chọn mẫu** và làm phân phối gán có điều kiện trên tập còn lại không đúng; cần phân tích missingness/measurement trước.
- **Bài 12:** Phải khóa rõ đơn vị gán, ràng buộc khối/cụm/cặp, cơ chế xác suất, giả thuyết, thống kê/chiều kiểm định, cách lấy mẫu exact/MC, kiểm tra dữ liệu, hiệu ứng/CI, guardrail và ngưỡng kinh tế trước khi chốt.

</details>

## Ghi nhớ

- **Một phép hoán vị hợp lệ phải tái tạo cơ chế gán ban đầu**, bao gồm **đơn vị, khối/cặp/cụm, quota và xác suất phân bổ**.
- **Randomization test với kết quả cố định** là phép suy luận theo cơ chế gán dưới **Fisher sharp null**; không mặc định exact cho weak null về hiệu ứng trung bình.
- Trong ví dụ **hai khối × bốn người, mỗi khối gán 2/2**, có **36** phương án hợp lệ, không phải 70; kiểm định hai phía cho `p=2/36≈0,0556`.
- Với **cặp** chỉ đổi nhãn trong cặp; với **cụm** đổi nhãn cả cụm. **Số dòng dữ liệu không phải số đơn vị ngẫu nhiên hóa**.
- Liệt kê hết khi có thể; với Monte Carlo, lấy mẫu từ **đúng cơ chế gán**, công bố `B`, seed và quy tắc p. Không báo p bằng 0 chỉ vì mô phỏng chưa gặp cực trị.
- Quyết định kinh doanh phải đi cùng **ước lượng hiệu ứng, độ bất định, chất lượng dữ liệu, guardrail và giới hạn suy luận**, không chỉ nhãn “có/không có ý nghĩa thống kê”.

