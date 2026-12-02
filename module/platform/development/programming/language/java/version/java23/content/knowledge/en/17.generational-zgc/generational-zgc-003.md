# Đối tượng sống ngắn, sống lâu và lợi ích của phân thế hệ

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vì sao phần lớn đối tượng trong nhiều ứng dụng Java thường chỉ tồn tại trong thời gian ngắn.
- Phân biệt đối tượng sống ngắn, đối tượng sống lâu và đối tượng có vòng đời trung gian dựa trên khả năng còn được tham chiếu.
- Mô tả cách young generation và old generation giúp bộ thu gom tập trung công việc vào vùng có nhiều rác hơn.
- Giải thích các lợi ích mà Generational ZGC hướng tới: giảm allocation stalls, giảm heap headroom cần thiết và giảm CPU dành cho GC.
- Phân biệt cơ chế phân thế hệ của ZGC với cách tổ chức của các collector khác.
- Cấu hình, quan sát và đánh giá Generational ZGC bằng các công cụ còn áp dụng trên JDK hiện hành.

## Trạng thái Generational ZGC trong Java hiện đại

ZGC là bộ thu gom rác độ trễ thấp của HotSpot. Phần lớn công việc tốn kém của ZGC chạy đồng thời với ứng dụng, nhờ đó các khoảng dừng do GC được giữ rất ngắn và ít phụ thuộc vào kích thước heap. ZGC phù hợp với ứng dụng nhạy với thời gian phản hồi, nhưng hoạt động đồng thời vẫn sử dụng CPU và cần đủ bộ nhớ dự phòng để phục vụ cấp phát trong khi GC đang chạy.

Generational ZGC duy trì hai thế hệ logic: **young generation** cho các đối tượng mới và **old generation** cho các đối tượng đã tồn tại lâu hơn. Thiết kế này dựa trên nhận định rằng phần lớn đối tượng được cấp phát sẽ trở thành rác sau một thời gian ngắn, trong khi một phần nhỏ tiếp tục được ứng dụng sử dụng lâu dài.

Lịch sử tính năng cần được phân biệt rõ:

| Phiên bản | Thay đổi | Ý nghĩa hiện nay |
|---|---|---|
| JDK 21 | JEP 439 giới thiệu Generational ZGC. | Đây là mốc xuất hiện của thiết kế phân thế hệ. |
| JDK 23 | JEP 474 chuyển ZGC sang chế độ phân thế hệ mặc định và đánh dấu chế độ không phân thế hệ là deprecated for removal. | Khi chọn ZGC, JVM dùng chế độ phân thế hệ mặc định. |
| JDK 24 trở đi | JEP 490 loại bỏ chế độ không phân thế hệ và tùy chọn `ZGenerational`. | ZGC chỉ còn chế độ phân thế hệ. |
| JDK 27 | Generational ZGC tiếp tục là chế độ ZGC hiện hành. | Dùng `-XX:+UseZGC`; không cần cờ bật thế hệ. |

Trên JDK hiện hành, không thêm `-XX:+ZGenerational` hoặc `-XX:-ZGenerational` vào lệnh chạy. Các cờ đó thuộc giai đoạn chuyển tiếp và tùy chọn `ZGenerational` đã bị loại bỏ từ JDK 24. Cấu hình ZGC hiện tại được trình bày ở phần sau.

## Vòng đời đối tượng trong một ứng dụng Java

Một đối tượng được tạo bằng `new` không tự động trở thành rác khi một phương thức kết thúc. JVM có thể thu hồi vùng nhớ khi đối tượng không còn khả năng được truy cập từ các tham chiếu đang sống, chẳng hạn từ biến cục bộ còn dùng được, field của đối tượng còn sống, biến static hoặc các GC root khác.

Vòng đời thường gặp có thể chia thành ba nhóm:

- **Đối tượng sống ngắn:** được tạo để phục vụ một thao tác nhỏ rồi không còn được tham chiếu. Ví dụ: iterator dùng trong một vòng lặp, object tạm để chuẩn hóa dữ liệu, buffer trung gian, DTO chỉ dùng trong một bước xử lý hoặc đối tượng request sau khi request hoàn tất.
- **Đối tượng sống trung gian:** tồn tại trong suốt một công việc hoặc phiên xử lý dài hơn. Ví dụ: cấu trúc kết quả của một báo cáo, dữ liệu được giữ trong khi chạy một batch hoặc object phục vụ một giao dịch.
- **Đối tượng sống lâu:** được giữ lại qua nhiều lần thu gom vì ứng dụng vẫn cần dùng. Ví dụ: cache, cấu hình đã nạp, bảng tra cứu, dữ liệu dùng chung hoặc thành phần quản lý kết nối.

Đây là cách phân loại theo vòng đời thực tế, không phải theo tên lớp hay cách lập trình viên tạo object. Một `String` có thể sống vài micro giây nếu chỉ dùng tạm, nhưng cũng có thể sống suốt thời gian tiến trình nếu được giữ trong cache. Tương tự, một object lớn không nhất thiết sống lâu; kích thước và tuổi thọ là hai thuộc tính khác nhau.

### Ví dụ về đối tượng chết trẻ

```java
void handleRequest(Request request) {
    String normalizedPath = normalize(request.path());
    List<String> pathParts = splitPath(normalizedPath);
    Iterator<String> iterator = pathParts.iterator();

    while (iterator.hasNext()) {
        validateSegment(iterator.next());
    }

    responseWriter.write(buildResponse(request));
}
```

`normalizedPath`, `pathParts`, `iterator` và các object trung gian có thể trở thành rác sau khi request được xử lý, nếu không có tham chiếu nào khác giữ chúng lại. Nhiều request lặp lại có thể tạo ra lượng lớn object tạm như vậy.

### Ví dụ về đối tượng sống lâu

```java
final class ApplicationServices {
    private final Map<String, Product> productCache;
    private final AppConfig config;

    ApplicationServices(Map<String, Product> productCache, AppConfig config) {
        this.productCache = productCache;
        this.config = config;
    }
}
```

Nếu `ApplicationServices` còn được ứng dụng giữ tham chiếu, `productCache` và `config` có thể tiếp tục sống qua rất nhiều request. Những object này là dữ liệu còn sống thật sự và GC phải bảo toàn chúng khi thu gom.

## Giả thuyết phân thế hệ yếu

Generational GC dựa trên *weak generational hypothesis* — giả thuyết phân thế hệ yếu: **phần lớn đối tượng chỉ sống trong thời gian ngắn**. Quan sát này không đúng tuyệt đối cho mọi ứng dụng, nhưng xuất hiện ở nhiều workload thực tế.

Một phân bố tuổi thọ điển hình có đỉnh lớn ở nhóm đối tượng vừa được cấp phát và nhanh chóng trở thành rác. Phía sau đỉnh đó là số lượng nhỏ hơn các đối tượng sống qua nhiều giai đoạn xử lý, chẳng hạn cache hoặc cấu hình tồn tại lâu.

```mermaid
flowchart LR
    A[Đối tượng mới được cấp phát] --> B[Young generation]
    B --> C{Còn được tham chiếu khi thu gom?}
    C -->|Không| D[Thu hồi vùng nhớ]
    C -->|Có| E[Giữ lại và theo dõi tuổi]
    E --> F[Đủ điều kiện thăng cấp]
    F --> G[Old generation]
    G --> H[Thu gom old generation khi cần]
```

JVM không hỏi lập trình viên object nào là ngắn hạn hay dài hạn. Nó quan sát trạng thái sống sót qua các chu kỳ thu gom và tự quản lý việc giữ lại hoặc thăng cấp. Một object còn được tham chiếu sẽ được giữ; object không còn reachable có thể được thu hồi.

Giả thuyết này có thể không phù hợp với một số workload. Nếu phần lớn object đều sống qua nhiều chu kỳ, young generation có thể chứa nhiều dữ liệu còn sống và lợi ích của việc thu gom vùng này thường xuyên sẽ giảm. Vì vậy, cần đo trên workload thực tế thay vì cho rằng mọi ứng dụng đều có cùng phân bố tuổi thọ.

## Young generation và old generation làm việc ra sao?

### Young generation

Đây là nơi quản lý các đối tượng mới. Trong nhiều ứng dụng, vùng này chứa nhiều object tạm nên tỷ lệ rác có thể cao. Khi young generation được thu gom, GC có thể thu hồi các object đã không còn được tham chiếu mà không phải xử lý toàn bộ tập object sống lâu trong heap ở mỗi lần.

Các object còn sống sau một hoặc nhiều lần thu gom young có thể tiếp tục được giữ lại. Khi đạt ngưỡng tuổi do JVM quản lý, chúng được chuyển sang old generation. Ngưỡng thăng cấp không phải một con số cố định mà ứng dụng nên tự đặt; JDK 27 ghi nhận ZGC tự điều chỉnh tenuring thresholds theo workload.

### Old generation

Old generation giữ các object đã tồn tại đủ lâu và vẫn còn được ứng dụng tham chiếu. Những object này thường ít thay đổi về tập hợp hơn so với object mới, dù chúng vẫn có thể trở thành rác khi ứng dụng bỏ tham chiếu.

ZGC không cần thu gom old generation với tần suất giống young generation. Nó có thể dành công việc thu gom old cho thời điểm phù hợp, trong khi young generation được xử lý thường xuyên hơn để thu hồi object chết trẻ.

### Không nên nhầm mô hình ZGC với các collector khác

Khái niệm young/old là nền tảng chung của GC phân thế hệ, nhưng cách tổ chức vùng nhớ và cách thực hiện chu kỳ thu gom tùy collector. Không nên bê nguyên sơ đồ Eden/Survivor hoặc quy trình stop-the-world minor/major collection của một collector khác để mô tả nội bộ Generational ZGC.

Với ZGC, điểm quan trọng là hai thế hệ được quản lý theo hướng thích ứng và phần lớn công việc nặng chạy đồng thời. JDK 27 nêu rõ ZGC tự điều chỉnh kích thước các thế hệ, số luồng GC và ngưỡng thăng cấp. Ứng dụng không tự di chuyển object giữa hai thế hệ và không cần tự quyết định khi nào thu gom old generation.

## Vì sao phân thế hệ giúp giảm chi phí GC?

### 1. Thu gom tập trung vào vùng có nhiều rác

Nếu phần lớn object mới chết sớm, việc thu gom young generation thường xuyên có thể giải phóng nhiều bộ nhớ với lượng object còn sống cần xử lý tương đối nhỏ. GC không phải xử lý toàn bộ tập object sống lâu trong mỗi lần thu gom object trẻ.

Old generation vẫn cần được thu gom vì object sống lâu cuối cùng cũng có thể trở thành rác. Tuy nhiên, việc tách thế hệ cho phép GC điều phối công việc đó theo nhu cầu và tần suất phù hợp hơn.

### 2. Giảm nguy cơ allocation stalls

Ứng dụng có thể cấp phát object mới rất nhanh. Nếu GC không theo kịp tốc độ cấp phát, vùng nhớ có thể cạn trước khi GC thu hồi đủ bộ nhớ và luồng ứng dụng phải chờ cấp phát. Đây là allocation stall.

Generational ZGC hướng tới giảm nguy cơ này bằng cách thu gom các object chết trẻ thường xuyên hơn. Khi young generation có nhiều object không còn được tham chiếu, GC có thể thu hồi vùng nhớ đó nhanh hơn so với việc phải xử lý cả tập object sống lâu trong mỗi chu kỳ.

### 3. Giảm heap headroom cần thiết

ZGC chạy đồng thời với ứng dụng, vì vậy heap phải có chỗ cho object mới trong lúc GC đang làm việc. Nếu tỷ lệ cấp phát cao, khoảng dự phòng này có thể phải lớn để tránh ứng dụng chờ GC.

Việc thu hồi object trẻ hiệu quả hơn có thể giúp giảm lượng heap dự phòng cần thiết để hấp thụ tốc độ cấp phát. Đây là mục tiêu thiết kế của Generational ZGC, không phải cam kết rằng mọi ứng dụng có thể giảm `-Xmx` theo cùng một tỷ lệ.

### 4. Giảm CPU dành cho hoạt động thu gom

Nếu GC thường xuyên phải xử lý nhiều object còn sống, nó phải thực hiện nhiều công việc đánh dấu và duy trì thông tin tham chiếu hơn. Phân thế hệ cho phép ưu tiên vùng có nhiều object chết trẻ và giảm tần suất xử lý tập object cũ còn sống.

JEP 439 đặt mục tiêu giảm CPU overhead dành cho GC. Kết quả thực tế phụ thuộc tỷ lệ object sống sót, tốc độ cấp phát, live set và tài nguyên CPU của ứng dụng.

### 5. Giữ mục tiêu độ trễ thấp của ZGC

ZGC được thiết kế để giữ pause ngắn và thực hiện phần lớn công việc nặng đồng thời. Phân thế hệ bổ sung cách tập trung công việc vào object trẻ, nhằm cải thiện hiệu quả thu gom trong khi giữ mục tiêu độ trễ thấp. Dù vậy, GC đồng thời vẫn sử dụng CPU và vẫn có các điểm phối hợp cần tạm dừng ứng dụng; không nên hiểu là ứng dụng hoàn toàn không có pause.

## Ví dụ workload và lợi ích có thể kỳ vọng

| Loại workload | Phân bố vòng đời thường gặp | Tác động có thể có từ phân thế hệ |
|---|---|---|
| API server xử lý nhiều request ngắn | Nhiều DTO, chuỗi, iterator và object trung gian chết sau mỗi request; một số cache sống lâu. | Young collection có thể thu hồi nhiều object tạm, giảm công việc GC trên tập cache còn sống. |
| Pipeline xử lý dữ liệu theo batch | Tạo nhiều object trung gian trong một batch; kết quả hoặc cấu hình có thể sống lâu hơn. | Có thể thu hồi object tạm sau từng giai đoạn xử lý hiệu quả hơn. |
| Dịch vụ giữ cache lớn | Một tập object được giữ tham chiếu trong thời gian dài. | Object trẻ vẫn được xử lý riêng, nhưng old generation có live set lớn vẫn cần CPU và bộ nhớ để thu gom. |
| Ứng dụng tạo object chủ yếu để giữ lâu | Nhiều object sống sót qua nhiều chu kỳ. | Lợi ích có thể thấp hơn workload có nhiều object chết trẻ; cần benchmark. |

Phân thế hệ không làm cho object sống lâu tự động biến thành rác. Nếu cache giữ tham chiếu đến hàng triệu object, chúng vẫn là live set và cần bộ nhớ. Cần xử lý nguyên nhân giữ tham chiếu không cần thiết ở cấp ứng dụng nếu live set tăng ngoài dự kiến.

## Cấu hình Generational ZGC trên JDK hiện hành

Trên JDK 27, bật ZGC bằng `-XX:+UseZGC`. Generational mode đã là chế độ duy nhất của ZGC từ JDK 24, vì vậy không cần thêm cờ `ZGenerational`.

```bash
java -XX:+UseZGC -Xms2g -Xmx6g -Xlog:gc -jar application.jar
```

Ý nghĩa:

- `-XX:+UseZGC`: chọn ZGC.
- `-Xms2g`: đặt heap ban đầu là 2 GB.
- `-Xmx6g`: giới hạn heap tối đa là 6 GB.
- `-Xlog:gc`: bật log GC cơ bản để quan sát hoạt động thu gom.

Các giá trị heap chỉ là ví dụ. Chọn `-Xmx` đủ cho live set và đủ headroom để ứng dụng tiếp tục cấp phát trong khi ZGC chạy. Nếu đặt heap tối đa quá thấp, ứng dụng có thể chờ GC thu hồi bộ nhớ; nếu cấp quá nhiều, tiến trình có thể chiếm bộ nhớ không cần thiết.

Có thể đặt thêm soft limit bằng `-XX:SoftMaxHeapSize`, nhưng đây là mục tiêu mềm cho heuristic của ZGC. JVM vẫn được phép vượt soft limit đến `-Xmx` nếu cần để tránh ứng dụng bị stall do thiếu bộ nhớ. Chỉ thêm tùy chọn này sau khi đã đo workload và hiểu rõ giới hạn bộ nhớ của môi trường triển khai.

Không sao chép các cờ cũ để bật/tắt riêng generational mode. Không dùng `-XX:-ZGenerational` trên JDK hiện hành vì tùy chọn đó đã bị loại bỏ. Cũng không nên áp dụng tùy chọn chỉnh young generation dành cho G1 cho ZGC nếu tài liệu ZGC của đúng phiên bản không hỗ trợ chúng.

## Quan sát và đánh giá lợi ích

Không thể kết luận Generational ZGC tốt hơn chỉ vì số lần thu gom young nhiều hoặc pause ngắn. Hãy quan sát cả hành vi bộ nhớ và hiệu năng ứng dụng.

### Bật log GC

```bash
java -XX:+UseZGC -Xmx6g -Xlog:gc* -jar application.jar
```

`-Xlog:gc*` cung cấp thông tin chi tiết hơn `-Xlog:gc`, hữu ích khi điều tra chu kỳ thu gom, mức sử dụng heap và các pha GC. Log chi tiết có thể tạo lượng dữ liệu lớn; trong production nên cấu hình rotation và dung lượng lưu trữ phù hợp.

### Các chỉ số cần theo dõi

- **Allocation rate:** lượng bộ nhớ ứng dụng cấp phát theo thời gian. Tốc độ cao thường làm GC phải hoạt động thường xuyên hơn.
- **Live set:** lượng object còn được tham chiếu sau khi GC xử lý. Live set lớn tạo nhu cầu heap nền lớn hơn.
- **Young/old collection activity:** tần suất và thời gian của các hoạt động thu gom từng thế hệ.
- **Allocation stalls:** dấu hiệu luồng ứng dụng phải chờ GC thu hồi vùng nhớ để tiếp tục cấp phát.
- **GC CPU:** CPU dành cho GC và CPU còn lại cho ứng dụng.
- **Latency:** thời gian phản hồi, đặc biệt các phân vị p95 và p99.
- **Throughput:** số request hoặc công việc hoàn tất trong một đơn vị thời gian.
- **Heap committed và footprint:** bộ nhớ heap JVM đã commit và tổng bộ nhớ tiến trình sử dụng.

### Quy trình benchmark

1. Chọn workload đại diện cho tải bình thường và tải cao điểm; giữ nguyên dữ liệu đầu vào giữa các lần thử.
2. Ghi lại tốc độ cấp phát, live set, CPU, throughput và p95/p99 latency của cấu hình hiện tại.
3. Chạy cùng workload với `-XX:+UseZGC`, cấp đủ heap và bật log GC.
4. Chạy đủ lâu để vượt qua giai đoạn khởi động và thu được nhiều chu kỳ GC ổn định.
5. So sánh cả độ trễ, throughput, CPU và bộ nhớ; không chỉ nhìn vào pause time.
6. Lặp lại khi thay đổi JDK, giới hạn CPU, giới hạn bộ nhớ hoặc đặc điểm tải.

Nếu mục tiêu là giảm độ trễ, cần kiểm tra p95/p99 và các spike. Nếu mục tiêu là giảm chi phí hạ tầng, cần xem CPU, heap committed và footprint. Một cấu hình có pause ngắn nhưng chiếm CPU hoặc bộ nhớ quá lớn chưa chắc là lựa chọn phù hợp.

## Khi nào lợi ích phân thế hệ có thể thấp?

Generational ZGC không đảm bảo cải thiện giống nhau cho mọi workload. Lợi ích có thể thấp hơn khi:

- Phần lớn object sống qua nhiều chu kỳ vì ứng dụng giữ tham chiếu lâu.
- Live set chiếm phần lớn heap và old generation cần nhiều công việc để xử lý.
- Ứng dụng bị giới hạn CPU đến mức GC đồng thời cạnh tranh mạnh với luồng nghiệp vụ.
- Heap quá nhỏ so với live set và tốc độ cấp phát, khiến GC không có đủ headroom.
- Nút thắt hiệu năng nằm ở I/O, lock contention, thuật toán hoặc truy cập cơ sở dữ liệu thay vì GC.

Trong các trường hợp này, cần xem lại cấu trúc dữ liệu, vòng đời cache, tốc độ cấp phát, heap và tài nguyên CPU. Đổi collector không thể thay thế việc sửa một live set không cần thiết hoặc một thuật toán tạo quá nhiều object.

## Lỗi thường gặp

- **Nghĩ mọi object có tuổi thọ giống nhau:** vòng đời phụ thuộc khả năng còn được tham chiếu, không phụ thuộc tên lớp hoặc kích thước object.
- **Cho rằng lập trình viên phải chỉ định object vào young/old:** JVM theo dõi tuổi và tự quản lý việc thăng cấp.
- **Nhầm Generational ZGC với G1:** cả hai có thế hệ, nhưng thuật toán, cách tổ chức vùng nhớ và pause behavior khác nhau.
- **Dùng thuật ngữ Eden/Survivor hoặc minor/major như thể là chi tiết nội bộ ZGC:** hãy dùng khái niệm young/old collection khi nói về Generational ZGC và đối chiếu tài liệu đúng collector.
- **Nghĩ object sống lâu không bao giờ được thu gom:** khi không còn reachable, object thuộc old generation vẫn có thể trở thành rác.
- **Nghĩ ZGC không có pause hoặc không dùng CPU:** phần lớn công việc chạy đồng thời nhưng vẫn có các điểm phối hợp và chi phí CPU.
- **Dùng cờ `ZGenerational` trên JDK mới:** tùy chọn đã bị loại bỏ từ JDK 24; chỉ cần `-XX:+UseZGC`.
- **Giảm heap chỉ vì young collection hiệu quả:** vẫn phải cấp đủ bộ nhớ cho live set và headroom trong lúc GC chạy.
- **Đánh giá chỉ bằng thời gian pause:** phải đo cả throughput, CPU, allocation rate, live set và footprint.

## Kết luận

Phân thế hệ tận dụng thực tế rằng nhiều object trong ứng dụng chỉ sống trong thời gian ngắn, trong khi một tập nhỏ hơn tồn tại lâu. Generational ZGC thu gom young generation thường xuyên hơn và điều phối việc thu gom old generation theo nhu cầu, nhờ đó hướng tới giảm allocation stalls, heap headroom cần thiết và CPU overhead cho GC. ZGC tự điều chỉnh kích thước thế hệ, số luồng GC và ngưỡng thăng cấp; ứng dụng chủ yếu cần cấp đủ heap và đo workload thực tế. Trên JDK 27, Generational ZGC là chế độ ZGC hiện hành; từ JDK 24, chế độ không phân thế hệ và cờ `ZGenerational` đã bị loại bỏ.

## Tài liệu tham khảo

- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — giới thiệu young/old generation và các mục tiêu giảm allocation stalls, heap overhead và CPU overhead.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — chuyển chế độ mặc định của ZGC sang phân thế hệ trong JDK 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — loại bỏ chế độ không phân thế hệ trong JDK 24.
- [Oracle Java SE 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — hành vi ZGC hiện hành, điều chỉnh tự động, heap sizing và các tùy chọn liên quan.
- [Oracle Java SE 27 — Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-collector-implementation.html) — giả thuyết phân thế hệ yếu, phân bố tuổi thọ đối tượng và các khái niệm generation.
- [Oracle JDK 23 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-23.html) — ghi nhận Generational ZGC trở thành chế độ mặc định trong JDK 23.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — ghi nhận chế độ không phân thế hệ của ZGC bị loại bỏ.
