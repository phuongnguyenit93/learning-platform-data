# Đối chiếu chế độ generational và non-generational của Shenandoah trong JDK 24

## 1. Vấn đề cần giải quyết và mốc phiên bản

**Shenandoah** là garbage collector (GC) của HotSpot được thiết kế nhằm duy trì **thời gian dừng ứng dụng (stop-the-world pause) thấp**, bằng cách thực hiện phần lớn công việc đánh dấu và di chuyển đối tượng **đồng thời với các application threads**. Shenandoah truyền thống dùng **một thế hệ (non-generational)**; từ Java 24, dự án bổ sung **generational mode** để xử lý hợp lý hơn thực tế rằng phần lớn đối tượng Java được tạo ra sẽ chết sớm.

Bài thuộc chương **Generational Shenandoah** của module **JAVA_VERSION_JAVA24**, tập trung vào đề bài **“Đối chiếu chế độ generational và non-generational của Shenandoah trong JDK 24”**. Ta cần phân biệt thuật toán, đặc điểm workload, tùy chọn JVM, logging, cách benchmark và hướng nâng cấp — đặc biệt tránh sử dụng lại những hướng dẫn chỉ còn đúng với bản thử nghiệm.

> **Trạng thái cập nhật ngày 29/11/2026:** **JEP 404** đưa Generational Shenandoah vào **JDK 24 dưới dạng tính năng JVM experimental**, không phải preview language feature. **JEP 521** chuẩn hóa nó thành **product feature có thể bật tùy chọn từ JDK 25**. **Trên JDK 25–27, chế độ mặc định *bên trong Shenandoah* vẫn là non-generational `satb`**; muốn generational phải chọn `-XX:ShenandoahGCMode=generational`. **JEP 535 đã được tích hợp vào nhánh JDK 28 ngày 16/11/2026** để chuyển mặc định của Shenandoah sang generational và deprecate non-generational, **nhưng JDK 28 chưa phát hành GA** tại thời điểm này. Vì vậy, khi triển khai mới, nên đánh giá generational **product mode của JDK còn được hỗ trợ**, không dùng chế độ experimental Java 24 như mặc định production.

| Release | Trạng thái generational mode | Mặc định khi đã chọn Shenandoah | Lệnh chọn generational trên HotSpot hỗ trợ |
| --- | --- | --- | --- |
| **JDK 24** | **JEP 404 — Experimental** | `satb` (non-generational) | `-XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **JDK 25** | **JEP 521 — Product feature** | `satb` | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **JDK 26–27** | Product feature | `satb` | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **JDK 28 — đang phát triển** | **JEP 535 đã tích hợp** | **Dự kiến `generational`** | `-XX:+UseShenandoahGC` dự kiến đủ để chọn generational; kiểm tra trên bản build thực tế khi sử dụng |

**Phân biệt hai loại “mặc định”:** `ShenandoahGCMode` là chế độ **khi đã bật collector Shenandoah**. **JEP 535 không biến Shenandoah thành GC mặc định của toàn JVM**. Ở nhiều môi trường, HotSpot chọn G1 nếu người vận hành không chỉ định collector; cần kiểm tra **bản phân phối và version thực tế**.

Nguồn chuẩn: [JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404), [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521), [JEP 535 — Shenandoah GC: Generational Mode by Default](https://openjdk.org/jeps/535), [Oracle `java` manual JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html), [Oracle `java` manual JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **non-generational SATB** và **generational Shenandoah** khác nhau ở tổ chức heap và phạm vi GC.
2. Nêu rõ **ưu điểm, chi phí** của young/old generations, promotion và remembered sets trong workload thực tế.
3. Sử dụng đúng flags **JDK 24 experimental** và **JDK 25–27 product** để chọn chế độ, không nhầm với ZGC hay preview.
4. Đo lường **GC pauses, throughput, GC CPU, allocation, heap footprint, degenerated/full GC** và latency tail theo cùng một workload.
5. Quyết định có nên chuyển sang generational khi nâng cấp JDK, nhận diện thay đổi mặc định của JDK 28 đang phát triển và tránh dựa trên mẹo tuning cũ.

## 2. Nền tảng chung: Shenandoah là GC đồng thời, không phải GC “không bao giờ dừng”

Ở cả hai chế độ, Shenandoah cố gắng làm phần lớn công việc **concurrently**:

- **Marking:** xác định đối tượng còn sống; áp dụng cơ chế đánh dấu *snapshot-at-the-beginning* (SATB) phù hợp với marking barriers.
- **Evacuation / compaction:** chuyển đối tượng sống khỏi các vùng cần thu gom để có thể thu hồi vùng nhớ; thực hiện phần lớn công việc đồng thời với chương trình.
- **Update references:** điều chỉnh tham chiếu để phù hợp vị trí đối tượng mới, với sự hỗ trợ từ JVM barriers và thuật toán collector.
- **Safepoint/stop-the-world phases:** vẫn tồn tại những khoảng dừng ngắn để phối hợp các bước GC. Trong tình huống heap thiếu headroom nghiêm trọng, collector có thể phải xử lý **degenerated GC** hoặc **Full GC** có pause lớn.

Vì vậy, mục tiêu “low latency” **không có nghĩa pause bằng 0**, cũng không bảo đảm mọi ứng dụng sẽ có throughput cao hơn mọi collector khác. Shenandoah dùng CPU và memory bandwidth cho GC đồng thời; khi số CPU ít hoặc throughput yêu cầu quá cao, chi phí này có thể trở thành một tradeoff đáng kể.

Một phép tách đơn giản:

```text
Application threads (mutators): tạo object, đọc/ghi references, xử lý request
                                  ↕ barriers
Shenandoah GC threads:           mark + evacuate + update refs đồng thời
                                  ↕ một số pha STW ngắn
JVM heap:                       các regions, đối tượng sống/chết
```

Điểm khác nhau chính giữa hai mode là **tổ chức vùng đối tượng và cách chọn phần heap cần thu gom**, chứ không phải một mode “concurrent” và mode kia “stop-the-world”.

## 3. Non-generational Shenandoah: `satb`, chỉ một thế hệ

### 3.1. Mô hình một thế hệ

Ở **non-generational mode**, Shenandoah quản lý tất cả objects trong cùng một không gian *logical generation*. Không có ranh giới **young/old** được GC dùng để cô lập những đợt thu gom thường xuyên; các chu kỳ marking/evacuation chủ yếu quan sát một tập đối tượng có thể trải rộng trên **toàn bộ heap**.

```text
Non-generational (ShenandoahGCMode=satb)

┌────────────────────────────────────────────┐
│ Heap regions:                              │
│ [mới] [sống lâu] [mới] [cache] [mới] [...] │
└────────────────────────────────────────────┘
       ↑ single-generation SATB collection
         thường phải xét tới cả object sống lâu
```

Theo [`java` manual JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html), `satb` là mode **snapshot-at-the-beginning, concurrent mark–evacuate–update**, với **một generation**. Nó vẫn có thể thu hồi các regions chứa nhiều rác; “không generational” **không** có nghĩa collector luôn copy toàn bộ heap hoặc dừng toàn bộ ứng dụng cho mỗi GC.

### 3.2. Khi nào non-generational có thể cạnh tranh tốt?

- **Heap nhỏ hoặc tương đối ổn định**, ít allocation churn; đánh dấu toàn heap không tạo overhead quá lớn.
- Workload có **nhiều object sống lâu** và ít phân biệt rõ short-lived/long-lived.
- Một số ứng dụng mà **chi phí bổ sung của remembered sets, cross-generation barriers hoặc promotion** không được bù bằng lợi ích của young collections.
- Khi bạn cần **đối chứng** để tìm nguyên nhân hồi quy collector trên JDK 24–27.

Nhưng tính đến JDK 28, **JEP 535 đã hướng đến deprecate non-generational mode rồi loại bỏ trong tương lai**. Do đó, đừng viết kiến trúc mới phụ thuộc lâu dài vào `-XX:ShenandoahGCMode=satb`; sử dụng nó để hiểu, kiểm thử và lập kế hoạch chuyển đổi.

## 4. Generational Shenandoah: young và old generations

### 4.1. Tận dụng thực tế phần lớn object chết trẻ

**Generational hypothesis** (giả thuyết thế hệ) dựa trên quan sát rằng nhiều objects mới tạo sẽ chết sau thời gian rất ngắn. Nếu GC có thể tập trung vào vùng chứa những objects này, nó không phải xử lý cùng mức độ các object sống lâu trong mọi chu kỳ.

**Generational Shenandoah** tách heap về mặt logic thành:

- **Young generation:** khu vực cho các allocation mới, được thu gom thường xuyên hơn. Các objects chết sớm có thể được thu hồi mà không cần bắt buộc xử lý mọi region old.
- **Old generation:** tập objects sống lâu hơn, được thu gom theo chính sách riêng, thường ít thường xuyên hơn.
- **Promotion/aging:** một số objects sống sót qua các đợt young GC được chuyển hoặc được phân loại vào old generation.
- **Cross-generation references:** vẫn phải bảo toàn reachability, ví dụ một object old giữ reference tới object young. Collector cần tracking/barriers, thường được mô tả bằng **remembered sets** và các cơ chế theo dõi ghi.

```mermaid
flowchart LR
    A[Allocation mới] --> Y[Young generation]
    Y -->|Young GC: phần lớn object chết| R[Thu hồi nhanh vùng nhớ]
    Y -->|Object sống đủ lâu| O[Old generation]
    O -->|Old / mixed / global work khi cần| G[Thu hồi object sống lâu đã chết]
    O -->|Old → young references| S[Barrier và remembered-set metadata]
    S --> Y
```

Tên từng loại chu kỳ hoặc thuật toán tách young/old có thể thay đổi theo JDK build; trong log thực tế hãy đọc **cycle type** mà collector báo, không dùng sơ đồ này để đoán chắc luôn có cùng pha “mixed” như G1. **Shenandoah generational vẫn là concurrent low-pause collector**, không trở thành G1 chỉ vì cả hai sử dụng young/old.

### 4.2. Vì sao có thể tiết kiệm CPU và tăng throughput?

Hình dung một service giữ một cache 2 GB, đồng thời tạo hàng nghìn DTO, JSON nodes và temporary buffers mới cho mỗi request. Với **một thế hệ**, các đợt GC marking lặp lại có thể tốn công trên nhiều object thuộc cache vẫn sống. Với **generational**, những đợt **young collection** có thể tập trung vào objects vừa tạo, để old generation không bị quét lại tương tự trong mọi chu kỳ.

Kết quả **có thể** đạt được, tùy workload:

1. Giảm **GC CPU**/marking work cho các allocation ngắn hạn.
2. Tăng **throughput bền vững** hoặc giảm tail latency khi tải tăng, nếu GC CPU là nút thắt.
3. Hoạt động tốt hơn với **heap nhỏ hơn** khi young/old balancing và promotion phù hợp.
4. Cải thiện khả năng chịu **allocation spikes** vì collector có thể làm việc linh hoạt giữa các thế hệ.

Đây là **mục tiêu thiết kế của JEP 404/521**, không phải tỷ lệ tăng hiệu năng được bảo đảm cho mọi ứng dụng.

### 4.3. Chi phí đánh đổi

Generational mode còn làm thêm việc:

- **Write/read barriers và remembered-set tracking** để nhận biết tham chiếu xuyên thế hệ, nhất là **old → young**.
- **Promotion** và cân bằng dung lượng young/old; nếu quá nhiều objects sống lâu hoặc tăng đột ngột, có thể phát sinh áp lực old generation.
- Điều phối các chu kỳ **young và old** đồng thời với mutators và các vùng heap đang thay đổi.
- Tiêu tốn metadata/CPU/bandwidth khác với single-generation mode.

Trong workload chủ yếu object sống rất lâu, ít allocations mới, chi phí này có thể không mang lại lợi ích tương xứng. Không khẳng định “generational luôn nhanh hơn” hoặc “non-generational không thể chạy production tốt”.

## 5. Bảng so sánh hai chế độ trong đúng JDK 24

| Tiêu chí | `satb` / Non-generational | `generational` / JEP 404 |
| --- | --- | --- |
| **Mức hỗ trợ ở Java 24** | **Production Shenandoah mode** mặc định khi chọn collector | **Experimental VM feature**, chưa mặc định |
| Tổ chức heap | Một generation về logic | Hai nhóm young và old |
| Đối tượng mới | Nằm trong các regions của heap chung | Chủ yếu được phân bổ trong young |
| Marking/GC work | Có thể xử lý objects sống lâu lặp lại qua nhiều chu kỳ | Young collections tập trung vào objects mới; old xử lý khi cần |
| Cross-generation tracking | Không cần remembered set **cho ranh giới young/old** | Cần theo dõi tham chiếu old → young |
| Promotion | Không có bước promotion giữa hai thế hệ | Có aging và promotion |
| Hợp với workload | Churn thấp, phần lớn objects sống lâu, chi phí một thế hệ chấp nhận được | Churn lớn, nhiều objects chết sớm, heap/GC CPU bị áp lực |
| Tradeoff chính | Tốn mark/GC work trên live heap lớn | Tốn remembered-set/barrier/promotion overhead |
| Latency/pause | Low-pause concurrent, có các pha STW | Cũng low-pause concurrent, có các pha STW |
| Khi heap rất căng | Có nguy cơ degenerated/full GC | Vẫn có nguy cơ degenerated/full GC |
| Option Java 24 | `-XX:ShenandoahGCMode=satb` | Cần `-XX:+UnlockExperimentalVMOptions` và `-XX:ShenandoahGCMode=generational` |
| Heuristics | Có thể dùng các heuristics được mode hỗ trợ, như `adaptive`/`static`/`compact` | **Chỉ `adaptive` được hỗ trợ** trong JDK 24 và các tài liệu JDK 27 |
| Triển vọng sau JDK 27 | JEP 535 hướng tới deprecate ở JDK 28 | JEP 535 chuyển thành mode mặc định trong JDK 28 đang phát triển |

**Điểm dễ nhầm:** `SATB` (*snapshot-at-the-beginning*) là một phương pháp đánh dấu, còn `non-generational` là cách tổ chức heap. Các tài liệu `java` của JDK 26–27 mô tả **cả hai chế độ đều sử dụng SATB/concurrent marking**. `satb` là **tên mode cho bản single-generation**, không có nghĩa generational mode hoàn toàn không còn snapshot-at-the-beginning.

## 6. Cách bật đúng trên Java 24 và các JDK mới

### 6.1. Đầu tiên kiểm tra JDK build có hỗ trợ Shenandoah hay không

Không phải **mọi** runtime Java đều chứa Shenandoah. Một số bản phân phối hoặc build có thể tắt collector; ví dụ, một số Oracle JDK builds không đóng gói Shenandoah trong khi nhiều bản OpenJDK/Temurin/Red Hat hỗ trợ.

```bash
java --version
java -XX:+UseShenandoahGC -Xlog:gc+init=info -version
```

Nếu nhận thông báo kiểu `Option -XX:+UseShenandoahGC not supported`, đó là **giới hạn bản phân phối/VM**, không phải lỗi của mã Java hay lời khuyên phải bật preview. Hãy kiểm tra vendor, operating system, CPU architecture và **build có bật collector** trước khi tiếp tục.

Khi lệnh chạy thành công, có thể đọc các bản ghi **`Mode: Snapshot-At-The-Beginning (SATB)`** hoặc tên mode tương ứng từ `-Xlog:gc+init`, tùy JDK build. Kết luận từ log của **chính tiến trình**, không đoán mode chỉ qua version.

### 6.2. Java 24: so sánh hai mode

**SATB/non-generational** (mặc định khi chọn Shenandoah):

```bash
java -Xms256m -Xmx256m \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xlog:gc+init=info \
     -version
```

**Generational** (Java 24 experimental):

```bash
java -Xms256m -Xmx256m \
     -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc+init=info \
     -version
```

Trong lệnh trên, `\` chỉ dùng để nối dòng ở Bash; nếu dùng Windows PowerShell 5.1, nên đặt lệnh trên một dòng. `-XX:+UnlockExperimentalVMOptions` là cờ **mở khóa tùy chọn JVM**, **khác** với `--enable-preview` dành cho tính năng ngôn ngữ/VM preview.

**Generational mode Java 24 là experimental**, vì vậy các kết quả benchmark Java 24 chỉ dùng để hiểu cơ chế và kiểm thử hồi quy. Không lấy thành quả thử nghiệm ở bản này làm bảo đảm chất lượng dài hạn; ưu tiên bản product của JDK 25+ khi xây dựng ứng dụng mới.

### 6.3. Java 25–27: generational đã là product feature

Trên JDK 25/26/27 có hỗ trợ Shenandoah:

```bash
# Explicitly keep single-generation SATB (for diagnosis/comparison)
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb \
     -Xlog:gc+init=info -version

# Generational product mode
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational \
     -Xlog:gc+init=info -version
```

Không cần `-XX:+UnlockExperimentalVMOptions` **chỉ để chọn generational Shenandoah** từ JDK 25. Nếu giữ `-XX:ShenandoahGCMode=generational` nhưng **quên `-XX:+UseShenandoahGC`**, bạn không nên mặc định rằng JVM đã thực sự chọn Shenandoah: kiểm tra `-Xlog:gc+init` và `VM.flags`.

Với **JDK 27**, `satb` **vẫn** là mode mặc định bên trong Shenandoah. JDK 27 **chưa** có hành vi mặc định generational của JEP 535.

### 6.4. JDK 28: kế hoạch mặc định mới, chưa phải release GA

Theo **JEP 535**, từ JDK 28, khi chọn `-XX:+UseShenandoahGC` mà không chỉ định mode, JVM được thiết kế để **chọn generational**. Mode `satb` trở thành **deprecated**, với kế hoạch loại bỏ trong một release sau. Thay đổi được tích hợp vào nhánh JDK 28 ngày **16/11/2026**, nhưng vào **29/11/2026** Java 28 **chưa phát hành GA**.

Nếu thử JDK 28 EA hoặc sau này nâng cấp, dùng:

```bash
java -XX:+UseShenandoahGC -Xlog:gc+init=info -version
java -XX:+UseShenandoahGC -XX:+PrintFlagsFinal -version
```

**Đọc mode thực sự trong log/flags**, vì các bản EA, bản build nhà cung cấp và tài liệu `java` có thể không cùng thời điểm cập nhật. Không coi `satb` là hướng tuning mới bền vững khi JEP 535 đã nêu lộ trình deprecate.

## 7. Thực hành A/B: một chương trình Java, hai mode của cùng JDK

Thí nghiệm sau tạo nhiều **short-lived byte arrays** (tương tự temporary buffers) và giữ một tập nhỏ **long-lived arrays**. Mục tiêu là tạo khác biệt về **tuổi thọ đối tượng** để quan sát young/old behavior, không phải giả lập đầy đủ HTTP/database workloads.

Tạo file `ShenandoahModesLab.java`:

```java
public final class ShenandoahModesLab {
    private static final int BATCH_SIZE = 8_192;
    private static final byte[][] LONG_LIVED = new byte[4_096][];
    private static volatile long observedChecksum;

    public static void main(String[] args) throws InterruptedException {
        int rounds = args.length == 0 ? 160 : Integer.parseInt(args[0]);
        if (rounds < 1) {
            throw new IllegalArgumentException("rounds must be positive");
        }

        // Một tập đối tượng tồn tại xuyên suốt toàn bộ workload (~16 MiB payload).
        for (int i = 0; i < LONG_LIVED.length; i++) {
            LONG_LIVED[i] = new byte[4_096];
            LONG_LIVED[i][0] = (byte) i;
        }

        long checksum = 0;
        long start = System.nanoTime();
        for (int round = 0; round < rounds; round++) {
            // 8,192 arrays × 1 KiB ≈ 8 MiB payload mỗi round.
            byte[][] batch = new byte[BATCH_SIZE][];
            for (int i = 0; i < batch.length; i++) {
                byte[] value = new byte[1_024];
                value[0] = (byte) (i ^ round);
                batch[i] = value;
            }
            // Dùng dữ liệu thật để tránh một số tối ưu loại bỏ allocations.
            for (int i = 0; i < batch.length; i += 257) {
                checksum += batch[i][0];
            }
            checksum += LONG_LIVED[round % LONG_LIVED.length][0];

            if (round % 20 == 0) {
                Thread.sleep(10); // Mô phỏng quãng nghỉ nhỏ giữa các bursts.
            }
        }

        observedChecksum = checksum;
        double seconds = (System.nanoTime() - start) / 1_000_000_000.0;
        System.out.printf("rounds=%d checksum=%d elapsed=%.3f s%n",
                rounds, observedChecksum, seconds);
    }
}
```

Biên dịch trên **JDK 24** với API chuẩn, **không cần `--enable-preview`**:

```bash
javac --release 24 ShenandoahModesLab.java
```

Đo **A = single-generation SATB**:

```bash
java -Xms256m -Xmx256m \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xlog:gc*,safepoint=info:file=gc-satb.log:time,uptime,level,tags \
     ShenandoahModesLab 160
```

Đo **B = experimental generational, cùng JDK 24**:

```bash
java -Xms256m -Xmx256m \
     -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*,safepoint=info:file=gc-generational.log:time,uptime,level,tags \
     ShenandoahModesLab 160
```

Hai lệnh chỉ khác **GC mode** và cờ bắt buộc để mở khóa experimental mode; chúng vẫn sử dụng **cùng class file, cùng JDK 24 build, cùng heap và dữ liệu đầu vào**. Không chạy hai tiến trình cùng lúc nếu máy có tài nguyên hạn chế.

Đo lại ở **JDK 25–27 product**: giữ nguyên Java source/class file, chọn cùng JDK build ở cả hai lần, và **bỏ `UnlockExperimentalVMOptions` khỏi lệnh B**. Có thể biên dịch nguồn trên JDK 27 bằng `javac --release 24` để chạy trên cả JDK 24 và 27; một compiled class chứa bytecode Java 24 không tự động đòi runtime preview chỉ vì GC mode experimental.

**Đầu ra:** checksum nên giống nhau giữa A/B (cùng số rounds), còn thời gian `elapsed` sẽ biến thiên do JIT, GC, CPU, hệ điều hành và lịch thread. **Không có một số giây cố định**. Bài thử đơn giản này **không đủ** để kết luận collector nào tốt hơn trong production.

### 7.1. Vì sao phải giữ workload đủ đại diện?

Chương trình trên gần như toàn allocation churn + một long-lived set nhỏ. Nó có xu hướng thể hiện lợi thế giả thuyết thế hệ; nhiều ứng dụng thật có:

- Dữ liệu sống lâu giữ trong cache lớn, khiến vùng old khác rất nhiều.
- Mạng, database, disk, message brokers, RPC retries và serialization.
- Nhiều thread tạo object đồng thời, burst traffic, rate limits, locks.
- Direct buffers/native memory, class metadata, thread stacks và các tài nguyên không nằm trong young/old Java heap.

Để quyết định cho sản phẩm, tạo **load test với request distribution, payload, heap size, CPU quota và concurrency giống production**. Không lấy ưu thế trong một synthetic allocation lab làm lời hứa cải thiện throughput cố định.

## 8. Cách đọc GC logs và xác thực đúng mode

### 8.1. Xác định collector và mode trước khi so số

Trên JDK có Shenandoah:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb \
     -Xlog:gc+init=info -version

java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational \
     -Xlog:gc+init=info -version
```

Hai lệnh này là cho **JDK 25–27**. Nếu kiểm tra generational trên **JDK 24**, phải thêm `-XX:+UnlockExperimentalVMOptions` như mục 6.2.

Thông điệp khởi tạo có thể ghi **`Mode: Snapshot-At-The-Beginning (SATB)`** hoặc **`Mode: Generational`**. Khi log format đổi theo bản JVM, kiểm tra `java -Xlog:help` và `java -XX:+PrintFlagsFinal -version` thay vì grep cố định một câu.

Nếu có tiến trình đang chạy, sử dụng công cụ JDK của **cùng bản phân phối**:

```bash
jcmd <PID> VM.flags
jcmd <PID> VM.flags -all
jcmd <PID> GC.heap_info
```

Tìm `UseShenandoahGC` và `ShenandoahGCMode` trong flags. **Không sửa GC mode giữa lúc JVM đang chạy** bằng `jcmd`: mode là lựa chọn khởi tạo với dữ liệu/algorithms tương ứng. Thay đổi mode phải thực hiện trong **JVM invocation mới**.

### 8.2. Những chỉ số cần so

| Chỉ số | Vì sao quan trọng | Lưu ý diễn giải |
| --- | --- | --- |
| **Allocation rate (MiB/s)** | Đo áp lực tạo đối tượng | Cùng đầu vào, không đánh đổi bằng cách giảm nghiệp vụ được xử lý |
| **Young GC count, duration, heap after GC** | Chỉ rõ lợi ích thu gom các đối tượng chết sớm | Chỉ xuất hiện/được phân loại như vậy trong mode generational; không đối chiếu 1:1 từng cycle với SATB |
| **Old/major collection activity** | Cho thấy áp lực long-lived và promotion | Một mode có ít young GC nhưng quá nhiều old work chưa chắc tốt |
| **GC concurrent CPU time** | Thước đo overhead của collector | Có thể giảm trong generational nếu không phải mark lại old thường xuyên |
| **Safepoint/STW pause P95/P99/max** | Phản ánh yêu cầu tail latency | Không chỉ xem *average* pause; kiểm tra degenerated/full GC |
| **Throughput (req/s)** | Kết quả cấp ứng dụng | Chỉ so khi cùng mức lỗi, payload và downstream saturation |
| **End-to-end p95/p99 latency** | Trải nghiệm request | Bao gồm GC, CPU scheduling, IO và lock contention, không thể quy hết cho GC |
| **Heap occupancy / live set** | Xem footprint, vùng young/old | `-Xmx` cố định không chứng minh live set giống nhau |
| **RSS/container working set** | Ảnh hưởng mật độ triển khai | Ngoài heap còn metaspace, code cache, thread stacks, direct memory |
| **Degenerated / Full GC** | Dấu hiệu thiếu headroom / GC không theo kịp allocations | Sự xuất hiện lặp lại làm hỏng mục tiêu low pause |

**Với generational**, một số thống kê được phân theo **young/old**, nhưng tên log event và chi tiết có thể thay đổi giữa Java 24 experimental, Java 25 product và Java 27. Để phân tích số liệu, lưu **raw GC logs và JDK version** thay vì gộp máy móc các dòng giữa nhiều release.

### 8.3. Dùng JFR để đối chiếu

JFR có thể giúp xác nhận **GC duration, safepoints, heap summaries, thread CPU** trong khoảng test:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational \
     -XX:StartFlightRecording=filename=shenandoah.jfr,settings=profile,dumponexit=true \
     -Xms512m -Xmx512m -jar app.jar

jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary shenandoah.jfr
```

Lệnh trên phù hợp với **JDK 25–27** và một ứng dụng có sẵn `app.jar`; trên JDK 24 phải thêm cờ experimental unlock. Chọn event/threshold thích hợp với JFR profile và release thực tế. JFR file **có thể chứa thông tin về ứng dụng**, vì vậy không chia sẻ công khai nếu có thông tin nhạy cảm.

Không dùng `System.gc()` như chiến lược chính để kích hoạt các đợt GC khi benchmark; cách JVM xử lý explicit GC có thể khác điều kiện allocation thực tế.

## 9. Những nhầm lẫn phổ biến khi so sánh

| Nhận định sai | Giải thích đúng |
| --- | --- |
| “JDK 24 có Generational Shenandoah nên đã là production feature” | **Sai**: Java 24 là **experimental JEP 404**; **product từ Java 25 (JEP 521)** |
| “`-XX:+UseShenandoahGC` trong JDK 27 chắc chắn chạy generational” | **Sai**: chế độ Shenandoah **mặc định là `satb` đến JDK 27** |
| “JEP 535 đã tích hợp nên Java 28 đã GA” | **Sai**: nhánh **JDK 28 đang phát triển**, bản GA còn ở tương lai tính tới 29/11/2026 |
| “Generational mode chỉ có STW young GC, không còn concurrent” | **Sai**: Generational Shenandoah **vẫn là concurrent collector** |
| “Non-generational phải copy toàn bộ objects trong mỗi cycle” | **Sai**: collector có lựa chọn regions; nó không phải máy sao chép toàn heap vô điều kiện |
| “Young GC có nghĩa không bao giờ xét tới old” | **Sai**: GC cần xử lý **references old → young**, tính reachability và các bookkeeping thích hợp |
| “Generational đồng nghĩa với ZGC hoặc G1” | **Sai**: G1, ZGC và Shenandoah có các thuật toán/barriers và tradeoff khác nhau |
| “GC pause nhỏ thì throughput sẽ cao” | **Không chắc**: GC concurrency/barriers có thể tốn CPU dù STW ngắn |
| “Non-generational mode lỗi thời đã bị xóa ngay trong JDK 27” | **Sai**: `satb` vẫn có mặt và mặc định trong JDK 27; **JEP 535** hướng tới deprecate ở JDK 28 |
| “Có thể dùng mọi `ShenandoahGCHeuristics` với generational” | **Sai**: Oracle `java` manual nêu generational chỉ hỗ trợ `adaptive` |
| “Chọn Shenandoah là chọn GC mặc định của toàn bộ JVM” | **Sai**: phải chọn collector `UseShenandoahGC`; JEP 535 chỉ đổi **mode của Shenandoah** |
| “Shenandoah có trên mọi Oracle JDK/JVM” | **Sai**: khả năng có mặt phụ thuộc vendor/platform/build; thử `UseShenandoahGC` và kiểm tra error |

## 10. Khi nào nghiêng về generational, khi nào cần thận trọng?

### 10.1. Workloads thường đáng thử generational product mode

1. **Web/API services** tạo nhiều DTO, JSON objects, messages và temporary buffers mỗi request.
2. **Hệ thống nhiều cache/long-lived entities** nhưng có lượng objects short-lived đáng kể trong mỗi chu kỳ xử lý.
3. **Tải có đỉnh cao** (bursty allocations), dẫn đến GC CPU cao hoặc áp lực heap ở SATB mode.
4. **Services bị giới hạn RAM/container** nhưng vẫn cần pause thấp; generational có thể tăng throughput tại cùng footprint.

Ưu tiên JDK 25/26/27 có bản build Shenandoah hỗ trợ; chọn `-XX:ShenandoahGCMode=generational` rõ ràng và đo cùng baseline `satb` trên **cùng JDK**.

### 10.2. Workloads cần so sánh kỹ hơn

1. **Cực ít allocations**, phần lớn memory là arrays/object graph sống lâu; lợi ích young collections nhỏ.
2. **Old generation tăng nhanh**, nhiều object sống từ young và promotion liên tục; xem old pressure, degenerated GC.
3. **CPU bị giới hạn**, cross-generation barriers và concurrent GC threads có thể tranh CPU với mutator.
4. **Nhiều native/direct memory**, mức tiết kiệm Java heap không phản ánh toàn bộ RSS.
5. **Ứng dụng nhạy cảm với compiler/GC flags tùy chỉnh**, nếu đang sử dụng heuristics không hỗ trợ ở generational.

Đối với workload chủ yếu cần **max throughput** và không đặt mục tiêu low pause, cũng nên có baseline G1 hoặc Parallel GC trên cùng JDK; để kiểm soát **low latency rất nghiêm ngặt**, có thể so sánh với ZGC theo requirements, chi phí CPU và platform thực tế. Không cần chọn Shenandoah chỉ vì nó được nhắc trong Java 24.

### 10.3. Đừng đưa kết luận giả định thành số liệu SLA

JEP 404 và JEP 521 nêu các mục tiêu **cải thiện throughput bền vững, độ ổn định trước load spikes và sử dụng bộ nhớ**. Chúng không khẳng định một mức cải thiện cố định với tất cả services. Nếu SLA yêu cầu p99 dưới 50 ms, hãy đo **request latency** (không chỉ GC pause), tỷ lệ lỗi, throughput, GC CPU và headroom ở cùng tải, rồi quyết định.

## 11. Quy trình benchmark và rollout phù hợp hiện nay

### 11.1. A/B ở *cùng JDK*, không lấy Java 24 so thẳng với Java 27

Một lần đổi từ JDK 24 sang 27 đồng thời thay đổi JIT, runtime libraries, default JVM flags, GC implementation, CDS/AOT và nhiều tính năng khác. Kết quả có thể tốt hơn, nhưng không thể quy toàn bộ cho generational Shenandoah.

Vì vậy:

1. Chọn **một JDK 25/26/27 product build** có Shenandoah.
2. Dựng hai environments giống nhau: **A = `satb`** và **B = `generational`**, khác duy nhất mode.
3. Khóa JAR/dependencies, `-Xms`/`-Xmx`, OS/CPU, container quotas, load generator, database, cache, concurrency và dữ liệu.
4. Warmup cả hai đủ lâu, rồi chạy cùng sequence workload: baseline steady, burst, recovery, high-occupancy.
5. Thu thập throughput, p95/p99, error rate, allocation, GC CPU, pauses, degenerated/full GC, RSS và CPU toàn tiến trình.
6. Lặp lại nhiều runs, **đổi thứ tự A/B** nếu cùng máy để giảm nhiễu cache/nhiệt/tải hệ thống.
7. Coi một mode **không đạt SLA hoặc nhiều Full GC** là tín hiệu dừng rollout, không bù bằng suy đoán.

Trong bài học Java 24, có thể dùng lệnh experimental để tái hiện khác biệt lịch sử. Trong sản phẩm mới, **không** khuyến nghị tiếp tục deploy JDK 24 chỉ để giữ một bộ cờ đã có phương án product ở bản mới hơn.

### 11.2. GC overhead và heap margin

Shenandoah dựa vào **headroom** để chạy GC concurrently. Nếu application allocation nhanh hơn mức collector có thể giải phóng, cả hai mode đều có thể cạn vùng trống và fallback sang **degenerated/full GC** với pause dài.

Không áp công thức cứng “young = 25% heap” từ bài tuning G1 cho Shenandoah; generational Shenandoah có chính sách **adaptive** và các heuristic riêng. Bắt đầu bằng số flags ít nhất, đo telemetry trước khi chỉnh các cờ Shenandoah chuyên sâu; nhiều cờ nội bộ có thể đổi hoặc không còn hỗ trợ khi nâng JDK.

### 11.3. Rollout production

- **Canary** một tỷ lệ nhỏ replicas với generational, giữ khả năng rollback collector/JDK theo immutable deployment.
- Đặt **giới hạn cảnh báo** cho GC pauses, degenerated/full GC, container OOM và p99; bổ sung heap/RSS và GC CPU.
- Giữ **safety margin** cho load spikes, non-heap allocations và việc phục hồi sau failover. Đừng giảm `-Xmx`/memory limit ngay khi một benchmark nhỏ có vẻ tiết kiệm heap.
- Ghi **JDK vendor, exact build, flags và GC mode** vào metadata observability; một tag “Java 27” không đủ để biết `satb` hay `generational`.
- **Kiểm tra startup logs** sau deploy để chắc chắn mode đang chạy đúng. Nếu GC không tồn tại trong bản build mới, đừng cố “fallback ngầm” mà không có biên bản thay đổi.

## 12. Lộ trình di trú từ JDK 24 đến các bản mới

### Tình huống A — Đang giữ cấu hình Java 24 experimental

```bash
# Chỉ dùng trên JDK 24 có hỗ trợ Shenandoah: historical experimental config
java -XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational -jar service.jar
```

Khi chuyển sang **JDK 25–27** hỗ trợ Shenandoah:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational -jar service.jar
```

Loại bỏ `UnlockExperimentalVMOptions` nếu dự án không sử dụng experimental flags khác. Kiểm thử lại GC logs, throughput, memory và tính tương thích JDK theo đúng môi trường; không tái sử dụng các giả định benchmark từ JDK 24.

### Tình huống B — Đang dùng `-XX:+UseShenandoahGC` mà không nêu mode

Ở **JDK 24–27**, điều này chọn collector Shenandoah **non-generational SATB** theo mặc định. Khi nâng lên **JDK 28 (sau khi GA và xác nhận đúng build)**, JEP 535 hướng tới chuyển sang **generational theo mặc định**.

**Khuyến nghị:** Trên JDK 27, hãy chủ động thử `-XX:ShenandoahGCMode=generational` và so với SATB; chuẩn bị perf baseline và canary. Không trì hoãn kiểm thử tới thời điểm default đổi. Vẫn có thể ghi rõ mode trong lệnh nếu cần tái lập kết quả, nhưng **`satb` đã có lộ trình deprecated**; nên tránh phụ thuộc lâu dài.

### Tình huống C — Đang dùng collector khác

Không có lý do bắt buộc phải đổi sang Shenandoah chỉ vì JEP 535. JEP này **không thay đổi collector mặc định toàn JVM**. Đưa ra quyết định dựa trên latency, throughput, CPU, RAM, tính hỗ trợ của vendor và tính ổn định của ứng dụng.

## 13. Checklist và tài liệu chính thức

### Checklist quyết định

1. **Đúng bản JDK:** Java 24 experimental, Java 25–27 product tùy chọn, JDK 28 đang phát triển dự kiến generational default.
2. **Đúng VM:** kiểm tra `java --version` và hỗ trợ `-XX:+UseShenandoahGC`; không phải mọi vendor/build có collector này.
3. **Đúng mode:** đọc `-Xlog:gc+init` và `VM.flags`, không suy từ tên collector một mình.
4. **Đúng cờ:** JDK 24 generational cần `UnlockExperimentalVMOptions`; JDK 25–27 không cần chỉ cho generational; `--enable-preview` không liên quan.
5. **Phân biệt thuật toán:** `satb` một generation, `generational` young/old, remembered sets, promotion; cả hai đều concurrent và có thể cần STW.
6. **Không dùng tuning cũ:** generational chỉ hỗ trợ `adaptive` heuristics theo Oracle `java` manual JDK 27.
7. **Đo workload thật:** allocation rate, young/old work, GC CPU, pauses, tail latency, throughput, heap/RSS và degenerated/full GC.
8. **A/B cùng build:** cố định `-Xms`/`-Xmx`, CPU quotas, container limits, dependencies, data, load; chỉ thay mode.
9. **Có thể rollback:** canary, log mode, theo dõi OOM/Full GC, giữ headroom; tránh chỉnh `Xmx` khi chưa có dữ liệu.
10. **Chuẩn bị JDK 28:** JEP 535 đổi default *bên trong Shenandoah* và có lộ trình loại SATB, nhưng không mô tả JDK 28 như một bản GA tại 29/11/2026.

### Nguồn tham khảo theo phiên bản

1. [OpenJDK — JEP 404: Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): cơ chế và mục tiêu của **generational mode ở JDK 24**, lệnh bật experimental.
2. [Oracle Java 24 — The `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): `UseShenandoahGC`, `ShenandoahGCMode=satb/generational`, `ShenandoahGCHeuristics`, `UnlockExperimentalVMOptions`.
3. [Red Hat — Release Notes for OpenJDK 25](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk25-features): xác nhận **JEP 404 experimental JDK 24 → JEP 521 product JDK 25**, với flags tương ứng.
4. [OpenJDK — JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521): trạng thái product, thiết kế, lợi ích và tradeoff.
5. [Inside Java — Performance Improvements in JDK 25](https://inside.java/2025/10/20/jdk-25-performance-improvements/): xác nhận generational Shenandoah thành **product feature từ JDK 25**.
6. [Oracle Java 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `satb` là default và `generational` là mode tùy chọn; heuristics `adaptive`.
7. [OpenJDK — JEP 535: Shenandoah GC: Generational Mode by Default](https://openjdk.org/jeps/535): đổi default **dự kiến cho JDK 28**, deprecate non-generational và ý định loại bỏ trong tương lai.
8. [OpenJDK JDK 28 integration — Implement JEP 535](https://bugs.openjdk.org/browse/JDK-8379683): mốc tích hợp **16/11/2026** vào nhánh phát triển, **không** phải ngày GA.
9. [Red Hat Developer — A Beginner’s Guide to the Shenandoah Garbage Collector](https://developers.redhat.com/articles/2024/05/28/beginners-guide-shenandoah-garbage-collector): kiến trúc concurrent của Shenandoah truyền thống; **chỉ dùng cho nền tảng single-generation**, không coi nhận định “Shenandoah không có generational” năm 2024 là mô tả các JDK mới.
