# Ngữ nghĩa dữ liệu, lỗi, hủy và đóng kênh

## 1. Bốn loại sự kiện quyết định một pipeline chạy đúng hay sai

Trong **Dataflow Programming**, các tác vụ nối nhau bằng quan hệ phụ thuộc được biểu diễn trên đồ thị. Một cạnh có thể mang giá trị, đại diện cho một kết quả bất đồng bộ hoặc chuyên chở nhiều phần tử trong một luồng. Khi thiết kế pipeline, điều quan trọng không chỉ là "giá trị nào đi tới nút tiếp theo", mà còn là "điều gì xảy ra nếu không còn giá trị, nếu một bước thất bại hoặc nếu bên nhận không muốn xử lý tiếp".

Ta cần phân biệt bốn nhóm sự kiện:

| Sự kiện | Ý nghĩa ở mức hợp đồng | Ví dụ |
|---|---|---|
| **Dữ liệu** (*data/value*) | Có một phần tử hay kết quả hợp lệ để xử lý | `Price(orderId=O-12, amount=120000)` |
| **Lỗi** (*error/failure*) | Không thể hoàn tất bình thường theo hợp đồng hiện tại | Dịch vụ kho timeout; parse payload thất bại |
| **Hủy** (*cancellation*) | Một bên yêu cầu ngừng công việc hoặc ngừng nhận thêm dữ liệu | Người dùng đóng trang; subscriber gọi `cancel()` |
| **Hoàn tất/đóng kênh** (*completion/close*) | Nguồn báo sẽ không còn dữ liệu mới trên kênh đó | Đã đọc hết file; publisher phát `onComplete()` |

Những sự kiện này **không phải lúc nào cũng cùng một loại đối tượng trong code**. Trong Reactive Streams, dữ liệu thường đến qua `onNext`, còn `onError` và `onComplete` là tín hiệu kết thúc của một subscription. Hủy là hành động gửi lên `Subscription`, không phải một tín hiệu kết thúc bắt buộc gửi từ publisher xuống. Với `CompletableFuture`, một tác vụ có thể hoàn tất với giá trị, hoàn tất ngoại lệ hoặc bị hủy; không có "kênh" nhiều phần tử để đóng như một stream.

Học xong bài này, bạn phải mô tả được hành vi từ lúc dữ liệu đi vào đồ thị đến khi mọi nhánh cần thiết kết thúc, kể cả trường hợp lỗi, timeout, hủy và producer đóng nguồn. Đây là nền tảng để ghép luồng, quản lý backpressure và xây dựng tác vụ phân tán có khả năng phục hồi.

## 2. Đặt hợp đồng lên từng cạnh của đồ thị

Giả sử hệ thống xử lý yêu cầu báo giá:

```mermaid
flowchart LR
    I[Order request] --> V[Validate]
    V --> P[Fetch price]
    V --> S[Fetch stock]
    P --> J[Join by orderId]
    S --> J
    J --> C[Calculate quote]
    C --> O[Persist result]
```

Để đồ thị có thể thực thi an toàn, mỗi cạnh cần một hợp đồng tối thiểu:

1. **Kiểu dữ liệu:** cạnh mang `Order`, `Price`, `Stock` hay `Quote`? Giá trị có được phép vắng mặt hoặc `null` không?
2. **Quan hệ tương quan:** `Price` và `Stock` được ghép theo `orderId`, phiên bản hay cửa sổ thời gian nào?
3. **Số lượng và thứ tự:** đây là một kết quả duy nhất hay nhiều phần tử; thứ tự có được bảo đảm không?
4. **Quy tắc lỗi:** lỗi sẽ dừng toàn pipeline, chỉ dừng một nhánh hay chuyển thành kết quả nghiệp vụ có cấu trúc?
5. **Quy tắc hủy:** ai có quyền hủy, hủy lan đến đâu, tài nguyên nào cần giải phóng?
6. **Quy tắc hoàn tất:** kênh đóng lúc nào, có phải xử lý hết dữ liệu đang chờ và có cần xác nhận ghi bền vững không?

Ví dụ, nếu `Fetch stock` lỗi, nút `Calculate quote` không được tự thay tồn kho bằng `0` rồi phát báo giá như thể dữ liệu hợp lệ. Còn khi `Stock(O-12)` chưa đến, nút `Join` vẫn đang **chờ dữ liệu**; đó chưa chắc đã là lỗi. Mọi hệ thống phải xác định rõ thời điểm biến sự chờ đợi thành timeout.

### 2.1. Data plane và control plane trong cùng đồ thị

Một cách hữu ích để đọc pipeline là tách **nội dung** khỏi **tín hiệu điều khiển vòng đời**:

```text
Data:      onNext(Price) ---> transform ---> onNext(Quote)
Control:   request(n), cancel(), onError(error), onComplete()
```

Đây là cách phân loại để suy nghĩ, không có nghĩa mọi framework đều xây hai mạng kết nối riêng. `onError` có thể được chuyển thành dữ liệu kiểu `Result`, nhưng đó là **quyết định của ứng dụng**. Ngược lại, một đối tượng dữ liệu có thuộc tính `status="ERROR"` vẫn chỉ là phần tử dữ liệu nếu giao thức chưa phát tín hiệu kết thúc lỗi.

## 3. Ngữ nghĩa của dữ liệu: giá trị, thời điểm, thứ tự và tính sở hữu

### 3.1. Dữ liệu đến không đồng nghĩa nút đã thực thi

Ví dụ một nút `Join` cần đủ `Price(k)` và `Stock(k)`:

```text
T0: Price(O-12) đến           -> lưu/chờ Stock(O-12)
T1: Stock(O-13) đến           -> lưu/chờ Price(O-13)
T2: Stock(O-12) đến           -> Join(O-12) sẵn sàng
T3: Price(O-13) đến           -> Join(O-13) sẵn sàng
```

Nút chỉ có quyền phát `Quote(O-12)` sau khi nhận **đủ phần tử cùng khóa**. Việc trở nên sẵn sàng còn khác việc được scheduler thực thi ngay: một tác vụ có thể ở queue do giới hạn worker hoặc downstream chưa còn capacity. Nếu một kênh đã đóng mà vẫn còn bản ghi `Price(O-99)` thiếu `Stock(O-99)`, cách xử lý bản ghi dở dang phải có hợp đồng rõ ràng: báo lỗi, phát kết quả "không đầy đủ", hết hạn, hoặc loại bỏ có ghi nhận.

### 3.2. Đừng tự suy ra tính đúng một lần hay thứ tự toàn cục

| Đặc tính | Có thể dựa vào điều gì? | Không nên tự giả định |
|---|---|---|
| Thứ tự phần tử | Hợp đồng của kênh/operator và phạm vi khóa/partition | Mọi nguồn độc lập có một thứ tự chung |
| Duplicate | Idempotency/deduplication ở tầng thiết kế | Mỗi `onNext` ứng với một giao dịch duy nhất |
| Dữ liệu dùng chung | Giá trị bất biến hoặc quản lý sở hữu/đồng bộ | Mọi thread có thể sửa object mà không race |
| Giá trị thiếu | Kiểu `Optional`, `Result`, event loại riêng, hoặc quy tắc timeout | `null` luôn có nghĩa "kênh kết thúc" |
| Acknowledgment | Commit/ack của kênh hoặc storage cụ thể | Callback đã chạy nghĩa là dữ liệu đã được lưu bền vững |

Trong một pipeline bất đồng bộ, ưu tiên truyền **giá trị bất biến** để giảm lỗi do nhiều firing cùng tham chiếu dữ liệu đang bị sửa. Nếu có state dùng chung, phải định nghĩa rõ ai được cập nhật, mức đồng bộ và phạm vi thứ tự. Dữ liệu đến từ nhiều partition có thể được xử lý đồng thời, dù từng partition vẫn giữ thứ tự riêng.

### 3.3. Một nút có thể phát 0, 1 hoặc nhiều phần tử

- `map(x)` thường tạo một phần tử cho mỗi phần tử hợp lệ.
- `filter(x)` có thể không tạo phần tử nào nếu predicate sai.
- `flatMap(x)` có thể tạo nhiều phần tử; thứ tự giữa các nhánh bất đồng bộ phụ thuộc operator.
- `aggregate(x)` có thể chỉ cập nhật state cho tới khi đạt một điều kiện phát dữ liệu.
- Một thao tác không thành công có thể phát **tín hiệu lỗi** thay vì phát dữ liệu thành công.

Vì vậy, **không phát phần tử** không tự đồng nghĩa với **đã đóng kênh**. `filter` bỏ qua một phần tử không phải `onComplete`; một cửa sổ chưa đủ dữ liệu có thể tiếp tục chờ; một source vô hạn có thể không bao giờ chủ động kết thúc.

## 4. Ngữ nghĩa lỗi: phần tử lỗi và tín hiệu lỗi là hai lựa chọn khác nhau

Lỗi có thể xuất hiện ở bất kỳ nút nào: parse thất bại, lỗi I/O, dữ liệu không hợp lệ, timeout, quá tải, lỗi code, hoặc lỗi khi xuất output. Có hai mô hình phổ biến để biểu diễn:

**Lỗi làm kết thúc phép tính hoặc luồng:** `CompletableFuture` hoàn tất ngoại lệ; một subscription Reactive Streams nhận `onError`. Bên nhận không tiếp tục xử lý các phần tử trên subscription đã kết thúc lỗi.

**Lỗi được đưa vào miền dữ liệu:** mỗi phần tử có dạng `Success(value)` hoặc `Failure(reason)`; pipeline vẫn tiếp tục xử lý phần tử sau. Cách này thích hợp cho lỗi nghiệp vụ hoặc xử lý nhiều bản ghi độc lập, nếu ứng dụng xác định rõ lỗi nào có thể chịu đựng.

```text
Mô hình terminal error:
  record A -> transform -> onNext(A')
  record B -> transform -> onError(B failed) -> stream dừng

Mô hình error-as-data:
  record A -> Success(A')
  record B -> Failure(validation)
  record C -> Success(C')       -> stream tiếp tục
```

Ví dụ, một file chứa 10.000 dòng có thể cho phép dòng dữ liệu xấu trở thành `ValidationFailure(lineNo, cause)` để tổng hợp lỗi cuối cùng. Nhưng khi kết nối database mất và không thể lấy thêm dữ liệu, phát lỗi terminal thường diễn đạt tình trạng chính xác hơn việc tạo hàng loạt bản ghi giả.

### 4.1. Phân loại lỗi để đặt chính sách phù hợp

| Loại lỗi | Ví dụ | Phản ứng thường hợp lý |
|---|---|---|
| Lỗi nghiệp vụ dự kiến | Đơn hàng không đủ tồn kho | Trả kết quả nghiệp vụ có cấu trúc; không retry tự động |
| Lỗi dữ liệu của một bản ghi | JSON thiếu field trong batch | Quarantine/dead-letter bản ghi, tiếp tục nếu policy cho phép |
| Lỗi phụ thuộc tạm thời | HTTP 503, mất kết nối ngắn hạn | Retry có giới hạn, backoff, deadline, idempotency |
| Lỗi lập trình | `NullPointerException`, invariant bị vi phạm | Fail và quan sát; không che bằng giá trị mặc định |
| Quá tải | Queue đầy hoặc bị giới hạn concurrency | Điều tiết, từ chối có tín hiệu rõ ràng, hoặc retry có kiểm soát |
| Timeout | Upstream không trả đúng hạn | Kết thúc yêu cầu/nhánh theo deadline; cleanup tài nguyên |

Một giá trị dự phòng chỉ đúng nếu nghiệp vụ **chấp nhận** nó: ví dụ giá gần nhất có thể phù hợp để hiển thị ước lượng, nhưng không được dùng làm giá tính tiền nếu chính sách yêu cầu giá hiện hành. Phải ghi nhận rằng kết quả đến từ fallback.

### 4.2. Lỗi lan qua fan-in và fan-out

```mermaid
flowchart TD
    A[Validated order] --> P[Fetch price]
    A --> S[Fetch stock]
    P --> J[Join]
    S --> J
    J --> C[Calculate]
    S -. Failure .-> E[Failure policy]
    E -. Propagate .-> X[Request fails]
    E -. Optional policy .-> F[Explicit fallback]
```

Khi `Fetch stock` thất bại, `Join` không thể tính bằng tập input cần thiết. Chính sách có thể là cho toàn yêu cầu thất bại, biến lỗi thành kết quả riêng hoặc chạy fallback được thiết kế sẵn. Nếu nhánh `Fetch price` vẫn chạy, cần quyết định nó được để hoàn thành, bị yêu cầu hủy hay dùng kết quả cho mục đích khác. **Một nhánh lỗi không tự động bảo đảm mọi nhánh song song được dừng ngay.**

Trong `CompletableFuture`, `thenCombine` chỉ gọi hàm hợp khi cả hai kết quả hoàn tất bình thường; nếu một nhánh lỗi, kết quả phụ thuộc hoàn tất ngoại lệ. Nhưng không nên dựa vào giả định mọi phiên bản fan-in đều **fail-fast** ngay ở thời điểm lỗi đầu tiên. `allOf` báo kết quả sau khi các future thành phần đều hoàn tất; để triển khai hủy sớm, cần một chính sách riêng và quản lý tác vụ thật sự còn đang chạy.

Nếu hai nhánh cùng thất bại, framework có thể chỉ bộc lộ một lỗi chính hoặc gói nhiều lỗi dưới dạng tổng hợp. Hãy giữ correlation ID và log của từng stage, tránh dựa vào "lỗi đầu tiên nhìn thấy" để kết luận duy nhất nguyên nhân gốc.

## 5. Ngữ nghĩa hủy: yêu cầu ngừng công việc, không phải phép tua ngược

**Cancellation** thường bắt đầu từ phía không còn nhu cầu nhận kết quả: một HTTP client ngắt kết nối, người dùng hủy tác vụ, downstream bị đóng, hoặc toàn request đã hết deadline. Hủy là một **quyết định điều khiển vòng đời**; nó không mặc nhiên có khả năng thu hồi mọi tác dụng đã xảy ra.

Xét các thời điểm có thể hủy:

| Thời điểm | Hành vi có thể thực hiện | Điều cần kiểm tra |
|---|---|---|
| Chưa có đủ input | Xóa pending state, giải phóng buffer | Có bỏ sót phần tử đã nhận không? |
| Đang chờ scheduler | Gỡ task khỏi queue nếu runtime hỗ trợ | Task đã bắt đầu chạy đồng thời chưa? |
| Đang tính CPU | Hợp tác kiểm tra cờ hủy hoặc interrupt nếu API hỗ trợ | Có đoạn tính không thể dừng ngay không? |
| Đang gọi I/O | Gửi tín hiệu hủy/đóng request theo client I/O | Future bị hủy có làm socket/DB call dừng thật không? |
| Đã thực hiện side effect | Cần bù trừ hoặc thiết kế idempotency, transaction | Có thể đã lưu tiền/bản ghi dù bên gọi thấy "hủy" |
| Đã phát một số output | Chỉ ngừng output về sau khi hủy có hiệu lực | Output trước đó đã được tiêu thụ/chấp nhận chưa? |

### 5.1. Hủy và timeout không tương đương

Timeout là **điều kiện thời hạn**: sau một khoảng hoặc tới một deadline, hệ thống quyết định yêu cầu không còn hợp lệ. Hủy là **tác động** muốn ngừng xử lý. Một timeout có thể kích hoạt hủy, nhưng nếu client I/O không hỗ trợ hoặc tác vụ đã commit side effect, công việc ở tầng dưới vẫn có thể tiếp tục.

Với Java `CompletableFuture`:

- `cancel(boolean mayInterruptIfRunning)` làm future hoàn tất với `CancellationException` nếu hủy thành công. Với triển khai `CompletableFuture`, đối số `mayInterruptIfRunning` **không ngắt thread thực thi công việc**.
- `orTimeout(duration, unit)` làm future hoàn tất ngoại lệ với `TimeoutException` nếu chưa xong khi tới hạn; nó **không mặc nhiên hủy I/O** đã bắt đầu.
- Hủy một future downstream không tự bảo đảm mọi upstream, nhánh anh em hoặc yêu cầu HTTP/database đều bị hủy. Cần thiết kế propagation và sở hữu resource riêng.

Trong `Flow`, subscriber gọi `Subscription.cancel()` để báo không muốn nhận thêm dữ liệu từ subscription đó. Đây **không phải** lời yêu cầu publisher phải gửi `onComplete` hay `onError`; một số callback đã đang chạy có thể hoàn thành do race. Hệ thống cần coi hủy là hành động idempotent về ý nghĩa và chuẩn bị cho việc tín hiệu hủy đến muộn.

### 5.2. Hủy một nhánh fan-out không đồng nghĩa hủy nguồn dùng chung

```text
                    -> Fraud-check subscriber [cancel]
Order event source -+
                    -> Audit subscriber       [still active]
```

Nếu nguồn được chia sẻ cho nhiều nhánh, việc một nhánh bỏ đăng ký không nhất thiết dừng nguồn hoặc ảnh hưởng nhánh còn lại. Quy tắc dừng nguồn cần được xác định theo **ownership**: khi không còn subscriber nào, khi request cha bị hủy, khi nguồn hết dữ liệu hay khi lỗi toàn cục? Một cơ chế hủy sai phạm vi có thể làm mất dữ liệu của người tiêu thụ khác.

## 6. Ngữ nghĩa đóng kênh: EOF, completion và error termination

Đối với **luồng hữu hạn**, nguồn có thể cho biết mình đã phát xong. Đó là một sự kiện điều khiển tách biệt với phần tử dữ liệu cuối cùng. Trong Reactive Streams, sau khi subscriber được đăng ký, một chuỗi tín hiệu hợp lệ về mặt hình thức thường là:

```text
onSubscribe(subscription)
onNext(item-1)
onNext(item-2)
...
onComplete()                 // hoàn tất bình thường
```

Hoặc:

```text
onSubscribe(subscription)
onNext(item-1)
...
onError(cause)               // kết thúc bất thường
```

`onComplete` và `onError` là **hai tín hiệu kết thúc loại trừ nhau cho một subscription**. Sau tín hiệu terminal, không được phát thêm `onNext`, `onComplete` hoặc `onError` đến subscriber đó. Một subscriber có thể nhận `onComplete` dù chưa nhận phần tử nào. Trong Reactive Streams, tín hiệu terminal không cần có một `request(n)` mới để được gửi.

```mermaid
stateDiagram-v2
    [*] --> OPEN: onSubscribe
    OPEN --> OPEN: onNext khi có demand
    OPEN --> COMPLETED: onComplete
    OPEN --> ERRORED: onError
    OPEN --> CANCELLED: subscriber cancel
    COMPLETED --> [*]
    ERRORED --> [*]
    CANCELLED --> [*]
```

Biểu đồ là cách nhìn **ở ranh giới một subscription**. Nó giản lược các callback đang xử lý và race giữa cancel/terminal. Đặc biệt, `CANCELLED` là trạng thái do bên nhận yêu cầu, **không phải tín hiệu terminal thứ ba** trong giao thức `onNext`/`onError`/`onComplete`.

### 6.1. “Đóng để không nhận thêm” và “đã xử lý xong” là hai mốc khác nhau

Nhiều hệ thống có ít nhất ba thời điểm:

```text
Producer stops accepting new items
        |
        v
Queue/buffer drains (pending data processed according to policy)
        |
        v
Downstream observes normal completion
```

Nếu muốn **graceful shutdown**, cần ngừng nhận thêm đầu vào, xử lý/xác nhận lượng đang chờ theo deadline rồi mới phát hoàn tất cho downstream. Nhưng không phải mọi API `close()` đều tự thực hiện đầy đủ một quy trình drain cộng commit bền vững. Chỉ có thể biết chính xác bằng hợp đồng API tương ứng. Việc callback `onNext` đã chạy **không bảo đảm** dữ liệu đã được commit vào database hoặc đã được broker xác nhận.

Khi hệ thống bị dừng cưỡng bức hoặc `closeExceptionally`, một phần dữ liệu còn trong buffer có thể không được giao tiếp. Nếu ứng dụng đòi không mất dữ liệu, cần storage bền vững, checkpoint/ack và chiến lược recovery thay vì chỉ dựa vào closure của object trong bộ nhớ.

### 6.2. Đóng kênh khác hủy và khác gửi giá trị sentinel

| Cơ chế | Ai thường chủ động? | Điều downstream hiểu | Ghi chú |
|---|---|---|---|
| `onComplete` | Publisher | Không còn phần tử mới; kết thúc bình thường | Terminal của subscription |
| `onError` | Publisher/runtime | Kết thúc bất thường kèm nguyên nhân | Terminal của subscription |
| `Subscription.cancel()` | Subscriber | Yêu cầu dừng nhận/giải phóng nguồn liên quan | Không bắt buộc sinh terminal callback |
| Đóng file/stream/queue cụ thể | Resource owner | Phụ thuộc hợp đồng API | Có thể có bước drain, EOF hoặc lỗi |
| Sentinel, ví dụ `END_MARKER` | Producer ở tầng ứng dụng | Một **giá trị** có ý nghĩa kết thúc theo quy ước | Phải tránh va chạm dữ liệu thật; không tự là terminal giao thức |

Trong các giao thức message broker dài hạn, không nên đồng nhất **kết thúc một đợt dữ liệu** với **đóng toàn bộ topic/queue**. Một consumer có thể tạm dừng hoặc ngừng nhận message mà dữ liệu trên broker vẫn tiếp tục tồn tại. Nếu nghiệp vụ cần "đã xong batch", nên truyền một event điều khiển có kiểu và khóa rõ ràng hoặc quản lý ranh giới batch ở tầng xử lý.

## 7. Hợp đồng tín hiệu của Java Reactive Streams (`Flow`)

Java cung cấp các interface `java.util.concurrent.Flow.Publisher`, `Subscriber`, `Subscription` và `Processor`. Với mỗi subscription, những điểm cốt lõi là:

1. Subscriber nhận `onSubscribe(subscription)` trước các tín hiệu phần tử hoặc terminal; hợp đồng quy định `onSubscribe` một lần cho subscription.
2. Subscriber gửi nhu cầu qua `request(n)` với `n > 0`. Publisher không được gửi số phần tử `onNext` vượt tổng demand chưa sử dụng; gửi `request(0)` hoặc số âm là vi phạm giao thức và phải được xử lý lỗi theo hợp đồng.
3. `onNext(item)` chuyển **dữ liệu**. Với Flow/Reactive Streams, `item` không được là `null`; nếu cần biểu diễn thiếu giá trị, dùng kiểu dữ liệu tường minh.
4. `onError(throwable)` và `onComplete()` là tín hiệu terminal. Trong cùng một subscription, callback signal phải được tuần tự hóa: không được đồng thời gọi chồng các signal lên cùng subscriber.
5. `cancel()` là hành động điều khiển của subscriber; không được kỳ vọng publisher phát tiếp `onComplete` chỉ vì đã hủy.
6. Publisher có thể giữ buffer hoặc dùng executor; demand giới hạn phát xuống subscriber nhưng **không tự chặn được nguồn bên ngoài** nếu nguồn không hỗ trợ điều tiết.

### 7.1. Ví dụ Java 17 chạy được: complete, error và cancel

Chương trình sau dùng `SubmissionPublisher<Integer>` của JDK, minh họa riêng ba đường kết thúc. Biến `done` giúp `main` đợi tín hiệu quan sát tương ứng; với nhánh hủy, subscriber tự giải phóng latch vì **không chờ** `onComplete`/`onError` sau `cancel()`.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowTerminationDemo {
    enum Mode { COMPLETE, ERROR, CANCEL }

    static void run(Mode mode) throws InterruptedException {
        CountDownLatch done = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> publisher = new SubmissionPublisher<>()) {
            publisher.subscribe(new Flow.Subscriber<>() {
                private Flow.Subscription subscription;
                private int seen;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    subscription = s;
                    s.request(1); // Chỉ yêu cầu một phần tử ban đầu.
                }

                @Override
                public void onNext(Integer value) {
                    System.out.println(mode + " data: " + value);
                    seen++;

                    if (mode == Mode.CANCEL && seen == 2) {
                        subscription.cancel();
                        System.out.println(mode + " subscriber cancelled");
                        done.countDown(); // Cancel không đòi terminal callback.
                    } else {
                        subscription.request(1);
                    }
                }

                @Override
                public void onError(Throwable failure) {
                    System.out.println(mode + " error: " + failure.getMessage());
                    done.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println(mode + " complete");
                    done.countDown();
                }
            });

            for (int i = 1; i <= 4; i++) {
                publisher.submit(i);
            }

            if (mode == Mode.ERROR) {
                publisher.closeExceptionally(
                    new IllegalStateException("Source unavailable"));
            } else {
                publisher.close(); // Báo hoàn tất bình thường cho subscriber còn hoạt động.
            }

            if (!done.await(3, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Timed out awaiting observation");
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        run(Mode.COMPLETE);
        run(Mode.ERROR);
        run(Mode.CANCEL);
    }
}
```

Lưu file `FlowTerminationDemo.java`, biên dịch `javac FlowTerminationDemo.java`, rồi chạy `java FlowTerminationDemo`. Với `COMPLETE`, ta kỳ vọng những phần tử được phát và tín hiệu `complete`. Với `ERROR`, ta nhận `error` và **không nhận** `complete`; `closeExceptionally` có thể làm các phần tử đang đệm chưa được chuyển hết. Với `CANCEL`, sau hai phần tử, subscriber yêu cầu hủy; không có yêu cầu nào buộc publisher phải gọi terminal callback cho subscriber đã hủy. Đây là minh họa hành vi tín hiệu, không phải bằng chứng hệ thống đã chống mất dữ liệu khi dừng đột ngột.

Thứ tự phần tử trên một subscription được bảo vệ theo hợp đồng phát và xử lý của publisher, nhưng **thời điểm callback** vẫn do executor và lịch chạy quyết định. Một publisher khác, một operator ghép nhiều nguồn, hoặc một hệ thống phân tán có thể đưa ra chính sách thứ tự và buffer khác.

## 8. Cùng vấn đề trong `CompletableFuture`

`CompletableFuture<T>` không có luồng nhiều phần tử. Nó có **một kết quả kết thúc** thuộc một trong các nhóm: hoàn tất bình thường với `T`, hoàn tất ngoại lệ, hoặc hủy. Future có thể có nhiều dependent stages; chúng nhận kết quả của future nguồn theo quy tắc hợp thành.

| Cơ chế | Ý nghĩa | Chi tiết dễ nhầm |
|---|---|---|
| `complete(value)` | Cố hoàn tất với một giá trị | Không thay đổi future đã hoàn tất trước đó |
| `completeExceptionally(error)` | Cố hoàn tất bằng lỗi | Lỗi được truyền qua dependent stage nếu không recover |
| `cancel(...)` | Cố hủy future | Không đảm bảo ngắt công việc đang thực thi |
| `thenApply(fn)` | Biến đổi kết quả bình thường | Không chạy `fn` nếu upstream thất bại |
| `thenCompose(fn)` | Nối một phép tính trả về stage khác | Dùng để biểu diễn phụ thuộc bất đồng bộ |
| `thenCombine(other, fn)` | Ghép hai kết quả bình thường | Không gọi `fn` nếu thiếu một kết quả thành công |
| `whenComplete(fn)` | Quan sát kết quả/lỗi | Không được dùng như cơ chế tự động hồi phục |
| `handle(fn)` | Tạo kết quả mới từ giá trị hoặc lỗi | Có thể biến lỗi thành kết quả bình thường |
| `exceptionally(fn)` | Phục hồi khi exceptional completion | Chỉ fallback nếu hợp đồng nghiệp vụ cho phép |
| `orTimeout(...)` | Đặt hạn cho future | Không đảm bảo dừng I/O nguồn |

Đoạn mã dưới đây thể hiện một kết quả thành công và một kết quả lỗi; các lambda thực thi theo completion của future, không có khái niệm `close()` giống stream:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public class FutureTerminationDemo {
    public static void main(String[] args) {
        CompletableFuture<Integer> price =
            CompletableFuture.completedFuture(120_000);
        CompletableFuture<Integer> quantity =
            CompletableFuture.completedFuture(2);

        CompletableFuture<Integer> total = price.thenCombine(
            quantity, Math::multiplyExact);

        total.whenComplete((value, error) -> {
            if (error == null) {
                System.out.println("Success: " + value);
            } else {
                System.out.println("Failure: " + error);
            }
        }).join();

        CompletableFuture<Integer> failed = new CompletableFuture<>();
        CompletableFuture<Integer> dependent =
            failed.thenApply(value -> value * 2);
        failed.completeExceptionally(new IllegalStateException("No price"));

        try {
            dependent.join();
        } catch (CompletionException e) {
            System.out.println("Dependent failed: " + e.getCause());
        }
    }
}
```

Chương trình in kết quả `240000` và thông báo lỗi của dependent stage. Khi `failed` hoàn tất ngoại lệ, `thenApply` **không chạy phép nhân**. Muốn biến lỗi thành một giá trị nghiệp vụ, phải chọn rõ một `handle` hoặc `exceptionally` phù hợp; không được tự thay mọi lỗi bằng `0` vì `0` có thể là dữ liệu hợp lệ nhưng gây kết luận sai.

`CompletableFuture` không chứa khái niệm "đóng kênh sau phần tử cuối" bởi nó không đại diện cho dòng phần tử. Hoàn tất future là điểm kết thúc của **một phép tính**. Nếu cần xử lý luồng liên tục và yêu cầu backpressure theo nhu cầu nhận từng phần tử, dùng API stream có hợp đồng demand như `Flow` hoặc thư viện Reactive Streams tương thích.

## 9. Khi nối, tách và ghép luồng: lỗi và đóng kênh lan thế nào?

Ngữ nghĩa của các operator hợp thành phải được xác định rõ. Một vài chính sách phổ biến minh họa dưới đây **không phải bảo đảm chung của mọi thư viện**:

| Operator/mẫu | Dữ liệu | Khi một nguồn lỗi | Khi một nguồn hoàn tất |
|---|---|---|---|
| `map` một nguồn | Biến đổi mỗi phần tử | Thường lan terminal error xuống downstream | Thường phát complete sau khi phần tử trước đó đã xử lý |
| `filter` | Có thể bỏ bớt phần tử | Thường lan terminal error | Complete không phụ thuộc có phần tử nào vượt filter |
| `merge(A,B)` | Phát phần tử từ nhiều nguồn theo chính sách merge | Có thể fail nhanh hoặc xử lý lỗi trễ theo cấu hình | Thường hoàn tất khi các nguồn cần thiết đều đã xong |
| `zip(A,B)` | Ghép từng cặp theo quy tắc | Thường terminal error nếu không có policy recovery | Có thể hoàn tất khi không thể tạo thêm cặp dù nguồn khác vẫn còn |
| `combineLatest` | Ghép từ giá trị mới nhất sau khi có đủ giá trị ban đầu | Tùy policy lỗi và thư viện | Nếu nguồn đóng trước khi có giá trị đầu tiên, có thể không tạo output; cách hoàn tất tùy thư viện |
| `fan-out` | Một nguồn phân phối sang nhiều nhánh | Một nhánh lỗi có dừng cả nguồn hay không tùy ownership | Nguồn complete không có nghĩa mọi side effect ở nhánh đã commit |

Chẳng hạn, với `zip` của hai luồng hữu hạn `A=[A1,A2,A3]`, `B=[B1,B2]`, nếu ghép theo vị trí thì chỉ có hai cặp `(A1,B1)`, `(A2,B2)`. Sau khi `B` kết thúc, `A3` không thể trở thành cặp hoàn chỉnh; operator có thể hoàn tất và hủy phần còn lại của `A`. Với `merge`, mọi phần tử của cả hai nguồn thường vẫn có thể được phát trước completion nếu không có lỗi và downstream tiếp tục nhận.

Đây là lý do **đóng một upstream không có nghĩa đóng ngay toàn bộ đồ thị**. Với nhiều input, operator phải biết liệu còn output hợp lệ nào có thể hình thành từ các buffer hoặc nguồn còn hoạt động.

### 9.1. Data, error, cancellation, completion phải được xét theo phạm vi

Phạm vi một **request**, **nút**, **subscription**, **nhánh**, **batch**, **partition** và **toàn hệ thống** có thể khác nhau:

- Một bản ghi lỗi validation không cần chấm dứt toàn bộ luồng nhập liệu nếu hợp đồng cho phép đưa lỗi thành dữ liệu.
- Một subscription hủy không buộc publisher dùng chung đóng cho các subscriber khác.
- Một partition của worker thất bại không nhất thiết làm mọi partition còn lại dừng.
- Một batch đã đọc hết không có nghĩa topic Kafka vĩnh viễn kết thúc.
- Một `Future` hoàn tất không xác nhận toàn nghiệp vụ đã được commit nếu bước ghi side effect chưa thành công.

Hãy viết rõ *scope* trong hợp đồng. Phát biểu "đã complete" mà không nêu **cái gì** complete rất dễ gây bug khi chương trình mở rộng thành đồ thị phân tán.

## 10. Backpressure và đóng kênh khi còn dữ liệu chờ

Nếu producer có tốc độ đến `λ` phần tử/giây và consumer chỉ xử lý bền vững `μ` phần tử/giây, khi `λ > μ`, backlog có xu hướng tăng nếu không có điều tiết. Ví dụ producer gửi 1.000 bản ghi/giây, consumer xử lý 200 bản ghi/giây; sau một phút với tốc độ ổn định và không drop, số phần tử chờ tăng khoảng `(1000 - 200) × 60 = 48.000`.

Ngay cả khi producer đóng sau một phút, consumer **chưa xử lý xong** 48.000 phần tử còn chờ. Vì thế, completion của producer, drain của buffer và commit của downstream là ba mốc cần theo dõi riêng.

### 10.1. Một quy trình shutdown có kiểm soát

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Bounded queue
    participant C as Consumer
    participant DB as Storage
    P->>Q: send(item-1..N)
    P->>Q: signal no more input
    loop drain permitted items
        Q->>C: next item
        C->>DB: persist result
        DB-->>C: commit acknowledged
    end
    Q-->>C: completion after drain
```

Sơ đồ thể hiện **mục tiêu của giao thức drain an toàn do ứng dụng thiết kế**; API queue hoặc publisher cụ thể có thể cung cấp các bảo đảm khác. Nếu close xảy ra đồng thời với việc gửi item, phải định nghĩa chính xác item nào đã được chấp nhận. Nếu deadline shutdown kết thúc trước khi drain xong, phải có chiến lược persist/backfill/replay hoặc thông báo phần dữ liệu chưa xử lý, không tuyên bố hoàn tất toàn bộ.

### 10.2. Các chính sách khi shutdown chạm giới hạn

| Chính sách | Hành vi | Phù hợp với |
|---|---|---|
| Drain tới hết hàng đợi | Chờ xử lý hết phần tử đã nhận | Dữ liệu quan trọng, có đủ thời gian/tài nguyên |
| Drain có deadline rồi lưu checkpoint | Phần còn lại xử lý lại sau restart | Consumer có lưu trạng thái bền vững |
| Drop khi được phép | Bỏ dữ liệu chưa xử lý theo policy, có metrics | Telemetry có thể lấy mẫu, không phải giao dịch |
| Fail/error signal | Báo không thể hoàn tất và để downstream xử lý | Pipeline cần phân biệt shutdown bình thường với lỗi |
| Hủy ngay | Ngừng công việc và giải phóng resource | Yêu cầu không còn giá trị, không có commit bắt buộc |

Backpressure không tự bảo đảm không mất dữ liệu. Nó điều tiết tốc độ **phát cho subscriber**; việc nguồn có thể dừng hay không, queue có bền vững hay không và output có được commit hay không là các hợp đồng khác.

## 11. Ngữ nghĩa lỗi và hoàn tất trong hệ thống phân tán

Khi một cạnh dataflow là kết nối mạng hoặc message broker, cần phân biệt thêm ba khái niệm:

1. **Đã gửi:** producer đưa dữ liệu vào client/buffer/socket. Chưa chắc broker hoặc consumer đã xác nhận.
2. **Đã nhận:** consumer lấy message hoặc callback `onNext` chạy. Chưa chắc xử lý nghiệp vụ thành công.
3. **Đã commit/ack:** kết quả được ghi bền vững hoặc offset được xác nhận theo một cơ chế cụ thể. Phải xác định thứ tự giữa side effect và ack.

Ví dụ một worker đọc `OrderCreated(O-12)`, lưu báo giá rồi chết trước khi ack message. Broker có thể giao lại message; nếu xử lý lại không có idempotency key thì có nguy cơ ghi trùng. **Hủy**, **timeout** và **đóng kết nối** không biến kết quả đã commit thành chưa commit. Chính sách đúng cần cân nhắc transaction/outbox, deduplication và điểm checkpoint có thể khôi phục.

Một pipeline có thể bảo đảm hoàn tất chính xác trong **phạm vi state và output được quản lý cùng giao dịch**, nhưng không nên diễn giải điều đó thành bảo đảm exactly-once cho mọi API bên ngoài. Nếu hệ thống gọi email hoặc thanh toán độc lập, việc trùng side effect vẫn cần cơ chế bảo vệ riêng.

### 11.1. Cẩn thận với race giữa lỗi, hủy và hoàn tất

Các sự kiện có thể đến gần như đồng thời:

```text
T0: Worker hoàn thành tính toán và chuẩn bị phát Quote
T1: Client yêu cầu cancel
T2: DB nhận lệnh ghi đã bắt đầu từ T0
T3: Kết nối tới client bị đóng
T4: DB commit thành công
```

Từ phía client, yêu cầu đã "hủy"; từ phía DB, kết quả có thể đã được lưu. **Không thể quyết định trạng thái nghiệp vụ chỉ bằng trạng thái kết nối.** Cần một điểm xác nhận có thẩm quyền (ví dụ trạng thái đơn hàng trong DB) và định nghĩa rõ lúc nào một lệnh hủy còn được chấp nhận.

Trong code concurrent, race giữa `onComplete`, `onError` và `cancel` cũng đòi hỏi một cách phối hợp trạng thái: mỗi subscription chỉ có một terminal signal được công bố, resource được giải phóng có kiểm soát, và callback sau hủy được xử lý theo hợp đồng. Một state machine cục bộ có thể hữu ích, nhưng phải phù hợp với bảo đảm thực tế của thư viện.

## 12. Kiểm thử đúng ngữ nghĩa: bảng kịch bản tối thiểu

| Kịch bản | Sự kiện kích hoạt | Điều cần chứng minh |
|---|---|---|
| Dòng dữ liệu bình thường | N phần tử + completion | Xử lý đủ N phần tử trong phạm vi hợp đồng, sau đó terminal bình thường |
| Luồng rỗng | Không có `onNext`, chỉ completion | Downstream hoàn tất hợp lệ, không đợi phần tử đầu tiên mãi |
| Một phần tử không hợp lệ | `ValidationFailure` như dữ liệu | Policy cho phép xử lý các phần tử sau và không nhầm với `onError` |
| Lỗi terminal | Phát `onError` | Downstream quan sát lỗi; không nhận `onComplete` sau đó |
| Hủy trước khi có dữ liệu | Subscriber gọi `cancel()` | Không rò rỉ subscription/resource; không chờ terminal callback bắt buộc |
| Hủy khi đang `onNext` | Cancel và phát dữ liệu cạnh tranh | Không crash; cleanup an toàn; xử lý đúng callback đang in-flight |
| Upstream kết thúc khi join thiếu cặp | Một nguồn đóng còn buffer chưa ghép | Operator áp dụng policy ghép/timeout và không giữ pending vô hạn |
| Producer nhanh hơn consumer | Nguồn cấp tải cao kéo dài | Demand, buffer và giới hạn bộ nhớ được kiểm soát |
| Timeout future | `orTimeout` trước khi I/O xong | Kết quả báo timeout; I/O nguồn được cleanup bằng cơ chế riêng |
| Ghi thành công rồi mất ack | Worker restart/retry | Không commit side effect trùng nhờ idempotency |
| Shutdown còn backlog | Đóng nhận đầu vào trong lúc queue chưa rỗng | Drain hoặc checkpoint đúng policy; không báo hoàn tất sai |
| Nhiều subscriber | Một subscriber cancel, một còn hoạt động | Nhánh còn hoạt động không bị ngừng ngoài ý muốn |

Ngoài assertion về giá trị, hãy theo dõi số phần tử `accepted`, `emitted`, `processed`, `committed`, `dropped`, `retried` và `pending` theo **cùng phạm vi**. Các bộ đếm này có thể khác nhau tạm thời trong một pipeline bất đồng bộ. Khi shutdown thành công theo mục tiêu "không mất dữ liệu đã nhận", cần một cơ chế đối soát tương thích với ack/transaction; không thể chỉ kiểm tra rằng queue trong bộ nhớ đã rỗng.

## 13. Thực hành phân tích một pipeline hoàn chỉnh

Một dịch vụ tạo báo cáo đọc 500.000 record từ file, làm sạch, gọi API bổ sung thông tin và ghi database. Hãy định nghĩa một thiết kế có:

- Một phần tử dữ liệu có `recordId`, `payload` và `sourceOffset`.
- Một loại `ValidationFailure` được truyền như dữ liệu để không làm chết cả file.
- Một cơ chế timeout/retry có giới hạn cho API bổ sung, có kiểm soát concurrency.
- Một cách dừng khi người dùng bấm Cancel và xác định thao tác ghi nào có thể đã commit.
- Một cách đóng luồng cuối file, drain hàng đợi rồi thông báo báo cáo đã hoàn thành.
- Một chỉ số đối soát để phát hiện record mất, lỗi hoặc được xử lý lại.

**Một thiết kế tham khảo:**

```mermaid
flowchart TD
    F[File source] --> V[Validate]
    V -->|Valid record| E[Enrich with timeout + bounded concurrency]
    V -->|ValidationFailure as data| D[Collect rejected records]
    E -->|Enriched record| W[Idempotent DB writer]
    E -->|Final failure as data| D
    W --> K[Committed-record count]
    D --> R[Rejected-record count]
    K --> J[Completion coordinator]
    R --> J
    F -. EOF .-> J
    J --> O[Final report after drain / reconciliation]
```

Điểm cần chứng minh là **EOF của file chỉ báo không còn input mới**. `Final report` chỉ được xuất sau khi các nhánh được yêu cầu đã xử lý hết dữ liệu đang chờ và kết quả commit/reject đã được đối soát. Nếu người dùng hủy trước đó, hệ thống phải trả trạng thái `CANCELLED` và công bố tiến độ đã commit theo hợp đồng; không ghi nhãn `COMPLETED` chỉ vì file reader đã đóng.

### Các câu hỏi tự kiểm tra

1. Một item bị `filter` loại bỏ có làm publisher phát `onComplete` không? Vì sao?
2. Subscriber `request(0)` có phải một dạng cancel hợp lệ không? Theo hợp đồng `Flow`, phải xử lý như thế nào?
3. Khi `CompletableFuture.orTimeout()` xảy ra, liệu HTTP call chạy trong thread khác chắc chắn đã dừng chưa?
4. Vì sao `Subscription.cancel()` không đồng nghĩa việc bắt buộc nhận `onComplete`?
5. Nếu producer đóng và queue còn 10.000 item, có thể coi downstream đã hoàn tất nghiệp vụ không?
6. Một lỗi `ValidationFailure` nên là dữ liệu hay terminal error? Điều gì quyết định?
7. Với `zip(A, B)`, nếu A kết thúc trước và B còn rất nhiều item, khi nào không thể tạo thêm cặp?
8. Vì sao cùng một request có thể bị client hủy nhưng kết quả ghi DB vẫn thành công?

**Đáp án định hướng:** (1) Không, lọc một item là hành vi dữ liệu; (2) `request` với số không hoặc âm là vi phạm giao thức, phải dẫn đến lỗi theo hợp đồng Reactive Streams/Flow chứ không được dùng thay `cancel()`; (3) Không, timeout future không dừng I/O mặc định; (4) Hủy là tín hiệu điều khiển từ bên nhận và không phải terminal callback; (5) Chưa, cần drain hoặc checkpoint/đối soát; (6) Do chính sách nghiệp vụ và khả năng tiếp tục xử lý; (7) Khi nguồn đã hoàn tất không còn đủ item để ghép cặp tiếp; (8) Vì hủy kết nối không tự rollback side effect đã bắt đầu hoặc commit.

## 14. Checklist thiết kế hợp đồng dataflow

Trước khi đưa một pipeline vào hoạt động thực tế, hãy trả lời đầy đủ:

1. **Dữ liệu:** kiểu và ý nghĩa của mỗi item, khóa tương quan, thứ tự và quy tắc thiếu/trùng dữ liệu là gì?
2. **Lỗi:** lỗi nào là dữ liệu nghiệp vụ, lỗi nào kết thúc stage/luồng, thông tin nguyên nhân được truyền đi đâu?
3. **Hủy:** ai có quyền hủy, phạm vi hủy, tài nguyên và side effect nào còn tồn tại sau hủy?
4. **Đóng kênh:** khi nào producer không tạo item mới, khi nào buffer được drain, khi nào downstream mới được coi hoàn tất?
5. **Áp lực tải:** demand, queue bound, retry và timeout đảm bảo không tích lũy công việc vô hạn bằng cách nào?
6. **Độ bền:** giá trị đã nhận, đã xử lý và đã commit được phân biệt ra sao; phục hồi sau lỗi có tạo duplicate không?
7. **Quan sát:** có metrics/log/tracing để phân biệt `data`, `error`, `cancel`, `complete`, `dropped` và `committed` ở đúng phạm vi không?

Ngữ nghĩa thực thi chỉ rõ **mỗi tín hiệu làm thay đổi trạng thái của phần nào trong đồ thị**. Hiểu đúng dữ liệu, lỗi, hủy và đóng kênh giúp xây pipeline `CompletableFuture` hoặc Reactive Streams có hành vi dự đoán được, giới hạn tải rõ ràng và khả năng phục hồi khi xử lý phân tán.
