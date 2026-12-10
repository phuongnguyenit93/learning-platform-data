# Nhất quán giữa dữ liệu được sao lưu ở nhiều thành phần

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), một ứng dụng thường lưu trạng thái trên nhiều thành phần: cơ sở dữ liệu giao dịch, object storage, message broker, hệ thống tìm kiếm, cache và dịch vụ bên ngoài. Sao lưu từng thành phần thành công riêng lẻ chưa bảo đảm có thể khôi phục một ứng dụng nhất quán. Nếu các bản sao lưu phản ánh những thời điểm khác nhau, dữ liệu có thể tham chiếu đến tệp chưa được lưu, thông điệp đã xử lý nhưng giao dịch chưa được ghi, hoặc trạng thái nghiệp vụ không khớp giữa các dịch vụ.

Bài học này hướng dẫn cách xác định nhóm dữ liệu cần khôi phục cùng nhau, tạo điểm nhất quán xuyên thành phần, ghi nhận checkpoint và watermark, phối hợp snapshot với log giao dịch và hàng đợi, rồi kiểm chứng bằng quy trình restore. Trọng tâm là chứng minh rằng dữ liệu sau khôi phục tạo thành một trạng thái nghiệp vụ có thể tiếp tục xử lý, đáp ứng yêu cầu RPO/RTO và không phát sinh giao dịch thiếu, trùng hoặc mâu thuẫn.

Sau bài học, bạn có thể:

- Giải thích vì sao backup riêng từng thành phần có thể tạo ra trạng thái không nhất quán.
- Phân biệt crash-consistent, application-consistent và transaction-consistent backup.
- Xác định các thành phần, quan hệ tham chiếu và luồng sự kiện cần đưa vào cùng một recovery set.
- Thiết kế checkpoint hoặc consistency point xuyên cơ sở dữ liệu, object storage và message broker.
- Phối hợp snapshot, transaction log, queue offset và watermark để tạo điểm khôi phục có thể kiểm chứng.
- Xây dựng kịch bản restore và đối soát dữ liệu sau khi khôi phục.
- Thu thập bằng chứng về tính nhất quán, RPO, RTO và khả năng tiếp tục xử lý.

## 1. Vì sao phải bảo đảm nhất quán giữa nhiều thành phần?

Một hệ thống hiện đại hiếm khi lưu toàn bộ trạng thái trong một cơ sở dữ liệu duy nhất. Ví dụ, một dịch vụ quản lý đơn hàng có thể lưu:

- Thông tin đơn hàng, trạng thái thanh toán và mã khách hàng trong cơ sở dữ liệu quan hệ.
- Hóa đơn, ảnh sản phẩm hoặc tệp đính kèm trong object storage.
- Sự kiện đơn hàng cần xử lý trong message broker.
- Bản sao dữ liệu phục vụ tìm kiếm trong search index.
- Trạng thái phiên hoặc dữ liệu tăng tốc trong cache.
- Bản ghi đối soát hoặc thông tin giao dịch ở hệ thống thanh toán bên ngoài.

Các thành phần này thường được cập nhật theo những cơ chế và thời điểm khác nhau. Một giao dịch nghiệp vụ có thể ghi metadata trước, tải tệp sau, rồi phát sự kiện vào hàng đợi. Nếu backup diễn ra giữa các bước, bản sao lưu của từng thành phần có thể đều hợp lệ về mặt kỹ thuật nhưng không thể kết hợp thành một trạng thái nghiệp vụ hợp lệ.

Ví dụ, cơ sở dữ liệu được sao lưu sau khi đơn hàng đã ghi nhận tham chiếu đến hóa đơn, nhưng object storage được sao lưu trước khi tệp hóa đơn được tải lên. Khi khôi phục, bản ghi đơn tồn tại nhưng tệp được tham chiếu bị thiếu. Trường hợp ngược lại cũng có thể xảy ra: object storage chứa tệp mới nhưng database được khôi phục về thời điểm trước khi tạo bản ghi sở hữu tệp, tạo ra dữ liệu mồ côi.

Một ví dụ khác liên quan đến message broker: worker đã đọc và xử lý một sự kiện, cập nhật database, nhưng offset của consumer chưa được ghi nhận vào bản backup tương ứng. Sau khôi phục, sự kiện có thể được đọc lại. Nếu xử lý không idempotent, đơn hàng hoặc khoản thanh toán có thể bị áp dụng hai lần. Nếu offset được khôi phục ở vị trí quá mới so với database, một sự kiện chưa được áp dụng có thể bị bỏ qua.

Vì vậy, mục tiêu không chỉ là lưu được các byte của từng thành phần. Mục tiêu là khôi phục được một tập trạng thái có quan hệ đúng với nhau.

## 2. Xác định recovery set và quan hệ dữ liệu

Recovery set là tập hợp thành phần và dữ liệu cần được khôi phục phối hợp để một quy trình nghiệp vụ hoạt động đúng. Không phải mọi thành phần đều cần backup cùng một cách hoặc cùng thời điểm. Cần xác định nguồn dữ liệu chính, dữ liệu dẫn xuất, dữ liệu có thể tái tạo và dữ liệu thuộc hệ thống bên ngoài.

### 2.1 Lập bản đồ nguồn dữ liệu

Với từng thành phần, ghi rõ:

| Thành phần | Loại dữ liệu | Vai trò | Quan hệ cần bảo toàn |
|---|---|---|---|
| Transaction database | Đơn hàng, thanh toán, khách hàng | Nguồn sự thật cho giao dịch | Khóa chính, khóa ngoại, trạng thái giao dịch |
| Object storage | Hóa đơn, tệp đính kèm, ảnh | Nội dung được database tham chiếu | Object key, version, checksum, metadata |
| Message broker | Sự kiện và thông điệp chưa xử lý | Chuyển trạng thái bất đồng bộ | Partition, offset, event ID, thứ tự |
| Search index | Bản sao dữ liệu để truy vấn | Dữ liệu dẫn xuất | Version hoặc watermark so với nguồn |
| Cache | Dữ liệu tạm hoặc tăng tốc | Có thể tái tạo trong nhiều trường hợp | TTL, key version, quy tắc làm mới |
| Analytics store | Dữ liệu tổng hợp và lịch sử phân tích | Báo cáo, phân tích | Batch watermark, nguồn và phiên bản dữ liệu |
| External provider | Trạng thái thanh toán, vận chuyển hoặc định danh | Nguồn trạng thái ngoài quyền kiểm soát backup | External transaction ID, reconciliation status |

Với mỗi dữ liệu, hãy trả lời:

- Thành phần nào là nguồn sự thật?
- Thành phần nào chỉ là bản sao hoặc dữ liệu dẫn xuất?
- Có tham chiếu chéo nào giữa các thành phần không?
- Dữ liệu được cập nhật đồng bộ hay bất đồng bộ?
- Có thể tái tạo từ nguồn khác hay bắt buộc phải backup?
- Nếu hai thành phần phản ánh thời điểm khác nhau, hậu quả nghiệp vụ là gì?

Search index hoặc cache có thể được tái tạo từ database và sự kiện, nhưng việc tái tạo có thể mất thời gian và ảnh hưởng RTO. Ngược lại, một tệp do khách hàng tải lên có thể không thể tái tạo, vì vậy object storage cần được bảo vệ cùng metadata tham chiếu trong database.

### 2.2 Phân loại quan hệ

Có thể chia quan hệ giữa các thành phần thành các nhóm:

- **Quan hệ sở hữu/tham chiếu:** database lưu object key hoặc ID của tài nguyên nằm ở nơi khác.
- **Quan hệ sự kiện:** một thành phần phát event để thành phần khác cập nhật trạng thái.
- **Quan hệ bản sao:** search index hoặc analytics store phản ánh dữ liệu từ nguồn chính.
- **Quan hệ thứ tự:** một sự kiện chỉ hợp lệ sau khi một giao dịch hoặc checkpoint trước đó hoàn tất.
- **Quan hệ bên ngoài:** hệ thống nội bộ giữ ID tham chiếu đến giao dịch ở nhà cung cấp khác.

Từ bản đồ này, xác định thành phần nào phải khôi phục cùng một consistency point, thành phần nào có thể khôi phục sau rồi tái tạo, và thành phần nào cần đối soát với hệ thống bên ngoài.

## 3. Các mức nhất quán của backup

Các bản sao lưu có thể bảo đảm những mức nhất quán khác nhau. Cần biết chính xác mức nào được cung cấp bởi công nghệ backup và mức nào phải được ứng dụng bổ sung.

### 3.1 Crash-consistent

Crash-consistent backup tương tự trạng thái dữ liệu khi hệ thống dừng đột ngột tại một thời điểm. Các block hoặc file được chụp nhất quán ở cấp lưu trữ, nhưng ứng dụng có thể chưa hoàn tất giao dịch đang chạy.

Cơ sở dữ liệu có thể tự phục hồi bằng transaction log hoặc write-ahead log (WAL) khi khởi động. Tuy nhiên, nếu nhiều volume hoặc nhiều dịch vụ được snapshot độc lập, chúng có thể phản ánh các thời điểm khác nhau. Crash consistency ở từng volume không tự động tạo ra tính nhất quán xuyên ứng dụng.

### 3.2 Application-consistent

Application-consistent backup phối hợp với ứng dụng để đưa dữ liệu về trạng thái có thể sao lưu. Ứng dụng có thể flush buffer, tạm dừng ghi, hoàn tất hoặc đánh dấu giao dịch đang chạy, tạo checkpoint và xác nhận đã sẵn sàng trước khi snapshot.

Cách này giúp giảm khả năng backup chứa trạng thái dang dở ở một thành phần. Tuy nhiên, nếu ứng dụng gồm nhiều dịch vụ độc lập, cần có giao thức điều phối để tất cả thành phần liên quan cùng tham gia checkpoint.

### 3.3 Transaction-consistent

Transaction-consistent backup bảo đảm điểm khôi phục tương ứng với ranh giới giao dịch đã cam kết theo định nghĩa của hệ thống. Các thay đổi thuộc một giao dịch phải được giữ đầy đủ hoặc không xuất hiện như một phần đã hoàn tất.

Với một cơ sở dữ liệu đơn, transaction log và cơ chế snapshot có thể hỗ trợ khôi phục đến một điểm giao dịch. Với nhiều database hoặc nhiều dịch vụ, tính nhất quán giao dịch xuyên thành phần thường cần checkpoint ứng dụng, event log, version hoặc quy tắc đối soát bổ sung.

| Mức | Bảo đảm chính | Giới hạn cần lưu ý |
|---|---|---|
| Crash-consistent | Dữ liệu lưu trữ có thể được đọc sau tình huống dừng đột ngột | Có thể chứa giao dịch dang dở; các volume có thể lệch thời điểm |
| Application-consistent | Ứng dụng đã chuẩn bị trạng thái trước khi chụp | Cần mọi thành phần liên quan tham gia hoặc có cách tái đồng bộ |
| Transaction-consistent | Trạng thái khôi phục tuân theo ranh giới giao dịch | Giao dịch phân tán cần cơ chế phối hợp hoặc đối soát riêng |

Không nên dùng từ “consistent” trong báo cáo mà không nói rõ nhất quán ở cấp nào, giữa những thành phần nào và bằng chứng nào xác nhận điều đó.

## 4. Tạo consistency point xuyên thành phần

Consistency point là mốc logic mà các thành phần có thể dùng để xác định dữ liệu thuộc cùng một trạng thái khôi phục. Mốc này không nhất thiết là cùng một timestamp vật lý. Trong hệ thống bất đồng bộ, timestamp có thể không đủ để mô tả thứ tự và mức hoàn tất; cần dùng sequence, transaction ID, log position hoặc watermark.

### 4.1 Checkpoint ứng dụng

Một quy trình checkpoint phối hợp có thể gồm:

1. Tạo một checkpoint ID duy nhất.
2. Yêu cầu các thành phần liên quan chuẩn bị trạng thái.
3. Ngừng nhận hoặc tạm giữ những thay đổi mới ở phạm vi đã xác định, nếu cần.
4. Hoàn tất giao dịch đang chạy hoặc ghi nhận chính xác trạng thái chưa hoàn tất.
5. Flush dữ liệu và log cần thiết.
6. Ghi lại database transaction position, queue offset, object version và watermark của các bản sao.
7. Tạo snapshot hoặc backup cho từng thành phần.
8. Xác minh mọi thành phần đã tạo bản backup thuộc cùng checkpoint.
9. Ghi manifest tổng hợp và đánh dấu checkpoint hoàn tất.
10. Cho phép luồng ghi tiếp tục nếu đã tạm dừng.

Có thể hình dung một checkpoint C-104 liên kết snapshot database tại log position L, object manifest tại version set V, broker offsets O và search watermark W. Manifest tổng hợp xác nhận các thành phần này thuộc cùng một checkpoint.

Manifest cần lưu ID, thời điểm, thành phần, định danh backup, version hoặc log position, trạng thái xác minh và checksum. Nếu một thành phần không tạo được bản backup, checkpoint phải được đánh dấu chưa hoàn tất hoặc có quy tắc phục hồi thay thế rõ ràng. Không gộp một số bản backup từ checkpoint khác nhau rồi gọi đó là một consistency set nếu chưa chứng minh chúng có thể phối hợp.

### 4.2 Quiesce và write barrier

Quiesce là tạm đưa ứng dụng vào trạng thái ít thay đổi hoặc không nhận ghi mới trong khoảng thời gian cần thiết. Write barrier là mốc mà các thay đổi mới được chặn, phân loại hoặc chuyển sang vùng chờ để tạo điểm snapshot.

Có thể áp dụng theo nhiều mức:

- Tạm dừng toàn bộ ghi trong một khoảng ngắn.
- Tạm dừng một loại giao dịch hoặc một tenant.
- Cho phép ghi tiếp nhưng đánh dấu các thay đổi sau checkpoint để replay.
- Dùng snapshot nhất quán ở từng nguồn và ghi lại vị trí log/event để khôi phục phối hợp.

Tạm dừng toàn bộ ghi dễ hiểu nhưng có thể ảnh hưởng khả dụng. Write barrier theo phạm vi giảm gián đoạn nhưng đòi hỏi logic ứng dụng chính xác. Nếu có giao dịch đang thực hiện qua nhiều dịch vụ, cần xác định cách hoàn tất, rollback hoặc ghi nhận trạng thái trung gian trước khi chụp.

### 4.3 Không chỉ dựa vào timestamp

Đồng hồ giữa các máy có thể lệch, sự kiện có thể đến trễ và một giao dịch có thể ghi dữ liệu ở nhiều nơi theo thứ tự khác nhau. Hai snapshot có timestamp gần nhau chưa chắc phản ánh cùng một trạng thái logic.

Dùng thêm các mốc như:

- database commit sequence hoặc WAL/LSN position;
- transaction ID hoặc commit ID;
- broker partition offset;
- object version ID hoặc manifest version;
- event sequence number;
- application checkpoint ID;
- watermark cho batch hoặc dữ liệu dẫn xuất.

Timestamp vẫn hữu ích để dựng timeline, nhưng mốc logic mới giúp xác định những thay đổi nào đã được commit và cần replay.

## 5. Phối hợp database, object storage và message broker

Ba loại thành phần này thường xuất hiện cùng nhau và có những vấn đề nhất quán riêng.

### 5.1 Database và transaction log

Database snapshot thường cần đi cùng transaction log để khôi phục đến một điểm cụ thể. Khi tạo backup, lưu thông tin xác định vị trí log tương ứng với snapshot. Trong quá trình restore, áp dụng snapshot nền rồi replay log đến recovery point đã chọn.

Cần kiểm tra:

- snapshot có hoàn chỉnh và đọc được không;
- transaction log có liên tục từ điểm snapshot đến recovery point không;
- log có bị thiếu, hỏng hoặc hết retention không;
- recovery point có nằm trong phạm vi dữ liệu cần khôi phục không;
- các giao dịch được commit trước checkpoint có xuất hiện đầy đủ không.

Nếu backup database được tạo ở checkpoint C nhưng object manifest thuộc checkpoint trước đó, cần biết có thể replay hoặc tái tạo các object mới hơn hay không. Nếu không, recovery set chưa có tính nhất quán.

### 5.2 Object storage và metadata

Object storage thường lưu nội dung, còn database lưu metadata và tham chiếu. Hai phần cần được liên kết bằng object key, version ID và checksum.

Một quy trình ghi an toàn có thể tải object trước, xác minh checksum, rồi mới commit metadata tham chiếu. Hoặc nếu metadata được ghi trước, ứng dụng cần trạng thái pending và cơ chế hoàn tất/rollback. Khi backup, cần bảo đảm các object được tham chiếu bởi database tại checkpoint đều nằm trong backup hoặc có thể truy xuất bằng version đã lưu.

Khi restore, kiểm tra:

- mọi tham chiếu trong database có object tương ứng;
- object có đúng version và checksum;
- không có object quan trọng bị thiếu;
- object mồ côi có được giữ, tái liên kết hoặc dọn theo chính sách;
- metadata và quyền truy cập được khôi phục đầy đủ.

Không chỉ kiểm tra số lượng file. Một tập object có đủ số lượng vẫn có thể chứa nội dung sai version hoặc sai checksum.

### 5.3 Message broker và consumer offset

Message broker lưu sự kiện chưa xử lý hoặc đã được giữ lại theo retention. Khi restore database và broker, cần phối hợp offset với trạng thái consumer và giao dịch đã commit.

Một số cách tiếp cận:

- Khôi phục broker tại offset tương thích với checkpoint database.
- Khôi phục database trước một mốc và replay sự kiện từ vị trí đã ghi nhận.
- Dùng event ID và xử lý idempotent để cho phép phát lại an toàn.
- Dùng transactional outbox/inbox để liên kết thay đổi database với sự kiện được phát.
- Đối soát các sự kiện đã phát nhưng chưa được consumer áp dụng.

Nếu consumer offset mới hơn trạng thái database, sự kiện cần thiết có thể bị bỏ qua. Nếu offset cũ hơn, sự kiện có thể được phát lại. Phát lại không nhất thiết là lỗi nếu consumer có idempotency và trạng thái nghiệp vụ có thể đối soát.

### 5.4 Search index, cache và dữ liệu dẫn xuất

Search index và cache thường có thể tái tạo từ nguồn chính, nhưng cần xác định watermark để biết chúng đã phản ánh đến đâu. Nếu khôi phục database ở checkpoint C và search index ở một thời điểm mới hơn, kết quả tìm kiếm có thể trả về bản ghi không tồn tại trong database đã khôi phục.

Có thể chọn:

- backup search index cùng checkpoint nếu cần RTO thấp;
- khôi phục index rồi xóa và xây dựng lại từ nguồn chính;
- replay event từ watermark đã ghi;
- vô hiệu hóa cache và làm nóng lại sau khi database phục hồi.

Với dữ liệu dẫn xuất, cần lưu nguồn, phiên bản schema, checkpoint hoặc watermark và quy trình rebuild. Nếu rebuild quá lâu, dữ liệu này có thể ảnh hưởng RTO dù không phải nguồn sự thật.

## 6. Xử lý giao dịch phân tán và trạng thái trung gian

Trong kiến trúc microservices, một hành trình có thể bao gồm nhiều giao dịch cục bộ. Không phải lúc nào cũng có một transaction ACID xuyên tất cả dịch vụ. Một quy trình như đặt hàng có thể tạo đơn, giữ tồn kho, yêu cầu thanh toán và phát sự kiện. Nếu backup diễn ra giữa các bước, trạng thái trung gian cần được xử lý theo logic nghiệp vụ.

### 6.1 Saga và trạng thái chưa hoàn tất

Với saga, mỗi bước có thể commit riêng và bước sau được kích hoạt bằng event. Khi restore, cần xác định saga nào đã hoàn tất, saga nào đang chờ và saga nào cần chạy compensation.

Hồ sơ khôi phục nên có:

- saga ID hoặc business transaction ID;
- trạng thái bước đã commit;
- event đã phát và event đã nhận;
- bước tiếp theo cần chạy;
- compensation đã thực hiện hay chưa;
- external reference cần đối soát.

Không nên tự động đánh dấu mọi saga đang chạy thành thất bại hoặc thành công khi restore. Phải dựa trên trạng thái đã lưu và kết quả xác minh với các hệ thống liên quan.

### 6.2 Outbox và inbox

Transactional outbox lưu sự kiện cần phát trong cùng giao dịch database với thay đổi nghiệp vụ. Một publisher đọc outbox rồi gửi sự kiện vào broker. Khi restore, cần bảo đảm database và outbox cùng checkpoint hoặc có thể replay an toàn.

Inbox hoặc bảng deduplication ghi nhận event ID đã xử lý. Nếu broker được khôi phục về offset cũ hơn, consumer có thể nhận lại event. Inbox/idempotency giúp tránh áp dụng tác động hai lần.

Khi kiểm thử, hãy tạo tình huống backup ở các mốc khác nhau: sau commit database nhưng trước publish, sau publish nhưng trước khi cập nhật offset, và sau khi consumer xử lý nhưng trước khi ghi nhận kết quả. Restore rồi xác minh mỗi event cuối cùng được xử lý đúng số lần theo ngữ nghĩa nghiệp vụ.

### 6.3 Hệ thống bên ngoài

Một nhà cung cấp thanh toán hoặc vận chuyển có thể không nằm trong phạm vi backup nội bộ. Trạng thái giao dịch ở hệ thống bên ngoài có thể đã tiến xa hơn bản sao lưu nội bộ.

Cần lưu external transaction ID, trạng thái đã biết và thời điểm đối soát. Sau restore, truy vấn hoặc đối soát với nhà cung cấp theo quy trình được hỗ trợ. Không gửi lại thao tác không idempotent chỉ vì trạng thái nội bộ chưa rõ; trước tiên phải xác minh giao dịch ngoài đã xảy ra hay chưa.

## 7. Manifest và quản lý consistency set

Một consistency set là tập hợp các bản backup có thể được khôi phục cùng nhau theo một checkpoint hoặc quy tắc replay được định nghĩa. Manifest giúp biến tập backup thành một đơn vị có thể kiểm tra.

Một manifest có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| Recovery set ID | Định danh tập khôi phục |
| Checkpoint ID | Mốc logic chung của lần backup |
| Created at | Thời điểm tạo manifest |
| Component | Tên database, bucket, topic hoặc index |
| Backup reference | Định danh snapshot, object version hoặc log archive |
| Consistency marker | LSN, offset, sequence, watermark hoặc version |
| Schema/version | Phiên bản schema và ứng dụng liên quan |
| Integrity | Checksum, kích thước, số đối tượng hoặc kết quả verify |
| Status | Pending, complete, verified, failed hoặc expired |
| Dependencies | Thành phần phải khôi phục trước hoặc cùng thành phần này |

Ví dụ manifest rút gọn:

~~~yaml
recovery_set_id: rs-2026-12-10-001
checkpoint_id: cp-1042
created_at: "2026-12-10T02:00:00Z"
components:
  - name: orders-db
    backup_ref: snapshot-orders-1042
    consistency_marker: "lsn:8A/42F0"
    status: verified
  - name: invoice-objects
    backup_ref: object-manifest-1042
    consistency_marker: "version-set:v1042"
    status: verified
  - name: order-events
    backup_ref: broker-export-1042
    consistency_marker: "partition-offsets:recorded-in-manifest"
    status: verified
  - name: order-search
    backup_ref: search-snapshot-1042
    consistency_marker: "watermark:event-99128"
    status: verified
~~~

Đây là cấu trúc minh họa. Giá trị thực phải được lấy từ công cụ backup và checkpoint của ứng dụng. Không tự gán một offset hoặc LSN chỉ để làm manifest trông đầy đủ.

Manifest cần được lưu bền vững, kiểm tra tính toàn vẹn và bảo vệ khỏi việc bị sửa cùng nguồn dữ liệu đang được backup. Nếu manifest mất, nhóm có thể có nhiều snapshot nhưng không biết tập nào tương thích.

## 8. Quy trình backup phối hợp

Một quy trình tổng quát có thể thực hiện như sau:

1. **Xác định recovery set:** liệt kê nguồn sự thật, dữ liệu tham chiếu, event stream và dữ liệu dẫn xuất.
2. **Chọn consistency model:** quyết định crash-consistent, application-consistent hay transaction-consistent theo yêu cầu nghiệp vụ.
3. **Tạo checkpoint ID:** cấp một mã duy nhất và bắt đầu ghi nhận mốc logic.
4. **Chuẩn bị ứng dụng:** quiesce, write barrier hoặc cơ chế ghi nhận/replay thay đổi mới.
5. **Ghi marker:** lấy database log position, queue offsets, object versions, event sequence và watermark.
6. **Tạo backup:** chụp snapshot, export log, object manifest và các thành phần cần thiết.
7. **Xác minh từng artifact:** kiểm tra checksum, tính đầy đủ, khả năng đọc và retention.
8. **Đối chiếu checkpoint:** xác nhận các thành phần thuộc cùng recovery set hoặc có quy tắc replay tương thích.
9. **Hoàn tất manifest:** chỉ đánh dấu complete khi các thành phần bắt buộc đã đạt điều kiện.
10. **Mở lại ghi:** bỏ write barrier hoặc resume các tác vụ theo đúng thứ tự.
11. **Kiểm tra sau backup:** xác nhận ứng dụng tiếp tục hoạt động, không bỏ sót event và không giữ trạng thái quiesce.

Nếu backup một thành phần thất bại sau khi các thành phần khác đã snapshot, đánh dấu recovery set là incomplete. Có thể retry thành phần đó nếu checkpoint vẫn còn hiệu lực; nếu không, tạo checkpoint mới. Không ghép snapshot từ các lần khác nhau mà không có chứng minh tương thích.

## 9. Quy trình restore có kiểm soát

Backup chỉ có giá trị khi có thể khôi phục. Restore cần thực hiện trên môi trường cô lập hoặc môi trường phục hồi đã chuẩn bị, với thứ tự và checkpoint rõ ràng.

Một thứ tự tham khảo:

1. Chọn manifest đã verified và xác nhận recovery set đủ các artifact bắt buộc.
2. Chuẩn bị môi trường, network, secrets, quyền truy cập và phiên bản schema tương thích.
3. Khôi phục database snapshot rồi replay transaction log đến recovery point.
4. Khôi phục object storage theo version và manifest tương ứng.
5. Khôi phục broker hoặc xác định offset bắt đầu replay.
6. Khôi phục hoặc xây dựng lại search index, cache và dữ liệu dẫn xuất theo watermark.
7. Giữ consumer và publisher ở trạng thái kiểm soát cho đến khi các nguồn dữ liệu đã đồng bộ.
8. Chạy kiểm tra toàn vẹn và đối soát tham chiếu giữa các thành phần.
9. Đối soát trạng thái với hệ thống ngoài khi cần.
10. Mở publisher/consumer theo thứ tự đã định và xử lý sự kiện tồn.
11. Chạy smoke test nghiệp vụ, xác minh SLI và ghi thời điểm dịch vụ đạt trạng thái phục vụ.
12. Lưu bằng chứng, sai lệch, thời gian phục hồi và quyết định chấp nhận.

Thứ tự cụ thể phụ thuộc kiến trúc. Ví dụ, có thể cần khôi phục database trước để xây dựng lại search index, hoặc khôi phục broker trước nhưng giữ consumer dừng cho đến khi database sẵn sàng. Điều quan trọng là không để các thành phần tiếp tục phát hoặc tiêu thụ event khi checkpoint chưa được xác minh.

## 10. Đối soát và kiểm chứng tính nhất quán sau restore

Một restore hoàn tất về mặt kỹ thuật khi các dịch vụ khởi động được, nhưng hoàn tất về mặt nghiệp vụ khi dữ liệu và quan hệ giữa các thành phần được xác minh.

### 10.1 Kiểm tra toàn vẹn ở từng thành phần

- Database: kiểm tra cấu trúc, constraint, số bản ghi, khóa ngoại, transaction log và trạng thái commit.
- Object storage: kiểm tra object tồn tại, version, checksum, metadata và quyền truy cập.
- Broker: kiểm tra partition, offset, retention, số event và trạng thái consumer.
- Search index: kiểm tra document count, schema mapping và watermark.
- Cache: xác nhận cache cũ được vô hiệu hóa hoặc có version phù hợp.
- Analytics: xác minh batch watermark và nguồn dữ liệu đầu vào.

### 10.2 Kiểm tra quan hệ chéo thành phần

Ví dụ với đơn hàng và hóa đơn:

- mọi bản ghi đơn có tham chiếu hóa đơn bắt buộc đều trỏ đến object tồn tại;
- checksum của object khớp manifest;
- trạng thái đơn và trạng thái thanh toán tuân theo quy tắc nghiệp vụ;
- sự kiện tạo đơn có ID tương ứng với giao dịch đã commit;
- search index không chứa đơn mới hơn recovery point;
- không có object quan trọng mồ côi mà không có bản ghi sở hữu hoặc quy tắc giữ lại.

Với event stream:

- mọi event cần xử lý sau checkpoint vẫn còn hoặc có thể replay;
- event đã được áp dụng không gây tác động lặp khi đọc lại;
- offset không vượt quá phần trạng thái database đã commit;
- event đến trễ được xử lý theo quy tắc version hoặc sequence;
- dead-letter queue được kiểm tra và có quy trình xử lý.

### 10.3 Đối soát theo nghiệp vụ

Đối soát không chỉ so số lượng bản ghi. Hai hệ thống có cùng số bản ghi nhưng giá trị hoặc trạng thái có thể khác nhau.

Hãy chọn các bất biến nghiệp vụ, chẳng hạn:

- tổng số tiền của các giao dịch đã xác nhận khớp với bản ghi thanh toán;
- mỗi mã giao dịch chỉ tạo một đơn hợp lệ theo quy tắc;
- tổng số lượng giữ hàng không vượt số lượng có thể bán;
- trạng thái đơn, hóa đơn và sự kiện phát ra tương thích;
- mọi tham chiếu bắt buộc đến object đều tồn tại;
- tổng số event đã xử lý cộng event còn chờ phù hợp với tập event đầu vào sau khi xét retry và loại bỏ trùng.

Ghi rõ phạm vi dữ liệu, thời điểm chụp và quy tắc loại trừ. Nếu có độ trễ đồng bộ được chấp nhận, hãy chờ đến watermark hoặc thời hạn đã thống nhất trước khi đánh giá sai lệch.

## 11. Thiết kế kịch bản kiểm thử tính nhất quán

Nên thử các điểm gián đoạn khác nhau trong vòng đời giao dịch và backup. Mỗi kịch bản cần nêu checkpoint, thành phần bị ảnh hưởng, trạng thái mong đợi sau restore và bằng chứng đối soát.

| Kịch bản | Tình huống | Kết quả cần xác minh |
|---|---|---|
| Backup lệch thời điểm | Database và object storage snapshot ở hai mốc khác nhau | Manifest phát hiện không cùng checkpoint hoặc có quy tắc tương thích |
| Tệp tải lên dở dang | Object được tạo nhưng metadata chưa commit | Restore không tạo tham chiếu hỏng; object mồ côi được xử lý theo chính sách |
| Metadata đã commit | Database tham chiếu object mới nhưng object backup thiếu | Kiểm tra phát hiện object thiếu; recovery set không được coi là verified |
| Outbox chưa publish | Database commit nhưng event chưa gửi broker | Sau restore event được publish/replay đúng một tác động nghiệp vụ |
| Consumer đã xử lý | Database đã cập nhật nhưng offset chưa checkpoint | Event replay không tạo bản ghi hoặc tác động trùng |
| Offset quá mới | Broker offset mới hơn trạng thái database được restore | Quy trình phát hiện event có thể bị bỏ qua và chọn replay tương thích |
| Search index mới hơn | Index chứa dữ liệu sau recovery point của database | Index được rebuild hoặc đưa về watermark phù hợp |
| Restore point-in-time | Replay log đến một thời điểm được chọn | Tất cả thành phần có thể liên kết với cùng mốc logic |
| External transaction | Nhà cung cấp đã xử lý giao dịch nhưng nội bộ restore về trước đó | Đối soát external ID trước khi retry hoặc thay đổi trạng thái |
| Backup artifact hỏng | Một snapshot hoặc log segment không đọc được | Verify phát hiện lỗi và quy trình chọn bản backup khác hoạt động |

### 11.1 Kiểm tra điểm gián đoạn

Một cách kiểm thử hiệu quả là tạo các giao dịch thử có ID riêng, rồi kích hoạt backup tại các mốc đã chọn:

1. Trước khi ghi database.
2. Sau khi database commit nhưng trước khi upload object.
3. Sau khi upload object nhưng trước khi commit metadata.
4. Sau khi ghi outbox nhưng trước khi publish event.
5. Sau khi publish event nhưng trước khi consumer xử lý.
6. Sau khi consumer cập nhật database nhưng trước khi checkpoint offset.
7. Sau khi mọi thành phần hoàn tất giao dịch.

Khôi phục từng recovery set rồi kiểm tra trạng thái của từng giao dịch. Mục tiêu là xác định các trạng thái hợp lệ, trạng thái trung gian cần tiếp tục hoặc compensation, và trạng thái không thể chấp nhận như tham chiếu hỏng hay giao dịch bị nhân đôi.

### 11.2 Kiểm tra point-in-time recovery

Với point-in-time recovery (PITR), chọn một recovery point cụ thể dựa trên transaction log hoặc sequence. Cần xác định các thành phần khác có thể được đưa về cùng mốc logic hay không.

Nếu database replay đến LSN tương ứng thời điểm T nhưng broker chỉ có offset của một checkpoint muộn hơn, cần một chiến lược rõ: khôi phục broker về offset tương thích, replay từ event archive, hoặc tái tạo trạng thái dẫn xuất. Không suy ra tính nhất quán chỉ từ timestamp T.

## 12. Liên hệ consistency với RPO và RTO

RPO (Recovery Point Objective) xác định mức mất dữ liệu tối đa có thể chấp nhận. RTO (Recovery Time Objective) xác định thời gian tối đa để khôi phục dịch vụ về trạng thái phục vụ được.

Với nhiều thành phần, RPO phải xét toàn bộ recovery set. Nếu database có thể khôi phục đến 5 phút trước sự cố nhưng object storage chỉ có bản backup của 30 phút trước, RPO thực tế của hành trình cần cả hai có thể bị giới hạn bởi thành phần chậm hơn hoặc bởi khả năng replay dữ liệu còn thiếu.

RTO cũng bao gồm thời gian phối hợp: chọn manifest, khôi phục từng artifact, replay log/event, rebuild index, đối soát và mở lại luồng xử lý. Chỉ đo thời gian database khởi động sẽ đánh giá thấp thời gian phục hồi nghiệp vụ.

| Thành phần | Mốc phục hồi | Công việc sau restore | Tác động đến RPO/RTO |
|---|---|---|---|
| Database | Snapshot + log position | Replay WAL, kiểm tra constraint | Mất dữ liệu theo log có thể replay; thời gian replay ảnh hưởng RTO |
| Object storage | Version set/checkpoint | Verify checksum và tham chiếu | Thiếu object có thể làm mất dữ liệu không tái tạo được |
| Message broker | Offset hoặc event archive | Replay event và xử lý trùng | Sai offset có thể bỏ sót hoặc phát lại event |
| Search index | Snapshot hoặc watermark | Rebuild từ nguồn chính | Có thể tăng RTO nếu rebuild lâu |
| Cache | Version hoặc trạng thái rỗng | Invalidate và warm-up | Thường có thể tái tạo nhưng ảnh hưởng hiệu năng ban đầu |
| External provider | External transaction reference | Reconciliation | Thời gian xác minh bên ngoài có thể kéo dài hoàn tất nghiệp vụ |

Hãy đo RPO bằng cách so sánh dữ liệu cuối cùng được khôi phục đầy đủ với những giao dịch đã được xác nhận trước sự cố. Hãy đo RTO đến thời điểm hành trình nghiệp vụ đạt điều kiện phục vụ đã định, bao gồm đối soát bắt buộc. Ghi riêng thời gian kỹ thuật và thời gian nghiệp vụ nếu chúng khác nhau.

## 13. Bằng chứng và manifest sau mỗi lần chạy

Một lần kiểm thử backup/restore cần để lại hồ sơ có thể tái kiểm tra. Lưu tối thiểu:

- recovery set ID, checkpoint ID và phiên bản ứng dụng/schema;
- danh sách artifact, vị trí lưu, checksum, kích thước và trạng thái verify;
- database LSN/transaction marker, broker offset, object version và watermark;
- thời điểm bắt đầu/kết thúc backup và restore của từng thành phần;
- thứ tự restore, log replay và event replay;
- kết quả kiểm tra toàn vẹn trong từng thành phần;
- kết quả đối soát tham chiếu và bất biến nghiệp vụ;
- số giao dịch thiếu, trùng, mồ côi hoặc chưa xác định;
- thời điểm đạt trạng thái phục vụ và kết quả RPO/RTO;
- khoảng trống quan sát, giới hạn phép thử và hành động khắc phục.

Có thể dùng một bảng kiểm tra theo recovery set:

| Kiểm tra | Bằng chứng | Kết quả |
|---|---|---|
| Artifact đầy đủ | Manifest, checksum, verify log | Pass/Fail |
| Checkpoint tương thích | LSN, offset, object version, watermark | Pass/Fail |
| Database toàn vẹn | Constraint, transaction state, record checks | Pass/Fail |
| Object tham chiếu | Key, version, checksum và metadata | Pass/Fail |
| Event xử lý đúng | Event ID, offset, inbox/outbox, replay log | Pass/Fail |
| Dữ liệu dẫn xuất | Search watermark, rebuild result | Pass/Fail |
| External reconciliation | External transaction IDs và trạng thái | Pass/Fail/Not applicable |
| RPO/RTO | Timeline và recovery point | Pass/Fail |
| Hành trình nghiệp vụ | Giao dịch thử và kết quả cuối | Pass/Fail |

Không ghi PASS nếu chỉ kiểm tra được artifact tồn tại. Cần có bằng chứng về khả năng đọc, tương thích checkpoint, đối soát và hành trình nghiệp vụ sau restore.

## 14. Ví dụ tổng hợp: khôi phục đơn hàng, hóa đơn và sự kiện

Giả sử ứng dụng đặt hàng sử dụng database cho đơn, object storage cho hóa đơn và broker cho event. Khi người dùng đặt hàng:

1. Order service ghi đơn và metadata hóa đơn.
2. Invoice service tạo tệp hóa đơn và lưu object.
3. Outbox ghi sự kiện OrderCreated trong database.
4. Publisher gửi event vào broker.
5. Consumer cập nhật search index và gửi thông báo.

Nhóm muốn backup một recovery set nhất quán.

**Thiết kế checkpoint:**

- Cấp checkpoint ID C-204.
- Tạo barrier để ghi nhận ranh giới giao dịch mới; giao dịch đang chạy được hoàn tất hoặc ghi trạng thái pending theo quy tắc.
- Ghi database log position và outbox sequence.
- Ghi object manifest gồm object key, version ID và checksum của các hóa đơn đã commit.
- Ghi broker offsets và event watermark.
- Snapshot database, export object manifest và broker state.
- Verify từng artifact rồi tạo manifest C-204.
- Bỏ barrier và xác nhận publisher/consumer tiếp tục bình thường.

**Kịch bản restore:**

- Khôi phục database và replay log đến marker C-204.
- Khôi phục object version theo manifest C-204.
- Khôi phục broker offset hoặc replay event archive từ watermark tương thích.
- Giữ consumer dừng trong lúc đối soát.
- Kiểm tra mọi đơn có hóa đơn bắt buộc đều tìm thấy object đúng checksum.
- Kiểm tra outbox event đã phát hoặc còn chờ; không bỏ sót event.
- Khởi động consumer với inbox/idempotency để event phát lại không tạo tác động trùng.
- Rebuild search index đến watermark C-204 hoặc từ event sau checkpoint.
- Chạy giao dịch thử và đối soát tổng số đơn, trạng thái thanh toán, hóa đơn và event.

**Tình huống lỗi giả định:** database restore chứa đơn O-501 và tham chiếu hóa đơn V-501, nhưng object manifest không có version của V-501. Kiểm tra tham chiếu phải phát hiện thiếu object trước khi mở lại hành trình. Recovery set không đạt; nhóm phải chọn backup tương thích, khôi phục object từ nguồn hợp lệ hoặc áp dụng quy trình nghiệp vụ được phê duyệt. Không nên âm thầm tạo tệp rỗng để làm cho số lượng object khớp.

Tương tự, nếu broker replay lại OrderCreated, consumer phải nhận diện event ID đã áp dụng hoặc xử lý lại theo cách idempotent. Bằng chứng cuối cùng là một đơn có trạng thái hợp lệ, hóa đơn đúng nội dung, event không gây tác động trùng và search index phản ánh đúng checkpoint.

## 15. Sai lầm thường gặp

- **Sao lưu từng thành phần độc lập rồi ghép tùy ý:** snapshot có thể phản ánh các thời điểm logic khác nhau. Dùng consistency set và manifest để chứng minh tương thích.
- **Dùng timestamp làm mốc duy nhất:** đồng hồ lệch và event đến trễ có thể làm sai thứ tự. Lưu LSN, offset, version, sequence và checkpoint ID.
- **Chỉ kiểm tra backup job thành công:** job thành công không chứng minh dữ liệu có thể restore hoặc tham chiếu còn hợp lệ. Thực hiện restore và đối soát.
- **Bỏ qua object storage:** database có thể tham chiếu đến tệp không nằm trong backup. Kiểm tra key, version và checksum xuyên thành phần.
- **Khôi phục broker mà không phối hợp offset:** event có thể bị bỏ qua hoặc xử lý lặp. Gắn offset với checkpoint và dùng idempotency.
- **Mở consumer quá sớm:** event được xử lý trong khi database hoặc object chưa sẵn sàng. Giữ luồng xử lý ở trạng thái kiểm soát đến khi consistency được xác minh.
- **Coi search index và cache là nguồn sự thật:** bản sao dẫn xuất có thể mới hơn hoặc cũ hơn database. Rebuild hoặc đưa về watermark phù hợp.
- **Bỏ qua trạng thái saga và giao dịch ngoài:** restore nội bộ có thể lùi về trước giao dịch đã xảy ra ở nhà cung cấp. Đối soát bằng external transaction ID.
- **Chỉ so số lượng bản ghi:** số lượng bằng nhau không bảo đảm nội dung và trạng thái khớp. Kiểm tra bất biến nghiệp vụ và tham chiếu.
- **Đo RTO đến lúc tiến trình khởi động:** dịch vụ có thể chưa đối soát hoặc chưa xử lý event tồn. Đo đến khi hành trình đạt trạng thái phục vụ.
- **Không giữ manifest độc lập:** mất manifest khiến nhóm không biết snapshot nào tương thích. Bảo vệ manifest và kiểm tra checksum.
- **Không thử các điểm gián đoạn:** chỉ restore trạng thái cuối cùng sẽ bỏ sót lỗi giữa các bước. Kiểm tra backup ở nhiều mốc của giao dịch.

## 16. Checklist hoàn tất

Trước khi kết luận một recovery set nhất quán, hãy xác nhận:

- [ ] Đã lập bản đồ nguồn sự thật, dữ liệu dẫn xuất và quan hệ tham chiếu giữa các thành phần.
- [ ] Đã xác định consistency model và phạm vi recovery set.
- [ ] Có checkpoint ID hoặc consistency point có thể truy vết.
- [ ] Database log position, broker offset, object version và watermark được ghi nhận khi cần.
- [ ] Các thành phần bắt buộc thuộc cùng consistency set hoặc có quy tắc replay tương thích.
- [ ] Manifest đầy đủ, được bảo vệ và có checksum/trạng thái verify.
- [ ] Quy trình backup xử lý giao dịch đang chạy và thay đổi trong lúc snapshot.
- [ ] Restore có thứ tự rõ và kiểm soát publisher/consumer cho đến khi dữ liệu sẵn sàng.
- [ ] Đã kiểm tra database, object, event, search index và cache theo vai trò của chúng.
- [ ] Đã đối soát tham chiếu chéo và bất biến nghiệp vụ.
- [ ] Đã thử các điểm gián đoạn như outbox chưa publish, consumer chưa commit offset và object chưa hoàn tất.
- [ ] Giao dịch bên ngoài được đối soát trước khi retry thao tác không idempotent.
- [ ] RPO được đo bằng dữ liệu khôi phục đầy đủ; RTO được đo đến khi hành trình phục vụ.
- [ ] Báo cáo lưu artifact, marker, timeline, kết quả đối soát và giới hạn còn lại.

## Kết luận

Tính nhất quán của backup nhiều thành phần phụ thuộc vào mối quan hệ giữa dữ liệu, giao dịch và sự kiện, không chỉ vào việc mỗi bản sao lưu được tạo thành công. Recovery set cần có checkpoint hoặc marker logic để liên kết database, object storage, message broker và dữ liệu dẫn xuất. Sau restore, nhóm phải kiểm tra tham chiếu, replay, trạng thái giao dịch và bất biến nghiệp vụ trước khi mở lại xử lý. Khi manifest, đối soát và phép đo RPO/RTO đều có bằng chứng, nhóm mới có thể kết luận ứng dụng đã được khôi phục về một trạng thái nhất quán và có thể tiếp tục vận hành.

