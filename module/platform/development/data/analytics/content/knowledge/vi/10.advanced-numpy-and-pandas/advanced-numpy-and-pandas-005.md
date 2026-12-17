# Kiểm tra cách pandas căn chỉnh chỉ mục khi tính toán giữa hai Series

## Mục tiêu học tập

Trong chương **NumPy và pandas nâng cao** của module **DATA_ANALYTICS**, người phân tích thường kết hợp các chỉ số từ nhiều nguồn: doanh thu theo kênh, chi phí theo kênh, ngân sách theo khu vực hoặc số booking theo nhóm khách hàng. Trước khi khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo bằng Python hoặc R, cần bảo đảm các phép tính đang ghép **đúng đối tượng kinh doanh**.

Điểm đặc biệt của **pandas Series** là các phép tính giữa hai Series thường **căn chỉnh theo nhãn chỉ mục (index label)**, chứ không đơn thuần theo vị trí phần tử như mảng NumPy.

Sau bài này, bạn có thể:

1. Phân biệt **nhãn chỉ mục** với **vị trí phần tử** và dự đoán kết quả khi hai Series khác thứ tự nhãn.
2. Giải thích cách pandas căn chỉnh các chỉ mục trùng nhau và hợp nhất nhãn khi có nhãn xuất hiện chỉ ở một Series.
3. Xử lý có chủ đích các giá trị **NaN**, **fill_value**, **align**, **reindex**, nhãn trùng và kiểu nhãn không đồng nhất.
4. Kiểm tra phép tính theo kênh hoặc khách hàng bằng dữ liệu có thể tự đối chiếu, không bị che lỗi bởi các phép tổng hợp.
5. Thiết kế bước kiểm tra đầu vào trước khi tính KPI, kiểm định hoặc tạo đặc trưng dự báo.

## 1. Câu hỏi kinh doanh: lợi nhuận từng kênh là bao nhiêu?

Giả sử nền tảng cho thuê có doanh thu và chi phí **giả lập** trong cùng một tháng, cùng đơn vị **VND** và cùng định nghĩa kênh. Các dữ liệu đã được tổng hợp từ giao dịch đủ điều kiện đến **một dòng cho mỗi kênh**.

| Kênh | Doanh thu (VND) | Chi phí (VND) | Lợi nhuận (VND) |
| --- | ---: | ---: | ---: |
| Web | 240.000 | 250.000 | **-10.000** |
| App | 360.000 | 180.000 | **180.000** |
| Partner | 120.000 | 120.000 | **0** |
| **Tổng** | **720.000** | **550.000** | **170.000** |

Lợi nhuận ở đây được định nghĩa đơn giản là **doanh thu trừ chi phí** theo từng kênh. Đây là chỉ số minh họa, không phải khẳng định về cách tính lợi nhuận kế toán, hoàn tiền, phân bổ chi phí hoặc nghĩa vụ ghi nhận của một doanh nghiệp cụ thể.

Để minh họa lỗi thường gặp, hai nguồn dữ liệu sắp xếp kênh **khác thứ tự**:

- Dữ liệu doanh thu: **Web → App → Partner**.
- Dữ liệu chi phí: **App → Partner → Web**.

Nếu cứ trừ phần tử thứ nhất của hai mảng, Web sẽ bị ghép với **chi phí App** thay vì chi phí Web. pandas Series có một cơ chế giúp tránh lỗi đó, nhưng cũng có những rủi ro khác khi nhãn thiếu hoặc không duy nhất.

## 2. Series gồm giá trị và nhãn chỉ mục

Tạo hai Series từ dữ liệu ví dụ:

~~~python
import pandas as pd
import numpy as np

revenue = pd.Series(
    [240_000, 360_000, 120_000],
    index=["Web", "App", "Partner"],
    name="revenue_vnd",
)

cost = pd.Series(
    [180_000, 120_000, 250_000],
    index=["App", "Partner", "Web"],
    name="cost_vnd",
)

print(revenue)
print(cost)
print(revenue.index.tolist())
print(cost.index.tolist())
~~~

Phần tử đầu tiên của revenue mang nhãn **Web**, nhưng phần tử đầu tiên của cost mang nhãn **App**. Mỗi Series có hai đặc điểm quan trọng:

- **values:** dãy giá trị, chẳng hạn **240000, 360000, 120000**.
- **index:** dãy nhãn tương ứng, chẳng hạn **Web, App, Partner**.

**Index không phải lúc nào cũng là số thứ tự hàng.** Nó có thể là mã khách hàng, ID sản phẩm, tên kênh, ngày hoặc một chỉ mục nhiều cấp. Với pandas, nhiều phép tính giữa hai Series tìm **nhãn tương ứng** ở hai bên trước khi áp dụng phép toán.

### Nhãn và vị trí không giống nhau

~~~python
print(revenue.loc["Web"])  # 240000: truy xuất bằng nhãn
print(revenue.iloc[0])     # 240000: truy xuất bằng vị trí thứ nhất

print(cost.loc["Web"])     # 250000: truy xuất bằng nhãn
print(cost.iloc[0])       # 180000: truy xuất bằng vị trí thứ nhất
~~~

- **.loc[...]** chọn theo **nhãn**.
- **.iloc[...]** chọn theo **vị trí** (vị trí đầu tiên là 0).

Trong ví dụ, hai cách truy xuất revenue tình cờ ra cùng 240.000 ở Web, nhưng với cost thì nhãn Web ở vị trí cuối cùng. Không dùng vị trí để ghép hai nguồn trừ khi **thứ tự đã được xác minh**.

## 3. Trừ hai Series cùng tập nhãn nhưng khác thứ tự

Câu lệnh cốt lõi:

~~~python
profit = revenue - cost
print(profit)

print(profit.loc["Web"])      # -10000
print(profit.loc["App"])      # 180000
print(profit.loc["Partner"])  # 0
~~~

Về ý nghĩa, pandas căn theo nhãn:

\[
\begin{aligned}
\mathrm{profit}_{Web} &= 240.000-250.000=-10.000\ \mathrm{VND},\\
\mathrm{profit}_{App} &= 360.000-180.000=180.000\ \mathrm{VND},\\
\mathrm{profit}_{Partner} &= 120.000-120.000=0\ \mathrm{VND}.
\end{aligned}
\]

**Không cần hai Series có cùng thứ tự nhãn** để phép trừ đúng theo kênh. pandas sử dụng nhãn để căn chỉnh. Khi hai tập nhãn giống nhau nhưng thứ tự khác, kết quả vẫn ứng với đúng tên kênh; thứ tự hiển thị có thể được pandas xác định lại theo cách căn chỉnh, vì vậy không nên dựa vào thứ tự kết quả để suy ra kênh.

Nếu muốn kết quả theo đúng thứ tự doanh thu đã định, hãy **chỉ định lại thứ tự một cách tường minh**:

~~~python
profit_in_revenue_order = (revenue - cost).reindex(revenue.index)

print(profit_in_revenue_order.index.tolist())
# ['Web', 'App', 'Partner']

print(profit_in_revenue_order.tolist())
# [-10000, 180000, 0]
~~~

### 3.1. Kiểm tra bằng mệnh đề khẳng định

~~~python
expected = pd.Series(
    [-10_000, 180_000, 0],
    index=["Web", "App", "Partner"],
)

actual = (revenue - cost).reindex(expected.index)

pd.testing.assert_series_equal(
    actual, expected, check_names=False
)

assert revenue.index.is_unique
assert cost.index.is_unique
assert set(revenue.index) == set(cost.index)
~~~

Ba điều kiện sau có ý nghĩa khác nhau:

- **index.is_unique:** nhãn của mỗi Series không trùng trong tập dữ liệu kỳ vọng một hàng/kênh.
- **set(revenue.index) == set(cost.index):** hai bên có cùng tập kênh, **không đòi hỏi cùng thứ tự**.
- **assert_series_equal:** kiểm tra cả giá trị và cấu trúc Series sau khi cố định thứ tự (tham số **check_names=False** bỏ qua khác biệt tên Series trong phép so sánh này).

Đây là ví dụ có **kênh duy nhất**. Với dữ liệu khách hàng hoặc giao dịch có nhiều dòng cùng nhãn, phải tổng hợp về cấp phù hợp trước khi dùng phép tính kỳ vọng một giá trị trên mỗi nhãn.

### 3.2. Ngược lại, mảng NumPy tính theo vị trí

~~~python
wrong_by_position = revenue.to_numpy() - cost.to_numpy()

print(wrong_by_position)
# [  60000  240000 -130000]
~~~

Các phần tử NumPy bị ghép như sau:

| Vị trí | Tên kênh của doanh thu | Số tiền bị trừ (chi phí của kênh nào?) | Kết quả sai gán theo kênh doanh thu |
| ---: | --- | --- | ---: |
| 0 | Web | 180.000 của **App** | 60.000 |
| 1 | App | 120.000 của **Partner** | 240.000 |
| 2 | Partner | 250.000 của **Web** | -130.000 |

**Nguy hiểm:** tổng ba kết quả sai bằng **170.000 VND**, đúng bằng tổng lợi nhuận toàn tập vì phép cộng và trừ tổng không phụ thuộc thứ tự. **Đối soát chỉ tổng tiền có thể không phát hiện sai phân bổ theo kênh.** Cần kiểm tra **định danh kênh và giá trị theo từng kênh**.

Nếu thực sự cần mảng NumPy vì hiệu năng hoặc để dùng thuật toán khác, hãy **căn chỉnh bằng pandas trước**:

~~~python
aligned_cost = cost.reindex(revenue.index)

profit_numpy = revenue.to_numpy() - aligned_cost.to_numpy()

print(profit_numpy)
# [-10000 180000      0]
~~~

Chuyển sang **to_numpy()** sẽ bỏ nhãn. Chỉ nên làm sau khi đã kiểm tra và ghi nhận thứ tự đối tượng.

## 4. Nếu hai Series không có cùng tập nhãn thì sao?

Đây là tình huống thường gặp khi một nguồn chưa nhận được dữ liệu của một kênh hoặc có kênh mới.

Giả sử doanh thu có **Web, App, Partner**, nhưng bảng chi phí lại có **Web, App, Store**:

~~~python
revenue2 = pd.Series(
    {"Web": 240_000, "App": 360_000, "Partner": 120_000},
    name="revenue_vnd",
)

cost2 = pd.Series(
    {"App": 180_000, "Web": 250_000, "Store": 50_000},
    name="cost_vnd",
)

profit2 = revenue2 - cost2

print(profit2)
~~~

Kết quả theo nhãn (thứ tự dòng in có thể thay đổi):

| Nhãn | Doanh thu | Chi phí | profit2 |
| --- | ---: | ---: | ---: |
| Web | 240.000 | 250.000 | -10.000 |
| App | 360.000 | 180.000 | 180.000 |
| Partner | 120.000 | **không có nhãn Partner** | **NaN** |
| Store | **không có nhãn Store** | 50.000 | **NaN** |

Với phép toán Series–Series thông thường, pandas căn theo **hợp các nhãn (outer alignment)**. Ở những nhãn thiếu bên còn lại, kết quả trở thành **NaN** (không có giá trị số để thực hiện phép toán đầy đủ).

Có thể kiểm tra:

~~~python
print(set(revenue2.index) - set(cost2.index))
# {'Partner'}

print(set(cost2.index) - set(revenue2.index))
# {'Store'}

assert pd.isna(profit2.loc["Partner"])
assert pd.isna(profit2.loc["Store"])
assert profit2.loc["Web"] == -10_000
assert profit2.loc["App"] == 180_000
~~~

### 4.1. Nhãn thiếu khác với giá trị thiếu

Hai tình huống đều có thể tạo NaN nhưng nguyên nhân khác nhau:

1. **Thiếu nhãn:** Series chi phí **không có** mục Partner.
2. **Có nhãn nhưng giá trị là NaN:** Series chi phí **có** mục Partner, song số tiền chưa được ghi nhận.

Cách xử lý có thể khác. Thiếu nhãn có thể do chưa cập nhật bảng chi phí của kênh mới; có nhãn nhưng giá trị NaN có thể do lỗi tính hoặc dữ liệu nguồn thiếu. **Không tự đồng nhất cả hai với chi phí bằng 0**.

Một cách xem hai cột trên cùng bảng là dùng **pd.concat** theo trục cột:

~~~python
audit = pd.concat(
    [revenue2.rename("revenue_vnd"),
     cost2.rename("cost_vnd")],
    axis=1,
)

audit["profit_vnd"] = audit["revenue_vnd"] - audit["cost_vnd"]

print(audit)
print(audit.isna().sum())
~~~

Bảng này giữ được nhãn và cho thấy chính xác cột nào thiếu. Hãy dùng nó như một bảng **đối soát trước khi tính KPI**.

### 4.2. Vì sao sum có thể che mất lỗi?

~~~python
print(profit2.sum())
# 170000: pandas mặc định bỏ qua NaN khi sum

print(profit2.isna().sum())
# 2

print(profit2.notna().sum())
# 2
~~~

**Không kết luận rằng lợi nhuận của tất cả kênh là 170.000 VND** chỉ vì **profit2.sum()** trả về số đó. Mặc định nhiều hàm tổng hợp pandas như **sum** bỏ qua NaN; ở đây **Partner và Store chưa được tính lợi nhuận**.

Muốn kiểm soát rõ các phần tử thiếu trước khi tổng hợp:

~~~python
if profit2.isna().any():
    missing_labels = profit2.index[profit2.isna()].tolist()
    raise ValueError(f"Chưa tính được lợi nhuận cho: {missing_labels}")

# Chỉ chạy nếu toàn bộ lợi nhuận đã được xác nhận.
total_profit = profit2.sum()
~~~

Nếu việc thiếu dữ liệu là bình thường và muốn báo cáo KPI **trên phần đã có dữ liệu**, vẫn phải ghi rõ phạm vi, số nhãn được tính và số nhãn bị loại. **Tổng của tập con không mặc nhiên là tổng toàn bộ doanh nghiệp.**

## 5. Ba chiến lược xử lý nhãn không khớp

Không có một cách điền dữ liệu đúng cho mọi tình huống. Phải chọn theo **hợp đồng dữ liệu**, **đại lượng cần ước lượng** và mục đích phân tích.

| Chiến lược | Khi nào nên dùng | Rủi ro nếu không diễn giải |
| --- | --- | --- |
| **Báo lỗi và sửa nguồn** | Cả hai nguồn bắt buộc phải có đủ mọi kênh | Có thể trì hoãn báo cáo, nhưng giữ đúng chất lượng đầu vào |
| **Chỉ giữ nhãn có ở hai bên (inner)** | Chỉ phân tích các kênh đã có đủ doanh thu và chi phí | Không đại diện cho toàn bộ kênh; phải báo số bị loại |
| **Cho phép điền 0** | Nghiệp vụ xác nhận nhãn vắng mặt mang nghĩa **không phát sinh giá trị** | Điền 0 sai cho dữ liệu chưa được tải có thể làm lợi nhuận bị phóng đại hoặc giảm sai |

### 5.1. Báo lỗi khi thiếu tập nhãn

~~~python
missing_cost = revenue2.index.difference(cost2.index)
missing_revenue = cost2.index.difference(revenue2.index)

if len(missing_cost) or len(missing_revenue):
    raise ValueError(
        "Tập nhãn khác nhau; "
        f"thiếu chi phí: {missing_cost.tolist()}; "
        f"thiếu doanh thu: {missing_revenue.tolist()}"
    )
~~~

Đây thường là lựa chọn an toàn khi bài toán yêu cầu **lợi nhuận của toàn bộ kênh**. Chỉ báo cáo “PASS” nếu hai Series có cùng tập nhãn và các giá trị cần tính không thiếu.

### 5.2. Căn chỉnh theo giao nhãn với align(join="inner")

Nếu có chủ đích phân tích những kênh có dữ liệu ở cả hai nguồn:

~~~python
r_inner, c_inner = revenue2.align(cost2, join="inner")

profit_inner = r_inner - c_inner

assert set(profit_inner.index) == {"Web", "App"}
assert profit_inner.loc["Web"] == -10_000
assert profit_inner.loc["App"] == 180_000
~~~

**align** trả về hai Series đã được đặt vào **cùng tập nhãn và cùng thứ tự**. Với **join="inner"**, tập nhãn là **giao** của hai bên. Trong ví dụ, **Partner và Store bị loại**, nên **không được gọi kết quả này là lợi nhuận toàn bộ kênh**.

Ngoài **inner**, align còn có thể dùng **outer**, **left** hoặc **right**. Hãy chọn theo yêu cầu: outer giữ hợp nhãn, left ưu tiên chỉ mục bên trái, right ưu tiên chỉ mục bên phải. Các giá trị ở nhãn không tồn tại bên kia trở thành thiếu trừ khi có chính sách lấp giá trị phù hợp.

### 5.3. Điền giá trị bằng 0 khi thực sự có nghĩa kinh doanh

pandas cung cấp các phương thức phép toán như **Series.sub** với tham số **fill_value**:

~~~python
profit_assuming_zero = revenue2.sub(cost2, fill_value=0)

print(profit_assuming_zero.loc["Web"])      # -10000
print(profit_assuming_zero.loc["App"])      # 180000
print(profit_assuming_zero.loc["Partner"])  # 120000
print(profit_assuming_zero.loc["Store"])    # -50000
~~~

Ở đây phần thiếu được diễn giải như sau:

- Partner có doanh thu 120.000 VND, không có nhãn chi phí ⇒ giả định **chi phí bằng 0**.
- Store có chi phí 50.000 VND, không có nhãn doanh thu ⇒ giả định **doanh thu bằng 0**.

Nếu chi phí Partner chỉ **chưa tải về**, lợi nhuận 120.000 VND là **ước tính sai và quá cao**. Nếu Store là kênh không còn hoạt động nhưng vẫn có chi phí cố định, giả định doanh thu 0 có thể phù hợp, nhưng phải được xác nhận.

**fill_value=0 không có nghĩa thay mọi giá trị thiếu ở cả hai bên thành một kết quả hợp lệ.** Khi cùng một nhãn có giá trị thiếu ở **cả hai Series**, phép tính vẫn có thể trả NaN. Luôn kiểm tra dữ liệu sau phép toán.

### 5.4. reindex để chốt thứ tự, không để tự suy đoán số thiếu

~~~python
channels = pd.Index(["Web", "App", "Partner", "Store"])

r_ordered = revenue2.reindex(channels)
c_ordered = cost2.reindex(channels)

print(r_ordered.isna().sum())  # 1: Store
print(c_ordered.isna().sum())  # 1: Partner
~~~

**reindex** hữu ích để chốt danh sách kênh và thứ tự hiển thị. Nó đưa nhãn vào bộ chỉ mục mới và thường tạo NaN ở những nhãn chưa có dữ liệu.

Có thể dùng **reindex(..., fill_value=0)** nếu đã xác nhận giá trị thiếu do **nhãn mới** có nghĩa bằng 0. Nhưng hãy nhớ: **fill_value của reindex dành cho vị trí mới sinh ra**, không tự sửa mọi NaN đã có trong dữ liệu nguồn. Đừng dùng lấp 0 như phương pháp “sửa” mọi trường hợp thiếu.

## 6. Chỉ mục trùng: nhãn không còn xác định một đối tượng duy nhất

Series có thể có **hai dòng cùng nhãn**:

~~~python
revenue_duplicate = pd.Series(
    [100_000, 140_000, 360_000],
    index=["Web", "Web", "App"],
)

print(revenue_duplicate.index.is_unique)  # False
print(revenue_duplicate.loc["Web"])
# Hai giá trị 100000 và 140000, không phải một số duy nhất.
~~~

Nếu người phân tích nghĩ **một nhãn = một kênh**, đây là vấn đề về **cấp dữ liệu (grain)**.

Tính toán giữa Series có chỉ mục trùng có thể trả nhiều dòng cho cùng nhãn hoặc gặp cách căn chỉnh phức tạp; một số thao tác **reindex** còn từ chối chỉ mục không duy nhất. Đừng dựa vào hành vi phát sinh để quyết định doanh thu một kênh.

Trước khi tính **lợi nhuận theo kênh**, cần gom dòng doanh thu về **một giá trị trên mỗi kênh** theo quy tắc đã chốt:

~~~python
revenue_grouped = revenue_duplicate.groupby(level=0).sum()

assert revenue_grouped.index.is_unique
assert revenue_grouped.loc["Web"] == 240_000
assert revenue_grouped.loc["App"] == 360_000
~~~

**Không phải phép tổng hợp nào cũng là SUM.** Doanh thu giao dịch có thể cộng sau khi loại trùng; **tỷ lệ chuyển đổi**, **biên lợi nhuận** và **giá trị trung bình** thường cần gộp **tử số và mẫu số** rồi tính lại. Nếu hai dòng Web thực chất là **bản ghi trùng lặp**, SUM sẽ đếm thừa; phải khử trùng theo định danh giao dịch trước.

Với các bảng nhiều sự kiện/kênh/tuần, có thể dùng **MultiIndex** chứa nhiều cấp nhãn. Khi đó cũng phải xác định đang căn chỉnh ở **kênh**, **tuần** hay cặp **(kênh, tuần)**, không tự coi các nhãn cùng tên ở những kỳ khác nhau là cùng quan sát.

## 7. Kiểu nhãn, khoảng trắng và mã có số 0 đầu

Nhãn chỉ mục của pandas được so theo **giá trị và kiểu dữ liệu**, không theo ý người dùng rằng hai nhãn “trông giống nhau”.

Ví dụ mã khách hàng:

~~~python
sales_by_customer = pd.Series(
    [120_000],
    index=["000124"],
)

cost_by_customer = pd.Series(
    [80_000],
    index=["124"],
)

difference = sales_by_customer - cost_by_customer

assert difference.isna().all()
print(difference.index.tolist())
# Hai nhãn khác nhau: '000124' và '124'.
~~~

Chuỗi **"000124"** khác chuỗi **"124"**. Nếu nguồn của mã khách hàng có quy tắc cố định sáu ký tự, phải bảo toàn số 0 từ lúc nhập CSV/Excel. Không đổi cả hai nhãn thành số nguyên để ép trùng, vì có thể gộp những định danh thực sự khác nhau.

Những sai khác khác:

- **"Web"** và **"web"** khác nhau.
- **"Web"** và **"Web "** khác nhau do khoảng trắng cuối.
- Nhãn số nguyên **124** khác nhãn chuỗi **"124"** trong các phép ghép nhãn thông thường.
- Hai thời điểm có **múi giờ hoặc cấp thời gian** khác nhau cần chuẩn hóa đúng quy tắc trước khi căn theo ngày/giờ.

Có thể kiểm tra nhanh:

~~~python
print(revenue.index.dtype)
print(cost.index.dtype)

print(revenue.index.is_unique)
print(cost.index.is_unique)

print(revenue.index.difference(cost.index).tolist())
print(cost.index.difference(revenue.index).tolist())
~~~

**Đừng tự động strip, lower hoặc thêm số 0** cho mọi nhãn. Chỉ chuẩn hóa theo hợp đồng dữ liệu có thẩm quyền; ghi lại số nhãn bị thay đổi và kiểm tra xung đột sau chuẩn hóa.

## 8. Tỷ lệ cũng được căn chỉnh theo nhãn, nhưng cần kiểm tra mẫu số

Một ví dụ khác: dùng doanh thu và lợi nhuận ở mục 1 để tính **biên lợi nhuận từng kênh**.

\[
\mathrm{margin}_c
=\frac{\mathrm{profit}_c}{\mathrm{revenue}_c},
\quad \mathrm{revenue}_c>0.
\]

~~~python
profit = revenue - cost

margin_fraction = profit / revenue
margin_pct = (100.0 * margin_fraction).reindex(revenue.index)

print(margin_pct.round(2))
# Web        -4.17
# App        50.00
# Partner     0.00
~~~

**pandas căn theo nhãn** ngay cả khi dùng phép chia. Đơn vị của tử và mẫu đều là VND nên tỷ lệ là **không thứ nguyên**; nhân 100 để hiển thị phần trăm.

Nếu doanh thu bằng 0, phép chia không xác định hoặc có thể tạo vô cực. Trong dữ liệu thật, nên có kiểm tra **mẫu số dương**, đồng thời phân biệt doanh thu 0 với doanh thu thiếu. Không thay vô cực hoặc NaN bằng 0% để “làm sạch biểu đồ” khi chưa có quy tắc nghiệp vụ.

### Biên lợi nhuận toàn bộ kênh khác trung bình biên kênh

Biên gộp:

\[
\mathrm{Margin}_{\mathrm{all}}
=\frac{\sum_c \mathrm{profit}_c}{\sum_c \mathrm{revenue}_c}
=\frac{170.000}{720.000}
\approx23{,}61\%.
\]

Trung bình đơn giản ba tỷ lệ:

\[
\frac{-4{,}1667\%+50\%+0\%}{3}
\approx15{,}28\%.
\]

Hai phép đo có mẫu số và câu hỏi khác nhau. **23,61%** phản ánh phần lợi nhuận trên **tổng doanh thu**; **15,28%** phản ánh trung bình không trọng số theo **ba kênh**. Việc căn chỉnh nhãn đúng là điều kiện cần, nhưng người phân tích vẫn phải chọn **đại lượng đích** phù hợp.

Khi có giá trị thiếu, **không** tính ratio-of-sums trên một bên đầy đủ và bên kia bị thiếu rồi cho rằng dữ liệu đã được đối soát. Cần xác định tập kênh hợp lệ giống nhau ở tử và mẫu.

## 9. Xây dữ liệu từ DataFrame trước khi thành hai Series

Trong phân tích kinh doanh, hai Series thường không được viết tay mà đến từ truy vấn SQL, CSV, Excel hoặc các bảng tổng hợp.

Giả sử hai bảng **giả lập** ở một dòng/kênh:

~~~python
revenue_df = pd.DataFrame({
    "channel": ["Web", "App", "Partner"],
    "revenue_vnd": [240_000, 360_000, 120_000],
})

cost_df = pd.DataFrame({
    "channel": ["App", "Partner", "Web"],
    "cost_vnd": [180_000, 120_000, 250_000],
})

if revenue_df["channel"].duplicated().any():
    raise ValueError("Kênh trùng trong bảng doanh thu")
if cost_df["channel"].duplicated().any():
    raise ValueError("Kênh trùng trong bảng chi phí")

revenue_series = revenue_df.set_index("channel")["revenue_vnd"]
cost_series = cost_df.set_index("channel")["cost_vnd"]

profit_series = (revenue_series - cost_series).reindex(
    revenue_series.index
)

print(profit_series)
~~~

Với cùng dữ liệu, có thể **merge** rõ ràng để kiểm toán quan hệ giữa hai nguồn:

~~~python
audit_df = revenue_df.merge(
    cost_df,
    on="channel",
    how="outer",
    validate="one_to_one",
    indicator=True,
)

print(audit_df["_merge"].value_counts())

if (audit_df["_merge"] != "both").any():
    raise ValueError("Có kênh thiếu ở một trong hai nguồn")

audit_df["profit_vnd"] = (
    audit_df["revenue_vnd"] - audit_df["cost_vnd"]
)
~~~

Hai cách cho cùng lợi nhuận theo kênh khi dữ liệu hợp lệ. Với **merge**, tùy chọn **indicator=True** nêu rõ dòng có ở bên trái, bên phải hay cả hai; **validate="one_to_one"** kiểm tra điều kiện khóa duy nhất.

**Nguyên tắc:** bảo vệ **grain** (một kênh một dòng) ở tầng bảng; dùng Series để tính theo nhãn; đối soát lại nhãn trước khi loại bỏ chỉ mục chuyển sang NumPy hoặc mô hình hóa.

## 10. Hàm kiểm tra nghiêm ngặt trước khi trừ hai Series

Với báo cáo bắt buộc đầy đủ mọi kênh, có thể viết một hàm ngắn dùng lại:

~~~python
import pandas as pd
import numpy as np

def subtract_same_labels(left: pd.Series, right: pd.Series) -> pd.Series:
    """Trừ theo nhãn; yêu cầu cùng tập nhãn duy nhất và không thiếu số."""
    if not isinstance(left, pd.Series) or not isinstance(right, pd.Series):
        raise TypeError("Đầu vào phải là pandas Series")

    if not left.index.is_unique or not right.index.is_unique:
        raise ValueError("Index phải duy nhất ở cả hai nguồn")

    only_left = left.index.difference(right.index)
    only_right = right.index.difference(left.index)

    if len(only_left) or len(only_right):
        raise ValueError(
            f"Nhãn chỉ bên trái: {only_left.tolist()}; "
            f"chỉ bên phải: {only_right.tolist()}"
        )

    if left.isna().any() or right.isna().any():
        raise ValueError("Không được có giá trị thiếu trong phép trừ")

    if not (
        pd.api.types.is_numeric_dtype(left.dtype)
        and pd.api.types.is_numeric_dtype(right.dtype)
    ):
        raise TypeError("Giá trị phải có kiểu số")

    result = (left - right).reindex(left.index)

    if not np.isfinite(result.to_numpy(dtype=np.float64)).all():
        raise ValueError("Kết quả chứa NaN hoặc vô cực")

    return result


checked_profit = subtract_same_labels(revenue, cost)

assert checked_profit.loc["Web"] == -10_000
assert checked_profit.loc["App"] == 180_000
assert checked_profit.loc["Partner"] == 0
~~~

Hàm này **không tự đoán** chính sách xử lý dữ liệu thiếu. Nó chỉ chấp nhận một đại lượng số trên mỗi nhãn, cùng tập nhãn và dữ liệu không thiếu. Trước khi gọi hàm cần xác nhận **hai bên cùng đơn vị VND, cùng kỳ báo cáo và cùng định nghĩa kênh**: pandas không kiểm tra được những điều này.

Ví dụ sử dụng **np.float64** để kiểm tra tính hữu hạn; khi làm với số nguyên rất lớn, tiền tệ có độ chính xác đặc biệt hoặc kiểu decimal, cần một quy tắc kiểm tra phù hợp với miền dữ liệu. Không dùng float như nguồn quyết toán tài chính chỉ vì kiểm tra ở trên tiện lợi.

### Kiểm tra tự động cần có

| Kiểm tra | Ví dụ | Nếu bỏ qua |
| --- | --- | --- |
| **Nhãn có duy nhất không?** | revenue.index.is_unique | Có thể tính nhiều dòng cho một kênh |
| **Tập nhãn có giống nhau không?** | index.difference hai chiều | Kênh thiếu dễ bị im lặng loại khỏi tổng |
| **Giá trị có thiếu không?** | isna().sum() | KPI có thể bỏ qua NaN khi tổng hợp |
| **Kiểu giá trị có phải số không?** | is_numeric_dtype | Phép tính hoặc phép ghép có thể sai nghĩa |
| **Cùng đơn vị và thời gian?** | Metadata và hợp đồng nguồn | Cộng/trừ VND với nghìn VND hoặc các tháng khác nhau |
| **Thứ tự mong muốn là gì?** | reindex theo index đích | Gắn nhãn sai khi chuyển sang mảng NumPy |
| **Có tổng đối soát và mẫu theo từng nhãn?** | assert Web/App/Partner | Tổng đúng có thể che phân bổ sai |
| **Phép chia có mẫu số hợp lệ không?** | revenue > 0 trước khi tính margin | Có thể sinh inf hoặc tỷ lệ vô nghĩa |

## 11. Tác động tới phân khúc, kiểm định và dự báo

**Phân khúc:** Khi lấy doanh thu theo nhóm khách từ SQL rồi trừ chi phí theo nhóm từ CSV, hai nguồn có thể sắp xếp phân khúc khác nhau. Căn chỉnh theo nhãn giúp bảo toàn nhóm, nhưng cần kiểm tra nhóm mới hoặc bị đổi tên ở một nguồn. Nếu thiếu nhóm, không được mặc định số không khi chưa có chính sách.

**Kiểm định giả thuyết:** Tỷ lệ chuyển đổi thường là **số người chuyển đổi / số người đủ điều kiện** ở cùng nhóm và cùng kỳ. Hai Series tử số và mẫu số phải có **cùng nhóm**. Đồng thời, dữ liệu theo người có thể cần xem xét tính phụ thuộc khi một người xuất hiện nhiều lần; căn chỉnh chỉ mục không tự giải quyết thiết kế thống kê.

**Dự báo:** Khi so sánh dự báo và giá trị thực, hãy căn chỉnh theo **cùng thời điểm và cùng phân khúc**. Nếu trừ hai mảng NumPy chỉ theo vị trí trong khi hai bảng có tuần bị thiếu, sai số có thể ghép tuần sai. Nếu tự lấy giao nhãn, báo cáo sai số chỉ phản ánh những tuần có cả giá trị thực và dự báo; hãy nêu những tuần thiếu.

**Khuyến nghị kinh doanh:** Kết quả “lợi nhuận App 180.000 VND” là thông tin mô tả trong bộ dữ liệu giả lập. Nó không tự chứng minh App **hiệu quả hơn do bản thân kênh**: quy mô người dùng, phân bổ chi phí, khuyến mãi và sản phẩm có thể khác nhau. Cần chọn chỉ số chuẩn hóa hoặc thiết kế phân tích nhân quả nếu câu hỏi là tác động của việc thay đổi kênh.

## 12. Bài tập thực hành

Các bài tập chỉ dùng số liệu trong chính đề bài, không dùng dữ liệu từ bài học khác.

### Bài 1 — Hai Series khác thứ tự

Cho:

~~~python
import pandas as pd

sales = pd.Series([200, 300], index=["A", "B"])
expenses = pd.Series([80, 60], index=["B", "A"])
~~~

Hãy tính **sales - expenses** theo nhãn A, B. Sau đó tính sai theo vị trí bằng **to_numpy()** và giải thích vì sao tổng hai kết quả vẫn có thể giống nhau.

### Bài 2 — Thiếu nhãn

Cho:

~~~python
revenue = pd.Series({"Web": 240, "App": 360, "Partner": 120})
cost = pd.Series({"Web": 250, "App": 180, "Store": 50})
~~~

Hãy xác định những nhãn nào cho ra NaN khi thực hiện **revenue - cost**. Nêu kết quả của **revenue.sub(cost, fill_value=0)** và tình huống nào khiến giả định lấp số không không hợp lệ.

### Bài 3 — Dùng align

Với dữ liệu bài 2, dùng **align(join="inner")** để chỉ giữ các kênh có ở hai bên. Kết quả lợi nhuận Web và App là bao nhiêu? Có được gọi tổng hai kết quả là lợi nhuận của toàn bộ kênh không?

### Bài 4 — Kiểm tra nhãn trùng

Một Series doanh thu gồm hai dòng **Web** 100.000 và 140.000, cùng một dòng **App** 360.000. Vì sao cần kiểm tra trùng nhãn trước khi ghép với chi phí một dòng/kênh? Nếu ba dòng là các giao dịch hợp lệ không trùng, tổng doanh thu Web là bao nhiêu?

### Bài 5 — Tỷ lệ gộp

Với dữ liệu mục 1: doanh thu Web 240.000, App 360.000, Partner 120.000 VND; chi phí Web 250.000, App 180.000, Partner 120.000 VND. Hãy tính biên lợi nhuận từng kênh và **biên lợi nhuận trên tổng doanh thu**. Vì sao không dùng trung bình đơn giản tỷ lệ ba kênh làm biên toàn tập?

### Bài 6 — Mã khách hàng và thứ tự dự báo

Một bảng giá trị thực theo mã khách chứa các nhãn **"000124"**, **"000007"**; bảng dự báo chứa **"124"**, **"000007"**. Một người chuyển cả hai sang NumPy rồi tính MAE. Có những vấn đề gì và phải xử lý ra sao trước khi đo sai số?

### Gợi ý tự đối chiếu

1. **Bài 1:** Theo nhãn: A \(200-60=140\), B \(300-80=220\). Theo vị trí, kết quả bị gán A \(200-80=120\), B \(300-60=240\). Cả hai tổng bằng **360** do phép cộng/trừ tổng không phụ thuộc thứ tự, nhưng **phân bổ theo nhãn khác nhau**.
2. **Bài 2:** Partner và Store thành **NaN** vì thiếu nhãn ở một phía. Khi fill_value=0: Web **-10**, App **180**, Partner **120**, Store **-50**. Nếu Partner chỉ chưa nhập chi phí, coi chi phí bằng 0 sẽ làm kết quả sai.
3. **Bài 3:** Giao nhãn gồm Web và App; lợi nhuận Web **-10**, App **180**. Tổng **170** chỉ thuộc **hai kênh có đủ dữ liệu**, không phải tổng của mọi kênh.
4. **Bài 4:** Nhãn trùng khiến một kênh có nhiều giá trị và phép ghép không còn một–một; cần xác định **cấp dữ liệu**. Nếu hai dòng Web là hai giao dịch riêng biệt đã đối soát, tổng Web là **240.000 VND**.
5. **Bài 5:** Web **-4,17%**; App **50%**; Partner **0%**. Lợi nhuận tổng **170.000 VND**, doanh thu tổng **720.000 VND**, nên biên gộp **23,61%**. Trung bình không trọng số theo kênh khoảng **15,28%** không phản ánh tỷ trọng doanh thu khác nhau.
6. **Bài 6:** **"000124"** và **"124"** là nhãn khác nhau; việc chuyển thành NumPy làm mất thông tin nhãn và có thể ghép sai khách hoặc tính sai MAE. Cần bảo toàn mã gốc từ nguồn, kiểm tra tập khóa, xử lý khác biệt theo hợp đồng mã có thẩm quyền, căn chỉnh dự báo và thực tế theo **cùng mã** rồi mới đo sai số.

## Kết luận

**Phép toán giữa hai pandas Series căn chỉnh theo nhãn chỉ mục, không chỉ theo vị trí phần tử.** Nhờ đó có thể tính đúng khi hai nguồn sắp xếp khác thứ tự, nhưng sẽ xuất hiện **NaN** nếu nhãn không khớp, hoặc sai nghĩa nếu nhãn trùng, thiếu dữ liệu bị tự lấp 0 hay chuyển sang mảng NumPy trước khi căn chỉnh. Trong DATA_ANALYTICS, hãy kiểm tra **tính duy nhất của chỉ mục, tập nhãn, giá trị thiếu, đơn vị đo, kỳ dữ liệu và quy tắc tổng hợp** trước khi dùng kết quả để tính KPI, kiểm định, phân khúc, dự báo và khuyến nghị kinh doanh có căn cứ.
