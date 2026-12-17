# Ghi nhận quyết định làm sạch để kết quả có thể kiểm tra lại

## 1. Vì sao cần ghi lại từng quyết định làm sạch?

Trong **Data Analytics**, làm sạch dữ liệu không chỉ là đổi kiểu cột, xóa dòng trùng hoặc điền giá trị còn thiếu. Mỗi thao tác có thể thay đổi **đối tượng nào được đưa vào phân tích**, **cách tính một KPI** và **mức chắc chắn của khuyến nghị kinh doanh**. Khi một kết quả được dùng để đánh giá thử nghiệm, phân khúc khách hàng, dự báo hoặc quyết định phân bổ ngân sách, người kiểm tra phải có khả năng trả lời:

- Dữ liệu ban đầu đến từ đâu, được trích ở thời điểm nào và gồm những đối tượng nào?
- Phát hiện chất lượng dữ liệu nào khiến nhóm quyết định sửa, giữ, loại hoặc cách ly bản ghi?
- Quy tắc làm sạch được chọn là gì, dựa trên bằng chứng nghiệp vụ nào, do ai phê duyệt?
- Bao nhiêu dòng, khóa hoặc giá trị bị ảnh hưởng; KPI và kết luận thay đổi ra sao?
- Có thể chạy lại cùng phiên bản dữ liệu và mã để thu được kết quả tương đương không?
- Nếu phát hiện quy tắc làm sạch sai, có thể truy vết và tính lại mà không mất dữ liệu gốc không?

**Nhật ký quyết định làm sạch (data cleaning decision log)** là hồ sơ trả lời các câu hỏi đó. Nó không chỉ ghi câu “đã xóa trùng”, mà ghi **trùng theo khóa gì, vì sao được xem là trùng, xử lý khi hai bản ghi mâu thuẫn thế nào, có bao nhiêu trường hợp và cách kiểm tra sau xử lý**.

Mục tiêu bài học là thiết kế nhật ký đầy đủ nhưng dễ vận hành, gắn với một pipeline Python/R có thể tái lập; thực hiện đối soát trước/sau và giải thích ảnh hưởng đến kết quả phân tích. Chủ đề thuộc mảng **chất lượng dữ liệu**, phục vụ mục tiêu rộng hơn là chuyển câu hỏi kinh doanh thành bằng chứng và khuyến nghị có căn cứ.

## 2. Phân biệt phát hiện, quy tắc, quyết định và bằng chứng

Khi nhìn thấy một giá trị bất thường, **không nên lập tức sửa dữ liệu**. Hãy phân biệt bốn tầng:

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Quan sát / phát hiện** | Dữ liệu đang có vấn đề gì? | Checkout C204 có gross_amount_vnd = −50.000 |
| **Quy tắc chất lượng** | Theo định nghĩa nghiệp vụ, giá trị nào hợp lệ? | Giá trị đặt thuê gộp dự kiến phải không âm; hoàn tiền có trường và thực thể riêng |
| **Quyết định xử lý** | Cụ thể giữ, loại, sửa, gắn cờ hay chờ xác minh? | Giữ checkout trong phân tích chuyển đổi nếu sự kiện xác nhận hợp lệ, nhưng cách ly số tiền khỏi phép tính giá trị đặt thuê |
| **Bằng chứng và kiểm tra** | Dựa vào đâu và xác nhận kết quả bằng cách nào? | Đối soát hợp đồng trường dữ liệu, bản ghi đặt thuê gốc, số checkout và tổng giá trị trước/sau |

Một giá trị **khác thường** chưa chắc **sai**. Đặt thuê có số tiền 0 có thể xuất hiện khi áp dụng ưu đãi 100%; còn số tiền âm có thể hợp lệ trong bảng **hoàn tiền** nhưng không hợp lệ với trường **giá trị gộp dự kiến**. Bản ghi được xác nhận sau 28 giờ cũng không nhất thiết là lỗi: nó chỉ nằm ngoài cửa sổ 24 giờ của một KPI cụ thể.

Do đó, cần ghi **định nghĩa nghiệp vụ và phạm vi áp dụng** trước khi thực hiện phép sửa. Tránh quy tắc máy móc như “xóa mọi hàng có 0”, “điền mọi NULL bằng trung bình” hoặc “luôn giữ bản ghi mới nhất”.

## 3. Những thông tin tối thiểu của một quyết định làm sạch

Một dòng nhật ký có thể được lưu trong bảng quản lý chất lượng, tệp có phiên bản hoặc công cụ theo dõi công việc. Tối thiểu nên có các trường:

| Nhóm thông tin | Trường nên ghi | Ý nghĩa |
| --- | --- | --- |
| **Định danh** | decision_id, dataset, field, rule_version | Liên kết một quy tắc với một nguồn và phiên bản cụ thể |
| **Ngữ cảnh** | business_question, metric_affected, grain | Xác định kết quả kinh doanh nào có thể bị ảnh hưởng |
| **Phát hiện** | observed_issue, affected_count, sample_size | Ghi số bản ghi vi phạm và mẫu số cùng thời điểm |
| **Bằng chứng** | source_reference, data_contract, validation_query | Truy vết về hệ thống hoặc quy tắc nghiệp vụ xác nhận |
| **Quyết định** | action, predicate, replacement_or_exclusion, reason | Mô tả chính xác những gì sẽ làm và vì sao |
| **Đánh đổi** | risk, downstream_impact, alternatives_considered | Chỉ ra tác động không mong muốn, phương án khác và giới hạn |
| **Trách nhiệm** | author, reviewer, approved_at, status | Biết ai đề xuất, ai xác nhận và quy tắc đang ở trạng thái nào |
| **Tái lập** | source_snapshot, pipeline_version, run_id, parameters | Chạy lại đúng đầu vào và mã đã dùng |
| **Xác minh** | before_after_counts, assertions, reconciliation_result | Chứng minh đầu ra đúng theo quy tắc và không mất dữ liệu ngoài dự kiến |

**Ví dụ ghi không đủ:** “Loại các giá trị lỗi trong cột tiền”.

**Ví dụ có thể kiểm tra:** “DQ-004: trong nguồn checkout có một dòng C204 mang gross_amount_vnd âm, vi phạm quy ước giá trị gộp không âm; gắn cờ invalid_gross_amount và không đưa giá trị này vào tổng giá trị gộp cho đến khi đối soát. Không loại checkout khỏi phép đếm chuyển đổi vì trạng thái confirmed đã được kiểm tra độc lập. Đối soát trước/sau: 1 dòng bị gắn cờ; số checkout và tử số conversion không đổi.”

Khi dữ liệu nhạy cảm, nhật ký nên ghi **số lượng, mã quy tắc, tham chiếu tới bản ghi trong hệ thống có phân quyền**, tránh sao chép thông tin cá nhân hoặc số tiền/định danh không cần thiết vào log công khai.

## 4. Ví dụ xuyên suốt: bộ checkout cần làm sạch

Giả sử một nền tảng đặt thuê cần đánh giá **tỷ lệ checkout được xác nhận trong vòng 24 giờ** theo ngày bắt đầu. Bộ dữ liệu dưới đây **hoàn toàn giả định**, gồm 9 dòng xuất từ hệ thống và được kiểm tra ở mốc **03/11/2026 12:00 UTC+07:00**.

Các trường:

- **raw_row_id:** định danh dòng của lần trích xuất; phục vụ truy vết, không phải khóa checkout.
- **checkout_id:** định danh quy trình checkout.
- **started_at:** thời điểm checkout bắt đầu, cùng múi giờ UTC+07:00.
- **booking_status:** trạng thái nghiệp vụ tại thời điểm ghi nhận bộ dữ liệu.
- **confirmed_at:** thời điểm booking được xác nhận, nếu có.
- **gross_amount_vnd:** giá trị đặt thuê gộp dự kiến, đơn vị VND, không phải số tiền đã thu hoặc doanh thu thuần.

| Dòng | Checkout | started_at | booking_status | confirmed_at | gross_amount_vnd |
| --- | --- | --- | --- | --- | ---: |
| R01 | C201 | 01/11 09:00 | confirmed | 01/11 09:10 | 200.000 |
| R02 | C201 | 01/11 09:00 | confirmed | 01/11 09:10 | 200.000 |
| R03 | C202 | 01/11 10:00 | abandoned | — | 150.000 |
| R04 | C203 | 01/11 11:00 | confirmed | 01/11 11:15 | 0 |
| R05 | C204 | 01/11 12:00 | confirmed | 01/11 12:05 | −50.000 |
| R06 | C205 | *NULL* | confirmed | 01/11 14:03 | 120.000 |
| R07 | C206 | 01/11 14:00 | confirmed | 02/11 18:00 | 300.000 |
| R08 | C207 | 01/11 15:00 | confirmed | 01/11 15:04 | 180.000 |
| R09 | C208 | 01/11 16:00 | pending | — | 100.000 |

Giả định minh bạch phục vụ bài học:

1. **R01/R02 là bản sao của cùng payload** do cơ chế trích xuất thử lại; raw_row_id khác, các trường nghiệp vụ giống nhau. Đây không phải hai checkout.
2. C203 có **phiếu ưu đãi 100% đã được xác minh** ở nguồn nghiệp vụ, nên giá trị gộp dự kiến bằng 0 là hợp lệ theo quy định minh họa này.
3. C204 đã có **xác nhận booking hợp lệ**, nhưng giá trị gộp âm không phù hợp định nghĩa trường; vẫn có thể đếm checkout thành công, song số tiền phải đưa vào danh sách cần đối soát.
4. C205 thiếu started_at và không có nguồn thay thế đáng tin được cung cấp. Không tự suy diễn thời điểm bắt đầu từ confirmed_at.
5. C206 được xác nhận **sau 28 giờ**, tức hợp lệ về trạng thái nhưng nằm ngoài KPI 24 giờ.
6. C208 ở trạng thái pending tại mốc xem; vì đã qua 24 giờ, không được coi là thành công trong cửa sổ KPI. Khi có backfill hoặc sửa trạng thái, cần tính lại theo quy tắc kỳ đã chốt.

**Định nghĩa KPI:** mẫu số là số checkout bắt đầu hợp lệ trong ngày **01/11/2026** và đã có đủ 24 giờ theo dõi tại thời điểm chốt; tử số là số checkout trong mẫu số có booking được xác nhận từ thời điểm bắt đầu đến **không quá 24 giờ sau**. Đếm theo checkout_id duy nhất, không theo số dòng xuất hay số yêu cầu thanh toán.

## 5. Nhật ký quyết định cho bộ ví dụ

Một bản ghi tốt phải cho thấy **điều gì thay đổi** và **điều gì được giữ lại**. Dưới đây là nhật ký minh họa; các bằng chứng và phê duyệt là **giả định của tình huống học tập**, không phải xác nhận từ hệ thống thật.

| ID | Quan sát | Quy tắc và quyết định | Tác động lên dữ liệu | Xác minh |
| --- | --- | --- | --- | --- |
| **DQ-001** | R01 và R02 có cùng payload checkout C201 | Khử bản sao payload, giữ một dòng ổn định; lưu ID bản sao trong log kiểm soát | 9 → 8 dòng ở tập checkout duy nhất | COUNT(DISTINCT checkout_id) và truy vết R01/R02 |
| **DQ-002** | C205 thiếu started_at | Không đoán thời gian; cách ly khỏi cohort theo ngày, giữ ở danh sách cần bổ sung dữ liệu | 8 → 7 checkout đủ điều kiện cho cohort | 1 bản ghi có started_at thiếu được báo riêng |
| **DQ-003** | C203 có gross_amount_vnd = 0 | Giữ vì nguồn nghiệp vụ xác nhận ưu đãi 100% hợp lệ | Không giảm số checkout hoặc số thành công | Đối chiếu logic ưu đãi và quy tắc giá trị gộp |
| **DQ-004** | C204 có gross_amount_vnd = −50.000 | Gắn cờ giá trị tiền bất hợp lệ, không cộng vào giá trị gộp cho đến khi đối soát; vẫn giữ checkout để đo chuyển đổi | 1 giá trị tiền bị cách ly; mẫu số KPI giữ nguyên | Kiểm tra 1 trường hợp âm, đối soát số checkout |
| **DQ-005** | C206 confirmed sau 28 giờ | Giữ trạng thái nguồn, đánh dấu không thành công trong 24 giờ | Nằm trong mẫu số, không trong tử số KPI 24 giờ | So sánh confirmed_at với started_at + 24 giờ |
| **DQ-006** | C208 pending sau khi cohort đã đủ 24 giờ | Không tự đổi pending thành failed hay confirmed; đối với KPI 24 giờ, cờ thành công = false | Nằm trong mẫu số, không trong tử số | Kiểm tra thời điểm chốt, trạng thái và chính sách backfill |

Một thay đổi chỉ số do **định nghĩa KPI** (như DQ-005) phải được ghi rõ là **quy tắc tính toán**, không được tráo nhãn thành “sửa dữ liệu sai”. Việc **giữ nguyên** số 0 hợp lệ (DQ-003) cũng là một quyết định quan trọng: nếu chỉ ghi các dòng bị xóa, người kiểm tra sẽ không biết vì sao những ngoại lệ khác được giữ.

### Từ nhật ký đến số liệu đối soát

| Bước | Số dòng hoặc checkout | Lý do |
| --- | ---: | --- |
| Trích xuất thô | 9 dòng | Có một bản sao do thử lại |
| Sau khử bản sao payload | 8 checkout | R02 được ghi nhận là bản sao R01 |
| Ngoài cohort do thiếu started_at | 1 checkout | C205 được cách ly, không tự tạo ngày bắt đầu |
| **Cohort đủ điều kiện** | **7 checkout** | C201, C202, C203, C204, C206, C207, C208 |
| **Đặt thuê thành công trong 24 giờ** | **4 checkout** | C201, C203, C204, C207 |
| **Tỷ lệ hoàn tất 24 giờ** | **4/7 = 57,14%** | KPI theo quy tắc đã công bố |
| Giá trị gộp cần đối soát riêng | 1 checkout | C204: giá trị âm; không xóa khỏi KPI số lượt |

Nếu đếm *confirmed* trực tiếp trên 9 dòng raw sẽ có **7/9 = 77,78%**. Đây **không phải cùng metric** với 4/7: phép đếm thô có cả bản sao, checkout thiếu ngày bắt đầu và xác nhận ngoài cửa sổ. Chênh lệch giữa 77,78% và 57,14% phản ánh cả **sửa dữ liệu trùng** lẫn **áp dụng định nghĩa kinh doanh đúng**, không thể gán toàn bộ chênh lệch cho một bước làm sạch duy nhất.

## 6. Quy trình làm sạch có thể tái lập

~~~mermaid
flowchart TD
    A["Lưu dữ liệu nguồn bất biến + phiên bản"] --> B["Đọc metric contract và kiểm tra chất lượng"]
    B --> C["Phát hiện bất thường, ghi bằng chứng"]
    C --> D{"Quy tắc xử lý đã được xác nhận?"}
    D -->|"Chưa"| E["Cách ly, bổ sung điều tra và phê duyệt"]
    E --> D
    D -->|"Rồi"| F["Áp dụng quy tắc bằng mã có phiên bản"]
    F --> G["Ghi số dòng trước/sau và bản ghi ảnh hưởng"]
    G --> H{"Đối soát dữ liệu và KPI đạt?"}
    H -->|"Không"| I["Rà soát quy tắc, giữ nguồn gốc, tính lại"]
    I --> C
    H -->|"Có"| J["Lưu đầu ra, báo cáo, version và decision log"]
~~~

Một quy trình triển khai thực tế thường gồm:

1. **Đóng băng đầu vào:** ghi nguồn, thời điểm trích, bộ lọc, schema và snapshot/version của dữ liệu. Giữ raw để có thể chạy lại, tránh sửa trực tiếp tại chỗ.
2. **Xác lập hợp đồng đo lường:** định nghĩa đối tượng, grain, thời gian, tiêu chí hợp lệ, KPI và mức sai số đối soát.
3. **Ghi phát hiện:** thống kê số bản ghi trùng, khóa NULL, kiểu sai, trạng thái bất thường, độ trễ, các nhóm chịu ảnh hưởng; chỉ ghi số lượng/ID đã bảo vệ khi thích hợp.
4. **Đề xuất quy tắc:** viết điều kiện rõ ràng, tác động dự kiến, ví dụ trước/sau, phương án thay thế và lý do nghiệp vụ.
5. **Phê duyệt và áp dụng:** người sở hữu nghiệp vụ xác nhận những giả định thay đổi ý nghĩa KPI; mã chuyển đổi được lưu phiên bản và chạy xác định.
6. **Đối soát tự động:** kiểm tra số dòng, khóa, số loại/cách ly, bất biến nghiệp vụ, metric trước/sau; chặn phát hành nếu vượt ngưỡng rủi ro.
7. **Lưu và bàn giao:** liên kết đầu ra với snapshot, phiên bản mã, decision log, các kiểm tra và thời điểm chốt. Khi sửa quy tắc, chạy lại để tạo một phiên bản mới.

### Không “sửa thẳng” dữ liệu gốc

Ví dụ, thay C204 gross_amount_vnd từ −50.000 thành 0 trực tiếp trong bảng raw khiến người kiểm tra không còn phân biệt được **giá trị hệ thống gửi tới** với **giá trị analyst tự quyết định**. Tốt hơn là tạo các trường dẫn xuất như **amount_valid**, **gross_amount_for_reporting**, **validation_reason** hoặc lưu riêng tập cách ly, cùng quyết định và nguồn xác minh.

Nếu một quy tắc làm sạch sau này bị phát hiện sai, nhóm có thể chạy pipeline phiên bản mới trên snapshot raw, so sánh hai đầu ra và phát hành bản hiệu chỉnh có lịch sử thay đổi.

## 7. Mã Python minh họa từ quyết định đến đối soát

Đoạn mã bên dưới tạo dữ liệu giả định đúng bảng ví dụ, chuẩn hóa thời gian, khử bản sao payload và dựng metric. Mã **không tự động điền thời điểm thiếu hoặc sửa số tiền âm**. Trong hệ thống thật, cần lấy dữ liệu từ snapshot có kiểm soát, xác minh các giả định và bổ sung quy trình phê duyệt tương ứng.

~~~python
import pandas as pd

rows = [
    # raw_id, checkout_id, started_at, booking_status, confirmed_at, gross_amount_vnd, device
    ("R01", "C201", "2026-11-01T09:00:00+07:00", "confirmed", "2026-11-01T09:10:00+07:00", 200000, "mobile"),
    ("R02", "C201", "2026-11-01T09:00:00+07:00", "confirmed", "2026-11-01T09:10:00+07:00", 200000, "mobile"),
    ("R03", "C202", "2026-11-01T10:00:00+07:00", "abandoned", None, 150000, "mobile"),
    ("R04", "C203", "2026-11-01T11:00:00+07:00", "confirmed", "2026-11-01T11:15:00+07:00", 0, "desktop"),
    ("R05", "C204", "2026-11-01T12:00:00+07:00", "confirmed", "2026-11-01T12:05:00+07:00", -50000, "mobile"),
    ("R06", "C205", None, "confirmed", "2026-11-01T14:03:00+07:00", 120000, "desktop"),
    ("R07", "C206", "2026-11-01T14:00:00+07:00", "confirmed", "2026-11-02T18:00:00+07:00", 300000, "mobile"),
    ("R08", "C207", "2026-11-01T15:00:00+07:00", "confirmed", "2026-11-01T15:04:00+07:00", 180000, "desktop"),
    ("R09", "C208", "2026-11-01T16:00:00+07:00", "pending", None, 100000, "mobile"),
]

columns = [
    "raw_row_id", "checkout_id", "started_at", "booking_status",
    "confirmed_at", "gross_amount_vnd", "device",
]
raw = pd.DataFrame(rows, columns=columns)
assert len(raw) == 9

# DQ-001: nhận diện bản sao payload (không dùng raw_row_id làm khóa).
business_columns = [c for c in columns if c != "raw_row_id"]
is_duplicate = raw.duplicated(subset=business_columns, keep="first")
duplicates = raw.loc[is_duplicate, ["raw_row_id", "checkout_id"]].copy()
clean = raw.loc[~is_duplicate].copy()

assert duplicates["raw_row_id"].tolist() == ["R02"]
assert len(clean) == 8
assert clean["checkout_id"].is_unique

# Giữ giá trị gốc, thêm cột dẫn xuất; parse UTC để so sánh thời điểm.
clean["started_ts"] = pd.to_datetime(
    clean["started_at"], utc=True, errors="coerce"
)
clean["confirmed_ts"] = pd.to_datetime(
    clean["confirmed_at"], utc=True, errors="coerce"
)

# DQ-002: ghi nhận thiếu mốc bắt đầu, chưa được phép tự suy đoán.
missing_start = clean.loc[
    clean["started_ts"].isna(), ["checkout_id", "raw_row_id"]
]
assert missing_start["checkout_id"].tolist() == ["C205"]

# DQ-003, DQ-004: quy tắc tiền độc lập với chuyển đổi.
# DQ-003 đã được xác minh số tiền bằng 0 hợp lệ trong ví dụ.
clean["invalid_gross_amount"] = clean["gross_amount_vnd"] < 0
invalid_money = clean.loc[
    clean["invalid_gross_amount"], ["checkout_id", "gross_amount_vnd"]
]
assert invalid_money["checkout_id"].tolist() == ["C204"]
assert clean.loc[clean["checkout_id"].eq("C203"), "gross_amount_vnd"].iloc[0] == 0

# Hợp đồng KPI: cohort ngày 01/11 theo UTC+07, đã đủ 24 giờ quan sát.
cohort_start = pd.Timestamp("2026-11-01T00:00:00+07:00")
cohort_end = pd.Timestamp("2026-11-02T00:00:00+07:00")
as_of = pd.Timestamp("2026-11-03T12:00:00+07:00")
window = pd.Timedelta(hours=24)

eligible = clean.loc[
    (clean["started_ts"] >= cohort_start)
    & (clean["started_ts"] < cohort_end)
    & (clean["started_ts"] + window <= as_of)
].copy()

# DQ-005/006: giữ trạng thái nguồn; chỉ dẫn xuất cờ KPI 24 giờ.
eligible["completed_24h"] = (
    eligible["booking_status"].eq("confirmed")
    & eligible["confirmed_ts"].ge(eligible["started_ts"])
    & eligible["confirmed_ts"].le(eligible["started_ts"] + window)
)

denominator = len(eligible)
numerator = int(eligible["completed_24h"].sum())
completion_rate = numerator / denominator if denominator else float("nan")

assert denominator == 7
assert numerator == 4
assert round(completion_rate * 100, 2) == 57.14
assert set(eligible.loc[eligible["completed_24h"], "checkout_id"]) == {
    "C201", "C203", "C204", "C207"
}

print("Raw / deduplicated / eligible:", len(raw), len(clean), denominator)
print("Completed within 24h:", numerator)
print("Conversion rate: {:.2%}".format(completion_rate))
print("Duplicate rows:", duplicates.to_dict("records"))
print("Missing start:", missing_start.to_dict("records"))
print("Invalid gross amount:", invalid_money.to_dict("records"))
~~~

**Kết quả kỳ vọng:** 9 dòng raw, 8 checkout sau khử bản sao, 1 checkout thiếu mốc bắt đầu, 7 checkout thuộc cohort và đủ điều kiện, 4 checkout hoàn tất trong 24 giờ, tỷ lệ **57,14%**. Ngoài ra, có đúng 1 bản ghi giá trị gộp âm bị gắn cờ.

Trong ví dụ, **C204 vẫn nằm trong tử số chuyển đổi** vì tính hợp lệ của booking được xác nhận độc lập với tính hợp lệ của trường số tiền. Nếu cần tính **giá trị đặt thuê gộp**, phải dùng một phép đối soát và chính sách xuất số liệu riêng; không báo tổng tiền không đầy đủ như một tổng đã kiểm chứng.

**Giới hạn của mã minh họa:** bản sao payload ở đây được giả định đã chứng minh là cùng một nghiệp vụ. Trong dữ liệu thực, hai dòng cùng checkout_id nhưng **khác trạng thái hoặc giá trị** có thể là lịch sử cập nhật hợp lệ. Không dùng một lệnh drop_duplicates tùy tiện để chọn bản ghi “đúng”; cần xem event version, valid time, updated_at, thứ tự xử lý và nguồn có thẩm quyền.

## 8. Đối soát trước/sau: chứng minh không làm mất dữ liệu ngoài ý muốn

Chạy xong mã mà không báo lỗi **chưa đủ** để coi việc làm sạch là đúng. Mỗi quyết định cần có một phép xác minh tương ứng.

| Loại đối soát | Kỳ vọng ở ví dụ | Cách kiểm tra |
| --- | --- | --- |
| Số hàng trước/sau khử trùng | 9 raw → 8 checkout | 1 dòng bản sao được nhận diện và lưu tham chiếu |
| Tính duy nhất của checkout | 8 ID sau khử bản sao | Không có hai dòng cùng checkout_id trong dữ liệu snapshot ví dụ |
| Dòng thiếu mốc bắt đầu | 1 checkout C205 | Không tự tạo thời điểm và không đưa vào cohort |
| Kích thước cohort | 7 checkout | Tổng eligible khớp tập ID đã mô tả |
| Kết quả trong 24 giờ | 4 checkout | Tử số chỉ gồm C201, C203, C204, C207 |
| Giá trị tiền cần xác minh | 1 checkout C204 | Cờ bất hợp lệ tách khỏi cờ chuyển đổi |
| Tỷ lệ hoàn tất | 4/7 = 57,14% | Kiểm tra mẫu số, tử số, thời gian và cách làm tròn |

**Kiểm tra bất biến (invariant)** giúp phát hiện lỗi hệ thống mà ví dụ thủ công dễ bỏ qua:

- Sau chuẩn hóa một dòng trên checkout, **khóa checkout_id phải duy nhất và không rỗng** theo hợp đồng bảng.
- Giá trị trạng thái thuộc danh sách được chấp nhận; tên mới hoặc trạng thái ngoài danh sách phải được rà soát trước khi đổi tên.
- Event confirmed dùng cho KPI không thể được tính trong 24 giờ nếu không có started_at hợp lệ hoặc confirmed_at đứng trước started_at.
- Nếu có bảng trạng thái và bảng sự kiện riêng, tổng booking hợp lệ phải đối soát được theo cùng kỳ và phạm vi; chênh lệch phải có nguyên nhân được ghi.
- Bản ghi bị loại hoặc cách ly phải có **mã lý do** và số lượng phải được cộng vào báo cáo chất lượng.
- Các thay đổi logic phải có kiểm tra hồi quy đối với một mẫu đã xác minh và cả tổng số liệu theo kỳ/nhóm.

Không có một ngưỡng phần trăm cố định phù hợp với mọi cột. **Thiếu checkout_id** có thể là lỗi nghiêm trọng dù rất ít; trái lại **coupon_code rỗng** có thể hoàn toàn hợp lệ khi người dùng không nhập mã. Quy tắc chất lượng và ngưỡng cảnh báo phải gắn với quyết định kinh doanh.

## 9. Phân biệt làm sạch dữ liệu với chọn mẫu và định nghĩa KPI

Ba việc dễ bị gộp chung nhưng cần ghi thành quyết định riêng:

| Công việc | Ví dụ | Ảnh hưởng |
| --- | --- | --- |
| **Làm sạch / chuẩn hóa** | Nhận diện bản sao R02; chuẩn hóa múi giờ | Thay đổi cách biểu diễn và loại dữ liệu ghi lặp |
| **Chọn phạm vi phân tích** | Chỉ chọn checkout bắt đầu ngày 01/11 đã đủ 24 giờ | Quy định đối tượng và mẫu số của một nghiên cứu |
| **Định nghĩa kết quả** | C206 confirmed sau 28 giờ nên không tính thành công trong 24 giờ | Quy định tử số KPI, không sửa trạng thái nghiệp vụ |

Ghi riêng ba loại quyết định giúp tránh kết luận sai kiểu “sau làm sạch dữ liệu, conversion giảm mạnh”, khi thực tế một phần chênh lệch đến từ **định nghĩa lại conversion**.

Trong phân khúc, một quy tắc bỏ tất cả checkout thiếu thiết bị có thể làm tỷ lệ trên mobile/desktop không đại diện cho toàn bộ khách hàng. Trong A/B test, loại dữ liệu thiếu khác nhau giữa các nhánh có thể làm lệch hiệu ứng ước lượng. Khi dự báo, nếu cách điền giá trị sử dụng dữ liệu tương lai, mô hình bị **rò rỉ thông tin** và cho sai số quá lạc quan. Vì thế nhật ký cần ghi **mục đích phân tích, tác động dự kiến đến mẫu và kiểm tra độ nhạy**.

## 10. Khi gặp NULL, ngoại lệ, outlier hoặc bản ghi mâu thuẫn

### Thiếu dữ liệu

Trước hết phân biệt **thiếu thực sự**, **không áp dụng**, **đến muộn**, **chưa đủ thời gian quan sát** và **bị che do quyền truy cập**. Một giá trị NULL ở thời điểm chốt không thể mặc nhiên điền 0. Đối với khóa, thời gian hoặc biến kết quả cốt lõi, ưu tiên xác minh nguồn; nếu chưa có chứng cứ, **cách ly với lý do rõ ràng** thay vì đoán.

Khi cần imputation cho một mô hình thống kê, phải ghi phương pháp, biến đầu vào, giả định về cơ chế thiếu, cách đánh giá độ nhạy và quy tắc fit chỉ trên tập train (nếu làm dự báo). Imputation có thể giúp mô hình hoạt động nhưng **không biến dữ liệu chưa biết thành sự thật quan sát được**.

### Giá trị ngoại lệ

Một đơn đặt thuê giá trị rất lớn có thể là nghiệp vụ thật; loại theo percentiles hoặc z-score tùy tiện có thể làm giảm ước lượng doanh thu. Hãy kiểm tra điều kiện hợp lệ, đơn vị tiền tệ, quy đổi, loại giao dịch và nguồn xác minh. Nếu cần winsorize/cap để mô hình bớt nhạy, ghi đó là **lựa chọn mô hình hóa**, công bố ngưỡng, tỷ lệ bị tác động và kết quả không cap để đối chiếu.

### Trùng lặp và mâu thuẫn

“Hai dòng có chung ID” có thể là bản sao, bản ghi nhiều phiên bản, nhiều lần thanh toán hoặc lỗi khóa. Chọn hàng mới nhất chỉ hợp lý nếu bản ghi mới nhất là **trạng thái đích cần đo** và có timestamp đáng tin. Nếu phân tích lịch sử, việc giữ bản mới nhất có thể xóa mất chuyển trạng thái quan trọng.

Nếu hai nguồn cùng ghi số tiền khác nhau, phải xác định nguồn chuẩn **cho loại tiền đang đo** (giá niêm yết, giá đã giảm, tiền thu, tiền hoàn...). Không tự lấy trung bình hai con số rồi coi là dữ liệu đã được sửa.

### Sửa đổi kiểu và thời gian

Đổi “01/11/2026” thành ngày bằng phần mềm khác có thể hiểu thành **ngày 1 tháng 11** hoặc **ngày 11 tháng 1**. Cần ghi format nguồn, timezone, cách xử lý giá trị không parse được và ví dụ đối chiếu. Với tiền tệ, ghi VND, đơn vị nghìn/đồng và chính sách làm tròn.

## 11. Quản lý phiên bản để chạy lại và điều tra sai khác

Để một kết quả **có thể tái lập**, lưu mỗi lần chạy như một bộ tham chiếu có thể kiểm chứng:

| Thành phần cần lưu | Ví dụ nội dung |
| --- | --- |
| **Source snapshot** | Tên nguồn, phạm vi trích xuất, snapshot_id hoặc phiên bản file, thời điểm trích |
| **Schema / metric contract** | Phiên bản định nghĩa cột, trạng thái, grain, mốc 24 giờ và bộ lọc |
| **Cleaning rules** | Danh sách decision_id, phiên bản quy tắc, trạng thái phê duyệt |
| **Mã và môi trường** | Commit của repository, Python/R và phiên bản thư viện, tham số runtime |
| **Run metadata** | run_id, as_of, timezone, người hoặc hệ thống chạy, ngày chạy |
| **Đầu ra** | Vị trí snapshot sạch, số hàng, checksum/hash nếu phù hợp, bảng kiểm tra chất lượng |
| **Sản phẩm phân tích** | Notebook, biểu đồ, báo cáo, bảng KPI, tham chiếu đến run đã sinh kết quả |

Một **file đầu vào bất biến**, **mã có phiên bản**, **tham số rõ ràng** và **môi trường đủ xác định** giúp chạy lại. Hash/checksum giúp phát hiện nội dung đã thay đổi, nhưng **không chứng minh** bản thân dữ liệu là đúng. Nếu dữ liệu được cập nhật theo thời gian, “chạy lại query hôm nay” không mặc nhiên tái tạo được báo cáo đã chốt hôm qua; cần snapshot, time travel hoặc cơ chế lịch sử đủ đáng tin.

Đối với dữ liệu nhạy cảm, log nên giữ định danh đã được bảo vệ, số lượng tổng hợp và tham chiếu đến kho được phân quyền. Không đưa số điện thoại, tên khách, token thanh toán hoặc các thông tin không cần thiết vào tài liệu kiểm tra chất lượng.

### Ví dụ định dạng nhật ký máy đọc được

~~~yaml
decision_id: DQ-004
dataset: checkout_snapshot
field: gross_amount_vnd
rule_version: 1
grain: checkout_id
condition: "gross_amount_vnd < 0"
action: "flag_and_quarantine_monetary_value"
reason: "Giá trị đặt thuê gộp dự kiến phải không âm"
affected_rows: 1
affected_checkout_ids_reference: "secure_review_reference"
impact_on_booking_conversion: "none_when_booking_event_is_valid"
impact_on_gross_value: "unresolved_until_source_reconciliation"
status: "approved_in_training_scenario"
source_snapshot: "<snapshot_id>"
pipeline_version: "<commit_sha>"
verification: "one_invalid_value_flagged; booking_count_unchanged"
~~~

Các chuỗi trong ngoặc nhọn là **giá trị mẫu**, cần được điền từ hệ thống phiên bản/chạy thực tế. Lược đồ log chỉ là ví dụ: tổ chức có thể dùng bảng dữ liệu, ticket hoặc registry miễn sao **truy vết được từng quyết định**.

## 12. Quy trình rà soát và phê duyệt trong nhóm

Những quy tắc chỉ chuẩn hóa định dạng theo hợp đồng đã duyệt có thể tự động hóa, nhưng quy tắc ảnh hưởng ý nghĩa số liệu cần người có trách nhiệm xác nhận.

1. **Analyst/data engineer đề xuất:** gửi phát hiện, số lượng, phương án xử lý, ví dụ và tác động dự kiến.
2. **Chủ sở hữu nghiệp vụ xác nhận ý nghĩa:** xác định trường nào bắt buộc, trạng thái nào là kết quả thật, cách đếm theo kỳ và khả năng hợp lệ của ngoại lệ.
3. **Người rà soát kỹ thuật kiểm tra:** điều kiện lọc/khử trùng, khóa, thứ tự, timezone, tính quyết định khi chạy lại và khả năng khôi phục.
4. **Chạy đối soát và đánh giá độ nhạy:** kiểm tra KPI, phân khúc và kết quả theo các phương án hợp lý; giải thích khác biệt.
5. **Chốt phiên bản:** lưu quyết định, người duyệt, ngày hiệu lực, bản phát hành và liên kết các đầu ra.
6. **Theo dõi sau khi đưa vào pipeline:** kiểm tra tỷ lệ dòng bị gắn cờ, dữ liệu tới muộn và biến động bất thường sau triển khai.

Trạng thái của một quyết định có thể là **đề xuất → đang xác minh → đã duyệt → đã triển khai → đã xác nhận**, hoặc **từ chối/thay thế**. Nếu hai người rà soát bất đồng, ghi cả phương án và bằng chứng thay vì sửa im lặng trong notebook.

Khi một quy tắc làm thay đổi KPI đã công bố, cần ghi rõ **kỳ nào bị ảnh hưởng, có tính lại lịch sử không, ngày hiệu lực và cách thông báo bản hiệu chỉnh**. Người dùng dashboard không nên thấy số cũ thay đổi mà không có dấu vết.

## 13. Những lỗi thường gặp khi ghi nhận làm sạch

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ lưu notebook cuối, không lưu snapshot nguồn | Không biết dữ liệu gốc đã đổi hay chưa | Giữ phiên bản raw hoặc tham chiếu snapshot bất biến |
| Ghi “drop duplicates” nhưng không nêu khóa | Chạy lại bằng logic khác tạo số lượng khác | Ghi grain, tập cột/ID, tiêu chí chọn bản ghi và số dòng tác động |
| Tự điền NULL bằng 0 | Trộn giá trị thực với chưa biết | Phân biệt missing/not applicable và ghi giả định |
| Xóa outlier để biểu đồ “đẹp” hơn | Làm sai phân phối, doanh thu hoặc kết luận thử nghiệm | Xác minh nghiệp vụ, công bố ngưỡng và phân tích độ nhạy |
| Giữ bản ghi cập nhật mới nhất cho mọi KPI | Xóa mất lịch sử đã xảy ra | Xác định current state, as-of state hay lịch sử sự kiện cần đo |
| Không ghi tỷ lệ dữ liệu bị loại | Không biết mức mất mẫu | Báo số bị loại theo quy tắc, kỳ và phân khúc |
| Trộn thay đổi định nghĩa KPI với sửa dữ liệu | Ngộ nhận thay đổi số liệu là tác động làm sạch | Ghi riêng quy tắc chọn mẫu, metric và làm sạch |
| Xử lý dữ liệu thử nghiệm khác nhau giữa các nhánh mà không kiểm tra | Có thể tạo chênh lệch giả về hiệu ứng | Đối soát chất lượng theo nhánh, thời gian và nguồn chuẩn |
| Chỉ kiểm tra số hàng, bỏ qua giá trị và mối quan hệ | Vẫn có thể sai số tiền, trạng thái và khóa JOIN | Kiểm tra invariant, totals, phân khúc và mẫu nguồn |
| Ghi dữ liệu cá nhân trực tiếp vào log | Tăng rủi ro lộ thông tin | Chỉ lưu số lượng và tham chiếu bảo vệ phù hợp |

Một nguyên tắc kiểm tra đơn giản: **bất kỳ người phân tích nào không tham gia bước làm sạch cũng phải có thể trả lời “tại sao dữ liệu này bị thay đổi?” và “làm sao tái tạo con số?” từ tài liệu, mã và dữ liệu có quyền truy cập**.

## 14. Bài tập thực hành: chọn quyết định và giải thích KPI

### Đề bài

Đây là **bộ dữ liệu luyện tập độc lập**, không cộng với ví dụ ở mục 4. Một nền tảng đo tỷ lệ checkout được xác nhận trong 24 giờ, trích xuất sau khi các checkout trong bảng đã có đủ thời gian quan sát.

| Dòng | Checkout | Bắt đầu | Xác nhận | Trạng thái |
| --- | --- | --- | --- | --- |
| X1 | K11 | 01/11 09:00 | 01/11 09:30 | confirmed |
| X2 | K11 | 01/11 09:00 | 01/11 09:30 | confirmed |
| X3 | K12 | 01/11 10:00 | — | abandoned |
| X4 | K13 | 01/11 11:00 | 02/11 12:00 | confirmed |
| X5 | K14 | *NULL* | 01/11 14:00 | confirmed |
| X6 | K15 | 01/11 12:00 | 01/11 12:10 | confirmed |
| X7 | K16 | 01/11 13:00 | — | pending |

Giả định X1 và X2 là bản sao payload đã được đối soát; các thời gian trong bảng đều theo UTC+07:00.

**Yêu cầu:**

1. Ghi tối thiểu **ba dòng decision log** cho bản sao, timestamp thiếu và xác nhận muộn; với mỗi dòng hãy nêu điều kiện, hành động, số đối tượng chịu tác động và cách xác minh.
2. Tính số hàng raw, checkout duy nhất, số checkout đủ điều kiện cho cohort và tỷ lệ xác nhận trong 24 giờ.
3. Giải thích tại sao không nên lấy trạng thái confirmed của tất cả hàng làm tử số.
4. Nêu các thông tin phải lưu để một người khác có thể chạy lại phép tính sau ba tháng.

### Tự đối chiếu

- **Khử bản sao:** 7 dòng raw → **6 checkout duy nhất**, X2 được ghi nhận là bản sao của X1 theo các trường nghiệp vụ.
- **Thiếu mốc bắt đầu:** K14 phải được cách ly khỏi phép đo theo ngày khi chưa có nguồn bổ sung đáng tin; còn **5 checkout đủ điều kiện**: K11, K12, K13, K15, K16.
- **Trong 24 giờ:** K11 và K15 thành công. K13 xác nhận sau **25 giờ** nên không thuộc tử số 24 giờ; K12 và K16 không có xác nhận trong cửa sổ. Kết quả **2/5 = 40%**.
- Đếm các dòng confirmed trong raw sẽ thu được **5/7**, nhưng đây là phép đếm sai grain và sai cửa sổ thời gian, không cùng định nghĩa với KPI.
- Những thứ cần lưu gồm định nghĩa cohort/24 giờ, source snapshot, thời điểm chốt, timezone, mã/quy tắc khử trùng, cách xử lý started_at NULL, phiên bản môi trường, run_id, kết quả đối soát và các phê duyệt cần thiết.

Đáp án nêu cách xử lý hợp lý **theo giả định của bài**. Trong một hệ thống thật, nếu phát hiện K14 có thời điểm bắt đầu hợp lệ ở nguồn chuẩn, cần ghi quyết định bổ sung có bằng chứng, tính lại cohort và phát hành phiên bản kết quả mới.

## 15. Checklist bàn giao kết quả làm sạch

- [ ] Đã xác định câu hỏi kinh doanh, metric, tập dữ liệu và **grain** cần phân tích.
- [ ] Raw được giữ nguyên hoặc có snapshot/version đủ tin cậy để tái lập.
- [ ] Mỗi phát hiện có **quy tắc nghiệp vụ**, mức độ ảnh hưởng và bằng chứng liên quan.
- [ ] Mỗi quyết định có **ID, điều kiện xử lý, tác động, người chịu trách nhiệm và trạng thái duyệt**.
- [ ] Đã ghi rõ quy tắc nào **sửa dữ liệu**, quy tắc nào **chọn mẫu**, quy tắc nào **định nghĩa KPI**.
- [ ] Không tự suy diễn khóa, thời điểm, trạng thái hoặc giá trị tiền khi thiếu nguồn xác minh.
- [ ] Đã ghi số dòng trước/sau, số dòng bị loại/cách ly và kết quả đối soát theo từng quy tắc.
- [ ] Có kiểm tra bất biến: khóa duy nhất, trạng thái hợp lệ, thời gian, quan hệ JOIN và tổng hợp KPI.
- [ ] Đã đánh giá thay đổi đối với các phân khúc, kỳ thời gian, thử nghiệm hoặc mô hình dự báo liên quan.
- [ ] Đã ghi phiên bản **nguồn, code, tham số, môi trường, run_id và đầu ra**.
- [ ] Có khả năng tái chạy, so sánh hai phiên bản hoặc khôi phục từ dữ liệu gốc.
- [ ] Nhật ký và bằng chứng không để lộ dữ liệu cá nhân hoặc thông tin không cần thiết.
- [ ] Nếu KPI thay đổi so với báo cáo cũ, có giải thích, mốc hiệu lực và người phê duyệt bản cập nhật.

**Ghi nhớ:** Một bảng “sạch” chỉ hữu ích khi người khác biết **dữ liệu nào đã đổi, vì sao đổi, thay đổi đó ảnh hưởng phép đo nào và cách kiểm tra lại**. Việc ghi nhận quyết định làm sạch tạo cầu nối giữa chất lượng dữ liệu, phân tích Python/R, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và những khuyến nghị kinh doanh có thể bảo vệ bằng chứng.
