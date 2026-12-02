# JEP 490: Loại bỏ chế độ non-generational của ZGC từ Java 24

## 1. Mục tiêu bài học và giá trị hiện hành

**ZGC (Z Garbage Collector)** là garbage collector của HotSpot tập trung vào **độ trễ thấp**: phần lớn công việc thu gom diễn ra **đồng thời với các thread của ứng dụng** (*mutators*), hạn chế các khoảng dừng *stop-the-world* (STW) kéo dài. Ban đầu ZGC quản lý heap như **một thế hệ duy nhất** (*non-generational*). Thiết kế sau này chia đối tượng thành **young generation** và **old generation** để tận dụng thực tế nhiều đối tượng chết sớm.

Chủ đề trực tiếp của bài học trong chương **“ZGC chỉ còn generational”** là **JEP 490 — ZGC: Remove the Non-Generational Mode**, được tích hợp vào **Java 24**. Đây là thay đổi **triển khai JVM và lựa chọn GC**, không phải cú pháp Java, thư viện preview hoặc cơ chế mà ứng dụng phải bật bằng `--enable-preview`.

Bài học thuộc học phần `JAVA_VERSION_JAVA24`, hướng tới sử dụng JDK mới một cách có kiểm chứng. Sau bài này, bạn có thể:

1. Mô tả đúng mốc Java 21 → 23 → 24 liên quan Generational ZGC.
2. Giải thích vì sao mô hình young/old hữu ích nhưng không bảo đảm mọi workload đều nhanh hơn.
3. Khởi động **Generational ZGC** trên JDK 24+ bằng cờ **`-XX:+UseZGC`**, không mang theo cấu hình legacy.
4. Phân biệt GC **minor/major collection**, thời lượng concurrent cycle và **thời gian STW pause**.
5. Cấu hình `-Xmx`, `-Xms`, `-XX:SoftMaxHeapSize` và theo dõi headroom bằng số liệu.
6. Rà soát, sửa và kiểm thử cấu hình của ứng dụng khi nâng cấp từ JDK cũ.

### 1.1. Trạng thái chính xác đến tháng 11/2026

| Phiên bản | JEP | Chế độ ZGC và ý nghĩa |
| --- | --- | --- |
| **Java 21** | **JEP 439: Generational ZGC** | Giới thiệu **generational** dưới dạng chế độ có thể chọn; non-generational vẫn tồn tại |
| **Java 23** | **JEP 474: ZGC: Generational Mode by Default** | Đổi **mặc định của ZGC** sang generational, deprecate chế độ non-generational |
| **Java 24** | **JEP 490: Remove the Non-Generational Mode** | **Loại bỏ triển khai non-generational ZGC**; không còn lựa chọn quay lại chế độ cũ |
| **Java 25–27** | Kế thừa thay đổi | **`-XX:+UseZGC` chọn ZGC generational** trên JVM hỗ trợ; không dùng `ZGenerational` để chọn mode |

**Hai điều không được nhầm:**

- **Generational ZGC là chế độ duy nhất của ZGC từ JDK 24**, **không đồng nghĩa ZGC là collector mặc định của HotSpot**. Trong các bản HotSpot thông dụng, **G1 vẫn là collector mặc định**. Muốn chủ động dùng ZGC, chỉ định `-XX:+UseZGC`.
- **Cờ `-XX:+ZGenerational` và `-XX:-ZGenerational` đã bị loại khỏi cấu hình có tác dụng**. Một số bản JDK 24/25 có thể **chấp nhận rồi bỏ qua kèm warning**, các bản mới hơn có thể báo **`Unrecognized VM option`**. Dù JVM còn khởi động, **phải xóa cả hai biến thể** khi hiện đại hóa cấu hình.

> **Phạm vi kiến thức còn áp dụng:** Không hướng dẫn vận hành non-generational ZGC như một lựa chọn hiện tại. Những cờ cũ chỉ xuất hiện trong bảng **nhận diện mã/cấu hình legacy để xóa**. Các cơ chế khác của Java 24 như Stream Gatherers, Class-File API, virtual threads, AOT và mật mã hậu lượng tử có trạng thái độc lập với GC; đừng quy mọi thay đổi cho ZGC chỉ vì cùng nâng bản JDK.

## 2. Tại sao cần hai thế hệ?

### 2.1. Giả thuyết phần lớn đối tượng chết trẻ

Một ứng dụng xử lý request thường tạo nhiều đối tượng sống rất ngắn: buffer, DTO tạm, chuỗi ghép, phần tử trong pipeline. Một số ít đối tượng sống lâu hơn: cache, dữ liệu dùng chung, graph nghiệp vụ, connection pool.

```text
Thời gian sống của đối tượng (mô hình trực giác)

Nhiều đối tượng mới
        │
        ▼
  ┌───────────────┐
  │ Young         │ ─── chết sớm ──→ thu hồi thường xuyên
  │ generation    │
  └───────────────┘
        │
        │ đối tượng sống qua một hoặc nhiều lần GC,
        │ đủ điều kiện chuyển thế hệ
        ▼
  ┌───────────────┐
  │ Old           │ ─── sống lâu hơn ─→ thu hồi ít thường xuyên hơn
  │ generation    │
  └───────────────┘
```

Với **non-generational ZGC** trước đây, không có sự phân tách young/old để thu gom linh hoạt theo thế hệ. Mặc dù ZGC vẫn hướng tới pause rất ngắn, việc liên tục xử lý các đối tượng sống lâu cùng những đối tượng mới chết nhanh có thể gây **chi phí CPU và công việc GC không cần thiết**.

**Generational ZGC** theo dõi các thế hệ để thường xuyên xử lý vùng có tỷ lệ rác cao hơn, trong khi vẫn giữ thiết kế **thu gom đồng thời, độ trễ thấp**. JVM tự động điều chỉnh các quyết định về kích thước thế hệ, số thread GC và ngưỡng thăng cấp theo workload.

### 2.2. Minor và major collection

| Khái niệm | Mục đích khái quát | Điều cần hiểu |
| --- | --- | --- |
| **Minor collection** | Tập trung thu gom **young generation** | Thường phục vụ allocation nhanh; **không phải** toàn bộ ứng dụng ngừng chạy trong cả thời lượng hiển thị của collection |
| **Major collection** | Xử lý **cả young và old generations** theo thiết kế ZGC | Không tự đồng nghĩa với Full GC STW kiểu collector khác |
| **STW pause** | Khoảng thời gian JVM cần tạm dừng application threads cho một công đoạn cụ thể | Thường rất ngắn, nhưng **không được suy ra chính xác từ thời lượng của cả GC cycle** |
| **Concurrent GC work** | Đánh dấu, xử lý, di chuyển/điều phối công việc GC khi ứng dụng vẫn đang chạy | Tốn CPU và cạnh tranh tài nguyên với mutators dù không gây một STW pause dài tương đương |

Lưu ý thuật ngữ **“minor/major” ở ZGC có semantics riêng theo implementation**, không được thay thế bằng cách hiểu cũ “minor chỉ copy Eden, major luôn là Full GC dừng toàn hệ thống”. Một major cycle của ZGC vẫn có những pha được thực hiện đồng thời.

### 2.3. Tham chiếu giữa các thế hệ

Giả sử một đối tượng cache tồn tại lâu trong old generation đang giữ tham chiếu tới đối tượng mới tạo ở young generation:

```text
Old generation                     Young generation
┌─────────────────┐                ┌──────────────────┐
│ CacheEntry      │                │ ResponseBuffer   │
│    value ───────┼───────────────→│                  │
└─────────────────┘                └──────────────────┘
```

Khi thu gom young generation, GC **không được bỏ sót tham chiếu từ old sang young**, nếu không có thể thu hồi nhầm đối tượng còn reachable. Generational ZGC cần các cơ chế **barrier và theo dõi tham chiếu liên thế hệ** để bảo toàn tính đúng đắn trong các concurrent collections.

Đây là **trách nhiệm của JVM**; code Java chỉ đọc/ghi tham chiếu thông thường. Đừng gắn việc quản lý thế hệ với một API lập trình viên tự gọi hoặc giả định mọi reference assignment đều tạo một GC event riêng.

## 3. Diễn tiến JEP 439 → JEP 474 → JEP 490

### 3.1. Java 21: có thêm lựa chọn generational

JEP 439 đưa Generational ZGC vào JDK 21 để khắc phục chi phí của việc xử lý một heap không phân thế hệ. Khi cần tái hiện hành vi **cũ chỉ phục vụ nghiên cứu/migration**, tài liệu lịch sử có thể nhắc tới:

```text
JDK 21 (cú pháp lịch sử, KHÔNG dùng cho JDK 24+):
    -XX:+UseZGC -XX:+ZGenerational
    -XX:+UseZGC -XX:-ZGenerational
```

Những cờ này **không phải hướng dẫn thực hành hiện hành**. Nếu chạy chương trình trên JDK mới, không cần nói “bật generational” bằng thêm `+ZGenerational`.

### 3.2. Java 23: generational thành mặc định khi chọn ZGC

JEP 474 đổi lựa chọn mặc định **bên trong ZGC** sang generational và đánh dấu non-generational **deprecated for removal**. Mốc này quan trọng khi xem benchmark trước/sau Java 23: cả hai có thể chạy `-XX:+UseZGC` nhưng **mode thực sự khác nhau**.

Đối với phần lớn ứng dụng, generational xử lý workload hiệu quả hơn. Tuy nhiên một số ít workload có vòng đời đối tượng **không phù hợp giả thuyết “chết trẻ”** có thể bị ảnh hưởng khác. Vì thế không thể tuyên bố generational luôn thắng trong mọi phép đo.

### 3.3. Java 24: chính thức bỏ non-generational (JEP 490)

JEP 490 **loại bỏ đoạn triển khai chế độ non-generational**, thay vì chỉ đổi mặc định rồi giữ hai code path vô thời hạn. Kết quả:

- Chỉ còn **một chế độ ZGC** để bảo trì và tiếp tục tối ưu.
- Người dùng không cần/không thể dùng `ZGenerational` để điều chỉnh lựa chọn mode nữa.
- Ứng dụng trước đây đã chọn generational từ Java 21/23 có **lộ trình nâng cấp đơn giản hơn về mặt lựa chọn GC**, nhưng vẫn phải kiểm tra cấu hình, logs, metrics và hiệu năng trên JDK thực tế.
- Các pipeline còn dùng `-XX:-ZGenerational` **không được yêu cầu JVM mới tái tạo chế độ cũ**.

**Đây không phải thay đổi của Java Memory Model và không thay đổi semantics của `new`, `finalize`, `System.gc()` hoặc luồng virtual thread trong source code.** Nó thay đổi chính sách/triển khai quản lý heap của HotSpot.

## 4. Bật Generational ZGC trên JDK hiện đại

### 4.1. Khởi động tối thiểu

Với **JDK 24+ có hỗ trợ ZGC**:

```bash
java --version
java -XX:+UseZGC -Xlog:gc=info -version
```

Đầu ra thường có:

```text
[...][info][gc] Using The Z Garbage Collector
openjdk version "..."
```

Điều quan trọng là **`-XX:+UseZGC` chọn ZGC**, không còn cờ phụ chọn generational. Không có `-XX:+UseZGC`, JDK có thể chọn collector mặc định khác, thường là G1.

### 4.2. Xem thông tin khởi tạo để xác minh cơ chế

```bash
java -XX:+UseZGC -Xlog:gc+init=info -version
```

Trên OpenJDK 25.0.1, phần thông tin khởi tạo có các dòng mang nghĩa:

```text
GC Workers for Old Generation: ... (dynamic)
GC Workers for Young Generation: ... (dynamic)
```

Số thread và các trường log là **chi tiết của JVM đang chạy**, phụ thuộc CPU, phiên bản và workload; không dùng số cụ thể của một máy làm chuẩn cho mọi hệ thống. Những dòng này giúp minh họa rằng ZGC đang quản lý hai thế hệ; bằng chứng chính về cấu hình đúng còn là phiên bản JDK và việc chọn collector.

Trên Windows PowerShell các lệnh `java`/`-Xlog` tương tự:

```powershell
java --version
java -XX:+UseZGC -Xlog:gc=info -version
java -XX:+UseZGC -Xlog:gc+init=info -version
```

### 4.3. Không giữ cờ `ZGenerational` legacy

Các dòng **cần xóa** khỏi `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, startup script, container manifest hoặc lệnh launcher:

```text
-XX:+ZGenerational
-XX:-ZGenerational
```

Thay phần chọn collector bằng:

```text
-XX:+UseZGC
```

**Hành vi khi gặp cờ cũ phụ thuộc phiên bản:** trên OpenJDK 25.0.1, chạy với một trong hai biến thể `ZGenerational` vẫn khởi động nhưng cảnh báo:

```text
OpenJDK 64-Bit Server VM warning: Ignoring option ZGenerational; support was removed in 24.0
```

Ở JDK mới hơn, cờ có thể bị báo **`Unrecognized VM option 'ZGenerational'`** và khiến JVM **không khởi động**. Vì vậy nói “Java 24 đã bỏ chế độ” **không đồng nghĩa mọi JDK 24 lập tức từ chối parse cờ**. Dù thấy cảnh báo thay vì lỗi, vẫn cần xóa cờ để cấu hình không còn mang ý nghĩa giả.

## 5. Chọn và quan sát heap: `-Xmx`, `-Xms`, `SoftMaxHeapSize`

### 5.1. Chừa headroom cho concurrent collection

ZGC làm việc đồng thời với ứng dụng. Khi GC đang xác định và thu hồi bộ nhớ không còn sống, application threads **vẫn có thể cấp phát thêm**. Heap phải đủ chỗ cho:

- **Live set:** dữ liệu còn được giữ bởi các root của ứng dụng.
- **Allocation headroom:** vùng trống đáp ứng những đợt cấp phát trong khi GC chưa hoàn tất.
- Các nhu cầu runtime/GC khác và biến động của workload.

Nếu `-Xmx` quá sát live set, application có thể gặp **allocation stall**, throughput thấp hoặc `OutOfMemoryError` tùy tình huống. Nếu tăng quá cao, mức sử dụng bộ nhớ/container và chi phí hạ tầng có thể vượt ngân sách.

**`-Xmx` là giới hạn tối đa của Java heap**, không phải giới hạn **RSS của toàn tiến trình**; thread stacks, native allocations, metaspace, code cache và các phần bộ nhớ ngoài heap còn tồn tại.

Ví dụ cho một ứng dụng dùng ZGC:

```bash
java -XX:+UseZGC -Xms256m -Xmx1g -jar app.jar
```

Các con số chỉ là ví dụ cấu hình, **không phải khuyến nghị sẵn cho mọi production service**.

### 5.2. Giới hạn mềm `-XX:SoftMaxHeapSize`

ZGC hỗ trợ `-XX:SoftMaxHeapSize` để đặt mục tiêu sử dụng heap trong điều kiện bình thường:

```bash
java -XX:+UseZGC -Xms256m -Xmx1g \
  -XX:SoftMaxHeapSize=768m -jar app.jar
```

- `-Xmx1g`: trần cứng của heap.
- `SoftMaxHeapSize=768m`: **mục tiêu mềm** cho heuristic của ZGC, không phải chặn cấp phát cứng.
- Khi thiếu headroom hoặc cần tránh stall, ZGC **có thể tạm vượt soft limit tới `-Xmx`**.

Đừng hiểu sai rằng cấu hình trên làm ứng dụng bị từ chối cấp phát ngay khi đi qua 768 MiB. Ngược lại, nếu RSS chạm giới hạn container, chỉ tăng `-Xmx` mà không tính native overhead có thể gây **OOM kill ở cấp OS**.

### 5.3. Trả bộ nhớ không dùng về hệ điều hành

Theo Oracle JDK 24–27, ZGC mặc định có khả năng **uncommit** một phần heap không sử dụng sau một thời gian. Các tùy chọn cần biết:

| Tùy chọn | Ý nghĩa | Khi nào cân nhắc |
| --- | --- | --- |
| `-Xms` | Kích thước heap tối thiểu/ban đầu | Khi cần kiểm soát footprint và chi phí mở rộng heap |
| `-Xmx` | Kích thước heap tối đa | Tuning đầu tiên; phải có headroom hợp lý |
| `-XX:SoftMaxHeapSize=...` | Mục tiêu sử dụng heap mềm | Khi muốn cân bằng giữa footprint và độ trễ |
| `-XX:-ZUncommit` | Tắt trả heap không dùng về OS | Chỉ khi đo được trade-off về latency/footprint |
| `-XX:ZUncommitDelay=...` | Thời gian chờ trước khi có thể uncommit | Điều chỉnh khi có dữ liệu về footprint và biến động |
| `-XX:+AlwaysPreTouch` | Yêu cầu chạm các trang heap sớm ở startup | Có thể giảm page faults sau startup nhưng tăng startup cost |

**Nếu `-Xms = -Xmx`, ZGC không thể giảm heap xuống dưới mức tối thiểu**, nên hiệu ứng trả heap bớt về OS về cơ bản bị vô hiệu hóa. Cấu hình cùng `AlwaysPreTouch` có thể phù hợp workload cực nhạy với page faults và đủ RAM, nhưng **không phải mặc định khuyến nghị cho môi trường bị giới hạn bộ nhớ**.

## 6. Ví dụ Java: quan sát minor/major collection mà không đoán kết quả

Ứng dụng thử nghiệm sau tạo nhiều đối tượng sống ngắn và giữ lại một số ít đối tượng trong `Deque`. Mục tiêu là tạo workload có đặc tính khác nhau giữa young/old và **đọc GC logs**, không chứng minh mọi object chắc chắn nằm trong thế hệ nào.

Tạo `ZgcLoadDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class ZgcLoadDemo {
    private static volatile long checksumSink;

    public static void main(String[] args) {
        Deque<byte[]> retained = new ArrayDeque<>();
        long checksum = 0L;

        for (int round = 0; round < 400; round++) {
            // Phần lớn byte[] chỉ tồn tại trong một iteration ngắn.
            for (int i = 0; i < 128; i++) {
                byte[] data = new byte[16 * 1024];
                data[0] = (byte) (round + i);
                checksum += data[0];

                // Một phần nhỏ được giữ mạnh, có thể sống qua các GC.
                if ((i & 31) == 0) {
                    retained.addLast(data);
                }
            }

            // Giới hạn dữ liệu sống, tránh tăng bộ nhớ vô hạn.
            while (retained.size() > 1_024) {
                retained.removeFirst();
            }

            if (round % 80 == 0) {
                System.out.println(
                    "round=" + round + ", retained=" + retained.size()
                );
            }
        }

        checksumSink = checksum + retained.size();
        System.out.println("checksum=" + checksumSink);
    }
}
```

### 6.1. Chạy trên Linux/macOS

```bash
java --version
java -XX:+UseZGC -Xms128m -Xmx256m \
  -Xlog:gc*=info \
  ZgcLoadDemo.java
```

### 6.2. Chạy trên Windows PowerShell

```powershell
java --version
java -XX:+UseZGC -Xms128m -Xmx256m -Xlog:gc*=info ZgcLoadDemo.java
```

**Tại sao dùng `java ZgcLoadDemo.java`?** Đây là source-file mode của JDK hiện đại: Java biên dịch và chạy file nguồn. Chương trình không dùng preview hay thư viện ngoài. Nếu muốn biên dịch trước, có thể dùng:

```bash
javac ZgcLoadDemo.java
java -XX:+UseZGC -Xms128m -Xmx256m -Xlog:gc*=info ZgcLoadDemo
```

### 6.3. Cách đọc output

Các dòng log **có thể** có dạng:

```text
[...][info][gc] Using The Z Garbage Collector
round=0, retained=4
[...][info][gc] GC(...) Minor Collection (Allocation Rate)
[...][info][gc] GC(...) Major Collection (...)
...
checksum=...
```

**Đây là dạng log minh họa, không phải transcript cố định.** Số GC cycle, loại cycle, cause và thứ tự log phụ thuộc CPU, heap, JDK và tốc độ allocation. Có lần chạy chỉ xuất hiện minor collections, hoặc ít log hơn kỳ vọng; điều này không chứng minh generational bị tắt.

Không dùng số lượng `Minor Collection` hay `Major Collection` như thước đo duy nhất cho hiệu năng. Hãy đồng thời xem **độ dài pause STW**, thời gian xử lý concurrent, CPU sử dụng và stalls.

### 6.4. Ghi logs vào file và dùng JFR

Trong môi trường thử nghiệm, ghi log:

```bash
java -XX:+UseZGC -Xms128m -Xmx256m \
  -Xlog:gc*=info:file=zgc.log:time,uptime,level,tags \
  ZgcLoadDemo.java
```

Để phân tích thêm hành vi allocation và GC bằng **Java Flight Recorder**:

```bash
java -XX:+UseZGC -Xms128m -Xmx256m \
  -XX:StartFlightRecording=filename=zgc.jfr,settings=profile,dumponexit=true \
  ZgcLoadDemo.java
```

Đầu ra `zgc.jfr` có thể được phân tích bằng **JDK Mission Control** hoặc công cụ JFR phù hợp. Chạy recording `profile` và log chi tiết trong môi trường kiểm thử để tránh ảnh hưởng số liệu production không kiểm soát.

## 7. Đọc GC log đúng: concurrent cycle không phải STW pause

ZGC được thiết kế để nhiều việc nặng chạy **concurrently**, không dừng tất cả application threads trong toàn bộ chu kỳ GC. Một log cho thấy `GC(...) Minor Collection (...) 0.100s` **không có nghĩa ứng dụng bị stop-the-world 100 ms**.

Khi kiểm tra performance, tách rõ:

| Chỉ số/sự kiện | Câu hỏi cần trả lời |
| --- | --- |
| `Using The Z Garbage Collector` | Ứng dụng thực sự đã chọn ZGC chưa? |
| `Minor Collection` | Young generation được thu gom khi nào, vì nguyên nhân gì? |
| `Major Collection` | Khi nào ZGC phải xử lý cả hai thế hệ? |
| **Pause phases** | Thread ứng dụng bị dừng trong mỗi pha bao lâu? |
| **Concurrent phases** | GC xử lý công việc song song với ứng dụng bao lâu? |
| **Allocation stalls** | Ứng dụng có phải đợi GC giải phóng bộ nhớ vì thiếu headroom không? |
| **Heap used / committed / live set** | Vùng heap nào thực sự đang dùng và giới hạn nào cần điều chỉnh? |
| **CPU, throughput, p99 latency** | Collector ảnh hưởng trực tiếp/gián tiếp tới dịch vụ như thế nào? |

ZGC nhắm tới **pause rất ngắn**, nhưng không được biến mục tiêu đó thành **SLA cứng “mọi lần dừng đều nhỏ hơn 1 ms”** cho mọi ứng dụng, OS, tải hoặc bản dựng. Mức độ gián đoạn có thể bị ảnh hưởng bởi safepoints, OS scheduling, JNI, VM operations và các yếu tố khác ngoài một GC phase đơn thuần.

### 7.1. Các cấp log hữu ích

Để kiểm tra những tag có sẵn trên JVM đang chạy:

```bash
java -Xlog:help
```

Một vài ví dụ:

```bash
# Chỉ xem thông tin GC cơ bản
java -XX:+UseZGC -Xlog:gc=info -jar app.jar

# Xem các tag GC ở mức info (có thể nhiều dòng hơn)
java -XX:+UseZGC -Xlog:gc*=info -jar app.jar

# Trong môi trường test: tăng độ chi tiết nếu cần
java -XX:+UseZGC -Xlog:gc*=debug -jar app.jar
```

**Không đoán** rằng mọi JDK in cùng tên phase hoặc cùng chi tiết dữ liệu. Thay đổi GC log formatting và thuật toán xảy ra qua các bản JDK; các bộ parser dựa trên string cố định cần được kiểm thử lại khi nâng cấp.

### 7.2. Không coi GC log là toàn bộ nguyên nhân latency

Nếu endpoint chậm nhưng GC logs trông “đẹp”, xem thêm:

- Blocking I/O, connection pool, database/HTTP service, DNS, TLS.
- CPU saturation, giới hạn quota container, scheduler và tình trạng thiếu native memory.
- Thread contention, JIT compilation và class loading.
- Allocation rate tăng nhanh làm ZGC cần thêm CPU, dù STW pauses ngắn.

Một collector làm pause nhỏ không thể thay thế việc điều chỉnh dependency chậm hoặc xử lý hàng đợi phía ứng dụng.

## 8. Quy trình nâng cấp từ JDK 17/21/23 lên JDK 24+

### 8.1. Kiểm kê cấu hình trước

Không chỉ tìm flag ở một command line. Hãy kiểm tra:

- Service startup scripts trên Linux/macOS/Windows.
- `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` và các biến môi trường khác được JVM launcher đọc.
- Dockerfile, Kubernetes Deployment/Helm values, CI/CD, systemd unit, application server.
- Build/test JVM arguments (Maven Surefire/Failsafe, Gradle test/jvmArgs, IDE run config).
- Tài liệu vận hành và template cấu hình nội bộ.

Đặc biệt tìm **`ZGenerational`** với cả dấu `+` và `-`. Không sửa các file này trong bài tập chỉ vì một lệnh `java -version` chạy thành công: nó có thể không phản ánh chính cấu hình production.

### 8.2. Chuyển cấu hình theo mục đích

| Mục đích hoặc cấu hình cũ | Cách xử lý trên JDK 24+ |
| --- | --- |
| Chọn ZGC với `-XX:+UseZGC -XX:+ZGenerational` | **`-XX:+UseZGC`**, xóa `+ZGenerational` dư thừa |
| Cố dùng non-generational với `-XX:+UseZGC -XX:-ZGenerational` | **Không còn được hỗ trợ**. Xóa `-ZGenerational`; đánh giá hiệu năng generational hoặc chọn GC khác có hỗ trợ |
| Chọn ZGC bằng `-XX:+UseZGC` trên JDK 23 | Giữ nguyên chọn ZGC, nhưng benchmark lại khi nâng JDK vì runtime có thay đổi khác |
| Không đặt cờ GC, đang dùng HotSpot mặc định | **Không tự chuyển thành ZGC**; thường vẫn là G1 |
| Trước đây tin rằng `Major Collection` luôn nghĩa Full GC STW | Sửa dashboard/tri thức vận hành; đọc rõ thời gian concurrent và pause |
| Dùng heap size quá sát live set | Đo allocation headroom, điều chỉnh `-Xmx` và `SoftMaxHeapSize` theo dữ liệu |

### 8.3. Cẩn trọng với khả năng JVM tạm chấp nhận cờ lỗi thời

Trên **OpenJDK 25.0.1**, quan sát được `-XX:±ZGenerational` bị **bỏ qua có cảnh báo**, nhưng JVM vẫn khởi động. Các bản JDK sau có thể **từ chối cờ** và dừng ngay trước khi chạy application. Điều kiện kiểm thử thành công không chỉ là exit code bằng 0; cần kiểm tra **stderr/warnings**, đảm bảo **không còn flag legacy**.

Trong CI, có thể quy định **không tồn tại chuỗi `ZGenerational`** trong các cấu hình JVM được kiểm soát (nhưng phải review ngoại lệ đối với tài liệu lịch sử). Đừng dùng `-XX:+IgnoreUnrecognizedVMOptions` như một phương án nâng cấp vì nó có thể **che giấu lỗi gõ sai hoặc flag đã biến mất**.

## 9. So sánh ZGC với G1 và lựa chọn phù hợp

**G1** và **ZGC** đều là các lựa chọn GC chính thức, nhưng có mục tiêu đánh đổi khác nhau:

| Tiêu chí | Generational ZGC | G1 |
| --- | --- | --- |
| Trọng tâm | **Giảm các khoảng dừng STW** bằng nhiều công việc đồng thời | Cân bằng throughput, pause goal và hiệu quả heap |
| Thế hệ | Young/old, tự điều chỉnh | Young/old, heap chia regions |
| Cấu hình chọn | `-XX:+UseZGC` | `-XX:+UseG1GC` (thường là mặc định HotSpot) |
| CPU phụ trợ GC | Có thể cần CPU concurrent đáng kể | Có các pha STW và concurrent riêng, trade-off khác |
| Heap headroom | Cần đủ headroom khi GC chạy cùng ứng dụng | Cũng cần heap phù hợp, nhưng thuật toán và chi phí khác |
| Tiêu chí ra quyết định | p95/p99, stalls, throughput, CPU và memory footprint | Cùng bộ chỉ số trên cùng workload |

**Không kết luận ZGC luôn nhanh hơn G1**, hoặc G1 luôn tiết kiệm RAM hơn. Cần đo bằng **cùng phiên bản JVM, cùng mức heap, CPU limit, workload, traffic và warm-up**. Có thể ưu tiên ZGC cho latency-sensitive services có đủ headroom/CPU; G1 là lựa chọn tốt cho nhiều ứng dụng server không đòi pause cực thấp.

### 9.1. Benchmark công bằng

Ví dụ so sánh cùng ứng dụng (giá trị heap chỉ minh họa):

```bash
# Kịch bản A: Generational ZGC
java -XX:+UseZGC -Xms1g -Xmx2g -Xlog:gc*=info -jar app.jar

# Kịch bản B: G1
java -XX:+UseG1GC -Xms1g -Xmx2g -Xlog:gc*=info -jar app.jar
```

Chạy mỗi trường hợp nhiều lần và tách **warm-up** khỏi giai đoạn đo; theo dõi p50/p95/p99 endpoint latency, allocation rate, CPU, heap used/committed, GC pauses và số lượng stalls. **Không so sánh chỉ bằng số GC cycles**, vì collector có cấu trúc event khác nhau.

## 10. Những sai lầm thường gặp

### "JDK 24 đã mặc định sử dụng ZGC"

**Sai.** JEP 490 nói rằng **khi chọn ZGC**, chỉ còn generational; nó **không** đổi default collector từ G1 thành ZGC.

### "Thêm `-XX:+ZGenerational` là cách khuyến nghị để bật ZGC"

**Sai.** Với JDK 24+, chỉ dùng `-XX:+UseZGC`. Flag `ZGenerational` không còn là công tắc chọn mode có hiệu lực.

### "`-XX:-ZGenerational` khởi động được tức vẫn là non-generational"

**Sai.** JDK 24/25 có thể in cảnh báo rồi bỏ qua, vẫn chạy **generational**; JDK mới hơn có thể từ chối cờ.

### "Generational ZGC làm mọi ứng dụng nhanh hơn"

**Sai.** Nó thường cải thiện xử lý allocation-heavy workloads theo giả thuyết generational, nhưng một số workload đặc thù có thể bị ảnh hưởng. JEP 490 còn nhằm **loại bỏ code path cũ để giảm chi phí bảo trì**, không bảo đảm tăng tốc mọi chương trình.

### "Major GC của ZGC nghĩa là ứng dụng ngừng chạy trong toàn bộ chu kỳ"

**Sai.** ZGC làm phần lớn công việc đồng thời. **Collection duration khác pause duration**.

### "Đặt `-XX:SoftMaxHeapSize` sẽ không bao giờ vượt giới hạn đó"

**Sai.** Đây là **giới hạn mềm**; trần cứng của Java heap là `-Xmx`.

### "GC pause nhỏ chứng minh ứng dụng không thể hết bộ nhớ"

**Sai.** Vẫn có thể gặp heap exhaustion, allocation stalls, native memory pressure hoặc OS OOM kill. Độ trễ ngắn không thay thế capacity planning.

### "Generational ZGC cần lập trình viên tự xử lý write barrier"

**Sai.** JVM/JIT xử lý barrier và đối tượng giữa các thế hệ. Không cần API nội bộ hoặc code phân chia young/old.

## 11. Checklist kiểm thử trước khi triển khai

### 11.1. Kiểm thử kỹ thuật

1. **Phiên bản:** ghi lại `java --version`, vendor, kiến trúc và hệ điều hành; không suy luận từ mã nguồn dự án.
2. **GC được chọn:** với cấu hình production, kiểm tra `-Xlog:gc=info` báo ZGC, không vô tình chạy G1.
3. **Cờ lỗi thời:** rà soát `ZGenerational`, cảnh báo và exit status. Xóa tất cả biến thể `+/-`.
4. **Tính đúng đắn:** regression/smoke test các request, cache, worker và giao dịch bình thường.
5. **Headroom:** đo live-set, allocation rate, heap used/committed, allocation stalls và OOM khi tải cao.
6. **Độ trễ:** phân biệt p99 toàn ứng dụng với **STW pause** và **concurrent cycle duration**.
7. **CPU/footprint:** đo CPU, RSS, non-heap và GC workers trong container với quota giống production.
8. **So sánh:** benchmark G1 và ZGC nếu cần chọn collector; chạy đủ lâu để thấy steady state.
9. **Rollback:** chuẩn bị đường triển khai quay lại JDK/GC phiên bản đã kiểm chứng, **không dùng non-generational mode đã bị xóa** như phương án quay lại trên JDK 24+.

### 11.2. Ví dụ mẫu log và kiểm tra kết quả mong đợi

```text
Lệnh:
  java -XX:+UseZGC -Xlog:gc=info -version

Kiểm tra:
  [ ] JVM khởi động thành công
  [ ] Log cho biết "Using The Z Garbage Collector"
  [ ] Không có cảnh báo ZGenerational
  [ ] Đúng phiên bản/JDK vendor dự kiến
  [ ] Dashboard production tách GC pauses và concurrent cycles
```

Đừng hardcode `GC(0)`, số lần minor/major collections hoặc thời gian pause vào bộ test; chúng phụ thuộc điều kiện chạy. Test nên khẳng định **hợp đồng đúng** và chỉ phân tích hiệu năng qua ngưỡng thiết kế có tính thống kê.

## 12. Bài tập thực hành và đáp án định hướng

### Bài 1 — Phân biệt ba giai đoạn

Giải thích khác nhau giữa JDK 21/JEP 439, JDK 23/JEP 474 và JDK 24/JEP 490. Vì sao `java -XX:+UseZGC` trên JDK 22 có thể không thực hiện cùng mode với JDK 24?

**Gợi ý:** JDK 21 có generational opt-in; JDK 23 generational mặc định; JDK 24 xóa non-generational.

### Bài 2 — Sửa startup flags

Xem cấu hình cũ:

```text
java -Xms512m -Xmx2g -XX:+UseZGC -XX:-ZGenerational -jar service.jar
```

Sửa cho JDK 25, nêu rõ vì sao không thể giữ lại mode cũ.

**Đáp án:** giữ `-Xms512m -Xmx2g -XX:+UseZGC` và **bỏ `-XX:-ZGenerational`**; muốn đánh giá độ trễ hãy benchmark collector đang hỗ trợ.

### Bài 3 — Cảnh báo bị bỏ qua

Trên một JVM, `-XX:-ZGenerational` chỉ phát cảnh báo `Ignoring option ...` và process exit code vẫn bằng 0. Có thể kết luận ứng dụng đang dùng non-generational không?

**Đáp án:** không; chế độ đó đã bị loại bỏ. Flag được giữ lại tạm thời chỉ để cảnh báo tương thích, không còn thay đổi hành vi.

### Bài 4 — SoftMax không phải hard cap

Cho cấu hình `-Xms512m -Xmx5g -XX:SoftMaxHeapSize=4g`. Nếu allocation spike xảy ra khi ZGC đang chạy, heap có thể tạm tăng vượt 4 GiB không?

**Đáp án:** có, tới mức trần `-Xmx5g` khi JVM cần tránh stalls. Cần tính cả native memory trong giới hạn toàn process.

### Bài 5 — GC logs và độ trễ

Bạn thấy một minor collection kéo dài 140 ms nhưng dashboard báo GC pause nhỏ hơn 2 ms. Hai số có mâu thuẫn không?

**Gợi ý:** không; 140 ms có thể là **toàn bộ concurrent collection cycle**, không phải STW pause. Xem phase/pause log, CPU và endpoint latency.

### Bài 6 — Thiết kế benchmark

Một dịch vụ REST tạo nhiều DTO tạm và giữ cache lớn. Hãy thiết kế phép so sánh G1 với ZGC theo cùng request load, `-Xmx`, CPU limit, thời gian warm-up; nêu ít nhất 5 chỉ số và một tình huống khiến việc chỉ nhìn số GC events đưa tới kết luận sai.

**Gợi ý:** p99 latency, allocation stalls, throughput, CPU, heap live/committed, RSS, GC STW pauses. Số minor cycles khác nhau giữa collector không có nghĩa độ trễ/chi phí tương ứng khác nhau.

## 13. Nguồn chính thức và đối chiếu phiên bản

- [OpenJDK — JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490): thay đổi trung tâm của Java 24, loại bỏ chế độ non-generational.
- [OpenJDK — JEP 439: Generational ZGC](https://openjdk.org/jeps/439): kiến trúc young/old được giới thiệu ở Java 21.
- [OpenJDK — JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474): mặc định generational và deprecate non-generational từ Java 23.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): xác nhận ZGC non-generational bị loại bỏ trong Java 24.
- [Oracle JDK 24 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): hướng dẫn chọn GC, heap, `SoftMaxHeapSize` và uncommit.
- [Oracle JDK 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html): xác nhận `ZGenerational` đã bị loại bỏ và các tùy chọn vận hành tiếp tục có hiệu lực.
- [Oracle JDK 27 — `java` launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): lựa chọn `-XX:+UseZGC` và các công tắc GC trong bản JDK mới.
- [Oracle JDK 24 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/24/migrate/removed-tools-and-components.html): danh sách thành phần bị loại bỏ khi nâng cấp.
- [Oracle Java Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html): công cụ phân tích Java Flight Recorder cho GC/CPU/latency.

**Tóm tắt:** JEP 490 **không giới thiệu một GC mới**, mà **chính thức loại bỏ chế độ non-generational cũ**, để ZGC trên Java 24 trở đi chỉ còn **generational**. Chọn ZGC bằng **`-XX:+UseZGC`**, xóa mọi `±ZGenerational` khỏi cấu hình hiện hành, dành đủ **heap headroom** cho concurrent collection, và kiểm thử bằng **GC logs, JFR, stalls, latency, CPU, memory** thay vì giả định pause hoặc throughput luôn cải thiện.
