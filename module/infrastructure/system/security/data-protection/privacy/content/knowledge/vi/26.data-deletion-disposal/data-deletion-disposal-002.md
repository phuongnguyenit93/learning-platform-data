# Xóa logic và xóa vật lý

> **Chương:** Xóa và hủy dữ liệu  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Bài học:** Phân biệt xóa logic (logical/soft deletion), xóa vật lý ở cấp ứng dụng và cơ sở dữ liệu (hard deletion), cùng việc loại bỏ khả năng khôi phục dữ liệu trên phương tiện lưu trữ. Hiểu khi nào một thao tác chỉ làm ẩn dữ liệu, khi nào dữ liệu thực sự bị loại khỏi nơi lưu hoạt động, và vì sao xóa một hàng trong database chưa đồng nghĩa mọi bản sao đã được hủy an toàn.

Một người học nhấn **“Xóa tài khoản”**. Ứng dụng hiển thị “Tài khoản đã được xóa thành công”, nhưng bảng **users** vẫn còn email và lịch sử học với cột **deleted_at**. Trong khi đó, hệ thống marketing tiếp tục gửi email từ bản sao trong warehouse; bản backup cũ vẫn có toàn bộ hồ sơ; đội hỗ trợ có thể khôi phục tài khoản bằng một nút admin. Đối với người dùng, chữ **“xóa”** thường gợi ý dữ liệu không còn được sử dụng. Đối với nhóm kỹ thuật, “xóa” đôi khi chỉ nghĩa là **không hiển thị trên màn hình**.

Ngược lại, một kỹ sư chạy lệnh **DELETE FROM users** trong cơ sở dữ liệu chính rồi thông báo “đã xóa vật lý tuyệt đối”. Lệnh đó có thể loại hàng khỏi mô hình dữ liệu đang hoạt động nhưng **không tự bảo đảm** rằng dữ liệu đã biến mất khỏi WAL, bản sao đọc, backup, ổ đĩa SSD, log, cache hoặc dịch vụ bên thứ ba. Nếu chưa xác định rõ **mức xóa và phạm vi xóa**, cả người dùng lẫn nhân viên có thể hiểu sai kết quả.

Bài học này giúp xây dựng **ngữ nghĩa xóa chính xác** và quy trình có thể kiểm chứng: quyết định dữ liệu nào phải ngừng sử dụng, dữ liệu nào cần xóa logic trước, dữ liệu nào phải loại khỏi hệ thống hoạt động, dữ liệu nào cần hủy trên phương tiện, dữ liệu nào được giữ theo ngoại lệ hợp lệ, và cách ngăn dữ liệu quay lại sau restore hoặc đồng bộ. Đây là phần cốt lõi của **Privacy by Design** trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**: bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể dữ liệu đến quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

> **Lưu ý pháp lý:** Quyền yêu cầu xóa, thời hạn xử lý, nghĩa vụ giữ lại, ngoại lệ, thông báo và kỹ thuật hủy dữ liệu phụ thuộc pháp luật áp dụng, loại dữ liệu, vai trò các bên và mục đích. Không mặc định GDPR áp dụng cho mọi hoạt động tại Việt Nam; cũng không giả định một điều khoản pháp luật của một nước tự động áp dụng mọi nơi. Ví dụ về thời gian, trạng thái và quy trình bên dưới chỉ mang tính đào tạo. Tổ chức phải kiểm tra pháp luật hiện hành, hợp đồng, nghĩa vụ chứng cứ và chỉ dẫn của người có thẩm quyền trước khi áp dụng. **Xóa logic, xóa hàng database và hủy phương tiện là ba khái niệm kỹ thuật cần được phân biệt với việc đáp ứng nghĩa vụ pháp lý về xóa.**

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **xóa logic**, **xóa vật lý ở mức hệ thống dữ liệu**, **xóa an toàn/hủy phương tiện**, **crypto-erasure** và **ẩn danh hóa** khác nhau thế nào.
2. Trình bày vì sao **soft delete** không đồng nghĩa đã loại bỏ dữ liệu cá nhân, còn **DELETE** trong SQL không tự bảo đảm dữ liệu không thể được khôi phục từ mọi tầng lưu trữ.
3. Nhận diện bản sao trong **database replica, MVCC/WAL, cache, search index, data warehouse, file/object storage, log, event/queue, backup, endpoint và nhà cung cấp**.
4. Thiết kế quy trình từ **tiếp nhận yêu cầu/quy tắc retention → đánh giá phạm vi và ngoại lệ → cô lập/ngừng dùng → xóa ở nơi lưu hoạt động → đối soát bản sao → xác minh → phản hồi**.
5. Đặt tiêu chí khi nào cần khoảng thời gian khôi phục có kiểm soát và khi nào không được dùng **grace period** để trì hoãn nghĩa vụ xóa.
6. Phân tích rủi ro **dữ liệu tái xuất hiện** qua CDC, queue retry, ETL, import, restore và bản sao tại vendor.
7. Xác định biện pháp kỹ thuật như **tombstone, version/generation, idempotency, outbox, retry, suppression, key management và reconciliation**.
8. Xử lý quan hệ giữa xóa và **legal hold, nghĩa vụ lưu giữ, khiếu nại, chứng từ, bảo mật và quyền cá nhân** mà không coi bất kỳ ngoại lệ nào là giấy phép giữ vô hạn.
9. Viết tiêu chí kiểm chứng và lời phản hồi minh bạch, phân biệt **đã ngừng dùng, đã xóa trong hệ thống hoạt động, đang xử lý backup và đã hủy phương tiện**.
10. Thực hành trên ví dụ SQL, TypeScript, YAML, sơ đồ Mermaid, bảng kiểm và tình huống để đưa Privacy by Design vào kiến trúc sản phẩm.

## 2. Khái niệm “xóa” cần được định nghĩa theo tầng

### 2.1. Xóa trên giao diện

Một nút biến mất khỏi dashboard hoặc một hồ sơ không còn xuất hiện trong kết quả tìm kiếm **chỉ xác nhận thay đổi cách hiển thị**, chưa xác nhận dữ liệu nền đã được xóa. Ví dụ trang cá nhân bị ẩn nhưng nhân viên Support vẫn xem và export được. Đây không phải bằng chứng đủ cho một yêu cầu xóa dữ liệu.

### 2.2. Xóa logic (logical/soft deletion)

Hệ thống **đánh dấu dữ liệu không còn hoạt động** nhưng vẫn giữ lại bản ghi hoặc nội dung ở nơi lưu. Thường thấy:

- **deleted_at** khác null.
- **status = DELETED/INACTIVE/PENDING_DELETION**.
- **is_deleted = true**.
- Một **tombstone** biểu thị khóa dữ liệu đã bị xóa.
- Di chuyển bản ghi vào vùng cách ly chờ xử lý theo điều kiện.

Mục đích có thể là hỗ trợ hủy thao tác nhầm, đồng bộ trạng thái qua các hệ thống, giải quyết tranh chấp hợp lệ hoặc bảo toàn quan hệ dữ liệu trong một khoảng thời gian đã thẩm định. Nhưng **dữ liệu cá nhân vẫn hiện diện**, có thể còn bị truy cập hoặc dùng sai.

### 2.3. Xóa vật lý ở cấp logic của hệ thống (hard delete)

Một bản ghi, đối tượng hoặc tệp được **loại bỏ khỏi cấu trúc dữ liệu đang hoạt động** bằng thao tác như:

- SQL **DELETE** có điều kiện.
- Xóa document khỏi document database.
- Xóa object/phiên bản trong object store theo API thích hợp.
- Xóa file khỏi filesystem.
- Loại dữ liệu khỏi search index hoặc cache.

Trong ngôn ngữ phát triển phần mềm, đây thường được gọi **hard delete** hoặc **physical delete** để phân biệt soft delete. Tuy nhiên **hard delete ở cấp database không đồng nghĩa sanitization ở mức thiết bị hoặc mọi bản sao**, vì engine, ổ đĩa và các dịch vụ khác có cơ chế lưu riêng.

### 2.4. Xóa vật lý/an toàn ở cấp phương tiện (media sanitization)

Đây là nhóm biện pháp nhằm làm dữ liệu **không thể khôi phục bằng phương pháp thực tế tương ứng với mức rủi ro và loại phương tiện**, như cơ chế xóa an toàn được nhà sản xuất hỗ trợ, crypto-erasure với quản lý khóa phù hợp hoặc phá hủy vật lý phương tiện. Hiệu lực phụ thuộc **công nghệ ổ đĩa, trạng thái dữ liệu, mức bảo vệ và phương pháp kiểm chứng**, không thể suy chỉ từ lệnh xóa file.

Không có một phương pháp ghi đè nhiều lượt chung luôn phù hợp cho mọi SSD, cloud storage, database hoặc thiết bị di động. Với lưu trữ quản lý bởi cloud, trách nhiệm sanitization tầng vật lý thường thuộc nhà cung cấp theo hợp đồng/kiến trúc, còn tổ chức vẫn phải quản trị **xóa logical objects, phiên bản, khóa, quyền và bản sao**.

### 2.5. Cryptographic erasure (crypto-erasure)

Trong thiết kế phù hợp, dữ liệu được mã hóa bằng khóa có vòng đời được kiểm soát; khi hủy **đúng khóa giải mã và những bản sao liên quan**, ciphertext có thể trở nên không còn giải mã được bằng phương pháp thực tế tương ứng. Đây không tự là một phím “xóa mọi thứ”: nếu khóa dùng chung cho nhiều người, có key escrow, phiên bản sao lưu khóa, plaintext cache, log, bản xuất hoặc bản sao đã giải mã, việc hủy một khóa không xóa được toàn bộ dữ liệu liên quan.

### 2.6. Xóa định danh (de-identification), bút danh và ẩn danh

- **Masking/redaction:** Che một phần hiển thị hoặc loại trường nhất định; có thể còn cá nhân.
- **Pseudonymization:** Thay định danh bằng mã, vẫn có khả năng liên kết hoặc khôi phục theo bối cảnh.
- **Anonymization:** Xử lý nhằm giảm khả năng nhận diện đến mức đáp ứng tiêu chí theo bối cảnh và luật áp dụng.
- **Aggregation:** Gom số liệu; nhóm nhỏ hoặc dữ liệu hiếm vẫn có thể gây suy luận.

Không tự tuyên bố **“đã xóa dữ liệu cá nhân”** chỉ vì đổi email thành hash hoặc xóa cột tên. Cần đánh giá khả năng nhận diện lại từ các trường còn lại và nguồn liên kết.

### 2.7. Quyền xóa là yêu cầu pháp lý/nghiệp vụ, không phải tên hàm

Khi một quyền xóa áp dụng, tổ chức phải đánh giá những hoạt động và bản sao nằm trong phạm vi, điều kiện, thời hạn, ngoại lệ và trách nhiệm bên nhận. Kết quả có thể yêu cầu **ngừng xử lý, xóa hoặc biện pháp khác** theo luật. Một phương thức **softDeleteUser()** không tự chứng minh đáp ứng quyền; ngược lại, việc giữ có giới hạn một chứng từ theo nghĩa vụ bắt buộc có thể cần được đánh giá khác với dữ liệu marketing.

## 3. Bảng so sánh các phương pháp

| Tiêu chí | Xóa logic | Hard delete trong DB/file/object | Sanitization/crypto-erasure |
| --- | --- | --- | --- |
| Nội dung còn ở nơi lưu hoạt động? | Thường có | Không còn là bản ghi/đối tượng đang hoạt động theo thao tác | Phụ thuộc phạm vi phương tiện và khóa |
| Có thể khôi phục dễ bằng tính năng ứng dụng? | Có thể, nếu được cho phép | Thường không từ dữ liệu hoạt động | Không nên nếu đã hủy đúng phạm vi |
| Có bảo đảm xóa khỏi backup không? | Không | Không | Chỉ khi đã xử lý/đánh giá cả backup phù hợp |
| Có bảo đảm xóa khỏi log/cache/vendor? | Không | Không | Không nếu chúng nằm ngoài phạm vi xử lý |
| Có hỗ trợ đồng bộ trạng thái xóa? | Có thể qua tombstone/event | Có thể qua event/manifest bổ sung | Cần cơ chế định vị và chứng cứ ngoài thao tác |
| Có nghĩa là đã tuân thủ luật? | Không tự động | Không tự động | Không tự động |
| Rủi ro điển hình | Dữ liệu ẩn vẫn tồn tại và bị dùng lại | Xóa thiếu bản sao, không thể rollback, race condition | Chọn sai khóa, còn plaintext, method không phù hợp phương tiện |
| Bằng chứng cần | Trạng thái và chặn dùng/truy cập | Kết quả thao tác, đối soát nguồn/đích | Phương pháp/khóa/phương tiện, phạm vi và xác minh |

**Điểm quan trọng:** Cần chọn **kết quả mong muốn** trước rồi mới chọn công cụ. Nói “chúng tôi dùng hard delete” không trả lời được người dùng: **dữ liệu nào, ở những nơi nào, khi nào và có còn được dùng hay khôi phục được không?**

## 4. Vì sao có soft delete và khi nào nó phù hợp?

### 4.1. Khôi phục thao tác nhầm theo thiết kế

Một ứng dụng có thể cho phép người dùng hoàn tác một thao tác xóa **một tài liệu** trong phạm vi thời gian hiển thị rõ, nếu không mâu thuẫn với yêu cầu xóa/điều kiện xử lý liên quan. Dữ liệu được đánh dấu xóa logic trong khoảng đó, sau đó có thể chuyển sang bước hard delete.

Tuy nhiên **một yêu cầu thực hiện quyền xóa dữ liệu cá nhân** không mặc nhiên có cùng khoảng trì hoãn như chức năng thùng rác. Việc áp dụng grace period phải được thẩm định theo luật và mục đích; không tự đặt mốc “30 ngày” rồi coi đó là quyền giữ lại.

### 4.2. Khả năng đồng bộ trong hệ phân tán

Nếu xóa row ngay, một consumer offline có thể không biết rằng row đã bị xóa. Tombstone hoặc sự kiện **AccountDeletionRequested/RecordDeleted** có thể giúp consumer xóa bản sao. Tombstone nên chỉ mang **định danh tối thiểu và phiên bản cần để đồng bộ**, không mang toàn bộ dữ liệu đã xóa.

### 4.3. Hạn chế tái tạo từ dữ liệu cũ

Một trạng thái xóa có version/generation có thể cho phép hệ thống phân biệt **bản ghi lịch sử gửi lại** với **dữ liệu hợp lệ được tạo mới**. Nếu không có cách kiểm tra, một job import cũ có thể tái tạo tài khoản đã xóa.

### 4.4. Giải quyết phụ thuộc dữ liệu trong thời gian chuyển tiếp

Xóa một tài khoản có thể ảnh hưởng hóa đơn, lịch sử thanh toán, quyền truy cập, học bạ, khóa học, đánh giá và dữ liệu về người khác. Một bước chuyển trạng thái giúp hệ thống điều phối, nhưng **không phải lý do tự giữ vô thời hạn toàn bộ hồ sơ gốc**.

### 4.5. Hạn chế của soft delete

Nếu dữ liệu vẫn đọc được trong:

- Query không lọc **deleted_at**.
- Dashboard admin và API export.
- Search index.
- Analytics warehouse.
- Backup và log.
- Công cụ AI hoặc vendor.

thì soft delete có thể chưa giảm đáng kể việc sử dụng ngoài mục đích. Cần chặn truy cập và xử lý các bản sao theo phạm vi.

### 4.6. Quyết định soft delete là quyết định về vòng đời

Trước khi dùng, phải ghi:

1. Mục đích còn giữ dữ liệu.
2. Loại dữ liệu và người chịu trách nhiệm.
3. Khi nào được khôi phục, ai có quyền.
4. Có hoạt động nào bị cấm sau soft delete.
5. Điều kiện chuyển sang hard delete.
6. Cách xử lý backup, queue, vendor.
7. Cách trả lời người dùng không gây hiểu nhầm.

## 5. Hard delete không đồng nghĩa không thể phục hồi

### 5.1. SQL DELETE thay đổi trạng thái logic của database

Trong nhiều hệ quản trị, **DELETE** đánh dấu/loại một row khỏi tập kết quả hợp lệ theo cơ chế giao dịch. Tùy engine, dữ liệu cũ có thể còn trong các page, MVCC version, WAL/redo log, replication log hoặc backup cho đến khi cơ chế dọn dẹp và vòng đời tương ứng xử lý. Không được khẳng định một lệnh SQL bảo đảm ghi đè vật lý mọi byte.

### 5.2. MVCC và phiên bản cũ

Multi-Version Concurrency Control cho phép các giao dịch đọc snapshot nhất quán. Engine có thể giữ phiên bản row cũ cho giao dịch đang mở hoặc phục hồi trong một thời gian. **VACUUM/compaction/garbage collection** có thể thu hồi không gian theo điều kiện hệ thống, nhưng tên lệnh và hiệu quả lưu trữ khác nhau theo engine.

### 5.3. WAL/redo/binlog và CDC

Write-Ahead Log, transaction log hoặc change-data-capture có thể chứa:

- Thông tin thay đổi row.
- Một phần hoặc toàn bộ giá trị trước/sau.
- Định danh phục vụ replay.
- Sự kiện deletion.

Các luồng này cần retention, quyền, mã hóa và quản trị bản sao riêng. Không tự xóa transaction log bằng tay làm hỏng khôi phục; phải dùng cơ chế được engine và quy trình vận hành hỗ trợ.

### 5.4. Replicas và search indexes

Một row bị xóa ở primary có thể chưa được xử lý ở read replica hoặc index bất đồng bộ. Hệ thống chỉ xem primary có thể trả lời “không còn dữ liệu” trong khi API search vẫn trả về hồ sơ. Cần kiểm tra **độ trễ đồng bộ, kết quả retry và tình trạng bản sao**.

### 5.5. SSD, flash và wear leveling

Ghi đè một file không bảo đảm ghi đè chính xác những ô vật lý trước đây trên SSD do wear leveling, over-provisioning và cơ chế của controller. Xóa thiết bị phải dựa vào **khả năng sanitization của phần cứng/phần mềm phù hợp** và quy trình được quản lý. Không coi lệnh **rm**, xóa thùng rác hoặc overwrite thủ công là xác nhận hủy an toàn trên mọi công nghệ.

### 5.6. Cloud-managed storage

Trong cloud, tổ chức thường không trực tiếp thao tác trên ổ vật lý. Trách nhiệm chia thành:

- Khách hàng quản lý **đối tượng, phiên bản, snapshot, IAM, lịch lưu/xóa, khóa và dịch vụ** theo mô hình trách nhiệm.
- Nhà cung cấp quản lý phần cứng và các lớp sanitization thuộc phạm vi họ cam kết.

Cần xem **điều khoản, tài liệu kỹ thuật, các chức năng versioning/retention/immutability và bằng chứng bảo đảm**. Không tự hứa đã hủy phương tiện chỉ vì xóa object khỏi bucket.

### 5.7. Một từ “permanent” cần phạm vi cụ thể

Thông báo “Permanently deleted” có thể được hiểu tuyệt đối. Nếu thực tế chỉ hoàn tất hard delete ở active store nhưng backup còn đến kỳ vòng đời riêng, cách diễn đạt phải được thẩm định và phản ánh chính xác nghĩa vụ. Hãy định nghĩa **permanent với đối tượng, hệ thống, phạm vi và khả năng phục hồi** thay vì dùng như nhãn marketing.

## 6. Lựa chọn phương pháp theo loại dữ liệu và yêu cầu

### 6.1. Không dùng một chính sách cho tất cả

| Nhóm dữ liệu | Tình huống và mục đích | Hướng cần đánh giá |
| --- | --- | --- |
| Hồ sơ tài khoản | Người dùng yêu cầu đóng/xóa | Phân biệt khóa tài khoản, xóa dữ liệu thuộc phạm vi, nghĩa vụ giữ |
| Hồ sơ marketing | Mục đích không còn hoặc lựa chọn thay đổi | Ngừng dùng/chia sẻ, xóa hoặc giới hạn theo luật |
| Hóa đơn/chứng từ | Có thể có nghĩa vụ lưu chứng từ | Tách dữ liệu cần giữ với phần không cần, giới hạn mục đích và quyền |
| Nội dung hỗ trợ | Ticket có dữ liệu tự do/nhạy cảm | Thời hạn, redaction, bản sao tại vendor/AI |
| Nhật ký bảo mật | Cần điều tra hoặc phòng chống lạm dụng | Đánh giá điều kiện, giảm PII, retention và quyền |
| Hồ sơ học tập | Có thể gắn với chứng chỉ/kỳ học | Phân loại mục đích, tính cần thiết, yêu cầu cá nhân và nghĩa vụ |
| Dữ liệu test | Không còn nhu cầu sau test | Ưu tiên dữ liệu giả, cleanup cả log/snapshot/artifact |
| Tài liệu trên thiết bị | Thiết bị được thay hoặc thanh lý | Sanitization theo phương tiện và dữ liệu thực |

Bảng không khẳng định loại dữ liệu nào luôn được hoặc không được xóa theo luật; đó là **khung đặt câu hỏi** trước quyết định.

### 6.2. Khi người dùng nói “xóa tài khoản”

Cần phân biệt ít nhất bốn kết quả:

1. **Vô hiệu hóa đăng nhập:** Không còn dùng tài khoản, dữ liệu có thể vẫn được giữ.
2. **Ẩn/soft delete:** Hồ sơ không còn hiển thị thường xuyên nhưng dữ liệu vẫn hiện diện.
3. **Xóa dữ liệu cá nhân thuộc phạm vi:** Loại khỏi những nơi xử lý được xác định, có ngoại lệ hợp lệ nếu có.
4. **Sanitization thiết bị/phương tiện:** Thường liên quan tới loại bỏ lưu trữ vật lý/thiết bị, khác với xử lý tài khoản.

Giao diện và chính sách phải phân biệt các kết quả khi thông tin này quan trọng đối với người dùng.

### 6.3. Không dùng nhu cầu điều tra mơ hồ làm ngoại lệ vĩnh viễn

Một tổ chức có thể cần giữ một số dữ liệu cho tranh chấp hoặc nghĩa vụ cụ thể, nhưng cần ghi **mục đích, phạm vi, căn cứ, người duyệt, quyền và tiêu chí kết thúc**. Không tự chuyển mọi dữ liệu vào “legal archive” để né xóa.

### 6.4. Dữ liệu dẫn xuất và tính cá nhân

Embedding, điểm dự đoán, hồ sơ suy luận hoặc mô hình được tạo từ dữ liệu có thể cần đánh giá xem còn liên quan tới cá nhân và nghĩa vụ nào áp dụng. Không tự cho rằng chỉ dữ liệu gốc trong bảng users mới liên quan tới quyền xóa.

### 6.5. Cân bằng chính xác dữ liệu và quyền người khác

Một bài đăng có người dùng A và người khác B; một hóa đơn có người mua, người nhận và giao dịch. Xóa theo yêu cầu của A có thể ảnh hưởng dữ liệu/ quyền của B hoặc nghĩa vụ chứng từ. Cần **phân tích đối tượng và quan hệ**, tránh xóa thiếu hoặc xóa quá phạm vi.

## 7. Vòng đời dữ liệu và các trạng thái xóa

### 7.1. Một mô hình trạng thái minh họa

~~~mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Restricted: Có yêu cầu hợp lệ / hết mục đích
    Restricted --> PendingAssessment: Đang xác định phạm vi và ngoại lệ
    PendingAssessment --> RetainedException: Có nghĩa vụ giữ phần cụ thể
    PendingAssessment --> SoftDeleted: Cần đánh dấu để điều phối
    SoftDeleted --> Purging: Bắt đầu xóa ở nguồn và các bản sao
    Purging --> Verification: Kết quả từ hệ thống và vendor
    Verification --> Purging: Chưa đủ hoặc còn bản sao cần xử lý
    Verification --> CompletedScoped: Đạt trong phạm vi xác định
    RetainedException --> RestrictedRetention: Giữ giới hạn, không dùng ngoài mục đích
    RestrictedRetention --> PendingAssessment: Hết điều kiện giữ
    CompletedScoped --> [*]
~~~

Đây là mô hình quản trị minh họa. Luật có thể yêu cầu xử lý theo trình tự/thời hạn khác; không mặc định luôn phải qua soft delete trước hard delete. **RetainedException** không có nghĩa có thể tiếp tục quảng cáo hay dùng dữ liệu cho mọi mục đích.

### 7.2. Khác biệt giữa trạng thái nghiệp vụ và trạng thái vật lý

Một ticket **COMPLETED_SCOPED** cần giải thích:

- Những data stores nào đã được xóa/kiểm chứng.
- Có backup với vòng đời riêng không.
- Có ngoại lệ giữ nào được phê duyệt.
- Những nguồn nào thuộc quyền tổ chức hoặc vendor độc lập.
- Có giới hạn về khả năng xác minh không.

Không coi trạng thái trong hệ thống ticket tự chứng minh mọi byte đã bị sanitization.

### 7.3. Có thể cần trạng thái “không được sử dụng”

Trong thời gian chờ xóa, dữ liệu có thể cần bị hạn chế truy cập và không được dùng cho marketing, analytics hoặc profiling ngoài phạm vi. **Soft delete không tự áp các hạn chế này**, phải có control tại nguồn và consumer.

### 7.4. Dữ liệu cần giữ và dữ liệu phải loại bỏ có thể cùng một tài khoản

Một hóa đơn cần giữ theo nghĩa vụ có thể chứa ID liên quan một tài khoản đã xóa. Cần tách **chứng từ cần thiết**, tối thiểu hóa thuộc tính và giới hạn mục đích/role; không vì có chứng từ mà tự giữ toàn bộ clickstream hay sở thích quảng cáo.

### 7.5. Ngày đóng yêu cầu không đồng nghĩa ngày thiết bị được sanitization

Nếu backup hoặc thiết bị dùng chung theo vòng đời khác, kết quả phản hồi phải đúng những gì đã xử lý, điều gì được giữ có căn cứ và những gì còn trong cơ chế kiểm soát. Tránh lời hứa không thể kiểm chứng; đồng thời không dùng sự phức tạp kỹ thuật làm lý do bỏ nghĩa vụ.

## 8. Phân biệt các hành động trong hệ thống

### 8.1. Vô hiệu hóa (disable)

Chặn xác thực hoặc khóa tính năng. Dữ liệu có thể còn đầy đủ. Phù hợp với bảo vệ tài khoản hoặc ngừng hoạt động nhưng **không phải phương pháp xóa dữ liệu tự thân**.

### 8.2. Ẩn khỏi giao diện (hide/unpublish)

Ngăn người khác xem qua một kênh. Nếu nội dung đã bị chia sẻ/public thì có thể tồn tại bản sao. Cần xem API, search index, CDN và dữ liệu đã tải.

### 8.3. Lưu trữ (archive)

Di chuyển dữ liệu khỏi nơi sử dụng thường xuyên sang vùng có mục đích và quyền khác. **Archive không bằng delete**. Một số dữ liệu cần lưu có kiểm soát; archive không phải lựa chọn thay thế mặc định cho yêu cầu xóa hợp lệ.

### 8.4. Xóa logic (soft delete)

Đánh dấu đối tượng đã xóa, có thể giữ payload cho một mục đích đã thẩm định trong thời hạn giới hạn. Cần chặn dùng ngoài phạm vi và có kế hoạch chuyển bước.

### 8.5. Xóa ở nguồn hoạt động (active-store hard delete)

Loại row/document/object đang hoạt động. Cần xem những hệ thống phụ đã có bản sao và ý nghĩa của thao tác ở engine.

### 8.6. Purge bản sao (replica/downstream purge)

Xóa bản sao tại warehouse, index, cache, email, CRM, analytics và processor theo phạm vi cần. Đây thường là **nhiều tác vụ có kết quả riêng**, không thể suy từ một lệnh database.

### 8.7. Hủy/khử khả năng truy cập trên phương tiện

Áp dụng khi thanh lý ổ đĩa, băng lưu trữ, thiết bị hoặc có kiến trúc mã hóa cho phép xử lý khóa phù hợp. Cần chọn phương pháp theo loại thiết bị, phân loại dữ liệu, tiêu chuẩn/quy chế có hiệu lực và bằng chứng thực hiện.

### 8.8. Ẩn danh hóa đủ điều kiện

Nếu dữ liệu được chuyển thành dạng không còn là dữ liệu cá nhân theo đánh giá thực tế và tiêu chí luật áp dụng, tổ chức có thể có lựa chọn sử dụng thống kê/kiến thức mà không giữ hồ sơ cá nhân. Nhưng **ẩn danh hóa giả hoặc bút danh không thay xóa** trong trường hợp nghĩa vụ yêu cầu loại bỏ dữ liệu cá nhân.

## 9. Lập bản đồ mọi nơi dữ liệu có thể tồn tại

### 9.1. Bắt đầu từ chủ thể, mục đích và nguồn

Một quy trình xóa không thể đầy đủ nếu chỉ biết tên bảng. Đối với mỗi nhóm dữ liệu cá nhân, phải xác định:

1. **Chủ thể:** Người dùng, người nhận hàng, trẻ em, nhân viên, người thứ ba trong ticket?
2. **Mục đích:** Tài khoản, thanh toán, hỗ trợ, marketing, chống gian lận, báo cáo, AI?
3. **Nguồn:** Biểu mẫu, cảm biến, SDK, API, nhập từ đối tác?
4. **Định danh liên kết:** User ID, tenant ID, email, mã giao dịch, device ID, mã bút danh?
5. **Hệ thống gốc:** Database, object store, CRM, data lake?
6. **Bản sao/consumer:** Cache, index, queue, warehouse, log, vendor, CDN, thiết bị?
7. **Vòng đời:** Mục đích và hạn, ngoại lệ hợp lệ, cách xóa, backup/restore?
8. **Owner:** Ai xác định nghĩa vụ, ai thực thi và ai kiểm chứng?

### 9.2. Sơ đồ một nền tảng học tập giả định

~~~mermaid
flowchart LR
    U[Người học] --> A[Account service]
    U --> L[Learning service]
    A --> DB[(Primary DB)]
    L --> DB
    DB --> RP[(Read replica)]
    DB --> BK[(Backup / DR)]
    DB --> CDC[CDC / Event stream]
    CDC --> WH[(Data warehouse)]
    CDC --> SI[(Search index)]
    A --> CA[(Cache)]
    A --> CRM[Support CRM / Vendor]
    A --> EM[Email provider]
    L --> AI[AI / Analytics nếu có]
    DB --> LOG[(Logs / Monitoring)]
    CDC --> DLQ[(Dead-letter queue)]
    CRM --> SUB[Subprocessor]
    D[Deletion coordinator] --> DB
    D --> RP
    D --> BK
    D --> CDC
    D --> WH
    D --> SI
    D --> CA
    D --> CRM
    D --> EM
    D --> AI
    D --> LOG
    D --> DLQ
    D --> SUB
~~~

Những mũi tên từ coordinator biểu thị **trách nhiệm quản trị/đối soát**, không có nghĩa coordinator thực sự có quyền xóa trực tiếp mọi hệ thống. Một số vendor nhận chỉ dẫn qua hợp đồng hoặc API, một số bên nhận có nghĩa vụ riêng. **Phải phân vai và chứng minh kết quả theo phạm vi**.

### 9.3. Ma trận nơi lưu/xóa

| Nơi có dữ liệu | Bản ghi/bản sao ví dụ | Xóa logic/hard delete có nghĩa gì? | Cần kiểm chứng gì? |
| --- | --- | --- | --- |
| Primary SQL | User row, course status | Mark deleted hoặc DELETE row | Query, quan hệ, kết quả giao dịch |
| Read replica | Bản sao từ primary | Replication áp thay đổi | Độ trễ, trạng thái replica, query |
| Search index | Nội dung hồ sơ và token | Delete document/refresh index | Kết quả tìm kiếm và cache index |
| Cache | Session/profile object | Invalidate key/TTL | Không trả dữ liệu cũ sau xóa |
| CDN | Đối tượng/cache edge | Purge/invalidate khi phù hợp | Những edge/URL thuộc phạm vi |
| Warehouse | Dòng event và bảng tổng hợp | Delete/update row theo lineage | ETL/backfill/replay không tái tạo |
| Object storage | Avatar, ảnh ticket, file export | Xóa object và phiên bản phù hợp | Versioning, lifecycle, multipart, snapshot |
| Event bus | Thông điệp event và tombstone | Trạng thái xóa truyền tới consumer | Consumer offset, retry, DLQ, retention |
| Log/APM | Request, exception, trace | Redaction, TTL, xóa theo cơ chế | PII thừa, nơi lưu, backup log |
| Backup/DR | Snapshot hoặc bản mã hóa | Retention/restore guard/biện pháp phù hợp | Vòng đời và kiểm tra phục hồi |
| Vendor | CRM, email, AI | Hướng dẫn/xử lý quyền theo vai trò | Xác nhận trạng thái, subprocessor |
| Thiết bị người dùng | App cache và file offline | Xóa local data khi có điều kiện | App sync/offline, quyền thiết bị |

### 9.4. Data lineage và định danh

Khi email đã đổi, chỉ tìm theo email hiện tại có thể bỏ sót hồ sơ cũ ở CRM hoặc công cụ gửi thư. Cần liên hệ bằng những **mã tham chiếu có quản trị, data lineage và mapping** phù hợp. Nhưng bản đồ mapping cũng có thể chứa PII: quản lý quyền, thời hạn và tránh lập kho định danh vô hạn chỉ để tìm dữ liệu đã xóa.

### 9.5. Một tệp xuất cũng là bản sao

CSV được nhân viên tải về để phân tích trong notebook có thể nằm ngoài database chính. Khi dữ liệu hết mục đích hoặc có yêu cầu xóa thuộc phạm vi, cần xem **tệp tải xuống, cloud drive, email, issue tracker, artifact CI và bản sao trên thiết bị** theo luật và khả năng kiểm soát. Không nên hứa truy hồi mọi bản đã được phát tán ra ngoài thẩm quyền nếu chưa có bằng chứng.

### 9.6. Nguồn không còn active vẫn cần kiểm kê

Một hệ thống legacy được tắt khỏi sản phẩm có thể còn snapshot hoặc export. Không được suy “không còn chạy” nghĩa là không còn dữ liệu. Kế hoạch chuyển dịch và thanh lý cần gồm **đối soát và hủy theo phương pháp phù hợp**.

## 10. Xóa logic đúng thiết kế: dữ liệu bị ẩn và bị hạn chế xử lý

### 10.1. Soft delete cần lọc ở nhiều tầng

Nếu bảng có trường **deleted_at**, mọi đường đọc phải xác định rõ có được xem đối tượng đã xóa hay không:

- API public và profile.
- Dashboard Support.
- Export và báo cáo.
- Search và autocomplete.
- Lập chỉ mục/batch analytics.
- Jobs marketing/notification.
- Webhook, event và vendor.
- Admin/break-glass theo thẩm quyền.

**Mặc định không trả dữ liệu đã xóa** tại API thông thường là một thiết kế thường hữu ích, nhưng cần xem các chức năng và luật cụ thể. Không chỉ ẩn ở frontend khi backend vẫn cho truy vấn mọi row.

### 10.2. Mẫu SQL minh họa

~~~sql
-- Lược đồ minh họa, không phải migration sản xuất.
CREATE TABLE learner_account_demo (
    id                  BIGINT PRIMARY KEY,
    tenant_id           BIGINT NOT NULL,
    email               VARCHAR(255),
    account_status      VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
    deleted_at          TIMESTAMP NULL,
    deletion_request_id VARCHAR(80) NULL
);

-- Đánh dấu xóa logic sau khi đã xác định phạm vi và thẩm quyền.
UPDATE learner_account_demo
SET account_status = 'PENDING_DELETION',
    deleted_at = CURRENT_TIMESTAMP,
    deletion_request_id = 'DSR-FAKE-002'
WHERE id = 101
  AND tenant_id = 7
  AND deleted_at IS NULL;

-- Truy vấn phục vụ ứng dụng thường loại record không active.
SELECT id, tenant_id, email
FROM learner_account_demo
WHERE tenant_id = 7
  AND account_status = 'ACTIVE'
  AND deleted_at IS NULL;

-- Hard delete minh họa, chỉ thực hiện khi đã đánh giá
-- phạm vi, quan hệ và ngoại lệ giữ dữ liệu:
DELETE FROM learner_account_demo
WHERE id = 101
  AND tenant_id = 7
  AND deletion_request_id = 'DSR-FAKE-002';
~~~

**Quan trọng:** Những câu lệnh chỉ mô tả **thay đổi dữ liệu ở bảng demo**. Không tự chạy trên production, không giả định mọi DB hỗ trợ cú pháp hoặc xử lý vật lý giống nhau, và không coi kết quả một lệnh DELETE là bằng chứng mọi bản sao đã được sanitization.

### 10.3. Query mặc định có thể bị bỏ quên

Trong một ORM, nếu một số query có **global filter** còn query raw SQL, batch job hoặc công cụ BI không áp dụng, dữ liệu đã soft delete vẫn có thể được đọc. Cần kiểm thử mọi đường truy cập thực tế, nhất là **export hàng loạt và tác vụ chạy bằng service account**.

### 10.4. Khôi phục có kiểm soát

Nếu chức năng sản phẩm cho phép hoàn tác, quyền khôi phục nên:

- Có phạm vi và thời hạn rõ, hợp lệ theo mục đích và luật.
- Yêu cầu xác thực/thẩm quyền tương ứng.
- Không khôi phục dữ liệu của người khác.
- Ghi audit sự kiện khôi phục ở mức tối thiểu.
- Không dùng dữ liệu bị hạn chế cho marketing/AI trong thời gian chờ.
- Không tự cho phép restore sau khi quy trình xóa thuộc nghĩa vụ đã hoàn tất.

### 10.5. Soft delete có thể bị lỗi do unique constraint

Một tài khoản đã bị đánh dấu xóa nhưng email vẫn chiếm unique key có thể khiến người dùng không tạo tài khoản mới, hoặc nhóm kỹ thuật khôi phục bản cũ một cách không phù hợp. Có thể xem **partial unique index, surrogate ID, vòng đời định danh** tùy DB; tránh dùng một giải pháp tiện lợi để giữ email thật vô thời hạn.

### 10.6. Dữ liệu đang pending không phải dữ liệu dùng bình thường

Một bản ghi có **deleted_at** nhưng hệ thống analytics vẫn đưa vào xây hồ sơ là mâu thuẫn có thể xảy ra. Cần có cơ chế **suppression/processing restrictions** phù hợp cho các consumer, không tin rằng mọi team sẽ nhớ một cột cờ.

### 10.7. Tombstone phải tối thiểu và có vòng đời

Một tombstone chỉ cần **mã kỹ thuật, phiên bản và thời điểm/trạng thái cần thiết** cho đồng bộ; không nên mang email, số điện thoại hoặc toàn bộ lịch sử đã yêu cầu xóa. Vòng đời tombstone cần đủ ngăn replay theo thiết kế, nhưng không tự được giữ mãi nếu vẫn liên kết được cá nhân và không còn mục đích/căn cứ.

## 11. Xóa vật lý trong cơ sở dữ liệu quan hệ

### 11.1. Ràng buộc khóa ngoại

Một account có thể được tham chiếu bởi hóa đơn, lịch sử học, chứng chỉ, ticket và sự kiện. **ON DELETE CASCADE** có thể xóa quá rộng, còn **RESTRICT** có thể chặn yêu cầu xóa. Trước khi thiết kế schema, cần xác định:

- Dữ liệu nào thực sự thuộc người cần xử lý?
- Bản ghi nào có quyền của người khác?
- Chứng từ nào phải giữ có căn cứ?
- Có thể tách thông tin cá nhân không còn cần khỏi dữ liệu nghiệp vụ được phép giữ?
- Lệnh xóa có được thực thi và audit đúng thẩm quyền?

### 11.2. Không luôn xóa theo một khóa duy nhất

Một người có nhiều ID qua nhiều tenant, email cũ, tài khoản hợp nhất hoặc bản ghi từ nguồn gián tiếp. Phải đánh giá **identity resolution** theo mục đích và phạm vi; nhưng không mở quyền tìm kiếm toàn hệ thống cho mọi nhân viên.

### 11.3. Giao dịch và tính nhất quán

Trong một DB, có thể dùng transaction để phối hợp cập nhật trạng thái, xóa bảng liên quan và ghi **outbox event**. Nhưng transaction của DB A **không tự bao trùm** CRM cloud, email provider hoặc object store. Vì vậy cần điều phối bên ngoài với retry, audit và cách chấp nhận trạng thái tạm thời có kiểm soát.

### 11.4. MVCC, VACUUM và reclaim storage

Một số hệ quản trị dùng MVCC cần dọn phiên bản cũ bằng vacuum/compaction theo cơ chế engine. Không nên tự xóa file WAL hoặc thao tác page bên dưới để “xóa nhanh” vì có thể gây mất dữ liệu/không phục hồi được. Việc sanitization thiết bị là bài toán khác.

### 11.5. Xóa hàng loạt và hiệu năng

Purge hàng triệu row có thể gây khóa bảng, phình WAL, nghẽn replication và ảnh hưởng tính sẵn sàng. Các cách như **batch delete theo khóa**, partition lifecycle hoặc archival có điều kiện cần được thiết kế sao cho không làm trì hoãn nghĩa vụ không có căn cứ. Batch nên có **checkpoint, idempotency, giới hạn tải và giám sát**, không lấy downtime làm lý do giữ vô hạn.

### 11.6. Không ghi raw PII vào log của thao tác xóa

Một job có thể vô tình ghi câu lệnh chứa email, JSON payload hoặc nội dung ticket vào log để debug. Khi xóa dữ liệu, không nên tạo một bản sao mới trong audit. Ghi **request ID, resource type, số lượng, kết quả và lỗi đã giảm dữ liệu** theo phạm vi cần.

### 11.7. Quyền thực thi purge phải hạn chế

Một account ứng dụng thường không cần quyền DROP toàn bộ bảng. Có thể dùng service account dành riêng, quyền theo bảng/tenant, thao tác đã thẩm định và workflow phê duyệt. Không trao toàn bộ quyền production cho một script chỉ vì nó có tên **purge**.

## 12. Object storage, file và dữ liệu trên thiết bị

### 12.1. Xóa object không nhất thiết xóa mọi version

Trong object store bật versioning, một lệnh delete có thể tạo **delete marker** và che version hiện tại, còn version cũ vẫn lưu. Để xóa đúng phạm vi có thể cần xử lý từng version, lifecycle, replication và điều kiện bất biến theo dịch vụ. Phải đọc hành vi cụ thể của nhà cung cấp.

### 12.2. Retention lock và object bất biến

Một số hệ thống bảo vệ dữ liệu bằng retention lock hoặc write-once; thao tác xóa có thể bị chặn cho đến khi hết hạn hoặc có cơ chế pháp lý/kỹ thuật phù hợp. **Không phá khóa bất biến hoặc xóa trái quy định** chỉ để đóng ticket; cần dự kiến kiến trúc và thông tin minh bạch từ khi thiết kế, với cách xử lý yêu cầu quyền/ngoại lệ rõ.

### 12.3. File đính kèm, thumbnail và preview

Xóa ảnh gốc có thể bỏ quên:

- Thumbnail.
- Phiên bản nén/resize.
- OCR/text extraction.
- Search index và alt text.
- CDN cache.
- File tạm khi upload.
- Attachment copy trong ticket hoặc email.

Một hồ sơ có một file logic nhưng nhiều biến thể vật lý/đối tượng. Data lineage phải bao phủ những bản đó.

### 12.4. Thiết bị cá nhân và cache offline

Ứng dụng có thể lưu nội dung học, ảnh đại diện hoặc token trên điện thoại/laptop. Khi người dùng xóa tài khoản:

- Server có thể thu hồi token và ngừng đồng bộ.
- App có thể xóa local cache khi kết nối/lần mở tiếp theo theo thiết kế.
- Thiết bị offline có thể chưa nhận tín hiệu.
- Người dùng hoặc bên thứ ba có thể có bản sao đã tải.

Không hứa có khả năng **xóa từ xa tuyệt đối** mọi bản sao trên thiết bị ngoài quyền kiểm soát; cần xác định giới hạn và nghĩa vụ thực tế.

### 12.5. Thanh lý ổ cứng và phương tiện

Khi máy chủ, laptop hoặc ổ đĩa kết thúc vòng đời, cần phương pháp sanitization theo **độ nhạy cảm và loại phương tiện**. Hồ sơ có thể gồm:

- ID thiết bị, người sở hữu, loại phương tiện.
- Phương pháp được phê duyệt, khả năng phần cứng hỗ trợ.
- Người thực hiện, ngày và xác minh.
- Ngoại lệ, lỗi và xử lý lại/phá hủy.
- Bằng chứng vendor nếu thuê tiêu hủy.

Không để thông tin xác thực/PII thô trên phiếu xác nhận nếu không cần.

## 13. Backup và phục hồi: điểm dễ nhầm nhất

### 13.1. Backup được tạo để có thể khôi phục

Nếu backup có mục đích phục hồi sự cố, nó có thể giữ trạng thái lịch sử trong một khoảng thời gian theo chính sách. Một bản backup không chỉnh sửa được từng row như database hoạt động, nhưng điều đó không có nghĩa **mọi backup luôn được miễn mọi nghĩa vụ xóa hoặc lưu vô hạn**.

### 13.2. Mô hình xử lý vòng đời backup

Tùy luật và công nghệ, có thể cần kết hợp:

- Xóa ngay dữ liệu thuộc phạm vi ở nơi lưu hoạt động.
- Hạn chế chặt việc truy cập/sử dụng backup.
- Không dùng backup làm nguồn phân tích/marketing.
- Đặt thời hạn backup theo mục đích/điều kiện hợp lệ.
- Xóa backup theo lifecycle khi phù hợp.
- Có **restore guard**: sau khi phục hồi, áp lại các sự kiện xóa/đính chính/hạn chế còn hiệu lực trước khi dữ liệu được đưa vào dịch vụ.
- Kiểm thử khôi phục và reconcile.

**Không lấy một con số thời hạn backup giả định làm quy định chung**. Tổ chức phải chứng minh chính sách backup phù hợp và được vận hành.

### 13.3. Ví dụ restore làm dữ liệu quay lại

Ngày 1, người dùng thực hiện xóa; primary và warehouse đã xử lý. Ngày 2, đội vận hành phục hồi database từ snapshot ngày trước, khiến hồ sơ cũ xuất hiện trong môi trường restore. Nếu data service được đưa trở lại online mà không áp dụng **deletion ledger/suppression** hoặc kiểm tra, quyền của người dùng có thể bị ảnh hưởng.

### 13.4. Cách thiết kế restore guard

Một cách tiếp cận:

1. Chỉ khôi phục trong môi trường cô lập.
2. Xác định thời điểm snapshot và những yêu cầu xóa/sửa/hạn chế xảy ra sau đó.
3. Lấy **danh sách sự kiện có tính toàn vẹn và phạm vi phù hợp** từ nguồn quản trị riêng.
4. Áp lại thay đổi cho dữ liệu phải xử lý theo nghĩa vụ.
5. Kiểm tra không còn bản ghi cần xóa trong active dataset của môi trường phục hồi.
6. Kiểm tra consumer không backfill dữ liệu cũ.
7. Chỉ mở dịch vụ theo quy trình sau xác minh.

Nguồn quản trị sự kiện xóa cũng có thể liên quan dữ liệu cá nhân; cần **minimization, quyền và retention**, không tạo một kho ID vĩnh viễn không có căn cứ.

### 13.5. Immutable backup và ngoại lệ

Nếu hệ thống backup có tính bất biến vì yêu cầu an toàn/pháp lý, cần xem cách đáp ứng nghĩa vụ hiện hành, hạn chế truy cập, phục hồi, vòng đời và thông tin tới cá nhân. Không tự dùng một lập luận chung “immutable nên không thể làm gì” hoặc “phải phá bất biến ngay” cho mọi trường hợp.

### 13.6. Crypto-erasure backup

Nếu từng phạm vi dữ liệu được mã hóa bằng khóa riêng và mọi bản sao khóa được quản lý đúng, có thể cân nhắc crypto-erasure trong kiến trúc được đánh giá. Nhưng nếu khóa dùng chung cho nhiều người, hủy khóa có thể làm mất dữ liệu của người khác; nếu backup chứa plaintext thì hủy một khóa không đủ.

### 13.7. Bằng chứng backup nên cụ thể

Một hồ sơ có thể nêu:

- Các hệ thống backup thuộc phạm vi.
- Chính sách retention và kết quả thi hành.
- Phạm vi xử lý khi có yêu cầu xóa.
- Kiểm chứng restore guard với dữ liệu giả.
- Giới hạn và ngoại lệ đã được chuyên môn phê duyệt.

Không chỉ viết “đã xóa mọi backup” khi chưa thể xác minh.

## 14. Event, CDC, hàng đợi và dữ liệu tái sinh

### 14.1. Xóa ở nguồn nhưng consumer chưa biết

Hệ thống analytics có thể lấy sự kiện qua CDC. Nếu consumer chỉ xử lý **INSERT/UPDATE** mà bỏ **DELETE**, database gốc đã xóa nhưng warehouse vẫn giữ dữ liệu cũ. Cần có **deletion event/tombstone** và điều kiện thực thi ở consumer.

### 14.2. Hàng đợi và retry

Một event gửi email tạo trước thời điểm ngừng mục đích có thể nằm trong queue. Sau khi người dùng rút lại lựa chọn hoặc dữ liệu bị xóa thuộc phạm vi, job cũ vẫn gửi email nếu không **kiểm tra trạng thái trước khi thực thi và có cơ chế suppress/cancel** phù hợp.

### 14.3. Event bị xử lý sai thứ tự

Giả sử:

1. **Upsert user v8** được gửi nhưng bị chậm.
2. **Delete user v9** đến consumer và được xử lý.
3. **Upsert v8** đến sau, ghi lại hồ sơ.

Nếu consumer chỉ dùng thời điểm đến, dữ liệu sẽ **tái xuất hiện**. Cần version/generation hoặc mô hình thứ tự nhất quán phù hợp với kiến trúc, và kiểm tra các message cũ theo trạng thái đã xóa.

### 14.4. Tombstone và thời hạn giữ

Một tombstone có thể chứa **resource reference, generation và deletion version** để chặn upsert cũ. Nhưng nếu resource reference có thể xác định cá nhân, tombstone vẫn có thể là dữ liệu cá nhân. Cần đánh giá mục đích, độ dài giữ, quyền và cách xóa tombstone sau khi không còn cần.

### 14.5. Idempotency

Một lệnh xóa có thể được retry nhiều lần. Thao tác nên đưa đến **cùng trạng thái mong muốn** khi lặp lại, thay vì tạo lỗi hoặc tái tạo đối tượng. Ví dụ:

- Đối tượng đã xóa → trả trạng thái phù hợp, không tạo bản ghi mới.
- Vendor trả timeout → tra cứu trạng thái theo request ID trước khi gửi lại.
- Consumer nhận cùng tombstone hai lần → không làm thay đổi sai dữ liệu khác.

### 14.6. Dead-letter queue

Một sự kiện delete bị lỗi có thể rơi vào DLQ và không bao giờ được xử lý. Không đủ chỉ ghi “đã publish event”. Cần giám sát, retry có giới hạn, owner xử lý lỗi và **reconciliation định kỳ**.

### 14.7. Event sourcing

Trong kiến trúc lưu mọi sự kiện bất biến, trạng thái hiện tại có thể không còn dữ liệu nhưng event lịch sử vẫn chứa PII. Thiết kế phải xem **tối thiểu hóa payload từ đầu, tách dữ liệu cá nhân khỏi event lâu dài, khóa mã hóa, retention và các phương pháp xử lý hợp lệ**. Không tự tuyên bố event sourcing luôn miễn quyền xóa.

### 14.8. Job ETL/backfill và kho dữ liệu

Một job data pipeline có thể đọc snapshot cũ và ghi lại hàng vào warehouse sau khi đã purge. Cần áp dụng **deletion suppression/state** tại đường import, reconcile giữa nguồn và đích, và định nghĩa dữ liệu đã được ẩn danh thực chất nếu muốn giữ báo cáo tổng hợp.

### 14.9. Xóa có thể cần đi kèm “ngừng tái tạo”

Nếu chỉ purge nhưng không sửa nguồn tái sinh, hệ thống sẽ xóa rồi tạo lại vô hạn. Do đó tiêu chí hoàn tất phải có hai câu:

1. **Dữ liệu thuộc phạm vi đã được xử lý tại các nơi được xác định chưa?**
2. **Có cơ chế thực tế ngăn dữ liệu không được phép quay trở lại không?**

## 15. Vendor, processor và chia sẻ dữ liệu

### 15.1. Hệ thống của tổ chức không phải điểm kết thúc

Một tài khoản có thể liên quan:

- Nhà cung cấp CRM và đội hỗ trợ từ xa.
- Email/SMS/push provider.
- Cloud hosting, object storage, backup.
- Bên cấp chứng nhận.
- Công cụ analytics/advertising.
- AI provider và hệ thống logging.
- Nhà xử lý phụ của từng vendor.

Khi có yêu cầu xóa thuộc phạm vi, phải biết **ai đã nhận dữ liệu, vai trò gì, mục đích nào, nơi lưu và cơ chế phối hợp**, không tự giả định mọi bên đều là processor hoặc có cùng nghĩa vụ.

### 15.2. Xác định đúng quan hệ pháp lý

Trong các khuôn khổ sử dụng thuật ngữ controller/processor, processor có thể xử lý theo chỉ dẫn trong phạm vi hợp đồng, còn controller độc lập có thể có trách nhiệm riêng. Yêu cầu xóa/chỉnh sửa và bằng chứng hoàn tất phải được thiết kế **theo bản chất hoạt động và luật áp dụng**.

Không tự hứa một tổ chức có quyền xóa mọi dữ liệu của một controller độc lập chỉ vì từng chia sẻ dữ liệu. Đồng thời không được dùng sự độc lập của bên nhận làm lý do bỏ việc đánh giá trách nhiệm và phối hợp khi luật/hợp đồng yêu cầu.

### 15.3. Gửi yêu cầu chưa phải xác nhận đã xóa

Có thể phân biệt các trạng thái:

| Trạng thái tại vendor | Ý nghĩa | Có thể kết luận gì? |
| --- | --- | --- |
| **REQUEST_CREATED** | Tổ chức tạo yêu cầu | Chưa chắc vendor đã nhận |
| **RECEIVED** | Vendor xác nhận nhận | Chưa chắc đã xử lý |
| **ACCEPTED_IN_SCOPE** | Vendor đánh giá và nhận phạm vi | Chưa chắc đã hoàn tất |
| **PROCESSING** | Các nguồn đang xử lý | Chưa đủ kết luận cuối |
| **COMPLETED_SCOPED** | Vendor xác nhận phạm vi cụ thể đã xử lý | Cần xem các bản sao và ngoại lệ |
| **EXCEPTION_RECORDED** | Có phần giữ theo lý do được đánh giá | Phải xem điều kiện/giới hạn |
| **VERIFIED** | Bằng chứng đủ cho mục tiêu đã đặt | Kết luận trong đúng phạm vi, không mở rộng |

### 15.4. Xóa tại nhà xử lý phụ

Một processor có thể dùng subprocessor cho log, lưu trữ hoặc AI. Tùy luật/hợp đồng, cần cơ chế chuyển tiếp chỉ dẫn, phối hợp và đối soát. Không mặc định yêu cầu trực tiếp tới mọi subprocessor nếu tổ chức không có quan hệ/ quyền; nhưng cần xác định **bằng chứng và giới hạn trách nhiệm**.

### 15.5. Hợp đồng cần hỗ trợ xóa

Trước khi đưa dữ liệu vào vendor, nên xem:

- Khả năng export/return và delete khi kết thúc.
- Điều kiện/đầu mối xử lý yêu cầu quyền.
- Dữ liệu nào được dùng tiếp cho mục đích riêng, nếu có.
- Retention của bản ghi chính, log, backup và subprocessor.
- Kênh xác nhận kết quả, bằng chứng và ngoại lệ.
- Khi xảy ra sự cố, ai phải báo, xử lý và phối hợp.
- Điều kiện kiểm tra/audit theo luật/hợp đồng.

**Một NDA không thay thiết kế xóa**, cũng như chữ “delete” trong điều khoản không tự chứng minh endpoint xóa hoạt động.

### 15.6. Khi vendor không có API xóa

Có thể cần quy trình thủ công đã kiểm soát và bằng chứng phù hợp; nếu năng lực không đáp ứng nghĩa vụ quan trọng, tổ chức phải xem **giảm dữ liệu gửi, thay tính năng/vendor hoặc không đưa dữ liệu thật vào dịch vụ đó**. Không tự chấp nhận vendor giữ vô hạn vì “SaaS không hỗ trợ”.

## 16. Quyền của chủ thể dữ liệu và sự minh bạch khi xóa

### 16.1. Một yêu cầu cần được phân loại trước khi thực hiện

Không phải mọi câu “tôi muốn xóa” có cùng phạm vi:

- Xóa một tệp người dùng tải lên.
- Xóa một bài đăng công khai.
- Đóng tài khoản.
- Xóa dữ liệu cá nhân theo quyền được luật áp dụng công nhận.
- Ngừng một mục đích marketing.
- Rút lại sự đồng ý theo điều kiện.
- Hạn chế xử lý khi có tranh chấp.
- Đính chính dữ liệu sai.

Support cần ghi nhận **ý định của cá nhân**, xác minh thẩm quyền phù hợp và chuyển đánh giá để xác định hành động. Không tự coi mọi yêu cầu là xóa toàn bộ hệ thống hoặc chỉ khóa tài khoản.

### 16.2. Xác minh tránh xóa nhầm

Một yêu cầu xóa toàn bộ tài khoản có thể khó đảo ngược. Cần xác minh danh tính và quyền yêu cầu tương xứng, nhưng **không thu thêm giấy tờ hoặc dữ liệu nhạy cảm nếu có thể dùng phương thức ít xâm lấn hơn**. Kênh xác thực phải được bảo vệ và dữ liệu xác minh cũng có vòng đời.

### 16.3. Khi quyền xóa không tuyệt đối

Một số luật/hoạt động có ngoại lệ hoặc nghĩa vụ giữ nhất định, ví dụ chứng từ, tranh chấp, nghĩa vụ khác hoặc bảo vệ quyền của người liên quan. Phải xác định **căn cứ, phạm vi, thời hạn và hạn chế mục đích**, chứ không dùng từ “pháp lý” như lý do giữ mọi dữ liệu vô thời hạn.

### 16.4. Thời hạn phải lấy từ luật và quy trình áp dụng

Không có một số ngày chung đúng cho mọi loại yêu cầu và hệ thống pháp luật. Khi phản hồi:

1. Xác định ngày tiếp nhận hợp lệ.
2. Kiểm tra nghĩa vụ về thời hạn xử lý và thông báo.
3. Xem có cần thêm thông tin từ cá nhân không.
4. Xem ngoại lệ hoặc điều kiện gia hạn nếu luật cho phép.
5. Ghi trạng thái và đối soát vendor.
6. Trả lời đúng những việc đã thực hiện, phần chưa hoàn tất hoặc lý do pháp lý.

### 16.5. Không dùng soft delete làm lời hứa “đã xóa”

Nếu hồ sơ chỉ bị đánh dấu và vẫn có thể khôi phục bởi Support, phải cẩn trọng khi nói **“dữ liệu đã bị xóa vĩnh viễn”**. Thông báo cần phản ánh ngữ nghĩa thực tế và yêu cầu luật, giải thích thời gian chuyển tiếp hoặc phần giữ lại khi phù hợp.

### 16.6. Quyền của người khác

Một lịch sử chat có hai người, một hóa đơn có thông tin người nhận, hoặc một khóa học có điểm số được ghi theo nhiều chủ thể. Cần xem ảnh hưởng của xóa tới **dữ liệu và quyền của người khác**; trong một số trường hợp có thể xóa/ẩn thông tin cá nhân của A mà vẫn giữ một phần chứng cứ nghiệp vụ cần thiết.

### 16.7. Cách trả lời khi chưa xác minh hết

Một phản hồi có trách nhiệm có thể nói:

> “Chúng tôi đã hoàn tất việc vô hiệu hóa tài khoản và xóa những dữ liệu thuộc phạm vi yêu cầu khỏi các hệ thống hoạt động được liệt kê trong hồ sơ. Một số bản sao dự phòng hoặc dữ liệu phải giữ theo nghĩa vụ cụ thể được quản lý theo quy trình có giới hạn; chúng tôi sẽ cung cấp thông tin về phạm vi và trạng thái theo quyền áp dụng. Chúng tôi chưa xác nhận rằng mọi bản sao bên ngoài đã bị hủy vật lý.”

Chỉ dùng mẫu khi **thực sự có bằng chứng về các hệ thống đã xóa và cơ sở phần giữ**. Không suy một quyền phản hồi chung áp dụng mọi pháp luật.

### 16.8. Tránh thông báo gây sợ hãi hoặc đánh tráo

Không ép người dùng từ bỏ mọi quyền khác chỉ để xóa tài khoản. Không dùng câu “bạn không thể hoàn tác nên chúng tôi được giữ mọi dữ liệu”. Nếu cần cảnh báo mất quyền truy cập hoặc chức năng, phải **giải thích trung thực hậu quả của thao tác**, tách khỏi nghĩa vụ xử lý dữ liệu cá nhân.

## 17. Retention, legal hold và các ngoại lệ giữ dữ liệu

### 17.1. Quy định lưu không phải điều kiện giữ vô hạn

Mỗi loại dữ liệu cần có:

- Mục đích giữ.
- Căn cứ/điều kiện xử lý.
- Ngày hoặc tiêu chí kết thúc.
- Owner xem xét và cập nhật.
- Nhóm người có quyền đọc.
- Quy tắc dùng tiếp/cấm dùng cho mục đích khác.
- Hành động khi hết điều kiện giữ.

### 17.2. Legal hold có phạm vi

Trong trường hợp tranh chấp, yêu cầu bảo toàn hoặc nghĩa vụ pháp lý, tổ chức có thể cần **tạm giữ** một số dữ liệu theo thẩm quyền. Nhưng legal hold phải có:

1. Mã quyết định và căn cứ hợp lệ.
2. Đối tượng/loại dữ liệu cần giữ.
3. Người duyệt theo quy trình.
4. Hạn chế truy cập và mục đích.
5. Điều kiện rà soát/kết thúc.
6. Trách nhiệm ngừng hold và tiếp tục xử lý xóa khi hết căn cứ.

**Không phải dữ liệu nào thuộc một tài khoản có hold cũng tự phải giữ toàn bộ**.

### 17.3. Chứng từ và hồ sơ phụ

Ví dụ hóa đơn có thể có yêu cầu lưu riêng trong luật/hoạt động, trong khi lịch sử quảng cáo hoặc hành vi click không cần cho nghĩa vụ đó. Kiến trúc nên **tách dòng chứng từ** khỏi hồ sơ có thể xóa và giảm các trường nhận diện không cần.

### 17.4. Phòng chống gian lận và bảo mật

Một số hệ thống có thể cần giữ thông tin tối thiểu để bảo vệ dịch vụ, phát hiện lạm dụng hoặc đáp ứng nghĩa vụ. Không tự suy “an ninh” cho phép giữ toàn bộ nội dung riêng tư hay thiết bị ID vĩnh viễn. Cần **tính cần thiết, giới hạn dữ liệu, thời hạn, quyền và đánh giá theo luật**.

### 17.5. Legal hold không nhất thiết làm người dùng tiếp tục thấy hồ sơ

Hệ thống có thể hạn chế hiển thị và xử lý phần cần lưu trong khu vực có quyền riêng, nhưng phải quản trị chính xác ý nghĩa của trạng thái đó. Không gọi toàn bộ hồ sơ “đã xóa” nếu còn nội dung cá nhân được giữ; giải thích phạm vi theo nghĩa vụ.

### 17.6. Hai dòng công việc song song

Một yêu cầu xóa có thể tách:

- **Phần A:** Dữ liệu không còn căn cứ/đã đủ điều kiện xóa → triển khai xóa.
- **Phần B:** Dữ liệu có nghĩa vụ/ngoại lệ giữ hợp lệ → phân vùng, hạn chế, ghi căn cứ và lịch xem lại.

Cách tách giúp tránh tình trạng chỉ vì còn một phần phải lưu mà **không xóa bất kỳ dữ liệu nào khác**.

## 18. Điều phối quy trình xóa đa hệ thống

### 18.1. Các bước quản trị

1. Tiếp nhận yêu cầu hoặc trigger hết hạn retention.
2. Xác minh nguồn/trách nhiệm/phạm vi và pháp lý nếu cần.
3. Xác định danh sách hệ thống và bên nhận.
4. Chặn sử dụng/khởi tạo mới ngoài phạm vi khi thích hợp.
5. Ghi yêu cầu với **mã idempotent**.
6. Thực hiện xóa tại hệ thống nguồn và tạo sự kiện cho consumer.
7. Xử lý search, cache, warehouse, object, logs, vendor.
8. Xem backup/restore, legal hold và ngoại lệ.
9. Reconcile kết quả; retry những lỗi có thể khôi phục.
10. Đối chiếu bằng chứng và phản hồi theo phạm vi.
11. Theo dõi sau đóng để phát hiện tái tạo.

### 18.2. Sơ đồ điều phối

~~~mermaid
flowchart TD
    A[Yêu cầu xóa hoặc hết hạn lưu] --> B[Xác minh thẩm quyền và loại dữ liệu]
    B --> C[Đánh giá điều kiện, ngoại lệ và quyền người khác]
    C --> D[Đặt phạm vi, owner và hạn pháp lý liên quan]
    D --> E[Hạn chế dùng / ngừng luồng không còn phép]
    E --> F[Đánh dấu điều phối hoặc hard delete theo thiết kế]
    F --> G[Phát sự kiện xóa có version]
    G --> H[Cache / Index / Warehouse / Object store]
    G --> I[Event bus / Queue / DLQ]
    G --> J[Vendor và subprocessor theo trách nhiệm]
    G --> K[Backup / Restore guard / Retention]
    H --> L[Thu kết quả và reconciliation]
    I --> L
    J --> L
    K --> L
    L --> M{Đủ chứng cứ cho phạm vi nghĩa vụ?}
    M -- Chưa --> N[Retry / điều tra / escalations]
    N --> L
    M -- Có --> O[Đóng có điều kiện và phản hồi]
    O --> P[Giám sát không tái tạo]
~~~

Sơ đồ không buộc mọi trường hợp đi qua **soft delete**, không nói mọi backup có thể xóa ngay, và không thay quyết định pháp lý. Nó nhấn mạnh **việc thu kết quả và đối soát nhiều đích**, thay vì xem một thao tác tại nguồn là đủ.

### 18.3. Vì sao cần deletion coordinator?

Một coordinator hoặc workflow có thể theo dõi:

- Mã yêu cầu.
- Nhóm dữ liệu và hệ thống đích.
- Trạng thái xử lý từng đích.
- Lỗi/retry và thời hạn.
- Ngoại lệ giữ được thẩm định.
- Người chịu trách nhiệm.
- Kết quả kiểm chứng và phần chưa biết.

Nó **không nhất thiết chứa dữ liệu cá nhân gốc**. Nếu có reference liên kết cá nhân, vẫn phải bảo vệ như thông tin có thể mang tính cá nhân.

### 18.4. Không dùng transaction toàn cục giả

Trong hệ thống nhiều vendor, không có transaction ACID bao trùm tất cả. Cần thiết kế **eventual consistency có kiểm soát, idempotency, retry, dead-letter handling và trạng thái từng đích**. Không giả định lời gọi API thành công đồng nghĩa vendor thực hiện xóa tức thì trên mọi bản sao.

### 18.5. Xử lý lỗi một phần

Nếu primary xóa thành công nhưng warehouse thất bại:

- Không khôi phục hồ sơ ở primary chỉ để làm mọi hệ thống “đồng bộ”.
- Giữ trạng thái hạn chế/đã xóa tại nguồn.
- Ghi finding cho warehouse, owner và đường sửa.
- Chặn báo cáo hoặc dùng dữ liệu thuộc phạm vi sai khi cần.
- Retry/idempotent và xác minh.
- Phản hồi không vượt kết quả đã đạt.

### 18.6. Hạn pháp lý và thiết kế bất đồng bộ

Quy trình có thể chạy nhiều bước, nhưng **không được mặc định hiệu quả cuối cùng sau bất kỳ thời gian nào cũng hợp lệ**. Tổ chức phải thiết kế để đáp ứng các hạn pháp lý/hợp đồng áp dụng, đồng thời giao tiếp minh bạch khi có giới hạn hoặc ngoại lệ.

## 19. Privacy by Design cho khả năng xóa

### 19.1. Thiết kế xóa từ lúc thu dữ liệu

Đừng đợi có yêu cầu đầu tiên mới hỏi: “Dữ liệu này đang ở đâu?”. Khi thiết kế tính năng cần ghi:

- Mục đích thu và hạn lưu.
- Kho/consumer sẽ nhận dữ liệu.
- ID cho phép định vị mà không mở rộng nhận diện quá mức.
- Cách chặn dùng ngoài phạm vi và dừng đồng bộ.
- Xóa/đính chính trong nguồn và bản sao.
- Vendor/subprocessor và trách nhiệm.
- Backup/restore và vòng đời phương tiện.
- Những trường có nghĩa vụ lưu riêng.

### 19.2. Tránh thu thừa để dễ xóa hơn

Một ứng dụng chỉ cần trạng thái hoàn thành khóa có thể không cần lưu vị trí GPS chính xác. Nếu không thu, không sao chép, không gửi vendor, tổ chức sẽ giảm gánh nặng xóa. **Data minimization là cách giảm rủi ro xóa thất bại ngay từ đầu**.

### 19.3. Tách PII khỏi dữ liệu nghiệp vụ lâu dài

Nếu chứng từ cần giữ, có thể thiết kế schema để loại các thuộc tính cá nhân không cần mà vẫn bảo toàn số liệu bắt buộc. Cần xem **khả năng liên kết còn lại**; không mặc định mã bút danh khiến chứng từ vô danh.

### 19.4. Data contract có điều kiện xóa

Một event gửi ra vendor không nên mang mọi trường người dùng. Data contract cần mô tả:

- Mục đích và phạm vi.
- Schema/trường và định danh tương ứng.
- Cơ chế sửa/xóa hoặc ngừng đồng bộ.
- Retention và các consumer.
- Version và khả năng xử lý tombstone.
- Cách test thay đổi schema.

### 19.5. Mặc định không giữ vô hạn

Tạo TTL/lifecycle và kiểm tra theo mục đích ngay khi thiết kế cache, logs, queue, artifact, snapshot hoặc trial dataset. **Không đặt TTL chung tùy ý** cho mọi dữ liệu, mà quản lý theo điều kiện và luật.

### 19.6. Xóa không được gây rò rỉ mới

Một nhân viên đi tìm dữ liệu để xóa có thể export toàn bộ bảng vào máy cá nhân, khiến công việc khắc phục tạo thêm bản sao. Thiết kế nên cho phép **truy vấn được phân quyền, thao tác tại nguồn và bằng chứng đã giảm dữ liệu**.

### 19.7. Thử nghiệm xóa là một tiêu chí phát hành

Trước khi bật tính năng thu dữ liệu mới, đặt câu hỏi:

> “Nếu người dùng hoặc quy tắc retention yêu cầu xử lý bản ghi này vào ngày mai, chúng ta xác định được mọi nơi, xóa/hạn chế đúng quyền và chứng minh kết quả như thế nào?”

Nếu câu trả lời chỉ là “chạy DELETE trong bảng chính”, thiết kế cần hoàn thiện trước khi thu và chia sẻ thêm dữ liệu.

## 20. Kiểm soát truy cập trong giai đoạn xóa

### 20.1. Quyền xem khác quyền xóa

Một nhân viên Support có thể nhận yêu cầu và xem trạng thái mà không có quyền xóa hàng loạt production. Một service purge có thể có quyền hạn chế theo namespace/table, với thao tác được ủy quyền, nhưng không cần quyền đọc tất cả nội dung hồ sơ.

### 20.2. Break-glass và xóa khẩn

Trong sự cố, có thể cần xử lý nhanh một tập dữ liệu lộ ra ngoài. Quyền khẩn nên có:

- Mục đích và người phê duyệt phù hợp.
- Hạn và scope.
- Audit thao tác không chứa payload thừa.
- Đường review sau sự kiện.
- Cơ chế bảo toàn chứng cứ khi có nghĩa vụ điều tra.

Không dùng quyền “khẩn” để xóa chứng cứ trái thẩm quyền hoặc bỏ qua các nghĩa vụ bảo toàn.

### 20.3. Xác thực người yêu cầu và các tác vụ nhạy cảm

Với yêu cầu xóa không thể đảo ngược, có thể cần kiểm tra danh tính và hành vi bất thường. Tránh **thu thập giấy tờ tùy thân thừa** chỉ vì dễ triển khai; nếu thu bằng chứng xác minh, phải có mục đích, quyền và hạn lưu riêng.

### 20.4. Phân quyền theo tenant và resource

Một request của tenant A không được xóa dữ liệu tenant B dù ID giống nhau. Kiểm tra **object-level/tenant-level authorization tại backend**, không dựa vào frontend hoặc chuỗi ID trong URL.

### 20.5. Chống xóa nhầm hàng loạt

Kiểm soát có thể gồm:

- Scope rõ, dry-run với metadata/số lượng.
- Giới hạn số bản ghi/tốc độ.
- Phê duyệt độc lập cho tác vụ nguy cơ cao.
- Transaction/checkpoint phù hợp.
- Xác minh đối tượng bị tác động.
- Giám sát sự sai lệch lớn so với dự kiến.

Không sử dụng chức năng dry-run để dump toàn bộ dữ liệu cần xóa vào log.

### 20.6. Tách quyền restore khỏi quyền delete

Người thực hiện hard delete có thể không được tự ý restore dữ liệu, và ngược lại. Cơ chế restore cần đối soát sự kiện xóa để không tái tạo dữ liệu trái phạm vi.

## 21. YAML minh họa: hồ sơ một yêu cầu xóa có phạm vi

Mẫu này chỉ dùng **mã giả và thông tin quản trị**, không chứa tên, email hoặc hồ sơ cá nhân. Nó thể hiện cách phân biệt **yêu cầu, quyết định pháp lý, kết quả kỹ thuật và bằng chứng**. Các trường pending chưa phải chấp thuận.

~~~yaml
deletion_case_id: "DSR-FAKE-002"
module: "SECURITY_DATA_PROTECTION_PRIVACY"
chapter: "Xóa và hủy dữ liệu"
topic: "Xóa logic và xóa vật lý"
source:
  channel: "privacy_request_portal"
  verified_requester: "pending_identity_verification"
  authority: "pending"
  request_type: "personal_data_erasure"
  request_received_at: "example-not-a-real-timestamp"
subject:
  internal_reference: "FAKE-SUBJECT-101"
  tenant_reference: "FAKE-TENANT-7"
  affected_data_categories:
    - "account_profile"
    - "learning_progress"
    - "support_ticket"
    - "analytics_events"
decision:
  applicable_law_review: "pending"
  verified_scope: "pending"
  verified_legal_conditions: "pending"
  legal_holds: []
  retained_exceptions: []
  retention_and_deadline_review: "pending"
  authorized_decision_reference: null
protection:
  restrict_processing_when_applicable: true
  revoke_active_sessions_when_appropriate: true
  prevent_new_exports_where_required: true
  log_raw_personal_data: false
execution:
  idempotency_reference: "ERASURE-JOB-FAKE-002"
  generation: 12
  versioned_tombstone: "pending"
  active_sources:
    - system: "account-db"
      method: "hard_delete_after_scope_review"
      state: "NOT_STARTED"
      evidence_reference: null
    - system: "learning-db"
      method: "purge_or_restrict_by_decision"
      state: "NOT_STARTED"
      evidence_reference: null
  derived_and_copies:
    - system: "search-index"
      state: "NOT_STARTED"
    - system: "redis-cache"
      state: "NOT_STARTED"
    - system: "warehouse"
      state: "NOT_STARTED"
    - system: "object-store-attachments"
      state: "NOT_STARTED"
    - system: "cdc-and-queues"
      state: "NOT_STARTED"
    - system: "support-crm-vendor"
      state: "NOT_STARTED"
  backup:
    sources: ["primary-backup-demo"]
    policy_and_legal_review: "pending"
    restore_guard: "requires_test"
    next_lifecycle_action: "pending"
    status: "PENDING_ASSESSMENT"
  physical_media:
    action_required_for_this_case: "pending_architecture_assessment"
    method_reference: null
    verification_reference: null
verification:
  checklist_version: "demo-v1"
  active_data_query_check: "pending"
  queue_replay_check: "pending"
  vendor_completion_check: "pending"
  backup_restore_guard_check: "pending"
  findings: []
  confidence_and_limitations: "pending"
communication:
  owner: "privacy-response-owner"
  response_status: "draft_not_sent"
  confirmed_scope: []
  pending_sources: []
  exception_explanation: "pending_if_applicable"
governance:
  product_owner: "learning-product-owner"
  technical_owner: "deletion-workflow-owner"
  privacy_legal_reviewer: "designated-privacy-role"
  vendor_owner: "vendor-management-role"
  decision_source: "trusted_approval_workflow_only"
  audit_retention_policy: "pending"
  incident_escalation: "approved_channel"
status: "PENDING_REVIEW_NOT_COMPLETE"
~~~

### 21.1. Hồ sơ xóa không được chứa dữ liệu cần xóa

Một ví dụ thiết kế kém là copy toàn bộ user JSON vào **deletion_case.payload** để “lưu chứng cứ”. Như vậy việc xóa tạo thêm một kho PII mới khó xử lý. Hồ sơ nên dùng **reference tối thiểu, loại dữ liệu, kết quả có phạm vi và nguồn bằng chứng**. Nếu reference vẫn nhận diện được người, phải bảo vệ như dữ liệu có khả năng liên kết.

### 21.2. Đừng cho phép tự sửa trạng thái “COMPLETE”

Trạng thái nên được cập nhật từ workflow tin cậy, có phân quyền, lịch sử và kết quả từng hệ thống. Một người gửi request không thể tự điền **status: COMPLETE** rồi dùng đó làm bằng chứng quyền đã được thực hiện.

### 21.3. Một mục giữ lại cần có đối tượng và căn cứ

Trong **retained_exceptions**, nếu phát sinh ngoại lệ hợp lệ, cần ghi phạm vi dữ liệu, mục đích/căn cứ, quyền đọc, điều kiện hết hạn và người duyệt. Không chỉ ghi **legal_hold: true** trên toàn bộ account mà không có chi tiết.

### 21.4. Không nhầm mẫu YAML với quy tắc retention thật

Mẫu để trống các thời hạn vì luật, mục đích và kiến trúc chưa được thẩm định. Không tự tạo một mốc **7/30/90 ngày** rồi cho rằng là hạn luật định, hoặc áp dụng một giới hạn duy nhất cho mọi bản sao.

## 22. TypeScript minh họa: trạng thái xóa và tính idempotent

Đoạn mã bên dưới dùng **dữ liệu giả và các hàm thuần**, không thực thi xóa database thật. Mục tiêu: cho thấy **một thao tác xóa phải có phạm vi được phê duyệt, theo dõi từng hệ thống và không báo hoàn tất khi còn nguồn chưa kiểm**.

~~~ts
type DataTarget =
  | "account-db"
  | "learning-db"
  | "search-index"
  | "warehouse"
  | "cache"
  | "support-vendor"
  | "backup-review";

type TargetState =
  | "NOT_STARTED"
  | "IN_PROGRESS"
  | "VERIFIED"
  | "EXCEPTION_APPROVED"
  | "FAILED"
  | "EVIDENCE_PENDING";

type TargetResult = {
  target: DataTarget;
  state: TargetState;
  evidenceReference?: string;
  approvedExceptionReference?: string;
};

type DeletionCase = {
  caseReference: string;
  scopeReference: string;
  generation: number;
  authorizedByTrustedWorkflow: boolean;
  results: TargetResult[];
};

type CompletionDecision = {
  completed: boolean;
  outstanding: DataTarget[];
  reasons: string[];
};

const requiredTargets: readonly DataTarget[] = [
  "account-db",
  "learning-db",
  "search-index",
  "warehouse",
  "cache",
  "support-vendor",
  "backup-review"
];

function assessDeletionCompletion(
  deletion: DeletionCase
): CompletionDecision {
  const reasons: string[] = [];
  const outstanding: DataTarget[] = [];

  if (!deletion.authorizedByTrustedWorkflow ||
      !deletion.scopeReference ||
      deletion.generation <= 0) {
    reasons.push("Chưa có phạm vi/quyết định đáng tin cậy");
  }

  for (const target of requiredTargets) {
    const result = deletion.results.find(item => item.target === target);
    if (!result) {
      outstanding.push(target);
      reasons.push("Thiếu kết quả cho " + target);
      continue;
    }

    const verified =
      result.state === "VERIFIED" &&
      Boolean(result.evidenceReference);
    const approvedException =
      result.state === "EXCEPTION_APPROVED" &&
      Boolean(result.approvedExceptionReference);

    if (!verified && !approvedException) {
      outstanding.push(target);
      reasons.push("Chưa đối soát " + target);
    }
  }

  return {
    completed: reasons.length === 0,
    outstanding,
    reasons
  };
}

function acceptDeletionVersion(
  storedGeneration: number | null,
  incomingGeneration: number
): boolean {
  // Bỏ sự kiện cũ hơn hoặc trùng đã xử lý.
  return storedGeneration === null ||
    incomingGeneration > storedGeneration;
}

const demo: DeletionCase = {
  caseReference: "DSR-FAKE-002",
  scopeReference: "SCOPE-FAKE-002",
  generation: 12,
  authorizedByTrustedWorkflow: true,
  results: [
    { target: "account-db", state: "VERIFIED",
      evidenceReference: "EV-A" },
    { target: "learning-db", state: "VERIFIED",
      evidenceReference: "EV-B" },
    { target: "search-index", state: "VERIFIED",
      evidenceReference: "EV-C" },
    { target: "warehouse", state: "VERIFIED",
      evidenceReference: "EV-D" },
    { target: "cache", state: "VERIFIED",
      evidenceReference: "EV-E" },
    { target: "support-vendor", state: "EVIDENCE_PENDING" },
    { target: "backup-review", state: "VERIFIED",
      evidenceReference: "EV-G" }
  ]
};

const outcome = assessDeletionCompletion(demo);
// outcome.completed === false do vendor chưa có bằng chứng.
// Không được báo "mọi bản sao đã xóa" từ trường hợp này.
void outcome;
~~~

### 22.1. Đúng trạng thái không đồng nghĩa đáp ứng luật

Hàm chỉ xem metadata. Nó **không đánh giá liệu ngoại lệ đã được phê duyệt đúng pháp luật, liệu nguồn hệ thống có đủ, hoặc evidence có phản ánh kết quả thật không**. Một mã **EV-A** có thể trỏ tới một tệp sai scope; người có thẩm quyền và kiểm soát kỹ thuật phải xác minh.

### 22.2. Danh mục mục tiêu cần được sinh từ data map thật

Trong demo, **requiredTargets** cố định. Hệ thống sản xuất cần danh mục đích theo **loại dữ liệu, người, tenant, purpose, lineage và vendor**. Nếu hardcode 7 mục nhưng một SDK mới được thêm, workflow có thể báo hoàn tất sai vì không biết bên nhận thứ tám.

### 22.3. Idempotency và version có giới hạn

Hàm **acceptDeletionVersion** chỉ diễn giải thứ tự số đơn giản; hệ thống thật phải xem nguồn tạo version đáng tin, xử lý sự kiện trùng, xung đột nhiều nguồn, thao tác tạo tài khoản mới hợp lệ và thời hạn tombstone. Không tự dùng số version khách hàng gửi làm quyết định xóa.

### 22.4. Không dùng "EXCEPTION_APPROVED" để che lỗi

Một ngoại lệ phải có **tham chiếu thẩm quyền và phạm vi rõ**, không được dùng cho lỗi kỹ thuật như vendor mất dữ liệu phản hồi. **Không thể xác minh** phải được ghi là thiếu bằng chứng, không tự chuyển thành ngoại lệ pháp lý.

## 23. Ví dụ TypeScript: consumer chặn sự kiện cũ tái tạo hồ sơ

Trong hệ phân tán, một event **upsert** có thể đến sau event **delete**. Đoạn mã mô phỏng trạng thái chỉ với dữ liệu giả; thực thi thật cần transaction, concurrency control, độ tin cậy event source, message ordering và retention phù hợp.

~~~ts
type DemoEvent =
  | { type: "UPSERT"; resourceId: string;
      generation: number; label: string }
  | { type: "DELETE"; resourceId: string;
      generation: number };

type RecordState = {
  lastGeneration: number;
  deleted: boolean;
  label?: string;
};

function applyDemoEvent(
  prior: RecordState | undefined,
  event: DemoEvent
): RecordState {
  if (prior && event.generation <= prior.lastGeneration) {
    return prior; // ignore replay, duplicate and stale messages
  }
  if (event.type === "DELETE") {
    return {
      lastGeneration: event.generation,
      deleted: true
      // No user content in the tombstone.
    };
  }
  return {
    lastGeneration: event.generation,
    deleted: false,
    label: event.label
  };
}

let state: RecordState | undefined;
state = applyDemoEvent(state, {
  type: "UPSERT",
  resourceId: "FAKE-USER-1",
  generation: 8,
  label: "Fixture learner"
});
state = applyDemoEvent(state, {
  type: "DELETE",
  resourceId: "FAKE-USER-1",
  generation: 9
});
state = applyDemoEvent(state, {
  type: "UPSERT",
  resourceId: "FAKE-USER-1",
  generation: 8,
  label: "Old fixture"
});
// state.deleted === true: event v8 không tái tạo dữ liệu.
void state;
~~~

### 23.1. Vì sao có generation?

Nếu chỉ dựa vào **thời gian nhận message**, sự kiện đến muộn có thể ghi lại dữ liệu đã xóa. Generation hoặc một cơ chế thứ tự nhất quán theo resource giúp xác định **thay đổi nào mới hơn**.

### 23.2. Không giữ tombstone vĩnh viễn mà không đánh giá

Resource ID có thể liên kết chủ thể. Giữ tombstone để chống replay có mục đích kỹ thuật nhưng cũng cần **vòng đời và điều kiện xử lý**, nhất là nếu nó chứa email/phone hoặc mã định danh ổn định.

### 23.3. Tài khoản được tạo lại hợp lệ

Nếu người đã xóa tài khoản đăng ký lại, cần kiến trúc phân biệt **một resource mới** với dữ liệu cũ bị replay. Không được tự hồi sinh lịch sử cũ vì email trùng. Có thể dùng ID/generation mới và quy tắc ghép tài khoản được xem xét.

### 23.4. Giới hạn của mô hình trong ví dụ

Code không lưu trạng thái bền vững, không chống race giữa nhiều consumer, không kiểm tra authorization, không quản lý retry/DLQ và không xử lý external vendor. Đây là công cụ giảng giải, **không dùng nguyên văn làm hệ thống xóa production**.

## 24. Xóa vật lý trên phương tiện và bằng chứng sanitization

### 24.1. Các mục tiêu của sanitization

Khi hủy hoặc tái sử dụng phương tiện lưu dữ liệu, mục tiêu có thể là:

- Không để người nhận thiết bị đọc lại dữ liệu cá nhân.
- Giảm khả năng khôi phục vượt mức rủi ro được chấp nhận hợp lệ.
- Đáp ứng chính sách an ninh, pháp luật, hợp đồng và tiêu chuẩn áp dụng.
- Bảo toàn chứng cứ thực hiện phương pháp phù hợp.

Một số thực hành phân biệt **clear, purge và destroy** theo mục tiêu và khả năng khôi phục, nhưng phải xem hướng dẫn/tiêu chuẩn hiện hành, loại phương tiện và phương pháp cụ thể; **đừng tự gán một lệnh phần mềm vào cấp độ bảo đảm** khi chưa kiểm chứng.

### 24.2. Không cùng phương pháp cho HDD, SSD và cloud

| Phương tiện | Lưu ý | Kiểm chứng cần xem |
| --- | --- | --- |
| HDD từ tính | Cơ chế ghi đè và đặc tính ổ có thể liên quan | Phương pháp được duyệt, trạng thái ổ, kết quả |
| SSD/NVMe | Wear leveling và vùng dự phòng làm overwrite file không bảo đảm | Lệnh sanitization của thiết bị khi phù hợp, xác nhận và phương án khi không hỗ trợ |
| USB/thẻ nhớ flash | Chất lượng firmware và wear leveling đa dạng | Không tự suy format nhanh là hủy an toàn |
| Smartphone/laptop mã hóa | Khóa thiết bị, secure reset, chip bảo mật, bộ nhớ phụ | Trạng thái mã hóa/khóa và phương pháp của nhà sản xuất |
| Băng backup | Ghi theo thiết bị, tái sử dụng hay phá hủy | Nhãn băng, phạm vi backup, biên bản, chain of custody |
| Cloud managed disk/object | Người dùng không sở hữu trực tiếp phương tiện vật lý | Trách nhiệm chia sẻ, lifecycle, bản sao, crypto/key và vendor assurance |
| Storage nhiều tenant | Không thể tự phá một ổ chứa dữ liệu khách khác | Cơ chế logics/mã hóa/sanitization của provider và bằng chứng phù hợp |

### 24.3. Crypto-erasure có điều kiện

Để hủy khóa có tác dụng trong phạm vi đã định:

1. Dữ liệu phải thực sự được mã hóa ở những bản sao liên quan.
2. Khóa mục tiêu phải không dùng chung ngoài phạm vi cần xóa.
3. Không còn bản sao khóa, key wrapping/escrow hay khả năng khôi phục không được kiểm soát.
4. Plaintext không còn ở cache, log, snapshot hoặc export khác trong phạm vi.
5. Có quy trình thu hồi/hủy khóa với thẩm quyền và bằng chứng.
6. Có kế hoạch khắc phục nếu phát hiện cấu hình sai hoặc khóa được sao lưu.

Hủy sai khóa có thể gây **mất dữ liệu của người khác** và vi phạm nghĩa vụ bảo toàn; cần thiết kế và kiểm tra từ đầu.

### 24.4. Phá hủy vật lý không phải lựa chọn mặc định cho từng yêu cầu xóa

Một cloud server đa thuê hoặc ổ SSD chứa dữ liệu của nhiều người không thể bị phá hủy mỗi khi một tài khoản được xóa. Quy trình xóa cấp ứng dụng phải được thiết kế đúng; sanitization vật lý thường thuộc **vòng đời phương tiện, dịch vụ, thiết bị hoặc kiến trúc mã hóa phù hợp**.

### 24.5. Bằng chứng sanitization

Biên bản có thể ghi:

- Mã tài sản/phương tiện.
- Loại thiết bị và tình trạng.
- Người thực hiện và thẩm quyền.
- Phương pháp/chuẩn nội bộ áp dụng.
- Kết quả và cách kiểm chứng.
- Ngày, nơi xử lý và bên thứ ba nếu có.
- Ngoại lệ, thất bại và hành động thay thế.
- Điều kiện lưu hồ sơ và quyền truy cập.

Không coi hóa đơn dịch vụ tiêu hủy chung là bằng chứng đầy đủ cho **một ổ cụ thể** nếu không xác định được phạm vi.

### 24.6. Tái sử dụng thiết bị nội bộ

Laptop chuyển từ nhân viên A sang B không nên chỉ tạo tài khoản đăng nhập mới rồi giữ nguyên ổ dữ liệu. Cần quy trình xử lý local profile, file offline, secret, backup và công cụ đồng bộ, theo phương pháp thiết bị được quản trị. Không được xóa trái thẩm quyền dữ liệu đang chịu nghĩa vụ bảo toàn.

### 24.7. Vendor hủy thiết bị

Nếu thuê dịch vụ hủy, cần xem **hợp đồng, chuỗi bàn giao, kiểm đếm, phương pháp, quyền kiểm tra và bằng chứng** phù hợp. Rủi ro không chỉ nằm ở quá trình hủy, mà cả vận chuyển, lưu tạm, người có quyền và hồ sơ chứng minh.

## 25. Bằng chứng, kiểm thử và tiêu chí hoàn tất

### 25.1. “Đã gửi lệnh” khác “đã kiểm chứng”

Một job gọi API delete trả HTTP 202 thường có thể có nghĩa **yêu cầu đã được nhận để xử lý**; một response 200 cũng có ngữ nghĩa tùy hợp đồng API, không tự chứng minh mọi replica, cache và backup đã được xử lý. Cần đọc chính xác **contract và kết quả kiểm chứng**.

### 25.2. Bằng chứng theo mục tiêu

| Mục tiêu | Ví dụ bằng chứng | Không tự chứng minh |
| --- | --- | --- |
| Ẩn trong UI | Test bằng tài khoản thuộc phạm vi | Backend và export không còn dữ liệu |
| Soft delete | Row có trạng thái/timestamp đúng | Payload bị loại khỏi nơi lưu |
| Hard delete primary | Query ở transaction phù hợp, job result | Replica, WAL, backup hay vendor đã hết dữ liệu |
| Xóa search/cache | Query index và cache miss trong test | Dữ liệu không còn trong warehouse |
| CDC xóa consumer | Tombstone processed, consumer acknowledgment | Mọi retry/backfill đã dừng |
| Xóa tại vendor | Confirmation có scope và evidence ID | Mọi subprocessor/backup không còn dữ liệu |
| Backup kiểm soát | Retention config, lifecycle result, restore test | Hủy vật lý ngay mọi bản backup |
| Media sanitization | Asset ID, method, result, verification | Mọi bản sao trên thiết bị khác cũng đã hủy |
| Ngừng tái tạo | Test replay/backfill/restore bằng fixture | Không bao giờ có lỗi mới trong tương lai |

### 25.3. Kiểm chứng dương tính và âm tính

Một test xóa tốt nên:

1. **Trước:** Xác minh dữ liệu giả có thể đọc ở các nguồn dự kiến.
2. **Thực thi:** Chạy workflow trong môi trường thử được phép.
3. **Sau:** Xác minh dữ liệu giả không còn khả dụng ở những nơi trong phạm vi.
4. **Tiếp tục:** Replay event cũ, chạy lại ETL hoặc restore thử để kiểm tra không tái xuất hiện.
5. **Giới hạn:** Ghi rõ hệ thống nào không thể test trực tiếp và evidence khác dùng thay.

Không dùng kết quả “đã không tìm thấy” từ một query sai khóa làm bằng chứng xóa thành công.

### 25.4. Không quá tin vào số hàng ảnh hưởng

Lệnh DELETE trả **0 rows affected** có thể là:

- Dữ liệu đã được xóa trước đó.
- Nhầm ID/tenant.
- Dữ liệu nằm ở bảng khác.
- Yêu cầu không đúng scope.
- Một transaction bị rollback.

Lệnh trả **1 row affected** cũng chưa chứng minh xóa bản sao. Cần **idempotency, scope và query kiểm chứng phù hợp**, không kết luận chỉ từ con số.

### 25.5. Reconciliation định kỳ

Một chương trình quản trị nên đối chiếu:

- Yêu cầu xóa đã được duyệt.
- Hệ thống/consumer bắt buộc theo data map.
- Trạng thái hoàn thành từng nguồn.
- Lỗi chưa xử lý hoặc DLQ.
- Bản ghi nghi tái xuất hiện.
- Phần giữ lại có căn cứ.
- Những thay đổi vendor/schema chưa có deletion mapping.

Không thể xóa tốt bằng workflow hoàn hảo nếu **data map cũ** bỏ sót hệ thống vừa triển khai.

### 25.6. Kiểm chứng theo phạm vi, không hứa tuyệt đối

Một kết luận tốt:

> “Đã xác minh tài khoản không còn ở primary, read replica và search index trong phạm vi kiểm tra; yêu cầu CRM đã được vendor xác nhận xử lý; backup được giới hạn và quản lý theo chính sách đã được đánh giá, với restore guard đã qua test. Chúng tôi chưa có bằng chứng sanitization cho mọi phương tiện vật lý của vendor.”

Chỉ dùng nếu những dữ kiện đã thực sự được xác minh. **Một báo cáo kỹ thuật nội bộ có thể chi tiết hơn phản hồi người dùng**, nhưng không được mâu thuẫn.

### 25.7. Chi tiết về audit

Audit cần ghi:

- Mã yêu cầu/loại dữ liệu.
- Quyết định có thẩm quyền và phiên bản phạm vi.
- Hệ thống mục tiêu.
- Loại thao tác, dấu thời gian và kết quả.
- Evidence ID, owner và ngoại lệ nếu có.
- Tình trạng retry hoặc xác minh thất bại.

Tránh ghi raw email, nội dung chat, token, ảnh giấy tờ, bí mật hệ thống. **Bằng chứng xóa cũng cần retention và phân quyền**.

### 25.8. Các giới hạn không nên giấu

Hệ thống không thể tự khẳng định đã xóa bản sao trên thiết bị cá nhân ngoài quyền kiểm soát hoặc mọi kết quả do người nhận độc lập đã sao chép. Khi quyền pháp lý yêu cầu hành động bổ sung, phải thực hiện theo luật; nhưng giao tiếp nên nói đúng khả năng kiểm chứng và trách nhiệm của các bên.

## 26. Vai trò, RACI và quản trị ra quyết định

### 26.1. Những vai trò cần phối hợp

- **Product/Business owner:** Xác định mục đích, chức năng và hậu quả khi xóa.
- **Data owner:** Phân loại dữ liệu, data map và quan hệ giữa bản ghi.
- **Privacy/Legal:** Xác định quyền, nghĩa vụ, ngoại lệ, thẩm quyền và phản hồi.
- **Security:** Kiểm soát quyền, bằng chứng, sự cố và tiêu chuẩn sanitization.
- **Engineering:** Thiết kế schema, API, CDC, tombstone, xóa/restore.
- **Operations/SRE:** Vận hành database, backup/DR, retention và media lifecycle.
- **Vendor owner:** Liên hệ processor/bên nhận, hợp đồng, bằng chứng và subprocessor.
- **Support:** Tiếp nhận yêu cầu, kiểm tra xác thực phù hợp, phản hồi đã duyệt.
- **Internal Audit/Risk:** Kiểm tra độc lập và quyết định theo quy chế khi có.

Một tổ chức nhỏ có thể kiêm nhiệm, nhưng phải có **phân định quyền và bằng chứng**, tránh mọi quyết định nhạy cảm do một tài khoản tự cấp, tự thực thi và tự xác nhận.

### 26.2. RACI minh họa

R = thực hiện, A = chịu trách nhiệm quyết định trong quy trình, C = tham vấn, I = được thông tin. **RACI không thay vai trò controller/processor hoặc thẩm quyền pháp luật**.

| Hoạt động | Product/Data owner | Privacy/Legal | Engineering/Ops | Security | Vendor/Support |
| --- | --- | --- | --- | --- | --- |
| Xác định mục đích/loại dữ liệu | **A/R** | C | C | C | I |
| Xác minh yêu cầu và quyền | C | **A** phạm vi pháp lý | I | C | **R** tiếp nhận/xác minh |
| Xác định ngoại lệ giữ hợp lệ | C | **A/R** | C | C | I |
| Lập deletion target map | **A** về phạm vi | C | **R** | C | R với vendor |
| Thiết kế xóa logic/hard delete | C | C | **A/R** | C | I |
| Kiểm soát quyền purge và backup | I | C | **R** | **A** về bảo vệ theo quy chế | C |
| Thực thi xóa đa hệ thống | I | C | **A/R** | C | **R** phối hợp vendor |
| Đối soát evidence và lỗi | C | C | **R** | **A** về xác minh theo quy chế | R với vendor |
| Phản hồi quyền cá nhân | I | **A** nội dung/quyền | C | C | **R** truyền thông |
| Sanitization thiết bị | I | C khi nghĩa vụ ảnh hưởng | **R** | **A** phương pháp theo quy chế | R nếu thuê vendor |
| Phản ứng dữ liệu tái xuất hiện | C | **R** nghĩa vụ | **R** khoanh vùng | **A/R** điều phối kỹ thuật | C |

### 26.3. Quyền phê duyệt ngoại lệ không được đồng nhất với quyền kỹ thuật

Một DBA có quyền thực thi DELETE nhưng **không tự có quyền quyết định giữ lại dữ liệu vì lý do pháp lý**. Một nhân viên Privacy/Legal có thể thẩm định điều kiện nhưng không tự xác nhận backup đã xóa nếu không có bằng chứng kỹ thuật.

### 26.4. Định kỳ xem lại deletion runbook

Trigger đánh giá lại:

- Có hệ thống/data field/SDK/vendor mới.
- Thay retention hoặc hợp đồng.
- Tích hợp AI hoặc bắt đầu lưu embeddings.
- Đổi database engine/backup/DR.
- Thay luật, nghĩa vụ hoặc quyết định có thẩm quyền.
- Phát sinh lỗi xóa, sự cố hoặc phản ánh của người dùng.
- Chấm dứt dịch vụ và thanh lý phương tiện.

### 26.5. KPI không được khiến đội ngũ xóa ẩu

| KPI | Giá trị | Nguy cơ tối ưu sai |
| --- | --- | --- |
| Tỷ lệ yêu cầu có scope/owner | Có ai chịu trách nhiệm? | Chỉ tick đủ hồ sơ giấy |
| Tỷ lệ đích đã VERIFIED | Có xử lý bản sao? | Đánh dấu thành công khi chỉ gửi lệnh |
| Tỷ lệ lỗi DLQ được giải quyết | Consumer có bắt kịp xóa? | Xóa DLQ để giảm số lỗi nhưng không xử lý dữ liệu |
| Thời gian xử lý theo nghĩa vụ | Có đáp ứng hạn phù hợp? | Bỏ kiểm chứng để đóng nhanh |
| Số lần dữ liệu tái xuất hiện | Restore/backfill có đáng tin? | Không theo dõi nên tưởng bằng 0 |
| Tỷ lệ vendor có evidence | Chuỗi xử lý có quản trị? | Chấp nhận email “Done” không có scope |
| Tỷ lệ backup restore guard pass | Khôi phục có tái tạo dữ liệu? | Chỉ test một snapshot |
| Tỷ lệ media sanitization có chứng từ | Thanh lý đúng quy trình? | Chứng từ không gắn đúng asset |

Khi trình bày chỉ số cần ghi **mẫu số, phạm vi hệ thống, loại yêu cầu và kỳ đánh giá**. Đừng tối ưu tỷ lệ “xóa nhanh” bằng cách bỏ qua pháp luật hoặc chứng cứ.

## 27. Tám tình huống thực hành

Các tình huống dưới đây là **giả định đào tạo**; không tự đưa ra kết luận pháp lý cho doanh nghiệp thực tế.

### Tình huống A — Người dùng xóa tài khoản nhưng database chỉ đánh dấu

**Bối cảnh:** Người học nhấn “Xóa vĩnh viễn tài khoản”. Ứng dụng đặt **is_deleted = true**, ẩn profile nhưng giữ email, lịch sử học, hỗ trợ và quyền khôi phục bởi mọi nhân viên Support. Không có lịch hard delete.

**Phân tích:** Đây là xóa logic, chưa đủ căn cứ để khẳng định dữ liệu đã bị loại khỏi active store hoặc không còn được dùng. Quyền khôi phục quá rộng làm tăng rủi ro, còn nhãn “vĩnh viễn” có thể gây hiểu nhầm.

**Hướng xử lý:**

1. Phân biệt chức năng đóng tài khoản và quyền xóa dữ liệu theo luật.
2. Xác định loại dữ liệu có thể phải giữ và cần loại, cùng căn cứ.
3. Hạn chế quyền truy cập ngay khi phù hợp.
4. Thiết kế chuyển soft delete sang purge đúng thời hạn/điều kiện.
5. Kiểm tra search, warehouse, email và vendor.
6. Sửa ngôn ngữ UI và cơ chế thông báo cho đúng thực tế.

**Bài học:** **Một cờ trạng thái không phải bằng chứng xóa vĩnh viễn toàn bộ dữ liệu.**

### Tình huống B — Lệnh DELETE thành công, search vẫn trả kết quả

**Bối cảnh:** Engineering chạy DELETE trong database chính. Query primary không còn hồ sơ, nhưng một API search vẫn trả tên và nội dung ticket trong kết quả tự động hoàn thành.

**Phân tích:** Search index là một bản sao cần xử lý riêng. Có thể consumer delete event bị lỗi, index chưa refresh hoặc cache đang giữ tài liệu. Không được coi kết quả DB là kết luận toàn luồng.

**Hướng xử lý:**

1. Khoanh phạm vi dữ liệu đang hiện qua search.
2. Kiểm tra outbox/CDC consumer và DLQ.
3. Xóa document đúng tenant/resource, refresh/invalidate.
4. Kiểm chứng qua API search ở các quyền liên quan.
5. Thêm test deletion propagation trước phát hành.
6. Reconcile sự kiện xóa với index định kỳ.

**Bài học:** **Hard delete tại nguồn không tự xóa index và các bản sao dẫn xuất.**

### Tình huống C — Backup restore làm sống lại hồ sơ

**Bối cảnh:** Account và warehouse đã xóa dữ liệu một người. Một sự cố dẫn đến khôi phục snapshot cũ. Job ETL sau restore ghi lại hồ sơ vào warehouse, và email provider nhận event đăng ký cũ.

**Phân tích:** Restore và replay là đường **tái tạo**, không chỉ là vấn đề xóa thiếu. Thiết kế cần restore guard và cơ chế version/suppression phù hợp.

**Hướng xử lý:**

1. Khoanh vùng/giảm việc dùng dữ liệu tái xuất hiện.
2. Xác định snapshot, thời điểm và dữ liệu bị ảnh hưởng.
3. Áp lại trạng thái xóa/giới hạn từ nguồn tin cậy.
4. Chặn replay event cũ.
5. Đối soát warehouse, email, vendor và backup.
6. Đánh giá quyền/sự cố và phản hồi trong phạm vi nghĩa vụ.
7. Diễn tập restore với fixture để ngăn tái diễn.

**Bài học:** **Một hệ thống xóa tốt phải chống tái tạo khi phục hồi.**

### Tình huống D — Dùng DELETE rồi tuyên bố đã “ghi đè SSD”

**Bối cảnh:** Một kỹ sư xóa hàng chứa dữ liệu cá nhân khỏi database trên SSD, sau đó ghi trong báo cáo audit rằng các byte đã được ghi đè vật lý và không thể phục hồi.

**Phân tích:** Lệnh database DELETE thường hoạt động ở mô hình dữ liệu/engine; MVCC, WAL, page và cơ chế SSD có thể còn dữ liệu ở tầng khác. Không có bằng chứng sanitization phù hợp.

**Hướng xử lý:**

1. Sửa kết luận vượt phạm vi chứng cứ.
2. Ghi rõ thao tác đã làm ở active DB.
3. Xác định backup, log, replica và phương tiện.
4. Xem yêu cầu sanitization của thiết bị theo chính sách/hợp đồng.
5. Khi thanh lý thiết bị, dùng phương pháp được phê duyệt theo loại phương tiện.
6. Lưu chứng từ gắn đúng asset và phạm vi.

**Bài học:** **Hard delete database và hủy an toàn byte trên phương tiện không phải một thao tác.**

### Tình huống E — Legal hold giữ toàn bộ dữ liệu marketing

**Bối cảnh:** Một khách có tranh chấp liên quan hóa đơn. Bộ phận liên quan gắn **legal_hold = true** cho toàn tài khoản, giữ cả clickstream, sở thích quảng cáo, bản ghi vị trí và ticket nhiều năm không có rà soát.

**Phân tích:** Một ngoại lệ có thể có phạm vi, mục đích và thời gian riêng; không tự cho giữ tất cả dữ liệu. Những dữ liệu không cần cho nghĩa vụ/tranh chấp vẫn cần được xử lý theo điều kiện áp dụng.

**Hướng xử lý:**

1. Xác định đối tượng tranh chấp và căn cứ giữ.
2. Tách hóa đơn/chứng cứ cần thiết khỏi dữ liệu tiếp thị và hành vi không liên quan.
3. Giới hạn quyền xem và cấm dùng ngoài mục đích.
4. Đặt trigger xem lại/kết thúc hold.
5. Thực hiện xóa những phần thuộc phạm vi có thể xử lý.
6. Ghi lại ngoại lệ để giải trình mà không tạo bản sao PII thừa.

**Bài học:** **Có một phần được giữ không đồng nghĩa tất cả đều được giữ.**

### Tình huống F — Vendor CRM báo “Done” nhưng AI còn bản sao

**Bối cảnh:** Người dùng yêu cầu xóa nội dung hỗ trợ. Vendor CRM trả kết quả “Completed”; một công cụ AI tóm tắt ticket vẫn hiển thị nội dung cũ và có log prompt ở subprocessor.

**Phân tích:** Cần xác định “Completed” bao phủ những hệ thống nào, mục đích AI, vai trò của các bên và nghĩa vụ tương ứng. Không tự suy vendor chính đã xóa mọi nhánh.

**Hướng xử lý:**

1. Phân loại AI summary/log là dữ liệu liên quan chủ thể hay không theo bối cảnh.
2. Yêu cầu evidence có scope của CRM, AI và subprocessor.
3. Kiểm tra hợp đồng, retention và cơ chế thực thi quyền.
4. Xử lý các bản sao thuộc phạm vi theo luật/điều kiện.
5. Kiểm tra source không tiếp tục gửi lại ticket.
6. Cập nhật data map và vendor deletion runbook.

**Bài học:** **Một trạng thái hoàn tất từ vendor chưa thể hiện toàn bộ chuỗi xử lý.**

### Tình huống G — Sự kiện đến sai thứ tự làm dữ liệu tái xuất

**Bối cảnh:** Consumer warehouse nhận DELETE user v12, rồi nhận UPSERT v11 do retry. Hệ thống không kiểm tra version, nên hồ sơ đã xóa xuất hiện lại.

**Phân tích:** Lỗi logic điều phối event, không chỉ là thiếu quyền database. Cần tombstone/generation/ordering và kiểm soát đối với replay.

**Hướng xử lý:**

1. Cách ly dữ liệu tái tạo trong phạm vi.
2. Đối chiếu event source và version.
3. Sửa consumer để không nhận bản cũ ghi đè trạng thái mới.
4. Test duplicate, out-of-order, DLQ và restore.
5. Xem vòng đời tombstone và hạn lưu tối thiểu.
6. Reconcile dữ liệu nguồn và các consumer.

**Bài học:** **Xóa phải tồn tại qua retry, replay và đồng bộ bất đồng bộ.**

### Tình huống H — Thanh lý laptop bằng “xóa file”

**Bối cảnh:** Nhân viên chuyển bộ phận, laptop cũ chứa file CSV khách hàng và token hỗ trợ. IT xóa thư mục Download rồi bàn giao thiết bị. Ổ SSD chưa được sanitization theo quy trình, cloud sync vẫn giữ một số file.

**Phân tích:** Xóa file không đủ kết luận hủy an toàn dữ liệu trên SSD; ngoài ra còn credential, bản đồng bộ và dữ liệu ứng dụng. Cần quản lý asset và lưu trữ theo phạm vi.

**Hướng xử lý:**

1. Kiểm kê nguồn dữ liệu, tài khoản và cloud sync.
2. Thu hồi token và quyền liên quan.
3. Áp dụng quy trình sanitization phù hợp thiết bị và chính sách.
4. Kiểm chứng phương pháp, mã asset, người thực hiện.
5. Xem dữ liệu còn trong cloud drive và backup.
6. Không xóa bằng chứng phải bảo toàn ngoài thẩm quyền.

**Bài học:** **Xóa file và bàn giao thiết bị không tự chứng minh dữ liệu đã được hủy an toàn.**

## 28. Các trường hợp biên và quyết định khó

### 28.1. Xóa tài khoản rồi đăng ký lại bằng email cũ

Một người có thể đăng ký mới bằng email từng dùng. Không được tự hồi sinh lịch sử cũ nếu không có điều kiện hợp lệ. Hệ thống cần phân biệt:

- **Tài khoản cũ đã xóa.**
- **Tài khoản mới có định danh/generation riêng.**
- **Dữ liệu còn giữ hợp lệ** trong chứng từ hoặc nơi khác có mục đích riêng.
- **Suppression/tombstone** đủ ngăn replay cũ mà không giữ dư thông tin cá nhân.

Không dùng một email duy nhất như khóa toàn cục vô thời hạn nếu thiếu mục đích/điều kiện.

### 28.2. Một file chứa dữ liệu của nhiều người

Một tài liệu học nhóm có danh tính A, B và C; A yêu cầu xóa phần thông tin của mình. **Xóa cả file** có thể ảnh hưởng quyền của B/C; **không làm gì** có thể bỏ qua quyền của A. Cần xem redaction, tách dữ liệu, giữ chứng cứ có phạm vi và yêu cầu luật.

### 28.3. Dữ liệu trong báo cáo tổng hợp

Báo cáo tỷ lệ hoàn thành lớp 1.000 người có thể không nhận diện cá nhân, nhưng thống kê lớp một người hoặc phân đoạn hiếm có thể suy ra dữ liệu của cá nhân. Không tự dùng nhãn **aggregated** làm cơ sở giữ vô hạn khi vẫn có khả năng xác định người.

### 28.4. Mô hình AI đã được huấn luyện

Một mô hình được huấn luyện bằng dữ liệu có thể chứa hoặc tái hiện thông tin cá nhân theo cách khó xác định. Không mặc định **xóa dữ liệu nguồn** tự loại mọi dấu vết trong mô hình, cũng không tự khẳng định lúc nào cần huấn luyện lại toàn bộ mô hình. Phải phân tích **loại dữ liệu, khả năng ghi nhớ/tái hiện, nghĩa vụ quyền, phương án giảm rủi ro và bằng chứng**, theo pháp luật/thiết kế thực tế.

### 28.5. Sự khác nhau giữa email opt-out và xóa account

Một người không nhận quảng cáo có thể cần được **ngừng dùng cho mục đích tiếp thị**; điều đó không tự đồng nghĩa toàn bộ dữ liệu giao dịch phải xóa. Nhưng cũng không cho phép giữ hồ sơ marketing ngoài mục đích hợp lệ. Cần quản lý suppression đúng nghĩa, với dữ liệu tối thiểu và vòng đời.

### 28.6. Thiết bị đang offline

Một ứng dụng di động lưu cache offline chưa nhận sự kiện xóa. Server cần ngăn sync cũ, quản lý token và thiết kế ứng dụng xóa dữ liệu cục bộ khi có kết nối/điều kiện, nhưng không thể hứa truy cập thiết bị ngoài quyền kiểm soát trong mọi hoàn cảnh.

### 28.7. Bản sao nằm trong lịch sử email

Một nhân viên đã gửi CSV chứa thông tin khách qua email. Việc xóa bản ghi chính không xóa inbox người nhận, file tải, email archive hoặc backup mail. Cần xác định thẩm quyền, nghĩa vụ và cách phối hợp; tốt hơn là **không tạo file thừa từ đầu**.

### 28.8. Dữ liệu đã công khai

Xóa profile khỏi trang public chưa thể xóa bản đã chụp/copy hay cache của bên khác. Tổ chức cần thực hiện nghĩa vụ trong khả năng/thẩm quyền và giải thích giới hạn, đồng thời tránh hứa một hành động có thể không kiểm chứng.

### 28.9. Hợp đồng cloud quy định xóa logic nhưng không cho xem media

Một cloud provider đa thuê có thể không cho khách truy cập ổ vật lý. Có thể dùng **hợp đồng, tài liệu bảo đảm, báo cáo kiểm định và cơ chế sanitization do provider thực hiện** để đánh giá, không tự suy thiếu quyền vào datacenter đồng nghĩa không thể bảo vệ dữ liệu.

### 28.10. Bản ghi đã được mã hóa với khóa dùng chung

Hủy khóa dùng chung có thể làm mất dữ liệu của nhiều người; giữ khóa có thể vẫn cho giải mã bản sao của người muốn xóa. Cần thiết kế **key granularity, key lifecycle, plaintext caches và phương pháp xử lý bản sao** ngay từ đầu.

### 28.11. Dữ liệu trong bất biến log

Một hệ thống lưu event bất biến phục vụ phục hồi/kế toán có thể chứa PII. Cần xem có thể lưu **event tối thiểu không có PII trực tiếp**, tách thông tin nhạy cảm sang kho có thể xóa, dùng cơ chế hạn chế/lifecycle/hủy khóa phù hợp và thẩm định ngoại lệ, thay vì coi “append-only” là giấy phép giữ mãi.

### 28.12. Backup bị mất hoặc không thể truy cập

Nếu một phương tiện backup bị mất và sau đó quyết định xóa dữ liệu, không thể coi “không tìm thấy thiết bị” là bằng chứng đã hủy. Đây có thể là vấn đề asset/incident riêng cần xử lý; phải đánh giá loại dữ liệu, mã hóa, quyền và khả năng khôi phục.

### 28.13. Lệnh xóa bị rollback

Một transaction DELETE có thể bị rollback do lỗi. Nếu hệ thống ghi log “deletion succeeded” trước commit, báo cáo sẽ sai. Cần **chỉ xác nhận sau commit và kiểm chứng trạng thái phù hợp**, đồng thời bảo đảm outbox/event nhất quán với transaction.

### 28.14. Query không thấy dữ liệu vì quyền bị thiếu

Một người kiểm tra có quyền đọc giới hạn có thể không tìm thấy bản ghi do Row-Level Security, không phải vì dữ liệu đã xóa. Test phải có **định nghĩa rõ nguồn và quyền quan sát**, không dùng “không trả row” làm bằng chứng duy nhất.

### 28.15. Dữ liệu được khôi phục để điều tra sự cố

Một đội ứng phó có thể phải khôi phục bản sao trong môi trường cô lập theo quyền và nghĩa vụ. Cần kiểm soát mục đích, truy cập, retention, restore guard và xử lý khi điều tra hoàn tất. Không tự cho rằng restore luôn bị cấm hoặc được phép không giới hạn.

## 29. Sự cố, thất bại xóa và đường khắc phục

### 29.1. Các dấu hiệu cần báo

- Dữ liệu đã soft delete vẫn được gửi marketing.
- API trả bản ghi đã hard delete từ cache/index.
- Backup restore làm hồ sơ xuất hiện lại.
- Vendor không thể xác nhận phạm vi xóa bắt buộc.
- Một job purge xóa nhầm tenant/người khác.
- Token hoặc thông tin hỗ trợ vẫn còn trên thiết bị thanh lý.
- Bản ghi dữ liệu đã xóa xuất hiện trong AI output hoặc export mới.
- Một script xóa tạo log chứa raw PII mới.

Không phải mọi lỗi đều tự là sự cố phải báo ra ngoài; phải **đánh giá bản chất, mức ảnh hưởng và nghĩa vụ pháp luật/hợp đồng**.

### 29.2. Những bước đầu

1. **Ghi sự kiện và phạm vi:** Mã hệ thống, dữ liệu, người liên quan, thời điểm và biểu hiện.
2. **Báo đúng kênh:** Privacy/Legal/Security/Ops theo runbook.
3. **Khoanh vùng:** Hạn chế API, export, queue, quyền hoặc vendor khi được ủy quyền.
4. **Không tạo bản sao thừa:** Tránh gửi dữ liệu thật qua nhóm chat để “mọi người cùng xem”.
5. **Bảo vệ chứng cứ:** Không xóa log có thể cần điều tra trái quy trình.
6. **Phân biệt điều biết/chưa biết:** Không kết luận tuyệt đối khi thiếu bằng chứng.
7. **Khắc phục nguyên nhân:** Sửa consumer, data map, retention, quyền, contract hoặc restore guard.
8. **Reconcile và phản hồi:** Xác minh các nguồn và nghĩa vụ cần thực hiện.

### 29.3. Xóa nhầm có thể gây hậu quả quyền khác

Một tác vụ purge sai có thể làm mất chứng từ thuộc nghĩa vụ, phá tài liệu của người khác hoặc cản trở việc thực hiện hợp đồng. Điều này đòi hỏi **kiểm soát thẩm quyền và giảm sai sót**; không đồng nghĩa được bỏ qua xóa đúng phạm vi. Thiết kế cần kiểm thử cả **xóa thiếu lẫn xóa quá mức**.

### 29.4. Khi phát hiện dữ liệu tái xuất

Không nên chỉ chạy lại DELETE rồi đóng sự cố. Cần tìm **nguồn tái tạo** như ETL, retry, snapshot restore hoặc re-import, vì nếu không, hệ thống sẽ lặp lại cùng lỗi.

### 29.5. Khi vendor không xác nhận

Hãy xem:

- Hợp đồng/luật quy định quyền gì?
- Vendor có thể đưa bằng chứng thay thế nào?
- Dữ liệu có thể giảm hoặc dừng chia sẻ tiếp không?
- Ai quyết định rủi ro và nghĩa vụ với người dùng?
- Có cần điều tra sự cố hoặc chuyển cấp không?

Không dùng **“vendor không trả lời”** làm kết luận đã xóa hoặc chắc chắn bị lộ.

### 29.6. Nghĩa vụ thông báo sự cố

Thời hạn, ngưỡng và đối tượng thông báo phụ thuộc luật áp dụng, đặc điểm sự kiện và hợp đồng. Không tự áp một mốc thời gian toàn cầu hoặc gọi mọi failure là breach mà không có đánh giá chuyên môn.

### 29.7. Bài học sau sự cố

Rà soát:

- Có thiếu lineage/owner không?
- API/SDK/vendored data có được thêm mà thiếu deletion path?
- Có test backup restore chưa?
- Có bằng chứng kết quả theo từng hệ thống không?
- Có quyền truy cập thừa hoặc thiếu audit không?
- Có thông báo người dùng vượt khả năng thực tế không?
- Có thể giảm thu thập để ngăn vấn đề tương tự không?

### 29.8. Sơ đồ ứng phó dữ liệu tái xuất

~~~mermaid
flowchart TD
    A[Phát hiện dữ liệu lẽ ra đã xóa] --> B[Đánh giá nguồn, phạm vi và ảnh hưởng]
    B --> C[Khoanh vùng truy cập và luồng tái tạo]
    C --> D{Đã biết nguồn tái tạo?}
    D -- Chưa --> E[Kiểm tra queue / ETL / restore / vendor / cache]
    E --> D
    D -- Rồi --> F[Sửa logic, quyền hoặc cấu hình nguồn]
    F --> G[Thực hiện xử lý xóa theo phạm vi hợp lệ]
    G --> H[Kiểm thử replay / restore và đối soát]
    H --> I{Kết quả kiểm chứng đủ?}
    I -- Chưa --> E
    I -- Có --> J[Đánh giá nghĩa vụ và phản hồi, ghi bài học]
~~~

Sơ đồ không thay việc bảo toàn chứng cứ hoặc xử lý khẩn; cần triển khai theo runbook có thẩm quyền, đặc biệt nếu có dấu hiệu tiết lộ ngoài phạm vi.

## 30. Bảng kiểm và các ngộ nhận thường gặp

### 30.1. Trước khi triển khai soft delete

| Câu hỏi | Cần có |
| --- | --- |
| Vì sao còn giữ payload sau khi ẩn? | Mục đích cụ thể, điều kiện và thời hạn hợp lệ |
| Ai có quyền khôi phục? | Role, thẩm quyền và audit, không mặc định mọi admin |
| API nào phải ngừng trả dữ liệu? | Backend authorization/query filtering |
| Những job nào phải ngừng dùng dữ liệu? | Marketing, analytics, AI, export, notification |
| Dữ liệu có còn trong search/cache không? | Kế hoạch invalidate và test |
| Có trạng thái đồng bộ cho consumer không? | Tombstone/event/version khi phù hợp |
| Khi nào hard delete bắt đầu? | Trigger, owner, mục tiêu và xử lý lỗi |
| Có yêu cầu quyền xóa đặc thù không? | Review luật, tránh trì hoãn không có căn cứ |
| Có phần phải giữ khác mục đích không? | Tách riêng và giới hạn dữ liệu |
| Giao diện nói “xóa” theo nghĩa nào? | Nội dung minh bạch đúng thực tế |

### 30.2. Trước khi hard delete trong database

| Câu hỏi | Cần kiểm chứng |
| --- | --- |
| Đúng người và đúng tenant? | Xác minh/phân quyền tại backend |
| Có danh mục bảng/quan hệ? | Data map và foreign keys |
| Có chứng từ/phần hold? | Quyết định có căn cứ, không xóa quá phạm vi |
| Có bản sao ở replica/index/warehouse? | Danh sách target và phương pháp |
| Có thể tác động dữ liệu người khác? | Test cascade/restrict và quan hệ |
| Transaction có commit? | Kết quả và query phù hợp |
| Có vấn đề MVCC/WAL/CDC? | Lịch sử engine, retention và downstream |
| Có nguy cơ hiệu năng? | Batch, checkpoint và giám sát |
| Job có quyền quá rộng? | Service account, scope và phê duyệt |
| Log có ghi PII? | Redaction và audit tối thiểu |
| Có bằng chứng sau xóa? | Query/ack/reconciliation trong phạm vi |

### 30.3. Trước khi tuyên bố đã xóa toàn bộ

| Phạm vi | Bằng chứng/điều kiện |
| --- | --- |
| Primary | Bản ghi không còn thuộc dữ liệu hoạt động theo thao tác |
| Replica | Đồng bộ và trạng thái query đã được xác minh |
| Search/cache | Query không trả hồ sơ, invalidation đúng |
| Warehouse | Consumer đã xử lý tombstone, không còn bản ghi thuộc phạm vi |
| Event/queue/DLQ | Không còn job gửi lại và xử lý lỗi |
| Object/file | Các object và version thuộc phạm vi được xử lý |
| Backup/restore | Vòng đời, hạn chế và restore guard được đánh giá |
| Vendor/subprocessor | Có kết quả/ngoại lệ theo vai trò và hợp đồng |
| Thiết bị/media | Phương pháp phù hợp khi phạm vi yêu cầu sanitization |
| Legal hold/retention | Phần giữ có căn cứ, quyền và thời hạn riêng |
| Dữ liệu dẫn xuất | Đã xem khả năng liên kết cá nhân và phạm vi nghĩa vụ |
| Giao tiếp | Chỉ nói điều đã kiểm chứng, không hứa tuyệt đối |

### 30.4. Bảng kiểm xử lý thiết bị

1. Định danh asset và loại phương tiện.
2. Xác định dữ liệu và độ nhạy cảm.
3. Xem nghĩa vụ bảo toàn hoặc ràng buộc khác.
4. Chọn phương pháp sanitization được phê duyệt cho thiết bị.
5. Thu hồi tài khoản, token và khóa liên quan.
6. Đảm bảo quyền truy cập và vận chuyển thiết bị có kiểm soát.
7. Thực hiện phương pháp đúng quy trình.
8. Kiểm chứng và xử lý lỗi.
9. Ghi kết quả gắn asset, người, ngày, phương pháp.
10. Xem cả cloud sync, backup và dữ liệu ở nơi khác.

### 30.5. Bảng kiểm khi có backup/restore

- Có biết backup chứa những loại dữ liệu và region nào?
- Có phân quyền/hạn lưu/điều kiện khôi phục không?
- Có bản sao bất biến hoặc bản sao vendor phụ không?
- Có thể xác định yêu cầu xóa xảy ra sau thời điểm snapshot?
- Restore có diễn ra trong môi trường cô lập?
- Có áp lại xóa/đính chính/hạn chế trước khi đưa online?
- Có test không tái tạo từ ETL hoặc CDC?
- Có phương án xử lý backup theo luật và thiết kế không?
- Bằng chứng có nói đúng những gì còn tồn tại?

### 30.6. Bảng kiểm tại thời điểm phát hành tính năng

- Hệ thống mới có thu dữ liệu cá nhân thật sự cần không?
- Có thể giảm trường hoặc dùng dữ liệu tổng hợp?
- Có data flow, consumer, vendor và backup được ghi?
- Có retention theo mục đích?
- Có thao tác xóa ở nguồn và bản sao?
- Có API/SDK/queue phản ứng với trạng thái xóa?
- Có test out-of-order và idempotent?
- Có tenant/object-level authorization?
- Có cách xử lý legal hold/phần giữ riêng?
- Có kế hoạch đối soát, lỗi và hỗ trợ quyền cá nhân?
- Có cách giải thích rõ ngữ nghĩa “xóa” cho người dùng?
- Có owner và trigger đánh giá lại nếu kiến trúc thay đổi?

### 30.7. Những ngộ nhận về soft delete

**“Soft delete là xóa dữ liệu cá nhân.”** Không tự động; dữ liệu có thể còn nguyên trong bảng.

**“Ẩn khỏi UI nghĩa là không ai xem được.”** Backend, export, admin và BI có thể còn truy cập.

**“Có deleted_at là mọi query đều lọc đúng.”** Raw SQL, ETL, search và service khác có thể bỏ lọc.

**“Soft delete luôn là bước bắt buộc trước hard delete.”** Không. Quy trình phải dựa trên nghĩa vụ và kiến trúc.

**“Có thể giữ dữ liệu soft delete mãi để phòng người dùng đổi ý.”** Cần mục đích/căn cứ/thời hạn; quyền xóa không được tùy tiện trì hoãn.

**“Tombstone không chứa email nên không bao giờ là dữ liệu cá nhân.”** Mã ổn định có thể liên kết với người, cần xem ngữ cảnh.

**“Nhân viên Support nào cũng nên khôi phục được tài khoản đã xóa.”** Quyền khôi phục cần thẩm quyền, thời hạn và mục đích.

### 30.8. Những ngộ nhận về hard delete và phương tiện

**“DELETE FROM x bảo đảm mọi byte đã ghi đè.”** Sai; DB engine, WAL, MVCC và phương tiện có lớp lưu khác.

**“VACUUM nghĩa là mọi backup cũng biến mất.”** VACUUM/compaction thuộc cơ chế engine, không tự xóa snapshot bên ngoài.

**“Xóa file trên SSD luôn không thể khôi phục.”** Cần xem phương pháp sanitization phù hợp phần cứng.

**“Ghi đè một file năm lần luôn tốt hơn lệnh secure erase.”** Không có quy tắc phổ quát cho mọi SSD và môi trường.

**“Format nhanh là hủy an toàn ổ cứng.”** Không tự động, cần quy trình theo loại phương tiện và mục tiêu.

**“Một USB bị mất có thể được ghi trạng thái ‘đã hủy’.”** Không tìm thấy không phải bằng chứng sanitization.

**“Hủy khóa mã hóa luôn xóa được dữ liệu của một cá nhân.”** Nếu khóa dùng chung hoặc còn plaintext/bản sao khóa, kết luận sai hoặc gây mất dữ liệu khác.

**“Cloud provider nói ‘secure infrastructure’ là chứng nhận mọi object đã xóa.”** Cần phân biệt quyền khách hàng, versioning, lifecycle, vật lý và phạm vi chứng cứ.

**“Phải phá ổ đĩa mỗi lần người dùng yêu cầu xóa.”** Không phù hợp thiết kế đa thuê; có nhiều tầng và phương pháp.

### 30.9. Những ngộ nhận về bản sao và đồng bộ

**“Xóa ở primary thì replica luôn xóa tức thì.”** Có thể có độ trễ hoặc lỗi đồng bộ.

**“Một event DELETE đã publish là mọi consumer xong.”** Có thể lỗi, vào DLQ hoặc bị bỏ qua.

**“Xóa khỏi search nghĩa là warehouse cũng hết dữ liệu.”** Đây là hai nguồn khác nhau.

**“Backup chỉ là bản lưu dự phòng nên ngoài phạm vi privacy.”** Nó có thể chứa PII và cần vòng đời/điều kiện.

**“Restore xong dữ liệu sẽ tự nhớ người nào đã xóa.”** Cần cơ chế áp lại xóa và ngăn replay.

**“Bản tổng hợp luôn vô danh.”** Nhóm nhỏ và dữ liệu hiếm có thể suy luận cá nhân.

**“Dữ liệu đã hash không còn là dữ liệu cá nhân.”** Cần đánh giá khả năng đối chiếu và nhận diện lại.

**“Dữ liệu trong AI output không liên quan quyền xóa.”** Output/embedding có thể vẫn liên quan cá nhân.

**“Xóa database tự xóa CSV nhân viên đã tải.”** Bản xuất có vòng đời riêng.

### 30.10. Những ngộ nhận về quyền và bằng chứng

**“Người dùng nhấn xóa tài khoản nghĩa là luôn phải xóa mọi chứng từ.”** Cần đánh giá nghĩa vụ lưu riêng theo luật.

**“Legal hold cho phép giữ tất cả dữ liệu vô thời hạn.”** Ngoại lệ phải có phạm vi, căn cứ, thời hạn/review và giới hạn mục đích.

**“Một thời hạn xóa áp dụng cho mọi luật và mọi hệ thống.”** Thời hạn phụ thuộc pháp luật và bối cảnh.

**“Đã gửi lệnh cho vendor nghĩa là vendor đã xóa.”** Phân biệt received, processing, completed và verified.

**“Vendor gửi ‘Done’ là đủ chứng minh mọi subprocessor đã xử lý.”** Cần biết phạm vi và bằng chứng.

**“Không tìm thấy row có nghĩa chắc chắn đã xóa.”** Có thể query sai ID/tenant hoặc thiếu quyền đọc.

**“Tài khoản đã bị khóa là dữ liệu không còn tồn tại.”** Disable khác delete.

**“Chúng tôi mã hóa dữ liệu nên không cần quyền xóa.”** Mã hóa không tự thay nghĩa vụ xử lý/xóa.

**“Chứng cứ xóa nên lưu toàn bộ hồ sơ gốc để kiểm tra.”** Việc đó tạo thêm bản sao nhạy cảm.

**“Privacy chỉ là trách nhiệm của Legal, còn xóa là việc DBA.”** Cần Product, Data, Security, SRE, Support và Vendor Management phối hợp.

**“Tỷ lệ ticket đóng 100% nghĩa là dữ liệu không tái xuất hiện.”** Cần reconciliation và test restore/replay.

**“Nếu không xóa được ngay thì cứ hứa đã xóa và xử lý sau.”** Không được hứa vượt bằng chứng; phải đáp ứng luật và phản hồi trung thực.

**“Một lỗi xóa luôn là sự cố phải báo theo một thời hạn cố định.”** Nghĩa vụ khác nhau theo luật/hợp đồng và bản chất sự kiện.

## 31. Câu hỏi tự kiểm tra và bài tập thực hành

### 31.1. Câu hỏi nền tảng

1. Phân biệt **xóa logic**, **hard delete ở cấp database** và **media sanitization** bằng ba ví dụ.
2. Vì sao nút “xóa tài khoản vĩnh viễn” có thể gây hiểu nhầm khi hệ thống chỉ đặt **deleted_at**?
3. Một query trả về 0 row sau DELETE có chứng minh dữ liệu không thể khôi phục từ SSD hoặc backup không? Vì sao?
4. MVCC, WAL và CDC có thể giữ lại hoặc tạo bản sao liên quan thế nào sau khi hard delete?
5. Khi nào soft delete có ích cho đồng bộ phân tán và khi nào nó không thể được xem là bước cuối?
6. Một tombstone chỉ chứa user ID có chắc chắn không còn là dữ liệu cá nhân không?
7. Phân biệt masking, pseudonymization, anonymization và crypto-erasure.
8. Vì sao hủy một khóa mã hóa dùng chung cho nhiều khách có thể gây rủi ro?
9. Những vấn đề nào phát sinh từ xóa object trong bucket đang bật versioning?
10. Vì sao xóa một thumbnail không tự xóa ảnh gốc hoặc dữ liệu OCR?
11. Một ứng dụng vừa xóa account tại primary nhưng search index vẫn hiện. Những nguồn nào cần kiểm tra?
12. Tại sao một sự kiện DELETE có thể bị consumer bỏ qua trong CDC?
13. Vì sao một UPSERT version cũ đến muộn có thể tái tạo dữ liệu?
14. Idempotency giúp gì cho workflow xóa có retry?
15. Dữ liệu đã xóa quay lại sau restore vì những nguyên nhân nào? Thiết kế restore guard ra sao?
16. Khi nào một phần dữ liệu có thể có nghĩa vụ giữ và vì sao không đồng nghĩa được giữ mọi dữ liệu?
17. Một người gửi yêu cầu xóa qua email. Tại sao phải xác minh thẩm quyền nhưng không nên thu thêm giấy tờ thừa?
18. Những kết quả **REQUESTED, RECEIVED, COMPLETED_SCOPED và VERIFIED** khác nhau thế nào?
19. Vì sao một kết quả vendor “Done” chưa đủ để tuyên bố xóa mọi subprocessor?
20. Tại sao retention của chứng cứ xóa cũng cần được quản trị?
21. Trong trường hợp SSD hoặc cloud disk, lệnh xóa file khác sanitization như thế nào?
22. Khi thanh lý laptop, ngoài file local còn cần xem những hệ thống và bí mật nào?
23. Vì sao legal hold phải có phạm vi và trigger kết thúc?
24. Một hệ thống data warehouse có thể giữ báo cáo tổng hợp sau khi xóa hồ sơ cá nhân không? Cần đánh giá gì?
25. Tại sao đáp ứng quyền xóa là trách nhiệm nhiều nhóm chứ không chỉ của DBA?
26. Việc dùng dữ liệu synthetic giúp kiểm thử xóa và Privacy by Design như thế nào?
27. Khi nào một thao tác xóa nhầm có thể ảnh hưởng quyền của người khác?
28. Nếu hệ thống không có log tải dữ liệu, có thể kết luận không ai đã truy cập bản ghi bị tái xuất không?
29. Một API trả HTTP 202 cho lệnh xóa có ý nghĩa gì và chưa có ý nghĩa gì?
30. Một kết luận “đã xóa” minh bạch cần nói rõ những phạm vi, bằng chứng và giới hạn nào?

### 31.2. Bài tập A — Tái thiết kế nút “Xóa tài khoản”

**Bối cảnh giả định:** Ứng dụng học tập có bảng **users**, **learning_progress**, **certificates**, **payments**, **support_tickets** và **marketing_events**. Hiện nút “Delete account” chỉ cập nhật **users.is_deleted = true**, nhưng người dùng được thông báo “Dữ liệu của bạn đã biến mất vĩnh viễn”.

**Yêu cầu:**

1. Viết lại các kết quả có thể xảy ra: vô hiệu hóa tài khoản, soft delete, hard delete, xử lý phần giữ có căn cứ.
2. Xác định những bảng và consumer cần kiểm kê, kể cả warehouse/search/CRM/email.
3. Thiết kế kiểm tra tenant/object-level authorization cho yêu cầu xóa.
4. Đề xuất xử lý riêng các chứng từ nếu có nghĩa vụ giữ được xác minh; không tự xóa hoặc giữ toàn bộ.
5. Thiết kế workflow xóa có request ID và kết quả từng đích.
6. Viết phản hồi người dùng thể hiện đúng trạng thái đã xác minh, không hứa tuyệt đối.
7. Xác định những điều kiện khiến không được tiếp tục dùng dữ liệu đã soft delete cho marketing.
8. Thiết kế test account đã xóa không thể khôi phục bằng quyền Support thông thường khi không được phép.

**Tiêu chí đạt:** Nhận diện sai khác giữa lời hứa và thao tác; tách phạm vi, nghĩa vụ, bản sao và kết quả kiểm chứng.

### 31.3. Bài tập B — SQL DELETE và bản sao bị bỏ sót

**Bối cảnh giả định:** Một kỹ sư chạy lệnh xóa account trong relational DB. Database dùng MVCC và có read replica, CDC sang warehouse, Redis cache, search index và backup theo lịch. Kỹ sư gửi báo cáo “đã xóa vật lý dữ liệu khách trên mọi hệ thống”.

**Yêu cầu:**

1. Liệt kê các tầng có thể còn thông tin sau thao tác.
2. Giải thích vì sao row biến mất khỏi query chưa chứng minh sanitization.
3. Đề xuất bản đồ đích và trình tự xử lý.
4. Xác định consumer nào cần deletion event và tombstone.
5. Thiết kế check không trả dữ liệu ở replica, search, cache và warehouse.
6. Xem cơ chế backup/restore guard và retention theo luật.
7. Viết lại một kết luận kỹ thuật có phạm vi, trạng thái và giới hạn.
8. Xác định lỗi nếu job DELETE chưa commit nhưng event đã gửi.

**Tiêu chí đạt:** Không nhầm engine/transaction với hủy vật lý; biết kiểm chứng từng nguồn và xử lý đồng bộ.

### 31.4. Bài tập C — Ngăn dữ liệu tái sinh từ queue

**Bối cảnh giả định:** Consumer nhận các sự kiện:

| Thứ tự đến | Loại | Generation | Ý nghĩa |
| --- | --- | --- | --- |
| 1 | UPSERT | 17 | Hồ sơ cũ |
| 2 | DELETE | 19 | Người dùng đã được xóa |
| 3 | UPSERT | 18 | Sự kiện bị delay |
| 4 | DELETE | 19 | Retry trùng |
| 5 | UPSERT | 16 | Replay từ backup |

**Yêu cầu:**

1. Mô tả trạng thái mong đợi sau từng sự kiện.
2. Viết pseudocode hoặc giải thích cơ chế version/generation.
3. Nêu cách từ chối sự kiện cũ hoặc trùng.
4. Xác định vòng đời tombstone và rủi ro của ID liên kết.
5. Thiết kế test out-of-order, duplicate, retry, DLQ và replay.
6. Xác định cách tạo một resource mới nếu người dùng đăng ký lại hợp lệ.
7. Nêu giới hạn của version nếu event đến từ nhiều nguồn không có thứ tự chung.

**Tiêu chí đạt:** Không cho dữ liệu v18/v16 ghi đè trạng thái xóa v19; có cân nhắc quyền, retention và event provenance.

### 31.5. Bài tập D — Yêu cầu xóa có ngoại lệ lưu giữ

**Bối cảnh giả định:** Người dùng đề nghị xóa dữ liệu cá nhân. Hệ thống chứa lịch sử học, nội dung support, thông tin marketing và một số hóa đơn/chứng từ đang chịu yêu cầu giữ theo luật được chuyên môn xác định.

**Yêu cầu:**

1. Phân loại từng nhóm dữ liệu và mục đích.
2. Xác định phần cần xóa, phần có thể phải giữ và điều cần hỏi Privacy/Legal.
3. Ghi căn cứ, phạm vi và điều kiện kết thúc ngoại lệ.
4. Thiết kế quyền xem chứng từ được giữ riêng với hồ sơ marketing.
5. Xác định cách xóa thông tin không cần trong chứng từ hoặc các bản sao liên quan khi phù hợp.
6. Tạo một mẫu phản hồi trung thực với phần giữ, không nói “mọi dữ liệu đã biến mất”.
7. Đặt trigger khi hết nghĩa vụ giữ để tiếp tục xử lý xóa.
8. Kiểm tra quyền của người khác trong chứng từ/ticket có liên quan.

**Tiêu chí đạt:** Không dùng legal hold hoặc “nghĩa vụ lưu” để hợp thức hóa giữ vô hạn mọi dữ liệu.

### 31.6. Bài tập E — Xử lý backup và khôi phục

**Bối cảnh giả định:** Một môi trường production lưu dữ liệu tài khoản và tiến độ học. Backup hằng ngày nằm ở hệ thống dự phòng; một đợt restore tuần sau phục hồi snapshot cũ trước khi nhiều người yêu cầu xóa. Các job ETL và email vẫn đang chạy.

**Yêu cầu:**

1. Lập bản đồ backup, restore, ETL và email provider.
2. Xác định cách lưu sự kiện xóa với tính toàn vẹn, tối thiểu hóa và quyền phù hợp.
3. Mô tả chuỗi restore trong môi trường cô lập.
4. Tái áp xóa/đính chính/hạn chế thuộc phạm vi trước khi mở hệ thống.
5. Thiết kế cơ chế chặn job cũ hoặc event replay.
6. Xem retention backup và cách xử lý snapshot theo nghĩa vụ.
7. Viết bảng test trên dữ liệu giả cho các tình huống trước/sau restore.
8. Nêu bằng chứng đủ để kết luận hệ thống active sau restore không tái tạo dữ liệu thuộc phạm vi.

**Tiêu chí đạt:** Giải quyết nguy cơ tái tạo chứ không chỉ “xóa lại”, không gán một quy tắc xóa backup phổ quát.

### 31.7. Bài tập F — Thiết kế media sanitization

**Bối cảnh giả định:** Một doanh nghiệp thanh lý 20 laptop SSD, 5 ổ HDD tháo rời, 3 băng backup và vài ổ cloud block storage đã ngừng dùng. Thiết bị có mức nhạy cảm khác nhau; có một HDD đang thuộc phạm vi bảo toàn chứng cứ.

**Yêu cầu:**

1. Phân loại phương tiện, dữ liệu và nghĩa vụ liên quan.
2. Chọn **nhóm phương pháp sanitization** cần xem xét cho từng loại, theo tiêu chuẩn/quy trình được tổ chức phê duyệt.
3. Phân biệt xóa logic file, hard delete trong ứng dụng, secure erase và phá hủy phương tiện.
4. Giải thích vì sao overwrite file không đủ để tự kết luận với SSD.
5. Xác định ai có quyền thực hiện và ai kiểm chứng.
6. Thiết kế hồ sơ asset, phương pháp, kết quả, lỗi và chain of custody.
7. Xem tác vụ với cloud provider dựa trên trách nhiệm chia sẻ, hợp đồng và versioning.
8. Xử lý HDD đang bảo toàn chứng cứ mà không xóa trái thẩm quyền.

**Tiêu chí đạt:** Có phương pháp theo loại phương tiện, dữ liệu, luật/hợp đồng và kiểm chứng; không làm mất dữ liệu cần giữ hoặc xóa thiếu thiết bị.

### 31.8. Bài tập G — Audit vendor báo xóa thành công

**Bối cảnh giả định:** Tổ chức gửi yêu cầu xử lý xóa tới CRM, email provider, AI summarizer và nhà xử lý phụ. Các kết quả trả về:

- CRM: **DONE** nhưng không nêu phạm vi.
- Email provider: **RECEIVED**.
- AI provider: **COMPLETED_SCOPED** với mã report.
- Subprocessor: chưa có phản hồi.

**Yêu cầu:**

1. Phân biệt ý nghĩa của từng trạng thái và điều chưa rõ.
2. Xác định trường hợp nào chưa được coi là verified.
3. Đề nghị bằng chứng ít dữ liệu cá nhân hơn từ từng vendor.
4. Xem quyền/cơ sở của yêu cầu theo từng quan hệ thực tế.
5. Đánh giá dữ liệu còn ở log, prompt, backup hoặc export.
6. Viết một báo cáo nội bộ có phần đã biết/chưa biết.
7. Đề xuất quyết định về trạng thái cuối và phản hồi người dùng theo pháp luật áp dụng.

**Tiêu chí đạt:** Không tự đóng toàn bộ theo một email “Done”; có kiểm soát sự bất định và trách nhiệm của từng bên.

### 31.9. Bài tập nhóm — Hội đồng thiết kế chức năng xóa

Chia vai:

- **Product:** Định nghĩa người dùng muốn xóa gì và hệ quả đối với trải nghiệm.
- **Privacy/Legal:** Thẩm định quyền, mục đích, điều kiện, ngoại lệ và thời hạn.
- **Engineering:** Xây schema, API, event, tombstone, idempotency và test.
- **SRE/Operations:** Kiểm soát backup/restore, DB, media, quyền xóa và logs.
- **Data/Analytics:** Kiểm tra warehouse, data lake, mô hình và dữ liệu dẫn xuất.
- **Vendor owner:** Liệt kê các bên nhận và bằng chứng xử lý.
- **Support:** Soạn thông báo và theo dõi yêu cầu người dùng.
- **Security/Audit:** Xác minh kết quả và tác động của sự cố.

**Tình huống:** Tổ chức dự kiến ra mắt chức năng “Xóa dữ liệu cá nhân” cho một hệ thống học tập có tài khoản, chứng chỉ, thanh toán, CRM, analytics, AI và backup.

Nhóm phải bàn giao:

1. Mô tả mục đích, quyền và phạm vi.
2. Sơ đồ dữ liệu và ma trận đích xóa.
3. Những nơi dùng soft delete và lý do/thời hạn hợp lệ.
4. Những nơi cần hard delete/purge/sanitization.
5. Phần giữ có căn cứ và trách nhiệm đánh giá.
6. Cơ chế event, tombstone, retry, DLQ và restore guard.
7. Kịch bản test trước/sau và tiêu chí “VERIFIED”.
8. Nội dung thông báo rõ ràng, tránh lời hứa “vĩnh viễn” không đủ chứng cứ.
9. Kế hoạch ứng phó dữ liệu tái xuất và chấm dứt vendor.
10. Người có thẩm quyền quyết định và cách giám sát sau release.

### 31.10. Đáp án định hướng

Một phương án đạt yêu cầu không nhất thiết xóa mọi dữ liệu bằng cùng lệnh. Nó phải:

- **Đúng ngữ nghĩa:** Phân biệt disable, hide, soft delete, hard delete và sanitization.
- **Đúng phạm vi:** Phân loại dữ liệu của ai, ở đâu, vì sao, trong nghĩa vụ nào.
- **Đúng quyền:** Có xác minh, thẩm quyền, luật và ngoại lệ cụ thể.
- **Đúng dữ liệu:** Chỉ giữ phần cần/có căn cứ, giảm thông tin dư thừa.
- **Đúng kỹ thuật:** Không bỏ replica/index/cache/warehouse/log/queue/backup/vendor.
- **Đúng phân tán:** Có version, idempotency, retry và chống tái tạo.
- **Đúng phương tiện:** Không áp dụng một công thức xóa file cho mọi SSD/cloud/backup.
- **Đúng chứng cứ:** Phân biệt gửi lệnh, nhận lệnh, xử lý, đối soát và hủy.
- **Đúng Privacy by Design:** Thiết kế khả năng xóa từ khi thu/chia sẻ dữ liệu.
- **Đúng giao tiếp:** Chỉ nói phần đã xác minh, nêu phần giữ hợp lệ và giới hạn có ý nghĩa.

## 32. Kết luận

**Xóa logic và xóa vật lý** là những kỹ thuật khác nhau, giải quyết những bài toán khác nhau. **Xóa logic** đánh dấu dữ liệu không còn hoạt động nhưng có thể vẫn giữ payload và khả năng khôi phục. **Hard delete** loại bản ghi hoặc đối tượng khỏi mô hình lưu trữ đang hoạt động, nhưng không tự chứng minh dữ liệu đã biến mất khỏi MVCC, WAL, replica, cache, index, backup, vendor hay phương tiện vật lý. **Sanitization và crypto-erasure** có mục tiêu giảm khả năng phục hồi ở tầng phương tiện/khóa trong phạm vi thiết kế, cũng không tự xóa mọi bản sao nằm ngoài phạm vi.

Một quy trình xóa đáng tin cậy phải bắt đầu bằng **mục đích, phạm vi dữ liệu, quyền của cá nhân và điều kiện pháp luật thực tế**. Tổ chức cần quyết định phần nào bị ngừng sử dụng, phần nào có thể cần giữ theo ngoại lệ hợp lệ, ai có thẩm quyền và khi nào phải thực thi. Sau đó, việc xóa phải được triển khai xuyên qua **nguồn, bản sao, hệ thống dẫn xuất, queue/CDC, backup/restore, thiết bị và nhà cung cấp**, có cơ chế đối soát kết quả, xử lý lỗi, kiểm thử không tái tạo và bằng chứng tối thiểu.

Trong tinh thần **Privacy by Design**, giải pháp tốt nhất không phải dựa vào một lệnh **DELETE** thật mạnh, mà là **không thu và không chia sẻ dữ liệu dư thừa ngay từ đầu, lập bản đồ vòng đời, đặt retention có căn cứ, phân quyền đúng, thiết kế khả năng xóa và kiểm chứng từ lúc xây sản phẩm**. Giao diện và phản hồi cũng phải trung thực: chỉ xác nhận **đã xóa ở đâu, trong phạm vi nào, phần nào được giữ hợp lệ và điều gì còn cần kiểm chứng**, thay vì dùng lời hứa tuyệt đối không có bằng chứng.

Khi thực hiện được những nguyên tắc đó, **xóa dữ liệu** không còn là một thao tác đơn lẻ của DBA, mà trở thành một năng lực bảo vệ quyền riêng tư của toàn tổ chức, gắn trực tiếp với **mục đích, tối thiểu hóa, minh bạch, chia sẻ có trách nhiệm, lưu giữ có kiểm soát, quyền của chủ thể và khả năng giải trình xuyên suốt vòng đời dữ liệu cá nhân**.
