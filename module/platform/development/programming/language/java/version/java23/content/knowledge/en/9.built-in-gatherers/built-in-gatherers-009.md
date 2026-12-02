# `Gatherers.mapConcurrent`: mức song song, thứ tự và lỗi

`Gatherers.mapConcurrent` là gatherer trung gian ánh xạ từng phần tử bằng các tác vụ đồng thời có giới hạn. Nó phù hợp khi mỗi phần tử cần một thao tác độc lập, đặc biệt là I/O có thời gian chờ như gọi HTTP hoặc truy vấn dịch vụ. API dùng virtual threads, giới hạn số phép ánh xạ đang chạy và giữ thứ tự phần tử của stream khi phát kết quả xuống bước tiếp theo.

`Gatherers.mapConcurrent` là API ổn định từ Java 24, được hoàn tất cùng Stream Gatherers qua JEP 485. Khi dùng JDK 24 trở lên, không cần `--enable-preview`. Các ví dụ dưới đây áp dụng cho API ổn định hiện hành.

## 1. Chữ ký và hành vi cơ bản

Chữ ký API:

```java
public static <T, R> Gatherer<T, ?, R> mapConcurrent(
        int maxConcurrency,
        Function<? super T, ? extends R> mapper)
```

- `T`: kiểu phần tử đầu vào.
- `R`: kiểu kết quả sau khi ánh xạ.
- `maxConcurrency`: số phép ánh xạ được phép thực hiện đồng thời tối đa.
- `mapper`: hàm xử lý một phần tử và trả về kết quả tương ứng.

Gatherer này ánh xạ một đầu vào thành một đầu ra. Các lời gọi `mapper` có thể chạy đồng thời trên virtual threads; số tác vụ đồng thời được giới hạn bởi `maxConcurrency`. Kết quả được chuyển xuống downstream theo thứ tự encounter của stream.

Ví dụ tải hồ sơ từ dịch vụ bên ngoài:

```java
import java.util.List;
import java.util.stream.Gatherers;

List<UserProfile> profiles = userIds.stream()
        .gather(Gatherers.mapConcurrent(
                8,
                userId -> profileClient.load(userId)))
        .toList();
```

Trong ví dụ, tối đa tám lời gọi `profileClient.load` được xử lý đồng thời. Giá trị `8` chỉ là cấu hình minh họa; hãy chọn giới hạn dựa trên khả năng chịu tải của dịch vụ đích, connection pool và ngân sách tài nguyên của ứng dụng.

Stream pipeline vẫn lazy. Các lời gọi mapper chỉ được thực thi khi có terminal operation như `toList()`, `forEach()` hoặc `count()` bắt đầu tiêu thụ stream.

## 2. Chọn `maxConcurrency`

`maxConcurrency` là giới hạn số phép ánh xạ đang chạy đồng thời, không phải số lượng phần tử tối đa của stream và cũng không phải số request mỗi giây. Giá trị này phải lớn hơn hoặc bằng `1`; giá trị nhỏ hơn `1` làm phương thức ném `IllegalArgumentException`. Nếu `mapper` là `null`, phương thức ném `NullPointerException`.

Có thể dùng các mức cấu hình theo mục tiêu:

| Giá trị | Ý nghĩa thực tế | Khi cân nhắc |
| --- | --- | --- |
| `1` | Không có nhiều mapper chạy đồng thời | Muốn giữ pipeline đơn giản hoặc kiểm tra hành vi tuần tự |
| `2` đến `4` | Một số ít thao tác I/O đang chờ cùng lúc | Dịch vụ có quota thấp hoặc connection pool nhỏ |
| `8` đến `16` | Nhiều thao tác I/O độc lập cùng tiến hành | Dịch vụ cho phép nhiều request đồng thời và thời gian chờ đáng kể |
| Lớn hơn | Nhiều tác vụ đang chờ cùng lúc | Chỉ tăng khi đã đo tải, độ trễ, connection pool và giới hạn dịch vụ |

Các khoảng trên là điểm bắt đầu để thử nghiệm, không phải định mức chung. Một số yếu tố cần xem xét:

- **Khả năng của dịch vụ đích:** giới hạn số request đang xử lý, quota, giới hạn kết nối và chính sách từ chối khi quá tải.
- **Connection pool:** nếu HTTP client hoặc JDBC pool chỉ có một số kết nối hữu hạn, đặt concurrency quá cao có thể chỉ làm nhiều tác vụ chờ lấy kết nối.
- **Thời gian chờ I/O:** thao tác chờ mạng thường phù hợp với virtual threads hơn công việc tính toán thuần CPU.
- **Tài nguyên của ứng dụng:** mỗi tác vụ có thể giữ dữ liệu đầu vào, request body, response và tài nguyên liên quan trong lúc chờ.
- **Độ trễ và thông lượng:** đo p95/p99 latency, số lỗi timeout, số request đang chạy và throughput trước khi tăng giới hạn.

Virtual threads làm cho nhiều tác vụ chờ I/O có chi phí quản lý thấp hơn so với việc dành một platform thread cho mỗi tác vụ. Chúng không làm một phép tính CPU-bound chạy nhanh hơn và không tạo thêm năng lực xử lý CPU. Với mapper chủ yếu tính toán, hãy đo hiệu năng và cân nhắc `map`, parallel stream hoặc một executor phù hợp với workload.

## 3. Phân biệt concurrency với rate limit

Giới hạn đồng thời và giới hạn tốc độ giải quyết hai vấn đề khác nhau:

- **Concurrency limit:** giới hạn số thao tác đang diễn ra cùng một thời điểm. `mapConcurrent` thực hiện giới hạn này.
- **Rate limit:** giới hạn số thao tác được bắt đầu trong một khoảng thời gian, ví dụ 100 request mỗi giây. `mapConcurrent` không phải bộ điều tiết QPS.

Nếu mỗi request mất trung bình 500 ms, concurrency bằng 10 có thể duy trì khoảng 10 request đang chờ cùng lúc. Khi thời gian phản hồi thay đổi, số request bắt đầu trong một giây cũng thay đổi. Do đó, `maxConcurrency` không đảm bảo một ngưỡng request/giây cố định.

Nếu API bên ngoài có quota theo thời gian, hãy kết hợp một rate limiter hoặc cơ chế token bucket riêng với giới hạn concurrency. Đồng thời cấu hình timeout, retry có backoff và giới hạn số lần retry để tránh làm tải tăng đột biến khi dịch vụ gặp sự cố.

## 4. Thứ tự kết quả: thứ tự đầu vào, không phải thứ tự hoàn thành

`mapConcurrent` giữ thứ tự encounter của stream. Các mapper được chạy đồng thời nên thời điểm hoàn thành có thể khác thứ tự đầu vào, nhưng kết quả vẫn được phát xuống downstream theo thứ tự ban đầu.

Ví dụ minh họa:

| Phần tử đầu vào | Thứ tự hoàn thành giả định | Vị trí trong kết quả |
| --- | ---: | ---: |
| `A` | 3 | 1 |
| `B` | 2 | 2 |
| `C` | 1 | 3 |
| `D` | 4 | 4 |

Mặc dù `C` hoàn thành trước, stream kết quả vẫn là `[A, B, C, D]`. Điều này hữu ích khi cần tăng khả năng xử lý đồng thời nhưng vẫn giữ thứ tự bản ghi, ví dụ tải thông tin cho danh sách ID rồi hiển thị theo thứ tự người dùng đã chọn.

Đổi lại, thứ tự đầu ra có thể tạo ra hiện tượng chờ đầu hàng (head-of-line blocking): nếu mapper của phần tử đầu tiên chậm, các kết quả sau đã hoàn thành vẫn phải đợi đến lượt được phát. Vì vậy, độ trễ của phần tử đầu tiên có thể ảnh hưởng thời điểm downstream nhận được các phần tử tiếp theo, dù các tác vụ sau đã xong.

Quy tắc này áp dụng theo encounter order mà stream nguồn cung cấp. Với nguồn vốn không có encounter order, không nên tự giả định có một thứ tự nghiệp vụ ổn định. Nếu thứ tự là yêu cầu, hãy dùng nguồn có thứ tự và tránh loại bỏ thứ tự bằng các thao tác như `unordered()`.

## 5. Xử lý ngoại lệ từ mapper

`mapper` có kiểu `Function`, nên không thể khai báo ném checked exception trực tiếp. Nếu thao tác I/O ném checked exception, hãy xử lý tại mapper và chuyển thành unchecked exception phù hợp, hoặc trả về một kiểu kết quả biểu diễn lỗi nếu nghiệp vụ muốn tiếp tục xử lý các phần tử khác.

Ví dụ chuyển `IOException` thành `UncheckedIOException`:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.List;
import java.util.stream.Gatherers;

List<Document> documents = documentIds.stream()
        .gather(Gatherers.mapConcurrent(6, id -> {
            try {
                return documentClient.fetch(id);
            } catch (IOException exception) {
                throw new UncheckedIOException(
                        "Cannot fetch document " + id,
                        exception);
            }
        }))
        .toList();
```

Theo hợp đồng API, nếu một mapper hoàn tất bất thường và kết quả của nó đến lượt được phát xuống downstream, `mapConcurrent` ném lại lỗi dưới dạng một `RuntimeException`; sau đó các tác vụ còn lại bị hủy. Vì đầu ra giữ thứ tự encounter, lỗi của một phần tử phía sau có thể chỉ được quan sát khi các phần tử đứng trước đã cho phép pipeline tiến đến vị trí đó. Không nên giả định lỗi luôn được báo ngay tại thời điểm mapper tương ứng hoàn thành.

Nếu ứng dụng cần chuyển lỗi sang phản hồi dịch vụ hoặc ghi log ở ranh giới phù hợp, hãy bắt `RuntimeException` quanh terminal operation như `toList()`. Không cần bắt rồi bỏ qua lỗi bên trong mapper nếu lỗi đó phải làm pipeline thất bại.

Hủy tác vụ đang chạy khi downstream không cần thêm phần tử được thực hiện theo nỗ lực tốt nhất (best effort). Việc hủy không phải rollback giao dịch và không đảm bảo thu hồi một request đã gửi đến hệ thống từ xa. Mapper nên dùng timeout phù hợp, giải phóng tài nguyên trong `finally` hoặc try-with-resources, và tôn trọng interruption nếu thư viện được dùng hỗ trợ cơ chế đó.

Nếu yêu cầu nghiệp vụ là ghi nhận lỗi theo từng phần tử rồi tiếp tục, đừng để mapper ném lỗi cho toàn pipeline. Hãy trả về một kiểu kết quả như `Result<Document>` gồm nhánh thành công và nhánh thất bại:

```java
import java.io.IOException;
import java.util.List;
import java.util.stream.Gatherers;

record FetchResult(String id, Document document, IOException error) {
    boolean succeeded() {
        return error == null;
    }
}

List<FetchResult> results = documentIds.stream()
        .gather(Gatherers.mapConcurrent(6, id -> {
            try {
                return new FetchResult(id, documentClient.fetch(id), null);
            } catch (IOException exception) {
                return new FetchResult(id, null, exception);
            }
        }))
        .toList();
```

Trong ứng dụng thực tế, có thể thay record minh họa bằng kiểu `Result`/`Either` của dự án. Chỉ bắt các exception mà ứng dụng có chủ đích xử lý; không nên bắt `Throwable` để che lỗi nghiêm trọng của runtime.

## 6. Downstream dừng sớm và hủy tác vụ

Một terminal hoặc intermediate operation ngắn mạch có thể không cần toàn bộ kết quả. Ví dụ:

```java
List<UserProfile> firstTen = userIds.stream()
        .gather(Gatherers.mapConcurrent(
                8,
                userId -> profileClient.load(userId)))
        .limit(10)
        .toList();
```

Sau khi downstream đã nhận đủ mười kết quả, các tác vụ đang chạy mà không còn cần thiết sẽ được thử hủy theo best effort. Vì gatherer có thể đã khởi chạy các mapper khác để duy trì concurrency, không được suy luận rằng chỉ đúng mười lời gọi mapper đã bắt đầu. Nếu mỗi lời gọi gây chi phí hoặc side effect không thể hoàn tác, hãy cân nhắc giới hạn đầu vào trước gatherer hoặc thiết kế API chuyên biệt cho thao tác đó.

## 7. Mapper phải an toàn khi chạy đồng thời

Các mapper có thể chạy cùng lúc trên các virtual threads khác nhau. Không nên giả định chúng được gọi tuần tự hoặc luôn chạy trên cùng một thread. Hãy đảm bảo:

- Tránh ghi vào biến mutable dùng chung nếu không có đồng bộ hoặc cấu trúc thread-safe.
- Dùng HTTP client, repository và connection pool có chính sách thread-safety phù hợp.
- Không dùng một `ArrayList` hoặc `HashMap` dùng chung để thu thập kết quả bên trong mapper. Hãy trả kết quả từ mapper và để downstream thu thập.
- Tránh phụ thuộc vào thứ tự hoàn thành hoặc thời điểm bắt đầu của các mapper.
- Đặt timeout cho I/O và bảo đảm đóng response/body/stream sau khi dùng.
- Hạn chế side effect không thể lặp lại, vì retry ở tầng ứng dụng hoặc gọi lại pipeline có thể thực hiện thao tác nhiều lần.

Ví dụ không an toàn:

```java
List<String> shared = new java.util.ArrayList<>();

ids.stream()
        .gather(Gatherers.mapConcurrent(8, id -> {
            String value = client.load(id);
            shared.add(value); // Nhiều mapper cùng sửa ArrayList
            return value;
        }))
        .toList();
```

Ví dụ an toàn hơn là chỉ trả kết quả từ mapper:

```java
List<String> values = ids.stream()
        .gather(Gatherers.mapConcurrent(8, client::load))
        .toList();
```

## 8. Khi nào dùng `mapConcurrent` và khi nào chọn cách khác?

| Nhu cầu | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Ánh xạ nhẹ, nhanh, không cần concurrency | `map` | Đơn giản, không tạo tác vụ đồng thời |
| Nhiều thao tác I/O độc lập, cần giới hạn số thao tác đang chạy và giữ thứ tự | `Gatherers.mapConcurrent` | Có virtual threads, giới hạn concurrency và giữ encounter order |
| Tính toán CPU-bound cần tận dụng nhiều lõi | Đo benchmark với parallel stream hoặc executor phù hợp | Virtual threads không tăng năng lực CPU |
| Cần retry, timeout, lịch chạy, hủy và chính sách lỗi riêng cho từng tác vụ | `ExecutorService` hoặc `CompletableFuture` cùng cơ chế điều phối phù hợp | Kiểm soát vòng đời và xử lý lỗi chi tiết hơn |
| Cần giới hạn số request mỗi giây | Rate limiter riêng, có thể kết hợp `mapConcurrent` | Concurrency cap không phải QPS cap |

`mapConcurrent` phù hợp nhất khi công việc trong mapper độc lập và chủ yếu chờ I/O. Nếu cần điều khiển phức tạp như ưu tiên, retry theo từng phần tử, lịch chạy, hoặc kết quả theo thứ tự hoàn thành, một cơ chế điều phối tác vụ tường minh có thể dễ kiểm soát hơn.

## 9. Danh sách kiểm tra trước khi đưa vào ứng dụng

- [ ] `maxConcurrency` lớn hơn hoặc bằng `1` và được cấu hình theo khả năng dịch vụ đích.
- [ ] Đã phân biệt giới hạn tác vụ đồng thời với quota request mỗi giây.
- [ ] Mapper không sửa dữ liệu mutable dùng chung thiếu đồng bộ.
- [ ] Đã quyết định có cần giữ encounter order hay không và hiểu chi phí chờ đầu hàng.
- [ ] Đã xác định chính sách khi một mapper thất bại: dừng pipeline hay trả lỗi theo từng phần tử.
- [ ] Các thao tác I/O có timeout và giải phóng tài nguyên.
- [ ] Đã cân nhắc tác động của cancellation best effort và side effect từ xa.
- [ ] Đã đo latency, throughput, số lỗi và áp lực lên connection pool với dữ liệu gần thực tế.

## Tài liệu tham khảo

- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html): chữ ký và hợp đồng của `mapConcurrent`, thứ tự, virtual threads, lỗi và cancellation.
- [Gatherers — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html): phiên bản ổn định đầu tiên của API, `Since: 24`.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): mục tiêu và trạng thái hoàn tất Stream Gatherers trong Java 24.
- [Stream Gatherers — Java SE 24 Developer's Guide](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html): cách dùng gatherers có sẵn và ứng dụng `mapConcurrent`.
- [Virtual Threads — Java SE 27 Guide](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): mô hình virtual threads và các lưu ý khi dùng cho tác vụ chờ I/O.
