# Áp dụng module import cho nhiều module mà vẫn giữ ranh giới đóng gói

> **Lưu ý phiên bản (29/11/2026):** Trong **Java 24**, khai báo `import module M;` là **preview lần hai** ([JEP 494](https://openjdk.org/jeps/494)); từ **Java 25** nó đã trở thành **tính năng chính thức** ([JEP 511](https://openjdk.org/jeps/511)) và vẫn áp dụng trên các JDK mới hơn. Bài này dùng **JDK 25 LTS trở lên** cho phần thực hành. Thông tin về Java 24 được giữ lại để hiểu cách chuyển mã preview, không khuyến nghị chọn runtime Java 24 không LTS cho dự án mới hiện nay.

## 1. Bài toán và mục tiêu

Giả sử dịch vụ báo giá sử dụng hai thư viện: `demo.catalog` quản lý thông tin sản phẩm và `demo.pricing` tính giá. Ứng dụng `demo.app` cần các kiểu `Product`, `Quote`, `List` và `Gatherers`. Khi không dùng module import, mỗi file thường phải liệt kê từng kiểu theo package:

```java
import demo.catalog.api.Product;
import demo.pricing.api.Quote;
import java.util.List;
import java.util.stream.Gatherers;
```

Với Java 25 trở lên, có thể viết:

```java
import module demo.catalog;
import module demo.pricing;
import module java.base;
```

**Lợi ích:** ngắn gọn khi dùng nhiều kiểu từ các package mà một module xuất bản. **Ranh giới:** thao tác import chỉ đưa tên kiểu vào phạm vi của tệp nguồn; **không cấp thêm quyền truy cập, không sửa module descriptor và không tự nạp phụ thuộc**.

Sau bài học, bạn có thể phân biệt `import module` với `requires`, `exports` và `opens`; xây dựng ví dụ ba named module; chẩn đoán lỗi truy cập package nội bộ; giải quyết tên kiểu trùng nhau và chuyển ví dụ Java 24 preview sang JDK hiện hành.

## 2. Module import khác với module system như thế nào?

| Khai báo / tùy chọn | Nằm ở đâu? | Vai trò | Giới hạn |
|---|---|---|---|
| `import module demo.catalog;` | Trong **một** tệp nguồn `.java` | Cho phép dùng tên ngắn của các kiểu `public` có thể truy cập trong những package được module xuất bản, kể cả các module liên quan qua phụ thuộc `transitive`. | Không làm module trở nên readable, không mở package nội bộ. |
| `requires demo.catalog;` | `module-info.java` của module sử dụng | Cho module hiện tại **đọc** module phụ thuộc và tham gia quá trình module resolution. | Không nhập tự động tên ngắn của mọi kiểu trong file Java. |
| `requires transitive demo.catalog;` | `module-info.java` của module phụ thuộc trung gian | Cho module đọc module trung gian có thể **đọc thêm** module catalog. | Không biến package không export thành API công khai. |
| `exports demo.catalog.api;` | `module-info.java` của catalog | Công khai package chứa các kiểu `public` cho module khác. | Không công khai mọi package hoặc thành viên `private`. |
| `exports ... to demo.app;` | `module-info.java` của module cung cấp | **Qualified export** giới hạn package cho module được nêu. | Module không được nêu không được truy cập dù dùng module import. |
| `opens demo.catalog.internal to ...;` | `module-info.java` khi cần deep reflection | Mở package cho cơ chế phản chiếu phù hợp. | Không thay thế `exports` cho import và truy cập kiểu ở thời điểm biên dịch. |
| `--module-path` | Lệnh `java` / `javac` | Cung cấp vị trí module cho compiler/runtime. | Không tự thêm mọi module vào đồ thị root hoặc thay đổi quyền truy cập. |

Điều kiện để một file dùng một kiểu từ module khác bằng tên đơn là: **module chứa kiểu phải được đọc**, **package chứa kiểu phải được xuất phù hợp**, **quyền truy cập của kiểu/thành viên phải hợp lệ**, và **tên phải được đưa vào phạm vi** bằng module import, import thông thường hoặc khai báo khác theo quy tắc Java.

### Chính xác `import module M;` nhập những gì?

Theo [Java Language Specification 25, §7.5.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5), khai báo nhập **theo nhu cầu** (*on demand*) những kiểu cấp cao nhất `public` nằm trong:

1. Package mà module `M` **exports cho module chứa tệp nguồn**.
2. Package được xuất từ các module khác mà module hiện tại đọc **do quan hệ `requires transitive` phát sinh khi đọc `M`**.

Import có hiệu lực **trong chính compilation unit chứa nó**. Nếu `Main.java` có `import module demo.catalog;`, một file `Helper.java` khác thuộc cùng package vẫn phải tự khai báo import hoặc dùng tên đầy đủ.

```java
import module java.base;

public class BaseDemo {
    public static void main(String[] args) {
        List<String> names = List.of("Mai", "Lan");
        System.out.println(names);
    }
}
```

`List` thuộc `java.util`, package được `java.base` xuất. Các class Java thông thường mặc nhiên import `java.lang.*`, **không** mặc nhiên import mọi package từ `java.base`. Ngược lại, *compact source files* chính thức từ Java 25 có module import ngầm `java.base`; không nên nhầm quy tắc ấy với class thường.

## 3. Ví dụ ba module có ranh giới rõ ràng

### 3.1. Cấu trúc dự án

Kiểm tra máy đã dùng **JDK 25 trở lên**:

```bash
java -version
javac -version
```

Tạo thư mục `module-import-demo/` và bố trí các file:

```text
module-import-demo/
├── src/
│   ├── demo.catalog/
│   │   ├── module-info.java
│   │   └── demo/catalog/
│   │       ├── api/Product.java
│   │       └── internal/ProductRules.java
│   ├── demo.pricing/
│   │   ├── module-info.java
│   │   └── demo/pricing/api/Quote.java
│   └── demo.app/
│       ├── module-info.java
│       └── demo/app/Main.java
└── out/mods/                 # tạo lúc biên dịch
```

Mỗi thư mục nằm ngay dưới `src` có tên **trùng với tên named module** và chứa `module-info.java` riêng. Tên package tương ứng với các thư mục bên trong. Mọi lệnh sau đây chạy từ thư mục `module-import-demo/`.

### 3.2. `demo.catalog`: công khai model nhưng giữ kiểm tra nội bộ

**`src/demo.catalog/module-info.java`**

```java
module demo.catalog {
    exports demo.catalog.api;
}
```

**`src/demo.catalog/demo/catalog/api/Product.java`**

```java
package demo.catalog.api;

import demo.catalog.internal.ProductRules;

public record Product(String code, int quantity) {
    public Product {
        ProductRules.check(code, quantity);
    }
}
```

**`src/demo.catalog/demo/catalog/internal/ProductRules.java`**

```java
package demo.catalog.internal;

public final class ProductRules {
    private ProductRules() {}

    public static void check(String code, int quantity) {
        if (code == null || code.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid product");
        }
    }
}
```

`ProductRules` được khai báo `public` để code ở **các package khác trong cùng module** có thể gọi, nhưng package `demo.catalog.internal` không được export. Vì vậy, module bên ngoài **không thể truy cập `ProductRules`** bằng cách thêm `import module demo.catalog;` hoặc dùng tên đầy đủ. Đây là đặc tính đóng gói của JPMS, không phụ thuộc cách import.

### 3.3. `demo.pricing`: API báo giá độc lập

**`src/demo.pricing/module-info.java`**

```java
module demo.pricing {
    exports demo.pricing.api;
}
```

**`src/demo.pricing/demo/pricing/api/Quote.java`**

```java
package demo.pricing.api;

public record Quote(String code, long amount) {
    public static Quote of(String code, int quantity, long unitPrice) {
        return new Quote(code, Math.multiplyExact((long) quantity, unitPrice));
    }
}
```

Module báo giá không cần `requires demo.catalog` vì API đang nhận chuỗi và số, không trực tiếp sử dụng kiểu `Product`. Sự độc lập này giúp hai thư viện có thể thay đổi và kiểm thử riêng.

### 3.4. `demo.app`: dùng **nhiều module import** trong cùng file

**`src/demo.app/module-info.java`**

```java
module demo.app {
    requires demo.catalog;
    requires demo.pricing;
}
```

**`src/demo.app/demo/app/Main.java`**

```java
package demo.app;

import module demo.catalog;
import module demo.pricing;
import module java.base;

public final class Main {
    public static void main(String[] args) {
        List<Product> products = List.of(
                new Product("B01", 2),
                new Product("P02", 1),
                new Product("N03", 3));

        List<List<Product>> batches = products.stream()
                .gather(Gatherers.windowFixed(2))
                .toList();

        for (List<Product> batch : batches) {
            List<Quote> quotes = batch.stream()
                    .map(p -> Quote.of(p.code(), p.quantity(), 25_000L))
                    .toList();
            System.out.println(quotes);
        }
    }
}
```

Ba khai báo import đóng vai trò:

| Import | Những kiểu ngắn dùng trong file | Cơ sở truy cập |
|---|---|---|
| `import module demo.catalog;` | `Product` | `requires demo.catalog` cùng `exports demo.catalog.api` |
| `import module demo.pricing;` | `Quote` | `requires demo.pricing` cùng `exports demo.pricing.api` |
| `import module java.base;` | `List`, `Gatherers` | Mọi module mặc nhiên đọc `java.base`; các package này được export |

**Không cần `requires java.base;` trong module descriptor:** mọi module Java đều có quan hệ đọc ngầm với `java.base`. Nhưng file `Main.java` vẫn cần import nếu muốn dùng tên ngắn `List` và `Gatherers`.

`Gatherers.windowFixed(2)` là **API chính thức từ Java 24** ([JEP 485](https://openjdk.org/jeps/485)), vì thế ví dụ cũng cho thấy một ứng dụng JDK 25+ sử dụng được các khả năng Java 24 có giá trị hiện nay. Chuyển từ import kiểu sang module import **không tự kích hoạt** các cải tiến virtual threads, AOT, Class-File API hay mật mã hậu lượng tử: các khả năng đó có API, cấu hình và quy tắc kiểm thử riêng.

### 3.5. Biên dịch và chạy với JDK 25+

**PowerShell (Windows):**

```powershell
New-Item -ItemType Directory -Force out/mods | Out-Null
javac --release 25 --module-source-path src -d out/mods --module demo.catalog,demo.pricing,demo.app
java --module-path out/mods --module demo.app/demo.app.Main
```

**Bash (macOS/Linux):**

```bash
mkdir -p out/mods
javac --release 25 --module-source-path src -d out/mods --module demo.catalog,demo.pricing,demo.app
java --module-path out/mods --module demo.app/demo.app.Main
```

Kết quả dự kiến:

```text
[Quote[code=B01, amount=50000], Quote[code=P02, amount=25000]]
[Quote[code=N03, amount=75000]]
```

`--module-source-path src` giúp `javac` tìm từng module nguồn, còn `-d out/mods` tạo các thư mục module đã biên dịch. Lệnh chạy dùng `--module-path out/mods` để runtime tìm thấy chúng. Với `--release 25`, mã đích dùng tính năng **đã chuẩn hóa trong Java 25**, không cần `--enable-preview`. Runtime phải hỗ trợ bytecode Java 25 (ít nhất Java 25), còn JDK biên dịch có thể mới hơn nếu vẫn hỗ trợ `--release 25`.

## 4. Những cách sửa code làm mất ranh giới API

### 4.1. Thử truy cập package nội bộ

Nếu thêm vào `Main.java`:

```java
// Ví dụ sai: đừng thêm vào Main.java của bản chạy đúng.
import demo.catalog.internal.ProductRules;
```

compiler sẽ báo package không visible / không được export cho `demo.app`. Đổi thành `demo.catalog.internal.ProductRules` ở chỗ gọi cũng thất bại. Dòng `import module demo.catalog;` không mở được package nội bộ.

### 4.2. Thử bỏ `requires`

Nếu xóa `requires demo.catalog;` khỏi `demo.app/module-info.java` nhưng vẫn để `import module demo.catalog;` trong `Main.java`, module `demo.app` không còn **đọc được** `demo.catalog`. Tùy bản compiler, lỗi có thể nhắc module không readable hoặc package không visible. Phải sửa **module descriptor**, không phải tăng số lượng import.

### 4.3. Qualified export giới hạn đối tượng sử dụng

Nếu descriptor catalog được sửa theo cách sau:

```java
module demo.catalog {
    exports demo.catalog.api to demo.pricing;
}
```

thì chỉ `demo.pricing` được import những kiểu `public` từ package API đó; `demo.app` không còn được phép dùng `Product`. Điều này đúng ngay cả khi ứng dụng đã khai báo `requires demo.catalog;`. Nếu muốn cả hai module sử dụng API, cần thiết kế danh sách nhận export tương ứng, hoặc giữ `exports demo.catalog.api;` như ví dụ ban đầu.

### 4.4. `opens` không thay `exports`

`opens` chủ yếu điều khiển quyền reflective access trong runtime, thường liên quan đến framework đọc/ghi thành viên bằng reflection. Nó không làm các kiểu trong package đó trở thành public API để mã Java module khác import ở lúc biên dịch. Không dùng `--add-exports` hoặc `--add-opens` làm cách mặc định để vượt qua thiết kế module: giải pháp bền vững là cung cấp API có chủ đích.

## 5. `requires transitive` và phạm vi import mở rộng

Giả sử trong một phiên bản tương lai, `demo.pricing` có API công khai trực tiếp nhận hoặc trả về kiểu `Product` từ `demo.catalog`. Khi đó, module báo giá có thể khai báo:

```java
module demo.pricing {
    requires transitive demo.catalog;
    exports demo.pricing.api;
}
```

Một ứng dụng chỉ có `requires demo.pricing;` vẫn có thể **đọc** `demo.catalog` nhờ quan hệ `requires transitive`. Khai báo `import module demo.pricing;` có thể import các kiểu từ những package mà `demo.catalog` export cho ứng dụng, vì catalog được đọc do quan hệ transitive này.

Điều này **không** có nghĩa module pricing “xuất lại” một package nội bộ chưa được catalog export. Package `demo.catalog.internal` vẫn bị đóng. Cũng không nên gắn `transitive` vào mọi dependency để rút bớt một dòng `import`; nó phù hợp khi API công khai của thư viện có phụ thuộc mà người dùng API cần đọc.

| Loại phụ thuộc | Ứng dụng đọc được catalog khi chỉ `requires demo.pricing`? | Lúc nào dùng |
|---|---|---|
| Pricing chỉ `requires demo.catalog;` | **Không** chỉ vì pricing đã đọc catalog | Phụ thuộc chỉ phục vụ triển khai nội bộ pricing |
| Pricing `requires transitive demo.catalog;` | **Có**, thông qua quan hệ đọc chuyển tiếp | API công khai pricing có kiểu/dịch vụ từ catalog mà client cần truy cập |

## 6. Nhiều module import và xung đột tên kiểu

`import module` nhập theo nhu cầu các kiểu từ **nhiều package**, nên khi có hai kiểu cùng tên đơn, compiler có thể báo **ambiguous reference**. Ví dụ lịch sử dễ hình dung là `List` trong `java.util` (thuộc `java.base`) và `java.awt` (thuộc `java.desktop`); ví dụ này chỉ minh họa tên trùng, không khuyến nghị sử dụng AWT để xây ứng dụng mới.

Có ba cách xử lý hiện hành:

1. **Ưu tiên single-type import:** `import java.util.List;` để chọn chính xác kiểu mong muốn; khai báo này ưu tiên hơn kiểu cùng tên chỉ đến từ module import.
2. **Dùng tên đủ package:** `java.util.List<String>` tại vị trí thực sự dễ gây nhầm lẫn.
3. **Giảm import quá rộng:** nếu chỉ dùng một vài kiểu, nhập trực tiếp từng kiểu hoặc package thay vì import cả module lớn.

```java
import module java.base;
import module java.desktop;
import java.util.List; // chọn kiểu List của collection API

public class ChooseType {
    List<String> codes = List.of("B01", "P02");
}
```

JLS từ Java 24 second preview đã quy định **type-import-on-demand** như `import java.util.*;` có thể shadow module import trong trường hợp tương ứng. Tuy nhiên, khi hai module có nhiều kiểu trùng tên, `import package.Type;` dễ kiểm tra hơn. Lỗi mơ hồ về tên kiểu **không liên quan** quyền `exports` hay `opens`, nên không giải quyết bằng cờ nới quyền truy cập module.

## 7. Classpath, module path và những lưu ý khi tích hợp thư viện

**Có thể dùng module import trong source file không thuộc named module.** Ví dụ một file nguồn chạy trong unnamed module trên classpath ở JDK 25+:

```java
// File Inspect.java; chạy bằng java Inspect.java
import module java.base;

class Inspect {
    public static void main(String[] args) {
        List<Integer> numbers = List.of(2, 4, 6);
        System.out.println(numbers);
    }
}
```

Nhưng khi muốn dùng **named module tùy chỉnh** nằm trên module path từ ứng dụng classpath, chỉ chép `import module demo.catalog;` chưa chắc đủ. Cần để module trở nên observable/resolved, có thể phải cấu hình `--module-path` và `--add-modules` đúng module gốc. Với named module thật, sử dụng descriptor và `requires` như ví dụ mục 3.

Các tình huống cần biết:

- `import module java.se;` nhập rộng các API Java SE nhờ các phụ thuộc transitive của module tổng hợp `java.se`, kể cả `java.base`. Trong unnamed module, `java.se` không phải lúc nào nằm trong tập root mặc định; có thể cần `--add-modules java.se`. Chỉ nên dùng khi thực sự cần import rộng vì tăng nguy cơ trùng tên kiểu.
- **Automatic modules:** một JAR thông thường đặt trên module path có thể trở thành automatic module; tên đến từ `Automatic-Module-Name` trong manifest hoặc suy từ tên file JAR. Trước khi viết `requires` hoặc `import module` theo tên ấy, kiểm tra `jar --describe-module --file ten.jar`. Tên suy từ file có thể không ổn định khi nâng thư viện.
- **Unnamed module trên classpath:** named module thông thường không thể khai báo `requires` đối với unnamed module. Muốn module hóa dần, cần lựa chọn thư viện và cách đóng gói tương thích với JPMS.
- **Split packages:** xung đột package giữa các named modules trong đồ thị đọc có thể làm module resolution thất bại; thêm `import module` không thể chữa lỗi tổ chức này.
- **Maven/Gradle:** dự án thật nên cho build tool quản lý module path, classpath, dependency và đầu ra, rồi xác nhận các cấu hình compile/test/run. Các lệnh `javac` trong bài nhằm giải thích cơ chế.

## 8. Chẩn đoán và kiểm thử trên JDK đang được hỗ trợ

Sau khi build ví dụ ba module trong mục 3, có thể chạy:

```bash
# Kiểm tra tính hợp lệ của module path
java --module-path out/mods --validate-modules

# Quan sát quá trình module resolution khi khởi chạy
java --show-module-resolution --module-path out/mods --module demo.app/demo.app.Main

# Xem descriptor module ứng dụng
java --module-path out/mods --describe-module demo.app
```

| Lỗi / biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `import module` bị báo lỗi cú pháp | JDK cũ, hoặc còn sử dụng chế độ preview Java 24 không đúng | Biên dịch trên JDK 25+ với `--release 25`; nếu kiểm thử riêng JDK 24 thì cần đúng phiên bản JDK và bật preview. |
| `module ... not found` | Sai tên module hoặc thiếu đường dẫn nguồn / module path | Kiểm tra `module-info.java`, `src/<module>`, `out/mods/<module>` và lệnh build/run. |
| Module không readable | Thiếu `requires` hoặc chuỗi `requires transitive` phù hợp | Sửa descriptor của module tiêu thụ, không dựa vào `import module`. |
| Package không visible | Không được `exports` hoặc qualified export không gồm client | Thiết kế API public phù hợp; giữ package internal thực sự nội bộ. |
| `cannot find symbol: Product` | File thiếu import, gõ sai kiểu/package hoặc lỗi quyền module | Kiểm tra từng compilation unit, import và descriptor. |
| `reference to List is ambiguous` | Hai module import cung cấp kiểu cùng tên đơn | Dùng `import java.util.List;` hay tên đầy đủ. |
| `UnsupportedClassVersionError` | Runtime thấp hơn bản bytecode đã tạo | Chạy ví dụ `--release 25` bằng JVM Java 25 trở lên. |

**Kiểm tra theo phiên bản:**

- **JDK 24:** `import module` là preview theo JEP 494. Khi *thật sự phải* thử trên JDK 24, biên dịch **trên chính JDK 24** với `javac --enable-preview --release 24 ...` và chạy với `java --enable-preview ...`. Không coi mã preview là API/cú pháp được bảo đảm ổn định ở các JDK khác.
- **JDK 25, 26, 27:** cú pháp đã chính thức; với ví dụ hiện tại dùng `javac --release 25 ...` và `java ...`, **không cần** `--enable-preview`. Nếu JDK biên dịch là 27, `--release 25` vẫn nhắm API và bytecode Java 25.
- **Dự án cần hỗ trợ Java 21 LTS:** thay module import bằng import kiểu/package có sẵn ở Java 21 và biên dịch `--release 21`. Ngoài cú pháp, phải thay cả `Gatherers.windowFixed` vì API Gatherers chỉ chính thức từ Java 24.

Trong CI, kiểm thử trên runtime tối thiểu mà sản phẩm hỗ trợ; xác minh khả năng tích hợp và chính sách bản vá của nhà cung cấp JDK. Dùng `jdeps`, `jar --describe-module` cùng các test tích hợp để phát hiện phụ thuộc chưa khai báo, reflection và service loading không tương thích.

## 9. Bài tập tự kiểm tra

1. Xóa `requires demo.catalog;` khỏi descriptor ứng dụng nhưng giữ `import module demo.catalog;` trong `Main.java`. Tại sao không biên dịch?
2. Lớp `ProductRules` đã `public`; vì sao `demo.app` vẫn không được truy cập nó bằng tên đầy đủ?
3. Vì sao `Main.java` cần `import module java.base;` cho `List` và `Gatherers`, dù `module demo.app` không cần khai báo `requires java.base;`?
4. Nếu pricing thay đổi public API để nhận `Product`, trong trường hợp nào `requires transitive demo.catalog;` là hợp lý?
5. Nếu hai module cung cấp hai kiểu tên `Result`, bạn chọn `import module` hay `import package.Result;` để mã dễ đọc và không mơ hồ?
6. Chuyển `Main.java` thành dạng tương thích Java 21: thay module import bằng các import tường minh và thay Gatherers bằng một cách gom nhóm phù hợp với Java 21.

## 10. Tài liệu chính thức

- [Oracle — Module Import Declarations (Java 25)](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): cú pháp chính thức, import theo nhu cầu và giải quyết tên trùng.
- [Java Language Specification 25, §7.5.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): quy tắc đọc module, package export, phụ thuộc transitive và phạm vi import.
- [Oracle — Module Import Declarations (Java 27)](https://docs.oracle.com/en/java/javase/27/language/module-import-declarations.html): đối chiếu khả năng còn áp dụng trên phiên bản hiện hành.
- [OpenJDK JEP 494 — Second Preview](https://openjdk.org/jeps/494): bối cảnh Java 24, **không** dùng làm hướng dẫn triển khai preview cho dự án mới.
- [OpenJDK JEP 511 — Final](https://openjdk.org/jeps/511): tính năng chính thức từ Java 25.
- [Oracle — javac (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--module-source-path`, `--module`, `--release` và module path.
- [OpenJDK JEP 261 — Module System](https://openjdk.org/jeps/261): cách khai báo và áp dụng ranh giới module.
- [OpenJDK JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): API stream ổn định từ Java 24, dùng trong ví dụ nhưng độc lập với module import.

**Ghi nhớ:** `import module` **giảm số khai báo import** khi một file dùng nhiều module; ranh giới đóng gói vẫn được quyết định bởi `requires`, `exports`, quyền Java và cấu hình module runtime. Trên **JDK 25 trở lên**, dùng tính năng chính thức và kiểm thử theo phiên bản JDK thực tế đang được duy trì.
