# Callback, future, promise và biểu diễn kết quả chưa sẵn sàng

Một thao tác có thể bắt đầu ở thời điểm này nhưng chỉ có kết quả sau đó. Ví dụ, chương trình gửi yêu cầu qua mạng, đọc tệp, chờ timer hoặc nhờ một worker tính toán. Nếu đơn vị thực thi phải đứng yên chờ kết quả, tài nguyên xử lý có thể bị giữ trong lúc không có công việc hữu ích. **Thực thi bất đồng bộ** (asynchronous execution) cho phép chương trình khởi động thao tác, tiếp tục làm việc khác và xử lý kết quả khi thao tác hoàn tất.

Runtime cần một cách biểu diễn trạng thái “chưa có kết quả”, một cơ chế thông báo khi kết quả sẵn sàng và một quy tắc chuyển kết quả hoặc lỗi đến nơi tiêu thụ. **Callback**, **future** và **promise** là ba khái niệm thường dùng để tổ chức phần giao tiếp đó. Chúng có thể được kết hợp: promise đại diện cho phía hoàn tất công việc, future cho phía chờ/nhận kết quả, còn callback hoặc continuation mô tả việc cần làm khi kết quả xuất hiện.

Trong module **RUNTIME_FUNDAMENTALS**, nội dung này nói về runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Tên API, cách đăng ký callback, khả năng hủy và chính sách thực thi continuation khác nhau giữa runtime; các nguyên tắc dưới đây tập trung vào trạng thái, luồng điều khiển, ownership và cách truyền kết quả.

## 1. Đồng bộ và bất đồng bộ

### 1.1. Thực thi đồng bộ

Trong cách gọi đồng bộ (synchronous call), bên gọi thường chỉ tiếp tục sau khi thao tác được gọi trả về kết quả hoặc lỗi:

~~~text
Bên gọi
   │
   ▼
Gọi thao tác
   │
   ▼
Thực hiện / chờ hoàn tất
   │
   ▼
Trả kết quả hoặc lỗi
   │
   ▼
Bên gọi tiếp tục
~~~

Nếu thao tác đọc tệp mất nhiều thời gian, thread gọi có thể bị block trong suốt thời gian đó. Cách làm này đơn giản và phù hợp khi thao tác ngắn, hoặc khi việc chờ không gây lãng phí đáng kể.

### 1.2. Thực thi bất đồng bộ

Trong cách tổ chức bất đồng bộ, bên gọi khởi động thao tác và nhận một biểu diễn cho kết quả sẽ có trong tương lai. Nó có thể tiếp tục công việc khác; khi thao tác hoàn tất, runtime thông báo hoặc cho phép lấy kết quả:

~~~text
Bên gọi
   │
   ▼
Khởi động thao tác bất đồng bộ
   │
   ├────────► Nhận handle kết quả chưa sẵn sàng
   │
   ▼
Tiếp tục công việc khác
   │                 Thao tác nền / I/O
   │                         │
   │                         ▼
   │                   Hoàn tất hoặc lỗi
   │                         │
   └──── thông báo / continuation / callback
                             │
                             ▼
                     Xử lý kết quả
~~~

Điểm cốt lõi là **thời điểm khởi động và thời điểm có kết quả được tách rời**. Bên gọi cần biết cách kiểm tra, chờ hoặc đăng ký xử lý khi kết quả sẵn sàng.

### 1.3. Bất đồng bộ không đồng nghĩa song song

Một thao tác bất đồng bộ có thể:

- Chờ I/O do hệ điều hành hoặc thiết bị thực hiện.
- Được event loop theo dõi rồi gọi continuation khi có sự kiện.
- Được đưa vào worker pool để tính toán trên thread khác.
- Được runtime chia thành các bước và luân phiên thực hiện trên cùng một thread.

Vì vậy:

- **Asynchronous** mô tả cách tổ chức chờ và tiếp tục sau khi thao tác hoàn tất.
- **Concurrent** mô tả nhiều công việc có thể tiến triển trong cùng khoảng thời gian.
- **Parallel** mô tả nhiều công việc thực sự chạy cùng lúc trên các đơn vị xử lý khác nhau.

Một event loop đơn luồng có thể xử lý nhiều thao tác bất đồng bộ mà không chạy mã ứng dụng song song. Ngược lại, worker pool có thể thực thi các công việc bất đồng bộ trên nhiều thread.

## 2. Kết quả chưa sẵn sàng và vòng đời của thao tác

### 2.1. Vì sao cần biểu diễn trạng thái pending?

Khi một thao tác chưa hoàn tất, chương trình chưa thể trả về một giá trị cuối cùng. Thay vì giả vờ có kết quả hoặc giữ thread chờ, runtime trả một đối tượng/handle đại diện cho kết quả trong tương lai.

Trạng thái phổ biến của một thao tác:

- **Pending:** đang thực hiện hoặc đang chờ; chưa có kết quả cuối cùng.
- **Fulfilled/Completed:** hoàn tất thành công và có giá trị kết quả.
- **Rejected/Failed:** hoàn tất với lỗi.
- **Cancelled:** bị hủy theo cơ chế được hỗ trợ.

Một số API mô hình hóa cancellation như một dạng lỗi; một số API dùng trạng thái riêng. Có hệ thống còn có trạng thái TimedOut hoặc Abandoned. Cần xem hợp đồng của runtime cụ thể.

~~~text
                 bắt đầu
                   │
                   ▼
                PENDING
             /      |       \
      thành công   lỗi       hủy
           │        │         │
           ▼        ▼         ▼
       COMPLETED  FAILED   CANCELLED
~~~

Trong nhiều mô hình promise/future, trạng thái kết thúc là terminal: một kết quả cuối cùng đã được công bố thì không thể thay bằng kết quả khác. API có thể quy định ngoại lệ riêng, nhưng bên dùng nên dựa vào hợp đồng hoàn tất một lần.

### 2.2. Giá trị kết quả và lỗi

Một handle kết quả bất đồng bộ cần biểu diễn cả hai khả năng:

~~~text
AsyncResult<T>
  ├── Pending
  ├── Success(value: T)
  └── Failure(error)
~~~

Đây là mô hình khái niệm. Một số API tách trạng thái và giá trị; một số dùng exception khi lấy kết quả; một số trả kiểu Result/Either; một số truyền lỗi như tham số callback.

Điều quan trọng là lỗi không được biến mất chỉ vì thao tác đã rời khỏi stack của bên gọi. Runtime cần một đường truyền lỗi đến bên tiêu thụ kết quả.

### 2.3. Một thao tác hoàn tất một lần hay nhiều lần?

Future/promise thường biểu diễn một kết quả cuối cùng cho một thao tác logic. Callback có thể được dùng theo nhiều kiểu:

- Callback hoàn tất một lần, nhận kết quả hoặc lỗi.
- Callback sự kiện được gọi nhiều lần khi có dữ liệu/sự kiện mới.
- Callback tiến độ được gọi nhiều lần rồi có một lần hoàn tất.

Không nên giả định mọi callback đều chỉ được gọi một lần. Hợp đồng cần nêu rõ số lần gọi, thứ tự, thread thực thi và cách hủy đăng ký.

## 3. Callback

### 3.1. Callback là gì?

**Callback** là một hàm hoặc thủ tục được truyền cho thành phần khác để thành phần đó gọi lại khi một sự kiện hoặc điều kiện xảy ra. Với thao tác bất đồng bộ, callback thường được dùng để xử lý kết quả khi công việc hoàn tất.

~~~text
Bên gọi
   │
   ├── khởi động thao tác
   └── đăng ký callback
             │
             ▼
       Thao tác tiếp tục
             │
             ▼
        Có kết quả
             │
             ▼
       Gọi callback(result)
             │
             ▼
       Bên gọi xử lý kết quả
~~~

Callback có thể được gọi bởi event loop, I/O completion thread, worker pool hoặc ngay trong thread hiện tại tùy API. Bên gọi cần biết callback chạy ở đâu và có thể chạy vào thời điểm nào.

### 3.2. Callback hoàn tất

Một callback hoàn tất có thể nhận kết quả và lỗi theo một hợp đồng:

~~~text
start_operation(input, callback)

callback(error, result):
    nếu error tồn tại:
        xử_lý_lỗi(error)
    ngược lại:
        xử_lý_kết_quả(result)
~~~

Đây là dạng error-first callback thường gặp trong một số hệ sinh thái, không phải chuẩn bắt buộc. API khác có thể dùng hai callback riêng, một đối tượng kết quả hoặc một kiểu dữ liệu trạng thái.

### 3.3. Callback có thể được gọi đồng bộ hay bất đồng bộ

Tên hàm có chữ async không đủ để kết luận callback luôn được gọi sau khi hàm khởi động trả về. Một số API có thể gọi callback ngay nếu kết quả đã sẵn sàng; một số bảo đảm callback luôn được đưa vào hàng đợi để chạy ở lượt sau.

~~~text
start_operation(callback)
  ├─ trường hợp A: callback chạy ngay trong lời gọi
  └─ trường hợp B: callback được lên lịch chạy sau
~~~

Nếu callback có thể chạy ngay, trạng thái bên gọi phải được chuẩn bị trước khi đăng ký hoặc gọi API. Nếu API bảo đảm defer callback, vẫn cần đọc tài liệu về thứ tự queue và thread thực thi.

### 3.4. Callback lồng nhau và callback hell

Khi một bước bất đồng bộ phụ thuộc kết quả bước trước, chương trình có thể lồng callback:

~~~text
đọc_cấu_hình(callback:
    tải_dữ_liệu(callback:
        xử_lý_dữ_liệu(callback:
            lưu_kết_quả(callback:
                thông_báo_hoàn_tất()
            )
        )
    )
)
~~~

Nhiều tầng lồng nhau làm luồng điều khiển khó đọc, khó xử lý lỗi thống nhất và khó quản lý cancellation. Hiện tượng này thường được gọi là **callback hell** hoặc pyramid of doom.

Các cách giảm độ phức tạp:

- Tách callback thành hàm có tên và trách nhiệm rõ ràng.
- Dùng một đường xử lý lỗi nhất quán.
- Dùng promise/future để ghép chuỗi thao tác.
- Dùng async state machine hoặc cú pháp await nếu runtime hỗ trợ.
- Gom các bước độc lập rồi chờ tất cả theo một primitive phù hợp.

### 3.5. Rủi ro của callback

- Callback chạy trên thread không mong đợi và truy cập dữ liệu không an toàn.
- Callback được gọi nhiều lần ngoài dự kiến.
- Callback không bao giờ được gọi do lỗi đăng ký hoặc thao tác không hoàn tất.
- Callback giữ tham chiếu đến đối tượng đã hết lifetime.
- Callback gọi ngược vào thành phần đang ở trạng thái cập nhật dở.
- Callback ném lỗi nhưng runtime không có cơ chế chuyển lỗi phù hợp.
- Callback chạy quá lâu và chặn event loop hoặc completion thread.

Hợp đồng callback nên xác định số lần gọi, thread/queue thực thi, thứ tự, xử lý lỗi, cancellation và ownership của dữ liệu truyền vào.

## 4. Future

### 4.1. Future là gì?

**Future** là một handle đại diện cho kết quả của một công việc sẽ hoàn tất trong tương lai. Bên tiêu thụ có thể giữ future để:

- Kiểm tra công việc đã hoàn tất chưa.
- Chờ kết quả.
- Lấy giá trị hoặc lỗi khi đã hoàn tất.
- Đăng ký continuation để xử lý khi kết quả sẵn sàng.
- Kết hợp future với các thao tác bất đồng bộ khác.

~~~text
Khởi động công việc
       │
       ▼
   Future<T>
       │
       ├── kiểm tra trạng thái
       ├── chờ kết quả
       ├── lấy giá trị/lỗi
       └── đăng ký continuation
~~~

Future thường là phía tiêu thụ (consumer) của kết quả. Nó không nhất thiết tự thực hiện công việc và cũng không nhất thiết cung cấp quyền hủy thao tác.

### 4.2. Future có thể chưa sẵn sàng

Một future có thể ở trạng thái pending. Khi đó, lấy kết quả theo cách blocking có thể khiến thread hiện tại chờ. Nếu kết quả đã sẵn sàng, thao tác lấy kết quả có thể trả ngay.

~~~text
future.status
    │
    ├── Pending ──► chờ / đăng ký continuation
    │
    ├── Success ──► lấy giá trị
    │
    └── Failure ──► nhận hoặc ném lỗi theo API
~~~

### 4.3. Future không đồng nghĩa thread hoặc task

Future là biểu diễn của kết quả và trạng thái hoàn tất. Công việc đứng sau future có thể chạy trên:

- Thread pool.
- Event loop.
- I/O subsystem của hệ điều hành.
- Thiết bị hoặc dịch vụ từ xa.
- Một task do runtime quản lý.

Một future không tự chứng minh có thread mới được tạo, cũng không bảo đảm công việc đang chạy song song.

### 4.4. Blocking wait/get và nguy cơ chặn

Một số API có thao tác wait hoặc get để chờ kết quả. Nếu gọi trên event loop thread hoặc worker duy nhất đang cần xử lý chính sự kiện làm future hoàn tất, chương trình có thể deadlock hoặc không tiến triển.

Ví dụ khái niệm:

~~~text
Event loop thread:
  future = start_async_io()
  future.get()          // block event loop

I/O completion:
  cần event loop xử lý để hoàn tất future
~~~

Nếu completion cần chính event loop đang bị block, future không thể hoàn tất. Vì vậy, cần dùng continuation/await không block hoặc chờ trên thread được phép block theo thiết kế.

## 5. Promise

### 5.1. Promise là gì?

**Promise** thường đại diện cho phía tạo hoặc hoàn tất một kết quả bất đồng bộ (producer). Thành phần sở hữu promise sẽ công bố một trong các kết quả cuối cùng:

- Hoàn tất thành công với một giá trị.
- Hoàn tất thất bại với một lỗi.
- Có thể chuyển sang cancelled nếu API hỗ trợ.

Trong nhiều thiết kế, promise tạo hoặc cấp ra một future tương ứng. Bên tiêu thụ giữ future; bên sản xuất giữ promise và hoàn tất nó.

~~~text
             Producer
                 │
                 ▼
              Promise
              /     \
       success      failure
           │           │
           └─────┬─────┘
                 ▼
             Future<T>
                 │
                 ▼
              Consumer
~~~

### 5.2. Hoàn tất promise

Mã giả:

~~~text
promise = create_promise()
future = promise.get_future()

thực_hiện_công_việc:
    nếu thành_công:
        promise.set_value(result)
    nếu thất_bại:
        promise.set_error(error)
~~~

Tên thao tác thực tế có thể là resolve/reject, set_value/set_exception hoặc complete/fail. Điều quan trọng là promise chịu trách nhiệm công bố kết quả cho future theo hợp đồng của API.

### 5.3. Hoàn tất một lần

Trong mô hình promise đơn kết quả, promise chỉ được hoàn tất một lần. Gọi set_value sau khi đã set_error, hoặc hoàn tất hai lần, có thể trả lỗi, ném exception hoặc vi phạm hợp đồng.

Nếu công việc tạo ra nhiều sự kiện hoặc nhiều phần dữ liệu theo thời gian, một future đơn lẻ thường không phải biểu diễn phù hợp. Khi đó có thể cần stream, observable, async iterator, channel hoặc queue.

### 5.4. Promise không tự chạy công việc

Promise mô tả quyền công bố kết quả; nó không nhất thiết tạo thread hoặc thực thi thao tác nền. Producer có thể là:

- Callback nhận completion từ I/O.
- Worker thực hiện tính toán.
- Thành phần nhận thông điệp từ tiến trình khác.
- Timer hoặc event source.
- Một tầng khác chuyển kết quả từ hệ thống bên ngoài.

Promise kết nối quá trình hoàn tất với bên đang giữ future.

## 6. Quan hệ giữa callback, future và promise

### 6.1. So sánh vai trò

| Khái niệm | Vai trò chính | Cách nhận kết quả |
|---|---|---|
| Callback | Mô tả hàm sẽ được gọi khi sự kiện/kết quả xảy ra | Runtime gọi hàm đã đăng ký |
| Future | Handle phía tiêu thụ cho kết quả trong tương lai | Chờ, lấy kết quả hoặc đăng ký continuation |
| Promise | Handle phía sản xuất để công bố kết quả cuối cùng | Set/resolve giá trị hoặc reject/fail |

### 6.2. Promise và future có thể là hai mặt của một kết quả

Một mô hình phổ biến:

1. Producer tạo promise.
2. Promise cung cấp future.
3. Consumer nhận future và đăng ký xử lý.
4. Producer hoàn tất promise bằng giá trị hoặc lỗi.
5. Future chuyển sang trạng thái terminal và consumer được thông báo.

Không phải API nào cũng dùng đúng tên hoặc phân chia quyền như vậy. Có hệ thống dùng một đối tượng promise/future kết hợp; có hệ thống chỉ trả future và quản lý producer bên trong runtime.

### 6.3. Callback có thể là cách triển khai continuation

Khi consumer đăng ký “làm việc này sau khi future hoàn tất”, runtime có thể lưu một callback nội bộ. Vì vậy callback và future không nhất thiết là hai lựa chọn loại trừ nhau:

~~~text
Future hoàn tất
      │
      ▼
Runtime lấy continuation đã đăng ký
      │
      ▼
Đưa callback vào queue phù hợp
      │
      ▼
Thực thi continuation
~~~

Future cung cấp biểu diễn trạng thái/kết quả; callback là một cách mô tả công việc tiếp theo.

## 7. Continuation và chaining

### 7.1. Continuation là gì?

**Continuation** là phần công việc được thực hiện sau khi một thao tác trước đó hoàn tất. Nó thể hiện “bước tiếp theo” trong luồng xử lý bất đồng bộ.

~~~text
Future A
   │ hoàn tất
   ▼
continuation: parse(data)
   │ hoàn tất
   ▼
continuation: save(result)
   │ hoàn tất
   ▼
continuation: notify()
~~~

### 7.2. Chaining

Future có thể cung cấp thao tác nối chuỗi: khi future đầu tiên thành công, continuation chạy và trả về giá trị hoặc future tiếp theo. Runtime tạo một chuỗi kết quả mới để đại diện cho toàn bộ chuỗi thao tác.

~~~text
Future A
   │ then(parse)
   ▼
Future B
   │ then(save)
   ▼
Future C
   │ then(notify)
   ▼
Future cuối
~~~

Nếu một bước thất bại, lỗi có thể truyền sang future tiếp theo mà không chạy nhánh thành công. Một continuation xử lý lỗi có thể khôi phục hoặc chuyển đổi lỗi để chuỗi tiếp tục.

### 7.3. Lỗi trong continuation

Runtime cần quy tắc cho trường hợp continuation:

- Trả về giá trị bình thường.
- Ném hoặc tạo lỗi.
- Trả về một future khác.
- Bị hủy hoặc không thể chạy.

Một mô hình phổ biến là lỗi do continuation phát sinh làm future đầu ra chuyển sang failed. Nếu continuation trả về future khác, future đầu ra có thể theo dõi kết quả của future đó thay vì coi future lồng nhau là giá trị cuối. Chi tiết phụ thuộc API.

### 7.4. Flattening

Nếu continuation trả về một future khác, thao tác flatten/unwrap có thể nối trạng thái của future bên trong vào future bên ngoài:

~~~text
Future<A>
   │ continuation trả Future<B>
   ▼
Future chứa Future<B>
   │ flatten
   ▼
Future<B>
~~~

Flattening giúp tránh nhiều tầng future lồng nhau và làm luồng lỗi/cancellation rõ hơn.

## 8. Kết hợp nhiều thao tác bất đồng bộ

### 8.1. Chờ tất cả (all/join)

Nếu nhiều thao tác độc lập cần hoàn tất trước khi xử lý tiếp, runtime có thể cung cấp primitive tương tự all, when-all hoặc join:

~~~text
Future A ──┐
Future B ──┼──► Chờ tất cả ───► Kết quả tổng hợp
Future C ──┘
~~~

Future tổng hợp thường chỉ hoàn tất khi tất cả future đầu vào đã hoàn tất. Chính sách lỗi có thể khác nhau: fail-fast khi một future lỗi, chờ tất cả rồi báo lỗi, hoặc giữ tập hợp kết quả/lỗi.

### 8.2. Chờ cái đầu tiên (any/race)

Một primitive tương tự any hoặc race hoàn tất khi một trong các thao tác đạt điều kiện quy định:

~~~text
Future A ──┐
Future B ──┼──► Chọn kết quả đầu tiên
Future C ──┘
~~~

Kết quả đầu tiên có thể là thành công hoặc lỗi tùy API. Các thao tác còn lại không nhất thiết tự động bị hủy; nếu muốn dừng chúng, cần cancellation riêng.

### 8.3. Timeout bằng race

Một thao tác có timeout có thể được tổ chức như cuộc đua giữa future công việc và future timer. Nếu timer hoàn tất trước, bên gọi nhận timeout. Nhưng điều đó không tự động dừng công việc gốc.

~~~text
Future công việc ──┐
                   ├──► Kết quả đầu tiên
Future timer ──────┘
~~~

Nếu thao tác gốc vẫn tiếp tục, cần quyết định cách xử lý kết quả đến muộn và liệu có thể hủy tài nguyên nền hay không.

## 9. Event loop và nơi continuation được thực thi

### 9.1. Event loop

Một event loop chờ các sự kiện như I/O completion, timer hoặc message. Khi sự kiện đến, nó đưa callback/continuation tương ứng vào hàng đợi và thực thi trên thread của loop.

~~~text
I/O / Timer / Message
          │
          ▼
    Event notification
          │
          ▼
    Ready callback queue
          │
          ▼
       Event loop
          │
          ▼
    Chạy continuation
~~~

Trong mô hình này, nhiều thao tác có thể đang chờ mà không cần mỗi thao tác giữ một thread riêng. Nhưng nếu một callback chạy quá lâu, event loop không thể xử lý các callback khác trong lúc đó.

### 9.2. Thread pool

Một runtime có thể đưa continuation vào thread pool. Worker rảnh lấy continuation từ queue và thực thi. Điều này cho phép công việc CPU-bound chạy song song, nhưng cũng tạo yêu cầu đồng bộ khi nhiều continuation truy cập dữ liệu chung.

### 9.3. Continuation có thể chạy inline

Một số API thực thi continuation ngay trên thread hoàn tất future nếu future đã sẵn sàng hoặc nếu chính sách cho phép inline execution. Một số API luôn enqueue continuation vào executor được chỉ định.

Khác biệt ảnh hưởng:

- Reentrancy và thứ tự lời gọi.
- Deadlock nếu callback chạy trong lúc đang giữ khóa.
- Thread affinity của UI hoặc tài nguyên.
- Độ trễ và khả năng công bằng giữa các task.

Nên xác định rõ executor/scheduler chịu trách nhiệm chạy continuation thay vì dựa vào giả định về thread hiện tại.

## 10. Await và state machine bất đồng bộ

### 10.1. Await là cách biểu diễn điểm tiếp tục

Một số runtime cung cấp cú pháp hoặc API tương tự await để diễn tả: nếu kết quả chưa sẵn sàng, tạm dừng task và tiếp tục phần sau khi kết quả có.

~~~text
async function xử_lý():
    dữ_liệu = await đọc_bất_đồng_bộ()
    kết_quả = await phân_tích_bất_đồng_bộ(dữ_liệu)
    await lưu_bất_đồng_bộ(kết_quả)
    return kết_quả
~~~

Đây là mã giả. Await không nhất thiết block thread. Runtime có thể lưu trạng thái cần thiết, đăng ký continuation và trả thread/worker về pool.

### 10.2. State machine phía sau

Một hàm bất đồng bộ có thể được biến thành state machine:

~~~text
START
  │
  ▼
Gọi đọc dữ liệu
  │
  ├── chưa xong ──► SUSPENDED_1
  │                    │ hoàn tất
  └────────────────────┘
                       ▼
                 Phân tích dữ liệu
                       │
                       ├── chưa xong ──► SUSPENDED_2
                       │                    │ hoàn tất
                       └────────────────────┘
                                            ▼
                                        Hoàn tất
~~~

Runtime lưu vị trí tiếp tục, các biến còn cần dùng và trạng thái lỗi/hủy. Khi thao tác chờ hoàn tất, state machine được lên lịch chạy tiếp.

### 10.3. Await không tự tạo song song

Nếu một task thực hiện hai lần await nối tiếp, thao tác thứ hai thường chỉ được khởi động sau khi lần đầu hoàn tất, trừ khi API có ngữ nghĩa khác. Nếu hai thao tác độc lập, có thể khởi động cả hai trước rồi chờ cả hai bằng primitive all/join phù hợp.

~~~text
future_A = start_A()
future_B = start_B()

a, b = await all(future_A, future_B)
~~~

Đây là khác biệt giữa tuần tự hóa hai lần chờ và chồng lấp hai thao tác độc lập.

## 11. Xử lý lỗi trong luồng bất đồng bộ

### 11.1. Lỗi không còn nằm trên stack gọi ban đầu

Với lời gọi đồng bộ, lỗi có thể truyền ngược qua stack đang hoạt động. Với thao tác bất đồng bộ, hàm khởi động có thể đã trả về từ lâu khi lỗi mới xảy ra. Vì vậy lỗi cần được lưu trong trạng thái kết quả và chuyển qua callback, future, promise hoặc task continuation.

### 11.2. Ba nơi lỗi có thể xuất hiện

- **Lỗi khởi động:** không thể tạo hoặc đăng ký thao tác, ví dụ tham số không hợp lệ hoặc thiếu tài nguyên ngay lúc gọi.
- **Lỗi thao tác:** I/O, tính toán hoặc dịch vụ bên ngoài thất bại sau khi thao tác đã bắt đầu.
- **Lỗi continuation:** mã xử lý kết quả tự phát sinh lỗi.

API có thể báo lỗi khởi động ngay bằng return/exception, còn lỗi thao tác được báo qua future/callback. Cần xử lý cả hai đường.

### 11.3. Không bỏ quên lỗi

Nếu future bị bỏ mà không ai quan sát lỗi, runtime có thể:

- Ghi log hoặc phát cảnh báo.
- Lưu lỗi đến khi future được đọc.
- Để lỗi không được xử lý theo hợp đồng API.

Không nên giả định runtime luôn tự ghi log mọi lỗi bất đồng bộ. Mỗi thao tác cần một nơi chịu trách nhiệm xử lý hoặc chuyển tiếp lỗi.

### 11.4. Lỗi khi nhiều future được kết hợp

Với all, cần biết liệu một lỗi có hủy các công việc còn lại hay không. Với any, cần biết lỗi đầu tiên có kết thúc cuộc đua hay chỉ thành công đầu tiên mới được chọn. Khi nhiều thao tác cùng lỗi, cần quyết định giữ lỗi đầu tiên, tập hợp lỗi hay kết quả từng phần.

## 12. Cancellation, timeout và kết quả đến muộn

### 12.1. Cancellation thường là hợp tác

Một yêu cầu hủy không bảo đảm thao tác dừng ngay. Nhiều API dùng cancellation token hoặc tín hiệu để thao tác kiểm tra tại điểm an toàn rồi dừng, giải phóng tài nguyên và hoàn tất với trạng thái cancelled.

~~~text
Pending operation
      │
      ├── hoàn tất bình thường ──► Success/Failure
      │
      └── nhận yêu cầu hủy
                │
                ▼
          Kiểm tra cancellation
                │
                ▼
          Dừng an toàn / cleanup
                │
                ▼
             Cancelled
~~~

Một thao tác I/O hoặc dịch vụ từ xa có thể không hỗ trợ hủy thực sự. Khi đó runtime có thể chỉ ngừng chờ kết quả ở phía gọi, trong khi công việc nền vẫn tiếp tục.

### 12.2. Timeout không đồng nghĩa cancellation

Timeout nói rằng bên gọi không còn muốn chờ quá thời hạn. Nó không nhất thiết chứng minh thao tác nền đã dừng hoặc không tạo tác động.

Ví dụ, một yêu cầu gửi đến dịch vụ bên ngoài có thể hoàn tất ở máy chủ sau khi client đã timeout. Nếu client thử lại mà không có idempotency key hoặc cơ chế đối soát, thao tác nghiệp vụ có thể bị thực hiện hai lần.

### 12.3. Kết quả đến muộn

Nếu bên gọi đã timeout hoặc hủy nhưng completion vẫn đến, runtime cần quy tắc:

- Bỏ qua kết quả nếu không còn người nhận.
- Ghi log hoặc thu thập trạng thái để đối soát.
- Hoàn tất cleanup tài nguyên.
- Không gọi callback đã hủy đăng ký.
- Không đánh thức task đã kết thúc hoặc bị hủy.

Một generation/token hoặc trạng thái terminal có thể giúp phân biệt completion của lần chờ cũ với lần thao tác mới.

## 13. Lifetime và ownership trong bất đồng bộ

### 13.1. Callback có thể chạy sau khi hàm đăng ký đã trả về

Hàm khởi động thao tác có thể kết thúc trong khi callback còn chờ I/O. Nếu callback giữ tham chiếu đến biến cục bộ hoặc đối tượng đã bị hủy, nó có thể gây use-after-free.

~~~text
hàm bắt_đầu():
    buffer = tạo_buffer()
    start_io(callback:
        xử_lý(buffer)
    )
    return

// callback có thể chạy sau khi hàm đã trả về
// buffer có thể đã hết lifetime nếu ownership không được giữ.
~~~

Phải bảo đảm dữ liệu được callback dùng vẫn sống đến khi callback hoàn tất hoặc bị hủy an toàn. Có thể sao chép dữ liệu, chuyển ownership hoặc dùng handle có lifetime được quản lý.

### 13.2. Promise/future cũng có lifetime

Promise bị hủy trước khi hoàn tất có thể khiến future tương ứng nhận broken-promise error, bị hủy hoặc rơi vào trạng thái phụ thuộc API. Future bị bỏ không nhất thiết hủy công việc nền.

Cần xác định ai giữ promise, ai giữ future và ai chịu trách nhiệm hoàn tất hoặc xử lý lỗi nếu producer kết thúc bất thường.

### 13.3. Không giữ tài nguyên lâu hơn cần thiết

Một continuation có thể giữ closure hoặc context chứa nhiều dữ liệu. Nếu future bị giữ trong cache hoặc queue lâu, các tham chiếu này có thể kéo dài lifetime của buffer, kết nối hoặc đối tượng lớn.

Hãy giải phóng tham chiếu không còn cần, hủy đăng ký callback khi phù hợp và giới hạn số thao tác pending.

## 14. Backpressure và giới hạn công việc đang chờ

### 14.1. Pending work có thể tăng không giới hạn

Nếu chương trình khởi động thao tác nhanh hơn tốc độ hoàn tất, số future pending và callback chờ có thể tăng liên tục. Mỗi thao tác có thể giữ metadata, buffer, kết nối hoặc tham chiếu đến đối tượng khác.

~~~text
Tốc độ submit > Tốc độ hoàn tất
             │
             ▼
      Pending queue tăng
             │
             ▼
   Bộ nhớ / kết nối / worker tăng tải
             │
             ▼
       Độ trễ và lỗi tăng
~~~

### 14.2. Backpressure

**Backpressure** giới hạn tốc độ nhận công việc dựa trên khả năng xử lý phía sau. Cách làm có thể gồm:

- Bounded queue.
- Giới hạn số future/task đang pending.
- Semaphore giới hạn số thao tác đồng thời.
- Batch hoặc gom yêu cầu.
- Từ chối hoặc trì hoãn nhận việc khi hệ thống quá tải.
- Áp dụng timeout và chính sách retry có giới hạn.

Bất đồng bộ giúp không block thread trong lúc chờ, nhưng không loại bỏ giới hạn tài nguyên. Một hệ thống vẫn có thể quá tải nếu nhận quá nhiều thao tác pending.

## 15. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| Block event loop bằng thao tác lấy future đồng bộ | Event loop không xử lý completion cần thiết | Dùng continuation/await không block |
| Callback lồng quá sâu | Khó đọc, khó xử lý lỗi và cancellation | Tách hàm hoặc dùng chaining/async state machine |
| Không xử lý lỗi future | Lỗi bị bỏ quên hoặc chỉ lộ ra muộn | Gắn handler lỗi và xác định owner của lỗi |
| Giả định callback luôn chạy sau khi hàm trả về | Reentrancy hoặc trạng thái chưa khởi tạo | Đọc hợp đồng callback và chuẩn bị state trước |
| Callback được gọi nhiều lần ngoài dự kiến | Xử lý trùng, cập nhật lặp | Xác định one-shot hay repeating callback; bảo vệ trạng thái |
| Future bị bỏ nhưng nghĩ công việc tự hủy | Công việc nền vẫn chạy và giữ tài nguyên | Dùng cancellation API riêng |
| Timeout nhưng thao tác vẫn có tác động | Retry tạo thao tác trùng | Idempotency key và đối soát kết quả |
| Continuation chạy trên thread không phù hợp | Vi phạm thread affinity hoặc data race | Chỉ định executor/scheduler |
| Closure giữ tham chiếu quá lâu | Tăng memory retention hoặc UAF nếu lifetime sai | Xác định ownership và giải phóng capture |
| Submit không giới hạn | Pending work và bộ nhớ tăng không kiểm soát | Bounded queue, semaphore và backpressure |
| Chờ future phụ thuộc chính worker đang block | Deadlock hoặc thread pool starvation | Tránh blocking wait trong worker cần xử lý completion |
| Ghép nhiều future nhưng không rõ lỗi | Mất lỗi hoặc hủy sai nhánh | Xác định fail-fast, collect-all và cancellation policy |

## 16. Ví dụ tổng hợp: tải dữ liệu và tạo báo cáo

Một dịch vụ cần đọc dữ liệu, tải metadata bổ sung, tạo báo cáo và lưu kết quả. Hai thao tác đầu độc lập:

~~~text
start_read_data() ──────┐
                       ├──► Khi cả hai xong
start_load_metadata() ─┘           │
                                   ▼
                              create_report
                                   │
                                   ▼
                               save_report
                                   │
                                   ▼
                                notify
~~~

### 16.1. Biểu diễn bằng future

~~~text
data_future = start_read_data()
meta_future = start_load_metadata()

combined = when_all(data_future, meta_future)

report_future = combined.then(results:
    create_report(results.data, results.metadata)
)

saved_future = report_future.then(save_report)
final_future = saved_future.then(notify)
~~~

Mã giả mô tả chuỗi phụ thuộc. Nếu create_report hoặc save_report trả về future, API chaining cần flatten để future cuối đại diện cho kết quả thực sự.

### 16.2. Luồng lỗi

- Nếu đọc dữ liệu thất bại, báo lỗi cho kết quả tổng hợp theo chính sách when_all.
- Nếu metadata thất bại, quyết định có thể dùng giá trị mặc định hay phải dừng.
- Nếu tạo báo cáo thất bại, không chạy bước lưu.
- Nếu lưu thành công nhưng gửi thông báo thất bại, kết quả nghiệp vụ có thể là “đã lưu, thông báo chưa gửi”, không nên coi toàn bộ thao tác đã thất bại theo cách làm mất thông tin.

### 16.3. Timeout và cancellation

Nếu bên gọi timeout khi đang chờ đọc dữ liệu, cần xác định có hủy cả hai thao tác đầu vào hay không. Nếu một thao tác đã hoàn tất và thao tác kia chưa xong, cleanup và xử lý kết quả đến muộn phải được quy định. Nếu lưu báo cáo đã thành công, việc timeout gửi thông báo không nên khiến hệ thống tạo lại báo cáo ngoài ý muốn.

Ví dụ cho thấy future/promise/callback không chỉ là cách viết cú pháp; chúng buộc thiết kế phải rõ ràng về dependency, lỗi, lifetime và trạng thái cuối.

## 17. Quy trình thiết kế một API bất đồng bộ

Khi thiết kế hoặc sử dụng một API bất đồng bộ, hãy xác định:

1. **Kết quả đại diện bằng gì?** Callback, future, promise, task, stream hay handle khác?
2. **Trạng thái nào được hỗ trợ?** Pending, success, failure, cancelled, timeout?
3. **Ai tạo và ai tiêu thụ kết quả?** Ai giữ promise, future hoặc callback?
4. **Hoàn tất mấy lần?** Một kết quả cuối cùng hay nhiều sự kiện?
5. **Callback/continuation chạy ở đâu?** Inline, event loop, worker pool hay executor chỉ định?
6. **Có thể block không?** Những thao tác wait/get nào an toàn trên thread hiện tại?
7. **Lỗi đi theo đường nào?** Lỗi khởi động, lỗi thao tác và lỗi continuation được chuyển ra sao?
8. **Cancellation có hiệu lực đến đâu?** Dừng thao tác thật hay chỉ ngừng chờ?
9. **Lifetime được bảo đảm thế nào?** Dữ liệu capture, buffer và tài nguyên còn sống đến lúc nào?
10. **Tải được giới hạn ra sao?** Có bounded queue, concurrency limit và backpressure không?

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Thực thi bất đồng bộ khác thực thi đồng bộ ở điểm nào?

**Trả lời:** Bên gọi có thể khởi động thao tác rồi tiếp tục mà không cần chờ kết quả ngay trong lời gọi; kết quả được nhận hoặc xử lý sau khi thao tác hoàn tất.

**Câu 2.** Bất đồng bộ có đồng nghĩa chạy song song không?

**Trả lời:** Không. Một event loop đơn luồng có thể điều phối nhiều thao tác bất đồng bộ mà không chạy mã ứng dụng song song.

**Câu 3.** Pending biểu thị điều gì?

**Trả lời:** Thao tác đã được khởi động hoặc đăng ký nhưng chưa có kết quả cuối cùng.

**Câu 4.** Callback là gì?

**Trả lời:** Một hàm được truyền cho thành phần khác để thành phần đó gọi khi sự kiện hoặc kết quả xảy ra.

**Câu 5.** Future và promise thường khác nhau thế nào?

**Trả lời:** Future thường là handle phía tiêu thụ để chờ/nhận kết quả; promise thường là handle phía sản xuất để công bố giá trị hoặc lỗi. Cách phân chia cụ thể tùy API.

**Câu 6.** Future có nhất thiết tạo một thread mới không?

**Trả lời:** Không. Future biểu diễn trạng thái và kết quả; công việc có thể chạy trên event loop, worker pool, I/O subsystem hoặc cơ chế khác.

**Câu 7.** Vì sao blocking wait trong event loop có thể gây deadlock?

**Trả lời:** Nếu chính event loop cần xử lý completion để hoàn tất future, việc block loop ngăn completion được xử lý.

**Câu 8.** Continuation là gì?

**Trả lời:** Phần công việc được thực hiện sau khi thao tác bất đồng bộ trước đó hoàn tất.

**Câu 9.** Timeout có tự động hủy thao tác nền không?

**Trả lời:** Không. Timeout có thể chỉ kết thúc thời gian chờ của bên gọi; thao tác nền cần cơ chế cancellation riêng.

**Câu 10.** Vì sao callback cần quy tắc lifetime rõ ràng?

**Trả lời:** Callback có thể chạy sau khi hàm đăng ký đã trả về. Dữ liệu hoặc đối tượng callback tham chiếu phải còn sống đến khi callback hoàn tất hoặc bị hủy an toàn.

**Câu 11.** Vì sao cần backpressure trong hệ thống bất đồng bộ?

**Trả lời:** Để giới hạn số thao tác pending và tránh queue, bộ nhớ, kết nối hoặc worker tăng không kiểm soát khi tốc độ nhận việc cao hơn tốc độ hoàn tất.

## 19. Tóm lược tư duy

Thực thi bất đồng bộ tách thời điểm khởi động công việc khỏi thời điểm có kết quả. Khi công việc chưa hoàn tất, runtime cần biểu diễn trạng thái **pending** và một cách thông báo hoặc tiếp tục khi kết quả trở nên sẵn sàng.

**Callback** mô tả hàm được gọi khi sự kiện xảy ra. **Future** là handle phía tiêu thụ cho kết quả trong tương lai. **Promise** thường là handle phía sản xuất để công bố giá trị hoặc lỗi. Continuation và chaining nối các bước bất đồng bộ; event loop hoặc worker pool quyết định nơi chúng được thực thi.

Các vấn đề cần thiết kế rõ gồm lỗi, cancellation, timeout, kết quả đến muộn, thread thực thi, lifetime dữ liệu và backpressure. Bất đồng bộ không tự tạo song song và cũng không loại bỏ giới hạn tài nguyên. Hiểu đúng các trạng thái và hợp đồng này giúp xây dựng runtime và phần mềm bất đồng bộ có thể dự đoán, an toàn và dễ chẩn đoán.
