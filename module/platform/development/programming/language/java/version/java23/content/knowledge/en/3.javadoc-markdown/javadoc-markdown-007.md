# Liên kết tới kiểu, trường, phương thức, package và module

> **Chương:** Javadoc Markdown · **Module:** `JAVA_VERSION_JAVA23` · **Cập nhật:** 29/11/2026.  
> Bài học hướng dẫn viết **liên kết API thực sự được `javadoc` phân giải** trong documentation comments dạng `///`: trỏ tới **class/interface/record**, **field/enum constant**, **constructor/method**, **package** và **module**, kể cả trường hợp overload, array parameters, tên đơn/đầy đủ và API ở module khác. Cú pháp này được giới thiệu chính thức trong **JDK 23 — JEP 467** và **vẫn áp dụng trên JDK 24–27**. Ví dụ chủ yếu theo **standard doclet** hiện hành; không dùng các thư viện Markdown thay thế để suy đoán cơ chế Java symbol resolution.

## 1. Tại sao liên kết API trong Javadoc Markdown khác Markdown thông thường?

Trong file README.md, `[List]` thường chỉ là văn bản hoặc một reference link cần định nghĩa đích. Trong **Javadoc Markdown comment** (các dòng `///`), `javadoc` có một phần mở rộng quan trọng: nếu nhãn nằm trong dấu ngoặc vuông **khớp cú pháp tham chiếu một phần tử Java** và không có định nghĩa Markdown reference link tương ứng, standard doclet có thể **tự phân giải thành hyperlink tới tài liệu API đó**.

Ví dụ:

```java
import java.util.List;

/// Trả về danh sách dùng được như [List].
/// Xem [String#chars()] nếu cần xử lý code units.
public interface Example { }
```

Khi tạo tài liệu, `[List]` trỏ đến `java.util.List` (nhờ `import`) và `[String#chars()]` trỏ đến phương thức cụ thể của `java.lang.String`. Người viết **không cần tự nhập đường dẫn HTML** như `java/util/List.html` hay tạo file-anchor cho từng phương thức.

**Vì sao quan trọng khi bảo trì thư viện?**

- **Có kiểm tra tên/ký hiệu**: nếu `javadoc` không tìm được class, method hay member mà tham chiếu có dạng Java element, nó có thể báo lỗi thay vì âm thầm tạo đường link không đúng.
- **Tái sử dụng Java name resolution**: trong ngữ cảnh phù hợp có thể dùng tên ngắn nhờ `import`, cùng package, cùng class.
- **Không gắn vào bố cục URL thủ công**: standard doclet tự tính URL/anchor theo bản API đang sinh.
- **Nhãn đọc dễ hiểu hơn**: `[luồng ký tự][String#chars()]` tạo liên kết nhưng hiện câu chữ thân thiện thay vì raw signature.
- **Cùng syntax trong mô tả class/method và `@param`, `@return`, `@see`**, miễn tuân thủ ranh giới của Javadoc tags.

### 1.1. Trạng thái theo Java release

| Mốc | Trạng thái | Khuyến nghị cuối 2026 |
| --- | --- | --- |
| **JDK 23 — JEP 467** | Javadoc **Markdown documentation comments `///`** trở thành tính năng chính thức | Hiểu cú pháp tham chiếu Java; không cần preview flag |
| **JDK 24–25** | Standard doclet tiếp tục hỗ trợ Markdown + Java symbol links | Dùng trên toolchain được tổ chức hỗ trợ (JDK 25 là LTS) |
| **JDK 26–27** | Tính năng còn được hỗ trợ, cùng `javadoc`/DocLint và khả năng link module/package/type | Kiểm tra output với đúng version `javadoc` dùng trong CI |
| **JDK tương lai** | Có thể tiếp tục cải tiến doclet | Không suy diễn preview hoặc dựa vào option chưa chuẩn hóa |

**JEP 467 là tính năng Javadoc đã ổn định trên JDK 23**, không phải preview/incubator. **Đừng nhầm với Class-File API trong Java 23 (JEP 466, Second Preview)**: Class-File API sinh/đọc bytecode, còn Markdown comments giúp **tạo tài liệu API HTML**. Dùng Javadoc Markdown không thay classfile version, không yêu cầu `--enable-preview` và không bắt Java application phải chạy JDK 23 ở production chỉ để đọc HTML.

Nguồn: [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467), [Oracle JDK 23 Javadoc Guide](https://docs.oracle.com/en/java/javase/23/javadoc/), [Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html).

## 2. Điều kiện để `///` thực sự trở thành một Javadoc comment

Markdown comments là **một chuỗi các dòng `///` liên tiếp**, đặt **ngay trước khai báo** cần document:

```java
/// Ví dụ liên kết tới [java.util.List].
///
/// Có thể dùng **nhấn mạnh**, các dòng bullet và Javadoc tags.
/// @see java.util.Map
public final class LinkExample {
    private LinkExample() {}
}
```

**Quy tắc quan trọng:**

1. Mỗi dòng thuộc comment bắt đầu bằng các khoảng trắng tùy chọn rồi `///`.
2. **Dòng trống bên trong comment vẫn phải có `///`**; một physical blank line không chứa `///` sẽ **tách thành hai comments**. Khi đó chỉ comment cuối (sát khai báo) được coi là documentation comment của khai báo.
3. Javadoc xử lý text theo biến thể **CommonMark**, thêm Java element link resolution, JavaDoc inline/block tags và một số GFM tables.
4. `///` phải đứng **trước khai báo**, tức trước annotation/modifier của class, field, method, module hoặc package.
5. Một file có thể dùng cả `/** ... */` truyền thống và `///` Markdown ở **những khai báo khác nhau**. Nếu đặt nhiều doc comments liên tiếp trước **một** khai báo, chỉ phần gần khai báo nhất được lấy.
6. Documentation comments không phải “mọi `//` comments”; `//` hoặc `////` theo nghĩa tùy ngữ cảnh không thay thế cú pháp chính thức.

**Ví dụ dễ sai:**

```java
/// Đây là phần mô tả định xuất hiện ở trang HTML.

// Dòng trống vật lý bên trên đã cắt mạch Javadoc.
/// Đây là doc comment cuối sát class; chỉ phần này được tính.
public class BrokenSequence {}
```

**Dạng đúng:**

```java
/// Đây là phần mô tả chính.
///
/// Đây là đoạn thứ hai vẫn nằm trong cùng documentation comment.
public class GoodSequence {}
```

Một số IDE làm nổi bật cú pháp `///` giống Markdown, nhưng bản được giao cho người dùng vẫn là **HTML do công cụ `javadoc` tạo ra**. Hãy kiểm tra file đó; không kết luận chất lượng link chỉ từ syntax highlighting trong IDE.

## 3. Cú pháp tổng quát của Java element link

Javadoc dùng **Markdown reference links** với nhãn có dạng Java reference:

```text
[JavaElement]               // shortcut: text và đích giống nhau
[JavaElement][]             // collapsed reference
[văn bản hiển thị][JavaElement]
```

Tham chiếu Java tổng quát có cấu trúc:

```text
module/package.Class#member
```

Mỗi phần có thể được lược bỏ **nếu bối cảnh có đủ thông tin**. Một dấu `#` phân biệt member với class; dấu `/` phân biệt module với package/class; dấu `()` và danh sách tham số phân biệt các overload.

| Muốn liên kết tới | Syntax trong `///` | Ý nghĩa |
| --- | --- | --- |
| **Module** | `[java.base/]` | Module `java.base`, có dấu `/` cuối |
| **Package** | `[java.util]` | Package `java.util` |
| **Class** | `[String]` | `java.lang.String` trong scope |
| **Interface** | `[java.util.List]` | Interface `List` |
| **Record** | `[java.lang.Record]` | Lớp `Record` của nền tảng; có thể dùng record ứng dụng |
| **Nested type** | `[java.util.Map.Entry]` | Nested interface `Map.Entry` |
| **Field** | `[String#CASE_INSENSITIVE_ORDER]` | Field được khai báo trong `String` |
| **Enum constant** | `[java.time.DayOfWeek#MONDAY]` | Enum member |
| **Method không tham số** | `[String#chars()]` | Phương thức `chars()` |
| **Method có tham số** | `[String#valueOf(Object)]` | Overload nhận `Object` |
| **Member cùng class** | `[#find(String)]` | Method `find(String)` ngay trong type đang document |
| **Tham chiếu đầy đủ module/type** | `[java.base/java.lang.String]` | Class String xác định trong module `java.base` |
| **Text thân thiện + target** | `[chuyển chuỗi][String#chars()]` | Hiển thị text thường, trỏ tới method |
| **Code-font label + target** | `[`chars()`][String#chars()]` | Hiển thị chữ monospace ở nhãn |

**Không cần tự viết URI fragment** cho method overload khi sử dụng `[Type#method(Param)]`; doclet tạo link tới anchor của member tương ứng. Một URL hard-code kiểu `...#method-int-` có thể hỏng sau khi chuyển release/doclet khác.

### 3.1. Module: vì sao phải có dấu `/`?

Module reference được viết:

```java
/// Các loại cơ bản nằm trong [java.base/].
/// Module ứng dụng là [com.example.apilinks/].
```

Dấu `/` ở cuối giúp phân biệt **module** với **package hoặc class có cùng tên**. Đây là quy tắc JavaDoc reference; không phải dấu đóng path trong hệ điều hành.

Có thể dùng prefix module khi cần định danh chính xác:

```java
/// Loại [java.base/java.lang.String] thuộc [java.base/].
/// Collection [java.base/java.util.List] nằm trong [java.util].
```

**Chú ý:** Để trang module xuất hiện trong tài liệu **của chính dự án**, hãy sinh tài liệu trong chế độ module-aware, bao gồm `module-info.java`. Một Javadoc run chỉ document một số class riêng lẻ có thể không tạo trang module-summary tương ứng. API thuộc **module bên ngoài** còn cần external docs hoặc platform-link configuration phù hợp.

### 3.2. Package không phải class

`[java.util]` là **package link**, còn `[java.util.List]` là **type link**. Trong một project có package:

```java
/// Xem các helper trong package [com.example.apilinks.api].
/// Kiểu chính: [com.example.apilinks.api.ApiLinks].
```

Package documentation nên đặt trong `package-info.java`, module documentation trong `module-info.java`; đó là các entry points chính thức vẫn hỗ trợ. Không dùng `package.html` đời cũ làm phương án mặc định cho dự án mới.

### 3.3. Field và enum constant dùng `#`, không dùng dấu chấm

```java
/// Comparator của String là [String#CASE_INSENSITIVE_ORDER].
/// Thứ đầu tuần biểu diễn bằng [java.time.DayOfWeek#MONDAY].
```

Dạng `[String.CASE_INSENSITIVE_ORDER]` không phải cú pháp thành viên chuẩn của JavaDoc reference, có thể bị hiểu như tên kiểu. **Dùng dấu `#` cho field/method/constructor**.

### 3.4. Method: luôn nghĩ đến overload

```java
/// Phân tích bằng [String#valueOf(Object)].
/// So sánh với [String#valueOf(int)].
```

Một class có thể có nhiều phương thức `valueOf`. Vì vậy **nên ghi `(parameterTypes)`** ngay cả lúc chỉ có một overload, giúp links bền hơn nếu library bổ sung overload sau này.

Các kiểu tham số trong reference là **type**, không phải tên biến:

```java
/// Đúng: [String#valueOf(int)].
/// Sai: [String#valueOf(number)] — number là tên biến, không phải kiểu.
```

Trong source có imports thích hợp, có thể dùng tên đơn `String`, `List`; nếu trùng tên hoặc dễ nhầm, dùng **fully qualified**.

## 4. Liên kết tới kiểu và nested types theo scope của Java source

Javadoc phân giải simple type names trong **ngữ cảnh của khai báo**, có xét package, imports và những loại tên Java source có thể thấy.

```java
package com.example.apilinks.api;

import java.util.List;
import java.util.Map;

/// Làm việc với [List] và [Map.Entry].
/// Cũng có thể ghi đầy đủ [java.util.List].
public final class ImportsDemo {
    private ImportsDemo() {}
}
```

Trong ví dụ:

- `[List]` đến `java.util.List` bởi `import java.util.List;`.
- `[Map.Entry]` tham chiếu nested interface vì `Map` đã được import.
- `[java.util.List]` không cần import, rõ ràng nhất ở module/package docs hoặc multi-package project.
- `[Object]` và `[String]` thường không cần import vì thuộc `java.lang`.
- `[ApiLinks]` từ file cùng package có thể resolve tới type `ApiLinks` của package đó.

**Những trường hợp nên ghi fully qualified:**

- Dự án có `java.awt.List` và `java.util.List` hoặc nhiều type cùng simple name.
- Documentation ở `module-info.java` không có Java import statements như class source.
- Javadoc file đứng ở package khác (đặc biệt nội dung độc lập `doc-files/*.md`).
- API được public ra ngoài nên người đọc phải hiểu package/namespace chính xác.
- Document cả type từ nhiều module hoặc nhiều dependency cùng tên gây ambiguity.

**Cảnh báo về visibility:** `javadoc` có thể giải quyết một type trong source/module graph, nhưng standard doclet **chỉ sinh trang cho các elements được chọn**. Nếu bạn reference một private/package-private type mà docs công khai không chứa nó, chưa chắc có một hyperlink có thể mở; nên hạn chế public Javadoc trỏ tới private implementation details.

## 5. Field, method, constructor: xử lý overload và dấu ngoặc

Một Javadoc reference dùng `#` nối tên type với member:

```text
ClassName#FIELD
ClassName#method()
ClassName#method(int, java.lang.String)
ClassName#ClassName(int)        // constructor
#method(java.lang.String)       // member cùng class
```

Javadoc spec cho phép bỏ `()` và danh sách tham số trong những trường hợp **không overload và không nhập nhằng với field cùng tên**, nhưng production docs nên ghi signature chính xác.

### 5.1. Constructor reference

Constructor dùng **tên class**, không dùng `#new` hay `#<init>`:

```java
/// Có thể tạo bằng [java.util.ArrayList#ArrayList()].
/// Hoặc truyền capacity qua [java.util.ArrayList#ArrayList(int)].
```

Tên method là tên thật trong source/JavaDoc. **Không dùng tên JVM bytecode `<init>`** để trỏ constructor trong Javadoc documentation link.

### 5.2. Mảng trong tham số: escape dấu `[` và `]`

Dạng signature Java cho method:

```java
String.copyValueOf(char[])
```

Khi đưa vào Markdown reference link, dấu ngoặc vuông `[]` **có nghĩa cú pháp đối với Markdown parser**, vì vậy phải escape:

```java
/// Phương thức xử lý mảng: [String#copyValueOf(char\[\])].
/// Với text riêng: [copy từ char array][String#copyValueOf(char\[\])].
```

**Tại sao cần `\[\]`?** Parser Markdown dùng `[ ... ]` để phân định label. Backslash giữ hai dấu ngoặc mảng **trong phần reference target**, thay vì kết thúc link sớm. Đây là trường hợp được ví dụ trực tiếp trong **JEP 467/JDK 27 Javadoc Guide**.

**Không nhầm** với Java string escaping. `\[\]` trong ví dụ là text nằm trong **documentation comment**; không cần biến thành `\\\\[` như khi viết một literal Java `String` chứa backslash.

### 5.3. Member của cùng type và nested name

Trong class `ApiLinks`, có thể viết:

```java
/// Xem [#lookup(String)] hoặc [ApiLinks#lookup(String)].
```

`[#lookup(String)]` ngắn gọn vì class context đã rõ. Tuy nhiên khi chuyển comment tới một type khác, link này **thay ý nghĩa**; trong các code examples dùng lại nhiều nơi, ghi `[ApiLinks#lookup(String)]` hoặc fully qualified để tránh refactor sai.

Tham chiếu nested **type** dùng tên class, không dùng `#`:

```java
/// Đúng: [java.util.Map.Entry].
/// Sai khi muốn nested type: [java.util.Map#Entry].
```

Dấu `#` chỉ **member**, không dùng cho inner class/interface type trong cú pháp JavaDoc reference.

### 5.4. Có thể liên kết tới parameter hoặc record component không?

**Có thể document chúng, nhưng không phải mọi declaration có target JavaDoc reference riêng.**

- `@param name ...` ghi tài liệu cho method parameter/record component trong các trường hợp có hỗ trợ.
- JavaDoc reference dạng `Type#member` **không trỏ trực tiếp tới declaration của một parameter hay record component cụ thể**.
- Nếu cần dẫn người đọc tới hành vi record component, có thể link tới **accessor method** phù hợp, ví dụ `[Point#x()]`, hoặc tới `[Point]`, tùy API.
- Với method argument, giải thích bằng `@param` và prose; không tự bịa `[Class#method#parameter]`.

Các tham chiếu tới annotation interface elements, enum constants và constructors đều dùng family syntax JavaDoc reference nếu target hợp lệ.

Nguồn: [Oracle JDK 27 — JavaDoc Documentation Comment Specification, References](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html).

## 6. Tên link hiển thị: monospace, text tự nhiên và JavaDoc tags

Ba dạng liên kết tới **cùng một** element có thể có kiểu chữ khác nhau:

```java
/// [Object]                         (shortcut link)
/// [Object][]                       (collapsed reference link)
/// [một đối tượng][Object]          (full reference link, text thường)
/// [`một đối tượng`][Object]        (label dùng code span → monospace)
```

*Trong khối minh họa trên, dấu `(...)` sau target chỉ là phần chú giải của tài liệu, không phải một phần Markdown link.*

| Cách viết trong `///` | Cách trình bày kỳ vọng | Tương ứng với JavaDoc tag truyền thống |
| --- | --- | --- |
| `[Object]` | `Object` monospace, hyperlink | `{@link Object}` |
| `[Object][]` | Tương tự shortcut | `{@link Object}` |
| `[một đối tượng][Object]` | “một đối tượng” text thường, hyperlink | `{@linkplain Object một đối tượng}` |
| `[`một đối tượng`][Object]` | “một đối tượng” monospace do code span | `{@link Object một đối tượng}` về ý nghĩa định dạng |
| `[một hàm][String#chars()]` | “một hàm” text thường tới method | `{@linkplain String#chars() một hàm}` |

**Nguyên tắc trình bày:** tên API/symbol có thể dùng shortcut để được monospace tự động; mô tả có ngữ nghĩa cho người học nên dùng `[văn bản][Type#member()]`. Đừng đặt backticks quanh **toàn bộ** link Markdown, như ``[List]``: đó trở thành **code span hiển thị literal**, không tạo hyperlink.

### 6.1. `{@link}`, `{@linkplain}` và `@see` vẫn được hỗ trợ

Markdown comments **không xóa các JavaDoc tags truyền thống**. Tùy bối cảnh, đôi khi dùng chúng còn rõ ràng hơn:

```java
/// Trong prose, tham khảo [java.util.List].
/// Cũng có thể dùng {@link java.util.List} và
/// {@linkplain java.util.List một danh sách}.
///
/// @see java.util.Map
public interface CollectionsOverview {}
```

- `{@link Type#member label}` tạo hyperlink **ngay trong đoạn văn**, nhãn thường dùng **code font**.
- `{@linkplain Type#member label}` cũng tạo hyperlink inline nhưng dùng **plain font** cho nhãn.
- `@see Type#member` là **block tag** tạo mục **See Also**, không tự chèn link vào giữa câu.
- `[label][Type#member]` hữu ích khi muốn diễn đạt nội dung theo Markdown thay vì dấu `{@...}`.

Javadoc tags không được xử lý bên trong **code spans** hoặc **fenced/indented code blocks** của Markdown comments. Nếu bạn viết `{@link String}` trong một code span để **trình bày cú pháp**, nó hiển thị literal chứ không biến thành link; đây là hành vi mong muốn khi viết bài dạy.

### 6.2. Phân biệt Java symbol link với URL link Markdown

```java
/// Một API symbol: [java.util.List].
/// Link có URL rõ: [Trang tài liệu Java](https://docs.oracle.com/en/java/).
/// Link tới `#heading` HTML: [phần giới thiệu](#overview) nếu
/// tài liệu đầu ra thực sự có anchor "overview".
```

**`[List]` là Javadoc implicit Java reference link** khi nhãn resolve tới element; **`[Java docs](https://...)` là Markdown inline URL link**, không cần Java name resolution. Đối với external webpage, dùng URL có nguồn tin cậy; không tự biến một URL ngoài web thành ký hiệu `Type#method`.

JDK 27 còn hỗ trợ dạng **double hash `##`** để tham chiếu **URI fragment** trong trang tài liệu của một Java element:

```java
/// Xem [hướng dẫn hạn chế truy cập][java.lang.String##some-section-id].
```

Ví dụ `some-section-id` là placeholder: chỉ hợp lệ nếu trang đích **thực sự có fragment/anchor tương ứng**. Dùng `##` khi cần reference heading/fragment đã ổn định; không tự đoán ID do doclet sinh. Với link trực tiếp tới **member Java**, ưu tiên `#method(...)`.

## 7. Thực hành đầy đủ: một module có tài liệu cho module, package, type, field và method

Ví dụ dưới đây là **một project Java module tự chứa** dùng duy nhất standard Java APIs; có thể dùng JDK 23+ để sinh Javadoc Markdown (JEP 467 **đã final**). Trong production mới năm 2026, chọn JDK **25 LTS hoặc JDK được vendor hỗ trợ** để chạy build và tạo docs.

### 7.1. Cấu trúc nguồn

```text
api-links-demo/
├── src/
│   └── com.example.apilinks/
│       ├── module-info.java
│       └── com/example/apilinks/api/
│           ├── package-info.java
│           └── ApiLinks.java
└── docs/                  # javadoc sẽ tạo
```

**Lưu ý:** `com.example.apilinks` là tên module; `com.example.apilinks.api` là package; `ApiLinks` là type. JavaDoc phân biệt các loại symbol thông qua cú pháp tham chiếu.

### 7.2. `module-info.java` — mô tả module và xuất package

```java
/// Module mẫu minh họa liên kết Javadoc Markdown.
///
/// Export package [com.example.apilinks.api].
/// Xem API chính [com.example.apilinks.api.ApiLinks].
/// Dùng các lớp nền tảng từ [java.base/].
module com.example.apilinks {
    exports com.example.apilinks.api;
}
```

Ở đây **`[java.base/]`** là một **module link**, khác **`[com.example.apilinks.api]`** là **package link** và **`[com.example.apilinks.api.ApiLinks]`** là **type link**. `module-info.java` không có `import java.util.*` như source type; tên fully qualified giữ rõ ý định.

### 7.3. `package-info.java` — mô tả package

```java
/// Package chứa ví dụ [ApiLinks].
///
/// - Module chứa package này: [com.example.apilinks/].
/// - Package hiện tại: [com.example.apilinks.api].
/// - Type chính: [com.example.apilinks.api.ApiLinks].
/// - Package chuẩn để đối chiếu: [java.util].
package com.example.apilinks.api;
```

Đặt doc comment ngay trước `package` declaration. Nếu package cần annotations, docs vẫn nằm trước phần annotation/package declaration theo cú pháp Java hợp lệ. Không đặt tài liệu package trong một class ngẫu nhiên rồi kỳ vọng nó xuất hiện trên `package-summary.html`.

### 7.4. `ApiLinks.java` — đủ năm loại tham chiếu trong type

```java
package com.example.apilinks.api;

import java.util.List;
import java.util.Map;

/// Giới thiệu cách tạo hyperlink tới phần tử Java qua Javadoc Markdown.
///
/// Các liên kết dạng shortcut:
///
/// - Module: [java.base/] và [com.example.apilinks/].
/// - Package: [java.util] và [com.example.apilinks.api].
/// - Type: [List], [Map.Entry], [String] và [ApiLinks].
/// - Field: [String#CASE_INSENSITIVE_ORDER] và [ApiLinks#MAX_ITEMS].
/// - Method: [String#chars()] và [ApiLinks#lookup(String)].
/// - Method nhận mảng: [String#copyValueOf(char\[\])].
///
/// Các liên kết có nhãn thân thiện:
///
/// - [danh sách có kiểu][List].
/// - [giới hạn của API][ApiLinks#MAX_ITEMS].
/// - [phương thức nhận chuỗi][ApiLinks#lookup(String)].
/// - [overload nhận mảng][ApiLinks#lookup(char\[\])].
///
/// Vẫn có thể dùng {@link java.util.Map} hoặc
/// {@linkplain java.util.Map bản đồ khóa-giá trị}.
///
/// @see java.util.List
/// @see ApiLinks#lookup(String)
public final class ApiLinks {
    private ApiLinks() { }

    /// Số phần tử tối đa do ví dụ cho phép.
    public static final int MAX_ITEMS = 100;

    /// Trả về nguyên chuỗi đầu vào để minh họa một phương thức overload.
    ///
    /// Có thể xem thêm [#lookup(char\[\])] trong cùng class.
    ///
    /// @param text văn bản đầu vào, không được `null`
    /// @return cùng chuỗi đầu vào
    public static String lookup(String text) {
        return java.util.Objects.requireNonNull(text);
    }

    /// Sao chép các ký tự đầu vào thành một `String` mới.
    ///
    /// Xem [String#copyValueOf(char\[\])] và
    /// [overload nhận chuỗi][#lookup(String)].
    ///
    /// @param text các ký tự cần sao chép, không được `null`
    /// @return chuỗi mới có cùng các ký tự
    public static String lookup(char[] text) {
        return String.copyValueOf(
                java.util.Objects.requireNonNull(text));
    }
}
```

**Vì sao ví dụ này có thể đối chiếu thực tế?** Mọi target được đặt trong `///` đều là ký hiệu **có thật trong JDK** hoặc được khai báo trực tiếp trong ba file minh họa. `List` và `Map.Entry` có imports, các overload `lookup(String)`/`lookup(char[])` tồn tại, field `MAX_ITEMS` hiện diện, module và package cùng được document.

**Một điểm thú vị:** Dù `List` không xuất hiện trong method body, `import java.util.List` vẫn hữu ích để **JavaDoc giải quyết `[List]` ở documentation comment**. Khi formatter/IDE tự tối ưu imports, phải kiểm tra liệu một import chỉ phục vụ Javadoc có bị xóa và làm đứt link không. Nếu công cụ dọn imports bỏ `List`, hãy chuyển link thành `[java.util.List]` để không phụ thuộc import đó.

### 7.5. Liên kết vào phần `@param` và `@return`

Markdown links cũng có thể xuất hiện trong **nội dung block tags**:

```java
/// Chuyển các mục thành văn bản để hiển thị.
///
/// @param items một [List] chứa các phần tử cần nối
/// @return chuỗi mới, xem [String#valueOf(Object)]
public static String format(java.util.List<?> items) {
    return String.valueOf(items);
}
```

Đoạn trên là một ví dụ **method độc lập**, phải đặt bên trong class có `import java.util.List;` nếu dùng link `[List]`. Với source không có import, thay bằng `[java.util.List]`. JavaDoc parse nội dung các block tags dạng Markdown trong comment `///`, nhưng còn quy tắc riêng về **reference definitions** và ranh giới comment ở phần nâng cao.

### 7.6. Cách tạo HTML từ ví dụ bằng `javadoc`

Từ thư mục `api-links-demo`, nếu dùng **JDK 25/27**:

```bash
java -version
javadoc --version

javadoc \
  -d docs \
  -encoding UTF-8 \
  -Xdoclint:all \
  -Werror \
  --module-source-path src \
  --module com.example.apilinks
```

`-d docs` là nơi lưu output HTML; `--module-source-path src` chỉ ra layout module-aware, `--module com.example.apilinks` yêu cầu tool document module; `-Xdoclint:all` bật các nhóm diagnostics và `-Werror` khiến warning cũng là lỗi. Khi chạy trong **PowerShell**, dùng một dòng hoặc ký tự nối dòng phù hợp với PowerShell, không dùng `\` của bash.

**Các trang cần mở kiểm tra sau khi tạo docs:**

- `docs/com.example.apilinks/module-summary.html`: link tới exported package và platform module.
- `docs/com.example.apilinks/com/example/apilinks/api/package-summary.html`: link tới class `ApiLinks`.
- `docs/com.example.apilinks/com/example/apilinks/api/ApiLinks.html`: class, field, overload method và links tới `java.base`/`java.util`.

Vị trí output ở đây theo layout module docs thông dụng của standard doclet; **hãy kiểm tra file được tool thực sự sinh ra** vì custom doclets, output flags và toolchain có thể thay bố cục. Nếu môi trường không truy cập Internet, `javadoc` vẫn có thể tạo **local module/package/class pages**; việc link sang **tài liệu JDK bên ngoài** tùy platform/external link config (xem phần 10).

### 7.7. Khi chỉ muốn biên dịch và kiểm tra chương trình

```bash
javac \
  --module-source-path src \
  -d out \
  --module com.example.apilinks
```

Lệnh biên dịch kiểm tra **Java source declarations**, **không phải thay thế** lệnh sinh Javadoc HTML và kiểm tra hyperlinks. Hai bước có thể cùng PASS hoặc FAIL theo những lý do khác nhau. Một typo trong `[ApiLinks#missing()]` có thể không ảnh hưởng runtime classfile, nhưng phải bị phát hiện khi xây docs.

## 8. Kết quả nên quan sát trong HTML, không chỉ ở Markdown source

Sau một lệnh `javadoc` thành công, hãy kiểm tra bằng trình duyệt hoặc công cụ phân tích HTML trong quy trình tài liệu:

| Vị trí source | Trang đích kỳ vọng | Điều cần xác nhận |
| --- | --- | --- |
| `[com.example.apilinks/]` | `module-summary.html` của module | Module được document, không bị nhầm package |
| `[com.example.apilinks.api]` | `package-summary.html` | Package page có tồn tại, đường dẫn đúng |
| `[ApiLinks]` | `ApiLinks.html` | Class page, đúng module/package |
| `[ApiLinks#MAX_ITEMS]` | `ApiLinks.html` với field anchor | Link tới **field**, không chỉ class |
| `[ApiLinks#lookup(String)]` | Method anchor của overload nhận String | Không trỏ nhầm overload nhận `char[]` |
| `[ApiLinks#lookup(char\[\])]` | Method anchor của overload nhận char array | Escape `\[\]` đã hoạt động |
| `[List]` | External/platform Java SE API docs `List` | Platform links được cấu hình/enable |
| `[java.base/]` | External/platform Java SE module docs | Dấu slash module không bị bỏ |
| `[danh sách có kiểu][List]` | Cùng target `List` | Nhãn hiển thị là “danh sách có kiểu”, không raw `List` |

**Đừng chỉ tìm chuỗi `lookup(String)` trong HTML.** Một link đúng cần có **`href` tới fragment của member** và fragment thực có trên trang target. Với external link, cần kiểm tra HTTP/đường dẫn sau khi publish; local generation thành công chưa bảo đảm external site luôn khả dụng.

## 9. Reference definitions do người viết tạo và ranh giới comment

Javadoc mở rộng Markdown theo cách **chỉ tạo Java link ngầm khi không có explicit reference definition**. Phân biệt ba trường hợp:

1. **Implicit Java element link**: `[List]` hoặc `[mô tả][List]`, khi `List` resolve tới Java type và không có `[List]: URL` hợp lệ trong phần tương ứng.
2. **Explicit Markdown reference link**: `[hướng dẫn][guide]` với dòng `[guide]: https://...` do tác giả tạo.
3. **Inline URL link**: `[hướng dẫn](https://example.org)` — URL nằm ngay trong Markdown, không cần label definition.

### 9.1. Explicit definition phải cùng documentation comment

```java
/// API giải thích cách dùng liên kết Markdown.
///
/// Đọc [hướng dẫn chung][guide] trước khi thao tác.
///
/// [guide]: https://example.org/api-guide
interface GuideLinks {}
```

Ở đây `[guide]: ...` và `[hướng dẫn chung][guide]` thuộc **cùng một `///` comment**, ở **main description**. URL `example.org` chỉ minh họa cú pháp; không xem `/api-guide` là một tài liệu có thật đã được xác minh.

**Không dùng label ở comment này để giải quyết link trong comment khác:**

```java
/// Tham chiếu cho A.
///
/// [shared]: https://example.org/shared
interface A {}

/// Link này không có định nghĩa [shared] trong cùng comment.
interface B {}
```

Mỗi documentation comment có **scope riêng** cho user-defined Markdown reference definitions. Không có “global reference dictionary” mặc định giữa `module-info.java`, `package-info.java` và các type files.

### 9.2. Cùng comment nhưng khác phần main description và `@param` cũng có giới hạn

Theo **JDK 27 Documentation Comment Specification**, một reference link với user-defined label phải nằm trong cùng **phần** comment với definition: hoặc main description, hoặc phần của chính một inline/block tag. Đừng định nghĩa `[guide]: URL` trong main description rồi dùng `[guide]` từ `@param` như thể chúng dùng chung toàn bộ nhãn.

**Cách an toàn:** dùng **implicit Java reference** như `[List]` hoặc `{@link java.util.List}` trong `@param`; với URL ngoài, dùng dạng `[Tài liệu](https://...)` ngay trong block tag.

### 9.3. Câu tóm tắt đầu không được phụ thuộc user-defined label phía sau

**Không dùng reference link ở câu đầu documentation comment nếu nó dựa vào user-defined definition nằm ở phía sau**. Javadoc dùng câu đầu làm **summary sentence**, cách xử lý reference có hạn chế riêng.

Nên tránh:

```java
/// Xem [quy trình][guide] trước khi dùng API.
///
/// [guide]: https://example.org/guide
interface BadSummaryLink {}
```

Cách sửa:

```java
/// Xem [quy trình](https://example.org/guide) trước khi dùng API.
///
/// Các API liên quan là [List] và [String].
interface GoodSummaryLink {}
```

`[List]` là **implicit Java element reference**, không phải user-defined label, nên không thuộc trường hợp ngoại lệ vừa nêu.

### 9.4. Explicit definition có thể che Java element link

```java
/// `[List]` ở đây có thể dẫn tới URL định nghĩa dưới đây.
///
/// [List]: https://example.org/different-page
interface ShadowedJavaLink {}
```

Nếu tác giả định nghĩa `List` tường minh, link không còn mang nghĩa implicit Java reference như dự định. **Đừng dùng tên Java types/members làm nhãn của URL bên ngoài** nếu muốn giữ `[List]` trỏ tới Java symbol. Đổi nhãn URL thành `[external-guide]` sẽ rõ nghĩa hơn.

## 10. Liên kết API thuộc module khác và tài liệu bên ngoài

Cần phân biệt **Java symbol resolution** với **trang HTML thực tế**. Một class có thể tồn tại và resolve được trong module graph, nhưng nếu nó không nằm trong tập API do Javadoc run này xuất bản, doclet phải biết đường dẫn HTML của **tài liệu bên ngoài**.

### 10.1. Java platform links trên JDK hiện hành

`javadoc` hiện đại **tự sinh liên kết tới tài liệu Java platform theo mặc định**, tùy toolchain và `--release`/`--source`. Javadoc có tùy chọn `--no-platform-links` nếu muốn tắt cơ chế này.

Với `[String]`, `[java.util.List]` hoặc `[java.base/]`:

- Tên Java cần được phân giải theo module/Java SE API của phiên bản đang build.
- Platform links trỏ tới documentation của release được tool cấu hình, **không** nhất thiết nằm trong thư mục docs của ứng dụng.
- Nếu API tài liệu nhắm Java 23 mà CI dùng JDK 27, phải kiểm tra `--release`/tool options và URL platform thực tế. Không tự gắn JDK 27 vào mọi liên kết mà không xét minimum supported Java version.

**Không nhầm** “`java.util.List` tồn tại trong JVM” với “Javadoc đã sinh trang `List.html` bên trong docs ứng dụng”.

### 10.2. `-link` khi thư viện được publish ở tài liệu khác

Ví dụ một thư viện `com.example.commons` có API docs riêng, đang được ứng dụng sử dụng:

```bash
javadoc \
  -d docs \
  --module-source-path src \
  --module com.example.apilinks \
  --module-path libs \
  -link https://docs.example.org/commons/api/
```

**URL và tên thư viện chỉ minh họa**, phải thay bằng trang đã publish thật. Tại thư mục HTML đích, công cụ cần metadata `element-list` hoặc `package-list` do Javadoc sinh để biết các modules/packages bên ngoài.

`--module-path libs` giúp Java biết các thư viện được tham chiếu; `-link` giúp tài liệu HTML biết đích. Nếu module thực sự dùng thư viện khác, `module-info.java` còn cần `requires` thích hợp và thư viện phải export API tương ứng. **`-link` không sửa được Java module graph thiếu dependency**.

### 10.3. `-linkoffline` cho CI không truy cập được external site

```bash
javadoc \
  -d docs \
  --module-source-path src \
  --module com.example.apilinks \
  --module-path libs \
  -linkoffline https://docs.example.org/commons/api/ ./cached-commons-docs
```

`-linkoffline` nhận **hai đối số**:

1. **`url1`**: URL sẽ được đặt vào liên kết `href` trong HTML.
2. **`url2`**: nơi Javadoc đọc `element-list` hoặc `package-list` đã có sẵn, thường là thư mục local cache đúng phiên bản.

`cached-commons-docs` phải do team **chuẩn bị trước**, không tự được tạo từ lệnh. Không tự viết `element-list` giả hoặc dùng URL chưa xuất bản. Build link offline thành công **không tự bảo đảm** URL trực tuyến còn tồn tại, nên cần link checker sau publish.

### 10.4. Cross-module cần đầy đủ cả tên, visibility và module graph

Giả sử `com.example.consumer` dùng `com.example.commons.api.Parser`:

- Khi cả hai modules được Javadoc run document, names có thể resolve trực tiếp theo source/module graph.
- Khi chỉ publish consumer, dùng `[com.example.commons.api.Parser]` trong docs và external `-link` metadata nếu cần.
- Module dependency/`requires` và exports vẫn phải đúng.
- Không hard-code file path `../../some/Parser.html`; layout tài liệu module-aware có thể thay đổi và link dễ gãy theo release.

Nguồn: [Oracle JDK 27 — javadoc `-link`, `-linkoffline`, platform links](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html).

## 11. Chẩn đoán broken links bằng `DocLint` và kiểm tra HTML

Một comment có thể hợp lệ về **CommonMark** dù người viết tưởng mình tạo Java link. Javadoc **không báo lỗi cho mọi Markdown construct có thể hiển thị sai**; nhưng một reference có hình dạng Java symbol mà không resolve được sẽ là vấn đề cần phát hiện.

### 11.1. Bật diagnostics trong CI

```bash
javadoc \
  -d docs \
  -encoding UTF-8 \
  --module-source-path src \
  --module com.example.apilinks \
  -Xdoclint:all \
  -Werror
```

Các nhóm `DocLint` thường gặp:

| Nhóm | Chức năng | Gợi ý kiểm tra |
| --- | --- | --- |
| **`reference`** | Java element references trong docs | `[ApiLinks#doesNotExist()]`, target không tồn tại |
| **`missing`** | Thiếu mô tả hoặc tags cần thiết | `@param`, `@return` không có |
| **`syntax`** | Syntax errors trong Javadoc comments/tags | Inline tag malformed |
| **`html`** | Những lỗi HTML thông dụng | Thẻ không cân bằng/nesting |
| **`accessibility`** | Một số kiểm tra accessibility | Ảnh thiếu alternative text |

`-Xdoclint:all` bật đầy đủ các nhóm; `-Werror` chuyển warnings thành lỗi để giảm nguy cơ publish docs thiếu chất lượng. DocLint **không phải full HTML conformance checker** và không tự sửa lỗi.

**Không dùng `-Xdoclint:none` để che unresolved links**. Phải sửa tên symbol, import, module path, chữ ký overload hoặc đối tượng docs bị thiếu.

### 11.2. Compiler giúp tìm doc comments không được gắn vào khai báo

`javac` có tùy chọn:

```bash
javac \
  -Xlint:dangling-doc-comments \
  --module-source-path src \
  -d out \
  --module com.example.apilinks
```

Lint này giúp tìm comments nằm sai vị trí, chẳng hạn một đoạn `///` bị cắt bởi dòng trống vật lý hoặc comment thường. Nó **không thay** `javadoc -Xdoclint:all` và không xác minh toàn bộ links.

### 11.3. Thử lỗi tham chiếu cố ý trong sandbox học tập

Chỉ sửa **bản copy demo**:

```java
/// Link cần bị chặn bởi Javadoc: [ApiLinks#doesNotExist()].
```

Chạy lại Javadoc với `-Xdoclint:all -Werror`. Nếu target trông như Java element nhưng không tồn tại, standard doclet có diagnostics; song nếu Markdown bị viết sai đến mức parser chỉ xem là **văn bản**, có thể không sinh lỗi. Do vậy cần **lint kết hợp xem output HTML**.

### 11.4. Kiểm tra `href` và anchors sau khi sinh docs

1. Trang module có `module-summary.html` và link tới package đúng.
2. Trang package có `package-summary.html` và link tới type `ApiLinks`.
3. `[ApiLinks#lookup(String)]` đi tới overload nhận `String`, không phải `char[]`.
4. `[ApiLinks#lookup(char\[\])]` tới overload mảng, không bị parser tách `[]`.
5. `[String#CASE_INSENSITIVE_ORDER]` tới field; `[String#chars()]` tới method.
6. `@see` được hiển thị trong mục **See Also**.
7. Link bên ngoài tạo `href` HTTPS hợp lệ, target page reachable/không 404.
8. Labels rõ nghĩa, không lặp "bấm vào đây" gây khó cho accessibility.

**Một build không warnings chưa chứng minh mọi external URI còn sống.** Dùng link checker phù hợp trong pipeline với timeout/retry và allowlist để tránh HTTP requests tùy tiện vào địa chỉ không tin cậy.

## 12. Bảng lỗi thực tế và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| `[List]` chỉ hiện chữ | Missing import/link metadata hoặc bọc trong code span | `[java.util.List]`, kiểm tra output/platform links |
| `[MyType]` trỏ sai class | Nhiều types có cùng simple name | Dùng fully qualified type |
| `[Map#Entry]` lỗi | Nested type không dùng `#` | `[java.util.Map.Entry]` |
| `[String.CASE_INSENSITIVE_ORDER]` sai | Field không dùng dấu `.` | `[String#CASE_INSENSITIVE_ORDER]` |
| `[String#valueOf]` mơ hồ | Quên parameter types khi overload | `[String#valueOf(Object)]` |
| `[String#valueOf(value)]` sai | Dùng parameter name thay type | `[String#valueOf(int)]` |
| `[String#copyValueOf(char[])]` parse sai | Chưa escape dấu `[]` của array | `[String#copyValueOf(char\[\])]` |
| `[java.base]` không trỏ module | Thiếu dấu `/` cuối | `[java.base/]` |
| `[#lookup(String)]` hỏng sau refactor | Link phụ thuộc class context | Dùng full `[com.example.apilinks.api.ApiLinks#lookup(String)]` |
| `[ApiLinks]` không resolve trong module-info | Không có import/context như class source | Dùng fully qualified name |
| Link tới private type mất target | Tool không xuất private elements | Chỉ link public API hoặc chỉnh visibility có kiểm soát |
| `[List]` hiện literal | Link ở trong code span/fenced block | Đưa link ra prose |
| `[guide]` không resolve | Không có `[guide]: URL` đúng scope | Dùng cùng comment/part hoặc inline URL |
| Link đầu câu tóm tắt lỗi | Dùng explicit reference defined về sau | Dùng inline URL trong câu đầu |
| `@see` không xuất hiện trong See Also | Đặt trong code span hoặc không đúng block tag | Đặt `/// @see Type#member` ở dòng block tag |
| `javac` chạy được nhưng `javadoc` báo lỗi | Source hợp lệ, documentation reference sai | Sửa JavaDoc target, chạy DocLint |
| `-link` không đọc metadata | Thiếu `element-list`/`package-list` hoặc CI mất mạng | Kiểm tra URL, dùng `-linkoffline` |
| External link được tạo nhưng 404 | Trang publish đổi URL/version | Pin docs version, link checker, redirect |
| Package page không được tạo | Chỉ document riêng type; module/package scope thiếu | Document đúng module/package, có package-info |
| Comment bị mất sau dòng trống | Blank line không có `///` | Dùng `///` cho blank line |
| `{@link ...}` hiện thô trong HTML | Nằm trong literal code span/block | Đặt tag trong prose Javadoc |
| Markdown table không hợp nhu cầu | GFM simple table không có caption/accessibility phức tạp | Dùng HTML table hợp lệ và kiểm tra DocLint |

**Không nên thay toàn bộ `{@link}` bằng Markdown links một cách mù quáng.** `{@link}`, `{@linkplain}` và `@see` vẫn được hỗ trợ; chúng đôi khi rõ ràng hơn trong một vị trí dễ bị parser Markdown hiểu nhầm, hoặc trong custom doclets. Với **standard doclet JDK 23+**, `[Type#member]` thường dễ đọc hơn, nhưng tính đúng của link quan trọng hơn hình thức.

## 13. Liên kết tới fragment, heading và tài liệu `doc-files`

Ngoài các reference Java element trực tiếp, standard doclet JDK 23–27 cho phép link tới **URI fragment** của trang API qua ký hiệu **`##`**, ví dụ:

```java
/// Xem [mục ghi chú][com.example.apilinks.api.ApiLinks##note-about-limits].
```

`note-about-limits` chỉ là **fragment minh họa**: để link hoạt động, trang đích phải **thực sự có anchor mang ID đó**. `##` không phải ký hiệu gọi method/field; method vẫn dùng `#method(...)`. Nếu ID tự tạo bằng HTML hoặc heading, kiểm tra output HTML và tránh xung đột với các JavaDoc anchors dành cho declarations.

Nếu một package cần nhiều hướng dẫn hơn mô tả ngắn trong `package-info.java`, Javadoc có thể xử lý **Markdown files `doc-files/*.md`** đi kèm package:

```text
src/com.example.apilinks/com/example/apilinks/api/
    ApiLinks.java
    package-info.java
    doc-files/
        tutorial.md
```

File `tutorial.md` chứa **Markdown trực tiếp** (không có tiền tố `///` trên mỗi dòng). Javadoc hỗ trợ các JavaDoc tags trong `doc-files/*.md`, title của trang có thể suy từ heading đầu tiên. Đường dẫn target HTML sau sinh docs cần được kiểm tra; không nên giả định mọi trang source Markdown đều giữ nguyên đuôi `.md` khi publish.

**Dùng đúng công cụ:**

- `[Type#member]` cho links có nghĩa Java symbol; `javadoc` giải quyết theo source/module context.
- `[text][Type##fragment]` cho một anchor có thật và ổn định trong docs của type/module/package.
- `[text](relative-or-absolute-url)` cho một trang HTML/tài liệu ngoài hoặc file guide, sau khi đã kiểm tra target.
- `{@snippet ...}` khi muốn hiển thị và liên kết các đoạn code mẫu với khả năng đặc biệt; không coi text trong một code fence là JavaDoc reference link tự động.

## 14. Di trú từ `/** ... */` sang `///` mà không làm mất links

Một comment truyền thống vẫn hợp lệ trên JDK 27:

```java
/**
 * Truy xuất {@link java.util.List} và xem
 * {@linkplain java.util.Map một Map}.
 *
 * @see java.util.Set
 */
public interface LegacyDocumentation {}
```

Có thể biểu đạt tự nhiên hơn bằng Markdown comments:

```java
/// Truy xuất [java.util.List] và xem
/// [một Map][java.util.Map].
///
/// @see java.util.Set
public interface MarkdownDocumentation {}
```

**Không cần di trú toàn bộ codebase chỉ để sử dụng JEP 467.** Hai dạng doc comments được hỗ trợ trên cùng một phiên bản JDK; có thể chuyển dần theo từng class, kèm kiểm thử documentation links.

### 14.1. Những thứ phải giữ nguyên khi đổi dạng comment

- **Java target và method signature**: `{@link Type#method(int)}` chuyển thành `[Type#method(int)]`, không bỏ mất overload information.
- **Nhãn dễ hiểu**: `{@linkplain Type mô tả}` gần với `[mô tả][Type]`.
- **Block tags**: `@param`, `@return`, `@throws`, `@since`, `@deprecated`, `@see`, `{@inheritDoc}` vẫn có mục đích riêng.
- **Module/package context**: chuyển comment sang file khác có thể đổi tên type resolve được; xem lại imports và fully qualified names.
- **Code examples**: `{@link}` nằm trong code span sẽ không được hiểu là tag; đặt prose links ngoài code spans.
- **Accessibility**: Markdown GFM simple tables không thay tất cả bảng HTML có caption và requirements đặc biệt.
- **DocLint**: warnings mới về missing tags/reference phải được xử lý, không suppress bừa.

### 14.2. Không phụ thuộc mã HTML do một bản JDK sinh ra

Chuyển từ tool JDK 23 sang JDK 25/27 có thể thay CSS, layout module docs, HTML structure hoặc các chi tiết rendering. Đánh giá **theo tiêu chí người dùng**: link dẫn đúng API, nhãn dễ hiểu, anchor ổn định, output có thể truy cập. Không yêu cầu byte-for-byte HTML giống nhau giữa các bản JDK.

Khi rename `ClassName`, di chuyển package hoặc đổi `method(Type)`, **không kỳ vọng Markdown link tự được cập nhật theo code refactoring**. IDE có thể hỗ trợ một số thao tác, nhưng CI chạy `javadoc` là nguồn kiểm tra có thể tái lập.

## 15. Quy trình kiểm tra liên kết trong CI/CD

```mermaid
flowchart TD
    A["Source Java 23+ có /// comments"] --> B["Compile: declaration/module graph"]
    B --> C["javadoc -Xdoclint:all -Werror"]
    C --> D{"Type/member references resolve?"}
    D -- "Không" --> E["Sửa import, signature hoặc dependency"]
    E --> C
    D -- "Có" --> F["Sinh module/package/type HTML"]
    F --> G["Kiểm tra local href và fragments"]
    G --> H["Kiểm tra external links + docs version"]
    H --> I{"Links và accessibility đạt?"}
    I -- "Không" --> E
    I -- "Có" --> J["Publish versioned API docs"]
```

Một pipeline thực tế nên:

1. **Pin toolchain** và ghi `java -version` / `javadoc --version`, build ID, `--release`/module source path.
2. Có đầy đủ dependency graph trong `--module-path`/`--class-path`, `requires` và metadata cho external documentation.
3. **Biên dịch source** trước, bật `-Xlint:dangling-doc-comments` khi cần tìm doc comments bị cắt mạch.
4. **Sinh tài liệu** với `-Xdoclint:all -Werror` cho đúng module/package public API.
5. **Chạy local link checker**: mọi `href` tới module/package/type/member phải có trang/fragment hợp lệ trong artifact.
6. **Kiểm tra URL bên ngoài** sau publish bằng policy có giới hạn retry/timeouts; không để link checker tùy ý truy cập địa chỉ nội bộ nhạy cảm.
7. **Review thủ công** trang docs quan trọng: label readable, code-font hợp lý, headings, keyboard/screen-reader accessibility.
8. Publish **versioned docs** kèm `element-list` để downstream libraries dùng `-link`/`-linkoffline`.
9. Lưu audit evidence: JDK build, warnings, artifact digest, link-checker result, approval.

| Gate | Điều kiện PASS | Khi FAIL |
| --- | --- | --- |
| Source compile | Java declarations/module graph hợp lệ | Sửa source/dependencies |
| JavaDoc references | Không unresolved `Type#member` | Sửa symbol/overload/scope |
| DocLint | `-Xdoclint:all -Werror` không lỗi | Sửa comments, không tắt linter |
| Local HTML | Không missing files/anchors | Sửa publishing/docs scope |
| External HTML | `element-list` đúng release, links reachable | Sửa `-link`/`-linkoffline` và URL |
| Accessibility | Link labels có nghĩa, HTML đáp ứng kiểm tra cần thiết | Chỉnh nội dung/cấu trúc |
| Version coherence | API links phù hợp minimum supported JDK | Điều chỉnh `--release` và docs target |

**Không lấy số HTML files tạo được làm KPI duy nhất.** Một trang `ApiLinks.html` có thể tồn tại nhưng link tới `lookup(char[])` không đúng overload. Chính các `href`/fragments là thứ phải đo.

## 16. Tình huống nâng cao: bảo trì API và khác biệt giữa JDK 23–27

### 16.1. Tên đơn trùng giữa nhiều packages

Nếu mã dùng cả hai kiểu có cùng simple name, hoặc khi source imports thay đổi trong refactor, `[List]` có thể mơ hồ. Ghi `[java.util.List]` hoặc tên fully qualified của library khác cho rõ. Tương tự, JavaDoc trong `module-info.java` thường nên dùng fully qualified references vì không có imports kiểu class source.

### 16.2. Link tới method bị đổi tên hoặc thêm overload

Giả sử v1 có `Cache#read(String)`, v2 đổi thành `Cache#get(String)`. Reference `[Cache#read(String)]` không tự viết lại khi method bị rename. Chạy `javadoc` sau đổi API để phát hiện docs hỏng.

Nếu sau này thêm `read(byte[])`, một link `[Cache#read]` không ghi signature có thể mơ hồ. Vì vậy nên **đặt parameter types ngay cả khi hiện chỉ có một overload** trong public API docs.

### 16.3. Doclet không nhìn thấy class của module khác

`-link` cung cấp external HTML metadata, **không thay Java source/module dependency resolution**. Khi link tới `com.example.commons.api.Parser`, phải:

- Đảm bảo target class hiện diện trong đúng phiên bản dependency.
- Nếu ở named module, `module-info.java` có `requires` phù hợp và module exports public API.
- Đảm bảo Javadoc biết dependency qua module path/classpath.
- Đảm bảo external docs metadata tương thích bản dependency.
- Không mở rộng `--add-opens` hoặc `--add-exports` trên diện rộng chỉ vì tài liệu chưa resolve.

### 16.4. Mốc Java 23 vẫn còn giá trị dù API khác tiếp tục phát triển

JEP 467 (Javadoc Markdown) **ổn định từ Java 23**; không liên quan tới việc một API khác ở Java 23 có thể còn preview:

- **Class-File API**: JEP 466 *Second Preview* ở Java 23; JEP 484 *Final* ở Java 24.
- **Stream Gatherers**: thành chuẩn từ Java 24; link tới `Gatherer` phải dựa vào platform API của JDK phù hợp.
- **Virtual threads**: chuẩn từ Java 21; JDK 24 cải tiến pinning (JEP 491) nhưng Javadoc link chỉ mô tả symbol, không chứng minh runtime behavior.
- **AOT, mật mã hậu lượng tử**: API/flags có thể phụ thuộc JDK version; liên kết tới type mới **chỉ hợp lệ** nếu toolchain biết type đó.

Một Markdown viewer độc lập (GitHub/IDE renderer/CommonMark thuần) **không tự hiểu `[String#chars()]` là symbol link**. Cần dùng **standard doclet JDK 23+** và kiểm tra HTML.

## 17. Checklist thực hành

- [ ] Dùng JDK **23+** cho `///` Markdown documentation comments, **không cần `--enable-preview`**.
- [ ] Đặt `///` liên tiếp, sát khai báo; dòng trống trong comment vẫn là `///`.
- [ ] Link type bằng `[Type]` hoặc `[package.Type]`; khi scope mơ hồ, dùng fully qualified.
- [ ] Link field/enum constant bằng `[Type#FIELD]`, **không** `Type.FIELD`.
- [ ] Link method bằng `[Type#method(ArgType)]`, gồm parameter types cho overload.
- [ ] Link constructor bằng `[Type#Type(...)]`, không dùng `#<init>`.
- [ ] Link array parameter bằng `[String#copyValueOf(char\[\])]`, không để raw `char[]`.
- [ ] Link package bằng `[java.util]`, link module bằng `[java.base/]` có `/` cuối.
- [ ] Dùng `[module/package.Type#method(...)]` nếu cần định danh rõ module.
- [ ] Link nested type bằng `[java.util.Map.Entry]`, không `Map#Entry`.
- [ ] Không tự bịa link tới method parameter hoặc record component declaration bằng `#param`; dùng `@param` hoặc accessor.
- [ ] Dùng `[nhãn tự nhiên][Type#member]` cho prose và `[Type]` cho symbol monospace.
- [ ] Không bọc nguyên Markdown link vào code span nếu muốn tạo hyperlink.
- [ ] Giữ `{@link}`, `{@linkplain}`, `@see` khi phù hợp; chúng vẫn được hỗ trợ.
- [ ] User-defined `[label]: URL` phải trong cùng comment và cùng part; tránh dùng trong summary sentence đầu.
- [ ] Tránh đặt explicit label trùng tên Java element nếu muốn giữ implicit Java link.
- [ ] Dùng `module-info.java`/`package-info.java` cho module/package public docs.
- [ ] Với external library, cung cấp Java dependency graph và `-link`/`-linkoffline` metadata.
- [ ] Dùng `javadoc -Xdoclint:all -Werror`; không che lỗi reference.
- [ ] Kiểm tra `href`, overload fragments và external URLs sau khi sinh docs.
- [ ] Pin docs/JDK version và giữ URL versioned khi publish.
- [ ] Review accessibility/readability của link text và hiệu quả điều hướng.
- [ ] Không nhầm Javadoc Markdown JEP 467 với Class-File API JEP 466 preview.

## 18. Câu hỏi ôn tập

**1. Javadoc Markdown `///` của Java 23 có cần preview flag không?** Không. Đây là tính năng chính thức của **JEP 467**, tiếp tục có trên JDK 24–27.

**2. `[java.base/]` và `[java.util]` khác gì?** Link đầu tới **module**, dấu `/` cuối phân biệt module; link sau tới **package**.

**3. Link tới field `CASE_INSENSITIVE_ORDER` của `String` viết sao?** `[String#CASE_INSENSITIVE_ORDER]`.

**4. Link tới hai overload của `String.valueOf` viết sao?** `[String#valueOf(Object)]` và `[String#valueOf(int)]`.

**5. Vì sao `[String#copyValueOf(char[])]` có thể bị Markdown parse sai?** Vì `[]` là Markdown syntax; cần `[String#copyValueOf(char\[\])]`.

**6. `[List]` được resolve nhờ gì?** Javadoc scope, chẳng hạn `import java.util.List`; có thể dùng `[java.util.List]` để không phụ thuộc import.

**7. Markdown links có dùng trong `@param` và `@return` được không?** Có; nhưng explicit definitions cần tuân thủ comment/part boundaries.

**8. `[một danh sách][List]` và `[List]` có cùng kiểu chữ không?** Không hẳn. Shortcut Java element link thường monospace; nhãn natural language thường plain font.

**9. `{@link Type#method()}` còn được hỗ trợ sau Java 23 không?** Có, cùng `{@linkplain}` và `@see`.

**10. Vì sao không đặt `[guide]` ở câu tóm tắt đầu rồi định nghĩa `[guide]: URL` phía sau?** Javadoc không hỗ trợ reference link trong câu đầu dựa vào user-defined definition phía sau; dùng inline URL.

**11. Dùng `[Map#Entry]` cho nested type được không?** Không đúng ý; phải `[java.util.Map.Entry]`.

**12. `javadoc -Xdoclint:all -Werror` có thay external link checker không?** Không. Javadoc kiểm tra symbols/doc syntax, không bảo đảm mọi URL bên ngoài luôn tồn tại.

**13. Java compiler chạy được nhưng Javadoc báo `reference not found` có hợp lý không?** Có. Documentation links có ràng buộc riêng; sửa symbol/import/target và giữ DocLint.

**14. Đổi package của một public class có thể làm docs hỏng không?** Có. Fully qualified links và external URLs có thể đổi; cần cập nhật, kiểm thử, giữ redirects khi có người dùng phiên bản cũ.

**15. Dùng tài liệu nào để xác định cú pháp hiện hành?** JEP 467 và **Javadoc Guide/Documentation Comment Specification JDK 27**, cùng toolchain publish thực tế.

## 19. Tài liệu tham khảo chính thức

1. [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): JDK 23, `///`, implicit Java references và links tới Java elements.
2. [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): hướng dẫn tại mốc feature xuất hiện.
3. [Oracle JDK 23 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): JavaDoc references, tags và scope.
4. [Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html): cú pháp module/package/type/field/method, array escapes và nhãn tự nhiên.
5. [Oracle JDK 27 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): reference grammar, constructors, nested types, explicit definition scoping và `##`.
6. [Oracle JDK 27 — The javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): `-Xdoclint`, `-Werror`, `-link`, `-linkoffline`, platform links và module-aware docs.
7. [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `-Xlint:dangling-doc-comments` và compilation options.
8. [Java SE 27 — java.util.List](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): type link.
9. [Java SE 27 — java.lang.String](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html): field `CASE_INSENSITIVE_ORDER`, methods `chars`/`copyValueOf`.
10. [Java SE 27 — java.base module](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/module-summary.html) và [java.util package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/package-summary.html): module/package link.
11. [JEP 466 — Class-File API (Second Preview)](https://openjdk.org/jeps/466), [JEP 484 — Class-File API (Final)](https://openjdk.org/jeps/484): phân biệt Javadoc Markdown Java 23 với Class-File API preview cùng thời.
12. [CommonMark Specification](https://spec.commonmark.org/0.31.2/): Markdown nền; Java symbol resolution là **extension của Javadoc standard doclet** chứ không phải cú pháp mặc định ở mọi viewer.

> **Ghi nhớ:** Trong Javadoc Markdown `///` từ **Java 23**, liên kết **module** bằng `[java.base/]`, **package** bằng `[java.util]`, **type** bằng `[String]`, **field** bằng `[String#CASE_INSENSITIVE_ORDER]`, **method** bằng `[String#chars()]` hoặc chữ ký đầy đủ như `[String#copyValueOf(char\[\])]`. Dùng `[nhãn][Type#member]` khi cần text dễ đọc; `{@link}`/`@see` vẫn được hỗ trợ. Luôn xác minh bằng **`javadoc -Xdoclint:all -Werror` và kiểm tra `href`/anchor trong HTML được sinh**, không chỉ bằng việc Java source biên dịch thành công.




