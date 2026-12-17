# Nhờ người khác tái hiện kết quả và ghi lại các bước còn thiếu

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao một phân tích chỉ chạy được trên máy của tác giả chưa đủ điều kiện để bàn giao hoặc đưa vào portfolio.
2. Thiết kế một lần kiểm tra tái hiện độc lập (independent reproducibility challenge) với phạm vi, đầu vào và tiêu chí thành công rõ ràng.
3. Chuẩn bị gói tái hiện để đồng nghiệp có thể bắt đầu từ môi trường sạch mà không cần nghe tác giả giải thích trước.
4. Quan sát và ghi lại các bước người thử phải tự suy đoán, hỏi thêm hoặc thực hiện ngoài tài liệu.
5. Phân biệt lỗi dữ liệu, môi trường, đường dẫn, quyền truy cập, logic, metric definition và diễn giải nghiệp vụ.
6. Ưu tiên các thiếu sót theo mức độ ảnh hưởng và rủi ro.
7. Sửa tài liệu/code, nhờ người khác chạy lại và lưu bằng chứng xác nhận.
8. Trình bày quy trình và kết quả kiểm tra trong hồ sơ năng lực Data Analyst một cách trung thực.

Bài thuộc chương **Hồ sơ năng lực Data Analyst** của dịch vụ **DATA_ANALYTICS**. Dịch vụ chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Nguyên tắc:** Hãy để một người chưa từng làm dự án thử tái hiện một kết quả cụ thể bằng đúng những gì bạn bàn giao. Mỗi lần họ phải đoán, hỏi riêng hoặc tự sửa một bước đều là bằng chứng về một khoảng trống cần ghi lại.

## 1. Vì sao cần người khác tái hiện kết quả?

Một notebook có thể chạy thành công trên laptop của tác giả nhưng thất bại trên máy đồng nghiệp vì:

- file đầu vào nằm ở thư mục cá nhân, không có trong gói bàn giao;
- một cell chỉ chạy được vì biến được tạo từ phiên làm việc trước;
- phiên bản thư viện khác làm thay đổi kiểu dữ liệu hoặc kết quả;
- notebook dùng ngày hiện tại thay vì cutoff cố định;
- người viết đã lọc một số dòng bằng tay nhưng không ghi lại;
- metric “retained user” chưa được định nghĩa;
- timezone, cửa sổ quan sát hoặc trạng thái event không rõ;
- biểu đồ đã được chỉnh bằng spreadsheet sau khi code chạy;
- một bước truy vấn warehouse phụ thuộc quyền truy cập không được nêu;
- người viết biết một ngoại lệ nghiệp vụ nhưng không ghi vào tài liệu.

Những thiếu sót này không nhất thiết làm kết quả sai. Tuy nhiên, chúng khiến người khác không thể kiểm chứng kết quả, khó cập nhật cho kỳ mới và không biết phần nào là quy trình chính thức.

Independent reproduction trả lời ba câu hỏi:

1. **Có thể chạy lại không?** Người khác có thể dựng môi trường, lấy đúng dữ liệu và chạy quy trình không?
2. **Có thể tạo cùng kết quả không?** Metric, bảng và biểu đồ có khớp tiêu chí đã định trước không?
3. **Có thể giải thích không?** Người khác có hiểu grain, assumptions, exclusions, limitations và cách diễn giải kết quả không?

Đây là một hoạt động kiểm tra chất lượng và kỹ năng giao tiếp phân tích. Nó không chứng minh mọi kết quả đều đúng tuyệt đối; nó cho biết quy trình có thể được kiểm tra độc lập đến mức nào.

## 2. Chọn một kết quả cụ thể để kiểm tra

Không yêu cầu đồng nghiệp tái hiện toàn bộ dự án ngay từ đầu. Hãy chọn một deliverable có ranh giới rõ:

- một KPI hoặc bảng tổng hợp;
- một biểu đồ trong báo cáo;
- một cohort/segment analysis;
- một mô hình hoặc phép kiểm định;
- một kết luận có ảnh hưởng tới quyết định.

Ví dụ, thay vì yêu cầu “hãy chạy lại dự án retention”, hãy yêu cầu:

> “Từ hai file dữ liệu mẫu và hướng dẫn trong repository, hãy tính D7 retention cho cohort đăng ký đầu tháng 01/2026, tạo bảng numerator/denominator và tái tạo biểu đồ. Kết quả cần khớp với expected output trong tolerance đã công bố.”

### 2.1. Reproduction contract

Trước khi mời người thử, ghi rõ:

| Thành phần | Nội dung cần xác định |
| --- | --- |
| Artifact | Bảng, metric, biểu đồ hoặc kết luận nào cần tái hiện? |
| Business question | Kết quả trả lời câu hỏi nào? |
| Population | Những người dùng/bản ghi nào thuộc phạm vi? |
| Grain | Một dòng đại diện cho user, event, booking hay cohort? |
| Inputs | File/table nào, snapshot nào, kỳ nào? |
| Metric definition | Numerator, denominator, filters và cửa sổ thời gian? |
| Environment | Python/R version, packages và system requirements? |
| Run command | Lệnh chính xác để bắt đầu? |
| Expected result | Số liệu/biểu đồ nào cần khớp? |
| Tolerance | Chấp nhận sai khác nào do rounding/numerical precision? |
| Exclusions | Điều gì không thuộc bài kiểm tra? |
| Reviewer | Ai thực hiện và ai ghi nhận kết quả? |

Không chọn tolerance sau khi đã thấy kết quả của người thử. Nếu kết quả cần khớp chính xác, hãy nói rõ; nếu phép tính floating-point hoặc mô hình stochastic có variation, hãy định nghĩa tolerance và random seed trước.

### 2.2. Phân biệt tái hiện với tái phân tích

| Hoạt động | Câu hỏi |
| --- | --- |
| Reproduction | Người khác có thể tạo lại cùng kết quả từ cùng inputs và method không? |
| Independent validation | Method và assumptions có hợp lý, dữ liệu có đáng tin không? |
| Extension | Có thể thêm segment, kỳ mới hoặc mô hình khác không? |
| Replication | Kết quả có xuất hiện trong dữ liệu/thời gian/địa điểm độc lập không? |

Một lần reproduction thành công chỉ hỗ trợ kết luận về khả năng tái tạo quy trình trong phạm vi đã thử. Nó không tự xác nhận causal claim, tính đại diện của dữ liệu hoặc external validity.

## 3. Chuẩn bị gói để người khác bắt đầu từ môi trường sạch

Người thử cần có đủ tài liệu để tự tìm đường, nhưng không cần nhận dữ liệu nhạy cảm hoặc quyền truy cập rộng hơn mức cần thiết.

### 3.1. Những thứ nên bàn giao

| Thành phần | Nội dung tối thiểu |
| --- | --- |
| README | Mục đích, scope, prerequisites và quick start |
| Metric dictionary | Định nghĩa metric, grain, numerator/denominator, filters |
| Input data | Fixture/approved snapshot hoặc hướng dẫn truy cập được duyệt |
| Data dictionary | Tên cột, kiểu dữ liệu, đơn vị, null meaning |
| Code | SQL/Python/R có version và entry point rõ |
| Environment | Lockfile, runtime version, system dependencies |
| Configuration | Period, cutoff, timezone, paths và parameters |
| Expected outputs | Golden metrics, output schema hoặc reference chart |
| Validation | Tests, reconciliation và known limitations |
| Run instructions | Lệnh chạy từ đầu và cách xử lý lỗi thường gặp |

Nếu dữ liệu thật không thể chia sẻ, tạo fixture tổng hợp/ẩn danh có cùng schema và các tình huống cần kiểm tra. Ghi rõ fixture không đại diện đầy đủ cho phân phối dữ liệu production. Không yêu cầu người thử sao chép dữ liệu cá nhân vào máy riêng.

### 3.2. README phải trả lời được câu hỏi đầu tiên

Khi người thử mở repository, họ không nên phải tìm tác giả để hỏi:

- Tôi cần cài gì?
- Tôi chạy ở thư mục nào?
- File đầu vào ở đâu?
- Kỳ và timezone nào được dùng?
- Lệnh nào tạo ra kết quả?
- Output sẽ nằm ở đâu?
- Làm sao biết run thành công?
- Nếu lỗi thì log nằm ở đâu?

Ví dụ quick start:

~~~text
PROJECT: D7 retention reproduction
ENTRY POINT: scripts/run_retention.py
RUNTIME: Python 3.12
DEPENDENCIES: requirements.lock
INPUTS:
  data/users.csv
  data/events.csv
PERIOD: 2026-01-01 to 2026-01-04
TIMEZONE: UTC
RUN:
  python scripts/run_retention.py --config config/reproduction.yaml
OUTPUTS:
  outputs/d7_retention.csv
  outputs/d7_retention.png
SUCCESS:
  tests pass and D7 numerator/denominator match reference
DETAILS:
  docs/metric_definition.md
~~~

Đây là ví dụ cấu trúc. Đường dẫn, lệnh và versions phải trùng với repository thực tế trước khi dùng.

### 3.3. Dọn những phụ thuộc ẩn

Trước khi giao, tự kiểm tra:

- notebook có chạy từ kernel mới theo thứ tự từ đầu đến cuối không?
- code có dùng absolute path tới máy tác giả không?
- có biến môi trường hoặc file local chưa được mô tả không?
- có query thủ công hoặc spreadsheet adjustment nào không?
- random seed và model parameters đã được lưu chưa?
- input có được freeze hoặc xác định bằng snapshot ID không?
- output có bị ghi đè bởi run cũ không?
- có secret/token hoặc dữ liệu nhạy cảm trong repository/log không?

Đừng tự sửa mọi thiếu sót trước khi người thử bắt đầu nếu mục tiêu là phát hiện chúng. Ghi lại trạng thái gói bàn giao ban đầu, rồi để người thử quan sát những gì thực sự thiếu.

## 4. Quy trình kiểm tra độc lập

### 4.1. Vai trò

- **Tác giả (author):** chuẩn bị gói, xác định expected result và không can thiệp trong lần chạy đầu.
- **Người thử (reviewer):** bắt đầu từ hướng dẫn được bàn giao, tự ghi lại hành động và trở ngại.
- **Người quan sát (observer):** có thể là tác giả hoặc một người thứ ba; ghi lại thời điểm và câu hỏi phát sinh mà không dẫn dắt.
- **Owner/approver:** quyết định mức độ rủi ro và có chấp nhận artifact hay cần sửa.

Trong dự án nhỏ, một người có thể kiêm observer và author. Tuy nhiên, người thực hiện reproduction vẫn cần là người chưa tự viết quy trình gốc.

### 4.2. Sáu giai đoạn

~~~mermaid
flowchart TD
    A["1. Freeze artifact, inputs and expected result"] --> B["2. Reviewer starts from clean environment"]
    B --> C["3. Record every command, question and workaround"]
    C --> D["4. Compare output and classify gaps"]
    D --> E["5. Fix docs/code and update changelog"]
    E --> F["6. A reviewer repeats the run"]
    F --> G{"Can reproduce within agreed criteria?"}
    G -- "No" --> D
    G -- "Yes" --> H["Accept handoff and publish evidence"]
~~~

### 4.3. Giai đoạn 1 — Freeze điểm xuất phát

Ghi lại:

- commit SHA;
- input snapshot ID hoặc file hashes;
- config và cutoff;
- runtime/dependency versions;
- expected output và tolerance;
- README/run instructions ở thời điểm bàn giao;
- người thử và thời gian bắt đầu.

Nếu người thử cần dùng dữ liệu live, chốt cutoff hoặc snapshot trước. Nếu input thay đổi giữa hai lần chạy, không thể phân biệt output khác do code hay dữ liệu.

### 4.4. Giai đoạn 2 — Cold start

Người thử nên:

1. Clone hoặc tải đúng repository/version.
2. Mở hướng dẫn và tự xác định prerequisites.
3. Tạo environment sạch hoặc container được chỉ định.
4. Lấy đúng fixture/snapshot bằng quy trình được duyệt.
5. Chạy lệnh từ đầu, không dùng kernel hoặc cache của tác giả.
6. Lưu command, logs, runtime và output.

Trong lần chạy đầu, tác giả không nên nhắn riêng “hãy chạy cell 4 trước” hoặc chỉ đường tới file bị thiếu. Nếu phải trợ giúp, ghi lại chính xác trợ giúp đó như một missing step.

### 4.5. Giai đoạn 3 — Quan sát và ghi bằng chứng

Ghi lại cả những thao tác tưởng như nhỏ:

- người thử phải tự tìm file;
- phải đổi working directory;
- phải chỉnh config;
- phải cài package không có trong lockfile;
- phải sửa tên cột;
- phải hỏi metric có tính event nào không;
- phải loại một số dòng bằng tay;
- phải sửa biểu đồ sau khi export;
- phải hỏi vì sao output không khớp expected result.

Không ghi “reviewer không hiểu” nếu vấn đề thực tế là hướng dẫn thiếu hoặc thuật ngữ không rõ. Mục tiêu là cải thiện artifact, không đánh giá cá nhân người thử.

### 4.6. Giai đoạn 4 — So sánh kết quả

So sánh theo thứ tự:

1. Input file/snapshot và row counts.
2. Schema, data types, nulls, unique keys.
3. Numerator, denominator và metric values.
4. Intermediate aggregates.
5. Final table và chart.
6. Interpretation và limitations.

Nếu final KPI khác, đừng chỉ sửa rounding ở bước cuối. Tìm tầng đầu tiên xuất hiện chênh lệch và lưu evidence ở đó.

### 4.7. Giai đoạn 5 — Sửa và cập nhật

Mỗi gap cần có:

- mô tả quan sát được;
- tác động;
- root cause đã xác nhận hoặc trạng thái chưa rõ;
- cách sửa;
- file/version thay đổi;
- người chịu trách nhiệm;
- bằng chứng kiểm tra sau sửa.

Không xóa log của lần chạy đầu. Lưu lại trạng thái trước sửa và liên kết với bản sửa.

### 4.8. Giai đoạn 6 — Independent rerun

Sau khi sửa, một người khác hoặc cùng reviewer từ môi trường sạch chạy lại theo hướng dẫn mới. Chỉ đánh dấu resolved khi:

- không cần workaround ngoài tài liệu;
- expected outputs khớp trong tolerance;
- tests và reconciliation pass;
- người thử hiểu metric definition và limitations;
- evidence/manifest được lưu.

Nếu tác giả phải tiếp tục hướng dẫn qua chat, gap đó chưa được giải quyết hoàn toàn.

## 5. Ví dụ thực hành: tái hiện D7 retention

Phần này minh họa cách một reviewer phát hiện định nghĩa và bước chạy còn thiếu bằng một dataset nhỏ. Dữ liệu hoàn toàn giả lập.

### 5.1. Câu hỏi và định nghĩa metric

**Business question:** Trong cohort đăng ký đầu tháng 01/2026, tỷ lệ user quay lại hoạt động vào ngày thứ 7 sau đăng ký là bao nhiêu?

Metric contract:

- **Population:** tất cả user có signup timestamp trong fixture và đã đủ thời gian quan sát D7.
- **Grain:** một dòng/user trong bảng users; event có thể nhiều dòng/user.
- **Qualifying event:** event_type = active.
- **D7 window:** khoảng \([signup\_at+7d,\ signup\_at+8d)\), tính theo UTC.
- **Numerator:** số user duy nhất có ít nhất một qualifying event trong D7 window.
- **Denominator:** tất cả user thuộc cohort đã mature đủ cửa sổ D7.
- **Metric:** numerator / denominator.
- **As-of cutoff:** 12/01/2026 00:00:00 UTC.

Lưu ý: Có tổ chức định nghĩa D7 là hoạt động đúng ngày thứ 7; tổ chức khác dùng “returned by day 7” hoặc cửa sổ ngày lịch. Không có một công thức có thể tự áp dụng cho mọi sản phẩm. Bài này chọn **exact day-7 window** để người thử có tiêu chí rõ.

### 5.2. Input fixture

users.csv:

~~~csv
user_id,signup_at_utc
u1,2026-01-01T12:00:00Z
u2,2026-01-01T12:00:00Z
u3,2026-01-02T09:00:00Z
u4,2026-01-02T09:00:00Z
u5,2026-01-03T18:00:00Z
u6,2026-01-03T18:00:00Z
~~~

events.csv:

~~~csv
event_id,user_id,event_at_utc,event_type
e1,u1,2026-01-08T12:00:00Z,active
e2,u2,2026-01-07T12:00:00Z,active
e3,u3,2026-01-09T09:00:00Z,active
e4,u4,2026-01-10T09:00:00Z,active
e5,u5,2026-01-10T18:00:00Z,active
~~~

Trong fixture:

- u1, u3 và u5 có event trong D7 window.
- u2 hoạt động ở day 6; u4 ở day 8.
- u6 không có event.
- Tất cả sáu user đều mature tại cutoff đã nêu.

Expected result:

| Metric | Giá trị |
| --- | ---: |
| Matured users (denominator) | 6 |
| Users active in D7 window (numerator) | 3 |
| D7 retention | **50,00%** |

### 5.3. Python implementation

~~~python
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

AS_OF = pd.Timestamp("2026-01-12T00:00:00Z")

users = pd.read_csv("data/users.csv")
events = pd.read_csv("data/events.csv")

users["signup_at_utc"] = pd.to_datetime(
    users["signup_at_utc"], utc=True, errors="raise"
)
events["event_at_utc"] = pd.to_datetime(
    events["event_at_utc"], utc=True, errors="raise"
)

assert users["user_id"].notna().all()
assert users["user_id"].is_unique
assert users["signup_at_utc"].notna().all()
assert events["event_id"].notna().all()
assert events["event_id"].is_unique
assert events["event_at_utc"].notna().all()
assert events["user_id"].isin(users["user_id"]).all()

users["d7_start"] = users["signup_at_utc"] + pd.Timedelta(days=7)
users["d7_end"] = users["signup_at_utc"] + pd.Timedelta(days=8)
users["matured_d7"] = users["d7_end"] <= AS_OF

active = events.loc[events["event_type"].eq("active")].merge(
    users[["user_id", "d7_start", "d7_end"]],
    on="user_id",
    how="inner",
    validate="many_to_one",
)
in_d7 = active.loc[
    active["event_at_utc"].ge(active["d7_start"])
    & active["event_at_utc"].lt(active["d7_end"]),
    "user_id",
].drop_duplicates()

eligible = users.loc[users["matured_d7"], "user_id"]
numerator = eligible.isin(in_d7).sum()
denominator = eligible.nunique()
assert denominator > 0
retention_d7 = numerator / denominator

assert denominator == 6
assert numerator == 3
assert abs(retention_d7 - 0.5) < 1e-12

result = pd.DataFrame([{
    "metric": "D7 retention (exact 7-day window)",
    "numerator": int(numerator),
    "denominator": int(denominator),
    "retention_rate": retention_d7,
    "as_of_utc": AS_OF.isoformat(),
}])
Path("outputs").mkdir(parents=True, exist_ok=True)
result.to_csv("outputs/d7_retention.csv", index=False)

fig, ax = plt.subplots(figsize=(5, 4))
ax.bar(["D7"], [retention_d7])
ax.set_ylim(0, 1)
ax.set_ylabel("Retention rate")
ax.set_title("D7 retention (exact 7-day window)")
ax.text(
    0, retention_d7, f"{numerator}/{denominator}",
    ha="center", va="bottom"
)
fig.tight_layout()
fig.savefig("outputs/d7_retention.png", dpi=150)
plt.close(fig)
print(result)
~~~

### 5.4. Base R implementation

~~~r
users <- read.csv(
  "data/users.csv",
  stringsAsFactors=FALSE
)
events <- read.csv(
  "data/events.csv",
  stringsAsFactors=FALSE
)

users$signup_at_utc <- as.POSIXct(
  users$signup_at_utc,
  format="%Y-%m-%dT%H:%M:%SZ",
  tz="UTC"
)
events$event_at_utc <- as.POSIXct(
  events$event_at_utc,
  format="%Y-%m-%dT%H:%M:%SZ",
  tz="UTC"
)
as_of <- as.POSIXct(
  "2026-01-12T00:00:00Z",
  format="%Y-%m-%dT%H:%M:%SZ",
  tz="UTC"
)

stopifnot(
  !anyNA(users$user_id),
  !anyDuplicated(users$user_id),
  !anyNA(users$signup_at_utc),
  !anyDuplicated(events$event_id),
  !anyNA(events$event_at_utc),
  all(events$user_id %in% users$user_id)
)

users$d7_start <- users$signup_at_utc + 7 * 86400
users$d7_end <- users$signup_at_utc + 8 * 86400
users$matured_d7 <- users$d7_end <= as_of

active <- events[events$event_type=="active",]
joined <- merge(
  active,
  users[,c("user_id","d7_start","d7_end")],
  by="user_id"
)
in_window <- joined[
  joined$event_at_utc >= joined$d7_start &
  joined$event_at_utc < joined$d7_end,
]
eligible <- users$user_id[users$matured_d7]
returned <- unique(in_window$user_id)
numerator <- sum(eligible %in% returned)
denominator <- length(unique(eligible))
retention_d7 <- numerator / denominator

stopifnot(
  denominator == 6L,
  numerator == 3L,
  abs(retention_d7 - 0.5) < 1e-12
)
print(data.frame(
  numerator=numerator,
  denominator=denominator,
  retention_d7=retention_d7
))
~~~

Đây là hai implementation minh họa cho cùng contract. Trong project thật, nên có một implementation production duy nhất; bản còn lại hữu ích để đối chiếu độc lập nếu team có nhu cầu và đủ nguồn lực.

### 5.5. Những câu hỏi reviewer cần tự phát hiện

Nếu tài liệu ban đầu chỉ ghi “D7 retention”, reviewer có thể phải hỏi:

- D7 là đúng ngày thứ 7 hay bất kỳ lúc nào trong 7 ngày đầu?
- Dùng UTC hay giờ địa phương?
- Event nào được tính là active?
- Denominator có loại user chưa đủ 7 ngày quan sát không?
- User có nhiều events được đếm một lần hay nhiều lần?
- Event đến muộn được xử lý theo event time hay ingestion time?
- Signup timestamp có thể null/duplicate không?
- Kết quả được tính theo user hay theo event?

Đây là các missing steps quan trọng hơn việc reviewer không nhớ cú pháp pandas.

## 6. Ghi lại các bước còn thiếu

### 6.1. Quy tắc ghi issue

Một issue log tốt mô tả điều đã xảy ra, không phán xét người thử. Ghi ngay khi phát sinh, không chờ đến cuối buổi mới nhớ lại.

Mỗi bản ghi nên có:

| Field | Ý nghĩa |
| --- | --- |
| gap_id | Mã duy nhất |
| timestamp | Thời điểm phát sinh |
| phase | Setup, input, run, validation, interpretation hay publish |
| observed_behavior | Reviewer đã làm gì hoặc thấy gì? |
| expected_behavior | Tài liệu/code đáng lẽ phải giúp reviewer làm gì? |
| missing_information | Bước/định nghĩa/quyền nào còn thiếu? |
| impact | Có chặn chạy, làm đổi kết quả hay chỉ gây chậm? |
| severity | Critical, high, medium hoặc low |
| evidence | Log, command, screenshot đã che dữ liệu nhạy cảm, output diff |
| root_cause | Đã xác nhận hay còn giả thuyết? |
| remediation | Thay đổi cần thực hiện |
| owner / due_date | Người chịu trách nhiệm và hạn xử lý |
| verification | Cách chứng minh đã sửa |
| status | Open, in progress, fixed, verified hoặc accepted risk |

### 6.2. Mẫu issue log

~~~text
GAP ID:
DATE / TIME:
REVIEWER:
RUN ID / CODE VERSION:
PHASE:

OBSERVED:
  What did the reviewer do?
  What happened?

EXPECTED:
  What should have happened according to the handoff?

MISSING STEP / AMBIGUITY:
  Which instruction, definition, dependency or permission was absent?

IMPACT:
  Blocked / wrong result / manual workaround / delay / interpretation risk

SEVERITY:
EVIDENCE:
ROOT CAUSE:
  Confirmed / suspected / unknown

REMEDIATION:
OWNER:
DUE DATE:
VERIFICATION:
STATUS:
~~~

### 6.3. Ví dụ gap log cho D7 retention

Giả sử reviewer thử package đầu tiên và ghi nhận:

| ID | Quan sát | Thiếu sót | Tác động | Mức độ |
| --- | --- | --- | --- | --- |
| GAP-01 | Lệnh đọc file thất bại trên máy mới | README không nói working directory và relative paths | Chặn chạy | High |
| GAP-02 | Reviewer cài package mới nhất và output khác | Không có lockfile/version | Khó tái hiện | High |
| GAP-03 | Reviewer dùng mọi event trong 7 ngày | D7 chưa định nghĩa exact-day hay rolling window | Có thể đổi metric | Critical |
| GAP-04 | User cuối cohort chưa đủ follow-up vẫn vào denominator | Không có maturity/cutoff rule | Bias rate xuống | Critical |
| GAP-05 | Reviewer đếm 5 event thành 5 users | Thiếu grain và dedup rule | Numerator sai | High |
| GAP-06 | Kết quả CSV đúng nhưng chart khác | Chart colors/order/labels không được sinh từ code | Output thiếu nhất quán | Medium |
| GAP-07 | Người thử không biết event nào hợp lệ | Không có qualifying-event dictionary | Metric không rõ | High |

Đây là ví dụ giả lập về các lỗi có thể phát hiện; không phải báo cáo từ một dự án thực tế.

## 7. Phân loại và ưu tiên khoảng trống

### 7.1. Nhóm nguyên nhân

| Nhóm | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Documentation gap | Thiếu quick start, cutoff, metric definition | Bổ sung hướng dẫn và ví dụ |
| Environment gap | Thiếu lockfile, package hoặc system dependency | Khóa môi trường và kiểm tra clean install |
| Data gap | Thiếu fixture, snapshot hoặc dictionary | Cung cấp input được duyệt và lineage |
| Access gap | Reviewer không có quyền đọc nguồn | Quy trình cấp quyền tối thiểu |
| Path/config gap | Absolute path, parameter hard-coded | Dùng relative paths/config rõ |
| Logic gap | Join fanout, denominator sai, duplicate | Sửa code và thêm tests |
| Time gap | Timezone, cutoff, late event không rõ | Chuẩn hóa timestamp và as-of rule |
| Metric gap | Numerator/denominator hoặc event mapping mơ hồ | Metric contract được owner duyệt |
| Visualization gap | Chart sửa thủ công, sort khác nhau | Sinh chart từ code có spec |
| Interpretation gap | Không nêu limitation hoặc causal scope | Bổ sung narrative và decision context |
| Governance gap | Không biết ai phê duyệt hoặc được chia sẻ gì | RACI, access và release rules |

### 7.2. Severity

| Mức | Tiêu chí | Ví dụ | Hành động |
| --- | --- | --- | --- |
| **Critical** | Có thể làm sai metric/kết luận, gây rủi ro dữ liệu hoặc phát hành sai | Denominator sai; snapshot không xác định; PII lộ | Dừng phát hành, xử lý trước |
| **High** | Không thể tái hiện hoặc thiếu bước trọng yếu | Không cài được môi trường; thiếu source; join sai grain | Chặn acceptance cho đến khi sửa |
| **Medium** | Kết quả chính có thể đúng nhưng phải workaround hoặc khó hiểu | Chart cần sửa tay; README thiếu troubleshooting | Sửa trước bàn giao chính thức hoặc chấp nhận có lý do |
| **Low** | Cải thiện usability, không ảnh hưởng kết quả | Tên file chưa nhất quán; thiếu ảnh minh họa | Đưa vào backlog |

Không đánh giá severity chỉ bằng thời gian mất. Một ambiguity nhỏ nhưng có thể đổi denominator có thể nghiêm trọng hơn một lỗi setup làm mất 10 phút.

### 7.3. Phân biệt blocker với câu hỏi làm rõ

- **Blocker:** reviewer không thể hoàn thành hoặc kết quả có thể sai; cần dừng và xử lý.
- **Clarification:** thông tin đã có nhưng cách diễn đạt chưa rõ; ghi lại rồi cập nhật docs.
- **Enhancement:** không ảnh hưởng khả năng tái hiện nhưng giúp người dùng thuận tiện hơn.
- **Accepted risk:** owner có thẩm quyền chấp nhận giới hạn có nêu lý do, phạm vi và thời hạn review.

Không tự chuyển một blocker thành accepted risk chỉ vì sắp đến deadline. Phải có người chịu trách nhiệm chấp thuận.

## 8. Tìm nguyên nhân gốc thay vì chỉ chữa triệu chứng

Khi output khác, kiểm tra từ đầu pipeline đến cuối:

1. **Input:** cùng file/snapshot, row count và hashes chưa?
2. **Schema:** column names, types, nulls, currency và timezone có giống không?
3. **Selection:** filters, status mapping, cohort window và exclusions có giống không?
4. **Transformation:** join keys, aggregation grain, deduplication và formulas có giống không?
5. **Statistics/model:** random seed, package version, parameters và split strategy có giống không?
6. **Output:** sort order, rounding, chart spec và export format có giống không?
7. **Interpretation:** cùng metric definition và scope nhưng lời giải thích có vượt quá evidence không?

### 8.1. Ví dụ: output khác do denominator

Tác giả báo D7 retention = 50% với 3/6 users. Reviewer báo 42,86% với 3/7 rows.

Điều tra:

- reviewer đã dùng bảng event-level sau join thay cho user-level denominator;
- một user có nhiều events tạo thêm dòng;
- denominator phải là unique matured users trong bảng users;
- numerator phải là unique users có event trong D7 window.

Root cause là grain/denominator, không phải rounding. Remediation: mô tả grain trong metric dictionary, thêm test unique user denominator và kiểm tra join cardinality.

### 8.2. Ví dụ: output khác do cutoff

Reviewer dùng thời điểm chạy hiện tại để xác định user đã mature D7. Tác giả dùng cutoff 12/01/2026. Nếu lần chạy sau được thực hiện vào tháng 3, cohort cũ vẫn mature nhưng dữ liệu late-arriving có thể khác.

Root cause là cutoff không được freeze. Remediation: đưa as-of cutoff và source snapshot vào config/manifest, không tính maturity bằng thời điểm hệ thống hiện tại trong pipeline tái hiện.

### 8.3. Ví dụ: output khác do event semantics

Reviewer tính mọi event trong 7 ngày đầu sau signup. Tác giả tính event đúng day 7. Cả hai có thể viết code đúng theo cách hiểu riêng nhưng metric khác nhau.

Root cause là metric contract không rõ. Remediation: định nghĩa window bằng timestamp, nêu boundary inclusive/exclusive và cung cấp test ở hai biên.

## 9. Sửa tài liệu và chứng minh gap đã đóng

### 9.1. Mapping gap sang remediation

| Gap | Remediation | Verification |
| --- | --- | --- |
| GAP-01 path | README ghi working directory, relative path và entry point | Chạy từ clean checkout |
| GAP-02 dependency | Thêm lockfile và runtime version | Restore environment từ lockfile |
| GAP-03 D7 meaning | Metric contract ghi exact 7-day window | Boundary tests day 6/day 7/day 8 |
| GAP-04 maturity | Thêm as-of cutoff và matured denominator | Test user chưa đủ D7 bị loại |
| GAP-05 grain | Deduplicate user IDs và validate join | Test nhiều events/user vẫn numerator một lần |
| GAP-06 chart | Sinh chart bằng code với labels/order cố định | So sánh output chart hoặc underlying data |
| GAP-07 event mapping | Data dictionary liệt kê qualifying events | Test active vs non-active event |

### 9.2. Test boundary quan trọng

Với D7 window \([signup+7d, signup+8d)\):

| Event time | Kết quả |
| --- | --- |
| Trước signup + 7 ngày một giây | Không tính |
| Đúng signup + 7 ngày | Tính |
| Trước signup + 8 ngày một giây | Tính |
| Đúng signup + 8 ngày | Không tính |

Test biên giúp tránh các lỗi so sánh greater-than thay cho greater-than-or-equal, hoặc less-than-or-equal thay cho less-than. Nếu business dùng ngày lịch địa phương, phải viết test theo timezone/calendar rule khác; không sao chép bảng này máy móc.

### 9.3. Evidence trước và sau sửa

Lưu:

- log lần chạy đầu;
- gap log và severity;
- commit trước/sau;
- diff tài liệu/code;
- test output;
- run manifest và input hashes;
- reviewer xác nhận lần chạy thứ hai;
- quyết định accepted/resolved.

Không cần đưa dữ liệu nhạy cảm hoặc toàn bộ logs lên portfolio công khai. Có thể dùng screenshot đã che thông tin, synthetic fixture, output aggregates và mô tả quy trình.

## 10. Đánh giá mức độ tái hiện thành công

Không chỉ ghi “reviewer chạy được”. Hãy đánh giá theo nhiều chiều.

### 10.1. Reproduction scorecard

| Dimension | PASS khi | Evidence |
| --- | --- | --- |
| Environment | Dựng được môi trường từ hướng dẫn/lockfile | Runtime versions, install log |
| Inputs | Lấy đúng snapshot/fixture và xác nhận hashes | Snapshot IDs, file hashes |
| Execution | Chạy từ clean start bằng lệnh được bàn giao | Command log, exit code |
| Data contract | Schema, grain, keys và timestamps đúng | Validation report |
| Metric | Numerator/denominator và result khớp contract | Golden metric comparison |
| Output | Bảng/biểu đồ được tạo tự động, không chỉnh tay | Output files and hashes |
| Interpretation | Reviewer giải thích đúng scope và limitations | Review notes |
| Documentation | Không cần bước ngoài hướng dẫn | Issue log rỗng hoặc gaps đã verified |

### 10.2. Mức độ kết quả

- **Fully reproduced:** người thử hoàn thành từ môi trường sạch, không cần trợ giúp ngoài tài liệu; output khớp trong tolerance.
- **Reproduced with documented intervention:** cần trợ giúp hoặc workaround; ghi rõ từng bước và chưa nên gọi là fully reproducible.
- **Partially reproduced:** một phần pipeline chạy được nhưng artifact hoặc metric quan trọng chưa khớp.
- **Not reproduced:** không thể chạy hoặc kết quả khác chưa giải thích.
- **Not testable:** thiếu quyền/dữ liệu được phép hoặc nguồn đã mất; ghi limitation và phạm vi chưa kiểm tra.

Không đổi “reproduced with help” thành “fully reproduced” sau khi đã sửa tài liệu. Hãy thực hiện một lần chạy mới để kiểm chứng.

### 10.3. So sánh output có ý nghĩa

Tùy artifact, so sánh:

- **Exact match:** row counts, IDs hoặc deterministic counts cần khớp chính xác.
- **Numeric tolerance:** floating-point/model results có tolerance được định trước.
- **Structural match:** schema, columns, sort/order và labels.
- **Visual match:** chart type, axis, categories, units và underlying values.
- **Interpretive match:** kết luận không thay đổi scope hoặc causal meaning.

Hash file có thể khác do metadata hoặc row ordering dù nội dung logic giống nhau. Nếu vậy, canonicalize/sort theo key rồi so sánh values/schema; không tuyên bố mismatch chỉ dựa trên hash khi định dạng có yếu tố không ổn định. Ngược lại, không bỏ qua hash mismatch nếu không giải thích được.

### 10.4. Ghi thời gian và mức trợ giúp

Các chỉ số vận hành hữu ích:

| Chỉ số | Cách ghi |
| --- | --- |
| Time to first successful run | Từ lúc bắt đầu đến lần chạy đầu tiên pass |
| Number of clarifying questions | Số câu hỏi phải hỏi tác giả |
| Manual interventions | Số thao tác không có trong tài liệu |
| Blockers | Số blocker theo severity |
| Output variance | Chênh lệch so expected output |
| Re-run count | Số lần cần chạy lại sau sửa |
| Verified gaps | Số gap đã có evidence đóng |

Đây không phải KPI để xếp hạng reviewer. Mục đích là đo chất lượng của gói bàn giao và xác định chỗ cần cải thiện.

## 11. Biến kết quả thành bằng chứng trong portfolio

Một case study tốt cho thấy bạn không chỉ tạo ra con số, mà còn giúp người khác kiểm chứng con số đó.

### 11.1. Cấu trúc case study

1. **Bối cảnh:** câu hỏi kinh doanh và artifact cần tái hiện.
2. **Phạm vi:** population, period, metric contract và limitations.
3. **Phương pháp:** code, SQL, environment và expected output.
4. **Kiểm tra độc lập:** ai thử, dùng môi trường nào, cách bắt đầu.
5. **Phát hiện:** những bước thiếu và ảnh hưởng.
6. **Cải tiến:** thay đổi docs/code/tests.
7. **Xác nhận:** kết quả lần chạy thứ hai và bằng chứng.
8. **Bài học:** điều gì đã thay đổi trong cách bạn thiết kế phân tích.

### 11.2. Ví dụ before/after

| Trước reproduction | Sau khi xử lý |
| --- | --- |
| Chỉ có notebook của tác giả | Có README và entry point |
| D7 chỉ được ghi tên | Có numerator, denominator, event và window |
| Dùng file local | Có fixture và đường dẫn tương đối |
| Package cài theo thói quen | Có runtime/dependency lock |
| Denominator lấy từ số dòng sau join | Đếm unique matured users |
| Không có cutoff | Có as-of timestamp và maturity rule |
| Chart chỉnh bằng tay | Chart được sinh từ script |
| Không có evidence | Có issue log, tests và reviewer confirmation |

### 11.3. Mẫu portfolio write-up

~~~text
PROJECT:
BUSINESS QUESTION:
ARTIFACT TO REPRODUCE:
DATA SCOPE / PRIVACY:
METRIC CONTRACT:
  grain:
  numerator:
  denominator:
  time window:
  cutoff:

INITIAL HANDOFF:
  repository / commit:
  environment:
  inputs:
  run command:
  expected result:

INDEPENDENT REVIEW:
  reviewer role:
  clean-start method:
  first-run outcome:
  help/workarounds required:

GAPS FOUND:
  gap ID / severity / impact:
  root cause:
  evidence:

REMEDIATION:
  documentation:
  code:
  tests:
  owner:

SECOND RUN:
  reviewer:
  output comparison:
  tests:
  remaining limitations:

LESSONS:
  what I changed in my analysis practice:
~~~

### 11.4. Chia sẻ bằng chứng an toàn

Portfolio công khai không cần chứa:

- dữ liệu cá nhân hoặc dữ liệu khách hàng;
- credentials, hostnames nội bộ hoặc connection strings;
- screenshots có email, IDs hoặc thông tin thương mại nhạy cảm;
- raw logs chứa query parameters nhạy cảm;
- code độc quyền chưa được phép chia sẻ.

Có thể thay bằng synthetic data, schema đã giản lược, aggregate output, hình ảnh đã che thông tin và mô tả quy trình ở mức đủ để đánh giá năng lực.

## 12. Những lỗi thường gặp khi nhờ người khác tái hiện

### 12.1. Chỉ gửi notebook, không gửi môi trường

Notebook không cho biết dependency version, working directory, input snapshot hoặc cách khởi động. Hãy cung cấp lockfile, entry point và clean-start instructions.

### 12.2. Hướng dẫn miệng trước khi thử

Nếu tác giả giải thích toàn bộ trước khi reviewer bắt đầu, bài kiểm tra không còn phản ánh chất lượng tài liệu. Lần đầu nên dùng handoff package; mọi trợ giúp đều được log.

### 12.3. Chỉ so sánh con số cuối

Hai kết quả có thể tình cờ giống nhau dù logic khác. Hãy so sánh input, row counts, intermediate metrics, denominator và output structure.

### 12.4. Không chốt expected result

Không có baseline và tolerance thì không thể nói output có khớp hay không. Định nghĩa expected result trước khi chạy, nhưng không tiết lộ đáp án theo cách làm mất tính độc lập của reviewer.

### 12.5. Sửa file ngay trong lúc reviewer đang chạy

Thay đổi code/config giữa chừng làm mất khả năng xác định phiên bản đã được thử. Hãy đóng băng run, ghi gap, tạo commit mới rồi chạy lại.

### 12.6. Ghi issue theo cảm nhận

“Khó dùng” không đủ để sửa. Ghi thao tác, thông báo lỗi, bước thiếu, tác động và evidence cụ thể.

### 12.7. Chỉ nhờ đúng một người rất quen dự án

Người đã biết domain có thể tự điền các bước thiếu. Khi có thể, chọn reviewer hiểu phân tích dữ liệu nhưng chưa tham gia dự án. Nếu chỉ có một reviewer, ghi rõ giới hạn này.

### 12.8. Đánh đồng reproducibility với correctness

Một công thức sai vẫn có thể được tái hiện hoàn hảo. Sau reproduction cần có independent validation về data quality, assumptions và phương pháp; hai hoạt động trả lời hai câu hỏi khác nhau.

## 13. Tổ chức buổi reproduction hiệu quả

### 13.1. Timebox tham khảo

| Thời gian | Hoạt động |
| --- | --- |
| 5 phút | Nhận gói và đọc reproduction contract |
| 10 phút | Clean setup và kiểm tra input |
| 20–30 phút | Chạy pipeline, ghi câu hỏi/workaround |
| 10 phút | So sánh output và đánh dấu gaps |
| 10 phút | Debrief, xác nhận issue log và owner |

Thời lượng thay đổi theo độ phức tạp; đừng ép reviewer hoàn thành nếu source access hoặc environment cần quy trình phê duyệt riêng.

### 13.2. Câu hỏi debrief

Hỏi reviewer:

1. Bước nào bạn phải đoán?
2. Có thuật ngữ hoặc metric nào chưa rõ?
3. Bạn có biết file/snapshot nào được dùng không?
4. Có thao tác nào phải làm ngoài README?
5. Output nào khiến bạn không chắc mình đã chạy đúng?
6. Bạn có thể giải thích numerator, denominator và cutoff không?
7. Nếu chạy kỳ mới, bạn cần sửa parameter nào?
8. Nếu source thiếu hoặc trễ, bạn biết dừng ở đâu và báo ai không?

Tránh hỏi “Bạn có thấy tài liệu ổn không?” vì câu trả lời có thể lịch sự nhưng không chỉ ra vấn đề cụ thể.

### 13.3. Chốt action items

Cuối buổi, đọc lại từng gap:

- reviewer xác nhận mô tả đúng điều đã xảy ra;
- author xác nhận hoặc đánh dấu root cause chưa rõ;
- owner và due date được chỉ định;
- severity và publish impact được thống nhất;
- cách verification được ghi trước khi sửa;
- lịch independent rerun được đặt.

## 14. Bài tập thực hành

**Quy tắc:** Bài A–F sử dụng ví dụ D7 retention trong mục 5 và quy trình reproduction của bài. Mỗi bài là một tình huống riêng; không cộng dồn giả định giữa các bài.

### Bài A — Viết reproduction contract

Hãy viết contract cho D7 retention fixture:

1. Nêu business question và artifact cần tái hiện.
2. Xác định population, grain và qualifying event.
3. Viết chính xác D7 time window và timezone.
4. Nêu numerator, denominator và as-of cutoff.
5. Nêu expected result và tolerance.
6. Ghi rõ những điều không thuộc phạm vi bài kiểm tra.
7. Nêu tối thiểu năm input/output hoặc environment fields cần bàn giao.

### Bài B — Quan sát cold start

Một reviewer được giao repository nhưng:

- không biết chạy lệnh từ thư mục nào;
- phải tự cài pandas;
- không biết D7 là exact day 7 hay rolling 7 days;
- chạy ra numerator 3 nhưng denominator 7;
- phải sửa đường dẫn CSV bằng tay.

1. Tạo ít nhất năm gap records.
2. Phân loại từng gap theo nhóm nguyên nhân.
3. Gán severity và giải thích.
4. Chỉ ra gap nào có thể làm sai metric.
5. Đề xuất remediation và verification cho từng gap.

### Bài C — Đối chiếu D7 result

Dữ liệu fixture có 6 users, trong đó u1, u3 và u5 hoạt động trong D7 window.

1. Tính numerator, denominator và D7 retention.
2. Nếu reviewer đếm event rows thay vì unique users, lỗi grain nằm ở đâu?
3. Nếu một user có 4 qualifying events, numerator thay đổi bao nhiêu?
4. Nếu u6 chưa đủ thời gian quan sát D7 tại cutoff, denominator còn bao nhiêu?
5. Nếu numerator vẫn là 3, retention mới là bao nhiêu?
6. Nêu hai test cần thêm để ngăn lỗi này.

### Bài D — Phân loại reproduction outcome

Trong bốn tình huống:

1. Reviewer chạy từ clean environment, không hỏi tác giả, output khớp.
2. Reviewer chạy được sau khi tác giả gửi riêng một lệnh cài package bị thiếu.
3. Pipeline chạy nhưng kết quả khác vì source snapshot không được freeze.
4. Reviewer không thể lấy dữ liệu do policy không cho phép cấp quyền, nhưng fixture public đã chạy đúng.

Hãy gán Fully reproduced, Reproduced with documented intervention, Partially reproduced/Not reproduced hoặc Not testable. Giải thích phạm vi mà mỗi trạng thái cho phép bạn tuyên bố.

### Bài E — Root cause và independent rerun

Tác giả và reviewer cùng chạy code nhưng retention khác nhau:

- tác giả: 50,00%;
- reviewer: 42,86%;
- numerator cả hai: 3;
- denominator tác giả: 6;
- denominator reviewer: 7.

1. Đề xuất thứ tự kiểm tra root cause.
2. Giả thuyết nào liên quan grain/denominator?
3. Bổ sung validation nào?
4. Sửa metric dictionary ra sao?
5. Nêu evidence cần lưu trước và sau sửa.
6. Khi nào được đánh dấu gap resolved?

### Bài F — Viết portfolio case study

Viết case study 250–400 từ về một lần nhờ người khác tái hiện kết quả phân tích. Bài viết cần có:

1. Câu hỏi kinh doanh và artifact.
2. Phạm vi và metric contract.
3. Cách tổ chức independent reproduction.
4. Hai hoặc ba gaps phát hiện.
5. Thay đổi tài liệu/code/tests.
6. Kết quả lần chạy thứ hai.
7. Limitations và bài học.

Không dùng dữ liệu hoặc thông tin nội bộ chưa được phép công khai. Nếu chưa thực hiện reproduction thực tế, phải ghi đây là kế hoạch/bài mô phỏng, không trình bày như kết quả đã xảy ra.

### Rubric tự chấm

| Tiêu chí | Trọng số gợi ý |
| --- | ---: |
| Reproduction contract và metric clarity | 20% |
| Quan sát, evidence và issue log | 20% |
| Root-cause analysis và severity | 20% |
| Remediation và independent verification | 20% |
| Portfolio communication và limitations | 20% |

<details>
<summary>Đáp án và hướng dẫn tự đối chiếu</summary>

### Bài A

1. Business question: tỷ lệ user đăng ký đầu tháng 01/2026 có ít nhất một active event trong exact D7 window là bao nhiêu? Artifact: bảng numerator/denominator/rate và chart.
2. Population: tất cả users trong fixture đủ maturity; grain một user; qualifying event là event_type active.
3. Window: \([signup\_at+7d,\ signup\_at+8d)\), UTC.
4. Numerator: unique eligible users có ít nhất một event trong window. Denominator: unique users có d7_end không muộn hơn cutoff. Cutoff 12/01/2026 00:00:00 UTC.
5. Expected: 3/6 = **50,00%**. Tolerance: 1e-12 cho fixture rate; counts phải khớp chính xác.
6. Exclusions: rolling 7-day retention, calendar-day retention, cohort khác, event types ngoài active và production representativeness.
7. Fields: input paths/snapshot hashes, schema, Python/R version, dependency lock, cutoff/timezone, code SHA, command, output paths và expected values.

### Bài B

1. GAP-01: thiếu working directory — documentation/path gap, High, chặn chạy; README ghi cwd và relative paths, verify clean checkout.
2. GAP-02: dependency không khóa — environment gap, High, có thể đổi behavior; thêm lockfile, verify restore từ environment sạch.
3. GAP-03: D7 mơ hồ — metric gap, Critical, có thể đổi numerator; viết exact window và boundary tests.
4. GAP-04: denominator 7 — logic/grain/maturity gap, Critical nếu làm sai metric; kiểm tra unique matured users và join cardinality.
5. GAP-05: path phải sửa tay — path/config gap, High hoặc Medium tùy có làm sai input không; chuyển sang config/relative paths và kiểm tra input hash.

### Bài C

1. Numerator **3**, denominator **6**, rate \(3/6=\boxed{50,00\%}\).
2. Join event-level tạo nhiều dòng cho cùng user; nếu dùng row count làm denominator, grain đã đổi từ user sang event.
3. Nếu vẫn là một user, bốn events chỉ đóng góp **1** user vào numerator; tăng 0 user so với đếm một qualifying event.
4. Denominator còn **5** matured users.
5. \(3/5=\boxed{60,00\%}\).
6. Thêm test unique user denominator; test nhiều events của một user không làm tăng numerator; test maturity cutoff và D7 boundary.

### Bài D

1. **Fully reproduced**: clean environment, no assistance, output khớp.
2. **Reproduced with documented intervention**: package thiếu cho thấy handoff chưa đầy đủ; ghi gap và cần rerun sau khi thêm dependency lock.
3. **Not reproduced** hoặc **Partially reproduced** tùy phần pipeline chạy được; snapshot không cố định khiến so sánh không hợp lệ. Cần freeze input rồi chạy lại.
4. **Not testable** với production data vì access chưa được cấp; có thể nói public fixture đã tái hiện thành công trong phạm vi fixture, không tuyên bố production pipeline đã được kiểm chứng.

### Bài E

1. Kiểm tra input snapshot, unique users, maturity filter, join cardinality, numerator/denominator, rồi intermediate output.
2. Reviewer có thêm một row ở denominator; có thể dùng event-level rows, duplicate user hoặc user chưa mature.
3. Test uniqueness user_id; test unique matured denominator; assert expected count=6; test join validate many-to-one; test late/maturity cutoff.
4. Metric dictionary phải nói rõ grain user, unique numerator, unique matured denominator, exact D7 window và cutoff UTC.
5. Lưu log/manifest lần đầu, input hashes, output 3/6 và 3/7, gap ID, code diff, tests và output sau sửa.
6. Gap resolved khi reviewer chạy lại từ clean environment theo docs mới, denominator 6, numerator 3, rate 50%, tests pass và không còn workaround.

### Bài F

Không có một đoạn văn duy nhất bắt buộc. Một bài đạt cần nêu rõ đây là reproduction đã thực hiện hay mô phỏng, không phóng đại bằng chứng, nêu được gaps và cách verification. Nếu chưa có reviewer thật, viết “reproduction plan” hoặc “simulation exercise” thay vì “reviewer successfully reproduced”.

</details>

## 15. Checklist hoàn tất reproduction

### Trước buổi kiểm tra

- [ ] Chọn một artifact và viết reproduction contract.
- [ ] Freeze commit, input snapshot, config và expected result.
- [ ] Cung cấp fixture/dữ liệu được phép, data dictionary và metric definition.
- [ ] README có prerequisites, command, output path và troubleshooting.
- [ ] Environment/dependencies được ghi hoặc khóa.
- [ ] Xác định reviewer, observer và thời gian.
- [ ] Xác nhận không có secrets hoặc dữ liệu nhạy cảm trong gói.

### Trong buổi kiểm tra

- [ ] Reviewer bắt đầu từ môi trường sạch.
- [ ] Không hướng dẫn riêng trong lần chạy đầu; mọi trợ giúp được ghi.
- [ ] Lưu command, logs, timestamps và output.
- [ ] Ghi từng bước phải đoán, hỏi hoặc workaround.
- [ ] So sánh input, schema, grain, numerator, denominator và final output.
- [ ] Phân loại severity và impact.

### Sau buổi kiểm tra

- [ ] Issue log có evidence, owner và due date.
- [ ] Root cause được phân biệt với giả thuyết.
- [ ] Docs/code/tests được cập nhật có version.
- [ ] Expected outputs/tolerance không bị sửa để che mismatch.
- [ ] Independent rerun được thực hiện.
- [ ] Chỉ đánh dấu verified khi reviewer không cần workaround ngoài tài liệu.
- [ ] Portfolio write-up phản ánh đúng mức độ kiểm tra.
- [ ] Dữ liệu/logs công khai đã được kiểm tra privacy.

## 16. Những điều cần nhớ

1. **Người khác tái hiện được mới cho thấy quy trình có thể được bàn giao.** Một notebook chạy trên máy tác giả chưa đủ.
2. **Chốt reproduction contract trước.** Artifact, population, grain, metric, cutoff, inputs, expected result và tolerance phải rõ.
3. **Cold start làm lộ phụ thuộc ẩn.** Working directory, package, file local, quyền truy cập và thao tác thủ công đều cần được ghi nhận.
4. **Ghi sự kiện quan sát được.** Issue log mô tả hành động, kết quả, tác động và evidence, không phán xét reviewer.
5. **Ưu tiên gap có thể làm đổi kết quả.** Metric, denominator, maturity, snapshot và join grain thường quan trọng hơn chỉnh sửa trình bày.
6. **Tìm root cause từ input đến interpretation.** Đừng chỉ sửa con số cuối hoặc rounding.
7. **Sửa xong phải chạy lại độc lập.** Reproduction có trợ giúp không đồng nghĩa fully reproduced.
8. **Reproducibility không đồng nghĩa correctness.** Cần validation riêng cho dữ liệu, phương pháp và assumptions.
9. **Bảo vệ dữ liệu khi làm portfolio.** Dùng fixture tổng hợp và evidence đã che thông tin.
10. **Trình bày trung thực.** Nói rõ phạm vi, limitations, reviewer và mức độ kiểm chứng thực tế.

**Kết luận:** Nhờ một đồng nghiệp tái hiện kết quả là cách thực tế để phát hiện những điều tác giả đã vô tình coi là hiển nhiên. Khi mọi câu hỏi, workaround và chênh lệch được ghi lại, phân loại, sửa và xác nhận bằng một lần chạy độc lập, bạn có bằng chứng cụ thể rằng phân tích không chỉ tạo ra một con số mà còn có thể được người khác kiểm tra và tiếp tục sử dụng.

