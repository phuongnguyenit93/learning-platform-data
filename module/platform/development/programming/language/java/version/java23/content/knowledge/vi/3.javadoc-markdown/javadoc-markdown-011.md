# Tài liệu bổ sung trong `doc-files` và liên kết giữa các trang

> **Module:** `JAVA_VERSION_JAVA23` — **Chương:** Javadoc Markdown.
>
> **Mục tiêu:** tổ chức hướng dẫn, FAQ và hình minh họa trong `doc-files`; tạo liên kết từ package/class tới trang bổ sung, giữa các trang và từ trang bổ sung trở về phần tử API; kiểm chứng đường dẫn HTML và anchors bằng công cụ `javadoc`.
>
> **Tính cập nhật (29/11/2026):** JEP 467 chuẩn hóa Markdown Documentation Comments từ **JDK 23**, tiếp tục dùng được trên JDK hiện đại, bao gồm JDK 25 LTS và JDK 27. Không cần `--enable-preview` cho `///` hoặc `doc-files/*.md`. Java 23 không phải bản LTS còn được bảo trì; nên xây tài liệu mới bằng JDK được hỗ trợ và chỉ dùng JDK 23 khi phải tái hiện hành vi lịch sử.

## 1. Vì sao cần `doc-files`?

Tài liệu API có hai phạm vi bổ trợ nhau:

- **Contract gần mã nguồn:** mục đích, tham số, giá trị trả về và ngoại lệ của API. Đặt trong `package-info.java` hoặc ngay trước class/method bằng Javadoc comment.
- **Bài hướng dẫn dài:** cách bắt đầu sử dụng, cấu hình, tình huống lỗi, FAQ, ví dụ nhiều bước và hình ảnh. Đặt trong `doc-files` của package dưới dạng **trang độc lập** rồi liên kết từ trang API.

Theo đặc tả Javadoc JDK 23 và JDK 27, thư mục `doc-files` nằm cạnh source của package và nhận các loại tệp:

| Tệp nguồn | Cách standard doclet xử lý | Mục đích |
| --- | --- | --- |
| `doc-files/guide.md` | Nội dung Markdown được xử lý như Markdown documentation comment, tạo trang HTML | Bài hướng dẫn, FAQ |
| `doc-files/guide.html` | Nội dung trong `<main>`, hoặc `<body>` khi không có `<main>`, xử lý như traditional documentation comment | Tài liệu HTML có cấu trúc đặc biệt |
| `doc-files/diagram.svg` hoặc PNG | Tài nguyên bổ sung để sao chép cùng bộ tài liệu | Hình minh họa và file đính kèm |

**Từ Java 23, file `.md` trong `doc-files` được Javadoc chuyển thành một trang HTML độc lập** có giao diện của bộ API docs, hỗ trợ JavaDoc tags và lấy tiêu đề từ **heading đầu tiên**. Đây là khả năng chuẩn, không phụ thuộc preview.

Đừng dùng `doc-files` thay thế `@param`, `@return` hoặc `@throws`. Hãy dùng các tags phù hợp ở method; trang bổ sung diễn giải cách áp dụng và dẫn người đọc tới contract API.

## 2. Thiết kế một dự án mẫu có nhiều trang

Giả sử có package không sử dụng Java modules tên `com.example.codec`. Đặt các file như sau:

~~~text
javadoc-demo/
└── src/
    └── com/
        └── example/
            └── codec/
                ├── package-info.java
                ├── TextCodec.java
                └── doc-files/
                    ├── getting-started.md
                    ├── troubleshooting.md
                    └── flow.svg
~~~

Người học có thể **tự tạo** cây này trong một dự án thử nghiệm. Mỗi phần dưới đây cung cấp nội dung để sao chép đúng vào file tương ứng.

### 2.1. Dẫn hướng từ package bằng `package-info.java`

Nội dung `src/com/example/codec/package-info.java`:

~~~java
/// Các tiện ích chuẩn hóa chuỗi văn bản.
///
/// Đọc [hướng dẫn bắt đầu](doc-files/getting-started.html)
/// trước khi dùng [TextCodec].
///
/// Nếu gặp lỗi, xem [trang khắc phục lỗi](doc-files/troubleshooting.html).
package com.example.codec;
~~~

Chú ý hai kiểu liên kết:

1. `[hướng dẫn bắt đầu](doc-files/getting-started.html)` là một **Markdown URL tương đối**, trỏ tới HTML được Javadoc sinh ra.
2. `[TextCodec]` là **JavaDoc reference link**, được doclet resolve thành liên kết tới phần tử Java trong package.

Các dòng `///` phải **liên tiếp**; để giữ dòng trống bên trong comment, viết một dòng chỉ có `///`. Dòng trắng hoàn toàn ngăn cách hai nhóm comment có thể làm nội dung trước đó không còn thuộc cùng comment.

### 2.2. Dẫn hướng từ một class

Nội dung `src/com/example/codec/TextCodec.java`:

~~~java
package com.example.codec;

/// Công cụ chuẩn hóa chuỗi trước khi hiển thị.
///
/// Xem [hướng dẫn sử dụng](doc-files/getting-started.html)
/// và [các lỗi thường gặp](doc-files/troubleshooting.html).
///
/// Bắt đầu bằng [#normalize(String)].
public final class TextCodec {
    private TextCodec() {}

    /// Loại bỏ khoảng trắng ở hai đầu chuỗi bằng [String#strip()].
    ///
    /// @param input chuỗi cần xử lý, không được null
    /// @return chuỗi đã loại bỏ khoảng trắng đầu và cuối
    /// @throws NullPointerException nếu input là null
    public static String normalize(String input) {
        return input.strip();
    }
}
~~~

`String.strip()` là API Java đã ổn định trước Java 23. Trong ví dụ, `[#normalize(String)]` và `[String#strip()]` là JavaDoc references đến **methods**, tránh phải tự lắp một URL fragment có thể đổi hoặc sai khi gặp overload.

### 2.3. Trang Markdown độc lập: `getting-started.md`

Nội dung `src/com/example/codec/doc-files/getting-started.md`:

~~~~md
# Bắt đầu sử dụng TextCodec

[Trang package](../package-summary.html) |
[API TextCodec](../TextCodec.html) |
[Các lỗi thường gặp](troubleshooting.html)

Dùng [TextCodec][com.example.codec.TextCodec] để chuẩn hóa
văn bản trước khi hiển thị.

## Ví dụ

Gọi [normalize][com.example.codec.TextCodec#normalize(java.lang.String)]:

~~~java
String result = com.example.codec.TextCodec.normalize("  Xin chào  ");
System.out.println(result); // Xin chào
~~~

![Quy trình chuẩn hóa](flow.svg)

## Xử lý lỗi

Nếu tham số có thể null, đọc
[mục xử lý null](troubleshooting.html#null-input).
~~~~

Lưu **đúng nội dung Markdown** trong file `getting-started.md`, không thêm các tiền tố `///`. Dấu `~~~java` là code fence hợp lệ của CommonMark. File này được Javadoc nhận diện như một trang tài liệu bổ sung và xử lý JavaDoc references bên ngoài code fences.

Giải thích các URL:

- `../package-summary.html`: từ `doc-files` đi lên một cấp để mở trang package.
- `../TextCodec.html`: quay về trang class trong cùng package.
- `troubleshooting.html`: tới trang bổ sung **cùng thư mục**.
- `troubleshooting.html#null-input`: tới anchor có ID `null-input` ở trang khác.
- `[TextCodec][com.example.codec.TextCodec]`: JavaDoc extended reference link; dùng **tên đầy đủ** vì file Markdown không có Java imports như compilation unit.

Tệp nguồn kết thúc bằng `.md` nhưng **đường dẫn công bố cho người đọc kết thúc bằng `.html`**. Trình duyệt Javadoc không tự tìm `.md` trong website nếu bạn dẫn tới sai tên output.

### 2.4. Trang FAQ và anchor ổn định

Nội dung `src/com/example/codec/doc-files/troubleshooting.md`:

~~~~md
# Câu hỏi thường gặp

Về [hướng dẫn bắt đầu](getting-started.html).

<h2 id="null-input">Đầu vào null</h2>

[normalize][com.example.codec.TextCodec#normalize(java.lang.String)]
yêu cầu tham số khác null.

Khi dữ liệu có thể null, kiểm tra trước khi gọi:

~~~java
String result = input == null
        ? ""
        : com.example.codec.TextCodec.normalize(input);
~~~

## Sai định dạng hiển thị

Kiểm tra dữ liệu đầu vào, locale và charset ở điểm nhập/xuất.
~~~~

`<h2 id="null-input">` cung cấp **ID rõ ràng** cho đường dẫn `troubleshooting.html#null-input`. Theo Javadoc Documentation Comment Specification, các ID tự đặt nên có ký tự không hợp lệ trong Java identifier (chẳng hạn `-`) để tránh đụng ID Javadoc dùng cho thành phần API.

Có thể dùng heading Markdown thuần, nhưng nếu cần URL anchor ổn định qua nhiều lần build, hãy kiểm tra `id` được sinh ra trong HTML thật. Không áp dụng máy móc quy tắc slug heading của GitHub vào Javadoc.

### 2.5. Hình minh họa `flow.svg`

Nội dung `src/com/example/codec/doc-files/flow.svg`:

~~~xml
<svg xmlns="http://www.w3.org/2000/svg"
     width="510" height="88" viewBox="0 0 510 88"
     role="img" aria-labelledby="diagram-title diagram-desc">
  <title id="diagram-title">Quy trình chuẩn hóa</title>
  <desc id="diagram-desc">Đầu vào đi qua bước strip rồi thành đầu ra.</desc>
  <g font-family="sans-serif" font-size="16" text-anchor="middle">
    <rect x="4" y="12" width="140" height="60" rx="8" fill="#e0efff" stroke="#567"/>
    <rect x="185" y="12" width="140" height="60" rx="8" fill="#e0efff" stroke="#567"/>
    <rect x="366" y="12" width="140" height="60" rx="8" fill="#e0efff" stroke="#567"/>
    <g fill="#123">
      <text x="74" y="48">Input</text>
      <text x="255" y="48">strip()</text>
      <text x="436" y="48">Output</text>
    </g>
    <g stroke="#567" stroke-width="3" fill="none">
      <path d="M144 42 H180 M172 36 L180 42 L172 48"/>
      <path d="M325 42 H361 M353 36 L361 42 L353 48"/>
    </g>
  </g>
</svg>
~~~

Link ảnh trong trang Markdown là `![Quy trình chuẩn hóa](flow.svg)`, tức **tệp trong cùng thư mục với HTML sinh ra**. Dùng alt text có nghĩa; SVG chứa thêm `title` và `desc` để thuận tiện cho người dùng công nghệ hỗ trợ. Tránh đường dẫn ổ đĩa như `C:\...` hoặc `/home/...` vì sẽ hỏng khi xuất bản trên server.

## 3. Tạo HTML bằng Javadoc

Chạy từ thư mục `javadoc-demo` với **JDK 23 hoặc mới hơn**. Trên Linux/macOS hoặc terminal tương thích bash:

~~~bash
javadoc --version

javadoc -encoding UTF-8 \
        -sourcepath src \
        -d api \
        -Xdoclint:all \
        -Werror \
        com.example.codec
~~~

Trong PowerShell:

~~~powershell
javadoc --version
javadoc -encoding UTF-8 -sourcepath src -d api -Xdoclint:all -Werror com.example.codec
~~~

Giải thích: `-sourcepath src` chỉ thư mục nguồn; `com.example.codec` là package được tài liệu hóa; `-d api` là thư mục kết quả; `-encoding UTF-8` giúp đọc nội dung tiếng Việt; `-Xdoclint:all` bật kiểm tra tài liệu bổ sung; `-Werror` biến warnings thành lỗi. Trong dự án lớn, các warning thuộc class khác cũng phải được xử lý nếu giữ `-Werror`.

Cây kết quả điển hình của **project non-modular**:

~~~text
api/
├── index.html
├── com/
│   └── example/
│       └── codec/
│           ├── package-summary.html
│           ├── TextCodec.html
│           └── doc-files/
│               ├── getting-started.html
│               ├── troubleshooting.html
│               └── flow.svg
└── ... các file HTML/CSS/JS khác
~~~

Trong dự án **JPMS named module**, cây package thường có thêm thư mục module phía trước, chẳng hạn `api/com.example.module/com/example/codec/...`. Vì thế cần kiểm tra chính **output** nếu xây liên kết dựa vào gốc tài liệu.

Mở `api/index.html`, vào package `com.example.codec` rồi nhấp qua các trang. Kết quả cần đạt: package → hướng dẫn, class → hướng dẫn, hướng dẫn → class/package/FAQ, FAQ → hướng dẫn, ảnh SVG hiển thị và link `#null-input` đưa tới đúng mục.

## 4. Cách tính đường dẫn tương đối giữa các trang

URL tương đối được browser tính từ **file HTML đang mở**, không từ `src`, Git root hay thư mục chạy `javadoc`.

| Trang chứa liên kết | Đích mong muốn | Link nên ghi |
| --- | --- | --- |
| `package-summary.html` | `getting-started.html` | `doc-files/getting-started.html` |
| `TextCodec.html` | `troubleshooting.html` | `doc-files/troubleshooting.html` |
| `getting-started.html` | `package-summary.html` | `../package-summary.html` |
| `getting-started.html` | `TextCodec.html` | `../TextCodec.html` |
| `getting-started.html` | `troubleshooting.html` | `troubleshooting.html` |
| `getting-started.html` | Mục `null-input` ở `troubleshooting.html` | `troubleshooting.html#null-input` |
| `getting-started.html` | Hình `flow.svg` cùng thư mục | `flow.svg` |
| `troubleshooting.html` | `getting-started.html` | `getting-started.html` |

Giải thích bằng đường dẫn:

~~~text
api/com/example/codec/TextCodec.html
                    |
                    +-- doc-files/getting-started.html
                                   |
                                   +-- ../TextCodec.html
                                   +-- troubleshooting.html#null-input
                                   +-- flow.svg
~~~

Một số sai lầm thường gặp:

- Từ `TextCodec.html` viết `getting-started.html`: browser tìm sai ở thư mục package thay vì `doc-files`.
- Từ `getting-started.html` viết `doc-files/flow.svg`: browser tìm vào `doc-files/doc-files/flow.svg`.
- Từ `getting-started.html` viết `TextCodec.html`: browser tìm class ngay trong `doc-files` thay vì thư mục cha.
- Link đến `troubleshooting.md` trên website HTML: trang đã chuyển thành `troubleshooting.html`.
- Sai chữ hoa/thường, chẳng hạn source đặt `Flow.svg` nhưng link lại dùng `flow.svg`, có thể chạy trên Windows nhưng lỗi trên Linux.
- Link tới fragment chưa có trong HTML. Công cụ có thể không cảnh báo mọi lỗi URL hoặc anchor Markdown, do đó **phải mở HTML đầu ra**.

### 4.1. JavaDoc reference khác URL của trang HTML

| Nhu cầu | Cú pháp | Nơi resolve |
| --- | --- | --- |
| Link tới trang phụ | `[Hướng dẫn](doc-files/getting-started.html)` | Markdown tạo `href`, browser giải URL tương đối |
| Link tới class | `[TextCodec]`, `[com.example.codec.TextCodec]` | JavaDoc tìm Java element |
| Link có nhãn khác tên class | `[bộ chuẩn hóa][com.example.codec.TextCodec]` | JavaDoc tìm Java element, giữ nhãn |
| Link tới method | `[TextCodec#normalize(String)]` hoặc `{@link com.example.codec.TextCodec#normalize(java.lang.String)}` | JavaDoc resolve method, kể cả signature |
| Link tới mục trong trang khác | `[Null](troubleshooting.html#null-input)` | Browser tìm ID trong HTML |
| Link tới website ngoài | `[Java SE API](https://docs.oracle.com/en/java/javase/25/docs/api/)` | URL HTTP(S), cần kiểm tra theo thời gian |

**Đối với API, ưu tiên JavaDoc references** vì doclet quản lý vị trí trang và ID của method. Với trang hướng dẫn, hình ảnh hoặc tệp bổ sung, dùng **URL tương đối của HTML đầu ra**.

### 4.2. Từ một package sang package khác

Khi cần dẫn đến **Java element của package khác** trong cùng bộ tài liệu, dùng tham chiếu Java đủ tên, ví dụ `[java.util.List]` hoặc `{@link com.example.other.Service}` khi tài liệu cho phần tử đó có sẵn.

Khi cần dẫn đến **trang doc-files của package khác**, phải tính đúng vị trí HTML. Với website không dùng named modules, nếu muốn dùng URL bắt đầu từ gốc bộ tài liệu, có thể dùng `{@docRoot}` trong HTML anchor:

~~~html
<a href="{@docRoot}/com/example/other/doc-files/design.html">
  Tài liệu thiết kế package khác
</a>
~~~

Javadoc thay `{@docRoot}` bằng đường dẫn tương đối tới thư mục gốc docs từ trang đang được tạo. Nếu dùng named module, xét thêm thư mục module ở đầu đường dẫn sau docRoot. Đây là lý do người viết không nên giả định mọi dự án có cùng cấu trúc URL.

Đối với **API nằm trong bộ Javadoc của dependency khác**, cấu hình `-link` hoặc `-linkoffline` để standard doclet dùng `element-list`/`package-list` của tài liệu ngoài. Ví dụ:

~~~bash
javadoc -d api -sourcepath src \
        -link https://docs.oracle.com/en/java/javase/25/docs/api/ \
        com.example.codec
~~~

Tùy chọn này tạo liên kết Java API dựa trên tài liệu ngoài. Nó **không** tự kiểm tra mọi URL Markdown tùy ý tới file HTML hay website bên ngoài.

## 5. Tiêu đề, heading và anchor của trang độc lập

Theo tài liệu chính thức từ JDK 23, **tiêu đề trang Markdown trong `doc-files` được suy ra từ heading đầu tiên**. Vì thế một tệp mới nên bắt đầu bằng:

~~~md
# Hướng dẫn sử dụng

Đây là phần mở đầu của trang.

## Ví dụ

...
~~~

Ngược lại, kiểu **YAML front matter** của Pandoc hay một số static-site generators **không được standard doclet hỗ trợ** để khai báo tiêu đề:

~~~yaml
---
title: Hướng dẫn sử dụng
description: Ví dụ nhanh
---
~~~

Nếu thêm YAML này với ý định cung cấp metadata, Javadoc không hiểu nó theo cách Pandoc/MkDocs làm. Viết heading `#` và đoạn mô tả trực tiếp thay vì dựa vào metadata không được hỗ trợ.

Khi liên kết một mục ở trong trang, có hai lựa chọn:

1. **Anchor tự định nghĩa:** ví dụ `<h2 id="null-input">Đầu vào null</h2>` và link `troubleshooting.html#null-input`, dễ duy trì ổn định.
2. **Anchor do doclet sinh:** viết `## Đầu vào null` rồi mở HTML sau build để tìm ID thực. Không mặc định thuật toán tạo slug giống GitHub.

Với ID do tác giả tự đặt, thêm dấu gạch ngang như `null-input` giúp tránh trùng với tên Java identifier mà Javadoc có thể dùng trong các ID của API.

## 6. JavaDoc tags bên trong `doc-files/*.md`

Javadoc xử lý Markdown file trong `doc-files` như một **documentation comment độc lập**: các JavaDoc tags hợp lệ, ví dụ `{@link ...}` hoặc `@see`, vẫn được hiểu. Ví dụ:

~~~md
# Tham chiếu

Xem {@link com.example.codec.TextCodec}
và {@link com.example.codec.TextCodec#normalize(java.lang.String)}.

@see com.example.codec.TextCodec
~~~

**Quy tắc quan trọng:**

- Tags được xử lý trong Markdown text, nhưng **không** được nhận diện bên trong **code span**, **fenced code block** hoặc **indented code block**, vì đó là nội dung literal.
- File `.md` trong `doc-files` không có Java imports; dùng fully qualified names sẽ giảm rủi ro Javadoc resolve nhầm một API.
- `@see` là **block tag**, nên đặt sau main description; không nối thêm đoạn mô tả chính sau phần block tags.
- Các tags có vị trí hợp lệ khác nhau. `@param` và `@return` dùng theo ngữ cảnh method/constructor, không phải khai báo tùy ý trên một trang hướng dẫn. Tra bảng “Where Tags Can Be Used” của Documentation Comment Specification.
- Markdown Javadoc dựa trên **CommonMark**, hỗ trợ thêm simple GFM pipe tables. Không mặc định rằng mọi Markdown extension, plugin hoặc cú pháp sơ đồ Mermaid của công cụ khác sẽ được Javadoc render.
- Đoạn mã ví dụ lớn có thể dùng `{@snippet}` và `snippet-files`, nhưng đó là cơ chế khác với `doc-files` dành cho trang văn bản phụ trợ.

## 7. Tài nguyên tĩnh và tùy chọn `-docfilessubdirs`

Nếu ảnh nằm **trực tiếp** cùng cấp với trang `.md` trong `doc-files`, link `![Mô tả](flow.svg)` dẫn đến một file ở cùng thư mục output. Với thư mục tài nguyên lồng nhiều cấp:

~~~text
src/com/example/codec/doc-files/
├── getting-started.md
└── assets/
    └── images/
        └── flow.svg
~~~

Javadoc có tùy chọn **`-docfilessubdirs`**, bật việc **sao chép sâu** các thư mục con trong `doc-files` cùng nội dung:

~~~bash
javadoc -encoding UTF-8 \
        -sourcepath src \
        -d api \
        -docfilessubdirs \
        com.example.codec
~~~

Khi đó, link trong `getting-started.md` là:

~~~md
![Quy trình chuẩn hóa](assets/images/flow.svg)
~~~

Sau build, kiểm tra `api/com/example/codec/doc-files/assets/images/flow.svg` thực sự tồn tại. Có thể giới hạn các thư mục con bằng `-excludedocfilessubdir`; tra `javadoc --help` hoặc command manual của JDK đang sử dụng.

Nên giữ một số quy ước:

- Đường dẫn URL dùng `/`, kể cả khi source được viết trên Windows.
- Tên file có phân biệt hoa/thường phải trùng link ở mọi hệ thống.
- Alt text cho ảnh phải giải thích ý nghĩa, không chỉ ghi “hình ảnh”.
- Không đưa secrets, đường dẫn nội bộ, ảnh không có quyền phân phối hay dữ liệu nhạy cảm vào `doc-files` vì nội dung có thể được xuất bản công khai.
- Kiểm tra việc copy assets sau khi deploy, không chỉ sau khi chạy `javadoc` trên máy local.

### 7.1. Phân biệt `doc-files` với overview

- `package-info.java` mô tả **một package**.
- `doc-files/*.md` tạo các trang hướng dẫn **bổ sung của package**.
- `-overview overview.md` có thể cung cấp nội dung Markdown cho trang **overview của toàn bộ bộ tài liệu**; tiêu đề overview còn được cấu hình bằng `-doctitle`.

Chúng bổ sung cho nhau. Một module lớn có thể có overview chung, mô tả từng package và nhiều hướng dẫn trong `doc-files` theo đúng chủ đề.

## 8. Phát hiện link hỏng và các lỗi thường gặp

| Biểu hiện | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Không xuất hiện `getting-started.html` | File không nằm đúng `doc-files` của package đang xử lý, hoặc dùng Javadoc trước JDK 23 | Xác minh `javadoc --version`, `-sourcepath`, package input và cây output |
| Title trang sai hoặc không như ý | Không có heading đầu tiên, nhầm metadata YAML | Đặt `# Tiêu đề` rõ ràng trong Markdown |
| Link từ class đến hướng dẫn báo 404 | Dùng `getting-started.html` ngay cấp package | Dùng `doc-files/getting-started.html` |
| Link từ hướng dẫn đến class báo 404 | Thiếu `../` | Dùng `../TextCodec.html` |
| Link từ hướng dẫn tới FAQ báo 404 | Dư `../` hoặc dẫn nhầm `.md` | Dùng `troubleshooting.html` |
| Link `#null-input` không cuộn đến mục | Không có `id="null-input"` tương ứng | Kiểm tra HTML tạo ra, đặt ID rõ ràng |
| Ảnh trong thư mục con bị thiếu | Chưa copy đệ quy hoặc URL tài nguyên sai | Dùng `-docfilessubdirs` và sửa link |
| JavaDoc reference báo warning | Tham chiếu Java không resolve được, thiếu type hoặc sai method signature | Dùng tên đầy đủ, cấu hình `-link` khi cần |
| JavaDoc tags hiển thị nguyên văn | Tag nằm trong vùng code literal, hoặc file không được standard doclet xử lý | Chuyển tag ra ngoài code và kiểm tra JDK/tool |
| Tiếng Việt bị lỗi ký tự | Source encoding và cấu hình xuất HTML không khớp | Dùng UTF-8; kiểm tra `-encoding` và output |
| Link chạy local nhưng lỗi trên website | Sai chữ hoa/thường, prefix URL, thiếu asset khi deploy | Test HTTP URL trên website đã xuất bản |

**Doclint không thay thế kiểm tra đường dẫn.** CommonMark có thể diễn giải một đoạn Markdown “sai ý” thành văn bản thuần và Javadoc không nhất thiết báo lỗi; các URL/anchors tới tệp HTML khác cũng không luôn được tool xác minh. Cần xem trang tạo ra bằng browser hoặc công cụ kiểm tra broken links.

### Quy trình kiểm tra trong dự án/CI

1. Ghim JDK toolchain dùng tạo tài liệu; ghi `javadoc --version` vào log.
2. Chạy Javadoc với đúng sourcepath/module path, package inputs và UTF-8.
3. Bật `-Xdoclint:all` và mức xử lý warning phù hợp; xem lại diagnostic thực tế.
4. Kiểm tra output có package/class pages, `doc-files` HTML và assets.
5. Mở các trang và kiểm tra link hai chiều, link anchors, ảnh, accessibility và external links.
6. Thử lại sau khi đổi tên file, thay package/module, đổi ID hoặc di chuyển assets.
7. Khi publish, kiểm tra URL trên site cuối cùng, nhất là khi site có URL prefix hoặc cache.

## 9. Bài thực hành tự đánh giá

### Thực hành A: xuất bản tài liệu nhiều trang

Tự tạo năm file theo phần 2, chạy lệnh Javadoc, sau đó kiểm tra:

- `javadoc --version` và bản JDK đã sử dụng.
- File `package-summary.html`, `TextCodec.html`, `getting-started.html`, `troubleshooting.html`.
- Link từ package tới hướng dẫn, từ class tới FAQ, từ guide về class/package và từ FAQ về guide.
- Ảnh `flow.svg` hiển thị đúng và có alt text.
- Fragment `#null-input` đưa browser tới đúng phần tử có ID `null-input`.

### Thực hành B: tự tạo rồi sửa broken link

Trong `package-info.java`, đổi `doc-files/getting-started.html` thành `getting-started.html`. Build lại vào thư mục output mới và bấm link từ package. Ghi URL mà browser tìm kiếm và nguyên nhân gặp 404; sau đó khôi phục link đúng và thử lại.

### Thực hành C: tạo anchor mới

Thêm vào `troubleshooting.md`:

~~~html
<h2 id="unicode-input">Dữ liệu Unicode</h2>
~~~

Thêm link `[Dữ liệu Unicode](troubleshooting.html#unicode-input)` trong `getting-started.md`. Build và mở URL có fragment, xác minh ID ở HTML đầu ra.

### Thực hành D: sao chép tài nguyên lồng sâu

Chuyển `flow.svg` vào `doc-files/assets/images/flow.svg` và đổi link thành `assets/images/flow.svg`. So sánh cây output khi dùng và khi bỏ `-docfilessubdirs`. Chỉ thực hành trong dự án mẫu, không chỉnh sửa thư mục của bài học thật.

### Câu hỏi tự kiểm tra

1. `package-info.java` và `doc-files/getting-started.md` khác nhau về mục đích thế nào?
2. Từ `TextCodec.html`, link tới hướng dẫn nên viết ra sao?
3. Từ `getting-started.html`, vì sao phải dùng `../TextCodec.html`?
4. `[TextCodec]` và `[TextCodec](TextCodec.html)` do thành phần nào resolve?
5. Javadoc lấy title của file Markdown độc lập từ đâu, có hiểu YAML front matter không?
6. Vì sao JavaDoc tags trong fenced code block không được xử lý?
7. Khi link đến method overload, nên dùng reference hay tự đoán URL/fragment?
8. Tùy chọn nào cần xét khi đặt ảnh trong `doc-files/assets/images`?
9. Dự án dùng named modules ảnh hưởng gì đến URL tại gốc website docs?
10. Vì sao `javadoc` build thành công chưa bảo đảm toàn bộ đường dẫn đều hoạt động?

## 10. Quy tắc áp dụng cho dự án mới

Dùng **Markdown Javadoc đã chuẩn hóa từ JDK 23** và công cụ JDK đang được bảo trì; đặt API contract sát source, còn tài liệu diễn giải dài trong `doc-files`. Với mỗi trang Markdown, tạo heading đầu tiên rõ nghĩa, dùng JavaDoc references cho phần tử Java và relative HTML URLs cho trang phụ. Giữ anchors ổn định và kiểm thử đường dẫn trên output. Ghim JDK/toolchain và kiểm tra tài liệu trong CI khi package, module, tên file hoặc tài nguyên thay đổi.

## Tài liệu chính thức

1. [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): cú pháp Markdown Javadoc chuẩn hóa từ Java 23.
2. [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): links, JavaDoc tags, standalone Markdown, title và giới hạn metadata.
3. [Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html): xác minh cơ chế vẫn còn áp dụng.
4. [JavaDoc Documentation Comment Specification JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): `doc-files/*.{html,md}`, tham chiếu Java và quy tắc tags.
5. [JavaDoc Documentation Comment Specification JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): quy tắc trên JDK hiện đại.
6. [Oracle JDK 23 — The javadoc Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): `-sourcepath`, `-docfilessubdirs`, `-link`, `-Werror` và encoding.
7. [Oracle JDK 23 — Output Generated by the Standard Doclet](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/std-doclet-output.html): cấu trúc thư mục của package, class và module.
8. [Oracle JDK 27 — The javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): cách chạy standard doclet trên JDK mới.

**Kết quả cần đạt:** tạo và xem được bộ Javadoc gồm package summary, một class API, hai trang Markdown phụ trợ và một SVG; làm chủ link giữa các trang, link Java elements, anchors và tài nguyên tĩnh; có thể chẩn đoán và sửa link hỏng sau khi build/deploy, trên JDK hiện đại không cần preview flags.
