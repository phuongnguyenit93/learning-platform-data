# Thiết kế tải lịch sử cùng đồng bộ thay đổi phát sinh

## 1. Bài toán: chuyển cả quá khứ lẫn hiện tại

Trong một cuộc di chuyển dữ liệu, sao chép toàn bộ bảng nguồn chỉ giải quyết phần dữ liệu đã tồn tại. Khi việc sao chép kéo dài hàng giờ, ứng dụng vẫn có thể thêm, sửa và xóa bản ghi. Nếu không thu nhận những thay đổi đó, hệ thống đích sẽ là một bản sao vừa tạo xong đã lỗi thời.

Thiết kế cần phối hợp hai luồng:

- **Tải lịch sử (initial load/backfill):** đưa tập dữ liệu lớn tại một trạng thái nguồn xác định sang đích.
- **Đồng bộ thay đổi (Change Data Capture, CDC):** thu nhận và áp dụng các thay đổi sau trạng thái đó, rồi tiếp tục giữ đích cập nhật.

Trong phạm vi Data Engineering, đích có thể là cơ sở dữ liệu mới, kho dữ liệu hoặc bảng lakehouse. Bài học tập trung vào ranh giới giữa hai luồng, khả năng chạy lại và bằng chứng xác nhận dữ liệu đã đồng bộ. Không giả định một công cụ có thể tự bảo đảm tất cả các thuộc tính này.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định ranh giới nhất quán giữa ảnh chụp nguồn và nhật ký thay đổi.
2. Chọn cách ghép backfill với CDC mà không mất thay đổi hoặc làm sống lại bản ghi đã xóa.
3. Thiết kế checkpoint, chống trùng và xử lý lỗi có thể khôi phục.
4. Ước lượng năng lực bắt kịp, kiểm tra kết quả và đặt điều kiện chuyển tải đọc.

## 2. Đặt hợp đồng dữ liệu trước khi chọn công cụ

Trước khi thiết kế luồng, phải trả lời rõ các câu hỏi sau:

| Câu hỏi | Ảnh hưởng đến thiết kế |
|---|---|
| Đích cần bản sao trạng thái hiện tại hay toàn bộ lịch sử thay đổi? | Quyết định bảng hợp nhất, bảng sự kiện hay cả hai |
| Nguồn có khóa ổn định và duy nhất không? | Quyết định cách nhận diện bản ghi và xử lý cập nhật/xóa |
| CDC cung cấp nhật ký giao dịch, polling hay cơ chế khác? | Quyết định khả năng quan sát xóa, thứ tự và ranh giới snapshot |
| Cho phép chậm bao lâu và ngừng ghi bao lâu? | Quyết định chiến lược tải, kiểm chứng và chuyển đổi |
| Cần nhất quán theo bản ghi, bảng hay nhiều bảng trong một giao dịch? | Quyết định đơn vị công bố dữ liệu |
| Có biến đổi kiểu, lọc dữ liệu hoặc che thông tin nhạy cảm không? | Quyết định điều kiện đối soát và khả năng chạy lại |
| Nhật ký và dữ liệu thô được giữ bao lâu? | Quyết định thời gian tối đa có thể phục hồi |

Một luồng polling dựa trên `updated_at` không đương nhiên tương đương CDC từ nhật ký giao dịch. Nó có thể bỏ sót xóa cứng, nhiều cập nhật giữa hai lần đọc hoặc các bản ghi cùng timestamp. Nếu buộc phải dùng polling, cần cơ chế ghi nhận xóa, khóa phân trang phụ và quy trình đối soát bù; không được hứa khả năng tái tạo mọi thay đổi như một nhật ký đầy đủ.

Đối với kho dữ liệu phân tích, thường cần đồng thời:

- Vùng sự kiện thô bất biến để truy vết và phát lại.
- Bảng trạng thái hiện tại để truy vấn đơn giản.
- Bảng lịch sử nghiệp vụ nếu yêu cầu phân tích theo thời gian đòi hỏi nó.

Ảnh chụp ban đầu chỉ cung cấp trạng thái tại thời điểm chụp. Nó không tự tạo lại lịch sử các phiên bản đã bị ghi đè trước đó.

## 3. Những khái niệm không nên đánh đồng

### 3.1. Ảnh chụp nhất quán

Một snapshot nhất quán biểu diễn trạng thái dữ liệu theo quy tắc nhất quán của nguồn tại một ranh giới xác định. Nếu đọc mỗi trang ở một thời điểm khác nhau mà không có cơ chế snapshot phù hợp, tập dữ liệu thu được có thể chưa từng tồn tại đồng thời ở nguồn.

Ví dụ, một giao dịch chuyển tiền cập nhật hai tài khoản. Nếu đọc tài khoản thứ nhất trước giao dịch và tài khoản thứ hai sau giao dịch, tổng số dư có thể sai dù từng truy vấn đều trả về dữ liệu hợp lệ.

Snapshot nhất quán trên một bảng cũng chưa chắc là snapshot nhất quán trên mọi bảng. Phạm vi này phải được xác nhận theo cơ chế của hệ nguồn và công cụ trích xuất.

### 3.2. Vị trí nguồn không phải thời gian đồng hồ

Vị trí nhật ký có thể là log sequence number, binlog position hoặc offset của luồng. Nó dùng để xác định đã xử lý đến đâu trong một miền thứ tự cụ thể.

Không nên dùng riêng timestamp của máy trích xuất để thay thế vị trí nguồn vì:

- Đồng hồ có thể lệch.
- Nhiều sự kiện có cùng timestamp.
- Thời điểm sự kiện được nhận không phải thời điểm giao dịch được commit.
- Sự kiện có thể đến muộn hoặc được gửi lại.

Trong ví dụ của bài, vị trí nguồn được viết thành số nguyên để dễ theo dõi. Thực tế, nó có thể là một bộ giá trị và cần phép so sánh do giao thức nguồn quy định. Không so sánh tùy tiện offset của hai partition hoặc hai nguồn độc lập.

### 3.3. Ba tiến độ khác nhau

Cần theo dõi riêng:

1. **Tiến độ chụp/tải:** chunk lịch sử nào đã được ghi bền vững.
2. **Tiến độ thu nhận:** thay đổi nào đã được lưu an toàn vào vùng thô.
3. **Tiến độ áp dụng:** thay đổi nào đã được phản ánh đầy đủ ở bảng đích.

Tiến độ thu nhận cao không chứng minh bảng phục vụ đã bắt kịp. Tương tự, hoàn thành backfill không chứng minh mọi cập nhật phát sinh trong lúc tải đã được áp dụng.

## 4. Bất biến cốt lõi của thiết kế

Có thể mô tả điều kiện đúng bằng bốn bất biến:

- **Không có khoảng trống:** mọi thay đổi cần thiết sau snapshot đều nằm trong CDC hoặc trong một phần chồng lấn có kiểm soát.
- **Không lùi phiên bản:** trạng thái cũ không được ghi đè trạng thái mới của cùng một khóa.
- **Chạy lại không đổi kết quả:** gửi lại chunk hoặc sự kiện đã xử lý không làm sai trạng thái cuối cùng.
- **Checkpoint không vượt dữ liệu bền vững:** hệ thống không xác nhận đã xử lý trước khi tác động tương ứng có thể phục hồi được.

Với một khóa `k`, điều kiện mong muốn là:

> Trạng thái đích tại ranh giới kiểm chứng bằng kết quả áp dụng các thay đổi đã commit sau snapshot, theo đúng thứ tự cần thiết, lên trạng thái snapshot của khóa đó.

Nếu có lọc hoặc biến đổi, so sánh với trạng thái nguồn sau cùng một phép biến đổi đã định nghĩa, không so sánh máy móc byte của hai hệ khác nhau.

## 5. Thiết lập ranh giới giữa snapshot và CDC

### 5.1. Giao thức khái niệm

Một cách thiết kế phổ biến là dùng snapshot tại ranh giới `L0` và tiếp tục bằng các thay đổi **sau** `L0`:

1. Chuẩn bị cơ chế giữ nhật ký đủ lâu để không mất thay đổi trong khi tải.
2. Thiết lập snapshot và vị trí CDC tương ứng bằng giao thức được nguồn hỗ trợ.
3. Thu nhận bền vững mọi thay đổi sau `L0`.
4. Đọc lịch sử từ chính snapshot đã gắn với `L0`.
5. Hợp nhất lịch sử và CDC theo quy tắc chống ghi đè phiên bản mới.
6. Xác minh tiến độ tải và tiến độ áp dụng trước khi công bố dữ liệu.

**Điểm quan trọng:** không được tự ghép một snapshot bất kỳ với một log position lấy gần thời điểm đó rồi coi là nhất quán. Cách tạo cặp snapshot–offset phụ thuộc hệ nguồn. Việc tạo snapshot, lấy offset và giữ nhật ký phải có mối quan hệ được xác định rõ, kể cả khi công cụ gói chúng trong một thao tác.

Nếu công cụ giao CDC bắt đầu bao gồm cả ranh giới `L0`, cần xác định chính xác sự kiện nào thuộc phần đã có trong snapshot và xử lý chồng lấn. Cụm “bắt đầu tại L0” chưa đủ để kết luận là bao gồm hay loại trừ sự kiện ở ranh giới.

### 5.2. Hai lối triển khai

| Lối triển khai | Lợi thế | Điều phải quản lý |
|---|---|---|
| Tải xong snapshot rồi mới áp dụng CDC đã đệm | Dễ lý giải thứ tự lịch sử trước, thay đổi sau | Backlog lớn, cần dung lượng và thời gian giữ nhật ký/vùng thô |
| Tải snapshot và áp dụng CDC đồng thời | Có thể giảm thời gian đuổi kịp | Phải chặn snapshot cũ ghi đè CDC mới; xử lý xóa và cạnh tranh ghi |

Cả hai đều cần thu nhận thay đổi đủ sớm. “Áp dụng CDC sau” không có nghĩa là “đợi tải xong mới bắt đầu giữ CDC”.

### 5.3. Snapshot theo từng chunk

Với dữ liệu rất lớn, một snapshot kéo dài có thể gây áp lực lên nguồn hoặc hết thời gian duy trì. Có thể cân nhắc chụp tăng dần từng chunk với cơ chế ranh giới thấp/cao và hòa giải CDC cho từng chunk.

Đây không đơn giản là chia bảng rồi đọc độc lập. Nếu mỗi chunk được đọc tại một thời điểm khác nhau, thuật toán phải xác định các thay đổi giao nhau với khoảng đọc, cách khử xung đột và điều kiện chunk đã hoàn tất. Chỉ sử dụng khi công cụ hoặc thiết kế có giao thức rõ ràng cho các trường hợp thêm, sửa và xóa trong lúc đọc chunk.

## 6. Ví dụ xuyên suốt: bảng đơn hàng

Giả sử chuyển bảng `orders` sang lakehouse. Khóa `order_id` không đổi, mỗi sự kiện CDC có after-image đầy đủ đối với insert/update và thông tin khóa đối với delete. Nguồn cung cấp snapshot nhất quán tương ứng với vị trí commit `500`. Các thay đổi tiếp theo có thứ tự toàn phần trong luồng minh họa.

Snapshot chứa:

| order_id | status | amount |
|---|---|---:|
| 101 | pending | 100 |
| 102 | paid | 200 |

Trong khi backfill vẫn đang chạy:

| Vị trí | Thao tác | Nội dung |
|---:|---|---|
| 501 | update | Đơn 101 chuyển sang `paid`, amount vẫn là 100 |
| 502 | insert | Thêm đơn 103, `pending`, amount là 50 |
| 503 | delete | Xóa đơn 102 |

Đích đúng sau khi áp dụng đến `503`:

| order_id | status | amount |
|---|---|---:|
| 101 | paid | 100 |
| 103 | pending | 50 |

Nếu backfill của đơn 101 đến sau sự kiện `501`, một phép upsert không kiểm tra phiên bản có thể đưa đơn về `pending`. Nếu backfill của đơn 102 đến sau sự kiện `503`, nó có thể làm sống lại đơn đã xóa.

Hai lỗi này đều xảy ra dù không hề mất sự kiện CDC. Đủ dữ liệu đầu vào chưa có nghĩa là hợp nhất đúng.

## 7. Mô hình sự kiện và siêu dữ liệu vận hành

Nên chuẩn hóa một bao sự kiện tối thiểu:

```json
{
  "source_id": "commerce-primary",
  "source_epoch": "migration-run-01",
  "table": "orders",
  "key": {"order_id": 101},
  "operation": "update",
  "commit_position": 501,
  "event_sequence": 1,
  "transaction_id": "tx-demo-501",
  "schema_version": 3,
  "after": {"order_id": 101, "status": "paid", "amount": "100.00"}
}
```

Đây là cấu trúc minh họa, không phải định dạng bắt buộc của một connector.

Các trường cần làm rõ:

- `source_id`: xác định hệ nguồn và miền thứ tự.
- `source_epoch`: tách các thế hệ nguồn hoặc lần khởi tạo không thể so sánh vị trí trực tiếp; không dùng để tùy tiện ưu tiên một bản ghi mới hơn.
- `commit_position`: ranh giới commit hoặc thông tin vị trí có ý nghĩa tương đương theo giao thức nguồn.
- `event_sequence`: phân biệt nhiều thay đổi ở cùng giao dịch/vị trí khi cần.
- `transaction_id`: phục vụ theo dõi và bảo toàn đơn vị giao dịch khi hệ đích hỗ trợ.
- `schema_version`: giúp giải mã lại sự kiện cũ bằng đúng cấu trúc.
- Định danh sự kiện ổn định: có thể được suy từ tọa độ nguồn, bảng và thứ tự bản ghi khi giao thức bảo đảm tính duy nhất.

Không tạo một UUID ngẫu nhiên mới mỗi lần retry rồi coi đó là định danh chống trùng. Các lần giao lại của cùng một sự kiện cần nhận diện được là cùng sự kiện.

## 8. Hợp nhất mà không lùi phiên bản

### 8.1. Lưu phiên bản cùng trạng thái

Với ví dụ một luồng có thứ tự toàn phần, có thể gán:

- Bản ghi snapshot: phiên bản cơ sở `(500, 0)`.
- Sự kiện CDC: `(commit_position, event_sequence)` theo phép so sánh hợp lệ của nguồn.

Phiên bản snapshot này chỉ đúng vì snapshot thực sự biểu diễn trạng thái tại ranh giới 500. Nó không phải phiên bản commit thật của từng dòng trong quá khứ.

Mỗi khóa ở đích giữ thêm:

```text
order_id
status
amount
last_source_version
is_deleted
migration_run_id
```

Thuật toán khái niệm:

```text
apply(event):
    khóa = (event.source_id, event.table, event.key)
    hiện_tại = trạng_thái_đích[khóa]

    trong một thao tác cập nhật nguyên tử cho khóa:
        nếu đã có phiên bản và event.version <= hiện_tại.version:
            bỏ qua lần giao cũ hoặc giao lại
        ngược lại nếu event.operation == delete:
            ghi tombstone(khóa, event.version, is_deleted=true)
        ngược lại:
            ghi after_image(event, event.version, is_deleted=false)
```

Điều kiện so sánh và ghi phải nguyên tử hoặc được bảo vệ bằng cơ chế tuần tự hóa phù hợp. Nếu hai worker cùng đọc một phiên bản cũ rồi cùng ghi, việc kiểm tra ở tầng ứng dụng trước hai lệnh ghi riêng biệt không đủ.

Sự kiện có cùng phiên bản nhưng nội dung khác nhau là dấu hiệu lỗi hợp đồng hoặc dữ liệu. Không nên lặng lẽ chọn một bản bất kỳ; cần phát hiện và điều tra xung đột đó.

### 8.2. Vì sao cần tombstone?

Tombstone là dấu đánh dấu đã xóa, vẫn giữ khóa và phiên bản cuối. Với đơn 102, lưu tombstone ở `503` khiến snapshot phiên bản `500` đến muộn bị loại.

Nếu xóa vật lý cả dòng lẫn thông tin phiên bản, đích không còn biết rằng khóa đó đã bị xóa ở một phiên bản mới hơn. Backfill hoặc replay cũ có thể chèn lại nó.

Chỉ được dọn tombstone khi có bằng chứng không còn chunk, retry hay replay hợp lệ nào có thể mang phiên bản cũ hơn, và chính sách phục hồi vẫn an toàn. Một khoảng thời gian cố định tự chọn không thay thế được bằng chứng này.

Nếu cùng khóa được chèn lại ở vị trí `504`, sự kiện đó mới hơn tombstone nên có thể tạo lại trạng thái hợp lệ. Điều này khác với việc snapshot cũ làm sống lại bản ghi.

### 8.3. Khi bản cập nhật không có after-image đầy đủ

Thuật toán trên giả định insert/update mang đủ trạng thái cần ghi. Nếu CDC chỉ chứa phần thay đổi, không thể luôn bỏ qua các sự kiện trung gian rồi áp dụng bản mới nhất lên một dòng chưa tồn tại.

Khi đó cần một trong các cách:

- Ghép thay đổi theo đúng thứ tự lên trạng thái cơ sở đã có.
- Bổ sung after-image đầy đủ bằng cơ chế được nguồn hỗ trợ.
- Đệm theo khóa cho đến khi đủ trạng thái và thứ tự để tái tạo.

Một phép deduplicate giữ “sự kiện cuối cùng của mỗi khóa” chỉ hợp lệ khi sự kiện cuối đủ thông tin để đại diện cho kết quả, hoặc phép hợp nhất đã được chứng minh đúng cho loại delta đó.

### 8.4. Giới hạn của so sánh phiên bản

Không dùng một số phiên bản đơn giản để giải quyết mọi nguồn:

- Nếu cùng khóa bị ghi từ nhiều nguồn, cần chính sách quyền sở hữu hoặc phân xử xung đột riêng.
- Nếu khóa chính thay đổi, thường cần xóa khóa cũ và tạo/cập nhật khóa mới theo ngữ nghĩa CDC thực tế.
- Nếu một khóa nằm trên nhiều partition không có thứ tự chung, cần định tuyến lại hoặc quy tắc thứ tự rõ ràng.
- Nếu có tác động ngoài hệ đích như gửi thông báo, trạng thái bảng idempotent chưa làm cho các tác động đó idempotent.

## 9. Chia tải lịch sử và checkpoint

### 9.1. Chọn đơn vị tải

Ưu tiên chunk có ranh giới xác định và có thể chạy lại, chẳng hạn khoảng khóa chính:

```text
chunk-001: 1 <= order_id < 1,000,000
chunk-002: 1,000,000 <= order_id < 2,000,000
...
```

Khoảng khóa không đồng nghĩa số dòng bằng nhau. Bảng có khóa thưa, khóa nóng hoặc dữ liệu lệch cần chia nhỏ động dựa trên phân bố thực tế. Tránh phân trang offset trên bảng lớn vì vừa có thể tốn chi phí đọc, vừa khó giữ ý nghĩa trang khi dữ liệu thay đổi nếu không có snapshot phù hợp.

Đọc song song không nên vượt giới hạn tải của nguồn. Theo dõi độ trễ truy vấn nghiệp vụ, I/O, tác động duy trì snapshot và tốc độ sinh nhật ký, không chỉ tốc độ ghi đích.

### 9.2. Checkpoint cho chunk

Mỗi chunk cần ít nhất:

| Thuộc tính | Mục đích |
|---|---|
| Run và snapshot ID | Không trộn các ảnh chụp khác nhau |
| Bảng, khoảng khóa, phiên bản schema | Xác định chính xác phạm vi |
| Trạng thái và số lần thử | Điều phối retry |
| Số dòng đọc/ghi, vị trí đầu ra | Chứng minh kết quả đã được lưu |
| Bằng chứng commit ở đích | Chỉ hoàn thành khi dữ liệu bền vững |

Trình tự an toàn là ghi dữ liệu thành công, xác nhận commit, rồi đánh dấu chunk hoàn thành. Nếu lỗi xảy ra sau ghi nhưng trước checkpoint, hệ thống có thể đọc lại chunk; vì vậy đường ghi phải chạy lại an toàn.

Nếu snapshot đã hết hiệu lực sau sự cố, không được lấy snapshot mới nhưng tiếp tục đánh dấu các chunk cũ là cùng một ảnh chụp. Cần bắt đầu một run nhất quán mới trong vùng staging riêng, hoặc sử dụng quy trình hòa giải được thiết kế trước.

### 9.3. Checkpoint cho CDC

- Xác nhận tiến độ thu nhận sau khi sự kiện đã bền vững trong vùng thô.
- Xác nhận tiến độ áp dụng sau khi thay đổi tương ứng đã commit ở đích.
- Chỉ nâng tiến độ liên tục đến phần đã hoàn tất, không lấy vị trí lớn nhất từng nhìn thấy nếu vẫn còn lỗ hổng trước đó.
- Với nhiều partition, giữ tập offset hoặc ranh giới tương ứng từng partition; không báo một số đơn lẻ thiếu ý nghĩa.

Có thể dùng giao nhận ít nhất một lần kết hợp áp dụng idempotent để đạt trạng thái cuối đúng. Không gọi toàn bộ hệ thống “exactly once” chỉ vì một thành phần hỗ trợ checkpoint. Phải xét cả nguồn, bộ đệm, biến đổi, commit đích và tác động phụ.

## 10. Kiến trúc tham chiếu cho kho dữ liệu/lakehouse

```mermaid
flowchart LR
    S[(Cơ sở dữ liệu nguồn)] --> SNAP[Snapshot và chia chunk]
    S --> CDC[Thu nhận CDC]
    SNAP --> RAW[(Vùng thô và manifest)]
    CDC --> RAW
    RAW --> APPLY[Hợp nhất theo khóa và phiên bản]
    APPLY --> CUR[(Bảng trạng thái hiện tại)]
    RAW --> HIST[(Lịch sử thay đổi)]
    CUR --> DQ[Kiểm tra chất lượng và đối soát]
    DQ --> GATE[Cổng công bố dữ liệu]
    GATE --> MART[(Mô hình phân tích)]
```

Trong một triển khai dùng Spark, luồng micro-batch có thể đọc sự kiện, kiểm tra schema, phát hiện trùng và hợp nhất vào bảng hỗ trợ giao dịch. Cần kiểm tra cụ thể định dạng bảng, cơ chế commit và xử lý ghi cạnh tranh; một câu lệnh `MERGE` không tự bảo đảm giao dịch nguyên tử trên nhiều bảng độc lập.

Với dbt, mô hình downstream nên đọc lớp dữ liệu đã công bố và có chiến lược phản ánh update/delete. Mô hình chỉ thêm dòng theo ngày sự kiện có thể bỏ sót một cập nhật CDC cho dữ liệu nghiệp vụ cũ. Cần dựa trên tập khóa bị ảnh hưởng, vùng cần xây dựng lại hoặc cơ chế incremental phù hợp, thay vì mặc định chỉ xử lý ngày hôm nay.

Công cụ điều phối chịu trách nhiệm quản lý run, snapshot, chunk, retry và cổng công bố. Không dùng trạng thái “tác vụ hoàn thành” thay thế cho bằng chứng dữ liệu hoàn thành. DataOps cần lưu lineage từ run, schema, chunk và phạm vi offset đến phiên bản bảng đích và các mô hình phụ thuộc.

## 11. Thứ tự giao dịch, ràng buộc và schema

### 11.1. Nhất quán theo khóa chưa đủ cho nhiều bảng

Nếu một giao dịch tạo đơn hàng và các dòng chi tiết, áp dụng sự kiện riêng từng bảng có thể khiến người đọc tạm thời thấy đơn thiếu chi tiết hoặc chi tiết chưa có đơn.

Tùy hợp đồng dữ liệu, có thể:

- Chấp nhận độ trễ nhất quán ngắn và nêu rõ cho người dùng dữ liệu.
- Đệm các thay đổi theo giao dịch rồi công bố khi giao dịch đầy đủ.
- Dùng snapshot/phiên bản công bố chung cho nhóm bảng.
- Kiểm tra ràng buộc tham chiếu sau khi đạt một ranh giới nguồn đã xác định.

Không suy ra tính nguyên tử liên bảng từ tính idempotent theo khóa. Nếu hệ đích không hỗ trợ giao dịch đa bảng, phải thể hiện giới hạn đó trong cách công bố và tiêu thụ dữ liệu.

### 11.2. Thay đổi schema trong khi di chuyển

Có thể khóa thay đổi DDL trong một khoảng đã thỏa thuận, hoặc xây dựng chính sách tiến hóa schema. Trong cả hai trường hợp, phải xác định cách xử lý:

- Thêm cột có giá trị mặc định hoặc nullable.
- Đổi kiểu, đổi tên và xóa cột.
- Thay đổi precision/scale, timezone, encoding và ý nghĩa `NULL`.
- Sự kiện CDC cũ đang chờ xử lý dưới schema trước đó.

Sự kiện không giải mã được phải được giữ lại có kiểm soát. Nếu một lỗi chặn thứ tự của một khóa hoặc giao dịch, không được âm thầm bỏ qua rồi tuyên bố đã áp dụng đầy đủ. Hàng lỗi cần có chủ sở hữu, phạm vi ảnh hưởng và cách phát lại sau sửa lỗi.

## 12. Ước lượng tốc độ bắt kịp và dung lượng

Gọi:

- `H`: số bản ghi lịch sử.
- `R`: tốc độ tải lịch sử hiệu dụng, bản ghi/giây.
- `λ`: tốc độ thay đổi mới, sự kiện/giây.
- `μ`: tốc độ áp dụng CDC hiệu dụng, sự kiện/giây.
- `B`: backlog CDC tại lúc bắt đầu bắt kịp, sự kiện.

Ước lượng đơn giản:

```text
thời_gian_tải ≈ H / R
thời_gian_bắt_kịp ≈ B / (μ - λ), nếu μ > λ
```

Nếu `μ <= λ`, backlog không giảm trong điều kiện ổn định đó. Chạy thêm lâu hơn không giải quyết được thiếu năng lực.

Ví dụ giả định:

- Có 180 triệu bản ghi lịch sử.
- Tải được 25.000 bản ghi/giây.
- Nguồn sinh 1.200 sự kiện/giây.
- CDC được giữ bền vững nhưng chưa áp dụng trong lúc tải.
- Sau tải, đích áp dụng được 3.000 sự kiện/giây.

Kết quả:

```text
Tải lịch sử: 180.000.000 / 25.000 = 7.200 giây = 2 giờ
Backlog: 7.200 × 1.200 = 8.640.000 sự kiện
Tốc độ giảm backlog: 3.000 - 1.200 = 1.800 sự kiện/giây
Bắt kịp: 8.640.000 / 1.800 = 4.800 giây = 80 phút
```

Đây là mô hình trung bình, chưa tính retry, biến động lưu lượng, giao dịch lớn hoặc tranh chấp tài nguyên. Tốc độ áp dụng khi không backfill có thể khác tốc độ khi hai luồng chạy song song.

Dung lượng vùng đệm phải tính từ backlog, kích thước sự kiện và hệ số lưu trữ thực tế, cộng khoảng dự phòng cho sự cố. Chính sách giữ nhật ký nguồn phải bao phủ thời gian cần phát lại từ vị trí chưa được thu nhận an toàn. Chính sách giữ vùng thô phải bao phủ thời gian khôi phục và đối soát đã cam kết. Hai khoảng giữ này có vai trò khác nhau.

## 13. Kiểm chứng và chuyển sang đích

### 13.1. Đối soát cùng một ranh giới

So sánh số dòng nguồn tại thời điểm hiện tại với số dòng đích chậm vài phút thường tạo sai lệch giả. Cần chọn ranh giới kiểm chứng mà hai phía đều đại diện được, hoặc tạo khoảng ổn định bằng cách tạm dừng ghi theo kế hoạch.

Các lớp kiểm tra bổ sung cho nhau:

| Lớp kiểm tra | Ví dụ |
|---|---|
| Bao phủ tải | Không thiếu hoặc chồng sai phạm vi chunk; mọi chunk của đúng run đã commit |
| Bao phủ CDC | Không có khoảng offset thiếu; đã áp dụng đầy đủ đến ranh giới mục tiêu |
| Cấu trúc | Kiểu dữ liệu, khóa duy nhất, `NULL`, schema phù hợp |
| Nội dung | Số dòng hiện hành, tập khóa, tổng nghiệp vụ, đối chiếu theo partition |
| Ngữ nghĩa | Tổng tiền đơn, quan hệ đơn–chi tiết, trạng thái hợp lệ |

Checksum chỉ hữu ích khi hai bên chuẩn hóa giống nhau về thứ tự cột, `NULL`, định dạng số, timezone và encoding. Tổng tiền hoặc checksum khớp không chứng minh mọi dòng đều đúng. Với dữ liệu quan trọng, kết hợp đối chiếu theo khóa, theo vùng dữ liệu và điều tra đầy đủ mọi sai lệch chưa giải thích được.

### 13.2. Cổng chuyển đổi

Một điều kiện chuyển tải đọc có thể gồm:

- Tất cả chunk lịch sử thuộc đúng run đã hoàn tất.
- CDC đã áp dụng liên tục đến vị trí chuyển đổi `Lc`.
- Không có lỗi chưa giải quyết trong phạm vi cần công bố.
- Các kiểm tra chất lượng và đối soát đã đạt ngưỡng đã thống nhất.
- Quyền truy cập, hiệu năng và các truy vấn downstream đã được kiểm tra.
- Có người chịu trách nhiệm quyết định chuyển đổi và đường quay lại khả thi.

Nếu yêu cầu chuyển đổi không mất dữ liệu và có thể ngừng ghi ngắn:

1. Tạm dừng ghi vào nguồn theo kế hoạch đã được phê duyệt.
2. Lấy ranh giới commit cuối cần chuyển `Lc`.
3. Chờ đích áp dụng đầy đủ đến `Lc` và kiểm chứng.
4. Chuyển người đọc/người ghi theo thứ tự phù hợp với ứng dụng.
5. Theo dõi trước khi kết thúc giai đoạn có thể quay lại.

Chuyển hệ ghi làm thay đổi kế hoạch rollback: nếu đích đã nhận giao dịch mới mà nguồn không nhận lại chúng, quay về nguồn cũ sẽ mất những thay đổi đó. Cần cơ chế đồng bộ ngược, bù dữ liệu hoặc phương án chuyển tiếp được thiết kế trước. Không coi “đổi lại chuỗi kết nối” là một kế hoạch rollback đầy đủ.

## 14. Các tình huống lỗi cần diễn tập

| Tình huống | Phản ứng thiết kế mong muốn |
|---|---|
| Worker chết sau khi ghi chunk nhưng chưa lưu checkpoint | Chạy lại chunk không tạo trùng hoặc ghi đè bản mới |
| CDC giao lại cùng sự kiện | Kết quả cuối không thay đổi; định danh và phiên bản vẫn ổn định |
| Snapshot đến sau delete | Tombstone chặn bản ghi cũ làm sống lại dữ liệu |
| Nhật ký bị dọn trước khi thu nhận | Dừng tuyên bố đồng bộ; xác định khoảng mất và tái khởi tạo/hòa giải |
| Snapshot hết hạn giữa chừng | Không trộn tùy tiện chunk từ snapshot khác |
| Một sự kiện schema lỗi | Giữ dữ liệu lỗi, chặn/ghi nhận phạm vi ảnh hưởng và phát lại sau sửa |
| Sự kiện có cùng phiên bản nhưng payload khác | Phát hiện xung đột thay vì chọn ngẫu nhiên |
| Tốc độ nguồn vượt tốc độ áp dụng kéo dài | Báo backlog tăng và điều chỉnh năng lực hoặc lịch chuyển đổi |

Các chỉ số vận hành nên bao gồm tuổi thay đổi chưa áp dụng, backlog theo lượng, tiến độ chunk, độ trễ thu nhận, độ trễ áp dụng, số sự kiện lỗi và thời gian còn lại trước khi mất khả năng phát lại. Giám sát tách theo nguồn/bảng/partition giúp tránh một giá trị trung bình che khuất bảng đang bị kẹt.

## 15. Bài tập tự thực hành

### Đề bài

Giả sử snapshot tại vị trí 800 chứa hai dòng:

| id | value |
|---|---|
| A | old |
| B | keep |

CDC có thứ tự nguồn:

```text
801: update A -> new
802: delete B
803: insert C -> first
804: update C -> final
```

Snapshot dùng phiên bản cơ sở `(800, 0)`. Mỗi sự kiện CDC có after-image đầy đủ khi không phải delete, khóa không đổi và số thứ tự sự kiện bằng 1. Thứ tự giao đến đích là:

```text
CDC 801, CDC 802, snapshot A, CDC 804,
snapshot B, CDC 803, gửi lại CDC 801
```

Hãy xác định:

1. Trạng thái hiện hành cuối của A, B, C.
2. Siêu dữ liệu nào vẫn phải giữ cho B.
3. Vì sao C có thể nhận `804` trước `803` trong bài này mà vẫn đúng?
4. Điều gì thay đổi nếu `804` chỉ chứa delta tăng giá trị thay vì after-image đầy đủ?

### Gợi ý tự đối chiếu

- A có giá trị `new`, phiên bản `(801, 1)`; snapshot cũ và lần gửi lại không đổi kết quả.
- B không xuất hiện trong tập dòng hiện hành nhưng vẫn giữ tombstone phiên bản `(802, 1)` để chặn snapshot đến muộn.
- C có giá trị `final`, phiên bản `(804, 1)`; insert `803` đến muộn bị bỏ qua vì update `804` chứa đủ trạng thái.
- Với delta phụ thuộc trạng thái trước, việc bỏ qua `803` hoặc các sự kiện trung gian có thể làm mất thông tin cần thiết. Khi đó phải tái tạo đúng thứ tự hoặc cung cấp trạng thái đầy đủ trước khi áp dụng.

## 16. Tóm tắt

Thiết kế tải lịch sử cùng đồng bộ thay đổi không phải chỉ chạy một tác vụ batch cạnh một tác vụ streaming. Phần quyết định tính đúng là ranh giới snapshot–CDC, thứ tự áp dụng, khả năng chạy lại và bằng chứng kiểm chứng.

Một thiết kế đáng tin cậy giữ được thay đổi ngay từ đầu, không cho phiên bản cũ ghi đè phiên bản mới, không đánh mất dấu xóa và không nâng checkpoint trước dữ liệu bền vững. Tốc độ tải quyết định thời gian hoàn thành phần lịch sử; năng lực xử lý vượt tốc độ phát sinh mới quyết định có bắt kịp được hay không. Chỉ công bố đích khi cả tiến độ dữ liệu lẫn kiểm tra chất lượng đều đạt điều kiện đã định nghĩa.

