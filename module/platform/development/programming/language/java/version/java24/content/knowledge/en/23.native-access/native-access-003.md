# Thống nhất cảnh báo JNI với restricted operation của FFM API từ Java 24

## 1. Mục tiêu và phạm vi kiến thức hiện hành

**Native access** là khả năng mã Java tương tác với mã hoặc dữ liệu **bên ngoài sự kiểm soát trực tiếp của Java runtime**. Hai cơ chế liên quan nhất:

- **JNI (Java Native Interface):** nạp thư viện native như `.dll`, `.so`, `.dylib` và liên kết phương thức Java được khai báo `native` tới hàm trong thư viện đó.
- **FFM API (Foreign Function & Memory API):** API chuẩn cho lời gọi hàm ngoại lai (*downcall*), callback (*upcall*) và truy cập foreign memory bằng các kiểu như `Linker`, `MemorySegment`, `Arena`, `SymbolLookup`.

Thư viện native có thể thực hiện thao tác ngoài các bảo đảm an toàn của Java, dẫn đến **memory corruption, lỗi ABI, crash JVM hoặc lỗ hổng bảo mật** nếu dùng sai. **JEP 472 — Prepare to Restrict the Use of JNI** trong **Java 24** đã **đồng nhất cơ chế cảnh báo và cấp quyền native** cho JNI với các thao tác FFM được đánh dấu *restricted*.

Đây là chủ đề **“Thống nhất cảnh báo JNI với restricted operation của FFM API”** trong chương **Quyền truy cập native**, thuộc học phần `JAVA_VERSION_JAVA24`. Sau bài học, bạn có thể:

1. Phân biệt **native access restriction** với kiểm soát Java reflection, preview feature hoặc quyền hệ điều hành.
2. Xác định thao tác JNI/FFM nào cần cấp quyền rõ ràng và module nào phải được cấp.
3. Giải thích đúng ba chế độ `--illegal-native-access=allow|warn|deny`.
4. Cấp quyền cho **named modules** theo nguyên tắc ít đặc quyền, hoặc dùng `ALL-UNNAMED` có kiểm soát đối với classpath.
5. Chạy ví dụ FFM không gọi hàm C thực tế để kiểm tra **cảnh báo / từ chối / cho phép**.
6. Phân biệt `IllegalCallerException` do thiếu quyền với `UnsatisfiedLinkError` do không tìm được thư viện JNI.
7. Dùng `jnativescan` và Java Flight Recorder (**JFR**) để kiểm kê; nâng cấp thư viện, pipeline và cấu hình trước khi tương lai chuyển sang **deny** mặc định.

### 1.1. Trạng thái kỹ thuật theo phiên bản

| JDK | Thay đổi đáng chú ý | Cách ứng dụng nên làm hiện nay |
| --- | --- | --- |
| **Java 22** | **JEP 454** chuẩn hóa FFM API; nhiều phép tạo native linker/đổi bounds là *restricted* | Tiếp tục dùng FFM **chuẩn**, không coi là preview API |
| **Java 24** | **JEP 472** mở rộng **cùng chính sách cảnh báo/quyền** sang JNI và thống nhất hành vi với FFM | Xác định module thực hiện native access, cấp bằng `--enable-native-access` |
| **Java 25–27** | Cơ chế JNI/FFM native access vẫn tồn tại; theo tài liệu JDK 27, **`warn` vẫn là mặc định** | Chuẩn bị trước bằng test `--illegal-native-access=deny` và cấp quyền theo module |
| **JDK tương lai** | Oracle/OpenJDK định hướng **`deny` trở thành mặc định**, thời điểm áp dụng phụ thuộc JDK thực tế | Không giả định `deny` đã là mặc định ở JDK 24–27; không dựa lâu dài vào warnings |

**JEP 472 không phải preview feature.** Không cần `--enable-preview` chỉ để áp dụng cơ chế native access này. Cũng không nên dạy cấu hình chỉ chạy được trên một bản Java đã cũ nếu đã có `--enable-native-access` và `--illegal-native-access` được hỗ trợ từ Java 24.

> **Giới hạn của “thống nhất”:** JVM kiểm soát **quyền thực hiện các thao tác native nguy hiểm**, **không chứng minh** rằng code C an toàn. Cấp quyền chỉ thể hiện quyết định tin cậy của ứng dụng; nó không kiểm tra đầy đủ ABI, bounds hay vòng đời memory trong thư viện native.

## 2. Tại sao phải kiểm soát native access?

### 2.1. JNI và FFM có rủi ro chung

Trong JNI, câu lệnh:

```java
// Ví dụ cấu trúc JNI; cần một thư viện native thật để chạy thành công.
System.loadLibrary("my_native_bridge");
```

có thể kích hoạt initializer của hệ điều hành, `JNI_OnLoad` hoặc mã native khác trước cả khi application gọi một native function. Phương thức Java được khai báo `native` khi được **gọi lần đầu** có thể cần được JVM **bind** tới hàm tương ứng. JVM không thể luôn kiểm chứng chữ ký native thực sự khớp phương thức Java.

Trong FFM, khi code tạo `Linker.downcallHandle(...)`, một `FunctionDescriptor` mô tả ABI của hàm. Nếu descriptor không khớp chữ ký thật, việc gọi handle đó có thể gây lỗi bộ nhớ hoặc crash. `SymbolLookup.libraryLookup(...)` có thể nạp native library và chạy native initialization. Các phép `MemorySegment.reinterpret(...)` có thể mở rộng cách nhìn lên vùng memory mà không thể kiểm chứng toàn bộ tính hợp lệ.

**Điểm chung:** những thao tác cấp quyền native là **ranh giới tin cậy**; Java không thể dựa vào bytecode verification hoặc module encapsulation để chứng minh an toàn khi đã bước qua ranh giới ấy.

### 2.2. Những thứ không đồng nghĩa với native access

| Khái niệm | Mục đích | Có thay cho `--enable-native-access` không? |
| --- | --- | --- |
| `--enable-preview` | Bật preview language/API trong đúng bản JDK | **Không** |
| `--add-opens` / `--add-exports` | Mở quyền reflection/exports theo JPMS | **Không** |
| `volatile`, `synchronized` | Kiểm soát visibility/happens-before/đồng bộ Java threads | **Không** |
| `--enable-native-access` | Cho module thực hiện native/restricted operations | **Đúng công cụ** |
| Quyền đọc tệp OS / container capability | Điều kiện hệ điều hành cho truy cập tài nguyên | **Khác lớp**; vẫn có thể phải đáp ứng đồng thời |
| `-XX:+IgnoreUnrecognizedVMOptions` | Bỏ qua một số cờ JVM không hiểu | **Không**, còn che mất cấu hình sai |

**Không phải mọi phương thức FFM đều restricted.** Ví dụ tạo `Arena.ofConfined()` hoặc truy cập `MemorySegment` hợp lệ trong phạm vi đã biết không tự đòi cùng quyền với việc **tạo downcall handle** hay **reinterpret memory không kiểm chứng**. Kiểm tra phương thức có đánh dấu `@Restricted` trong **Javadoc của JDK đang dùng**.

## 3. Những thao tác nào bị kiểm soát từ Java 24?

### 3.1. Phía JNI: hai điểm kiểm soát

| Thao tác | API/điểm xảy ra | Module cần có quyền |
| --- | --- | --- |
| **Nạp thư viện native** | `System.load(...)`, `System.loadLibrary(...)`, `Runtime.load(...)`, `Runtime.loadLibrary(...)` | **Module của code gọi lệnh load** |
| **Liên kết (binding) native method** | JVM bind khi phương thức được khai báo `native` **được gọi lần đầu** | **Module khai báo phương thức `native`**, có thể khác module của caller |

Phân biệt hai bước:

```text
Module A: com.acme.loader                   Module B: com.acme.bridge
  └─ gọi System.loadLibrary("demo")            └─ khai báo native calculate()
         │                                              │
         ▼                                              ▼
  [JNI library load]                             [JNI method binding]
   restricted theo A                             restricted theo B
         │                                              │
         └───────────── native library ─────────────────┘
```

Nếu A và B là **hai module khác nhau** thì cấp quyền chỉ cho A **chưa chắc đủ**; khi binding phương thức thuộc B, B cũng cần có native access nếu muốn chạy ở chế độ `deny`. Cần kiểm kê **cả nơi nạp thư viện và module khai báo `native`**.

**Không hiểu nhầm** rằng mọi lần gọi Java method bình thường phát warning. Trên JNI, sự kiện binding thường xảy ra **lần đầu một native method được gọi**, không phải cứ mỗi invocation lại bind; cảnh báo cũng **không xuất hiện một lần cho từng invocation**.

### 3.2. Phía FFM: các restricted operations tiêu biểu

| API | Vì sao bị restricted? |
| --- | --- |
| `Linker.downcallHandle(...)` | Tạo lời gọi native bằng descriptor có thể sai ABI |
| `Linker.upcallStub(...)` | Tạo function pointer từ Java callback để native gọi |
| `SymbolLookup.libraryLookup(...)` | Có thể load native library và thực thi initialization code |
| `MemorySegment.reinterpret(...)` | Có thể thay đổi giới hạn địa chỉ/lifetime vượt điều JVM chứng minh |
| `AddressLayout.withTargetLayout(...)` | Gắn layout cho con trỏ để dereference, nếu sai có thể gây access bất hợp lệ |
| `ModuleLayer.Controller.enableNativeAccess(...)` | Truyền quyền native access cho module động; bản thân việc truyền quyền cũng bị kiểm soát |

Các thao tác này dùng **chính sách quyền native theo module như JNI**. Cụ thể JDK 24 đã sửa điểm bất nhất trong các JDK trước: việc cấp `--enable-native-access` cho một module không còn **mặc nhiên** khiến các lời gọi FFM restricted trong **module khác** bị ném ngoại lệ khi chế độ mặc định là `warn`. Muốn mô phỏng chính sách chặt hơn, hãy chọn `--illegal-native-access=deny` một cách **tường minh**.

## 4. Hiểu chính xác `--illegal-native-access`

`--illegal-native-access` quyết định chuyện gì xảy ra khi **module chưa được cấp native access** cố dùng một thao tác bị restricted.

| Chế độ | Hành vi | Cách dùng phù hợp |
| --- | --- | --- |
| `allow` | Cho thao tác tiếp tục, **không cảnh báo** do native-access check | Chủ yếu để hiểu hành vi/tránh ồn tạm thời; **không** dùng như giải pháp production dài hạn |
| **`warn`** | Cho thao tác tiếp tục, **cảnh báo lần đầu đối với module**; thường tối đa một native-access warning/module | **Mặc định trong JDK 24–27**, thuận tiện phát hiện dependency |
| `deny` | Nếu module chưa có quyền, ném **`IllegalCallerException`** khi thao tác restricted xảy ra | **Khuyến nghị cho CI/staging** để chuẩn bị cho default tương lai |

Ví dụ launcher:

```bash
# Để JVM cảnh báo và vẫn tiếp tục những restricted operations không có quyền.
java --illegal-native-access=warn -jar app.jar

# Giả lập tương lai chặn native access chưa được cấp.
java --illegal-native-access=deny -jar app.jar

# Cấp quyền có chủ đích cho module (giả sử có module com.acme.bridge).
java --illegal-native-access=deny \
     --enable-native-access=com.acme.bridge \
     --module-path mods -m com.acme.bridge/com.acme.bridge.Main
```

Lưu ý `--illegal-native-access` **không phải cờ cho phép native access**: nó chỉ quy định **hậu quả khi chưa được phép**. Cách sửa bền vững là **cấp quyền đúng module**, không phải chọn `allow` để vô hiệu mọi cảnh báo.

### 4.1. Mặc định hiện hành và tương lai

Theo tài liệu Oracle JDK **27**, **`warn` vẫn là mặc định**, `deny` sẽ là mặc định trong **một phiên bản JDK tương lai chưa được xác định ở đây**. Không viết tài liệu dưới dạng “Java 27 đã tự chặn JNI/FFM” nếu chưa xác minh đúng bản build. Trong quá trình nâng cấp, chủ động chạy thử `deny` để không bị bất ngờ khi chính sách thay đổi.

### 4.2. Khi nào warning được ghi?

Với một module chưa có quyền:

- JNI `System.loadLibrary`: cảnh báo có thể xuất hiện **khi lần đầu code thực hiện restricted library load**.
- JNI `native method`: cảnh báo xuất hiện **khi binding lần đầu** một native method được khai báo bởi module đó; không phải lúc Java class vừa được nạp mà chưa gọi method.
- FFM: cảnh báo có thể xuất hiện **khi thực hiện lần đầu một restricted API call**.
- **Cảnh báo tối đa một lần cho mỗi module theo cơ chế `warn`**; nếu module đã có cảnh báo, các thao tác khác trong cùng module có thể không có thêm warning.
- Warning được ghi vào **standard error**; một ứng dụng có thể vẫn chạy thành công nhưng **không tuân thủ cấu hình quyền**.

Vì thế: **không thấy warning không chứng minh không dùng JNI hoặc FFM**. Một đoạn code hiếm khi chạy, một native library chưa được nạp hoặc một nhánh lỗi chưa được test có thể chưa kích hoạt restricted operation.

## 5. Cấp quyền native theo module: ưu tiên ít đặc quyền

### 5.1. Named module trên module path

Giả sử module thực hiện native access tên `com.acme.bridge`:

```bash
java --enable-native-access=com.acme.bridge \
     --module-path mods -m com.acme.bridge/com.acme.bridge.Main
```

Có thể cấp nhiều module theo danh sách, ví dụ `--enable-native-access=com.acme.loader,com.acme.bridge` nếu hai module thực sự cần quyền. **Không tự thêm module không dùng native** chỉ vì chúng phụ thuộc transitively vào `com.acme.bridge`.

Một named module có thể có cấu trúc:

```text
src/
└── com.acme.bridge/
    ├── module-info.java
    └── com/acme/bridge/Main.java
```

`module-info.java`:

```java
module com.acme.bridge {
    // java.base được yêu cầu ngầm định.
}
```

`src/com.acme.bridge/com/acme/bridge/Main.java`:

```java
package com.acme.bridge;

import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.ValueLayout;

public final class Main {
    public static void main(String[] args) {
        Module module = Main.class.getModule();
        System.out.println("module=" + module.getName());
        System.out.println("native access=" + module.isNativeAccessEnabled());

        // Chỉ TẠO downcall handle, KHÔNG gọi địa chỉ native nào.
        var handle = Linker.nativeLinker().downcallHandle(
            FunctionDescriptor.of(ValueLayout.JAVA_LONG, ValueLayout.ADDRESS)
        );
        System.out.println("handle type=" + handle.type());
    }
}
```

Để biên dịch và chạy (JDK 24+):

```bash
javac --module-source-path src -d mods -m com.acme.bridge

# Sẽ bị chặn khi gọi restricted downcallHandle, vì chưa cấp quyền:
java --illegal-native-access=deny --module-path mods \
     -m com.acme.bridge/com.acme.bridge.Main

# Được cấp quyền chính xác cho module:
java --illegal-native-access=deny \
     --enable-native-access=com.acme.bridge \
     --module-path mods -m com.acme.bridge/com.acme.bridge.Main
```

Ở trường hợp thứ nhất, mong đợi `IllegalCallerException`; trường hợp thứ hai sẽ in `native access=true` và thông tin handle. Ví dụ **không thực sự gọi hàm C**, không phải benchmark JNI/FFM.

### 5.2. Classpath: `ALL-UNNAMED`

Classpath classes thường nằm trong **unnamed module**. Khi chưa chuyển một thư viện JNI/FFM sang named module, có thể dùng:

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -cp "app.jar:lib/*" com.acme.Main
```

Đây là cú pháp classpath **Linux/macOS**; trên **Windows** dùng dấu `;`, ví dụ `-cp "app.jar;lib/*"`. Lệnh không giả định application/class `com.acme.Main` đang có sẵn.

**Giới hạn:** `ALL-UNNAMED` cấp native access cho **mọi code thuộc các unnamed modules**, không chỉ JAR JNI cụ thể. Vì vậy:

1. Dùng như bước chuyển tiếp khi chưa thể modularize toàn bộ ứng dụng.
2. Nếu có thể, chuyển thư viện native adapter sang **module path** và chỉ cấp `--enable-native-access=tên.module`.
3. Một JAR chưa có `module-info.class` đặt trên module path có thể là **automatic module**; cần xác minh **tên module thực tế** bằng `jar --describe-module --file library.jar` hoặc kết quả `jnativescan` trước khi cấp quyền.
4. **Không mở ALL-UNNAMED theo mặc định cho mọi dịch vụ** nếu chỉ một dependency cần FFM/JNI.

### 5.3. Cấu hình runtime trong CI/container

Có thể đặt các tùy chọn JVM trong **`JDK_JAVA_OPTIONS`** (hoặc startup script), ví dụ:

```bash
# Ví dụ Linux/macOS. Thay tên module theo kết quả kiểm kê.
export JDK_JAVA_OPTIONS="--enable-native-access=com.acme.bridge --illegal-native-access=deny"
java --module-path mods -m com.acme.bridge/com.acme.bridge.Main
```

Với Java executable JAR có thể dùng manifest `Enable-Native-Access: ALL-UNNAMED`, nhưng đây là **phạm vi rộng cho classpath**; đánh giá bảo mật trước khi dùng. Nếu tạo custom runtime bằng `jlink`, tùy chọn plugin `--add-options` có thể đưa các JVM options vào image; cần tài liệu của **đúng bản JDK** và kiểm thử launcher thực tế.

Nếu module được tạo trong **dynamic module layer**, `ModuleLayer.Controller.enableNativeAccess(...)` có thể cấp quyền theo điều kiện của API, **nhưng chính phương thức cấp quyền cũng restricted**. Đây không phải cách vượt quyền tùy tiện và không thay thế cấu hình tin cậy tại startup.

## 6. Ví dụ FFM độc lập: quan sát warn, deny và grant

Ví dụ này **không nạp thư viện C bên ngoài, không gọi native function**, nên phù hợp để học về **quyền tạo downcall handle** mà không cần compiler C hoặc OS-specific library.

Tạo file **`FfmNativeAccessProbe.java`**:

```java
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;

public class FfmNativeAccessProbe {
    public static void main(String[] args) {
        Module module = FfmNativeAccessProbe.class.getModule();
        System.out.println("module=" + module.getName()); // null: unnamed
        System.out.println("nativeAccessEnabled="
            + module.isNativeAccessEnabled());

        try {
            // Tạo handle cho một dạng chữ ký minh họa; không invoke().
            // Việc TẠO downcall handle là thao tác restricted.
            MethodHandle handle = Linker.nativeLinker().downcallHandle(
                FunctionDescriptor.of(
                    ValueLayout.JAVA_LONG, ValueLayout.ADDRESS
                )
            );
            System.out.println("DOWNCALL_HANDLE_READY " + handle.type());
        } catch (IllegalCallerException denied) {
            System.out.println("DENIED " + denied.getClass().getSimpleName());
        }
    }
}
```

Biên dịch và chạy bằng **JDK 24 trở lên**:

```bash
javac FfmNativeAccessProbe.java

# 1) Không cấp native permission: mặc định cảnh báo và cho qua.
java --illegal-native-access=warn FfmNativeAccessProbe

# 2) Chặn mọi restricted native operation chưa được cấp quyền.
java --illegal-native-access=deny FfmNativeAccessProbe

# 3) Chạy strict mode, nhưng cấp quyền cho unnamed module của ví dụ.
java --illegal-native-access=deny \
     --enable-native-access=ALL-UNNAMED \
     FfmNativeAccessProbe
```

| Lần chạy | `isNativeAccessEnabled()` | Kết quả cần quan sát |
| --- | --- | --- |
| `warn`, không grant | `false` | Warning native-access (stderr); vẫn in `DOWNCALL_HANDLE_READY` |
| `deny`, không grant | `false` | Bắt `IllegalCallerException` và in `DENIED ...` |
| `deny + ALL-UNNAMED` | `true` | Không bị chặn, in `DOWNCALL_HANDLE_READY` |

**Không dựa vào nguyên văn warning** để viết test cho mọi vendor/JDK: message, lớp nhận diện caller và đường dẫn file có thể khác. Hãy kiểm tra *loại kết quả* và *chế độ quyền*, không cố đoán memory address hay bytecode của native linker.

### 6.1. Vì sao `Linker.nativeLinker()` không phải bước cần demo quyền?

Phép lấy đối tượng linker **không phải trọng tâm hạn chế**; thao tác `downcallHandle(...)` là bước **tạo liên kết nguy hiểm**. Nếu một chương trình chỉ gọi `Linker.nativeLinker()` nhưng không gọi các restricted operations, **chưa chắc phát sinh cảnh báo**. Việc giữ ví dụ tập trung ở `downcallHandle(...)` giúp test chính xác thay đổi của JEP 472.

### 6.2. Kiểm chứng quan sát trên OpenJDK 25.0.1

Khi chạy phương thức tương đương trong JShell với JVM tùy chọn:

```text
--illegal-native-access=deny
  → EXPECTED_DENY=IllegalCallerException

--illegal-native-access=deny --enable-native-access=ALL-UNNAMED
  → HANDLE_OK=true
```

Đây là **quan sát của môi trường thử nghiệm JDK 25.0.1**, không thay thế smoke test trên đúng bản JDK/CPU/OS deployment. JShell có cách khởi động engine riêng nên **ưu tiên chạy standalone class** để đánh giá thông điệp cảnh báo thực tế.

## 7. Ví dụ JNI an toàn để học cách phân biệt lỗi

Đối với JNI, có thể khảo sát `System.loadLibrary` mà **không phải triển khai mã C**: cố tình yêu cầu một tên thư viện **không tồn tại**. Mục đích là xem thứ tự kiểm tra quyền, **không phải tạo một ứng dụng JNI thành công**.

Tạo **`JniLoadProbe.java`**:

```java
public class JniLoadProbe {
    public static void main(String[] args) {
        Module module = JniLoadProbe.class.getModule();
        System.out.println("nativeAccessEnabled="
            + module.isNativeAccessEnabled());

        try {
            // Tên cố tình không tồn tại: KHÔNG cần tải native library thật.
            System.loadLibrary("__learning_demo_missing_native_2026__");
            System.out.println("UNEXPECTED_LIBRARY_FOUND");
        } catch (IllegalCallerException denied) {
            System.out.println("DENIED_BY_JVM: "
                + denied.getClass().getSimpleName());
        } catch (UnsatisfiedLinkError notFound) {
            System.out.println("LIBRARY_NOT_FOUND: "
                + notFound.getClass().getSimpleName());
        }
    }
}
```

Chạy:

```bash
javac JniLoadProbe.java

# Không grant; có thể có JNI warning rồi lỗi thư viện không tồn tại.
java --illegal-native-access=warn JniLoadProbe

# Strict mode chưa grant: bị chặn trước khi nạp thư viện.
java --illegal-native-access=deny JniLoadProbe

# Strict mode có grant: quyền đã đúng, nhưng thư viện VẪN không tồn tại.
java --illegal-native-access=deny \
     --enable-native-access=ALL-UNNAMED JniLoadProbe
```

| Trường hợp | Kết quả khái niệm |
| --- | --- |
| `warn` và chưa được cấp quyền | Cảnh báo thiếu quyền (stderr), tiếp đó `UnsatisfiedLinkError` vì thư viện không có |
| `deny` và chưa được cấp quyền | **`IllegalCallerException`**: quyền native bị từ chối |
| `deny` và đã cấp quyền | Không còn lỗi quyền; vẫn **`UnsatisfiedLinkError`** vì không tìm thấy thư viện |

**Hai lỗi hoàn toàn khác nhau:** `IllegalCallerException` là lỗi **chính sách native access**. `UnsatisfiedLinkError` có thể do **tên, đường dẫn, kiến trúc, dependency native hoặc JNI binding** sai, dù module đã có quyền. Chỉ thêm `--enable-native-access` không tự tạo thư viện `.dll`/`.so` hay sửa ABI.

### 7.1. Phương thức `native` là một điểm kiểm soát khác

Ví dụ phác thảo:

```java
package com.acme.bridge;

public final class NativeMath {
    private NativeMath() {}

    // Chỉ khai báo. Cần thư viện native cung cấp implementation phù hợp.
    public static native int calculate(int x);
}
```

Khi chương trình gọi `NativeMath.calculate(...)`, lần binding đầu tiên là một **restricted operation**. Cần native access cho **module chứa `NativeMath`**, dù phương thức được gọi từ module khác. `jnativescan` có thể phát hiện khai báo `native` ở mức bytecode; Java runtime warning chỉ xuất hiện khi **hoạt động binding thực sự xảy ra** trong một luồng chạy.

**Không gọi `NativeMath.calculate(...)` khi chưa có thư viện JNI**; điều đó sẽ gây lỗi liên kết và không giúp chứng minh được native function hoạt động.

## 8. Kiểm kê dependency bằng `jnativescan`

**`jnativescan` là công cụ JDK cho phân tích tĩnh**: duyệt các JAR/module theo classpath và module path để tìm:

- Lời gọi **restricted methods**, ví dụ JNI `System.loadLibrary` và FFM `Linker.downcallHandle`.
- Các phương thức Java khai báo `native`.
- **Tên module** cần native access để hỗ trợ sinh cấu hình launcher có nguyên tắc.

### 8.1. Cú pháp classpath

Ví dụ có JAR `app.jar`:

```bash
jnativescan --class-path app.jar
jnativescan --class-path app.jar --print-native-access
```

`--print-native-access` in danh sách tên module hoặc `ALL-UNNAMED` khi các hành vi cần quyền nằm trong classpath. **Không giả định kết quả luôn có dữ liệu**: nếu không tìm thấy static reference hoặc native declarations, output có thể trống.

### 8.2. Cú pháp module path

```bash
# Giả định thư mục libs chứa modular JAR đã chuẩn bị.
jnativescan --module-path libs --add-modules com.acme.bridge

jnativescan --module-path libs \
    --add-modules com.acme.bridge \
    --print-native-access
```

Khi muốn phân tích theo bản Java mục tiêu:

```bash
jnativescan --class-path app.jar --release 27
```

**Điều kiện:** phiên bản `--release` phải được công cụ `jnativescan` của **JDK đang dùng** hỗ trợ; **không yêu cầu `--release 27` trên JDK 24/25** nếu công cụ đó không hiểu release mới hơn. Dùng JDK cùng phiên bản đích để phân tích là lựa chọn ít rủi ro hơn.

### 8.3. Giới hạn của static scan

`jnativescan` là **đầu mối tốt nhưng không đủ để chứng minh an toàn hoàn toàn**:

- Java code được sinh động, reflection, JNI code phía C/C++, JVMTI agent hoặc native access phát sinh có điều kiện có thể không có đường tham chiếu rõ ở bytecode scan.
- Một JAR trên module path có thể phụ thuộc vào provider/native adapter được nạp động ở runtime; bản scan chỉ chính xác theo classpath/module path và roots được cung cấp.
- Phải scan **cả thư viện bên thứ ba**, không chỉ `app.jar` do team trực tiếp viết.
- JDK upgrade có thể bổ sung phương thức đánh dấu restricted hoặc đổi chức năng scanner; scan lại sau khi đổi phiên bản JDK.

Vì vậy kết hợp **`jnativescan` + runtime smoke tests `deny` + JFR** chứ không lấy “scanner không thấy gì” làm bằng chứng rằng ứng dụng không có JNI.

## 9. Quan sát native library bằng JFR

JFR có các sự kiện:

- `jdk.NativeLibraryLoad`: theo dõi việc nạp native libraries.
- `jdk.NativeLibraryUnload`: theo dõi việc giải phóng/unload các thư viện tương ứng khi có.

Ví dụ bật recording khi chạy ứng dụng:

```bash
java --enable-native-access=com.acme.bridge \
     -XX:StartFlightRecording=filename=native-access.jfr,settings=profile,dumponexit=true \
     --module-path mods -m com.acme.bridge/com.acme.bridge.Main
```

Hoặc dùng tiện ích `jfr` đi kèm JDK để xem sự kiện:

```bash
jfr print --events jdk.NativeLibraryLoad,jdk.NativeLibraryUnload native-access.jfr
```

**Phân biệt rõ:** JFR event cho thấy **native library load/unload**, **không tương đương danh sách mọi lần gọi phương thức JNI hoặc mọi `FFM.downcallHandle`**. Một thư viện có thể đã được nạp trước khi recording bắt đầu; một native method có thể liên kết sau mà không tạo lần library load mới. Test vẫn cần các use cases quan trọng trong ứng dụng.

JFR là công cụ hỗ trợ điều tra, không thay thế việc cấp quyền có chủ đích. **Không tự động cấp `ALL-UNNAMED` cho mọi module xuất hiện trong một JFR file**.

## 10. Quy trình nâng cấp hệ thống Java 21/22/23 lên Java 24+

### Bước 1 — Xác định ai dùng native access

Kiểm tra các thành phần có JNI/FFM: database driver có native layer, thư viện nén, GPU, multimedia, binding C/C++, cryptography provider/HSM, performance profiler, framework có JNI optimized path. Không dựa vào tên thư viện: kiểm tra đúng **phiên bản artifact** đang triển khai.

Kiểm kê lần lượt:

1. `System.loadLibrary`, `System.load`, `Runtime.loadLibrary`, `Runtime.load`.
2. Các declaration `native`, kể cả trong dependency.
3. Các restricted methods FFM trong `java.lang.foreign`.
4. Native binaries nạp động theo cấu hình hoặc theo hệ điều hành.
5. Khả năng nạp thư viện thông qua JNI Invocation API hoặc native process nhúng JVM (nếu ứng dụng thuộc mô hình này).

### Bước 2 — Chạy cảnh báo trên đúng JDK đích

Trong test/staging:

```bash
java --illegal-native-access=warn -jar app.jar
```

Chạy các đường sử dụng quan trọng (startup, requests, scheduled tasks, crypto providers, image processing, JDBC/TLS nếu có). Ghi nhận module xuất hiện trong warning; nếu log nêu cả method và module, **ưu tiên module** làm đơn vị quyền.

**Không chỉ chạy `java -version`** để kết luận: lệnh đó không kích hoạt các nhánh native của ứng dụng.

### Bước 3 — Static scan và đối chiếu theo module

```bash
jnativescan --class-path app.jar --print-native-access
```

Với ứng dụng JPMS, sử dụng `--module-path` và `--add-modules` thay vì `--class-path`. Khi các thư viện nằm trong classpath, kết quả `ALL-UNNAMED` chỉ thể hiện **phạm vi cần quyền hiện tại**; có thể di chuyển native adapter sang module path để thu hẹp quyền.

### Bước 4 — Cấp quyền tối thiểu và bật `deny`

Ví dụ nếu ứng dụng sử dụng hai named modules:

```bash
java --enable-native-access=com.acme.loader,com.acme.bridge \
     --illegal-native-access=deny \
     --module-path mods -m com.acme.app/com.acme.app.Main
```

Tên module chỉ là **ví dụ**: phải thay bằng tên thu được từ dependency graph/`jnativescan`. Nếu đường JNI binding nằm trong `com.acme.bridge`, grant chỉ cho `com.acme.app` thường **không đủ**. Quyền phải cấp cho **module thực hiện restricted operation**.

### Bước 5 — Kiểm thử chất lượng và an toàn

- JVM khởi động không có `IllegalCallerException` ngoài kỳ vọng.
- Không phát sinh `UnsatisfiedLinkError` do sai kiến trúc/tên/path native library.
- Native functions trả kết quả đúng, không crash, không memory corruption khi có lỗi input.
- Tests có các nhánh load động, lazy initialization, optional plugins và các native methods hiếm được gọi.
- Kiểm tra OS/architecture `Windows .dll / Linux .so / macOS .dylib` riêng biệt.
- Với FFM: kiểm tra descriptor ABI, allocator scope/arena lifetime, thread confinement và xử lý native errors.
- Với JNI: kiểm tra `JNI_OnLoad`, signature binding, ownership/lifetime của native buffers và thread attachment nếu code native chủ động gọi JVM.
- Tập trung regressions khi thay JDK, provider hoặc dependency native; không coi việc thêm flag là đã loại hết rủi ro.

### Bước 6 — Ràng buộc trong deployment

Ghi native access grants trong tài liệu ứng dụng và pipeline; chỉ thêm grant sau code review. Bỏ cờ `--illegal-native-access=allow` nếu trước đó dùng để tạm tránh warnings. Tái chạy `deny` sau mỗi lần nâng major JDK/native dependency.

## 11. Bảng chẩn đoán thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Warning khi `System.loadLibrary` | Module gọi load chưa bật native access | Cấp đúng module qua `--enable-native-access` |
| Warning khi gọi lần đầu phương thức `native` | **Module khai báo `native`** chưa có quyền | Cấp cho module khai báo method; không chỉ caller bên ngoài |
| Warning FFM `Linker.downcallHandle` | Module gọi restricted FFM method chưa có quyền | Cấp đúng module thay vì bật `allow` toàn cục |
| `IllegalCallerException` trong `deny` | Vi phạm chính sách native access | Xác định module; cấp quyền có chủ đích, hoặc loại bỏ native path |
| `UnsatisfiedLinkError` dù đã grant | Thiếu native lib, sai `java.library.path`/ABI/kiến trúc, hoặc JNI symbol không khớp | Sửa binary/packaging/linkage; **không** tiếp tục thêm grants vô lý |
| `ALL-UNNAMED` không giải quyết module X | X là **named module** trên module path | Cấp `--enable-native-access=X` |
| `--enable-native-access=X` vẫn thiếu quyền | Cấp sai module, module chưa resolve hoặc có module khác thực hiện binding | Dùng `jnativescan`, xem warning và dependency graph |
| Chỉ có một warning nhưng app dùng nhiều native calls | Warning giới hạn theo module và chỉ kích hoạt khi thao tác xảy ra | Dùng `deny`, static scan, JFR và test đường xử lý |
| `jnativescan` không có kết quả nhưng app thực sự load native | Dynamic path, phản xạ, JVMTI/agent, thiếu JAR hoặc roots | Cập nhật scan scope và kiểm thử runtime |
| JNI đã grant mà native call crash JVM | Memory bug/ABI mismatch trong native library | Debug native library; grant không chứng minh safe |
| Có cảnh báo `sun.misc.Unsafe`, không phải JNI/FFM | Nhóm cảnh báo khác (JEP 498) | Di trú sang VarHandle/FFM phù hợp; không coi native-access flags là lời giải tổng quát |

**Cần nhớ:** `--enable-native-access` và `--illegal-native-access` không giải quyết việc mở package JPMS bằng reflection. Nếu gặp `InaccessibleObjectException` do `--add-opens` hoặc exception liên quan quyền OS, hãy xử lý **đúng loại lỗi** thay vì áp dụng một bộ flags chung cho mọi sự cố.

## 12. Câu hỏi luyện tập và đáp án gợi ý

### Bài 1 — Hai module JNI

Module `com.acme.loader` gọi `System.loadLibrary`. Module `com.acme.bridge` khai báo `native int calculate()` và gọi lần đầu khi thực hiện giao dịch. Trong `deny`, cần quyền cho module nào?

**Gợi ý:** **cả hai** nếu hai restricted operations thực sự xảy ra trong hai module khác nhau. Cấp quyền không tự lan theo dependency chain.

### Bài 2 — Vì sao `warn` không đủ?

Một module đã in warning lúc startup; sau đó gọi thêm 100 phương thức native. Vì sao không thể đếm 100 warning để đánh giá lượng native calls?

**Gợi ý:** warning thường **tối đa một trên mỗi module**, không phải một trên mỗi call.

### Bài 3 — Kiểm tra FFM

Chạy `FfmNativeAccessProbe` với `warn`, `deny`, rồi `deny + ALL-UNNAMED`. Dự đoán `isNativeAccessEnabled()` và exception cho mỗi trường hợp.

**Gợi ý:** false/cho phép + warning; false/`IllegalCallerException`; true/cho phép.

### Bài 4 — Hai loại lỗi JNI

Trong `JniLoadProbe`, vì sao sau khi thêm quyền native lại nhận `UnsatisfiedLinkError`?

**Gợi ý:** quyền cho phép **thử load**; nó không bảo đảm thư viện tồn tại, có đúng kiến trúc hoặc ký hiệu JNI khớp.

### Bài 5 — Cấp quyền ít nhất

Ứng dụng có 50 JAR trên classpath, nhưng chỉ `native-bridge.jar` cần FFM. So sánh `ALL-UNNAMED` với việc chuyển bridge sang module path, đặt tên automatic module và cấp riêng module ấy.

**Gợi ý:** `ALL-UNNAMED` rộng hơn; module path cho phép grant cụ thể nếu đã kiểm tra dependency/module names.

### Bài 6 — Lỗi chưa được phát hiện

`jnativescan --print-native-access` in trống, nhưng một plugin được tải sau 5 phút lại gọi `System.loadLibrary`. Có mâu thuẫn không?

**Gợi ý:** static scan có thể không bao phủ plugin/dynamic path. Cần bổ sung artifact đó vào scan và chạy kiểm thử `deny` thật sự kích hoạt plugin.

### Bài 7 — Đúng phiên bản

Khẳng định “từ Java 24, mọi JNI call bị chặn mặc định” có đúng không? JDK 27 đã chuyển sang `deny` mặc định chưa?

**Gợi ý:** **không**; từ Java 24 warnings được đồng nhất với FFM và `warn` còn là mặc định theo tài liệu JDK 27. `deny` được công bố cho một bản tương lai.

### Bài 8 — Đề xuất quy trình CI

Thiết kế checklist cho dịch vụ Java 25 chạy trên Linux và Windows, có JNI load tại startup và FFM downcall ở tính năng hiếm dùng. Nêu:

- Công cụ static scan và runtime flags.
- Cách cấp quyền từng module.
- Hai kịch bản test phải kích hoạt.
- Cách phân biệt lỗi permission, library load, ABI và memory safety.
- Khi nào cần rà soát lại grants.

## 13. Checklist vận hành ngắn gọn

```text
[ ] Dùng một JDK còn được hỗ trợ, xác minh java --version/vendor
[ ] Kiểm kê JNI System/Runtime.load( Library), native declarations, FFM @Restricted
[ ] Chạy jnativescan trên đúng JAR/module path và --release phù hợp
[ ] Chạy ứng dụng với --illegal-native-access=warn và workload thực tế
[ ] Phân biệt module thực hiện library load và module khai báo JNI native method
[ ] Cấp --enable-native-access theo tên module; tránh ALL-UNNAMED nếu có thể
[ ] Chạy lại --illegal-native-access=deny trong CI/staging
[ ] Kiểm thử FFM binding/ABI và JNI native library path/architecture
[ ] Phân biệt IllegalCallerException với UnsatisfiedLinkError
[ ] Bật JFR phù hợp để quan sát NativeLibraryLoad/Unload khi cần
[ ] Ghi nhận grants như quyết định tin cậy, rà soát với dependency upgrade
[ ] Không phụ thuộc lâu dài vào --illegal-native-access=allow/warn
```

## 14. Nguồn chính thức và đối chiếu JDK mới

- [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): thiết kế kiểm soát JNI/FFM từ Java 24, warning theo module, `--enable-native-access` và `--illegal-native-access`.
- [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM API được chuẩn hóa trong Java 22; các thao tác native nguy hiểm vẫn là `@Restricted`.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): xác nhận JEP 472 áp dụng từ Java 24.
- [Oracle JDK 24 — Restrictions on and Warnings from Accessing Native Code](https://docs.oracle.com/en/java/javase/24/migrate/migrating-jdk-8-later-jdk-releases.html): giải thích JNI load/binding, cơ chế cấp native access và lộ trình migration.
- [Oracle JDK 27 — Migration Guide: Native Access](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): trạng thái hiện hành đến JDK 27, `warn` còn mặc định, `deny` sẽ thành mặc định tương lai.
- [Oracle JDK 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): danh sách chính xác các FFM methods bị restricted.
- [Oracle JDK 27 — `java` Launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): cú pháp `--enable-native-access` và `--illegal-native-access`.
- [Oracle JDK 24 — `jnativescan`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jnativescan.html): cú pháp scan theo classpath/module path, target release, `--print-native-access`.
- [Oracle JDK 27 — Java Native Interface Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/intro.html): các giới hạn integrity khi dùng JNI.
- [Oracle JDK 27 — `Linker`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html): downcall/upcall, ABI và cách mô tả function descriptor.

**Tổng kết:** Java 24 **JEP 472** không loại bỏ JNI hoặc FFM. Nó đưa **JNI loading/binding** vào cùng chính sách **native-access permission** và **cảnh báo** vốn dành cho restricted FFM operations. **`--enable-native-access` cấp quyền theo module**, `--illegal-native-access` quyết định cho qua/cảnh báo/chặn nếu chưa có quyền. Trên **JDK 24–27**, `warn` vẫn mặc định, nhưng nên **test `deny` ngay từ bây giờ**, xác định đúng module qua **`jnativescan` và runtime logs**, cấp ít đặc quyền và kiểm thử native library/ABI riêng để chuẩn bị cho JDK tương lai.
