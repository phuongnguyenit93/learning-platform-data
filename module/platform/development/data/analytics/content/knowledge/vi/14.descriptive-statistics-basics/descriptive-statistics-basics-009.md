# Hiệu ứng cơ cấu khi chỉ số tổng thay đổi

Trong **Data Analytics**, một chỉ số tổng có thể tăng hoặc giảm **không chỉ vì hiệu suất của từng nhóm thay đổi**, mà còn vì **tỷ trọng các nhóm trong tập quan sát thay đổi**. Hiện tượng này gọi là **hiệu ứng cơ cấu** (*composition effect* hoặc *mix effect*). Nếu không nhận diện nó, nhà phân tích có thể kết luận sai rằng tỷ lệ chuyển đổi giảm vì mỗi kênh hoạt động kém hơn, trong khi thực tế từng kênh đều cải thiện và tập khách hàng đã chuyển mạnh sang nhóm vốn có tỷ lệ thấp.

Chẳng hạn, tỷ lệ chuyển đổi chung giảm từ **28% xuống 14%**, dù tỷ lệ của **khách mới tăng từ 10% lên 12%** và tỷ lệ của **khách quay lại tăng từ 30% lên 32%**. Đây không phải lỗi số học: tỷ trọng phiên của khách mới đã tăng từ 10% lên 90%. Việc nhìn vào **trung bình có trọng số** giải thích được tình huống tưởng như mâu thuẫn này.

Bài thuộc chương **Thống kê mô tả cơ bản** này hướng dẫn đọc và phân rã biến động chỉ số tổng, chuẩn hóa cơ cấu bằng trọng số cố định, kiểm tra dữ liệu với pandas và biến phát hiện thành giả thuyết kinh doanh có thể kiểm chứng. Đây là bước nền cho phân tích phân khúc, kiểm định giả thuyết, phân tích thử nghiệm và dự báo; **thống kê mô tả không tự chứng minh nguyên nhân**.

> **Dữ liệu giả định để học tập:** Hai kỳ *trước* và *sau* có mỗi kỳ 1.000 phiên đủ điều kiện. Các phiên được phân loại vào đúng một trong hai nhóm **khách mới** hoặc **khách quay lại**. Trong ví dụ, một phiên có tối đa một chuyển đổi được ghi nhận, nên số phiên chuyển đổi là tử số phù hợp. Các số liệu này không phải kết quả đo thực tế của doanh nghiệp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **thay đổi chỉ số trong nhóm** với **thay đổi tỷ trọng nhóm**.
2. Giải thích vì sao **tỷ lệ tổng = trung bình tỷ lệ nhóm có trọng số theo mẫu số**, không phải trung bình đơn giản.
3. Nhận diện **nghịch lý Simpson**: xu hướng tổng có thể ngược chiều với xu hướng của mọi nhóm.
4. Tính chỉ số **chuẩn hóa theo cơ cấu cố định** và phân rã chênh lệch thành **hiệu ứng trong nhóm** cùng **hiệu ứng cơ cấu**.
5. Kiểm tra mẫu số, nhóm loại trừ nhau, nhóm bị thiếu, thay đổi quy tắc phân nhóm và bất định của ước lượng.
6. Trình bày kết luận mô tả, giới hạn và hành động tiếp theo mà không nhầm **đóng góp số học** với **tác động nhân quả**.

## 2. Vì sao chỉ số tổng không nhất thiết đi cùng chỉ số từng nhóm?

Với một tỷ lệ có tử số \(C\) và mẫu số \(N>0\), chẳng hạn số phiên chuyển đổi trên tổng phiên đủ điều kiện:

\[
R=\frac{C}{N}.
\]

Nếu chia toàn bộ tập thành \(G\) nhóm **không chồng lấn và bao phủ đầy đủ**, với nhóm \(g\) có tử số \(C_g\), mẫu số \(N_g>0\), ta có:

\[
C=\sum_{g=1}^{G}C_g,\qquad N=\sum_{g=1}^{G}N_g.
\]

Đặt:

\[
r_g=\frac{C_g}{N_g},
\qquad
w_g=\frac{N_g}{\sum_h N_h}.
\]

Khi đó:

\[
\boxed{R=\sum_{g=1}^{G}w_g r_g},
\qquad
\sum_g w_g=1.
\]

Đây là **trung bình có trọng số theo mẫu số**. Trọng số \(w_g\) phản ánh mỗi nhóm đóng góp bao nhiêu **phiên đủ điều kiện** vào tập chung, không phải tỷ trọng số nhóm hay tỷ trọng chuyển đổi thành công.

Ví dụ, nếu một nhóm có tỷ lệ 10% trên 100 phiên và nhóm khác có tỷ lệ 30% trên 900 phiên, tỷ lệ gộp là:

\[
\frac{10+270}{100+900}=28\%,
\]

**không phải** \((10\%+30\%)/2=20\%\). Trung bình không trọng số chỉ có nghĩa khi câu hỏi thực sự coi **mỗi nhóm là một đơn vị có trọng lượng bằng nhau**.

### 2.1. Hai con đường khiến \(R\) thay đổi

Giữa kỳ trước (ký hiệu 0) và kỳ sau (ký hiệu 1), chỉ số gộp có thể thay đổi vì:

- **Hiệu ứng trong nhóm:** \(r_{g,1}\) khác \(r_{g,0}\), tức tỷ lệ quan sát được của từng nhóm thay đổi.
- **Hiệu ứng cơ cấu:** \(w_{g,1}\) khác \(w_{g,0}\), tức tập quan sát có tỷ trọng các nhóm khác trước.
- **Cả hai xảy ra đồng thời.**

Đây là một **phân rã số học** dựa trên công thức chỉ số; nó không nói hiệu ứng nào do một chiến dịch, thay đổi sản phẩm hay hành vi thật gây ra. Để tìm nguyên nhân phải bổ sung bằng chứng ngoài bảng mô tả.

## 3. Bộ dữ liệu xuyên suốt: cả hai nhóm cải thiện nhưng tổng giảm

Giả sử sản phẩm theo dõi tỷ lệ chuyển đổi của **hai nhóm phiên** trong hai kỳ đã chốt. Mỗi nhóm có một định nghĩa ổn định qua các kỳ.

| Kỳ | Nhóm phiên | Phiên đủ điều kiện | Phiên chuyển đổi | Tỷ lệ chuyển đổi |
| --- | --- | ---: | ---: | ---: |
| Trước | Khách mới | 100 | 10 | **10%** |
| Trước | Khách quay lại | 900 | 270 | **30%** |
| **Tổng trước** | **Hai nhóm** | **1.000** | **280** | **28%** |
| Sau | Khách mới | 900 | 108 | **12%** |
| Sau | Khách quay lại | 100 | 32 | **32%** |
| **Tổng sau** | **Hai nhóm** | **1.000** | **140** | **14%** |

Các kiểm tra có thể tính tay:

- Khách mới **tăng 2 điểm phần trăm**: \(12\%-10\%=+2\) điểm phần trăm.
- Khách quay lại **tăng 2 điểm phần trăm**: \(32\%-30\%=+2\) điểm phần trăm.
- Tỷ lệ tổng **giảm 14 điểm phần trăm**: \(14\%-28\%=-14\) điểm phần trăm.
- Phiên đủ điều kiện của cả hệ thống **giữ nguyên 1.000/kỳ**; số phiên chuyển đổi gộp giảm **280 → 140**, tức **giảm 140 phiên chuyển đổi**.

**Điều gì đã thay đổi?** Cơ cấu phiên đảo mạnh từ **10% mới / 90% quay lại** sang **90% mới / 10% quay lại**:

| Nhóm phiên | Trọng số trước \(w_0\) | Trọng số sau \(w_1\) | Chênh lệch tỷ trọng |
| --- | ---: | ---: | ---: |
| Khách mới | 10% | 90% | **+80 điểm phần trăm** |
| Khách quay lại | 90% | 10% | **−80 điểm phần trăm** |
| **Tổng** | **100%** | **100%** | **0** |

Vì **khách quay lại vốn có tỷ lệ cao hơn khách mới** ở cả hai kỳ, chuyển phần lớn phiên từ nhóm quay lại sang nhóm mới kéo tỷ lệ tổng xuống, dù hai nhóm đều có tỷ lệ quan sát cao hơn trước.

### 3.1. Tính tỷ lệ tổng theo đúng trọng số

**Kỳ trước:**

\[
R_0=0{,}10\times0{,}10+0{,}90\times0{,}30
=0{,}01+0{,}27=\boxed{28\%}.
\]

**Kỳ sau:**

\[
R_1=0{,}90\times0{,}12+0{,}10\times0{,}32
=0{,}108+0{,}032=\boxed{14\%}.
\]

Đây là một trường hợp minh họa cho **nghịch lý Simpson**: xu hướng ở dữ liệu tổng **ngược chiều** xu hướng trong **mọi nhóm đã phân chia**. Cách giải không phải “chọn tỷ lệ có lợi hơn” mà là giải thích **tử số, mẫu số và cơ cấu đã thay đổi ra sao**.

### 3.2. Cẩn trọng với cách diễn đạt phần trăm

Giảm từ 28% xuống 14% là:

- **−14 điểm phần trăm** (*percentage points*), do lấy \(14\%-28\%\).
- **−50% tương đối** so với mức trước, do \((14\%-28\%)/28\%=-50\%\).

Hai cách đo không thay thế nhau. Báo cáo phải ghi rõ “giảm 14 điểm phần trăm” hay “giảm 50% tương đối”, không viết mơ hồ “giảm 14%”.

## 4. Chuẩn hóa cơ cấu: giữ trọng số cố định để so sánh công bằng hơn

Muốn biết **tỷ lệ kỳ sau sẽ trông như thế nào nếu dùng cùng tỷ trọng nhóm với kỳ trước**, ta có thể tính một **chỉ số chuẩn hóa theo trọng số kỳ trước**:

\[
R_{1\mid w_0}=\sum_g w_{g,0}r_{g,1}.
\]

Trong ví dụ:

\[
R_{1\mid w_0}
=0{,}10\times12\%+0{,}90\times32\%
=1{,}2\%+28{,}8\%
=\boxed{30\%}.
\]

So sánh trên **cùng cơ cấu trước**:

| Chỉ số | Giá trị | Cơ cấu sử dụng |
| --- | ---: | --- |
| Kỳ trước thực tế | **28%** | 10% khách mới, 90% quay lại |
| Kỳ sau thực tế | **14%** | 90% khách mới, 10% quay lại |
| Kỳ sau **chuẩn hóa về cơ cấu trước** | **30%** | 10% khách mới, 90% quay lại |

Khi cố định cơ cấu tại kỳ trước, thay đổi của tỷ lệ trong nhóm tạo **mức tăng 2 điểm phần trăm** (28% → 30%). Sự khác biệt giữa **kỳ sau thực tế 14%** và **kỳ sau chuẩn hóa 30%** là **−16 điểm phần trăm**, phản ánh phần dịch chuyển cơ cấu theo thứ tự phân rã này.

### 4.1. Cũng có thể chuẩn hóa về cơ cấu kỳ sau

Nếu giữ **trọng số của kỳ sau** cho cả hai kỳ:

\[
R_{0\mid w_1}
=0{,}90\times10\%+0{,}10\times30\%
=\boxed{12\%}.
\]

So ở cùng cơ cấu kỳ sau: tỷ lệ tăng từ **12%** (kỳ trước chuẩn hóa) lên **14%** (kỳ sau thực tế), cũng **+2 điểm phần trăm**.

Hai cách chuẩn hóa cho cùng chênh lệch trong nhóm trong **bộ dữ liệu đặc biệt này**, vì cả hai nhóm đều cải thiện đúng **2 điểm phần trăm**. **Trong dữ liệu tổng quát, khi mức cải thiện của các nhóm khác nhau, kết quả có thể phụ thuộc bộ trọng số chuẩn**. Người phân tích phải công bố **chọn cơ cấu kỳ nào và vì sao**.

### 4.2. “Chuẩn hóa” không phải một thực tại đã xảy ra

Giá trị 30% là **chỉ số mô tả tính toán theo cơ cấu cố định**, không phải tỷ lệ chuyển đổi thực sự đo được sau kỳ. Không thể kết luận “nếu ép cơ cấu quay lại mức cũ thì chắc chắn sẽ có 30% chuyển đổi”, vì thay đổi cơ cấu có thể đồng thời thay đổi môi trường, hành vi, chất lượng lưu lượng hoặc tương tác giữa các nhóm.

Đây là phép **so sánh chuẩn hóa**, hữu ích để tách hai thành phần số học, không phải một **ước lượng nhân quả về can thiệp thay đổi thành phần khách hàng**.

## 5. Phân rã chính xác: phần trong nhóm và phần do cơ cấu

Với các nhóm tồn tại trong cả hai kỳ, ta có:

\[
\Delta R=R_1-R_0
=\sum_g w_{g,1}r_{g,1}-\sum_g w_{g,0}r_{g,0}.
\]

Thêm và bớt \(\sum_g w_{g,0}r_{g,1}\) để được đẳng thức **chính xác**:

\[
\boxed{
\Delta R=
\underbrace{\sum_g w_{g,0}(r_{g,1}-r_{g,0})}_{\text{hiệu ứng trong nhóm, tại cơ cấu trước}}
+
\underbrace{\sum_g (w_{g,1}-w_{g,0})r_{g,1}}_{\text{hiệu ứng cơ cấu, tại tỷ lệ sau}}
}.
\]

Đây là một **quy ước thứ tự phân rã**: thay các tỷ lệ nhóm trước khi đổi cơ cấu. Có thể chọn thứ tự ngược lại; hai phần đóng góp riêng có thể khác, nhưng **tổng luôn bằng chênh lệch quan sát** nếu định nghĩa và dữ liệu nhất quán.

### 5.1. Tính phần thay đổi trong nhóm

| Nhóm | \(w_0\) | \(r_1-r_0\) | Đóng góp \(w_0(r_1-r_0)\) |
| --- | ---: | ---: | ---: |
| Khách mới | 0,10 | +0,02 | **+0,2 điểm phần trăm** |
| Khách quay lại | 0,90 | +0,02 | **+1,8 điểm phần trăm** |
| **Tổng** | | | **+2,0 điểm phần trăm** |

Nếu giữ tỷ trọng nhóm như kỳ trước, những thay đổi trong tỷ lệ từng nhóm sẽ làm chỉ số chung **tăng 2 điểm phần trăm**.

### 5.2. Tính phần thay đổi cơ cấu

| Nhóm | \(w_1-w_0\) | \(r_1\) | Đóng góp \((w_1-w_0)r_1\) |
| --- | ---: | ---: | ---: |
| Khách mới | +0,80 | 0,12 | **+9,6 điểm phần trăm** |
| Khách quay lại | −0,80 | 0,32 | **−25,6 điểm phần trăm** |
| **Tổng** | | | **−16,0 điểm phần trăm** |

Gộp lại:

\[
\boxed{
\Delta R=(+2)-16=-14\text{ điểm phần trăm}
}.
\]

Phân rã này **khép kín**: +2 và −16 khớp chính xác mức giảm **28% → 14%**. Không nên chỉ báo “hiệu ứng cơ cấu chiếm 114% mức giảm” mà bỏ dấu và ngữ cảnh: một phần tăng trong nhóm đang **bù lại** một phần giảm do cơ cấu, nên tỷ trọng có dấu có thể âm hoặc lớn hơn 100%.

### 5.3. Phân rã đối xứng để giảm phụ thuộc thứ tự

Nếu hai kỳ có tỷ lệ thay đổi khác nhau theo nhóm, một lựa chọn là phân rã đối xứng (*midpoint / Kitagawa-style decomposition*):

\[
\boxed{
\Delta R=
\sum_g\frac{w_{g,0}+w_{g,1}}{2}(r_{g,1}-r_{g,0})
+
\sum_g\frac{r_{g,0}+r_{g,1}}{2}(w_{g,1}-w_{g,0})
}.
\]

Với ví dụ, cả hai trọng số bình quân theo thời gian đều bằng **0,50**. Các đóng góp:

| Nhóm | Phần trong nhóm (điểm %) | Phần cơ cấu (điểm %) | Tổng đóng góp |
| --- | ---: | ---: | ---: |
| Khách mới | **+1,0** | **+8,8** | **+9,8** |
| Khách quay lại | **+1,0** | **−24,8** | **−23,8** |
| **Tổng** | **+2,0** | **−16,0** | **−14,0** |

Ví dụ số học cho khách mới:

\[
\text{trong nhóm}
=\frac{0{,}10+0{,}90}{2}(0{,}12-0{,}10)
=0{,}01=+1{,}0\text{ điểm phần trăm},
\]

\[
\text{cơ cấu}
=\frac{0{,}10+0{,}12}{2}(0{,}90-0{,}10)
=0{,}088=+8{,}8\text{ điểm phần trăm}.
\]

Phép phân rã đối xứng chia phần tương tác giữa thay đổi trọng số và thay đổi tỷ lệ cho hai thành phần theo một quy ước minh bạch. **Không có duy nhất một cách phân rã được tất cả mục tiêu chấp nhận**; phải nêu rõ công thức trong báo cáo để người khác tái lập.

## 6. Đừng nhầm đóng góp theo số lượng với đóng góp vào tỷ lệ

Trong ví dụ, tổng phiên bằng nhau ở hai kỳ (1.000), nên có thể phân rã số phiên chuyển đổi:

| Nhóm | Phiên chuyển đổi trước | Phiên chuyển đổi sau | Chênh lệch số phiên |
| --- | ---: | ---: | ---: |
| Khách mới | 10 | 108 | **+98** |
| Khách quay lại | 270 | 32 | **−238** |
| **Tổng** | **280** | **140** | **−140** |

Đây là **phân rã chênh lệch số lượng**. Vì tổng mẫu số mỗi kỳ đều 1.000, chia các số chênh này cho 1.000 cho đóng góp vào chênh lệch tỷ lệ tổng **+9,8 và −23,8 điểm phần trăm**, khớp cột tổng của phép phân rã đối xứng trong dữ liệu này.

**Đừng đồng nhất điều đó với hiệu ứng trong nhóm.** Khách mới có thêm 98 phiên chuyển đổi chủ yếu vì **số phiên khách mới tăng từ 100 lên 900**, không phải chỉ vì tỷ lệ chuyển đổi tăng 2 điểm phần trăm. Nếu ngân sách marketing thay đổi mạnh, việc nhìn vào tăng số chuyển đổi không đủ để đánh giá hiệu suất.

Với một tập thực tế có **tổng mẫu số khác giữa hai kỳ**, chênh lệch số lượng không thể chuyển trực tiếp thành chênh lệch tỷ lệ bằng cách chia cho một mẫu số chung tùy ý. Khi đó nên dùng **phân rã theo công thức phù hợp với đại lượng cần trả lời** và tách riêng hiệu ứng quy mô tổng, cơ cấu và tỷ lệ nếu mục tiêu là giải thích số lượng chuyển đổi.

## 7. Thực hành Python/pandas: tái lập đầy đủ phép tính

Đoạn mã dưới đây dùng bảng dữ liệu giả định ở mục 3, không cần truy cập hệ thống bên ngoài. Nó kiểm tra **khóa, mẫu số, tổng số và tính khép kín của phân rã**.

### 7.1. Tạo bảng và bảo vệ hợp đồng dữ liệu

~~~python
import numpy as np
import pandas as pd

data = pd.DataFrame(
    [
        ("before", "new",       100,  10),
        ("before", "returning", 900, 270),
        ("after",  "new",       900, 108),
        ("after",  "returning", 100,  32),
    ],
    columns=[
        "period", "segment",
        "eligible_sessions", "converted_sessions",
    ],
)

# Hạt dữ liệu: đúng một dòng / kỳ / nhóm.
assert not data.duplicated(["period", "segment"]).any()
assert data[[
    "eligible_sessions", "converted_sessions"
]].notna().all().all()
assert (data["eligible_sessions"] > 0).all()
assert (data["converted_sessions"] >= 0).all()
assert (
    data["converted_sessions"] <= data["eligible_sessions"]
).all()  # Đúng với hợp đồng một chuyển đổi/phiên của ví dụ.

expected_segments = {"new", "returning"}
for period in ("before", "after"):
    observed = set(
        data.loc[data["period"] == period, "segment"]
    )
    assert observed == expected_segments
~~~

Điều kiện khóa duy nhất chưa chứng minh các phiên được **phân nhóm không chồng lấn**. Trong hệ thống thực tế phải kiểm tra quy tắc gán nhóm tại mức **session_id**, đối soát với tổng nguồn và xác minh có nhóm `unknown` hoặc nhóm mới bị bỏ sót hay không.

### 7.2. Tính tỷ lệ nhóm, trọng số và tỷ lệ gộp

~~~python
data["rate"] = (
    data["converted_sessions"] / data["eligible_sessions"]
)

period_totals = (
    data.groupby("period")[
        ["eligible_sessions", "converted_sessions"]
    ]
    .sum()
)
period_totals["pooled_rate"] = (
    period_totals["converted_sessions"]
    / period_totals["eligible_sessions"]
)

data["weight"] = (
    data["eligible_sessions"]
    / data.groupby("period")["eligible_sessions"]
          .transform("sum")
)

assert period_totals.loc["before", "eligible_sessions"] == 1000
assert period_totals.loc["after", "eligible_sessions"] == 1000
assert period_totals.loc["before", "converted_sessions"] == 280
assert period_totals.loc["after", "converted_sessions"] == 140
assert np.isclose(
    period_totals.loc["before", "pooled_rate"], 0.28
)
assert np.isclose(
    period_totals.loc["after", "pooled_rate"], 0.14
)

# Tổng có trọng số theo nhóm phải khớp tỷ lệ trực tiếp từ tử/mẫu.
reconstructed = (
    data.assign(weighted_rate=data["weight"] * data["rate"])
        .groupby("period")["weighted_rate"]
        .sum()
)
np.testing.assert_allclose(
    reconstructed.loc[["before", "after"]],
    period_totals.loc[["before", "after"], "pooled_rate"],
)
~~~

### 7.3. Chuẩn hóa về cơ cấu cố định và phân rã

~~~python
wide = data.pivot(
    index="segment",
    columns="period",
    values=["rate", "weight"],
)

r0, r1 = wide["rate"]["before"], wide["rate"]["after"]
w0, w1 = wide["weight"]["before"], wide["weight"]["after"]

R0 = float((w0 * r0).sum())
R1 = float((w1 * r1).sum())
R1_at_w0 = float((w0 * r1).sum())
R0_at_w1 = float((w1 * r0).sum())

assert np.isclose(R0, 0.28)
assert np.isclose(R1, 0.14)
assert np.isclose(R1_at_w0, 0.30)
assert np.isclose(R0_at_w1, 0.12)

# Phân rã đúng: thay tỷ lệ trước, rồi thay cơ cấu.
within_effect = float((w0 * (r1 - r0)).sum())
mix_effect = float(((w1 - w0) * r1).sum())
assert np.isclose(within_effect, 0.02)   # +2 điểm %
assert np.isclose(mix_effect, -0.16)     # -16 điểm %
assert np.isclose(within_effect + mix_effect, R1 - R0)

# Phân rã đối xứng: dùng trọng số và tỷ lệ trung bình hai kỳ.
within_mid = (0.5 * (w0 + w1) * (r1 - r0))
mix_mid = (0.5 * (r0 + r1) * (w1 - w0))
contributions = pd.DataFrame({
    "within_pp": 100 * within_mid,
    "mix_pp": 100 * mix_mid,
})
contributions["total_pp"] = contributions.sum(axis=1)

np.testing.assert_allclose(
    contributions.loc["new", ["within_pp", "mix_pp", "total_pp"]],
    [1.0, 8.8, 9.8],
)
np.testing.assert_allclose(
    contributions.loc[
        "returning", ["within_pp", "mix_pp", "total_pp"]
    ],
    [1.0, -24.8, -23.8],
)
np.testing.assert_allclose(
    contributions.sum().to_numpy(),
    [2.0, -16.0, -14.0],
)

print(period_totals)
print(contributions.round(2))
~~~

**Kết quả quan trọng:** mọi chênh lệch ở bảng `contributions` có đơn vị **điểm phần trăm**, không phải phần trăm tương đối. Hai thành phần cộng lại bằng **−14 điểm phần trăm**. Nếu một dòng của nhóm bị trùng hoặc thiếu, kiểm tra tổng và trọng số có thể không khớp; cần xử lý nguồn trước khi tin phép phân rã.

### 7.4. So sánh với trung bình tỷ lệ không trọng số

~~~python
unweighted = data.groupby("period")["rate"].mean()
assert np.isclose(unweighted.loc["before"], 0.20)
assert np.isclose(unweighted.loc["after"], 0.22)

print(unweighted)
# before: 20%
# after:  22%
~~~

Con số **20% → 22%** mô tả **bình quân hai nhóm với trọng số bằng nhau**. Nó không phải tỷ lệ chuyển đổi của **1.000 phiên thực tế** mỗi kỳ. Nếu bảng điều hành cần tỷ lệ toàn bộ phiên, dùng **280/1.000 = 28%** và **140/1.000 = 14%**.

## 8. Khi nào phân rã có thể sai dù công thức đúng?

### 8.1. Nhóm không loại trừ nhau hoặc không bao phủ toàn bộ

Công thức \(R=\sum w_g r_g\) chỉ mô tả đúng tổng khi các nhóm chia **đủ và không chồng lấn** quần thể. Nếu cùng một phiên vừa thuộc `new` vừa thuộc `returning`, mẫu số nhóm sẽ bị đếm đôi. Nếu có nhóm `unknown` nhưng bị bỏ qua, tổng các trọng số không còn phản ánh toàn bộ phiên.

Kiểm tra nên bao gồm:

1. Mỗi **session_id** được gán một nhóm duy nhất trong kỳ.
2. Tổng mẫu số của các nhóm bằng **mẫu số toàn hệ thống** theo nguồn đối chứng.
3. Tổng tử số các nhóm bằng tử số toàn hệ thống, theo cùng cách khử trùng.
4. Những dòng **chưa phân loại** có thể được giữ ở nhóm `unknown` và báo tỷ lệ, thay vì tự xóa.

### 8.2. Cách định nghĩa nhóm thay đổi qua hai kỳ

Nếu kỳ trước gọi “khách mới” là người đăng ký trong 30 ngày, kỳ sau đổi thành 7 ngày, phần lớn thay đổi mix có thể đến từ **đổi quy tắc phân loại**, không phải hành vi khách hàng. Với cohort hoặc trạng thái khách mới/quay lại, một người có thể **chuyển nhóm theo thời gian một cách hợp lệ**. Khi đó phải ghi rõ cách gán theo thời điểm và chỉ diễn giải thay đổi **cơ cấu phiên của kỳ**, không khẳng định một tập khách bất biến đã đổi tính chất.

Ngoài ra, một chiến dịch thu hút khách mới có thể đồng thời thay đổi **thành phần bên trong nhóm khách mới**. Tỷ lệ tăng trong nhóm được quan sát cũng có thể chịu **hiệu ứng cơ cấu ở cấp sâu hơn** (kênh, thiết bị, quốc gia), chứ không tự là cải thiện nhân quả cho từng người.

### 8.3. Nhóm mới xuất hiện hoặc mẫu số bằng 0

Để tính \(r_{g,0}\) và \(r_{g,1}\), mỗi nhóm cần có **mẫu số phù hợp ở cả hai kỳ**. Nếu một nhóm xuất hiện lần đầu trong kỳ sau, tỷ lệ kỳ trước **không xác định**, nên công thức phân rã dùng chênh tỷ lệ theo nhóm không thể áp nguyên xi.

Cách xử lý có thể là:

- Đổi taxonomy thành các nhóm **ổn định qua kỳ** nếu hợp lệ về nghiệp vụ.
- Báo nhóm mới như một **thành phần riêng** và làm rõ phần không phân rã được.
- Dùng mô hình phân rã có **thành phần gia nhập/rút lui** được xác định trước, thay vì gán tỷ lệ 0 cho nhóm không tồn tại.

Không dùng `fillna(0)` cho tỷ lệ của một nhóm không có mẫu số như thể đã quan sát **0% chuyển đổi**.

### 8.4. Chất lượng dữ liệu và biên thời gian

Nếu số phiên kỳ sau thiếu vì API lỗi nhưng chuyển đổi đã nhận đủ, tỷ lệ có thể bị cao giả. Nếu sự kiện chuyển đổi đến trễ, tỷ lệ có thể thấp giả. Nếu hai kỳ khác độ dài, dùng số lượng thô để so sẽ sai. Cần thống nhất:

- **Múi giờ, độ dài kỳ, điều kiện hoàn tất và thời điểm chốt**.
- **Định nghĩa phiên đủ điều kiện và hành động chuyển đổi**.
- **Cửa sổ attribution** (một chuyển đổi được gắn cho phiên/kỳ nào).
- **Khử trùng phiên và sự kiện**; đối soát số tử/mẫu tại grain phù hợp.
- Các trường hợp **không có dữ liệu** khác với **số 0 được xác nhận**.

Phép phân rã sạch về đại số **không sửa được nguồn dữ liệu sai**.

## 9. Từ mô tả tới kiểm định: tránh diễn giải quá mức

Trong bộ dữ liệu giả định, mỗi nhóm tăng **2 điểm phần trăm**. Nhưng đó là **ước lượng điểm từ số phiên được quan sát**; liệu mức tăng phản ánh thay đổi ổn định của xác suất chuyển đổi hay do biến động mẫu vẫn là câu hỏi khác.

Đặc biệt, sau chuyển cơ cấu:

- Nhóm **khách mới trước** chỉ có **100 phiên**, ít hơn nhiều so với **900 phiên sau**.
- Nhóm **khách quay lại sau** chỉ có **100 phiên**, ít hơn nhiều so với **900 phiên trước**.

Cùng chênh lệch 2 điểm phần trăm có **độ bất định khác nhau** tùy cỡ mẫu và thiết kế quan sát. Việc mỗi nhóm có tỷ lệ điểm tăng **không tự chứng minh mức tăng có ý nghĩa thống kê**.

### 9.1. Cần biết đơn vị độc lập thực sự là gì

Nếu một người dùng có nhiều phiên, các phiên có thể **không độc lập**. Không nên tính khoảng tin cậy nhị thức như thể mọi phiên đều là một người dùng độc lập nếu hành vi lặp lại tạo tương quan. Nếu dữ liệu đến từ thử nghiệm ngẫu nhiên hóa theo người dùng, phải phân tích với đơn vị ngẫu nhiên hóa hoặc phương pháp xử lý tương quan phù hợp.

**Nghịch lý Simpson không phải bằng chứng tác động.** Phân nhóm có thể loại bỏ phần khác biệt do cơ cấu, nhưng cũng có thể mở ra sai lệch nếu biến phân nhóm bị ảnh hưởng bởi chính can thiệp hoặc việc chọn quan sát. Muốn đánh giá hiệu quả marketing/sản phẩm cần thiết kế so sánh và giả định nhân quả riêng.

### 9.2. Chỉ số chuẩn hóa có thể dùng để theo dõi, không thay chỉ số thực tế

Nếu dashboard quan tâm khả năng chuyển đổi trong từng nhóm **ở cùng một cơ cấu chuẩn**, có thể công bố thêm **fixed-mix conversion rate**. Tuy nhiên, tỷ lệ gộp thực tế vẫn có ý nghĩa kinh doanh vì nó gắn với **số chuyển đổi thực nhận**. Cách báo cáo là **đặt hai chỉ số cạnh nhau**, không thay thế một chỉ số bằng chỉ số còn lại mà không nói rõ.

## 10. Áp dụng rộng hơn: trung bình, giá trị đơn và tỷ lệ nhiều tầng

Hiệu ứng cơ cấu không chỉ xuất hiện ở conversion rate.

### 10.1. Giá trị đơn hàng trung bình (AOV)

Nếu tổng giá trị đơn của nhóm \(g\) là \(V_g\), số đơn là \(O_g>0\), thì:

\[
\mathrm{AOV}_{\mathrm{all}}
=\frac{\sum_g V_g}{\sum_g O_g}
=\sum_g
\underbrace{\frac{O_g}{\sum_h O_h}}_{\text{trọng số theo số đơn}}
\underbrace{\frac{V_g}{O_g}}_{\mathrm{AOV}_g}.
\]

Ở đây trọng số là **tỷ trọng đơn hàng**, **không phải tỷ trọng số khách hoặc phiên**. Nếu tỷ trọng các đơn thuộc phân khúc giá thấp tăng mạnh, AOV chung có thể giảm dù AOV của từng phân khúc đều tăng.

### 10.2. Tỷ lệ hủy, giữ chân, mức chi tiêu và điểm đánh giá

- **Tỷ lệ hủy:** trọng số theo **đơn đủ điều kiện bị hủy** của từng nhóm, không theo số kênh.
- **Tỷ lệ giữ chân:** cần cố định cohort, mốc thời gian và tập đủ điều kiện; cấu trúc cohort mới/cũ có thể làm tổng thay đổi.
- **Điểm đánh giá trung bình:** trọng số theo **số lượt đánh giá hợp lệ**; thay đổi nhóm người đánh giá có thể làm điểm chung đổi dù điểm trong nhóm ổn định.
- **Chi phí trung bình/khách:** trọng số theo **số khách đủ điều kiện**, không theo doanh thu.

Đối với **tổng số lượng** thuần túy, thường cần phân rã thành **thay đổi quy mô tập, thay đổi tỷ trọng nhóm và thay đổi suất/tỷ lệ trong nhóm**. Không dùng máy móc công thức trọng số của một tỷ lệ cho mọi KPI.

### 10.3. Cơ cấu có thể đổi vì kinh doanh hoặc vì dữ liệu

Một chiến dịch thu hút khách mới thật sự có thể làm trọng số khách mới tăng; đó là biến động kinh doanh quan trọng. Nhưng cùng tín hiệu cũng có thể đến từ **đổi phân loại**, **mất sự kiện khách quay lại**, **thay đổi consent/định danh** hoặc **bộ lọc báo cáo**. EDA phải phân biệt **thay đổi tập người tham gia thực tế** với **thay đổi cách ghi nhận** trước khi đề xuất ngân sách hay chính sách.

## 11. Quy trình phân tích khi KPI tổng đổi chiều so với từng nhóm

Một quy trình ngắn gọn nhưng đầy đủ:

1. **Xác nhận câu hỏi và KPI:** muốn biết tỷ lệ tổng của mọi phiên, trung bình tỷ lệ từng kênh hay hiệu suất ở một cơ cấu chuẩn?
2. **Ghi rõ grain và đơn vị:** mỗi dòng đại diện cho nhóm–kỳ, phiên, đơn hay người dùng? Tử số và mẫu số tương thích không?
3. **Kiểm tra độ bao phủ:** các nhóm loại trừ nhau, đầy đủ, taxonomy ổn định; không có nhóm ẩn hoặc kỳ chưa chốt.
4. **Tính tỷ lệ tổng từ tổng tử/mẫu:** không lấy trung bình đơn giản các tỷ lệ khi mẫu số khác nhau.
5. **Đặt bảng trước–sau theo nhóm:** hiển thị \(N_g\), \(C_g\), \(r_g\), \(w_g\) và chênh lệch có dấu.
6. **Chuẩn hóa theo một cơ cấu tham chiếu:** công bố đó là cơ cấu trước, sau hay cơ cấu mục tiêu.
7. **Phân rã chính xác chênh lệch:** chọn công thức một chiều hoặc đối xứng, kiểm tra tổng thành phần bằng chênh lệch gộp.
8. **Đánh giá độ bất định và sai lệch:** cỡ mẫu, người dùng lặp, thiếu dữ liệu, phân loại đổi và các nhóm sâu hơn.
9. **Trình bày hai tầng:** chỉ số thực tế phục vụ vận hành và chỉ số chuẩn hóa phục vụ giải thích; không ngầm thay một bằng một.
10. **Đề xuất kiểm chứng tiếp:** điều tra nguồn lưu lượng, chiến dịch, thay đổi định danh, phân khúc sâu hơn hoặc thiết kế thử nghiệm khi cần kết luận nguyên nhân.

### 11.1. Bảng kiểm trước khi trình bày

| Kiểm tra | Tiêu chí đạt trong ví dụ |
| --- | --- |
| Tổng mẫu số | Trước = 1.000, sau = 1.000 phiên. |
| Tổng tử số | Trước = 280, sau = 140 phiên chuyển đổi. |
| Tổng theo nhóm | Tổng tử/mẫu nhóm khớp tổng toàn kỳ. |
| Tỷ lệ từng nhóm | Mới 10% → 12%; quay lại 30% → 32%. |
| Trọng số nhóm | Trước 10%/90%; sau 90%/10%; mỗi kỳ cộng 100%. |
| Tỷ lệ gộp | 28% → 14% = −14 điểm phần trăm. |
| Chuẩn hóa về cơ cấu trước | Kỳ sau chuẩn hóa = 30%; chênh +2 điểm phần trăm. |
| Hiệu ứng phân rã | Trong nhóm +2, cơ cấu −16; tổng −14 điểm phần trăm. |
| Không có lỗi chia 0 | Mỗi nhóm trong cả hai kỳ đều có mẫu số dương. |
| Phạm vi kết luận | Mô tả số học, không khẳng định nguyên nhân. |

## 12. Mẫu báo cáo kết quả cho người ra quyết định

Một đoạn báo cáo có thể viết:

> Tỷ lệ chuyển đổi chung giảm từ **28% xuống 14% (−14 điểm phần trăm)** giữa hai kỳ, dù tỷ lệ ở **khách mới tăng từ 10% lên 12%** và **khách quay lại tăng từ 30% lên 32%**. Tỷ trọng phiên khách mới tăng mạnh **10% → 90%**, trong khi đây là nhóm có tỷ lệ chuyển đổi thấp hơn. Khi giữ cơ cấu của kỳ trước, tỷ lệ kỳ sau chuẩn hóa đạt **30%**, cao hơn kỳ trước **2 điểm phần trăm**. Phân rã mô tả cho thấy **hiệu ứng trong nhóm +2** và **hiệu ứng cơ cấu −16 điểm phần trăm**; cần xác minh nguồn thay đổi tỷ trọng, chất lượng phân loại và độ bất định trước khi quy nguyên nhân cho sản phẩm hoặc chiến dịch.

Nếu cần dashboard, có thể đặt **biểu đồ trọng số nhóm** cạnh **biểu đồ tỷ lệ từng nhóm** và **hai đường tỷ lệ tổng thực tế/chuẩn hóa**. Phải gắn nhãn rõ đâu là **tỷ lệ quan sát**, đâu là **tỷ lệ theo trọng số chuẩn**. Với nhiều nhóm, bảng phân rã có dấu sẽ giúp thấy nhóm nào tạo thay đổi cơ cấu lớn mà không nhầm đó là đóng góp nhân quả.

## 13. Các sai lầm thường gặp

1. **Lấy trung bình đơn giản tỷ lệ nhóm:** tính \((10\%+30\%)/2=20\%\) rồi gọi là tỷ lệ chung, trong khi đúng là 28% do 90% phiên thuộc nhóm 30%.
2. **Chỉ nhìn KPI tổng:** kết luận sản phẩm tệ đi vì tỷ lệ chung giảm, bỏ qua cả hai tỷ lệ nhóm đều tăng.
3. **Chỉ nhìn KPI từng nhóm:** kết luận kinh doanh chắc chắn tốt hơn mà không xem số chuyển đổi gộp đã giảm 140 trong ví dụ.
4. **Gọi −14 điểm phần trăm là −14%:** lẫn chênh lệch tuyệt đối của tỷ lệ với thay đổi tương đối.
5. **Coi chuẩn hóa là kết quả sẽ xảy ra nếu can thiệp:** giá trị 30% là phép so sánh mô tả, không phải một dự báo nhân quả có bảo đảm.
6. **Chia đóng góp nhóm cho chênh lệch ròng gần 0:** sinh tỷ trọng rất lớn hoặc không xác định; nên dùng số tuyệt đối và tách tăng/giảm.
7. **Đổi cách phân nhóm giữa hai kỳ:** hiệu ứng cơ cấu có thể phản ánh thay đổi taxonomy hoặc nguồn định danh chứ không phải thay đổi hành vi.
8. **Bỏ nhóm không phân loại:** thiếu mẫu số và khiến chỉ số tổng không khép kín.
9. **Điền 0 cho nhóm không có mẫu số:** tạo một tỷ lệ chưa được quan sát và phá công thức phân rã.
10. **Cho rằng nghịch lý Simpson chứng minh nguyên nhân:** cần thiết kế suy luận riêng, không lấy phân rã số học thay cho kiểm định.

## 14. Bài tập vận dụng

Sử dụng **đúng bốn dòng dữ liệu giả định ở mục 3**. Hãy tự giải trước khi xem phần tự đối chiếu.

1. Tính tỷ lệ chuyển đổi của khách mới và khách quay lại ở từng kỳ. Mỗi nhóm cải thiện bao nhiêu **điểm phần trăm**?
2. Tính tổng số phiên, tổng phiên chuyển đổi và tỷ lệ gộp của từng kỳ. Tỷ lệ chung thay đổi bao nhiêu điểm phần trăm và bao nhiêu phần trăm tương đối?
3. Tính trọng số phiên của hai nhóm ở cả hai kỳ. Vì sao thay đổi trọng số có thể làm tổng giảm dù cả hai tỷ lệ nhóm tăng?
4. Tính **trung bình không trọng số** của hai tỷ lệ nhóm ở từng kỳ. Tại sao đây không phải tỷ lệ chuyển đổi của tất cả phiên?
5. Chuẩn hóa tỷ lệ kỳ sau bằng **trọng số kỳ trước**. Kết quả là bao nhiêu? Nêu rõ nó có phải tỷ lệ thực tế đã đo không.
6. Chuẩn hóa tỷ lệ kỳ trước bằng **trọng số kỳ sau**. So sánh với tỷ lệ kỳ sau thực tế.
7. Phân rã \(\Delta R\) thành **hiệu ứng trong nhóm** tại trọng số trước và **hiệu ứng cơ cấu** tại tỷ lệ sau. Kiểm tra tổng hai thành phần.
8. Tính phân rã đối xứng cho từng nhóm và giải thích vì sao đóng góp của khách mới là **+9,8 điểm phần trăm**, dù tỷ lệ của khách mới chỉ tăng **2 điểm phần trăm**.
9. Phân rã số lượng phiên chuyển đổi **280 → 140** theo hai nhóm. Vì sao tăng số chuyển đổi ở khách mới không chứng minh tỷ lệ của nhóm này tăng nhờ một chiến dịch?
10. Nếu kỳ trước một nhóm có **0 phiên**, làm thế nào diễn giải tỷ lệ kỳ trước của nhóm và vì sao không nên điền 0% để chạy công thức phân rã như bình thường?
11. Hãy nêu tối thiểu bốn kiểm tra dữ liệu cần làm trước khi kết luận thay đổi cơ cấu là thay đổi thị trường thật.
12. Viết một nhận xét ngắn cho quản lý gồm **kết quả quan sát, hiệu ứng cơ cấu, giới hạn suy luận và việc cần điều tra**.

### Tự đối chiếu

1. **Mới:** 10/100 = 10%, 108/900 = 12% (**+2 điểm phần trăm**). **Quay lại:** 270/900 = 30%, 32/100 = 32% (**+2 điểm phần trăm**).
2. Trước **1.000 phiên, 280 chuyển đổi, 28%**; sau **1.000 phiên, 140 chuyển đổi, 14%**. Giảm **14 điểm phần trăm**, tức **−50% tương đối** so với 28%.
3. Trước **10% mới/90% quay lại**, sau **90% mới/10% quay lại**. Phần lớn phiên chuyển sang nhóm có tỷ lệ thấp hơn ở cả hai kỳ, kéo tỷ lệ gộp xuống.
4. Bình quân tỷ lệ nhóm trước **20%**, sau **22%**. Đây là mức bình quân **cho mỗi nhóm trọng số bằng nhau**, không phải tổng phiên được quan sát.
5. Sau chuẩn hóa về cơ cấu trước: \(0,1\times12\%+0,9\times32\%=\mathbf{30\%}\). Đây là **chỉ số so sánh giả định theo trọng số cố định**, không phải tỷ lệ quan sát 14%.
6. Trước chuẩn hóa về cơ cấu sau: \(0,9\times10\%+0,1\times30\%=\mathbf{12\%}\). So với kỳ sau thực tế **14%**, thay đổi **+2 điểm phần trăm** trong cùng cơ cấu sau.
7. Hiệu ứng trong nhóm **+2 điểm phần trăm**; cơ cấu **−16 điểm phần trăm**; tổng đúng **−14 điểm phần trăm**.
8. Đối xứng: **khách mới** trong nhóm **+1**, cơ cấu **+8,8**, tổng **+9,8** điểm phần trăm; **quay lại** trong nhóm **+1**, cơ cấu **−24,8**, tổng **−23,8**. Khách mới tăng đóng góp tổng phần lớn do **tỷ trọng phiên tăng 80 điểm phần trăm**.
9. Khách mới **10 → 108: +98**; khách quay lại **270 → 32: −238**; tổng **−140** phiên chuyển đổi. Số chuyển đổi chịu cả **quy mô nhóm** và **tỷ lệ nhóm**; quan hệ nhân quả đòi hỏi bằng chứng khác.
10. Khi mẫu số bằng 0, tỷ lệ **không xác định**, không phải 0%. Cần xác định quy tắc xử lý nhóm mới hoặc dùng phương pháp phân rã có thành phần gia nhập/rút lui.
11. Kiểm tra **định nghĩa phiên**, **gán một nhóm duy nhất cho mỗi phiên**, **tổng tử/mẫu khớp nguồn**, **nhóm unknown**, **quy tắc phân nhóm ổn định**, **kỳ đã chốt**, **trùng/thiếu sự kiện**, và **cửa sổ attribution**.
12. Ví dụ: “Tỷ lệ gộp giảm 28% → 14% trong khi cả hai nhóm tăng 2 điểm phần trăm; cơ cấu chuyển từ 10% lên 90% phiên khách mới. Chuẩn hóa về cơ cấu trước cho tỷ lệ sau 30%, và phân rã là trong nhóm +2, cơ cấu −16 điểm phần trăm. Đây là kết quả mô tả, chưa chứng minh nguyên nhân. Cần kiểm tra nguồn thu hút khách mới, thay đổi phân loại và độ tin cậy của tỷ lệ từng nhóm.”

## Ghi nhớ

**KPI tổng là kết quả của cả tỷ lệ trong nhóm lẫn tỷ trọng các nhóm.** Khi cơ cấu đổi mạnh, tỷ lệ gộp có thể giảm dù tất cả các nhóm đều cải thiện — một biểu hiện của **nghịch lý Simpson**. Hãy bắt đầu từ **tổng tử số/tổng mẫu số**, công bố cả **tỷ lệ nhóm và trọng số nhóm**, rồi dùng **chuẩn hóa theo cơ cấu cố định** và **phân rã số học có dấu** để giải thích biến động. Phép chuẩn hóa là công cụ so sánh mô tả, **không thay cho số liệu thực tế hoặc kết luận nhân quả**. Chỉ khi kiểm soát định nghĩa nhóm, độ bao phủ, mẫu số, thời gian và độ bất định, nhóm phân tích mới có thể đưa ra khuyến nghị kinh doanh có căn cứ.
