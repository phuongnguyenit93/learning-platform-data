# Phân biệt xóa dữ liệu với đáp ứng chính sách lưu giữ và quyền riêng tư

Một khách hàng đóng tài khoản và yêu cầu cửa hàng xóa thông tin cá nhân. Nhóm phát triển chạy lệnh `DELETE FROM customers`, thấy hàng trong bảng khách hàng biến mất rồi thông báo đã hoàn tất. Nhưng email vẫn còn trong hệ thống gửi thư, địa chỉ giao hàng vẫn nằm trong đơn cũ, dữ liệu phân tích vẫn chứa mã khách hàng, bản sao lưu vẫn giữ bản ghi và nhật ký ứng dụng vẫn ghi email ở dạng rõ.

Một tình huống khác: bộ phận vận hành muốn xóa toàn bộ hóa đơn cũ để giảm dung lượng. Tuy nhiên, một số hóa đơn phải được lưu theo nghĩa vụ kế toán, thuế hoặc hợp đồng; một số khác đã hết thời hạn lưu giữ và không còn mục đích hợp lệ để giữ.

Hai tình huống cho thấy **xóa một hàng trong cơ sở dữ liệu, tuân thủ chính sách lưu giữ và đáp ứng quyền riêng tư là ba việc có liên quan nhưng không đồng nhất**. Một thao tác SQL có thể xóa bản ghi khỏi một bảng mà chưa loại bỏ dữ liệu khỏi các hệ thống khác. Ngược lại, một yêu cầu xóa dữ liệu cá nhân cũng không nhất thiết có nghĩa phải xóa mọi bản ghi nghiệp vụ đang phải lưu theo quy định hoặc cần thiết để bảo vệ quyền lợi hợp pháp.

Bài học thuộc chương **Bảo mật dữ liệu** của module `DATABASE_FUNDAMENTALS`. Ta sẽ học cách phân loại dữ liệu, xác định thời hạn lưu giữ, phân biệt hard delete và soft delete, xử lý yêu cầu quyền riêng tư, quản lý legal hold, theo dõi dữ liệu dẫn xuất và bản sao, rồi thiết kế quy trình xóa có thể kiểm tra và chứng minh.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt xóa vật lý, xóa logic, ẩn danh, giả danh và hạn chế xử lý dữ liệu.
- Giải thích vì sao `DELETE` khỏi một bảng chưa chứng minh dữ liệu đã được xóa khỏi toàn hệ thống.
- Xây dựng chính sách lưu giữ dựa trên mục đích, loại dữ liệu, nghĩa vụ và thời hạn.
- Nhận diện trường hợp cần lưu giữ, trường hợp phải xóa và trường hợp đang có legal hold.
- Mô tả quy trình tiếp nhận, xác minh, đánh giá và thực hiện yêu cầu quyền riêng tư.
- Thiết kế schema và quy trình SQL để xóa hoặc ẩn danh dữ liệu có kiểm soát.
- Xử lý dữ liệu trong replica, cache, log, search index, data warehouse, backup và hệ thống bên thứ ba.
- Giải thích giới hạn của soft delete, tombstone và cryptographic erasure.
- Thiết kế audit trail tối thiểu, phân quyền và kiểm thử để chứng minh việc xử lý đã hoàn tất.
- Tránh giữ dữ liệu vô thời hạn hoặc xóa dữ liệu đang cần thiết mà không đánh giá nghĩa vụ liên quan.

## 2. Ba câu hỏi phải tách biệt

### 2.1. Xóa dữ liệu: bản ghi còn tồn tại ở đâu?

Xóa dữ liệu là hành động loại bỏ hoặc làm cho dữ liệu không còn có thể được truy cập, sử dụng hay liên kết với một cá nhân theo mục tiêu đã xác định.

Cần phân biệt các mức:

- Xóa một hàng khỏi bảng chính.
- Xóa các hàng liên quan và dữ liệu phụ thuộc.
- Xóa bản sao trong cache, search index, replica và hệ thống tích hợp.
- Xóa hoặc làm hết hạn dữ liệu trong backup theo chính sách.
- Ẩn danh dữ liệu để không còn nhận diện được cá nhân bằng phương tiện hợp lý.
- Thu hồi khả năng truy cập hoặc giải mã khi chưa thể xóa ngay bản lưu vật lý.

Không phải mọi mức đều diễn ra trong cùng một transaction SQL.

### 2.2. Lưu giữ dữ liệu: còn lý do nào để tiếp tục giữ?

**Chính sách lưu giữ (retention policy)** xác định dữ liệu nào được giữ, vì mục đích gì, trong bao lâu, ai được truy cập và điều gì xảy ra khi hết hạn.

Ví dụ:

| Loại dữ liệu | Mục đích có thể có | Quy tắc cần xác định |
|---|---|---|
| Hồ sơ tài khoản | Cung cấp dịch vụ, xác thực, hỗ trợ | Giữ trong thời gian tài khoản hoạt động và thời gian cần thiết sau khi đóng. |
| Đơn hàng | Thực hiện hợp đồng, bảo hành, xử lý tranh chấp | Giữ theo thời hạn nghiệp vụ và nghĩa vụ áp dụng. |
| Hóa đơn/chứng từ | Kế toán, thuế, kiểm toán | Giữ theo quy định của loại chứng từ và khu vực áp dụng. |
| Nhật ký bảo mật | Phát hiện xâm nhập, điều tra sự cố | Giữ đủ để phát hiện/điều tra, giới hạn quyền truy cập. |
| Dữ liệu phân tích | Thống kê xu hướng | Chỉ giữ định danh cá nhân nếu thực sự cần; cân nhắc tổng hợp hoặc ẩn danh. |
| Dữ liệu phiên tạm | Duy trì phiên làm việc | TTL ngắn, tự động hết hạn. |

Thời hạn cụ thể phải được xác định theo mục đích, loại hồ sơ, hợp đồng và pháp luật áp dụng. Không có một con số duy nhất phù hợp với mọi bảng.

### 2.3. Quyền riêng tư: cá nhân có thể yêu cầu điều gì?

Quyền riêng tư có thể bao gồm quyền truy cập, biết cách sử dụng, sửa, xóa, hạn chế xử lý, phản đối hoặc chuyển dữ liệu tùy pháp luật và hoàn cảnh. Phạm vi quyền, ngoại lệ và thời hạn phản hồi khác nhau theo khu vực, loại dữ liệu và căn cứ xử lý.

Một yêu cầu xóa cần được đánh giá:

- Người yêu cầu có phải chủ thể dữ liệu hoặc người đại diện hợp lệ không?
- Dữ liệu nào liên quan tới họ?
- Dữ liệu được xử lý cho mục đích nào?
- Có nghĩa vụ lưu giữ hoặc căn cứ hợp lệ để tiếp tục giữ một phần không?
- Có thể xóa, ẩn danh, hạn chế xử lý hay phải giải thích ngoại lệ?
- Các hệ thống nhận dữ liệu có thể được thông báo và xác nhận hoàn tất không?

**Không nên mặc định mọi yêu cầu xóa đều phải xóa toàn bộ ngay lập tức; cũng không được dùng lý do “có thể cần sau này” để giữ dữ liệu vô thời hạn.** Phải có đánh giá, căn cứ và thời hạn rõ ràng.

## 3. Vòng đời dữ liệu và nguyên tắc lưu giữ

Một vòng đời dữ liệu điển hình:

```mermaid
flowchart LR
    A["Thu thập"] --> B["Sử dụng"]
    B --> C["Lưu trữ và chia sẻ có kiểm soát"]
    C --> D{"Còn mục đích hoặc nghĩa vụ?"}
    D -->|"Có"| E["Tiếp tục giữ trong phạm vi cần thiết"]
    E --> D
    D -->|"Không"| F["Xóa hoặc ẩn danh"]
    F --> G["Xác minh và ghi nhận kết quả"]
```

### 3.1. Thu thập tối thiểu ngay từ đầu

Cách dễ nhất để giảm gánh nặng xóa là không thu thập dữ liệu không cần thiết:

- Chỉ yêu cầu trường thông tin phục vụ mục đích đã xác định.
- Không sao chép dữ liệu cá nhân sang bảng/log khác nếu không có nhu cầu.
- Dùng mã tham chiếu thay cho email hoặc số điện thoại trong log kỹ thuật.
- Giới hạn dữ liệu đưa vào analytics và môi trường thử nghiệm.
- Xác định chủ sở hữu dữ liệu và hệ thống nhận dữ liệu ngay khi thiết kế.

Dữ liệu chưa từng thu thập sẽ không cần tìm kiếm và xóa về sau.

### 3.2. Gắn mục đích và thời hạn với loại dữ liệu

Không nên chỉ có một trường `created_at` rồi tự suy ra mọi dữ liệu phải xóa sau một số ngày. Cần biết:

- Nhóm dữ liệu và mức nhạy cảm.
- Mục đích xử lý.
- Căn cứ lưu giữ.
- Ngày bắt đầu tính thời hạn.
- Ngày hết hạn dự kiến.
- Ngoại lệ đang áp dụng.
- Quy trình xóa hoặc ẩn danh.
- Hệ thống và bên nhận có bản sao.

Thời hạn có thể tính từ ngày tạo, ngày kết thúc hợp đồng, ngày đóng tài khoản, ngày phát sinh chứng từ hoặc một mốc khác do chính sách quy định. Mốc tính phải được ghi rõ.

### 3.3. Retention schedule

Một retention schedule là bảng quy tắc vận hành. Ví dụ minh họa:

| Data class | Retention trigger | Hết hạn thì làm gì? | Ngoại lệ |
|---|---|---|---|
| Session tạm | Thời điểm hết phiên | Xóa tự động | Điều tra sự cố có phê duyệt |
| Giỏ hàng chưa đặt | Lần hoạt động cuối | Xóa hoặc tổng hợp | Tranh chấp hỗ trợ |
| Hồ sơ tài khoản | Ngày đóng tài khoản | Xóa trường không còn cần; giữ phần có căn cứ | Nghĩa vụ pháp lý |
| Đơn hàng | Ngày hoàn tất | Giữ hồ sơ nghiệp vụ trong thời hạn xác định; xóa/ẩn danh trường dư thừa | Bảo hành, tranh chấp |
| Nhật ký truy cập | Ngày ghi log | Xóa theo vòng đời log | Sự cố bảo mật đang điều tra |
| Dữ liệu phân tích | Ngày nạp hoặc kỳ báo cáo | Tổng hợp, ẩn danh hoặc xóa | Nhu cầu thống kê có căn cứ |

Bảng phải có chủ sở hữu, phiên bản, ngày hiệu lực và quy trình phê duyệt. Đây là ví dụ về cấu trúc chính sách, không phải thời hạn pháp lý mặc định.

## 4. Phân loại các phương pháp xóa và biến đổi dữ liệu

### 4.1. Hard delete — xóa hàng ở tầng ứng dụng/database

Ví dụ:

```sql
DELETE FROM customer_sessions
WHERE customer_id = :customer_id;
```

Hàng bị loại khỏi tập dữ liệu truy vấn thông thường. Tuy nhiên, điều này không đồng nghĩa byte cũ lập tức bị ghi đè trên thiết bị hoặc mọi bản sao đã biến mất.

DBMS có thể ghi thông tin vào WAL/transaction log, giữ phiên bản cũ cho MVCC, ghi audit event hoặc truyền thay đổi sang replica. Backup cũ cũng có thể còn bản ghi.

### 4.2. Soft delete — đánh dấu đã xóa

Ví dụ:

```sql
ALTER TABLE customer_profiles
ADD COLUMN deleted_at TIMESTAMP NULL;
```

Khi người dùng yêu cầu xóa:

```sql
UPDATE customer_profiles
SET deleted_at = CURRENT_TIMESTAMP
WHERE customer_id = :customer_id
  AND deleted_at IS NULL;
```

Ứng dụng lọc `deleted_at IS NULL` khi hiển thị hồ sơ.

Soft delete hữu ích cho khôi phục thao tác nhầm, quy trình phê duyệt hoặc giữ trạng thái nghiệp vụ. Nhưng dữ liệu vẫn còn trong bảng, index, backup và có thể vẫn bị truy cập qua truy vấn không lọc điều kiện.

**Soft delete không tự đáp ứng yêu cầu xóa dữ liệu cá nhân.** Nếu chính sách yêu cầu loại bỏ dữ liệu, cần có bước xóa/ẩn danh cuối cùng và thời hạn cụ thể cho trạng thái soft-deleted.

### 4.3. Anonymization — ẩn danh

Ẩn danh biến đổi dữ liệu sao cho cá nhân không còn có thể được nhận diện bằng phương tiện hợp lý trong bối cảnh sử dụng và dữ liệu phụ trợ có thể kết hợp.

Ví dụ, thay vì giữ từng địa chỉ khách hàng trong báo cáo, hệ thống chỉ giữ tổng số đơn theo khu vực rộng và tháng.

Ẩn danh tốt cần đánh giá:

- Có thể tái nhận diện qua tổ hợp thuộc tính hiếm không?
- Có bảng tra cứu hoặc khóa nối ngược không?
- Dữ liệu công khai khác có thể ghép lại không?
- Nhóm quá nhỏ có làm lộ cá nhân không?
- Người nhận dữ liệu có thêm thông tin mà bên phát hành không có không?

Thay email bằng một giá trị băm không tự động tạo dữ liệu ẩn danh. Email có không gian giá trị dễ đoán; người khác có thể thử băm danh sách email và so sánh.

### 4.4. Pseudonymization — giả danh

Giả danh thay định danh trực tiếp bằng một mã khác, nhưng vẫn có thể liên kết lại thông qua bảng ánh xạ hoặc thông tin bổ sung được giữ riêng.

Ví dụ:

```text
customer_id = 101
email = person@example.test

Sau giả danh:
subject_token = "SUBJ-8f31..."
email = [được tách hoặc xóa theo mục đích]
Bảng ánh xạ token -> customer_id được kiểm soát riêng
```

Giả danh giúp giảm việc lộ định danh trong môi trường phân tích/test, nhưng dữ liệu vẫn có thể là dữ liệu cá nhân nếu còn khả năng liên kết trở lại. Bảng ánh xạ phải có phân quyền, mã hóa, audit và thời hạn riêng.

### 4.5. Restrict processing — hạn chế xử lý

Trong một số tình huống, thay vì xóa ngay, tổ chức có thể phải tạm ngừng một số cách sử dụng trong khi xác minh yêu cầu, giải quyết tranh chấp hoặc giữ dữ liệu theo nghĩa vụ.

Có thể triển khai bằng trạng thái hạn chế xử lý, cờ cấm dùng cho marketing/profiling, chặn luồng chia sẻ tới hệ thống không cần thiết, chỉ cho phép nhóm được ủy quyền truy cập phục vụ mục đích ngoại lệ, và ghi thời điểm bắt đầu, lý do, người phê duyệt cùng thời điểm xem xét lại.

Hạn chế xử lý không có nghĩa dữ liệu được tự do giữ vô thời hạn. Cần có lý do, phạm vi và mốc đánh giá.

### 4.6. Cryptographic erasure — vô hiệu hóa khóa giải mã

Nếu dữ liệu được mã hóa bằng khóa riêng cho từng cá nhân hoặc nhóm dữ liệu, hủy khóa có thể khiến bản mã còn lại không thể giải mã bằng phương tiện được thiết kế.

Cách này đôi khi được gọi là cryptographic erasure. Nó chỉ đáng tin khi:

- Dữ liệu đã được mã hóa ngay từ đầu bằng khóa phù hợp.
- Khóa không bị sao chép ở nơi khác.
- Backup, escrow, cache và hệ thống phụ không giữ bản khóa có thể dùng lại.
- Thuật toán và quản lý khóa đáp ứng yêu cầu bảo mật.
- Việc hủy khóa được thực hiện và ghi nhận có kiểm soát.

Hủy một khóa dùng chung cho nhiều khách hàng có thể làm mất dữ liệu của cả nhóm. Hủy khóa không thay thế việc xử lý metadata, log hoặc bản rõ đã được xuất ra nơi khác.

## 5. Xóa một hàng không có nghĩa dữ liệu biến mất khỏi toàn hệ thống

Dữ liệu của một khách hàng có thể xuất hiện ở nhiều nơi:

```mermaid
flowchart TD
    A["Hồ sơ khách hàng"] --> B["Đơn hàng / hóa đơn"]
    A --> C["Địa chỉ / liên hệ"]
    A --> D["Search index"]
    A --> E["Cache / session"]
    A --> F["Data warehouse / lake"]
    A --> G["Log / event stream"]
    A --> H["Replica"]
    A --> I["Backup"]
    A --> J["Nhà cung cấp bên ngoài"]
    K["Yêu cầu xóa / hết hạn"] --> L["Điều phối theo data inventory"]
    L --> B
    L --> C
    L --> D
    L --> E
    L --> F
    L --> G
    L --> H
    L --> I
    L --> J
```

### 5.1. Quan hệ giữa bảng và foreign key

Một khách hàng có thể được tham chiếu bởi đơn hàng, thanh toán, địa chỉ và ticket hỗ trợ. Xóa hàng cha có thể bị từ chối do foreign key, xóa hàng con nếu dùng `ON DELETE CASCADE`, đặt khóa ngoại thành NULL nếu schema cho phép và dùng `SET NULL`, hoặc cần quy trình nghiệp vụ riêng để giữ hồ sơ giao dịch nhưng loại bỏ thông tin nhận diện không cần thiết.

Không chọn `ON DELETE CASCADE` chỉ để lệnh xóa chạy dễ hơn. Cascade có thể xóa chứng từ hoặc lịch sử phải lưu; cũng có thể bỏ sót dữ liệu nằm ngoài quan hệ FK.

### 5.2. Cache và session

Cache có thể giữ email, tên, địa chỉ hoặc token sau khi bảng chính đã xóa. Cần xác định key cache theo customer ID, invalidate hoặc xóa các key liên quan, xử lý cache phân tán, đặt TTL phù hợp làm lớp bảo vệ bổ sung, và tránh ghi lại dữ liệu đã xóa từ cache cũ hoặc event bị phát lại.

TTL chỉ giới hạn thời gian tồn tại; nó không chứng minh đã xóa ngay khi yêu cầu được chấp nhận.

### 5.3. Search index

Search engine thường có bản sao tài liệu riêng. Xóa ở database chính không tự xóa document đã index. Cần gửi lệnh xóa theo document ID, chờ xác nhận theo semantics của search engine và kiểm tra truy vấn tìm kiếm không còn trả bản ghi.

### 5.4. Event stream và consumer

Event bất biến có thể đã được phát vào broker và được nhiều consumer lưu lại. Không phải lúc nào cũng có thể xóa event gốc khỏi log ngay. Có thể cần ghi sự kiện xóa/tombstone, thông báo consumer xóa bản sao, theo dõi consumer lag và xác nhận xử lý, ngăn consumer cũ tái tạo dữ liệu từ event lịch sử sau khi xóa, và áp dụng retention cho topic/log cùng bản lưu downstream.

Tombstone là tín hiệu rằng một key đã bị xóa trong hệ thống xử lý sự kiện; nó không tự xóa mọi bản sao hoặc dữ liệu đã xuất ra ngoài.

## 6. Chính sách lưu giữ và legal hold

### 6.1. Retention không phải “giữ càng lâu càng tốt”

Giữ dữ liệu quá lâu làm tăng rủi ro rò rỉ và phạm vi ảnh hưởng khi có sự cố, chi phí lưu trữ/backup/index, số hệ thống phải xử lý khi có yêu cầu xóa, khó khăn trong việc chứng minh mục đích và rủi ro dữ liệu cũ bị dùng sai mục đích.

Nguyên tắc **storage limitation** yêu cầu không giữ dữ liệu nhận diện cá nhân lâu hơn mức cần thiết cho mục đích hợp lệ, trừ trường hợp có căn cứ khác cho phép hoặc yêu cầu lưu giữ.

### 6.2. Legal hold — tạm dừng xóa vì nghĩa vụ hoặc tranh chấp

Legal hold là trạng thái bảo toàn dữ liệu liên quan đến một cuộc điều tra, tranh chấp, kiểm toán hoặc nghĩa vụ pháp lý cụ thể.

Ví dụ: một khách hàng yêu cầu xóa hồ sơ, nhưng hóa đơn của giao dịch đang là chứng cứ trong tranh chấp chưa kết thúc. Tổ chức có thể cần giữ phần hồ sơ liên quan theo căn cứ áp dụng, trong khi xóa hoặc hạn chế các trường không cần thiết khác.

Legal hold cần:

- Phạm vi dữ liệu và chủ thể rõ ràng.
- Lý do và căn cứ được phê duyệt.
- Người chịu trách nhiệm.
- Ngày bắt đầu và sự kiện kết thúc.
- Quyền truy cập giới hạn.
- Lịch rà soát định kỳ.
- Quy trình gỡ hold và tiếp tục xóa khi điều kiện không còn.

Không nên dùng hold chung chung cho toàn bộ dữ liệu khách hàng nếu chỉ một phần hồ sơ có liên quan.

### 6.3. Tách dữ liệu phải giữ khỏi dữ liệu không cần giữ

Một đơn hàng có thể cần lưu mã đơn, ngày, số tiền, thuế và thông tin chứng từ. Nhưng không nhất thiết phải giữ mọi dữ liệu tài khoản như ảnh đại diện, lịch sử marketing hoặc ghi chú hỗ trợ.

Thiết kế tốt có thể tách dữ liệu tài khoản và hồ sơ liên hệ, dữ liệu giao dịch/chứng từ, dữ liệu xác thực/bảo mật, và dữ liệu marketing/analytics.

Khi có yêu cầu xóa, chỉ phần có căn cứ tiếp tục giữ mới được bảo toàn; phần không còn cần phải được xóa hoặc ẩn danh theo quy trình.

### 6.4. Không tái sử dụng dữ liệu lưu vì mục đích khác

Nếu giữ một chứng từ vì nghĩa vụ kế toán, điều đó không tự động cho phép dùng email hoặc số điện thoại trong chứng từ để gửi quảng cáo. Mỗi mục đích xử lý cần được đánh giá riêng. Dữ liệu bị giới hạn có thể cần được đánh dấu để các ứng dụng không dùng ngoài mục đích lưu giữ.

## 7. Xử lý yêu cầu quyền riêng tư theo quy trình

### 7.1. Các bước từ tiếp nhận đến hoàn tất

Một quy trình thực tế có thể gồm:

1. **Tiếp nhận:** ghi nhận yêu cầu, thời điểm, kênh và loại quyền được yêu cầu.
2. **Xác minh danh tính/đại diện:** dùng mức xác minh tương xứng, không thu thập thêm dữ liệu nhạy cảm quá mức.
3. **Xác định phạm vi:** chủ thể, tenant, tài khoản, định danh cũ, hệ thống và bên nhận dữ liệu.
4. **Tìm kiếm:** tra data inventory, schema, mapping ID, log và hệ thống downstream được phép.
5. **Đánh giá căn cứ:** xác định phần phải xóa, phần cần giữ, legal hold và ngoại lệ.
6. **Lập kế hoạch:** xác định thao tác cho từng hệ thống, người thực hiện và thời hạn.
7. **Thực hiện:** xóa, ẩn danh, hạn chế hoặc bảo toàn theo quyết định.
8. **Xác minh:** kiểm tra các hệ thống đã xử lý và các bản sao có thể truy cập.
9. **Thông báo bên nhận:** nếu dữ liệu đã chia sẻ, gửi yêu cầu phù hợp tới processor/recipient theo nghĩa vụ và hợp đồng.
10. **Phản hồi:** giải thích kết quả, phần đã xử lý, phần được giữ và lý do ở mức phù hợp.
11. **Lưu audit:** giữ bằng chứng tối thiểu về quy trình mà không tạo thêm một bản sao dữ liệu cá nhân không cần thiết.
12. **Đóng yêu cầu:** chỉ khi trạng thái và ngoại lệ đã được ghi nhận; các backup chưa hết hạn cần có lịch xử lý tiếp.

### 7.2. Xác minh danh tính phải cân bằng

Nếu xác minh quá yếu, kẻ khác có thể yêu cầu xóa dữ liệu của nạn nhân. Nếu yêu cầu quá nhiều giấy tờ, chính quy trình xóa lại thu thập thêm dữ liệu nhạy cảm.

Hãy chọn thông tin xác minh tương xứng với rủi ro và dữ liệu đang nắm giữ. Tránh yêu cầu người dùng gửi lại toàn bộ số định danh hoặc giấy tờ nếu có cách xác minh ít xâm lấn hơn.

### 7.3. Kết quả có thể không phải “xóa tất cả”

| Trạng thái | Ý nghĩa |
|---|---|
| Completed deletion | Dữ liệu trong phạm vi có thể xóa đã được xóa theo quy trình. |
| Anonymized | Dữ liệu được biến đổi để không còn nhận diện cá nhân theo đánh giá đã thực hiện. |
| Restricted | Dữ liệu tạm thời bị giới hạn xử lý. |
| Partially retained | Một phần được giữ vì căn cứ/nghĩa vụ cụ thể; phần còn lại được xóa. |
| On legal hold | Phần liên quan được bảo toàn đến khi hold được gỡ. |
| Rejected/Unable to verify | Không thể thực hiện vì thiếu xác minh hoặc không đáp ứng điều kiện; cần nêu lý do và hướng xử lý theo chính sách. |
| Pending downstream | Đang chờ hệ thống nhận hoặc nhà cung cấp xác nhận. |
| Backup expiry pending | Bản backup bất biến còn trong thời hạn; đã có biện pháp ngăn khôi phục làm dữ liệu sống lại và có ngày hết hạn dự kiến. |

Không được báo “đã xóa hoàn toàn” nếu vẫn còn bản sao mà quy trình chưa xử lý hoặc chưa mô tả ngoại lệ.

## 8. Mô hình dữ liệu hỗ trợ retention và xóa

### 8.1. Lưu metadata về mục đích và thời hạn

Ví dụ bảng quản lý yêu cầu xử lý dữ liệu:

```sql
CREATE TABLE privacy_requests (
    request_id BIGINT PRIMARY KEY,
    subject_ref VARCHAR(128) NOT NULL,
    request_type VARCHAR(30) NOT NULL,
    status VARCHAR(24) NOT NULL,
    received_at TIMESTAMP NOT NULL,
    due_at TIMESTAMP,
    completed_at TIMESTAMP,
    decision_code VARCHAR(40),
    decision_note VARCHAR(500)
);
```

`subject_ref` nên là định danh nội bộ có kiểm soát. Không đưa toàn bộ email, số giấy tờ hoặc payload nhạy cảm vào bảng audit nếu không cần. Quyền truy cập bảng này phải hạn chế.

### 8.2. Bảng hold và retention rule

Ví dụ mô hình khái niệm:

```sql
CREATE TABLE retention_rules (
    rule_id BIGINT PRIMARY KEY,
    data_class VARCHAR(80) NOT NULL,
    purpose_code VARCHAR(80) NOT NULL,
    retention_days INTEGER,
    action_after_expiry VARCHAR(20) NOT NULL,
    effective_from DATE NOT NULL,
    effective_to DATE
);

CREATE TABLE data_holds (
    hold_id BIGINT PRIMARY KEY,
    subject_ref VARCHAR(128) NOT NULL,
    data_class VARCHAR(80) NOT NULL,
    reason_code VARCHAR(40) NOT NULL,
    approved_by VARCHAR(128) NOT NULL,
    started_at TIMESTAMP NOT NULL,
    review_at TIMESTAMP NOT NULL,
    released_at TIMESTAMP
);
```

Đây là schema minh họa, không phải bộ quy tắc pháp lý hoàn chỉnh. Trong hệ thống lớn, retention rule có thể theo loại hồ sơ, khu vực, căn cứ, mốc tính, ngoại lệ và phiên bản chính sách. `retention_days` không đủ để biểu diễn mọi trường hợp; đôi khi cần `retention_anchor`, `retention_until` và lịch sử quyết định.

### 8.3. Không để ứng dụng tự đoán ngày hết hạn

Ngày hết hạn nên được tính theo quy tắc đã phê duyệt và lưu hoặc tái tính một cách có thể kiểm tra. Cần xác định múi giờ/lịch ngày, ngày bắt đầu tính thời hạn, xử lý dữ liệu được gia hạn hoặc sửa đổi, legal hold có tạm dừng đồng hồ không, quy tắc mới có áp dụng hồi tố không và hệ thống nào là nguồn quyết định.

Không để mỗi microservice tự hardcode một số ngày khác nhau.

## 9. SQL xóa dữ liệu có kiểm soát

### 9.1. Lập kế hoạch trước khi xóa

Trước khi chạy DML:

- Xác định đúng chủ thể và tenant.
- Liệt kê các bảng liên quan.
- Kiểm tra foreign key và cascade.
- Kiểm tra legal hold/retention.
- Xác định dữ liệu cần giữ hoặc ẩn danh.
- Xem số hàng dự kiến bị tác động.
- Có backup/khả năng phục hồi phù hợp với quy trình.
- Thực hiện theo batch nếu khối lượng lớn.

### 9.2. Kiểm tra phạm vi bằng SELECT

```sql
SELECT customer_id, status, created_at
FROM customer_profiles
WHERE customer_id = :customer_id;
```

Đếm và xác định các bản ghi liên quan:

```sql
SELECT COUNT(*)
FROM orders
WHERE customer_id = :customer_id;
```

Đây chỉ là bước kiểm tra phạm vi. Trong môi trường có ghi đồng thời, dữ liệu có thể thay đổi giữa SELECT và DELETE. Cần transaction, khóa hoặc điều kiện phù hợp để đảm bảo thao tác cuối cùng đúng với quyết định.

### 9.3. Transaction và điều kiện cụ thể

Ví dụ khái niệm:

```sql
BEGIN;

-- Đánh dấu yêu cầu đã được phê duyệt trong bảng điều phối.
UPDATE privacy_requests
SET status = 'PROCESSING'
WHERE request_id = :request_id
  AND status = 'APPROVED';

-- Chỉ tiếp tục khi đúng một request chuyển trạng thái.
-- Kiểm tra legal hold và phạm vi đã xác định.
-- Xóa hoặc ẩn danh các bảng trong cùng transaction
-- nếu chúng nằm trong cùng DBMS và cùng ranh giới giao dịch.

COMMIT;
```

Không dùng ví dụ này như script chung để xóa toàn bộ dữ liệu. Cần thiết kế thứ tự và phạm vi theo schema thực tế. Nếu một thao tác thất bại, rollback phần thay đổi trong transaction; các hệ thống bên ngoài được xử lý qua workflow riêng.

### 9.4. Xóa theo batch

Với bảng rất lớn, xóa một lần có thể tạo transaction log/WAL lớn, giữ khóa lâu, tăng replication lag và ảnh hưởng workload. Có thể xóa theo batch có checkpoint tiến độ:

```sql
DELETE FROM expired_sessions
WHERE session_id IN (
    SELECT session_id
    FROM expired_sessions
    WHERE expires_at < :cutoff
    ORDER BY expires_at
    FETCH FIRST 500 ROWS ONLY
);
```

Cú pháp giới hạn hàng trong subquery khác nhau theo DBMS; đây là minh họa ý tưởng. Batch cần điều kiện ổn định và index phù hợp, transaction ngắn, lưu tiến độ, không bỏ sót hàng phát sinh trong lúc chạy, giám sát log/lock/replication lag và kiểm tra kết quả.

Không chọn batch size cố định mà không đo trên dữ liệu và hạ tầng thực tế.

## 10. Soft delete cần được quản trị như trạng thái, không phải kết quả cuối

### 10.1. Các câu hỏi phải trả lời

Nếu schema dùng `deleted_at`, cần xác định ai được đánh dấu xóa, có thể khôi phục trong bao lâu, sau bao lâu sẽ hard delete hoặc anonymize, query nào mặc định loại bản ghi đã xóa, unique constraint có tính cả hàng đã xóa không, dữ liệu liên quan được xử lý thế nào, backup giữ bao lâu và có được dùng dữ liệu đó cho analytics/marketing không.

### 10.2. Unique constraint và soft delete

Giả sử email phải duy nhất trong các hồ sơ đang hoạt động. Một unique constraint đơn giản trên `email` có thể ngăn tạo lại tài khoản sau khi hàng cũ được soft delete. Một số DBMS hỗ trợ filtered/partial unique index:

```sql
-- PostgreSQL: chỉ email của hồ sơ chưa xóa phải duy nhất.
CREATE UNIQUE INDEX uq_active_customer_email
ON customer_profiles (email)
WHERE deleted_at IS NULL;
```

DBMS khác có cú pháp/khả năng khác. Cần đánh giá cả trường hợp email được thay đổi, tái sử dụng và nguy cơ tài khoản cũ được khôi phục.

### 10.3. Tránh “xóa” nhưng vẫn cho mọi truy vấn đọc

Một view hoặc repository mặc định lọc hàng đã xóa giúp giảm lỗi ứng dụng, nhưng không thay thế phân quyền. Người dùng có quyền truy cập bảng gốc vẫn có thể bỏ qua view. Cần quyền DBMS, row-level security hoặc lớp kiểm soát phù hợp nếu dữ liệu soft-deleted nhạy cảm.

## 11. Xóa và ẩn danh dữ liệu dẫn xuất

### 11.1. Data warehouse và lake

Dữ liệu có thể được sao chép vào kho phân tích qua ETL/ELT. Khi chủ thể yêu cầu xóa, cần biết bản ghi nguồn nào đã được nạp, bảng dimension/fact nào chứa định danh, snapshot và materialized view nào cần refresh, data mart hoặc file export nào đã phát hành, và dataset thử nghiệm có bản sao dữ liệu thật không.

Nếu báo cáo chỉ cần số liệu tổng hợp, có thể giữ kết quả đã ẩn danh phù hợp. Nhưng dữ liệu cấp dòng còn định danh hoặc có thể liên kết ngược cần được xử lý theo chính sách.

### 11.2. Materialized view và bản trích xuất

Xóa bảng nguồn không tự cập nhật mọi bản trích xuất. Cần refresh, rebuild hoặc phát lệnh xóa tới các bảng dẫn xuất. Với file CSV/Parquet đã xuất, phải có inventory nơi lưu, người nhận, retention và quy trình xóa.

### 11.3. Dữ liệu huấn luyện, mô hình và sản phẩm suy diễn

Nếu dữ liệu được đưa vào hệ thống phân tích hoặc mô hình, việc xóa hàng nguồn không tự động loại bỏ mọi ảnh hưởng đã học hoặc mọi đặc trưng đã tạo. Tổ chức cần chính sách riêng cho nguồn dữ liệu, dataset snapshot, feature store và quy trình cập nhật/xóa khi có thể áp dụng.

Không hứa có thể “xóa một cá nhân khỏi mọi mô hình” chỉ bằng một câu SQL. Cần đánh giá loại hệ thống, khả năng truy xuất nguồn, phương pháp kỹ thuật và nghĩa vụ áp dụng.

## 12. Backup, WAL và bản sao bất biến

### 12.1. Vì sao backup có thể còn dữ liệu đã xóa?

Backup thường là ảnh chụp tại thời điểm trước khi yêu cầu xóa. Sau khi xóa ở database đang hoạt động, bản backup cũ vẫn có thể chứa dữ liệu đó cho đến khi hết hạn hoặc bị thay thế theo lịch retention.

Điều này không nhất thiết là lỗi nếu backup được quản lý đúng, có quyền truy cập nghiêm ngặt, mục đích khôi phục hợp lệ và thời hạn rõ ràng. Nhưng không được bỏ qua backup khi đánh giá toàn bộ vòng đời dữ liệu.

### 12.2. Nguy cơ dữ liệu “sống lại” sau restore

1. Khách yêu cầu xóa.
2. Database chính xóa dữ liệu.
3. Một tháng sau hệ thống restore backup cũ.
4. Bản ghi khách hàng xuất hiện trở lại.
5. Ứng dụng tiếp tục sử dụng dữ liệu như bình thường.

Cần thiết kế để việc restore không vô tình khôi phục dữ liệu đã được xóa hợp lệ. Có thể dùng deletion ledger/tombstone tách biệt, được bảo vệ và lưu lâu hơn theo chính sách; sau restore, áp dụng lại các yêu cầu xóa đã hoàn tất trước khi mở dịch vụ.

### 12.3. Deletion ledger và replay sau restore

Một deletion ledger có thể lưu định danh nội bộ/token, phạm vi, thời điểm xóa, phiên bản quy tắc và trạng thái đồng bộ. Tránh lưu lại dữ liệu cá nhân nguyên bản trong ledger.

```sql
CREATE TABLE deletion_ledger (
    deletion_id BIGINT PRIMARY KEY,
    subject_token VARCHAR(128) NOT NULL,
    scope_code VARCHAR(80) NOT NULL,
    completed_at TIMESTAMP NOT NULL,
    policy_version VARCHAR(40) NOT NULL
);
```

Ledger cần được bảo vệ khỏi sửa trái phép và có thời hạn phù hợp. Nếu token vẫn có thể liên kết với cá nhân, bản thân ledger cũng có thể là dữ liệu cá nhân/nhạy cảm; không coi nó là dữ liệu vô danh tự động.

### 12.4. Backup bất biến và thời hạn hết hạn

Backup bất biến có thể không cho xóa từng hàng trong bản backup. Trong trường hợp đó, hạn chế truy cập và mục đích sử dụng, ghi rõ thời điểm backup hết hạn, ngăn dùng backup như nguồn dữ liệu sản xuất ngoài quy trình restore, áp dụng deletion ledger trước khi mở dịch vụ sau restore, không kéo dài retention vô hạn, và tạo backup mới không chứa dữ liệu nếu chính sách/công cụ cho phép.

Phải minh bạch về trạng thái backup còn trong chu kỳ lưu giữ thay vì tuyên bố xóa vật lý ngay lập tức.

## 13. Replica, CDC và hệ thống tích hợp

### 13.1. Replica

Thay đổi xóa có thể được truyền qua replication log. Cần biết replica đồng bộ hay bất đồng bộ, độ trễ và thời điểm áp dụng. Nếu replica được dùng để đọc, báo cáo hoặc failover, cần xác nhận dữ liệu đã được xử lý trước khi coi quy trình hoàn tất theo tiêu chí đã đặt.

### 13.2. Change Data Capture (CDC)

CDC có thể chuyển thay đổi database sang broker, search engine hoặc warehouse. Một thao tác DELETE cần được biểu diễn và xử lý ở downstream:

- Xác định key ổn định của bản ghi.
- Gửi delete event/tombstone.
- Consumer áp dụng xóa idempotent.
- Theo dõi lag, retry và lỗi poison message.
- Có cơ chế replay không tái tạo bản ghi đã xóa.

Nếu consumer phát lại snapshot cũ sau khi nhận delete event, dữ liệu có thể xuất hiện lại. Cần version, sequence hoặc tombstone có thời hạn đủ dài để chặn sự kiện cũ.

### 13.3. Processor và bên nhận dữ liệu

Nếu tổ chức chia sẻ dữ liệu với nhà cung cấp, cần biết vai trò, hợp đồng, hệ thống nhận, mục đích và cách gửi yêu cầu xóa/hạn chế. Không phải lúc nào API của nhà cung cấp cũng hỗ trợ xóa tức thời; cần lưu trạng thái yêu cầu, xác nhận, ngoại lệ và thời hạn phản hồi.

## 14. Nhật ký, audit và dữ liệu nhạy cảm

### 14.1. Audit không nên trở thành kho dữ liệu thứ hai

Cần lưu bằng chứng ai đã phê duyệt và quy trình nào đã chạy, nhưng không cần sao chép toàn bộ dữ liệu cá nhân vào audit log.

Một audit event tối thiểu có thể gồm request ID, mã chủ thể/token nội bộ đã giảm định danh, phạm vi dữ liệu, hành động (delete, anonymize, restrict, retain), mã quyết định/chính sách, thời gian, hệ thống và người/role thực hiện, trạng thái/kết quả kiểm tra và mã lỗi nếu thất bại.

Không ghi email, số giấy tờ, nội dung yêu cầu đầy đủ hoặc payload nhạy cảm nếu không cần. Audit log phải có access control, integrity protection và retention riêng.

### 14.2. Phân quyền theo nhiệm vụ

- Nhân viên hỗ trợ có thể tiếp nhận yêu cầu nhưng không tự xóa mọi dữ liệu.
- Privacy/data governance xác định phạm vi và quyết định ngoại lệ theo thẩm quyền.
- DBA/platform thực hiện thao tác kỹ thuật được phê duyệt.
- Auditor có thể đọc bằng chứng mà không cần xem toàn bộ dữ liệu gốc.
- Service account chỉ có quyền cần thiết cho nhiệm vụ cụ thể.

Không dùng tài khoản quản trị chung cho mọi thao tác. Tách quyền phê duyệt và quyền thực thi ở những hệ thống có rủi ro cao.

### 14.3. Dữ liệu trong log và telemetry

Tránh ghi trực tiếp thông tin định danh vào URL, SQL trace, exception message, analytics event và log ứng dụng. Nếu đã có, đưa chúng vào inventory, áp dụng retention và xử lý theo quy trình xóa. Không cho rằng log kỹ thuật được miễn mọi nghĩa vụ chỉ vì nó không phải bảng nghiệp vụ.

## 15. Tự động hóa retention và xóa theo lịch

### 15.1. Scheduled deletion

Một job định kỳ có thể tìm dữ liệu đã hết hạn:

```sql
SELECT session_id, expires_at
FROM customer_sessions
WHERE expires_at < CURRENT_TIMESTAMP
ORDER BY expires_at
FETCH FIRST 1000 ROWS ONLY;
```

Sau khi xác định đúng phạm vi, job xóa theo batch và ghi nhận tiến độ. Cú pháp giới hạn hàng tùy DBMS.

### 15.2. Tính idempotent và khả năng tiếp tục

Job retention có thể chạy nhiều lần. Thiết kế nên bảo đảm xóa cùng một bản ghi hai lần không tạo lỗi nghiệp vụ nghiêm trọng, chỉ xử lý dữ liệu thật sự hết hạn, tôn trọng legal hold tại thời điểm thực thi, có checkpoint để tiếp tục sau crash, có giới hạn tốc độ và batch size, không xóa nhầm tenant/partition, và ghi số hàng được chọn/xóa/bỏ qua/lỗi.

Cần kiểm tra hold ngay trước thao tác xóa trong cùng transaction hoặc cơ chế đồng bộ phù hợp để tránh race giữa việc tạo hold và job retention.

### 15.3. Partitioning và drop partition

Với bảng log/sự kiện rất lớn, partition theo thời gian có thể giúp loại bỏ vùng dữ liệu hết hạn bằng thao tác partition thay vì DELETE từng hàng. Tuy nhiên, partition có thể chứa dữ liệu nhiều chủ thể; không thể drop cả partition nếu một phần còn phải giữ. Index, foreign key, backup, replica và semantics DDL khác nhau theo DBMS. Cần xác minh chính sách và số liệu trước khi thực hiện.

Partitioning là công cụ quản lý vòng đời, không tự giải quyết yêu cầu xóa chọn lọc theo cá nhân.

## 16. An toàn khi thực hiện xóa quy mô lớn

Xóa dữ liệu là thao tác có thể khó đảo ngược. Quy trình cần có:

1. Yêu cầu đã xác minh và phê duyệt.
2. Phạm vi/tenant và data class chính xác.
3. Kiểm tra retention và legal hold ngay trước khi thực hiện.
4. Ước lượng số hàng và tác động log/storage.
5. Kế hoạch batch, retry và checkpoint.
6. Giám sát khóa, replication lag và dung lượng.
7. Phương án khôi phục phù hợp nếu xóa nhầm.
8. Kiểm tra các hệ thống downstream.
9. Bằng chứng hoàn tất và ngoại lệ.
10. Rà soát việc xóa có làm hỏng tính toàn vẹn hồ sơ nghiệp vụ hay không.

Với lệnh DML lớn, transaction quá dài có thể tạo nhiều WAL/transaction log, giữ khóa và làm replica lag. Xóa theo batch có kiểm soát thường dễ vận hành hơn. Nhưng batch không được làm quy trình mất tính nhất quán; cần lưu tiến độ và xử lý lỗi giữa chừng.

Không chạy câu DELETE chỉ dựa trên bản SELECT cũ nếu dữ liệu có thể thay đổi đồng thời. Hãy dùng điều kiện, khóa và kiểm tra số hàng ảnh hưởng phù hợp.

## 17. Kiểm thử và chứng minh đã xử lý đúng

### 17.1. Test theo data inventory

Với một subject test, liệt kê các nơi dữ liệu có thể xuất hiện: database chính và bảng liên quan, replica/read replica, cache/session store, search index, event broker và consumer store, data warehouse/lake và materialized view, log/telemetry, file export/object storage, processor/nhà cung cấp, backup và archive.

Mỗi hệ thống có trạng thái, cách xử lý và tiêu chí xác nhận riêng.

### 17.2. Các ca kiểm thử quan trọng

| ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| D01 | Yêu cầu xóa hợp lệ, không có hold | Dữ liệu thuộc phạm vi được xóa/ẩn danh. |
| D02 | Một phần hồ sơ phải lưu | Phần có căn cứ được giữ riêng; phần dư thừa được xóa. |
| D03 | Legal hold đang hiệu lực | Dữ liệu trong phạm vi hold không bị retention job xóa. |
| D04 | Hold được gỡ | Dữ liệu hết căn cứ được đưa lại vào quy trình xóa. |
| D05 | Soft delete | Truy vấn ứng dụng không hiển thị dữ liệu; có lịch hard delete/ẩn danh. |
| D06 | Hard delete có FK | Không để lại hàng liên quan ngoài dự kiến hoặc xóa nhầm chứng từ. |
| D07 | Cache/search index | Dữ liệu không còn được trả về sau khi xử lý và đồng bộ. |
| D08 | CDC/event replay | Sự kiện cũ không làm dữ liệu đã xóa xuất hiện lại. |
| D09 | Restore backup cũ | Deletion ledger được áp dụng trước khi mở dịch vụ. |
| D10 | Retention job chạy lặp | Không tạo tác dụng phụ lặp hoặc xóa ngoài phạm vi. |
| D11 | Hold phát sinh đồng thời với job xóa | Hold được tôn trọng tại điểm thực thi. |
| D12 | Processor không xác nhận | Yêu cầu vẫn ở trạng thái pending/escalated, không báo hoàn tất sai. |
| D13 | Audit log | Có bằng chứng tối thiểu nhưng không lưu thêm PII không cần thiết. |
| D14 | Anonymization | Kiểm tra nguy cơ tái nhận diện qua dữ liệu phụ trợ và nhóm nhỏ. |
| D15 | Job lỗi giữa các batch | Có thể tiếp tục an toàn, biết chính xác phần đã xử lý. |

### 17.3. Đối soát sau xóa

Không chỉ kiểm tra SELECT trên bảng hồ sơ. Hãy kiểm tra các định danh liên kết đã biến mất hoặc được biến đổi đúng, không còn bản ghi active trong search/cache, consumer downstream đã xử lý delete event, báo cáo không còn dữ liệu định danh, backup còn hạn được ghi nhận và có biện pháp không làm dữ liệu sống lại, legal hold/ngoại lệ được áp dụng đúng, và audit record không tiết lộ dữ liệu đã xóa.

### 17.4. Bằng chứng không đồng nghĩa lưu lại dữ liệu

Bằng chứng hoàn tất có thể là mã yêu cầu, phạm vi, trạng thái từng hệ thống, thời điểm, policy version và kết quả kiểm tra. Tránh lưu bản sao của dữ liệu bị xóa chỉ để “chứng minh đã xóa”; điều đó có thể tạo thêm rủi ro và mâu thuẫn mục tiêu quyền riêng tư.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho rằng DELETE một bảng là xóa toàn hệ thống | Dữ liệu còn ở cache, log, replica, warehouse hoặc vendor. | Dùng data inventory và workflow đa hệ thống. |
| Dùng soft delete rồi báo đã xóa | Dữ liệu vẫn còn và có thể được truy cập. | Đặt thời hạn hard delete/ẩn danh và kiểm soát truy cập. |
| Giữ mọi dữ liệu vô thời hạn “phòng khi cần” | Tăng rủi ro, chi phí và không phù hợp nguyên tắc giới hạn lưu giữ. | Retention schedule theo mục đích và căn cứ. |
| Xóa toàn bộ hồ sơ bất chấp nghĩa vụ lưu chứng từ | Mất hồ sơ cần thiết, vi phạm quy trình hoặc ảnh hưởng tranh chấp. | Tách phần phải giữ khỏi dữ liệu cá nhân không còn cần. |
| Dùng ON DELETE CASCADE không đánh giá | Xóa nhầm đơn, chứng từ hoặc lịch sử phải giữ. | Phân tích FK và hành vi cascade trước. |
| Coi hash email là ẩn danh | Có thể dò ngược bằng danh sách email đoán được. | Đánh giá khả năng tái nhận diện; dùng kỹ thuật phù hợp và tách khóa. |
| Không xử lý backup | Dữ liệu vẫn còn trong bản backup cũ. | Retention backup, kiểm soát truy cập và deletion replay sau restore. |
| Restore backup mà không áp dụng deletion ledger | Dữ liệu đã xóa xuất hiện lại. | Chạy quy trình replay xóa trước khi mở dịch vụ. |
| Bỏ qua event stream/CDC | Consumer có thể tái tạo dữ liệu. | Tombstone, versioning, deduplication và kiểm tra consumer. |
| Audit log lưu nguyên email/giấy tờ | Audit trở thành bản sao PII khó xóa. | Ghi token, scope, action và kết quả tối thiểu. |
| Job retention không kiểm tra legal hold | Xóa dữ liệu đang phải bảo toàn. | Kiểm tra hold ngay tại thời điểm xóa. |
| Xóa batch không lưu checkpoint | Job lỗi giữa chừng khó biết phần nào đã xử lý. | Lưu tiến độ và thiết kế idempotent. |
| Thông báo “hoàn tất” khi vendor còn pending | Phản hồi không đúng trạng thái thực. | Theo dõi xác nhận bên nhận và mô tả ngoại lệ. |
| Tái sử dụng dữ liệu lưu vì nghĩa vụ cho marketing | Dùng dữ liệu sai mục đích. | Tách căn cứ và quyền sử dụng theo mục đích. |

## 19. Quy trình ra quyết định: xóa, giữ, ẩn danh hay hạn chế?

Khi nhận một yêu cầu hoặc chạy retention job, có thể đi theo trình tự:

1. Xác định chủ thể, loại dữ liệu và mục đích.
2. Xác minh yêu cầu và phạm vi.
3. Tìm dữ liệu trong inventory và mapping.
4. Kiểm tra thời hạn lưu giữ và căn cứ tiếp tục xử lý.
5. Kiểm tra legal hold/tranh chấp.
6. Nếu không còn căn cứ giữ: xóa hoặc ẩn danh theo tiêu chí đã định.
7. Nếu chỉ một phần cần giữ: tách phần đó, giới hạn quyền và mục đích; xóa phần còn lại.
8. Nếu cần tạm dừng sử dụng: áp dụng restriction có thời hạn.
9. Thông báo hệ thống nhận và processor.
10. Xác minh backup, replica, cache, search và downstream theo chính sách.
11. Ghi audit tối thiểu và phản hồi trung thực.
12. Lên lịch xử lý tiếp cho ngoại lệ hoặc bản backup chưa hết hạn.

```mermaid
flowchart TD
    A["Nhận yêu cầu / đến hạn retention"] --> B["Xác minh chủ thể, phạm vi và mục đích"]
    B --> C["Tìm dữ liệu và kiểm tra inventory"]
    C --> D{"Có căn cứ tiếp tục giữ?"}
    D -->|"Không"| E["Xóa hoặc ẩn danh"]
    D -->|"Có, chỉ một phần"| F["Tách phần cần giữ và xóa phần dư"]
    D -->|"Có hold / tranh chấp"| G["Bảo toàn, hạn chế truy cập, đặt lịch rà soát"]
    D -->|"Đang xác minh"| H["Hạn chế xử lý trong phạm vi cần thiết"]
    E --> I["Đồng bộ các hệ thống và bản sao"]
    F --> I
    G --> J["Gỡ hold khi đủ điều kiện"]
    J --> E
    H --> K["Hoàn tất xác minh"]
    K --> D
    I --> L["Đối soát và ghi audit tối thiểu"]
    L --> M["Phản hồi và đóng yêu cầu"]
```

Đây là khung quyết định kỹ thuật. Việc xác định căn cứ pháp lý, thời hạn và ngoại lệ phải do người có thẩm quyền theo chính sách tổ chức và luật áp dụng thực hiện.

## 20. Bài tập tình huống

**Tình huống 1 — Xóa hồ sơ tài khoản.** Khách đóng tài khoản và yêu cầu xóa. Bảng customers đã xóa nhưng hóa đơn vẫn còn email và địa chỉ. Có thể thông báo toàn bộ dữ liệu đã xóa không?

**Gợi ý:** chưa. Phải xác định hóa đơn cần giữ phần nào, trường định danh nào có thể xóa/ẩn danh, và kiểm tra các hệ thống còn lại. Chỉ báo đúng phạm vi đã hoàn tất và ngoại lệ.

**Tình huống 2 — Soft delete.** Ứng dụng đặt deleted_at, ẩn hồ sơ khỏi màn hình. Chính sách yêu cầu xóa dữ liệu sau khi hết thời hạn. Bước nào còn thiếu?

**Gợi ý:** cần lịch hard delete hoặc anonymization, xử lý index/cache/backup/downstream và xác minh. Soft delete chỉ là trạng thái trung gian.

**Tình huống 3 — Legal hold.** Một hóa đơn thuộc hồ sơ đang tranh chấp. Khách yêu cầu xóa toàn bộ tài khoản. Có nên xóa hóa đơn ngay không?

**Gợi ý:** phải đánh giá căn cứ và phạm vi hold. Có thể giữ phần chứng từ liên quan trong thời hạn cần thiết, hạn chế truy cập/mục đích, đồng thời xóa dữ liệu khác không còn cần.

**Tình huống 4 — Dữ liệu phân tích.** Data warehouse chỉ còn mã băm email và khu vực nhỏ. Nhóm cho rằng dữ liệu đã ẩn danh. Có đủ cơ sở không?

**Gợi ý:** chưa. Hash email có thể dò; khu vực nhỏ kết hợp thuộc tính khác có thể tái nhận diện. Cần đánh giá dữ liệu phụ trợ, nhóm nhỏ và khả năng liên kết.

**Tình huống 5 — Restore backup.** Sau khi xóa khách, hệ thống khôi phục backup của tuần trước. Bản ghi khách xuất hiện lại. Thiết kế nào giúp ngăn điều này?

**Gợi ý:** deletion ledger/tombstone được lưu độc lập và áp dụng sau restore trước khi mở dịch vụ. Cần giữ ledger đủ lâu và bảo vệ nó.

**Tình huống 6 — ON DELETE CASCADE.** Một nhà phát triển thêm cascade từ customers sang orders để yêu cầu xóa dễ hơn. Rủi ro?

**Gợi ý:** có thể xóa chứng từ hoặc lịch sử phải lưu. Cần tách dữ liệu tài khoản khỏi hồ sơ giao dịch và đánh giá FK/retention trước.

**Tình huống 7 — Cache cũ.** Database trả 0 hàng sau DELETE nhưng API vẫn hiển thị tên khách. Nguyên nhân có thể là gì?

**Gợi ý:** cache, search index, read replica hoặc CDN còn dữ liệu. Kiểm tra từng nơi, invalidate và chờ xác nhận theo tiêu chí.

**Tình huống 8 — Event replay.** Consumer nhận delete event rồi xóa bản ghi. Ngày sau consumer replay snapshot cũ và tạo lại bản ghi. Cần cơ chế gì?

**Gợi ý:** version/sequence, tombstone có retention đủ dài, idempotency và quy tắc không áp dụng event cũ hơn trạng thái xóa.

**Tình huống 9 — Retention job và hold.** Job đã chọn 1.000 hàng hết hạn. Trước khi DELETE, một hồ sơ được đặt legal hold. Làm sao tránh xóa nhầm?

**Gợi ý:** kiểm tra hold tại thời điểm thực thi trong transaction/cơ chế khóa phù hợp, không chỉ kiểm tra khi tạo danh sách batch.

**Tình huống 10 — Audit log.** Nhóm muốn lưu toàn bộ email, địa chỉ và bản sao request để chứng minh đã xử lý yêu cầu. Có nên không?

**Gợi ý:** không mặc định. Lưu request ID, scope, action, policy version, thời điểm, actor và kết quả tối thiểu. Bản sao dữ liệu cá nhân có thể tạo thêm rủi ro.

**Tình huống 11 — Cryptographic erasure.** Nhiều khách hàng dùng chung một khóa mã hóa. Hủy khóa để xóa một khách có an toàn không?

**Gợi ý:** không, vì có thể làm mất dữ liệu của mọi khách dùng khóa đó. Muốn áp dụng cần thiết kế key granularity, backup/escrow và quy trình hủy khóa ngay từ đầu.

**Tình huống 12 — Nhà cung cấp chưa phản hồi.** Database nội bộ đã xóa nhưng processor bên ngoài chưa xác nhận. Có nên đóng yêu cầu là hoàn tất toàn bộ không?

**Gợi ý:** không. Ghi trạng thái pending, theo dõi/escalate và phản hồi đúng phạm vi. Không tuyên bố bên nhận đã xóa khi chưa có bằng chứng.

**Tình huống 13 — Xóa batch.** Một bảng sự kiện có hàng trăm triệu bản ghi hết hạn. Xóa trong một transaction lớn gây WAL tăng và replica lag. Có thể cải thiện thế nào?

**Gợi ý:** batch nhỏ có checkpoint, index theo thời hạn, giới hạn tốc độ và giám sát; cân nhắc partition theo thời gian nếu không có dữ liệu còn hạn lẫn trong partition cần drop.

**Tình huống 14 — Giữ hóa đơn và marketing.** Tổ chức phải giữ chứng từ giao dịch nhưng khách đã rút đồng ý nhận quảng cáo. Có thể tiếp tục dùng email trên hóa đơn để gửi marketing không?

**Gợi ý:** không suy ra quyền marketing từ nghĩa vụ giữ chứng từ. Tách mục đích lưu trữ và mục đích tiếp thị; chặn luồng marketing theo trạng thái quyền/consent phù hợp.

**Tình huống 15 — Xóa khỏi mô hình phân tích.** Dữ liệu cá nhân đã được tổng hợp vào báo cáo theo tháng. Có thể xóa hàng nguồn và khẳng định mọi ảnh hưởng đã biến mất không?

**Gợi ý:** chưa. Phải đánh giá liệu báo cáo có còn khả năng nhận diện cá nhân, nhóm quá nhỏ hoặc dữ liệu phụ trợ có thể liên kết. Nếu đã thực sự ẩn danh, kết quả tổng hợp có thể được giữ theo chính sách; nếu còn định danh thì cần xử lý tiếp.

## Tổng kết

**Xóa dữ liệu là một hành động kỹ thuật; lưu giữ và quyền riêng tư là các quyết định về mục đích, căn cứ, thời hạn và phạm vi xử lý.** `DELETE` khỏi một bảng không chứng minh dữ liệu đã biến mất khỏi cache, replica, log, event stream, warehouse, backup hay nhà cung cấp. Soft delete cũng không tự đồng nghĩa với xóa.

Một quy trình đúng bắt đầu từ data inventory và retention schedule, xác minh yêu cầu, đánh giá nghĩa vụ và legal hold, rồi quyết định xóa, ẩn danh, hạn chế hoặc giữ một phần. Sau đó phải xử lý các bản sao và hệ thống nhận dữ liệu, ngăn dữ liệu sống lại sau restore, kiểm tra kết quả và lưu audit tối thiểu.

Thiết kế schema, phân quyền và workflow ngay từ đầu giúp việc xóa có thể thực hiện có kiểm soát. Hãy **thu thập ít, giữ đúng thời hạn, giới hạn mục đích, xóa khi không còn căn cứ và chứng minh trung thực trạng thái hoàn tất**. Đó là cách kết hợp an toàn dữ liệu, tính toàn vẹn nghiệp vụ và quyền riêng tư trong một hệ thống cơ sở dữ liệu.

