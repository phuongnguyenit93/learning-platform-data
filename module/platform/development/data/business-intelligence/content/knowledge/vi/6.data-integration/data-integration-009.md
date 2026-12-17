# Ghi log, lưu dấu kiểm soát và quản lý lỗi trong luồng dữ liệu

## 1. Vì sao luồng dữ liệu BI phải để lại dấu vết?

Trong **Business Intelligence (BI)**, một dashboard có thể hiển thị sai dù công thức KPI không đổi: dữ liệu nguồn đến muộn, một đợt nạp bỏ sót trang API, giao dịch bị tải hai lần, cột đổi kiểu hoặc job thất bại sau khi đã ghi một phần dữ liệu. Nếu luồng chỉ báo “thành công” hay “thất bại” mà không lưu thông tin kiểm chứng, nhóm BI khó xác định **dữ liệu nào đã xử lý, lúc nào, bằng quy tắc gì và có đủ để công bố báo cáo chưa**.

Ví dụ, trưởng kinh doanh yêu cầu xem doanh thu đã đối soát trước 08:00. Job nạp dữ liệu lúc 07:10 kết thúc với trạng thái kỹ thuật thành công, nhưng chỉ ghi được ba trong bốn giao dịch hợp lệ. Dashboard vẫn mở bình thường và báo doanh thu thấp hơn thực tế. Hệ thống cần phát hiện lỗi bằng **đối soát số bản ghi/tổng tiền**, chặn công bố phiên bản chưa đạt và giữ dấu vết đủ để xử lý lại.

Bài học thuộc chương **Tích hợp dữ liệu** của module `BUSINESS_INTELLIGENCE`, tập trung kỹ thuật và quy trình dùng được khi tích hợp nguồn cho **Excel, Power BI, Tableau hoặc Looker**. Nội dung gồm: thiết kế log có cấu trúc, lưu dấu kiểm soát, checkpoint, phân loại lỗi, retry, cách cô lập dữ liệu xấu, đối soát và quy trình xử lý sự cố phục vụ việc cập nhật báo cáo đáng tin cậy.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **log vận hành**, **audit trail**, **dấu vết dòng dữ liệu**, **checkpoint** và **kết quả kiểm tra chất lượng**.
2. Thiết kế một bộ trường log đủ để truy vết từng lần chạy và từng bước của luồng ETL/ELT.
3. Xác định **control totals** (số lượng, số tiền, số khóa duy nhất) và quy tắc đối soát trước khi phát hành dữ liệu.
4. Chọn cách xử lý lỗi phù hợp: retry có giới hạn, cách ly bản ghi, dừng batch, phục hồi từ checkpoint hoặc chạy lại an toàn.
5. Mô tả một sự cố bằng bằng chứng, tác động đến dashboard/KPI, nguyên nhân, hành động khôi phục và cách ngăn tái diễn.

## 2. Phân biệt năm loại thông tin kiểm soát

| Khái niệm | Trả lời câu hỏi nào? | Ví dụ trong luồng doanh thu |
|---|---|---|
| **Execution log** – nhật ký thực thi | Job/bước nào đã chạy, lúc nào, kết quả và lỗi gì? | `orders_ingest` chạy 07:10, lấy sáu dòng, bước load lỗi ở batch `B001`. |
| **Audit trail** – dấu vết kiểm toán | Ai hoặc tác vụ nào đã **thay đổi** dữ liệu, cấu hình, quyền hoặc quyết định công bố? | Run `R20261103-01` đưa phiên bản dữ liệu `V17` vào kho lúc 07:22; ai duyệt xuất bản. |
| **Data lineage** – dòng dữ liệu | Một trường/KPI trong báo cáo được tạo từ nguồn và phép biến đổi nào? | `net_sales` lấy từ giao dịch hợp lệ, trừ khoản điều chỉnh theo quy tắc được duyệt. |
| **Checkpoint / watermark** | Đến đâu đã xử lý **thành công và có thể tiếp tục an toàn**? | Đã commit dữ liệu đến `updated_at` xác định và khóa kết thúc phân trang. |
| **Data-quality/control result** – kết quả kiểm tra | Số liệu có đầy đủ, chính xác theo quy tắc và đối soát được không? | Bốn giao dịch hợp lệ nhưng chỉ ba giao dịch có mặt ở bảng đích: **FAIL**. |

Chúng bổ trợ nhau nhưng không thay thế nhau. **Log “200 OK” của API** chỉ chứng minh một yêu cầu có phản hồi; nó không chứng minh dữ liệu đủ. **Checkpoint đã lưu** không chứng minh KPI đúng nếu công thức mapping sai. **Lineage** nói dữ liệu đi qua đâu, còn **audit trail** trả lời lần thay đổi nào đã diễn ra và do ai/tác vụ nào thực hiện.

Một luồng có thể ghi các loại thông tin này trong cùng hệ thống quan sát, nhưng nên tách mục đích, quyền truy cập, thời hạn lưu và tính bất biến của dữ liệu kiểm toán.

## 3. Đặt ranh giới luồng và định danh để truy vết

### 3.1. Xác định đơn vị công việc

Trước khi ghi log, thống nhất độ hạt:

| Định danh | Đại diện cho | Dùng để |
|---|---|---|
| `pipeline_id` | Định nghĩa luồng ổn định, ví dụ `orders_daily`. | Nhóm lịch sử chạy và chủ sở hữu vận hành. |
| `run_id` | **Một lần thực thi cụ thể** của luồng. | Tra mọi sự kiện và thời gian của lần chạy. |
| `batch_id` | Một tập dữ liệu xử lý cùng nhau, có thể chạy lại. | Đối soát một phần dữ liệu và phục hồi. |
| `step_id` | Một bước như `extract`, `validate`, `transform`, `load`, `publish`. | Khoanh lỗi tại bước thực thi. |
| `correlation_id` | Mã xuyên suốt nhiều dịch vụ hoặc lời gọi có cùng mục đích. | Ghép log API, scheduler, warehouse và dashboard. |
| `source_version` / `source_cursor` | Phiên bản/điểm bắt đầu của dữ liệu nguồn. | Biết tập bản ghi nào đã đọc. |
| `dataset_version` | Phiên bản dữ liệu đích đã được kiểm tra/công bố. | Truy KPI ngược về lần nạp và trạng thái kiểm soát. |
| `rule_version` | Phiên bản quy tắc ánh xạ và kiểm tra. | Giải thích số liệu đổi do logic hay do nguồn. |

**Một lần chạy lại cần `run_id` mới** để tránh che mất lịch sử thất bại, nhưng có thể tham chiếu `parent_run_id` hoặc `retry_of_run_id` và dùng cùng `batch_id` nếu đó là cùng tập dữ liệu cần khôi phục. Với scheduler, có thể thêm `scheduled_for` để phân biệt kỳ dự kiến và thời điểm chạy thực tế.

### 3.2. Ghi sự kiện có cấu trúc, không chỉ một chuỗi văn bản

Ví dụ một log JSON **giả định**:

```json
{
  "timestamp_utc": "2026-11-03T00:15:04Z",
  "level": "ERROR",
  "event_type": "RECONCILIATION_FAILED",
  "pipeline_id": "orders_daily",
  "run_id": "R20261103-01",
  "batch_id": "B001",
  "step_id": "validate_target",
  "source_name": "orders_api",
  "target_name": "fact_order",
  "source_cursor_from": "2026-11-02T00:00:00Z",
  "source_cursor_to": "2026-11-03T00:00:00Z",
  "rule_version": "orders-net-v3",
  "expected_valid_rows": 4,
  "target_valid_rows": 3,
  "expected_amount_vnd": 2800000,
  "target_amount_vnd": 2500000,
  "error_code": "TARGET_COUNT_AND_SUM_MISMATCH",
  "dataset_version": "V17-CANDIDATE",
  "publish_allowed": false
}
```

Ví dụ này cho thấy **khi nào**, **ở đâu**, **lỗi nào**, **tác động dữ liệu** và **phiên bản nào bị chặn**. Trường `timestamp_utc` dùng UTC để tránh nhầm múi giờ; giao diện có thể đổi sang Asia/Ho_Chi_Minh. Cần thống nhất định dạng thời gian và đồng hồ hệ thống, nhất là khi truy vết qua nhiều dịch vụ.

Không đặt số điện thoại, email, địa chỉ, payload đơn hàng đầy đủ, mật khẩu hoặc API token vào log. Nếu phải truy vết một giao dịch, ưu tiên mã kỹ thuật được phép và chỉ lưu giá trị đủ để đối chiếu trong hệ thống kiểm soát truy cập. Định danh có thể vẫn là dữ liệu nhạy cảm khi liên kết được với cá nhân.

### 3.3. Chọn mức log

| Mức | Khi dùng | Ví dụ |
|---|---|---|
| `DEBUG` | Chi tiết chẩn đoán tạm thời, có kiểm soát và giới hạn thời gian. | Thông tin phân trang, trạng thái nội bộ không chứa bí mật. |
| `INFO` | Diễn biến bình thường của luồng. | Bắt đầu run, đọc 1.000 dòng, hoàn tất một batch. |
| `WARN` | Có bất thường nhưng có thể tiếp tục theo chính sách. | Năm bản ghi sai định dạng đã cách ly; tỷ lệ lỗi còn dưới ngưỡng cho phép. |
| `ERROR` | Một bước/batch không đạt hoặc phải can thiệp. | Không ghi được bảng đích; đối soát thất bại. |
| `CRITICAL` | Rủi ro nghiêm trọng ảnh hưởng rộng hoặc công bố số liệu sai. | Hệ thống đã phát báo cáo chưa đối soát cho nhiều bộ phận. |

Mức log là **quy ước vận hành**, không tự quyết định mức ưu tiên sự cố. Một lỗi nhỏ lặp hàng nghìn lần có thể gây tác động lớn; cần đánh giá theo **dữ liệu bị ảnh hưởng, hạn quyết định, phạm vi người dùng và khả năng khôi phục**.

## 4. Ghi log theo vòng đời một run ETL/ELT

Một luồng đơn giản có thể gồm:

```mermaid
flowchart LR
    A["STARTED"] --> B["EXTRACTED"]
    B --> C["VALIDATED"]
    C --> D["TRANSFORMED"]
    D --> E["LOADED_CANDIDATE"]
    E --> F{"Đối soát đạt?"}
    F -- "Có" --> G["PUBLISHED"]
    F -- "Không" --> H["QUARANTINED / FAILED"]
    H --> I["Sửa lỗi & chạy lại an toàn"]
    I --> B
```

Nhóm trạng thái triển khai cụ thể có thể khác nhau; **không coi `LOADED` đồng nghĩa `PUBLISHED`**. Một batch đã ghi vào vùng chờ chưa đủ điều kiện trở thành dữ liệu cung cấp cho dashboard.

Với mỗi bước, log tối thiểu:

1. **Bắt đầu:** `run_id`, `step_id`, `started_at`, tham số kỳ/cửa hàng, mã nguồn và phiên bản quy tắc.
2. **Nguồn đọc:** danh sách nguồn, mốc `as_of`, cursor/checkpoint trước chạy, số trang, tổng dòng đã nhận, dấu vết phiên bản tệp nếu có.
3. **Kiểm tra:** số dòng hợp lệ, trùng, bị loại, bị cách ly; mã quy tắc kiểm tra và số lượng vi phạm.
4. **Chuyển đổi:** mã quy tắc, số dòng trước/sau, loại biến đổi hợp lệ, tổng kiểm soát trước/sau có điều chỉnh giải thích.
5. **Ghi đích:** đối tượng đích, số dòng insert/update/delete, lượng ghi nhận thực tế, transaction/batch commit, lỗi ghi.
6. **Đối soát và công bố:** kết quả PASS/FAIL, `dataset_version`, ai hoặc tác vụ nào chấp thuận công bố, thời điểm bảng/báo cáo sẵn sàng.
7. **Kết thúc:** trạng thái cuối, tổng thời gian, cảnh báo, mã sự cố liên quan và checkpoint cuối **đã commit**.

### 4.1. Quy tắc trạng thái run rõ ràng

Nên định nghĩa các trạng thái kết thúc và hành vi:

| Trạng thái | Ý nghĩa | Có được công bố? |
|---|---|---|
| `SUCCEEDED` | Job hoàn tất kỹ thuật và tất cả kiểm tra bắt buộc đạt. | Có, nếu điều kiện chốt dữ liệu và quyền công bố cũng đạt. |
| `SUCCEEDED_WITH_WARNINGS` | Hoàn tất nhưng có ngoại lệ được phép theo chính sách rõ ràng. | Chỉ khi kiểm tra chất lượng và quy tắc nghiệp vụ cho phép. |
| `PARTIAL` | Chỉ xử lý một phần của kỳ/tập dữ liệu dự kiến. | Mặc định không công bố như dữ liệu đủ kỳ. |
| `FAILED` | Bước quan trọng không hoàn tất; cần xử lý. | Không. |
| `CANCELLED` | Người vận hành hoặc hệ thống chủ động dừng. | Không suy diễn là hoàn chỉnh. |
| `PUBLISHED` | Phiên bản dữ liệu qua kiểm tra và được đưa cho người dùng. | Trạng thái công bố cần gắn riêng với phiên bản dữ liệu. |

Trạng thái ở cấp **run** và ở cấp **dataset** không hoàn toàn giống nhau: một run thất bại không nên làm mất phiên bản đã công bố trước đó. Dashboard có thể tiếp tục dùng dữ liệu cũ nếu được phép, nhưng phải hiển thị **thời điểm cập nhật cuối** và trạng thái trễ so với hạn.

## 5. Lưu dấu kiểm soát: chứng minh “đủ và đúng”

### 5.1. Những control totals cần ghi

Đối với dữ liệu giao dịch dùng tính KPI, không chỉ đếm số dòng. Nên chọn các dấu kiểm soát phù hợp:

| Dấu kiểm soát | Định nghĩa | Có thể phát hiện |
|---|---|---|
| **Row count** | Số dòng nhận, hợp lệ, trùng, lỗi và ghi đích. | Mất dòng hoặc nhân dòng khi nạp/join. |
| **Distinct business keys** | Số mã đơn/giao dịch duy nhất theo độ hạt đã định nghĩa. | Trùng khóa, thiếu khóa, nhiều dòng không mong muốn. |
| **Sum of additive amount** | Tổng tiền/số lượng trên đúng tập bản ghi, cùng đơn vị và quy tắc dấu. | Bỏ sót, ghi lặp hoặc thay đổi giá trị. |
| **Min/max event time** | Mốc thời gian nhỏ/lớn nhất trong batch hợp lệ. | Cắt thiếu một phần khoảng ngày hoặc sai múi giờ. |
| **Partition coverage** | Số phân vùng/ngày/cửa hàng phải có so với thực nhận. | Thiếu một cửa hàng hoặc một ngày dù tổng dòng có vẻ hợp lý. |
| **Schema/version fingerprint** | Phiên bản cấu trúc và quy tắc giải mã. | Thêm/xóa/đổi kiểu cột ảnh hưởng phép tính. |
| **File checksum/ETag** | Dấu nhận biết nội dung tệp nguồn nếu hỗ trợ. | Tệp bị thay, tải trùng hoặc nạp nhầm phiên bản; không tự chứng minh đúng nghiệp vụ. |
| **Business-rule pass rate** | Tỷ lệ bản ghi đạt các quy tắc đã duyệt. | Dữ liệu đầu vào không hợp lệ hoặc thiếu điều kiện tính KPI. |

Các tổng kiểm soát phải được tính trên **cùng tập hợp và cùng thời điểm**. Ví dụ, đối chiếu tổng giá trị của tất cả đơn tạo với tổng của các đơn đã giao là sai mục đích nếu không có cầu nối giải thích đơn chưa giao, hủy và hoàn tiền.

### 5.2. Phương trình cân đối số dòng

Với một batch giả định mà **mỗi dòng đầu vào được phân loại đúng một lần**, có thể dùng:

```text
received_rows = unique_valid_rows + duplicate_rows + rejected_rows
expected_target_rows = unique_valid_rows
missing_target_rows = expected_target_rows - actual_target_rows
```

Điều kiện trên chỉ đúng khi mỗi dòng hợp lệ ánh xạ **một-một** sang một dòng đích và `actual_target_rows` được đo cho **đúng batch/đúng khóa**, không lẫn dữ liệu đã tồn tại. Nếu luồng **gộp nhiều dòng thành một**, tách một dòng thành nhiều dòng hoặc cập nhật bản ghi cũ, phải viết một phương trình riêng theo **số khóa đầu ra được kỳ vọng**, không ép số dòng trước/sau bằng nhau.

Đối với số tiền:

```text
expected_target_amount = sum(amount của unique_valid_rows)
amount_difference = actual_target_amount - expected_target_amount
```

Phương trình trên giả định **không có biến đổi làm thay đổi tiền**. Nếu quy tắc kinh doanh trừ giảm giá, hoàn tiền hoặc quy đổi tiền tệ, cần có **bảng cầu nối có giải thích các khoản điều chỉnh**, rồi mới so số đích. Một khoản chênh lệch bằng 0 cũng chưa chứng minh không mất dòng: hai sai lệch trái dấu có thể triệt tiêu nhau, do đó phải kết hợp **số khóa, tổng tiền và kiểm tra mẫu bản ghi**.

### 5.3. Ví dụ đối soát một batch nạp đơn

Giả sử nguồn gửi sáu dòng giao dịch trong batch `B001`, cùng một kỳ báo cáo và đều dùng VND:

| Dòng nguồn | Khóa đơn | Giá trị (VND) | Trạng thái kiểm tra |
|---:|---|---:|---|
| 1 | `DH01` | 1.200.000 | Hợp lệ |
| 2 | `DH02` | 800.000 | Hợp lệ |
| 3 | `DH02` | 800.000 | Trùng chính dòng 2; bỏ trùng theo quy tắc đã duyệt |
| 4 | `DH03` | 500.000 | Hợp lệ |
| 5 | `DH04` | 300.000 | Hợp lệ |
| 6 | `DH05` | Thiếu | Lỗi trường tiền bắt buộc; cách ly |

Giả định khóa đơn là duy nhất theo batch và không có phiên bản cập nhật hợp lệ khác. Kết quả kiểm tra:

```text
Nhận từ nguồn:             6 dòng
Trùng và loại có bằng chứng: 1 dòng
Không hợp lệ, cách ly:      1 dòng
Hợp lệ duy nhất:            4 dòng
Tổng tiền hợp lệ dự kiến:   1.200.000 + 800.000 + 500.000 + 300.000
                          = 2.800.000 VND
```

Sau khi ghi vào bảng đích, nhóm BI phát hiện chỉ có `DH01`, `DH02` và `DH03`. Như vậy:

| Đối soát sau load | Kỳ vọng | Thực tế | Kết luận |
|---|---:|---:|---|
| Số khóa giao dịch hợp lệ | 4 | 3 | **Thiếu 1 khóa** |
| Tổng tiền trên các khóa hợp lệ | 2.800.000 | 2.500.000 | **Thiếu 300.000 VND** |
| Khóa thiếu | Không có | `DH04` | Cần tìm lỗi tại bước ghi/commit |
| Đủ điều kiện xuất bản | PASS | FAIL | **Không công bố batch** |

**Sáu dòng vào không được kỳ vọng thành sáu dòng đích** vì một dòng trùng và một dòng lỗi đã được phân loại rõ. Nhưng bốn dòng hợp lệ **phải** có mặt trong đích theo quy tắc một-một. Kết quả `3` dòng và tổng `2.500.000` chứng minh batch hiện tại chưa đạt.

Nhóm xử lý cần giữ lại các số đếm/tổng kiểm soát, danh sách khóa bị bỏ sót, trạng thái xử lý và thông tin về bước ghi. Sau khi sửa lỗi và chạy lại **idempotent**, phải đối soát lại đủ bốn khóa và tổng 2.800.000 VND trước khi công bố. Bản ghi `DH05` vẫn nằm trong vùng cách ly, không tự biến mất khỏi thống kê; có quy trình sửa và nạp bổ sung nếu dữ liệu nguồn được xác nhận lại.

### 5.4. Phân biệt các loại dòng được loại hoặc cách ly

- **Duplicate**: bản ghi thực sự lặp theo **khóa + phiên bản hoặc dấu nhận dạng sự kiện** đã thống nhất; không loại chỉ vì cùng mã đơn nếu đó là nhiều cập nhật trạng thái hợp lệ.
- **Rejected/quarantined**: bản ghi không đạt quy tắc bắt buộc; giữ mã lỗi, khóa tham chiếu, thời điểm, người xử lý và hành động cần làm.
- **Filtered by design**: bản ghi bị loại do **điều kiện nghiệp vụ đã duyệt**, ví dụ đơn thử nghiệm; không được gộp với lỗi chất lượng.
- **Late-arriving**: dữ liệu đến sau mốc chốt; cần có quy tắc xử lý và có thể thay đổi báo cáo lịch sử khi được phép.

Định nghĩa rõ giúp tránh báo “100% thành công” chỉ vì mọi dòng không hợp lệ đã bị loại âm thầm.

## 6. Lưu bảng điều khiển thực thi và bảng kết quả kiểm tra

Một thiết kế logic đơn giản có thể dùng ba nhóm dữ liệu (tên cột mang tính minh họa):

| Nhóm bảng | Trường cốt lõi | Vai trò |
|---|---|---|
| `pipeline_run` | `run_id`, `pipeline_id`, `scheduled_for`, `started_at`, `ended_at`, `status`, `retry_of_run_id`, `rule_version` | Một dòng cho mỗi lần chạy, có trạng thái và thời gian. |
| `pipeline_step_result` | `run_id`, `batch_id`, `step_id`, `rows_in`, `rows_out`, `valid_count`, `duplicate_count`, `rejected_count`, `error_code` | Kết quả từng bước và các số đếm giải thích. |
| `dataset_control_result` | `dataset_version`, `run_id`, `batch_id`, `check_id`, `expected_value`, `actual_value`, `unit`, `result`, `checked_at` | Bằng chứng các kiểm tra trước khi công bố. |

**Audit trail** thay đổi cấu hình, quyền, phiên bản dữ liệu và phê duyệt công bố có thể nằm trong một kho lưu riêng, có quyền sửa/xóa chặt hơn. Không dùng một bảng log có thể sửa tùy ý làm bằng chứng kiểm toán duy nhất.

### 6.1. Ví dụ truy vấn tìm batch chưa đủ điều kiện

Ví dụ SQL minh họa cho bảng kết quả kiểm tra đã ghi theo **một dòng cho mỗi check**:

```sql
SELECT
    run_id,
    batch_id,
    dataset_version,
    check_id,
    expected_value,
    actual_value,
    unit,
    checked_at
FROM dataset_control_result
WHERE result = 'FAIL'
ORDER BY checked_at DESC;
```

Kết quả giúp người vận hành xác định **kiểm tra nào thất bại**, thay vì phải đọc hàng nghìn dòng log văn bản. Trong hệ thống thật cần dùng phân quyền phù hợp và chỉ chọn các trường không làm lộ thông tin nhạy cảm. Nếu giá trị kiểm soát là số tiền, `unit` và kỳ tính phải rõ; nếu kiểm tra là tập khóa thiếu, thông tin khóa nên được lưu ở kho đối soát được cấp quyền thay vì nhồi toàn bộ vào thông báo lỗi.

### 6.2. Lưu metadata phiên bản dữ liệu đã công bố

Mỗi phiên bản bảng/partition phục vụ báo cáo nên truy vết được:

```text
dataset_version
source_system + source_version/as_of
pipeline_id + run_id + batch_id
rule_version + schema_version
control_status + control_checked_at
published_at + published_by/approved_job
freshness_status + last_successful_refresh
```

Với dashboard, nên hiển thị **dữ liệu được cập nhật lúc nào** và **đang đủ kỳ hay chậm**. Người xem Excel xuất lúc 07:30 cũng cần biết nguồn, kỳ, phiên bản và mốc chốt, để không đem số tạm đi so với dashboard phiên bản khác.

## 7. Phân loại lỗi và quyết định xử lý

Không phải mọi lỗi đều nên retry. Cần phân biệt lỗi tạm thời, lỗi dữ liệu, lỗi logic, lỗi quyền và lỗi vận hành:

| Lớp lỗi | Dấu hiệu | Cách xử lý đề xuất |
|---|---|---|
| **Kết nối tạm thời** | Timeout, mất mạng, lỗi `5xx` nhất thời | Retry có giới hạn với backoff; giữ checkpoint hợp lệ. |
| **Hạn mức** | `429 Too Many Requests` | Tôn trọng `Retry-After`, giảm tốc độ và điều phối quota; không dùng tài khoản khác để vượt giới hạn. |
| **Xác thực/phân quyền** | `401`, `403`, token hết hạn, scope bị thu hồi | Dừng hoặc xử lý theo cơ chế làm mới token được cấp phép; báo chủ quyền, không retry vô hạn. |
| **Sai cấu trúc nguồn** | Thiếu cột, đổi kiểu, đổi tên trường | Dừng bước phụ thuộc, cách ly batch; đánh giá thay đổi schema và mapping. |
| **Dữ liệu nghiệp vụ sai** | Thiếu mã đơn, số tiền không hợp lệ, ngày bất thường | Cách ly dòng, ghi mã quy tắc, giới hạn mức lỗi được chấp thuận; không tự sửa giá trị không có căn cứ. |
| **Trùng/lặp sự kiện** | Gửi lại trang, job chạy lại, nhiều sự kiện giống nhau | Áp dụng khóa idempotency và chính sách dedup có phiên bản; không loại cập nhật hợp lệ. |
| **Ghi đích một phần** | Transaction lỗi sau khi ghi vài dòng | Rollback nếu có giao dịch toàn vẹn; nếu không, phục hồi/upsert idempotent rồi đối soát lại. |
| **Sai quy tắc/logic** | Tổng tiền khác do mapping, join nhân dòng, đổi dấu hoàn tiền | Dừng công bố, sửa quy tắc, kiểm thử lại, đánh giá ảnh hưởng phiên bản đã phát hành. |
| **Dữ liệu đến trễ** | Nguồn chưa phát hành đủ kỳ | Hiển thị “chưa đủ dữ liệu”, lên lịch đọc bù và quản lý số liệu chốt lại. |
| **Báo cáo không cập nhật** | BI dataset refresh lỗi, extract chưa sẵn sàng | Theo dõi tầng báo cáo riêng; thông báo độ mới và phiên bản cuối thành công. |

**Retry chỉ an toàn khi bước có thể thực hiện lặp mà không làm sai dữ liệu hoặc gây tác dụng phụ ngoài ý muốn**. Với một thao tác ghi giao dịch hoặc phát thông báo bên ngoài, phải có cơ chế chống lặp/phê duyệt phù hợp; không tự chạy lại hàng loạt chỉ vì lỗi mạng.

## 8. Checkpoint, watermark và chạy lại an toàn

### 8.1. Phân biệt checkpoint với dấu thời gian đã thấy

- **Watermark** thường cho biết mốc thời gian hoặc khóa nguồn đã xử lý, ví dụ `updated_at` lớn nhất của tập **đã commit hợp lệ**.
- **Checkpoint** chứa trạng thái cần thiết để tiếp tục sau ngắt quãng, có thể gồm watermark, cursor phân trang, phiên bản nguồn, partition hoặc batch đã xác nhận.
- **Idempotency** nghĩa là chạy lại cùng input và cùng quy tắc không tạo ra kết quả nhân bản hoặc khác ngoài ý muốn.

Không cập nhật checkpoint **ngay sau khi đọc API** nếu dữ liệu chưa được ghi đích và kiểm chứng. Nếu bước ghi thất bại nhưng checkpoint đã tăng, lần chạy tiếp theo có thể bỏ qua những dòng chưa lưu.

### 8.2. Mẫu quy trình idempotent

```text
1. Đọc checkpoint C đã commit của pipeline.
2. Lấy dữ liệu từ mốc C với khoảng nhìn lại phù hợp quy tắc nguồn.
3. Gắn source_key + source_version hoặc event_id để phát hiện dữ liệu lặp.
4. Kiểm tra schema, quy tắc nghiệp vụ; đưa bản ghi lỗi vào vùng cách ly.
5. Ghi hợp lệ vào vùng chờ theo khóa idempotent (upsert/merge nếu phù hợp).
6. Kiểm tra row count, distinct keys, tổng tiền và phạm vi partition.
7. Nếu PASS: commit/publish phiên bản dữ liệu và checkpoint nhất quán.
8. Nếu FAIL: giữ phiên bản công bố trước, không đẩy checkpoint,
   lưu log/sự cố và xử lý để chạy lại.
```

Nếu kho dữ liệu hỗ trợ transaction đủ mạnh, có thể dùng **commit nguyên tử** cho dữ liệu và dấu tiến độ. Nếu không thể commit cùng giao dịch, cần một **giao thức phục hồi rõ ràng** và phép ghi idempotent. Đây là nguyên tắc thiết kế, không có nghĩa mọi công cụ BI đều tự cung cấp tính nguyên tử.

### 8.3. Dữ liệu đến muộn và bản ghi cập nhật lại

Giả sử lần chạy lúc 07:00 đã nhận tất cả sự kiện với `updated_at` đến 06:55. Một bản ghi nghiệp vụ phát sinh lúc 06:30 nhưng đến API lúc 07:10 có thể **không còn nằm trong kết quả** nếu API chỉ lọc theo thời gian sự kiện. Vì vậy cần biết nguồn cung cấp:

1. **`event_time`** – khi sự kiện kinh doanh xảy ra;
2. **`updated_at` / thời điểm nguồn ghi nhận thay đổi** – khi nguồn cập nhật bản ghi;
3. **cursor hoặc change log ổn định** – để biết những thay đổi cần tải tiếp.

Có thể dùng **khoảng nhìn lại (lookback window)** và upsert để bắt dữ liệu đến muộn, nhưng độ dài lookback phải dựa trên phân phối trễ thực tế và giới hạn nguồn. Nếu hệ thống nguồn có CDC hoặc cursor đảm bảo không mất thay đổi, nên ưu tiên cơ chế được hỗ trợ. Khi lịch sử bị cập nhật lại, phải thống nhất có **tính lại KPI kỳ cũ** và ghi phiên bản điều chỉnh hay không.

### 8.4. Quản lý vùng cách ly (quarantine/dead-letter)

Bản ghi lỗi được cách ly cần ít nhất: **mã nguồn, khóa tham chiếu, `run_id`, `batch_id`, `rule_id`, mã lỗi, thời gian phát hiện, trạng thái xử lý và số lần thử**. Dữ liệu gốc chỉ được giữ trong vùng được cấp quyền, có thời hạn lưu/xóa phù hợp; log chính không chứa payload nhạy cảm.

Một dòng cách ly có thể chuyển qua `NEW` → `UNDER_REVIEW` → `CORRECTED` → `REPROCESSED` hoặc `REJECTED_BY_POLICY`. Việc sửa phải có bằng chứng, ai thực hiện và phiên bản đã nạp bù. Không cho bản ghi “biến mất” khỏi báo cáo chất lượng chỉ vì đã xóa thủ công.

## 9. Thiết kế cảnh báo cho người vận hành và người dùng BI

### 9.1. Khi nào phải phát cảnh báo?

Không nên gửi email mỗi lần có `WARN`. Nên đặt mức ưu tiên theo **mức tác động tới quyết định**, tần suất và khả năng phục hồi. Ví dụ phân loại minh họa:

| Ưu tiên | Tình huống | Hướng xử lý |
|---|---|---|
| **P0 – Khẩn cấp** | Số liệu chưa qua đối soát đã công bố cho quyết định quan trọng trên diện rộng. | Dừng/chặn sử dụng phiên bản lỗi, thông báo người chịu trách nhiệm, phục hồi phiên bản hợp lệ. |
| **P1 – Cao** | Không có dữ liệu hợp lệ trước hạn họp 08:00; KPI trọng yếu bị ảnh hưởng. | Phản hồi ngay theo lịch trực, hiển thị dữ liệu trễ và dự kiến phương án khôi phục. |
| **P2 – Trung bình** | Một partition hoặc vài dòng bị cách ly dưới ngưỡng được phê duyệt nhưng cần xử lý. | Tạo ticket, theo dõi tỷ lệ lỗi và mốc hoàn tất; không để tồn đọng vượt ngưỡng. |
| **P3 – Thấp** | Một lần retry tự phục hồi, không ảnh hưởng dữ liệu công bố hoặc hạn quyết định. | Ghi nhận và xem xu hướng; chưa cần đánh thức người trực. |

Mức trên chỉ là **ví dụ**, không phải chuẩn bắt buộc. Một doanh nghiệp cần định nghĩa ngưỡng theo **SLA/SLO, chủ quyết định, lịch làm việc và quy trình ứng cứu** của mình.

### 9.2. Cảnh báo hữu ích phải hành động được

Một thông báo tốt nên có:

```text
Mức ưu tiên: P1
Luồng: orders_daily
Run: R20261103-01 / Batch: B001
Kỳ dữ liệu: 2026-11-02, múi giờ báo cáo Asia/Ho_Chi_Minh
Phát hiện: count FAIL (4 expected, 3 actual);
           amount FAIL (2.800.000 expected, 2.500.000 actual VND)
Ảnh hưởng: Bản mới chưa công bố; dashboard đang dùng phiên bản V16
Người xử lý: Nhóm vận hành dữ liệu / chủ KPI doanh thu
Bước tiếp theo: Kiểm tra load DH04, chạy lại idempotent, đối soát trước publish
Tài liệu: runbook, log run, bảng kết quả kiểm tra có kiểm soát quyền
```

Thông báo này tránh phơi payload giao dịch, nhưng đủ thông tin để người trực tra cứu bằng quyền thích hợp. Cần **khử lặp thông báo**, gom các lỗi cùng nguyên nhân, có thời điểm chuyển cấp nếu chưa xử lý và ghi nhận người đã nhận/trạng thái ticket.

### 9.3. Theo dõi hai loại SLA khác nhau

**SLA kỹ thuật** có thể ghi thời gian chạy, tỷ lệ job thành công và độ trễ truyền dữ liệu. **SLA phục vụ quyết định** phải trả lời: lúc người dùng cần báo cáo, dữ liệu **đủ kỳ, đúng phiên bản và đã kiểm soát** chưa? Job kết thúc sớm không có giá trị nếu nguồn chậm chốt hoặc bảng đích thiếu dòng.

Dashboard theo dõi vận hành nên có:

- **Freshness:** thời điểm nguồn cập nhật và thời điểm dữ liệu đã sẵn sàng.
- **Completeness:** tỷ lệ batch/partition đúng kỳ đã đủ và qua kiểm tra.
- **Failure/retry rate:** số run thất bại, số lần tự hồi phục và lỗi lặp.
- **Quarantine backlog:** số dòng lỗi chưa xử lý và thời gian tồn đọng.
- **Reconciliation pass rate:** tỷ lệ kiểm tra bắt buộc đạt ở kỳ báo cáo.
- **Time to detect/restore:** thời gian phát hiện và phục hồi dịch vụ dữ liệu đáng tin cậy.

Đây có thể trở thành **KPI vận hành dữ liệu** của nhóm BI; không nên dùng chúng thay thế KPI kết quả kinh doanh.

## 10. Xử lý sự cố khi báo cáo đã bị ảnh hưởng

### 10.1. Quy trình phản ứng

1. **Xác nhận tác động:** nguồn/bảng nào, kỳ nào, chỉ số nào, dashboard/Excel nào và người dùng nào đã nhận dữ liệu.
2. **Bảo vệ dữ liệu đúng:** ngừng công bố phiên bản lỗi; giữ hoặc phục hồi **phiên bản đã kiểm soát cuối cùng** nếu có thể, đồng thời ghi rõ mức độ trễ.
3. **Lưu bằng chứng:** `run_id`, phiên bản, control totals, log lỗi, danh sách khóa/partition ảnh hưởng được bảo vệ, thay đổi gần nhất và thời gian.
4. **Khoanh vùng nguyên nhân:** nguồn, phân trang, mapping, phân quyền, quota, transaction, cập nhật trễ hay lớp báo cáo.
5. **Khôi phục có kiểm chứng:** sửa lỗi, chạy lại với idempotency, đối soát và kiểm tra dashboard dùng đúng phiên bản.
6. **Thông tin cho người dùng bị ảnh hưởng:** số liệu nào cần thay thế, giai đoạn ảnh hưởng và cách xác minh bản sửa.
7. **Rút kinh nghiệm:** tìm nguyên nhân gốc và bổ sung kiểm soát để lỗi không lặp lại.

Nếu số sai đã được sử dụng trong quyết định, khắc phục kỹ thuật **chưa đủ**: chủ báo cáo/chủ quyết định phải được thông tin để đánh giá có cần rà soát quyết định hoặc bản tổng hợp đã gửi không. Không chỉ đánh dấu ticket `RESOLVED` vì pipeline đã chạy xanh.

### 10.2. Mẫu bản ghi sự cố

```text
Incident ID:
Phát hiện lúc / kênh phát hiện:
Mức ưu tiên và người trực:
Pipeline/run/batch/dataset_version:
Kỳ dữ liệu, nguồn, dashboard/Excel bị ảnh hưởng:
Triệu chứng và control totals expected/actual:
Thời điểm bắt đầu và kết thúc ảnh hưởng:
Người dùng/quyết định có thể bị ảnh hưởng:
Hành động tức thời (chặn công bố/rollback/thông báo):
Nguyên nhân gốc đã xác minh và bằng chứng:
Cách sửa, thông tin chạy lại và kết quả đối soát:
Phiên bản dữ liệu sau phục hồi, thời điểm công bố:
Các thay đổi phòng ngừa, người thực hiện, thời hạn:
Người xác nhận hoàn tất và thời điểm xác nhận:
```

Những nội dung chưa xác minh cần ghi **giả thuyết** thay vì kết luận. Ví dụ “thiếu `DH04` trong đích” là hiện tượng; “transaction rollback do lock” chỉ là nguyên nhân khi có log và bằng chứng tương ứng.

## 11. Tính toàn vẹn, quyền truy cập và thời hạn lưu log

Log và audit trail có thể chứa dữ liệu nhạy cảm về cấu trúc hệ thống, nhân sự và hoạt động kinh doanh. Chúng cần được quản trị như một nguồn dữ liệu:

| Chủ đề | Thực hành phù hợp |
|---|---|
| **Tối thiểu hóa dữ liệu log** | Ghi mã kỹ thuật, số lượng, mã lỗi, hash/fingerprint cần thiết; tránh payload đầy đủ và bí mật. |
| **Phân quyền** | Người vận hành chỉ xem log cần thiết; truy cập audit trail thay đổi quyền/cấu hình được giới hạn hơn. |
| **Toàn vẹn** | Hạn chế sửa/xóa nhật ký, dùng cơ chế append-only hoặc kho lưu có chính sách bất biến phù hợp; ghi dấu khi có thao tác chỉnh sửa hợp lệ. |
| **Đồng bộ thời gian** | Dùng timestamp rõ múi giờ, đồng hồ đồng bộ và định dạng thống nhất để xâu chuỗi sự kiện. |
| **Thời hạn lưu** | Định nghĩa retention cho execution log, audit trail, dữ liệu cách ly và bản sao nguồn theo nhu cầu vận hành và chính sách tổ chức. |
| **Bảo vệ khi lưu/chuyển** | Mã hóa và cơ chế truy cập phù hợp với môi trường; không để log có khóa bí mật lọt vào hệ giám sát công khai. |
| **Sao lưu và truy xuất sự cố** | Có khả năng khôi phục bằng chứng cần thiết khi hệ thống chính lỗi; định kỳ thử truy xuất trong phạm vi được phép. |
| **Chi phí và số lượng** | Kiểm soát mức `DEBUG`, lấy mẫu nơi phù hợp, phân tầng thời hạn lưu; không đánh đổi mất bằng chứng bắt buộc. |

**Audit trail cần đáng tin cậy**, nhưng không nên hứa “không thể thay đổi” chỉ vì bảng chỉ có cột `created_at`. Tính bất biến phụ thuộc quyền, nền tảng lưu trữ và cơ chế kiểm soát. Quyền xóa khi hết hạn hoặc theo nghĩa vụ hợp lệ vẫn phải được thiết kế theo chính sách áp dụng.

## 12. Các lỗi thiết kế thường gặp

| Sai lầm | Tác động | Cách khắc phục |
|---|---|---|
| Chỉ ghi “job success” | Không biết mất dòng, sai tổng hoặc kỳ nào được xử lý. | Ghi run/step, input/output, control totals và phiên bản dữ liệu. |
| Lưu payload gốc vào mọi dòng log | Tăng rủi ro rò rỉ dữ liệu và chi phí. | Chỉ ghi metadata, khóa kỹ thuật cần thiết và tham chiếu đến vùng dữ liệu được bảo vệ. |
| Retry vô hạn mọi lỗi | Tạo tải không kiểm soát, che lỗi quyền/schema. | Phân loại lỗi, giới hạn retry/backoff, dừng khi không thể tự hồi phục. |
| Dời watermark ngay sau extract | Có thể bỏ mất dữ liệu khi load thất bại. | Chỉ cập nhật checkpoint cho tập dữ liệu đã commit và đối soát đạt. |
| Chạy lại bằng insert không có khóa | Nhân đôi dữ liệu và doanh thu. | Upsert/merge với khóa idempotency đúng ngữ nghĩa, rồi đối soát. |
| Xóa dòng lỗi để “đủ KPI kỹ thuật” | Báo cáo có vẻ thành công nhưng thiếu dữ liệu. | Cách ly, báo số dòng lỗi, trạng thái xử lý và giới hạn được phê duyệt. |
| Kiểm tra duy nhất số dòng | Lọc sai/hoán đổi giá trị có thể vẫn giữ số dòng. | Kiểm tra khóa duy nhất, tổng tiền, mốc thời gian, cấu phần và ngoại lệ. |
| Cộng số tiền trước/sau phép biến đổi khác nhau | Báo lỗi giả hoặc bỏ qua điều chỉnh thật. | Dùng cầu nối có chứng minh các khoản tăng/giảm theo quy tắc nghiệp vụ. |
| Run kỹ thuật xanh là tự động publish | Dữ liệu sai có thể xuất hiện trên dashboard. | Tách bước kiểm tra, chấp thuận và phát hành phiên bản đích. |
| Không cho người dùng biết dữ liệu chậm | Quyết định dựa trên kỳ không hoàn chỉnh. | Công bố dữ liệu chốt cuối, freshness và trạng thái kiểm soát. |
| Log không có `run_id`/`batch_id` | Không truy ngược được lỗi từ dashboard. | Quy định định danh xuyên suốt và liên kết dataset_version. |
| Không lưu phiên bản công thức | Số quá khứ thay đổi khó giải thích. | Ghi rule version, phiên bản dữ liệu và lịch sử thay đổi. |

## 13. Bài tập vận dụng: một batch nạp bán hàng chưa hoàn chỉnh

**Tình huống độc lập.** Một cửa hàng gửi batch `B2026-W44` gồm **540 dòng** dữ liệu bán hàng trong tuần. Quy tắc phân loại đã phê duyệt cho biết:

- **15 dòng** là bản ghi gửi trùng theo khóa và phiên bản nguồn; được phép loại trùng.
- **10 dòng** thiếu mã giao dịch hoặc giá trị bắt buộc; phải cách ly, chưa đủ căn cứ tính tiền.
- Các dòng còn lại hợp lệ và mỗi dòng hợp lệ phải ánh xạ **một-một** sang một dòng đích.
- Tổng tiền trên **tập hợp lệ duy nhất** ở nguồn là **75.300.000 VND**.
- Sau khi chạy job, bảng đích chỉ có **510 khóa hợp lệ của batch**, tổng **74.100.000 VND**.
- Trong lúc chạy, một số lời gọi API đã trả về `429 Too Many Requests`, nhưng scheduler cuối cùng lại đánh dấu run là `SUCCEEDED`.

**Yêu cầu thực hiện:**

1. Tính số dòng hợp lệ phải có trong đích, số dòng thiếu và chênh lệch tổng tiền.
2. Đề xuất ít nhất sáu trường log/control cần xem để xác định lỗi xảy ra ở `extract`, `transform` hay `load`.
3. Đánh giá có được `publish` batch không; giải thích vì sao một trạng thái `SUCCEEDED` đơn thuần chưa đủ.
4. Viết trình tự xử lý `429` và cách khôi phục với checkpoint/idempotency sao cho không nhân đôi đơn hàng.
5. Chỉ rõ một lỗi cần báo cho chủ dashboard và hai hành động kiểm soát giúp tránh lặp lại.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Số dòng hợp lệ = `540 - 15 - 10 = 515`. Đích có 510, nên **thiếu 5 khóa**. Chênh lệch tiền = `74.100.000 - 75.300.000 = -1.200.000 VND`, tức thiếu 1.200.000 VND so với tập hợp lệ đã tính ở nguồn.
2. Cần xem `pipeline_id`, `run_id`, `batch_id`, `step_id`, mốc thời gian/cursor, số trang/response status, `rows_in/out`, `duplicate_count`, `rejected_count`, `expected/actual_target_keys`, tổng tiền, `rule_version`, trạng thái commit/checkpoint. Tìm **danh sách năm khóa thiếu** để khoanh vùng. `429` là dấu hiệu cần điều tra, chưa tự chứng minh đúng nguyên nhân thiếu dữ liệu.
3. **Không publish** vì hai phép đối soát bắt buộc đều FAIL. Giữ phiên bản đã công bố cuối cùng và gắn trạng thái trễ nếu cần. Run kỹ thuật `SUCCEEDED` phải được xem là sai/thiếu điều kiện trạng thái hoặc kiểm tra công bố chưa được tích hợp.
4. Dùng rate limiter, tôn trọng `Retry-After`, retry có giới hạn/backoff; nếu vượt giới hạn thì giữ checkpoint đã commit, không giả vờ trang lỗi đã nhận. Nạp lại khoảng thiếu hoặc batch theo khóa idempotent, loại trùng theo quy tắc đã duyệt, đối soát đủ 515 khóa và 75.300.000 VND trước khi commit/publish.
5. Báo chủ dashboard rằng dữ liệu kỳ này **chưa đủ và không được dùng như bản chốt**; ghi mốc cập nhật cuối. Phòng ngừa bằng (i) bắt buộc kiểm tra count/key/amount trước publish, (ii) cảnh báo `429` cùng cơ chế checkpoint/retry và thử kịch bản thiếu trang.

</details>

## 14. Checklist trước khi đưa luồng vào vận hành

- [ ] Có định danh `pipeline_id`, `run_id`, `batch_id`, `step_id` và phiên bản nguồn/quy tắc/đích.
- [ ] Log ghi mốc bắt đầu, kết thúc, trạng thái từng bước, lỗi phân loại và thời gian xử lý.
- [ ] Không ghi bí mật, dữ liệu cá nhân không cần thiết hoặc payload đầy đủ vào log vận hành.
- [ ] Có kiểm tra schema, khử trùng, cách ly bản ghi sai và cách xử lý dữ liệu đến muộn.
- [ ] Có công thức đối soát đầu vào → hợp lệ → đích theo đúng độ hạt, với count, khóa và tổng giá trị phù hợp.
- [ ] Có checkpoint chỉ tiến sau commit/đối soát thành công; chạy lại không nhân dòng hay ghi đè sai.
- [ ] Có retry/backoff phù hợp lỗi tạm thời và dừng với lỗi không thể tự khôi phục.
- [ ] Phân biệt trạng thái chạy xong với trạng thái **dữ liệu đã kiểm tra và được công bố**.
- [ ] Có dashboard giám sát freshness, completeness, run failure, quarantine và SLA phục vụ quyết định.
- [ ] Có runbook, người trực, cơ chế cảnh báo/chuyển cấp và thông báo cho người sử dụng số liệu.
- [ ] Có audit trail thay đổi định nghĩa, quyền, dữ liệu công bố cùng retention và quyền truy cập phù hợp.
- [ ] Đã thử nghiệm lỗi trang API, cập nhật trễ, crash sau ghi một phần và chạy lại an toàn bằng dữ liệu mẫu.

**Ghi nhớ:** Ghi log cho biết **điều gì đã xảy ra**, dấu kiểm soát cho biết **dữ liệu có đủ điều kiện tin cậy hay không**, còn quản lý lỗi và checkpoint giúp **khôi phục mà không làm sai thêm số liệu**. Một luồng tích hợp BI chỉ hoàn tất trách nhiệm khi báo cáo dùng được phiên bản dữ liệu đã kiểm tra, có thể truy vết và đến đúng thời điểm ra quyết định.
