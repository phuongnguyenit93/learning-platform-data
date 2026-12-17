# Tính trọng số thiết kế, hậu phân tầng và phát hiện trọng số cực lớn

Trong **DATA_ANALYTICS**, một câu hỏi kinh doanh như “Tỷ lệ khách hàng có ít nhất một lượt đặt thuê được xác nhận là bao nhiêu?” thường bắt đầu từ một tập mẫu, không phải toàn bộ khách hàng. Mẫu có thể được **lấy không đều giữa các khu vực**, một số nhóm ít được trả lời, hoặc cơ cấu mẫu khác cơ cấu tổng thể. Nếu lấy tỷ lệ trong mẫu rồi gọi đó là tỷ lệ của tất cả khách hàng, kết luận có thể sai ngay cả khi phép chia được thực hiện hoàn toàn chính xác.

Bài thuộc chương **Xác suất và lấy mẫu** hướng dẫn ba thao tác có quan hệ chặt chẽ:

1. **Tính trọng số thiết kế** từ xác suất được chọn vào mẫu.
2. **Hậu phân tầng (post-stratification)** dựa trên quy mô tổng thể đã biết để hiệu chỉnh cơ cấu mẫu.
3. **Phát hiện và đánh giá trọng số cực lớn**, vì một số ít quan sát có thể chi phối ước lượng.

Tài liệu nối các bước này với mục tiêu của DATA_ANALYTICS: xây kế hoạch phân tích theo câu hỏi kinh doanh, khám phá dữ liệu bằng Python hoặc R, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị **có căn cứ và nêu rõ bất định**.

**Toàn bộ tổng thể, nhóm, ID và số chuyển đổi trong bài là dữ liệu minh họa tự tạo**, không phải dữ liệu của bất kỳ nền tảng hay doanh nghiệp nào. Trong ví dụ chính, mọi khách hàng đã chọn **đều có kết quả quan sát**; cách xử lý không phản hồi thực tế được thảo luận riêng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tổng thể đích, khung chọn mẫu, đơn vị lấy mẫu, đơn vị phân tích, tầng lấy mẫu và nhóm hậu phân tầng**.
2. Tính xác suất bao hàm `πᵢ` và trọng số thiết kế `dᵢ = 1/πᵢ` cho thiết kế phân tầng ngẫu nhiên đơn giản.
3. Tính **tổng ước lượng** và **tỷ lệ có trọng số**, biết khi nào cần mẫu số là tổng trọng số thay vì số người được hỏi.
4. Tính hệ số hậu phân tầng `g` từ tổng dân số chuẩn đã biết, tạo trọng số cuối và kiểm tra tổng hiệu chuẩn.
5. Phân biệt **trọng số thiết kế, điều chỉnh không phản hồi, hậu phân tầng** và các phương án hiệu chuẩn khác.
6. Phát hiện giá trị trọng số quá lớn bằng tỷ lệ cực trị, phần đóng góp của một đơn vị và **cỡ mẫu hiệu dụng Kish**.
7. Đánh giá kịch bản nhóm hậu phân tầng thưa/không có quan sát, độ nhạy khi giới hạn trọng số và đánh đổi thiên lệch–phương sai.
8. Lập bảng kiểm tra và báo cáo ước lượng có trọng số mà không nhầm **kết quả mô tả** với **bằng chứng nhân quả**.

## 2. Khái niệm và hợp đồng phân tích

### 2.1. Những tập đối tượng phải phân biệt

| Khái niệm | Ý nghĩa | Trong tình huống của bài |
| --- | --- | --- |
| **Tổng thể đích** | Toàn bộ đơn vị mà kết luận muốn áp dụng | 1.200 khách hàng đủ điều kiện trong kỳ |
| **Khung chọn mẫu** | Danh sách/dữ liệu có thể dùng để chọn đơn vị | Danh sách 1.200 khách được giả định đầy đủ |
| **Đơn vị lấy mẫu** | Đơn vị được chọn ngẫu nhiên | Một khách hàng |
| **Đơn vị phân tích** | Một hàng/giá trị đầu ra đại diện cho gì | Một khách hàng, một cờ có chuyển đổi |
| **Tầng thiết kế** | Nhóm dùng khi quyết định cách lấy mẫu | Khu vực Metro và Outer |
| **Nhóm hậu phân tầng** | Nhóm có tổng tổng thể chuẩn được biết | Khu vực × độ tuổi |
| **Biến kết quả `y`** | Đại lượng muốn ước lượng | `y = 1` nếu khách có booking confirmed trong kỳ; ngược lại `0` |
| **Xác suất bao hàm `πᵢ`** | Xác suất đơn vị `i` được chọn vào mẫu bởi thiết kế | Metro 0,10; Outer 0,20 |
| **Trọng số thiết kế `dᵢ`** | Nghịch đảo xác suất bao hàm | Metro 10; Outer 5 |

**Định nghĩa KPI:** tỷ lệ **khách hàng** có ít nhất một booking được xác nhận trong kỳ. Đây **không phải** tỷ lệ chuyển đổi **phiên truy cập**; một khách có thể có nhiều phiên hoặc nhiều booking, nhưng chỉ được tính một lần ở tử số khách hàng.

**Cửa sổ giả định:** 01–30/11/2026, cùng timezone và cùng thời điểm chốt dữ liệu cho mọi nhóm. Trong ví dụ, thông tin kết quả đã được đo đủ cho 160 khách được chọn, không có mất mẫu, và mỗi người thuộc đúng một khu vực/nhóm tuổi theo quy tắc đã chốt.

### 2.2. Ba cách dùng “trọng số” không giống nhau

- **Trọng số thiết kế** xuất phát từ cơ chế **ai có xác suất được chọn lớn hay nhỏ**.
- **Trọng số điều chỉnh không phản hồi** tìm cách xử lý việc **ai được chọn nhưng không trả lời/không được quan sát**; cần dữ liệu phụ và giả định về sự không phản hồi.
- **Trọng số hậu phân tầng** đưa phân bố có trọng số về các **tổng chuẩn bên ngoài đã biết** sau khi mẫu được thu thập.

Không được dùng mỗi từ “weighted” rồi bỏ qua nguồn gốc của trọng số. Hai cách tạo trọng số khác nhau có thể dẫn đến cùng một bảng tổng trong ví dụ nhỏ nhưng có giả định và phương sai khác nhau.

## 3. Bộ dữ liệu xuyên suốt: lấy mẫu không đồng đều theo khu vực

Giả sử tổng thể đích gồm **1.200 khách hàng**, được chia thành hai tầng khu vực:

| Tầng khu vực | Tổng thể `Nₕ` | Số được chọn `nₕ` | Tỷ lệ chọn mẫu `πₕ=nₕ/Nₕ` | Trọng số thiết kế `dₕ=Nₕ/nₕ` |
| --- | ---: | ---: | ---: | ---: |
| Metro | 800 | 80 | 10% | **10** |
| Outer | 400 | 80 | 20% | **5** |
| **Tổng** | **1.200** | **160** | Không có một xác suất chung | — |

Thiết kế là **lấy mẫu ngẫu nhiên đơn giản không hoàn lại trong từng tầng khu vực (SRSWOR)**. Mỗi người trong cùng tầng có xác suất được chọn như nhau, nhưng hai tầng khác nhau có xác suất khác nhau. Trong dữ liệu minh họa, cả 160 khách được chọn đều có thể đo kết quả, nên **không cần thêm hệ số điều chỉnh không phản hồi**.

**Vì sao không được lấy trung bình mẫu thô rồi suy rộng?** Một khách Outer có xác suất vào mẫu **20%**, gấp đôi Metro **10%**, nhưng nếu tính trung bình không trọng số, hai người được chọn lại được coi ngang nhau. Về tổng thể, một người Metro đại diện cho khoảng **10 khách**, còn một người Outer đại diện khoảng **5 khách** theo thiết kế này.

### 3.1. Thành phần tuổi trong mẫu và trong tổng thể

Khung tổng thể ngoài khu vực còn có quy mô **nhóm tuổi chuẩn** đã được xác minh cho đúng cùng 1.200 khách trong kỳ:

| Khu vực | Nhóm tuổi | Số khách được lấy mẫu `nₕₖ` | Khách chuyển đổi trong mẫu `cₕₖ` | Tổng thể chuẩn `Nₕₖ` |
| --- | --- | ---: | ---: | ---: |
| Metro | young | 30 | 6 | 400 |
| Metro | older | 50 | 20 | 400 |
| Outer | young | 60 | 12 | 200 |
| Outer | older | 20 | 10 | 200 |
| **Tổng** | | **160** | **48** | **1.200** |

Ở đây `young` và `older` là nhãn nhóm giả định đã được tổ chức định nghĩa trước; không suy ra ngưỡng tuổi từ tên nhóm. Một khách chỉ thuộc **một** trong bốn tổ hợp, và các ô không chồng lấp.

Tỷ lệ kết quả trong **mỗi ô mẫu**:

| Nhóm | Số chuyển đổi / số mẫu | Tỷ lệ quan sát được |
| --- | --- | ---: |
| Metro × young | 6 / 30 | **20%** |
| Metro × older | 20 / 50 | **40%** |
| Outer × young | 12 / 60 | **20%** |
| Outer × older | 10 / 20 | **50%** |

Điểm quan trọng: tổng thể Metro có **400 young + 400 older**, nhưng mẫu Metro có **30 young + 50 older**. Tương tự, tổng thể Outer có **200 + 200**, trong khi mẫu Outer có **60 + 20**. Vì thế, ngay cả sau khi dùng trọng số thiết kế theo khu vực, cơ cấu tuổi có thể còn lệch so với tổng thể chuẩn.

### 3.2. Vì sao các tổng chuẩn phải được tin cậy?

Phương pháp hậu phân tầng chỉ hợp lý khi tổng `Nₕₖ`:

- Đến từ **nguồn tham chiếu đủ độ tin cậy** và đo đúng tổng thể đích.
- Có **định nghĩa khu vực, nhóm tuổi, thời gian và tư cách đủ điều kiện** thống nhất với mẫu.
- Có các nhóm **không chồng lấp** và tổng đúng 1.200; nếu đây là tổng một nhóm tuổi từ dân số khác, không thể dùng tùy tiện.
- Được kiểm tra tính nhất quán trước khi nhìn kết quả chuyển đổi, để tránh điều chỉnh cơ cấu theo mong muốn của người phân tích.

Trong dữ liệu thật, tổng benchmark cũng có thể có sai số hoặc đến muộn; **coi tổng chuẩn là đúng là một giả định**, không phải sự thật tự động.

## 4. Tính trọng số thiết kế từ xác suất chọn mẫu

### 4.1. Công thức xác suất bao hàm

Với khách hàng `i` thuộc tầng `h`, nếu chọn `nₕ` người bằng SRSWOR từ `Nₕ` người:

\[
\pi_i=\frac{n_h}{N_h}.
\]

Trọng số thiết kế:

\[
\boxed{d_i=\frac{1}{\pi_i}=\frac{N_h}{n_h}}.
\]

Từ bảng thiết kế:

- Metro: \(\pi=80/800=0{,}1\), nên \(d=10\).
- Outer: \(\pi=80/400=0{,}2\), nên \(d=5\).

**Không dùng công thức `Nₕ/nₕ` nếu thiết kế không phải SRSWOR trong tầng.** Với lấy mẫu PPS, chọn cụm nhiều giai đoạn, chọn ngẫu nhiên có thay thế hoặc sampling từ luồng sự kiện, cần tính **xác suất bao hàm thực** theo thiết kế, có thể khác `n/N`. Nếu không biết xác suất chọn của một mẫu tiện lợi, không thể tự gán trọng số thiết kế một cách có căn cứ.

### 4.2. Ước lượng tổng bằng Horvitz–Thompson

Với `yᵢ` là cờ khách có ít nhất một booking confirmed:

\[
\widehat T_{HT}=\sum_{i\in s}\frac{y_i}{\pi_i}
=\sum_{i\in s}d_i y_i.
\]

Trong ví dụ, tất cả khách Metro có cùng `d=10` và Outer cùng `d=5`, nên có thể gộp theo khu vực:

| Khu vực | Khách chuyển đổi trong mẫu | Trọng số | Đóng góp ước lượng tổng chuyển đổi |
| --- | ---: | ---: | ---: |
| Metro | 6 + 20 = **26** | 10 | **260** |
| Outer | 12 + 10 = **22** | 5 | **110** |
| **Tổng** | **48** | | **370** |

Vậy tổng số **khách có chuyển đổi trong tổng thể** được ước lượng ở bước thiết kế là **370**, không phải 48. Đây là **ước lượng thống kê**, không phải số chuyển đổi đã kiểm đếm được trên cả 1.200 khách.

Tổng trọng số thiết kế đối soát với tổng thể:

\[
\sum_{i\in s}d_i
=80\times10+80\times5
=\boxed{1.200}.
\]

### 4.3. Tỷ lệ có trọng số

Khi cần tỷ lệ của tổng thể, một cách thường dùng là **ước lượng tỷ số**:

\[
\widehat p_w
=\frac{\sum_{i\in s}w_i y_i}
       {\sum_{i\in s}w_i},
\]

với `wᵢ` là trọng số áp dụng cho mục đích ước lượng.

Ở bước thiết kế:

\[
\widehat p_d
=\frac{260+110}{800+400}
=\frac{370}{1.200}
\approx\boxed{30{,}83\%}.
\]

Tỷ lệ mẫu thô:

\[
p_{\text{raw}}=\frac{48}{160}=\boxed{30{,}00\%}.
\]

Tỷ lệ thiết kế **30,83%** khác **30,00%** vì **Metro chiếm 2/3 tổng thể** nhưng chỉ **1/2 số quan sát mẫu**. Với SRSWOR phân tầng và `Nₕ` đã biết, tổng trọng số thiết kế bằng đúng tổng dân số và tỷ lệ trên cũng bằng `ước lượng HT của tổng kết quả / N`. Trong thiết kế khác, tổng trọng số có thể chỉ là ước lượng và mẫu số cần được trình bày rõ.

**Lưu ý:** trọng số không tạo thêm 1.040 người đã được quan sát. Mẫu vẫn có **160** đơn vị thực tế, với độ bất định do lấy mẫu.

## 5. Hậu phân tầng: đưa cơ cấu có trọng số về tổng chuẩn

Hậu phân tầng sử dụng nhóm được định nghĩa sau khi chọn mẫu nhưng có tổng tổng thể chuẩn đã biết. Ở đây nhóm là **khu vực × nhóm tuổi**, không chỉ khu vực.

### 5.1. Tổng ước lượng của mỗi ô theo trọng số thiết kế

Trước hậu phân tầng:

\[
\widehat N^{(d)}_{hk}
=\sum_{i\in s_{hk}}d_i.
\]

Vì trọng số thiết kế là hằng số trong từng khu vực:

| Ô hậu phân tầng | Số mẫu | Trọng số `d` | Tổng ước lượng của ô `n×d` | Tổng thể chuẩn `Nₕₖ` |
| --- | ---: | ---: | ---: | ---: |
| Metro × young | 30 | 10 | **300** | 400 |
| Metro × older | 50 | 10 | **500** | 400 |
| Outer × young | 60 | 5 | **300** | 200 |
| Outer × older | 20 | 5 | **100** | 200 |
| **Tổng** | **160** | | **1.200** | **1.200** |

Tổng chung đã khớp **1.200**, nhưng từng ô lệch. Hậu phân tầng hiệu chỉnh ở cấp ô mà không làm thay đổi số người thực sự được lấy mẫu.

### 5.2. Hệ số g và trọng số cuối

Với mỗi ô `(h,k)` có ít nhất một quan sát và tổng trọng số thiết kế dương:

\[
g_{hk}
=\frac{N_{hk}}{\widehat N^{(d)}_{hk}},
\qquad
\boxed{w_i=d_i\,g_{hk}\quad\text{khi }i\in s_{hk}}.
\]

| Ô | `d` | `g = N chuẩn / N̂ thiết kế` | Trọng số cuối `w` |
| --- | ---: | ---: | ---: |
| Metro × young | 10 | \(400/300=4/3\) | **13,3333…** |
| Metro × older | 10 | \(400/500=0,8\) | **8** |
| Outer × young | 5 | \(200/300=2/3\) | **3,3333…** |
| Outer × older | 5 | \(200/100=2\) | **10** |

Trong tình huống đặc biệt này, mỗi người trong ô có cùng trọng số thiết kế, nên:

\[
w_{hk}
=d_h\frac{N_{hk}}{n_{hk}d_h}
=\frac{N_{hk}}{n_{hk}}.
\]

**Không lấy công thức rút gọn `Nₕₖ/nₕₖ` làm định nghĩa hậu phân tầng trong mọi thiết kế.** Nếu các quan sát trong cùng ô có trọng số thiết kế khác nhau, phải tính `g` từ **tổng trọng số thiết kế của ô**, rồi nhân vào từng `dᵢ`.

### 5.3. Kiểm tra hiệu chuẩn theo ô

Với mọi ô có trọng số cuối:

\[
\sum_{i\in s_{hk}}w_i=N_{hk}.
\]

Cụ thể:

| Ô | Số mẫu | Trọng số cuối | Tổng trọng số cuối |
| --- | ---: | ---: | ---: |
| Metro × young | 30 | 13,3333… | **400** |
| Metro × older | 50 | 8 | **400** |
| Outer × young | 60 | 3,3333… | **200** |
| Outer × older | 20 | 10 | **200** |
| **Tổng** | **160** | | **1.200** |

Đây là **đối soát điều kiện hiệu chuẩn**, không tự chứng minh ước lượng outcome đã hết thiên lệch. Nếu nhóm tuổi trong từng ô liên quan đến hành vi nhưng người phản hồi trong ô lại khác những người không phản hồi, chỉ khớp tổng ô vẫn chưa sửa được sai lệch bên trong ô.

### 5.4. Tính lại số khách có chuyển đổi

Từng ô có `cₕₖ` khách chuyển đổi trong mẫu; số khách có chuyển đổi được ước lượng là `cₕₖ × wₕₖ` trong trường hợp trọng số bằng nhau trong ô:

| Ô | Số khách chuyển đổi trong mẫu | Trọng số cuối | Đóng góp ước lượng khách chuyển đổi |
| --- | ---: | ---: | ---: |
| Metro × young | 6 | 13,3333… | **80** |
| Metro × older | 20 | 8 | **160** |
| Outer × young | 12 | 3,3333… | **40** |
| Outer × older | 10 | 10 | **100** |
| **Tổng** | **48** | | **380** |

Tỷ lệ hậu phân tầng:

\[
\widehat p_{\mathrm{post}}
=\frac{80+160+40+100}{400+400+200+200}
=\frac{380}{1.200}
\approx\boxed{31{,}67\%}.
\]

**Ba ước lượng cần phân biệt:**

| Phương pháp | Tử số (mức tổng thể ước lượng nếu có trọng số) | Mẫu số | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Không trọng số | 48 người quan sát | 160 người quan sát | **30,00%** |
| Trọng số thiết kế | 370 khách ước lượng | 1.200 khách tổng thể | **30,83%** |
| Thiết kế + hậu phân tầng | 380 khách ước lượng | 1.200 khách tổng thể | **31,67%** |

Phương án hậu phân tầng thay đổi ước lượng từ **30,83% lên 31,67%**, tương đương khoảng **+0,83 điểm phần trăm**, chứ không phải bằng chứng “có thêm 10 khách thực sự chuyển đổi”. Sự thay đổi là do **cách đại diện mẫu cho tổng thể**, không phải một sự kiện chuyển đổi mới.

## 6. Thực hành pandas: tính trọng số và đối soát

Bài dùng bảng tổng hợp bốn ô thay vì dữ liệu cá nhân, giúp người học tập trung vào công thức và không cần tải dữ liệu hoặc xử lý thông tin định danh. Vì mọi người trong cùng ô có cùng trọng số và biến outcome nhị phân, có thể tính tổng có trọng số bằng **số khách chuyển đổi trong ô nhân trọng số ô**.

**Các đoạn mã dưới đây là ví dụ học tập cần được người học chạy và xác minh**, không có khẳng định chúng đã được thực thi trong bước soạn Markdown này.

### Ô 1 — Khai báo khung mẫu và bảng nhóm

~~~python
import numpy as np
import pandas as pd

strata = pd.DataFrame({
    "region": ["Metro", "Outer"],
    "population_h": [800, 400],
    "sample_h": [80, 80],
})

cells_input = pd.DataFrame({
    "region": ["Metro", "Metro", "Outer", "Outer"],
    "age_group": ["young", "older", "young", "older"],
    "sample_n": [30, 50, 60, 20],
    "sample_success": [6, 20, 12, 10],
    "population_cell_n": [400, 400, 200, 200],
})

assert strata["region"].is_unique
assert not cells_input[["region", "age_group"]].duplicated().any()
assert strata["population_h"].sum() == 1_200
assert strata["sample_h"].sum() == 160
assert cells_input["sample_n"].sum() == 160
assert cells_input["sample_success"].sum() == 48
assert cells_input["population_cell_n"].sum() == 1_200
assert (cells_input["sample_n"] > 0).all()
assert (cells_input["sample_success"] >= 0).all()
assert (
    cells_input["sample_success"] <= cells_input["sample_n"]
).all()

print(strata.to_string(index=False))
print(cells_input.to_string(index=False))
~~~

**Vì sao phải kiểm tra các khóa?** Nếu mỗi tổ hợp khu vực × nhóm tuổi vô tình xuất hiện hai lần với cùng `population_cell_n`, bước `merge` hoặc tính trọng số có thể nhân tổng chuẩn. Khóa duy nhất là một phần của hợp đồng dữ liệu, không phải chi tiết trang trí.

### Ô 2 — Tính xác suất và trọng số thiết kế

~~~python
strata = strata.assign(
    inclusion_probability=(
        strata["sample_h"] / strata["population_h"]
    )
)
strata["design_weight"] = (
    1.0 / strata["inclusion_probability"]
)

cells = cells_input.merge(
    strata,
    on="region",
    how="left",
    validate="many_to_one",
    indicator=True,
)

assert cells["_merge"].eq("both").all()
cells = cells.drop(columns="_merge")

# Số mẫu từng vùng phải khớp kế hoạch rút mẫu.
observed_by_region = (
    cells.groupby("region")["sample_n"].sum().sort_index()
)
planned_by_region = (
    strata.set_index("region")["sample_h"].sort_index()
)
pd.testing.assert_series_equal(
    observed_by_region,
    planned_by_region,
    check_names=False,
)

# Tổng các benchmark theo tuổi phải khớp tổng vùng.
target_by_region = (
    cells.groupby("region")[
        "population_cell_n"
    ].sum().sort_index()
)
population_by_region = (
    strata.set_index("region")[
        "population_h"
    ].sort_index()
)
pd.testing.assert_series_equal(
    target_by_region,
    population_by_region,
    check_names=False,
)

assert cells["inclusion_probability"].between(
    0, 1, inclusive="right"
).all()
assert cells["design_weight"].gt(0).all()

np.testing.assert_allclose(
    strata["design_weight"].to_numpy(), [10.0, 5.0]
)
print(cells.to_string(index=False))
~~~

Mỗi hàng `cells` mang các thông tin của **một ô mẫu**, nên giá trị `design_weight` được lặp theo ô. Khi ước lượng tổng hoặc tỷ lệ, phải nhân thêm `sample_n` hoặc `sample_success`; không được chỉ cộng bốn trọng số rồi gọi đó là quy mô tổng thể.

### Ô 3 — Ước lượng theo trọng số thiết kế

~~~python
cells["design_estimated_n"] = (
    cells["sample_n"] * cells["design_weight"]
)
cells["design_estimated_success"] = (
    cells["sample_success"] * cells["design_weight"]
)

design_population_estimate = float(
    cells["design_estimated_n"].sum()
)
design_success_estimate = float(
    cells["design_estimated_success"].sum()
)
design_rate = (
    design_success_estimate / design_population_estimate
)
raw_rate = (
    cells["sample_success"].sum() /
    cells["sample_n"].sum()
)

assert np.isclose(design_population_estimate, 1_200)
assert np.isclose(design_success_estimate, 370)
assert np.isclose(design_rate, 370 / 1_200)
assert np.isclose(raw_rate, 48 / 160)

print(f"Sample rate: {raw_rate:.2%}")
print(f"Design-weighted rate: {design_rate:.2%}")
~~~

Kết quả kỳ vọng:

~~~text
Sample rate: 30.00%
Design-weighted rate: 30.83%
~~~

Đối soát tốt không chỉ là tỷ lệ: tổng ước lượng của hai vùng phải là **800 và 400**, số kết quả có trọng số của hai vùng là **260 và 110**.

### Ô 4 — Hậu phân tầng và kiểm tra benchmark

~~~python
# Tổng ước lượng hiện tại của ô: sum_i design_weight_i.
# Ở bảng tổng hợp: sample_n * design_weight.
cells["post_factor"] = (
    cells["population_cell_n"] /
    cells["design_estimated_n"]
)
cells["final_weight"] = (
    cells["design_weight"] * cells["post_factor"]
)

cells["post_estimated_n"] = (
    cells["sample_n"] * cells["final_weight"]
)
cells["post_estimated_success"] = (
    cells["sample_success"] * cells["final_weight"]
)

np.testing.assert_allclose(
    cells["final_weight"].to_numpy(),
    [400 / 30, 8.0, 200 / 60, 10.0],
)

# Mỗi ô được hiệu chuẩn về đúng tổng thể chuẩn.
np.testing.assert_allclose(
    cells["post_estimated_n"].to_numpy(),
    cells["population_cell_n"].to_numpy(),
)
assert np.isclose(cells["post_estimated_n"].sum(), 1_200)

post_success_estimate = float(
    cells["post_estimated_success"].sum()
)
post_rate = (
    post_success_estimate / cells["post_estimated_n"].sum()
)

assert np.isclose(post_success_estimate, 380)
assert np.isclose(post_rate, 380 / 1_200)

print(
    cells[[
        "region", "age_group", "sample_n", "sample_success",
        "population_cell_n", "design_weight",
        "post_factor", "final_weight",
        "post_estimated_n", "post_estimated_success",
    ]].round(4).to_string(index=False)
)
print(f"Post-stratified rate: {post_rate:.2%}")
~~~

Kết quả kỳ vọng **31,67%**. Trọng số cuối cho Metro young **13,3333…**, Metro older **8**, Outer young **3,3333…**, Outer older **10**. Số `post_factor` tương ứng là \(4/3, 0{,}8, 2/3, 2\).

### Ô 5 — Hàm tổng quát cho tỷ lệ từ các ô trọng số

~~~python
def weighted_binary_rate_from_cells(
    frame,
    weight_column,
    n_column="sample_n",
    success_column="sample_success",
):
    """Khi tất cả đơn vị trong cùng ô có cùng trọng số."""
    n = frame[n_column].to_numpy(dtype=float)
    s = frame[success_column].to_numpy(dtype=float)
    w = frame[weight_column].to_numpy(dtype=float)

    if not (
        np.isfinite(n).all()
        and np.isfinite(s).all()
        and np.isfinite(w).all()
    ):
        raise ValueError("Có giá trị thiếu hoặc không hữu hạn")
    if not (
        (n > 0).all()
        and (s >= 0).all()
        and (s <= n).all()
        and (w > 0).all()
    ):
        raise ValueError("Số mẫu, số chuyển đổi hoặc trọng số sai")

    denominator = float(np.sum(n * w))
    numerator = float(np.sum(s * w))
    return numerator / denominator

assert np.isclose(
    weighted_binary_rate_from_cells(cells, "design_weight"),
    370 / 1_200,
)
assert np.isclose(
    weighted_binary_rate_from_cells(cells, "final_weight"),
    380 / 1_200,
)
~~~

**Giới hạn của hàm:** nó chỉ đúng cho bảng gộp khi mọi người trong một ô có cùng trọng số áp dụng. Nếu mỗi người có `πᵢ` khác nhau ngay trong ô hoặc có điều chỉnh không phản hồi riêng, phải xử lý dữ liệu ở **cấp cá nhân** hoặc gộp thành các ô đồng nhất thật sự.

## 7. Trọng số cực lớn: tại sao phải cảnh báo?

Một trọng số lớn không tự chứng minh dữ liệu sai, nhưng báo hiệu **một quan sát đang đại diện cho nhiều đơn vị của tổng thể**. Tình huống này thường xuất hiện khi:

- Một nhóm hậu phân tầng có **rất ít người được chọn** nhưng tổng chuẩn lớn.
- Xác suất bao hàm của một số đơn vị **rất nhỏ**.
- Tỷ lệ phản hồi cực thấp khiến hệ số điều chỉnh không phản hồi tăng mạnh.
- Tổng benchmark sai đơn vị, nhóm tuổi/khu vực bị ánh xạ sai, hoặc JOIN làm sai mẫu số.
- Nhóm phân loại bị chia quá chi tiết trong một mẫu nhỏ.

Cần phân biệt **trọng số thiết kế lớn vì thiết kế thật** với **trọng số bị thổi do dữ liệu hoặc benchmark sai**. Chẩn đoán phải có cả kiểm tra nguồn lẫn đánh giá ảnh hưởng thống kê.

### 7.1. Các chỉ báo chẩn đoán hữu ích

| Chỉ báo | Câu hỏi giúp trả lời | Hạn chế |
| --- | --- | --- |
| `min, median, p95, p99, max` theo **từng người** | Phân phối trọng số lệch tới mức nào? | P99 có thể bỏ sót một người duy nhất rất lớn |
| `max(w)/median(w)` | Quan sát lớn nhất gấp mấy lần mức điển hình? | Không có ngưỡng chung cho mọi thiết kế |
| `max(w)/min(w)` | Độ chênh toàn bộ khoảng trọng số? | Nhạy với một giá trị tối thiểu đặc biệt |
| `max(w)/sum(w)` | Một người chiếm bao nhiêu phần “quy mô tổng thể” ước lượng? | Chưa xét giá trị outcome của người đó |
| Cỡ mẫu trong từng ô `nₕₖ` | Có ô nào chỉ có 1–2 quan sát? | Ô lớn vẫn có thể bị thiên lệch không phản hồi |
| Chênh `g = N_target/N̂_design` | Hậu phân tầng đang khuếch đại/giảm ô nào? | `g` lớn có thể có lý do thiết kế và vẫn cần điều tra |
| **Kish `n_eff`** | Độ mất cân bằng trọng số làm giảm thông tin hiệu dụng sơ bộ thế nào? | Không phải phương sai thiết kế chính thức |

Ngưỡng cảnh báo như “max/median trên 5” hoặc “một người chiếm trên 10% tổng trọng số” có thể được dùng cho **triage trong bài học**, nhưng **không phải ngưỡng thống kê phổ quát**. Hệ thống thật phải xác định ngưỡng theo cỡ mẫu, thiết kế và mục đích sử dụng, sau đó đánh giá độ nhạy.

### 7.2. Cỡ mẫu hiệu dụng Kish

Với **trọng số không âm của từng người được chọn**, định nghĩa thường dùng là:

\[
\boxed{
n_{\mathrm{eff,Kish}}
=\frac{(\sum_{i\in s}w_i)^2}{\sum_{i\in s}w_i^2}
}.
\]

Nếu 160 người có trọng số bằng nhau, công thức cho `n_eff=160`. Khi trọng số chênh lệch, `n_eff` có thể giảm.

Với bảng gộp có `nₖ` quan sát cùng trọng số `wₖ`:

\[
n_{\mathrm{eff,Kish}}
=\frac{(\sum_kn_kw_k)^2}{\sum_kn_kw_k^2}.
\]

Trong ví dụ:

- Thiết kế: \(\sum w=1.200\), \(\sum w^2=80\times10^2+80\times5^2=10.000\), nên **`n_eff = 144`**.
- Hậu phân tầng: \(\sum w=1.200\), \(\sum w^2=11.200\), nên **`n_eff ≈128,57`**.
- Mẫu thực vẫn là **160 người**; hai con số hiệu dụng là chỉ báo mất cân bằng trọng số, không phải số người khảo sát thực tế.

Một đại lượng chẩn đoán đi kèm là \(n/n_{\mathrm{eff,Kish}}\). Ở đây xấp xỉ **1,11** với trọng số thiết kế và **1,24** sau hậu phân tầng.

**Cảnh báo quan trọng:** biểu thức này chỉ phản ánh **mức không đồng đều của trọng số** trong một xấp xỉ, không phải **design effect thực** của ước lượng. Phương sai thực còn phụ thuộc tầng, cụm, chọn mẫu không hoàn lại, tương quan outcome–trọng số, không phản hồi và phương pháp hậu phân tầng. **Không tự lấy n_eff rồi tính khoảng tin cậy nhị thức như mẫu SRS** nếu thiết kế không đáp ứng các giả định đó.

### Ô 6 — Chẩn đoán Kish từ bảng tổng hợp

~~~python
def kish_effective_n(frame, weight_column):
    n = frame["sample_n"].to_numpy(dtype=float)
    w = frame[weight_column].to_numpy(dtype=float)

    if not (
        np.isfinite(n).all()
        and np.isfinite(w).all()
        and (n > 0).all()
        and (w > 0).all()
    ):
        raise ValueError("Cần số mẫu và trọng số dương, hữu hạn")

    sum_w = float(np.sum(n * w))
    sum_w2 = float(np.sum(n * w**2))
    return sum_w**2 / sum_w2

sample_size = int(cells["sample_n"].sum())

n_eff_design = kish_effective_n(
    cells, "design_weight"
)
n_eff_post = kish_effective_n(
    cells, "final_weight"
)

assert sample_size == 160
assert np.isclose(n_eff_design, 144.0)
assert np.isclose(n_eff_post, 1_440_000 / 11_200)

print("Sample n:", sample_size)
print(f"Kish n_eff (design): {n_eff_design:.2f}")
print(f"Kish n_eff (post): {n_eff_post:.2f}")
print(f"Weight imbalance n/n_eff (post): {sample_size/n_eff_post:.2f}")
~~~

Kết quả `n_eff` hậu phân tầng giảm không mặc nhiên có nghĩa **hậu phân tầng làm ước lượng kém hơn về mọi tiêu chí**. Nếu biến hậu phân tầng dự báo mạnh biến outcome, việc điều chỉnh có thể **giảm thiên lệch hoặc phương sai** theo những điều kiện nhất định. Cần đánh giá theo **thiết kế và outcome**, không chỉ dựa vào một con số Kish.

### Ô 7 — Kiểm tra phân phối **ở cấp người**, không phải bốn hàng ô

~~~python
# Lặp mỗi trọng số đúng bằng số người trong ô.
# Chỉ dùng để xem PHÂN PHỐI TRỌNG SỐ, không tạo outcome giả từng người.
person_weights = np.repeat(
    cells["final_weight"].to_numpy(dtype=float),
    cells["sample_n"].to_numpy(dtype=int),
)

assert person_weights.size == 160
assert np.isclose(person_weights.sum(), 1_200)

diagnostics = {
    "min": float(np.min(person_weights)),
    "median": float(np.median(person_weights)),
    "p95": float(np.quantile(person_weights, 0.95)),
    "p99": float(np.quantile(person_weights, 0.99)),
    "max": float(np.max(person_weights)),
    "max_to_median": float(
        np.max(person_weights) / np.median(person_weights)
    ),
    "max_share": float(
        np.max(person_weights) / np.sum(person_weights)
    ),
}
print(diagnostics)

assert np.isclose(diagnostics["min"], 200 / 60)
assert np.isclose(diagnostics["max"], 400 / 30)
assert np.isclose(diagnostics["max_share"], (400 / 30) / 1_200)
~~~

**Vì sao không chỉ tính `quantile` trên cột bốn ô?** Mỗi hàng là **một ô**, nhưng ô đại diện cho 20, 30, 50 hoặc 60 người. Phân vị của bốn giá trị ô với trọng số bằng nhau **không phải** phân vị trọng số của 160 người. Muốn biết mức điển hình của một người trả lời, phải mở rộng theo số người hoặc dùng phân vị có trọng số theo `sample_n`.

## 8. Stress test: một ô chỉ có một khách được quan sát

Để thấy rủi ro, xét **một mẫu giả định khác**, không phải sửa ngầm kết quả thực của bảng ban đầu. Giữ nguyên tổng thể và thiết kế chọn **80 người Outer**, nhưng cơ cấu số người được chọn theo độ tuổi trong Outer đổi thành:

- Outer × young: **79 người**, trong đó 12 có chuyển đổi.
- Outer × older: **1 người**, người đó có chuyển đổi.

Hai ô Metro vẫn 30/50 người, thành công 6/20. Tổng mẫu vẫn **160 người**; tổng benchmark vẫn **1.200 người**, và xác suất bao hàm của khách Outer vẫn **0,20** theo thiết kế SRSWOR trong tầng.

Với hậu phân tầng theo bốn ô:

\[
w_{\text{Outer, older}}
=\frac{200}{1}
=\boxed{200}.
\]

**Một người Outer older đại diện cho 200 người trong tổng thể**. Nếu người duy nhất đó có chuyển đổi, phần đóng góp vào ước lượng tổng chuyển đổi của ô là **200**, dù trong dữ liệu chỉ quan sát **một** chuyển đổi.

Trong kịch bản thưa này, các trọng số là:

| Ô | Số mẫu | Tổng chuẩn | Trọng số cuối |
| --- | ---: | ---: | ---: |
| Metro × young | 30 | 400 | 13,3333… |
| Metro × older | 50 | 400 | 8 |
| Outer × young | 79 | 200 | 2,5316… |
| **Outer × older** | **1** | **200** | **200** |

Tỷ lệ max/min bằng **79 lần**, và người có trọng số lớn nhất chiếm **200/1.200 = 16,67% tổng trọng số**. Đây là tín hiệu cảnh báo rất mạnh, nhất là khi kết quả đầu ra là cờ 0/1 của khách.

### Ô 8 — Tạo tình huống thưa và tính trọng số

~~~python
stress = cells.copy(deep=True)

is_outer_young = (
    stress["region"].eq("Outer") &
    stress["age_group"].eq("young")
)
is_outer_older = (
    stress["region"].eq("Outer") &
    stress["age_group"].eq("older")
)

assert is_outer_young.sum() == 1
assert is_outer_older.sum() == 1

# Đây là MẪU GIẢ ĐỊNH KHÁC, không chỉnh dữ liệu khảo sát thật.
stress.loc[is_outer_young, "sample_n"] = 79
stress.loc[is_outer_young, "sample_success"] = 12
stress.loc[is_outer_older, "sample_n"] = 1
stress.loc[is_outer_older, "sample_success"] = 1

# Giữ xác suất chọn theo tầng: 80/400 đối với Outer.
assert stress.groupby("region")["sample_n"].sum().to_dict() == {
    "Metro": 80,
    "Outer": 80,
}
assert stress["sample_n"].sum() == 160
assert (
    stress["sample_success"] <= stress["sample_n"]
).all()

# Tính lại hệ số hậu phân tầng trên MẪU MỚI.
stress["design_estimated_n"] = (
    stress["sample_n"] * stress["design_weight"]
)
stress["post_factor"] = (
    stress["population_cell_n"] /
    stress["design_estimated_n"]
)
stress["final_weight"] = (
    stress["design_weight"] * stress["post_factor"]
)

np.testing.assert_allclose(
    stress["sample_n"] * stress["final_weight"],
    stress["population_cell_n"],
)
assert np.isclose(
    stress.loc[is_outer_older, "final_weight"].iloc[0],
    200.0,
)

stress_weights = np.repeat(
    stress["final_weight"].to_numpy(dtype=float),
    stress["sample_n"].to_numpy(dtype=int),
)
assert stress_weights.size == 160
assert np.isclose(stress_weights.sum(), 1_200)

max_weight = float(np.max(stress_weights))
min_weight = float(np.min(stress_weights))
max_share = max_weight / stress_weights.sum()
stress_n_eff = kish_effective_n(stress, "final_weight")

assert np.isclose(max_weight, 200)
assert np.isclose(max_weight / min_weight, 79)
assert np.isclose(max_share, 1 / 6)
assert 29.0 < stress_n_eff < 30.0

print(f"Max weight: {max_weight:.2f}")
print(f"Max/min ratio: {max_weight/min_weight:.2f}")
print(f"Max share: {max_share:.2%}")
print(f"Kish n_eff: {stress_n_eff:.2f}")
~~~

Kish `n_eff` trong kịch bản này chỉ khoảng **29,36**, dù thực tế vẫn có 160 người trong mẫu. Một số người rất thưa có thể làm thông tin hiệu dụng ở mức thấp khi xét sự không đồng đều của trọng số.

### 8.1. Một trọng số lớn ảnh hưởng tỷ lệ thế nào?

Với mẫu thưa giả định, số chuyển đổi có trọng số theo từng ô xấp xỉ:

- Metro young: \(6\times400/30=80\).
- Metro older: \(20\times400/50=160\).
- Outer young: \(12\times200/79\approx30{,}38\).
- Outer older: \(1\times200/1=200\).

Tổng xấp xỉ **470,38**, tỷ lệ hậu phân tầng xấp xỉ **39,20%**. **Một khách được quan sát** tạo ra **200/1.200 ≈ 16,67 điểm phần trăm** trong tử số tỷ lệ có trọng số. Nếu khách đó có outcome bằng 0, riêng ô đó sẽ đóng góp 0 thay vì 200, làm thay đổi mạnh ước lượng.

### Ô 9 — Đối soát tỷ lệ và phần đóng góp lớn nhất

~~~python
stress_rate = weighted_binary_rate_from_cells(
    stress, "final_weight"
)

outer_older_weighted_success = (
    stress.loc[is_outer_older, "sample_success"].iloc[0]
    * stress.loc[is_outer_older, "final_weight"].iloc[0]
)

assert np.isclose(outer_older_weighted_success, 200.0)
assert np.isclose(
    stress_rate,
    (80 + 160 + 12 * 200 / 79 + 200) / 1_200,
)

print(f"Stress post-strat rate: {stress_rate:.2%}")
print(
    "One person's contribution to weighted total:",
    outer_older_weighted_success,
)
~~~

**Lưu ý phương pháp:** mẫu ban đầu và mẫu thưa có các quan sát khác nhau; chênh lệch 31,67% so với 39,20% **không phải** một hiệu ứng “chỉ do đổi trọng số” trên cùng tập người. Phép so sánh ở đây cho thấy **độ không ổn định tiềm ẩn khi một ô chuẩn lớn chỉ có một người được quan sát**, không định lượng nguyên nhân thực tế của thay đổi KPI.

## 9. Giới hạn trọng số (trimming/capping) có phải cách chữa?

Khi thấy một trọng số bằng 200, phản ứng thường gặp là “giới hạn còn 20”. Cách này có thể giảm mức chi phối của một người, nhưng **đồng thời phá điều kiện hiệu chuẩn**: ô Outer older được biết có **200 người** trong tổng thể, nhưng với một người mang trọng số 20, tổng trọng số của ô chỉ còn **20**.

### 9.1. Một kịch bản giới hạn minh họa

Giới hạn trọng số cuối ở 20:

| Ô | Trọng số gốc trong stress | Trọng số sau cap 20 | Tổng trọng số sau cap |
| --- | ---: | ---: | ---: |
| Metro young | 13,3333… | 13,3333… | 400 |
| Metro older | 8 | 8 | 400 |
| Outer young | 2,5316… | 2,5316… | 200 |
| Outer older | **200** | **20** | **20** |
| **Tổng** | | | **1.020** |

Tổng trọng số sau cap **1.020** thay vì **1.200**. Nếu dùng `weighted mean = sum(w*y)/sum(w)` thì vẫn tính ra được một tỷ lệ, nhưng tỷ lệ ấy **không còn thỏa đúng các tổng hậu phân tầng đã cam kết**. Nếu chỉ nhân tất cả trọng số capped với \(1.200/1.020\), tổng chung sẽ khớp 1.200 nhưng ô Outer older **vẫn không khớp 200**; hệ số toàn cục không khôi phục được từng ô.

### Ô 10 — Kiểm tra cái giá của việc cap trọng số

~~~python
stress["capped_weight_20"] = (
    stress["final_weight"].clip(upper=20)
)

stress["capped_cell_total"] = (
    stress["sample_n"] * stress["capped_weight_20"]
)

capped_total = float(stress["capped_cell_total"].sum())
capped_rate = weighted_binary_rate_from_cells(
    stress, "capped_weight_20"
)

assert np.isclose(capped_total, 1_020)
assert np.isclose(
    stress.loc[is_outer_older, "capped_cell_total"].iloc[0],
    20.0,
)
assert not np.isclose(capped_total, 1_200)

print(f"Rate before cap: {stress_rate:.2%}")
print(f"Rate after cap: {capped_rate:.2%}")
print(f"Total weights after cap: {capped_total:.0f}")
~~~

**Không xem `capped_rate` là ước lượng hậu phân tầng chính thức** khi chưa có quy tắc giới hạn, tái hiệu chuẩn và đánh giá phương sai/thiên lệch được duyệt. Giới hạn có thể giảm ảnh hưởng của điểm đơn lẻ nhưng lại tạo thiên lệch nếu nhóm thưa thực sự khác biệt; không có một ngưỡng cap phù hợp với mọi bài toán.

### 9.2. Các lựa chọn xử lý tốt hơn việc tự ý xóa nhóm

1. **Kiểm tra lỗi trước:** có nhầm đơn vị tổng dân số, nhập sai `π`, JOIN nhân dòng, thiếu người phản hồi, mapping tuổi hoặc trùng ID không?
2. **Cân nhắc gộp ô hậu phân tầng** nếu hợp lý nghiệp vụ và phương pháp, ví dụ gộp tuổi trong cùng khu vực. Khi gộp, tổng benchmark và biến hậu phân tầng thay đổi, phải tính và giải thích lại.
3. **Tăng kích thước mẫu ở nhóm thưa** trong thiết kế khảo sát tiếp theo, có thể lấy mẫu tăng cường nhóm hiếm với xác suất đã biết.
4. **Đánh giá/điều chỉnh không phản hồi** bằng thông tin về người không phản hồi và xác suất trả lời, thay vì coi mọi thiếu hụt đều do thiết kế.
5. **Cân nhắc trimming, smoothing, raking hoặc calibration có ràng buộc** theo phương pháp được duyệt; báo rõ đối tượng đích, tổng chuẩn, mức lệch benchmark và độ nhạy.
6. **Báo ước lượng và bất định theo kịch bản**, hoặc không công bố KPI cho nhóm có độ tin cậy quá thấp nếu chưa đủ cơ sở.

**Đừng xóa người có trọng số lớn chỉ vì outcome của họ khác kỳ vọng.** Việc loại theo outcome sau khi nhìn kết quả có thể tạo thiên lệch có chủ đích. Quy tắc xử lý cần gắn với thiết kế, dữ liệu phụ và quy trình phê duyệt.

## 10. Ô hậu phân tầng không có người: không thể chia cho 0

Giả sử tổng thể chuẩn cho Outer older là 200, nhưng trong mẫu **không có người Outer older**. Khi đó:

\[
\widehat N^{(d)}_{\text{Outer,older}}=0,
\qquad
g=\frac{200}{0}
\]

**không xác định**. Không có quan sát outcome để gán trọng số, nên không thể “khôi phục” tỷ lệ của ô chỉ bằng phép chia. Việc điền `0` hoặc `1` cho tỷ lệ là **một giả định tùy ý**, không phải hậu phân tầng được dữ liệu hỗ trợ.

### 10.1. Kiểm tra trước khi tính

~~~python
def validate_nonempty_post_cells(frame):
    missing = frame.loc[
        (frame["population_cell_n"] > 0)
        & (frame["sample_n"] <= 0),
        ["region", "age_group", "population_cell_n"],
    ]
    if not missing.empty:
        raise ValueError(
            "Có ô dân số dương nhưng không có quan sát mẫu: "
            + missing.to_string(index=False)
        )

validate_nonempty_post_cells(cells)
validate_nonempty_post_cells(stress)

# Minh họa phát hiện ô rỗng, KHÔNG tính trọng số trên dữ liệu lỗi.
empty_example = cells.copy()
empty_example.loc[
    empty_example["region"].eq("Outer")
    & empty_example["age_group"].eq("older"),
    "sample_n",
] = 0

try:
    validate_nonempty_post_cells(empty_example)
except ValueError as err:
    print("Đã chặn ô rỗng:", str(err))
~~~

Nếu làm bài phân tích thật, sau khi phát hiện ô rỗng có thể gộp nhóm **có cơ sở**, dùng mô hình dự báo cho ô thiếu với giả định rõ và đánh giá độ bất định, hoặc thu thập thêm dữ liệu. Việc điều chỉnh tổng benchmark theo nhóm mới phải được chấp thuận; **không được giả định ô đó có tỷ lệ 0% chỉ vì không gặp ai trong mẫu**.

## 11. Hậu phân tầng, điều chỉnh không phản hồi và raking khác nhau thế nào?

### 11.1. Trọng số thiết kế

Bắt đầu từ xác suất được chọn:

\[
d_i=\frac{1}{\pi_i}.
\]

Nó phản ánh **cơ chế lấy mẫu**, không biết khách có trả lời hay không.

### 11.2. Điều chỉnh không phản hồi

Nếu từ 80 khách được chọn trong một tầng chỉ 40 phản hồi, không thể cứ gán **trọng số của 80 khách được chọn** cho 40 người phản hồi rồi tuyên bố đại diện đủ cho tổng thể. Một cách đơn giản ở **nhóm điều chỉnh phản hồi phù hợp** là:

\[
w_i^{(NR)}=d_i\times\frac{1}{\widehat \rho_g},
\]

với `ρ̂_g` là tỷ lệ/xác suất phản hồi ước lượng cho nhóm `g` và khác 0. Tuy nhiên, việc áp dụng chỉ hợp lý khi cách chọn nhóm và giả định về người không phản hồi được bảo vệ; nếu người không phản hồi khác người phản hồi **về outcome ngay trong nhóm điều chỉnh**, vẫn có thể còn thiên lệch.

**Trong ví dụ chính không có mất phản hồi**, nên không tự thêm một hệ số nonresponse để làm trọng số lớn hơn.

### 11.3. Hậu phân tầng

Từ một trọng số cơ sở đã được xác lập (có thể là thiết kế hoặc đã điều chỉnh nonresponse), lấy tổng trọng số của từng ô hậu phân tầng và tính `g = N_target / current_estimate`. Phải kiểm tra mẫu **có quan sát trong ô** và benchmark phù hợp.

### 11.4. Raking và hiệu chuẩn tổng

Nếu chỉ biết các **biên riêng** — ví dụ tổng theo khu vực và tổng theo tuổi — nhưng không có bảng chéo khu vực × tuổi, không thể tự dựng những ô `Nₕₖ` như bài này. Một phương pháp khác là **raking (iterative proportional fitting)**, điều chỉnh lặp cho các biên biết trước. Với calibration tổng quát, có thể đưa nhiều ràng buộc hoặc giới hạn trọng số.

Raking cũng cần các tổng biên nhất quán, nhóm có quan sát, kiểm soát trọng số quá lớn và quy trình kiểm tra hội tụ; nó **không biến mẫu tự nguyện thành mẫu xác suất** chỉ vì các biên trông đúng.

## 12. Phương sai, độ bất định và việc báo cáo KPI có trọng số

Một tỷ lệ có trọng số như **31,67%** là một **ước lượng điểm**. Để kết luận nó chính xác tới mức nào, cần thiết kế phương sai tương ứng:

- Với **SRSWOR phân tầng**, phải xét kích thước tầng, kích thước lấy mẫu và điều chỉnh tổng thể hữu hạn khi phù hợp; ước lượng phương sai của trung bình/tổng theo tầng dựa vào độ biến thiên outcome trong từng tầng.
- Với **lấy mẫu cụm/nhiều giai đoạn**, tương quan trong cụm có thể làm phương sai lớn hơn rất nhiều so với SRS có cùng số người.
- Với **hậu phân tầng, raking hoặc điều chỉnh nonresponse**, phương sai phải phản ánh việc dùng trọng số cuối và tính chất của phương pháp hiệu chỉnh, trong phạm vi giả định công cụ hỗ trợ.
- Nếu tỷ lệ được tính từ **dữ liệu sự kiện đầy đủ của tổng thể**, khái niệm sai số do lấy mẫu có thể không áp dụng theo cùng cách, nhưng còn lỗi đo lường, thiếu đối tượng và độ trễ dữ liệu.
- Nếu nguồn là **mẫu tự chọn/tiện lợi**, ngay cả việc tính khoảng tin cậy công thức SRS rất chính xác cũng không khôi phục được xác suất chọn vốn không biết.

Trong hệ thống phân tích khảo sát thực, nên dùng **thư viện chuyên cho complex survey** và khai báo đầy đủ tầng, cụm, trọng số, finite population correction nếu cần hoặc **replicate weights** theo thiết kế. Ở R có hệ sinh thái `survey`; ở Python cần xác minh tính năng hỗ trợ cụ thể của công cụ được lựa chọn. Bài này chỉ dạy **ước lượng điểm và chẩn đoán trọng số**, không tự công bố khoảng tin cậy cho ví dụ.

### Quy tắc truyền thông

Một câu báo cáo phù hợp:

> Trong mẫu xác suất minh họa gồm 160 khách từ tổng thể chuẩn 1.200 người, tỷ lệ khách có ít nhất một booking được xác nhận là **30,00%** nếu không trọng số, **30,83%** khi dùng trọng số thiết kế và **31,67%** sau hậu phân tầng khu vực × độ tuổi. Số **31,67% là ước lượng**, không phải tỷ lệ đã kiểm đếm toàn bộ tổng thể; cần kiểm tra thiết kế chọn mẫu, chất lượng benchmark, sự không phản hồi và phương sai trước khi dùng để ra quyết định.

Không nên viết “sau khi weighted đã chắc chắn 31,67% khách thực sự chuyển đổi”, cũng không nên gọi khác biệt 0,83 pp là “hiệu quả của hậu phân tầng” theo nghĩa nhân quả.

## 13. Liên hệ với phân khúc, thử nghiệm và dự báo

### 13.1. Phân tích phân khúc

Khi so tỷ lệ khách có chuyển đổi giữa Metro/Outer hoặc young/older:

- Cần xác định **mẫu số của từng phân khúc**, không dùng tổng trọng số của toàn bộ cho mọi nhóm.
- Khóa `region × age_group` phải nhất quán và có dữ liệu ở cả phân khúc cần báo.
- Không cộng các tỷ lệ đã có trọng số của từng nhóm để thành tỷ lệ toàn bộ; phải cộng tử số/mẫu số có trọng số.
- Một nhóm có tổng trọng số lớn nhưng chỉ một người **không đủ thông tin cho một kết luận đáng tin về nhóm đó**.

### 13.2. Kiểm định giả thuyết

Nếu so Metro với Outer, mẫu không có cùng xác suất chọn ở hai tầng. Các phép kiểm định đơn giản không xét thiết kế có thể cho độ bất định sai. Cần sử dụng phương sai và/hoặc mô hình phù hợp với thiết kế, đơn vị độc lập và việc hiệu chuẩn. Một tỷ lệ có trọng số cao hơn không tự chứng minh khác biệt thống kê.

### 13.3. Phân tích thử nghiệm

Trong A/B testing, trọng số khảo sát và trọng số ngẫu nhiên hóa không tự động giống nhau. Nếu đối tượng được chọn vào khảo sát khác đối tượng được randomize, cần xác định rõ **đích suy luận**: hiệu ứng trên người tham gia thử nghiệm, người nhận lời khảo sát hay tổng thể khách hàng. Hậu phân tầng không thay thế kiểm tra cân bằng ngẫu nhiên hóa, missingness, tuân thủ can thiệp hoặc điều kiện transportability.

### 13.4. Dự báo và tối ưu hành động

Một ước lượng có trọng số ở thời điểm hiện tại có thể cung cấp thông tin về cơ cấu tổng thể, nhưng dự báo còn yêu cầu dữ liệu theo thời gian, tính ổn định của khung mẫu, xu hướng và rủi ro benchmark bị cũ. Nếu dự báo số khách chuyển đổi, phải phân biệt **tỷ lệ khách có chuyển đổi** với **số booking** và dự báo quy mô tổng thể tương lai; không được lấy `31,67% × số phiên truy cập` rồi gọi là booking nếu đơn vị khác nhau.

## 14. Quy trình kiểm soát chất lượng trước khi bàn giao

Một checklist thực dụng:

- [ ] Xác định **tổng thể đích**, danh sách khung chọn mẫu, phạm vi kỳ, nhóm đủ điều kiện và đơn vị quan sát.
- [ ] Có mô tả **thiết kế chọn mẫu**, xác suất bao hàm hoặc thông tin đủ để tính nó; không tự suy từ mẫu tiện lợi.
- [ ] Kiểm tra khóa duy nhất, số người được chọn, số người phản hồi, đơn vị outcome và trùng người.
- [ ] Trọng số thiết kế dương, hữu hạn; xác suất bao hàm nằm trong `(0,1]`.
- [ ] Tổng trọng số thiết kế và các tổng theo tầng được đối soát với thiết kế khi điều kiện cho phép.
- [ ] Tổng benchmark có **nguồn, kỳ, đơn vị và định nghĩa nhóm** khớp tổng thể đích.
- [ ] Không có ô benchmark dương nhưng số mẫu bằng 0 khi dùng hậu phân tầng trực tiếp.
- [ ] Hệ số `g` và trọng số cuối được tính từ **tổng trọng số cơ sở của ô**, không nhân nhầm nhiều lần.
- [ ] Sau hiệu chuẩn, mỗi ô và tổng toàn bộ khớp benchmark trong dung sai phù hợp.
- [ ] Chẩn đoán phân phối trọng số **theo từng người**, không chỉ theo số hàng của bảng nhóm.
- [ ] Kiểm tra **max, median, max share, n_eff Kish, số người/ô**; các cờ cảnh báo có người phụ trách xử lý.
- [ ] Nếu có capping/trimming, lưu **bản trọng số trước/sau**, mức lệch chuẩn và phân tích độ nhạy.
- [ ] Ước lượng tỷ lệ là **tổng outcome có trọng số chia tổng trọng số**, không lấy trung bình tỷ lệ nhóm không trọng số.
- [ ] Phương sai/khoảng tin cậy phải phù hợp thiết kế; không dùng Kish như khoảng tin cậy tự động.
- [ ] Kết luận mô tả, đối tượng áp dụng, hạn chế do nonresponse/coverage và sai lệch đo lường được ghi rõ.

## 15. Bài tập tự thực hành

**Bài 1 — Xác suất và trọng số thiết kế.** Metro có 800 khách, chọn 80; Outer có 400 khách, chọn 80. Tính `π` và `d` của mỗi khu vực. Tại sao 160 người trong mẫu không có một trọng số thiết kế chung hợp lý bằng `1200/160=7,5`?

**Bài 2 — Ước lượng thiết kế.** Metro có 26/80 khách chuyển đổi, Outer 22/80. Tính tổng khách chuyển đổi ước lượng bằng Horvitz–Thompson và tỷ lệ có trọng số thiết kế. So với tỷ lệ mẫu thô 48/160.

**Bài 3 — Hậu phân tầng.** Với bốn ô Metro young 30/6/N=400, Metro older 50/20/N=400, Outer young 60/12/N=200, Outer older 20/10/N=200, tính `g`, trọng số cuối và tỷ lệ tổng thể theo hậu phân tầng.

**Bài 4 — Đối soát.** Chứng minh tổng trọng số cuối theo bốn ô lần lượt là 400, 400, 200, 200, cộng 1.200. Nếu kết quả chỉ khớp tổng 1.200 nhưng riêng Metro older ra 500, báo cáo có đạt yêu cầu hiệu chuẩn theo ô không?

**Bài 5 — Kish.** Từ bốn ô, tính \(\sum w_i\), \(\sum w_i^2\), `n_eff` trước/sau hậu phân tầng. Vì sao số hiệu dụng không thể thay thế nguyên vẹn số người mẫu khi tính khoảng tin cậy thiết kế phức tạp?

**Bài 6 — Trọng số cực lớn.** Giữ 80 khách Outer nhưng có 79 young và chỉ 1 older, trong khi benchmark Outer older là 200. Trọng số cuối của người Outer older là bao nhiêu, chiếm bao nhiêu % tổng 1.200, và vì sao cần cảnh báo?

**Bài 7 — Capping.** Trong mẫu thưa, cap trọng số cao nhất từ 200 xuống 20. Tổng trọng số sau cap bằng bao nhiêu? Chuẩn hậu phân tầng cho Outer older còn được thỏa không? Có thể gọi kết quả sau cap là “ước lượng đã hiệu chuẩn đầy đủ” mà không làm gì thêm không?

**Bài 8 — Ô rỗng.** Nếu có 200 khách Outer older trong tổng chuẩn nhưng mẫu không có khách thuộc ô này, tại sao không thể đặt `g=200/0`? Đề xuất hai cách xử lý đúng về phương pháp và cách báo giới hạn.

**Bài 9 — Không phản hồi.** Giả sử ở một tình huống khác chỉ một nửa số người được chọn trong một nhóm phản hồi. Có thể dùng nguyên trọng số thiết kế cho các người phản hồi rồi coi đã đại diện đủ không? Cần biết gì trước khi ước lượng hệ số nonresponse?

**Bài 10 — Viết báo cáo.** Trình bày một đoạn ngắn giải thích tại sao tỷ lệ không trọng số 30%, tỷ lệ thiết kế 30,83% và tỷ lệ hậu phân tầng 31,67% khác nhau; nêu ít nhất hai hạn chế trước khi dùng cho quyết định kinh doanh.

### Đáp án tự đối chiếu

1. **Bài 1:** Metro `π=0,1`, `d=10`; Outer `π=0,2`, `d=5`. Một trọng số chung 7,5 bỏ qua chênh xác suất chọn mẫu; không đại diện đúng cơ chế thiết kế của từng tầng.
2. **Bài 2:** Metro \(26\times10=260\); Outer \(22\times5=110\); tổng **370** khách chuyển đổi ước lượng, tỷ lệ **370/1.200≈30,83%**. Không trọng số **48/160=30%**.
3. **Bài 3:** Hệ số `g` là **4/3, 0,8, 2/3, 2**. Trọng số cuối là **13,3333…, 8, 3,3333…, 10**. Số chuyển đổi ước lượng **80+160+40+100=380**, tỷ lệ **31,67%**.
4. **Bài 4:** Tổng theo ô đúng **400, 400, 200, 200**. Nếu Metro older vẫn 500, **không đạt hiệu chuẩn theo ô** dù tổng toàn cục tình cờ bằng 1.200.
5. **Bài 5:** Trọng số thiết kế: \(\sum w=1.200,\ \sum w^2=10.000,\ n_{\mathrm{eff}}=144\). Hậu phân tầng: \(\sum w=1.200,\ \sum w^2=11.200,\ n_{\mathrm{eff}}\approx128,57\). Đây chỉ là **chẩn đoán không đồng đều của trọng số**, không chứa đầy đủ phương sai phân tầng/cụm hoặc điều chỉnh phi phản hồi.
6. **Bài 6:** Một khách Outer older có trọng số **200**, chiếm **200/1.200=16,67%** tổng; cỡ mẫu ô là 1, một kết quả 0/1 có thể làm thay đổi mạnh tỷ lệ nhóm và tổng thể.
7. **Bài 7:** Sau cap, tổng trọng số bằng **1.020**; Outer older chỉ còn **20** thay vì 200. Không đạt chuẩn từng ô; cần quy tắc phương pháp được duyệt, đánh giá bias–variance và có thể tái hiệu chuẩn/định nghĩa lại phạm vi một cách minh bạch.
8. **Bài 8:** Không có outcome để đại diện ô dân số dương; chia cho 0 không định nghĩa. Có thể **gộp ô hợp lý và cập nhật benchmark**, hoặc **thu thập mẫu bổ sung**; mô hình hóa ô thiếu chỉ dùng khi giả định/độ bất định được giải thích.
9. **Bài 9:** Không mặc định. Cần biết số được chọn/số phản hồi theo nhóm liên quan outcome, nguồn nguyên nhân nonresponse, cách ước lượng `ρ` và điều kiện để dùng hệ số điều chỉnh; nếu thiếu dữ liệu phụ, thiên lệch có thể còn.
10. **Bài 10:** Mẫu lấy 80 người Metro và 80 Outer dù tổng thể 800/400; trọng số thiết kế sửa chênh xác suất, hậu phân tầng tiếp tục khớp cơ cấu khu vực × tuổi đã biết. Cần kiểm tra benchmark, missingness/coverage, trọng số cực lớn, thiết kế phương sai và không tự nhận 31,67% là tỷ lệ đã đo trên toàn bộ 1.200 người.

## Ghi nhớ

- **Trọng số thiết kế = nghịch đảo xác suất bao hàm thật**, không phải một hệ số tự chọn để làm mẫu trông cân bằng.
- **Tỷ lệ có trọng số** cần tổng outcome × trọng số chia tổng trọng số, với grain và tử số/mẫu số thống nhất.
- **Hậu phân tầng** nhân trọng số cơ sở với hệ số `N chuẩn/tổng trọng số cơ sở của ô`; chỉ có nghĩa khi benchmark đúng và ô có quan sát.
- **Khớp các tổng dân số không bảo đảm hết thiên lệch** nếu khung mẫu hoặc phản hồi còn sai khác không được giải thích.
- **Trọng số cực lớn có thể làm một người chi phối KPI**: phải kiểm tra phân phối ở cấp cá nhân, max share, số mẫu/ô và Kish `n_eff`.
- **Cap trọng số là một can thiệp phương pháp**, có đánh đổi thiên lệch–phương sai và có thể làm sai chuẩn hiệu chuẩn; không tự sửa trọng số vì outcome bất tiện.
- **Kish `n_eff` không phải khoảng tin cậy**, và ước lượng có trọng số không tự chứng minh hiệu quả của một kênh hay quan hệ nhân quả.

Với chuỗi công việc **“xác định tổng thể → nắm thiết kế chọn mẫu → tính `1/π` → hiệu chuẩn đúng benchmark → kiểm tra trọng số cực lớn → tính KPI và độ bất định theo thiết kế → báo giới hạn”**, người làm DATA_ANALYTICS có thể dùng mẫu để đưa ra khuyến nghị cẩn trọng, có thể kiểm chứng và phù hợp đối tượng muốn suy luận.
