# Bật -XX:+UseShenandoahGC và -XX:ShenandoahGCMode=generational khi bản phân phối hỗ trợ

> **Chương:** Generational Shenandoah — **JAVA_VERSION_JAVA24**. Bài thực hành hướng dẫn nhận diện HotSpot build hỗ trợ Shenandoah, bật **Generational Shenandoah** bằng hai VM options, xác minh chế độ được chọn qua log/VM flags và đánh giá tác động trên workload thực tế. Đây là một phần của quá trình kiểm thử và nâng cấp JDK mới, bên cạnh Stream Gatherers, Class-File API, virtual threads, AOT và các khả năng bảo mật của Java 24.

**Cập nhật đến tháng 11/2026:** **JDK 24: JEP 404 — Generational Shenandoah (Experimental)**, cần thêm `-XX:+UnlockExperimentalVMOptions`; **JDK 25: JEP 521 — Generational Shenandoah** chuyển thành **product feature**, không cần mở khóa experimental. **JDK 26–27** vẫn hỗ trợ chế độ này theo tài liệu `java`, nhưng nếu chỉ bật `-XX:+UseShenandoahGC` thì **mặc định vẫn là `satb` (một thế hệ)**, chứ không tự động là `generational`. **JEP 535**, nhắm JDK 28, đề xuất đổi mặc định; **không áp dụng mặc định tương lai đó cho JDK 27**. Ngoài ra, **không phải mọi bản phân phối JDK đều đóng gói Shenandoah**: luôn kiểm tra runtime trước khi khởi chạy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Shenandoah một thế hệ với Generational Shenandoah và lý do vùng **young/old** có thể cải thiện thu gom các đối tượng sống ngắn.
2. Xác định phiên bản và nhà cung cấp JDK, thử **`-XX:+UseShenandoahGC`** và phát hiện build không hỗ trợ.
3. Dùng đúng cờ **JDK 24 experimental** và **JDK 25–27 product**; không nhầm với chế độ của ZGC hay cờ `--enable-preview`.
4. Xác minh **cả collector lẫn mode** bằng `-XX:+PrintFlagsFinal`, `-Xlog:gc` và log khởi tạo/chu kỳ GC; không chỉ nhìn exit code.
5. Biết vai trò của `ShenandoahGCMode=generational`, chế độ `satb`, `ShenandoahGCHeuristics=adaptive` và không áp dụng các heuristics không tương thích.
6. Chạy ví dụ cấp phát nhiều object sống ngắn và một ít object sống lâu, rồi quan sát GC log/JFR.
7. Thiết kế thử nghiệm A/B về GC pauses, throughput, CPU, heap/RSS và những lần **degenerated/full GC**.
8. Nêu điều kiện chọn Generational Shenandoah cho production, kế hoạch rollback và rủi ro khi thay JDK/distribution.

**Điều kiện:** Biết JVM heap và garbage collection cơ bản; có bản JDK 24+ hoặc JDK 25 LTS được hỗ trợ và **có Shenandoah trong HotSpot build**. Ví dụ Java thuần chỉ cần `javac` và `java`. Không cần thư viện ngoài JDK.

## 2. Tại sao cần một chế độ Shenandoah có nhiều thế hệ?

**Shenandoah** là bộ thu gom rác có mục tiêu **pause thấp**, thực hiện nhiều công việc đánh dấu và di chuyển đối tượng đồng thời với application threads (*mutators*). Việc thu gom có thể vẫn có các thời điểm dừng ứng dụng ngắn; “concurrent GC” **không có nghĩa zero pause**.

Ở chế độ **một thế hệ** (truyền thống, `satb`), Shenandoah xét một vùng quản lý đối tượng rộng hơn mỗi khi cần chu kỳ thu gom. Với phần lớn ứng dụng Java, nhiều object được tạo ra rồi biến mất nhanh, trong khi một số ít tồn tại lâu; nếu liên tục xử lý cả đối tượng sống lâu, GC có thể thực hiện nhiều công việc không cần thiết.

**Generational Shenandoah** chia logic heap thành:

- **Young generation:** Nơi các đối tượng mới được cấp phát, phần lớn có tuổi thọ ngắn.
- **Old generation:** Nơi các đối tượng sống lâu được quản lý sau khi được thăng cấp (*promotion*) hoặc theo chiến lược của collector.
- **Tham chiếu giữa các thế hệ:** GC phải theo dõi các reference từ object ở old tới object trong young để bảo đảm không thu hồi nhầm đối tượng còn sống. Các barrier/remembered-set mechanisms hỗ trợ mục tiêu đó.

~~~mermaid
flowchart TD
    A["Application cấp phát object"] --> B["Young generation"]
    B --> C{"Object sống qua các lần GC?"}
    C -->|"Không"| D["Thu hồi ở young"]
    C -->|"Có, theo chính sách tuổi/tải"| E["Promote tới old"]
    E --> F["Old generation"]
    F --> G["Chu kỳ old/global khi cần"]
    H["Old → Young references"] --> I["Barrier / remembered set"]
    I --> B
~~~

Sơ đồ thể hiện **nguyên lý generational**, không mô tả chính xác mọi thuật toán allocation, promotion, barrier hay lịch thu gom trong từng JDK. Generational Shenandoah vẫn kế thừa mục tiêu làm phần lớn công việc **đồng thời** của Shenandoah.

### Lợi ích kỳ vọng và đánh đổi

| Khía cạnh | Một thế hệ (`satb`) | Nhiều thế hệ (`generational`) |
|---|---|---|
| Cách nhìn heap | Không tách logic young/old để ưu tiên reclaim | Tập trung thường xuyên vào young, quản lý old tách biệt |
| Workload nhiều object sống ngắn | Có thể phải quét/xử lý nhiều thông tin hơn cần thiết | Có tiềm năng thu hồi ngắn hạn với ít việc hơn |
| Throughput, allocation headroom | Tùy workload và chính sách GC | Có thể cải thiện, **không bảo đảm** |
| GC barriers và remembered sets | Đặc tính barrier riêng của `satb` | Thêm công việc theo dõi tương tác giữa các thế hệ |
| Old-generation pressure | Thu gom trên mô hình một thế hệ | Cần quản lý promotion/old cycles; có thể phát sinh áp lực old |
| Độ phức tạp vận hành | Ít phân loại generation | Cần quan sát thêm young/old và ảnh hưởng của chúng |

**Không suy luận generational luôn nhanh hơn**: workload duy trì nhiều object lâu sống, dữ liệu có lượng reference old→young lớn, heap quá chật hoặc CPU hạn chế có thể gây kết quả khác.

## 3. Trạng thái tính năng theo đúng phiên bản Java

Một thay đổi lớn của JDK 24 là **JEP 404: Generational Shenandoah (Experimental)**. Đến **JDK 25**, **JEP 521** chuyển nó thành một **product feature** của JVM; từ đó không còn cần `UnlockExperimentalVMOptions` để chọn generational mode.

| JDK | Trạng thái Generational Shenandoah | Cờ bắt buộc nếu HotSpot build hỗ trợ |
|---|---|---|
| **24** | **Experimental — JEP 404** | `-XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **25** | **Product feature — JEP 521** | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **26** | Product feature vẫn có | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **27** | Product feature vẫn có; `satb` vẫn là **default mode** của Shenandoah | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **28** (tương lai so với ngày viết) | **JEP 535** đặt mục tiêu chuyển default sang generational | **Không dùng giả định này để thiết lập JDK 24–27** |

**Hai loại “default” khác nhau:**

1. **Default garbage collector của JVM:** Một JDK HotSpot thông thường thường chọn G1 khi không có cờ GC; quy tắc có thể phụ thuộc phiên bản/môi trường.
2. **Default mode bên trong Shenandoah:** Khi **đã** bật `UseShenandoahGC` trên **JDK 24–27** nhưng **chưa** chỉ rõ mode, manual `java` JDK 27 mô tả mặc định là `satb`.

Không dùng cờ `-XX:+UseZGC` rồi kỳ vọng `ShenandoahGCMode` có tác dụng: **ZGC là collector khác**, có lịch sử chuyển sang generational riêng (JEP 490 loại bỏ non-generational ZGC trong JDK 24). Cũng không dùng `--enable-preview` cho GC này: đây là **VM feature**, không phải Java language preview.

## 4. Kiểm tra bản phân phối JDK có Shenandoah không

Tên phiên bản **Java 25** hoặc **Java 27** chưa đủ để kết luận build có Shenandoah. Shenandoah có trong nhiều bản phân phối dựa trên OpenJDK, nhưng **Oracle JDK và Oracle OpenJDK builds truyền thống không đóng gói collector này**. Ví dụ nhà cung cấp có build hỗ trợ gồm **Red Hat build of OpenJDK** và nhiều bản **Eclipse Temurin, Amazon Corretto, Azul Zulu**; dù vậy phải kiểm tra **đúng hệ điều hành, kiến trúc, bản build và container image**.

### Bước 1 — Xác nhận JVM thật sự đang chạy

~~~shell
java --version
java -XshowSettings:properties -version
javac --version
~~~

Trong output, ghi lại thông tin `java.vendor`, `java.version`, `java.vm.name` và `os.arch`. Trên Windows còn cần chắc chắn `PATH`/`JAVA_HOME` không trỏ tới JRE/JDK khác với bản bạn đã dùng để build.

### Bước 2 — Thử cờ collector trước

~~~shell
java -XX:+UseShenandoahGC -Xlog:gc=info -version
~~~

**Khi build hỗ trợ:** JVM có thể khởi chạy và log xác nhận collector được chọn. **Khi không hỗ trợ:** JVM có thể trả lỗi dạng **Shenandoah GC is not supported in this VM**, hoặc **Unrecognized VM option**, rồi thoát non-zero. Thông báo chính xác phụ thuộc vendor/build.

**Lưu ý:** Một build có thể nhận biết tên cờ nhưng **không có collector đã biên dịch vào runtime**. Vì vậy, chỉ grep tên flag trong `PrintFlagsFinal` **không đủ** để xác nhận hỗ trợ; bước thử khởi động thực tế vẫn là quan trọng nhất.

### Bước 3 — Thử generational mode theo phiên bản

**Chạy JDK 24:**

~~~shell
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc=info \
     -version
~~~

**Chạy JDK 25–27:**

~~~shell
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc=info \
     -version
~~~

Dấu `\` xuống dòng trong ví dụ là cú pháp **Bash**. Trên **Windows PowerShell/CMD**, viết trên **một dòng**:

~~~powershell
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xlog:gc=info -version
~~~

Trên JDK 24/PowerShell, thêm `-XX:+UnlockExperimentalVMOptions` vào sau `java`.

**Mục tiêu:** Xác nhận tổ hợp collector **và mode** được JVM chấp nhận. Lệnh `-version` chỉ kiểm tra startup; nó **không tạo đủ cấp phát** để chứng minh có chu kỳ young/old thực tế. Phần tiếp theo sẽ dùng chương trình có workload.

### Tại sao có thể thất bại dù cờ nhìn đúng?

- Bạn đang dùng build không tích hợp Shenandoah.
- Kiến trúc/OS hoặc runtime image không có hỗ trợ collector.
- Java 24 thiếu `UnlockExperimentalVMOptions`.
- Một giá trị mode viết sai, ví dụ `Generational` hoặc `generation` thay vì đúng `generational`.
- Các tùy chọn GC xung đột (đã có `-XX:+UseG1GC`/`-XX:+UseZGC` trong `JAVA_TOOL_OPTIONS` hoặc script khác).
- Container image dùng Java khác với local, hoặc version chưa có generational mode.

Nếu không hỗ trợ, **không nên ép cờ bằng script rồi bỏ qua exit code**. Hãy chọn bản JDK phù hợp đã được nhà cung cấp hỗ trợ hoặc giữ collector đang hoạt động và được kiểm thử.

## 5. Ý nghĩa ba tùy chọn quan trọng

~~~text
-XX:+UseShenandoahGC
-XX:ShenandoahGCMode=generational
-XX:+UnlockExperimentalVMOptions    (chỉ bắt buộc trên JDK 24)
~~~

| Tùy chọn | Vai trò | Ghi chú vận hành |
|---|---|---|
| `-XX:+UseShenandoahGC` | Chọn **Shenandoah collector** | Nếu build không hỗ trợ, JVM có thể không khởi động. |
| `-XX:ShenandoahGCMode=generational` | Chọn **chế độ nhiều thế hệ** của Shenandoah | Bỏ cờ này trên JDK 24–27 thì mode mặc định là `satb`. |
| `-XX:+UnlockExperimentalVMOptions` | Mở khóa tùy chọn VM experimental | Bắt buộc cho generational mode **JDK 24**, không cần vì JEP 521 trên JDK 25+. |
| `-Xms256m -Xmx256m` | Cố định heap ban đầu/tối đa trong thử nghiệm | Chỉ là ví dụ; không phải mức heap tối ưu cho production. |
| `-Xlog:gc*=info` | Ghi các hoạt động GC | Cần log để xác minh và phân tích chu kỳ/pauses. |
| `-XX:ShenandoahGCHeuristics=adaptive` | Chính sách heuristic mặc định | Với `generational`, **chỉ `adaptive` được hỗ trợ** theo manual Java 27. |

### `satb` là gì?

`satb` viết tắt của **snapshot-at-the-beginning**, một phương pháp đánh dấu các object còn sống trong lúc ứng dụng hoạt động. Trong tùy chọn `ShenandoahGCMode=satb`, Shenandoah làm việc ở mô hình **một thế hệ**. Generational mode vẫn sử dụng các ý tưởng đánh dấu concurrent, nhưng cần thêm **young/old** và những cơ chế bảo đảm tham chiếu giữa các thế hệ được nhìn thấy chính xác.

**Điều không nên làm:** Đừng thử các cấu hình từ Shenandoah một thế hệ như `-XX:ShenandoahGCHeuristics=static` hoặc `compact` khi đã chọn `generational`; manual `java` JDK 27 nêu rõ **chỉ `adaptive` hợp lệ**. Với phiên bản cũ hơn, tài liệu vendor có thể khác nên vẫn phải xác minh cờ trước khi chạy production.

## 6. Viết workload kiểm chứng young/old collection

Một chương trình cấp phát object mới liên tục và chỉ giữ lại một phần nhỏ trong thời gian dài giúp phân biệt mục tiêu của generational GC. Ta cần **giữ kết quả được sử dụng** để JIT không bỏ hết công việc cấp phát, và **tránh cố gọi `System.gc()`** khiến thí nghiệm khác với workload tự nhiên.

Tạo tệp **`ShenandoahWorkload.java`**:

~~~java
public class ShenandoahWorkload {

    // Ngăn JIT xem toàn bộ kết quả chỉ là tính toán chết.
    private static volatile long resultSink;

    public static void main(String[] args) {
        int waves = args.length > 0 ? Integer.parseInt(args[0]) : 60;
        int objectsPerWave = args.length > 1
                ? Integer.parseInt(args[1]) : 12_000;
        if (waves <= 0 || objectsPerWave <= 0) {
            throw new IllegalArgumentException("Các tham số phải dương");
        }

        // Giữ lại một lượng object xuyên qua nhiều đợt cấp phát.
        byte[][] survivors = new byte[2_048][];
        long checksum = 0;
        int saved = 0;

        for (int wave = 0; wave < waves; wave++) {
            for (int i = 0; i < objectsPerWave; i++) {
                byte[] block = new byte[2_048];
                block[0] = (byte) (wave + i);
                block[block.length - 1] = (byte) (wave - i);

                checksum += block[0] + block[block.length - 1];

                // Khoảng 1/128 object tồn tại lâu hơn các object còn lại.
                if ((i & 127) == 0) {
                    survivors[saved % survivors.length] = block;
                    saved++;
                }
            }

            if (wave % 10 == 0) {
                System.out.println("wave=" + wave
                        + " checksum=" + checksum);
            }
        }

        // Dùng cả mảng surviving sau khi tải kết thúc.
        for (byte[] block : survivors) {
            if (block != null) {
                checksum += block[0] + block[block.length - 1];
            }
        }
        resultSink = checksum;
        System.out.println("DONE waves=" + waves
                + " retainedSlots=" + survivors.length
                + " result=" + resultSink);
    }
}
~~~

Đối với bộ tham số mặc định, chương trình **cấp phát xấp xỉ** `60 × 12_000 × 2_048` byte payload cho các mảng trong cả phiên chạy, tức gần **1,4 GiB tổng dung lượng được yêu cầu theo thời gian**, **không phải** 1,4 GiB object sống cùng lúc. Header và alignment khiến tổng allocation thực tế còn lớn hơn. Một phần rất nhỏ mảng còn được tham chiếu qua `survivors`; phần lớn có thể thu hồi sau khi không còn tham chiếu.

**Điểm quan trọng:** Số GC cycles và dạng log **không cố định**: tùy CPU, bộ nhớ heap, JIT, collector heuristics, giới hạn container và tốc độ thực thi. Không đưa ra output GC giả mà mô tả rõ cần tìm.

Biên dịch, có thể dùng bất kỳ JDK Java 21+:

~~~shell
javac ShenandoahWorkload.java
~~~

## 7. Chạy Generational Shenandoah và ghi GC log

### 7.1. Cấu hình JDK 24 (experimental)

~~~shell
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=gc-gen24.log:time,uptime,level,tags \
     ShenandoahWorkload
~~~

Trên Windows, đặt toàn bộ lệnh trên **một dòng**. Đặt thư mục làm việc ở chỗ có quyền tạo file `gc-gen24.log`.

### 7.2. Cấu hình JDK 25–27 (product)

~~~shell
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=gc-gen.log:time,uptime,level,tags \
     ShenandoahWorkload
~~~

Nếu muốn log có xoay vòng để thử tải dài, có thể thay `-Xlog` bằng:

~~~text
-Xlog:gc*:file=gc-gen.log:time,uptime,level,tags:filecount=5,filesize=20m
~~~

Đặt `-Xlog:gc*=info` hoặc các tag chi tiết hơn khi điều tra; **không bật debug/trace vô thời hạn** trên production vì lượng log và I/O có thể đáng kể.

### 7.3. Xem collector/mode đã nhận và hoạt động chưa

Sau khi chương trình chạy, tìm trong GC log:

- Thông tin JVM đã khởi động với **Shenandoah**.
- Sự xuất hiện của **young/generational cycle** hoặc các nhãn chu kỳ tương ứng JDK build.
- Các giai đoạn **concurrent** và những đoạn pause ngắn.
- Heap occupancy trước/sau collection, các cảnh báo thiếu headroom, **degenerated** hoặc **full GC** nếu xảy ra.

Các dòng log cụ thể thay đổi theo phiên bản và nhà cung cấp. **Không lấy một dòng chứa “Using Shenandoah” làm bằng chứng duy nhất rằng mode đã là generational.**

Để kiểm tra giá trị các cờ trên chính JVM:

~~~shell
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -XX:+PrintFlagsFinal -version
~~~

Trên JDK 24 cần thêm `-XX:+UnlockExperimentalVMOptions`. Trong output, tìm `UseShenandoahGC` và `ShenandoahGCMode`; kết hợp với log khởi tạo để kết luận. Tùy build, cách hiển thị tên/loại flag có thể khác.

Khi chạy service đang hoạt động và có PID, có thể dùng công cụ hỗ trợ:

~~~shell
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
jcmd <PID> VM.command_line
~~~

`<PID>` là **process ID thực tế**, không đưa ký tự `<`/`>` nguyên dạng vào terminal. Một số lệnh phụ thuộc quyền attach hoặc cấu hình JDK; nếu không attach được, dùng GC log/metric từ lúc khởi động thay thế.

## 8. So sánh chính xác Generational Shenandoah với satb và G1

Để đánh giá mode mới, hãy đặt **ba cấu hình** cạnh nhau trên **cùng JDK/build** (nếu cả ba đều được build hỗ trợ):

| Phép thử | Cờ collector/mode | Mục đích |
|---|---|---|
| **G1** | `-XX:+UseG1GC` | Đường cơ sở theo một collector phổ biến |
| **Shenandoah một thế hệ** | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb` | Tách ảnh hưởng của việc đổi **collector** khỏi đổi **mode** |
| **Generational Shenandoah** | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` | Đánh giá **generational mode** trên cùng collector |

Trên **JDK 24**, thêm `-XX:+UnlockExperimentalVMOptions` cho cấu hình generational; chế độ `satb` truyền thống không phải là JEP 404 experimental. Trên JDK 25+, không cần unlock. Giữ nguyên các tham số `-Xms`/`-Xmx`, CPU quota, GC logging và đầu vào chương trình; **đừng chỉnh thêm nhiều flag GC cùng lúc**.

Ví dụ lệnh so sánh trên JDK 25–27:

~~~shell
java -XX:+UseG1GC \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=gc-g1.log:time,uptime,level,tags \
     ShenandoahWorkload

java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=gc-satb.log:time,uptime,level,tags \
     ShenandoahWorkload

java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=gc-gen.log:time,uptime,level,tags \
     ShenandoahWorkload
~~~

Cả ba phải in `DONE...` và **cùng checksum**. Nếu một cấu hình thất bại, ví dụ `OutOfMemoryError` hoặc JVM không nhận cờ, không được đưa thời gian thoát sớm của nó vào bảng so sánh.

### Vì sao không đo cả ba trên ba JDK khác nhau?

JDK 24/25/26/27 thay đổi cả compiler, GC implementations, runtime ergonomics và nhiều tính năng khác. Nếu thử G1 trên JDK 24, satb trên JDK 25 và generational trên JDK 27, bạn **không tách được** hiệu quả của mode Shenandoah. Hãy đo **cùng một JDK trước**, sau đó mới thực hiện thử nghiệm nâng cấp cross-version độc lập, với từng bộ kết quả gắn cùng JVM version.

## 9. Đo gì và đọc thế nào?

**GC pause** là khoảng thời gian application threads phải tạm dừng cho một phần công việc GC. **Concurrent phase** tiêu thụ CPU trong lúc ứng dụng vẫn chạy. Một collector giảm pause nhưng làm tăng nhiều CPU overhead có thể làm tổng throughput thấp hơn.

| Chỉ số | Cách quan sát | Mục tiêu |
|---|---|---|
| **GC pause median, p95, p99, max** | GC logs hoặc JFR, có đủ mẫu | Đo tác động tới latency |
| **Application throughput** | Request/s, jobs/s hoặc số giao dịch/s | Đảm bảo tối ưu pause không làm hại throughput |
| **Allocation rate** | JFR, profiling, ứng dụng có counter | Nhận diện áp lực tạo object |
| **Live set/old occupancy** | GC heap logs, JFR, `jcmd GC.heap_info` | Kiểm tra pressure ở thế hệ cũ |
| **Young/old cycle counts** | Shenandoah logs | Hiểu hệ thống thu hồi vùng nào |
| **Degenerated / Full GC** | Log pha GC và sự kiện fallback | Phát hiện collector không giữ được concurrent progress |
| **GC CPU time** | JFR/OS CPU metrics, GC thread measurements | Phát hiện trả giá CPU để giảm pause |
| **RSS/container memory** | Metrics OS/container | Không đồng nhất với `-Xmx` |
| **End-to-end p95/p99 latency** | Load test application | Đánh giá điều người dùng cảm nhận |

**Không tuyên bố throughput tăng hoặc pause giảm một tỷ lệ cố định** nếu chưa đo. Giá trị trung bình ngắn hạn có thể che những lần Full GC hiếm nhưng rất đắt đỏ; luôn xem phân bố và những giá trị cực trị.

### Khi thấy “degenerated” hoặc “full”

Trong Shenandoah, chu kỳ concurrent có thể **không theo kịp** tốc độ cấp phát hoặc thiếu khoảng trống để evacuation. JVM có thể chuyển sang **degenerated** (cố hoàn thành công việc với pause) hoặc **Full GC** nặng hơn tùy tình huống. Đây là **tín hiệu cần điều tra**:

- Heap quá sát kích thước live set.
- Application có allocation spike vượt khả năng GC bắt kịp.
- CPU quota quá thấp so với lượng concurrent GC work.
- Khối lượng object sống lâu/promoted tăng.
- Native memory/container limit hoặc pressure bên ngoài Java heap.

Không khắc phục bằng cách “bật generational là đủ”; có thể cần **tăng headroom `-Xmx`**, giảm allocation/retention hoặc điều chỉnh workload. Thay đổi heap size phải được đo trong thí nghiệm riêng.

## 10. JFR và thread metrics khi chạy service

Có thể ghi JFR trong một lượt kiểm tra dịch vụ, ví dụ:

~~~shell
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -XX:StartFlightRecording=filename=shenandoah.jfr,dumponexit=true,settings=profile \
     -jar your-app.jar
~~~

Trên JDK 24 cần cờ experimental như phần 7. Ví dụ `your-app.jar` là **ứng dụng của bạn**, không phải file được tạo trong bài; thay bằng artifact đúng. JFR tạo file khi JVM thoát theo cách được cấu hình; nếu service chạy lâu, có thể dùng `jcmd <PID> JFR.start`/`JFR.dump` để thu bản ghi có giới hạn.

Đọc bản ghi:

~~~shell
jfr summary shenandoah.jfr
jfr print --events jdk.GarbageCollection shenandoah.jfr
~~~

`jdk.GarbageCollection` cung cấp thông tin tổng quát về GC event; các event chi tiết và tên tag có thể phụ thuộc JDK/collector. Bạn nên mở JFR bằng JDK Mission Control hoặc các công cụ phân tích phù hợp để xem **GC pauses, heap occupancy, allocation và CPU** cùng lúc.

**Tách chi phí quan sát:** Thực hiện lượt chạy có log/JFR để chẩn đoán trước; khi benchmark throughput/latency, giữ cùng mức instrumentation ở các phép so sánh hoặc đo riêng để tránh overhead quan sát làm méo kết quả.

## 11. Heuristics: chỉ dùng adaptive với generational

Có nhiều hướng dẫn Shenandoah cũ dùng:

~~~text
-XX:ShenandoahGCHeuristics=static
-XX:ShenandoahGCHeuristics=compact
~~~

Những giá trị này là heuristics của các chế độ/đời Shenandoah khác nhau, **không phải cấu hình khuyến nghị cho Generational Shenandoah JDK 25–27**. Theo tài liệu `java` JDK 27, khi `ShenandoahGCMode=generational`, **chỉ `adaptive` được hỗ trợ**. Mặc định đã là `adaptive`, nên cách an toàn là **không chỉ định heuristic** nếu không có nhu cầu đo đạc đặc biệt.

~~~shell
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -XX:ShenandoahGCHeuristics=adaptive \
     -Xmx512m -jar your-app.jar
~~~

Đoạn trên minh họa giá trị hợp lệ; **không cần** thêm `ShenandoahGCHeuristics=adaptive` nếu dùng mặc định.

**Ưu tiên thay đổi theo thứ tự:**

1. Xác nhận build hỗ trợ collector.
2. Chọn mode tường minh.
3. Đo với cấu hình heap phù hợp và **heuristics mặc định**.
4. Phân tích GC logs, số lần thiếu headroom, promotion và p95/p99.
5. Chỉ chỉnh các VM options có tài liệu cho đúng JDK/build, mỗi lần thay một biến.

Một số cờ `Shenandoah*` nội bộ từng dùng ở bản thử nghiệm hoặc bản downstream có thể đổi tên, đổi mặc định hoặc bị xóa. Không sao chép nguyên bộ cờ của JDK 21/23 vào JDK 27 mà không xem `-XX:+PrintFlagsFinal` và tài liệu vendor.

## 12. So sánh với ZGC và tránh nhầm phiên bản

Generational Shenandoah **không phải** Generational ZGC. Hai collector đều ưu tiên pause thấp nhưng có thuật toán/đánh đổi và vòng đời cấu hình khác nhau.

| Collector | Cờ chọn trên JDK thích hợp | Lưu ý |
|---|---|---|
| G1 | `-XX:+UseG1GC` | Collector phổ biến, có GC thế hệ, nhiều pha dừng ngắn. |
| ZGC (JDK 24+) | `-XX:+UseZGC` | JEP 490 đã **loại non-generational mode** từ JDK 24; không thêm cờ `-XX:+ZGenerational` cũ. |
| Shenandoah một thế hệ (JDK 24–27) | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb` | Mode `satb` vẫn được tài liệu JDK 27 mô tả là mặc định. |
| **Generational Shenandoah** | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` | Experimental trong 24, product từ 25; cần build có Shenandoah. |

Không có **một collector tốt nhất cho mọi workload**. Nếu ứng dụng đáp ứng được p95/p99 latency và throughput với G1 mặc định, không cần đổi chỉ vì có collector mới. Khi mục tiêu là pause thấp ở heap lớn, thử Shenandoah và ZGC trên **cùng application load** với môi trường, sizing và các chỉ số được định nghĩa trước.

## 13. Triển khai an toàn trong CI/CD và container

### 13.1. Preflight là bắt buộc

Một quy trình deploy nên ghi lại:

- `java --version` và `java -XshowSettings:properties -version` để biết build/vendor.
- Bộ JVM flags cuối cùng **sau khi tính cả** `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, container entrypoint và Helm manifest.
- Kết quả smoke test thử khởi động với **cả `UseShenandoahGC` và `ShenandoahGCMode=generational`**.
- Log collector/mode đã được JVM chấp nhận.
- Bản JAR/container image, heap size, CPU và memory limits.

**Chỉ khi preflight thành công** mới bật cho môi trường staging hoặc production. Nếu collector không có, pipeline nên báo rõ lỗi hoặc dùng fallback đã được thiết kế trước (ví dụ G1) — **không âm thầm thêm cờ mới rồi bỏ qua việc JVM không khởi động**.

### 13.2. Tách cấu hình theo JDK

Một ví dụ cấu hình khái niệm cho script triển khai:

~~~text
Java 24 + Shenandoah-supported build:
  -XX:+UnlockExperimentalVMOptions
  -XX:+UseShenandoahGC
  -XX:ShenandoahGCMode=generational

Java 25 / 26 / 27 + Shenandoah-supported build:
  -XX:+UseShenandoahGC
  -XX:ShenandoahGCMode=generational

Build không hỗ trợ:
  Không gắn các cờ Shenandoah; dùng collector đã được chọn,
  hoặc chuyển sang JDK distribution đã xác minh hỗ trợ.
~~~

Đây là **mẫu vận hành**, không phải đoạn mã shell thực thi. Nếu sử dụng Java 25 LTS, chọn các bản update có security patches và hỗ trợ từ vendor; JDK 24 là một bản non-LTS và **chế độ experimental không phải cấu hình ưu tiên để vận hành lâu dài**.

### 13.3. Bộ đo A/B trong staging

~~~mermaid
flowchart TD
    A["Kiểm tra vendor, JVM build, flags"] --> B{"Có Shenandoah?"}
    B -->|"Không"| C["Dùng collector hỗ trợ / chọn build khác"]
    B -->|"Có"| D["Chạy baseline G1"]
    D --> E["Chạy Shenandoah satb"]
    E --> F["Chạy Generational Shenandoah"]
    F --> G["So output, throughput, p95/p99,<br/>GC pauses, RSS, CPU, fallback"]
    G --> H{"Đạt tiêu chí chấp nhận?"}
    H -->|"Không"| I["Giữ baseline; phân tích logs"]
    H -->|"Có"| J["Canary → theo dõi → mở rộng"]
~~~

**Không trộn nhiều bản JVM cùng lúc:** Khi so sánh mode, giữ JDK cố định. Khi đánh giá nâng JDK 24 → 25, tạo một thí nghiệm riêng vì JEP 521 và nhiều thay đổi HotSpot khác có thể ảnh hưởng kết quả.

### 13.4. Rollback

Nếu p99 latency tăng, CPU GC cao, có degenerated/full GC thường xuyên hoặc xảy ra OOM:

- Rollback sang **cặp JVM version + cấu hình** đã kiểm thử.
- Nếu dùng Shenandoah vẫn muốn giữ collector, thử đổi về `-XX:ShenandoahGCMode=satb` trên JDK 24–27 sau khi xác minh tương thích.
- Hoặc trở lại G1/collector baseline.
- Giữ GC logs và metric của phiên thử nghiệm để điều tra, không chỉ “tăng heap” theo cảm tính.

**Lưu ý tương lai:** JEP 535 nhắm JDK 28 chuyển Shenandoah sang generational mặc định và chuẩn bị deprecate chế độ non-generational. Vì thế **không dựa vào `satb` làm lựa chọn rollback mãi mãi**; phải kiểm tra lại khi dự án chuyển sang JDK 28+ sau khi bản đó được phát hành.

## 14. Bảng xử lý sự cố

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
|---|---|---|
| `Shenandoah GC is not supported in this VM` | JDK build/OS/architecture không tích hợp Shenandoah | Chọn phân phối đã xác minh, kiểm tra phiên bản/kiến trúc. |
| `Unrecognized VM option 'UseShenandoahGC'` | Flag không tồn tại trong build hoặc runtime không phải HotSpot hỗ trợ | Kiểm tra `java --version`, `java.vm.name`, thử bằng build khác. |
| `experimental options not unlocked` (JDK 24) | Thiếu `-XX:+UnlockExperimentalVMOptions` | Thêm trước `-XX:ShenandoahGCMode=generational`. |
| JVM khởi động được nhưng chỉ thấy satb | Chỉ bật `UseShenandoahGC`, thiếu cờ mode | Ghi rõ `-XX:ShenandoahGCMode=generational`. |
| Chạy `-version` không có dòng Young GC | `-version` không cấp phát workload đủ lớn | Chạy chương trình cấp phát/GC log; xem flags. |
| `ShenandoahGCHeuristics=static` bị từ chối | Với generational chỉ hỗ trợ adaptive | Bỏ cờ heuristic hoặc dùng `adaptive`. |
| VM báo nhiều collector được chọn | Có `UseG1GC`/`UseZGC` trong env/script khác | Chuẩn hóa launch options; chỉ chọn một collector. |
| Pause thấp nhưng throughput giảm | Concurrent GC/barrier tiêu thụ CPU | Đo GC CPU, ứng dụng CPU, allocation rate, cân nhắc sizing/collector khác. |
| Log có Degenerated/Full GC | Thiếu heap headroom, allocation spike, promotion pressure | Phân tích logs, tăng headroom có kiểm soát, giảm retention/allocations. |
| RSS cao dù `-Xmx` cố định | Native memory, metaspace, stacks, code cache, memory commit | Đo cả process/container memory; không coi `-Xmx` là RSS limit. |
| Container không khởi chạy sau đổi image | Image mới dùng vendor JDK không có collector | Bổ sung smoke test collector vào CI của chính runtime image. |
| Kết quả benchmark chênh lớn qua các lượt | Nhiễu workload, JIT warm-up, OS/CPU quota/GC logs | Lặp đủ lượt, giữ điều kiện giống nhau, báo median/P95/p99. |

## 15. Các bài tập thực hành

1. **Kiểm tra thực tế:** Chạy `java --version` rồi thử `-XX:+UseShenandoahGC -Xlog:gc=info -version`. Ghi chính xác JVM và kết quả hỗ trợ, không suy đoán từ vendor name.
2. **Cờ JDK 24:** Viết lệnh bật generational mode có `-XX:+UnlockExperimentalVMOptions` và giải thích vì sao JDK 25 không cần cờ này.
3. **Phân biệt satb/generational:** Chỉ bật `UseShenandoahGC` trên JDK 27 có hỗ trợ. Vì sao lệnh này chưa chứng minh đang chạy generational?
4. **Kiểm tra bằng VM flags:** Dùng `-XX:+PrintFlagsFinal` để tìm collector/mode và đối chiếu với GC initialization log.
5. **Load và GC:** Chạy `ShenandoahWorkload` với `-Xms256m -Xmx256m`, quan sát GC log. Phân loại dòng liên quan young/concurrent/old và những lần fallback nếu có.
6. **A/B công bằng:** Trên cùng JDK và cùng workload, đo G1, Shenandoah satb và generational. Giải thích tại sao không thể so khi heap size khác nhau.
7. **Heuristics:** Thử `ShenandoahGCHeuristics=static` với generational trên một môi trường **test**, ghi lại lỗi (nếu có), khôi phục `adaptive` mặc định.
8. **Đánh giá p99:** Giả sử generational làm throughput tăng nhẹ nhưng p99 latency tăng đáng kể. Hãy quyết định dựa trên SLA thay vì tuyên bố “generational luôn tốt”.
9. **Khả năng hỗ trợ:** Một image production dùng Oracle JDK không có Shenandoah, trong khi laptop dùng Red Hat OpenJDK. Viết checklist bảo đảm CI và production không âm thầm khác collector.
10. **Nâng JDK:** Giải thích JEP 404 trong Java 24, JEP 521 trong Java 25 và vì sao JEP 535 (nhắm Java 28) **không** làm thay đổi mặc định của JDK 27.

**Tiêu chí hoàn thành:** Bạn biết cách **kiểm tra collector thật sự tồn tại**, bật đúng **Generational Shenandoah** theo phiên bản và **xác minh mode/hiệu năng** trên workload; không nhầm experimental của JDK 24 với product feature JDK 25 hoặc default dự kiến trong tương lai.

## 16. Tài liệu tham khảo

1. OpenJDK, [JEP 404: Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404) — JDK 24; lý do, mô hình young/old và trạng thái experimental.
2. OpenJDK, [JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521) — chuyển thành product feature từ JDK 25, vẫn chọn mode tường minh.
3. OpenJDK, [JEP 535: Shenandoah GC — Generational Mode by Default](https://openjdk.org/jeps/535) — **hướng đổi default nhắm JDK 28**, không phải trạng thái của JDK 24–27.
4. Oracle, [`java` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — các cờ `UseShenandoahGC`, `ShenandoahGCMode=satb/generational` và `ShenandoahGCHeuristics=adaptive`.
5. Oracle, [`java` Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — tùy chọn HotSpot theo bản phát hành sau khi JEP 521 được tích hợp.
6. Red Hat, [Release Notes for Red Hat Build of OpenJDK 25](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features) — xác nhận JDK 24 cần unlock experimental và JDK 25 hỗ trợ Generational Shenandoah.
7. OpenJDK Wiki, [Shenandoah GC](https://wiki.openjdk.org/display/shenandoah/Main) — thông tin collector và **tình trạng tích hợp tùy vendor**.
8. Oracle, [`jcmd` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — `VM.flags`, `GC.heap_info` và các lệnh chẩn đoán.
9. Oracle, [`java` Unified Logging — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework) — `-Xlog:gc*` và tùy chọn xoay vòng log.
10. Oracle, [Java Flight Recorder — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html) — công cụ `jfr summary`, `jfr print` dùng khi chẩn đoán collector.

> **Kết luận:** Với **bản phân phối có Shenandoah**, JDK 24 dùng **`UnlockExperimentalVMOptions + UseShenandoahGC + ShenandoahGCMode=generational`**; JDK 25–27 dùng **hai cờ cuối**. Nếu không hỗ trợ collector, đừng ép cấu hình. Trước khi đưa vào production, phải xác nhận **đúng mode**, chạy A/B trên cùng JDK/heap và đánh giá p95/p99, throughput, GC CPU, young/old cycles cùng rủi ro **degenerated/full GC**.
