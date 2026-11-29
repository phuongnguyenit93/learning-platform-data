# Ghi @since và trạng thái API chính xác

## 1. Tại sao thông tin phiên bản là một phần của chất lượng API?

Khi đọc Javadoc, người dùng thư viện cần biết **API bắt đầu có mặt từ phiên bản nào**, **còn được khuyến nghị sử dụng không**, **đang preview/incubator hay đã chính thức**, và **nếu bị deprecated thì phải chuyển sang đâu**. Nếu thiếu hoặc ghi sai thông tin, ứng dụng có thể biên dịch trên laptop nhưng lỗi trên runtime được tổ chức hỗ trợ, hoặc gọi một API sắp bị loại bỏ mà không biết.

**`@since` là một Javadoc block tag đã ổn định từ lâu.** Từ Java 23, bạn có thể viết tài liệu bằng **Markdown documentation comments `///` (JEP 467, tính năng chính thức)** và dùng `@since` như trong comment truyền thống `/** ... */`.

Bài thuộc chương **Chất lượng tài liệu**, module **`JAVA_VERSION_JAVA23`**. Bối cảnh gồm các khả năng từ Java 23 vẫn hữu ích khi phát triển bằng JDK mới: Javadoc Markdown, API của thư viện chuẩn và công cụ, cùng cách phân biệt tính năng **final** với **preview/incubating** qua các bản Java 24, 25, 27.

Sau bài này, bạn có thể:

1. Ghi đúng `@since` cho module, package, type và member; **không thay đổi nó chỉ vì bản phát hành hiện tại tăng**.
2. Tách ba mốc: **giới thiệu API**, **đánh dấu deprecated**, **dự kiến loại bỏ**.
3. Viết đúng `@Deprecated(since = "...", forRemoval = ...)` đồng thời với `@deprecated` và liên kết đến lựa chọn thay thế.
4. Đọc đúng nhãn **Preview API**, **Incubating Feature** và **Since** trên trang Javadoc của JDK.
5. Dùng `javadoc --since`, `-version`, `-Xdoclint:all` và kiểm tra trang **New API / Deprecated API**.
6. Thiết kế quy trình review/CI tránh thông tin sai hoặc lẫn **phiên bản thư viện** với **phiên bản Java**.

> **Phạm vi thời gian đến tháng 11/2026:** JDK 23 là bản non-LTS đã qua chu kỳ cập nhật thông thường, thích hợp để tái hiện nguồn học/migration. Markdown Javadoc, `@since`, `@Deprecated` và các cơ chế Javadoc mới trong bài vẫn áp dụng trên JDK hiện đại, chẳng hạn **JDK 25 LTS** và **JDK 27**. Với sản phẩm mới, nên triển khai trên JDK được nhà cung cấp hỗ trợ và kiểm tra chính phiên bản thư viện/Javadoc đang dùng; **không giữ nguyên mô tả preview Java 23 khi API đã final**.

## 2. `@since` nghĩa là gì — và không nghĩa là gì?

Theo **JavaDoc Documentation Comment Specification** của Oracle, **`@since release`** chỉ ra **bản phát hành phần mềm đầu tiên có API element được tài liệu hóa**. Standard doclet hiển thị mục **Since** trong HTML.

```java
/// Phân loại một chuỗi theo quy tắc của thư viện.
///
/// @since 1.4
public final class TextClassifier {
    // ...
}
```

Nếu `TextClassifier` là lớp thuộc **thư viện nội bộ phiên bản 1.4**, `@since 1.4` nghĩa là class đã được công bố từ **bản 1.4 của thư viện**. Nó **không** nói code chạy trên Java 1.4, cũng **không** tự chứng minh mức tương thích JVM tối thiểu.

**Bốn câu thường bị nhầm:**

| Câu hỏi của người đọc | Metadata nên dùng | Không suy ra từ |
| --- | --- | --- |
| “API này được giới thiệu ở release nào?” | **`@since 1.4`** | `@version`, version của JDK đang chạy |
| “API này bắt đầu không được khuyến nghị từ bản nào?” | **`@Deprecated(since = "2.0")`** và `@deprecated` | `@since 1.4` |
| “Đang có chủ ý loại bỏ API trong tương lai?” | **`@Deprecated(forRemoval = true)`**, release policy | Không mặc định từ `@Deprecated` hoặc `@since` |
| “API đã final, preview hay incubator?” | **JEP, Javadoc preview/incubator banner, module, release notes** | Một mình chữ **Since** |

### Phân biệt namespace phiên bản

Trong một dự án, có thể tồn tại nhiều cách đánh số:

- **Java/JDK release:** `23`, `24`, `25`, `27`.
- **Phiên bản thư viện:** `1.0`, `1.2`, `2.0` hoặc `2026.11` theo quy định của thư viện.
- **Phiên bản thực thi/triển khai:** build hash, commit, container image tag.
- **Trạng thái tương thích:** final, preview, incubating, deprecated, for removal, removed.

**`@since` phải sử dụng namespace phát hành của API bạn đang tài liệu hóa**, không mặc định lấy `java -version`. Với mã thư viện do đội phát triển sở hữu, `@since 1.2` có thể hoàn toàn đúng dù class được viết bằng **Java 25**. Với **Java Platform API**, `@since 23` theo tài liệu JDK chỉ phiên bản **Java Platform API specification** có element đó, không nhất thiết là ngày đầu code nguồn xuất hiện trong một implementation.

### Không cập nhật `@since` sau mỗi lần release

Nếu `TextClassifier` đã xuất hiện ở **thư viện 1.4**, sau đó sửa bug ở 1.5, tối ưu ở 1.6 và hiện đang phát hành 2.0, **`@since 1.4` vẫn đúng** nếu element và hợp đồng danh tính của nó vẫn được giữ. Không thay nó thành `@since 2.0` chỉ vì đã build trên JDK 25 hoặc CI đang tạo Javadoc mới.

**Cần xem xét cập nhật** khi giới thiệu **method overload, constructor, field, nested type hoặc hợp đồng API mới**. Theo đặc tả standard doclet, ngay cả trường hợp **đổi return type sang covariant return type** có thể được xem như bổ sung method mới với chữ ký/khả năng gọi mới, nên cần rà `@since` theo tương thích thực tế.

## 3. Đặt `@since` ở đâu: top-level và member?

Oracle khuyến nghị mỗi **top-level module, package, class hoặc interface** có `@since` phù hợp; các **member** ghi riêng khi release giới thiệu member **khác** với enclosing type.

```java
/// API xử lý văn bản (ví dụ thư viện hư cấu).
///
/// @since 1.0
public final class TextTools {
    private TextTools() {}

    /// Bỏ khoảng trắng hai đầu chuỗi.
    ///
    /// @param text văn bản nguồn, không được null
    /// @return văn bản đã chuẩn hóa
    public static String normalize(String text) {
        return java.util.Objects.requireNonNull(text).strip();
    }

    /// Chuyển chuỗi sang chữ hoa theo locale đã chọn.
    ///
    /// @param text văn bản nguồn
    /// @param locale locale áp dụng
    /// @return văn bản chữ hoa
    /// @since 1.2
    public static String upper(String text, java.util.Locale locale) {
        return normalize(text).toUpperCase(
                java.util.Objects.requireNonNull(locale));
    }
}
```

**Cách đọc:**

- `TextTools` có từ **1.0**, nên class ghi `@since 1.0`.
- `normalize(String)` có mặt ngay từ 1.0; trong tình huống này có thể **không cần lặp `@since 1.0`** trên method.
- `upper(String, Locale)` thêm ở **1.2**, nên phải ghi **`@since 1.2`** ở chính method ấy. Nếu chỉ ghi ở class, người dùng có thể tưởng `upper` đã có từ 1.0.

`@since` còn được hỗ trợ trên **package và module documentation comments**, cũng như constructors, fields, enum constants và nested types. Tránh tự gắn tag này vào một **local variable** và mong `javadoc` tạo mục Since: local variables không phải các API elements mà standard doclet tài liệu hóa theo cách ấy.

### `@since` có cần lặp ở tất cả member?

**Không cần lặp máy móc**, nhưng đừng để việc bỏ tag tạo ra **thông tin sai về thời điểm member ra mắt**. Đặc tả khuyên **member có release khác enclosing type** thì phải có tag riêng. Standard doclet có một số cơ chế tìm tag từ enclosing type dành cho **member class/interface**, nhưng không nên dựa vào đó để diễn giải mọi overload/method mới.

**Với library API có nhiều phiên bản**, một quy ước đơn giản là:

1. Type/package/module ghi `@since` ở thời điểm xuất hiện lần đầu.
2. Bất kỳ member mới sau release ra mắt type đều ghi `@since` riêng.
3. Khi rename hoặc thay đổi chữ ký phá tương thích, xác định **API element mới** và đánh dấu đúng release.
4. Mỗi phiên bản trước khi phát hành đều so `@since` với changelog và API diff.

## 4. `@since` không phải `@version` hay phiên bản JDK tối thiểu

**`@version`** là block tag tài liệu hóa **phiên bản hiện tại của phần mềm/mã nguồn**; standard doclet chỉ đưa mục **Version** vào tài liệu khi truyền tùy chọn **`-version`**. Ngược lại **`@since`** ghi **thời điểm API xuất hiện lần đầu**.

```java
/// Một công cụ được công bố lần đầu ở bản 1.0.
///
/// @since 1.0
/// @version 1.8
public final class LibraryInfo {
    private LibraryInfo() {}
}
```

Trong ví dụ hư cấu trên, version hiện tại của thư viện có thể là **1.8**, nhưng class được công bố từ **1.0**. Khi chạy:

```bash
# -version là tùy chọn doclet để HIỂN THỊ tag @version.
javadoc -version -d docs/api LibraryInfo.java

# --version là yêu cầu in phiên bản công cụ javadoc.
javadoc --version
```

**`-version` khác `--version`.** Hai cờ thường bị nhầm khi tạo script CI.

**Một JAR dùng Java 25 không có nghĩa toàn bộ `@since` phải ghi 25.** Compatibility với JDK tối thiểu đến từ `--release` của compiler, dependency/API requirements, JVM support policy và kiểm thử trên runtime đích — không phải từ Javadoc tag `@since`.

## 5. Trạng thái API: mô hình cần phân biệt

| Trạng thái | Ý nghĩa | Dấu hiệu đáng tin trong Java |
| --- | --- | --- |
| **Stable / final** | Tính năng đã chính thức hóa theo release tương ứng | JEP final, release notes và Javadoc không còn nhãn preview |
| **Preview** | API hoặc cú pháp còn thử nghiệm trong một JDK, có thể thay đổi | Javadoc **Preview API**, JEP preview; thường cần `--enable-preview` |
| **Incubator** | API/module được đưa ra để thử nghiệm, chưa final | `jdk.incubator.*`, banner **Incubating Feature**, JEP incubator |
| **Deprecated** | Không còn khuyến nghị dùng; API có thể vẫn chạy | `@Deprecated`, `@deprecated` và **Deprecated API** page |
| **Deprecated for removal** | Có **ý định loại bỏ** trong tương lai | `@Deprecated(forRemoval = true)`, thông báo “for removal” |
| **Removed** | API không còn trong bản JDK/thư viện đó | API diff, migration guide, release notes, kiểm tra source/build |
| **Internal/unsupported** | Không thuộc public supported contract | Module exports, namespace nội bộ, tài liệu vendor/support policy |

**Không có phép suy diễn “`@since 23` = final”.** Một API ở JDK 23 có thể đang **preview** dù trang tài liệu hiển thị “Since: 22”; một module có thể tồn tại qua nhiều JDK mà vẫn **incubating**. Ngược lại, **đã final** không đồng nghĩa không thể bị deprecated trong một bản tương lai.

### Status theo từng phiên bản, không theo ký ức lịch sử

| Tính năng tiêu biểu | Java 23 | Java 24 | Java 25 | Java 27 |
| --- | --- | --- | --- | --- |
| **Javadoc Markdown `///`** — JEP 467 | **Final** | Final | Final | Final |
| **Stream Gatherers** — JEP 473 / 485 | **Preview** | **Final** | Final | Final |
| **Class-File API** — JEP 466 / 484 | **Preview** | **Final** | Final | Final |
| **Module imports** — JEP 476 / 494 / 511 | **Preview** | Preview | **Final** | Final |
| **Scoped Values** — JEP 481 / 487 / 506 | **Preview** | Preview | **Final** | Final |
| **Vector API** — JEP 469 và các vòng sau | **Incubator** | Incubator | Incubator | **Incubator** |
| **Primitive patterns** — JEP 455 và các vòng sau | **Preview** | Preview | Preview | **Preview** |

**Ghi chú:** Bảng phản ánh trạng thái **theo JEP chính thức tại mỗi JDK**. Với các API còn preview/incubator ở Java 27, hãy đối chiếu **Javadoc/flags cụ thể của chính JDK 27**; không giả định source hay ABI giống JDK 23. Với mã mới cần ổn định, ưu tiên tính năng đã final trong JDK được hỗ trợ.

## 6. Bài học từ JDK thật: `Gatherers` “Since 22” khi preview, “Since 24” khi final

Đây là một ví dụ thực tế rất dễ gây nhầm nếu đọc **`@since`** mà không xem **trạng thái API**.

**Trên JDK 23**, Oracle Javadoc của **`java.util.stream.Gatherers`** có:

```text
Class Gatherers
Gatherers is a preview API of the Java platform.
Programs can only use Gatherers when preview features are enabled.
Since: 22
```

**Trên JDK 24**, sau **JEP 485 (Stream Gatherers — Final)**, cùng tên lớp có:

```text
Class Gatherers
Since: 24
```

Đây là **tóm tắt các trường chính của trang Javadoc**, không phải output lệnh được chạy trong bài. Dù Gatherers **đã xuất hiện trong preview từ JDK 22**, `@since` của bản **API final** trong JDK 24 là **24**. Sự khác biệt làm rõ:

1. **Preview API không phải cam kết API final**; một JDK mới có thể thay đổi chữ ký, tên hoặc rút API.
2. Khi API được chuẩn hóa, trang tài liệu của **release chính thức** có thể ghi **Since** theo phiên bản lần đầu tham gia **hợp đồng Java Platform API final**.
3. **Không suy ngược** rằng vì có “Since 22” trên trang preview nên dùng Gatherers không cần `--enable-preview` ở Java 22/23.
4. **Không dùng “Since 24” để phủ nhận lịch sử preview**; đó là hai mốc có ý nghĩa khác nhau.

| Nguồn kiểm chứng | Nội dung | Cách đọc |
| --- | --- | --- |
| [JDK 23 `Gatherers`](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/util/stream/Gatherers.html) | **Preview API**, Since **22** | Tính năng thử nghiệm và phải bật preview |
| [JDK 24 `Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) | Không còn nhãn preview; Since **24** | API **final** từ Java 24 |
| [JDK 25 `Gatherers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html) | Since **24** | Thời điểm final không đổi khi nâng JDK |
| [JEP 473](https://openjdk.org/jeps/473) và [JEP 485](https://openjdk.org/jeps/485) | Second Preview → Final | Chỉ nguồn trạng thái theo từng release |

### Tình huống khi người đọc lấy nhầm trang Javadoc

Một developer mở tab JDK 23, thấy `Gatherers` ghi **Since 22** rồi đưa vào tài liệu sản phẩm rằng “Gatherers đã ổn định từ Java 22”. Kết luận đó **sai**: **preview có mặt từ Java 22**, còn **final từ Java 24**.

**Quy trình sửa:** ghi rõ “`Gatherers`: preview trong Java 22–23; final từ Java 24”, trích JEP và Javadoc của đúng phiên bản đích, rồi bỏ `--enable-preview` khi code đã chỉ dùng API Gatherers final trên Java 24+.

## 7. `@Deprecated` và `@deprecated` không phải `@since`

Trong Java, có **hai cơ chế khác nhau** dùng từ “deprecated”:

1. **Annotation `@Deprecated`**, có tác dụng ở **mức compiler, reflection và Javadoc**; từ Java 9 có các phần tử **`since`** và **`forRemoval`**.
2. **Javadoc block tag `@deprecated`**, chứa **văn bản** nêu **lý do, thời điểm và phương án thay thế**.

Với API mới, **nên dùng cả hai**. Đặc biệt theo **Javadoc Specification JDK 25**, với **Markdown documentation comment `///`**, annotation **`@Deprecated` bắt buộc phải có để đánh dấu element là deprecated**; tag `@deprecated` chỉ cung cấp giải thích và **bị bỏ qua nếu không có annotation**. Khác với một số hành vi lịch sử của comment truyền thống `/** ... */`, không nên trông chờ tag văn bản đơn lẻ kích hoạt trạng thái deprecated.

### Ba mốc riêng biệt

| Metadata | Ví dụ trong thư viện giả định | Ý nghĩa |
| --- | --- | --- |
| **`@since 1.0`** | Method `legacyNormalize` có từ 1.0 | **Lúc API xuất hiện** |
| **`@Deprecated(since = "1.3")`** | Bắt đầu deprecated tại 1.3 | **Lúc API không còn được khuyến nghị** |
| **`forRemoval = false`** | Chưa có ý định loại bỏ cụ thể | **Không hứa sẽ giữ API mãi mãi** |
| **`forRemoval = true`** | Có ý định loại bỏ trong tương lai | **Không tự xác định release sẽ xóa** |
| **`@deprecated ...`** | “Từ 1.3, dùng normalize(...)” | **Hướng migration**, không thay annotation |

Một method có thể có **`@since 1.0`, `@Deprecated(since="1.3", forRemoval=false)`** và vẫn tồn tại ở release 1.8. **Không đổi `@since` thành 1.3** khi deprecated: 1.3 là thời điểm *trạng thái thay đổi*, không phải thời điểm method được tạo.

### Ví dụ đúng trong Markdown Javadoc

```java
/// Chuẩn hóa văn bản bằng API cũ.
///
/// @param text dữ liệu nguồn, không được là `null`
/// @return chuỗi đã xử lý
/// @since 1.0
/// @deprecated Từ 1.3, dùng {@link #normalize(String)}.
///   Cách gọi mới có cùng hợp đồng kết quả và được duy trì.
@Deprecated(since = "1.3", forRemoval = false)
public static String legacyNormalize(String text) {
    return normalize(text);
}
```

**`@Deprecated(since="1.3")` không thay thế `@since 1.0`.** Cả hai mốc đều có ý nghĩa. Với `forRemoval=false`, không viết “sẽ xóa ở 1.4” nếu đội phát triển chưa có release policy cụ thể.

### `forRemoval=true` không đồng nghĩa API đã bị xóa

```java
/// API này dự kiến bị loại bỏ trong bản tương lai.
///
/// @since 1.1
/// @deprecated Từ 2.0, dùng {@link #normalize(String)}.
///   Hãy migrate trước khi API bị loại bỏ theo release notes.
@Deprecated(since = "2.0", forRemoval = true)
public static String legacyNormalizeForRemoval(String text) {
    return normalize(text);
}
```

Đây là **fragment minh họa** một trạng thái có thể có trong thư viện hư cấu, **không có trong file thực hành đầy đủ bên dưới**. Bản thân **`forRemoval=true` không mã hóa ngày/phiên bản cụ thể sẽ xóa**, vì vậy phải dùng **release notes và migration guide** để thông báo lịch trình. Khi API **thực sự removed**, nó sẽ không còn trong bản phân phối đó; phải duy trì tài liệu lịch sử/changelog để người dùng di chuyển.

### Không sử dụng `@Deprecated` cho preview hoặc incubator chỉ để hiển thị cảnh báo

**Preview** và **incubating** không đồng nghĩa **deprecated**. Nếu API đang preview, **đừng tự ghi `@Deprecated`** với mong muốn tạo nhãn “preview”; cách này phát tín hiệu **sai** tới compiler và người sử dụng. Với API JDK, nhãn preview/incubator được **JDK/Javadoc xây dựng theo cơ chế riêng**, không phải annotation của bạn có thể tự áp vào thư viện để sao chép trạng thái Java SE.

## 8. Viết thông điệp migration thay vì thông báo mơ hồ

**Văn bản deprecated hữu ích** nên giải thích:

- **Từ bản nào** API không còn được khuyến nghị.
- **Lý do** (API dễ dùng sai, hiệu năng thấp, thiếu bảo mật hoặc được thay bằng API có hợp đồng tốt hơn).
- **Thay thế nào**, tốt nhất bằng **`{@link}`** tới method/type hợp lệ.
- **Khác biệt hành vi** giữa cũ và mới: xử lý `null`, Unicode, timezone, exceptions, concurrency, thread safety, behavior của kết quả.
- **Có hoặc không có kế hoạch loại bỏ**, mức độ khẩn cấp, tài liệu migration/changelog.

**Ví dụ quá mơ hồ:**

```java
/// @deprecated Không còn dùng được.
```

**Ví dụ đáng hành động hơn:**

```java
/// @deprecated Từ 1.3, dùng {@link #normalize(String)}.
///   Tham số `text` vẫn phải khác `null`. Phương thức mới
///   bảo toàn cùng kết quả đầu ra, vì vậy có thể thay lời gọi
///   mà không đổi cách xử lý khoảng trắng.
```

**Không khẳng định các API thực tế có ngữ nghĩa tương đương nếu chưa kiểm thử.** Ví dụ `String.trim()` và `String.strip()` không có hợp đồng hoàn toàn giống nhau với mọi ký tự Unicode; lời khuyên “thay trim bằng strip” phải giải thích khác biệt và thử dữ liệu thật. Trong bài, ví dụ `legacyNormalize` được cài đặt **gọi thẳng** `normalize` nên bảo đảm kết quả đồng nhất một cách có chủ đích.

## 9. `@since` + `@deprecated` trong Markdown `///`

**JEP 467** bổ sung Markdown comments chính thức trong Java 23. Các block tags vẫn dùng tên cũ, nhưng phần mô tả có thể dùng **Markdown**:

```java
/// Chuẩn hóa văn bản theo quy tắc thư viện.
///
/// - Chuỗi đầu vào không được `null`.
/// - Xử lý Unicode whitespace bằng [String#strip()].
///
/// @param input chuỗi cần chuẩn hóa
/// @return chuỗi sau khi bỏ whitespace ở hai đầu
/// @since 1.0
public static String normalize(String input) {
    return java.util.Objects.requireNonNull(input).strip();
}
```

**`@since` phải là block tag** (ở đầu dòng nội dung sau `///`), **không đặt bên trong code fence** rồi mong doclet hiểu là metadata. Trong phần **fenced block** các chuỗi `@since`, `@Deprecated` hay `{@link}` **chỉ là văn bản ví dụ**, không phát sinh tag thật.

### Tránh lẫn Javadoc `@deprecated` với Java annotation `@Deprecated`

```java
/// API cũ từ phiên bản thư viện 1.0.
///
/// @since 1.0
/// @deprecated Từ 1.3, chuyển sang API mới.
@Deprecated(since = "1.3", forRemoval = false)
public static String obsoleteExample(String text) {
    return text;
}
```

Hai dòng có chữ “deprecated” **khác nhau về chức năng**:

- **`/// @deprecated`** nằm **trong documentation comment**, diễn tả hướng migration.
- **`@Deprecated`** nằm **ngoài comment**, giữa comment và method declaration, truyền trạng thái tới compiler/Javadoc.

Trong một Markdown comment, **chỉ có `@deprecated` mà không có annotation** là **không đủ** để đánh dấu API là deprecated theo standard doclet hiện hành. Khi review, hãy nhìn **cả source annotation và HTML output**.

## 10. Chương trình Java hoàn chỉnh: một thư viện qua ba phiên bản

Giả sử có **thư viện hư cấu** tên `Example Text Library` với lịch sử:

| Release thư viện | Thay đổi trong API công khai |
| --- | --- |
| **1.0** | Giới thiệu class `VersionedText`, method `normalize` và `legacyNormalize` |
| **1.2** | Bổ sung method `upperNormalized` hỗ trợ `Locale` |
| **1.3** | Đánh dấu `legacyNormalize` **deprecated**, nhưng **chưa** có kế hoạch loại bỏ; thêm method `main` phục vụ demo |

**Đây là các phiên bản thư viện giả định để minh họa**, không phải những bản phát hành thực tế của Java SE. Source dùng những API Java chuẩn còn được hỗ trợ trên **JDK 23, 24, 25 và 27**.

Tạo file **`src/main/java/demo/docs/VersionedText.java`**:

```java
package demo.docs;

import java.util.Locale;
import java.util.Objects;

/// Các tiện ích xử lý văn bản của **Example Text Library**.
///
/// - API được giới thiệu từ phiên bản thư viện **1.0**.
/// - Từng member có thể có `@since` khác khi ra mắt sau.
/// - Xem [String#strip()] để biết cách xử lý whitespace.
///
/// @since 1.0
/// @version 1.3
public final class VersionedText {
    private VersionedText() {}

    /// Bỏ khoảng trắng Unicode ở đầu và cuối chuỗi.
    ///
    /// @param text chuỗi nguồn, không được là `null`
    /// @return chuỗi sau khi bỏ whitespace hai đầu
    /// @throws NullPointerException nếu `text` là `null`
    /// @since 1.0
    public static String normalize(String text) {
        return Objects.requireNonNull(text, "text").strip();
    }

    /// Chuẩn hóa rồi chuyển văn bản thành chữ hoa.
    ///
    /// - Gọi `normalize(text)` trước.
    /// - Sử dụng locale tường minh, không dựa default locale.
    ///
    /// @param text dữ liệu nguồn, không được là `null`
    /// @param locale quy tắc ngôn ngữ, không được là `null`
    /// @return văn bản đã chuẩn hóa ở dạng chữ hoa
    /// @throws NullPointerException nếu tham số là `null`
    /// @since 1.2
    public static String upperNormalized(
            String text, Locale locale) {
        Objects.requireNonNull(locale, "locale");
        return normalize(text).toUpperCase(locale);
    }

    /// Chuẩn hóa văn bản qua tên API đời cũ.
    ///
    /// @param text chuỗi nguồn, không được là `null`
    /// @return cùng kết quả như {@link #normalize(String)}
    /// @throws NullPointerException nếu `text` là `null`
    /// @since 1.0
    /// @deprecated Từ **1.3**, dùng {@link #normalize(String)}.
    ///   Method mới có cùng hợp đồng kết quả vì
    ///   phương thức cũ ủy quyền trực tiếp cho nó.
    @Deprecated(since = "1.3", forRemoval = false)
    public static String legacyNormalize(String text) {
        return normalize(text);
    }

    /// Chạy ví dụ để quan sát hợp đồng của các method.
    ///
    /// @param args tham số dòng lệnh, không dùng trong ví dụ
    /// @since 1.3
    public static void main(String[] args) {
        System.out.println(normalize("  café  "));
        System.out.println(upperNormalized(
                "  java  ", Locale.ROOT));
    }
}
```

### Phân tích vì sao metadata nhất quán

- `VersionedText`: `@since 1.0` cho biết class có từ release **1.0**, `@version 1.3` cho biết phiên bản **hiện tại của tài liệu** (hiển thị khi bật `javadoc -version`).
- `normalize(String)`: `@since 1.0` vì đã có từ phiên bản đầu tiên.
- `upperNormalized(String, Locale)`: `@since 1.2` vì thêm sau class, **không ghi 1.0** chỉ do class có từ 1.0.
- `legacyNormalize(String)`: **`@since 1.0` nhưng `@Deprecated(since = "1.3")`**; hai mốc không mâu thuẫn.
- `forRemoval = false`: báo tình trạng hiện nay là deprecated, **chưa có chủ đích loại bỏ cụ thể**.
- `@deprecated`: giải thích **dùng `normalize` thay cho method cũ** và cam kết cả hai cho kết quả giống nhau.
- `main(String[])`: method ra mắt tại release **1.3**, nên `@since 1.3`.

### Biên dịch và chạy trên JDK 23

**Bash/Linux/macOS** (chạy từ thư mục chứa `src`):

```bash
java -version
javac -version

# Tạo thư mục build nếu chưa có.
mkdir -p out

javac --release 23 \
    -d out src/main/java/demo/docs/VersionedText.java

java -cp out demo.docs.VersionedText
```

**PowerShell/Windows**:

```powershell
java -version
javac -version
New-Item -ItemType Directory -Force out | Out-Null
javac --release 23 -d out src/main/java/demo/docs/VersionedText.java
java -cp out demo.docs.VersionedText
```

**Đầu ra kỳ vọng** theo `String.strip()` và `Locale.ROOT`:

```text
café
JAVA
```

Không cần `--enable-preview` vì **Markdown Javadoc là tính năng chính thức**, `@Deprecated` và `@since` cũng là API/cú pháp ổn định. Ở JDK 25/27, có thể dùng JDK đang cài để biên dịch cùng source với `--release 23` nếu target đó được compiler hỗ trợ. **`--release` điều khiển API/language/class-file target**, không tự xác nhận bản phát hành **thư viện 1.0/1.2/1.3**.

### Sinh HTML có Since, New API và Deprecated API

```bash
javadoc -encoding UTF-8 \
    -d docs/api \
    -Xdoclint:all -Werror \
    -version \
    --since 1.0,1.2,1.3 \
    src/main/java/demo/docs/VersionedText.java
```

Với PowerShell, hãy chạy một dòng:

```powershell
javadoc -encoding UTF-8 -d docs/api -Xdoclint:all -Werror -version --since 1.0,1.2,1.3 src/main/java/demo/docs/VersionedText.java
```

**Kiểm tra HTML đầu ra tại** `docs/api/demo/docs/VersionedText.html` và các trang tổng hợp:

| Mục | Điều cần nhìn thấy |
| --- | --- |
| **Class `VersionedText`** | **Since: 1.0**, **Version: 1.3** (do `-version`) |
| **Method `upperNormalized`** | **Since: 1.2**, mục Parameters/Returns/Throws |
| **Method `legacyNormalize`** | **Since: 1.0**, đánh dấu **Deprecated** và có link tới `normalize` |
| **New API page** | Các API bắt đầu ở `1.0`, `1.2` hoặc `1.3` theo `@since` |
| **Deprecated API page** | `legacyNormalize` với trạng thái deprecated từ **1.3** theo annotation |

**Quan trọng:** `--since 1.0,1.2,1.3` chỉ tạo trang tổng hợp dựa vào **các chuỗi version tương ứng trong tài liệu và annotation**. Với dự án thật, dùng danh sách phiên bản do sản phẩm phát hành, không copy các số giả định này.

### Phân biệt những cờ dễ gây nhầm

| Lệnh/tùy chọn | Tác dụng |
| --- | --- |
| `javadoc --version` | In **phiên bản công cụ Javadoc**, không sinh API HTML |
| `javadoc -version` | Sinh mục **Version** từ `@version` |
| `javadoc --since 1.0,1.2,1.3` | Sinh **New API/Deprecated API information** theo danh sách release |
| `javadoc --since-label "New API 1.x"` | Đặt nhãn cho mục New API page |
| `javadoc -nosince` | Ẩn mục **Since** từ các `@since` trong trang chi tiết |
| `javadoc -Xdoclint:all -Werror` | Kiểm tra tài liệu nghiêm ngặt và coi warning là lỗi |
| `javac --release 23` | Chọn **Java language/API/class-file target 23**, không thay `@since` |

**`-nosince` là tùy chọn hiển thị, không xóa `@since` khỏi source.** Đừng dùng nó như cách “sửa” một tag Since bị ghi sai.

## 11. `javadoc --since` phụ thuộc chuỗi release chính xác

Theo hướng dẫn Oracle, `--since` **so khớp case-sensitive string**, không phải trình phân tích SemVer. Chuỗi `1.2`, `v1.2`, `1.2.0` là **ba giá trị khác nhau** khi tạo New API page.

```text
Tag trong source       Lệnh --since             Kết quả kỳ vọng
-----------------------------------------------------------------------
@since 1.2             --since 1.2              khớp
@since 1.2             --since v1.2             không khớp
@since v1.2            --since v1.2             khớp
@since 1.2.0           --since 1.2              không khớp
```

**Khuyến nghị:** Tạo **một quy ước phiên bản** cho tài liệu công khai. Dùng một chuỗi đơn giản như `1.2`, `25` hoặc `2026.11`, nhất quán với release notes. Tránh giá trị `@since 1.2 and later`, `@since 1.2 (experimental)` hoặc `@since 1.2,1.3` nếu muốn `javadoc --since` xây trang New API chính xác.

Đặc tả vẫn **cho phép nhiều `@since`** trên một element (ví dụ khi nó thuộc hơn một API), nhưng **tag đầu tiên** cần là **chuỗi đơn giản** để New API summaries hoạt động đúng. Không dùng nhiều `@since` thay cho timeline trạng thái; timeline thuộc changelog và thông báo API lifecycle.

### Trường hợp không thể biểu diễn bằng `@since`

- API đổi từ **preview sang final**: cần **tài liệu trạng thái riêng theo JDK**, như ví dụ Gatherers.
- API được đổi behavior mà vẫn cùng tên: cần **release notes / migration guide** và test compatibility.
- API đã deprecated: cần **`@Deprecated(since)`** + `@deprecated`.
- API bị xóa khỏi bản mới: **không còn class/method để gắn tag**, cần changelog/migration documentation.
- API không ổn định do module incubator: dùng JEP và module status; **không ghi `@since` như bảo đảm ổn định**.

## 12. Xác minh trạng thái API từ nguồn đáng tin

**Một chuỗi `@since` là metadata của chính element**, không phải mô hình tất cả thay đổi của Java. Khi kiểm tra một API thực, nên đi theo thứ tự:

1. **Xác định chính xác JDK release/vendor/build** đang dùng hoặc định dùng.
2. Mở **Javadoc của đúng release** và kiểm tra nhãn **Since**, **Preview API**, **Deprecated** hoặc **Incubating Feature**.
3. Đối chiếu **JEP** nếu đây là cải tiến ngôn ngữ/VM/thư viện của OpenJDK.
4. Xem **release notes và migration guide** để biết khi nào API final, deprecated, được sửa, có cờ mới hoặc bị remove.
5. Với công cụ/thư viện không thuộc Java SE, đọc **tài liệu chính thức của nhà cung cấp** và xác định version namespace riêng.
6. Cuối cùng mới viết **hướng dẫn dùng API** trong khóa học, README, Javadoc hoặc thông báo nâng cấp.

### API Java Platform và API từ package incubator

`java.util.stream.Gatherers` là class thuộc **`java.base`**; từ Java 24 đã final. Ngược lại, **Vector API** trong **`jdk.incubator.vector`** vẫn có nhãn **Incubating Feature** trong API docs Java 25 và tiếp tục incubating tại Java 27 (JEP 537).

**Đừng coi API nào được đóng gói trong JDK cũng là Java SE final.** Namespace `jdk.incubator.vector` và module status cho biết API đang thử nghiệm; compiler có thể cần `--add-modules jdk.incubator.vector` với ứng dụng classpath. Một phương thức Java SE đã deprecated không thể được “cứu” chỉ bằng cách bỏ cảnh báo của compiler.

### API JDK-specific, restricted và unsupported không đồng nghĩa deprecated

Một API có thể **không bị deprecated** nhưng vẫn có những điều kiện sử dụng quan trọng:

- **JDK-specific**: API có trong một số JDK implementations/distributions, không nhất thiết thuộc chuẩn Java SE.
- **Preview**: yêu cầu JDK phù hợp và có thể cần `--enable-preview` ở biên dịch/chạy.
- **Incubating**: module/API chưa final; cần xác minh `--add-modules`, mô-đun và thay đổi theo phiên bản.
- **Restricted**: một số Java runtime APIs có quyền truy cập đặc biệt hoặc có thể sinh warning khi dùng, chẳng hạn native/FFM operations theo phiên bản JDK; **không đồng nghĩa** deprecated.
- **Internal/unsupported**: package `jdk.internal.*` hoặc cơ chế không thuộc public contract, có thể biến mất/đổi mà không theo chính sách tương thích API chính thức.

**Một bài học chất lượng phải phân loại đúng trạng thái theo release**, không nén mọi trạng thái thành “deprecated/experimental”. Khi bài học đề cập cải tiến từ Java 23 đã final ở JDK hiện đại, hãy **dạy cách dùng bản final** thay vì duy trì preview code cũ như khuyến nghị production.

## 13. Phân tích API diff khi thư viện thay đổi

Nếu đội phát triển duy trì một SDK công khai, thời điểm thêm API phải có **bằng chứng phát hành**, không chỉ trí nhớ người viết:

| Dấu hiệu | Có thể xác nhận | Chưa thể kết luận |
| --- | --- | --- |
| Git release tag + source diff | Member đầu tiên được đưa vào source release nào | API đã public và được hỗ trợ nếu chỉ nằm trong code nội bộ |
| Public artifact JAR ở Maven repository nội bộ | Có class/method được xuất bản trong release nào | Hợp đồng đã stable nếu tài liệu nói preview |
| API compatibility report (Revapi, japicmp...) | Những thành phần public/protected thêm/bớt/đổi | Ý nghĩa nghiệp vụ của mọi thay đổi |
| `javap` hoặc JAR inspection | Chữ ký bytecode có trong artifact | Ngày ra mắt hoặc trạng thái final/deprecated |
| Javadoc HTML | `@since`, `@Deprecated`, links, danh sách New/Deprecated | Runtime behavior đúng như mô tả |
| Changelog/migration guide | Lý do, kế hoạch thay thế/bỏ API | Mọi JDK/vendor đều có cùng runtime behavior |

**Quy trình trước khi thêm `@since` mới:** xác minh member là public API thực sự; tìm release đầu tiên đã công bố nó, kiểm tra deprecation và replacement; ghi tag và review cùng mã/test. Không chỉ tìm dòng đầu tiên trong Git history: code có thể đã tồn tại **nội bộ nhiều năm** trước khi được công bố thành API.

### Những thay đổi được xem là API mới

- Thêm method `parse(String, Locale)` vào class vốn đã có `parse(String)`: overload mới cần **`@since` của release bổ sung**.
- Thêm một constructor public hoặc enum constant public: ghi release của member đó.
- Thêm default method vào interface: cần ghi release mới để client biết nó chưa có ở các artifact cũ.
- Đổi kiểu trả về theo **covariant return**: tài liệu Oracle lưu ý phải **xem như thêm method có khả năng gọi/chữ ký mới**, cần cân nhắc `@since` mới.
- Chuyển một API từ experimental/preview sang public final: xác minh **chính sách tính mốc Since của nền tảng** và Javadoc chính thức, không copy `@since` của trang preview cũ.

**Không ghi `@since` mới chỉ vì** thay nội dung mô tả, tối ưu implementation, sửa bug hoặc dùng JDK compiler mới hơn nhưng **public API contract không đổi**.

## 14. Tự động hóa kiểm tra Javadoc và phát hiện lỗi

### 14.1. Kiểm tra tài liệu bằng DocLint

```bash
# Sinh tài liệu và bật kiểm tra cú pháp, references, missing tags,
# HTML/accessibility theo khả năng của standard doclet:
javadoc -encoding UTF-8 \
    -Xdoclint:all -Werror \
    -d docs/api \
    --since 1.0,1.2,1.3 \
    src/main/java/demo/docs/VersionedText.java
```

**DocLint không phải trình xác minh lịch sử release.** Nó phát hiện lỗi Javadoc **cú pháp hoặc tham chiếu**, nhưng không biết `upperNormalized` thật sự được công bố ở **1.2** hay **1.1**. Để kiểm tra sự thật đó, cần **API baseline/diff và release metadata** ngoài source hiện tại.

### 14.2. Những kiểm tra nên có trong CI

| Kiểm tra | Input | Kết quả cần đạt |
| --- | --- | --- |
| **Source build** | JDK target, `javac --release`, dependency versions | Java source/API biên dịch được |
| **Javadoc lint** | Comment, imports, references | `javadoc -Xdoclint:all -Werror` không lỗi |
| **API diff** | Public API ở release trước và ứng viên mới | Phát hiện thêm/xóa/đổi chữ ký |
| **Since audit** | API mới và release manifest | `@since` khớp release đầu tiên xuất bản element |
| **Deprecation audit** | `@Deprecated(since,forRemoval)` + `@deprecated` | Mốc deprecated, replacement và status nhất quán |
| **HTML audit** | `new-list.html` / `deprecated-list.html` / class pages | New API, Since, Deprecated, hyperlink chính xác |
| **Migration tests** | Test client sử dụng API cũ/mới | Behavior và compatibility theo chính sách |
| **Supported-JDK matrix** | Runtime và vendor đã cam kết | Không có lỗi classfile/API trên các JDK tối thiểu |

**Đừng coi “javadoc command thành công” là bằng chứng `@since` đúng về lịch sử.** Những metadata như `@since` hay `@Deprecated(since)` là lời khẳng định của tác giả; cần có quy trình review và baseline đáng tin để kiểm chứng.

### 14.3. Kiểm tra cảnh báo khi client dùng API deprecated

Một application client có thể biên dịch với:

```bash
javac -Xlint:deprecation -Xlint:removal \
    -cp out -d out-client ClientApp.java
```

`ClientApp.java` là **tên file minh họa**, cần có mã nguồn client thực khi chạy. Những cảnh báo này giúp tìm chỗ gọi API **deprecated**/**for removal**. Nhưng:

- Compile warning **không tự giải thích replacement**; cần đọc `@deprecated` và migration guide.
- **Không tự đánh dấu tất cả cảnh báo deprecated là lỗi bắt buộc** nếu dự án cần thời gian chuyển đổi; hãy theo dõi và lập kế hoạch theo chính sách hỗ trợ.
- `jdeprscan` có thể hỗ trợ rà **API JDK đã deprecated** trong bytecode, nhưng **không thay thế** kiểm tra các annotation riêng của mọi third-party library và test runtime.

### 14.4. Xây trang New API trong pipeline phát hành

Khi phát hành bản thư viện **1.4**, hãy:

1. Đối chiếu diff từ **1.3 → 1.4**, tìm class/method/field/constructor mới.
2. Ghi **`@since 1.4`** trên các public API elements đó.
3. Cập nhật `@Deprecated(since="1.4")` với APIs vừa bị deprecated, và nội dung `@deprecated`.
4. Sinh docs với `--since 1.2,1.3,1.4` hoặc danh sách releases cần trình bày.
5. Kiểm tra **New API page** có API mới 1.4, **Deprecated API page** có API mới deprecated trong 1.4.
6. Review content của `@version` nếu dự án sử dụng; đây là **version hiện tại**, không phải `@since`.
7. Publish artifact và docs từ cùng commit/release tag, có release notes và migration guide.

## 15. Những lỗi thường gặp và hướng sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cập nhật mọi `@since` thành phiên bản build hiện tại | Người dùng tưởng API cũ vừa xuất hiện | Giữ **release đầu tiên công bố** element |
| Ghi `@since 23` cho thư viện 1.0 chỉ vì dùng JDK 23 | Trộn **library release** và **Java release** | Dùng namespace version của API được công bố |
| Thêm method mới ở thư viện 1.5 nhưng không ghi Since | Không xác định được bản nào hỗ trợ method | Ghi `@since 1.5` trên member đó |
| Dùng `@since` để biểu diễn deprecated | Người đọc nhầm introduction với deprecation | `@Deprecated(since=...)` + `@deprecated` |
| Bỏ annotation `@Deprecated`, chỉ viết `/// @deprecated` | Markdown doclet hiện đại có thể bỏ qua tag deprecation | Gắn annotation **và** viết Javadoc tag |
| Viết `@Deprecated(since="1.0")` dù deprecated từ 1.3 | Lịch sử deprecation sai | Dùng `since="1.3"`, giữ `@since 1.0` |
| Thấy `forRemoval=true`, ghi chắc chắn xóa ở 2.1 | Annotation không chỉ định bản sẽ xóa | Dẫn release notes/migration schedule đã công bố |
| Thấy `forRemoval=false`, hứa API không bao giờ bị xóa | Không có ý định xóa hiện tại khác với bảo đảm vĩnh viễn | Trình bày chính xác support policy |
| Xem `Gatherers` Since 22 trên Java 23 và kết luận stable từ 22 | Không nhìn nhãn **Preview API** | Đọc đúng Javadoc/JEP, ghi final từ Java 24 |
| Dùng `--enable-preview` cho Gatherers Java 25 chỉ vì bài Java 23 | Carryover cấu hình preview đã hết cần thiết | Dùng API final của JDK 24+ |
| Xem Vector API có trong JDK 27 và gọi là final | Bỏ qua module **`jdk.incubator.vector`** | Ghi incubating và ràng buộc module/JDK |
| Ghi `@since 1.2.0` nhưng CI `--since 1.2` | New API page không match | Chuẩn hóa đúng chuỗi release |
| Lẫn `javadoc --version` với `-version` | Không thấy Version section hoặc không sinh docs | `--version` xem tool; `-version` render `@version` |
| Dùng `-nosince` để giấu Since sai | Người dùng thiếu dữ liệu compatibility | Sửa `@since` theo release history |
| `@deprecated` không có replacement link | Người dùng không biết đường migration | Thêm `{@link}` và hướng dẫn hành vi thay thế |
| Tắt `-Xdoclint` để che tag không hợp lệ | HTML/docs có link lỗi, thiếu metadata | Sửa lỗi source, chỉ giảm kiểm tra khi có lý do rõ |
| Ghi API “removed” nhưng vẫn mô tả như có thể gọi | Người dùng gặp compile errors trên JDK mới | Trỏ tới tài liệu lịch sử và migration guide |

## 16. Bài tập tự kiểm tra

### Bài 1 — Phân biệt ngày ra mắt và ngày deprecated

`parseLegacy(String)` ra mắt ở thư viện **1.0**, bị deprecated ở **1.5**. Nên ghi gì? **`@since 1.0`** trên Javadoc method, **`@Deprecated(since="1.5", forRemoval=false)`** nếu chưa có ý định xóa cụ thể, kèm **`@deprecated`** có hướng dẫn thay thế.

### Bài 2 — API mới trong class cũ

Class `Parser` có từ **1.0**, overload `parse(String, Locale)` thêm ở **1.4**. Overload mới cần **`@since 1.4`**, không kế thừa mốc giới thiệu class.

### Bài 3 — Preview khác final

JDK 23 Javadoc của `Gatherers` ghi **Since 22** kèm **Preview API**. API này đã final khi nào? **Java 24, JEP 485**. Trên JDK 24+, Javadoc của `Gatherers` hiển thị **Since 24**.

### Bài 4 — Thông điệp for removal

`@Deprecated(since="2.0", forRemoval=true)` có khẳng định API **sẽ bị xóa ở 2.1** không? **Không**. Nó cho biết có ý định xóa trong một bản tương lai; lịch cụ thể cần nguồn phát hành riêng.

### Bài 5 — Đọc cờ Javadoc

Vì sao `javadoc --since 1.2` không đưa element `@since 1.2.0` vào New API page? Vì **các chuỗi không khớp chính xác**.

### Bài 6 — Markdown deprecated tag

Chỉ ghi `/// @deprecated ...` mà không có annotation trên method có đủ để khai báo deprecated theo standard doclet hiện hành không? **Không**. Hãy gắn `@Deprecated` và mô tả `@deprecated`.

### Bài 7 — Trạng thái incubator

Một API nằm trong module `jdk.incubator.vector` ở Java 27 có nên được mô tả “đã final vì có `@since`” không? **Không**. Cần kiểm tra module banner, JEP và trạng thái incubator.

### Bài 8 — Lịch sử và source

Nếu class có trong repository từ commit năm 2022 nhưng chỉ được xuất bản như **public supported API** ở bản thư viện **1.4**, mốc `@since` nên căn cứ vào gì? **Release đầu tiên công bố như public API**, không chỉ ngày commit nội bộ.

### Checklist review trước khi publish

- [ ] `@since` ghi **release đầu tiên công bố** API element trong đúng namespace.
- [ ] Module/package/top-level types có `@since`; member thêm sau có tag riêng.
- [ ] Không thay `@since` do bugfix, implementation-only refactor hoặc đổi JDK compiler.
- [ ] `@version` (nếu có) phản ánh **phiên bản hiện tại**, không thay thế `@since`.
- [ ] Nếu deprecated, gắn **`@Deprecated(since,forRemoval)`** và viết **`@deprecated`** có replacement link.
- [ ] Không dùng deprecated annotation để biểu diễn preview/incubator.
- [ ] Đọc **Javadoc/JEP của release hiện tại** trước khi nói API final hay preview.
- [ ] `--since` trong CI và `@since` source dùng cùng quy ước chuỗi version.
- [ ] Sinh và kiểm tra **New API/Deprecated API** pages.
- [ ] Chạy DocLint cùng API compatibility/diff tests; không chỉ kiểm tra cú pháp tài liệu.
- [ ] Giữ migration guide cho API removed và logic khác biệt của replacement.
- [ ] Dùng JDK còn được hỗ trợ cho production mới, dù bài tái hiện JDK 23.

## 17. Tài liệu chính thức còn áp dụng

1. [Oracle Java 23 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): cú pháp `@since`, ngữ nghĩa Java Platform API specification, `@deprecated`, `@version` và vị trí Javadoc block tags.
2. [Oracle Java 25 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): hướng dẫn `@since` cho module/package/type/member, API thay đổi covariant return type, cách dùng `@deprecated` trong **Markdown `///`**, khuyến nghị first `@since` đơn giản.
3. [Oracle Java 25 — The `javadoc` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): `--since`, `--since-label`, `-version`, `-nosince`, `-Xdoclint` và `-Werror`.
4. [Oracle Java 23 — The `javadoc` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): các tùy chọn New API/Deprecated API cũng có ở JDK 23.
5. [Oracle — Java SE 25 `java.lang.Deprecated`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Deprecated.html): `since` là **thời điểm deprecated**, `forRemoval` là ý định xóa, và khuyến nghị viết Javadoc replacement.
6. [Oracle — Java 25 Core Libraries Developer Guide](https://docs.oracle.com/en/java/javase/25/core/java-core-libraries-developer-guide.pdf): chương *How to Deprecate APIs*, cách đánh dấu và giải thích thay thế.
7. [Oracle — JDK 23 `Gatherers` Javadoc](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/util/stream/Gatherers.html): trang API ghi **Preview API**, **Since 22**.
8. [Oracle — JDK 24 `Gatherers` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) và [JDK 25 `Gatherers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html): API **final**, **Since 24**.
9. [OpenJDK — JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) và [JEP 485: Stream Gatherers (Final)](https://openjdk.org/jeps/485): giải thích vòng đời preview → final.
10. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): `///` chính thức từ Java 23, hoạt động cùng các Javadoc block/inline tags.
11. [Oracle — JDK 25 `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/module-summary.html) và [OpenJDK — JEP 537](https://openjdk.org/jeps/537): đối chiếu **incubating** với API Java SE **final**, ngay cả trên JDK mới.
12. [Oracle — Java 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): kiểm tra tình trạng preview/incubator của các cải tiến Java hiện đại; không dùng Javadoc của bản cũ để kết luận trạng thái mới.

**Kết luận thực hành:** `@since` trả lời **“API có từ khi nào?”**. `@Deprecated(since)` trả lời **“API bị khuyến cáo ngừng dùng từ khi nào?”**. `forRemoval` trả lời **“có ý định xóa không?”**. Còn **final/preview/incubator/removed** phải được xác minh qua **tài liệu API/JEP/release notes theo từng JDK**, không thể suy chỉ từ một con số Since.
