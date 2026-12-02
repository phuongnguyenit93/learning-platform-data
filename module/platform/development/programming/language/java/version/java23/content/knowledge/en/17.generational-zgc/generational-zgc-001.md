# Java 23 chuyển chế độ mặc định của ZGC sang phân thế hệ

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích ý nghĩa của việc ZGC chuyển sang chế độ phân thế hệ mặc định trong JDK 23.
- Mô tả vai trò của thế hệ trẻ (young generation) và thế hệ già (old generation) trong quá trình thu gom rác.
- Phân biệt thay đổi ở JDK 23 với trạng thái hiện hành từ JDK 24 trở đi.
- Bật ZGC, đọc log cơ bản và đánh giá xem bộ thu gom này có phù hợp với ứng dụng hay không.

## ZGC và ý nghĩa của thay đổi trong Java 23

ZGC (Z Garbage Collector) là bộ thu gom rác của HotSpot được thiết kế cho ứng dụng cần độ trễ thấp. Phần lớn công việc tốn kém của ZGC được thực hiện đồng thời với các luồng ứng dụng. Vì vậy, thời gian tạm dừng ứng dụng do GC có thể được giữ rất ngắn và ít phụ thuộc vào kích thước heap hơn so với cách thu gom phải dừng ứng dụng trong thời gian dài.

JEP 474, được đưa vào JDK 23, thay đổi **chế độ mặc định bên trong ZGC** sang generational ZGC (ZGC phân thế hệ). Khi ứng dụng chọn ZGC bằng `-XX:+UseZGC`, JVM sử dụng chế độ phân thế hệ mà không cần thêm tùy chọn để bật chế độ này. JDK 23 cũng đánh dấu chế độ không phân thế hệ là deprecated, với kế hoạch loại bỏ trong một bản phát hành sau đó.

Điểm cần phân biệt: JEP 474 không có nghĩa là mọi ứng dụng Java tự động dùng ZGC. Tùy chọn `-XX:+UseZGC` vẫn là cách yêu cầu JVM sử dụng ZGC. Thay đổi của JDK 23 chỉ quyết định ZGC hoạt động theo mô hình phân thế hệ nào khi ZGC được chọn.

### Trạng thái theo phiên bản JDK

| Phiên bản | Thay đổi | Ý nghĩa khi cấu hình |
|---|---|---|
| JDK 21 | Generational ZGC được giới thiệu qua JEP 439. | Đây là mốc xuất hiện của thiết kế phân thế hệ. |
| JDK 23 | JEP 474 chuyển mặc định của ZGC sang chế độ phân thế hệ và deprecate chế độ không phân thế hệ. | Khi bật `-XX:+UseZGC`, chế độ phân thế hệ được dùng mặc định. |
| JDK 24 trở đi | JEP 490 loại bỏ chế độ không phân thế hệ và tùy chọn `ZGenerational`. | ZGC chỉ còn chế độ phân thế hệ; dùng `-XX:+UseZGC` để chọn ZGC. |

Vì vậy, khi đọc tài liệu hoặc cấu hình cũ, cần chú ý phiên bản JDK mà tài liệu đó đề cập. Các ví dụ yêu cầu bật/tắt `ZGenerational` thuộc giai đoạn chuyển tiếp và không còn phù hợp với JDK hiện hành. Từ JDK 24, tùy chọn này đã bị loại bỏ; không thêm `-XX:+ZGenerational` hoặc `-XX:-ZGenerational` vào cấu hình chạy mới.

## Vì sao ZGC sử dụng các thế hệ?

Thiết kế phân thế hệ dựa trên *weak generational hypothesis* (giả thuyết phân thế hệ yếu): trong nhiều ứng dụng, phần lớn đối tượng chỉ tồn tại trong thời gian ngắn. Ví dụ, một yêu cầu HTTP có thể tạo ra đối tượng request, DTO, iterator, chuỗi tạm và các collection trung gian. Khi xử lý yêu cầu kết thúc, nhiều đối tượng trong số đó không còn được tham chiếu và có thể thu hồi.

Một số đối tượng khác tồn tại lâu hơn, chẳng hạn cache, cấu hình đã nạp, session hoặc dữ liệu dùng chung. Nếu bộ thu gom phải xử lý toàn bộ tập đối tượng trong heap ở mỗi chu kỳ, nó sẽ tiêu tốn công sức cho cả những đối tượng cũ vẫn còn sống. Phân thế hệ cho phép JVM ưu tiên phần heap có nhiều đối tượng mới và thường nhanh chóng trở thành rác.

Generational ZGC chia heap thành hai thế hệ logic:

- **Young generation:** chứa các đối tượng mới được cấp phát. Đây thường là nơi có tỷ lệ đối tượng chết cao, nên ZGC có thể thu gom thế hệ này thường xuyên hơn.
- **Old generation:** chứa các đối tượng đã sống sót qua đủ thời gian hoặc chu kỳ thu gom để được chuyển sang thế hệ già. ZGC thu gom thế hệ này theo nhu cầu, thay vì phải xử lý nó trong mọi chu kỳ thu gom đối tượng trẻ.

Đối tượng còn được tham chiếu sau một chu kỳ thu gom ở young generation có thể tiếp tục được giữ lại; khi đạt ngưỡng tuổi do JVM điều chỉnh, đối tượng được chuyển sang old generation. Việc một đối tượng sống lâu hay không được JVM xác định dựa trên trạng thái thực tế của ứng dụng, không phải do lập trình viên tự gán thế hệ cho từng object.

```mermaid
flowchart TD
    A[Ứng dụng cấp phát đối tượng] --> B[Young generation]
    B --> C{Đối tượng còn sống sau GC?}
    C -->|Không| D[Thu hồi vùng nhớ của đối tượng]
    C -->|Có| E[Tiếp tục giữ lại và theo dõi tuổi]
    E --> F[Đạt ngưỡng thăng cấp]
    F --> G[Old generation]
    G --> H[Thu gom old generation khi cần]
```

Sơ đồ mô tả luồng khái niệm. JVM tự quản lý việc điều chỉnh kích thước các thế hệ, số luồng GC và ngưỡng thăng cấp; ứng dụng không cần tự di chuyển đối tượng hoặc tự xác định thời điểm thu gom.

## Lợi ích và giới hạn cần hiểu đúng

Generational ZGC tận dụng việc nhiều đối tượng chết trẻ để giảm lượng công việc cần thực hiện cho mỗi lần thu gom. Các mục tiêu thiết kế của JEP 439 so với ZGC không phân thế hệ gồm:

- Giảm nguy cơ ứng dụng phải chờ GC giải phóng bộ nhớ khi tốc độ cấp phát tăng cao (*allocation stalls*).
- Giảm lượng bộ nhớ heap dự phòng cần thiết để GC theo kịp tốc độ cấp phát.
- Giảm lượng CPU dành cho hoạt động thu gom rác.

Thiết kế này giữ lại mục tiêu độ trễ thấp của ZGC. Tuy nhiên, các lợi ích trên là mục tiêu và xu hướng hiệu năng, không phải cam kết rằng mọi ứng dụng đều nhanh hơn với cùng một tỷ lệ. Kết quả phụ thuộc vào phân bố vòng đời đối tượng, tốc độ cấp phát, lượng dữ liệu còn sống, dung lượng heap và tài nguyên CPU được cấp cho tiến trình.

ZGC cũng không loại bỏ hoàn toàn các điểm dừng ứng dụng. Một số bước vẫn cần phối hợp với các luồng ứng dụng; mục tiêu là giữ các khoảng dừng đó rất ngắn. Ngoài ra, GC chạy đồng thời vẫn tiêu thụ CPU. Nếu ứng dụng bị giới hạn CPU quá chặt, GC có thể thiếu tài nguyên để thu gom nhanh bằng tốc độ cấp phát.

Do đó, không nên chọn ZGC chỉ vì heap lớn hoặc vì muốn giảm mọi loại độ trễ. ZGC phù hợp khi độ trễ phản hồi là ưu tiên cao, nhưng cần đo cả throughput, CPU và bộ nhớ để xác nhận lựa chọn.

## Bật ZGC trên JDK hiện hành

Với JDK 23, generational ZGC là chế độ mặc định khi bật ZGC. Từ JDK 24 trở đi, đây là chế độ duy nhất của ZGC. Cấu hình cơ bản:

```bash
java -XX:+UseZGC -Xmx6g -Xlog:gc -jar app.jar
```

Trong ví dụ:

- `-XX:+UseZGC` yêu cầu JVM sử dụng ZGC.
- `-Xmx6g` đặt giới hạn heap tối đa là 6 GB. Đây chỉ là giá trị minh họa; cần chọn theo lượng dữ liệu sống, tốc độ cấp phát và giới hạn bộ nhớ của môi trường triển khai.
- `-Xlog:gc` bật log GC ở mức cơ bản để quan sát các chu kỳ thu gom.

Khi cần thông tin chẩn đoán chi tiết hơn, có thể dùng `-Xlog:gc*`. Log chi tiết có thể tạo nhiều dữ liệu, vì vậy nên giới hạn thời gian hoặc cấu hình đầu ra phù hợp trong môi trường sản xuất.

Không cần bật thêm cờ phân thế hệ trên JDK hiện hành. Đặc biệt, không giữ các cờ `-XX:+ZGenerational` hoặc `-XX:-ZGenerational` trong cấu hình JDK 24 trở đi vì tùy chọn `ZGenerational` đã bị loại bỏ.

## Điều chỉnh và theo dõi hiệu năng

ZGC được thiết kế để tự thích ứng. Trong lúc ứng dụng chạy, JVM điều chỉnh kích thước các thế hệ, số luồng GC và ngưỡng tuổi của đối tượng. Vì thế, điểm bắt đầu hữu ích nhất thường là cấp đủ heap tối đa và đo tải thực tế, thay vì cố định thủ công mọi tham số nội bộ của bộ thu gom.

### Cấp đủ heap headroom

Vì ZGC thực hiện nhiều công việc đồng thời, ứng dụng vẫn tiếp tục cấp phát trong lúc GC đang chạy. Heap cần đủ chỗ cho:

1. Tập đối tượng còn sống mà ứng dụng phải giữ.
2. Lượng đối tượng mới được cấp phát trong thời gian GC hoàn thành công việc.
3. Biến động về tốc độ cấp phát khi tải tăng đột ngột.

Nếu `-Xmx` quá thấp so với tập đối tượng sống và tốc độ cấp phát, GC có thể không thu hồi bộ nhớ đủ nhanh; ứng dụng có nguy cơ phải chờ cấp phát. Tăng heap có thể giúp, nhưng heap quá lớn cũng làm tăng mức sử dụng bộ nhớ và có thể ảnh hưởng đến mật độ triển khai. Cần tìm điểm cân bằng bằng số liệu của ứng dụng.

Khi chạy trong container, không đặt `-Xmx` bằng toàn bộ giới hạn bộ nhớ container. JVM còn cần bộ nhớ native, metadata, thread stack, code cache và các vùng ngoài Java heap. Hãy để lại khoảng dự phòng phù hợp với tiến trình và giới hạn thực tế của nền tảng.

### Đọc log GC

Bắt đầu với `-Xlog:gc` để quan sát tần suất và thời lượng các sự kiện GC. Khi cần tìm nguyên nhân, bật `-Xlog:gc*` trong một lần chạy có kiểm soát để xem thêm thông tin về các pha và heap.

Khi đọc log, hãy xem xét đồng thời:

- Tần suất và thời lượng các lần thu gom young và old.
- Mức sử dụng heap trước và sau GC, cũng như xu hướng tăng của lượng dữ liệu còn sống.
- Dấu hiệu ứng dụng bị chậm cấp phát hoặc GC phải hoạt động liên tục.
- CPU dành cho GC và CPU còn lại cho luồng ứng dụng.
- Độ trễ phản hồi của ứng dụng, đặc biệt các phân vị p95 và p99.

Không kết luận ZGC tốt hơn chỉ dựa trên thời gian pause. Một cấu hình có pause ngắn nhưng tiêu thụ CPU quá cao hoặc làm giảm throughput vẫn có thể không phù hợp với yêu cầu dịch vụ.

### Quy trình đánh giá thực tế

1. Chọn một workload đại diện cho lưu lượng bình thường và giờ cao điểm; giữ nguyên dữ liệu và điều kiện chạy giữa các lần thử.
2. Chạy ứng dụng với ZGC và thu thập log GC, CPU, bộ nhớ, throughput cùng p95/p99 latency.
3. Chạy đủ lâu để vượt qua giai đoạn khởi động và có dữ liệu ổn định.
4. So sánh với bộ thu gom hiện tại theo các chỉ số của sản phẩm, không chỉ theo số lần GC hoặc thời gian pause.
5. Kiểm tra lại khi thay đổi JDK, giới hạn CPU, giới hạn bộ nhớ hoặc đặc điểm tải vì các thay đổi đó có thể làm kết quả khác đi.

## Khi nào nên cân nhắc ZGC?

ZGC đáng để thử khi ứng dụng có một hoặc nhiều đặc điểm sau:

- Yêu cầu thời gian phản hồi thấp và nhạy với các đợt dừng do GC.
- Heap lớn hoặc lượng đối tượng sống lớn, khiến thời gian dừng dài trở thành rủi ro.
- Tốc độ cấp phát cao và có nhiều đối tượng ngắn hạn.
- Có đủ CPU và bộ nhớ để GC chạy đồng thời với ứng dụng.

Nếu mục tiêu chính là throughput tối đa, ứng dụng ít nhạy với pause, hoặc môi trường có ngân sách CPU rất hạn chế, hãy đo và so sánh ZGC với các bộ thu gom khác trên đúng workload. Không có một bộ thu gom tối ưu cho mọi loại ứng dụng.

Việc chuyển sang ZGC thường không đòi hỏi sửa mã Java của ứng dụng. Tuy vậy, khi nâng cấp JDK, cần kiểm tra lại tham số JVM, log GC, dashboard và ngưỡng cảnh báo. Cùng một cấu hình `-XX:+UseZGC` có thể dẫn tới hành vi thu gom khác nhau giữa các thế hệ JDK do JDK 23 thay đổi chế độ mặc định.

## Lưu ý khi nâng cấp JDK

- **Từ JDK 21/22 lên JDK 23:** chế độ phân thế hệ trở thành mặc định khi chọn ZGC. Hãy đánh giá lại hiệu năng và cách diễn giải log GC sau nâng cấp.
- **Từ JDK 23 lên JDK 24 trở đi:** chế độ không phân thế hệ bị loại bỏ; tùy chọn `ZGenerational` cũng bị loại bỏ. Xóa các cờ liên quan đến tùy chọn này khỏi script khởi chạy và cấu hình triển khai.
- **Khi triển khai mới:** dùng một bản JDK còn được nhà cung cấp hỗ trợ và kiểm tra tài liệu của đúng bản phân phối JDK đang chạy. Bài này mô tả mốc thay đổi ở JDK 23 và trạng thái generational-only của các JDK hiện hành.

## Kết luận

JDK 23 đưa generational ZGC thành chế độ mặc định khi ứng dụng chọn ZGC, dựa trên nhận định rằng phần lớn đối tượng thường có vòng đời ngắn. Việc tách young generation và old generation giúp GC tập trung thu hồi đối tượng trẻ thường xuyên hơn, với mục tiêu giảm chi phí CPU, nhu cầu heap dự phòng và nguy cơ allocation stalls. JDK 24 tiếp tục hoàn tất chuyển đổi bằng cách loại bỏ chế độ không phân thế hệ. Vì vậy, trên JDK hiện hành, cấu hình cần nhớ là `-XX:+UseZGC`; hãy đo workload thực tế để xác nhận độ trễ, throughput, CPU và mức sử dụng bộ nhớ đạt yêu cầu.

## Tài liệu tham khảo

- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — giới thiệu thiết kế ZGC phân thế hệ và các mục tiêu hiệu năng.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — thay đổi chế độ mặc định của ZGC trong JDK 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — loại bỏ chế độ không phân thế hệ trong JDK 24.
- [Oracle Java 25: The Z Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/z-garbage-collector1.html) — hướng dẫn hiện hành về cách bật, đặc tính và điều chỉnh ZGC.
- [Oracle JDK 24: Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — ghi nhận việc loại bỏ chế độ không phân thế hệ trong JDK 24.
