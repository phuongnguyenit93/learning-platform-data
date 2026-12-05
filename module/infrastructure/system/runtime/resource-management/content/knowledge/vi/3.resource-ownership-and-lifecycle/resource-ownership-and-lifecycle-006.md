# Rollback tài nguyên khi khởi tạo chỉ thành công một phần

## 1. Vì sao cần rollback khi khởi tạo thất bại?

Một ứng dụng runtime thường phải tạo nhiều tài nguyên trước khi có thể nhận request: thread pool, connection pool, client tới dịch vụ bên ngoài, socket lắng nghe, consumer của message broker, cache và bộ đệm. Các bước này có quan hệ phụ thuộc và không phải lúc nào cũng thành công cùng lúc.

Ví dụ, ứng dụng đã tạo thread pool và mở kết nối tới database, nhưng đến bước đăng ký consumer thì broker không phản hồi. Nếu quá trình khởi tạo dừng ngay tại lỗi đó mà không thu hồi những tài nguyên đã tạo, tiến trình có thể giữ thread, socket và connection dù dịch vụ chưa sẵn sàng. Nếu cơ chế thử khởi động lại tiếp tục tạo tài nguyên mới, số lượng tài nguyên bị giữ có thể tăng sau mỗi lần thử.

Rollback là quá trình hoàn tác những tài nguyên và trạng thái đã được tạo trong một lần khởi tạo chưa hoàn tất. Mục tiêu là đưa thành phần về trạng thái sạch có thể thử lại hoặc dừng an toàn. Rollback cần xử lý cả trường hợp một bước tạo tài nguyên thất bại giữa chừng và trường hợp bước tạo thành công nhưng một bước sau đó thất bại.

Quản lý rollback tốt cần trả lời bốn câu hỏi:

- Tài nguyên nào đã được tạo thành công và ai đang sở hữu nó?
- Tài nguyên nào phụ thuộc vào tài nguyên khác, nên phải được đóng theo thứ tự nào?
- Nếu một thao tác cleanup cũng thất bại, các tài nguyên còn lại có tiếp tục được thu hồi không?
- Khi nào quyền sở hữu chuyển từ quy trình khởi tạo sang thành phần runtime đang hoạt động?

## 2. Mô hình khởi tạo theo giai đoạn

Không nên coi khởi tạo ứng dụng là một lệnh duy nhất. Hãy chia nó thành các giai đoạn có thể xác định rõ kết quả và quyền sở hữu.

1. **Chuẩn bị:** đọc cấu hình, kiểm tra tham số, xác thực giới hạn và tạo các đối tượng cấu hình bất biến.
2. **Cấp phát:** tạo các tài nguyên cần thiết như executor, client, pool, file hoặc socket.
3. **Kết nối và cấu hình:** mở kết nối, đăng ký listener, tạo subscription hoặc nạp dữ liệu ban đầu.
4. **Kiểm tra sẵn sàng:** xác minh dependency, kiểm tra cấu hình và xác nhận các thành phần có thể hoạt động.
5. **Kích hoạt:** công bố thành phần cho request hoặc tác vụ mới và chuyển sang trạng thái sẵn sàng.

Nếu lỗi xảy ra trước giai đoạn kích hoạt, các tài nguyên thuộc lần khởi tạo đó cần được thu hồi. Chỉ công bố đối tượng sau khi mọi bước bắt buộc đã thành công. Nếu một request có thể nhìn thấy một service trong lúc service vẫn đang khởi tạo, request có thể gọi vào các trường chưa được gán hoặc các dependency chưa sẵn sàng.

Một quy trình có thể được biểu diễn như sau:

```mermaid
flowchart TD
    A[NEW] --> B[INITIALIZING]
    B --> C[Chuẩn bị và cấp phát tài nguyên]
    C --> D{Tất cả bước bắt buộc thành công?}
    D -->|Có| E[READY: công bố service]
    D -->|Không| F[ROLLING_BACK]
    F --> G[Thu hồi theo thứ tự ngược]
    G --> H{Cleanup hoàn tất?}
    H -->|Có| I[FAILED hoặc NEW nếu được phép thử lại]
    H -->|Không| L[CLEANUP_FAILED: cần xử lý tiếp]
    E --> J[STOPPING]
    J --> K[Đóng tài nguyên]
    K --> M[STOPPED]
```

`FAILED` và `STOPPED` có ý nghĩa khác nhau. `FAILED` biểu thị lần khởi tạo không hoàn tất; `STOPPED` biểu thị một thành phần đã từng hoạt động hoặc đã được yêu cầu dừng và hoàn thành quy trình đóng. Chính sách có cho phép thử lại sau `FAILED` hay không phải được xác định rõ.

## 3. Ghi nhận quyền sở hữu ngay khi cấp phát

Nguyên tắc quan trọng nhất là đăng ký trách nhiệm cleanup ngay sau khi một tài nguyên được tạo thành công. Không đợi đến khi toàn bộ ứng dụng khởi tạo xong mới lập danh sách tài nguyên cần đóng.

Giả sử các bước tạo tài nguyên là:

```text
Tạo worker pool
    -> Tạo database client
        -> Tạo message consumer
            -> Đăng ký subscription
                -> Kích hoạt service
```

Nếu consumer phụ thuộc vào database client và worker pool, thứ tự đóng phù hợp thường là:

```text
Đóng message consumer
    -> Đóng database client
        -> Dừng worker pool
```

Nói chung, nếu A được tạo trước và B cần A để hoạt động, hãy tạo A trước B và đóng B trước A. Đây là thứ tự ngược của quá trình cấp phát, tương tự cách các khối `try-with-resources` được đóng theo thứ tự ngược khi thoát phạm vi.

Với một số tài nguyên độc lập, thứ tự đóng có thể không quan trọng. Tuy vậy, một thứ tự xác định giúp việc điều tra lỗi và kiểm thử dễ dự đoán hơn. Khi có đồ thị phụ thuộc phức tạp, hãy đóng theo thứ tự topo ngược của đồ thị thay vì dựa vào thứ tự ngẫu nhiên.

### 3.1. Phân biệt tạo tài nguyên với chuyển quyền sở hữu

Một tài nguyên có thể được tạo trong quá trình khởi tạo nhưng chưa thuộc quyền sở hữu của service đang chạy. Quy trình khởi tạo tạm thời chịu trách nhiệm rollback cho đến khi service được tạo hoàn chỉnh và tiếp nhận quyền sở hữu.

Trình tự an toàn:

1. Tạo tài nguyên.
2. Đăng ký tài nguyên vào scope rollback.
3. Dùng tài nguyên để hoàn tất các bước khởi tạo tiếp theo.
4. Tạo thành công đối tượng runtime sẽ sở hữu tài nguyên.
5. Chuyển quyền sở hữu một cách rõ ràng bằng thao tác commit của scope.

Nếu bước 4 thất bại, scope vẫn sở hữu tài nguyên và phải đóng chúng. Nếu bước 5 thành công, scope rollback không được đóng các tài nguyên nữa; service mới trở thành chủ sở hữu và chịu trách nhiệm shutdown.

Không được vừa để scope rollback đóng tài nguyên vừa để service đóng cùng tài nguyên. Hai chủ sở hữu có thể gây đóng lặp, lỗi khi shutdown hoặc giải phóng một tài nguyên đang được sử dụng.

## 4. Dùng cleanup stack để rollback theo thứ tự ngược

Khi số lượng tài nguyên thay đổi theo cấu hình hoặc theo nhánh khởi tạo, một stack cleanup giúp ghi nhận từng tài nguyên ngay khi nó được cấp phát. Stack hoạt động theo nguyên tắc vào sau, ra trước (LIFO).

Ví dụ dưới đây minh họa một scope quản lý các tài nguyên triển khai `AutoCloseable`:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;

final class RollbackStack implements AutoCloseable {
    private final Deque<AutoCloseable> acquired = new ArrayDeque<>();
    private boolean committed;

    <T extends AutoCloseable> T own(T resource) {
        acquired.push(Objects.requireNonNull(resource));
        return resource;
    }

    void commit() {
        committed = true;
        acquired.clear();
    }

    @Override
    public void close() throws Exception {
        if (committed) {
            return;
        }

        Throwable failure = null;
        while (!acquired.isEmpty()) {
            try {
                acquired.pop().close();
            } catch (Exception | Error cleanupError) {
                if (failure == null) {
                    failure = cleanupError;
                } else {
                    failure.addSuppressed(cleanupError);
                }
            }
        }

        if (failure instanceof Exception) {
            throw (Exception) failure;
        }
        if (failure instanceof Error) {
            throw (Error) failure;
        }
    }
}
```

Ví dụ sử dụng scope trong factory:

```java
static RuntimeService start(RuntimeConfig config) throws Exception {
    try (RollbackStack rollback = new RollbackStack()) {
        WorkerPool workers = rollback.own(WorkerPool.create(config));
        DatabaseClient database = rollback.own(DatabaseClient.connect(config));
        MessageConsumer consumer = rollback.own(
                MessageConsumer.create(database, config.topic()));

        consumer.validateSubscription();
        RuntimeService service = new RuntimeService(workers, database, consumer);

        // Chỉ chuyển quyền sở hữu sau khi service đã được tạo hoàn chỉnh.
        rollback.commit();
        return service;
    }
}
```

Trong ví dụ, các kiểu `WorkerPool`, `DatabaseClient`, `MessageConsumer` cần triển khai `AutoCloseable` và việc tạo chúng phải tuân theo hợp đồng cleanup. Nếu `DatabaseClient.connect()` thất bại trước khi trả về một đối tượng, chính factory `connect()` phải tự đóng socket hoặc handle đã tạo nội bộ. Scope bên ngoài chỉ có thể quản lý những tài nguyên đã được trả về và đăng ký thành công.

Nếu `MessageConsumer.create()` thành công nhưng `validateSubscription()` thất bại, scope sẽ đóng consumer, database client rồi worker pool. Nếu tạo `RuntimeService` thất bại, scope vẫn chưa commit nên rollback tiếp tục được thực hiện. Nếu tạo thành công và commit, service nhận quyền sở hữu ba tài nguyên và phải đóng chúng khi shutdown.

`RollbackStack` trong ví dụ có chủ ý tiếp tục đóng các tài nguyên còn lại khi một thao tác `close()` ném lỗi; lỗi cleanup đầu tiên được ném ra và những lỗi sau được gắn dưới dạng suppressed exception. Trong mã production, cần quy định rõ cách xử lý lỗi nghiêm trọng trong cleanup và bảo đảm `commit()` chỉ được gọi đúng một lần sau khi việc chuyển quyền sở hữu hoàn tất.

### 4.1. Khi nào dùng `try-with-resources` trực tiếp?

Nếu số tài nguyên cố định và cấu trúc khởi tạo đơn giản, `try-with-resources` thường dễ đọc hơn một cleanup stack tự viết:

```java
try (InputStream input = openConfiguration();
     TemporaryFile temporary = createTemporaryFile()) {
    validateAndPrepare(input, temporary);
}
```

Khi thoát khối, Java đóng tài nguyên theo thứ tự ngược với thứ tự khai báo. Nếu thân khối ném exception và thao tác đóng cũng ném exception, exception từ thao tác đóng được lưu dưới dạng suppressed exception để không làm mất lỗi ban đầu.

Cleanup stack phù hợp khi số tài nguyên chỉ biết trong lúc chạy, có nhiều nhánh khởi tạo hoặc cần chuyển quyền sở hữu sang đối tượng khác sau khi hoàn tất. Tránh tạo một framework rollback quá phức tạp cho một vài tài nguyên cố định.

## 5. Xử lý lỗi ngay trong factory tạo tài nguyên

Rollback ở cấp ứng dụng không thay thế trách nhiệm của factory tạo tài nguyên. Một factory có thể thực hiện nhiều thao tác nội bộ trước khi trả về kết quả: mở socket, xác thực, thương lượng giao thức và đăng ký phiên. Nếu một thao tác ở giữa thất bại, factory phải thu hồi những gì nó đã tạo trước khi ném lỗi cho bên gọi.

Ví dụ về nguyên tắc:

```java
static ConnectedClient connect(Endpoint endpoint) throws IOException {
    Socket socket = new Socket();
    try {
        socket.connect(endpoint.address(), 2_000);
        performHandshake(socket);
        return new ConnectedClient(socket);
    } catch (IOException | RuntimeException | Error failure) {
        try {
            socket.close();
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
```

Factory chỉ chuyển socket cho `ConnectedClient` khi handshake hoàn tất. Trước thời điểm đó, factory sở hữu socket và phải đóng nó nếu có lỗi. Sau khi trả về thành công, caller có thể đăng ký `ConnectedClient` vào rollback scope.

Hãy thiết kế factory sao cho đối tượng được trả về ở trạng thái hợp lệ, hoặc factory tự cleanup đầy đủ trước khi báo lỗi. Không trả về một đối tượng “nửa sống” rồi yêu cầu mọi caller phải đoán xem trường nào đã được khởi tạo.

## 6. Cleanup có thể thất bại: giữ lỗi gốc và tiếp tục thu hồi

Rollback cũng là một chuỗi thao tác có thể gặp lỗi. Ví dụ, đóng consumer có thể timeout, đóng client có thể gặp lỗi mạng và dừng executor có thể không hoàn tất trong thời gian chờ. Nếu cleanup đầu tiên ném exception và quy trình dừng ngay, các tài nguyên phía sau vẫn bị giữ.

Quy tắc xử lý:

- Cố gắng thu hồi mọi tài nguyên đã đăng ký, kể cả khi một thao tác cleanup thất bại.
- Giữ lại exception gây ra lỗi khởi tạo làm nguyên nhân chính.
- Gắn lỗi cleanup vào exception chính dưới dạng suppressed exception hoặc ghi chúng vào một cấu trúc lỗi có quan hệ rõ ràng.
- Ghi log tên tài nguyên, giai đoạn, thời gian cleanup và kết quả.
- Không đánh dấu rollback thành công nếu còn tài nguyên chưa được xác nhận đã thu hồi.

Ví dụ giữ lỗi gốc:

```java
try {
    initializeRuntime();
} catch (Exception startupFailure) {
    try {
        rollbackResources();
    } catch (Exception cleanupFailure) {
        startupFailure.addSuppressed(cleanupFailure);
    }
    throw startupFailure;
}
```

Đoạn mã trên minh họa việc bảo toàn lỗi khởi tạo. `rollbackResources()` vẫn phải tự cố gắng đóng tất cả tài nguyên của nó thay vì dừng ở lỗi cleanup đầu tiên.

### 6.1. Shutdown có thời hạn

Một số tài nguyên cần thời gian để dừng có trật tự. Ví dụ, executor có thể cần hoàn tất tác vụ đang chạy; consumer có thể cần dừng nhận message và xác nhận các message đang xử lý. Hãy đặt thời gian chờ hữu hạn cho từng giai đoạn shutdown.

Với `ExecutorService`, quy trình thường gồm:

1. Gọi `shutdown()` để từ chối công việc mới.
2. Chờ một khoảng thời gian hữu hạn bằng `awaitTermination()`.
3. Nếu hết thời gian, gọi `shutdownNow()` để yêu cầu dừng các công việc còn lại.
4. Chờ thêm trong một khoảng thời gian có giới hạn và ghi nhận nếu executor vẫn chưa kết thúc.

Không giữ thread khởi tạo hoặc shutdown chờ vô hạn vào một dependency đang lỗi. Timeout cleanup giúp tiến trình có thể tiếp tục dừng, nhưng timeout không chứng minh tài nguyên từ xa đã được giải phóng. Cần phân biệt “đã gửi yêu cầu đóng” với “đã xác nhận đóng”.

## 7. Rollback tài nguyên cục bộ và hoàn tác tác động bên ngoài

Đóng file, socket hoặc thread pool trong cùng tiến trình thường có thể thực hiện trực tiếp. Nhưng một bước khởi tạo có thể tạo tác động ở hệ thống khác: đăng ký consumer, tạo queue, cấp phát tài nguyên cloud, đăng ký lease, ghi bản ghi điều phối hoặc tạo một subscription từ xa.

Những tác động bên ngoài không phải lúc nào cũng có thể rollback nguyên tử. Ví dụ, client gửi lệnh tạo subscription nhưng timeout trước khi nhận phản hồi. Client không biết server đã tạo subscription hay chưa. Nếu chỉ giả định lệnh thất bại và bỏ qua, subscription có thể bị bỏ lại. Nếu gửi lệnh xóa mù quáng, có thể xóa subscription đang được một instance khác sử dụng.

Với tác động bên ngoài, cần có thiết kế bù trừ:

- Dùng định danh ổn định hoặc idempotency key cho tài nguyên được tạo bởi một lần khởi tạo.
- Ghi lại định danh và chủ sở hữu trước hoặc ngay khi thao tác tạo được xác nhận.
- Thiết kế thao tác xóa/huỷ đăng ký có tính idempotent: gọi lặp lại không làm hỏng trạng thái hợp lệ.
- Kiểm tra quyền sở hữu trước khi xóa tài nguyên dùng chung.
- Nếu kết quả thao tác không rõ do timeout, truy vấn trạng thái từ hệ thống đích trước khi quyết định bù trừ.
- Có TTL, lease hoặc tiến trình reconciliation để dọn tài nguyên mồ côi khi tiến trình bị kill đột ngột.

Không xóa dữ liệu nghiệp vụ đã commit chỉ vì một bước startup khác thất bại. Rollback tài nguyên runtime và bù trừ nghiệp vụ là hai vấn đề khác nhau. Với side effect không thể đảo ngược, hãy thiết kế quy trình bù trừ theo nghiệp vụ và lưu trạng thái để có thể tiếp tục sau khi tiến trình khởi động lại.

## 8. Đồng bộ khởi tạo, rollback và shutdown

Một lỗi khó gặp nhưng nghiêm trọng là nhiều luồng cùng tác động đến vòng đời. Ví dụ, luồng A đang khởi tạo client, luồng B nhận lệnh shutdown, trong khi luồng C yêu cầu thử khởi động lại. Nếu không có trạng thái và cơ chế đồng bộ, tài nguyên có thể được đăng ký sau khi rollback đã chạy xong hoặc được đóng khi một luồng khác vừa nhận quyền sử dụng.

Một state machine đơn giản có thể gồm:

| Trạng thái | Ý nghĩa | Hành động hợp lệ |
|---|---|---|
| `NEW` | Chưa bắt đầu | Bắt đầu khởi tạo |
| `INITIALIZING` | Đang tạo và kiểm tra tài nguyên | Tiếp tục khởi tạo hoặc chuyển sang rollback |
| `READY` | Đã công bố, nhận công việc mới | Phục vụ request/tác vụ hoặc bắt đầu shutdown |
| `ROLLING_BACK` | Đang thu hồi sau startup failure | Chỉ tiếp tục cleanup, không nhận công việc mới |
| `FAILED` | Khởi tạo thất bại và cleanup đã kết thúc | Thử lại nếu chính sách cho phép |
| `CLEANUP_FAILED` | Có tài nguyên chưa xác nhận thu hồi được | Cô lập instance, ghi nhận tài nguyên còn lại và tiếp tục reconciliation/cleanup |
| `STOPPING` | Đang shutdown | Từ chối công việc mới, thu hồi tài nguyên |
| `STOPPED` | Đã dừng | Không sử dụng lại instance đã đóng |

Các chuyển trạng thái cần được bảo vệ bằng lock, atomic state hoặc cơ chế lifecycle của framework. Chỉ một luồng được quyền thực hiện chuyển đổi quan trọng như `INITIALIZING -> READY` hoặc `READY -> STOPPING`. Nếu shutdown đến trong lúc khởi tạo, quy trình phải quyết định rõ: yêu cầu khởi tạo dừng ở checkpoint tiếp theo và rollback, hoặc hoàn tất rồi shutdown ngay. Không để cả hai luồng cùng đóng một tài nguyên.

Tài nguyên chỉ được công bố sau khi khởi tạo hoàn tất và trạng thái `READY` đã được thiết lập an toàn. Những luồng nhận request cần đọc trạng thái qua cơ chế có bảo đảm visibility trong Java, chẳng hạn `volatile`, `AtomicReference` hoặc lock phù hợp. Việc gán một field thông thường rồi cho luồng khác đọc mà không có quan hệ happens-before có thể khiến dữ liệu chưa được nhìn thấy đúng.

## 9. Thử lại sau rollback

Thử lại có thể giúp ứng dụng vượt qua lỗi tạm thời, nhưng chỉ an toàn khi lần khởi tạo trước đã kết thúc và trạng thái tài nguyên đã được xác định.

Trước khi retry:

1. Xác nhận không còn luồng khởi tạo hoặc cleanup nào đang chạy cho instance cũ.
2. Xác nhận các tài nguyên cục bộ đã được đóng hoặc ghi nhận rõ tài nguyên nào chưa thể thu hồi.
3. Kiểm tra trạng thái của side effect từ xa nếu kết quả lần tạo trước không rõ.
4. Dùng backoff và jitter để tránh nhiều instance retry đồng thời gây tải đột biến.
5. Giới hạn số lần retry hoặc chuyển sang trạng thái cần can thiệp nếu lỗi kéo dài.

Không tái sử dụng một đối tượng đã đi vào `FAILED` hoặc `STOPPED` nếu hợp đồng của đối tượng không hỗ trợ restart. Thông thường, tạo một instance mới với scope rollback mới sẽ dễ kiểm soát hơn. Nếu hỗ trợ restart trên cùng instance, state machine và việc reset mọi trường/tài nguyên phải được định nghĩa đầy đủ.

## 10. Kiểm thử rollback bằng cách tạo lỗi có chủ đích

Một đường rollback chỉ được kiểm chứng khi có thể chứng minh nó chạy đúng ở từng điểm thất bại. Hãy tiêm lỗi sau mỗi bước khởi tạo, thay vì chỉ kiểm tra trường hợp tất cả đều thành công.

Ví dụ danh sách điểm lỗi:

| Điểm tiêm lỗi | Điều cần xác minh |
|---|---|
| Đọc cấu hình | Chưa tạo tài nguyên runtime nào |
| Tạo worker pool | Không để thread khởi động dở bị bỏ lại |
| Kết nối database | Socket/handle nội bộ của factory được đóng nếu factory thất bại |
| Tạo consumer | Các tài nguyên đã đăng ký trước đó được đóng theo thứ tự ngược |
| Đăng ký subscription | Consumer được đóng và subscription từ xa được bù trừ hoặc đánh dấu cần reconciliation |
| Kiểm tra readiness | Không công bố service; toàn bộ tài nguyên thuộc startup được rollback |
| Đóng một tài nguyên | Cleanup vẫn tiếp tục với các tài nguyên còn lại; lỗi được ghi nhận |
| Shutdown đồng thời startup | Không có tài nguyên được đăng ký sau khi cleanup hoàn tất hoặc bị đóng hai lần |

Các kiểm tra hữu ích:

- Đếm số tài nguyên tạo và đóng; sau rollback thành công, số còn mở phải bằng 0 đối với tài nguyên thuộc scope.
- Kiểm tra thứ tự gọi `close()` theo quan hệ phụ thuộc.
- Kiểm tra exception gốc và suppressed exception khi nhiều thao tác cleanup thất bại.
- Kiểm tra không có thread, socket, file descriptor hoặc connection còn sót sau nhiều lần startup failure.
- Kiểm tra retry liên tiếp không làm tăng dần số tài nguyên đang mở.
- Kiểm tra side effect từ xa có thể được xác minh, bù trừ hoặc dọn bởi TTL/reconciler.
- Kiểm tra service không nhận request trước khi chuyển sang `READY`.

Nên dùng fake resource hoặc test double để ghi lại thứ tự cấp phát và đóng. Với tích hợp thật, dùng môi trường thử nghiệm cô lập và định danh tài nguyên riêng cho mỗi lần chạy để tránh xóa nhầm tài nguyên của người dùng khác.

## 11. Quan sát rollback trong vận hành

Rollback cần có metrics và log đủ để trả lời lần khởi tạo thất bại ở bước nào và tài nguyên nào chưa được thu hồi.

Các chỉ số nên theo dõi:

- Số lần startup thành công và thất bại theo thành phần.
- Thời gian khởi tạo từng giai đoạn và tổng thời gian rollback.
- Số tài nguyên được tạo, được đóng và cleanup thất bại.
- Số thread, connection, socket và file descriptor còn lại sau rollback.
- Số lần retry, thời gian backoff và số lần chuyển sang trạng thái cần can thiệp.
- Số tài nguyên từ xa đang chờ reconciliation hoặc đã quá TTL.

Log nên có startup attempt ID, tên thành phần, tên tài nguyên, giai đoạn, trạng thái trước/sau và exception. Dùng cùng một attempt ID để liên kết lỗi tạo tài nguyên với các lỗi cleanup sau đó. Không đưa password, token hoặc thông tin xác thực vào log.

Nếu rollback thất bại, trạng thái cần thể hiện rõ rằng cleanup chưa hoàn tất. Không ghi một log “startup failed” duy nhất rồi bỏ qua các lỗi đóng tài nguyên; những lỗi này có thể là nguyên nhân khiến các lần thử tiếp theo cạn thread, socket hoặc connection.

## 12. Các lỗi thiết kế thường gặp

- **Chỉ cleanup sau khi startup hoàn tất:** nếu bước giữa thất bại, các tài nguyên đã tạo trước đó bị bỏ lại. Đăng ký cleanup ngay sau mỗi lần cấp phát thành công.
- **Đóng theo thứ tự tạo:** thành phần phụ thuộc có thể bị đóng sau dependency mà nó cần để shutdown. Dùng thứ tự ngược hoặc đồ thị phụ thuộc.
- **Factory trả về đối tượng chưa hoàn chỉnh:** caller khó biết tài nguyên nội bộ nào cần đóng. Factory phải tự rollback trước khi ném lỗi hoặc trả về đối tượng hợp lệ hoàn chỉnh.
- **Chuyển quyền sở hữu quá sớm:** scope startup và service cùng nghĩ mình sở hữu tài nguyên. Chỉ commit sau khi service được tạo thành công.
- **Dừng cleanup ở lỗi đầu tiên:** những tài nguyên khác tiếp tục bị giữ. Thu thập lỗi và tiếp tục đóng các tài nguyên còn lại.
- **Nuốt lỗi cleanup:** vận hành không biết tài nguyên nào còn tồn tại. Giữ lỗi gốc và đính kèm lỗi cleanup.
- **Đóng tài nguyên dùng chung của instance khác:** rollback xóa nhầm subscription hoặc pool được chia sẻ. Kiểm tra ownership và dùng định danh riêng.
- **Retry trước khi rollback kết thúc:** hai lần khởi tạo có thể cùng giữ tài nguyên. Chỉ retry sau khi attempt trước đã được kết thúc hoặc được cô lập.
- **Coi timeout là đã đóng thành công:** yêu cầu đóng có thể chưa được hệ thống đích thực hiện. Xác minh trạng thái hoặc dùng cơ chế reconciliation.
- **Không kiểm thử từng điểm lỗi:** đường thành công hoạt động nhưng startup failure vẫn gây rò rỉ. Tiêm lỗi sau từng bước khởi tạo.

## 13. Checklist thiết kế rollback

- Mỗi tài nguyên có chủ sở hữu rõ ràng ngay khi được tạo không?
- Factory có tự cleanup nếu thất bại trước khi trả về tài nguyên không?
- Tài nguyên được đăng ký vào scope rollback ngay sau khi tạo thành công không?
- Thứ tự đóng có tuân theo quan hệ phụ thuộc không?
- Service chỉ được công bố sau khi mọi bước bắt buộc thành công không?
- Việc chuyển quyền sở hữu có một điểm commit rõ ràng không?
- Cleanup có tiếp tục khi một tài nguyên đóng thất bại không?
- Lỗi cleanup có được giữ lại cùng lỗi startup gốc không?
- Các thao tác shutdown và cleanup có timeout hữu hạn không?
- Tác động từ xa có idempotency, ownership check hoặc cơ chế reconciliation không?
- State machine có ngăn startup, rollback và shutdown chạy đua không?
- Retry chỉ bắt đầu sau khi attempt trước đã kết thúc hoặc được cô lập không?
- Có kiểm thử tiêm lỗi ở từng bước và kiểm tra tài nguyên còn mở không?

## 14. Kết luận

Khởi tạo tài nguyên là một chuỗi cấp phát có phụ thuộc. Khi một bước thất bại, ứng dụng phải thu hồi mọi tài nguyên đã nhận quyền sở hữu trong lần khởi tạo đó, theo thứ tự ngược và tiếp tục cleanup ngay cả khi một thao tác đóng gặp lỗi. Factory chịu trách nhiệm với tài nguyên nội bộ trước khi trả về; scope khởi tạo chịu trách nhiệm cho các tài nguyên đã đăng ký; service chỉ tiếp nhận quyền sở hữu sau khi được tạo hoàn chỉnh và sẵn sàng công bố.

Với tài nguyên từ xa, rollback cần thêm định danh, idempotency, xác minh trạng thái và cơ chế dọn tài nguyên mồ côi. Kết hợp cleanup có thời hạn, state machine, quan sát vận hành và kiểm thử tiêm lỗi giúp ứng dụng thử khởi động lại an toàn và tránh tích lũy thread, socket, connection hoặc subscription sau nhiều lần startup thất bại.
