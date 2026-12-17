# Nối bảng giao dịch nhiều tháng bằng concat và kiểm tra số dòng

> **Chương:** Python cho phân tích cơ bản  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu học tập:** dùng `pandas.concat` để ghép các bảng giao dịch theo hàng, kiểm tra tính nhất quán của cấu trúc, đối chiếu số dòng trước/sau khi ghép, phát hiện giao dịch lặp hoặc sai tháng và tính KPI trên tập dữ liệu hợp nhất.

## 1. Bài toán: gom giao dịch nhiều tháng để phân tích

Một chuỗi cửa hàng lưu giao dịch vào các bảng hoặc tệp riêng theo tháng. Nhóm kinh doanh muốn xem **số giao dịch hoàn tất và doanh thu từ tháng 07 đến hết tháng 09/2026**. Trước khi phân tích, cần tạo một bảng chung mà mỗi dòng vẫn biểu diễn **một giao dịch**, không làm mất dòng hoặc tính trùng.

Đây là tình huống dùng **`pandas.concat` theo chiều dọc** (*row-wise concatenation*): các bảng có **cùng loại cột** được xếp **nối tiếp theo hàng**.

```text
Giao dịch tháng 07 (3 dòng) ──┐
Giao dịch tháng 08 (4 dòng) ──┼── concat(axis=0) ──> Bảng chung (10 dòng)
Giao dịch tháng 09 (3 dòng) ──┘
```

**Đừng nhầm `concat` với `merge`:**

| Công cụ | Cách kết hợp | Câu hỏi phù hợp |
|:--|:--|:--|
| `pd.concat([df1, df2], axis=0)` | Xếp **các dòng** của bảng này bên dưới bảng kia. | Có các bảng giao dịch từng tháng cùng cấu trúc, muốn gom thành một bảng. |
| `pd.concat([df1, df2], axis=1)` | Ghép **các cột** dựa vào chỉ mục; có thể ghép sai nếu index không thể hiện cùng đối tượng. | Có những cột khác nhau đã được căn chỉnh đúng theo cùng index. |
| `pd.merge(left, right, on=...)` | Nối bản ghi theo **khóa** liên kết giữa hai bảng. | Bổ sung tên cửa hàng từ bảng danh mục, hoặc nối đơn với khách hàng. |

`concat` **không** tự nhận biết giao dịch trùng, không kiểm tra khóa nghiệp vụ và không tự sửa sự khác nhau giữa các tháng. Vì vậy việc kiểm tra sau ghép là phần không thể thiếu của bước chuẩn bị dữ liệu.

## 2. Bộ dữ liệu minh họa và quy ước

Mọi dữ liệu bên dưới đều **giả định để thực hành**, không phải giao dịch thật. Giả sử mỗi dòng của một bảng tháng là một **giao dịch bán hàng**; `transaction_id` duy nhất trên **toàn hệ thống qua mọi tháng**. Mỗi giao dịch có một ngày kinh doanh `transaction_date`, một cửa hàng, một trạng thái và một giá trị tiền tính bằng đồng Việt Nam.

| Tháng nguồn | transaction_id | transaction_date | store_id | status | amount_vnd |
|:--|:--|:--|:--|:--|--:|
| 2026-07 | T001 | 2026-07-03 | A | completed | 120.000 |
| 2026-07 | T002 | 2026-07-17 | B | completed | 200.000 |
| 2026-07 | T003 | 2026-07-30 | A | refunded | 150.000 |
| 2026-08 | T004 | 2026-08-01 | A | completed | 90.000 |
| 2026-08 | T005 | 2026-08-12 | B | completed | 130.000 |
| 2026-08 | T006 | 2026-08-21 | B | cancelled | 80.000 |
| 2026-08 | T007 | 2026-08-28 | A | completed | 160.000 |
| 2026-09 | T008 | 2026-09-05 | B | completed | 140.000 |
| 2026-09 | T009 | 2026-09-14 | A | completed | 110.000 |
| 2026-09 | T010 | 2026-09-30 | B | completed | 170.000 |

**Định nghĩa và giả định:**

- **Grain (cấp độ bản ghi):** một dòng = một giao dịch có mã `transaction_id`, không phải một mặt hàng hay một lần cập nhật trạng thái.
- **Tháng nguồn:** `source_month` ở đây chính là tháng của `transaction_date` theo lịch kinh doanh Việt Nam. Không trộn tháng phát sinh với tháng **nạp dữ liệu**.
- **Giao dịch hoàn tất:** chỉ `status = "completed"` đóng góp vào doanh thu của ví dụ. `refunded` và `cancelled` vẫn được **giữ trong bảng hợp nhất** để đối soát số dòng, nhưng không được tính vào KPI doanh thu hoàn tất.
- **`amount_vnd`:** giá trị VND nguyên không âm đã xác định tại cấp giao dịch. Để giữ bài tập đơn giản, không tính doanh thu thuần có hoàn tiền từng phần, thuế hoặc phí khác.
- **Cửa sổ phân tích:** tháng 07, 08 và 09/2026; không có bản ghi thiếu hay cập nhật ngược kỳ trong **bộ mẫu**.

Các điều kiện trên là **giả định kiểm tra được**, không phải điều đúng sẵn với mọi bảng giao dịch thực tế.

## 3. Phép tính đối chiếu trước khi dùng Python

Số dòng sau khi nối phải đúng bằng tổng số dòng của các bảng đầu vào **trước khi lọc giao dịch**:

```text
Số dòng nguồn    = 3 + 4 + 3 = 10
Số dòng sau concat (kỳ vọng) = 10
```

Tách **đếm mọi giao dịch** khỏi **đếm giao dịch hoàn tất**:

| Tháng | Tổng dòng giao dịch | Giao dịch `completed` | Doanh thu `completed` (VND) |
|:--|--:|--:|--:|
| 07/2026 | 3 | 2 | 120.000 + 200.000 = **320.000** |
| 08/2026 | 4 | 3 | 90.000 + 130.000 + 160.000 = **380.000** |
| 09/2026 | 3 | 3 | 140.000 + 110.000 + 170.000 = **420.000** |
| **Tổng** | **10** | **8** | **1.120.000** |

Nếu ai đó lọc `completed` **trước khi đối chiếu số dòng**, họ sẽ thấy 8 dòng thay vì 10 và có thể hiểu nhầm rằng `concat` làm mất 2 giao dịch. Trình tự đúng là **ghép và kiểm tra đầy đủ mọi bản ghi**, sau đó mới tính KPI theo quy tắc trạng thái.

## 4. Viết chương trình pandas hoàn chỉnh

Đoạn mã sau tạo ba bảng tháng **ngay trong bộ nhớ**, nên không cần dữ liệu ngoài bài học. Cần có thư viện `pandas` trong môi trường Python; đây là **mã minh họa để người học chạy**, không phải kết quả thử nghiệm đã được thực thi trong tài liệu.

```python
import pandas as pd

columns = [
    "transaction_id", "transaction_date",
    "store_id", "status", "amount_vnd"
]

# Dữ liệu giả định theo tháng: mỗi tuple tương ứng một giao dịch.
monthly_rows = {
    "2026-07": [
        ("T001", "2026-07-03", "A", "completed", 120000),
        ("T002", "2026-07-17", "B", "completed", 200000),
        ("T003", "2026-07-30", "A", "refunded", 150000),
    ],
    "2026-08": [
        ("T004", "2026-08-01", "A", "completed", 90000),
        ("T005", "2026-08-12", "B", "completed", 130000),
        ("T006", "2026-08-21", "B", "cancelled", 80000),
        ("T007", "2026-08-28", "A", "completed", 160000),
    ],
    "2026-09": [
        ("T008", "2026-09-05", "B", "completed", 140000),
        ("T009", "2026-09-14", "A", "completed", 110000),
        ("T010", "2026-09-30", "B", "completed", 170000),
    ],
}

expected_months = ["2026-07", "2026-08", "2026-09"]
assert set(monthly_rows) == set(expected_months), "Thiếu/thừa tháng nguồn"

frames = []
rows_before = {}
for month in expected_months:
    df = pd.DataFrame(monthly_rows[month], columns=columns)
    assert list(df.columns) == columns, f"Sai cấu trúc: {month}"

    # Chuyển kiểu rõ ràng, tránh chuỗi tiền/ngày lẫn lộn.
    df["transaction_date"] = pd.to_datetime(
        df["transaction_date"], format="%Y-%m-%d", errors="raise"
    )
    df["amount_vnd"] = pd.to_numeric(
        df["amount_vnd"], errors="raise"
    ).astype("int64")
    assert df["transaction_id"].notna().all()
    assert df["store_id"].notna().all()
    assert df["status"].notna().all()
    assert df["amount_vnd"].ge(0).all()

    rows_before[month] = len(df)
    df["source_month"] = month  # Ghi vết nguồn sau khi chuẩn hóa.
    frames.append(df)

# axis=0: nối theo hàng; ignore_index: tạo index 0..N-1.
combined = pd.concat(
    frames, axis=0, ignore_index=True, sort=False
)

# Kiểm tra 1: tổng số dòng không biến mất/tăng thêm khi concat.
assert len(combined) == sum(rows_before.values()) == 10

# Kiểm tra 2: số dòng từng tháng cũng phải khớp.
rows_after = combined.groupby("source_month", dropna=False).size().to_dict()
assert rows_after == rows_before, (rows_before, rows_after)

# Kiểm tra 3: không có giao dịch cùng ID được nạp vào nhiều tháng.
duplicated = combined.loc[
    combined.duplicated(subset=["transaction_id"], keep=False)
]
assert duplicated.empty, "Có transaction_id trùng giữa các bảng tháng"

# Kiểm tra 4: tháng nguồn = tháng phát sinh, theo hợp đồng của ví dụ.
business_month = combined["transaction_date"].dt.strftime("%Y-%m")
assert business_month.eq(combined["source_month"]).all()

# Đối soát KPI: giữ tất cả giao dịch, chỉ tính tiền của completed.
kpi_input = combined.assign(
    is_completed=combined["status"].eq("completed").astype("int64"),
    completed_amount_vnd=combined["amount_vnd"].where(
        combined["status"].eq("completed"), 0
    ),
)

monthly_kpi = (
    kpi_input
    .groupby("source_month", as_index=False)
    .agg(
        transaction_rows=("transaction_id", "size"),
        completed_transactions=("is_completed", "sum"),
        completed_revenue_vnd=("completed_amount_vnd", "sum"),
    )
    .sort_values("source_month")
)
print("Số dòng trước:", rows_before)
print("Số dòng sau:", rows_after)
print(monthly_kpi.to_string(index=False))

# Đáp số cần đạt:
assert monthly_kpi["transaction_rows"].tolist() == [3, 4, 3]
assert monthly_kpi["completed_transactions"].tolist() == [2, 3, 3]
assert monthly_kpi["completed_revenue_vnd"].tolist() == [
    320000, 380000, 420000
]
assert int(monthly_kpi["completed_revenue_vnd"].sum()) == 1120000
```

### Vì sao dùng `ignore_index=True`?

Giả sử mỗi bảng tháng được tạo với index riêng từ 0. Khi nối ba bảng, chỉ mục gốc có thể lặp `0, 1, 2`. `ignore_index=True` tạo một `RangeIndex` mới từ **0 đến 9**, tiện tra cứu và tránh dùng nhầm chỉ mục cũ trong các bước sau.

Nhưng **index không phải khóa giao dịch**. Đổi index **không xóa** hai dòng có cùng `transaction_id`. Vì vậy phải kiểm tra `duplicated(subset=["transaction_id"])` riêng, như ví dụ.

### Vì sao giữ thêm cột `source_month`?

Cột này ghi lại **nguồn tháng nào đã đóng góp một dòng**. Nhờ đó có thể:

- so số dòng trước/sau **theo từng bảng nguồn**, không chỉ so một tổng chung;
- tìm đúng tháng khi có lỗi schema hoặc giao dịch trùng;
- phân biệt tháng phát sinh với tháng nạp nếu thiết kế pipeline tương lai cần cả hai.

Đặt tên `source_month` mô tả **phân vùng nguồn**, không mặc nhiên là ngày giao dịch. Nếu tệp được chia theo **tháng nhận dữ liệu** thay vì tháng phát sinh, phép kiểm tra `business_month == source_month` ở ví dụ **không còn hợp lệ**; lúc đó nên có cả `ingestion_month` và `business_month`, rồi đối soát theo quy tắc nghiệp vụ mới.

## 5. Đọc nhiều tệp CSV: kiểm tra cấu trúc trước khi ghép

Trong công việc thực, mỗi DataFrame thường đến từ một bảng SQL hoặc một tệp CSV. Trước khi `concat`, cần lập **hợp đồng schema**: tên cột, ý nghĩa cột, kiểu dữ liệu, đơn vị tiền, khóa và múi giờ.

Ví dụ, tháng 07 có các cột:

```text
transaction_id | transaction_date | store_id | status | amount_vnd
```

Nhưng tháng 08 lại dùng `amount` thay cho `amount_vnd`. Nếu nối mà không kiểm tra, pandas mặc định ghép theo **tên cột**, tạo **hai cột tiền khác nhau** và điền `NaN` ở các dòng không có cột tương ứng. **Số dòng vẫn có thể đúng 10** trong khi tổng tiền bị sai. Tương tự, một bảng tiền ở đơn vị **nghìn đồng** và bảng khác ở **VND** có thể trùng tên cột nhưng ý nghĩa không giống nhau.

Mẫu kiểm tra trước khi nối tệp thật (đường dẫn chỉ là minh họa, **không có tệp nào được tạo bởi bài này**):

```python
import pandas as pd

required_columns = [
    "transaction_id", "transaction_date",
    "store_id", "status", "amount_vnd"
]

def load_month(path, month):
    # Đọc chuỗi cho các ID để giữ số 0 ở đầu nếu có.
    df = pd.read_csv(
        path,
        dtype={
            "transaction_id": "string",
            "store_id": "string",
            "status": "string",
        },
    )
    assert set(df.columns) == set(required_columns), (
        f"Schema khác hợp đồng ở {path}: {list(df.columns)}"
    )
    df = df.loc[:, required_columns].copy()
    df["transaction_date"] = pd.to_datetime(
        df["transaction_date"], format="%Y-%m-%d", errors="raise"
    )
    df["amount_vnd"] = pd.to_numeric(
        df["amount_vnd"], errors="raise"
    )
    assert df["amount_vnd"].notna().all(), "Thiếu giá trị tiền"
    df["source_month"] = month
    return df

# Chỉ ví dụ cách gọi khi đã có các tệp hợp lệ và được cấp quyền:
# july = load_month("data/transactions_2026_07.csv", "2026-07")
# august = load_month("data/transactions_2026_08.csv", "2026-08")
# combined = pd.concat([july, august], ignore_index=True, sort=False)
```

Trong dự án thật, tiếp tục xác thực **kiểu số nguyên, số tiền hợp lệ, danh sách trạng thái, khóa không trống, vùng giờ và số bản ghi kỳ vọng**. Đừng dùng `fillna(0)` đại trà để “sửa” dữ liệu chưa rõ ý nghĩa.

## 6. Tại sao kiểm tra tổng số dòng vẫn chưa đủ?

So `len(combined) == sum(len(df))` xác nhận rằng thao tác `concat` giữ đúng số dòng được cung cấp. Nó **không chứng minh nguồn đã đủ**, không chứng minh giao dịch là duy nhất và không bảo đảm dữ liệu đúng tháng.

| Rủi ro | Điều có thể xảy ra | Phép kiểm tra |
|:--|:--|:--|
| **Thiếu cả tháng** | Không có bảng tháng 08 nên 07 + 09 vẫn ghép đúng số dòng của hai bảng đã đọc. | So danh sách tháng nguồn thực tế với **lịch/tháng được mong đợi**. |
| **Dòng trùng xuyên tháng** | Giao dịch T007 xuất hiện cả bảng 08 và bảng 09 do tái xuất dữ liệu. `concat` vẫn cộng đủ số dòng nguồn. | `duplicated(["transaction_id"])` và đối soát ID với nguồn gốc. |
| **Sai schema** | Một tháng dùng `amount`, tháng khác dùng `amount_vnd`; `concat` tạo `NaN`. | So danh sách/kiểu cột **trước khi concat**; kiểm tra null và tổng sau khi ghép. |
| **Lệch đơn vị** | Tiền một bảng lưu nghìn đồng, bảng khác lưu VND. | Xác nhận hợp đồng đơn vị, kiểm tra dải giá trị bất thường và đối soát tổng nguồn. |
| **Sai tháng sự kiện** | Một giao dịch phát sinh tháng 08 nằm trong phân vùng nạp tháng 09. | Phân biệt `business_month` với `ingestion_month` theo thiết kế; không tự loại sự kiện muộn. |
| **Nhiều bản cập nhật cùng ID** | Một giao dịch có hai dòng phiên bản trạng thái. | Xác định grain là giao dịch cuối cùng hay sự kiện trạng thái; áp quy tắc chọn phiên bản **trước khi** tính KPI. |
| **Lọc quá sớm** | Bỏ `cancelled`/`refunded` trước đối soát khiến số dòng không khớp kỳ vọng. | Tách kiểm tra dữ liệu thô khỏi bộ lọc KPI. |
| **Trùng chỉ mục DataFrame** | Các tháng đều có index 0, 1, 2. | Dùng `ignore_index=True` nếu cần; vẫn kiểm tra khóa giao dịch riêng. |

### Giao dịch trùng không phải lúc nào cũng là “dòng rác”

Nếu dữ liệu nguồn là **bảng trạng thái giao dịch theo sự kiện**, một `transaction_id` có thể hợp lệ ở nhiều dòng (ví dụ `created` → `paid` → `refunded`). Khi đó **grain khác**: một dòng là **một sự kiện**, nên không được xóa tất cả bản sao cùng `transaction_id`.

Để báo cáo theo **một dòng/giao dịch**, hãy chọn trạng thái hợp lệ tại mốc báo cáo bằng `updated_at`, `event_id` và quy tắc nghiệp vụ đã xác nhận; phải xử lý bản ghi đến muộn hoặc sửa ngược lịch sử. Với dữ liệu minh họa ở phần 2, đề bài **đã xác nhận** mỗi `transaction_id` chỉ có một bản ghi, nên xuất hiện trùng ID là lỗi cần điều tra.

**Không tự gọi `drop_duplicates()` rồi coi là hoàn tất:** điều đó có thể che mất nguyên nhân nhân đôi, loại sự kiện hợp lệ hoặc giữ nhầm phiên bản cũ.

## 7. Quy trình đối soát đầu vào và đầu ra có thể tái chạy

Để tạo bộ dữ liệu nhiều tháng đáng tin cậy, nên quản lý các bước:

1. **Chốt KPI và grain:** một giao dịch hay một sự kiện cập nhật? Trạng thái nào được cộng doanh thu? Theo ngày phát sinh hay ngày nạp?
2. **Lập manifest tháng nguồn:** tên nguồn, tháng kỳ vọng, thời điểm chốt, số dòng nguồn, tổng tiền nguồn hoặc checksum nếu có, phiên bản batch.
3. **Kiểm tra từng bảng:** schema, kiểu và đơn vị, khóa null/trùng **trong tháng**, giá trị ngày, lượng bản ghi và tình trạng dữ liệu đến muộn.
4. **Gắn nguồn rồi concat theo hàng:** `axis=0` và `ignore_index=True`; tránh biến đổi làm thay đổi grain ngoài kế hoạch.
5. **Đối soát ngay sau concat:** tổng số dòng trước/sau, số dòng mỗi nguồn tháng, số ID duy nhất, ID trùng xuyên tháng, tháng phát sinh đúng phạm vi.
6. **Tính KPI sau kiểm tra:** chỉ lúc này áp `status == "completed"`, tính số giao dịch và tổng tiền, đối chiếu các tháng rồi toàn kỳ.
7. **Lưu dấu vết:** mã, phiên bản nguồn, tham số kỳ báo cáo, kết quả PASS/FAIL và ngoại lệ cần xử lý. Nếu nạp bù làm thay đổi một tháng cũ, báo cáo cần được tính lại có phiên bản.

**Các điều kiện kiểm tra tối thiểu** có thể đặt thành bảng:

| Kiểm tra | Kỳ vọng của bộ mẫu | Tình huống không đạt |
|:--|:--|:--|
| Các tháng cần có | `2026-07`, `2026-08`, `2026-09` | Dừng báo cáo kỳ trước khi xác minh thiếu bảng. |
| Số dòng trước/sau | `3 + 4 + 3 = 10` | Kiểm tra có bước lọc, rơi hoặc nhân dòng ngoài ý muốn. |
| Số dòng theo tháng sau ghép | 3, 4, 3 | Tìm tháng bị nhầm gắn nguồn hoặc đọc thiếu tệp. |
| Số `transaction_id` duy nhất | 10 | Xác định trùng hợp lệ theo grain hay lỗi xuất dữ liệu. |
| Tháng sự kiện và tháng nguồn | Trùng trong bài tập | Xác minh phân vùng theo sự kiện hay theo thời điểm nạp. |
| Giao dịch `completed` | 2, 3, 3 | Đối chiếu điều kiện trạng thái và phiên bản giao dịch. |
| Doanh thu `completed` | 320.000; 380.000; 420.000 VND | Đối chiếu đơn vị tiền, chuyển kiểu và lỗi làm tròn. |

Nếu nguồn thực tế có **zero giao dịch hợp lệ trong một tháng**, tổng bằng 0 có thể là đúng; nhưng **không có tệp/bảng của tháng** chưa đủ để khẳng định “tháng đó bằng 0”. Cần chứng cứ về lịch xuất dữ liệu và trạng thái nạp.

## 8. Bài tập thực hành

**Tình huống độc lập** với bảng tháng 07–09: một cửa hàng có hai bảng giao dịch như sau. Tiền là VND nguyên; một dòng là một giao dịch duy nhất trên cả hai tháng. `amount_vnd` là giá trị giao dịch, nhưng chỉ `completed` được tính vào doanh thu.

**Tháng 04/2026**

| transaction_id | transaction_date | status | amount_vnd |
|:--|:--|:--|--:|
| X01 | 2026-04-03 | completed | 50.000 |
| X02 | 2026-04-19 | cancelled | 20.000 |

**Tháng 05/2026**

| transaction_id | transaction_date | status | amount_vnd |
|:--|:--|:--|--:|
| X03 | 2026-05-01 | completed | 70.000 |
| X04 | 2026-05-11 | completed | 90.000 |
| X05 | 2026-05-27 | refunded | 25.000 |

Hãy trả lời:

1. Nếu dùng `pd.concat([apr, may], ignore_index=True)`, số dòng sau ghép là bao nhiêu? Viết một biểu thức `assert` để kiểm tra.
2. Có bao nhiêu giao dịch hoàn tất và tổng doanh thu hoàn tất của cả kỳ? Đưa ra kết quả theo tháng.
3. Nếu `X04` vô tình xuất hiện thêm trong bảng tháng 04, **chỉ kiểm tra tổng số dòng trước/sau** có phát hiện dữ liệu trùng không? Cần thêm phép kiểm tra nào?
4. Nếu tháng 05 có cột `amount` thay vì `amount_vnd`, điều gì có thể xảy ra khi `concat` mà không chuẩn hóa cấu trúc?

### Đáp án tự đối chiếu

1. Sau concat có `2 + 3 = 5` dòng. Có thể dùng `assert len(combined) == len(apr) + len(may) == 5`.
2. Tháng 04 có **1 giao dịch completed, 50.000 VND**; tháng 05 có **2 giao dịch completed, 160.000 VND**. Cả kỳ: **3 giao dịch hoàn tất, 210.000 VND**. Tổng dòng thô vẫn là 5.
3. **Không.** Nếu đầu vào đã có thêm X04 thì `concat` vẫn giữ chính xác tổng dòng đầu vào, tức `3 + 3 = 6`. Phải kiểm tra khóa bằng `combined.duplicated(subset=["transaction_id"], keep=False)` và đối soát nguồn; không tự xóa trùng khi chưa biết nguyên nhân.
4. Pandas có thể tạo đồng thời hai cột `amount` và `amount_vnd`, điền giá trị thiếu cho những dòng không có cột tương ứng. **Số dòng vẫn đúng** nhưng phép tính tiền có nguy cơ sai. Cần kiểm tra schema, đổi tên cột theo hợp đồng **trước khi** concat và xác minh đơn vị tiền.

## 9. Ghi nhớ

**`pd.concat(..., axis=0)` nối các bảng tháng theo hàng; `ignore_index=True` chỉ tạo lại index, không khử trùng giao dịch.** Kiểm tra quan trọng nhất sau khi ghép là **số dòng toàn kỳ, số dòng theo từng tháng, tính duy nhất của khóa và sự nhất quán của schema/tháng dữ liệu**. Chỉ sau đó mới lọc trạng thái và tính chỉ số. Thói quen này giúp các phân tích DATA_ANALYTICS bằng Python đáng tin cậy hơn khi chuyển từ dữ liệu một tháng sang nhiều tháng, trước các bước khám phá, kiểm định giả thuyết, phân khúc, phân tích thử nghiệm và dự báo.
