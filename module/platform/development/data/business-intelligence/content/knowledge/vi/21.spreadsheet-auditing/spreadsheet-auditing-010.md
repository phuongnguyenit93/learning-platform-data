# Bàn giao phiên bản đã kiểm tra cùng hướng dẫn cập nhật và khôi phục

> **Chương:** Kiểm toán bảng tính  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, kiểm tra số liệu, quản lý bảng tính/báo cáo và tổ chức cập nhật với Excel, Power BI, Tableau hoặc Looker.

Một file Excel có thể **đúng vào ngày duyệt** nhưng trở nên sai ngay sau lần cập nhật tiếp theo: nhân viên dán thêm tháng mới ngoài Excel Table, Power Query còn dùng đường dẫn cũ, PivotTable chưa Refresh hoặc cột công thức bị ghi đè bằng giá trị. Nếu chỉ gửi `BaoCao_Final_v2.xlsx` kèm câu “đã kiểm tra”, người nhận không biết **đã kiểm tra dữ liệu nào, được phép sửa ở đâu, làm mới theo thứ tự nào, và lấy gì để khôi phục khi số liệu lệch**.

**Bàn giao phiên bản đã kiểm tra** là cung cấp cả **tệp đã duyệt và bằng chứng có thể tái lập**, kèm **hướng dẫn vận hành, tiêu chí chặn phát hành và phương án quay lại trạng thái tin cậy**. Mục tiêu không chỉ là “mở được file”, mà là người khác có thể **cập nhật đúng, phát hiện sai sớm, sửa/khôi phục mà không mất dấu vết**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **phiên bản đã kiểm tra**, **bản nháp**, **snapshot nguồn**, **bản sao lưu**, **lịch sử sửa đổi** và **bản đã phát hành**.
2. Tạo một **gói bàn giao** gồm workbook, manifest phiên bản, hợp đồng KPI, hướng dẫn cập nhật, bằng chứng đối soát, người sở hữu và chỉ dẫn khôi phục.
3. Viết quy trình cập nhật bảng Excel có **Power Query, công thức, Excel Table, PivotTable/PivotChart hoặc kết nối ngoài** mà không vô tình lấy số cũ hoặc cộng lặp.
4. Thiết lập cổng kiểm tra (**release gate**) dựa trên số dòng, khóa duy nhất, trạng thái giao dịch, chỉ số tổng, bộ lọc, thời điểm snapshot và quyền truy cập.
5. Phân biệt **hủy bản cập nhật chưa duyệt**, **khôi phục bản đã duyệt trước**, **sửa dữ liệu nguồn rồi dựng lại**, và **thu hồi bản đã phát hành sai**.
6. Kiểm tra tình huống rollback bằng số liệu độc lập, lập bản ghi thay đổi và quy định điều kiện được phép phát hành lại.

## 2. Phân biệt các khái niệm trước khi bàn giao

| Khái niệm | Ý nghĩa | Không đồng nghĩa với |
|---|---|---|
| **Workbook làm việc** | File đang được chỉnh sửa, nhập dữ liệu hoặc chạy thử | Bản đã duyệt |
| **Candidate / bản chờ duyệt** | Bản chuẩn bị phát hành, đã chạy kiểm tra sơ bộ | Được phép chia sẻ như số chính thức |
| **Verified baseline** | File, cấu hình và snapshot đã qua kiểm tra quy định; có bằng chứng | Tự động còn đúng sau refresh khác |
| **Approved release** | Baseline đã được người có thẩm quyền duyệt để sử dụng | “File mới nhất trong thư mục” |
| **Source snapshot** | Trạng thái dữ liệu nguồn tại một mốc cắt/phiên bản rõ ràng | Thời điểm người dùng mở workbook |
| **Backup** | Bản sao phục vụ khôi phục, có nguồn gốc và khả năng đọc được | Bảo đảm dữ liệu mới nhất đã đúng |
| **Version history** | Chuỗi sửa đổi được hệ thống lưu, có thể hỗ trợ hoàn nguyên | Cơ chế kiểm tra KPI hoặc lưu tất cả nguồn phụ thuộc |
| **Rollback** | Quay lại trạng thái tin cậy đã xác định, thường trong tình huống lỗi | Xóa chứng cứ lỗi và coi số cũ là số mới |
| **Rebuild / phát hành lại** | Dựng phiên bản mới từ nguồn/quy tắc đã sửa, kiểm tra lại | Chép đè file sai bằng tay rồi giữ nhãn duyệt cũ |

**Một file “đã kiểm tra” phải đi kèm cặp định danh:** `workbook_version` và `source_snapshot_id`. Chỉ có tên file chưa chứng minh báo cáo đọc đúng kỳ hoặc đang dùng đúng cấu hình.

### 2.1. Trạng thái phát hành nên tách khỏi số phiên bản

Ví dụ vòng đời:

~~~text
DRAFT -> QA_IN_PROGRESS -> VERIFIED -> APPROVED -> PUBLISHED
   |          |               |          |
   +-> FAILED/BLOCKED         +-> SUPERSEDED
                                      |
                                nếu phát hiện lỗi
                                      v
                                   REVOKED
                                      |
                          khôi phục hoặc dựng lại
                                      v
                           phiên bản mới QA/APPROVED
~~~

Không ghi `APPROVED` khi chỉ vì file lưu thành công, Refresh hiển thị thông báo hoàn tất hoặc người tạo tự kiểm tra một phép SUM. Việc duyệt cần có **phạm vi kiểm thử, người kiểm tra và bằng chứng**.

## 3. Bản đồ phụ thuộc: phải biết đang kiểm toán cái gì

Workbook BI thường không phải một file độc lập. Hãy mô tả **dòng chảy dữ liệu thực tế**:

~~~text
Nguồn giao dịch / CSV / cơ sở dữ liệu / xuất ERP
                     |
           cutoff, snapshot, quyền
                     |
             Power Query / nhập tay
                     |
      chuẩn hóa mã, kiểu ngày, tiền, trạng thái
                     |
             Excel Table / Data Model
                     |
       công thức KPI, điều kiện loại trừ
                     |
       PivotTable / PivotChart / dashboard
                     |
     PDF/ảnh/xuất dữ liệu gửi người ra quyết định
~~~

Trong gói bàn giao, ghi rõ các phụ thuộc có thể khiến lần cập nhật sau thất bại:

- **Nguồn:** đường dẫn/kết nối, schema, thông tin định danh nguồn, cách xác thực; **không** ghi mật khẩu/token trong tài liệu bàn giao.
- **Power Query:** tên truy vấn, query phụ thuộc, nơi Load, có chạy nền không, file nguồn đổi tên sẽ ra sao.
- **Excel Table:** tên Table, cột khóa, cột ngày, vùng tự mở rộng, công thức cột, quy tắc thêm dòng.
- **Công thức:** ô tham số, named range, `SUMIFS`, `XLOOKUP`, dynamic arrays, mốc lọc và số đo.
- **Pivot/Data Model:** nguồn thật của Pivot, cache, bộ lọc, slicer, measure, tháng và đơn vị.
- **Đầu ra:** trang nào được phát hành, định dạng, phạm vi quyền, trang in/PDF, đường dẫn người nhận sử dụng.

**Hạn chế của quy trình:** chỉ được gọi là “đã kiểm tra” những **phần thực sự có bằng chứng**. Ví dụ Pivot đã đối soát không bảo đảm **file PDF cũ trong email** cũng là bản mới; phải kiểm tra đầu ra sau xuất.

## 4. Xác định trách nhiệm: ai cập nhật, ai kiểm tra, ai khôi phục?

| Vai trò | Trách nhiệm tối thiểu | Ranh giới |
|---|---|---|
| **Chủ sở hữu KPI** | Phê duyệt định nghĩa, kỳ ghi nhận, loại đơn, mục tiêu | Không sửa công thức trực tiếp ở bản phát hành |
| **Chủ sở hữu dữ liệu nguồn** | Cung cấp snapshot, giải thích thiếu/trùng/đến muộn | Không coi việc gửi file là đã nghiệm thu đầu ra BI |
| **Người vận hành (operator)** | Nạp nguồn, Refresh, ghi log, chạy test theo hướng dẫn | Không tự bỏ ca lỗi hoặc đổi hợp đồng KPI |
| **Người kiểm tra độc lập** | Đối soát phép tính, kiểm tra bộ lọc và sự thay đổi | Không duyệt số nếu thiếu bằng chứng/không tái lập |
| **Người phê duyệt/phát hành** | Quyết định APPROVED/PUBLISHED, thông báo hoặc thu hồi | Không đổi nhãn phiên bản sau khi đã phát hành mà không lưu vết |
| **Người chịu trách nhiệm khôi phục** | Giữ backup, thử restore, xác nhận quyền và đường truyền dữ liệu | Không xóa bản lỗi đang cần phục vụ điều tra |

Ở nhóm nhỏ, một người có thể kiêm nhiều vai trò, nhưng nên **tách thao tác sửa dữ liệu khỏi bước chấp nhận chất lượng**, nhất là với báo cáo tài chính hoặc KPI lãnh đạo. Ghi người thay thế khi chủ sở hữu vắng mặt và thời điểm escalation.

## 5. Bộ dữ liệu xuyên suốt: workbook giá trị đơn hoàn tất

**Tình huống giả lập độc lập.** Nhóm vận hành dùng sheet `Data` chứa Excel Table tên `tblOrders`. Mỗi hàng là **một `order_id` duy nhất tại một snapshot**, số tiền VND đã chuẩn hóa, ngày ở kiểu date theo giờ Việt Nam. KPI là **giá trị đơn `COMPLETED` theo tháng đặt hàng**, **không** mặc định là doanh thu được hạch toán kế toán.

Các cột nhập:

| Cột | Trường | Quy tắc |
|---|---|---|
| A | `order_id` | Mã duy nhất, văn bản, không rỗng |
| B | `order_date_local` | Ngày đặt hàng thực, theo lịch Việt Nam |
| C | `store_id` | `CH-BAC`, `CH-NAM` hoặc `CH-MOI` |
| D | `status` | `COMPLETED`, `PENDING`, `CANCELLED` |
| E | `amount_vnd` | Số VND, có thể bằng 0 hoặc âm theo quy tắc đã duyệt |
| F | `month_start` | Cột tính toán: ngày đầu tháng của B, hiển thị `yyyy-mm` |

Công thức cột F trong Excel Table:

~~~excel
=DATE(YEAR([@order_date_local]),MONTH([@order_date_local]),1)
~~~

Không viết `=TEXT([@order_date_local],"yyyy-mm")` thay cho khóa thời gian kiểu date nếu Pivot/Power Query cần lọc thời gian và so sánh ngày. Có thể dùng định dạng hiển thị để thấy `2026-10`, `2026-11`.

### 5.1. Phiên bản đã duyệt cũ: v1.4.0, dữ liệu tháng 10/2026

Giả sử phiên bản `v1.4.0` đã được duyệt theo snapshot `S-2026-11-01-0600-ICT`, gồm **6 đơn** từ tháng 10:

| order_id | order_date_local | store_id | status | amount_vnd (VND) |
|---|---|---|---|---:|
| SO-001 | 2026-10-02 | CH-BAC | COMPLETED | 500.000 |
| SO-002 | 2026-10-06 | CH-NAM | COMPLETED | 300.000 |
| SO-003 | 2026-10-11 | CH-BAC | CANCELLED | 0 |
| SO-004 | 2026-10-17 | CH-NAM | COMPLETED | 200.000 |
| SO-005 | 2026-10-22 | CH-BAC | PENDING | 150.000 |
| SO-006 | 2026-10-30 | CH-BAC | COMPLETED | **0** |

**Đáp án trước cập nhật:** 6 dòng thô, **4 đơn COMPLETED** với tổng `500.000+300.000+200.000+0 = 1.000.000 VND`; 1 PENDING trị giá tạm 150.000 VND, 1 CANCELLED. **Tổng tiền thô 1.150.000 VND không phải KPI**, vì chứa số tiền của đơn chờ.

### 5.2. Nguồn mới đề xuất v1.5.0: thêm tháng 11/2026

Snapshot mới `S-2026-12-01-0600-ICT` đã được duyệt ở nguồn. Trong ví dụ này, kỳ cũ **không đổi**, tháng 11 thêm năm dòng:

| order_id | order_date_local | store_id | status | amount_vnd (VND) |
|---|---|---|---|---:|
| SO-007 | 2026-11-03 | CH-BAC | COMPLETED | 400.000 |
| SO-008 | 2026-11-09 | CH-NAM | COMPLETED | 250.000 |
| SO-009 | 2026-11-16 | CH-BAC | COMPLETED | **−50.000** |
| SO-010 | 2026-11-21 | **CH-MOI** | COMPLETED | **0** |
| SO-011 | 2026-11-25 | CH-NAM | PENDING | **120.000** |

Giả định riêng cho bài: SO-009 là **bản ghi điều chỉnh giảm hợp lệ có mã độc lập**, được chủ sở hữu KPI duyệt để tính vào giá trị đơn hoàn tất; nó không phải một lần hoàn tiền cần nối ngược vào mã đơn khác. Trong thực tế, nếu khoản điều chỉnh có grain khác, **không được đưa thẳng vào bảng một dòng/đơn**; phải mô hình hóa theo chính sách đã phê duyệt.

Các mã SO-001…SO-011 không trùng. Từ `Data!A1:F7` của v1.4.0, Table cần mở rộng để bao gồm **`Data!A1:F12`** của nguồn v1.5.0, tức **11 dòng dữ liệu** và một hàng header. Nếu dùng Power Query/nguồn ngoại vi, cần xác nhận nơi Load; không suy rằng các đường dẫn đều cố định giống ví dụ.

## 6. Đáp án độc lập để kiểm tra lần phát hành mới

**Chỉ** các hàng `status=COMPLETED` được cộng vào KPI; Count đếm mã đơn hoàn tất, **bao gồm giá trị 0**.

### 6.1. Theo tháng

| Tháng | Dòng nguồn | COMPLETED | CANCELLED | PENDING | Giá trị COMPLETED (VND) |
|---|---:|---:|---:|---:|---:|
| 2026-10 | 6 | 4 | 1 | 1 | **1.000.000** |
| 2026-11 | 5 | 4 | 0 | 1 | **600.000** |
| **Toàn kỳ** | **11** | **8** | **1** | **2** | **1.600.000** |

\[
\text{Tháng 11}=400000+250000-50000+0=600000\ \text{VND}
\]

\[
\text{Tổng COMPLETED}=1000000+600000=\boxed{1600000\ \text{VND}}
\]

**Tổng chưa lọc** là `1.870.000 VND` vì có thêm hai khoản PENDING `150.000 + 120.000 = 270.000 VND`. Nếu bản cập nhật cho **1.870.000** nhưng ghi nhãn “COMPLETED”, đó là lỗi **chọn sai tập giao dịch**, không phải lỗi định dạng tiền.

### 6.2. Theo cửa hàng

| Cửa hàng | COMPLETED | Giá trị COMPLETED (VND) |
|---|---:|---:|
| CH-BAC | 4 | **850.000** |
| CH-NAM | 3 | **750.000** |
| CH-MOI | 1 | **0** |
| **Tổng** | **8** | **1.600.000** |

CH-BAC = `500.000 + 0 + 400.000 − 50.000 = 850.000`; CH-NAM = `300.000 + 200.000 + 250.000 = 750.000`. Cửa hàng mới `CH-MOI` có **một đơn hoàn tất bằng 0**, không phải không có dòng.

**Mức tăng kỳ nguồn** của báo cáo: `1.600.000 − 1.000.000 = +600.000 VND`. Đây là **chênh giữa báo cáo tích lũy tháng 10 và báo cáo tích lũy tới tháng 11**, không gọi là tăng trưởng tháng 11 so tháng 10. Doanh thu tháng 11 so tháng 10 là `600.000/1.000.000 − 1 = −40%` trong giả định của ví dụ. Phân biệt **chênh do thêm kỳ** và **biến động KPI theo tháng**.

## 7. Gói bàn giao phải chứa những gì?

**Một tệp .xlsx đơn lẻ chưa đủ.** Người tiếp nhận cần các thành phần dưới đây, dù triển khai bằng một thư mục quản lý, tài liệu nội bộ hoặc tab hướng dẫn trong workbook.

| Thành phần gói | Nội dung phải có | Ai sử dụng? |
|---|---|---|
| **Workbook đã duyệt** | Tên, phiên bản, trạng thái APPROVED, phạm vi kỳ, cấu hình và dữ liệu hiển thị | Người đọc báo cáo/người vận hành |
| **Manifest bàn giao** | `version`, `snapshot_id`, `cutoff`, hash của file, nơi lưu, người duyệt, phiên bản quy tắc | Người kiểm tra/khôi phục |
| **Hợp đồng KPI** | Hạt dữ liệu, status được tính, ngày dùng, tiền tệ, xử lý 0/âm, điều chỉnh/hoàn tiền | Chủ KPI, người bảo trì |
| **Hướng dẫn cập nhật** | Nguồn và đúng thứ tự nạp, refresh, kiểm tra bộ lọc, pivot/chart và xuất file | Operator |
| **Test report/bằng chứng** | Test ID, dữ liệu kiểm thử, đáp án, giá trị thực, PASS/FAIL, ảnh hoặc log cần thiết | QA/người duyệt |
| **Bản sao lưu/điểm khôi phục** | Phiên bản trước bất biến, vị trí kiểm soát, thời điểm, quyền đọc và thử restore | Người khôi phục |
| **Danh sách phụ thuộc** | Query, Data Source, schema, Pivot cache, linked workbook, macro, add-in nếu có | IT/BI |
| **Quy trình sự cố và liên hệ** | Trigger STOP, ai quyết định rollback, thông báo, phương án cấp lại file | Operator và người phê duyệt |

Nếu tổ chức yêu cầu giao file trong hệ thống quản lý tài liệu, manifest/test có thể là **metadata và tài liệu liên kết** thay vì bản sao vật lý. Điều kiện bất biến là **người nhận tìm thấy và dùng được** thông tin khi chưa liên hệ tác giả.

### 7.1. Ví dụ manifest tối thiểu

~~~yaml
report_id: sales_completed_orders
artifact_name: sales_completed_2026-10_to_2026-11_v1.5.0.xlsx
workbook_version: v1.5.0
status: APPROVED
report_period_start: "2026-10-01"
report_period_end_exclusive: "2026-12-01"
source_snapshot_id: S-2026-12-01-0600-ICT
source_cutoff: "2026-12-01T06:00:00+07:00"
rule_version: kpi_completed_orders_v3
raw_rows: 11
completed_orders: 8
completed_value_vnd: 1600000
nov_completed_value_vnd: 600000
workbook_sha256: "<tính từ file chính thức đã đóng; không tự bịa>"
backup_release: v1.4.0
owner_role: BI_REPORT_OWNER
qa_reference: "QA-v1.5.0"
approved_by: "<người có thẩm quyền thực tế>"
approved_at: "<thời điểm phê duyệt thực tế>"
~~~

Manifest là **ví dụ dữ liệu bàn giao**, không phải một file mới cần tạo trong bài này. `status: APPROVED` thể hiện **trạng thái giả định của bản ví dụ**; bản Markdown STEP 4 đang viết không tự tuyên bố đã QA một workbook thật.

**Không tự gõ chuỗi hash giả.** Khi cần kiểm tra nguyên vẹn ở mức byte, đóng file Excel và tính hash trên **đúng file đã xuất**; so hash với bản đã bàn giao. Ví dụ PowerShell trên Windows:

~~~powershell
Get-FileHash -LiteralPath 'D:\BI\release\sales_completed_2026-10_to_2026-11_v1.5.0.xlsx' -Algorithm SHA256
~~~

Đường dẫn là **minh họa**, không phải một vị trí đã tồn tại. Hash chứng minh **hai bản byte giống nhau**, không chứng minh KPI đúng; chỉ cần lưu lại Excel lần nữa, hash có thể khác dù số liệu hiển thị không đổi.

### 7.2. Quy tắc đặt tên và bảo toàn bản phát hành

Tránh tên `final.xlsx`, `final_new.xlsx`, `final_new_2.xlsx`. Tên nên đủ để phân biệt **tên báo cáo, kỳ, version**. Có thể dùng:

~~~text
sales_completed_2026-10_to_2026-11_v1.5.0.xlsx
sales_completed_2026-10_v1.4.0.xlsx
~~~

Giữ **một nơi truy cập bản chính thức** do nhóm quản trị, tránh nhiều bản “latest” không đồng bộ trong email/chat/thư mục cá nhân. Với phiên bản đã phát hành, ưu tiên **read-only**, không ghi đè nội dung; khi cần sửa, tạo phiên bản mới với hồ sơ thay đổi.

Version phản ánh **bản workbook/report**, không thể thay `source_snapshot_id`. Nếu cùng mẫu workbook được refresh bằng snapshot mới và công bố số mới, cần một **release ID/phiên bản hoặc ít nhất một snapshot–run ID riêng** để phân biệt hai lần phát hành.

## 8. Trước khi ký duyệt: các lớp kiểm tra bắt buộc

### 8.1. Kiểm tra cấu trúc và tính toàn vẹn

- **File:** mở được, không cảnh báo hỏng, có phiên bản Excel/hàm tương thích, sheet/biểu đồ/công thức cần thiết.
- **Kết nối:** nguồn, credentials qua kho bảo mật, đường dẫn, query load, chính sách refresh nền và lỗi truy vấn.
- **Kiểu dữ liệu:** `order_date_local` là date thật; `amount_vnd` dạng số, mã không rơi số 0 đầu; trạng thái thuộc danh mục cho phép.
- **Khóa và grain:** không có hai dòng cùng `order_id` trong một snapshot đã chuẩn hóa; nếu có bảng lịch sử, phải chọn bản có hiệu lực theo quy tắc.
- **Công thức:** không có `#REF!`, `#DIV/0!`, `#N/A`, `#SPILL!` không được giải quyết; dải tham chiếu và tham số đúng khi thêm dòng.
- **Table và Pivot:** Table bao phủ hàng cuối, trường có nguồn đúng, cache được làm mới, filter/slicer và PivotChart khớp báo cáo.

### 8.2. Kiểm tra số liệu và ý nghĩa nghiệp vụ

| Kiểm tra | Dữ liệu mẫu v1.5.0 | Ý nghĩa |
|---|---:|---|
| Dòng thô | **11** | Không bỏ sót/đếm thêm hàng ngoài kỳ |
| Khóa `order_id` duy nhất | **11** | Không có dòng nạp lặp |
| COMPLETED | **8** | Đếm cả số 0 hợp lệ |
| CANCELLED | **1** | Không cộng vào KPI |
| PENDING | **2** | Tiền tạm không cộng vào KPI |
| Tổng tiền COMPLETED | **1.600.000 VND** | Phép đối soát chính |
| Tổng tiền tháng 11 COMPLETED | **600.000 VND** | Đúng tháng mới |
| Tổng thô mọi trạng thái | **1.870.000 VND** | Chỉ phục vụ QC, không ghi nhãn doanh thu hoàn tất |
| Cửa hàng mới | **CH-MOI, 1 đơn, 0 VND** | 0 hợp lệ khác không có đơn |
| Tổng theo tháng = tổng theo cửa hàng | **1.600.000 VND** | Không có lệch do filter/nhóm |

Ngoài ví dụ, cần kiểm tra **số dòng dự kiến theo cutoff**, kiểm tra reconciliation với nguồn chính thức, tỷ giá nếu có, trạng thái hoàn tiền và chính sách dữ liệu đến muộn. Không áp một dung sai `±1%` chỉ để bỏ qua mọi lệch; dung sai phải được KPI owner phê duyệt. Với bộ mẫu này, kỳ vọng **chính xác từng VND và từng dòng**.

### 8.3. Kiểm tra vận hành và quyền

1. **Refresh được từ môi trường của người vận hành**, không chỉ từ máy tác giả.
2. Các kết nối ngoài không lén lấy dữ liệu phiên bản khác, file cá nhân hoặc thư mục cục bộ không được quản lý.
3. Không chứa mật khẩu/token trong cell, Connection String lộ công khai, macro hard-code hay manifest.
4. Người được cấp quyền chỉ nhận dữ liệu đúng phạm vi; **ẩn sheet/hàng/Pivot item không phải bảo mật**.
5. File phát hành có thể xem ở quyền **read-only**; vùng nhập liệu của operator được nêu rõ và kiểm soát theo quy trình.
6. Bản xuất PDF/ảnh và giá trị trên PivotChart đúng phiên bản, kỳ, đơn vị và filter; không còn ảnh xuất từ ngày trước.

## 9. Bảng kiểm tra kỹ thuật đặt ngoài vùng dữ liệu

Khi workbook có Excel Table `tblOrders`, dùng một sheet kiểm soát hoặc vùng công thức được quản trị **ngoài Table/Pivot output**, không chèn công thức kiểm thử giữa dữ liệu giao dịch.

**Số dòng thô:**

~~~excel
=ROWS(tblOrders[order_id])
~~~

Kỳ vọng v1.5.0 = **11**.

**Đếm trạng thái:**

~~~excel
=COUNTIFS(tblOrders[status],"COMPLETED")
~~~

~~~excel
=COUNTIFS(tblOrders[status],"PENDING")
~~~

~~~excel
=COUNTIFS(tblOrders[status],"CANCELLED")
~~~

Kỳ vọng lần lượt **8, 2, 1**. Tổng ba nhóm phải bằng số dòng **11**. Nếu có trạng thái lạ hoặc ô status rỗng, đây là **cảnh báo chất lượng**, không phải lý do tự xếp vào CANCELLED.

**Tổng KPI toàn kỳ:**

~~~excel
=SUMIFS(tblOrders[amount_vnd],tblOrders[status],"COMPLETED")
~~~

Kỳ vọng **1.600.000 VND**.

**Tổng và số đơn tháng mới:**

~~~excel
=SUMIFS(tblOrders[amount_vnd],tblOrders[status],"COMPLETED",tblOrders[month_start],DATE(2026,11,1))
~~~

~~~excel
=COUNTIFS(tblOrders[status],"COMPLETED",tblOrders[month_start],DATE(2026,11,1))
~~~

Kỳ vọng **600.000 VND** và **4 đơn**.

**Cửa hàng có tiền 0 nhưng có đơn:**

~~~excel
=SUMIFS(tblOrders[amount_vnd],tblOrders[status],"COMPLETED",tblOrders[store_id],"CH-MOI")
~~~

~~~excel
=COUNTIFS(tblOrders[status],"COMPLETED",tblOrders[store_id],"CH-MOI")
~~~

Kỳ vọng lần lượt **0 VND** và **1 đơn**. Chỉ kiểm tra Sum = 0 sẽ không phân biệt **có đơn hợp lệ bằng 0** với **không có dòng**.

### 9.1. Kiểm tra khóa trùng trước khi tin tổng

Nếu dữ liệu đúng hạt **một dòng cho mỗi order_id**, có thể thêm một cột phụ `key_occurrences` trong Table:

~~~excel
=COUNTIF(tblOrders[order_id],[@order_id])
~~~

Mọi dòng hợp lệ trong ví dụ phải có **1**. Một ô kiểm tra tổng quan:

~~~excel
=MAX(tblOrders[key_occurrences])
~~~

Kỳ vọng **1**; nếu lớn hơn 1, **BLOCKED** để điều tra. Cần kiểm tra riêng `order_id` rỗng, khác kiểu, khác namespace hoặc wildcard vì `COUNTIF` có quy tắc so chuỗi riêng; với dữ liệu thật, xác nhận unique key ở tầng nguồn/model đáng tin, không chỉ ở ô phụ.

**Không tự dùng Remove Duplicates** để “sửa đủ 11 dòng”: nếu trùng là hai khoản thực sự hợp lệ hoặc nhiều phiên bản cập nhật, cần quy tắc nghiệp vụ và vết nguồn. Trong ví dụ một mã/đơn/snapshot, `order_id` trùng là lỗi nhập/nạp và phải chặn phát hành.

### 9.2. Đừng dùng IFERROR để che sai số

Một ô `=IFERROR(SUMIFS(...),0)` có thể khiến lỗi kiểu/phạm vi được che thành **số 0 có vẻ hợp lệ**. Với báo cáo chính thức, nên lưu **trạng thái dữ liệu/error riêng** và dừng phát hành khi công thức kiểm tra không chạy được. Nếu có quy tắc thay thế NULL/0, phải được người sở hữu KPI phê duyệt, không thay ngay ở bước bàn giao.

## 10. SOP cập nhật một tháng mới từ phiên bản đã duyệt

Đây là một **runbook vận hành** có thể áp dụng tại đơn vị sau khi điều chỉnh đường dẫn, quyền và phương thức nguồn. Nó phân biệt **chuẩn bị**, **nạp và tính toán**, **kiểm tra**, **công bố**, **khôi phục**.

### Giai đoạn A — Chuẩn bị và bảo vệ baseline

1. **Xác nhận yêu cầu:** kỳ cần thêm là 2026-11, định nghĩa KPI không đổi, snapshot mới được chủ nguồn xác nhận. Nếu định nghĩa thay đổi, đó là một **thay đổi hợp đồng KPI** cần xét duyệt riêng.
2. **Khóa nhận diện bản cũ:** xác nhận `v1.4.0`, snapshot `S-2026-11-01-0600-ICT`, tổng **1.000.000 VND**, 4 COMPLETED. Không lấy một file tên `final` không rõ nguồn làm baseline.
3. **Bảo toàn một bản sao lưu có thể khôi phục** ở nơi quản lý, hạn chế sửa; xác nhận phiên bản/hash/khả năng mở. Nếu hệ thống có lịch sử phiên bản, vẫn cần biết **điểm mốc nào đã duyệt**.
4. **Tạo bản làm việc mới** `v1.5.0-candidate`. Không nạp dữ liệu mới trực tiếp vào chính bản `APPROVED` mà người dùng đang truy cập.
5. **Xác nhận môi trường:** Excel bản phù hợp, đường dẫn truy vấn, khả năng đăng nhập, bộ lọc quyền, file nguồn và giờ Việt Nam.

### Giai đoạn B — Nạp đúng nguồn và tính lại

6. **Nhận snapshot có nguồn gốc:** đủ 5 hàng SO-007…SO-011, ngày kiểu date, tiền số, status cho phép, không trùng `order_id` với tháng trước. Ghi lại checksum/file ID khi cần.
7. **Thay thế hoặc bổ sung theo chiến lược đã duyệt.** Nếu nguồn mới là full snapshot tháng 10–11 thì **replace** dữ liệu kỳ hiện có trong candidate, không append toàn bộ snapshot lên dữ liệu cũ. Nếu nguồn là 5 dòng incremental mới thì **append đúng 5 dòng**, có kiểm tra khóa.
8. **Kiểm tra Table/Power Query:** `tblOrders` phải có 11 dòng, các cột F/hàng mới được tính; với Query, refresh nguồn và kiểm tra Load. Không mặc định bấm Refresh Pivot là đủ.
9. **Làm mới chuỗi phụ thuộc:** nguồn/query trước, Data Model/Pivot cache sau, cuối cùng PivotTable, PivotChart hoặc biểu đồ liên quan. Với `Refresh All`, xác nhận từng thành phần **đã hoàn tất thành công**, kể cả refresh nền.
10. **Kiểm tra tham số và filter:** `status=COMPLETED`, tháng 11 xuất hiện, `CH-MOI` không bị slicer ẩn ngoài ý muốn, số tiền dùng Sum, số đơn dùng Count. Xác nhận cửa sổ thời gian **tháng theo ngày đặt hàng**, không bị đổi sang ngày hoàn tất.

### Giai đoạn C — Nghiệm thu và phát hành

11. **Chạy đối soát:** 11 dòng, 11 khóa duy nhất, status **8/2/1**, tổng **1.600.000 VND**, tháng mới **600.000 VND**, theo cửa hàng **850.000/750.000/0**; Count của CH-MOI là 1.
12. **Chạy các test âm:** thử bản sao có một đơn trùng, tháng không được refresh, Pivot bị filter kỳ cũ; bảo đảm hệ thống/QA **phát hiện và chặn**, không âm thầm phát hành.
13. **Kiểm tra đầu ra:** PivotChart, nhãn VND, kỳ, tooltip/filter, phân quyền và PDF sau refresh. Không dùng ảnh tĩnh được xuất từ bản trước.
14. **Lưu test evidence và manifest** cho đúng candidate, bao gồm người vận hành, người kiểm tra, thời điểm, snapshot và các điểm không áp dụng có giải thích.
15. **Yêu cầu người có thẩm quyền phê duyệt.** Chỉ sau APPROVED mới phát hành dưới `v1.5.0`; đặt read-only và cập nhật nơi truy cập bản chính thức.
16. **Thông báo cho người nhận:** phiên bản mới, kỳ mở rộng, số tiền đã đối soát, thay đổi đáng chú ý, nơi đọc hướng dẫn, người hỗ trợ và cách báo lỗi.

**Không có bước “đổi số trực tiếp tại Grand Total cho khớp”:** số sai phải được xử lý tại **nguồn, công thức, filter, hoặc định nghĩa KPI**. Mỗi lần sửa làm thay đổi candidate thì cần **chạy lại bộ test liên quan**, không giữ PASS từ bản trước.

## 11. Cổng chuyển từ VERIFIED sang APPROVED

Một bản cập nhật chỉ được nâng trạng thái khi **đồng thời** đáp ứng các điều kiện:

| Cổng | Nội dung kiểm tra | Quyết định |
|---|---|---|
| G1. Nguồn | Kỳ, cutoff, snapshot, schema, hash/ID nguồn có thật và được xác nhận | Thiếu → BLOCKED |
| G2. Mức hạt | 11 `order_id` duy nhất, không thiếu mã, đúng kiểu dữ liệu và trạng thái | Trùng/thiếu → BLOCKED |
| G3. KPI | 8 COMPLETED, tổng 1.600.000 VND, tháng 11 600.000 | Lệch chưa giải thích → BLOCKED |
| G4. Trực quan | Pivot/Chart có tháng 11, CH-MOI, đúng đơn vị, không sai bộ lọc | Sai → BLOCKED |
| G5. Bảo mật | Đúng quyền xem, không để nguồn/link ngoài ý muốn, file không chứa bí mật | Không đạt → BLOCKED |
| G6. Vận hành | Có hướng dẫn refresh, backup **đã thử đọc được**, phương án khôi phục và người chịu trách nhiệm | Thiếu → BLOCKED |
| G7. Chứng nhận | Test report, manifest, chủ KPI và người duyệt phù hợp | Chưa duyệt → chưa PUBLISHED |

**Thứ tự trạng thái:** `TEST_PASS` và `APPROVED` khác nhau. Một bản kỹ thuật đã đối soát đúng có thể vẫn bị giữ lại vì **quyền dữ liệu**, **nguồn chưa chốt** hoặc **người duyệt chưa xác nhận**. Đừng gắn nhãn final để bỏ qua cổng nghiệp vụ.

## 12. Nhận biết khi nào cần dừng, sửa hay khôi phục

Không phải mọi khác biệt sau refresh đều có cùng cách xử lý. Trước khi thao tác, xác định bản sai **đã công bố chưa** và **bản tin cậy gần nhất ở đâu**.

| Tình huống | Hành động trước mắt | Có thể rollback? |
|---|---|---|
| Candidate lỗi, **chưa phát hành** | **Không duyệt**, giữ bản phát hành cũ và điều tra candidate | Có: hủy candidate, tạo lại từ baseline |
| Candidate có số liệu mới nhưng **chưa đủ phê duyệt** | Giữ trạng thái chờ, không gửi cho lãnh đạo như số chính thức | Không bắt buộc restore; không được công bố |
| File `APPROVED` bị sửa trực tiếp và số lệch | Ngừng phân phối, giữ bản nghi lỗi để điều tra, xác nhận tác động | Có: phục hồi từ bản được duyệt, không ghi đè chứng cứ |
| Đã gửi **PDF/email/dashboard sai** | Báo chủ KPI/người duyệt, đánh dấu bản sai bị thu hồi; thu hồi liên kết khi có thể | Cần kế hoạch **withdraw + rebuild + reissue**, không chỉ restore file nội bộ |
| Lỗi nguồn/định nghĩa KPI chứ không phải thao tác Excel | Khoanh phạm vi dữ liệu, phiên bản quy tắc và kỳ chịu ảnh hưởng | Restore chỉ phục hồi trạng thái cũ; phải sửa nguồn/quy tắc và QA lại |
| Sửa một lỗi giao diện không ảnh hưởng số | Tạo phiên bản phù hợp và kiểm tra lại đầu ra | Có thể không cần rollback toàn bộ, nhưng phải ghi change |
| Dữ liệu đến muộn hợp lệ sau cutoff | Chủ KPI quyết định có **restatement** hay kỳ sau | Không coi cập nhật số mới là lỗi tự động |

### 12.1. Bốn câu hỏi trước khi chọn điểm khôi phục

1. **Bản nào đã được người dùng xem?** Candidate chưa gửi hay PDF v1.5.0 đã gửi?
2. **Tập nào sai?** Nguồn, tham số, công thức, cache, filter, tệp xuất hay tất cả?
3. **Điểm tin cậy cuối** là gì? Workbook + snapshot + rule version + bằng chứng tương ứng.
4. **Mục tiêu phục hồi** là tạm quay lại bản cũ hay tạo bản mới đúng kỳ đã cam kết?

**Không được gọi v1.4.0 (chỉ có tháng 10) là báo cáo đã cập nhật tới tháng 11.** Sau khi khôi phục bản cũ, phải ghi rõ **“bản khôi phục: dữ liệu tới 2026-10; kỳ 2026-11 đang bị giữ để kiểm tra”** nếu đó là thực trạng. Người nhận phải biết **độ mới của dữ liệu**.

## 13. Sự cố mẫu: nạp trùng một đơn làm sai bản v1.5.0

Giả sử người vận hành đã nạp đủ SO-007…SO-011 nhưng do thao tác append lặp, dòng `SO-007 | CH-BAC | COMPLETED | 400.000 VND` xuất hiện **hai lần** trong cùng snapshot. Dữ liệu bất thường có:

- **12 dòng thô**, thay vì 11.
- **11 mã order_id duy nhất**, nhưng `SO-007` có **2 dòng**.
- **9 dòng COMPLETED**, thay vì 8.
- **Giá trị COMPLETED tháng 11 = 1.000.000 VND**, thay vì 600.000.
- **Tổng COMPLETED toàn kỳ = 2.000.000 VND**, thay vì 1.600.000.
- **Tổng thô mọi trạng thái = 2.270.000 VND**, thay vì 1.870.000.

Phép tính sai lệch:

\[
\text{Sai lệch do nạp trùng}=400000\ \text{VND}
\]

Nếu người vận hành chỉ xem Pivot có tháng 11 và Refresh báo thành công, lỗi có thể bị bỏ qua. Tuy nhiên cổng kiểm tra `raw_rows=11`, `unique_ids=11`, `completed=8` và `total=1.600.000` sẽ phát hiện ngay.

**Quyết định đúng nếu chưa duyệt:** `v1.5.0-candidate` nhận trạng thái `FAILED`; giữ `v1.4.0` là bản đã duyệt hiện hành. Điều tra **tại sao append hai lần**, dựng candidate mới từ baseline + nguồn hợp lệ, kiểm tra lại và xin duyệt. Không sửa số tổng trong Pivot hoặc xóa tùy tiện một hàng mà không lưu sự cố/khóa nguồn.

**Quyết định nếu đã phát hành v1.5.0 sai:** đánh dấu release **REVOKED**, thông báo người nhận không dùng số `2.000.000`, xác định tệp/PDF/dashboard bị ảnh hưởng, phục hồi điểm an toàn và **phát hành phiên bản thay thế** sau khi chạy lại QA. Nếu chỉ có v1.4.0 là baseline gần nhất, đó là số **tới tháng 10**, không phải bản đầy đủ tới tháng 11.

### 13.1. Kiểm tra idempotency

Một chuỗi refresh/nhập liệu được gọi là **idempotent về dữ liệu kết quả** khi chạy lại với **cùng snapshot và quy tắc** không nhân thêm giao dịch hoặc đổi KPI.

Thử với nguồn v1.5.0 đúng:

1. Bắt đầu từ baseline `v1.4.0`, cập nhật từ `S-2026-12-01-0600-ICT`, nhận **11 dòng, 8 COMPLETED, 1.600.000 VND**.
2. Chạy lại quy trình **cùng snapshot** ở bản thử.
3. Nếu số thành **16 dòng do append lại 5 hàng**, đó là lỗi quy trình; **không** phải “dữ liệu mới phát sinh”.
4. Với chiến lược **replace snapshot đầy đủ** hoặc **upsert theo khóa chuẩn**, kết quả logic phải giữ nguyên 11 dòng. Quy tắc upsert phải giải quyết cập nhật/trạng thái mới, không bỏ bừa bản hiệu lực.

Khi nguồn tăng hợp lệ sang snapshot khác, số **được phép thay đổi**; idempotency ở đây không có nghĩa “mọi kỳ đều phải cùng KPI”.

## 14. Runbook khôi phục có kiểm chứng

**Điều kiện bắt đầu:** phát hiện lỗi có ảnh hưởng KPI, tính đầy đủ, quyền, hoặc độ mới và có người chịu trách nhiệm được chỉ định. Các bước dưới đây phải áp trên **bản có quyền và bản lưu phù hợp**, tránh ghi đè duy nhất một tệp.

### 14.1. Pha 1 — Contain: ngăn dùng tiếp bản nghi sai

1. Đánh dấu candidate/release bị ảnh hưởng là `BLOCKED` hoặc `REVOKED` trong hệ quản trị phát hành.
2. **Tạm dừng phát hành/tự động gửi báo cáo** từ điểm bị lỗi, nếu có quyền và quy trình cho phép.
3. Ghi `incident_id`, thời điểm phát hiện, nguồn, file version, snapshot, người báo lỗi và KPI nghi bị ảnh hưởng.
4. Bảo tồn **bản lỗi ở nơi kiểm soát** để điều tra, kèm log và bằng chứng; không tự xóa file để che sự cố.
5. Nếu đã gửi người dùng, **thông báo rõ bản nào không còn đáng tin** và hạn chế tiếp tục chia sẻ.

### 14.2. Pha 2 — Xác định điểm khôi phục

6. Mở manifest và tìm **bản APPROVED cuối có thể tái lập**: ví dụ v1.4.0 + `S-2026-11-01-0600-ICT`, hoặc một checkpoint v1.5.0 đã được kiểm tra trước khi phát sinh sửa đổi sai.
7. Kiểm tra file backup **mở được, đủ sheet/query/measure**, hash byte đúng nếu đã lưu, và đi kèm source snapshot, rule version.
8. Xác nhận các **phụ thuộc ngoài** của backup còn truy cập được; workbook cũ có thể mở nhưng truy vấn ngoài lại trỏ sang CSV mới bị hỏng. Khi cần tái lập, **không Refresh ngay** trên backup với nguồn hiện tại chưa được xác nhận.
9. Thử restore ở **vị trí tách biệt/sandbox**, không ghi đè bản phát hành cũ hay file chứng cứ.

### 14.3. Pha 3 — Restore, kiểm tra và công bố trạng thái

10. Kiểm tra số cơ sở của bản phục hồi: v1.4.0 có **6 dòng, 4 COMPLETED, 1.000.000 VND**, kỳ tới 2026-10. Nếu restore checkpoint v1.5.0 đã được kiểm tra, dùng **đáp án và snapshot của checkpoint đó**, không lấy đáp án tháng 10 để xác nhận tháng 11.
11. Kiểm tra công thức lỗi, Pivot/PivotChart, quyền, nguồn liên kết và bản xuất; kiểm tra **khả năng mở lại** với tài khoản vận hành thật theo quy trình.
12. Để người có thẩm quyền quyết định **bản phục hồi chỉ là chế độ tạm** hay là bản sẽ được phân phối. Nếu tạm, thông báo kỳ cuối được xác minh và dữ liệu chưa sẵn sàng.
13. Sửa nguyên nhân gốc tại nguồn/quy trình (như append trùng), dựng **candidate mới từ baseline sạch**, nạp lại tháng mới, đối soát theo G1–G7.
14. Phát hành **release mới có version khác** (ví dụ v1.5.1) sau APPROVED; lập quan hệ `replaces/revokes` với bản sai, cập nhật nơi truy cập bản hiện hành, thu hồi bản lỗi trong phạm vi có thể.
15. Xác nhận người nhận đã có bản mới, log thông báo và đóng sự cố khi bộ tiêu chí khôi phục đạt.

### 14.4. Vì sao không nên coi Version History là toàn bộ kế hoạch rollback?

Các nền tảng lưu tệp như OneDrive/SharePoint có thể có **lịch sử phiên bản**, giúp xem hoặc khôi phục một số bản trước **tùy cấu hình, quyền và chính sách lưu giữ**. Nhưng:

- Lịch sử file không bảo đảm **snapshot database/CSV, query và credentials** cũ vẫn còn.
- Khôi phục tệp không xác nhận bộ lọc Pivot, tài khoản người đọc hay **PDF đã gửi** được thu hồi.
- Nếu nhiều người sửa đồng thời, phải xác định **revision nào thực sự đã được duyệt**, không chỉ revision có timestamp gần nhất.
- Nếu chính sách retention/backup không bảo đảm điểm cần thiết, phải có **bản lưu độc lập đã thử khôi phục** theo quy định.

Do đó **restore thành công = file đọc được + nguồn đúng mốc + kết quả đối soát + phạm vi quyền và thông báo phù hợp**, không chỉ thao tác “Restore” trả success.

## 15. Kiểm soát phiên bản, thay đổi và bằng chứng kiểm toán

### 15.1. Version, snapshot và rule version phải là ba trường riêng

| Trường | Ví dụ | Khi nào đổi? |
|---|---|---|
| `workbook_version` | `v1.4.0`, `v1.5.0`, `v1.5.1` | Cấu trúc/bản phát hành thay đổi theo chính sách version |
| `source_snapshot_id` | `S-2026-12-01-0600-ICT` | Dữ liệu đầu vào được chốt ở mốc khác |
| `rule_version` | `kpi_completed_orders_v3` | Định nghĩa/KPI/quy tắc chọn bản ghi thay đổi |
| `refresh_run_id` | `R-2026-12-01-01` | Mỗi lần chạy cập nhật hoặc kiểm tra được ghi nhận |
| `release_status` | DRAFT/VERIFIED/APPROVED/REVOKED | Quyền công bố/trạng thái chất lượng thay đổi |

Quy ước version trong bảng chỉ là **ví dụ**, không bắt buộc phải dùng Semantic Versioning cho Excel. Nếu tổ chức dùng mã phát hành theo ngày, vẫn phải có **định danh duy nhất, trạng thái và quan hệ kế thừa**.

### 15.2. Mẫu changelog có thể tái lập

| Release/run | Thay đổi | Nguồn | KPI đã đối soát | Quyết định |
|---|---|---|---|---|
| v1.4.0 / R-OLD | Baseline tới 10/2026 | S-2026-11-01-0600-ICT | 4 COMPLETED; 1.000.000 VND | APPROVED |
| v1.5.0-candidate / R-BAD | Append tháng 11 hai lần một dòng SO-007 | S-2026-12-01-0600-ICT (nạp sai) | 9 COMPLETED; 2.000.000 VND | FAILED; không phát hành |
| v1.5.0 / R-GOOD | Nạp đúng tháng 11 | S-2026-12-01-0600-ICT | 8 COMPLETED; 1.600.000 VND | Chỉ APPROVED sau G1–G7 |

Đây là **hai nhánh giả lập cho mục đích học**, không có nghĩa cùng lúc cả bản candidate sai lẫn bản sửa đều được phê duyệt. Nếu bản sai **đã thực sự được phát hành**, dòng đó cần có **release ID riêng, thời điểm PUBLISHED và dấu REVOKED**, rồi bản thay thế dùng version mới như v1.5.1.

**Không sửa changelog để làm như chưa từng có lần chạy lỗi.** Log sự cố giúp phân biệt lỗi dữ liệu, lỗi công thức và lỗi quy trình khi kiểm toán.

### 15.3. Log vận hành nên ghi những trường nào?

~~~text
run_id
workbook_version_before / workbook_version_candidate
source_snapshot_id / source_cutoff / rule_version
input_file_id_or_hash / query_refresh_result
operator / started_at / finished_at
raw_row_count / unique_key_count / status_counts
total_completed_vnd / new_period_completed_vnd
checks_passed / checks_failed / exceptions
approval_owner / approval_status / approved_at
published_artifact_id / published_at
rollback_point / incident_id / resolution
~~~

Chỉ lưu dữ liệu đủ để truy vết theo **chính sách bảo mật và thời gian lưu giữ**; không sao chép toàn bộ PII hoặc bí mật truy cập vào log phát hành. Mốc thời gian nên dùng định dạng **ISO 8601 có timezone** để tránh nhầm ngày giữa Việt Nam và nguồn UTC.

## 16. Hướng dẫn cập nhật/khôi phục trong gói bàn giao: mẫu ngắn cho người tiếp nhận

Phần hướng dẫn người vận hành nên đủ cụ thể để một nhân sự khác làm theo **mà không hỏi tác giả**. Mẫu dưới đây phù hợp với tình huống mục 5, nhưng tên đường dẫn/tài khoản phải được đơn vị thay bằng dữ liệu thật:

~~~text
BÁO CÁO: sales_completed_orders
ĐỊNH NGHĨA: Sum amount_vnd cho order_id duy nhất, status COMPLETED,
            theo tháng order_date_local ở giờ Việt Nam.

BASELINE: v1.4.0, snapshot S-2026-11-01-0600-ICT.
KỲ MUỐN BỔ SUNG: 2026-11, snapshot S-2026-12-01-0600-ICT.

TRƯỚC KHI CHẠY:
  - Đối chiếu tên và snapshot nguồn, kiểm tra đủ quyền.
  - Giữ bản v1.4.0 APPROVED bất biến; tạo candidate mới.
  - Chọn đúng quy trình REPLACE full snapshot hoặc APPEND delta.

CẬP NHẬT:
  - Nạp nguồn vào tblOrders/Power Query theo hướng dẫn nguồn.
  - Xác nhận 11 dòng, 11 mã duy nhất, ngày/tiền/status hợp lệ.
  - Refresh nguồn -> model/cache -> Pivot/PivotChart; xác nhận hoàn tất.
  - Kiểm tra bộ lọc COMPLETED và tháng 2026-11.

ĐIỀU KIỆN PASS:
  - COMPLETED 8; CANCELLED 1; PENDING 2.
  - Tổng 1.600.000 VND; tháng 11 là 600.000 VND.
  - CH-BAC 850.000, CH-NAM 750.000, CH-MOI 0 (Count 1).
  - Phiên bản, snapshot, PDF, quyền và manifest khớp.

NẾU FAIL:
  - STOP/không phát hành.
  - Giữ candidate lỗi và log, gửi incident cho người chịu trách nhiệm.
  - Mở v1.4.0 đã duyệt ở bản kiểm thử, xác nhận 1.000.000 VND,
    không ghi nhãn là số đã gồm tháng 11.
  - Sửa nguồn/nguyên nhân; dựng bản mới; chạy lại G1-G7; xin duyệt.

NẾU BẢN SAI ĐÃ GỬI:
  - Báo người phê duyệt; đánh dấu REVOKED; gửi cảnh báo người nhận.
  - Thu hồi/đính chính file và PDF khi có thể.
  - Phát hành release mới chỉ sau QA/APPROVED với version mới.
~~~

Đoạn trên là **mẫu runbook**, không phải lệnh tự động. Với hệ thống có nhiều nguồn hoặc xử lý nhạy cảm, runbook phải kèm sơ đồ phụ thuộc, thứ tự làm mới, chính sách backup và **cách liên hệ người có quyền** thực hiện bước rollback.

## 17. Quyền truy cập, thông tin nhạy cảm và rủi ro khi chuyển giao

### 17.1. Phân biệt quyền xem với quyền sửa

- **Người đọc báo cáo:** chỉ cần xem bản APPROVED và số đúng phạm vi. Cấp read-only nếu phù hợp.
- **Người vận hành:** cần quyền nạp dữ liệu/refresh bản candidate, nhưng không nhất thiết cần quyền sửa release lịch sử.
- **Người phê duyệt:** quyền duyệt hoặc thu hồi release, không nhất thiết phải có mật khẩu DB trong workbook.
- **Người khôi phục:** cần đọc backup và thao tác theo quy trình sự cố, được kiểm soát/audit.

**Ẩn sheet, dùng Protect Sheet hoặc ẩn Pivot item không phải cơ chế bảo mật cho dữ liệu nhạy cảm.** Nếu phải giới hạn theo cửa hàng/người dùng, quản lý quyền ở nguồn/kết nối hoặc tạo bản phân phối đã loại bỏ dữ liệu ngoài quyền; kiểm tra cả sheet ẩn, Data Model, Power Query, cache, file xuất và external links.

### 17.2. Các điểm phải kiểm tra trước khi gửi workbook

1. **External links và kết nối:** không trỏ tới file cá nhân, thư mục dùng chung quá rộng hoặc máy tác giả.
2. **Credentials/secrets:** không để token, mật khẩu, chuỗi kết nối có bí mật trong cell, VBA, Power Query source text hoặc file hướng dẫn.
3. **Macro/VBA và add-in:** nếu có, cần nguồn tin cậy, phê duyệt chức năng và mô tả ảnh hưởng khi refresh; không bật macro không rõ nguồn chỉ để workbook chạy.
4. **PII và dữ liệu nhạy cảm:** kiểm tra cả bản ẩn, comments, bản tạm, dữ liệu cache, Pivot drill-through, file PDF/CSV và lịch sử chia sẻ.
5. **Metadata:** tên tác giả, đường dẫn local, tên file nguồn trong Properties/Connections có thể lộ bối cảnh; rà soát theo quy định công ty.
6. **Phân phối:** gửi link đến bản quản lý thay vì nhiều bản đính kèm khó thu hồi; quyền truy cập phải được xác minh bằng tài khoản có mức quyền tương ứng.

Một file được mã hóa hoặc đặt mật khẩu không thay thế việc **đối soát số liệu**; ngược lại một workbook có KPI chính xác nhưng **lộ dữ liệu ngoài quyền** cũng phải bị chặn phát hành.

## 18. Lưu ý khi bàn giao liên quan Power BI, Tableau, Looker

Một workbook có thể là **nguồn kiểm tra độc lập**, bảng nhập điều hành hoặc đầu vào cho BI khác. Đối chiếu với các nền tảng nên thực hiện theo **hợp đồng chỉ số**, không giả định thao tác Excel áp dụng nguyên xi.

| Bối cảnh | Yêu cầu bàn giao tương đương | Rủi ro phải phát hiện |
|---|---|---|
| **Excel + Power Query** | Danh sách query, nguồn, nơi Load, version, snapshot, trình tự Refresh | Query nạp thất bại nhưng Pivot vẫn giữ cache cũ |
| **Excel Table + PivotTable** | Tên Table, vùng nguồn, field layout, Sum/Count, filter, số tổng | Dòng mới ngoài Table hoặc bộ lọc giữ kỳ cũ |
| **Power BI** | Semantic model/measure, thời điểm refresh, quyền RLS, report version và nguồn chuẩn | Dataset đã refresh nhưng report còn filter sai kỳ; workbook Excel chỉ đối soát khác snapshot |
| **Tableau** | Workbook/datasource/extract version, filter, quyền, lịch làm mới | Extract cũ, trường ngày khác hoặc quyền khác |
| **Looker** | Định nghĩa measure/Explore, nguồn dữ liệu, bộ lọc, cache và quyền | Đổi grain/Join gây nhân dòng hoặc dashboard dùng định nghĩa KPI khác |

**Chỉ so hai tổng khi cùng kỳ, cùng cutoff, cùng trạng thái đơn, cùng đơn vị và cùng grain.** Nếu Excel tính theo `order_date_local`, còn nguồn khác tính theo `completed_at`, tháng 11 có thể khác dù các công thức đều thực hiện đúng theo định nghĩa riêng.

Một bản phát hành Excel không tự mang theo quyền RLS của Power BI, filter truy vấn của Tableau hay LookML. Khi giao dữ liệu, **xác minh lại quyền ở môi trường đích**, đặc biệt nếu người đọc có thể tải xuống dữ liệu chi tiết.

## 19. Lỗi bàn giao thường gặp và cách phòng ngừa

| Lỗi | Tại sao nguy hiểm? | Biện pháp phòng ngừa |
|---|---|---|
| Gửi `final_v3.xlsx` không manifest | Không biết kỳ, nguồn, quy tắc hoặc người duyệt | Lưu version + snapshot + cutoff + status + test evidence |
| Backup và bản phát hành lưu chung, cùng quyền sửa | Dễ ghi đè cả bản dự phòng | Bảo vệ baseline, tách quyền và thử restore |
| Copy phiên bản đã duyệt rồi cập nhật trực tiếp | Mất khả năng so sánh trước/sau | Dùng candidate riêng, promote sau QA |
| Bấm Refresh All rồi lập tức gửi PDF | Query nền có thể chưa xong, Pivot/chart còn cũ | Kiểm tra từng nguồn đã hoàn tất và export sau QA |
| Nạp lại full snapshot bằng append | Nhân bản giao dịch cũ, thổi phồng tổng | Quy định replace/delta, kiểm tra khóa và idempotency |
| Chỉ kiểm tra Grand Total | Sai số giữa cửa hàng/tháng có thể triệt tiêu | So từng tháng/cửa hàng, Count và Sum |
| Đổi dữ liệu sai thành 0 bằng IFERROR | Che lỗi thành số có vẻ hợp lệ | Giữ trạng thái lỗi và chặn phát hành |
| Nhìn tổng bằng 0 rồi kết luận không có đơn | Không phân biệt đơn hoàn tất 0 VND với không có dòng | Dùng Count và kiểm tra mã/status |
| Hash đúng nhưng source snapshot khác | File giống byte không đồng nghĩa dữ liệu hiện tại đúng | Manifest cả hash, snapshot và rule version |
| Restore workbook rồi Refresh với nguồn sai | Có thể tái gây lỗi ngay trên bản phục hồi | Khóa nguồn/snapshot, kiểm tra phụ thuộc trước khi Refresh |
| Rollback bản cũ rồi vẫn ghi nhãn tháng mới | Người nhận tin số cũ là số đầy đủ | Nêu `last_verified_period` và `current_period_blocked` |
| Thu hồi file nội bộ nhưng không thông báo PDF đã gửi | Người dùng vẫn quyết định trên số sai | Incident communication và reissue rõ version |
| Đổi layout Pivot/chart nhưng dùng QA cũ | Bản xuất có thể khác bản đã kiểm tra | Re-test những phần bị tác động, lưu evidence mới |
| Giao file có sheet ẩn chứa dữ liệu ngoài quyền | Có nguy cơ lộ thông tin | Kiểm tra dữ liệu trong file, quyền nguồn và cách phân phối |
| Không có người chịu trách nhiệm restore | Sự cố xảy ra nhưng không ai được phép xử lý | Giao owner, backup owner, escalation và bài thử phục hồi |

## 20. Tiêu chí chấp nhận (AC) cho gói bàn giao

Các AC sau dùng bộ số mục 5–6 và tình huống sự cố mục 13; ca kiểm thử lỗi được chạy trên **bản thử**, không phá bản phát hành.

| Mã | Tình huống kiểm thử | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Mở gói `v1.4.0` đã duyệt | Có manifest, snapshot tới tháng 10, 6 dòng, 4 COMPLETED, **1.000.000 VND** |
| **AC-02** | Gói candidate v1.5.0 sau nạp đúng nguồn tháng 11 | Có **11 dòng thô**, **11 order_id duy nhất**, phạm vi `Data!A1:F12` nếu dùng Table ở đúng bố cục mẫu |
| **AC-03** | Đếm trạng thái của candidate | **8 COMPLETED, 2 PENDING, 1 CANCELLED**; tổng 11 |
| **AC-04** | Đối soát KPI theo tháng | Tháng 10 **1.000.000**, tháng 11 **600.000 VND**, toàn kỳ **1.600.000 VND** |
| **AC-05** | Đối soát KPI theo cửa hàng | CH-BAC **850.000**, CH-NAM **750.000**, CH-MOI **0 VND**; tổng bằng 1.600.000 |
| **AC-06** | Đơn SO-010 COMPLETED có số tiền 0 | Count CH-MOI **1**, Sum **0**, không phân loại `NO_ROWS` |
| **AC-07** | Đơn SO-009 là điều chỉnh âm hợp lệ theo ví dụ | Giữ **−50.000 VND** trong tháng 11; không loại đơn âm tùy tiện |
| **AC-08** | Nhận snapshot mới chứa cả kỳ tháng 10–11 và chạy sai APPEND | Phát hiện khóa trùng/đếm lặp, **BLOCKED**; không phát hành |
| **AC-09** | Nạp riêng SO-007 thêm lần nữa | Phát hiện 12 dòng, 9 COMPLETED, tổng sai **2.000.000 VND** thay vì 1.600.000 |
| **AC-10** | Chạy quy trình hai lần với cùng snapshot hợp lệ | Không tăng dòng/kết quả; vẫn 11 dòng, 8 COMPLETED, 1.600.000 VND |
| **AC-11** | Power Query lỗi nhưng Pivot còn giá trị từ cache cũ | Trạng thái `NOT_REFRESHED/BLOCKED`, không cấp APPROVED |
| **AC-12** | Pivot dùng `status=All` làm tổng 1.870.000 VND | Phát hiện sai filter; KPI phải là **1.600.000 VND** |
| **AC-13** | PivotChart/PDF sau refresh | Có tháng 11, cửa hàng mới, đơn vị VND, filter, số đúng và bản xuất thuộc đúng version |
| **AC-14** | Manifest thiếu snapshot, owner hoặc test evidence | Không cho `APPROVED/PUBLISHED` cho đến khi đủ metadata/bằng chứng |
| **AC-15** | Kiểm tra hash của đúng workbook đã đóng sau phê duyệt | Hash trùng bản manifest; không tự coi hash là bằng chứng KPI |
| **AC-16** | Thử restore v1.4.0 tại vị trí tách biệt | File mở được, nguồn phù hợp, **6/4/1.000.000 VND**, và nhãn dữ liệu **tới tháng 10** |
| **AC-17** | Candidate sai **chưa phát hành** | Chặn candidate; giữ release cũ, bảo tồn log và dựng candidate sạch |
| **AC-18** | Bản sai **đã được gửi cho người dùng** | Ghi `REVOKED`, cảnh báo phạm vi ảnh hưởng, thu hồi/đính chính bản xuất và phát hành mới sau QA |
| **AC-19** | Thử mở file với tài khoản ít quyền hơn | Không lộ mã/tiền ngoài quyền qua sheet, cache, kết nối, xuất file hoặc metadata nhạy cảm |
| **AC-20** | Người tiếp nhận dùng runbook trên bản test, không hỏi tác giả | Biết nguồn, thứ tự refresh, PASS criteria, STOP, backup/rollback owner và cách báo sự cố |
| **AC-21** | Dựng bản mới từ nguồn snapshot, rule version và workbook version đã ghi | Tái lập số theo tháng/cửa hàng; không cần sửa tay Grand Total |
| **AC-22** | Đổi nguồn/kỳ/quy tắc hoặc thêm trạng thái mới | Đánh giá phạm vi thay đổi, chạy lại test liên quan, không dùng PASS cũ vô điều kiện |

**Bằng chứng tối thiểu cho mỗi AC:** ID test, điều kiện đầu vào, tên workbook, snapshot, bộ lọc, kết quả kỳ vọng, kết quả thực, PASS/FAIL/BLOCKED, người kiểm tra và bằng chứng tái hiện. AC-08, AC-09, AC-11, AC-12, AC-17, AC-18 là **negative tests**; PASS nghĩa là **phát hiện, ngăn hoặc xử lý đúng lỗi**, không phải chấp nhận số sai.

## 21. Bài tập độc lập: bàn giao báo cáo dịch vụ sau tháng 09

**Bộ dữ liệu mới**, không cộng với SO-001…SO-011. Nhóm dịch vụ có workbook `service_orders.xlsx` chứa Table `tblService`. KPI là tổng `amount_vnd` của **đơn `COMPLETED` theo tháng `order_date_local`**; mọi mã là duy nhất tại snapshot hợp lệ, tiền VND, ngày thực.

### 21.1. Phiên bản cũ v2.0.0: hết tháng 08/2026

| order_id | Tháng | branch_id | status | amount_vnd (VND) |
|---|---|---|---|---:|
| Q-01 | 2026-08 | BR-A | COMPLETED | 200.000 |
| Q-02 | 2026-08 | BR-B | COMPLETED | 150.000 |
| Q-03 | 2026-08 | BR-A | PENDING | 70.000 |
| Q-04 | 2026-08 | BR-B | COMPLETED | **0** |
| Q-05 | 2026-08 | BR-A | CANCELLED | 0 |

### 21.2. Dữ liệu tháng 09/2026 đề xuất cho v2.1.0

| order_id | Tháng | branch_id | status | amount_vnd (VND) |
|---|---|---|---|---:|
| Q-06 | 2026-09 | BR-A | COMPLETED | 180.000 |
| Q-07 | 2026-09 | **BR-C** | COMPLETED | 120.000 |
| Q-08 | 2026-09 | BR-B | COMPLETED | **−20.000** |
| Q-09 | 2026-09 | BR-C | PENDING | 60.000 |

Giả định Q-08 là điều chỉnh giảm hợp lệ có khóa riêng, được chủ KPI cho phép tính. Snapshot mới `S-2026-10-01-0600-ICT`. Trong bài này nguồn mới là **incremental delta 4 dòng** và bản cũ có **5 dòng**; nếu hệ thống thay bằng full snapshot, người học phải chọn **REPLACE**, không APPEND delta thêm lần nữa.

**Yêu cầu:**

1. Tính số dòng, số đơn COMPLETED/PENDING/CANCELLED, tiền KPI và tiền thô của **v2.0.0**.
2. Tính số dòng, số đơn hợp lệ và giá trị tháng 09 cùng tổng **v2.1.0**; đối soát theo BR-A/BR-B/BR-C.
3. Giả sử người vận hành vô tình append lại Q-06 một lần: số dòng và KPI sai thành bao nhiêu? Phép kiểm thử nào phát hiện?
4. Lập một **manifest tối thiểu** cho bản v2.1.0 theo snapshot nêu trên, không tự bịa hash hoặc tên người duyệt.
5. Viết runbook **ít nhất 8 bước** từ backup v2.0.0, nạp delta, refresh và đối soát đến phê duyệt.
6. Nếu bản sai **chưa phát hành**, chọn cách xử lý và mốc khôi phục. Nếu bản sai **đã gửi**, cần thêm hành động nào?
7. Nêu ít nhất **ba AC**: số 0 hợp lệ, khóa trùng và khả năng khôi phục bản cũ không bị gắn nhãn tháng 09.

### 21.3. Gợi ý tự đối chiếu và lời giải

**Trước cập nhật — v2.0.0:**

- Dòng thô **5**, trong đó **3 COMPLETED, 1 PENDING, 1 CANCELLED**.
- KPI COMPLETED = `200.000 + 150.000 + 0 = 350.000 VND`.
- Tổng thô = `350.000 + 70.000 = 420.000 VND`.
- Q-04 trị giá **0** nhưng vẫn là một đơn hoàn tất.

**Sau cập nhật đúng — v2.1.0:**

- Dòng thô **9**, mã duy nhất **9**; **6 COMPLETED, 2 PENDING, 1 CANCELLED**.
- KPI tháng 09 = `180.000 + 120.000 − 20.000 = 280.000 VND`, **3 đơn**.
- KPI toàn kỳ = `350.000 + 280.000 = 630.000 VND`, **6 đơn**.
- Tổng thô mọi trạng thái = `420.000 + 180.000 + 120.000 − 20.000 + 60.000 = 760.000 VND`.
- Theo chi nhánh: **BR-A 380.000 VND (2 đơn)**; **BR-B 130.000 VND (3 đơn, gồm Q-04 bằng 0)**; **BR-C 120.000 VND (1 đơn)**. Tổng **630.000 VND/6 đơn**.

**Nếu append Q-06 hai lần:**

\[
\text{Dòng thô}=10,\quad
\text{COMPLETED}=7,\quad
\text{KPI sai}=630000+180000=810000\ \text{VND}
\]

Tháng 09 bị thổi thành **460.000 VND** thay vì 280.000. Test `COUNTIF` theo `order_id` thấy **Q-06 có 2 lần**, `unique_ids=9` nhưng `raw_rows=10`, đồng thời tổng vượt kỳ vọng **180.000 VND**. Candidate phải **FAIL/BLOCKED**, không sửa số Pivot bằng tay.

**Bản manifest v2.1.0 tối thiểu** cần `report_id=service_orders`, `workbook_version=v2.1.0`, `source_snapshot_id=S-2026-10-01-0600-ICT`, `report_period=2026-08..2026-09`, `rule_version` thực tế, `raw_rows=9`, `completed_orders=6`, `completed_value_vnd=630000`, `new_month_value_vnd=280000`, người kiểm tra/phê duyệt thực tế, nơi backup v2.0.0, mã test và hash thật khi có file chính thức. **Không ghi APPROVED** nếu chưa được duyệt.

**Runbook gợi ý:** (1) xác nhận nguồn/kỳ, (2) khóa và thử đọc backup v2.0.0, (3) tạo candidate, (4) nạp đúng 4 dòng delta một lần, (5) kiểm tra khóa/kiểu/tháng và nguồn Table, (6) Refresh truy vấn/Pivot, (7) so `9/6/630000` và tháng 09 `280000`, (8) kiểm tra biểu đồ, file xuất và quyền, (9) lưu manifest/test, (10) xin duyệt rồi công bố.

**Khôi phục:** nếu candidate lỗi chưa công bố, giữ v2.0.0 là bản APPROVED cuối, chỉ có **tháng 08** và KPI **350.000 VND**, sửa nguyên nhân rồi dựng lại v2.1.0. Nếu bản sai đã phát hành, thêm **REVOKED/đính chính thông báo**, xác định người nhận, lưu chứng cứ lỗi và chỉ phân phối bản thay thế có version mới sau QA/APPROVED. Ví dụ các AC học viên có thể viết:

- `AC-ZERO`: Q-04 `COMPLETED`, **Count 1 / Sum 0**, không phải NO_ROWS.
- `AC-DUP`: chạy lặp delta làm Q-06 xuất hiện hai lần → **BLOCKED**, không phát hành 810.000 VND.
- `AC-ROLLBACK`: restore v2.0.0 đọc được, cho **5 dòng, 3 COMPLETED, 350.000 VND**, nhãn cuối kỳ **2026-08**, không giả làm số tới 2026-09.

## 22. Checklist trước khi kết thúc bàn giao

- [ ] Tài liệu ghi rõ **phiên bản, snapshot, cutoff, kỳ, đơn vị và định nghĩa KPI**?
- [ ] Có **workbook đã duyệt bất biến** và candidate tách riêng, không có nhiều bản “final” không rõ trạng thái?
- [ ] Có **manifest và bằng chứng kiểm tra** đủ để người khác tái lập kết quả?
- [ ] Đã mô tả nguồn/query, Excel Table, Data Model/Pivot, các liên kết ngoài và người có quyền truy cập?
- [ ] Tháng mới đã thực sự vào nguồn, Table đã mở rộng, query/cache/Pivot đã Refresh hoàn tất?
- [ ] Đã kiểm tra cột công thức, khóa duy nhất, kiểu ngày, số tiền, trạng thái và dữ liệu đến muộn?
- [ ] Đã đối soát **dòng thô, Count, Sum, theo tháng, theo cửa hàng và Grand Total** với đáp án độc lập?
- [ ] Có ca kiểm thử số **0 hợp lệ**, điều chỉnh âm hợp lệ, status PENDING và khóa trùng?
- [ ] Không dùng `IFERROR(...,0)` để che lỗi hoặc chỉnh tay Pivot/Grand Total cho khớp?
- [ ] Đã kiểm tra slicer/filter, PivotChart, đơn vị, bản xuất PDF/ảnh và tính nhất quán giữa công cụ BI?
- [ ] Có cổng `FAILED/BLOCKED/APPROVED`, người kiểm tra độc lập và người ký duyệt?
- [ ] Gói bàn giao hướng dẫn **đúng trình tự cập nhật**, địa điểm nạp, tiêu chí PASS và điều kiện STOP?
- [ ] Backup có mốc rõ, **thực sự mở được** và có thể restore cả nguồn/quy tắc cần thiết?
- [ ] Đã mô tả rollback **trước và sau phát hành**, quy trình thu hồi thông báo và phát hành phiên bản thay thế?
- [ ] Đã phân biệt **bản khôi phục cũ** với **bản mới đủ dữ liệu tháng đang báo cáo**?
- [ ] Đã bảo đảm quyền xem/sửa, không lộ secrets, PII, sheet ẩn, cache hay file xuất ngoài phạm vi?
- [ ] Có log refresh, incident, phiên bản, hash thực, trạng thái, người phụ trách và đường dẫn báo sự cố?
- [ ] Người tiếp nhận có thể **chạy thử cập nhật và khôi phục** trên bản kiểm thử không cần hỏi tác giả?

**Ghi nhớ:** Một bảng tính được kiểm tra chỉ trở thành **sản phẩm BI có thể bàn giao** khi người nhận biết **bản nào đã duyệt, dữ liệu nào tạo ra con số, cập nhật ở đâu, kiểm tra bằng gì và khôi phục về đâu nếu sai**. **Backup không thay thế đối soát, Refresh không thay thế nghiệm thu, và rollback không biến số cũ thành số mới.** Giao đủ gói bằng chứng, runbook và trách nhiệm khôi phục giúp báo cáo tiếp tục đáng tin cả sau khi người tạo ban đầu không còn trực tiếp vận hành.
