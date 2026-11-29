# Phân biệt JMOD, modular JAR, jimage và runtime image

## 1. Bốn tên gọi dễ bị nhầm khi dùng `jlink`

Trong Java Platform Module System (JPMS), module có thể được **đóng gói** để phân phối, **đưa vào công cụ liên kết** hoặc **nằm sẵn trong một Java runtime**. Các thuật ngữ **modular JAR**, **JMOD**, **jimage** và **runtime image** không phải bốn tên khác nhau của cùng một loại file:

- **Modular JAR (`.jar`)**: gói ZIP/JAR chứa các `.class`, resource và **`module-info.class`** ở gốc; có thể dùng trên **module path khi biên dịch và chạy**, cũng có thể làm đầu vào cho `jlink`.
- **JMOD (`.jmod`)**: gói module dành chủ yếu cho **compile time / link time**, có thể chứa cả native libraries, native commands, headers và cấu hình; **không phải artifact để `java` trực tiếp nạp/chạy ở runtime**.
- **jimage**: **định dạng container riêng của triển khai JDK/HotSpot** lưu các class/resource của nhiều module đã được liên kết, thường thấy ở **`<runtime>/lib/modules`**. Công cụ `jimage` đọc/kiểm tra container này.
- **Runtime image**: **cả cây thư mục runtime đã được liên kết** như `bin/java`, `lib/modules`, native libraries, cấu hình và thông báo pháp lý. Nó là **sản phẩm của `jlink`**, không phải một file `.jimage` duy nhất.

Đây là bài học trong chương **Liên kết runtime image** của module **JAVA_VERSION_JAVA24**. Mục tiêu là chọn đúng định dạng cho **phát triển, phân phối thư viện, tạo runtime tối giản và vận hành ứng dụng**, đồng thời hiểu thay đổi của **JEP 493 — Linking Run-Time Images without JMODs** từ Java 24.

> **Tình trạng hiện hành (29/11/2026):** JPMS, `jmod`, `jlink` và runtime images đều còn giá trị trong JDK 24–27. **JEP 493 được tích hợp từ Java 24**, cho phép một số bản dựng JDK liên kết runtime image **mà không cần bộ JMOD của chính JDK**. Tính năng này **phải được bật lúc xây dựng bản phân phối JDK**; không phải mọi JDK đều thiếu `jmods`. Từ Java 24, Eclipse Temurin là ví dụ bản phân phối bật cơ chế này. Không viết pipeline mới với giả định cứng rằng `$JAVA_HOME/jmods` luôn tồn tại.

Sau bài, bạn có thể trả lời: *“Nên phát hành thư viện dưới dạng gì?”*, *“Tệp `lib/modules` chứa gì?”*, *“Tại sao không có `jmods` mà `jlink` vẫn chạy?”*, *“Vì sao image bị thiếu module?”* và *“Dùng công cụ nào để kiểm tra?”*

Nguồn chuẩn: [JEP 493](https://openjdk.org/jeps/493), [Oracle JDK 24 — `jlink`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html), [Oracle JDK 24 — `jmod`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jmod.html), [Oracle JDK 24 — module `jdk.jlink`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jlink/module-summary.html).

## 2. Bức tranh tổng thể: từ source code đến runtime image

```mermaid
flowchart TD
    A[Java source + module-info.java] -->|javac| B[Compiled classes + module-info.class]
    B -->|jar --create| C[Modular JAR]
    B -->|jmod create| D[JMOD]
    C -->|jlink inputs| E[jlink resolves modules + dependencies]
    D -->|jlink inputs| E
    F[JDK modules: JMOD files OR linkable existing runtime] --> E
    E --> G[Custom runtime image directory]
    G --> H[bin/java and optional app launcher]
    G --> I[lib/modules: jimage container]
    G --> J[Native libraries / conf / legal / other runtime files]
    I -->|jimage list / info / verify| K[Inspect linked module resources]
```

Ở sơ đồ này:

1. **`javac`** biến source và `module-info.java` thành `.class` và `module-info.class`.
2. **`jar`** và **`jmod`** đóng gói một module theo **hai mục đích** khác nhau.
3. **`jlink`** giải quyết tập module gốc và các phụ thuộc bắc cầu (`requires` trong `module-info.class`), rồi xây dựng một **runtime image**. Nó nhận modular JAR, JMOD hoặc exploded modules làm đầu vào link.
4. Bên trong runtime image, nhiều class/resource được lưu trong **`lib/modules` theo định dạng jimage**. Đây là **một phần** của runtime, không đại diện cho toàn bộ image.

Đừng nhầm “**module image**” (container `lib/modules`) với “**runtime image**” (cả directory). Tên `jimage` còn được dùng cho **lệnh CLI** để xem container; công cụ và định dạng có liên quan nhưng không phải cùng một khái niệm.

## 3. Bảng so sánh bốn loại artifact

| Khía cạnh | Modular JAR | JMOD | jimage (`lib/modules`) | Runtime image |
| --- | --- | --- | --- | --- |
| Hình dạng | Một tệp `.jar` | Một tệp `.jmod` | Một tệp container định dạng riêng của JDK | **Cả thư mục** chứa launcher, libraries và resources |
| Thành phần trọng tâm | `module-info.class`, bytecode, resources; dựa trên ZIP/JAR | Module classes + native libs/commands, config, legal, headers… | Class/resource của **nhiều module đã liên kết** | `bin/java`, `lib/modules`, native libs, `conf`, `legal`… tùy module |
| Công cụ tạo/đóng gói | `jar`; thường qua Maven/Gradle | `jmod create` | Do công cụ xây dựng/link image tạo; **không** tạo bằng `jar` | `jlink`; đôi khi `jpackage` gọi `jlink` |
| Công cụ xem | `jar --list`, `jar --describe-module` | `jmod list`, `jmod describe` | `jimage list`, `jimage info`, `jimage verify` | `<image>/bin/java --list-modules`, kiểm tra cấu trúc trên disk |
| Dùng để **chạy module** trên module path? | **Có** với `java --module-path` | **Không** (không phải runtime module archive) | Không chỉ định tệp này trực tiếp vào `--module-path` | **Có**: chạy bằng `<image>/bin/java` |
| Dùng làm **đầu vào `jlink`**? | **Có** nếu module tường minh/linkable | **Có** | **Không** đưa trực tiếp một `lib/modules` tùy ý làm JMOD | **Có điều kiện từ JDK 24**: JDK được build hỗ trợ `JEP 493` có thể link từ **chính runtime của nó** |
| Có phụ thuộc OS/CPU? | Thường portable nếu chỉ có bytecode | Có thể chứa native files/platform metadata | Gắn với JDK build và target platform | Thường **phụ thuộc OS/CPU** và môi trường triển khai |
| Có nên phát hành lên Maven Central? | **Có**, là lựa chọn thông thường | Thường **không** | Không | Không như một Java library; có thể phát hành như bundle/container/image triển khai |

**Tóm lại:** Một modular JAR hoặc JMOD là **nguồn module**; `jlink` tạo **runtime image**; jimage là **cách runtime chứa code/resources của module** bên trong image đó. Không phải “chuyển `.jar` thành `.jimage` rồi dùng `java -jar`”.

## 4. Modular JAR: cách phát hành module dùng được ở runtime

### 4.1. Modular JAR được nhận diện bằng `module-info.class`

Một **explicit module** có descriptor `module-info.java` được biên dịch thành `module-info.class` đặt ở **gốc JAR**, chẳng hạn:

```text
demo.app.jar
├── META-INF/MANIFEST.MF
├── module-info.class
└── demo/app/Main.class
```

Tệp có `Automatic-Module-Name` trong manifest **nhưng thiếu `module-info.class`** không phải explicit modular JAR; đó có thể là một **automatic module** khi đặt trên module path. Automatic modules tiện cho giai đoạn chuyển đổi JPMS, nhưng **`jlink` không hỗ trợ liên kết chúng như explicit modules**. Đối với ứng dụng có dependencies kiểu này, cần chiến lược module hóa hoặc để thư viện không-modular ngoài runtime image rồi sử dụng classpath theo đúng cấu hình.

Một modular JAR có thể:

- Được biên dịch làm dependency của module khác bằng `javac --module-path`.
- Chạy trực tiếp với `java --module-path ... --module module/name.Main`.
- Được phân phối trên Maven/Gradle như thư viện Java thông thường.
- Được đưa cho `jlink` để đóng cùng các JDK modules vào runtime image.

**Không** phải tất cả JAR có `Main-Class` trong manifest đều là modular JAR. Ngược lại, modular JAR có thể **không** có entry point nếu nó là một module thư viện.

### 4.2. Ví dụ khai báo một module thật

Tạo thư mục source theo cấu trúc:

```text
src/
├── module-info.java
└── demo/
    └── app/
        └── Main.java
```

File `src/module-info.java`:

```java
module demo.app {
    requires java.logging;
}
```

File `src/demo/app/Main.java`:

```java
package demo.app;

import java.util.logging.Logger;

public class Main {
    private static final Logger LOG =
            Logger.getLogger(Main.class.getName());

    public static void main(String[] args) {
        LOG.info("Module demo.app is running");
        System.out.println("Java " + Runtime.version());
    }
}
```

`requires java.logging;` là dependency **tường minh**. `java.base` vẫn là một dependency ngầm của mọi module Java thông thường, vì vậy `jlink` phải đưa nó vào runtime image.

Ví dụ các lệnh **bash trên Linux/macOS** (chạy trong thư mục chứa `src`):

```bash
java --version
javac --version
mkdir -p classes mlib
javac --release 24 -d classes src/module-info.java src/demo/app/Main.java
jar --create --file mlib/demo.app.jar -C classes .

# Kiểm tra có descriptor thật
jar --describe-module --file mlib/demo.app.jar
jar --list --file mlib/demo.app.jar

# Chạy explicit module từ modular JAR, CHƯA cần jlink
java --module-path mlib --module demo.app/demo.app.Main
```

Ở đây `--release 24` dành cho bài Java 24; nếu phát hành thư viện hỗ trợ runtime cũ hơn, phải chọn `--release` tương thích và tránh API/bytecode mới không tồn tại trên JDK đích. Lệnh `java` sẽ in thông báo logging và phiên bản thực tế của runtime; **không cố định số phiên bản** nếu bạn chạy bằng JDK khác.

**Trên Windows PowerShell**, có thể tạo hai thư mục bằng `New-Item -ItemType Directory -Force classes,mlib`; các lệnh `javac`, `jar` và `java` còn lại có cú pháp tương đương. Trong terminal Windows, separator giữa **nhiều mục** trên module path/classpath là `;`, còn Linux/macOS là `:`. Ví dụ chỉ có thư mục `mlib` nên không cần separator.

## 5. JMOD: đóng gói module cho compile/link, không phải để chạy bằng `java`

### 5.1. Vì sao tồn tại định dạng riêng?

JAR phù hợp với lớp/resource Java di động. Nhưng bản thân JDK và một số mô-đun chuyên dụng còn cần:

- **Native libraries** gắn với hệ điều hành và kiến trúc.
- **Native commands** hoặc launcher.
- **Header files**, cấu hình JVM, giấy phép và các resource triển khai.
- Thông tin về **target platform** khi chuẩn bị runtime.

`jmod` cho phép thu thập các phần này trong một artifact dành cho **build/link time**. Theo Oracle JDK 24, **JMOD là transportable archive nhưng không phải executable/runtime module format**: không thể dùng `java --module-path ... --module ...` để chạy trực tiếp một `.jmod` như chạy một modular JAR.

### 5.2. Tạo và kiểm tra một JMOD thử nghiệm

Từ `classes` đã biên dịch ở mục 4, tạo **một JMOD của chính module demo.app**:

```bash
mkdir -p jmod-out
jmod create --class-path classes jmod-out/demo.app.jmod
jmod describe jmod-out/demo.app.jmod
jmod list jmod-out/demo.app.jmod
```

Các bước này là **thực hành phân biệt định dạng**, không phải cách khuyến nghị để phát hành thư viện Java thuần. Trong ứng dụng không có native resources, **modular JAR vẫn là lựa chọn đơn giản hơn**.

Nếu cần đóng gói native resources, `jmod create` hỗ trợ thêm `--libs`, `--cmds`, `--config`, `--header-files`, `--legal-notices` và `--target-platform`. Nhưng việc nhét một native library vào JMOD **không tự làm nó chạy được trên OS khác**; phải build image/kiểm thử theo target platform.

**Chạy thử với `jlink`** (trong thư mục **khác** output image đã tạo trước đó):

```bash
jlink --module-path jmod-out \
      --add-modules demo.app \
      --launcher demo=demo.app/demo.app.Main \
      --output image-from-jmod

./image-from-jmod/bin/demo
```

Lệnh chạy thành công **nhờ runtime image được `jlink` tạo ra**, không phải JVM đọc `.jmod` trực tiếp ở startup. Hãy phân biệt ba lớp thao tác: **JMOD là input → `jlink` là tool → runtime image là output**.

### 5.3. Có còn cần JMOD từ Java 24?

**Có, nhưng không bắt buộc cho mọi bản JDK hoặc mọi workflow.** JMOD vẫn là đầu vào `jlink` hợp lệ, quan trọng với native resources và trường hợp link image cho **nền tảng đích khác** bằng bộ JMOD phù hợp. JEP 493 chỉ bỏ **sự phụ thuộc bắt buộc vào JMOD của chính JDK đang chạy `jlink`**, trên những bản dựng bật tính năng; **không xóa bỏ toàn bộ định dạng JMOD**.

Đừng “sửa” một bản Temurin 24+ không có `jmods` bằng cách tải ngẫu nhiên JMOD từ một bản JDK khác và nhét vào `$JAVA_HOME`. Mismatch version/vendor/platform có thể làm image không hợp lệ; dùng cơ chế `jlink` đã có hoặc bộ JMOD tương thích theo nhu cầu cụ thể.

## 6. `jimage`: container triển khai tại `lib/modules`

### 6.1. File `lib/modules` chứa gì?

Từ JDK 9, một runtime image có file **`lib/modules`** theo định dạng **jimage**, chứa nhiều class/resource của các module đã được đưa vào image. Đây là định dạng **đặc thù triển khai**, không phải ZIP/JAR và không phải artifact Maven. Trong một JDK bình thường, container này có các phần của `java.base` và nhiều JDK modules; trong custom image tối giản, nó chỉ chứa những module được liên kết.

Ví dụ:

```text
app-runtime/
├── bin/
│   ├── java
│   └── demo                 # launcher nếu jlink --launcher demo=... được dùng
├── conf/
├── legal/
└── lib/
    ├── modules              # MỘT FILE jimage; không phải folder các JAR
    └── ...                  # shared libraries, config/internal data tùy nền tảng
```

Đây là **sơ đồ giản lược**. Tên file thực thi có thể là `java.exe`/`demo.exe` trên Windows; các thư mục/native libraries thực tế phụ thuộc JDK, OS và cấu hình `jlink`.

### 6.2. Xem nội dung qua công cụ `jimage`

Sau khi đã tạo custom runtime:

```bash
# Dùng jimage của JDK phát triển (image tối giản thường không có jimage tool)
jimage info app-runtime/lib/modules
jimage list app-runtime/lib/modules
jimage verify app-runtime/lib/modules
```

Các lệnh chính của `jimage`:

| Lệnh | Mục đích | Có chứng minh ứng dụng chạy đúng không? |
| --- | --- | --- |
| `jimage info image/lib/modules` | Đọc metadata ở header | **Không** |
| `jimage list image/lib/modules` | Liệt kê entry/class/resource theo module | **Không** |
| `jimage verify image/lib/modules` | Kiểm tra một số điều kiện định dạng của `.class` entries | **Không**, vẫn phải chạy ứng dụng |
| `jimage extract --dir out image/lib/modules` | Trích xuất entries để kiểm tra | **Không**; chỉ dùng cho chẩn đoán, không sửa trực tiếp image sản phẩm |

Trên Windows, truyền đường dẫn kiểu `.\\app-runtime\\lib\\modules` cho `jimage.exe` phù hợp với shell. File `lib/modules` **không** được thiết kế để bạn mở bằng `jar --list`; tương tự, `jimage` không phải lệnh để kiểm tra một modular JAR thông thường.

**Lưu ý an toàn:** `jimage extract` có thể tạo rất nhiều tệp. Chỉ dùng trong một thư mục kiểm tra riêng, không giải nén lên trên thư mục cài đặt JDK hoặc image đang được triển khai.

### 6.3. Đường dẫn `jrt:/` khác một thư mục JAR

API filesystem `jrt:/` đại diện **module resources của runtime hiện tại**. Ví dụ, trong thông báo `jlink --verbose` khi dùng JEP 493, module `java.base` có thể xuất hiện dưới dạng:

```text
Linking based on the current run-time image
java.base jrt:/java.base (run-time image)
```

Điều này nghĩa là `jlink` đọc module từ **runtime image đã được bản dựng JDK chuẩn bị cho chế độ linkable**, **không** có nghĩa `jrt:/java.base` là đường dẫn tới một modular JAR hay một `.jmod`.

## 7. Runtime image: sản phẩm dùng để chạy ứng dụng

`jlink` kết hợp một tập các root modules với các phụ thuộc `requires` bắc cầu của chúng để tạo **runtime image**. Image tối giản có Java launcher, VM native libraries, file `lib/modules` và những resource cần thiết. Khi muốn **chạy ứng dụng mà không bắt người dùng cài full JDK**, có thể phân phối runtime này (và ứng dụng nếu cần) trong một gói cài đặt hoặc container phù hợp.

### 7.1. Tạo runtime có chính module ứng dụng trong image

Tiếp tục với modular JAR ở mục 4:

```bash
jlink \
    --module-path mlib \
    --add-modules demo.app \
    --launcher demo=demo.app/demo.app.Main \
    --output app-runtime \
    --no-header-files --no-man-pages

# Chạy image đã liên kết
./app-runtime/bin/demo

# Hoặc gọi java launcher rõ module/main class
./app-runtime/bin/java --module demo.app/demo.app.Main

# Quan sát các module có trong image
./app-runtime/bin/java --list-modules
```

Đây là minh họa trên **JDK 24 hoặc JDK mới hơn có đầy đủ công cụ `jlink`**. Tùy bản phân phối:

- JDK **có JMOD files**: `jlink` có thể dùng module ứng dụng trong `mlib` và module JDK từ `$JAVA_HOME/jmods` nếu cần (quy tắc module path của tool).
- JDK **không có `jmods` nhưng đã bật JEP 493**: `jlink` có thể dùng module ứng dụng trong `mlib`, đồng thời lấy các module JDK từ **runtime image hiện tại**. Không cần tự tạo `java.base.jmod`.
- Nếu cả packaged modules lẫn khả năng **link from runtime image** đều không có, phải dùng **JDK build phù hợp** chứ không chỉ thêm một JVM option lúc chạy ứng dụng.

Với module `demo.app` có `requires java.logging`, image phải chứa ít nhất `demo.app`, `java.logging` và `java.base`. Lệnh `--list-modules` là bước kiểm tra trực tiếp. Có thể dùng `jdeps --print-module-deps mlib/demo.app.jar` để tham khảo phụ thuộc trước khi link; nhưng với **explicit root module**, `jlink --add-modules demo.app` tự tìm closure theo module graph.

**Quan trọng:** `jlink --output` yêu cầu đường dẫn output **chưa tồn tại**. Khi tạo image mới, dùng tên thư mục phiên bản mới hoặc dọn image cũ bằng quy trình build đã kiểm tra đường dẫn; không ghi đè trực tiếp image đang hoạt động.

### 7.2. Runtime image khác container image và `jpackage`

**Runtime image** là cây file Java runtime; **container image** như OCI/Docker còn gồm các layers, base OS, entrypoint và cấu hình triển khai. `jpackage` có thể tạo **application image**, installer hoặc bundle chứa runtime và launcher ứng dụng; nếu không cung cấp một runtime image, `jpackage` thường dùng `jlink` bên dưới.

Vì vậy:

- `jlink`: xây một **runtime image** theo module graph.
- `jpackage`: đóng gói thành **ứng dụng có bộ runtime** và trải nghiệm cài đặt/phân phối.
- OCI/Docker: đóng gói **filesystem và môi trường OS** để chạy ở hạ tầng container.

Một custom runtime image không phải **native executable của toàn bộ logic ứng dụng** và không thay thế kiểm thử runtime. Các kết quả khác như **AOT cache class loading/linking (JEP 483)** trong Java 24 cũng **khác** hoàn toàn quá trình `jlink` tạo runtime image: AOT cache tối ưu công việc JVM ở startup, còn `jlink` quyết định **tập module và cấu trúc runtime**.

## 8. JEP 493: vì sao `jlink` từ Java 24 không còn luôn cần `jmods`?

### 8.1. Tình huống trước và sau JEP 493

Trước JDK 24, JDK thường có hai biểu diễn chứa nhiều nội dung trùng lặp:

1. **`$JAVA_HOME/jmods/*.jmod`**: các module đóng gói cho `jlink`.
2. **`$JAVA_HOME/lib/modules`**: các lớp/resource của module **đã liên kết** trong runtime JDK, theo định dạng jimage.

Do sự trùng lặp, một bộ JDK có thể tốn thêm đáng kể dung lượng tải về/lưu trữ. **JEP 493** cho phép bản dựng JDK có khả năng **liên kết từ runtime image hiện tại**, thay vì luôn phải giữ thêm các file JMOD. Đây là một tối ưu **quy trình đóng gói và công cụ**, không thay đổi ngữ nghĩa `requires`/`exports` hay biến một jimage thành modular JAR.

**Đặc biệt quan trọng:** Chế độ `--enable-linkable-runtime` là một **tùy chọn khi build JDK từ OpenJDK source**, ví dụ:

```bash
# Ví dụ cho người xây dựng bản phân phối JDK, KHÔNG phải lệnh của java/jlink:
bash configure --enable-linkable-runtime
make images
```

Đó **không** phải câu lệnh người dùng nên chạy trong project Java thông thường. Không có cú pháp `java --enable-linkable-runtime` hoặc `jlink --enable-linkable-runtime` để “bật” tính năng trên một JDK được phát hành sẵn nhưng thiếu hỗ trợ.

### 8.2. Kiểm tra bản JDK hiện tại trước khi viết pipeline

```bash
java --version
jlink --help
```

Trong JDK được build có khả năng JEP 493, phần cuối của `jlink --help` có thể chứa:

```text
Capabilities:
      Linking from run-time image enabled
```

Thử link một runtime tối giản cùng platform:

```bash
jlink --add-modules java.base --output image-base --verbose
./image-base/bin/java --version
```

Nếu đang sử dụng chế độ link từ runtime, `--verbose` có thể in `Linking based on the current run-time image` và liệt kê nguồn `jrt:/...`. Trên JDK có JMODs, nguồn có thể là `.jmod`. **Không kết luận mọi JDK 24/25/26/27 đều in cùng một dòng**: phụ thuộc **vendor và cách bản JDK được build**.

### 8.3. Giới hạn thực tế của JEP 493 cần biết

1. **Không bao gồm lại `jdk.jlink` khi link từ chính runtime image theo JEP 493.** Cơ chế này tránh việc tạo một image mới có thể tiếp tục tự link theo cách không hợp lệ. Nếu build đòi `jdk.jlink` hoặc dùng `--bind-services` kéo theo nó, cần xem lại module graph, JDK build và lỗi tool.
2. **Cross-platform linking cần bộ module native của nền tảng đích.** Một JDK không có `jmods` ở Linux x64 không tự chứa native binaries của Windows x64 để tạo image cho Windows. Với nhu cầu này, cần bộ **JMOD cho target platform** tương thích với JDK được dùng để link, hoặc build trực tiếp trên nền tảng đích.
3. **`ALL-MODULE-PATH` có yêu cầu mới từ JDK 24.** `jlink --add-modules ALL-MODULE-PATH` mà không có `--module-path` tường minh sẽ báo lỗi; không dùng mẹo cũ để “link tất cả JDK modules”. Để có image nhỏ, chọn root modules thực sự cần thiết.
4. **Không phải công cụ liên kết mọi JAR bất kỳ.** Automatic modules trên module path không thể được `jlink` đóng thẳng như explicit modules. Khi cần package thư viện legacy, kiểm tra đường chạy classpath hoặc dùng công cụ phù hợp hơn.
5. **Bản dựng JDK vẫn có thể giữ `jmods`.** `JEP 493` cho phép bỏ chúng, **không bắt buộc** tất cả vendor dùng mô hình đó; đừng coi việc thấy `jmods` là lỗi hoặc là JDK “chưa có Java 24”.

**Ví dụ có thật, không suy diễn cho mọi vendor:** [Eclipse Temurin 24 thông báo bật JEP 493 từ 24.0.0+36](https://adoptium.net/en-GB/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled). Bài viết nhà phân phối nêu archive tải xuống và dung lượng sau cài đặt có thể giảm, đồng thời giải thích lỗi `jdk.jlink` và `ALL-MODULE-PATH`. Các con số giảm kích thước mang tính **bản phân phối và cách đóng gói**, không phải SLA cho mọi custom runtime.

## 9. Khi nào chọn định dạng và công cụ nào?

| Mục tiêu thực tế | Nên bắt đầu từ | Lý do |
| --- | --- | --- |
| Xuất bản thư viện hoặc application module lên Maven/Gradle | **Modular JAR** | Portable, dùng được trên module path khi runtime và với `jlink` |
| Gộp native library, commands, headers vào một module để link | **JMOD** | Chứa nhiều kiểu tài nguyên không thuộc JAR thông thường |
| Muốn biết module/class/resource nào nằm trong custom runtime | **`jimage list`** với `lib/modules` | Xem chính container được runtime sử dụng |
| Muốn chạy Java không cần full JDK trên server hoặc container | **`jlink` → runtime image** | Chỉ chứa root modules và dependencies cần thiết |
| Muốn đóng gói app/installer có launcher và runtime riêng | **`jpackage`** | Hỗ trợ quy trình phân phối sản phẩm, có thể nhận image từ `jlink` |
| Muốn tính root JDK modules của một JAR trước khi link | **`jdeps --print-module-deps`** | Phân tích dependencies có thể xác định tĩnh; cần kiểm thử reflection/services |
| Muốn tối ưu JVM startup bằng hồ sơ nạp lớp | **JEP 483 AOT cache**, không phải jimage/JMOD | Cơ chế tối ưu khác với lựa chọn module của image |
| Muốn tạo image cho OS/CPU khác máy đang chạy | **Build trên target OS hoặc bộ JMOD target** | Runtime native binaries phải đúng platform |

**Lựa chọn theo khả năng hỗ trợ lâu dài:** `jlink` và `jpackage` vẫn là công cụ hữu ích trên JDK mới. Bản Java 24 đã kết thúc chu kỳ phát hành thường xuyên, vì thế khi dùng trong production cần chọn một JDK/vendor đang được cập nhật bảo mật và dùng **toolchain/runtime của chính JDK đó** để tạo image. Không lấy một runtime image từ Java 24 rồi ghép module của Java 27 vào chỉ vì đều là Java modular.

## 10. Chẩn đoán lỗi thường gặp

| Dấu hiệu | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
| --- | --- | --- |
| Script báo không thấy `$JAVA_HOME/jmods` | JDK được build JEP 493 không kèm packaged modules | Chạy `jlink --help`, tìm `Linking from run-time image enabled`; không tự tạo JMOD giả |
| `Error: module java.base not found` | `jlink` không tìm được JDK modules và JDK không hỗ trợ link từ current runtime, hoặc module path bị cấu hình sai | Kiểm tra JDK build, path, `--verbose`; dùng JDK/linking source phù hợp |
| `automatic module cannot be used with jlink` | Dependency là JAR automatic module, không có descriptor thực | Dùng explicit modular JAR hoặc để legacy JAR ngoài image theo chiến lược classpath |
| `jlink ... jdk.jlink module` báo lỗi trên JDK không có JMODs | Giới hạn JEP 493 khi link từ runtime image, có thể bị kéo vào do service binding | Không đưa `jdk.jlink` vào image trong mode này; nếu cần tool chain, giữ JDK đầy đủ |
| `--add-modules ALL-MODULE-PATH` báo phải chỉ định module path | Hành vi từ JDK 24 yêu cầu `--module-path` tường minh | Dùng danh sách root modules thật; chỉ sử dụng `ALL-MODULE-PATH` khi có module path tường minh |
| `java --module-path x.jmod` không chạy | JMOD không phải định dạng runtime được module loader nhận | Link thành image trước, hoặc dùng modular JAR để chạy trực tiếp |
| `jar tf image/lib/modules` thất bại | File `lib/modules` **không phải ZIP/JAR** | Dùng `jimage list image/lib/modules` |
| Image có `java.base` nhưng ứng dụng lỗi thiếu `java.sql`, `java.net.http`… | Chọn root modules chưa đủ, dynamic/reflection/service providers bị bỏ sót | `java --list-modules` trên image; `jdeps`, `--bind-services` khi hợp lý, kiểm thử integration |
| Image chạy trên Linux x64, thất bại trên Windows/ARM | Runtime image chứa native binaries platform-specific | Tạo image đúng target platform, không copy image tùy ý |
| Image bị thiếu ứng dụng `com.example` | Chỉ link JDK modules; ứng dụng vẫn nằm ở external JAR hoặc chưa đưa vào `--add-modules` | Chọn một trong hai chiến lược: link explicit app module hoặc phân phối app JAR riêng + launcher tương ứng |
| `jimage` command không tồn tại trong custom image tối giản | Tool `jimage` nằm trong JDK, không nhất thiết được đưa vào image | Dùng `$JAVA_HOME/bin/jimage` của JDK phát triển để kiểm tra `lib/modules` |
| Output image đã tồn tại | `jlink --output` không ghi đè image cũ | Tạo thư mục output mới, quản lý qua revision và kiểm thử trước khi deploy |

### 10.1. Vì sao chỉ dùng `jdeps` chưa đủ?

`jdeps` phân tích phụ thuộc bytecode/descriptor đã biết. Nhưng trong một ứng dụng có **reflection, `ServiceLoader`, JCA providers, JDBC drivers, serialization hoặc dynamic class loading**, các module cần ở runtime có thể không xuất hiện đầy đủ khi chỉ phân tích tĩnh. Dùng `--bind-services` khi cần bổ sung providers, nhưng phải kiểm tra **module graph thực tế** và khả năng JEP 493 có hạn chế với `jdk.jlink`. Đưa image vào integration tests trong môi trường giống production.

### 10.2. Kiểm tra image trên đường triển khai thật

```bash
./app-runtime/bin/java --version
./app-runtime/bin/java --list-modules
./app-runtime/bin/demo
```

Các bước tối thiểu nên có: kiểm tra **exit code**, class/module graph, cấu hình native libraries, chứng chỉ TLS, locale, provider và chức năng nghiệp vụ. Đừng chỉ đánh giá bằng kích thước thư mục output; giảm kích thước nhưng bỏ mất `jdk.crypto.ec` hoặc `jdk.localedata` có thể làm tính năng thực tế lỗi.

## 11. Liên hệ với Java 24 và các phiên bản hiện nay

**Phần vẫn đúng trên JDK 25–27:** modular JAR là định dạng runtime module hữu dụng; JMOD hợp lệ cho compile/link; file `lib/modules` là jimage container; `jlink` tạo custom runtime image; `jpackage` hỗ trợ phân phối app. Khả năng JEP 493 **không cần JMOD của chính JDK** tiếp tục là một lựa chọn theo **cách build của nhà phân phối**, nên luôn kiểm tra `jlink --help` thay vì dựa vào version number đơn lẻ.

**Phần cần đọc lại khi nâng cấp:** lệnh và plugin `jlink` có thể thay đổi. Chẳng hạn Javadoc `jlink` của Java 24 vẫn liệt kê các giá trị nén `--compress=0/1/2`, trong khi Java 27 khuyến nghị cú pháp `--compress=zip-{0..9}` và đánh dấu các giá trị số cũ là deprecated. Vì vậy, ví dụ chính của bài **không** phụ thuộc một flag compression cụ thể; nếu tối ưu kích thước hãy xem `jlink --help` của **JDK đang chạy**.

**Không trộn nhiều cơ chế:** JDK 24 còn có **AOT class loading/linking (JEP 483)**, **Class-File API (JEP 484)**, cải tiến **virtual threads (JEP 491)**, Stream Gatherers và các thuật toán mật mã hậu lượng tử. Các tính năng đó không biến JMOD/JAR thành jimage và không tự xác định module graph của runtime. Kiểm thử riêng cho image-linking, tính đúng đắn của chương trình, startup/throughput và khả năng bảo mật khi nâng cấp.

## 12. Checklist triển khai và nguồn tài liệu

1. **Nắm định dạng:** modular JAR có descriptor để chạy/link; JMOD compile/link; jimage ở `lib/modules`; runtime image gồm cả cây thư mục.
2. **Đúng JDK đích:** kiểm tra `java --version`, `jlink --version`, platform và vendor. Dùng toolchain/target modules tương thích.
3. **Phát hiện JEP 493:** chạy `jlink --help`; **không giả định** `$JAVA_HOME/jmods` tồn tại từ JDK 24.
4. **Chuẩn bị root modules:** viết `module-info.java` đúng, đưa explicit modules lên `--module-path` và chọn `--add-modules` phù hợp.
5. **Tạo image ở đường dẫn mới:** `jlink --module-path ... --add-modules ... --output ...`; tránh trộn JAR/JMOD của các JDK release khác nhau.
6. **Xác minh nội dung:** `<image>/bin/java --list-modules`, `jimage list <image>/lib/modules` và bài kiểm thử chạy được trên image thật.
7. **Kiểm tra dependencies động:** reflection, service providers, JDBC, security, locale, native libraries và các module chỉ dùng khi có input đặc biệt.
8. **Phân phối an toàn:** pin version, lưu provenance/SBOM, ký artifact nếu cần; phát hành và cập nhật **toàn bộ runtime image** khi sửa JDK hoặc library, không chỉ copy lẻ `lib/modules`.
9. **Nếu cross-platform:** build trên target OS/CPU hoặc dùng JMOD đúng platform; không xem JEP 493 là công cụ tự biên dịch native binary cho hệ khác.
10. **Lựa chọn hợp lý:** ưu tiên modular JAR khi phát hành Java library; JMOD khi thực sự cần native resources; `jlink`/`jpackage` khi cần runtime/installer độc lập.

### Nguồn chính thức và tài liệu theo phiên bản

1. [OpenJDK — JEP 493: Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493): mục tiêu giảm dung lượng JDK, hỗ trợ `jlink` dùng module từ runtime image khi bản JDK được build với tính năng này; các hạn chế.
2. [Oracle Java 24 — `jlink` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html): mô tả link modules, `--module-path`, `--add-modules`, `--output`, `--launcher` và các tùy chọn image.
3. [Oracle Java 24 — `jmod` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jmod.html): JMOD là định dạng **compile/link**, không phải runtime; các chế độ `create`, `list`, `describe` và native resources.
4. [Oracle Java 24 — module `jdk.jlink`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jlink/module-summary.html): vai trò các công cụ `jlink`, `jmod`, `jimage` và lưu ý `jimage` chỉ có CLI, không có API `ToolProvider` tương ứng.
5. [Oracle Java 24 — `jdeps` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html): `--print-module-deps` hỗ trợ xác định tập module để dùng với `jlink`.
6. [Oracle Java 27 — `jlink` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): chức năng `jlink` hiện hành, thay đổi giá trị `--compress`, lưu ý đọc theo release.
7. [Eclipse Temurin — JDK 24 enables JEP 493](https://adoptium.net/en-GB/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled): ví dụ vendor **không kèm thư mục `jmods`**, nhận diện `Linking from run-time image enabled`, lỗi `jdk.jlink`/`ALL-MODULE-PATH` và cross-platform linking.
8. [Oracle Java 24 — Packaging Overview](https://docs.oracle.com/en/java/javase/24/jpackage/packaging-overview.html): phân biệt runtime image do `jlink` tạo với application image/installer do `jpackage` tạo.
9. [JEP 220 — Modular Run-Time Images](https://openjdk.org/jeps/220): nguồn gốc định dạng runtime image từ Java 9; chỉ dùng để hiểu nền tảng, không sao chép cách quản lý `rt.jar` đã lỗi thời.
