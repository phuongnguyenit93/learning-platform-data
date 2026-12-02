# Enable-Native-Access trong manifest và giới hạn áp dụng khi chạy JAR

> **Cập nhật 29/11/2026.** Từ **JDK 24**, [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) thống nhất chính sách *native access* giữa JNI và các thao tác bị hạn chế (*restricted methods*) của Foreign Function & Memory API (FFM). Trong **JDK 25 LTS và JDK 27**, Java launcher vẫn hỗ trợ **`Enable-Native-Access: ALL-UNNAMED`** ở **main section** của manifest một **executable JAR**, nhưng **chỉ khi JAR được chạy bằng `java -jar`**. Đây không phải API preview, không yêu cầu `--enable-preview`. Mặc định hiện hành đối với native access chưa cấp phép là **`warn`**, trong khi một bản JDK tương lai dự kiến mặc định **`deny`**; hãy kiểm thử `--illegal-native-access=deny` ngay từ bây giờ. Không dùng cơ chế bật cảnh báo cũ hoặc cách lách hạn chế làm hướng dẫn chính.

## 1. Đề bài: vì sao một JAR chạy có cảnh báo native access?

Một thư viện Java có thể cần tương tác mã C/C++ hoặc vùng nhớ ngoài JVM qua:

- **JNI** (*Java Native Interface*): nạp thư viện bằng `System.loadLibrary`, `System.load`, các API tương ứng trong `Runtime` hoặc liên kết những phương thức khai báo `native`.
- **FFM API** chính thức từ Java 22 ([JEP 454](https://openjdk.org/jeps/454)): tạo downcall/upcall, nạp thư viện native bằng `SymbolLookup.libraryLookup`, hoặc dùng một số thao tác `MemorySegment` bị đánh dấu restricted.
- **Thư viện phụ thuộc gián tiếp**: database driver, framework multimedia, machine learning, compression, cryptography provider hay thiết bị phần cứng có thể gọi JNI/FFM bên dưới dù ứng dụng không tự viết `native`.

Vì JVM **không thể bảo đảm tính an toàn** của mọi native ABI, pointer, memory layout và hàm từ thư viện ngoài, ứng dụng phải **cấp quyền có chủ đích** cho phần mã thực sự cần native access. Thiếu cấp phép, HotSpot hiện có thể **cảnh báo**; với `--illegal-native-access=deny`, JVM **từ chối thao tác** và ném `IllegalCallerException`.

Trường hợp phổ biến: nhà phát triển đóng gói ứng dụng thành một file `app.jar` chạy bằng `java -jar app.jar`, muốn người vận hành **không phải thêm** `--enable-native-access=ALL-UNNAMED` vào từng lệnh. Thuộc tính manifest có thể làm điều đó, **nhưng phạm vi áp dụng khác hẳn** việc khai báo tùy ý tên module.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Hiểu ý nghĩa của `Enable-Native-Access: ALL-UNNAMED` trong **`META-INF/MANIFEST.MF`**.
2. Đóng gói một **executable JAR** với thuộc tính đó và kiểm tra quyền bằng `Module.isNativeAccessEnabled()`.
3. Phân biệt kết quả khi chạy **`java -jar`**, **`java -cp`** và **`java --module-path ... --module ...`**.
4. Biết giới hạn **chỉ được dùng `ALL-UNNAMED`** trong manifest; named modules phải được cấp quyền bằng cơ chế khác.
5. Kiểm tra **`--illegal-native-access=warn/deny`** để chuẩn bị cho chính sách integrity-by-default tương lai.
6. Hiểu phạm vi rủi ro khi cấp quyền cho **tất cả classpath**, cách đóng gói, vận hành, kiểm thử và khi nào nên chuyển sang **named modules**.

## 2. Ba khái niệm cần phân biệt

### 2.1. Native access là quyền gì?

**Native access** là khả năng thực hiện các thao tác mà JVM không chứng minh được là an toàn, chẳng hạn:

- Nạp/liên kết JNI library, gắn mã Java vào implementation có `native`.
- Gọi một **restricted FFM method** như `MemorySegment.reinterpret(long)`, `Linker.downcallHandle(...)`, `Linker.upcallStub(...)` hoặc `SymbolLookup.libraryLookup(...)`.
- Cho phép caller module thao tác ở ranh giới native theo chính sách của JVM.

**Không phải mọi lệnh đụng đến dữ liệu off-heap đều bị restricted.** Ví dụ `Arena.ofConfined()` và cấp phát segment theo layout có kiểm tra không tự động đòi native-access permission. Ngược lại, `Linker.nativeLinker()` **đơn lẻ không phải restricted method** trên JDK 25/27; chỉ gọi nó để thử native access có thể tạo ra một bài test **sai** vì không đi qua thao tác bị kiểm soát. Ví dụ ở mục 5 cố ý dùng **`MemorySegment.reinterpret(...)`** để kiểm tra một restricted method thật.

Native access permission **không** có nghĩa ứng dụng được phép sửa Java runtime không giới hạn hoặc thoát khỏi cơ chế kiểm tra bảo mật khác. Nó chỉ là **sự thừa nhận rủi ro** đối với các thao tác có thể làm hỏng memory safety; mã native vẫn có khả năng gây JVM crash, memory corruption hoặc data leak nếu dùng sai.

### 2.2. Module nào “sở hữu” mã đang gọi?

Java phân biệt:

| Loại mã | Nơi thường đặt | Module của class | Quyền cần bật |
|---|---|---|---|
| **Classpath code** | `-cp libs/*:out` hoặc `java -jar app.jar` | **Unnamed module** của class loader | `ALL-UNNAMED` |
| **Explicit named module** | Modular JAR trên `--module-path`, chạy bằng `-m` | Ví dụ `com.example.nativebridge` | Tên module **`com.example.nativebridge`** |
| **Automatic module** | Non-modular JAR nằm trên module path | Có tên module từ `Automatic-Module-Name` hoặc tên file | **Tên automatic module** thực tế, không phải `ALL-UNNAMED` |
| **Native library ở OS** | `.so` / `.dll` / `.dylib` | Không phải Java module | Được nạp/gọi thông qua **Java caller module** có quyền thích hợp; vẫn cần library tồn tại và ABI đúng |

Một JAR có `module-info.class` **nhưng được đưa lên classpath** thì các class trong JAR vẫn thuộc **unnamed module**. Ngược lại, một **plain JAR** đưa lên module path có thể thành **automatic named module**. Vì vậy **không** suy quyền native access chỉ từ việc file có đuôi `.jar` hay có descriptor: phải xem **cách khởi động**.

### 2.3. Manifest là gì?

JAR là archive ZIP chứa bytecode, resources và có thể có `META-INF/MANIFEST.MF`. Manifest gồm **main section** chứa các cặp `Name: Value`, và các section riêng cho từng entry.

**Ví dụ manifest của executable JAR:**

```text
Manifest-Version: 1.0
Main-Class: NativeManifestProbe
Enable-Native-Access: ALL-UNNAMED

```

**Ba dòng đều có vai trò riêng:**

- `Manifest-Version: 1.0`: khai báo manifest format.
- `Main-Class: NativeManifestProbe`: định nghĩa class có `main` để `java -jar` khởi chạy.
- `Enable-Native-Access: ALL-UNNAMED`: yêu cầu launcher cấp native access cho **tất cả unnamed modules**.

Dòng trống cuối cùng kết thúc **main section**; manifest sử dụng các dòng UTF-8 theo JAR specification. Đặt attribute ở **main section**, không đặt vào một `Name: some/file.class` entry, cũng không đặt trong file cấu hình ứng dụng tùy ý rồi kỳ vọng launcher đọc.

## 3. Hợp đồng chính xác của `Enable-Native-Access`

Theo [Oracle JAR File Specification, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/jar/jar.html) và [JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/jar/jar.html):

> Thuộc tính này cấp native access cho **toàn bộ mã trên classpath**, bao gồm code trong executable JAR; **giá trị được hỗ trợ duy nhất là `ALL-UNNAMED`**.

Quan trọng hơn, manifest attribute thuộc nhóm **tùy chọn riêng của Java launcher cho executable JAR**, chỉ được hiểu khi **`java -jar x.jar`**. Đây là công cụ tiện triển khai, **không** phải cách thư viện có thể tự cấp quyền cho chính mình ở mọi môi trường.

| Cách chạy | Launcher có áp dụng attribute trong manifest của `app.jar`? | Phạm vi khi được áp dụng |
|---|---|---|
| `java -jar app.jar` | **Có**, nếu là executable JAR và main attribute hợp lệ. | Tất cả **unnamed modules / code trên classpath** trong JVM process đó. |
| `java --illegal-native-access=deny -jar app.jar` | **Có**. | Unnamed modules đã được cấp quyền; `deny` vẫn áp dụng cho module khác chưa được phép. |
| `java -cp app.jar MainClass` | **Không**, dù JAR có `Main-Class` và `Enable-Native-Access`. | Nếu cần, chỉ định `--enable-native-access=ALL-UNNAMED` trên launcher. |
| `java --class-path app.jar MainClass` | **Không**. | Giống `-cp`. |
| `java -p mods -m com.example.app/com.example.Main` | **Không**. | Dùng `--enable-native-access=com.example.app` hoặc đúng **module thực sự gọi** restricted API. |
| JAR chỉ là **dependency** trên classpath | **Không**, dù manifest dependency tự có attribute. | Quyền do **launcher/executable JAR** hoặc tùy chọn người triển khai quyết định. |
| JAR có `module-info.class` nhưng chạy `java -jar app.jar` | **Có**, vì cách chạy `-jar` đặt ứng dụng vào classpath. | `ALL-UNNAMED`, **không** tự chuyển sang tên trong descriptor. |

### Giới hạn giá trị: không thể ghi tên module trong manifest

**Hợp lệ:**

```text
Enable-Native-Access: ALL-UNNAMED
```

**Không hợp lệ trong manifest executable JAR:**

```text
Enable-Native-Access: com.example.nativebridge
Enable-Native-Access: ALL-UNNAMED,com.example.nativebridge
Enable-Native-Access: true
```

Những dòng trên là **các ví dụ sai riêng biệt**, không phải manifest có thể dùng. Trong JDK hiện hành, khi một **executable JAR** có giá trị không được hỗ trợ, launcher **từ chối** thay vì coi nó là danh sách tên module hợp lệ. **Không** tự suy rằng cú pháp dấu phẩy giống tùy chọn command line sẽ hợp lệ trong manifest.

### Manifest không phải giải pháp nâng quyền cho named modules

Để cấp quyền có chọn lọc cho **named modules**, dùng:

```bash
java --enable-native-access=com.example.nativebridge \
     --module-path mods \
     --module com.example.app/com.example.Main
```

Nếu **hai named modules** thực sự cần native access:

```bash
java --enable-native-access=com.example.bridge1,com.example.bridge2 \
     --module-path mods \
     --module com.example.app/com.example.Main
```

Cờ này phải được đưa vào **JVM launcher options, trước `--module`**, không thể khai báo tương đương bên trong `Enable-Native-Access` của JAR manifest. Chỉ chọn các module **gọi trực tiếp restricted methods/JNI binding**, không cứ ứng dụng main là đủ. Ở module path, cả automatic modules cũng có thể được cho phép bằng **tên module được resolve**.

## 4. Thử nghiệm nên dùng gì để chứng minh quyền thật sự hoạt động?

Nếu chỉ in `System.getProperty("java.version")` hoặc gọi `Linker.nativeLinker()` rồi kết luận manifest đã cấp quyền là **không đủ**: các thao tác đó không kiểm tra đúng một phương thức bị hạn chế.

Ví dụ dưới đây sử dụng **`MemorySegment.reinterpret(long)`**, là một **restricted FFM method** được ghi rõ trong Javadoc JDK 25/27. Ta chỉ **reinterpret đúng kích thước hiện có** của một vùng nhớ do chính chương trình cấp phát; **không** tăng kích thước hoặc truy cập ra ngoài ranh giới. Đây là tình huống học tập giúp quan sát cơ chế kiểm soát; khi xử lý vùng nhớ bình thường, hãy ưu tiên `asSlice` hay các API có kiểm tra bounds thay vì `reinterpret` nếu không cần native pointer semantics.

### 4.1. Tạo file Java hoàn chỉnh

Tạo tệp **`NativeManifestProbe.java`** trong một thư mục thí nghiệm:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class NativeManifestProbe {
    public static void main(String[] args) {
        Module caller = NativeManifestProbe.class.getModule();

        System.out.println("Module type: "
                + (caller.isNamed() ? caller.getName() : "ALL-UNNAMED"));
        System.out.println("Native access enabled: "
                + caller.isNativeAccessEnabled());

        try (Arena arena = Arena.ofConfined()) {
            // Cấp phát vừa đủ một số long, có alignment phù hợp.
            MemorySegment original = arena.allocate(ValueLayout.JAVA_LONG);
            original.set(ValueLayout.JAVA_LONG, 0, 42L);

            // Đây là restricted method. Không nới kích thước thật.
            MemorySegment view = original.reinterpret(original.byteSize());
            System.out.println("Value: "
                    + view.get(ValueLayout.JAVA_LONG, 0));
        }
    }
}
```

Điểm đáng chú ý:

- `NativeManifestProbe.class.getModule()` cho biết **module thực sự chứa class caller**.
- `Module.isNativeAccessEnabled()` cho biết module hiện tại được cấp quyền native access hay chưa; đây là **phép quan sát**, không tự cấp quyền.
- `Arena.ofConfined()` và `arena.allocate(...)` tạo vùng nhớ có quản lý; chúng **không phải bước thử quyền** ở đây.
- `original.reinterpret(original.byteSize())` **là bước kiểm tra**: nếu module chưa có native access và JVM chạy ở chế độ `deny`, lệnh này ném `IllegalCallerException`.
- `view.get(...)` đọc đúng offset 0 sau khi giữ nguyên kích thước; giá trị mong đợi là **42**. Dù ví dụ kiểm soát đúng bounds, **`reinterpret` vẫn là restricted API**, không dùng tùy tiện trong production.

**Không có thư viện `.dll`, `.so`, `.dylib` nào cần tải** trong thí nghiệm này; do đó lỗi không bị nhiễu bởi `java.library.path`, kiến trúc máy hay ABI của một thư viện bên ngoài. Mục tiêu là **kiểm tra chính sách native access**, không dạy cách viết JNI hay cách gọi hàm C.

### 4.2. Biên dịch trên JDK 25 LTS trở lên

**Bash (Linux/macOS):**

```bash
java -version
javac -version
mkdir -p out
javac --release 25 -d out NativeManifestProbe.java
```

**PowerShell (Windows):**

```powershell
java -version
javac -version
New-Item -ItemType Directory -Force out | Out-Null
javac --release 25 -d out NativeManifestProbe.java
```

`--release 25` yêu cầu một **JDK 25 hoặc mới hơn** và biên dịch thành bytecode/API phù hợp Java 25. `javax` FFM trước đây là preview trong những phiên bản cũ, nhưng **`java.lang.foreign` chính thức từ Java 22** và dùng bình thường trong JDK 25/27; **không bật `--enable-preview`** cho ví dụ này.

Nếu ứng dụng production hỗ trợ JDK 24, có thể xây dựng bản với `--release 24` bằng JDK phù hợp, nhưng phải thử trên **chính runtime Java 24**. Không mang class file target Java 25 sang runtime 24 rồi cho rằng thuộc tính manifest sẽ làm bytecode chạy được.

## 5. Tạo hai executable JAR: có và không có native access manifest

### 5.1. JAR thứ nhất: `plain.jar` không cấp quyền

Tạo JAR với `Main-Class` tự động bằng tùy chọn `jar --main-class`:

```bash
jar --create --file plain.jar \
    --main-class NativeManifestProbe \
    -C out .
```

PowerShell:

```powershell
jar --create --file plain.jar --main-class NativeManifestProbe -C out .
```

JAR này **có thể chạy bằng `java -jar plain.jar`** nhưng manifest của nó **không chứa `Enable-Native-Access`**. Đây là nhóm đối chứng để cho thấy phản ứng khi native access bị chặn.

### 5.2. JAR thứ hai: `native-enabled.jar` có manifest hợp lệ

Tạo file văn bản UTF-8 **`native-access.mf`** (dấu xuống dòng **trống** ở cuối là có chủ ý):

```text
Manifest-Version: 1.0
Main-Class: NativeManifestProbe
Enable-Native-Access: ALL-UNNAMED

```

Sau đó đóng gói:

```bash
jar --create --file native-enabled.jar \
    --manifest native-access.mf \
    -C out .
```

PowerShell:

```powershell
jar --create --file native-enabled.jar --manifest native-access.mf -C out .
```

`jar` sẽ tạo `META-INF/MANIFEST.MF` trong archive. Để bài thử có ý nghĩa, hãy bảo đảm **`Main-Class` và `Enable-Native-Access` nằm trong main section** của **JAR cuối cùng người dùng chạy**, không chỉ nằm trong file manifest mẫu mà quá trình packaging đã bỏ qua.

**Đặc biệt với build tool:** một bước *shade*, *fat jar*, *boot jar*, repackaging hoặc ký JAR có thể **tạo lại manifest**. Hãy kiểm tra **artifact sau cùng**. Không chỉnh sửa manifest của JAR đã ký sau khi ký rồi mong chữ ký còn hợp lệ; nếu thay packaging, hãy ký và kiểm thử lại theo pipeline phát hành.

### 5.3. Thử `java -jar` và so sánh kết quả

Chủ động dùng `--illegal-native-access=deny` để phép thử **phát hiện lỗi ngay**, thay vì chỉ trông chờ mức cảnh báo mặc định:

```bash
# Không có attribute: bị chặn ở restricted method.
java --illegal-native-access=deny -jar plain.jar

# Có attribute trong manifest executable JAR: chạy thành công.
java --illegal-native-access=deny -jar native-enabled.jar
```

PowerShell dùng **cùng các lệnh `java`**.

Đối với `plain.jar`, đầu ra dự kiến ở phần đầu:

```text
Module type: ALL-UNNAMED
Native access enabled: false
```

Sau đó JVM phát sinh **`IllegalCallerException`** khi thực hiện `reinterpret` (thông điệp/stack trace có thể khác theo JDK). Không xem đây là lỗi của GC, thiếu thư viện C hoặc vấn đề compiler.

Đối với `native-enabled.jar`:

```text
Module type: ALL-UNNAMED
Native access enabled: true
Value: 42
```

**Điểm then chốt:** **manifest có thể cấp quyền ngay cả khi người vận hành đang bật `--illegal-native-access=deny`**. `deny` không cấm module **đã được cho phép**; nó cấm **native access trái phép**. Một policy tương lai đổi default thành deny cũng sẽ không buộc sửa đoạn Java nếu application packaging và quyền đã được thiết lập chính xác.

### 5.4. Thử `java -cp`: cùng một JAR nhưng manifest không có tác dụng

Giữ nguyên file `native-enabled.jar` có attribute, **chỉ đổi cách khởi chạy**:

```bash
java --illegal-native-access=deny \
     -cp native-enabled.jar NativeManifestProbe
```

Đầu ra:

```text
Module type: ALL-UNNAMED
Native access enabled: false
```

Rồi JVM ném `IllegalCallerException` tại `reinterpret`. Lý do **không phải** JAR thiếu thuộc tính: đây là lần chạy `-cp`, **không phải `java -jar`**; đặc tính kích hoạt native access của executable JAR **không được launcher áp dụng**.

Nếu cần chạy bằng classpath, phải bật cờ tường minh:

```bash
java --illegal-native-access=deny \
     --enable-native-access=ALL-UNNAMED \
     -cp native-enabled.jar NativeManifestProbe
```

Lúc này `Native access enabled: true` và `Value: 42`. Trường hợp này chứng minh chính xác sự khác nhau giữa **“JAR chứa metadata”** và **“launcher đọc metadata theo launch mode”**.

### 5.5. Bảng kết quả các phép thử

| Artifact/cách chạy | `isNativeAccessEnabled()` | Restricted `reinterpret` ở `deny` |
|---|---|---|
| `java --illegal-native-access=deny -jar plain.jar` | `false` | **Bị chặn: `IllegalCallerException`** |
| `java --illegal-native-access=deny -jar native-enabled.jar` | `true` | **Thành công: `Value: 42`** |
| `java --illegal-native-access=deny -cp native-enabled.jar NativeManifestProbe` | `false` | **Bị chặn** |
| `java --illegal-native-access=deny --enable-native-access=ALL-UNNAMED -cp native-enabled.jar NativeManifestProbe` | `true` | **Thành công** |
| `java -jar plain.jar` với JDK 25/27 default `warn` | `false` | **Thường vẫn chạy nhưng có warning** |
| `java -jar native-enabled.jar` với JDK 25/27 default `warn` | `true` | **Thành công, không cảnh báo do thao tác đã được cấp quyền** |

Kết quả minh họa dành cho **JDK 25/27** với provider/runtimes tuân thủ hợp đồng restricted FFM method; tương lai khi default chuyển thành deny, hàng áp chót **không còn hoạt động theo chế độ mặc định cũ**. Đó chính là lý do nên kiểm thử `deny` trong CI ngay từ bây giờ.

## 6. Thư viện phụ thuộc: chỉ manifest của executable JAR có hiệu lực

Giả sử ứng dụng có cấu trúc:

```text
app.jar                       # executable JAR có Main-Class
libs/
  database-native-driver.jar  # thư viện gọi JNI/FFM
  logging.jar
  helpers.jar
```

Nếu `database-native-driver.jar` chứa:

```text
Enable-Native-Access: ALL-UNNAMED
```

thì **việc thư viện này được nạp như dependency không khiến launcher tự cấp quyền**. JAR manifest quy định rõ thuộc tính này chỉ được hiểu ở **executable JAR được chạy bằng `-jar`**, không phải trong mọi JAR có mặt trên classpath.

Hai lựa chọn triển khai hợp lệ:

1. **Classpath application:** người xây ứng dụng đưa `Enable-Native-Access: ALL-UNNAMED` vào **manifest của `app.jar` cuối cùng** nếu chấp nhận cấp quyền cho toàn bộ classpath.
2. **Launcher-controlled:** người triển khai giữ manifest không bật quyền và truyền `--enable-native-access=ALL-UNNAMED` trong lệnh khởi động/JVM options khi cần; phương án này đặc biệt rõ ràng nếu ứng dụng khởi chạy bằng `-cp`, script, service manager hoặc container entrypoint.

**Không** thể dùng một dependency để tự trao đặc quyền bằng cách thêm dòng manifest vào JAR của thư viện đó. Theo tinh thần **integrity by default**, quyền mở ranh giới native phải do **application developer/deployer** quyết định, không phải library author tự bật cho mọi consumer.

### `-jar` không tự biến mọi JAR cùng thư mục thành dependency

Nếu dùng:

```bash
java -jar app.jar
```

launcher dựa vào **`Class-Path` trong manifest** hoặc một cơ chế packaging/loader được hỗ trợ để tìm thư viện ngoài. Chỉ đặt `libs/*.jar` ở cạnh `app.jar` không đảm bảo code được load. Hơn nữa, `-jar` bỏ qua cấu hình **user classpath** từ `-cp` theo quy tắc launcher, nên:

```bash
java -cp "libs/*" -jar app.jar
```

**không** phải cách đáng tin để cộng thêm các JAR khi chạy `-jar`. Hãy dùng `Class-Path` manifest, executable fat JAR hoặc cơ chế lớp nạp thư viện đã được kiểm thử. Quyền native access và **khả năng tìm/nạp dependency** là **hai bài toán độc lập**.

### Bẫy “manifest được gộp từ dependency”

Khi dùng **Maven Shade**, **Gradle Shadow**, **Spring Boot repackage/bootJar** hoặc một công cụ bundling khác:

- Tệp `META-INF/MANIFEST.MF` của JAR **cuối cùng** mới có ý nghĩa cho `java -jar`.
- Manifest nằm **bên trong nested JAR** hoặc dependency riêng **không tự cấp quyền**.
- Nếu build step thay manifest, phải **cấu hình lại ở artifact cuối** thay vì chỉ ở JAR nguồn.
- Phải kiểm tra **launch mode thực tế** của entrypoint: `java -jar` khác `java -cp ... Main` hoặc `java --module ...`.
- Nếu dùng signed JAR, chỉnh sửa metadata sau bước ký có thể làm mất tính hợp lệ chữ ký; hãy để packaging, signing và verification theo thứ tự phù hợp.

**Kiểm tra artifact**, không chỉ kiểm tra file cấu hình build: có thể đọc `META-INF/MANIFEST.MF` của JAR cuối bằng công cụ ZIP/JAR trong thư mục tạm và xác nhận đúng main section. Lệnh `jar --list --file app.jar` xác nhận manifest tồn tại nhưng **không tự hiển thị giá trị các thuộc tính**; cần mở chính entry manifest hoặc sử dụng công cụ kiểm tra archive nội dung.

## 7. Đóng gói thực tế với Maven/Gradle

### 7.1. Maven Jar Plugin — cấu hình trong ứng dụng

Với một ứng dụng không dùng module descriptor và có class `com.example.Main` làm entrypoint, cấu hình ví dụ:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-jar-plugin</artifactId>
      <configuration>
        <archive>
          <manifest>
            <mainClass>com.example.Main</mainClass>
          </manifest>
          <manifestEntries>
            <Enable-Native-Access>ALL-UNNAMED</Enable-Native-Access>
          </manifestEntries>
        </archive>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Đoạn trên chỉ minh họa **cấu hình manifest**, không khai báo đầy đủ Maven `pom.xml` hay toàn bộ dependency. Nếu ứng dụng dùng **Shade/Repackage**, plugin đóng gói cuối cùng có thể ghi đè manifest; phải đặt attribute vào **đúng plugin sản xuất executable artifact** và kiểm tra `target/...jar` cuối.

### 7.2. Gradle — manifest của tác vụ tạo executable JAR

Ví dụ **Gradle Groovy DSL**:

```groovy
tasks.named('jar') {
    manifest {
        attributes(
            'Main-Class': 'com.example.Main',
            'Enable-Native-Access': 'ALL-UNNAMED'
        )
    }
}
```

Nếu ứng dụng dùng `bootJar` hoặc `shadowJar` thì **không** mặc định coi cấu hình `jar` ở trên đã áp dụng cho artifact cuối. Hãy cấu hình manifest của **chính tác vụ được dùng để đóng gói và phát hành**.

### 7.3. Cấp quyền qua startup script/container

Nếu không muốn quyền bị đóng gói mặc định trong JAR, giữ manifest thông thường và viết rõ vào entrypoint:

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -jar app.jar
```

Ví dụ thứ tự JVM flags phải đứng **trước `-jar`**; các từ nằm **sau `app.jar`** là application arguments, không còn là VM options.

**Tùy chọn thay thế khi triển khai:** `JDK_JAVA_OPTIONS`, Java argument file (`java @options.txt ...`), hoặc `jlink --add-options` khi tạo custom runtime image có thể truyền quyền qua cấu hình launcher. Những phương án này **không** làm cho manifest của dependency có hiệu lực, và phải được quản lý như **cấu hình quyền ở cấp triển khai**.

Đặt `--enable-native-access` vào `JDK_JAVA_OPTIONS` có tác động tới **mọi Java launcher invocation nhận biến môi trường ấy**, nên tránh sử dụng toàn máy nếu chỉ một ứng dụng cần native access. Trên máy CI có nhiều bài test, ưu tiên giới hạn env/arguments cho đúng process.

## 8. Named modules: cách cấp quyền chọn lọc thay vì ALL-UNNAMED

Vì `ALL-UNNAMED` bao trùm **mọi class trên classpath**, mức cấp quyền này có thể quá rộng. Với những ứng dụng có thư viện native chuyên trách, lựa chọn tốt hơn là **đưa thư viện lên module path** và cho phép **đúng named module cần quyền**.

Giả sử:

```text
mods/
  com.example.app.jar
  com.example.nativebridge.jar
  com.example.api.jar
```

`com.example.app` gọi service/đối tượng trong `com.example.nativebridge`; **module bridge** mới là nơi gọi `Linker.downcallHandle(...)` hoặc khai báo `native`. Khi đó:

```bash
java --illegal-native-access=deny \
     --enable-native-access=com.example.nativebridge \
     --module-path mods \
     --module com.example.app/com.example.Main
```

**Không mặc định cấp `com.example.app`** chỉ vì nó là module chứa `main`. Quyền được kiểm tra đối với **module sở hữu đoạn mã thực hiện thao tác bị restricted**. Tương tự, nếu cả bridge lẫn app đều thực hiện restricted native operations, hãy cấp cho **cả hai module cần thiết**, không mở toàn bộ ứng dụng mà không có lý do.

### Automatic modules có áp dụng được không?

Một **non-modular JAR** đưa lên module path có thể được Java xem như **automatic module**. Khi module này có tên `com.vendor.nativebridge` (từ `Automatic-Module-Name` hoặc tên archive), có thể:

```bash
java --enable-native-access=com.vendor.nativebridge \
     --illegal-native-access=deny \
     --module-path mods \
     --module com.example.app/com.example.Main
```

**Điều kiện:** tên `com.vendor.nativebridge` phải là tên **thực tế** của automatic module trong module graph; có thể kiểm tra bằng `jar --describe-module --file vendor-native.jar` hoặc `java --module-path mods --list-modules` khi module đã được resolve. Không nhầm **automatic module** với **unnamed module**.

Để tăng tính ổn định qua cập nhật dependency, ưu tiên thư viện có **`module-info.class`** hoặc ít nhất **`Automatic-Module-Name` được quản lý**; đừng dựa vào module name tự suy từ filename nếu artifact có thể đổi tên sau upgrade.

### Một cách không hợp lệ: dùng manifest để bật named module

```text
# KHÔNG HỢP LỆ trong executable JAR:
Enable-Native-Access: com.example.nativebridge
```

Manifest không cho phép chọn named modules. Nếu muốn quyền tinh gọn, đặt cờ **`--enable-native-access=com.example.nativebridge`** vào **lệnh JVM, argument file, cấu hình runtime image hoặc cơ chế phân quyền module tương ứng**.

Nếu code tự tạo dynamic module layer, `ModuleLayer.Controller.enableNativeAccess(module)` có thể hỗ trợ một số tình huống chuyên biệt, nhưng **chính method này cũng restricted** và đòi caller có native access sẵn. Không dùng nó như cách tự nâng quyền vô hạn cho mọi plugin.

## 9. `--illegal-native-access`: chuẩn bị trước khi mặc định chuyển sang deny

Kể từ JDK 24, Oracle/OpenJDK cung cấp cơ chế lựa chọn **cách xử lý native access trái phép**. Trên JDK 25/27, ba chế độ còn có:

| Mode | Hành vi đối với **module chưa được cấp native access** | Khi nào dùng |
|---|---|---|
| `--illegal-native-access=allow` | Cho phép thao tác và **không in cảnh báo native-access policy**. | Chỉ dùng **tạm thời trong môi trường cần tương thích**, không dùng để che nợ kỹ thuật lâu dài. |
| `--illegal-native-access=warn` | Cho phép thao tác nhưng cảnh báo **lần đầu xảy ra native access trái phép trong mỗi module**. Đây là **mặc định ở JDK 24–27**. | Giám sát và phát hiện phụ thuộc dùng JNI/FFM; **không có nghĩa quyền đã được cấp**. |
| `--illegal-native-access=deny` | **Ném `IllegalCallerException`** cho thao tác native access trái phép. | **Khuyến nghị đưa vào CI/integration tests ngay**, để sẵn sàng khi JDK tương lai mặc định deny. |

`--illegal-native-access` là **tùy chọn chuyển tiếp**; Oracle JDK 27 ghi chú sẽ **loại bỏ trong một bản phát hành tương lai**, với default chuyển từ warn sang deny. Không thiết kế hệ thống dài hạn dựa vào `allow`/`warn` như một hình thức cấp phép; muốn hoạt động đúng chính sách, dùng `--enable-native-access` hoặc **manifest hợp lệ trong đúng launch mode**.

### Warning không phải lỗi biên dịch

Với mode `warn`, có thể thấy thông báo dạng:

```text
WARNING: A restricted method in java.lang.foreign.MemorySegment has been called
WARNING: java.lang.foreign.MemorySegment::reinterpret has been called by NativeManifestProbe in an unnamed module
WARNING: Use --enable-native-access=ALL-UNNAMED to avoid a warning
WARNING: Restricted methods will be blocked in a future release unless native access is enabled
```

**Đây là minh họa nội dung, không phải cam kết chuỗi warning giống hệt mọi JDK**. Warning nằm trên **standard error**, có thể xuất hiện trước/sau một số dòng stdout tùy buffering; đừng lấy thứ tự dòng để chứng minh điều gì. Theo JEP 472, cảnh báo ở chế độ `warn` được giới hạn theo module, không nhất thiết có một warning cho **mỗi lần** gọi restricted method.

### Không lẫn lộn chế độ với quyền thực sự

| Điều chỉnh | `Module.isNativeAccessEnabled()` trong module chưa được cấp | Restricted call |
|---|---|---|
| Chỉ thêm `--illegal-native-access=allow` | `false` | Có thể chạy **nhờ chính sách nới lỏng** |
| Chỉ thêm `--illegal-native-access=warn` | `false` | Chạy với **warning** |
| Thêm `--illegal-native-access=deny` | `false` | **IllegalCallerException** |
| Thêm `--enable-native-access=ALL-UNNAMED` cho classpath | `true` | Được phép, kể cả với `deny` |
| Dùng `Enable-Native-Access: ALL-UNNAMED` qua `java -jar` | `true` cho unnamed modules | Được phép, kể cả với `deny` |

**Thứ tự ưu tiên khái niệm:** `--enable-native-access` và manifest hợp lệ **cấp quyền**; `--illegal-native-access` chỉ xác định điều gì xảy ra **nếu không có quyền**. Không phải thêm cả `allow` và manifest mới hoạt động.

### Đối với JNI có giống FFM không?

**Có về mô hình quyền**, nhưng điểm kiểm tra thao tác có thể khác:

- **JNI:** gọi `System.loadLibrary`/`System.load` hoặc `Runtime.loadLibrary`/`Runtime.load` là thao tác phải được cấp quyền; việc **liên kết một native method được khai báo trong module** cũng chịu hạn chế.
- **FFM:** các method **được đánh dấu restricted** chịu cùng cơ chế, ví dụ `SymbolLookup.libraryLookup(...)`, `MemorySegment.reinterpret(...)`, `Linker.downcallHandle(...)`.
- Gọi một phương thức Java **thông thường** vốn ở bên trong gọi JNI có thể khiến **module của thư viện** chịu kiểm tra; không phải lúc nào module chứa caller ngoài cùng cũng là module cần cho phép.

**Ví dụ thực tế:** `com.example.app` gọi `com.example.nativebridge.NativeClient.process()`; lớp `NativeClient` gọi `System.loadLibrary(...)` hoặc có `native long compute(...)`. Khi ấy nên bật native access cho **`com.example.nativebridge`**, không chỉ cho `com.example.app`. Điều này giải thích tại sao một ứng dụng đã bật quyền cho main module nhưng vẫn nhận warning từ module dependency.

## 10. Tìm mã đang cần native access: `jnativescan` và JFR

Đừng giải quyết cảnh báo bằng cách bật `ALL-UNNAMED` toàn cục trước khi biết thư viện nào thực sự cần quyền. Từ JDK 24, công cụ **`jnativescan`** giúp **phân tích tĩnh** các JAR có thao tác restricted hoặc khai báo native methods.

### 10.1. Quét chính ví dụ trong bài

```bash
jnativescan --class-path native-enabled.jar
```

Kết quả sẽ nêu JAR/class/method có lời gọi tới restricted API, trong đó có:

```text
NativeManifestProbe::main(String[])void references restricted methods:
    java.lang.foreign.MemorySegment::reinterpret(long)MemorySegment
```

Đây là **trích lược để dễ đọc**, không nhất thiết khớp nguyên định dạng tree của mọi JDK. Để chỉ lấy **các module cần native access**:

```bash
jnativescan --class-path native-enabled.jar --print-native-access
```

Đầu ra mong đợi là:

```text
ALL-UNNAMED
```

Mã trong JAR được quét như classpath code, do đó kết quả là `ALL-UNNAMED`; nó **không** tự nói rằng manifest đang có/được áp dụng, chỉ nói **những module chứa mã có khả năng dùng native**.

### 10.2. Khi ứng dụng dùng module path

```bash
jnativescan --module-path mods \
            --add-modules com.example.app \
            --print-native-access
```

`--add-modules` chọn roots để quét, khác với `--module-path` là nơi tìm module. Công cụ sẽ xét các dependency mà phân tích tĩnh có thể tìm, cùng những service providers theo quy tắc của nó. Dùng tên module được báo để cân nhắc `--enable-native-access=name1,name2` **chính xác hơn**.

**Giới hạn:** static scan **không bảo đảm phát hiện mọi hành vi** phát sinh qua reflection, dynamic class loading, code được sinh lúc chạy, JNI gọi từ native callback hoặc plugin được nạp sau. Vì vậy phải kết hợp **thử nghiệm runtime dưới `deny`**, đường nghiệp vụ ít sử dụng và các thư viện thực sự được phân phối.

### 10.3. JFR: library load và nguyên nhân runtime

JDK Flight Recorder có những event **`jdk.NativeLibraryLoad`** và **`jdk.NativeLibraryUnload`** để quan sát một số hoạt động nạp/gỡ native library. Có thể dùng JFR trong môi trường được phép để xem dependency và thời điểm tải thư viện:

```bash
java -XX:StartFlightRecording=filename=native.jfr,settings=default,dumponexit=true \
     -jar app.jar

jfr print --events jdk.NativeLibraryLoad,jdk.NativeLibraryUnload native.jfr
```

Một số event không xuất hiện nếu hoạt động đó không xảy ra hoặc cấu hình recording không bật event tương ứng. **Ví dụ `NativeManifestProbe` chỉ dùng FFM restricted `reinterpret`, không tải thư viện ngoài**, nên JFR NativeLibraryLoad không bắt buộc có một sự kiện do chương trình gây ra. Và JFR không thay thế `jnativescan`/`deny` để kiểm tra mọi restricted call.

**Bảo mật dữ liệu:** log/JFR có thể chứa đường dẫn thư viện, process args, stack traces và metadata nội bộ. Thu thập theo quyền và retention policy, không tải public dump production chỉ để hỏi vì sao có warning.

## 11. Những việc manifest **không** làm thay ứng dụng

**`Enable-Native-Access: ALL-UNNAMED` là một khai báo cấp quyền, không phải công cụ tích hợp thư viện.**

| Kỳ vọng sai | Thực tế | Việc vẫn phải làm |
|---|---|---|
| “Manifest tự đưa `libfoo.so` hoặc `foo.dll` vào JAR.” | **Không.** Nó không đóng gói native binary. | Phân phối đúng native library cho OS/CPU, kiểm tra kiến trúc và giấy phép. |
| “Có quyền là `System.loadLibrary("foo")` luôn thành công.” | **Không.** Có thể vẫn `UnsatisfiedLinkError` do thư viện không tìm thấy, sai ABI/architecture hoặc thiếu dependency. | Cấu hình đường tìm thư viện/symbol resolution theo thiết kế và platform. |
| “Manifest giúp code Java ở module path được cấp quyền.” | **Không.** Nó chỉ cấp cho `ALL-UNNAMED` khi chạy `java -jar`. | Named modules phải được liệt kê theo tên trong `--enable-native-access`. |
| “JAR thư viện được dùng trên classpath tự bật quyền từ manifest của nó.” | **Không.** Chỉ launcher của **executable JAR** hiểu attribute này trong launch mode `-jar`. | Cấu hình JAR cuối hoặc JVM launcher do ứng dụng kiểm soát. |
| “`--add-opens` tương đương `--enable-native-access`.” | **Không.** `--add-opens` xử lý truy cập reflective tới package, không bật JNI/FFM restricted methods. | Cấp native access riêng và hạn chế reflection riêng. |
| “`--enable-preview` sẽ bỏ warning native.” | **Không.** Preview là cơ chế ngôn ngữ/API riêng; native access không phải preview permission. | Dùng `--enable-native-access` đúng scope. |
| “Native access là chứng nhận mã C/C++ an toàn.” | **Không.** ABI sai, use-after-free, buffer overflow, race vẫn có thể crash process. | Review, fuzz/test native interface, xác thực inputs và dùng tool phù hợp. |
| “Cờ `--illegal-native-access=allow` là cách sửa tận gốc.” | **Không.** Nó chỉ ẩn/hạ xử lý hành vi chưa cấp quyền. | Xác định module cần quyền và cấu hình quyền có chủ đích. |

### Nguy cơ của `ALL-UNNAMED`

Vì **mọi code trên classpath** đều thuộc một hoặc nhiều unnamed modules, một executable JAR có manifest như sau:

```text
Enable-Native-Access: ALL-UNNAMED
```

có thể cho phép **cả plugin/dependency của bên thứ ba** trong cùng JVM thực hiện những restricted native operations, không chỉ thư viện bạn dự định. Điều đó là **đánh đổi về integrity**. Manifest là cách tiện khi app chủ động chấp nhận phạm vi này; nếu muốn tinh gọn, hãy **modularize thư viện native** và sử dụng named-module permission.

**Không biến `ALL-UNNAMED` thành hướng dẫn mặc định cho tất cả Java apps**. Chỉ bổ sung attribute khi có nhu cầu thực tế đã được xác nhận, thư viện được tin cậy và người triển khai hiểu phạm vi cấp phép.

## 12. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân cần xem | Cách kiểm tra và khắc phục |
|---|---|---|
| `java -jar native-enabled.jar` chạy, nhưng `java -cp native-enabled.jar NativeManifestProbe` bị `IllegalCallerException`. | `-cp` **không áp dụng** manifest launcher attributes của `-jar`. | Dùng `-jar` hoặc cấu hình `--enable-native-access=ALL-UNNAMED` trên JVM launcher. |
| `java -jar app.jar` báo warning dù manifest trong thư viện `native-lib.jar` có native access. | Manifest của **dependency** không được dùng để cấp quyền. | Đặt attribute trong manifest executable **`app.jar` cuối cùng** hoặc cấu hình command line. |
| `--illegal-native-access=deny` ném lỗi dù đã cấp quyền cho `com.example.app`. | Restricted operation thực sự được gọi trong **module khác** (ví dụ `com.example.nativebridge`). | Xem warning/caller module, `jnativescan` và `Module.getName()`; cấp quyền đúng module. |
| `nativeAccessEnabled=false` với JAR có `Enable-Native-Access`. | Đang chạy `-cp`/`-m`; attribute không nằm ở main manifest hoặc quá trình repackaging ghi đè. | Xác định launch mode; mở manifest của **artifact cuối** và kiểm tra main section. |
| Launcher không chấp nhận `Enable-Native-Access: com.example.foo`. | Giá trị manifest **chỉ được `ALL-UNNAMED`**. | Dùng `--enable-native-access=com.example.foo` qua command line cho named modules. |
| `UnsatisfiedLinkError: no xyz in java.library.path` ngay cả khi native access đã bật. | Thư viện native không được tìm thấy hoặc phụ thuộc/binary sai nền tảng. | Kiểm tra cách phân phối `.so`/`.dll`/`.dylib`, file paths, architecture và thư viện hệ thống. |
| `IllegalCallerException` xảy ra khi gọi FFM `MemorySegment.reinterpret`, nhưng `Arena.allocate` hoạt động. | Đây là **hai API có mức hạn chế khác nhau**. | Không coi khả năng cấp phát off-heap là bằng chứng native access đã được cho phép. |
| Build JAR thành công, chạy bằng `java -jar` lại báo không có main manifest attribute. | Thiếu `Main-Class`, hoặc tạo JAR như thư viện thông thường. | Thêm đúng `Main-Class` vào main manifest và kiểm tra tên class/đường dẫn bytecode. |
| Một build tool báo manifest đúng nhưng JAR trong `dist/` vẫn thiếu attribute. | Artifact đã qua bước **shade, shadow, bootJar, repackage** ghi lại manifest. | Cấu hình plugin tạo file cuối, kiểm tra chính file được triển khai. |
| Có nhiều warning tương tự trên JDK 24/25/27. | Một hoặc nhiều module gọi restricted operations mà chưa được cấp quyền. | Thử `jnativescan`, bật `deny` trong test; không mặc định hạ cấp sang `allow`. |
| JAR chạy trên JDK 27 nhưng không chạy trên JDK 21. | Có thể do bytecode/API/FFM version, không phải do manifest native access. | Đối chiếu `java -version` và target `--release`; sửa compatibility độc lập. |

### Lỗi dễ nhầm giữa classpath và module path

Một thư viện thuần Java tên `native-driver-1.0.jar` có thể:

1. Nằm trên **classpath**: mã của thư viện là unnamed module → nếu được cấp, `ALL-UNNAMED` cho phép.
2. Nằm trên **module path**: nếu được resolve thành automatic module, có **tên module riêng** → manifest của executable JAR chạy theo `-jar` không cấp native access cho named module đó.
3. Được đóng gói trong **custom runtime image**: tên module, launcher options và cơ chế class loading tùy cách image được tạo.

Vì vậy **một thay đổi packaging** cũng có thể đổi **phạm vi permission**, dù bytecode thư viện giữ nguyên. Mỗi khi chuyển từ `-jar` sang `-m`, từ plain JAR sang modular JAR hoặc đổi launcher do framework tạo, hãy chạy lại native access tests.

### Xác minh các điều kiện một cách có hệ thống

```text
Thao tác JNI/FFM restricted bị chặn?
       │
       ├── Không → code có dùng restricted operation thật không?
       │           ├── Không → không cần native-access permission
       │           └── Có   → kiểm tra mode warn/allow và caller module
       │
       └── Có
            │
            ├── Caller thuộc unnamed module?
            │       ├── Chạy java -jar executable JAR?
            │       │      ├── Có  → manifest cuối: ALL-UNNAMED?
            │       │      └── Không → cờ --enable-native-access=ALL-UNNAMED
            │       └── Kiểm tra dependencies/class loaders và launch mode
            │
            └── Caller thuộc named module?
                    └── Cấp quyền bằng đúng tên module
                         qua --enable-native-access=module.name
```

## 13. Triển khai production: manifest hay launcher options?

| Tiêu chí | Manifest của executable JAR | `--enable-native-access` trong launcher | Named-module permission |
|---|---|---|---|
| Đơn giản cho người chạy `java -jar` | **Rất thuận tiện** | Cần thêm option vào lệnh/script | Cần đóng gói module path |
| Chạy `java -cp` | **Không có tác dụng** | **Có** | Tùy cách dùng modules |
| Chạy `java -m` | **Không có tác dụng** | **Có** nếu liệt kê module cần quyền | **Có**, được kiểm soát theo module |
| Phạm vi quyền | **Tất cả unnamed modules** | Có thể chọn `ALL-UNNAMED` hoặc tên modules | **Từng named module được chọn** |
| Tính di động giữa startup methods | Phụ thuộc **`-jar`** | Rõ qua entrypoint config | Phụ thuộc module graph ổn định |
| Có thể bị rewrite bởi build tool | **Có**, khi đóng gói lại JAR | Không phụ thuộc manifest | Không phụ thuộc manifest |
| Phù hợp thư viện được nhiều app sử dụng | **Không nên dựa vào** | **Application owner** quyết định | Thường kiểm soát tốt hơn |
| Khả năng review quyền trong CI | Kiểm tra final manifest + chạy `-jar` dưới `deny` | Review startup config + chạy dưới `deny` | Scan module names + chạy dưới `deny` |

**Cách lựa chọn:**

- Nếu ứng dụng là **một executable JAR dùng classpath**, mọi dependency đều đáng tin và native access thực sự cần thiết, manifest `Enable-Native-Access: ALL-UNNAMED` là lựa chọn **hợp lệ, dễ vận hành**.
- Nếu người vận hành dùng **script, `-cp`, container launcher, test runner, service manager hoặc automation** có nhiều cách khởi chạy, cấu hình JVM flag tường minh **dễ dự đoán hơn** manifest.
- Nếu chỉ một số thư viện cần native access, hoặc muốn thực hiện **least privilege**, chuyển thư viện native sang **named modules/automatic modules** có tên được kiểm soát và cấp quyền chọn lọc.
- Nếu sản phẩm **không dùng JNI/restricted FFM**, **không** thêm bất kỳ native-access enablement nào “để phòng xa”.

### Native access không phải bộ lọc bảo mật cho từng chức năng

JVM cấp quyền **theo module**, không cấp từng JNI method, từng native library hay từng domain name. Thêm `Enable-Native-Access: ALL-UNNAMED` cho một JAR nghĩa là **toàn bộ unnamed code** trong process có thể thực hiện restricted operations, không có cơ chế lựa chọn chính xác một `System.loadLibrary("foo")` duy nhất.

Đối với môi trường có untrusted plugins, code chạy trong cùng JVM sau khi cho phép `ALL-UNNAMED` có thể sử dụng native interop theo khả năng của nó. Cần kiểm soát **nguồn dependencies, plugin loading, signing, supply chain, sandbox ở mức hệ điều hành/container và quyền process**; native permission trong Java không thay thế các lớp bảo vệ đó.

## 14. Checklist CI và quy trình nâng cấp từ Java 24

### 14.1. Các bước kỹ thuật đề xuất

- [ ] **Ghi rõ JDK version/vendor** trong pipeline: dùng `java -version` và `javac -version`, bảo đảm JDK chạy đủ mức API ứng dụng yêu cầu.
- [ ] **Quét dependencies**: `jnativescan --class-path ...` hoặc `jnativescan --module-path ... --add-modules ...`; ghi nhận caller modules cần native access.
- [ ] **Xác định launch mode thực** của production: `-jar`, `-cp`, named module, custom runtime, container entrypoint hay framework launcher.
- [ ] **Chọn scope phù hợp**: manifest chỉ khi `-jar` classpath, hoặc startup flags cho named modules/ALL-UNNAMED theo đánh giá quyền tối thiểu.
- [ ] **Kiểm tra manifest sau đóng gói**: đúng `Main-Class`, `Enable-Native-Access: ALL-UNNAMED` ở main section; không có giá trị khác và không bị shade/repackage ghi đè.
- [ ] **Tạo đối chứng**: chạy `plain.jar` với `--illegal-native-access=deny` phải **fail** tại restricted call, không vì lỗi khác.
- [ ] **Kiểm tra artifact phát hành**: chạy executable JAR có manifest với `deny` phải **pass**, không có warning native access trái phép.
- [ ] **Kiểm tra `-cp`**: cùng JAR khi chạy bằng classpath không được hưởng quyền manifest; nếu production dùng `-cp`, phải có flags tường minh.
- [ ] **Kiểm tra named modules**: nhận diện module **thực sự khai báo native methods/gọi restricted APIs**, chỉ cấp quyền cho module đó.
- [ ] **Chạy integration tests** dùng đúng native libraries của OS/CPU/container, với các nghiệp vụ ít được gọi chứ không chỉ smoke test startup.
- [ ] **Kiểm tra tương lai** bằng `--illegal-native-access=deny` trên các JDK được hỗ trợ, không dựa vào mặc định `warn` tồn tại mãi.
- [ ] **Theo dõi production**: native library errors, crash logs, error rate, system metrics; bảo vệ log/JFR theo data policy.

### 14.2. Những lỗi thuộc lớp khác không được che bằng native access

Nếu đã bật `Enable-Native-Access` nhưng vẫn lỗi:

- **`UnsupportedClassVersionError`** → target bytecode mới hơn runtime.
- **`ClassNotFoundException` / `NoClassDefFoundError`** → classpath/module path/class loader.
- **`UnsatisfiedLinkError`** → JNI symbol hoặc thư viện native không có/không khớp.
- **`InaccessibleObjectException`** → module encapsulation/reflection (`--add-opens` trong một số trường hợp), **không** phải native access permission.
- **`WrongMethodTypeException`**, native crash hoặc memory corruption khi dùng FFM → signature/layout/ABI sai; bật quyền **không sửa** contract sai.

Phân loại chính xác giúp tránh “sửa” lỗi bằng cách mở quyền quá rộng. Trong môi trường production, thay một JVM flag cần được review cùng hệ thống bảo mật và quy trình rollback.

### 14.3. Liên hệ trạng thái Java 24 và JDK mới

| Phiên bản/tính năng | Trạng thái hiện nay | Ý nghĩa với bài |
|---|---|---|
| **JEP 472** — quản lý việc sử dụng JNI bằng native-access policy | **Chính thức trong JDK 24**, còn áp dụng trên JDK 25/27. | Cảnh báo/trạng thái deny và điều kiện cấp quyền là yêu cầu vận hành thực tế. |
| **FFM API** (`java.lang.foreign`) | **Chính thức từ JDK 22** theo JEP 454. | Restricted methods là phần của API chuẩn, không cần preview; chỉ cần native permission khi gọi method restricted. |
| **`Enable-Native-Access: ALL-UNNAMED` manifest** | Vẫn được **JAR specification JDK 25/27** hỗ trợ. | Chỉ dành cho **`java -jar` executable JAR**, không chọn named modules. |
| **`--illegal-native-access=warn`** | Default ở **JDK 24–27**, nhưng là trạng thái chuyển tiếp. | **Không** thiết kế hệ thống lâu dài dựa vào việc “warning rồi vẫn chạy”. |
| **`--illegal-native-access=deny`** | Có sẵn để kiểm thử hiện tại, dự kiến thành default ở JDK tương lai. | Dùng trong CI để xác nhận application/manifest đã thực sự cấp quyền phù hợp. |
| **Scoped Values, Stream Gatherers, Class-File API, AOT, ML-KEM** | Có các mốc final/preview riêng. | Không tự làm thay đổi giới hạn của manifest native access; đánh giá độc lập cho từng tính năng. |

Như vậy, **không cần dùng cờ JVM cũ hoặc preview của Java 24** để khai báo manifest này. Bài không hướng dẫn dùng `--illegal-native-access=allow` như một “giải pháp mới”; thay vào đó là **cấp quyền có giới hạn, kiểm thử mode deny và giữ tương thích với chính sách bảo vệ JVM tương lai**.

## 15. Bài tập tự kiểm tra và câu hỏi thảo luận

### Bài tập 1 — Chứng minh giới hạn `-jar`

Tạo hai artifact từ `NativeManifestProbe.java`:

1. `plain.jar` có `Main-Class` nhưng không có `Enable-Native-Access`.
2. `native-enabled.jar` có cả `Main-Class` và `Enable-Native-Access: ALL-UNNAMED`.

Chạy từng artifact với `--illegal-native-access=deny` theo cách `-jar`; ghi lại giá trị `isNativeAccessEnabled()`, exit code và restricted call có thành công không. Sau đó chạy `native-enabled.jar` bằng `-cp`, không đổi bytecode.

**Câu hỏi:** Vì sao lần chạy cuối ném `IllegalCallerException` dù trong JAR vẫn có metadata? Điều này chứng minh giới hạn nào của launcher?

### Bài tập 2 — Nhận diện giá trị manifest hợp lệ

Trong các dòng sau, dòng nào được chấp nhận làm **main attribute** của executable JAR?

```text
A. Enable-Native-Access: ALL-UNNAMED
B. Enable-Native-Access: com.example.native
C. Enable-Native-Access: ALL-UNNAMED,com.example.native
D. Enable-Native-Access: true
```

**Đáp án:** **A**. Nếu muốn cấp quyền cho `com.example.native`, dùng **`--enable-native-access=com.example.native`** ở JVM launcher; không đặt tên module vào manifest.

### Bài tập 3 — Tìm caller module thực sự

Một ứng dụng có hai module:

```text
com.example.app
  └── gọi com.vendor.nativebridge.Client.run()
         └── gọi System.loadLibrary("vendor")
```

Với `--illegal-native-access=deny`, ứng dụng báo `IllegalCallerException` dù chạy bằng:

```bash
java --enable-native-access=com.example.app \
     --illegal-native-access=deny \
     -p mods -m com.example.app/com.example.Main
```

**Câu hỏi:** cần xem module nào trước tiên và lý do? **Gợi ý:** Module **`com.vendor.nativebridge`** thực hiện thao tác bị hạn chế, chứ không phải module gọi service ở tầng cao. Thay `--enable-native-access` thành đúng tên của module chứa native boundary, rồi thử lại.

### Bài tập 4 — Phân biệt phạm vi quyền

Đánh giá ba quyết định dưới góc độ **least privilege**:

- Thêm `Enable-Native-Access: ALL-UNNAMED` trong JAR chạy cùng nhiều plugin bên thứ ba.
- Thêm `--enable-native-access=ALL-UNNAMED` trong `JDK_JAVA_OPTIONS` ở tất cả process trên máy build.
- Chuyển riêng thư viện native bridge lên module path, cấp `--enable-native-access=com.vendor.nativebridge` cho đúng ứng dụng cần nó.

**Gợi ý:** phương án ba thường có phạm vi rõ hơn; hai phương án đầu có thể chấp nhận trong trường hợp đã đánh giá, nhưng dễ cấp quyền **rộng hơn cần thiết**.

### Bài tập 5 — Nâng từ JDK 24 lên JDK 27

Một executable JAR sử dụng JNI, hiện chạy được trên JDK 24 nhưng log cảnh báo. Trên JDK 27 nhóm phát triển muốn loại bỏ cảnh báo và chuẩn bị khi JVM mặc định `deny`.

Hãy lập kế hoạch theo trình tự: kiểm tra `jnativescan` → xác định launch mode → cấu hình quyền → đóng gói final JAR → thử `--illegal-native-access=deny` → kiểm thử đường JNI thực → kiểm tra OS/native binary tương thích. **Không** chuyển sang `allow` rồi tuyên bố việc di trú đã hoàn tất.

### Câu hỏi kiến thức

1. `Enable-Native-Access` trong manifest có tác dụng khi chạy `java -jar` hay `java -cp`? Vì sao?
2. Tại sao giá trị `com.example.app` hợp lệ với `--enable-native-access` trên command line nhưng **không** hợp lệ trong manifest?
3. Nếu JAR có `module-info.class` mà chạy `java -jar`, class chính thuộc loại module nào?
4. Một plain JAR đặt trên module path còn thuộc `ALL-UNNAMED` không? Vì sao?
5. `--illegal-native-access=warn` và `--enable-native-access=ALL-UNNAMED` có cùng nghĩa không?
6. Khi `--illegal-native-access=deny` tạo `IllegalCallerException`, việc đổi sang `allow` có phải giải pháp có định hướng lâu dài không?
7. Tại sao `Linker.nativeLinker()` đơn lẻ không đủ làm phép thử quyền native access trên JDK 25/27, còn `MemorySegment.reinterpret(...)` lại phù hợp?
8. Nếu dùng `System.loadLibrary("foo")` nhưng bật quyền rồi vẫn `UnsatisfiedLinkError`, hãy nêu ít nhất ba nguyên nhân ngoài native permission.
9. Nếu thư viện phụ thuộc có manifest `Enable-Native-Access`, tại sao ứng dụng không nên tin rằng quyền tự được cấp khi chạy?
10. Vì sao `jnativescan` chỉ phát hiện **khả năng** dùng native code và cần kết hợp runtime tests?
11. Với `-jar`, nên đặt JVM option `--illegal-native-access=deny` trước hay sau `app.jar`? Vì sao?
12. Tại sao artifact cuối từ `bootJar`, `shade` hoặc `shadowJar` cần kiểm tra lại manifest, ngay cả khi cấu hình `jar` đã đúng?

## 16. Nguồn chính thức và tài liệu kiểm chứng

- [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): chính sách native access từ **Java 24**, JNI/FFM thống nhất, manifest `Enable-Native-Access: ALL-UNNAMED`, giới hạn giá trị và lộ trình warn → deny.
- [Oracle — JAR File Specification, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/jar/jar.html): `Main-Class`, main attributes, `Enable-Native-Access` và quy tắc chỉ áp dụng cho `java -jar`.
- [Oracle — JAR File Specification, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/jar/jar.html): xác nhận giới hạn **`ALL-UNNAMED`** và phạm vi launcher của thuộc tính vẫn còn áp dụng.
- [Oracle — Restricted Methods, JDK 27](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): các restricted FFM methods, cách bật quyền, named/unnamed modules và `--illegal-native-access`.
- [Oracle — `java` Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): cú pháp `--enable-native-access`, `--illegal-native-access`, `--module-path`, `-jar` và `-cp`.
- [Oracle — `java` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): xác minh hành vi giống nhau ở JDK 25 LTS.
- [Oracle — Migrating from JDK 8 to Later Releases, JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): native access restrictions, JNI, cảnh báo và chuẩn bị chuyển sang `deny`.
- [Oracle — `Module.isNativeAccessEnabled()`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html): quan sát trạng thái native permission của một module.
- [Oracle — `MemorySegment.reinterpret(long)`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/MemorySegment.html): restricted method được sử dụng trong ví dụ; rủi ro khi tùy ý thay bounds.
- [Oracle — `Linker`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html): phân biệt `nativeLinker` không bị hạn chế với `downcallHandle`/`upcallStub` bị restricted.
- [Oracle — `jnativescan`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html): cách quét JARs, `--class-path`, `--module-path` và `--print-native-access`.
- [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM API chính thức từ Java 22, không phải preview trong JDK 24/25/27.
- [Oracle — `jar` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html): các tùy chọn `--create`, `--main-class` và `--manifest` để tạo executable JAR.
- [Oracle — `jlink` Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): tùy chọn `--add-options` dùng khi tạo custom runtime image có launcher options phù hợp.

**Ghi nhớ:** `Enable-Native-Access: ALL-UNNAMED` trong **main manifest** chỉ được **Java launcher** hiểu khi chạy **`java -jar executable.jar`**; nó cấp quyền **cho toàn bộ code trên classpath**, không cấp quyền cho named modules, không làm manifest của dependency có hiệu lực và không đóng gói native library. Trên JDK 25/27, dùng **`--illegal-native-access=deny` để kiểm thử** khả năng chạy với chính sách bảo vệ JVM tương lai. Khi cần thu hẹp quyền, hãy cấp `--enable-native-access=module.name` cho đúng named module gọi JNI/restricted FFM API, thay vì mặc định mở `ALL-UNNAMED` cho mọi ứng dụng.
