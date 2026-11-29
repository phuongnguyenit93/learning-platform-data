# Young generation, old generation và chu kỳ thu gom đồng thời

## 1. Mục tiêu: hiểu Generational Shenandoah mà không nhầm với GC khác

**Shenandoah** là garbage collector (GC) của HotSpot hướng tới **thời gian tạm dừng ứng dụng ngắn**. Nó thực hiện những công việc tốn thời gian như đánh dấu (*marking*), di chuyển đối tượng (*evacuation*) và cập nhật tham chiếu chủ yếu **đồng thời** với các thread ứng dụng (*mutator threads*), thay vì dồn tất cả vào một đợt dừng thế giới dài.

**Generational Shenandoah** kết hợp mô hình thu gom đồng thời đó với việc chia heap thành **young generation** và **old generation**. Nhờ vậy JVM có thể thu gom các đối tượng mới thường chết sớm mà không phải luôn duyệt toàn bộ tập đối tượng sống lâu. Mục tiêu của JEP 404 và JEP 521 là cải thiện **sustainable throughput**, khả năng đối phó đột biến cấp phát và hiệu quả sử dụng bộ nhớ, trong khi vẫn giữ đặc tính **low-pause** của Shenandoah.

Bài thuộc chương **Generational Shenandoah** trong module `JAVA_VERSION_JAVA24`. Các câu hỏi chính:

1. Đối tượng đi vào young generation như thế nào, khi nào được giữ lại hoặc chuyển sang old generation?
2. Young collection, old marking, mixed collection và global collection khác nhau ở đâu?
3. Vì sao GC concurrent vẫn cần các safepoint/pause ngắn, và khi nào có thể phải fallback sang *degenerated* hoặc *Full GC*?
4. Làm sao bật đúng chế độ trên JDK 24, đọc GC log và kiểm thử bằng workload lặp lại?

### Trạng thái theo phiên bản — cập nhật tháng 11/2026

| Phiên bản JDK | Trạng thái | Cách chọn generational Shenandoah |
| --- | --- | --- |
| **Java 24** | **JEP 404 – Experimental** | `-XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **Java 25** | **JEP 521 – Product feature** | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational`; **không cần** unlock experimental |
| **Java 26–27** | Chế độ generational vẫn được duy trì | Chọn `ShenandoahGCMode=generational`; ở các JDK này chế độ mặc định khi bật Shenandoah vẫn là **`satb`** (single-generation) |
| **Java 28 (chưa phải bản GA tại thời điểm 11/2026)** | **JEP 535 – targeted**, dự kiến đưa generational thành mặc định | **Không coi kế hoạch này là hành vi hiện hành của Java 24–27** |

**Quan trọng về phân phối JDK:** Shenandoah **không được đóng gói trong mọi bản JDK**. OpenJDK có nhiều bản phân phối hỗ trợ (Red Hat, Amazon Corretto, Azul Zulu, v.v.), trong khi các binary Oracle có lịch sử không kèm collector này. Trước khi thử, hãy kiểm tra chính binary `java` của vendor/kiến trúc đích. Nếu VM báo không nhận `UseShenandoahGC`, **đó có thể là giới hạn bản phân phối**, không phải lỗi cú pháp.

> **Nguyên tắc tránh kiến thức lỗi thời:** Java 24 đã qua chu kỳ cập nhật thông thường và là bản non-LTS. Khi phát triển mới, ưu tiên một bản JDK còn được hỗ trợ như Java 25 LTS, nhưng vẫn học đúng JEP 404 để hiểu thay đổi từ Java 24. Tránh dùng các flags tuning nội bộ của những bản thử nghiệm Shenandoah cũ như một bộ khuyến nghị chung cho JDK hiện hành.

## 2. Vì sao tách young và old?

Generational collectors dựa trên **weak generational hypothesis**: phần lớn đối tượng chết khá sớm, còn những đối tượng sống qua nhiều vòng thu gom thường tồn tại lâu hơn.

Xét một dịch vụ HTTP:

- Tại mỗi request, ứng dụng tạo một số DTO, chuỗi trung gian, builder và mảng đệm, phần lớn không còn được tham chiếu khi request kết thúc.
- Một tập cache, session, cấu hình, các object singleton và cấu trúc dữ liệu chính vẫn sống qua nhiều request.
- Nếu GC luôn đánh dấu toàn bộ heap mỗi lần muốn thu hồi rác ngắn hạn, nó phải xử lý lặp đi lặp lại rất nhiều object sống lâu.

Generational Shenandoah tổ chức heap thành hai miền logic:

```text
                    JAVA HEAP — Shenandoah generational
┌────────────────────────────────────────────────────┐
│ YOUNG GENERATION                                   │
│  Đối tượng mới, thường chết nhanh                  │
│  ┌────────┐  ┌────────┐  ┌────────┐                │
│  │ mới    │  │ còn sống│ │ mới    │                │
│  └────────┘  └────────┘  └────────┘                │
│                   │                                │
│                   │ sống qua các chu kỳ, promotion │
│                   ▼                                │
├────────────────────────────────────────────────────┤
│ OLD GENERATION                                     │
│  Cache, object sống lâu, object đã được promote    │
│  ┌──────────────┐   ┌───────────────────┐          │
│  │ dữ liệu sống│   │ object đã hết dùng│          │
│  └──────────────┘   └───────────────────┘          │
└────────────────────────────────────────────────────┘
```

Đây là **sơ đồ logic**, không phải quy định heap phải có hai dải địa chỉ cố định hoặc phân chia đúng mô hình Eden + hai survivor spaces của Serial/G1. Shenandoah là **region-based collector**; các vùng có thể được gán vai trò young/old và kích thước được điều chỉnh theo tình hình.

| Khía cạnh | Young generation | Old generation |
| --- | --- | --- |
| Loại đối tượng điển hình | Vừa tạo, sống ngắn | Sống lâu, đã được promote hoặc được bố trí ở old theo chính sách JVM |
| Động cơ thu gom | Nhiều object chết nhanh, cần thu hồi không gian cấp phát | Dữ liệu sống lâu có thể trở thành rác; cần giải phóng các vùng cũ |
| Tần suất | Thường **cao hơn** khi allocation rate cao | Thường **ít hơn**, tùy áp lực và lượng dữ liệu sống |
| Công việc quan trọng | Đánh dấu object young còn sống, di chuyển/thu hồi, promote | Đánh dấu old đang sống, lựa chọn old regions, thu hồi thông qua các pha thích hợp |
| Có chạy đồng thời với ứng dụng? | **Có**, trong các pha concurrent của Shenandoah | **Có**, đặc biệt old marking; việc di chuyển old thường gắn với mixed collections |
| Có bảo đảm dừng GC cực ngắn tuyệt đối? | Không | Không |

**Không coi “young = RAM của thread hiện tại” hoặc “old = dữ liệu vĩnh viễn”.** Cả hai là vùng quản lý của GC; một đối tượng ở old vẫn có thể trở thành rác bất cứ lúc nào, và một đối tượng young có thể sống qua nhiều lần young collection.

## 3. Cấp phát, tuổi đối tượng và promotion

### 3.1. Đối tượng mới được cấp phát

Trong trường hợp thông thường, đối tượng mới được phân bổ trong young generation, có thể thông qua **TLAB** (*Thread-Local Allocation Buffer*) để giảm đồng bộ khi cấp phát. Một số đối tượng lớn hoặc trường hợp đặc biệt có đường xử lý riêng theo JVM/heap, vì vậy không dùng quy tắc “mọi `new` đều chắc chắn vào young” để suy ra layout trong mọi trường hợp.

```java
byte[] requestBuffer = new byte[4 * 1024];
// Tạo một mảng trong lúc xử lý yêu cầu;
// nơi cấp phát thực tế do JVM và collector quyết định.
```

### 3.2. Young collection xác định object còn sống

Một **young-only cycle** chủ yếu xử lý object của young generation. Nó phải bắt đầu từ tập tham chiếu có thể giữ các object young sống: stack/local variables của thread, static roots và cả tham chiếu xuất phát từ **old sang young**. Những object young không còn reachable có thể được thu hồi.

Nếu đối tượng vẫn sống, GC có thể **di chuyển trong young** hoặc **promote lên old**, tùy tuổi, áp lực bộ nhớ và thuật toán adaptive hiện hành. Không phải mọi object sống sau *một* young GC đều bị promote ngay; cũng không có một ngưỡng tuổi cố định mang tính hợp đồng của Java.

### 3.3. Old không phải vùng “không bao giờ thu gom”

Sau nhiều request, một đối tượng đã promote có thể không còn người tham chiếu:

```java
// Giả sử cache đã chứa object đủ lâu để được promote.
cache.remove(cacheKey);
// Object có thể trở thành garbage nếu không còn reference nào khác.
```

Object đó cần các chu kỳ xử lý **old generation** để thu hồi. Vì vậy generational mode còn cần các đợt **old marking** và cơ chế chọn/di chuyển old regions; nếu chỉ chạy young collection mãi, old sẽ dần chứa rác không được giải phóng.

## 4. Old → young reference và remembered set

Một khó khăn của generational GC: không thể chỉ đọc tham chiếu từ các object **young** khi thu gom young.

```java
final class Registry {
    Object currentRequest;
}

// Registry có thể đã tồn tại đủ lâu và nằm ở old generation:
Registry registry = ...;
// Một object mới thuộc young được tham chiếu từ object old:
registry.currentRequest = new byte[1024];
```

Đây là đoạn **minh họa trong thân phương thức**, không phải chương trình độc lập; `registry` phải là đối tượng đang tồn tại và có trường `currentRequest`.

Nếu young GC chỉ quét local stack hoặc các object trong young, nó có thể bỏ sót object young được giữ sống **chỉ bởi một old object**. Generational Shenandoah dùng **remembered set / card-table-based tracking** và các **write barriers** để theo dõi những vùng tham chiếu *old → young* có thể cần kiểm tra.

```text
Old object (sống lâu)
┌───────────────────────────┐
│ Registry.currentRequest ──┼──────────────┐
└───────────────────────────┘              │
            ▲                              ▼
      card / remembered set          Young object
      ghi nhận nơi có thể           ┌────────────┐
      chứa old→young reference      │ byte[1024] │
                                    └────────────┘
```

**Tác dụng:** young cycle có thể xác định đúng các object young còn reachable mà **không phải quét lại toàn bộ old heap** ở mỗi lượt.

**Đánh đổi:** remembered set và barriers làm tăng chi phí ghi tham chiếu, bộ nhớ phụ trợ và việc xử lý card. Với workload cập nhật nhiều tham chiếu từ object sống lâu tới object mới, overhead có thể đáng kể. Do đó generational mode **không mặc định nhanh hơn** ở mọi ứng dụng; lợi ích phụ thuộc tỷ lệ allocation, tỷ lệ sống và mô hình tham chiếu.

Trong Shenandoah, còn có **SATB** (*snapshot-at-the-beginning*) và các barriers giúp duy trì tính nhất quán của marking trong khi mutator thay đổi object graph. Đừng nhầm **card/remembered set** (theo dõi tham chiếu liên thế hệ) với **SATB marking barrier** (bảo toàn reachability khi concurrent marking). Cơ chế cụ thể có thể điều chỉnh giữa các bản HotSpot.

## 5. Chu kỳ thu gom đồng thời: các cấp độ khác nhau

### 5.1. “Concurrent” không đồng nghĩa “không có pause”

Một đợt Shenandoah collection thường có:

1. **Pause ngắn để thiết lập trạng thái** (*initial marking / root processing*, tùy loại chu kỳ).
2. **Concurrent marking**: xác định các object còn sống trong khi ứng dụng vẫn chạy.
3. **Pause ngắn hoàn tất/đồng bộ một số dữ liệu** (*final marking*, các pha chuyển trạng thái).
4. **Concurrent evacuation**: di chuyển các object được chọn nhằm thu hồi vùng, cùng cơ chế sửa tham chiếu an toàn.
5. **Concurrent reference updates / cleanup**, tùy cách triển khai, giải phóng vùng không còn cần thiết.

Tên/chi tiết từng pha **không phải API Java SE**, và có thể khác giữa Java 24, 25, 26 và 27. GC logs là nguồn xác nhận thực tế cho build JVM cụ thể.

```text
Thời gian ─────────────────────────────────────────────────►

Mutator:    chạy ──▌pause▐──── chạy ──▌pause▐──── chạy ────
GC worker:         init ─ concurrent mark ─ evacuation ─ update

Các khoảng ▌pause▐: ngắn nếu collector có đủ tài nguyên
Các pha concurrent: GC vẫn sử dụng CPU/băng thông cùng với app
```

**Low pause không miễn phí:** GC chạy cùng lúc với ứng dụng và tiêu thụ CPU, memory bandwidth, bộ nhớ dự phòng cho các object đang được di chuyển. Nếu heap quá chật hoặc allocation rate vượt tốc độ GC, collector có thể phải dùng cơ chế fallback dài hơn.

### 5.2. Young-only collection

Một **young collection** tập trung giải phóng những object vừa cấp phát:

- Chọn các young regions có thể thu hồi/di chuyển.
- Tính reachable của object young từ roots và các old → young references được ghi trong remembered set.
- Đánh dấu và di chuyển object cần giữ; object sống lâu có thể được **promote** sang old.
- Hoàn thành cập nhật tham chiếu và thu hồi không gian của vùng cũ.

Các công đoạn chủ chốt được triển khai **concurrently** với mutator; các đoạn đồng bộ/safepoint vẫn tồn tại. Young GC **không có nhiệm vụ thu hồi mọi object rác trong old**.

### 5.3. Old-generation concurrent marking

Old generation cũng có chu trình chuẩn bị riêng:

- Khi áp lực old/điều kiện heuristic phù hợp, collector khởi tạo và thực hiện **concurrent old marking**, xác định những object old đang sống.
- Old marking có thể **xen kẽ với young collections**; tùy phiên bản/heuristics, young GC có thể tạm ngắt công việc old marking để đáp ứng nhu cầu cấp phát gấp.
- Sau khi có thông tin sống/chết, JVM lựa chọn các old regions đủ điều kiện để thu hồi/di chuyển.

**Đừng tưởng “old GC” lúc nào cũng là một Full GC stop-the-world**. Phần đánh dấu old có thể chạy đồng thời. Đồng thời, không nên mô tả old marking như một đợt đã tự di chuyển và thu hồi **toàn bộ** old regions; việc reclaim có thể được thực hiện theo các pha/cycles tiếp theo.

### 5.4. Mixed collections và global collections

Trong generational Shenandoah có thể xuất hiện các loại chu kỳ sau:

| Loại chu kỳ | Mục tiêu | Cách hiểu đúng |
| --- | --- | --- |
| **Young-only** | Thu hồi dữ liệu young chết sớm | Tập trung young; có thể promote object còn sống. |
| **Concurrent old mark** | Xác định old objects đang sống và old regions có thể thu hồi | Công việc old chạy cùng ứng dụng, có thể xen kẽ young. |
| **Mixed** | Thu hồi/evacuate **young cùng một số old regions** đã được chọn | Không có nghĩa bắt buộc xử lý hết mọi old region trong một lượt. |
| **Global** | Xử lý toàn heap khi heuristic/điều kiện yêu cầu, thay vì chỉ young | Vẫn có thể gồm **pha concurrent**, không đồng nghĩa với Full GC. |
| **Degenerated GC** | Collector không thể tiếp tục một số pha concurrent kịp lúc | Đường fallback với **stop-the-world** đáng kể hơn. |
| **Full GC** | Thu gom toàn heap như biện pháp cuối khi sức ép lớn/GC không tiến triển | Có thể tạo **pause dài**, cần điều tra và tránh trong tình huống vận hành ổn định. |

**Không dùng “global = full = old” như ba từ đồng nghĩa**. Đây là những cơ chế với điều kiện kích hoạt và mức độ đồng thời khác nhau.

```text
Young allocations ──────► Young GC ───────────────────────┐
     │                       │                           │
     │                   survivors                       │
     │                       ▼                           │
     └──────────────────► Promotion ─► Old generation     │
                                           │              │
                                concurrent old marking   │
                                           │              │
                                           ▼              │
                                    old candidates       │
                                           │              │
                                           ▼              │
                                     Mixed cycles ◄───────┘

Nếu áp lực heap vượt khả năng concurrent GC:
                      Degenerated / Full GC (fallback)
```

Sơ đồ giản lược diễn tả **luồng ý tưởng**, không quy định lịch trình GC luôn xuất hiện theo đúng một thứ tự cứng. Chẳng hạn, một **global cycle** có thể thay thế một chu kỳ khác theo quyết định của heuristics.

## 6. Bật chế độ đúng phiên bản và kiểm tra JVM hỗ trợ

### 6.1. Kiểm tra trước khi chạy

```bash
java -version
javac -version
java -XX:+UseShenandoahGC -version
```

Với bản JDK có Shenandoah, lệnh cuối thường chạy được và in phiên bản. Nếu báo **`Unrecognized VM option 'UseShenandoahGC'`** hoặc **`Shenandoah GC is not supported`**, hãy kiểm tra vendor, OS, architecture và thông tin build; **không khắc phục bằng `--enable-preview`**.

**Lệnh Java 24** (cần experimental unlock):

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -version
```

**Lệnh Java 25/26/27** với JDK hỗ trợ Shenandoah:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -version
```

Đây là **HotSpot VM flags**, không phải tùy chọn chuẩn được mọi JVM triển khai. Đặt chúng **trước** tên main class hoặc `-jar`. Trên PowerShell, viết lệnh trên một dòng thay vì dùng `\` để nối dòng.

### 6.2. Chế độ mặc định của Shenandoah khác chế độ generational

Tính đến **Java 27**, chỉ bật:

```bash
java -XX:+UseShenandoahGC -version
```

**không bảo đảm** dùng generational. Ở các bản hiện hành, chế độ mặc định **bên trong Shenandoah** vẫn là **`satb`**, tức **single-generation**; điều này khác với việc **G1 vẫn là collector mặc định của HotSpot** khi không chọn collector nào. Muốn so sánh có kiểm soát, đặt mode **tường minh** ở cả hai vế:

```bash
# Shenandoah non-generational (single-generation)
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb -version

# Shenandoah generational (Java 25+)
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -version
```

Với **Java 24**, thêm `-XX:+UnlockExperimentalVMOptions` trước mode generational. **JEP 535**, kế hoạch đổi mặc định sang generational cho **Java 28**, không phải tính năng đã phát hành trên Java 24–27 tại thời điểm bài viết.

### 6.3. Heuristics: giữ adaptive trước khi tinh chỉnh

`-XX:ShenandoahGCHeuristics=adaptive` là chính sách mặc định. Trong **generational mode**, tài liệu HotSpot hiện hành ghi **chỉ hỗ trợ heuristic `adaptive`**. Không lấy các ví dụ cũ về `ShenandoahGCHeuristics=static`, `compact` hoặc `passive` của chế độ khác để áp lên generational.

Giai đoạn đầu, ưu tiên điều chỉnh **giới hạn heap (`-Xmx`)** và đủ headroom để concurrent GC hoàn tất, thay vì ép hàng loạt cờ nội bộ về tỷ lệ young/old, tenuring hoặc số vùng dự phòng. Tùy chọn tinh chỉnh được hỗ trợ phụ thuộc JDK/build; phải đo và kiểm tra release notes trước khi đổi.

## 7. Demo Java độc lập tạo đối tượng sống ngắn và sống lâu

Ta cần một workload tạo lượng object mới liên tục nhưng **giữ một tập object sống lâu** để có cả young/old pressure. Tạo file **`GenerationalShenandoahDemo.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public class GenerationalShenandoahDemo {
    // Hai array gốc tồn tại suốt chương trình.
    private static volatile byte[][] longLived;
    private static volatile byte[][] oldToYoungRefs;

    // Lưu lô mới nhất để các mảng thật sự escape, tránh bài đo ảo.
    private static volatile byte[][] latestBatch;
    private static volatile long checksum;

    public static void main(String[] args) {
        int rounds = args.length == 0 ? 400 : Integer.parseInt(args[0]);
        if (rounds < 1 || rounds > 10_000) {
            throw new IllegalArgumentException("rounds must be 1..10000");
        }

        // Khoảng 8 MiB object sống lâu, chưa tính header/alignment.
        byte[][] retained = new byte[1024][];
        for (int i = 0; i < retained.length; i++) {
            retained[i] = new byte[8 * 1024];
            retained[i][0] = (byte) i;
        }
        longLived = retained;

        // Array gốc có thể trở thành old sau nhiều young cycles.
        oldToYoungRefs = new byte[512][];
        long localChecksum = 0;
        long started = System.nanoTime();

        for (int round = 0; round < rounds; round++) {
            // Mỗi vòng cấp phát khoảng 2 MiB mảng mới.
            byte[][] batch = new byte[256][];
            for (int i = 0; i < batch.length; i++) {
                byte[] block = new byte[8 * 1024];
                block[0] = (byte) ((round + i) & 127);
                batch[i] = block;
                localChecksum += block[0];
            }
            latestBatch = batch;

            // Reference được ghi vào array gốc sống lâu.
            // Sau khi gốc được promote, đây có thể là old -> young.
            oldToYoungRefs[round % oldToYoungRefs.length] =
                    new byte[4 * 1024];
        }

        checksum = localChecksum;
        double seconds = (System.nanoTime() - started) / 1e9;
        System.out.println("JDK = " + Runtime.version());
        System.out.println("rounds = " + rounds);
        System.out.println("retained arrays = " + longLived.length);
        System.out.println("latest batch arrays = " + latestBatch.length);
        System.out.println("checksum = " + checksum);
        System.out.printf("elapsed = %.3f s%n", seconds);

        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf("GC bean: %s, count=%d, time=%dms%n",
                    gc.getName(), gc.getCollectionCount(),
                    gc.getCollectionTime());
        }
    }
}
```

**Dự kiến:** 400 vòng tạo tối thiểu khoảng **800 MiB dữ liệu mảng tạm thời** cùng ~8 MiB dữ liệu giữ lâu và những reference cập nhật; tổng cấp phát thực còn gồm array gốc, object headers, v.v. Không đồng nghĩa 800 MiB cùng lúc phải nằm trong heap. Khi dùng heap `256m`, có thể quan sát nhiều chu kỳ GC, nhưng **số lượng/loại GC không cố định** vì phụ thuộc JIT, tốc độ máy, ergonomics và bản collector.

**Giới hạn của demo:** Đây là workload **khảo sát**, không phải JMH benchmark hay bằng chứng Shenandoah nhanh hơn G1. Việc dùng `volatile latestBatch` khiến các array thoát phạm vi tối ưu hóa thông thường, nhưng không yêu cầu tất cả lô cũ còn sống: thay reference sẽ làm lô trước có thể trở thành rác.

### 7.1. Biên dịch bằng JDK 24

```bash
javac --release 24 GenerationalShenandoahDemo.java
```

### 7.2. Chạy trên JDK 24: mode generational experimental

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=shen-gen-24.log:time,uptime,level,tags \
     GenerationalShenandoahDemo 400
```

### 7.3. Chạy đối chứng trên **cùng JDK 24**: single-generation

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=shen-satb-24.log:time,uptime,level,tags \
     GenerationalShenandoahDemo 400
```

**Lưu ý:** Trên HotSpot JDK 24, `satb` là mode single-generation, nên không cần experimental unlock riêng cho chế độ này. Nếu JDK vendor không có collector thì cả hai lượt sẽ không khởi chạy, không nên tự động đổi sang một GC khác mà vẫn đặt tên file log là `shen-...`.

### 7.4. Cùng bài đo trên JDK 25+ (tính năng product)

Biên dịch lại bằng compiler đúng phiên bản nếu cần, hoặc sử dụng class Java 24 tương thích trên runtime mới:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=shen-gen-25.log:time,uptime,level,tags \
     GenerationalShenandoahDemo 400
```

Tên file log là ví dụ khi **đang dùng JDK 25**; thay theo JDK thực tế và **kiểm tra `java -version`**. Trên Java 25+, **không yêu cầu** `-XX:+UnlockExperimentalVMOptions` cho `generational`.

### 7.5. Windows PowerShell: viết lệnh trên một dòng

```powershell
java -XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xms256m -Xmx256m "-Xlog:gc*:file=shen-gen-24.log:time,uptime,level,tags" GenerationalShenandoahDemo 400
```

Lệnh trên áp dụng cho **JDK 24 HotSpot có Shenandoah**. PowerShell **không dùng dấu `\` của Bash** để nối dòng. Nên kiểm tra log file được tạo và dòng nhận diện collector trước khi so sánh số liệu.

## 8. Đọc GC log để thấy young, old và concurrent phases

### 8.1. Bắt đầu từ thông tin cấu hình

Đọc `shen-gen-24.log` tìm thông báo khởi tạo Shenandoah, heap size, GC mode và số GC worker. Thông điệp cụ thể có thể khác nhau theo vendor/release. Không chỉ thấy chữ “Shenandoah” rồi kết luận đang ở generational: phải tìm **thông tin mode** và các dấu hiệu chu kỳ young/old.

Ngoài log, kiểm tra VM flag:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -XX:+PrintFlagsFinal -version
```

Tìm `UseShenandoahGC`, `ShenandoahGCMode` và các thông số heap. **`PrintFlagsFinal` hiển thị flag nhưng không thay thế việc quan sát GC log thực tế.**

### 8.2. Các nhóm sự kiện cần nhận diện

| Dấu hiệu trong log (ví dụ, tên tùy bản build) | Ý nghĩa cần kiểm chứng |
| --- | --- |
| `Young`, `Concurrent mark` hoặc các pha marking dành cho young | Collector đang xử lý object sống ngắn / young regions. |
| `Old`, `Concurrent old marking`, thông báo chọn old candidates | Bộ phận old đang đánh dấu/chọn vùng để thu hồi. |
| `Mixed`, `Evacuation` có young và old regions | Tập vùng thu hồi bao gồm một số old regions cùng young. |
| `Global` | Chu kỳ thu gom trên phạm vi heap rộng hơn young-only. |
| `Pause Init Mark` / `Pause Final Mark` và các safepoint tương tự | Các **đoạn dừng ngắn** vẫn tồn tại trong collector concurrent. |
| `Degenerated GC` hoặc `Full GC` | Collector phải fallback, cần xem nguyên nhân, độ dài pause và headroom. |
| `OutOfMemoryError` / allocation failure | Workload không được GC giải quyết kịp hoặc heap không đủ; cần điều tra, không chỉ đổi mode. |

**Không hard-code parser chỉ dựa vào một câu log** của một bản JDK. Khi định lượng, nên phân loại theo GC IDs, time/uptime, tags và thống kê GC từ công cụ hiểu log của đúng JDK đó.

### 8.3. Phân biệt GC pause và thời gian concurrent

Giả sử log có trình tự:

```text
[...][gc] GC(12) Pause Init Mark (Young) ...
[...][gc] GC(12) Concurrent Mark ...
[...][gc] GC(12) Pause Final Mark ...
[...][gc] GC(12) Concurrent Evacuation ...
[...][gc] GC(12) Concurrent Update References ...
```

**Đây chỉ là ví dụ minh họa**, không phải một đoạn log được đo bằng chương trình của bài; thứ tự và nhãn có thể thay đổi. Chỉ những dòng **Pause** đóng góp trực tiếp vào thời gian mutator bị dừng cho GC đó, trong khi pha `Concurrent` tiêu tốn CPU **chung với ứng dụng**.

Khi nhìn vào **tổng thời lượng của một GC cycle**, không nhầm cả khoảng concurrent work với **stop-the-world pause**. Đồng thời, chỉ nhìn pause mà bỏ qua **CPU dành cho concurrent worker** sẽ dễ đánh giá sai trade-off throughput.

## 9. Khi nào cycle đồng thời không kịp?

Shenandoah cần **heap headroom** để ứng dụng vẫn cấp phát trong khi GC đang đánh dấu và di chuyển. Rủi ro xảy ra khi:

- **Allocation rate** tăng đột ngột, young hết vùng trống trước khi collector kịp giải phóng.
- **Old occupancy / live set** quá cao, promote thất bại hoặc không đủ vùng để di chuyển.
- GC phải cạnh tranh CPU với ứng dụng và không kịp xử lý hết trước khi heap cạn.
- Workload có quá nhiều tham chiếu sống/old-to-young liên tục thay đổi, làm barriers và scan tốn kém.
- Container memory limit, CPU quota, vùng nhớ native hoặc tỉ lệ heap so với live set không phù hợp.

Khi đó HotSpot có thể dùng **degenerated GC** (hoàn tất công việc tại safepoint) hoặc **Full GC** (đường xử lý toàn heap dài hơn). Chúng không phải “bằng chứng Shenandoah không còn concurrent”, mà là **fallback khi tài nguyên/tiến độ không đáp ứng**.

**Hướng điều tra theo thứ tự:**

1. Xác nhận collector/mode đang bật, bản build và heap `-Xmx`.
2. Đọc log để xác định các chu kỳ young, mixed/old và lý do bị degenerated/full.
3. Quan sát **live set sau GC**, allocation rate, tốc độ promotion, old occupancy, GC CPU và mức free memory.
4. Kiểm tra tải đột biến, thread count, giới hạn CPU/memory container, request concurrency và batch sizes.
5. Tăng heap/headroom hoặc giảm đỉnh cấp phát **có kiểm soát**, chạy lại với cùng workload và ghi p95/p99.

**Không khuyến nghị** bật hàng loạt flag `Shenandoah*` nội bộ, thay heuristics thành `static` hoặc cố định young size khi chưa có bằng chứng. Các flag có thể thay đổi giữa những bản JDK và một số không hợp lệ cho generational mode.

## 10. Thiết kế phép so sánh đúng đắn

### 10.1. Ma trận A/B cần kiểm soát biến

| Thí nghiệm | JDK/GC | Lệnh chọn mode | Dữ liệu phải ghi |
| --- | --- | --- | --- |
| A | **Cùng JDK 24**, Shenandoah single-generation | `UseShenandoahGC + ShenandoahGCMode=satb` | Throughput, p95/p99, GC logs, heap, CPU |
| B | **Cùng JDK 24**, Generational Shenandoah | `UnlockExperimentalVMOptions + UseShenandoahGC + ShenandoahGCMode=generational` | Giống A; đánh giá khác biệt trong cùng JDK |
| C | **Cùng JDK 25**, Shenandoah single-generation | `UseShenandoahGC + ShenandoahGCMode=satb` | Baseline mới do VM/JIT/GC khác JDK 24 |
| D | **Cùng JDK 25**, Generational Shenandoah | `UseShenandoahGC + ShenandoahGCMode=generational` | So với C, không suy ngay từ B |
| E (bổ sung) | G1 cùng JDK/heap | `UseG1GC` | Đối chứng một collector khác, không dùng để kết luận chỉ do “generational” |

Giữ nguyên: artifact JAR/class, request mix, kích thước heap (`-Xms`/`-Xmx`), CPU limits, GC logging, thời gian warm-up, số lần đo, database/network backend và concurrency. **Không lấy một lần chạy ngắn làm benchmark production.**

### 10.2. Những chỉ số quan trọng

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Throughput** (req/s, operations/s) | Công việc hữu ích ứng dụng hoàn thành trên một đơn vị thời gian. |
| **p50, p95, p99 latency** | Độ trễ người dùng; cần xem tail latency chứ không chỉ trung bình. |
| **GC pause max, p95/p99, tổng pause** | Các khoảng dừng mutator; đừng cộng toàn bộ concurrent duration. |
| **GC CPU / GC overhead** | Tài nguyên CPU bị GC chiếm trong lúc ứng dụng chạy. |
| **Young / mixed / global cycle rate** | Tần suất các loại thu gom và hiệu quả chiến lược thế hệ. |
| **Old occupancy và promotion rate** | Có rác old tích tụ hoặc promotion vượt năng lực của collector không. |
| **Live heap sau GC và RSS** | Ứng dụng thực giữ bao nhiêu bộ nhớ; RSS còn gồm native memory. |
| **Degenerated/Full GC và allocation failure** | Dấu hiệu thiếu headroom hoặc GC không tiến triển kịp. |

Với chương trình demo chỉ báo `elapsed`, checksum và GC bean counts, **không có p95/p99 của HTTP service**; phải dùng một benchmark hoặc load test riêng (ví dụ JMH cho microbenchmark thích hợp, HTTP load generator cho ứng dụng thật), rồi kết hợp JFR/GC logs.

### 10.3. Kỳ vọng định tính, không hứa số liệu

Khi workload có nhiều object chết sớm, Generational Shenandoah **có thể** giảm công việc GC lặp lại trên old heap và cải thiện throughput/khả năng chịu đỉnh tải so với single-generation. Khi workload giữ phần lớn object lâu dài hoặc có nhiều cross-generational references, lợi ích có thể thấp hơn và remembered-set overhead đáng chú ý.

**Không có một tỷ lệ cải thiện cố định** trên mọi máy. Tối ưu GC là quyết định dựa trên dữ liệu, phải xét cả **tính sẵn sàng**, memory headroom, CPU và tail latency.

## 11. Lỗi thường gặp và phân biệt kiến thức đã lỗi thời

| Hiện tượng | Nguyên nhân | Khuyến nghị hiện hành |
| --- | --- | --- |
| `Unrecognized VM option 'UseShenandoahGC'` | Vendor/build không đóng gói Shenandoah hoặc JVM khác HotSpot | Xác nhận hỗ trợ từ nhà phân phối, dùng binary có Shenandoah. |
| `ShenandoahGCMode=generational` bị từ chối trên JDK 24 | Đây là chế độ **experimental** trong JEP 404 | Thêm `-XX:+UnlockExperimentalVMOptions` ở **JDK 24**. |
| JDK 25 yêu cầu experimental unlock theo tài liệu cũ | Đang áp hướng dẫn Java 24 cho JDK 25 | JEP 521 đã **productize**; trên JDK 25+ không cần unlock cho generational. |
| Chỉ bật `UseShenandoahGC` nhưng GC log là `satb` | Mặc định Shenandoah **single-generation** tới Java 27 | Thêm `-XX:ShenandoahGCMode=generational` khi muốn generational. |
| Dùng `ShenandoahGCHeuristics=static` trong generational | Chế độ generational chỉ hỗ trợ `adaptive` | Bỏ cấu hình này, giữ heuristic mặc định và đọc tài liệu JDK. |
| Nhìn thấy nhiều GC young và cho rằng old không bao giờ dọn | Old marking và mixed/global cycles chạy theo heuristic, có thể ít hơn | Xem đủ log, theo dõi old occupancy và promotion. |
| Coi `Global GC` là `Full GC` | Nhầm chu kỳ thu gom toàn heap concurrent với fallback STW | Phân biệt tag/phase `Global`, `Degenerated` và `Full`. |
| Phép đo chỉ có 1–2 giây và throughput không ổn định | JVM startup, JIT/GC warm-up, CPU throttling và random scheduling | Đo lâu hơn, nhiều lượt, giữ CPU/heap giống nhau. |
| Young GC thất bại, nhiều `Degenerated/Full GC` | Thiếu free regions/headroom, old áp lực, allocation spike | Phân tích nguyên nhân trong GC log, kiểm tra live set và tăng headroom hợp lý. |
| Chọn các tuning flags của bản thử nghiệm 2022 rồi copy lên 2026 | Tham số nội bộ có thể đổi/không được hỗ trợ | Chỉ dùng các flag đã xác minh trong bản JDK và benchmark thật. |
| Nói JDK 27 đã mặc định Generational Shenandoah | Nhầm **JEP 535 targeted JDK 28** với tính năng GA | Tới JDK 27 mặc định khi bật Shenandoah vẫn là `satb`; chọn generational tường minh. |
| Nhầm Generational Shenandoah với Generational ZGC | Hai collector khác nhau, cờ khác nhau | Không dùng `ZGenerational` để điều khiển Shenandoah; **`ZGenerational` đã bị loại trong JDK 24**. |

## 12. Bài tập và checklist áp dụng

### Bài tập

1. **Young vs old:** Một ứng dụng xử lý 10.000 request, mỗi request tạo một mảng rồi bỏ; đồng thời cache giữ 100.000 object. Vì sao có lợi khi young GC không cần đánh dấu lại toàn bộ cache ở mỗi vòng? **Vì nhiều object mới chết sớm**, xử lý young có thể thu hồi rác nhanh hơn so với quét mọi old object.
2. **Remembered set:** Một object thuộc old chứa reference tới object young. Nếu chỉ duyệt young heap để đánh dấu, rủi ro là gì? **Young object có thể bị coi là rác sai**; cần remembered set/barrier theo dõi old → young.
3. **Concurrent:** Tại sao một chu kỳ Shenandoah kéo dài 80 ms không có nghĩa ứng dụng bị stop-the-world 80 ms? **Vì phần lớn có thể là concurrent work**; pause thực xem riêng qua các event `Pause`.
4. **Promotion:** Object được promote sang old có phải tồn tại vĩnh viễn? **Không**; nếu unreachable, old marking/mixed/global collection có thể thu hồi sau đó.
5. **Version:** Ở Java 24 cần gì ngoài `-XX:+UseShenandoahGC` để bật generational? **`-XX:+UnlockExperimentalVMOptions` và `-XX:ShenandoahGCMode=generational`**. Trên Java 25 thì sao? Không cần unlock.
6. **Fallback:** Vì sao vẫn có Full GC dù dùng collector low-pause? **Vì concurrent GC có thể không kịp tiến độ hoặc không đủ vùng trống**, phải fallback và ứng dụng có thể bị dừng lâu.
7. **Default mode:** Vì sao `java -XX:+UseShenandoahGC ...` trên JDK 27 chưa đủ chứng minh là generational? Vì đến JDK 27 mặc định **`satb`**; JEP 535 mới targeted JDK 28.

### Checklist

- [ ] Xác nhận **vendor/binary JDK có Shenandoah**, không chỉ dựa vào số phiên bản.
- [ ] Phân biệt **Java 24 experimental JEP 404** với **Java 25+ product JEP 521**.
- [ ] Biết young, old, promotion và old → young remembered set.
- [ ] Phân biệt **young-only**, **concurrent old mark**, **mixed**, **global**, **degenerated** và **Full GC**.
- [ ] Hiểu low-pause không có nghĩa **zero pause** hoặc không có chi phí CPU.
- [ ] Dùng đúng mode `generational` và xác nhận bằng VM startup/log/flags.
- [ ] Giữ `adaptive` heuristics trước khi tinh chỉnh flags thuộc Shenandoah.
- [ ] Thu thập GC logs, live set, old occupancy, allocation/promotion và latency.
- [ ] So sánh trên **cùng JDK, cùng workload/heap**; kiểm tra nhiều lần.
- [ ] Không trình bày **JEP 535 JDK 28** như tính năng đã được phát hành ở JDK 27.

## Tài liệu chính thức và còn áp dụng

1. [OpenJDK — JEP 404: Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): xuất hiện ở Java 24, mô hình young/old, concurrent cycles, remembered sets và những rủi ro của bản experimental.
2. [OpenJDK — JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521): product feature từ Java 25, vẫn phải chọn chế độ generational tường minh.
3. [Oracle JDK 26 — The java Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): `UseShenandoahGC`, `ShenandoahGCMode=satb/generational`, `ShenandoahGCHeuristics=adaptive` và các tùy chọn GC.
4. [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): xác nhận single-generation `satb` vẫn là mặc định ở JDK 27.
5. [OpenJDK — JEP 535: Shenandoah GC: Generational Mode by Default](https://openjdk.org/jeps/535): **targeted JDK 28**, chưa phải thay đổi mặc định của các bản JDK GA đến tháng 11/2026.
6. [OpenJDK Wiki — Shenandoah GC](https://wiki.openjdk.org/display/shenandoah/Main): kiến trúc Shenandoah, hỗ trợ theo vendor/bản phân phối, tài liệu vận hành và logging.
7. [Red Hat — Release Notes for OpenJDK 25](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features): xác nhận chuyển từ experimental JDK 24 sang product JDK 25 và flag sử dụng.
8. [Oracle Java 24 — Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-collector-implementation.html): khái niệm về generation, allocation, aging, promotion và trade-off chung.
9. [Oracle Java 24 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): phân biệt ZGC đã hoạt động ở chế độ generational trong Java 24 với Generational Shenandoah; **G1** vẫn là GC mặc định khi không chọn collector.
