# Exchanger và trao đổi dữ liệu giữa hai tác vụ

## 1. Exchanger giải quyết bài toán gì?

Trong một số pipeline, hai luồng không chỉ cần báo hiệu cho nhau mà cần **trao đổi trực tiếp dữ liệu**. Một luồng đưa ra object mà nó đang giữ và nhận về object do luồng còn lại cung cấp. Hai bên gặp nhau tại một điểm bàn giao rồi tiếp tục với dữ liệu vừa nhận.

Java cung cấp `Exchanger<V>` trong `java.util.concurrent` cho mô hình này. Một lời gọi `exchange(value)` chờ một luồng khác cũng gọi exchange trên cùng Exchanger; khi ghép cặp thành công, mỗi luồng nhận về giá trị mà luồng kia đã gửi.

Ví dụ:

- Producer đổi buffer đã điền dữ liệu lấy buffer rỗng từ consumer.
- Hai tác vụ đổi snapshot hoặc gói dữ liệu cần xử lý ở bước tiếp theo.
- Hai worker trao đổi trạng thái trung gian trong một pipeline.
- Một thuật toán song song cần chuyển giao hai vùng dữ liệu giữa hai nhóm xử lý.

`Exchanger` được giới thiệu từ Java 5 và vẫn là API đồng thời tiêu chuẩn. Nó phù hợp khi hai phía cần trao đổi hai chiều theo từng cặp; nó không phải hàng đợi lưu backlog và không phải barrier cho một nhóm tùy ý.

## 2. Cơ chế rendezvous hai chiều

Mỗi lần trao đổi có hai phía:

1. Thread A gọi `exchange(a)` và chờ.
2. Thread B gọi `exchange(b)` trên cùng Exchanger.
3. Hai lời gọi được ghép thành một cặp.
4. Thread A nhận `b`; Thread B nhận `a`.
5. Cả hai tiếp tục sau khi trao đổi hoàn tất.

~~~text
Thread A                         Thread B
--------                         --------
exchange(object A)               exchange(object B)
       |                                |
       +----------- rendezvous --------+
       |                                |
nhận object B                    nhận object A
       |                                |
tiếp tục                         tiếp tục
~~~

Exchanger không sao chép object. Hai bên nhận các tham chiếu đã được bên kia truyền vào. Nếu truyền object mutable, cả hai phía phải có quy ước rõ ràng về quyền sở hữu sau khi bàn giao.

Một lời gọi exchange chỉ ghép với một lời gọi của một thread khác. Nhiều thread có thể cùng chờ trên một Exchanger, nhưng mỗi lần chỉ tạo một cặp trao đổi.

## 3. Khởi tạo Exchanger và kiểu dữ liệu trao đổi

Exchanger là generic:

~~~java
import java.util.concurrent.Exchanger;

Exchanger<String> exchanger = new Exchanger<String>();
~~~

Kiểu `V` xác định kiểu dữ liệu hai phía trao đổi. Hai thread phải dùng cùng một instance Exchanger để gặp nhau; hai instance riêng biệt không tạo rendezvous với nhau.

Ví dụ dùng kiểu `String`:

~~~java
Exchanger<String> exchanger = new Exchanger<String>();

// Cả hai thread đều gọi exchange trên chính exchanger này.
String received = exchanger.exchange("message");
~~~

Một Exchanger có thể được tái sử dụng cho nhiều lần trao đổi tiếp theo. Sau khi một cặp hoàn tất, các thread có thể gọi exchange lần nữa để tạo cặp tiếp theo. Mỗi lần vẫn cần một lời gọi tương ứng từ thread khác.

## 4. Phương thức exchange(V)

Phương thức cơ bản:

~~~java
V exchange(V x) throws InterruptedException;
~~~

Ý nghĩa:

- Thread đưa giá trị `x` vào điểm trao đổi.
- Nếu chưa có thread ghép cặp, lời gọi chờ.
- Khi một thread khác trao đổi thành công, lời gọi trả về giá trị mà thread kia đã gửi.
- Nếu thread đang chờ bị interrupt, phương thức ném `InterruptedException`.

Không có tham số timeout, nên lời gọi có thể chờ vô thời hạn nếu không có đối tác đến. Hãy cân nhắc overload có timeout nếu hệ thống cần giới hạn thời gian chờ.

Giá trị trả về là dữ liệu của phía đối tác, không phải giá trị mà chính caller vừa gửi.

## 5. Ví dụ hai thread đổi dữ liệu

Ví dụ sau dùng hai thread để trao đổi hai chuỗi:

~~~java
import java.util.concurrent.Exchanger;

public class ExchangerBasicDemo {
    public static void main(String[] args) throws InterruptedException {
        final Exchanger<String> exchanger =
                new Exchanger<String>();

        Thread first = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    String received = exchanger.exchange("data-from-A");
                    System.out.println("A nhận: " + received);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "worker-A");

        Thread second = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    String received = exchanger.exchange("data-from-B");
                    System.out.println("B nhận: " + received);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "worker-B");

        first.start();
        second.start();

        first.join();
        second.join();
    }
}
~~~

Kết quả logic:

- Worker A nhận `data-from-B`.
- Worker B nhận `data-from-A`.

Thứ tự hai dòng log có thể thay đổi tùy lịch chạy của thread. Điều được bảo đảm là sau khi exchange thành công, mỗi phía nhận giá trị từ đối tác của cặp đó.

## 6. Exchanger có thể phục vụ nhiều cặp thread

Một Exchanger không bị giới hạn chỉ có đúng hai thread trong suốt vòng đời. Nhiều thread có thể dùng cùng instance; các lời gọi đang chờ sẽ được ghép thành từng cặp.

Ví dụ, bốn worker có thể tạo hai cặp trao đổi. Tuy nhiên, ứng dụng không nên giả định worker nào sẽ được ghép với worker nào nếu không có giao thức riêng.

~~~text
Cùng một Exchanger
       |
       +---- Thread A <----> Thread C
       |
       +---- Thread B <----> Thread D
~~~

Đây chỉ là ví dụ về hai cặp có thể hình thành. Khi nhiều thread cùng chờ, đối tác cụ thể phụ thuộc thứ tự đến và cách implementation ghép waiter; API không cung cấp lựa chọn partner theo ID hoặc cam kết thứ tự FIFO.

Nếu nghiệp vụ yêu cầu A phải trao đổi đúng với B, hãy dùng Exchanger riêng cho từng cặp hoặc xây dựng định tuyến/định danh ở tầng ứng dụng.

## 7. Exchanger có thể được tái sử dụng

Sau một lần exchange thành công, cùng instance có thể dùng cho vòng trao đổi tiếp theo:

~~~java
Exchanger<String> exchanger = new Exchanger<String>();

// Thread A
String firstFromB = exchanger.exchange("A-1");
String secondFromB = exchanger.exchange("A-2");

// Thread B
String firstFromA = exchanger.exchange("B-1");
String secondFromA = exchanger.exchange("B-2");
~~~

Lời gọi thứ nhất của A ghép với lời gọi thứ nhất của B; lời gọi tiếp theo ghép với lời gọi tiếp theo khi cả hai tiếp tục theo cùng giao thức.

Exchanger không lưu lại một giá trị để thread đến sau nhận bất kỳ lúc nào. Nếu một phía gọi lần thứ hai trước khi phía kia hoàn tất lần đầu, nó sẽ chờ tại lần trao đổi tiếp theo. Giao thức hai bên cần thống nhất số vòng và thứ tự trao đổi.

## 8. Trao đổi buffer giữa producer và consumer

Một ứng dụng điển hình là chuyển buffer qua lại giữa hai tác vụ. Producer điền dữ liệu vào buffer rồi đổi buffer đó lấy buffer rỗng. Consumer nhận buffer đã đầy, xử lý dữ liệu rồi đưa buffer trở lại trong lần trao đổi tiếp theo.

Mã dưới đây minh họa một lần bàn giao:

~~~java
import java.util.concurrent.Exchanger;

final class DataBuffer {
    private String payload;

    void fill(String value) {
        payload = value;
    }

    String read() {
        return payload;
    }

    void clear() {
        payload = null;
    }
}

public class BufferHandoffDemo {
    public static void main(String[] args) throws InterruptedException {
        final Exchanger<DataBuffer> exchanger =
                new Exchanger<DataBuffer>();

        Thread producer = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    DataBuffer filled = new DataBuffer();
                    filled.fill("batch-001");

                    DataBuffer empty = exchanger.exchange(filled);
                    // Producer nhận buffer do consumer gửi.
                    System.out.println("Producer nhận buffer rỗng: " + empty.read());
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        Thread consumer = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    DataBuffer empty = new DataBuffer();
                    DataBuffer filled = exchanger.exchange(empty);

                    System.out.println("Consumer xử lý: " + filled.read());
                    filled.clear();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        producer.start();
        consumer.start();

        producer.join();
        consumer.join();
    }
}
~~~

Sau exchange:

- Consumer nhận buffer đã chứa `batch-001`.
- Producer nhận buffer rỗng mà consumer gửi.
- Producer và consumer có thể tiếp tục với buffer vừa nhận theo giao thức ứng dụng.

Trong ví dụ rút gọn, consumer clear buffer sau khi xử lý; để trao buffer đã xử lý trở lại producer cho vòng tiếp theo, hai bên sẽ gọi exchange thêm một lần theo cùng thứ tự giao thức.

Không dùng cùng buffer mutable ở cả hai phía sau khi bàn giao nếu hai bên có thể sửa đồng thời. Exchanger chuyển tham chiếu; nó không tự tạo bản sao hay khóa object sau khi trả về.

## 9. Quyền sở hữu dữ liệu sau khi trao đổi

Một quy ước an toàn thường dùng là **single-owner handoff**:

- Trước exchange, mỗi thread chỉ sửa object mà nó đang sở hữu.
- Trong exchange, quyền sở hữu logic được chuyển sang thread nhận.
- Sau khi exchange trả về, thread chỉ thao tác trên object vừa nhận.
- Thread gửi không tiếp tục sửa object đã chuyển cho đối tác.
- Nếu cần chia sẻ object cho nhiều thread sau bàn giao, phải dùng cơ chế đồng bộ phù hợp.

Ví dụ:

~~~java
DataBuffer outgoing = createBuffer();
fillBuffer(outgoing);

DataBuffer incoming = exchanger.exchange(outgoing);

// Từ đây incoming là buffer do đối tác gửi.
// Không tiếp tục sửa outgoing như thể mình vẫn sở hữu nó.
process(incoming);
~~~

Đây là quy ước ownership ở tầng ứng dụng, không phải cơ chế cưỡng chế của Exchanger. Nếu một thread vẫn giữ alias tới outgoing và tiếp tục sửa, thread nhận có thể quan sát dữ liệu thay đổi ngoài dự kiến.

Với object immutable, việc chuyển tham chiếu thường dễ kiểm soát hơn vì không có cập nhật sau khi công bố.

## 10. Timed exchange để giới hạn thời gian chờ

Exchanger cung cấp overload:

~~~java
V exchange(V x, long timeout, TimeUnit unit)
        throws InterruptedException, TimeoutException;
~~~

Nếu không có thread đối tác ghép cặp trong thời hạn, caller nhận `TimeoutException`. Timeout giới hạn thời gian caller chờ; nó không tự hủy thread khác hoặc dừng công việc nghiệp vụ.

Ví dụ:

~~~java
import java.util.concurrent.Exchanger;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

Exchanger<String> exchanger = new Exchanger<String>();

try {
    String partnerData = exchanger.exchange(
            "request",
            2,
            TimeUnit.SECONDS
    );

    process(partnerData);
} catch (TimeoutException ex) {
    handleMissingPartner();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    cancelCurrentOperation();
}
~~~

Timed exchange hữu ích khi:

- Đối tác có thể không khởi chạy.
- Một worker có thể bị lỗi trước khi đến điểm trao đổi.
- Hệ thống cần phát hiện partner chậm.
- Caller phải đáp ứng deadline của request.

Nếu timeout, lần trao đổi của caller không hoàn tất. Thread đối tác đang chờ có thể tiếp tục chờ cho đến khi có thread khác ghép cặp, timeout riêng hoặc bị interrupt. Thiết kế hai phía cần có chính sách timeout/cancel tương thích.

## 11. Interrupt khi đang chờ đối tác

`exchange` không timeout có thể chờ lâu. Nếu thread đang chờ bị interrupt, phương thức ném `InterruptedException`.

~~~java
try {
    Object received = exchanger.exchange(outgoing);
    process(received);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Khi bắt `InterruptedException`, trạng thái interrupt thường đã được xóa. Nếu không truyền ngoại lệ lên mà muốn giữ yêu cầu dừng, khôi phục bằng `Thread.currentThread().interrupt()`.

Nếu Exchanger được dùng bên trong task của ExecutorService, Future.cancel(true) có thể gửi interrupt đến worker; task cần xử lý interrupt để kết thúc hợp tác.

Không bắt ngoại lệ rồi gọi exchange tiếp vô hạn như thể chưa có yêu cầu hủy. Nếu một phía rời giao thức, phía còn lại cũng cần timeout hoặc một cơ chế dừng rõ ràng để không bị treo mãi.

## 12. Quan hệ bộ nhớ giữa hai phía trao đổi

Exchanger cung cấp bảo đảm memory consistency:

**Các hành động trong mỗi thread trước khi gọi `exchange()` happen-before các hành động sau khi lời gọi exchange tương ứng trả về ở thread đối tác.**

Điều này có nghĩa dữ liệu được chuẩn bị trước khi gửi có thể được thread nhận nhìn thấy sau khi exchange thành công, theo Java Memory Model.

Ví dụ:

~~~java
final Exchanger<DataBuffer> exchanger =
        new Exchanger<DataBuffer>();

// Thread A
DataBuffer outgoing = new DataBuffer();
outgoing.fill("prepared");
DataBuffer received = exchanger.exchange(outgoing);

// Thread B
DataBuffer empty = new DataBuffer();
DataBuffer incoming = exchanger.exchange(empty);
System.out.println(incoming.read()); // prepared
~~~

Thread A ghi payload trước khi exchange. Thread B nhận tham chiếu tương ứng sau exchange và có thể quan sát trạng thái đã được chuẩn bị trước điểm trao đổi.

Bảo đảm này không biến object thành thread-safe cho các lần sửa sau exchange. Nếu thread A tiếp tục sửa outgoing trong khi B đọc incoming, đó vẫn là chia sẻ mutable không được bảo vệ. Giao thức ownership cần bảo đảm bên gửi dừng truy cập sau khi chuyển giao.

## 13. Exchanger không phải queue và không giữ backlog

Exchanger khác với queue ở chỗ không lưu phần tử để consumer lấy sau:

| Đặc điểm | Exchanger | BlockingQueue |
| --- | --- | --- |
| Mô hình | Trao đổi hai chiều giữa một cặp | Một chiều producer đưa, consumer lấy |
| Buffer | Không lưu backlog | Có thể có hoặc không tùy implementation |
| Kết quả gửi | Caller nhận object của đối tác | Producer không nhận object từ consumer |
| Ghép đối tác | Hai lời gọi exchange ghép thành cặp | Producer và consumer thao tác độc lập |
| Hợp với | Trao đổi buffer/snapshot qua lại | Pipeline có hàng đợi công việc |

Nếu producer phải tiếp tục tạo task trong khi consumer xử lý dần, `BlockingQueue` thường phù hợp hơn. Nếu hai phía cần đổi buffer hoặc trạng thái trực tiếp và phải gặp nhau trước khi tiếp tục, Exchanger phù hợp.

## 14. Exchanger và nguy cơ starvation trong thread pool

Exchanger có thể gây đình trệ nếu hai task cần ghép cặp nhưng executor không có đủ worker để chạy đồng thời cả hai.

Ví dụ nguy hiểm: một single-thread executor chạy task A. Task A gọi exchange và block; task B đang nằm trong queue của executor nên không bao giờ được chạy để ghép cặp với A.

~~~text
Single-thread executor
        |
        v
     Task A chạy
        |
     exchange()
        |
       chờ  <---- Task B nằm trong queue, chưa được chạy
~~~

Nếu hai task cần trao đổi, executor phải có khả năng chạy đồng thời ít nhất hai task đó. Với nhiều cặp trao đổi cùng lúc, số worker và giới hạn tài nguyên phải đủ cho mức đồng thời dự kiến.

Có thể tránh bằng cách:

- Dùng executor có đủ worker cho các bên cần rendezvous.
- Không block worker của cùng pool trong khi partner chỉ có thể chạy trên chính pool đó nhưng không còn worker.
- Dùng timeout và cancellation để giới hạn thời gian mắc kẹt.
- Xem xét thiết kế bất đồng bộ hoặc queue nếu không cần rendezvous trực tiếp.

Tăng số thread không giới hạn cũng không phải giải pháp. Hãy tính số cặp trao đổi tối đa, thời gian xử lý và giới hạn tài nguyên.

## 15. Pairing không đồng nghĩa với fairness hay định tuyến

Khi nhiều thread cùng chờ trên một Exchanger, API không cung cấp cách chỉ định partner cụ thể hoặc bảo đảm thứ tự ghép FIFO cho nghiệp vụ.

Không nên dựa vào các giả định:

- Thread đến trước chắc chắn ghép với thread đến tiếp theo.
- Worker A chắc chắn nhận dữ liệu từ worker B.
- Hai thread có cùng tên hoặc cùng loại task sẽ được ghép.
- Một lần exchange có thể phát dữ liệu cho nhiều receiver.

Nếu cần trao đổi theo danh tính, hãy tạo các kênh Exchanger riêng cho từng cặp hoặc dùng một cơ chế định tuyến có khóa. Nếu cần broadcast, dùng một abstraction pub/sub hoặc fan-out khác.

## 16. Khi nào chọn Exchanger?

| Yêu cầu | Công cụ nên cân nhắc | Lý do |
| --- | --- | --- |
| Hai tác vụ đổi buffer trực tiếp | Exchanger | Mỗi bên gửi một object và nhận object còn lại |
| Producer gửi nhiều task cho consumer xử lý sau | BlockingQueue | Có thể lưu backlog |
| Một luồng chờ nhóm task hoàn tất | CountDownLatch | Phối hợp completion một lần |
| Nhiều luồng gặp nhau ở nhiều phase | CyclicBarrier hoặc Phaser | Hỗ trợ đồng bộ theo phase |
| Một task trả kết quả cho caller | Future | Mang kết quả, exception và cancellation |
| Pipeline nhiều stage bất đồng bộ | CompletableFuture (Java 8+) | Kết hợp stage và callback |
| Hai phía cần trao đổi nhưng có deadline | Exchanger timed exchange | Giới hạn thời gian rendezvous |

Exchanger phù hợp nhất khi việc trao đổi hai chiều là một phần tự nhiên của thuật toán, chẳng hạn hai buffer luân phiên hoặc hai worker đổi snapshot.

## 17. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ có một thread gọi exchange | Thread đó chờ mãi nếu không có partner | Đảm bảo có đối tác hoặc dùng timeout |
| Dùng hai instance Exchanger khác nhau | Hai thread không bao giờ ghép cặp | Chia sẻ cùng một instance |
| Nghĩ exchange trả lại object mình gửi | Caller nhận dữ liệu của đối tác | Dùng giá trị trả về để nhận object đã trao đổi |
| Nghĩ Exchanger lưu object như queue | Không có backlog cho consumer đến sau | Dùng BlockingQueue nếu cần buffer |
| Giả định partner cụ thể | Dữ liệu có thể ghép với thread khác | Định tuyến riêng hoặc tạo Exchanger riêng |
| Tiếp tục sửa object sau khi chuyển giao | Hai bên có thể truy cập mutable object đồng thời | Áp dụng single-owner handoff hoặc đồng bộ object |
| Nghĩ happens-before làm object luôn thread-safe | Chỉ công bố hành động trước exchange | Đồng bộ các lần sửa sau trao đổi |
| Không xử lý timeout/interrupt | Một phía có thể chờ quá lâu | Dùng timed exchange và giao thức dừng |
| Dùng pool một worker cho hai task trao đổi | Task đầu block, task đối tác không được chạy | Cấp đủ worker hoặc thay đổi mô hình |
| Dùng Exchanger cho broadcast hoặc nhóm tùy ý | Semantics chỉ ghép từng cặp | Dùng queue, barrier, phaser hoặc pub/sub phù hợp |

## 18. Bài tập thực hành

**Bài tập 1 — Trao đổi hai giá trị.** Tạo một Exchanger<String> và hai thread gửi hai chuỗi khác nhau. Xác minh mỗi thread nhận chuỗi của thread còn lại.

**Bài tập 2 — Tái sử dụng Exchanger.** Cho hai thread thực hiện ba vòng exchange. Gắn số vòng vào payload để xác minh hai phía giữ đúng thứ tự giao thức.

**Bài tập 3 — Buffer handoff.** Tạo DataBuffer mutable. Producer điền dữ liệu rồi exchange; consumer nhận và xử lý. Quy định rõ thread nào sở hữu buffer trước và sau mỗi lần trao đổi.

**Bài tập 4 — Timed exchange.** Cho một thread gọi exchange với timeout nhưng không khởi chạy partner. Xác minh TimeoutException và thiết kế cách dừng phía đối tác nếu nó đang chờ.

**Bài tập 5 — Interrupt.** Cho thread chờ exchange rồi interrupt. Xử lý InterruptedException, khôi phục cờ interrupt và bảo đảm thread kết thúc.

**Bài tập 6 — Memory visibility.** Thread A ghi payload trước exchange; thread B đọc sau exchange thành công. Giải thích happens-before và thử thêm một lần sửa sau exchange để nhận diện ranh giới bảo đảm.

**Bài tập 7 — Thread pool starvation.** Chạy hai task exchange trên single-thread executor và quan sát task đầu bị block. Chuyển sang pool đủ hai worker, thêm timeout và giải thích vì sao cần đủ năng lực chạy đồng thời.

**Bài tập 8 — Chọn abstraction.** So sánh Exchanger, BlockingQueue, CountDownLatch, Phaser và Future cho các yêu cầu trao đổi hai chiều, gửi backlog, chờ hoàn tất nhóm, đồng bộ nhiều phase và lấy kết quả task.

## 19. Ghi nhớ

- Exchanger là điểm rendezvous hai chiều: mỗi thread gửi một giá trị và nhận giá trị do thread đối tác gửi.
- Hai bên phải gọi trên cùng instance; một lời gọi exchange cần một lời gọi đối ứng để hoàn tất.
- Exchanger có thể tái sử dụng cho nhiều vòng và phục vụ nhiều cặp thread, nhưng không định tuyến partner theo danh tính hay bảo đảm FIFO cho nghiệp vụ.
- `exchange(V)` có thể chờ vô hạn; overload timeout ném TimeoutException nếu caller không ghép cặp trong thời hạn.
- Interrupt khi chờ được báo bằng InterruptedException; caller cần xử lý hủy và trạng thái interrupt có chủ đích.
- Exchanger chuyển tham chiếu, không sao chép object. Dùng single-owner handoff hoặc đồng bộ riêng nếu object mutable.
- Hành động trước exchange trong mỗi thread happens-before hành động sau exchange thành công ở thread đối tác; bảo đảm này không tự đồng bộ các lần sửa sau đó.
- Exchanger không lưu backlog; dùng BlockingQueue khi producer và consumer cần hoạt động độc lập.
- Bảo đảm executor có đủ worker cho các task cần ghép cặp; nếu partner không được chạy, task đang exchange có thể làm pool đình trệ.
- Chọn Exchanger khi hai tác vụ thực sự cần đổi dữ liệu trực tiếp; dùng Future, CountDownLatch, Phaser hoặc CompletableFuture cho các mục tiêu phối hợp khác.

