# Chọn chế độ `--illegal-native-access` và hiểu hành vi mặc định của JDK 24

## 1. Mục tiêu: kiểm soát việc đi ra ngoài ranh giới an toàn của Java

Các chương trình Java có thể gọi thư viện C/C++, thư viện hệ điều hành hoặc truy cập bộ nhớ ngoài heap bằng **Java Native Interface (JNI)** và **Foreign Function & Memory API (FFM)**. Những khả năng này cần thiết cho database drivers, thư viện nén, đồ họa, cryptography providers, hardware bindings và nhiều framework, nhưng một khai báo sai về con trỏ/hàm native có thể khiến **cả JVM crash hoặc làm hỏng bộ nhớ**, vượt ra ngoài các bảo đảm an toàn thông thường của Java.

Từ **JDK 24**, **JEP 472 — Prepare to Restrict the Use of JNI** đưa việc **load/link native code qua JNI** vào chung cơ chế kiểm soát với các phương thức **restricted** của FFM API. Hai cờ thường bị nhầm là:

- **`--enable-native-access=M1,M2,...`**: **cấp quyền rõ ràng** cho những module được tin cậy để sử dụng các thao tác native bị hạn chế. Với code trên **class path**, dùng `ALL-UNNAMED`.
- **`--illegal-native-access=allow|warn|deny`**: chọn **hành vi khi một module chưa được cấp quyền nhưng vẫn cố làm thao tác native bị hạn chế**.

Đây là bài học trong chương **Quyền truy cập native**, thuộc module **JAVA_VERSION_JAVA24**, với đề mục **“Chọn chế độ `--illegal-native-access` và hiểu hành vi mặc định của JDK 24”**. Mục tiêu không phải “tắt hết cảnh báo”, mà là **xác định đúng module cần quyền, cấp quyền tối thiểu, chạy kiểm thử với `deny` và chuẩn bị cho JDK khắt khe hơn**.

> **Tính cập nhật, ngày 29/11/2026:** `--illegal-native-access=warn` là **mặc định thực tế của JDK 24, 25, 26 và 27** theo Oracle `java` manuals. Một **bản JDK trong tương lai** sẽ đổi mặc định thành `deny`, nhưng tài liệu **chưa chỉ định release GA chính xác**. Không khẳng định “Java 27 đã mặc định deny”. `allow` chỉ nên là **đường lùi tạm** vì tài liệu dự kiến loại bỏ tùy chọn này trong quá trình siết chặt. Giải pháp dài hạn vẫn là **`--enable-native-access` theo module**.

| Mốc | Điều cần biết |
| --- | --- |
| **Trước Java 24** | JNI chưa được kiểm soát thống nhất như FFM; một số tương tác FFM restricted có cơ chế từ chối khác khi đã chỉ định cấp quyền cho module |
| **Java 24 — JEP 472** | JNI và FFM dùng chung quy tắc `allow / warn / deny`; **mặc định `warn`** |
| **Java 25–27** | `warn` **vẫn mặc định**; `--enable-native-access` và phép kiểm tra `deny` vẫn áp dụng |
| **Bản JDK tương lai** | Dự kiến `deny` thành mặc định; `allow` sẽ bị loại bỏ theo lộ trình, **chưa gắn mốc GA chắc chắn** |

**Không cần `--enable-preview`** chỉ để sử dụng cờ này. FFM API là API chính thức từ Java 22 (JEP 454); tính năng kiểm soát native ở JDK 24 là thay đổi **runtime/integrity**, không phải cú pháp Java preview.

Sau bài, bạn có thể: (1) chọn đúng mode; (2) phân biệt **vi phạm quyền** với **thất bại native library**; (3) hiểu module **nào** cần cấp quyền trong JNI và FFM; (4) chạy ví dụ FFM có kiểm soát để quan sát cả ba mode; (5) tìm các thư viện phụ thuộc native bằng `jnativescan`/JFR và triển khai `deny` an toàn.

Nguồn chính: [JEP 472](https://openjdk.org/jeps/472), [Oracle JDK 24 — The `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html), [Oracle JDK 24 — Restricted Methods](https://docs.oracle.com/en/java/javase/24/core/restricted-methods.html), [Oracle JDK 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 2. “Illegal native access” nghĩa là gì?

Một hành động **illegal native access** xảy ra khi **code trong một module chưa được cấp native access** thực hiện một thao tác mà JDK đánh dấu là **restricted native operation**. Từ “illegal” ở đây nói về **quyền theo module**, không có nghĩa thư viện C đã bị phát hiện có mã độc hay code chắc chắn chạy sai.

```mermaid
flowchart TD
    A[Java code cần native operation] --> B{Module đã được enable native access?}
    B -->|Có| C[Cho phép restricted operation]
    B -->|Không| D{--illegal-native-access mode?}
    D -->|allow| E[Cho chạy, không phát cảnh báo]
    D -->|warn: mặc định JDK 24–27| F[Cho chạy, stderr warning lần đầu của module]
    D -->|deny| G[IllegalCallerException, không cho thao tác bị hạn chế]
    C --> H[JNI/FFM và native implementation vẫn có rủi ro riêng]
    E --> H
    F --> H
```

**Phân biệt hai loại kiểm tra:**

1. **Kiểm tra quyền**: module có được phép gọi restricted method hoặc liên kết native method không?
2. **Kiểm tra tính đúng đắn**: native library có tồn tại không, ABI/signature có khớp không, con trỏ có hợp lệ không, lifecycle/threads có an toàn không?

**`--enable-native-access` không biến native code thành an toàn** và **`--illegal-native-access=deny` không bảo vệ bạn khỏi mọi bug native** trong module đã được cấp quyền. JNI/FFM vẫn có thể làm hỏng bộ nhớ nếu truyền sai đối số hoặc quản lý tài nguyên sai.

### 2.1. Những thao tác nào bị giới hạn?

| Cơ chế | Ví dụ thao tác restricted hoặc được kiểm soát | Nguy cơ và thời điểm kiểm tra |
| --- | --- | --- |
| **JNI — load thư viện** | `System.load(...)`, `System.loadLibrary(...)`, `Runtime.load(...)`, `Runtime.loadLibrary(...)` | Load có thể chạy native initialization/`JNI_OnLoad`; **module gọi load** cần native access |
| **JNI — binding** | Lần đầu gọi một method được khai báo `native` để JVM liên kết nó với hàm JNI | Không thể xác minh ABI/signature của C bằng hệ thống type Java; **module khai báo native method** cần native access |
| **FFM — downcall** | `Linker.downcallHandle(...)` | Tạo method handle trỏ tới hàm ngoài JVM; descriptor sai có thể crash |
| **FFM — upcall** | `Linker.upcallStub(...)` | Chuyển callback Java thành function pointer để code native gọi |
| **FFM — nạp thư viện** | `SymbolLookup.libraryLookup(...)` | Việc nạp thư viện có thể chạy native initialization |
| **FFM — thay đổi giới hạn memory** | `MemorySegment.reinterpret(...)`, `AddressLayout.withTargetLayout(...)` | Có thể mở rộng phạm vi truy cập địa chỉ hoặc lifetime theo cách JVM không chứng minh được |
| **FFM — chuyển tiếp quyền** | `ModuleLayer.Controller.enableNativeAccess(...)` | Cấp quyền native cho module động; bản thân thao tác cấp quyền được bảo vệ |

Bảng này là **các thao tác tiêu biểu**, không phải danh mục đóng vĩnh viễn: kiểm tra `@Restricted` trong **Javadoc của đúng bản JDK**. Không phải mọi thao tác FFM đều cần quyền; ví dụ tạo arena, dùng `MemorySegment` để truy cập vùng memory hợp lệ theo layout có kiểm soát không đồng nghĩa với việc gọi một restricted method.

### 2.2. JNI: quyền thuộc module gọi `load` và module **khai báo** `native`

Ví dụ kiến trúc:

```text
module app.frontend  --gọi-->  module vendor.codec
                                 ├── static { System.loadLibrary("codec"); }
                                 └── public static native int transform(...);
```

Trong ví dụ này, nếu `System.loadLibrary` và khai báo `native` đều nằm trong `vendor.codec`, **`vendor.codec`** cần được cấp native access. **`app.frontend` không tự cần native access chỉ vì nó gọi public method đã khai báo `native` ở một module khác**. Nếu `app.frontend` có thêm lệnh `System.loadLibrary(...)` của riêng nó thì module đó cũng cần quyền.

Đây là khác biệt quan trọng với suy luận “cấp quyền cho main module là đủ”. Với FFM, **module gọi phương thức restricted** là module cần native access, ngay cả khi loại `Linker`/`MemorySegment` nằm trong `java.base`.

### 2.3. Cảnh báo xuất hiện khi nào?

Trên JDK 24 ở `warn`:

- Việc **load** thư viện không được cấp quyền có thể phát cảnh báo ngay khi `System.loadLibrary`/`Runtime.loadLibrary` được gọi.
- **Binding native method** diễn ra **lần đầu native method được gọi**, không phải lúc JVM chỉ đọc khai báo `native` trong class file. Khi binding lần đầu mà module chưa được cấp quyền, JVM có thể cảnh báo.
- **FFM restricted method** bị kiểm tra khi code gọi phương thức restricted.
- JEP 472 quy định **nhiều nhất một cảnh báo cho mỗi module trong một lần chạy JVM**. Không có cảnh báo **không chứng minh** toàn bộ ứng dụng không dùng JNI/FFM: có thể module đã được cấp quyền, đường code chưa được gọi, hoặc `allow` đang được bật.

Warnings đi ra **stderr**, không nhất thiết qua logger framework. Chúng mô tả đường gọi hoặc module cần `--enable-native-access` và hướng thay đổi trong tương lai; nội dung chính xác phụ thuộc bản JVM. **Không lọc/mute stderr để xem như đã khắc phục.**

## 3. Chọn `allow`, `warn` hay `deny` đúng mục đích

### 3.1. Ma trận hành vi của JDK 24

| Mode | Module **chưa được** cấp native access | Có cảnh báo? | Trường hợp sử dụng |
| --- | --- | --- | --- |
| **`allow`** | Cho phép restricted native operation | **Không** | **Tương thích ngắn hạn** khi chưa thể sửa cấu hình; không phải mặc định mới nên chọn |
| **`warn`** | Cho phép restricted native operation | **Có**, nhiều nhất một warning/module | **Mặc định JDK 24–27**, phát hiện phụ thuộc native khi thử nghiệm/chạy ứng dụng |
| **`deny`** | **Từ chối**, ném `IllegalCallerException` | Không cần dựa vào warning để phát hiện lỗi | **Kiểm thử khả năng sẵn sàng cho bản JDK tương lai**, triển khai nghiêm ngặt khi đã cấp đúng quyền |

**Quan trọng:** Cả ba mode chỉ quyết định phản ứng đối với **module chưa được cấp quyền**. Với module đã được `--enable-native-access`, các restricted operations hợp lệ về quyền **không bị chặn bởi `deny`**.

### 3.2. Hai cờ có vai trò bổ sung, không thay thế nhau

```bash
# Không phải cấu hình khuyến nghị dài hạn: cho mọi module không có quyền vẫn gọi native.
java --illegal-native-access=allow -jar app.jar

# Mặc định JDK 24: cho chạy nhưng cảnh báo nếu module chưa được cho phép.
java --illegal-native-access=warn -jar app.jar

# Fail-fast khi thiếu quyền: phù hợp CI/integration test sau khi cấp quyền cần thiết.
java --illegal-native-access=deny -jar app.jar

# Mẫu đúng cho ứng dụng class path có native code: cấp quyền + deny những module khác.
java --enable-native-access=ALL-UNNAMED --illegal-native-access=deny -jar app.jar
```

**Cặp cuối không phải luôn tối ưu:** `ALL-UNNAMED` cấp quyền cho **mọi code trong các unnamed modules/class path**, kể cả third-party dependencies không cần native access. Nếu có thể, **đặt thành phần native trên module path** rồi chỉ cấp quyền cho **named module cụ thể**. Đây là cách dùng nguyên tắc *least privilege* với khả năng mà JVM có thể kiểm soát.

### 3.3. Khi nào chọn từng mode?

- **`warn`:** dùng khi đánh giá ứng dụng cũ trên JDK 24–27 để thu thập warnings mà không gián đoạn ngay. Phù hợp giai đoạn discovery, **không phải trạng thái hoàn thành di trú**.
- **`deny`:** dùng cho CI và **staging giống production**, kèm `--enable-native-access` chỉ cho modules cần thiết. Khi toàn bộ test/release gates đạt, có thể chủ động dùng trong production để không bị bất ngờ khi JDK đổi mặc định.
- **`allow`:** chỉ là **biện pháp tạm thời đã ghi nhận rủi ro và thời hạn loại bỏ**, ví dụ một dependency chưa có phiên bản tương thích, trong khi có cách cô lập tác động. Không khuyến cáo dùng để che vấn đề trong ứng dụng mới.

**Đừng đoán năm đổi mặc định:** Oracle `java` manual của **JDK 27** vẫn ghi `warn` là default và `deny` là default của tương lai. Kế hoạch có thể thay đổi; kiểm tra release notes **của phiên bản chuẩn bị nâng**.

## 4. Cấp native access: named module và class path khác nhau

### 4.1. Ứng dụng trên class path / `-jar`

Code chạy từ class path hoặc một JAR được khởi động bằng `java -jar` thường nằm trong **unnamed module**. Không có tên module riêng để cấp quyền chính xác cho một JAR cụ thể. Cú pháp:

```bash
java --enable-native-access=ALL-UNNAMED --illegal-native-access=deny -cp "app.jar:lib/*" com.example.Main
```

Trên Windows, dùng dấu `;` thay cho dấu `:` ở class path: `-cp "app.jar;lib/*"`. Ví dụ command này **chỉ áp dụng khi có class `com.example.Main`**, không phải file runnable trong mục lab bên dưới. Nếu ứng dụng dùng `-jar`, chạy `-jar app.jar` thay `-cp ... com.example.Main`.

**Phạm vi:** `ALL-UNNAMED` cấp quyền cho mọi unnamed module, không phải mọi named module. Nếu một third-party library đã nằm trên module path với tên `vendor.codec`, cấp `ALL-UNNAMED` **không tự cấp quyền cho `vendor.codec`**.

### 4.2. Ứng dụng có module names

Khi module cần quyền đã xác định, dùng danh sách ngăn bằng dấu phẩy:

```bash
java --module-path "app-modules" \
     --enable-native-access=vendor.codec,app.nativebridge \
     --illegal-native-access=deny \
     --module app.main/com.example.Main
```

Trong ví dụ:

- **`vendor.codec`, `app.nativebridge`** là **tên module giả định** chỉ để minh họa cấu hình.
- **`app.main`** không mặc nhiên cần quyền chỉ vì là main module.
- Nếu vendor đổi tên module, đổi thư viện từ module path về class path hoặc dùng shaded/uber-JAR, cấu hình quyền phải được rà soát lại.

Ngay cả **automatic module** (một JAR chưa có `module-info.class` nhưng được đặt trên module path) cũng có **tên module**. Điều này có thể giúp cấp quyền hạn chế hơn `ALL-UNNAMED` trong quá trình di trú. Nên dùng `jar --describe-module --file vendor.jar` hoặc xem module resolution để biết **tên thực tế**, tránh suy từ tên file khi manifest `Automatic-Module-Name` đã đặt tên riêng.

### 4.3. Cách cấu hình ngoài lệnh `java`

Trong các môi trường launcher/container phức tạp, có một số cách do Oracle hỗ trợ:

| Cách | Ví dụ | Khi nào nên dùng |
| --- | --- | --- |
| JVM command line | `--enable-native-access=vendor.codec` | **Ưu tiên** khi quản lý startup flags tường minh |
| `JDK_JAVA_OPTIONS` | `JDK_JAVA_OPTIONS="--enable-native-access=ALL-UNNAMED --illegal-native-access=deny"` | CI/container launchers cần tiêm options; chú ý mọi Java process dùng biến môi trường |
| Java argument file | `java @native-options.args -jar app.jar` | Startup script có nhiều flags, dễ kiểm tra version-control |
| Executable JAR manifest | `Enable-Native-Access: ALL-UNNAMED` | Chỉ **`ALL-UNNAMED`** được hỗ trợ trong manifest field này; giới hạn least privilege |
| `jlink` runtime image | `--add-options` plugin | Tạo custom runtime có startup options theo chính sách deploy |
| Dynamic module layer | `ModuleLayer.Controller.enableNativeAccess(module)` | Hạ tầng tạo module layer động; **bản thân lời gọi cấp quyền là restricted** |

**Không** coi manifest là cách tùy ý cho phép `Enable-Native-Access: vendor.codec`: JEP 472 chỉ định **giá trị `ALL-UNNAMED`** cho trường manifest. Với named module, ưu tiên JVM options của deployment hoặc cấu hình launcher.

**Không thay thế bằng `--add-opens`, `--add-exports`, `--enable-preview` hoặc `--illegal-access`.** Các tùy chọn này giải quyết chuyện khác (reflection/package encapsulation, preview APIs hoặc chính sách cũ); chúng **không cấp native access**.

## 5. Lab Java 24: quan sát ba mode bằng FFM mà không cần C compiler

Để người học có thể kiểm chứng ngay trên **JDK 24**, dùng một thao tác FFM được đánh dấu `restricted` nhưng **không gọi bất kỳ native library tùy ý nào**. Ta chỉ cấp phát **8 byte** trong `Arena.ofConfined()` rồi dùng `MemorySegment.reinterpret(8)` **giữ nguyên kích thước**, không mở rộng địa chỉ và không đọc vượt bounds.

> **Vì sao đây là minh họa có kiểm soát?** `MemorySegment.reinterpret(...)` là một restricted method vì trong trường hợp chung nó có thể tạo alias với giới hạn không an toàn. Trong bài này, alias được giữ **cùng kích thước và cùng scope**, rồi chỉ truy cập đúng byte offset hợp lệ. Mục đích là thấy **permission check**, không dạy thủ thuật truy cập bộ nhớ tùy ý.

Tạo file `NativeAccessModes24.java`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class NativeAccessModes24 {
    public static void main(String[] args) {
        Module caller = NativeAccessModes24.class.getModule();
        System.out.printf("module=%s, nativeAccessEnabled=%s%n",
                caller.isNamed() ? caller.getName() : "ALL-UNNAMED",
                caller.isNativeAccessEnabled());

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment original = arena.allocate(ValueLayout.JAVA_LONG);

            // Restricted FFM call: alias có cùng kích thước 8 byte;
            // KHÔNG mở rộng địa chỉ hoặc truy cập vượt giới hạn.
            MemorySegment alias = original.reinterpret(original.byteSize());

            alias.set(ValueLayout.JAVA_LONG, 0, 42L);
            System.out.println("result=" + alias.get(ValueLayout.JAVA_LONG, 0));
        }
    }
}
```

Biên dịch bằng **JDK 24**, không cần preview:

```bash
java --version
javac --version
javac --release 24 NativeAccessModes24.java
```

### 5.1. Test 1 — JDK 24 mặc định: `warn`

```bash
java NativeAccessModes24
```

Kỳ vọng:

```text
module=ALL-UNNAMED, nativeAccessEnabled=false
result=42
```

Ngoài các dòng stdout, JVM **có thể in warning lên stderr** liên quan `MemorySegment.reinterpret`, module unnamed và gợi ý `--enable-native-access=ALL-UNNAMED`. **Không so khớp nguyên văn warning** trong unit test, vì wording phụ thuộc release/build. Điều quan trọng là restricted operation **vẫn thực hiện thành công** ở mode `warn`.

### 5.2. Test 2 — Cố ý chọn `allow`

```bash
java --illegal-native-access=allow NativeAccessModes24
```

Kỳ vọng phần dữ liệu chương trình vẫn in `result=42` nhưng **không có warning do native access restriction**. `caller.isNativeAccessEnabled()` vẫn là `false`: `allow` chỉ khiến JVM **bỏ qua vi phạm trong mode hiện tại**, không cấp một capability riêng cho unnamed module. Điều này giải thích tại sao **`allow` không phải biện pháp thay thế `--enable-native-access`**.

### 5.3. Test 3 — Kiểm tra nghiêm ngặt bằng `deny`

```bash
java --illegal-native-access=deny NativeAccessModes24
```

Kỳ vọng: thao tác `reinterpret` bị từ chối bằng **`java.lang.IllegalCallerException`** và chương trình kết thúc với exit code lỗi; **không in `result=42`**. Đây là điều mong muốn trong negative test: cấu hình chưa cấp native access cho class path.

```text
module=ALL-UNNAMED, nativeAccessEnabled=false
Exception in thread "main" java.lang.IllegalCallerException: ...
```

**Không** bắt `IllegalCallerException` rồi âm thầm tiếp tục một luồng native không được bảo vệ. Trong test harness, có thể bắt nó ở tầng ngoài để báo thiếu cấu hình và dừng; trong production, cần bổ sung quyền đúng module.

### 5.4. Test 4 — Cấp quyền rõ ràng và giữ `deny`

```bash
java --enable-native-access=ALL-UNNAMED --illegal-native-access=deny NativeAccessModes24
```

Kỳ vọng:

```text
module=ALL-UNNAMED, nativeAccessEnabled=true
result=42
```

Đây là **mẫu cấu hình phù hợp để kiểm thử**: một module được cấp quyền có thể gọi restricted method, trong khi bất kỳ module chưa được cấp quyền khác vẫn sẽ bị từ chối. `isNativeAccessEnabled()` phản ánh **quyền native access thực sự**, không phải toàn bộ mức độ an toàn hoặc tính đúng đắn của vùng nhớ.

### 5.5. Tổng hợp bốn lần chạy

| Lần chạy | Quyền của unnamed module | Mode | Outcome của `reinterpret` | Warning native access |
| --- | --- | --- | --- | --- |
| `java NativeAccessModes24` | Chưa cấp | `warn` mặc định | Thành công | Có thể thấy warning đầu tiên |
| `--illegal-native-access=allow` | Chưa cấp | `allow` | Thành công | Không |
| `--illegal-native-access=deny` | Chưa cấp | `deny` | **`IllegalCallerException`** | Không cần warning |
| `--enable-native-access=ALL-UNNAMED --illegal-native-access=deny` | **Đã cấp** | `deny` | Thành công | Không |

**Thử nghiệm trên JDK 25–27:** source này tiếp tục sử dụng API FFM chuẩn. Có thể biên dịch bằng `javac NativeAccessModes24.java` trên JDK đích, giữ nguyên bốn lệnh; theo tài liệu JDK 27, `warn` vẫn là mặc định. Thông báo cụ thể và chi tiết native access policies có thể phát triển; dựa vào Javadoc/`java --help` của phiên bản thật.

## 6. Ví dụ named module: chỉ cấp quyền cho module cần FFM

Phần trước dùng `ALL-UNNAMED` vì code ở class path. Khi build một **explicit module**, ta có thể dùng một tên module tường minh, giảm phạm vi cấp quyền.

Tạo cây source:

```text
src/
└── native.demo/
    ├── module-info.java
    └── demo/
        └── NativeProbe.java
```

File `src/native.demo/module-info.java`:

```java
module native.demo {
}
```

File `src/native.demo/demo/NativeProbe.java`:

```java
package demo;

import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

public class NativeProbe {
    public static void main(String[] args) {
        Module current = NativeProbe.class.getModule();
        System.out.println("module=" + current.getName());
        System.out.println("enabled=" + current.isNativeAccessEnabled());

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(8);
            // Restricted, nhưng giữ nguyên 8 byte hợp lệ.
            MemorySegment alias = segment.reinterpret(8);
            System.out.println("size=" + alias.byteSize());
        }
    }
}
```

Chạy trên **JDK 24** với lệnh dưới đây trong thư mục có `src`. Không cần `requires java.base;` trong descriptor vì JPMS mặc định cho mỗi module đọc `java.base`.

```bash
javac --release 24 --module-source-path src -d mods -m native.demo

# Kiểm chứng thiếu quyền: thất bại với IllegalCallerException.
java --module-path mods --illegal-native-access=deny \
     --module native.demo/demo.NativeProbe

# Chỉ cấp quyền cho module native.demo; thành công.
java --module-path mods \
     --enable-native-access=native.demo \
     --illegal-native-access=deny \
     --module native.demo/demo.NativeProbe
```

Kết quả phần dữ liệu của lệnh thứ hai (đã cấp quyền):

```text
module=native.demo
enabled=true
size=8
```

Dấu `\` ở cuối dòng là nối dòng **Bash**; với PowerShell có thể đặt toàn bộ flags trên một dòng. Lệnh `javac` sẽ tạo thư mục `mods` nếu cần theo bộ biên dịch/module output; đảm bảo có quyền ghi và không dùng thư mục đang thuộc bài build khác.

**Tại sao đáng dùng named module?** Khi mở rộng dự án, chỉ `native.demo` được phép sử dụng các phương thức restricted, thay vì mọi JAR trên class path. Nếu một thư viện native nằm trong **automatic module**, bạn cũng có thể gán/kiểm tra tên module thực rồi cấp đúng tên đó mà chưa cần sửa toàn bộ JAR để có `module-info.java`.

## 7. JNI: đừng nhầm `System.loadLibrary` với việc gọi `native`

Trong JNI, hai điểm có thể cần quyền khác nhau. Ví dụ cấu trúc code của một wrapper **chỉ minh họa thiết kế**, **không chạy được nếu chưa có native library thật**:

```java
package vendor.codec;

public final class NativeCodec {
    static {
        System.loadLibrary("codec");  // RESTRICTED library loading
    }

    public static native int checksum(byte[] payload);
    // Binding xảy ra lúc native method được gọi lần đầu.
}
```

**Lưu ý:** Đoạn này chỉ là minh họa. Để chạy JNI thật, phải có thư viện `codec` được build đúng OS/architecture và exported native function khớp với Java/JNI signature. Ví dụ **không** cung cấp binary/C source và không khuyến nghị tự tải file `codec.dll`/`libcodec.so` từ Internet để thử.

Ở JDK 24:

1. Khi module `vendor.codec` **gọi `System.loadLibrary`**, module gọi cần native access, vì quá trình load có thể thực thi native initialization code.
2. Khi `NativeCodec.checksum(...)` được gọi lần đầu, JVM thực hiện **binding** đến hàm native. Module **khai báo `checksum`** cần native access.
3. Nếu một module khác `app.main` chỉ gọi `NativeCodec.checksum(...)` mà không tự load lib hay khai báo method native, bản thân `app.main` **không nhất thiết cần** quyền.
4. Có `--enable-native-access=vendor.codec` không bảo đảm library có trên disk, ABI đúng hay không có bug. Nếu không tìm thấy thư viện, JVM có thể ném **`UnsatisfiedLinkError`**, khác với **`IllegalCallerException`** do quyền.

**Cảnh báo “native method bound” chỉ xảy ra ở lần binding đầu**, không được phát lặp lại ở mọi lần gọi `checksum`. Vì vậy quan sát một warning không nói được native method đó được gọi bao nhiêu lần hoặc chiếm bao nhiêu CPU.

### 7.1. JNI và FFM bị quản lý thống nhất ở điểm nào?

JEP 472 đưa **library loading** và **native linking/binding** của JNI dưới cùng cơ chế `--enable-native-access`/`--illegal-native-access` như restricted methods của FFM. Điều đó **không** biến toàn bộ JNI thành FFM, cũng không làm hai API có cùng kiểu dữ liệu/ownership semantics.

**Chi tiết migration:** Trước JDK 24, khi một số module được `--enable-native-access`, FFM restricted calls từ những module khác có thể đã bị ném `IllegalCallerException` thay vì warning. Từ JDK 24, **mặc định `warn` thống nhất JNI và FFM**, nên thêm `--enable-native-access=M` **không tự biến các module khác thành deny**. Muốn giữ chính sách chặt, phải đặt:

```bash
java --enable-native-access=M --illegal-native-access=deny ...
```

`M` là tên module thực tế, không phải ký tự đặc biệt được JVM tự giải quyết. Cú pháp này là **mẫu minh họa**, thay bằng danh sách tên module thật và launcher hợp lệ.

## 8. Phát hiện phụ thuộc native bằng `jnativescan` và quan sát runtime

### 8.1. `jnativescan`: phân tích tĩnh thư viện trước khi chạy

JDK 24 cung cấp **`jnativescan`**, tìm các chỗ tham chiếu restricted methods và các method được khai báo `native` trong JAR. Đây là bước rất hữu ích để xây danh sách module cần quyền khi thư viện bên thứ ba chưa ghi rõ.

Ví dụ với những JAR thực của ứng dụng:

```bash
# Phân tích toàn bộ JAR trên class path; các class nằm trong ALL-UNNAMED.
jnativescan --class-path app.jar
jnativescan --class-path app.jar --print-native-access

# Đặt dependency JAR lên module path và quét theo root module.
jnativescan --module-path "mlib" --add-modules app.main
jnativescan --module-path "mlib" --add-modules app.main \
            --print-native-access

# Xác định target release khi phân tích nhiều JDK/multi-release JARs.
jnativescan --class-path app.jar --release 24
```

**`app.jar`, `mlib` và `app.main` chỉ là placeholders**. Với bài lab `NativeAccessModes24.java` ở mục 5, cần **đóng gói thành JAR** trước khi `jnativescan --class-path`; `jnativescan` nhận JAR/module path, **không phải lệnh quét một file `.java` đơn lẻ**.

Khi thêm `--print-native-access`, kết quả có thể là tên module hoặc `ALL-UNNAMED`; không nên xem nó là danh sách “cứ cấp hết quyền là an toàn”. Hãy đọc cây chi tiết, xác minh thật sự dùng phương thức nào và có thể thay thế bằng Java API an toàn hơn không.

**Giới hạn phân tích tĩnh:** `jnativescan` không thể bảo đảm tìm mọi đường thực thi qua reflection, động hóa class loading, bytecode generation, JNI side effects hoặc thư viện native được gọi theo cách không biểu lộ trong JAR lúc quét. Nên kết hợp **integration tests phủ các đường chạy quan trọng** và quan sát runtime.

### 8.2. JFR theo dõi nạp/unload thư viện

JDK Flight Recorder có sự kiện:

- **`jdk.NativeLibraryLoad`**
- **`jdk.NativeLibraryUnload`**

Ví dụ cho một ứng dụng đã có sẵn:

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -XX:StartFlightRecording=filename=native-access.jfr,settings=profile,dumponexit=true \
     -jar app.jar

jfr print --events jdk.NativeLibraryLoad,jdk.NativeLibraryUnload native-access.jfr
```

**Giới hạn:** JFR chỉ phản ánh các sự kiện đã được bật và xảy ra **trong lúc recording**. Không có sự kiện không đồng nghĩa không có JNI/FFM; một native library có thể đã load trước khi bắt đầu record hoặc đường code chưa được thực thi. Nếu chương trình hoàn toàn không nạp library, không thể trông đợi sự kiện chỉ vì nó gọi `MemorySegment.reinterpret`. JFR không thay thế công cụ phân tích nguồn, dependency inventory hoặc đánh giá bảo mật native library.

JFR files có thể chứa metadata ứng dụng/path thông tin nhạy cảm; bảo vệ và xóa theo chính sách observability hiện hành.

### 8.3. Warnings trong logs hữu ích nhưng chưa đủ

Ở mode `warn`, JVM phát warning **nhiều nhất một lần mỗi module**. Để điều tra:

1. Lưu stderr đúng cách và **đừng xóa warning do JNI/FFM**.
2. Đọc tên module được nêu trong warning; đó là hướng dẫn cấp `--enable-native-access` đúng đối tượng.
3. So với `jnativescan --print-native-access`, vendor documentation và dependency tree.
4. Chạy lại với `deny` ở staging, phủ những đường load/FFM thường chỉ chạy khi có traffic thật.
5. Sau khi có danh sách tối thiểu, kiểm tra một lần nữa rằng mô hình startup **không lén thêm `allow`** qua script/env variables.

## 9. Khi nào gặp lỗi khác `IllegalCallerException`?

| Hiện tượng | Ý nghĩa thường gặp | Việc cần làm |
| --- | --- | --- |
| `IllegalCallerException` khi `--illegal-native-access=deny` | Restricted call không được cấp quyền cho đúng module | Cấp native access cho **caller module** (FFM/load) hoặc **declaring module** của JNI native method |
| `UnsatisfiedLinkError: no codec in java.library.path` | Library không tìm thấy hoặc không nạp được | Kiểm tra packaging, OS/CPU, `java.library.path`, dependency native |
| `UnsatisfiedLinkError` khi gọi native method | JNI symbol không tìm thấy/ABI không khớp | Kiểm tra native build, tên hàm/signature, native library version |
| JVM crash / `hs_err_pid*.log` | Native code/FFM layout có thể đã gây lỗi nặng | Điều tra native stack, ABI, memory lifetime, driver/HSM; **không xem cấp quyền là sửa lỗi** |
| Warnings phát ở `System.loadLibrary` nhưng không ở từng method native | **Một warning mỗi module**, binding có thể đã không cần cảnh báo thêm | Đừng suy rằng JNI native methods không được gọi |
| Không thấy warning nhưng code vẫn chạy native | Đã cấp quyền, chạy `allow` hoặc warning đã phát trước đó | In `Module.isNativeAccessEnabled()`, xem startup flags, quay về `deny` |
| `--enable-native-access=ALL-UNNAMED` không cứu được named module | Quyền chỉ cấp cho unnamed modules | Xác định tên module thật, cấp quyền tường minh |
| `--enable-native-access=app.main` không cứu được JNI ở dependency | Native method được **khai báo** trong module khác | Cấp quyền cho module thư viện khai báo native method |
| `--add-opens` không sửa được lỗi | Đang dùng quyền reflection thay cho quyền native | Dùng `--enable-native-access` đúng module |
| `jnativescan` không báo gì nhưng runtime có warning | Path quét thiếu dependencies/behavior động hoặc release không khớp | Quét đầy đủ JAR/module paths, thêm runtime tests/JFR |
| Dùng `--illegal-native-access=allow` khiến lỗi permission biến mất | Mode này chỉ **bỏ kiểm tra chặn/cảnh báo**, không sửa policy | Xác định module và di trú sang `enable + deny` |
| Java 27 vẫn có warning thay vì lỗi mặc định | **Đúng:** mode mặc định vẫn là `warn` ở JDK 27 | Đặt `deny` trong kiểm thử; không chờ JDK tự đổi mặc định |

**Lưu ý về lỗi từ FFM:** Một restricted call đã được cấp quyền vẫn có thể ném `IllegalArgumentException`, `IllegalStateException`, `IndexOutOfBoundsException` hoặc exception khác do layout, arena scope và bounds. **Không** xử lý mọi lỗi FFM bằng cách thêm `--enable-native-access`.

## 10. Chọn chính sách cho từng loại ứng dụng

| Bối cảnh | Đề xuất hiện hành | Lý do |
| --- | --- | --- |
| App không sử dụng JNI/FFM restricted | `--illegal-native-access=deny` khi test | Phát hiện dependency mới tự ý thêm native access; không cấp quyền vô điều kiện |
| App class path bắt buộc có native JNI/FFM | `--enable-native-access=ALL-UNNAMED --illegal-native-access=deny` sau khi rà soát | Tương thích với unnamed modules nhưng phạm vi cấp quyền rộng |
| App đã module hóa; thư viện riêng dùng native | `--enable-native-access=vendor.codec --illegal-native-access=deny` | **Cấp tối thiểu** theo module, tránh cho cả class path |
| Legacy app chưa rõ module nào cần native | Bắt đầu từ `warn`, quét `jnativescan` và test đường chạy | Khám phá các phụ thuộc mà chưa làm gián đoạn dịch vụ |
| Dependency chưa tương thích và cần giữ chạy tạm | `allow` nếu bắt buộc, có đánh giá/rollback/timebox | Chỉ là **waiver tạm**, dễ che warnings và không bền vững |
| Custom runtime image từ `jlink` | Tích hợp options vào launcher/image và xác minh với `deny` | Cần kiểm soát JVM options trong artifact phát hành |
| Môi trường có yêu cầu compliance cao | Cấp tên module, kiểm soát native binary supply chain và `deny` | Quyền JVM là một lớp, chưa thay thế sandbox, signing, updates và audit |

### 10.1. Một roadmap di trú ít rủi ro

1. **Inventory** JDK vendor/release, native/JNI/FFM libraries và module/class path thực tế. Không chỉ nhìn source của main class.
2. **Quét `jnativescan`** trên tất cả JAR và modules. Phân loại các native methods và restricted FFM calls, xem library nào có thể loại bỏ.
3. **Chạy mode `warn`** trên integration/staging với traffic đại diện để lấy thông tin từ JVM; lưu stderr/JFR.
4. **Tạo danh sách modules cần quyền**: chính xác nơi gọi restricted operations hoặc khai báo JNI native methods. Tránh cấp cho main module một cách máy móc.
5. **Chuyển sang `--enable-native-access=<modules> --illegal-native-access=deny`** trong CI/staging; kiểm tra cả startup, request thường gặp, error flows, shutdown/restart.
6. **Kiểm tra đối với nhiều OS/CPU**: Linux/Windows/macOS, x64/ARM khi dự án hỗ trợ; bản native libraries có thể khác nhau.
7. **Canary và rollback** trên môi trường production với chính sách đã kiểm thử, theo dõi `IllegalCallerException`, `UnsatisfiedLinkError`, JVM crashes, latencies.
8. **Giữ deny trong release gates** để một dependency mới không đưa thao tác native vào hệ thống mà không được rà soát.

Không thay đổi chính sách giữa các môi trường mà không ghi nhận: CI dùng `deny` trong khi production tự bật `allow` có thể che lỗi thiếu quyền, khiến lần nâng JDK tiếp theo thất bại bất ngờ.

## 11. Tại sao thay đổi này vẫn đáng học trên JDK mới?

JDK 24 có nhiều thay đổi như Stream Gatherers, Class-File API, cải tiến virtual threads, AOT, ML-KEM/ML-DSA. Nhưng **native access control** thuộc mục tiêu **Integrity by Default** của Java: những hành động có khả năng phá vỡ ranh giới JVM phải được ứng dụng/nhà vận hành **chấp thuận rõ ràng**.

Một số quan sát xuyên phiên bản:

- **FFM đã là API chuẩn từ Java 22**, nhưng **một số thao tác cụ thể vẫn restricted**: API chuẩn **không đồng nghĩa không cần native access**.
- **JEP 472 JDK 24** thống nhất cách cảnh báo/kiểm soát JNI và FFM; các thao tác khác như việc sử dụng reflection, tạo virtual thread, xử lý records hay String không tự cần quyền native.
- **JDK 25/26/27** tiếp tục cấp quyền bằng `--enable-native-access` và default `warn`. Đừng coi warning là “đồ cổ” cần tắt vì đang dùng JDK mới.
- Một **JDK trong tương lai** sẽ chọn `deny` mặc định; vì **không có ngày GA chắc chắn trong tài liệu hiện nay**, hãy chủ động chạy `deny` thay vì ghi một mốc tưởng tượng.
- Việc chuẩn hóa `Native Access` **không tự cho phép JNI gọi vào địa chỉ tùy ý một cách an toàn**. Kiểm thử ABI, lifetime, concurrency và nguồn native binary vẫn là trách nhiệm của ứng dụng.

**Đặc biệt:** `--illegal-native-access` **khác** `--illegal-access` của các JDK cũ, và **khác** `--illegal-final-field-mutation` xuất hiện ở JDK mới. Chúng không thay nhau chỉ vì tên gần giống. Khi nâng cấp, đọc `java --help` và tài liệu đúng release.

## 12. Checklist quyết định trước khi phát hành

1. **Phiên bản đúng:** Java 24 JEP 472, default `warn`; JDK 25–27 vẫn `warn`. Future `deny` chưa có mốc GA chắc chắn.
2. **Nắm hai cờ:** `--enable-native-access` cấp quyền; `--illegal-native-access` chọn phản ứng **khi thiếu quyền**.
3. **Chọn mode:** `warn` để khám phá, `deny` để kiểm thử/siết policy, `allow` chỉ cho phép tương thích tạm.
4. **Nhận diện thao tác:** JNI `System.loadLibrary/Runtime.loadLibrary`, binding lần đầu `native`; FFM `downcallHandle`, `libraryLookup`, `reinterpret` và các restricted methods khác.
5. **Chọn đúng module:** FFM/caller `load` → module gọi restricted method; JNI binding → module **khai báo** native method.
6. **Classpath vs module path:** `ALL-UNNAMED` rộng; named modules cho phép least-privilege. Kiểm tra tên automatic modules nếu dùng JAR legacy.
7. **Không dùng cờ sai:** `--add-opens`, `--enable-preview`, `--illegal-access` không thay thế `enable-native-access`.
8. **Quét và quan sát:** `jnativescan`/`--print-native-access`, stderr warnings, JFR library events, integration tests trên đường code thực.
9. **Chạy `deny` trong CI:** cấp quyền đúng các modules và không âm thầm chặn/nuốt `IllegalCallerException`.
10. **Kiểm tra rủi ro native:** thư viện có nguồn rõ ràng, đúng ABI/platform, quản lý memory/threads, alert JVM crash, quản trị rollback.
11. **Pin startup options:** cùng module names/flags trong script, container, custom runtime image và production deployment.
12. **Đánh giá lại khi nâng JDK:** kiểm tra `java --help` và release notes trước khi thay đổi mode hoặc loại bỏ `allow`.

## 13. Tài liệu chính thức và nguồn theo phiên bản

1. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): thay đổi trong **Java 24**, giới hạn library loading/native method binding, modes `allow`/`warn`/`deny` và lộ trình kiểm soát native.
2. [Oracle Java 24 — `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): mô tả `--enable-native-access`, `--illegal-native-access`, default `warn` và kế hoạch `deny`.
3. [Oracle JDK 24 — Restricted Methods](https://docs.oracle.com/en/java/javase/24/core/restricted-methods.html): danh sách FFM restricted methods, các tùy chọn cấp quyền theo modules/class path, `ModuleLayer.Controller` và manifest.
4. [Oracle JDK 24 — Migration Guide: Restrictions on Native Access](https://docs.oracle.com/en/java/javase/24/migrate/migrating-jdk-8-later-jdk-releases.html): JNI `System/Runtime.load`, khai báo `native`, JFR và hướng di trú.
5. [Oracle JDK 24 — `MemorySegment.reinterpret` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/MemorySegment.html): một phương thức FFM restricted để tái hiện `warn`/`deny` an toàn có kiểm soát.
6. [Oracle JDK 24 — `jnativescan` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jnativescan.html): `--class-path`, `--module-path`, `--add-modules`, `--print-native-access` và `--release`.
7. [Oracle JDK 24 — `Module.isNativeAccessEnabled`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Module.html): cách kiểm tra quyền module trực tiếp.
8. [Oracle Java 27 — `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html), [Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): kiểm chứng **JDK 27 vẫn mặc định `warn`**, giữ mô hình cấp quyền riêng.
9. [Inside Java — Quality Outreach Heads-up: JDK 24 Prepares Restricted Native Access](https://inside.java/2024/12/09/quality-heads-up/): khuyến nghị thực tế **`--enable-native-access=<modules> --illegal-native-access=deny`** và tác dụng của `jnativescan`/JFR.
10. [Inside Java — The Peaceful and Bright Future of Integrity by Default](https://inside.java/2025/01/03/evolving-default-integrity/): bối cảnh nguyên tắc Integrity by Default và mục đích của cảnh báo native.
