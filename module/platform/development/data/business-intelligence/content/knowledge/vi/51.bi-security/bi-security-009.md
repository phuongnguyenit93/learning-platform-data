# Quản lý thời hạn lưu dữ liệu và yêu cầu tuân thủ liên quan

> **Chương:** Bảo mật  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao dữ liệu BI cần thời hạn lưu giữ và quy tắc xử lý khi hết hạn.
- Lập danh mục dữ liệu theo nguồn, mục đích, chủ sở hữu, độ nhạy cảm và nơi lưu trữ.
- Xây dựng retention schedule dựa trên mục đích nghiệp vụ, nghĩa vụ pháp lý và hợp đồng.
- Phân biệt lưu trữ, ẩn danh, giả danh, hạn chế xử lý và xóa dữ liệu.
- Xác định cách áp dụng thời hạn lưu giữ cho raw data, staging, warehouse, mart, semantic model, extract, cache, export và bản sao.
- Xử lý yêu cầu truy cập, chỉnh sửa, hạn chế hoặc xóa dữ liệu cá nhân theo quy trình được phê duyệt.
- Áp dụng legal hold khi dữ liệu cần được bảo toàn cho kiểm toán, tranh chấp hoặc điều tra.
- Thiết kế việc xóa dữ liệu có kiểm chứng, kể cả bản sao, backup và dữ liệu dẫn xuất.
- Lưu bằng chứng tuân thủ mà không thu thập thêm dữ liệu nhạy cảm không cần thiết.
- Kiểm thử lịch hết hạn, ngoại lệ, xóa, khôi phục và quyền truy cập.

## 2. Vì sao BI phải quản lý thời hạn lưu dữ liệu?

Hệ thống BI thường tạo nhiều bản sao dữ liệu để phục vụ phân tích: dữ liệu nguồn, vùng landing, staging, warehouse, data mart, semantic model, extract, cache, file Excel, bản xuất PDF/CSV và bản gửi qua email. Một bản ghi có thể tồn tại ở nhiều nơi sau khi mục đích sử dụng ban đầu đã kết thúc.

Lưu dữ liệu vô thời hạn làm tăng:

- Rủi ro truy cập trái phép và phạm vi ảnh hưởng khi xảy ra sự cố.
- Chi phí lưu trữ, backup, xử lý và quản trị.
- Khả năng sử dụng dữ liệu sai mục đích hoặc vượt phạm vi đã thông báo.
- Khối lượng phải tìm kiếm, rà soát và cung cấp khi có yêu cầu của chủ thể dữ liệu hoặc cơ quan có thẩm quyền.
- Khó khăn khi bảo đảm dữ liệu đã hết hạn được xóa khỏi các bản sao và hệ thống dẫn xuất.

Ngược lại, xóa quá sớm có thể làm mất chứng từ, lịch sử giao dịch, bằng chứng kiểm toán hoặc dữ liệu cần giữ theo hợp đồng và quy định áp dụng.

Mục tiêu là giữ đúng dữ liệu, đúng mục đích, đúng thời hạn và đúng phạm vi; sau đó xóa, ẩn danh hoặc hạn chế xử lý theo chính sách đã được phê duyệt.

### 2.1. Không có một thời hạn chung cho mọi dữ liệu

Thời hạn lưu giữ phụ thuộc vào:

- Loại dữ liệu và mục đích xử lý.
- Vai trò của tổ chức: bên kiểm soát, bên xử lý hoặc vai trò khác theo luật áp dụng.
- Quốc gia/vùng lãnh thổ và lĩnh vực hoạt động.
- Nghĩa vụ thuế, kế toán, tài chính, lao động, ngành nghề hoặc kiểm toán.
- Hợp đồng với khách hàng, đối tác và nhà cung cấp.
- Tranh chấp, điều tra hoặc legal hold.
- Khả năng ẩn danh để giữ số liệu thống kê mà không cần giữ định danh cá nhân.

Không lấy một con số năm áp dụng cho toàn bộ kho dữ liệu. Phải có retention schedule được Legal/Compliance và chủ sở hữu nghiệp vụ phê duyệt.

## 3. Phạm vi dữ liệu trong hệ thống BI

Một chính sách chỉ áp dụng ở database chính là chưa đủ. Hãy lập bản đồ dữ liệu qua toàn bộ vòng đời.

| Lớp | Ví dụ | Câu hỏi lưu giữ |
|---|---|---|
| Source system | ERP, CRM, POS, HR | Nguồn gốc và thời hạn chính thức là gì? |
| Landing/raw | File/API payload nguyên gốc | Cần giữ bao lâu để đối soát hoặc nạp lại? |
| Staging | Batch tạm theo run_id | Khi nào được dọn sau khi xử lý? |
| Warehouse | Fact, dimension, history | Thời hạn theo mục đích phân tích và nghĩa vụ lưu hồ sơ? |
| Data mart | Sales, Finance, Customer mart | Có chứa dữ liệu cá nhân hoặc dữ liệu dẫn xuất không? |
| Semantic model | Dataset, model, Explore | Có bản sao dữ liệu hoặc extract không? |
| Extract/cache | Extract, PDT, query cache | Khi nào refresh, expire hoặc invalidate? |
| Report/dashboard | Filter, bookmark, scheduled report | Có lưu trạng thái hoặc dữ liệu cá nhân không? |
| Export | CSV, XLSX, PDF, image | Ai tải xuống và nơi lưu bản sao? |
| Communication | Email, chat, ticket, shared drive | Báo cáo gửi đi còn tồn tại ở đâu? |
| Backup/archive | Snapshot, backup, cold storage | Chu kỳ hết hạn và phục hồi được kiểm soát ra sao? |
| Logs/telemetry | Query log, access log, audit | Có ghi PII hoặc token không, giữ bao lâu? |

### 3.1. Data lineage giúp thực thi retention

Data lineage cho biết dữ liệu đi từ nguồn nào đến bảng, model, report và bản xuất nào. Khi một dataset hết hạn hoặc có yêu cầu xóa, lineage giúp xác định hệ thống và chủ sở hữu cần hành động.

Với mỗi tài sản dữ liệu, ghi tối thiểu:

- Tên dataset/table/report và định danh ổn định.
- Nguồn upstream và các hệ thống downstream.
- Chủ sở hữu dữ liệu và người vận hành.
- Mục đích sử dụng và nhóm người dùng.
- Phân loại dữ liệu.
- Retention rule và ngày hết hạn dự kiến.
- Cơ chế xóa, archive hoặc anonymize.
- Vị trí backup và nhà cung cấp liên quan.

Không thể chứng minh đã xóa đầy đủ nếu tổ chức không biết dữ liệu đã được sao chép đến đâu.

## 4. Phân loại dữ liệu trước khi đặt thời hạn

Phân loại giúp chọn biện pháp bảo vệ và thời hạn phù hợp. Tên phân loại có thể khác giữa các tổ chức; điều quan trọng là có định nghĩa, ví dụ và chủ sở hữu.

| Nhóm | Ví dụ trong BI | Hướng xử lý |
|---|---|---|
| Public | Số liệu tổng hợp đã duyệt công khai | Lưu theo mục đích xuất bản |
| Internal | KPI vận hành nội bộ | Giới hạn người dùng nội bộ |
| Confidential | Doanh thu theo khách hàng, giá hợp đồng | Quyền chặt, audit và retention rõ |
| Restricted | PII nhạy cảm, dữ liệu nhân sự, định danh tài chính | Giảm thu thập, giới hạn truy cập và thời hạn nghiêm ngặt |
| Derived/aggregated | Tổng Sales theo tháng/khu vực | Đánh giá khả năng nhận diện ngược và mục đích lưu giữ |

### 4.1. Nhận diện dữ liệu cá nhân trong báo cáo

Một báo cáo có thể chứa dữ liệu cá nhân ngay cả khi không hiển thị tên. Ví dụ:

- Customer ID có thể liên kết lại với hồ sơ khách hàng.
- Email hoặc số điện thoại trong bảng export.
- Địa chỉ, vị trí hoặc lịch sử mua hàng chi tiết.
- Dữ liệu nhân viên theo cửa hàng hoặc ca làm.
- Tổ hợp thuộc tính có thể nhận diện một cá nhân trong nhóm nhỏ.

Pseudonymization (giả danh) thay định danh trực tiếp bằng mã khác nhưng vẫn có thể liên kết lại nếu giữ bảng ánh xạ. Dữ liệu giả danh vẫn cần được bảo vệ như dữ liệu cá nhân khi có khả năng tái nhận diện.

Anonymization (ẩn danh) chỉ phù hợp khi không còn khả năng nhận diện hợp lý bằng phương tiện có thể sử dụng. Bỏ cột tên chưa đủ để kết luận dữ liệu đã ẩn danh.

### 4.2. Data minimization

Chỉ thu thập và giữ các trường cần thiết cho mục đích đã xác định. Nếu báo cáo doanh thu theo tháng chỉ cần Customer Segment, không nhất thiết phải đưa email hoặc số điện thoại vào mart.

Giảm dữ liệu ngay từ thiết kế model sẽ làm giảm số bản sao, phạm vi quyền và công việc xóa sau này.

## 5. Xây dựng retention schedule

Retention schedule là bảng quy định loại dữ liệu nào được giữ bao lâu, tính từ mốc nào, ai chịu trách nhiệm và hết hạn thì xử lý ra sao.

### 5.1. Các trường bắt buộc

| Trường | Ý nghĩa |
|---|---|
| Data category | Nhóm dữ liệu |
| Asset/location | Bảng, file, report hoặc hệ thống |
| Purpose | Mục đích xử lý |
| Data owner | Chủ sở hữu nghiệp vụ |
| Legal/compliance owner | Đơn vị xác nhận nghĩa vụ |
| Retention trigger | Sự kiện bắt đầu tính thời hạn |
| Retention period | Khoảng thời gian được phê duyệt |
| Disposal action | Xóa, ẩn danh, archive hoặc review |
| Legal hold rule | Cách tạm dừng xử lý hết hạn |
| Evidence | Bằng chứng thực hiện |
| Review date | Ngày rà soát chính sách |

### 5.2. Ví dụ retention schedule minh họa

Các thời hạn dưới đây chỉ là ví dụ nội bộ để học cách lập lịch, không phải thời hạn pháp luật áp dụng chung.

| Nhóm dữ liệu | Mục đích | Trigger | Quy tắc minh họa | Hết hạn |
|---|---|---|---|---|
| Raw POS payload | Nạp lại và đối soát | Batch được publish | 90 ngày | Xóa raw sau khi qua cửa sổ đối soát |
| Staging batch | Xử lý refresh | Run kết thúc | 30 ngày | Dọn staging đã hoàn tất |
| Sales transaction record | Báo cáo và hồ sơ nghiệp vụ | Kết thúc kỳ tài chính | Theo lịch được Legal/Finance phê duyệt | Archive hoặc xóa khi hết nghĩa vụ |
| Customer contact data | Chăm sóc khách hàng | Mục đích/kết thúc quan hệ | Theo purpose và nghĩa vụ liên quan | Xóa hoặc tách khỏi dataset phân tích |
| Monthly aggregate | Phân tích xu hướng | Kỳ được chốt | Review theo nhu cầu thống kê | Giữ nếu đủ điều kiện và không nhận diện cá nhân |
| Query/access logs | Bảo mật và điều tra | Log được tạo | Theo chính sách an ninh | Xóa hoặc archive sau kỳ phê duyệt |
| Exported report | Chia sẻ tác nghiệp | File được tạo | Theo mục đích gửi và hợp đồng | Xóa khỏi vùng chia sẻ khi hết hạn |

Không sao chép ví dụ này thành chính sách thực tế nếu chưa có xác nhận của Legal/Compliance và data owner.

### 5.3. Chọn retention trigger

Thời hạn có thể bắt đầu từ các mốc khác nhau:

- Ngày tạo bản ghi.
- Ngày giao dịch.
- Ngày kết thúc hợp đồng.
- Ngày kết thúc năm/kỳ tài chính.
- Ngày đóng tài khoản.
- Ngày hoàn tất vụ việc hoặc yêu cầu.
- Ngày batch được publish.

Trigger phải được định nghĩa rõ. “Giữ 5 năm” là chưa đủ nếu không biết 5 năm tính từ ngày nào và cách xử lý dữ liệu được cập nhật sau đó.

### 5.4. Xác định ngày hết hạn

Ví dụ minh họa: chính sách nội bộ được duyệt yêu cầu giữ một nhóm hồ sơ đến hết 7 năm sau ngày chốt năm tài chính 2025.

- Trigger: 31/12/2025.
- Thời hạn: 7 năm trọn vẹn sau trigger theo cách tính của chính sách.
- Ngày cuối cùng được giữ: 31/12/2032.
- Ngày đủ điều kiện xử lý hết hạn: 01/01/2033, nếu không có legal hold hoặc nghĩa vụ khác.

Đơn vị phải thống nhất cách tính ngày, timezone, năm nhuận và ngày cuối kỳ trong hệ thống. Ví dụ không tạo ra nghĩa vụ pháp lý cho mọi loại hồ sơ.

## 6. Chọn hành động khi hết hạn

Hết hạn không phải lúc nào cũng đồng nghĩa với xóa vật lý ngay lập tức. Chính sách có thể quy định một trong các hành động:

| Hành động | Khi phù hợp | Điều cần kiểm tra |
|---|---|---|
| Delete | Không còn mục đích hoặc nghĩa vụ giữ | Xóa ở mọi bản sao được kiểm soát |
| Anonymize | Cần giữ thống kê nhưng không cần định danh | Không thể tái nhận diện hợp lý |
| Pseudonymize | Cần liên kết trong phạm vi được duyệt | Bảng ánh xạ vẫn được bảo vệ và có retention riêng |
| Archive | Cần giữ hồ sơ nhưng không cần truy cập thường xuyên | Quyền chặt, mã hóa, log truy cập |
| Restrict processing | Có yêu cầu hoặc căn cứ tạm ngừng sử dụng | Chặn sử dụng ngoài mục đích được phép |
| Review/renew | Nghĩa vụ hoặc mục đích chưa rõ | Owner và Legal phải phê duyệt trước khi gia hạn |

Không dùng archive để né thời hạn lưu giữ. Dữ liệu archive vẫn cần mục đích, quyền truy cập, thời hạn và quy trình xóa.

## 7. Quản lý yêu cầu của chủ thể dữ liệu

Tùy luật áp dụng, cá nhân có thể có quyền yêu cầu truy cập, chỉnh sửa, xóa, hạn chế hoặc phản đối một số hoạt động xử lý. Quyền cụ thể, ngoại lệ và thời hạn phản hồi khác nhau theo khu vực pháp lý và vai trò của tổ chức.

### 7.1. Quy trình xử lý yêu cầu

1. Tiếp nhận yêu cầu qua kênh chính thức.
2. Xác minh danh tính người yêu cầu ở mức phù hợp.
3. Ghi nhận loại quyền được yêu cầu và thời điểm nhận.
4. Tìm dữ liệu qua data inventory và lineage.
5. Xác định mục đích, căn cứ xử lý, hợp đồng và nghĩa vụ lưu giữ.
6. Chuyển Legal/Privacy/Compliance xem xét ngoại lệ hoặc legal hold.
7. Thực hiện truy cập, chỉnh sửa, hạn chế hoặc xóa theo quyết định được duyệt.
8. Lan truyền hành động đến các hệ thống downstream và nhà xử lý liên quan.
9. Kiểm tra kết quả và lưu bằng chứng tối thiểu.
10. Phản hồi người yêu cầu theo quy trình và thời hạn áp dụng.

Không tự động xóa một hồ sơ tài chính hoặc giao dịch đang thuộc nghĩa vụ lưu giữ chỉ vì nhận được yêu cầu xóa. Cần đánh giá căn cứ, phạm vi ngoại lệ và biện pháp hạn chế sử dụng trong thời gian phải giữ.

### 7.2. Tìm dữ liệu xuyên hệ thống

Tìm theo định danh đã xác minh và các khóa liên kết được quản lý, ví dụ customer_id, account_id hoặc transaction_id. Không tìm kiếm tùy tiện trên mọi file cá nhân hoặc hệ thống ngoài phạm vi được phép.

Data lineage, catalog và mapping ID giúp tìm:

- Bảng nguồn và bản sao warehouse.
- Mart và semantic model.
- Extract/PDT/cache.
- Report và scheduled delivery.
- Export trong vùng lưu trữ được quản lý.
- Bản sao do processor/vendor quản lý.

### 7.3. Lưu dấu vết yêu cầu

Hồ sơ xử lý nên ghi request ID, thời điểm nhận, người phụ trách, kết quả xác minh, quyết định, hệ thống đã xử lý, ngoại lệ và thời điểm hoàn tất. Tránh ghi toàn bộ giấy tờ định danh hoặc nội dung dữ liệu cá nhân vào log vận hành nếu không cần thiết.

## 8. Xóa dữ liệu xuyên các lớp BI

Xóa một dòng ở warehouse không đảm bảo dữ liệu đã biến mất khỏi báo cáo. Dữ liệu có thể còn trong extract, cache, file tải xuống, email hoặc backup.

### 8.1. Lập bản đồ xóa

| Vị trí | Hành động cần xem xét |
|---|---|
| Source system | Xóa/sửa theo quyết định và quyền của tổ chức |
| Landing/raw | Xóa bản sao theo retention hoặc request |
| Staging | Dọn batch và file tạm |
| Warehouse | Delete, update, tombstone hoặc rebuild partition |
| Data mart | Đồng bộ xóa và tính lại aggregate |
| Semantic model | Refresh/reprocess để loại dữ liệu |
| Extract/PDT | Rebuild hoặc refresh |
| Query cache | Invalidate/expire theo cơ chế nền tảng |
| Report | Xóa snapshot, scheduled output hoặc bản sao liên quan |
| Export | Xóa file trong vùng lưu trữ được quản lý; xử lý bản đã chia sẻ |
| Backup | Áp dụng chu kỳ hết hạn và quy trình restore có kiểm soát |
| Vendor/processor | Gửi yêu cầu theo hợp đồng và xác nhận kết quả |

### 8.2. Xóa dữ liệu dẫn xuất

Một khách hàng bị xóa khỏi bảng Customer nhưng Customer ID vẫn còn trong Sales fact, segment table, cohort report hoặc file export. Vì vậy, phải xác định dữ liệu nào có thể liên kết lại với cá nhân và xử lý theo quyết định.

Với aggregate, cần đánh giá nhóm nhỏ, khả năng suy luận từ các chiều kết hợp và nguy cơ tái nhận diện. Một tổng theo Store–Date–Product có thể vẫn tiết lộ hành vi cá nhân nếu số giao dịch quá ít.

### 8.3. Tombstone và delete propagation

Trong hệ thống incremental/CDC, tombstone hoặc deletion event có thể truyền tín hiệu bản ghi đã bị xóa. Pipeline cần:

- Nhận diện delete event.
- Ghi nhận khóa bị xóa và source sequence.
- Truyền xóa đến mart/model downstream.
- Ngăn bản ghi cũ được nạp lại từ snapshot hoặc replay.
- Kiểm tra extract/cache sau refresh.
- Lưu bằng chứng hoàn tất theo request ID.

Nếu chỉ xóa ở một tầng nhưng lần refresh sau nạp lại từ raw snapshot, dữ liệu có thể xuất hiện trở lại.

## 9. Legal hold và ngoại lệ lưu giữ

Legal hold là yêu cầu bảo toàn dữ liệu có liên quan đến tranh chấp, kiện tụng, kiểm toán, điều tra hoặc nghĩa vụ pháp lý cụ thể. Khi hold có hiệu lực, quy trình xóa thông thường phải tạm dừng trong phạm vi được chỉ định.

### 9.1. Thông tin cần có

- Mã legal hold/case.
- Người hoặc đơn vị có thẩm quyền ban hành.
- Dataset, hệ thống, thời gian và đối tượng liên quan.
- Phạm vi bản ghi hoặc loại dữ liệu cần giữ.
- Ngày bắt đầu và điều kiện kết thúc.
- Người chịu trách nhiệm theo dõi.
- Quy tắc hạn chế truy cập và sử dụng.
- Bằng chứng đã áp dụng hold.

### 9.2. Hold chỉ áp dụng trong phạm vi cần thiết

Không nên khóa xóa toàn bộ warehouse nếu hold chỉ liên quan một nhóm hợp đồng. Xác định phạm vi bằng khóa, kỳ, tenant, tài khoản hoặc tập dữ liệu cụ thể.

Nếu hệ thống không thể hold chính xác một phần, cần ghi nhận rủi ro và áp dụng phương án được Legal/Compliance phê duyệt.

### 9.3. Gỡ hold

Khi có xác nhận hold kết thúc:

1. Ghi quyết định và thời điểm gỡ.
2. Kiểm tra còn hold hoặc nghĩa vụ độc lập nào khác không.
3. Tính lại ngày hết hạn theo retention schedule.
4. Đưa bản ghi đủ điều kiện vào hàng đợi xử lý.
5. Xóa/archive theo quy trình.
6. Lưu bằng chứng và người phê duyệt.

Không tự gỡ hold chỉ vì thời hạn lưu giữ thông thường đã hết.

## 10. Backup, archive và khôi phục

Backup có vai trò phục hồi sau sự cố, nhưng có thể chứa dữ liệu đã hết hạn hoặc đã được xóa ở hệ thống chính.

### 10.1. Chính sách backup

Retention schedule cho backup cần xác định:

- Loại backup: full, incremental, snapshot hoặc log.
- Tần suất và thời hạn lưu.
- Vị trí lưu và vùng địa lý.
- Mã hóa và quyền khôi phục.
- Nhà cung cấp/processor liên quan.
- Cách xử lý khi có yêu cầu xóa trong lúc backup còn hiệu lực.
- Quy trình hết hạn và xác nhận xóa.

Không hứa rằng mọi bản backup đã biến mất ngay lập tức nếu kiến trúc chỉ cho phép xóa theo chu kỳ hết hạn. Phải có chính sách rõ, giới hạn truy cập và kiểm soát việc restore.

### 10.2. Restore không được làm sống lại dữ liệu đã xóa

Một tình huống quan trọng:

1. Customer C01 được xóa theo quyết định hợp lệ.
2. Warehouse và mart đã xóa C01.
3. Một backup cũ được restore để phục hồi sau sự cố.
4. Nếu không áp dụng lại các deletion event, C01 có thể xuất hiện trở lại.

Cách kiểm soát:

- Duy trì deletion ledger/tombstone ngoài phạm vi backup có thể bị ghi đè.
- Sau restore, chạy lại các yêu cầu xóa và hạn chế còn hiệu lực.
- Không mở báo cáo cho người dùng trước khi hoàn tất reconciliation.
- Ghi nhận bản backup, thời điểm restore và kết quả re-apply deletion.
- Chạy test kiểm tra các ID đã xóa không xuất hiện lại.

### 10.3. Archive không đồng nghĩa backup

- **Archive:** bản dữ liệu được giữ để đáp ứng mục đích lưu hồ sơ, thường có quyền truy cập hạn chế và retention xác định.
- **Backup:** bản sao phục hồi hệ thống, có vòng đời và mục đích khôi phục.
- **Snapshot phân tích:** bản dữ liệu tại một thời điểm phục vụ so sánh hoặc tái lập kết quả.

Ba loại này cần owner, quyền và thời hạn riêng. Không dùng backup thay cho archive có kiểm soát.

## 11. Log, audit và bằng chứng tuân thủ

Log giúp điều tra ai đã truy cập, thay đổi quyền, chạy export hoặc thực hiện xóa. Nhưng log cũng có thể chứa dữ liệu cá nhân hoặc bí mật.

### 11.1. Ghi đủ để audit, không ghi thừa

Nên ghi các metadata cần thiết:

- User/service identity.
- Dataset/report/resource ID.
- Hành động (view, export, change permission, delete, restore).
- Thời điểm và kết quả.
- Request ID/run ID.
- Tenant hoặc scope liên quan nếu cần.
- Người phê duyệt và ticket/case ID.

Tránh ghi token, password, secret, toàn bộ query có literal PII hoặc nội dung file vào log thông thường.

### 11.2. Retention của log

Log bảo mật, log truy cập, log query và log nghiệp vụ có thể có mục đích và thời hạn khác nhau. Phân biệt:

- Security audit log.
- Application diagnostic log.
- Query history/performance log.
- Data pipeline run log.
- User activity/export log.

Đặt retention theo mục đích, rủi ro và nghĩa vụ. Không giữ tất cả log vô thời hạn chỉ vì có thể hữu ích một ngày nào đó.

### 11.3. Bằng chứng xóa

Bằng chứng nên thể hiện:

- Request/case ID.
- Định danh dữ liệu ở dạng hạn chế hoặc đã giả danh.
- Các hệ thống đã xử lý.
- Kết quả trước/sau hoặc số lượng bản ghi bị tác động.
- Các ngoại lệ, hold và bản backup còn trong chu kỳ.
- Người/tiến trình thực hiện và người phê duyệt.
- Thời điểm hoàn tất.

Bằng chứng không nên sao chép nguyên dữ liệu cá nhân đã xóa sang một bảng log khác không có retention.

## 12. Nghĩa vụ pháp lý, hợp đồng và tiêu chuẩn

Yêu cầu tuân thủ phụ thuộc quốc gia, lĩnh vực, loại dữ liệu, vai trò tổ chức và hợp đồng. Một doanh nghiệp có thể đồng thời chịu nhiều bộ yêu cầu.

### 12.1. Nhóm yêu cầu cần rà soát

| Nhóm | Câu hỏi cần xác minh |
|---|---|
| Bảo vệ dữ liệu cá nhân | Mục đích, căn cứ, quyền chủ thể, giới hạn lưu giữ, chuyển dữ liệu |
| Thuế/kế toán/tài chính | Hồ sơ nào phải giữ, trigger và thời hạn theo loại chứng từ |
| Ngành nghề | Có yêu cầu riêng về hồ sơ khách hàng, giao dịch hoặc vận hành không? |
| Hợp đồng | Khách hàng yêu cầu lưu, xóa, trả lại hoặc chứng nhận dữ liệu ra sao? |
| Lao động/nhân sự | Hồ sơ nhân viên và dữ liệu đánh giá có thời hạn riêng không? |
| An ninh thông tin | Log, sự cố, quyền truy cập và bằng chứng cần giữ bao lâu? |
| Kiểm toán | Có yêu cầu bảo toàn snapshot, lineage hoặc lịch sử thay đổi không? |
| Chuyển dữ liệu xuyên biên giới | Dữ liệu lưu ở đâu, ai xử lý và điều kiện chuyển giao là gì? |

### 12.2. Xây dựng compliance register

Với mỗi yêu cầu, ghi:

- Tên văn bản, quy định, điều khoản hợp đồng hoặc tiêu chuẩn.
- Khu vực pháp lý và phạm vi áp dụng.
- Loại dữ liệu và hoạt động liên quan.
- Điều khoản/đòi hỏi cụ thể.
- Retention trigger và duration nếu có.
- Ngoại lệ, hold và quyền chủ thể.
- Owner pháp lý và ngày rà soát gần nhất.
- Bằng chứng cần lưu.

Không suy ra thời hạn lưu giữ chỉ từ tên luật hoặc một ví dụ trên internet. Legal/Compliance phải xác nhận phiên bản quy định đang có hiệu lực và áp dụng cho tổ chức.

### 12.3. Nguyên tắc áp dụng

Các khung như GDPR, quy định bảo vệ dữ liệu cá nhân tại Việt Nam, yêu cầu thuế/kế toán, quy định ngành và hợp đồng khách hàng có thể tạo nghĩa vụ khác nhau. Không mặc định một quy tắc của một khu vực áp dụng cho mọi dữ liệu hoặc mọi khách hàng.

Bài học này cung cấp phương pháp quản trị dữ liệu, không thay thế ý kiến pháp lý. Trước khi ban hành retention schedule, phải được Legal/Compliance và data owner xem xét theo nơi hoạt động, nơi lưu trữ và đối tượng dữ liệu.

## 13. Áp dụng trên các nền tảng BI

Các nền tảng BI thường lưu metadata, cache, extract, bản xuất và log theo cơ chế riêng. Xóa dữ liệu ở warehouse chưa chắc xóa mọi bản sao trong nền tảng.

### 13.1. Power BI

Rà soát các vị trí có thể giữ dữ liệu hoặc bản sao:

- Nguồn dữ liệu và dataflow.
- Semantic model/dataset và partition incremental refresh.
- Import model hoặc DirectQuery cache.
- Workspace, report, dashboard và app.
- Export, Analyze in Excel, subscription và file tải xuống.
- Activity/audit log, refresh history và backup theo cấu hình tổ chức.

Khi xóa hoặc hết hạn:

1. Xử lý dữ liệu ở nguồn theo quyết định.
2. Cập nhật warehouse/mart và refresh semantic model/partition.
3. Kiểm tra các report và dashboard phụ thuộc.
4. Rà soát export/subscription và vùng lưu file được quản lý.
5. Kiểm tra quyền, audit và chính sách backup.

Tính năng, thời hạn log và khả năng thu hồi export phụ thuộc license, capacity, tenant setting và cách triển khai. Không giả định xóa model sẽ thu hồi mọi file người dùng đã tải.

### 13.2. Tableau

Rà soát:

- Source database và extract.
- Published data source, workbook và view.
- Extract refresh, revision history và snapshot.
- Subscription, PDF/image export và download.
- Tableau Server/Cloud logs, backup và project permissions.

Sau khi xử lý dữ liệu nguồn, cần refresh/rebuild extract liên quan, rà soát workbook và các bản phân phối. Quyền download/export và revision history cần được đưa vào retention schedule của nền tảng.

### 13.3. Looker

Rà soát:

- Warehouse tables và derived tables/PDT.
- Persistent derived table, aggregate table và cache.
- Explore, Look, dashboard và scheduled delivery.
- Download/export, email và nội dung được nhúng.
- System Activity/query history và log quản trị.

Khi thay đổi hoặc xóa dữ liệu, xác định PDT/aggregate nào cần rebuild, cache nào cần hết hạn và scheduled output nào có thể còn bản sao. User attributes/access filters kiểm soát quyền truy cập nhưng không tự xóa dữ liệu hết hạn.

### 13.4. Looker Studio

Rà soát:

- Data source và connector credentials.
- Extract Data nếu được sử dụng.
- Report, embedded report và quyền chia sẻ.
- Download/export và bản sao do người xem lưu.
- Cache/data freshness theo connector.
- File nguồn trên Drive hoặc hệ thống lưu trữ khác.

Gỡ một report hoặc bỏ quyền chia sẻ không tự xóa dữ liệu trong nguồn, extract hoặc file đã tải xuống. Phải xử lý theo data lineage và chính sách lưu trữ của từng hệ thống.

### 13.5. Excel và Power Query

Rà soát:

- Workbook trên thiết bị cá nhân, network drive, SharePoint hoặc OneDrive.
- Query cache, Data Model, Pivot cache và hidden sheet.
- File CSV/XLSX/PDF đã xuất.
- Email, chat và thư mục chia sẻ có đính kèm.
- Version history, recycle bin và backup của nền tảng lưu file.

Một workbook có thể chứa dữ liệu trong sheet ẩn, Data Model hoặc Pivot cache dù người dùng không nhìn thấy. Khi hết hạn, cần xử lý cả bản sao được quản lý và hướng dẫn người nhận xử lý bản tải xuống theo chính sách.

## 14. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Data Owner | Xác định mục đích, phân loại, retention và phê duyệt xử lý |
| Data Steward | Duy trì metadata, lineage, chất lượng và mapping |
| Legal/Compliance/Privacy | Xác nhận nghĩa vụ, ngoại lệ, legal hold và yêu cầu chủ thể |
| BI/Data Engineering | Thực thi retention, delete propagation, refresh và kiểm tra |
| Security/IT | Quyền truy cập, backup, log, key và kiểm soát hạ tầng |
| System Owner | Xác định bản sao, cấu hình và khả năng xóa của nền tảng |
| Processor/Vendor Manager | Theo dõi nghĩa vụ nhà cung cấp và xác nhận xóa |
| Internal Audit | Kiểm tra bằng chứng và hiệu lực kiểm soát |

Không để một kỹ sư BI tự quyết định thời hạn pháp lý. Kỹ sư thực thi chính sách đã được owner và Legal/Compliance phê duyệt.

## 15. Ví dụ thực hành: yêu cầu hết hạn dữ liệu khách hàng

Một hệ thống BI phục vụ phân tích bán hàng có các dữ liệu sau:

| Tài sản | Nội dung | Vị trí |
|---|---|---|
| Customer master | Customer ID, email, phone | CRM/warehouse |
| Sales fact | Order ID, Customer ID, Sales, Date | Warehouse |
| Customer mart | Segment, cohort, last purchase | Data mart |
| Semantic model | Measures và dimensions | BI platform |
| Monthly export | XLSX theo khách hàng | Shared drive |
| Query log | User, query time, resource | Monitoring |
| Backup | Snapshot warehouse | Backup storage |

Chính sách nội bộ giả định đã được phê duyệt xác định Customer contact data phải được review khi kết thúc mục đích chăm sóc; Sales transaction record có retention riêng theo nghĩa vụ hồ sơ; aggregate chỉ được giữ lâu dài nếu đủ điều kiện ẩn danh. Đây là giả định học tập, không phải kết luận pháp lý.

### 15.1. Tình huống

Khách hàng C104 đóng tài khoản và gửi yêu cầu xóa dữ liệu liên hệ. Hệ thống cần xác định:

- Email và phone trong CRM.
- Bản sao trong warehouse và Customer mart.
- Customer ID trong Sales fact.
- Extract/semantic model có chứa định danh trực tiếp hay không.
- File XLSX đã xuất trong vùng chia sẻ.
- Backup còn trong chu kỳ.
- Có legal hold hoặc nghĩa vụ giữ hồ sơ giao dịch không.

### 15.2. Quyết định xử lý minh họa

1. Xác minh người yêu cầu và phạm vi dữ liệu.
2. Legal/Privacy xác định phần contact data được phép xóa và phần transaction record phải tiếp tục lưu.
3. Xóa email/phone khỏi CRM và bản sao downstream được xác định.
4. Với Sales fact, giữ trường giao dịch bắt buộc theo quyết định; loại bỏ hoặc thay thế liên kết Customer ID nếu được phê duyệt và không phá vỡ nghĩa vụ đối soát.
5. Tính lại Customer mart và aggregate liên quan.
6. Refresh semantic model/extract và invalidate cache theo khả năng.
7. Xóa file XLSX trong vùng chia sẻ được quản lý; xử lý bản gửi đi theo quy trình thu hồi/thông báo.
8. Ghi deletion ledger để lần restore sau không nạp lại contact data đã xóa.
9. Backup hết hạn theo lịch đã duyệt; nếu restore trước thời điểm đó, phải re-apply deletion event trước khi mở truy cập.
10. Lưu bằng chứng request ID, hệ thống, hành động, ngoại lệ và kết quả; không sao chép email/phone vào log.

### 15.3. Kết quả cần chứng minh

- C104 không còn email/phone ở các hệ thống thuộc phạm vi xóa.
- Dữ liệu giao dịch được giữ chỉ trong phạm vi đã được xác nhận.
- Dashboard không hiển thị contact data đã xóa.
- Aggregate không cho phép nhận diện lại C104.
- File xuất trong vùng được quản lý đã được xử lý.
- Backup và restore có biện pháp ngăn dữ liệu bị xóa xuất hiện trở lại.
- Có bằng chứng cho từng bước và người phê duyệt.

## 16. Xử lý sự cố và ngoại lệ

| Tình huống | Rủi ro | Hướng xử lý |
|---|---|---|
| Không biết dữ liệu đã copy đến đâu | Xóa không đầy đủ | Dừng xác nhận hoàn tất; truy lineage, catalog và owner |
| Legal hold xuất hiện khi batch xóa đang chạy | Xóa dữ liệu phải bảo toàn | Tạm dừng phạm vi hold, ghi trạng thái và xin hướng dẫn |
| Backup restore làm dữ liệu quay lại | Tái xuất hiện dữ liệu đã xóa | Re-apply deletion ledger trước khi mở hệ thống |
| Extract vẫn còn dữ liệu cũ | Người dùng xem lại thông tin hết hạn | Rebuild/refresh extract và kiểm tra report |
| File export nằm ngoài tổ chức | Không thể tự xóa bản sao người nhận | Theo hợp đồng/quy trình thông báo và ghi nhận giới hạn |
| Retention rule chưa rõ | Xóa sai hoặc giữ quá lâu | Escalate Legal/Compliance và Data Owner |
| Vendor không xác nhận xóa | Không đủ bằng chứng processor | Mở ticket, theo dõi SLA và đánh giá rủi ro |
| Dữ liệu aggregate có nhóm quá nhỏ | Có thể tái nhận diện | Gộp nhóm, suppression hoặc đánh giá anonymization |
| Log chứa token/PII | Tạo thêm bản sao nhạy cảm | Redact, giới hạn truy cập và áp dụng retention log |
| Hết hạn nhưng còn hold | Xóa trái yêu cầu bảo toàn | Giữ trong phạm vi hold, review ngày gỡ hold |
| Xóa ở mart nhưng lần refresh sau xuất hiện lại | Pipeline nạp lại từ raw | Tombstone/CDC, filter xóa và regression test |
| Người dùng tải file trước khi thu hồi quyền | Bản sao ngoài BI còn tồn tại | Chính sách download, watermark, DLP và quy trình xử lý bản sao |

## 17. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Đăng ký dataset mới vào inventory | Có owner, purpose, classification và location |
| **AC-02** | Dataset có PII | Xác định trường định danh và lineage |
| **AC-03** | Tạo retention rule | Có trigger, duration, action và approver |
| **AC-04** | Rule chưa được Legal/Owner duyệt | Không tự động áp dụng xóa |
| **AC-05** | Bản ghi chưa hết hạn | Không bị xóa theo lịch |
| **AC-06** | Bản ghi đến ngày hết hạn | Được đưa vào hàng đợi xử lý |
| **AC-07** | Bản ghi thuộc legal hold | Không bị xóa |
| **AC-08** | Legal hold được gỡ | Tính lại expiry và xử lý theo lịch |
| **AC-09** | Raw batch hết hạn | Xóa đúng batch, không ảnh hưởng bản publish |
| **AC-10** | Staging run hoàn tất và quá hạn | Dọn staging theo rule |
| **AC-11** | Dữ liệu hết hạn trong warehouse | Xóa/archive/anonymize đúng quyết định |
| **AC-12** | Dữ liệu dẫn xuất trong mart | Được cập nhật hoặc tính lại |
| **AC-13** | Semantic model chứa bản sao | Refresh/reprocess để loại dữ liệu |
| **AC-14** | Extract/PDT/cache chứa dữ liệu cũ | Rebuild/invalidate/expire theo nền tảng |
| **AC-15** | File export trong vùng quản lý | Xóa hoặc hạn chế theo retention |
| **AC-16** | Bản sao do vendor quản lý | Có yêu cầu và bằng chứng xử lý |
| **AC-17** | Backup hết chu kỳ | Hết hạn theo chính sách và có log |
| **AC-18** | Restore backup cũ | Deletion ledger được áp dụng lại trước khi mở |
| **AC-19** | Customer ID giả danh | Vẫn được phân loại và bảo vệ phù hợp |
| **AC-20** | Aggregate nhóm nhỏ | Đánh giá nguy cơ tái nhận diện |
| **AC-21** | Yêu cầu truy cập/chỉnh sửa/xóa | Có xác minh, quyết định và tracking |
| **AC-22** | Yêu cầu xóa xung đột nghĩa vụ giữ | Legal/Compliance quyết định ngoại lệ |
| **AC-23** | Log có PII/token | Redact và áp dụng retention log |
| **AC-24** | Thay đổi retention schedule | Có version, owner và ngày hiệu lực |
| **AC-25** | Dataset không có owner | Không tự đặt retention; escalates |
| **AC-26** | Xóa ở nguồn và refresh pipeline | Dữ liệu không xuất hiện lại |
| **AC-27** | Scheduled report/email | Có chính sách lưu và xử lý bản sao |
| **AC-28** | Chuyển dữ liệu xuyên biên giới | Có đánh giá và phê duyệt phù hợp |
| **AC-29** | Kiểm tra bằng chứng xóa | Có request ID, hệ thống, kết quả và approver |
| **AC-30** | Rà soát định kỳ | Rule, exception, hold và vendor được xem xét |

Mỗi test cần lưu dataset/asset ID, retention rule version, request/case ID nếu có, thời điểm, hệ thống, expected result, actual result, bằng chứng và PASS/FAIL. Không lưu thêm PII hoặc secret vào hồ sơ kiểm thử nếu không cần thiết.

## 18. Checklist trước khi phát hành và ghi nhớ

### 18.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Inventory** | Biết dữ liệu nằm ở đâu và đi đến đâu |
| **Classification** | Có phân loại và ví dụ rõ |
| **Purpose** | Mỗi nhóm dữ liệu có mục đích hợp lệ |
| **Retention schedule** | Có trigger, duration, action và owner |
| **Legal review** | Nghĩa vụ và ngoại lệ đã được xác nhận |
| **Data minimization** | Không thu thập/giữ trường không cần |
| **DSR workflow** | Có tiếp nhận, xác minh, quyết định và theo dõi |
| **Legal hold** | Có phạm vi, owner, ngày bắt đầu/kết thúc |
| **Delete propagation** | Bao phủ source, warehouse, mart, model, cache và export |
| **Backup** | Có lịch hết hạn và kiểm soát restore |
| **Deletion ledger** | Ngăn dữ liệu đã xóa xuất hiện trở lại |
| **Logs** | Không ghi thừa PII/secret và có retention riêng |
| **Vendor** | Có nghĩa vụ và bằng chứng xử lý |
| **Audit evidence** | Chứng minh được hành động mà không tạo bản sao nhạy cảm |
| **Acceptance tests** | Test expiry, hold, delete, restore và lineage đạt PASS |
| **Review cadence** | Chính sách được rà soát khi luật, mục đích hoặc hệ thống thay đổi |

### 18.2. Ghi nhớ

Retention không phải một con số áp dụng cho toàn bộ kho dữ liệu. Mỗi nhóm dữ liệu cần mục đích, trigger, thời hạn, hành động khi hết hạn và owner được xác định. Phải bao quát dữ liệu nguồn, raw, staging, warehouse, mart, semantic model, extract, cache, export, log và backup.

Khi có yêu cầu của chủ thể dữ liệu, legal hold hoặc nghĩa vụ lưu hồ sơ, phải đánh giá theo quy trình được phê duyệt. Xóa ở một bảng chưa đủ; cần lineage, delete propagation, kiểm soát bản xuất và quy trình restore không làm sống lại dữ liệu đã xóa. Giả danh không đồng nghĩa ẩn danh, còn archive không đồng nghĩa backup.

**Chỉ xác nhận hoàn tất retention hoặc xóa dữ liệu khi phạm vi đã được xác định, ngoại lệ được xử lý, các bản sao thuộc quyền kiểm soát đã được xử lý và có bằng chứng kiểm tra được.**