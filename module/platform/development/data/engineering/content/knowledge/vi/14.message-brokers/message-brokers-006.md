# Thiết kế retention, compaction và khả năng phát lại

Một pipeline dữ liệu có thể xử lý đúng hôm nay nhưng không dựng lại được kết quả sau một lần triển khai lỗi. Nguyên nhân thường nằm ở hợp đồng lưu giữ: broker đã xóa dữ liệu đầu vào, bản ghi mới đã thay thế bản ghi cũ, hoặc dữ liệu còn nhưng phiên bản schema và trạng thái đích không còn phù hợp.

Trong kỹ thuật dữ liệu, retention là phần ngân sách phục hồi của hệ thống. Thiết kế cần trả lời rõ: **giữ điều gì, trong bao lâu, để khôi phục kết quả nào và bằng quy trình nào?** Bài này dùng Kafka để minh họa retention và compaction; phần cuối đối chiếu với RabbitMQ Streams để tránh áp dụng máy móc cấu hình giữa các broker.

Sau bài học, bạn có thể:

- Chọn giữa giữ lịch sử sự kiện, giữ trạng thái mới nhất và kết hợp hai dạng dữ liệu.
- Giải thích vai trò của khóa, tombstone và ranh giới partition trong compaction.
- Tính cửa sổ phục hồi, tốc độ bắt kịp và dung lượng lưu trữ sơ bộ.
- Thiết kế replay có kiểm soát đối với schema, checkpoint, chống trùng và tác động ở hệ thống đích.
- Xác định bằng chứng cần có trước khi công bố một lần phục hồi đã hoàn tất.

## 1. Bắt đầu từ câu hỏi phục hồi

Giả sử nền tảng phân tích nhận thay đổi danh mục sản phẩm. Dữ liệu đi vào broker, sau đó được xử lý để xây dựng bảng sản phẩm hiện hành và báo cáo lịch sử.

Nhóm vận hành đưa ra ba yêu cầu:

| Yêu cầu | Kết quả cần khôi phục | Dữ liệu tối thiểu cần giữ |
| --- | --- | --- |
| Dựng lại cache sản phẩm đang tồn tại | Trạng thái hiện hành | Giá trị đầy đủ mới nhất cho mỗi khóa và ngữ nghĩa xóa |
| Sửa phép tính doanh thu của tuần trước | Kết quả theo từng sự kiện | Tất cả sự kiện đầu vào cần cho phép tính, kể cả thứ tự hoặc phiên bản cần thiết |
| Giải thích giá sản phẩm tại một thời điểm cũ | Trạng thái trong quá khứ | Lịch sử đủ chi tiết hoặc snapshot lịch sử kèm phần thay đổi tương ứng |

Ba yêu cầu này không tương đương. Một tập dữ liệu chỉ đủ dựng trạng thái hiện hành có thể không đủ giải thích lịch sử.

Trước khi chọn số ngày retention, hãy viết hợp đồng ngắn cho từng luồng:

```text
Tên luồng: product.events
Ý nghĩa: lịch sử bất biến của các thay đổi được chấp nhận
Đơn vị phục hồi: toàn bộ sự kiện trong khoảng offset đã xác nhận
Nhu cầu: sửa pipeline và nạp lại dữ liệu trong vòng 7 ngày
Nguồn phục hồi cũ hơn: kho raw có manifest và kiểm tra tính đầy đủ
Đích khi replay: bảng staging có phiên bản, đối soát trước khi chuyển sử dụng
```

Đây là ví dụ học tập độc lập; số ngày và dữ liệu trong bài là giả định thiết kế, không phải cấu hình mặc định của broker.

## 2. Retention và compaction giữ hai loại thông tin khác nhau

**Retention theo thời gian hoặc dung lượng** giới hạn phần log được giữ. **Compaction theo khóa** loại bớt các giá trị đã bị giá trị sau thay thế. Cả hai đều làm log nhỏ đi, nhưng bảo toàn thông tin theo cách khác nhau.

| Cách tổ chức | Câu hỏi phù hợp | Điều dễ mất |
| --- | --- | --- |
| Lịch sử sự kiện, xóa khi hết cửa sổ | “Điều gì đã xảy ra trong cửa sổ này?” | Sự kiện nằm ngoài cửa sổ |
| Trạng thái theo khóa, compact | “Giá trị mới nhất của khóa này là gì?” | Các phiên bản trung gian |
| Compact kết hợp xóa theo tuổi/dung lượng | “Trạng thái gần đây còn trong phần log được giữ là gì?” | Cả phiên bản trung gian lẫn khóa quá cũ |
| Archive lịch sử có phiên bản | “Có thể dựng lại kết quả cũ từ đầu vào nào?” | Phụ thuộc chính sách archive, schema và độ đầy đủ |

Trong Kafka, `cleanup.policy=delete` áp dụng xóa segment theo retention; `compact` gom theo khóa. Có thể đặt cả hai. `retention.bytes` tính cho **mỗi partition**. Cơ chế segment và lịch dọn khiến retention không phải TTL chính xác cho từng record; giới hạn dung lượng có thể rút ngắn cửa sổ dù thời gian cấu hình còn dài. Khi kết hợp `compact,delete`, giá trị cuối của một khóa ít thay đổi vẫn có thể bị xóa cùng segment cũ. Xem [Kafka: cấu hình topic](https://kafka.apache.org/44/configuration/topic-configs/).

Vì vậy, không dùng một topic để ngầm hứa cả “giữ đủ lịch sử bảy ngày” và “chỉ cần trạng thái mới nhất” nếu chưa giải thích cách hai yêu cầu cùng được đáp ứng. Một cách thiết kế dễ kiểm chứng là tách hai sản phẩm dữ liệu:

```mermaid
flowchart LR
    S[Nguồn thay đổi] --> E[product.events: lịch sử trong cửa sổ]
    E --> R[Archive raw có manifest]
    E --> M[Bộ dựng trạng thái]
    M --> C[product.current: trạng thái theo khóa]
    E --> A[Pipeline phân tích lịch sử]
    C --> V[Cache hoặc bảng hiện hành]
    R --> B[Backfill vào bảng staging]
```

Việc tách luồng tạo thêm chi phí vận hành. Đổi lại, người dùng của mỗi luồng biết rõ dữ liệu nào đã bị rút gọn. Nếu bộ dựng trạng thái có lỗi, cần sửa và tái tạo luồng trạng thái từ nguồn lịch sử; không coi chính luồng trạng thái lỗi là bằng chứng đúng của nguồn.

## 3. Một ví dụ xuyên suốt: lịch sử và trạng thái sản phẩm

Xét một partition của `product.current`. Mọi bản ghi cho cùng một `product_id` được định tuyến nhất quán về partition này. Giá trị không rỗng là **ảnh đầy đủ của sản phẩm**, không phải phần chênh lệch.

| Offset | Key | Value | Ý nghĩa |
| --- | --- | --- | --- |
| 0 | P-01 | `{"version":1,"name":"Bút","price":10000}` | Tạo P-01 |
| 1 | P-02 | `{"version":1,"name":"Vở","price":20000}` | Tạo P-02 |
| 2 | P-01 | `{"version":2,"name":"Bút","price":12000}` | Thay giá P-01 |
| 3 | P-02 | Giá trị null ở cấp giao thức | Xóa P-02 |
| 4 | P-03 | `{"version":1,"name":"Thước","price":15000}` | Tạo P-03 |
| 5 | P-01 | `{"version":3,"name":"Bút xanh","price":12000}` | Đổi tên P-01 |

Đọc đủ dãy trên vào một map rỗng sẽ cho:

```json
{
  "P-01": {"version": 3, "name": "Bút xanh", "price": 12000},
  "P-03": {"version": 1, "name": "Thước", "price": 15000}
}
```

P-02 vắng mặt. P-01 không còn giá 10000 trong trạng thái hiện hành, nhưng sự kiện giá 10000 vẫn có ý nghĩa đối với lịch sử.

### 3.1 Những gì compaction có thể để lại

Trong Kafka, cleaner chạy nền, giữ giá trị cuối theo khóa trong từng partition; không xóa mọi phiên bản cũ ngay lập tức. Thứ tự các bản ghi còn lại được giữ và offset không đánh lại số. Log sau dọn có thể có khoảng trống offset. Bản ghi có key và value null là tombstone; sau thời gian thích hợp, bản thân tombstone cũng có thể bị dọn. Xem [Kafka: thiết kế log compaction](https://kafka.apache.org/44/design/design/).

Một kết quả minh họa sau khi các phiên bản thừa đã được dọn là:

```text
offset 3: P-02 -> tombstone
offset 4: P-03 -> version 1
offset 5: P-01 -> version 3
```

Khi tombstone đã đủ điều kiện và được dọn, có thể chỉ còn offset 4 và 5. Đây là hai trạng thái có thể dùng để giải thích, không phải cam kết rằng cleaner sẽ tạo chính xác một trong hai hình dạng vào một thời điểm đã định.

Từ ví dụ có thể suy ra:

- Đếm chênh lệch offset không phải lúc nào cũng bằng số record sẽ nhận được.
- Giá trị P-01 ở offset 5 đủ dựng sản phẩm hiện hành vì đó là ảnh đầy đủ.
- Không thể suy ra sản phẩm từng có giá 10000 từ hai bản ghi cuối.
- Việc không thấy P-02 trong một lần dựng mới chỉ có ý nghĩa khi quá trình quét và điểm hoàn tất đã được xác định.

### 3.2 Vì sao không compact luồng delta theo mã sản phẩm?

Giả sử một luồng khác chứa:

```text
key=P-01, delta=+10
key=P-01, delta=-3
key=P-01, delta=+2
```

Nếu tồn đầu kỳ bằng 0, tồn sau ba sự kiện là `0 + 10 - 3 + 2 = 9`. Nếu thiết kế chỉ giữ delta cuối theo P-01, người dựng lại sẽ tính ra 2.

Có hai hướng hợp lệ, tùy hợp đồng dữ liệu:

1. Giữ từng sự kiện delta với định danh sự kiện riêng trong nguồn lịch sử.
2. Tính trạng thái tích lũy và phát ra ảnh đầy đủ, chẳng hạn `{"stock":9,"version":3}`, trong luồng trạng thái riêng.

Đổi key thành `event_id` giúp các sự kiện khác nhau không thay nhau theo cùng mã sản phẩm. Nhưng nếu mỗi sự kiện có key riêng, kỳ vọng tiết kiệm dung lượng nhờ thay thế theo khóa cũng thay đổi. Cần chọn key theo ý nghĩa dữ liệu, không chỉ theo mục tiêu làm log nhỏ.

### 3.3 Khóa và partition là một phần của hợp đồng

Key của ví dụ là mã sản phẩm ổn định. Trường tên sản phẩm không thích hợp làm key vì tên có thể đổi. Nếu mã cũ phải đổi sang mã mới, cần định nghĩa đó là đổi danh tính, ánh xạ bí danh hay xóa khóa cũ rồi tạo khóa mới.

Compaction không tự hợp nhất hai khóa có cùng ý nghĩa kinh doanh. Nó cũng không giải quyết hai bản ghi của một thực thể bị gửi sang hai partition khác nhau. Khi thay số partition hoặc thuật toán định tuyến, phải xem xét việc chuyển trạng thái và đường đi của khóa cũ; không chỉ kiểm tra tổng throughput.

Version trong value có thể giúp sink phát hiện cập nhật đến muộn hoặc phiên bản lùi. Tuy nhiên, broker không tự chọn “version lớn nhất trong JSON” khi compact: ứng dụng phải bảo đảm thứ tự phát hợp lệ hoặc lọc bản ghi cũ trước khi xuất trạng thái chuẩn.

## 4. Tombstone và hai kiểu phục hồi dễ nhầm

Tombstone biểu đạt việc xóa khóa trong luồng trạng thái. Trong bài, “value null” nghĩa là không có value ở cấp giao thức. Nó khác chuỗi `"null"`, object `{"deleted":true}`, và object có một thuộc tính null. Các dạng JSON này chỉ trở thành lệnh xóa nếu consumer được lập trình theo hợp đồng tương ứng.

Với ví dụ P-02, hãy so sánh hai tình huống:

| Điểm xuất phát | Dữ liệu đọc lại | Kết quả có thể xảy ra |
| --- | --- | --- |
| Map rỗng, quét hợp lệ toàn bộ trạng thái còn lại | P-01 và P-03 | P-02 không được tạo |
| Map cũ đang có P-02, tiếp tục sau khi bỏ lỡ dấu xóa | Chỉ P-01 và P-03 | P-02 cũ có thể tồn tại sai |
| Snapshot cũ có P-02, đọc tail không còn tombstone cần thiết | Không thấy lệnh xóa P-02 | Snapshot không được sửa đầy đủ |

**Vắng mặt trong một log rút gọn không tự phát ra thao tác xóa cho một bảng đích cũ.** Đây là lý do runbook phải nêu rõ “dựng lại từ rỗng” hay “tiếp tục trạng thái đang có”.

Thời hạn tombstone cần xét cả thời gian consumer ngừng hoạt động lẫn thời gian quét phục hồi. Tài liệu Kafka yêu cầu consumer quét từ đầu tiến tới head trong giới hạn `delete.retention.ms` để bảo đảm thấy dấu xóa trong quá trình cleaner hoạt động. Không dùng con số cấu hình này để bỏ qua việc đo thời gian bootstrap. Xem [Kafka: tombstone và phục hồi trạng thái](https://kafka.apache.org/44/design/design/).

Ví dụ, nhóm dự kiến consumer có thể dừng 18 giờ và sau đó mất 10 giờ để hoàn tất phục hồi. Một chính sách tombstone 24 giờ không tạo đủ dư địa cho kịch bản tổng 28 giờ này. Cần chọn khoảng đệm dựa trên phép đo và xác định phương án khi đã vượt giới hạn.

Các phương án phục hồi khi không còn chắc đã thấy đầy đủ lệnh xóa gồm:

- Dựng bảng staging rỗng từ một nguồn đủ điều kiện khôi phục, rồi thay bảng sau đối soát.
- Nạp snapshot đáng tin cậy tại frontier xác định và phát lại phần thay đổi đầy đủ phía sau.
- Đối soát toàn bộ tập khóa với nguồn thẩm quyền nếu nguồn đó hỗ trợ một ảnh nhất quán.

Không “chữa” một bảng cũ bằng cách xóa mọi khóa chưa xuất hiện trong vài phút đầu quét. Quá trình quét chưa hoàn thành, partition chậm hoặc lỗi mạng đều có thể khiến khóa hợp lệ chưa xuất hiện.

## 5. Phát lại cần nhiều hơn việc broker còn giữ byte

Một lần replay có thể đọc hết log mà vẫn tạo kết quả sai. Hãy mô tả replay như một lần chạy có đầu vào, phiên bản biến đổi, trạng thái khởi đầu và vùng kết quả rõ ràng.

| Thành phần | Câu hỏi cần trả lời | Rủi ro khi thiếu |
| --- | --- | --- |
| Phạm vi đầu vào | Topic, partition, offset bắt đầu và kết thúc nào? | Không biết đã đọc đủ hay chưa |
| Hợp đồng dữ liệu | Schema và quy tắc diễn giải của từng phiên bản còn truy cập được không? | Đọc được byte nhưng hiểu sai trường |
| Phiên bản xử lý | Dùng logic cũ để tái hiện, hay logic mới để sửa kết quả? | Không giải thích được chênh lệch |
| Trạng thái khởi đầu | Rỗng, snapshot hay checkpoint nào? | Cộng lại dữ liệu vào trạng thái cũ |
| Đích ghi | Bảng, namespace và phiên bản kết quả nào? | Trộn kết quả cũ và mới |
| Tác động phụ | Có gửi thông báo, gọi API hay cập nhật tồn kho thật không? | Lặp hành động bên ngoài |
| Điều kiện hoàn tất | Đối soát bằng tập khóa, tổng kiểm tra và frontier nào? | Nhầm “job chạy xong” với “dữ liệu đã đúng” |

### 5.1 Hai mục tiêu replay khác nhau

**Tái hiện** dùng logic và dữ liệu đã biết để giải thích kết quả cũ. **Tính lại** dùng logic sửa lỗi để tạo kết quả thay thế. Hai lần chạy có thể nhận cùng đầu vào nhưng cố ý cho kết quả khác nhau.

Ví dụ, pipeline cũ làm tròn giá trước khi tổng hợp; pipeline sửa lỗi làm tròn sau tổng hợp. Manifest cần ghi phiên bản phép biến đổi. Nếu không, nhóm kiểm tra sẽ không biết chênh lệch là lỗi đọc thiếu dữ liệu hay thay đổi nghiệp vụ có chủ ý.

Không nên chỉ lưu tên image `latest` hoặc một tên job có thể trỏ sang mã mới. Lưu định danh bất biến của artifact, mapping và cấu hình ảnh hưởng đến kết quả.

### 5.2 Offset không phải định danh nghiệp vụ

Bộ ba `topic / partition / offset` định vị một bản ghi trong nguồn cụ thể. Nó hữu ích để theo dõi tiến độ, nhưng cùng một sự kiện nghiệp vụ được xuất lại sang topic khác có thể có offset mới.

Ví dụ:

```json
{
  "event_id": "evt-P01-0003",
  "product_id": "P-01",
  "entity_version": 3,
  "schema_version": 2,
  "occurred_at": "2026-11-10T09:00:00Z",
  "payload": {"name": "Bút xanh", "price": 12000}
}
```

- `event_id` nhận diện lần thay đổi nghiệp vụ nếu được nguồn quản lý ổn định.
- `entity_version` mô tả thứ tự phiên bản của thực thể theo hợp đồng của nguồn.
- `schema_version` giúp chọn cách giải mã và diễn giải.
- Offset vẫn được lưu riêng trong metadata thu thập để truy vết bản ghi nguồn.

Các trường này giải quyết những việc khác nhau. Không tạo một `event_id` ngẫu nhiên mới ở mỗi lần replay rồi kỳ vọng hệ thống nhận ra bản sao cũ.

### 5.3 Chống trùng phải phù hợp với loại phép ghi

Với một bảng hiện hành, upsert ảnh đầy đủ theo khóa và phiên bản thường dễ kiểm soát hơn lệnh “tăng thêm”. Với bảng sự kiện, có thể dùng ràng buộc duy nhất theo `event_id` và quy tắc xử lý xung đột. Với bảng tổng hợp, có thể dựng lại một partition đích hoặc một phiên bản bảng thay vì cộng tiếp vào tổng hiện có.

Giả sử broker giữ sự kiện bảy ngày nhưng ledger chống trùng ở sink chỉ giữ một ngày. Phát lại sự kiện của ba ngày trước vào cùng sink có thể khiến chúng được áp dụng lần nữa. Nếu chọn cách chống trùng bằng ledger, thời hạn của ledger phải bao phủ khoảng thời gian các bản sao còn có thể được đưa trở lại, kể cả replay từ archive và đợt chạy lại thất bại. Một replay lịch sử rất dài có thể cần ledger riêng hoặc đích dựng lại riêng.

Compaction không thay thế cơ chế này. Việc rút gọn log về trạng thái theo khóa không bảo đảm rằng một consumer trước đó chưa nhận và áp dụng nhiều bản ghi.

Đối với tác động phụ, một phương án thực tế là pipeline replay chỉ ghi dữ liệu và nhật ký dự kiến hành động vào vùng riêng. Chỉ khâu đã được thiết kế để phát hành kết quả mới được phép tạo hành động bên ngoài. “Replay gửi email lần nữa để dễ kiểm tra” là sai hợp đồng đối với người nhận.

### 5.4 Checkpoint cần khớp với trạng thái đích

Xét hai lỗi:

1. Sink đã ghi sự kiện E nhưng consumer chưa lưu tiến độ: khi chạy lại, E có thể được đọc lại.
2. Consumer đã lưu tiến độ qua E nhưng sink chưa ghi thành công: chạy lại từ tiến độ đó có thể bỏ sót E.

Do đó, phải gắn tiến độ với chiến lược ghi: giao dịch khi có hỗ trợ phù hợp, ghi idempotent, hoặc một giao thức staging và xác nhận rõ ràng. Không hứa “đúng một lần” chỉ vì consumer có checkpoint.

Snapshot trạng thái cũng phải có frontier của từng partition. Trong bài, frontier là **offset kế tiếp cần đọc**, không phải offset cuối đã áp dụng:

```json
{
  "snapshot_id": "product-state-2026-11-10T10:00Z",
  "state_artifact": "product-state-v17",
  "next_offsets": {
    "product.current/0": 6,
    "product.current/1": 42
  },
  "transform_version": "product-materializer-v3"
}
```

Với partition 0 của ví dụ, snapshot đã phản ánh đầy đủ offset 0 đến 5 thì tail bắt đầu từ 6. Snapshot và frontier phải được tạo bằng một quy trình nhất quán; ghi lại một giờ đồng hồ chung không chứng minh snapshot đã chứa chính xác mọi record trước giờ đó.

Nếu tail cần thiết đã bị xóa hoặc rút gọn theo cách không còn đủ để sửa snapshot, cặp snapshot và log không còn là nguồn phục hồi hợp lệ.

## 6. Thiết kế cửa sổ phục hồi và khả năng bắt kịp

### 6.1 Từ thời gian gián đoạn đến thời hạn cần giữ

Một mô hình đơn giản cho luồng lịch sử là:

```text
W_required =
    T_unavailable
  + T_detect_and_decide
  + T_repair
  + T_catch_up
  + T_margin
```

Trong đó:

- `T_unavailable`: thời gian dữ liệu không được xử lý trước khi hệ thống có thể can thiệp.
- `T_detect_and_decide`: thời gian phát hiện, xác định phạm vi và chọn cách phục hồi.
- `T_repair`: thời gian chuẩn bị môi trường, sửa job hoặc phục hồi hạ tầng.
- `T_catch_up`: thời gian xử lý backlog trong khi dữ liệu mới vẫn đến.
- `T_margin`: phần đệm cho biến động và sai số.

Các khoảng phải được định nghĩa không chồng lấn. Nếu số “thời gian gián đoạn tối đa” đã bao gồm phát hiện và sửa chữa, không cộng các khoảng đó lần thứ hai.

Giả sử nguồn không được xử lý trong 24 giờ, sau đó mất thêm 2 giờ phát hiện và 6 giờ sửa chữa. Nếu nguồn tiếp tục phát trong cả ba khoảng, backlog lúc bắt đầu xử lý tương ứng **32 giờ** dữ liệu. Với tốc độ ở ví dụ tiếp theo, thời gian bắt kịp là 21 giờ 20 phút. Thêm 12 giờ đệm, tổng ngân sách là **65 giờ 20 phút**. Retention ba ngày tạo thêm 6 giờ 40 phút ngoài ngân sách này; vẫn cần đo cửa sổ thực tế và kiểm tra giới hạn dung lượng.

Mô hình trên là tiêu chí lập ngân sách có chủ ý thận trọng. Trong vận hành, mỗi phần backlog chỉ cần được đọc trước khi bản thân nó rời cửa sổ; nên theo dõi tuổi của bản ghi cần đọc kế tiếp và tốc độ tiến lên của consumer để ra quyết định chính xác hơn.

### 6.2 Tốc độ phục hồi phải lớn hơn tốc độ phát sinh

Ký hiệu:

- `λ`: tốc độ dữ liệu mới đến.
- `μ`: tốc độ xử lý thực tế khi phục hồi, cùng đơn vị với `λ`.
- `B`: backlog tại thời điểm bắt đầu phục hồi.

Nếu cả hai tốc độ gần như ổn định và `μ > λ`:

```text
T_catch_up ≈ B / (μ - λ)
```

Nếu `μ <= λ`, consumer không thể bắt kịp trong mô hình này. Tăng retention chỉ kéo dài thời gian trước khi mất nguồn; cần nâng năng lực xử lý, giảm tải hoặc thay đổi cách phục hồi.

Ví dụ, luồng đến với 10 MiB/s. Sau tổng cộng 32 giờ không xử lý, gồm 24 giờ ban đầu, 2 giờ phát hiện và 6 giờ sửa chữa:

```text
B = 10 × 32 × 3600 = 1152000 MiB
μ = 25 MiB/s
μ - λ = 15 MiB/s
T_catch_up = 1152000 / 15 = 76800 giây
           = 21 giờ 20 phút

W_required = 24 giờ + 2 giờ + 6 giờ + 21 giờ 20 phút + 12 giờ
           = 65 giờ 20 phút
```

Đo `μ` với cả ghi sink, kiểm tra chất lượng, giải mã và checkpoint. Một benchmark chỉ đọc broker vào bộ nhớ không đại diện cho tốc độ phục hồi của pipeline.

Công thức tổng có thể che khuất partition nóng. Một partition chỉ xử lý được 1,8 MiB/s trong khi nhận 2 MiB/s sẽ tiếp tục tụt lại, dù các partition khác rảnh. Phải kiểm tra giới hạn này theo partition và theo công đoạn nghẽn.

## 7. Ước tính dung lượng bằng dữ liệu có đơn vị rõ ràng

Giả sử luồng lịch sử có:

| Tham số | Giá trị giả định |
| --- | --- |
| Tốc độ byte lưu của dữ liệu mới, sau nén, một bản sao | 10 MiB/s cho toàn topic |
| Số partition | 8 |
| Partition nóng nhất | 2 MiB/s |
| Cửa sổ thiết kế | 7 ngày |
| Replication factor | 3 |
| Dung lượng trống vận hành dự kiến | 30% tổng dung lượng cấp |

Dùng `1 MiB = 2^20 byte`, `1 TiB = 2^40 byte`, và một ngày bằng 86400 giây.

### 7.1 Phần dữ liệu chính

```text
T = 7 × 86400 = 604800 giây

D_logical = 10 MiB/s × T
          = 6048000 MiB
          ≈ 5,77 TiB

D_replicated = 5,77 × 3
             ≈ 17,30 TiB

D_provisioned = D_replicated / (1 - 0,30)
              ≈ 24,72 TiB
```

Chia cho 0,70 để dành **30% dung lượng cấp còn trống**. Nhân 1,30 chỉ thêm 30% so với lượng dữ liệu, tương ứng khoảng 23,1% dung lượng cấp còn trống; đó là hai giả định khác nhau.

Con số 24,72 TiB là ước tính từ tốc độ đã cho, chưa phải cam kết dung lượng cần mua. Cần thêm hoặc đo riêng index, metadata, file tạm, sự biến động nén, phân bố replica, việc phục hồi replica và lưu lượng dọn log. Không cộng replication lần nữa nếu chỉ số đầu vào đã đo tổng byte của mọi replica.

Với topic compact, không lấy “số khóa × kích thước value cuối” làm toàn bộ dung lượng. Cần xét phần lịch sử chưa dọn, khóa mới, thay đổi lớn, tombstone và không gian tạm cho quá trình viết lại. Tỷ lệ tiết kiệm phải được quan sát trên phân bố khóa và tải thật.

### 7.2 Kiểm tra partition nóng và giới hạn dung lượng

Partition nóng nhất cần khoảng:

```text
D_hot = 2 MiB/s × 604800 giây
      = 1209600 MiB
      ≈ 1,15 TiB cho một bản sao
```

Nếu vô tình đặt giới hạn 128 GiB cho mỗi partition, cửa sổ theo byte tại partition này xấp xỉ:

```text
W_size ≈ 128 × 1024 MiB / 2 MiB/s
       = 65536 giây
       ≈ 18,2 giờ
```

Đây là phép ước lượng theo tốc độ đều, chưa mô phỏng segment. Nó cho thấy một giới hạn dung lượng nhỏ có thể làm hỏng mục tiêu bảy ngày.

Các giá trị thuộc Kafka dưới đây chỉ minh họa quyết định, cần đối chiếu phiên bản đang chạy:

```properties
# Luồng sự kiện: giữ lịch sử theo tuổi.
cleanup.policy=delete
retention.ms=604800000

# 128 GiB/partition KHÔNG phù hợp với tải nóng của ví dụ:
# retention.bytes=137438953472
```

Với luồng trạng thái, điểm xuất phát là `cleanup.policy=compact`. Các tham số `delete.retention.ms`, `min.compaction.lag.ms`, `max.compaction.lag.ms` cần được thiết kế riêng. Min lag giới hạn việc compact quá sớm; max lag giới hạn thời gian chưa đủ điều kiện compact, không cam kết cleaner hoàn tất đúng hạn. Xem [Kafka: cấu hình cleanup và compaction](https://kafka.apache.org/44/configuration/topic-configs/).

Các phép tính phải gắn với mô hình lưu trữ. Nếu dùng tiered storage, việc bản sao local không còn segment không đủ kết luận dữ liệu không đọc lại được; phải xét chính sách tổng, phần remote và khả năng truy cập thực tế. Cửa sổ phục hồi cần được đo bằng một lần đọc thử từ nguồn đã chọn. Xem [Kafka: lưu trữ phân tầng](https://kafka.apache.org/44/operations/tiered-storage/).

## 8. Offset, dữ liệu và trạng thái chống trùng có thời hạn riêng

Ba loại thời hạn thường bị gom thành một:

| Loại | Chứa gì? | Hết hạn gây hậu quả gì? |
| --- | --- | --- |
| Dữ liệu sự kiện | Record đầu vào | Không thể đọc lại phần đã mất từ nguồn đó |
| Metadata tiến độ | Offset đã commit của consumer group | Có thể không còn biết điểm tiếp tục |
| Trạng thái ứng dụng | Snapshot, checkpoint, ledger chống trùng | Không còn trạng thái khởi đầu hoặc khả năng nhận diện bản sao |

Kafka có chính sách riêng cho committed offset. Điều kiện hết hạn khác nhau giữa consumer dùng subscription và consumer tự gán partition; không thể suy từ retention của topic nghiệp vụ. Xem [Kafka: offsets.retention.minutes](https://kafka.apache.org/44/configuration/broker-configs/).

Offset còn tồn tại cũng không giữ hộ dữ liệu nghiệp vụ. Một group có thể nhớ offset 500 trong khi nguồn chỉ còn dữ liệu từ offset 900.

### 8.1 Khi điểm cần đọc đã nằm ngoài log

Với mỗi partition, gọi:

- `S`: vị trí bắt đầu hiện còn đọc được từ nguồn.
- `C`: offset kế tiếp mà kế hoạch phục hồi cần đọc.
- `E`: mốc kết thúc độc quyền của phạm vi phục hồi đã chọn.

Nếu `C < S`, nguồn hiện tại thiếu một phần phạm vi cần thiết. Cần chọn archive, một snapshot phù hợp hoặc một lần dựng mới có phạm vi được chấp thuận. Không tự đổi `C` thành `E` rồi báo phục hồi đầy đủ.

Trong Kafka, `auto.offset.reset` được dùng khi chưa có offset hợp lệ hoặc offset đã nằm ngoài phạm vi. `earliest` chọn đầu hiện còn, `latest` chọn cuối, còn `none` báo lỗi để ứng dụng xử lý. Offset đã commit hợp lệ không bị reset về đầu mỗi lần khởi động. Xem [Kafka: auto.offset.reset](https://kafka.apache.org/44/configuration/consumer-configs/).

Đối với pipeline cần chứng minh tính đầy đủ, dừng có cảnh báo khi mất phạm vi thường dễ kiểm soát hơn tự nhảy sang cuối. Chính sách cụ thể phụ thuộc mức chấp nhận mất dữ liệu, nhưng phải được ghi thành quyết định có chủ sở hữu.

Cũng không nhầm hai trường hợp:

- Offset cũ nằm trước điểm bắt đầu log: có thể mất nguồn cần phục hồi.
- Một số offset bên trong log compact không còn record: có thể là kết quả rút gọn đúng theo hợp đồng.

### 8.2 Chốt một frontier hữu hạn để xác nhận hoàn tất

Luồng đang chạy không có một “cuối cùng” cố định. Khi bắt đầu một đợt replay, ghi lại mốc kết thúc cho từng partition để tạo phạm vi hữu hạn, chẳng hạn `[C_p, E_p)`.

Replay có thể tiếp tục theo dữ liệu mới, nhưng việc xác nhận đợt phục hồi phải gắn với frontier đã chốt. Với luồng giao dịch, lựa chọn mốc đọc phải phù hợp với isolation và các record thực sự được phép đọc; không dùng một con số cuối log rồi bỏ qua giao dịch chưa hoàn tất.

Nếu pipeline có phép nối hoặc tổng hợp xuyên partition, frontier của đầu vào chưa tự bảo đảm đầu ra đã hoàn tất. Còn phải xét watermark, dữ liệu đến muộn và các tác vụ ghi đang chờ. Phạm vi sự kiện theo thời gian và phạm vi offset phải được giải thích riêng.

## 9. Archive và snapshot bổ sung cho broker như thế nào?

Một kiến trúc lakehouse có thể dùng broker cho phát lại trong thời gian ngắn và kho raw cho khôi phục dài hơn. Archive chỉ có ích khi người vận hành tìm và đọc lại được đúng phạm vi.

Một manifest tối thiểu nên lưu:

```yaml
archive_batch: product-events-2026-11-10-10
source_topic: product.events
source_identity: cluster-a-topic-generation-1
ranges:
  - partition: 0
    start_offset_inclusive: 1000
    end_offset_exclusive: 1800
record_count_visible: 800
schema_bundle: product-schema-bundle-v2
reader_isolation: read_committed
data_artifact: raw-product-events-batch-20261110-10
checksum: "<giá trị được tính khi tạo artifact>"
transform_version: raw-copy-v1
```

Các tên artifact là ký hiệu minh họa, không phải tài nguyên đã tồn tại. Số 800 chỉ mô tả batch ví dụ đã kiểm đếm; không suy ra mọi khoảng chênh 800 offset đều chứa 800 record nghiệp vụ.

Nguồn có thể có record điều khiển hoặc phần không hiển thị theo isolation. Vì vậy, kiểm tra đầy đủ không chỉ là đếm liên tục mọi số offset. Cần đối chiếu frontier, số record thực sự nhìn thấy, checksum, lỗi giải mã và quy tắc lọc của chính bộ thu thập.

Quy trình bàn giao dữ liệu cho archive:

1. Ghi dữ liệu vào artifact chưa công bố.
2. Hoàn tất file, tính kiểm tra và xác nhận schema còn sử dụng được.
3. Công bố manifest chỉ tới các artifact hoàn chỉnh.
4. Đọc thử và đối chiếu phạm vi trước khi coi batch là nguồn phục hồi.
5. Theo dõi khoảng cách giữa frontier archive đã xác nhận và dữ liệu cũ nhất broker còn giữ.

Đừng để job copy báo “đã gửi” trở thành điều kiện duy nhất để giảm retention. Nếu archive còn thiếu một partition, broker xóa phần đó sẽ tạo khoảng hở không thể bù bằng các partition còn đủ.

**Snapshot phục vụ trạng thái; archive sự kiện phục vụ lịch sử.** Snapshot ở 10:00 không giải thích mọi thay đổi lúc 09:00. Log trạng thái đã compact cũng không phải archive cho truy vấn “giá trị tại bất kỳ thời điểm nào”. Nếu cần lịch sử thay đổi, phải thiết kế nó ngay từ nguồn hoặc duy trì các phiên bản dữ liệu thích hợp trong kho.

Khi archive được đưa vào lakehouse, ghi nhận lineage từ batch raw đến phiên bản bảng kết quả. Một lần replay nên có `run_id`, manifest đầu vào, mã biến đổi, bộ schema và định danh snapshot đích để người khác tái hiện phép đối soát.

## 10. Vận hành retention như một cam kết có thể đo

### 10.1 Đo cửa sổ thực tế, không chỉ đọc cấu hình

Các tín hiệu hữu ích gồm:

| Tín hiệu | Ý nghĩa vận hành |
| --- | --- |
| Tuổi của record kế tiếp cần xử lý | Consumer đang cách phần dữ liệu mới bao lâu |
| Điểm đầu còn đọc được và frontier cần phục hồi | Phạm vi nguồn còn đáp ứng yêu cầu hay không |
| Tốc độ vào và tốc độ xử lý theo partition | Partition nào có thể hoặc không thể bắt kịp |
| Dung lượng và phân bố replica theo broker | Node nào có thể hết chỗ trước tổng cluster |
| Khối lượng chưa được dọn, thời gian dọn và I/O | Compaction có theo kịp thay đổi hay không |
| Frontier archive đã xác nhận | Mức độ an toàn khi dữ liệu broker rời cửa sổ |
| Thời gian bootstrap quan sát được | Giả định về phục hồi và tombstone có còn đúng |
| Lỗi schema, record bị cách ly và lỗi sink | Dữ liệu còn nhưng pipeline không thể dùng đủ |

Consumer lag theo số offset chỉ là một góc nhìn. Cùng một triệu offset có thể là vài phút hoặc nhiều giờ; trên log compact nó cũng không trực tiếp cho biết bao nhiêu record còn tồn tại.

Một cảnh báo tốt gắn với thời gian can thiệp. Nếu tuổi record cần đọc đã gần cửa sổ quan sát được và tốc độ bắt kịp thấp, cảnh báo cần kích hoạt trước khi phạm vi bắt buộc biến mất. Không đợi lỗi offset ngoài phạm vi mới xem xét archive.

### 10.2 Thay retention là thay khả năng phục hồi

Trước khi giảm cửa sổ hoặc thêm giới hạn byte:

1. Xác định consumer, snapshot và kế hoạch replay còn cần phần dữ liệu sắp mất.
2. Kiểm tra archive bằng manifest và lần đọc thật.
3. Tính tác động trên partition nóng và dung lượng từng broker.
4. Ghi lại cấu hình, lý do, phạm vi ảnh hưởng và tiêu chí theo dõi.
5. Theo dõi sau thay đổi để xác nhận giả định về cửa sổ và tải dọn.

Đổi cấu hình về giá trị cũ không tự tạo lại các record đã bị xóa. Phương án quay lui phải chỉ ra nguồn dữ liệu phục hồi, không chỉ là một lệnh sửa cấu hình.

### 10.3 Một buổi diễn tập phục hồi cần chứng minh điều gì?

Chọn một frontier nhỏ nhưng có đủ tình huống: nhiều lần cập nhật cùng khóa, một lần xóa, sự kiện trùng, phiên bản schema cũ và một partition chậm.

Một runbook thực hành:

1. Chốt phạm vi nguồn và mục tiêu: trạng thái hiện hành hay kết quả lịch sử.
2. Ghi nhận artifact, schema, logic và trạng thái khởi đầu.
3. Dựng sink staging rỗng hoặc nạp snapshot đã kiểm chứng.
4. Chạy replay với kiểm soát tác động phụ và tốc độ.
5. Gây dừng sau khi sink đã ghi nhưng trước khi tiến độ được xác nhận để thử khả năng chạy lại.
6. Đối soát số bản ghi theo ngữ nghĩa, tập khóa, tổng tiền hoặc số lượng, phiên bản và khóa đã xóa.
7. Đo thời gian toàn bộ, tải broker, tải sink và tốc độ bắt kịp partition xấu nhất.
8. Lưu biên bản kết quả; chỉ chuyển sử dụng phiên bản đích sau khi các điều kiện hoàn tất đạt yêu cầu.

Điều kiện đạt của ví dụ sản phẩm là P-01 có version 3, P-03 có version 1, P-02 không tồn tại, và chạy lại không tạo thêm tác động ngoài dự kiến. Chỉ kiểm tra tổng số sản phẩm bằng 2 là chưa đủ: một tập gồm P-01 và P-02 cũng có cùng số lượng nhưng sai dữ liệu.

## 11. Đối chiếu ngắn với RabbitMQ Streams

RabbitMQ Streams cung cấp log với cách đọc không phá hủy, cho phép đọc lại dữ liệu còn được giữ. Retention dùng tuổi và/hoặc dung lượng, đánh giá theo segment; không đồng nhất với TTL của từng thông điệp trong queue. Các queue thông thường có ngữ nghĩa tiêu thụ và xóa sau xác nhận khác với stream. Xem [RabbitMQ: Streams và data retention](https://www.rabbitmq.com/docs/streams).

Bài học thiết kế có thể dùng chung là phải kiểm tra cửa sổ nguồn, tốc độ bắt kịp, tiến độ và sink. Các tên cấu hình compaction của Kafka không phải giao diện chung của mọi broker. Trước khi chọn công nghệ, hãy xác nhận broker và loại tài nguyên đang dùng có cung cấp đúng dạng lịch sử hoặc trạng thái mà bài toán cần.

## 12. Bài tập

Làm bài trước khi xem phần gợi ý đáp án. Những câu hỏi sau chỉ dùng dữ kiện đã nêu trong bài.

### Bài 1 — Chọn dạng lưu giữ

Một nhóm có ba yêu cầu:

a. Dựng cache chỉ chứa sản phẩm đang tồn tại.

b. Tính lại toàn bộ biến động tồn kho từ các delta trong 14 ngày.

c. Giải thích giá sản phẩm vào đầu mỗi tháng trong hai năm.

Chọn loại dữ liệu cần giữ cho từng yêu cầu. Nêu ít nhất một điều kiện khiến log compact không đáp ứng yêu cầu đó.

### Bài 2 — Đọc log sản phẩm

Dùng dãy offset 0–5 ở mục 3.

a. Trạng thái cuối chứa những khóa và version nào?

b. Nếu một bản sao trạng thái cũ vẫn có P-02 nhưng không nhận được offset 3, chỉ nhận offset 4 và 5, có được coi là phục hồi đúng không?

c. Tại sao log chỉ còn offset 4 và 5 không đủ trả lời giá P-01 ở thời điểm ngay sau offset 0?

### Bài 3 — Cửa sổ và tốc độ bắt kịp

Luồng nhận 10 MiB/s. Consumer không xử lý trong 24 giờ ban đầu, rồi mất thêm 2 giờ phát hiện và 6 giờ sửa chữa. Nguồn phát liên tục trong cả 32 giờ này. Sau đó consumer xử lý thực tế 25 MiB/s trong khi nguồn tiếp tục phát cùng tốc độ.

a. Tính backlog và thời gian bắt kịp.

b. Tính ngân sách retention với 12 giờ đệm, sử dụng các khoảng không chồng lấn đã cho.

c. Nếu một partition nhận 2 MiB/s nhưng chỉ xử lý được 1,8 MiB/s, kết luận gì về khả năng bắt kịp?

### Bài 4 — Giới hạn byte có phá mục tiêu không?

Một partition nhận đều 2 MiB/s, topic đặt thời hạn bảy ngày và giới hạn 128 GiB cho mỗi partition.

a. Ước lượng số giờ dữ liệu tương ứng với giới hạn byte.

b. Lượng dữ liệu một bản sao của partition trong bảy ngày là bao nhiêu TiB?

c. Vì sao tăng thời hạn lên 14 ngày mà giữ nguyên giới hạn byte chưa giải quyết vấn đề?

### Bài 5 — Snapshot và điểm tiếp tục

Snapshot S đã áp dụng đầy đủ offset 0 đến 5 của partition 0, trong đó có tombstone xóa P-02.

a. Offset kế tiếp cần đọc là bao nhiêu?

b. Một snapshot khác chụp trước offset 3 vẫn chứa P-02. Tail cần sửa snapshot không còn tombstone đó. Có thể khẳng định snapshot này dựng đúng trạng thái hiện hành không?

c. Cần lưu thêm thông tin gì ngoài thời gian tạo snapshot?

### Bài 6 — Thẩm định một kế hoạch replay

Kế hoạch đề xuất như sau:

```text
- Dùng group mới với auto.offset.reset=latest.
- Chạy từ topic trạng thái compact để tính lại lịch sử giá một năm.
- Ghi trực tiếp vào bảng tổng hiện có bằng phép cộng thêm.
- Ledger chống trùng chỉ còn dữ liệu 24 giờ.
- Đánh dấu hoàn thành khi job không còn lỗi.
```

Chỉ ra các điểm không đáp ứng mục tiêu và đề xuất một kế hoạch có thể đối soát. Không cần viết mã triển khai.

## 13. Gợi ý đáp án

### Bài 1

a. Luồng trạng thái với ảnh đầy đủ theo khóa có thể phục vụ dựng cache. Cần hợp đồng xóa, định tuyến khóa nhất quán và một quy trình bootstrap hợp lệ. Tiếp tục cache cũ sau khi bỏ lỡ tombstone không tương đương dựng từ rỗng.

b. Cần đầy đủ delta trong 14 ngày hoặc một trạng thái đầu kỳ đáng tin cậy cùng toàn bộ delta sau đó. Compact delta theo khóa sản phẩm có thể loại mất các phép cộng bắt buộc.

c. Cần lịch sử giá đủ hai năm hoặc snapshot tháng có ý nghĩa thời gian rõ ràng và phần thay đổi cần thiết. Trạng thái hiện hành không lưu mọi mức giá cũ. Nếu cần truy vấn thời điểm bất kỳ, snapshot đầu tháng riêng lẻ cũng chưa đủ.

### Bài 2

a. P-01 version 3 và P-03 version 1; không có P-02.

b. Không. P-02 cũ có thể tồn tại sai. Cần dựng từ nguồn thích hợp hoặc đối soát/xóa theo một ảnh đầy đủ đã xác nhận, không suy lệnh xóa từ việc chưa thấy record.

c. Phiên bản giá 10000 đã không còn trong phần log đó. Không thể suy lịch sử bị loại bỏ từ trạng thái cuối.

### Bài 3

a. Backlog bằng `10 × 32 × 3600 = 1152000 MiB`; tốc độ giảm backlog là 15 MiB/s; thời gian bắt kịp bằng 76800 giây, tức 21 giờ 20 phút.

b. Ngân sách mô hình bằng `24 giờ + 2 giờ + 6 giờ + 21 giờ 20 phút + 12 giờ = 65 giờ 20 phút`. Phần backlog đã tính cả dữ liệu phát sinh trong lúc phát hiện và sửa chữa.

c. Partition đó không bắt kịp ở mức năng lực đã cho. Tăng retention hỗ trợ thời gian can thiệp nhưng không sửa chênh lệch tốc độ.

### Bài 4

a. `128 × 1024 / 2 = 65536 giây ≈ 18,2 giờ`, dưới giả định tốc độ đều.

b. `2 × 604800 / 1048576 ≈ 1,15 TiB`.

c. Giới hạn byte vẫn có thể loại dữ liệu sớm hơn mục tiêu thời gian. Cần thiết kế lại giới hạn, dung lượng, tốc độ và nguồn archive; sau đó đo cửa sổ đọc thật. Các số trên là ước tính, không phải lịch xóa từng record.

### Bài 5

a. Offset 6, theo quy ước frontier là offset kế tiếp.

b. Không. Snapshot có thể giữ P-02 sai vì không còn lệnh xóa cần thiết để sửa nó. Dùng snapshot khác hợp lệ, dựng mới từ nguồn đầy đủ hoặc có quy trình đối soát với nguồn thẩm quyền.

c. Cần frontier theo từng partition, định danh nguồn, artifact trạng thái, phiên bản schema và biến đổi, cùng bằng chứng snapshot nhất quán với các frontier đó. Tùy phép tính còn cần watermark và trạng thái xử lý liên quan.

### Bài 6

Các vấn đề chính:

- Group mới bắt đầu tại `latest` có thể bỏ qua chính dữ liệu cần tính lại.
- Luồng compact không bảo đảm giữ lịch sử giá một năm.
- Cộng vào tổng cũ dễ tính hai lần và không tự loại kết quả sai của logic cũ.
- Ledger 24 giờ không bao phủ một replay dài; offset mới cũng không thay thế định danh nghiệp vụ.
- Không có lỗi kỹ thuật chưa chứng minh đầu vào đầy đủ hay kết quả đúng.

Một kế hoạch phù hợp hơn là chọn archive lịch sử đã kiểm chứng, chốt phạm vi và schema, ghi nhận phiên bản logic sửa lỗi, rồi tính vào bảng staging rỗng hoặc phiên bản bảng mới. Quản lý trùng theo đặc tính đích, tách tác động phụ và lưu tiến độ khớp với lần chạy. Đối soát phạm vi nguồn, tập khóa, giá theo mốc thời gian và các tổng kiểm soát; chỉ chuyển sử dụng kết quả khi các điều kiện đã chốt đều đạt.
