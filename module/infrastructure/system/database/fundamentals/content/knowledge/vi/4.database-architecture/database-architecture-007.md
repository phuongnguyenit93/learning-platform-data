# Lưu trữ trong bộ nhớ và lưu trữ bền vững: đánh đổi cơ bản

## 1. Tại sao cần phân biệt bộ nhớ và lưu trữ bền vững?

Hãy tưởng tượng một hệ thống bán vé: khách nhấn **Thanh toán**, ứng dụng trả lời **“Đặt vé thành công”**, rồi máy chủ bất ngờ mất điện. Khi khởi động lại, hệ thống phải còn thông tin đặt vé đã xác nhận. Nếu dữ liệu chỉ tồn tại trong RAM, lời xác nhận có thể trở thành sai sự thật.

Nhưng nếu mọi lần đọc và ghi đều trực tiếp chờ thiết bị lưu trữ, nhiều thao tác có thể chậm hơn cần thiết. DBMS hiện đại vì thế thường sử dụng **RAM để xử lý nhanh** và **lưu trữ không mất dữ liệu khi tắt máy** để giữ thông tin lâu dài. Việc kết hợp hai tầng này tạo ra những đánh đổi quan trọng về hiệu năng, chi phí, độ bền, khả năng phục hồi và vận hành.

Trong chương **Kiến trúc cơ sở dữ liệu** của học phần **DATABASE_FUNDAMENTALS**, bài này giúp người học hiểu:

- RAM, ổ SSD/HDD và vai trò của từng tầng trong hệ quản trị cơ sở dữ liệu.
- **In-memory database**, **disk-based database**, **cache** và **persistence** khác nhau như thế nào.
- Vì sao dữ liệu đã thay đổi trong RAM chưa chắc đã **bền vững** sau sự cố.
- Cơ chế ghi log trước (WAL), ghi trang dữ liệu, checkpoint và phục hồi ở mức khái niệm.
- Cách cân nhắc tốc độ, dung lượng, giá thành, tính nhất quán và nguy cơ mất dữ liệu.
- Cách lựa chọn kiến trúc cho dữ liệu phiên đăng nhập, đơn hàng, tồn kho và báo cáo.

Nội dung mô tả nguyên lý chung. Chi tiết về việc `COMMIT` đồng nghĩa với điều gì, cách đồng bộ xuống thiết bị và khả năng phục hồi **phụ thuộc DBMS, storage engine và cấu hình triển khai**.

## 2. Hai khái niệm thường bị lẫn: nơi xử lý và khả năng tồn tại

### 2.1. RAM, SSD và HDD

| Thuộc tính | RAM (bộ nhớ chính) | SSD (ổ thể rắn) | HDD (ổ đĩa từ) |
| --- | --- | --- | --- |
| Đặc tính khi mất nguồn | Thông thường mất dữ liệu | Giữ dữ liệu | Giữ dữ liệu |
| Độ trễ truy cập | Rất thấp | Cao hơn RAM | Thường cao hơn SSD, nhất là truy cập ngẫu nhiên |
| Dung lượng kinh tế trên một máy | Hạn chế hơn | Thường lớn hơn RAM | Có thể rất lớn |
| Chi phí trên mỗi GB | Thường cao | Thường thấp hơn RAM | Thường thấp hơn SSD |
| Phù hợp | Dữ liệu đang xử lý, trang nóng, chỉ mục được cache, cấu trúc tạm | Tệp dữ liệu, log giao dịch, chỉ mục, dữ liệu truy cập thường xuyên | Lưu trữ khối lượng lớn, backup hoặc workload ít nhạy độ trễ |

Các nhận xét trên là xu hướng điển hình, **không phải con số hiệu năng cố định**. Độ trễ thực tế còn phụ thuộc thiết bị, truy cập tuần tự/ngẫu nhiên, bộ đệm, hệ điều hành, mạng, mức đồng thời và cấu hình.

- **RAM** là bộ nhớ *volatile* (không duy trì nội dung sau mất nguồn thông thường).
- **SSD/HDD** là phương tiện lưu trữ *non-volatile* (không mất nội dung chỉ vì tắt nguồn), nhưng vẫn có thể hỏng, mất tệp hoặc mất dữ liệu chưa được ghi xuống an toàn.
- **Lưu trữ bền vững (durability)** là **cam kết ở cấp hệ thống** rằng dữ liệu đã được xác nhận sẽ còn khả năng phục hồi theo điều kiện cam kết. Chỉ có ổ SSD chưa đủ để tự động bảo đảm cam kết này.

Ví dụ: ứng dụng gọi lệnh ghi vào một tệp; hệ điều hành có thể tạm giữ dữ liệu trong **page cache** và trả kết quả trước khi nội dung thật sự được đồng bộ xuống thiết bị. Nếu máy mất điện ngay sau đó, phần vừa ghi có thể bị mất. Muốn có cam kết chắc hơn cần cơ chế đồng bộ thích hợp của DBMS/hệ điều hành và thiết bị, cùng thiết kế phục hồi.

### 2.2. Không nên chia DBMS thành hai thế giới tách biệt

Có hai chiều cần đánh giá **riêng**:

1. **Dữ liệu được truy cập và xử lý chủ yếu ở đâu?** Trong RAM, trong trang dữ liệu trên đĩa, hay phối hợp qua buffer pool/cache?
2. **Dữ liệu có cơ chế duy trì sau sự cố không?** Có log, snapshot, đồng bộ ghi, bản sao, backup và quy trình khôi phục nào?

Một **in-memory database** có thể giữ cấu trúc dữ liệu làm việc chủ yếu trong RAM **nhưng vẫn ghi log/snapshot xuống đĩa** để có cơ chế persistence. Ngược lại, một **disk-based database** có thể phục vụ phần lớn lượt đọc từ RAM khi bộ đệm đủ lớn.

Vì vậy, các cặp sau **không đồng nghĩa**:

- **“Trong RAM” ≠ “không thể lưu bền vững”.**
- **“Lưu trên đĩa” ≠ “mọi ghi đều đã an toàn sau `COMMIT`”.**
- **“Đọc từ cache” ≠ “nguồn dữ liệu chính là cache”.**
- **“Có replication” ≠ “đã có backup hoặc không thể mất dữ liệu”.**

Đây là tiền đề trước khi so sánh các kiến trúc.

## 3. Các tầng lưu trữ trong một DBMS điển hình

Trong một hệ quản trị dùng lưu trữ bền vững, đường đi của dữ liệu thường có hình thức khái quát:

```mermaid
flowchart TD
    A["Ứng dụng gửi SQL / yêu cầu đọc-ghi"] --> B["DBMS: phân tích, giao dịch, điều phối I/O"]
    B --> C["RAM: buffer pool / các trang được cache"]
    B --> L["RAM: bộ đệm log"]
    L --> W["Lưu trữ bền vững: WAL / transaction log"]
    C -->|ghi trang bẩn khi phù hợp| D["Lưu trữ bền vững: data files / index files"]
    D -->|đọc trang chưa có trong cache| C
    W -. "phục hồi sau sự cố" .-> R["Crash recovery"]
    D -. "đọc dữ liệu nền" .-> R
    R -. "khôi phục trạng thái" .-> B
```

Sơ đồ mô tả **luồng logic**, không phải mọi sản phẩm đều có đúng các thành phần tên như vậy. Một DBMS có thể bổ sung tầng cache của hệ điều hành, log riêng, ghi trực tiếp, cấu trúc LSM, nhiều tệp hoặc nhiều nút.

### 3.1. Buffer pool: vì sao DBMS trên đĩa vẫn nhanh?

**Buffer pool** là vùng RAM do DBMS quản lý để lưu các **trang dữ liệu hoặc trang chỉ mục** thường được dùng. Một lần đọc:

1. DBMS cần bản ghi của khách C001.
2. Nếu trang chứa bản ghi đã ở buffer pool (*cache hit*), DBMS có thể xử lý ngay từ RAM.
3. Nếu chưa có (*cache miss*), DBMS phải đọc từ thiết bị lưu trữ rồi đưa trang vào RAM.
4. Các lần truy cập sau có thể tận dụng trang đã cache, cho đến khi nó bị thay thế.

Trên nhiều hệ thống, hệ điều hành cũng có **page cache**. Hai tầng cache có thể tương tác và được cấu hình khác nhau tùy DBMS; không phải mọi DBMS đều dùng buffer pool theo cùng một cách.

Khi ứng dụng sửa bản ghi, trang trong RAM có thể trở thành **dirty page** (trang đã đổi so với bản lưu trên đĩa). Dirty page có thể được ghi xuống sau, miễn là DBMS tuân thủ các quy tắc về log và phục hồi của mình.

### 3.2. Bảng so sánh ba tầng phổ biến

| Tầng | Ví dụ dữ liệu chứa bên trong | Ưu tiên chính | Điều gì xảy ra sau mất điện? |
| --- | --- | --- | --- |
| **RAM làm việc** | Buffer pool, bộ đệm log, kết quả trung gian | Xử lý nhanh, giảm I/O | Nội dung RAM thường mất; cần khôi phục từ nguồn bền vững |
| **Tệp dữ liệu và log trên SSD/HDD** | Bản ghi, chỉ mục, WAL, checkpoint | Lưu dài hạn và phục hồi | Nội dung đã được ghi bền vững có thể dùng để phục hồi; có nguy cơ lỗi phần cứng |
| **Backup ở nơi độc lập** | Bản sao dữ liệu và thông tin cần để phục hồi | Khôi phục sau mất/hỏng dữ liệu lớn | Hỗ trợ phục hồi khi máy hoặc bản lưu chính không còn dùng được, trong giới hạn của kế hoạch backup |

Backup cũng có thể nằm trên SSD/HDD hoặc object storage; điểm khác biệt là **mục đích phục hồi và sự độc lập** với bản chính, không phải chỉ vật liệu lưu.

## 4. Đường đi của một giao dịch ghi: từ RAM đến tính bền vững

Xét giao dịch chuyển tiền đơn giản trong một DBMS quan hệ hỗ trợ giao dịch:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 1;

UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 2;

COMMIT;
```

Đây là ví dụ **minh họa ranh giới giao dịch**, không phải triển khai chuyển tiền hoàn chỉnh. Hệ thống thật phải kiểm tra tài khoản, số dư, số dòng cập nhật, xử lý đồng thời, lỗi và các quy tắc nghiệp vụ khác.

Điều đáng chú ý: **DBMS không nhất thiết phải ghi ngay mọi trang dữ liệu vừa sửa xuống tệp dữ liệu trước khi trả `COMMIT`**. Nhiều storage engine dùng **Write-Ahead Logging (WAL)** để giảm số lần ghi ngẫu nhiên và vẫn có khả năng phục hồi.

### 4.1. WAL: ghi lại thay đổi trước khi ghi trang dữ liệu

Ý tưởng cốt lõi của **write-ahead** là:

> Thông tin log cần cho việc phục hồi một thay đổi phải được đưa ra lưu trữ bền vững trước khi trang dữ liệu chứa thay đổi ấy được ghi bền vững.

Một luồng đơn giản:

1. Ứng dụng gửi thao tác cập nhật.
2. DBMS sửa trạng thái dữ liệu trong RAM và tạo **bản ghi log** mô tả đủ thông tin để phục hồi theo thiết kế engine.
3. Khi giao dịch cần được coi là đã xác nhận **bền vững**, DBMS thực hiện các bước bảo đảm bản ghi log liên quan, bao gồm dấu hiệu commit, được đồng bộ phù hợp.
4. DBMS trả kết quả thành công theo **chế độ xác nhận giao dịch đã cấu hình**.
5. Các **dirty page** có thể được ghi ra tệp dữ liệu vào thời điểm khác.
6. Nếu có sự cố trước khi tất cả trang được ghi, quá trình **crash recovery** dùng log và dữ liệu nền để khôi phục trạng thái theo quy tắc của DBMS.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant DB as DBMS
    participant RAM as RAM / buffer
    participant Log as Log bền vững
    participant Data as Data file
    App->>DB: BEGIN + UPDATE
    DB->>RAM: Sửa trang trong bộ nhớ
    DB->>RAM: Tạo bản ghi WAL
    App->>DB: COMMIT
    DB->>Log: Ghi/đồng bộ log theo chính sách durability
    Log-->>DB: Xác nhận bước đồng bộ
    DB-->>App: COMMIT thành công
    DB-->>Data: Ghi dirty page sau đó (có thể trì hoãn)
```

**Ví dụ về ý nghĩa:** DBMS vừa xác nhận đơn vé T001; trang chứa đơn chưa kịp ghi xuống data file, nhưng log cần thiết đã được đồng bộ bền vững. Khi máy khởi động lại, engine có thể áp dụng phần log còn thiếu vào dữ liệu đã lưu để tái tạo đơn đã xác nhận.

Về kỹ thuật, một số engine dùng redo log, một số kết hợp redo/undo hoặc cơ chế khác; cách xử lý giao dịch chưa commit khi khởi động lại không hoàn toàn giống nhau. Ta chỉ cần ghi nhớ mục tiêu: **phục hồi các thay đổi đã được xác nhận theo cam kết và không để các thay đổi chưa hoàn tất trở thành dữ liệu hợp lệ**.

### 4.2. `COMMIT` có phải lúc nào cũng bảo đảm không mất dữ liệu?

**Không thể trả lời “có” mà bỏ qua cấu hình.** Nhiều DBMS cho phép chọn các chế độ đánh đổi độ trễ với độ bền:

- **Xác nhận sau khi log được đồng bộ theo chính sách bền vững:** tăng mức bảo vệ trước sự cố mất điện, nhưng có chi phí I/O.
- **Xác nhận trước khi log được đồng bộ:** giảm thời gian chờ ở một số workload, nhưng giao dịch đã được ứng dụng thấy là thành công vẫn có thể bị mất nếu máy chủ gặp sự cố đúng lúc.
- **Group commit:** nhiều giao dịch chia sẻ một đợt đồng bộ log để giảm chi phí ghi; điều này không tự động làm mất yêu cầu về bền vững.

Ngay cả đồng bộ ghi đúng, mức bảo đảm còn phụ thuộc phần cứng, bộ điều khiển lưu trữ, hệ thống tệp và cấu hình. Để biết chính xác **“thành công” nghĩa là an toàn đến mức nào**, phải tra tài liệu và tham số của DBMS đang triển khai.

### 4.3. Checkpoint để làm gì?

**Checkpoint** là cơ chế giúp giới hạn phạm vi công việc cần thực hiện khi phục hồi. Tùy storage engine, DBMS ghi dữ liệu/trạng thái phù hợp và đánh dấu tiến độ để không cần phát lại toàn bộ lịch sử log từ đầu.

Checkpoint **không có nghĩa** cứ tạo checkpoint là có backup. Checkpoint vẫn thuộc hoạt động của bản dữ liệu đang chạy; nếu hỏng cả thư mục dữ liệu và log, checkpoint trên cùng thiết bị không thay thế được backup độc lập.

### 4.4. Mất điện, lỗi tiến trình và lỗi thiết bị khác nhau thế nào?

| Sự cố | Rủi ro chính | Biện pháp điển hình |
| --- | --- | --- |
| Ứng dụng bị lỗi, DBMS vẫn chạy | Thao tác dở dang hoặc phản hồi bị mất | Giao dịch, xử lý lỗi, thao tác có thể lặp an toàn khi cần |
| Tiến trình DBMS bị dừng đột ngột | Mất dữ liệu RAM chưa ghi; trạng thái tệp có thể chưa đồng bộ | WAL/log, crash recovery |
| Mất điện cả máy | Mất RAM và phần ghi chưa an toàn xuống thiết bị | Chính sách durability và hạ tầng lưu trữ phù hợp |
| SSD/HDD hỏng hoặc mất máy | Không còn đọc được dữ liệu chính | Bản sao/backup độc lập, quy trình khôi phục |
| Xóa nhầm dữ liệu hoặc cập nhật sai hàng loạt | Dữ liệu sai có thể được ghi và sao chép hợp lệ | Backup có lịch sử, khôi phục theo thời điểm, kiểm soát quyền |

Lưu ý **replication** thường sao chép cả thao tác xóa nhầm; replica không đương nhiên bảo vệ trước lỗi nghiệp vụ. Backup và khả năng khôi phục theo thời điểm phục vụ mục tiêu khác với tính sẵn sàng từ replication.

## 5. Cơ sở dữ liệu trong RAM: tốc độ và rủi ro ở đâu?

Một **in-memory database** giữ phần dữ liệu làm việc chính và nhiều cấu trúc truy cập trong RAM. Một số sản phẩm có cơ chế lưu bền vững bằng log, snapshot hoặc mô hình kết hợp; sản phẩm khác được sử dụng như kho tạm và có thể chấp nhận mất dữ liệu khi khởi động lại.

Ví dụ ứng dụng có hàng triệu **session đăng nhập** hoặc giá trị cache được truy cập nhiều lần trong giây:

- Truy vấn theo khóa thường nhanh vì tránh truy cập trực tiếp đĩa trên đường đọc phổ biến.
- Dữ liệu có thể có **TTL** (thời gian hết hạn), được xóa hoặc loại khỏi bộ nhớ khi cần.
- Nếu coi thông tin này là **có thể tái tạo**, hệ thống chấp nhận mất một phần dữ liệu tạm sau sự cố để đổi lấy đơn giản và tốc độ.

Một cơ sở dữ liệu trong RAM **không nhất thiết là cache**, và cache **không nhất thiết luôn nằm trong RAM**. Tên gọi nhấn mạnh hai vai trò khác nhau:

| Thuật ngữ | Đặc điểm chính | Ví dụ |
| --- | --- | --- |
| **In-memory database** | Engine tổ chức dữ liệu đang hoạt động chủ yếu trong RAM; có thể có persistence | Kho dữ liệu key-value tốc độ cao |
| **Cache** | Giữ bản sao hoặc kết quả có thể tái tạo để giảm độ trễ/tải | Cache hồ sơ sản phẩm từ DBMS chính |
| **Persistent database** | Dữ liệu được giữ và phục hồi qua khởi động lại theo cam kết cấu hình | CSDL giao dịch có data files và log |
| **Disk-based database** | Dữ liệu nền được lưu trên thiết bị; thường cache trang trong RAM | DBMS quan hệ với buffer pool |

### 5.1. Snapshot và append-only log trong hệ thống in-memory

Hai cơ chế persistence thường được thảo luận:

- **Snapshot:** định kỳ chụp trạng thái dữ liệu trong RAM rồi lưu ra nơi bền vững. Phục hồi bằng cách nạp lại snapshot. Nếu chỉ có snapshot mỗi vài phút, cập nhật kể từ bản gần nhất có thể bị mất sau sự cố.
- **Append-only log / AOF:** ghi tuần tự các thao tác hoặc sự kiện cần thiết để tái dựng trạng thái. Mức độ mất dữ liệu có thể xảy ra phụ thuộc chính sách đồng bộ log, không chỉ việc “có file log”.
- **Kết hợp:** nạp snapshot để khôi phục nhanh một trạng thái nền, sau đó phát lại phần log còn cần thiết.

**Ví dụ:** Redis có các cơ chế persistence dựa trên snapshot (RDB) và append-only file (AOF) với các tùy chọn cấu hình; khả năng bảo toàn từng lần ghi tùy chế độ đã chọn. Không nên suy ra rằng mọi Redis deployment đều mất toàn bộ dữ liệu sau restart, hoặc rằng bật một tùy chọn persistence là đã đạt độ bền tương đương mọi cơ sở dữ liệu giao dịch.

### 5.2. Dữ liệu có thể mất và dữ liệu không thể mất

- **Có thể tái tạo:** cache danh mục sản phẩm, bộ đếm truy cập tạm, bản dữ liệu tổng hợp sẽ chạy lại được.
- **Không được mất tùy tiện:** đơn hàng đã xác nhận, giao dịch thanh toán, thay đổi số dư, chứng từ và sự kiện nghiệp vụ cần kiểm toán.

Đối với dữ liệu phải bảo toàn, chỉ quyết định “đặt trong RAM cho nhanh” là chưa đủ. Phải biết dữ liệu được **đồng bộ về đâu**, khi nào ứng dụng được xác nhận thành công và phục hồi ra sao. Một hệ thống in-memory có thiết kế log/persistence nghiêm ngặt vẫn có thể đáp ứng một số yêu cầu bền vững; cần đo và kiểm thử các cam kết cụ thể.

## 6. Cơ sở dữ liệu dựa trên đĩa: tại sao vẫn cần RAM lớn?

CSDL dựa trên đĩa thường có **tệp dữ liệu và log** trên phương tiện bền vững, còn RAM chứa bộ đệm, trang nóng, cấu trúc chạy truy vấn và kết quả trung gian.

Ví dụ có một hệ thống bán hàng với:

- **Dữ liệu tổng:** 500 GB, tăng theo lịch sử đơn hàng.
- **Tập dữ liệu nóng (*working set*):** khoảng 12 GB gồm chỉ mục và những trang thường được truy cập.
- **RAM cấp cho phần cache cần thiết:** khoảng 24 GB.
- **Lưu trữ SSD:** đủ cho 500 GB dữ liệu, log và phần dự phòng tăng trưởng.

Đây là số liệu **giả định để minh họa**. Nếu tập nóng phù hợp trong RAM, nhiều truy vấn có thể chủ yếu đọc từ cache dù dữ liệu nền lớn hơn RAM rất nhiều. Chọn một engine lưu toàn bộ 500 GB trong RAM có thể tốn chi phí hơn đáng kể và phát sinh yêu cầu cấu hình hạ tầng khác.

Mặt khác, nếu workload thường xuyên quét hàng trăm GB không cache được, DBMS có thể chịu nhiều I/O. Tối ưu có thể gồm:

- Tạo **chỉ mục** phù hợp với điều kiện lọc và sắp xếp.
- Giảm dữ liệu đọc qua phân vùng, projection hoặc thiết kế truy vấn tốt.
- Dùng SSD phù hợp và đủ RAM cho working set.
- Tách workload phân tích nặng sang hệ thống báo cáo/kho dữ liệu khi có lý do về hiệu năng.
- Đo bằng số liệu thực tế thay vì tự động tăng RAM hoặc chuyển hết sang in-memory.

Không nên coi mọi truy vấn chậm là “do đĩa”: thiếu chỉ mục, kế hoạch truy vấn kém, chờ khóa, mạng, CPU và tranh chấp tài nguyên cũng có thể là nguyên nhân.

## 7. Đánh đổi cơ bản: tốc độ, chi phí, dung lượng, độ bền

| Tiêu chí | Dữ liệu làm việc chủ yếu trong RAM | Dữ liệu nền trên lưu trữ bền vững, RAM làm cache |
| --- | --- | --- |
| **Độ trễ đọc** | Thường rất thấp với truy cập theo khóa khi dữ liệu ở RAM | Rất thấp khi cache hit; cao hơn khi cần I/O |
| **Khả năng chứa dữ liệu lớn** | Bị giới hạn bởi dung lượng RAM khả dụng hoặc cần chia dữ liệu trên nhiều máy | Thường dễ đạt dung lượng lớn hơn với chi phí/GB thấp hơn |
| **Chi phí phần cứng** | Có thể cao khi toàn bộ tập dữ liệu cần nằm trong RAM | Kết hợp RAM vừa đủ và SSD/HDD cho phần dữ liệu lớn |
| **Khả năng chịu mất nguồn** | Cần cơ chế persistence nếu không chấp nhận mất dữ liệu | Có dữ liệu bền vững làm nền, nhưng cam kết commit vẫn phụ thuộc đồng bộ |
| **Chi phí ghi** | Thao tác trên RAM thường nhanh; log bền vững vẫn tạo I/O nếu cần | Thường dùng bộ đệm và log để tối ưu I/O |
| **Phục hồi sau restart** | Có thể phải nạp snapshot/phát lại log hoặc xây lại dữ liệu | Có thể phải thực hiện crash recovery và nạp cache dần |
| **Vận hành** | Cần theo dõi sử dụng RAM, eviction, chính sách persistence | Cần theo dõi I/O, dung lượng đĩa, log, buffer pool, checkpoint |
| **Trường hợp phù hợp** | Session, cache, dữ liệu nóng, workload đặc thù có độ trễ thấp | Đơn hàng, tài khoản, dữ liệu lớn, dữ liệu phải lưu lâu dài |

Bảng trên mô tả **xu hướng thiết kế**, không bảo đảm một sản phẩm luôn thắng sản phẩm khác. Engine, cách tổ chức chỉ mục, khả năng ghi theo lô và truy cập mạng có thể thay đổi kết quả đo được.

### 7.1. Ba câu hỏi trước khi tối ưu tốc độ

1. **Dữ liệu nào thật sự phải có ngay trong RAM?** Xác định working set, độ lớn, tần suất và mẫu truy vấn.
2. **Ứng dụng có thể mất tối đa bao nhiêu dữ liệu khi sự cố?** Đây là yêu cầu phục hồi, không chỉ yêu cầu độ trễ.
3. **Cần hồi phục hoạt động sau sự cố trong bao lâu?** Việc khởi động lại, nạp snapshot, phát lại log và dựng cache cũng tác động đến trải nghiệm.

Tối ưu chỉ theo tốc độ đọc mà bỏ qua hai câu hỏi sau dễ dẫn đến cam kết nghiệp vụ không thực hiện được.

## 8. Kết hợp cache RAM và database bền vững

Nhiều kiến trúc phổ biến có cả **database chính** và **cache**:

```mermaid
flowchart LR
    A["Ứng dụng"] -->|"đọc sản phẩm"| C["Cache trong RAM"]
    C -->|"cache hit: trả kết quả"| A
    C -->|"cache miss"| D["DBMS bền vững"]
    D -->|"giá trị hiện tại"| C
    A -->|"ghi thay đổi"| D
    D -. "cập nhật / xóa cache theo chính sách" .-> C
```

Sơ đồ thể hiện cách dùng cache ở mức khái niệm. Trong ứng dụng thực tế, đường đi của cache miss thường do **ứng dụng điều phối** (cache-aside): ứng dụng đọc cache, nếu thiếu thì đọc DBMS, ghi giá trị vào cache rồi trả lời.

### 8.1. Cache-aside: luồng đọc điển hình

```text
function getProduct(id):
    cached = cache.get("product:" + id)
    if cached exists:
        return cached

    product = database.getProduct(id)
    if product exists:
        cache.set("product:" + id, product, ttl = 300 seconds)
    return product
```

Đây là **mã giả**, không phải API chuẩn của một thư viện. Điểm chính là **DBMS chính giữ dữ liệu gốc**; cache chứa bản sao có thể tái tạo.

Khi cập nhật giá sản phẩm:

1. Ứng dụng ghi giá mới thành công vào DBMS chính.
2. Sau đó xóa hoặc làm mới mục cache liên quan.
3. Những lần đọc tiếp theo lấy giá mới theo chính sách cache.

Ngay cả trình tự này vẫn có tình huống cạnh tranh giữa các truy vấn đọc và ghi, hoặc lỗi xóa cache. TTL giúp giới hạn thời gian một giá trị cũ có thể lưu lại nhưng **không bảo đảm mạnh** rằng mọi người dùng luôn thấy dữ liệu mới ngay lập tức. Với dữ liệu quan trọng, cần chiến lược vô hiệu hóa cache, phiên bản hóa hoặc đọc từ nguồn chính phù hợp.

### 8.2. Vì sao không nên dùng cache làm nơi duy nhất lưu đơn hàng?

Giả sử ứng dụng chỉ ghi thông tin thanh toán vào cache RAM rồi báo thành công. Nếu tiến trình bị restart, mục cache hết hạn, bị evict hoặc máy gặp sự cố, đơn hàng có thể biến mất. Nếu cache còn được cấu hình persistence thì rủi ro phụ thuộc chính sách cụ thể, nhưng **không nên suy diễn** rằng một cache mặc định đáp ứng cam kết giao dịch thanh toán.

Với đơn hàng, cách phân chia trách nhiệm thường an toàn hơn:

- Ghi nguồn dữ liệu chính qua giao dịch DBMS bền vững.
- Chỉ xác nhận cho người dùng theo cam kết đã định nghĩa.
- Dùng cache để tăng tốc các lần đọc về sau, không làm thay đổi nguồn dữ liệu có thẩm quyền.

### 8.3. Write-through và write-behind là gì?

- **Write-through:** đường ghi đồng bộ cache với nguồn bền vững theo cơ chế của hệ thống, thường đợi phần ghi bắt buộc hoàn tất trước khi trả thành công. Cần xác định cụ thể thành công là sau bước nào.
- **Write-behind/write-back:** ghi nhanh vào cache/buffer trước rồi đẩy về nguồn bền vững bất đồng bộ. Có thể giảm độ trễ ghi nhưng làm tăng khoảng thời gian dữ liệu chỉ nằm trong vùng chưa được bảo đảm bền vững.

Với dữ liệu có yêu cầu bảo toàn cao, write-behind cần một cơ chế nhật ký hoặc hàng đợi **đủ bền vững** và cách xử lý lỗi rõ ràng; chỉ đưa dữ liệu vào RAM rồi lên lịch ghi sau không thể tự tạo cam kết durability.

## 9. Chọn kiến trúc theo mức độ mất dữ liệu chấp nhận được

Hai chỉ số thường dùng khi bàn về phục hồi:

- **RPO – Recovery Point Objective:** Mức mất dữ liệu tối đa theo thời gian mà nghiệp vụ chấp nhận khi phục hồi. Ví dụ RPO 5 phút nghĩa là có thể phải mất các thay đổi trong tối đa khoảng 5 phút trước sự cố theo mục tiêu thiết kế, **không phải lời bảo đảm hệ thống luôn đạt đúng con số đó**.
- **RTO – Recovery Time Objective:** Mục tiêu thời gian đưa dịch vụ trở lại hoạt động sau sự cố.

Ví dụ phân loại yêu cầu:

| Dữ liệu | Tác động khi mất | Hướng thiết kế gợi ý |
| --- | --- | --- |
| Cache kết quả tìm kiếm, trang đề xuất | Có thể tính lại, ảnh hưởng tạm thời tới tốc độ | Lưu RAM, TTL/eviction; có thể không cần persistence |
| Phiên đăng nhập | Người dùng có thể phải đăng nhập lại | RAM với replication/persistence tùy trải nghiệm và bảo mật |
| Giỏ hàng chưa đặt | Mất giỏ gây bất tiện đáng kể | Cân nhắc lưu bền vững hoặc cơ chế khôi phục phù hợp |
| Đơn hàng đã xác nhận thanh toán | Có nguy cơ tranh chấp tài chính và vận hành | CSDL/giao dịch có cam kết durability phù hợp, backup và phục hồi |
| Bút toán số dư, ledger | Yêu cầu chính xác và kiểm toán nghiêm ngặt | Giao dịch, kiểm soát tính toàn vẹn, durability và quy trình phục hồi chặt chẽ |
| Báo cáo tổng hợp có thể tính lại | Chậm báo cáo, có thể tái tính từ dữ liệu nguồn | Cache/kho dữ liệu theo lịch, giữ dữ liệu gốc an toàn |

### 9.1. Tình huống chọn kiến trúc

Một nền tảng học trực tuyến cần lưu:

- **Tiến độ học và điểm bài kiểm tra:** người học mong kết quả vẫn còn sau khi đăng xuất hoặc mất điện → lưu vào DBMS bền vững theo yêu cầu nghiệp vụ.
- **Danh sách khóa học nổi bật:** tính từ dữ liệu nguồn, thay đổi theo giờ → có thể cache trong RAM với TTL và cơ chế xây lại.
- **Số lượng người đang xem một trang ngay lúc này:** nếu là thống kê tạm và chấp nhận sai lệch khi restart → có thể lưu trong bộ nhớ và tổng hợp lại khi cần.
- **Lịch sử thanh toán học phí:** không thể chỉ dựa vào một bộ đếm RAM → lưu các sự kiện thanh toán đủ để đối chiếu và phục hồi.

Kết quả là **không cần chọn một tầng lưu trữ cho mọi dữ liệu**. Ta phân nhóm theo giá trị nghiệp vụ và yêu cầu phục hồi, rồi quyết định nơi lưu dữ liệu gốc và nơi cần bộ nhớ đệm.

## 10. Phân biệt durability với các tính chất khác của giao dịch

Mô hình ACID gồm:

| Chữ cái | Ý nghĩa | Ví dụ cần kiểm chứng |
| --- | --- | --- |
| **A — Atomicity** | Nhóm thao tác hoặc hoàn tất hoặc không | Trừ tiền và cộng tiền không được chỉ thành công một nửa |
| **C — Consistency** | Giao dịch giữ các ràng buộc toàn vẹn đã định nghĩa | Khóa ngoại, miền giá trị, quy tắc số dư theo thiết kế |
| **I — Isolation** | Các giao dịch đồng thời được kiểm soát theo mức cô lập | Hai thao tác sửa cùng một bản ghi không gây lỗi cập nhật mất theo mức cam kết |
| **D — Durability** | Kết quả đã commit được lưu theo cam kết sau sự cố | Đơn đã xác nhận vẫn phục hồi được sau crash trong phạm vi cam kết |

Các khái niệm có liên quan nhưng **không thay thế nhau**. Giữ dữ liệu trong RAM để cập nhật nhanh không tự đảm bảo durability. Thêm log bền vững cũng không tự ngăn các lỗi cạnh tranh giao dịch; còn cần khóa, cơ chế kiểm soát đồng thời hoặc mức isolation phù hợp.

**Ví dụ:** hai người cùng mua chiếc vé cuối. Nếu cả hai đều đọc “còn 1 vé” rồi cùng ghi “còn 0 vé” mà không kiểm soát cạnh tranh, có thể bán quá số lượng dù toàn bộ giao dịch được lưu rất bền vững. Durability giữ lại **kết quả đã ghi**, nhưng không sửa được logic sai do đồng thời.

## 11. Đo lường và giám sát: biết mình đang đánh đổi điều gì

Khi so sánh kiến trúc, nên kiểm tra các số liệu phù hợp với workload thay vì chỉ thử một câu lệnh:

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| Độ trễ p50/p95/p99 | Phần lớn yêu cầu nhanh nhưng bao nhiêu yêu cầu bị chậm bất thường? |
| Throughput (yêu cầu/giây) | Hệ thống xử lý được bao nhiêu thao tác ở tải mục tiêu? |
| Tỷ lệ cache hit/miss | Bao nhiêu lượt đọc thật sự không phải chạm lưu trữ chậm hơn? |
| Dung lượng RAM và working set | Bộ đệm đủ cho dữ liệu nóng không? Có swap hoặc eviction ngoài ý muốn không? |
| IOPS và thông lượng I/O | Thiết bị có nghẽn ở truy cập ngẫu nhiên, tuần tự hoặc ghi log không? |
| Độ trễ `COMMIT`/flush log | Chính sách durability ảnh hưởng tốc độ ghi thế nào? |
| Checkpoint, thời gian khôi phục | Restart/crash recovery có đáp ứng mục tiêu RTO không? |
| Mức mất dữ liệu khi thử sự cố | Có đáp ứng mục tiêu RPO và lời cam kết của ứng dụng không? |
| Tăng trưởng dữ liệu/log | Bao lâu sẽ đầy đĩa, thiếu RAM hoặc cần mở rộng? |

### Cách thử nghiệm có ý nghĩa

1. Dùng dữ liệu và phân bố truy vấn gần với ứng dụng thật; **không chỉ thử khi bảng rỗng**.
2. Đo cả **cache lạnh** (vừa khởi động, dữ liệu chưa có trong RAM) và **cache nóng** (truy cập lặp lại).
3. Đo **đọc**, **ghi**, **truy vấn hỗn hợp** và các mức đồng thời phù hợp.
4. Ghi rõ cấu hình bền vững khi so sánh; không so một hệ thống đồng bộ log nghiêm ngặt với hệ thống chấp nhận mất ghi mà không nói rõ.
5. Thử quy trình backup/restore và khôi phục sau lỗi trong môi trường kiểm thử được kiểm soát; không gây sự cố cho hệ thống đang phục vụ người dùng.

### Những giới hạn cần nhớ

- **Nhiều RAM không luôn đồng nghĩa nhanh hơn** nếu nghẽn nằm ở CPU, network, locking hoặc truy vấn.
- **Độ bền cao thường cần chi phí**, nhưng tối ưu như group commit, ghi tuần tự và bộ đệm giúp cân bằng tốt hơn.
- **Replica không tự thay backup**; cả hai có thể nhận cùng một thao tác xóa nhầm.
- **Disk tồn tại không tự chứng minh giao dịch đã an toàn** nếu hệ thống trả thành công trước khi flush.
- **Snapshot không tự đồng nghĩa không mất dữ liệu**; phải biết phần thay đổi sau snapshot được lưu và phục hồi ra sao.

## 12. Bài tập vận dụng

### Bài 1 — Chọn tầng lưu trữ

Một cửa hàng trực tuyến có bốn loại dữ liệu:

1. Danh sách sản phẩm được xem nhiều, có thể đọc lại từ DBMS chính.
2. Đơn hàng vừa thanh toán thành công.
3. Số người đang xem trang trong 30 giây gần nhất.
4. Điểm tích lũy của khách, có thể đổi thành phiếu mua hàng.

Hãy xác định loại dữ liệu nào phù hợp đặt trong RAM như cache/tạm, loại nào phải có nguồn lưu bền vững và giải thích **mức độ mất dữ liệu** chấp nhận được.

**Gợi ý:** (1) cache RAM với nguồn gốc bền vững; (2) và (4) cần dữ liệu gốc có cơ chế durability và toàn vẹn; (3) có thể tạm trong RAM nếu nghiệp vụ chấp nhận việc đếm lại sau restart.

### Bài 2 — Khi nào có thể trả thành công?

Một DBMS đã đổi trang dữ liệu trong RAM và ghi bản ghi log vào **bộ đệm RAM**, nhưng log chưa được đồng bộ bền vững. Ứng dụng sắp thông báo “Giao dịch thanh toán đã lưu an toàn”.

**Câu hỏi:** Có thể khẳng định thông báo đó đúng chưa?

**Gợi ý:** Chưa thể chỉ dựa vào các bước này. Cần biết chính sách commit/durability và log đã đạt điểm đồng bộ cần thiết hay chưa. Việc có WAL trong RAM là một bước, nhưng chưa tự bảo vệ trước mất điện.

### Bài 3 — Dữ liệu lớn hơn RAM

Một DBMS có dữ liệu 900 GB, RAM cho buffer pool 32 GB; các truy vấn hằng ngày chủ yếu đọc tập dữ liệu nóng khoảng 15 GB. Có nhất thiết phải mua RAM đủ 900 GB mới đạt tốc độ đọc tốt không?

**Gợi ý:** Không nhất thiết. Nếu working set và chỉ mục quan trọng phù hợp trong bộ đệm, tỷ lệ cache hit cao, truy vấn có thể nhanh dù tệp dữ liệu lớn. Cần đo tải thực tế, mức cache hit và kế hoạch truy vấn.

### Bài 4 — Có backup chưa?

Công ty có một nút chính và một replica đồng bộ gần thời gian thực. Quản trị viên xóa nhầm nhiều bản ghi; thao tác này cũng được sao chép sang replica. Công ty có đảm bảo khôi phục được dữ liệu trước khi xóa không?

**Gợi ý:** Chưa. Replica chủ yếu phục vụ tính sẵn sàng hoặc một số mục tiêu phục hồi, còn xóa nhầm có thể được sao chép. Cần bản backup có lịch sử, khả năng khôi phục theo thời điểm nếu yêu cầu, và kiểm tra khôi phục định kỳ.

### Bài 5 — Tìm đánh đổi bị ẩn

Hệ thống A xác nhận một lệnh ghi sau khi xử lý trong RAM rồi đồng bộ log theo lô mỗi vài giây. Hệ thống B xác nhận sau khi hoàn tất bước đồng bộ bền vững theo chính sách đã công bố. Benchmark cho thấy A có độ trễ thấp hơn.

**Câu hỏi:** Có đủ cơ sở để kết luận A tốt hơn B về mọi mặt không?

**Gợi ý:** Không. Phải so yêu cầu RPO, mức mất ghi đã xác nhận có thể xảy ra, chi phí, mức tải và điều kiện benchmark. Hai chế độ đang đưa ra **cam kết bền vững khác nhau**.

## 13. Tổng kết

Lưu trữ trong RAM và lưu trữ bền vững là hai công cụ bổ sung cho nhau trong kiến trúc cơ sở dữ liệu:

- **RAM** giúp giảm độ trễ và hỗ trợ xử lý nhanh, nhưng nội dung thường mất sau mất nguồn.
- **SSD/HDD và các cơ chế persistence** giúp duy trì dữ liệu, nhưng DBMS phải thực hiện đúng các bước ghi, đồng bộ và phục hồi để đáp ứng cam kết durability.
- **Buffer pool và cache** khiến dữ liệu có nguồn bền vững vẫn có thể được phục vụ từ RAM.
- **WAL và checkpoint** cho phép nhiều DBMS ghi hiệu quả và phục hồi sau sự cố mà không cần đồng bộ từng trang dữ liệu ngay tại mọi `COMMIT`.
- **Kiến trúc phù hợp phụ thuộc nghiệp vụ:** dữ liệu có thể tính lại và dữ liệu đã tạo cam kết tài chính không nên có cùng chính sách mất dữ liệu.

Khi cần lựa chọn cách lưu trữ, hãy trả lời rõ ba câu hỏi: **Dữ liệu nào cần nhanh? Dữ liệu nào không được mất theo cam kết? Hệ thống cần phục hồi đến mức nào và trong bao lâu?** Từ đó mới quyết định dung lượng RAM, phương tiện lưu trữ, cấu hình giao dịch, chiến lược cache và kế hoạch backup. Những nguyên tắc này kết nối trực tiếp với các chủ đề của **DATABASE_FUNDAMENTALS**: giao dịch, truy cập đồng thời, chỉ mục, lựa chọn DBMS và vận hành kho dữ liệu.
