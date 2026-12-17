# Viết hàm phân tích có tham số và lưu kết quả để đồng nghiệp kiểm tra

Một nhà phân tích dùng Python tính được “tỷ lệ xác nhận yêu cầu thuê trong 24 giờ là 62,5%”. Đồng nghiệp muốn kiểm tra: con số thuộc kỳ nào, yêu cầu test có bị loại chưa, dữ liệu lấy lúc nào, những yêu cầu chưa đủ 24 giờ được xử lý thế nào, và có thể chạy lại nhận cùng kết quả không? Nếu kết quả chỉ là một dòng `print()` trong notebook, rất khó trả lời.

Trong chương **Python cho phân tích cơ bản** thuộc **Data Analytics**, bài này hướng dẫn viết **hàm có tham số rõ ràng**, kiểm tra dữ liệu, trả về **bảng KPI và thông tin đối chiếu**, rồi lưu **CSV kèm manifest JSON**. Đây là nền tảng để đồng nghiệp xác minh kết quả và để tiếp tục phân khúc, kiểm định giả thuyết, dự báo bằng Python hoặc R một cách có căn cứ.

**Kết quả học tập:** Người học biết xác định hợp đồng đầu vào/đầu ra, tách xử lý dữ liệu khỏi thao tác lưu tệp, kiểm thử các trường hợp biên, ghi tham số và phiên bản nguồn, kiểm tra tính toàn vẹn tệp và bàn giao kết quả đúng phạm vi quyền.

## 1. “Code chạy được” khác “phân tích kiểm chứng được”

Đoạn mã sau có thể chạy:

~~~python
rate = 100 * df["confirmed"].mean()
print(rate)
~~~

Nhưng người đọc chưa biết: df là một dòng mỗi yêu cầu hay mỗi sự kiện; confirmed nghĩa là đã xác nhận cuối cùng hay đúng hạn; các giá trị NULL bị tính ra sao; timestamp ở múi giờ nào; kết quả đã loại dữ liệu test, đã xử lý trùng và độ trễ chưa.

Một thiết kế rõ ràng nên trả lời:

| Thành phần | Câu hỏi |
| --- | --- |
| Mục đích | KPI hỗ trợ quyết định nào? |
| Đơn vị phân tích | Mỗi dòng là một người dùng, yêu cầu, đơn hay sự kiện? |
| Nguồn | Bảng/snapshot nào, thời điểm trích xuất nào? |
| Phạm vi | Cohort, nhóm đủ điều kiện, cửa sổ quan sát? |
| Tham số | Ngày bắt đầu, kết thúc, thời điểm chốt, horizon, phân khúc? |
| Kết quả | Tử số, mẫu số, tỷ lệ, đơn vị, cách làm tròn? |
| Kiểm tra | Có dữ liệu trùng, thiếu, sai mốc hoặc phân khúc không khớp tổng? |
| Tái lập | Phiên bản mã, thư viện, snapshot và tệp đầu ra nằm ở đâu? |

**Tái lập kết quả** đòi hỏi cùng định nghĩa, cùng dữ liệu hoặc snapshot, tham số và môi trường đủ tương thích. Chỉ sử dụng cùng một đoạn code trên bảng nguồn luôn được cập nhật chưa bảo đảm ra cùng con số.

## 2. Tách ba trách nhiệm: lấy dữ liệu, tính toán, lưu kết quả

~~~text
Nguồn dữ liệu hợp lệ
         |
         v
Đọc / nhận DataFrame
         |
         v
Kiểm tra schema và khóa
         |
         v
analyze_requests(data, tham số)
         |
         +--> summary: nhóm, tử số, mẫu số, tỷ lệ
         +--> diagnostics: số lượng và quy tắc lọc
         |
         v
save_report(summary, diagnostics, ...)
         |
         +--> summary.csv
         +--> manifest.json
~~~

**Hàm phân tích** nhận DataFrame và tham số, trả giá trị; không tự mở tệp, gọi cơ sở dữ liệu hay sửa biến toàn cục. **Hàm lưu** chịu trách nhiệm tạo thư mục và ghi đúng đầu ra. **Lớp lấy nguồn** do dự án quản lý theo quyền truy cập và snapshot, có thể thay đổi mà không phải đổi công thức KPI.

Cách tách này giúp kiểm thử một DataFrame giả định trong bộ nhớ, xác định lỗi nằm ở tính toán hay I/O và tái sử dụng kết quả cho notebook, dashboard hoặc quy trình thống kê khác.

## 3. Thiết kế chữ ký hàm và quy tắc truyền tham số

~~~python
def analyze_requests(
    requests,
    *,
    start_at,
    end_at,
    as_of_at,
    window_hours=24,
    group_col="platform",
):
    ...
~~~

Dấu `*` khiến các tham số phía sau là **keyword-only**: người gọi phải ghi `start_at="..."` thay vì đưa một dãy giá trị dễ bị đảo vị trí.

| Tham số | Ý nghĩa | Kiểm tra |
| --- | --- | --- |
| requests | Một dòng mỗi request_id | Schema hợp lệ, ID duy nhất |
| start_at | Đầu cohort, bao gồm | Timestamp có múi giờ |
| end_at | Cuối cohort, loại trừ | Sau start_at |
| as_of_at | Mốc chốt kết quả | Không trước end_at trong ví dụ |
| window_hours | Thời hạn xác nhận | Số giờ nguyên dương |
| group_col | Cột phân khúc | Chỉ dùng cột có trong nguồn và được chấp thuận |

Hàm trả **tuple(summary, diagnostics)**. summary là `pandas.DataFrame` gồm các nhóm và một dòng TOTAL; diagnostics là `dict` chứa định nghĩa, tham số và số lượng bản ghi qua từng bước.

**Không nên giấu kỳ hoặc thời điểm chốt trong biến toàn cục.** Nếu KPI dùng mặc định 24 giờ, hãy ghi giá trị này cả trong manifest; không để người nhận phải suy từ chữ ký hàm.

## 4. Ví dụ xuyên suốt: tỷ lệ xác nhận yêu cầu thuê trong 24 giờ

*Tất cả dữ liệu dưới đây là giả định học tập, không phải dữ liệu của một doanh nghiệp thực.*

Quy tắc:

- **Đơn vị:** request_id hợp lệ, duy nhất.
- **Cohort:** từ 00:00 ngày 01/05/2027 đến trước 00:00 ngày 09/05/2027, giờ Việt Nam.
- **Đủ điều kiện:** không phải yêu cầu test.
- **Đủ thời gian quan sát:** tạo yêu cầu cộng 24 giờ không sau mốc chốt 09/05/2027 12:00 giờ Việt Nam.
- **Thành công:** confirmed_at hợp lệ từ lúc tạo đến **không quá 24 giờ** sau tạo, bao gồm mốc đúng 24 giờ.
- **Phân khúc:** `platform` khi tạo yêu cầu.
- **Giả định nguồn:** trạng thái xác nhận đã được nạp đầy đủ tới thời điểm chốt cho các đơn vị đã trưởng thành. Trong hệ thực tế phải xác minh điều này.

| ID | Platform | Tạo (UTC+07) | Xác nhận (UTC+07) | Test? |
| --- | --- | --- | --- | --- |
| r01 | mobile | 01/05 09:00 | 01/05 11:00 | Không |
| r02 | mobile | 02/05 09:00 | Không có | Không |
| r03 | desktop | 02/05 11:00 | 02/05 13:00 | Không |
| r04 | desktop | 03/05 10:00 | 04/05 12:00 | Không |
| r05 | mobile | 04/05 09:00 | 05/05 09:00 | Không |
| r06 | desktop | 05/05 10:00 | 05/05 22:00 | Không |
| r07 | mobile | 06/05 15:00 | 06/05 17:00 | Không |
| r08 | desktop | 07/05 10:00 | Không có | Không |
| r09 | mobile | 08/05 18:00 | 08/05 20:00 | Không |
| r10 | desktop | 04/05 08:00 | 04/05 10:00 | **Có** |
| r11 | mobile | 30/04 23:00 | 01/05 00:00 | Không |
| r12 | desktop | 09/05 06:00 | 09/05 07:00 | Không |

Từ 12 dòng: **10** trong cohort, loại **1** yêu cầu test r10, còn **9** hợp lệ. Yêu cầu r09 chưa đủ 24 giờ tại mốc chốt nên mẫu số là **8**. Có **5** yêu cầu xác nhận đúng hạn: r01, r03, r05, r06 và r07. r04 xác nhận sau 26 giờ nên không đạt; r05 đúng mốc 24 giờ nên đạt.

Kết quả mong đợi:

| Phân khúc | Mẫu số | Tử số | Tỷ lệ |
| --- | ---: | ---: | ---: |
| desktop | 4 | 2 | 50,00% |
| mobile | 4 | 3 | 75,00% |
| **TOTAL** | **8** | **5** | **62,50%** |

Đây là khác biệt **mô tả**, không phải chứng minh thiết bị gây thay đổi khả năng xác nhận.

## 5. Hợp đồng dữ liệu đầu vào và chính sách thiếu

| Cột | Quy tắc |
| --- | --- |
| request_id | Không NULL, không trùng, một dòng mỗi yêu cầu |
| created_at | Timestamp có múi giờ, không NULL |
| confirmed_at | Timestamp có múi giờ hoặc NULL; nếu có thì không trước created_at |
| is_test | Boolean, không NULL |
| platform | Nhãn nhóm tại lúc tạo; thiếu được phân vào `__UNKNOWN__` |

**Không dùng `drop_duplicates` tùy tiện** nếu nguồn chứa nhiều bản ghi trạng thái hoặc cùng ID nhưng timestamp xung đột. Cần đối soát để tạo bảng một dòng mỗi yêu cầu trước khi tính.

Với dữ liệu giả định, confirmed_at=NULL được diễn giải theo giả định rằng hệ thống đã nạp đủ dữ liệu và **không có xác nhận hợp lệ**. Trong dữ liệu thật, NULL có thể có nghĩa “chưa biết”; nếu chưa bảo đảm nguồn hoàn chỉnh, không được tự gán thất bại. Điều kiện đủ tư cách và chính sách giá trị thiếu phải được đưa vào diagnostics.


## 6. Tạo DataFrame giả định để thử hàm

Hàm tạo fixture không đọc dữ liệu thực, nên người học có thể tự kiểm tra trên máy có Python và pandas mà không cần quyền truy cập một cơ sở dữ liệu nghiệp vụ.

~~~python
import pandas as pd

def make_example_requests() -> pd.DataFrame:
    rows = [
        ("r01", "mobile",  "2027-05-01T09:00:00+07:00", "2027-05-01T11:00:00+07:00", False),
        ("r02", "mobile",  "2027-05-02T09:00:00+07:00", None,                        False),
        ("r03", "desktop", "2027-05-02T11:00:00+07:00", "2027-05-02T13:00:00+07:00", False),
        ("r04", "desktop", "2027-05-03T10:00:00+07:00", "2027-05-04T12:00:00+07:00", False),
        ("r05", "mobile",  "2027-05-04T09:00:00+07:00", "2027-05-05T09:00:00+07:00", False),
        ("r06", "desktop", "2027-05-05T10:00:00+07:00", "2027-05-05T22:00:00+07:00", False),
        ("r07", "mobile",  "2027-05-06T15:00:00+07:00", "2027-05-06T17:00:00+07:00", False),
        ("r08", "desktop", "2027-05-07T10:00:00+07:00", None,                        False),
        ("r09", "mobile",  "2027-05-08T18:00:00+07:00", "2027-05-08T20:00:00+07:00", False),
        ("r10", "desktop", "2027-05-04T08:00:00+07:00", "2027-05-04T10:00:00+07:00", True),
        ("r11", "mobile",  "2027-04-30T23:00:00+07:00", "2027-05-01T00:00:00+07:00", False),
        ("r12", "desktop", "2027-05-09T06:00:00+07:00", "2027-05-09T07:00:00+07:00", False),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "request_id", "platform", "created_at",
            "confirmed_at", "is_test",
        ],
    )
~~~

## 7. Hàm phân tích: tham số rõ, kiểm tra đầu vào, trả kết quả

Ví dụ dưới đây dùng Python 3.10+ và pandas 2.x. Hàm **không lưu tệp**, **không sử dụng biến toàn cục chứa dữ liệu** và **không thay đổi DataFrame đầu vào**. Nên đặt nó trong tệp mã có quản lý phiên bản khi phát triển thành dự án dùng chung.

~~~python
from typing import Any
import pandas as pd


def as_utc(value: str, *, name: str) -> pd.Timestamp:
    """Yêu cầu mốc có timezone; chuẩn hóa về UTC."""
    ts = pd.Timestamp(value)
    if pd.isna(ts) or ts.tzinfo is None:
        raise ValueError(f"{name} phải có múi giờ")
    return ts.tz_convert("UTC")


def analyze_requests(
    requests: pd.DataFrame,
    *,
    start_at: str,
    end_at: str,
    as_of_at: str,
    window_hours: int = 24,
    group_col: str = "platform",
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Đo tỷ lệ xác nhận trong window_hours của cohort hợp lệ."""
    if not isinstance(requests, pd.DataFrame):
        raise TypeError("requests phải là pandas.DataFrame")
    if group_col not in {"platform", "region"}:
        raise ValueError("Chỉ hỗ trợ nhóm platform hoặc region")
    if (
        isinstance(window_hours, bool)
        or not isinstance(window_hours, int)
        or window_hours <= 0
    ):
        raise ValueError("window_hours phải là số nguyên dương")

    required = {
        "request_id", "created_at", "confirmed_at",
        "is_test", group_col,
    }
    missing = sorted(required - set(requests.columns))
    if missing:
        raise ValueError(f"Thiếu cột: {missing}")

    start = as_utc(start_at, name="start_at")
    end = as_utc(end_at, name="end_at")
    as_of = as_utc(as_of_at, name="as_of_at")
    if start >= end:
        raise ValueError("start_at phải trước end_at")
    if as_of < end:
        raise ValueError("Trong bài này, as_of_at không trước end_at")

    # Bảo vệ dữ liệu đầu vào của người gọi.
    df = requests.copy(deep=True)
    if df["request_id"].isna().any():
        raise ValueError("Thiếu request_id")
    if df["request_id"].duplicated().any():
        raise ValueError("request_id bị trùng: cần đối soát nguồn")
    if (
        df["is_test"].isna().any()
        or not pd.api.types.is_bool_dtype(df["is_test"])
    ):
        raise ValueError("is_test phải là Boolean không thiếu")

    df["created_at"] = pd.to_datetime(
        df["created_at"], utc=True, errors="raise"
    )
    df["confirmed_at"] = pd.to_datetime(
        df["confirmed_at"], utc=True, errors="raise"
    )
    if df["created_at"].isna().any():
        raise ValueError("created_at bị thiếu")
    if (
        df["confirmed_at"].notna()
        & (df["confirmed_at"] < df["created_at"])
    ).any():
        raise ValueError("confirmed_at sớm hơn created_at")

    # Giữ nhóm thiếu để tổng phân khúc khớp toàn bộ cohort.
    df[group_col] = (
        df[group_col].astype("string").fillna("__UNKNOWN__")
    )

    # Cửa sổ nửa mở [start, end).
    cohort = df.loc[
        (df["created_at"] >= start)
        & (df["created_at"] < end)
    ]
    eligible = cohort.loc[~cohort["is_test"]]

    horizon = pd.Timedelta(hours=window_hours)
    mature = eligible.loc[
        eligible["created_at"] + horizon <= as_of
    ].copy()

    mature["success"] = (
        mature["confirmed_at"].notna()
        & (mature["confirmed_at"] >= mature["created_at"])
        & (mature["confirmed_at"] <= mature["created_at"] + horizon)
        & (mature["confirmed_at"] <= as_of)
    )

    grouped = (
        mature.groupby(group_col, sort=True, dropna=False)
        .agg(
            denominator=("request_id", "size"),
            numerator=("success", "sum"),
        )
        .reset_index()
    )
    grouped["rate_pct"] = (
        100 * grouped["numerator"] / grouped["denominator"]
    ).round(2)
    grouped["row_type"] = "GROUP"

    denominator = int(len(mature))
    numerator = int(mature["success"].sum())
    rate_pct = (
        round(100 * numerator / denominator, 2)
        if denominator else None
    )
    total = pd.DataFrame([{
        group_col: "__ALL__",
        "denominator": denominator,
        "numerator": numerator,
        "rate_pct": rate_pct,
        "row_type": "TOTAL",
    }])
    summary = pd.concat([grouped, total], ignore_index=True)

    if not (
        (summary["numerator"] >= 0).all()
        and (summary["numerator"] <= summary["denominator"]).all()
    ):
        raise ValueError("Tử số không nằm trong mẫu số")
    if (
        int(grouped["denominator"].sum()) != denominator
        or int(grouped["numerator"].sum()) != numerator
    ):
        raise ValueError("Tổng phân khúc không khớp TOTAL")

    diagnostics = {
        "parameters": {
            "start_at_utc": start.isoformat(),
            "end_at_utc": end.isoformat(),
            "as_of_at_utc": as_of.isoformat(),
            "window_hours": window_hours,
            "group_col": group_col,
        },
        "definition": {
            "unit": "one valid request_id",
            "cohort": "start_at <= created_at < end_at",
            "eligible": "is_test == False",
            "mature": "created_at + horizon <= as_of_at",
            "success": (
                "created_at <= confirmed_at <= created_at + horizon"
            ),
            "unknown_segment": "__UNKNOWN__",
        },
        "counts": {
            "source_rows": int(len(df)),
            "outside_cohort": int(len(df) - len(cohort)),
            "cohort_rows": int(len(cohort)),
            "excluded_test": int(len(cohort) - len(eligible)),
            "eligible_rows": int(len(eligible)),
            "not_yet_mature": int(len(eligible) - len(mature)),
            "denominator": denominator,
            "numerator": numerator,
        },
        "checks": {
            "request_id_unique": True,
            "numerator_le_denominator": True,
            "segment_totals_match": True,
        },
        "assumption": (
            "All valid confirmations are available by as_of_at; "
            "otherwise the outcome may be incomplete"
        ),
    }
    return summary, diagnostics
~~~

### Những điểm cần hiểu trong hàm

**Validation trước khi tính:** request_id trùng được coi là vấn đề cần đối soát, không tự xóa bản ghi tùy tiện. Timestamp và cờ is_test được kiểm tra; trạng thái xác nhận trước thời điểm tạo bị từ chối.

**Không sửa DataFrame gốc:** `copy(deep=True)` ngăn việc thêm cột tạm hoặc chuyển kiểu vô tình ảnh hưởng các ô notebook khác.

**Kỳ đo nhất quán:** thời điểm được chuẩn hóa về UTC; cohort lấy đầu bao gồm, cuối loại trừ. Chỉ các yêu cầu đã đủ cửa sổ quan sát mới nằm trong mẫu số của tỷ lệ hoàn chỉnh.

**Thiếu phân khúc:** các yêu cầu thiếu platform hoặc region được giữ ở `__UNKNOWN__`, thay vì biến mất khỏi tổng. Trong môi trường thật cần xác nhận nhãn này không trùng với một giá trị phân khúc hợp lệ.

**Không chia cho 0:** nếu mẫu số bằng 0, tỷ lệ TOTAL là giá trị chưa xác định, không tự đặt là 0%.

**Tổng từ tử số và mẫu số:** `TOTAL` được tính trực tiếp từ toàn bộ các yêu cầu, và có đối chiếu với tổng của các nhóm. Một phân khúc tên `__ALL__` vẫn phân biệt được với dòng TOTAL nhờ trường `row_type`.

**Giới hạn nghiệp vụ:** hàm chỉ đúng với nguồn một dòng mỗi yêu cầu và confirmed_at đã được xác nhận là sự kiện nghiệp vụ hợp lệ. Hàm không tự xác minh được nguồn có sự kiện đến muộn, sửa trạng thái hay lịch sử hoàn tác.

## 8. Gọi hàm và kiểm tra số học

~~~python
requests = make_example_requests()

summary, diagnostics = analyze_requests(
    requests,
    start_at="2027-05-01T00:00:00+07:00",
    end_at="2027-05-09T00:00:00+07:00",
    as_of_at="2027-05-09T12:00:00+07:00",
    window_hours=24,
    group_col="platform",
)

print(summary.to_string(index=False))
print(diagnostics["counts"])
~~~

Bảng kết quả mong đợi:

~~~text
platform  denominator  numerator  rate_pct row_type
 desktop            4          2      50.0    GROUP
  mobile            4          3      75.0    GROUP
 __ALL__            8          5      62.5    TOTAL
~~~

Các giá trị đối chiếu từ diagnostics:

~~~json
{
  "source_rows": 12,
  "outside_cohort": 2,
  "cohort_rows": 10,
  "excluded_test": 1,
  "eligible_rows": 9,
  "not_yet_mature": 1,
  "denominator": 8,
  "numerator": 5
}
~~~

Kiểm tra: 12 = 2 ngoài cohort + 10 trong cohort; 10 = 1 test + 9 hợp lệ; 9 = 1 chưa trưởng thành + 8 đưa vào mẫu số; 8 = 5 xác nhận đúng hạn + 3 không xác nhận đúng hạn. Nhóm desktop và mobile có tổng mẫu số 4+4=8, tổng tử số 2+3=5.


## 9. Vì sao lưu CSV thôi chưa đủ?

Lệnh `summary.to_csv("result.csv")` giúp giữ bảng số, nhưng đồng nghiệp vẫn không biết bản đó được tạo từ nguồn nào, kỳ nào, phiên bản mã nào, và CSV có bị thay đổi sau khi gửi không.

Bộ tệp tối thiểu cho mỗi lần chạy có thể là:

~~~text
outputs/
  example_20270509_1200_v1/
    summary.csv
    manifest.json
~~~

| Tệp | Nội dung | Mục tiêu kiểm tra |
| --- | --- | --- |
| summary.csv | Phân khúc, numerator, denominator, rate_pct, row_type | Đối chiếu KPI, dùng tiếp trong Excel, Python, R |
| manifest.json | Thời điểm chạy, snapshot, tham số, công thức, số dòng từng bước, phiên bản mã/thư viện, checksum | Xác minh xuất xứ và điều kiện tái lập |
| Mã phân tích lưu trong kho có quản lý | Hàm, cách lấy nguồn, kiểm thử | Chạy lại trên snapshot tương ứng |

CSV **không thay thế** mô tả metadata. Khi báo cáo dài hạn, có thể bổ sung schema, đơn vị tiền tệ, nhãn KPI và liên kết đến yêu cầu nghiệp vụ.

Việc lưu tệp **dữ liệu thô** thường không cần cho người nhận báo cáo. Với dữ liệu cá nhân hoặc dữ liệu hạn chế, nên lưu bản tổng hợp được phép công bố và tham chiếu tới snapshot có quản lý; việc được phép đọc nguồn không có nghĩa được phép tải toàn bộ dữ liệu ra máy.

## 10. Hàm riêng để lưu CSV và manifest JSON

Hàm dưới đây tạo một **thư mục mới** cho từng run_id. Nếu cùng run_id đã tồn tại, `mkdir(..., exist_ok=False)` báo lỗi để tránh ghi đè kết quả cũ.

~~~python
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import platform
import re

import pandas as pd


def save_report(
    summary: pd.DataFrame,
    diagnostics: dict,
    *,
    output_root: str | Path,
    run_id: str,
    source_ref: str,
    code_version: str,
) -> tuple[Path, Path]:
    """Lưu bảng tổng hợp và manifest cho một lần chạy."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", run_id):
        raise ValueError("run_id chỉ được chứa chữ, số, _ hoặc -")
    if not source_ref.strip() or not code_version.strip():
        raise ValueError("Cần source_ref và code_version rõ ràng")

    # Chỉ chọn output_root thuộc vùng dữ liệu được phép ghi.
    run_dir = Path(output_root) / run_id
    run_dir.mkdir(parents=True, exist_ok=False)

    csv_path = run_dir / "summary.csv"
    manifest_path = run_dir / "manifest.json"

    summary.to_csv(
        csv_path,
        index=False,
        encoding="utf-8-sig",
    )

    # Dấu kiểm tra toàn vẹn của chính byte CSV đã ghi.
    csv_sha256 = sha256(csv_path.read_bytes()).hexdigest()

    manifest = {
        "run_id": run_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_ref": source_ref,
        "code_version": code_version,
        "python_version": platform.python_version(),
        "pandas_version": pd.__version__,
        "output_file": "summary.csv",
        "output_sha256": csv_sha256,
        "parameters": diagnostics["parameters"],
        "definition": diagnostics["definition"],
        "counts": diagnostics["counts"],
        "checks": diagnostics["checks"],
        "assumption": diagnostics["assumption"],
        "limitations": [
            "Requires complete valid-confirmation source",
            "Observed segment differences are not causal",
        ],
    }

    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return csv_path, manifest_path
~~~

**Đặc tính quan trọng:**

- Chỉ ghi các **bảng tổng hợp** đã chuẩn bị; không tự xuất email, số điện thoại hay bản ghi cá nhân.
- Tham số `run_id` được kiểm tra ký tự trước khi đưa vào đường dẫn để tránh tên thư mục không mong đợi.
- `summary.csv` dùng UTF-8 có BOM nhằm hỗ trợ một số chương trình bảng tính hiển thị tiếng Việt.
- `manifest.json` được lưu UTF-8, giữ nguyên văn bản tiếng Việt nhờ `ensure_ascii=False`.
- Mã SHA-256 kiểm tra tệp CSV có bị thay đổi **ở mức byte** hay không.
- Thư mục mới tránh vô tình ghi đè bản đã được đồng nghiệp dùng để ra quyết định.

### Manifest phải nói thật về nguồn và phiên bản

Trong ví dụ, `source_ref="toy_fixture_v1"` có nghĩa đây chỉ là dữ liệu giả định tạo trong bộ nhớ. Với dữ liệu thực, nên tham chiếu **snapshot bất biến** hoặc mã trích xuất đã được quản lý cùng mốc as-of, phiên bản câu truy vấn lấy nguồn và điều kiện dùng dữ liệu.

`code_version` nên trỏ đến nhãn phiên bản hoặc commit mã có thể tra cứu, **không được dùng một nhãn cố định giả tạo cho mọi lần sửa code**. Nếu sửa điều kiện xác nhận từ “không quá 24 giờ” sang “ít hơn 24 giờ”, phải cập nhật định nghĩa và phiên bản.

Checksum CSV có thể phát hiện khác byte giữa tệp và manifest, **không chứng minh số liệu nghiệp vụ chính xác**. Nếu cả CSV và manifest đều bị sửa ngoài kiểm soát, một checksum nằm cùng thư mục không đủ để xác thực tác giả. Với quy trình quan trọng, lưu kết quả và manifest ở nơi có lịch sử chỉnh sửa, phân quyền và kiểm toán phù hợp.

## 11. Gọi hàm lưu và đọc lại kết quả

Sau khi chạy `analyze_requests()` và có summary, diagnostics:

~~~python
csv_path, manifest_path = save_report(
    summary,
    diagnostics,
    output_root="outputs",
    run_id="example_20270509_1200_v1",
    source_ref="toy_fixture_v1",
    code_version="lesson_example_v1",
)

print("Kết quả:", csv_path)
print("Metadata:", manifest_path)
~~~

Có thể đọc lại tệp đã lưu và kiểm tra:

~~~python
import json
from hashlib import sha256

import pandas as pd

saved = pd.read_csv(csv_path, encoding="utf-8-sig")
manifest = json.loads(
    manifest_path.read_text(encoding="utf-8")
)

actual_hash = sha256(csv_path.read_bytes()).hexdigest()
if actual_hash != manifest["output_sha256"]:
    raise ValueError("CSV không khớp checksum trong manifest")

totals = saved.loc[saved["row_type"].eq("TOTAL")]
if len(totals) != 1:
    raise ValueError("Phải có đúng một dòng TOTAL")

total = totals.iloc[0]
if int(total["denominator"]) != 8:
    raise ValueError("Sai mẫu số tổng")
if int(total["numerator"]) != 5:
    raise ValueError("Sai tử số tổng")

print("READBACK PASS")
~~~

Phần readback này kiểm tra **tệp vừa ghi và phép tính mẫu**, không thay thế đối soát nguồn nghiệp vụ. Khi chạy trên dữ liệu khác ví dụ, không nên giữ cố định các kỳ vọng 8 và 5; hãy dùng bộ kiểm tra nguồn thích hợp hoặc dữ liệu kiểm thử đã biết trước.

### Ghi tệp không nguyên tử và cách xử lý

Ví dụ tạo thư mục rồi ghi CSV và manifest theo thứ tự. Nếu chương trình dừng giữa chừng, có thể chỉ còn CSV mà **chưa có manifest**, hoặc manifest chưa ghi xong. Trong dự án vận hành, nên có quy trình ghi vào vùng tạm được quản lý, xác minh đủ tệp và chỉ **công bố sau khi hoàn tất**.

Không coi thư mục kết quả chưa có manifest hợp lệ là một lần chạy thành công. Nếu cần thử lại, hãy dùng run_id khác hoặc làm theo quy trình dọn kết quả thất bại đã được phê duyệt, tránh xóa nhầm kết quả đã công bố.

## 12. Muốn đồng nghiệp tái lập được: quản lý đầu vào, mã và môi trường

Tái lập không chỉ là gọi lại cùng hàm. Một bản báo cáo có thể khác sau vài ngày vì nguồn đã **backfill**, được sửa trạng thái, bổ sung sự kiện đến muộn hoặc đổi quy tắc doanh thu.

| Thành phần | Bằng chứng cần lưu |
| --- | --- |
| Nguồn dữ liệu | Bảng/snapshot, thời điểm trích xuất, mốc as-of và phiên bản truy vấn |
| Mã | Phiên bản hàm, ngày hiệu lực của định nghĩa KPI, bộ kiểm thử |
| Tham số | Cohort, ngưỡng thời gian, eligibility, phân khúc, cách xử lý NULL |
| Môi trường | Phiên bản Python, pandas và các thư viện liên quan |
| Đầu ra | CSV, manifest, schema, đơn vị, checksum |
| Kiểm tra | Số dòng đầu vào, số bị loại, tử số/mẫu số và đối chiếu phân khúc |
| Quyền truy cập | Ai có quyền tái lập, nguồn nào cần người có thẩm quyền đối chiếu |

Nếu muốn lưu **dấu vân tay của đầu vào**, có thể tính checksum của tệp snapshot bất biến trong kho được quản lý. Không nên mặc định hai DataFrame có thứ tự hàng hoặc cách hiển thị timestamp khác nhau sẽ cho cùng hash từ chuỗi CSV, dù giá trị nghiệp vụ có thể tương đương.

**Không lưu token truy cập, mật khẩu, khóa API, nội dung CRM nhạy cảm hoặc bản ghi cá nhân trong manifest.** Manifest giúp truy vết nguồn; việc người nhận có được phép đọc nguồn là một vấn đề phân quyền riêng.


## 13. Kiểm thử hàm: đúng kết quả, đúng lỗi và đúng trường hợp biên

Một hàm dùng lại được cần có ba loại phép thử:

1. **Trường hợp biết đáp án:** Dữ liệu nhỏ có thể tự tính tay.
2. **Kiểm tra ràng buộc:** Đầu vào sai phải báo lỗi, không lặng lẽ trả bảng số đẹp.
3. **Trường hợp biên:** Mẫu số 0, xác nhận đúng ngưỡng, giá trị NULL, ID trùng và mốc thời gian thiếu timezone.

### 13.1. Kiểm tra trên fixture đã biết đáp án

~~~python
fixture = make_example_requests()

result, info = analyze_requests(
    fixture,
    start_at="2027-05-01T00:00:00+07:00",
    end_at="2027-05-09T00:00:00+07:00",
    as_of_at="2027-05-09T12:00:00+07:00",
    window_hours=24,
    group_col="platform",
)

total = result.loc[result["row_type"].eq("TOTAL")].iloc[0]
mobile = result.loc[
    result["row_type"].eq("GROUP")
    & result["platform"].eq("mobile")
].iloc[0]
desktop = result.loc[
    result["row_type"].eq("GROUP")
    & result["platform"].eq("desktop")
].iloc[0]

assert (int(total["numerator"]), int(total["denominator"])) == (5, 8)
assert float(total["rate_pct"]) == 62.5

assert (int(mobile["numerator"]), int(mobile["denominator"])) == (3, 4)
assert float(mobile["rate_pct"]) == 75.0

assert (int(desktop["numerator"]), int(desktop["denominator"])) == (2, 4)
assert float(desktop["rate_pct"]) == 50.0

assert info["counts"]["excluded_test"] == 1
assert info["counts"]["not_yet_mature"] == 1
assert len(fixture) == 12
~~~

`assert` phù hợp cho **bộ kiểm thử phát triển**. Trong pipeline bảo vệ dữ liệu, điều kiện bắt buộc cần dùng **if + raise** hoặc công cụ validation phù hợp, vì Python có thể bỏ qua assert khi được chạy với tùy chọn tối ưu hóa.

### 13.2. Thử trường hợp trùng khóa

~~~python
bad_fixture = pd.concat(
    [fixture, fixture.iloc[[0]]],
    ignore_index=True,
)
try:
    analyze_requests(
        bad_fixture,
        start_at="2027-05-01T00:00:00+07:00",
        end_at="2027-05-09T00:00:00+07:00",
        as_of_at="2027-05-09T12:00:00+07:00",
    )
except ValueError as exc:
    print("Đã bắt lỗi mong đợi:", exc)
else:
    raise AssertionError("Hàm phải từ chối ID trùng")
~~~

Hàm nên báo rằng request_id không duy nhất, thay vì dùng 13 dòng khiến mẫu số bị nhân bản. Nếu ID trùng do nhiều bản ghi lịch sử, cần xử lý ở tầng chuẩn bị nguồn theo chính sách nghiệp vụ trước khi gọi hàm.

### 13.3. Bảng ca kiểm thử cần có

| Ca | Kỳ vọng |
| --- | --- |
| confirmed_at đúng created_at + 24 giờ | Được tính thành công theo quy tắc “không quá” |
| confirmed_at trễ 24 giờ 1 giây | Không vào tử số |
| confirmed_at sớm hơn created_at | Báo lỗi dữ liệu |
| request_id bị trùng hoặc NULL | Báo lỗi |
| created_at NULL | Báo lỗi; không xác định được cohort |
| is_test thiếu/sai kiểu | Báo lỗi; không tự coi là False |
| platform NULL | Giữ nhóm `__UNKNOWN__` và đối chiếu tổng |
| Tất cả yêu cầu chưa trưởng thành | Mẫu số 0, tỷ lệ không xác định |
| start_at sau end_at | Báo lỗi |
| Chuỗi thời gian không có timezone | Báo lỗi, tránh lệch giờ |
| group_col không có trong danh sách hỗ trợ | Báo lỗi |
| Chạy save_report với run_id đã tồn tại | Không ghi đè |
| Sửa CSV sau khi lưu | Checksum khi đọc lại không còn khớp |

Trong dự án chung có thể dùng `pytest` hoặc `unittest`, nhưng **kiểm thử không thay thế xác nhận nghĩa nghiệp vụ của nguồn dữ liệu**. Một hàm có thể chạy hoàn hảo trên fixture nhưng vẫn tạo KPI sai nếu confirmed_at thực tế chỉ là sự kiện nhấn nút.

## 14. Đồng nghiệp cần kiểm tra gì trước khi nghiệm thu?

Có thể thực hiện một phiên kiểm tra theo trình tự:

1. **Đọc câu hỏi kinh doanh:** KPI hỗ trợ quyết định nào, ai là người nhận?
2. **Đọc manifest:** Xác định source_ref, as-of, cửa sổ cohort, ngưỡng, phiên bản mã và giả định.
3. **Kiểm tra quyền:** Người đối soát có quyền đọc nguồn gốc không? Nếu không, người có quyền thực hiện đối soát và ghi bằng chứng.
4. **Kiểm tra dữ liệu đầu vào:** Một dòng mỗi yêu cầu, khóa duy nhất, timestamp đúng loại.
5. **Đối chiếu các bước lọc:** 12 nguồn → 10 cohort → 9 đủ điều kiện → 8 trưởng thành → 5 thành công.
6. **Đối chiếu phân khúc:** 4+4=8 ở mẫu số; 2+3=5 ở tử số.
7. **Đọc lại tệp:** summary.csv có đúng cột, manifest hợp lệ, checksum khớp và không chứa trường vượt quyền.
8. **Chạy lại khi có snapshot:** Cùng dữ liệu, định nghĩa, code và tham số có cho kết quả khớp không?
9. **Ghi bất thường:** Sai khác ở nguồn, môi trường, cách xử lý NULL, phiên bản, điều kiện chốt hay quy tắc làm tròn.
10. **Nghiệm thu:** Ghi ai chấp nhận, ngày nào, phiên bản nào, vấn đề chưa xử lý và giới hạn khi sử dụng kết quả.

Mẫu bảng kiểm:

| Tiêu chí | Kỳ vọng bài học | Kết quả thực tế |
| --- | --- | --- |
| CSV và manifest tồn tại | Hai tệp hợp lệ | PASS / FAIL / NOT VERIFIED |
| Checksum khớp | Có | PASS / FAIL / NOT VERIFIED |
| Source rows | 12 | PASS / FAIL / NOT VERIFIED |
| Cohort rows | 10 | PASS / FAIL / NOT VERIFIED |
| Loại test | 1 | PASS / FAIL / NOT VERIFIED |
| Chưa trưởng thành | 1 | PASS / FAIL / NOT VERIFIED |
| Mẫu số, tử số, tỷ lệ | 8, 5, 62,50% | PASS / FAIL / NOT VERIFIED |
| Nhóm desktop / mobile | 50,00% / 75,00% | PASS / FAIL / NOT VERIFIED |
| Schema và quyền công bố | Phù hợp quy định | PASS / FAIL / NOT VERIFIED |

Chỉ ghi **PASS khi đã kiểm tra có bằng chứng**. Việc tệp tồn tại không đủ để xác nhận dữ liệu, logic hoặc thẩm quyền dùng tệp đã đúng.

## 15. Lỗi thường gặp và cách phòng tránh

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `datetime.now()` làm mốc phân tích bên trong hàm | Kết quả đổi theo thời điểm chạy | Truyền as_of_at tường minh |
| Hàm phụ thuộc một biến toàn cục `df` | Người khác không biết đầu vào thực | Truyền DataFrame và trả kết quả |
| Sửa DataFrame đầu vào không báo trước | Các bước notebook khác bị tác động | Copy và không tạo side effect không cần thiết |
| Tự động xóa ID trùng | Có thể mất trạng thái đúng hoặc đếm sai | Kiểm tra và đối soát nguồn |
| Xem mọi NULL là thất bại | KPI có thể bị hạ giả tạo | Kiểm tra độ hoàn chỉnh và chính sách dữ liệu thiếu |
| Chia cho 0 | Lỗi hoặc tỷ lệ vô nghĩa | Để rate chưa xác định khi mẫu số 0 |
| Tính trung bình phần trăm phân khúc | KPI tổng sai khi kích thước nhóm khác nhau | Cộng tử số, mẫu số rồi mới chia |
| Chỉ lưu `rate_pct` | Không thể đối chiếu hoặc tổng hợp lại | Lưu numerator và denominator |
| Ghi đè `result.csv` liên tục | Mất lịch sử và bản đã nghiệm thu | Mỗi lần chạy có run_id/phiên bản riêng |
| Chỉ lưu CSV, không có metadata | Không biết nguồn và tham số | Có manifest và code version |
| Dữ liệu thời gian thiếu timezone | Lệch kỳ/cohort | Chuẩn hóa mốc có múi giờ |
| Nghĩ checksum chứng minh KPI đúng | Một tệp sai vẫn có checksum hợp lệ | Kết hợp xác minh dữ liệu và nghiệp vụ |
| Gửi dữ liệu gốc kèm CSV cho tiện | Có thể lộ dữ liệu cá nhân hoặc sai mục đích | Chỉ chia sẻ đầu ra đủ quyền, truy vết snapshot |
| Coi khác biệt phân khúc là nhân quả | Khuyến nghị vượt quá bằng chứng | Chỉ kết luận mô tả, thiết kế kiểm định phù hợp |

**Lưu ý pandas:** `groupby` có những quy tắc xử lý giá trị thiếu cần xem xét; `mean()` và `sum()` thường bỏ qua NULL; `pd.to_datetime(..., utc=True)` không sửa được một nguồn ghi giờ địa phương nhưng không có thông tin timezone; `to_csv` có thể làm mất thông tin kiểu cột khi đọc lại. Các quyết định xử lý phải rõ ràng thay vì để hành vi mặc định của thư viện quyết định ý nghĩa KPI.

## 16. Quyền truy cập và độ nhạy của tệp bàn giao

Khi lưu kết quả, hãy kiểm tra:

- Nguồn có được dùng cho mục đích phân tích này và trong thời hạn này không?
- Người nhận cần báo cáo tổng hợp hay dữ liệu cấp cá nhân?
- Nhóm ít quan sát có nguy cơ bị suy ngược từ nhiều bộ lọc không?
- Tệp CSV, notebook, bộ nhớ cache và log có nằm trong môi trường lưu đúng quyền?
- Manifest có vô tình chứa mật khẩu, token, URL có khóa truy cập hoặc thông tin liên hệ không?
- Có được gửi tập dữ liệu đến dịch vụ ngoài, công cụ AI hoặc API không?
- Thời hạn lưu và quy trình thu hồi/xóa các bản sao đã được xác định chưa?

Một người có thể **kiểm tra phương pháp độc lập** bằng mã, dữ liệu giả định, tham số và bằng chứng đối soát mà không cần xem dữ liệu cá nhân thực tế. Không coi việc xóa tên hay băm ID là ẩn danh tuyệt đối, vì dữ liệu có thể vẫn được liên kết hoặc nhận diện khi kết hợp nhiều nguồn.

Nếu kết quả chứa thông tin nhạy cảm, việc lưu CSV thành công **không tự động đồng nghĩa được phép chia sẻ**.


## 17. Bài tập áp dụng: hàm tỷ lệ hoàn tất onboarding

*Dữ liệu bài tập này giả định và độc lập với ví dụ yêu cầu thuê; không cộng dồn hai tình huống.*

Một sản phẩm muốn đo tỷ lệ người dùng **hoàn tất onboarding trong 48 giờ** kể từ lúc đăng ký. Cohort gồm người dùng đăng ký từ 01/06 đến hết 07/06/2027 theo giờ Việt Nam, và báo cáo được chốt đủ muộn để tất cả người trong bảng đã có 48 giờ quan sát. Nguồn là bảng **một dòng mỗi user_id hợp lệ**, đã xử lý ID trùng và loại 20 tài khoản test theo chính sách xác định từ lúc đăng ký.

| Nền tảng | Người dùng đủ điều kiện (mẫu số) | Hoàn tất trong 48 giờ (tử số) |
| --- | ---: | ---: |
| Android | 400 | 220 |
| iOS | 200 | 130 |
| Web | 100 | 40 |

**Yêu cầu:**

1. Viết chữ ký hàm `analyze_onboarding(data, *, start_at, end_at, as_of_at, window_hours=48, group_col="platform")` hoặc tương đương. Nêu các trường đầu vào và ít nhất bốn điều kiện kiểm tra.
2. Tính tỷ lệ cho từng nhóm và tỷ lệ tổng. Tại sao không lấy trung bình không trọng số ba tỷ lệ nhóm?
3. Nếu trong một lần chạy tương lai có người chưa đủ 48 giờ quan sát, nên tính vào đâu?
4. Nêu hai tệp bàn giao và ít nhất sáu trường metadata cần có.
5. Viết hai bất biến để phát hiện sai lệch giữa nhóm và tổng.
6. Nếu cùng mã cho kết quả khác sau một tuần, nên kiểm tra những nguồn thay đổi nào trước khi kết luận hành vi khách hàng thay đổi?
7. Giải thích vì sao bản CSV tổng hợp có thể cần kiểm tra quyền công bố nếu một phân khúc có rất ít người.

### Gợi ý tự đối chiếu

**1. Chữ ký và validation.** Có thể nhận bảng user_id, registered_at, completed_at, is_test và platform; ngày đầu/cuối và as-of có múi giờ; horizon là số giờ dương. Kiểm tra user_id duy nhất, registered_at không thiếu, completed_at không sớm hơn registered_at, is_test Boolean và điều kiện đủ thời gian theo dõi. Hàm trả bảng tử số/mẫu số theo nhóm và tổng, kèm diagnostics.

**2. Phép tính.**

- Android: **220 / 400 = 55,00%**.
- iOS: **130 / 200 = 65,00%**.
- Web: **40 / 100 = 40,00%**.
- Tử số chung: **220 + 130 + 40 = 390**.
- Mẫu số chung: **400 + 200 + 100 = 700**.
- Tỷ lệ chung: **390 / 700 × 100% ≈ 55,71%**.

Trung bình không trọng số của 55%, 65% và 40% là **53,33%**, không phải 55,71%. Vì các nhóm khác kích thước, cần cộng tử số và mẫu số trước khi chia.

**3. Cohort chưa trưởng thành.** Không biến người chưa đủ 48 giờ thành thất bại. Báo riêng số chưa trưởng thành; sau khi đủ thời gian và dữ liệu hoàn chỉnh mới tính vào mẫu số KPI hoàn chỉnh.

**4. Bàn giao.** Có thể dùng summary.csv và manifest.json. Manifest nên gồm run_id, snapshot/source_ref, thời điểm trích xuất và chốt, cohort, window_hours, nhóm, điều kiện loại test, phiên bản mã, phiên bản thư viện, số lượng lọc và checksum của CSV.

**5. Bất biến.** Tổng denominator các nhóm phải bằng denominator TOTAL, tổng numerator các nhóm phải bằng numerator TOTAL. Đồng thời mọi nhóm cần thỏa **0 ≤ numerator ≤ denominator**.

**6. Kết quả thay đổi.** Kiểm tra nguồn có cập nhật trạng thái/backfill, mốc as-of khác, thay đổi tiêu chuẩn đủ điều kiện, độ trễ nạp, schema, cách phân loại, mã hoặc phiên bản thư viện. Chưa nên kết luận hành vi thay đổi trước khi xác minh nguyên nhân.

**7. Bảo vệ đầu ra.** Báo cáo nhóm rất nhỏ có thể tạo khả năng nhận diện lại hoặc lộ hoạt động cá nhân khi kết hợp nhiều bộ lọc. Cần xác nhận mức tổng hợp, người nhận, quyền sử dụng và điều kiện công bố phù hợp.

## 18. Checklist trước khi bàn giao kết quả phân tích

- [ ] Câu hỏi kinh doanh, người quyết định và phạm vi KPI đã được xác nhận.
- [ ] Hàm có tên, tham số, giá trị trả về, docstring và ví dụ sử dụng.
- [ ] Đơn vị phân tích, tử số, mẫu số, cửa sổ và điều kiện đủ tư cách rõ ràng.
- [ ] Tham số quan trọng được truyền tường minh; không phụ thuộc biến hoặc ngày ngầm.
- [ ] Đầu vào có schema, kiểm tra khóa, kiểu, timestamp và dữ liệu thiếu.
- [ ] Hàm không vô tình sửa DataFrame gốc.
- [ ] Kết quả trả cả bảng KPI lẫn diagnostics về các bước xử lý.
- [ ] Mẫu số 0 được xử lý là tỷ lệ chưa xác định, không gán 0% tùy tiện.
- [ ] Tổng phân khúc khớp TOTAL; tử số không vượt mẫu số của tỷ lệ chuyển đổi.
- [ ] Có bộ dữ liệu kiểm thử nhỏ tự tính tay và trường hợp biên.
- [ ] Logic phân tích được tách khỏi chức năng lưu tệp.
- [ ] Mỗi lần chạy có run_id và tệp kết quả không vô tình ghi đè bản cũ.
- [ ] CSV hoặc định dạng tương đương có đủ tử số, mẫu số, tỷ lệ và nhãn nhóm.
- [ ] Manifest có nguồn/snapshot, tham số, định nghĩa, as-of, phiên bản mã và môi trường.
- [ ] Có kiểm tra đọc lại tệp và cơ chế phát hiện byte đầu ra bị thay đổi.
- [ ] Người có quyền có thể chạy lại trên snapshot phù hợp hoặc đối chiếu bằng chứng.
- [ ] Kết quả và manifest không chứa thông tin cá nhân, bí mật hoặc trường vượt quyền.
- [ ] Có ghi giới hạn khi dữ liệu thiếu, đến muộn hoặc thay đổi giữa các lần chạy.
- [ ] Khi sửa định nghĩa hoặc dữ liệu nguồn, có phiên bản mới và thông báo ảnh hưởng tới kết luận đã dùng.

**Ghi nhớ:** Hàm phân tích có tham số giúp **tính một đại lượng theo quy tắc có thể đọc và kiểm thử**. Bộ tệp kết quả cùng manifest giúp đồng nghiệp biết **đã dùng dữ liệu nào, tham số nào, phiên bản nào và cách xác minh ra sao**. Đó là bước chuyển từ một con số trong notebook sang một kết quả Data Analytics có thể đối chiếu và dùng để hỗ trợ khuyến nghị kinh doanh.
