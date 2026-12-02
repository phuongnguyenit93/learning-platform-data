# Loại bỏ thụt lề chung và giữ khoảng trắng có ý nghĩa

## 1. Mục tiêu bài học

Bài này thuộc chương **Javadoc Markdown** của module `JAVA_VERSION_JAVA23`, tập trung vào **cách công cụ `javadoc` chuẩn hóa khoảng trắng đầu dòng nhưng vẫn bảo toàn khoảng trắng có ngữ nghĩa** trong documentation comments bắt đầu bằng `///`. Đây không đơn thuần là chỉnh cho đẹp: indentation và trailing spaces có thể biến một đoạn văn thành code block, thay đổi cấp danh sách hoặc tạo ngắt dòng trong HTML.

Sau bài học bạn có thể:

1. Giải thích **ba bước xử lý** nội dung chú thích `///` và xác định lề chung trên **những dòng không rỗng**.
2. Phân biệt **lề Java trước dấu `///`** với **lề Markdown sau dấu `///`**.
3. Chứng minh việc bỏ lề chung vẫn giữ các lề **tương đối** để hiển thị code block, danh sách con và phần diễn giải tiếp dòng.
4. Hiểu vì sao **hai dấu cách cuối dòng** (trailing spaces) có thể có nghĩa trong CommonMark và vì sao `trim()` có thể phá tài liệu.
5. Viết các dòng trống đúng cú pháp `///` để không tách documentation comment thành hai nhóm độc lập.
6. Tạo Javadoc HTML bằng JDK 23 hoặc JDK mới được hỗ trợ, kiểm chứng kết quả hiển thị, và đưa kiểm tra whitespace vào code review/CI.

> **Kiến thức còn áp dụng đến 29/11/2026:** **JEP 467 — Markdown Documentation Comments** được phát hành trong **JDK 23**, vẫn có trên JDK mới, **không phải preview** và **không cần `--enable-preview`**. Các quy tắc khử thụt lề/giữ khoảng trắng được mô tả nhất quán trong **Oracle JDK 23 Javadoc Specification** và **JDK 27 Specification**. JDK 23 là bản non-LTS đã hết chu kỳ cập nhật phổ biến; dùng nó để học trong môi trường kiểm soát, còn khi build tài liệu dự án nên ưu tiên **JDK được vendor hỗ trợ** và thử công cụ trên đúng bản được triển khai.

**Phạm vi kiến thức:** Markdown trong Javadoc dựa trên **CommonMark**, cộng hỗ trợ Javadoc tags/links và simple GFM tables. Đừng giả định mọi extension của GitHub Markdown đều được hỗ trợ hoặc mọi trình hiển thị Markdown ngoài Javadoc đều xử lý y hệt.

## 2. Ba bước chuẩn hóa theo đặc tả

Markdown documentation comment là một chuỗi **các dòng liên tiếp**, mỗi dòng bắt đầu bằng một số khoảng trắng tùy chọn rồi tới `///`. Nội dung được xác định theo thứ tự:

1. **Loại bỏ khoảng trắng trước `///` và ba dấu `/`** trên từng dòng. Đây là phần thụt lề mã nguồn Java, không phải lề văn bản.
2. **Dịch nội dung sang trái**, xóa phần indentation **chung** cho đến khi **dòng không rỗng ít thụt lề nhất** không còn lề ở đầu. Dòng rỗng không được dùng để tìm độ lề tối thiểu.
3. **Giữ lại khoảng trắng đầu dòng vượt lề chung và tất cả khoảng trắng cuối dòng**. Những khoảng trắng ấy có thể có ngữ nghĩa Markdown, đặc biệt code block và hard line break.

```text
Dòng mã Java:
  [indent của Java][///][indent của nội dung Markdown][text][trailing]
            |        |                 |                |
            +--------+--> bỏ ở bước 1  |                |
                                       +-- trừ common --+
                                               indent
                     => giữ indent TƯƠNG ĐỐI + trailing whitespace
                                      |
                                      v
                         CommonMark / Javadoc render
```

**Không được triển khai bằng cách `trim()` hoặc `strip()` từng dòng.** Hai phương thức đó xóa cả khoảng trắng còn mang ý nghĩa; đặc tả không yêu cầu mọi dòng sau chuẩn hóa phải dồn về cột 0.

### 2.1. Lề Java khác lề nội dung

```java
public class Receipt {
    /// Giải thích cho field.
    ///
    ///     int total = 42;
    int total;
}
```

Trên hai dòng có chữ:

- Trước `///` có **4 dấu cách** do nằm trong class: **bỏ hết** ở bước 1.
- Sau `///` có **1 dấu cách** ở câu giải thích và **5 dấu cách** ở câu `int total = 42;`.
- Lề chung là **1 dấu cách**, nên nội dung sau chuẩn hóa có 0 và 4 dấu cách tương ứng.
- Nhờ dòng `///` rỗng ở giữa, phần bốn dấu cách có thể tạo **indented code block** thay vì bị gắn vào paragraph.

**Không cộng 4 dấu cách lề Java với 5 dấu cách nội dung rồi cho rằng lề Markdown là 9.**

### 2.2. Có thể bỏ dấu cách sau `///` nhưng đừng trộn tùy tiện

```java
///Không có dấu cách sau dấu slash.
class First {}

/// Có một dấu cách sau dấu slash.
class Second {}
```

Trong nhóm một dòng, cả hai đều là documentation comments hợp lệ. Tuy nhiên, trong **một nhóm nhiều dòng**, trộn `///Text` với `/// Text` khiến độ lề ít nhất có thể thành 0, làm thay đổi phần lề còn lại của các dòng khác. Quy ước dễ review: **một dấu cách sau `///` cho dòng có chữ**, và **chỉ `///` cho dòng trống**.

## 3. Tính lề chung bằng ví dụ có ký hiệu trực quan

Trong phần này, ký hiệu `·` chỉ đại diện cho **một dấu cách ASCII**, **không** dán ký hiệu ấy vào file Java thật.

### 3.1. Trường hợp common indent bằng 5

Source Java:

```java
public final class Example {
    ///     Mô tả giá trị.
    ///
    ///         int value = 42;
    int value;
}
```

Sau bước 1, loại bỏ lề Java và ba dấu slash:

```text
·····Mô tả giá trị.
<dòng trống>
·········int value = 42;
```

Trong những dòng **không rỗng**, lề tối thiểu là **5**. Bỏ 5 dấu cách chung, kết quả:

```text
Mô tả giá trị.
<dòng trống>
····int value = 42;
```

Bốn dấu cách còn lại **không bị xóa**, vì chúng biểu thị indentation **có chủ đích**. Khi có dòng trống ngăn cách như ví dụ, CommonMark nhận diện dòng `int value = 42;` là một đoạn mã thụt lề.

**Điểm dễ sai:** một indented code block không thể tự chen vào và chấm dứt paragraph đang tiếp diễn. Nếu viết liền hai dòng không có ranh giới block, bốn dấu cách chưa chắc cho kết quả như mong muốn.

### 3.2. Trường hợp lề chung bằng 0

```java
public final class Mixed {
    ///Dòng này có zero whitespace sau slash.
    ///    Dòng này có bốn dấu cách.
    int n;
}
```

Dòng ít lề nhất có độ lề 0; vì vậy **không loại bỏ thêm dấu cách** ở bước 2. Dòng thứ hai còn đủ bốn dấu cách, nhưng việc nó là indented code hay tiếp paragraph vẫn phụ thuộc cấu trúc CommonMark.

### 3.3. Không xóa lề độc lập từng dòng

Nếu sau bước 1 một nhóm có các lề sau:

| Dòng nội dung | Lề ban đầu | Lề còn lại với common indent = 2 |
|---|---:|---:|
| Câu mô tả | 2 | **0** |
| Mục danh sách con | 4 | **2** |
| Dòng mã | 6 | **4** |
| Một dòng khác | 3 | **1** |
| Dòng rỗng `///` | Không tính | Không làm giảm min |

Nếu dùng `line.stripLeading()` cho từng dòng, tất cả về 0, làm phẳng cấu trúc danh sách/code. Nếu dùng `line.strip()` thì còn làm biến mất trailing spaces.

## 4. Khoảng trắng đầu dòng sau chuẩn hóa mang ý nghĩa gì?

| Cấu trúc Markdown | Lề còn lại có thể quyết định điều gì? | Lưu ý |
|---|---|---|
| **Paragraph** | Newline đơn thường được xử lý thành *soft line break* | Không mặc định là xuống dòng HTML |
| **Indented code block** | 4 dấu cách đầu dòng có thể tạo code block | Cần ranh giới block hợp lệ |
| **List** | Số dấu cách xác định nested item và continuation | Cần xét độ rộng marker của list |
| **Fenced code block** | Giữ indentation của mã bên trong fences | Phải mở/đóng fences đúng |
| **Blockquote** | Lề và ký hiệu `>` xác định cấu trúc trích dẫn | Không xóa tùy tiện |
| **Simple GFM table** | Ký tự `|` cấu trúc bảng; spaces giúp căn chỉnh source | Có giới hạn theo Javadoc |
| **Javadoc tags** | `@param`, `@return` vẫn là tags ngoài code spans/blocks | Không dùng spaces để escape tags |

Nếu chép một đoạn code nhiều dòng vào Javadoc, **fenced code block thường dễ bảo trì hơn việc đếm 4 dấu cách**. Nhưng với một indented code block có chủ đích, chuẩn hóa lề chung vẫn phải giữ đủ bốn dấu cách khác biệt.

### 4.1. Code block thụt lề có dòng trắng phân tách

```java
public final class Total {
    /// Ví dụ đơn giản:
    ///
    ///     int total = 4;
    ///     total += 2;
    ///
    /// Kết quả dự kiến là 6.
    public static int value() {
        return 6;
    }
}
```

Sau khi bỏ lề chung, phần mã vẫn bắt đầu bằng bốn dấu cách; đoạn code được ngăn bằng các dòng `///`. Nếu thiếu dòng trống phía trước, CommonMark có thể coi dòng thụt lề là phần tiếp của paragraph.

### 4.2. Fenced code block bảo vệ lề thân chương trình

Để hiển thị source Java **có chứa ba backticks**, bài học dùng **bốn backticks ở hàng rào bên ngoài**; khi chép vào file `.java`, chỉ giữ các dòng bắt đầu `///`.

````java
public final class ExampleFence {
    /// Cách tính tổng:
    ///
    /// ```java
    /// int sum = 0;
    /// if (sum == 0) {
    ///     sum += 2;
    /// }
    /// ```
    ///
    /// Tham khảo thêm [Integer].
    public static int next(int value) {
        return value + 1;
    }
}
````

Trong nội dung được render, phần thân `if` giữ nguyên indentation, vì đó là **literal code trong fence**. Những JavaDoc tags như `{@link String}` nếu nằm **trong code fence** là text literal, không được diễn giải thành link Javadoc.

Không cần bật preview để dùng Javadoc Markdown; không nhầm với `{@snippet ...}`, một tính năng Javadoc khác dành cho ví dụ code có khả năng chú thích/kiểm soát sâu hơn.

## 5. Giữ trailing whitespace: soft break và hard line break

Theo CommonMark, **newline trong một paragraph không phải lúc nào cũng là ngắt dòng HTML**. Nội dung dạng:

```java
public final class LineBreaks {
    /// Dòng văn bản thứ nhất.
    /// Dòng văn bản thứ hai.
    public static void example() {}
}
```

thường được xem là **một paragraph** với *soft line break*. Trình duyệt có thể hiển thị hai dòng thành một dòng văn bản có khoảng trắng, tùy CSS/rendering. Không được suy “hai dòng `///` = hai dòng bắt buộc trong trang HTML”.

### 5.1. Hai dấu cách cuối dòng là hard break

Trong CommonMark, **ít nhất hai dấu cách ở cuối dòng** trước newline tạo một **hard line break** (thường được render thành một phần tử break tương đương `<br>`). **Javadoc giữ nguyên trailing whitespace** trong bước chuẩn hóa, vì vậy quy tắc này vẫn có ý nghĩa.

Mẫu Java dưới đây có **hai dấu cách ASCII thật sau dấu chấm** ở dòng `Bước một.`:

```java
public final class TwoSpaceBreak {
    /// Bước một.  
    /// Bước hai.
    public static void run() {}
}
```

Để nhìn thấy hai dấu cách vô hình, biểu diễn cùng nội dung bằng dấu `·` **chỉ trong sơ đồ**:

```text
///·Bước·một.··
///·Bước·hai.
             ^^ hai dấu cách SAU dấu chấm, TRƯỚC newline
```

Kết quả mong đợi là **hai dòng trong cùng đoạn văn**, không phải hai paragraph khác nhau. Đây chính là lý do **không chạy thao tác tự động `trimTrailingWhitespace`** lên mọi dòng `///` khi dự án chủ đích dùng two-space breaks.

### 5.2. Các lựa chọn dễ review hơn

Nếu công cụ format của nhóm luôn xóa trailing spaces, bạn có thể chọn cách không phụ thuộc khoảng trắng vô hình:

**Ngắt dòng CommonMark bằng backslash ở cuối dòng:**

```java
public final class BackslashBreak {
    /// Bước một.\
    /// Bước hai.
    public static void run() {}
}
```

**Tạo đoạn văn mới bằng dòng trống `///`:**

```java
public final class ParagraphBreak {
    /// Đoạn văn thứ nhất.
    ///
    /// Đoạn văn thứ hai.
    public static void run() {}
}
```

Hai cách khác nhau:

- Dấu backslash ở cuối dòng (hoặc hai trailing spaces) tạo **hard break trong cùng paragraph**.
- Một dòng trống `///` tạo **ranh giới giữa hai paragraphs**, thường có khoảng cách bố cục khác.
- Inline HTML `<br>` cũng có thể tạo line break, nhưng hãy ưu tiên cú pháp Markdown rõ ràng và tránh lạm dụng HTML khi không cần.

**Đừng cố tình thêm dấu cách cuối dòng để căn cột trong paragraph.** Việc giữ trailing spaces có chủ đích chỉ phù hợp nơi quy tắc Markdown quy định ý nghĩa. Nếu muốn giữ nguyên nhiều dấu cách *ở giữa* văn bản, dùng code span/block hoặc HTML/CSS phù hợp: paragraph HTML thông thường có thể gộp các khoảng trắng liên tiếp.

### 5.3. Thêm line break không phải thêm khoảng trắng trước `///`

So sánh:

| Source editor thay đổi | Có khả năng làm gì? |
|---|---|
| Bỏ bốn spaces **trước** `///` mà vẫn giữ Java syntax hợp lệ | Chỉ thay lề mã nguồn, nội dung Markdown sau bước 1 có thể giữ nguyên |
| Bỏ bốn spaces **sau** `///` ở dòng code | Thay đổi indented code/list nesting |
| Bỏ **hai spaces cuối dòng** trước newline | Hard break chuyển thành soft break |
| Thêm một dòng thật sự trống giữa hai dòng `///` | Tách thành **hai nhóm documentation comments**, nguy cơ mất phần đầu |
| Thay dòng `///` bằng dòng `/// ` | Vẫn là dòng documentation comment rỗng; xử lý lề dựa trên các dòng không rỗng |

**Quy tắc review:** hãy bật hiển thị whitespace ở IDE khi debug, nhưng không bắt buộc giữ mọi trailing spaces; chỉ giữ những trường hợp cần thiết cho tài liệu và có phép thử render tương ứng.

## 6. Giữ lề của danh sách và nội dung tiếp dòng

### 6.1. List và nested list

```java
public final class ListDoc {
    /// Quy trình:
    ///
    /// - Khởi tạo dữ liệu.
    ///   - Tạo một danh sách rỗng.
    ///   - Thêm hai mục.
    /// - Kiểm tra kết quả.
    ///   Mô tả thêm cho bước kiểm tra.
    public static void execute() {}
}
```

Để cấu trúc tương đối sau bước bỏ lề chung vẫn đúng:

- Dấu `-` của các mục cấp 1 bắt đầu từ cột Markdown 0.
- Dấu `-` của hai mục cấp 2 còn **2 dấu cách** trước marker.
- Dòng `Mô tả thêm...` có **2 dấu cách** để nằm trong nội dung continuation của mục trước.
- Không dùng một script “normalize” loại bỏ mọi leading spaces sau dấu `///`, vì kết quả có thể làm các mục cùng cấp hoặc tách phần diễn giải ra khỏi list.

Tính lề list dựa vào **độ rộng list marker và content indent**, không dựa vào quy tắc “cứ hai dấu cách là list con” cho mọi trường hợp. Với các marker `10.` hoặc checkbox, content indent cần điều chỉnh tương ứng để tránh lệch khi thay số thứ tự.

### 6.2. Nội dung code trong một list

Fenced code thường dễ ổn định hơn khi nhúng trong danh sách dài:

````java
public final class ListWithCode {
    /// Các bước chạy:
    ///
    /// 1. Khởi tạo số đếm.
    /// 2. Tăng số đếm:
    ///
    ///    ```java
    ///    int count = 1;
    ///    count += 2;
    ///    ```
    ///
    /// 3. Kiểm tra kết quả.
    public static void example() {}
}
````

Để fence thuộc đúng list item, bạn phải giữ **lề của code fence và các dòng liên quan** theo quy tắc CommonMark; đây là lý do lề tương đối cần được bảo toàn. Nếu HTML render đặt code block bên ngoài list, hãy kiểm kết quả và điều chỉnh lề/source chứ không đếm dấu cách trước `///`.

**Không dùng thụt lề quá mức ở đầu một paragraph để “làm cho đẹp”.** CommonMark có quy tắc block container cụ thể; lề vô tình 4 dấu cách có thể làm nội dung thành code.

## 7. Dòng trắng `///` liên tiếp khác một dòng source trống

Một chuỗi documentation comment cần các dòng `///` **nằm liền nhau**.

### 7.1. Đúng: dòng trắng là một phần của comment

```java
public final class GoodGap {
    /// Đoạn mô tả thứ nhất.
    ///
    /// Đoạn mô tả thứ hai.
    public static void run() {}
}
```

Dòng `///` giữa hai câu **vẫn là documentation comment**, nội dung của nó rỗng. Công cụ Javadoc nhìn thấy **một chuỗi ba dòng**, nên có thể render hai paragraphs.

### 7.2. Sai: dòng source trống chấm dứt chuỗi

```java
public final class BrokenGap {
    /// Đoạn thứ nhất sẽ không phải phần mô tả của method.

    /// Đoạn thứ hai là comment gần method hơn.
    public static void run() {}
}
```

Một **dòng source hoàn toàn trống** ở giữa khiến hai chuỗi `///` bị tách rời; khi có nhiều documentation comments gần một declaration, **chỉ comment gần declaration nhất được chọn**, phần trước là dangling comment và không trở thành mô tả method.

Đó là lỗi dễ xảy ra khi IDE tự chèn dòng trắng hoặc khi người dùng xóa `///` để “làm code thoáng hơn”.

### 7.3. Sai: chèn comment kiểu khác vào chuỗi

```java
public final class InterruptedDoc {
    /// Phần A sẽ bị ngắt bởi comment thường.
    // Ghi chú dành cho developer, không phải doc comment.
    /// Phần B ở gần method hơn.
    public static void run() {}
}
```

Một comment `//` bình thường cũng cắt chuỗi `///`. Nếu muốn viết giải thích **trong tài liệu**, dùng tiếp `///`. Nếu chỉ muốn ghi chú developer, đặt ngoài nhóm documentation comment đúng vị trí, tránh chia nhầm tài liệu công khai.

### 7.4. Dòng trắng không hạ common indent về 0

```java
public final class GapAndIndent {
    ///    Một đoạn có lề chung lớn.
    ///
    ///        int n = 7;
    public static int value() {
        return 7;
    }
}
```

Dòng `///` rỗng **không buộc common indent bằng 0**; chỉ các **dòng không rỗng** dùng để tìm lề nhỏ nhất. Vì vậy sau chuẩn hóa, đoạn `int n = 7;` vẫn có thêm bốn dấu cách.

## 8. Tabs, khoảng trắng không hiển thị và formatter

Đặc tả nói đến **whitespace characters**, nhưng tabs có **độ rộng hiển thị khác nhau** giữa editor và các thuật toán đo cột. Trộn tabs/spaces làm khó dự đoán list/code indentation khi render.

**Quy ước dự án có ích:**

1. **Dùng spaces trong nội dung Markdown sau `///`**; không dựa vào tab width của một IDE cụ thể.
2. Cho phép lề Java đứng trước `///` theo style guide, vì vùng ấy bị bỏ trước khi xử lý Markdown.
3. Dùng một khoảng trắng sau `///` với text thông thường; dùng thêm spaces chỉ khi có mục đích.
4. Giữ line endings nhất quán theo repo (LF hoặc CRLF) và encoding UTF-8; đừng thêm invisible non-breaking spaces để giả vờ là indentation bình thường.
5. Khi muốn hard break, cân nhắc **backslash ở cuối dòng** nếu team bắt buộc xóa trailing whitespace.
6. Review HTML được sinh ra, vì lề nhìn “đẹp” trong Java source **không đủ để chứng minh output đúng**.

**Không dùng `String.stripIndent()` làm quy tắc chuẩn hóa thứ hai trên nội dung Javadoc.** Đặc tả ghi quy tắc bỏ lề chung **tương tự** `String.stripIndent` nhưng **không cần xử lý đặc biệt trailing blank line**; dùng API này để mô phỏng mọi tình huống 1:1 có thể tạo kết quả khác. Với parser/renderer thực, công cụ `javadoc` mới là nguồn kết quả chuẩn.

## 9. Bài thực hành đầy đủ: `MarkdownSpacing23.java`

Tạo file **`MarkdownSpacing23.java`** với nội dung sau. Ví dụ không yêu cầu dependency, không dùng preview, không phụ thuộc JVM implementation cụ thể.

````java
/// Minh họa quy tắc khoảng trắng của **Javadoc Markdown** từ JDK 23.
///
/// # Cách dùng
///
/// Gọi [MarkdownSpacing23#increment(int)] để tăng một số nguyên.
/// Các mô tả code/list bên dưới được giữ lề **tương đối**.
public final class MarkdownSpacing23 {

    private MarkdownSpacing23() {
        // Utility class.
    }

    /// Tăng giá trị đầu vào lên một.
    ///
    /// - Nhận giá trị hiện tại.
    ///   - Trong ví dụ không có I/O hoặc shared state.
    /// - Trả về kết quả mới.
    ///
    /// Minh họa mã thụt lề:
    ///
    ///     int total = 3;
    ///     total += 1;
    ///
    /// Minh họa fenced code:
    ///
    /// ```java
    /// int result = increment(3);
    /// System.out.println(result); // 4
    /// ```
    ///
    /// Bước chuẩn bị.  
    /// Bước thực hiện.
    ///
    /// @param value giá trị sẽ tăng
    /// @return giá trị đầu vào cộng một
    public static int increment(int value) {
        return value + 1;
    }
}
````

**Quan trọng:** ở dòng `Bước chuẩn bị.` có **hai dấu cách ASCII thật ở cuối dòng, trước newline**. Một số giao diện sao chép hoặc formatter có thể xóa chúng; nếu không còn, dòng này trở thành soft break. Cách kiểm tra là **bật hiển thị whitespace** trong IDE hoặc xem nội dung ký tự thô của dòng trong editor. Nếu team không giữ được trailing spaces, đổi ví dụ thành dấu backslash cuối dòng hoặc dùng các paragraph riêng.

### 9.1. Biên dịch và sinh tài liệu

Trong terminal mà cả `java`, `javac` và `javadoc` đều trỏ đúng JDK 23 hoặc JDK mới phù hợp:

```bash
java --version
javac --version
javadoc --version

javac -encoding UTF-8 --release 23 MarkdownSpacing23.java

javadoc -encoding UTF-8 -docencoding UTF-8 \
    -Xdoclint:all \
    -d docs \
    MarkdownSpacing23.java
```

**Windows PowerShell:** chạy lệnh `javadoc` trên **một dòng**, hoặc dùng ký tự nối dòng PowerShell là backtick (khác với backslash `\` trong shell POSIX):

```powershell
javadoc -encoding UTF-8 -docencoding UTF-8 -Xdoclint:all -d docs MarkdownSpacing23.java
```

**Kết quả mong đợi:** tạo được thư mục `docs/` và trang tài liệu class, thường là `docs/MarkdownSpacing23.html` trong default package. Nội dung có class description, danh sách lồng, hai đoạn code và mô tả `@param`/`@return` cho phương thức.

**Không dựa duy nhất vào exit code của `javac`.** Việc biên dịch Java thành công không chứng minh phần Markdown đã được render đúng: cần chạy **chính `javadoc`** và mở HTML.

### 9.2. Kiểm kết quả trong HTML

Hãy mở trang HTML được tạo bằng trình duyệt hoặc HTML viewer an toàn, đối chiếu:

| Thành phần | Mong đợi | Dấu hiệu lỗi |
|---|---|---|
| Class description | Có heading và link tới phương thức `increment(int)` | Doc comment không gắn với class hoặc link không giải quyết được |
| Danh sách chính | Hai mục cấp 1, một mục con phía dưới mục đầu | Formatter làm mất 2 spaces thụt lề |
| Indented code | Hai dòng `int total...` trong code block | Thiếu `///` rỗng hoặc mất 4 spaces |
| Fenced code | Giữ dấu ngoặc và thứ tự lệnh | Thiếu backtick mở/đóng hoặc mất prefix `///` |
| Hard break | `Bước chuẩn bị.` và `Bước thực hiện.` xuất hiện ở hai dòng của cùng paragraph | Hai trailing spaces đã bị xóa |
| Method tags | Có văn bản của `@param value` và `@return` | Tag bị đưa vào code block hoặc comment bị ngắt |

**Không kiểm bằng cách đếm số dòng của HTML.** Doclet có quyền điều chỉnh layout, CSS và cấu trúc phần tử giữa JDK updates. Hãy kiểm **ngữ nghĩa hiển thị** và những phần tử có tính quyết định, ví dụ code block/list/break/anchor.

### 9.3. So sánh với phép thử âm tính

Sao chép file **trong thư mục lab của riêng bạn** thành các phiên bản thử nghiệm (không ghi vào module knowledge):

1. **Bỏ dòng `///`** giữa `Minh họa mã thụt lề:` và `int total`. Chạy lại Javadoc; quan sát đoạn code có còn là code block hay không.
2. **Xóa bốn spaces sau `///`** trước các dòng `int total`. Code block có thể thành văn bản thường.
3. **Xóa hai spaces cuối dòng** tại `Bước chuẩn bị.`. Hard break có thể thành soft break.
4. **Thay dòng `///` bằng một dòng thực sự rỗng** giữa các mô tả. Javadoc có thể chỉ lấy nhóm comment gần declaration nhất.
5. **Dịch cả cụm `///` của method sang phải 4 spaces trước slash**, không đổi spaces sau slash. Kết quả Markdown **nên giữ cùng cấu trúc** vì lề trước slash bị bỏ.

Sau mỗi phép thử, **tạo output vào một thư mục mới** hoặc xóa đúng thư mục `docs` trong thư mục lab của bạn rồi sinh lại, tránh nhìn nhầm HTML cũ. Bài này chỉ yêu cầu hiểu sự thay đổi, **không khuyến nghị intentionally làm hỏng Javadoc của dự án thật**.

## 10. Bài thực hành đo lề với Java SE thuần

Có thể tạo một chương trình nhỏ **mô phỏng** bước bỏ common indent để thấy rõ phép tính. Đây **không phải parser Javadoc đầy đủ**: nó giả định người học đã loại prefix `///` và chỉ dùng **spaces ASCII**, không xử lý đầy đủ tabs/unicode hoặc mọi block rules của CommonMark.

Tạo file **`IndentTrace23.java`**:

```java
import java.util.List;

public final class IndentTrace23 {

    private static int leadingSpaces(String line) {
        int count = 0;
        while (count < line.length()
                && line.charAt(count) == ' ') {
            count++;
        }
        return count;
    }

    public static void main(String[] args) {
        // Đây là nội dung SAU khi bỏ phần lề Java và prefix "///".
        List<String> lines = List.of(
                "     Mô tả giá trị.",
                "",
                "         int value = 42;",
                "     Dòng đầu.  ",
                "     Dòng sau.");

        int common = Integer.MAX_VALUE;
        for (String line : lines) {
            if (!line.isBlank()) {
                common = Math.min(common, leadingSpaces(line));
            }
        }
        if (common == Integer.MAX_VALUE) {
            common = 0;
        }

        System.out.println("Common indent: " + common);

        for (String line : lines) {
            // Chỉ thao tác trên ví dụ ASCII spaces, không trim end.
            int remove = Math.min(common, leadingSpaces(line));
            String result = line.substring(remove);

            if (result.isEmpty()) {
                System.out.println("<empty>");
            } else {
                System.out.println(result.replace(' ', '·'));
            }
        }
    }
}
```

Biên dịch/chạy trên JDK 23 hoặc JDK hiện đại:

```bash
javac -encoding UTF-8 --release 23 IndentTrace23.java
java IndentTrace23
```

Kết quả mong đợi (dấu `·` biểu diễn khoảng trắng):

```text
Common indent: 5
Mô·tả·giá·trị.
<empty>
····int·value·=·42;
Dòng·đầu.··
Dòng·sau.
```

**Tại sao `Dòng đầu.··` giữ hai dấu cách?** Bởi vì code chỉ loại bỏ phần lề chung **ở đầu dòng**, không gọi `trim` ở cuối. Chương trình được thiết kế để giúp hình dung bước tiền xử lý; **không dùng nó làm công cụ thay Javadoc** cho tài liệu thật. Những khác biệt do tabs, whitespace Unicode, CommonMark và tag parsing vẫn cần kiểm bằng `javadoc`.

### 10.1. Ranh giới với `String.stripIndent()`

Tài liệu Javadoc nêu quy tắc tương tự `String.stripIndent()` nhưng **không phải một phép gọi tương đương 1:1** trong mọi trường hợp, nhất là cách xử lý dòng rỗng cuối. `IndentTrace23` cố ý chỉ làm rõ lề chung trên chuỗi mẫu và **giữ nguyên trailing spaces**, chứ không dạy viết một công cụ tái hiện toàn bộ implementation của `javadoc`.

Nếu parser của bạn có mục tiêu đọc Java source và diễn giải documentation comments, **đừng** tự viết một regex thay mọi `///` rồi gọi `stripIndent()` và coi kết quả luôn đúng; hãy dựa trên compiler/doclet API phù hợp hoặc xác minh theo Javadoc spec và test cases.

## 11. Các trường hợp dễ gây bất ngờ

### 11.1. Dòng chứa mỗi `///` không phải comment “không có tác dụng”

Dòng này có thể **nối hai khối nội dung thành hai paragraph** mà vẫn giữ chung một documentation comment. Dòng blank được tính là **nội dung của chuỗi**, nhưng **không quyết định mức lề chung**.

### 11.2. Dấu `///` giữa một dòng code thường không phải prefix tài liệu

Để là Markdown documentation comment, dòng phải bắt đầu bằng **khoảng trắng tùy chọn rồi `///`** và xuất hiện ở nơi được Javadoc công nhận để gắn với một declaration. Đặt `///` vào một string literal hoặc cuối dòng có Java code không biến nó thành documentation comment.

### 11.3. `///` cho phép ví dụ chứa các chuỗi khó viết trong block comment

Một lợi thế của syntax line-comment là có thể minh họa các ký tự như dấu kết thúc block comment `*/` mà không vô tình kết thúc documentation comment, miễn văn bản nằm **trong nội dung dòng `///`**. Ví dụ trong một fenced code block:

````java
public final class ParserExample {
    /// Mã mẫu có cú pháp comment:
    ///
    /// ```java
    /// /* mô tả bên trong ví dụ */
    /// int value = 7;
    /// ```
    public static int sample() {
        return 7;
    }
}
````

Không cần escape bất thường để trình bày comment trong example. Điều này **khác** việc bạn dùng chính cú pháp `/** ... */` để bao toàn bộ nội dung Javadoc truyền thống.

### 11.4. `@param` và `{@link}` vẫn được nhận diện đúng ngữ cảnh

- Trong main description, `{@link String}` là inline Javadoc tag; Javadoc còn hỗ trợ reference links Markdown như `[String]`.
- `@param` ở đầu dòng nội dung có thể mở một **block tag**; indentation không phải phương án chắc chắn để làm nó thành text literal.
- Trong code span hoặc code block, các chuỗi `{@link ...}` và `@param` được xử lý như **text**, không phải tags.
- Một Markdown comment có main description và block tags: **main description không tiếp tục sau block tags**. Đừng dùng một khoảng trắng hoặc dòng trống để mong nội dung sau `@param` quay về phần mô tả chính.

### 11.5. Javadoc vẫn có thể tạo HTML dù Markdown chưa đúng ý

Theo đặc tả, CommonMark có thể diễn giải một số cú pháp “tưởng là sai” thành **văn bản thường** mà không báo lỗi. Chạy `javadoc` xong với exit code 0 **không chứng minh indentation, hard breaks hoặc danh sách đã đúng**. Vì vậy review phải kiểm trang HTML thật hoặc có snapshot/HTML assertions phù hợp.

## 12. Bảng lỗi và cách xác minh

| Triệu chứng | Nguyên nhân có khả năng | Cách khắc phục |
|---|---|---|
| Code ví dụ hiển thị như paragraph | Thiếu dòng `///` phân tách trước **indented code block** | Thêm dòng `///`, giữ bốn spaces sau common indent; hoặc dùng fenced code |
| Một code line bị dồn sang trái | Formatter xóa spaces **sau `///`** | Khôi phục thụt lề tương đối trong nội dung comment |
| Dòng mô tả bị render thành code block | Một dòng giữ lại 4 spaces không có chủ đích | Tính lại common indent của toàn chuỗi; kiểm dòng có mức lề nhỏ nhất |
| List item con hóa thành item ngang cấp | Đã xóa spaces trước bullet con | Giữ mức indent đúng theo CommonMark marker |
| Phần diễn giải rời khỏi list | Continuation text bị giảm indent | Dịch lại theo content indent của list item |
| Hai câu không xuống dòng như mong đợi | Trailing spaces bị xóa, chỉ còn *soft break* | Dùng 2 spaces cuối dòng, backslash hard break hoặc tách paragraph |
| HTML có khoảng cách giữa hai paragraphs quá lớn | Đã thêm dòng `///` thay cho hard break | Dùng hard break nếu mong muốn cùng paragraph |
| Nửa đầu documentation comment biến mất | Có dòng source trống giữa hai nhóm `///` | Thay bằng một dòng `///` để giữ chuỗi liên tiếp |
| Javadoc báo thiếu mô tả cho method | `///` không đứng ngay trước declaration hoặc bị comment khác chèn | Chuyển chú thích sát declaration, không ngắt nhóm |
| `@param` hiển thị sai hoặc mở section ngoài ý muốn | Đặt `@param` ngoài code literal / sai cấu trúc block tags | Đưa tag vào vị trí mô tả thích hợp, dùng code span/fence khi muốn ký tự literal |
| Fenced code thiếu nửa sau | Thiếu fence đóng, sai số backticks hoặc xóa `///` | Giữ hai fence phù hợp, review HTML |
| Trong source chỉ còn ký hiệu `·`, nội dung có dấu chấm lạ | Lấy ví dụ minh họa khoảng trắng làm source thật | Thay `·` bằng **spaces ASCII**, không dùng ký hiệu trong mã |
| Tabs khiến lề hiển thị khác giữa IDE và HTML | Trộn tabs/spaces, khác tab stops | Dùng spaces nhất quán trong comment content |
| `javadoc` không nhận `///` như documentation comment | Đang dùng Javadoc của JDK trước 23 hoặc comment đặt sai chỗ | Kiểm `javadoc --version`, chuyển sang JDK 23+ được hỗ trợ |
| JDK mới có Javadoc nhưng HTML layout khác | Doclet/CSS thay đổi theo bản vá | So ngữ nghĩa block/line break và links, không phụ thuộc byte-for-byte HTML |
| Test `javac` PASS nhưng tài liệu vẫn sai | Compile không đánh giá toàn bộ CommonMark rendering | Chạy `javadoc`, mở HTML, kiểm cấu trúc và doclint |
| `trim()` trên từng dòng cho output khác | Xóa lề tương đối/trailing spaces | Chỉ xóa common indent theo spec; để `javadoc` thực hiện |

### 12.1. Cách chẩn đoán có thứ tự

Khi output khác mong đợi, tiến hành theo chuỗi:

1. **Xác nhận công cụ:** `javadoc --version` của JDK 23 hoặc mới hơn, và đúng source file đang được xử lý.
2. **Kiểm chuỗi `///`:** mọi dòng có nằm liền nhau không, có blank source line hoặc `//` thường chen ngang không?
3. **Bỏ prefix bằng mắt:** xác định chính xác phần lề Java đứng trước dấu slash và phần indent của Markdown đứng sau slash.
4. **Tìm common indent:** chỉ xét những dòng không rỗng; tìm dòng ít lề nhất.
5. **Tính phần còn lại:** với từng dòng, lấy indent ban đầu trừ common indent; **không trim trailing spaces**.
6. **Xác định block:** paragraph, list, nested list, indented/fenced code, block tags hay raw HTML.
7. **Đọc trang HTML:** kiểm bằng mắt/trình duyệt và logs `javadoc`, bổ sung phép thử có tính quyết định.
8. **Sửa ít nhất:** khôi phục spaces hoặc thêm `///`/fence ở đúng nơi; chạy lại Javadoc.

**Không cần và không nên** sửa compiler flags preview, Java module opens hoặc cài một Markdown parser khác chỉ để “giải quyết” lỗi thụt lề trong Javadoc chuẩn.

## 13. Quy trình kiểm tra trong dự án/CI

### 13.1. Checklist cho code review

Người review một thay đổi có thêm hoặc sửa `///` nên tự hỏi:

- Dòng nào sau `///` có mức thụt lề nhỏ nhất? Nó có vô tình làm thay đổi common indent không?
- Các code blocks được ngăn đúng bằng dòng `///` hoặc dùng fences?
- Dòng có hai trailing spaces có phải hard break **có chủ đích**? Nếu có, formatter của dự án có giữ được không?
- Danh sách con/continuation text vẫn nằm dưới mục cha sau khi tính lề?
- Documentation comments có **liên tiếp** và đứng ngay trước declaration?
- Block tags như `@param`/`@return` có nằm trong section đúng, không bị nhầm với code literal?
- Các reference links có trỏ tới phần tử Java hợp lệ, không tạo broken links?
- Nội dung HTML render có dễ tiếp cận (đặc biệt code blocks, headings, lists) và đúng nghĩa?

**Đừng thiết lập một quy tắc “mọi trailing spaces đều là lỗi” mà không có ngoại lệ hoặc thay thế an toàn** cho Markdown hard breaks. Nếu repo bắt buộc xóa trailing spaces, hãy **chọn backslash hard break** trong source để tuân thủ cả hai chính sách.

### 13.2. Tự động hóa nên kiểm điều gì?

Một pipeline tài liệu có thể dùng các bước:

```text
Lấy đúng commit và JDK vendor/build được hỗ trợ
                    |
                    v
Xác nhận javadoc --version và encoding UTF-8
                    |
                    v
Biên dịch source/kiểm Java language level nếu cần
                    |
                    v
Chạy javadoc với -Xdoclint:all
                    |
                    v
Thu diagnostics và kiểm các Javadoc tags/links
                    |
                    v
Kiểm HTML output hoặc snapshot có chủ đích:
  - paragraph vs code block
  - nested list
  - hard break
  - comment không bị split
                    |
                    v
Chấp nhận merge hoặc sửa đúng source whitespace
```

Ví dụ build docs trong project đơn giản:

```bash
javadoc -encoding UTF-8 -docencoding UTF-8 \
    -Xdoclint:all \
    -d docs \
    MarkdownSpacing23.java
```

Trong project thật, Maven Javadoc Plugin hoặc Gradle `javadoc` task có thể chọn **toolchain/doclet riêng**. Cần kiểm **JDK thực sự chạy Javadoc**, không chỉ JDK trong terminal. Không assume một `README.md` đã render được Markdown đồng nghĩa `///` ở source sẽ được xử lý như trong Javadoc.

**Giới hạn của automation:** `-Xdoclint:all` bắt được các lỗi Javadoc/HTML/tag phù hợp, nhưng không thể biết **ý định** của một hard break bị xóa nếu kết quả vẫn là Markdown hợp lệ. Test ngữ nghĩa HTML hoặc review bằng mắt vẫn cần thiết với tài liệu quan trọng.

### 13.3. Gợi ý kiểm tra diff

Khi review tài liệu Markdown Javadoc:

- Dùng chế độ **show whitespace changes** hoặc diff không bỏ qua whitespace. Một số tùy chọn “ignore whitespace” có thể giấu đúng thay đổi làm hỏng code block.
- Trên IDE, mở **Render/Preview Javadoc** nếu tool hỗ trợ, nhưng lấy **trình Javadoc của target JDK** làm tham chiếu cuối.
- Nếu source định nghĩa public API, có thể giữ một doc-generation job chạy tự động trên PR.
- Tránh đặt secrets, tokens, credentials hay dữ liệu người dùng vào code examples được xuất ra API docs.
- Đặt quyền publish phù hợp, vì Javadoc có thể sinh trang HTML công khai từ comment nội bộ.

## 14. Bài tập vận dụng kèm lời giải

### Bài 1 — Tính common indent

Cho nội dung sau bước bỏ prefix:

```text
····Dòng A
········Dòng B
<empty>
·····Dòng C
```

Hỏi common indent bằng bao nhiêu và còn bao nhiêu dấu cách trước mỗi dòng không rỗng?

**Đáp án:** common indent = **4**; dòng A còn **0**, dòng B còn **4**, dòng C còn **1**. Dòng rỗng không quyết định lề tối thiểu. Đây là phép toán trừ cùng một lượng cho các dòng, không phải `stripLeading()` từng dòng.

### Bài 2 — Vì sao một dòng mã không thành code block?

```java
/// Đây là một ví dụ:
///     int n = 1;
public class MissingGap {}
```

Giải thích vì sao vẫn có thể là paragraph tiếp diễn, và sửa thế nào.

**Đáp án:** CommonMark không để indented code block tự ngắt paragraph đang tiếp diễn; thêm `///` dòng trống trước dòng mã hoặc dùng fence.

### Bài 3 — Lề nào bị loại bỏ?

```java
public class Alignment {
        /// Tài liệu được canh vào bên trong.
        ///   Dòng này có thêm hai spaces.
        public void run() {}
}
```

**Đáp án:** lề Java (8 spaces trước `///`) **bị bỏ toàn bộ**. Lề nội dung sau slash là 1 và 3, nên common indent 1; dòng hai **còn hai spaces**. Đừng cộng 8 vào phép tính.

### Bài 4 — Hard break bị mất

Hai dòng `///` từng hiển thị xuống dòng riêng nhưng bỗng dồn thành một dòng sau khi bật formatter “trim trailing whitespace”. Hãy nêu **ít nhất hai cách sửa**.

**Đáp án:** giữ có chủ đích **ít nhất hai trailing spaces** và đặt ngoại lệ formatter phù hợp; hoặc dùng **backslash hard break** ở cuối dòng. Nếu muốn hai paragraphs riêng thay vì hai dòng trong cùng paragraph, dùng một dòng `///` rỗng. Luôn chạy lại Javadoc để kiểm output thực.

### Bài 5 — Chuỗi comments bị ngắt

```java
/// Giải thích thứ nhất.

/// Giải thích thứ hai.
public class Split {}
```

Câu nào sẽ gắn với class?

**Đáp án:** chỉ **nhóm comment gần declaration hơn** (nhóm thứ hai). Thay dòng hoàn toàn rỗng bằng `///` để hai phần cùng thuộc một documentation comment.

### Bài 6 — Danh sách lồng nhau

Cho:

```java
/// - Bước 1
///   - Bước 1.1
/// - Bước 2
public class Steps {}
```

Nếu bỏ hai spaces sau slash trước `- Bước 1.1`, tác động có thể là gì?

**Đáp án:** item 1.1 có thể chuyển thành **cùng cấp** với các mục lớn thay vì là mục con. Không dựa vào indentation của Java trước `///` để phục hồi cấp danh sách.

### Bài 7 — Fenced code và Javadoc tags

Trong một fence, văn bản có `@Override` và `{@link String}`. JavaDoc có nên diễn giải những ký tự ấy thành tags/links?

**Đáp án:** **Không**. Trong fenced/indented code blocks hoặc inline code spans, nội dung là text literal. Bên ngoài các vùng ấy, các Javadoc tags có thể được xử lý bình thường.

### Bài 8 — Thực hành end-to-end

Tự tạo `MarkdownSpacing23.java`, chạy `javac` và `javadoc`, xác minh:

- Đúng 2 cấp danh sách.
- Có indented và fenced code blocks.
- Có hard break giữa `Bước chuẩn bị` và `Bước thực hiện`.
- Có `@param` và `@return` hợp lệ.
- Không thấy một đoạn documentation bị bỏ quên do tách nhóm `///`.

**Đáp án tự chấm:** chỉ báo “đạt” khi có output HTML và kiểm được năm điều trên. Nếu chỉ compile thành công, bài chưa hoàn tất.

## 15. Checklist ghi nhớ

- [ ] Biết JEP 467 Javadoc Markdown có từ JDK 23 và còn được hỗ trợ trên JDK hiện đại; **không cần preview**.
- [ ] Nhận diện comment hợp lệ là các dòng **liên tiếp**, mỗi dòng có thể thụt lề trước `///`.
- [ ] Biết phần lề Java trước `///` bị loại bỏ trước khi xử lý nội dung Markdown.
- [ ] Tìm **min indent chỉ trong các dòng không rỗng** sau khi bỏ prefix.
- [ ] Chỉ trừ **common indent**, giữ lề vượt mức của code/list.
- [ ] Không dùng `trim`/`strip`/`stripLeading` cho từng dòng như thuật toán thay thế.
- [ ] Hiểu code block thụt lề 4 spaces cần ranh giới block phù hợp.
- [ ] Biết dùng fenced code và giữ indentation bên trong.
- [ ] Biết hai trailing spaces hoặc backslash cuối dòng có thể tạo **hard line break**.
- [ ] Biết newline thường trong paragraph có thể chỉ là **soft break**.
- [ ] Biết dòng `///` giữ một dòng rỗng **bên trong comment**, khác blank source line.
- [ ] Không xen `//` hoặc một dòng source trống vào chuỗi `///` đang gắn với declaration.
- [ ] Dùng spaces nhất quán sau `///`, hạn chế tabs trộn.
- [ ] Không coi `@param` là text literal ngoài code block/span.
- [ ] Đã chạy `javadoc` trên JDK 23+ phù hợp, đọc warnings và kiểm HTML.
- [ ] Có phương án xử lý khi formatter xóa trailing whitespace hoặc đổi list indentation.
- [ ] Chọn JDK còn được vendor cập nhật để sinh tài liệu production; ghi rõ JDK/toolchain dùng cho CI.

## 16. Nguồn chính thức và tham khảo còn hiệu lực

1. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — nguồn gốc `///`, thuật toán khử lề chung và bảo toàn trailing whitespace; delivered từ JDK 23.
2. [Oracle — JavaDoc Documentation Comment Specification, JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html) — đặc tả tại thời điểm feature được giới thiệu; mục **Markdown Content** và **Markdown Documentation Comments**.
3. [Oracle — Markdown in Documentation Comments, JDK 24](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html) — hướng dẫn `///`, common indent, code blocks, Javadoc tags, GFM tables, links và HTML.
4. [Oracle — JavaDoc Documentation Comment Specification, JDK 27](https://download.java.net/java/early_access/jdk27/docs/specs/javadoc/doc-comment-spec.html) — xác nhận quy tắc lề/khoảng trắng tiếp tục hiện diện trong tài liệu JDK mới; khi triển khai kiểm tra tài liệu bản chính thức tương ứng vendor/build.
5. [Oracle — The `javadoc` Command, JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html) — `-d`, encoding, doclint và cách sinh tài liệu.
6. [Oracle — The `javac` Command, JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — `--release` và compile Java source, phân biệt compiler với doclet.
7. [CommonMark Specification](https://spec.commonmark.org/) — indented/fenced code blocks, whitespace, soft/hard line breaks và lists.
8. [GitHub Flavored Markdown Specification — Tables](https://github.github.com/gfm/#tables-extension-) — nền tảng cho simple pipe tables được Javadoc hỗ trợ.
9. [Oracle — Javadoc DocLint](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html) — hỗ trợ `-Xdoclint`, nhưng output hợp lệ vẫn cần review ngữ nghĩa.
10. [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484) — ví dụ phân biệt tính năng API đã chuẩn từ JDK 24 với Javadoc Markdown đã chuẩn từ JDK 23; không dùng preview flag để xử lý indentation.

**Tóm tắt hành động:** Bỏ **chỉ lề chung**, giữ **lề khác biệt và trailing spaces**, viết dòng trống dưới dạng **`///`**, sau đó **xem HTML** được `javadoc` sinh ra. Đó là cách kiểm tra còn đúng trên Java hiện đại.
