# Quản lý transaction và producer có tính idempotent khi công cụ hỗ trợ

Một producer gửi record, chờ quá lâu rồi không biết broker đã nhận hay chưa. Nếu gửi lại, có thể xuất hiện bản sao. Một processor đọc đầu vào, ghi hai topic đầu ra rồi chết trước khi lưu tiến độ cũng có thể phát lại phần đã ghi. Idempotent producer và transaction là những công cụ có thể hỗ trợ các khoảng lỗi đó, nhưng chúng bảo vệ những phạm vi khác nhau.

Thiết kế đúng cần nêu rõ công cụ thực sự hỗ trợ gì: chống lặp retry ở đường producer, atomic commit nhiều record, phối hợp tiến độ consumer hay khả năng đọc theo trạng thái commit. Những bảo đảm trong broker không tự bao phủ thay đổi nguồn, mọi side effect bên ngoài hoặc toàn bộ warehouse/lakehouse. Bài này xây dựng cách quản lý các ranh giới đó trong pipeline Data Engineering, có Spark, dbt và thực hành DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt idempotency của producer, dedup sự kiện nghiệp vụ và transaction.
- Xác định phạm vi atomicity/visibility thực tế trước khi dùng thuật ngữ exactly once.
- Thiết kế một luồng consume–transform–produce có tiến độ đầu vào cùng commit với đầu ra khi nền tảng hỗ trợ.
- Xử lý retry, abort, commit chưa rõ và producer cũ mất ownership.
- Nhận biết những phần warehouse/lakehouse và side effect cần cơ chế riêng.
- Xây dựng metric, runbook và ca nghiệm thu mà không suy bảo đảm vượt khả năng công cụ.

Tên API trong mã giả, các identity và số liệu là minh họa. Bài không khẳng định mọi broker, connector hoặc phiên bản engine đều hỗ trợ những tính năng được mô hình hóa.

## 2. Ba khái niệm cần tách biệt

### 2.1. Idempotency ở đường gửi producer

Một nền tảng có thể nhận diện việc gửi lại cùng đơn vị dữ liệu trong giao thức producer, chẳng hạn dựa trên danh tính producer/generation và sequence theo phạm vi được hỗ trợ. Khi cùng lần gửi được retry theo đúng giao thức, broker có thể tránh ghi thêm một bản sao ngoài hợp đồng.

Điều này cần cấu hình, client và hành vi retry tương thích. Không chỉ thấy một tùy chọn có tên idempotent rồi suy mọi lần gọi publish về sau đều được gộp.

Producer có thể gửi hai record có cùng event_id như hai lần publish mới hợp lệ trong giao thức transport. Nếu nền tảng không có dedup nghiệp vụ tương ứng, chúng vẫn có thể là hai record được commit.

### 2.2. Dedup sự kiện nghiệp vụ

Event ID nhận diện một khẳng định logic do nguồn phát ra. Retry hoặc replay cùng khẳng định nên giữ event ID theo hợp đồng nguồn.

Consumer có thể cần nhận diện bằng cặp như `(source_system, event_id)` để không áp cùng sự kiện hai lần. Phạm vi duy nhất phải được nêu rõ; source version/entity key còn phục vụ chọn trạng thái hiện hành và xử lý bản cũ.

Transport idempotency không tự biết hai record được phát ở hai ngày, hai session hoặc hai topic có cùng nghĩa nghiệp vụ. Ngược lại, hash payload giống nhau không chứng minh hai sự kiện độc lập là một.

### 2.3. Transaction

Transaction có thể cho phép một tập ghi được commit hoặc abort như một đơn vị trong phạm vi nền tảng hỗ trợ. Phạm vi đó có thể gồm nhiều record/topic/partition và, trong một số giao thức, tiến độ consumer liên quan.

Cần phân biệt tập ghi đã commit với record đang được gửi hoặc đã được broker nhận vào một phần log vật lý. Một lần send thành công chưa tự là transaction đã commit.

Transaction cũng không tự chống việc ứng dụng chủ ý phát cùng event logic trong hai transaction khác nhau. Nó quyết định quan hệ commit của các thao tác trong từng transaction, không tự định nghĩa danh tính nghiệp vụ toàn lịch sử.

| Cơ chế | Chủ yếu trả lời câu hỏi |
|---|---|
| Idempotent producer | Retry cùng đơn vị gửi theo giao thức có bị ghi lặp không? |
| Event/entity identity | Đây có phải cùng sự kiện hoặc phiên bản thực thể đã xử lý không? |
| Broker transaction | Những ghi/tiến độ nào cùng được commit hoặc abort trong phạm vi hỗ trợ? |
| Consumer isolation | Reader được thấy record theo trạng thái commit nào? |
| Sink idempotency/transaction | Hiệu ứng ở warehouse, lakehouse hoặc dịch vụ ngoài có chịu replay đúng không? |

## 3. Nêu phạm vi bảo đảm trước khi nói exactly once

### 3.1. Một tuyến có nhiều ranh giới commit

```text
Giao dịch nghiệp vụ ở nguồn
  → hình thành sự kiện/outbox theo thiết kế nguồn
  → producer gửi vào broker
  → processor đọc, biến đổi và ghi broker đầu ra
  → consumer ghi warehouse/lakehouse
  → mô hình tổng hợp và sản phẩm được công bố
```

Mỗi mũi tên có thể có retry, checkpoint và nơi lưu state riêng. Một transaction ở broker giữa không tự bao phủ giao dịch database nguồn hoặc bảng đích ngoài broker.

### 3.2. Câu khẳng định cần đủ điều kiện

Thay vì nói “pipeline exactly once” chung chung, cần nêu:

```text
Input nào và danh tính của nó là gì?
Effect/output nào đang được bảo vệ?
Ranh giới transaction/checkpoint nằm ở đâu?
Consumer nhìn theo trạng thái commit nào?
Retry, restart, fencing và retention chịu những điều kiện gì?
Những side effect nào nằm ngoài phạm vi?
```

Một consumer có thể xử lý một input transport đúng một lần theo giao thức trong khi nguồn đã gửi cùng sự kiện nghiệp vụ thành hai input khác nhau. Hai câu chuyện không mâu thuẫn; chúng đang nói về hai đơn vị nhận diện khác nhau.

### 3.3. Tính đúng dữ liệu không chỉ là số bản sao

Một record duy nhất nhưng sai key, sai version hoặc sai quy tắc biến đổi vẫn là kết quả sai. Transaction không sửa timestamp nguồn lỗi, schema bị hiểu nhầm hoặc một phép tổng cộng các ảnh trạng thái như delta.

Cần phối hợp kiểm tra hợp đồng, source identity, schema, event/entity version và đối soát. Bảo đảm giao nhận/commit là một phần của tính đúng đầu cuối.

## 4. Điều kiện cần xác minh ở công cụ thực tế

### 4.1. Khả năng producer và độ bền

Cần kiểm tra client/nền tảng hỗ trợ cơ chế idempotency nào, phạm vi session/generation, cách quản lý sequence, ordering, retry và request đang bay. Những cấu hình liên quan có thể ràng buộc nhau theo sản phẩm.

Độ bền còn phụ thuộc cách broker xác nhận, replica/quorum và hành vi khi tài nguyên/lỗi hạ tầng xảy ra. Idempotency tránh một loại bản sao không tự thay mọi yêu cầu durability.

Không thêm vòng retry tự chế bằng cách tạo một lần publish mới mà không biết nó còn thuộc cùng đơn vị gửi được nhận diện hay không.

### 4.2. Phạm vi transaction

Phải biết transaction có thể chứa những tài nguyên nào, có hỗ trợ gắn tiến độ consumer không, có giới hạn thời gian/kích thước không và xử lý commit chưa rõ thế nào.

Nếu công cụ chỉ hỗ trợ một topic hoặc một phạm vi hẹp, không giả ghi nhiều nơi được atomic. Nếu nó không hỗ trợ transaction phù hợp, cần chọn thiết kế khác như output có identity, staging, idempotent consumer hoặc giao thức phối hợp được hỗ trợ.

### 4.3. Isolation của reader

Một reader cần chế độ/phương thức chỉ xử lý record committed nếu muốn dựa vào transaction để tránh hiệu ứng từ ghi bị abort. Cách cấu hình và những giới hạn cần được xác minh theo nền tảng.

Một reader có thể quan sát dữ liệu chưa commit theo chế độ khác, tùy công cụ. Không dùng nó để tác động sink rồi kỳ vọng broker abort sẽ tự hoàn tác những hiệu ứng đã tạo bên ngoài.

### 4.4. Atomic commit không tự tạo một lần đọc nhiều topic nhất quán

Tập record có chung trạng thái commit không có nghĩa hai consumer độc lập sẽ nhận và áp toàn bộ tập đó tại cùng một thời điểm. Chúng có thể có lịch poll, assignment, tốc độ và checkpoint khác nhau.

Nếu sản phẩm cần nhìn nhiều bảng/luồng như một phiên bản nhất quán, cần cơ chế consumer/sink/công bố tương ứng. Không suy atomic broker transaction tự là atomic report nhiều bảng.

## 5. Các danh tính dùng trong thiết kế

### 5.1. Không dùng một ID cho mọi vai trò

| Danh tính | Ý nghĩa |
|---|---|
| Source event ID | Nhận diện sự kiện logic qua retry/replay |
| Entity key và source version | Nhận diện thực thể và phiên bản có thẩm quyền |
| Topic/partition/position | Nhận diện vị trí transport theo namespace |
| Producer identity/generation/sequence | Phục vụ giao thức producer theo khả năng nền tảng |
| Logical transactional writer identity | Nhận diện writer logic để khôi phục/quản lý ownership nếu công cụ yêu cầu |
| Transaction attempt label | Mã điều tra từng lần thử trong ví dụ/log ứng dụng |
| Consumer group/ownership metadata | Phạm vi tiến độ và quyền xử lý đầu vào |
| Run/trace/correlation ID | Nối các hoạt động liên quan, không tự là khóa dedup |

Tên trường/khả năng xuất metadata cụ thể khác nhau theo công cụ. Không cần tự tạo mọi cột này nếu engine quản lý chúng, nhưng cần hiểu vai trò để không thay thế nhầm.

### 5.2. Writer identity cần khớp vòng đời ownership

Nếu nền tảng dùng một identity ổn định cho writer logic và generation để ngăn writer cũ, phải thiết kế mapping phù hợp với instance/subtask/phạm vi sở hữu của engine.

Hai writer active không được tùy tiện dùng chung một identity vốn chỉ dành cho một writer logic. Ngược lại, tạo identity hoàn toàn mới mỗi lần restart chỉ để tránh cơ chế fencing có thể làm mất mục tiêu khôi phục/loại writer cũ của thiết kế.

Fencing là cơ chế từ chối tác động của writer không còn hợp lệ trong phạm vi được hỗ trợ. Một lease ở bộ điều phối không tự ngăn mọi lời gọi ngoài broker nếu đích đó không kiểm tra quyền tương ứng.

### 5.3. Transactional writer identity không là event ID

Một writer có thể thực hiện nhiều transaction liên tiếp. Mã writer ổn định không có nghĩa mọi sự kiện do writer đó phát là cùng một event.

Trong bài, T1, T2, T3a là nhãn lần thử để giải thích lịch lỗi. Chúng không giả định là tên trường transaction ID thực tế được broker cấp hoặc quy tắc phải dùng trong ứng dụng.
## 6. Tình huống consume–transform–produce tự chứa

### 6.1. Khả năng giả định của nền tảng

Để lập luận cụ thể, xét một nền tảng giả có đủ các khả năng:

- Input là log có partition và tiến độ consumer group.
- Producer hỗ trợ retry có nhận diện theo giao thức của nó.
- Một broker transaction có thể chứa record ở hai topic đầu ra cùng tiến độ đầu vào của group theo ownership hợp lệ.
- Commit làm toàn bộ tập ghi/tiến độ đó có trạng thái committed; abort không làm chúng trở thành đầu ra committed.
- Consumer đầu ra được cấu hình chỉ xử lý dữ liệu committed.
- Có quy trình khôi phục writer/transaction và ngăn writer cũ theo cơ chế nền tảng.

Đây là giả định của ví dụ, không phải mô tả mọi broker. Nếu công cụ triển khai thiếu một khả năng, phải đổi thiết kế hoặc thu hẹp bảo đảm.

### 6.2. Bốn input event

Topic input là `orders.input.demo`, partition P0, group `normalize_orders_demo`. Offset 10–13 là các số liên tiếp theo giao thức giả. Group bắt đầu với next_offset = 10.

Có nguồn SHOP_A, tenant T01 và hai order A, B. Mỗi event có event ID duy nhất, source version theo order và ảnh after đầy đủ status, amount, currency cho projection của bài. Amount là VND nguyên.

| Input offset | Event ID | Order | Version | Status sau | Amount, VND |
|---:|---|---|---:|---|---:|
| 10 | E1 | A | 1 | ACTIVE | 100000 |
| 11 | E2 | B | 1 | ACTIVE | 200000 |
| 12 | E3 | A | 2 | ACTIVE | 120000 |
| 13 | E4 | B | 2 | CANCELLED | 200000 |

CANCELLED chỉ loại B khỏi tổng đơn ACTIVE, không nói đã hoàn tiền. Không có nhiều currency, giao dịch liên order, dữ kiện mâu thuẫn hoặc event lặp trong bộ chuẩn.

### 6.3. Hai loại output

Với mỗi input event, processor tạo:

```text
N(E): một record chuẩn hóa ở orders.normalized.demo
A(E): một record audit ở orders.audit.demo
```

Cả hai giữ event key nguồn, entity key/version, input reference và version quy tắc biến đổi phù hợp. Danh tính output logic cần phân biệt loại output, ví dụ `(source_event_key, output_kind, rule_version)`.

Không dedup toàn bộ hai topic chỉ theo E1 rồi bỏ record audit vì đã có record normalized. Chúng là hai đầu ra có mục đích khác nhau của cùng nguồn gốc.

Processor trong bộ này biến đổi xác định từ dữ kiện đã cho, chưa ghi database hoặc gọi API ngoài broker. Bảng current được consumer khác dựng từ normalized output sau đó.

## 7. Lịch transaction có một lần abort

### 7.1. Các lần thử

Mỗi lần thử ở bảng chỉ xử lý một input để dễ thấy ranh giới:

| Nhãn lần thử | Input | Đầu ra được chuẩn bị | Kết quả | Committed next của input sau kết quả |
|---|---|---|---|---:|
| T1 | 10 / E1 | N(E1), A(E1) | COMMIT | 11 |
| T2 | 11 / E2 | N(E2), A(E2) | COMMIT | 12 |
| T3a | 12 / E3 | N(E3), A(E3) | ABORT đã được xác nhận | 12 |
| T3b | 12 / E3 | N(E3), A(E3) | COMMIT | 13 |
| T4 | 13 / E4 | N(E4), A(E4) | COMMIT | 14 |

T3b đọc/xử lý lại E3 vì T3a không làm input progress trở thành committed. Source event ID và nội dung logic được giữ; T3b là nhãn lần thử mới, không phải event nghiệp vụ mới.

### 7.2. Dữ liệu committed mà downstream có thể xử lý

Sau khi biết kết quả các transaction và đọc đủ phạm vi committed tương ứng:

```text
Normalized: N(E1), N(E2), N(E3), N(E4)
Audit:      A(E1), A(E2), A(E3), A(E4)
Input committed next: 14
```

Có bốn event logic nguồn và tám application record đầu ra committed: bốn ở mỗi topic. N(E3)/A(E3) của lần T3a abort không được reader committed dùng làm hiệu ứng nghiệp vụ.

Ứng dụng đã chuẩn bị hai record ở mỗi năm lần thử, tổng mười record dữ liệu theo lịch giả. Không gọi số này là chính xác số record vật lý trên mọi log: broker có thể còn metadata, marker, replication hoặc cách lưu khác.

### 7.3. Abort không có nghĩa mọi byte đã biến mất

Một broker có thể lưu record/metadata của lần thử abort trong một dạng log nội bộ. Bảo đảm cần dựa vào trạng thái transaction và chế độ đọc phù hợp, không dựa vào giả định “abort là không còn byte nào”.

Vị trí transport có thể có khoảng không tương ứng record committed mà ứng dụng được đọc. Không kết luận mất dữ liệu chỉ từ offset không liên tiếp nếu giao thức không định nghĩa đó là gap.

### 7.4. Kỳ vọng current state

Khi consumer normalized đã áp đủ bốn output committed theo hợp đồng source version:

```text
A: ACTIVE v2, 120000 VND
B: CANCELLED v2, 200000 VND
Số order state: 2
Số đơn ACTIVE: 1
Tổng ACTIVE: 120000 VND
```

Sau E1/E2, tổng ACTIVE là 300000. T3a abort không tạo thay đổi committed. T3b commit E3 làm tổng thành 320000 khi đã áp đủ phạm vi đó. T4 làm tổng ACTIVE còn 120000.

Các giá trị này là kỳ vọng khi downstream đã xử lý đủ phạm vi nêu ra. Một group audit nhanh không tự làm group current state bắt kịp hoặc hai bảng được công bố đồng thời.

## 8. Gắn tiến độ đầu vào với đầu ra

### 8.1. Khoảng lỗi khi dùng hai commit độc lập

Nếu ghi output trước rồi commit input ở thao tác độc lập:

```text
Output của E3 đã committed
Tiến trình chết trước khi input next tiến từ 12 lên 13
Restart đọc lại input 12 → có thể phát output lần nữa
```

Nếu commit input trước output, lỗi ở giữa có thể làm bỏ đầu ra. Một transaction bao phủ đúng hai phần có thể loại khoảng lệch đó theo bảo đảm nền tảng.

Không giải quyết bằng cách gọi hai API sát nhau rồi coi chúng là một transaction.

### 8.2. Mã giả của một vòng xử lý

```text
Xác nhận ownership và khởi tạo/khôi phục writer theo cơ chế hỗ trợ
Đọc batch từ input trong đúng scope và trạng thái tiến độ
Kiểm tra identity, schema và quy tắc xử lý

Bắt đầu broker transaction
  tạo output theo dữ kiện và version quy tắc được chọn
  gửi normalized/audit record cần thiết
  gắn input next-position vector vào transaction,
    cùng ownership/group metadata mà giao thức yêu cầu
Commit transaction theo API được hỗ trợ

Nếu commit được xác nhận:
  đánh dấu lần xử lý thành công theo ranh giới broker
Nếu abort được xác nhận:
  phục hồi trạng thái local và input position để xử lý lại đúng batch
Nếu kết quả chưa rõ:
  dùng quy trình khôi phục/xác minh của nền tảng;
  không tự coi thành công hoặc abort
```

Đây không phải code đã chạy hoặc tên API cần sao chép. Engine có thể quản lý nhiều bước; ứng dụng không được thêm một vòng commit riêng làm phá ranh giới engine đang giữ.

### 8.3. Không commit input bên ngoài transaction một cách mâu thuẫn

Nếu một cơ chế commit tự động khác vẫn tiến input theo vị trí đã fetch, nó có thể vượt transaction đang xử lý. Cần cấu hình/phối hợp theo giao thức thực tế để một nguồn sự thật xác định tiến độ.

Ngược lại, nếu engine đã có checkpoint tích hợp, không tự tắt/ghi đè các thành phần chỉ theo tên tùy chọn. Phải hiểu engine đang dùng broker group offset hay state khác và bảo đảm nào được hỗ trợ.

### 8.4. Abort không tự quay lại mọi state local

Sau khi fetch, vị trí trong client có thể đã tiến. Abort transaction không mặc định tự đưa mọi biến ứng dụng hoặc state xử lý về trước.

Cần giữ batch hoặc điều chỉnh vị trí theo quy trình hỗ trợ, đồng thời rollback/rebuild state local đã bị thay đổi nếu cần. Nếu state aggregate đã cộng E3 rồi abort output nhưng không hoàn tác state, xử lý lại có thể cộng hai lần.

Một engine stateful có thể có cơ chế phối hợp state/changelog/checkpoint riêng. Không thay nó bằng một cặp begin/commit ở producer rồi coi toàn bộ state đã atomic.

## 9. Retry transport khác gửi lại event bằng một lần publish mới

### 9.1. Retry thuộc cùng đơn vị giao thức

Khi một send timeout, client idempotent được hỗ trợ có thể gửi lại theo cùng danh tính/sequence để broker nhận diện retry. Cần dùng đường API/cấu hình tương thích thay vì tự tạo một record mới rồi gọi đó là retry.

Phạm vi bảo vệ qua restart, thay generation hoặc thay producer tùy nền tảng. Không suy tính duy nhất vô hạn cho mọi payload cùng event_id từ một tùy chọn producer.

### 9.2. Input lặp là một bài toán khác

Xét nhánh mở rộng độc lập sau bộ chuẩn: nguồn đưa thêm input offset 14 mang cùng E3, cùng entity version/nội dung, do replay ứng dụng. Processor xử lý record input mới đó trong một transaction hợp lệ và phát N(E3), A(E3) bằng các lần gửi mới.

Idempotent producer không tự biết đây là cùng sự kiện nghiệp vụ đã có. Nếu không có dedup nghiệp vụ, mỗi topic có thể có năm record committed thay vì bốn, dù chỉ có bốn event logic nguồn duy nhất.

Giao thức consume–produce có thể đã xử lý từng record input đúng theo phạm vi của nó, trong khi duplicate nghiệp vụ vẫn được truyền tiếp. Cần event key, output identity và sink semantics nếu yêu cầu không tạo hiệu ứng lặp.

### 9.3. Cùng event ID nhưng nội dung khác cần điều tra

Nếu E3 lần sau có amount khác mà không có quy tắc correction/danh tính mới phù hợp, đó là xung đột nội dung theo hợp đồng, không tự là retry bình thường.

Không chọn bản nhận sau cùng chỉ để tránh lỗi. Giữ raw, identity, reason và phạm vi ảnh hưởng để xử lý. Một transaction commit thành công không làm payload mâu thuẫn trở thành đúng.

### 9.4. Giữ output logic có thể tái lập

Nếu retry cùng input nhưng code tạo ID nghiệp vụ ngẫu nhiên mới, đọc một bảng tham chiếu đã đổi hoặc dùng now làm dữ kiện nghiệp vụ, hai lần thử có thể tạo nội dung khác.

Cần xác định nguồn dữ kiện, version tham chiếu/quy tắc và phần metadata nào được phép đổi. Transaction không tự làm hàm biến đổi xác định hoặc giữ mọi lookup lịch sử.

## 10. Commit chưa rõ và phục hồi writer

### 10.1. Các điểm lỗi cần phân biệt

| Điểm lỗi | Điều có thể nói | Hành động thiết kế cần có |
|---|---|---|
| Trước khi bắt đầu transaction | Chưa có tập ghi transaction của lần thử | Xử lý lại input theo tiến độ đúng |
| Đã gửi một phần, chưa có commit được xác nhận | Có thể còn transaction đang mở/chưa rõ | Khôi phục theo giao thức; không dùng record chưa committed như kết quả cuối |
| Abort đã được xác nhận | Tập ghi không thành đầu ra committed theo giả định | Hoàn tác state local và xử lý lại đúng phạm vi |
| Gửi commit rồi timeout | Chưa biết kết quả cuối từ phía client | Xác minh/khôi phục theo cơ chế nền tảng |
| Broker đã commit nhưng client chưa nhận ACK | Output/progress có thể đã cùng committed | Không phát lại mù như một input chưa làm |
| Output committed nhưng warehouse chưa apply | Broker đã hoàn tất phạm vi của nó | Consumer đích tiếp tục với checkpoint/sink semantics riêng |

Bảng không yêu cầu mọi broker có một API query transaction trạng thái giống nhau. Cần dùng cơ chế authoritative và recovery thực tế của công cụ.

### 10.2. Không coi timeout là abort

Nếu T3 gửi commit rồi timeout, không được tự lập bảng “T3 abort” như lịch chuẩn. Có thể transaction thực tế đã commit, khi đó input next và output đã đi cùng trạng thái theo giả định nền tảng.

Kế hoạch tiếp tục cần khôi phục writer/ownership và tiến độ đúng. Tự phát N(E3)/A(E3) trong một transaction mới mà chưa giải quyết kết quả cũ có thể tạo duplicate nghiệp vụ nếu input đã được xử lý.

### 10.3. Fenced writer không nên tranh quyền bằng retry vô hạn

Nếu công cụ từ chối writer cũ vì một generation/owner mới đã tiếp quản, writer cũ phải dừng theo quy trình và giải phóng phần công việc thuộc ownership đã mất.

Không liên tục khởi tạo lại với cùng identity để giành quyền qua lại. Cần kiểm tra mapping identity, assignment, deployment và cơ chế chỉ có writer logic hợp lệ hoạt động.

Fencing ở broker không tự hoàn tác lời gọi API ngoài mà writer cũ đã gửi. Đó là lý do cần nêu phạm vi side effect ngay từ thiết kế.

## 11. Ranh giới với database nguồn và sink ngoài broker

### 11.1. Database nguồn và publish là hai tác động khác nhau

Nếu nguồn commit đơn hàng rồi publish event ở thao tác độc lập, lỗi ở giữa có thể tạo thay đổi nguồn mà thiếu event. Nếu publish trước nhưng nguồn rollback, có thể có event về điều chưa được xác nhận.

Một mô hình outbox hoặc cơ chế nguồn hỗ trợ có thể giữ thay đổi nghiệp vụ cùng bản ghi sự kiện ở phạm vi transaction nguồn. Relay sau đó phát theo identity bền vững và cơ chế chịu retry.

Broker transaction không tự bao phủ database nguồn chỉ vì cùng một ứng dụng gọi hai API. Outbox cũng không tự loại mọi duplicate ở broker khi relay chết/restart; event identity và consumer semantics vẫn cần được thiết kế.

### 11.2. Warehouse/lakehouse cần ranh giới apply riêng

Consumer output đọc committed record rồi ghi một bảng ngoài broker có khoảng lỗi commit đích/checkpoint riêng. Nếu đích đã ghi nhưng consumer chưa xác nhận tiến độ, record có thể được giao lại.

Có thể cần idempotent apply, event ledger, source version, transaction ở đích hoặc giao thức sink được hỗ trợ. Broker transaction ở upstream không tự làm lần ghi đích đó đúng một lần.

Với bảng current, E1 cũ phát lại sau E3 không được hạ A từ v2 xuống v1. E2 phát lại sau E4 không được làm B ACTIVE trở lại. Với audit, cùng event/output identity cần được gộp theo đúng phạm vi.

### 11.3. Side effect trong lúc transaction mở không tự được rollback

Nếu processor gửi HTTP, email hoặc gọi một dịch vụ ngoài rồi broker transaction abort, broker không tự hoàn tác tác động ngoài đó.

Cần tách thành một luồng tác vụ/intent có identity và consumer chịu retry, hoặc dùng một giao thức phối hợp thực sự bao phủ phạm vi nếu có. Không tạo tác động ngoài trước rồi chỉ ghi transaction marker để gọi là atomic.

### 11.4. Nhiều bảng đích cần cơ chế công bố phù hợp

Normalized và audit có chung transaction ở broker nhưng hai consumer có thể ghi hai bảng tại hai thời điểm khác. Một reader warehouse không tự nhận một snapshot nhất quán nhiều bảng từ điều đó.

Nếu sản phẩm cần cùng cutoff, lưu metadata phạm vi, version/manifest hoặc dùng khả năng commit/công bố tương ứng. Cần kiểm chứng cả đường tiêu thụ, không chỉ producer transaction.
## 12. Kích thước transaction, thông lượng và độ trễ

### 12.1. Gom nhiều input làm giảm một số overhead

Một transaction có thể xử lý nhiều input nếu nền tảng và hợp đồng cho phép. Việc gom có thể giảm overhead điều phối/commit trên mỗi record, nhưng tăng lượng công việc nằm trong một lần thử.

Khi lỗi, phạm vi cần retry có thể lớn hơn. State local, bộ nhớ, request đang bay và thời gian giữ tài nguyên cũng cần được tính.

Không chọn batch chỉ từ throughput đọc. Theo dõi commit throughput, duration, tail latency, abort rate và thời gian phục hồi.

### 12.2. Dữ liệu chưa committed có thể tăng latency nhìn thấy

Consumer committed cần chờ đầu ra đạt trạng thái commit theo cơ chế nền tảng. Transaction mở lâu có thể làm dữ liệu trong phạm vi liên quan chưa sẵn sàng hoặc làm reader phải chờ theo implementation.

Không coi send acknowledgement của từng record là thời điểm người dùng downstream đã thấy kết quả. Độ trễ đầu cuối còn gồm commit, consumer lag, sink apply và công bố.

Nếu nền tảng có transaction timeout/giới hạn kích thước, cấu hình và batch phải phù hợp. Không kéo dài timeout để che mọi tác vụ chậm mà chưa hiểu tài nguyên, liveness và mục tiêu dữ liệu.

### 12.3. Không giữ transaction mở vì những phụ thuộc không cần thiết

Chờ một dịch vụ ngoài chậm, đợi thủ công hoặc gom input quá lâu trong transaction có thể tăng rủi ro vượt giới hạn và chiếm tài nguyên. Cần đặt đúng vị trí bắt đầu/kết thúc transaction theo ranh giới bảo vệ.

Nếu nghiệp vụ yêu cầu nhiều event nguồn xuất hiện cùng nhau, phải giữ đủ context/metadata và cơ chế ghép phù hợp. Chia transaction broker theo số record tùy ý không tự bảo toàn transaction nghiệp vụ nguồn.

Ngược lại, gom nhiều nghiệp vụ độc lập vào một broker transaction không làm chúng thành một giao dịch nghiệp vụ duy nhất. Cần phân biệt tính nguyên tử kỹ thuật với nghĩa domain.

### 12.4. Backpressure và retry budget vẫn cần thiết

Nếu downstream broker chậm hoặc commit lỗi, giới hạn input/in-flight và ngân sách retry giúp tránh giữ quá nhiều transaction/state chưa rõ. Phần dữ liệu bị hoãn phải còn trong retention/raw theo thiết kế.

Retry có backoff/jitter phù hợp với lỗi tạm thời; lỗi schema, quyền, identity conflict hoặc fencing cần hướng xử lý riêng. Transaction không làm lỗi dữ liệu tự biến mất sau nhiều lần thử.

## 13. Thiết kế theo mức khả năng công cụ

| Khả năng được xác minh | Có thể dựa vào ở phạm vi phù hợp | Phần còn cần thiết kế |
|---|---|---|
| Publish cơ bản | Gửi record theo bảo đảm API/cấu hình | Identity, durability, retry/dedup và tiến độ đầu vào |
| Idempotent producer | Chống một số retry lặp thuộc giao thức hỗ trợ | Duplicate nghiệp vụ, atomic nhiều output và sink ngoài |
| Transaction nhiều output | Quan hệ commit/abort của tập ghi được hỗ trợ | Input progress nếu chưa nằm cùng transaction, state và reader isolation |
| Transaction có input progress | Phối hợp consumed scope với output trong ranh giới được hỗ trợ | Nguồn lặp, transform/state và hiệu ứng ngoài broker |
| Engine/sink tích hợp rộng hơn | Bảo đảm được công bố cho đúng cấu hình tích hợp | Xác minh phạm vi thực, side effect ngoài hợp đồng và công bố sản phẩm |

Bảng là cách đặt câu hỏi, không phải lộ trình buộc phải chọn tính năng mạnh nhất. Có trường hợp output idempotent và replay có kiểm soát đáp ứng mục tiêu mà không cần một transaction nhiều topic.

Nếu cần hai output được consumer nhìn như một đơn vị nhưng broker không hỗ trợ atomicity tương ứng, có thể cân nhắc staging, manifest/completion record hoặc mô hình đọc kiểm chứng đủ tập. Phải thiết kế cả lỗi và trạng thái thiếu; một marker viết sau cùng không tự nguyên tử với các ghi trước đó.

Không tự mô phỏng transaction bằng một loạt write rồi xóa khi lỗi nếu không có bảo đảm và khả năng bù tương ứng. Consumer có thể đã thấy phần ghi trước khi thao tác bù xảy ra.

## 14. Hợp đồng dữ liệu và tiến hóa

### 14.1. Transaction chứa dữ liệu cần được kiểm tra

Schema đúng, event/entity identity, source version, routing key, timestamp và đơn vị amount vẫn cần được kiểm tra. Một transaction committed toàn bộ payload sai là một nhóm dữ liệu sai được commit nguyên tử.

Nếu cùng ID có nội dung khác, giữ conflict và phạm vi ảnh hưởng. Không dùng transaction mới để ghi đè nghĩa event cũ âm thầm.

### 14.2. Phân biệt version nguồn với version biến đổi

Source entity version diễn tả tiến trình thực thể. Rule/schema version diễn tả cách đọc hoặc biến đổi dữ liệu. Nâng code không tự tăng source version hoặc tạo một event nghiệp vụ mới.

Khi backfill bằng quy tắc mới, có thể cần output version mới và cách thay/công bố phạm vi kết quả. Giữ nguồn gốc event cũ để không nhầm rebuild với phát sinh nghiệp vụ mới.

### 14.3. Thay topic, key hoặc writer mapping

Thay partition/key có thể đổi miền thứ tự; đổi writer identity mapping có thể làm hai writer tranh quyền hoặc mất khả năng nhận diện writer cũ. Cần cutover gắn với ownership và dữ liệu đang bay.

Nếu chạy song song hai phiên bản, phải biết ai sở hữu output/tiến độ, event nào xuất hiện ở cả hai đường và cách chống hiệu ứng lặp. Group hoặc topic mới không tự tạo một vùng dữ liệu nghiệp vụ hoàn toàn mới.

### 14.4. State compatibility cần được xét riêng

Một phiên bản engine có state/checkpoint riêng. Thay producer hoặc bật một tính năng broker không tự chuyển đổi state đang có.

Dùng quy trình nâng cấp/reset được hỗ trợ và có cutoff đối soát. Không chỉnh serialization/transaction metadata nội bộ chỉ vì nhìn thấy một field giống counter trên dashboard.

## 15. Quan sát và runbook transaction

### 15.1. Các tín hiệu cần giữ

| Metric/evidence | Điều cần giải thích |
|---|---|
| Transaction started/committed/aborted | Lần thử đang kết thúc như thế nào? |
| Transaction duration và commit latency | Thời gian mở/commit có tiến gần giới hạn không? |
| Unknown outcome count/age | Bao nhiêu lần thử còn chưa rõ và đã kéo dài bao lâu? |
| Producer retry/error/fenced events | Có lỗi tạm thời, cấu hình hay ownership conflict không? |
| Input committed vector | Phạm vi nào thực sự được xác nhận theo giao thức? |
| Output committed scope | Consumer có thể nhận kết quả tới phạm vi nào? |
| Duplicate/conflict theo event/output identity | Transport đúng nhưng nghiệp vụ có lặp hoặc mâu thuẫn không? |
| Consumer lag và sink applied frontier | Nút thắt đã chuyển từ broker sang đích chưa? |
| Retention/headroom và state/in-flight | Đường phục hồi còn đủ và tài nguyên có được giới hạn không? |
| Config/rule/ownership changes | Điều gì đã đổi trước khi hành vi bất thường xuất hiện? |
| Metric sample age | Dữ kiện dùng để quyết định còn mới không? |

Không coi abort luôn là mất dữ liệu: nếu input chưa tiến và retry đúng, output có thể được tạo lại. Nhưng abort tăng bất thường cần tìm nguyên nhân và tác động lên latency/retention.

Không coi zero abort là bằng chứng đủ của tính đúng. Có thể ứng dụng đang phát duplicate bằng transaction mới hoặc reader/sink đang dùng semantics khác với dự kiến.

### 15.2. Không đặt mọi ID vào label metric

Event ID, transaction attempt và raw path chi tiết phù hợp với log/trace hoặc hệ thống điều tra có kiểm soát. Tạo metric label cho từng record có thể làm số chuỗi tăng rất lớn.

Log cần đủ identity/scope để điều tra, nhưng tránh in payload nhạy cảm hoặc cấu hình chứa thông tin xác thực. Nguồn sự thật của trạng thái transaction phải là cơ chế nền tảng tương ứng, không chỉ một dòng log “commit sent”.

### 15.3. Bước đầu khi transaction lỗi

Xác định writer logic, ownership, topic/group, lần thử và phiên bản cấu hình. Kiểm tra lỗi thuộc send, commit, abort, fencing hay reader/sink downstream.

Đọc metric/evidence đủ mới. Missing hoặc timeout quan sát không tự nghĩa transaction đã abort hay chưa có output.

Kiểm tra có nhiều writer active dùng chung identity hoặc hai bộ điều phối cùng quản lý một phạm vi. Nếu có fencing, giải quyết quyền sở hữu thay vì tăng retry để tranh lại.

### 15.4. Xác minh kết quả theo quy trình hỗ trợ

Nếu abort đã được xác nhận, phục hồi state local/input position đúng phạm vi rồi thử lại theo hợp đồng. Nếu commit được xác nhận, dùng tiến độ authoritative và không tạo lần publish mới chỉ vì callback cũ chưa tới.

Nếu kết quả chưa rõ, chạy cơ chế recovery của client/engine/nền tảng. Không tự reset offset hoặc tạo writer identity mới để bỏ qua phần chưa giải quyết.

Trong mọi nhánh, kiểm tra side effect ngoài broker có xảy ra không. Abort broker không làm những tác động đó tự quay lại trạng thái trước.

### 15.5. Đối soát trước khi kết thúc sự cố

Chọn cutoff đầu vào/output và kiểm tra event/output identity, trạng thái commit, source version cùng sink projection. Với bộ chuẩn: input next 14, mỗi topic có bốn output logic committed cần xử lý, current cuối ACTIVE 120000 sau khi consumer đã áp đủ.

Nếu có nhánh duplicate E3 ở input 14, phải phân biệt năm input transport với bốn event logic duy nhất và xác minh dedup theo yêu cầu sản phẩm.

Kiểm tra raw/retention, phần pending, mô hình downstream và phiên bản công bố. Lưu timeline, hành động và giới hạn còn lại thay vì chỉ kết luận “producer chạy lại được”.

## 16. Spark, dbt, lakehouse và DataOps

### 16.1. Spark và cơ chế của engine

Khi Spark hoặc engine khác quản lý nguồn, state và sink, cần hiểu checkpoint/commit protocol được hỗ trợ trong cấu hình thực tế. Không giả cứ dùng một producer có transaction trong task là mọi phần của job đã trở thành một transaction đầu cuối.

Task có thể retry hoặc chạy lại; state, source progress và side effect phải tương thích. Một transactional writer identity do engine quản lý cũng không nên bị ghi đè thủ công bằng một tên dùng chung cho mọi task.

Xác minh tính năng theo đúng connector/chế độ/phiên bản khi triển khai. Bài này không cung cấp cú pháp API hay cấu hình có thể coi là đã được chạy thử.

### 16.2. Lakehouse và ghi idempotent

Consumer nhận broker output committed rồi ghi lakehouse phải dùng engine/giao thức bảng/catalog tương thích. Nếu sink có transaction/operation identity, kiểm tra phạm vi, thời hạn bằng chứng và cách phục hồi sau timeout.

Broker transaction không tự tạo một transaction nhiều bảng đích. Nếu dữ liệu/audit/publication cần cùng phiên bản, thiết kế staging/manifest hoặc cơ chế được nền tảng hỗ trợ và kiểm chứng đường đọc.

Current state cần source version/delete-state phù hợp; event history cần event/output key và conflict handling. Không dùng timestamp ingest mới hơn làm lý do cho ảnh nguồn cũ ghi đè version mới.

### 16.3. dbt và dữ liệu đã landing

Mô hình dbt cần biết input là event duy nhất, current snapshot hay các record transport có thể lặp. Transaction committed không tự làm mọi payload thuộc các transaction khác nhau duy nhất theo nghiệp vụ.

Một mô hình incremental phải nhận correction/redrive hoặc bản output version mới ở phạm vi lịch sử, không chỉ record có business time lớn hơn lần chạy trước.

Tiến độ input của processor broker không thay điều kiện đầy đủ của các model. Cần nối cutoff/commit metadata với trạng thái biến đổi, kiểm tra và công bố.

### 16.4. DataOps quản lý hợp đồng và ownership

Lưu owner, phạm vi bảo đảm, writer/group identity mapping, version cấu hình và quy trình recovery. Đổi deployment hoặc scale-out cần giữ đúng quyền sở hữu writer logic.

Lineage nối output với input event/transport, transaction attempt theo evidence có thể thu thập và rule version. Nó giúp phân biệt retry transport, replay input, correction và rebuild.

Automation có thể thu thập dữ kiện và thực hiện thao tác trong phạm vi được phép. Không dùng một quy tắc lag cao để tự commit latest, xóa state transaction hoặc thay identity nhằm bỏ qua lỗi chưa rõ.

## 17. Tình huống nghiệm thu

Dùng nguồn và tài nguyên thử có phạm vi rõ. Các ca dưới đây là kế hoạch kiểm tra, không phải kết quả thực nghiệm đã có.

| Ca độc lập | Bằng chứng cần chứng minh |
|---|---|
| Retry send thuộc cùng giao thức hỗ trợ | Không tạo bản sao ngoài phạm vi idempotency được công bố |
| Publish mới cùng event ID | Duplicate nghiệp vụ được nhận diện ở nơi cần, không dựa mù vào producer |
| Hai event khác có payload giống | Không gộp chỉ vì nội dung giống |
| Gửi một phần hai output rồi abort | Reader committed không tạo hiệu ứng nghiệp vụ từ phần abort |
| Output và input progress cùng commit | Không có tiến độ đã commit mà thiếu output trong phạm vi giao thức |
| Commit timeout sau khi broker có thể đã commit | Recovery xác minh đúng, không tự coi abort rồi phát mới |
| Abort sau khi state local đã đổi | State/input position được phục hồi, không cộng lại sai khi retry |
| Writer cũ còn chạy sau takeover | Fencing/ownership hoạt động và writer cũ không tranh quyền vô hạn |
| Hai writer cấu hình chung identity sai | Phát hiện xung đột mapping, không coi là lỗi mạng tạm thời |
| Reader dùng isolation khác | Giới hạn bảo đảm được nhìn thấy và không công bố dữ liệu abort như cuối |
| Source DB commit nhưng relay chết | Outbox/đường phục hồi giữ được event theo thiết kế nguồn |
| Warehouse commit trước output checkpoint | Replay downstream không nhân hiệu ứng |
| Side effect ngoài broker rồi transaction abort | Không giả đã rollback; có identity/quy trình xử lý đúng phạm vi |
| Live cùng backfill/phiên bản mới | Event/output identity, ownership và công bố không bị trộn |

Với bộ chuẩn, sau T1, T2, T3a abort, T3b và T4 commit, kỳ vọng có bốn normalized output logic, bốn audit output logic, input next 14. Sau khi current consumer áp đủ, A ACTIVE v2 120000 và B CANCELLED v2, tổng ACTIVE 120000 VND.

Raw/attempt history có thể chứa nhiều lần thử; không yêu cầu số delivery đứng yên để gọi là idempotency đúng. Kiểm tra phải phân biệt số lần thử, record committed và event nghiệp vụ duy nhất.

Kiểm thử hữu hạn xác nhận cấu hình/tình huống đã thử. Nó không thay bảo đảm nền tảng hoặc chứng minh mọi lịch lỗi và đồng thời đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Ba phạm vi chống lặp

Giải thích khác nhau giữa idempotent producer, dedup theo event key và transaction. Nếu ứng dụng gọi publish mới hai lần với cùng event ID nhưng hai lần gửi được giao thức xem là công việc mới, producer idempotence có đủ gộp chúng không?

Một output record nên phân biệt normalized và audit thế nào để không gộp mất một loại output hợp lệ?

### Bài 2: Lịch abort trong bộ chuẩn

Sau T3a abort đã được xác nhận, committed input next là gì? Consumer committed có được áp N(E3)/A(E3) của lần đó không?

Sau T3b và T4 commit, có bao nhiêu event logic nguồn, bao nhiêu application record output committed, mỗi topic có bao nhiêu? Vì sao không đồng nhất số record ứng dụng đã chuẩn bị với số record vật lý trên log?

### Bài 3: Current state

Tính tổng ACTIVE sau khi áp đủ E1/E2, sau T3a abort, sau T3b committed và sau T4 committed. Kết quả cuối có bao nhiêu entity state, bao nhiêu đơn ACTIVE?

Group audit đủ bốn output có làm group dựng current tự đủ cutoff không?

### Bài 4: Commit chưa rõ

T3 gửi commit nhưng timeout. Có được dùng ngay nhánh “abort, input next vẫn 12” không? Cần khôi phục/xác minh những gì?

Nếu transaction thực tế đã commit, tự phát lại E3 trong một transaction mới mà chưa kiểm tra tiến độ có thể gây vấn đề gì?

### Bài 5: Input duplicate

Sau bộ chuẩn, có thêm input offset 14 mang E3 cùng nội dung. Processor phát hai output bằng một transaction mới và commit next 15.

Có bao nhiêu input transport và bao nhiêu event logic nguồn duy nhất trong nhánh mở rộng? Nếu không dedup nghiệp vụ, mỗi topic có thể có bao nhiêu record committed? Điều đó có tự chứng minh idempotent producer hỏng không?

### Bài 6: State và side effect

Processor đã cộng state local, gửi một lời gọi API ngoài rồi transaction broker abort. Có thể suy state local và API ngoài đã rollback không?

Cần thiết kế những ranh giới nào? Nếu database nguồn commit ở một nơi khác, broker transaction có tự bao phủ nguồn không?

### Bài 7: Writer và công bố

Hai instance active cùng dùng một writer identity vốn chỉ dành cho một writer logic; chúng liên tục bị fencing và tự khởi tạo lại để tranh quyền. Cần sửa vấn đề nào thay vì tăng retry?

Nếu normalized/audit cùng committed ở broker nhưng được hai consumer ghi hai bảng riêng, có đủ bảo đảm một báo cáo đọc hai bảng luôn thấy cùng cutoff không?

## 19. Gợi ý tự đối chiếu

**Bài 1:** Producer idempotence nhận diện retry trong phạm vi giao thức; event dedup nhận diện cùng sự kiện nghiệp vụ; transaction phối hợp trạng thái commit của tập thao tác được hỗ trợ. Publish mới cùng ID có thể vẫn tạo record mới, nên không mặc định được gộp. Output identity cần gồm event key cùng output kind và rule/version thích hợp; normalized và audit là hai đầu ra khác mục đích.

**Bài 2:** Sau T3a abort, next vẫn 12 trong mô hình. Reader committed không dùng output của lần abort làm hiệu ứng nghiệp vụ. Kết thúc có bốn event nguồn, tám application output committed, mỗi topic bốn. Mười record dữ liệu được chuẩn bị qua năm lần thử không phải số record vật lý chung cho mọi broker vì còn marker/metadata/replica và cơ chế lưu riêng.

**Bài 3:** Tổng lần lượt 300000, 300000 nếu chỉ nhìn dữ liệu committed của lần abort, 320000 sau E3 được commit/apply, rồi 120000 sau B hủy. Cuối có hai entity state, một đơn ACTIVE. Audit và current có tiến độ riêng; một group đủ không tự làm group kia áp hoặc công bố đủ.

**Bài 4:** Không được tự coi timeout là abort. Cần ownership/writer recovery, trạng thái transaction/progress authoritative và output/state theo cơ chế công cụ hỗ trợ. Nếu đã commit, tự publish mới có thể tạo duplicate nghiệp vụ hoặc output khác nội dung. Không chọn nhánh theo việc client chưa nhận ACK.

**Bài 5:** Có năm input transport, bốn event nguồn duy nhất. Nếu xử lý input lặp như mới, mỗi topic có thể có năm record committed. Đó có thể là các publish mới hợp lệ theo giao thức, không tự chứng minh producer retry idempotency hỏng. Nơi cần tính duy nhất nghiệp vụ phải dùng event/output identity và sink semantics tương ứng.

**Bài 6:** Không. Broker abort chỉ bảo vệ phạm vi transaction broker đã nêu. State local cần rollback/rebuild hoặc cơ chế engine phối hợp; API ngoài cần idempotency/intent workflow hoặc giao thức thực sự bao phủ nó. Database nguồn ở hệ khác cũng không tự nằm trong broker transaction; outbox/đường nguồn phải được thiết kế riêng.

**Bài 7:** Sửa mapping identity và orchestration/ownership để chỉ writer logic hợp lệ hoạt động theo giao thức. Không để hai instance giành quyền vô hạn. Hai bảng downstream cần commit/cutoff/manifest hoặc cơ chế công bố phù hợp nếu báo cáo yêu cầu cùng phiên bản; broker committed visibility không tự là một snapshot warehouse nhiều bảng.

## 20. Ghi nhớ

Idempotent producer, transaction và event dedup bảo vệ những đơn vị và ranh giới khác nhau. Chỉ dựa vào khả năng đã được công cụ hỗ trợ, với identity, ownership, isolation và recovery tương thích.

Phối hợp input progress với output trong transaction có thể giải quyết khoảng lỗi bên trong broker. Nguồn, state xử lý, warehouse/lakehouse và side effect ngoài broker vẫn cần hợp đồng cùng cơ chế riêng để toàn bộ sản phẩm chịu được retry, abort và restart đúng nghĩa.