# Kết hợp các giá trị mới nhất và hợp đồng phát kết quả

> **Ý chính:** Phép kết hợp *latest* giữ lại giá trị mới nhất đã nhận từ mỗi nguồn. Khi tất cả nguồn đã cung cấp ít nhất một giá trị, mỗi lần một nguồn cập nhật có thể tạo ra kết quả mới bằng cách kết hợp **giá trị mới của nguồn đó với giá trị mới nhất đang giữ của các nguồn còn lại**. Vì vậy, cần xác định rõ **khi nào kết quả đầu tiên được phát, sự kiện nào kích hoạt lần phát tiếp theo và một kết quả đại diện cho trạng thái nào**.

Bài học thuộc chương **Kết hợp luồng** của module **DATAFLOW_PROGRAMMING**. Nội dung tập trung vào `combineLatest` và hợp đồng phát kết quả trong các pipeline dataflow/reactive, liên hệ với `zip`, `merge`, `withLatestFrom`, xử lý trạng thái, thời gian, thứ tự, backpressure và Project Reactor.

## 1. Bài toán: kết hợp lựa chọn và số lượng hiện tại

Một màn hình đặt hàng có hai luồng trạng thái độc lập:

- `product`: sản phẩm đang được chọn.
- `quantity`: số lượng người dùng muốn mua.

Mỗi khi một trong hai thay đổi, màn hình cần hiển thị giá trị kết hợp mới nhất:

~~~text
product:  Coffee ─────────────── Tea ───────────────
quantity:          1 ───── 2 ─────────────── 3 ─────
output:            Coffee × 1
                          Coffee × 2
                                      Tea × 2
                                                Tea × 3
~~~

Lúc `product` phát `Coffee` nhưng `quantity` chưa phát giá trị nào, hệ thống chưa có đủ dữ liệu để tạo kết quả. Khi `quantity` phát `1`, kết quả đầu tiên xuất hiện. Sau đó, bất kỳ nguồn nào cập nhật cũng có thể tạo một kết quả mới dựa trên cặp giá trị mới nhất.

~~~mermaid
flowchart LR
    P["product stream"] --> LP["Giữ product mới nhất"]
    Q["quantity stream"] --> LQ["Giữ quantity mới nhất"]
    LP --> C["combineLatest"]
    LQ --> C
    C --> O["product × quantity"]
~~~

Đây là mẫu **kết hợp trạng thái mới nhất**, thường dùng cho giao diện, cấu hình động, telemetry, dashboard và các phép tính phụ thuộc vào nhiều giá trị thay đổi theo thời gian.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích quy tắc lưu giá trị mới nhất và điều kiện phát kết quả đầu tiên của `combineLatest`.
2. Phân biệt `combineLatest` với `zip`, `merge`, `withLatestFrom` và `sample`.
3. Viết ví dụ kết hợp nhiều nguồn bằng Project Reactor.
4. Xác định hợp đồng về trigger, giá trị đầu vào, thứ tự, completion và error.
5. Nhận diện trường hợp kết quả mới nhất không phải một snapshot đồng bộ hoặc một giao dịch nhất quán.
6. Thiết kế giới hạn lưu lượng, backpressure và chính sách xử lý trạng thái cũ.

## 2. Ngữ nghĩa của combineLatest

Giả sử có hai nguồn A và B. Bộ kết hợp duy trì hai ô trạng thái:

~~~text
latestA = chưa có giá trị
latestB = chưa có giá trị
~~~

Khi nhận một phần tử từ A, cập nhật `latestA`. Khi nhận một phần tử từ B, cập nhật `latestB`. **Chỉ khi cả hai ô đã có giá trị**, bộ kết hợp mới có thể tạo một kết quả đầy đủ.

Quy tắc tổng quát:

1. Mỗi nguồn phát giá trị mới.
2. Runtime cập nhật giá trị mới nhất của nguồn vừa phát.
3. Nếu vẫn còn nguồn chưa từng phát, chưa phát kết quả.
4. Nếu tất cả nguồn đã có giá trị, gọi hàm kết hợp với bộ giá trị mới nhất.
5. Mỗi lần một nguồn phát tiếp theo, cập nhật ô tương ứng và tạo kết quả mới theo hợp đồng của toán tử.

Với N nguồn `S_1, S_2, \ldots, S_N`, trạng thái kết hợp có dạng:

\[
L = (l_1, l_2, \ldots, l_N)
\]

trong đó `l_i` là giá trị mới nhất đã nhận từ nguồn `S_i`. Khi mọi `l_i` đều tồn tại, một tín hiệu mới từ bất kỳ nguồn nào cũng có thể làm phát kết quả:

\[
R = f(l_1, l_2, \ldots, l_N)
\]

Đây là mô tả ngữ nghĩa. Việc giữ trạng thái, tuần tự hóa tín hiệu, xếp hàng và điều phối demand cụ thể phụ thuộc implementation.

### 2.1. Ví dụ theo dòng thời gian

Giả sử hai nguồn phát theo thứ tự sau:

| Thời điểm | Sự kiện | latest A | latest B | Kết quả |
| --- | --- | --- | --- | --- |
| `t_1` | A phát `a1` | `a1` | Chưa có | Chưa phát |
| `t_2` | B phát `b1` | `a1` | `b1` | `(a1, b1)` |
| `t_3` | A phát `a2` | `a2` | `b1` | `(a2, b1)` |
| `t_4` | B phát `b2` | `a2` | `b2` | `(a2, b2)` |
| `t_5` | B phát `b3` | `a2` | `b3` | `(a2, b3)` |

Đầu ra là:

~~~text
(a1, b1)
(a2, b1)
(a2, b2)
(a2, b3)
~~~

Không có kết quả tại `t_1` vì B chưa có giá trị. Sau `t_2`, mỗi cập nhật đều tạo kết quả mới, trong đó giá trị chưa đổi từ nguồn còn lại được tái sử dụng.

**Không phải** mỗi kết quả đại diện cho một cặp phần tử mới có cùng vị trí. `(a2, b1)` dùng `b1` đã phát trước đó; nó không đợi `b2`.

### 2.2. Một nguồn phát nhiều lần trước khi nguồn kia phát lần đầu

~~~text
A: a1 ─── a2 ─── a3 ─────────────
B:                         b1 ──
output:                    (a3,b1)
~~~

Khi B cuối cùng phát `b1`, giá trị mới nhất của A là `a3`. `a1` và `a2` không được ghép thành các cặp kết quả riêng vì thời điểm đó chưa có giá trị B để kết hợp.

Điều này quan trọng khi thiết kế nguồn trạng thái: nếu muốn có kết quả ngay từ đầu, mỗi nguồn cần một **giá trị khởi tạo hợp lệ** hoặc một cách biểu diễn trạng thái chưa sẵn sàng.

## 3. Hợp đồng phát kết quả cần được định nghĩa

`combineLatest` không chỉ là hàm ghép các tham số. Nó tạo ra một hợp đồng quan sát được bởi downstream. Trước khi sử dụng, cần trả lời các câu hỏi sau:

| Thành phần hợp đồng | Câu hỏi | Hành vi thường gặp của combineLatest |
| --- | --- | --- |
| **Khởi tạo** | Khi nào có kết quả đầu tiên? | Sau khi mỗi nguồn đã phát ít nhất một giá trị |
| **Trigger** | Sự kiện nào tạo kết quả mới? | Mỗi tín hiệu mới từ bất kỳ nguồn nào sau khi khởi tạo |
| **Giá trị** | Đầu vào của hàm kết hợp là gì? | Bộ giá trị mới nhất của tất cả nguồn |
| **Lặp** | Có phát lại kết quả nếu giá trị không đổi? | Có thể; không tự động loại bản sao theo giá trị |
| **Thứ tự** | Các cập nhật gần đồng thời được quan sát ra sao? | Theo thứ tự tín hiệu mà runtime tuần tự hóa/xử lý; không có đồng hồ toàn cục |
| **Completion** | Khi nguồn hoàn tất thì sao? | Giá trị cuối của nguồn đã phát có thể tiếp tục được giữ trong khi nguồn khác còn hoạt động |
| **Error** | Một nguồn lỗi thì sao? | Thông thường lỗi lan tới luồng kết hợp và kết thúc nó |
| **Hủy** | Downstream hủy thì sao? | Subscription nguồn được hủy theo giao thức và implementation |

Đây là hành vi phổ biến của toán tử combineLatest; cần đọc tài liệu của thư viện cụ thể, nhất là các biến thể `delayError`, nguồn rỗng và overload nhiều nguồn.

### 3.1. Kết quả đầu tiên và giá trị khởi tạo

Một nguồn chưa phát giá trị đồng nghĩa bộ kết hợp chưa thể tạo một tuple đầy đủ. Có ba cách xử lý:

- **Chờ dữ liệu thật:** phù hợp khi chưa có trạng thái nào đáng tin cậy.
- **Phát giá trị khởi tạo:** dùng khi ứng dụng có giá trị mặc định được nghiệp vụ công nhận, ví dụ số lượng ban đầu bằng 1.
- **Biểu diễn trạng thái chưa sẵn sàng:** dùng kiểu dữ liệu như `Optional`, `Maybe` hoặc một trạng thái `Loading/Unknown`, thay vì giả vờ đã có giá trị thật.

Trong Reactor, `startWith` có thể chèn giá trị ban đầu vào một nguồn:

~~~java
Flux<Integer> quantityWithInitial = quantity.startWith(1);
~~~

Giá trị `1` ở đây phải là **giá trị khởi tạo hợp lệ**. Nếu số lượng chưa được người dùng chọn và mặc định 1 làm sai nghiệp vụ, không được thêm chỉ để ép `combineLatest` phát sớm.

`defaultIfEmpty` có ngữ nghĩa khác: nó chỉ phát giá trị mặc định nếu nguồn hoàn tất mà không phát phần tử nào; nó không phát ngay một giá trị trong lúc nguồn còn đang hoạt động.

### 3.2. Completion của các nguồn

Với ngữ nghĩa combineLatest phổ biến:

- Nếu một nguồn đã phát giá trị rồi hoàn tất, giá trị cuối của nó vẫn có thể được giữ để kết hợp với các cập nhật tiếp theo từ nguồn khác.
- Khi tất cả nguồn hoàn tất, luồng kết hợp hoàn tất.
- Nếu một nguồn hoàn tất mà chưa từng phát giá trị, không thể tạo bộ giá trị đầy đủ; nhiều implementation sẽ hoàn tất kết hợp mà không phát kết quả.

Ví dụ:

~~~text
A: a1 ─ a2 ─ complete
B:    b1 ─────── b2 ─ complete
output:
     (a1,b1)
         (a2,b1)
                  (a2,b2)
~~~

Sau khi A hoàn tất, `a2` vẫn là giá trị mới nhất để kết hợp với `b2`. Không có cập nhật A mới, nên không phát thêm kết quả chỉ vì A hoàn tất.

### 3.3. Error và hủy

Thông thường, lỗi từ một nguồn làm luồng kết hợp lỗi và kết thúc. Một số thư viện cung cấp biến thể trì hoãn lỗi, nhưng cần xem rõ:

- Có tiếp tục tiêu thụ các nguồn còn lại không?
- Kết quả đã phát trước lỗi có được giữ không?
- Lỗi được phát ngay hay đợi các nguồn hoàn tất?
- Hủy nguồn còn lại có dừng được tác vụ I/O bên ngoài không?

Nếu mỗi nguồn là một dịch vụ độc lập, có thể cần biến lỗi thành **trạng thái dữ liệu** (ví dụ `ServiceState.Error`) để dashboard vẫn hiển thị trạng thái các dịch vụ còn lại. Cách này thay đổi hợp đồng đầu ra: lỗi không còn là tín hiệu terminal của cả pipeline.

## 4. Phân biệt combineLatest với các phép kết hợp khác

Các toán tử sau đều có thể nhận nhiều nguồn, nhưng ý nghĩa phát kết quả khác nhau:

| Toán tử | Khi nào phát? | Ghép dữ liệu thế nào? | Tình huống phù hợp |
| --- | --- | --- | --- |
| **combineLatest** | Sau khi tất cả nguồn có giá trị, mỗi cập nhật từ bất kỳ nguồn nào | Lấy giá trị mới nhất từ từng nguồn | Kết hợp trạng thái hiện tại |
| **zip** | Khi mỗi nguồn có phần tử tiếp theo tương ứng | Ghép theo vị trí/phần tử thứ N | Ghép các chuỗi có quan hệ theo thứ tự |
| **merge** | Khi một nguồn bất kỳ phát | Chuyển tiếp từng phần tử riêng, không tạo tuple | Hợp nhất sự kiện cùng kiểu |
| **withLatestFrom** | Khi nguồn chính phát | Lấy phần tử nguồn chính và giá trị mới nhất từ nguồn phụ | Chỉ phản ứng theo sự kiện chính |
| **sample** | Khi nguồn lấy mẫu phát hoặc theo nhịp lấy mẫu | Đọc giá trị mới nhất tại thời điểm lấy mẫu | Snapshot định kỳ, giảm tần suất cập nhật |

### 4.1. combineLatest và zip

~~~text
A: a1 ───── a2 ───── a3 ─────
B:    b1 ───── b2 ───── b3 ──

zip:
   (a1,b1)   (a2,b2)   (a3,b3)

combineLatest:
   (a1,b1)   (a2,b1)   (a2,b2)   (a3,b2)   (a3,b3)
~~~

`zip` đợi phần tử tương ứng ở mỗi nguồn và tiêu thụ chúng thành cặp. `combineLatest` giữ giá trị cũ để tái sử dụng khi một nguồn khác phát.

Nếu A phát 100 lần nhưng B chỉ phát một lần, `combineLatest` có thể phát nhiều kết quả dùng cùng giá trị B đó. `zip` chỉ tạo tối đa số cặp tương ứng với số phần tử của nguồn ngắn hơn.

### 4.2. combineLatest và withLatestFrom

Giả sử dashboard có luồng `refreshClick` và luồng `configuration`:

- `combineLatest(refreshClick, configuration)` phát khi **click hoặc cấu hình** thay đổi, sau khi cả hai có giá trị.
- `withLatestFrom(configuration)` đặt `refreshClick` làm nguồn chính: chỉ khi **click** phát, nó mới kết hợp với cấu hình mới nhất.

Đây là khác biệt quan trọng giữa “mọi thay đổi đều cần cập nhật kết quả” và “chỉ sự kiện chính mới yêu cầu tạo kết quả”.

Không phải mọi thư viện đều có đúng tên hoặc đúng overload `withLatestFrom`; đây là ngữ nghĩa phổ biến trong các thư viện reactive. Khi dùng Project Reactor, hãy kiểm tra API sẵn có hoặc mô hình hóa bằng các toán tử phù hợp, không giả định một phương thức không có trong phiên bản đang dùng.

### 4.3. combineLatest và sample

`combineLatest` phản ứng với từng cập nhật nguồn sau khi khởi tạo. Nếu một nguồn phát rất nhanh, đầu ra cũng có thể rất nhanh.

`sample` thường chỉ lấy giá trị mới nhất khi một nguồn clock/tick phát hoặc tại thời điểm lấy mẫu. Ví dụ dashboard chỉ cần cập nhật 4 lần mỗi giây, dù telemetry đến hàng nghìn lần mỗi giây. Có thể kết hợp `sample` hoặc `throttle` với logic latest tùy thư viện.

## 5. Ví dụ Project Reactor: kết hợp hai nguồn trạng thái

Project Reactor cung cấp `Flux.combineLatest`. Ví dụ dưới dùng `Sinks.Many` để phát các giá trị theo thứ tự kiểm soát, giúp quan sát rõ điều kiện khởi tạo và trigger.

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;

public class CombineLatestDemo {
    public static void main(String[] args) {
        Sinks.Many<String> product =
            Sinks.many().multicast().onBackpressureBuffer();

        Sinks.Many<Integer> quantity =
            Sinks.many().multicast().onBackpressureBuffer();

        Flux<String> view = Flux.combineLatest(
            product.asFlux(),
            quantity.asFlux(),
            (name, count) -> name + " x " + count
        );

        // Đăng ký trước khi phát dữ liệu.
        view.subscribe(System.out::println);

        product.tryEmitNext("Coffee");
        // Chưa in: quantity chưa có giá trị.

        quantity.tryEmitNext(1);
        // Coffee x 1

        quantity.tryEmitNext(2);
        // Coffee x 2

        product.tryEmitNext("Tea");
        // Tea x 2

        quantity.tryEmitNext(3);
        // Tea x 3

        product.tryEmitComplete();
        quantity.tryEmitComplete();
    }
}
~~~

Đọc từng bước:

1. `product` và `quantity` là hai nguồn phát độc lập.
2. `Flux.combineLatest` đăng ký vào cả hai nguồn và giữ giá trị mới nhất.
3. `Coffee` chưa tạo đầu ra vì chưa có số lượng.
4. Khi số lượng `1` xuất hiện, bộ giá trị đầu tiên đầy đủ được tạo.
5. Những lần cập nhật tiếp theo của bất kỳ nguồn nào đều tạo snapshot kết hợp mới.
6. Khi hai nguồn hoàn tất, luồng kết hợp hoàn tất.

Ví dụ này dùng multicast sink có buffer để minh họa. Trong hệ thống thật, phải chọn loại sink/adapter và giới hạn buffer phù hợp; không nên xem cấu hình buffer trong ví dụ là chính sách quá tải mặc định cho production.

### 5.1. Kết hợp ba nguồn

Giả sử cần kết hợp:

- Trạng thái dịch vụ thanh toán.
- Số lượng đơn hàng đang chờ.
- Ngưỡng cảnh báo cấu hình.

~~~java
Flux.combineLatest(
    paymentState,
    pendingOrders,
    alertThreshold,
    (state, pending, threshold) ->
        new DashboardState(state, pending, pending >= threshold)
);
~~~

Đây là dạng minh họa API; các nguồn và `DashboardState` do ứng dụng định nghĩa. Khi cả ba đã phát giá trị, mỗi cập nhật từ một nguồn đều tạo một `DashboardState` dùng hai giá trị mới nhất còn lại.

Nếu `pendingOrders` thay đổi liên tục, kết quả có thể phát nhiều lần trong khi `paymentState` và `alertThreshold` giữ nguyên. Điều đó phù hợp với dashboard phản ánh trạng thái mới nhất, nhưng có thể không phù hợp nếu downstream chỉ cần cảnh báo khi **ngưỡng bị vượt qua lần đầu**. Khi ấy cần thêm so sánh trạng thái trước/sau hoặc toán tử phát hiện chuyển trạng thái.

## 6. Giá trị mới nhất không đồng nghĩa snapshot đồng bộ

Đây là giới hạn quan trọng nhất khi dùng latest.

Giả sử hai dịch vụ cập nhật cùng một quy trình:

~~~text
Account service: balance = 100  ───────── balance = 80
Order service:   pending = 2 ─── pending = 3
~~~

`combineLatest` có thể tạo các kết quả:

~~~text
(balance=100, pending=2)
(balance=100, pending=3)
(balance=80,  pending=3)
~~~

Mỗi kết quả dùng giá trị mới nhất **mà bộ kết hợp đã quan sát được** tại thời điểm xử lý tín hiệu. Nhưng hai giá trị có thể được tạo ra ở các thời điểm khác nhau, thậm chí phản ánh hai phiên bản nghiệp vụ không cùng một giao dịch.

Ví dụ `balance=80` đã được cập nhật sau khi đơn hàng được tạo, nhưng `pending=2` vẫn là giá trị cũ vì nguồn order chưa phát sự kiện mới. Kết quả kết hợp có thể là một trạng thái **tạm thời hợp lệ theo luồng tín hiệu**, nhưng không phải snapshot nhất quán của toàn bộ hệ thống.

### 6.1. Khi nào latest là đủ?

Latest phù hợp khi câu hỏi nghiệp vụ là:

- “Giá trị gần nhất của từng cảm biến hiện là bao nhiêu?”
- “Cấu hình hiện tại kết hợp với trạng thái dịch vụ hiện tại tạo ra màn hình nào?”
- “Khi người dùng thay đổi bộ lọc hoặc khoảng thời gian, kết quả xem trước nên phản ánh lựa chọn mới nhất nào?”

### 6.2. Khi nào phải dùng timestamp, version hoặc keyed join?

Nếu yêu cầu là “hai bản ghi thuộc cùng một giao dịch”, “dữ liệu tại cùng một thời điểm” hoặc “mọi trường đều thuộc cùng một phiên bản”, cần thêm hợp đồng:

- **Timestamp:** gắn thời điểm phát sinh và quy tắc chấp nhận độ lệch.
- **Version/sequence:** chỉ kết hợp những phiên bản tương thích hoặc tăng dần theo cùng khóa.
- **Correlation key:** ghép các sự kiện cùng `orderId`, `transactionId` hoặc `requestId`.
- **Window/watermark:** xác định phạm vi thời gian và xử lý dữ liệu đến muộn.
- **Snapshot từ nguồn nhất quán:** nếu cần tính nhất quán giao dịch, lấy trạng thái từ một nguồn có transaction/version chung.

`combineLatest` tự nó không thực hiện transaction, không đồng bộ đồng hồ và không kiểm tra các giá trị thuộc cùng một phiên bản.

## 7. Cập nhật gần đồng thời và thứ tự đầu ra

Hai nguồn có thể phát gần như cùng lúc. Nếu A và B đều cập nhật sau khi đã khởi tạo, bộ kết hợp có thể xử lý hai tín hiệu theo một thứ tự tuần tự nào đó:

~~~text
Trạng thái trước: (a1, b1)

A phát a2:
    (a2, b1)

B phát b2:
    (a2, b2)
~~~

Hoặc nếu B được xử lý trước:

~~~text
Trạng thái trước: (a1, b1)

B phát b2:
    (a1, b2)

A phát a2:
    (a2, b2)
~~~

Cả hai trình tự đều có thể hợp lệ. Không được giả định hai cập nhật gần nhau sẽ luôn được gộp thành **một** kết quả duy nhất `(a2,b2)`. Tùy runtime, hai snapshot trung gian có thể được phát.

Nếu chỉ muốn phát kết quả khi **cả hai nguồn đã thay đổi trong cùng một chu kỳ**, `combineLatest` chưa đủ; cần thiết kế barrier, zip theo chu kỳ, window/timestamp hoặc một giao thức phiên bản rõ ràng.

### 7.1. Hàm kết hợp nên thuần và nhanh

Hàm `combinator` được gọi nhiều lần, mỗi lần một nguồn cập nhật. Vì vậy:

- Ưu tiên phép tính thuần, không ghi cơ sở dữ liệu hoặc gửi email trực tiếp.
- Tránh gọi API chặn lâu bên trong hàm kết hợp.
- Không giả định mỗi cặp giá trị chỉ xuất hiện một lần.
- Nếu kết quả giống lần trước và không cần phát lại, cân nhắc `distinctUntilChanged` với quy tắc so sánh phù hợp.
- Nếu cần side effect, tách thành bước riêng có idempotency và quản lý lỗi.

Một nguồn có thể phát lại cùng giá trị; nhiều implementation không tự loại trùng. Hợp đồng đầu ra nên nêu rõ có cần phát mọi tín hiệu hay chỉ phát khi **giá trị kết quả thực sự thay đổi**.

## 8. Backpressure và nguồn phát nhanh

Giả sử:

- Nguồn A cập nhật 100 lần/giây.
- Nguồn B cập nhật 2 lần/giây.
- Downstream chỉ xử lý 20 kết quả/giây.

Sau khi cả hai nguồn đã khởi tạo, mỗi lần A hoặc B cập nhật đều có thể kích hoạt phép kết hợp. Lưu lượng kết quả tiềm năng gần với tổng số tín hiệu cập nhật của hai nguồn (trừ các trường hợp kết thúc, lọc hoặc giới hạn khác), chứ không phải chỉ 2 kết quả/giây.

`combineLatest` thường chỉ cần giữ **một giá trị mới nhất cho mỗi nguồn** về mặt trạng thái kết hợp, nhưng runtime vẫn có thể cần queue để phối hợp tín hiệu và demand. Vì vậy, không thể suy ra bộ nhớ toàn pipeline luôn chỉ là O(số nguồn).

Các lựa chọn kiểm soát:

1. **Backpressure:** để downstream yêu cầu số phần tử phù hợp với khả năng tiêu thụ khi nguồn hỗ trợ Reactive Streams.
2. **Sample/throttle/debounce:** chỉ phát theo nhịp hoặc sau một khoảng yên lặng nếu nghiệp vụ cho phép.
3. **Distinct:** bỏ kết quả không thay đổi để giảm cập nhật dư thừa.
4. **Bounded buffer:** giới hạn số tín hiệu chờ; định nghĩa hành vi khi đầy.
5. **Tách luồng:** tần suất cao dùng cho xử lý chi tiết, luồng latest riêng dùng cho dashboard.
6. **Giám sát:** đo tốc độ nguồn, số kết quả, queue depth, độ trễ và số lần drop/error.

Trong Reactive Streams, `Subscription.request(n)` thể hiện demand theo số phần tử, không phải tốc độ theo giây. Nếu nguồn bên ngoài là push-only và không thể làm chậm, adapter phải có chính sách buffer, drop, sampling, lưu hàng đợi hoặc báo quá tải.

## 9. Nguồn hot/cold và giá trị khởi tạo

Khi kết hợp nhiều Publisher, cần hiểu vòng đời nguồn:

- **Cold publisher:** mỗi subscriber có thể kích hoạt một lần thực thi nguồn mới. Hai pipeline đăng ký độc lập có thể tạo ra hai lần đọc dữ liệu khác nhau.
- **Hot publisher:** phát sự kiện theo thời gian bất kể subscriber đăng ký lúc nào; subscriber đến muộn có thể bỏ lỡ giá trị trước đó.
- **Replay/latest source:** có thể phát lại giá trị gần nhất cho subscriber mới, tùy cấu hình.

`combineLatest` cần một giá trị từ mỗi nguồn để khởi tạo. Nếu nguồn là hot và subscriber đăng ký sau khi sự kiện khởi tạo đã đi qua, nó có thể phải chờ lần phát kế tiếp. Dùng replay/latest hoặc state publisher khi cần cung cấp giá trị hiện tại cho subscriber mới.

Không nên dùng replay vô hạn chỉ để giải quyết vấn đề khởi tạo: replay toàn bộ lịch sử có thể tăng bộ nhớ. Nếu chỉ cần trạng thái hiện tại, cơ chế giữ **latest** thường phù hợp hơn.

## 10. Kết hợp theo khóa và nhiều thực thể

Một điểm dễ nhầm: `combineLatest(A, B)` thường giữ **một giá trị mới nhất cho toàn bộ nguồn A và một giá trị mới nhất cho toàn bộ nguồn B**. Nó không tự tạo một bộ latest riêng cho từng `customerId` hoặc `orderId`.

Ví dụ hai nguồn:

~~~text
A: (customer=1, balance=100)
   (customer=2, balance=200)

B: (customer=1, tier=Gold)
   (customer=2, tier=Silver)
~~~

Nếu chỉ áp dụng một `combineLatest` toàn cục, giá trị mới nhất của A có thể thuộc customer 2 trong khi giá trị mới nhất của B thuộc customer 1. Kết quả `(customer=2, tier=Gold)` sẽ ghép sai đối tượng.

Khi cần trạng thái mới nhất **theo từng khóa**, phải partition/group theo khóa trước, hoặc dùng state store/join có quản lý key:

~~~mermaid
flowchart TD
    A["Balance stream"] --> KA["Partition/group by customerId"]
    B["Tier stream"] --> KB["Partition/group by customerId"]
    KA --> J["Latest state join theo customerId"]
    KB --> J
    J --> O["Customer view"]
~~~

Hợp đồng khi đó cần nói rõ:
- Khóa nào tạo một nhóm.
- Giá trị khởi tạo cho mỗi khóa.
- Khi nào một khóa bị xóa hoặc hết hạn.
- Bao nhiêu khóa có thể được giữ đồng thời.
- Sự kiện đến muộn hoặc trùng được xử lý thế nào.

Đây là bài toán stateful keyed join; không thể thay bằng một `combineLatest` toàn cục rồi hy vọng các khóa tự khớp.

## 11. Thiết kế hợp đồng phát kết quả: checklist

Trước khi đưa một phép latest vào production, hãy ghi lại:

| Câu hỏi | Quyết định cần ghi |
| --- | --- |
| Nguồn nào tham gia? | Danh sách nguồn, kiểu dữ liệu và trách nhiệm sở hữu |
| Giá trị đầu tiên có từ đâu? | Chờ dữ liệu thật, `startWith`, replay hay trạng thái Unknown |
| Trigger là gì? | Bất kỳ nguồn nào cập nhật hay chỉ nguồn chính |
| Kết quả biểu diễn gì? | Latest observed values, snapshot theo version hay kết quả theo khóa |
| Có cần loại trùng? | So sánh đầu vào hay kết quả; equality nào được dùng |
| Thứ tự được bảo đảm ở phạm vi nào? | Một subscription, một key, một partition hay không yêu cầu |
| Completion/error ra sao? | Nguồn rỗng, nguồn hoàn tất sớm, một nguồn lỗi, retry |
| Tải được kiểm soát thế nào? | Demand, buffer hữu hạn, sample, throttle, overload policy |
| Trạng thái hết hạn thế nào? | TTL, eviction, replay window, cancellation |
| Đo lường gì? | Tốc độ nguồn, số kết quả, độ trễ, queue depth, drop/error |

Một hợp đồng rõ ràng giúp người đọc hiểu rằng kết quả là **ảnh chụp các giá trị mới nhất đã quan sát**, chứ không mặc định là dữ liệu cùng thời điểm hoặc cùng giao dịch.

## 12. Bài thực hành: dashboard thời tiết

**Đề bài:** Dashboard nhận ba nguồn:

- `temperature`: nhiệt độ mới nhất.
- `humidity`: độ ẩm mới nhất.
- `threshold`: ngưỡng cảnh báo do người vận hành thay đổi.

Dashboard cần phát trạng thái gồm ba giá trị và cờ `alert = temperature > threshold`. Độ ẩm chỉ để hiển thị.

Hãy trả lời:

1. Khi nào kết quả đầu tiên có thể phát?
2. Nguồn nào cập nhật cũng phải tạo kết quả mới?
3. Nếu `threshold` chưa phát giá trị thì dashboard nên chờ hay dùng mặc định? Điều kiện nào để chọn?
4. Nếu `temperature` phát 20 lần/giây nhưng dashboard chỉ cần 2 lần/giây, có thể áp dụng cách gì?
5. Nếu dữ liệu đến từ nhiều trạm thời tiết, có thể dùng một `combineLatest` chung cho tất cả trạm không?
6. Nếu nhiệt độ và độ ẩm phải thuộc cùng một bản ghi đo, `combineLatest` có bảo đảm không?

<details>
<summary>Gợi ý lời giải</summary>

- Kết quả đầu tiên chỉ phát khi cả `temperature`, `humidity` và `threshold` đều có giá trị, trừ khi một nguồn được cấp trạng thái khởi tạo hợp lệ.
- Mọi cập nhật từ cả ba nguồn đều tạo snapshot mới theo ngữ nghĩa `combineLatest`.
- Dùng mặc định cho `threshold` chỉ khi nghiệp vụ xác định giá trị đó là hợp lệ. Nếu chưa biết, biểu diễn `Unknown` hoặc chờ.
- Có thể sample/throttle/debounce luồng kết quả nếu dashboard không cần từng cập nhật; chọn chính sách theo yêu cầu độ trễ.
- Nhiều trạm cần latest riêng theo `stationId`, không dùng một bộ latest toàn cục.
- Nếu hai giá trị phải thuộc cùng một bản ghi đo, dùng chung event/record hoặc ghép theo `measurementId`/timestamp với quy tắc rõ ràng. `combineLatest` toàn cục không bảo đảm tính nhất quán đó.

</details>

### Câu hỏi tự kiểm tra

1. **Vì sao combineLatest chưa phát ngay khi nguồn A có giá trị?** Vì ít nhất một nguồn khác vẫn chưa cung cấp giá trị để tạo bộ kết hợp đầy đủ.
2. **Sau khi khởi tạo, điều gì kích hoạt kết quả mới?** Một cập nhật từ bất kỳ nguồn nào.
3. **combineLatest có tiêu thụ mỗi phần tử đúng một lần theo cặp không?** Không; nó có thể tái sử dụng giá trị mới nhất của nguồn khác.
4. **zip khác combineLatest thế nào?** Zip ghép phần tử tương ứng theo vị trí; combineLatest ghép trạng thái mới nhất.
5. **Kết quả latest có phải snapshot giao dịch không?** Không; các giá trị có thể được tạo ở các thời điểm/phiên bản khác nhau.
6. **Làm sao kết hợp latest riêng cho mỗi khách hàng?** Group/partition theo khóa và quản lý trạng thái từng nhóm.
7. **Có nên phát mọi kết quả khi dashboard cập nhật quá nhanh?** Chỉ khi yêu cầu cần; nếu không, sample/throttle hoặc distinct có thể giảm tải.

## 13. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Latest value** | Giá trị mới nhất đã được quan sát từ một nguồn |
| **combineLatest** | Kết hợp latest của mọi nguồn sau khi tất cả đã có giá trị |
| **Trigger source** | Nguồn mà cập nhật của nó kích hoạt phát kết quả |
| **Initialization barrier** | Điều kiện mọi nguồn đã có giá trị ban đầu |
| **withLatestFrom** | Nguồn chính phát và lấy latest từ các nguồn phụ |
| **zip** | Ghép phần tử theo vị trí giữa các nguồn |
| **Snapshot consistency** | Mức nhất quán thời gian/phiên bản của các giá trị được kết hợp |
| **Hot publisher** | Nguồn phát độc lập với thời điểm subscriber đăng ký |
| **Replay/latest** | Cơ chế cung cấp lại lịch sử hoặc giá trị mới nhất cho subscriber mới |
| **Backpressure** | Phối hợp demand để kiểm soát lượng phần tử được gửi |
| **Keyed state** | Trạng thái mới nhất được quản lý riêng theo khóa nghiệp vụ |

## 14. Kết luận

`combineLatest` phù hợp khi downstream cần phản ánh **trạng thái mới nhất kết hợp từ nhiều nguồn**. Nó chờ mọi nguồn có giá trị ban đầu, rồi mỗi cập nhật từ bất kỳ nguồn nào có thể tạo kết quả mới bằng cách tái sử dụng các giá trị mới nhất còn lại.

Điểm quan trọng nhất là **hợp đồng phát kết quả**: xác định giá trị đầu tiên, trigger, completion/error, thứ tự, loại trùng và ý nghĩa nhất quán của snapshot. Khi dữ liệu cần cùng phiên bản hoặc cùng khóa, phải bổ sung cơ chế tương quan; khi nguồn phát nhanh, cần demand, buffer và chính sách giới hạn tải. Hiểu những điều này giúp xây dựng pipeline dataflow/reactive phản ánh đúng trạng thái mà nghiệp vụ mong đợi.
