# Đánh giá dữ liệu sửa đổi sau khi kỳ báo cáo đã đóng

Trong hệ thống **DATA_QUALITY**, một báo cáo doanh thu ngày 09/12 đã được khóa lúc **08:00 ngày 10/12**, nhưng đến 09:15 hệ thống nhận bản sửa số tiền của giao dịch từ **200.000** thành **180.000 VND**. Nếu báo cáo tự động lấy dữ liệu hiện hành mỗi lần mở, số đã công bố hôm qua có thể âm thầm thay đổi. Nếu hệ thống bỏ qua bản sửa, báo cáo giữ nguyên nhưng có thể không phản ánh số liệu chính xác mới nhất. Cả hai cách xử lý đều có rủi ro nếu thiếu **chính sách đóng kỳ và phát hành lại**.

Bài thuộc chương **Tính kịp thời** tập trung vào câu hỏi: **dữ liệu được tạo, nhận, sửa hoặc xóa sau khi kỳ báo cáo đã đóng phải được phát hiện, đo tác động và xử lý như thế nào?** Người học sẽ phân biệt sự kiện đến muộn với chỉnh sửa sau chốt; hiểu snapshot, lịch sử thay đổi và thời gian hiệu lực; tính cả **mức chênh lệch ròng** lẫn **tổng biến động tuyệt đối**; thực hành bằng **PostgreSQL và Java 17**; rồi thiết kế cảnh báo, phê duyệt, backfill và báo cáo có phiên bản.

Vấn đề này nối kết sáu chiều chất lượng dữ liệu: **đầy đủ** khi thiếu bản ghi của kỳ, **hợp lệ** khi bản sửa có đúng contract, **chính xác** khi bản sửa có chứng cứ, **nhất quán** giữa các bản công bố, **duy nhất** khi backfill không tạo bản ghi trùng, và **kịp thời** khi thông tin hoặc chỉnh sửa vượt mốc bàn giao.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **event time, ingestion time, commit/recorded time, effective time, close time và evaluation time**.
2. Xác định đâu là **dữ liệu đến muộn**, **chỉnh sửa giá trị sau chốt**, **xóa sau chốt**, **thay đổi kỹ thuật không tác động báo cáo** và **thay đổi trước chốt**.
3. Thiết kế một **hợp đồng đóng kỳ (report-close contract)** có khoảng thời gian, timezone, snapshot, ngưỡng tác động, người phê duyệt và quy tắc phát hành lại.
4. So sánh **snapshot tại lúc đóng** với **snapshot tại thời điểm đánh giá**, đồng thời đọc **change log** để không bỏ sót sửa rồi hoàn tác.
5. Dùng PostgreSQL và Java 17 tính số đối tượng bị tác động, tổng tiền chênh lệch, tỷ lệ bản ghi sửa muộn và số lượt sửa.
6. Phân biệt **trạng thái dữ liệu** với **trạng thái báo cáo**: dữ liệu mới có thể đúng nhưng **bản báo cáo đã công bố phải được giữ nguyên và giải thích nếu phát hành lại**.
7. Thiết kế giám sát pipeline và quy trình xử lý ngoại lệ an toàn, có thể kiểm toán.

## 2. Kỳ báo cáo đóng nghĩa là gì?

Một **kỳ báo cáo** là khoảng thời gian nghiệp vụ xác định, ví dụ ngày 09/12/2026 theo giờ Việt Nam. **Đóng kỳ (close)** là sự kiện nghiệp vụ xác nhận dữ liệu và cách tính đủ điều kiện phát hành tại một thời điểm đã định, **không phải chỉ chuyển trạng thái một ngày lịch**.

Một báo cáo có thể có ba mốc khác nhau:

| Mốc | Ví dụ (UTC+07) | Ý nghĩa |
|---|---|---|
| **Kết thúc kỳ** `period_end` | 10/12/2026 00:00 | Ranh giới **event time**: sự kiện từ mốc này thuộc kỳ sau; sự kiện xảy ra trước mốc nhưng nhận muộn vẫn có thể thuộc kỳ đang xét |
| **Đóng kỳ** `closed_at` | 10/12/2026 08:00 | Chốt dữ liệu/snapshot để tính một bản báo cáo |
| **Đánh giá lại** `evaluated_at` | 11/12/2026 12:00 | Xác định những thay đổi đã biết **sau thời điểm đóng** |

Nếu báo cáo được **công bố** lúc 08:30, nên lưu thêm `published_at` và `report_version`; không nhất thiết nó trùng với `closed_at`.

**Khoảng thời gian của kỳ** được định nghĩa theo dạng nửa mở:

\[
[\text{period\_start}, \text{period\_end})
\]

Ví dụ, từ **09/12 00:00+07** đến trước **10/12 00:00+07**. Bản ghi lúc đúng 10/12 00:00 thuộc **kỳ sau**. Dùng mốc này nhất quán trong SQL, Java, dashboard và tài liệu nghiệp vụ; không viết các điều kiện ngày tự phát ở nhiều nơi.

### 2.1. “Đã đóng” không đồng nghĩa “dữ liệu không được sửa nữa”

Một số hệ thống khóa hẳn việc thay đổi bản gốc sau close. Những hệ thống khác cho phép **append-only correction events**, nhưng dữ liệu hiệu lực hiện tại thay đổi thông qua view. Điều quan trọng là **không được âm thầm viết lại bản báo cáo đã phát hành**.

Có thể tách ba đối tượng:

1. **Dữ liệu nguồn/raw hoặc lịch sử chỉnh sửa:** giữ sự kiện và bằng chứng, kể cả bản sửa đến sau chốt.
2. **Snapshot tại close:** cố định chính xác những bản ghi, giá trị và rule dùng để công bố.
3. **Kết quả báo cáo phiên bản mới:** có thể phát hành **RESTATED** sau khi bản sửa được xác minh và phê duyệt.

Một báo cáo **FINAL** có thể là bản đã công bố chính thức theo snapshot tại close, không có nghĩa dữ liệu của kỳ đã trở thành bất biến ngoài đời thực.

## 3. Sáu đồng hồ thời gian phải phân biệt

| Trường | Định nghĩa | Cách dùng |
|---|---|---|
| `event_at` | Thời điểm nghiệp vụ xảy ra | Quyết định bản ghi thuộc kỳ báo cáo nào |
| `effective_at` / `valid_from` | Thời điểm giá trị được coi là có hiệu lực nghiệp vụ | Giải thích sửa hồi tố hoặc thay đổi đúng trong một khoảng |
| `ingested_at` | Thời điểm pipeline nhận dữ liệu | Đo độ trễ nhận dữ liệu, late arrival |
| `committed_at` / `recorded_at` | Thời điểm phiên bản dữ liệu được ghi nhận và nhìn thấy theo lịch sử hệ thống | Xác định thay đổi xuất hiện trước/sau close |
| `closed_at` | Mốc khóa snapshot báo cáo | Cắt lịch sử để dựng bản công bố |
| `evaluated_at` | Mốc quan sát dùng để tìm thay đổi | Bảo đảm không sử dụng dữ liệu “từ tương lai” |

**Ví dụ:** giao dịch xảy ra lúc **09/12 16:00** nhưng mới được nạp lúc **10/12 10:00**, sau close 08:00. Đây là **late arrival**. Một giao dịch khác đã có mặt trong bản close với số tiền 200.000, sau đó được đính chính lúc **10/12 09:15** thành 180.000: đây là **post-close correction**. Cả hai làm thay đổi dữ liệu của cùng kỳ nhưng có nguyên nhân và hướng điều tra khác nhau.

Không dùng `updated_at` nếu nó có nghĩa mơ hồ. Trường này có thể thay đổi chỉ vì làm mới metadata, đồng bộ lại một bản copy hoặc chạy migration. Để kết luận **thay đổi sau close**, cần dữ liệu phiên bản và **mốc commit đáng tin** hoặc snapshot lịch sử.

### 3.1. Sự thật nghiệp vụ và thời điểm hệ thống biết sự thật

Một bản sửa có thể tuyên bố **có hiệu lực từ ngày trước khi close** dù chỉ được **ghi nhận sau close**. Đây là trường hợp dữ liệu **hai trục thời gian (bitemporal)**:

- **Valid time:** khoảng giá trị đúng trong nghiệp vụ.
- **System/transaction time:** khoảng phiên bản được hệ thống biết và lưu.

Dựng lại kết quả **as-of lúc đóng** phải dùng system time/snapshot lúc đóng, trong khi tính báo cáo **đã điều chỉnh** phải dùng giá trị nghiệp vụ đúng cho kỳ sau khi tiếp nhận bằng chứng mới. Nếu chỉ có giá trị hiện hành bị ghi đè và không có lịch sử, thường **không thể tái lập đáng tin** snapshot tại close.

**Lưu ý kỹ thuật:** `committed_at` dùng trong ví dụ là **thời điểm commit/nhìn thấy đã được nguồn xác nhận**. Một timestamp tự ghi vào đầu transaction không thay thế được commit order. Trong môi trường cạnh tranh, nên ưu tiên snapshot ID, transaction log/CDC position hoặc commit LSN được hệ thống quản trị đúng thay vì chỉ dựa vào đồng hồ ứng dụng.

## 4. Phân loại thay đổi: không gom mọi sửa sau chốt thành một lỗi

| Loại phát hiện | Bằng chứng tối thiểu | Ví dụ | Đánh giá sơ bộ |
|---|---|---|---|
| **PRE_CLOSE_CORRECTION** | Bản sửa đã được commit và thấy trong snapshot trước hoặc đúng close | Sửa 50.000 thành 55.000 lúc 07:30, close 08:00 | Đã thuộc baseline; không phải post-close change |
| **POST_CLOSE_LATE_INSERT** | Dòng có event time thuộc kỳ nhưng xuất hiện lần đầu sau close | Đơn O104 của 09/12 nhận lúc 10:00 ngày 10/12 | Thiếu ở snapshot gốc; liên hệ completeness và timeliness |
| **POST_CLOSE_MATERIAL_UPDATE** | Bản ghi có ở cả hai snapshot nhưng trường báo cáo thay đổi sau close | 200.000 → 180.000 | Có tác động số liệu; cần chứng cứ và quyết định restate |
| **POST_CLOSE_DELETE** | Dòng thuộc snapshot gốc không còn thuộc tập báo cáo khi đánh giá | Bản ghi bị hủy/xóa hiệu lực | Có thể phải điều chỉnh tổng và điều tra nguyên nhân |
| **POST_CLOSE_TECHNICAL_UPDATE** | Chỉ metadata không dùng trong chỉ số thay đổi | Trace label `old` → `new` | Cần audit nhưng chưa chắc tác động kết quả báo cáo |
| **NO_CHANGE** | Giá trị nghiệp vụ và phạm vi báo cáo giữ nguyên | Dòng O101 không thay đổi | Không phát hiện lệch snapshot |
| **UNKNOWN** | Thiếu snapshot, thời điểm commit, lineage hoặc ý nghĩa trường | Bảng hiện hành đã bị ghi đè, không còn lịch sử | Không được kết luận “không có sửa” |

Một dòng có thể có **nhiều lượt thay đổi**; ví dụ 80.000 → 85.000 → 82.000 sau close. Phân loại theo **snapshot đầu và cuối** cho biết **chênh lệch ròng +2.000**, nhưng không cho biết đã có **hai lần sửa** với tổng biến động tuyệt đối **8.000**. Vì vậy cần **cả so sánh snapshot lẫn change log**.

Nếu trường `business_date` của một bản ghi bị sửa từ 09/12 sang 10/12, bản ghi đó **rời một kỳ và vào kỳ khác**. Không chỉ tìm bản ghi có business_date hiện tại là 09/12; phải xét **cả phạm vi kỳ cũ và kỳ mới**, với khóa định danh/phiên bản đủ tin cậy.

### 4.1. Không tự suy sửa sau chốt là sai

Một bản sửa sau close có thể chính xác và được phép, ví dụ ngân hàng thông báo điều chỉnh tiền quyết toán sau kiểm tra. Nó vẫn là vấn đề **kịp thời của sự thật được công bố**, **tính ổn định báo cáo** và **quy trình quản trị**, chứ không tự động là FAIL về accuracy.

Ngược lại, một bản sửa được commit trước close vẫn có thể sai nghiệp vụ. Tính kịp thời và tính chính xác phải được **đánh giá độc lập**.

## 5. Hợp đồng đóng kỳ và phát hành lại

Ví dụ hợp đồng kiểm tra báo cáo doanh thu ngày 09/12:

| Thuộc tính | Nội dung minh họa |
|---|---|
| `metric_id / rule_version` | `dq.sales.post_close_change.v1` |
| Dataset/grain | Một giao dịch đã ghi nhận, một khóa `record_id` trong kỳ |
| `period_start / end` | [09/12 00:00+07, 10/12 00:00+07) |
| Business timezone | `Asia/Ho_Chi_Minh` |
| `closed_at` | 10/12 08:00+07 |
| `evaluated_at` | 11/12 12:00+07 |
| `close_snapshot_id` | Định danh phiên bản dữ liệu đã dùng để xuất báo cáo |
| `current_snapshot_id` | Snapshot as-of evaluated_at |
| Trường ảnh hưởng báo cáo | `amount_vnd`, membership trong kỳ, loại giao dịch được tính |
| Trường kỹ thuật | `display_label` (chỉ để minh họa, không ảnh hưởng tổng tiền) |
| So sánh | Khóa ổn định + kiểu VND chính xác; phép cộng theo tập đã chốt |
| Nguồn chứng cứ sửa | Biên bản phê duyệt, mã điều chỉnh hoặc change event có lineage |
| Chính sách báo lỗi | Ghi nhận mọi biến động; quyết định RESTATE theo mức trọng yếu và nghĩa vụ báo cáo |
| Kết quả | Count, amount delta, loại biến động, chứng cứ, owner, status review |
| Phiên bản | `report_version`, `rule_version`, `result_version`, `supersedes_report_id` |

**Mức trọng yếu (materiality)** không phải là ngưỡng chung cho mọi nơi. Có thể áp một ngưỡng tuyệt đối về tiền, ngưỡng tỷ lệ so với tổng báo cáo, hoặc quy tắc **bắt buộc đánh giá mọi thay đổi** đối với một số chỉ số pháp lý. Dù số tiền điều chỉnh nhỏ, thay đổi số tài khoản người thụ hưởng hoặc khóa định danh có thể có rủi ro rất lớn.

### 5.1. Bốn quyết định cần tách

Một phát hiện sau close nên có ít nhất bốn câu trả lời độc lập:

1. **Đã có thay đổi sau close hay chưa?** (quan sát kỹ thuật)
2. **Nó có tác động chỉ số/câu chuyện nghiệp vụ không?** (materiality)
3. **Bản sửa có bằng chứng hợp lệ và thẩm quyền không?** (accuracy, provenance)
4. **Có cần phát hành lại/công bố điều chỉnh không?** (quyết định quản trị)

Không viết một lệnh `UPDATE report SET total = new_total` rồi mặc định cả bốn câu hỏi đã được giải quyết.

## 6. Bộ dữ liệu mẫu: tám giao dịch có lịch sử thay đổi

Kỳ báo cáo **09/12/2026**, đóng **10/12/2026 08:00+07**, đánh giá **11/12/2026 12:00+07**. Tất cả giao dịch thuộc cùng kỳ nghiệp vụ và được cộng vào báo cáo theo giả định mẫu. Giá trị **`amount_vnd`** tính theo số nguyên VND. Mỗi bản sửa có `record_id`, `version` và mốc commit.

| ID | Snapshot lúc close (VND) | Snapshot khi đánh giá (VND) | Lịch sử đáng chú ý | Phân loại |
|---|---:|---:|---|---|
| **O101** | 100.000 | 100.000 | Không sửa | NO_CHANGE |
| **O102** | 200.000 | 180.000 | Sửa lúc 10/12 09:15 | POST_CLOSE_MATERIAL_UPDATE |
| **O103** | 55.000 | 55.000 | 50.000 → 55.000 lúc 10/12 **07:30** | NO_CHANGE đối với sau close |
| **O104** | — | 75.000 | Giao dịch ngày 09/12 chỉ tới hệ thống 10/12 10:00 | POST_CLOSE_LATE_INSERT |
| **O105** | 90.000 | 90.000 | Chỉ sửa `display_label` lúc 10/12 11:00 | POST_CLOSE_TECHNICAL_UPDATE |
| **O106** | 125.000 | 130.000 | 120.000 → 125.000 trước close; → 130.000 lúc 11:30 | POST_CLOSE_MATERIAL_UPDATE |
| **O107** | 65.000 | — | Xóa hiệu lực lúc 10/12 13:00 | POST_CLOSE_DELETE |
| **O108** | 80.000 | 82.000 | → 85.000 lúc 09:00; → 82.000 lúc 15:00 | POST_CLOSE_MATERIAL_UPDATE |

**Không được tính phiên bản gốc O103 là 50.000 tại close**: chỉnh sửa trước 08:00 đã được ghi nhận, nên snapshot close là **55.000**. Tương tự O106 có baseline **125.000**, không phải 120.000.

### 6.1. Đối soát tổng tiền ở hai snapshot

Tổng tại close:

\[
100000+200000+55000+90000+125000+65000+80000
=\boxed{715000\text{ VND}}
\]

Tổng tại thời điểm đánh giá:

\[
100000+180000+55000+75000+90000+130000+82000
=\boxed{712000\text{ VND}}
\]

Chênh lệch **ròng** của báo cáo:

\[
\Delta_{\text{net}}=712000-715000
=\boxed{-3000\text{ VND}}
\]

Bảng đóng góp:

| Đối tượng | Delta VND = giá trị mới − giá trị tại close |
|---|---:|
| O102 | −20.000 |
| O104 (bổ sung) | +75.000 |
| O106 | +5.000 |
| O107 (xóa khỏi báo cáo) | −65.000 |
| O108 | +2.000 |
| **Tổng ròng** | **−3.000** |

Nhìn vào **−3.000 VND** có thể tưởng kỳ báo cáo rất ít biến động. Nhưng tổng độ lớn chênh lệch ròng **theo từng đối tượng** là:

\[
|\!-20000|+|75000|+|5000|+|\!-65000|+|2000|
=\boxed{167000\text{ VND}}
\]

Còn tổng biến động tuyệt đối **theo từng lượt sự kiện sau close** là **173.000 VND**: O108 sửa +5.000 rồi −3.000 (độ lớn 8.000), thay vì chỉ chênh ròng +2.000. **Chênh ròng nhỏ không chứng minh rủi ro nhỏ**.

### 6.2. Chỉ số độ phủ thay đổi

Có **8 đối tượng** trong hợp của hai snapshot: 7 có mặt lúc close, 7 có mặt khi đánh giá, O104 chỉ có sau close và O107 chỉ có tại close.

- **5/8 = 62,50%** đối tượng bị thay đổi **nội dung hoặc sự hiện diện có tác động báo cáo**: O102, O104, O106, O107, O108.
- **1/8 = 12,50%** chỉ có thay đổi kỹ thuật không ảnh hưởng chỉ số: O105.
- **2/8 = 25,00%** giữ nguyên: O101, O103.
- **7 lượt sửa được ghi nhận sau close** trên O102, O104, O105, O106, O107 và hai lượt của O108; **6** trong số đó làm thay đổi số tiền/sự hiện diện, **1** là thay đổi kỹ thuật.
- **5** đối tượng bị ảnh hưởng vật chất khác với **6** lượt thay đổi vật chất. Không dùng số event làm mẫu số số đối tượng.

**Tỷ lệ 62,50%** là tỷ lệ trong **hợp của hai snapshot** được định nghĩa cho ví dụ này, không phải tỷ lệ sửa muộn chung của mọi hệ thống. Nếu dùng `số affected / số dòng tại close`, kết quả sẽ là **5/7 ≈ 71,43%**, nhưng mẫu số ấy **không chứa giao dịch mới xuất hiện**, nên phải đặt tên khác và không sử dụng thay thế một cách ngầm định.

## 7. PostgreSQL: tạo nhật ký phiên bản có thể tái lập

Ví dụ dùng **PostgreSQL** và tạo **bảng tạm**; không sửa dữ liệu sản xuất. Mỗi `record_id` có version tăng theo thời gian commit. `UPSERT` trong bảng này là **bản ảnh đầy đủ của đối tượng sau mỗi lần thay đổi** (không phải SQL UPSERT); `DELETE` là **tombstone**, không xóa dấu vết.

~~~sql
CREATE TEMP TABLE dq_report_revisions (
    record_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    version_no INTEGER NOT NULL CHECK (version_no > 0),
    operation TEXT NOT NULL CHECK (operation IN ('UPSERT', 'DELETE')),
    amount_vnd BIGINT,
    display_label TEXT,
    committed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (record_id, version_no),
    CHECK (
        (operation = 'UPSERT' AND amount_vnd IS NOT NULL)
        OR (operation = 'DELETE' AND amount_vnd IS NULL)
    )
);

INSERT INTO dq_report_revisions
(record_id, business_date, version_no, operation, amount_vnd,
 display_label, committed_at)
VALUES
('O101','2026-12-09',1,'UPSERT',100000,'a',
 TIMESTAMPTZ '2026-12-09 18:00+07'),
('O102','2026-12-09',1,'UPSERT',200000,'b',
 TIMESTAMPTZ '2026-12-09 18:00+07'),
('O102','2026-12-09',2,'UPSERT',180000,'b',
 TIMESTAMPTZ '2026-12-10 09:15+07'),

('O103','2026-12-09',1,'UPSERT',50000,'c',
 TIMESTAMPTZ '2026-12-09 18:00+07'),
('O103','2026-12-09',2,'UPSERT',55000,'c',
 TIMESTAMPTZ '2026-12-10 07:30+07'),

('O104','2026-12-09',1,'UPSERT',75000,'d',
 TIMESTAMPTZ '2026-12-10 10:00+07'),

('O105','2026-12-09',1,'UPSERT',90000,'old',
 TIMESTAMPTZ '2026-12-09 18:00+07'),
('O105','2026-12-09',2,'UPSERT',90000,'new',
 TIMESTAMPTZ '2026-12-10 11:00+07'),

('O106','2026-12-09',1,'UPSERT',120000,'e',
 TIMESTAMPTZ '2026-12-09 18:00+07'),
('O106','2026-12-09',2,'UPSERT',125000,'e',
 TIMESTAMPTZ '2026-12-10 07:40+07'),
('O106','2026-12-09',3,'UPSERT',130000,'e',
 TIMESTAMPTZ '2026-12-10 11:30+07'),

('O107','2026-12-09',1,'UPSERT',65000,'f',
 TIMESTAMPTZ '2026-12-09 18:00+07'),
('O107','2026-12-09',2,'DELETE',NULL,'f',
 TIMESTAMPTZ '2026-12-10 13:00+07'),

('O108','2026-12-09',1,'UPSERT',80000,'g',
 TIMESTAMPTZ '2026-12-09 18:00+07'),
('O108','2026-12-09',2,'UPSERT',85000,'g',
 TIMESTAMPTZ '2026-12-10 09:00+07'),
('O108','2026-12-09',3,'UPSERT',82000,'g',
 TIMESTAMPTZ '2026-12-10 15:00+07');
~~~

**Giới hạn mô hình mẫu:** `committed_at` giả định là mốc ghi nhận đã được xác nhận, không phải thời điểm bắt đầu transaction. Trong hệ thống thực, bản ghi có thể bị cập nhật nhiều lần trong một transaction, có nhiều nguồn, hoặc sửa `business_date`; khi đó cần thêm **transaction/version lineage, event time, nguồn phát hành, effective time, approval status và snapshot ID** để chốt đúng.

### 7.1. Dựng snapshot lúc close và snapshot khi đánh giá

Truy vấn dưới đây chọn **phiên bản cuối cùng đã được commit trước hoặc tại mốc** cho từng `record_id`, rồi loại tombstone khỏi các snapshot **đang có hiệu lực**.

~~~sql
WITH params AS (
    SELECT
        DATE '2026-12-09' AS report_date,
        TIMESTAMPTZ '2026-12-10 08:00+07' AS closed_at,
        TIMESTAMPTZ '2026-12-11 12:00+07' AS evaluated_at
),
close_ranked AS (
    SELECT r.*,
           ROW_NUMBER() OVER (
               PARTITION BY r.record_id
               ORDER BY r.committed_at DESC, r.version_no DESC
           ) AS rn
    FROM dq_report_revisions AS r
    CROSS JOIN params AS p
    WHERE r.business_date = p.report_date
      AND r.committed_at <= p.closed_at
),
close_snapshot AS (
    SELECT record_id, amount_vnd, display_label
    FROM close_ranked
    WHERE rn = 1 AND operation = 'UPSERT'
),
eval_ranked AS (
    SELECT r.*,
           ROW_NUMBER() OVER (
               PARTITION BY r.record_id
               ORDER BY r.committed_at DESC, r.version_no DESC
           ) AS rn
    FROM dq_report_revisions AS r
    CROSS JOIN params AS p
    WHERE r.business_date = p.report_date
      AND r.committed_at <= p.evaluated_at
),
eval_snapshot AS (
    SELECT record_id, amount_vnd, display_label
    FROM eval_ranked
    WHERE rn = 1 AND operation = 'UPSERT'
),
compared AS (
    SELECT
        COALESCE(c.record_id, e.record_id) AS record_id,
        (c.record_id IS NOT NULL) AS at_close,
        (e.record_id IS NOT NULL) AS at_eval,
        c.amount_vnd AS close_amount,
        e.amount_vnd AS eval_amount,
        c.display_label AS close_label,
        e.display_label AS eval_label,
        COALESCE(e.amount_vnd, 0)
            - COALESCE(c.amount_vnd, 0) AS amount_delta
    FROM close_snapshot AS c
    FULL OUTER JOIN eval_snapshot AS e USING (record_id)
),
classified AS (
    SELECT *,
        CASE
            WHEN NOT at_close THEN 'POST_CLOSE_LATE_INSERT'
            WHEN NOT at_eval THEN 'POST_CLOSE_DELETE'
            WHEN close_amount IS DISTINCT FROM eval_amount
                THEN 'POST_CLOSE_MATERIAL_UPDATE'
            WHEN close_label IS DISTINCT FROM eval_label
                THEN 'POST_CLOSE_TECHNICAL_UPDATE'
            ELSE 'NO_CHANGE'
        END AS change_type
    FROM compared
)
SELECT
    record_id, close_amount, eval_amount,
    amount_delta, change_type
FROM classified
ORDER BY record_id;
~~~

Kết quả:

| record_id | close_amount | eval_amount | amount_delta | change_type |
|---|---:|---:|---:|---|
| O101 | 100000 | 100000 | 0 | NO_CHANGE |
| O102 | 200000 | 180000 | −20000 | POST_CLOSE_MATERIAL_UPDATE |
| O103 | 55000 | 55000 | 0 | NO_CHANGE |
| O104 | NULL | 75000 | +75000 | POST_CLOSE_LATE_INSERT |
| O105 | 90000 | 90000 | 0 | POST_CLOSE_TECHNICAL_UPDATE |
| O106 | 125000 | 130000 | +5000 | POST_CLOSE_MATERIAL_UPDATE |
| O107 | 65000 | NULL | −65000 | POST_CLOSE_DELETE |
| O108 | 80000 | 82000 | +2000 | POST_CLOSE_MATERIAL_UPDATE |

**Tại sao dùng `FULL OUTER JOIN`?** Nếu chỉ `INNER JOIN`, ta bỏ sót **O104 được bổ sung** và **O107 bị xóa**. Nếu chỉ quét bảng hiện hành, O107 biến mất và không còn dấu để phát hiện tác động báo cáo.

**Tại sao dùng `IS DISTINCT FROM`?** Toán tử này so sánh khác nhau **có xét NULL một cách xác định**. Dù các snapshot đã phân biệt bằng cờ hiện diện, việc so giá trị nullable vẫn cần tránh để kết quả UNKNOWN ngầm trong câu CASE.

**Lưu ý:** truy vấn đang giả định `business_date` bất biến theo `record_id` cho các phiên bản trong bài. Nếu một correction chuyển đối tượng từ kỳ A sang kỳ B, phải dựng snapshot **trên toàn bộ tập khóa liên quan**, lấy thuộc tính `business_date` theo phiên bản tại mỗi as-of rồi đánh giá membership riêng cho từng kỳ. Chỉ lọc `business_date` trước khi chọn phiên bản có thể tạo kết luận sai.

### 7.2. Tổng hợp chênh lệch và tỷ lệ bản ghi bị tác động

Giữ nguyên các CTE từ `params` đến `classified` trong truy vấn 7.1; thay `SELECT` cuối bằng:

~~~sql
SELECT
    COUNT(*) AS union_records,
    COUNT(*) FILTER (WHERE at_close) AS close_records,
    COUNT(*) FILTER (WHERE at_eval) AS eval_records,
    COUNT(*) FILTER (
        WHERE change_type IN (
            'POST_CLOSE_LATE_INSERT',
            'POST_CLOSE_MATERIAL_UPDATE',
            'POST_CLOSE_DELETE'
        )
    ) AS material_changed_records,
    COUNT(*) FILTER (
        WHERE change_type = 'POST_CLOSE_TECHNICAL_UPDATE'
    ) AS technical_only_records,
    SUM(COALESCE(close_amount, 0)) AS close_total_vnd,
    SUM(COALESCE(eval_amount, 0)) AS eval_total_vnd,
    SUM(amount_delta) AS net_delta_vnd,
    SUM(ABS(amount_delta)) AS absolute_snapshot_delta_vnd,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE change_type IN (
                'POST_CLOSE_LATE_INSERT',
                'POST_CLOSE_MATERIAL_UPDATE',
                'POST_CLOSE_DELETE'
            )
        ) / NULLIF(COUNT(*), 0), 2
    ) AS material_changed_pct
FROM classified;
~~~

Kết quả mong đợi:

| union_records | close_records | eval_records | material_changed_records | technical_only_records | close_total_vnd | eval_total_vnd | net_delta_vnd | absolute_snapshot_delta_vnd | material_changed_pct |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 8 | 7 | 7 | 5 | 1 | 715000 | 712000 | −3000 | 167000 | 62.50 |

**Quan trọng:** `absolute_snapshot_delta_vnd` là tổng **độ lớn chênh lệch cuối kỳ theo đối tượng**, không phải tổng độ lớn từng lượt sửa. Để theo dõi sửa rồi hoàn tác, cần phân tích nhật ký phiên bản.

### 7.3. Đếm lượt sửa và tổng biến động tuyệt đối theo sự kiện

Truy vấn này sử dụng `LAG` trên **cùng một khóa**, thứ tự phiên bản và commit, nên biết giá trị **ngay trước mỗi phiên bản mới**. Phiên bản đầu tiên xuất hiện sau close được coi là **late insert**.

~~~sql
WITH params AS (
    SELECT
        DATE '2026-12-09' AS report_date,
        TIMESTAMPTZ '2026-12-10 08:00+07' AS closed_at,
        TIMESTAMPTZ '2026-12-11 12:00+07' AS evaluated_at
),
history AS (
    SELECT r.*,
        LAG(amount_vnd) OVER (
            PARTITION BY record_id
            ORDER BY committed_at, version_no
        ) AS previous_amount
    FROM dq_report_revisions AS r
    CROSS JOIN params AS p
    WHERE business_date = p.report_date
      AND committed_at <= p.evaluated_at
),
post_close AS (
    SELECT h.*,
        CASE
            WHEN operation = 'DELETE'
                THEN -COALESCE(previous_amount, 0)
            ELSE amount_vnd - COALESCE(previous_amount, 0)
        END AS event_amount_delta
    FROM history AS h
    CROSS JOIN params AS p
    WHERE h.committed_at > p.closed_at
)
SELECT
    COUNT(*) AS post_close_events,
    COUNT(DISTINCT record_id) AS touched_records,
    COUNT(*) FILTER (
        WHERE event_amount_delta <> 0
    ) AS material_events,
    SUM(event_amount_delta) AS net_event_delta_vnd,
    SUM(ABS(event_amount_delta)) AS gross_event_delta_vnd
FROM post_close;
~~~

Kết quả: **post_close_events = 7**, **touched_records = 6**, **material_events = 6**, **net_event_delta_vnd = −3000**, **gross_event_delta_vnd = 173000**.

**Diễn giải:** O108 có hai lượt sửa **+5.000** và **−3.000**, nên đóng góp **8.000** vào gross-event delta nhưng chỉ **+2.000** vào snapshot delta. Dữ liệu mẫu không có thao tác **sửa rồi khôi phục hoàn toàn**; nếu có, snapshot đầu/cuối có thể bằng nhau trong khi change log ghi nhiều biến động. Vì vậy **không thay thế việc giám sát nhật ký bằng so hai ảnh chụp**.

Trong hệ thống thật, nếu dữ liệu có nhiều event với `committed_at` bằng nhau, phải dùng **version/commit position** ổn định và chứng minh thứ tự; nếu có correction đảo `business_date`, cần mô hình đầy đủ cả các kỳ bị ảnh hưởng.

## 8. Java 17: dựng hai snapshot và đối chiếu có phiên bản

Chương trình Java 17 sau minh họa dữ liệu tương đương bằng **append-only revision list**. Mỗi `record_id` có các phiên bản có `committedAt` và `version`. Hàm `snapshotAt` chỉ chọn bản mới nhất **đã nhìn thấy tại mốc**, loại tombstone, nhờ đó phân biệt bản công bố lúc close và bản ở mốc đánh giá.

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.Locale;

public final class PostCloseChangeReview {
    record Revision(
        String id, int version, Instant committedAt,
        Long amount, String label, boolean deleted
    ) {}

    record RecordValue(long amount, String label) {}

    enum ChangeType {
        NO_CHANGE, POST_CLOSE_LATE_INSERT,
        POST_CLOSE_MATERIAL_UPDATE, POST_CLOSE_DELETE,
        POST_CLOSE_TECHNICAL_UPDATE
    }

    static Instant at(String value) {
        return Instant.parse(value);
    }

    static Revision upsert(
        String id, int ver, String instant,
        long amount, String label
    ) {
        return new Revision(
            id, ver, at(instant), amount, label, false);
    }

    static Revision delete(String id, int ver, String instant) {
        return new Revision(
            id, ver, at(instant), null, null, true);
    }

    // Chỉ so các revision có committedAt <= asOf.
    // Sử dụng version là tie-breaker trong cùng entity.
    static Map<String, RecordValue> snapshotAt(
        List<Revision> revisions, Instant asOf
    ) {
        List<Revision> sorted = new ArrayList<>(revisions);
        sorted.sort(
            Comparator.comparing(Revision::committedAt)
                .thenComparingInt(Revision::version)
        );
        Map<String, RecordValue> state = new LinkedHashMap<>();
        for (Revision revision : sorted) {
            if (revision.committedAt().isAfter(asOf)) {
                break;
            }
            if (revision.deleted()) {
                state.remove(revision.id());
            } else {
                state.put(
                    revision.id(),
                    new RecordValue(
                        revision.amount(), revision.label()));
            }
        }
        return state;
    }

    static ChangeType classify(
        RecordValue close, RecordValue evaluated
    ) {
        if (close == null && evaluated != null) {
            return ChangeType.POST_CLOSE_LATE_INSERT;
        }
        if (close != null && evaluated == null) {
            return ChangeType.POST_CLOSE_DELETE;
        }
        if (close == null) {
            return ChangeType.NO_CHANGE;
        }
        if (close.amount() != evaluated.amount()) {
            return ChangeType.POST_CLOSE_MATERIAL_UPDATE;
        }
        if (!java.util.Objects.equals(
                close.label(), evaluated.label())) {
            return ChangeType.POST_CLOSE_TECHNICAL_UPDATE;
        }
        return ChangeType.NO_CHANGE;
    }

    static long amount(RecordValue value) {
        return value == null ? 0L : value.amount();
    }

    public static void main(String[] args) {
        // close: 2026-12-10 08:00 UTC+07 = 01:00Z.
        // evaluation: 2026-12-11 12:00 UTC+07 = 05:00Z.
        Instant closeAt = at("2026-12-10T01:00:00Z");
        Instant evaluatedAt = at("2026-12-11T05:00:00Z");

        String original = "2026-12-09T11:00:00Z";
        List<Revision> revisions = List.of(
            upsert("O101",1,original,100000,"a"),
            upsert("O102",1,original,200000,"b"),
            upsert("O102",2,"2026-12-10T02:15:00Z",180000,"b"),
            upsert("O103",1,original,50000,"c"),
            upsert("O103",2,"2026-12-10T00:30:00Z",55000,"c"),
            upsert("O104",1,"2026-12-10T03:00:00Z",75000,"d"),
            upsert("O105",1,original,90000,"old"),
            upsert("O105",2,"2026-12-10T04:00:00Z",90000,"new"),
            upsert("O106",1,original,120000,"e"),
            upsert("O106",2,"2026-12-10T00:40:00Z",125000,"e"),
            upsert("O106",3,"2026-12-10T04:30:00Z",130000,"e"),
            upsert("O107",1,original,65000,"f"),
            delete("O107",2,"2026-12-10T06:00:00Z"),
            upsert("O108",1,original,80000,"g"),
            upsert("O108",2,"2026-12-10T02:00:00Z",85000,"g"),
            upsert("O108",3,"2026-12-10T08:00:00Z",82000,"g")
        );

        Map<String, RecordValue> atClose =
            snapshotAt(revisions, closeAt);
        Map<String, RecordValue> atEval =
            snapshotAt(revisions, evaluatedAt);

        Set<String> ids = new TreeSet<>(atClose.keySet());
        ids.addAll(atEval.keySet());

        long closeTotal = 0, evaluatedTotal = 0;
        long absoluteSnapshotDelta = 0;
        int materialRecords = 0, technicalRecords = 0;

        for (String id : ids) {
            RecordValue before = atClose.get(id);
            RecordValue after = atEval.get(id);
            ChangeType change = classify(before, after);
            long delta = amount(after) - amount(before);

            closeTotal += amount(before);
            evaluatedTotal += amount(after);
            absoluteSnapshotDelta += Math.abs(delta);

            if (change == ChangeType.POST_CLOSE_LATE_INSERT
                    || change == ChangeType.POST_CLOSE_MATERIAL_UPDATE
                    || change == ChangeType.POST_CLOSE_DELETE) {
                materialRecords++;
            }
            if (change == ChangeType.POST_CLOSE_TECHNICAL_UPDATE) {
                technicalRecords++;
            }
            System.out.printf(
                "%s close=%d eval=%d delta=%d %s%n",
                id, amount(before), amount(after), delta, change);
        }

        // Tính biến động theo các lần revision, không chỉ hai snapshot.
        Map<String, List<Revision>> byId = new LinkedHashMap<>();
        revisions.stream()
            .filter(r -> !r.committedAt().isAfter(evaluatedAt))
            .forEach(r -> byId.computeIfAbsent(
                r.id(), ignored -> new ArrayList<>()).add(r));

        long grossEventDelta = 0;
        int postCloseEvents = 0, materialEvents = 0;

        for (List<Revision> history : byId.values()) {
            history.sort(
                Comparator.comparing(Revision::committedAt)
                    .thenComparingInt(Revision::version));
            long previous = 0;
            for (Revision revision : history) {
                long current = revision.deleted()
                    ? 0 : revision.amount();
                long delta = current - previous;
                if (revision.committedAt().isAfter(closeAt)) {
                    postCloseEvents++;
                    grossEventDelta += Math.abs(delta);
                    if (delta != 0) materialEvents++;
                }
                previous = current;
            }
        }

        System.out.printf(Locale.ROOT,
            "union=%d close_rows=%d eval_rows=%d "
            + "material_records=%d technical_only=%d%n",
            ids.size(), atClose.size(), atEval.size(),
            materialRecords, technicalRecords);
        System.out.printf(Locale.ROOT,
            "close_total=%d eval_total=%d net=%d "
            + "absolute_snapshot_delta=%d%n",
            closeTotal, evaluatedTotal,
            evaluatedTotal - closeTotal, absoluteSnapshotDelta);
        System.out.printf(Locale.ROOT,
            "post_close_events=%d material_events=%d "
            + "gross_event_delta=%d%n",
            postCloseEvents, materialEvents, grossEventDelta);
    }
}
~~~

Kết quả tổng hợp mong đợi:

~~~text
union=8 close_rows=7 eval_rows=7 material_records=5 technical_only=1
close_total=715000 eval_total=712000 net=-3000 absolute_snapshot_delta=167000
post_close_events=7 material_events=6 gross_event_delta=173000
~~~

**Giới hạn:** đây là một mô hình **in-memory** cho bài tập, dùng `long` VND và giả định mỗi phiên bản là một ảnh đầy đủ đã commit. Một hệ thống thực cần bảo đảm thứ tự commit, có thể dùng CDC transaction metadata, snapshot bền vững và lưu `event_at`, `business_date`, `source_version` và bằng chứng phê duyệt. Với giá trị tài chính có phần thập phân, dùng `BigDecimal` và chính sách làm tròn/đơn vị đã thống nhất.

**Không tạo snapshot lịch sử bằng cách lọc bảng hiện hành theo `updated_at`.** Nếu bảng chỉ giữ giá trị mới nhất, những giá trị từng tồn tại nhưng đã bị ghi đè hoặc xóa không thể được phục hồi bằng bộ lọc timestamp thông thường.

## 9. Quy tắc đánh giá sau chốt: PASS, FAIL, UNKNOWN, REVIEW

Không nên gán mọi sửa sau close là `FAIL` của timeliness mà không xét hợp đồng. Có thể định nghĩa **hai phép đo riêng**:

### 9.1. Phép đo “ổn định báo cáo” (post-close stability)

- **PASS:** đối tượng có đủ hai snapshot và **không có thay đổi làm tác động kết quả báo cáo**.
- **FAIL:** có thay đổi vật chất sau close khi hợp đồng cấm hoặc yêu cầu ghi nhận vi phạm.
- **REVIEW:** có thay đổi vật chất nhưng chính sách cho phép correction sau chốt có phê duyệt; cần quyết định restate.
- **UNKNOWN:** thiếu snapshot, commit position, trường nghiệp vụ hoặc bằng chứng để chấm.
- **NOT_APPLICABLE:** đối tượng không thuộc kỳ hoặc loại báo cáo.

### 9.2. Phép đo “tính kịp thời của dữ liệu/correction”

\[
\text{lateness} =
t_{\text{first\_available}} - t_{\text{due}}
\]

Trong đó `due` là **hạn bàn giao theo hợp đồng**, không nhất thiết bằng `closed_at`. Nếu một correction có **SLA riêng**, phải dùng due time của correction. Có thể ghi thêm:

\[
\text{post-close delay} =
t_{\text{committed}} - t_{\text{closed}}
\]

Giá trị này đo **độ trễ tương đối so với close**, không tự là **vi phạm SLA** nếu các điều chỉnh muộn được phép theo quy trình.

**Ví dụ:** O102 sửa lúc 09:15, close lúc 08:00, nên `post-close delay = 75 phút`. Nhưng nếu hợp đồng cho phép correction trước 12:00 theo luồng phê duyệt, nó **không nhất thiết vi phạm SLA sửa dữ liệu**. Báo cáo vẫn cần ghi nhận tác động và quyết định có phát hành lại.

**Một kỳ có thể vừa đúng thời hạn phát hành vừa phải restate sau đó.** Đừng thay thế chỉ số `report_published_on_time` bằng `report_never_changed`.

## 10. Chọn ngưỡng tác động và tránh bị che bởi bù trừ

Một chính sách minh họa có thể kết hợp:

1. **Ngưỡng tuyệt đối:** điều chỉnh của một bản ghi có \(|\Delta| \ge 10.000\) VND cần review.
2. **Ngưỡng tương đối:** \(|\Delta_{\text{net}}| / |\text{close total}|\) vượt 1% thì ưu tiên xem xét báo cáo.
3. **Ngưỡng tổng biến động:** \(\sum |\Delta_i|\) vượt một mức sẽ cần review dù các thay đổi bù trừ nhau.
4. **Điều kiện quan trọng không dựa số tiền:** xóa giao dịch đã quyết toán, thay tài khoản nhận tiền, sửa trạng thái pháp lý phải được review dù net delta gần 0.
5. **Ngưỡng theo số bản ghi:** quá nhiều đối tượng bị sửa so với tổng kỳ, hoặc một nguồn liên tục có các correction sau chốt.

Với ví dụ:

\[
\frac{3000}{715000}\times 100
\approx 0{,}42\%
\]

Nếu chỉ xem **chênh ròng 0,42%**, có thể bỏ qua một đợt sửa lớn. Trong khi đó:

\[
\frac{167000}{715000}\times100
\approx 23{,}36\%
\]

Tổng chênh lệch tuyệt đối của các đối tượng so với tổng close là **23,36%**, đủ để thấy biến động không hề nhỏ. Đây là **hai chỉ số khác nhau**: 0,42% là tỷ lệ độ lớn net change, 23,36% là tỷ lệ tổng độ lớn snapshot change, không được đặt cùng một nhãn “tỷ lệ lỗi”.

**Không coi các ngưỡng trên là quy tắc tài chính mặc định.** Đơn vị quản trị báo cáo phải phê duyệt ngưỡng, và có thể buộc báo cáo mọi thay đổi bất kể trị số.

## 11. Phát hành lại (restatement) mà không viết lại lịch sử

Một report catalog nên lưu:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `report_id` | SALES-2026-12-09 | Định danh kỳ/loại báo cáo |
| `report_version` | v1, v2 | Phân biệt các bản công bố |
| `status` | FINAL / RESTATED / SUPERSEDED | Trạng thái phát hành |
| `period_start/end` | Cửa sổ ngày 09/12 +07 | Phạm vi dữ liệu |
| `closed_at`, `published_at` | Mốc đóng/công bố ban đầu | Chứng minh đúng thời hạn |
| `snapshot_id`, `commit_position` | Nguồn dữ liệu của mỗi phiên bản | Tái lập bản công bố |
| `metric_rule_version` | Phương pháp tính | Tránh so số liệu khác định nghĩa |
| `total_vnd`, `record_count` | 715.000/7 ở v1 | Lưu chỉ số đã phát hành |
| `supersedes_report_version` | v2 thay v1 | Truy vết quan hệ thay thế |
| `change_summary` / `evidence_refs` | O102/O104/O106/O107/O108 | Giải thích delta |
| `approved_by`, `approval_at` | Chủ báo cáo | Chứng minh thẩm quyền |

**Ví dụ:**

- `v1`: FINAL, đóng lúc 08:00 ngày 10/12, tổng **715.000 VND**, 7 bản ghi.
- `v2`: RESTATED được phê duyệt sau đối soát, tổng **712.000 VND**, 7 bản ghi, chênh **−3.000 VND**.
- `v1` được đánh dấu **SUPERSEDED trong danh mục phát hành**, nhưng **nội dung v1 vẫn bất biến**.

Câu hỏi “báo cáo được công bố lúc 08:30 ngày 10/12 ghi gì?” phải trả về **v1**. Câu hỏi “số liệu mới nhất đã phê duyệt hiện là bao nhiêu?” có thể trả **v2**. Dashboard cần cho phép người dùng biết **đang xem phiên bản nào**, thay vì một ô tổng số tự đổi mà không có thông báo.

### 11.1. Nếu correction sau close chưa được xác minh

Một sửa dữ liệu có thể từ nguồn chưa có thẩm quyền, chứng từ PENDING hoặc hai nguồn có giá trị mâu thuẫn. Khi đó:

- Ghi **DETECTED / NEEDS_REVIEW**, lưu bằng chứng và đánh giá độ phủ.
- **Không tự động chọn** số tiền mới làm ground truth.
- Có thể cách ly bản sửa khỏi **báo cáo được phát hành chính thức**, tùy chính sách.
- Phân định **nguồn chịu trách nhiệm** và thời hạn giải quyết.
- Sau phê duyệt mới phát hành `RESTATED` hoặc ghi quyết định **NO_RESTATEMENT** với lý do.

Tránh để mục tiêu tăng tỷ lệ đúng hạn làm hệ thống **ẩn correction** thay vì giải quyết nguồn gốc.

## 12. Giám sát pipeline và phát hiện bất thường

Một luồng kiểm soát có thể tổ chức như sau:

~~~mermaid
flowchart TD
    A["Kỳ báo cáo + timezone + closed_at"] --> C["Snapshot/commit position lúc close"]
    B["Revision log / CDC / event log"] --> D["Snapshot as-of evaluated_at"]
    C --> E["Đối chiếu cùng grain, key, thời gian hiệu lực"]
    D --> E
    E --> F["Phân loại insert/update/delete/technical/unknown"]
    F --> G["So delta ròng, gross, số đối tượng và số event"]
    G --> H{"Ảnh hưởng report / đủ chứng cứ?"}
    H -- "Không" --> I["UNKNOWN / cần reference, owner"]
    H -- "Có" --> J["Review materiality + chính sách restate"]
    J --> K{"Được phê duyệt phát hành lại?"}
    K -- "Có" --> L["Tạo report_version mới, giữ v1"]
    K -- "Không" --> M["Giữ v1, lưu quyết định + finding"]
    I --> N["Giám sát SLA, coverage, audit"]
    L --> N
    M --> N
~~~

Các chỉ số giám sát:

| Chỉ số | Công thức / đơn vị | Giới hạn diễn giải |
|---|---|---|
| **Post-close materially changed rate** | Số đối tượng ảnh hưởng report / số đối tượng trong hợp hai snapshot | Bao gồm insert/delete; phải công bố mẫu số |
| **Post-close change event count** | Số lượt sửa đã ghi sau close | Một đối tượng có thể sửa nhiều lần |
| **Late insert count** | Số khóa thuộc kỳ chỉ xuất hiện sau close | Phải có event time/khóa đáng tin |
| **Post-close delete count** | Số đối tượng mất khỏi snapshot do tombstone/hủy | Phân biệt xóa kỹ thuật với xóa hiệu lực nghiệp vụ |
| **Net delta** | Tổng mới − tổng close | Có thể bị bù trừ |
| **Absolute snapshot delta** | Tổng \(|giá trị\_mới - giá trị\_đóng|\) theo khóa, insert/delete tính với 0 | Không chứa các dao động trung gian |
| **Gross event delta** | Tổng \(|delta|\) theo từng revision sau close | Phát hiện sửa rồi hoàn tác |
| **Restatement count / age** | Số kỳ được phát hành lại; thời gian từ phát hiện đến phê duyệt | Đo quy trình quản trị |
| **Evidence coverage** | Đối tượng hậu chốt có chứng cứ đủ thẩm quyền / số đối tượng cần xác minh | Không có bằng chứng ≠ không có lỗi |
| **Close-to-correction delay** | `committed_at - closed_at` | Chỉ là độ trễ sau chốt, không tự là vi phạm SLA |

Ví dụ, nếu **gross-event delta** tăng mạnh nhưng **net delta** ổn định, có thể hệ thống bị **dao động cập nhật, retry sai hoặc sửa rồi hoàn tác**, không hẳn nhu cầu nghiệp vụ đã thay đổi. Nếu một phân vùng lịch sử nhận hàng loạt INSERT sau close, cần kiểm tra **pipeline mất phân vùng, backlog, backfill hoặc nguồn bàn giao muộn**.

### 12.1. Chọn ngưỡng động có kiểm soát

Có thể giám sát số correction sau close theo **ngày trong tuần, nguồn và loại báo cáo**, dùng baseline nhiều kỳ đã chốt và cảnh báo bất thường. Nhưng baseline phải loại các kỳ xảy ra backfill quy mô lớn hoặc thay đổi chính sách; nếu không, ngưỡng động sẽ học theo sự cố và che các lần chậm tiếp theo.

Một ngưỡng cảnh báo thống kê chỉ tạo **ứng viên điều tra**, không thay thế các nghĩa vụ công bố lại báo cáo hay ngưỡng rủi ro nghiệp vụ bắt buộc.

## 13. Xử lý lỗi sau chốt: lựa chọn theo nguyên nhân

| Phát hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Giao dịch cũ xuất hiện sau close | Producer gửi muộn, pipeline backlog, thiếu partition | Kiểm tra manifest, SLA nguồn, event time và completeness của kỳ |
| Một amount bị sửa sau close | Đối soát mới, lỗi nhập, correction có phê duyệt | Thu chứng cứ, đo tác động, owner duyệt restate |
| Giao dịch bị xóa khỏi kết quả kỳ | Hủy giao dịch, delete lỗi, thay đổi phân loại | Tìm tombstone và approval; không xóa raw evidence |
| Trường kỹ thuật cập nhật muộn | Reindex, reingest, thay tracing metadata | Ghi audit, tách khỏi chỉ số material changes |
| Một đối tượng sửa nhiều lần | Retry/update không lũy đẳng, nhiều nguồn tranh chấp | Kiểm tra event ID, version, idempotency, source authority |
| Dữ liệu chốt không thể tái lập | Snapshot không lưu, bảng bị overwrite, thiếu CDC | Gắn UNKNOWN, cải thiện versioning và retention |
| Hai bản báo cáo “FINAL” cho cùng kỳ | Không có report_version hoặc trạng thái supersession rõ | Lập report catalog bất biến và chính sách publication |
| Bản sửa làm chuyển ngày nghiệp vụ | Sửa timezone/event_at/business_date | Đối chiếu cả kỳ cũ và kỳ mới, tránh bỏ lọt/bù trùng |
| Sự kiện có `ingested_at` trước `event_at` | Clock skew, timezone, timestamp sai nghĩa | Xác minh đồng hồ trước khi tính lateness |
| Đơn vị tiền hoặc điều kiện tổng thay đổi | Currency/metric logic thay phiên bản | Phân biệt **data restatement** và **methodology restatement** |

**Không sửa hoặc xóa raw event để “trả báo cáo về số cũ”.** Nếu bản sửa thật sự sai, nên phát hành một **correction/reversal có provenance**, giữ lịch sử từng lần cập nhật, rồi tính kết quả trên nguồn đã được kiểm soát.

## 14. Mẫu kết quả kiểm tra có thể audit

Một bản ghi kết quả chi tiết có thể có:

~~~text
finding_id: DQ-POST-CLOSE-O102-20261211
report_id: SALES-2026-12-09
report_version_at_close: v1
rule_id: dq.sales.post_close_change.v1
record_id: O102
business_date: 2026-12-09
closed_at: 2026-12-10T08:00:00+07:00
evaluated_at: 2026-12-11T12:00:00+07:00
close_snapshot_ref: close-snapshot-20261210-0800
eval_snapshot_ref: eval-snapshot-20261211-1200
change_type: POST_CLOSE_MATERIAL_UPDATE
close_amount_vnd: 200000
eval_amount_vnd: 180000
amount_delta_vnd: -20000
first_post_close_commit_at: 2026-12-10T09:15:00+07:00
evidence_status: PENDING_REVIEW
resolution_status: OPEN
owner: Finance-DQ
~~~

Đây là một **mẫu metadata**, không phải YAML cần ghi vào repository. Nó minh họa việc lưu đủ thông tin để người khác tái lập phép so sánh, tìm bản sửa và đối chiếu báo cáo cũ. Với dữ liệu nhạy cảm, chỉ lưu **tham chiếu có quyền truy cập**, không ghi chứng từ hoặc thông tin cá nhân nguyên văn vào log.

Một lần `RESTATED` nên thêm `approved_by`, `approved_at`, `new_report_version`, `supersedes_report_id`, `reason_code` và **danh sách finding đã đóng**.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| “Kỳ kết thúc lúc nửa đêm nên 00:01 là post-close” | Nhầm `period_end` với `closed_at` | Xác định rõ giờ close và timezone |
| So bảng hiện hành với bản báo cáo mà không có snapshot | Không giải thích được phiên bản và thời điểm thay đổi | Giữ snapshot, CDC/commit position |
| Dùng `updated_at` chung làm chứng cứ mọi sửa tiền | Metadata refresh tạo nhiều alert giả | So đúng trường tác động báo cáo |
| Bỏ qua insert/delete, chỉ so các khóa cùng có mặt | Thiếu dòng bổ sung và tombstone | FULL OUTER JOIN hoặc set difference |
| Chỉ xem net delta | Các thay đổi có thể bù trừ | Xem absolute snapshot và gross event delta |
| Chỉ so hai snapshot | Không thấy sửa rồi hoàn tác hoàn toàn | Đọc append-only change log |
| Kết luận mọi sửa muộn là dữ liệu sai | Sửa muộn có thể chính xác và hợp lệ | Tách timeliness, accuracy, evidence |
| Tự động cập nhật số liệu FINAL khi dữ liệu đổi | Mất dấu vết bản đã công bố | Report version + restatement approval |
| Dùng chứng từ xuất hiện sau as-of khi tái lập kỳ cũ | Look-ahead bias | Chọn snapshot/commit position đúng mốc |
| Gộp mọi thứ vào tỷ lệ “trễ” | Khác mẫu số giữa object, event, amount | Định nghĩa rõ từng KPI |
| Không kiểm tra chuyển business_date | Một bản ghi có thể rời kỳ này sang kỳ khác | So membership tại cả hai snapshot |
| Lấy ngưỡng động từ các kỳ có backfill | Baseline học theo sự cố | Lọc sự kiện bất thường và quản lý baseline |
| Xóa dữ liệu gốc để đỡ phải restate | Mất accuracy/provenance | Correction event có phê duyệt |
| Không phân biệt dữ liệu đến muộn và sửa sau close | Phân công sai nguyên nhân | Phân loại LATE_INSERT/UPDATE/DELETE |

## 16. Bài tập thực hành

Một báo cáo tồn kho theo **giá trị VND** của ngày 09/12/2026 được đóng lúc **10/12/2026 08:00+07**. Đánh giá lại lúc **11/12 12:00+07**. Kỳ này có bốn đối tượng trong **hợp của hai snapshot**, với các thay đổi:

| Mã | Giá trị khi close | Giá trị khi đánh giá | Lịch sử sau close |
|---|---:|---:|---|
| **A** | 100 | 110 | 100 → 130 lúc 09:00; 130 → 110 lúc 11:00 |
| **B** | 200 | — | Xóa hiệu lực lúc 10:00 |
| **C** | — | 150 | Bổ sung giao dịch ngày 09/12 lúc 10:30 |
| **D** | 300 | 300 | Chỉ sửa `display_label` lúc 12:00 |

Các số trong bảng đều cùng **đơn vị VND** nhằm luyện cách tính; trong sản xuất thông thường số tiền có thể lớn hơn nhiều. Giả định tất cả các revision được ghi sau close và nhìn thấy trước `evaluated_at`.

**Yêu cầu**

1. Phân loại A, B, C, D theo các loại post-close change.
2. Tính **tổng giá trị tại close**, **tổng giá trị khi đánh giá**, **net delta**.
3. Tính **absolute snapshot delta** theo đối tượng.
4. Tính **gross event delta** sau close. Vì sao kết quả khác câu 3?
5. Có bao nhiêu đối tượng thay đổi vật chất, bao nhiêu lượt sửa vật chất và bao nhiêu lượt sửa kỹ thuật? Tính **tỷ lệ đối tượng thay đổi vật chất** trên hợp hai snapshot.
6. Nếu policy yêu cầu review khi \(|\Delta|\ge 100\) VND đối với một bản ghi, đối tượng nào cần review? Một quy tắc chỉ xét net delta của toàn báo cáo có bỏ sót rủi ro gì?
7. Nếu chứng cứ về việc xóa B còn PENDING, có nên xóa B khỏi **bản báo cáo FINAL đã công bố** ngay không?
8. Nếu giá trị của C được nạp vào ngày 10/12 nhưng `event_at` thuộc 09/12, nên gán báo cáo nào và cần lưu hai timestamp nào?
9. Nêu ít nhất **tám trường** cho `report_version` và finding để tái lập kết quả sau backfill.

### Đáp án gợi ý

1. **A = POST_CLOSE_MATERIAL_UPDATE**; **B = POST_CLOSE_DELETE**; **C = POST_CLOSE_LATE_INSERT**; **D = POST_CLOSE_TECHNICAL_UPDATE**.
2. **Close total = 100+200+300 = 600**; **eval total = 110+150+300 = 560**; **net delta = 560−600 = −40 VND**.
3. **Absolute snapshot delta = |+10| + |−200| + |+150| + |0| = 360 VND**.
4. A sửa **+30 rồi −20**, nên gross của A là **50** thay vì **10**. Gross event delta = **50 + 200 + 150 = 400 VND**. Nếu chỉ so hai snapshot, không thấy biên độ sửa trung gian.
5. **3/4 đối tượng = 75%** có thay đổi vật chất (A, B, C); có **4 lượt sửa vật chất** (A hai lần, B và C một lần); **1 lượt sửa kỹ thuật** (D).
6. B có \(|−200|\ge100\), C có \(|+150|\ge100\), nên cần review theo ngưỡng minh họa. A có net +10 nhưng hai lượt sửa; một quy tắc chỉ xét **net delta toàn kỳ = −40** có thể bỏ sót biến động bù trừ và bản ghi nhạy cảm.
7. **Không.** Giữ v1 FINAL; ghi finding PENDING/NEEDS_REVIEW, xác minh chứng cứ và thẩm quyền. Chỉ phát hành RESTATED/phiên bản điều chỉnh khi được phê duyệt.
8. Vì sự kiện có **event time của ngày 09/12**, nó thuộc **kỳ 09/12 theo hợp đồng** dù được nạp ngày 10/12; lưu ít nhất `event_at` và `ingested_at/committed_at`, cùng thời gian close và as-of để biết nó đến muộn.
9. Ví dụ: `report_id`, `report_version`, `period_start/end`, `timezone`, `closed_at`, `evaluated_at`, `published_at`, `snapshot_id`, `commit_position`, `rule_version`, `record_id`, `version_no`, `old_value`, `new_value`, `change_type`, `amount_delta`, `evidence_ref`, `approval_status`, `supersedes_report_id`, `owner`.

## 17. Ghi nhớ

- Kỳ báo cáo **kết thúc**, **đóng** và **được đánh giá lại** là ba mốc khác nhau; phải lưu timezone, khoảng thời gian và snapshot.
- **Late insert**, **correction**, **delete** và **technical update** cần phân loại riêng, không gộp thành một lỗi chung.
- So **hai snapshot** để biết **tác động ròng và số đối tượng đổi**; đọc **change log** để thấy **số lượt sửa và biến động trung gian**.
- **Net delta nhỏ không có nghĩa không có rủi ro**: luôn xem thêm absolute delta, gross event delta và các thay đổi trọng yếu.
- **Post-close change không tự đồng nghĩa accuracy FAIL**; cần chứng cứ, quy tắc nghiệp vụ, thời hạn và quyết định phê duyệt.
- **Báo cáo FINAL phải có phiên bản bất biến**; restatement tạo bản mới có truy vết, không sửa âm thầm bản công bố cũ.
- SQL/Java hữu ích để đo và tự động cảnh báo, nhưng phải dựa trên **hợp đồng đóng kỳ, lịch sử phiên bản và các mốc as-of đáng tin cậy**.

Trong **DATA_QUALITY**, đánh giá dữ liệu sửa đổi sau khi kỳ báo cáo đã đóng giúp cân bằng hai yêu cầu tưởng như đối lập: **giữ nguyên được điều đã công bố** và **tiếp nhận được sự thật mới có chứng cứ**. Khi tách đúng các loại sửa, đo đầy đủ tác động, lưu snapshot/phiên bản và kiểm soát việc phát hành lại, pipeline có thể cải thiện tính kịp thời mà không đánh đổi độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất hoặc khả năng kiểm toán dữ liệu.
