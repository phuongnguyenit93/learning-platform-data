# Giữ dữ liệu gốc cùng quy trình biến đổi có thể tái lập

> **Chương:** Làm sạch và biến đổi  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao một bảng “đã làm sạch” chưa đủ đáng tin?

Một nhóm phân tích xuất báo cáo số đơn thuê hợp lệ của tháng 6. Ngày hôm sau, báo cáo của **cùng tháng** thay đổi mặc dù truy vấn trông không khác. Một người khác chạy notebook cũ lại thu được số khác lần trước. Không ai giải thích được vì sao: dữ liệu thô đã bị ghi đè, cách chuẩn hóa trạng thái đổi, có bản ghi cập nhật đến muộn, hay thư viện xử lý ngày giờ thay đổi?

Làm sạch dữ liệu không chỉ có nghĩa là xóa bản ghi trùng, sửa chuỗi và điền giá trị thiếu. Trong phân tích kinh doanh, ta cần **giữ được bằng chứng gốc và tái lập được đường đi từ đầu vào đến kết quả**:

\[
\text{Kết quả}
= f(\text{snapshot nguồn},\ \text{quy tắc biến đổi},\ \text{tham số},\ \text{môi trường}).
\]

**Giữ dữ liệu gốc (raw preservation)** nghĩa là lưu bản nguồn đã nhận **nguyên trạng** kèm metadata để còn truy vấn, điều tra và kiểm toán theo chính sách lưu giữ. **Biến đổi có thể tái lập (reproducible transformation)** nghĩa là khi dùng lại đúng đầu vào, đúng phiên bản mã, cấu hình và môi trường, ta có thể tạo ra cùng kết quả trong phạm vi được định nghĩa.

Hai mục tiêu khác nhau nhưng bổ sung cho nhau:

- Giữ bản gốc **mà không giữ logic biến đổi** vẫn khó giải thích KPI.
- Giữ code **mà liên tục đọc dữ liệu hiện tại** vẫn không tái tạo kết quả lịch sử.
- Giữ raw và code **nhưng không chốt mốc nguồn, bảng mapping, timezone, thư viện** vẫn có nguy cơ thay đổi ngoài ý muốn.

**Sau bài học, người học có thể:** phân biệt raw–staging–canonical–reporting; thiết kế pipeline không ghi đè dữ liệu gốc; làm sạch theo phiên bản; xử lý bản ghi trùng và cập nhật muộn; lưu manifest, kiểm tra bất biến, lập bảng đối soát và chạy lại báo cáo theo mốc chốt.

## 2. Chốt ngữ nghĩa nghiệp vụ trước khi sửa dữ liệu

Ví dụ xuyên suốt là báo cáo cho một **nền tảng cho thuê giả định**:

> Với những đơn **được tạo trong tháng 6/2026 theo giờ Việt Nam** và **không phải đơn thử nghiệm**, tại một mốc dữ liệu đã chốt, có bao nhiêu đơn ở trạng thái hợp lệ, bao nhiêu đơn hủy, và tổng giá trị gộp của các đơn hợp lệ là bao nhiêu?

| Thành phần | Định nghĩa sử dụng trong bài |
| --- | --- |
| Đơn vị phân tích | **Một `order_id` duy nhất**, lấy phiên bản trạng thái mới nhất **đã nhìn thấy tại mốc chốt** |
| Kỳ kinh doanh | `[2026-06-01 00:00 +07, 2026-07-01 00:00 +07)` trên `created_at` |
| Đơn hợp lệ | Trạng thái hiện tại trong **COMPLETED** hoặc **CONFIRMED** |
| Đơn hủy | Trạng thái **CANCELLED** |
| Trạng thái khác | **PENDING**, **REFUNDED**; không tự gộp vào hợp lệ |
| Loại test | Chỉ chọn `is_test_raw == False` đã xác nhận |
| Tiền | `amount_vnd`, **VND**, tổng giá trị gộp của đơn hợp lệ, không mặc định là doanh thu ghi nhận |
| Dữ liệu v1 | `amount_raw` tính theo **nghìn VND** |
| Dữ liệu v2 | `amount_raw` tính theo **VND** |
| Kênh | `organic`, `paid`, `seo` có ánh xạ được duyệt; mã lạ phải được gắn cờ |
| Khóa kênh thiếu | **MISSING_KEY**, khác với mã mới chưa được ánh xạ |
| Mốc chốt | `cutoff` là thời điểm những sự kiện đã **được tiếp nhận** vào snapshot báo cáo |
| Lịch sử | Mỗi lần cập nhật đơn là một **sự kiện phiên bản**, có `event_id`, `order_id`, `source_updated_at` và `ingested_at` |

**Không đồng nghĩa:** đơn được tạo trong tháng 6 **khác** đơn hoàn tất trong tháng 6; trạng thái hợp lệ **khác** điều kiện doanh thu kế toán. Nếu muốn đo “đơn từng hoàn tất”, không thể dùng nguyên định nghĩa **trạng thái mới nhất** dưới đây.

Trong dữ liệu thật, cần làm rõ **thời điểm nghiệp vụ**, **thời điểm hệ thống cập nhật**, **thời điểm tiếp nhận**, mô hình ghi sự kiện (append-only hay ghi đè), độ tin cậy của đồng hồ nguồn và quy tắc giải quyết phiên bản trùng thời điểm.

## 3. Bộ dữ liệu nguồn giả định: 12 dòng, không được sửa trực tiếp

Tất cả mã, thời gian và số tiền trong bài **chỉ phục vụ học tập**, không phải dữ liệu công ty. Nguồn trả bản ghi theo từng lần cập nhật đơn; dấu **—** ở cột kênh nghĩa là giá trị thiếu thật.

| event_id | order_id | version | source_updated_at (UTC) | created_at (UTC) | status_raw | amount_raw | channel_raw | test |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| E001 | O101 | v1 | 01/07 00:00 | 03/06 03:00 | `" completed "` | 500 | `" Organic "` | false |
| E002 | O102 | v1 | 01/07 00:01 | 10/06 03:00 | CANCELLED | 200 | paid | false |
| E003 | O103 | v1 | 01/07 00:02 | 15/06 03:00 | confirmed | 700 | SEO | false |
| E004 | O104 | v2 | 01/07 00:03 | 20/06 03:00 | COMPLETED | 850.000 | paid | false |
| E005 | O105 | v2 | 01/07 00:04 | 25/06 03:00 | completed | 400.000 | **—** | false |
| **E005** | **O105** | **v2** | **01/07 00:04** | **25/06 03:00** | **completed** | **400.000** | **—** | **false** |
| E006 | O106 | v2 | 01/07 00:05 | 28/06 03:00 | COMPLETED | 900.000 | organic | **true** |
| E007 | O107 | v2 | 01/07 00:06 | 29/06 03:00 | PENDING | 300.000 | paid | false |
| E008 | O108 | v2 | 01/07 00:07 | **30/06 17:00** | COMPLETED | 600.000 | paid | false |
| E009 | **O104** | v2 | **02/07 00:03** | 20/06 03:00 | **REFUNDED** | 850.000 | paid | false |
| E010 | O109 | v2 | **02/07 00:10** | 21/06 03:00 | completed | 600.000 | **affiliate** | false |
| E011 | O110 | v2 | 02/07 00:11 | **31/06 08:00 (sai)** | COMPLETED | 950.000 | organic | false |

Tất cả ngày ở bảng thuộc **năm 2026**, giờ là **UTC**. Giả sử `ingested_at_utc` bằng `source_updated_at_utc` **chỉ trong bộ ví dụ**; ngoài đời hai thời điểm có thể khác nhau đáng kể. Giả sử mỗi `source_updated_at` của cùng một đơn có thể dùng để sắp thứ tự cập nhật một cách đáng tin; nếu không, phải có **revision number/CDC sequence** do nguồn xác nhận.

Các tình huống có chủ ý:

1. **E005 xuất hiện hai lần giống hệt nhau:** lỗi giao nhận trùng kỹ thuật; có thể loại một bản sao **trong lớp biến đổi**, nhưng phải giữ cả hai ở raw.
2. **E004 và E009 cùng order_id O104:** đây **không phải lỗi trùng**. E009 là cập nhật trạng thái sau đó, từ COMPLETED sang REFUNDED.
3. **E010 đến ngày 02/07:** đơn được tạo ngày 21/06 nhưng sự kiện mới được nhận sau lần chốt đầu. Đây là ví dụ **dữ liệu đến muộn so với kỳ nghiệp vụ**.
4. **E008 ở 30/06 17:00 UTC:** là **01/07 00:00 +07**, không thuộc tháng 6 Việt Nam.
5. **E011 có ngày 31/06:** không thể parse thành ngày thật; phải cách ly, không được đoán là 30/06 hoặc 01/07.
6. **E005 thiếu kênh:** cần nhãn MISSING_KEY; **E010 có mã affiliate nhưng mapping chưa duyệt:** cần UNMAPPED_CODE riêng.
7. **v1 và v2 có cùng tên amount_raw nhưng khác đơn vị**; không được cộng trực tiếp.

### Kết quả cần giải thích theo từng lớp

| Bước | Số lượng và ý nghĩa |
| --- | --- |
| Raw được tiếp nhận | **12 dòng** |
| Loại một bản sao E005 **ở staging** | **11 sự kiện duy nhất**; raw vẫn còn 12 |
| Cách ly E011 do `created_at` không hợp lệ | **1 sự kiện lỗi** |
| Sự kiện còn thời gian dùng được | **10 sự kiện** |
| Lấy cập nhật mới nhất mỗi order_id tại 03/07 00:00 UTC | **9 đơn** (O101–O109) |
| Loại khỏi cohort vì tạo ngày 01/07 giờ VN | **O108**, còn 8 đơn tạo trong tháng 6 |
| Loại đơn test O106 | **7 đơn** phi test thuộc tháng 6 |
| Trong 7 đơn: hợp lệ / hủy / khác | **4 / 1 / 2** |
| Giá trị của 4 đơn hợp lệ | **2.200.000 VND** |

Các kết quả này sẽ được suy ra từ **cùng mã biến đổi**, không chỉnh từng hàng để cho ra đúng KPI.

## 4. Raw, staging, canonical, mart: mỗi lớp có một trách nhiệm

Một thiết kế dễ kiểm toán có thể chia thành bốn lớp:

| Lớp | Chứa gì? | Có được sửa bản ghi gốc? | Bằng chứng cần giữ |
| --- | --- | --- | --- |
| **Raw / landing** | Payload gốc, metadata nhận file/batch, định danh nguồn, thời điểm tiếp nhận | **Không sửa tại chỗ**; chỉ quản trị lưu giữ/phiên bản theo chính sách | Bytes gốc, checksum, source URI, ingestion run |
| **Staging / parsed** | Bản copy đã parse kiểu, nhận diện lỗi, cờ chất lượng, bản sao kỹ thuật | Được **tạo đầu ra mới**, không ghi đè raw | Quy tắc parse, bảng ngoại lệ, thống kê trước/sau |
| **Canonical / trusted** | Một mô hình dữ liệu thống nhất về grain, trạng thái, đơn vị, mapping và thời điểm | Có thể tái tạo từ raw và phiên bản quy tắc | Source/version, khóa, cách chọn revision, test |
| **Mart / reporting** | KPI và phân khúc đúng định nghĩa, có snapshot/as-of | Đầu ra có version, không sửa lịch sử âm thầm | Metric version, report/run ID, kết quả đối soát |

~~~mermaid
flowchart LR
  A["Nguồn giao dịch + metadata nhận"] --> B["RAW bất biến / snapshot"]
  B --> C["Staging: parse, gắn cờ lỗi, nhận diện duplicate"]
  C --> D["Canonical: chuẩn đơn vị, mã, grain, phiên bản"]
  D --> E["Mart: cohort tháng 6, KPI, phân khúc"]
  C --> F["Quarantine: bản ghi lỗi + lý do"]
  D --> G["Data quality checks"]
  E --> H["Report version + manifest"]
  F --> H
  G --> H
  B --> H
~~~

**Quarantine** là vùng lưu bản ghi **không đủ điều kiện để dùng**, kèm lý do, không phải “thùng rác”. Một lần backfill có thể xử lý được bản ghi trước đây bị cách ly, nhưng cần để lại lịch sử vì sao dữ liệu và báo cáo đã thay đổi.

Ở kho dữ liệu lớn, các lớp có thể được gọi là **bronze/silver/gold**; tên không quan trọng bằng quy tắc **nguồn bất biến, biến đổi minh bạch và có thể tái lập**.

## 5. Vì sao phải giữ raw thật, không chỉ giữ bảng đã clean?

Giữ `raw` là điều kiện để trả lời các câu hỏi điều tra:

- Về sau mới phát hiện `amount_raw` ở v1 tính bằng **nghìn VND**, không phải VND: có thể tính lại mọi kỳ mà không cần sửa giá trị tiền gốc.
- Có thay đổi mapping `affiliate`: cần đối chiếu mã nguồn thật, phiên bản và thời điểm phê duyệt, không chỉ nhóm chuẩn trước đây.
- Có bản ghi E005 lặp vì chuyển giao “at least once”: giữ nguyên dấu vết **nhận hai lần** để điều tra nguồn, nhưng không cho lỗi đó nhân đôi KPI.
- O104 đổi trạng thái sau thời điểm chốt: cần chứng minh **lần báo cáo trước đúng theo dữ liệu có sẵn lúc ấy**, không lấy trạng thái hiện tại để viết lại quá khứ.
- Một parser sau nâng cấp thư viện chấp nhận/khước từ ngày khác trước: có thể đánh giá tác động bằng đúng **chuỗi thô**.

**Raw bất biến không có nghĩa lưu thông tin cá nhân vô thời hạn hay bỏ qua quyền xóa dữ liệu.** Ở hệ thống thật cần mã hóa, phân quyền, phân loại dữ liệu nhạy cảm, chính sách lưu giữ/xóa theo yêu cầu pháp lý và quy trình xóa có kiểm toán. “Bất biến” là nguyên tắc **không sửa âm thầm bản đã được công nhận là nguồn**, trong **thời hạn được phép lưu**, không phải quyền giữ mọi dữ liệu mãi mãi.

### Snapshot và mã định danh nguồn

Nên ghi:

~~~text
source_system
source_dataset
source_schema_version
source_batch_id
source_object_uri / CDC offset
ingested_at_utc
source_updated_at_utc
capture_run_id
original_byte_size
original_sha256
record_count
retention_class
~~~

Hash SHA-256 của **bytes gốc** giúp xác nhận file đầu vào **không bị thay đổi**. Hash không chứng minh dữ liệu đúng nghiệp vụ; chỉ chứng minh bytes giống nhau. Với CDC/streaming, snapshot có thể được định danh bằng **offset/LSN + schema/version** thay vì một file duy nhất.

## 6. Quy trình biến đổi phải xác định được từ đầu vào tới đầu ra

Một phép biến đổi có tính tái lập nên là một hàm theo nghĩa vận hành:

\[
F(D,\ C,\ V,\ T) \longrightarrow (O,\ Q,\ M),
\]

trong đó:

- `D`: tập raw **đã chốt**, có hash hoặc snapshot ID.
- `C`: cấu hình nghiệp vụ, mapping, cửa sổ thời gian, timezone và chính sách xử lý NA.
- `V`: phiên bản code, phụ thuộc thư viện và data contract.
- `T`: mốc chốt dữ liệu (**as-of**), không dùng `now()` ngầm.
- `O`: bảng kết quả chuẩn hóa/báo cáo.
- `Q`: ngoại lệ, lỗi parse, trùng nguồn, mã chưa map, đối soát.
- `M`: manifest và provenance (nguồn gốc, phiên bản, checksum).

Các đặc điểm cần hướng tới:

1. **Deterministic:** cùng đầu vào + cấu hình + môi trường đã chốt → cùng đầu ra. Nếu có chọn dòng “mới nhất”, phải có thứ tự cập nhật đủ tin cậy, kể cả trường hợp timestamp trùng.
2. **Idempotent:** xử lý lại cùng batch theo cùng quy tắc không tạo thêm KPI/hàng trùng vì ghi phụ. Lưu ý một phép transform thuần không có side effect và một lần **ghi kết quả** idempotent là hai vấn đề riêng.
3. **Traceable:** biết mỗi kết quả được tạo từ raw batch, code, mapping, metric version và kỳ nào.
4. **Testable:** có bất biến về số dòng, khóa, đơn vị, khoảng thời gian và tổng KPI.
5. **Recoverable:** khi phát hiện sai logic có thể chạy lại từ raw bằng một phiên bản mới và đối soát với bản đã công bố.

Không gọi một notebook là tái lập chỉ vì có nút “Run all”: nếu nó lấy “dữ liệu mới nhất” mỗi lần, dùng cấu hình cá nhân hoặc gọi API không chốt phiên bản, kết quả lịch sử có thể đổi.

## 7. Python: dựng raw và giữ nguyên trong suốt phép biến đổi

Ví dụ code dùng **Python và pandas**. Các đoạn có thể chạy theo thứ tự trong cùng một phiên làm việc. Bộ dữ liệu được dựng tại chỗ; **không đọc/ghi vào hệ thống sản xuất**.

~~~python
import pandas as pd

# Các cột thô được giữ đúng ý nghĩa nguồn, không sửa trực tiếp.
rows = [
    ("E001", "O101", "v1", "2026-07-01T00:00:00Z",
     "2026-06-03T03:00:00Z", " completed ", 500, " Organic ", False),
    ("E002", "O102", "v1", "2026-07-01T00:01:00Z",
     "2026-06-10T03:00:00Z", "CANCELLED", 200, "paid", False),
    ("E003", "O103", "v1", "2026-07-01T00:02:00Z",
     "2026-06-15T03:00:00Z", "confirmed", 700, "SEO", False),
    ("E004", "O104", "v2", "2026-07-01T00:03:00Z",
     "2026-06-20T03:00:00Z", "COMPLETED", 850_000, "paid", False),
    ("E005", "O105", "v2", "2026-07-01T00:04:00Z",
     "2026-06-25T03:00:00Z", "completed", 400_000, None, False),
    # Một bản giao nhận trùng E005 y hệt, vẫn lưu ở raw.
    ("E005", "O105", "v2", "2026-07-01T00:04:00Z",
     "2026-06-25T03:00:00Z", "completed", 400_000, None, False),
    ("E006", "O106", "v2", "2026-07-01T00:05:00Z",
     "2026-06-28T03:00:00Z", "COMPLETED", 900_000, "organic", True),
    ("E007", "O107", "v2", "2026-07-01T00:06:00Z",
     "2026-06-29T03:00:00Z", "PENDING", 300_000, "paid", False),
    ("E008", "O108", "v2", "2026-07-01T00:07:00Z",
     "2026-06-30T17:00:00Z", "COMPLETED", 600_000, "paid", False),
    ("E009", "O104", "v2", "2026-07-02T00:03:00Z",
     "2026-06-20T03:00:00Z", "REFUNDED", 850_000, "paid", False),
    ("E010", "O109", "v2", "2026-07-02T00:10:00Z",
     "2026-06-21T03:00:00Z", "completed", 600_000, "affiliate", False),
    ("E011", "O110", "v2", "2026-07-02T00:11:00Z",
     "2026-06-31T08:00:00Z", "COMPLETED", 950_000, "organic", False),
]

raw_columns = [
    "event_id", "order_id", "source_version",
    "source_updated_at_raw", "created_at_raw",
    "status_raw", "amount_raw", "channel_raw", "is_test_raw",
]
raw = pd.DataFrame(rows, columns=raw_columns)

# Chỉ trong ví dụ: thời điểm nhận bằng thời điểm nguồn cập nhật.
# Hệ thống thật phải ghi ingestion timestamp của chính pipeline nhận.
raw["ingested_at_raw"] = raw["source_updated_at_raw"]

# Quy ước: từ đây KHÔNG sửa raw; mọi bước làm trên bản copy.
assert len(raw) == 12
assert raw.duplicated().sum() == 1
assert raw["order_id"].nunique() == 10
~~~

Bộ ví dụ chưa có dữ liệu cá nhân nhạy cảm. Trong thực tế, **không nên chụp toàn bộ raw vào notebook cá nhân rồi chia sẻ**, nhất là với tên, số điện thoại, địa chỉ hay ID nhạy cảm. Nơi lưu raw phải nằm trong vùng dữ liệu có quyền truy cập và chính sách retention.

### 7.1. Kiểm tra “bản copy không bị sửa ngầm”

~~~python
raw_before = raw.copy(deep=True)

work = raw.copy(deep=True)
work["status_normalized"] = (
    work["status_raw"].str.strip().str.upper()
)

# Trường mới có ở work, raw vẫn nguyên vẹn.
assert "status_normalized" not in raw.columns
pd.testing.assert_frame_equal(raw, raw_before)
~~~

Một `DataFrame.copy(deep=True)` giúp tách các cấu trúc bảng/cột thông thường của pandas, nhưng **không phải cơ chế lưu trữ raw bất biến cho hệ thống sản xuất**, và không bảo đảm sao chép sâu mọi đối tượng Python có thể nằm trong các cột kiểu object. Với dữ liệu thực, dùng **bản lưu nguồn được phiên bản hóa và quyền ghi hạn chế** làm nguồn sự thật.

## 8. Bước 1 — Nhận diện trùng kỹ thuật, nhưng không xóa cập nhật thật

Có hai tình huống thường bị gọi chung là “duplicate”:

| Tình huống | Ví dụ | Cách xử lý đúng |
| --- | --- | --- |
| **Trùng chính xác trong một lần giao nhận** | E005 xuất hiện hai dòng giống hệt | Giữ cả hai ở raw, lấy một sự kiện duy nhất trong staging |
| **Nhiều cập nhật của cùng một đơn** | E004 và E009 cùng order_id O104, khác source_updated_at/status | Giữ **cả hai phiên bản** trong lịch sử; chọn phiên bản phù hợp mốc chốt khi lập snapshot |
| **Trùng event_id nhưng payload khác** | Hai E005 khác số tiền | Cần **chặn/điều tra mâu thuẫn**, không tùy tiện giữ bản cuối |
| **Nhiều dòng sản phẩm trong một đơn** | Một order_id có ba items | Đổi grain về một dòng/order_id trước khi tính số đơn |

Ví dụ xử lý:

~~~python
def remove_exact_delivery_duplicates(input_raw: pd.DataFrame):
    work = input_raw.copy(deep=True)

    # Chỉ loại các dòng TRÙNG TẤT CẢ trường.
    exact_duplicate_mask = work.duplicated(keep="first")
    duplicate_rows = work.loc[exact_duplicate_mask].copy()
    unique_events = work.loc[~exact_duplicate_mask].copy()

    # Nếu hai payload khác nhau cùng event_id, không thể tự chọn.
    if unique_events["event_id"].duplicated().any():
        raise ValueError("Một event_id có nhiều payload khác nhau")

    return unique_events, duplicate_rows

events, duplicate_rows = remove_exact_delivery_duplicates(raw)

assert len(duplicate_rows) == 1
assert duplicate_rows["event_id"].tolist() == ["E005"]
assert len(events) == 11
assert events["event_id"].is_unique
assert raw.shape[0] == 12  # Raw không đổi.
~~~

**Điều kiện để loại bản sao:** nguồn hoặc hợp đồng dữ liệu phải xác nhận hai dòng **thật sự là một sự kiện được chuyển lại**. Nếu bảng là **mỗi lần tương tác** và hai dòng trông giống nhau nhưng đại diện cho hai sự kiện thật, việc drop_duplicates toàn hàng có thể gây mất dữ liệu. Cần nhận diện bằng **event_id/source sequence**, không phải cảm tính.

### 8.1. Vì sao drop_duplicates("order_id") quá sớm nguy hiểm?

~~~python
# KHÔNG LÀM ở lớp lịch sử:
# events.drop_duplicates(subset=["order_id"], keep="first")
~~~

O104 có cả E004 (**COMPLETED**) và E009 (**REFUNDED**). Nếu chọn phiên bản đầu rồi bỏ mọi lịch sử sau, báo cáo mốc 03/07 sẽ đếm O104 là hợp lệ dù nguồn đã cập nhật thành hoàn tiền. Nếu chọn phiên bản cuối nhưng **không chốt mốc thời gian**, chạy lại báo cáo cũ cũng đổi ngầm.

**Quy tắc:** tách **khử trùng kỹ thuật** ở cấp event khỏi **chọn phiên bản trạng thái** ở cấp order và mốc chốt.

## 9. Bước 2 — Parse dữ liệu, kiểm soát lỗi và cách ly ngoại lệ

Ngày giờ ở raw là **chuỗi**, nên phải parse theo quy tắc rõ ràng. Với bộ mẫu, mọi chuỗi có hậu tố `Z` đều khai báo **UTC**:

~~~python
def parse_event_times(unique_events: pd.DataFrame):
    work = unique_events.copy(deep=True)

    for source_col, target_col in [
        ("source_updated_at_raw", "source_updated_at"),
        ("created_at_raw", "created_at_utc"),
        ("ingested_at_raw", "ingested_at"),
    ]:
        work[target_col] = pd.to_datetime(
            work[source_col],
            utc=True,
            errors="coerce",
        )

    # Metadata nhận và thứ tự cập nhật là bắt buộc.
    if work["ingested_at"].isna().any():
        raise ValueError("Thiếu hoặc sai ingested_at")
    if work["source_updated_at"].isna().any():
        raise ValueError("Thiếu hoặc sai source_updated_at")

    work["created_at_parse_error"] = (
        work["created_at_raw"].notna()
        & work["created_at_utc"].isna()
    )
    work["created_at_missing"] = (
        work["created_at_raw"].isna()
    )

    # Quarantine các bản ghi không đủ thời gian tạo đơn.
    quarantine = work.loc[
        work["created_at_utc"].isna()
    ].copy()

    usable = work.loc[
        work["created_at_utc"].notna()
    ].copy()

    return usable, quarantine

usable_events, quarantine = parse_event_times(events)

assert len(usable_events) == 10
assert len(quarantine) == 1
assert quarantine["event_id"].tolist() == ["E011"]
assert bool(quarantine["created_at_parse_error"].iloc[0])
~~~

Dữ liệu lỗi **không bị xóa khỏi raw**. Nó được ghi vào một bảng ngoại lệ có **event_id, nguyên văn dữ liệu, quy tắc lỗi, run_id và trạng thái xử lý**. Về sau, nếu nguồn sửa đúng thời điểm của E011, cần tạo một bản cập nhật/batch mới, không thay trực tiếp chuỗi cũ rồi coi như chưa từng có lỗi.

Tránh các cách xử lý thiếu căn cứ:

- Tự biến `2026-06-31` thành `2026-06-30` hoặc `2026-07-01`.
- Gán `created_at` thiếu bằng thời điểm chạy notebook `pd.Timestamp.now()`.
- Bỏ `errors="coerce"` rồi không kiểm tra số NA được tạo ra.
- Dùng timezone mặc định máy chạy để quyết định tháng của báo cáo.

**Cách ly** không có nghĩa khẳng định bản ghi “không liên quan KPI”: dữ liệu lỗi có thể thuộc tháng cần báo cáo, nhưng **chưa có bằng chứng để phân bổ đúng**. Báo cáo phải nói rõ lượng ngoại lệ và rủi ro thiếu KPI.

## 10. Bước 3 — Chốt snapshot as-of và chọn revision mới nhất

Sau khi parse, ta có hai trục thời gian:

1. `source_updated_at`: nguồn nói lần cập nhật này có thứ tự nghiệp vụ thế nào.
2. `ingested_at`: pipeline **đã nhận thấy** bản ghi lúc nào.

Để tái lập “tại thời điểm chốt **đã biết gì?**”, cần lọc theo `ingested_at < cutoff` trên tập raw/snapshot lưu giữ được. Không thể tái lập một lần chạy quá khứ chỉ bằng bảng **trạng thái hiện tại** đã bị ghi đè.

~~~python
def latest_state_at_cutoff(usable_events, cutoff):
    seen = usable_events.loc[
        usable_events["ingested_at"] < cutoff
    ].copy()

    # Bài học giả định source_updated_at đủ xác định thứ tự
    # cập nhật của mỗi order. Nếu cùng giờ, cần revision_id.
    if seen.duplicated(
        subset=["order_id", "source_updated_at"]
    ).any():
        raise ValueError(
            "Không đủ thứ tự cập nhật; cần source revision/sequence"
        )

    ordered = seen.sort_values(
        ["order_id", "source_updated_at"],
        kind="mergesort",
    )

    latest = ordered.drop_duplicates(
        subset=["order_id"],
        keep="last",
    ).copy()

    assert latest["order_id"].is_unique
    return latest

cutoff_b = pd.Timestamp("2026-07-03T00:00:00Z")
latest_b = latest_state_at_cutoff(usable_events, cutoff_b)

assert len(latest_b) == 9
assert latest_b.loc[
    latest_b["order_id"].eq("O104"), "event_id"
].item() == "E009"
~~~

**Cảnh báo về đồng hồ và lịch sử:**

- Nếu các sự kiện có thể được ghi **lệch giờ**, `source_updated_at` không nhất thiết là thứ tự chuẩn. Cần một **CDC LSN, revision number hoặc sequence** đáng tin hơn.
- Nếu nhận được cập nhật hồi tố có `ingested_at` sau cutoff nhưng `source_updated_at` trước cutoff, chạy lại đúng phiên bản “đã biết tại cutoff” phải **loại cập nhật đó**.
- Nếu dữ liệu mới bị **ghi đè tại nguồn** và không còn lịch sử hoặc snapshot, không thể xây lại chính xác bản cũ chỉ từ trạng thái hiện tại.
- Nếu một đơn có `created_at` khác nhau giữa các revision, phải xác minh đó là chỉnh sửa hợp lệ hay lỗi nguồn; ví dụ này giả định thời điểm tạo đơn không thay đổi.
- Chọn theo `sort_values` với khóa thiếu thứ tự có thể cho kết quả phụ thuộc thứ tự input; **không dùng event_id dạng chuỗi làm tie-break nghiệp vụ** khi chưa được nguồn xác nhận.

Một snapshot đáng tin cần lưu **mốc ingestion/source offset**, phiên bản logic và trạng thái pipeline đủ dữ liệu (watermark). Chỉ có timestamp as-of chưa chứng minh **đã nhận đủ mọi sự kiện nguồn**.

## 11. Bước 4 — Tạo cột chuẩn hóa, không ghi đè cột thô

Sau khi chọn revision đúng, chuẩn hóa trạng thái, kênh, tiền và thời gian thành các trường có nghĩa rõ. Đừng sửa trực tiếp `status_raw`, `amount_raw` hay `created_at_raw` vì sẽ mất dấu vết đổi.

~~~python
ALLOWED_VERSIONS = {"v1", "v2"}
ALLOWED_STATUSES = {
    "COMPLETED", "CONFIRMED",
    "CANCELLED", "PENDING", "REFUNDED",
}
UNIT_FACTOR = {"v1": 1_000, "v2": 1}

# Mapping đã được phê duyệt cho ví dụ:
# seo được gộp vào organic ở cấp báo cáo.
APPROVED_CHANNEL_MAP = {
    "organic": "organic",
    "seo": "organic",
    "paid": "paid",
}

def normalize_latest_orders(latest):
    work = latest.copy(deep=True)

    if not set(work["source_version"]).issubset(
        ALLOWED_VERSIONS
    ):
        raise ValueError("Source version không được hỗ trợ")

    work["status_normalized"] = (
        work["status_raw"].str.strip().str.upper()
    )
    work["channel_normalized"] = (
        work["channel_raw"].str.strip().str.lower()
    )

    unexpected_statuses = set(
        work["status_normalized"].dropna()
    ) - ALLOWED_STATUSES

    if unexpected_statuses or work["status_normalized"].isna().any():
        raise ValueError(
            f"Trạng thái không xác định: {unexpected_statuses}"
        )

    if work["is_test_raw"].isna().any():
        raise ValueError("Không xác định được is_test")
    if work["amount_raw"].isna().any():
        raise ValueError("Đơn có amount_raw bị thiếu")

    factor = (
        work["source_version"].map(UNIT_FACTOR)
        .astype("Int64")
    )
    work["amount_vnd"] = (
        work["amount_raw"].astype("Int64") * factor
    )

    work["channel_group"] = (
        work["channel_normalized"]
        .map(APPROVED_CHANNEL_MAP)
        .astype("string")
    )

    # Tách NA thật khỏi mã có giá trị nhưng chưa được duyệt.
    missing = work["channel_normalized"].isna()
    work.loc[missing, "channel_group"] = "MISSING_KEY"
    work["channel_group"] = (
        work["channel_group"].fillna("UNMAPPED_CODE")
    )

    work["created_at_vn"] = (
        work["created_at_utc"]
        .dt.tz_convert("Asia/Ho_Chi_Minh")
    )
    return work

canonical_b = normalize_latest_orders(latest_b)

assert canonical_b["order_id"].is_unique
assert canonical_b.loc[
    canonical_b["order_id"].eq("O101"), "amount_vnd"
].item() == 500_000
assert canonical_b.loc[
    canonical_b["order_id"].eq("O104"), "status_normalized"
].item() == "REFUNDED"
~~~

**Giải thích các quy tắc:**

- `amount_raw=500` ở v1 nhân **1.000** thành **500.000 VND**; `850000` ở v2 giữ nguyên. Nếu không có `source_version`, không thể biết chắc cần nhân hệ số nào.
- `" completed "` chuẩn hóa thành `COMPLETED`; **chỉ an toàn vì hợp đồng nguồn xác nhận khác biệt do khoảng trắng/chữ hoa**. Không tự gộp hai trạng thái khác nghĩa.
- `seo` được gộp về `organic` chỉ trong **mapping minh họa đã duyệt**. Quy tắc thật có thể khác.
- Channel NULL ở O105 thành `MISSING_KEY`; raw code `affiliate` ở O109 thành `UNMAPPED_CODE` vì chưa có mapping phê duyệt. **Không tự xếp affiliate vào paid/organic**.
- Với tiền thật có thể có nhiều currency, số thập phân, hoàn tiền, giá trị âm và quy tắc kế toán. Không dùng `float` hoặc nhân hệ số cố định khi thực tế cần tỷ giá/thời điểm quy đổi.
- Trong ví dụ `amount_raw` luôn có giá trị số nguyên. Với dữ liệu thật, phải thêm kiểm tra parse, độ chính xác, đơn vị và null trước khi chuyển `Int64`.

Tạo cột **canonical** không làm mất thông tin nguồn: `status_raw`, `channel_raw`, `amount_raw`, `source_version` và các timestamp thô vẫn được giữ trong bảng kết quả để phục vụ lineage.

## 12. Bước 5 — Lọc đúng cohort và đối soát KPI

Đây là bước trả lời câu hỏi kinh doanh, **không phải bước xóa dữ liệu không phù hợp khỏi raw**.

~~~python
START_VN = pd.Timestamp("2026-06-01T00:00:00+07:00")
END_VN = pd.Timestamp("2026-07-01T00:00:00+07:00")

def make_june_report(canonical):
    in_june = (
        canonical["created_at_vn"].ge(START_VN)
        & canonical["created_at_vn"].lt(END_VN)
    )
    confirmed_non_test = canonical["is_test_raw"].eq(False)

    scoped = canonical.loc[
        in_june & confirmed_non_test
    ].copy()

    scoped["is_valid"] = scoped["status_normalized"].isin(
        ["COMPLETED", "CONFIRMED"]
    )
    scoped["is_cancelled"] = (
        scoped["status_normalized"].eq("CANCELLED")
    )
    scoped["is_other"] = ~(
        scoped["is_valid"] | scoped["is_cancelled"]
    )

    summary = {
        "total_orders": len(scoped),
        "valid_orders": int(scoped["is_valid"].sum()),
        "cancelled_orders": int(scoped["is_cancelled"].sum()),
        "other_orders": int(scoped["is_other"].sum()),
        "valid_value_vnd": int(
            scoped.loc[
                scoped["is_valid"], "amount_vnd"
            ].sum(min_count=1)
        ),
    }

    assert scoped["order_id"].is_unique
    assert (
        summary["total_orders"]
        == summary["valid_orders"]
         + summary["cancelled_orders"]
         + summary["other_orders"]
    )
    return scoped, summary

scoped_b, report_b = make_june_report(canonical_b)

assert report_b == {
    "total_orders": 7,
    "valid_orders": 4,
    "cancelled_orders": 1,
    "other_orders": 2,
    "valid_value_vnd": 2_200_000,
}

print(report_b)
~~~

**Tự đối chiếu bằng tay:**

| order_id | status chuẩn tại cutoff B | channel_group | amount_vnd | Được tính hợp lệ? |
| --- | --- | --- | ---: | --- |
| O101 | COMPLETED | organic | 500.000 | Có |
| O102 | CANCELLED | paid | 200.000 | Không |
| O103 | CONFIRMED | organic (từ seo) | 700.000 | Có |
| O104 | REFUNDED | paid | 850.000 | Không |
| O105 | COMPLETED | MISSING_KEY | 400.000 | Có |
| O107 | PENDING | paid | 300.000 | Không |
| O109 | COMPLETED | UNMAPPED_CODE | 600.000 | Có |
| **Tổng** | | | | **7 đơn; 4 hợp lệ** |

Giá trị hợp lệ:

\[
500.000 + 700.000 + 400.000 + 600.000
= \boxed{2.200.000\ \text{VND}}.
\]

Các đơn **O106** (test), **O108** (ngày tạo thuộc tháng 7 VN) và **O110** (ngày tạo không hợp lệ) **không** vào scoped_b vì **ba lý do khác nhau**. Trộn các lý do ấy thành “đã loại ba đơn lỗi” là không đúng; chỉ O110 có **lỗi chất lượng thời gian** trong ví dụ.

### 12.1. Đối soát theo kênh mà không làm mất bản ghi

~~~python
channel_report = (
    scoped_b.groupby("channel_group", dropna=False)
    .agg(
        orders=("order_id", "nunique"),
        valid_orders=("is_valid", "sum"),
    )
    .sort_index()
)

assert int(channel_report["orders"].sum()) == 7
assert int(channel_report["valid_orders"].sum()) == 4
assert int(
    channel_report.loc["MISSING_KEY", "orders"]
) == 1
assert int(
    channel_report.loc["UNMAPPED_CODE", "orders"]
) == 1

print(channel_report)
~~~

| channel_group | orders | valid_orders |
| --- | ---: | ---: |
| organic | 2 | 2 |
| paid | 3 | 0 |
| MISSING_KEY | 1 | 1 |
| UNMAPPED_CODE | 1 | 1 |
| **Tổng** | **7** | **4** |

Nếu bỏ cả MISSING_KEY và UNMAPPED_CODE để “làm sạch bảng”, số đơn trong bảng kênh sẽ còn 5, số đơn hợp lệ chỉ còn 2. Tổng KPI có thể vẫn đúng ở một nơi, nhưng phân tích phân khúc sẽ **thiếu 2 đơn hợp lệ**, rất dễ tạo khuyến nghị sai.

## 13. Chạy lại cùng pipeline tại hai mốc: số KPI bằng nhau nhưng dữ liệu đổi

Điểm mạnh của lưu raw và code là có thể giải thích vì sao **cùng cohort tháng 6** thay đổi khi **mốc chốt** khác nhau.

### Lần chạy A — chốt 02/07 00:00 UTC

Ở mốc A, pipeline chỉ có E001–E008, chưa thấy E009, E010, E011. Phiên bản mới nhất của O104 vẫn là E004 (**COMPLETED**), và đơn O109 **chưa được tiếp nhận**.

~~~python
cutoff_a = pd.Timestamp("2026-07-02T00:00:00Z")

latest_a = latest_state_at_cutoff(
    usable_events, cutoff_a
)
canonical_a = normalize_latest_orders(latest_a)
scoped_a, report_a = make_june_report(canonical_a)

assert report_a == {
    "total_orders": 6,
    "valid_orders": 4,
    "cancelled_orders": 1,
    "other_orders": 1,
    "valid_value_vnd": 2_450_000,
}
~~~

### Lần chạy B — chốt 03/07 00:00 UTC

Mốc B có thêm E009 **cập nhật O104 thành REFUNDED** và E010 **đưa O109 vào cohort**. E011 phát hiện lỗi thời gian và được cách ly.

| Thành phần | A: 02/07 00:00 UTC | B: 03/07 00:00 UTC | Giải thích |
| --- | ---: | ---: | --- |
| Đơn phi test thuộc cohort | **6** | **7** | O109 tới sau mốc A |
| Đơn hợp lệ | **4** | **4** | O104 rời nhóm (−1), O109 vào nhóm (+1) |
| Đơn hủy | **1** | **1** | O102 không đổi |
| Đơn khác | **1** | **2** | O104 thành REFUNDED |
| Giá trị đơn hợp lệ, VND | **2.450.000** | **2.200.000** | −850.000 của O104 +600.000 của O109 |
| Lỗi thời gian đã nhận | **0** | **1** | E011 không dùng cho cohort |

\[
\Delta \text{giá trị hợp lệ}
=-850.000+600.000
=\boxed{-250.000\ \text{VND}}.
\]

**Số đơn hợp lệ không đổi (4)** không có nghĩa dữ liệu không đổi. Danh tính đơn và tổng giá trị đã khác. Đây là lý do không thể chỉ đối chiếu **COUNT**; cần so **danh sách order_id** và các thành phần tiền.

~~~python
valid_a = set(
    scoped_a.loc[scoped_a["is_valid"], "order_id"]
)
valid_b = set(
    scoped_b.loc[scoped_b["is_valid"], "order_id"]
)

assert valid_a - valid_b == {"O104"}
assert valid_b - valid_a == {"O109"}
assert (
    report_b["valid_value_vnd"]
    - report_a["valid_value_vnd"]
) == -250_000
~~~

**Diễn giải đúng:** sự thay đổi giữa A và B đến từ **bản ghi đến muộn và trạng thái cập nhật**, không đủ cơ sở kết luận thị trường thuê giảm hay chiến dịch thất bại. Muốn phân tích nguyên nhân kinh doanh phải xác định dữ liệu đủ chín, phạm vi cohort, trạng thái và thời điểm doanh thu trước khi suy luận.

## 14. Gói quy trình thành hàm có version và kiểm thử bằng bất biến

Notebook có thể là nơi phát triển, nhưng logic dùng cho báo cáo lặp lại nên được tách thành các hàm **nhận đầu vào/tham số** và trả lại **bảng + kiểm tra + metadata**.

~~~python
TRANSFORM_VERSION = "rental_clean_v1"
METRIC_VERSION = "june_created_current_state_v1"
MAPPING_VERSION = "channel_map_v1"

def run_pipeline(raw_snapshot: pd.DataFrame, cutoff):
    # Raw được truyền vào, không bị viết đè. Giới hạn ngay theo
    # thời điểm pipeline ĐÃ NHẬN, trước khi báo lỗi as-of.
    ingested = pd.to_datetime(
        raw_snapshot["ingested_at_raw"],
        utc=True,
        errors="coerce",
    )
    if ingested.isna().any():
        raise ValueError("Raw có ingested_at thiếu hoặc sai")

    available_raw = raw_snapshot.loc[
        ingested.lt(cutoff)
    ].copy()

    events, delivery_duplicates = (
        remove_exact_delivery_duplicates(available_raw)
    )
    usable, quarantined = parse_event_times(events)

    # Bài mẫu có quy tắc nguồn cập nhật theo thời gian.
    latest = latest_state_at_cutoff(usable, cutoff)
    canonical = normalize_latest_orders(latest)
    scoped, metrics = make_june_report(canonical)

    quality = {
        "raw_rows": len(raw_snapshot),
        "available_raw_rows": len(available_raw),
        "unique_events": len(events),
        "delivery_duplicates": len(delivery_duplicates),
        "unparseable_created_at": len(quarantined),
        "latest_orders": len(latest),
        "scoped_orders": len(scoped),
        "missing_channel": int(
            scoped["channel_group"].eq("MISSING_KEY").sum()
        ),
        "unmapped_channel": int(
            scoped["channel_group"].eq("UNMAPPED_CODE").sum()
        ),
    }

    return {
        "metrics": metrics,
        "quality": quality,
        "scoped": scoped,
        "exceptions": quarantined,
        "transform_version": TRANSFORM_VERSION,
        "metric_version": METRIC_VERSION,
        "mapping_version": MAPPING_VERSION,
        "cutoff": cutoff,
    }

output_1 = run_pipeline(raw, cutoff_b)
output_2 = run_pipeline(raw, cutoff_b)

assert output_1["metrics"] == output_2["metrics"]
assert output_1["quality"] == output_2["quality"]

pd.testing.assert_frame_equal(
    output_1["scoped"].reset_index(drop=True),
    output_2["scoped"].reset_index(drop=True),
)

assert output_1["quality"] == {
    "raw_rows": 12,
    "available_raw_rows": 12,
    "unique_events": 11,
    "delivery_duplicates": 1,
    "unparseable_created_at": 1,
    "latest_orders": 9,
    "scoped_orders": 7,
    "missing_channel": 1,
    "unmapped_channel": 1,
}
~~~

Đây là phép **kiểm tra tái lập trên bộ dữ liệu cố định**, không phải chứng minh mọi pipeline trong hệ thống thật đều deterministic. Ở sản xuất cần thêm kiểm tra thứ tự dòng, kiểu dữ liệu, schema, biến động thời gian, tính độc lập của các nguồn và kết quả ghi ra kho.

### Những thứ không được lấy ngầm từ môi trường

- `pd.Timestamp.now()` thay cho `cutoff` đã chốt.
- Danh sách mapping đọc từ một bảng **luôn thay đổi** mà không khóa phiên bản.
- `random.sample` không seed để chọn “một dòng đại diện” trong bản trùng.
- Sắp xếp không đủ khóa rồi `drop_duplicates(keep="last")`.
- Đọc `latest.csv` trỏ tới nội dung mới mỗi ngày nhưng vẫn gọi báo cáo là bản cũ.
- Cài “bản thư viện mới nhất” không cố định version khi cần tái lập kết quả.

Đối với thuật toán có ngẫu nhiên, cần lưu **seed và trạng thái bộ sinh số ngẫu nhiên** nếu muốn tái tạo kết quả. Với mô hình học máy, còn có thể có khác biệt do phần cứng và thực thi song song; phải nêu mức tái lập kỳ vọng (từng bit hay trong dung sai).

## 15. Manifest: hồ sơ tối thiểu cho mỗi lần chạy

Lưu báo cáo mà không lưu nguồn gốc khiến việc điều tra rất khó. Một manifest nên ghi rõ:

~~~yaml
# Ví dụ minh họa, không phải metadata thật của một hệ thống.
run_id: rental-2026-06-asof-2026-07-03
source_dataset: rental_order_events
source_schema_version: v1_v2_mixed
source_snapshot_id: snapshot-illustrative-01
source_object_sha256: "<sha256-bytes-goc-da-xac-nhan>"
source_record_count: 12
as_of_utc: "2026-07-03T00:00:00Z"
business_timezone: Asia/Ho_Chi_Minh
business_period_start: "2026-06-01T00:00:00+07:00"
business_period_end_exclusive: "2026-07-01T00:00:00+07:00"
transform_version: rental_clean_v1
metric_version: june_created_current_state_v1
mapping_version: channel_map_v1
git_commit: "<ma-commit-da-trien-khai>"
python_version: "<phien-ban-python>"
pandas_version: "<phien-ban-pandas>"
quality:
  raw_rows: 12
  exact_delivery_duplicates: 1
  unique_events: 11
  invalid_created_at: 1
  latest_orders: 9
  scoped_orders: 7
  missing_channel: 1
  unmapped_channel: 1
result:
  valid_orders: 4
  cancelled_orders: 1
  other_orders: 2
  valid_value_vnd: 2200000
report_status: "ILLUSTRATIVE_ONLY"
~~~

Các chuỗi trong dấu `<...>` là **placeholder**; không được phát hành báo cáo thật với hash hoặc commit ID tự bịa.

### Hash những gì và khi nào?

- **Hash bytes nguồn** tại thời điểm nhận: giúp kiểm tra file có bị thay đổi sau khi đưa vào kho raw hay không.
- **Hash artifact đầu ra** theo định dạng, thứ tự dòng/cột và cách serialize **được định nghĩa**: giúp phát hiện bản kết quả khác.
- **Hash code/commit và version cấu hình**: giúp xác định quy tắc tạo dữ liệu.
- **Hash không xác thực nghiệp vụ**: file sai dữ liệu vẫn có hash ổn định.

Một ví dụ tính hash **cho biểu diễn DataFrame đã chuẩn hóa**, chỉ để minh họa cơ chế:

~~~python
import hashlib

stable_scoped = (
    output_1["scoped"]
    .sort_values("order_id")
    .reset_index(drop=True)
)
serialized = stable_scoped.to_csv(
    index=False, lineterminator="\n"
).encode("utf-8")

derived_sha256 = hashlib.sha256(serialized).hexdigest()
assert len(derived_sha256) == 64
~~~

**Không nhầm** `derived_sha256` của CSV xuất từ DataFrame với **hash bytes gốc** đã nhận. Biểu diễn CSV có thể khác giữa thư viện/định dạng hoặc không giữ mọi metadata. Để kiểm tra raw bất biến, hash **đúng bytes của file/payload nguồn** khi tiếp nhận.

### Lưu trữ kết quả có thể chạy lại

Trong hệ thống thật có thể dùng đường dẫn version hóa:

~~~text
raw/source=rental_events/batch=.../payload.<ext>
staging/run=<run_id>/events.<format>
quarantine/run=<run_id>/invalid_records.<format>
canonical/transform_version=<version>/as_of=<cutoff>/...
mart/report_version=<version>/period=2026-06/...
manifests/run=<run_id>/manifest.yml
~~~

Tên và cấu trúc đường dẫn là ví dụ. Quan trọng là mỗi `run_id` gắn với **nguồn và phiên bản rõ**, không phải tên file chung `latest` bị ghi đè vô điều kiện. Phải quản trị truy cập, retention và version storage phù hợp trước khi áp dụng.

## 16. Backfill và sửa lỗi: khi nào chạy lại, khi nào công bố bản đính chính?

**Backfill** là tính lại dữ liệu của khoảng thời gian quá khứ khi nhận thêm dữ liệu, sửa mapping hoặc thay đổi quy tắc. Nó không nhất thiết chứng minh báo cáo cũ “sai” — báo cáo cũ có thể đúng với **nguồn sẵn có tại cutoff cũ**.

Nên phân biệt:

| Lý do chạy lại | Điều phải ghi trong phiên bản mới | Ví dụ |
| --- | --- | --- |
| Dữ liệu đến muộn | Cutoff/ingestion snapshot mới | E010 làm O109 xuất hiện trong kỳ tháng 6 |
| Trạng thái sửa sau | Phiên bản trạng thái và bản ghi chênh | E009 đổi O104 từ COMPLETED sang REFUNDED |
| Quy tắc mapping được phê duyệt | `mapping_version` mới và kỳ hiệu lực | Affiliate được gán nhóm theo quyết định đã duyệt |
| Lỗi parser | `transform_version` mới, ca lỗi và kết quả đối soát | Parse datetime được sửa có kiểm chứng |
| Định nghĩa KPI thay đổi | `metric_version` mới; tính lại kỳ cũ nếu có đủ dữ liệu | Chỉ tính COMPLETED thay vì COMPLETED/CONFIRMED |

Quy trình khuyến nghị:

1. **Không sửa đè** output cũ khi chưa có chính sách; giữ report version đã công bố.
2. **Chốt mục tiêu**: tái tạo kết quả cũ theo đúng cutoff/logic hay tạo bản cập nhật theo logic/nguồn mới?
3. **Chạy lại vào vùng version mới**, giữ `run_id`, snapshot, mapping và metric version.
4. **Đối soát cấp bản ghi**: thêm, mất, đổi trạng thái, đổi tiền, đổi nhóm; lập bảng bridge giải thích số thay đổi.
5. **Kiểm tra phạm vi ảnh hưởng** tới dashboard, dự báo, thí nghiệm A/B hoặc báo cáo đã gửi.
6. **Phê duyệt và công bố có giải thích**, nêu kỳ nào đã được restate, nguyên nhân và tác động.
7. **Cập nhật kiểm tra tự động** để không lặp lại sai sót.

Trong ví dụ A→B, đừng chỉ báo “giá trị giảm 250.000 VND”: phải trình bày **O104 −850.000** và **O109 +600.000**; tổng hai tác động mới là **−250.000**.

### Ghi đè và xử lý idempotent

Một job định kỳ nếu cứ chạy:

~~~text
append output vào cùng bảng tháng 6
~~~

sẽ có nguy cơ **nhân số dòng và tiền** mỗi lần rerun. Cần dùng một cơ chế xuất bản có tính **transactional/idempotent** như ghi vào partition/version mới rồi thay con trỏ phát hành theo giao dịch, hoặc `MERGE` theo khóa phù hợp (`report_version`, kỳ, grain).

Nếu một bản ghi trạng thái được cập nhật, logic `MERGE` cần xác định rõ khóa nghiệp vụ, thứ tự nguồn và điều kiện update. Không nhầm “đã chạy lại cùng code” với “ghi ra cùng bảng sẽ tự an toàn”.

## 17. Những lỗi thường gặp cần tránh

| Cách làm | Hậu quả | Cách đúng hơn |
| --- | --- | --- |
| Ghi `status_clean` đè `status_raw` | Không điều tra được khác biệt nguồn | Tạo cột chuẩn mới và giữ raw |
| Xóa hoàn toàn dòng trùng ở mọi lớp | Không còn bằng chứng lỗi giao nhận | Raw giữ đủ; staging loại bản sao kỹ thuật có lý do |
| `drop_duplicates("order_id")` ngay khi đọc | Mất lịch sử cập nhật O104 | Tách trùng event khỏi phiên bản order |
| Chọn dòng “cuối” theo thứ tự file | Không ổn định khi thứ tự đầu vào đổi | Sắp theo revision/sequence nguồn tin cậy |
| Parse lỗi thì tự gán ngày hiện tại | Biến dữ liệu lỗi thành giao dịch kỳ sai | Quarantine và đối soát nguồn |
| Trộn v1 nghìn VND với v2 VND | Tổng sai hệ số 1.000 | Chuyển đổi theo source_version và unit |
| Bỏ mọi dòng thiếu channel | KPI theo nhóm mất đơn hợp lệ | MISSING_KEY và thống kê tỷ lệ thiếu |
| Gộp affiliate vào paid không phê duyệt | Thay đổi định nghĩa phân khúc | UNMAPPED_CODE cho tới khi mapping được duyệt |
| Dùng dữ liệu hiện tại để tái lập cutoff cũ | Không khôi phục được cái đã biết khi xuất bản | Snapshot/CDC + ingestion cutoff |
| Dựa vào `now()` trong logic tháng cũ | Kết quả không tái lập theo thời gian | Cutoff là tham số có ghi manifest |
| Chỉ kiểm `COUNT(*)` đầu/cuối | Bỏ sót việc thay đổi đơn/tiền bù trừ nhau | So khóa, trạng thái, tiền và phân loại lý do |
| Chỉ lưu notebook mà không khóa package | Kết quả có thể đổi sau nâng cấp thư viện | Lock dependency, lưu environment version |
| Xem hash là bằng chứng dữ liệu đúng | File có thể sai nhưng hash ổn định | Kết hợp hash với quality checks và hợp đồng nguồn |
| Không giữ quarantine và lý do | Không biết vì sao dữ liệu bị loại | Lưu ngoại lệ/version và chủ sở hữu xử lý |
| Tự coi lưu raw là được giữ vô thời hạn | Rủi ro pháp lý/bảo mật | Áp dụng quyền truy cập, retention, xóa có kiểm toán |
| Backfill ghi đè báo cáo không ghi chú | Người dùng mất niềm tin vào xu hướng | Báo report version, bridge và restatement |

### Liên hệ với kiểm định, phân khúc và dự báo

Trong mô-đun DATA_ANALYTICS, dữ liệu được làm sạch thường tiếp tục được sử dụng cho **EDA, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo**. Vì vậy:

- Nếu định nghĩa **COMPLETED** hoặc tập loại test đổi, **tử số/mẫu số** của thử nghiệm có thể đổi.
- Nếu mapping `affiliate` được phê duyệt về sau, kết quả theo kênh có thể phải **phân nhóm lại**, không chỉ đổi tên hiển thị.
- Nếu dữ liệu đến muộn làm thay đổi cohort, một mô hình có thể bị **label leakage** hoặc đánh giá sai nếu không chốt thời điểm feature và target.
- Nếu một lần backfill thay đổi nhiều kỳ, cần đánh giá ảnh hưởng đến **chuỗi dự báo** trước khi diễn giải thành biến động thị trường thật.

Kết quả phân tích đáng tin phải có **phiên bản đầu vào, quy tắc và giới hạn đo lường**, không chỉ một con số hoặc một p-value.

## 18. Bài tập thực hành

### Đề bài

Dùng đúng dữ liệu giả định ở mục 3 và định nghĩa KPI mục 2. Không sửa bản raw. Giả sử hai mốc A/B lần lượt là **02/07/2026 00:00 UTC** và **03/07/2026 00:00 UTC**; bảng nguồn có đầy đủ các sự kiện được mô tả.

1. Đếm tổng dòng raw, số bản sao kỹ thuật, số event_id duy nhất và số order_id duy nhất.
2. Vì sao **E004 và E009 không được coi là duplicate kỹ thuật**?
3. Khi nào phải cách ly E011? Vì sao không thể tự đổi `2026-06-31` thành một ngày có thật?
4. Nếu chỉ có raw với `amount_raw`, vì sao không thể cộng số tiền v1 và v2 trực tiếp?
5. Sau khi lấy trạng thái mới nhất theo mốc B, có bao nhiêu order_id? Những đơn nào bị loại khỏi cohort tháng 6 phi test và vì sao?
6. Liệt kê bảy order_id trong cohort B, phân loại hợp lệ/hủy/khác.
7. Tính giá trị hợp lệ của mốc A và mốc B; viết bridge giải thích chênh lệch.
8. Có bao nhiêu đơn ở nhóm `MISSING_KEY` và `UNMAPPED_CODE` trong cohort B? Hai nhóm này khác nhau thế nào?
9. Nếu chạy lại pipeline mốc B trên cùng raw, phiên bản code, mapping và thư viện, điều kiện nào cần thỏa để kết quả trùng nhau?
10. Liệt kê ít nhất **sáu trường manifest** quan trọng để có thể kiểm tra lại một bản báo cáo.
11. Nếu mapping affiliate được duyệt vào tháng sau, phải **sửa raw** hay **tạo phiên bản mapping/báo cáo mới**?
12. Vì sao không được gọi chênh lệch −250.000 VND là “do nhu cầu thuê giảm”?

### Tự đối chiếu

1. **12** dòng raw; **1** bản sao kỹ thuật (E005); **11** event_id duy nhất; **10** order_id duy nhất.
2. Cùng O104 nhưng là **hai lần cập nhật có thứ tự nguồn và trạng thái khác nhau**; chúng phải cùng tồn tại trong lịch sử.
3. E011 bị cách ly khi parse `created_at` thất bại; **31/06 không tồn tại** và không có bằng chứng chọn ngày thay thế.
4. v1 là **nghìn VND**, v2 là **VND**; cần dùng `source_version` và quy tắc `v1 × 1000`.
5. Có **9** đơn sau khi chọn revision hợp lệ; trong đó **O108** thuộc 01/07 giờ VN, **O106** là test, còn **O110** đã bị cách ly vì ngày lỗi. Cohort B có **7** đơn.
6. Cohort gồm **O101, O102, O103, O104, O105, O107, O109**. Hợp lệ: **O101, O103, O105, O109** (4); hủy: **O102** (1); khác: **O104, O107** (2).
7. A: **2.450.000 VND**, B: **2.200.000 VND**; chênh **−250.000 VND = −850.000 (O104) +600.000 (O109)**.
8. **MISSING_KEY: 1 (O105)**; **UNMAPPED_CODE: 1 (O109)**. Trường hợp đầu **không có giá trị khóa**, trường hợp sau **có raw code nhưng chưa được duyệt cách phân nhóm**.
9. Cần **snapshot bất biến, code/config/dependency đã chốt, thứ tự revision tin cậy, không sử dụng thời gian/ngẫu nhiên ngầm**, và cách serialize/ghi đầu ra nhất quán.
10. Ví dụ: **run_id, source snapshot ID/hash, ingestion cutoff, business period/timezone, transform version, metric version, mapping version, code commit, dependency version, quality counts**.
11. Giữ nguyên raw; tạo **mapping_version mới**, ghi ngày hiệu lực/phê duyệt, tái tính bảng chuẩn/report khi phù hợp và lưu bridge.
12. Vì đây là **thay đổi thành phần dữ liệu quan sát giữa hai cutoff**, gồm một sửa trạng thái và một đơn đến muộn. Nó **không phải bằng chứng nhân quả** về nhu cầu thị trường.

## 19. Checklist bàn giao pipeline có thể tái lập

~~~text
NGUỒN VÀ BẢN GỐC
[ ] Đã xác nhận raw snapshot có ID/hash/ingestion batch rõ.
[ ] Dữ liệu gốc không bị biến đổi/ghi đè trong pipeline.
[ ] Có chính sách truy cập, mã hóa, retention và xóa có kiểm toán.
[ ] Đã lưu source schema, source timezone, đơn vị và update/ingest time.

QUY TẮC BIẾN ĐỔI
[ ] KPI, grain, kỳ, timezone và cutoff được đưa vào cấu hình.
[ ] Có quy tắc loại bản sao giao nhận; giữ sự kiện cập nhật thật.
[ ] Thứ tự revision có bằng chứng, xử lý tie có xác nhận.
[ ] Có parse và cờ lỗi, không tự điền/sửa dữ liệu chưa có bằng chứng.
[ ] Các cột raw vẫn còn; cột canonical có tên/đơn vị rõ.
[ ] Mapping danh mục có phiên bản, ngày hiệu lực, phê duyệt.
[ ] NULL, MISSING_KEY và UNMAPPED_CODE không bị trộn.
[ ] Trạng thái, test flag và tiền được xác nhận theo contract.
[ ] Khác biệt nguồn đến muộn và trạng thái thay đổi được truy vết.

TÁI LẬP VÀ CHẤT LƯỢNG
[ ] Code, config, dependency, snapshot và as-of đều được khóa.
[ ] Có kiểm thử đơn vị, bất biến, khóa duy nhất và tổng đối soát.
[ ] Trường hợp không dữ liệu, duplicate và ngày lỗi có test.
[ ] Rerun cùng input không làm nhân dòng khi ghi ra kho.
[ ] Mỗi output có run_id, manifest, exception log và report version.
[ ] Tổng thay đổi được giải thích bằng bridge cấp bản ghi.
[ ] Có kế hoạch backfill, kiểm soát phát hành và thông báo restatement.

SỬ DỤNG PHÂN TÍCH
[ ] Tách biến động phép đo khỏi biến động kinh doanh thật.
[ ] Kiểm định, phân khúc, mô hình dự báo dùng dữ liệu đúng mốc.
[ ] Các kết luận phản ánh giới hạn chất lượng và thời gian quan sát.
~~~

**Ghi nhớ:** Làm sạch có trách nhiệm **không làm biến mất lịch sử nguồn**. Hãy giữ raw có phiên bản trong phạm vi chính sách lưu trữ, xây các lớp biến đổi riêng có kiểm thử, chốt snapshot/as-of và quy tắc nghiệp vụ, giữ ngoại lệ cùng lý do, rồi đối soát đầu ra ở cấp bản ghi và KPI. Khi kết quả thay đổi, người phân tích cần trả lời được **“thay đổi từ sự kiện nào, do quy tắc nào, ở phiên bản nào?”** trước khi đưa ra khuyến nghị kinh doanh.
