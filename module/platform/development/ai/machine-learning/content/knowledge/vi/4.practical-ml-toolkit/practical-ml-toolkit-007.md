# Tổ chức notebook khám phá và script huấn luyện có thể lặp lại

Trong một dự án học máy, notebook rất hữu ích để đặt câu hỏi với dữ liệu, vẽ biểu đồ và thử giả thuyết nhanh. Tuy nhiên, nếu toàn bộ việc làm sạch dữ liệu, chia tập, huấn luyện và xuất mô hình chỉ tồn tại trong những ô lệnh được chạy thủ công, kết quả dễ phụ thuộc vào thứ tự chạy ô, trạng thái bộ nhớ hoặc những thao tác không được ghi lại.

Bài học thuộc chương **Công cụ thực hành** của module **AI_MACHINE_LEARNING**. Trong phạm vi module chuyển vấn đề thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu và đặc trưng, huấn luyện và so sánh mô hình ML cổ điển, phân tích sai số và khả năng khái quát hóa, bài này tập trung vào một kỹ năng nền: **dùng notebook để khám phá có kiểm soát, dùng script để tạo ra kết quả huấn luyện có thể kiểm tra và lặp lại**.

“Có thể lặp lại” không chỉ là đặt một random seed. Người khác cần biết **phiên bản dữ liệu, mã nguồn, môi trường, định nghĩa nhãn, cách chia tập, các bước tiền xử lý, cấu hình mô hình và phép đo** đã tạo nên kết quả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân công đúng vai trò của notebook khám phá, mã xử lý dùng lại, script huấn luyện và nơi lưu kết quả.
2. Tổ chức notebook chạy từ đầu tới cuối, tránh trạng thái ẩn và tránh kết luận dựa trên tập kiểm thử.
3. Thiết kế script huấn luyện nhận đầu vào từ tham số, chia dữ liệu đúng theo bài toán, đưa tiền xử lý vào pipeline và ghi lại kết quả.
4. Phân biệt **tái chạy được quy trình**, **tái tạo gần đúng kết quả** và **tái tạo giống hệt bit**.
5. Nhận diện rò rỉ dữ liệu, học thuộc tập kiểm thử, phụ thuộc môi trường và những lý do làm mô hình không khái quát hóa.
6. Bàn giao một thí nghiệm ML với cấu hình, metric, mô hình, nhật ký và hướng dẫn thực thi đủ để người khác xác minh.

## 2. Notebook khám phá và script huấn luyện giải quyết hai nhu cầu

| Tiêu chí | Notebook khám phá (EDA) | Script/pipeline huấn luyện |
| --- | --- | --- |
| Câu hỏi chính | Dữ liệu đang có tính chất gì? Điều gì cần kiểm tra tiếp? | Từ đầu vào xác định, làm sao tạo kết quả có thể lặp lại? |
| Nhịp làm việc | Tương tác, thử nhanh, thay đổi cách nhìn. | Chạy tuần tự, tự động, có cấu hình và điểm kết thúc rõ. |
| Đầu ra | Bảng, biểu đồ, giả thuyết, quyết định xử lý dữ liệu. | Metric, model artifact, thông tin phiên chạy, báo cáo lỗi. |
| Trạng thái chương trình | Có thể phụ thuộc kernel và ô đã chạy nếu không quản lý. | Mỗi lần chạy là một tiến trình mới với đầu vào tường minh. |
| Khả năng kiểm tra | Dễ bị quên ô, sửa tay, dùng biến còn sót. | Có thể chạy từ terminal, CI hoặc lịch tác vụ. |
| Khi thay đổi | Thêm câu hỏi khám phá và ghi nhận phát hiện. | Thay cấu hình/mã có kiểm soát; ghi phiên chạy mới. |

Một quy tắc thực hành: **notebook dùng để tìm hiểu và trình bày phát hiện; script dùng để tạo ra kết quả được sử dụng chính thức**. Không có nghĩa notebook không được huấn luyện thử; nó có thể thử nghiệm trên **tập huấn luyện/validation**. Khi một thử nghiệm trở nên cần thiết và phải lặp lại, đưa logic đó thành hàm hoặc script có kiểm thử phù hợp.

### 2.1. Những biểu hiện của quy trình khó lặp lại

- Notebook sử dụng biến được tạo ở ô phía dưới hoặc trong một phiên kernel cũ; “Run All” từ kernel mới cho kết quả khác hoặc lỗi.
- Dữ liệu được chỉnh trực tiếp bằng giao diện bảng tính rồi lưu đè, nhưng không ghi lại quy tắc chỉnh.
- Một ô gọi hàm chia dữ liệu ngẫu nhiên mà không ghi seed; ô khác gọi lại với thứ tự dữ liệu khác.
- Chuẩn hóa dữ liệu hoặc chọn đặc trưng trên **toàn bộ dữ liệu** trước khi chia train/test.
- Chọn thuật toán, ngưỡng và đặc trưng bằng cách xem đi xem lại điểm của tập test.
- Không lưu phiên bản thư viện, cấu hình hoặc dữ liệu đã dùng để tạo mô hình.
- Ghi đè cùng tên model và không biết kết quả nào tạo ra tệp hiện tại.

Những lỗi này có thể xảy ra cả khi mã lệnh không có lỗi cú pháp; vì vậy khả năng chạy được một lần **khác** với khả năng lặp lại đáng tin cậy.

## 3. Cấu trúc dự án tối giản, dễ mở rộng

Một cách bố trí tham khảo cho dự án Python sử dụng pandas và scikit-learn:

~~~text
ml-project/
├── README.md
├── requirements-lock.txt
├── configs/
│   └── baseline.yml
├── data/
│   ├── raw/                  # dữ liệu gốc, quản lý quyền truy cập
│   └── processed/            # đầu ra từ bước xử lý có mã nguồn
├── notebooks/
│   └── 01_explore_train.ipynb
├── src/
│   ├── features.py           # logic tạo đặc trưng dùng lại
│   ├── split.py              # logic chia tập và kiểm soát leakage
│   ├── train.py              # entrypoint có thể chạy từ terminal
│   └── evaluate.py           # metric và báo cáo sai số
├── tests/
│   └── test_features.py      # kiểm tra các quy tắc đặc trưng quan trọng
└── artifacts/
    └── run_001/
        ├── model.joblib
        ├── metrics.json
        └── manifest.json
~~~

Đây là **sơ đồ đề xuất**, không phải những file đã tồn tại sẵn. Với bài tập nhỏ, một file **train.py** có thể chứa toàn bộ logic; khi nhiều notebook hoặc script phải dùng chung quy tắc, tách **features.py**, **split.py** và **evaluate.py** để tránh các phiên bản tính toán khác nhau.

Nguyên tắc quan trọng:

- **Dữ liệu gốc nên bất biến**: nếu phải sửa lỗi, tạo bản dẫn xuất và lưu công thức sửa; không âm thầm thay dữ liệu đầu vào của một lần chạy cũ.
- **Dữ liệu nhạy cảm và model artifacts chứa thông tin nhạy cảm** phải ở nơi có quyền truy cập phù hợp; không mặc định commit vào Git.
- **Mã nguồn và cấu hình** được quản lý phiên bản; có thể truy ra commit và thay đổi cấu hình của từng lần chạy.
- **Artifacts** cần có tên phiên chạy duy nhất để tránh ghi đè. Cùng tên model trong hai lần chạy không bảo đảm hai model giống nhau.
- **Đường dẫn** nên được truyền qua đối số hoặc cấu hình, tránh phụ thuộc đường dẫn tuyệt đối trên máy người viết.
- **Đầu ra quan trọng** phải có khả năng được tạo lại từ dữ liệu, mã và cấu hình đã lưu.

### 3.1. Luồng dữ liệu đề xuất

~~~mermaid
flowchart TD
    A["Dữ liệu gốc và định nghĩa nhãn"] --> B["Kiểm tra schema, thời điểm, quyền sử dụng"]
    B --> C["Chốt train / validation / test"]
    C --> D["Notebook: khám phá trên train"]
    C --> E["Script: fit tiền xử lý trên train"]
    D --> F["Đề xuất đặc trưng, giả thuyết"]
    F --> E
    E --> G["Fit mô hình và chọn theo validation"]
    G --> H["Đánh giá test cuối cùng một lần theo quy trình"]
    H --> I["Metric + model + manifest + báo cáo sai số"]
~~~

Sơ đồ thể hiện một quy trình có kiểm soát. Trong thực tế, việc chốt cách chia tập diễn ra trước khi khám phá sâu để tránh vô tình thiết kế giải pháp riêng cho những quan sát thuộc tập test.

## 4. Thiết kế notebook khám phá đủ tin cậy

Notebook tốt là một báo cáo thí nghiệm có thể chạy lại, không chỉ là tập hợp các ô hiển thị đẹp.

### 4.1. Trật tự các phần trong notebook

1. **Thông tin mở đầu:** mục tiêu câu hỏi, phiên bản dữ liệu, định nghĩa nhãn, thời điểm quan sát và phạm vi.
2. **Thiết lập:** import, đường dẫn tương đối theo thư mục dự án, cấu hình hiển thị và seed nếu có thao tác ngẫu nhiên.
3. **Đọc và xác minh dữ liệu train:** số bản ghi, schema, kiểu dữ liệu, khóa trùng, thời gian, tỷ lệ thiếu, phân bố nhãn.
4. **Khám phá một biến và nhiều biến:** phân bố, ngoại lệ, mối liên hệ giữa đặc trưng và nhãn, mức thiếu dữ liệu.
5. **Kiểm tra nguy cơ leakage:** đặc trưng có tồn tại tại thời điểm quyết định không; giá trị tổng hợp có sử dụng thông tin tương lai không.
6. **Thử giả thuyết nhỏ:** biến đổi đặc trưng trên train, mô hình nền và kiểm chứng trên validation nếu đã được chốt.
7. **Ghi phát hiện và quyết định:** giả thuyết nào được chấp nhận/từ chối, bằng chứng, giới hạn và việc cần làm tiếp.

Ở mỗi hình/bảng nên ghi **đơn vị, mẫu dữ liệu, thời kỳ và ý nghĩa**. Ví dụ, “tỷ lệ thiếu trên 12.000 lượt ghi danh ở tập train” rõ ràng hơn “có nhiều dữ liệu thiếu”.

### 4.2. Những điều cần tránh trong notebook

**Không chạy các ô sai thứ tự.** Sau khi chỉnh sửa, khởi động kernel sạch và chạy tất cả ô theo thứ tự từ trên xuống; notebook phải chạy xong mà không phụ thuộc biến còn trong bộ nhớ.

**Không chỉnh dữ liệu bằng thao tác không có mã.** Nếu loại bản ghi ngoại lệ, viết quy tắc lọc và lưu số lượng bị loại kèm lý do.

**Không tính thống kê học được từ test.** Trung bình, độ lệch chuẩn, trung vị dùng bù thiếu, tập danh mục để one-hot và phép chọn đặc trưng phải được fit trên train, sau đó áp dụng nguyên trạng cho validation/test.

**Không vẽ nhãn của test để quyết định đặc trưng.** Việc khám phá test và điều chỉnh mô hình theo những phát hiện đó tạo ra một dạng tối ưu quá mức trên test, dù không hề gọi thao tác fit trên test.

**Không đặt bí mật trong notebook.** Token truy cập, khóa API, tài khoản cơ sở dữ liệu và đường dẫn mang thông tin riêng tư phải nằm trong hệ thống cấu hình bí mật phù hợp.

### 4.3. Ví dụ những ô khám phá đầu tiên

Giả sử bài toán là dự đoán học viên có hoàn thành đủ bài tập vào cuối ngày thứ 21 hay không, từ thông tin có tại cuối ngày thứ 7. Cột nhãn **not_completed_by_day21 = 1** nghĩa là **không đạt ngưỡng hoàn thành**, **0** nghĩa là đạt.

Đoạn notebook dưới đây dùng một tệp **chỉ chứa tập train** đã được phân chia từ trước. Đây là **tệp minh họa cần chuẩn bị**, không phải tệp do đoạn mã trong bài tự tạo:

~~~python
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path.cwd().parent  # nếu kernel chạy từ thư mục notebooks/
train_path = PROJECT_ROOT / "data" / "processed" / "train_only.csv"
train = pd.read_csv(train_path)

required = {
    "enrollment_id", "snapshot_date", "login_count_7d",
    "completed_tasks_7d", "course_type", "not_completed_by_day21"
}
assert required.issubset(train.columns), "Tập train thiếu cột bắt buộc"

display(train.shape)
display(train.dtypes)
display(train.isna().mean().sort_values(ascending=False))
display(train["not_completed_by_day21"].value_counts(normalize=True))
display(
    train.groupby("not_completed_by_day21")[
        ["login_count_7d", "completed_tasks_7d"]
    ].median()
)
~~~

Ở đây, **train_only.csv** phải được tạo bởi quy trình chia tập có kiểm soát, **không phải chọn ngẫu nhiên một phần dữ liệu trong notebook cho tiện**. Nếu chuyển thư mục chạy notebook, nên thay **PROJECT_ROOT** bằng cấu hình rõ ràng; Path.cwd().parent chỉ là giả định về cách khởi chạy để minh họa.

Một ô kết luận tốt có thể ghi:

> “Trong train của đợt dữ liệu này, học viên mang nhãn không hoàn thành có trung vị số đăng nhập thấp hơn. Đây là quan hệ mô tả, không chứng minh giảm số đăng nhập gây ra bỏ học. Cần thử một mô hình nền và kiểm tra trên validation.”

## 5. Chia tập trước, rồi mới học phép biến đổi

### 5.1. Vì sao cách chia tập là một phần của bài toán?

Không có cách chia train/validation/test đúng cho mọi ứng dụng:

| Tình huống | Cách chia nên cân nhắc | Lỗi cần phòng tránh |
| --- | --- | --- |
| Các bản ghi độc lập, không có trật tự thời gian đáng kể | Chia ngẫu nhiên, có thể phân tầng nhãn. | Dùng test nhiều lần để chọn mô hình. |
| Dự báo trên dữ liệu đến sau | Chia theo thời gian: train cũ → validation mới → test mới nhất. | Huấn luyện với thông tin chỉ xuất hiện sau thời điểm dự đoán. |
| Nhiều bản ghi thuộc cùng học viên/khách hàng/tài khoản | Chia theo nhóm, có thể kết hợp thời gian. | Một người xuất hiện ở cả train và test khiến đánh giá quá lạc quan. |
| Quan sát sát nhau có thông tin nhãn chồng lấn | Chừa khoảng cách thời gian (gap/purge) khi cần. | Nhãn hoặc dữ liệu chồng thời gian lọt từ giai đoạn sau vào giai đoạn trước. |

Với bài toán ngày 7 dự đoán kết quả ngày 21, nhãn chỉ hình thành **sau ngày 21**. Nếu mô phỏng hệ thống ra quyết định theo thời gian, cần cân nhắc chừa khoảng thời gian đủ để nhãn train đã thực sự quan sát được trước đợt validation. Kích thước gap phụ thuộc quy tắc ghi nhận kết quả và độ trễ hệ thống, không thể chọn từ tên thuật toán.

### 5.2. Các phép biến đổi dễ gây rò rỉ

Ví dụ sai:

~~~python
# SAI: chuẩn hóa bằng thống kê của cả train và test.
scaled_all = scaler.fit_transform(all_features)
X_train, X_test = split(scaled_all)
~~~

Cách đúng: chia tập trước; sau đó fit toàn bộ bước tiền xử lý chỉ trên train. Trong scikit-learn, dùng **Pipeline** để ràng buộc các bước:

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric = ["login_count_7d", "completed_tasks_7d"]
categorical = ["course_type"]

preprocess = ColumnTransformer([
    ("num", Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
    ]), numeric),
    ("cat", OneHotEncoder(handle_unknown="ignore"), categorical),
])

pipeline = Pipeline([
    ("preprocess", preprocess),
    ("model", LogisticRegression(max_iter=1000)),
])

# X_train, y_train và X_val đã được chia hợp lệ từ trước:
pipeline.fit(X_train, y_train)
val_probability = pipeline.predict_proba(X_val)[:, 1]
~~~

Đoạn mã giả định **X_train, y_train, X_val** đã có. Khi gọi fit trên train, bộ bù thiếu, thống kê chuẩn hóa, danh mục one-hot và trọng số mô hình chỉ được học trên train. Dự đoán validation tái sử dụng đúng những phép biến đổi đã học. Nếu dùng chọn đặc trưng, PCA, cân bằng mẫu hoặc target encoding, cần đặt các bước học dữ liệu đó **bên trong quá trình fit trên train hoặc bên trong từng fold của cross-validation**, tránh fit trước trên toàn bộ tập.

## 6. Ví dụ: một script huấn luyện có thể chạy độc lập

Ví dụ sau chứa các thành phần cơ bản của một lần chạy: dữ liệu đầu vào, kiểm tra schema, tách theo thời gian, gap tránh nhãn chưa có, pipeline, baseline, metric, manifest và model artifact.

### 6.1. Hợp đồng dữ liệu của ví dụ

Mỗi dòng là **một lượt ghi danh độc lập** trong khóa học, được chốt vào cuối ngày thứ 7. Đầu vào CSV dùng các cột:

| Cột | Ý nghĩa | Vai trò |
| --- | --- | --- |
| **enrollment_id** | Mã duy nhất của lượt ghi danh. | Kiểm tra trùng, xác định thứ tự khi đồng điểm; không đưa vào mô hình. |
| **snapshot_date** | Ngày chốt dữ liệu ở cuối ngày thứ 7, dạng YYYY-MM-DD. | Chia theo thời gian; không đưa trực tiếp vào mô hình minh họa. |
| **login_count_7d** | Số lần đăng nhập từ ngày 1 đến hết ngày 7. | Đặc trưng số. |
| **completed_tasks_7d** | Số bài tập hoàn thành đến hết ngày 7. | Đặc trưng số. |
| **course_type** | Loại khóa học đã biết ở ngày 7. | Đặc trưng phân loại. |
| **not_completed_by_day21** | 1 nếu không đạt ngưỡng bài tập bắt buộc ở cuối ngày 21; ngược lại 0. | Nhãn tương lai; **không đưa vào đặc trưng**. |

Một vài dòng **giả định để hình dung schema**:

~~~csv
enrollment_id,snapshot_date,login_count_7d,completed_tasks_7d,course_type,not_completed_by_day21
E001,2025-03-08,2,1,recorded,1
E002,2025-03-09,7,5,live,0
E003,2025-03-10,4,2,recorded,1
~~~

Ba dòng này **không đủ** để huấn luyện và chia theo thời gian; để chạy ví dụ cần bộ CSV thực tế có nhiều ngày chốt, đủ hai lớp ở mỗi phần đánh giá và số bản ghi lớn hơn hoặc bằng K ở cả validation/test. Nếu một học viên có nhiều lượt ghi danh hoặc các bản ghi chia sẻ thông tin, cần thay thiết kế chia tập bằng cách kiểm soát **nhóm học viên**; chỉ kiểm tra trùng **enrollment_id** là chưa đủ.

### 6.2. Script src/train.py

~~~python
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


TARGET = "not_completed_by_day21"
NUMERIC = ["login_count_7d", "completed_tasks_7d"]
CATEGORICAL = ["course_type"]
FEATURES = NUMERIC + CATEGORICAL
REQUIRED = ["enrollment_id", "snapshot_date", TARGET] + FEATURES


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_data(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    missing = sorted(set(REQUIRED) - set(frame.columns))
    if missing:
        raise ValueError(f"CSV thiếu cột: {missing}")
    if frame["enrollment_id"].isna().any():
        raise ValueError("enrollment_id không được rỗng")
    if frame["enrollment_id"].duplicated().any():
        raise ValueError("Một enrollment_id xuất hiện nhiều dòng")

    frame["snapshot_date"] = pd.to_datetime(
        frame["snapshot_date"], format="%Y-%m-%d", errors="raise"
    )
    for column in NUMERIC:
        frame[column] = pd.to_numeric(frame[column], errors="raise")
    frame["course_type"] = frame["course_type"].fillna("unknown").astype(str)

    labels = pd.to_numeric(frame[TARGET], errors="raise")
    if not labels.isin([0, 1]).all():
        raise ValueError("Nhãn phải là 0 hoặc 1, không được thiếu")
    frame[TARGET] = labels.astype(int)

    # Ổn định thứ tự khi nhiều hồ sơ có cùng điểm dự đoán.
    return frame.sort_values(
        ["snapshot_date", "enrollment_id"], kind="stable"
    ).reset_index(drop=True)


def split_chronologically(
    frame: pd.DataFrame, gap_days: int
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    days = pd.Index(frame["snapshot_date"].dt.normalize().unique()).sort_values()
    if len(days) < 15:
        raise ValueError("Cần ít nhất 15 ngày snapshot khác nhau")

    val_start = pd.Timestamp(days[int(len(days) * 0.60)])
    test_start = pd.Timestamp(days[int(len(days) * 0.80)])
    gap = pd.Timedelta(days=gap_days)
    train_before = val_start - gap
    val_before = test_start - gap

    train = frame[frame["snapshot_date"] < train_before].copy()
    val = frame[
        (frame["snapshot_date"] >= val_start)
        & (frame["snapshot_date"] < val_before)
    ].copy()
    test = frame[frame["snapshot_date"] >= test_start].copy()

    for name, part in [("train", train), ("validation", val), ("test", test)]:
        if part.empty or part[TARGET].nunique() != 2:
            raise ValueError(
                f"{name} rỗng hoặc thiếu một lớp nhãn; "
                "cần thêm dữ liệu, xem lại gap và cách chia"
            )

    boundaries = {
        "train_before": train_before.date().isoformat(),
        "val_start": val_start.date().isoformat(),
        "val_before": val_before.date().isoformat(),
        "test_start": test_start.date().isoformat(),
        "gap_days": gap_days,
    }
    return train, val, test, boundaries


def build_model(seed: int) -> Pipeline:
    numeric_pipeline = Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
    ])
    preprocess = ColumnTransformer([
        ("numeric", numeric_pipeline, NUMERIC),
        ("category", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
    ])
    return Pipeline([
        ("preprocess", preprocess),
        ("classifier", LogisticRegression(max_iter=1000, random_state=seed)),
    ])


def topk_stats(y_true, rank_score, k: int) -> dict:
    values = np.asarray(y_true, dtype=int)
    scores = np.asarray(rank_score, dtype=float)
    if k <= 0 or k > len(values):
        raise ValueError("top_k phải nằm từ 1 tới kích thước tập")
    if not np.isfinite(scores).all():
        raise ValueError("Điểm xếp hạng chứa NaN hoặc vô cực")

    # Với điểm bằng nhau, giữ thứ tự snapshot_date + enrollment_id.
    selected = np.argsort(-scores, kind="stable")[:k]
    hits = int(values[selected].sum())
    return {
        "n": len(values),
        "positive_count": int(values.sum()),
        "k": k,
        "true_positive_at_k": hits,
        "precision_at_k": hits / k,
        "recall_at_k": hits / int(values.sum()),
    }


def measure_model(y_true, probabilities, k: int) -> dict:
    result = topk_stats(y_true, probabilities, k)
    result["average_precision"] = float(
        average_precision_score(y_true, probabilities)
    )
    result["brier_score"] = float(
        brier_score_loss(y_true, probabilities)
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("artifacts"))
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--top-k", type=int, default=50)
    parser.add_argument("--gap-days", type=int, default=15)
    parser.add_argument("--evaluate-test", action="store_true")
    args = parser.parse_args()

    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run_id):
        parser.error("--run-id chỉ chứa chữ, số, dấu - hoặc _")
    if args.top_k < 1 or args.gap_days < 0:
        parser.error("--top-k >= 1 và --gap-days >= 0")

    frame = load_data(args.data)
    train, val, test, boundaries = split_chronologically(
        frame, args.gap_days
    )
    if args.top_k > min(len(val), len(test)):
        raise ValueError("top-k vượt số bản ghi ở validation/test")

    # Thống kê baseline chỉ được học từ train.
    train_login_median = train["login_count_7d"].median()
    if pd.isna(train_login_median):
        raise ValueError("Train không có giá trị login_count_7d hợp lệ")

    model = build_model(args.seed)
    model.fit(train[FEATURES], train[TARGET])
    val_proba = model.predict_proba(val[FEATURES])[:, 1]

    # Baseline nghiệp vụ: ưu tiên người ít đăng nhập.
    # Điểm âm dùng để xếp giảm dần; không coi đây là xác suất.
    val_baseline = -val["login_count_7d"].fillna(
        train_login_median
    ).to_numpy()

    metrics = {
        "validation": {
            "model": measure_model(val[TARGET], val_proba, args.top_k),
            "baseline": topk_stats(val[TARGET], val_baseline, args.top_k),
        }
    }

    if args.evaluate_test:
        # Chỉ kích hoạt khi đã chốt đặc trưng, mô hình và tiêu chí
        # theo validation. Không xem test rồi quay lại chọn mô hình.
        test_proba = model.predict_proba(test[FEATURES])[:, 1]
        test_baseline = -test["login_count_7d"].fillna(
            train_login_median
        ).to_numpy()
        metrics["test"] = {
            "model": measure_model(test[TARGET], test_proba, args.top_k),
            "baseline": topk_stats(test[TARGET], test_baseline, args.top_k),
        }

    output_dir = args.output / args.run_id
    output_dir.mkdir(parents=True, exist_ok=False)  # không ghi đè lần chạy cũ

    manifest = {
        "run_id": args.run_id,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "data_path": str(args.data),
        "data_sha256": sha256_file(args.data),
        "python_version": platform.python_version(),
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "scikit_learn_version": sklearn.__version__,
        "seed": args.seed,
        "features": FEATURES,
        "target": TARGET,
        "split": boundaries,
        "counts": {
            "train": len(train),
            "validation": len(val),
            "test": len(test),
        },
        "top_k": args.top_k,
        "evaluate_test": args.evaluate_test,
        "command_args": sys.argv[1:],
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (output_dir / "metrics.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    joblib.dump(model, output_dir / "model.joblib")
    print(json.dumps(metrics, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
~~~

**Phạm vi ví dụ:** đây là một **baseline huấn luyện**, chưa phải hệ thống vận hành hoàn chỉnh. Nó giả định các trường được xác minh và hợp lệ, không kiểm tra phân quyền dữ liệu, không giải bài toán nhiều lượt ghi danh trên cùng học viên, chưa làm nested CV hoặc dò siêu tham số, chưa đo chi phí và tác động thực tế của việc hỗ trợ. Với dữ liệu thật, mỗi giả định cần được kiểm tra theo problem brief.

Một vài điểm thiết kế đáng chú ý:

- **Không dùng enrollment_id hoặc snapshot_date làm đặc trưng** trong mô hình minh họa; mốc thời gian dùng để chia tập.
- **Sắp xếp ổn định** theo ngày và mã lượt ghi danh trước khi xếp top-K để giảm khác biệt do trường hợp đồng điểm.
- **Pipeline fit trên train**, rồi dùng chính phép biến đổi đó cho validation/test.
- **Validation được dùng để so sánh**; test chỉ được đánh giá khi truyền --evaluate-test, sau khi chốt lựa chọn. Chỉ chạy test khi đã định trước cách nghiệm thu, không thử đi thử lại để tìm điểm đẹp.
- **Gap 15 ngày là giả định bảo thủ** cho tình huống nhãn ngày 21, dự đoán ngày 7; cần thay theo độ trễ ghi nhận và thiết kế thực tế. Khoảng trống bị loại khỏi lần chạy nhằm tránh việc dùng nhãn của một ngày chưa có tại thời điểm đánh giá giai đoạn kế tiếp.
- **Average precision (AP)** phản ánh chất lượng xếp hạng theo các mức recall và thường có ích cho nhãn hiếm; **Brier score** đo sai số bình phương của xác suất dự đoán. AP không nên được trình bày như một kết quả về tác động của can thiệp.
- **Model artifact chỉ tải từ nguồn đáng tin cậy** vì các định dạng tuần tự hóa đối tượng Python như joblib/pickle có thể thực thi mã khi nạp.

### 6.3. Cách chạy trên một môi trường được kiểm soát

Ví dụ các lệnh ở thư mục gốc dự án, giả sử đã có **src/train.py** và CSV đúng schema:

~~~powershell
# Tạo môi trường ảo (ví dụ trên Windows PowerShell).
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pandas numpy scikit-learn joblib

# Chạy baseline; chọn top 50 vì mỗi tập đánh giá phải có >= 50 dòng.
.\.venv\Scripts\python.exe src/train.py --data data/raw/enrollments.csv --run-id baseline_001 --seed 42 --top-k 50 --gap-days 15

# Sau khi chốt cấu hình theo validation, đánh giá test đúng quy trình.
.\.venv\Scripts\python.exe src/train.py --data data/raw/enrollments.csv --run-id baseline_final_001 --seed 42 --top-k 50 --gap-days 15 --evaluate-test
~~~

Các lệnh này là **ví dụ hướng dẫn**, chưa được chạy hoặc kiểm chứng trên dữ liệu thực trong bài học. Nếu không có đủ ngày để chia hoặc có tập thiếu một trong hai lớp nhãn, script sẽ báo lỗi để người làm kiểm tra lại thiết kế dữ liệu. Không giải quyết lỗi này bằng cách âm thầm đưa nhãn từ tương lai vào train hoặc tùy tiện xáo trộn thời gian.

Sau khi xác nhận bộ thư viện hoạt động, cần **chốt phiên bản** trong một file lock được quản lý cùng dự án và có thể tạo lại môi trường. Chỉ chạy pip install không ghi phiên bản, như minh họa bước đầu ở trên, **chưa đủ** để tái lập môi trường về sau. Đối với dự án thực tế, có thể sử dụng công cụ khóa phụ thuộc phù hợp, môi trường ảo/container cố định, lưu phiên bản Python và thư viện; khi cần độ tin cậy cao hơn, ghi thêm hệ điều hành, kiến trúc phần cứng và phiên bản trình điều khiển.

Script tạo:

~~~text
artifacts/baseline_001/
├── manifest.json     # cấu hình, phân chia, phiên bản và hash dữ liệu
├── metrics.json      # điểm mô hình và baseline trên validation
└── model.joblib       # pipeline tiền xử lý và mô hình đã fit
~~~

Lần chạy **baseline_final_001** có thư mục khác và **metrics.json** có thêm phần test. Nếu cùng run-id đã tồn tại, script dừng thay vì ghi đè.

## 7. Tái chạy và tái lập: cần lưu gì?

### 7.1. Ba mức độ cần phân biệt

- **Có thể chạy lại (rerunnable):** có hướng dẫn và đủ tài nguyên để chạy toàn bộ quy trình mà không cần thao tác bí mật trong notebook.
- **Có thể tái lập kết quả (reproducible):** với dữ liệu, mã, cấu hình và môi trường đã biết, kết quả thu lại trùng khớp trong dung sai hoặc tiêu chí công bố.
- **Giống hệt đến từng bit (bitwise deterministic):** các tệp/giá trị nhị phân giống hoàn toàn; yêu cầu mạnh hơn, có thể bị ảnh hưởng bởi thuật toán song song, phần cứng, thư viện và định dạng lưu.

Một random seed cố định kiểm soát **một phần** tính ngẫu nhiên, không khóa mọi nguyên nhân làm kết quả thay đổi. Ví dụ, cùng seed nhưng khác phiên bản scikit-learn, khác dữ liệu đầu vào hoặc khác mã đặc trưng thì mô hình có thể khác.

### 7.2. Manifest tối thiểu cho mỗi lần chạy

| Trường cần ghi | Vì sao cần? |
| --- | --- |
| Mã lần chạy và thời gian UTC | Phân biệt các thí nghiệm, dễ đối chiếu log. |
| Mã nguồn/commit | Truy ra đúng logic tính toán; ví dụ script trên chưa tự lấy Git commit. |
| Đường dẫn định danh phiên dữ liệu + checksum/hash | Xác định có cùng tệp đầu vào hay không, không lộ dữ liệu qua log. |
| Phiên bản môi trường và các thư viện | Giảm khác biệt do API/thuật toán thay đổi. |
| Đặc trưng, nhãn, cách xử lý thiếu | Đảm bảo ý nghĩa bài toán và pipeline không đổi. |
| Chiến lược chia tập, ngày cutoff, nhóm, gap | Tránh vô tình đánh giá trên đối tượng hoặc thời điểm khác. |
| Seed và tham số mô hình | Cho phép tái chạy cấu hình đã dùng. |
| Metric, baseline, cách tính và tập đánh giá | Phân biệt cải thiện thực với chênh lệch cách đo. |
| Vị trí artifact và trạng thái chạy | Biết model nào ứng với kết quả nào. |

**manifest.json** trong script là mức **khởi đầu**. Nếu lưu ở một hệ thống dùng chung, thường cần bổ sung mã commit, checksum của file artifact, trạng thái thành công/thất bại, thông tin môi trường chính xác, quyền dữ liệu và nơi lưu dữ liệu phiên bản tương ứng. **Hash chỉ xác nhận tính đồng nhất của bytes**, không cho phép khôi phục dữ liệu nếu phiên bản cũ đã bị xóa.

### 7.3. Theo dõi thí nghiệm trong một bảng đơn giản

| Run ID | Nguồn dữ liệu | Chia tập | Mô hình | Precision@K trên validation | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| rule_001 | Dataset phiên bản D1 | Theo thời gian | Quy tắc ít đăng nhập | Chờ đo | Baseline nghiệp vụ. |
| logreg_001 | Dataset phiên bản D1 | Cùng ranh giới | Logistic regression | Chờ đo | Pipeline impute/scale/one-hot. |
| tree_001 | Dataset phiên bản D1 | Cùng ranh giới | Cây quyết định | Chờ đo | Kiểm tra phương án diễn giải khác. |

Các giá trị “Chờ đo” là cố ý: không nên tạo số metric khi chưa thực sự chạy. Với nhiều thí nghiệm, có thể dùng hệ thống theo dõi thí nghiệm chuyên dụng, nhưng vẫn phải định nghĩa dữ liệu, metric và split nhất quán trước khi so sánh.

## 8. So sánh mô hình mà không học thuộc tập kiểm thử

Quy trình so sánh một vài thuật toán ML cổ điển:

1. **Đóng băng định nghĩa nhãn, đơn vị, mốc thời gian và chia tập.** Nếu các mô hình dùng các tập khác nhau, chênh lệch điểm không phản ánh riêng chất lượng thuật toán.
2. **Huấn luyện mô hình nền đơn giản** như hồi quy logistic hoặc cây quyết định với cùng tập train.
3. **Điều chỉnh bằng validation hoặc cross-validation phù hợp**, ghi lại số lần thử và cách chọn siêu tham số.
4. **Chọn ứng viên** theo metric phục vụ quyết định, chi phí, tính ổn định, mức độ diễn giải và ràng buộc vận hành.
5. **Đánh giá trên tập test giữ riêng** sau khi mọi lựa chọn đã chốt; ghi cả khoảng bất định nếu phương pháp và cỡ mẫu cho phép.
6. **Phân tích sai số**, gồm false positive, false negative, các nhóm có ít dữ liệu, ngoại lệ, dữ liệu mới theo thời gian và mức thay đổi của xác suất.
7. **Ghi kết luận đúng phạm vi:** “mô hình xếp hạng tốt hơn trên tập kiểm thử này” không đồng nghĩa “can thiệp chắc chắn cải thiện kết quả”.

Nếu dùng K-fold cross-validation, mọi bước cần học từ dữ liệu — imputation, scaling, encoding, feature selection, oversampling và mô hình — phải được fit lại **trong từng fold** thông qua pipeline thích hợp. Với dữ liệu thời gian, dùng chiến lược chia theo thời gian và gap khi cần; với nhiều bản ghi cùng một người, dùng chiến lược theo nhóm để tránh chồng lấn.

### 8.1. Chọn metric khớp với mục tiêu

Ví dụ bộ phận hỗ trợ chọn được K = 50 học viên từ danh sách nguy cơ:

\[
\operatorname{Precision@K}
=\frac{\text{số học viên mang nhãn dương thực trong top-}K}{K}.
\]

\[
\operatorname{Recall@K}
=\frac{\text{số học viên mang nhãn dương thực trong top-}K}
{\text{tổng số học viên mang nhãn dương thực trong tập}}.
\]

Giả sử validation có 500 học viên và 100 người mang nhãn không hoàn thành. Mô hình đặt đúng 30 người thuộc nhóm này trong 50 vị trí đầu. Khi đó \(\operatorname{Precision@50}=30/50=60\%\) và \(\operatorname{Recall@50}=30/100=30\%\). Đây là **số minh họa**, không phải kết quả chạy script.

Các metric hữu ích khác gồm AP, ROC-AUC, độ hiệu chuẩn xác suất, Brier score, log loss và ma trận nhầm lẫn theo ngưỡng; lựa chọn theo bài toán. Với lớp dương hiếm, chỉ nhìn accuracy có thể gây ảo tưởng, vì dự đoán đa số lớp âm vẫn có thể cho accuracy rất cao.

## 9. Checklist trước khi giao kết quả cho người khác

| Hạng mục | Cách kiểm tra |
| --- | --- |
| Notebook có cấu trúc | Có mục tiêu, nguồn dữ liệu, các phát hiện và kết luận rõ ràng. |
| Notebook không phụ thuộc trạng thái ẩn | Restart kernel rồi chạy toàn bộ ô từ trên xuống thành công. |
| Dữ liệu được định danh | Có phiên bản hoặc hash và nơi lưu an toàn; không dùng file dữ liệu bị sửa ngầm. |
| Logic có thể chạy từ CLI | Mã quan trọng nằm trong script/hàm, đường dẫn và tham số được khai báo. |
| Split tái lập và đúng mục tiêu | Có ranh giới thời gian/nhóm; không có đối tượng hoặc nhãn sai thời điểm lọt qua. |
| Tiền xử lý không leakage | Imputation, scaling, encoding, chọn đặc trưng được fit trên train hoặc từng fold. |
| Seed và môi trường rõ ràng | Ghi phiên bản Python/thư viện, cấu hình, seed và giới hạn tái lập. |
| Baseline cùng điều kiện | Cùng dữ liệu, thời điểm, định nghĩa nhãn và K nếu xếp hạng top-K. |
| Đánh giá test đúng quy trình | Test không dùng để chọn mô hình/ngưỡng nhiều lần. |
| Model và metric khớp nhau | Artifact, metric và manifest có cùng run ID, đủ thông tin truy vết. |
| Quyền dữ liệu được tôn trọng | Không commit thông tin cá nhân hoặc bí mật vào notebook/repository. |
| Có hướng dẫn chạy lại | Người khác biết cách tạo môi trường, dùng dữ liệu đầu vào phù hợp và gọi script. |

## 10. Bài tập thực hành

### Bài A — Tìm lỗi quy trình

Một notebook có các bước: đọc CSV; bù thiếu và chuẩn hóa trên toàn bộ CSV; chia train/test; huấn luyện 10 mô hình; xem accuracy trên test để chọn mô hình; sửa ngưỡng và xem test thêm ba lần; lưu model mà không lưu cấu hình. Hãy chỉ ra ít nhất năm vấn đề và cách sửa.

**Gợi ý đối chiếu:** Tiền xử lý trước split gây leakage; chọn mô hình và ngưỡng trên test khiến test không còn độc lập; accuracy có thể không phù hợp mục tiêu; thiếu baseline, manifest và phiên bản dữ liệu; lưu model không gắn run ID; không kiểm tra trạng thái notebook. Nên chốt split, dùng pipeline, chọn trên validation, test cuối, lưu cấu hình và artifact có định danh.

### Bài B — Thiết kế manifest

Nhóm A báo “logistic regression đạt AP = 0,62”. Nhóm B muốn tái lập. Hãy liệt kê tối thiểu tám thông tin còn thiếu.

**Gợi ý đối chiếu:** Định nghĩa nhãn; thời điểm dự đoán; tập dữ liệu/version/hash; các đặc trưng; chia train/validation/test; seed; tham số và tiền xử lý; phiên bản thư viện; metric/cách tính AP; cách xử lý thiếu, mã nguồn/commit và artifact tương ứng.

### Bài C — Chọn cách chia tập

Dữ liệu có nhiều dòng cho mỗi học viên ở các tuần khác nhau; hệ thống cần dự báo cho **học viên mới ở học kỳ tiếp theo**. Chia ngẫu nhiên từng dòng có phù hợp không? Nếu không, đề xuất cách chia và giải thích.

**Gợi ý đối chiếu:** Chia từng dòng ngẫu nhiên có thể để cùng học viên ở train và test, đồng thời không phản ánh học kỳ tương lai. Cần đánh giá theo **thời gian** và ngăn học viên xuất hiện ở cả hai phần khi mục tiêu là người mới; nếu nhãn đến muộn, thêm gap phù hợp. Thiết kế cụ thể còn tùy dữ liệu và thời điểm được phép huấn luyện.

### Bài D — Kiểm tra số học

Một tập validation có 500 lượt ghi danh, trong đó 100 lượt mang nhãn dương. Quy tắc cũ chọn top 50 và phát hiện đúng 20 lượt; mô hình mới chọn top 50 và phát hiện đúng 30 lượt. Tính precision@50 và recall@50 cho hai phương án. Có thể kết luận gửi hỗ trợ theo mô hình mới làm thêm 10 người hoàn thành không?

**Gợi ý đối chiếu:** Quy tắc cũ: precision@50 = 40%, recall@50 = 20%. Mô hình mới: precision@50 = 60%, recall@50 = 30%. Mô hình phát hiện thêm 10 lượt **mang nhãn nguy cơ** trong top 50, chưa chứng minh có thêm 10 người được cải thiện nhờ can thiệp. Cần thiết kế đo tác động hỗ trợ riêng.

### Bài E — Đọc kết quả một lần chạy

Giả sử **manifest.json** của hai lần chạy ghi cùng seed và cùng thuật toán nhưng **data_sha256** khác nhau. Nhóm có thể khẳng định mô hình “lặp lại y hệt” không? Cần làm gì trước khi so sánh?

**Gợi ý đối chiếu:** Không. Khác hash nghĩa là bytes đầu vào khác, kể cả khi cùng tên tệp. Cần xác minh phiên dữ liệu, quy tắc xử lý, split, môi trường và mã; sau đó chạy lại trên bộ đầu vào nhất quán hoặc giải thích rõ nguyên nhân khác biệt.

## 11. Ghi nhớ

- **Notebook giúp hiểu dữ liệu; script tạo kết quả được bàn giao.** Logic đã ổn định nên đưa vào hàm/pipeline có đầu vào và đầu ra rõ ràng.
- **Chia train/validation/test là quyết định thiết kế**, cần phản ánh thời gian, nhóm đối tượng, độ trễ nhãn và cách hệ thống sẽ vận hành.
- **Chống leakage bằng cách fit các phép biến đổi trên train**, áp dụng nguyên trạng cho validation/test và giữ test riêng cho đánh giá cuối.
- **Tái lập cần nhiều hơn một seed:** dữ liệu, mã, cấu hình, phiên bản môi trường, split, metric và artifact đều phải truy ra được.
- **Metric dự đoán không thay thế kết quả nghiệp vụ.** Nếu mục tiêu là cải thiện kết quả nhờ hành động, phải đánh giá cả quyết định và tác động can thiệp.
- **Một lần chạy đáng tin cậy phải tự mô tả được chính nó:** có run_id, manifest, metric, mô hình và hướng dẫn để người khác kiểm tra lại mà không cần biết lịch sử những ô lệnh đã từng chạy.
