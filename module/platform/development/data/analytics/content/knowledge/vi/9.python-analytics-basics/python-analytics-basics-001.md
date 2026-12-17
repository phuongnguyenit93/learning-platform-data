# Tạo môi trường Python và chạy lại notebook từ đầu với bộ dữ liệu mẫu

Trong **DATA_ANALYTICS**, người phân tích chuyển câu hỏi kinh doanh thành kế hoạch dùng dữ liệu, khám phá bằng Python hoặc R, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ. Trước khi xây mô hình hoặc dashboard, cần có một nền tảng cơ bản: **môi trường Python rõ ràng, notebook chạy lại được từ trạng thái sạch và dữ liệu mẫu có thể kiểm chứng**.

Một notebook có thể hiển thị biểu đồ rất đẹp nhưng vẫn **không tái lập được**: một ô được chạy trước đó đã tạo biến mà người đọc không thấy, môi trường khác thiếu thư viện, đường dẫn chỉ đúng trên máy tác giả, hoặc kết quả được lưu từ một lần chạy cũ. Bài học thuộc chương **Python cho phân tích cơ bản** hướng dẫn từ khâu thiết lập môi trường đến việc khởi động lại kernel và chạy tất cả ô theo thứ tự.

Các dữ kiện về phiên truy cập, lượt chuyển đổi và giá trị đặt thuê trong bài là **dữ liệu giả định phục vụ học tập**, không phải số liệu của sản phẩm thực tế. Bài sử dụng Python/Jupyter; cách kiểm chứng tính tái lập cũng áp dụng về nguyên tắc với R Notebook và các môi trường phân tích khác.

## 1. Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Giải thích vai trò của **Python interpreter**, **virtual environment**, **package**, **Jupyter Notebook** và **kernel**.
2. Tạo môi trường ảo và cài các thư viện cần thiết mà không phụ thuộc gói trong môi trường Python chung.
3. Mở notebook bằng kernel phù hợp; kiểm tra interpreter và phiên bản thư viện ngay trong notebook.
4. Tạo **bộ dữ liệu mẫu trực tiếp trong notebook**, tránh yêu cầu tải tệp ngoài.
5. Kiểm tra dữ liệu, tính KPI tổng hợp và phân đoạn bằng pandas, đối chiếu với đáp án số học.
6. Thực hiện **Restart Kernel → Run All Cells**, phát hiện trạng thái ẩn và ghi lại thông tin cần để tái lập.

## 2. Phân biệt môi trường Python, notebook và kernel

| Thành phần | Chức năng | Vấn đề thường gặp |
| --- | --- | --- |
| **Python interpreter** | Chương trình thực thi mã Python; có phiên bản riêng | Máy có nhiều Python; lệnh terminal và notebook chạy hai bản khác nhau |
| **Virtual environment** (venv) | Môi trường cách ly các gói thư viện của một dự án | Gói được cài ở Python toàn cục, notebook lại dùng venv khác |
| **Package** | Thư viện cài qua trình quản lý gói, ví dụ pandas | Phiên bản khác làm thay đổi API hoặc kết quả định dạng |
| **Jupyter Notebook** | Giao diện tệp `.ipynb` gồm ô Markdown, mã và kết quả | Người học tưởng kết quả hiển thị cũ phản ánh mã hiện tại |
| **Kernel** | Tiến trình thực thi mã của notebook, giữ biến trong bộ nhớ | Ô chạy sai thứ tự vẫn có thể thành công nhờ biến còn sót |
| **Dependency lock/snapshot** | Danh sách phiên bản gói tại thời điểm môi trường chạy được | Không lưu phiên bản làm người khác khó tái lập |
| **Input dataset/snapshot** | Dữ liệu và phiên bản dùng cho phép tính | Dữ liệu nguồn thay đổi giữa hai lần chạy |

**Venv không phải kernel**: venv chứa Python cùng thư viện; kernel là tiến trình thực thi notebook. Một kernel có thể dùng interpreter ở một venv được đăng ký. **Notebook không tự mang theo toàn bộ thư viện**, và một tệp `.ipynb` có lưu output cũng không chứng minh các output đó vừa được tạo từ mã hiện tại.

Mục tiêu là thiết lập chuỗi có thể truy vết:

~~~text
Câu hỏi kinh doanh
        |
        v
Định nghĩa KPI + dữ liệu mẫu
        |
        v
Python trong venv + thư viện đã ghi phiên bản
        |
        v
Jupyter Notebook chọn đúng kernel
        |
        v
Ô nhập dữ liệu -> Kiểm tra -> Tổng hợp -> Đối chiếu -> Kết luận
        |
        v
Restart kernel + Run All thành công từ đầu
~~~

## 3. Chuẩn bị Python và thư mục thực hành

Bài học giả định người học có **Python 3**, quyền tạo thư mục làm việc và quyền cài gói vào môi trường ảo. Nên dùng một phiên bản Python đang được các thư viện lựa chọn hỗ trợ, ví dụ Python 3.11 hoặc 3.12; cần đối chiếu yêu cầu tương thích nếu đang dùng phiên bản khác. Không phải nâng cấp Python toàn hệ thống nếu công việc đang ổn định với phiên bản được dự án duyệt.

Cấu trúc dự án gợi ý:

~~~text
analytics-notebook-demo/
├── .venv/                     # Môi trường cục bộ, không đưa vào Git
├── analysis_demo.ipynb        # Notebook tạo và chạy trong Jupyter
└── requirements.lock.txt      # Snapshot gói sau khi kiểm tra chạy được
~~~

Các tên trên **chỉ là hướng dẫn người học tự thực hiện**, không phải những file có sẵn của module. Bài sẽ tạo dữ liệu bằng mã trong notebook nên **không yêu cầu CSV hay API bên ngoài**.

### 3.1. Tạo venv trên Windows PowerShell

Tại terminal trong thư mục thực hành:

~~~powershell
# Tạo môi trường ảo; dùng trình khởi chạy Python có sẵn trên Windows.
py -3 -m venv .venv

# Kích hoạt môi trường cho phiên PowerShell hiện tại.
.\.venv\Scripts\Activate.ps1

# Kiểm tra interpreter, rồi cập nhật công cụ cài gói.
python --version
python -m pip --version
python -m pip install --upgrade pip
~~~

Nếu hệ thống không cho chạy script kích hoạt, **không cần thay đổi chính sách bảo mật toàn máy** chỉ để học bài này. Có thể gọi trực tiếp interpreter ở venv:

~~~powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe --version
~~~

Các bước cài thư viện/đăng ký kernel phía sau khi không kích hoạt được venv phải dùng **cùng đường dẫn interpreter** thay cho `python`.

### 3.2. Tạo venv trên macOS/Linux

~~~bash
python3 -m venv .venv
source .venv/bin/activate

python --version
python -m pip --version
python -m pip install --upgrade pip
~~~

Nếu máy chưa có khả năng tạo venv, cần cài thành phần Python/venv bằng cách được hệ thống cho phép; tránh cài gói vào môi trường hệ thống thay cho việc xử lý nguyên nhân.

**Vì sao dùng `python -m pip`?** Cú pháp này yêu cầu pip được chạy bởi đúng interpreter tên `python` của phiên terminal hiện tại. Chỉ dùng `pip install` đôi khi trỏ sang pip của Python khác. Để chắc chắn hơn, kiểm tra đường dẫn Python và pip sau khi tạo venv.

### 3.3. Cài thư viện cho bài

Trong venv đã kích hoạt:

~~~bash
python -m pip install notebook ipykernel pandas matplotlib
python -m pip check
~~~

- `notebook`: giao diện notebook.
- `ipykernel`: cho phép interpreter được dùng làm kernel.
- `pandas`: xử lý bảng và tổng hợp KPI.
- `matplotlib`: vẽ biểu đồ ở phần tùy chọn.
- `pip check`: phát hiện một số xung đột yêu cầu phụ thuộc, **không phải** kiểm thử notebook.

Ở bước học thử, lệnh trên cài các phiên bản tương thích mà pip chọn **tại thời điểm thực hiện**; chưa phải khóa phiên bản. Khi đã chạy và xác nhận toàn bộ notebook, người học mới chốt snapshot thư viện ở phần 8 để có thể khôi phục môi trường tương ứng.

## 4. Đăng ký kernel và mở Jupyter Notebook

Từ terminal đang dùng **Python trong venv**:

~~~bash
python -m ipykernel install --user --name da-demo-venv --display-name "Python (Data Analytics Demo)"
python -m jupyter notebook
~~~

Trong giao diện Jupyter, tạo một notebook mới, ví dụ `analysis_demo.ipynb`, chọn kernel **Python (Data Analytics Demo)**. Nếu đã có notebook thì mở tệp đó và kiểm tra kernel trên giao diện. Tên hiển thị chỉ giúp nhận diện; **đường dẫn interpreter mới là bằng chứng kernel đang chạy đúng môi trường**.

Ghi chú: việc đăng ký kernel với `--user` tạo một khai báo kernel tại tài khoản người dùng. Nếu sau này xóa hoặc di chuyển venv, kernel cũ có thể vẫn hiện trong danh sách nhưng trỏ tới đường dẫn không còn tồn tại; cần đăng ký lại. Người học không nên chọn kernel chỉ theo tên nếu nhiều kernel trùng tên.

### Ô 1 — Kiểm tra runtime và thư viện

Tạo **code cell đầu tiên** với nội dung:

~~~python
import platform
import sys
from pathlib import Path

import pandas as pd
import matplotlib

print("Python:", platform.python_version())
print("Interpreter:", sys.executable)
print("Working directory:", Path.cwd())
print("pandas:", pd.__version__)
print("matplotlib:", matplotlib.__version__)

assert sys.version_info.major == 3
~~~

**Kết quả mong đợi:** in ra Python 3, một đường dẫn interpreter trỏ vào venv và các phiên bản gói **thực tế trên máy người học**. Không cố định số phiên bản trong bài vì môi trường có thể khác nhau.

Nếu `sys.executable` không trỏ vào venv mà bạn vừa tạo, dừng lại và chọn/đăng ký lại kernel. Việc cài pandas vào venv đúng nhưng notebook dùng kernel khác vẫn gây lỗi `ModuleNotFoundError` hoặc dùng phiên bản thư viện không mong muốn.

## 5. Tạo bộ dữ liệu mẫu ngay trong notebook

**Câu hỏi kinh doanh giả định:** trong ba ngày 01–03/11/2026, tỷ lệ **phiên truy cập có đặt thuê được xác nhận trong cùng phiên** là bao nhiêu? Hai kênh `organic` và `paid` khác nhau thế nào? Giá trị các đặt thuê được xác nhận cộng lại là bao nhiêu?

**Định nghĩa dữ liệu và KPI:**

- **Grain:** một dòng = một `session_id` duy nhất, không phải một sự kiện hay một người dùng.
- **Đối tượng:** 12 phiên truy cập đủ điều kiện, được chọn làm bộ dữ liệu mẫu tự tạo.
- **Thời gian:** `session_date` là **ngày nghiệp vụ đã quy về giờ Việt Nam**, không phải timestamp UTC cần chuyển múi giờ trong bài này.
- **Nhãn `converted`:** 1 nếu phiên có ít nhất một đặt thuê được xác nhận, 0 nếu không; mỗi phiên tối đa được đếm một lần ở tử số.
- **`booking_value_vnd`:** giá trị VND giả định gắn với phiên chuyển đổi; phiên không chuyển đổi có giá trị 0. Không đồng nhất số này với doanh thu kế toán hoặc tiền thực thu.
- **Nguồn:** dữ liệu khai báo ngay trong code cell, không tải bên ngoài. Đây **không phải mẫu ngẫu nhiên** hay dữ liệu dùng để suy rộng toàn bộ nền tảng.

### Ô 2 — Khai báo dữ liệu thô minh họa

~~~python
rows = [
    # session_id, date, channel, converted, booking_value_vnd
    ("S001", "2026-11-01", "organic", 1, 120_000),
    ("S002", "2026-11-01", "organic", 0, 0),
    ("S003", "2026-11-01", "paid",    1,  80_000),
    ("S004", "2026-11-01", "paid",    0, 0),
    ("S005", "2026-11-02", "organic", 1, 150_000),
    ("S006", "2026-11-02", "organic", 0, 0),
    ("S007", "2026-11-02", "paid",    0, 0),
    ("S008", "2026-11-02", "paid",    0, 0),
    ("S009", "2026-11-03", "organic", 1, 130_000),
    ("S010", "2026-11-03", "organic", 0, 0),
    ("S011", "2026-11-03", "paid",    1,  90_000),
    ("S012", "2026-11-03", "paid",    0, 0),
]

columns = [
    "session_id",
    "session_date",
    "channel",
    "converted",
    "booking_value_vnd",
]

df = pd.DataFrame(rows, columns=columns)
df["session_date"] = pd.to_datetime(
    df["session_date"], format="%Y-%m-%d"
)

print("So dong, so cot:", df.shape)
print(df.head(4).to_string(index=False))
~~~

**Kết quả kỳ vọng:** `df.shape` bằng `(12, 5)`; bốn dòng đầu lần lượt có ID S001–S004. Ngày được chuyển sang kiểu datetime của pandas; chỉ số này không tự chứa giờ/phút hoặc thông tin múi giờ. Trong hệ thống thật, cần định nghĩa quy tắc chuyển timestamp nguồn về ngày nghiệp vụ một cách tường minh.

### Ô 3 — Kiểm tra dữ liệu trước khi tính KPI

~~~python
assert df.shape == (12, 5)
assert df["session_id"].notna().all()
assert df["session_id"].is_unique
assert df["session_date"].notna().all()
assert df["channel"].notna().all()
assert df["channel"].isin(["organic", "paid"]).all()
assert df["converted"].isin([0, 1]).all()
assert df["booking_value_vnd"].notna().all()
assert (df["booking_value_vnd"] >= 0).all()

# Trong ví dụ, phiên không chuyển đổi không có giá trị đặt thuê.
assert df.loc[
    df["converted"] == 0, "booking_value_vnd"
].eq(0).all()

# Phiên chuyển đổi trong mẫu này đều có giá trị dương.
assert df.loc[
    df["converted"] == 1, "booking_value_vnd"
].gt(0).all()

print("PASS: 12 phien hop le, khong trung ID.")
~~~

Các `assert` giúp nhận ra dữ liệu mâu thuẫn với giả định của bài **ngay khi chạy lại từ đầu**. Trong dữ liệu thật, không mặc định mọi phiên chuyển đổi đều có giá trị dương: có thể có ưu đãi 100%, đơn thử nghiệm hoặc dữ liệu giá trị bị thiếu. Rule phải dựa trên định nghĩa kinh doanh thay vì sao chép mù từ ví dụ.

**Không dùng `dropna()` hoặc `drop_duplicates()` một cách tùy tiện** để làm các kiểm tra xanh. Nếu có lỗi, cần đếm, phân loại, tìm nguyên nhân và quyết định xử lý có lưu vết.

## 6. Tính KPI tổng thể và theo phân đoạn

**Tỷ lệ chuyển đổi phiên**:

\[
\text{Conversion rate}
=\frac{\text{Số phiên có converted = 1}}{\text{Tổng phiên đủ điều kiện}}\times100\%.
\]

Vì đã kiểm tra mỗi `session_id` có đúng một dòng, tử số có thể tính bằng `sum(converted)`, còn mẫu số bằng số phiên duy nhất.

### Ô 4 — KPI toàn bộ dữ liệu mẫu

~~~python
sessions = int(df["session_id"].nunique())
converted_sessions = int(df["converted"].sum())
booking_value_vnd = int(df["booking_value_vnd"].sum())

conversion_rate = converted_sessions / sessions

print("Tong phien:", sessions)
print("Phien chuyen doi:", converted_sessions)
print(f"Ty le chuyen doi: {conversion_rate:.2%}")
print(f"Tong gia tri dat thue: {booking_value_vnd:,} VND")

assert sessions == 12
assert converted_sessions == 5
assert booking_value_vnd == 570_000
assert abs(conversion_rate - 5 / 12) < 1e-12
~~~

**Kết quả kỳ vọng:**

~~~text
Tong phien: 12
Phien chuyen doi: 5
Ty le chuyen doi: 41.67%
Tong gia tri dat thue: 570,000 VND
~~~

Lưu ý đây chỉ là phép tổng hợp trên **12 phiên giả định**, không phải mức chuyển đổi ước lượng có khả năng đại diện cho lưu lượng thực. `booking_value_vnd` là tổng giá trị đặt thuê trong bộ dữ liệu mẫu, chưa tính hoàn tiền, chi phí hoặc quy tắc ghi nhận doanh thu.

### Ô 5 — Tổng hợp theo kênh

~~~python
by_channel = (
    df.groupby("channel", as_index=False)
      .agg(
          sessions=("session_id", "nunique"),
          converted_sessions=("converted", "sum"),
          booking_value_vnd=("booking_value_vnd", "sum"),
      )
      .sort_values("channel")
      .reset_index(drop=True)
)

by_channel["conversion_rate_pct"] = (
    100 * by_channel["converted_sessions"] / by_channel["sessions"]
)

print(by_channel.round({"conversion_rate_pct": 2}).to_string(index=False))

assert by_channel["sessions"].sum() == 12
assert by_channel["converted_sessions"].sum() == 5
assert by_channel["booking_value_vnd"].sum() == 570_000
assert set(by_channel["channel"]) == {"organic", "paid"}
~~~

**Bảng đối chiếu kỳ vọng:**

| channel | sessions | converted_sessions | booking_value_vnd (VND) | conversion_rate_pct |
| --- | ---: | ---: | ---: | ---: |
| organic | 6 | 3 | 400.000 | 50,00% |
| paid | 6 | 2 | 170.000 | 33,33% |
| **Tổng** | **12** | **5** | **570.000** | **41,67%** |

**Chú ý:** hàng Tổng ở bảng trên được tính lại bằng `(3+2)/(6+6)`, không phải lấy trung bình tỷ lệ hai nhóm nói chung. Trong ví dụ tình cờ hai nhóm đều có sáu phiên nên trung bình hai tỷ lệ cho cùng kết quả gần đúng; với số phiên khác nhau phải dùng **tổng tử số / tổng mẫu số**, tránh tính sai do trọng số.

### Ô 6 — Tổng hợp theo ngày

~~~python
by_day = (
    df.groupby("session_date", as_index=False)
      .agg(
          sessions=("session_id", "nunique"),
          converted_sessions=("converted", "sum"),
          booking_value_vnd=("booking_value_vnd", "sum"),
      )
      .sort_values("session_date")
)

by_day["conversion_rate_pct"] = (
    100 * by_day["converted_sessions"] / by_day["sessions"]
)

# Tạo chuỗi ngày chỉ để hiển thị, không làm thay đổi df gốc.
by_day["day"] = by_day["session_date"].dt.strftime("%Y-%m-%d")

print(by_day[[
    "day", "sessions", "converted_sessions",
    "booking_value_vnd", "conversion_rate_pct"
]].round({"conversion_rate_pct": 2}).to_string(index=False))

assert by_day["sessions"].sum() == sessions
assert by_day["converted_sessions"].sum() == converted_sessions
assert by_day["booking_value_vnd"].sum() == booking_value_vnd
~~~

**Kết quả kỳ vọng:**

| Ngày | Phiên | Chuyển đổi | Giá trị đặt thuê (VND) | Tỷ lệ |
| --- | ---: | ---: | ---: | ---: |
| 2026-11-01 | 4 | 2 | 200.000 | 50,00% |
| 2026-11-02 | 4 | 1 | 150.000 | 25,00% |
| 2026-11-03 | 4 | 2 | 220.000 | 50,00% |
| **Tổng** | **12** | **5** | **570.000** | **41,67%** |

Ba ngày chỉ minh họa thao tác nhóm theo thời gian; chưa đủ đánh giá mùa vụ, xu hướng lâu dài hoặc sự khác biệt có ý nghĩa thống kê.

### Ô 7 — Biểu đồ đơn giản (tùy chọn)

~~~python
import matplotlib.pyplot as plt

ax = by_channel.plot.bar(
    x="channel",
    y="conversion_rate_pct",
    legend=False,
    rot=0,
    title="Ty le chuyen doi theo kenh (du lieu gia dinh)",
)
ax.set_xlabel("Kenh")
ax.set_ylabel("Ty le chuyen doi (%)")
ax.set_ylim(0, 100)
plt.tight_layout()
plt.show()
~~~

Biểu đồ phải được đọc trong phạm vi **12 phiên giả định**. Không nên kết luận kênh organic **gây ra** chuyển đổi cao hơn paid từ vài quan sát không ngẫu nhiên. Cần thêm dữ liệu đủ đại diện, xem biến gây nhiễu, độ bất định và thiết kế đánh giá phù hợp nếu muốn ra quyết định phân bổ ngân sách.

## 7. Chạy lại notebook từ đầu: bước kiểm tra quan trọng nhất

Jupyter lưu **trạng thái Python trong kernel**. Ví dụ, nếu bạn chạy ô tạo `df`, sau đó sửa mã tạo `df` mà không chạy lại, ô KPI phía dưới có thể vẫn dùng dữ liệu cũ. Một notebook còn nhiều kết quả hiển thị không có nghĩa các kết quả phản ánh mã mới nhất.

**Quy trình kiểm tra từ trạng thái sạch:**

1. **Lưu notebook** để đảm bảo phiên bản mã hiện tại đã được ghi.
2. Trong giao diện Jupyter, chọn lệnh tương đương **Restart Kernel** và **Run All Cells** (tên menu có thể khác theo phiên bản). Không chỉ nhấn Run tại ô cuối.
3. Quan sát các ô chạy **theo thứ tự từ trên xuống**, không có `NameError`, `ModuleNotFoundError`, lỗi đọc file hay `AssertionError` bất ngờ.
4. Kiểm tra **output của Ô 1** vẫn trỏ đúng interpreter trong venv và các phiên bản đã dự kiến.
5. Đối chiếu Ô 4–6: **12 phiên, 5 chuyển đổi, 41,67%, 570.000 VND**; phân đoạn theo kênh và ngày khớp các bảng trên.
6. Lưu notebook sau khi chạy xong; ghi phiên bản môi trường/dữ liệu nếu bàn giao cho người khác.
7. Nếu có sửa mã hoặc dữ liệu, lặp lại quá trình **Restart + Run All** trước khi xem báo cáo là có thể tái lập.

**Restart Kernel** xóa biến trong bộ nhớ nhưng không nhất thiết xóa output đang lưu trong notebook. Vì vậy cần **chạy lại tất cả ô** và kiểm tra output/exception mới; khi nghi ngờ output cũ, dùng tùy chọn *Clear All Outputs* rồi chạy lại.

### Trạng thái ẩn thường biểu hiện thế nào?

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Ô KPI chạy được riêng lẻ nhưng FAIL sau Restart | Biến `df` được tạo ở một ô chưa chạy hoặc đã xóa | Đưa các bước import, tạo dữ liệu và biến vào thứ tự rõ |
| Cùng một ô cho hai kết quả | Biến bị sửa tại chỗ hoặc notebook chạy không theo thứ tự | Hạn chế thay đổi trạng thái; xây lại dữ liệu từ ô nguồn |
| `NameError: name 'by_channel' is not defined` | Ô tạo `by_channel` chưa thực thi | Kiểm tra thứ tự ô, chạy lại từ đầu |
| `ModuleNotFoundError: No module named 'pandas'` | Kernel không dùng môi trường đã cài thư viện | So `sys.executable`, chọn kernel và cài đúng venv |
| Notebook thiếu dữ liệu đầu vào | Dùng file cục bộ ở đường dẫn riêng của tác giả | Dùng dữ liệu inline của bài hoặc đường dẫn tương đối và bộ dữ liệu có version |
| Kết quả trước/sau chạy lại khác nhau | Dữ liệu/API thay đổi, dùng ngẫu nhiên không cố định, hoặc phiên bản thư viện khác | Chốt snapshot và seed khi cần; ghi môi trường và kiểm thử |

**Tránh phụ thuộc vào “Execution count”** để đo thứ tự logic: các số `In [3]`, `In [8]` chỉ cho thấy thứ tự thực thi ở kernel đã chạy, không thay thế cấu trúc tuyến tính của notebook.

## 8. Lưu phiên bản thư viện để người khác khôi phục môi trường

Sau khi notebook chạy lại thành công, quay về terminal **đang dùng venv đúng**, lưu danh sách gói:

~~~bash
python -m pip freeze > requirements.lock.txt
python -m pip check
~~~

`requirements.lock.txt` là snapshot phiên bản package **thực tế đã cài**. Tên file chỉ là ví dụ; `pip freeze` không ghi riêng bản Python/OS, dữ liệu đầu vào hay cấu hình hệ thống. Cần ghi thêm ít nhất **phiên bản Python**, hệ điều hành nếu có phụ thuộc, phiên bản notebook, source snapshot và các bước tái tạo.

Muốn tạo lại trong một venv trống, sau khi tạo và kích hoạt venv mới:

~~~bash
python -m pip install -r requirements.lock.txt
python -m pip check
python -m ipykernel install --user --name da-demo-venv --display-name "Python (Data Analytics Demo)"
python -m jupyter notebook
~~~

Đăng ký kernel trùng tên có thể cập nhật khai báo cũ. Nếu người học có nhiều dự án, nên chọn tên kernel riêng để không vô tình trỏ notebook dự án khác sang môi trường mới.

**Giới hạn của `pip freeze`:** file đóng băng phiên bản thư viện nhưng không bảo đảm mọi package có thể cài lại trên một Python/OS/kiến trúc khác, hoặc một nguồn package đã bị xóa. Trong dự án dài hạn, nên lưu Python version, cách dựng môi trường, phiên bản dữ liệu, kho gói và kiểm thử thực thi tự động; cần mức bảo đảm cao hơn có thể cân nhắc giải pháp khóa phụ thuộc/đóng gói môi trường phù hợp tổ chức.

### Bảo vệ kho mã và dữ liệu

- Không đưa thư mục `.venv/`, khóa API, mật khẩu, token hoặc dữ liệu cá nhân thô vào Git/notebook chia sẻ.
- Nếu dùng tệp ngoài trong bài tập khác, ưu tiên đường dẫn tương đối từ vị trí dự án và ghi bản/snapshot dữ liệu.
- Nếu dữ liệu được lấy qua API, ghi ngày truy xuất và các tham số lọc; **không** mặc định API hôm nay trả dữ liệu như hôm trước.
- Nếu có lấy mẫu hoặc khởi tạo mô hình ngẫu nhiên, đặt seed trong code (ví dụ bộ tạo số ngẫu nhiên riêng) và nhớ rằng seed **không thay thế** khóa phiên bản thư viện hoặc đảm bảo kết quả tuyệt đối trên mọi phần cứng.

### Mẫu thông tin bàn giao môi trường

~~~text
PROJECT: analytics-notebook-demo
NOTEBOOK: analysis_demo.ipynb
PYTHON_VERSION: xem trong Ô 1
INTERPRETER: sys.executable của kernel đang dùng
DEPENDENCIES: requirements.lock.txt
DATA_SOURCE: 12 phiên giả định tạo trực tiếp ở Ô 2
DATA_GRAIN: 1 dòng / session_id
TIME_SCOPE: 2026-11-01 đến 2026-11-03, ngày địa phương
METRIC: converted_sessions / eligible_sessions
REPRODUCE: tạo venv -> cài gói -> chọn kernel -> Restart & Run All
EXPECTED: 12 phiên, 5 chuyển đổi, 41.67%, 570000 VND
LAST_VERIFIED: người thực hiện điền sau khi thực sự chạy lại
KNOWN_LIMITATIONS: dữ liệu minh họa, không suy rộng, không chứng minh nhân quả
~~~

Không điền “đã kiểm chứng” hoặc ngày xác minh khi chưa thực sự chạy lệnh trên môi trường được bàn giao.

## 9. Tự kiểm tra trước khi coi notebook hoàn tất

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| **Môi trường đúng** | `sys.executable` trỏ tới Python mong muốn; thư viện import được |
| **Độc lập với trạng thái cũ** | Restart Kernel → Run All Cells không lỗi |
| **Dữ liệu tự chứa** | 12 dòng được sinh từ Ô 2; không dùng tệp riêng hoặc kết nối mạng |
| **Grain đúng** | `session_id` duy nhất, không null; chuyển đổi là 0/1 |
| **KPI tính lại được** | Tổng phiên 12, chuyển đổi 5, tỷ lệ 41,67% |
| **Đối soát phân khúc** | Organic 6/3; Paid 6/2; tổng tử số, mẫu số, giá trị khớp |
| **Đối soát theo ngày** | Các giá trị 200.000 + 150.000 + 220.000 = 570.000 VND |
| **Ghi nhận phiên bản** | Có bản ghi Python version và phiên bản package |
| **Giới hạn suy luận** | Ghi dữ liệu giả định, không dùng p-value hoặc dự báo từ 12 dòng |

Bằng chứng ở đây là **đầu ra mong đợi để người học tự xác nhận khi thực hành**; việc chỉ đọc bài này chưa đồng nghĩa môi trường của từng người đã đạt các tiêu chí.

## 10. Bài tập thực hành

**Bài 1 — Kernel khác môi trường:** Một người cài pandas thành công trong terminal nhưng notebook vẫn báo `ModuleNotFoundError`. Hãy nêu các bước kiểm tra để phát hiện interpreter/kernelspec không phù hợp, không cài lại toàn bộ máy.

**Bài 2 — Thêm phiên nhưng vẫn tái lập:** Giữ nguyên mọi dữ liệu mẫu; thêm một phiên `S013` vào ngày 03/11/2026, kênh `paid`, `converted=1`, `booking_value_vnd=60_000`. Những giá trị nào ở Ô 3–6 cần thay đổi? Sửa assertion 12 dòng thành 13 dòng, rồi Restart + Run All.

**Bài 3 — Lỗi số liệu theo nhóm:** Một đồng nghiệp tính KPI bằng cách lấy trung bình tỷ lệ chuyển đổi organic và paid. Khi hai kênh có số phiên khác nhau, phép tính ấy có còn đúng không? Viết công thức tổng hợp đúng.

**Bài 4 — Trạng thái ẩn:** Bạn xóa Ô 2 nhưng giữ output được lưu của Ô 5; nhìn dashboard vẫn có bảng phân kênh. Notebook có được xem là tái lập không? Cần thực hiện bước gì?

**Bài 5 — Dữ liệu kinh doanh:** Từ 12 phiên giả định, một quản lý đề nghị tăng ngân sách organic vì tỷ lệ của organic là 50%, cao hơn paid 33,33%. Cần chỉ rõ những giới hạn nào trước khi đưa ra khuyến nghị?

### Đáp án tự đối chiếu

1. **Bài 1:** Xem `sys.executable` trong notebook, `python -m pip --version` ở terminal, chọn lại kernel từ venv, đăng ký bằng `python -m ipykernel install` khi cần. Chỉ cài pandas vào interpreter thực sự dùng.
2. **Bài 2:** 13 phiên, 6 phiên chuyển đổi, tỷ lệ \(6/13\approx46{,}15\%\), tổng giá trị **630.000 VND**. Paid từ 6 phiên/2 chuyển đổi thành **7 phiên/3 chuyển đổi** (42,86%, tổng 230.000 VND); organic giữ nguyên 6/3. Ngày 03/11 thành **5 phiên, 3 chuyển đổi, 280.000 VND**. Các assert số lượng/tổng phải sửa theo dữ liệu mới, không tắt kiểm tra. Sau thay đổi, chạy sạch để xác nhận.
3. **Bài 3:** Không nói chung. Tính \(\sum \text{converted}/\sum \text{sessions}\) hoặc trung bình có trọng số bằng số phiên, không dùng trung bình số phần trăm chưa trọng số.
4. **Bài 4:** Không. Output lưu lại là dấu vết cũ, không có mã tạo dữ liệu. Khôi phục ô dữ liệu, làm sạch output khi cần, rồi Restart + Run All.
5. **Bài 5:** 12 phiên là ví dụ quá nhỏ, không lấy mẫu ngẫu nhiên; hai kênh có thể khác về loại người dùng, ý định, chi phí và khả năng mở rộng. Chỉ có tương quan mô tả, chưa có bằng chứng thay đổi ngân sách gây cải thiện. Cần thêm dữ liệu, giá trị kinh tế/kênh và thiết kế đánh giá phù hợp.

## Ghi nhớ

- **Môi trường và kernel phải trỏ cùng Python**: hãy kiểm tra bằng `sys.executable` thay vì tin vào tên kernel.
- **Notebook có output không có nghĩa chạy lại được**: chỉ tin vào kết quả sau Restart Kernel → Run All Cells và kiểm tra assertion.
- **Dữ liệu mẫu tự chứa** làm bài thực hành không phụ thuộc tải tệp; dữ liệu thật cần thêm snapshot, nguồn, quyền truy cập và định nghĩa.
- **Ghi phiên bản thư viện và cấu hình** để hỗ trợ tái lập, nhưng nhớ rằng `pip freeze` chỉ là một phần của môi trường.
- **Từ câu hỏi tới KPI phải giữ đúng grain và phạm vi**: nhóm đúng tử số/mẫu số, đối soát các chiều, không suy rộng hoặc kết luận nhân quả từ bộ dữ liệu quá nhỏ.

Tạo môi trường đúng và chạy notebook từ đầu một cách đáng tin là nền tảng cho mọi công việc DATA_ANALYTICS tiếp theo: dữ liệu có thể kiểm chứng, phép tính có thể tái lập và kết luận có giới hạn rõ ràng.
