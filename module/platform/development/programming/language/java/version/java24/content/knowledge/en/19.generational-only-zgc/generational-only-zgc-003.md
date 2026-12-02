# Ảnh hưởng của thay đổi tới tùy chọn ZGenerational cũ

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** ZGC chỉ còn generational.
>
> **Mục tiêu:** hiểu sự thay đổi của `-XX:ZGenerational` từ JDK 21 đến JDK 27; phân biệt **chế độ ZGC** với **lựa chọn garbage collector**; sửa cấu hình JVM cũ mà không làm ứng dụng dừng khởi động; thiết lập và kiểm tra Generational ZGC phù hợp trên JDK 24+.

**Kết luận áp dụng hiện nay:** **JEP 490 — ZGC: Remove the Non-Generational Mode** đã được tích hợp từ **JDK 24**. Kể từ đó, ZGC **chỉ có chế độ generational**: để chọn collector này, dùng **`-XX:+UseZGC`**, không cần và không nên đưa thêm `-XX:+ZGenerational` hoặc `-XX:-ZGenerational`. `ZGenerational` đã bị loại bỏ khỏi các tùy chọn được hỗ trợ. Một số HotSpot JDK 24/25 còn nhận cờ cũ chỉ để **cảnh báo rồi bỏ qua**; trên các bản JDK mới hơn như 26/27, cờ có thể gây lỗi **`Unrecognized VM option 'ZGenerational'`** ngay khi khởi động. Vì thế, **xóa cờ cũ khỏi cấu hình triển khai** là giải pháp đúng, không phải dựa vào warning tương thích tạm thời.

Đây là **thay đổi runtime/GC**, không phải tính năng ngôn ngữ Java, preview hay incubator. Không cần `--enable-preview`, không cần thay source code chỉ vì JEP 490, và `javac --release` cũng không điều khiển chế độ generational của GC.

## 1. Hiểu hai lựa chọn độc lập

Có hai câu hỏi cần trả lời riêng:

1. **Ứng dụng có dùng ZGC không?** `-XX:+UseZGC` yêu cầu HotSpot chọn Z Garbage Collector.
2. **Nếu đã dùng ZGC, ZGC chạy generational hay non-generational?** Trên **JDK 24+**, câu trả lời luôn là **generational**, vì non-generational đã bị xóa.

```text
               Chọn GC của HotSpot
                       │
       ┌───────────────┴────────────────┐
       │                                │
  -XX:+UseZGC                     GC khác / JVM tự chọn
       │                           (ví dụ G1 tùy JDK)
       │
       ▼
  JDK 24+:
  ZGC GENERATIONAL DUY NHẤT
       │
       ├─ Young generation
       ├─ Old generation
       └─ Collector tự điều chỉnh theo workload

  Không còn nhánh “non-generational ZGC”
  Không cần -XX:±ZGenerational
```

**Sự nhầm lẫn nguy hiểm:** “ZGC generational là mặc định từ JDK 23” **không** có nghĩa “ZGC là collector mặc định của mọi JVM”. Nếu không chỉ định `-XX:+UseZGC`, JVM chọn garbage collector theo chính sách của runtime, loại máy và flags đang dùng. **Đã chọn ZGC** thì nó hoạt động generational trên JDK 24+.

## 2. Dòng thời gian JEP 439 → 474 → 490

| Phiên bản | Mốc kỹ thuật | Mặc định **khi đã chọn ZGC** | Trạng thái `ZGenerational` |
| --- | --- | --- | --- |
| **JDK 21** | **JEP 439 — Generational ZGC** được giới thiệu | **Non-generational** | `-XX:+ZGenerational` bật generational; `-XX:-ZGenerational` chọn chế độ cũ |
| **JDK 22** | Hai mode tiếp tục tồn tại | **Non-generational** | Cờ vẫn dùng để chọn hai mode |
| **JDK 23** | **JEP 474 — Generational Mode by Default** | **Generational** | `+ZGenerational` không còn cần thiết; `-ZGenerational` chọn mode cũ nhưng bị **deprecated for removal** |
| **JDK 24** | **JEP 490 — Remove the Non-Generational Mode** | **Generational duy nhất** | Tùy chọn bị **loại bỏ**; một số bản HotSpot vẫn cảnh báo và bỏ qua cờ vì compatibility |
| **JDK 25** | Tiếp tục chỉ có generational | **Generational duy nhất** | Một số build HotSpot vẫn bỏ qua flag cũ kèm warning; không phải bảo đảm hợp đồng |
| **JDK 26–27** | Tiếp tục chỉ có generational | **Generational duy nhất** | Các build HotSpot hiện hành có thể **từ chối** `+/-ZGenerational` bằng lỗi `Unrecognized VM option` |

Các hàng JDK 21–23 giải thích **ngữ cảnh lịch sử khi đọc cấu hình cũ**, **không phải khuyến nghị tiếp tục sử dụng non-generational mode**. Hãy chọn runtime đang được nhà cung cấp bảo trì và kiểm thử theo release cụ thể.

### 2.1. Vì sao lại bỏ non-generational?

Generational collectors tận dụng một đặc tính phổ biến của nhiều chương trình Java: **phần lớn object chết trẻ**, trong khi một tập nhỏ sống lâu hơn. Bằng cách tách object thành **young** và **old generations**, ZGC có thể xử lý object ngắn hạn thường xuyên hơn mà không phải luôn làm lượng công việc tương đương trên toàn heap.

JEP 490 loại bỏ nhánh non-generational đã thành thừa để giảm chi phí duy trì và kiểm thử hai bộ thuật toán trong HotSpot. Việc chọn một implementation duy nhất giúp nhóm phát triển tập trung tối ưu Generational ZGC. **Nó không hứa rằng mọi workload sẽ giảm latency, CPU hoặc RSS** so với một mode cũ vốn đã bị loại bỏ; ứng dụng thật vẫn cần benchmark.

## 3. Ý nghĩa chính xác của dấu `+` và `-` trong cờ cũ

Trên JVM cũ có hỗ trợ flag:

```bash
# LỊCH SỬ JDK 21/22: chọn Generational ZGC.
java -XX:+UseZGC -XX:+ZGenerational -jar app.jar

# LỊCH SỬ JDK 21–23: chọn Non-generational ZGC.
java -XX:+UseZGC -XX:-ZGenerational -jar app.jar
```

Dấu `+` nghĩa là bật boolean flag, dấu `-` nghĩa là tắt. **Nhưng** các lệnh trên **không phải cấu hình nên dùng cho JDK 24 trở lên** vì bản thân option `ZGenerational` đã bị loại bỏ.

Cú pháp hiện hành:

```bash
# JDK 24+ và các JDK hiện đại: ZGC chỉ có generational.
java -XX:+UseZGC -Xms256m -Xmx1g -jar app.jar
```

Nếu muốn để JVM tự chọn GC, **bỏ `-XX:+UseZGC`**, không phải thêm `-XX:-ZGenerational`. Flag cũ chỉ từng chọn **mode trong ZGC**, không phải chọn G1, Serial GC hay Parallel GC.

### 3.1. Từng cấu hình cũ nên sửa thế nào?

| Cấu hình cũ | Vấn đề từ JDK 24+ | Thay thế trên JDK 24+ |
| --- | --- | --- |
| `-XX:+UseZGC -XX:+ZGenerational` | Cờ generational dư thừa, đã bị remove | **`-XX:+UseZGC`** |
| `-XX:+UseZGC -XX:-ZGenerational` | Yêu cầu mode không còn tồn tại | **`-XX:+UseZGC`**; kiểm thử lại hiệu năng |
| `-XX:+ZGenerational` nhưng không `UseZGC` | Cờ vô nghĩa/không được hỗ trợ; không chọn ZGC | Bỏ `ZGenerational`; quyết định collector riêng |
| `-XX:-ZGenerational` để “tăng throughput” | Mode cũ không còn; mẹo tuning đã lỗi thời | Đo ZGC hiện hành và các GC được hỗ trợ |
| `-XX:+UseZGC` | Đã chọn ZGC đúng | **Giữ nguyên**, nhưng kiểm thử memory/latency trên JDK mới |
| Không có cờ collector | JVM tự chọn GC | Không cần sửa vì JEP 490; xác minh GC đã được chọn |

Đặc biệt với `-XX:-ZGenerational`: **không có tùy chọn tương đương** để duy trì non-generational ZGC trên JDK 24+. Nếu trước đây workload dựa vào chế độ đó, phải đánh giá lại chính sách chọn GC trên bản JDK được hỗ trợ.

## 4. Vì sao một cấu hình bị xóa vẫn có lúc khởi động được?

Các HotSpot VM có thể giữ một flag trong danh sách **obsolete** trong một khoảng thời gian, chỉ để phát cảnh báo tương thích khi gặp option cũ. **Không đồng nghĩa tính năng non-generational vẫn tồn tại**.

Quan sát thực tế có thể khác theo release/build:

```text
JDK 24/25 (một số build):
  OpenJDK ... warning:
  Ignoring option ZGenerational; support was removed in 24.0

JDK 26/27 (các build hiện hành):
  Unrecognized VM option 'ZGenerational'
  Error: Could not create the Java Virtual Machine.
```

Hai ví dụ là **dạng thông báo minh họa**, không phải mẫu output mà mọi nhà cung cấp JVM phải in y hệt. Có nơi phát warning, có nơi từ chối vì option không còn được công nhận. Trường hợp có warning, JVM vẫn **chạy Generational ZGC** khi đã bật `UseZGC`, bất kể bạn truyền dấu `+` hay `-` cho `ZGenerational`.

**Quy tắc an toàn cho CI/CD:** build phải loại bỏ hoàn toàn chuỗi `ZGenerational` khỏi **các tùy chọn JVM đã được áp dụng**. Việc startup thành công trong JDK 24/25 **không chứng minh** cùng cấu hình sẽ startup trên JDK 26/27.

### 4.1. Phép thử nhanh không cần ứng dụng

```bash
# Dùng đúng java của JDK mục tiêu.
java --version

# ĐÚNG: chọn Generational ZGC và in thông tin GC.
java -XX:+UseZGC -Xlog:gc=info -version
```

Dòng log có thể cho biết collector là `The Z Garbage Collector`; trên JDK 24+ nó chỉ có mode generational. Không cần `-XX:+ZGenerational` để đạt điều đó.

Chỉ trong **môi trường kiểm thử**, có thể chạy lệnh sau để quan sát sự khác biệt giữa các bản Java (không dùng làm production command):

```bash
# LỆNH CŨ ĐỂ THỬ KHẢ NĂNG TƯƠNG THÍCH CỜ, KHÔNG KHUYẾN NGHỊ.
java -XX:+UseZGC -XX:-ZGenerational -version
```

Nếu nó chỉ in warning rồi tiếp tục, **đừng kết luận mode non-generational vẫn được hỗ trợ**. Nếu JVM từ chối, hãy bỏ cờ cũ từ nơi cấu hình được ghép. Đừng cố thêm `-XX:+IgnoreUnrecognizedVMOptions` để “giấu” lỗi trong production: nó có thể che cả những lỗi cấu hình JVM quan trọng khác.

## 5. Generational ZGC hoạt động như thế nào?

Generational ZGC là garbage collector ưu tiên **độ trễ thấp**, thực hiện phần lớn công việc nặng đồng thời với application threads. “Generational” nghĩa là phân biệt object theo độ tuổi nhằm tập trung nhiều chu kỳ thu gom vào những object ngắn hạn.

```text
     Object được cấp phát
             │
             ▼
       YOUNG GENERATION
             │
       ├─ chết sớm → thu gom
       │
       └─ sống qua các lần GC phù hợp
                  │
            tenuring / aging
                  │
                  ▼
           OLD GENERATION
                  │
            tồn tại dài hơn
                  │
                  ▼
        thu gom khi cần thiết
```

ZGC theo dõi các tham chiếu và duy trì metadata để collection diễn ra an toàn khi ứng dụng vẫn hoạt động. Khi thích hợp, các đợt **minor collections** tập trung vào young generation; các hoạt động **major collections** xử lý phạm vi lớn hơn, bao gồm old generation. JVM điều chỉnh kích thước generations, số GC threads và các ngưỡng chuyển tuổi theo tải.

**Không được hiểu:** “young = một vùng RAM cố định”, “old = không bao giờ được thu gom” hoặc “major GC = luôn dừng toàn bộ ứng dụng rất lâu”. ZGC dùng các cơ chế concurrent riêng của nó và các định nghĩa/nhật ký GC cần được đọc theo đúng collector.

### 5.1. Tại sao generational thường hữu ích?

Với workload xử lý HTTP requests:

- Nhiều `String`, DTO, buffer, collection nhỏ chỉ sống qua một request.
- Session/cache/metadata ứng dụng có thể sống nhiều phút hoặc giờ.
- Nếu hệ thống phải xử lý lặp lại toàn bộ lượng object đã sống lâu trong mọi chu kỳ, chi phí collector có thể cao.
- Theo dõi young/old cho phép collector tập trung nguồn lực vào vùng phát sinh nhiều garbage.

Đổi lại, việc theo dõi generations và các tham chiếu giữa generations cũng **tốn CPU, metadata và barrier work**. Không coi Generational ZGC là “miễn phí” hay là lựa chọn nhanh nhất cho mọi workload, đặc biệt khi ứng dụng CPU-bound hoặc bị giới hạn memory nghiêm ngặt.

## 6. Hai loại “mặc định” dễ nhầm

| Câu nói | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “Từ JDK 23, **khi dùng ZGC** thì generational là mode mặc định.” | **Đúng** | JEP 474 đổi default mode trong ZGC |
| “Từ JDK 24, **chỉ còn generational ZGC**.” | **Đúng** | JEP 490 xóa mode non-generational |
| “Từ JDK 24, mọi ứng dụng Java tự chạy ZGC.” | **Sai** | JVM vẫn lựa chọn GC theo policy/default nếu không `-XX:+UseZGC` |
| “`-XX:+UseZGC` là đủ để chọn Generational ZGC trên JDK 24+.” | **Đúng** | Không cần `ZGenerational` |
| “`-XX:-ZGenerational` từ JDK 24 trở lên chuyển sang G1.” | **Sai** | Option bị loại bỏ, không phải GC selector |
| “`-XX:+ZGenerational` vẫn nên giữ vì JDK 25 chỉ cảnh báo.” | **Sai** | Compatibility warning không phải API ổn định và JDK mới có thể từ chối |

Các kiến thức lịch sử ở đây phục vụ **đọc cấu hình cũ để loại bỏ**, không phải dùng lại non-generational ZGC.

## 7. Một cấu hình ZGC tối thiểu còn đúng

Ví dụ cho dịch vụ JVM HotSpot JDK 24+:

```bash
java -XX:+UseZGC \
     -Xms512m \
     -Xmx2g \
     -Xlog:gc*:file=gc.log:time,uptime,level,tags \
     -jar service.jar
```

Giải thích:

- `-XX:+UseZGC`: chọn collector; nó **luôn generational** ở JDK 24+.
- `-Xms512m`: đặt heap initial/minimum theo option và implementation.
- `-Xmx2g`: giới hạn trên của Java heap; đây là một **đòn bẩy tuning chính** của ZGC.
- `-Xlog:gc*`: ghi GC logs để kiểm chứng collection, xem nguyên nhân chu kỳ và heap usage.
- `gc.log`: cần quyền ghi và chính sách log rotation tương ứng production.

Đây là **ví dụ kích thước heap**, không phải khuyến nghị mặc định cho mọi dịch vụ. Chọn `-Xmx` dựa trên **live set**, allocation rate, p99 latency, concurrency và tổng memory limit/container. ZGC cần **headroom** để allocation tiếp tục trong lúc collection diễn ra; heap quá sát live set có thể làm application phải chờ vì thiếu bộ nhớ cấp phát.

### 7.1. `SoftMaxHeapSize` không phải cờ thay thế `ZGenerational`

```bash
java -XX:+UseZGC -Xms512m -Xmx2g \
     -XX:SoftMaxHeapSize=1536m \
     -jar service.jar
```

`-XX:SoftMaxHeapSize` là **mục tiêu mềm**: ZGC cố giữ heap dưới mức đó, nhưng được phép vượt tới `-Xmx` khi cần để tránh allocation stalls. Nó **không** đặt kích thước cố định cho young generation hoặc old generation và **không** bật non-generational mode. Giá trị cần lựa chọn qua đo đạc, không tự động đặt bằng một tỷ lệ phần trăm cố định.

### 7.2. `ZUncommit` vẫn là chức năng khác, không phải cờ bị xóa

Theo tài liệu Oracle JDK 24, ZGC có thể trả vùng heap không sử dụng về OS. Cơ chế này được điều khiển bằng `ZUncommit` và `ZUncommitDelay`:

```bash
# Tùy chọn khi có mục tiêu latency/memory cụ thể, không bắt buộc.
java -XX:+UseZGC -Xms512m -Xmx2g \
     -XX:-ZUncommit -jar service.jar
```

**Phân biệt:** **`ZGenerational` đã bị loại bỏ**, còn **`ZUncommit`** là một tùy chọn ZGC khác vẫn được mô tả trong tài liệu JDK 24 và những bản mới hơn. Không xóa bừa mọi flag bắt đầu bằng `Z` khi chuyển JDK.

Nếu `-Xms` bằng `-Xmx`, việc uncommit heap dưới mức `-Xms` sẽ không xảy ra. Cấu hình `-Xms = -Xmx` cộng `-XX:+AlwaysPreTouch` có thể hữu ích cho workload ưu tiên latency rất thấp, nhưng đánh đổi **thời gian khởi động và memory commitment**. Hãy đo thay vì áp dụng mặc định.

## 8. Ví dụ ứng dụng Java để thực hành kiểm tra GC

Chương trình sau không dùng API mới, preview hoặc phụ thuộc ngoài. Nó cấp phát một lượng object ngắn hạn và giữ lại một số ít object để mô phỏng workload có hai nhóm tuổi thọ.

**Tệp:** `ZgcFlagMigrationDemo.java`

```java
public class ZgcFlagMigrationDemo {
    private static volatile Object retained;

    public static void main(String[] args) {
        int blocks = args.length == 0
                ? 10_000 : Integer.parseInt(args[0]);

        // Giữ lại khoảng 2 MiB dữ liệu khi vòng lặp hoàn tất.
        byte[][] ring = new byte[32][];
        long checksum = 0;

        for (int i = 0; i < blocks; i++) {
            byte[] data = new byte[64 * 1024];
            data[0] = (byte) i;

            // Object cũ trong vị trí này trở thành garbage.
            ring[i % ring.length] = data;
            checksum += data[0] & 0xff;
        }

        retained = ring; // Tránh ứng dụng loại bỏ tham chiếu sống.
        System.out.println("blocks=" + blocks
                + ", checksum=" + checksum);
    }
}
```

Compile với source level ổn định:

```bash
javac --release 21 ZgcFlagMigrationDemo.java
```

Chạy bằng đúng **JVM JDK 24 trở lên**:

```bash
java -XX:+UseZGC \
     -Xms128m -Xmx256m \
     -Xlog:gc*=info \
     ZgcFlagMigrationDemo 10000
```

Khi `blocks=10000`, tổng lượng mảng `byte[]` được cấp phát trong vòng lặp vào khoảng **625 MiB** (không tính headers và mảng khác), còn `ring` chỉ giữ 32 mảng gần cuối. Điều này giúp GC có cơ hội chạy khi heap giới hạn 256 MiB. **Không được hứa** số minor/major cycles hay thời gian pause cụ thể: JIT, collector, heap ergonomics, OS, mức tải và thời điểm chạy đều có thể ảnh hưởng.

Trường hợp không thấy hoạt động GC như mong đợi, tăng lượng việc ở **môi trường thử nghiệm có kiểm soát**, xem heap logs và tránh lấy một lần chạy để kết luận về hiệu năng collector.

### 8.1. Chạy cùng bytecode trên hai phiên bản JDK

Có thể dùng cùng file `.class` tạo bằng `--release 21` để thử JVM 21 và 24/25/26/27, miễn runtime và module tương thích. Đối chiếu các flag **theo phiên bản**, không dùng một bộ flag chung đã lỗi thời:

```bash
# Lịch sử: nếu CẦN nghiên cứu Generational ZGC trên JDK 21.
# KHÔNG dùng mẫu này cho JDK 24+.
java -XX:+UseZGC -XX:+ZGenerational ZgcFlagMigrationDemo

# JDK 24+: không có ZGenerational.
java -XX:+UseZGC ZgcFlagMigrationDemo
```

Mục tiêu là xác minh **khả năng khởi động và kết quả chương trình**, không giả định performance giữa hai JDK chỉ khác duy nhất JEP 490. Những JDK đó có nhiều thay đổi compiler, GC và runtime khác.

## 9. Tìm cờ cũ trong nơi cấu hình thực sự có hiệu lực

`ZGenerational` thường không nằm trong Java source. Nó có thể đến từ entrypoint, container, service manager, chart triển khai hoặc môi trường của JVM.

| Vị trí có thể chứa cờ | Ví dụ | Rủi ro |
| --- | --- | --- |
| Shell launch script | `java -XX:+ZGenerational ...` | Script cũ dính theo JDK mới |
| `JAVA_TOOL_OPTIONS` | Env tự được VM đọc | Ảnh hưởng nhiều process Java và các lần chạy qua JNI |
| `JDK_JAVA_OPTIONS` | Env được Java launcher đọc | Thêm flag không thấy trong script chính |
| `JAVA_OPTS`/`JVM_OPTS` | Biến **quy ước của ứng dụng**, không phải option chuẩn JVM | Entrypoint/service có thể chèn tùy chọn từ biến này |
| Dockerfile / Compose | `ENV ...`, `command:`, `entrypoint:` | Layer cũ vẫn mang cờ sau khi thay base image |
| Kubernetes / Helm | `env:`, `args:`, values templates | Deployment template dùng chung nhiều services |
| Systemd | `ExecStart`, `Environment`, EnvironmentFile | Service restart trên host khác version có thể fail |
| Maven/Gradle/JVM test fork | Surefire `argLine`, Gradle `jvmArgs`, IDE Run Configuration | Build thành công nhưng test hoặc ứng dụng không chạy |
| Monitoring/agent launcher | Wrapper/daemon flags | Cờ được ghép từ nơi ít người kiểm tra |

Lưu ý: `JAVA_TOOL_OPTIONS` và `JDK_JAVA_OPTIONS` là hai cơ chế JDK có hành vi riêng; `JAVA_OPTS` chỉ có tác dụng nếu entrypoint hoặc build tool **tự đọc biến này**. Không nên coi `JAVA_OPTS` là system property Java chuẩn.

### 9.1. Tìm trong mã cấu hình do đội sở hữu

Ví dụ chạy trong thư mục cấu hình triển khai của **chính dự án**:

```bash
# Linux/macOS:
grep -R -n -- 'ZGenerational' ./deploy ./scripts ./config
```

Trên PowerShell:

```powershell
Get-ChildItem .\deploy, .\scripts, .\config -File -Recurse |
    Select-String -Pattern 'ZGenerational'
```

Hãy điều chỉnh các đường dẫn theo dự án thật. **Đừng chỉ sửa một file `Dockerfile`** nếu Helm chart còn thêm `ZGenerational` lúc chạy. Trong một deployment, so sánh **effective command line** và các env variables cuối cùng trong process.

Không ghi lộ secrets/tokens từ environment vào log CI chỉ để tìm flag. Chỉ cần xác định chỗ đặt `ZGenerational` và bản JDK thực sự được dùng.

## 10. Chẩn đoán startup warning hoặc lỗi VM

### 10.1. Kiểm tra runtime thực tế

```bash
java --version

# Kiểm tra collector được chọn khi chạy một tiến trình đơn giản.
java -XX:+UseZGC -Xlog:gc=info -version
```

Nếu chạy trong Docker/Kubernetes, **thực hiện với image/runtime đã deploy**, không chỉ trên máy dev. `java --version` của máy build có thể khác JVM của container, JVM do server launch hoặc Gradle test worker.

Trên HotSpot, có thể xem process còn sống:

```bash
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
```

`<PID>` là **placeholder**, thay bằng PID của Java process cần chẩn đoán. Output có thể khác theo build/JDK; `VM.command_line` không nhất thiết cho thấy mọi env flag nếu ứng dụng launcher tự biến đổi. Kết hợp kiểm tra effective configuration, stderr startup và GC logs.

### 10.2. Ma trận xử lý triệu chứng

| Quan sát | Khả năng | Hành động |
| --- | --- | --- |
| `Ignoring option ZGenerational; support was removed in 24.0` | VM còn parser tương thích, **bỏ qua cờ cũ** | **Xóa cờ** ngay; không chờ đến khi runtime từ chối |
| `Unrecognized VM option 'ZGenerational'` | Runtime mới không còn nhận option | Xóa cả `+ZGenerational` và `-ZGenerational` khỏi mọi nguồn |
| JVM vẫn chạy nhưng ứng dụng đòi non-generational | Mode đó **không có** từ JDK 24 | Thiết kế lại GC policy/benchmark, không tìm flag thay thế tương đương |
| Không thấy `Using The Z Garbage Collector` trong `-Xlog:gc` | JVM không dùng ZGC hoặc log cấu hình khác | Xác nhận `-XX:+UseZGC`, version, logs, flags thực tế |
| JVM báo conflicting GC options | Chọn đồng thời nhiều collectors như G1 và ZGC | Chọn đúng **một** GC theo cấu hình mục tiêu |
| GC latency/RSS thay đổi sau nâng JDK | Workload, heap ergonomics, VM thay đổi, không nhất thiết do `ZGenerational` | So sánh dữ liệu và GC logs giữa builds |
| Build PASS nhưng deploy fail | Compile không kiểm tra VM flags của process production | Bổ sung smoke test startup với effective VM options |

**Không khuyến nghị:** đặt `-XX:+IgnoreUnrecognizedVMOptions` vào toàn bộ production fleet như workaround. Cách này có thể che lỗi gõ sai các GC, memory hoặc security options khác. Hãy kiểm soát flag theo version, loại bỏ option không còn được hỗ trợ và để JVM báo lỗi cấu hình thật sự.

## 11. Tối ưu heap sau khi bỏ cờ: đo thay vì tìm mode thay thế

Khi một ứng dụng từ JDK 21/22 non-generational ZGC chuyển sang JDK 24+, **cơ chế GC đã thay đổi**. Xóa `-ZGenerational` là bước bắt buộc, nhưng còn phải đánh giá hiệu năng:

1. **Live set:** số byte object vẫn sống khi một chu kỳ GC hoàn tất.
2. **Allocation rate:** object mới được cấp phát nhanh đến đâu; có spike không?
3. **Heap headroom:** phần dung lượng trống cho application cấp phát trong khi GC chạy concurrent.
4. **Allocation stalls:** thread ứng dụng phải chờ GC cấp thêm dung lượng hay chưa?
5. **CPU competition:** GC threads và application threads tranh CPU trong container có quota nhỏ hay không?
6. **Latency mục tiêu:** p95/p99/p99.9 quan trọng hơn thông số “pause trung bình” trong dịch vụ đòi phản hồi nhanh.
7. **Memory footprint:** heap committed, RSS, native memory và cgroup limit không hoàn toàn đồng nghĩa.

### 11.1. Ba cấu hình minh họa (không phải kết luận sẵn)

```bash
# A: Baseline đơn giản cho service 2 GiB heap.
java -XX:+UseZGC -Xmx2g -jar app.jar

# B: Có mục tiêu mềm dưới giới hạn cứng, giữ khoảng trống cho spike.
java -XX:+UseZGC -Xms512m -Xmx2g \
     -XX:SoftMaxHeapSize=1536m -jar app.jar

# C: Ưu tiên latency, tránh heap uncommit liên tục.
java -XX:+UseZGC -Xms2g -Xmx2g \
     -XX:+AlwaysPreTouch -jar app.jar
```

So sánh cùng ứng dụng, cùng JVM build/OS/CPU, cùng memory quota, concurrency và workload. **Cấu hình C** tiêu thụ/chuẩn bị memory lớn hơn từ startup; không phù hợp mặc định cho môi trường scale-to-zero hoặc container thiếu RAM. **B** không bảo đảm RSS luôn dưới 1,5 GiB vì soft heap limit không phải tổng process memory cap.

### 11.2. ZGC không phải lựa chọn tốt nhất tuyệt đối

Generational ZGC đặt ưu tiên lớn vào **low latency** và mở rộng khả năng hoạt động concurrent. Với một ứng dụng chú trọng **throughput** hoặc memory footprint hơn tail latency, G1/Parallel GC hoặc GC khác được JVM hỗ trợ có thể hợp lý hơn.

Đừng chuyển collector chỉ vì thấy cờ `ZGenerational` bị remove. Quyết định phải dựa trên SLO, workload, CPU/memory budget và benchmark. Nếu chuyển từ ZGC sang G1, dùng `-XX:+UseG1GC` theo tài liệu runtime đích và **bỏ `-XX:+UseZGC`**, không dùng `-XX:-ZGenerational`.

## 12. Kiểm thử CI/CD đa JDK để không tái phát lỗi

Giả sử đội ngũ triển khai đồng thời JDK 21 và JDK 25/27 trong một giai đoạn nâng cấp. **Không cố dùng chung một bộ flags cũ** nếu chúng mang ý nghĩa khác nhau theo release.

```text
             Source / application artifact
                         │
               Chọn runtime target
                         │
              ┌──────────┴───────────┐
              │                      │
       Legacy JDK 21            JDK 24+
      (nếu còn dùng)           (chiến lược mới)
              │                      │
  quyết định GC mode          -XX:+UseZGC
  theo yêu cầu riêng          không ZGenerational
              │                      │
              └──────────┬───────────┘
                         │
          Startup smoke test + GC log
                         │
            API/integration/load test
                         │
             Deploy và quan sát SLO
```

### 12.1. Checklist tự động hóa

- **Ghi runtime JDK thực tế:** `java --version` trong mỗi runtime image/runner, không chỉ máy build.
- **Kiểm tra flag text:** cấm `ZGenerational` trong template/env của deployment nhắm JDK 24+.
- **Kiểm thử khởi động:** chạy một Java command ngắn sử dụng chính flags JVM thực tế; phát hiện `Unrecognized VM option`.
- **Kiểm tra collector:** bật `-Xlog:gc` trong môi trường thử; xác minh ZGC được chọn nếu đó là yêu cầu.
- **Giữ codebase độc lập GC mode:** compile một lần với `--release` thích hợp và test ở các JVM mục tiêu; không biến flag runtime thành flag compiler.
- **Theo dõi hiệu năng:** cùng load generator, traffic mix, dữ liệu và container limits; ghi heap, pause metrics, allocation stalls, CPU và p99.
- **Xem release notes của vendor:** việc một obsolete flag còn được cảnh báo/bỏ qua không phải hợp đồng đảm bảo ở bản mới.
- **Bảo mật/vận hành:** giữ image/runtime đang được vá bảo mật, có rollback và quan sát GC sau rollout.

### 12.2. Ví dụ logic chọn flag theo bản JDK

Trong quản trị triển khai, một phương án dễ bảo trì là giữ các cấu hình riêng:

```text
java21-options.conf   → các cờ có hiệu lực trên JDK 21
java25-options.conf   → -XX:+UseZGC -Xmx...
java27-options.conf   → -XX:+UseZGC -Xmx...
```

Khi target chỉ là JDK 24+, **đơn giản hóa thành một tập cờ không có `ZGenerational`** và kiểm thử theo đúng vendor/version. Nếu vẫn cần hỗ trợ JDK 21 trong thời gian chuyển đổi, cấu hình của nhánh đó nên được quản lý rõ và có kế hoạch ngừng sử dụng, không để cờ cũ rò sang JDK mới qua `JAVA_TOOL_OPTIONS`.

## 13. Những nhầm lẫn cần loại bỏ khỏi tài liệu cũ

| Nhận định không còn phù hợp | Sửa thành |
| --- | --- |
| “Bật Generational ZGC trên Java mới bằng `+UseZGC +ZGenerational`.” | **JDK 24+: `-XX:+UseZGC` là đủ** |
| “Muốn quay lại ZGC cổ điển, đặt `-ZGenerational`.” | **Không thể**: non-generational đã bị xóa từ JDK 24 |
| “Java 24 vẫn hỗ trợ hai mode vì cờ cũ có warning.” | Warning chỉ có thể là cơ chế nhận diện **obsolete flag** |
| “JDK 24 xóa cờ thì mọi build 24/25 đều crash ngay khi truyền cờ.” | Không chính xác: một số build **bỏ qua kèm warning**, bản mới hơn có thể crash |
| “Không đặt `ZGenerational` nghĩa là quay về non-generational.” | **Sai**: ZGC JDK 24+ luôn generational |
| “Generational ZGC là GC mặc định của mọi ứng dụng Java.” | **Sai**: phải phân biệt chọn GC với mode bên trong ZGC |
| “Tất cả flag bắt đầu `Z` đã bị xóa.” | `ZUncommit`, `ZUncommitDelay` và các option ZGC khác vẫn có phạm vi sử dụng |
| “`-XX:+IgnoreUnrecognizedVMOptions` là lời giải nâng cấp tốt.” | Nên **xóa option lỗi thời**, không vô hiệu hóa kiểm tra JVM flags |
| “Cứ chọn ZGC sẽ giảm mọi p99 mà không cần thêm RAM.” | Phải có **headroom** và benchmark; collector có chi phí CPU/memory riêng |

## 14. Câu hỏi tự đánh giá và bài thực hành

**Bài 1 — đọc bảng tương thích.** Trình bày trạng thái `ZGenerational` trên JDK 21, 22, 23, 24 và 27. Giải thích tại sao “được nhận nhưng bị bỏ qua” khác “được hỗ trợ và có tác dụng”.

**Bài 2 — sửa launch script.** Một script có:

```bash
java -XX:+UseZGC -XX:+ZGenerational -Xmx4g -jar api.jar
```

Hãy viết lại cho JDK 25/27 mà vẫn chọn ZGC. Nêu lý do không cần thêm `--enable-preview`.

**Bài 3 — xử lý mode đã bị xóa.** Một service cũ chạy JDK 23 với `-XX:-ZGenerational` và throughput tốt. Khi chuyển JDK 26, nên làm gì ngoài việc xóa cờ để xác định collector/heap settings thích hợp?

**Bài 4 — tìm flag ẩn.** Một container chạy bình thường khi gọi `java --version` trên host nhưng báo `Unrecognized VM option ZGenerational` trong Kubernetes. Lập danh sách thứ tự kiểm tra Dockerfile, `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS`, Helm values và entrypoint.

**Bài 5 — xác minh Generational ZGC.** Chạy `ZgcFlagMigrationDemo` bằng JDK 24+ với `-XX:+UseZGC -Xlog:gc*`, đọc GC logs và giải thích vì sao không nhất thiết nhìn thấy số lần minor/major bằng một con số định trước.

**Bài 6 — heap headroom.** Với service có live set 1,5 GiB và các đợt allocation tăng đột biến, so sánh ý nghĩa `-Xmx=2g`, `-Xmx=4g` và `SoftMaxHeapSize`. Nêu vì sao soft max không thay cho hard memory limit.

**Bài 7 — phân biệt Java compiler và JVM.** Vì sao `javac --release 21` không khiến JVM 27 chấp nhận `-XX:-ZGenerational`? Tầng nào quyết định ý nghĩa của GC flag?

**Bài 8 — migration checklist.** Viết một test pipeline bảo đảm mọi image nhắm JDK 24+ không chứa `ZGenerational`, khởi động với đúng GC và không vi phạm p99 latency SLO sau nâng cấp.

## 15. Nguồn chính thức và dữ liệu kiểm chứng theo phiên bản

1. [OpenJDK JEP 439 — Generational ZGC](https://openjdk.org/jeps/439): chế độ generational được đưa vào từ Java 21, ban đầu là lựa chọn có thể bật.
2. [OpenJDK JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474): chuyển default mode của ZGC ở Java 23; deprecate non-generational mode.
3. [OpenJDK JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490): xóa mode non-generational trong Java 24.
4. [Oracle JDK 24 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): xác nhận `ZGenerational` đã bị remove; `-Xmx`, `SoftMaxHeapSize`, `ZUncommit`/delay, large pages và các hướng tối ưu còn áp dụng.
5. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): xác nhận JEP 490 trong JDK 24, phân biệt với các tính năng preview.
6. [Oracle JDK 23 — Available Collectors](https://docs.oracle.com/en/java/javase/23/gctuning/available-collectors.html): tài liệu lịch sử xác nhận JDK 23 mặc định generational và mode cũ deprecated, chỉ dùng để hiểu quá trình migrate.
7. [Oracle JDK 27 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html): vẫn ghi nhận mốc loại bỏ non-generational ZGC tại JDK 24.
8. [Oracle JDK 25 — The `java` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): cách chọn collector với `-XX:+UseZGC` cùng các ZGC tuning flags được hỗ trợ.
9. [Inside Java — Introducing Generational ZGC](https://inside.java/2023/11/28/gen-zgc-explainer/): mô tả nguyên tắc generations, memory headroom và phương pháp đo GC.
10. [JDK 24/25/26/27 — Ví dụ output theo JVM thực tế](https://ankurm.com/git.app/asmhatre/javademos/src/branch/main/docs/output/88-zgc-generational.txt): ví dụ một số build cảnh báo/bỏ qua `ZGenerational` ở JDK 24/25 nhưng từ chối ở 26/27. Dùng như dữ liệu quan sát **theo build**, không thay thế đặc tả chính thức.

**Ghi nhớ:** từ **JDK 24**, ZGC **chỉ còn generational**. **Giữ `-XX:+UseZGC`, xóa hoàn toàn `-XX:±ZGenerational`** khỏi cấu hình nhắm JDK 24+, và kiểm tra cả warning lẫn startup failures trên runtime thực tế. Không có một “mode non-generational tương đương” để bật lại. Sau khi bỏ flag, kiểm thử ZGC trên workload thật với **heap headroom, GC logging, tail latency, CPU và memory usage**, thay vì dựa vào công thức tuning của một mode đã được loại bỏ.
