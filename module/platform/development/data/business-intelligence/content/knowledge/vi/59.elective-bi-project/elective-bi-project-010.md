# Data Studio · Kiểm tra quyền xem và độ mới của báo cáo sau khi chia sẻ

## 1. Mục tiêu của bài học

Một báo cáo BI có thể mở được với người tạo nhưng không mở được với người nhận; cũng có thể mở thành công nhưng hiển thị dữ liệu cũ hoặc phạm vi dữ liệu rộng hơn dự kiến. Vì vậy, sau khi chia sẻ báo cáo cần kiểm tra đồng thời ba việc:

- **Quyền xem báo cáo:** người nhận có mở được đúng báo cáo và đúng nội dung được phép không?
- **Quyền truy cập dữ liệu:** kết nối dữ liệu dùng danh tính nào, người xem có cần quyền ở nguồn không và dữ liệu nào được trả về?
- **Độ mới dữ liệu:** số liệu phản ánh đến thời điểm nào, cache hoặc lịch cập nhật có làm chậm dữ liệu không?

Bài học sử dụng Data Studio/Looker Studio làm ví dụ cho quy trình chia sẻ và xác minh. Tên sản phẩm, nhãn giao diện và tùy chọn cụ thể có thể thay đổi theo phiên bản, connector, tài khoản Google Workspace và chính sách quản trị của tổ chức. Hãy xác minh tùy chọn đang có trong môi trường triển khai trước khi áp dụng.

Trong **BUSINESS_INTELLIGENCE**, doanh nghiệp xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh bằng cách chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật. Bài học thuộc chương **Dự án BI tự chọn**, tập trung kiểm tra quyền xem và độ mới của báo cáo sau khi chia sẻ.

Sau bài học, người học có thể:

1. Phân biệt quyền truy cập report, data source và hệ thống dữ liệu nguồn.
2. Chọn người nhận theo cá nhân, nhóm hoặc chính sách chia sẻ phù hợp.
3. Phân biệt quyền Viewer và Editor.
4. Hiểu sự khác nhau giữa Owner's credentials và Viewer credentials.
5. Kiểm tra phạm vi dữ liệu mà người nhận thực sự nhìn thấy.
6. Phân biệt source freshness, connector cache và thời điểm cập nhật report.
7. Thiết kế timestamp hoặc watermark để người dùng biết dữ liệu đang phản ánh đến lúc nào.
8. Kiểm thử bằng tài khoản người xem thực tế và xử lý lỗi sau khi chia sẻ.

## 2. Mô hình truy cập từ báo cáo đến nguồn dữ liệu

### 2.1. Các lớp cần kiểm tra

| Lớp | Thành phần | Câu hỏi kiểm tra |
| --- | --- | --- |
| Report | Báo cáo, trang, biểu đồ và bộ lọc | Người nhận có mở được đúng báo cáo và nội dung không? |
| Sharing | Danh sách người nhận, nhóm và link access | Ai được xem hoặc chỉnh sửa? |
| Data source | Kết nối, connector và credential mode | Truy vấn chạy dưới danh tính nào? |
| Source system | Google Sheets, BigQuery, database, file hoặc ứng dụng nguồn | Danh tính truy vấn có quyền đọc dữ liệu nào? |
| Data freshness | Lịch cập nhật, cache và source watermark | Dữ liệu mới nhất đang phản ánh đến thời điểm nào? |

Quyền mở report không đồng nghĩa người xem có quyền trực tiếp mở file hoặc bảng dữ liệu nguồn. Ngược lại, có quyền đọc Google Sheets hoặc BigQuery cũng không tự động cấp quyền mở report đã chia sẻ.

### 2.2. Luồng truy cập tổng quát

```mermaid
flowchart TD
    A[Report owner] --> B[Share report]
    B --> C[Viewer or Editor]
    C --> D[Report request]
    D --> E[Data source connector]
    E --> F{Credential mode}
    F -->|Owner credentials| G[Source queried as owner]
    F -->|Viewer credentials| H[Source queried as viewer]
    F -->|Service identity if supported| I[Source queried as managed identity]
    G --> J[Source permissions and query result]
    H --> J
    I --> J
    J --> K[Report visuals]
    L[Source update and connector cache] --> K
```

Sơ đồ là mô hình khái niệm. Không phải connector nào cũng hỗ trợ mọi loại credential. Cần xem cấu hình thực tế của từng data source.

### 2.3. Ba câu hỏi không được gộp làm một

1. **Ai được vào report?** Do quyền chia sẻ report hoặc quyền truy cập nội dung quyết định.
2. **Truy vấn dùng danh tính nào?** Do credential mode của data source quyết định.
3. **Danh tính đó đọc được dữ liệu nào?** Do quyền và chính sách của hệ thống nguồn quyết định.

Nếu chỉ kiểm tra câu hỏi thứ nhất, báo cáo vẫn có thể tiết lộ dữ liệu vượt phạm vi. Nếu chỉ kiểm tra quyền ở nguồn, người dùng vẫn có thể không mở được report.

## 3. Phân biệt Viewer và Editor

### 3.1. Viewer

Viewer là người tiêu thụ báo cáo. Tùy cấu hình sản phẩm, họ có thể:

- Mở report được chia sẻ.
- Dùng bộ lọc, date range control và các tương tác được thiết kế.
- Xem biểu đồ, bảng và trang được phép truy cập.
- Tải hoặc xuất nội dung nếu chính sách và quyền cho phép.

Viewer không nên có quyền sửa cấu trúc report hoặc data source nếu công việc chỉ yêu cầu đọc số liệu.

### 3.2. Editor

Editor có thể chỉnh sửa report hoặc nội dung được chia sẻ trong phạm vi quyền sản phẩm cấp. Họ có thể thay đổi biểu đồ, filter, bố cục hoặc cấu hình kết nối tùy quyền và loại tài nguyên.

Chỉ cấp Editor cho người chịu trách nhiệm phát triển hoặc bảo trì. Một người cần xem dashboard hằng ngày không cần Editor.

### 3.3. Quy tắc cấp quyền tối thiểu

| Nhu cầu | Quyền gợi ý | Lưu ý |
| --- | --- | --- |
| Lãnh đạo chỉ xem KPI | Viewer | Kiểm tra export và phạm vi dữ liệu |
| Trưởng phòng xem báo cáo phòng mình | Viewer | Kết hợp kiểm soát dữ liệu theo phòng ban |
| BI analyst chỉnh sửa report | Editor | Cần owner và quy trình thay đổi |
| Đối tác xem báo cáo đã duyệt | Viewer theo chính sách external sharing | Rà soát dữ liệu nhạy cảm và thời hạn |
| Người quản trị data source | Quyền data source riêng theo nhiệm vụ | Không mặc định phải là Editor của mọi report |

Tên quyền cụ thể có thể khác giữa report, data source, workspace hoặc tính năng của tài khoản. Hãy cấp đúng quyền tại đúng tài nguyên.

## 4. Chọn người nhận và phương thức chia sẻ

### 4.1. Chia sẻ cho cá nhân

Chia sẻ trực tiếp phù hợp khi số người nhận ít và có nhu cầu riêng biệt. Trước khi gửi:

- Xác minh địa chỉ tài khoản chính xác.
- Xác định người nhận là nội bộ hay bên ngoài tổ chức.
- Chọn Viewer hoặc Editor theo nhiệm vụ.
- Ghi mục đích và thời hạn nếu quyền chỉ cần tạm thời.
- Kiểm tra người nhận không được cấp quyền rộng hơn qua nhóm hoặc link.

### 4.2. Chia sẻ qua Google Groups

Với nhóm phòng ban hoặc vai trò ổn định, dùng Google Group do tổ chức quản lý có thể giúp cấp và thu hồi quyền tập trung.

Ví dụ:

| Nhóm | Mục đích |
| --- | --- |
| bi-sales-viewers@example.com | Nhóm xem dashboard Sales |
| bi-finance-viewers@example.com | Nhóm xem dashboard Finance |
| bi-report-editors@example.com | Nhóm biên tập report được chỉ định |

Tên nhóm chỉ là ví dụ. Tổ chức cần dùng nhóm thật đã được phê duyệt, có group owner và quy trình quản lý thành viên. Không tự tạo nhóm chia sẻ nhạy cảm mà không có owner.

### 4.3. Chia sẻ bằng link

Tùy chính sách tài khoản, có thể có các lựa chọn giới hạn theo người được chỉ định, người trong tổ chức hoặc phạm vi rộng hơn. Link không phải cơ chế xác thực độc lập: người mở link vẫn chịu chính sách đăng nhập và quyền của tài nguyên.

Trước khi dùng link:

- Xác định link có yêu cầu đăng nhập không.
- Xác định link áp dụng cho domain nào.
- Kiểm tra tenant có cho phép chia sẻ bên ngoài không.
- Xem người nhận có thể chuyển tiếp link không.
- Kiểm tra nội dung report và dữ liệu có phù hợp với phạm vi link không.

Không chọn chế độ công khai trên Internet cho báo cáo nội bộ, dữ liệu khách hàng, tài chính hoặc thông tin nhân sự. Chia sẻ công khai có thể khiến bất kỳ ai có được URL truy cập nội dung theo cơ chế công khai của sản phẩm.

### 4.4. Thu hồi và rà soát

Khi người nhận chuyển bộ phận, nghỉ việc hoặc không còn nhu cầu:

1. Xóa quyền chia sẻ trực tiếp nếu không còn cần.
2. Cập nhật thành viên nhóm nếu quyền được cấp qua Google Group.
3. Kiểm tra link access và các nhóm khác có thể cấp quyền.
4. Kiểm tra quyền Editor hoặc quyền data source đã cấp riêng.
5. Xác minh người dùng không còn truy cập bằng tài khoản thực tế.
6. Ghi người thực hiện và thời điểm thu hồi.

Chỉ xóa một dòng trong danh sách share có thể chưa đủ nếu người dùng vẫn được cấp qua nhóm hoặc chính sách rộng hơn.

## 5. Hiểu credential mode của data source

### 5.1. Owner's credentials

Với chế độ dùng credential của owner, connector truy vấn nguồn bằng danh tính của người sở hữu hoặc người cấu hình credential theo cơ chế của connector.

Hệ quả thường gặp:

- Người xem có thể xem report mà không cần được cấp quyền trực tiếp vào nguồn, tùy loại connector và cách cấu hình.
- Dữ liệu trả về có thể phản ánh phạm vi mà credential owner được phép đọc.
- Việc chia sẻ report có thể gián tiếp chia sẻ dữ liệu mà owner truy cập được.
- Nếu owner mất quyền nguồn, đổi tài khoản hoặc credential hết hạn, report có thể lỗi hoặc thay đổi hành vi.

Đây là lựa chọn tiện lợi nhưng cần đánh giá rủi ro. Không dùng credential của một tài khoản có quyền đọc toàn bộ dữ liệu nhạy cảm rồi chia sẻ report rộng mà không có lớp lọc và phê duyệt phù hợp.

### 5.2. Viewer credentials

Với chế độ dùng credential của viewer, người xem xác thực với nguồn bằng danh tính của chính họ theo khả năng connector.

Hệ quả:

- Người xem có thể phải đăng nhập hoặc cấp quyền nguồn.
- Họ chỉ đọc được dữ liệu mà tài khoản của họ được phép đọc ở nguồn.
- Người không có quyền nguồn có thể thấy lỗi hoặc không xem được dữ liệu.
- Kết quả có thể khác nhau giữa người dùng nếu quyền nguồn khác nhau.

Chế độ này hữu ích khi chính sách dữ liệu cần thực thi theo danh tính từng người xem. Tuy nhiên, cần kiểm thử trải nghiệm đăng nhập, quyền nguồn và hiệu năng.

### 5.3. Service identity nếu connector hỗ trợ

Một số môi trường hoặc connector có thể hỗ trợ danh tính dịch vụ được quản lý. Khi dùng:

- Danh tính phải do tổ chức quản lý.
- Chỉ cấp quyền nguồn tối thiểu cần thiết.
- Có owner, quy trình xoay vòng secret hoặc quản lý credential.
- Có giám sát và quy trình thu hồi.
- Xác minh connector thực sự hỗ trợ phương thức này.

Không tự giả định mọi data source đều có tùy chọn service account.

### 5.4. So sánh credential mode

| Tiêu chí | Owner's credentials | Viewer credentials | Service identity nếu hỗ trợ |
| --- | --- | --- | --- |
| Danh tính truy vấn | Owner/credential owner | Người xem | Danh tính dịch vụ |
| Cần người xem có quyền nguồn? | Thường không, tùy connector | Thường có | Thường không cần quyền cá nhân, nhưng service identity phải có |
| Rủi ro chính | Chia sẻ rộng dữ liệu mà owner đọc được | Thiếu quyền hoặc đăng nhập ở nguồn | Quản lý credential và quyền service identity |
| Phù hợp | Report được quản trị tập trung, dữ liệu đã phê duyệt để chia sẻ | Quyền nguồn phải áp dụng theo từng người xem | Quy trình doanh nghiệp cần danh tính tích hợp được quản lý |

Tên và hành vi credential có thể khác theo connector. Kiểm tra tài liệu và cài đặt của data source cụ thể trước khi phát hành.

## 6. Quyền ở data source và hệ thống nguồn

### 6.1. Data source có quyền riêng

Trong Data Studio/Looker Studio, report có thể tham chiếu một data source được nhúng hoặc data source tái sử dụng. Quyền chỉnh sửa data source, quyền dùng data source và quyền truy cập report có thể được quản lý riêng.

Kiểm tra:

- Ai là owner của data source?
- Ai có thể chỉnh sửa cấu hình kết nối?
- Credential mode đang là gì?
- Ai được phép dùng data source trong report?
- Data source có được chia sẻ riêng hay không?
- Có nguồn nào trong report dùng credential mode khác không?

### 6.2. Quyền hệ thống nguồn

Ví dụ:

- Google Sheets: quyền Viewer/Editor trên spreadsheet và quyền của credential owner.
- BigQuery: IAM role, dataset/table access, authorized view hoặc row-level policy theo cách triển khai.
- SQL database: login, schema/table permission và network access.
- File lưu trữ: quyền truy cập thư mục và file.

Nếu owner credentials được dùng, quyền nguồn thường được đánh giá theo danh tính owner; không mặc định quyền của người xem sẽ tự lọc dữ liệu. Nếu cần giới hạn theo người xem, phải thiết kế và kiểm thử cơ chế bảo mật tương ứng, hoặc dùng viewer credentials khi connector hỗ trợ.

### 6.3. Dữ liệu kết hợp từ nhiều nguồn

Một report có thể dùng nhiều data source. Mỗi nguồn có thể có credential, quyền và độ mới khác nhau. Khi blend data:

- Xác định nguồn nào cung cấp từng trường.
- Kiểm tra khóa join và grain.
- Kiểm tra quyền của từng nguồn.
- Xác nhận cách xử lý khi một nguồn lỗi hoặc chậm.
- Không giả định tất cả nguồn có cùng thời điểm dữ liệu.

Một bảng hiển thị số liệu mới từ BigQuery và số liệu cũ từ Google Sheets có thể tạo ra kết quả sai lệch dù report vẫn tải thành công.

## 7. Kiểm soát phạm vi dữ liệu trước khi chia sẻ

### 7.1. Xác định mức nhạy cảm

Phân loại tối thiểu:

- Công khai.
- Nội bộ.
- Mật theo phòng ban hoặc nhóm nghiệp vụ.
- Nhạy cảm cao như tài chính chi tiết, dữ liệu khách hàng hoặc nhân sự.

Phân loại phải theo chính sách tổ chức. Không suy luận rằng một dashboard chỉ có biểu đồ tổng hợp nên không nhạy cảm; filter, drill hoặc export có thể làm lộ dữ liệu chi tiết.

### 7.2. Kiểm tra bộ lọc không phải kiểm soát bảo mật

Filter mặc định, page filter, report filter và control chỉ thay đổi góc nhìn của report. Nếu người xem có thể xóa filter hoặc truy cập dữ liệu qua nguồn khác, filter giao diện không bảo vệ dữ liệu.

Khi cần phân tách theo vùng hoặc phòng ban, hãy dùng cơ chế bảo mật ở nguồn hoặc data model được thiết kế phù hợp, chẳng hạn authorized view, row-level policy, bảng ánh xạ quyền hoặc data source riêng theo phạm vi. Kiểm thử bằng danh tính thực tế.

### 7.3. Không dùng dữ liệu giả danh như dữ liệu ẩn danh

Thay tên khách hàng bằng mã ID chưa chắc làm dữ liệu vô danh nếu vẫn có thể kết hợp email, địa chỉ, thời gian hoặc giao dịch để nhận diện. Trước khi chia sẻ bên ngoài, xem xét khả năng tái định danh và giảm chi tiết không cần thiết.

## 8. Hiểu độ mới dữ liệu và cache

### 8.1. Bốn thời điểm khác nhau

| Mốc thời gian | Ý nghĩa |
| --- | --- |
| Source update time | Nguồn dữ liệu được cập nhật lần cuối |
| Source watermark | Mốc dữ liệu mới nhất đã sẵn sàng hoặc được xác nhận |
| Connector/cache freshness | Khoảng thời gian connector cho phép dùng kết quả đã cache trước khi truy vấn lại |
| Report viewed/refreshed time | Thời điểm người dùng mở hoặc yêu cầu tải lại report |

Bốn mốc này không nhất thiết bằng nhau. Người xem mở report lúc 10:00 không có nghĩa nguồn đã cập nhật đến 10:00.

Để tính freshness lag, dùng thời điểm kiểm tra report trừ **thời điểm dữ liệu thực sự có trong kết quả đang hiển thị**. Với KPI kết hợp nhiều nguồn, mốc hiệu lực thường là watermark chậm nhất trong các nguồn bắt buộc. Nếu connector trả về kết quả cache được tạo trước watermark đó, phải dùng thời điểm dữ liệu của kết quả cache cũ hơn; không lấy watermark mới của nguồn để tuyên bố report đã mới.

### 8.2. Cache và data freshness

Data Studio/Looker Studio có thể sử dụng cache hoặc thiết lập data freshness theo connector. Khi cache còn hiệu lực, report có thể hiển thị kết quả truy vấn trước đó thay vì truy vấn nguồn ngay lập tức.

Data freshness setting thường điều khiển khoảng thời gian kết quả có thể được tái sử dụng. Giá trị có sẵn và hành vi phụ thuộc connector, nguồn và cấu hình sản phẩm. Không dùng một con số chung cho Google Sheets, BigQuery và mọi connector.

### 8.3. Refresh report không đồng nghĩa refresh nguồn

Người xem có thể tải lại report hoặc kích hoạt thao tác refresh theo giao diện, nhưng điều đó không đảm bảo:

- Pipeline nguồn đã chạy xong.
- File nguồn đã được cập nhật.
- Cache của mọi connector đã hết hạn.
- Các nguồn trong blended data đã đồng bộ.
- Dữ liệu đã qua kiểm tra chất lượng.

Nếu nguồn là một bảng BigQuery được cập nhật theo batch mỗi giờ, thao tác refresh report lúc 10:15 không thể làm batch 11:00 xuất hiện sớm hơn.

### 8.4. Đặt freshness SLA

Ví dụ:

| Loại báo cáo | Mục tiêu độ mới minh họa | Cách kiểm tra |
| --- | --- | --- |
| Báo cáo điều hành hằng ngày | Dữ liệu đến 06:00 trước 07:00 | Source watermark và lịch pipeline |
| Báo cáo bán hàng trong ngày | Trễ không quá 60 phút | Watermark theo giờ |
| Báo cáo tài chính đã khóa sổ | Phản ánh kỳ đã close | Close status và ngày khóa sổ |
| Báo cáo chiến dịch | Cập nhật sau khi nguồn hoàn tất batch | Batch ID và thời điểm hoàn tất |

SLA phải theo nhịp cập nhật nguồn và quyết định nghiệp vụ. Báo cáo tài chính tháng không cần giả vờ real-time nếu nguồn chỉ được xác nhận sau khóa sổ.

## 9. Hiển thị thời điểm dữ liệu trên báo cáo

### 9.1. Dùng watermark có ý nghĩa

Một nhãn nên nói rõ:

- Dữ liệu cập nhật đến thời điểm nào.
- Múi giờ áp dụng.
- Kỳ nghiệp vụ đang được báo cáo.
- Trạng thái kiểm tra chất lượng nếu cần.

Ví dụ:

`Dữ liệu nguồn đến: 15/12/2026 06:00 ICT | Batch: SALES_20261215_0600 | Kiểm tra: PASS`

Không chỉ dùng hàm thời gian hiện tại trên report để thay thế source watermark. Thời gian hiện tại cho biết report được xem hoặc render lúc nào, không cho biết dữ liệu nguồn đã cập nhật đến đâu.

### 9.2. Tạo trường watermark từ nguồn

Tốt nhất nguồn dữ liệu hoặc pipeline ghi một bảng metadata có:

- Dataset hoặc table name.
- Batch ID.
- Source watermark.
- Pipeline completed time.
- Row count.
- Quality status.
- Environment.

Report đọc metadata này và hiển thị cùng kỳ dữ liệu. Nếu có nhiều nguồn, hiển thị watermark riêng hoặc nêu rõ watermark chậm nhất dùng cho chỉ số tổng hợp.

### 9.3. Khi một nguồn chậm hơn các nguồn khác

Ví dụ:

| Nguồn | Watermark |
| --- | --- |
| Orders | 10:00 |
| Returns | 09:00 |
| Inventory | 09:30 |

Nếu KPI Net Sales phụ thuộc Orders và Returns, watermark của kết quả có thể chỉ đáng tin đến 09:00 nếu quy tắc nghiệp vụ cần cả hai nguồn. Không hiển thị 10:00 chỉ vì Orders là nguồn có watermark mới nhất.

## 10. Kiểm thử bằng tài khoản người xem

### 10.1. Vì sao phải thử bằng tài khoản khác owner?

Owner thường có quyền rộng hơn người xem và có thể đã đăng nhập sẵn vào nguồn dữ liệu. Vì vậy, mở report bằng tài khoản owner không chứng minh người nhận sẽ có trải nghiệm tương tự.

Dùng tài khoản kiểm thử đại diện cho:

- Người xem nội bộ có quyền Viewer.
- Người xem thuộc một phòng ban hoặc vùng cụ thể.
- Người không thuộc nhóm được chia sẻ.
- Người nhận bên ngoài nếu được phép.
- Editor hoặc data source owner khi kiểm tra khả năng bảo trì.

### 10.2. Checklist kiểm thử

1. Đăng nhập đúng tài khoản thử nghiệm.
2. Mở link report trong phiên mới hoặc cửa sổ trình duyệt riêng.
3. Xác nhận report mở được và không yêu cầu quyền ngoài dự kiến.
4. Kiểm tra trang, chart, filter và date range.
5. Kiểm tra dữ liệu chỉ nằm trong phạm vi người dùng được phép.
6. Kiểm tra data source credential có yêu cầu xác thực nguồn không.
7. So sánh số liệu với nguồn chuẩn hoặc một bản đối soát.
8. Kiểm tra source watermark và freshness SLA.
9. Thử thao tác export/download nếu quyền cho phép.
10. Kiểm tra người dùng không thể chỉnh sửa report khi chỉ được cấp Viewer.
11. Kiểm tra người không được chia sẻ không mở được report.
12. Ghi kết quả, thời điểm và tài khoản/nhóm đã thử.

### 10.3. Không chỉ thử một tài khoản

Nếu report có nhiều nhóm người dùng, thử tối thiểu một tài khoản cho mỗi nhóm quyền khác nhau. Một tài khoản có thể đồng thời thuộc nhiều Google Groups; hãy kiểm tra quyền cộng dồn và direct share.

Không yêu cầu người dùng chia sẻ mật khẩu để kiểm thử. Dùng tài khoản test được tổ chức phê duyệt hoặc quy trình xác minh quyền do quản trị viên thực hiện.

## 11. Đối soát quyền và độ mới sau khi chia sẻ

### 11.1. Ma trận xác minh

| Persona | Quyền report | Credential mode | Phạm vi dữ liệu kỳ vọng | Freshness kỳ vọng |
| --- | --- | --- | --- | --- |
| Executive | Viewer | Owner hoặc service identity được duyệt | Tổng hợp toàn doanh nghiệp | Đến watermark đã công bố |
| Sales Manager North | Viewer | Viewer credentials hoặc nguồn đã lọc đúng | Chỉ vùng North | Theo SLA bán hàng |
| Finance Analyst | Viewer/Editor theo nhiệm vụ | Credential được Finance duyệt | Finance detail được phép | Theo close status |
| External Partner | Viewer theo phê duyệt | Nguồn giới hạn theo hợp đồng | Chỉ dữ liệu đối tác | Theo lịch đã cam kết |
| Người không được cấp quyền | Không có | Không áp dụng | Không xem được report | Không áp dụng |

### 11.2. Kiểm tra chéo

Với từng persona, xác nhận:

- Report access đúng.
- Data source permission đúng.
- Credential mode đúng.
- Source ACL hoặc data policy đúng.
- Report filter không bị nhầm là bảo mật.
- Watermark và cache freshness được hiểu đúng.
- Export và link access không mở rộng phạm vi.

Nếu một người nhìn thấy dữ liệu vượt quyền, tạm dừng phân phối report liên quan, thu hẹp quyền hoặc ngắt kết nối chia sẻ theo quy trình sự cố, xác định đường cấp quyền và phạm vi dữ liệu đã truy cập trước khi mở lại.

## 12. Quy trình chia sẻ an toàn

1. Xác định owner, mục đích và đối tượng người xem.
2. Phân loại dữ liệu và phạm vi được phép chia sẻ.
3. Chọn report Viewer hoặc Editor theo nhiệm vụ.
4. Ưu tiên nhóm do tổ chức quản lý khi audience ổn định.
5. Kiểm tra domain, link policy và external sharing.
6. Xác định credential mode cho từng data source.
7. Kiểm tra quyền ở hệ thống nguồn và quy tắc lọc dữ liệu.
8. Thiết lập freshness theo connector và SLA nghiệp vụ.
9. Hiển thị source watermark và trạng thái dữ liệu.
10. Kiểm thử bằng tài khoản đại diện.
11. Đối soát số liệu với nguồn chuẩn.
12. Ghi nhận người duyệt, người nhận, quyền và ngày hiệu lực.
13. Theo dõi lỗi truy cập, yêu cầu hỗ trợ và thay đổi nguồn.
14. Rà soát và thu hồi quyền khi không còn nhu cầu.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Owner xem được nhưng Viewer bị lỗi | Viewer credentials yêu cầu quyền nguồn hoặc chưa xác thực | Kiểm tra credential mode và quyền nguồn của viewer |
| Viewer mở report nhưng thấy quá nhiều dữ liệu | Owner credentials có quyền nguồn rộng; filter chỉ là giao diện | Kiểm tra source identity, data policy và phạm vi report |
| Người xem thấy trang nhưng biểu đồ lỗi | Một data source khác thiếu credential hoặc permission | Kiểm tra từng nguồn trong report và blended data |
| Report hiển thị số liệu cũ | Cache còn hiệu lực hoặc pipeline nguồn chưa hoàn tất | Kiểm tra source watermark, batch và freshness setting |
| Refresh report nhưng số liệu không đổi | Cache chưa hết hạn hoặc nguồn không có dữ liệu mới | Kiểm tra connector cache và source update time |
| Người nhận không mở được link | Sai tài khoản, chưa được share hoặc domain policy chặn | Kiểm tra identity, share list và tenant policy |
| Người xem sửa được report | Được cấp Editor qua direct share hoặc nhóm | Rà soát quyền trực tiếp và quyền nhóm |
| Thu hồi direct share nhưng vẫn truy cập được | Quyền còn qua Google Group hoặc link policy | Kiểm tra toàn bộ đường cấp quyền |
| Số liệu blend không cùng thời điểm | Nguồn có watermark và cache khác nhau | Hiển thị watermark từng nguồn và kiểm tra join |
| Report mới nhưng dữ liệu chưa được kiểm tra | Chỉ kiểm tra thời điểm refresh, bỏ qua data quality | Thêm control totals, row count và quality status |

## 14. Bài thực hành: xác minh báo cáo Sales sau khi chia sẻ

**Tình huống:** nhóm BI chia sẻ report Sales Performance cho bốn persona:

- Executive: xem tổng doanh thu toàn công ty.
- Sales Manager North: xem dữ liệu vùng North.
- Finance Analyst: xem doanh thu, hoàn tiền và đối soát.
- External Partner: xem báo cáo tổng hợp chiến dịch được phê duyệt.

Report dùng hai data source:

- Google Sheets chứa mục tiêu bán hàng, cập nhật mỗi ngày lúc 06:00 ICT.
- BigQuery chứa giao dịch bán hàng và hoàn tiền, batch hoàn tất theo giờ.

Cấu hình hiện tại:

- Data source Google Sheets dùng Owner's credentials của BI owner.
- Data source BigQuery dùng Viewer credentials.
- Sales Manager North được chia sẻ report với quyền Viewer và thuộc nhóm truy cập vùng North ở nguồn BigQuery.
- Executive được chia sẻ Viewer qua nhóm nội bộ.
- Finance Analyst được chia sẻ Viewer; cần truy cập cả dữ liệu hoàn tiền.
- External Partner được chia sẻ qua danh tính guest đã được phê duyệt, chỉ xem report tổng hợp.

Watermark tại thời điểm kiểm tra:

| Nguồn | Watermark |
| --- | --- |
| Sales targets (Sheets) | 15/12/2026 06:00 ICT |
| Orders (BigQuery) | 15/12/2026 09:30 ICT |
| Returns (BigQuery) | 15/12/2026 09:00 ICT |

SLA yêu cầu dashboard Sales Performance phản ánh đầy đủ Orders và Returns với độ trễ không quá 60 phút sau watermark chậm nhất. Vì Net Sales cần cả hai nguồn giao dịch và hoàn tiền, watermark hiệu lực của KPI này là 09:00 ICT.

Trong bài tập, kết quả cache được kiểm tra phản ánh dữ liệu đến đúng watermark hiệu lực 09:00 ICT. Watermark của Sales targets là mốc cập nhật riêng cho kế hoạch và được hiển thị độc lập.

**Yêu cầu:**

1. Lập ma trận quyền report và data source cho bốn persona.
2. Xác định persona nào cần Viewer, persona nào có thể cần Editor.
3. Giải thích vì sao quyền Viewer trên report không tự cấp quyền đọc BigQuery.
4. Đánh giá rủi ro khi Google Sheets dùng Owner's credentials.
5. Đề xuất cách kiểm soát Sales Manager North chỉ xem vùng North.
6. Xác định watermark phù hợp cho Net Sales và tính độ trễ nếu report được kiểm tra lúc 09:45 ICT.
7. Nêu các bước kiểm thử bằng tài khoản thật cho External Partner.
8. Đề xuất điều kiện để đánh dấu report đã sẵn sàng chia sẻ.
9. Liệt kê các quyền cần rà soát khi Sales Manager chuyển sang vùng South.

### 14.1. Phần tự đối chiếu

- Cả bốn persona chỉ cần xem report theo tình huống, nên mặc định là Viewer. Không cấp Editor nếu không có nhiệm vụ sửa report hoặc data source.
- Viewer trên report chỉ xác nhận quyền mở nội dung. Với BigQuery Viewer credentials, từng người xem cần xác thực và có quyền nguồn tương ứng.
- Google Sheets dùng Owner's credentials có thể cung cấp cho người xem dữ liệu mà BI owner đọc được. Cần xác minh file chỉ chứa mục tiêu được phép chia sẻ, hoặc chuyển sang nguồn/credential phù hợp với chính sách.
- Sales Manager North cần được giới hạn tại nguồn hoặc data layer theo danh tính/nhóm North; filter hiển thị trên report không đủ làm kiểm soát bảo mật.
- Net Sales phụ thuộc cả Orders và Returns nên dùng watermark chậm nhất **09:00 ICT**.
- Độ trễ tại 09:45 = 45 phút, đạt SLA 60 phút. Tuy nhiên, cần xác minh batch hoàn tất và quality checks trước khi kết luận dữ liệu đã sẵn sàng.
- External Partner cần được thử bằng guest account thật: mở đúng link, chỉ thấy audience/report đã duyệt, không truy cập được dữ liệu chi tiết hoặc nguồn, kiểm tra export và thời hạn guest access.
- Trước khi chia sẻ: xác nhận danh sách người nhận, credential mode, quyền nguồn, watermark, quality checks, số liệu đối soát, export policy và người duyệt.
- Khi Sales Manager chuyển sang South: cập nhật nhóm North/South, kiểm tra direct share và nhóm khác, kiểm tra quyền BigQuery, xác minh bằng tài khoản đại diện và lưu audit trail.

**Ghi nhớ:** Quyền mở report, quyền dùng data source và quyền đọc hệ thống nguồn là ba lớp khác nhau. Credential mode quyết định danh tính truy vấn; cache và lịch cập nhật quyết định độ mới; watermark cho biết dữ liệu thực sự phản ánh đến đâu. Luôn kiểm thử bằng tài khoản người xem thực tế trước khi chia sẻ rộng.
