# Thu gom đồng thời và mục tiêu giảm thời gian dừng

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vì sao ZGC thực hiện phần lớn công việc thu gom khi các luồng ứng dụng vẫn chạy.
- Nhận biết ba điểm dừng đồng bộ chính: `Pause Mark Start`, `Pause Mark End` và `Pause Relocate Start`.
- Mô tả các pha concurrent mark, chuẩn bị relocation và concurrent relocate.
- Hiểu vai trò của load barrier và store barrier trong Generational ZGC.
- Đọc log để phân biệt thời gian ứng dụng bị dừng với thời gian GC làm việc đồng thời.
- Hiểu mục tiêu latency của ZGC và giới hạn của tuyên bố về thời gian pause.
- Phân biệt cơ chế ZGC với chu kỳ thu gom và pause-time goal của G1.

## Trạng thái ZGC trong JDK hiện hành

ZGC là bộ thu gom rác độ trễ thấp của HotSpot. Điểm thiết kế quan trọng là phần lớn công việc tốn kém — đánh dấu đối tượng còn sống, chuẩn bị vùng cần di chuyển và di chuyển đối tượng — được thực hiện đồng thời với các luồng ứng dụng (*mutator threads*). Ứng dụng vẫn có thể tiếp tục thực thi trong phần lớn thời gian GC xử lý heap.

Từ JDK 21, ZGC có chế độ phân thế hệ qua JEP 439. JDK 23 chuyển chế độ phân thế hệ thành mặc định khi chọn ZGC qua JEP 474; JDK 24 loại bỏ chế độ không phân thế hệ qua JEP 490. Vì vậy, trên JDK 27, ZGC chỉ còn Generational ZGC. Không cần và không nên thêm cờ `-XX:+ZGenerational` vào cấu hình hiện hành.

Tài liệu Java SE 27 mô tả ZGC là collector độ trễ thấp, thực hiện các công việc GC tốn kém đồng thời và có thời gian pause không phụ thuộc vào kích thước heap. Tài liệu lệnh `java` mô tả mục tiêu pause tối đa ở mức vài mili giây, với một chi phí throughput nhất định. Đây là đặc tính thiết kế và mục tiêu hiệu năng; nó không phải cam kết thời gian dừng tối đa cho mọi lần chạy hoặc mọi môi trường.

## Vì sao ZGC cần làm việc đồng thời?

Với một collector dừng ứng dụng để thực hiện toàn bộ công việc, thời gian ứng dụng không tiến triển có thể tăng theo lượng dữ liệu cần đánh dấu hoặc di chuyển. Điều đó gây rủi ro cho dịch vụ có yêu cầu phản hồi chặt, nhất là khi heap lớn.

ZGC chuyển phần lớn công việc này sang các GC worker chạy song song với ứng dụng. Để việc đó an toàn, ZGC phối hợp với các luồng ứng dụng bằng cơ chế barrier:

- **Load barrier** kiểm tra tham chiếu khi ứng dụng đọc object reference. Nếu tham chiếu cần được cập nhật sau khi object di chuyển, barrier có thể tìm vị trí mới và tự sửa tham chiếu (*self-healing*).
- **Store barrier** hỗ trợ theo dõi các thay đổi tham chiếu cần thiết cho quá trình thu gom phân thế hệ, đặc biệt quan hệ tham chiếu giữa old generation và young generation.

Nhờ barrier, GC có thể tiếp tục đánh dấu và di chuyển object trong khi ứng dụng vẫn đọc, ghi và cấp phát dữ liệu. Đổi lại, barrier có chi phí khi ứng dụng truy cập tham chiếu và GC cạnh tranh CPU với các luồng nghiệp vụ. Vì vậy, pause ngắn không đồng nghĩa tổng chi phí GC bằng không.

## Các điểm dừng đồng bộ và pha concurrent

Một chu kỳ young collection của Generational ZGC có thể được hiểu qua ba điểm dừng đồng bộ chính xen kẽ với các pha concurrent. Tên pha dưới đây cũng có thể quan sát trong GC log của HotSpot. Đây là sơ đồ khái niệm; chu kỳ old collection có thể có thêm các pha và một số bước có thể lặp lại tùy trạng thái đánh dấu.

```mermaid
flowchart TD
    A[Pause Mark Start\nĐiểm đồng bộ] --> B[Concurrent Mark\nĐánh dấu object còn sống]
    B --> C[Pause Mark End\nHoàn tất đánh dấu]
    C --> D[Concurrent Mark Free / Reset Relocation Set]
    D --> E[Concurrent Select Relocation Set\nChọn vùng cần di chuyển]
    E --> F[Pause Relocate Start\nChuyển sang pha relocation]
    F --> G[Concurrent Relocate\nDi chuyển object khi ứng dụng chạy]
    G --> H[Hoàn tất chu kỳ / tiếp tục chu kỳ kế tiếp]
    C -. Nếu còn công việc đánh dấu .-> I[Concurrent Mark Continue]
    I --> C
```

### 1. `Pause Mark Start`

Đây là điểm đồng bộ bắt đầu pha đánh dấu. JVM tạm dừng các luồng ứng dụng tại safepoint để chuyển trạng thái đánh dấu sang chu kỳ mới và chuẩn bị dữ liệu cần thiết cho việc mark. Khi điểm đồng bộ hoàn tất, các luồng ứng dụng được tiếp tục chạy trong lúc GC thực hiện phần đánh dấu chính.

Với một số loại collection, log có thể ghi `Pause Mark Start (Major)` khi việc đánh dấu khởi đầu liên quan đến cả young và old generation. Không nên suy ra mọi chu kỳ young và old đều có cùng một chuỗi pause giống hệt nhau.

### 2. `Concurrent Mark`

GC worker lần theo đồ thị object để xác định object còn reachable. Trong lúc đó, ứng dụng vẫn có thể tiếp tục chạy và thay đổi tham chiếu. Barrier giúp ZGC duy trì tính đúng đắn của quá trình đánh dấu khi mutator và GC cùng làm việc.

Nếu đến thời điểm kết thúc mà vẫn còn công việc đánh dấu chưa hoàn tất, ZGC có thể chạy thêm `Concurrent Mark Continue` rồi thử lại điểm đồng bộ kết thúc. Vì vậy, không phải chu kỳ nào cũng có đúng một đoạn concurrent mark duy nhất.

### 3. `Pause Mark End`

Đây là điểm đồng bộ để xác nhận quá trình đánh dấu đã hoàn tất. JVM cần phối hợp với các luồng ứng dụng để xử lý phần công việc đánh dấu còn lại và xác nhận trạng thái nhất quán.

Nếu việc đánh dấu chưa thể kết thúc, GC tiếp tục xử lý concurrent mark rồi thử lại. Pause này là điểm đồng bộ, không phải một lần dừng để quét và xử lý toàn bộ heap.

### 4. Các pha chuẩn bị relocation chạy đồng thời

Sau khi đánh dấu hoàn tất, ZGC thực hiện một số công việc chuẩn bị trong khi ứng dụng tiếp tục chạy:

- `Concurrent Mark Free` giải phóng dữ liệu phụ trợ của pha marking.
- `Concurrent Process Non-Strong` có thể xuất hiện trong chu kỳ old collection để xử lý các tham chiếu không mạnh như soft, weak và phantom references.
- `Concurrent Reset Relocation Set` đặt lại dữ liệu của tập vùng relocation từ chu kỳ trước.
- `Concurrent Select Relocation Set` chọn các page phù hợp để di chuyển object còn sống và thu hồi vùng có nhiều rác.
- `Concurrent Remap Roots` có thể xuất hiện trong quá trình old collection để xử lý các root cần remap.

Các tên pha cụ thể xuất hiện tùy loại collection và phiên bản HotSpot. Điều quan trọng là công việc chuẩn bị chọn vùng di chuyển được thực hiện đồng thời; không nên coi các pha này là một pause dài duy nhất.

### 5. `Pause Relocate Start`

Đây là điểm đồng bộ chuyển sang pha relocation. JVM cập nhật trạng thái cần thiết để các luồng ứng dụng và GC cùng nhận biết rằng object trong relocation set có thể được di chuyển. Sau khi điểm đồng bộ hoàn tất, ứng dụng tiếp tục chạy trong khi GC di chuyển object.

### 6. `Concurrent Relocate`

GC worker di chuyển các object còn sống trong relocation set sang vị trí mới. Các luồng ứng dụng vẫn có thể truy cập object. Khi ứng dụng đọc một tham chiếu cũ, load barrier xác định liệu object đã được di chuyển hay chưa, tìm vị trí mới khi cần và cập nhật tham chiếu đang dùng.

Cơ chế này cho phép relocation diễn ra đồng thời thay vì yêu cầu ứng dụng dừng trong suốt thời gian sao chép object. Thời gian concurrent relocate có thể dài hơn nhiều so với các pause, nhưng phần thời gian đó không phải toàn bộ thời gian ứng dụng bị dừng.

## Young collection và old collection có thể khác nhau

Generational ZGC thu gom young và old generation theo các chu kỳ có quan hệ với nhau. Không nên áp đặt một danh sách pha cố định cho mọi loại collection.

Young collection thường thể hiện rõ ba pause chính: mark start, mark end và relocate start. Các pha concurrent đi kèm gồm mark, mark free, reset/select relocation set và relocate. Trong một số trường hợp, log có thêm `Concurrent Mark Continue` nếu việc đánh dấu cần tiếp tục.

Old collection có thể hiển thị các pha như `Concurrent Process Non-Strong`, `Concurrent Remap Roots` và các bước đồng bộ bổ sung. Việc khởi đầu old marking có thể phối hợp với một young collection dạng major. Do đó, khi phân tích log, hãy đọc nhãn generation và tên collection cùng nhau thay vì coi mọi dòng GC đều thuộc cùng một chu kỳ đơn giản.

Các nhãn `Y` và `O` trong GC log, khi được hiển thị, giúp phân biệt pha liên quan đến young generation và old generation. Chúng là nhãn chẩn đoán; không có nghĩa mỗi lần GC luôn phải chạy tuần tự một chuỗi young rồi một chuỗi old cố định.

## Pause ngắn không có nghĩa toàn bộ GC cycle ngắn

Để đánh giá latency, cần tách ba khái niệm:

| Khái niệm | Ý nghĩa |
|---|---|
| **Pause time** | Khoảng thời gian các luồng ứng dụng bị dừng tại một điểm đồng bộ GC. |
| **Concurrent phase time** | Thời gian GC worker thực hiện công việc trong khi ứng dụng vẫn chạy. |
| **GC cycle duration** | Khoảng thời gian từ lúc một chu kỳ GC bắt đầu đến khi các pha liên quan kết thúc; bao gồm cả thời gian concurrent. |

Một chu kỳ có thể cần hàng chục hoặc hàng trăm mili giây cho concurrent mark và concurrent relocate, trong khi các pause riêng lẻ chỉ chiếm một phần nhỏ. Không cộng toàn bộ thời gian concurrent vào pause time, vì ứng dụng vẫn được phép tiến triển trong khoảng đó.

Tuy nhiên, concurrent phase vẫn có thể làm tăng độ trễ request gián tiếp do GC sử dụng CPU, băng thông bộ nhớ và các tài nguyên khác. Barrier cũng có thể làm tăng chi phí truy cập object. Vì vậy, khi mục tiêu là p99 latency, cần đo cả pause, CPU contention, allocation stalls và thời gian phản hồi đầu cuối.

## Mục tiêu latency là mục tiêu thiết kế, không phải SLA tuyệt đối

Tài liệu JDK 27 mô tả ZGC có pause ở mức vài mili giây và thời gian pause không phụ thuộc kích thước heap. Cách diễn đạt này phản ánh mục tiêu thiết kế và hành vi điển hình của collector. Nó không đảm bảo mọi pause trong mọi hệ thống luôn nhỏ hơn một ngưỡng cố định.

Thời gian quan sát được còn phụ thuộc vào:

- Thời gian các luồng ứng dụng cần để đến safepoint.
- Số lượng và trạng thái của thread, JNI critical section hoặc các hoạt động khác có thể trì hoãn safepoint.
- CPU có sẵn cho GC worker và ứng dụng, đặc biệt trong container bị giới hạn CPU.
- Tải hệ điều hành, scheduling, page fault, commit/uncommit memory và hoạt động I/O.
- Tốc độ cấp phát, live set, heap headroom và khả năng GC theo kịp ứng dụng.
- Chi phí barrier và lượng truy cập tham chiếu trong workload.

Pause time không tăng theo kích thước heap theo cách của một số collector phải dừng ứng dụng để xử lý lượng lớn dữ liệu. Nhưng điều đó không có nghĩa thời gian toàn chu kỳ, throughput hoặc request latency đều độc lập với live set và tải hệ thống.

Không dùng con số “dưới 1 ms” hoặc “vài mili giây” như cam kết production nếu chưa đo trên phần cứng, cấu hình JVM và workload thật. Với dịch vụ có SLO, hãy đặt ngưỡng theo dữ liệu p95/p99 thực tế và kiểm tra các spike hiếm.

## Đọc GC log để tách pause và concurrent work

Trên JDK 27, có thể bật log GC và phase để quan sát tên pha cùng thời lượng:

```bash
java -XX:+UseZGC -Xmx6g -Xlog:gc,gc+phases=debug,safepoint -jar application.jar
```

Trong đó:

- `-XX:+UseZGC` chọn ZGC; trên JDK 27, đây là Generational ZGC.
- `-Xmx6g` đặt giới hạn heap tối đa minh họa. Cần đủ chỗ cho live set và các allocation trong lúc GC chạy.
- `-Xlog:gc` ghi sự kiện và nguyên nhân GC.
- `-Xlog:gc+phases=debug` ghi chi tiết thời lượng các pha, gồm các pha pause và concurrent.
- `-Xlog:safepoint` ghi thông tin safepoint, giúp xem thời gian đồng bộ và thời gian dừng liên quan.

Ví dụ dạng tên pha có thể thấy trong log:

```text
[info][gc,phases] GC(n) Y: Pause Mark Start       ... ms
[info][gc,phases] GC(n) Y: Concurrent Mark         ... ms
[info][gc,phases] GC(n) Y: Pause Mark End           ... ms
[info][gc,phases] GC(n) Y: Concurrent Mark Free     ... ms
[info][gc,phases] GC(n) Y: Concurrent Select Relocation Set ... ms
[info][gc,phases] GC(n) Y: Pause Relocate Start     ... ms
[info][gc,phases] GC(n) Y: Concurrent Relocate      ... ms
```

Đây là mẫu tên pha để nhận diện, không phải một bản ghi thực tế với thời lượng cố định. Old collection có thể có thêm pha và nhãn `O`.

Khi phân tích:

1. Xác định loại collection và generation từ dòng tổng quan GC.
2. Cộng thời lượng các dòng `Pause ...` để hiểu phần dừng được ghi nhận trong GC phase log.
3. Đọc riêng các dòng `Concurrent ...`; không cộng chúng vào tổng pause.
4. Đối chiếu với log safepoint để xem thời gian đồng bộ và dừng thực tế của JVM.
5. So sánh với p95/p99 latency, CPU, allocation rate và allocation stalls của ứng dụng.

Thời gian của một phase trong GC log không nhất thiết bằng toàn bộ thời gian mà người dùng quan sát được. Ví dụ, thread có thể mất thời gian đi đến safepoint; log safepoint giúp phân biệt phần chờ đồng bộ với phần thực thi operation tại safepoint.

## Phân biệt ZGC với G1

ZGC và G1 đều có concurrent work, nhưng cấu trúc chu kỳ và cách quản lý pause khác nhau:

| Tiêu chí | Generational ZGC | G1 |
|---|---|---|
| Công việc chính | Marking và relocation phần lớn chạy đồng thời; các pause là điểm đồng bộ ngắn. | Evacuation và thu hồi region diễn ra trong stop-the-world pauses; concurrent marking xử lý một phần công việc old generation. |
| Di chuyển object | Có concurrent relocation; load barrier giúp ứng dụng truy cập object đã di chuyển. | Evacuation copy object trong collection set trong pause. |
| Điều khiển pause | Tập trung giảm pause; JDK 27 mô tả pause ở mức vài mili giây và ít phụ thuộc heap size. | Có pause-time goal do `-XX:MaxGCPauseMillis` cung cấp làm gợi ý cho heuristic của G1. |
| Công việc concurrent | Mark, chuẩn bị relocation, xử lý tham chiếu và relocate tùy loại collection. | Chủ yếu concurrent marking và các hoạt động refinement liên quan remembered set. |

Không áp dụng `-XX:MaxGCPauseMillis`, `-XX:G1NewSizePercent`, region sizing hoặc các tùy chọn remembered set của G1 để điều khiển ZGC. Đây là các cơ chế gắn với G1, không phải bộ điều khiển pause của ZGC.

## Đánh giá hiệu năng và điều chỉnh phù hợp

ZGC được thiết kế để tự thích ứng và cần ít cấu hình thủ công. Với JDK 27, điểm điều chỉnh quan trọng nhất là `-Xmx`: heap cần đủ chứa live set và có headroom để phục vụ allocation trong lúc GC thực hiện công việc concurrent.

Một cấu hình bắt đầu đơn giản:

```bash
java -XX:+UseZGC -Xms2g -Xmx6g -Xlog:gc -jar application.jar
```

Các giá trị `-Xms` và `-Xmx` chỉ là ví dụ. Khi cần latency ổn định hơn, tài liệu JDK 27 đề cập việc cân nhắc đặt `-Xms` bằng `-Xmx` và `-XX:+AlwaysPreTouch` để chuyển công việc commit/page-in bộ nhớ về thời điểm khởi động. Cần cân nhắc footprint bộ nhớ trước khi áp dụng.

Đánh giá theo các chỉ số:

- p95/p99 và maximum request latency.
- Thời lượng và tần suất các pause của ZGC.
- Thời gian concurrent mark/relocate và CPU mà GC sử dụng.
- Allocation rate, live set, heap committed và allocation stalls.
- Throughput trong tải bình thường và tải cao điểm.

Nếu pause đã ngắn nhưng p99 vẫn cao, hãy kiểm tra CPU contention, barrier overhead, I/O, lock contention và safepoint delay trước khi kết luận GC pause là nguyên nhân. Nếu GC không theo kịp allocation, hãy xem lại heap headroom, live set và tốc độ cấp phát.

## Lỗi thường gặp

- **Coi concurrent phase là thời gian ứng dụng bị dừng:** các pha concurrent chạy song song với ứng dụng; chỉ các pha pause/safepoint mới dừng các luồng ứng dụng.
- **Cộng thời gian concurrent vào pause time:** hai loại thời gian mô tả hai trạng thái thực thi khác nhau.
- **Coi vài mili giây là hard guarantee:** đây là mục tiêu/đặc tính thiết kế, không phải SLA tuyệt đối.
- **Nghĩ heap càng lớn thì pause càng dài theo tỷ lệ:** pause của ZGC được thiết kế ít phụ thuộc kích thước heap, nhưng heap và live set vẫn ảnh hưởng chu kỳ, CPU và bộ nhớ.
- **Nghĩ concurrent work miễn phí:** GC vẫn dùng CPU, băng thông bộ nhớ và barrier có chi phí.
- **Cho rằng mọi collection có cùng danh sách phase:** young và old collection có thể có các pha bổ sung hoặc khác nhau; đọc generation tag và loại collection trong log.
- **Nhầm ZGC với G1:** không dùng pause target, region evacuation hoặc remembered-set tuning của G1 để giải thích hay cấu hình ZGC.
- **Dùng cờ generational cũ:** từ JDK 24, ZGC chỉ còn chế độ phân thế hệ; không dùng `-XX:+ZGenerational` hoặc `-XX:-ZGenerational`.
- **Chỉ nhìn pause time:** cần xem p99 latency, safepoint, concurrent CPU, allocation stalls và throughput.

## Kết luận

Generational ZGC giảm thời gian ứng dụng bị dừng bằng cách thực hiện marking, chuẩn bị relocation và di chuyển object phần lớn ở các pha concurrent. Ba điểm đồng bộ thường gặp là `Pause Mark Start`, `Pause Mark End` và `Pause Relocate Start`; một số collection có thêm pha hoặc lặp lại bước marking. Mục tiêu pause ở mức vài mili giây và tính ít phụ thuộc heap size là đặc tính thiết kế, không phải cam kết tuyệt đối cho mọi môi trường. Khi đánh giá, hãy tách thời gian pause khỏi thời gian concurrent, đọc cả GC phase log lẫn safepoint log, và đo latency đầu cuối cùng CPU/throughput. Các khái niệm pause-time goal và region evacuation của G1 không được áp dụng trực tiếp cho ZGC.

## Tài liệu tham khảo

- [Oracle Java SE 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — mục tiêu độ trễ, công việc concurrent, pause độc lập với heap size và yêu cầu heap headroom.
- [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — mô tả `-XX:+UseZGC`, mức pause vài mili giây và chi phí throughput.
- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — thiết kế phân thế hệ và các barrier hỗ trợ hoạt động đồng thời.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — thay đổi mặc định trong JDK 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — loại bỏ chế độ không phân thế hệ từ JDK 24.
- [Oracle Java SE 27 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — tài liệu đối chiếu để phân biệt cơ chế pause và evacuation của G1 với ZGC.
