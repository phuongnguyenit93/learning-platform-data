# Sinh HTML và kiểm tra bố cục, liên kết, khả năng đọc

> **Chương: Javadoc Markdown — Java 23.** Từ **JDK 23**, **JEP 467 — Markdown Documentation Comments** cho phép standard doclet của `javadoc` chuyển các dòng tài liệu `///` sang HTML, đồng thời xử lý liên kết đến phần tử Java và những tag như `@param`, `@return`. Đây là **khả năng đã chính thức**, không phải preview và không cần `--enable-preview`. Bài tập trung vào công đoạn nhiều dự án bỏ sót: **sinh HTML đúng → kiểm tra cấu trúc → kiểm tra liên kết → đánh giá độ dễ đọc và khả năng tiếp cận → đưa kiểm tra vào CI**. Tại **29/11/2026**, cách làm vẫn áp dụng cho Javadoc của **JDK 25 LTS và JDK 27**; chọn JDK/vendor còn nhận cập nhật bảo mật và đối chiếu options với phiên bản đang chạy.

## 1. Mục tiêu và tiêu chuẩn hoàn thành

Sau bài học, người đọc cần có thể:

1. Tạo bộ tài liệu HTML bằng `javadoc` từ class, package, file Markdown trong `doc-files` và trang overview.
2. Phân biệt **biên dịch Java source** và **dựng tài liệu API**; kiểm tra đúng toolchain để không bỏ sót comment `///`.
3. Hiểu cấu trúc output, navigation, type/member pages, summary và liên kết JDK/third-party.
4. Xác thực liên kết Java như `[List]`, `[String#strip()]` và liên kết Markdown ngoài, kể cả khi build offline.
5. Dùng `-Xdoclint:all` và `-Werror` có kiểm soát, kết hợp kiểm tra HTML trong trình duyệt.
6. Đánh giá **heading hierarchy, đoạn văn, bảng, ví dụ code, độ tương phản, bàn phím và accessibility**.
7. Tạo test gate cho **layout, link integrity, readability, tính tái lập và khả năng bảo trì**.
8. Chẩn đoán lỗi: thiếu tài liệu, link sai, code fence hiện thành text, mất đoạn vì ngắt `///`, sai encoding, trang HTML thiếu navigation.

### Tiêu chí nghiệm thu

| Trục | Bằng chứng phải có | Không đủ để tuyên bố PASS |
| --- | --- | --- |
| **Build** | Lệnh `javadoc` hoàn tất, output HTML tồn tại, log được lưu | Chỉ có source `.java` compile thành công |
| **Coverage** | Class, package, overview, guide có trang tương ứng | Một file `index.html` trống/thiếu nội dung |
| **Layout** | Header, heading, list, code block, bảng hiển thị đúng | Chỉ thấy dấu `///` trong source |
| **Links** | Type/member links, package navigation, external references hoạt động | Chỉ kiểm tra chuỗi `href=` có tồn tại |
| **Readability** | Tên API, tóm tắt, mô tả, ví dụ, mã UTF-8 rõ ràng | Tool không báo warning |
| **Accessibility** | Có cấu trúc heading, keyboard navigation, alt text, bảng có semantics phù hợp | `-Xdoclint:accessibility` không báo lỗi nhưng chưa xem bằng mắt |
| **Maintenance** | CI tái tạo docs với cùng JDK/tooling, có người duyệt | Chạy thủ công một lần rồi lưu HTML cũ vô thời hạn |

## 2. Đường đi từ source đến trang tài liệu

```mermaid
flowchart TD
    A["Java source: ///, /** ... */, @tags"] --> D["Javadoc standard doclet JDK 23+"]
    B["package-info.java và doc-files/*.md"] --> D
    C["overview.md và compiler/module options"] --> D
    D --> E["Parse Java + resolve symbols + CommonMark"]
    E --> F["HTML, navigation, CSS, search index"]
    F --> G["DocLint / link validation"]
    G --> H["Browser: bố cục, accessibility, khả năng đọc"]
    H --> I{"Đủ các gate?"}
    I -->|Có| J["Publish tài liệu phiên bản đã kiểm thử"]
    I -->|Chưa| K["Sửa source/docs options và sinh lại"]
    K --> D
```

**Ba mức cần tách biệt:**

- **Source compatibility:** `javac` biên dịch mã dùng API Java tương ứng với `--release`. `///` là documentation comment, không tự khiến chương trình cần preview class-file format.
- **Documentation compatibility:** `javadoc` chuẩn từ **JDK 23 trở lên** đọc `///`, nội dung CommonMark và Java element references. Có thể biên dịch code target Java 21 nhưng dùng tool tài liệu mới hơn, nếu đã xác minh pipeline.
- **Output usability:** HTML sinh thành công chưa chứng minh nội dung tốt. JavaDoc có thể hiển thị **Markdown sai ý tác giả thành text thường mà không báo lỗi**, cần đánh giá output thực.

### 2.1. Cách Javadoc tiếp nhận Markdown

- Dùng **các dòng `///` liên tiếp** ngay trước declaration. Muốn ngắt đoạn, sử dụng một **dòng `///` trống**, không chèn dòng trắng vật lý làm tách comment.
- Nội dung được xử lý theo **CommonMark**, kèm mở rộng JavaDoc cho **links đến phần tử Java**, **block/inline tags**, **GFM-style simple pipe tables**.
- Các file Markdown ở `doc-files` được dựng như tài liệu bổ sung của package; file `.md` cho **overview** được standard doclet hỗ trợ.
- JavaDoc **không là một trình Markdown website tổng quát**: không giả định hỗ trợ YAML front matter của Pandoc, Mermaid renderer, toàn bộ GFM extensions hoặc syntax-highlighting plugin của GitHub.

### 2.2. Phiên bản cần xác minh

| Thành phần | Ví dụ | Vì sao phải ghi lại |
| --- | --- | --- |
| JDK/toolchain | `javadoc --version`, `javac --version` | Nhiều JDK cài song song có thể dẫn đến gọi sai bản |
| Release target của source | `javac --release 21` hoặc `--release 25` | Không đồng nhất target bytecode với phiên bản JavaDoc |
| Doclet | **Standard Doclet** | Custom doclet có thể không xử lý Markdown như chuẩn |
| Source tree | `src/org/example/docs` | Quyết định package/class pages và đường dẫn assets |
| Encoding | `-encoding UTF-8`, `-charset UTF-8` | Tránh lỗi tiếng Việt, dấu/ký tự Unicode |
| External docs | `-link` / `-linkoffline` | Liên kết đến APIs ngoài cây source được tài liệu hóa |
| Visibility | `--show-types`, `--show-members` | Thay đổi những declarations xuất hiện trên site |

## 3. Dự án mẫu: một API nhỏ nhưng đủ các trang

Bài thực hành dùng package **`org.example.docs`** gồm một public class, một package comment, một hướng dẫn Markdown bổ sung và một trang tổng quan.

```text
demo-javadoc/
├── src/
│   └── org/example/docs/
│       ├── TextLabels.java
│       ├── package-info.java
│       └── doc-files/
│           └── guide.md
├── docs/
│   └── overview.md
└── build/
    ├── classes/          (được javac tạo)
    └── apidocs/          (được javadoc tạo)
```

**Các tệp trên là ví dụ để người học tự tạo.** Trong STEP_4 của module, bài chỉ được lưu ở đúng Markdown đã giao; không tạo những file source hay thư mục bên ngoài.

### 3.1. `src/org/example/docs/TextLabels.java`

~~~~java
package org.example.docs;

import java.util.List;
import java.util.Objects;

/// Cung cấp phép chuẩn hóa nhãn bằng [String#strip()].
///
/// Phương thức [#clean(List)] tạo một [List] mới:
///
/// - Bỏ khoảng trắng ở đầu và cuối mỗi nhãn.
/// - Loại nhãn rỗng sau khi chuẩn hóa.
/// - Giữ thứ tự của những nhãn còn lại.
///
/// # Ví dụ
///
/// ~~~java
/// var labels = TextLabels.clean(List.of(" Lan ", "", "Minh "));
/// // labels.equals(List.of("Lan", "Minh")) == true
/// ~~~
///
/// Đọc thêm [hướng dẫn chi tiết][org.example.docs].
///
/// @since 1.0
public final class TextLabels {
    private TextLabels() { }

    /// Loại các nhãn rỗng và trả lại dữ liệu đã chuẩn hóa.
    ///
    /// @param raw các nhãn; danh sách và mọi phần tử đều khác `null`
    /// @return danh sách mới, không chứa chuỗi rỗng
    /// @throws NullPointerException nếu `raw` hoặc phần tử là `null`
    public static List<String> clean(List<String> raw) {
        Objects.requireNonNull(raw, "raw");

        return raw.stream()
                .map(s -> Objects.requireNonNull(s, "element").strip())
                .filter(s -> !s.isEmpty())
                .toList();
    }
}
~~~~

**Điểm kiểm tra của ví dụ:** liên kết `[String#strip()]`, `[#clean(List)]`, `[List]`, đoạn mô tả, danh sách, code fence và các tag `@param`, `@return`, `@throws`. Số `1.0` trong `@since` là **phiên bản thư viện minh họa**, không phải Java SE 1.0.

**Chú ý:** liên kết [org.example.docs] ở comment trên được standard doclet hiểu như package reference. Nếu muốn đặt link đến file guide cụ thể, hãy sử dụng **relative URL đã xác nhận sau khi sinh HTML**, thay vì tin rằng tên một package sẽ tự dẫn tới `doc-files/guide.html`.

### 3.2. `src/org/example/docs/package-info.java`

~~~~java
/// Gồm những tiện ích xử lý văn bản nhỏ, dễ kiểm thử.
///
/// - API chính là [TextLabels].
/// - Ví dụ sử dụng nằm trong phần tài liệu bổ sung.
///
/// Package mô tả được viết bằng **Javadoc Markdown**.
package org.example.docs;
~~~~

`package-info.java` là nơi phù hợp để mô tả package. Không nên tạo `package.html` mới chỉ vì tài liệu cũ dùng dạng đó; file `package.html` được giữ để tương thích lịch sử nhưng `package-info.java` là hướng hiện hành.

### 3.3. `src/org/example/docs/doc-files/guide.md`

~~~~markdown
# Sử dụng TextLabels

Trang này bổ sung hướng dẫn cho package `org.example.docs`.

- Đầu vào là danh sách nhãn.
- Chuẩn hóa không sửa danh sách cũ.
- Các phần tử `null` bị từ chối.

## Ví dụ

```java
var values = org.example.docs.TextLabels.clean(
        java.util.List.of(" Lan ", "", "Minh "));
```

Xem kiểu API [TextLabels][org.example.docs.TextLabels].

Không dùng file này để lưu khóa bí mật hay thông tin vận hành nội bộ.
~~~~

**Vì sao dùng outer fence `~~~~markdown`?** File hướng dẫn có inner code fence ```java`. Trong bài học, dùng fence khác ký tự để ví dụ Markdown lồng nhau hiển thị đúng. Trong file `guide.md` thực tế, người học chỉ chép **nội dung nằm trong khối**, không chép dòng `~~~~markdown`.

Javadoc hỗ trợ `doc-files/*.md` và suy **page title từ heading đầu tiên**; không dựa vào YAML front matter. Trang này giúp kiểm tra khả năng đọc của tài liệu dài hơn comment method.

### 3.4. `docs/overview.md`

~~~~markdown
# Tài liệu TextLabels

Đây là phần tổng quan của thư viện minh họa.

## Điểm bắt đầu

Đọc package [org.example.docs] và class
[org.example.docs.TextLabels] để xem API chính.

## Phạm vi

Thư viện chỉ thực hiện xử lý chuỗi Java tiêu chuẩn; không dùng
preview feature của Java 23.
~~~~

Tệp overview được cung cấp qua **`-overview docs/overview.md`** cho standard doclet; không đặt tùy tiện nó ở `src/.../doc-files` nếu mục đích là trang tổng quan toàn bộ thư viện.

## 4. Sinh HTML bằng `javac` và `javadoc`

### 4.1. Xác minh toolchain

```sh
java --version
javac --version
javadoc --version
```

**Yêu cầu:** dùng JDK **23+** cho JavaDoc Markdown. Khi triển khai thật cuối 2026, ưu tiên **JDK 25 LTS** hoặc một JDK được vendor duy trì; nếu học đúng Java 23 thì dùng JDK 23 trong lab riêng. Không cần `--enable-preview` chỉ vì comment `///`.

### 4.2. Biên dịch nguồn Java với release target rõ ràng

Các lệnh ví dụ dành cho Bash/POSIX, thực hiện từ root `demo-javadoc/`:

```sh
mkdir -p build/classes

# Nếu compiler là JDK 25 nhưng vẫn muốn hỗ trợ runtime 21:
javac --release 21 -encoding UTF-8 \
  -d build/classes \
  src/org/example/docs/TextLabels.java \
  src/org/example/docs/package-info.java
```

**Giới hạn:** `--release 21` kiểm tra ngôn ngữ/API/class-file target, **không làm JavaDoc 21 tự hiểu `///`**. Javadoc vẫn phải dùng JDK 23+ để render. Khi muốn dùng API chỉ có ở JDK 25, phải nâng release target và minimum runtime một cách chủ động.

### 4.3. Sinh HTML, bật kiểm tra nghiêm ngặt

```sh
mkdir -p build/apidocs

javadoc \
  -encoding UTF-8 \
  -charset UTF-8 \
  -Xdoclint:all \
  -Werror \
  -d build/apidocs \
  -sourcepath src \
  -overview docs/overview.md \
  -doctitle "TextLabels API" \
  org.example.docs
```

**Giải nghĩa từng phần:**

| Option | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| `-encoding UTF-8` | Đọc source Java và nội dung với encoding rõ | Có dấu tiếng Việt/Unicode |
| `-charset UTF-8` | Charset của HTML đầu ra | Cần xem đúng ở trình duyệt |
| `-Xdoclint:all` | Bật các nhóm checks `accessibility, html, missing, reference, syntax` | Kiểm thử docs nghiêm túc |
| `-Werror` | Biến warning thành lỗi của `javadoc` | Làm release gate sau khi đã xử lý nợ docs |
| `-d build/apidocs` | Nơi xuất HTML/assets | Tách output khỏi source, dễ kiểm soát |
| `-sourcepath src` | Nơi tìm Java packages | Dự án non-modular, source layout đơn giản |
| `-overview docs/overview.md` | Dùng Markdown làm overview | Có tài liệu giới thiệu toàn bộ API |
| `-doctitle "TextLabels API"` | Tiêu đề trang overview/nhóm | Hỗ trợ định vị site |
| `org.example.docs` | Package được đưa vào tài liệu | Giới hạn phạm vi để bảo vệ public API |

**Không phải dự án nào cũng có thể bật ngay `-Xdoclint:all -Werror`:** nếu source đang thiếu JavaDoc nhiều thành viên public/protected, cần sửa warnings hoặc áp dụng chính sách kiểm tra theo giai đoạn. Không khuyến nghị tắt toàn bộ DocLint chỉ để CI xanh.

### 4.4. Output mẫu (cấu trúc tương đối)

Sau khi standard doclet hoàn tất, mong đợi những entrypoints thường gặp:

```text
build/apidocs/
├── index.html
├── overview-summary.html
├── org/example/docs/
│   ├── package-summary.html
│   ├── TextLabels.html
│   └── doc-files/
│       └── guide.html
├── index-all.html hoặc các trang index tương ứng
├── search.html / index metadata (tùy JDK)
└── script/style/assets do doclet sinh
```

**Không hardcode mọi file hỗ trợ:** CSS/JS/search index và đường dẫn navigation có thể thay đổi theo JDK/doclet. Kiểm tra **những trang nội dung chính** và liên kết thực thay vì so toàn bộ directory listing.

### 4.5. Điều gì không được chứng minh bằng một exit code bằng 0?

- Các bảng Markdown có thể bị parse thành đoạn văn nếu thiếu dòng separator.
- Code fence thiếu dòng đóng có thể khiến phần còn lại thành **một khối mã lớn**.
- Một link URL ngoài có thể trỏ tới site đã chuyển hoặc bị giới hạn truy cập.
- Tóm tắt API có thể dài hoặc tối nghĩa trên trang *Summary*, dù method detail đầy đủ.
- Một đoạn `///` không liền mạch có thể bị bỏ gần hết.
- HTML không nhất thiết đọc tốt trên màn hình nhỏ, khi phóng to hoặc bằng screen reader.

**Vì vậy, pipeline còn bước kiểm tra HTML thực tế.**


## 5. Kiểm tra bố cục sau khi sinh HTML

### 5.1. Bắt đầu từ trang người đọc sẽ mở, không chỉ từ tên file

Sau bước `javadoc`, mở `build/apidocs/index.html` trong trình duyệt, sau đó di chuyển bằng **navigation của tài liệu**:

1. Từ overview tới package `org.example.docs`.
2. Từ package summary tới class `TextLabels`.
3. Từ class summary tới member `clean(List)`.
4. Từ trang type về package rồi tới `doc-files/guide.html` nếu đã dẫn link.
5. Trở về overview, thử mục Index/Search và navigation bằng bàn phím.

**Điều cần xác nhận:** người chưa biết codebase có thể tìm được method công khai trong vài thao tác, hiểu nó làm gì và quay lại trang ngữ cảnh mà không cần đoán đường dẫn file HTML.

### 5.2. Kiểm tra từng vùng trang

| Vùng | Bằng chứng PASS | Vấn đề cần phát hiện |
| --- | --- | --- |
| **Page title** | Tab trình duyệt và heading mô tả đúng thư viện/type | Tên site chung chung, sai version |
| **Navigation** | Overview, Package, Class, Index/Search dẫn đúng nơi | Menu ẩn, link dead, target nhầm package |
| **Package summary** | Mô tả gói và public API hiện đủ | `package-info.java` không được đưa vào docs |
| **Type summary** | Summary sentence của `TextLabels` ngắn, đúng chức năng | Mô tả dài làm tràn list/card hoặc thiếu tóm tắt |
| **Member summary** | `clean(List)` có link tới detail | Overload link nhầm, tên method không resolve |
| **Member detail** | Param/return/throws có nội dung chính xác | Bỏ mất tags hoặc tag hiển thị raw |
| **Markdown heading** | Bố cục “Ví dụ” đúng cấp và vị trí | Heading HTML tự tạo cấp sai theo doclet context |
| **Code sample** | Dấu khoảng trắng, xuống dòng, ký tự code hiển thị đúng | Fence thiếu đóng, text bị dính dòng |
| **Tables** | Cột phân biệt được, không mất nội dung ở mobile | Cột quá rộng, thiếu caption/headers |
| **Guide** | Markdown từ `doc-files` thành trang bổ sung | Guide không được copy/convert |
| **Overview** | Có mục đích, điểm bắt đầu và link tới API | Trang mở đầu rỗng hoặc trang tổng quan quá dài |
| **Footer/version** | Phiên bản tài liệu, copyright hoặc thông tin liên quan rõ | Site đã cập nhật nhưng vẫn giới thiệu API cũ |

### 5.3. Chế độ xem quan trọng

Không dừng ở một ảnh chụp màn hình desktop. Kiểm tra ít nhất:

- **Desktop thông thường**: summary list, signatures và navigation.
- **Chiều rộng cửa sổ hẹp**: không mất link, controls hoặc phần chữ vì cắt ngang.
- **Zoom 200%**: code blocks có cơ chế cuộn ngang hợp lý, text không chồng nhau.
- **Light/dark theme** nếu docs có hỗ trợ: màu chữ, code, link và focus vẫn đọc rõ.
- **Chỉ dùng bàn phím**: Tab qua menu, links và search; Enter kích hoạt; focus indicator nhìn thấy.
- **Screen reader hoặc kiểm thử ngữ nghĩa** khi tài liệu phục vụ công chúng hoặc có yêu cầu accessibility.

Nếu tài liệu dùng **CSS tự chỉnh**, lặp lại các phép thử. Một thay đổi CSS nhỏ có thể phá layout/responsiveness mà không phát sinh DocLint warning.

### 5.4. Tóm tắt API là một phần bố cục

Ở trang API JavaDoc, phần mô tả đầu tiên của một khai báo còn được dùng làm **summary** trong danh sách. Nên viết câu đầu tiên **ngắn, đủ nghĩa và nói kết quả/hợp đồng chính**.

Ví dụ:

| Summary | Nhận xét |
| --- | --- |
| “Cung cấp phép chuẩn hóa nhãn bằng cách bỏ khoảng trắng và loại phần tử rỗng.” | Có thể hiểu khi đứng một mình |
| “Hàm này xử lý dữ liệu.” | Quá chung, không giúp người đọc chọn API |
| “Đầu tiên kiểm tra null, sau đó ... (liệt kê 20 bước)” | Dài, lẫn implementation detail với hợp đồng |
| “Trả về dữ liệu bất biến.” | Chỉ đúng nếu implementation bảo đảm, không được phỏng đoán |

Đặt **preconditions, side effects, nullability, exception contract và concurrency properties** vào nội dung chi tiết. Người đọc cần nhìn vào method summary để quyết định có nên mở trang detail.

## 6. Kiểm tra liên kết: Java symbols, anchors, URL ngoài

Liên kết là phần dễ hỏng nhất khi docs có **nhiều release, nhiều modules, overloads hoặc external dependencies**.

### 6.1. Các loại link và phương pháp kiểm tra

| Loại | Ví dụ trong `///` | Cách xác minh |
| --- | --- | --- |
| **Type** | `[List]` hoặc `[java.util.List]` | Link tới trang Java SE `java.util.List` |
| **Method** | `[String#strip()]` | Link tới đúng anchor method, không chỉ class `String` |
| **Method trong class** | `[#clean(List)]` | Link tới `TextLabels.clean(List)` |
| **Field** | `[String#CASE_INSENSITIVE_ORDER]` | Link tới field, không nhầm method |
| **Package** | `[org.example.docs]` | Link tới package summary |
| **Module** | `[java.base/]` | Link tới module documentation |
| **Custom caption** | `[mô tả][List]` | Text dễ hiểu và đích resolve đúng |
| **Method array parameter** | `[String#copyValueOf(char\[\])]` | Escape dấu ngoặc vuông để Markdown parser không hiểu nhầm |
| **Relative page** | Link tới `doc-files/guide.html` nếu phù hợp context | Kiểm tra URL thật sau khi build |
| **External web** | `[OpenJDK](https://openjdk.org/)` | Trả về trang hiện hành, không yêu cầu quyền nội bộ |

**Không suy link đúng chỉ từ màu xanh hoặc gạch chân.** Mở link rồi kiểm tra **tên trang, method signature và anchor**. Một URL có thể trả HTTP 200 nhưng dẫn sai phiên bản, sai class hoặc sai overload.

### 6.2. Khi dùng tên ngắn bị ambiguity

Giả sử class `List` được import đúng từ `java.util`, `[List]` có thể được resolve. Nhưng khi có nhiều type cùng tên từ các packages khác nhau, tên rút gọn có thể gây nhầm lẫn.

Hướng xử lý:

- Dùng **fully qualified** `[java.util.List]` cho reference quan trọng nếu ambiguity.
- Với methods overloaded, nêu **parameter types** để chọn chính xác.
- Kiểm tra `import` của source, module readability và dependency path dùng khi dựng docs.
- Khi link bên ngoài source được document, cần có **external docs link configuration** phù hợp.

### 6.3. Liên kết tới tài liệu Java SE và thư viện khác

Javadoc hiện đại có thể tạo **platform API links mặc định** cho những class Java SE, trừ khi tắt bằng `--no-platform-links`. Đối với thư viện ngoài, dùng `-link` trỏ tới **root của bộ JavaDoc đã được xuất bản**, không phải trang class cụ thể.

Ví dụ minh họa với URL **placeholder**:

```sh
javadoc \
  -d build/apidocs \
  -sourcepath src \
  -link https://docs.example.org/library/api/ \
  org.example.docs
```

**Lưu ý:**

- `https://docs.example.org/library/api/` **chỉ là placeholder**, thay bằng root docs thực; môi trường chạy phải có network nếu muốn `-link` truy cập metadata của external docs.
- `-link` cần metadata do Javadoc phát hành (chẳng hạn `element-list`), không chỉ một website HTML bất kỳ.
- Nếu dùng `--no-platform-links`, link Java SE có thể không còn được tạo tự động. Chỉ dùng khi có lý do cụ thể, và kiểm tra link regression.
- Nếu link API cũ và API mới của một dependency, **đảm bảo URL phản ánh đúng phiên bản bạn hỗ trợ** để tránh dẫn tới method không còn tồn tại.

### 6.4. Build offline bằng `-linkoffline`

Khi CI không có Internet nhưng có **bản metadata `element-list` hoặc `package-list` đã được tải và quản lý**, dùng:

```sh
javadoc \
  -d build/apidocs \
  -sourcepath src \
  -linkoffline https://docs.example.org/library/api/ vendor-docs/ \
  org.example.docs
```

Ở đây:

- Tham số **thứ nhất** là **URL root** được nhúng vào những liên kết HTML.
- Tham số **thứ hai** chỉ thư mục chứa **`element-list`/`package-list` đã có sẵn**, không phải nơi xuất HTML hiện tại.
- `vendor-docs/` là **đường dẫn mẫu**: cần chuẩn bị metadata thực, đúng bản thư viện và layout.
- **Offline build thành công không chứng minh external website đang online**. Khi publish, cần kiểm tra links ngoài từ môi trường có network hoặc một quy trình link-check riêng.

Không tự chỉnh `element-list` hoặc `package-list` bằng tay để “cho tool qua lỗi”. Chúng là metadata do JavaDoc sinh ra; mismatch với site thật khiến link hỏng sau publish.

### 6.5. Link tới section bằng anchor/ID

JavaDoc Markdown có cú pháp liên kết tới anchors của trang đã sinh, ví dụ:

```text
[access mode restrictions][MemoryLayout##access-mode-restrictions]
```

Khi dùng section anchor:

1. Xác nhận tên ID thật trong output HTML; không suy chuỗi Unicode/chữ hoa sẽ được normalize giống renderer khác.
2. Tránh phụ thuộc anchors phát sinh từ heading text dễ đổi.
3. Ưu tiên link tới Java element ổn định nếu có thể.
4. Thêm test click/resolve cho các anchors quan trọng.

### 6.6. Link checker nên báo những loại lỗi nào?

| Kiểm tra | Kết luận |
| --- | --- |
| `href` trỏ tới file HTML nội bộ không tồn tại | **FAIL** |
| Link fragment `#method-id` không có trong target HTML | **FAIL** |
| JavaDoc symbol reference không resolve | **FAIL hoặc warning** theo mức DocLint được chọn |
| URL ngoài trả 404/410 khi kiểm tra | **FAIL hoặc triage** tùy policy |
| URL ngoài trả 403/429 do auth/rate-limit | **Không tự kết luận broken**; đánh dấu cần kiểm tra có chủ đích |
| URL ngoài chuyển hướng 301/302 | Cân nhắc cập nhật canonical URL, kiểm tra vẫn tới nội dung đúng |
| Link đúng HTTP nhưng vào version cũ | **Logic error** dù status 200 |
| Link tới trang nội bộ nhưng access cần đăng nhập | Chọn public/private site đúng đối tượng |

Một bộ link checker có thể cần **base URL** hoặc web server tĩnh để resolve đường dẫn tương đối. Không tự coi file `index.html` mở được qua `file://` đồng nghĩa tất cả URLs sau deploy sẽ đúng khi host dưới subpath hay CDN.

## 7. Khả năng đọc và accessibility: ngoài phạm vi DocLint thuần túy

### 7.1. Checklist cho nội dung dễ đọc

Một trang method đạt chất lượng thường có:

- **Câu tóm tắt rõ chức năng**, không mơ hồ.
- **Input/Output contract**: ý nghĩa tham số, giá trị trả về, xử lý `null`, empty list và ngoại lệ.
- **Ví dụ ngắn, đúng API**, tránh chép rất nhiều implementation detail.
- **Đoạn văn ngắn**, danh sách dùng khi cần phân nhóm, heading có thứ tự.
- **Liên kết đủ dùng**, không biến mỗi danh từ thành một link gây nhiễu thị giác.
- **Từ vựng thống nhất**, giải thích acronym và đơn vị đo.
- **Không phụ thuộc màu sắc đơn thuần** để biểu thị cảnh báo/lỗi.
- **Code/command có thể copy**, chỉ rõ các placeholder và giới hạn môi trường.
- **Unicode và dấu tiếng Việt đúng**, không bị lỗi encoding ở HTML.

**Lời khuyên thực hành:** thử giao trang cho một lập trình viên **không biết source code** và yêu cầu họ tìm “cách gọi method”, “kết quả với input rỗng” và “khi nào exception”. Nếu không trả lời nhanh được, docs cần cải thiện dù DocLint không báo lỗi.

### 7.2. Cấp heading, bảng, ảnh và code

| Thành phần | Cách làm | Điều phải kiểm tra |
| --- | --- | --- |
| Heading | Trong comment Markdown bắt đầu ở `#` và tăng cấp từ từ | JavaDoc sẽ điều chỉnh cấp heading vào cấu trúc trang; không tự viết `<h4>` để bù |
| Bảng đơn giản | GFM pipe table | Cột/nhãn đọc được trên mobile; accessibility đủ |
| Bảng phức tạp | HTML table có `<caption>`, headers phù hợp | Đừng đánh đổi semantics lấy Markdown ngắn |
| Hình minh họa | Dùng alt text mô tả ý nghĩa | `![sơ đồ ...](...)` hoặc `<img alt="...">`; không để thiếu `alt` |
| Trang trí thuần túy | Tránh ảnh vô nghĩa hoặc xử lý alt phù hợp | Không bắt screen reader đọc tên file vô ích |
| Khối mã | Fence có info string, chỉ rõ phiên bản API | Dòng dài có cách cuộn/đọc hợp lý |
| Link | Nhãn thể hiện đích đến | Tránh quá nhiều “xem tại đây” không có ngữ cảnh |
| Biểu tượng trạng thái | Đi kèm chữ | Người dùng không nhìn màu vẫn hiểu |

**Javadoc GFM pipe tables là dạng đơn giản**: nó không hỗ trợ captions và các tính năng accessibility nâng cao. Khi yêu cầu bảng có headers/associations/caption rõ, viết **HTML table semantic** và kiểm tra với DocLint.

### 7.3. Keyboard, zoom và hỗ trợ người dùng

Thực hiện một vòng kiểm tra thủ công:

1. Dùng **Tab** để điều hướng từ đầu trang tới link method rồi tới navigation cuối trang.
2. Quan sát **focus outline** và thứ tự tab hợp lý.
3. Dùng **Enter** trên link/search, không bắt người dùng click chuột.
4. Phóng to **200%**; kiểm tra overflow của code blocks và tables.
5. Ở cửa sổ hẹp, xác nhận menu điều hướng không bị mất.
6. Dùng screen reader/semantics inspector nếu site yêu cầu; tiêu đề phải đọc đúng thứ bậc.
7. Chuyển theme (nếu có), kiểm tra màu code/comment, link hover/focus.
8. Kiểm tra đọc tiếng Việt/Unicode và ký tự đặc biệt như `<`, `>`, `&` ở văn bản code.

**DocLint không chứng minh phù hợp WCAG toàn diện**, không test thứ tự keyboard focus, color contrast hoặc hành vi JavaScript tự chỉnh. Đối với docs public/regulated, dùng bộ đánh giá accessibility phù hợp và review thủ công.

### 7.4. Cách tùy biến CSS mà không phá bố cục

Javadoc cung cấp CSS mặc định. Nếu muốn thêm quy tắc riêng, **ưu tiên `--add-stylesheet`** để bổ sung/override có kiểm soát:

```sh
javadoc -d build/apidocs \
  --add-stylesheet docs/extra.css \
  -sourcepath src org.example.docs
```

**Mẫu CSS là tệp do dự án cung cấp**, không được tạo trong STEP_4 này. Với thay đổi lớn toàn bộ theme, có `--main-stylesheet` để dùng stylesheet thay thế, nhưng rủi ro bỏ mất styles/responsive behaviors mặc định cao hơn.

Không thêm `--add-script` và JavaScript bên thứ ba chỉ để tô màu code nếu không cần. Nếu có scripts/custom CSS, phải review bảo mật nguồn, quyền truy cập, tính tương thích CSP, keyboard navigation và upgrade JDK. Một số bản JDK hiện đại còn có **`--syntax-highlight`** cho snippets và phần HTML code được hỗ trợ; kiểm tra chính xác `javadoc --help` của bản bạn dùng thay vì tự gắn plugin cũ.


## 8. DocLint: kiểm tra đúng phạm vi, không đánh đồng với trình duyệt

**DocLint** là chức năng của Javadoc và `javac` để tìm những vấn đề phổ biến trong documentation comments. Standard doclet thường bật những kiểm tra mặc định; **`-Xdoclint:all` là cách yêu cầu tường minh tất cả nhóm**, giúp chính sách CI rõ ràng hơn.

### 8.1. Năm nhóm kiểm tra

| Nhóm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **`syntax`** | Cú pháp JavaDoc/tag và các ký tự cần xử lý | Tag sai hình thức, chuỗi không hợp lệ trong comment |
| **`reference`** | Tham chiếu đến Java elements và tag targets | Link method không tồn tại; `@param` sai tên |
| **`html`** | Các lỗi cấu trúc HTML thường gặp | Lồng block trong inline, thẻ thiếu đóng |
| **`accessibility`** | Một số lỗi accessibility trong HTML output | Ảnh thiếu alt, bảng HTML thiếu tiêu chí mô tả phù hợp |
| **`missing`** | Thiếu mô tả/JavaDoc tags theo visibility | Public method thiếu `@return` hoặc summary |

**DocLint có thể báo warning hoặc error** tùy loại. Không phải mọi nội dung “trông sai” đều bị coi là cú pháp Markdown không hợp lệ: CommonMark cho phép nhiều chuỗi như văn bản nguyên dạng.

Ví dụ, nếu người viết mong tạo một heading nhưng quên dấu cách sau `#`, CommonMark có thể hiển thị nguyên chuỗi thành đoạn văn. **Không nhất thiết có compiler error**. Tương tự, fence không đóng có thể làm cả phần sau bị hiển thị như code.

### 8.2. Bật kiểm tra tổng thể

```sh
javadoc -Xdoclint:all -Werror \
  -d build/apidocs -sourcepath src org.example.docs
```

Nếu codebase cũ có nhiều tài liệu bị thiếu và muốn **bắt đầu bằng các lỗi quan trọng**, có thể triển khai một giai đoạn ngắn với:

```sh
javadoc -Xdoclint:syntax,reference,html,accessibility \
  -Werror -d build/apidocs \
  -sourcepath src org.example.docs
```

Sau đó bổ sung `missing` khi đã dọn nợ docs. Cách này cần owner và deadline; **không khuyến nghị `-Xdoclint:none` làm chế độ production mặc định**.

### 8.3. Hiểu đúng `-Werror`

`-Werror` khiến **warnings trở thành lỗi** trong quá trình sinh docs. Điều này hữu ích để chặn regression, nhưng:

- Không tự tìm được những URL ngoài đã chuyển hướng hoặc không mở từ mạng production.
- Không bắt được mọi lỗi CommonMark “hợp lệ nhưng hiển thị sai”.
- Không xác minh ví dụ Java trong code fence có compile hoặc chạy đúng.
- Không phải chứng chỉ đầy đủ về WCAG/accessibility.
- Có thể khiến CI fail do **warning từ mã docs cũ** chưa được xử lý; việc thay đổi policy cần có kế hoạch.

**Nguyên tắc:** đọc thông báo, xác định warning thật, sửa nguồn hoặc scope của docs; không tắt kiểm tra để khắc phục một link sai.

### 8.4. Khác biệt với `javac -Xdoclint`

`javac` có hỗ trợ DocLint ở một mức độ nhất định để rà nguồn Java, nhưng **không thay thế `javadoc` tạo HTML**. Bài này cần cả:

1. Source compile để xác nhận Java APIs, class-file target và dependencies.
2. `javadoc` compile/parse comments và sinh HTML.
3. Link checker, browser/accessibility review để xác minh **output**.

Đừng chạy riêng `javac -Xdoclint:all` rồi tuyên bố đã hoàn tất kiểm tra bố cục HTML. Không dùng `--enable-preview` vì những `///` comments nếu source không dùng tính năng preview nào khác.

## 9. CI pipeline: bốn lớp gate độc lập

Một pipeline đáng bảo trì nên tách **mã nguồn**, **tài liệu API**, **liên kết** và **khả năng đọc/accessibility**.

```mermaid
flowchart LR
    A["Commit source/docs"] --> B["Compile / tests"]
    B --> C["javadoc -Xdoclint:all -Werror"]
    C --> D["Kiểm tra HTML pages và internal links"]
    D --> E["Kiểm tra external links theo policy"]
    E --> F["Visual + accessibility review"]
    F --> G["Versioned publish"]
```

### 9.1. Gate A — Compile và unit tests

**Đầu vào:** source Java, compiler release target, dependencies.

**PASS:** source hợp lệ, tests cho methods trong docs thành công. Ví dụ:

```sh
javac --release 21 -encoding UTF-8 \
  -d build/classes \
  src/org/example/docs/TextLabels.java \
  src/org/example/docs/package-info.java
```

Không đánh đồng **code sample nằm trong JavaDoc comment** với một unit test. Đối với ví dụ quan trọng, nên có tests hoặc dùng `{@snippet}` có nguồn độc lập được kiểm tra compile.

### 9.2. Gate B — Dựng tài liệu

**Đầu vào:** JDK/vendor/patch đã pin, source/docfiles, JavaDoc options.

**PASS:** Javadoc exit code bằng 0 theo chính sách `-Werror`, không có unresolved symbols, output có những trang chính.

```sh
javadoc \
  -encoding UTF-8 -charset UTF-8 \
  -Xdoclint:all -Werror \
  -d build/apidocs -sourcepath src \
  -overview docs/overview.md \
  -doctitle "TextLabels API" \
  org.example.docs
```

Có thể bổ sung kiểm tra **artifact tồn tại, có nội dung**, ví dụ trong CI POSIX:

```sh
test -s build/apidocs/index.html
test -s build/apidocs/org/example/docs/package-summary.html
test -s build/apidocs/org/example/docs/TextLabels.html
test -s build/apidocs/org/example/docs/doc-files/guide.html
```

**Lưu ý:** `test -s` chỉ kiểm tra file tồn tại/không rỗng, chưa phải HTML layout test; những trường hợp trang thiếu nội dung vẫn cần bước tiếp.

### 9.3. Gate C — Kiểm tra link và phiên bản

**PASS khi:**

- Không có internal HTML file/anchor references bị thiếu.
- Các Java element links đưa đến đúng type/method/field.
- External links trả trang đúng phiên bản, đúng contract; lỗi 403/429 được xử lý theo policy.
- `-linkoffline` sử dụng metadata của dependency đúng release.
- Site được thử dưới **base path thực** khi sẽ deploy vào subpath/CDN.

**Không bắt buộc chạy link checker ngoài Internet cho mọi commit** nếu mạng CI hạn chế: có thể tách **internal link gate** trong PR và **external link monitor** theo cadence phù hợp, với danh sách allowlist và timeout rõ. Nhưng trước publish công khai vẫn cần rà những external references quan trọng.

### 9.4. Gate D — Visual, readability và accessibility

**PASS khi:**

- Trang overview, package, type/member và guide đều có nội dung đúng.
- Heading hierarchy, typography, code block, tables vẫn đọc rõ ở desktop/mobile/zoom.
- Navigation và key links sử dụng được bằng keyboard.
- Có alt text cho hình, semantic tables với caption/header khi cần.
- Summary sentences và examples đủ dễ hiểu.
- Không có raw Markdown syntax xuất hiện sai chỗ hoặc code fence chưa đóng.

Đây là **review chuyên môn về output**, không do `-Werror` bảo đảm. Khi chưa có hệ thống screenshot/DOM visual regression, dùng checklist có người phụ trách và ghi kết quả.

### 9.5. Gate E — Publish và lưu vết

- Đưa docs vào **artifact versioned** theo release thư viện, không đè trang của phiên bản đã phát hành nếu chưa có chính sách.
- Ghi **JDK toolchain**, commit hash, source revision, external links config và doclet options.
- Kiểm tra site dưới **URL cuối cùng** sau publish, không chỉ file system local.
- Có rollback về artifact HTML trước nếu site mới bị broken navigation/links.
- Không đưa secrets/private internal APIs vào tài liệu public hoặc logs.
- Phân biệt **build artifacts** và source: CI có thể regenerate docs từ source tương ứng.

### 9.6. Reproducible output và timestamp

Bản Javadoc hiện đại có `-notimestamp` để tránh thay đổi timestamp giữa hai lần dựng; trên một số bản còn hỗ trợ `--date` với ISO-8601. **Không dùng cả hai đồng thời.**

```sh
javadoc -notimestamp \
  -d build/apidocs -sourcepath src \
  org.example.docs
```

**Không khẳng định output sẽ bit-for-bit giống nhau trên mọi vendor/JDK** chỉ vì đã bỏ timestamp: cấu trúc HTML, CSS, search indexes, thứ tự metadata và template có thể đổi theo doclet. Khi so snapshots, **pin chính xác JDK/toolchain**, phân biệt thay đổi có ý nghĩa với thay đổi template.

## 10. Ma trận kiểm thử bố cục, liên kết và độ dễ đọc

| Test ID | Thao tác | Expected | Loại gate |
| --- | --- | --- | --- |
| **DOC-01** | `javadoc --version` | JDK 23+ đúng vendor/patch | Environment |
| **DOC-02** | Sinh overview từ `overview.md` | Có trang overview HTML và title | Coverage |
| **DOC-03** | Dựng `package-info.java` | Package summary có mô tả | Coverage |
| **DOC-04** | Dựng `TextLabels.java` | Class/detail pages có đủ mô tả | Coverage |
| **DOC-05** | Dựng `doc-files/guide.md` | Tạo guide HTML từ Markdown | Coverage |
| **DOC-06** | Mở navigation overview→package→class | Điều hướng thông suốt | Navigation |
| **DOC-07** | Click summary `clean(List)` | Đến đúng method detail | Anchor |
| **DOC-08** | Click `[List]` | Đến Java SE List | Java reference |
| **DOC-09** | Click `[String#strip()]` | Đến đúng method | Java reference |
| **DOC-10** | Test `[#clean(List)]` | Không dẫn tới overload sai | Java reference |
| **DOC-11** | Test liên kết `doc-files/guide.html` | Đến trang guide | Relative path |
| **DOC-12** | Dùng `-linkoffline` trong CI offline | Link dùng metadata hợp lệ | External API |
| **DOC-13** | Kiểm tra internal HTML `href` | Không file/anchor mục tiêu bị thiếu | Link checker |
| **DOC-14** | Kiểm tra URL ngoài quan trọng | Đúng site và version | External link |
| **DOC-15** | Bật `-Xdoclint:all -Werror` | Không warning/error chưa xử lý | Static check |
| **DOC-16** | Sửa nhầm Java member reference | Test báo lỗi hoặc link check bắt được | Negative |
| **DOC-17** | Cố ý bỏ dòng `///` ở đoạn giữa | Rà output phát hiện nội dung mất | Negative |
| **DOC-18** | Cố ý bỏ code fence đóng | Visual review nhận diện code tràn | Negative |
| **DOC-19** | Xem code block trên mobile | Không mất chữ/đứt code khó đọc | Layout |
| **DOC-20** | Zoom 200% | Không chồng lấn/ẩn navigation | Layout |
| **DOC-21** | Tab keyboard qua links/search | Focus rõ, thứ tự hợp lý | Accessibility |
| **DOC-22** | Bảng có caption/headers | Semantics đúng cho bảng phức tạp | Accessibility |
| **DOC-23** | Hình có alt text hữu ích | Screen reader không phải đoán | Accessibility |
| **DOC-24** | Kiểm tra tiếng Việt UTF-8 | Không lỗi dấu/ký tự đặc biệt | Readability |
| **DOC-25** | So docs build cùng JDK/commit | Không regression đáng kể | Reproducibility |
| **DOC-26** | Publish dưới base path thật | Navigation và assets tải đủ | Deployment |
| **DOC-27** | Đọc như người dùng mới | Tìm được API và contract đúng | Human review |

**Cách sử dụng:** Mỗi test cần **owner, environment, artifact URL, kết quả và bằng chứng** (ảnh chụp, report, logs, diff). Một bảng đánh dấu PASS không kèm bằng chứng không đủ cho release review.

### Mẫu ghi kết quả test

```text
lesson=java23-javadoc-html
jdk.version=25.x
jdk.vendor=<vendor>
source.revision=<commit>
doclet=standard
docs.artifact=build/apidocs
doclint=all
warnings=0
internal-links=PASS
external-links=PASS / NEEDS-REVIEW
desktop-layout=PASS
mobile-layout=PASS
keyboard-navigation=PASS
accessibility-review=PASS / NEEDS-REVIEW
release-gate=PASS / BLOCK
```

Các ký hiệu `<vendor>` và `<commit>` là **placeholder**; thay bằng dữ liệu thực, không giả vờ đó là output của lệnh JavaDoc.

## 11. Bài tập âm tính: kiểm tra xem quy trình phát hiện lỗi thật không

Một CI tốt không chỉ chứng minh “mã tốt qua được”; nó còn phải phát hiện **mã cố ý sai**.

### 11.1. Link Java member không tồn tại

Trong comment của `TextLabels`, thay `[#clean(List)]` thành một reference đến method không tồn tại, ví dụ `[#missingMethod()]`.

**Kỳ vọng:** JavaDoc reference diagnostic (khi cú pháp được nhận diện) hoặc kiểm tra output phát hiện không có link đúng. Không sửa bằng cách bỏ toàn bộ DocLint.

### 11.2. Ngắt `///` bằng dòng trắng vật lý

Tạo tạm comment:

~~~~java
/// Đây là phần đầu đã viết.

/// Đây là phần sát khai báo.
public final class MissingParagraph { }
~~~~

Theo quy tắc của JEP 467, những dòng `///` không liên tiếp thuộc hai comments khác nhau; phần cuối sát declaration có thể là phần duy nhất được dùng.

**Kỳ vọng:** kiểm tra HTML nhận ra phần đầu **bị mất**; sửa bằng một **dòng `///` trống**. Đây có thể không phải lỗi compiler/Javadoc.

### 11.3. Thiếu code fence đóng

~~~~java
/// # Ví dụ
///
/// ~~~java
/// System.out.println("Xin chào");
/// Phần giải thích này vô tình nằm trong code block.
public final class MissingClosingFence { }
~~~~

**Kỳ vọng:** visual review phát hiện ví dụ và mô tả hiển thị sai, dù CommonMark có thể không coi là lỗi cú pháp. Sửa bằng `/// ~~~` ở dòng đóng fence.

### 11.4. Link ngoài sai phiên bản

Đặt `-link` tới docs thư viện phiên bản 1.x trong khi source dùng API từ 2.x; một số liên kết có thể dẫn tới trang không có method hoặc hoàn toàn khác.

**Kỳ vọng:** external link/version test phát hiện mismatch, cập nhật URL metadata đúng release. Không chỉ đổi `-linkoffline` sang một thư mục bất kỳ để hết warning.

### 11.5. Cấu hình CSS che mất nội dung

Tùy biến CSS có thể làm code block tràn ngang hoặc focus outline biến mất.

**Kỳ vọng:** kiểm tra mobile/zoom/keyboard thất bại và được sửa; Javadoc exit 0 không phủ nhận lỗi này. Không phát hành theme chỉ sau khi xem một screenshot desktop.


## 12. Chẩn đoán lỗi thực tế và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `javadoc` không hiểu `///` | Toolchain trước JDK 23 hoặc custom doclet không hỗ trợ | Xác nhận `javadoc --version`, chuyển standard doclet 23+ |
| Trang class hiện ra nhưng thiếu mô tả | Comment không gắn declaration hoặc có dòng trắng vật lý | Kiểm tra chuỗi `///` liên tiếp ngay trước class |
| Chỉ phần mô tả cuối được sinh | Hai nhóm `///` bị ngăn bởi dòng không có prefix | Thay dòng trắng vật lý bằng `///` trống |
| `index.html` có nhưng không thấy class | Package không được đưa vào lệnh, visibility giới hạn | Kiểm tra package arguments, `-sourcepath`, `--show-types` |
| `package-summary.html` không có giới thiệu | `package-info.java` thiếu hoặc sai package | Đặt đúng package declaration và JavaDoc comment |
| `doc-files/guide.md` không tạo thành HTML | Sai thư mục, version/tooling hoặc không được copy | Đặt trong `src/<package-path>/doc-files/`, chạy Javadoc 23+ |
| Trang overview mất nội dung | `-overview` sai path, sai filename/extension | Kiểm tra `overview.md` và working directory |
| Vietnamese characters thành ký tự lỗi | Encoding đọc/ghi không nhất quán | Kiểm tra UTF-8 trong source, `-encoding`/`-charset` |
| `[List]` hiện như văn bản, không có link | JavaDoc reference không resolve hoặc Markdown context sai | Import `java.util.List`/dùng FQN và kiểm tra DocLint |
| Link method dẫn tới class nhưng không đúng overload | Signature bị viết thiếu/sai | Viết parameter types, kiểm tra anchor |
| Reference có array parameter bị parse sai | Dấu `[`/`]` xung đột Markdown | Escape thành `char\[\]` trong link label |
| `-link` báo không tải được metadata | URL root sai hoặc CI không có Internet | Kiểm tra `element-list`, chuyển `-linkoffline` đúng hai tham số |
| `-linkoffline` build xanh nhưng URL ngoài 404 | Metadata local chỉ dùng để sinh href | Kiểm tra external URL/site độc lập |
| Markdown table hiển thị như text | Sai GFM pipe separator, không tương thích context | Sửa syntax, mở HTML; dùng HTML table nếu cần semantics |
| Code fence khiến mọi đoạn sau thành code | Quên fence đóng | Dùng fence cùng loại/đủ số ký tự, review HTML |
| JavaDoc tag hiển thị nguyên ký tự | Tag nằm trong code span/fenced code | Đưa `@param`/`{@snippet}` ra ngoài literal block |
| `@return` không xuất hiện | Đặt ở nơi không hợp lệ hoặc parse sai block tags | Chuyển tag sau main description, kiểm tra method return |
| `-Xdoclint:all -Werror` làm build fail | Nợ docs `missing`, references hoặc HTML sai | Phân loại warnings, xử lý theo nhóm; không tắt toàn bộ |
| Trang trông đẹp nhưng code ví dụ không chạy | Fence code không được compile mặc định | Thêm unit/snippet integration tests |
| Trên mobile menu/khối mã bị cắt | CSS/theme mới phá responsiveness | Test ở màn hình hẹp và zoom; sửa CSS |
| Link chỉ hỏng sau khi publish | Sai base path/rewrite/CDN caching | Kiểm tra site trên URL cuối và asset paths |
| Navigation chứa nội bộ không nên công khai | `-private`, `-linksource` hoặc docs scope quá rộng | Review visibility và dữ liệu nhạy cảm trước publish |
| Markdown docs cũ khác output trên JDK mới | Standard doclet/CSS/search template thay đổi | Pin toolchain và so semantic snapshots, không ép HTML bit-by-bit |
| External docs yêu cầu đăng nhập | Link tới tài liệu private từ site public | Phân tách tài liệu public/private, sửa link theo audience |

### 12.1. Không dùng những workaround lỗi thời

- **Không bật `--enable-preview` để chữa lỗi Javadoc Markdown**: JEP 467 đã chính thức từ JDK 23.
- **Không dùng `--no-frames` để “chuyển sang layout hiện đại”**: các tùy chọn frames của JavaDoc cũ không còn phù hợp; command hiện hành cảnh báo không hỗ trợ tùy chọn đó.
- **Không copy cả thư mục CSS từ JDK cũ** để “cố định giao diện”: CSS/HTML doclet hiện hành có thể khác. Dùng `--add-stylesheet` có kiểm soát.
- **Không lạm dụng `-nocomment`** để build nhanh khi mục tiêu là kiểm tra bố cục/nội dung: tùy chọn đó **loại bỏ phần mô tả comment** khỏi docs.
- **Không dùng `-linksource` tùy tiện trong docs public**: nó có thể sinh HTML của source và phơi bày những implementation details mà người dùng API không cần biết.
- **Không coi JDK 23 non-LTS là runtime production mặc định** chỉ vì ví dụ thuộc Java 23. Dùng Javadoc 25 LTS hoặc JDK hiện hành được vendor hỗ trợ.

## 13. Thực hành với dự án Maven, Gradle hoặc module lớn

Các lệnh `javadoc` thuần giúp hiểu nguyên lý. Với hệ thống lớn, build thường được quản lý qua **plugin của Maven/Gradle**. Giá trị cần giữ không phải là một phiên bản plugin cụ thể năm 2024, mà là **một hợp đồng output và các gate độc lập với build tool**.

### 13.1. Maven/Gradle: những điều phải truyền tới công cụ

Dù dùng plugin nào, cần bảo đảm:

- Javadoc executable và Java toolchain version **đúng phiên bản** (23+; ưu tiên JDK còn hỗ trợ).
- Đúng source sets/source roots, module path và dependencies cho **symbol resolution**.
- Encoding UTF-8 của source và HTML.
- Cấu hình DocLint và warning policy tương ứng với `-Xdoclint:all -Werror`.
- Files `package-info.java`, `doc-files/*.md` và overview được đưa vào output.
- Artifact docs và logs được lưu dưới đường dẫn do CI quản lý, có version và checksum khi cần.
- External docs URL và metadata offline được quản lý bằng dependency/version, không tải link không kiểm soát.

**Tránh khuyến nghị khai báo plugin versions cụ thể đã lỗi thời**: kiểm tra hướng dẫn chính thức của Maven Javadoc Plugin/Gradle Javadoc task tại thời điểm xây dựng ứng dụng.

### 13.2. Dự án modular JPMS

Nếu thư viện dùng `module-info.java`, cần xác định:

- Module nào được chọn để tạo docs.
- Module nào readable và packages nào exported.
- Thư viện phụ thuộc được đưa vào đúng **`--module-path`** khi Javadoc cần resolve references.
- Những liên kết package/type ngoài module được xử lý bằng đúng metadata.
- Phạm vi visibility không vô tình công bố non-exported/private implementations.

**Đừng dùng nguyên lệnh `-sourcepath src org.example.docs` của bài lab non-modular cho dự án JPMS** rồi kết luận JavaDoc không hỗ trợ module. Thay vào đó, đọc `javadoc --help` của JDK đích về **`--module-source-path`, `--module` và `--module-path`** và dựng một module-aware job riêng.

### 13.3. Ví dụ PowerShell trên Windows

Từ thư mục `demo-javadoc`, với `JAVA_HOME` trỏ tới JDK 25 có `javadoc.exe`:

```powershell
New-Item -ItemType Directory -Force -Path build/classes | Out-Null
New-Item -ItemType Directory -Force -Path build/apidocs | Out-Null

& "$env:JAVA_HOME\bin\javac.exe" --release 21 -encoding UTF-8 `
  -d build/classes `
  src/org/example/docs/TextLabels.java `
  src/org/example/docs/package-info.java

& "$env:JAVA_HOME\bin\javadoc.exe" `
  -encoding UTF-8 -charset UTF-8 `
  -Xdoclint:all -Werror `
  -d build/apidocs `
  -sourcepath src `
  -overview docs/overview.md `
  -doctitle "TextLabels API" `
  org.example.docs
```

Trong PowerShell, dấu **backtick ở cuối dòng** là ký tự nối dòng; **không có dấu cách phía sau**. Trước khi chạy, phải chọn JDK có các executable tương ứng. Trên CMD/Batch hoặc Bash, cú pháp nối dòng khác.

**Không phải chạy lệnh trong STEP_4:** đây là bài hướng dẫn, không phải một lần chạy build/QA chuyên môn.


## 14. Câu hỏi ôn tập

**Câu 1 — Vì sao JavaDoc Markdown xuất hiện từ Java 23 nhưng dự án Java 21 vẫn có thể tận dụng?**

Cú pháp `///` được **Javadoc 23+** đọc để sinh tài liệu. Một chương trình chỉ dùng Java APIs ổn định ở 21 có thể được biên dịch với `--release 21`, rồi được **Javadoc mới** dựng docs. Cần kiểm tra riêng compatibility của mã, dependencies và docs pipeline; **Javadoc 21 tự nó không hỗ trợ `///` như docs Markdown**.

**Câu 2 — `javac` thành công có chứng minh HTML sinh ra đúng không?**

Không. Java compiler kiểm tra mã nguồn; JavaDoc standard doclet còn chuyển đổi Markdown và tạo pages. Sau đó phải kiểm tra layout, links và readability.

**Câu 3 — Bật `-Xdoclint:all -Werror` có bắt được mọi lỗi Markdown không?**

Không. CommonMark có thể xem Markdown thiếu cấu trúc như text hợp lệ, và DocLint không phải bộ kiểm định HTML/WCAG đầy đủ. Cần review HTML và kiểm tra links độc lập.

**Câu 4 — Tại sao `[String#strip()]` khác link URL thường?**

Đó là **Java element reference** được standard doclet resolve dựa trên Java symbols, thường tạo link tới đúng method. Một URL Markdown thường không hiểu signature hay module graph.

**Câu 5 — Khi nào dùng `-linkoffline` thay vì `-link`?**

Khi build không thể truy cập metadata external docs qua network nhưng đã có **`element-list`/`package-list` trong thư mục local phù hợp**. URL được nhúng vẫn cần có site thật để browser mở sau publish.

**Câu 6 — Tại sao phải thử layout trên mobile hoặc zoom?**

Vì HTML/CSS có thể tràn dòng, ẩn navigation hoặc làm code/table khó đọc, dù DocLint không báo lỗi. Chất lượng tài liệu là trải nghiệm sử dụng thực.

**Câu 7 — Dùng Markdown table có bảo đảm accessibility không?**

Không. Pipe table chỉ hỗ trợ bảng đơn giản; khi cần caption/headers/semantics phức tạp nên dùng HTML table phù hợp và kiểm tra accessibility.

**Câu 8 — Khi nào nên dùng `--add-stylesheet`?**

Khi cần bổ sung CSS lên giao diện mặc định và có regression tests. Nó thường ít rủi ro hơn thay toàn bộ stylesheet bằng `--main-stylesheet`.

**Câu 9 — Có nên chạy `-linksource` trên docs public để người dùng xem source?**

Chỉ sau khi kiểm tra phạm vi công bố, vì tùy chọn này có thể phơi bày **nội dung source/implementation** trong HTML được sinh, không chỉ method signatures.

**Câu 10 — Cần lưu bằng chứng gì trước khi publish docs?**

JDK/tool version, source revision, HTML artifact, DocLint report, internal/external link validation, kết quả visual/keyboard/accessibility review và deployment URL cuối cùng.

## 15. Checklist trước khi phát hành tài liệu

- [ ] Bài được biên soạn với nhận thức **JEP 467 final JDK 23**, không phải preview.
- [ ] Toolchain dùng `javadoc` JDK 23+; production docs build dùng JDK/vendor còn được bảo trì.
- [ ] Source `///` liền kề, dòng trống có prefix `///`.
- [ ] Không đặt documentation comment sai declaration hoặc nhầm với `//`.
- [ ] Class/method summary ngắn gọn, đúng hợp đồng API.
- [ ] JavaDoc tags `@param`, `@return`, `@throws` có nội dung phù hợp.
- [ ] Mã ví dụ trong code blocks được kiểm tra riêng bằng test khi quan trọng.
- [ ] `package-info.java` được đưa vào docs, package có giới thiệu.
- [ ] `doc-files/*.md` đúng chỗ, trang bổ sung được chuyển thành HTML.
- [ ] `-overview` trỏ đúng `.md`, có thông tin bắt đầu và links điều hướng.
- [ ] Source/HTML dùng UTF-8, tiếng Việt và ký tự code hiển thị đúng.
- [ ] Trang `index.html`, package summary và type page có nội dung.
- [ ] Internal links trỏ file và anchor tồn tại, không chỉ có `href`.
- [ ] Java links `[List]`, `[String#strip()]` và overloads được mở kiểm chứng.
- [ ] External docs links khớp **đúng bản API** và site đang được phát hành.
- [ ] `-linkoffline` nếu dùng có metadata chính xác; có kế hoạch kiểm tra site thật.
- [ ] DocLint kiểm tra các nhóm syntax/reference/html/accessibility/missing.
- [ ] `-Werror` hoặc policy tương đương được áp dụng, nợ warnings có owner.
- [ ] Có kiểm tra visual HTML, vì Markdown sai không luôn tạo diagnostic.
- [ ] Heading hierarchy, lists, code blocks và tables hiển thị đúng.
- [ ] Với bảng phức tạp, có caption/headers phù hợp và screen-reader review.
- [ ] Ảnh có alt text mang ý nghĩa, không dựa vào màu để biểu đạt thông tin.
- [ ] Keyboard focus và tab order sử dụng được.
- [ ] Docs đọc được ở cửa sổ hẹp và mức zoom cao.
- [ ] Tùy biến CSS/JS có security/accessibility review và regression tests.
- [ ] Không công khai source/implementation nhạy cảm qua `-private`/`-linksource`.
- [ ] CI pin JDK/doclet version, source revision và docs options.
- [ ] Trang đã kiểm tra sau khi publish dưới đúng base path/CDN.
- [ ] Có artifact versioned và phương án rollback site nếu release lỗi.

## 16. Kết luận

**Tạo được HTML chỉ là điểm bắt đầu.** Với Javadoc Markdown chính thức từ Java 23, giá trị lớn nhất nằm ở việc biến những comment `///` dễ đọc thành **tài liệu API tin cậy**: có summary đủ ý, điều hướng rõ, liên kết đến đúng Java elements, code examples kiểm thử được và khả năng tiếp cận phù hợp.

Quy trình bền vững trên JDK hiện hành:

1. **Ghi nguồn đúng** bằng JavaDoc Markdown và tags.
2. **Sinh HTML từ standard doclet** trên JDK/vendor còn bảo trì.
3. **Bắt lỗi tĩnh** bằng DocLint và chính sách warnings.
4. **Kiểm tra internal/external links** đúng files, anchors và phiên bản.
5. **Xem HTML bằng trình duyệt** ở desktop/mobile, zoom và keyboard navigation.
6. **Đánh giá readability/accessibility và snippet correctness**.
7. **Lưu artifact/version/commit** và publish có regression/rollback plan.

Không dùng cờ preview của Java 23 cho JEP 467, không dựa vào cách tạo frames hay các CSS template đã lỗi thời, và không coi kết quả `javadoc` không có lỗi là bằng chứng tài liệu đã được kiểm tra đầy đủ.

## Tài liệu tham khảo chính thức và hiện hành

- [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467) — delivered trong Java 23, cú pháp `///`, CommonMark/JavaDoc integration.
- [OpenJDK — JDK 23](https://openjdk.org/projects/jdk/23/) — thông tin release gốc Java 23.
- [Oracle Java 25 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html) — quy tắc các dòng `///`, Java references, tables, tags, `doc-files` và lỗi Markdown.
- [Oracle Java 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html) — đối chiếu hỗ trợ trên JavaDoc hiện hành.
- [Oracle Java 25 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html) — markup, block/inline tags, JavaDoc links, markdown files.
- [Oracle Java 27 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html) — các quy tắc standard doclet cập nhật.
- [Oracle Java 25 — javadoc Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html) — `-sourcepath`, `-overview`, `-link`, `-linkoffline`, `-Xdoclint`, `-Werror`, CSS.
- [Oracle Java 27 — javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html) — options và hành vi tool mới.
- [Oracle Java 27 — JavaDoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/index.html) — JavaDoc tool, CSS themes, snippets, Markdown.
- [Oracle Java 27 — JavaDoc Tool](https://docs.oracle.com/en/java/javase/27/javadoc/javadoc-tool.html) — standard doclet, DocLint, phạm vi HTML checks.
- [Oracle Java 26 — JavaDoc CSS Themes](https://docs.oracle.com/en/java/javase/26/javadoc/javadoc-css-themes.html) — `--add-stylesheet`, custom properties và theme customization.
- [Oracle — How to Write Doc Comments for the Javadoc Tool](https://www.oracle.com/java/technologies/javase/writing-doc-comments.html) — quy tắc viết summary và liên kết có chọn lọc; đối chiếu với Javadoc JDK đích.
- [CommonMark Specification](https://spec.commonmark.org/) — parsing block/inline Markdown và HTML blocks.
- [GitHub Flavored Markdown — Tables Extension](https://github.github.com/gfm/#tables-extension-) — định dạng pipe table đơn giản.
- [W3C — Web Content Accessibility Guidelines](https://www.w3.org/WAI/standards-guidelines/wcag/) — đánh giá accessibility ngoài DocLint.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — chọn JDK/vendor còn cập nhật bảo mật.
