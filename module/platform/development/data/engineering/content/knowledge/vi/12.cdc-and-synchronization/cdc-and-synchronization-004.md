# Quản lý vị trí log, offset và khả năng tiếp tục sau sự cố

Một connector CDC đã đọc tới cuối log chưa có nghĩa kho dữ liệu đã áp dụng mọi thay đổi. Tệp raw có thể đã được giữ bền vững trong khi bảng hiện hành chưa được cập nhật. Ngược lại, bảng đích có thể đã commit đúng nhưng tiến trình dừng trước khi lưu checkpoint; khởi động lại sẽ đọc lại những thay đổi đã có hiệu lực.

Quản lý vị trí log cần xác định chính xác mỗi mốc tiến độ bảo vệ ranh giới nào. Khả năng tiếp tục không chỉ là lưu một số offset: nó còn phụ thuộc danh tính nguồn, ranh giới giao dịch, retention, dữ liệu có thể replay, cách ghi đích và bằng chứng commit.

Bài này trình bày thiết kế đó cho đồng bộ vào warehouse hoặc lakehouse, với tiếp nhận CDC, xử lý bằng Spark hoặc SQL, các mô hình dbt và điều phối trong quy trình DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt log position, offset, checkpoint, source version và watermark thời gian.
- Xác định danh tính/phạm vi mà một vị trí có ý nghĩa, kể cả epoch và partition.
- Tách tiến độ đọc, lưu raw, áp dụng và công bố.
- Thiết kế tiếp tục sau lỗi trước/sau commit và xử lý trạng thái commit chưa rõ.
- Bảo vệ ranh giới giao dịch, delete và thứ tự khi phát lại.
- Phát hiện gap do retention, lập kế hoạch snapshot lại hoặc phục hồi có kiểm chứng.

## 2. Một vị trí phải được đọc trong đúng không gian nguồn

### 2.1. Log position và offset

Log position có thể là một token do cơ sở dữ liệu cung cấp để chỉ nơi trong nhật ký thay đổi. Offset có thể là vị trí trong một partition của hệ thống sự kiện. Một connector có thể lưu thêm sequence trong transaction, trạng thái snapshot hoặc metadata riêng.

Những giá trị này không nhất thiết là số nguyên liên tiếp. Chúng có thể gồm nhiều thành phần, được mã hóa thành chuỗi/bytes hoặc chỉ có thứ tự theo quy tắc của nguồn.

Không tự cộng 1, lấy hiệu hoặc so thứ tự từ điển của hai token nếu giao thức không định nghĩa các phép đó. Một khoảng số không xuất hiện giữa hai position cũng chưa chắc là dữ liệu bị mất.

### 2.2. Danh tính checkpoint cần nhiều hơn token

Một checkpoint nên được gắn với những thành phần áp dụng cho nguồn thực tế:

```text
Hệ thống/cluster/database nguồn và danh tính ổn định
Epoch/generation hoặc thông tin phân biệt lịch sử nguồn nếu cần
Dataset, bảng, bộ lọc và phiên bản phạm vi thu thập
Connector và phiên bản cấu hình tương thích
Partition/shard hoặc namespace của offset
Phase: snapshot nền, bắt kịp hay đồng bộ liên tục
Token nguồn và metadata giao dịch liên quan
Phiên bản schema/hợp đồng dùng để diễn giải payload
```

Offset 100 của partition A không cùng nghĩa offset 100 của partition B. Token của một nguồn được tạo lại từ backup cũng không tự tương ứng token cũ chỉ vì chuỗi giống nhau.

Khi nguồn failover, connector thay cấu hình hoặc thêm/bỏ bảng, phải xác định checkpoint có còn hợp lệ theo bảo đảm nền tảng. Không dán một token sang môi trường khác để thử rồi coi dữ liệu tiếp tục đúng nếu query vẫn chạy.

### 2.3. Source version không tự là con trỏ toàn nguồn

Version tăng của một payment giúp chọn trạng thái hiện hành của payment đó. Nó không tự cho biết mọi thay đổi của bảng hoặc database đã được đọc tới đâu.

Một source position có thể bao phủ nhiều payment, và một transaction có thể chứa nhiều thay đổi. Cần giữ đúng cả danh tính thực thể và thứ tự/ranh giới nguồn khi áp dữ liệu.

### 2.4. Watermark thời gian không thay vị trí tiếp tục

Watermark theo event time thường phục vụ tiến độ thời gian hoặc chính sách dữ liệu muộn. Một event có thời điểm nghiệp vụ cũ có thể được commit rất muộn trong log.

Tiếp tục từ source position không được bỏ event đó chỉ vì event_time nhỏ hơn watermark. Đầu ra nghiệp vụ phải cập nhật đúng kỳ hoặc xử lý theo chính sách muộn đã thống nhất.

Ngược lại, vị trí log cao không tự chứng minh báo cáo ngày đã đủ nguồn hoặc được công bố. Đó là những điều kiện dữ liệu khác.

## 3. Tách bốn ranh giới tiến độ

| Mốc | Khẳng định có thể đưa ra | Điều chưa tự được chứng minh |
|---|---|---|
| Đã đọc/nhìn thấy | Connector đã nhận dữ liệu tới một phạm vi | Dữ liệu còn tồn tại sau khi tiến trình chết |
| Đã lưu raw bền vững | Phạm vi được giữ đủ để đọc lại theo hợp đồng | Mọi thay đổi đã vào bảng nghiệp vụ |
| Đã áp dụng | Dữ liệu/transaction được áp vào đích theo bảo đảm đã chọn | Mọi bảng tổng hợp/báo cáo cùng sẵn sàng |
| Đã công bố | Consumer nhận được phiên bản đạt điều kiện sản phẩm | Nguồn không còn thay đổi muộn hoặc mọi lịch sử đều được giữ |

Một trường `last_processed_offset` không có định nghĩa dễ bị dùng cho cả bốn nghĩa. Khi các bước commit ở nơi khác nhau, cần trạng thái riêng hoặc một mô hình đủ để giải thích từng ranh giới.

### 3.1. Acknowledgement nguồn phụ thuộc đường phục hồi

Có thể xác nhận đã nhận tới một vị trí khi raw đã bền vững và đủ để phục hồi, ngay cả khi mô hình đích chưa bắt kịp, nếu giao thức nguồn và thiết kế cho phép.

Điều đó đòi hỏi raw giữ đủ payload, vị trí, schema và metadata cần thiết trong thời hạn xử lý. Nếu chỉ lưu vài cột đã lọc rồi bỏ log nguồn, có thể không đủ tái áp dụng hoặc sửa parser.

Không xác nhận đã xử lý tới X chỉ vì connector đã thấy X trong bộ nhớ. Nếu tiến trình chết và nguồn đã được phép dọn phần đó, dữ liệu có thể không còn ở đâu để khôi phục.

### 3.2. Checkpoint áp dụng và checkpoint công bố khác nhau

Một commit fact có thể đã hoàn tất nhưng kiểm tra/tổng hợp/cache chưa xong. Có thể tiếp tục biến đổi từ fact đã commit thay vì đọc lại toàn nguồn, nếu metadata phạm vi còn đủ.

Không tiến trạng thái sản phẩm sang READY chỉ vì applied offset đã cao. Cần điều kiện đủ nguồn, dữ liệu lỗi/pending, kiểm tra và công bố đầu cuối.

### 3.3. Giữ phạm vi chứ không chỉ giá trị lớn nhất

Nếu pipeline song song áp dụng vị trí sau trước vị trí trước, `MAX(offset)` đã hoàn thành có thể che một khoảng chưa áp dụng.

Có thể cần theo dõi tập phạm vi/transaction hoàn tất và một ranh giới liên tục theo semantics nguồn. Một mốc được gọi là “đã áp dụng tới X” phải có bằng chứng mọi phần bắt buộc trước/đến X đã được xử lý, chứ không chỉ có một bản ghi ở X.

Từ liên tục ở đây theo định nghĩa log/partition, không bắt buộc mọi số nguyên giữa hai token đều xuất hiện.

## 4. Ranh giới giao dịch và phần transaction chưa hoàn tất

### 4.1. Một transaction có thể gồm nhiều thay đổi

Một giao dịch nguồn có thể cập nhật nhiều hàng hoặc nhiều bảng. Connector có thể cung cấp các sự kiện, metadata và dấu hiệu kết thúc theo cơ chế thực tế; có connector chỉ phát những thay đổi đã commit, có đường tiếp nhận còn cần buffer/ghép transaction.

Cần khảo sát:

- Khi nào thay đổi được xác nhận là đã commit ở nguồn?
- Có transaction ID, thứ tự trong transaction và mốc commit không?
- Abort/rollback được biểu diễn hoặc được loại trước khi phát thế nào?
- Transaction lớn có bị chia nhiều chunk/partition không?
- Ranh giới nào được lưu vào checkpoint để tiếp tục được?

Không áp các thay đổi chưa được nguồn xác nhận thành committed data nếu hợp đồng không cho phép đọc trạng thái chưa commit.

### 4.2. Đọc tới giữa transaction chưa cho phép bỏ phần đầu

Nếu cần giữ giao dịch nguyên tử khi áp dụng, checkpoint phục hồi phải bảo đảm phần đã buffer trước đó còn bền vững, hoặc phải đọc lại từ ranh giới phù hợp.

Ví dụ đọc được hai update nhưng chưa nhận dấu kết thúc transaction. Nếu lưu con trỏ sau update thứ hai rồi mất buffer, việc đọc tiếp chỉ từ COMMIT không tái tạo được những update đã mất.

Có thể giữ raw/buffer bền vững cùng trạng thái ghép transaction, hoặc checkpoint ở ranh giới hoàn chỉnh rồi chấp nhận đọc lại phần chưa hoàn tất. Phương án phụ thuộc công cụ và yêu cầu.

### 4.3. Giữ atomicity nguồn ở đích cần được hiện thực

Nếu nhiều thay đổi thuộc một giao dịch nguồn phải xuất hiện cùng nhau, đích cần atomic commit trong phạm vi đó hoặc một cơ chế phiên bản/công bố tương ứng.

Một lakehouse có transaction một bảng không tự tạo giao dịch nhiều bảng. Một nguồn transaction chạm hai bảng mà đích nạp thành hai commit riêng có thể tạo khoảng người dùng thấy trạng thái không đồng bộ.

Nếu mục đích chỉ yêu cầu các bảng hội tụ về trạng thái đúng với độ lệch chấp nhận được, hợp đồng phải ghi phạm vi/giới hạn. Không gọi đó là atomic replication nếu không có bảo đảm tương ứng.

## 5. Tình huống log giả có ba giao dịch

Tất cả dữ kiện sau là giả định học tập. Chỉ có một nguồn SHOP_A, một epoch E1 và một log có thứ tự đã được xác nhận. **Các số 101–112 là position minh họa của giao thức giả**, không phải cấu trúc log của một sản phẩm cụ thể.

Giao thức bài có BEGIN/COMMIT rõ, position tăng liên tiếp trong phạm vi đã cho. Không có abort, schema change hoặc nhiều partition trong bộ chuẩn. Tiền dùng VND nguyên. Bảng đích hiện hành có một khóa `(source, payment_id)`; source_version tăng theo payment, gồm cả DELETE.

### 5.1. Các mục log

| Position | Transaction | Loại | Nội dung |
|---:|---|---|---|
| 101 | TX1 | BEGIN | Bắt đầu TX1 |
| 102 | TX1 | UPSERT | P1 v1, amount 100000 |
| 103 | TX1 | UPSERT | P2 v1, amount 200000 |
| 104 | TX1 | COMMIT | Kết thúc TX1 |
| 105 | TX2 | BEGIN | Bắt đầu TX2 |
| 106 | TX2 | UPSERT | P1 v2, amount 120000 |
| 107 | TX2 | DELETE | P2 v2 |
| 108 | TX2 | UPSERT | P3 v1, amount 50000 |
| 109 | TX2 | COMMIT | Kết thúc TX2 |
| 110 | TX3 | BEGIN | Bắt đầu TX3 |
| 111 | TX3 | UPSERT | P4 v1, amount 70000 |
| 112 | TX3 | COMMIT | Kết thúc TX3 |

DELETE của bài loại P2 khỏi trạng thái tiền đang báo cáo; nó **không được diễn giải là hoàn tiền**. Bộ này mô tả đồng bộ trạng thái, không xây chỉ tiêu dòng tiền giao dịch.

Có sáu thay đổi dữ liệu và sáu marker BEGIN/COMMIT. Không gọi 12 mục log là 12 payment độc lập.

### 5.2. Trạng thái sau từng ranh giới

| Ranh giới đã áp dụng | Payment active | Tổng amount, VND |
|---|---|---:|
| TX1, position 104 | P1 100000, P2 200000 | 300000 |
| TX2, position 109 | P1 120000, P3 50000 | 170000 |
| TX3, position 112 | P1 120000, P3 50000, P4 70000 | 240000 |

Sau TX2, trạng thái/tombstone của P2 v2 cần đủ để UPSERT P2 v1 phát lại không làm bản ghi xuất hiện lại. Fact phục vụ có thể chỉ chứa active rows, nhưng bộ áp dụng phải còn căn cứ về version/delete theo chính sách.

### 5.3. Lỗi khi công bố một phần TX2

Nếu writer sửa P1 trước rồi để người dùng đọc ngay, họ có thể thấy P1 120000 và P2 200000, tổng **320000**. Đây không phải trạng thái sau TX1 hay trạng thái đầy đủ sau TX2.

Nếu hợp đồng yêu cầu transaction TX2 xuất hiện nguyên tử, việc từng update đều đúng không cứu được khoảng trạng thái trộn đó. Cần commit cùng phạm vi hoặc giữ người đọc ở phiên bản đã công bố trước cho đến khi TX2 đủ điều kiện.

Không giải quyết bằng cách chỉ tiến checkpoint tới 109 sau cùng nếu người dùng đã được đọc phần thay đổi trước đó; checkpoint và ranh giới công bố đều cần đúng.

## 6. Sự cố chính: đích đã commit nhưng checkpoint còn cũ

### 6.1. Trước sự cố

Giả sử:

```text
Applied checkpoint: 104, TX1
Raw đã bền vững: tới hết 109, gồm trọn TX2
Đích vừa commit TX2 đúng: tổng 170000
Tiến trình dừng trước khi ghi applied checkpoint 109
```

Sau khởi động lại, checkpoint 104 khiến applier lấy lại TX2. Nếu không biết TX2 đã có hiệu lực, nó có thể append thêm hoặc áp một phép điều chỉnh hai lần.

Đọc lại là tình huống bình thường trong thiết kế phục hồi. Điều cần bảo vệ là không tạo hiệu ứng nghiệp vụ lặp ngoài hợp đồng.

### 6.2. Hai hướng hiện thực có thể cân nhắc

**Dữ liệu và dấu nhận diện transaction cùng commit ở đích:** nếu đích hỗ trợ giao dịch đúng phạm vi, áp cả thay đổi dữ liệu và một record nhận diện transaction trong cùng transaction. Khi TX2 được nhận lại, xác minh nó đã commit với cùng nội dung, rồi không tạo thêm hiệu ứng.

**Commit có metadata/định danh đủ để xác minh:** dùng cơ chế operation/transaction ID mà engine/giao thức hỗ trợ để tìm commit sau timeout. Nếu checkpoint ở hệ thống khác còn cũ, applier đối chiếu hiệu ứng và cập nhật tiến độ theo kết quả đã xác nhận.

Hai mô tả là các hướng thiết kế, không khẳng định mọi warehouse/lakehouse đều có cùng API hay một giao dịch bao phủ cả dữ liệu và bảng điều khiển. Phải xác minh khả năng cụ thể.

### 6.3. Danh tính transaction cần đúng phạm vi

Một định danh có thể cần gồm:

```text
source_identity
source_epoch
partition/log namespace nếu áp dụng
transaction identity theo nguồn
commit_position và thông tin thứ tự liên quan
```

Transaction ID đơn lẻ có thể bị tái sử dụng tùy nguồn. Không dùng một chuỗi TX2 giả định duy nhất toàn bộ lịch sử nếu hợp đồng nguồn không có bảo đảm đó.

Cùng danh tính transaction nhưng payload khác là xung đột cần điều tra. Không coi nó là replay vô hại chỉ vì ID trùng.

### 6.4. Tính lặp an toàn ở mức trạng thái

Ngoài bảo vệ transaction, bảng hiện hành cần áp source_version/position đúng:

```text
P1 v1 phát lại sau P1 v2 → không hạ về v1
P2 UPSERT v1 phát lại sau DELETE v2 → không sống lại
P3 v1 cùng nội dung phát lại → không thêm payment thứ hai
```

Tuy nhiên, version theo từng khóa không tự bảo vệ atomicity của cả TX2 hoặc quy tắc liên quan nhiều hàng. Cần phối hợp các lớp bảo đảm theo mục đích.

Nếu consumer còn gửi thông báo hay tạo hiệu ứng ngoài bảng, việc bảng hiện hành không đổi sau replay cũng chưa chứng minh những hiệu ứng đó không lặp. Chúng có ranh giới idempotency/công bố riêng.
## 7. Checkpoint bền vững và cập nhật có kiểm soát

### 7.1. Ví dụ trạng thái khi chưa rõ kết quả TX2

JSON dưới đây là cấu trúc minh họa cho log giả, không phải format checkpoint chung của connector:

```json
{
  "checkpoint_schema_version": 1,
  "source_identity": "SHOP_A",
  "source_epoch": "E1",
  "scope_version": "payments-v1",
  "phase": "CONTINUOUS",
  "read_position": "109",
  "raw_durable_position": "109",
  "applied_transaction_boundary": "104",
  "pending_transaction": {
    "identity": "SHOP_A/E1/TX2/109",
    "commit_position": "109",
    "target_result_known_to_checkpoint": false
  },
  "revision": 7
}
```

Trong tình huống, TX2 thực tế đã được đích chấp nhận, nhưng checkpoint chưa ghi nhận điều đó. Khi khởi động lại cần tra trạng thái đích/ledger/commit metadata theo cơ chế hỗ trợ, rồi mới quyết định áp lại hoặc xác nhận đã áp.

Position được biểu diễn thành chuỗi ở đây để tránh ngầm coi mọi token nguồn là số thực. Khi triển khai, giữ chính xác kiểu/encoding mà connector yêu cầu. Không chuyển qua float, cắt mất thành phần hoặc thay đổi cách mã hóa để một công cụ lưu trữ dễ dùng hơn.

### 7.2. Cần revision hoặc cơ chế tương đương

Hai worker cùng đọc revision 7 rồi ghi hai tiến độ khác nhau có thể làm checkpoint bị ghi đè. Cần một writer có thẩm quyền, lease, giao dịch hoặc cập nhật có điều kiện phù hợp nền tảng.

Mã giả:

```text
Đọc checkpoint cùng revision
Xác minh quyền sở hữu/phạm vi của worker
Chuẩn bị trạng thái mới từ bằng chứng đã commit
Ghi checkpoint chỉ nếu revision/điều kiện vẫn đúng
Nếu điều kiện thất bại:
  đọc lại và giải quyết trạng thái
  không ghi đè vô điều kiện
```

Một phép ghi có điều kiện chỉ bảo vệ điều kiện kỹ thuật mà nó kiểm tra. Worker vẫn phải biết vị trí mới có được phép vượt những phần chưa áp dụng hay không.

### 7.3. Thứ tự ghi cần bảo đảm đường phục hồi

Không lưu applied checkpoint trước khi thay đổi đích đủ bền vững theo hợp đồng. Nếu lưu đích trước checkpoint, thiết kế phải chấp nhận replay và xác minh hiệu ứng; đây thường là ranh giới phải được xử lý rõ.

Nếu checkpoint và đích cùng nằm trong một transaction được hỗ trợ, có thể dùng nó cho phạm vi đó. Nếu ở hai hệ thống khác nhau, không giả có atomicity chỉ vì hai lời gọi được đặt sát nhau trong code.

Một file checkpoint ghi dở cũng cần được ngăn bằng cơ chế lưu trạng thái phù hợp. Đừng dùng “file đã tồn tại” làm bằng chứng nó là bản đầy đủ và có cấu trúc hợp lệ.

### 7.4. Checkpoint là dữ liệu vận hành cần bảo vệ

Giới hạn ai được đọc/sửa/reset checkpoint. Lưu lịch sử thay đổi quan trọng, owner, run ID, lý do và phạm vi replay.

Checkpoint có thể chứa danh tính nguồn, metadata transaction hoặc đường dẫn hạn chế; không in toàn bộ cấu hình có password/token trong log. Sao lưu/khôi phục checkpoint phải được thiết kế cùng trạng thái đích và raw, không khôi phục từng phần ngẫu nhiên rồi tiếp tục.

## 8. Quy trình tiếp tục sau sự cố

### 8.1. Preflight khi khởi động lại

Trước khi đọc tiếp, kiểm tra:

```text
Danh tính nguồn và epoch còn tương ứng không?
Checkpoint thuộc đúng dataset/filter/configuration không?
Phase snapshot/catch-up/continuous là gì?
Raw cần để replay còn đủ và đọc được không?
Vị trí nguồn cần tiếp tục còn trong retention không?
Đích/ledger/commit metadata phản ánh trạng thái nào?
Có writer khác đang sở hữu cùng phạm vi không?
Schema/protocol/connector có còn tương thích không?
```

Không chỉ kiểm tra connector kết nối thành công. Kết nối được vào một nguồn khác cùng tên database không có nghĩa token cũ có thể dùng đúng.

### 8.2. Xác minh transaction có kết quả chưa rõ

Với TX2:

1. Đọc checkpoint applied 104 và pending TX2/109.
2. Tìm bằng chứng commit đích bằng danh tính/operation được hỗ trợ.
3. Nếu đã áp đúng cùng nội dung, không tạo thêm hiệu ứng; xác nhận tiến độ theo ranh giới TX2.
4. Nếu chứng minh chưa áp, đọc đủ TX2 từ raw/nguồn rồi áp theo cơ chế được chọn.
5. Nếu không thể xác định an toàn, giữ trạng thái chưa rõ và điều tra; không append lại tùy ý.

Một lần GET/SELECT lỗi do quyền không chứng minh commit chưa tồn tại. Phân biệt lỗi quan sát với bằng chứng không có hiệu ứng.

### 8.3. Đọc lại có chủ đích từ một ranh giới an toàn

Một thiết kế có thể đọc lại transaction đã hoàn tất gần checkpoint để bảo vệ các khoảng lỗi. Phạm vi đọc lại cần có lý do và đường ghi lặp an toàn.

Không tùy ý lùi một con số “offset - 100” nếu token không có phép tính đó, hoặc nếu vị trí lùi rơi vào giữa transaction mà không có context cần thiết.

Nếu công cụ cung cấp cơ chế reset/recovery riêng, dùng theo semantics đã xác nhận. Sửa thủ công state file của engine có thể làm metadata/serialization không còn tương thích ngay cả khi con số nhìn có vẻ hợp lý.

### 8.4. Áp TX3 khi chưa nhận COMMIT

Trong log giả, nếu đã đọc tới 111 nhưng chưa có 112, không áp TX3 như một giao dịch đã hoàn tất. Có thể lưu raw/buffer và chờ hoặc tiếp tục đọc theo giao thức.

Nếu chỉ raw đến 111 mà buffer bị mất, lần tiếp tục cần đủ BEGIN/nội dung/COMMIT để tái tạo TX3. Có thể đọc lại từ ranh giới TX3, nhận diện các mục đã giữ để không nhân dữ liệu.

Sau khi TX3 hoàn chỉnh và được áp đúng, checkpoint có thể tiến tới 112 theo hợp đồng; hiện hành có ba active payment và tổng 240000.

### 8.5. Đối soát trước khi công bố lại

Kiểm tra khóa hiện hành, source version, trạng thái delete và tổng theo phạm vi. Với bộ bài:

```text
Sau TX2: P1 v2 = 120000, P3 v1 = 50000; P2 đã delete v2
Sau TX3: thêm P4 v1 = 70000
Active rows cuối: 3
Tổng cuối: 240000 VND
Replay TX2/TX3: không đổi active keys/values/tổng
```

Nếu giữ state gồm tombstone, có thể có bốn khóa P1/P2/P3/P4, trong đó P2 không active. Không coi số hàng state đó là số payment được tính tiền.

Đầu ra công bố còn cần đúng phiên bản các bảng tổng hợp, quyền và cache. Applied checkpoint 112 không thay bằng chứng đó.

## 9. Nhiều partition, nhiều nguồn và một điểm tiến độ chung

### 9.1. Checkpoint có thể là một vector

Ví dụ khái niệm:

```json
{
  "source_epoch": "E1",
  "partitions": {
    "A": {"raw_offset": "104", "applied_offset": "101"},
    "B": {"raw_offset": "78", "applied_offset": "78"}
  }
}
```

Đây là tình huống độc lập với log một partition của bộ chuẩn. Số 104 của A không thể so với 78 của B như cùng một trục toàn hệ thống.

Không lấy MAX để nói sản phẩm đã tới 104, cũng không lấy MIN 78 rồi coi mọi thay đổi tới vị trí đó trên cả hai partition đã đủ. Các token có namespace và phạm vi riêng.

### 9.2. Thứ tự toàn cục không tự tồn tại

Một hệ thống có thể bảo đảm thứ tự trong partition, không phải giữa mọi partition. Nếu cùng thực thể được đưa qua nhiều partition, phải biết cơ chế giữ thứ tự hoặc phân xử nguồn.

Một transaction nguồn bị phân phối sang nhiều phần cần metadata/cơ chế ghép nếu sản phẩm yêu cầu atomicity giao dịch. Một partition đã tới COMMIT không tự chứng minh mọi phần ở nơi khác đã được giữ đủ.

Có thể chọn chiến lược định tuyến giữ cùng khóa ở cùng phạm vi thứ tự khi nền tảng cho phép. Điều đó vẫn cần xử lý thay đổi partitioning, generation và công việc cũ khi tái phân phối.

### 9.3. Tiến độ sản phẩm cần điều kiện tương thích

Một báo cáo kết hợp nguồn A/B có thể dùng cutoff nghiệp vụ hoặc manifest kỳ dữ liệu để quyết định READY. Offset từng nguồn dùng để phục hồi đường tiếp nhận; không nhất thiết có một số offset chung.

Nếu cần watermark sản phẩm theo thời gian, phải định nghĩa mốc mà mọi nguồn bắt buộc đã đáp ứng, cùng cách xử lý nguồn không hoạt động/thiếu dữ liệu. Không lấy trung bình timestamp của các nguồn để che nguồn chậm.

Dữ liệu cách ly và missing data vẫn phải phản ánh trong trạng thái đầy đủ. Raw offset cao trên mọi partition chưa chứng minh các thay đổi đã được chấp nhận ở lớp nghiệp vụ.

## 10. Retention log và khoảng không thể replay

### 10.1. Checkpoint chỉ hữu ích khi còn đường đọc lại

Nguồn có thể chỉ giữ log trong một phạm vi thời gian/dung lượng theo cấu hình. Nếu vị trí cần tiếp tục đã bị loại và raw không giữ đủ, không thể lấy token cũ để tái tạo dữ liệu đã mất.

Phải xác minh vị trí đầu còn đọc được và phạm vi cần từ checkpoint theo semantics nguồn. Không chỉ lấy tuổi checkpoint hoặc hiệu hai con số để kết luận chắc chắn gap.

Một nguồn có thể có khoảng token không ứng với sự kiện dữ liệu; chỉ nguồn/giao thức mới xác định những khoảng nào bị mất thực sự.

### 10.2. Khi đã xác nhận có gap

Các hướng xử lý có thể gồm:

- Replay từ raw/đường trung gian còn đủ payload và metadata.
- Đọc từ backup/export lịch sử có phạm vi được xác nhận.
- Tạo snapshot nền mới rồi nối sang log theo giao thức bootstrap phù hợp.
- Dừng hoặc công bố trạng thái thiếu theo quyết định có chủ sở hữu nếu không còn dữ kiện để dựng đủ.

Không nhảy tới latest rồi gọi đồng bộ hoàn tất. Cách đó có thể giữ insert mới nhưng bỏ update/delete ở khoảng mất, làm đích lệch nguồn lâu dài.

Không tự xóa đích và đọc lại hiện tại nếu cần lịch sử mà nguồn không còn cung cấp. Snapshot hiện tại có thể sửa một cách nhìn trạng thái nhưng không phục hồi mọi sự kiện đã mất.

### 10.3. Thiết kế retention cùng outage và catch-up

Phạm vi giữ cần xét:

```text
Thời gian có thể ngừng tiếp nhận
Thời gian phát hiện/điều tra sự cố
Tốc độ đọc bắt kịp so với tốc độ nguồn phát
Thời gian bootstrap hoặc restore dữ liệu
Thời gian kiểm tra/công bố và khoảng dự phòng phù hợp
```

Nếu nguồn phát nhanh hơn năng lực bắt kịp trong dài hạn, consumer có thể không bao giờ giảm backlog. Tăng thời hạn giữ có thể trì hoãn sự cố nhưng không sửa nút thắt thông lượng.

Một số cơ chế CDC có thể giữ tài nguyên/log ở nguồn khi consumer không tiến, gây áp lực lên hệ thống giao dịch tùy cấu hình. Cần theo dõi và phối hợp với chủ sở hữu nguồn, không giữ vô hạn hoặc tự bỏ checkpoint chỉ để giảm dung lượng.

### 10.4. Raw retention cũng cần đủ cho phần chưa áp dụng

Nếu source đã được ACK tới 109 vì raw đủ, nhưng một rule dọn raw xóa TX2 trước khi applier phục hồi từ 104, thiết kế đã làm mất đường được dùng để biện minh cho ACK.

Chính sách raw cần biết phạm vi còn pending/replay và các mục đích khác. Applied xong cũng không tự nghĩa được xóa ngay nếu còn nhu cầu đối soát, rebuild hoặc yêu cầu giữ được xác định riêng.

Đồng thời, raw/log/checkpoint có quyền và vòng đời phù hợp. Không giữ mọi payload nhạy cảm vô hạn chỉ để đơn giản hóa phục hồi.

## 11. Bootstrap và checkpoint khi snapshot nền

### 11.1. Không bắt đầu log tùy ý sau khi full read xong

Trong lúc chụp ảnh nền, nguồn vẫn có thể thay đổi. Nếu chỉ lấy vị trí mới nhất sau khi full read kết thúc rồi đọc từ đó, các thay đổi giữa ảnh nền và vị trí mới có thể không nằm ở đâu trong đích.

Cần một giao thức connector/nguồn xác định quan hệ giữa snapshot và log, như ảnh tại mốc đã biết và phạm vi thay đổi bao phủ sau mốc đó. Cách hiện thực cụ thể khác nhau giữa hệ thống; không tự áp một lịch chung chưa được bảo đảm.

### 11.2. Checkpoint phase phải đủ để tiếp tục snapshot

Một state có thể cần:

```text
Snapshot identity và mốc nguồn liên quan
Chunk/range nào đã được chụp và ghi đủ
Vị trí log bắt đầu/cần giữ để nối ảnh
Phạm vi change đã buffer hoặc áp dụng
Trạng thái kiểm tra và điều kiện chuyển sang continuous
```

Lưu một source offset mà bỏ trạng thái chụp nền có thể không đủ khi tiến trình chết giữa snapshot. Chunk đã ghi lại cũng cần tránh tạo bản sao hoặc ghi đè dữ kiện mới hơn ngoài quy tắc.

### 11.3. Đối soát tại một mốc nguồn ổn định

Sau khi bắt kịp, so tập khóa, trạng thái, version và giá trị với ảnh nguồn tương ứng. Có insert/update/delete xảy ra ở ranh giới snapshot là ca thử cần có.

Tổng khớp chưa chứng minh đủ: một delete bỏ sót và một insert thiếu có thể bù nhau. Kiểm tra theo khóa và các lát cắt quan trọng giúp tìm sai lệch.

Nếu log hết hạn trước khi snapshot/catch-up hoàn thành, phải đánh giá lại đường khôi phục. Không chuyển phase sang CONTINUOUS để bỏ qua phần chưa thể chứng minh.

## 12. Dữ liệu lỗi và thứ tự áp dụng

### 12.1. Lỗi parse/schema không nên làm checkpoint giả tiến

Một payload không đọc được có thể được giữ bền vững trong raw/cách ly nếu giao thức cho phép tiếp nhận tiếp tục. Điều đó không tự làm applied transaction hoàn tất.

Nếu một thay đổi của TX2 lỗi và hợp đồng yêu cầu atomicity TX2, không áp hai thay đổi còn lại rồi đánh dấu TX2 đã xử lý đủ. Cần giữ trạng thái chặn của transaction/phạm vi liên quan, sửa quy tắc hoặc dữ kiện nguồn có thẩm quyền rồi thử lại.

Có thể có sản phẩm cho phép đầu ra một phần hoặc bỏ loại operation ngoài phạm vi đã xác nhận. Phải ghi rõ ngoại lệ và ảnh hưởng; không dùng một lỗi schema như lý do tùy tiện loại dữ liệu bắt buộc.

### 12.2. Poison record và retry có giới hạn

Một record luôn sai theo quy tắc hiện tại không được giải quyết bằng retry vô hạn. Phân biệt lỗi mạng/tài nguyên tạm thời với lỗi hợp đồng/schema/dữ liệu.

Giữ ingest/source identity, position, transaction, reason và raw reference đủ để redrive. Không tự đổi tiền lỗi thành 0 để vượt checkpoint.

Nếu chặn một partition trong khi partition khác tiếp tục, trạng thái sản phẩm phải biết khoảng lệch và các điều kiện đầy đủ. Không để một mốc tối đa chung che partition bị dừng.

### 12.3. Thứ tự và các writer song song

Một applier có thể xử lý độc lập các khóa khi giao thức và mục tiêu cho phép. Nhưng nếu cần giữ thứ tự transaction hoặc ràng buộc liên quan nhiều khóa, phải có cơ chế sắp xếp/phối hợp.

Không phân chia công việc theo file rồi xem thứ tự hoàn thành task là thứ tự nguồn. Task cũ có thể chậm hơn task mới; version/predicate/commit phải ngăn quay trạng thái về quá khứ.

Mức cô lập và giao thức bảng cũng quan trọng. Tách compute không ngăn hai tác vụ cùng ghi bảng hoặc sửa checkpoint nếu không có điều phối thích hợp.

## 13. Phục hồi checkpoint mất, đích bị restore hoặc nguồn đổi epoch

### 13.1. Không suy checkpoint từ bảng hiện hành đơn lẻ

`MAX(source_position)` trên những hàng còn active có thể bỏ qua delete, transaction không có hàng active hoặc các phần chưa áp dụng ở vị trí thấp hơn.

Một bảng hiện hành có P4 ở vị trí cao chưa tự chứng minh mọi thay đổi TX2 đã được áp. Cần ledger/commit metadata và bằng chứng phạm vi liên tục theo giao thức, hoặc replay/đối soát từ mốc an toàn.

Cũng không dùng `MAX(updated_at)` của báo cáo đã lọc trạng thái làm cursor nguồn. Mốc đó không bao phủ mọi operation mà CDC cần tiếp nhận.

### 13.2. Restore đích nhưng checkpoint không quay theo

Giả sử đích được đưa về trạng thái sau TX1 tổng 300000, nhưng checkpoint vẫn là 112. Nếu chỉ đọc sau 112, TX2/TX3 không tự xuất hiện lại.

Kế hoạch phục hồi cần xác định snapshot đích, source positions/raw còn giữ, ledger hiệu ứng và phạm vi phải replay. Chạy lại toàn bộ từ mốc không tương thích cũng có thể nhân dữ liệu nếu ledger/tombstone và đường ghi không được phối hợp.

Không tự xóa checkpoint để thử. Reset cần quyền, lý do, phạm vi, version cấu hình và kiểm chứng sau phục hồi; trạng thái của engine có thể có serialization/metadata riêng cần được công cụ hỗ trợ.

### 13.3. Nguồn phục hồi hoặc failover

Một nguồn sau failover có thể tiếp tục cùng lịch sử theo cơ chế được hỗ trợ, hoặc tạo một namespace/generation khác. Cần biết tình huống thực tế, không mặc định cả hai luôn giống hoặc luôn khác.

Nếu checkpoint không thể ánh xạ vào lịch sử mới, phải có bootstrap/đối soát phù hợp. Không so token mới lớn hơn token cũ rồi kết luận không mất dữ liệu.

Thay filter bảng, connector, key mapping hoặc schema cũng có thể làm state cũ không còn đủ. Ghi phiên bản cấu hình và kế hoạch cutover, đặc biệt khi nhiều consumer còn dùng state trước.

### 13.4. Phạm vi phục hồi cần đúng mục tiêu

RPO/RTO phải nói rõ dữ liệu hoặc sản phẩm nào, mốc đo và điều kiện phục hồi. Một connector chạy lại được nhưng bảng tổng hợp còn sai chưa đáp ứng mục tiêu sản phẩm báo cáo nếu đó là phạm vi được cam kết.

Tính cả đọc lại/restore raw, catch-up, kiểm tra và công bố. Đọc được offset cũ là một điều kiện cần cho một số phương án, không phải bằng chứng toàn chuỗi đã khôi phục.

## 14. Quan sát tiến độ và đối soát

| Chỉ số/kiểm tra | Câu hỏi trả lời |
|---|---|
| Read/raw/applied/published theo nguồn và partition | Chậm ở ranh giới nào? |
| Vị trí đầu còn replay được và headroom retention | Có nguy cơ mất đường tiếp tục không? |
| Transaction đang mở/buffer, tuổi và kích thước | Có phần chưa hoàn tất hoặc transaction rất lớn không? |
| Backlog transaction/thay đổi theo đơn vị được định nghĩa | Năng lực bắt kịp có đủ không? |
| Retry, replay, duplicate và conflict | Có hiệu ứng lặp hoặc cùng identity khác nội dung không? |
| Gap/phạm vi chưa giải thích | Checkpoint có vượt phần chưa xử lý không? |
| Pending/cách ly theo transaction và số tiền đã biết | Đầu ra thiếu những gì? |
| Key/version/delete state so với nguồn | Đồng bộ có giữ trạng thái đúng không? |
| Độ mới và hạn công bố người dùng | Tiến độ CDC có chuyển thành dữ liệu dùng được không? |

Lấy hiệu offset có thể là số mục log, byte, sequence hoặc một đại lượng khác tùy nguồn. Trong log giả, 112 trừ 104 là tám mục BEGIN/COMMIT/thay đổi; không phải tám transaction hay tám giây trễ.

Độ trễ thời gian cần timestamp có ý nghĩa và đồng hồ đủ tin cậy. Dùng source commit time khác event time để tách phần trễ công bố nguồn với phần xử lý của nền tảng khi có dữ kiện.

Một heartbeat có thể chứng minh một tuyến tín hiệu còn hoạt động theo hợp đồng, nhưng không tự chứng minh mọi change nghiệp vụ đã đến. Kết hợp với đối soát tập nguồn và trạng thái áp dụng.

## 15. Phối hợp Spark, dbt, lakehouse và DataOps

### 15.1. Spark và state của engine

Một cơ chế xử lý Spark có checkpoint/state và semantics riêng theo connector/chế độ chạy. Nó có thể lưu offsets nguồn, trạng thái xử lý và metadata cần cho recovery; phải hiểu vị trí nào là của engine, vị trí nào thuộc database nguồn hoặc lớp trung gian.

Không sao chép một số offset từ giao diện giám sát vào file state rồi coi đó là reset hợp lệ. Dùng quy trình/công cụ được hỗ trợ và kiểm chứng input/output sau tiếp tục.

Đường ghi đích cũng cần xử lý replay. Một bảo đảm của engine không tự bao phủ mọi lời gọi API, bảng ngoài hoặc side effect tùy chỉnh trong tác vụ.

### 15.2. dbt bắt đầu từ dữ liệu đã được tiếp nhận theo phạm vi

Trên nền tảng được hỗ trợ, dbt tổ chức biến đổi, phụ thuộc và kiểm tra. Mô hình incremental của dbt không thay cursor CDC nguồn, cũng không tự biết transaction nào còn cách ly ở bước nhận.

Cần nguồn chuẩn hóa có operation/version/source position và hợp đồng đủ. Một mô hình chỉ đọc `updated_at` mới nhất của fact có thể bỏ delete hoặc dữ liệu đã nhận trước nhưng vừa được giải quyết.

Nếu nhiều mô hình tạo nhiều commit, kế hoạch công bố cần biết khi nào tập đầu ra đạt cùng phạm vi. Không dùng applied CDC offset cao như cờ hoàn tất mọi mô hình.

### 15.3. Lakehouse cần commit tương thích và bằng chứng hiệu ứng

Ghi qua giao thức bảng/engine/catalog tương thích cho append, merge và delete. Không đọc hoặc sửa trực tiếp tệp nền để bỏ qua metadata snapshot nếu bảng có tính năng thay đổi/xóa cần được áp dụng.

Transaction ID/operation metadata của engine, nếu được hỗ trợ, có thể giúp xác minh commit sau lỗi. Phải kiểm chứng phạm vi, thời hạn giữ và semantics; không giả mọi định dạng bảng có cùng trường hay cùng cơ chế chống replay.

Snapshot hiện hành đúng một bảng không tự tạo transaction nhiều bảng hoặc đầy đủ lịch sử nguồn. Các bảo đảm đó cần được thiết kế riêng.

### 15.4. Điều phối và DataOps giữ state có thể giải thích

Bộ điều phối quản lý quyền sở hữu run/scope, trạng thái source/raw/applied/publication, retry và backfill. Tránh hai bộ lịch cùng khởi tạo worker cho cùng phạm vi mà không biết tương tác.

Lưu phiên bản connector, cấu hình, schema, quy tắc key/version/delete, checkpoint reset và các bằng chứng đối soát. Lineage nối output với source scope/raw/commit giúp điều tra phần bị bỏ khi cursor đã đi qua.

Runbook cần mô tả cách xác minh commit chưa rõ, tìm vị trí còn replay được, giữ/điều chỉnh state và công bố sau phục hồi. “Xóa checkpoint rồi chạy lại” không phải một runbook đủ cho dữ liệu đang được sử dụng.

## 16. Bộ tình huống nghiệm thu

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Dừng sau đọc, trước giữ raw | Không ACK phạm vi chưa có đường phục hồi |
| Raw đủ, apply chưa chạy | Có thể replay từ raw đúng identity/schema/scope |
| Apply commit, checkpoint cũ | Replay không nhân hiệu ứng; tiến độ được xác nhận lại |
| Timeout commit chưa rõ | Không tự coi chưa ghi; có đường tra trạng thái |
| Dừng giữa transaction | Không công bố phần transaction như đã hoàn tất nếu hợp đồng yêu cầu nguyên tử |
| Delete rồi bản cũ phát lại | Không làm dữ liệu sống lại |
| Hai worker sửa checkpoint | Không ghi đè tiến độ ngoài thẩm quyền/điều kiện |
| Worker áp vị trí sau trước vị trí trước | Không dùng MAX che phần còn thiếu |
| Log cần đọc đã hết hạn | Phát hiện gap, không nhảy latest rồi báo đủ |
| Snapshot nền đang chạy, nguồn tiếp tục đổi | Snapshot/log không có khoảng mất không giải thích |
| Đích restore, checkpoint còn mới | Replay/đối soát khôi phục dữ liệu bị bỏ |
| Nguồn đổi epoch hoặc scope | Checkpoint cũ được xác minh hoặc từ chối đúng |
| Một partition bị lỗi dữ liệu | Product không READY chỉ từ tiến độ partition khác |
| Hết hạn raw/log/checkpoint | Không phá đường recovery đang được cam kết |

Dùng dữ liệu tổng hợp, nguồn và tài nguyên thử có phạm vi rõ. Các ca cần trạng thái trước, lịch thao tác, điểm dừng, kỳ vọng và cách khởi tạo lại.

Thử nghiệm hữu hạn kiểm chứng tích hợp trong cấu hình đã thử, không thay bảo đảm của nguồn/connector/engine hoặc chứng minh mọi lịch concurrency đều an toàn. Trên bộ chuẩn, sau mọi replay hợp lệ của TX2/TX3 phải có ba active payment, đúng version và tổng 240000.

## 17. Bài tập tự kiểm tra

### Bài 1: Bốn mốc khác nhau

Connector đã đọc tới 109, raw đủ tới 109, checkpoint applied còn 104. TX2 có thể đã commit đích nhưng client không nhận xác nhận.

Có thể nói đích chắc chắn chưa có TX2 không? Nên xác minh gì trước replay? Vì sao raw durable và applied checkpoint cần được phân biệt?

### Bài 2: Tính các trạng thái

Dùng log giả của bài. Tổng sau TX1, sau TX2 và sau TX3 lần lượt là bao nhiêu? Nếu chỉ sửa P1 của TX2 trước khi các phần còn lại có hiệu lực, tổng tạm nào có thể bị lộ?

Điều kiện atomicity nào cần kiểm tra nếu người dùng không được thấy trạng thái tạm đó?

### Bài 3: Offset không có cùng namespace

Partition A có offset 104, B có offset 78. Một dashboard báo watermark chung là 104 vì lấy MAX.

Sai ở đâu? Cần biểu diễn vector và điều kiện sẵn sàng sản phẩm thế nào? Khi nào mới có thể định nghĩa một watermark thời gian chung có ý nghĩa?

### Bài 4: Log đã không còn

Nguồn xác nhận đoạn log mà checkpoint cần đã bị loại, raw cũng không có đủ payload. Người vận hành định tiếp tục từ latest để connector hết báo lỗi.

Những loại update/delete nào có thể bị bỏ? Cần xem xét đường snapshot/bootstrap/backup nào và trạng thái dữ liệu phải được công bố ra sao khi chưa chứng minh đủ?

### Bài 5: Restore và cursor

Đích quay về sau TX1 nhưng checkpoint vẫn 112. Lần sau chỉ đọc sau 112.

TX2/TX3 có tự trở lại không? Cần phối hợp snapshot đích, raw, ledger, checkpoint và quy tắc ghi nào? Vì sao không suy mốc từ MAX(position) của các active row?

### Bài 6: Transaction chưa đầy đủ

Trong log giả, reader thấy 110/111 nhưng chưa thấy 112. Sau đó buffer trong RAM mất.

Có được tiến applied checkpoint tới 111 không nếu phải giữ nguyên tử giao dịch? Cần lưu gì bền vững hoặc chọn mốc đọc lại nào? Source chỉ phát committed transaction trong một triển khai khác có làm ví dụ này thành quy tắc chung cho mọi connector không?

### Bài 7: Checkpoint và thời gian

Applied position là 104, nguồn có 112. Người học ghi “trễ tám giây và tám giao dịch”.

Hai kết luận có đúng với log giả không? Cần các timestamp/đơn vị và số đo nào để nói về backlog và độ mới người dùng?

## 18. Gợi ý tự đối chiếu

**Bài 1:** Không; timeout hoặc checkpoint cũ chưa chứng minh transaction chưa xảy ra. Tra commit/ledger/operation theo identity nguồn/epoch/transaction/position và nội dung theo cơ chế đích. Nếu đã áp đúng, không tạo thêm hiệu ứng rồi xác nhận tiến độ. Raw đủ bảo vệ đường đọc lại; applied checkpoint bảo vệ phạm vi đã xác nhận áp dụng, hai khẳng định khác nhau.

**Bài 2:** Tổng lần lượt 300000, 170000 và 240000. Chỉ sửa P1 trước có thể lộ 320000 cùng P2 cũ. Nếu hợp đồng không cho phép, cần atomic commit hoặc công bố phiên bản đủ của toàn phạm vi TX2, với reader tuân thủ. Chỉ cập nhật checkpoint sau cùng không xóa khoảng đã lộ trạng thái trộn.

**Bài 3:** Token thuộc hai namespace, không phải một trục toàn cục để lấy MAX. Giữ tiến độ từng partition cùng các phạm vi còn thiếu; product READY cần điều kiện đúng những nguồn/phạm vi bắt buộc. Watermark thời gian chung chỉ có ý nghĩa khi các mốc thời gian và bảo đảm đầy đủ được định nghĩa tương thích, không phải lấy trung bình hoặc chọn nguồn nhanh nhất.

**Bài 4:** Có thể bỏ các sửa/xóa trong đoạn mất và để trạng thái đích sai lâu dài dù insert mới vẫn tới. Tìm raw/backup/export còn đủ hoặc snapshot nền mới nối log đúng giao thức. Nếu chưa có đường dựng đủ, báo gap/chưa đủ và quyết định có owner; không nhảy latest rồi coi đồng bộ hoàn tất. Snapshot hiện tại cũng không tự phục hồi mọi sự kiện lịch sử.

**Bài 5:** Không tự trở lại nếu chỉ đọc sau 112. Cần phạm vi TX2/TX3 có thể replay, trạng thái đích/ledger và cách apply chống lặp/version/delete, cùng checkpoint tương thích. MAX ở active rows có thể bỏ delete hoặc khoảng chưa áp ở vị trí thấp, không chứng minh một ranh giới đầy đủ. Reset phải theo công cụ và kế hoạch có đối soát.

**Bài 6:** Chưa có transaction hoàn chỉnh nên không xác nhận đã áp tới giữa nó theo hợp đồng bài. Giữ raw/buffer và context đủ để hoàn tất, hoặc checkpoint tại ranh giới transaction hoàn chỉnh trước rồi đọc lại TX3 bằng cơ chế phù hợp. Connector phát committed transaction có lịch khác; phải dùng semantics thật, không suy mọi nguồn đều lộ BEGIN/update trước COMMIT như log giả.

**Bài 7:** Không. Chênh là tám mục position trong giao thức giả, bao gồm marker, không phải tám giao dịch và không nói thời gian. Backlog cần đơn vị changes/transactions/bytes theo nguồn; lag thời gian cần source commit/availability timestamps đúng nghĩa, đồng hồ phù hợp và mốc công bố đầu ra. Tiến độ log và độ mới sản phẩm phải được đo riêng.

## 19. Ghi nhớ

Vị trí log và offset có ý nghĩa trong danh tính nguồn, epoch, partition, scope và giao thức cụ thể. Giữ riêng tiến độ đọc, raw bền vững, áp dụng và công bố; không dùng một token cao nhất làm bằng chứng mọi dữ liệu đã đủ.

Thiết kế replay cho khoảng lỗi giữa commit và checkpoint, giữ ranh giới transaction, version/delete và đường xác minh trạng thái chưa rõ. Phối hợp retention, bootstrap, restore và đối soát cùng Spark, dbt, warehouse hoặc lakehouse trong DataOps để pipeline tiếp tục sau sự cố mà không mất hoặc nhân dữ liệu âm thầm.