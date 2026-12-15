# Tính bền vững (Durability) khi đã xác nhận giao dịch

Một ứng dụng ngân hàng chuyển 500.000 đồng từ tài khoản A sang tài khoản B. Máy chủ trả lời **“Giao dịch thành công”**, sau đó tiến trình cơ sở dữ liệu bị dừng đột ngột. Khi hệ thống khởi động lại, số dư mới có còn không? Nếu người dùng đã nhận xác nhận nhưng dữ liệu biến mất sau sự cố, niềm tin vào hệ thống sẽ bị phá vỡ.

Trong ACID, **Durability (tính bền vững)** yêu cầu những thay đổi của giao dịch **đã được xác nhận COMMIT thành công** phải tiếp tục tồn tại sau các sự cố nằm trong phạm vi bảo đảm của hệ thống. Đây là cam kết về việc lưu giữ kết quả đã commit, thường được thực hiện bằng **write-ahead logging (WAL)**, ghi log bền vững, phục hồi sau sự cố và các cấu hình lưu trữ phù hợp.

Bài học thuộc chương **Giao dịch** của mô-đun **DATABASE_FUNDAMENTALS**. Nội dung kết nối khái niệm giao dịch, ràng buộc toàn vẹn, truy cập đồng thời, vận hành DBMS, sao lưu và khôi phục dữ liệu. Ví dụ triển khai dùng PostgreSQL; các DBMS khác có cơ chế log, flush, checkpoint và cấu hình đồng bộ riêng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích chính xác Durability trong ACID và phân biệt nó với Atomicity, Consistency, Isolation.
2. Nêu điều kiện một giao dịch được coi là **đã commit và được xác nhận**.
3. Mô tả vai trò của WAL, log flush, data page, checkpoint và crash recovery.
4. Phân biệt dữ liệu đã được commit với dữ liệu đã được ghi vào tệp dữ liệu chính.
5. Hiểu ảnh hưởng của các cấu hình PostgreSQL như `fsync` và `synchronous_commit`.
6. So sánh sao chép đồng bộ, sao chép bất đồng bộ, backup và point-in-time recovery (PITR).
7. Xử lý trường hợp client mất kết nối đúng lúc gửi `COMMIT`, khi kết quả giao dịch chưa rõ đối với ứng dụng.
8. Xây dựng quy trình kiểm chứng tính bền vững trong môi trường thử nghiệm và vận hành.

## 2. Durability trong bộ thuộc tính ACID

Một giao dịch (*transaction*) là một đơn vị công việc logic gồm một hoặc nhiều thao tác đọc/ghi dữ liệu. ACID mô tả bốn thuộc tính giúp giao dịch hoạt động tin cậy:

| Thuộc tính | Câu hỏi chính | Ý nghĩa |
|---|---|---|
| **Atomicity** — tính nguyên tử | Có xảy ra nửa chừng không? | Giao dịch hoàn tất toàn bộ hoặc không để lại một phần kết quả như thể đã thành công |
| **Consistency** — tính nhất quán | Trạng thái mới có hợp lệ không? | Giao dịch hợp lệ chuyển cơ sở dữ liệu từ trạng thái thỏa ràng buộc sang trạng thái tiếp tục thỏa ràng buộc |
| **Isolation** — tính cô lập | Các giao dịch đồng thời ảnh hưởng nhau thế nào? | Kiểm soát việc giao dịch nhìn thấy và tương tác với thay đổi của giao dịch khác |
| **Durability** — tính bền vững | Sau khi báo thành công, kết quả có còn không? | Thay đổi đã commit được lưu giữ qua các sự cố thuộc phạm vi bảo đảm |

**Durability tập trung vào thời điểm sau COMMIT.** Atomicity xử lý việc hoàn tất hoặc hủy bỏ; Consistency xử lý tính hợp lệ của trạng thái; Isolation xử lý tương tác đồng thời; Durability bảo vệ kết quả đã được xác nhận khỏi bị mất khi hệ thống gặp sự cố phù hợp với mô hình phục hồi.

### 2.1. Ví dụ chuyển tiền

Giả sử:

- Tài khoản A có 2.000.000 đồng.
- Tài khoản B có 1.000.000 đồng.
- Chuyển 500.000 đồng từ A sang B.

Trạng thái mong muốn sau giao dịch:

| Tài khoản | Trước | Sau |
|---|---:|---:|
| A | 2.000.000 | 1.500.000 |
| B | 1.000.000 | 1.500.000 |
| **Tổng** | **3.000.000** | **3.000.000** |

Nếu hệ thống đã xác nhận giao dịch thành công, khi DBMS phục hồi sau một lần mất điện thuộc phạm vi bảo vệ, hai số dư mới phải được khôi phục nhất quán. Kết quả không được biến thành “A đã bị trừ tiền nhưng B chưa được cộng tiền”.

### 2.2. “Đã gửi lệnh” không đồng nghĩa “đã commit”

Các trạng thái cần phân biệt:

1. Ứng dụng bắt đầu giao dịch.
2. Ứng dụng gửi các câu lệnh thay đổi dữ liệu.
3. DBMS thực thi các câu lệnh trong giao dịch.
4. Ứng dụng gửi `COMMIT`.
5. DBMS hoàn tất commit theo cấu hình durability đang có và trả xác nhận.
6. Ứng dụng nhận được xác nhận thành công.

Chỉ vì một câu `UPDATE` trả về số hàng bị ảnh hưởng **không có nghĩa** giao dịch đã commit. Nếu sau đó xảy ra `ROLLBACK`, hoặc kết nối bị đóng trước khi commit hoàn tất, thay đổi có thể không trở thành kết quả giao dịch đã xác nhận.

Trong vận hành, ứng dụng thường coi phản hồi thành công từ câu `COMMIT` là mốc xác nhận. Tuy nhiên, nếu kết nối bị mất ngay trong lúc commit, ứng dụng có thể **không biết chắc** máy chủ đã commit hay chưa. Trường hợp này được phân tích riêng ở phần 10.

## 3. Durability được bảo đảm trong phạm vi nào?

Durability không có nghĩa “dữ liệu không thể mất trong bất kỳ hoàn cảnh nào”. Cần xác định **mô hình lỗi** và các giả định mà DBMS, hệ điều hành, phần cứng và hạ tầng lưu trữ cùng bảo đảm.

| Sự cố | Cơ chế thường được kỳ vọng xử lý | Giới hạn cần hiểu |
|---|---|---|
| Tiến trình DBMS bị dừng đột ngột | WAL và crash recovery | Phải có log cần thiết được ghi đúng |
| Máy chủ khởi động lại hoặc mất điện | WAL đã flush và cơ chế flush đáng tin cậy | Phần cứng phải tôn trọng yêu cầu flush |
| Data page chưa được ghi về tệp chính | Phục hồi lại thay đổi từ WAL | Log cần thiết phải còn và hợp lệ |
| Ổ đĩa hỏng hoàn toàn | RAID, bản sao lưu, replication hoặc phục hồi từ nơi khác | Một bản sao trên cùng thiết bị không bảo vệ khỏi hỏng thiết bị đó |
| Người dùng xóa nhầm dữ liệu rồi commit | Backup, PITR, bản sao lịch sử | Durability sẽ giữ lại chính thao tác xóa đã commit |
| Lỗi ứng dụng ghi dữ liệu sai nhưng commit hợp lệ | Kiểm tra nghiệp vụ, constraint, audit và phục hồi | Durability không tự sửa dữ liệu sai |
| Mã độc hoặc kẻ tấn công có quyền phá hủy cả bản sao | Phân quyền, bản sao tách biệt/immutable, quy trình ứng cứu | Một bản backup có thể truy cập cùng quyền cũng bị ảnh hưởng |

Do đó, khi nói “giao dịch bền vững”, cần nói rõ: **bền vững trước loại sự cố nào, với cấu hình nào, trên loại lưu trữ nào**. Backup và disaster recovery mở rộng khả năng bảo vệ; chúng không thay thế việc cấu hình commit bền vững cho giao dịch.

## 4. WAL: nền tảng phục hồi sau sự cố

Nhiều DBMS sử dụng một dạng **transaction log** để ghi lại thông tin cần thiết phục hồi thay đổi. Trong PostgreSQL, cơ chế này là **Write-Ahead Logging (WAL)**.

Nguyên tắc cốt lõi của WAL:

> **Log mô tả thay đổi phải được ghi bền vững trước khi data page tương ứng được phép ghi xuống tệp dữ liệu chính.**

Nhờ đó, DBMS không cần ép mọi trang dữ liệu bị thay đổi phải ghi hết xuống các tệp chính ngay tại thời điểm commit. Nó có thể ghi WAL trước, xác nhận commit khi log cần thiết đã đạt điều kiện flush, rồi ghi các data page vào thời điểm thích hợp.

### 4.1. Luồng ghi dữ liệu khái quát

```mermaid
flowchart TD
    A["Ứng dụng gửi INSERT / UPDATE / DELETE"] --> B["DBMS thay đổi trang trong bộ nhớ đệm"]
    B --> C["Tạo WAL record mô tả thay đổi"]
    C --> D["COMMIT: ghi commit record và flush WAL"]
    D --> E["DBMS gửi xác nhận commit"]
    E --> F["Data page có thể được ghi về tệp chính sau"]
    F --> G["Checkpoint giúp giới hạn phạm vi crash recovery"]
```

Sơ đồ mô tả khái quát, không phải thứ tự từng thao tác nội bộ cho mọi DBMS. Với PostgreSQL, thay đổi được thực hiện trên các shared buffer; WAL record được tạo; commit record được ghi; khi điều kiện đồng bộ được đáp ứng, DBMS có thể xác nhận commit. Việc ghi data page có thể diễn ra trước hoặc sau commit tùy hoạt động nền, nhưng quy tắc WAL bảo đảm log cần thiết được ghi trước khi trang dữ liệu tương ứng được ghi.

### 4.2. Vì sao không cần ghi ngay mọi data page?

Một giao dịch có thể thay đổi nhiều trang dữ liệu nằm ở các vị trí khác nhau trên đĩa. Nếu buộc ghi từng trang chính ngay khi commit, độ trễ có thể cao và các thao tác ghi ngẫu nhiên sẽ tốn kém.

WAL cho phép:

- Ghi log theo luồng tuần tự hơn so với cập nhật rải rác nhiều data page.
- Xác nhận commit sau khi phần log cần thiết đã được flush.
- Gom nhiều lần ghi log thành một lần flush (*group commit*) khi nhiều giao dịch commit gần nhau.
- Ghi các trang dữ liệu chính sau theo cơ chế buffer và checkpoint.

Vì thế, **“đã commit” không đồng nghĩa “mọi trang dữ liệu đã nằm đúng vị trí trong tệp bảng”**. Bền vững được bảo vệ bởi log và cơ chế phục hồi.

### 4.3. Redo và crash recovery

Khi PostgreSQL khởi động sau sự cố, DBMS đọc thông tin checkpoint và phát lại (*redo*) các WAL record cần thiết để đưa trang dữ liệu về trạng thái nhất quán. Các thay đổi của giao dịch đã commit được phục hồi theo log; các thay đổi của giao dịch chưa commit không trở thành dữ liệu đã commit có thể nhìn thấy. Việc dọn dẹp phiên bản hàng không còn cần thiết có thể diễn ra sau đó.

Không nên hình dung crash recovery đơn giản là “chạy lại toàn bộ câu SQL từ đầu”. WAL ghi các thông tin ở mức DBMS cần cho phục hồi; PostgreSQL dùng log và trạng thái giao dịch để xác định những thay đổi cần áp dụng.

## 5. WAL flush, fsync và ranh giới xác nhận

### 5.1. Bộ nhớ và lưu trữ bền vững

Khi ứng dụng cập nhật một hàng, dữ liệu có thể tồn tại trong nhiều tầng:

1. Bộ nhớ của tiến trình ứng dụng.
2. Bộ nhớ đệm của DBMS (shared buffers, WAL buffers).
3. Cache của hệ điều hành.
4. Cache của bộ điều khiển lưu trữ hoặc thiết bị.
5. Phương tiện lưu trữ bền vững.

Ghi dữ liệu vào bộ nhớ của DBMS hoặc gọi thao tác ghi hệ điều hành **chưa chắc** có nghĩa dữ liệu đã nằm an toàn trên phương tiện bền vững. Các tầng cache có thể còn giữ dữ liệu trong RAM và mất khi mất điện.

**Flush** là yêu cầu đưa dữ liệu log cần thiết qua các tầng cache tới trạng thái bền vững theo hợp đồng của hệ điều hành và thiết bị. Trên các hệ POSIX, cơ chế thường liên quan tới `fsync` hoặc phương thức đồng bộ tương đương; trên nền tảng khác có API tương ứng.

### 5.2. Vai trò của fsync trong PostgreSQL

Trong PostgreSQL, tham số `fsync` điều khiển việc yêu cầu hệ điều hành đảm bảo cập nhật được ghi bền vững trên đĩa sau sự cố. Khi `fsync = on`, PostgreSQL sử dụng cơ chế đồng bộ thích hợp để bảo vệ tính toàn vẹn của dữ liệu sau crash. Đây là cấu hình mặc định thông thường.

Nếu tắt `fsync`, PostgreSQL có thể xác nhận các giao dịch mà log hoặc dữ liệu cần thiết chưa được lưu bền vững. Khi hệ điều hành hoặc máy chủ gặp sự cố, có nguy cơ mất giao dịch đã được báo thành công hoặc thậm chí hỏng dữ liệu cần phục hồi. **Không tắt fsync trên hệ thống cần độ bền vững.**

Kiểm tra cấu hình đang có:

```sql
SHOW fsync;
SHOW synchronous_commit;
SHOW full_page_writes;
```

Kết quả phụ thuộc cấu hình thực tế, file cấu hình, tham số khởi động và môi trường quản lý DBMS. Không nên giả định cấu hình mặc định vẫn còn nguyên trên mọi máy chủ.

### 5.3. WAL flush trước data page

Một tình huống:

- Giao dịch cập nhật số dư A.
- Data page chứa số dư mới vẫn ở shared buffer.
- WAL record và commit record đã được flush bền vững.
- Máy chủ bị mất điện trước khi data page được ghi vào tệp chính.

Khi khởi động lại, PostgreSQL dùng WAL để **redo** thay đổi cần thiết. Vì vậy, giao dịch đã được xác nhận vẫn được phục hồi dù trang dữ liệu chính chưa được ghi tại thời điểm commit.

Điều này chính là lý do WAL có thể bảo vệ Durability mà không buộc mọi data page phải flush ngay ở mỗi commit.

## 6. Checkpoint khác COMMIT như thế nào?

**COMMIT** là kết thúc thành công của một giao dịch. **Checkpoint** là mốc phục hồi được DBMS tạo ra để bảo đảm các thay đổi trước một vị trí log nhất định đã được xử lý/ghi theo quy tắc của hệ thống, qua đó giảm phần WAL phải phát lại khi crash recovery.

| Khái niệm | Vai trò | Có phải mốc xác nhận giao dịch? |
|---|---|---|
| **COMMIT** | Kết thúc giao dịch và xác nhận kết quả theo cấu hình durability | **Có** |
| **WAL flush** | Làm log cần thiết trở nên bền vững | Là điều kiện quan trọng để xác nhận commit bền vững trong chế độ đồng bộ |
| **Data page write** | Ghi trang dữ liệu chính từ bộ nhớ đệm xuống tệp dữ liệu | Không nhất thiết phải hoàn tất tại commit |
| **Checkpoint** | Tạo mốc phục hồi và hỗ trợ quản lý WAL/data page | Không thay thế COMMIT |
| **Backup** | Tạo bản sao để phục hồi khi dữ liệu/thiết bị bị mất hoặc hỏng | Không phải thao tác commit của giao dịch ứng dụng |

Checkpoint quá thưa có thể làm tăng thời gian phục hồi và lượng WAL cần phát lại; checkpoint quá dày có thể tạo áp lực I/O. Cấu hình checkpoint là một phần của vận hành, nhưng **không nên đợi checkpoint rồi mới coi giao dịch đã commit**.

### 6.1. Sơ đồ thời gian minh họa

```text
T0: UPDATE thay đổi trang trong bộ nhớ
T1: WAL record được tạo
T2: COMMIT record được ghi vào WAL
T3: WAL được flush theo durability mode
T4: DBMS xác nhận COMMIT thành công
T5: Data page được ghi xuống tệp chính
T6: Một checkpoint sau đó đánh dấu tiến độ phục hồi
```

Trong mô hình đồng bộ thông thường, xác nhận ở T4 chỉ được gửi sau khi điều kiện flush cần thiết ở T3 đã đáp ứng. T5 có thể xảy ra sau. Các hoạt động nền và group commit khiến trình tự chi tiết giữa nhiều giao dịch đan xen, nhưng nguyên tắc WAL vẫn phải được giữ.

## 7. PostgreSQL: synchronous_commit và mức chờ khi COMMIT

PostgreSQL cung cấp tham số `synchronous_commit` để điều khiển thời điểm giao dịch được xác nhận so với việc WAL được flush và, nếu cấu hình replication đồng bộ, so với trạng thái của standby.

### 7.1. Các giá trị thường gặp

| Giá trị | Điều kiện chờ chính | Ý nghĩa đối với durability |
|---|---|---|
| `on` | WAL được flush bền vững trên primary; nếu có synchronous standby, chờ mức flush theo cấu hình đồng bộ | Chế độ thường dùng để xác nhận commit bền vững trên primary và đáp ứng mức đồng bộ standby đã chọn |
| `local` | WAL được flush trên primary, không chờ xác nhận standby | Bền vững cục bộ; có thể chưa được standby nhận/flush khi primary lỗi |
| `remote_write` | Chờ synchronous standby ghi WAL tới hệ điều hành của standby | Mức bảo vệ cao hơn chỉ gửi mạng, nhưng dữ liệu có thể chưa được flush bền vững trên thiết bị standby |
| `remote_apply` | Chờ synchronous standby phát lại WAL để thay đổi có thể được nhìn thấy ở đó | Có thể tăng độ trễ; hữu ích khi cần standby đã áp dụng giao dịch |
| `off` | Không chờ WAL được flush trước khi trả xác nhận commit | Có thể mất các giao dịch vừa được báo thành công khi máy chủ crash; DBMS vẫn có thể phục hồi về trạng thái nhất quán |

Ý nghĩa `remote_write`, `remote_apply` và việc chờ standby chỉ liên quan khi đã cấu hình **synchronous replication** phù hợp, bao gồm các standby được chọn. Nếu không có synchronous standby, các chế độ remote không tạo ra bản sao đồng bộ tự động.

### 7.2. Ví dụ kiểm tra và thay đổi ở cấp phiên

```sql
SHOW synchronous_commit;

-- Chỉ minh họa cho một phiên làm việc:
SET synchronous_commit = on;

SHOW synchronous_commit;
```

`SET` ở trên chỉ thay đổi cấu hình cho **phiên hiện tại**; giá trị có thể bị ghi đè bởi cấu hình transaction, role, database hoặc hệ thống tùy thứ tự áp dụng. Trong triển khai thực tế, cần xác minh cấu hình hiệu lực và chính sách quản trị thay đổi.

**Không nên bật/tắt chế độ durability chỉ để làm benchmark mà không đánh giá hậu quả.** `synchronous_commit = off` có thể giảm độ trễ commit nhưng tạo cửa sổ mất giao dịch vừa được xác nhận nếu primary gặp sự cố. Đây là đánh đổi về RPO/durability, không phải tối ưu vô hại.

### 7.3. Vì sao synchronous_commit = off không đồng nghĩa dữ liệu lập tức biến mất?

Khi `synchronous_commit = off`, PostgreSQL có thể trả xác nhận trước khi WAL record được flush. WAL vẫn được ghi và flush sau đó; nếu không có crash trong khoảng thời gian này, giao dịch vẫn còn nguyên. Nếu crash xảy ra trước khi log cần thiết được flush, một số giao dịch gần đây đã được báo thành công có thể bị mất sau phục hồi.

PostgreSQL vẫn duy trì tính nhất quán nội bộ sau crash; điều bị nới lỏng là **khả năng giữ lại tất cả các giao dịch vừa xác nhận**, không phải cho phép cơ sở dữ liệu phục hồi thành một cấu trúc tùy tiện.

### 7.4. fsync và synchronous_commit không thay thế nhau

- `fsync` quyết định DBMS có yêu cầu đồng bộ ghi bền vững qua hệ điều hành hay không.
- `synchronous_commit` quyết định giao dịch chờ đến mức nào trước khi gửi xác nhận commit.

Nếu `fsync = off`, chỉ đặt `synchronous_commit = on` không khôi phục được cam kết flush bền vững mà fsync đã tắt. Cần xem xét **toàn bộ cấu hình liên quan**, không chỉ một tham số.

## 8. Tính bền vững và sao chép dữ liệu

**Replication** duy trì một hoặc nhiều bản sao của dữ liệu trên các máy chủ khác nhau. Nó có thể giúp tăng tính sẵn sàng và giảm nguy cơ mất dữ liệu khi một máy chủ gặp sự cố, nhưng cần phân biệt:

- **Sao chép đồng bộ (synchronous replication):** primary chờ một hoặc nhiều standby đáp ứng mức xác nhận đã cấu hình trước khi trả commit.
- **Sao chép bất đồng bộ (asynchronous replication):** primary không chờ standby flush/apply giao dịch; standby có thể chậm hơn.

### 8.1. Sơ đồ replication

```mermaid
flowchart LR
    A["Ứng dụng"] --> P["Primary DB"]
    P --> W["WAL stream"]
    W --> S1["Standby 1"]
    W --> S2["Standby 2"]
    P --> R{"Chế độ xác nhận"}
    R -->|Đồng bộ| C["Chờ standby theo cấu hình"]
    R -->|Bất đồng bộ| D["Primary có thể trả commit trước"]
```

Sơ đồ mô tả các đường dữ liệu khái quát. Cách chọn standby, quorum, trạng thái flush hay apply được quyết định bởi cấu hình cụ thể.

### 8.2. So sánh sync và async

| Tiêu chí | Đồng bộ | Bất đồng bộ |
|---|---|---|
| Thời điểm xác nhận | Có thể phải chờ standby đáp ứng điều kiện | Primary có thể xác nhận trước khi standby nhận/flush |
| Độ trễ ghi | Thường cao hơn do chờ mạng và standby | Thường thấp hơn |
| Nguy cơ mất dữ liệu khi failover | Có thể giảm đáng kể nếu failover đúng standby đã xác nhận và cấu hình đủ mạnh | Có thể mất các giao dịch đã commit trên primary nhưng chưa đến standby |
| Tính sẵn sàng khi standby chậm/mất kết nối | Có thể làm commit chờ hoặc bị ảnh hưởng theo cấu hình | Primary thường tiếp tục ghi nếu còn hoạt động |
| Phù hợp | Hệ thống cần giảm RPO và chấp nhận độ trễ | Hệ thống ưu tiên độ trễ/thông lượng và chấp nhận độ trễ sao chép |

**Synchronous replication không tự bảo đảm mọi kịch bản mất dữ liệu.** Cần cấu hình đúng standby được phép xác nhận, quy trình failover phải chọn bản sao có dữ liệu cần thiết, và lưu trữ của standby phải đáp ứng điều kiện flush. Một bản sao đồng bộ vẫn có thể nhận và nhân rộng thao tác xóa nhầm hoặc dữ liệu sai đã commit.

### 8.3. Đọc từ standby có thể có độ trễ

Với replication bất đồng bộ, một giao dịch đã commit trên primary có thể chưa xuất hiện ngay khi ứng dụng đọc từ standby. Đây là **replication lag**. Ứng dụng yêu cầu đọc ngay dữ liệu vừa ghi có thể cần đọc từ primary, chờ standby bắt kịp hoặc dùng cơ chế đồng bộ phù hợp với yêu cầu.

Với chế độ chờ `remote_apply`, primary có thể đợi standby áp dụng log trước khi xác nhận; đổi lại, độ trễ commit có thể tăng. Không phải mọi ứng dụng đều cần standby đã replay mọi giao dịch ngay tại thời điểm commit.

## 9. Backup, WAL archive và PITR

Replication và backup giải quyết những rủi ro khác nhau:

- **Replication** giúp duy trì bản sao cập nhật để phục vụ failover/đọc dự phòng.
- **Backup** tạo điểm khôi phục độc lập hơn khi dữ liệu bị xóa, hỏng hoặc cần phục hồi toàn hệ thống.
- **WAL archiving** giữ log liên tục cần thiết để phát lại thay đổi sau một bản backup nền.
- **Point-in-time recovery (PITR)** cho phép phục hồi tới một thời điểm hoặc vị trí log phù hợp, trước khi xảy ra thao tác gây hại.

### 9.1. Vì sao replica không phải backup?

Nếu người vận hành chạy `DELETE FROM important_table;` rồi commit, thao tác xóa hợp lệ được WAL ghi nhận và replication có thể chuyển nó sang standby. Khi đó cả primary lẫn standby đều phản ánh việc xóa. Một replica trực tuyến không tự cung cấp cách quay về trạng thái trước thao tác.

Backup và WAL archive giúp khôi phục dữ liệu về thời điểm trước lỗi, tùy khả năng và quy trình đã thiết lập.

### 9.2. Các thành phần cần có cho PITR trong PostgreSQL

Ở mức khái quát, quy trình PITR cần:

1. Một **base backup** hợp lệ của cluster.
2. Chuỗi WAL được lưu trữ liên tục từ thời điểm backup tới thời điểm muốn phục hồi.
3. Cấu hình archive/restore phù hợp, quyền truy cập và đủ dung lượng.
4. Môi trường đích phục hồi được kiểm soát, cùng mốc thời gian/LSN mục tiêu.
5. Quy trình kiểm tra dữ liệu sau phục hồi và chuyển dịch vụ về hoạt động.

PITR không tự hoạt động chỉ vì đã bật replication. Nếu thiếu WAL ở giữa, có thể không phục hồi được đến mốc mong muốn.

### 9.3. RPO và RTO

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường đo bằng thời gian hoặc lượng giao dịch.
- **RTO (Recovery Time Objective):** thời gian tối đa mong muốn để khôi phục dịch vụ.

| Cơ chế | Tác động chính |
|---|---|
| WAL flush khi commit | Bảo vệ giao dịch đã xác nhận trước các sự cố được hỗ trợ trên primary |
| Replication đồng bộ | Có thể giảm RPO khi primary hỏng, đổi lại độ trễ và phụ thuộc standby |
| Replication bất đồng bộ | Có thể có cửa sổ mất giao dịch khi failover |
| Backup định kỳ | Cung cấp điểm phục hồi nhưng có thể mất thay đổi sau backup nếu không có WAL archive |
| Backup + WAL archive + PITR | Cho phép chọn thời điểm phục hồi trong phạm vi log còn đủ |

Thiết kế phục hồi cần đặt RPO/RTO dựa trên yêu cầu nghiệp vụ, không chỉ dựa trên khả năng kỹ thuật của một tính năng.

## 10. Client mất kết nối ngay lúc COMMIT

Đây là một tình huống khó nhưng rất thường gặp trong ứng dụng phân tán:

1. Ứng dụng gửi `COMMIT` tới DBMS.
2. DBMS có thể đã ghi WAL, hoàn tất commit và gửi phản hồi.
3. Kết nối mạng bị đứt trước khi ứng dụng nhận được phản hồi.
4. Ứng dụng chỉ thấy timeout hoặc lỗi kết nối.

**Ứng dụng không thể kết luận giao dịch chắc chắn thất bại.** Có hai khả năng:

- DBMS chưa commit; giao dịch sẽ rollback hoặc không được xác nhận.
- DBMS đã commit nhưng phản hồi bị mất trên đường về; giao dịch vẫn tồn tại.

Đây là **kết quả không xác định từ góc nhìn client**, không nhất thiết là DBMS vi phạm Durability. Máy chủ có thể đã làm đúng cam kết nhưng ứng dụng không nhận được thông báo.

### 10.1. Vì sao retry mù có thể tạo giao dịch trùng?

Nếu ứng dụng gửi lại thao tác trừ tiền 500.000 đồng vì tưởng lần đầu thất bại, trong khi lần đầu đã commit, tài khoản có thể bị trừ **hai lần**.

Một chiến lược phổ biến là dùng **idempotency key** hoặc mã yêu cầu duy nhất do ứng dụng tạo:

- Mỗi yêu cầu chuyển tiền có một `request_id` duy nhất.
- DBMS có ràng buộc `UNIQUE(request_id)`.
- Việc ghi yêu cầu và cập nhật số dư nằm trong cùng transaction.
- Khi retry, ứng dụng tra cứu kết quả theo request_id hoặc xử lý xung đột duy nhất để không áp dụng nghiệp vụ lần thứ hai.

### 10.2. Ví dụ thiết kế bảng yêu cầu idempotent

Đây là ví dụ cấu trúc, chưa phải một dịch vụ chuyển tiền hoàn chỉnh:

```sql
CREATE TABLE payment_requests (
    request_id UUID PRIMARY KEY,
    source_account BIGINT NOT NULL,
    destination_account BIGINT NOT NULL,
    amount NUMERIC(14,2) NOT NULL CHECK (amount > 0),
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'COMPLETED', 'REJECTED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

PK trên `request_id` ngăn hai yêu cầu được lưu như hai bản ghi độc lập với cùng mã. Tuy nhiên, ứng dụng vẫn phải thiết kế quy trình giao dịch, xử lý xung đột, lưu kết quả và đọc lại trạng thái để biết yêu cầu đã được xử lý chưa.

**Idempotency không thay thế Durability.** Nó giúp ứng dụng xử lý an toàn việc gửi lại khi kết quả lần trước không rõ; WAL/flush và cơ chế phục hồi bảo vệ giao dịch đã commit.

## 11. Ví dụ PostgreSQL: giao dịch chuyển tiền

Ví dụ sau tạo hai tài khoản trong schema học tập và thực hiện chuyển tiền trong một transaction. Chỉ chạy trong database thử nghiệm có quyền tạo schema; không dùng trên hệ thống tài chính thật.

### 11.1. Tạo bảng tài khoản

```sql
CREATE SCHEMA training_durability;

CREATE TABLE training_durability.accounts (
    account_id BIGINT PRIMARY KEY,
    owner_name TEXT NOT NULL,
    balance NUMERIC(14,2) NOT NULL
        CHECK (balance >= 0)
);

INSERT INTO training_durability.accounts
    (account_id, owner_name, balance)
VALUES
    (1, 'Tài khoản A', 2000000),
    (2, 'Tài khoản B', 1000000);
```

Constraint `CHECK(balance >= 0)` bảo vệ một quy tắc miền dữ liệu. Nó góp phần vào Consistency; còn việc commit có được lưu bền vững sau sự cố hay không là câu hỏi Durability.

### 11.2. Chuyển tiền trong một transaction

```sql
CREATE OR REPLACE FUNCTION training_durability.transfer_funds(
    p_source BIGINT,
    p_destination BIGINT,
    p_amount NUMERIC
)
RETURNS VOID
LANGUAGE plpgsql
AS $function$
DECLARE
    v_source_balance NUMERIC(14,2);
BEGIN
    IF p_source = p_destination THEN
        RAISE EXCEPTION 'Tài khoản nguồn và đích phải khác nhau';
    END IF;

    IF p_amount IS NULL OR p_amount <= 0 THEN
        RAISE EXCEPTION 'Số tiền chuyển phải lớn hơn 0';
    END IF;

    -- Khóa hai hàng theo thứ tự account_id để giảm nguy cơ deadlock
    -- khi hai giao dịch chuyển tiền theo hai chiều ngược nhau.
    IF p_source < p_destination THEN
        SELECT balance INTO v_source_balance
        FROM training_durability.accounts
        WHERE account_id = p_source
        FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Không tìm thấy tài khoản nguồn';
        END IF;

        PERFORM 1
        FROM training_durability.accounts
        WHERE account_id = p_destination
        FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Không tìm thấy tài khoản đích';
        END IF;
    ELSE
        PERFORM 1
        FROM training_durability.accounts
        WHERE account_id = p_destination
        FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Không tìm thấy tài khoản đích';
        END IF;

        SELECT balance INTO v_source_balance
        FROM training_durability.accounts
        WHERE account_id = p_source
        FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Không tìm thấy tài khoản nguồn';
        END IF;
    END IF;

    IF v_source_balance < p_amount THEN
        RAISE EXCEPTION 'Số dư không đủ';
    END IF;

    UPDATE training_durability.accounts
    SET balance = balance - p_amount
    WHERE account_id = p_source;

    UPDATE training_durability.accounts
    SET balance = balance + p_amount
    WHERE account_id = p_destination;
END;
$function$;

BEGIN;
SELECT training_durability.transfer_funds(1, 2, 500000);
COMMIT;
```

Hàm khóa hai tài khoản theo thứ tự ID, kiểm tra tài khoản tồn tại và số dư trước khi cập nhật. Nếu một kiểm tra hoặc câu lệnh phát sinh lỗi, lời gọi hàm thất bại và transaction hiện tại bị đánh dấu lỗi; ứng dụng phải `ROLLBACK`, không tiếp tục coi giao dịch là thành công. Khi hàm chạy xong, `COMMIT` mới xác nhận cả hai thay đổi. Trong ứng dụng thực tế, cần bổ sung ghi sổ giao dịch/audit, phân quyền gọi hàm và xử lý retry/deadlock theo chính sách nghiệp vụ.

Sau commit thành công, theo cấu hình durability đang có, PostgreSQL bảo vệ kết quả bằng WAL. Data page có thể chưa được ghi ngay vào các tệp bảng; crash recovery dùng log để phục hồi trạng thái đã commit.

### 11.3. Kiểm tra trạng thái sau commit

```sql
SELECT account_id, owner_name, balance
FROM training_durability.accounts
ORDER BY account_id;
```

Kết quả mong đợi:

| account_id | owner_name | balance |
|---:|---|---:|
| 1 | Tài khoản A | 1.500.000 |
| 2 | Tài khoản B | 1.500.000 |

Đọc lại trên một phiên khác sau khi transaction đã commit giúp kiểm tra tính nhìn thấy của kết quả. Tuy nhiên, **đọc được sau commit chưa tự chứng minh** cấu hình lưu trữ, replication hay backup đáp ứng mọi kịch bản sự cố; cần kiểm tra riêng các điều kiện đó.

## 12. Kiểm thử Durability an toàn

Không thể chứng minh tính bền vững chỉ bằng cách chạy một `SELECT` ngay sau `COMMIT`. Cần xác định kịch bản lỗi và thiết kế thử nghiệm có kiểm soát.

### 12.1. Các lớp kiểm thử

| Lớp | Mục tiêu | Cách kiểm tra |
|---|---|---|
| **Commit cơ bản** | Xác nhận thay đổi hiển thị sau commit | Commit rồi đọc từ phiên độc lập |
| **Rollback** | Xác nhận giao dịch chưa commit không bị coi là thành công | Thực hiện thay đổi rồi rollback và kiểm tra |
| **Crash recovery trong lab** | Kiểm tra WAL phục hồi giao dịch đã commit | Dùng môi trường riêng, công cụ kiểm thử sự cố được kiểm soát, khởi động lại và đối chiếu |
| **Replication** | Kiểm tra mức dữ liệu standby đã nhận/flush/apply | Theo dõi trạng thái WAL và failover trong lab |
| **Backup/PITR** | Xác nhận có thể phục hồi tới mốc yêu cầu | Thực hiện diễn tập restore định kỳ trên môi trường riêng |
| **Client timeout lúc commit** | Kiểm tra ứng dụng xử lý kết quả chưa rõ | Mô phỏng lỗi mạng, retry bằng request_id và đối chiếu kết quả |

### 12.2. Không thử bằng cách phá hỏng máy chủ thật

Không nên cố tình tắt nguồn, kill tiến trình DBMS hoặc ngắt storage của **hệ thống sản xuất** để “chứng minh durability”. Kiểm thử crash chỉ nên làm trong môi trường cô lập, có bản sao dữ liệu, kế hoạch phục hồi và sự cho phép của người vận hành.

Một bài test hợp lý có thể:

1. Tạo một cluster PostgreSQL dùng dữ liệu giả trong máy ảo/đĩa thử nghiệm.
2. Chạy một chương trình ghi các giao dịch có mã tăng dần, ghi nhận những commit đã được xác nhận.
3. Mô phỏng sự cố theo công cụ test có kiểm soát của môi trường lab.
4. Khởi động lại cluster, để PostgreSQL hoàn tất crash recovery.
5. Đối chiếu các giao dịch đã nhận xác nhận với dữ liệu phục hồi, trong phạm vi cấu hình và giả định thiết bị.
6. Lặp lại với các cấu hình sync/async được chọn để hiểu đánh đổi; không dùng kết quả lab để suy ra mọi nền tảng phần cứng đều giống nhau.

Mục tiêu là **kiểm chứng giả định và quy trình**, không phải tạo sự cố ngẫu nhiên.

### 12.3. Kiểm tra cấu hình PostgreSQL và vận hành

Một số câu lệnh đọc cấu hình:

```sql
SHOW fsync;
SHOW synchronous_commit;
SHOW full_page_writes;
SHOW wal_level;
SHOW archive_mode;
SHOW archive_timeout;
```

Không phải tham số nào cũng có cùng khả năng thay đổi khi hệ thống đang chạy; một số cần reload hoặc restart tùy cấu hình. Việc thấy `archive_mode = on` cũng **không đủ** chứng minh WAL archive đã đầy đủ: phải xác minh lệnh archive thành công, log liên tục, backup nền hợp lệ và thử phục hồi thực tế.

## 13. Các yếu tố phần cứng và hạ tầng có thể phá vỡ giả định

WAL và `fsync` chỉ có thể bảo đảm điều mà các tầng bên dưới thực sự thực hiện.

### 13.1. Cache ghi của thiết bị

Một ổ đĩa hoặc bộ điều khiển có thể có write cache. Nếu thiết bị báo hoàn tất flush nhưng thực tế không bảo đảm dữ liệu qua mất điện, DBMS có thể tin vào một cam kết không đúng. Vì thế cần:

- Thiết bị lưu trữ có hành vi flush đáng tin cậy.
- Bộ điều khiển/RAID có bảo vệ cache phù hợp (ví dụ battery/flash-backed cache khi cần).
- Nền tảng ảo hóa/cloud bảo đảm ngữ nghĩa lưu trữ đã công bố.
- Không vô hiệu hóa write barrier/flush theo cách làm mất tính đúng đắn.

### 13.2. Hỏng thiết bị và thảm họa vùng

Durability cục bộ không tự bảo vệ khỏi:

- Hỏng toàn bộ ổ đĩa chứa cả data và WAL.
- Mất máy chủ hoặc trung tâm dữ liệu.
- Hư hỏng dữ liệu lan sang các bản sao đồng bộ.
- Lỗi vận hành hoặc mã độc có quyền truy cập mọi bản sao.

Các rủi ro này cần kiến trúc dự phòng, backup tách biệt, kiểm soát truy cập, mã hóa, giám sát và diễn tập phục hồi.

### 13.3. Sao lưu phải được kiểm tra khôi phục

Một file backup có mặt trên storage **chưa chứng minh** có thể phục hồi. Cần định kỳ:

- Xác minh backup hoàn tất và có checksum/kiểm tra tính toàn vẹn phù hợp.
- Kiểm tra chuỗi WAL archive liên tục.
- Thực hiện restore vào môi trường riêng.
- Đo thời gian phục hồi và xác nhận dữ liệu tới đúng mốc.
- Ghi nhận ai có quyền xóa/sửa backup và cách bảo vệ bản sao ngoài hệ thống chính.

**Backup chưa từng restore thử là một giả định chưa được kiểm chứng.**

## 14. Những hiểu lầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “COMMIT trả thành công nghĩa là mọi data page đã ghi vào file bảng.” | WAL cần thiết có thể đã được flush; data page chính có thể ghi sau. |
| “Checkpoint mới làm giao dịch bền vững.” | Commit và WAL flush là ranh giới xác nhận; checkpoint hỗ trợ phục hồi. |
| “WAL là bản backup đầy đủ.” | WAL phục vụ ghi log/phục hồi; PITR cần base backup và chuỗi WAL phù hợp. |
| “fsync off chỉ làm chậm khởi động.” | Tắt fsync có thể gây mất giao dịch đã xác nhận và rủi ro hỏng dữ liệu sau crash. |
| “synchronous_commit off đồng nghĩa mọi giao dịch đều mất.” | Chỉ giao dịch nằm trong cửa sổ WAL chưa flush có nguy cơ mất khi crash; nó vẫn có thể tồn tại nếu log được flush sau đó. |
| “Replication là backup.” | Replica có thể nhận thao tác xóa hoặc dữ liệu sai đã commit; backup/PITR có mục đích khác. |
| “Synchronous replication bảo vệ mọi thảm họa.” | Phạm vi phụ thuộc standby, mức xác nhận, flush, failover và phần cứng. |
| “Ứng dụng timeout khi COMMIT nghĩa là transaction rollback.” | Có thể commit đã xong nhưng phản hồi bị mất; kết quả phía client chưa rõ. |
| “Durability đảm bảo dữ liệu luôn đúng nghiệp vụ.” | Nó lưu giữ kết quả đã commit, kể cả khi ứng dụng đã commit một dữ liệu sai. |
| “Đọc được từ cùng phiên sau UPDATE là đã bền vững.” | Có thể vẫn ở transaction chưa commit hoặc bộ nhớ; cần xác nhận commit và hiểu cấu hình flush. |
| “Backup thành công nghĩa là khôi phục chắc chắn thành công.” | Cần kiểm tra restore và chuỗi WAL thực tế. |

## 15. Bài tập vận dụng

### Bài 1. Phân biệt COMMIT và ghi data page

Một giao dịch UPDATE hai tài khoản. PostgreSQL đã ghi commit record và flush WAL theo cấu hình đồng bộ; các data page mới chưa được ghi về tệp bảng. Ngay sau đó máy chủ mất điện.

**Câu hỏi:** Sau khi khởi động lại và crash recovery, DBMS dựa vào cơ chế nào để phục hồi giao dịch? Vì sao không cần buộc mọi data page phải được ghi trước khi trả xác nhận?

### Bài 2. Đánh giá cấu hình

Một DBA đặt `synchronous_commit = off` để giảm độ trễ. Ứng dụng nhận xác nhận commit rồi primary bị crash ngay sau đó.

**Câu hỏi:** Có thể mất giao dịch vừa được báo thành công không? Điều đó có đồng nghĩa PostgreSQL chắc chắn phục hồi thành dữ liệu hỏng không? Hãy giải thích sự khác nhau.

### Bài 3. Phân biệt replication và backup

Một quản trị viên xóa nhầm bảng quan trọng rồi commit. Standby bất đồng bộ nhận và áp dụng thao tác xóa.

**Câu hỏi:** Vì sao standby không giúp khôi phục bảng? Cần những thành phần nào để phục hồi tới thời điểm trước lệnh xóa?

### Bài 4. Client timeout khi COMMIT

Ứng dụng gửi lệnh COMMIT chuyển 500.000 đồng nhưng bị timeout trước khi nhận phản hồi.

**Câu hỏi:** Vì sao không nên tự động gửi lại một lệnh trừ/cộng tiền mới? Đề xuất cách dùng request_id để xử lý an toàn.

### Bài 5. Chọn RPO/RTO

Một dịch vụ đăng ký học có thể chấp nhận mất tối đa 30 giây dữ liệu khi thảm họa vùng; dịch vụ thanh toán không chấp nhận mất giao dịch đã xác nhận trong failover thông thường.

**Câu hỏi:** Những cơ chế replication, WAL, backup/PITR và kiểm thử nào cần được đánh giá cho từng dịch vụ? Vì sao không thể dùng một cấu hình chung mà không xét yêu cầu nghiệp vụ?

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** PostgreSQL dùng WAL đã flush để redo các thay đổi cần thiết trong crash recovery. Data page có thể được ghi về sau vì WAL bảo vệ quy tắc ghi trước; DBMS không phải flush tất cả trang chính tại từng commit.

**Bài 2.** Có. Với `synchronous_commit = off`, commit có thể được xác nhận trước khi WAL liên quan được flush; nếu crash trong khoảng đó, giao dịch gần đây có thể bị mất. Điều này không đồng nghĩa cơ sở dữ liệu sẽ phục hồi thành cấu trúc tùy tiện: PostgreSQL vẫn dùng WAL và trạng thái giao dịch để phục hồi tính nhất quán nội bộ. Rủi ro là mất một số commit vừa được báo thành công.

**Bài 3.** Replication truyền cả thao tác xóa hợp lệ sang standby, nên standby cũng có thể mất bảng. Cần base backup hợp lệ và chuỗi WAL archive đủ liên tục để PITR tới thời điểm trước lệnh xóa; sau đó xác minh dữ liệu và quy trình chuyển dịch vụ.

**Bài 4.** Timeout không cho biết COMMIT đã hoàn tất hay chưa. Nếu retry mù, giao dịch có thể áp dụng hai lần. Tạo request_id duy nhất, lưu request và kết quả trong cùng transaction, đặt PK/UNIQUE trên request_id; khi retry, tra cứu trạng thái đã lưu hoặc xử lý xung đột duy nhất trước khi quyết định có thực hiện nghiệp vụ.

**Bài 5.** Dịch vụ đăng ký có thể chấp nhận replication bất đồng bộ nếu độ trễ/failover được đo và đáp ứng RPO 30 giây, nhưng vẫn cần WAL, backup, archive, PITR và restore drill. Dịch vụ thanh toán cần đánh giá commit flush cục bộ, synchronous replication tới standby phù hợp, quy trình failover bảo đảm chọn bản sao đã xác nhận, backup độc lập và diễn tập. RTO, độ trễ và tính sẵn sàng cũng phải được xác định. Không có một tham số duy nhất giải quyết mọi loại sự cố.

</details>

## 16. Tổng kết

- **Durability** yêu cầu giao dịch đã được xác nhận commit được lưu giữ qua các sự cố thuộc phạm vi bảo đảm của hệ thống.
- Trong PostgreSQL, **WAL** là nền tảng phục hồi: log cần thiết được flush theo cấu hình trước khi xác nhận commit đồng bộ; data page có thể ghi xuống tệp chính sau.
- **COMMIT**, **WAL flush**, **data page write** và **checkpoint** là những khái niệm khác nhau; checkpoint không phải mốc xác nhận giao dịch.
- `fsync` và `synchronous_commit` ảnh hưởng trực tiếp tới điều kiện lưu bền vững; cần hiểu cấu hình thực tế trước khi thay đổi.
- **Replication đồng bộ/bất đồng bộ**, **backup**, **WAL archive** và **PITR** giải quyết những rủi ro khác nhau. Replica không thay thế backup.
- Khi client mất kết nối lúc COMMIT, kết quả có thể chưa rõ từ phía ứng dụng; **idempotency key** và cơ chế đối chiếu giúp retry an toàn.
- Durability không bảo vệ khỏi dữ liệu sai đã commit, thao tác xóa nhầm hoặc mọi dạng thảm họa; cần constraint, audit, backup tách biệt và diễn tập phục hồi.

Trước khi tuyên bố một giao dịch “đã lưu an toàn”, hãy xác định **DBMS đã xác nhận ở mức nào, WAL đã được flush ra sao, standby có thực sự đồng bộ không và hệ thống có thể phục hồi tới đâu**. Đó là cách chuyển khái niệm Durability từ định nghĩa ACID thành một cam kết vận hành có thể kiểm chứng.
