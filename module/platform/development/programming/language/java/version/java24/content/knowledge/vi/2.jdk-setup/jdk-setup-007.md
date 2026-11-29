# Tổ chức ví dụ theo classpath và module path

> **Phạm vi bài học:** Tổ chức, biên dịch, đóng gói và chạy ví dụ Java trong môi trường JDK 24 trở lên. Các cơ chế **classpath** và **Java Platform Module System (JPMS)** vẫn được hỗ trợ trong JDK hiện hành. Ví dụ dùng `Stream Gatherers`, API đã trở thành **chính thức từ Java 24**; hướng dẫn thực thi ưu tiên **JDK 25 LTS** hoặc JDK mới hơn còn được hỗ trợ. Java 24 là bản không LTS và không nên được chọn làm runtime mới cho production chỉ để chạy các ví dụ này.

## 1. Mục tiêu và nguyên tắc tổ chức

Sau bài này, người học có thể:

1. Chọn đúng `--class-path` (`-cp`) hoặc `--module-path` (`-p`) khi biên dịch/chạy một dự án.
2. Đặt file `.java`, `module-info.java`, `.class` và `.jar` vào các thư mục rõ ràng, không trộn đầu ra build với mã nguồn.
3. Biên dịch và chạy **cùng một logic** theo hai mô hình: ứng dụng không module và ứng dụng có named module.
4. Nhận diện sai sót về đường dẫn, `requires`/`exports`, module resolution và mức phiên bản JDK.

Mô hình cần nắm:

| Nội dung | Classpath | Module path |
|---|---|---|
| Khối tổ chức chính | Package và class | **Named module**, bên trong vẫn có package và class |
| Cách khai báo phụ thuộc giữa những khối mã của ứng dụng | Không có `module-info.java`; runtime tìm class trên danh sách đường dẫn | Dùng `module-info.java`, `requires` và `exports` để mô tả quan hệ module |
| Vị trí mã đã biên dịch | Thư mục gốc chứa cây package hoặc JAR thông thường | Thư mục module đã biên dịch (*exploded module*) hoặc modular JAR |
| Tùy chọn biên dịch | `javac -d ...`, có thể thêm `-cp ...` | `javac --module-source-path ... -d ... --module ...`; hoặc biên dịch từng module với `-p` |
| Tùy chọn chạy | `java -cp <đường-dẫn> package.Main` | `java -p <đường-dẫn> -m module/package.Main` |
| Mức đóng gói và kiểm soát | Các class ứng dụng nằm trong **unnamed module** | Module có tên, các phụ thuộc được giải quyết và các package được xuất ra theo khai báo |

**Classpath không phải cơ chế lỗi thời:** nhiều ứng dụng, framework và thư viện hiện nay vẫn sử dụng nó hợp lệ. **Module path cũng không tự động tốt hơn trong mọi dự án:** nó hữu ích khi cần biểu diễn rõ phụ thuộc giữa các phần ứng dụng và kiểm soát API công khai. Chọn một mô hình nhất quán cho mỗi ví dụ để dễ học và chẩn đoán lỗi.

## 2. Chuẩn bị JDK và thư mục làm việc

Kiểm tra JDK dùng cho cả trình biên dịch và runtime:

```bash
java -version
javac -version
jar --version
```

**Mốc phiên bản của ví dụ:** mọi lệnh `javac` bên dưới dùng `--release 25`, vì vậy cần **JDK 25 trở lên để biên dịch** và **runtime Java 25 trở lên để chạy**. Nếu cần kiểm thử khả năng chạy trên Java 24 trong môi trường được kiểm soát, có thể đổi thành `--release 24` và dùng JDK 24 trở lên; lựa chọn đó không thay thế yêu cầu cập nhật bảo mật cho production. API `Gatherers.windowFixed(...)` không cần `--enable-preview` trên JDK 24+.

Đặt hai ví dụ độc lập dưới một thư mục bài thực hành tùy chọn, chẳng hạn `java-path-examples/`:

```text
java-path-examples/
├── classpath-demo/
│   ├── src/                 # source của ví dụ không module
│   └── out/                 # được tạo khi biên dịch
└── module-demo/
    ├── src/                 # source của các named module
    └── out/                 # được tạo khi biên dịch
```

Tất cả đường dẫn trong phần `classpath-demo` được tính từ thư mục `classpath-demo/`; tương tự, phần `module-demo` bắt đầu từ `module-demo/`. Trên Windows, có thể dùng PowerShell; trên macOS/Linux, dùng Bash. Mã Java và hầu hết tham số `java`/`javac` giống nhau giữa các hệ điều hành; dấu **phân cách nhiều phần tử đường dẫn** thì khác.

## 3. Ví dụ A — tổ chức theo classpath

### 3.1. Cây thư mục nguồn

```text
classpath-demo/
├── src/
│   └── com/example/
│       ├── shared/Batcher.java
│       └── cli/Main.java
└── out/
    └── classes/              # tạo sau khi biên dịch
```

Tên thư mục trong `src` khớp tên package, giúp IDE, build tool và công cụ dòng lệnh cùng hiểu một cấu trúc. **Không** đặt file `.class` trở lại thư mục `src`.

File `src/com/example/shared/Batcher.java`:

```java
package com.example.shared;

import java.util.List;
import java.util.stream.Gatherers;

public final class Batcher {
    private Batcher() {}

    public static List<List<String>> groupPairs(List<String> values) {
        return values.stream()
                .gather(Gatherers.windowFixed(2))
                .toList();
    }
}
```

File `src/com/example/cli/Main.java`:

```java
package com.example.cli;

import com.example.shared.Batcher;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        System.out.println(Batcher.groupPairs(List.of("A", "B", "C")));
    }
}
```

`Batcher` sử dụng `Gatherers.windowFixed(2)` để gom các phần tử thành nhóm hai phần tử. Kết quả mong đợi trong cả hai mô hình là:

```text
[[A, B], [C]]
```

### 3.2. Biên dịch và chạy

**PowerShell (Windows)** — chạy trong `classpath-demo/`:

```powershell
New-Item -ItemType Directory -Force out/classes | Out-Null
javac --release 25 -d out/classes src/com/example/shared/Batcher.java src/com/example/cli/Main.java
java --class-path out/classes com.example.cli.Main
```

**Bash (macOS/Linux)** — chạy trong `classpath-demo/`:

```bash
mkdir -p out/classes
javac --release 25 -d out/classes src/com/example/shared/Batcher.java src/com/example/cli/Main.java
java --class-path out/classes com.example.cli.Main
```

Sau khi biên dịch, cây đầu ra có dạng:

```text
out/classes/
└── com/example/
    ├── shared/Batcher.class
    └── cli/Main.class
```

`-d out/classes` xác định **thư mục gốc chứa cây package**. Với `-cp out/classes`, JVM có thể tìm `com.example.cli.Main` tại `out/classes/com/example/cli/Main.class`. Truyền nhầm `-cp out/classes/com/example/cli` làm mất thư mục gốc package và gây lỗi không tìm thấy main class.

### 3.3. Classpath khi có thư viện JAR

Giả sử kết quả đóng gói ứng dụng nằm ở `dist/app.jar` và các thư viện phụ thuộc trực tiếp nằm trong `libs/`:

```text
classpath-demo/
├── dist/app.jar
└── libs/
    ├── alpha.jar
    └── beta.jar
```

Có thể tạo JAR từ ví dụ này bằng các lệnh sau sau khi biên dịch:

```powershell
# PowerShell
New-Item -ItemType Directory -Force dist | Out-Null
jar --create --file dist/app.jar -C out/classes .
java -cp "dist/app.jar;libs/*" com.example.cli.Main
```

```bash
# Bash
mkdir -p dist
jar --create --file dist/app.jar -C out/classes .
java -cp 'dist/app.jar:libs/*' com.example.cli.Main
```

Trong ví dụ thuần JDK này, `libs/` có thể **không tồn tại** và `app.jar` vẫn đủ để chạy; đoạn `libs/*` minh họa cách khai báo JAR phụ thuộc khi ứng dụng thực sự có chúng. Quy tắc quan trọng:

- Windows phân cách các mục classpath bằng **`;`**, macOS/Linux bằng **`:`**; dấu `*` ở `libs/*` là wildcard chọn các JAR trực tiếp trong thư mục, không quét đệ quy thư mục con. Đặt chuỗi trong dấu nháy để tránh shell tự diễn giải ký tự đặc biệt.
- Khi đã chỉ định `-cp`, thư mục hiện tại **không tự được thêm vào** trừ khi bạn liệt kê `.` rõ ràng. Đặt đường dẫn thư viện cần ở **cả compile và runtime**; nếu thiếu ở runtime, chương trình vẫn có thể biên dịch nhưng lỗi khi nạp class.
- Nếu muốn chạy `java -jar dist/app.jar`, phải tạo `Main-Class` phù hợp trong manifest, đồng thời bố trí phụ thuộc theo cơ chế `java -jar`. Lệnh `java -cp ... package.Main` ở trên không yêu cầu `Main-Class`.

## 4. Ví dụ B — tổ chức theo module path

JPMS dùng các file `module-info.java` để đặt tên module và mô tả các ranh giới phụ thuộc. **Package vẫn cần có trong module**; `module-info.java` bổ sung quan hệ giữa các nhóm package, không thay thế cấu trúc package.

### 4.1. Cây thư mục và khai báo module

```text
module-demo/
├── src/
│   ├── com.example.shared/
│   │   ├── module-info.java
│   │   └── com/example/shared/Batcher.java
│   └── com.example.cli/
│       ├── module-info.java
│       └── com/example/cli/Main.java
└── out/
    └── mods/                 # mỗi module có thư mục con sau khi biên dịch
```

Hai file `Batcher.java` và `Main.java` có **nội dung giống hệt** phần classpath ở trên; đặt bản sao của chúng vào hai vị trí tương ứng trong cây `module-demo/src/`. Không cần sửa `package` hoặc `import`.

File `src/com.example.shared/module-info.java`:

```java
module com.example.shared {
    exports com.example.shared;
}
```

File `src/com.example.cli/module-info.java`:

```java
module com.example.cli {
    requires com.example.shared;
}
```

Giải thích các dòng:

- `module com.example.shared`: định danh module chia sẻ; tên module nằm ngoài tên package dù ở đây cùng dùng `com.example.shared` cho dễ nhớ.
- `exports com.example.shared`: cho phép module khác truy cập các **kiểu public** trong package này (không tự công khai kiểu `private` hay package-private).
- `requires com.example.shared`: khai báo module chạy CLI cần đọc module chia sẻ. Nếu bỏ `requires`, việc import `Batcher` từ module bên kia sẽ bị từ chối lúc biên dịch; nếu bỏ `exports`, package vẫn không thể truy cập từ module CLI.
- Không cần `exports com.example.cli` chỉ để launcher gọi `Main` bằng `-m`.

### 4.2. Biên dịch nhiều module và chạy

**PowerShell (Windows)** — chạy trong `module-demo/`:

```powershell
New-Item -ItemType Directory -Force out/mods | Out-Null
javac --release 25 --module-source-path src -d out/mods --module com.example.shared,com.example.cli
java --module-path out/mods --module com.example.cli/com.example.cli.Main
```

**Bash (macOS/Linux)** — chạy trong `module-demo/`:

```bash
mkdir -p out/mods
javac --release 25 --module-source-path src -d out/mods --module com.example.shared,com.example.cli
java --module-path out/mods --module com.example.cli/com.example.cli.Main
```

`--module-source-path src` chỉ tới **thư mục cha của các module nguồn**. `--module` ở lệnh `javac` là danh sách module nguồn cần biên dịch; `-m`/`--module` ở lệnh `java` là module khởi chạy (và có thể kèm tên lớp main sau `/`).

Đầu ra của lệnh biên dịch:

```text
out/mods/
├── com.example.shared/
│   ├── module-info.class
│   └── com/example/shared/Batcher.class
└── com.example.cli/
    ├── module-info.class
    └── com/example/cli/Main.class
```

Chú ý: với **exploded modules**, `--module-path out/mods` chỉ vào **thư mục chứa các thư mục module**, chứ không trỏ vào thư mục package `com/example/cli`. Kết quả chạy vẫn là `[[A, B], [C]]`.

### 4.3. Đóng gói modular JAR

Sau khi tạo `out/mods`, có thể đóng gói mỗi module thành một JAR riêng:

```powershell
# PowerShell; chạy trong module-demo/
New-Item -ItemType Directory -Force dist | Out-Null
jar --create --file dist/shared.jar -C out/mods/com.example.shared .
jar --create --file dist/cli.jar -C out/mods/com.example.cli .
java --module-path dist --module com.example.cli/com.example.cli.Main
jar --describe-module --file dist/shared.jar
```

```bash
# Bash; chạy trong module-demo/
mkdir -p dist
jar --create --file dist/shared.jar -C out/mods/com.example.shared .
jar --create --file dist/cli.jar -C out/mods/com.example.cli .
java --module-path dist --module com.example.cli/com.example.cli.Main
jar --describe-module --file dist/shared.jar
```

`dist` chứa hai modular JAR; mỗi JAR có `module-info.class`. Tên **module** khi chạy là `com.example.cli`, lấy từ descriptor; tên file `cli.jar` không thay thế tên module.

## 5. Phối hợp dependency giữa classpath và module path

Trong dự án lớn có thể có thư viện ở cả hai phía. Tuy nhiên, cần biết rõ mỗi thư viện đang được nạp vào đâu:

| Thư viện/ứng dụng | Đặt ở đâu? | Điều cần kiểm tra |
|---|---|---|
| Ứng dụng không có `module-info.java` | Classpath | Các JAR phụ thuộc phải được khai báo đủ lúc biên dịch và chạy. |
| Module có `module-info.class` | Module path | Tên module, các `requires`, package `exports`, và kết quả module resolution. |
| JAR thường chưa modular hóa nhưng được đưa lên module path | Trở thành **automatic module** nếu JAR phù hợp quy tắc module path | Tên module có thể lấy từ manifest `Automatic-Module-Name` hoặc suy từ tên JAR; cần kiểm tra để tránh thay đổi ngoài ý muốn. |
| Thư viện cùng chứa package trùng tên | Cần xem lại bố cục | Các **split package** giữa named module có thể khiến module resolution thất bại. |
| Framework dùng reflection vào thành phần nội bộ | Tùy mô hình, thường cần cấu hình rõ | Với named module, `exports` dành cho truy cập API bình thường; quyền reflective access có thể cần `opens` hoặc cấu hình module phù hợp. |

Một named module khai báo tường minh **không thể đơn giản viết `requires` để phụ thuộc vào unnamed module** chứa thư viện trên classpath. Automatic module có thể giúp chuyển tiếp thư viện JAR sang module path, nhưng không nên mặc định coi mọi JAR tự động thành module có tên ổn định. Với hệ thống cần chuyển đổi từng bước, hãy xác định thư viện đã hỗ trợ JPMS đến đâu và chọn cách đóng gói theo khả năng thực tế của dependency.

Ví dụ kiểm tra JAR được xem là module nào:

```bash
jar --describe-module --file path/to/library.jar
```

Nếu ứng dụng classpath muốn sử dụng một **named module ngoài tập module được tự động resolve**, việc chỉ thêm JAR vào `-p` có thể chưa đủ; cần khai báo root phù hợp với `--add-modules` và kiểm thử cấu hình thực tế. Đây là lý do nên lưu riêng danh sách dependency của từng ví dụ.

## 6. Những lệnh kiểm tra hữu ích và lỗi thường gặp

Các lệnh dành cho ví dụ module, chạy trong `module-demo/` sau khi biên dịch:

```bash
# Xác thực các module có thể quan sát và phát hiện một số xung đột:
java --module-path out/mods --validate-modules

# Xem các module được chọn khi khởi chạy (thông tin chẩn đoán khá dài):
java --show-module-resolution --module-path out/mods --module com.example.cli/com.example.cli.Main

# Xem descriptor của module đã biên dịch:
java --module-path out/mods --describe-module com.example.cli
```

| Dấu hiệu | Nguyên nhân điển hình | Cách xử lý |
|---|---|---|
| `Could not find or load main class` | `-cp` không chỉ tới **gốc package**, hoặc sai tên class đủ package | Kiểm tra `out/classes/com/example/cli/Main.class`; dùng `-cp out/classes com.example.cli.Main`. |
| `NoClassDefFoundError` | Có dependency khi compile nhưng thiếu lúc chạy, hoặc các JAR không đúng phiên bản | So sánh compile classpath/runtime classpath và cây dependency. |
| `Module ... not found` | Thiếu module trên module path, hoặc sai tên trong `requires`/lệnh `-m` | Kiểm tra các thư mục trong `out/mods`, descriptor và `jar --describe-module`. |
| `package ... is not visible` | Module chưa `requires` đúng module hoặc package không được `exports` | Bổ sung quan hệ/module API được công khai, không dựa vào mở toàn bộ package để né lỗi. |
| Lỗi `split package` hoặc trùng module | Các dependency có package/tên module xung đột | Loại bỏ bản JAR trùng, đổi cách chia module hay lựa chọn dependency phù hợp. |
| `UnsupportedClassVersionError` | Bytecode biên dịch bằng JDK đích mới hơn runtime | Đồng bộ JDK build/runtime; đặt `--release` theo phiên bản runtime tối thiểu được hỗ trợ. |
| Framework bị lỗi reflective access | Chưa khai báo quyền `opens` hoặc cấu hình module liên quan | Chỉ mở package cần thiết cho framework đã xác minh, tránh mở rộng không kiểm soát. |

**Chẩn đoán theo thứ tự:** xác minh `java -version`/`javac -version` → kiểm tra thư mục đầu ra → kiểm tra command line và tên class/module → kiểm tra toàn bộ dependency → kiểm tra `requires`, `exports`, `opens` → thử test tích hợp trên JDK triển khai. Không nên giải quyết mọi lỗi bằng các tùy chọn bỏ kiểm tra encapsulation của JPMS.

## 7. Đưa cách tổ chức vào dự án thực tế

Khi dùng Maven hoặc Gradle, nên cho **build tool quản lý classpath/module path và thư mục `target/`/`build/`**; các lệnh `javac` thủ công trong bài chủ yếu phục vụ việc nhìn rõ cơ chế. Một module ứng dụng thường đặt `module-info.java` tại gốc `src/main/java/`, còn package ở các thư mục con. Với ứng dụng gồm nhiều module, hãy tách module thành các project/component riêng, mỗi module có descriptor của chính nó, rồi kiểm chứng thiết lập compile/test/runtime của build tool.

Quy tắc đề xuất cho bài thực hành Java 24 và JDK mới hơn:

1. **Mỗi ví dụ có thư mục riêng** và hướng dẫn chính xác phiên bản JDK, lệnh build/run, kết quả mong đợi.
2. **Tách nguồn, thư viện và output:** `src/`, `libs/` (nếu cần), `out/` hoặc thư mục build do công cụ tạo; không đưa output đã biên dịch trở lại nguồn.
3. **Giữ ranh giới phiên bản rõ ràng:** API đã chính thức như `Gatherers` (Java 24+) có thể dùng ở cả hai mô hình đường dẫn; API preview/incubator hoặc cờ JVM phụ thuộc bản JDK cần được kiểm tra theo JDK đích. Không thêm `--enable-preview` một cách mặc định.
4. **Test trên JDK còn được hỗ trợ:** ví dụ này dùng `--release 25` và nên chạy trong CI với phiên bản tối thiểu Java 25 cùng một bản mới hơn nếu sản phẩm cần hỗ trợ đa phiên bản. Java 24 chỉ nên là mục tiêu kiểm thử tương thích khi có lý do cụ thể.
5. **Chọn classpath hoặc module path theo nhu cầu module hóa thực tế:** ưu tiên tính tương thích với thư viện, khả năng kiểm thử, cấu trúc rõ và chính sách cập nhật JDK. Các khả năng như Class-File API, cải tiến virtual threads, AOT hay thuật toán mật mã hậu lượng tử phụ thuộc **API/runtime và cấu hình sử dụng**, không được bật chỉ bằng cách chuyển `-cp` thành `-p`.

### Câu hỏi tự kiểm tra

1. Vì sao `java -cp out/classes/com/example/cli com.example.cli.Main` sai khi class được biên dịch vào `out/classes/com/example/cli/Main.class`?
2. Khi ứng dụng module `com.example.cli` import `com.example.shared.Batcher`, cần khai báo gì ở **hai** file `module-info.java`?
3. Nếu `library.jar` không có `module-info.class`, điều gì khác nhau giữa đặt nó trên classpath và module path? Vì sao nên kiểm tra tên automatic module?
4. Nếu compile bằng `--release 25` rồi chạy trên JDK 24, lỗi tương thích nào có thể xuất hiện? Khi nào nên đặt `--release 24` và cần cân nhắc gì về vòng đời hỗ trợ?

## 8. Nguồn chính thức để đối chiếu khi nâng JDK

- [Oracle JDK 27 — `javac` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `-cp`, `--module-source-path`, `--module-path`, `--module`, `--release` và quy tắc tìm file nguồn/module.
- [Oracle JDK 27 — `java` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): classpath, module path, module launcher, `--validate-modules`, `--show-module-resolution`.
- [Oracle JDK 25 — Class `Gatherers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html): API `Gatherers` có từ **Java 24**, ví dụ chính thức của `windowFixed`.
- [OpenJDK JEP 261 — Module System](https://openjdk.org/jeps/261): cấu trúc module, tính đọc được của module, API được export và cách tương tác với unnamed/automatic module.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): kiểm tra hiện trạng hỗ trợ Java 24 không LTS, Java 25 LTS và các bản sau tại thời điểm quyết định triển khai.

**Ghi nhớ:** **classpath** nhóm class theo gốc package, còn **module path** nhóm mã theo named module và các descriptor. Cả hai đều là cơ chế đang có giá trị; cấu trúc thư mục, đường dẫn compile/run, phiên bản bytecode và dependency phải thống nhất để ví dụ hoạt động đáng tin cậy.
