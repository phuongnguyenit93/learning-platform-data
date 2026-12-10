# Nhận diện trạng thái chia sẻ và bất biến cần giữ

Lỗi đồng thời thường xuất hiện khi nhiều luồng, request, worker hoặc tiến trình cùng đọc và thay đổi dữ liệu có liên quan. Mỗi thao tác riêng lẻ có thể đúng khi chạy một mình, nhưng kết quả tổng thể vẫn sai khi các thao tác xen kẽ. Để thiết kế test cho những tình huống này, trước hết cần nhận diện **trạng thái chia sẻ (shared state)** và xác định **bất biến (invariant)** mà mọi lịch thực thi hợp lệ đều phải bảo toàn.

Trạng thái chia sẻ là dữ liệu hoặc tài nguyên có thể được nhiều tác nhân quan sát hay thay đổi. Bất biến là điều kiện phải luôn đúng đối với trạng thái hợp lệ, kể cả khi có nhiều thao tác diễn ra đồng thời. Ví dụ, nhiều request có thể cùng đặt chỗ, nhưng số chỗ đã xác nhận không được vượt sức chứa; nhiều giao dịch có thể cùng cập nhật tài khoản, nhưng tổng ghi nợ và ghi có phải tuân thủ quy tắc sổ cái.

Trong **VALIDATION_TESTING_TEST_DESIGN**, việc nhận diện đúng shared state và invariant giúp chuyển yêu cầu nghiệp vụ thành test case có đầu vào, thứ tự thao tác, kết quả kỳ vọng và khả năng truy vết. Bài viết này hướng dẫn cách tìm dữ liệu chia sẻ, xác định quyền sở hữu và các thao tác cạnh tranh, diễn đạt invariant có thể kiểm tra, rồi xây dựng test để phát hiện vi phạm dưới tải đồng thời.

## 1. Đồng thời và trạng thái chia sẻ

Đồng thời (concurrency) xảy ra khi nhiều hoạt động có khoảng thời gian thực thi chồng lấn. Các hoạt động có thể chạy trên nhiều thread, process, server hoặc worker. Chúng không nhất thiết thực thi đúng cùng một thời điểm; chỉ cần thứ tự các bước có thể xen kẽ là đã có nguy cơ tương tác.

Một thao tác nghiệp vụ thường gồm nhiều bước:

1. Đọc dữ liệu hiện tại.
2. Kiểm tra điều kiện.
3. Tính giá trị mới.
4. Ghi dữ liệu.
5. Phát sự kiện hoặc tạo side effect.

Nếu nhiều tác nhân thực hiện chuỗi này trên cùng dữ liệu, thứ tự xen kẽ có thể làm thay đổi kết quả.

Ví dụ, hai request cùng kiểm tra số lượng chỗ còn trống là 1. Cả hai cùng thấy còn chỗ, cả hai cùng tạo booking và hệ thống xác nhận hai chỗ. Mỗi request riêng lẻ đều thấy điều kiện hợp lệ, nhưng trạng thái tổng thể vi phạm sức chứa.

### 1.1. Các loại trạng thái chia sẻ

Shared state không chỉ là biến toàn cục trong bộ nhớ. Nó có thể nằm ở nhiều lớp:

| Vị trí | Ví dụ | Tác nhân có thể cùng truy cập |
|---|---|---|
| Bộ nhớ trong một process | Map, cache, singleton, counter | Nhiều thread hoặc task |
| Bộ nhớ giữa process | Shared memory, file lock, local socket | Nhiều process trên cùng máy |
| Database | Hàng tồn kho, số dư, phiên bản bản ghi | Nhiều request hoặc service |
| Cache phân tán | Session, quota, distributed counter | Nhiều instance ứng dụng |
| Message broker | Queue, partition, consumer offset | Nhiều producer/consumer |
| File hoặc object storage | File xuất báo cáo, manifest, metadata | Nhiều worker |
| Dịch vụ bên ngoài | Payment intent, booking, account | Nhiều service hoặc client |
| Tài nguyên nghiệp vụ | Một ghế, một mã giảm giá, một hạn mức | Nhiều người dùng hoặc giao dịch |

Khi xác định shared state, cần ghi cả nơi lưu dữ liệu và phạm vi mà nhiều tác nhân có thể cùng quan sát hoặc cập nhật.

### 1.2. Trạng thái cục bộ và trạng thái chia sẻ

Một biến cục bộ chỉ tồn tại trong một lần gọi hàm và không được tác nhân khác truy cập thường không tạo ra xung đột trực tiếp. Nhưng giá trị cục bộ có thể được tính từ shared state cũ rồi dùng để ghi lại shared state. Khi đó nó tham gia vào vấn đề đồng thời.

Ví dụ:

- Biến local chứa số dư vừa đọc từ database.
- Request A và B đều giữ một bản sao số dư trong biến riêng.
- Mỗi request tính số dư mới rồi ghi lại database.
- Biến local không chia sẻ, nhưng dữ liệu nguồn và đích đều chia sẻ.

Do đó, không chỉ tìm các biến có thể bị truy cập đồng thời. Hãy tìm toàn bộ chuỗi đọc, quyết định và ghi liên quan tới một tài nguyên dùng chung.

## 2. Cách nhận diện shared state trong hệ thống

Có thể bắt đầu từ yêu cầu nghiệp vụ, API, sơ đồ dữ liệu và các điểm tích hợp. Mục tiêu là tìm những giá trị mà kết quả đúng phụ thuộc vào nhiều thao tác cùng tác động.

### 2.1. Tìm danh từ nghiệp vụ và tài nguyên được định danh

Đọc yêu cầu và liệt kê các danh từ có vòng đời hoặc định danh riêng:

- Tài khoản, số dư, ví và sổ giao dịch.
- Sản phẩm, tồn kho, lô hàng và reservation.
- Booking, ghế, phòng và sức chứa.
- Đơn hàng, thanh toán, coupon và hạn mức.
- Hồ sơ, phiên bản, trạng thái phê duyệt.
- Job, attempt, message và event.
- Quota, bộ đếm, rate limit và session.

Với mỗi tài nguyên, hỏi: nhiều người dùng hoặc service có thể cùng đọc không? Có thể cùng sửa không? Một thao tác có ảnh hưởng đến tài nguyên khác không?

### 2.2. Lập bản đồ thao tác đọc và ghi

Ghi rõ thao tác nào đọc, tạo, cập nhật hoặc xóa từng trạng thái.

| Tài nguyên | Read | Write | Tác nhân |
|---|---|---|---|
| Inventory | Đọc số lượng khả dụng | Trừ khi xác nhận đơn, cộng khi hủy | Order service, warehouse worker |
| Account balance | Đọc số dư và trạng thái | Ghi debit/credit | Transfer API, settlement worker |
| Booking | Đọc trạng thái và chỗ trống | Tạo, xác nhận, hủy | Client, booking service |
| Job status | Đọc trạng thái hiện tại | Chuyển queued/running/terminal | API, scheduler, worker |
| Coupon usage | Đọc lượt đã dùng | Tăng lượt khi áp dụng | Checkout service |

Một thao tác có thể đọc một tài nguyên nhưng ghi nhiều tài nguyên. Ví dụ xác nhận đơn vừa trừ tồn kho, vừa đổi trạng thái đơn, vừa ghi ledger và phát event. Các cập nhật này có thể cần cùng transaction hoặc một cơ chế phối hợp có thể kiểm tra.

### 2.3. Tìm các mẫu thao tác dễ phát sinh race

Các mẫu sau cần được chú ý:

- **Read-modify-write:** đọc giá trị, tính toán rồi ghi lại.
- **Check-then-act:** kiểm tra điều kiện rồi mới thực hiện hành động.
- **Increment/decrement:** tăng hoặc giảm bộ đếm, số dư, tồn kho.
- **Allocate/reserve:** cấp phát một tài nguyên hữu hạn.
- **Create-if-absent:** kiểm tra chưa có rồi tạo.
- **Append-and-publish:** ghi dữ liệu rồi phát sự kiện.
- **Read-many/write-many:** một thao tác cập nhật nhiều bản ghi có quan hệ.
- **Delete-or-update:** một tác nhân xóa trong khi tác nhân khác sửa.
- **Retry/replay:** cùng một ý định được thực hiện lại sau timeout hoặc redelivery.

Mẫu thao tác không chứng minh đã có lỗi, nhưng giúp xác định điểm cần mô hình hóa và kiểm tra.

## 3. Xác định quyền sở hữu và phạm vi chia sẻ

Không phải mọi dữ liệu được nhiều thành phần đọc đều có cùng quy tắc cập nhật. Cần xác định ai có quyền thay đổi trạng thái và thành phần nào là nguồn dữ liệu chuẩn.

Một bản đồ ownership nên trả lời:

- Thành phần nào là chủ sở hữu dữ liệu?
- Thành phần nào chỉ đọc hoặc giữ cache?
- Ai được phép cập nhật từng trường?
- Thao tác nào được thực hiện nguyên tử?
- Dữ liệu có được sao chép hoặc đồng bộ sang nơi khác không?
- Khi hai bản sao khác nhau, nguồn nào được coi là chuẩn?
- Có một khóa định danh hoặc version để nhận biết cùng một tài nguyên không?

Ví dụ, Order Service có thể là chủ sở hữu trạng thái đơn; Inventory Service là chủ sở hữu tồn kho. Order Service không nên tự sửa trực tiếp bản ghi tồn kho nếu hợp đồng kiến trúc yêu cầu mọi thay đổi đi qua Inventory Service.

### 3.1. Shared read và shared write

| Kiểu truy cập | Đặc điểm | Rủi ro chính |
|---|---|---|
| Nhiều tác nhân chỉ đọc | Không có ghi trong khoảng thời gian xét | Dữ liệu stale hoặc replica lag |
| Một tác nhân ghi, nhiều tác nhân đọc | Có cập nhật và quan sát đồng thời | Đọc dữ liệu cũ hoặc trạng thái trung gian |
| Nhiều tác nhân ghi cùng tài nguyên | Có cạnh tranh cập nhật | Lost update, overwrite, race |
| Nhiều tác nhân ghi các tài nguyên liên quan | Mỗi bản ghi riêng có thể hợp lệ nhưng quan hệ tổng thể sai | Vi phạm invariant toàn cục |
| Nhiều bản sao cùng đồng bộ | Dữ liệu được nhân bản giữa node | Conflict resolution và eventual consistency |

Một test cần biết mình đang xác minh tính nhất quán của một bản ghi, của một aggregate hay của nhiều dịch vụ. Phạm vi đó ảnh hưởng đến oracle và thời điểm kiểm tra.

## 4. Bất biến là gì?

Invariant là điều kiện phải luôn đúng đối với mọi trạng thái được coi là hợp lệ. Invariant thường được suy ra từ quy tắc nghiệp vụ, ràng buộc dữ liệu hoặc hợp đồng hệ thống.

Ví dụ:

- Tồn kho khả dụng không âm.
- Số booking đã xác nhận không vượt sức chứa.
- Một idempotency key trong phạm vi quy định chỉ gắn với một ý định nghiệp vụ.
- Tổng debit/credit của một giao dịch cân bằng theo quy tắc ledger.
- Một đơn đã hủy không thể đồng thời được coi là đã giao.
- Một tài khoản không được có hai chủ sở hữu chính nếu chính sách yêu cầu duy nhất.
- Version của bản ghi không giảm sau cập nhật thành công.
- Mỗi reservation chỉ được xác nhận cho một booking.

Invariant không nhất thiết là một trường riêng lẻ. Nó thường mô tả quan hệ giữa nhiều trường, bản ghi hoặc resource.

### 4.1. Invariant khác precondition và postcondition

| Khái niệm | Thời điểm áp dụng | Ví dụ |
|---|---|---|
| Precondition | Trước thao tác | Số lượng khả dụng phải ít nhất bằng số lượng cần đặt |
| Postcondition | Sau một thao tác cụ thể | Khi đặt thành công, reservation được tạo |
| Invariant | Trong mọi trạng thái hợp lệ | Tổng reservation đã xác nhận không vượt sức chứa |
| Temporal property | Qua một chuỗi sự kiện hoặc theo thời gian | Mọi job được tiếp nhận cuối cùng phải thành công hoặc kết thúc ở trạng thái lỗi có thể quan sát |

Một thao tác có thể thỏa postcondition riêng nhưng vẫn làm invariant toàn hệ thống bị vi phạm. Ví dụ, hai request đều trả “booking created” nhưng tổng số booking vượt sức chứa.

### 4.2. Invariant cục bộ và invariant toàn cục

- **Invariant cục bộ:** kiểm tra trên một bản ghi hoặc một aggregate. Ví dụ số dư một ví không âm.
- **Invariant quan hệ:** kiểm tra giữa nhiều bản ghi. Ví dụ tổng lượng đã phân bổ không vượt tổng lượng được cấp.
- **Invariant toàn cục:** kiểm tra trên toàn hệ thống hoặc một phạm vi tenant. Ví dụ mỗi booking xác nhận phải tham chiếu đúng một reservation còn hiệu lực.
- **Invariant xuyên dịch vụ:** kiểm tra quan hệ giữa các resource do nhiều service sở hữu. Ví dụ đơn ở trạng thái PAID phải có payment reference hợp lệ.

Xác định phạm vi trước khi viết assertion. Một invariant toàn cục không thể được chứng minh chỉ bằng cách kiểm tra response của một request.

## 5. Diễn đạt invariant thành điều kiện có thể kiểm tra

Invariant nên được viết rõ ràng, tránh từ ngữ mơ hồ như “không bị sai”, “không mất dữ liệu” hoặc “xử lý đúng”. Hãy nêu biến, phạm vi, toán tử và thời điểm kiểm tra.

### 5.1. Ví dụ về invariant số lượng

Nếu sức chứa là C và số booking đã xác nhận là B:

~~~text
0 <= B <= C
~~~

Nếu có số chỗ tạm giữ R, quy tắc có thể là:

~~~text
B + R <= C
~~~

Nhưng nếu reservation hết hạn được tính riêng hoặc có trạng thái đang giải phóng, công thức phải phản ánh đúng cách hệ thống định nghĩa “đang giữ chỗ”.

### 5.2. Ví dụ về invariant số dư

Với tài khoản không cho phép thấu chi:

~~~text
available_balance >= 0
~~~

Với ledger kép, một giao dịch đã ghi sổ phải thỏa:

~~~text
sum(debit_entries) = sum(credit_entries)
~~~

Nếu có nhiều tiền tệ, phải so sánh trong cùng đơn vị tiền và theo quy tắc chuyển đổi được phê duyệt. Không cộng trực tiếp các số tiền thuộc các currency khác nhau.

### 5.3. Ví dụ về invariant duy nhất

Nếu mỗi booking chỉ được xác nhận một lần:

~~~text
count(active_confirmations for booking_id) <= 1
~~~

Nếu một coupon chỉ được dùng tối đa N lần trong phạm vi chiến dịch:

~~~text
confirmed_redemptions(campaign_id) <= usage_limit(campaign_id)
~~~

Phải xác định trạng thái nào được tính là active/confirmed. Một record đã hủy hoặc đã rollback có được tính không? Một reservation đang chờ thanh toán có chiếm hạn mức không? Các câu hỏi này cần được giải quyết trong yêu cầu trước khi biến công thức thành oracle.

### 5.4. Invariant trạng thái

Một đơn hàng không thể đồng thời mang hai cờ trạng thái terminal loại trừ nhau:

~~~text
not (cancelled == true and delivered == true)
~~~

Với state machine, invariant có thể nói một trạng thái chỉ được đạt tới khi có sự kiện hoặc điều kiện tiền đề tương ứng. Ví dụ, đơn chỉ được chuyển sang PAID khi có payment confirmation hợp lệ.

## 6. Phân biệt safety và liveness

Hai loại thuộc tính quan trọng khi kiểm tra đồng thời:

- **Safety:** điều xấu không bao giờ xảy ra. Ví dụ không bán vượt tồn kho, không thu tiền hai lần, không có hai booking cùng chiếm một ghế.
- **Liveness:** điều tốt cuối cùng sẽ xảy ra. Ví dụ job đã được tiếp nhận sẽ được xử lý hoặc kết thúc ở trạng thái lỗi có thể quan sát; message hợp lệ cuối cùng được xử lý nếu hệ thống phục hồi và điều kiện vận hành được đáp ứng.

Safety thường có thể được kiểm tra bằng invariant trên trạng thái. Liveness cần giới hạn thời gian, điều kiện tiến triển và giả định về hệ thống. Không thể kết luận liveness chỉ từ một snapshot tức thời.

Ví dụ, queue không có message bị mất là một thuộc tính an toàn; nhưng worker có tiếp tục xử lý message hay không là thuộc tính tiến triển. Test cần xác định deadline hoặc điều kiện hội tụ để tránh chờ vô hạn.

## 7. Quan hệ giữa invariant và cơ chế đồng bộ

Sau khi xác định invariant, cần xem cơ chế nào bảo vệ nó. Cơ chế không phải expected result cuối cùng; invariant mới là điều cần kiểm tra.

| Cơ chế | Cách hỗ trợ bảo vệ invariant | Điều cần test |
|---|---|---|
| Atomic operation | Gộp kiểm tra và cập nhật thành một thao tác nguyên tử | Không có trạng thái trung gian hoặc cập nhật một phần |
| Database transaction | Nhóm nhiều thao tác commit/rollback cùng nhau | Atomicity, rollback và visibility |
| Unique/check constraint | Ngăn trạng thái dữ liệu vi phạm quy tắc | Constraint thực sự được áp dụng khi ghi đồng thời |
| Optimistic version check | Từ chối ghi dựa trên version cũ | Conflict được phát hiện, dữ liệu mới không bị ghi đè |
| Pessimistic lock | Tuần tự hóa thao tác trên tài nguyên | Lock, timeout, deadlock và release |
| Compare-and-swap | Cập nhật chỉ khi giá trị hiện tại còn khớp | Chỉ một tác nhân thắng khi cùng expected value |
| Message deduplication | Ngăn event lặp tạo tác động nghiệp vụ lặp | Redelivery không tạo side effect thứ hai |
| Partitioning / single writer | Đưa các thao tác cùng khóa về một thứ tự xử lý | Ordering theo key và hành vi khi failover |

Không nên kết luận hệ thống an toàn chỉ vì có lock hoặc transaction. Test phải chứng minh invariant được giữ dưới những lịch thực thi có thể xảy ra và cấu hình thật.

## 8. Atomicity, ordering và consistency

Khi nhiều thao tác cùng xảy ra, cần xác định mức bảo đảm mà hệ thống công bố.

### 8.1. Atomicity

Một thao tác nguyên tử được quan sát như hoàn tất toàn bộ hoặc không có phần nào được commit. Nếu cập nhật số dư và ghi ledger thuộc cùng một giao dịch, lỗi giữa chừng không được để lại một bên đã cập nhật còn bên kia chưa cập nhật.

Test cần tạo lỗi tại các điểm giữa transaction và xác minh rollback hoặc recovery theo hợp đồng.

### 8.2. Ordering

Một số quy tắc phụ thuộc thứ tự sự kiện. Ví dụ, cập nhật trạng thái version 5 không được bị event version 4 đến muộn ghi đè. Với message cùng partition key, broker có thể bảo đảm một thứ tự nhất định; test cần xác minh đúng phạm vi bảo đảm đó.

### 8.3. Consistency

Consistency có thể mang nhiều ý nghĩa. Trong database transaction, nó thường nói trạng thái sau commit vẫn thỏa constraint. Trong hệ thống phân tán, một read replica hoặc cache có thể cập nhật trễ. Hãy ghi rõ test đang kiểm tra invariant nghiệp vụ, read-after-write, monotonic reads hay eventual consistency.

Không mặc định mọi API phải trả cùng dữ liệu ngay lập tức nếu hợp đồng cho phép độ trễ hội tụ. Nhưng cũng không dùng eventual consistency để hợp thức hóa vi phạm safety như bán vượt tồn kho.

## 9. Ví dụ hoàn chỉnh: giữ chỗ có sức chứa giới hạn

Giả sử một sự kiện có 100 chỗ. Nhiều người dùng có thể đồng thời yêu cầu giữ chỗ. Hệ thống cho phép reservation tạm thời trong 10 phút; sau khi thanh toán thành công, reservation chuyển thành confirmed. Khi hết hạn, reservation được giải phóng.

### 9.1. Nhận diện shared state

| Dữ liệu | Chủ sở hữu giả định | Tác nhân đọc/ghi |
|---|---|---|
| Capacity | Event service | Booking service đọc; quản trị viên có thể cập nhật |
| Active reservations | Booking service | Nhiều request tạo/hủy reservation |
| Confirmed bookings | Booking service | Payment callback và worker cập nhật |
| Reservation expiry | Booking service / scheduler | API, scheduler, cleanup worker |
| Payment status | Payment service | Callback, reconciliation worker |

### 9.2. Xác định invariant

Nếu B là số booking confirmed và R là số reservation còn hiệu lực:

~~~text
B + R <= 100
B >= 0
R >= 0
Một reservation chỉ được confirm tối đa một lần
Một reservation đã hết hạn không được confirm nếu policy không cho phép
~~~

Nếu có thao tác tăng capacity hoặc giảm capacity, cần thêm quy tắc về thay đổi capacity khi B + R đã lớn hơn capacity mới. Không thể giả định capacity luôn cố định nếu quản trị viên có thể thay đổi.

### 9.3. Tình huống đồng thời

Có 2 chỗ còn lại và 5 request cùng yêu cầu 1 chỗ. Kết quả hợp lệ có thể là tối đa 2 reservation được tạo, 3 request còn lại bị từ chối hoặc đưa vào waitlist theo chính sách. Không được có 5 reservation active.

Test cần:
1. Chuẩn bị event với 2 chỗ còn lại.
2. Đồng bộ 5 request để chúng cùng đi tới điểm kiểm tra capacity.
3. Cho phép xử lý đồng thời.
4. Truy vấn trạng thái reservation và capacity sau khi tất cả hoàn tất.
5. Xác minh số reservation active không vượt 2.
6. Xác minh số request thành công và bị từ chối phù hợp response contract.
7. Kiểm tra không có reservation mồ côi hoặc side effect thanh toán cho request bị từ chối.

### 9.4. Test case minh họa

| Test ID | Đầu vào / lịch thực thi | Expected result |
|---|---|---|
| CAP-01 | Một request giữ 1 chỗ khi còn 2 | Tạo một reservation active |
| CAP-02 | Hai request đồng thời, mỗi request giữ 1 chỗ khi còn 2 | Cả hai có thể thành công; tổng active không vượt 2 |
| CAP-03 | Năm request đồng thời khi còn 2 | Tối đa 2 reservation thành công; các request còn lại xử lý theo policy |
| CAP-04 | Hai request cùng reservation ID xác nhận thanh toán | Chỉ một booking được confirmed |
| CAP-05 | Reservation hết hạn cạnh tranh với payment callback | Một trạng thái cuối hợp lệ theo thứ tự commit/policy |
| CAP-06 | Worker giải phóng reservation chạy lặp | Không tăng capacity khả dụng quá một lần |
| CAP-07 | Capacity giảm trong khi có reservation | Từ chối thay đổi hoặc áp dụng policy đã định; invariant được bảo toàn |

## 10. Ví dụ hoàn chỉnh: chuyển tiền giữa hai tài khoản

Giả sử chuyển 300.000 đồng từ tài khoản A sang B. Một thao tác hợp lệ phải ghi debit ở A và credit ở B trong cùng một giao dịch nghiệp vụ.

### 10.1. Shared state

- Số dư khả dụng của A và B.
- Ledger entries.
- Transaction status.
- Idempotency key.
- Hạn mức chuyển tiền.
- Audit trail.

### 10.2. Invariant

~~~text
debit_total(transaction) = credit_total(transaction)
balance(account) = opening_balance + credits - debits
available_balance(account) >= 0
Một transfer_id chỉ có một kết quả commit
~~~

Nếu transfer thành công, A giảm 300.000 đồng và B tăng 300.000 đồng. Nếu lỗi trước commit, không được chỉ giảm A mà không tăng B. Nếu client retry cùng ý định, không được ghi debit/credit lần hai.

### 10.3. Tình huống đồng thời

Hai transfer cùng rút tiền từ A, mỗi transfer 700.000 đồng, trong khi A chỉ có 1.000.000 đồng. Nếu cả hai cùng đọc số dư ban đầu và đều chấp nhận, invariant available balance bị vi phạm.

Test cần điều khiển hai request đọc cùng trạng thái hoặc chạy qua transaction boundary có khả năng tranh chấp. Sau đó xác minh:
- Chỉ các transfer hợp lệ được commit.
- Số dư A không âm.
- Mỗi transfer đã commit có debit và credit cân bằng.
- Không có ledger entry trùng.
- Request bị từ chối không tạo side effect một phần.

## 11. Chuyển invariant thành test oracle

Oracle là tiêu chí để kết luận kết quả thực thi đúng hay sai. Với test đồng thời, oracle thường phải nhìn vào trạng thái sau khi tất cả thao tác liên quan đã kết thúc, không chỉ response của từng request.

Một invariant có thể trở thành assertion:

~~~text
assert active_reservations <= capacity
assert available_balance >= 0
assert debit_total == credit_total
assert confirmed_count_per_booking <= 1
assert version_after_commit > version_before_commit
~~~

Với hệ thống phân tán, có thể cần chờ trong một deadline để dữ liệu hội tụ trước khi đánh giá invariant eventual. Nhưng các invariant safety cần được bảo vệ tại điểm commit hoặc bằng cơ chế tương đương; không nên chờ lâu rồi mới kiểm tra một trạng thái đã vi phạm.

### 11.1. Chọn thời điểm quan sát

Xác định khi nào invariant phải đúng:
- Sau mỗi transaction commit.
- Sau khi tất cả request trong nhóm hoàn tất.
- Sau khi worker/consumer xử lý hết message.
- Sau khi hệ thống hội tụ trong deadline.
- Trước và sau một transition cụ thể.

Một invariant có thể phải luôn đúng ở mọi điểm commit, trong khi một projection hoặc cache được phép cập nhật trễ. Test cần phân biệt nguồn dữ liệu chuẩn với bản sao đọc.

### 11.2. Kiểm tra cả response và trạng thái cuối

Response có thể cho biết một request thành công, nhưng trạng thái cuối mới cho biết hệ thống có bảo toàn invariant hay không. Ngược lại, trạng thái cuối hợp lệ nhưng response sai cũng là lỗi contract.

Hãy kiểm tra:
- Response và error code của từng request.
- Số thao tác được chấp nhận.
- Trạng thái và dữ liệu đã commit.
- Các bản ghi liên quan.
- Event/message được phát.
- Side effect bên ngoài.
- Log và correlation ID.

## 12. Thiết kế lịch thực thi đồng thời có thể tái lập

Chạy nhiều thread cùng lúc không bảo đảm test đã tạo đúng interleaving cần thiết. Nếu muốn kiểm tra một race cụ thể, phải điều khiển điểm đồng bộ.

Các công cụ thường dùng trong test:
- Barrier để nhiều tác nhân cùng chờ trước một bước.
- Latch để test chờ đến khi các tác nhân đã đọc xong.
- Semaphore để giới hạn số tác nhân vào critical section.
- Test hook để tạm dừng trước hoặc sau một thao tác.
- Controlled scheduler để quyết định task nào được chạy tiếp.
- Transaction coordination để tạo thứ tự đọc/ghi trên database.

Không dùng sleep cố định làm cách duy nhất để tạo race. Thời gian thực thi phụ thuộc máy, tải và môi trường; test có thể pass/fail ngẫu nhiên.

### 12.1. Ví dụ lịch thực thi

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as Shared state
    A->>S: Read value
    B->>S: Read value
    Note over A,B: Barrier: cả hai đã đọc
    A->>S: Write derived value
    B->>S: Write derived value
    Note over S: Assert invariant after both complete
~~~

Lịch này minh họa một interleaving có thể làm mất cập nhật. Test cần ghi rõ điều kiện đồng bộ và expected state cuối.

### 12.2. Kiểm tra nhiều lịch thực thi

Một race có thể chỉ xuất hiện ở một số thứ tự bước. Với thao tác đọc, kiểm tra, ghi và phát event, hãy xác định các interleaving rủi ro và tạo test tương ứng. Không nhất thiết liệt kê mọi hoán vị nếu số lượng quá lớn; ưu tiên các điểm mà invariant có thể bị phá vỡ.

Với hệ thống có nhiều thread hoặc worker, có thể kết hợp stress test, scheduler có kiểm soát hoặc model-based testing. Stress test hữu ích để tìm lỗi hiếm nhưng không thay thế test deterministic cho một interleaving đã biết.

## 13. Kiểm tra tính nhất quán khi có nhiều bản sao

Shared state có thể được sao chép giữa primary database, read replica, cache và search index. Một số hệ thống chấp nhận độ trễ cập nhật. Cần phân biệt:

- **Strong consistency:** các lần đọc theo guarantee phải thấy thứ tự ghi đã commit.
- **Read-after-write:** tác nhân đọc lại sau khi ghi thành công phải thấy cập nhật của chính mình.
- **Monotonic reads:** một client không nhìn thấy phiên bản cũ hơn sau khi đã thấy phiên bản mới hơn.
- **Eventual consistency:** các bản sao hội tụ nếu không còn cập nhật mới và hệ thống hoạt động bình thường.

Test cần biết invariant nào áp dụng ở nguồn dữ liệu chuẩn và thuộc tính nào được phép trễ ở bản sao. Ví dụ, search index có thể cập nhật trễ, nhưng database chính vẫn không được ghi nhận hai booking cho cùng một ghế.

### 13.1. Không nhầm stale read với invariant violation

Một client đọc replica cũ có thể thấy số dư chưa phản ánh giao dịch mới. Điều đó có thể vi phạm read-after-write nếu contract hứa bảo đảm này; nhưng không nhất thiết là vi phạm invariant của ledger nếu nguồn dữ liệu chuẩn vẫn đúng.

Test cần chỉ rõ nguồn đọc, guarantee nhất quán và deadline hội tụ.

## 14. Phân biệt data race và race condition

Hai khái niệm thường bị dùng thay thế nhưng có ý nghĩa khác nhau:

- **Data race:** hai luồng truy cập cùng vùng nhớ, ít nhất một thao tác là ghi, và không có đồng bộ phù hợp theo mô hình bộ nhớ. Đây là vấn đề truy cập bộ nhớ.
- **Race condition:** kết quả phụ thuộc vào thứ tự hoặc thời điểm tương đối của các hoạt động. Nó có thể xảy ra ngay cả khi mỗi thao tác đọc/ghi riêng lẻ đều thread-safe.

Ví dụ, hai request gọi một atomic increment có thể không tạo data race, nhưng một quy trình gồm “đọc số lượng còn lại, kiểm tra lớn hơn 0, rồi giảm” vẫn có thể có race condition nếu ba bước không nguyên tử cùng nhau.

Test chức năng cần tập trung vào invariant và hành vi quan sát được. Công cụ phát hiện data race có thể bổ sung bằng chứng ở cấp bộ nhớ, nhưng không thay thế kiểm tra quy tắc nghiệp vụ.

## 15. Ma trận nhận diện shared state và invariant

Có thể dùng mẫu sau khi phân tích một yêu cầu:

| Trường phân tích | Nội dung cần ghi |
|---|---|
| Resource / state | Tài nguyên hoặc dữ liệu chia sẻ |
| Owner | Service hoặc thành phần sở hữu dữ liệu |
| Readers | Các tác nhân có thể đọc |
| Writers | Các tác nhân có thể ghi |
| Operations | Read, check, update, delete, publish |
| Concurrency window | Khoảng thao tác có thể xen kẽ |
| Invariant | Điều kiện phải luôn đúng |
| Scope | Record, aggregate, tenant, toàn hệ thống hoặc xuyên service |
| Consistency guarantee | Strong, read-after-write, eventual hoặc quy tắc riêng |
| Protection mechanism | Transaction, lock, version, atomic operation, dedup |
| Observable evidence | Response, database, ledger, event, log |
| Test IDs | Các test xác minh invariant |

Bảng này giúp nối yêu cầu nghiệp vụ với dữ liệu, cơ chế bảo vệ và bằng chứng kiểm thử.

## 16. Những lỗi phân tích thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ tìm biến global trong code | Bỏ sót database, queue, cache và tài nguyên ngoài process | Theo dõi dữ liệu qua toàn bộ boundary |
| Chỉ kiểm tra từng request riêng lẻ | Không phát hiện interleaving | Thiết kế test nhiều tác nhân và lịch thực thi |
| Viết invariant mơ hồ | Không thể tạo oracle rõ ràng | Viết công thức, phạm vi và thời điểm kiểm tra |
| Chỉ kiểm tra từng bản ghi | Bỏ sót invariant giữa nhiều bản ghi | Kiểm tra aggregate và quan hệ toàn cục |
| Cho rằng có lock là đủ | Lock có thể đặt sai phạm vi hoặc không bao trùm toàn thao tác | Kiểm tra invariant dưới interleaving thực |
| Coi mọi stale read là lỗi | Báo lỗi giả với hệ thống eventual consistency | Đối chiếu guarantee và nguồn dữ liệu chuẩn |
| Chỉ kiểm tra response | Bỏ sót side effect hoặc dữ liệu cuối sai | Kiểm tra response cùng persisted state và event |
| Dùng sleep để tạo race | Test không ổn định | Dùng barrier, latch hoặc controlled scheduler |
| Bỏ qua retry và duplicate | Một ý định có thể tạo tác động nhiều lần | Bổ sung invariant về uniqueness/idempotency |
| Không xác định owner | Nhiều service cùng sửa một trạng thái không có quy tắc | Ghi rõ nguồn dữ liệu chuẩn và quyền cập nhật |

## 17. Quy trình áp dụng

1. **Đọc yêu cầu và luồng nghiệp vụ:** tìm tài nguyên, actor, trạng thái và side effect.
2. **Lập danh sách shared state:** bao gồm memory, database, cache, queue, file và dịch vụ ngoài.
3. **Xác định owner và access pattern:** ai đọc, ai ghi, thao tác nào có thể chồng lấn.
4. **Tách các thao tác nhiều bước:** tìm read-modify-write, check-then-act và các ranh giới transaction.
5. **Viết invariant:** diễn đạt bằng điều kiện cụ thể, nêu scope và trạng thái được tính.
6. **Xác định guarantee:** atomicity, ordering, consistency, retry và liveness.
7. **Chọn cơ chế bảo vệ cần xác minh:** lock, version, constraint, atomic update hoặc deduplication.
8. **Thiết kế interleaving:** chọn thứ tự có khả năng làm invariant sai và điều khiển bằng barrier/hook.
9. **Xác định oracle và evidence:** response, trạng thái cuối, ledger, event và log.
10. **Truy vết và duy trì:** liên kết test với requirement, resource, invariant và cơ chế đồng bộ.

### 17.1. Checklist review

- Đã nhận diện shared state ở mọi lớp, kể cả cache và dịch vụ ngoài chưa?
- Đã phân biệt local state với dữ liệu được chia sẻ chưa?
- Đã xác định owner, readers và writers chưa?
- Có thao tác read-modify-write hoặc check-then-act không?
- Invariant có được viết thành điều kiện kiểm tra cụ thể không?
- Phạm vi invariant là record, aggregate hay toàn hệ thống?
- Đã phân biệt precondition, postcondition, invariant và liveness chưa?
- Đã xác định thời điểm invariant phải được bảo toàn chưa?
- Có guarantee về atomicity, ordering và consistency rõ không?
- Test có tạo interleaving đồng thời một cách tái lập không?
- Có kiểm tra trạng thái cuối và side effect thay vì chỉ response không?
- Các bản sao dữ liệu có được đánh giá theo consistency model đúng không?
- Test ID có truy vết tới requirement và invariant không?

## 18. Kết luận

Nhận diện trạng thái chia sẻ là bước đầu để hiểu nhiều tác nhân có thể tác động lên cùng dữ liệu ở đâu và bằng cách nào. Hãy lần theo tài nguyên, owner, readers, writers và các chuỗi thao tác đọc/kiểm tra/ghi. Từ quy tắc nghiệp vụ, diễn đạt invariant thành điều kiện rõ ràng, xác định phạm vi và thời điểm điều kiện đó phải luôn đúng.

Khi đã có invariant, thiết kế test với nhiều tác nhân và interleaving có kiểm soát; kiểm tra response, trạng thái đã commit, side effect và consistency guarantee. Lock, transaction, version hay deduplication chỉ là cơ chế hỗ trợ. Bằng chứng quan trọng nhất là hệ thống giữ được invariant trong những lịch thực thi hợp lệ mà yêu cầu cho phép.
