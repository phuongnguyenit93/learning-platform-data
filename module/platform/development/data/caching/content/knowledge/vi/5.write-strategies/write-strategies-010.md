# Gộp nhiều lần ghi và đánh đổi khả năng mất cập nhật

## 1. Bối cảnh: vì sao ứng dụng muốn gộp ghi?

Trong hệ thống có lưu cache, một đối tượng có thể thay đổi rất nhiều lần trong thời gian ngắn. Nếu mỗi thay đổi đều lập tức gửi một lệnh ghi xuống cơ sở dữ liệu hoặc dịch vụ nguồn, hệ thống phải trả chi phí kết nối, truy vấn, ghi đĩa và đồng bộ nhiều lần. **Gộp ghi** (*write coalescing*) và **ghi theo lô** (*batch writing*) giảm số thao tác tốn kém bằng cách tập hợp các thay đổi trước khi chuyển chúng đến đích.

Đổi lại, nếu ứng dụng **trả lời thành công trước khi cập nhật được ghi bền vững**, các thay đổi đang nằm trong bộ đệm có thể mất khi tiến trình hoặc máy chủ gặp sự cố. Ngoài ra, nếu gộp sai cách, một thay đổi hợp lệ còn có thể bị thay đổi khác ghi đè, dù hệ thống không hề bị sự cố.

Bài này thuộc chương **Chiến lược ghi** của module **DATA_CACHING**: học thiết kế cache để giảm độ trễ và tải nguồn dữ liệu, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng. Trọng tâm là hiểu **khi nào được phép gộp nhiều lần ghi, lúc nào có nguy cơ mất cập nhật, và phải vận hành cơ chế này ra sao**. Những ví dụ Caffeine, Redis và Spring Cache ở cuối giúp phân biệt khả năng của công cụ cache với một cơ chế ghi xuống nguồn dữ liệu.

Sau bài học, bạn cần giải thích được:

- Khác biệt giữa **gộp các trạng thái của cùng một khóa**, **cộng dồn các phép thay đổi** và **gom nhiều bản ghi thành một lô**.
- Mối quan hệ giữa **write-behind/write-back**, thời điểm xác nhận thành công (*acknowledgement*) và tính bền vững (*durability*).
- Hai kiểu mất cập nhật phổ biến: **mất phần dữ liệu chưa flush khi sự cố** và **ghi đè do đồng thời hoặc sai thứ tự**.
- Cách chọn chính sách flush, retry, idempotency, giới hạn bộ đệm và chỉ số theo dõi để cân bằng hiệu năng với rủi ro.

## 2. Ba thao tác thường được gọi chung là "gộp ghi"

Các cách tối ưu sau có mục tiêu giống nhau là giảm chi phí ghi, nhưng **không có cùng ý nghĩa dữ liệu**:

| Kỹ thuật | Điều xảy ra với các lần ghi | Khi nào phù hợp | Rủi ro cốt lõi |
| --- | --- | --- | --- |
| **Gộp trạng thái theo khóa** (*coalescing, last value wins*) | Nhiều giá trị liên tiếp của cùng khóa được thay bằng giá trị mới nhất trước khi flush | Giá trị trạng thái cuối là đủ, ví dụ tùy chọn giao diện | Mất các trạng thái trung gian; nguy hiểm nếu mỗi sự kiện đều có ý nghĩa |
| **Gộp phép thay đổi** (*delta aggregation*) | Nhiều phép thay đổi có thể cộng gộp thành một phép tương đương, ví dụ `+1 +1 +1 = +3` | Bộ đếm hoặc số liệu tổng hợp có phép toán kết hợp được | Tính sai nếu cộng dồn thiếu đồng bộ hoặc phát lại lô nhiều lần |
| **Ghi theo lô** (*batching*) | Giữ từng thay đổi/bản ghi rồi gửi nhiều mục trong một chuyến ghi | Muốn giảm chi phí kết nối và xử lý lệnh | Lô lớn chờ lâu, thất bại từng phần và retry phức tạp |

**Ghi theo lô không nhất thiết bỏ bớt bất kỳ thay đổi nào.** Ngược lại, khi gộp trạng thái theo khóa, ứng dụng chủ động bỏ các trạng thái trước đó vì chỉ cần trạng thái cuối cùng. Việc "bỏ" này có thể đúng yêu cầu nghiệp vụ, nhưng tuyệt đối không thể áp dụng máy móc cho mọi dữ liệu.

### 2.1. Ví dụ: trạng thái cuối của một khóa

Người dùng liên tiếp thay đổi giao diện của tài khoản `user-17`:

| Thời điểm | Yêu cầu ghi | Bộ đệm chờ ghi nguồn |
| --- | --- | --- |
| `t = 0 ms` | `theme = light` | `light` |
| `t = 80 ms` | `theme = dark` | `dark` (thay `light`) |
| `t = 140 ms` | `theme = system` | `system` (thay `dark`) |
| `t = 500 ms` | Flush | Ghi `theme = system` xuống nguồn |

Nếu nghiệp vụ chỉ quan tâm **lựa chọn giao diện hiện tại**, một lần ghi `system` tương đương trạng thái cuối của ba lần ghi liên tiếp. Không cần lưu từng lựa chọn đã bị thay thế.

Tuy nhiên, nếu cần nhật ký kiểm toán thể hiện **người dùng đã đổi gì và vào lúc nào**, thì việc chỉ ghi `system` làm mất hai sự kiện lịch sử. Khi đó hãy lưu sự kiện riêng, hoặc sử dụng một cơ chế ghi bền vững cho nhật ký.

### 2.2. Ví dụ: cộng dồn bộ đếm

Giả sử trang sản phẩm được xem thêm ba lần. Nếu chỉ lấy giá trị cuối từ ba bản cập nhật kiểu `count = old + 1`, xử lý đồng thời sai có thể khiến bộ đếm chỉ tăng một đơn vị. Đúng hơn là biểu diễn các sự kiện dưới dạng **delta**:

```text
Sự kiện A: views:+1
Sự kiện B: views:+1
Sự kiện C: views:+1

Bộ đệm tổng hợp: views:+3
Flush: tăng bộ đếm ở nguồn thêm 3, đúng một lần
```

Điều kiện rất quan trọng là phép gộp phải **giữ nguyên ý nghĩa của từng sự kiện**. Phép cộng số nguyên cho bộ đếm thường phù hợp nếu hệ thống có thể chấp nhận độ trễ đồng bộ; phép ghi số dư ví điện tử hoặc ghi sổ kế toán thì đòi hỏi ràng buộc và tính bền vững mạnh hơn nhiều.

## 3. Gộp ghi xuất hiện ở đâu trong chiến lược cache?

Hai chiến lược thường được so sánh là **write-through** và **write-behind** (còn gọi là **write-back** trong nhiều tài liệu).

| Khía cạnh | Write-through | Write-behind / write-back |
| --- | --- | --- |
| Thời điểm ghi nguồn | Trong đường xử lý yêu cầu trước khi xác nhận thành công theo chính sách | Trễ hơn, thông qua bộ đệm và tác vụ flush |
| Độ trễ ghi mà bên gọi quan sát | Thường cao hơn do chờ nguồn | Thường thấp hơn vì trước mắt chỉ cần ghi bộ đệm/cache |
| Cơ hội gộp nhiều thay đổi | Hạn chế nếu mỗi yêu cầu phải commit riêng | Cao khi nhiều thay đổi đến cùng khóa trước lúc flush |
| Nguy cơ mất dữ liệu đã được xác nhận | Thấp hơn nếu xác nhận chỉ sau commit bền vững ở nguồn | Có nếu xác nhận trước khi nội dung đệm được lưu bền vững |
| Độ mới của nguồn dữ liệu | Nguồn được cập nhật ngay trong đường ghi | Nguồn có thể chậm hơn cache một khoảng thời gian |
| Chi phí triển khai | Tương đối đơn giản | Phải xử lý buffer, lịch flush, lỗi, retry, thứ tự, crash và giám sát |

Đây là **mô hình khái niệm**, không phải bảo đảm mặc định của một thư viện. Hệ thống có thể **batch nhưng vẫn đợi commit nguồn trước khi trả thành công**; khi đó việc batch không tự động kéo theo rủi ro xác nhận sớm. Tương tự, write-behind có thể dùng **hàng đợi bền vững**: yêu cầu được xác nhận sau khi ý định ghi đã vào log/queue bền vững, dù dữ liệu chính vẫn được đồng bộ về sau.

Sơ đồ minh họa luồng write-behind với bộ đệm trong bộ nhớ:

```mermaid
flowchart TD
    A["Ứng dụng ghi trạng thái mới"] --> B["Cập nhật cache/bộ đệm theo khóa"]
    B --> C["Trả ACK: đã nhận vào bộ đệm"]
    B --> D{"Đã đến kỳ flush?"}
    D -->|Chưa| E["Tiếp tục nhận và gộp thay đổi"]
    E --> D
    D -->|Rồi| F["Lấy snapshot/lô chờ ghi"]
    F --> G["Ghi xuống nguồn dữ liệu"]
    G --> H{"Nguồn xác nhận commit?"}
    H -->|Có| I["Đánh dấu lô đã đồng bộ"]
    H -->|Không| J["Giữ lô để thử lại / báo lỗi"]
    J --> G
```

**ACK tại bước C chỉ thể hiện "đã nhận vào bộ đệm"**, chưa có nghĩa dữ liệu đã được ghi bền vững ở nguồn. Nếu nghiệp vụ muốn báo "đã lưu an toàn", cần xác định rõ mốc commit nào thật sự được bảo đảm.

## 4. Đánh đổi: giảm số lần ghi và mở ra cửa sổ mất dữ liệu

Giả sử trong một giây có 10.000 yêu cầu cập nhật, nhưng tất cả chỉ tác động đến 200 khóa trạng thái khác nhau. Nếu không gộp và mỗi yêu cầu tương ứng một lần ghi nguồn, có thể phát sinh 10.000 lệnh. Nếu một chu kỳ flush chỉ cần ghi trạng thái cuối của mỗi khóa, trường hợp lý tưởng chỉ cần **tối đa 200 lần ghi trạng thái**.

```text
Số lệnh ghi không gộp:      10.000
Số khóa cần ghi khi flush:     200
Số lệnh giảm được:           9.800
Tỷ lệ giảm theo ví dụ:       98%
```

Các con số là minh họa. Kết quả thực tế còn phụ thuộc phân bố khóa, số chu kỳ flush, batching, lỗi/retry, chi phí kiểm tra và số thao tác thực sự ghi xuống nguồn. **Giảm số lệnh không đồng nghĩa giảm 98% tổng thời gian**.

### 4.1. Cửa sổ mất cập nhật khi crash

Xét dịch vụ cập nhật `theme` với bộ đệm chỉ nằm trong RAM và flush mỗi 5 giây:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng / RAM
    participant DB as Nguồn dữ liệu
    U->>A: Đổi theme = dark
    A-->>U: ACK (đã nhận, chưa bền vững)
    Note over A,DB: Đang chờ flush
    Note over A: Tiến trình crash trước flush
    U->>A: Đọc lại sau khi khởi động
    A->>DB: Tải theme từ nguồn
    DB-->>A: theme cũ
    A-->>U: Trả theme cũ
```

Người dùng đã thấy một phản hồi thành công, nhưng thay đổi mới chỉ tồn tại trong RAM; nếu RAM mất trước khi flush, **trạng thái cuối ở nguồn vẫn là trạng thái cũ**. Đây là **mất cập nhật do mất bộ đệm trước commit**.

Nếu flush đúng hạn và không có lỗi, các thay đổi chưa bền vững thường nằm trong khoảng từ lần commit gần nhất đến lần tiếp theo. Nhưng **5 giây không phải giới hạn mất dữ liệu được bảo đảm**: mạng chậm, nguồn quá tải, retry kéo dài và bộ đệm tồn đọng đều có thể kéo dài thời gian này.

### 4.2. Mất cập nhật dù không có sự cố hạ tầng

Giả sử hai luồng cùng xử lý bộ đếm `count = 10` theo cách *read-modify-write*:

```text
Luồng A đọc count = 10
Luồng B đọc count = 10
Luồng A chuẩn bị ghi 11
Luồng B chuẩn bị ghi 11
Luồng A ghi 11
Luồng B ghi 11

Kết quả thực tế: 11
Kết quả đúng sau hai lượt tăng: 12
```

Đây là **lost update do cạnh tranh đồng thời**. Buffer coalescing kiểu "giữ lần ghi cuối" không giải quyết được lỗi: kết quả cuối vẫn là `11`, đã làm mất một lượt tăng. Cần phép cộng nguyên tử hoặc lưu delta để cộng dồn đúng, kết hợp xử lý phát lại an toàn khi flush.

Một lỗi khác là **ghi ngược thứ tự**: lô cũ đến nguồn sau lô mới và ghi đè trạng thái mới. Với dữ liệu yêu cầu giữ thứ tự, phải bảo đảm thứ tự theo khóa hoặc dùng phiên bản/điều kiện ghi (*optimistic concurrency control*) để loại bỏ lần ghi cũ.

## 5. Điều kiện được phép gộp: hiểu ngữ nghĩa dữ liệu

Trước khi triển khai, hãy phân loại thao tác ghi:

| Loại dữ liệu | Gộp như thế nào? | Điều kiện cần kiểm tra |
| --- | --- | --- |
| Tùy chọn hiển thị, trạng thái nháp | Giữ trạng thái cuối của một khóa | Có chấp nhận mất vài giây thay đổi nếu hệ thống crash không? |
| Bộ đếm lượt xem, thống kê gần đúng | Cộng dồn delta rồi flush | Có chấp nhận sai số/tạm trễ không? Retry có thể cộng trùng không? |
| Cập nhật hồ sơ người dùng | Có thể gộp theo từng trường nếu chính sách cho phép | Các lần ghi có bị ghi đè sai, thiếu kiểm tra phiên bản hoặc làm mất chỉnh sửa độc lập không? |
| Tồn kho | Chỉ tối ưu với thiết kế giao dịch, đặt chỗ và nguồn sự thật rõ ràng | Có nguy cơ bán vượt tồn hoặc làm mất đơn vị hàng không? |
| Giao dịch thanh toán, số dư và nhật ký kiểm toán | Không bỏ sự kiện đã được xác nhận; ưu tiên ghi bền vững và tính đúng đắn | Mỗi biến động có bắt buộc được lưu, đối soát và truy vết không? |

Chỉ dùng phép "giữ giá trị cuối" khi **trạng thái trung gian thật sự không có ý nghĩa nghiệp vụ**. Nếu các thay đổi là sự kiện (`purchase`, `debit`, `reservation`) hoặc có tác động phụ, cần lưu từng sự kiện hay một biểu diễn tổng hợp **tương đương về mặt toán học và nghiệp vụ**, không đơn thuần thay bằng lệnh cuối.

Một quyết định tối ưu phải đồng thời xét:

1. **Độ trễ chấp nhận được** khi người dùng ghi và đọc lại dữ liệu.
2. **RPO** (*recovery point objective*): lượng/thời gian dữ liệu tối đa được phép mất sau sự cố. Nếu yêu cầu RPO bằng 0 cho thao tác đã xác nhận, bộ đệm RAM chưa commit bền vững là không đủ.
3. **Độ mới của nguồn dữ liệu:** hệ thống khác có thể đọc trực tiếp từ database trong lúc dữ liệu mới chỉ nằm ở cache.
4. **Bộ nhớ và tải nguồn:** bộ đệm lớn có thể giảm số lần ghi, nhưng gây áp lực bộ nhớ, tăng backlog và làm flush lâu hơn.

## 6. Thiết kế chu kỳ flush và xử lý lỗi

**Flush** là thao tác đẩy một tập thay đổi đang chờ sang nơi lưu trữ đích. Có thể kích hoạt flush khi đủ thời gian, đủ số mục, gần đạt giới hạn bộ nhớ, trước khi tắt dịch vụ có kiểm soát hoặc theo yêu cầu nghiệp vụ.

### 6.1. Chọn ngưỡng flush

| Chính sách | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Flush rất thường xuyên | Giảm thời gian tồn đọng và chênh lệch với nguồn | Ít cơ hội gộp; nhiều yêu cầu ghi nguồn |
| Flush theo chu kỳ dài | Nhiều lần cập nhật cùng khóa có thể gộp | Tăng tuổi dữ liệu bẩn và cửa sổ rủi ro |
| Flush khi đủ số mục/dung lượng | Kiểm soát kích thước bộ đệm | Có thể chờ lâu khi tải thấp |
| Kết hợp thời gian + số mục + giới hạn bộ nhớ | Cân bằng tuổi và dung lượng lô | Cần theo dõi áp lực tải và tình huống lỗi |

Ví dụ: flush khi **đủ 500 khóa bẩn hoặc sau 2 giây**, tùy điều kiện nào đến trước. Đây chỉ là cấu hình minh họa, không phải khuyến nghị áp dụng mọi hệ thống. Chu kỳ 2 giây không bảo đảm một mục đã commit trong 2 giây nếu tác vụ flush đang lỗi hoặc bị backlog.

### 6.2. Quy tắc xử lý một lô an toàn về mặt logic

Các bước dưới đây là **mã giả**, cố tình không phụ thuộc API cụ thể:

```text
onEvent(key, delta):
    if bufferOverCapacity():
        applyBackpressureOrReject()       // không nhận vô hạn
    else:
        activeBuffer.atomicAdd(key, delta)
        acknowledge("accepted_in_memory") // chưa bảo đảm durable

onFlushTrigger():
    batch = activeBuffer.swapWithEmptyAtomically()
    if batch.isEmpty():
        return

    batchId = newUniqueBatchId()
    retryBuffer.keep(batchId, batch)       // giữ đến khi commit thành công
    submitForFlush(batchId, batch)

submitForFlush(batchId, batch):
    try:
        source.applyDeltaOnce(batchId, batch) // giao dịch + chống ghi trùng
        retryBuffer.remove(batchId)           // chỉ xóa sau ACK từ nguồn
    catch transientError:
        scheduleRetryWithBackoff(batchId, batch)
```

Trong minh họa này:

- `atomicAdd` tránh mất delta khi nhiều luồng cập nhật cùng khóa.
- `swapWithEmptyAtomically` tách lô cũ để các thay đổi mới có thể tiếp tục vào bộ đệm mới; không được để hai luồng cùng lấy mất hoặc ghi lẫn các mục.
- `retryBuffer` phải giữ nguyên `batchId` khi thử lại, thay vì sinh ID mới mỗi lần retry. Nếu nguồn đã commit nhưng phản hồi ACK thất lạc, lệnh retry vẫn có thể tới lại.
- `applyDeltaOnce` **không phải API có sẵn**: đó là yêu cầu thiết kế, cần hiện thực bằng giao dịch lưu dấu `batchId` và cập nhật nguồn nguyên tử, hoặc cơ chế khử trùng lặp tương đương. Nếu không bảo đảm, retry có thể làm tăng bộ đếm hai lần.
- Cả `activeBuffer` và `retryBuffer` trong ví dụ đều ở RAM. Nếu crash, vẫn có thể mất dữ liệu đã nhận; thêm retry và chống ghi trùng **không biến RAM thành lưu trữ bền vững**.

Đoạn mã giả phù hợp nhất để diễn đạt việc **cộng dồn delta**. Với kiểu **giữ trạng thái cuối**, cần thiết kế thêm thứ tự/phiên bản theo khóa và chỉ xóa mục chờ khi phiên bản tương ứng đã commit; không được xóa nhầm một cập nhật mới đến trong lúc lô cũ đang flush.

### 6.3. Retry phải đi cùng idempotency

Một flush có thể rơi vào trạng thái: nguồn **đã commit** nhưng ứng dụng **không nhận được ACK** do mất mạng. Nếu cứ phát lại `INCREMENT count BY 3` mà không kiểm tra, bộ đếm có thể tăng thành 6. Bởi vậy:

- **Ghi trạng thái tuyệt đối** như `theme = dark` có tính lặp lại tương đối dễ xử lý, nhưng vẫn cần chống lô cũ ghi đè lô mới.
- **Ghi delta** như `views += 3` thường **không idempotent**; cần khử trùng lặp theo ID sự kiện/lô, kết hợp commit nguyên tử với cập nhật dữ liệu.
- **Ghi lô một phần** cần biết phần nào đã commit để retry đúng, hoặc chuyển sang cơ chế ghi theo giao dịch có tính nguyên tử phù hợp khả năng nguồn dữ liệu.

Giới hạn số lần retry, giãn cách tăng dần (*exponential backoff*), cảnh báo backlog và phương án xử lý lỗi kéo dài phải được xác định trước khi chạy thực tế.

## 7. Cách giảm nguy cơ mất dữ liệu

Mỗi biện pháp giải quyết một nhóm lỗi khác nhau; không có một cờ cấu hình nào tự động bảo đảm mọi yếu tố:

| Biện pháp | Rủi ro được giảm | Giới hạn |
| --- | --- | --- |
| Flush sớm hoặc theo nhiều ngưỡng | Giảm thời gian chờ và bộ đệm chưa đồng bộ | Không xóa được nguy cơ crash trước commit |
| **Durable queue / write-ahead log** trước khi ACK | Có thể phục hồi ý định ghi sau tiến trình crash | Cần định nghĩa độ bền thực tế của log, xác nhận ghi và khử trùng lặp |
| Phiên bản/điều kiện ghi theo khóa | Chống lô cũ ghi đè trạng thái mới | Cần cơ chế cấp phiên bản nhất quán qua tiến trình và lần khởi động |
| Phép toán nguyên tử hoặc gom delta đúng | Tránh mất phép tăng/giảm do cạnh tranh đồng thời | Chưa xử lý phát lại trùng nếu nguồn đã commit |
| Idempotency key / transaction | Tránh áp dụng lại lô đã commit | Phải bảo đảm kiểm tra ID và cập nhật dữ liệu trong cùng ranh giới nguyên tử |
| Backpressure và giới hạn bộ đệm | Ngăn hết RAM khi nguồn chậm hoặc không hoạt động | Có thể khiến yêu cầu bị chặn, trả lỗi hoặc tăng độ trễ |
| Giám sát tuổi lô và đối soát | Phát hiện chậm đồng bộ, sai lệch và lỗi âm thầm | Phát hiện không đồng nghĩa tự phục hồi được dữ liệu đã mất |

Nếu nghiệp vụ đòi hỏi **không mất cập nhật đã xác nhận**, một hướng thiết kế là:

```mermaid
flowchart LR
    A["Nhận thay đổi"] --> B["Ghi ý định vào log/hàng đợi bền vững"]
    B --> C{"Đã xác nhận durable?"}
    C -->|Có| D["ACK cho bên gọi"]
    C -->|Không| E["Báo lỗi / thử lại có kiểm soát"]
    D --> F["Consumer đọc log, gộp khi hợp lệ"]
    F --> G["Ghi nguồn với idempotency / kiểm soát phiên bản"]
    G --> H["Đánh dấu đã xử lý và kiểm tra tồn đọng"]
```

Trong kiến trúc này, việc xác nhận "đã nhận bền vững" dựa vào **độ bền thực tế của hàng đợi** và chính sách đồng bộ của nó. Nguồn dữ liệu vẫn có thể chưa được cập nhật ngay khi bên gọi nhận ACK, nên phải công bố rõ hợp đồng nhất quán và cách đọc dữ liệu mới nhất. Với các sự kiện phải lưu đầy đủ, log bền vững giữ **từng sự kiện**, còn bước tổng hợp chỉ là cách tối ưu lần ghi xuống đích.

## 8. Liên hệ Caffeine, Redis và Spring Cache

### 8.1. Caffeine: cache RAM nhanh nhưng không phải log bền vững

Caffeine phù hợp làm cache cục bộ trong Java, có thể giới hạn dung lượng và thiết lập thời hạn hết hạn. Ví dụ:

```java
Cache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .build();

cache.put("preferences:user-17:theme", "dark");
cache.put("preferences:user-17:theme", "system");
```

Ở mức cache, cùng một khóa giờ chứa `system`; giá trị `dark` đã bị thay thế. Nhưng hai lệnh `put` **không tự viết vào cơ sở dữ liệu**. Nếu muốn write-behind, ứng dụng vẫn phải bổ sung bộ đệm bẩn, flush worker, xử lý lỗi và chính sách bền vững. Không được giả định Caffeine tự persist khi mục bị eviction hoặc hết hạn. Nếu chỉ lưu bản thay đổi trong cache và để eviction loại bỏ trước flush, phần cập nhật chưa commit có thể mất.

### 8.2. Redis: cache dùng chung không tự đồng bộ nguồn dữ liệu

Redis cho phép nhiều phiên bản ứng dụng sử dụng chung khóa cache. Hai lệnh:

```redis
SET preferences:user-17:theme dark
SET preferences:user-17:theme system
GET preferences:user-17:theme
```

thường trả `system` sau khi cả hai lệnh `SET` thành công và không có lệnh khác sửa khóa. Tuy nhiên, **Redis nhận lệnh SET không đồng nghĩa database nguồn đã commit**. Nếu Redis đóng vai trò bộ đệm trước nguồn, hệ thống cần một quy trình flush riêng.

Redis có các chế độ lưu trữ như RDB và AOF với mức độ bền khác nhau tùy cấu hình; chúng liên quan đến **khả năng khôi phục dữ liệu bên trong Redis**, không tự bảo đảm đã cập nhật nguồn nghiệp vụ. Redis Streams có thể tham gia kiến trúc hàng đợi sự kiện, nhưng vẫn phải thiết kế ACK consumer, phát lại, khử trùng lặp và độ bền thực tế của hệ thống lưu trữ.

### 8.3. Spring Cache: chú thích cache không tạo hàng đợi write-behind

Spring Cache cung cấp các thao tác trừu tượng như `@Cacheable`, `@CachePut` và `@CacheEvict`. Ví dụ:

```java
@CachePut(cacheNames = "userThemes", key = "#userId")
public String updateCachedTheme(String userId, String theme) {
    return theme;
}
```

Trong một cấu hình Spring Cache phù hợp, phương thức trên đặt kết quả trả về vào cache ứng với `userId` khi lời gọi được interceptor xử lý. **Nó không tự ghi vào database**, không tự batch, cũng không bảo đảm các lần cập nhật đã được lưu bền vững. Cơ chế save xuống repository, transaction và write-behind phải được thiết kế cụ thể.

Nếu dùng Spring Cache cùng Redis hoặc Caffeine, tính đúng đắn còn phụ thuộc provider, TTL/eviction, cách tuần tự hóa, cách gọi phương thức qua proxy và chính sách vô hiệu hóa. Cần tránh nhầm lẫn **"đã cập nhật cache"** với **"đã cập nhật dữ liệu nguồn"**.

## 9. Đo hiệu quả vận hành và phát hiện rủi ro

Để đánh giá cơ chế gộp ghi, cần đo cả **lợi ích giảm tải** lẫn **mức độ tồn đọng/rủi ro**:

| Chỉ số | Ý nghĩa |
| --- | --- |
| `incoming_write_events_per_second` | Lưu lượng thay đổi đi vào trước khi gộp |
| `source_write_operations_per_second` | Số thao tác thực sự ghi tới nguồn |
| **Coalescing ratio** | Phần lệnh có thể tránh nhờ gộp: `1 − source_writes / incoming_writes`, chỉ phù hợp khi hai đại lượng đo tương ứng |
| `pending_keys` / `pending_events` | Số khóa hoặc sự kiện chưa đồng bộ |
| `oldest_pending_age_seconds` | Tuổi của thay đổi chờ lâu nhất; đặc biệt hữu ích khi nguồn lỗi |
| `flush_batch_size`, `flush_latency` | Kích thước lô và thời gian flush (nên xem cả p95/p99) |
| `flush_failures`, `retry_count` | Mức độ thất bại và phát lại |
| `buffer_memory_bytes` / `backpressure_count` | Áp lực RAM và tần suất bị giới hạn |
| `source_cache_divergence` | Mức chênh lệch giữa cache và nguồn theo phép kiểm tra phù hợp |

Ví dụ, 12.000 lượt thay đổi đầu vào được gộp thành 1.200 lệnh ghi nguồn trong cùng cửa sổ đo và cùng loại công việc thì tỷ lệ giảm số lệnh là `1 − 1.200 / 12.000 = 90%`. Nhưng nếu `oldest_pending_age_seconds` tăng liên tục từ 2 giây lên 40 giây, thành công về số lệnh ghi có thể đang che giấu **flush bị tụt hậu**. Cần cảnh báo khi tuổi mục chờ, kích thước bộ đệm hoặc tỷ lệ lỗi vượt ngưỡng nghiệp vụ.

Khi thử nghiệm, có thể chạy tải cập nhật lặp lại trên cùng khóa rồi so sánh số ghi nguồn, độ trễ xác nhận và backlog ở nhiều chu kỳ flush. Sau đó thử các lỗi có kiểm soát: dừng tiến trình **trước flush**, cắt kết nối **sau khi nguồn commit nhưng trước ACK**, làm nguồn chậm và để hai luồng ghi cạnh tranh cùng khóa. Mỗi tình huống cần có kỳ vọng rõ về dữ liệu cuối, số lần áp dụng và khả năng khôi phục.

## 10. Bài tập tình huống

**Tình huống A — Tùy chọn giao diện.** Một người dùng đổi theme 8 lần trong 1 giây. Hệ thống chỉ cần giữ lựa chọn cuối cùng; RPO cho thay đổi giao diện có thể chấp nhận vài giây. Bạn có thể gộp theo `userId`, chỉ flush giá trị cuối và theo dõi tuổi mục chờ. Phải nói rõ với người dùng rằng phản hồi "đã nhận" có thể chưa đồng nghĩa "đã lưu bền vững".

**Tình huống B — Lượt xem sản phẩm.** Có 1.000 lượt xem cùng một sản phẩm trong 1 giây. Gộp bằng `delta = +1000` có thể giảm ghi nguồn mạnh; nhưng cần cộng nguyên tử khi ghi vào buffer và bảo vệ lần retry bằng `batchId` nếu không muốn cộng đôi. Nếu chấp nhận số liệu gần đúng, yêu cầu độ bền có thể nhẹ hơn; nếu dùng làm thanh toán quảng cáo, yêu cầu đối soát có thể chặt chẽ hơn.

**Tình huống C — Trừ tồn kho.** Hai khách cùng mua một sản phẩm khi còn đúng một đơn vị. Không được giải quyết bằng cách ghi đè trạng thái cuối trong RAM: hai yêu cầu có thể đều được xác nhận, trong khi nguồn chỉ ghi nhận một lần thay đổi. Cần giao dịch hoặc thao tác đặt giữ hàng có kiểm soát đồng thời tại nguồn sự thật; cache chủ yếu hỗ trợ tăng tốc đọc và phải được cập nhật/vô hiệu hóa phù hợp.

### Câu hỏi tự kiểm tra

1. Nếu ba thao tác ghi `A → B → C` xảy ra cùng khóa trước flush, khi nào chỉ ghi `C` là hợp lệ?
2. Tại sao tăng bộ đếm ba lần lại không nên tối ưu bằng cách giữ kết quả cuối của ba thao tác `old + 1` nếu việc đọc/ghi có cạnh tranh đồng thời?
3. Một buffer flush mỗi 2 giây có bảo đảm không mất dữ liệu quá 2 giây khi nguồn lỗi kéo dài không?
4. Vì sao retry một lô `views += 100` có thể làm sai số liệu, và cần điều kiện gì để retry an toàn?
5. Sau khi gọi `cache.put()` của Caffeine hoặc `SET` của Redis thành công, có thể kết luận bản ghi trong database nguồn đã thay đổi không?

**Gợi ý trả lời:** (1) Khi nghiệp vụ chỉ quan tâm trạng thái cuối và thứ tự đã được kiểm soát. (2) Hai luồng có thể cùng đọc một giá trị cũ và ghi đè mất một lượt tăng; cần cộng delta nguyên tử hoặc thao tác tương đương. (3) Không; flush lỗi/backlog có thể kéo dài vô hạn nếu không được xử lý. (4) Lệnh cộng không idempotent; cần ID lô/sự kiện và cơ chế áp dụng đúng một lần về mặt hiệu ứng, thường dùng kiểm tra trùng trong cùng giao dịch ghi. (5) Không; cập nhật cache và commit nguồn là hai việc khác nhau.

Gộp ghi là cách giảm chi phí **khi các thay đổi có thể được kết hợp đúng về mặt nghiệp vụ**. Mỗi lựa chọn phải đi kèm một cam kết rõ ràng về thời điểm ACK, nơi dữ liệu đã được lưu bền vững, thời gian chậm đồng bộ và cách phục hồi sau lỗi. Hiệu quả chỉ thật sự có ý nghĩa khi số lệnh ghi giảm mà vẫn đáp ứng yêu cầu về tính đúng đắn, độ mới và khả năng khôi phục.
