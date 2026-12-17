# Phát hiện dữ liệu thiếu, ngoại lệ và giá trị không hợp lệ

Một bảng dữ liệu có thể trông rất đầy đủ nhưng vẫn chứa những vấn đề làm sai kết luận: ô trống bị mã hóa thành chuỗi `"NA"`, số lượng âm, tỷ lệ vượt 100%, bản ghi trùng, ngày tháng không hợp lệ hoặc một giá trị cực lớn do lỗi nhập liệu. Ngược lại, một giá trị rất khác số đông đôi khi lại là sự kiện thật và quan trọng. Vì vậy, **khám phá dữ liệu (Exploratory Data Analysis – EDA)** cần phân biệt rõ **dữ liệu thiếu**, **giá trị không hợp lệ** và **ngoại lệ thống kê** trước khi quyết định xử lý.

Trong module **AI_MACHINE_LEARNING**, EDA là bước chuẩn bị dữ liệu, xây dựng đặc trưng và kiểm tra giả định trước khi huấn luyện, so sánh mô hình học máy cổ điển. Phát hiện lỗi sớm giúp tránh mô hình học từ giá trị sai, giảm rò rỉ dữ liệu và làm cho phân tích sai số cũng như khả năng khái quát hóa đáng tin cậy hơn. Mục tiêu không phải làm dữ liệu “đẹp” bằng cách xóa mọi điểm khác thường; mục tiêu là hiểu **vì sao dữ liệu có dạng như vậy**, ghi nhận bằng chứng và chọn cách xử lý phù hợp với câu hỏi thực tế.

Sau bài học, bạn có thể:

- Phân biệt ô thiếu, mã thiếu, lỗi chuyển kiểu, giá trị vi phạm miền và ngoại lệ thống kê.
- Đo tỷ lệ thiếu và kiểm tra mẫu thiếu theo cột, nhóm và thời gian.
- Giải thích MCAR, MAR và MNAR cùng giới hạn khi suy luận cơ chế thiếu.
- Dùng quy tắc miền nghiệp vụ, IQR và MAD để phát hiện giá trị bất thường.
- Kiểm tra ràng buộc giữa nhiều cột, kiểu dữ liệu, đơn vị, bản ghi trùng và dữ liệu theo thời gian.
- Chọn cách loại bỏ, sửa, gán giá trị, giữ cờ thiếu hoặc điều tra nguồn dữ liệu có căn cứ.
- Đặt bước phát hiện/ngưỡng thống kê và imputation đúng trong quy trình train/validation/test để tránh leakage.

## 1. Phân biệt ba loại vấn đề dữ liệu

Ba thuật ngữ sau liên quan nhưng không thể dùng thay thế nhau.

| Loại | Định nghĩa | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- | --- |
| **Dữ liệu thiếu (missing)** | Không có giá trị quan sát hoặc giá trị không được cung cấp | Ô trống, `NaN`, `NULL`, chuỗi rỗng | Vì sao thiếu? Có ý nghĩa gì? |
| **Giá trị không hợp lệ (invalid)** | Giá trị vi phạm miền, kiểu, quy tắc nghiệp vụ hoặc cấu trúc đã xác định | Tuổi = -4, tỷ lệ = 1,4 khi quy ước tỷ lệ từ 0 đến 1 | Quy tắc nào bị vi phạm? |
| **Ngoại lệ thống kê (statistical outlier)** | Giá trị khác biệt đáng kể so với phân phối hoặc nhóm tham chiếu | Thời gian xử lý lớn gấp nhiều lần phần lớn quan sát | Đây là lỗi, sự kiện hiếm hay một nhóm khác? |

Một ô thiếu không phải giá trị sai; ta chưa biết giá trị thật. Một giá trị không hợp lệ có thể là lỗi rõ ràng, chẳng hạn ngày sinh nằm sau ngày ghi nhận. Một ngoại lệ thống kê chỉ là **tín hiệu cần điều tra**: nó có thể hợp lệ, ví dụ một học viên hoàn thành nhiều bài hơn hẳn những người khác.

Cũng cần phân biệt:

- **Giá trị hợp lệ nhưng hiếm:** giao dịch lớn được xác thực, thời gian hoàn thành dài do một trường hợp đặc biệt.
- **Giá trị sai nhưng không hiếm:** tất cả bản ghi đều bị cộng nhầm đơn vị 1.000 lần.
- **Giá trị thiếu có chủ đích:** trường “lý do nghỉ học” chỉ áp dụng cho người đã nghỉ; người còn học có thể là “không áp dụng”, không phải lỗi nhập liệu.
- **Giá trị mặc định bị hiểu nhầm:** số 0 có thể là giá trị thật (không có phiên học), hoặc là mã “không biết” do hệ thống cũ quy ước. Phải kiểm tra định nghĩa trường trước khi thay thế.

**Không xóa hoặc điền giá trị chỉ dựa trên việc nó trông khác thường.** Trước tiên hãy xác định ý nghĩa cột, nguồn dữ liệu, thời điểm ghi nhận, đơn vị đo và quy tắc nghiệp vụ.

## 2. Bắt đầu bằng hiểu cấu trúc và đơn vị quan sát

Trước khi đo dữ liệu thiếu hay ngoại lệ, cần biết **một hàng đại diện cho điều gì**:

- Một học viên?
- Một học viên trong một tuần?
- Một phiên học?
- Một lần gửi yêu cầu hỗ trợ?
- Một cặp người dùng–thời điểm?

Nếu một học viên có nhiều hàng theo tuần, việc tính tỷ lệ thiếu hoặc phát hiện ngoại lệ trên toàn bảng có thể bị chi phối bởi người có nhiều bản ghi. Đôi khi cần kiểm tra ở cả cấp **bản ghi** và cấp **đối tượng**.

Một số câu hỏi tiền kiểm:

1. Khóa định danh là gì? Có bản ghi trùng hoàn toàn hoặc trùng theo khóa không?
2. Khoảng thời gian dữ liệu bao phủ là khi nào? Có thời điểm ghi nhận sau thời điểm dự đoán không?
3. Cột số dùng đơn vị nào? Giây hay phút, phần trăm hay tỷ lệ 0–1?
4. Giá trị thiếu được lưu dưới dạng nào? `NULL`, `NaN`, chuỗi `"-"`, `999`, `-1` hay mã riêng?
5. Có thay đổi schema, quy trình nhập hoặc thiết bị đo giữa các giai đoạn không?
6. Dữ liệu là bản chụp tại một thời điểm hay lịch sử được cập nhật liên tục?

### 2.1. Lập bảng từ điển dữ liệu

| Cột | Ý nghĩa | Kiểu mong đợi | Miền/đơn vị | Quy tắc đặc biệt |
| --- | --- | --- | --- | --- |
| `student_id` | Mã học viên | Chuỗi | Không rỗng | Duy nhất ở cấp học viên |
| `sessions_7d` | Số phiên trong 7 ngày | Số nguyên | 0 trở lên | Không được âm |
| `completion_rate_30d` | Tỷ lệ hoàn thành trong 30 ngày | Số thực | 0–1 | Mẫu số bằng 0 có thể tạo missing |
| `age` | Tuổi tại thời điểm ghi nhận | Số | Miền hợp lý theo nghiệp vụ | Không thể âm |
| `days_since_last_activity` | Số ngày từ hoạt động gần nhất | Số nguyên | 0 trở lên | Phải thống nhất ngày tham chiếu |
| `plan` | Gói sử dụng | Phân loại | `basic`, `pro`, `premium` | Mã khác cần điều tra |

Miền hợp lệ phải xuất phát từ **ngữ nghĩa trường và quy trình thu thập**. Ví dụ tuổi tối đa 110 trong một hệ thống học viên người trưởng thành là quy tắc kiểm tra của bài minh họa; với một hệ thống khác, ngưỡng đó có thể không phù hợp.

## 3. Khảo sát tổng quan bằng pandas

Với DataFrame `df`, một lượt kiểm tra cơ bản:

```python
import pandas as pd

print("Kích thước:", df.shape)
print("\nKiểu dữ liệu:")
print(df.dtypes)

print("\nMột số hàng đầu:")
print(df.head())

print("\nThống kê cột số:")
print(df.describe())

print("\nThống kê mọi kiểu cột:")
print(df.describe(include="all"))

print("\nSố giá trị khác nhau:")
print(df.nunique(dropna=True))
```

Các lệnh này giúp nhận diện kiểu dữ liệu sai, miền giá trị lạ, cột hằng, số lượng giá trị khác nhau và một số dấu hiệu bất thường. Nhưng `describe()` **không phải bộ kiểm định chất lượng**: nó không biết tuổi 150 có hợp lệ không, chuỗi `"unknown"` có phải mã thiếu không, hoặc hai cột có mâu thuẫn nghiệp vụ không.

### 3.1. Kiểm tra bản ghi trùng

Có ít nhất hai dạng:

- **Trùng hoàn toàn:** mọi cột giống nhau.
- **Trùng theo khóa nghiệp vụ:** cùng `student_id` và tuần, nhưng các trường khác nhau.

```python
# Số hàng trùng hoàn toàn, tính từ bản ghi thứ hai trở đi.
duplicate_rows = df.duplicated().sum()

# Kiểm tra trùng theo khóa (ví dụ mỗi học viên chỉ có một hàng trong tuần).
duplicate_keys = df.duplicated(
    subset=["student_id", "week_start"],
    keep=False,
)

print("Trùng hoàn toàn:", duplicate_rows)
print("Hàng có khóa trùng:", int(duplicate_keys.sum()))
print(df.loc[duplicate_keys].sort_values(["student_id", "week_start"]))
```

Không phải lúc nào khóa trùng cũng là lỗi. Nếu dữ liệu ở cấp phiên học, một học viên có nhiều hàng là bình thường. Nếu mỗi hàng là một bản ghi tuần, khóa học viên–tuần có thể cần duy nhất. Phải xác định **grain** trước khi loại trùng.

Khi hai bản ghi cùng khóa nhưng khác nội dung, không nên giữ tùy tiện hàng đầu tiên. Cần quy tắc nguồn đáng tin, dấu thời gian cập nhật, hoặc cơ chế hợp nhất có thể giải thích và truy vết.

## 4. Phát hiện dữ liệu thiếu

### 4.1. Các cách mã hóa missing thường gặp

Trong hệ thống thực tế, missing có thể xuất hiện dưới nhiều dạng:

| Dạng lưu | Ví dụ | Cách nhận biết |
| --- | --- | --- |
| Giá trị null chuẩn | `None`, `NaN`, `pd.NA`, SQL `NULL` | `isna()` |
| Chuỗi rỗng/khoảng trắng | `""`, `"   "` | Chuẩn hóa chuỗi rồi kiểm tra |
| Mã văn bản | `"NA"`, `"N/A"`, `"?"`, `"-"` | Đối chiếu từ điển mã thiếu |
| Mã số quy ước | `-1`, `999`, `9999` | Chỉ thay nếu tài liệu nguồn xác nhận |
| Giá trị vô hạn | `inf`, `-inf` | Kiểm tra `isfinite` |
| Lỗi phân tích kiểu | `"twelve"` trong cột số | So sánh trước và sau `to_numeric` |

**Không mặc định 0, -1 hoặc 999 là missing.** Chẳng hạn số phiên học bằng 0 có thể là thông tin rất quan trọng. Mã -1 chỉ được thay bằng missing khi hệ thống nguồn xác nhận nó biểu thị “không có dữ liệu”, thay vì một giá trị hợp lệ khác.

### 4.2. Chuẩn hóa placeholder có căn cứ

Nếu từ điển dữ liệu xác nhận chuỗi rỗng, `"NA"` và `"?"` là mã thiếu:

```python
import pandas as pd

missing_tokens = ["", "NA", "N/A", "?", "-"]

df = df.copy()
for column in df.select_dtypes(include=["object", "string"]).columns:
    normalized = df[column].astype("string").str.strip()
    df[column] = normalized.replace(missing_tokens, pd.NA)
```

Đoạn này chuẩn hóa **các mã được chỉ định** trong cột văn bản. Nếu một cột có ý nghĩa riêng cho chuỗi `"NA"` hoặc dấu `"-"`, không nên thay toàn bộ một cách máy móc. Nên lưu bản dữ liệu gốc hoặc log số lượng giá trị bị chuyển để có thể kiểm tra lại.

### 4.3. Chuyển kiểu và tách lỗi phân tích

```python
column = "sessions_7d"
raw = df[column].copy()

parsed = pd.to_numeric(raw, errors="coerce")
parse_error = raw.notna() & parsed.isna()

print("Số giá trị không chuyển được:", int(parse_error.sum()))
print(df.loc[parse_error, ["student_id", column]])

df[column] = parsed
```

`errors="coerce"` chuyển dữ liệu không phân tích được thành missing. Vì thế cần **ghi nhận `parse_error` trước khi thay cột** để phân biệt ô vốn thiếu với ô chứa chuỗi sai định dạng. Nếu chỉ nhìn DataFrame sau chuyển kiểu, hai trường hợp này đều thành `NaN`.

Với ngày tháng, có thể dùng `pd.to_datetime(..., errors="coerce")` và ghi nhận những giá trị ban đầu không rỗng nhưng chuyển thành `NaT`. Cần quy định định dạng ngày, múi giờ và quy tắc ngày không tồn tại.

### 4.4. Đo tỷ lệ thiếu theo cột

Với mỗi cột:

\[
\text{missing\_rate}_j
=\frac{\text{số giá trị thiếu ở cột }j}
{\text{tổng số hàng}}.
\]

```python
missing_report = pd.DataFrame({
    "missing_count": df.isna().sum(),
    "missing_rate": df.isna().mean(),
    "missing_percent": (df.isna().mean() * 100).round(2),
    "observed_count": df.notna().sum(),
}).sort_values("missing_rate", ascending=False)

print(missing_report)
```

Tỷ lệ thiếu giúp xác định cột cần điều tra, nhưng **không tự quyết định** cột nào phải bỏ. Một cột thiếu 40% có thể quan trọng nếu việc thiếu chỉ xảy ra trước khi một cảm biến được triển khai; một cột thiếu 2% vẫn có thể nghiêm trọng nếu đó là nhãn mục tiêu của nhóm quan trọng.

### 4.5. Missing theo nhóm và thời gian

Tỷ lệ thiếu chung có thể che khuất mẫu thiếu tập trung. Ví dụ, cột `completion_rate_30d` có thể đầy đủ ở gói `pro` nhưng thiếu nhiều ở gói `basic`; hoặc chỉ thiếu từ lúc hệ thống mới triển khai.

```python
# Tỷ lệ thiếu theo nhóm gói sử dụng.
missing_by_plan = (
    df.groupby("plan", dropna=False)["completion_rate_30d"]
      .apply(lambda series: series.isna().mean())
)

# Tỷ lệ thiếu theo tuần (giả sử week_start đã là datetime).
missing_by_week = (
    df.assign(is_missing=df["completion_rate_30d"].isna())
      .groupby("week_start")["is_missing"]
      .mean()
)

print(missing_by_plan)
print(missing_by_week)
```

Có thể dùng heatmap hoặc ma trận thiếu để xem các ô thiếu có xuất hiện cùng nhau không. Mẫu thiếu theo nhóm/thời gian là tín hiệu để điều tra cơ chế thu thập, không tự chứng minh nguyên nhân.

### 4.6. Ba cơ chế thiếu: MCAR, MAR và MNAR

Trong thống kê, cơ chế thiếu thường được thảo luận qua ba khái niệm:

- **MCAR — Missing Completely At Random:** xác suất thiếu không phụ thuộc vào dữ liệu quan sát hoặc giá trị thật bị thiếu. Ví dụ một lỗi lưu trữ ngẫu nhiên làm mất một số hàng, không liên quan người dùng hay kết quả.
- **MAR — Missing At Random:** sau khi điều kiện hóa trên những biến đã quan sát, xác suất thiếu không còn phụ thuộc vào giá trị đang thiếu. Ví dụ nhóm học viên ở một khu vực có tỷ lệ không trả lời cao hơn, và khu vực đã được ghi nhận.
- **MNAR — Missing Not At Random:** xác suất thiếu còn phụ thuộc vào chính giá trị chưa quan sát hoặc một yếu tố chưa được kiểm soát. Ví dụ người có mức độ hài lòng rất thấp có xu hướng bỏ trống câu hỏi hài lòng.

Phân biệt này ảnh hưởng cách phân tích:

| Cơ chế | Trực giác | Hệ quả có thể có |
| --- | --- | --- |
| MCAR | Thiếu không có cấu trúc liên quan dữ liệu | Phân tích complete-case có thể không chệch cho một số đại lượng, nhưng vẫn giảm cỡ mẫu/độ chính xác |
| MAR | Thiếu giải thích được bằng biến đã quan sát | Imputation/mô hình hóa có điều kiện trên biến quan sát có thể hợp lý nếu mô hình đúng |
| MNAR | Thiếu phụ thuộc giá trị không quan sát | Cần giả định bổ sung, phân tích độ nhạy hoặc mô hình cơ chế thiếu |

**Không thể xác định chắc chắn MAR hay MNAR chỉ bằng cách nhìn các ô quan sát được.** Cần kiến thức quy trình, biến phụ trợ, thiết kế thu thập hoặc phân tích độ nhạy. Các kiểm định MCAR nếu có cũng không chứng minh cơ chế thiếu là MAR hay MNAR.

### 4.7. Xử lý dữ liệu thiếu

| Cách xử lý | Khi có thể cân nhắc | Rủi ro |
| --- | --- | --- |
| Loại hàng thiếu | Tỷ lệ nhỏ, cơ chế và tác động đã được đánh giá, mẫu còn đủ đại diện | Mất thông tin, lệch mẫu |
| Loại cột thiếu | Cột ít giá trị sử dụng và không thiết yếu | Mất tín hiệu quan trọng |
| Điền trung bình | Đặc trưng số, baseline đơn giản | Làm giảm phương sai, nhạy ngoại lệ |
| Điền trung vị | Đặc trưng số lệch hoặc có ngoại lệ | Bỏ qua quan hệ với biến khác |
| Điền mode/giá trị thường gặp | Cột phân loại | Có thể làm nhóm phổ biến áp đảo |
| Điền hằng số có nghĩa | “Không khai báo” là một trạng thái thực | Cần tách ý nghĩa thiếu khỏi giá trị thường |
| Thêm missing indicator | Bản thân việc thiếu có thông tin | Có thể học quy trình thu thập thay vì quan hệ bền vững |
| KNN/MICE/model-based imputation | Quan hệ giữa các biến có ích và dữ liệu đủ | Phức tạp, tốn tài nguyên, phụ thuộc giả định mô hình |

Không có một cách điền phù hợp cho mọi cột. Đặc biệt, **nhãn mục tiêu `y` bị thiếu** thường cần xử lý riêng; không nên tự điền nhãn dựa trên giá trị dự đoán rồi coi đó là nhãn thật trong huấn luyện có giám sát.

### 4.8. Fit imputer trên train, không trên toàn bộ dữ liệu

Nếu tính trung vị từ cả train và test, thông tin phân phối của tập test đã ảnh hưởng bước tiền xử lý. Đánh giá sau đó không còn mô phỏng đúng tình huống triển khai.

Quy trình đúng:

1. Chia train/validation/test theo người dùng, nhóm hoặc thời gian phù hợp.
2. `fit` imputer và mọi bước tiền xử lý trên **train**.
3. Dùng đúng trạng thái đã học để `transform` validation/test.
4. Chỉ đánh giá cuối trên test đã được giữ độc lập.

```python
from sklearn.impute import SimpleImputer

imputer = SimpleImputer(strategy="median")

X_train_imputed = imputer.fit_transform(X_train)
X_valid_imputed = imputer.transform(X_valid)
X_test_imputed = imputer.transform(X_test)
```

Trong cross-validation, đặt imputer trong `Pipeline` để mỗi fold tự học trung vị từ phần train của fold đó. Đừng `fit_transform` toàn bộ bảng trước khi chạy cross-validation.

Với chuỗi thời gian, điền bằng giá trị tương lai hoặc nội suy hai phía có thể tạo leakage. Cần dùng thông tin có sẵn tại thời điểm dự đoán, chẳng hạn forward-fill có giới hạn, đặc trưng “thời gian từ lần quan sát gần nhất” hoặc mô hình hóa riêng quá trình thiếu.

## 5. Phát hiện giá trị không hợp lệ

Một giá trị có thể hoàn toàn nằm trong phân phối phổ biến nhưng vẫn vi phạm quy tắc. Ví dụ tuổi 30 không phải ngoại lệ thống kê nhưng nếu ngày sinh tương ứng nằm sau ngày ghi nhận thì dữ liệu vẫn sai. Vì vậy cần **kiểm tra tính hợp lệ trước hoặc song song với phát hiện outlier**.

### 5.1. Kiểm tra kiểu dữ liệu và miền giá trị

Các quy tắc phổ biến:

- **Miền số:** số lượng không âm, tỷ lệ trong [0,1], điểm thi trong thang điểm đã quy định.
- **Danh mục:** chỉ nhận một trong các mã cho phép.
- **Chuỗi:** độ dài, mẫu ký tự, tiền tố hoặc định dạng mã.
- **Ngày giờ:** ngày kết thúc không trước ngày bắt đầu, thời điểm không vượt thời điểm ghi nhận.
- **Đơn vị:** không trộn giây với mili giây, kg với gram, phần trăm với tỷ lệ.
- **Tính toàn vẹn:** khóa ngoại tham chiếu bản ghi tồn tại; khóa duy nhất không bị lặp ngoài chủ ý.

Ví dụ tỷ lệ hoàn thành được quy ước từ 0 đến 1:

\[
0\le \text{completion\_rate}\le1.
\]

Nếu nguồn dữ liệu dùng 0–100, giá trị 80 là hợp lệ theo nguồn đó nhưng sai với schema 0–1. Cần chuẩn hóa **đơn vị có căn cứ** trước khi đánh dấu sai; không chỉ chia cho 100 vì thấy số lớn.

### 5.2. Kiểm tra quy tắc phân loại

```python
allowed_plans = {"basic", "pro", "premium"}

invalid_plan = (
    df["plan"].notna()
    & ~df["plan"].isin(allowed_plans)
)

print(df.loc[invalid_plan, ["student_id", "plan"]])
```

Giá trị `"unknown"` trong ví dụ có thể là một mã danh mục không được hỗ trợ, hoặc là cách nguồn dữ liệu nói “không biết”. Cần hỏi chủ sở hữu dữ liệu để quyết định nó là **missing token** hay **invalid category**. Hai cách xử lý khác nhau và phải được ghi trong từ điển dữ liệu.

### 5.3. Kiểm tra miền số bằng quy tắc rõ ràng

```python
range_rules = {
    "sessions_7d": (0, 100),
    "completion_rate_30d": (0.0, 1.0),
    "age": (0, 110),
    "days_since_last_activity": (0, 365),
}

invalid_masks = {}
for column, (lower, upper) in range_rules.items():
    invalid_masks[column] = (
        df[column].notna()
        & ~df[column].between(lower, upper)
    )

for column, mask in invalid_masks.items():
    print(f"\n{column}: {int(mask.sum())} giá trị ngoài miền")
    print(df.loc[mask, ["student_id", column]])
```

Các cận trên ở đây là **quy tắc giả định cho bài thực hành**, không phải định luật phổ quát. Với `sessions_7d`, giới hạn 100 phải được kiểm chứng bằng cách hiểu hệ thống đếm phiên. Nếu một tổ chức có phiên rất ngắn hoặc dữ liệu gộp nhiều thiết bị, giới hạn cần khác.

Sau khi lưu log và điều tra, nếu xác nhận giá trị sai, có thể chuyển nó thành missing để bước imputation xử lý; hoặc sửa về giá trị đúng nếu có nguồn xác thực. **Không tự động thay mọi giá trị ngoài miền bằng cận gần nhất**, vì điều đó tạo dữ liệu giả và che mất lỗi nguồn.

### 5.4. Kiểm tra ràng buộc giữa nhiều cột

Một số giá trị chỉ sai khi xem cùng cột khác:

- `end_date` phải lớn hơn hoặc bằng `start_date`.
- `days_since_last_activity == 0` phải tương thích với định nghĩa “có hoạt động hôm nay”.
- `completed_lessons` không thể lớn hơn số bài được giao nếu cả hai cùng tính trên một kỳ.
- `amount` và `currency` phải đi cùng nhau; không thể áp một miền số chung nếu đơn vị tiền khác.
- `status == "completed"` có thể yêu cầu `completed_at` khác missing.

Ví dụ, nếu `days_since_last_activity` được định nghĩa dựa trên **phiên học**, một bản ghi có `days_since_last_activity == 0` nhưng `sessions_7d == 0` mâu thuẫn về logic:

```python
cross_field_invalid = (
    df["days_since_last_activity"].eq(0)
    & df["sessions_7d"].eq(0)
)

print(df.loc[
    cross_field_invalid,
    ["student_id", "days_since_last_activity", "sessions_7d"],
])
```

Quy tắc này chỉ hợp lệ nếu hai cột có cùng định nghĩa hoạt động, cùng múi giờ và cùng thời điểm chốt. Nếu `last_activity` bao gồm đăng nhập còn `sessions_7d` chỉ đếm phiên học, hai giá trị trên **không mâu thuẫn**. Ràng buộc liên cột phải bắt nguồn từ nghiệp vụ, không phải trực giác của người phân tích.

### 5.5. Ghi nhận lỗi trước khi sửa

Một bảng lỗi dữ liệu nên giữ tối thiểu:

| Trường | Nội dung |
| --- | --- |
| `record_key` | Khóa bản ghi cần kiểm tra |
| `column` | Cột bị ảnh hưởng |
| `raw_value` | Giá trị gốc |
| `rule_id` | Quy tắc phát hiện |
| `severity` | Mức độ ảnh hưởng |
| `action` | Giữ, sửa, đánh dấu missing, loại hoặc chờ xác minh |
| `source` | Nguồn và thời điểm phát hiện |

Tách **dữ liệu gốc**, **cờ lỗi** và **dữ liệu đã xử lý** giúp truy vết. Nếu chỉ ghi đè giá trị mà không lưu dấu vết, nhóm sẽ khó biết mô hình đã học từ giá trị nào và vì sao.

## 6. Phát hiện ngoại lệ thống kê

### 6.1. Ngoại lệ đơn biến

Ngoại lệ đơn biến là điểm khác biệt đáng kể khi xét **một đặc trưng**. Có thể bắt đầu bằng histogram, boxplot, phân vị, trung vị và độ phân tán. Không nên chỉ nhìn trung bình và độ lệch chuẩn nếu phân phối lệch mạnh.

Một điểm ở xa phần lớn dữ liệu có thể là:

- Lỗi đơn vị hoặc lỗi nhập.
- Một nhóm người dùng khác về hành vi.
- Sự kiện hiếm nhưng có thật.
- Dấu hiệu quan trọng cần giữ cho mô hình phát hiện gian lận/rủi ro.

### 6.2. Quy tắc IQR và hàng rào Tukey

Gọi `Q_1` là phân vị 25%, `Q_3` là phân vị 75%, và:

\[
IQR=Q_3-Q_1.
\]

Hàng rào thường dùng để **đánh dấu ứng viên ngoại lệ**:

\[
L=Q_1-1.5IQR,\qquad
U=Q_3+1.5IQR.
\]

Giá trị ngoài [L,U] là điểm cần xem xét. Đây không phải ranh giới đúng/sai và không giả định mọi phân phối phải chuẩn.

```python
series = df["sessions_7d"].dropna()

q1 = series.quantile(0.25)
q3 = series.quantile(0.75)
iqr = q3 - q1

lower_fence = q1 - 1.5 * iqr
upper_fence = q3 + 1.5 * iqr

iqr_outlier = (
    df["sessions_7d"].notna()
    & (
        (df["sessions_7d"] < lower_fence)
        | (df["sessions_7d"] > upper_fence)
    )
)

print("Q1, Q3, IQR:", q1, q3, iqr)
print("Hàng rào:", lower_fence, upper_fence)
print(df.loc[iqr_outlier, ["student_id", "sessions_7d"]])
```

IQR hữu ích với phân phối lệch và ít nhạy hơn mean/standard deviation trước một số ngoại lệ cực lớn. Tuy nhiên, với mẫu rất nhỏ, nhiều giá trị lặp hoặc phân phối nhiều nhóm, phân vị ước lượng có thể không ổn định. Hãy xem biểu đồ và ngữ nghĩa trước khi kết luận.

### 6.3. Robust z-score dựa trên MAD

Độ lệch tuyệt đối trung vị (*Median Absolute Deviation*, MAD):

\[
MAD=\operatorname{median}_i\left(|x_i-\operatorname{median}(x)|\right).
\]

Một robust z-score thường dùng:

\[
z_i^{robust}
=0.6745\frac{x_i-\operatorname{median}(x)}{MAD}.
\]

Quy tắc tham khảo là đánh dấu `|z_i^{robust}|>3.5`. Hệ số 0,6745 hiệu chỉnh thang đo để MAD có liên hệ với độ lệch chuẩn trong phân phối chuẩn; **ngưỡng 3,5 là heuristic**, không phải định lý phát hiện lỗi.

```python
import numpy as np

values = df["sessions_7d"].dropna()
median = values.median()
mad = (values - median).abs().median()

if mad > 0:
    robust_z = 0.6745 * (df["sessions_7d"] - median) / mad
    mad_outlier = robust_z.abs() > 3.5
else:
    # MAD bằng 0: không dùng phép chia; xem phân phối rời rạc/lặp.
    robust_z = pd.Series(np.nan, index=df.index)
    mad_outlier = pd.Series(False, index=df.index)

print(df.loc[
    mad_outlier.fillna(False),
    ["student_id", "sessions_7d"],
])
```

Nếu MAD bằng 0, không thể dùng công thức này như bình thường. Có thể do phần lớn quan sát giống nhau; hãy dùng kiểm tra miền, tần suất, phân vị khác hoặc phương pháp phù hợp với dữ liệu rời rạc. Không thêm một epsilon tùy tiện rồi diễn giải robust z-score như thể vẫn đúng.

### 6.4. Z-score cổ điển và giới hạn

Z-score cổ điển:

\[
z_i=\frac{x_i-\bar{x}}{s},
\]

với `\bar{x}` là trung bình và `s` là độ lệch chuẩn mẫu. Quy tắc như `|z|>3` thường được dùng để **sàng lọc** trong phân phối gần chuẩn, nhưng:

- Mean và SD bị ảnh hưởng bởi chính ngoại lệ.
- Phân phối lệch hoặc có đuôi nặng có thể tạo nhiều điểm ngoài ngưỡng.
- Với mẫu nhỏ, ước lượng SD không ổn định.
- Một điểm hợp lệ hiếm có thể bị đánh dấu; một lỗi có thể không vượt ngưỡng.

Z-score không thay thế kiểm tra nghiệp vụ. Nếu dữ liệu có đuôi dài, có thể xem xét log transform khi miền dương và ngữ nghĩa cho phép, phân vị hoặc phương pháp robust.

### 6.5. Ngoại lệ đa biến

Một quan sát có thể bình thường trên từng cột nhưng **bất thường khi xét tổ hợp**. Ví dụ một học viên có số phiên và thời gian học đều nằm trong miền phổ biến, nhưng tổ hợp “rất nhiều phiên với thời lượng trung bình cực thấp” có thể khác hẳn nhóm còn lại.

Một số cách khảo sát:

- Scatter plot hoặc pair plot cho một số cặp đặc trưng.
- Khoảng cách Mahalanobis với giả định phân phối và ma trận hiệp phương sai phù hợp.
- Robust covariance khi có thể ước lượng đáng tin cậy.
- Isolation Forest hoặc Local Outlier Factor khi cần phương pháp phi tuyến/đa biến.

Không có phương pháp đa biến nào tự biết một điểm có phải lỗi nghiệp vụ hay không. Các thuật toán này tạo **điểm bất thường tương đối theo dữ liệu tham chiếu**, nên phải kiểm tra theo nhóm, thời gian và kiến thức lĩnh vực.

### 6.6. Ngoại lệ theo nhóm và thời gian

Giá trị 20 phiên/tuần có thể là ngoại lệ với học viên mới nhưng bình thường với người dùng hoạt động lâu năm. Một ngưỡng chung có thể gắn cờ sai một nhóm.

Nên cân nhắc:

- Phân tích riêng theo nhóm gói, khóa học, khu vực hoặc loại thiết bị nếu nhóm đủ lớn.
- Xem phân phối theo tuần/tháng để phát hiện thay đổi quy trình đo.
- So sánh với baseline cùng mùa vụ hoặc cùng giai đoạn.
- Dùng ngưỡng nghiệp vụ và thống kê song song; ghi rõ ngưỡng nào được học từ train.

Trong chuỗi thời gian, một đột biến có thể là sự kiện thật hoặc lỗi sensor. Dùng cửa sổ tương lai để phát hiện rồi vô tình đưa thông tin tương lai vào đặc trưng dự đoán quá khứ sẽ gây leakage. Quy tắc giám sát online phải chỉ dùng thông tin đã có tại thời điểm quyết định.

## 7. Ví dụ xuyên suốt bằng pandas: tìm thiếu, invalid và outlier

Bộ dữ liệu giả lập dưới đây có 8 học viên. Mỗi hàng là **một học viên tại cùng thời điểm chốt báo cáo**. Các giới hạn ở ví dụ được giả định trước để minh họa; dự án thật cần xác nhận chúng bằng từ điển dữ liệu.

```python
import pandas as pd
import numpy as np

df = pd.DataFrame({
    "student_id": ["S01", "S02", "S03", "S04",
                   "S05", "S06", "S07", "S08"],
    "sessions_7d": [5, None, 0, 3, 42, 2, 4, "?"],
    "completion_rate_30d": [0.8, 0.6, 1.2, None,
                            0.7, -0.1, 0.9, 0.5],
    "age": [21, 22, 20, 24, 150, 19, 23, 21],
    "days_since_last_activity": [1, 2, -3, 5, 4, 999, 0, 3],
    "plan": ["basic", "pro", "basic", "unknown",
             "pro", "basic", None, "basic"],
})

print(df)
```

### 7.1. Chuẩn hóa và ghi nhận lỗi chuyển kiểu

```python
# Lưu bản gốc để điều tra sau này.
raw_df = df.copy(deep=True)

# Chuyển các cột số; giữ riêng mặt nạ lỗi parse.
numeric_columns = [
    "sessions_7d",
    "completion_rate_30d",
    "age",
    "days_since_last_activity",
]

parse_error_masks = {}
for column in numeric_columns:
    raw = df[column].copy()
    parsed = pd.to_numeric(raw, errors="coerce")
    parse_error_masks[column] = raw.notna() & parsed.isna()
    df[column] = parsed

for column, mask in parse_error_masks.items():
    print(column, "parse errors:", int(mask.sum()))
```

`S08` có chuỗi `"?"` ở cột `sessions_7d`; đây là lỗi phân tích kiểu nếu nguồn không định nghĩa nó là missing token. Ta đã giữ mặt nạ `parse_error_masks` trước khi cột chuyển thành `NaN`.

### 7.2. Báo cáo missing

```python
missing_report = pd.DataFrame({
    "missing_count": df.isna().sum(),
    "missing_percent": (df.isna().mean() * 100).round(1),
    "observed_count": df.notna().sum(),
})

print(missing_report.sort_values(
    "missing_percent", ascending=False
))
```

Kết quả cho thấy `sessions_7d`, `completion_rate_30d` và `plan` có ô thiếu sau chuẩn hóa/chuyển kiểu. Chỉ nhìn tỷ lệ này chưa đủ để biết thiếu do quy trình hay do giá trị không được cung cấp.

### 7.3. Kiểm tra miền và danh mục

```python
range_rules = {
    "sessions_7d": (0, 100),
    "completion_rate_30d": (0.0, 1.0),
    "age": (0, 110),
    "days_since_last_activity": (0, 365),
}

invalid_masks = {}
for column, (lower, upper) in range_rules.items():
    invalid_masks[column] = (
        df[column].notna()
        & ~df[column].between(lower, upper)
    )

for column, mask in invalid_masks.items():
    print("\n", column)
    print(df.loc[mask, ["student_id", column]])

allowed_plans = {"basic", "pro", "premium"}
invalid_plan = df["plan"].notna() & ~df["plan"].isin(allowed_plans)
print("\nDanh mục plan không hợp lệ:")
print(df.loc[invalid_plan, ["student_id", "plan"]])
```

Những phát hiện theo dữ liệu giả định:

- `completion_rate_30d = 1.2` và `-0.1` ngoài miền 0–1.
- `age = 150` ngoài miền tuổi giả định.
- `days_since_last_activity = -3` và `999` ngoài miền 0–365.
- `plan = "unknown"` không nằm trong danh mục cho phép, cần hỏi xem đây là mã thiếu hay lỗi danh mục.
- `sessions_7d = 42` nằm trong miền 0–100; chưa phải invalid chỉ vì lớn hơn các giá trị khác.

### 7.4. Kiểm tra ngoại lệ sau khi loại giá trị sai đã xác nhận

Để minh họa, ta tạo bản làm việc và **đánh dấu** giá trị ngoài miền thành missing sau khi đã ghi nhận mặt nạ lỗi. Trong thực tế, chỉ làm điều này sau khi xác minh quy tắc miền và lưu log:

```python
analysis_df = df.copy(deep=True)

for column, mask in invalid_masks.items():
    analysis_df.loc[mask, column] = np.nan

# "unknown" được giữ để điều tra; chỉ chuyển nếu từ điển dữ liệu
# xác nhận đó là mã không xác định tương đương missing.
allowed_plans = {"basic", "pro", "premium"}
invalid_plan = (
    analysis_df["plan"].notna()
    & ~analysis_df["plan"].isin(allowed_plans)
)

# Tính IQR trên các giá trị sessions còn hợp lệ theo miền.
values = analysis_df["sessions_7d"].dropna()
q1, q3 = values.quantile([0.25, 0.75])
iqr = q3 - q1
lower = q1 - 1.5 * iqr
upper = q3 + 1.5 * iqr

candidate_outlier = (
    analysis_df["sessions_7d"].notna()
    & ~analysis_df["sessions_7d"].between(lower, upper)
)

print("Hàng rào IQR:", lower, upper)
print(analysis_df.loc[
    candidate_outlier, ["student_id", "sessions_7d"]
])
```

`S05` có 42 phiên, là **ứng viên ngoại lệ theo IQR** trong mẫu nhỏ này. Nhưng giá trị đó vẫn nằm trong miền hợp lệ đã quy định; cần xác minh log hoạt động, phiên lặp, cách đếm và khả năng đây là học viên có hành vi đặc biệt. Có thể giữ nguyên nếu đúng, hoặc sửa nếu xác nhận lỗi nguồn.

### 7.5. Lập bảng sự kiện dữ liệu

Một cách đơn giản để không mất dấu các phát hiện là ghi log riêng:

```python
issues = []

for column, mask in parse_error_masks.items():
    for index in df.index[mask]:
        issues.append({
            "student_id": raw_df.loc[index, "student_id"],
            "column": column,
            "raw_value": raw_df.loc[index, column],
            "issue": "parse_error",
            "rule": "numeric_parse",
        })

for column, mask in invalid_masks.items():
    for index in df.index[mask]:
        issues.append({
            "student_id": df.loc[index, "student_id"],
            "column": column,
            "raw_value": df.loc[index, column],
            "issue": "invalid_domain",
            "rule": f"range_{column}",
        })

issue_log = pd.DataFrame(issues)
print(issue_log)
```

Ví dụ này minh họa cách ghi nhận **lỗi chuyển kiểu** và **giá trị ngoài miền**. Có thể bổ sung lỗi danh mục, vi phạm liên cột, bản ghi trùng và outlier candidate theo cùng schema. Trong dự án, nên ghi thêm thời điểm kiểm tra, phiên bản quy tắc và hành động đã được phê duyệt.

## 8. Đưa xử lý dữ liệu vào pipeline học máy

EDA có thể khám phá và báo cáo toàn bộ dữ liệu được phép kiểm tra, nhưng mọi tham số **được học từ phân phối dữ liệu** để phục vụ dự đoán phải được fit trên phần train trong từng lần đánh giá. Ví dụ: trung vị imputation, mode, ngưỡng IQR học từ mẫu, chuẩn hóa, encoding và chọn đặc trưng.

Một pipeline scikit-learn cho cột số và phân loại:

```python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_features = [
    "sessions_7d",
    "completion_rate_30d",
    "age",
    "days_since_last_activity",
]
categorical_features = ["plan"]

numeric_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(
        strategy="median",
        add_indicator=True,
    )),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(transformers=[
    ("numeric", numeric_pipeline, numeric_features),
    ("categorical", categorical_pipeline, categorical_features),
])

model = Pipeline(steps=[
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# X_train, y_train và X_test, y_test phải được tách trước.
# Dữ liệu đã xác minh lỗi miền; giá trị không hợp lệ được xử lý
# theo quy tắc đã phê duyệt, không tự động coi mọi outlier là lỗi.
model.fit(X_train, y_train)
y_pred = model.predict(X_test)
```

`SimpleImputer(add_indicator=True)` thêm cờ cho những cột có missing khi fit. `OneHotEncoder(handle_unknown="ignore")` tránh lỗi khi test có hạng mục chưa thấy trong train, nhưng không có nghĩa hạng mục lạ tự động hợp lệ; cần kiểm tra schema và log category drift riêng.

Trong cross-validation, dùng nguyên pipeline làm estimator để mọi bước fit trong từng fold. Nếu tính ngưỡng IQR hoặc MAD từ dữ liệu để winsorize/loại bỏ điểm, hãy đóng gói logic đó thành transformer được fit trên train, rồi áp dụng cùng tham số cho validation/test. Các quy tắc miền cố định từ nghiệp vụ có thể kiểm tra độc lập, nhưng không được học cận từ test.

**Không đưa `student_id` làm đặc trưng số chỉ vì nó có trong bảng.** Mã định danh thường không có ý nghĩa đo lường và có thể khiến mô hình ghi nhớ cá thể. Chỉ giữ nếu có lý do nghiệp vụ rõ ràng và phương pháp mã hóa hợp lệ.

## 9. Quyết định xử lý ngoại lệ: giữ, sửa, giới hạn hay loại?

Sau khi xác minh, có nhiều lựa chọn. Không có lựa chọn mặc định tốt nhất.

| Hành động | Khi nào cân nhắc | Ví dụ |
| --- | --- | --- |
| Giữ nguyên | Giá trị hợp lệ, là sự kiện thật | Học viên có 42 phiên do học tăng cường |
| Sửa theo nguồn gốc | Xác định được lỗi và có giá trị đúng từ nguồn tin cậy | Giây bị ghi nhầm thành mili giây |
| Đánh dấu missing | Giá trị sai không thể khôi phục nhưng quan sát còn hữu ích | Số đo cảm biến bị lỗi |
| Winsorize/capping | Cần hạn chế ảnh hưởng của đuôi cực đoan và có cơ sở | Giới hạn ở phân vị đã chọn từ train |
| Biến đổi | Phân phối lệch và phép biến đổi phù hợp ngữ nghĩa | Log thời lượng dương |
| Dùng mô hình/metric robust | Muốn giảm nhạy cảm với điểm cực đoan | Median, Huber loss, robust scaler |
| Loại bản ghi | Xác nhận bản ghi sai hoặc không thuộc quần thể mục tiêu | Bản ghi test giả do lỗi đồng bộ |

### 9.1. Winsorization và capping

Winsorization thay các giá trị vượt ngưỡng bằng ngưỡng đã chọn. Ví dụ capping ở phân vị 1% và 99%:

\[
x_i^{cap}=\min(U,\max(L,x_i)).
\]

Cách này giữ số hàng nhưng thay đổi thông tin ở đuôi. Ngưỡng phải được học trên train, lưu lại và áp dụng nhất quán. Nếu đuôi chứa sự kiện có ý nghĩa (gian lận, tải đỉnh, người dùng đặc biệt), capping có thể xóa mất tín hiệu quan trọng.

### 9.2. Biến đổi phân phối

Với dữ liệu dương lệch phải, `log1p(x)` có thể nén đuôi dài. Nhưng:

- Không áp dụng trực tiếp cho giá trị âm nếu chưa xác định cách xử lý.
- Biến đổi phải phù hợp đơn vị và ý nghĩa.
- Cần lưu phép biến đổi để dùng giống nhau lúc suy luận.
- Một số mô hình cây ít cần chuẩn hóa/biến đổi đơn điệu như mô hình dựa trên khoảng cách hoặc tuyến tính.

### 9.3. Dùng thuật toán robust

Một số mô hình/ước lượng ít nhạy với ngoại lệ hơn, ví dụ median imputation, `RobustScaler`, hồi quy với Huber loss hoặc cây quyết định. “Robust” không có nghĩa miễn nhiễm với dữ liệu sai; ngoại lệ vẫn có thể gây sai quy tắc phân nhánh, làm lệch đánh giá hoặc đại diện cho lỗi nghiêm trọng.

## 10. Dữ liệu thiếu và ngoại lệ trong chuỗi thời gian

Dữ liệu theo thời gian có một số đặc thù:

- **Khoảng trống liên tiếp:** hệ thống ngừng ghi nhận trong một khoảng.
- **Mất theo chu kỳ:** thiết bị chỉ ghi vào giờ làm việc hoặc cuối tuần.
- **Đột biến thật:** sự kiện lớn, chiến dịch hoặc thay đổi sản phẩm.
- **Đổi quy trình đo:** đơn vị, thiết bị hoặc định nghĩa chỉ số thay đổi từ một ngày nhất định.
- **Trễ dữ liệu:** một bản ghi đến muộn, khiến snapshot tại thời điểm dự đoán không có dữ liệu đó.

Một vài quy tắc:

1. Sắp xếp theo thời gian và xác định tần suất kỳ vọng trước khi tính số điểm thiếu.
2. Không dùng thông tin tương lai để điền missing ở thời điểm dự đoán quá khứ.
3. Forward-fill chỉ khi giá trị trước đó có ý nghĩa tiếp tục và có giới hạn khoảng trống hợp lý.
4. Nội suy hai phía có thể dùng cho phân tích mô tả sau sự kiện, nhưng có thể gây leakage trong bài toán dự báo online.
5. So sánh với mùa vụ/chu kỳ tương ứng, không dùng một ngưỡng toàn cục cho mọi giờ/ngày nếu hành vi thay đổi theo chu kỳ.
6. Phân biệt thời điểm sự kiện xảy ra với thời điểm hệ thống ghi nhận sự kiện.

Ví dụ, nếu dự báo số phiên trong tuần tới tại cuối tuần này, đặc trưng chỉ được dùng dữ liệu đã sẵn có ở cuối tuần. Không được dùng giá trị cập nhật muộn sau ngày dự báo rồi gọi đó là thông tin lịch sử.

## 11. Kiểm tra lại sau xử lý và lưu vết

Một quy trình EDA tốt nên có **báo cáo trước–sau**:

| Chỉ số | Trước xử lý | Sau xử lý | Cần giải thích |
| --- | --- | --- | --- |
| Số hàng | ... | ... | Có hàng bị loại không? Vì sao? |
| Số cột | ... | ... | Có cột bị bỏ/thêm không? |
| Missing theo cột | ... | ... | Đã điền hay đánh dấu? |
| Giá trị ngoài miền | ... | ... | Đã sửa theo quy tắc nào? |
| Outlier candidate | ... | ... | Bao nhiêu điểm được giữ/sửa/loại? |
| Bản ghi trùng | ... | ... | Khóa và quy tắc hợp nhất? |
| Phân phối đặc trưng | ... | ... | Có làm biến dạng đuôi/phương sai không? |

Nên lưu:

- Bản dữ liệu thô bất biến hoặc tham chiếu tới nguồn gốc.
- Mã xử lý và phiên bản quy tắc.
- Log bản ghi/cột bị đánh dấu cùng lý do.
- Thống kê fit từ train (median, category mapping, ngưỡng).
- Báo cáo dữ liệu bị loại, sửa hoặc winsorize.
- Thời điểm chạy và phiên bản schema.

Khi dữ liệu mới đi vào hệ thống, các quy tắc có thể chạy lại để phát hiện **data quality drift**: tỷ lệ thiếu tăng, category mới xuất hiện, phân phối dịch chuyển hoặc số giá trị ngoài miền tăng bất thường. Một ngưỡng thống kê được fit từ train không nên âm thầm tự thay đổi ở production nếu chưa có quy trình kiểm soát.

## 12. Những ngộ nhận cần tránh

1. **“Ngoại lệ là dữ liệu sai.”** Ngoại lệ chỉ khác biệt về thống kê; cần xác minh ngữ nghĩa.
2. **“Số 0 luôn là missing.”** 0 có thể là một kết quả thật và quan trọng.
3. **“Thiếu dưới 5% thì cứ xóa.”** Mức độ ảnh hưởng còn phụ thuộc cơ chế thiếu, nhóm bị ảnh hưởng và mục tiêu.
4. **“Điền trung bình là đủ.”** Cách này có thể giảm phương sai và phá quan hệ giữa các biến.
5. **“MAR có thể được chứng minh chỉ bằng dữ liệu quan sát.”** Cơ chế thiếu cần giả định và kiến thức bổ sung; MNAR đặc biệt khó phân biệt.
6. **“IQR 1,5 là luật tự nhiên.”** Đây là hàng rào sàng lọc, không phải quy tắc hợp lệ cho mọi phân phối.
7. **“Giá trị ngoài miền chỉ cần clip về biên.”** Cần điều tra đơn vị và nguồn; clip có thể che lỗi.
8. **“Có thể tính median/scaler/ngưỡng trên cả train và test.”** Đây là leakage trong đánh giá thông thường.
9. **“Mọi bản ghi trùng đều phải xóa.”** Có thể grain dữ liệu cho phép nhiều hàng cùng khóa một phần.
10. **“Xử lý sạch dữ liệu đồng nghĩa mô hình sẽ tốt.”** Vẫn cần kiểm tra đặc trưng, nhãn, chia tập, sai số và phân phối tương lai.

## 13. Bài tập thực hành

### Bài 1 — Phân loại vấn đề

Một bảng học viên có các giá trị:

- `sessions_7d = 0`;
- `age = -2`;
- `completion_rate = 1.3`;
- `plan = "premium_plus"` trong khi schema chỉ cho `basic`, `pro`, `premium`;
- `income = 250000000` trong khi phần lớn bản ghi dưới 20 triệu.

Với từng giá trị, hãy phân loại thành **hợp lệ**, **invalid** hoặc **outlier candidate**. Nêu dữ kiện cần xác minh trước khi xử lý.

### Bài 2 — Tính hàng rào IQR

Một đặc trưng có `Q_1=10` và `Q_3=18`.

- Tính IQR, hàng rào dưới và trên theo quy tắc 1,5 IQR.
- Giá trị 31 có phải ứng viên ngoại lệ không?
- Có thể kết luận giá trị 31 là lỗi không? Vì sao?

### Bài 3 — Cơ chế thiếu

Một hệ thống khảo sát cho thấy người có mức hài lòng thấp thường bỏ trống câu hỏi “Bạn có giới thiệu khóa học không?”. Các biến như gói học và thời gian sử dụng đều được quan sát.

- Cơ chế thiếu nào có thể phù hợp?
- Vì sao chỉ xem tỷ lệ thiếu theo gói học chưa đủ kết luận MCAR/MAR/MNAR?
- Nêu một cách kiểm tra hoặc phân tích độ nhạy cần bổ sung.

### Bài 4 — Phát hiện lỗi liên cột

Một bảng có `start_date`, `end_date`, `status`. Quy tắc nghiệp vụ: nếu `status = "completed"` thì cả hai ngày phải có, và `end_date >= start_date`.

Hãy viết điều kiện logic phát hiện bản ghi không hợp lệ và đề xuất cách lưu log trước khi sửa.

### Bài 5 — Ngăn leakage

Một nhóm tính trung vị, ngưỡng IQR và chuẩn hóa trên toàn bộ dữ liệu, sau đó mới chia train/test.

- Vì sao đây là leakage?
- Hãy mô tả thứ tự đúng.
- Nếu dùng cross-validation, các tham số trên cần được fit ở đâu?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:**

- `sessions_7d = 0`: có thể hợp lệ, không có phiên trong 7 ngày là thông tin thật.
- `age = -2`: invalid theo miền tuổi.
- `completion_rate = 1.3`: invalid nếu schema quy định tỷ lệ 0–1; nếu nguồn lưu 0–100 thì cần kiểm tra đơn vị trước.
- `plan = "premium_plus"`: category ngoài schema, cần xác minh đây là gói mới hay lỗi mã hóa. Nếu gói mới thật, cập nhật schema và quy trình; không tự đổi thành `premium`.
- `income = 250000000`: outlier candidate, chưa đủ bằng chứng là invalid; cần kiểm tra đơn vị, dấu thập phân, nhóm và nguồn xác thực.

**Bài 2:** `IQR=18-10=8`. Hàng rào dưới `10-1,5(8)=-2`; hàng rào trên `18+1,5(8)=30`. Giá trị 31 vượt 30 nên là ứng viên ngoại lệ. Không thể kết luận lỗi nếu chưa biết phân phối, đơn vị và ý nghĩa thực tế.

**Bài 3:** Có thể là **MNAR** nếu việc bỏ trống phụ thuộc vào chính mức hài lòng chưa quan sát. Nếu sau khi điều kiện hóa trên gói học, thời gian dùng và biến quan sát khác, cơ chế thiếu độc lập với giá trị hài lòng thì mô hình MAR có thể phù hợp. Tỷ lệ thiếu theo gói chỉ cho thấy quan hệ với biến quan sát; không loại trừ phụ thuộc vào giá trị chưa quan sát. Có thể bổ sung câu hỏi follow-up, biến phụ trợ, phân tích độ nhạy hoặc mô hình cơ chế phản hồi.

**Bài 4:** Bản ghi completed không hợp lệ nếu `start_date` hoặc `end_date` thiếu, hoặc cả hai có nhưng `end_date < start_date`. Ghi `record_key`, các giá trị thô, rule ID, thời điểm và hành động đề xuất vào issue log; chỉ sửa khi có nguồn xác thực.

**Bài 5:** Thống kê toàn bộ dữ liệu đã sử dụng phân phối test để học median, ngưỡng và scale. Đúng là chia tập trước; fit imputer/ngưỡng/scaler trên train rồi transform validation/test bằng tham số train. Trong cross-validation, các bước phải nằm trong pipeline và được fit riêng ở **phần train của từng fold**.

</details>

## 14. Bảng kiểm trước khi đưa dữ liệu vào mô hình

- [ ] Đã xác định đơn vị quan sát, khóa và thời điểm chốt của từng hàng.
- [ ] Đã đọc từ điển dữ liệu, kiểu dữ liệu, đơn vị và miền hợp lệ.
- [ ] Đã nhận diện các mã thiếu và phân biệt chúng với giá trị 0 hoặc mã nghiệp vụ thật.
- [ ] Đã ghi nhận lỗi chuyển kiểu trước khi coercion thành missing.
- [ ] Đã đo tỷ lệ thiếu theo cột, nhóm và thời gian.
- [ ] Đã xem xét MCAR/MAR/MNAR với kiến thức quy trình và giới hạn suy luận phù hợp.
- [ ] Đã kiểm tra ràng buộc đơn cột, liên cột, ngày giờ, danh mục và bản ghi trùng.
- [ ] Đã dùng IQR/MAD/biểu đồ để **đánh dấu ứng viên** ngoại lệ, không tự động xóa.
- [ ] Đã xác minh ngoại lệ với nguồn và chuyên gia nghiệp vụ trước khi sửa/loại.
- [ ] Đã lưu dữ liệu gốc, log lỗi, quy tắc và phiên bản xử lý.
- [ ] Đã fit imputer, scaler, ngưỡng học từ dữ liệu và encoding chỉ trên train hoặc train của từng fold.
- [ ] Đã đánh giá tác động trước–sau tới phân phối, số hàng, đặc trưng và chất lượng mô hình.
- [ ] Đã kiểm tra quy trình cho dữ liệu mới, dữ liệu trễ và thay đổi phân phối.

**Ghi nhớ:** Dữ liệu thiếu nói rằng **ta chưa quan sát được giá trị**; giá trị không hợp lệ nói rằng **giá trị vi phạm một quy tắc đã xác định**; ngoại lệ thống kê nói rằng **giá trị khác thường so với dữ liệu tham chiếu**. Hãy xác định nguyên nhân, lưu bằng chứng, kiểm tra theo ngữ nghĩa và xử lý trong pipeline không rò rỉ dữ liệu. EDA tốt giúp mô hình học từ dữ liệu có thể giải thích và giúp kết quả đánh giá phản ánh đúng tình huống triển khai.

