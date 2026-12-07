# Ngữ nghĩa khi một đầu vào kết thúc sớm trong kết hợp luồng

## 1. Vì sao phải quan tâm đến việc một đầu vào kết thúc sớm?

Trong **Dataflow Programming**, một đồ thị có thể nhận dữ liệu từ nhiều nguồn, xử lý các nhánh độc lập rồi kết hợp kết quả. Ví dụ, một dịch vụ tạo báo giá có thể đọc giá sản phẩm, tồn kho và thông tin vận chuyển từ ba luồng khác nhau. Các nguồn này không nhất thiết phát cùng số lượng phần tử hoặc kết thúc cùng thời điểm.

Giả sử luồng giá có 2 phần tử rồi hoàn tất, trong khi luồng tồn kho tiếp tục phát thêm hàng nghìn sự kiện. Khi một đầu vào đã kết thúc, toán tử kết hợp phải quyết định:

- Có tiếp tục phát kết quả từ các đầu vào còn lại không?
- Có thể ghép thêm phần tử nào từ đầu vào đã kết thúc không?
- Những phần tử đang nằm trong buffer nhưng chưa ghép được sẽ được xử lý thế nào?
- Có cần hủy các subscription còn lại hay tiếp tục chờ?
- Nếu đầu vào kết thúc mà chưa phát phần tử nào, kết quả tổng hợp có còn ý nghĩa không?

Những quyết định này tạo nên **completion semantics (ngữ nghĩa hoàn tất)** của toán tử kết hợp luồng. Nếu không xác định rõ, pipeline có thể kết thúc quá sớm, chờ vô hạn, bỏ dữ liệu không chủ ý hoặc giữ tài nguyên sau khi không còn khả năng tạo kết quả.

Trong bài này, ta xem xét các toán tử phổ biến như `merge`, `concat`, `zip`, `combineLatest`, `withLatestFrom` và `forkJoin`; phân biệt hoàn tất bình thường với lỗi và hủy; sau đó xây dựng hợp đồng xử lý đầu vào hữu hạn, đầu vào tùy chọn và luồng liên tục bằng Java.

## 2. Ba tín hiệu kết thúc trong Reactive Streams

Giao thức Reactive Streams định nghĩa ba nhóm tín hiệu quan trọng trên một subscription:

| Tín hiệu | Ý nghĩa | Điều xảy ra tiếp theo |
| --- | --- | --- |
| `onNext(value)` | Publisher phát một phần tử dữ liệu. | Subscriber có thể nhận thêm theo demand. |
| `onComplete()` | Publisher hoàn tất bình thường, không còn phần tử nào. | Đây là tín hiệu kết thúc cuối cùng của publisher đó. |
| `onError(error)` | Publisher kết thúc do lỗi. | Đây cũng là tín hiệu kết thúc cuối cùng; không có `onNext` tiếp theo. |
| `cancel()` | Subscriber yêu cầu dừng nhận dữ liệu qua subscription. | Publisher nên ngừng phát và giải phóng tài nguyên theo hợp đồng. |

**Hoàn tất không phải là một phần tử rỗng.** `onComplete()` nói rằng nguồn sẽ không phát thêm phần tử nào. Nó không tự phát ra `null`, `Optional.empty()` hay một giá trị mặc định. Nếu nghiệp vụ cần biểu diễn “không tìm thấy dữ liệu”, nguồn phải phát một giá trị có ý nghĩa cho trường hợp đó hoặc hoàn tất mà không phát phần tử; bên kết hợp cần hiểu sự khác biệt.

Ta nên phân biệt ba trạng thái:

1. **Chưa có dữ liệu:** nguồn chưa phát phần tử, nhưng vẫn có thể phát trong tương lai.
2. **Không có dữ liệu:** nguồn đã hoàn tất mà không phát phần tử nào, hoặc hợp đồng phát một giá trị biểu diễn absence.
3. **Đã có dữ liệu và hoàn tất:** nguồn đã phát một hay nhiều phần tử, rồi không phát thêm nữa.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    P->>S: onNext(A)
    P->>S: onNext(B)
    P->>S: onComplete()
    Note over P,S: Nguồn đã kết thúc bình thường
```

Trong một toán tử nhiều đầu vào, **mỗi nguồn có vòng đời riêng**. Việc nguồn A gọi `onComplete` không tự động có nghĩa toàn bộ đồ thị cha phải hoàn tất; quyết định đó thuộc ngữ nghĩa của toán tử đang kết hợp A với B.

## 3. Completion semantics của các toán tử kết hợp phổ biến

Các tên toán tử có thể khác nhau giữa Reactor, RxJava, RxJS, Akka Streams hoặc một stream engine. Bảng sau mô tả **ngữ nghĩa thường gặp**, không thay thế hợp đồng cụ thể của thư viện đang sử dụng.

| Toán tử | Cách kết hợp dữ liệu | Khi một nguồn hoàn tất sớm | Trường hợp nguồn hoàn tất rỗng |
| --- | --- | --- | --- |
| **`merge`** | Phát xen kẽ phần tử từ các nguồn. | Tiếp tục nhận các nguồn còn hoạt động; hoàn tất khi tất cả hoàn tất. | Nguồn rỗng không đóng các nguồn khác. |
| **`concat`** | Đăng ký và phát lần lượt từng nguồn. | Nguồn hiện tại hoàn tất thì chuyển sang nguồn kế tiếp. | Chuyển tiếp ngay sang nguồn kế tiếp. |
| **`zip`** | Ghép phần tử theo vị trí, mỗi kết quả cần một phần tử từ từng nguồn. | Hoàn tất khi không còn khả năng tạo thêm cặp/bộ ghép. | Nếu nguồn đó không thể cung cấp phần tử ghép, thường không tạo được kết quả nào. |
| **`combineLatest`** | Mỗi lần một nguồn phát, kết hợp với giá trị mới nhất của các nguồn khác. | Nếu nguồn đã có giá trị cuối, các nguồn còn lại có thể tiếp tục kết hợp với giá trị cuối đó; hoàn tất khi không còn nguồn có thể tạo cập nhật. | Nếu một nguồn hoàn tất trước khi có giá trị đầu tiên, không thể tạo bộ giá trị đầy đủ. |
| **`withLatestFrom`** | Một nguồn chính phát; lấy giá trị mới nhất từ các nguồn phụ. | Nguồn phụ đã có giá trị rồi hoàn tất thì thường giữ giá trị cuối; nguồn chính tiếp tục điều khiển output. | Nếu nguồn phụ hoàn tất rỗng, không có giá trị để ghép với nguồn chính. |
| **`forkJoin`** | Đợi các nguồn hoàn tất rồi lấy giá trị cuối của mỗi nguồn. | Thường chỉ phát một kết quả sau khi tất cả nguồn hoàn tất. | Nếu một nguồn không có giá trị cuối, thường không thể tạo kết quả ghép. |

### 3.1. `merge`: một nguồn xong không có nghĩa cả luồng xong

`merge(A, B)` phát các phần tử đến từ A hoặc B theo thứ tự chúng được quan sát. Nếu A phát `A1`, `A2` rồi hoàn tất, B vẫn có thể tiếp tục phát `B1`, `B2`. Kết quả chỉ hoàn tất khi cả A và B hoàn tất (trừ khi có lỗi hoặc bị hủy).

```mermaid
sequenceDiagram
    participant A as Nguồn A
    participant B as Nguồn B
    participant M as merge(A, B)
    A->>M: A1
    B->>M: B1
    A->>M: A2
    A->>M: onComplete
    Note over B,M: B vẫn hoạt động
    B->>M: B2
    B->>M: onComplete
    Note over M: merge hoàn tất
```

**Phù hợp:** hợp nhất nhiều nguồn sự kiện độc lập, nơi mỗi phần tử có thể được xử lý riêng và không cần ghép với phần tử cùng vị trí ở nguồn khác.

**Không phù hợp:** cần một kết quả phải chứa đủ một giá trị từ mỗi nguồn. Khi đó, `merge` chỉ xen kẽ dữ liệu; nó không tự ghép các phần tử tương ứng.

### 3.2. `concat`: hoàn tất là điều kiện chuyển sang nguồn kế tiếp

`concat(A, B)` đăng ký A trước. Chỉ sau khi A hoàn tất, toán tử mới đăng ký B. Nếu A hoàn tất sớm, B được bắt đầu sớm hơn; nếu A không bao giờ hoàn tất, B có thể không bao giờ được đăng ký.

```mermaid
sequenceDiagram
    participant A as Nguồn A
    participant C as concat(A, B)
    participant B as Nguồn B
    C->>A: subscribe A
    A->>C: A1
    A->>C: A2
    A->>C: onComplete
    Note over C: Chuyển sang nguồn B
    C->>B: subscribe B
    B->>C: B1
    B->>C: onComplete
    Note over C: concat hoàn tất
```

Điều này hữu ích cho pipeline có thứ tự như “đọc header trước, sau đó đọc body” hoặc “chạy bước khởi tạo trước khi bắt đầu nguồn chính”. Cần nhớ rằng concat **không chạy hai nguồn đồng thời**; nếu muốn chạy song song, phải chọn toán tử khác.

### 3.3. `zip`: kết thúc khi không thể ghép thêm phần tử

`zip(A, B)` ghép phần tử theo vị trí:

```text
A: A1, A2, complete
B: B1, B2, B3, B4, ...

zip:
   (A1, B1)
   (A2, B2)
   complete
```

Khi A đã hoàn tất và không còn phần tử A nào trong hàng đợi để ghép, không thể tạo bộ kết quả tiếp theo. B có thể vẫn đang phát dữ liệu, nhưng những phần tử B không có đối tác ở A sẽ không tạo thành output. Toán tử thường hủy các nguồn còn lại khi đã biết không thể tạo thêm kết quả.

Một chi tiết quan trọng: nếu A đã hoàn tất nhưng còn phần tử A đã được buffer trước đó, `zip` vẫn có thể ghép các phần tử đang chờ này với B cho tới khi không còn cặp hợp lệ. Do đó, **“một nguồn hoàn tất” và “zip hoàn tất ngay lập tức” không phải lúc nào cũng là cùng một thời điểm**; cần xét hàng đợi đã nhận.

Ví dụ thực tế: ghép danh sách tên và danh sách điểm theo vị trí chỉ hợp lệ khi hai nguồn có cardinality tương thích. Nếu nguồn điểm có ít phần tử hơn, các tên còn lại không có điểm ghép. Nếu nghiệp vụ cần giữ các bản ghi không có đối tác, hãy dùng outer join hoặc biểu diễn kết quả thiếu rõ ràng.

### 3.4. `combineLatest`: giữ giá trị cuối của nguồn đã hoàn tất

`combineLatest(A, B)` thường đợi mỗi nguồn phát ít nhất một giá trị. Sau đó, mỗi lần A hoặc B phát giá trị mới, toán tử kết hợp giá trị mới đó với **giá trị mới nhất đã biết của nguồn còn lại**.

```text
A: A1, A2, complete
B: B1, B2, B3, complete

combineLatest:
   (A1, B1)
   (A2, B1)
   (A2, B2)
   (A2, B3)
   complete
```

Sau khi A hoàn tất, giá trị cuối `A2` vẫn có thể được giữ làm dữ liệu mới nhất; B tiếp tục phát và tạo các bộ kết quả `(A2, Bn)`. Khi B cũng hoàn tất, toàn bộ kết quả hoàn tất.

Nếu A **hoàn tất mà chưa từng phát giá trị**, toán tử không có giá trị A để tạo bộ kết quả đầy đủ. Trong các triển khai phổ biến, điều này khiến output hoàn tất mà không phát kết quả, có thể ngay khi không còn khả năng phát output. Hành vi chi tiết, đặc biệt việc hủy nguồn còn lại và xử lý buffer, cần đối chiếu thư viện.

`combineLatest` hữu ích cho giao diện cần kết hợp trạng thái cấu hình, trạng thái người dùng và dữ liệu cập nhật. Nhưng cần đặt câu hỏi: **giá trị cuối của nguồn đã hoàn tất còn hợp lệ bao lâu?** Ví dụ, giữ mã tỷ giá cuối cùng sau khi nguồn tỷ giá ngắt kết nối có thể tạo kết quả sai nếu dữ liệu đã quá cũ.

### 3.5. `withLatestFrom`: nguồn chính quyết định lúc phát output

`withLatestFrom(main, auxiliary)` khác `combineLatest` ở chỗ **chỉ sự kiện từ main kích hoạt output**. Khi main phát, toán tử lấy giá trị mới nhất của auxiliary để tạo bộ kết quả.

Ví dụ: mỗi lần người dùng bấm “Submit”, lấy cấu hình xác thực mới nhất để xử lý:

```text
config: C1, C2, complete
click:  click1, click2, click3, complete

withLatestFrom(click, config):
  (click1, C1)
  (click2, C2)
  (click3, C2)
  complete
```

Nếu auxiliary đã phát C2 rồi hoàn tất, C2 thường vẫn được giữ làm giá trị mới nhất cho các click tiếp theo. Nếu auxiliary hoàn tất rỗng, không có cấu hình nào để ghép; một số thư viện có thể kết thúc output sớm vì không thể tạo kết quả, trong khi chi tiết vòng đời nguồn chính phụ thuộc API cụ thể.

### 3.6. `forkJoin`: chờ kết quả cuối của tất cả nguồn hữu hạn

`forkJoin` phù hợp với các tác vụ hữu hạn như tải hồ sơ, quyền truy cập và thiết lập giao diện. Toán tử đợi tất cả nguồn hoàn tất rồi phát một bộ gồm giá trị cuối của từng nguồn. Nếu một nguồn không phát phần tử nào, không tồn tại giá trị cuối để tạo bộ kết quả đầy đủ; nhiều thư viện sẽ hoàn tất output rỗng hoặc hủy những nguồn còn lại.

Đừng dùng `forkJoin` cho nguồn vô hạn nếu không có cơ chế giới hạn, chẳng hạn `take(1)` hoặc `timeout`; nếu tất cả nguồn không bao giờ hoàn tất, kết quả ghép cũng không được phát.

## 4. Ví dụ so sánh trên cùng hai luồng

Giả sử:

```text
Nguồn A: 1, 2, complete
Nguồn B: x, y, z, complete
```

Kết quả khái niệm:

| Toán tử | Output có thể quan sát | Lý do |
| --- | --- | --- |
| `merge(A, B)` | `1, x, 2, y, z` theo thứ tự đến thực tế | Phát mọi phần tử; A xong vẫn đợi B. |
| `concat(A, B)` | `1, 2, x, y, z` | Chạy A xong mới đăng ký B. |
| `zip(A, B)` | `(1,x), (2,y)` rồi complete | Không còn phần tử A để ghép với z. |
| `combineLatest(A, B)` | Có thể gồm `(1,x), (2,x), (2,y), (2,z)` | Dùng giá trị A cuối sau khi A hoàn tất. |
| `withLatestFrom(B, A)` | `(x,1), (y,2), (z,2)` nếu A đã phát giá trị tương ứng trước mỗi lần B phát | B là nguồn chính; A cung cấp giá trị mới nhất. |

Các kết quả trên mô tả quan hệ logic; thứ tự xen kẽ của `merge` và `combineLatest` phụ thuộc lịch phát thực tế, demand, scheduler và thời điểm subscriber nhận dữ liệu. Nếu B phát `x` trước khi A có giá trị đầu tiên, `withLatestFrom(B,A)` thường bỏ qua sự kiện B đó vì chưa có giá trị auxiliary.

## 5. Nguồn hoàn tất rỗng: một trường hợp cần quyết định rõ

Một nguồn có thể kết thúc bình thường mà không phát dữ liệu:

```text
PriceStream:   complete (không có giá)
StockStream:   stock1, stock2, ...
```

Đối với `zip`, không thể tạo cặp nào. Đối với `combineLatest`, không bao giờ có giá trị giá đầu tiên để ghép. Đối với `merge`, stock vẫn có thể được phát. Đối với `concat`, toán tử chuyển sang nguồn tiếp theo. Đối với một luồng nghiệp vụ bắt buộc có giá, hoàn tất rỗng có thể phải được xem là **lỗi dữ liệu** ở tầng ứng dụng, dù về giao thức nó là hoàn tất bình thường.

Hãy phân biệt:

| Trạng thái đầu vào | Ví dụ | Cách diễn giải |
| --- | --- | --- |
| Chưa phát, chưa kết thúc | Publisher vẫn đang chờ I/O | Chưa biết có dữ liệu hay không. |
| Hoàn tất rỗng | Publisher gọi `onComplete` trước mọi `onNext` | Không có giá trị trong lần chạy này. |
| Phát `Optional.empty()` rồi hoàn tất | Có một message mô tả “không tìm thấy”. | Có một phần tử dữ liệu biểu diễn absence. |
| Phát giá trị rồi hoàn tất | Giá cuối cùng có sẵn. | Có thể giữ giá cuối nếu operator cho phép. |
| Lỗi trước khi có giá trị | `onError` do API timeout hoặc từ chối. | Thất bại, không phải absence bình thường. |

**Không nên dùng `null` để thay thế tín hiệu absence** trong Reactive Streams; giao thức và nhiều thư viện không cho phép phát null. Dùng một kiểu dữ liệu tường minh như `Optional`, `Either` hoặc một record kết quả có trạng thái.

## 6. Xây dựng chính sách khi một nhánh kết thúc sớm

Trước khi chọn toán tử, phân loại từng đầu vào:

### 6.1. Đầu vào bắt buộc

Ví dụ: tạo hóa đơn cần có thông tin giá và thuế. Nếu một nguồn hoàn tất rỗng, hệ thống không thể tính hóa đơn hợp lệ.

Chính sách phù hợp:

- Xem absence là lỗi nghiệp vụ và phát lỗi có nguyên nhân.
- Dừng các nhánh còn lại khi chắc chắn không thể tạo kết quả.
- Ghi nhận lý do hoàn tất và correlation ID để truy vết.
- Không thay bằng giá trị mặc định nếu điều đó có thể làm sai tiền hoặc quyền truy cập.

### 6.2. Đầu vào tùy chọn

Ví dụ: đơn hàng có thể có mã khuyến mại hoặc không. Nguồn khuyến mại hoàn tất rỗng có thể được hiểu là không có ưu đãi, nếu hợp đồng nghiệp vụ cho phép.

Chính sách phù hợp:

- Biểu diễn absence tường minh bằng `Optional<Promotion>` hoặc record có trạng thái.
- Định nghĩa giá trị mặc định và thời điểm áp dụng.
- Phân biệt “không có khuyến mại” với “dịch vụ khuyến mại lỗi”.
- Nếu giữ giá trị cuối, quy định TTL để không sử dụng dữ liệu quá cũ.

### 6.3. Đầu vào bổ sung trạng thái

Ví dụ: luồng chính là click hoặc order event, luồng phụ là cấu hình. Khi cấu hình phát xong rồi hoàn tất, hệ thống có thể tiếp tục dùng cấu hình cuối nếu cấu hình đó được xem là snapshot có hiệu lực lâu dài. Nếu cấu hình có thời hạn, cần phát trạng thái hết hạn hoặc dùng TTL.

### 6.4. Đầu vào có thể kéo dài vô hạn

Một luồng metrics hoặc sự kiện thiết bị có thể không bao giờ hoàn tất. Nếu toán tử yêu cầu tất cả đầu vào hoàn tất mới phát output, pipeline có thể không bao giờ kết thúc. Hãy dùng cửa sổ, checkpoint, snapshot định kỳ hoặc một giao thức kết thúc rõ ràng thay vì đợi toàn bộ nguồn vô hạn.

## 7. Lỗi và hủy: không nhầm với hoàn tất sớm

`onComplete` là kết thúc bình thường. `onError` là kết thúc do lỗi. Hai tín hiệu có thể khiến toán tử kết hợp phản ứng khác nhau.

### 7.1. Fail-fast và delay-error

Với nhiều toán tử, hành vi mặc định thường là **fail-fast**: một nguồn lỗi làm output lỗi và các nguồn còn lại bị hủy. Một số thư viện có biến thể **delay-error**: tiếp tục tiêu thụ các nguồn còn lại, rồi phát lỗi sau khi chúng hoàn tất hoặc khi chính sách tổng hợp lỗi được áp dụng.

| Chính sách | Hành vi | Phù hợp khi |
| --- | --- | --- |
| **Fail-fast** | Lỗi một nhánh làm dừng phép kết hợp; hủy nhánh khác nếu operator hỗ trợ. | Kết quả cần tất cả đầu vào hợp lệ; tiếp tục không còn ý nghĩa. |
| **Delay-error** | Thu thập thêm dữ liệu/kết quả rồi mới báo lỗi. | Cần xử lý hết batch hoặc muốn tổng hợp nhiều lỗi. |
| **Fallback** | Chuyển lỗi thành giá trị dự phòng có kiểu dữ liệu rõ. | Nguồn phụ có thể thay thế và nghiệp vụ cho phép. |
| **Retry** | Đăng ký lại hoặc chạy lại phần bị lỗi theo chính sách. | Lỗi tạm thời, thao tác lặp an toàn hoặc có idempotency. |

Không nên biến mọi lỗi thành absence bằng cách dùng `onErrorResume`/`exceptionally` trả một giá trị mặc định mà không ghi lại nguyên nhân. Điều đó có thể khiến downstream tưởng dữ liệu hợp lệ đã được cung cấp.

### 7.2. Hủy nguồn còn lại

Khi `zip` đã biết không thể tạo thêm cặp, nó có thể hủy các nguồn còn lại để tiết kiệm tài nguyên. Nhưng cancellation là một **yêu cầu**, không bảo đảm mọi I/O hoặc tác vụ nền dừng ngay. Một HTTP client, database query hoặc callback đang chạy cần có hỗ trợ cancellation riêng.

Nếu toán tử tiếp tục giữ một nguồn phụ sau khi output đã hoàn tất, có thể gây rò rỉ subscription, socket, timer hoặc buffer. Khi thiết kế component, phải xác định:

- Ai sở hữu subscription?
- Khi output downstream cancel, các upstream nào phải cancel?
- Khi một nhánh hoàn tất rỗng và không thể tạo kết quả, có dừng các nhánh còn lại không?
- Nếu nhánh còn lại có side effect, việc hủy có thể xảy ra giữa chừng không?

### 7.3. Retry có thể tạo dữ liệu trùng

Nếu nguồn A đã phát một số phần tử rồi lỗi, retry toàn bộ A có thể phát lại phần tử cũ. Khi ghép với B, output có thể bị lặp hoặc ghép sai cặp. Cần xác định checkpoint, offset, event ID và idempotency của sink; không coi retry chỉ là thao tác “thử lại cho đến khi chạy”.

## 8. Ví dụ Java 17: kết hợp tác vụ hữu hạn với đầu vào tùy chọn

`CompletableFuture` và `CompletionStage` biểu diễn **một kết quả bất đồng bộ hoặc một lỗi**, không phải một stream nhiều phần tử. Tuy vậy, chúng giúp minh họa một điểm quan trọng: một nhánh có thể hoàn tất sớm với trạng thái “không có giá trị”, còn nhánh khác vẫn đang chạy; phép kết hợp chỉ tạo quyết định khi những stage cần thiết đã hoàn tất.

Ví dụ: hệ thống lấy giá sản phẩm bắt buộc và dữ liệu tồn kho tùy chọn. Nếu tồn kho không trả bản ghi, ứng dụng cần đưa đơn vào kiểm tra thủ công, thay vì giả định còn hàng.

```mermaid
flowchart LR
    P["Lấy giá: CompletionStage<Price>"] --> J["thenCombine"]
    I["Lấy tồn kho: CompletionStage<Optional<Inventory>>"] --> J
    J --> D["OrderDecision"]
```

Mã **Java 17+**, lưu thành `EarlyCompletionDemo.java`:

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class EarlyCompletionDemo {
    record Price(long cents) {}
    record Inventory(boolean available) {}
    record Decision(
            long priceCents,
            boolean inventoryKnown,
            boolean available,
            String status) {}

    static CompletionStage<Decision> decide(
            CompletionStage<Price> priceStage,
            CompletionStage<Optional<Inventory>> inventoryStage) {

        return priceStage.thenCombine(inventoryStage, (price, inventory) -> {
            if (inventory.isEmpty()) {
                // Đầu vào tồn kho đã hoàn tất bình thường nhưng không có giá trị.
                return new Decision(
                        price.cents(), false, false, "REVIEW_REQUIRED");
            }

            boolean available = inventory.get().available();
            return new Decision(
                    price.cents(),
                    true,
                    available,
                    available ? "READY" : "OUT_OF_STOCK");
        });
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            CompletionStage<Price> price =
                    CompletableFuture.supplyAsync(() -> {
                        try {
                            Thread.sleep(150);
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                            throw new IllegalStateException(e);
                        }
                        return new Price(1299);
                    }, pool);

            // Stage này đã hoàn tất trước; empty là absence tường minh.
            CompletionStage<Optional<Inventory>> inventory =
                    CompletableFuture.completedFuture(Optional.empty());

            Decision result = decide(price, inventory)
                    .toCompletableFuture()
                    .get(2, TimeUnit.SECONDS);

            System.out.println(result);
        } finally {
            pool.shutdown();
        }
    }
}
```

Kết quả dự kiến:

```text
Decision[priceCents=1299, inventoryKnown=false, available=false, status=REVIEW_REQUIRED]
```

Ở đây:

1. Stage tồn kho hoàn tất ngay với `Optional.empty()`.
2. Stage giá vẫn đang chạy và hoàn tất sau đó.
3. `thenCombine` chờ cả hai stage hoàn tất bình thường rồi mới tạo `Decision`.
4. Ứng dụng phân biệt rõ “không có dữ liệu tồn kho” với “hết hàng”; absence dẫn tới `REVIEW_REQUIRED`.

Nếu một stage hoàn tất **exceptionally**, stage kết hợp cũng kết thúc với lỗi. Việc stage còn lại có bị hủy hay tiếp tục chạy không phải là bảo đảm cancellation tự động của `thenCombine`; nếu cần dừng I/O, phải nối chính sách hủy tới client/executor thích hợp.

**Giới hạn:** đây là phép kết hợp hai kết quả hữu hạn, không mô phỏng `onComplete` của nhiều stream. `Optional.empty()` là một kết quả đã hoàn tất có giá trị biểu diễn absence; một `Publisher` hoàn tất rỗng không phát ra phần tử `Optional.empty()` trừ khi ứng dụng chủ động phát nó.

## 9. Ví dụ stream: chọn operator theo ý nghĩa đầu ra

Với thư viện Reactive Streams như Reactor hoặc RxJava, các toán tử dưới đây thường thể hiện những ý nghĩa khác nhau. Đây là **mã minh họa theo kiểu API phổ biến**, không phải một chương trình Java chạy được nếu chưa thêm dependency của thư viện tương ứng:

```java
// Hai nguồn hữu hạn
Flux<String> prices = Flux.just("P1", "P2");
Flux<String> stocks = Flux.just("S1", "S2", "S3");

// Mọi sự kiện, nguồn nào xong sớm không dừng nguồn kia.
Flux<String> allEvents = Flux.merge(prices, stocks);

// Ghép theo vị trí; chỉ có hai cặp nếu prices ngắn hơn.
Flux<String> pairs = Flux.zip(prices, stocks)
        .map(tuple -> tuple.getT1() + "-" + tuple.getT2());

// Kết hợp giá trị mới nhất sau khi mỗi nguồn đã có ít nhất một giá trị.
Flux<String> latest = Flux.combineLatest(
        prices, stocks,
        (p, s) -> p + "-" + s);

// Chạy nguồn thứ hai sau khi nguồn thứ nhất hoàn tất.
Flux<String> sequential = Flux.concat(prices, stocks);
```

Không dùng lại cùng một publisher nóng hoặc publisher đã tiêu thụ một lần cho nhiều biểu thức nếu thư viện/nguồn không hỗ trợ nhiều subscription. Trong ví dụ thực tế, nên tạo publisher lạnh mới hoặc dùng cơ chế chia sẻ/replay có chủ đích. Với `Flux.combineLatest`, nếu một nguồn hoàn tất rỗng, không thể tạo bộ giá trị đầy đủ; hãy kiểm tra chính sách kết thúc của phiên bản thư viện.

### 9.1. JDK Flow không cung cấp sẵn các operator ghép luồng

`java.util.concurrent.Flow` cung cấp các giao diện `Publisher`, `Subscriber`, `Subscription` và `Processor`. Nó **không tích hợp sẵn** một bộ toán tử `merge`, `zip` hay `combineLatest` như Reactor/RxJava. Muốn dùng những phép ghép này trong Java, ta cần:

- Tự triển khai operator theo đúng Reactive Streams protocol; hoặc
- Sử dụng thư viện có operator tương ứng và kiểm tra semantics của phiên bản đang dùng.

Khi tự triển khai, phải bảo đảm xử lý đúng demand, tín hiệu terminal chỉ một lần, không phát sau terminal, hủy upstream và giải phóng buffer.

## 10. Thiết kế hợp đồng cho đầu vào kết thúc sớm

Một component ghép nhiều luồng nên ghi rõ:

| Thuộc tính hợp đồng | Câu hỏi phải trả lời |
| --- | --- |
| **Vai trò đầu vào** | Đầu vào nào bắt buộc, đầu vào nào tùy chọn, đầu vào nào chỉ cung cấp trạng thái? |
| **Cardinality** | Mỗi đầu vào có thể phát 0, 1 hay nhiều phần tử? |
| **Completion policy** | Một nguồn hoàn tất thì tiếp tục, dừng, chuyển sang nguồn kế tiếp hay giữ giá trị cuối? |
| **Empty policy** | Hoàn tất rỗng là kết quả hợp lệ, absence, lỗi nghiệp vụ hay fallback? |
| **Error policy** | Fail-fast, delay-error, retry hay fallback? |
| **Timeout** | Chờ đầu vào tối đa bao lâu? Hết hạn thì trả partial result hay lỗi? |
| **Cancellation** | Khi downstream dừng, nguồn nào cần được hủy? |
| **Buffering** | Phần tử chưa ghép được giữ ở đâu, giới hạn bao nhiêu? |
| **Staleness** | Giá trị cuối của nguồn đã hoàn tất còn hợp lệ trong bao lâu? |
| **Observability** | Có metric cho completion sớm, empty, timeout, cancel và unmatched value không? |

### 10.1. Mẫu chính sách theo tình huống

| Tình huống | Chính sách gợi ý |
| --- | --- |
| Giá và thuế đều bắt buộc | Chờ đủ cả hai; thiếu một nguồn là lỗi nghiệp vụ hoặc kết quả không hợp lệ. |
| Mã khuyến mại tùy chọn | Hoàn tất rỗng có thể được hiểu là không có ưu đãi; lỗi dịch vụ vẫn phải phân biệt. |
| Nhiều nguồn log độc lập | Dùng merge; một nguồn hoàn tất không dừng các nguồn khác. |
| Ghép hai danh sách theo vị trí | Dùng zip nếu cardinality tương thích; nếu không, quy định rõ xử lý phần dư. |
| Trạng thái cấu hình + sự kiện chính | Dùng withLatestFrom/combineLatest theo bên nào kích hoạt output; quy định TTL của cấu hình cuối. |
| Tải nhiều tài nguyên hữu hạn | Dùng forkJoin hoặc barrier nếu cần kết quả cuối của mọi nguồn. |
| Nguồn vô hạn, cần báo cáo định kỳ | Dùng window/buffer theo thời gian hoặc count, không đợi nguồn hoàn tất toàn bộ. |

## 11. Buffer, backpressure và phần tử không ghép được

Toán tử kết hợp nhiều đầu vào có thể phải giữ phần tử tạm thời trong bộ nhớ. Ví dụ, nếu A phát nhanh `A1...A1000` trong khi B chưa phát gì, `zip` có thể phải giữ các phần tử A để chờ B. Nếu B chậm vô hạn, buffer có nguy cơ tăng không giới hạn nếu operator và upstream không có cơ chế giới hạn phù hợp.

Các biện pháp:

- Dùng **bounded buffer** và quy định rõ khi đầy: backpressure, lỗi, drop hoặc spill ra nơi lưu bền vững.
- Giới hạn concurrency và prefetch của từng nhánh.
- Chọn `zip` chỉ khi cần ghép theo vị trí; tránh dùng nó để đồng bộ hai nguồn có tốc độ chênh lệch lớn mà không tính buffer.
- Dùng timeout/window để giới hạn thời gian chờ đối tác.
- Theo dõi số phần tử đang chờ ghép, độ lệch tốc độ, tuổi của phần tử cũ nhất và số phần tử bị bỏ.
- Khi một nguồn hoàn tất, giải phóng các phần tử không thể ghép còn lại theo chính sách rõ ràng.

Reactive Streams dùng `request(n)` để truyền demand, nhưng **backpressure không thay thế completion semantics**. Demand trả lời “subscriber muốn nhận thêm bao nhiêu phần tử”; completion trả lời “nguồn sẽ không còn phát phần tử nào nữa”. Một operator phải xử lý cả hai.

Ví dụ, `zip` có thể yêu cầu một lượng phần tử nhất định từ mỗi nguồn; nếu một nguồn hoàn tất, operator không nên tiếp tục yêu cầu vô hạn từ nguồn còn lại khi không thể tạo output. Ngược lại, `merge` vẫn cần demand từ downstream để điều tiết việc nhận dữ liệu của các nguồn đang hoạt động.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng zip cho hai nguồn không bảo đảm cùng cardinality | Phần tử dư ở nguồn dài hơn không tạo output. | Dùng keyed join/outer join hoặc biểu diễn phần thiếu. |
| Dùng merge nhưng kỳ vọng ghép cặp | Nhận các phần tử rời rạc, mất quan hệ tương ứng. | Dùng zip hoặc join theo khóa. |
| Dùng combineLatest cho dữ liệu phải đồng bộ cùng phiên bản | Giá trị mới của A có thể ghép với giá trị cũ của B. | Gắn version/sequence ID và kiểm tra trước khi phát. |
| Chờ mọi nguồn hoàn tất trong pipeline vô hạn | Output không bao giờ hoàn tất. | Dùng cửa sổ, snapshot hoặc trigger định kỳ. |
| Xem empty như lỗi hoặc fallback mà không có quy tắc | Kết quả nghiệp vụ không nhất quán. | Khai báo empty policy cho từng input. |
| Nuốt mọi lỗi thành giá trị mặc định | Mất dấu sự cố upstream, dữ liệu có vẻ hợp lệ. | Ghi nhận lỗi, phân biệt fallback với absence. |
| Không hủy nhánh còn chạy sau khi không thể tạo kết quả | Rò rỉ subscription, timer, I/O hoặc buffer. | Định nghĩa cancellation propagation. |
| Giữ giá trị cuối vô thời hạn | Dùng dữ liệu cũ để ra quyết định mới. | TTL, timestamp và chính sách stale value. |
| Retry toàn bộ graph mà không deduplicate | Output hoặc side effect bị lặp. | Event ID, idempotency và checkpoint. |

## 13. Kiểm thử completion semantics

Với mỗi operator nhiều đầu vào, nên có bộ test bao phủ ít nhất các tình huống:

1. **Cả hai nguồn đều phát rồi hoàn tất:** xác minh output và thứ tự.
2. **Nguồn A hoàn tất trước B sau khi đã phát dữ liệu:** kiểm tra B có tiếp tục và giá trị A cuối có được dùng không.
3. **Nguồn A hoàn tất rỗng:** kiểm tra output có hoàn tất rỗng, tiếp tục hay lỗi theo hợp đồng.
4. **Nguồn B hoàn tất trước khi A phát:** kiểm tra hành vi của operator phụ thuộc nguồn chính/nguồn phụ.
5. **Một nguồn lỗi trước phần tử đầu tiên:** kiểm tra fail-fast hoặc delay-error.
6. **Một nguồn lỗi sau vài phần tử:** kiểm tra output đã phát, retry và khả năng phát trùng.
7. **Downstream cancel:** xác minh các upstream được hủy và tài nguyên được giải phóng.
8. **Một nguồn rất nhanh, một nguồn rất chậm:** kiểm tra buffer, demand và memory.
9. **Một nguồn không bao giờ hoàn tất:** xác minh timeout, window hoặc snapshot.
10. **Giá trị cuối đã cũ:** xác minh stale policy của combineLatest/withLatestFrom.

Một bài test tốt không chỉ kiểm tra danh sách output; nó còn xác minh **thời điểm complete/error**, số lần cancel, số phần tử bị drop và số subscription được tạo.

## 14. Bài thực hành: ghép luồng báo giá và tồn kho

**Bối cảnh:** dịch vụ thương mại điện tử có ba nguồn:

- `PriceStream` phát các lần cập nhật giá theo `sku` rồi có thể hoàn tất sau khi nạp xong bảng giá.
- `StockStream` phát thay đổi tồn kho liên tục và có thể không bao giờ hoàn tất.
- `OrderStream` phát đơn hàng; mỗi đơn cần giá hiện tại và trạng thái tồn kho gần nhất.

**Yêu cầu thiết kế:**

1. Chọn toán tử để hợp nhất sự kiện tồn kho từ nhiều kho; giải thích vì sao một kho hoàn tất không dừng các kho còn lại.
2. Chọn cách kết hợp cập nhật giá với tồn kho; xác định bên nào kích hoạt output.
3. Nếu PriceStream hoàn tất sau khi phát giá cuối cùng, hệ thống có thể dùng giá cuối đến bao giờ? Khi nào phải đánh dấu giá stale?
4. Nếu PriceStream hoàn tất rỗng cho một SKU, đơn hàng đó nên chờ, báo lỗi hay chuyển xử lý thủ công?
5. Nếu StockStream không bao giờ hoàn tất, làm thế nào để báo cáo trạng thái và dừng xử lý một đơn cụ thể?
6. Xác định timeout, buffer limit, backpressure, cancellation và idempotency khi một nguồn lỗi rồi retry.

**Gợi ý kiến trúc:**

```mermaid
flowchart TB
    p["PriceStream"] --> pc["Giữ giá mới nhất theo sku"]
    s1["Kho A"] --> m["merge"]
    s2["Kho B"] --> m
    s3["Kho C"] --> m
    m --> sc["Tổng hợp tồn kho theo sku"]
    o["OrderStream"] --> k["keyBy(sku)"]
    pc --> j["Kết hợp giá + tồn kho mới nhất"]
    sc --> j
    k --> j
    j --> d["OrderDecision"]
    d --> out["Checkout / Review / Reject"]
```

Có thể dùng **merge** để hợp nhất các kho độc lập; một kho hoàn tất thì hai kho còn lại vẫn phát. Bảng giá có thể được nạp thành snapshot hữu hạn rồi giữ giá cuối theo SKU; cần TTL hoặc phiên bản để đánh dấu stale. Order là nguồn chính tạo quyết định, còn giá và tồn kho là trạng thái mới nhất; do đó một thiết kế theo ý nghĩa `withLatestFrom` có thể phù hợp nếu mỗi order chỉ cần một snapshot tại thời điểm xử lý. Nếu yêu cầu mỗi thay đổi giá/tồn kho cũng làm tính lại đơn đang mở, `combineLatest` hoặc keyed state có thể phù hợp hơn.

Nếu một SKU không có giá, cần phân biệt **không tồn tại trong snapshot hợp lệ** với **dịch vụ giá bị lỗi**. Nếu tồn kho đến chậm, đơn có thể chờ trong thời hạn quy định rồi chuyển `REVIEW`; không giữ buffer vô hạn. Khi đơn đã hoàn tất hoặc downstream cancel, cần giải phóng state chờ của đơn.

## 15. Ghi nhớ

**Một đầu vào kết thúc sớm không có một cách xử lý chung cho mọi toán tử.** `merge` tiếp tục với các nguồn còn hoạt động; `concat` chuyển sang nguồn kế tiếp; `zip` dừng khi không còn khả năng tạo bộ ghép; `combineLatest` có thể tiếp tục dùng giá trị cuối của nguồn đã hoàn tất; `withLatestFrom` lấy giá trị phụ mới nhất khi nguồn chính phát; `forkJoin` chờ kết quả cuối của các nguồn hữu hạn.

Khi thiết kế stream composition, hãy phân biệt **chưa có dữ liệu, hoàn tất rỗng, hoàn tất sau khi đã phát, lỗi và hủy**. Sau đó xác định input bắt buộc hay tùy chọn, chính sách fallback, TTL của giá trị cuối, timeout, buffer, backpressure và cancellation. Một hợp đồng hoàn tất rõ ràng giúp đồ thị xử lý đúng cả khi các nguồn có tốc độ, số lượng phần tử và vòng đời khác nhau.
