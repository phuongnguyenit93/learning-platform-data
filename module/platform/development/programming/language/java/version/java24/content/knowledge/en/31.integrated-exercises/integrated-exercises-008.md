# Tự đánh giá khả năng chọn tính năng chuẩn, preview, incubator và experimental

## 1. Mục tiêu bài tự đánh giá

Đây là bài thực hành tổng hợp của chương **Thực hành tổng hợp Java 24**, thuộc module `JAVA_VERSION_JAVA24`. Trọng tâm không phải nhớ tên thật nhiều JEP, mà là **chọn đúng tính năng cho một yêu cầu kỹ thuật, xác định cam kết tương thích, biết cờ biên dịch/chạy và lập được phép thử** trước khi đưa vào ứng dụng.

Sau bài này, bạn phải tự trả lời được:

- Tính năng đang xem là **Java SE final/standard**, **JDK/HotSpot product**, **preview**, **incubating module** hay **experimental** trên **đúng phiên bản JDK**?
- Tính năng có cần `--enable-preview`, `--add-modules`, `-XX:+UnlockExperimentalVMOptions` hay không cần bất kỳ cờ đặc biệt nào?
- Có thể nâng ứng dụng từ **JDK 24** sang **JDK 25/26/27** bằng nguyên binary/source/flags không, hay phải kiểm tra lại API/VM options?
- Tính năng giúp giải quyết **workload cụ thể** nào và rủi ro hiệu năng, security, portability, deployment, provider, framework/agent compatibility nào phải đo?
- Khi API chưa final hoặc phụ thuộc HotSpot/vendor, có **phương án ổn định và cách rollback** không?

**Giới hạn thời gian kiến thức: 29/11/2026.** Java 24 là bản **non-LTS**, đã qua vòng cập nhật thông thường. Dùng JDK 24 trong lab để phân biệt các tính năng xuất hiện tại mốc ấy; **không mặc định chọn Java 24 làm runtime production dài hạn**. Với triển khai mới, ưu tiên JDK còn được vendor hỗ trợ và xác minh lại tài liệu/API/flags của bản đó.

Bài kết hợp các chủ đề trong phạm vi module: **Stream Gatherers, Class-File API, virtual threads, AOT, ML-KEM/ML-DSA**, cùng structured concurrency, Scoped Values, Vector API, GC và compiler/toolchain. Những khái niệm cũ đã bị xóa hoặc chỉ còn legacy được dùng **để nhận diện rủi ro**, không được gợi ý như lựa chọn xây sản phẩm mới.

## 2. Phân biệt năm nhãn — vì Java SE standard khác JDK product

Người học thường gom tất cả tính năng “không có cảnh báo” vào chữ **standard**. Cách nói này không chính xác với những tính năng **HotSpot VM** hoặc **jlink** không thuộc đặc tả Java SE. Vì thế bài sử dụng **5 nhãn** để làm rõ 4 trạng thái chính được yêu cầu:

| Nhãn | Định nghĩa | Ví dụ tại JDK 24 | Cách sử dụng chính |
|---|---|---|---|
| **S — Standard/final (Java SE)** | API/ngôn ngữ được chuẩn hóa trong Java SE, không còn ở preview/incubator | `Stream.gather`, `java.lang.classfile`, FFM API, `VarHandle` | Biên dịch/chạy bình thường khi target release hỗ trợ |
| **R — Released/product (JDK/HotSpot)** | Khả năng JDK/JVM được phát hành ở chế độ product, **không đồng nghĩa là API Java SE** | AOT class loading/linking, cải tiến virtual-thread pinning, ZGC chỉ còn generational | Cần kiểm tra vendor/VM/platform/flags, test runtime thật |
| **P — Preview** | Thiết kế đủ hoàn chỉnh để thử nhưng **chưa cam kết API/ngữ nghĩa bất biến** | `StructuredTaskScope`, `ScopedValue`, primitive patterns, `javax.crypto.KDF` preview | `--enable-preview` cho nơi dùng preview, đúng feature release |
| **I — Incubator** | API **trong module incubator**, có thể thay đổi hoặc bị loại bỏ | `jdk.incubator.vector` (Vector API) | `--add-modules jdk.incubator.vector` khi compile/run; có phương án thay thế |
| **E — Experimental** | Thử nghiệm JVM/GC/performance hoặc tính năng chưa ở product mode | Compact Object Headers; Generational Shenandoah | Kiểm tra experimental unlock và VM flags theo JDK/vendor, benchmark, rollback |

**Với câu hỏi chỉ yêu cầu bốn nhóm:** `S` và `R` đều **không phải preview/incubator/experimental**, nhưng **phải ghi rõ** `S` là Java SE còn `R` là JDK/HotSpot product. Không được suy rằng mọi `R` đều được các VM vendors cung cấp giống nhau.

### 2.1. Cờ dòng lệnh không thể dùng thay thế lẫn nhau

| Loại | Compile | Runtime | Giới hạn |
|---|---|---|---|
| **S** | `javac --release 24 ...` khi đích là Java 24 | `java ...` | Không dùng được từ runtime cũ nếu API/class-file target mới |
| **R** | Thường không cần cờ compile | Có thể cần VM/product options riêng, tùy tính năng | Khả dụng theo vendor/build, config, runtime image và OS |
| **P** | `javac --enable-preview --release 24 ...` | `java --enable-preview ...` | Phải dùng **JDK 24** cho preview Java 24; API có thể đổi ở release sau |
| **I** | `javac --add-modules jdk.incubator.vector ...` | `java --add-modules jdk.incubator.vector ...` | Module phải thực sự nằm trong runtime; không mặc định chuẩn Java SE |
| **E** | Thường không cần cờ compile Java source | Ví dụ JDK 24: `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` | Cờ có thể chuyển thành product/bị đổi/bị xóa theo JDK |

**Lưu ý:** `--enable-preview` và `--add-modules` có thể được dùng cùng nhau trong một ứng dụng, nhưng **một cờ không bật hộ nhóm còn lại**. `--enable-native-access` dùng cho các API native/restricted methods, **không có nghĩa bật preview**. `--add-opens` giải quyết quyền deep reflection trong JPMS, **không sửa** lỗi API chưa được hỗ trợ.

### 2.2. Class-file của preview ràng buộc đúng JDK

Java 24 có **major class-file version 68**. Khi class thực sự phụ thuộc preview feature, compiler có thể phát hành `68.65535` (minor 65535). JVM mới hơn như Java 25/27 **không được** load một class-file preview Java 24 như thế, kể cả bật `--enable-preview` của phiên bản mới.

```text
68.0       -> class-file Java 24 thông thường
68.65535   -> Java 24 preview: chỉ đúng Java 24 + --enable-preview
69.0       -> class-file Java 25 thông thường
71.0       -> class-file Java 27 thông thường
```

Không phải cứ biên dịch với `--enable-preview` thì tất cả lớp đều nhất thiết thành preview classes: **đọc header của artifact thực**, và không tự suy kiểu bytecode từ một cờ trên build.

## 3. Bảng nhận diện tính năng Java 24 và tình trạng hiện hành

Cột **JDK 24** là trạng thái cần phân loại trong bài kiểm tra. Cột **2026/JDK 25–27** giúp tránh mang kiến thức preview/experimental cũ vào dự án hiện nay.

| Tính năng | JEP tại JDK 24 | Nhãn trên JDK 24 | Tình trạng về sau / lưu ý |
|---|---|---|---|
| **Stream Gatherers** (`Stream.gather`, `Gatherers`) | **485** | **S** | Chuẩn trong Java 24+, không cần preview |
| **Class-File API** (`java.lang.classfile`) | **484** | **S** | Chuẩn trong Java 24+, thay ASM khi phù hợp nhưng không tự nâng framework cũ |
| **ML-KEM implementation** (SunJCE) | **496** | **R/S** | Thuật toán qua **API KEM chuẩn** (API có từ Java 21); provider/PKI/TLS là lớp riêng |
| **ML-DSA implementation** (SUN) | **497** | **R/S** | Thuật toán chữ ký qua **JCA Signature chuẩn**; không phải key encapsulation |
| **Synchronize Virtual Threads without Pinning** | **491** | **R** | HotSpot runtime improvement, không phải Java 24 preview API; native pinning vẫn cần đo |
| **AOT Class Loading & Linking** | **483** | **R** | HotSpot product runtime optimization; JDK 25 JEP 514 đơn giản hóa CLI; cache gắn với build/app |
| **ZGC: bỏ non-generational mode** | **490** | **R** | Java 24 ZGC chỉ còn generational, cờ cũ không nên dùng |
| **Link runtime images without JMODs** | **493** | **R** | Còn tùy **JDK được build có bật hỗ trợ**; không phải mọi vendor đều có |
| **FFM API** | **454 (Java 22)** | **S** | Đã chuẩn từ Java 22, không dùng cách gọi “FFM còn preview Java 24” |
| **Virtual threads core API** | **444 (Java 21)** | **S** | Virtual threads đã chuẩn từ Java 21, JEP 491 là cải thiện implementation |
| **Scoped Values** | **487 (4th preview)** | **P** | **Chuẩn từ Java 25 — JEP 506**; cần port khỏi preview API 24 |
| **Structured Concurrency** | **499 (4th preview)** | **P** | **Vẫn preview trên JDK 27 — JEP 533 (7th preview)**; API đã có thay đổi qua releases |
| **KDF API** (`javax.crypto.KDF`) | **478 (preview)** | **P** | **Chuẩn từ Java 25 — JEP 510**; không coi API trên Java 24 là final |
| **Primitive types in patterns/`switch`** | **488 (2nd preview)** | **P** | **JDK 27 vẫn preview — JEP 532 (5th)** |
| **Flexible Constructor Bodies** | **492 (3rd preview)** | **P** | **Chuẩn từ Java 25 — JEP 513** |
| **Module Import Declarations** | **494 (2nd preview)** | **P** | **Chuẩn từ Java 25 — JEP 511** |
| **Simple Source Files and Instance Main Methods** | **495 (4th preview)** | **P** | **Java 25 chuẩn hóa dưới tên Compact Source Files — JEP 512**; cú pháp/phạm vi được điều chỉnh |
| **Vector API** | **489 (9th incubator)** | **I** | **Vẫn incubator JDK 27 — JEP 537 (12th)**, module `jdk.incubator.vector` |
| **Compact Object Headers** | **450** | **E** | **Product từ Java 25 — JEP 519; bật mặc định Java 27 — JEP 534** |
| **Generational Shenandoah** | **404** | **E** | **Product từ Java 25 — JEP 521**, opt-in và tùy VM/vendor |
| **Permanently Disable Security Manager** | **486** | **R** | **Thay đổi loại bỏ khả năng dùng Security Manager**, không phải một API sandbox mới để lựa chọn |
| **Warning on `sun.misc.Unsafe` memory access** | **498** | **R** | Cảnh báo/chuyển đổi để bỏ API legacy, **không** phải tính năng experimental |
| **Hybrid ML-KEM + ECDHE TLS 1.3** | **Chưa có tại JDK 24** | **N/A** | **JDK 27 — JEP 527**, phụ thuộc JSSE/provider và hai peer |
| **Key Derivation API chuẩn** | **Chưa final tại JDK 24** | **P ở 24** | **JDK 25 JEP 510**; dùng API chuẩn trên runtime phù hợp |

**Điều kiện về hỗ trợ:** việc một JEP đánh dấu feature “delivered” **không có nghĩa mọi JDK distribution đều hỗ trợ mọi tùy chọn VM hoặc cryptographic provider**, cũng không chứng minh hoạt động tốt trên workload. Đặc biệt, thử nghiệm với GC/compact headers/AOT phải dùng **VM thực đang triển khai**.

**Không suy từ ngày hôm nay ra trạng thái trong quá khứ:** muốn đánh giá cách chọn tính năng trên **JDK 24**, phải trả lời theo **JDK 24**, sau đó mới nêu cách chuyển sang JDK hiện hành.

## 4. Khung quyết định cho dự án thực tế

Khi cân nhắc một JEP/feature, đi qua 7 câu hỏi:

1. **Giải quyết vấn đề gì?** Ví dụ `Gatherers` để tổ chức stream window, `Class-File API` để phân tích class files, Structured Concurrency để quản lý vòng đời task, Vector API để tăng tốc SIMD.
2. **Target runtime chính xác?** Tên “Java 24” chưa đủ: phải biết full vendor/build, OS/arch, HotSpot/Zero, dependencies, runtime image và JDK mà CI dùng.
3. **Trạng thái tại release ấy?** Tra JEP + Oracle docs, không dựa tên lớp hoặc bài viết cũ. Ghi rõ S/R/P/I/E.
4. **Có cờ/điều kiện gì?** Preview bị ràng buộc cùng release; incubator cần module; experimental cần flags, build/provider support; product có thể optional.
5. **Giải pháp Java chuẩn thay thế?** Ví dụ dùng `map`/`flatMap`/collector trước khi chọn Gatherers, `ExecutorService` khi chưa chấp nhận preview StructuredTaskScope, scalar loop khi không muốn phụ thuộc incubator Vector API.
6. **Cần phép đo nào?** Function tests, compatibility, perf p95/p99/throughput, memory/GC, security/provider, interoperability, failure/retry và canary.
7. **Thay đổi release tiếp theo ra sao?** Nếu prototype Java 24 dùng preview, lập kế hoạch port API khi chuyển Java 25–27; đóng gói rollback.

Một feature **S** vẫn có thể không phù hợp ứng dụng khi target runtime cũ hơn hoặc không đáp ứng workload. Một feature **R** vẫn cần test khi chỉ có trên HotSpot. Một feature **E/I/P** có thể hữu ích cho **nghiên cứu**, nhưng chi phí chấp nhận thay đổi và vận hành **khác** với API chuẩn.

### Ma trận chấp nhận rủi ro

| Tiêu chí | S — chuẩn | R — product JDK/VM | P — preview | I — incubator | E — experimental |
|---|---|---|---|---|---|
| Cam kết API Java SE | Có theo release | Không nhất thiết | Chưa final | Ngoài chuẩn | Thường không có |
| Cờ hoạt động | Không có cờ preview | Có thể có product flag/config | `--enable-preview` | `--add-modules` | Experimental VM flags theo bản |
| Port source sang release sau | Theo chính sách compatibility | Cần kiểm vendor/VM | **Có thể đổi API** | **Có thể đổi module/API** | **Có thể đổi flags/behavior** |
| Dùng trong sản phẩm | Theo support matrix | Khi đã test trên runtime thật | Tránh mặc định, cần acceptance rõ | Cần fallback và theo dõi JEP | Sandbox/canary/rollback, không hứa kết quả |
| Bằng chứng tối thiểu | Compile/run/integration | Env + config + đo | Compiler/runtime flags + migration plan | Module availability + fallback | Flag available + baseline benchmark |

## 5. Cách làm bài và thang điểm 100

Bài tự đánh giá có **5 phần**. Hãy **tự làm trước khi đọc đáp án** ở mục 11–14.

| Phần | Yêu cầu | Điểm |
|---|---|---:|
| **A — Phân loại** | 20 mục, mỗi mục 1 điểm, ghi đúng S/R/P/I/E theo **JDK 24** | **20** |
| **B — Chọn phương án** | 10 câu trắc nghiệm, mỗi câu 2 điểm | **20** |
| **C — Ra quyết định** | 6 tình huống, mỗi tình huống 5 điểm | **30** |
| **D — Lab thực hành** | 2 bài, mỗi bài 10 điểm, có bằng chứng compile/run | **20** |
| **E — Đề xuất công nghệ** | Một bản quyết định kỹ thuật 10 điểm | **10** |
| **Tổng** | | **100** |

Người học không có JDK 24 có thể làm A/B/C/E bằng phân tích JEP và ghi rõ **D chưa thực thi**; không tự ghi PASS cho lab chưa chạy. Khi không thể cài JDK 24 được hỗ trợ về security, thực hành trong **môi trường cô lập phục vụ đào tạo**, không xử lý secrets/production traffic; dùng JDK mới được hỗ trợ để kiểm chứng lộ trình nâng cấp ở bước tiếp theo.

**Quy tắc tự chấm nghiêm ngặt:** không tính điểm chỉ vì trả lời được tên JEP. Phải phân biệt chính xác **mức ổn định tại JDK 24**, **cờ phù hợp**, **tính năng thay đổi trạng thái trên JDK mới**, và **bài test có thể chứng minh**.

## 6. Phần A — Phân loại 20 trường hợp (20 điểm)

**Yêu cầu:** với từng mục, điền một nhãn **S/R/P/I/E** **tại JDK 24**, không ghi theo Java 25/27. **S** là Java SE final; **R** là product hoặc thay đổi đã phát hành của JDK/HotSpot; **P** là preview; **I** là incubator; **E** là experimental.

Nếu một công nghệ gồm cả API chuẩn lẫn implementation của provider, hãy đọc **đúng tên điều được hỏi**. Một trường hợp trong bảng có thể cùng dòng với JEP của nhóm khác nhưng **không có cùng mức ổn định**.

| Mã | Tính năng cụ thể trên JDK 24 | Nhãn của bạn |
|---|---|---|
| A01 | `Stream.gather(...)` và `Gatherers.windowFixed(...)`, JEP 485 | ___ |
| A02 | `StructuredTaskScope`, JEP 499 (Fourth Preview) | ___ |
| A03 | `jdk.incubator.vector`, JEP 489 | ___ |
| A04 | AOT class loading/linking cache, JEP 483 | ___ |
| A05 | Compact Object Headers của HotSpot, JEP 450 | ___ |
| A06 | `java.lang.classfile.ClassFile`, JEP 484 | ___ |
| A07 | `ScopedValue`, JEP 487 | ___ |
| A08 | Generational Shenandoah, JEP 404 | ___ |
| A09 | `java.lang.foreign.MemorySegment`, FFM đã final từ JDK 22 | ___ |
| A10 | ZGC bỏ non-generational mode, JEP 490 | ___ |
| A11 | `jlink` liên kết runtime image từ runtime modules không cần JMODs nếu JDK build hỗ trợ, JEP 493 | ___ |
| A12 | `javax.crypto.KDF` API trong JDK 24, JEP 478 | ___ |
| A13 | Primitive types trong patterns / `instanceof` / `switch`, JEP 488 | ___ |
| A14 | `import module java.base;`, JEP 494 | ___ |
| A15 | Simple Source Files and Instance Main Methods, JEP 495 | ___ |
| A16 | Flexible Constructor Bodies, JEP 492 | ___ |
| A17 | `Thread.ofVirtual()` / virtual-thread API đã final từ JDK 21 | ___ |
| A18 | JDK 24 vô hiệu hóa vĩnh viễn Security Manager, JEP 486 (thay đổi runtime) | ___ |
| A19 | **Implementation ML-KEM trong SunJCE** được bổ sung bởi JEP 496 (không phải hỏi trạng thái API KEM từ Java 21) | ___ |
| A20 | **Implementation ML-DSA trong provider SUN** được bổ sung bởi JEP 497 (không phải hỏi trạng thái API Signature từ trước) | ___ |

**Điểm:** mỗi nhãn đúng 1 điểm. Với A19/A20, nếu giải thích “đây là thuật toán qua API chuẩn, nhưng là implementation provider chứ không phải một syntax/language feature của Java SE”, bạn đã nhận diện được sắc thái quan trọng.

## 7. Phần B — Chọn một phương án hợp lý nhất (20 điểm)

Mỗi câu có **một đáp án tốt nhất**. Hãy ghi B01–B10 và chữ cái A/B/C/D.

**B01.** Một ứng dụng chạy JDK 24 cần dùng `Stream.gather(Gatherers.windowFixed(...))`. Lệnh nào phù hợp nhất?

- **A.** Bắt buộc `--enable-preview` cả compile và run.
- **B.** Bắt buộc `--add-modules jdk.incubator.vector`.
- **C.** Dùng compiler/runtime JDK 24 trở lên phù hợp, **không cần** hai cờ trên cho Gatherers.
- **D.** Bắt buộc `-XX:+UnlockExperimentalVMOptions`.

**B02.** Một `.class` có major=68, minor=65535 được biên dịch từ preview Java 24. Điều gì đúng?

- **A.** Chạy trực tiếp trên Java 27 vì 27 mới hơn 24.
- **B.** Có thể chạy trên Java 27 nếu bật `--enable-preview` của Java 27.
- **C.** Chỉ có thể chạy trên **Java 24 với preview được bật**, cần port và biên dịch lại khi đổi release.
- **D.** Chỉ cần nâng ASM là file chạy được.

**B03.** Muốn thử **Vector API trên JDK 24**, lựa chọn nào đúng?

- **A.** Chỉ cần `--enable-preview`.
- **B.** Compile/run với `--add-modules jdk.incubator.vector`, xác nhận module có trong JDK.
- **C.** Bắt buộc cờ Compact Object Headers.
- **D.** Vector API là Java SE final từ Java 24.

**B04.** JEP 491 “Synchronize Virtual Threads without Pinning” thuộc nhóm nào?

- **A.** Một preview API yêu cầu `--enable-preview`.
- **B.** Một incubator module riêng.
- **C.** Một **thay đổi runtime product** trên JDK 24, khác với chính API virtual threads đã chuẩn từ 21.
- **D.** Một experimental GC.

**B05.** Dự án lab muốn bật **Compact Object Headers trên HotSpot JDK 24**. Lệnh thích hợp nhất là?

- **A.** `java --enable-preview -version`
- **B.** `java --add-modules jdk.incubator.vector -version`
- **C.** `java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -version`
- **D.** `java -XX:+UseCompactObjectHeaders -version` được cam kết áp dụng cho mọi JDK/VM.

**B06.** Java 24 có thể gọi `KEM.getInstance("ML-KEM")`. Kết luận nào **không được** suy ra?

- **A.** SunJCE của bản JDK phù hợp có triển khai ML-KEM.
- **B.** Có thể encapsulate/decapsulate để thiết lập shared secret.
- **C.** Mọi phiên TLS 1.3 của Java 24 sẽ tự chọn hybrid `X25519MLKEM768`.
- **D.** Vẫn cần xác thực public key người nhận và dùng giao thức phù hợp.

**B07.** Một bản JDK 24 không tìm thấy các JMOD files nhưng vẫn có `jlink`. JEP 493 có nghĩa gì?

- **A.** Mọi JDK 24 đều có cùng cơ chế link-from-runtime, bất kể vendor/build.
- **B.** Tính năng **phụ thuộc JDK build đã bật hỗ trợ**; phải xem khả năng thực tế của `jlink`, không đoán.
- **C.** `jlink` thay thế hoàn toàn class loaders và Java modules.
- **D.** Cần `--enable-preview` khi link.

**B08.** Ứng dụng Java 24 muốn dùng một **KDF API đã final**, thay vì preview JEP 478. Hướng nào đúng?

- **A.** KDF final ngay từ Java 24 nếu thêm module incubator.
- **B.** Chọn JDK 25+ phù hợp và dùng API đã chuẩn theo **JEP 510**, test compatibility.
- **C.** Bật `--add-opens java.base/javax.crypto`.
- **D.** Dùng `Signature("ML-DSA")` thay cho KDF.

**B09.** Class Java 24 chạy trên JDK 24, nhưng Java agent cũ ném `Unsupported class file major version 68`. Cần làm gì trước?

- **A.** Thêm `--enable-preview`.
- **B.** Tắt mọi unit tests rồi phát hành.
- **C.** Dùng `-XX:+UnlockExperimentalVMOptions`.
- **D.** Xác định **agent/bytecode parser/ASM/Byte Buddy đang dùng**, nâng bản tương thích và chạy test transform thật.

**B10.** Khi chọn API cho dịch vụ sản xuất dài hạn, quyết định nào cân bằng rủi ro nhất?

- **A.** Dùng mọi preview/incubator ngay khi API có trên JDK.
- **B.** Ưu tiên API final hoặc product được hỗ trợ; chỉ nhận P/I/E khi có lý do, acceptance tests, fallback, giới hạn rollout và kế hoạch nâng cấp.
- **C.** Chỉ cần ứng dụng biên dịch được, mọi rủi ro runtime đã được giải quyết.
- **D.** Mỗi feature có số JEP nhỏ hơn đều ổn định hơn.

**Điểm:** mỗi câu đúng 2 điểm.

## 8. Phần C — Sáu tình huống ra quyết định (30 điểm)

**Cách trả lời mỗi tình huống:** tối đa 8–12 câu, đủ **5 yếu tố**: (1) nhãn và JDK version; (2) lệnh/điều kiện bật nếu cần; (3) giải pháp ổn định hoặc fallback; (4) phép thử/metric xác nhận; (5) đường nâng cấp/rollback. Mỗi yếu tố hợp lý được **1 điểm**, tối đa **5 điểm/tình huống**.

### C01. Dữ liệu stream nhưng production vẫn chạy Java 21

Một service xử lý log cần gom mỗi 100 bản ghi thành một nhóm rồi phân loại. Dev đang học Java 24 và đề xuất **Stream Gatherers** vì `windowFixed(100)` ngắn gọn. Nhưng yêu cầu triển khai hiện tại là Java 21; chưa có kế hoạch nâng JVM của mọi node.

**Tự đánh giá:** Gatherers thuộc trạng thái nào trên JDK 24? Có thể compile code Gatherers rồi đặt JAR lên Java 21 không? Hãy chọn một giải pháp triển khai hiện tại và giải pháp dài hạn, cùng phép thử biên/lưu lượng.

### C02. SIMD cho pipeline tính toán đa kiến trúc

Một dịch vụ tính giá chạy Linux x86-64 và ARM64. Nhóm thử **Vector API** trên JDK 24, đo được cải thiện trên một CPU nhưng giảm hiệu năng trên CPU khác. Runtime cuối 2026 dự kiến là JDK 27.

**Tự đánh giá:** Vector ở trạng thái gì trên hai release? Cần các cờ/module nào? Dùng `VectorSpecies`/lane thế nào, kiểm scalar fallback, benchmark JIT warmup/correctness/CPU ra sao? Điều gì không được cam kết ở production?

### C03. Request fan-out và virtual threads

Một REST endpoint gọi song song ba upstream APIs và tổng hợp kết quả. Nhóm đã chuyển sang `Thread.ofVirtual()` và muốn dùng `StructuredTaskScope`, `ScopedValue` để chia sẻ request context. Runtime đánh giá là JDK 24, còn runtime production dự kiến JDK 25+.

**Tự đánh giá:** Virtual threads API, JEP 491, Structured Concurrency và Scoped Values có **cùng trạng thái không**? Cần preview cho thành phần nào trên JDK 24? Khi chuyển 25/27, API nào final, API nào vẫn preview, và test cancellation/timeout/error/observability nào phải chạy?

### C04. Tối ưu heap mà không vượt ngân sách độ trễ

Một batch service có hàng triệu objects nhỏ, đỉnh RSS cao, p99 latency hiện khá tốt. Nhóm muốn bật **Compact Object Headers**, thử **Generational Shenandoah**, hoặc giữ **G1/ZGC**. VM dev là HotSpot JDK 24, hướng triển khai dùng JDK 25/27.

**Tự đánh giá:** hai tính năng mới trên JDK 24 thuộc nhóm gì? Trạng thái chúng ở JDK 25/27 ra sao? Vì sao không thể chốt GC/compact headers chỉ bằng “heap giảm 10%” trên một lần chạy? Cần baseline và rollback theo gì?

### C05. API hậu lượng tử và TLS 1.3

Một dự án yêu cầu bảo vệ dữ liệu trước rủi ro lượng tử trong các kết nối TLS. Dev thấy JDK 24 có **ML-KEM** và **ML-DSA**, còn ứng dụng muốn derive traffic keys qua `javax.crypto.KDF`. Nhóm muốn đánh dấu yêu cầu bảo mật là hoàn tất chỉ vì cả ba engine tạo được objects.

**Tự đánh giá:** phân biệt KEM, chữ ký và KDF; engine nào final/implementation mới, engine nào preview ở Java 24? Có thể khẳng định TLS Java 24 tự đàm phán hybrid không? Nếu chuyển JDK 27, phép thử interoperability và authentication nào bắt buộc?

### C06. Startup, jlink và compatibility của ứng dụng

Một microservice Java 24 muốn cải thiện startup bằng **AOT class loading/linking**, đóng gói custom runtime bằng `jlink`, dùng thư viện codegen/agent có ASM cũ. Một môi trường có JMODs, môi trường kia không.

**Tự đánh giá:** JEP 483/493 có phải preview hay incubator không? Cần điều kiện gì ở toolchain/vendor? Vì sao build thành công chưa chứng minh class-file major 68 đã được mọi transformer xử lý? Cần đo startup, correctness, security update và rollback nào?

## 9. Phần D — Lab thực hành (20 điểm)

Các lệnh dưới đây được thiết kế cho **JDK 24**. Chạy trong thư mục bài tập cá nhân, **không** ghi vào thư mục knowledge của dự án. Trước mỗi lab ghi:

```bash
java --version
javac --version
```

Đảm bảo **cả `java` và `javac` trỏ đến đúng JDK 24**. Nếu đang chạy JDK 25/27, điều chỉnh theo API/flags của release đó thay vì copy nguyên câu lệnh 24.

### D1 — So sánh Standard và Preview (10 điểm)

**Bước A — API standard: Stream Gatherers.** Tạo file **`Gather24.java`**:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class Gather24 {
    public static void main(String[] args) {
        var result = List.of(1, 2, 3, 4, 5)
                .stream()
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println(result);
    }
}
```

Chạy:

```bash
javac --release 24 Gather24.java
java Gather24
```

**Kết quả kỳ vọng:**

```text
[[1, 2], [3, 4], [5]]
```

**Không cần** `--enable-preview`. Đây là API đã final từ JDK 24. Thử compile với `--release 21` **phải thất bại ở API Gatherers**, vì nó không thuộc Java 21.

**Bước B — Preview: Module Import Declarations.** Tạo file **`ModulePreview24.java`**:

```java
import module java.base;

public class ModulePreview24 {
    public static void main(String[] args) {
        System.out.println(List.of("a", "b").size());
    }
}
```

Bắt đầu bằng lệnh **không bật preview** và ghi lại **compile error**:

```bash
javac --release 24 ModulePreview24.java
```

Sau đó:

```bash
javac --enable-preview --release 24 ModulePreview24.java
java --enable-preview ModulePreview24
javap -verbose ModulePreview24
```

Kết quả phải in **`2`**. Tại phần đầu `javap -verbose`, tìm major **68** và **minor `65535`** nếu class phụ thuộc preview module-import. **Không** kỳ vọng chạy class-preview Java 24 này trên Java 25 chỉ nhờ bật preview của Java 25. Trên **Java 25**, module imports đã **final (JEP 511)**, cần **biên dịch lại source theo release đích và bỏ preview flag**.

**Thang chấm D1:**

- 2 điểm: ghi đúng JDK 24 và không dùng preview cho Gatherers.
- 2 điểm: output Gatherers đúng, giải thích vì sao `--release 21` không dùng được API mới.
- 3 điểm: ghi lỗi compile của module import khi thiếu preview, sau đó compile/run đúng với `--enable-preview`.
- 3 điểm: đối chiếu major/minor, giải thích việc **phải compile lại** khi chuyển release và JEP 511 final.

### D2 — So sánh Incubator và Experimental (10 điểm)

**Bước A — Incubator: Vector API.** Tạo file **`Vector24.java`**:

```java
import java.util.Arrays;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class Vector24 {
    public static void main(String[] args) {
        VectorSpecies<Integer> species =
                IntVector.SPECIES_PREFERRED;
        int[] input = new int[species.length()];
        int[] output = new int[species.length()];
        Arrays.fill(input, 3);

        IntVector v = IntVector.fromArray(
                species, input, 0);
        IntVector plusTwo = IntVector.broadcast(species, 2);
        v.add(plusTwo).intoArray(output, 0);

        if (!Arrays.stream(output).allMatch(n -> n == 5)) {
            throw new AssertionError("Vector result mismatch");
        }
        System.out.println("lanes = " + species.length());
        System.out.println("all values equal 5");
    }
}
```

Thử compile **không thêm module**, quan sát lỗi:

```bash
javac Vector24.java
```

Sau đó compile/run có module:

```bash
javac --add-modules jdk.incubator.vector Vector24.java
java --add-modules jdk.incubator.vector Vector24
```

Một số JDK báo **warning về incubating module** là điều được dự kiến. `species.length()` phụ thuộc CPU/JDK, **không được hardcode 4/8/16 lanes**. **Không cần** `--enable-preview` để bật Vector API. Nếu module không có trong custom runtime image, phải thay JDK/module graph hoặc dùng scalar fallback.

**Bước B — Experimental VM option trên HotSpot JDK 24.**

Trên **JDK 24 HotSpot 64-bit hỗ trợ tính năng**, kiểm tra cờ:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     -version
```

Trên Windows PowerShell, viết một dòng thay vì dấu `\` nối lệnh:

```powershell
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -version
```

Nếu bản JDK/vendor/VM không cung cấp option, **ghi rõ giới hạn thay vì sửa lệnh bằng cờ không liên quan**. Cờ này không cần khi chạy Vector API và không thay thế `--add-modules`.

Đối chiếu thêm: trên **JDK 25**, Compact Object Headers trở thành **product option** và không cần experimental unlock (JEP 519), **mặc định vẫn tắt** trong JDK 25. Trên **JDK 27**, Compact Object Headers được **bật mặc định** theo JEP 534, nhưng có thể được tắt bằng product flag khi chính sách/VM cho phép. **Không lấy một lần `java -version` làm benchmark heap.**

**Thang chấm D2:**

- 3 điểm: compile/run Vector đúng với `--add-modules`, ghi lại warning/đầu ra.
- 2 điểm: lựa chọn species theo CPU và hiểu cần **correctness + scalar fallback**.
- 2 điểm: phân biệt rõ incubator module flag và experimental unlock/VM option.
- 3 điểm: phân biệt trạng thái COH ở JDK 24/25/27, đưa cách đo heap/RSS/p95/p99 và rollback.

## 10. Phần E — Viết quyết định công nghệ ngắn (10 điểm)

**Đề bài:** một nhóm phát triển mới có thể chọn **Java 25 LTS được vá thường xuyên hoặc một JDK mới hơn được hỗ trợ**, cần giảm startup và memory, tăng throughput cho một pipeline dữ liệu và hỗ trợ nhiều kết nối đồng thời. Nhóm có thể nghiên cứu Java 24 nhưng **không muốn đưa API preview/experimental không cần thiết vào core**.

Viết **một ADR (Architecture Decision Record) tối đa 250–350 từ** theo mẫu:

```text
ADR: Lựa chọn tính năng Java cho service X
Runtime đích / vendor / bản vá:
Yêu cầu và SLO:
Tính năng sẽ chọn (kèm trạng thái của release đích):
Tính năng chưa chọn hoặc chỉ dùng prototype (lý do):
Cờ/config cần dùng, nếu có:
Phép thử / benchmark / security & compatibility:
Phương án fallback, thời điểm xem lại JEP:
Kế hoạch rollout và rollback:
```

**Chấm E (10 điểm):** 2 điểm mô tả runtime và SLO; 2 điểm nêu đúng trạng thái **theo release đích**, không copy trạng thái JDK 24; 2 điểm chọn công nghệ phù hợp và có fallback; 2 điểm test/benchmark/security & interoperability có thể đo; 2 điểm chốt rollout/rollback/owner. Có thể chọn nhiều giải pháp hợp lý nếu giải thích trade-off có căn cứ.

## 11. Đáp án phần A — Phân loại có giải thích

**Chỉ đối chiếu sau khi đã làm bài.** Đáp án luôn dựa trên **trạng thái JDK 24**; cột bên phải giúp ghi nhớ trường hợp cần port khi nâng JDK.

| Mã | Đáp án | Giải thích ngắn |
|---|---|---|
| **A01** | **S** | JEP 485 finalizes Stream Gatherers trên JDK 24. |
| **A02** | **P** | Structured Concurrency là Fourth Preview (JEP 499), vẫn Seventh Preview ở JDK 27 (JEP 533). |
| **A03** | **I** | Vector API Ninth Incubator (JEP 489), module `jdk.incubator.vector`; JDK 27 vẫn incubating (JEP 537). |
| **A04** | **R** | JEP 483 là tối ưu runtime AOT của HotSpot, không phải preview Java SE API hay Vector incubator. |
| **A05** | **E** | Compact Object Headers JDK 24 là experimental (JEP 450), product từ JDK 25 và bật mặc định trong JDK 27. |
| **A06** | **S** | Class-File API trở thành Java SE standard từ JDK 24 (JEP 484). |
| **A07** | **P** | Scoped Values Fourth Preview (JEP 487) ở 24; chuẩn hóa JDK 25 (JEP 506). |
| **A08** | **E** | Generational Shenandoah experimental tại JDK 24 (JEP 404); product từ JDK 25 (JEP 521). |
| **A09** | **S** | FFM API là chuẩn từ JDK 22 (JEP 454), nên trên JDK 24 không còn preview. |
| **A10** | **R** | JEP 490 là thay đổi GC product: ZGC trên Java 24 chỉ còn generational. |
| **A11** | **R** | JEP 493 là thay đổi `jlink` đã phát hành nhưng có điều kiện **JDK build/vendor**, không phải standard Java SE language feature. |
| **A12** | **P** | KDF API tại JDK 24 là preview (JEP 478), final JDK 25 (JEP 510). |
| **A13** | **P** | Primitive types in patterns là Second Preview (JEP 488), vẫn preview ở JDK 27 (JEP 532). |
| **A14** | **P** | Module Import Declarations JDK 24 Second Preview (JEP 494); final JDK 25 (JEP 511). |
| **A15** | **P** | Simple Source Files and Instance Main Methods Fourth Preview (JEP 495); final dưới tên khác JDK 25 (JEP 512). |
| **A16** | **P** | Flexible Constructor Bodies Third Preview (JEP 492); final JDK 25 (JEP 513). |
| **A17** | **S** | Virtual-thread API đã chuẩn từ Java 21 (JEP 444), không bị “chuyển thành preview” bởi cải tiến JEP 491. |
| **A18** | **R** | JEP 486 vô hiệu vĩnh viễn Security Manager; đây là một thay đổi runtime sản phẩm, **không** phải experimental sandbox API. |
| **A19** | **R** | JEP 496 bổ sung ML-KEM **implementation** vào JDK 24; engine KEM API đã chuẩn từ JDK 21. |
| **A20** | **R** | JEP 497 bổ sung ML-DSA **implementation** qua JCA Signature chuẩn; cần provider/interop, không phải preview API. |

**Cách chấm:** đúng mã nào cộng 1 điểm, tối đa 20. Nếu từng cho A19/A20 nhãn **S** vì engine API đã chuẩn, hãy tự sửa theo câu hỏi đang hỏi **implementation**. Điều quan trọng không phải mâu thuẫn, mà là **phân biệt lớp API với implementation**; khi trình bày chính thức, hãy ghi rõ cả hai.

**Nhận xét giúp phát hiện chỗ yếu:** sai nhiều A02/A07/A12/A13–A16 nghĩa là đang nhầm **preview theo release**; sai A03/A05/A08 nghĩa là đang nhầm **incubator module** với **experimental VM**; sai A04/A10/A11/A18–A20 nghĩa là đang nhầm **product JDK** với chuẩn Java SE.

## 12. Đáp án phần B — Lựa chọn và lý do

| Mã | Đáp án | Vì sao? |
|---|---|---|
| **B01** | **C** | Gatherers là API đã final ở JDK 24, không cần preview/incubator/experimental. |
| **B02** | **C** | Class file `68.65535` bị ràng buộc Java 24 preview; JDK 27 không nhận chỉ vì bật preview của 27. |
| **B03** | **B** | `jdk.incubator.vector` là incubating module, cần module resolution bằng `--add-modules`. |
| **B04** | **C** | JEP 491 cải thiện HotSpot implementation của synchronized virtual threads, không sửa trạng thái API virtual threads. |
| **B05** | **C** | Compact Object Headers trên JDK 24 là experimental, cần unlock + option đúng và VM hỗ trợ. |
| **B06** | **C** | JDK 24 ML-KEM primitive **không tự khiến TLS 1.3 chọn hybrid**; JEP 527 là JDK 27 và cần peer phù hợp. |
| **B07** | **B** | JEP 493 chỉ dùng được khi **JDK build bật hỗ trợ**, phải kiểm tra vendor. |
| **B08** | **B** | KDF API chuẩn hóa ở Java 25 (JEP 510), JDK 24 còn preview (JEP 478). |
| **B09** | **D** | Lỗi parser class-file 68 phải sửa công cụ/agent thật sự phân tích bytecode, không phải bật cờ ngẫu nhiên. |
| **B10** | **B** | Kết hợp trạng thái hiện hành, yêu cầu vận hành, thí nghiệm và fallback/rollback để ra quyết định. |

Tổng điểm B = số câu đúng × 2. Nếu sai B05 và B03 đồng thời, xem lại bảng cờ ở mục 2.1; nếu sai B06/B07/B09, rủi ro chính là **đánh đồng khả năng API/tool với thành công thực tế trên môi trường triển khai**.

## 13. Gợi ý trả lời phần C — Lý luận có điều kiện

Các gợi ý sau minh họa **một lời giải đủ 5 yếu tố**. Một phương án khác vẫn được chấm đủ khi đáp ứng yêu cầu và có bằng chứng tương đương.

### C01 — Stream Gatherers và target Java 21

- **Trạng thái:** `Gatherers`/`Stream.gather` là **S** ở JDK 24 (JEP 485), nhưng **không có trên Java 21**. Một `--release 24` class-file major 68 cũng không chạy trên JVM21.
- **Cờ:** không cần preview ở Java24; muốn chạy Java21 thì **không dùng API Java24**. Build target phải tương ứng Java21, ví dụ `javac --release 21` hoặc toolchain config đúng.
- **Fallback:** dùng vòng lặp/batching có state, collector hoặc thư viện hiện có hỗ trợ Java21; viết unit tests biên rỗng, ít hơn window size, đúng size và không chia sẻ mutable state sai khi xử lý song song.
- **Đo:** xác minh kết quả chính xác, throughput, memory allocations, backpressure và tải peak so với phương án Gatherers trên JDK24/25.
- **Nâng cấp:** chỉ chuyển sang Gatherers khi toàn bộ runtime/agents/dependencies đã nâng sang một JDK hỗ trợ Java24 API và được vá; có canary/rollback.

### C02 — Vector API qua x86-64, ARM64

- **Trạng thái:** Vector API là **I trên JDK24 (JEP489)** và vẫn là **I trên JDK27 (JEP537)**; không phải Java SE final dù API đã xuất hiện qua nhiều incubator rounds.
- **Cờ:** trên mỗi JDK có module, cần `javac --add-modules jdk.incubator.vector` và `java --add-modules jdk.incubator.vector`, đảm bảo custom runtime có module.
- **Fallback:** duy trì thuật toán scalar tương đương. `VectorSpecies`/`length()`/`loopBound()` và mask xử lý tail cho độ dài không chia hết cho lane count; không hardcode loạt instructions hoặc vector width.
- **Đo:** correctness với dữ liệu rỗng/odd-size/overflow, so results scalar; JMH hoặc benchmark đúng tải, warm-up, CPU flags, x86-64/ARM64, p99/throughput và GC allocations.
- **Nâng cấp:** khóa phiên bản JDK, kiểm tra thay đổi API giữa incubator rounds, tách vector implementation sau interface và rollback sang scalar.

### C03 — Virtual threads + Structured Concurrency + Scoped Values

- **Trạng thái:** API virtual threads **S từ JDK21**; JEP491 là **R/runtime improvement JDK24**. `StructuredTaskScope` **P** tại JDK24 và **vẫn P JDK27**. `ScopedValue` **P** tại JDK24, **S từ JDK25**.
- **Cờ:** dùng virtual threads cơ bản không cần preview; dùng preview API JDK24 phải compile/run với preview enabled đúng version. Khi nâng lên JDK25, ScopedValue trở thành standard nhưng Structured Concurrency vẫn preview; **không copy nguyên Java24 preview scope code** khi API đã thay đổi.
- **Fallback:** `ExecutorService`/`CompletableFuture` cùng cancellation/timeout explicit khi chưa chấp nhận preview; context có thể truyền tường minh bằng immutable records, không bắt buộc dùng `ScopedValue` preview.
- **Test:** timeout, upstream lỗi, cancellation và interruption, shutdown, request context propagation, leaks, thread count, p95/p99, logging/JFR/observability.
- **Nâng cấp:** đưa Structured Concurrency vào module riêng, review JEP/API của target JDK và giữ bản implementation ổn định để rollback.

### C04 — Compact Object Headers và Generational Shenandoah

- **Trạng thái:** trên **HotSpot JDK24**, cả **Compact Object Headers (JEP450)** và **Generational Shenandoah (JEP404)** là **E**. Java25: COH **product JEP519, mặc định tắt**; Generational Shenandoah **product JEP521, opt-in**. Java27: COH **bật mặc định JEP534**, các GC còn tùy chọn/tình trạng vendor.
- **Cờ:** trên JDK24 COH cần `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`; các GC modes/options phải xác minh bằng `java -XX:+PrintFlagsFinal` và vendor docs, không mang mù cờ từ version khác.
- **Fallback:** giữ **G1** đang hoạt động tốt làm baseline; thử generational ZGC hoặc Shenandoah nếu độ trễ/throughput/heap yêu cầu. **ZGC non-generational không còn** từ JDK24 (JEP490).
- **Đo:** baseline có đủ warm-up; peak RSS, Java heap, allocated bytes, GC pause distribution, p95/p99, CPU, throughput, latency tails, OS/container limits và tải thực.
- **Nâng cấp:** thử một thay đổi mỗi lần (GC hoặc COH), canary, theo dõi hồi quy; rollback VM config/runtime bundle đã kiểm thử, không coi số giảm kích thước object header là cam kết giảm toàn bộ RSS.

### C05 — ML-KEM, ML-DSA, KDF và TLS

- **Trạng thái:** Java24 có **ML-KEM (JEP496, SunJCE)** và **ML-DSA (JEP497, SUN)** dưới các engine JCA/JCE chuẩn, **không preview**. KEM là key encapsulation, ML-DSA là digital signature. **`javax.crypto.KDF` preview tại JDK24**, **final tại JDK25 (JEP510)**.
- **Cờ:** ML-KEM/ML-DSA engine không cần preview; API KDF trên Java24 có preview requirements, hoặc có thể chọn đường derive phù hợp bằng API đã ổn định; nếu triển khai trên 25+ dùng KDF final.
- **Fallback:** dùng **TLS stack đã được hỗ trợ/audit** thay vì tự viết protocol từ KEM primitive. Xác thực public key/certificate chain; KDF/HKDF và AEAD giúp tạo session traffic keys khi protocol quy định.
- **Test:** interop hai peers, TLS 1.3, negotiated named group, certificate path, downgrade/error cases, nonce uniqueness, key rotation, FIPS/provider/HSM compatibility.
- **Nâng cấp:** **JDK27 JEP527** có hybrid ECDHE+ML-KEM TLS1.3, nhưng cần hai peers hỗ trợ. Chỉ công bố “hybrid đã được dùng” nếu handshake thực tế đàm phán nhóm tương ứng (ví dụ `X25519MLKEM768`) và security policies đạt.

### C06 — AOT, jlink, ASM và deployment

- **Trạng thái:** **JEP483 AOT class loading/linking** là **R/product HotSpot**; **JEP493 `jlink` không cần JMODs** là thay đổi **R**, **phụ thuộc JDK build vendor**. Không dùng `--enable-preview` hoặc Vector incubator flag để bật hai feature này.
- **Điều kiện:** AOT cache cần đúng luồng training/creation/production của JDK24; JDK25 JEP514 cải thiện CLI. `jlink` phải thực sự hỗ trợ link-from-runtime, có đủ modules và providers cho ứng dụng; không suy từ “JDK24” rằng mọi distribution đều hỗ trợ JEP493.
- **Fallback:** giữ đường chạy JVM/JAR truyền thống không dùng AOT cache và full JDK hoặc custom runtime có JMODs phù hợp; cập nhật thư viện ASM/Byte Buddy/agents hỗ trợ major68.
- **Đo:** startup p50/p95, warmup, heap/RSS/OCI image size, correctness/reflective loading, JCA/TLS providers, javaagents và toàn bộ lazy code paths. Thử trên artifact cuối, không chỉ `javac`.
- **Nâng cấp:** AOT cache/custom runtime gắn với **JDK/vendor/build, OS/arch, classpath/module graph** và cần tái tạo sau update security hoặc app changes; canary và rollback cùng bộ image/cache/agent đã kiểm thử.

**Hướng chấm:** mỗi bài được tối đa 5 điểm cho 5 nhóm mục đã nêu. Không trừ điểm chỉ vì chọn giải pháp khác nếu giải pháp ấy có điều kiện áp dụng rõ ràng và đầy đủ test/rollback.

## 14. Phần D và E — Kiểm chứng kết quả, lời giải mẫu

### 14.1. D1: Điều gì chứng minh Standard khác Preview?

**Kết quả đúng** của chương trình standard:

```text
[[1, 2], [3, 4], [5]]
```

`Gatherers.windowFixed(2)` gom hai phần tử mỗi window, và window cuối có thể **không đủ 2 phần tử**. Khi `--release 21`, code không compile do Java21 không cung cấp API `Gatherers`, chứ **không phải** vì Gatherers “incubator” hay “chưa bật preview”.

Với `ModulePreview24.java`, lệnh **không có** `--enable-preview` trên JDK24 phải bị compiler từ chối vì cú pháp `import module` còn preview. Khi bật cả ở compile và run trên JDK24, chương trình in:

```text
2
```

Nếu `javap -verbose` cho `major version: 68` và `minor version: 65535`, class đã phụ thuộc preview Java24. Đây là bằng chứng quan trọng hơn lời khẳng định bằng miệng. **Không dùng** class preview 24 trên JDK25 bằng cờ preview của 25; compile lại theo Java25 nơi module imports đã thành **standard**.

**Ví dụ câu tự giải thích đầy đủ:** “Tôi dùng Gatherers vì API được chuẩn từ Java24; không bật preview. Module imports trên cùng JDK vẫn preview nên cần bật `--enable-preview` ở compile/run và quản lý class-file preview. Khi nâng Java25 phải biên dịch lại, không chuyển binary preview qua JVM khác.”

### 14.2. D2: Điều gì chứng minh Incubator khác Experimental?

Với `Vector24`, một bản JDK24 có module `jdk.incubator.vector` và cờ tương ứng có thể in:

```text
WARNING: Using incubator modules: jdk.incubator.vector
lanes = <số tùy nền tảng>
all values equal 5
```

Thứ tự và ngôn ngữ cảnh báo tùy JVM. **Không gán lane count cố định**: `IntVector.SPECIES_PREFERRED` có thể khác theo platform/JIT. Giá trị **5** đến từ phép cộng 3 + 2 và được kiểm tra độc lập với số lanes. Với input thực không chia hết vector width, thêm loop xử lý tail hoặc mask và so với scalar reference.

`java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -version` chỉ kiểm tra khả năng bật feature trên **HotSpot JDK24**; để chứng minh lợi ích phải đo workload, Java heap, RSS/CPU, startup và độ trễ. Khi chuyển **JDK25**, option đã là product; trên **JDK27** tính năng bật mặc định. **Không tự giữ nguyên cặp cờ experimental cũ** mà không đối chiếu tài liệu bản JDK đích.

**Nếu module incubator hoặc VM option không có:** ghi `NOT SUPPORTED BY THIS RUNTIME`, full vendor/build và lý do. Đây là kết quả kiểm chứng hợp lệ; **không** thay bằng một cờ không liên quan để giả tạo PASS.

### 14.3. Ví dụ ADR đạt yêu cầu phần E

> **ADR — Service gom log và xử lý nhiều requests (minh họa)**
>
> **Runtime:** triển khai trên JDK 25 LTS đã cập nhật bản vá, vendor/build được chốt cùng container digest. Mục tiêu: p99 không tăng quá 5%, throughput tăng tối thiểu 10% hoặc giảm 10% RSS với cùng workload.
>
> **Chọn:** `Stream.gather` cho batching khi nó giúp code dễ hiểu, `Thread.ofVirtual()` cho I/O-bound request handling có giới hạn downstream concurrency. Thử AOT cache để giảm startup nhưng giữ chế độ JVM không AOT làm fallback. Dùng Class-File API chuẩn nếu cần xử lý bytecode nội bộ; không nâng ASM của third-party framework bằng override mù.
>
> **Không chọn vào core ngay:** Structured Concurrency vì JDK25 còn preview; Vector API vì vẫn incubator, chỉ nghiên cứu ở module độc lập có scalar fallback. Compact Object Headers đã product trong Java25 nhưng đang mặc định tắt: chỉ bật nếu benchmark heap/RSS, GC pause và p99 đạt; không dùng lại cờ experimental Java24.
>
> **Kiểm thử:** clean build, framework/agent compatibility, stress I/O với semaphore/backpressure, GC/JFR, 3 lần warm-up/canary, đo startup/throughput/RSS/p99, test TLS và AOT cache sau rebuild.
>
> **Rollout:** phát hành theo canary 5% → 25% → 100% với rollback runtime+app+agent+cache nguyên bộ, owner nhóm runtime. Đánh giá lại JEP khi nâng JDK sau.

ADR trên chỉ là **một ví dụ quyết định có điều kiện**, không phải khuyến nghị áp dụng ngay các SLO số học ấy cho mọi sản phẩm. Nhóm phải tự đặt SLO theo traffic và ngân sách hệ thống của mình.

## 15. Đọc điểm và chọn bước học tiếp theo

| Tổng điểm | Diễn giải | Bước tiếp theo |
|---|---|---|
| **90–100** | Phân biệt tốt trạng thái/API/VM và biết thiết kế nghiệm thu | Thử review một migration plan thực, kiểm peer/provider và build artifacts |
| **75–89** | Đã chọn đúng phần lớn nhưng còn nhầm một số điểm vận hành | Ôn phần nhãn/flags bị sai, làm lại C và lab thiếu bằng chứng |
| **60–74** | Có khái niệm nhưng thiếu suy luận version/rollback | Làm lại A/B, kiểm JVM target, compile-run flags và MR/preview versions |
| **Dưới 60** | Có nguy cơ áp dụng preview/incubator/experimental sai môi trường | Học lại mục 2–4, thực hành compile/run và sửa từng lỗi |
| **Chưa làm lab** | Điểm hiện tại **chưa đầy đủ** | Không tự báo readiness production; hoàn thành D hoặc ghi rõ phần chưa được thực thi |

### Các lỗi tư duy phải sửa trước khi triển khai

| Phát biểu sai | Điều cần nói thay |
|---|---|
| “Mọi tính năng trong bản Java 24 đều chuẩn.” | Phân loại riêng S/R/P/I/E **theo JDK 24**. |
| “Tính năng không preview thì chắc thuộc Java SE standard.” | AOT, GC và một số công cụ là **JDK/HotSpot product**, không thuộc chuẩn API Java SE. |
| “Muốn dùng Vector API chỉ việc bật preview.” | Vector là **incubator**, thường cần `--add-modules jdk.incubator.vector`. |
| “Experimental nghĩa là bật `--enable-preview`.” | Thường là VM option với experimental unlock, hoàn toàn khác preview API. |
| “Nếu build chạy JDK24 thì Java21 chắc chạy được.” | Kiểm `--release`, class-file major/minor, JDK APIs và third-party dependencies. |
| “File class preview 24 chạy được Java27 nếu bật preview.” | JVM chỉ load preview class của **cùng Java release**. |
| “Scoped Values và Structured Concurrency có trạng thái giống nhau trên JDK27.” | Scoped Values **final từ 25**, Structured Concurrency **vẫn preview trên 27**. |
| “Vector incubator sau nhiều năm chắc đã final.” | **JDK27 vẫn incubator**, xem JEP537. |
| “Compact Headers mãi experimental.” | JDK24 E, JDK25 product, JDK27 bật mặc định. |
| “ML-KEM trong JDK24 nghĩa là TLS 1.3 tự có hybrid.” | ML-KEM primitive khác **JDK27 JEP527 hybrid TLS**, cần peer và handshake thực. |
| “AOT cache là một Java native executable độc lập JVM.” | JEP483 là **cache hỗ trợ HotSpot class loading/linking**, không phải biến JAR thành native-image. |
| “Thư viện ASM cũ sẽ tự hiểu bytecode Java24 nếu JVM24 chạy.” | Bytecode readers/agents có version compatibility **riêng**, phải cập nhật và test. |
| “Có `-XX` flag là product/ổn định.” | Nhiều flags là experimental/diagnostic hoặc có thể đổi theo JDK. |
| “KEM/Signature provider có service thì cryptography đã an toàn.” | Kiểm key authentication, parameter sets, policy, API interop, TLS/AEAD/KDF, HSM và logs. |
| “Java 24 còn chạy được nên production cứ giữ luôn.” | Chọn JDK **còn bảo trì**, vá security và test lại mọi feature theo release mục tiêu. |

### Checklist readiness cuối bài

- [ ] Ghi được trạng thái **tại JDK 24**, không nhầm với trạng thái Java 25–27.
- [ ] Phân biệt **Java SE final** với **HotSpot/JDK product**.
- [ ] Biết `--enable-preview`, `--add-modules`, `-XX:+UnlockExperimentalVMOptions` và trường hợp không cần cờ.
- [ ] Biết minor `65535` biểu thị preview class theo **đúng release**, major Java24 là `68`.
- [ ] Chọn Gatherers/Class-File API khi Java runtime hỗ trợ; không gọi là incubator.
- [ ] Hiểu virtual threads core chuẩn từ JDK21, JEP491 là cải tiến runtime JDK24.
- [ ] Biết Scoped Values/KDF final Java25; Structured Concurrency/Vector vẫn chưa final trên JDK27.
- [ ] Biết Compact Object Headers và Generational Shenandoah thay đổi trạng thái từ 24 sang 25; COH mặc định bật 27.
- [ ] Biết ML-KEM/ML-DSA là các primitive khác nhau và TLS hybrid cần kiểm chứng handshake.
- [ ] Biết AOT/jlink phụ thuộc runtime build và cần tái tạo/kiểm thử khi đổi JDK.
- [ ] Có phương án thay thế, canary, metrics và rollback cho feature P/I/E hoặc product tùy VM.
- [ ] Không đánh dấu lab PASS khi chưa có bằng chứng biên dịch/chạy trên JDK mục tiêu.
- [ ] Kiểm cả third-party dependencies, processor/agents, OS/arch, cryptographic provider và final artifact.

## 16. Quy trình tự đánh giá lại khi Java tiếp tục phát hành

Khi JDK mới xuất hiện, **không bê nguyên bảng mục 3**. Áp dụng quy trình sau:

```text
Xác định JDK target + vendor + full build
                  |
                  v
Đọc JEP/Release Notes/Java SE API docs của đúng release
                  |
                  v
Ghi S (final Java SE), R (JDK product), P/I/E, hoặc removed
                  |
                  v
Kiểm flags, module graph và class-file major/minor
                  |
                  v
Compile và chạy các ví dụ/probe thực tế
                  |
                  v
Kiểm framework/agents/providers/GC/perf/interop
                  |
                  v
Quyết định adoption hoặc fallback; ghi ADR + rollback
```

**Câu kiểm tra cuối:** giả sử một thư viện đang quảng cáo “Java 27 compatible” nhưng dùng `StructuredTaskScope` và `jdk.incubator.vector`, liệu nó có thể coi cả hai là **Java SE standard** chưa? **Không.** Trên JDK27, Structured Concurrency vẫn preview và Vector vẫn incubator. Đơn vị phân phối cần công bố đúng flags, module availability, thay đổi API, phương án chạy thay thế và test.

**Câu kiểm tra về chuẩn hóa:** một thư viện dùng `ScopedValue` trên Java27 có cần `--enable-preview` chỉ vì nó từng preview ở Java24 không? **Không.** Tính năng này đã final từ Java25. Tuy nhiên code viết theo preview Java24 **có thể cần chỉnh và biên dịch lại**; “đã final” không làm mọi source/binary preview cũ tự tương thích.

**Câu kiểm tra về JVM:** JEP534 bật Compact Object Headers mặc định trên JDK27 có nghĩa dùng flag `-XX:+UnlockExperimentalVMOptions` của Java24 là cách duy nhất bật nó? **Không.** Trạng thái và default đã thay đổi, cần kiểm runtime config mới.

## 17. Nguồn chính thức và tài liệu còn hiệu lực

**Cơ chế phiên bản và cách sử dụng:**

1. [Oracle — Java 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — đầy đủ danh mục final/preview/incubator/experimental trên JDK24.
2. [Oracle — JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html) — các JEP chuyển sang final/product ở JDK25.
3. [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — Structured Concurrency preview, Vector incubator, Compact Headers mặc định và TLS hybrid.
4. [Oracle — Using Preview Features, JDK 24](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) — `--enable-preview` khi compile/run.
5. [Oracle — `javac` Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) — `--release`, preview, module flags.
6. [Oracle — ClassFileVersion, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFileVersion.html) — major/minor, `65535` của preview.
7. [OpenJDK — JEP 12: Preview Features](https://openjdk.org/jeps/12) và [JEP 11: Incubator Modules](https://openjdk.org/jeps/11) — cơ chế và cam kết vòng đời hai nhóm.

**Các tính năng chuẩn/product của Java 24:**

8. [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) và [JEP 484: Class-File API](https://openjdk.org/jeps/484) — Java SE standard.
9. [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444) và [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — API chuẩn từ 21, cải tiến HotSpot 24.
10. [OpenJDK — JEP 483: AOT Class Loading & Linking](https://openjdk.org/jeps/483) và [JEP 514: AOT Command-Line Ergonomics](https://openjdk.org/jeps/514) — runtime optimization 24/25.
11. [OpenJDK — JEP 493: Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493) và [JEP 490: ZGC Non-Generational Removal](https://openjdk.org/jeps/490) — build-dependent jlink và GC change.
12. [OpenJDK — JEP 496: ML-KEM](https://openjdk.org/jeps/496), [JEP 497: ML-DSA](https://openjdk.org/jeps/497), [JEP 527: Hybrid TLS 1.3](https://openjdk.org/jeps/527) — phân biệt provider primitive và TLS protocol.
13. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM API chuẩn từ JDK22.

**Preview, incubator, experimental và thay đổi trạng thái:**

14. [OpenJDK — JEP 499: Structured Concurrency 4th Preview](https://openjdk.org/jeps/499), [JEP 533: 7th Preview](https://openjdk.org/jeps/533) — chưa final đến JDK27.
15. [OpenJDK — JEP 487: Scoped Values 4th Preview](https://openjdk.org/jeps/487), [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — final từ JDK25.
16. [OpenJDK — JEP 478: KDF Preview](https://openjdk.org/jeps/478), [JEP 510: KDF API](https://openjdk.org/jeps/510) — final JDK25.
17. [OpenJDK — JEP 489: Vector 9th Incubator](https://openjdk.org/jeps/489), [JEP 537: 12th Incubator](https://openjdk.org/jeps/537) — vẫn incubator JDK27.
18. [OpenJDK — JEP 450: Compact Object Headers Experimental](https://openjdk.org/jeps/450), [JEP 519: Product](https://openjdk.org/jeps/519), [JEP 534: Default](https://openjdk.org/jeps/534) — chuỗi JDK24→25→27.
19. [OpenJDK — JEP 404: Generational Shenandoah Experimental](https://openjdk.org/jeps/404), [JEP 521: Product](https://openjdk.org/jeps/521) — chuyển trạng thái Java24→25.
20. [OpenJDK — JEP 488: Primitive Patterns 2nd Preview](https://openjdk.org/jeps/488), [JEP 532: 5th Preview](https://openjdk.org/jeps/532) — còn preview JDK27.
21. [OpenJDK — JEP 494: Module Import Declarations 2nd Preview](https://openjdk.org/jeps/494), [JEP 511: Standard](https://openjdk.org/jeps/511) — final JDK25.
22. [OpenJDK — JEP 495: Simple Source Files 4th Preview](https://openjdk.org/jeps/495), [JEP 512: Compact Source Files](https://openjdk.org/jeps/512) — chuyển thành final với tên/cú pháp đã cập nhật.
23. [OpenJDK — JEP 492: Flexible Constructor Bodies 3rd Preview](https://openjdk.org/jeps/492), [JEP 513: Final](https://openjdk.org/jeps/513) — final từ JDK25.
24. [Oracle — Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — trạng thái thực của các tính năng mới nhất.
