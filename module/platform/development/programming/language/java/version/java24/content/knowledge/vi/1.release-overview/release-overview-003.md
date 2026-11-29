# Bản đồ 24 JEP của JDK 24 theo nhóm ngôn ngữ, thư viện và JVM

> **Chương:** Tổng quan Java 24  
> **Phạm vi:** 24 JEP của bản phát hành JDK 24, đối chiếu trạng thái sử dụng đến **tháng 11/2026**.  
> **Nguyên tắc:** Phân biệt tình trạng **khi phát hành JDK 24** với tình trạng **ở các JDK mới hơn** để không dùng lại hướng dẫn preview, incubator hay tùy chọn JVM đã thay đổi.

## 1. Vì sao cần bản đồ 24 JEP?

JDK 24 được phát hành ngày **18/03/2025** với **24 JDK Enhancement Proposals (JEP)**. Các JEP thuộc nhiều lớp khác nhau: cú pháp Java, API chuẩn, API đang thử nghiệm, quản lý bộ nhớ, khởi động JVM, mật mã và các thay đổi tương thích. Vì vậy, câu “JDK 24 có 24 tính năng mới” **không** có nghĩa mọi tính năng đều là API ổn định, đều cần bật bằng cờ dòng lệnh, hay đều đem lại tăng hiệu năng cho mọi ứng dụng.

Bản đồ này giúp trả lời bốn câu hỏi khi phát triển trên JDK mới:

1. **Tính năng nằm ở đâu?** Thay đổi cú pháp, thư viện, JVM/GC, bảo mật hay công cụ?
2. **Trạng thái ở JDK 24 là gì?** Đã đưa vào sử dụng chính thức, preview, incubator hay experimental?
3. **Ở thời điểm hiện nay còn áp dụng thế nào?** Những preview của JDK 24 có thể đã trở thành API/ngôn ngữ chính thức trong JDK 25; một số khác vẫn đang thay đổi ở JDK 27.
4. **Cần kiểm thử điều gì?** Tính tương thích, mã phụ thuộc phiên bản, hiệu năng thực đo, bảo mật, hoặc quy trình đóng gói và triển khai?

### 1.1. Phân bố theo lĩnh vực

| Lĩnh vực | Số JEP | Trọng tâm |
|---|---:|---|
| Ngôn ngữ Java | **4** | `instanceof`/`switch`, constructor, module import, chương trình nguồn đơn giản |
| Thư viện và lập trình đồng thời | **5** | Class-File API, Stream Gatherers, Scoped Values, Vector API, Structured Concurrency |
| Thư viện bảo mật và mật mã | **3** | KDF, ML-KEM, ML-DSA |
| JVM, GC và hiệu năng | **6** | Shenandoah, object header, G1, AOT, ZGC, virtual threads |
| Công cụ, tương thích và lộ trình loại bỏ | **6** | JNI, kiến trúc x86 32-bit, Security Manager, `jlink`, `Unsafe` |
| **Tổng cộng** | **24** | |

### 1.2. Hiểu đúng nhãn trạng thái

| Nhãn tại JDK 24 | Số JEP | Ý nghĩa đối với lập trình viên |
|---|---:|---|
| **Preview** | **7** | Cần `--enable-preview` khi biên dịch/chạy mã dùng tính năng preview tương ứng; hình thức và API có thể đổi giữa các bản JDK. |
| **Incubator** | **1** | API nằm trong module ươm tạo, thường phải khai báo `--add-modules`; không phải Java SE API đã chốt. |
| **Experimental** | **2** | Cơ chế JVM/GC đang thực nghiệm, cần tùy chọn JVM và kiểm thử thực tế; **không đồng nghĩa** với Java language preview. |
| **Các JEP còn lại** | **14** | Thay đổi đã được tích hợp vào JDK 24, gồm API chuẩn, tối ưu JVM, công cụ, cảnh báo và loại bỏ. Một số vẫn là cơ chế **tùy cấu hình** hoặc phụ thuộc bản phân phối JDK. |

Số lần preview trong tên JEP là **số vòng thử nghiệm của riêng tính năng đó**, không phải số phiên bản JDK cần đợi. Một JEP “chính thức” cũng không tự động bảo đảm tương thích với mọi thư viện, trình giám sát hay bản phân phối JDK.

## 2. Bản đồ đầy đủ 24 JEP

Các bảng dưới đây mô tả **đúng trạng thái tại JDK 24**; cột “Ứng dụng thực tế” tập trung vào các quyết định còn hữu ích khi chọn JDK hiện nay.

### 2.1. Nhóm ngôn ngữ Java — 4 JEP

| JEP | Trạng thái ở JDK 24 | Thay đổi chính | Ứng dụng thực tế và lưu ý hiện nay |
|---|---|---|---|
| [488 — Primitive Types in Patterns, `instanceof`, and `switch`](https://openjdk.org/jeps/488) | **Second Preview** | Mở rộng pattern matching và `switch` cho kiểu nguyên thủy, cùng các quy tắc kiểm tra chuyển đổi an toàn. | Phù hợp khi cần xử lý dữ liệu số bằng pattern. **Đến JDK 27 vẫn là Fifth Preview** (JEP 532); giữ giới hạn trong mã thử nghiệm hoặc đánh giá tính tương thích theo bản JDK. |
| [492 — Flexible Constructor Bodies](https://openjdk.org/jeps/492) | **Third Preview** | Cho phép một số câu lệnh xuất hiện trước lời gọi `super(...)`/`this(...)`, với ràng buộc về truy cập đối tượng đang khởi tạo. | Có ích khi kiểm tra dữ liệu hoặc thiết lập trường trước khi gọi constructor lớp cha. **Đã thành tính năng chuẩn trong JDK 25** (JEP 513). |
| [494 — Module Import Declarations](https://openjdk.org/jeps/494) | **Second Preview** | Cho phép `import module ...` để nhập các package mà module xuất ra. | Giảm khai báo import cho ví dụ và mã dùng nhiều API của module; vẫn cần hiểu JPMS và xung đột tên. **Chuẩn từ JDK 25** (JEP 511). |
| [495 — Simple Source Files and Instance Main Methods](https://openjdk.org/jeps/495) | **Fourth Preview** | Đơn giản hóa điểm vào chương trình và khai báo mã nguồn nhỏ để học/viết tiện ích. | **Chuẩn từ JDK 25**, với tên **Compact Source Files and Instance `main` Methods** (JEP 512). Cách dùng lớp `IO` đã được điều chỉnh trong JDK 25; không sao chép nguyên ví dụ `println(...)` của preview JDK 24 sang JDK mới khi chưa sửa. |

**Điểm cần nhớ:** Trong JDK 24, **cả 4 JEP ngôn ngữ đều là preview**; không có cú pháp ngôn ngữ mới nào trong nhóm này đã được chốt thành chuẩn tại chính JDK 24. Khi viết ứng dụng dài hạn, có thể dùng ba tính năng đã chuẩn hóa ở JDK 25+ mà không cần cờ preview, nhưng primitive patterns vẫn phải quản lý phụ thuộc phiên bản.

### 2.2. Nhóm thư viện và đồng thời — 5 JEP

| JEP | Trạng thái ở JDK 24 | Thay đổi chính | Ứng dụng thực tế và lưu ý hiện nay |
|---|---|---|---|
| [484 — Class-File API](https://openjdk.org/jeps/484) | **Chuẩn** | API `java.lang.classfile` để đọc, tạo và biến đổi định dạng `.class`; theo kịp sự tiến hóa của Java class file. | Viết công cụ phân tích bytecode, instrumentation, build tools. Kiểm tra yêu cầu hỗ trợ phiên bản class file và chi phí chuyển từ ASM hoặc thư viện đang dùng. |
| [485 — Stream Gatherers](https://openjdk.org/jeps/485) | **Chuẩn** | Bổ sung phép biến đổi trung gian tùy chỉnh qua `Stream.gather(...)` và `Gatherer`. | Gom cửa sổ dữ liệu, tích lũy theo tiền tố, biến đổi bất đồng bộ có giới hạn. Dùng ngay với JDK 24+; vẫn phải đánh giá bộ nhớ và thứ tự kết quả. |
| [487 — Scoped Values](https://openjdk.org/jeps/487) | **Fourth Preview** | Truyền ngữ cảnh bất biến theo phạm vi thực thi, kể cả tới tác vụ con trong các mô hình được hỗ trợ. | Truyền trace ID, tenant/context tới lời gọi sâu mà không cần truyền tham số qua mọi tầng. **Đã chuẩn trong JDK 25** (JEP 506); ưu tiên API chuẩn khi ứng dụng chạy JDK 25+. |
| [489 — Vector API](https://openjdk.org/jeps/489) | **Ninth Incubator** | API vector hóa phép tính trên CPU hỗ trợ SIMD, trong module `jdk.incubator.vector`. | Xử lý số học, tín hiệu, mảng lớn sau benchmark. **JDK 27 vẫn là Twelfth Incubator** (JEP 537): chưa nên coi là Java SE API ổn định. |
| [499 — Structured Concurrency](https://openjdk.org/jeps/499) | **Fourth Preview** | Quản lý nhiều tác vụ liên quan như một phạm vi công việc, cải thiện chờ kết quả, lỗi và hủy. | Dịch vụ cần gọi nhiều nguồn đồng thời. **JDK 27 vẫn là Seventh Preview** (JEP 533); API đã thay đổi qua các vòng preview nên phải dùng đúng tài liệu phiên bản mục tiêu. |

Trong nhóm này, **Class-File API** và **Stream Gatherers** là hai API có thể dùng chính thức ngay từ JDK 24. **Scoped Values** thích hợp cho ngữ cảnh theo lời gọi; nó không thay thế trực tiếp mọi trường hợp `ThreadLocal`, đặc biệt dữ liệu cần thay đổi. **Structured Concurrency** bổ sung cấu trúc quản lý tác vụ, còn **virtual threads** cung cấp cơ chế thực thi các tác vụ đó: chúng giải quyết hai vấn đề khác nhau.

### 2.3. Nhóm thư viện bảo mật và mật mã — 3 JEP

| JEP | Trạng thái ở JDK 24 | Thay đổi chính | Ứng dụng thực tế và lưu ý hiện nay |
|---|---|---|---|
| [478 — Key Derivation Function API](https://openjdk.org/jeps/478) | **Preview** | API tiêu chuẩn hóa truy cập hàm dẫn xuất khóa (KDF), hỗ trợ các trường hợp như HKDF. | Dẫn xuất khóa cho giao thức ứng dụng. **Chuẩn từ JDK 25** (JEP 510); cần chọn đúng thông số thuật toán, nguồn entropy và giao thức, không dùng KDF như hàm băm mật khẩu theo thói quen. |
| [496 — ML-KEM](https://openjdk.org/jeps/496) | **Chuẩn** | Bổ sung thuật toán **Module-Lattice-Based Key Encapsulation Mechanism**, theo NIST **FIPS 203**. | Hỗ trợ cơ chế đóng gói khóa hậu lượng tử trong hệ thống/giao thức được thiết kế tương thích. Không đồng nghĩa mọi kết nối TLS tự chuyển sang ML-KEM ở JDK 24. |
| [497 — ML-DSA](https://openjdk.org/jeps/497) | **Chuẩn** | Bổ sung thuật toán **Module-Lattice-Based Digital Signature Algorithm**, theo NIST **FIPS 204**. | Chữ ký số hậu lượng tử cho trường hợp cần xác thực và tính toàn vẹn; đánh giá kích thước khóa/chữ ký, chuẩn tương tác và vòng đời chứng thư. |

**Không đánh đồng cơ chế mật mã với giao thức.** ML-KEM để thiết lập/chuyển giao bí mật, ML-DSA để ký/xác minh. Có thuật toán trong JDK là một điều kiện hỗ trợ; để có kết nối hay chứng thư hậu lượng tử trong sản phẩm còn cần giao thức, cấu hình phía đối tác, lựa chọn thuật toán, kiểm thử tương tác và lộ trình chuyển đổi. Ví dụ, hỗ trợ **trao đổi khóa lai hậu lượng tử cho TLS 1.3** được bổ sung ở JDK 27 (JEP 527), là thay đổi khác với JEP 496 của JDK 24.

### 2.4. Nhóm JVM, GC và hiệu năng — 6 JEP

| JEP | Trạng thái ở JDK 24 | Thay đổi chính | Ứng dụng thực tế và lưu ý hiện nay |
|---|---|---|---|
| [404 — Generational Shenandoah](https://openjdk.org/jeps/404) | **Experimental** | Thử nghiệm phân thế hệ cho Shenandoah GC nhằm cải thiện thông lượng và sử dụng bộ nhớ trong tải phù hợp. | Chỉ dùng khi JDK/bản phân phối có Shenandoah, sau benchmark GC. **Trở thành chế độ sản phẩm từ JDK 25** (JEP 521); không mặc định rằng đó là GC được bật. |
| [450 — Compact Object Headers](https://openjdk.org/jeps/450) | **Experimental** | Thu gọn phần header của đối tượng HotSpot 64-bit xuống 64 bit trong điều kiện hỗ trợ. | Có thể giảm heap cho ứng dụng nhiều đối tượng nhỏ. **Tính năng sản phẩm từ JDK 25** (JEP 519); **bật mặc định ở JDK 27** (JEP 534), nên kiểm tra thư viện/agent và số đo bộ nhớ khi nâng cấp. |
| [475 — Late Barrier Expansion for G1](https://openjdk.org/jeps/475) | **Đã tích hợp** | Dời việc mở rộng các barrier của G1 sang giai đoạn muộn hơn trong pipeline C2 JIT. | Tối ưu nội bộ G1; không có API ứng dụng mới. Kiểm chứng bằng benchmark/JFR trong tải thật, không suy ra tốc độ tăng cố định. |
| [483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) | **Đã tích hợp, sử dụng qua cấu hình AOT** | Lưu trạng thái tải/liên kết class để tái dùng, giảm một phần công việc khởi động và warmup JVM. | Hữu ích với dịch vụ khởi động thường xuyên hoặc cold start. JDK 25 tiếp tục cải thiện thao tác tạo AOT cache (JEP 514), vì vậy dùng tài liệu dòng lệnh đúng phiên bản và đo cả thời gian tạo cache, độ tương thích khi triển khai. |
| [490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) | **Đã tích hợp** | Loại bỏ chế độ ZGC không phân thế hệ, giữ chế độ generational ZGC. | Kiểm tra và bỏ cấu hình cũ không còn được hỗ trợ; benchmark pause time, throughput và heap sizing sau nâng cấp. |
| [491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) | **Đã tích hợp** | Cho phép virtual thread đang chặn trong `synchronized` nhả carrier/platform thread trong các trường hợp được hỗ trợ. | Dịch vụ nhiều tác vụ I/O dùng virtual threads được mở rộng tốt hơn khi có `synchronized`. Không giải quyết tranh chấp khóa; native/foreign calls và các tình huống khác vẫn cần quan sát riêng. |

Nhóm JVM thường mang lại giá trị mà **không cần sửa mã ứng dụng**, nhưng hiệu quả phụ thuộc workload, cấu hình VM và JDK cụ thể. Với tối ưu heap hoặc AOT, kết luận chỉ nên dựa trên các lần đo có đối chứng; với GC, xem thêm độ trễ đuôi và thông lượng thay vì chỉ nhìn thời gian trung bình.

### 2.5. Nhóm công cụ, tương thích và lộ trình loại bỏ — 6 JEP

| JEP | Trạng thái ở JDK 24 | Thay đổi chính | Ứng dụng thực tế và lưu ý hiện nay |
|---|---|---|---|
| [472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) | **Đã tích hợp, phát cảnh báo** | Cảnh báo việc dùng Java Native Interface; đồng bộ hóa hướng cảnh báo với Foreign Function & Memory API để chuẩn bị cơ chế kiểm soát native access. | Kiểm kê JNI/JNA, thư viện native và agent; chỉ bật quyền native cần thiết theo tài liệu JDK hiện dùng và kiểm tra cảnh báo trên CI. |
| [479 — Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479) | **Đã loại bỏ** | Loại bỏ cổng JDK Windows 32-bit x86. | Với hệ thống cũ, lập kế hoạch chuyển sang JVM/OS 64-bit được hỗ trợ; không thiết kế đường triển khai mới dựa vào cổng đã bỏ. |
| [486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486) | **Đã vô hiệu hóa vĩnh viễn** | Không còn cơ chế bật lại Java Security Manager như một giải pháp sandbox trong JDK 24. | Thay bằng kiểm soát cô lập từ hệ điều hành/container, phân quyền dịch vụ và kiểm tra input; loại bỏ phụ thuộc vào policy/Security Manager cũ. |
| [493 — Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493) | **Đã tích hợp, phụ thuộc cấu hình build JDK** | Cho phép `jlink` tạo runtime image từ JDK được xây dựng hỗ trợ liên kết không cần các file JMOD riêng. | Giảm kích thước bản phân phối JDK trong một số mô hình đóng gói. **Không phải mọi JDK 24 đều bật sẵn cơ chế này**; xác nhận khả năng của bản phân phối và quy trình build. |
| [498 — Warn upon Use of Memory-Access Methods in `sun.misc.Unsafe`](https://openjdk.org/jeps/498) | **Đã tích hợp, phát cảnh báo** | Cảnh báo các phương thức truy cập bộ nhớ của `sun.misc.Unsafe` đang hướng tới loại bỏ. | Ưu tiên API được hỗ trợ như `VarHandle` hoặc Foreign Function & Memory API tùy tình huống; rà soát các thư viện/agent còn phụ thuộc `Unsafe`. |
| [501 — Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501) | **Deprecated for removal** | Đánh dấu các cổng x86 32-bit còn lại chuẩn bị loại bỏ. | Đây là bước chuyển tiếp lịch sử: **JDK 25 đã loại bỏ cổng x86 32-bit còn lại** (JEP 503). Kiến trúc mới cần chọn nền tảng 64-bit hỗ trợ. |

Các JEP 472 và 498 chủ yếu giúp **phát hiện nợ kỹ thuật trước khi nâng cấp**. Những cảnh báo về JNI và `Unsafe` không có nghĩa mọi thư viện native bị cấm ngay từ JDK 24; cách bật quyền và chính sách hạn chế phải kiểm tra theo phiên bản hiện đang chạy. Hai JEP về x86 32-bit ghi lại lộ trình chuyển đổi; không nên xem cách chạy các cổng cũ là kiến thức triển khai còn hợp lệ.

## 3. Tính năng nào nên học và dùng trước?

Có thể chia thành ba hướng lựa chọn theo tính ổn định và giá trị thực tế.

| Mục tiêu | Ưu tiên | Vì sao | Kiểm tra trước khi triển khai |
|---|---|---|---|
| Xử lý dữ liệu trong Java Stream | **JEP 485 — Stream Gatherers** | API chuẩn từ JDK 24, giúp tạo các phép biến đổi trung gian có trạng thái. | Tính đúng của window, giới hạn bộ nhớ, thứ tự, hiệu quả so với pipeline hiện tại. |
| Công cụ bytecode, agent, build | **JEP 484 — Class-File API** | API chuẩn, tránh tự viết parser cho định dạng `.class`. | Phiên bản class file, hiệu năng, kiểm thử công cụ biến đổi bytecode. |
| Dịch vụ nhiều yêu cầu đồng thời | **JEP 491**, kết hợp virtual threads chuẩn từ JDK 21 | Giảm trường hợp carrier bị giữ khi blocking trong `synchronized`. | Throughput, lock contention, native libraries, thread dumps/JFR. |
| Ngữ cảnh lời gọi bất biến | **Scoped Values**, ưu tiên **JDK 25+** | API đã chuẩn hóa, hữu ích cho trace ID và dữ liệu theo request. | Vòng đời context, không rò dữ liệu giữa request, cách truyền cho child tasks. |
| Tăng tốc khởi động và giảm footprint | **JEP 483, 450** cùng cải tiến kế tiếp | AOT cache và compact headers có thể mang lại lợi ích trực tiếp theo workload. | Cold start, RSS/heap, số lượng đối tượng, độ tương thích agent, quy trình tạo cache. |
| Mật mã hậu lượng tử | **JEP 496, 497**, và KDF chuẩn JDK 25+ | Có hỗ trợ thuật toán theo các chuẩn NIST hiện hành. | Giao thức thực dùng, provider, kích thước dữ liệu, chính sách bảo mật, tương tác hệ thống khác. |
| Thử nghiệm API chưa chuẩn | **JEP 488, 489, 499** | Có giá trị nghiên cứu và benchmark, nhưng vẫn còn preview/incubator tại JDK 27. | Tính sẵn có theo JDK, thay đổi API, phương án thay thế ổn định. |

### 3.1. Ví dụ dùng ngay: gom các phần tử Stream thành lô

Ví dụ sau chạy trên **JDK 24 trở lên**, không cần `--enable-preview` hoặc module incubator:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GatherExample {
    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
                .gather(Gatherers.windowFixed(3))
                .toList();

        System.out.println(batches);
        // [[1, 2, 3], [4, 5, 6], [7, 8]]
    }
}
```

```bash
javac GatherExample.java
java GatherExample
```

`windowFixed(3)` phát lô cuối có thể **ít hơn 3 phần tử**. Nếu cần xử lý theo lô với side effect như ghi database, cần thiết kế retry, idempotency và ranh giới transaction riêng; `Gatherer` chỉ xử lý biến đổi luồng dữ liệu.

### 3.2. Ví dụ dùng ngay: kiểm tra danh sách method trong class file

Ví dụ dùng **Class-File API chuẩn** từ JDK 24 để đọc metadata, không phụ thuộc thư viện đọc bytecode ngoài:

```java
import java.lang.classfile.ClassFile;
import java.nio.file.Files;
import java.nio.file.Path;

public class InspectClass {
    public static void main(String[] args) throws Exception {
        byte[] bytes = Files.readAllBytes(Path.of(args[0]));
        var model = ClassFile.of().parse(bytes);
        model.methods().forEach(method ->
                System.out.println(method.methodName().stringValue()));
    }
}
```

```bash
javac InspectClass.java
java InspectClass GatherExample.class
```

Trong công cụ thực tế, cần xử lý ngoại lệ file/class file sai định dạng và giới hạn dung lượng input. Khi biến đổi bytecode, phải kiểm thử lại verify/linking của JVM và các thuộc tính liên quan; đọc được `.class` không đồng nghĩa bản biến đổi sẽ hợp lệ.

### 3.3. Ví dụ dùng API hiện hành: Scoped Values trên JDK 25+

Trong JDK 24, Scoped Values là preview; từ **JDK 25** API này đã chuẩn. Ví dụ dưới đây dùng dạng API chuẩn, **không dành cho việc sao chép ngược nguyên xi về JDK 24**:

```java
public class RequestContextExample {
    private static final ScopedValue<String> TRACE_ID = ScopedValue.newInstance();

    static void process() {
        System.out.println("trace=" + TRACE_ID.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(TRACE_ID, "req-42").run(RequestContextExample::process);
    }
}
```

Giá trị được gắn **chỉ trong phạm vi gọi `run(...)`**. Không lưu thông tin có thể thay đổi của request vào biến static dùng chung; nếu muốn truyền ngữ cảnh qua các tác vụ song song, cần xác nhận quy tắc kế thừa context của API đang sử dụng.

## 4. Thực hành với preview, incubator và tùy chọn JVM

### 4.1. Lệnh preview phải khớp phiên bản

Nếu đang **thử nghiệm một tính năng preview của chính JDK 24**, hãy biên dịch/chạy trên JDK 24 và khai báo rõ preview:

```bash
# Ví dụ cho file sử dụng cú pháp preview trong JDK 24
javac --enable-preview --release 24 PreviewExample.java
java --enable-preview PreviewExample
```

Ví dụ tên file là minh họa cho quy trình; không phải mã ví dụ ở phần 3 vốn dùng API chuẩn. **Không dùng file `.class` biên dịch với preview của JDK 24 như một artifact có thể chạy tùy ý trên JDK 25/26/27.** Bytecode dùng preview gắn với phiên bản class file tương ứng; cần biên dịch lại, kiểm thử lại và điều chỉnh cú pháp/API nếu lên JDK mới. Khi nâng lên JDK 25+ để dùng Flexible Constructor Bodies, Module Import Declarations hoặc Compact Source Files, có thể bỏ cờ preview **cho chính các tính năng đã thành chuẩn**.

### 4.2. Vector API dùng incubator module, không phải preview flag

Với ví dụ **dùng Vector API trên JDK 24**, cần module `jdk.incubator.vector`:

```bash
javac --add-modules jdk.incubator.vector VectorExample.java
java --add-modules jdk.incubator.vector VectorExample
```

`--add-modules` cho module incubator giải quyết **khác** với `--enable-preview` của ngôn ngữ/API preview. Vì Vector API vẫn là incubator ở JDK 27, hãy cô lập mã dùng nó sau giao diện nội bộ, kiểm thử kết quả số học, và benchmark với nhiều CPU/kiến trúc trước khi chọn triển khai chính thức.

### 4.3. Thử nghiệm JVM không tự động mang lại lợi ích

- Với **Generational Shenandoah** và **Compact Object Headers**, cách bật experimental trên JDK 24 khác cách cấu hình ở JDK 25+; tham chiếu đúng tài liệu `java`/GC cho **phiên bản và bản phân phối JDK đang chạy**. Compact Object Headers đã bật mặc định trong JDK 27 nên không nên lặp lại hướng dẫn bật experimental cũ.
- Với **AOT Class Loading & Linking**, cache cần phản ánh tập class và đường chạy được dùng trong giai đoạn đào tạo. Lệch cấu hình JVM, class path/module path hoặc instrumentation giữa giai đoạn tạo và dùng cache có thể khiến cache không được dùng; JDK 25+ đã có cải tiến quy trình tạo cache.
- Với **virtual threads**, cải thiện pinning ở JDK 24 không làm biến mất tranh chấp monitor; nếu nhiều công việc cùng giữ một khóa, chúng vẫn phải tuần tự hóa phần quan trọng. Kiểm tra JFR/thread dumps cùng tốc độ xử lý yêu cầu và mức sử dụng carrier threads.

## 5. Đọc JDK 24 dưới góc nhìn JDK 27 (tháng 11/2026)

JDK 24 là một **mốc phát hành**, không phải trạng thái cuối cùng của mọi JEP. Để chỉ học những kiến thức còn áp dụng, nên phân loại sự tiến hóa thành các nhóm sau:

| Tính năng từng xuất hiện ở JDK 24 | Tình trạng đã được xác nhận ở JDK mới hơn | Quyết định hiện nay |
|---|---|---|
| Flexible Constructor Bodies (492), Module Import Declarations (494), Simple Source Files (495) | **Chuẩn ở JDK 25**: JEP 513, 511, 512. Tính năng cuối được đổi tên thành **Compact Source Files and Instance `main` Methods**. | Ưu tiên cú pháp và tài liệu JDK 25+ khi viết mã mới; lưu ý thay đổi về `IO`. |
| Scoped Values (487), Key Derivation Function API (478) | **API chuẩn ở JDK 25**: JEP 506, 510. | Dùng tài liệu API chuẩn JDK 25+ và kiểm thử phần tích hợp theo phiên bản mục tiêu. |
| Compact Object Headers (450), Generational Shenandoah (404) | **Tính năng sản phẩm từ JDK 25** (JEP 519, 521); Compact Object Headers **mặc định ở JDK 27** (JEP 534). | Không dùng cờ experimental từ JDK 24 như cấu hình chung cho mọi phiên bản; so sánh hiệu năng và khả năng hỗ trợ của runtime. |
| Primitive patterns (488) | **Fifth Preview ở JDK 27** (JEP 532). | Chưa coi là cú pháp ổn định của Java SE; giới hạn phụ thuộc phiên bản. |
| Structured Concurrency (499) | **Seventh Preview ở JDK 27** (JEP 533). | Không dùng hướng dẫn API JDK 24 làm mẫu mặc định cho JDK 27. |
| Vector API (489) | **Twelfth Incubator ở JDK 27** (JEP 537). | Tiếp tục coi là API đang ươm tạo và chuẩn bị phương án thay thế. |
| AOT Class Loading & Linking (483) | Các cải tiến AOT tiếp theo từ **JDK 25** (JEP 514/515). | Tối ưu theo workflow AOT của bản JDK triển khai, đo cold start và warmup thực tế. |
| Các cổng x86 32-bit (479, 501) | Cổng còn lại **bị loại bỏ ở JDK 25** (JEP 503). | Không dựa vào hướng dẫn cấu hình cổng x86 32-bit lịch sử. |
| ML-KEM/ML-DSA (496/497) | Tiếp tục là nền tảng thuật toán hậu lượng tử; **JDK 27** bổ sung hỗ trợ **TLS 1.3 hybrid key exchange** (JEP 527). | Phân biệt API thuật toán với việc giao thức đang thương lượng cơ chế nào. |

### 5.1. Quy trình kiểm chứng khi nâng cấp ứng dụng

1. **Chốt runtime mục tiêu**: xác nhận phiên bản Java, vendor, kiến trúc CPU/OS và yêu cầu hỗ trợ dài hạn. Không lấy mặc định rằng bản phát hành gần nhất phù hợp mọi chính sách vận hành.
2. **Lập bảng phụ thuộc theo JEP**: đánh dấu API chuẩn, preview, incubator, tùy chọn HotSpot và các API nội bộ (`Unsafe`, JNI). Tìm trong mã nguồn, thư viện phụ thuộc và JVM startup flags.
3. **Biên dịch và chạy kiểm thử trên JDK đích**: gồm unit, integration, serialization, bytecode instrumentation, native calls và các trường hợp khởi động/container thực tế. Với preview cần sửa mã và tái biên dịch cho đúng phiên bản.
4. **Kiểm tra hiệu năng theo cùng workload**: so sánh p50/p95/p99 latency, CPU, RSS/heap, GC pause, throughput, thời gian khởi động và warmup. Giữ nguyên dữ liệu tải, cấu hình tài nguyên và điều kiện đo khi so sánh.
5. **Kiểm tra tương thích và bảo mật**: quan sát cảnh báo JNI/`Unsafe`, xác nhận hỗ trợ provider và giao thức mã hóa, loại bỏ giả định về Security Manager và các cổng x86 32-bit đã bị loại bỏ.
6. **Nâng cấp có thể quay lui**: ghi lại cấu hình JVM, đầu ra benchmark và bộ dữ liệu kiểm thử; kiểm tra tình trạng hỗ trợ của các thư viện/framework trước khi đưa vào môi trường sản xuất.

### 5.2. Câu hỏi chọn giải pháp qua tình huống

**Tình huống A — Xử lý một luồng sự kiện thành batch 500 phần tử:** Dùng `Gatherers.windowFixed(500)` là lựa chọn hợp lý khi dữ liệu đã ở dạng `Stream` và mỗi batch được xử lý tiếp. Nếu cần giữ trạng thái bền vững hoặc bảo đảm giao dịch khi lỗi, phải thiết kế ở tầng xử lý/queue/database; Gatherers không cung cấp transaction tự động.

**Tình huống B — API gateway dùng virtual threads nhưng throughput thấp:** Trên JDK 24+ không nên mặc định quy kết mọi vấn đề cho pinning do `synchronized`. Cần đo khóa đang tranh chấp, thời gian chờ I/O, giới hạn connection pool và các native calls; JEP 491 xử lý một nguyên nhân cụ thể liên quan carrier threads.

**Tình huống C — Dịch vụ microservice khởi động chậm:** Cân nhắc AOT cache theo JEP 483 và quy trình AOT cải tiến ở JDK mục tiêu, rồi so sánh cold start. Nếu ứng dụng chạy lâu và ít khởi động lại, lợi ích từ AOT có thể nhỏ hơn tối ưu steady-state throughput.

**Tình huống D — Hệ thống cần chữ ký hậu lượng tử:** Xem ML-DSA (JEP 497) cùng định dạng chứng thư/chữ ký và khả năng tương tác giữa các bên; nếu mục tiêu là thiết lập khóa, đánh giá ML-KEM (JEP 496) và giao thức hỗ trợ, không thay chữ ký bằng KEM.

## 6. Kết luận thực hành

JDK 24 đáng chú ý vì **đưa Stream Gatherers và Class-File API thành chuẩn**, **cải thiện virtual threads và các bộ thu gom rác**, **mở rộng cơ chế AOT**, và **đưa ML-KEM/ML-DSA vào các thư viện mật mã**. Các JEP khác cung cấp tín hiệu chuẩn bị cho Java về sau: cú pháp và API preview, cảnh báo JNI/`Unsafe`, thay đổi Security Manager và loại bỏ các nền tảng cũ.

Khi chọn giải pháp hiện nay, hãy ưu tiên **trạng thái của tính năng trong JDK thực sự triển khai**: dùng API đã chuẩn hóa; quản lý preview/incubator theo version; thử nghiệm JVM dựa trên số đo; và tránh phụ thuộc vào tùy chọn, API hoặc cổng nền tảng đã bị loại bỏ. Bản đồ 24 JEP là công cụ định hướng nâng cấp, không phải danh sách cờ cần bật hết.

## 7. Tài liệu tham khảo chính thức

Các nguồn dưới đây giúp xác minh cả **danh mục JDK 24** lẫn **trạng thái cập nhật**:

1. [OpenJDK — JDK 24, danh mục 24 JEP và lịch phát hành](https://openjdk.org/projects/jdk/24/).
2. [Oracle — Significant Changes in JDK 24 Release](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html).
3. [Oracle — Significant Changes in JDK 25 Release](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html).
4. [Oracle — Significant Changes in JDK 27 Release](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html).
5. [Oracle — Java Language Changes Summary, Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html).
6. [Java SE 24 API — `Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html).
7. [Java SE 24 API — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html).
8. [Java SE 27 — `java` Command Reference](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

> **Mốc kiểm chứng nội dung:** 29/11/2026. Những thông tin “Preview”, “Incubator” và “Experimental” gắn với JDK 24 là trạng thái **lịch sử của bản phát hành**; các khuyến nghị triển khai hiện nay đã được đối chiếu với tài liệu JDK 25–27.
