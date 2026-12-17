# Kiểm tra kiểu dữ liệu, số lượng bản ghi và thống kê mô tả

Trước khi chọn mô hình học máy, hãy hình dung bạn nhận một bảng giao dịch với hàng nghìn dòng. Cột mã khách hàng được lưu như số, một cột tuổi có giá trị `?`, một số đơn hàng xuất hiện hai lần, và cột ngày chứa chuỗi không hợp lệ. Nếu đưa bảng này thẳng vào quy trình huấn luyện, thống kê có thể sai lệch và mô hình có thể học những tín hiệu không phản ánh thực tế.

**Phân tích khám phá dữ liệu (Exploratory Data Analysis — EDA)** là quá trình đặt câu hỏi về cấu trúc, nội dung, chất lượng và sự phân bố dữ liệu **trước khi kết luận hoặc mô hình hóa**. Ba thao tác nền tảng của bài học này là:

1. **Kiểm tra kiểu dữ liệu:** cột được lưu với kiểu gì, và ý nghĩa nghiệp vụ có đúng với kiểu đó không?
2. **Kiểm tra số lượng bản ghi:** bảng có bao nhiêu hàng, bao nhiêu thực thể, bao nhiêu giá trị thiếu hay trùng và đơn vị quan sát là gì?
3. **Thống kê mô tả:** dữ liệu phân bố ra sao theo từng cột và từng nhóm; trung tâm, độ phân tán, tần suất và điểm bất thường gợi ý điều gì?

Bài học nằm trong chương **Khám phá dữ liệu** của module **AI_MACHINE_LEARNING**. Phạm vi module gồm chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, rồi phân tích sai số và khả năng khái quát hóa. EDA là nền tảng để xác định tập dữ liệu có thực sự mô tả đúng bài toán cần giải hay không; nó **không thay thế** việc đánh giá mô hình trên dữ liệu chưa thấy.

Sau bài học, bạn có thể:

- Phân biệt **kiểu lưu trữ** và **kiểu dữ liệu theo ý nghĩa phân tích**.
- Xác định số hàng, số cột, khóa định danh, số thực thể duy nhất và bản ghi trùng.
- Kiểm tra giá trị thiếu, lỗi ép kiểu và miền giá trị hợp lệ.
- Tính và diễn giải trung bình, trung vị, phân vị, độ lệch chuẩn, IQR và tần suất.
- Viết mã `pandas` để kiểm tra một bảng dữ liệu và tránh những kết luận sai do `NaN`, số 0, bản sao hoặc đơn vị đo.
- Ghi lại các phát hiện EDA ảnh hưởng đến cách chia dữ liệu, tạo đặc trưng và đánh giá mô hình.

## 1. Câu hỏi đầu tiên: mỗi hàng đại diện cho điều gì?

Một bảng thường có **hàng = bản ghi**, **cột = thuộc tính**, nhưng không thể mặc định mỗi hàng luôn là một khách hàng hoặc một sự kiện độc lập.

| Bảng | Mỗi hàng có thể là | Khóa nhận diện hợp lý |
| --- | --- | --- |
| Khách hàng | Một khách hàng ở một thời điểm chốt dữ liệu | `customer_id`, thêm phiên bản/thời gian nếu cần |
| Đơn hàng | Một đơn hàng | `order_id` |
| Chi tiết đơn | Một sản phẩm trên một đơn | `order_id` + `line_number` |
| Nhật ký đăng nhập | Một sự kiện đăng nhập | `event_id` |
| Cảm biến | Một lần đo | `sensor_id` + `timestamp`, nếu mỗi cặp là duy nhất |
| Lịch sử trạng thái | Một trạng thái của đối tượng tại thời điểm hiệu lực | `entity_id` + `effective_time` hoặc ID sự kiện |

Đây là **đơn vị quan sát (grain)**. Nếu dữ liệu có 100 dòng giao dịch của 20 khách hàng, số hàng bằng 100 nhưng số khách hàng duy nhất chỉ bằng 20. Nếu muốn dự đoán rời bỏ dịch vụ theo khách hàng, coi cả 100 giao dịch như 100 khách hàng độc lập là một sai sót nghiêm trọng.

Trước khi viết `df.shape`, hãy xác định:

- **Một bản ghi có ý nghĩa gì?** Đơn hàng, dòng hàng, người dùng, sự kiện hay lần đo?
- **Khóa nào phải duy nhất?** Một cột hay tổ hợp nhiều cột?
- **Dữ liệu bao phủ thời gian nào?** Có bản cập nhật muộn, lịch sử trạng thái hoặc phiên bản không?
- **Mẫu đại diện cho tổng thể nào?** Chứa tất cả giao dịch hay chỉ giao dịch thành công?
- **Biến mục tiêu được biết khi nào?** Đặc trưng dùng để dự đoán không được chứa thông tin chỉ xuất hiện sau thời điểm dự đoán.

**Đếm đúng số hàng chưa chắc đếm đúng số đối tượng.** Muốn diễn giải thống kê, phải làm rõ grain và cách lấy mẫu.

## 2. Kiểm tra kiểu dữ liệu: máy lưu gì và ta muốn hiểu gì?

### 2.1. Kiểu lưu trữ thường gặp

Trong `pandas`, mỗi cột có một `dtype`. Bảng sau nêu những kiểu điển hình:

| Kiểu lưu trữ | Ví dụ | Điểm cần kiểm tra |
| --- | --- | --- |
| `int64`, `Int64` | Số lượng sản phẩm | Có số âm, không nguyên, thiếu? `Int64` là kiểu số nguyên nullable |
| `float64` | Giá trị tiền, độ dài, nhiệt độ | Có đúng đơn vị, sai số làm tròn hoặc vô hạn? |
| `object`, `string` | Mã, nhãn, số/ ngày lưu thành chữ | Có khoảng trắng, ký tự lạ hoặc lỗi ép kiểu? |
| `bool`, `boolean` | Có hoàn tiền không | Có trạng thái chưa biết cần nullable boolean không? |
| `category` | Trạng thái đơn, vùng địa lý | Danh mục ổn định? Có thứ tự hay không? |
| `datetime64[...]` | Ngày tạo đơn | Có timezone, giá trị không hợp lệ, khác định dạng? |
| `timedelta64[...]` | Thời lượng | Đã thống nhất đơn vị và cách tính chưa? |

**Dtype không quyết định ngữ nghĩa.** Mã khách hàng `"0007"` và mã bưu chính `"00123"` là **định danh/danh mục**, không phải đại lượng số. Nếu đổi sang số nguyên, ta làm mất các số 0 đầu và có thể phá vỡ khóa đối chiếu.

### 2.2. Kiểu dữ liệu theo vai trò phân tích

| Vai trò | Ví dụ | Thống kê nên ưu tiên |
| --- | --- | --- |
| **Định danh** (*identifier*) | `order_id`, `customer_id` | Số giá trị duy nhất, thiếu, trùng, định dạng |
| **Định tính không thứ tự** (*nominal*) | Quốc gia, phương thức thanh toán | Tần suất, tỷ lệ, mode |
| **Định tính có thứ tự** (*ordinal*) | Thấp / vừa / cao | Tần suất từng mức, thứ tự phân loại |
| **Định lượng rời rạc** | Số sản phẩm | Count, trung bình, phân vị, min/max |
| **Định lượng liên tục** | Nhiệt độ, thời gian, số tiền | Trung bình, trung vị, std, phân vị |
| **Ngày giờ** | `created_at` | Phạm vi ngày, tần suất theo khoảng thời gian |
| **Văn bản tự do** | Nội dung phản hồi | Độ dài, tỉ lệ trống, ngôn ngữ |

Biến **nhị phân 0/1** có thể lưu dưới dạng số, và trung bình có thể là **tỷ lệ 1** nếu mã hóa đúng và biết rõ cách xử lý giá trị thiếu. Ngược lại, biến `region_code` có giá trị 1, 2, 3 vẫn có thể là **phân loại**, không có ý nghĩa lấy trung bình 2,1.

### 2.3. Những lỗi nhập thường gặp

- Trộn số và chuỗi trong một cột: `"35"`, `"41"`, `"?"`.
- Dấu phân cách phụ thuộc vùng: `"1,250"` có thể là 1.250 hoặc 1,25 theo quy ước.
- Ngày `"03/04/2025"` mơ hồ giữa tháng/ngày; cần hợp đồng định dạng.
- Giá trị thiếu biểu diễn bằng `"NULL"`, `"N/A"`, `"-"`, chuỗi rỗng hoặc chỉ có khoảng trắng.
- Boolean xuất hiện dưới dạng `True`, `"Yes"`, `1`, `"true"` nhưng chưa thống nhất quy tắc.
- Dữ liệu tiền có nhiều loại tiền tệ hoặc đơn vị nghìn/triệu không được ghi nhãn.

Khi ép kiểu bằng `pd.to_numeric(..., errors="coerce")` hoặc `pd.to_datetime(..., errors="coerce")`, những giá trị không parse được có thể thành `NaN`/`NaT`. **Hãy đếm và lưu dấu các dòng chuyển đổi thất bại**; không được coi việc phát sinh thiếu là dữ liệu đã được sửa.

## 3. Số hàng, số cột, khóa duy nhất và bản ghi trùng

### 3.1. Những phép đếm cần phân biệt

Với một DataFrame `df`:

```python
df.shape[0]                           # Số hàng
df.shape[1]                           # Số cột
len(df)                               # Số hàng
df["order_id"].nunique()              # Số ID duy nhất, bỏ qua NA
df["order_id"].nunique(dropna=False)  # Kể NA là một nhóm
df.duplicated().sum()                 # Số bản sao trùng mọi trường
df["order_id"].duplicated().sum()     # Số lần ID lặp sau lần đầu
```

Cần phân biệt **số dòng thô**, **số dòng sau lọc**, **số ID khác nhau**, **số dòng trùng toàn bộ**, **số khóa trùng** và **số giá trị hợp lệ ở từng cột**.

Hai hàng có cùng `order_id` nhưng khác `status` có thể là **hai sự kiện cập nhật trạng thái hợp lệ**, không phải lỗi. Không được tự chạy `drop_duplicates(subset=["order_id"])` trước khi làm rõ liệu hệ thống lưu bản ghi theo đơn hàng hay theo lịch sử thay đổi.

### 3.2. Bảng kiểm tra khóa

| Câu hỏi | Cách kiểm tra | Rủi ro |
| --- | --- | --- |
| Khóa có thiếu? | `df["order_id"].isna().sum()` | Không thể đối chiếu nguồn hoặc join |
| Khóa có duy nhất? | `df["order_id"].duplicated().sum()` | Dễ nhân dòng trong phép nối |
| Hàng có trùng toàn bộ? | `df.duplicated().sum()` | Số tổng và tần suất bị tính lặp |
| Tổ hợp khóa có duy nhất? | `df.duplicated(["customer_id", "date"]).sum()` | Sai grain |
| Có khoảng trắng trong ID? | Kiểm tra trên bản sao đã `str.strip()` | `"C01"` khác `" C01 "` |
| Có cập nhật hợp lệ? | Xem thời điểm/phiên bản | Xóa nhầm lịch sử |

### 3.3. Rủi ro số dòng tăng khi nối bảng

Giả sử bảng A có **2 dòng** cùng khóa `customer_id=C1`; bảng B có **3 dòng** với cùng khóa đó. Phép join trên `customer_id` có thể tạo **6 dòng** cho C1 vì mỗi dòng bên A khớp với cả 3 dòng bên B (**2 × 3**). Nếu cộng doanh số sau join mà không chỉnh grain, tổng có thể bị nhân lên.

Với `pandas.merge`, hãy cân nhắc `validate="one_to_one"`, `"one_to_many"` hoặc `"many_to_one"` theo quan hệ mong đợi, đồng thời so sánh số hàng trước/sau và dùng `indicator=True` khi cần xem khóa không khớp.

**Nhiều hàng không tự động đồng nghĩa với nhiều thông tin hữu ích.** Cần đúng đơn vị quan sát và đúng quy trình lấy mẫu.

## 4. Giá trị thiếu: không phải lúc nào cũng là số 0

Giá trị thiếu có thể lưu dưới dạng `None`, `NaN`, `pd.NA`, `NaT` hoặc chuỗi đại diện thiếu chưa chuẩn hóa. Hãy xác định quy ước trước khi thống kê.

### 4.1. Đếm số lượng và tỷ lệ thiếu

Với cột `c`, tổng số dòng `N>0`:

$$
\operatorname{missing\_count}(c)
=\sum_{i=1}^{N}\mathbf{1}[c_i\text{ thiếu}],
\qquad
\operatorname{missing\_rate}(c)
=\frac{\operatorname{missing\_count}(c)}{N}.
$$

Mã `pandas`:

```python
missing_count = df.isna().sum()
missing_percent = df.isna().mean() * 100
rows_with_any_missing = df.isna().any(axis=1).sum()
```

**Mẫu số phải được công bố.** Khi tính `df["age"].mean()`, `pandas` bỏ qua giá trị thiếu theo mặc định. Vì vậy số quan sát trong phép tính trung bình tuổi có thể nhỏ hơn số hàng toàn bảng.

### 4.2. Giá trị thiếu có thể có nhiều ý nghĩa

| Tình huống | Ví dụ | Có nên tự điền 0? |
| --- | --- | --- |
| Thiếu thông tin | Người dùng không nhập tuổi | Không; 0 là tuổi cụ thể |
| Không áp dụng | Ngày hoàn tiền của đơn chưa hoàn tiền | Không; có thể cần mã hóa “không áp dụng” |
| Chưa cập nhật | Trạng thái thanh toán đến chậm | Không; cần xem thời điểm |
| Số 0 hợp lệ | Giá trị đơn miễn phí hoặc số lần hoàn tiền bằng 0 | Giữ 0 |
| Lỗi parse | Ngày `2025-13-04` không có tháng hợp lệ | Ghi lỗi, kiểm tra nguồn |

Không nên điền thiếu bằng mean/median trước khi quyết định cách chia dữ liệu. Với học máy, các giá trị điền phải **fit trên tập train**, rồi áp dụng không thay đổi sang validation/test để tránh rò rỉ thông tin.

Các cơ chế thiếu như *MCAR*, *MAR* và *MNAR* có giả định khác nhau; chỉ nhìn phần trăm thiếu **không đủ** để xác định cơ chế nào đúng. Hãy xem thêm dữ liệu nguồn, luồng thu thập và biến liên quan.

## 5. Thống kê mô tả cho biến số

### 5.1. Trung tâm và độ phân tán

Cho các giá trị hợp lệ `x_1,\ldots,x_n` với `n>0`:

| Thống kê | Công thức hoặc định nghĩa | Ý nghĩa |
| --- | --- | --- |
| **Count** | Số giá trị hợp lệ `n` | Mẫu số dùng cho thống kê |
| **Mean** | $\bar x=\frac{1}{n}\sum_i x_i$ | Trung bình, nhạy với cực trị |
| **Median** | Giá trị ở giữa dãy đã sắp xếp | Bền hơn trước giá trị rất lớn |
| **Mode** | Giá trị xuất hiện nhiều nhất | Có thể nhiều mode |
| **Min/Max** | $\min x_i$ / $\max x_i$ | Kiểm tra miền và cực trị |
| **Range** | $\max x_i-\min x_i$ | Khoảng biến thiên |
| **Quantile** | Mốc phân vị theo quy ước tính | Vị trí trong phân phối |
| **IQR** | $Q_3-Q_1$ | Trải rộng giữa hai tứ phân vị |
| **Phương sai mẫu** | $s^2=\frac{1}{n-1}\sum_i(x_i-\bar x)^2$ khi $n>1$ | Đơn vị bình phương |
| **Độ lệch chuẩn mẫu** | $s=\sqrt{s^2}$ | Cùng đơn vị với dữ liệu |

`pandas.Series.std()` mặc định dùng `ddof=1` (mẫu số `n-1`); `std(ddof=0)` dùng mẫu số `n`. Với một quan sát, độ lệch chuẩn **mẫu** không xác định theo công thức chia `n-1`.

**Có nhiều quy ước tính Q1 và Q3.** `pandas.Series.quantile()` mặc định **nội suy tuyến tính**; nếu tài liệu khác chia dãy thành hai nửa để tìm tứ phân vị, có thể nhận kết quả khác trên mẫu nhỏ. Vì vậy, khi kiểm tra bằng tay cần nêu rõ phương pháp.

### 5.2. Trung bình và trung vị của một dãy lệch

Ví dụ giá trị đơn hàng (đơn vị: **nghìn đồng**) đã sắp xếp:

```text
0, 120, 180, 180, 250, 300, 450, 1000
```

Tổng là `2480` với `8` quan sát:

$$
\bar x=\frac{2480}{8}=310\text{ (nghìn đồng)}.
$$

Trung vị là trung bình của giá trị thứ tư và thứ năm:

$$
\operatorname{median}(x)=\frac{180+250}{2}=215.
$$

Mean **310** cao hơn median **215** vì có một đơn giá trị **1000**. Đây là tín hiệu đáng kiểm tra về phần đuôi phân phối, **không đủ để chứng minh** hình dạng phân phối tổng thể khi chỉ có 8 quan sát.

### 5.3. Phân vị và quy tắc IQR

Với quy ước nội suy tuyến tính mặc định của `pandas` cho 8 giá trị trên:

$$
Q_1=165,\qquad Q_2=215,\qquad Q_3=337{,}5,\qquad IQR=172{,}5.
$$

Quy tắc sàng lọc ngoại lệ **1,5 × IQR** tạo hai hàng rào:

$$
\begin{aligned}
\text{lower}&=Q_1-1{,}5IQR=165-258{,}75=-93{,}75,\\
\text{upper}&=Q_3+1{,}5IQR=337{,}5+258{,}75=596{,}25.
\end{aligned}
$$

Giá trị `1000` vượt hàng rào trên nên là **ứng viên ngoại lệ**. Nó **không tự động là lỗi**: một khách hàng có thể đã mua đơn lớn hợp lệ. Không xóa điểm dữ liệu chỉ vì vượt ngưỡng IQR mà không kiểm tra nghiệp vụ và ảnh hưởng đến kết quả.

### 5.4. Kiểm tra thống kê phù hợp từng loại biến số

- **Số đếm:** có âm hoặc thập phân sai ngữ nghĩa không? Tỷ lệ số 0, phần đuôi có bất thường không?
- **Giá trị tiền:** dùng đồng hay nghìn đồng? Trước/sau thuế, hoàn tiền, đơn vị tiền tệ?
- **Tỷ lệ:** khoảng hợp lệ là `[0,1]` hay `[0,100]`? Có bị trộn lẫn không?
- **Thời lượng:** có âm do sai mốc giờ hoặc do lỗi đồng hồ không?
- **Tuổi:** số 0, 150 hay 999 có ý nghĩa thật hay là sentinel thiếu?

Thống kê mô tả giúp tạo **danh sách câu hỏi kiểm tra**, chứ không phải tự chứng nhận dữ liệu đã sạch.

## 6. Thống kê mô tả cho biến phân loại

Với trạng thái như `"paid"`, `"unpaid"`, `"cancelled"`, không nên lấy mean hay std của tên nhóm. Thay vào đó xem **tần suất** và **tỷ lệ**.

Với một biến phân loại `C` trên `N` hàng, số lần gặp nhóm `k`:

$$
n_k=\sum_{i=1}^{N}\mathbf 1[C_i=k],
\qquad p_k=\frac{n_k}{N}\quad(N>0).
$$

Công thức tỷ lệ trên **toàn bộ hàng**. Nếu dùng tỷ lệ trên các hàng **không thiếu**, mẫu số phải thay thành `N_{\mathrm{nonmissing}}`; hai cách tính trả lời hai câu hỏi khác nhau.

| Thống kê | Ví dụ câu hỏi |
| --- | --- |
| Số nhóm khác nhau (*cardinality*) | Có bao nhiêu trạng thái đơn? |
| Bảng tần suất | Bao nhiêu đơn `paid`? |
| Tỷ lệ | Phần trăm đơn `cancelled`? |
| Mode | Trạng thái phổ biến nhất? |
| Nhóm hiếm | Có biến thể viết hoa, lỗi chính tả, trạng thái ngoài danh mục? |
| Bảng chéo (*crosstab*) | Tỷ lệ trạng thái khác theo vùng không? |

```python
df["order_status"].value_counts(dropna=False)
df["order_status"].value_counts(normalize=True, dropna=False)
pd.crosstab(df["region"], df["order_status"], dropna=False)
```

Nếu một cột là **biến đích phân loại**, cần kiểm tra phân bố lớp. Accuracy cao có thể gây hiểu nhầm với dữ liệu mất cân bằng lớp. Tuy nhiên, tỷ lệ lớp trong một bộ dữ liệu lấy mẫu có chủ đích **không chắc** bằng tỷ lệ ngoài thực tế.

## 7. Ngày giờ, văn bản và định danh

### 7.1. Ngày giờ

Sau khi chuyển thành datetime hợp lệ, hãy kiểm tra:

- **Ngày nhỏ nhất, lớn nhất** và phạm vi bao phủ.
- **Số sự kiện theo ngày, tuần, tháng**; các khoảng trống hay đỉnh bất thường.
- **Tỷ lệ thời điểm parse lỗi**; ví dụ `2025-13-04` có tháng không hợp lệ.
- **Múi giờ và độ chính xác**; một sự kiện gần nửa đêm có thể rơi vào ngày khác sau chuyển timezone.
- **Chênh lệch thời gian** giữa các mốc nghiệp vụ, tính bằng datetime có nghĩa chứ không phải bằng mã số ngày.

Chuỗi `2025-11-01` rõ ràng theo ISO 8601; `04/05/2025` có thể mơ hồ nếu không thống nhất quy ước tháng/ngày. Với nhiều múi giờ, phải xác định quy tắc chuyển UTC và ngày địa phương trước khi tổng hợp theo ngày.

### 7.2. Văn bản

Thống kê ban đầu cho phản hồi người dùng gồm **tỷ lệ trống**, **độ dài văn bản**, **ngôn ngữ**, **bản sao** và mẫu lỗi. Nội dung văn bản có thể chứa dữ liệu cá nhân; cần bảo vệ thông tin nhạy cảm trước khi ghi log hoặc hiển thị ví dụ.

### 7.3. Định danh

Với ID, hãy xem số giá trị duy nhất, tỷ lệ thiếu, độ dài, mẫu ký tự và tính ổn định theo thời gian. Trung bình của mã `customer_id` không có ý nghĩa nghiệp vụ dù nó lưu dạng số.

## 8. Ví dụ xuyên suốt: 9 dòng thô, 8 đơn hàng

Tất cả số liệu sau là **dữ liệu giả định phục vụ học tập**, không phải dữ liệu của một doanh nghiệp thật.

| `order_id` | `age_raw` | `amount_k_vnd` | `order_status` | `event_time_raw` |
| --- | ---: | ---: | --- | --- |
| A01 | 22 | 120 | paid | 2025-11-01 |
| A02 | 35 | 180 | paid | 2025-11-02 |
| A03 | 29 | 0 | unpaid | 2025-11-03 |
| A04 | *thiếu* | 250 | paid | 2025-11-04 |
| A05 | 41 | 300 | paid | 2025-11-05 |
| A06 | 35 | 180 | cancelled | 2025-11-06 |
| A07 | 27 | 450 | paid | 2025-11-07 |
| A08 | 44 | 1000 | paid | **2025-13-04** |
| A05 | 41 | 300 | paid | 2025-11-05 |

Giả định:

- Mỗi hàng dự kiến là **một đơn hàng**, khóa duy nhất `order_id`.
- Giá trị `amount_k_vnd` là **giá trị đơn theo nghìn đồng**, **chưa đồng nghĩa** với doanh thu được ghi nhận.
- `age_raw` là chuỗi tuổi hoặc giá trị thiếu, cần chuyển sang số.
- `event_time_raw` là chuỗi ngày; `2025-13-04` ở A08 không hợp lệ vì tháng 13.
- Dòng cuối là **bản sao trùng toàn bộ** của A05; trong bài học này ta giả định nguồn đã xác nhận đó là lỗi ghi lặp.
- Giá trị **0** của A03 là dữ liệu quan sát được, không phải ô thiếu.

### 8.1. Số lượng trước và sau xử lý bản sao

| Chỉ số | Kết quả | Giải thích |
| --- | ---: | --- |
| Hàng thô / cột thô | **9 / 5** | 9 bản ghi, 5 thuộc tính |
| Khóa `order_id` duy nhất | **8** | 8 mã đơn khác nhau |
| Bản sao trùng mọi cột | **1** | Dòng A05 thứ hai |
| Số dòng sau khi bỏ bản sao | **8** | Theo giả định mỗi đơn một dòng |
| Tuổi hợp lệ sau parse | **7/8** | A04 thiếu tuổi |
| Tỷ lệ tuổi thiếu | **1/8 = 12,5%** | Không thay bằng 0 |
| Ngày parse hợp lệ | **7/8** | A08 có ngày không hợp lệ |
| Tỷ lệ ngày không hợp lệ | **1/8 = 12,5%** | Cần kiểm tra lại nguồn |

Tổng giá trị đơn hàng trên bảng thô bằng **2780** nghìn đồng. Khi loại bản sao A05, tổng trở thành **2480** nghìn đồng, chênh đúng **300** nghìn đồng. Đây là lý do cần kiểm tra trùng **trước khi báo số tổng**, nhưng chỉ loại khi đã xác minh loại trùng đó không biểu thị giao dịch hợp lệ khác.

### 8.2. Thống kê số sau khi loại bản sao

Dãy `amount_k_vnd` đã sắp xếp là:

```text
0, 120, 180, 180, 250, 300, 450, 1000
```

| Chỉ số | Kết quả |
| --- | ---: |
| Count | 8 |
| Sum | 2480 |
| Mean | 310 |
| Median | 215 |
| Min / Max | 0 / 1000 |
| Q1 / Q3 (nội suy tuyến tính) | 165 / 337,5 |
| IQR | 172,5 |
| Ứng viên ngoại lệ theo 1,5 × IQR | 1000 |

Tuổi hợp lệ sau khi sắp xếp:

```text
22, 27, 29, 35, 35, 41, 44
```

Tổng `233` với `7` quan sát:

$$
\operatorname{mean}(\text{age})=\frac{233}{7}\approx33{,}29,
\qquad\operatorname{median}(\text{age})=35.
$$

Theo quy ước nội suy tuyến tính mặc định của `pandas`, `Q_1=28`, `Q_3=38` và `IQR=10`. Đây là mô tả 7 trường hợp **có tuổi hợp lệ**, không phải suy luận về toàn bộ khách hàng.

### 8.3. Thống kê trạng thái

| Trạng thái | Số đơn | Tỷ lệ trên 8 đơn |
| --- | ---: | ---: |
| `paid` | 6 | 75% |
| `unpaid` | 1 | 12,5% |
| `cancelled` | 1 | 12,5% |
| **Tổng** | **8** | **100%** |

Tổng giá trị của 6 đơn `paid` bằng `120+180+250+300+450+1000=2300` nghìn đồng. Tuy nhiên, đây **không tự động là doanh thu**, vì còn phụ thuộc quy tắc ghi nhận, hoàn tiền, thuế và thời điểm thanh toán.

## 9. Thực hành kiểm tra bằng pandas

Đoạn mã tạo **dữ liệu giả định ngay trong bộ nhớ**, không cần đọc CSV, cơ sở dữ liệu hay tệp khác. Có thể chạy trong môi trường Python đã cài `pandas`. Các lệnh `assert` giúp phát hiện kết quả không khớp với ví dụ.

### 9.1. Tạo bảng, kiểm tra kích thước và dữ liệu trùng

```python
import pandas as pd

columns = [
    "order_id", "age_raw", "amount_k_vnd",
    "order_status", "event_time_raw",
]

rows = [
    ("A01", "22", 120, "paid",      "2025-11-01"),
    ("A02", "35", 180, "paid",      "2025-11-02"),
    ("A03", "29",   0, "unpaid",    "2025-11-03"),
    ("A04", None, 250, "paid",     "2025-11-04"),
    ("A05", "41", 300, "paid",      "2025-11-05"),
    ("A06", "35", 180, "cancelled", "2025-11-06"),
    ("A07", "27", 450, "paid",      "2025-11-07"),
    ("A08", "44", 1000, "paid",     "2025-13-04"),
    ("A05", "41", 300, "paid",      "2025-11-05"),
]

raw = pd.DataFrame(rows, columns=columns)

print("Shape:", raw.shape)                 # (9, 5)
print("Dtypes:")
print(raw.dtypes)
print("Exact duplicates:", raw.duplicated().sum())
print("Unique order IDs:", raw["order_id"].nunique())

assert raw.shape == (9, 5)
assert int(raw.duplicated().sum()) == 1
assert raw["order_id"].nunique() == 8
```

### 9.2. Chuẩn hóa có kiểm soát và tách lỗi parse

Trong ví dụ này, nguồn đã xác nhận dòng A05 thứ hai là lỗi nhập lặp. Ta bỏ **đúng bản sao trùng toàn bộ**, sau đó chuyển tuổi và ngày sang kiểu thích hợp. Với dữ liệu thật, cần xem hai dòng trùng khóa có phải **hai bản cập nhật khác nhau** hay không.

```python
clean = raw.drop_duplicates().copy()

# Nullable Int64 giữ tuổi thiếu bằng pd.NA, không thay bằng 0.
clean["customer_age"] = (
    pd.to_numeric(clean["age_raw"], errors="coerce")
    .astype("Int64")
)

# Chuỗi ngày theo hợp đồng YYYY-MM-DD; tháng 13 -> NaT.
clean["event_time"] = pd.to_datetime(
    clean["event_time_raw"],
    format="%Y-%m-%d",
    errors="coerce",
)

# Phân biệt thiếu sẵn từ nguồn với lỗi chuyển kiểu.
invalid_age = clean.loc[
    clean["age_raw"].notna() & clean["customer_age"].isna(),
    ["order_id", "age_raw"],
]
invalid_dates = clean.loc[
    clean["event_time_raw"].notna() & clean["event_time"].isna(),
    ["order_id", "event_time_raw"],
]

print("Invalid age strings:")
print(invalid_age)                  # Không có trong mẫu này
print("Invalid dates:")
print(invalid_dates)                # A08, 2025-13-04

clean.info()                        # Non-null counts và dtypes
print(clean[["customer_age", "event_time"]].isna().sum())

assert len(clean) == 8
assert clean["customer_age"].isna().sum() == 1
assert clean["event_time"].isna().sum() == 1
assert len(invalid_age) == 0
assert len(invalid_dates) == 1
```

`errors="coerce"` là cách đánh dấu những giá trị không chuyển đổi được, **không phải** thao tác tự sửa tất cả lỗi đầu vào. Với dữ liệu thật cần xác minh nguồn, thời điểm và quy ước nhập trước khi điền thiếu hoặc loại bản ghi.

### 9.3. Thống kê số, tần suất và ứng viên ngoại lệ

```python
numeric_cols = ["customer_age", "amount_k_vnd"]

# Với pandas, describe() báo count, mean, std, min, các phân vị, max.
print(clean[numeric_cols].describe())

amount = clean["amount_k_vnd"]
q1 = amount.quantile(0.25)
q3 = amount.quantile(0.75)
iqr = q3 - q1
upper_fence = q3 + 1.5 * iqr

print("Amount quartiles:", amount.quantile([0.25, 0.5, 0.75]))
print("Upper fence:", upper_fence)
high_candidates = clean.loc[
    amount > upper_fence, ["order_id", "amount_k_vnd"]
]
print("High outlier candidates:")
print(high_candidates)              # A08, 1000

counts = clean["order_status"].value_counts(dropna=False)
shares = clean["order_status"].value_counts(
    normalize=True, dropna=False
)
print(pd.DataFrame({"count": counts, "share": shares}))

missing_rows = clean[
    ["customer_age", "event_time"]
].isna().any(axis=1).sum()
print("Rows with any missing age or date:", missing_rows)  # 2

assert amount.sum() == 2480
assert amount.mean() == 310
assert amount.median() == 215
assert q1 == 165
assert q3 == 337.5
assert upper_fence == 596.25
assert counts["paid"] == 6
assert counts["unpaid"] == 1
assert counts["cancelled"] == 1
assert clean["customer_age"].dropna().median() == 35
assert len(high_candidates) == 1
assert missing_rows == 2
```

### 9.4. Thống kê theo nhóm

Để so giá trị đơn theo trạng thái:

```python
by_status = clean.groupby("order_status", dropna=False).agg(
    orders=("order_id", "count"),
    mean_amount=("amount_k_vnd", "mean"),
    median_amount=("amount_k_vnd", "median"),
    total_order_value=("amount_k_vnd", "sum"),
)
print(by_status)

paid_values = clean.loc[
    clean["order_status"].eq("paid"), "amount_k_vnd"
]
assert len(paid_values) == 6
assert paid_values.sum() == 2300
```

Nhóm `cancelled` và `unpaid` chỉ có một quan sát mỗi nhóm; không nên đưa ra kết luận ổn định về trung bình của các nhóm đó. Việc trạng thái `paid` có giá trị đơn cao hơn **không chứng minh quan hệ nhân quả**. Nếu muốn nói về **doanh thu**, phải có định nghĩa doanh thu đúng theo nghiệp vụ thay vì gọi tổng giá trị đơn là doanh thu.

### 9.5. Các chỉ số kỹ thuật nên thêm khi gặp dữ liệu thật

```python
# Số giá trị thiếu và tỷ lệ thiếu theo cột.
print(clean.isna().sum())
print((clean.isna().mean() * 100).round(2))

# Phạm vi ngày hợp lệ.
print(clean["event_time"].min(), clean["event_time"].max())

# Tần suất sự kiện theo ngày (chỉ các ngày parse hợp lệ).
print(clean.groupby(clean["event_time"].dt.date).size())

# Quy mô bộ nhớ cột, bao gồm nội dung chuỗi.
print(clean.memory_usage(deep=True).sum())

# Thử hợp đồng kiểu dữ liệu/giá trị.
assert clean["order_id"].is_unique
assert clean["amount_k_vnd"].ge(0).all()
assert clean["order_status"].isin(
    ["paid", "unpaid", "cancelled"]
).all()
```

Với các DataFrame lớn, có thể kiểm tra theo lô để không phải tải toàn bộ vào RAM. Tuy nhiên, khi dùng **mẫu** cho EDA cần ghi rõ cách lấy mẫu; thống kê trên mẫu không nhất thiết bằng thống kê của toàn bộ dữ liệu gốc.

## 10. Từ EDA đến chuẩn bị dữ liệu cho học máy

### 10.1. Xử lý theo ngữ nghĩa và khả năng tổng quát hóa

| Phát hiện EDA | Hướng xử lý có thể cân nhắc | Điều phải chú ý |
| --- | --- | --- |
| ID đang lưu dạng số | Giữ làm khóa hoặc chuyển sang chuỗi | Không xem ID như một đại lượng liên tục |
| Tuổi có giá trị thiếu | Giữ missing/cờ missing hoặc điền median trên train | Chỉ fit imputer bằng train |
| Ngày không hợp lệ | Kiểm tra nguồn, làm sạch theo định dạng đã quy định | Không tự đoán lại ngày |
| Giao dịch 1000 vượt hàng rào IQR | Xác minh nghiệp vụ, phân tích độ nhạy | Không xóa tự động |
| Nhãn mất cân bằng | Chọn metric phù hợp, chia dữ liệu thích hợp | Mẫu thu thập có thể lệch khỏi thực tế |
| Một khách có nhiều giao dịch | Chia theo nhóm khách hàng khi phù hợp | Tránh khách xuất hiện cả train/test |
| Thời điểm sự kiện quan trọng | Chia theo thời gian theo bài toán | Tránh dùng tương lai để dự đoán quá khứ |
| Trạng thái chỉ có sau sự kiện | Xác định cutoff thời gian tạo đặc trưng | Tránh target leakage |

**Có thể kiểm tra schema, grain, số hàng và các lỗi cấu trúc trên toàn bộ dữ liệu thô** để hiểu nguồn. Tuy nhiên, những quyết định tiền xử lý **học từ phân phối dữ liệu** (ví dụ chọn median để điền thiếu, ngưỡng phân nhóm, chuẩn hóa đặc trưng, chọn feature nhờ liên hệ với nhãn) phải được đưa vào quy trình train/validation/test hợp lệ. Không dùng thống kê hoặc nhãn từ tập test để tối ưu pipeline rồi coi điểm test là đánh giá độc lập.

### 10.2. Đừng lẫn thống kê mô tả với nguyên nhân

Quan sát nhóm đã thanh toán có giá trị đơn cao hơn là mô tả một **mối liên hệ trên mẫu**; không chứng minh thanh toán **làm tăng** giá trị đơn. Một biến khác như giá trị giỏ hàng, ưu đãi hay thời điểm mua có thể ảnh hưởng cả hai.

Tương tự, 6 trên 8 đơn trong ví dụ thuộc nhóm `paid` không đủ để kết luận tỷ lệ thanh toán tương lai chắc chắn bằng 75%. Cần quan tâm đến cỡ mẫu, độ bất định, cơ chế lấy mẫu và sự thay đổi theo thời gian.

## 11. Quy trình EDA tối thiểu, có thể tái lập

1. **Ghi hợp đồng dữ liệu:** nguồn, thời điểm trích xuất, grain, khóa, định nghĩa thuộc tính và đơn vị.
2. **Kiểm tra dữ liệu thô:** số dòng/cột, các dtype, một số giá trị đại diện đã loại thông tin nhạy cảm.
3. **Kiểm tra tính duy nhất:** khóa thiếu, trùng toàn bộ, trùng khóa, tổ hợp khóa, số hàng thay đổi sau join/lọc.
4. **Kiểm tra thiếu/lỗi parse:** đếm số, tỷ lệ, vị trí và nguyên nhân; phân biệt thiếu sẵn với lỗi do chuyển kiểu.
5. **Kiểm tra miền giá trị:** số âm bất thường, tỷ lệ ngoài miền, ngày không hợp lệ, nhãn ngoài danh mục.
6. **Tính thống kê đúng kiểu:** mean/median/std/quantile cho số; tần suất cho danh mục; phạm vi cho datetime; số duy nhất cho ID.
7. **Phân tích theo nhóm/thời gian:** kiểm tra cỡ mẫu, thay đổi phân phối và sự không đồng đều giữa các nguồn.
8. **Xem ngoại lệ có ngữ cảnh:** xác minh nguồn trước khi sửa hoặc loại bỏ.
9. **Ghi quyết định xử lý:** vì sao giữ/sửa/loại dữ liệu, phiên bản và người chịu trách nhiệm.
10. **Kiểm tra lại và lưu vết:** kết quả phải tái lập được trên cùng dữ liệu và quy tắc.

### Mẫu báo cáo EDA

| Mục | Nội dung nên ghi |
| --- | --- |
| Nguồn/phạm vi | Hệ thống nguồn, ngày trích xuất, khoảng thời gian dữ liệu |
| Grain và khóa | Mỗi hàng biểu diễn gì; khóa duy nhất nào |
| Kích thước | Số hàng thô, số hàng sau xử lý, số cột |
| Tính duy nhất | ID khác nhau, khóa thiếu, hàng trùng |
| Schema | Kiểu lưu trữ và kiểu kỳ vọng theo nghiệp vụ |
| Chất lượng dữ liệu | Số/tỷ lệ thiếu, lỗi parse, giá trị ngoài miền |
| Số học | Count, mean, median, std, min/max, Q1/Q3 |
| Danh mục | Số nhóm, tần suất, tỷ lệ nhóm hiếm/thiếu |
| Thời gian/nhóm | Phạm vi, xu hướng, khác biệt theo nhóm và cỡ mẫu |
| Rủi ro ML | Rò rỉ dữ liệu, thiên lệch chọn mẫu, trùng giữa train/test |
| Hành động | Điểm cần xác minh, người phụ trách, cách kiểm thử lại |

## 12. Những sai lầm cần tránh

| Sai lầm | Vì sao sai | Cách tránh |
| --- | --- | --- |
| Coi mọi cột `object` đều là danh mục | Có thể là số hoặc ngày lưu dưới dạng chữ | Kiểm tra giá trị thực và quy định nguồn |
| Lấy trung bình mã bưu chính, ID | ID không đo một lượng có khoảng cách | Xem tính duy nhất và định dạng |
| Dùng số hàng làm số khách hàng | Một khách có thể có nhiều sự kiện | Xác định grain |
| Xóa mọi khóa trùng | Có thể là lịch sử hoặc nhiều dòng hàng | Xác minh tổ hợp khóa và thời gian |
| Biến số 0 thành thiếu | 0 có thể là giá trị thật | Phân biệt missing và zero |
| Điền thiếu từ toàn bộ train+test | Rò rỉ phân phối tập test | Fit imputer trên train |
| Dùng `coerce` rồi bỏ qua lỗi | Dữ liệu quan trọng thành `NaT`/`NaN` | Báo số dòng không chuyển được |
| Gọi tổng giá trị đơn là doanh thu | Có đơn chưa thanh toán/hoàn tiền | Xác định chỉ số kinh doanh |
| Xóa mọi ngoại lệ IQR | Có thể mất giao dịch lớn hợp lệ | Kiểm tra nguồn, độ nhạy và mục đích |
| Suy luận từ nhóm 1–2 quan sát | Rất thiếu ổn định | Báo cỡ mẫu và độ bất định |
| Dùng test để quyết định cách chuẩn hóa/feature | Kết quả test quá lạc quan | Thiết kế pipeline chia tập đúng |

## 13. Bài tập thực hành

Các tình huống dưới đây **độc lập**. Hãy tự tính trước khi xem đáp án.

**Bài 1 — Grain và số bản ghi.** Một bảng chi tiết đơn có 120 dòng, 50 `order_id` khác nhau và 35 `customer_id` khác nhau. Mỗi dòng tương ứng một sản phẩm thuộc một đơn hàng. Có thể kết luận có 120 đơn hàng không? Nếu mục tiêu là dự đoán theo khách hàng, tại sao chia train/test ngẫu nhiên theo dòng có thể gây rủi ro?

**Bài 2 — Kiểu dữ liệu.** Với các giá trị `postal_code="00123"`, `age="35"`, `status="paid"`, `event_time="2025-11-07"`, hãy phân biệt kiểu lưu ban đầu với ý nghĩa phân tích. Cột nào không nên chuyển sang số nguyên dù chỉ chứa chữ số?

**Bài 3 — Giá trị thiếu.** Bảng 80 đơn có 12 đơn thiếu tuổi. Tỷ lệ thiếu tuổi là bao nhiêu? Nếu cột giá trị đơn có 5 số 0 hợp lệ nhưng không có dấu hiệu thiếu, có được coi tỷ lệ thiếu là `5/80` không?

**Bài 4 — Thống kê biến số.** Cho dãy giá trị `0, 120, 180, 180, 250, 300, 450, 1000` (nghìn đồng). Tính tổng, mean, median, Q1 và Q3 theo `pandas` mặc định. Vì sao không được tự động loại 1000?

**Bài 5 — Biến phân loại.** Với 8 đơn có 6 `paid`, 1 `unpaid`, 1 `cancelled`, hãy tính tỷ lệ từng nhóm. Nếu thêm một dòng trùng `paid` mà không nhận ra, tỷ lệ `paid` trong bảng thô trở thành bao nhiêu?

**Bài 6 — Ngày lỗi.** Giá trị `"2025-13-04"` được chuyển bằng `pd.to_datetime(..., format="%Y-%m-%d", errors="coerce")`. Kết quả là gì? Tại sao phải phân biệt thiếu sẵn từ nguồn và lỗi parse?

**Bài 7 — Join.** Bảng A có 2 dòng khóa O1, bảng B có 3 dòng khóa O1. Inner join theo khóa tạo bao nhiêu dòng O1? Nêu hai kiểm tra phát hiện kết quả bất ngờ.

**Bài 8 — EDA và ML.** Người học tính median tuổi từ cả train + test rồi điền thiếu, sau đó báo kết quả test. Cần sửa điều gì? Có nên xóa mọi giao dịch vượt hàng rào **1,5 × IQR** trước khi xem dữ liệu nguồn không?

### Tự đối chiếu đáp án

1. **Không:** 120 dòng sản phẩm thuộc **50 đơn** và **35 khách hàng**. Khi một khách xuất hiện cả train lẫn test, mô hình có thể tận dụng thông tin đặc thù khách, khiến đánh giá không đo tốt khả năng tổng quát hóa tới khách mới. Cân nhắc chia theo khách hoặc thời gian theo mục tiêu.
2. `postal_code` là **định danh dạng chuỗi**, `age` là biến **số cần parse**, `status` là biến **danh mục**, `event_time` là **ngày giờ cần chuyển kiểu**. Không chuyển `postal_code` sang số nguyên vì sẽ mất số 0 đầu.
3. **12/80 = 15%**. **Không:** năm số 0 hợp lệ vẫn là dữ liệu đầy đủ, nên tỷ lệ thiếu giá trị đơn bằng **0%** nếu không có sentinel hoặc ô thiếu khác.
4. Tổng **2480**; mean **310**; median **215**; **Q1 = 165**, **Q3 = 337,5**. Giá trị 1000 vượt hàng rào IQR nhưng có thể là giao dịch thật; phải xác minh ngữ cảnh.
5. `paid` **75%**, `unpaid` **12,5%**, `cancelled` **12,5%**. Có bản sao `paid` thì tỷ lệ trên bảng thô là **7/9 ≈ 77,78%**, thay vì 75% trên 8 đơn duy nhất.
6. Kết quả là **`NaT`**. Đếm lỗi parse riêng giúp biết bao nhiêu thông tin bị mất do chuyển đổi, thay vì coi tất cả là dữ liệu đã thiếu từ đầu.
7. **6 dòng**, vì phép nối nhiều–nhiều tạo **2 × 3** tổ hợp. Kiểm tra khóa duy nhất trước join, kiểm tra `merge(validate=...)` và so số hàng trước/sau.
8. Phải **fit median trên tập train** rồi áp dụng cho tập test; nếu chọn phương pháp thì dùng validation/cross-validation. Không xóa ngoại lệ tự động mà cần kiểm tra nguồn và ảnh hưởng theo mục tiêu.

## Ghi nhớ

EDA cơ bản nên bắt đầu từ **đơn vị quan sát**, sau đó mới xem **kiểu dữ liệu**, **số lượng bản ghi** và **thống kê mô tả**. Một cột có dtype hợp lệ chưa chắc có ngữ nghĩa đúng; một bảng có nhiều hàng chưa chắc có nhiều thực thể độc lập; trung bình cao chưa chắc đại diện cho quan sát điển hình. Hãy phân biệt thiếu với số 0, ID với lượng số, bản sao lỗi với lịch sử hợp lệ và ứng viên ngoại lệ với lỗi đã xác minh. Khi chuẩn bị học máy, mọi bước học tham số tiền xử lý từ dữ liệu phải được quản lý đúng theo train/validation/test để bảo vệ kết quả đánh giá và khả năng khái quát hóa.
