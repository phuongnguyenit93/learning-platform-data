# Crash trước, trong hoặc sau khi ghi trạng thái

Một tiến trình có thể dừng ở bất kỳ thời điểm nào: trước khi bắt đầu ghi, giữa lúc cập nhật nhiều phần dữ liệu, ngay sau khi lưu thành công hoặc sau khi lưu nhưng trước khi gửi phản hồi cho bên gọi. Các thời điểm này tạo ra những kết quả rất khác nhau. Có trường hợp thao tác chưa xảy ra; có trường hợp dữ liệu chỉ được ghi một phần; cũng có trường hợp dữ liệu đã bền vững nhưng client không biết và gửi lại yêu cầu.

Kiểm thử độ tin cậy cần xác minh hệ thống giữ được các bất biến dữ liệu qua từng cửa sổ crash. Điều cần chứng minh là trạng thái nào được phép tồn tại sau khi tiến trình khởi động lại, thao tác nào phải được tiếp tục hoặc thử lại, và làm thế nào để tránh mất hoặc nhân đôi tác dụng nghiệp vụ. Một tiến trình khởi động lại thành công chưa đủ để kết luận dữ liệu đúng.

## 1. Một thao tác ghi có nhiều ranh giới quan trọng

Hãy xem một thao tác cập nhật trạng thái đơn hàng. Client gửi lệnh xác nhận thanh toán; ứng dụng kiểm tra điều kiện, cập nhật cơ sở dữ liệu, ghi sự kiện vào hàng đợi và trả kết quả cho client. Toàn bộ luồng có nhiều mốc:

1. Ứng dụng nhận request.
2. Kiểm tra quyền, trạng thái hiện tại và điều kiện nghiệp vụ.
3. Bắt đầu transaction hoặc chuẩn bị dữ liệu ghi.
4. Ghi dữ liệu vào bộ nhớ, buffer hoặc log giao dịch.
5. Commit transaction hoặc xác nhận dữ liệu đã được lưu theo cam kết.
6. Ghi checkpoint hoặc phát sự kiện cho thành phần tiếp theo.
7. Gửi response về client.

Crash ở mỗi mốc có thể để lại trạng thái khác nhau. Vì vậy, kịch bản kiểm thử phải xác định rõ đâu là điểm bắt đầu của thao tác, đâu là điểm commit, đâu là thời điểm dữ liệu được xem là bền vững, và đâu là thời điểm bên gọi được thông báo thành công.

Không phải mọi hệ thống đều có cùng thứ tự các bước. Một ứng dụng có thể ghi vào database trước rồi phát message; ứng dụng khác dùng transactional outbox; một hệ thống event-sourced có thể coi event log là nguồn dữ liệu chính. Hãy mô tả đúng đường ghi thực tế của kiến trúc đang kiểm thử trước khi chọn điểm tạo crash.

## 2. Ba cửa sổ crash cơ bản

### 2.1. Crash trước khi ghi trạng thái

Ở cửa sổ này, tiến trình đã nhận hoặc chuẩn bị xử lý request nhưng chưa lưu thay đổi nghiệp vụ. Sau khi tiến trình dừng, trạng thái bền vững có thể vẫn là trạng thái cũ.

Ví dụ, đơn hàng đang ở trạng thái PENDING. Ứng dụng nhận yêu cầu xác nhận thanh toán, kiểm tra hợp lệ rồi crash trước khi transaction được commit. Khi khởi động lại, đơn hàng vẫn phải ở PENDING; hệ thống không được hiển thị đã thanh toán nếu chưa có bằng chứng commit.

Các câu hỏi kiểm thử:

- Request đã được nhận nhưng chưa commit có được client gửi lại an toàn không?
- Hệ thống có lưu một trạng thái trung gian khiến đơn hàng bị kẹt không?
- Message hoặc job đã được đánh dấu hoàn tất trước khi thay đổi nghiệp vụ được lưu chưa?
- Sau restart, tác vụ có được đưa lại vào hàng đợi hoặc xử lý lại theo cơ chế phù hợp không?
- Retry có thể chạy đồng thời trên hai instance và tạo hai tác dụng phụ không?

Kết quả mong đợi thường là thao tác chưa commit không tạo ra thay đổi nghiệp vụ một phần. Tuy nhiên, nếu ứng dụng có bước bên ngoài database như gọi cổng thanh toán, gửi email hoặc phát message trước khi commit, cần kiểm tra riêng tác dụng phụ đó. Rollback database không thể tự thu hồi một giao dịch đã xảy ra ở hệ thống bên ngoài.

### 2.2. Crash trong khi ghi trạng thái

Đây là cửa sổ có nhiều rủi ro nhất khi thao tác gồm nhiều lần ghi hoặc nhiều thành phần lưu trữ. Tiến trình có thể dừng sau khi ghi một phần nhưng trước khi hoàn thành toàn bộ thay đổi.

Ví dụ, một thao tác chuyển tiền gồm:

- Trừ 100.000 đồng khỏi tài khoản A.
- Cộng 100.000 đồng vào tài khoản B.
- Ghi lịch sử giao dịch.
- Cập nhật trạng thái giao dịch thành COMPLETED.

Nếu các bước này không nằm trong cùng một transaction có tính nguyên tử, crash sau bước trừ tiền có thể khiến tài khoản A giảm nhưng tài khoản B chưa tăng. Nếu cập nhật trạng thái COMPLETED xảy ra quá sớm, hệ thống có thể báo giao dịch hoàn tất dù dữ liệu chưa đầy đủ.

Các rủi ro cần phân biệt:

- **Partial write:** chỉ một phần các trường hoặc bản ghi được cập nhật.
- **Torn write:** một đơn vị ghi bị chia nhỏ và chỉ một phần đến được nơi lưu trữ, tùy hệ thống và giả định về thiết bị.
- **Write reordering:** thứ tự ghi quan sát được sau sự cố khác với thứ tự chương trình đã phát ra, nếu lớp lưu trữ hoặc cache không bảo đảm thứ tự như ứng dụng giả định.
- **Transaction chưa commit:** thay đổi chưa được xác nhận và cần rollback hoặc recovery theo cơ chế của database.
- **Dual-write inconsistency:** database đã cập nhật nhưng message chưa phát, hoặc message đã phát nhưng database chưa commit.
- **Checkpoint không khớp:** tiến trình đánh dấu đã xử lý đến vị trí N dù dữ liệu tương ứng chưa được lưu bền vững.

Nếu các thay đổi thuộc cùng một đơn vị nghiệp vụ, nên có ranh giới transaction hoặc một giao thức phối hợp rõ ràng. Sau crash, hệ thống phải phục hồi về trạng thái thỏa mãn bất biến: ví dụ tổng số dư được bảo toàn, một giao dịch không bị ghi nhận hoàn tất hai lần và mọi message được phát đều có trạng thái nghiệp vụ tương ứng.

### 2.3. Crash sau khi ghi trạng thái nhưng trước khi xác nhận

Ở cửa sổ này, dữ liệu có thể đã commit thành công nhưng tiến trình dừng trước khi gửi response hoặc acknowledgment. Client chỉ thấy timeout hoặc kết nối bị đóng, nên không biết thao tác đã thành công hay chưa.

Đây là tình huống phổ biến dẫn đến retry trùng. Client gửi lại cùng lệnh; nếu server xử lý như một giao dịch mới, hệ thống có thể trừ tiền lần thứ hai, tạo đơn hàng thứ hai hoặc phát cùng một sự kiện nhiều lần.

Ví dụ:

1. Client gửi yêu cầu tạo đơn hàng với request key K.
2. Server lưu đơn hàng và commit thành công.
3. Server crash trước khi trả HTTP response.
4. Client timeout và gửi lại yêu cầu K.
5. Server cần nhận ra K đã được xử lý và trả lại kết quả đã lưu, thay vì tạo đơn hàng mới.

Để xử lý, hệ thống thường cần idempotency key hoặc business key duy nhất, lưu kết quả của thao tác cùng transaction, và định nghĩa rõ hành vi khi nhận lại request. Đối với message broker, cần xem xét acknowledgment, redelivery, consumer offset và idempotent consumer. Không nên giả định message chỉ được giao đúng một lần.

## 3. Phân biệt ghi vào bộ nhớ, commit và dữ liệu bền vững

Một lệnh ghi trả về thành công ở một lớp chưa chắc đồng nghĩa dữ liệu đã bền vững trước mọi loại sự cố. Cần hiểu ranh giới xác nhận của từng thành phần.

| Ranh giới | Ý nghĩa | Điều cần xác minh |
|---|---|---|
| Gán giá trị trong bộ nhớ | Trạng thái tiến trình đã thay đổi | Crash tiến trình có làm mất thay đổi chưa được lưu không? |
| Ghi vào buffer của ứng dụng hoặc hệ điều hành | Dữ liệu đã được chuyển sang một buffer | Sự cố tiến trình hoặc máy có làm mất buffer không? |
| Database báo commit | Transaction đã đạt điều kiện commit theo cấu hình database | Cam kết durability có phù hợp với cấu hình replication và flush không? |
| Storage xác nhận ghi | Lớp lưu trữ đã xác nhận thao tác | Xác nhận có bao gồm flush bền vững theo yêu cầu không? |
| Replica xác nhận | Một hoặc nhiều replica đã nhận dữ liệu | Chính sách quorum, consistency và failover có thể làm mất commit đã xác nhận không? |
| Client nhận acknowledgment | Bên gọi đã biết kết quả | Nếu response bị mất sau commit, retry có an toàn không? |

Các API như flush hoặc fsync có ý nghĩa phụ thuộc hệ điều hành, filesystem, thiết bị và cấu hình. Transaction database cũng có nhiều chế độ durability và replication. Vì vậy, không thể chỉ dựa vào tên hàm hoặc HTTP 200 để kết luận dữ liệu đã tồn tại sau mất điện hoặc mất node. Cần xác định cam kết lưu trữ thực tế của hệ thống và thử đúng loại sự cố nằm trong phạm vi cam kết.

Với file state được cập nhật bằng cách ghi file tạm rồi rename, thao tác rename có thể cung cấp tính nguyên tử về tên file trong một số điều kiện filesystem, nhưng tính nguyên tử không tự đồng nghĩa dữ liệu và metadata đã bền vững qua mất điện. Cần kiểm tra quy tắc flush file, thư mục cha và filesystem cụ thể. Không khái quát hành vi của một môi trường sang mọi hệ điều hành hoặc thiết bị.

## 4. Những bất biến cần xác định trước khi tạo crash

Một kịch bản crash chỉ có thể đánh giá đúng/sai khi có tiêu chí dữ liệu rõ ràng. Hãy viết bất biến theo cách có thể kiểm tra tự động.

Ví dụ:

- Mỗi business key chỉ có tối đa một đơn hàng đang hiệu lực.
- Một payment operation chỉ có thể được ghi nhận thành công một lần.
- Tổng số tiền trong một giao dịch chuyển tiền được bảo toàn.
- Trạng thái COMPLETED chỉ tồn tại khi mọi dữ liệu bắt buộc đã commit.
- Checkpoint không vượt qua bản ghi cuối cùng đã được xử lý bền vững.
- Mọi message đã phát đều có thể liên kết với một thay đổi nghiệp vụ hợp lệ.
- Một request retry cùng idempotency key trả về cùng kết quả nghiệp vụ.
- Sau recovery, dữ liệu nằm trong giới hạn RPO đã định và dịch vụ đạt lại tiêu chí RTO.

Tách hai loại tiêu chí:

1. **Safety:** điều gì tuyệt đối không được xảy ra, chẳng hạn mất tiền, ghi trùng hoặc bỏ qua trạng thái.
2. **Liveness:** điều gì cuối cùng phải xảy ra, chẳng hạn request còn dang dở được retry, backlog được xử lý và dịch vụ trở lại phục vụ.

Một hệ thống có thể giữ safety bằng cách không xử lý thêm bất kỳ request nào, nhưng như vậy chưa đạt liveness. Ngược lại, xử lý lại thật nhanh nhưng tạo bản ghi trùng cũng không đạt safety. Kiểm thử độ tin cậy phải xác minh cả hai.

## 5. Lập ma trận điểm crash

Thay vì chỉ kill tiến trình ngẫu nhiên, hãy xác định các điểm có ý nghĩa trong luồng ghi. Với mỗi điểm, ghi trạng thái trước crash, trạng thái bền vững có thể tồn tại, kết quả mong đợi sau recovery và phép kiểm tra.

| Điểm crash | Trạng thái có thể tồn tại | Kết quả mong đợi |
|---|---|---|
| Trước khi bắt đầu transaction | Dữ liệu cũ | Request có thể retry; không có thay đổi một phần |
| Sau khi đọc dữ liệu, trước khi ghi | Dữ liệu cũ | Không phát sinh tác dụng phụ |
| Sau một lần ghi nhưng trước commit | Transaction chưa hoàn tất | Rollback hoặc recovery theo transaction; không lộ trạng thái nửa chừng |
| Trong lúc ghi nhiều file/bản ghi | Một phần dữ liệu có thể đã đến storage | Phục hồi về trạng thái hợp lệ hoặc hoàn tất theo giao thức đã thiết kế |
| Sau commit, trước checkpoint | Dữ liệu nghiệp vụ đã commit nhưng offset/checkpoint cũ | Có thể xử lý lại mà không nhân đôi tác dụng |
| Sau commit, trước khi phát message | Database đã cập nhật, message chưa phát | Outbox hoặc cơ chế tương đương phát lại được |
| Sau khi phát message, trước acknowledgment | Consumer hoặc broker có thể giao lại | Consumer xử lý idempotent, không nhân đôi tác dụng |
| Sau khi commit, trước response | Dữ liệu đã lưu nhưng client chưa biết | Retry trả lại kết quả cũ bằng idempotency key |
| Sau response | Client đã nhận kết quả | Trạng thái vẫn bền vững theo cam kết khi restart hoặc failover |

Ma trận cần điều chỉnh theo kiến trúc. Nếu ứng dụng dùng database transaction duy nhất, một số điểm bên trong transaction có thể được database bảo vệ. Nếu ghi đồng thời database và broker, cần kiểm tra các cửa sổ giữa hai hệ thống. Nếu state nằm trong file, cần kiểm tra thứ tự ghi, flush, rename và recovery.

## 6. Thiết kế fault injection để kiểm tra crash

### 6.1. Tạo điểm dừng có kiểm soát

Để kiểm tra từng cửa sổ, có thể thêm test hook trong môi trường kiểm thử hoặc dùng cơ chế fault injection ở ranh giới tiến trình. Ví dụ, ứng dụng phát tín hiệu test-only sau khi:

- Nhận request nhưng trước khi bắt đầu transaction.
- Ghi bản ghi đầu tiên nhưng chưa commit.
- Commit thành công nhưng trước khi phát message.
- Phát message nhưng trước khi ghi checkpoint.
- Commit xong nhưng trước khi gửi response.

Test hook nên chỉ tồn tại trong build hoặc cấu hình kiểm thử, có thể kích hoạt rõ ràng theo request ID và tự tắt sau khi dùng. Không để endpoint tạo crash có thể bị gọi trong production. Khi không thể thêm hook, có thể điều khiển tiến trình bằng supervisor hoặc công cụ thử nghiệm, nhưng cần chứng minh thời điểm dừng thực sự trùng với cửa sổ mong muốn.

### 6.2. Phân biệt các loại sự cố

Không phải mọi kiểu dừng tiến trình đều kiểm tra cùng một giả định:

- **Graceful shutdown:** ứng dụng có cơ hội nhận tín hiệu, ngừng nhận việc mới, hoàn tất hoặc hủy công việc đang chạy và flush dữ liệu theo thiết kế.
- **Forced process termination:** tiến trình bị dừng ngay, không chạy cleanup handler.
- **Process crash:** tiến trình lỗi hoặc runtime abort bất ngờ.
- **Container/node restart:** môi trường chạy bị thay thế hoặc node mất khả năng phục vụ.
- **Power loss/storage failure:** kiểm tra durability ở lớp máy và lưu trữ, có phạm vi khác với kill một process.

SIGTERM thường cho phép tiến trình thực hiện xử lý shutdown nếu ứng dụng bắt và xử lý tín hiệu. SIGKILL không cho tiến trình cơ hội chạy cleanup. Tuy nhiên, kill process không mô phỏng đầy đủ mất điện hoặc lỗi thiết bị lưu trữ: kernel và cache của máy vẫn có thể tiếp tục hoạt động. Báo cáo phải gọi đúng loại fault đã tạo.

### 6.3. Quy trình cho mỗi điểm crash

1. Tạo dữ liệu ban đầu đã biết và ghi lại các business key.
2. Gửi thao tác ghi với request ID hoặc idempotency key cố định.
3. Kích hoạt test hook tại điểm crash đã chọn.
4. Xác nhận tiến trình thực sự dừng và ghi lại thời điểm, exit reason.
5. Khởi động lại theo quy trình vận hành bình thường.
6. Đợi recovery, replay hoặc reconciliation hoàn tất theo tiêu chí đã đặt.
7. Đọc trạng thái từ nguồn dữ liệu có thẩm quyền.
8. Gửi lại request nếu tình huống yêu cầu retry; xác minh không có tác dụng phụ trùng.
9. Kiểm tra message, checkpoint, log và các bản ghi liên quan.
10. Ghi kết quả so với safety/liveness invariants.

Chạy mỗi điểm nhiều lần với dữ liệu và điều kiện tương đương. Một lần thành công không chứng minh mọi interleaving đều an toàn. Cần bổ sung các lần thử với tải đồng thời, nhiều request, retry và thay đổi trạng thái dependency nếu đó là rủi ro thực tế.

## 7. Phục hồi: rollback, replay, checkpoint và idempotency

### 7.1. Transaction và write-ahead log

Database có thể dùng write-ahead log (WAL) hoặc cơ chế tương tự để khôi phục transaction sau crash. Ý tưởng chung là ghi thông tin phục hồi cần thiết trước khi coi thay đổi tương ứng là đã commit. Sau restart, database có thể redo các thay đổi đã commit và undo hoặc bỏ qua transaction chưa commit theo quy tắc của engine.

Kiểm thử cần xác minh:

- Transaction chưa commit không để lại trạng thái nghiệp vụ nửa chừng.
- Transaction đã commit được giữ lại theo durability contract.
- Recovery hoàn tất trước khi ứng dụng nhận traffic cần đọc/ghi dữ liệu đó.
- Không có bản ghi hoặc index bị lệch sau recovery.
- Log được replay đúng thứ tự và checkpoint không bỏ qua phần chưa xử lý.

Chi tiết WAL, redo/undo và checkpoint khác nhau theo database. Hãy dựa vào tài liệu và cấu hình của engine đang dùng; không giả định mọi database có cùng quy trình.

### 7.2. Idempotency cho request và consumer

Idempotency giúp cùng một lệnh được gửi nhiều lần nhưng chỉ tạo một tác dụng nghiệp vụ. Một cách triển khai phổ biến là lưu idempotency key, trạng thái xử lý và kết quả trong cùng transaction với dữ liệu nghiệp vụ.

Luồng đơn giản:

1. Client gửi request kèm key K.
2. Server tìm K trong bảng idempotency.
3. Nếu K đã hoàn tất, trả lại kết quả đã lưu.
4. Nếu K chưa tồn tại, tạo bản ghi đang xử lý và thực hiện thay đổi nghiệp vụ trong transaction.
5. Lưu kết quả cuối cùng và commit.
6. Nếu client retry sau timeout, server trả kết quả theo K.

Phải xác định thời gian lưu key, phạm vi duy nhất và cách xử lý hai request đồng thời cùng key. Nếu key hết hạn quá sớm, retry muộn có thể tạo tác dụng mới. Nếu key không được commit cùng thay đổi nghiệp vụ, vẫn có cửa sổ crash gây trùng.

### 7.3. Transactional outbox và inbox

Dual-write giữa database và message broker dễ tạo hai trạng thái không khớp. Transactional outbox ghi thay đổi nghiệp vụ và bản ghi sự kiện cần phát trong cùng transaction database. Một publisher đọc outbox và gửi message sau đó. Nếu publisher crash sau khi gửi nhưng trước khi đánh dấu đã gửi, message có thể được gửi lại; consumer vẫn cần idempotent hoặc dùng inbox/deduplication.

Kiểm thử các cửa sổ:

- Crash trước khi transaction ghi outbox commit: không có thay đổi nghiệp vụ và không có event.
- Crash sau commit nhưng trước khi publisher gửi: outbox còn đó và event được gửi sau recovery.
- Crash sau khi broker nhận event nhưng trước khi publisher đánh dấu hoàn tất: event có thể gửi lại, consumer không nhân đôi tác dụng.
- Crash consumer sau khi ghi dữ liệu nhưng trước acknowledgment: message được giao lại, consumer nhận diện đã xử lý.

Outbox giảm nguy cơ mất sự kiện giữa database và broker, nhưng không tự đảm bảo giao đúng một lần xuyên suốt hệ thống. Cần kiểm tra khả năng deduplicate và tính idempotent ở từng ranh giới.

### 7.4. Checkpoint và replay

Với stream hoặc batch, checkpoint cho biết vị trí xử lý đã hoàn tất. Nếu checkpoint được ghi trước dữ liệu, crash có thể làm hệ thống bỏ qua bản ghi chưa lưu. Nếu dữ liệu được ghi trước checkpoint, crash có thể khiến bản ghi được xử lý lại. Trường hợp thứ hai thường an toàn hơn khi tác vụ idempotent.

Hãy xác định thứ tự commit dữ liệu và checkpoint, phạm vi checkpoint, cách replay và quy tắc xử lý trùng. Sau crash, kiểm tra không có khoảng trống giữa vị trí đã xác nhận và dữ liệu thực tế.

## 8. Ví dụ: crash khi xác nhận đơn hàng

Giả sử một dịch vụ nhận yêu cầu xác nhận đơn hàng với idempotency key K. Transaction database cập nhật đơn hàng từ PENDING sang PAID, ghi bản ghi thanh toán nội bộ và thêm sự kiện OrderPaid vào outbox. Sau commit, publisher gửi event đến broker. Client nhận response khi server hoàn tất bước xử lý đồng bộ.

Các điểm thử:

| Điểm dừng | Trạng thái kỳ vọng sau restart | Phép kiểm tra |
|---|---|---|
| Trước transaction | Đơn hàng vẫn PENDING | Gửi lại K; chỉ một lần xác nhận được tạo |
| Trong transaction, trước commit | Transaction được rollback hoặc recovery theo engine | Không có trạng thái PAID một phần |
| Sau commit, trước response | Đơn hàng PAID, outbox có event | Gửi lại K; nhận cùng kết quả, không tạo thanh toán thứ hai |
| Sau commit, trước publish | Đơn hàng PAID, event còn trong outbox | Publisher gửi event sau recovery |
| Sau publish, trước đánh dấu outbox sent | Broker có thể đã nhận event | Consumer deduplicate theo event ID |
| Consumer đã ghi kết quả, trước ack | Dữ liệu phía consumer đã cập nhật | Redelivery không tạo tác dụng phụ lần hai |

Sau mỗi lần thử, đối soát số đơn hàng, số bản ghi thanh toán, trạng thái outbox, số event, trạng thái consumer và kết quả trả về khi retry. Không chỉ kiểm tra log của service khởi động lại.

Giả sử server commit đơn hàng thành PAID nhưng crash trước response. Client timeout rồi gửi lại key K. Nếu server tạo một payment record thứ hai, bài test thất bại dù đơn hàng cuối cùng vẫn ở PAID. Một kiểm tra chỉ nhìn trạng thái đơn hàng sẽ bỏ sót lỗi; cần đối soát cả các tác dụng phụ.

## 9. Liên hệ với RTO, RPO và SLI/SLO

Crash test thường tập trung vào tính đúng đắn dữ liệu, nhưng cũng cần xác minh thời gian phục hồi và chất lượng phục vụ:

- **RTO:** tính từ mốc gián đoạn theo định nghĩa đã thống nhất đến khi dịch vụ thực sự đạt lại tiêu chí phục vụ. Khởi động process hoặc mở cổng mạng chưa đủ nếu recovery/replay còn chạy và request chưa được xử lý an toàn.
- **RPO:** xác định điểm dữ liệu mới nhất có thể khôi phục và so sánh với các giao dịch đã được xác nhận trước sự cố. Cần ghi rõ giao dịch nào bị mất, được replay hoặc phải xử lý lại.
- **SLI:** theo dõi tỷ lệ request thành công, latency, throughput, lỗi và backlog trước, trong và sau crash.
- **SLO/error budget:** đánh giá ảnh hưởng của sự cố theo cửa sổ đo đã định; không suy ra SLO dài hạn chỉ từ một lần restart thành công.

Đối với crash sau commit nhưng trước response, request có thể bị client xem là thất bại trong khi dữ liệu đã được lưu. SLI phía client và trạng thái database vì vậy có thể khác nhau. Báo cáo cần nêu cả hai góc nhìn và chính sách xử lý retry.

## 10. Checklist thiết kế và đánh giá crash test

| Nhóm | Câu hỏi cần xác minh |
|---|---|
| Đường ghi | Đã mô tả các bước nhận request, transaction, commit, publish/checkpoint và acknowledgment chưa? |
| Ranh giới durability | Đã biết lớp nào xác nhận dữ liệu và cam kết đó bao gồm loại sự cố nào chưa? |
| Điểm crash | Đã thử trước, trong và sau commit; trước và sau response; các cửa sổ giữa hai hệ thống chưa? |
| Safety invariant | Có kiểm tra mất dữ liệu, ghi trùng, trạng thái nửa chừng và sai thứ tự không? |
| Liveness invariant | Request, job, message và backlog có được tiếp tục xử lý sau recovery không? |
| Retry/idempotency | Retry cùng key có trả kết quả cũ và tránh tác dụng phụ trùng không? |
| Transaction/recovery | Transaction chưa commit được rollback; transaction đã commit được giữ theo cam kết không? |
| Outbox/inbox | Event có được phát lại sau crash và consumer có deduplicate không? |
| Checkpoint/replay | Checkpoint có khớp với dữ liệu đã xử lý bền vững không? |
| Phục hồi | Có đo RTO, RPO, SLI và thời gian backlog trở về bình thường không? |
| Bằng chứng | Có request ID, business key, event ID, timestamp, exit reason và kết quả đối soát không? |
| Phạm vi fault | Đã phân biệt kill process, crash, restart node và mất điện/storage failure chưa? |

## 11. Mẫu báo cáo một lần thử crash

**Mục tiêu:** [bất biến dữ liệu hoặc hành vi phục hồi cần xác minh].

**Đường ghi:** [các bước từ request đến commit, publish/checkpoint và response].

**Điểm crash:** [mốc cụ thể, loại fault, cách kích hoạt và bằng chứng xác nhận].

**Trạng thái trước crash:** [business key, transaction, checkpoint, event và dữ liệu liên quan].

**Trạng thái sau recovery:** [bản ghi, message, checkpoint, retry và kết quả đối soát].

**SLI và phục hồi:** [tỷ lệ lỗi, latency, backlog, RTO, RPO và thời điểm đạt lại tiêu chí].

**Kết luận:** [invariant đạt/không đạt, tác dụng phụ trùng hoặc mất, giới hạn và kịch bản cần bổ sung].

Kết luận phải gọi đúng điểm crash và loại sự cố. “Kill process sau commit” không chứng minh dữ liệu tồn tại sau mất điện; “server trả HTTP 200” không chứng minh client đã nhận response; “job thành công” không chứng minh không có bản ghi trùng. Hãy nêu chính xác điều gì đã được thử và dữ liệu nào đã được đối soát.

## 12. Ghi nhớ

Crash trước khi ghi thường kiểm tra khả năng retry và việc không tạo thay đổi ngoài ý muốn. Crash trong khi ghi kiểm tra tính nguyên tử, rollback, recovery và khả năng tránh trạng thái một phần. Crash sau khi ghi nhưng trước acknowledgment kiểm tra idempotency và cách xử lý kết quả không chắc chắn ở phía client.

Để kiểm thử độ tin cậy, cần lập ma trận điểm crash theo đường ghi thực tế, định nghĩa safety và liveness invariants, tạo fault có kiểm soát, khởi động lại theo quy trình vận hành và đối soát dữ liệu từ nguồn có thẩm quyền. Transaction, WAL, outbox, inbox, checkpoint và replay là các cơ chế có thể hỗ trợ phục hồi, nhưng phải được kiểm tra tại đúng ranh giới của chúng. Chỉ khi dữ liệu đúng, tác dụng phụ không bị nhân đôi và dịch vụ trở lại đạt SLI/SLO trong mục tiêu phục hồi, ta mới có bằng chứng đáng tin cậy cho kịch bản đã thử.
