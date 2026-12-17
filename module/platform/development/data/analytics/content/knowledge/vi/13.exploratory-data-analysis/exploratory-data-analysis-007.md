# Phân rã chênh lệch chỉ số theo lượng, tỷ lệ và cơ cấu

Trong **DATA_ANALYTICS**, một câu hỏi kinh doanh thường bắt đầu bằng nhận xét “KPI tăng” hoặc “KPI giảm”. Nhưng **mức chênh lệch cuối cùng không nói rõ phần thay đổi nào xuất phát từ quy mô hoạt động, hiệu quả trong từng nhóm hay cơ cấu của các nhóm**. Nếu bỏ qua phân rã, người phân tích có thể đề xuất tăng ngân sách một kênh chỉ vì tổng chuyển đổi của kênh tăng, trong khi nguyên nhân thực tế là kênh đó được phân bổ thêm nhiều phiên truy cập.

Bài thuộc chương **Khám phá dữ liệu** trình bày một phép **phân rã cộng được** (*additive decomposition*) cho chỉ số số phiên chuyển đổi. Ta mô tả kết quả qua ba yếu tố:

- **Lượng (volume):** tổng số phiên đủ điều kiện.
- **Tỷ lệ (rate):** xác suất chuyển đổi quan sát được trong từng nhóm, đo bằng số phiên chuyển đổi / số phiên của nhóm.
- **Cơ cấu (mix):** tỷ trọng các phiên thuộc từng nhóm, ví dụ kênh organic và paid.

Sau khi hiểu phép phân rã, người học có thể áp dụng tư duy tương tự cho chỉ số kinh doanh khác và dùng Python hoặc R để khám phá dữ liệu, xây giả thuyết, thiết kế kiểm định/thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị **có căn cứ nhưng không vượt quá dữ liệu**.

**Lưu ý:** tất cả số liệu, kênh, ngày và tình huống dưới đây đều là **dữ liệu giả định để học**; không phải số liệu nội bộ hoặc kết quả đo lường của sản phẩm thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **chênh lệch tuyệt đối**, **thay đổi tương đối** và **điểm phần trăm** của KPI.
2. Đặt đúng **grain**, tử số, mẫu số, cửa sổ thời gian và phân khúc trước khi phân rã.
3. Biểu diễn số chuyển đổi bằng **tổng lượng × cơ cấu × tỷ lệ theo nhóm**.
4. Tính đóng góp của lượng, cơ cấu và tỷ lệ **đúng bằng tổng chênh lệch**, không để sót phần giao thoa.
5. Lý giải vì sao **thứ tự thay đổi các yếu tố** ảnh hưởng kết quả phân bổ đóng góp, dù tổng không đổi.
6. Phân biệt đóng góp theo **từng nhóm quan sát** với đóng góp theo **ba yếu tố**.
7. Viết mã pandas tái lập được, kèm kiểm tra chất lượng, đối soát tổng và bài kiểm tra độ nhạy.
8. Diễn giải các đóng góp như **mô tả phản thực tế theo công thức**, không tự nhận là tác động nhân quả.

## 2. Câu hỏi kinh doanh và định nghĩa KPI

Giả sử nhóm phân tích quan sát hai giai đoạn giả định, mỗi giai đoạn dài bảy ngày:

- **T0:** 01–07/11/2026.
- **T1:** 08–14/11/2026.

Các phiên truy cập đủ điều kiện được gắn với **một và chỉ một** kênh: `organic` hoặc `paid`. Một phiên được tính là chuyển đổi nếu có **ít nhất một đặt thuê được xác nhận trong cùng phiên**; dù có nhiều đặt thuê, phiên đó chỉ đóng góp **1** vào tử số. Dữ liệu dùng **ngày nghiệp vụ đã quy đổi theo cùng múi giờ và quy tắc chốt**, không phải các timestamp chưa chuẩn hóa.

**Câu hỏi:** từ T0 sang T1, tổng số phiên có chuyển đổi tăng bao nhiêu, và phần thay đổi nào liên quan tới **tổng lượt truy cập**, **thay đổi tỷ trọng kênh**, **thay đổi tỷ lệ chuyển đổi trong mỗi kênh**?

| Giai đoạn | Kênh | Số phiên `n` | Phiên chuyển đổi `c` | Tỷ lệ `r = c/n` |
| --- | --- | ---: | ---: | ---: |
| T0 | organic | 600 | 120 | 20,00% |
| T0 | paid | 400 | 40 | 10,00% |
| **T0 — tổng** | | **1.000** | **160** | **16,00%** |
| T1 | organic | 480 | 120 | 25,00% |
| T1 | paid | 720 | 90 | 12,50% |
| **T1 — tổng** | | **1.200** | **210** | **17,50%** |

Trong bộ dữ liệu giả định này, mọi tổ hợp T0/T1 × organic/paid đều có số phiên dương; hai kênh tạo thành **toàn bộ** tập phiên đủ điều kiện. Đây là điều kiện thuận lợi giúp công thức phân rã chính được xác định đầy đủ. Với kênh mới hoặc kênh không có phiên ở một kỳ, cần cách xử lý khác ở phần giới hạn.

### 2.1. Ba cách nói về sự thay đổi

Ta có:

\[
\Delta C=210-160=+50\text{ phiên chuyển đổi}.
\]

Đây là **chênh lệch tuyệt đối**, với đơn vị là *phiên chuyển đổi*.

Tăng tương đối số phiên chuyển đổi:

\[
\frac{210-160}{160}\times100\%
=31{,}25\%.
\]

Tỷ lệ chuyển đổi gộp tăng từ 16,00% lên 17,50%, tức **+1,50 điểm phần trăm (pp)**. Nếu viết mức tăng tương đối của *tỷ lệ* thì là \(1{,}5/16=9{,}375\%\); **+1,5 pp khác +1,5%**.

Tổng số phiên tăng từ 1.000 lên 1.200: **+200 phiên**, tương ứng **+20%**. Số chuyển đổi tăng tới 31,25% cho thấy ngoài lượng còn có các thay đổi khác, nhưng chưa thể biết đóng góp của từng yếu tố chỉ qua hai tỷ lệ tổng.

### 2.2. Khóa và grain phải được xác nhận trước

| Thành phần | Quy ước trong bài | Bẫy thường gặp |
| --- | --- | --- |
| Một quan sát ở nguồn chi tiết | Một `session_id` duy nhất trong mỗi kỳ | Đếm nhiều sự kiện/click như nhiều phiên |
| Kênh | Một phiên thuộc đúng một kênh ở cùng kỳ | Một phiên được gán đồng thời organic và paid |
| Tử số | Phiên có ít nhất một booking confirmed **trong cùng phiên** | Đếm số booking, không phải số phiên chuyển đổi |
| Mẫu số | Tất cả phiên đủ điều kiện cùng phạm vi | Chỉ lấy phiên đã mua, làm tỷ lệ thành 100% |
| Thời điểm | Hai kỳ cùng độ dài, cùng timezone và quy tắc trưởng thành dữ liệu | Một kỳ đã chốt, kỳ kia còn thiếu dữ liệu tới muộn |
| Phân khúc | Hai kênh ổn định qua hai kỳ | Kênh đổi tên, mapping thay đổi hoặc xuất hiện nhóm mới |
| Đơn vị đo | Phiên và phiên chuyển đổi | Lấy tiền/đơn cùng mô hình khi chưa thêm yếu tố giá trị |

Nếu có bảng raw, phải chuẩn hóa và kiểm tra những quy ước trên trước khi tổng hợp thành bốn dòng của ví dụ. Đặc biệt, một JOIN nhiều-nhiều giữa phiên và booking có thể làm **nhân tử số hoặc mẫu số** dù công thức phân rã sau đó hoàn toàn chính xác.

## 3. Công thức gốc: chỉ số = lượng × tỷ lệ có trọng số cơ cấu

Với kỳ \(t\) và nhóm \(i\), đặt:

- \(n_{t,i}\): số phiên thuộc nhóm \(i\).
- \(c_{t,i}\): số phiên chuyển đổi thuộc nhóm \(i\).
- \(N_t=\sum_i n_{t,i}\): tổng lượng phiên của kỳ.
- \(w_{t,i}=n_{t,i}/N_t\): **tỷ trọng phiên** của nhóm, với \(\sum_i w_{t,i}=1\).
- \(r_{t,i}=c_{t,i}/n_{t,i}\): **tỷ lệ chuyển đổi của nhóm** khi \(n_{t,i}>0\).
- \(C_t=\sum_i c_{t,i}\): tổng phiên chuyển đổi.
- \(R_t=C_t/N_t\): tỷ lệ chuyển đổi gộp.

Vì \(c_{t,i}=n_{t,i}r_{t,i}=N_tw_{t,i}r_{t,i}\), suy ra:

\[
\boxed{
C_t=N_t\sum_i w_{t,i}r_{t,i}
=N_tR_t
}
\]

và:

\[
R_t=\sum_i w_{t,i}r_{t,i}.
\]

**Đây là lý do cơ cấu quan trọng:** tỷ lệ gộp không phải trung bình đơn giản của tỷ lệ hai kênh, mà là **trung bình có trọng số theo số phiên**. Nếu tỷ trọng kênh thay đổi, tỷ lệ gộp có thể thay đổi dù tỷ lệ trong từng kênh giữ nguyên.

### 3.1. Bảng lượng — cơ cấu — tỷ lệ

| Giai đoạn | Tổng phiên `N` | Tỷ trọng organic | Tỷ trọng paid | Tỷ lệ organic | Tỷ lệ paid | Tỷ lệ gộp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| T0 | 1.000 | 60% | 40% | 20% | 10% | 16,00% |
| T1 | 1.200 | 40% | 60% | 25% | 12,5% | 17,50% |

Kiểm tra T0:

\[
1000\times(0{,}6\times0{,}20+0{,}4\times0{,}10)
=1000\times0{,}16=160.
\]

Kiểm tra T1:

\[
1200\times(0{,}4\times0{,}25+0{,}6\times0{,}125)
=1200\times0{,}175=210.
\]

**Cả ba chiều đều đổi:** tổng lượng tăng, tỷ trọng chuyển nhiều hơn sang paid, còn tỷ lệ trong cả hai kênh đều cải thiện. Chỉ dùng \(\Delta C=50\) chưa nói được mỗi yếu tố có đóng góp như thế nào.

## 4. Phân rã cộng được theo thứ tự lượng → cơ cấu → tỷ lệ

Có nhiều cách phân bổ phần tương tác giữa các yếu tố. Để có kết quả **dễ giải thích và đúng bằng chênh lệch quan sát**, bài dùng **một thứ tự phản thực tế cố định**:

1. Từ T0, **chỉ đổi lượng** từ \(N_0\) sang \(N_1\); giữ cơ cấu và tỷ lệ T0.
2. Tiếp đó, **đổi cơ cấu** từ \(w_0\) sang \(w_1\); giữ lượng T1 và tỷ lệ T0.
3. Cuối cùng, **đổi tỷ lệ trong từng nhóm** từ \(r_0\) sang \(r_1\); giữ lượng và cơ cấu T1.

Đây là phương pháp **sequential decomposition** hay **bridge decomposition**. Mỗi bước đo chênh giữa hai **kịch bản có công thức cụ thể**, không phải một khẳng định nguyên nhân hành vi thực.

### 4.1. Bước 0 — Mức gốc

\[
C_0=N_0\sum_i w_{0,i}r_{0,i}
=1000\times0{,}16=160.
\]

### 4.2. Bước 1 — Tác động lượng

Giữ cơ cấu/tỷ lệ T0, thay lượng T0 bằng T1:

\[
C_{\text{volume}}
=N_1\sum_i w_{0,i}r_{0,i}
=1200\times0{,}16=192.
\]

Đóng góp lượng:

\[
E_{\text{volume}}
=(N_1-N_0)\sum_i w_{0,i}r_{0,i}
=192-160=\boxed{+32}.
\]

**Diễn giải:** nếu lượng phiên tăng thêm 200 nhưng cơ cấu và tỷ lệ chuyển đổi giống T0, mô hình dự kiến thêm **32 phiên chuyển đổi**.

### 4.3. Bước 2 — Tác động cơ cấu

Giữ \(N_1\), tỷ lệ từng kênh ở T0, nhưng chuyển sang tỷ trọng kênh T1:

\[
C_{\text{mix}}
=N_1\sum_i w_{1,i}r_{0,i}
=1200\times(0{,}4\times0{,}20+0{,}6\times0{,}10)
=168.
\]

Đóng góp cơ cấu:

\[
E_{\text{mix}}
=N_1\sum_i(w_{1,i}-w_{0,i})r_{0,i}
=168-192=\boxed{-24}.
\]

**Diễn giải:** ở tỷ lệ T0, organic có tỷ lệ cao hơn paid. Việc tỷ trọng paid tăng từ 40% lên 60% làm **giảm 24 chuyển đổi** so với kịch bản chỉ tăng lượng. Đây là **hiệu ứng cơ cấu theo công thức**, không phải bằng chứng paid “gây ra” 24 chuyển đổi bị mất.

### 4.4. Bước 3 — Tác động tỷ lệ trong từng kênh

Giữ \(N_1\), cơ cấu T1, rồi cập nhật tỷ lệ từng kênh sang T1:

\[
C_1=N_1\sum_iw_{1,i}r_{1,i}
=1200\times0{,}175=210.
\]

Đóng góp tỷ lệ:

\[
E_{\text{rate}}
=N_1\sum_iw_{1,i}(r_{1,i}-r_{0,i})
=210-168=\boxed{+42}.
\]

**Diễn giải:** khi đã tính ở lượng và cơ cấu T1, việc tỷ lệ organic tăng từ 20% lên 25%, paid tăng từ 10% lên 12,5% mang lại **42 phiên chuyển đổi bổ sung trong phép phân rã**.

### 4.5. Đối soát: ba phần cộng đúng chênh lệch

\[
\underbrace{\Delta C}_{210-160=+50}
=\underbrace{E_{\text{volume}}}_{+32}
+\underbrace{E_{\text{mix}}}_{-24}
+\underbrace{E_{\text{rate}}}_{+42}
=\boxed{+50}.
\]

| Mốc | Các yếu tố đang dùng | Số phiên chuyển đổi mô hình | Thay đổi so với mốc trước |
| --- | --- | ---: | ---: |
| T0 thực tế | \(N_0,w_0,r_0\) | **160** | — |
| Chỉ đổi lượng | \(N_1,w_0,r_0\) | **192** | **+32** |
| Đổi thêm cơ cấu | \(N_1,w_1,r_0\) | **168** | **−24** |
| Đổi thêm tỷ lệ | \(N_1,w_1,r_1\) | **210** | **+42** |
| **T1 thực tế** | \(N_1,w_1,r_1\) | **210** | **Tổng +50** |

Hình dung như biểu đồ waterfall dạng văn bản:

~~~text
T0:                 160
   + lượng:          32  -> 192
   - cơ cấu:         24  -> 168
   + tỷ lệ:          42  -> 210
T1:                 210

Tổng biến động: +32 - 24 + 42 = +50 phiên chuyển đổi.
~~~

**Quy tắc quan trọng:** nếu ba đóng góp không cộng ra đúng +50 trong ví dụ, phải kiểm tra dữ liệu, công thức, thứ tự phân rã, quy tắc làm tròn và tập nhóm. Không tự tạo một dòng “residual” mà không giải thích nguồn gốc.

## 5. Phân rã theo từng kênh, không chỉ tổng toàn bộ

Ba yếu tố trên cũng có thể tính **riêng cho mỗi kênh** bằng cùng thứ tự:

\[
E_{\text{volume},i}
=(N_1-N_0)w_{0,i}r_{0,i},
\]

\[
E_{\text{mix},i}
=N_1(w_{1,i}-w_{0,i})r_{0,i},
\]

\[
E_{\text{rate},i}
=N_1w_{1,i}(r_{1,i}-r_{0,i}).
\]

Tính số học:

| Kênh | Đóng góp lượng | Đóng góp cơ cấu | Đóng góp tỷ lệ | Tổng chênh chuyển đổi thực |
| --- | ---: | ---: | ---: | ---: |
| Organic | +24 | −48 | +24 | **0** |
| Paid | +8 | +24 | +18 | **+50** |
| **Tổng** | **+32** | **−24** | **+42** | **+50** |

Đối soát theo kênh:

- **Organic:** từ 120 phiên chuyển đổi ở T0 đến 120 ở T1, chênh 0. Nhưng **không phải mọi yếu tố đều đứng yên**: lượng tổng tăng đóng góp +24 theo cơ cấu gốc; tỷ trọng organic giảm gây −48; tỷ lệ organic tăng bù lại +24.
- **Paid:** từ 40 lên 90, chênh +50. Phần phân rã gồm +8 do lượng tổng, +24 do tăng tỷ trọng paid, +18 do cải thiện tỷ lệ trong paid.

**Hai cách nhìn không mâu thuẫn:** tổng biến động theo nhóm organic + paid là 0 + 50 = 50; tổng theo ba yếu tố cũng là 32 − 24 + 42 = 50. Bảng này trả lời đồng thời “thay đổi nằm ở nhóm nào?” và “trong công thức lượng–cơ cấu–tỷ lệ, từng cơ chế toán học đóng góp bao nhiêu?”.

### Không trộn phương pháp hai nhân tố và ba nhân tố

Nếu nhìn **riêng một kênh** và viết số chuyển đổi là `n_i × r_i`, có thể dùng phân rã **hai nhân tố** cho biến động trong kênh. Ví dụ organic có lượng riêng giảm 600 → 480, tỷ lệ tăng 20% → 25%; paid có lượng riêng tăng 400 → 720, tỷ lệ tăng 10% → 12,5%. Đóng góp “lượng riêng của paid” trong mô hình hai nhân tố **khác** “lượng tổng của cả nền tảng” trong mô hình ba nhân tố.

Điều này không sai: đó là hai **câu hỏi và hai hệ quy chiếu** khác nhau. Không lấy kết quả “volume theo từng kênh” của mô hình hai nhân tố ghép với “mix” của mô hình ba nhân tố rồi đòi tổng bằng 50.

## 6. Tỷ lệ chuyển đổi gộp: phân rã chỉ còn cơ cấu và tỷ lệ

Khi KPI cần phân rã là **tỷ lệ chuyển đổi gộp** \(R_t=C_t/N_t\), tổng lượng \(N\) không còn là một nhân tố nhân ngoài. Ta có:

\[
R_t=\sum_iw_{t,i}r_{t,i}.
\]

Theo cùng thứ tự **cơ cấu rồi tỷ lệ**, giữa hai giai đoạn:

\[
\Delta R
=\sum_i(w_{1,i}-w_{0,i})r_{0,i}
+\sum_iw_{1,i}(r_{1,i}-r_{0,i}).
\]

- Tác động cơ cấu lên tỷ lệ: \(0{,}14-0{,}16=-0{,}02\), tức **−2,00 điểm phần trăm**.
- Tác động tỷ lệ trong nhóm: \(0{,}175-0{,}14=+0{,}035\), tức **+3,50 điểm phần trăm**.
- Tổng: **+1,50 điểm phần trăm**.

| Mốc tỷ lệ | CVR gộp | Chênh so với mốc trước |
| --- | ---: | ---: |
| T0, cơ cấu T0, tỷ lệ T0 | 16,00% | — |
| Cơ cấu T1, tỷ lệ T0 | 14,00% | **−2,00 pp** |
| Cơ cấu T1, tỷ lệ T1 | 17,50% | **+3,50 pp** |
| **Tổng T1 − T0** | | **+1,50 pp** |

Không đưa thêm đóng góp lượng **+32 phiên** vào một bảng phân rã **điểm phần trăm**. Hai bảng đang đo **hai chỉ số khác nhau** (số phiên chuyển đổi và tỷ lệ chuyển đổi). Phải luôn ghi rõ đơn vị mỗi đóng góp.

### Liên hệ nghịch lý Simpson

Nếu tỷ lệ từng kênh **không đổi** mà cơ cấu chuyển mạnh sang kênh có tỷ lệ thấp hơn, tỷ lệ gộp vẫn có thể giảm. Ngược lại, tỷ lệ gộp có thể tăng chỉ nhờ chuyển cơ cấu sang nhóm tỷ lệ cao dù **không kênh nào cải thiện**. Đây là lý do khi khám phá dữ liệu không nên nhìn một tỷ lệ gộp mà bỏ qua phân khúc và trọng số mẫu số.

Trong ví dụ hiện tại, tỷ lệ **cả organic và paid đều tăng**, nhưng mix chuyển sang paid khiến một phần cải thiện bị bù trừ; kết quả gộp tăng chỉ 1,5 pp.

## 7. Thực hành Python/pandas: dữ liệu nhỏ, mã có đối soát

Ví dụ sau tạo bảng tổng hợp trực tiếp trong notebook, không cần dữ liệu ngoài. Mã có thể chạy tuần tự với Python, pandas và NumPy. Đây là **mã hướng dẫn**; bước tạo tài liệu không chạy notebook hoặc quy trình Content QA chuyên môn.

### Ô 1 — Dựng bảng và kiểm tra hợp đồng dữ liệu

~~~python
import numpy as np
import pandas as pd

df = pd.DataFrame(
    [
        ("T0", "organic", 600, 120),
        ("T0", "paid",    400,  40),
        ("T1", "organic", 480, 120),
        ("T1", "paid",    720,  90),
    ],
    columns=["period", "channel", "sessions", "conversions"],
)

periods = ["T0", "T1"]
channels = ["organic", "paid"]

assert df.shape == (4, 4)
assert not df[["period", "channel"]].duplicated().any()
assert df["period"].isin(periods).all()
assert df["channel"].isin(channels).all()
assert not df.isna().any().any()

assert (df["sessions"] > 0).all()
assert (df["conversions"] >= 0).all()
assert (df["conversions"] <= df["sessions"]).all()

# Hai kỳ phải có cùng tập phân khúc và mỗi khóa xuất hiện một lần.
assert set(map(tuple, df[["period", "channel"]].to_numpy())) == {
    ("T0", "organic"), ("T0", "paid"),
    ("T1", "organic"), ("T1", "paid"),
}

df["rate"] = df["conversions"] / df["sessions"]

print(df.to_string(index=False))
~~~

**Kết quả mong đợi:** bốn tổ hợp kỳ × kênh, tỷ lệ tương ứng 0,20; 0,10; 0,25; 0,125. Kiểm tra điều kiện **số chuyển đổi không lớn hơn số phiên** chỉ có ý nghĩa khi định nghĩa chuyển đổi là **cờ trên phiên**; nếu đang đếm **số booking** thì một phiên có thể có nhiều booking và hợp đồng dữ liệu phải khác.

### Ô 2 — Tổng hợp theo kỳ, tỷ lệ gộp

~~~python
period_summary = (
    df.groupby("period", as_index=False)
    .agg(
        sessions=("sessions", "sum"),
        conversions=("conversions", "sum"),
    )
    .assign(
        cvr=lambda x: x["conversions"] / x["sessions"]
    )
    .set_index("period")
    .reindex(periods)
)

print(period_summary)

assert period_summary.loc["T0", "sessions"] == 1_000
assert period_summary.loc["T1", "sessions"] == 1_200
assert period_summary.loc["T0", "conversions"] == 160
assert period_summary.loc["T1", "conversions"] == 210

np.testing.assert_allclose(
    period_summary["cvr"].to_numpy(), [0.16, 0.175]
)
~~~

### Ô 3 — Tạo N, w, r với trục kênh cố định

~~~python
base = (
    df.loc[df["period"].eq("T0")]
    .set_index("channel")
    .reindex(channels)
)
current = (
    df.loc[df["period"].eq("T1")]
    .set_index("channel")
    .reindex(channels)
)

assert not base[["sessions", "conversions"]].isna().any().any()
assert not current[["sessions", "conversions"]].isna().any().any()

N0 = float(base["sessions"].sum())
N1 = float(current["sessions"].sum())

w0 = base["sessions"] / N0
w1 = current["sessions"] / N1

r0 = base["conversions"] / base["sessions"]
r1 = current["conversions"] / current["sessions"]

R0 = float((w0 * r0).sum())
R1 = float((w1 * r1).sum())

C0 = float(base["conversions"].sum())
C1 = float(current["conversions"].sum())

assert list(w0.index) == channels
assert list(w1.index) == channels
assert np.isclose(w0.sum(), 1.0)
assert np.isclose(w1.sum(), 1.0)
assert np.isclose(N0 * R0, C0)
assert np.isclose(N1 * R1, C1)

np.testing.assert_allclose(w0.to_numpy(), [0.6, 0.4])
np.testing.assert_allclose(w1.to_numpy(), [0.4, 0.6])
np.testing.assert_allclose(r0.to_numpy(), [0.2, 0.1])
np.testing.assert_allclose(r1.to_numpy(), [0.25, 0.125])
~~~

**Lưu ý về pandas:** Series cộng/nhân được **căn theo nhãn index**, không phải mặc nhiên theo vị trí. Dùng `reindex(channels)` và kiểm tra khóa giúp tránh gán sai tỷ lệ organic cho trọng số paid. Nếu đổi tên kênh ở T1 mà không chuẩn hóa, phép toán Series có thể tạo `NaN`; phải báo phạm vi lệch, không tự `fillna(0)`.

### Ô 4 — Công thức chính: ba hiệu ứng cộng đúng +50

~~~python
volume_effect = (N1 - N0) * R0
mix_effect = N1 * float(((w1 - w0) * r0).sum())
rate_effect = N1 * float((w1 * (r1 - r0)).sum())

observed_change = C1 - C0
reconstructed_change = (
    volume_effect + mix_effect + rate_effect
)

assert np.isclose(volume_effect, 32.0)
assert np.isclose(mix_effect, -24.0)
assert np.isclose(rate_effect, 42.0)
assert np.isclose(observed_change, 50.0)
assert np.isclose(reconstructed_change, observed_change)

effects = pd.DataFrame(
    {
        "effect": ["volume", "mix", "rate", "total_change"],
        "contribution_conversions": [
            volume_effect,
            mix_effect,
            rate_effect,
            observed_change,
        ],
    }
)

print(effects.to_string(index=False))
~~~

Đầu ra kỳ vọng:

~~~text
      effect  contribution_conversions
      volume                      32.0
         mix                     -24.0
        rate                      42.0
total_change                      50.0
~~~

Dùng `np.isclose` khi đối soát số thực vì các tỷ lệ 0,1 hoặc 0,125 có thể được biểu diễn bằng số thực nhị phân với sai số nhỏ. Trong dữ liệu lớn, vẫn cần quy định **mức chấp nhận sai số theo đơn vị KPI** và tránh làm tròn trước bước kiểm thử.

### Ô 5 — Kiểm chứng ba mốc phản thực tế

~~~python
def expected_conversions(total_sessions, weights, rates):
    assert np.isclose(weights.sum(), 1.0)
    return total_sessions * float((weights * rates).sum())

bridge = pd.DataFrame(
    {
        "stage": [
            "T0",
            "volume_changed",
            "mix_changed",
            "rate_changed_T1",
        ],
        "expected_conversions": [
            expected_conversions(N0, w0, r0),
            expected_conversions(N1, w0, r0),
            expected_conversions(N1, w1, r0),
            expected_conversions(N1, w1, r1),
        ],
    }
)

np.testing.assert_allclose(
    bridge["expected_conversions"].to_numpy(),
    [160.0, 192.0, 168.0, 210.0],
)

bridge["increment"] = (
    bridge["expected_conversions"].diff()
)
print(bridge.to_string(index=False))

assert np.isclose(
    bridge["increment"].iloc[1:].sum(), C1 - C0
)
~~~

**Điểm quan trọng:** các mốc 192 và 168 là **giá trị của công thức khi giữ/thay các yếu tố**, không phải số phiên chuyển đổi thực sự đã quan sát ở một ngày hay một nhóm riêng. Không đem các số ấy đặt tên là “doanh thu tăng thêm do chiến dịch” hoặc “hiệu quả marketing chứng minh được”.

### Ô 6 — Phân rã mỗi kênh và đối soát hai chiều

~~~python
channel_effects = pd.DataFrame(
    {
        "volume_effect": (N1 - N0) * w0 * r0,
        "mix_effect": N1 * (w1 - w0) * r0,
        "rate_effect": N1 * w1 * (r1 - r0),
        "observed_change": (
            current["conversions"] - base["conversions"]
        ),
    },
    index=channels,
)
channel_effects.index.name = "channel"

channel_effects["reconstructed_change"] = (
    channel_effects["volume_effect"]
    + channel_effects["mix_effect"]
    + channel_effects["rate_effect"]
)

print(channel_effects)

np.testing.assert_allclose(
    channel_effects[
        [
            "volume_effect", "mix_effect",
            "rate_effect", "observed_change"
        ]
    ].to_numpy(),
    [
        [24.0, -48.0, 24.0, 0.0],
        [ 8.0,  24.0, 18.0, 50.0],
    ]
)

np.testing.assert_allclose(
    channel_effects["reconstructed_change"],
    channel_effects["observed_change"]
)
assert np.isclose(
    channel_effects["observed_change"].sum(), 50.0
)
assert np.isclose(
    channel_effects["volume_effect"].sum(), volume_effect
)
assert np.isclose(
    channel_effects["mix_effect"].sum(), mix_effect
)
assert np.isclose(
    channel_effects["rate_effect"].sum(), rate_effect
)
~~~

**Hai lớp kiểm thử:** tổng theo **hàng** (ba hiệu ứng của một kênh = chênh kênh đó) và tổng theo **cột** (hai kênh = hiệu ứng toàn bộ). Một phép kiểm thử chỉ đối soát tổng chung có thể bỏ qua việc gán nhầm đóng góp organic/paid, nên cần cả hai.

### Ô 7 — Phân rã tỷ lệ gộp theo điểm phần trăm

~~~python
mix_effect_rate_pp = (
    100 * float(((w1 - w0) * r0).sum())
)
within_effect_rate_pp = (
    100 * float((w1 * (r1 - r0)).sum())
)
observed_change_pp = 100 * (R1 - R0)

print(f"Mix (pp): {mix_effect_rate_pp:+.2f}")
print(f"Within-rate (pp): {within_effect_rate_pp:+.2f}")
print(f"CVR total change (pp): {observed_change_pp:+.2f}")

assert np.isclose(mix_effect_rate_pp, -2.0)
assert np.isclose(within_effect_rate_pp, 3.5)
assert np.isclose(observed_change_pp, 1.5)
assert np.isclose(
    mix_effect_rate_pp + within_effect_rate_pp,
    observed_change_pp,
)
~~~

Không so sánh trực tiếp `volume_effect=32` với `mix_effect_rate_pp=-2.0` rồi tính tỷ trọng của một tổng; một số có **đơn vị chuyển đổi**, một số có **đơn vị điểm phần trăm**.

## 8. Thứ tự phân rã tạo ra phân bổ khác nhau

Vì \(C=N\sum wr\) chứa các tích giữa yếu tố, “đóng góp lượng”, “đóng góp cơ cấu” và “đóng góp tỷ lệ” **không duy nhất nếu không chốt phương pháp**. Việc đổi lượng trước hay đổi tỷ lệ trước quyết định cách phân bổ **phần tương tác**.

Thử một thứ tự khác: **tỷ lệ → cơ cấu → lượng**:

1. T0: \(1000\times0{,}16=160\).
2. Chỉ đổi tỷ lệ sang T1 ở cơ cấu/lượng T0: \(1000\times0{,}20=200\), **+40**.
3. Đổi thêm cơ cấu sang T1 ở lượng T0: \(1000\times0{,}175=175\), **−25**.
4. Đổi lượng sang T1: \(1200\times0{,}175=210\), **+35**.

Kết quả: **+40 − 25 + 35 = +50**. So với thứ tự ban đầu, ba phần khác nhau:

| Thành phần | Lượng → Cơ cấu → Tỷ lệ | Tỷ lệ → Cơ cấu → Lượng |
| --- | ---: | ---: |
| Lượng | +32 | +35 |
| Cơ cấu | −24 | −25 |
| Tỷ lệ | +42 | +40 |
| **Tổng** | **+50** | **+50** |

Hai cách đều đúng **theo thứ tự đã công bố**, không cách nào tự động là tác động nhân quả “thật”. Nếu so kết quả giữa các báo cáo, bắt buộc giữ thống nhất thứ tự phương pháp hoặc ghi rõ khác biệt.

### Ô 8 — Đối chiếu thứ tự ngược

~~~python
# 1. Đổi tỷ lệ trước, giữ N0 và w0.
rate_first = N0 * float((w0 * (r1 - r0)).sum())

# 2. Đổi cơ cấu tiếp theo, dùng tỷ lệ mới và lượng N0.
mix_second = N0 * float(((w1 - w0) * r1).sum())

# 3. Đổi lượng sau cùng, dùng cơ cấu/tỷ lệ T1.
volume_last = (N1 - N0) * R1

np.testing.assert_allclose(
    [rate_first, mix_second, volume_last],
    [40.0, -25.0, 35.0]
)
assert np.isclose(
    rate_first + mix_second + volume_last, 50.0
)
~~~

### Có thể giảm lệ thuộc thứ tự bằng trung bình các đường đi

Với ba yếu tố \(N,w,r\), có **3! = 6** thứ tự thay đổi. Phương pháp **Shapley decomposition** có thể lấy trung bình đóng góp biên của từng yếu tố qua sáu thứ tự. Đây là phương pháp **phân bổ tương tác đối xứng**, không phải chứng minh tác động nhân quả. Với dữ liệu ví dụ, kết quả xấp xỉ:

- Lượng: **+33,67** phiên chuyển đổi.
- Cơ cấu: **−24,83** phiên chuyển đổi.
- Tỷ lệ: **+41,17** phiên chuyển đổi.
- Tổng: **+50,00** phiên chuyển đổi.

Nếu tổ chức dùng Shapley hoặc phương pháp chia phần tương tác khác, cần ghi rõ phiên bản công thức, nhóm và phạm vi. **Không trộn các đóng góp của hai phương pháp** trong cùng bảng waterfall.

### Ô 9 — Phương pháp Shapley đơn giản để đối chiếu

~~~python
from itertools import permutations

factor_names = ("N", "w", "r")
base_state = {"N": N0, "w": w0, "r": r0}
target_state = {"N": N1, "w": w1, "r": r1}

def score(state):
    return state["N"] * float((state["w"] * state["r"]).sum())

shapley = {name: 0.0 for name in factor_names}
all_orders = list(permutations(factor_names))

for order in all_orders:
    state = base_state.copy()
    prev_score = score(state)
    for factor in order:
        state = state.copy()
        state[factor] = target_state[factor]
        next_score = score(state)
        shapley[factor] += (
            next_score - prev_score
        ) / len(all_orders)
        prev_score = next_score

print(shapley)

np.testing.assert_allclose(
    [shapley["N"], shapley["w"], shapley["r"]],
    [33.6666666667, -24.8333333333, 41.1666666667],
    atol=1e-8,
)
assert np.isclose(sum(shapley.values()), C1 - C0)
~~~

Trong kiểm thử, dung sai `atol=1e-8` dùng cho **sai số biểu diễn số thực**, không có nghĩa số chuyển đổi trong đời thực có phần lẻ. Hiệu ứng phân bổ là **giá trị kỳ vọng/phản thực tế của công thức**, nên các đóng góp trung gian hoàn toàn có thể là số thập phân, dù quan sát chuyển đổi nguyên.

## 9. Cách chọn phương pháp cho từng loại KPI

Không phải mọi KPI đều có cấu trúc giống số phiên chuyển đổi.

| KPI cần giải thích | Công thức hữu ích | Yếu tố cần kiểm tra |
| --- | --- | --- |
| Số phiên chuyển đổi | \(C=N\sum_iw_ir_i\) | Tổng phiên, tỷ trọng kênh, CVR theo kênh |
| Tỷ lệ chuyển đổi gộp | \(R=\sum_iw_ir_i\) | Tỷ trọng phiên và CVR theo kênh; không có hiệu ứng lượng riêng |
| Số booking hoàn thành | Booking đủ điều kiện × tỷ lệ hoàn thành | Mẫu số booking, định nghĩa hoàn thành, nhóm booking |
| Tổng giá trị booking | Số booking × giá trị trung bình/booking | Lượng booking và AOV; nếu muốn cơ cấu cần chia nhóm |
| Tổng giá trị booking theo phân khúc | \(V=B\sum_iw_i\text{AOV}_i\) | Tổng booking, tỷ trọng booking, AOV theo nhóm |
| Doanh thu theo phễu | Phiên × CVR × giá trị/booking (với giả định rõ) | Cần tách thêm yếu tố ticket size, hoàn/hủy và tiền tệ |
| Chi phí | Lượng sử dụng × đơn giá, có thể theo nhóm | Kỳ ghi nhận, phân loại chi phí, đơn vị |

Nếu chuyển sang doanh thu/tổng giá trị có **nhiều yếu tố**, công thức ba nhân tố ở bài chỉ còn phù hợp sau khi chốt rõ **đại lượng theo nhóm** đang được dùng. Không tự dùng “CVR × sessions” làm doanh thu. Tương tự, nếu một phiên sinh **nhiều booking**, phải thêm yếu tố “booking/phiên chuyển đổi” hoặc định nghĩa lại tử số.

**Lưu ý về mix:** tỷ trọng phải tính trên **cùng mẫu số** với phép tổng. Ví dụ, trong phép phân rã chuyển đổi theo kênh, `w_i` là **tỷ trọng phiên**, không phải tỷ trọng booking hay tỷ trọng doanh thu. Chọn nhầm trọng số có thể khiến công thức không đối soát được với tổng quan sát.

## 10. Chất lượng dữ liệu và điều kiện để phân rã có nghĩa

Phân rã số học có thể được viết chính xác trên **dữ liệu sai**. Trước khi so sánh T0/T1, kiểm tra:

### 10.1. Khớp phạm vi và quy tắc đo

- **Cùng kỳ so sánh:** hai giai đoạn cùng độ dài hoặc có điều chỉnh theo số ngày/chu kỳ phù hợp; so T0 7 ngày với T1 3 ngày chưa chốt có thể làm hiệu ứng lượng vô nghĩa.
- **Cùng định nghĩa phiên đủ điều kiện:** không đổi cách chống bot, session timeout, user ID, thiết bị hay tracking event mà không ghi version.
- **Cùng quy tắc attribution:** phiên organic/paid được phân loại theo cùng logic ở hai kỳ; một phiên không đồng thời thuộc hai kênh.
- **Cùng quy tắc conversion:** converted là 0/1 ở mức phiên, có booking confirmed trong cửa sổ được quy định; không đếm trạng thái pending như confirmed.
- **Dữ liệu đủ độ chín:** đặt thuê có thể được xác nhận trễ sau phiên. Nếu T1 còn nhiều chuyển đổi chưa quan sát, CVR sẽ lệch xuống. Cần dùng cửa sổ cố định hoặc đánh dấu dữ liệu chưa chốt.
- **Không thiếu phân khúc:** số phiên theo kênh phải cộng đúng tổng phiên sau khi xử lý nhóm unknown; không tự bỏ nhóm không rõ rồi coi tổng là toàn nền tảng.
- **Không nhân dòng do JOIN:** đối soát grain trước và sau ghép dữ liệu; phân rã không sửa được lỗi nhiều booking cùng nối vào một session.

### 10.2. Nhóm mới, nhóm biến mất và mẫu số bằng 0

Công thức \(r_{t,i}=c_{t,i}/n_{t,i}\) đòi \(n_{t,i}>0\). Nếu một kênh không có phiên ở T0 nhưng xuất hiện ở T1, **tỷ lệ của kênh đó ở T0 không xác định**. Không được tự thay \(r_0=0\) và tiếp tục gọi ba hiệu ứng là đã xác định khách quan.

Các lựa chọn cần công bố rõ:

1. **Dùng nhóm ổn định** có mặt cả hai kỳ, báo riêng phần **entry/exit** của nhóm mới/biến mất.
2. **Chuẩn hóa lại phân loại** (nếu hợp lệ về nghiệp vụ) để có cùng hệ phân khúc qua hai kỳ.
3. **Đặt quy ước phản thực tế** cho tỷ lệ nhóm mới, có lý giải và chạy độ nhạy theo vài quy ước; không coi một quy ước là số liệu thực.
4. Nếu chỉ cần chênh lệch tổng, báo \(C_1-C_0\) và chênh từng nhóm; chưa nhất thiết ép phân bổ thành lượng/mix/rate.

Nếu một nhóm có phiên nhưng **0 chuyển đổi**, tỷ lệ \(0/n=0\) vẫn xác định nếu \(n>0\). Đây là tình huống **khác** một nhóm không có phiên nên mẫu số bằng 0.

### 10.3. Cơ cấu thay đổi do phân loại, không do hành vi

Nếu từ T0 sang T1 tổ chức đổi định nghĩa kênh (ví dụ social trước nằm trong organic, sau chuyển paid), tỷ trọng paid tăng có thể do **reclassification** chứ không do phiên mới thực sự dịch chuyển. Khi đó hiệu ứng mix theo công thức tồn tại nhưng câu chuyện kinh doanh không đáng tin.

Nếu cần, nên tái phân loại hai kỳ bằng **cùng một mapping** trước khi so sánh, có log phiên bản và sự chấp thuận của chủ sở hữu metric.

## 11. Kiểm tra độ nhạy của câu chuyện phân rã

Phân rã không chỉ cần cộng khớp +50, mà còn cần biết **kết luận có ổn định khi thay đổi giả định hợp lý không**.

### 11.1. Ba lớp độ nhạy nên làm

1. **Phương pháp phân bổ tương tác:** so lượng → cơ cấu → tỷ lệ với tỷ lệ → cơ cấu → lượng hoặc Shapley. Tổng +50 ổn định nhưng đóng góp từng yếu tố có thể thay đổi.
2. **Cách chia phân khúc:** ngoài organic/paid, có thể kiểm tra thiết bị, vùng, khách mới/cũ — khi có đủ dữ liệu và khóa rõ. Phân rã theo nhóm khác nhau không phải cùng một câu hỏi; không nhất thiết cho ba đóng góp giống nhau.
3. **Phạm vi và chất lượng:** so các kỳ đã chốt, cách loại bot đã được duyệt, quy tắc conversion maturity hoặc nhóm unknown, kiểm tra liệu kết luận mix âm/rate dương có còn đúng không.

### 11.2. Phân tích theo ngày

Bảng T0/T1 trong bài **chỉ có tổng theo kỳ**, không thể tự suy ra số từng ngày, mùa vụ hay ảnh hưởng một chiến dịch cụ thể. Với dữ liệu thực, nên kiểm tra phân phối ngày trong tuần, ngày nghỉ, giờ trong ngày, thay đổi tracking và các sự kiện kinh doanh. Một kỳ tăng lượng do hoạt động khuyến mại có thể đi kèm tỷ lệ giảm ở các phiên chất lượng thấp; không phải mọi thay đổi ấy đều do **một** nguyên nhân.

### 11.3. Tách quy tắc phân rã và suy luận thống kê

Một phân rã cộng khớp **không cung cấp p-value, khoảng tin cậy hay bằng chứng nhân quả**. Để đánh giá chênh lệch CVR giữa T0 và T1 có ổn định hay chỉ do biến động mẫu, cần chọn mô hình/thiết kế phù hợp với **đơn vị độc lập, phụ thuộc theo người dùng, thời gian và điều kiện chọn mẫu**.

Ngay cả khi kết quả đủ lớn về thống kê, không được khẳng định “tăng ngân sách paid làm thêm 50 phiên chuyển đổi” chỉ vì paid có \(\Delta c=+50\). Paid nhận nhiều phiên hơn, chất lượng phiên và phân loại có thể thay đổi; không có thiết kế để tách nhân quả trong bảng ví dụ.

## 12. Cách chuyển kết quả thành báo cáo kinh doanh

Một bản tóm tắt minh bạch có thể trình bày:

> **Số phiên chuyển đổi tăng từ 160 lên 210, tăng 50 (+31,25%) từ T0 sang T1.** Theo phân rã tuần tự lượng → cơ cấu → tỷ lệ, tăng lượng phiên giải thích **+32** chuyển đổi theo mức tỷ lệ/cơ cấu T0; tỷ trọng dịch sang paid — kênh có CVR T0 thấp hơn organic — tạo hiệu ứng cơ cấu **−24**; việc tỷ lệ trong cả hai kênh cải thiện tạo hiệu ứng **+42**. Ba phần cộng đúng **+50**. Trong số đó, organic giữ 120 chuyển đổi, paid tăng từ 40 lên 90. Đây là **phân rã mô tả theo công thức và thứ tự đã định**, không phải ước lượng tác động nhân quả của marketing.

**Các câu hỏi tiếp theo hợp lý:**

- Những phân khúc nào trong paid đóng góp vào việc tăng lượng và tỷ lệ?
- Có thay đổi nguồn traffic, loại chiến dịch, thiết bị hay nhóm khách mới/cũ không?
- Kỳ T1 đã đủ độ chín dữ liệu conversion và có lỗi tracking hay không?
- Chi phí thu hút, giá trị đơn, hoàn/hủy, lợi nhuận và giá trị dài hạn có thay đổi cùng chiều không?
- Có thể thiết kế kiểm định hoặc thử nghiệm phù hợp để đánh giá nguyên nhân của việc tăng tỷ lệ hay không?

### Mẫu bảng báo cáo nên lưu

| Trường | Nội dung tối thiểu |
| --- | --- |
| Metric | Số phiên chuyển đổi; định nghĩa phiên/conversion |
| Comparison | T0 01–07/11/2026 vs T1 08–14/11/2026 |
| Population | Phiên đủ điều kiện đã chốt; organic + paid bao phủ toàn tập |
| Units | Lượng và hiệu ứng: phiên chuyển đổi; CVR: %; chênh CVR: pp |
| Formula | \(C_t=N_t\sum_iw_{t,i}r_{t,i}\) |
| Decomposition method | Tuần tự: lượng → cơ cấu → tỷ lệ |
| Observed | T0 160, T1 210, \(\Delta C=+50\) |
| Effects | Volume +32; mix −24; rate +42; residual = 0 |
| Segments | Organic \(\Delta c=0\); paid \(\Delta c=+50\) |
| Data quality | Khóa, nguồn, timezone, maturity, unmapped, phiên bản mapping |
| Limitations | Không ước lượng nhân quả; phụ thuộc thứ tự phương pháp |
| Next validation | Phân tích theo ngày/thiết bị và chi phí, thử nghiệm nếu thích hợp |

## 13. Những sai lầm thường gặp

| Sai lầm | Điều gì sai? | Cách tránh |
| --- | --- | --- |
| Chỉ nói “số chuyển đổi tăng 31,25%” | Không biết do lượng, mix hay rate | Phân rã công thức và báo đơn vị đóng góp |
| Dùng trung bình không trọng số hai CVR kênh | Bỏ qua tỷ trọng phiên khác nhau | \(R=\sum wr\), với \(w\) là tỷ trọng **mẫu số** |
| Coi mix là tỷ trọng chuyển đổi | Vòng lặp: trọng số bị phụ thuộc outcome | Mix ở đây là **tỷ trọng phiên** |
| Dùng số booking thay cho phiên chuyển đổi | Khác grain, có thể >1 booking/phiên | Chốt tử số/mẫu số và chống nhân bản |
| Cộng tỷ lệ % với lượng phiên | Hai đơn vị không cộng được | Phân rã số chuyển đổi riêng và CVR (pp) riêng |
| Quên phần tương tác | Ba hiệu ứng không cộng đúng chênh lệch | Chốt thứ tự tuần tự hoặc dùng phương pháp phân bổ tương tác |
| Đổi thứ tự giữa các kỳ báo cáo | Các đóng góp không so sánh được | Ghi và giữ nguyên phương pháp decomposition |
| Không có nhóm ở một kỳ nhưng điền rate=0 | Tạo tác động mix/rate tùy tiện | Báo nhóm entry/exit và quy ước/độ nhạy |
| Dùng mapping kênh khác nhau giữa hai kỳ | Mix phản ánh đổi mã, không phải cơ cấu thật | Đồng nhất mapping, version hóa |
| Không kiểm tra cửa sổ conversion | T1 thiếu conversion đến trễ | Chốt maturity và cùng cửa sổ quan sát |
| Lấy chênh kênh paid +50 gọi là hiệu quả paid | Nhầm mô tả với nhân quả | Thiết kế phân tích nguyên nhân độc lập |
| Quá tin tổng cộng khớp | Tổng có thể khớp dù nguồn tracking sai | Kiểm tra grain, coverage, data quality trước |

## 14. Bài tập tự thực hành

**Bài 1 — Phân biệt đơn vị.** Với T0 160, T1 210 và số phiên lần lượt 1.000, 1.200, hãy tính (a) chênh tuyệt đối số phiên chuyển đổi, (b) tăng tương đối số phiên chuyển đổi, (c) chênh CVR theo điểm phần trăm. Vì sao ba số này không thể cộng vào cùng một waterfall?

**Bài 2 — Công thức lượng.** Giữ cơ cấu và CVR theo kênh ở T0, nhưng dùng tổng 1.200 phiên ở T1. Dự kiến bao nhiêu phiên chuyển đổi? Đóng góp volume là bao nhiêu?

**Bài 3 — Đóng góp mix.** Khi tổng lượng là 1.200 và tỷ lệ theo kênh vẫn theo T0, thay tỷ trọng organic/paid từ 60/40 sang 40/60. Tổng chuyển đổi phản thực tế là bao nhiêu và hiệu ứng mix bằng bao nhiêu? Tại sao dấu âm?

**Bài 4 — Đóng góp tỷ lệ.** Từ mốc đã đổi cơ cấu, cập nhật tỷ lệ organic 20% → 25%, paid 10% → 12,5%. Hiệu ứng rate và tổng ba yếu tố là bao nhiêu?

**Bài 5 — Kiểm tra theo kênh.** Phân rã riêng organic và paid thành volume, mix, rate theo công thức tuần tự. Mỗi hàng có cộng ra chênh chuyển đổi quan sát của kênh đó không?

**Bài 6 — Đổi thứ tự.** Nếu dùng thứ tự tỷ lệ → cơ cấu → lượng, ba đóng góp thay đổi thành bao nhiêu? Tổng có còn đúng +50 không? Viết chú thích cần có trên biểu đồ khi dùng một trong hai thứ tự.

**Bài 7 — Nhóm mới xuất hiện.** Giả sử kỳ T1 có thêm kênh affiliate chưa có phiên nào ở T0. Có thể đặt CVR T0 của affiliate bằng 0 một cách hiển nhiên không? Hãy nêu hai cách xử lý minh bạch.

**Bài 8 — Đánh giá khuyến nghị.** Một quản lý kết luận “Paid đem thêm 50 conversion, vì vậy tăng ngay ngân sách paid”. Từ bảng phân rã, điều gì có thể khẳng định; và còn cần thông tin nào để quyết định có tăng ngân sách hay không?

### Đáp án tự đối chiếu

1. **Bài 1:** \(\Delta C=+50\) phiên; tăng tương đối \(50/160=31{,}25\%\); CVR tăng \(17{,}5-16=+1{,}5\) **pp**. Khác đại lượng và đơn vị, không được cộng chung.
2. **Bài 2:** \(1200\times16\%=192\), volume **+32** chuyển đổi.
3. **Bài 3:** \(1200\times(40\%\times20\%+60\%\times10\%)=168\); mix \(168-192=-24\). Tỷ trọng chuyển sang nhóm có rate cơ sở thấp hơn.
4. **Bài 4:** Từ 168 lên 210, rate **+42**; tổng \(+32-24+42=+50\).
5. **Bài 5:** Organic \(+24-48+24=0\); paid \(+8+24+18=+50\). Các cột cộng ra volume +32, mix −24, rate +42.
6. **Bài 6:** Theo tỷ lệ → cơ cấu → lượng: rate **+40**, mix **−25**, volume **+35**, tổng **+50**. Phải ghi rõ thứ tự và ý nghĩa “phản thực tế theo công thức”.
7. **Bài 7:** Không, tỷ lệ khi số phiên bằng 0 là **không xác định**. Có thể tách affiliate thành **entry/exit contribution**, hoặc thống nhất lại hệ phân khúc/đặt một quy ước có căn cứ rồi phân tích độ nhạy. Không tự tuyên bố quy ước là quan sát thật.
8. **Bài 8:** Có thể nói paid từ 40 lên 90 chuyển đổi, đóng góp **+50 vào chênh tổng**, nhưng không thể suy ra toàn bộ do ngân sách. Cần lượng phiên theo nguồn, chi phí, khách hàng, khả năng mở rộng, hiệu quả ròng, độ chín conversion, tính so sánh các nhóm và thiết kế đánh giá tác động.

## Ghi nhớ

- **Đặt đúng grain, tử số và mẫu số** trước khi phân tích; một sai lệch nguồn có thể đi xuyên qua mọi công thức.
- **Số chuyển đổi gộp = tổng lượng × trung bình có trọng số của tỷ lệ theo cơ cấu**: \(C=N\sum_iw_ir_i\).
- **Theo thứ tự lượng → cơ cấu → tỷ lệ**, ví dụ có **+32 − 24 + 42 = +50 phiên chuyển đổi**.
- **Tỷ lệ gộp** có thể phân rã thành mix và within-group rate theo **điểm phần trăm**, không cộng với hiệu ứng lượng đơn vị phiên.
- **Kết quả đóng góp phụ thuộc phương pháp phân bổ tương tác**; luôn công bố thứ tự hoặc cách chia như Shapley.
- **Cần đối soát cả tổng toàn bộ lẫn từng nhóm**, kể cả nhãn kênh và các nhóm xuất hiện/mất đi giữa kỳ.
- **Phân rã là giải thích số học, không phải xác nhận nhân quả.** Khuyến nghị kinh doanh cần dữ liệu chất lượng, độ bất định, chi phí và thiết kế đánh giá phù hợp.

Tư duy **“xác định đúng chỉ số → viết công thức lượng–cơ cấu–tỷ lệ → phân rã có quy tắc → đối soát → kiểm tra độ nhạy → diễn giải giới hạn”** giúp người làm DATA_ANALYTICS biến sự thay đổi của một KPI thành các giả thuyết có thể kiểm tra, thay vì kể một câu chuyện nguyên nhân từ một con số tổng.
