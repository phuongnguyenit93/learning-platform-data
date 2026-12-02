# JEP 404: Generational Shenandoah, tính năng experimental trong Java 24

## 1. Bối cảnh và trạng thái công nghệ còn áp dụng

**Shenandoah** là garbage collector (GC) của HotSpot hướng tới **độ trễ dừng ứng dụng thấp** (*low pause time*). Nó thực hiện phần lớn công việc như đánh dấu và di chuyển đối tượng **đồng thời với các thread ứng dụng** (*mutators*). Điều này giúp thời gian dừng do GC ít phụ thuộc trực tiếp vào kích thước heap hơn so với một collector phải xử lý phần lớn heap trong các lần stop-the-world (STW).

Tuy nhiên, **Shenandoah ban đầu chủ yếu vận hành như collector một thế hệ** (*single-generation*): khi thu gom, nó phải xem xét nhiều đối tượng thuộc các độ tuổi khác nhau. Trong khi đó, nhiều ứng dụng Java có **phần lớn đối tượng mới tạo sống rất ngắn**, ví dụ JSON payload, request DTO và buffer tạm. Việc phân biệt các đối tượng mới với đối tượng sống lâu cho phép GC thường xuyên xử lý **young generation**, không phải lúc nào cũng quét toàn bộ tập đối tượng.

**JEP 404 — Generational Shenandoah (Experimental)** đưa chế độ phân thế hệ vào JDK 24. Nội dung bài thuộc chương **Generational Shenandoah** trong module `JAVA_VERSION_JAVA24`, nhưng sẽ phân biệt **bối cảnh experimental của JDK 24** với cách cấu hình **product feature trên JDK hiện hành**, theo ghi chú chỉ sử dụng kiến thức còn áp dụng.

### Trạng thái từ JDK 24 đến JDK 27 (cập nhật 29/11/2026)

| JDK | JEP / trạng thái | Kết luận thực hành |
| --- | --- | --- |
| **JDK 24** | [JEP 404](https://openjdk.org/jeps/404) — **experimental generational mode** | Cần bật `-XX:+UnlockExperimentalVMOptions` và chọn `-XX:ShenandoahGCMode=generational` cùng `-XX:+UseShenandoahGC`. |
| **JDK 25 LTS** | [JEP 521](https://openjdk.org/jeps/521) — generational mode trở thành **product feature** | Không cần unlock experimental; vẫn **opt-in**. |
| **JDK 26** | Tiếp tục hỗ trợ chế độ **product** | Chọn `ShenandoahGCMode=generational` nếu muốn dùng; kiểm tra JVM distribution. |
| **JDK 27** | Product feature vẫn khả dụng | Khi đã chọn Shenandoah, mặc định `ShenandoahGCMode=satb` (một thế hệ), **chưa mặc định generational**. |
| **JDK 28 (tương lai tính từ ngày viết)** | [JEP 535](https://openjdk.org/jeps/535) đã được **targeted** để chuyển mặc định Shenandoah sang generational | **Không áp dụng ngược** thay đổi dự kiến của JDK 28 cho JDK 27 hoặc 25. |

**Lưu ý quan trọng:** Shenandoah collector bản thân nó **không phải tính năng mới trong JDK 24**; chế độ *generational* mới được đưa vào theo JEP 404. **Generational Shenandoah hiện không còn experimental trên JDK 25–27**, nhưng lựa chọn collector và chế độ GC vẫn là cấu hình JVM tùy mục đích. Không nên viết “Shenandoah mặc định là generational trên JDK 27”, và cũng không dùng cờ unlock experimental kiểu JDK 24 làm khuyến nghị bắt buộc trên JDK 25+.

Đây là **thay đổi trong HotSpot VM**, không phải preview language/API. **Không dùng `--enable-preview`** để bật generational GC.

### Mục tiêu bài học

Sau bài này, bạn có thể:

1. Giải thích mục đích của JEP 404, nguyên lý giả thuyết thế hệ và đặc tính concurrent của Shenandoah.
2. Phân biệt **SATB single-generation**, **Generational Shenandoah**, **G1** và **ZGC** theo nhu cầu vận hành.
3. Mô tả **young/old**, **promotion**, **old-to-young references** và **remembered sets**.
4. Cấu hình đúng cờ **JDK 24 experimental** hoặc **JDK 25–27 product**.
5. Viết workload Java nhỏ, đọc **GC logs** để xác nhận collector/chế độ thực tế, so sánh throughput, p95/p99 latency và memory.
6. Nhận diện giới hạn: concurrent GC vẫn có các pha STW và có thể gặp **degenerated/full GC** dưới áp lực tài nguyên.
7. Lập kế hoạch kiểm thử và nâng JDK dựa vào dữ liệu chứ không chép máy móc các flags của Shenandoah cũ.

## 2. Vì sao thêm thế hệ vào một collector concurrent?

Một đặc tính phổ biến của workload Java là *weak generational hypothesis*: **đa số đối tượng chết sớm**, còn một phần nhỏ sống lâu. Ví dụ với HTTP request:

- `byte[]` và `StringBuilder` tạm để parse JSON có thể trở thành garbage ngay sau request.
- DTO tạm, danh sách mapping và object trung gian thường sống trong thời gian ngắn.
- Configuration, routing metadata, caches và connection pools thường sống lâu.
- Có đối tượng sống lâu *vì bị giữ reference*, nhưng nó có thể không còn hữu ích nghiệp vụ; đó là memory leak chứ không phải công việc GC tự sửa được.

Nếu một collector luôn xem xét cả object trẻ và object già, nó có thể lặp lại công việc với nhiều object vẫn còn sống. **Generational collection** tập trung thu gom các object trẻ trước, tận dụng xác suất chết sớm cao, đồng thời quản lý những object sống lâu riêng biệt.

```mermaid
flowchart LR
    A["Mutator tạo đối tượng"] --> B["Young generation"]
    B -->|"Chết sớm"| C["Thu hồi ở young GC"]
    B -->|"Sống qua nhiều chu kỳ / tiêu chí promotion"| D["Old generation"]
    D -->|"Hết reachable"| E["Old / global collection"]
    F["Old object giữ reference mới"] --> G["Remembered set"]
    G --> B
```

Trong Generational Shenandoah:

- **Young generation** nhận đa số đối tượng mới và được thu gom thường xuyên hơn.
- **Old generation** chứa đối tượng sống lâu hoặc được **promote** sau khi đủ điều kiện.
- **Young collections** có thể xử lý phần trẻ mà không phải đánh dấu lại tất cả object già.
- **Old-generation collection** vẫn cần thiết để thu hồi những object già không còn reachable.
- **Global collection** có thể xử lý toàn heap khi cần; generational không có nghĩa chỉ còn các lần young GC.
- Cả hai thế hệ cùng được quản lý trong **một Java heap**; không phải hai tiến trình độc lập.

**Không mặc định rằng object sẽ được promote sau đúng N lần GC**. Tiêu chí promotion/region age/tenuring do implementation và ergonomics quyết định và có thể thay đổi theo JDK/workload.

### 2.1. So sánh với Shenandoah một thế hệ

| Khía cạnh | Shenandoah `satb` truyền thống | Shenandoah `generational` |
| --- | --- | --- |
| Tổ chức heap | Không phân young/old phục vụ collection theo cùng mô hình thế hệ | Tổ chức **young** và **old** |
| Mục tiêu | Low-latency concurrent GC | Giữ low-latency, cải thiện **sustainable throughput**, xử lý allocation spikes và hiệu quả bộ nhớ |
| Chu kỳ thu gom | Thường đánh dấu/thu gom trên phạm vi rộng hơn | Có **young cycles**, **old cycles** và các hoạt động global khi cần |
| Việc phải theo dõi | Reachability trong heap, cập nhật reference | Thêm **old-to-young references**, remembered sets, aging/promotion |
| Chi phí phụ | Các loại barrier/concurrent work của Shenandoah | Thêm metadata/ghi nhận reference giữa thế hệ, có thể tăng CPU/barrier work ở vài workload |
| Mặc định trên JDK 27 sau khi bật Shenandoah | **`satb`** | Phải đặt `-XX:ShenandoahGCMode=generational` |

**Generational không bảo đảm nhanh hơn mọi workload.** Nếu đa số object sống rất lâu, allocation rate thấp hoặc barrier overhead cao, lợi ích có thể nhỏ hoặc âm. Với workload có nhiều đối tượng ngắn hạn, cải thiện thường đáng xem xét, nhưng chỉ đo trên đúng JDK và ứng dụng mới quyết định được.

## 3. Cơ chế nền: concurrent marking, evacuation và pause

Shenandoah là *concurrent compacting garbage collector*: nhiều công việc đánh dấu đối tượng sống và di chuyển/điều chỉnh reference được thực hiện đồng thời với Java threads. Điều đó **không đồng nghĩa hoàn toàn không có STW**.

### 3.1. Một vòng GC mô hình hóa

```text
Java application threads (mutators):  =======================================>

GC work:         | brief STW |---concurrent mark---| STW |--concurrent evac--|
                 |           |                     |     |                  |
                 +-----------+---------------------+-----+------------------+
                           (mô hình giản lược, không phải timeline cố định)
```

Các phiên bản GC có thêm bước chuẩn bị, chọn collection set, update references và hoàn tất. Tên/ranh giới chính xác của các pha **phụ thuộc JDK**. Những gì cần nhớ:

- **STW phases vẫn tồn tại**, nhưng Shenandoah cố giữ chúng nhỏ.
- Nhiều phần việc được chạy **cạnh tranh CPU với ứng dụng**; CPU tổng có thể cao hơn một collector khác ở một số tải.
- **Evacuation** di chuyển live objects ra khỏi các regions được chọn để thu hồi/compact bộ nhớ.
- **Read/write barriers** đảm bảo Java threads và GC cùng quan sát object/reference hợp lệ khi chúng chạy đồng thời.
- Nếu GC không duy trì được đủ khoảng trống trước tốc độ cấp phát, nó có thể rơi vào **degenerated GC** hoặc **full GC** với pause dài hơn.

Vì vậy không nên viết “Shenandoah không bao giờ dừng ứng dụng” hoặc “pause luôn dưới 1 ms”. Đây không phải hợp đồng SLA. Những con số pause cần dựa trên **GC logs của workload cụ thể**.

### 3.2. SATB và generational không phải hai loại JVM khác nhau

SATB là viết tắt của **Snapshot-at-the-Beginning**, một kỹ thuật đánh dấu concurrent dựa vào duy trì snapshot logic. Trên JDK 27, `ShenandoahGCMode=satb` đại diện chế độ **single-generation**. Chế độ `generational` **cũng sử dụng SATB/concurrent GC**, nhưng bổ sung cách tổ chức và quản lý young/old.

Nói cách khác, **`satb` trong tên flag không có nghĩa generational không dùng SATB**. Sự khác biệt chính ở đây là **có hay không có bộ máy thu gom phân thế hệ**.

## 4. Remembered set: vì sao young GC phải quan tâm reference từ old?

Giả sử có một object sống lâu `CustomerCache` thuộc **old generation**, trong đó trường `latest` trỏ đến một object `RequestSummary` vừa được tạo trong **young generation**.

```java
final class CustomerCache {
    // Object tồn tại lâu có thể cập nhật reference đến object mới.
    private volatile RequestSummary latest;

    void update(RequestSummary summary) {
        latest = summary;
    }
}

record RequestSummary(long accountId, long timestamp) { }
```

Đoạn Java trên chỉ minh họa **reference graph**. Code không biết chính xác object nào đã thuộc young hay old; chuyện đó do HotSpot quyết định.

Nếu young GC chỉ đánh dấu từ thread roots và bỏ qua **old → young** edge, nó có thể thu hồi nhầm `RequestSummary` dù cache còn trỏ tới. Giải pháp là **remembered set**: theo dõi những vùng old có thể chứa reference vào young.

```mermaid
flowchart TB
    subgraph Old["Old generation"]
        O["CustomerCache / Holder"]
        R["Old region khác"]
    end
    subgraph Young["Young generation"]
        Y["RequestSummary mới"]
        G["Các object tạm khác"]
    end
    O -->|"old → young reference"| Y
    O -.->|"write barrier đánh dấu vùng/card"| M["Remembered set / card table"]
    M -.->|"young GC quét nguồn reference"| Y
    G -->|"không còn reachable"| F["Thu hồi"]
```

Quan trọng:

1. Khi Java code ghi một reference mới từ old sang young, **write barrier** hỗ trợ ghi nhận quan hệ này; chương trình không phải gọi một API đặc biệt.
2. **Card table / remembered set** tránh việc young GC phải quét mọi object già ở mỗi chu kỳ.
3. **Remembered set không phải memory leak**, nhưng có chi phí cập nhật và quét; workload cập nhật old-to-young liên tục có thể tăng chi phí barrier.
4. Garbage collector phải duy trì tính đúng khi reference thay đổi song song với collection. Vì vậy thuật toán có những pha/metadata đồng bộ phức tạp hơn single-generation.
5. **Card table không ghi một entry cho mỗi reference** theo nghĩa một danh sách Java reference chính xác: đó là cấu trúc tracking theo vùng bộ nhớ/đơn vị card được runtime quản lý.

### 4.1. Young collection, promotion và old collection

Một vòng đời khả dĩ:

```text
new byte[4096]              -> cấp phát ở young
    |
    +-- Không còn reachable -> young GC thu hồi
    |
    +-- Vẫn reachable qua app/caches -> sống sót
                      |
                      +-- Tiếp tục sống / điều kiện promotion
                                          |
                                          v
                                       old generation
                                          |
                                          +-- Được dùng tiếp -> vẫn live
                                          +-- Hết reference -> old/global GC thu hồi
```

GC có thể điều chỉnh kích cỡ young/old để phản ứng với đặc điểm của tải. Đây là **ergonomics**, không phải tỷ lệ chia cố định do Java Language Specification quy định.

Không nên suy rằng “khi young đầy thì tất cả object young được copy vào old”. Đối tượng không còn reachable được thu hồi; chỉ những live objects đáp ứng tiêu chí phù hợp mới được giữ/promote.

## 5. Cách bật đúng trên từng JDK

### 5.1. Java 24: JEP 404 là experimental

Với một **OpenJDK/HotSpot build có hỗ trợ Shenandoah**, dùng:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*=info \
     -jar app.jar
```

Dấu nối dòng `\` dành cho shell Linux/macOS. Trong PowerShell/CMD, dùng một dòng:

```text
java -XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xlog:gc*=info -jar app.jar
```

**JEP 404 là một tính năng của JVM experimental**; phải mở khóa experimental flags trước khi truyền `ShenandoahGCMode=generational`. Nếu thiếu `-XX:+UnlockExperimentalVMOptions`, JVM JDK 24 có thể từ chối option với thông báo cần mở khóa experimental.

- `-XX:+UseShenandoahGC` chọn Shenandoah làm collector.
- `-XX:ShenandoahGCMode=generational` yêu cầu **generational mode**.
- `-Xlog:gc*=info` ghi chẩn đoán GC bằng **Unified Logging**.
- **Không cần `--enable-preview`**, vì đây không phải tính năng Java source-level preview.
- Đây là cú pháp **riêng JDK 24 experimental** để đọc/đánh giá JEP 404; **không phải** lời khuyên phải giữ mãi khi nâng JDK.

### 5.2. Java 25 LTS, 26 và 27: JEP 521 đã chuyển thành product

Từ JDK 25, lựa chọn generational trở thành **product feature**, nên cú pháp đơn giản hơn:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*=info \
     -jar app.jar
```

Nếu muốn so sánh với Shenandoah **một thế hệ** trên cùng JDK:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xlog:gc*=info \
     -jar app.jar
```

Đến **JDK 27**, chỉ truyền `-XX:+UseShenandoahGC` thì **chưa chứng minh generational mode được chọn**; `ShenandoahGCMode` mặc định vẫn là `satb`. Hãy đặt mode tường minh và kiểm tra flags/log.

**JEP 535** đặt mục tiêu chuyển default của Shenandoah sang generational trong **JDK 28**, tức **bản sau JDK 27** tại thời điểm viết. Không đưa hướng dẫn của JDK 28 vào JDK 25/27 hiện hành.

### 5.3. Không nhầm “Shenandoah mặc định” với “GC mặc định của JDK”

`-XX:+UseShenandoahGC` **chọn một collector cụ thể**. Nếu không chỉ định GC, nhiều cấu hình HotSpot server hiện đại chọn **G1** theo mặc định. Dù trong tương lai Shenandoah có chuyển default mode sang generational, điều đó **không có nghĩa mọi ứng dụng Java sẽ mặc định chạy Shenandoah**.

Để xác minh collector thực sự đang chạy:

```bash
java -Xlog:gc=info -version
```

Lệnh này dùng collector **mặc định của chính JVM đang chạy**. Muốn kiểm chứng Shenandoah, chạy với flags lựa chọn collector thích hợp.

### 5.4. Chú ý nhà cung cấp JDK

Không phải bản phân phối Java runtime/custom image nào cũng được build với Shenandoah. Có bản thiếu collector, không hỗ trợ một mode hoặc không đưa vào một nền tảng cụ thể. Khi đó JVM có thể báo lỗi kiểu **“Shenandoah GC is not supported”**, **“Unrecognized VM option”** hoặc không khởi động.

**Đừng cố sửa bằng `--add-modules` hoặc dependency Maven.** Shenandoah nằm trong **bản dựng HotSpot GC**, không phải module Java SE độc lập hay JAR có thể tải vào classpath.

Kiểm tra:

```bash
java -version
java -XX:+PrintFlagsFinal -version
```

Trên JVM thực tế, xem `UseShenandoahGC` và `ShenandoahGCMode` có tồn tại và nhận giá trị nào; thử chạy `-Xlog:gc*=info`. Luôn thử **đúng vendor/build, kiến trúc, hệ điều hành và container image** sẽ dùng trong production.

## 6. Ví dụ Java độc lập tạo nhiều object ngắn hạn và giữ một phần lâu

Đây là chương trình **không phụ thuộc API nội bộ của Shenandoah**. Nó chạy được trên JDK 24+ dù collector được chọn là G1, Shenandoah một thế hệ hay generational. Mục tiêu chỉ là tạo tải cấp phát **có thể lặp lại**, không phải một benchmark chuẩn.

Lưu file **`AllocationLifecycleDemo.java`** trong môi trường thực hành:

```java
public final class AllocationLifecycleDemo {
    // Một object sống tương đối lâu có thể trỏ đến object được tạo gần đây.
    static final class Holder {
        byte[] value;

        Holder(byte[] initial) {
            this.value = initial;
        }
    }

    // Đảm bảo kết quả và một batch cuối còn observable qua static fields.
    private static volatile long checksum;
    private static volatile Object lastBatch;

    public static void main(String[] args) {
        int rounds = args.length > 0 ? Integer.parseInt(args[0]) : 72;
        if (rounds < 1 || rounds > 1000) {
            throw new IllegalArgumentException("rounds must be 1..1000");
        }

        // Các Holder được giữ tham chiếu trong suốt vòng lặp.
        // Khi chạy đủ lâu, một số có thể trở thành old objects.
        Holder[] holders = new Holder[4096];
        for (int i = 0; i < holders.length; i++) {
            holders[i] = new Holder(new byte[512]);
        }

        long sum = 0;
        for (int round = 0; round < rounds; round++) {
            // 2048 * 4096 byte ~ 8 MiB payload/round.
            byte[][] batch = new byte[2048][];

            for (int i = 0; i < batch.length; i++) {
                byte[] data = new byte[4096];
                data[0] = (byte) (round + i);
                batch[i] = data;
            }

            for (int i = 0; i < batch.length; i++) {
                sum += batch[i][0];

                // Các Holder sống lâu cập nhật reference đến batch mới.
                // Trên generational GC, một số writes trở thành old -> young.
                if ((i & 511) == 0) {
                    holders[(round * 4 + (i >>> 9)) % holders.length]
                            .value = batch[i];
                }
            }

            lastBatch = batch;
        }

        checksum = sum;
        System.out.println("rounds=" + rounds);
        System.out.println("holders=" + holders.length);
        System.out.println("checksum=" + checksum);
        System.out.println("lastBatchLength="
                + ((byte[][]) lastBatch).length);
    }
}
```

Biên dịch cùng JDK sẽ chạy thử:

```bash
javac --release 24 AllocationLifecycleDemo.java
```

Cách chạy bằng **JDK 25–27** đã tích hợp product generational mode:

```bash
java -Xms256m -Xmx256m \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*=info \
     AllocationLifecycleDemo 72
```

Cùng workload trên **JDK 24**, thêm đúng một cờ unlock experimental:

```bash
java -Xms256m -Xmx256m \
     -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*=info \
     AllocationLifecycleDemo 72
```

### 6.1. Giải thích workload và giới hạn

- Mỗi `batch` chứa nhiều mảng mới; phần lớn không còn reachable sau khi sang batch kế tiếp.
- `holders` và một số `Holder.value` duy trì đường tham chiếu dài hơn, tạo cơ hội để GC quan sát **objects sống lâu**.
- `Holder.value = batch[i]` mô phỏng các cập nhật **old → young** trong trường hợp holder đã được promote. **Không thể xác định chắc object nào old/young chỉ từ Java code**.
- `lastBatch` và `checksum` giúp tránh trường hợp JIT coi mọi tính toán là vô nghĩa và giữ batch cuối observable.
- Kích thước mảng, số vòng lặp và `-Xmx256m` chỉ để tạo áp lực tương đối dễ quan sát; kết quả phụ thuộc JDK/CPU/GC. Với máy ít tài nguyên, giảm `rounds`, `-Xmx` hoặc số phần tử trong ví dụ.
- **Không gọi `System.gc()` để “buộc young GC”** rồi kết luận số pha như dự đoán. Explicit GC có semantics khác và dễ làm sai phép thử.
- Chương trình chỉ in checksum và thống kê. **Không có output cố định cho số lần young/old GC, promotion hoặc pause**; những con số này do runtime lựa chọn.

Không dùng mã này để chạy trên production đang chịu tải; các allocation có chủ đích để đánh giá collector.

### 6.2. Một cấu hình GC không quyết định hành vi nghiệp vụ

Kết quả `checksum` và `lastBatchLength` phải **giống nhau** giữa các collector trên cùng một binary/input. Nếu chúng khác, đó là lỗi chương trình, sự khác biệt cấu hình được thiết kế hoặc bất thường cần điều tra, không phải tính năng “generational tự cho phép kết quả khác”.

## 7. Xác nhận collector và mode bằng flags + GC logs

Việc JVM **chạy thành công** không đủ để chứng minh đã vào **generational Shenandoah**. Có ít nhất ba khả năng:

1. Chạy Shenandoah **single-generation** vì chỉ thêm `UseShenandoahGC`.
2. Chạy Generational Shenandoah đúng như yêu cầu.
3. Chạy **một collector khác** vì dùng sai script/JDK/config hoặc JVM từ chối startup (một số trường hợp không có collector được hỗ trợ).

### 7.1. Xác minh mode trên JDK 25–27

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -XX:+PrintFlagsFinal \
     -version
```

Tìm trong output những dòng về **`UseShenandoahGC`** và **`ShenandoahGCMode`**. Với generational đang được chọn, cờ mode phải có giá trị `generational`, chứ không phải `satb`. Kết quả có thể cho biết nguồn giá trị từ command line.

Trên **JDK 24**, bổ sung `-XX:+UnlockExperimentalVMOptions` ngay trước các cờ experimental.

### 7.2. Log có thể đọc và giữ lại

Đối với quy trình thực hành, bật Unified Logging:

```bash
java -Xms256m -Xmx256m \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*,gc+heap=debug,gc+ergo=debug:file=shenandoah-gen.log:time,uptime,level,tags \
     AllocationLifecycleDemo 72
```

Ví dụ này dành cho **JDK 25+**. Nó ghi GC log ra file `shenandoah-gen.log`. **Các dòng sự kiện cụ thể khác nhau giữa JDK builds**; hãy tìm thông tin collector, chế độ generational, young/old activity, concurrent marking/evacuation, pauses và các dấu hiệu degenerated/full GC.

Có thể ghi log ra console để kiểm tra nhanh:

```bash
java -Xms256m -Xmx256m \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*=info \
     AllocationLifecycleDemo 72
```

Trên Windows PowerShell, viết toàn bộ lệnh thành **một dòng** hoặc dùng ký hiệu nối dòng đúng cú pháp của PowerShell; dấu `\` trong các lệnh shell Linux/macOS không phải ký hiệu tiếp dòng của PowerShell.

### 7.3. Nhận biết sự cố, không chỉ đếm pauses

| Dấu hiệu log | Cách diễn giải đúng |
| --- | --- |
| GC init ghi **Shenandoah** và mode là `generational` | JVM đã chọn đúng collector/mode theo cấu hình. |
| GC init ghi Shenandoah nhưng `ShenandoahGCMode=satb` | Đang dùng Shenandoah **single-generation**. |
| Các sự kiện **young generation** | Xác nhận workload đã kích hoạt thu gom trẻ; số lượng phụ thuộc heap và allocation rate. |
| Hoạt động **old/global** | Old generation cũng cần được thu gom hoặc toàn heap có thể cần xử lý. |
| **Concurrent mark / evacuation** | Công việc GC xảy ra khi ứng dụng còn chạy; không phải toàn bộ là STW. |
| **Degenerated / Full GC** | Có dấu hiệu pressure hoặc không giữ được đủ headroom trong chu kỳ concurrent; xem pauses/causes chi tiết. |
| Không thấy GC event trong demo | Có thể tải quá nhẹ hoặc JVM chưa cần collection; không suy ra “collector tắt”. |
| p99 cao nhưng GC pause nhỏ | Có thể do CPU saturation, locks, I/O, scheduling hoặc GC concurrent work; cần profiling sâu hơn. |

**Không parse log bằng chuỗi cố định như `[GC(123)] young 2.35 ms`** nếu không gắn với JDK build cụ thể. Unified Logging format và tên event thay đổi theo phiên bản. Lưu file cùng metadata **java -version**, flags và workload khi phân tích.

### 7.4. Dùng `jcmd` để xem runtime thực

Với một JVM ứng dụng đang chạy, `jcmd` có thể xem VM flags và command line:

```bash
jcmd <PID> VM.flags
jcmd <PID> VM.command_line
```

Thay `<PID>` bằng process ID. Khi dùng container/Kubernetes, công cụ attach và PID namespaces có thể bị giới hạn. **Đọc `java -version` trong máy phát triển không thay được việc xác minh JVM production**.

## 8. Phân biệt Shenandoah generational với G1 và ZGC

Không nên chọn collector chỉ vì một tên gọi có chữ **generational**.

| Collector | Đặc điểm chung | Khi nào đáng thử |
| --- | --- | --- |
| **G1** | Collector generational/region-based, mặc định trên nhiều HotSpot server; có các pha STW và cơ chế tuning pause target. | Baseline hợp lý cho phần lớn dịch vụ nếu chưa có bằng chứng cần collector khác. |
| **Shenandoah `satb`** | Low-pause concurrent collection một thế hệ. | Đối chứng khi đang dùng Shenandoah lâu năm và muốn đánh giá giá trị của generational. |
| **Generational Shenandoah** | Low-pause concurrent + young/old nhằm giảm công việc trên object già và xử lý allocation-heavy workloads. | Dịch vụ cần latency tốt dưới allocation spikes và chấp nhận CPU/concurrent barrier overhead được đo. |
| **ZGC trên JDK 24+** | Low-latency collector; **generational ZGC** là implementation được duy trì trên JDK 24+ sau khi loại bỏ non-generational ZGC (JEP 490). | So sánh khi ưu tiên pause rất ngắn và JVM vendor có ZGC. |

**Không đưa một xếp hạng “Shenandoah nhanh hơn G1/ZGC” mang tính phổ quát.** Thông lượng, mức tiêu thụ CPU, p95/p99 latency, resident memory và GC pause đều phụ thuộc workload, CPU, heap, container limits và bản JDK.

### 8.1. Đừng nhầm Generational Shenandoah với Generational ZGC

Hai collector là các implementation **khác nhau**, có flags riêng:

- Generational Shenandoah: `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational`.
- ZGC trên JDK 24+: `-XX:+UseZGC` (không dùng cờ lịch sử `-XX:+ZGenerational` để cấu hình Shenandoah).

Với JDK 24, **non-generational ZGC đã bị loại bỏ** theo JEP 490. Những tài liệu cũ về `-XX:-ZGenerational` không nên dùng làm cách so sánh GC trên JDK mới.

## 9. Benchmark có ý nghĩa: tối ưu latency, throughput và headroom

Một collector cần được chọn theo **mục tiêu sản phẩm**, không chỉ theo tần suất xuất hiện cụm “Concurrent GC” trong log.

### 9.1. Xác định thước đo trước khi so sánh

| Metric | Cách đo và lý do |
| --- | --- |
| **Throughput** | Request/s, message/s hoặc operations/s trong một khoảng tải đại diện. |
| **p50 / p95 / p99 / p99.9 latency** | Đánh giá cả tail latency; ghi cả errors/timeouts và phối hợp tải gửi. |
| **GC pause distribution** | Tổng thời gian STW, max pause, các sự kiện degenerated/full GC. |
| **Allocation rate** | MB/s hoặc bytes/operation, một trong những yếu tố quyết định áp lực young GC. |
| **Live set / heap occupancy** | Dung lượng reachable sau GC, khả năng còn headroom khi tải tăng đột ngột. |
| **RSS / memory committed** | Chi phí RAM ở container/host; không đồng nhất với `-Xmx` hoặc chỉ số live heap. |
| **CPU utilization** | Mutator CPU vs GC concurrent CPU; tránh tối ưu pause mà làm CPU bão hòa. |
| **GC cycles** | Số lần young, old/global, degenerated/full và nguyên nhân được log. |
| **CPU throttling / cgroup memory pressure** | Ngăn kết luận sai rằng tail latency do GC khi thực tế container bị giới hạn tài nguyên. |

### 9.2. Thử ba cấu hình trên cùng JDK

Giả sử ứng dụng được đóng gói trong `app.jar` và dùng **JDK 25+** có Shenandoah:

**A — G1 baseline:**

```bash
java -Xms1g -Xmx1g \
     -XX:+UseG1GC \
     -Xlog:gc*:file=g1.log:time,uptime,level,tags \
     -jar app.jar
```

**B — Shenandoah một thế hệ:**

```bash
java -Xms1g -Xmx1g \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xlog:gc*:file=shen-satb.log:time,uptime,level,tags \
     -jar app.jar
```

**C — Generational Shenandoah:**

```bash
java -Xms1g -Xmx1g \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*:file=shen-gen.log:time,uptime,level,tags \
     -jar app.jar
```

**Các lệnh này minh họa shell Linux/macOS**. `1g` chỉ là một giả định cho phép so sánh; không phải kích thước heap được khuyến nghị chung. Nếu ứng dụng cần nhiều hơn để chạy an toàn, chọn một `-Xmx` phù hợp cgroup và điều kiện production.

Thực hiện:

1. Cố định **cùng JDK build, vendor, kiến trúc CPU, JAR, workload và input**.
2. Cố định **`-Xms`, `-Xmx`** và giới hạn cgroup/CPU cho lượt so sánh ban đầu.
3. **Warm up** đủ để ứng dụng đạt trạng thái ổn định và JIT tương đối tương đương.
4. Chạy các mức tải **ổn định**, **tăng đột ngột** và **tải lâu**; ghi cả throughput, errors và tail latency.
5. Xen kẽ thứ tự các lần thử để giảm ảnh hưởng CPU nhiệt độ, page cache, dịch vụ phụ thuộc và noisy neighbors.
6. Thu GC logs, JFR/CPU profile và container metrics; **không chỉ lấy `System.gc()` hay số lần GC** làm kết luận.
7. Đặt ngưỡng chấp nhận về p99, throughput, CPU và RAM; không tự mặc định mode có nhiều chu kỳ young hơn là “tốt hơn”.

### 9.3. Giải thích những kết quả có vẻ mâu thuẫn

- **GC pause ngắn nhưng request p99 dài:** request có thể đợi I/O, DB, lock hoặc CPU; concurrent GC có thể dùng CPU cùng lúc với tác vụ.
- **Generational có nhiều chu kỳ GC nhưng throughput cao hơn:** young collection có thể rẻ hơn mỗi chu kỳ và tránh lặp lại việc quét old; số chu kỳ không tự nói lên hiệu suất.
- **Generational dùng CPU hơn nhưng RAM thấp hơn:** có thể là tradeoff hợp lý nếu CPU còn headroom; cũng có thể không phù hợp SLA chi phí.
- **Một bài demo allocation cho kết quả rất khác production:** object lifetime, thread count, cache behavior và allocation profile không giống nhau.
- **G1 thắng ở một workload:** hoàn toàn có thể; G1 được tối ưu cho nhiều tình huống và không phải sai cấu hình.
- **Shenandoah bị degenerated/full GC:** low pause time chỉ là **mục tiêu trong điều kiện tài nguyên và tải phù hợp**, không phải bảo đảm khi heap gần cạn.

## 10. Tuning thận trọng: headroom, adaptive heuristics và tài nguyên

### 10.1. Bắt đầu với ergonomics mặc định

Trên **JDK 27**, tài liệu `java` liệt kê `ShenandoahGCHeuristics=adaptive` là **lựa chọn được hỗ trợ** khi `ShenandoahGCMode=generational`. Vì vậy:

- **Đừng sao chép `-XX:ShenandoahGCHeuristics=static`/`compact` từ guide cho Shenandoah single-generation** rồi áp dụng cho generational mode.
- Đừng áp đặt các cờ tuning young/old cũ như `-Xmn`, `NewRatio`, `InitialTenuringThreshold` khi chưa xác minh hợp đồng của JDK đích và dữ liệu thực tế.
- Dùng **cấu hình ít flags nhất** để hệ thống dễ nâng JDK hơn; từng cờ chỉ nên thêm khi có vấn đề được đo và phép kiểm chứng tương ứng.
- Không lấy kết quả trên JDK 24 experimental làm baseline để chọn một loạt flags “bắt buộc” cho JDK 27.

### 10.2. Dành headroom cho concurrent work

Shenandoah cần đủ chỗ trong heap để **tiếp tục cấp phát** trong khi GC đánh dấu/di chuyển object. Nếu allocation rate tăng đột ngột và heap quá chật, collector có thể thiếu không gian cho evacuation, dẫn đến **degenerated/full GC**.

Thực hành:

1. Theo dõi **used heap, allocation rate và live set** ở tải bình thường lẫn tải đột biến.
2. Cân nhắc **`-Xmx` và container memory limit** với khoảng trống cho JVM native memory, threads/stacks, JIT code, metadata, direct buffers và các memory consumers khác.
3. Tránh kết luận “heap càng nhỏ thì GC càng nhanh”. Giảm `-Xmx` quá mức có thể làm tăng áp lực và số chu kỳ GC.
4. Theo dõi các bản GC log khi có **to-space exhaustion**, allocation failure, degenerated/full GC và pause dài.
5. Chỉ điều chỉnh các knobs đặc biệt sau khi đối chiếu JDK manpage, tài liệu Shenandoah và đo kết quả theo workload.

**GC không chữa được memory leak.** Nếu số object còn reachable tăng mãi vì cache không có eviction hoặc reference toàn cục bị giữ nhầm, generational mode không thể tự thu hồi chúng. Hãy phân tích heap dump/retained size trong môi trường có kiểm soát.

## 11. Triển khai production và kiểm thử nâng cấp JDK

Một hệ thống chuyển từ JDK 24 lên **JDK 25 LTS** hoặc từ 25 lên **JDK 27** nên xem GC như một cấu hình hạ tầng quan trọng, không chỉ một flag nhỏ.

### 11.1. Quy trình thay đổi an toàn

1. **Xác nhận vendor/JDK support:** chọn bản dựng HotSpot có Shenandoah và hỗ trợ generational mode trên OS/architecture mục tiêu. Các bản dựng Oracle, OpenJDK community, Red Hat, Temurin, Corretto, container runtimes có thể khác chính sách build/support.
2. **Ghi baseline:** phiên bản JVM, flags, GC mode, `-Xmx`, `-Xms`, cgroup limits, throughput/p99, GC logs và lỗi xảy ra trước thay đổi.
3. **Thay flags theo JDK:** JDK 24 cần `UnlockExperimentalVMOptions`; JDK 25–27 không cần cờ này cho generational Shenandoah. Không giả định mode generational mặc định chỉ vì JDK mới.
4. **Chạy integration tests:** kiểm chứng luồng nghiệp vụ, serialization, concurrent structures, virtual threads, JNI/foreign calls, latency/error budgets và shutdown.
5. **Chạy load test A/B:** G1, Shenandoah `satb` và generational trên cùng JDK, cùng workload; xác minh đúng mode trong log.
6. **Canary rollout:** chỉ mở rộng tỉ lệ triển khai khi p99, throughput, RSS, CPU và lỗi GC ở mức chấp nhận.
7. **Quan sát sau triển khai:** theo dõi degenerated/full GC, allocation failures, restarts, cgroup OOM và các metric downstream.
8. **Rollback tường minh:** chuyển về collector/mode đã đo là an toàn nếu gặp regression; giữ log đủ để phân tích nguyên nhân.
9. **Nâng JDK có kiểm soát:** cùng một flag có thể có implementation khác giữa các JDK; không dùng hiệu năng JDK 24 experimental để cam kết JDK 27.
10. **Chuẩn bị JDK 28:** JEP 535 dự kiến đảo mặc định của Shenandoah; khi bản đó được phát hành, kiểm tra lại default mới. Với JDK 27 và thấp hơn, vẫn ghi `generational` tường minh nếu đó là yêu cầu.

### 11.2. GC log trong container và CI

Nếu ứng dụng chạy trong Kubernetes:

- Giới hạn **`resources.requests/limits`** của CPU/memory phải phù hợp với tốc độ cấp phát và việc concurrent GC cần CPU.
- Giữ GC logs trên stdout/stderr có luồng thu thập hoặc ghi file có vòng quay/rotation hợp lệ, tránh làm đầy filesystem.
- Với containerized JVM, `-Xmx` là **heap upper bound**, không phải memory limit của toàn tiến trình. Heap + native memory + direct buffers + metaspace + thread stacks có thể khiến RSS vượt cgroup limit.
- Tránh chạy thử nghiệm GC trực tiếp trên pod production có dữ liệu nhạy cảm hoặc nguy cơ tốn nhiều RAM.
- Luôn có lệnh xác minh `java -version` và ``-Xlog:gc`` trong image thực tế; tên tag và log content có thể khác giữa các JDK.

**Không pool virtual threads để giảm GC**; nếu workload tạo quá nhiều object, tối ưu allocation profile, object retention, buffer reuse có kiểm soát và giới hạn tài nguyên ngoại vi. Virtual threads bản thân là mô hình điều phối, không thay thế việc thiết kế memory.

## 12. Những sai lầm và triệu chứng thường gặp

| Triệu chứng / nhận định sai | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| “JEP 404 vẫn experimental trên JDK 27.” | Nhầm trạng thái JDK 24 với JDK mới. | **JEP 521 đã nâng lên product từ JDK 25**; không cần unlock experimental. |
| “Bật Shenandoah là mặc định generational trên JDK 27.” | `ShenandoahGCMode` vẫn mặc định `satb`. | Truyền `-XX:ShenandoahGCMode=generational` và xác minh. |
| “Shenandoah là collector mặc định của Java.” | Nhầm collector được chọn với mode bên trong collector. | Kiểm tra `-Xlog:gc=info`, đặt `UseShenandoahGC` tường minh. |
| JVM báo không biết `ShenandoahGCMode` hoặc Shenandoah không supported. | JDK build/OS/GC support khác nhau. | Kiểm tra vendor, `java -version`, `PrintFlagsFinal`, distribution có Shenandoah. |
| JDK 24 báo “experimental option ... must be enabled”. | Thiếu `UnlockExperimentalVMOptions`. | Bật cờ trước mode generational khi dùng JDK 24. |
| Dùng `--enable-preview` mà GC vẫn không đổi. | `--enable-preview` là tùy chọn Java preview API/language, không dùng cho GC. | Sử dụng flags HotSpot như mục 5. |
| Dùng `ShenandoahGCHeuristics=static` với generational mode bị từ chối. | Trên JDK 27 generational mode chỉ hỗ trợ `adaptive`. | Để default `adaptive`, không chép heuristics single-gen. |
| GC log chỉ thấy các hoạt động SATB hoặc không thấy young/old. | Có thể chưa bật generational hoặc workload chưa kích hoạt chu kỳ đó. | Kiểm tra mode bằng `PrintFlagsFinal`, tăng workload trong môi trường thử. |
| Có **degenerated/full GC**, pause lớn. | Heap không đủ headroom, cấp phát quá nhanh hoặc live set quá lớn. | Đọc GC log, xem allocation/live set, chỉnh heap/tải trước khi tuning cờ hiếm. |
| CPU cao hơn sau khi bật generational. | Concurrent tracing/barriers/remembered set overhead hoặc CPU contention. | So sánh throughput/tail latency cùng CPU budget; profile GC vs mutator work. |
| RSS không giảm dù heap GC tốt hơn. | Committed heap, native buffers, metaspace/cgroups làm RSS khác used heap. | Đo riêng RSS, heap live bytes và native memory. |
| p99 tệ dù GC pause rất ngắn. | Độ trễ có thể do DB, network, scheduler, OS throttling hoặc công việc GC concurrent. | Kết hợp tracing request, CPU/JFR và GC logs. |
| Memory leak vẫn xảy ra. | Root/reference vẫn giữ object reachable. | Heap dump, path-to-GC-roots, sửa vòng đời cache/references. |
| Chuyển sang JDK 28 rồi default khác JDK 27. | JEP 535 nhắm đổi default trong bản tương lai. | Ghi rõ collector/mode mong muốn, xác minh trên JDK mới trước rollout. |

## 13. Bài tập tự kiểm tra và hướng đo thực tế

1. Mô tả tại sao **weak generational hypothesis** cho phép young GC không phải quét toàn bộ old generation trong mỗi chu kỳ.
2. Vẽ `old Holder → young RequestSummary` và giải thích write barrier/remembered set giữ cho object trẻ reachable không bị thu hồi.
3. Chạy `AllocationLifecycleDemo` trên **JDK 24** với cờ experimental, rồi trên **JDK 25+** không có cờ unlock. Ghi lại output JVM startup và giá trị mode.
4. Trên **JDK 27**, thử riêng `-XX:+UseShenandoahGC` và thêm `-XX:ShenandoahGCMode=generational`. Tìm khác biệt `satb` vs `generational` trong `PrintFlagsFinal`.
5. Bật `-Xlog:gc*` và ghi nhận những pha concurrent, young/old, pauses, degenerated/full (nếu có), không suy đoán một số lần GC cố định.
6. Thực hiện A/B test **G1, Shenandoah SATB, Generational Shenandoah** với cùng JDK, `-Xms`/`-Xmx`, workload; báo cả throughput, p95/p99, CPU, RSS, GC pauses.
7. Đổi số lượng `rounds` từ 8 lên 72 và 144. Giải thích tại sao tốc độ cấp phát có thể thay đổi lịch GC nhưng checksum nghiệp vụ vẫn phải đúng.
8. Tạo một lớp giữ nhiều reference lâu dài rồi liên tục cập nhật sang object mới; quan sát allocation/GC pressure. Không kết luận bằng việc thấy một dòng “Young GC” trong log.
9. Thử `-XX:ShenandoahGCHeuristics=static` với generational JDK 27 trong **môi trường thử nghiệm**; giải thích vì sao không khuyến nghị mode này khi tài liệu chỉ hỗ trợ `adaptive`.
10. Thiết kế checklist canary để nâng service từ JDK 24 sang JDK 25 LTS: flags nào bỏ, logs nào giữ, metrics nào so sánh, rollback ra sao.
11. Xác định ít nhất ba tình huống p99 cao **không liên quan trực tiếp tới STW GC** rồi nêu công cụ quan sát tương ứng.
12. Xem kế hoạch JEP 535 cho JDK 28, giải thích vì sao không thể áp dụng kết luận “generational là default” cho JDK 27 tại ngày viết bài.

## 14. Nguồn chính thức và ghi nhớ

- [OpenJDK JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): nguồn thiết kế **JDK 24**, mục tiêu low pause và generational GC.
- [OpenJDK JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): **JDK 25** chuyển chế độ generational từ experimental sang product.
- [OpenJDK JEP 535 — Shenandoah GC: Generational Mode by Default](https://openjdk.org/jeps/535): mục tiêu **JDK 28** trong tương lai; không phải trạng thái mặc định của JDK 27.
- [Oracle JDK 24 — `java` command: advanced GC options](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): cách chạy collector và chẩn đoán JVM trên JDK 24.
- [Oracle JDK 25 — `java` command: Shenandoah GC options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): tùy chọn runtime sau khi generational mode trở thành product.
- [Oracle JDK 27 — `java` command: `ShenandoahGCMode`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): mặc định `satb`, chế độ `generational`, giới hạn `adaptive` heuristics.
- [Inside Java — Performance Improvements in JDK 25](https://inside.java/2025/10/20/jdk-25-performance-improvements/): xác nhận JEP 521 product.
- [Red Hat Build of OpenJDK 25 — Generational Shenandoah](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features): ví dụ flags product ở JDK 25 và đối chiếu experimental JDK 24.
- [OpenJDK Shenandoah GC Wiki](https://wiki.openjdk.org/display/shenandoah/Main): kiến trúc Shenandoah, diagnostics và lưu ý tùy phiên bản; kiểm tra ngày cập nhật vì một số trang nói về single-generation legacy.
- [Oracle JDK 27 — `jcmd`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): xác minh flags/command line trong tiến trình thực.
- [OpenJDK JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490): tránh nhầm flags ZGC cũ khi so sánh collector trong Java 24+.

**Ghi nhớ:** **JEP 404** đưa **Generational Shenandoah** vào **JDK 24 dưới dạng experimental**, tận dụng young/old generations để tăng hiệu quả trên workload có nhiều object chết sớm mà vẫn hướng đến **low-pause concurrent GC**. **JEP 521** biến chế độ này thành **product feature từ JDK 25**, vì vậy trên JDK 25–27 không cần `UnlockExperimentalVMOptions`. Nhưng đến **JDK 27, Shenandoah vẫn mặc định `ShenandoahGCMode=satb`**, nên muốn generational phải chọn `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` một cách tường minh. **JEP 535** định thay default trong **JDK 28**, chưa phải mặc định hiện hành. Chọn GC dựa trên **GC logs, p95/p99, throughput, CPU, RSS, headroom và thử nghiệm A/B**, không dựa vào tên tính năng hay cam kết rằng concurrent GC sẽ không bao giờ có pause dài.
