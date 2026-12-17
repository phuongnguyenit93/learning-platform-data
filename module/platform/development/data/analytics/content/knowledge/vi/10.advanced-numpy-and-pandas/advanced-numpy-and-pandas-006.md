# Dùng merge với validate và indicator để kiểm tra khóa trùng và khóa chưa khớp

> **Chương:** NumPy và pandas nâng cao  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** nối DataFrame đúng cấp độ bản ghi; dùng `merge(validate=...)` kiểm tra quan hệ khóa kỳ vọng, `merge(indicator=True)` tìm bản ghi chưa khớp; phát hiện việc nhân dòng làm sai KPI và xây dựng quy trình đối soát trước khi phân tích.

## 1. Tại sao một phép merge có thể làm sai doanh thu?

Giả sử nhóm phân tích có bảng giao dịch và bảng thông tin khách hàng. Mục tiêu là tính **doanh thu từ giao dịch hoàn tất theo vùng khách hàng**. Ta cần ghép `region` từ bảng khách hàng vào từng giao dịch qua `customer_id`.

Nếu một khách hàng có nhiều giao dịch, `customer_id` **được phép lặp ở bảng giao dịch**. Ngược lại, nếu bảng danh mục được định nghĩa là **một dòng/khách hàng**, `customer_id` phải duy nhất ở bảng đó. Khi danh mục vô tình chứa hai dòng cùng khách hàng, một giao dịch có thể nhân thành hai dòng sau `merge` và tiền bị cộng trùng.

Cũng có trường hợp một giao dịch tham chiếu mã khách hàng không tồn tại ở danh mục. Nếu chỉ dùng `INNER JOIN`, giao dịch đó có thể **biến mất khỏi số liệu**. Nếu dùng `LEFT JOIN` nhưng mặc định bỏ các nhóm có `region` trống khi tính tổng, doanh thu của giao dịch không khớp cũng có thể âm thầm biến mất khỏi báo cáo theo vùng.

Hai tham số của `pandas.merge` giúp phát hiện những vấn đề này:

- **`validate`**: kiểm tra giả định **tính duy nhất của khóa** ở một hoặc cả hai phía trước khi chấp nhận phép nối.
- **`indicator`**: thêm cột chỉ rõ mỗi dòng kết quả khớp hai phía hay chỉ xuất hiện ở một phía.

**Điểm mấu chốt:** hai tham số giúp **phát hiện**, không tự sửa dữ liệu. Việc quyết định một khóa trùng có hợp lệ hay một giao dịch chưa khớp cần giữ/loại phải dựa trên grain và quy tắc nghiệp vụ.

## 2. Đọc đúng quan hệ khóa trước khi chọn validate

**Grain** là ý nghĩa của một dòng. Trong ví dụ:

| Bảng | Một dòng đại diện cho | Khóa bản ghi cần duy nhất | Khóa dùng để nối |
|:--|:--|:--|:--|
| `transactions` | Một giao dịch | `transaction_id` | `customer_id` |
| `customers` | Một khách hàng trong danh mục hiện tại | `customer_id` | `customer_id` |
| Đầu ra sau `LEFT JOIN` hợp lệ | Một giao dịch kèm vùng khách hàng, nếu có | `transaction_id` | — |

Một khách hàng có thể phát sinh nhiều giao dịch. Vì vậy quan hệ kỳ vọng từ **giao dịch (bên trái)** sang **khách hàng (bên phải)** là **nhiều–một** (*many-to-one*).

| Giá trị `validate` | Điều kiện pandas kiểm tra | Trường hợp thường gặp |
|:--|:--|:--|
| `"one_to_one"` hoặc `"1:1"` | Khóa nối duy nhất **ở cả hai bên**. | Ghép hai bảng đều có một dòng/`order_id`. |
| `"one_to_many"` hoặc `"1:m"` | Khóa duy nhất ở **bên trái**; bên phải được phép lặp. | Danh mục khách hàng **trái** nối sang giao dịch **phải**. |
| `"many_to_one"` hoặc `"m:1"` | Khóa duy nhất ở **bên phải**; bên trái được phép lặp. | Giao dịch **trái** nối với danh mục khách hàng **phải**. |
| `"many_to_many"` hoặc `"m:m"` | **Không kiểm tra tính duy nhất** của khóa. | Chỉ dùng khi quan hệ nhiều–nhiều đã được xác nhận và số dòng tạo ra là chủ đích. |

Trong bài này, sử dụng:

```python
transactions.merge(
    customers,
    on="customer_id",
    how="left",
    validate="many_to_one",
    indicator=True,
)
```

**Không nên chọn `many_to_many` chỉ để tránh một lỗi `MergeError`.** Lỗi có thể chính là bằng chứng phát hiện danh mục bị trùng và KPI sẽ bị nhân dòng. Ngược lại, chọn `one_to_one` cho bảng giao dịch lặp `customer_id` sẽ từ chối cả dữ liệu hoàn toàn hợp lệ vì chọn sai loại quan hệ.

## 3. Dữ liệu mẫu: có khóa chưa khớp nhưng không có khóa trùng bên phải

Toàn bộ dữ liệu dưới đây **giả định để học tập**, không phải dữ liệu khách hàng thực. Mỗi `transaction_id` duy nhất trên toàn hệ thống. Số tiền tính bằng **đồng Việt Nam (VND)**, giá trị nguyên, không có `NULL` ở các khóa và cột tiền trong bộ mẫu. Chỉ giao dịch trạng thái `completed` được tính vào KPI doanh thu minh họa.

**Bảng `transactions` — 7 giao dịch:**

| transaction_id | customer_id | transaction_date | status | amount_vnd |
|:--|:--|:--|:--|--:|
| T001 | C01 | 2026-10-02 | completed | 100.000 |
| T002 | C02 | 2026-10-02 | completed | 200.000 |
| T003 | C01 | 2026-10-03 | completed | 150.000 |
| T004 | C03 | 2026-10-04 | refunded | 50.000 |
| T005 | C99 | 2026-10-05 | completed | 120.000 |
| T006 | C02 | 2026-10-06 | completed | 80.000 |
| T007 | C04 | 2026-10-07 | completed | 170.000 |

**Bảng `customers` — 4 khách hàng trong danh mục:**

| customer_id | region |
|:--|:--|
| C01 | Bắc |
| C02 | Nam |
| C03 | Trung |
| C05 | Đông |

Danh mục cố ý **thiếu C04 và C99**, còn C05 **có trong danh mục nhưng không phát sinh giao dịch**. Trong `transactions`, C01 xuất hiện ở T001 và T003; C02 xuất hiện ở T002 và T006. Đây là các khóa lặp **hợp lệ của phía nhiều**, không phải hai bản sao của cùng giao dịch.

### Trước khi nối, kiểm tra gì?

1. **Khóa bản ghi giao dịch:** `transaction_id` không trống và không trùng.
2. **Khóa danh mục:** `customer_id` không trống và duy nhất, đúng grain “một dòng/khách hàng”.
3. **Khóa liên kết:** hai bên cùng biểu diễn mã khách hàng, cùng định dạng và kiểu dữ liệu. Mã có số 0 đầu phải giữ dạng chuỗi nếu số 0 có ý nghĩa.
4. **Phạm vi danh mục:** đã chốt tại ngày nào, có đủ khách hàng theo kỳ báo cáo không, có bảng lịch sử phiên bản hay không?

Các kiểm tra này giải thích **vì sao** sử dụng `validate="many_to_one"`; không nên chọn tham số tùy hứng sau khi thấy kết quả.

## 4. Dùng merge(validate=..., indicator=...) để đối soát

### 4.1. LEFT JOIN: giữ tất cả giao dịch

```python
joined = transactions.merge(
    customers,
    on="customer_id",
    how="left",
    validate="many_to_one",
    indicator=True,
)
```

`validate="many_to_one"` yêu cầu `customers.customer_id` duy nhất; với dữ liệu mẫu, điều kiện này **đạt**. `indicator=True` tạo cột đặc biệt `_merge` với ba nhãn:

| Giá trị `_merge` | Ý nghĩa | Có thể xuất hiện trong `how="left"`? |
|:--|:--|:--|
| `both` | Khóa tìm thấy ở cả hai bảng. | Có |
| `left_only` | Dòng từ `transactions` không có mã khớp ở `customers`. | Có |
| `right_only` | Dòng chỉ có ở `customers`. | **Không**, vì `LEFT JOIN` không lấy riêng các dòng phía phải. |

**Kết quả logic trên bộ mẫu** (thứ tự trình bày được sắp theo `transaction_id`; không dựa vào thứ tự mặc định của phép merge):

| transaction_id | customer_id | amount_vnd | region | _merge |
|:--|:--|--:|:--|:--|
| T001 | C01 | 100.000 | Bắc | both |
| T002 | C02 | 200.000 | Nam | both |
| T003 | C01 | 150.000 | Bắc | both |
| T004 | C03 | 50.000 | Trung | both |
| T005 | C99 | 120.000 | `NaN` | **left_only** |
| T006 | C02 | 80.000 | Nam | both |
| T007 | C04 | 170.000 | `NaN` | **left_only** |

**Các kiểm tra phải khớp:**

- `len(transactions) = 7` và `len(joined) = 7`: không phát sinh thêm dòng, vì mỗi giao dịch có **tối đa một** khách hàng khớp.
- `both = 5` dòng; `left_only = 2` dòng (T005 và T007); `right_only = 0` dòng trong kết quả LEFT JOIN.
- `transaction_id` vẫn duy nhất. `region` của hai dòng chưa khớp đang thiếu, không được tự suy đoán.

Lưu ý: `validate` chỉ kiểm tra **tính duy nhất của khóa nối**, không bắt buộc tất cả khóa phải tìm được đối tác. Vì vậy `validate="many_to_one"` **PASS** dù có hai dòng `left_only`. Muốn đánh giá **độ phủ**, phải dùng `indicator` và đối soát thêm với nguồn.

### 4.2. OUTER JOIN: tìm cả mã ở danh mục không có giao dịch

```python
outer = transactions.merge(
    customers,
    on="customer_id",
    how="outer",
    validate="many_to_one",
    indicator=True,
)
```

Lúc này kết quả chứa:

| Trạng thái | Số dòng | Mã liên quan |
|:--|--:|:--|
| `both` | **5** | T001, T002, T003, T004, T006 |
| `left_only` | **2** | T005 (C99), T007 (C04) |
| `right_only` | **1** | C05 (Đông), không có `transaction_id` |
| **Tổng dòng OUTER JOIN** | **8** | 7 dòng từ giao dịch + 1 khách hàng chỉ ở danh mục |

**Đọc đúng ý nghĩa `right_only`:** C05 tồn tại ở danh mục nhưng **không có giao dịch trong bảng đầu vào**. Không kết luận đây là khách hàng “không bao giờ giao dịch”: có thể họ giao dịch ngoài kỳ, ở nguồn khác hoặc dữ liệu nguồn chưa hoàn tất.

Trong `indicator` có thể thay tên cột mặc định `_merge` bằng `indicator="join_status"` nếu muốn dùng tên dễ hiểu trong báo cáo. Giá trị của cột vẫn là `left_only`, `right_only`, `both`.

## 5. Ví dụ Python hoàn chỉnh, có assertion đối soát

Đoạn mã dưới đây sử dụng `pandas` và **tạo đủ dữ liệu ngay trong bộ nhớ**, không cần tệp bên ngoài. Đây là mã để người học chạy và tự kiểm tra; tài liệu không tuyên bố đã thực thi mã trong một môi trường cụ thể.

```python
import pandas as pd

transactions = pd.DataFrame(
    [
        ("T001", "C01", "2026-10-02", "completed", 100000),
        ("T002", "C02", "2026-10-02", "completed", 200000),
        ("T003", "C01", "2026-10-03", "completed", 150000),
        ("T004", "C03", "2026-10-04", "refunded", 50000),
        ("T005", "C99", "2026-10-05", "completed", 120000),
        ("T006", "C02", "2026-10-06", "completed", 80000),
        ("T007", "C04", "2026-10-07", "completed", 170000),
    ],
    columns=[
        "transaction_id", "customer_id", "transaction_date",
        "status", "amount_vnd",
    ],
)

customers = pd.DataFrame(
    [
        ("C01", "Bắc"),
        ("C02", "Nam"),
        ("C03", "Trung"),
        ("C05", "Đông"),
    ],
    columns=["customer_id", "region"],
)

# 1. Kiểm tra grain và khóa trước khi nối.
assert transactions["transaction_id"].notna().all()
assert transactions["transaction_id"].is_unique
assert transactions["customer_id"].notna().all()
assert customers["customer_id"].notna().all()
assert customers["customer_id"].is_unique
assert transactions["amount_vnd"].notna().all()

# 2. LEFT JOIN: n:1, không được làm thay đổi số giao dịch.
left = transactions.merge(
    customers,
    on="customer_id",
    how="left",
    validate="many_to_one",
    indicator=True,
)
assert len(left) == len(transactions) == 7
assert left["transaction_id"].is_unique
assert int(left["_merge"].eq("both").sum()) == 5
assert int(left["_merge"].eq("left_only").sum()) == 2
assert int(left["_merge"].eq("right_only").sum()) == 0

unmatched = left.loc[
    left["_merge"].eq("left_only"),
    ["transaction_id", "customer_id", "amount_vnd"],
]
assert set(unmatched["transaction_id"]) == {"T005", "T007"}

# 3. OUTER JOIN: còn thấy khách hàng không có giao dịch.
outer = transactions.merge(
    customers,
    on="customer_id",
    how="outer",
    validate="many_to_one",
    indicator=True,
)
assert len(outer) == 8
assert int(outer["_merge"].eq("both").sum()) == 5
assert int(outer["_merge"].eq("left_only").sum()) == 2
assert int(outer["_merge"].eq("right_only").sum()) == 1
assert set(outer.loc[
    outer["_merge"].eq("right_only"), "customer_id"
]) == {"C05"}

# 4. Tính KPI chỉ từ completed và giữ riêng nhóm chưa khớp.
completed = left.loc[left["status"].eq("completed")].copy()
completed["region_report"] = completed["region"].fillna("CHUA_KHOP")
revenue_by_region = (
    completed.groupby("region_report")["amount_vnd"].sum().to_dict()
)
assert revenue_by_region == {
    "Bắc": 250000,
    "Nam": 280000,
    "CHUA_KHOP": 290000,
}
assert len(completed) == 6
assert int(completed["amount_vnd"].sum()) == 820000
assert int(completed.loc[
    completed["_merge"].eq("both"), "amount_vnd"
].sum()) == 530000
assert int(completed.loc[
    completed["_merge"].eq("left_only"), "amount_vnd"
].sum()) == 290000

print("LEFT JOIN:", left["_merge"].value_counts().to_dict())
print("OUTER JOIN:", outer["_merge"].value_counts().to_dict())
print("Khóa chưa khớp:\n", unmatched.to_string(index=False))
print("Doanh thu hoàn tất theo vùng:", revenue_by_region)
```

Các `assert` biến giả định thành **điều kiện kiểm soát**. Trong pipeline thật, thay vì chỉ dừng với lỗi, có thể ghi bảng ngoại lệ/nhật ký, gắn mức nghiêm trọng và chặn công bố KPI khi tỷ lệ chưa khớp vượt mức được phê duyệt.

## 6. Đối chiếu KPI: tránh làm mất doanh thu của khóa chưa khớp

Trong dữ liệu mẫu, có **6 giao dịch completed**: T001, T002, T003, T005, T006, T007. T004 là `refunded` nên không đóng góp vào doanh thu completed của bài này.

```text
Doanh thu completed trước khi nối
= 100.000 + 200.000 + 150.000 + 120.000 + 80.000 + 170.000
= 820.000 VND
```

Nếu chỉ báo cáo theo những giao dịch có `region` khớp, ta còn:

| Nhóm vùng khi tính từ LEFT JOIN | Mã giao dịch completed | Doanh thu (VND) |
|:--|:--|--:|
| Bắc | T001, T003 | **250.000** |
| Nam | T002, T006 | **280.000** |
| **CHUA_KHOP** | T005, T007 | **290.000** |
| **Tổng** | **6 giao dịch** | **820.000** |

Giao dịch refunded T004 thuộc vùng Trung nhưng **không nằm trong bảng doanh thu completed**. C05 (Đông) không có giao dịch nên cũng không xuất hiện trong báo cáo doanh thu phát sinh; nếu muốn danh sách đầy đủ các vùng kể cả giá trị 0, phải nêu riêng yêu cầu và chuẩn bị bảng phạm vi vùng.

**Hai sai lầm dễ gặp:**

1. Sử dụng `how="inner"` và tính doanh thu từ kết quả: T005/T007 mất đi, doanh thu chỉ còn **530.000 VND**, thấp hơn tổng completed **290.000 VND**.
2. Dùng `LEFT JOIN` nhưng nhóm trực tiếp theo `region` với `groupby("region")` mặc định bỏ nhóm khóa `NaN`: cũng có thể chỉ báo các vùng đã khớp, làm **290.000 VND** không xuất hiện trong bảng tổng hợp theo vùng.

**Cách diễn giải đúng:** tại thời điểm đối soát, có **2/7 giao dịch (28,57%)** chưa khớp danh mục; trong **6 giao dịch completed**, có **2/6 (33,33%)** giao dịch chưa khớp, tương đương **290.000/820.000 ≈ 35,37%** doanh thu completed. Tỷ lệ chưa khớp theo **số dòng** và theo **giá trị tiền** trả lời hai câu hỏi chất lượng dữ liệu khác nhau. Nếu phải báo cáo ngay, giữ nhóm **chưa khớp** và ghi giới hạn thay vì gán vùng đoán chừng.

## 7. Kiểm tra khóa trùng: validate ngăn lỗi nhân dòng

Giả sử bảng danh mục gặp lỗi xuất dữ liệu và có thêm một dòng `customer_id = C02` với vùng `"Nam_cu"`. Danh mục bây giờ chứa hai dòng cho cùng mã khách hàng, trong khi đã cam kết **một dòng/khách hàng**.

| customer_id | region |
|:--|:--|
| C01 | Bắc |
| C02 | Nam |
| C03 | Trung |
| C05 | Đông |
| **C02** | **Nam_cu** |

Vì T002 và T006 đều thuộc C02, mỗi giao dịch này sẽ ghép với **hai** dòng danh mục. Kết quả:

| Điều kiểm tra | Danh mục đúng | Danh mục trùng C02 |
|:--|--:|--:|
| Số dòng sau `LEFT JOIN` nếu **không dùng validate** | **7** | **9** |
| Số giao dịch completed duy nhất | **6** | **6** |
| Số dòng completed sau nối | **6** | **8** |
| Tổng tiền completed nếu cộng trực tiếp các dòng sau nối | **820.000 VND** | **1.100.000 VND** |
| Sai lệch do nhân dòng | 0 | **+280.000 VND** |

Mức tăng sai **280.000 VND** chính là T002 (200.000) + T006 (80.000) được cộng thêm một lần. Kiểm tra **số `transaction_id` duy nhất** vẫn có thể trả 6, nên **chỉ kiểm tra `nunique` chưa đủ**; phải so cả **số dòng sau nối**, kiểm tra khóa trùng ở danh mục và dùng `validate`.

```python
from pandas.errors import MergeError

# Thêm bản ghi thứ hai cho C02 vào danh mục đúng.
extra = customers.loc[
    customers["customer_id"].eq("C02")
].assign(region="Nam_cu")
bad_customers = pd.concat([customers, extra], ignore_index=True)

assert bad_customers["customer_id"].duplicated().any()

# Phép nối không bảo vệ sẽ nhân bản giao dịch T002 và T006.
bad_join = transactions.merge(
    bad_customers, on="customer_id", how="left"
)
assert len(bad_join) == 9
bad_revenue = bad_join.loc[
    bad_join["status"].eq("completed"), "amount_vnd"
].sum()
assert int(bad_revenue) == 1100000  # Sai: đã cộng lặp 280.000 VND.

try:
    transactions.merge(
        bad_customers,
        on="customer_id",
        how="left",
        validate="many_to_one",
        indicator=True,
    )
except MergeError:
    print("PASS kiểm soát: phát hiện khóa khách hàng trùng ở bên phải")
else:
    raise AssertionError("Lẽ ra phải từ chối phép nối n:1")
```

**Không dùng `drop_duplicates("customer_id")` một cách tùy tiện.** Cần tra cứu nguyên nhân: bản ghi lặp hệt do tải hai lần, bản ghi lịch sử vùng hợp lệ ở hai thời kỳ, hay mâu thuẫn thực sự? Nếu là danh mục lưu lịch sử (*slowly changing dimension*), grain có thể là **một phiên bản/khách hàng**, không còn một dòng/`customer_id`. Khi đó muốn nối vùng tại ngày giao dịch phải có **quy tắc hiệu lực theo thời gian**, không đơn thuần ép giữ “dòng đầu tiên”.

## 8. Những bẫy validate/indicator không tự phát hiện hết

### 8.1. Khóa NULL ở hai phía có thể khớp nhau trong pandas

Khác với cách so sánh `NULL = NULL` trong SQL thông thường, `pandas.merge` có thể **ghép các dòng khóa thiếu ở hai phía với nhau**. Nếu một bảng giao dịch có `customer_id` trống và bảng khách hàng cũng có một dòng `customer_id` trống, `indicator` có thể báo `both`, dù nghiệp vụ **không có khách hàng được định danh hợp lệ**.

```python
left_null = pd.DataFrame({
    "customer_id": [None],
    "amount_vnd": [100000],
})
right_null = pd.DataFrame({
    "customer_id": [None],
    "region": ["Không hợp lệ"],
})

demo = left_null.merge(
    right_null,
    on="customer_id",
    how="left",
    validate="many_to_one",
    indicator=True,
)
assert demo.loc[0, "_merge"] == "both"
# Không xem đây là một khách hàng được nhận diện!
```

Vì thế, **kiểm tra `notna()` trên khóa hai phía trước khi nối** là bước riêng, không được thay bằng `indicator`. Nếu khách vãng lai không có mã là trường hợp hợp lệ, cần có quy tắc phân loại riêng và không tạo một mã giả chung khiến nhiều khách khác nhau bị ghép thành một người.

### 8.2. Ghép đúng khóa nhưng sai phiên bản dữ liệu

Nếu cả `transactions` và `customers` đều có khóa chuẩn, `validate` vẫn không phát hiện:

- Danh mục khách hàng bị thiếu một phần do nạp trễ hoặc trích xuất sai thời điểm.
- Mã khách hàng khác cách biểu diễn, ví dụ `"0012"` và `12`; phải chuẩn hóa theo hợp đồng dữ liệu, **không tùy ý bỏ số 0** khi số 0 có ý nghĩa.
- Dữ liệu thuộc nhiều công ty/cửa hàng mà `customer_id` chỉ duy nhất **trong từng công ty**. Khi đó phải nối **khóa ghép**, chẳng hạn `on=["tenant_id", "customer_id"]`, thay vì chỉ `customer_id`.
- Khách chuyển vùng theo thời gian nhưng danh mục chỉ lưu vùng hiện tại; kết quả “vùng tại ngày giao dịch” có thể sai dù khóa khớp hoàn toàn.
- Quan hệ nhiều–nhiều được cố ý thiết kế (ví dụ một giao dịch có nhiều mã khuyến mại). `validate="many_to_many"` không đưa ra cảnh báo nhân dòng; cần phân bổ giá trị, nhóm lại hoặc chọn grain KPI phù hợp.

### 8.3. Indicator khác kiểm tra cardinality và kiểm tra đầy đủ

| Câu hỏi | Phép kiểm tra nên dùng |
|:--|:--|
| Bảng danh mục có trùng khóa ở grain dự kiến không? | `customers["customer_id"].duplicated()`, rồi `validate="many_to_one"`. |
| Khóa nào ở bảng giao dịch không tìm được khách hàng? | `indicator=True` + lọc `_merge == "left_only"`. |
| Khách nào có ở danh mục nhưng không có giao dịch trong tập nguồn? | `how="outer"` + `_merge == "right_only"`. |
| Phép nối có làm nhân bản dòng giao dịch không? | So `len()` trước/sau, `transaction_id.is_unique` và kiểm tra quan hệ mong đợi. |
| Doanh thu có bị mất sau nhóm theo vùng không? | So tổng `completed` trước merge và tổng theo vùng **kể cả nhóm chưa khớp**. |
| Danh mục đã đầy đủ cho kỳ phân tích chưa? | Đối soát nguồn, phạm vi, thời điểm chốt, lịch sử hiệu lực và thống kê thiếu. |

## 9. Quy trình áp dụng vào phân tích kinh doanh

Khi chuẩn bị dữ liệu cho báo cáo, phân khúc hoặc kiểm định giả thuyết:

1. **Chốt câu hỏi và grain:** muốn kết quả một dòng/giao dịch, một dòng/khách hàng hay một dòng/phiên bản khách hàng?
2. **Xác định hợp đồng khóa:** tên cột, kiểu dữ liệu, khóa có thể `NULL` không, khóa đơn hay khóa ghép, phạm vi duy nhất và thời điểm hiệu lực.
3. **Kiểm tra nguồn trước merge:** số dòng, số khóa duy nhất, khóa trống/trùng, tính đầy đủ và mốc snapshot của từng bảng.
4. **Dùng `validate` phù hợp với quan hệ thực tế:** chẳng hạn fact giao dịch trái, dimension khách hàng phải → `many_to_one`.
5. **Bật `indicator` và chọn loại join theo mục tiêu:** `left` để giữ mọi giao dịch; `outer` khi cần đối soát cả hai phía. Kiểm tra `left_only` và `right_only` theo mã và theo giá trị tiền.
6. **Kiểm tra lại số dòng và KPI:** không chỉ tổng tiền, mà cả số mã giao dịch duy nhất, doanh thu `completed` trước/sau và tổng theo nhóm chưa khớp.
7. **Xử lý ngoại lệ có căn cứ:** tra cứu bản ghi thiếu, giải quyết lịch sử dimension, thống nhất các nhóm hợp lệ. Lưu danh sách ID lỗi ở môi trường được phép và ghi tỷ lệ ảnh hưởng trong báo cáo.
8. **Lưu khả năng tái chạy:** phiên bản dữ liệu, danh sách khóa nối, chế độ `how`/`validate`, cách xử lý `NULL`, kết quả kiểm tra và thời điểm công bố.

**Nguyên tắc chất lượng:** với KPI quan trọng, chỉ công bố “theo vùng khách hàng” sau khi hiểu rõ **phần doanh thu chưa gán được vùng**. Dữ liệu đầy đủ về số dòng không nhất thiết đồng nghĩa đầy đủ về quan hệ tham chiếu.

## 10. Bài tập tự kiểm tra

**Tình huống độc lập:** một cửa hàng có bốn giao dịch, mỗi mã giao dịch là duy nhất. Chỉ dòng `completed` góp vào doanh thu:

**Bảng `sales`**

| sale_id | campaign_id | status | amount_vnd |
|:--|:--|:--|--:|
| U01 | K01 | completed | 50.000 |
| U02 | K02 | completed | 70.000 |
| U03 | K01 | refunded | 20.000 |
| U04 | K99 | completed | 30.000 |

**Bảng `campaigns`**

| campaign_id | channel |
|:--|:--|
| K01 | Online |
| K03 | Store |

Hãy tự trả lời **trước khi xem đáp án**:

1. Nếu `sales` đứng bên trái và `campaigns` đứng bên phải, nên chọn `validate` nào? Vì sao `one_to_one` không phù hợp?
2. `LEFT JOIN` với `indicator=True` sẽ trả bao nhiêu dòng `both`, `left_only`, `right_only`? `OUTER JOIN` sẽ trả bao nhiêu dòng mỗi loại?
3. Doanh thu completed **toàn nguồn** là bao nhiêu? Bao nhiêu VND thuộc giao dịch completed **chưa khớp chiến dịch**?
4. Nếu danh mục `campaigns` được thêm **một dòng K01 thứ hai**, phép nối `LEFT JOIN` không có validate sẽ có bao nhiêu dòng? Doanh thu completed bị đội lên bao nhiêu? `validate="many_to_one"` có phát hiện được không?

### Đáp án tự đối chiếu

1. `"many_to_one"`: nhiều giao dịch có thể cùng `campaign_id` K01, nhưng bảng chiến dịch dự kiến một dòng/mã. `"one_to_one"` sẽ không chấp nhận K01 lặp ở bên trái dù quan hệ đó hợp lệ.
2. `LEFT JOIN` trả **4 dòng**: `both = 2` (U01, U03), `left_only = 2` (U02, U04), `right_only = 0`. `OUTER JOIN` thêm K03 chỉ có ở danh mục, nên tổng **5 dòng**: `both = 2`, `left_only = 2`, `right_only = 1`.
3. Doanh thu completed nguồn là `50.000 + 70.000 + 30.000 = 150.000 VND`. Hai giao dịch completed **chưa khớp chiến dịch** U02 và U04 đóng góp `70.000 + 30.000 = 100.000 VND`; tiền matched completed chỉ **50.000 VND**.
4. U01 và U03 cùng dùng K01 nên mỗi dòng ghép thành hai dòng. `LEFT JOIN` tăng từ **4 lên 6 dòng**. Trong completed, U01 (50.000 VND) được cộng thêm một lần, khiến tổng cộng sai thành **200.000 VND**, tăng **50.000 VND** so với 150.000 VND thật. `validate="many_to_one"` sẽ **báo lỗi** vì khóa phía phải không duy nhất.

## 11. Ghi nhớ

**`validate` trả lời “quan hệ khóa có đúng kỳ vọng không?”; `indicator` trả lời “bản ghi có khớp sang phía kia không?”**. Chúng bổ sung cho nhau nhưng không thay thế kiểm tra `NULL`, grain, số dòng, độ phủ và KPI trước/sau nối. Trong DATA_ANALYTICS, một phép merge đáng tin phải giữ được đối tượng cần phân tích, không âm thầm loại các giao dịch chưa khớp và không nhân bản doanh thu do khóa danh mục trùng. Khi những điều kiện đó được kiểm chứng, dữ liệu mới đủ vững để tiếp tục khám phá, phân khúc, kiểm định hoặc dự báo bằng Python/R.
