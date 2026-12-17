# Nhận diện nghịch lý Simpson khi tổng hợp qua nhiều nhóm

> **Chương:** Khám phá dữ liệu  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** nhận diện tình huống kết luận trên số liệu gộp đảo chiều so với kết luận ở từng phân nhóm; giải thích vai trò của tỷ trọng nhóm và mẫu số; dùng bảng chéo, chuẩn hóa tỷ trọng và mã Python/R để kiểm tra; phân biệt mô tả thống kê với kết luận nhân quả.

## 1. Một kết luận “A tốt hơn B” có thể đảo chiều khi phân nhóm

Nhóm tăng trưởng so sánh hiệu quả **hai chiến dịch A và B** bằng tỷ lệ người mua hàng. Báo cáo gộp cho thấy A có tỷ lệ mua cao hơn B. Nhưng khi tách riêng nhóm khách hàng **có ý định mua cao** và **có ý định mua thấp**, kết quả lại cho thấy **B cao hơn A trong cả hai nhóm**.

Đây là một biểu hiện của **nghịch lý Simpson (Simpson's paradox)**: xu hướng hoặc thứ tự so sánh xuất hiện trong các nhóm riêng có thể **đảo chiều khi gộp nhóm**, do phân bố trọng số của các nhóm khác nhau giữa các đối tượng so sánh.

Nghe có vẻ mâu thuẫn, nhưng **không có phép tính nào sai**. Các tỷ lệ đang mô tả **những hỗn hợp người dùng khác nhau**:

- Tỷ lệ **gộp** của A lấy tất cả người nhận chiến dịch A làm mẫu số.
- Tỷ lệ **gộp** của B lấy tất cả người nhận chiến dịch B làm mẫu số.
- Tỷ lệ **trong từng phân nhóm** so A và B ở một mức ý định mua tương tự, nhưng vẫn chỉ là so sánh mô tả nếu dữ liệu không đến từ một thiết kế nhận diện nhân quả.

Nghịch lý này quan trọng với DATA_ANALYTICS vì khuyến nghị “đẩy toàn bộ ngân sách sang A” có thể khác hẳn khuyến nghị sau khi kiểm tra **cơ cấu khách hàng**. Việc phải làm đầu tiên là **xác định đúng tổng thể, mẫu số và chiều phân nhóm hợp lý**, không phải lập tức chọn một trong hai con số để tin.

## 2. Tập dữ liệu giả định và định nghĩa KPI

**Câu hỏi kinh doanh:** Trong một đợt gửi thông điệp từ **01–07/11/2026**, chiến dịch A hay B có tỷ lệ người mua hàng cao hơn?

Quy ước độc lập của ví dụ:

1. Một bản ghi gốc là **một người được gửi đúng một trong hai chiến dịch** trong kỳ. Mỗi người được tính **một lần**; không tính số lần mở thông điệp làm mẫu số.
2. `converted = 1` nếu người đó có ít nhất một đơn thành công **trong vòng 7 ngày sau lần gửi**, ngược lại bằng 0. Giả sử mọi người đều đã được theo dõi **đủ 7 ngày** và dữ liệu đã hoàn tất tại thời điểm phân tích.
3. Nhóm `Cao`/`Thấp` là mức **ý định mua đo từ hành vi trước thời điểm gửi**, áp cùng một quy tắc cho A và B; không được phân nhóm dựa vào hành vi sau khi xem chiến dịch.
4. Đây là **so sánh quan sát**, các chiến dịch được gửi tới các cơ cấu khách hàng khác nhau, **không phải thử nghiệm ngẫu nhiên**. Vì thế tỷ lệ quan sát chưa thể dùng để kết luận A hay B **gây ra** nhiều lượt mua hơn.
5. Không có người trùng, kết quả thiếu, lỗi phân loại hoặc nhóm thứ ba trong **bộ số liệu học tập**. Đây là dữ liệu minh họa, không phải dữ liệu của một doanh nghiệp thực.

**Bảng dữ liệu đầu vào đã tổng hợp theo chiến dịch và ý định mua:**

| Chiến dịch | Ý định mua trước gửi | Số người được gửi | Số người mua trong 7 ngày | Tỷ lệ mua trong nhóm |
|:--|:--|--:|--:|--:|
| A | Cao | **100** | **80** | **80,00%** |
| A | Thấp | **100** | **15** | **15,00%** |
| B | Cao | **50** | **45** | **90,00%** |
| B | Thấp | **200** | **40** | **20,00%** |
| **Tổng** | — | **450** | **180** | **40,00% trên tất cả 450 người** |

Trên bảng này, không được lấy trung bình `(80% + 15%) / 2` để gọi là tỷ lệ của A nếu chưa xác nhận hai nhóm có trọng số như nhau. Trường hợp A tình cờ có hai nhóm cùng 100 người nên phép trung bình ấy trùng tỷ lệ gộp A; với B thì không.

## 3. Nhận diện sự đảo chiều bằng hai phép tính

### 3.1. Bước một: tính KPI **gộp** đúng theo số người

Gộp tất cả người của từng chiến dịch, chưa phân nhóm:

| Chiến dịch | Tổng người được gửi | Tổng người mua | Tỷ lệ mua gộp |
|:--|--:|--:|--:|
| A | 100 + 100 = **200** | 80 + 15 = **95** | **95/200 = 47,50%** |
| B | 50 + 200 = **250** | 45 + 40 = **85** | **85/250 = 34,00%** |

Nếu chỉ nhìn bảng này:

```text
Chênh lệch gộp A − B = 47,50% − 34,00% = +13,50 điểm phần trăm.
```

Một bản tóm tắt thiếu phân nhóm có thể viết “chiến dịch A tốt hơn B 13,5 điểm phần trăm”. Về mặt **mô tả tỷ lệ trên các nhóm người thực tế đã nhận**, phép trừ này đúng. Nhưng nó **chưa so hai chiến dịch trên cùng cơ cấu ý định mua**.

### 3.2. Bước hai: tách theo ý định mua có từ trước

| Nhóm ý định mua | Tỷ lệ A | Tỷ lệ B | Chênh lệch A − B |
|:--|--:|--:|--:|
| Cao | `80/100 = 80%` | `45/50 = 90%` | **−10 điểm phần trăm** |
| Thấp | `15/100 = 15%` | `40/200 = 20%` | **−5 điểm phần trăm** |
| **Gộp như đã phát sinh** | **47,50%** | **34,00%** | **+13,50 điểm phần trăm** |

**Dấu chênh lệch đã đảo chiều:** trong **cả hai nhóm**, A **thấp hơn** B; nhưng trên dữ liệu gộp, A **cao hơn** B. Đây là ví dụ đầy đủ của nghịch lý Simpson.

Hãy diễn đạt chính xác: **“Trong dữ liệu quan sát, A có tỷ lệ gộp cao hơn, nhưng B có tỷ lệ cao hơn ở cả hai nhóm ý định mua được xác định trước.”** Chưa đủ bằng chứng để nói B gây ra chuyển đổi tốt hơn; có thể còn những biến khác phân bố không cân bằng ở trong các nhóm này.

## 4. Vì sao lại đảo chiều? Trọng số của nhóm khác nhau

Tỷ lệ gộp là **trung bình có trọng số theo số người của từng nhóm**, không phải trung bình số học đơn giản giữa các tỷ lệ:

```text
Tỷ lệ gộp của một chiến dịch
= Σ (tỷ trọng người trong nhóm của chiến dịch × tỷ lệ mua nhóm đó)
```

Xét thành phần **ý định mua cao**:

| Cơ cấu người nhận | A | B |
|:--|--:|--:|
| Nhóm Cao | `100/200 = 50%` | `50/250 = 20%` |
| Nhóm Thấp | `100/200 = 50%` | `200/250 = 80%` |
| Tổng tỷ trọng | **100%** | **100%** |

Người có ý định mua cao thường mua nhiều hơn ở **cả A và B**, bất kể chiến dịch. A tiếp cận nhóm này nhiều hơn (**50%** so với **20%**). Vì thế tỷ lệ gộp của A được “kéo lên” bởi cơ cấu người nhận giàu khả năng mua hơn.

**Tính chính xác:**

```text
A gộp = 50% × 80% + 50% × 15%
      = 40,00% + 7,50%
      = 47,50%.

B gộp = 20% × 90% + 80% × 20%
      = 18,00% + 16,00%
      = 34,00%.
```

Chính **trọng số không giống nhau** khiến thứ tự gộp có thể ngược với thứ tự trong mọi nhóm. Đây là khác biệt giữa **tỷ lệ của một hỗn hợp** và **tỷ lệ có điều kiện trong từng thành phần**. Không có “số trung bình làm sai toán”: câu hỏi mà từng số trả lời khác nhau.

### Khi nào đây không phải nghịch lý Simpson?

- Chỉ thấy **trung bình tỷ lệ từng cửa hàng** khác **tỷ lệ gộp theo tổng người**, nhưng **không có đảo chiều xu hướng so sánh** giữa các phân nhóm và toàn bộ: đó là khác biệt do trọng số, **chưa đủ gọi là nghịch lý Simpson**.
- Các nhóm không loại trừ nhau, ví dụ cùng một người nằm trong cả “Mobile” và “Returning”, rồi cộng hai tổng không có quy tắc: đây là **đếm trùng**, không phải nghịch lý Simpson.
- Mẫu số thay đổi giữa `số phiên` và `số người` mà không được giải thích: đó là **sai định nghĩa KPI**, không phải sự đảo chiều hợp lệ.
- Một con số được tính ở tháng chưa hoàn tất hoặc thiếu một phần dữ liệu: đó có thể là **lỗi dữ liệu**. Phải kiểm tra chất lượng trước khi giải thích bằng phân nhóm.

## 5. Chuẩn hóa tỷ lệ theo cùng một cơ cấu người nhận

Một cách khám phá tác động của cơ cấu là **direct standardization**: chọn **một bộ tỷ trọng chuẩn giống nhau** cho A và B, rồi tính tỷ lệ trong từng nhóm với trọng số ấy.

Chọn **cơ cấu chung của tất cả 450 người trong ví dụ**:

| Ý định mua | Tổng người cả A và B | Trọng số chuẩn |
|:--|--:|--:|
| Cao | 100 + 50 = **150** | `150/450 = 1/3 ≈ 33,33%` |
| Thấp | 100 + 200 = **300** | `300/450 = 2/3 ≈ 66,67%` |
| **Tổng** | **450** | **100%** |

Áp **cùng một** bộ trọng số cho tỷ lệ từng nhóm:

```text
A chuẩn hóa = (1/3 × 80%) + (2/3 × 15%)
            = 26,6667% + 10,0000%
            = 36,6667% ≈ 36,67%.

B chuẩn hóa = (1/3 × 90%) + (2/3 × 20%)
            = 30,0000% + 13,3333%
            = 43,3333% ≈ 43,33%.

Chênh lệch chuẩn hóa A − B = −6,6667 điểm phần trăm.
```

| Cách nhìn | A | B | Chênh A − B |
|:--|--:|--:|--:|
| Tỷ lệ gộp theo cơ cấu **thực tế mỗi chiến dịch** | **47,50%** | **34,00%** | **+13,50 điểm %** |
| Tỷ lệ **chuẩn hóa theo cơ cấu chung** | **36,67%** | **43,33%** | **−6,67 điểm %** |

**Bây giờ kết luận về thứ tự cũng đảo chiều:** khi so A/B trên **cùng cơ cấu ý định mua theo cách chuẩn hóa này**, B có tỷ lệ cao hơn A. Nhưng các tỷ lệ chuẩn hóa là **đại lượng mô tả giả định theo trọng số được chọn**, **không phải** kết quả đã quan sát của một thử nghiệm ngẫu nhiên hoặc ước lượng tác động nhân quả được bảo đảm.

Nếu chọn một **cơ cấu chuẩn khác**, hai tỷ lệ chuẩn hóa có thể khác về độ lớn. Với ví dụ này, B vẫn cao hơn A với mọi bộ trọng số không âm cộng thành 100% dùng chung cho hai nhóm, vì **B cao hơn A ở cả Cao lẫn Thấp**. Đây là một thuộc tính của **bộ số liệu cụ thể**, không phải định luật cho mọi nghiên cứu.

### 5.1. Phân rã trực giác mức chênh lệch

Có thể xem chênh lệch gộp **+13,50 điểm phần trăm** gồm:

- **Chênh khi giữ cùng trọng số chuẩn:** `36,6667 − 43,3333 = −6,6666...` điểm phần trăm.
- **Ảnh hưởng của việc mỗi chiến dịch có cơ cấu khác chuẩn trong phép phân rã đã chọn:** `(47,5 − 36,6667) − (34 − 43,3333) ≈ +20,1667` điểm phần trăm.

Tổng hai phần là khoảng **+13,50 điểm phần trăm**. Đây là **phép phân rã số học phụ thuộc bộ trọng số chuẩn được chọn**, không tự tách được “tác động chiến dịch” khỏi “tác động cơ cấu” theo nghĩa nhân quả.

## 6. Dùng Python/pandas phát hiện đảo chiều và đối soát

Mã thực hành tạo dữ liệu **bốn nhóm đã tổng hợp** trong bộ nhớ. Nó không giả vờ có 450 bản ghi người dùng riêng; mỗi dòng có `users` là mẫu số và `conversions` là tử số cho một tổ hợp chiến dịch × nhóm. Các kiểm tra giúp xác nhận tổng, tỷ lệ trong nhóm, tỷ lệ gộp và tỷ lệ chuẩn hóa khớp với bảng tay.

```python
import pandas as pd

data = pd.DataFrame(
    [
        ("A", "Cao", 100, 80),
        ("A", "Thap", 100, 15),
        ("B", "Cao", 50, 45),
        ("B", "Thap", 200, 40),
    ],
    columns=["campaign", "intent", "users", "conversions"],
)

# Grain: một dòng = một chiến dịch × một mức ý định mua.
assert not data.duplicated(["campaign", "intent"]).any()
assert data["users"].gt(0).all()
assert data["conversions"].ge(0).all()
assert data["conversions"].le(data["users"]).all()
assert data["users"].sum() == 450
assert data["conversions"].sum() == 180

# 1) KPI ở từng phân nhóm: đúng mẫu số của mỗi nhóm.
data["rate"] = data["conversions"] / data["users"]
wide = data.pivot(index="intent", columns="campaign", values="rate")
assert (wide["A"] < wide["B"]).all()
assert wide.loc["Cao", "A"] == 0.80
assert wide.loc["Cao", "B"] == 0.90
assert wide.loc["Thap", "A"] == 0.15
assert wide.loc["Thap", "B"] == 0.20

# 2) KPI gộp: cộng tử số và mẫu số TRƯỚC khi chia.
overall = (
    data.groupby("campaign")[["users", "conversions"]]
    .sum()
)
overall["rate"] = overall["conversions"] / overall["users"]
assert overall.loc["A", "users"] == 200
assert overall.loc["A", "conversions"] == 95
assert overall.loc["B", "users"] == 250
assert overall.loc["B", "conversions"] == 85
assert overall.loc["A", "rate"] == 0.475
assert overall.loc["B", "rate"] == 0.34
assert overall.loc["A", "rate"] > overall.loc["B", "rate"]

# 3) Cùng bộ trọng số: tỷ trọng intent trong tất cả 450 người.
common_weights = data.groupby("intent")["users"].sum() / 450
assert abs(common_weights["Cao"] - (1 / 3)) < 1e-12
assert abs(common_weights["Thap"] - (2 / 3)) < 1e-12

data["standardized_component"] = (
    data["rate"] * data["intent"].map(common_weights)
)
standardized = data.groupby("campaign")["standardized_component"].sum()
assert abs(standardized["A"] - 165 / 450) < 1e-12
assert abs(standardized["B"] - 195 / 450) < 1e-12
assert standardized["A"] < standardized["B"]

print("Tỷ lệ từng nhóm:\n", wide.mul(100))
print("Tỷ lệ gộp (%):\n", overall["rate"].mul(100))
print("Tỷ lệ chuẩn hóa (%):\n", standardized.mul(100))

is_simpson_reversal = (
    (wide["A"] < wide["B"]).all()
    and overall.loc["A", "rate"] > overall.loc["B", "rate"]
)
assert is_simpson_reversal
print("Phát hiện đảo chiều mô tả:", is_simpson_reversal)
```

**Các chốt kiểm soát của đoạn mã:**

- `groupby(...).sum()` **cộng người và lượt mua trước khi chia**, tránh lỗi lấy trung bình các tỷ lệ có mẫu số không đều.
- `pivot` dùng để so A và B **trên đúng từng nhãn nhóm**. Cần kiểm tra cả nhóm không có ở một chiến dịch trước khi so; ví dụ này có đủ hai chiến dịch ở cả hai nhóm.
- `common_weights` được tính **từ tổng người**, không phải lấy trung bình 50–50 tùy ý. Người học có thể chọn 50–50 như kịch bản khác, nhưng phải ghi nguồn trọng số và mục đích phân tích.
- So sánh số thực trong công thức chuẩn hóa dùng sai số nhỏ `1e-12`; số người và số lượt mua luôn phải **khớp chính xác** với nguồn.

Trong dữ liệu thật, cần kiểm tra một người có được ghi nhiều lần hay không, ngày hoàn tất theo dõi, trạng thái `converted`, khách thuộc nhóm `Cao/Thấp` tại **thời điểm nào**, và mức thiếu dữ liệu. **Không chạy cảnh báo Simpson một cách mù quáng trên các bảng đã tổng hợp sai grain.**

### 6.1. Phác thảo cùng phép tính với R

`R` có thể tái hiện kết quả bằng các phép cộng theo nhóm; đoạn ngắn sau dùng base R và **cùng bốn dòng giả định**:

```r
dat <- data.frame(
  campaign = c("A", "A", "B", "B"),
  intent = c("Cao", "Thap", "Cao", "Thap"),
  users = c(100, 100, 50, 200),
  conversions = c(80, 15, 45, 40)
)

dat$rate <- dat$conversions / dat$users
overall <- aggregate(
  cbind(users, conversions) ~ campaign,
  data = dat, FUN = sum
)
overall$rate <- overall$conversions / overall$users

weights <- tapply(dat$users, dat$intent, sum) / sum(dat$users)
dat$standardized_part <- dat$rate * weights[dat$intent]
standardized <- tapply(dat$standardized_part, dat$campaign, sum)

stopifnot(
  overall$rate[overall$campaign == "A"] == 0.475,
  overall$rate[overall$campaign == "B"] == 0.34,
  abs(standardized["A"] - 165/450) < 1e-12,
  abs(standardized["B"] - 195/450) < 1e-12
)
```

Không cần coi hai ngôn ngữ là hai nguồn độc lập về **dữ liệu**: chúng chỉ thực hiện cùng logic trên cùng bảng minh họa. Muốn kiểm chứng kết quả thực tế, còn cần đối chiếu định nghĩa KPI và snapshot nguồn.

## 7. Trình tự EDA để tìm nghịch lý Simpson trong dữ liệu thật

### Bước 1 — Chốt câu hỏi, grain và mẫu số

Viết rõ: **“Tỷ lệ ai làm hành vi gì, trong khoảng theo dõi nào?”** Một người có thể mở nhiều phiên hoặc đặt nhiều đơn; nếu báo tỷ lệ người mua thì **số người** phải là mẫu số, không phải số sự kiện. Phân biệt tỷ lệ `conversions/users` với tổng số đơn hoặc doanh thu.

### Bước 2 — Kiểm tra dữ liệu và tổng thể

Đối soát số người theo A/B, số chuyển đổi, kỳ bắt đầu/đủ thời gian quan sát, nhãn nhóm thiếu hoặc không hợp lệ. Xác định có bao nhiêu người bị loại khi phân tầng; tổng của mọi nhóm **phải khớp tổng chung** nếu các nhóm loại trừ và bao phủ toàn bộ.

### Bước 3 — Tính bảng chéo ít nhất hai chiều

Lập bảng `campaign × pre_exposure_intent` với `n` và `conversions` trong từng ô. Hiển thị **tử số/mẫu số** bên cạnh tỷ lệ; không công bố chỉ `80%` hoặc `90%` mà thiếu thông tin quy mô.

### Bước 4 — So dấu của hai dạng chênh lệch

Kiểm tra `A − B` trên tổng và trên từng nhóm. Nếu tổng dương nhưng **mọi nhóm** âm (hoặc ngược lại), đó là **dấu hiệu đảo chiều kiểu Simpson**. Nếu có nhóm dương, nhóm âm, cần diễn giải khác: dị biệt hiệu quả hoặc tương tác có thể tồn tại, nhưng không phải hình mẫu “cùng hướng ở mọi nhóm và ngược hướng khi gộp” đang học.

### Bước 5 — Phân tích cơ cấu và chuẩn hóa

So tỷ trọng của từng nhóm trong A và B. Chọn **một cơ cấu chuẩn có căn cứ**: cơ cấu chung, cơ cấu khách hàng mục tiêu trong kỳ sắp tới hoặc một nhóm dân số chuẩn do bài toán kinh doanh quy định. Tính lại với **cùng trọng số** rồi so kết quả. Ghi rõ vì sao chọn trọng số đó, không dùng trọng số thuận tiện để chứng minh kết luận mong muốn.

### Bước 6 — Kiểm tra tác động của nhóm nhỏ và tính không chắc chắn

Một phân nhóm có ít người dễ dao động mạnh. Nếu thực hiện suy luận, cần khoảng tin cậy/ước lượng bất định và phương pháp thích hợp; đồng thời xem các nhóm có đủ dữ liệu cho cả A và B hay không (**overlap/positivity**). Nếu một nhóm chỉ có ở A mà không có ở B, ta **không có tỷ lệ quan sát của B cho nhóm đó**; không được điền giá trị tưởng tượng để chuẩn hóa.

### Bước 7 — Diễn giải giới hạn và đề xuất kiểm tra tiếp

Báo đồng thời tỷ lệ **gộp**, tỷ lệ **theo nhóm**, **cơ cấu nhóm** và **tỷ lệ chuẩn hóa**. Nêu nếu chỉ là dữ liệu quan sát; khuyến nghị kiểm tra thêm nguồn phân nhóm, khác biệt kênh, thời gian, thiết bị, lịch sử người dùng hoặc thiết kế thử nghiệm phù hợp trước quyết định phân bổ ngân sách.

## 8. Nghịch lý Simpson không tự chứng minh quan hệ nhân quả

Một **biến gây nhiễu** thường là biến liên quan cả **phương án được nhận** và **kết quả**. Ở ví dụ, ý định mua được đo **trước khi gửi** vừa liên quan đến cơ cấu nhận A/B, vừa liên quan xác suất mua. Phân tầng theo biến này giúp đọc rõ điều gì đang diễn ra trong bảng, nhưng vẫn không chắc mọi khác biệt còn lại là tác động của chiến dịch.

**Không phải lúc nào cũng nên phân tầng/điều chỉnh mọi biến**:

| Loại biến hoặc thiết kế | Điều cần lưu ý |
|:--|:--|
| **Biến trước khi nhận phương án** có liên quan kết quả và phân bổ | Là ứng viên hợp lý để phân nhóm/điều chỉnh, nếu được đo đúng và không mở đường gây sai lệch mới. |
| **Biến sau khi nhận phương án**, ví dụ `đã nhấp thông điệp` | Có thể là kết quả trung gian. Chỉ so người “đã nhấp” có thể tạo **thiên lệch chọn mẫu/collider**, khiến phân nhóm không phản ánh tác động lên toàn bộ người nhận. |
| **Thử nghiệm ngẫu nhiên hợp lệ** | Ước lượng trên toàn bộ người được phân nhóm theo nguyên tắc đã định (ví dụ `intention-to-treat`) thường là mục tiêu chính; phân nhóm nên được định trước, kèm đánh giá cân bằng và bất định. |
| **Dữ liệu quan sát nhiều yếu tố nhiễu** | Chuẩn hóa một biến chỉ xử lý khác biệt theo biến ấy. Cần kế hoạch nhận diện nhân quả riêng nếu muốn kết luận một chiến dịch **gây** nhiều chuyển đổi hơn. |
| **Nhóm không có đầy đủ ở hai phương án** | Không thể ước lượng trực tiếp hiệu quả trong nhóm thiếu từ dữ liệu quan sát; tránh ngoại suy thiếu căn cứ. |

**Nghịch lý Simpson không phải lý do để luôn tin số phân tầng hơn số gộp**, hay ngược lại. Chọn số nào để ra quyết định phụ thuộc vào:

- **Mục tiêu mô tả:** tỷ lệ thực tế trên toàn bộ người đã nhận A/B → số gộp là đúng cho **cơ cấu đã phát sinh**.
- **Mục tiêu so sánh dưới cùng cơ cấu nhóm:** dùng tỷ lệ phân nhóm và chuẩn hóa theo một dân số chuẩn được xác định rõ.
- **Mục tiêu nhân quả:** cần thiết kế, giả định và phân tích nhân quả thích hợp; chỉ có bảng chéo không đủ.

Trong thuyết trình cho lãnh đạo, câu “A gộp tốt hơn B nhưng B tốt hơn trong mỗi nhóm” là một **tín hiệu cần điều tra**, không phải một lời khuyên tự động chuyển toàn bộ ngân sách sang B.

## 9. Bẫy thường gặp trong báo cáo và mô hình

| Sai lầm | Hậu quả | Cách kiểm soát |
|:--|:--|:--|
| Chỉ xem số gộp | Có thể bỏ qua đảo chiều khi nhóm có cơ cấu khác nhau. | Báo cả cơ cấu nhóm và tỷ lệ trong nhóm trọng yếu. |
| Trung bình các tỷ lệ nhóm không trọng số | Mẫu số khác nhau, tạo con số không đại diện cho tổng thể. | Dùng `Σ conversions / Σ users` hoặc trọng số theo mục tiêu. |
| Chọn phân nhóm **sau** khi xem kết quả để tìm đảo chiều thú vị | Dễ chọn lọc bằng chứng và phân nhóm quá mức. | Xác định biến phân nhóm từ giả thuyết và thời điểm đo; kiểm tra tính ổn định. |
| Phân tầng theo biến bị phương án tác động | Có thể tạo thiên lệch chọn mẫu hoặc loại bỏ một phần tác động muốn đo. | Phân biệt biến trước/sau phơi nhiễm và mục tiêu suy luận. |
| Phân nhóm bỏ `Unknown`/`Missing` | Tổng các ô không còn bằng tổng; tỷ lệ gộp và phân tầng không so được. | Thống kê riêng số thiếu, quy tắc loại, độ phủ và ảnh hưởng đến KPI. |
| Nhầm người với phiên hoặc đơn | Thay đổi mẫu số mà không giải thích; có thể nhân bản chuyển đổi. | Xác nhận grain, khóa duy nhất và cửa sổ theo dõi. |
| Chuẩn hóa bằng trọng số không có căn cứ | Tạo mức chênh tùy ý, không phản ánh dân số mục tiêu. | Ghi rõ trọng số và lý do chọn, thử độ nhạy. |
| Kết luận chiến dịch **gây** hiệu quả hơn từ bảng quan sát | Nhầm tương quan với nhân quả. | Nêu giới hạn, thiết kế thử nghiệm/điều chỉnh phù hợp nếu cần. |
| Có một phân nhóm không hiện diện ở một phương án | Thiếu thông tin tỷ lệ của ô đó, dễ ngoại suy sai. | Kiểm tra overlap, không tự lấp ô trống. |

Một báo cáo tốt cần đặt hai bảng **cạnh nhau về mặt logic**: thứ nhất là **KPI theo từng nhóm**, thứ hai là **cơ cấu nhóm trong A/B**; sau đó mới đưa tỷ lệ chuẩn hóa và khuyến nghị điều tra.

## 10. Bài tập tự kiểm tra

**Tình huống độc lập:** một doanh nghiệp gửi hai mẫu nội dung **C** và **D** tới những người có mức quan tâm sản phẩm `Cao` và `Thấp` **đo từ trước**. Hai mẫu không được phân ngẫu nhiên; số mua được ghi trong cùng cửa sổ theo dõi hoàn tất. Bộ dữ liệu tổng hợp như sau:

| Mẫu nội dung | Nhóm quan tâm | Người nhận | Người mua |
|:--|:--|--:|--:|
| C | Cao | 50 | 45 |
| C | Thấp | 40 | 4 |
| D | Cao | 20 | 19 |
| D | Thấp | 90 | 18 |

**Yêu cầu tự làm trước khi xem đáp án:**

1. Tính tỷ lệ mua **gộp** của C và D. Phương án nào cao hơn trên tổng người thực tế đã nhận?
2. Tính tỷ lệ mua **trong Cao và Thấp**, rồi so C với D ở mỗi nhóm. Có nghịch lý Simpson theo định nghĩa bài này không?
3. Tính tỷ trọng nhóm Cao trong C và D. Giải thích một nguyên nhân số học khiến tỷ lệ gộp đảo chiều.
4. Chọn cơ cấu chuẩn là toàn bộ **200 người** trong bảng. Tính tỷ lệ mua **chuẩn hóa** của C/D theo cùng cơ cấu, và chênh lệch.
5. Một quản lý nói “D chắc chắn là tác nhân làm người dùng mua nhiều hơn C”. Bạn phản hồi thế nào về giới hạn chứng cứ?

### Đáp án tự đối chiếu

**1. Tỷ lệ gộp:**

- C có `50+40=90` người, `45+4=49` người mua → `49/90 ≈ 54,44%`.
- D có `20+90=110` người, `19+18=37` người mua → `37/110 ≈ 33,64%`.
- Trong cơ cấu đã gửi, **C gộp cao hơn D khoảng 20,81 điểm phần trăm** (giá trị trước làm tròn: 54,444...% − 33,636...% ≈ 20,808... điểm).

**2. Từng nhóm:**

- Cao: C `45/50=90%`, D `19/20=95%` → **D cao hơn 5 điểm phần trăm**.
- Thấp: C `4/40=10%`, D `18/90=20%` → **D cao hơn 10 điểm phần trăm**.
- **Có nghịch lý Simpson:** C gộp cao hơn, nhưng D cao hơn **trong cả hai nhóm**.

**3. Khác biệt cơ cấu:** nhóm Cao chiếm `50/90≈55,56%` ở C nhưng chỉ `20/110≈18,18%` ở D. C có nhiều người thuộc nhóm dễ mua hơn; vì thế tỷ lệ gộp bị ảnh hưởng mạnh bởi tỷ trọng nhóm.

**4. Chuẩn hóa theo cùng 200 người:**

```text
Tổng nhóm Cao = 50+20 = 70 → trọng số 70/200 = 35%.
Tổng nhóm Thấp = 40+90 = 130 → trọng số 130/200 = 65%.

C chuẩn hóa = 35% × 90% + 65% × 10%
            = 31,5% + 6,5% = 38,00%.

D chuẩn hóa = 35% × 95% + 65% × 20%
            = 33,25% + 13,00% = 46,25%.

Chênh C − D sau chuẩn hóa = −8,25 điểm phần trăm.
```

**5. Giới hạn:** kết quả cho thấy mối liên hệ mô tả giữa nội dung và việc mua trong các nhóm đã quan sát. Vì **không phân ngẫu nhiên**, còn có thể khác nhau về kênh, thời gian, thiết bị, mức tương tác trước đó hoặc yếu tố chưa đo. Chuẩn hóa giúp so cùng **cơ cấu nhóm quan tâm**, nhưng không tự chứng minh tác động nhân quả. Cần thiết kế thử nghiệm phù hợp hoặc chiến lược phân tích nhân quả có giả định rõ trước khi khẳng định.

## 11. Checklist trước khi rút kết luận từ dữ liệu gộp

- [ ] Đã xác định **grain**, khóa duy nhất, trạng thái chuyển đổi, cửa sổ theo dõi và mẫu số.
- [ ] Đã kiểm tra **mẫu số và tử số** của A/B ở cấp tổng và cấp nhóm; tổng các nhóm khớp tổng chung.
- [ ] Đã chọn **biến phân nhóm có ý nghĩa nghiệp vụ**, biết thời điểm đo và phân biệt biến trước/sau phơi nhiễm.
- [ ] Đã lập **bảng cơ cấu nhóm** và bảng tỷ lệ trong từng nhóm, không chỉ một KPI gộp.
- [ ] Đã kiểm tra **đảo chiều dấu** so sánh sau phân nhóm và làm rõ đây có phải nghịch lý Simpson hay chỉ khác biệt trung bình có trọng số.
- [ ] Nếu chuẩn hóa, đã chọn và công bố **trọng số chuẩn** cùng phạm vi áp dụng.
- [ ] Đã xem xét **thiếu nhóm, nhóm nhỏ, dữ liệu đến muộn, overlap** và độ bất định.
- [ ] Đã tách mô tả dữ liệu khỏi **kết luận nhân quả** và khuyến nghị hành động.

**Ghi nhớ:** Nghịch lý Simpson không bắt nguồn từ phép chia sai; nó xuất hiện khi **tỷ lệ có điều kiện trong các nhóm** và **tỷ lệ của những hỗn hợp có trọng số khác nhau** dẫn tới thứ tự ngược nhau. Để làm khám phá dữ liệu đáng tin, hãy đặt tỷ lệ gộp cạnh tỷ lệ theo nhóm, kiểm tra cơ cấu, chuẩn hóa khi có mục tiêu phù hợp và ghi rõ giới hạn nhân quả. Đây là một bước thiết yếu trước khi DATA_ANALYTICS chuyển sang kiểm định giả thuyết, phân tích thử nghiệm, phân khúc hay dự báo bằng Python/R.
