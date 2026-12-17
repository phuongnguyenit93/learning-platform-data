# Tự tương quan, độ trễ và mối liên hệ giữa các chuỗi

> **Chương:** Phân tích chuỗi thời gian  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** nhận diện và đo **tự tương quan** của một chuỗi, hiểu **độ trễ (lag)** và tương quan chéo giữa hai chuỗi; đọc ACF/PACF/CCF theo đúng quy ước dấu và mẫu ghép; phân biệt kết nối mang tính dự báo với ảnh hưởng nhân quả; xử lý trend, mùa vụ, thiếu kỳ, lệch múi giờ, sự kiện marketing và dữ liệu chưa chín; thực hành Python, R và SQL; xây kiểm định và kế hoạch đánh giá ngoài mẫu.

## 1. Câu hỏi kinh doanh: kết quả xuất hiện sau hoạt động bao lâu?

Đội tăng trưởng một sản phẩm đăng ký trực tuyến hỏi:

> “Số lượt tiếp cận khách hàng qua chiến dịch trong tuần này có liên hệ với số yêu cầu tư vấn tuần sau hoặc hai tuần sau không? Vì sao nhìn cùng tuần có lúc không thấy cùng chiều, có tuần lại thấy ngược chiều?”

Một cách làm dễ mắc lỗi là lấy hai cột `campaign_contacts` và `qualified_requests`, chạy `corr()` trên toàn bộ tuần và kết luận “chiến dịch không hiệu quả” nếu tương quan cùng tuần thấp. Cách làm này bỏ qua:

- **Độ trễ hành vi:** người được tiếp cận có thể cân nhắc vài ngày hoặc nhiều tuần mới gửi yêu cầu.
- **Tự tương quan:** tuần nhiều lượt tiếp cận có thể đi sau tuần ít lượt tiếp cận theo lịch chiến dịch; các quan sát tuần **không độc lập**.
- **Xu hướng chung và mùa vụ:** cả tiếp cận lẫn yêu cầu tăng vào kỳ cao điểm mà không nhất thiết tác động trực tiếp đến nhau.
- **Nguồn ngoại sinh:** thay đổi giá, lỗi ghi nhận sự kiện, ngày lễ hoặc thông báo hệ thống cùng tác động tới hai chuỗi.
- **Mẫu cặp:** xét độ trễ hai tuần thì hai tuần đầu chưa có `X_{t-2}` trong cửa sổ quan sát; không được tự bù bằng 0.
- **Leakage:** mô hình dự báo tuần tương lai không được dùng lượt tiếp cận xảy ra **sau thời điểm dự báo**.

Mục tiêu trước mắt là **mô tả mối liên hệ theo thời gian và kiểm tra khả năng dự báo**. Không được mặc định “X dẫn Y hai tuần” đồng nghĩa chiến dịch **gây ra** Y; để ước lượng tác động tăng thêm cần thiết kế nhân quả phù hợp, chẳng hạn randomized holdout, geo experiment hoặc mô hình quan sát với các giả định có thể bảo vệ.

### 1.1. Kết quả học viên cần tạo được

Sau bài này, người học có thể:

1. Đưa nguồn sự kiện về **chuỗi tuần có chỉ số thời gian đầy đủ**.
2. Tính `corr(X_t,X_{t-k})` và diễn giải tự tương quan theo lag.
3. Tính `corr(X_t,Y_{t+k})` với quy ước **X đi trước Y khi k dương**.
4. Chọn lag ứng viên theo mục tiêu, số cặp, logic nghiệp vụ và kiểm tra ngoài mẫu.
5. Nhận ra liên hệ giả do trend, mùa vụ, missingness hoặc nhiều phép thử.
6. Viết mô hình dự báo có lag mà không lấy dữ liệu từ tương lai.
7. Trình bày kết luận có caveat, giả thuyết kiểm chứng và quyết định tiếp theo.

## 2. Định nghĩa chuỗi trước khi tính bất kỳ hệ số nào

### 2.1. Grain, timestamp, metric contract

Trong ví dụ chính:

| Thành phần | Định nghĩa minh họa |
|:--|:--|
| **Đối tượng** | Một thị trường duy nhất, không cộng lẫn nhiều vùng có lịch chiến dịch khác nhau. |
| **Đơn vị thời gian** | Tuần ISO, **bắt đầu thứ Hai** 00:00 theo `Asia/Ho_Chi_Minh`, kết thúc trước thứ Hai tuần sau. |
| **`X_t`** | Số **nghìn lượt tiếp cận đủ điều kiện** trong tuần t, đã dedup theo event identity của nguồn. |
| **`Y_t`** | Số **yêu cầu tư vấn đạt tiêu chí chất lượng** trong tuần t, không phải khách hàng mua hàng. |
| **Time index** | `week_start` là ngày thứ Hai; dữ liệu có đúng **một dòng/tuần**. |
| **Cửa sổ minh họa** | 12 tuần liên tục, từ **07/09 đến 23/11/2026** (theo `week_start`). |
| **Data as-of** | **07/12/2026 00:00 giờ Việt Nam**; giả định đã nhận đầy đủ nguồn cho cả tuần bắt đầu 23/11. |
| **Lag convention** | `r_k=corr(X_t,Y_{t+k})` với `k≥0`: **X tuần t so với Y sau k tuần**. |
| **Missing policy** | Tuần không có sự kiện thật → 0 sau khi xác minh pipeline hoạt động; tuần không có dữ liệu nguồn → **NA**, không tự gán 0. |
| **Phạm vi** | Các chuỗi/số đều giả định để học; không phải báo cáo hoặc benchmark thị trường thật. |

**Ký hiệu:** `t` là chỉ số tuần đều nhau, **không phải dòng thứ t trong một bảng bị khuyết tuần**. Nếu bỏ tuần lễ hoặc tuần xảy ra outage, phép `shift(2)` sau khi xóa dòng sẽ trở thành “lùi hai hàng còn sót” chứ không còn “hai tuần lịch”.

### 2.2. Khoảng nửa mở và đồng hồ quan sát

Các sự kiện được xếp vào tuần theo:

\[
[w_t,w_t+7\ \mathrm{ngày}),
\]

với `w_t` là thứ Hai 00:00 tại `Asia/Ho_Chi_Minh`. Event đúng 00:00 thứ Hai thuộc tuần mới; không tính hai lần ở hai tuần cạnh nhau.

Nếu kho dữ liệu lưu timestamp UTC, **chuyển timezone trước khi tính week bucket**. Không áp `DATE_TRUNC('week',timestamp_utc)` nếu metric contract cần tuần địa phương mà UTC boundary khác. `week_start` phải được đối chiếu với calendar table và ISO week/year khi qua năm.

### 2.3. Hai kiểu thiếu dữ liệu không thể trộn

Giả sử tuần 05/10 có:

- **Sự kiện hợp lệ bằng 0:** hệ thống vẫn gửi heartbeat, ingestion đầy đủ và không có contact thực → `X_t=0` hợp lệ.
- **Nguồn không gửi dữ liệu:** ingestion outage → `X_t=NA` và trạng thái `DATA_ISSUE`; nếu điền 0 sẽ tạo đáy giả và tự tương quan giả.

**Một chuỗi regular** là chuỗi có index tuần đều, kể cả tuần `NA`. Khi tính correlation, các cặp có `NA` cần loại theo **quy tắc pairwise rõ ràng** và báo sample size; không mặc định forward-fill số lượt tiếp cận hoặc số yêu cầu.

## 3. Độ trễ, dẫn trước và tự tương quan là gì?

### 3.1. Lag là dịch theo trục thời gian

Với chuỗi `X_t`:

```text
X_t     = giá trị tuần hiện tại t.
X_{t-1} = giá trị tuần trước (lag 1).
X_{t-2} = giá trị cách hai tuần (lag 2).
X_{t+1} = giá trị tuần tới (lead 1).
```

Ở tuần t=5, nếu `X=[4,2,7,3,6,\ldots]` thì `X_5=6`, `X_{5-1}=3` và `X_{5-2}=7`.

**Lag không đồng nghĩa thời gian phản ứng sinh học/kinh doanh chính xác bằng số nguyên tuần.** Khi nhiều khách phản hồi sau 2–20 ngày, gom theo tuần có thể làm hiệu ứng trải trên `k=1,2,3` và phụ thuộc thời điểm tiếp cận nằm ở đầu hay cuối tuần.

### 3.2. Tự tương quan — ACF

Với một chuỗi `X_t`, tự tương quan lag `k` là:

\[
\rho_X(k)
=\mathrm{Corr}(X_t,X_{t-k}).
\]

- `\rho_X(0)=1` nếu phương sai X dương.
- `\rho_X(1)>0`: tuần cao có xu hướng đi sau tuần cao; chuỗi có tính bền (*persistence*).
- `\rho_X(1)<0`: tuần cao có thể xen tuần thấp, phù hợp mẫu dao động.
- `\rho_X(7)>0` trong dữ liệu **ngày** có thể gợi nhịp tuần; `\rho_X(52)>0` trong dữ liệu **tuần** có thể gợi nhịp năm nếu đủ lịch sử.
- Gần 0 tại một lag chỉ nói về **tương quan tuyến tính ở lag đó**, không phủ định phi tuyến hoặc mối liên hệ ở lag khác.

ACF thường dùng để mô tả tính phụ thuộc, phát hiện chu kỳ và đánh giá phần dư mô hình. **Nhiều điểm gần nhau trên chuỗi không phải 100 quan sát hoàn toàn độc lập**; do đó các phép kiểm định và khoảng tin cậy phải xét autocorrelation khi phù hợp.

### 3.3. Tự tương quan riêng phần — PACF

**Partial autocorrelation tại lag k** là mức tương quan giữa `X_t` và `X_{t-k}` **sau khi điều chỉnh các lag trung gian** `X_{t-1},...,X_{t-k+1}` trong một mô hình tuyến tính chuẩn.

Ví dụ chuỗi AR(1):

\[
X_t=\alpha+\phi X_{t-1}+\varepsilon_t,\quad |\phi|<1,
\]

với `\varepsilon_t` thỏa điều kiện white noise thích hợp, có lý thuyết ACF giảm kiểu `\phi^k` và PACF đáng kể chủ yếu ở lag 1 trong mô hình đúng. Với dữ liệu ngắn/nhiễu, **không kỳ vọng sample PACF cắt đúng tuyệt đối**.

PACF giúp chọn lag ứng viên trong mô hình autoregressive; **không** tự chọn mô hình chỉ bằng “đếm spike” mà không kiểm stationarity, seasonality, residual và backtesting.

### 3.4. Tương quan chéo — CCF, dấu k phải được khóa trước

Cho hai chuỗi `X_t` và `Y_t`:

\[
\boxed{r_{XY}(k)=\mathrm{Corr}(X_t,Y_{t+k})}
\]

với quy ước của **toàn bài**:

- **`k=0`:** X và Y cùng tuần.
- **`k>0`:** X **đi trước** Y k tuần (so X tuần t với Y tuần t+k).
- **`k<0`:** Y đi trước X |k| tuần.

Một số hàm thư viện biểu diễn CCF với chiều hoặc dấu khác. **Đừng tin nhãn “lag +2” nếu chưa kiểm documentation và một cặp thủ công.** Trong code, ta cố ý dùng `x.shift(k).corr(y)` để định nghĩa chiều: ở hàng tuần t, `x.shift(2)` là `X_{t-2}`; nó được so với `Y_t`, tức `corr(X_t,Y_{t+2})` trên các cặp hợp lệ.

## 4. Phép tính Pearson khi dịch chuỗi

### 4.1. Mẫu cặp lag k

Với `N` tuần liên tiếp và `k≥0`:

\[
\mathcal{P}_k
=\{(X_t,Y_{t+k}):t=1,\ldots,N-k\},
\]

nếu không có `NA` và hai chuỗi có đủ cùng lịch.

Số cặp:

\[
n_k=N-k.
\]

Với N=12:

| k | Mối ghép | Số cặp nếu không khuyết |
|:--|:--|--:|
| 0 | `X_1..X_{12}` với `Y_1..Y_{12}` | **12** |
| 1 | `X_1..X_{11}` với `Y_2..Y_{12}` | **11** |
| 2 | `X_1..X_{10}` với `Y_3..Y_{12}` | **10** |
| 3 | `X_1..X_9` với `Y_4..Y_{12}` | **9** |
| 4 | `X_1..X_8` với `Y_5..Y_{12}` | **8** |

Nếu có missing, `n_k≤N-k`. Ghi **n_k** trên bảng/đồ thị, vì hệ số từ 8 cặp và từ 80 cặp có độ ổn định khác nhau.

### 4.2. Công thức Pearson cặp

Đặt `(a_j,b_j)` là các cặp tại một lag đã chọn; hệ số:

\[
r=\frac{\sum_{j=1}^n(a_j-\bar a)(b_j-\bar b)}
{\sqrt{\sum_{j=1}^n(a_j-\bar a)^2
\sum_{j=1}^n(b_j-\bar b)^2}}.
\]

Các giá trị trung bình `\bar a,\bar b` **tính lại trên chính tập cặp ở lag đó**, không tự lấy mean của chuỗi đầy đủ rồi bỏ hai đầu. Nếu một trong hai chuỗi trong tập cặp có phương sai bằng 0 hoặc `n<3` trong phân tích thực hành này, tương quan không đáng tính; báo **NOT_ESTIMABLE**.

### 4.3. ACF mẫu có nhiều estimator

Đối với **ACF**, sách và thư viện có thể dùng:

- `corr(X_t,X_{t-k})` kiểu Pearson **pairwise** trên `N-k` cặp, với mean tính lại trên hai lát.
- Ước lượng dựa trên **global mean** của toàn chuỗi và mẫu số `N` hay `N-k`; các hàm `acf` có option `adjusted` hoặc normalization khác.

Hai cách có thể cho **số khác nhau ở mẫu nhỏ** mà không phải lỗi code. Trong bài, khi báo hệ số tính tay và bảng correlation ta dùng **Pearson pairwise**. Khi dùng `statsmodels.tsa.stattools.acf` hoặc `stats::acf`, phải ghi rõ đây là ACF của **estimator thư viện**, không ép khớp tuyệt đối với `Series.autocorr`.

## 5. Bộ dữ liệu giả định 12 tuần: một độ trễ hai tuần

### 5.1. Dữ liệu gốc

Đặt `X` là **nghìn lượt tiếp cận** và `Y` là **số yêu cầu tư vấn chất lượng**. Tất cả 12 tuần đã đóng và có dữ liệu quan sát đầy đủ theo giả định:

| t | `week_start` | `X_t` (nghìn) | `Y_t` (yêu cầu) |
|--:|:--|--:|--:|
| **1** | **07/09/2026** | **4** | **55** |
| **2** | **14/09/2026** | **2** | **53** |
| **3** | **21/09/2026** | **7** | **63** |
| **4** | **28/09/2026** | **3** | **54** |
| **5** | **05/10/2026** | **6** | **73** |
| **6** | **12/10/2026** | **1** | **59** |
| **7** | **19/10/2026** | **8** | **67** |
| **8** | **26/10/2026** | **4** | **54** |
| **9** | **02/11/2026** | **5** | **74** |
| **10** | **09/11/2026** | **2** | **64** |
| **11** | **16/11/2026** | **9** | **64** |
| **12** | **23/11/2026** | **3** | **57** |

Để học dễ kiểm chứng, dữ liệu giả định được **dựng** như sau với `t=3..12`:

\[
\boxed{Y_t=50+3X_{t-2}+\varepsilon_t}
\]

và nhiễu giả định:

```text
t =       3   4   5   6   7   8   9  10  11  12
epsilon = 1  -2   2   0  -1   1   0   2  -1   1
```

Hai giá trị `Y_1=55, Y_2=53` được đặt riêng vì không có `X_{-1},X_0` trong cửa sổ giả định. **Đây là cấu trúc do tác giả cố ý thiết kế** để minh họa `lag=2`; **không** phải bằng chứng đã phát hiện độ trễ nhân quả từ dữ liệu tự nhiên. Bản mô phỏng này không mang tính đại diện cho một hệ thống tăng trưởng thật.

### 5.2. Tại sao `Y_5=73` dù `X_5=6`?

Tại tuần 5, `Y_5` được thiết kế phụ thuộc vào **X tuần 3 = 7**, không phải X tuần 5:

\[
Y_5=50+3(7)+2=\boxed{73}.
\]

Tại tuần 9:

\[
Y_9=50+3X_7+\varepsilon_9
=50+3(8)+0=\boxed{74}.
\]

Nếu so `X_9=5` với `Y_9=74` mà không xét lag, ta đang nối hai quan sát ở thời điểm **không trùng cơ chế đã dựng**.

### 5.3. Biến đổi đúng dấu lag

Tạo `X_{t-2}` bằng việc dịch cột X **xuống hai hàng theo lịch tuần**:

| Tuần t | `X_t` | `X_{t-2}` | `Y_t` | Cặp cho lag +2 |
|--:|--:|--:|--:|:--|
| 1 | 4 | NA | 55 | **Không** có tiền kỳ |
| 2 | 2 | NA | 53 | **Không** có tiền kỳ |
| 3 | 7 | **4** | 63 | (4, 63) |
| 4 | 3 | **2** | 54 | (2, 54) |
| 5 | 6 | **7** | 73 | (7, 73) |
| 6 | 1 | **3** | 59 | (3, 59) |
| 7 | 8 | **6** | 67 | (6, 67) |
| 8 | 4 | **1** | 54 | (1, 54) |
| 9 | 5 | **8** | 74 | (8, 74) |
| 10 | 2 | **4** | 64 | (4, 64) |
| 11 | 9 | **5** | 64 | (5, 64) |
| 12 | 3 | **2** | 57 | (2, 57) |

Hai NA đầu là **không có lịch sử X trong cửa sổ**, không phải X bằng 0. Nếu có dữ liệu X ở các tuần trước 07/09, ta có thể mở cửa sổ và giữ thêm cặp, nhưng **không tự tạo X giả**.

## 6. Tính tương quan chéo theo nhiều lag và đọc kết quả

### 6.1. Bảng hệ số từ đúng mẫu cặp

Với `r_k=corr(X_t,Y_{t+k})` trên toàn bộ cặp hợp lệ:

| Lag k (X đi trước Y) | Số cặp `n_k` | Pearson `r_k` (xấp xỉ) | Diễn giải |
|--:|--:|--:|:--|
| **0 tuần** | **12** | **+0,522** | Liên hệ dương vừa phải cùng tuần, chưa phản ánh rõ cấu trúc dựng lag2. |
| **1 tuần** | **11** | **−0,607** | Liên hệ âm đáng kể về độ lớn trong mẫu ngắn; không tự nói chiến dịch gây hại sau 1 tuần. |
| **2 tuần** | **10** | **+0,982** | Cao nhất trong k=0..4, đúng cấu trúc lag2 đã cài. |
| **3 tuần** | **9** | **−0,640** | Dấu âm; có thể phản ánh mẫu dao động của X và độ ít cặp. |
| **4 tuần** | **8** | **+0,397** | Liên hệ dương nhưng mẫu chỉ 8 cặp, độ ổn định thấp. |

**Điểm cốt lõi:** cùng bộ dữ liệu, tương quan có thể **đổi dấu mạnh theo lag**. Nếu chỉ lấy một hệ số cùng tuần, sẽ bỏ lỡ giả thuyết “Y phản hồi sau hai tuần”; nếu quét rất nhiều lag và chọn hệ số lớn nhất mà không kiểm ngoài mẫu, lại dễ **chọn nhiễu**.

### 6.2. Tính tay lag +2 bằng Pearson

Cặp lag2 ở hàng tuần 3..12:

```text
X_{t-2} = [4,2,7,3,6,1,8,4,5,2]
Y_t     = [63,54,73,59,67,54,74,64,64,57]

n = 10
mean X lag2 = 42/10  = 4,2
mean Y      = 629/10 = 62,9

Sum[(X−4,2)(Y−62,9)]   = 144,2
Sum[(X−4,2)^2]          = 47,6
Sum[(Y−62,9)^2]         = 452,9
```

Do đó:

\[
r_2
=\frac{144,2}{\sqrt{47,6\times452,9}}
=\frac{144,2}{146,82656}
\approx\boxed{0,9821}.
\]

**Hệ số tương quan không có đơn vị**: dù X đo nghìn contact và Y đo lượt yêu cầu, r vẫn ở `[-1,1]`. Không diễn giải `r_2=0,9821` thành “98,21% yêu cầu do chiến dịch gây ra”.

### 6.3. Hồi quy tuyến tính minh họa ở lag 2

Nếu fit một đường thẳng với đúng 10 cặp `(X_{t-2},Y_t)`:

\[
\widehat{Y_t}=\widehat{\alpha}
+\widehat{\beta}X_{t-2}.
\]

Trong mẫu có:

\[
\widehat{\beta}=\frac{144,2}{47,6}
\approx3,02941\ \frac{\text{yêu cầu}}{\text{nghìn lượt tiếp cận}},
\]

\[
\widehat{\alpha}=62,9-3,02941(4,2)
\approx50,17647.
\]

\[
R^2\approx0,96454
\]

**trên tập huấn luyện giả định**, vì hồi quy đơn có hệ số chặn và `R^2=r^2`. Đây **không** phải kết quả dự báo ngoài mẫu, không có khoảng tin cậy và không chứng minh `1.000 contacts mới sẽ tạo 3,03 yêu cầu tăng thêm`. Cấu trúc mô phỏng đã cài độ trễ; dữ liệu thực còn cần xử lý autocorrelation, common causes, ngân sách/phân khúc, saturation và sai lệch chọn mẫu.

### 6.4. ACF của bản thân X cũng cần xem

Hệ số tự tương quan Pearson pairwise của `X` trong ví dụ:

| Lag nội bộ X | Số cặp | `corr(X_t,X_{t+k})`, xấp xỉ |
|--:|--:|--:|
| 1 | 11 | **−0,715** |
| 2 | 10 | **+0,516** |
| 3 | 9 | **−0,630** |
| 4 | 8 | **+0,908** |

X có nhịp tăng–giảm khá mạnh, và trong mẫu ngắn lag4 rất cao. Vì vậy hệ số chéo có cực trị ở một số lag khác ngoài lag2 là **điều không bất ngờ**. Chọn lag chỉ bằng cách tìm độ lớn correlation tối đa trên một bảng rất ngắn có thể bị **mẫu chu kỳ của X** chi phối.

## 7. Từ correlation sang dự báo: dữ liệu nào đã biết tại thời điểm ra quyết định?

### 7.1. Forecast origin (mốc thông tin) phải được khai báo

Giả sử ở cuối tuần **t=12** (cụ thể sau khi tuần bắt đầu 23/11 đã hoàn tất và tất cả nguồn có mặt), muốn dự báo `Y_{13}` cho tuần bắt đầu **30/11/2026**. Với giả thuyết lag2:

\[
\widehat{Y}_{13}
=50+3X_{11}
=50+3(9)
=\boxed{77\ \text{yêu cầu}}.
\]

Đây là **kỳ vọng theo công thức sinh dữ liệu mô phỏng**, không phải dự báo OLS được hiệu chỉnh uncertainty. `X_{11}=9` đã biết vào thời điểm cuối tuần 12; **X của tuần 13 chưa được biết** và không được dùng để dự báo chính tuần 13.

Điểm cần phân biệt:

- Nếu dự báo `Y_{13}` vào **đầu tuần 13**, `X_{11}` là lịch sử đã qua.
- Nếu cần dự báo `Y_{14}` tại cùng thời điểm, giả thuyết lag2 dùng `X_{12}`, cũng là lịch sử.
- Nếu dùng `X_{13}` cho `Y_{13}`, đây là **contemporaneous predictor** và có thể là data leakage nếu X tuần13 chưa đầy đủ tại thời điểm dự báo.

**Mọi feature phải có `available_at≤forecast_origin`**, không chỉ `event_at≤target_week`.

### 7.2. Correlation lớn không bằng forecast hữu ích

Cần so mô hình có X lag2 với:

- **Naive benchmark:** giá trị Y tuần trước hoặc trung bình lịch sử chỉ dùng dữ liệu trước forecast origin.
- **Seasonal naive:** Y của cùng vị trí mùa trước nếu có đủ lịch sử.
- **AR baseline:** lag `Y_{t-1}`, đôi khi thêm `Y_{t-2}` nếu được chọn có kỷ luật.
- **ARX/dynamic regression:** lag Y, X và kiểm time/calendar/campaign changes đã biết.

Nếu mô hình có X cải thiện MAE/RMSE/wMAPE *ngoài mẫu* qua nhiều rolling origins và có nguồn vận hành ổn định, lag đó có thể **hữu ích cho dự báo**. Nó vẫn không xác định **incremental causal lift**.

### 7.3. Chỉ có 12 tuần là rất ít

Với 12 tuần và lag2 chỉ có **10 cặp**. Fit vài hệ số vào 10 quan sát có r≈0,98 dễ tạo ấn tượng chắc chắn. Với dữ liệu thực nên có nhiều chu kỳ, thêm holdout thời gian, uncertainty, kiểm thay đổi chế độ, độ trễ dữ liệu và việc thị trường đổi chính sách.

Không dùng chuỗi nhỏ của bài để đưa khuyến nghị ngân sách thật. Nó là **demo số học** và nền để xây quy trình phân tích có thể mở rộng.

## 8. Ba nguyên nhân tạo liên hệ giả giữa các chuỗi

### 8.1. Xu hướng chung (spurious correlation)

Giả sử:

\[
X_t=100+5t+\varepsilon_t,\qquad
Y_t=50+3t+\eta_t,
\]

trong đó `\varepsilon_t,\eta_t` độc lập nhưng cả X và Y đều tăng theo `t`. Hệ số correlation trên **mức gốc** có thể cao chỉ vì **cùng trend**, chứ X không sinh ra Y.

Trước khi báo lag:

1. Vẽ các chuỗi mức gốc kèm time axis.
2. Xem có trend, structural break, capacity growth hay không.
3. Cân nhắc **first differences** `\Delta X_t=X_t-X_{t-1}` và `\Delta Y_t=Y_t-Y_{t-1}`, hoặc mô hình trend rõ ràng.
4. Kiểm phần dư sau điều chỉnh, không mặc định differencing luôn giải quyết mọi phụ thuộc.

**Hệ quả:** correlation chéo mạnh giữa levels chưa đủ để nói hai chuỗi liên kết về mặt đổi động ngắn hạn.

### 8.2. Mùa vụ và lịch vận hành

Trong dữ liệu ngày, cả lưu lượng quảng cáo lẫn yêu cầu có thể cao vào cuối tuần; nếu dịch vài ngày sẽ thấy pattern tuần. Trong dữ liệu tuần, mùa mua sắm cuối năm có thể làm hai chuỗi tăng cùng đợt.

Các kỹ thuật thường dùng:

- Phân tầng theo **thứ trong tuần**, holiday/marketing calendar và kỳ tài chính;
- Điều chỉnh **seasonal dummies**, Fourier terms hoặc mô hình mùa vụ khi đủ lịch sử;
- **Seasonal differencing** `X_t-X_{t-s}` nếu phù hợp, ví dụ `s=7` với dữ liệu ngày hay `s≈52` với dữ liệu tuần trong bối cảnh cụ thể;
- Decomposition STL để xem trend/seasonality/remainder (nếu dữ liệu đều, đủ chu kỳ và bộ thư viện phù hợp);
- So tương quan **trước và sau điều chỉnh** và diễn giải nó là liên hệ của phần còn lại, **không** causal.

Không áp differencing 52 tuần khi mới có **12 tuần**; sẽ không còn cặp hợp lệ.

### 8.3. Common shock hoặc policy thay đổi

Một đợt ra mắt tính năng có thể khiến cả tiếp cận campaign và nhu cầu tư vấn tăng. Khi ấy X và Y cùng biến động nhưng nguyên nhân thật là **product launch**. Hoặc đội marketing tăng quảng cáo vì **dự kiến** nhu cầu tuần tới sẽ cao: X có vẻ “dẫn” Y dù quyết định X dựa trên kỳ vọng Y (endogeneity).

Nên kiểm launch calendar, budget approvals, pricing events, sales policy, holidays, channel mix, outage, upstream demand và capacity. Với dữ liệu nhiều vùng/kênh, có thể cần mô hình fixed effects, controlled experiments hoặc thiết kế counterfactual thích hợp.

**CCF không tự phân biệt** giữa “X tác động Y”, “cùng được thúc đẩy bởi Z”, “Y kỳ vọng trước làm X thay đổi” và “cấu trúc mùa vụ/đo lường”.

## 9. Tiền xử lý đúng: trend, stationarity và prewhitening

### 9.1. Tại sao stationarity quan trọng?

Một chuỗi **weakly stationary** (ở nghĩa quen dùng) có mean và variance hữu hạn không đổi theo thời gian và autocovariance chỉ phụ thuộc vào lag, không phụ thuộc thời điểm tuyệt đối. ACF/PACF cổ điển và nhiều suy luận mô hình ARMA dựa trên stationarity phù hợp.

**Dữ liệu kinh doanh hiếm khi luôn stationary**: tăng trưởng khách hàng, phát hành sản phẩm, mùa vụ, thay chính sách, outage và khuyến mại làm phân phối thay đổi.

Phương án kiểm:

- Vẽ rolling mean/variance với window định trước, không dùng nó làm proof duy nhất.
- Quan sát ACF ở lags dài; kiểm xem chuỗi có chậm giảm do trend hay không.
- Dùng ADF/KPSS phù hợp để bổ sung bằng chứng, hiểu rõ **giả thuyết không khác nhau** và độ nhạy với break/seasonality.
- Với dữ liệu count và thay đổi quy mô, cân nhắc `log1p` nhưng phải biết nó thay đổi cách diễn giải, xử lý mức 0 và bias khi đảo biến đổi.
- Nếu differencing, ghi rõ hệ số tương quan áp dụng cho **thay đổi** chứ không còn cho mức nguyên bản.

Không thể kết luận stationarity chỉ vì chart trông phẳng hoặc một kiểm định có `p>0,05`.

### 9.2. Khác nhau giữa detrend, difference và seasonal adjustment

| Phương pháp | Dạng minh họa | Điều được đo sau xử lý |
|:--|:--|:--|
| **Demean** | `X_t-\bar X` | Dao động quanh mean trong cửa sổ; không loại linear trend. |
| **Linear detrend** | `X_t-(a+bt)` | Phần dư quanh đường trend đã fit. |
| **First difference** | `X_t-X_{t-1}` | **Thay đổi theo tuần**, có thể làm mất thông tin mức dài hạn. |
| **Seasonal difference** | `X_t-X_{t-s}` | Thay đổi so với cùng vị trí mùa trước. |
| **STL seasonal adjustment** | `X_t-\widehat S_t` (additive) | Chuỗi bớt mùa vụ, vẫn có trend nếu chưa loại. |
| **Prewhitening** | Fit filter lên X rồi áp **cùng filter** lên Y | Correlation giữa phần X ít autocorrelation và Y đã lọc, nhằm hạn chế hình dạng ACF của X lấn CCF. |

**Quan trọng với prewhitening:** không được fit filter riêng tùy ý cho Y rồi đem residual X và residual Y so như cùng cơ chế. Cách thường dùng là fit cấu trúc động của X trên tập huấn luyện, sau đó áp **cùng phép lọc** cho Y (và xét đơn vị/delay) để xem lag chéo; các giả định và biên mẫu phải được ghi rõ.

### 9.3. Dữ liệu ngắn và mẫu lắc mạnh

Trong ví dụ, ACF pairwise X lag1≈−0,715 và lag4≈+0,908 có thể xuất phát từ mẫu tiếp cận dao động xen kẽ. **Không được gán nhãn “chu kỳ bốn tuần thật”** chỉ từ 12 tuần nếu chưa kiểm nhiều tháng, lịch chiến dịch và khả năng duy trì ngoài mẫu.

Với mọi biến đổi để “làm đẹp” tương quan, cần hỏi: transformation có dựa trên toàn bộ lịch sử bao gồm validation/test không? Nếu có, phải fit trend/scaler/filter trên train và áp ra tương lai, tránh leakage.

## 10. Kiểm định, nhiều lag và độ không chắc chắn

### 10.1. Hệ số cao không có nghĩa mẫu lớn

Ở lag2 của ví dụ, `r≈0,982` nhưng chỉ có **10 cặp**. Nếu có biến cố riêng biệt trong hai tuần, hệ số có thể đổi đáng kể. Việc **12 tuần liên tiếp** còn chứa tự tương quan, khiến giả định quan sát độc lập trong những phép kiểm Pearson thông thường trở nên đáng ngờ.

Trước khi đi đến quyết định:

- Báo cả **r**, **n cặp**, cửa sổ thời gian và biến đổi đã áp dụng.
- Vẽ scatter cặp tại lag chọn; điểm ngoại lệ có thể chi phối đường fit.
- Kiểm tính ổn định trên những cửa sổ thời gian khác, chứ không chỉ toàn bộ mẫu.
- Kiểm autocorrelation của X, Y và **phần dư mô hình**.
- Nếu cần khoảng tin cậy/suy luận, dùng phương pháp phù hợp với phụ thuộc chuỗi, ví dụ **block bootstrap** có lựa chọn block hợp lý, HAC/Newey–West trong regression phù hợp hoặc mô hình lỗi động. Không coi bootstrap từng tuần độc lập là mặc định đúng.

**Không** áp công thức kiểm định Pearson i.i.d rồi báo `p-value` chính thức cho dữ liệu có tự tương quan mà không kiểm điều kiện.

### 10.2. Band ACF thường thấy trên biểu đồ là xấp xỉ

Đường `\pm1,96/\sqrt N` đôi khi được vẽ trên ACF dưới giả định white noise và xấp xỉ mẫu đủ lớn. Với **N=12**, đây **không** phải ngưỡng xác định tuyệt đối xem lag nào “có ý nghĩa” cho mọi chuỗi, đặc biệt khi có trend, lag selection, autocorrelation và finite-sample effects.

Tương tự, **Ljung–Box** kiểm giả thuyết về nhóm autocorrelations dưới các điều kiện cụ thể, thường dùng để kiểm residual sau fit mô hình. Một `p>0,05` không chứng minh residual độc lập tuyệt đối; một `p<0,05` cũng không nói nguyên nhân là chiến dịch.

### 10.3. Quét rất nhiều lag là một dạng chọn mô hình trên dữ liệu

Nếu thử `k=0,1,\ldots,20` rồi chỉ báo lag có `|r|` lớn nhất, analyst đã chọn kết quả **sau khi nhìn dữ liệu**. Cần:

1. Chọn khoảng lag **dựa trên cơ chế doanh nghiệp** và độ phân giải thời gian trước khi fit, ví dụ 0..4 tuần vì hành trình cân nhắc thường vài tuần.
2. Báo **toàn bộ bảng lag đã thử**, không giấu những lag thấp hoặc trái dấu.
3. Xem độ lớn hiệu ứng đi với **mẫu cặp nhỏ dần**.
4. Chọn lag trên **training period**, sau đó xác nhận trên **validation/test tuần tương lai**.
5. Nếu làm kiểm định nhiều hệ số, cân nhắc phương pháp multiple-testing thích hợp và phụ thuộc giữa lag tests.

**Không** có một quy tắc “tìm đỉnh CCF là tìm được thời gian ảnh hưởng thật”. Đỉnh chỉ là **ứng viên** để kiểm.

### 10.4. CCF chưa giải quyết autocorrelation

Chuỗi X được lập kế hoạch theo nhịp quảng cáo, nên `X_t` có thể có ACF rõ. Nếu Y cũng có pattern tương tự, CCF của X/Y có thể có nhiều đỉnh dù không có phản ứng độc lập qua từng lag. Cần thử:

- Kiểm CCF trên **residualized/detrended/seasonally adjusted series** theo method minh bạch.
- **Prewhitening** khi phù hợp và có đủ dữ liệu.
- Mô hình `Y_t` theo lag Y và lag X, rồi xem **incremental predictive value** của X.
- Kiểm residual ACF, stability và rolling-origin errors.

Đây là các bước tăng độ tin cậy **dự báo**; chưa nhận dạng nhân quả khi X bị quyết định bởi dự báo nhu cầu hoặc một yếu tố ẩn.

## 11. Python/pandas: tính lag và CCF theo quy ước rõ ràng

Code tự chứa sử dụng `pandas, numpy, matplotlib`; phần ACF/PACF phụ thuộc `statsmodels` (thư viện có thể thay đổi API, xem phiên bản môi trường khi chạy). Ví dụ dưới **không tải dữ liệu ngoài** và **không được thực thi trong quá trình soạn bài**; đây là code để học viên thử và đối chiếu.

### 11.1. Tạo chuỗi tuần liên tục, kiểm timezone và grain

```python
import math
import numpy as np
import pandas as pd

WEEKS = pd.date_range(
    "2026-09-07", periods=12, freq="W-MON",
    tz="Asia/Ho_Chi_Minh"
)
CONTACTS_000 = [4, 2, 7, 3, 6, 1, 8, 4, 5, 2, 9, 3]
REQUESTS = [55, 53, 63, 54, 73, 59, 67, 54, 74, 64, 64, 57]

df = pd.DataFrame({
    "contacts_000": CONTACTS_000,
    "qualified_requests": REQUESTS,
}, index=WEEKS)
df.index.name = "week_start_local"

assert len(df) == 12
assert df.index.is_unique
assert df.index.is_monotonic_increasing
assert df.index.tz is not None
assert df.index.to_series().diff().dropna().eq(
    pd.Timedelta(days=7)
).all()
assert not df.isna().any().any()
assert (df >= 0).all().all()
assert df.index[0].strftime("%Y-%m-%d") == "2026-09-07"
assert df.index[-1].strftime("%Y-%m-%d") == "2026-11-23"

# Không ép tuần mất dữ liệu thành 0.
# Nếu nguồn thiếu một thứ Hai, reindex theo weekly calendar
# trước khi shift, rồi quyết định missing policy.
print(df.to_string())
```

**Cách dùng khi dữ liệu thật:** lấy event timestamps đã chuẩn hóa, localize/convert theo metric contract trước khi group by tuần; `DataFrame` ở đây đã là kết quả aggregate tuần, không giả lập rằng chỉ cần group một event stream bất kỳ là đủ phân biệt duplicated contacts và qualified requests.

### 11.2. Tạo `lag(2)` và kiểm bằng vài cặp thủ công

```python
df["contacts_lag2"] = df["contacts_000"].shift(2)
pairs2 = df[[
    "contacts_lag2", "qualified_requests"
]].dropna()

assert len(pairs2) == 10
assert df["contacts_lag2"].isna().sum() == 2
assert pairs2.iloc[0].tolist() == [4.0, 63.0]
assert pairs2.iloc[2].tolist() == [7.0, 73.0]
assert pairs2.iloc[-1].tolist() == [2.0, 57.0]

lag2_corr = pairs2["contacts_lag2"].corr(
    pairs2["qualified_requests"]
)
assert math.isclose(
    lag2_corr, 0.982111109351645, abs_tol=1e-10
)
print("Lag +2 Pearson:", lag2_corr)
```

Ở code, `shift(2)` tạo **X tuần t−2** cạnh **Y tuần t**. Nếu dùng `df["qualified_requests"].shift(2).corr(df["contacts_000"])`, ta đang kiểm **Y quá khứ so X hiện tại**, chiều ngược lại. Hai phép không được ghi cùng nhãn.

### 11.3. Viết hàm CCF thủ công, báo cả n

```python
def pairwise_cross_corr(frame, k, x_col="contacts_000",
                        y_col="qualified_requests"):
    """
    k >= 0: X đi trước Y k tuần.
    Pair = (X_{t-k}, Y_t), trên chỉ số lịch đầy đủ.
    """
    if not isinstance(k, int) or k < 0:
        raise ValueError("k must be a nonnegative integer")
    pair = pd.concat([
        frame[x_col].shift(k).rename("x_lag_k"),
        frame[y_col].rename("y_now"),
    ], axis=1).dropna()
    n = len(pair)
    if (n < 3
        or pair["x_lag_k"].nunique() < 2
        or pair["y_now"].nunique() < 2):
        return {"lag_weeks": k, "n_pairs": n, "r": np.nan}
    return {
        "lag_weeks": k,
        "n_pairs": n,
        "r": float(pair["x_lag_k"].corr(pair["y_now"])),
    }

ccf_table = pd.DataFrame([
    pairwise_cross_corr(df, k)
    for k in range(5)
])

expected_r = {
    0: 0.5217136651212736,
    1: -0.6070114568663583,
    2: 0.982111109351645,
    3: -0.6403972162629897,
    4: 0.3968880092021552,
}
for row in ccf_table.itertuples(index=False):
    assert row.n_pairs == 12-row.lag_weeks
    assert math.isclose(
        row.r, expected_r[row.lag_weeks], abs_tol=1e-10
    )
assert ccf_table.loc[
    ccf_table["r"].abs().idxmax(), "lag_weeks"
] == 2
print(ccf_table.round({"r": 4}).to_string(index=False))
```

**Không** tự tin rằng “đỉnh ở lag2 có ý nghĩa thống kê” chỉ từ câu `idxmax`. Đây là thao tác **chọn đỉnh trong dữ liệu dựng**, không phải test độc lập; với dữ liệu thật phải giới hạn lag theo nghiệp vụ và kiểm out-of-sample.

### 11.4. Tự tương quan cùng chuỗi với Pearson pairwise

```python
def pairwise_acf(series, max_lag):
    result = []
    for k in range(1, max_lag+1):
        a = series.iloc[:-k]
        b = series.iloc[k:]
        # .to_numpy() bỏ index để hai lát không bị align lại
        # theo nhãn thời gian; mục tiêu là cặp X_t/X_{t+k}.
        r = float(np.corrcoef(a.to_numpy(),
                              b.to_numpy())[0, 1])
        result.append((k, len(a), r))
    return pd.DataFrame(
        result, columns=["lag", "n_pairs", "pairwise_r"]
    )

acf_x = pairwise_acf(df["contacts_000"], 4)
expected_x = [
    -0.7154925022006439,
     0.5161623296525004,
    -0.6297220174049021,
     0.9075157182157559,
]
assert np.allclose(
    acf_x["pairwise_r"].to_numpy(),
    np.array(expected_x),
    atol=1e-10
)
print(acf_x.round({"pairwise_r": 4}).to_string(index=False))

# Với statsmodels, acf dùng estimator/normalization khác
# pairwise Pearson nên không ép từng số trùng acf_x.
from statsmodels.tsa.stattools import acf, pacf

library_acf = acf(
    df["contacts_000"].to_numpy(),
    nlags=4, fft=False, adjusted=False
)
library_pacf = pacf(
    df["contacts_000"].to_numpy(),
    nlags=4, method="ywm"
)
assert len(library_acf) == 5   # k=0,...,4
assert len(library_pacf) == 5
assert np.isclose(library_acf[0], 1.0)
assert np.isclose(library_pacf[0], 1.0)
```

Một số chức năng `acf/pacf` áp điều chỉnh/normalization hoặc khoảng tin cậy mặc định; khi viết báo cáo phải nêu **phương pháp, lag.max, số quan sát và phiên bản thư viện**, không so chéo bảng pairwise như thể đó là cùng estimator.

### 11.5. Vẽ chuỗi và tương quan chéo với nhãn chiều rõ ràng

```python
import matplotlib.pyplot as plt

# Hai trục tung trên hai hàng để không dùng dual-axis gây hiểu nhầm.
fig, axes = plt.subplots(
    2, 1, figsize=(11, 6), sharex=True
)
axes[0].plot(df.index, df["contacts_000"], marker="o")
axes[0].set_ylabel("Tiếp cận (nghìn lượt)")
axes[0].set_title("X_t: lượt tiếp cận theo tuần")

axes[1].plot(df.index, df["qualified_requests"], marker="o")
axes[1].set_ylabel("Yêu cầu chất lượng (lượt)")
axes[1].set_title("Y_t: yêu cầu phát sinh theo tuần")
axes[1].set_xlabel("Tuần bắt đầu (Asia/Ho_Chi_Minh)")
fig.tight_layout()
plt.show()

# Biểu đồ lag correlation; ký hiệu +k: X đi trước Y k tuần.
fig, ax = plt.subplots(figsize=(9, 4))
ax.bar(
    ccf_table["lag_weeks"],
    ccf_table["r"],
    width=0.55,
)
ax.axhline(0, linewidth=1)
ax.set_xticks(ccf_table["lag_weeks"])
ax.set_ylim(-1.1, 1.1)
ax.set_ylabel("Pearson r (pairwise)")
ax.set_xlabel("Lag k tuần (+k: X đi trước Y)")
ax.set_title("Tương quan chéo theo lag — 12 tuần giả định")
for row in ccf_table.itertuples(index=False):
    ax.text(
        row.lag_weeks,
        row.r + (0.04 if row.r >= 0 else -0.08),
        f"r={row.r:+.3f}\nn={row.n_pairs}",
        ha="center",
        va=("bottom" if row.r >= 0 else "top"),
    )
fig.tight_layout()
plt.show()
```

Biểu đồ thứ hai **không có confidence bands** vì những band ngây thơ dựa trên độc lập có thể gây hiểu nhầm ở mẫu 12 tuần có autocorrelation. Nếu thêm dải bất định, phải xác định phương pháp ước lượng phù hợp và số lượng mẫu đủ cho suy luận.

## 12. Python/statsmodels: hồi quy lag và kiểm mô hình

### 12.1. Hồi quy đơn ở lag đã chọn

```python
import statsmodels.api as sm

reg_pairs = df[[
    "contacts_lag2", "qualified_requests"
]].dropna().copy()
X_reg = sm.add_constant(
    reg_pairs[["contacts_lag2"]],
    has_constant="add"
)
y_reg = reg_pairs["qualified_requests"]
ols = sm.OLS(y_reg, X_reg).fit()

assert math.isclose(
    float(ols.params["contacts_lag2"]),
    3.029411764705882, abs_tol=1e-8
)
assert math.isclose(
    float(ols.params["const"]),
    50.1764705882353, abs_tol=1e-8
)
assert math.isclose(
    float(ols.rsquared),
    0.9645422311119191, abs_tol=1e-8
)
print(ols.params)
print("Train R2:", ols.rsquared)
```

**Cần thận trọng:** `ols.summary()` có thể in p-values và standard errors mặc định dưới giả định mô hình. Ở ví dụ dựng rất ngắn với X tự tương quan, đừng trích chúng làm kết luận thống kê hợp lệ mà không phân tích residual và lỗi phụ thuộc. `R²≈0,9645` là **in-sample**, không thay cho kiểm forecasting.

### 12.2. Thêm lag Y và các covariates nếu câu hỏi dự báo đòi hỏi

Một cấu trúc mở rộng:

\[
Y_t=\alpha+\phi Y_{t-1}
+\beta_1X_{t-1}+\beta_2X_{t-2}
+\gamma^\top Z_t+\varepsilon_t.
\]

Trong đó `Z_t` là các yếu tố lịch/ngoại sinh phù hợp đã biết ở thời điểm dự báo. Nếu dự báo trước tuần t, biến `Z_t` phải **biết trước** hoặc có **forecast riêng**, không được nhét dữ liệu thực tế tuần t vào mô hình và gọi đó là dự báo.

Ví dụ code mô hình tuyến tính động:

```python
model_data = df[[
    "qualified_requests", "contacts_000"
]].copy()
model_data["y_lag1"] = (
    model_data["qualified_requests"].shift(1)
)
model_data["x_lag1"] = model_data["contacts_000"].shift(1)
model_data["x_lag2"] = model_data["contacts_000"].shift(2)
train_ready = model_data.dropna()

# Chỉ là minh họa ma trận biến; N=10 quá ngắn
# để kết luận model đa biến ổn định.
dynamic_fit = sm.OLS(
    train_ready["qualified_requests"],
    sm.add_constant(
        train_ready[["y_lag1", "x_lag1", "x_lag2"]],
        has_constant="add"
    )
).fit()
print("N quan sát fit minh họa:", len(train_ready))
print(dynamic_fit.params)
```

**Không mặc định mô hình nhiều feature tốt hơn** khi N=10; nó có thể overfit. Trong production cần đủ lịch sử, chọn bậc theo quy tắc, kiểm collinearity/residual/structural break, và so dự báo ngoài mẫu.

### 12.3. Kiểm residual ACF và Ljung–Box

```python
from statsmodels.stats.diagnostic import acorr_ljungbox

residuals = ols.resid
# Mẫu rất ngắn: test chỉ mang tính minh họa thao tác.
diagnostic = acorr_ljungbox(
    residuals, lags=[1, 2], return_df=True
)
print(diagnostic[["lb_stat", "lb_pvalue"]])
```

Không diễn giải `lb_pvalue>0,05` là bằng chứng residual hoàn toàn độc lập; với ít quan sát, power thấp. Nếu residual còn autocorrelation và mục tiêu là inference, OLS standard errors có thể sai; cân nhắc mô hình động/GLS/HAC phù hợp, hoặc block/bootstrap time series có giả định tương ứng.

## 13. Đánh giá dự báo theo rolling origin, không chia ngẫu nhiên tuần

### 13.1. Vì sao random train–test split gây leakage?

Nếu lấy dữ liệu tuần 1,3,5,7,9,11 để train và tuần 2,4,6,8,10,12 để test, mô hình có thể được fit trên **sự kiện xảy ra sau tuần test**. Việc này làm đánh giá dự báo phi thực tế, nhất là khi có trend/seasonality và tham số học từ tương lai.

**Rolling-origin evaluation** tuân trình tự:

```text
Train chỉ dùng các tuần <= origin.
Predict Y của tuần origin+1.
Tính lỗi khi Y thực tế tuần đó đã đóng.
Di chuyển origin tới tuần kế tiếp, mở rộng train.
Không fit lại scaler/detrender bằng dữ liệu test trước origin.
```

### 13.2. Python rolling-origin cho mô hình lag2 và naive

```python
from sklearn.metrics import mean_absolute_error

# Có đủ 5 cặp train đầu tiên tại origin=6 (0-based,
# nghĩa là tuần thứ 7); dự báo tuần thứ 8.
# Không ngẫu nhiên hoán vị thứ tự thời gian.
records = []
for origin in range(6, 11):
    observed_through_origin = df.iloc[:origin+1]
    train = observed_through_origin[[
        "contacts_lag2", "qualified_requests"
    ]].dropna()
    assert train.index.max() <= df.index[origin]
    assert len(train) >= 5

    fit = sm.OLS(
        train["qualified_requests"],
        sm.add_constant(
            train[["contacts_lag2"]],
            has_constant="add"
        )
    ).fit()

    target_idx = origin + 1
    # Forecast Y_{origin+1} dựa X_{(origin+1)-2}
    # = X_{origin-1}, đã biết khi kết thúc origin.
    x_available = float(df["contacts_000"].iloc[origin-1])
    x_pred = pd.DataFrame(
        {"const": [1.0], "contacts_lag2": [x_available]}
    )
    lag_forecast = float(fit.predict(x_pred).iloc[0])

    # Benchmark naive: giá trị Y của tuần origin.
    naive_forecast = float(
        df["qualified_requests"].iloc[origin]
    )
    observed_target = float(
        df["qualified_requests"].iloc[target_idx]
    )
    records.append({
        "forecast_origin_week": str(df.index[origin].date()),
        "target_week": str(df.index[target_idx].date()),
        "actual": observed_target,
        "pred_lag2": lag_forecast,
        "pred_naive": naive_forecast,
        "train_pairs": len(train),
    })

backtest = pd.DataFrame(records)
assert len(backtest) == 5
assert backtest["target_week"].is_unique
assert backtest["train_pairs"].tolist() == [5, 6, 7, 8, 9]

mae_lag2 = mean_absolute_error(
    backtest["actual"], backtest["pred_lag2"]
)
mae_naive = mean_absolute_error(
    backtest["actual"], backtest["pred_naive"]
)
print(backtest.to_string(index=False))
print("Lag2 MAE:", mae_lag2)
print("Naive MAE:", mae_naive)
```

**Không trình bày MAE của 5 dự báo giả định này như bằng chứng đủ mạnh rằng mô hình tốt hơn trong thực tế.** Mô hình được thử trên chuỗi đã được dựng theo lag2; cần dữ liệu thực nhiều kỳ, baseline mùa vụ hợp lý, forecast horizons, model-selection protocol và test set độc lập với chọn lag.

### 13.3. Nếu lag cũng được chọn từ dữ liệu thì phải chọn bên trong training

Code trên đã **chỉ định k=2 từ mục tiêu minh họa** trước backtest. Nếu trên dữ liệu thật định chọn k từ `0..4`:

1. Ở mỗi rolling origin, chỉ dùng **training** để chọn lag và tune model (có thể dùng nội bộ walk-forward validation).
2. Cố định lag/hyperparameters vừa chọn.
3. Dự báo tuần tiếp theo hoàn toàn chưa thấy.
4. Thu thập lỗi forecast ngoài mẫu, rồi mới tổng hợp.

Nếu quét toàn bộ 12 tuần, thấy lag2 tốt nhất, sau đó gọi chính 12 tuần đó là test thì kết quả đã bị **selection leakage**.

### 13.4. Một báo cáo dự báo đủ ý

```text
Forecast target: weekly qualified requests Y_t.
Feature lag: X_{t-2}, nghìn contacts.
Forecast origin: cuối tuần t-1, sau khi nguồn x/y tới đó đủ.
Horizon: 1 tuần.
Baseline: naive Y_{t-1}; thêm seasonal baseline khi đủ lịch.
Candidate lags: chọn trước 0..4 tuần nếu business process hỗ trợ.
Backtest: expanding-window / rolling-origin.
Metric: MAE (requests); cân nhắc RMSE nếu tail quan trọng.
Uncertainty: prediction interval đã kiểm coverage nếu triển khai.
Noncausal: predictive association only.
Data maturity: kiểm event ingestion/late qualified conversions.
```

**Đơn vị lỗi** phải khớp Y (số yêu cầu), không ghi MAE theo %. Nếu phân phối Y có nhiều tuần 0, metric phần trăm như MAPE có thể không xác định; cân nhắc MAE/MASE và metric phù hợp với quyết định nghiệp vụ.

## 14. R cơ bản: lag, ACF/PACF và tương quan chéo bằng cặp rõ chiều

Code dưới dùng **base R**, không tải dữ liệu hoặc cài package ngoài. Người học có thể chạy để so với Python. Trong source R, ta tự tạo `x_lag_k` rồi dùng `cor` nhằm **khóa quy ước “k dương là X dẫn Y”**. Không giả định rằng dấu lag trong `stats::ccf(x,y)` luôn khớp trực giác hoặc cùng chiều với mọi phiên bản tài liệu.

### 14.1. Chuỗi thời gian đều và hàm dịch

```r
week_start <- seq.Date(
  as.Date("2026-09-07"), by="7 days", length.out=12
)
x <- c(4,2,7,3,6,1,8,4,5,2,9,3)
y <- c(55,53,63,54,73,59,67,54,74,64,64,57)

d <- data.frame(
  week_start=week_start,
  contacts_000=x,
  qualified_requests=y
)
stopifnot(
  nrow(d)==12,
  length(unique(d$week_start))==12,
  all(as.numeric(diff(d$week_start))==7),
  !anyNA(d),
  all(d$contacts_000>=0),
  all(d$qualified_requests>=0)
)

# k>0: kết quả tại tuần t là x của t-k.
lag_vector <- function(z,k) {
  stopifnot(
    length(k)==1, is.finite(k),
    k==as.integer(k),k>=0,k<length(z)
  )
  if(k==0) return(as.numeric(z))
  c(rep(NA_real_,k),head(as.numeric(z),-k))
}

x_lag2 <- lag_vector(x,2)
stopifnot(
  all(is.na(x_lag2[1:2])),
  identical(as.numeric(x_lag2[3:5]),c(4,2,7))
)
print(data.frame(
  week_start=week_start,x=x,x_lag2=x_lag2,y=y
))
```

### 14.2. Correlation theo lag và số cặp

```r
lag_corr <- function(x,y,k) {
  stopifnot(length(x)==length(y))
  shifted <- lag_vector(x,k)
  keep <- complete.cases(shifted,y)
  n <- sum(keep)
  if (n<3 ||
      length(unique(shifted[keep]))<2 ||
      length(unique(y[keep]))<2) {
    return(c(n=n,r=NA_real_))
  }
  c(n=n,r=unname(cor(shifted[keep],y[keep])))
}

tab <- do.call(rbind,lapply(0:4,function(k) {
  c(k=k,lag_corr(x,y,k))
}))
rownames(tab) <- NULL
expected_n <- c(12,11,10,9,8)
expected_r <- c(
   0.5217136651212736,
  -0.6070114568663583,
   0.982111109351645,
  -0.6403972162629897,
   0.3968880092021552
)
stopifnot(
  all(tab[,"n"]==expected_n),
  all(abs(tab[,"r"]-expected_r)<1e-10),
  which.max(abs(tab[,"r"]))==3  # index3 = k2.
)
print(round(tab,4))

# Lag2: tính theo đúng cặp, mean sau khi drop NA.
pair <- data.frame(xlag2=lag_vector(x,2),y=y)
pair <- pair[complete.cases(pair),]
stopifnot(nrow(pair)==10)
stopifnot(abs(cor(pair$xlag2,pair$y)-0.9821111094)<1e-8)

fit <- lm(y~xlag2,data=pair)
stopifnot(
  abs(coef(fit)[["(Intercept)"]]-50.1764705882)<1e-8,
  abs(coef(fit)[["xlag2"]]-3.0294117647)<1e-8,
  abs(summary(fit)$r.squared-0.9645422311)<1e-8
)
print(coef(fit))
```

**Chú ý:** mỗi r trong bảng dùng **n=12−k** cặp. Nếu chuỗi thật có NA, `complete.cases` giảm `n` thêm; chỉ nên loại cặp thiếu sau khi đã hiểu **vì sao** thiếu, không dùng pairwise deletion để che pipeline lỗi.

### 14.3. ACF/PACF estimator của R và tự tính Pearson pairwise

```r
acf_library <- stats::acf(x,lag.max=4,plot=FALSE)
pacf_library <- stats::pacf(x,lag.max=4,plot=FALSE)
stopifnot(
  length(acf_library$acf)==5,  # lag0..lag4
  length(pacf_library$acf)==4 # PACF lag1..lag4
)

pearson_pairwise_acf <- function(z,k) {
  stopifnot(k>=1,k<length(z))
  cor(z[seq_len(length(z)-k)],z[(k+1):length(z)])
}
acfx <- vapply(1:4,function(k) {
  pearson_pairwise_acf(x,k)
},numeric(1))
expected <- c(
  -0.7154925022006439,
   0.5161623296525004,
  -0.6297220174049021,
   0.9075157182157559
)
stopifnot(all(abs(acfx-expected)<1e-10))

print(data.frame(lag=1:4,pairwise_acf=acfx))
print(acf_library$acf)
print(pacf_library$acf)
```

Hệ số trong `acf_library$acf` và `pairwise_acf` có thể khác ở mẫu ngắn vì công thức **normalization/de-meaning** khác; việc khác nhau không nhất thiết là lỗi dữ liệu.

### 14.4. Vẽ CCF và rolling-origin bằng base R

```r
# CCF thủ công với nhãn chiều rõ:
plot(
  0:4,tab[,"r"],type="h",lwd=8,
  ylim=c(-1,1),
  xlab="Lag k tuần (k dương: X trước Y)",
  ylab="Pearson r",
  main="CCF theo lag — dữ liệu 12 tuần giả định"
)
abline(h=0,col="gray50")
text(
  0:4,tab[,"r"],
  labels=sprintf("n=%d",as.integer(tab[,"n"])),
  pos=ifelse(tab[,"r"]>0,3,1),cex=.8
)

# Walk-forward: đầu tiên dùng tuần1..7 để dự báo tuần8.
# R index từ 1, target=origin+1, lag2 = x[origin-1].
pred_rows <- list()
for (origin in 7:11) {
  train <- data.frame(
    y=y[seq_len(origin)],
    xlag2=lag_vector(x,2)[seq_len(origin)]
  )
  trained <- lm(y~xlag2,data=train)
  known_xlag2 <- x[origin-1]
  pred <- as.numeric(predict(
    trained,newdata=data.frame(xlag2=known_xlag2)
  ))
  pred_rows[[length(pred_rows)+1L]] <- data.frame(
    origin=week_start[origin],
    target=week_start[origin+1],
    actual=y[origin+1],
    lag2_pred=pred,
    naive_pred=y[origin],
    train_pairs=origin-2
  )
}
predictions <- do.call(rbind,pred_rows)
stopifnot(
  nrow(predictions)==5,
  all(predictions$train_pairs==5:9)
)
mae_lag2 <- mean(abs(
  predictions$actual-predictions$lag2_pred
))
mae_naive <- mean(abs(
  predictions$actual-predictions$naive_pred
))
print(predictions)
cat("Lag2 MAE:",mae_lag2,
    " Naive MAE:",mae_naive,"\n")
```

Các số ở `predictions` là **đánh giá tuần sau** trên demo đã dựng, không phải kiểm định nhân quả. Cần lặp trên chuỗi thực nhiều tuần, tính interval, kiểm train-only transforms và các benchmark phù hợp.

## 15. SQL/PostgreSQL: ghép tuần t với tuần t+k bằng calendar key

Khi xây bảng phân tích trong warehouse, có thể dùng `LAG` cho một lag cố định hoặc **join theo calendar key** để tính nhiều lag. Ở đây SQL dùng `VALUES` giả định có 12 tuần liên tục; mã diễn giải đúng hướng **X tuần t đi trước Y tuần t+k**.

### 15.1. SQL tự chứa trả bảng lag0..4

```sql
-- PostgreSQL: X tính nghìn contacts; Y tính lượt requests.
-- Pair: (a.X tuần t, b.Y tuần t+k), với k >= 0.
WITH weekly(week_start,contacts_000,requests) AS (
    VALUES
      (DATE '2026-09-07',4::numeric,55::numeric),
      (DATE '2026-09-14',2::numeric,53::numeric),
      (DATE '2026-09-21',7::numeric,63::numeric),
      (DATE '2026-09-28',3::numeric,54::numeric),
      (DATE '2026-10-05',6::numeric,73::numeric),
      (DATE '2026-10-12',1::numeric,59::numeric),
      (DATE '2026-10-19',8::numeric,67::numeric),
      (DATE '2026-10-26',4::numeric,54::numeric),
      (DATE '2026-11-02',5::numeric,74::numeric),
      (DATE '2026-11-09',2::numeric,64::numeric),
      (DATE '2026-11-16',9::numeric,64::numeric),
      (DATE '2026-11-23',3::numeric,57::numeric)
),
lags AS (
    SELECT generate_series(0,4)::integer AS k
),
paired AS (
    SELECT
        l.k AS lag_weeks,
        a.week_start AS x_week_start,
        b.week_start AS y_week_start,
        a.contacts_000 AS x_value,
        b.requests AS y_value
    FROM lags l
    CROSS JOIN weekly a
    JOIN weekly b
      ON b.week_start=a.week_start+(7*l.k)
    WHERE a.contacts_000 IS NOT NULL
      AND b.requests IS NOT NULL
),
lag_summary AS (
    SELECT
        lag_weeks,
        COUNT(*) AS n_pairs,
        AVG(x_value) AS avg_x,
        AVG(y_value) AS avg_y,
        CORR(
            x_value::double precision,
            y_value::double precision
        ) AS pearson_r
    FROM paired
    GROUP BY lag_weeks
)
SELECT
    lag_weeks,
    n_pairs,
    ROUND(pearson_r::numeric,4) AS pearson_r,
    ROUND(avg_x,2) AS avg_x,
    ROUND(avg_y,2) AS avg_y
FROM lag_summary
ORDER BY lag_weeks;
```

**Kết quả kỳ vọng:**

| `lag_weeks` | `n_pairs` | `pearson_r` làm tròn 4 số |
|--:|--:|--:|
| 0 | 12 | **0,5217** |
| 1 | 11 | **−0,6070** |
| 2 | 10 | **0,9821** |
| 3 | 9 | **−0,6404** |
| 4 | 8 | **0,3969** |

**Không làm `LEFT JOIN` theo hàng thứ N** nếu không có calendar key. SQL dùng `b.week_start=a.week_start + 7*k` theo **ngày**, vì tuần đã được chuẩn hóa liên tục; thiếu tuần sẽ thiếu cặp rõ ràng thay vì tự dồn index.

### 15.2. SQL `LAG` cố định và so với Y hiện tại

```sql
-- Bản rút gọn minh họa.
-- Phải chạy trong ngữ cảnh có bảng weekly đã tạo ở trên
-- hoặc thay weekly bằng bảng tuần thật cùng grain.
WITH lagged AS (
    SELECT
        week_start,
        contacts_000,
        requests,
        LAG(contacts_000,2) OVER (
            ORDER BY week_start
        ) AS contacts_lag2
    FROM weekly
)
SELECT
    COUNT(*) FILTER (
        WHERE contacts_lag2 IS NOT NULL
          AND requests IS NOT NULL
    ) AS n_pairs,
    CORR(
        contacts_lag2::double precision,
        requests::double precision
    ) AS r_x_leads_y_2_weeks
FROM lagged;
```

Trong bảng mẫu **không khuyết tuần**, `LAG(contacts_000,2)` đúng với lùi hai tuần. Nếu bảng thật thiếu tuần, `LAG(...,2)` chỉ lùi **hai bản ghi có mặt**, không nhất thiết hai tuần lịch. Cách phòng tránh: tạo **complete weekly calendar** trước khi áp `LAG` hoặc join theo `week_start+14 days`.

### 15.3. Xây calendar tuần và giữ missing tách khỏi zero

```sql
-- Pattern PostgreSQL cho bảng weekly_counts thật:
-- weekly_counts(week_start,contacts_000,requests,
--               x_source_complete,y_source_complete)
-- Đây là skeleton, không chạy cùng CTE VALUES bên trên.
WITH calendar AS (
    SELECT gs::date AS week_start
    FROM generate_series(
        TIMESTAMP '2026-09-07 00:00:00',
        TIMESTAMP '2026-11-23 00:00:00',
        INTERVAL '7 days'
    ) AS gs
),
aligned AS (
    SELECT
        c.week_start,
        w.contacts_000,w.requests,
        w.x_source_complete,w.y_source_complete
    FROM calendar c
    LEFT JOIN weekly_counts w
      ON c.week_start=w.week_start
)
SELECT *
FROM aligned
ORDER BY week_start;
```

Chỉ áp `COALESCE(contacts_000,0)` khi biết chắc **nguồn hoàn chỉnh và metric thực sự bằng 0**. Nếu không có row vì ingestion outage, trạng thái là **missing**, không phải không có contacts. Phép tính CCF trên các `NA` phải đi kèm số cặp và nguyên nhân thiếu.

### 15.4. Không để event join nhân counts

Nguồn có thể có nhiều rows cho một lượt tiếp cận, nhiều phản hồi của cùng một yêu cầu và nhiều event đổi trạng thái chất lượng. Nếu join trực tiếp:

```text
contact_event × request_event → nguy cơ many-to-many join.

Đúng hơn:
  1. Dedup contacts ở grain eligible_contact_id.
  2. Dedup qualified request ở grain request_id/qualifying rule.
  3. Aggregate X_t và Y_t RIÊNG theo local week_start.
  4. Join hai bảng weekly 1-to-1 theo calendar key.
  5. QA total counts, missing weeks, late events, rule versions.
```

Nếu `Y` được xác định bởi trạng thái đạt chất lượng **sau vài ngày**, cửa sổ tuần mới có thể chưa chín. Phải xác định outcome measurement maturity trước khi coi tuần gần nhất là Y bằng 0 hoặc giảm đột ngột.

### 15.5. Index và tính tái lập

Trong production, một khóa hữu ích cho bảng tuần là:

```text
(market_id, channel_id, week_start_local, metric_version,
 as_of_version)
```

Không tạo cả hai chiều lag trong cùng một câu truy vấn mà không đặt nhãn; cần lưu `lag_weeks`, `direction="X_LEADS_Y"` và `n_pairs`. Cũng nên lưu time zone, grain, đối tượng eligibility, event completeness, training window và code version để số liệu có thể được tái tính.

## 16. Mối liên hệ giữa các chuỗi, Granger và thiết kế nhân quả

### 16.1. “Granger-causes” là thuật ngữ dự báo, không tự là tác động nhân quả

Trong mô hình tuyến tính hai biến, kiểm định Granger thường hỏi:

> “Sau khi đã sử dụng các lag của Y, liệu các lag quá khứ của X có giúp dự đoán Y trong phạm vi mô hình hay không?”

Nếu có, ta nói **X có thông tin dự báo tăng thêm cho Y** theo lag, specification và mẫu được dùng. Một kết quả “Granger-causes” không loại bỏ:

- Common drivers Z chưa được đưa vào;
- Marketing điều chỉnh X dựa trên nhu cầu Y dự kiến;
- Lags bị bỏ sót hoặc structural breaks;
- Mùa vụ/trend gây spurious predictability;
- Feedback hai chiều và measurement errors.

Trong ứng dụng DATA_ANALYTICS, **“X giúp dự báo Y” khác “tăng X sẽ khiến Y tăng”**. Nếu câu hỏi là lợi ích ngân sách marketing tăng thêm, cần randomization/holdout hoặc thiết kế causal identification có thể kiểm tra giả định.

### 16.2. Một dạng distributed lag rõ nghĩa

Nếu một hành vi có thể xuất hiện sau nhiều tuần:

\[
Y_t=\alpha+\sum_{j=0}^{K}\beta_j X_{t-j}
+\sum_{\ell=1}^{p}\phi_{\ell}Y_{t-\ell}
+\gamma^\top Z_t+\varepsilon_t.
\]

- `\beta_j` phản ánh mối liên hệ cận biên có điều kiện trong specification khi giữ các biến khác cố định.
- Tổng `\sum_j\beta_j` đôi khi được gọi cumulative distributed-lag association; **chỉ có diễn giải causal** khi điều kiện nhận dạng/giả định phù hợp, xử lý phản hồi/đồng biến và không có confounding.
- Các lag X gần nhau có thể rất tương quan, làm hệ số `\beta_j` riêng lẻ bất ổn.
- Khi K lớn và N nhỏ, overfit nặng; cân nhắc regularization, lag shape constraints và tuning qua rolling-origin.

Trong bộ ví dụ N=12, **không** nên fit 10 lags và kết luận từng hệ số. Một mô hình đơn lag2 minh họa toán là đủ.

### 16.3. Tín hiệu phản ứng doanh nghiệp có thể thay đổi theo phân khúc

Nếu khách hàng doanh nghiệp có chu kỳ mua 4 tuần còn khách hàng cá nhân 1 tuần, CCF gộp có thể có hai đỉnh hoặc một đỉnh yếu. Nên phân tích:

- Thị trường/vùng có lịch chiến dịch tương đương;
- Kênh email, in-app, quảng cáo trả phí;
- New vs returning leads, product tiers;
- Eligibility cohort, quy tắc dedup identity;
- Days from exposure to response khi có event-level linkage và chính sách quyền riêng tư phù hợp.

Lưu ý **phân nhóm theo kết quả sau treatment** có thể tạo selection bias nếu mục tiêu causal effect. Với mục tiêu mô tả, vẫn phải viết rõ các nhóm được định nghĩa tại thời điểm nào.

### 16.4. Lỗi dễ mắc khi áp CCF để chọn ngân sách

Một analyst thấy r lag2=0,982 và viết:

> “Tăng thêm 1.000 contacts hôm nay chắc chắn tạo thêm 3 yêu cầu sau hai tuần.”

Kết luận này **không được hỗ trợ**. Hệ số `3,029` từ OLS giả định là **mối liên hệ tuyến tính của dữ liệu dựng**, không được nhận dạng causal. Trong dữ liệu thật, thay ngân sách có thể:

- Chạm nhóm người kém phù hợp, khiến conversion rate giảm;
- Thay đổi phân bổ giữa các kênh và audience;
- Gây saturation, delayed effects ở nhiều lag;
- Bị quyết định bởi forecast demand ban đầu;
- Khiến Y đo được thay đổi do quy tắc qualification/sales capacity chứ không phải nhu cầu.

**Khuyến nghị phù hợp:** dùng lag2 như **giả thuyết hữu ích để lập forecast thí điểm**, rồi đo độ chính xác ngoài mẫu và/hoặc làm experiment để xác định tác động tăng thêm nếu cần quyết định đầu tư.

## 17. Bài tập tự kiểm tra: tương quan chéo trên tám ngày

**Tình huống độc lập** với bộ 12 tuần X/Y ở trên. Không ghép hai bộ dữ liệu vào một chuỗi hoặc cộng các chỉ số với nhau.

Một đội hỗ trợ thử ghi nhận:

- `A_t`: số **chục thông báo chủ động** gửi trong ngày t.
- `B_t`: số **yêu cầu hỏi đáp đạt tiêu chí** trong ngày t.
- Khoảng quan sát gồm **8 ngày liên tiếp, từ 02/11 đến 09/11/2026**, xác định theo `Asia/Ho_Chi_Minh`.
- `day_start` là ngày lịch địa phương, mỗi ngày có đúng một hàng nguồn đã kiểm chất lượng.
- Toàn bộ số liệu là **giả định để học**, không phải dữ liệu một doanh nghiệp thật.
- Quy ước trong bài tập: `r_k=corr(A_t,B_{t+k})`; k dương nghĩa **thông báo đi trước yêu cầu** k ngày.
- Chỉ thử **k=0,1,2,3 ngày**, không thêm lag sau khi đã xem kết quả.
- Snapshot **10/11/2026 00:00 địa phương**, giả định số liệu tám ngày đã chốt và các yêu cầu đủ điều kiện đã được phân loại đầy đủ.

### 17.1. Bảng dữ liệu

| Ngày t | `day_start` | `A_t` (chục thông báo) | `B_t` (yêu cầu) |
|--:|:--|--:|--:|
| 1 | **02/11/2026** | **2** | **11** |
| 2 | **03/11/2026** | **5** | **15** |
| 3 | **04/11/2026** | **1** | **19** |
| 4 | **05/11/2026** | **6** | **12** |
| 5 | **06/11/2026** | **3** | **23** |
| 6 | **07/11/2026** | **7** | **16** |
| 7 | **08/11/2026** | **4** | **24** |
| 8 | **09/11/2026** | **8** | **18** |

Hai nguồn đã được gộp theo ngày và có đủ 8 hàng; dữ liệu bài tập không thêm missing. Một cửa sổ có **cuối tuần**; khi ứng dụng thật cần kiểm ảnh hưởng thứ trong tuần đến hai chuỗi, không mặc định correlation phản ánh phản ứng hành vi.

### 17.2. Câu hỏi

1. Một hàng dữ liệu là đơn vị nào? `A_t,B_t` có đơn vị khác nhau ra sao? Vì sao không so trực tiếp tổng số thông báo với tổng yêu cầu như một tỷ lệ conversion nhân quả?
2. Ghi chuỗi **`A_{t-1}`** khi t chạy từ 1..8. Tạo bảng các cặp cho lag **+1 ngày**, chỉ rõ các cặp bị loại.
3. Tính `n_k` cho k=0,1,2,3. Nếu ba ngày đầu của `A` bị missing vì log không có, số cặp có thể giảm ra sao?
4. Tính **Pearson correlation** của lag0, lag1, lag2, lag3; lag nào có `|r|` lớn nhất? Có được chọn lag mà không có kiểm chứng ngoài mẫu không?
5. Với lag1, tính **mean(A cặp), mean(B cặp), tổng tích lệch tâm, hai tổng bình phương lệch tâm** và hệ số r bằng tay.
6. Fit hồi quy đơn có chặn `B_t=\alpha+\beta A_{t-1}+\varepsilon_t` trên các cặp lag1; tìm slope, intercept và `R²` trong mẫu (làm tròn hợp lý).
7. Một analyst đặt `B_t.shift(1).corr(A_t)` rồi ghi “A đi trước B một ngày”. Phép đó có đúng chiều không? Viết phép tương đương đúng trong pandas.
8. Nếu tạo dự báo `B_9` ở cuối ngày 8 bằng hồi quy lag1 vừa fit, dùng A ngày nào và dự báo điểm xấp xỉ bao nhiêu? Chỉ ra một hạn chế của dự báo này.
9. Vì sao correlation lag1 rất cao chưa chứng minh **gửi thêm 10 thông báo làm tăng bao nhiêu yêu cầu**? Nêu tối thiểu ba khả năng confounding hoặc sai lệch.
10. Nếu ngày 07/11 không có row vì pipeline lỗi, có nên xóa ngày đó rồi chạy `shift(1)` không? Đề xuất quy trình đúng.
11. Thiết kế một **backtest theo thời gian** và một benchmark ít phức tạp để đánh giá liệu A lag1 cải thiện dự báo B.
12. Viết kết luận ngắn **3–5 câu** cho trưởng nhóm: lag tốt nhất trong dữ liệu, số cặp, giới hạn và việc nên làm tiếp.

**Tự giải trước khi xem phần sau:** dùng đúng `r_k=corr(A_t,B_{t+k})` và tính trung bình **trên mẫu cặp** của từng lag; đừng dùng toàn bộ mean của tám ngày cho riêng lag1.

## 18. Đáp án bài tập và phép kiểm lại

### 18.1. Cấp độ dữ liệu, cặp và số lượng cặp

**1.** Một dòng là **một ngày lịch địa phương**, không phải một thông báo hay một yêu cầu. `A` đo **chục thông báo**, `B` đo **yêu cầu chất lượng**. Chúng có thể đến từ hai tập người khác nhau hoặc một người có nhiều thông báo; một tỷ lệ conversion người/đơn vị cần **identity linkage, eligibility, cohort và attribution window**, không thể lấy `SUM(B)/SUM(A)` rồi coi là causal conversion rate.

**2.** Dịch A một ngày về quá khứ:

| t | `A_t` | `A_{t-1}` | `B_t` | Cặp lag+1 |
|--:|--:|--:|--:|:--|
| 1 | 2 | **NA** | 11 | **Không có A ngày 0** |
| 2 | 5 | **2** | 15 | (2, 15) |
| 3 | 1 | **5** | 19 | (5, 19) |
| 4 | 6 | **1** | 12 | (1, 12) |
| 5 | 3 | **6** | 23 | (6, 23) |
| 6 | 7 | **3** | 16 | (3, 16) |
| 7 | 4 | **7** | 24 | (7, 24) |
| 8 | 8 | **4** | 18 | (4, 18) |

**3.** Nếu đủ tám ngày:

```text
k0: n=8 (ngày1..8 với chính nó).
k1: n=7 (A1..7 với B2..8).
k2: n=6 (A1..6 với B3..8).
k3: n=5 (A1..5 với B4..8).
```

Nếu A của các ngày 1,2,3 không quan sát được thật:

- Ở lag0, cặp ngày1–3 bị loại: còn **5 cặp**.
- Ở lag1, A1–A3 không có nên chỉ còn A4..A7 ghép B5..B8: **4 cặp**.
- Ở lag2, A4..A6 với B6..B8: **3 cặp**.
- Ở lag3, A4..A5 với B7..B8: **2 cặp**, quá ít để tin vào hệ số r theo chính sách `n≥3` dùng trong bài.

Những số này chỉ giả định **B đầy đủ**. Khi nhiều tuần/ngày mất nguồn cả X lẫn Y, đếm lại các cặp `complete cases` thực thay vì chỉ dùng công thức `N-k`.

### 18.2. Bảng Pearson theo lag

**4.** Hệ số từ các cặp của bộ dữ liệu bài tập:

| Lag k, A dẫn B | Số cặp | Pearson r xấp xỉ |
|--:|--:|--:|
| **0 ngày** | **8** | **−0,1485** |
| **1 ngày** | **7** | **+0,9872** |
| **2 ngày** | **6** | **−0,6257** |
| **3 ngày** | **5** | **+0,8909** |

Trong phạm vi k=0..3 của bộ dữ liệu này, **|r| cao nhất tại lag+1 (0,9872)**. Lag3 cũng tương đối cao nhưng chỉ có 5 cặp, có thể phản ánh nhịp dao động, nên cần nhiều ngày hơn và thử validation tuần/days tương lai.

### 18.3. Tính tay Pearson lag1

**5.** Với:

```text
A trước 1 ngày = [2,5,1,6,3,7,4]
B cùng hàng   = [15,19,12,23,16,24,18]

n=7.
Sum A = 28; mean A = 28/7 = 4.
Sum B = 127; mean B = 127/7 ≈ 18,142857.

Sum[(A-4)(B-127/7)]    = 55.
Sum[(A-4)^2]           = 28.
Sum[(B-127/7)^2]       = 776/7 ≈ 110,857143.
```

\[
r_1=\frac{55}{\sqrt{28\times(776/7)}}
=\frac{55}{\sqrt{3104}}
\approx\boxed{0,9872}.
\]

**Không** báo “98,72% yêu cầu được giải thích bởi A”. `r` là tương quan không đơn vị. Hệ số xác định hồi quy đơn có chặn là `R²=r²≈97,45\%` **trong mẫu minh họa**, nhưng cũng không phải tỷ lệ chuyển đổi/tác động causal.

### 18.4. Hồi quy, chiều lag và dự báo

**6.** Hồi quy OLS trên đúng 7 cặp:

\[
\hat\beta=\frac{55}{28}\approx1,964286,
\]

\[
\hat\alpha=\frac{127}{7}
-\frac{55}{28}\times4
=\frac{72}{7}\approx10,285714.
\]

\[
\boxed{\widehat B_t=10,285714+1,964286A_{t-1}},
\qquad
R^2\approx0,97455.
\]

**Đơn vị slope:** yêu cầu trên **một chục thông báo** trong dữ liệu. Không tự viết “một thông báo tạo gần hai yêu cầu” — sai đơn vị và sai quan hệ nhân quả.

**7.** `B.shift(1).corr(A)` tạo **B quá khứ** cạnh **A hiện tại**, có nghĩa **B dẫn A**, **không** là A dẫn B. Với chuỗi đã regular:

```python
df["A_lag1"] = df["A"].shift(1)
r = df["A_lag1"].corr(df["B"])
# Tương đương: df["A"].shift(1).corr(df["B"])
```

**8.** Dự báo B ngày 9 dùng **A ngày 8 = 8 chục thông báo**, không dùng A ngày 9 chưa biết ở forecast origin cuối ngày8:

\[
\widehat B_9
=10,285714+1,964286\times8
=\boxed{26\ \text{yêu cầu}}.
\]

**Hạn chế:** giá trị A=8 **cao hơn** các A1..A7 đã dùng để fit (max=7), nên đây là **ngoại suy nhẹ**; mẫu 7 cặp rất nhỏ, chưa có prediction interval, chưa điều chỉnh ngày trong tuần và chưa kiểm out-of-sample.

### 18.5. Diễn giải, thiếu ngày và backtest

**9.** Correlation cao chưa chứng minh tác động:

- Doanh nghiệp có thể tăng A vào ngày **dự kiến nhu cầu B cao**, gây endogeneity.
- Cả A và B có thể chịu tác động của **ngày trong tuần, release hoặc thời tiết**, không do nhau.
- Một yêu cầu có thể phát sinh vì nhiều thông báo từ nhiều kênh, dữ liệu thiếu **link customer/exposure→outcome**.
- Chuỗi A dao động xen kẽ, làm nhiều lag có correlation lớn do mẫu ngắn.
- Chất lượng phân loại B có thể thay đổi do quy trình khác, không phải phản ứng của khách.

**10.** Nếu ngày 07/11 không có row do outage, **không xóa ngày đó rồi shift theo hàng còn sót**: khi ấy “lag1” có thể là **hai ngày lịch** quanh lỗ hổng. Đúng hơn, giữ index ngày liên tục, để `A_6=NA`, đánh dấu `DATA_ISSUE`, đối soát nguồn/backfill khi có dữ liệu; tại thời điểm chưa sửa, tính r chỉ trên **cặp không thiếu** và báo n thực tế. Chỉ điền A=0 khi xác minh thật sự có 0 thông báo, không phải thiếu ingest.

**11.** Backtest đơn giản:

```text
Train ban đầu: ngày 1..5 (lag1 có 4 cặp).
Forecast origin: cuối ngày 5; dự báo B6 từ A5.
Mở rộng train đến ngày 6; dự báo B7 từ A6.
Mở rộng train đến ngày 7; dự báo B8 từ A7.

Baseline: dự báo B_{t+1}=B_t hoặc mean B chỉ từ train.
Metric: MAE (số yêu cầu), báo từng forecast và horizon.
Không lấy B6,B7,B8 để chọn lag trước khi đánh giá.
Không fit scaler/seasonality bằng ngày tương lai.
```

Mẫu backtest chỉ ba điểm dự báo, **không đủ** làm kết luận production; ví dụ chỉ thể hiện **phương pháp không rò rỉ tương lai**.

**12. Kết luận mẫu:**

> “Trên bộ số giả định tám ngày, tương quan theo chiều A trước B đạt cao nhất ở **lag+1 ngày, r≈0,987** với **7 cặp hợp lệ**; hồi quy đơn có chặn cho hệ số khoảng **1,96 yêu cầu/chục thông báo** trong mẫu. Nhưng chuỗi rất ngắn, có ngày cuối tuần và nhịp dao động, nên không thể nói tăng A chắc gây tăng B. Cần mở rộng lịch sử, kiểm nguồn thiếu ngày, kiểm ACF/seasonality và đánh giá rolling-origin với baseline trước khi đưa ra dự báo hoặc thay ngân sách.”

### 18.6. Python thuần để tự kiểm đáp án bài tập

```python
from math import sqrt, isclose
from statistics import mean

# Bài tập độc lập, 8 NGÀY, không ghép 12 TUẦN chính.
A = [2,5,1,6,3,7,4,8]
B = [11,15,19,12,23,16,24,18]

def corr_at_lag(a,b,k):
    if not (0 <= k < len(a)):
        raise ValueError("invalid lag")
    assert len(a)==len(b)
    aa = a if k==0 else a[:-k]
    bb = b[k:]
    assert len(aa)==len(bb)
    ma,mb = mean(aa),mean(bb)
    ssx = sum((v-ma)**2 for v in aa)
    ssy = sum((v-mb)**2 for v in bb)
    covsum = sum(
        (u-ma)*(v-mb) for u,v in zip(aa,bb)
    )
    if len(aa)<3 or ssx==0 or ssy==0:
        return len(aa), float("nan")
    return len(aa),covsum/sqrt(ssx*ssy)

expected = {
    0: (8,-0.1484880158766365),
    1: (7, 0.9871924680993899),
    2: (6,-0.6257306371732325),
    3: (5, 0.8908975387810608),
}
for k,(n_expected,r_expected) in expected.items():
    n,r = corr_at_lag(A,B,k)
    assert n==n_expected
    assert isclose(r,r_expected,abs_tol=1e-10)

lag1_x = A[:-1]  # A1..A7
lag1_y = B[1:]   # B2..B8
mx,my = mean(lag1_x),mean(lag1_y)
ssx = sum((x-mx)**2 for x in lag1_x)
ssy = sum((y-my)**2 for y in lag1_y)
cross = sum(
    (x-mx)*(y-my)
    for x,y in zip(lag1_x,lag1_y)
)
assert isclose(mx,4.0)
assert isclose(my,127/7)
assert isclose(ssx,28)
assert isclose(ssy,776/7)
assert isclose(cross,55)

slope = cross/ssx
intercept = my-slope*mx
forecast_B9 = intercept+slope*A[7]
assert isclose(slope,55/28)
assert isclose(intercept,72/7)
assert isclose(forecast_B9,26.0)
print("Best specified lag=+1 day, r=",expected[1][1])
print("OLS slope:",slope," intercept:",intercept)
print("Point forecast B9 (illustrative):",forecast_B9)
```

## 19. Checklist phân tích tự tương quan và quan hệ giữa hai chuỗi

- [ ] **Câu hỏi rõ:** mô tả phụ thuộc, khám phá độ trễ, forecast hay ước lượng **causal effect**? Không dùng công cụ dự báo như bằng chứng nhân quả.
- [ ] Hai chuỗi có **grain** đồng nhất hoặc phép ghép thời gian có ý nghĩa; không trộn ngày và tuần không có aggregation contract.
- [ ] Chốt **thời gian địa phương, timezone, tuần bắt đầu, khoảng [start,end)** và thời điểm **as-of**.
- [ ] Mỗi ngày/tuần có **một hàng**, time index đều; không shift trên bảng thiếu kỳ chưa reindex.
- [ ] Phân biệt **0 sự kiện thực** với **NA vì thiếu dữ liệu/đến muộn**, có heartbeat/watermark khi cần.
- [ ] Kiểm eligibility, dedup, unique event identity, metric versions, data maturity và outcome attribution window.
- [ ] Ghi rõ `X_t` và `Y_t` đo gì, đơn vị nào, có phải cùng nhóm đối tượng không.
- [ ] Định nghĩa trước **chiều lag**: `r_k=corr(X_t,Y_{t+k})`, k dương X đi trước Y; kiểm cặp tay một lag.
- [ ] Ở mỗi lag, báo **r và n cặp**, cách xử lý missing và cửa sổ thời gian.
- [ ] Tránh gán các cặp không có lịch sử vào `0`; giữ NA và báo boundary effects.
- [ ] Kiểm **ACF và PACF** của chuỗi, nêu phương pháp/estimator (pairwise Pearson hoặc thư viện).
- [ ] Vẽ series levels, scatter lagged pairs và CCF với dấu/đơn vị/trục rõ.
- [ ] Kiểm trend, seasonality, regime shift, holiday, promotions, outages và common drivers có thể tạo correlation giả.
- [ ] Nếu dùng differencing/seasonal adjustment, nói rõ hệ số trên **levels hay changes/residuals**.
- [ ] Nếu áp **prewhitening**, trình bày bộ lọc X và cách dùng cùng filter cho Y, không fit bằng test future.
- [ ] Không quét hàng chục lag rồi chỉ khoe đỉnh cao nhất; giới hạn lag theo logic nghiệp vụ và kiểm nhiều phép thử.
- [ ] Tính mẫu cặp và kích thước mẫu đủ; không coi n=8 như một mô hình được xác nhận.
- [ ] Không dùng CI/p-value Pearson i.i.d cho phụ thuộc chuỗi mà chưa kiểm điều kiện; cân nhắc time-series robust inference.
- [ ] Kiểm residual dependence sau mô hình và so với baseline forecasting hợp lý.
- [ ] Chốt **forecast origin, horizon và feature availability**; không dùng contemporaneous target-week values chưa có tại thời điểm dự báo.
- [ ] Dùng **rolling-origin/backtesting** thay cho random shuffle split; chọn lag và biến đổi **chỉ trong train**.
- [ ] Lưu model/specification/version, as-of, time window, cặp hợp lệ, diagnostics và forecast errors để tái chạy.
- [ ] Nếu X và Y khác phân khúc/kênh, đánh giá aggregation và heterogeneity; không gộp bừa và suy Simpson's paradox.
- [ ] Khi có phân nhóm theo hành vi sau chiến dịch, ghi rủi ro selection/post-treatment conditioning nếu mục tiêu causal.
- [ ] Diễn giải “Granger” là thông tin **dự báo có điều kiện**, không tự là causality.
- [ ] Nếu quyết định tăng ngân sách, phân biệt **liên hệ lịch sử**, **dự báo** và **incremental lift** cần thiết kế phù hợp.
- [ ] Báo rõ các giới hạn: độ ngắn chuỗi, autocorrelation, mô hình không ổn định, missing, data delay và common shock.

**Ghi nhớ:** Tự tương quan hỏi **một chuỗi liên hệ với chính nó sau k kỳ ra sao**; tương quan chéo hỏi **hai chuỗi liên hệ với nhau ở những khoảng cách thời gian nào**. Với quy ước của bài `r_k=corr(X_t,Y_{t+k})`, lag dương là **X đi trước Y**. Trong 12 tuần giả định, hệ số cao nhất trong k=0..4 nằm ở **lag+2 tuần, r≈0,982 trên 10 cặp**, bởi dữ liệu được cố ý dựng theo `Y_t=50+3X_{t-2}+\varepsilon_t`. DATA_ANALYTICS dùng ACF/PACF/CCF để hình thành giả thuyết, kiểm lựa chọn lag và dự báo có kỷ luật, nhưng **không dùng correlation hay Granger để tự nhận đã chứng minh tác động nhân quả**; độ tin cậy phải đến từ dữ liệu đầy đủ, phương pháp nhất quán, backtest ngoài mẫu và thiết kế đánh giá phù hợp.
