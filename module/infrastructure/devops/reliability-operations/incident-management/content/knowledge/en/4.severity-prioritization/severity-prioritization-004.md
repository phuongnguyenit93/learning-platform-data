# Đánh giá mất dữ liệu, sai dữ liệu và nguy cơ lộ thông tin

Trong quản lý sự cố dịch vụ, một giao dịch được trả về thành công chưa chắc đã đúng; một cụm máy chủ đã khỏe chưa chắc dữ liệu được khôi phục; một lỗi chỉ tác động đến một tenant chưa chắc ít nghiêm trọng nếu dữ liệu của tenant đó bị lộ ra ngoài. **Mất dữ liệu, sai dữ liệu và nguy cơ lộ thông tin** là ba loại tác động phải được đánh giá riêng vì có cách phát hiện, mức độ đảo ngược và hậu quả khác nhau.

Bài học thuộc chương **Phân cấp và ưu tiên** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu là giúp người trực, Incident Commander (IC), chủ dữ liệu và nhóm an ninh phối hợp từ phát hiện, đánh giá severity, chặn tổn hại, điều tra, xác nhận phục hồi, truyền thông khẩn cấp đến postmortem không đổ lỗi và cải tiến runbook.

> **Quy tắc quyết định:** Đánh giá sự cố dữ liệu dựa trên **bản chất dữ liệu, phạm vi đối tượng bị ảnh hưởng, hậu quả thực tế hoặc có căn cứ, thời gian phơi nhiễm/sai lệch, khả năng khôi phục và độ chắc chắn của chứng cứ**. Không dùng tỷ lệ lỗi HTTP, phần trăm khách hàng hay số bản ghi như thước đo duy nhất.

Các mức `SEV1–SEV4` được dùng dưới đây chỉ là **thang minh họa để học cách lập luận**, không phải chuẩn chung. Tổ chức phải dùng định nghĩa severity, cơ chế khai báo sự cố bảo mật, quyền truy cập chứng cứ, nghĩa vụ thông báo và quy trình khôi phục đã được phê duyệt của mình.

## 1. Phân biệt ba dạng tác động đến dữ liệu

### 1.1. Mất dữ liệu (data loss)

**Mất dữ liệu** xảy ra khi nội dung lẽ ra phải được lưu giữ hoặc có thể truy xuất không còn sẵn có đúng như yêu cầu nghiệp vụ. Tác động có thể là vĩnh viễn hoặc tạm thời; hiện tượng “không đọc được” không tự động chứng minh dữ liệu đã bị xóa.

Ví dụ:

- Người dùng cập nhật hồ sơ thành công nhưng bản ghi biến mất sau thao tác rollback hoặc failover.
- Hệ thống lưu trữ xóa nhầm một tập đối tượng; backup chỉ chứa dữ liệu đến 30 phút trước.
- Hàng đợi mất một số message chưa được xử lý; đơn hàng chưa bao giờ đến hệ thống downstream.
- Partition không truy cập được khiến dữ liệu hiện không đọc được, nhưng dữ liệu vẫn tồn tại trên bản sao khỏe.

Phải phân biệt **mất khả năng truy cập** với **mất nội dung thật**. Khi chưa có bằng chứng, ghi “không truy xuất được dữ liệu” thay vì khẳng định “dữ liệu đã bị xóa vĩnh viễn”. Dù vậy, nếu khả năng mất vĩnh viễn là đáng kể, không được trì hoãn escalation chỉ vì chưa thể chứng minh.

### 1.2. Sai dữ liệu (data corruption / incorrect data)

**Sai dữ liệu** là trạng thái dữ liệu hoặc kết quả nghiệp vụ không đáp ứng các bất biến đã thống nhất, dù bản ghi vẫn tồn tại và API có thể trả `200 OK`.

Các hình thức thường gặp:

| Dạng sai lệch | Ví dụ | Hậu quả có thể xảy ra |
|---|---|---|
| Sai giá trị | Giá bán, thuế, số dư, quyền lợi hoặc điểm thưởng sai | Tranh chấp giao dịch, thiệt hại tài chính, khó đối soát |
| Sai quan hệ/trạng thái | Thanh toán đã ghi nhận nhưng đơn vẫn ở trạng thái chờ | Giao hàng sai, hoàn tiền nhầm, trải nghiệm khách hàng không nhất quán |
| Ghi trùng | Một lần thanh toán tạo hai hiệu ứng ghi tiền | Thu phí trùng, dữ liệu kế toán không chính xác |
| Ghi thiếu | Một phần batch không được cập nhật, trong khi job báo thành công | Báo cáo thiếu, hệ thống phụ thuộc đưa ra quyết định sai |
| Dữ liệu cũ vượt ngưỡng | Màn hình tồn kho hiển thị dữ liệu từ nhiều giờ trước | Bán vượt tồn kho, quyết định trên dữ liệu lỗi thời |
| Sai đối tượng/khóa | Gán tài liệu của khách hàng A cho đơn của B | Vừa sai dữ liệu vừa có thể tạo nguy cơ lộ thông tin |

Các hệ thống có **eventual consistency** có thể tạm thời khác trạng thái giữa các bản sao trong khoảng được thiết kế. Chỉ xem là incident khi độ lệch vượt hợp đồng nghiệp vụ, vi phạm bất biến, gây hại hoặc kéo dài quá ngưỡng cho phép; phải nêu ngưỡng và thời điểm so sánh.

### 1.3. Nguy cơ lộ thông tin (potential information exposure)

**Lộ thông tin** liên quan đến tính bí mật: dữ liệu được hiển thị, truyền, lưu hoặc cho phép truy cập vượt quá phạm vi được ủy quyền. Một cấu hình sai tạo đường truy cập trái phép có thể là **nguy cơ lộ**, ngay cả khi chưa có bằng chứng ai đã xem; không được đồng nhất “chưa thấy log truy cập” với “không ai truy cập”.

Ví dụ:

- API thiếu kiểm tra quyền đối tượng, khiến tenant A có thể đọc dữ liệu tenant B.
- File xuất báo cáo chứa thông tin nhạy cảm được đặt ở đường dẫn công khai.
- Token, thông tin xác thực hoặc dữ liệu người dùng xuất hiện trong log được chia sẻ rộng.
- Snapshot/backup có thông tin nhạy cảm bị cấp quyền đọc không phù hợp.
- Một email thông báo gửi nhầm tài liệu cho người nhận không được phép.

Cần phân biệt các trạng thái điều tra:

| Trạng thái | Điều đã biết | Cách diễn đạt |
|---|---|---|
| **Phát hiện điểm yếu có thể dẫn đến lộ** | Có đường truy cập hoặc cấu hình đáng ngờ; chưa xác minh dữ liệu đã được tiếp cận | “Có khả năng truy cập ngoài phạm vi cho phép; đang xác minh” |
| **Xác nhận có thể đọc được trái phép** | Đã chứng minh tài khoản không được ủy quyền có thể đọc nội dung | “Đã xác nhận đường truy cập trái phép; chưa xác minh có lượt truy cập thực tế” |
| **Có bằng chứng đã được truy cập/chia sẻ** | Log, audit, báo cáo đối tác hoặc chứng cứ khác chứng minh hành vi | “Đã xác nhận truy cập/chia sẻ trái phép trong phạm vi được kiểm tra” |
| **Chưa xác định đầy đủ** | Log thiếu, dữ liệu lưu nơi khác hoặc không biết bản sao đã được tạo chưa | “Phạm vi và mức tiếp cận chưa xác định đầy đủ” |

Không tuyên bố “dữ liệu đã bị đánh cắp” chỉ từ một cấu hình sai. Đồng thời, **thiếu bằng chứng khai thác không có nghĩa an toàn**: thời gian mở quyền, loại dữ liệu và khả năng bị truy cập vẫn phải được đưa vào đánh giá và escalation.

### 1.4. Ba dạng có thể xảy ra đồng thời

Một thay đổi mã hóa sai có thể làm không đọc được dữ liệu, tạo bản ghi bị hỏng và vô tình ghi thông tin nhạy cảm ra log. Một lỗi ánh xạ tenant có thể làm kết quả sai cho cả người nhận lẫn người sở hữu dữ liệu, đồng thời tiết lộ thông tin.

Đừng ép incident vào đúng một nhãn. Trong hồ sơ, ghi **loại tác động đã xác nhận**, **loại tác động còn nghi ngờ** và **mức độ chắc chắn** cho từng loại. Severity cuối cùng phải phản ánh hậu quả đáng kể nhất có căn cứ và điều kiện ngoại lệ của tổ chức.

## 2. Đánh giá phạm vi: dữ liệu nào, của ai và ở đâu?

### 2.1. Xác định tài sản và mức nhạy cảm

Một bản ghi log vận hành không chứa thông tin nhạy cảm, bản ghi thanh toán, lịch sử bệnh án, khóa truy cập dịch vụ và tài liệu nội bộ không có cùng mức hậu quả khi mất hoặc lộ. Chủ dữ liệu cần xác định **mức phân loại** theo chính sách thực tế của tổ chức.

Các câu hỏi đầu tiên:

1. **Loại dữ liệu:** nội dung người dùng tạo, đơn hàng, lịch sử giao dịch, thông tin tài khoản, dữ liệu cá nhân, bí mật xác thực, cấu hình, bản ghi audit?
2. **Vai trò dữ liệu:** nguồn sự thật (system of record), bản sao cache, dữ liệu có thể tính lại hay thông tin chỉ tồn tại một lần?
3. **Mức nhạy cảm:** công khai, nội bộ, mật, bị hạn chế theo chính sách; có dữ liệu định danh, tài chính, quyền truy cập hoặc an toàn không?
4. **Quyền sở hữu và đối tượng:** bao nhiêu chủ thể dữ liệu, khách hàng/tenant, đối tác, người dùng ở mỗi nhóm?
5. **Phụ thuộc:** dịch vụ hay hệ thống downstream nào đã nhận/sao chép/sử dụng dữ liệu bị ảnh hưởng?
6. **Hạn sử dụng và lưu giữ:** dữ liệu có cần đáp ứng một hạn nghiệp vụ hoặc nghĩa vụ lưu trữ nào không?

**Không áp các mức nhạy cảm từ ví dụ học thuật vào hệ thống thật.** Chỉ người được ủy quyền theo chính sách của tổ chức mới xác nhận phân loại chính thức và yêu cầu xử lý.

### 2.2. Phạm vi được xác nhận và phạm vi có khả năng bị ảnh hưởng

Nên lưu ít nhất ba tập:

- **Confirmed affected:** các bản ghi/chủ thể đã chứng minh bị mất, sai hoặc lộ bằng chứng cụ thể.
- **Potentially affected:** tập còn có khả năng ảnh hưởng do cùng đường ghi, quyền truy cập, thời gian lỗi hoặc nguồn dữ liệu nhưng chưa kiểm chứng.
- **Verified unaffected:** tập đã được kiểm tra bằng phương pháp có độ bao phủ đủ tin cậy và kết luận không bị tác động.

Ví dụ: xác minh 120 hóa đơn bị tính sai; thay đổi tính toán đã được triển khai cho 6.000 hóa đơn trong khoảng thời gian sự cố. Không ghi “chỉ 120 bị ảnh hưởng” khi mới kiểm tra một phần. Báo cáo phải nêu **120 hóa đơn sai đã xác nhận; tối đa 6.000 hóa đơn thuộc phạm vi cần đối soát**, rồi cập nhật khi xác minh xong.

Với dữ liệu lộ, số tài khoản có thể truy cập một đối tượng **không đồng nghĩa số người đã thực sự truy cập**. Ghi riêng số tài khoản có khả năng tiếp cận, số lượt truy cập xác nhận và phạm vi mà log không đủ kết luận.

### 2.3. Các thước đo phù hợp từng dạng

| Loại tác động | Câu hỏi và thước đo | Cạm bẫy |
|---|---|---|
| Mất dữ liệu | Số đối tượng mất, khoảng thời gian ghi không phục hồi, transaction/event ID thiếu, RPO thực tế, tập người dùng không thể khôi phục | “Có backup” không có nghĩa backup đầy đủ và có thể restore an toàn |
| Sai dữ liệu | Số đối tượng vi phạm bất biến, số giao dịch sai, giá trị/tiền ảnh hưởng, độ trễ phát hiện, mức lan sang downstream | Đếm record mà bỏ qua một record điều khiển hàng triệu giao dịch |
| Nguy cơ lộ | Loại dữ liệu, số chủ thể/tập có thể bị tiếp cận, người/cơ chế truy cập, thời gian mở quyền, bằng chứng truy cập và bản sao | Đồng nhất “log không có truy cập” với “không có truy cập” khi log chưa đầy đủ |
| Tác động hỗn hợp | Giao giữa ba tập, hệ thống phụ thuộc, mất khả năng phục vụ hoặc xác minh dữ liệu | Cộng các tập người dùng trùng lặp gây phóng đại hoặc đếm thiếu |

Cần khử trùng theo **định danh phù hợp** (subject ID, transaction ID, order ID, object ID) và bảo vệ những định danh này trong bản ghi incident. Dashboard tổng hợp chỉ nên chứa số liệu cần thiết; danh sách dữ liệu nhạy cảm phải nằm trong hệ thống kiểm soát quyền phù hợp.

## 3. Đánh giá khả năng khôi phục và mức độ không thể đảo ngược

### 3.1. Có bản sao chưa đồng nghĩa có khả năng khôi phục

Với sự cố mất hoặc sai dữ liệu, cần xác minh:

- **Bản gốc hoặc nguồn sự thật nào** đang đáng tin? Có snapshot, backup, nhật ký thay đổi (WAL/binlog/event log) hay dữ liệu đối soát bên ngoài không?
- **Thời điểm bản sao được tạo** so với thời điểm bắt đầu lỗi: backup sau khi dữ liệu đã sai có thể chứa chính lỗi đó.
- **Tính độc lập:** bản sao có nằm ở cùng tài khoản, vùng, miền quyền hoặc tuyến replication đã bị ảnh hưởng không?
- **Tính nhất quán:** snapshot có bảo toàn quan hệ giữa bảng, message offset và trạng thái giao dịch hay chỉ lưu từng phần?
- **Thời gian restore:** khôi phục tới trạng thái dùng được cần bao lâu, có gây gián đoạn mới, mất thay đổi hợp lệ sau mốc khôi phục hay không?
- **Khả năng kiểm chứng:** đã thực sự restore trong môi trường cô lập và đối soát kết quả chưa?

Một hệ thống có thể có backup “thành công” nhưng **không khôi phục được** vì khóa giải mã không còn, đối tượng không đầy đủ, bản sao nằm trong cùng vùng hỏng hoặc các bản ghi sau backup không thể replay an toàn.

### 3.2. Phân biệt RPO, RTO và mất dữ liệu thực tế

- **RPO (Recovery Point Objective):** mức mất dữ liệu theo thời gian mà tổ chức đặt mục tiêu chịu được trong kịch bản khôi phục.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục chức năng/dịch vụ theo định nghĩa đã thống nhất.
- **Recovery point thực tế:** thời điểm dữ liệu cuối cùng có thể được khôi phục chính xác, đã xác minh.
- **Mất dữ liệu thực tế:** những thay đổi/đối tượng hợp lệ không thể tái tạo hoặc truy xuất sau khi thực hiện kế hoạch khôi phục.

Ví dụ, backup gần nhất lúc 10:00; sự cố lúc 10:17; nhật ký giao dịch xác thực còn đủ để replay đến 10:15. **Không kết luận đã mất 17 phút dữ liệu**, vì có thể khôi phục đến 10:15; cũng không khẳng định chỉ mất 2 phút trước khi đối soát và xác minh nhật ký replay. RPO không phải số phút mất dữ liệu đo được.

Công thức ước lượng theo thời điểm (chỉ có ý nghĩa khi dữ liệu ghi tương đối liên tục và mốc đáng tin):

```text
Khoảng thiếu tiềm năng =
  thời điểm ghi cuối cần được bảo toàn
  - thời điểm dữ liệu cuối đã được xác minh khôi phục chính xác

Mất thực tế =
  tập thao tác hợp lệ không khôi phục/không tái tạo được
  (cần xác nhận bằng định danh và đối soát, không chỉ trừ thời gian)
```

### 3.3. Các nhóm khôi phục để dùng khi phân cấp

| Trạng thái khôi phục | Bằng chứng cần có | Ý nghĩa severity |
|---|---|---|
| **Khôi phục đã kiểm chứng** | Restore cô lập, đối soát theo khóa và bất biến, dữ liệu đủ và an toàn | Có cơ sở giảm mức hậu quả dự kiến, nhưng vẫn ghi ảnh hưởng đã xảy ra |
| **Có khả năng khôi phục, chưa kiểm chứng** | Tồn tại backup/log phù hợp nhưng chưa thử hoặc thiếu một số thành phần | Không tự hạ severity chỉ vì “có bản backup” |
| **Khôi phục một phần** | Một tập khôi phục được; phần còn lại chưa xác định hoặc không thể phục hồi | Cần định lượng và công bố rõ phần dữ liệu chưa hoàn tất |
| **Không thể khôi phục** | Đã xác minh thiếu mọi nguồn đáng tin hoặc đối soát thất bại không sửa được | Hậu quả có thể đặc biệt nghiêm trọng, tùy bản chất dữ liệu |
| **Đang gây sai/mất mới** | Luồng ghi hoặc job lỗi còn hoạt động | Priority khống chế rất cao; severity đánh giá theo tác động thực và rủi ro có căn cứ |

Với dữ liệu lộ, **thu hồi quyền truy cập không đảo ngược được kiến thức mà người nhận có thể đã thu được**. Vì vậy “đã đóng public bucket” là bằng chứng khống chế đường truy cập, chưa phải bằng chứng các bản sao được thu hồi hoặc không có truy cập trước đó.

## 4. Định nghĩa severity theo hậu quả dữ liệu

### 4.1. Ma trận minh họa về mức tác động

| Khung severity tham khảo | Mất dữ liệu | Sai dữ liệu | Lộ thông tin / nghi ngờ lộ |
|---|---|---|---|
| **SEV1 — Đặc biệt nghiêm trọng** | Mất không thể phục hồi dữ liệu thiết yếu ở phạm vi lớn hoặc gây hậu quả đặc biệt nghiêm trọng | Sai trạng thái cốt lõi gây tổn hại đáng kể, diện rộng hoặc khó đảo ngược | Xác nhận hoặc có căn cứ mạnh về phơi nhiễm dữ liệu rất nhạy cảm với hậu quả lớn theo chính sách |
| **SEV2 — Nghiêm trọng** | Mất một tập dữ liệu quan trọng, khả năng khôi phục chưa chắc chắn hoặc gián đoạn nặng | Dữ liệu nghiệp vụ sai ảnh hưởng đáng kể, cần đối soát và sửa chữa | Đường truy cập trái phép đã xác minh hoặc rủi ro nghiêm trọng trên tập nhạy cảm, phạm vi đang điều tra |
| **SEV3 — Trung bình** | Mất hẹp, dữ liệu có thể khôi phục đã được kiểm chứng, hậu quả giới hạn | Sai hẹp, phát hiện sớm, sửa được an toàn và chưa lan rộng | Sai cấu hình phạm vi giới hạn, không có bằng chứng phơi nhiễm nội dung nhạy cảm, sau khi đánh giá chuyên trách |
| **SEV4 — Thấp** | Lỗi trên dữ liệu không quan trọng hoặc bản sao có thể tái tạo, không gây hại đáng kể | Sai hiển thị nhỏ, không ảnh hưởng kết quả nghiệp vụ và không tạo tồn dư | Sự kiện không tiếp cận dữ liệu nhạy cảm, tác động được xác nhận là nhỏ theo chính sách |

Bảng này là **khung suy nghĩ, không phải công cụ tự động chấm điểm**. Một bản ghi duy nhất có thể chứa bí mật truy cập quan trọng, nên số lượng nhỏ không đủ để hạ mức. Một sự cố không thể phục hồi dữ liệu của một khách hàng có nghĩa vụ quan trọng cũng có thể rất nặng. Ngược lại, mất một bản cache công khai có thể tái tạo nhanh không tương đương mất dữ liệu nguồn.

Không đưa ra con số phổ quát như “hơn 100 khách hàng = SEV1”. Ngưỡng thực phải được xây dựng từ phân loại dữ liệu, hành trình người dùng, SLO/nghĩa vụ nghiệp vụ và được chủ dữ liệu cùng vai trò an ninh/pháp lý phù hợp phê duyệt.

### 4.2. Các tín hiệu buộc phải đánh giá khẩn

Không chờ ngưỡng phần trăm khi có:

1. **Dữ liệu có thể bị hủy không thể phục hồi** hoặc job/replication tiếp tục phá hủy bản tốt.
2. **Dữ liệu cá nhân/nhạy cảm hoặc bí mật xác thực** có thể đã được truy cập bởi chủ thể không được phép.
3. **Sai tiền, sai quyền sở hữu hoặc sai đối tượng** có nguy cơ gây thiệt hại và lan đến nhiều hệ thống.
4. **Bằng chứng bị mất hoặc audit không đầy đủ** trong sự cố tiềm tàng nghiêm trọng.
5. **Tác động đến an toàn, nghĩa vụ hợp đồng hay quy trình cần tính toàn vẹn cao** theo phân loại của tổ chức.

Các tín hiệu này kích hoạt **triage thận trọng và escalation chuyên biệt**. Chúng không mặc định có cùng SEV trong mọi công ty. IC xác nhận mức tạm thời theo chính sách, giao chủ dữ liệu/nhóm bảo mật điều tra và cập nhật khi có thêm bằng chứng.

### 4.3. Tách severity khỏi priority

Severity là **mức nghiêm trọng của tác động**; priority xác định **hành động phải làm trước**. Ví dụ:

- Mới xác nhận 4 bản ghi đang bị ghi sai trong một job; mức hậu quả hiện tại có thể được đánh giá tạm thời là SEV3. Nhưng job sắp chạy lại trên toàn bộ khách hàng: **dừng job an toàn ngay** có thể là P0.
- Một sự cố đã làm mất nhiều dữ liệu trong quá khứ có severity đỉnh SEV1. Khi việc khôi phục được xác nhận và không còn nguy cơ mới, ưu tiên viết postmortem/sửa thiết kế có thể được lập lịch theo chính sách.
- Một link báo cáo nhạy cảm đã mở công khai: hành động **thu hồi truy cập** có thể cần ưu tiên ngay trước khi kết luận có người tải dữ liệu hay chưa. Nhãn severity được điều chỉnh theo mức ảnh hưởng và bằng chứng.

Cần lưu riêng **severity hiện tại**, **severity đỉnh**, **priority cho hành động**, **độ tin cậy** và **trạng thái incident**; không hạ lịch sử tác động khi tình hình ổn định.

## 5. Quy trình triage ban đầu: giữ bằng chứng và chặn thiệt hại

### 5.1. Chu trình quyết định

```mermaid
flowchart TD
    A["Nhận tín hiệu mất, sai hoặc nghi lộ dữ liệu"] --> B["Xác định nguồn dữ liệu, chủ sở hữu và tập có thể ảnh hưởng"]
    B --> C["Đánh giá mức nhạy cảm, hậu quả và độ chắc chắn"]
    C --> D{"Có nguy cơ tiếp tục hủy/sai dữ liệu hoặc lộ bí mật?"}
    D -->|"Có/đáng ngờ"| E["IC điều phối khống chế an toàn và escalation chuyên biệt"]
    D -->|"Chưa thấy"| F["Thu thập chứng cứ và phân cấp severity sơ bộ"]
    E --> F
    F --> G["Chứng minh phạm vi và khả năng khôi phục; ghi điều chưa biết"]
    G --> H["Giảm thiểu, khôi phục thử trong môi trường an toàn"]
    H --> I{"Đã xác nhận kết quả đúng và hết đường gây hại?"}
    I -->|"Chưa"| G
    I -->|"Đủ điều kiện theo runbook"| J["Cập nhật trạng thái, truyền thông và hậu kiểm"]
```

Sơ đồ là mô hình phối hợp, **không áp một thủ tục khôi phục giống nhau cho mọi loại dữ liệu**. Nếu sự cố có dấu hiệu bảo mật, vai trò điều phối/ra quyết định thực tế có thể chuyển sang quy trình sự cố an ninh của tổ chức; IC kỹ thuật cần phối hợp nhưng không tự quyết những bước ngoài thẩm quyền.

### 5.2. Năm câu hỏi của 10 phút đầu

1. **Chuyện gì đã được xác nhận?** Bản ghi thiếu, bất biến bị vi phạm, đường truy cập sai quyền, hay mới chỉ là alert?
2. **Đường gây hại còn hoạt động?** Job vẫn ghi, replication vẫn phát tán dữ liệu hỏng, token còn hiệu lực, link công khai còn truy cập được?
3. **Dữ liệu liên quan là gì?** Mức nhạy cảm, nguồn sự thật, chủ dữ liệu, tenant, hệ thống phụ thuộc và nghiệp vụ bị ảnh hưởng?
4. **Bằng chứng nào cần bảo toàn?** Timeline thay đổi, phiên bản triển khai, cấu hình quyền, audit logs, snapshot, transaction IDs, ảnh chụp cấu hình, kết quả đối soát?
5. **Ai cần tham gia?** IC, người trực, chủ dữ liệu, bảo mật, nghiệp vụ, người phụ trách truyền thông/pháp lý theo chính sách?

Ghi câu trả lời cùng **nguồn và thời điểm**. Nếu chưa rõ số người dùng, ghi “chưa xác định” và giao người điều tra, không dùng số 0 để điền bảng.

### 5.3. Các bước khống chế tùy loại sự cố

| Loại | Biện pháp có thể cân nhắc theo runbook | Rủi ro khi làm vội |
|---|---|---|
| Mất dữ liệu đang tiếp diễn | Tạm dừng tiến trình xóa/ghi phá hủy, cô lập tài nguyên, bảo vệ bản sao chưa bị ảnh hưởng | Tiếp tục replication có thể đồng bộ trạng thái đã hỏng sang bản tốt |
| Sai dữ liệu đang tiếp diễn | Ngừng feature/job gây sai, giới hạn thao tác ghi, rollback ứng dụng sau đánh giá | Rollback không tự sửa dữ liệu đã sai; replay thiếu idempotency có thể tạo trùng |
| Nguy cơ lộ thông tin | Thu hẹp quyền truy cập, vô hiệu link công khai, thu hồi/luân chuyển bí mật theo kế hoạch an ninh | Xóa toàn bộ log hoặc thay cấu hình không ghi lại có thể làm mất chứng cứ |
| Kết hợp nhiều dạng | IC lập thứ tự thao tác để tránh “sửa một lỗi, gây lỗi khác” | Restore trực tiếp vào production có thể ghi đè thay đổi hợp lệ mới |

**Bảo toàn chứng cứ không có nghĩa giữ đường gây hại mở.** Khi cần thu hồi quyền hoặc dừng ghi ngay, nhóm có trách nhiệm phải cân bằng khống chế khẩn cấp với việc ghi nhận các trạng thái/metadata cần thiết. Nếu chuyên gia bảo mật yêu cầu quy trình lưu giữ chứng cứ riêng, dùng quy trình đó.

### 5.4. Bảo vệ chứng cứ và thông tin người dùng

Bằng chứng của incident dữ liệu thường là thông tin nhạy cảm. Không chép nguyên dữ liệu cá nhân, token sống, nội dung mật hoặc danh sách người dùng vào phòng chat đại trà hay trang trạng thái công khai. Nên:

- Lưu chứng cứ trong nơi có kiểm soát quyền, mã hóa và chính sách lưu giữ phù hợp; ghi người thu thập, thời điểm, nguồn, phiên bản và phép biến đổi đã thực hiện.
- Dùng mã định danh/đếm tổng hợp hoặc dữ liệu đã che khi chia sẻ rộng; chỉ cấp quyền xem nội dung thô cho người được phân công.
- Tránh chỉnh sửa trực tiếp bản gốc trước khi chụp trạng thái theo quy trình; các bước phục hồi cần tách khỏi nguồn chứng cứ để có thể đối chiếu.
- Ghi khi telemetry thiếu, bị cắt cụt hoặc không đáng tin; không suy “không có truy cập” từ những khoảng log không được thu thập.
- Tuân thủ quy trình xử lý bảo mật, pháp lý và quyền riêng tư do tổ chức phê duyệt.

## 6. Điều tra mất dữ liệu: tìm khoảng thiếu và nguồn có thể phục hồi

### 6.1. Lập timeline và xác định nguồn sự thật

Ví dụ một hệ thống ghi nhận 8.000 đơn hàng từ 09:00 đến 10:00. Sau failover, cơ sở dữ liệu chính chỉ còn 7.820 đơn; một số đơn có thể đang chờ ở message broker và một số đã được ghi nhận ở cổng thanh toán.

Không lấy `8.000 - 7.820 = 180` rồi kết luận mất vĩnh viễn 180 đơn. Cần đối soát **mã nghiệp vụ duy nhất** giữa các nguồn:

1. Tập đơn hợp lệ đã tiếp nhận theo nguồn tin cậy (ví dụ request/event log có ID).
2. Tập đơn trong database sau failover.
3. Tập event chưa xử lý, đã xử lý, có khả năng phát lại an toàn.
4. Tập giao dịch thanh toán ở bên thứ ba, nếu có.
5. Danh sách ID thiếu, trùng, trạng thái mâu thuẫn và nguồn chứng cứ của từng ID.

Phân loại kết quả thành **đã khôi phục**, **có thể tái tạo**, **chưa rõ**, **xác nhận mất**. Khi báo cáo tác động, dùng các nhóm này để tránh phóng đại hoặc che thiếu.

### 6.2. Phép đối soát minh họa bằng SQL

Giả sử hai bảng đã được chuẩn hóa cùng chứa `order_id`, với `accepted_orders` là tập yêu cầu đã được tiếp nhận hợp lệ và `recovered_orders` là tập đã khôi phục. Truy vấn **chỉ đọc** tìm các mã đã tiếp nhận nhưng chưa có ở tập khôi phục:

```sql
SELECT a.order_id
FROM accepted_orders AS a
LEFT JOIN recovered_orders AS r
       ON r.order_id = a.order_id
WHERE r.order_id IS NULL;
```

Không dùng ngay trên production nếu không có quyền/chấp thuận phù hợp, khối lượng truy vấn có thể gây tải hoặc các bảng chưa đại diện nguồn sự thật. **Kết quả truy vấn chỉ là danh sách cần điều tra**, vì yêu cầu “accepted” có thể được hủy hợp lệ, lưu ở phân vùng khác hoặc chuyển trạng thái theo quy tắc nghiệp vụ. Xác nhận bất biến trước khi kết luận mất dữ liệu.

### 6.3. Khi restore và replay

Một đường khôi phục an toàn thường bao gồm:

- Chọn **restore point trước thời điểm sai/hủy** và kiểm tra backup ở môi trường cô lập.
- Xác nhận schema, khóa giải mã, ràng buộc dữ liệu, khóa ngoại và dữ liệu tham chiếu.
- So sánh ID, số lượng, checksum theo tập đối tượng và các bất biến nghiệp vụ; **checksum khớp không bảo đảm dữ liệu đúng ngữ nghĩa** nếu bản nguồn cũng sai.
- Replay event/log có giới hạn phạm vi, có idempotency và khả năng xử lý message trùng hoặc sai thứ tự.
- Thiết kế phương án hợp nhất các thay đổi hợp lệ sau restore point trước khi ghi lại vào hệ thống phục vụ.
- Thử nghiệm, review thay đổi và xác nhận người có thẩm quyền trước khi chuyển vào production theo runbook.

**Không restore đè lên production chỉ vì tìm thấy snapshot.** Snapshot có thể thiếu giao dịch mới hoặc đã chứa corruption; thực hiện không kiểm soát có thể tạo mất dữ liệu lần hai.

## 7. Điều tra sai dữ liệu: xác định bất biến bị vi phạm

### 7.1. Định nghĩa đúng/sai bằng kết quả nghiệp vụ

Một số bất biến mẫu:

| Hành trình | Bất biến | Ví dụ dấu hiệu vi phạm |
|---|---|---|
| Thanh toán | Một hiệu ứng thu tiền được gắn đúng đơn và đúng số tiền; retry không tạo thu trùng ngoài quy tắc | Một đơn có nhiều capture thành công trái chính sách |
| Tồn kho | Tồn kho hiện hành khớp các sự kiện nhập, xuất, giữ chỗ và điều chỉnh hợp lệ | Tồn kho âm bất hợp lệ hoặc bán quá mức |
| Tài khoản | Người dùng chỉ có quyền đối với bản ghi của mình | Dữ liệu tài khoản A được gắn cho tài khoản B |
| Đối soát báo cáo | Số tổng hợp khớp nguồn ở cùng mốc thời gian và quy tắc lọc | Tổng báo cáo khác sổ cái hoặc bỏ sót nhóm giao dịch |
| Xử lý event | Mọi event hợp lệ tạo hiệu ứng đúng theo chính sách và không tạo hiệu ứng trùng | Event đã ack nhưng projection thiếu dữ liệu |

Trước khi chạy đối soát, xác nhận **mốc thời gian, sự nhất quán giữa nguồn và đích, đơn vị tiền, timezone và các ngoại lệ hợp lệ**. Nếu không, khác biệt dự kiến do độ trễ đồng bộ có thể bị hiểu nhầm thành corruption.

### 7.2. Truy vết phạm vi của một thay đổi sai

Khi lỗi được tìm thấy tại một bảng hoặc API, hãy hỏi:

- Phiên bản code/config nào đã bắt đầu tạo dữ liệu sai? Từ lúc nào đến khi vô hiệu?
- Lỗi chỉ ở **hiển thị** hay đã ghi vào system of record?
- Có job, queue, cache hoặc bản xuất dữ liệu đã **lan truyền giá trị sai**?
- Có những hành động của người dùng dựa trên dữ liệu sai mà không thể tự đảo ngược?
- Cần đối soát toàn bộ tập hay có thể chứng minh một lát cắt không bị ảnh hưởng?

Ví dụ một bảng giá sai trong 7 phút nhưng được cache thêm 30 phút ở mobile: **cửa sổ ảnh hưởng** rộng hơn 7 phút, và số bản ghi bị ghi sai có thể thấp hơn số người dùng xem giá sai. Hai hậu quả phải được ghi riêng.

### 7.3. Xác nhận đã khắc phục nguyên nhân và dữ liệu tồn dư

Rollback chỉ chặn code xấu chạy tiếp. Để xác nhận correctness thực sự được khôi phục, cần:

1. Giữ nguyên danh sách đối tượng có khả năng sai và truy vết cách sinh danh sách.
2. Ngăn phát sinh sai lệch mới bằng biện pháp đã kiểm chứng.
3. Xác định **nguồn đúng độc lập** và quy tắc sửa từng loại sai.
4. Chạy thử phương án sửa trên mẫu hoặc môi trường an toàn; đánh giá tính idempotent và khả năng rollback thao tác sửa.
5. Đối soát sau sửa, kiểm tra ảnh hưởng downstream và những hành động người dùng đã thực hiện từ kết quả sai.
6. Ghi các trường hợp tồn dư, owner, thời hạn và quyết định truyền thông nếu không thể sửa ngay.

Nếu việc sửa dữ liệu cần duyệt bởi chủ nghiệp vụ hoặc đội an ninh, IC không được tự ý vượt quyền để đạt mục tiêu “incident resolved” nhanh.

## 8. Điều tra nguy cơ lộ thông tin: khả năng truy cập và bằng chứng thực tế

### 8.1. Đánh giá theo bốn câu hỏi

**Ai có thể xem?** Người dùng khác tenant, tài khoản trong tổ chức, người không xác thực, bên thứ ba có link, dịch vụ với token bị lộ?

**Có thể xem gì?** Tên, email, dữ liệu định danh, nội dung hồ sơ, lịch sử giao dịch, bí mật xác thực, bản backup hay toàn bộ dataset? Có trường mã hóa, token hóa hoặc che dữ liệu không; **khả năng giải mã thực tế** là gì?

**Đường truy cập mở bao lâu và đến đâu?** Lỗi quyền tồn tại từ khi nào, qua vùng/API/object nào, có CDN/cache/log xuất bản sao không, đường truy cập đã thực sự đóng chưa?

**Có bằng chứng đã truy cập hoặc sao chép không?** Audit log, object access log, truy vấn database, hoạt động export, chỉ dấu từ bên thứ ba. **Ghi rõ độ đầy đủ của log**: có logging ở thời gian lỗi không, có bị lấy mẫu hoặc thiếu đường truy cập không?

### 8.2. Tách khả năng, xác nhận quyền truy cập và bằng chứng tiếp cận

Giả sử một đường dẫn tải tệp nhạy cảm tồn tại công khai trong 42 phút.

- Nếu chỉ có cấu hình quyền sai, có thể nói **đường truy cập công khai đã tồn tại**.
- Nếu một thử nghiệm có kiểm soát xác nhận tệp đọc được, có thể nói **khả năng đọc trái phép đã được xác nhận**.
- Nếu audit cho thấy lượt tải không được ủy quyền và log đáng tin, có thể nói **đã có bằng chứng truy cập** trong phạm vi log.
- Nếu log tắt 20 phút đầu, **không thể kết luận không có lượt tải** trong khoảng không được ghi nhận.

Khóa quyền sau 42 phút là một bước **containment**, nhưng chưa chứng minh không có bản sao ở thiết bị tải, CDN, proxy hoặc kênh chuyển tiếp. Phạm vi thông báo và xử lý hậu quả được quyết định theo chính sách/chuyên gia bảo mật và pháp lý của tổ chức, không tự suy từ tỷ lệ người dùng.

### 8.3. Tình huống bí mật xác thực bị ghi vào log

Nếu token hoặc credential xuất hiện trong nơi không được phép truy cập, cần xem xét khả năng token **còn hiệu lực, phạm vi quyền, thời điểm phát hành/hết hạn, hệ thống từng đọc log, khả năng truy xuất từ bản sao và tác động nếu bị sử dụng**. Biện pháp khống chế có thể gồm thu hồi hoặc luân chuyển theo quy trình an ninh, rà soát truy cập và hạn chế quyền đọc log.

Không dán token thật vào incident channel hoặc báo cáo học tập; sử dụng mã tham chiếu đã che. Không tự kết luận “token đã bị dùng” chỉ từ sự tồn tại trong log.

### 8.4. Phối hợp trách nhiệm bảo mật và quyền riêng tư

Một incident nghi lộ dữ liệu có thể kích hoạt quy trình riêng về điều tra an ninh, thông báo khách hàng, đối tác hoặc cơ quan có thẩm quyền. **Nghĩa vụ và thời hạn cụ thể khác nhau theo loại dữ liệu, hợp đồng, khu vực pháp lý và chính sách**, nên người trực không tự áp một mốc thời gian chung hoặc công bố kết luận chưa được xác minh.

IC cần thiết lập điểm liên lạc rõ ràng với nhóm an ninh, pháp lý/quyền riêng tư và người phụ trách truyền thông. Bản ghi kỹ thuật có thể chứa chi tiết nhạy cảm hơn bản cập nhật chung; tách quyền xem và không chia sẻ chi tiết có thể làm tăng rủi ro.

## 9. Các tình huống phân cấp có lời giải

### Tình huống A — Xóa nhầm dữ liệu và chưa biết backup có đầy đủ không

Một job dọn dẹp ngoài dự kiến xóa 28.000 bản ghi lịch sử đặt hàng thuộc 3 tenant. Backup tối hôm trước có tồn tại, nhưng chưa thử restore; một số giao dịch phát sinh sau thời điểm backup.

- **Dạng tác động:** mất dữ liệu đã xác nhận trên bản hiện hành; khả năng mất vĩnh viễn chưa xác định.
- **Phạm vi/hậu quả:** 28.000 bản ghi ở ba tenant, gồm dữ liệu lịch sử cần cho chăm sóc khách hàng và đối soát.
- **Severity minh họa:** **SEV2 tạm thời**, có thể cao hơn khi phát hiện bản ghi không thể tái tạo hoặc nghĩa vụ trọng yếu bị vi phạm. Không hạ về SEV3 chỉ vì có backup.
- **Priority:** dừng đường xóa, bảo vệ bản sao/nhật ký còn nguyên vẹn, kiểm thử restore trong môi trường cô lập.
- **Xác nhận khôi phục:** kiểm tra tập ID, các cập nhật sau backup, bất biến đơn hàng và downstream; ghi rõ phần chưa khôi phục.

### Tình huống B — Chỉ một số giao dịch bị sai tiền

Hệ thống phát hiện 18 giao dịch có số tiền ghi nhận khác số tiền khách hàng chấp nhận. Tổng tiền chênh lệch đáng kể; các bản ghi đã được gửi sang hệ thống đối soát.

- **Dạng tác động:** correctness, có hậu quả tài chính và dữ liệu downstream.
- **Phạm vi:** 18 giao dịch **đã xác nhận**, cần kiểm tra toàn bộ giao dịch chạy qua phiên bản lỗi.
- **Severity minh họa:** có thể **SEV2 hoặc SEV1** theo giá trị, khả năng đảo ngược, mức thiệt hại và nghĩa vụ của tổ chức; không tự áp SEV3 chỉ vì số lượng ít.
- **Priority:** chặn ghi sai và ngăn tiếp tục lan, đối soát độc lập, xử lý theo thẩm quyền người phụ trách thanh toán.
- **Xác nhận khôi phục:** không còn sai lệch mới; giao dịch sai được sửa/hoàn tất theo quy trình; downstream đồng bộ và người dùng được xử lý tác động.

### Tình huống C — Một tenant nhìn thấy tài liệu tenant khác

Một thay đổi quyền khiến người dùng tenant A có thể xem một số tên tài liệu và đường dẫn tải xuống của tenant B. Log ứng dụng thiếu các trường để chứng minh có tải nội dung hay không.

- **Dạng tác động:** nghi lộ thông tin; sai phân quyền đã xác nhận.
- **Phạm vi:** tập tài liệu có thể truy cập theo quyền sai; số tài liệu thực sự được tải chưa xác định.
- **Severity minh họa:** **SEV2 tạm thời hoặc cao hơn** theo loại dữ liệu, khả năng truy cập và chính sách bảo mật; cần escalation an ninh ngay.
- **Priority:** đóng đường truy cập sai, bảo toàn chứng cứ, kiểm tra các đường dẫn và cache liên quan; tránh công bố rằng “chưa ai tải”.
- **Xác nhận khống chế:** tài khoản trái quyền không thể đọc/nhận URL hữu hiệu nữa; phạm vi phơi nhiễm và hậu quả vẫn tiếp tục điều tra.

### Tình huống D — Cache đã hỏng, dữ liệu gốc còn nguyên

Một bug ghi cache tạo 5.000 kết quả đề xuất sai trong 4 phút. System of record không bị thay đổi; cache đã được vô hiệu và kiểm tra lại cho kết quả đúng, chưa tìm thấy hậu quả đối với giao dịch cốt lõi.

- **Dạng tác động:** kết quả hiển thị sai, đã giới hạn ở cache.
- **Phạm vi:** 5.000 lần trả kết quả, chưa tương đương 5.000 người dùng; cần đánh giá người bị ảnh hưởng.
- **Severity minh họa:** **SEV3**, có thể thấp hơn nếu tác động được chứng minh rất nhỏ theo chính sách.
- **Priority:** ngăn cache tái tạo dữ liệu sai, giám sát để phát hiện tái phát.
- **Xác nhận khôi phục:** kiểm tra kết quả cho các nhóm người dùng, xác nhận không có dữ liệu nguồn hoặc giao dịch bị thay đổi.

### Tình huống E — Restore chưa chắc chắn và replication đang lan corruption

Một schema migration ghi sai khóa tham chiếu ở primary. Replica đang sao chép trạng thái hỏng; một snapshot mới được tạo sau khi lỗi bắt đầu, còn snapshot cũ trước đó chưa được thử.

- **Dạng tác động:** sai dữ liệu có nguy cơ làm mất nguồn khôi phục tốt.
- **Phạm vi:** chưa biết đầy đủ; thời gian và bảng bị tác động đang điều tra.
- **Severity minh họa:** phân cấp **thận trọng ở mức cao phù hợp**, vì mất tính toàn vẹn có thể lan và khả năng đảo ngược chưa rõ.
- **Priority:** IC phối hợp chủ DB đánh giá biện pháp cô lập/giữ bản tốt, dừng ghi sai và bảo vệ chứng cứ theo runbook.
- **Xác nhận khôi phục:** thử snapshot trước lỗi trong môi trường cô lập, kiểm tra quan hệ dữ liệu, lập kế hoạch chuyển đổi an toàn và xác nhận bất biến.

### Tình huống F — Quyền mở công khai nhưng chưa thấy lượt truy cập

Một đối tượng chứa dữ liệu nhạy cảm bị cấp quyền công khai trong 12 phút. Audit log đầy đủ trong 8 phút cuối không cho thấy lượt tải, còn 4 phút đầu không được ghi nhận.

- **Dạng tác động:** xác nhận có khả năng đọc công khai trong 12 phút; truy cập thực tế **chưa kết luận**.
- **Phạm vi:** tập dữ liệu trong đối tượng, số chủ thể bên trong và mọi bản sao/phân phối liên quan.
- **Severity minh họa:** không được hạ tự động vì “không thấy ai tải”; đánh giá tạm thời theo độ nhạy, khoảng trống log và chính sách bảo mật.
- **Priority:** thu hồi quyền, kiểm tra các bản sao/cache, bảo quản log và phối hợp bộ phận chuyên trách xác định nghĩa vụ xử lý.
- **Xác nhận khống chế:** đường truy cập đã đóng; hồ sơ vẫn ghi khoảng log thiếu và độ bất định của kết luận.

## 10. Ghi nhận sự cố và truyền thông trung thực

### 10.1. Mẫu bản ghi có cấu trúc

Mẫu dưới đây dành cho thảo luận và huấn luyện, không phải định dạng bắt buộc của công cụ incident:

```yaml
incident_id: INC-DATA-EXAMPLE
state: investigating
severity_current: SEV2
severity_peak: SEV2
severity_confidence: medium
impact_types:
  confirmed: [incorrect_data]
  suspected: [data_loss, information_exposure]
assets:
  owner: "data-platform"
  classification: "Theo chính sách nội bộ"
scope:
  confirmed_affected_records: 120
  potentially_affected_records: 6000
  affected_tenants_confirmed: 2
  evidence_window: "09:00-09:25 ICT"
recovery:
  verified: false
  last_known_good: "Chưa xác nhận"
containment:
  action: "Đã dừng job ghi sai"
  verified: true
open_questions:
  - "Bản sao nào có dữ liệu chính xác?"
  - "Có bản xuất downstream hay sai quyền truy cập không?"
owners:
  incident_commander: "IC trực"
  data_validation: "Chủ dữ liệu"
  security_review: "Đầu mối an ninh"
next_update: "Sau đối soát batch đầu tiên"
```

Các con số ở đây chỉ là ví dụ. Với báo cáo thật, thay giá trị `confirmed` hoặc `verified` **chỉ khi có bằng chứng**, ghi người xác nhận và liên kết tới nơi lưu bằng chứng được kiểm soát quyền. Không sao chép raw data hay token vào bản YAML được chia sẻ rộng.

### 10.2. Cấu trúc một bản cập nhật nội bộ

Một bản cập nhật hữu ích tách **đã xác nhận**, **còn nghi ngờ**, **hành động đang làm** và **mốc cập nhật tiếp theo**:

> **10:18 ICT — Sự cố dữ liệu đang điều tra**
>
> - **Đã xác nhận:** 120 hóa đơn có giá trị sai trong cửa sổ 09:00–09:25; job gây sai đã được dừng.
> - **Phạm vi đang xác minh:** tối đa 6.000 hóa đơn từng qua phiên bản lỗi; chưa xác nhận số hóa đơn sai cuối cùng.
> - **Nguy cơ khác:** khả năng ghi nhầm dữ liệu sang bản xuất downstream đang được kiểm tra; chưa có bằng chứng lộ thông tin.
> - **Severity:** SEV2 tạm thời theo chính sách nội bộ giả định; IC sẽ đánh giá lại nếu phát hiện hậu quả không thể đảo ngược.
> - **Hành động/owner:** Nhóm dữ liệu đối soát theo ID giao dịch; nhóm ứng dụng xác nhận đường ghi đúng; chủ nghiệp vụ đánh giá xử lý hóa đơn.
> - **Cập nhật tiếp theo:** sau khi có kết quả đối soát tập 6.000 hóa đơn.

Đối với người dùng hoặc bên ngoài, ưu tiên câu **đã kiểm chứng** và không dự đoán kết quả điều tra như sự thật. Nếu có khả năng lộ thông tin, phối hợp quy trình bảo mật/pháp lý/phê duyệt truyền thông; người trực không tự ý công bố chi tiết giúp truy cập dữ liệu hoặc đưa cam kết sai.

### 10.3. Nhịp cập nhật và điều chỉnh phân cấp

Severity có thể thay đổi khi chứng cứ làm rõ loại và quy mô hậu quả. Mỗi lần nâng/hạ mức nên ghi **lúc nào, từ dữ liệu nào, ai quyết định và thông báo cho ai**. Lưu mức đỉnh lịch sử để phục vụ thống kê và postmortem. Khi severity còn chưa chắc chắn, ghi nhãn tạm thời, chủ việc xác minh và mốc đánh giá lại theo nhịp IC quy định.

Không cần đợi trả lời xong “SEV1 hay SEV2” mới thực hiện thao tác khống chế an toàn đã được ủy quyền khi dữ liệu đang tiếp tục mất hoặc lộ.

## 11. Xác nhận khôi phục: dịch vụ khỏe chưa đủ

### 11.1. Các lớp xác minh phục hồi

| Lớp | Câu hỏi xác nhận | Bằng chứng |
|---|---|---|
| **Nguồn gây hại** | Job/phiên bản/cấu hình sai đã dừng và không tái phát? | Kết quả thao tác, metric, audit, kiểm tra đường ghi/quyền |
| **Dữ liệu nguồn** | Bản gốc đúng, đủ, nhất quán và có thể truy xuất? | ID reconciliation, kiểm thử khôi phục, bất biến nghiệp vụ |
| **Hệ thống phụ thuộc** | Projection, cache, báo cáo, queue, bên thứ ba có cùng kết quả đúng? | Kết quả đối soát theo mốc và ID, backlog/replay verification |
| **Người dùng** | Người bị ảnh hưởng có hoàn thành hành trình và nhận kết quả đúng? | Kiểm thử end-to-end, phản ánh/kiểm chứng từ nghiệp vụ |
| **Bảo mật** | Đường truy cập ngoài quyền đã đóng; khả năng truy cập còn tồn tại ở bản sao? | Kiểm tra quyền, token/link, log và kết quả điều tra chuyên trách |
| **Tồn dư** | Còn bản ghi chưa khôi phục, hậu quả phải khắc phục hoặc nghĩa vụ tiếp theo? | Danh sách tồn dư, owner, hạn hoàn tất, quyết định phê duyệt |

### 11.2. Phân biệt containment, recovery và resolution

- **Containment:** chặn đường gây tổn hại tiếp diễn. Ví dụ dừng job ghi sai, đóng quyền truy cập công khai.
- **Recovery:** đưa chức năng và dữ liệu về trạng thái chấp nhận được bằng biện pháp đã xác minh. Ví dụ restore, đối soát, sửa bản ghi và kiểm tra downstream.
- **Resolution:** xác nhận tiêu chí đóng incident theo chính sách. Có tổ chức chỉ đóng khi không còn hậu quả dữ liệu tồn dư; có nơi cho phép chuyển remediation dài hạn thành đầu việc có owner và theo dõi riêng.

Một hệ thống trả HTTP 200 trở lại chỉ chứng minh **một phần availability**. Không thể từ đó kết luận dữ liệu đã đúng, không còn bản ghi mất hoặc người ngoài đã mất mọi bản sao thông tin.

## 12. Postmortem không đổ lỗi, runbook và diễn tập

Trong postmortem, thay vì hỏi “Ai xóa nhầm?” hay “Ai quên kiểm tra quyền?”, hãy truy tìm điều kiện khiến lỗi có thể xảy ra và khó phát hiện:

- Kiểm soát nào cho phép job ghi/xóa không có giới hạn phạm vi, phê duyệt hoặc dry run?
- Backup có được **thử restore và đối soát định kỳ** hay chỉ báo backup job thành công?
- Có chỉ số phát hiện correctness (thu trùng, sai số dư, thiếu event) trước khi khách hàng báo không?
- Quyền truy cập có được kiểm tra cả mức tenant/đối tượng và rà soát khi thay đổi hệ thống không?
- Log/audit có đủ để phân biệt “có thể lộ” với “đã truy cập” không, và có được bảo vệ khỏi sửa/xóa?
- Tại sao timeline của phiên bản lỗi, data migration hoặc feature flag chưa được ghi đầy đủ?
- Điều kiện “resolved” có yêu cầu đối soát hậu quả tồn dư, hay chỉ dựa health check?

Chuyển phát hiện thành công việc có **owner, hạn, tiêu chí nghiệm thu**: giới hạn quyền ghi, kiểm tra khôi phục bản sao độc lập, đối soát theo ID, kiểm tra phân quyền tenant, cảnh báo thay đổi permission, bảo vệ log, cập nhật nhịp giao tiếp và diễn tập khẩn.

Ba kịch bản tabletop hữu ích:

1. **Mất dữ liệu:** Backup tồn tại nhưng chưa rõ có thể restore; yêu cầu lập kế hoạch chứng minh recovery point và xử lý các ghi hợp lệ sau backup.
2. **Sai dữ liệu:** API khỏe nhưng một batch sai tiền đã lan xuống ba hệ thống; yêu cầu chặn sai mới, xác định tập ảnh hưởng và kế hoạch đối soát.
3. **Nguy cơ lộ:** File nhạy cảm bị public, audit thiếu 10 phút; yêu cầu phân biệt khả năng truy cập với chứng cứ truy cập và phối hợp truyền thông phù hợp.

Mục tiêu diễn tập là kiểm tra **cách đội ứng phó đưa ra quyết định khi chứng cứ còn thiếu**, phân tách trách nhiệm IC, chủ dữ liệu, an ninh và nghiệp vụ; không đánh giá con người bằng thông tin chỉ xuất hiện sau sự cố.

## 13. Checklist đánh giá severity cho incident dữ liệu

- [ ] Đã phân biệt **mất dữ liệu, sai dữ liệu, nguy cơ lộ** và tình huống có nhiều loại tác động.
- [ ] Đã xác định **loại dữ liệu, mức nhạy cảm theo chính sách, nguồn sự thật và chủ sở hữu**.
- [ ] Ghi riêng **phạm vi đã xác nhận, phạm vi có thể ảnh hưởng và phạm vi đã kiểm chứng không ảnh hưởng**.
- [ ] Đã đánh giá **mức độ tổn hại, tính đảo ngược, nghĩa vụ nghiệp vụ và hệ thống downstream**.
- [ ] Không coi **có backup** đồng nghĩa có thể khôi phục; đã xác minh điểm phục hồi, bất biến và replay an toàn.
- [ ] Với nguy cơ lộ, đã ghi **có thể truy cập, đã xác minh truy cập được hay đã có bằng chứng truy cập**, cùng giới hạn audit.
- [ ] Đã ngăn **đường gây hại tiếp diễn** theo runbook và bảo toàn chứng cứ có kiểm soát quyền.
- [ ] Severity tạm thời, độ tin cậy, **priority hành động**, chủ quyết định và mốc cập nhật được ghi rõ.
- [ ] IC đã phối hợp **chủ dữ liệu, nghiệp vụ, an ninh và truyền thông/pháp lý** khi phù hợp.
- [ ] Xác nhận phục hồi dựa trên **dữ liệu đúng và đủ, quyền truy cập đúng, hệ thống phụ thuộc và người dùng**, không chỉ dựa mã HTTP.
- [ ] Postmortem có **cải tiến runbook/telemetry/phân quyền/backup** với owner và tiêu chí kiểm chứng.

**Ghi nhớ:** Mất dữ liệu hỏi *còn giữ và khôi phục được gì*; sai dữ liệu hỏi *kết quả nào vi phạm bất biến và lan đến đâu*; nguy cơ lộ thông tin hỏi *ai có thể tiếp cận gì, trong bao lâu và bằng chứng nào cho thấy điều đó*. Phân cấp sự cố phải dựa vào hậu quả và mức chắc chắn, ưu tiên ngăn tổn hại tiếp tục, rồi xác minh tính toàn vẹn và bí mật của dữ liệu trước khi tuyên bố khôi phục.
