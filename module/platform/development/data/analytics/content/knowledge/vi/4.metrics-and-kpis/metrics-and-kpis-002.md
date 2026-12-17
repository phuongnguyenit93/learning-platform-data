# Xây dựng metric tree để phân rã yếu tố đóng góp vào kết quả

## 1. Metric tree giúp trả lời câu hỏi nào?

Trong **Data Analytics (phân tích dữ liệu)**, một KPI như số lượt đặt thuê thành công, doanh thu hay tỷ lệ giữ chân cho biết **kết quả**, nhưng không tự giải thích thành phần nào đang làm kết quả thay đổi. **Metric tree** (cây chỉ số) phân rã KPI thành các chỉ số con có quan hệ đo lường rõ ràng để:

- Chuyển câu hỏi kinh doanh thành phép đo, kế hoạch khám phá dữ liệu và kiểm định có thể thực hiện bằng Python hoặc R.
- Tách biến động của KPI thành **quy mô**, **tần suất**, **tỷ lệ chuyển đổi** và các thành phần khác phù hợp với quyết định.
- Định lượng mức đóng góp của từng nhánh, xác định vấn đề cần điều tra trước.
- Nối KPI với giả thuyết, phân tích phân khúc, đánh giá thử nghiệm, dự báo và khuyến nghị dựa trên bằng chứng.
- Giữ định nghĩa và phép tính nhất quán giữa notebook, báo cáo và dashboard.

Ví dụ: “Vì sao số lượt đặt thuê thành công giảm dù người dùng hoạt động tăng?” Ta có thể phân rã KPI thành **người dùng hoạt động × lượt bắt đầu checkout/người dùng × tỷ lệ hoàn tất checkout**, rồi xem mỗi nhánh thay đổi thế nào.

**Mục tiêu học tập:** xây dựng cây có công thức đúng; kiểm tra dữ liệu và cách tổng hợp chỉ số; tính đóng góp vào biến động; phân biệt đóng góp số học với nguyên nhân; chuyển kết quả thành kế hoạch phân tích có thể kiểm chứng.

## 2. Phân biệt KPI, metric thành phần, driver và guardrail

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **KPI kết quả (outcome KPI)** | Kết quả gắn với mục tiêu và quyết định kinh doanh | Lượt đặt thuê thành công mỗi tháng |
| **Metric thành phần** | Đại lượng trong công thức tái tạo KPI | Người dùng hoạt động, checkout/người, tỷ lệ hoàn tất |
| **Driver hoặc giả thuyết** | Yếu tố có thể ảnh hưởng một metric, cần kiểm chứng | Lỗi thanh toán, tốc độ tải trang, mức độ rõ ràng của phí |
| **Guardrail metric** | Chỉ số bảo vệ để tránh tối ưu sai lệch | Tỷ lệ hủy/hoàn tiền, khiếu nại, biên đóng góp |

Hai quan hệ phải được phân biệt:

1. **Đẳng thức đo lường:** ví dụ số lượt thành công = số lượt bắt đầu × tỷ lệ hoàn tất, nếu các tập đếm được định nghĩa nhất quán. Đây là quan hệ số học có thể đối soát.
2. **Giả thuyết nhân quả:** ví dụ tải trang chậm làm giảm tỷ lệ hoàn tất. Quan hệ này phải được kiểm tra bằng dữ liệu, thiết kế thử nghiệm hoặc phương pháp suy luận phù hợp.

Metric tree giúp chỉ ra **biến động nằm ở thành phần nào**, nhưng tự nó không chứng minh **điều gì gây ra** biến động. Không nên gọi một nhánh có đóng góp âm là “nguyên nhân gốc” khi chưa có bằng chứng riêng.

## 3. Chuẩn hóa chỉ số gốc trước khi vẽ cây

Trước khi phân rã, hãy ghi **metric contract** (quy ước đo lường) cho KPI. Ví dụ cho nền tảng đặt thuê:

| Thuộc tính | Quy ước ví dụ |
| --- | --- |
| Quyết định | Cần ưu tiên tăng lưu lượng, tăng mức sử dụng hay sửa luồng checkout? |
| KPI | Số checkout **bắt đầu trong tháng** và tạo **đặt thuê thành công trong 24 giờ** |
| Grain | Một checkout có ID hợp lệ, duy nhất; tối đa một kết quả thành công |
| Cohort | Gán checkout vào tháng theo thời điểm bắt đầu, kể cả khi hoàn tất ở tháng kế |
| Thời gian | Dùng một múi giờ đã thống nhất; cohort cuối kỳ phải có đủ 24 giờ quan sát |
| Phạm vi | Thị trường, sản phẩm, loại người dùng; quy tắc loại thử nghiệm nội bộ |
| Chất lượng và nguồn | Sự kiện bắt đầu, kết quả thành công, khóa nối, kiểm tra thiếu/trùng/trễ |
| Người sở hữu | Nhóm nghiệp vụ chịu trách nhiệm KPI và người sở hữu logic dữ liệu |

Trong bài này, **người dùng hoạt động** là người dùng duy nhất có ít nhất một hoạt động hợp lệ trong tháng; tất cả người bắt đầu checkout đều thuộc tập đó. Một người dùng có thể bắt đầu nhiều checkout, nên lượt bắt đầu checkout/người dùng có thể lớn hơn 1.

Nếu dashboard đếm phiên truy cập, còn notebook đếm checkout duy nhất, phép phân rã sẽ không khớp. Tương tự, tỷ lệ hoàn tất ghi nhận ngay trong ngày không thể so trực tiếp với tỷ lệ hoàn tất trong 24 giờ. Định nghĩa **tử số, mẫu số, khóa trùng lặp, bộ lọc, múi giờ, thời điểm cập nhật và cửa sổ ghi nhận** phải giống nhau giữa KPI gốc và các nhánh.

## 4. Ba dạng quan hệ thường gặp trong metric tree

### 4.1. Dạng cộng: tổng của các phần không giao nhau

Nếu mỗi giao dịch chỉ thuộc một phân khúc và mọi giao dịch đều được gán nhóm:

\[
\text{Đặt thuê thành công toàn nền tảng}
= \text{Đặt thuê thành công mobile}
+ \text{Đặt thuê thành công desktop}.
\]

Điều kiện là **mỗi đặt thuê được đếm đúng một lần** và hai nhóm bao phủ toàn bộ tập cần đo. Không được cộng những nhóm chồng lấn như “khách hàng mới” với “người dùng mobile” mà chưa xử lý phần giao.

### 4.2. Dạng nhân: quy mô × tần suất × tỷ lệ

Đặt:

- \(A\): **người dùng hoạt động** trong kỳ, đơn vị người.
- \(S\): **lượt bắt đầu checkout hợp lệ** trong kỳ, đơn vị lượt.
- \(F=S/A\): **checkout/người dùng hoạt động**, đơn vị lượt/người.
- \(C=B/S\): **tỷ lệ hoàn tất checkout trong 24 giờ**, đơn vị lượt thành công/lượt bắt đầu.
- \(B\): **lượt đặt thuê thành công** được gán vào cohort, đơn vị lượt.

Khi \(A>0\), \(S>0\) và các tập đếm nhất quán:

\[
S=A\times F,\qquad B=S\times C=A\times F\times C.
\]

Đây là đồng nhất thức, bởi hai mẫu số trung gian triệt tiêu. Đơn vị cũng khớp:

\[
\text{người}\times
\frac{\text{lượt bắt đầu}}{\text{người}}\times
\frac{\text{lượt thành công}}{\text{lượt bắt đầu}}
=\text{lượt thành công}.
\]

Có thể phân rã tiếp **giá trị đặt thuê gộp** \(G\) bằng \(G=B\times P\), với \(P\) là giá trị trung bình mỗi đặt thuê thành công. Tuy nhiên **giá trị đặt thuê gộp không đồng nghĩa doanh thu thuần**: doanh thu thuần còn tùy thuộc quy tắc ghi nhận, phí, ưu đãi, hoàn tiền và các điều chỉnh thích hợp.

### 4.3. Dạng tỷ lệ: phải mang theo mẫu số

\[
C=\frac{\text{Checkout thành công}}{\text{Checkout bắt đầu hợp lệ}}.
\]

Nếu phân chia thành các nhóm loại trừ nhau \(g\), tỷ lệ toàn bộ là **trung bình có trọng số**:

\[
C=\sum_g w_g C_g,\qquad
w_g=\frac{S_g}{\sum_h S_h}.
\]

Trong đó \(S_g\) là lượt bắt đầu của nhóm \(g\), còn \(C_g\) là tỷ lệ hoàn tất nhóm đó. **Không lấy trung bình cộng các phần trăm** nếu mẫu số giữa các nhóm khác nhau. Tỷ lệ toàn bộ có thể thay đổi chỉ vì tỷ trọng nhóm thay đổi, dù tỷ lệ trong từng nhóm không đổi.

## 5. Quy trình dựng metric tree từ trên xuống

1. **Chọn KPI gốc:** gắn với quyết định cần hỗ trợ; tránh các nhãn mơ hồ như “mức độ tăng trưởng tốt”.
2. **Viết công thức cấp một:** chỉ đưa vào những thành phần có đẳng thức hoặc phép tổng hợp hợp lệ.
3. **Kiểm tra đối tượng, đơn vị, kỳ và mẫu số:** mỗi nhánh phải phù hợp với KPI gốc.
4. **Mở sâu khi còn giá trị hành động:** phân rã tỷ lệ hoàn tất theo thiết bị, bước phễu hoặc loại khách; không tạo nhánh chỉ để làm sơ đồ lớn hơn.
5. **Gắn nguồn dữ liệu và chủ sở hữu:** ghi tên metric, định nghĩa, nơi tính, bộ lọc, tần suất cập nhật, trạng thái chất lượng.
6. **Phân biệt liên kết số học và giả thuyết:** nếu nhánh chỉ có tác động dự kiến, đặt vào bản đồ giả thuyết và kế hoạch kiểm chứng.
7. **Thêm guardrail và tiêu chí quyết định:** cải thiện checkout nhưng không được đánh đổi bằng tỷ lệ hoàn tiền hoặc lỗi nghiêm trọng.
8. **Đối soát:** giá trị dựng lại từ các nhánh phải khớp KPI nguồn trong từng kỳ và phân khúc.

### Sơ đồ cho bài toán đặt thuê

~~~mermaid
flowchart TD
    A["Người dùng hoạt động A"]
    F["Checkout/người dùng F"]
    S["Checkout bắt đầu S = A × F"]
    C["Tỷ lệ hoàn tất C"]
    B["Đặt thuê thành công B = S × C"]
    P["Giá trị bình quân/đặt thuê P"]
    G["Giá trị đặt thuê gộp G = B × P"]
    A -->|"×"| S
    F -->|"×"| S
    S -->|"×"| B
    C -->|"×"| B
    B -->|"×"| G
    P -->|"×"| G
~~~

Trong sơ đồ, các phép nhân cho thấy **cách tính**, không phải một chuỗi nhân quả đã được kiểm chứng. Chẳng hạn “lỗi thanh toán ảnh hưởng \(C\)” là giả thuyết đặt **bên cạnh** cây, cần kiểm tra bằng log, phân tích theo phiên bản, kiểm định hay thử nghiệm thích hợp.

## 6. Ví dụ xuyên suốt: người dùng tăng nhưng đặt thuê giảm

Giả sử một nền tảng đặt thuê có dữ liệu hai tháng dưới đây. **Tất cả số liệu đều giả định**. Mỗi checkout được khử trùng lặp, gán tháng theo thời điểm bắt đầu và theo dõi kết quả đủ 24 giờ.

| Thành phần | Tháng 10/2026 | Tháng 11/2026 | Biến động |
| --- | ---: | ---: | ---: |
| Người dùng hoạt động \(A\) | 10.000 người | 12.000 người | +20% |
| Checkout bắt đầu \(S\) | 15.000 lượt | 16.800 lượt | +12% |
| Checkout/người dùng \(F=S/A\) | 1,50 | 1,40 | −6,67% tương đối |
| Tỷ lệ hoàn tất \(C=B/S\) | 20% | 17% | −3 điểm phần trăm (−15% tương đối) |
| **Lượt đặt thuê thành công \(B\)** | **3.000** | **2.856** | **−144 (−4,8%)** |

Tái tạo KPI từ cây:

\[
B_{10}=10.000\times1{,}50\times0{,}20=3.000,
\]

\[
B_{11}=12.000\times1{,}40\times0{,}17=2.856.
\]

Kết quả giảm \(2.856-3.000=-144\) lượt dù lượng người dùng tăng. **Không được cộng trực tiếp các tỷ lệ tăng/giảm tương đối** để ra biến động chung, vì công thức KPI ở dạng nhân. Quan hệ chính xác là:

\[
\frac{B_{11}}{B_{10}}
=\frac{A_{11}}{A_{10}}
\times\frac{F_{11}}{F_{10}}
\times\frac{C_{11}}{C_{10}}
=1{,}2\times\frac{1{,}4}{1{,}5}\times\frac{0{,}17}{0{,}20}
=0{,}952.
\]

Tức \(B\) giảm \(1-0{,}952=4{,}8\%\). Từ đây, câu hỏi kế tiếp là **mỗi thành phần đóng góp bao nhiêu lượt** vào biến động \(-144\).

## 7. Phân rã mức đóng góp vào biến động KPI

### 7.1. Phương pháp thay thế lần lượt

Với \(B=A\times F\times C\), giữ các yếu tố khác cố định và thay lần lượt giá trị của \(A\), rồi \(F\), rồi \(C\) từ tháng 10 sang tháng 11.

| Bước | A | F | C | B tái tạo | Đóng góp ở bước này |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mốc tháng 10 | 10.000 | 1,50 | 20% | 3.000 | — |
| Thay A | 12.000 | 1,50 | 20% | 3.600 | **+600** |
| Thay F | 12.000 | 1,40 | 20% | 3.360 | **−240** |
| Thay C | 12.000 | 1,40 | 17% | 2.856 | **−504** |
| **Tổng** | | | | | **−144** |

\[
\Delta B=(3.600-3.000)+(3.360-3.600)+(2.856-3.360)
=600-240-504=-144.
\]

Theo **thứ tự quy ước A → F → C**, quy mô người dùng đóng góp \(+600\) lượt, tần suất checkout đóng góp \(-240\), tỷ lệ hoàn tất đóng góp \(-504\), và tổng khớp KPI thực tế.

**Lưu ý:** đóng góp này phụ thuộc **thứ tự thay thế** vì ba yếu tố tương tác trong phép nhân. Nếu thay \(C\) trước, phần đóng góp của từng yếu tố sẽ khác dù tổng vẫn bằng \(-144\). Vì vậy phải ghi rõ quy tắc và không diễn giải đây là hiệu ứng nhân quả thực tế.

### 7.2. Phương pháp Shapley để tránh phụ thuộc một thứ tự

Đóng góp **Shapley** lấy trung bình mức đóng góp của từng yếu tố khi xét **tất cả các thứ tự thay thế**. Với ba thành phần có \(3!=6\) thứ tự:

| Thành phần | Thay thế A → F → C | Shapley (trung bình 6 thứ tự) |
| --- | ---: | ---: |
| A — số người dùng | +600 | **+537** |
| F — checkout/người | −240 | **−203** |
| C — tỷ lệ hoàn tất | −504 | **−478** |
| **Tổng** | **−144** | **−144** |

Shapley phân bổ được phần tương tác giữa các yếu tố mà không thiên vị một thứ tự duy nhất, và giữ tính chất tổng đóng góp bằng chênh lệch KPI. Nhưng **Shapley chỉ là phương pháp phân bổ số học**, không kiểm soát tự động nhiễu, tác động mùa vụ hay thiên lệch chọn mẫu; cũng không chứng minh nguyên nhân.

Một cách diễn giải phù hợp là: “Trong metric tree và dữ liệu minh họa, nhánh tỷ lệ hoàn tất có phần đóng góp âm lớn nhất theo Shapley (−478 lượt), cần ưu tiên điều tra.” Không thể kết luận một thay đổi giao diện chắc chắn “lấy lại 478 lượt”.

### 7.3. Giữ đúng đơn vị diễn giải

| Số đo | Kết quả ví dụ |
| --- | --- |
| Chênh lệch tuyệt đối KPI | \(2.856-3.000=-144\) lượt |
| Thay đổi tương đối KPI | \(-144/3.000=-4{,}8\%\) |
| Chênh lệch tỷ lệ hoàn tất | \(17\%-20\%=-3\) **điểm phần trăm** |
| Thay đổi tương đối của tỷ lệ hoàn tất | \((17/20)-1=-15\%\) |

Đừng gọi thay đổi từ 20% xuống 17% là “giảm 3%” nếu ý muốn nói **giảm 3 điểm phần trăm**. Cách trình bày không rõ đơn vị có thể làm sai mức độ nghiêm trọng của vấn đề.

## 8. Hiệu ứng cơ cấu khi phân rã theo nhóm

Với tỷ lệ tổng \(C=\sum_g w_g C_g\), một thay đổi có thể đến từ **tỷ lệ trong từng nhóm** hoặc **tỷ trọng nhóm (mix effect)**. Ví dụ sau là **tình huống riêng** để minh họa cơ cấu, không cộng vào dữ liệu ở mục 6.

| Kỳ | Mobile | Desktop | Tỷ lệ chung |
| --- | --- | --- | ---: |
| Kỳ 0 | 6.000 bắt đầu, 20% thành công | 4.000 bắt đầu, 25% thành công | \((1.200+1.000)/10.000=22\%\) |
| Kỳ 1 | 8.000 bắt đầu, 20% thành công | 2.000 bắt đầu, 25% thành công | \((1.600+500)/10.000=21\%\) |

**Tỷ lệ từng thiết bị đều không đổi**, nhưng tỷ trọng mobile tăng từ 60% lên 80%; tỷ lệ chung giảm 1 điểm phần trăm vì mobile có tỷ lệ thấp hơn desktop. Nếu nhìn KPI chung mà không kiểm tra cơ cấu, nhóm có thể tưởng rằng checkout của từng thiết bị đều xấu đi.

Có thể phân rã đối xứng chênh lệch tỷ lệ:

\[
\Delta C=
\underbrace{\sum_g\frac{w_{g,1}+w_{g,0}}{2}(C_{g,1}-C_{g,0})}_{\text{Thay đổi tỷ lệ trong nhóm}}
+
\underbrace{\sum_g\frac{C_{g,1}+C_{g,0}}{2}(w_{g,1}-w_{g,0})}_{\text{Thay đổi cơ cấu}}.
\]

Trong ví dụ, phần thay đổi tỷ lệ trong nhóm bằng **0**. Phần cơ cấu:

\[
0{,}20\times(0{,}80-0{,}60)+
0{,}25\times(0{,}20-0{,}40)
=0{,}04-0{,}05=-0{,}01,
\]

tương đương **−1 điểm phần trăm**, khớp biến động tỷ lệ tổng. Khi sử dụng cách này, các nhóm phải không giao nhau, bao phủ đầy đủ và có cùng định nghĩa giữa hai kỳ.

## 9. Dùng Python để đối soát cây và tính đóng góp

Mẫu Python sau minh họa logic có thể đưa vào notebook. Dữ liệu được nhập ngay trong mã để dễ tái hiện; dữ liệu thật cần được kiểm tra truy vấn nguồn, khóa, cohort và mức đầy đủ trước khi chạy.

~~~python
from itertools import permutations
from math import isclose, prod

# Ví dụ giả định: active users, checkout starts, completed checkouts.
raw = {
    "2026-10": {"users": 10_000, "starts": 15_000, "completed": 3_000},
    "2026-11": {"users": 12_000, "starts": 16_800, "completed": 2_856},
}

def factors_of(row):
    users, starts, completed = row["users"], row["starts"], row["completed"]
    assert users > 0 and starts > 0
    assert 0 <= completed <= starts
    return {"A": float(users), "F": starts / users, "C": completed / starts}

old = factors_of(raw["2026-10"])
new = factors_of(raw["2026-11"])
factors = ("A", "F", "C")

def bookings(state):
    return prod(state[name] for name in factors)

before, after = bookings(old), bookings(new)
delta = after - before
assert isclose(before, raw["2026-10"]["completed"])
assert isclose(after, raw["2026-11"]["completed"])

# Thay từng thành phần theo thứ tự A, F, C.
state = old.copy()
sequential = {}
for name in factors:
    start_value = bookings(state)
    state[name] = new[name]
    sequential[name] = bookings(state) - start_value

# Shapley: trung bình mọi thứ tự thay biến.
shapley = {name: 0.0 for name in factors}
orders = list(permutations(factors))
for order in orders:
    state = old.copy()
    for name in order:
        start_value = bookings(state)
        state[name] = new[name]
        shapley[name] += bookings(state) - start_value
for name in factors:
    shapley[name] /= len(orders)

assert isclose(sum(sequential.values()), delta)
assert isclose(sum(shapley.values()), delta)
print("KPI:", round(before), "->", round(after), "delta:", round(delta))
print("Tuan tu:", {k: round(v) for k, v in sequential.items()})
print("Shapley:", {k: round(v) for k, v in shapley.items()})
~~~

Kết quả dự kiến: **3.000 → 2.856**, chênh **−144**; thay lần lượt **A = +600, F = −240, C = −504**; Shapley **A = +537, F = −203, C = −478**. Các phép kiểm tra xác minh phép tính nội bộ, **không tự chứng nhận chất lượng hay tính hợp pháp của dữ liệu nguồn**.

Với các nhóm có \(A=0\) hoặc \(S=0\), phải quy định cách hiển thị metric chưa xác định và cách tổng hợp phù hợp; không nên tự động coi tỷ lệ không tính được là 0. Khi tracking hoặc định nghĩa KPI thay đổi giữa các kỳ, cần chuẩn hóa hoặc ghi rõ điểm đứt chuỗi trước khi so sánh.

## 10. Từ đóng góp số học đến giả thuyết và quyết định

Nếu tỷ lệ hoàn tất \(C\) có phần đóng góp âm lớn nhất, câu hỏi tiếp theo không phải “sửa giao diện nào ngay?” mà là “**những dấu hiệu nào giải thích được biến động, và cần bằng chứng nào để kết luận nguyên nhân?**”

| Nhánh | Câu hỏi điều tra | Phương pháp và dữ liệu | Đầu ra hữu ích |
| --- | --- | --- | --- |
| **A** | Người dùng tăng từ kênh nào? Cơ cấu người mới/cũ thay đổi không? | Phân khúc, cohort, kiểm tra sự kiện người dùng | Nguồn tăng trưởng và thay đổi tệp người dùng |
| **F** | Tần suất bắt đầu giảm ở thiết bị, thị trường, phân khúc nào? | Funnel, so sánh phiên bản, tần suất theo người dùng | Vị trí suy giảm trong hành trình |
| **C** | Bước checkout nào giảm? Có lỗi thanh toán, sự cố dữ liệu không? | Log, chất lượng tracking, phân tích nhóm, so sánh trước/sau | Bằng chứng mô tả và giả thuyết đáng kiểm tra |
| **Tác động can thiệp** | Thay đổi cụ thể có cải thiện C mà không làm guardrail xấu đi? | A/B test được thiết kế đúng, kiểm định giả thuyết hoặc phương pháp nhân quả phù hợp | Hiệu ứng ước lượng, khoảng tin cậy và khuyến nghị |

Trong thử nghiệm A/B cần quyết định đơn vị ngẫu nhiên hóa, giả thuyết, cỡ mẫu, metric chính, guardrail, cách phát hiện lỗi phân nhóm và quy tắc dừng **trước khi xem kết quả**. Một xu hướng tăng sau phát hành có thể đồng thời chịu ảnh hưởng chiến dịch, mùa vụ hoặc tệp người dùng nên chưa chứng minh tác động phát hành.

Đối với **dự báo**, có thể dự báo trực tiếp KPI \(B\) hoặc dự báo các thành phần \(A,F,C\) rồi dựng lại \(B\). Cần đánh giá trên dữ liệu ngoài mẫu, kiểm tra nguy cơ rò rỉ dữ liệu và truyền khoảng bất định từ các thành phần sang tổng. Một dự báo điểm đơn lẻ không thể hiện mức chắc chắn của kết quả.

Khuyến nghị cuối cùng cần ghi rõ **hành động, nguồn lực, giới hạn bằng chứng, người chịu trách nhiệm và cách đo tác động sau triển khai**. Độ lớn đóng góp theo cây không phải số lượng giao dịch chắc chắn thu hồi được khi thực hiện một giải pháp.

## 11. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| KPI và nhánh dùng bộ lọc hoặc kỳ khác nhau | Không thể đối soát đẳng thức | Cùng cohort, timezone, phạm vi, khóa trùng lặp và thời điểm khóa dữ liệu |
| Cộng các nhóm giao nhau | Đếm trùng đóng góp | Gán nhóm loại trừ lẫn nhau, kiểm tra tổng nhóm bằng tổng KPI |
| Lấy trung bình cộng tỷ lệ các nhóm | Sai tỷ lệ chung khi mẫu số khác nhau | Lấy tổng tử số chia tổng mẫu số |
| Cộng phần trăm biến động trong cây nhân | Không tái tạo được biến động KPI | Nhân các tỷ số hoặc dùng phương pháp phân rã đóng góp |
| Không công bố thứ tự thay biến | Đóng góp riêng từng yếu tố có thể thay đổi tùy cách tính | Công bố thứ tự hoặc tính Shapley |
| Gọi đóng góp số học là nguyên nhân | Có thể chọn can thiệp sai | Tách giả thuyết và thiết kế kiểm chứng nhân quả |
| So sánh cohort chưa đủ 24 giờ quan sát | Kỳ mới nhất bị thấp giả tạo | Chờ cohort trưởng thành hoặc đánh dấu số tạm |
| Bỏ qua thay đổi cơ cấu người dùng | Hiểu sai biến động tỷ lệ chung | Phân tích theo nhóm và trọng số |
| Tối ưu KPI chính mà bỏ qua guardrail | Có thể tăng lỗi, hủy hoặc giảm lợi nhuận | Đo guardrail và điều kiện chấp nhận từ trước |
| Cây quá sâu không gắn với quyết định | Khó duy trì, người dùng không hành động | Chỉ phân rã đến cấp giúp xác định câu hỏi và chủ sở hữu |

### Quy tắc đối soát tối thiểu

1. **Khớp đẳng thức:** từ dữ liệu nguồn, tính lại \(A\times F\times C\), so với \(B\); kiểm soát sai số làm tròn.
2. **Khớp phân khúc:** tổng nhánh cộng bằng tổng gốc khi tất cả bản ghi đều được gán nhóm.
3. **Kiểm tra mẫu số:** số liệu hợp lệ, không âm; tỷ lệ trong khoảng hợp lý; xử lý rõ khi mẫu số bằng 0.
4. **Kiểm tra thời gian:** độ trễ sự kiện, cohort cuối kỳ, thay đổi múi giờ hoặc lịch làm mới.
5. **Kiểm tra phiên bản:** các cập nhật tracking, chính sách ghi nhận và logic truy vấn có được ghi lại không?
6. **Kiểm tra kết luận:** ghi rõ đâu là quan sát, quy ước phân bổ, giả thuyết hay bằng chứng nhân quả.

Khi phép đối soát không khớp, đó thường là dấu hiệu phải sửa **định nghĩa hoặc chất lượng dữ liệu**, trước khi dùng cây để quyết định.

## 12. Bài tập thực hành

### Đề bài

Một dịch vụ số có cùng công thức \(B=A\times F\times C\). Đây là **dữ liệu luyện tập độc lập**, không cộng vào ví dụ chính:

| Metric | Kỳ gốc | Kỳ mới |
| --- | ---: | ---: |
| Người dùng hoạt động A | 8.000 | 10.000 |
| Checkout bắt đầu S | 12.000 | 14.000 |
| Checkout thành công B | 2.400 | 2.520 |

Hãy:

1. Tính \(F\), \(C\), \(B\) ở hai kỳ và biến động tương đối của \(B\).
2. Thay các biến theo thứ tự **A → F → C**; tính đóng góp tuyệt đối và đối soát tổng.
3. Giải thích tại sao phân rã chưa đủ để khẳng định nguyên nhân.
4. Nêu hai kiểm tra dữ liệu và một guardrail nếu đề xuất thay đổi luồng checkout.

### Tự đối chiếu

Kỳ gốc: \(F_0=12.000/8.000=1{,}50\), \(C_0=2.400/12.000=20\%\), \(B_0=2.400\).

Kỳ mới: \(F_1=14.000/10.000=1{,}40\), \(C_1=2.520/14.000=18\%\), \(B_1=2.520\). Chênh lệch là **+120 lượt**, tức **+5%** so với kỳ gốc.

- Thay **A**: \(10.000\times1{,}50\times0{,}20=3.000\), đóng góp **+600**.
- Thay **F**: \(10.000\times1{,}40\times0{,}20=2.800\), đóng góp **−200**.
- Thay **C**: \(10.000\times1{,}40\times0{,}18=2.520\), đóng góp **−280**.
- Đối soát: \(+600-200-280=\mathbf{+120}\), đúng biến động KPI.

Phân rã chỉ biểu diễn quan hệ số học; cần kiểm tra chất lượng sự kiện, cohort 24 giờ và khác biệt cơ cấu người dùng, rồi thiết kế kiểm định phù hợp mới có thể đánh giá nguyên nhân. Guardrail có thể là tỷ lệ hoàn/hủy hoặc lỗi thanh toán.

## 13. Checklist trước khi bàn giao metric tree

- [ ] KPI gốc có quyết định, người sở hữu và phạm vi đo lường rõ.
- [ ] Mỗi nhánh có công thức, đơn vị, grain, mẫu số, bộ lọc, nguồn và kỳ quan sát nhất quán.
- [ ] Đã tách đẳng thức số học khỏi giả thuyết ảnh hưởng cần kiểm chứng.
- [ ] Nhánh cộng không trùng lặp; nhánh nhân tái tạo được KPI nguồn.
- [ ] Các tỷ lệ được tổng hợp có trọng số và có xem xét hiệu ứng cơ cấu.
- [ ] Chênh lệch dùng đúng đơn vị tuyệt đối, phần trăm tương đối và điểm phần trăm.
- [ ] Phương pháp tính đóng góp công bố quy ước; tổng đóng góp khớp chênh lệch KPI.
- [ ] Có kiểm tra dữ liệu thiếu, trùng, trễ, thay đổi tracking và cohort chưa đủ thời gian.
- [ ] Kết luận không đánh đồng phân rã số học với quan hệ nhân quả.
- [ ] Các hành động đề xuất có guardrail và kế hoạch đo kết quả sau can thiệp.

**Ghi nhớ:** metric tree biến KPI tổng thành những thành phần **đo được, kiểm tra được và có thể phân tích tiếp**. Phân rã trả lời “thay đổi của kết quả được biểu diễn qua những thành phần nào và đóng góp bao nhiêu theo một phương pháp?”, còn câu hỏi “vì sao” và “nên làm gì” vẫn cần dữ liệu đáng tin, kiểm định giả thuyết, phân tích thử nghiệm và đánh giá tác động kinh doanh.
