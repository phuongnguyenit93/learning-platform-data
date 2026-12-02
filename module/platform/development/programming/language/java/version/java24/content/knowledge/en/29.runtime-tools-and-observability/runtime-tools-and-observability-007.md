# Tra cứu external specifications trong Javadoc được sinh bởi JDK 24

## 1. Mục tiêu và phạm vi áp dụng

**Javadoc** là bộ tài liệu API được sinh bởi công cụ `javadoc` từ mã nguồn và các chú thích tài liệu. Ngoài mô tả lớp, interface, package, module hay phương thức, Javadoc của Java 24 còn cung cấp trang **External Specifications** để tìm những **đặc tả bên ngoài** được API Java dẫn chiếu: RFC, chuẩn Unicode, danh mục IANA, tiêu chuẩn IEEE, đặc tả JNI, serialization và nhiều tài liệu quy phạm khác.

Đây là bài trong chương **Công cụ và quan sát runtime** của học phần `JAVA_VERSION_JAVA24`. Năng lực chính cần học là **tra cứu đúng nguồn quy phạm mà Java API dựa vào**, rồi kiểm tra hành vi của ứng dụng trên đúng JDK. Tính năng Javadoc này cũng hữu ích khi bạn nghiên cứu những thay đổi Java 24 như Stream Gatherers, Class-File API, cải tiến virtual threads, AOT và mật mã hậu lượng tử: mỗi API có hợp đồng riêng, đôi khi liên quan các đặc tả khác Java và phụ thuộc phiên bản.

Kết thúc bài, bạn có thể:

1. Mở đúng trang **`external-specs.html` của Java SE 24 & JDK 24**.
2. Đọc bảng hai cột **Specification** và **Referenced In**, đi từ chuẩn sang API hoặc từ API quay lại chuẩn.
3. Lọc các đặc tả theo **hostname**, hoặc dùng ô **Search** của Javadoc để tìm tên đặc tả.
4. Phân biệt **external specification**, tài liệu API Java, JEP, release note và bài hướng dẫn thứ cấp.
5. Hiểu ý nghĩa thẻ block **`@spec URL title`** và lý do nó có thể được tìm thấy trong Javadoc Search.
6. Biết khi nào dùng `--spec-base-url` để sinh liên kết đúng cho các URL tương đối.
7. Kiểm tra cùng một nội dung trên Javadoc **Java 24** và **JDK hiện hành** mà không gán nhầm tính năng mới cho bản cũ.
8. Đưa các liên kết chuẩn vào tài liệu kỹ thuật, checklist kiểm thử và quy trình cập nhật API.

### 1.1. Đừng nhầm mốc Java 24 với thời điểm ra đời của `@spec`

| Khái niệm | Mốc / trạng thái | Ý nghĩa |
| --- | --- | --- |
| **`@spec URL title`** | **Đã có từ JDK 20** | Thẻ Javadoc chuẩn để khai báo liên kết tới đặc tả ngoài |
| **Trang `external-specs.html` của Java 24** | Có trong bộ **Java SE 24 & JDK 24 API** | Tổng hợp các đặc tả mà các thành phần API JDK 24 dẫn chiếu |
| **Javadoc Search** | Tìm được tên đặc tả từ `@spec` | Không chỉ tìm Java classes/methods |
| **`--spec-base-url`** | Tùy chọn `javadoc` còn có trong JDK 24–27 | Quyết định base URL cho `@spec` có đường dẫn tương đối |
| **Java SE 27 & JDK 27 Javadoc** | Bộ tài liệu của JDK mới hơn | Có danh sách API/đặc tả bổ sung, không phải một bản sao bất biến của Java 24 |

Vì vậy câu “**Java 24 lần đầu phát minh thẻ `@spec`**” là **không đúng**. Điều chúng ta nghiên cứu ở đây là **cách tra cứu hiệu quả trang Javadoc được sinh cho Java 24** và vận dụng chức năng vẫn có giá trị với JDK mới.

**Không cần `--enable-preview`** để đọc Javadoc, dùng công cụ `javadoc` hay đặt thẻ `@spec`. Nếu tài liệu của một API Java 24 cụ thể nói API ấy là preview thì đó là chuyện **khác** với tính năng công cụ tài liệu.

## 2. Vào đúng trang External Specifications của JDK 24

Địa chỉ chính thức:

**[External Specifications — Java SE 24 & JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/external-specs.html)**

Địa chỉ đối chiếu cho JDK mới:

**[External Specifications — Java SE 27 & JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/external-specs.html)**

Đường dẫn tổng quát trong bộ tài liệu HTML API được sinh bởi standard doclet:

```text
<gốc API Javadoc>/external-specs.html
```

Ví dụ tương ứng:

```text
https://docs.oracle.com/en/java/javase/24/docs/api/external-specs.html
                                     ^^^^
                            API docs của Java 24

https://docs.oracle.com/en/java/javase/27/docs/api/external-specs.html
                                     ^^^^
                            API docs của Java 27
```

**Phải giữ nguyên phiên bản trong URL** khi cần xác nhận hành vi thuộc **Java 24**. Nếu công cụ tìm kiếm đưa bạn tới Javadoc 27, một mục API đã được thêm ở Java 25/26/27 có thể khiến bạn kết luận sai rằng nó đã có từ Java 24.

### 2.1. Các thành phần của trang

Trang Java 24 có bảng:

| Cột/khối | Nội dung | Dùng khi nào |
| --- | --- | --- |
| **Specification** | Tên quy phạm, thường là liên kết tới RFC, chuẩn IANA/IEEE hoặc đặc tả nội bộ cùng bộ Java docs | Cần đọc **định nghĩa nguồn** |
| **Referenced In** | Các `module`, `package`, `class`, `interface`, `method`, `field` hay thành phần API khác tham chiếu chuẩn | Cần biết **Java API nào tuân theo / viện dẫn chuẩn** |
| **All Specifications** | Hiển thị toàn bộ danh sách | Trở về chế độ xem không lọc |
| **Bộ lọc hostname** | Chỉ xem những chuẩn có nguồn theo hostname, ví dụ `www.rfc-editor.org`, `www.iana.org`, `standards.ieee.org` | Phân loại theo nơi phát hành |
| **Local** | Những đặc tả liên kết tới phần khác của **bộ tài liệu JDK** | Tìm JNI, serialization, Security Algorithm Names... |

Giao diện có thể khác theo kích thước màn hình/trình duyệt: Java 24 có nhóm bộ lọc host, Java 27 có thể hiển thị chúng dưới một trình chọn. **Hãy bám nhãn chức năng**, không phụ thuộc vị trí hoặc hình dạng của nút.

### 2.2. “External” không nhất thiết nghĩa là một website xa lạ

Một số chuẩn đúng là trên website khác, ví dụ **RFC Editor**, **IANA**, **Unicode**. Một số khác là **tài liệu đặc tả riêng** nằm cạnh bộ HTML Javadoc của JDK — có thể nằm trong nhóm **Local**.

Không được hiểu “Local” là **file riêng trên máy đang dùng** hay thông báo tài liệu đã được tải xuống. Nó chỉ mô tả cách Javadoc liên kết đến các tài liệu nằm trong cùng bộ xuất bản hoặc URL base tương ứng.

## 3. Hai hướng tra cứu: từ chuẩn và từ API

### 3.1. Hướng A — Biết tên chuẩn, tìm nơi API viện dẫn

Ví dụ cần biết Java 24 đề cập **Java Native Interface Specification** ở những API nào:

1. Mở trang **External Specifications** của JDK 24.
2. Tìm dòng **Java Native Interface Specification** bằng tìm kiếm của trình duyệt hoặc ô Search của Javadoc.
3. Xem cột **Referenced In**: có thể thấy `java.lang.Runtime`, `java.lang.System.load(String)`, `System.loadLibrary(String)` và `package java.lang.foreign`.
4. Chọn một link **Referenced In**, ví dụ `java.lang.System.loadLibrary(String)`, để đọc hợp đồng API cụ thể.
5. Quay lại link **Specification** để đọc đặc tả JNI chính thức, sau đó đối chiếu các thay đổi runtime của JDK 24 (chẳng hạn kiểm soát native access) trong JEP/release notes phù hợp.

Điểm hay của đường đi này là danh sách liên kết được **sinh từ chú thích `@spec` trong API docs**, nên không cần tự phỏng đoán xem một RFC hay chuẩn nào áp dụng cho tất cả các API.

### 3.2. Hướng B — Biết API, truy ngược đặc tả

Ví dụ với `java.nio.charset.Charset`:

1. Mở **[Charset — Java SE 24 & JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/nio/charset/Charset.html)**.
2. Tìm tiêu đề **External Specifications** trong phần mô tả lớp; ở đây có liên kết **Character Sets**, **RFC 2278**, **RFC 2279**, **RFC 2781**.
3. Nhấp **Character Sets** để mở đăng ký charset do **IANA** quản lý; đọc thông tin tên chuẩn và alias.
4. Quay lại `Charset` hoặc mở **`Charset.isRegistered()`** để xem ý nghĩa cụ thể của trạng thái “registered” trong Java API.
5. Dùng **[External Specifications Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/external-specs.html)** để tra ngược: mục **Character Sets** liên kết tới `Charset` và `Charset.isRegistered()`.

```text
                     Java 24 API Javadoc
                     class Charset
                           |
           +---------------+------------------+
           |                                  |
           v                                  v
    External Specifications            API methods/classes
    Character Sets                     Charset.isRegistered()
           |                                  ^
           v                                  |
    IANA Character Sets                     |
           |                                  |
           +------ đặc tả chuẩn --------------+
```

Đây là **mối quan hệ dẫn chiếu**. Chỉ vì một lớp tham chiếu IANA không có nghĩa mọi tính năng của lớp đó được định nghĩa hoàn toàn ở IANA; Java API còn có quy tắc riêng, ví dụ khả năng charset được provider hỗ trợ và quy ước đặt tên.

### 3.3. Cần đọc phần nào trước?

| Bạn muốn trả lời | Bắt đầu ở đâu? | Tiếp tục tra |
| --- | --- | --- |
| “Phương thức Java trả về gì, ném exception gì?” | **Javadoc của method** | Đọc đặc tả bên ngoài nếu method dẫn chiếu |
| “Cách đặt tên charset theo chuẩn?” | **IANA Character Sets** từ `Charset` | Kiểm tra quy tắc ánh xạ/alias của Java |
| “Tài liệu nào quy định ABI/JNI?” | **Java Native Interface Specification** | Xem các API `System.load*`, `Runtime.load*` liên quan |
| “Tên thuật toán mật mã có chuẩn không?” | **Java Security Standard Algorithm Names** | Đọc `java.security`/`javax.crypto` API docs và provider support |
| “Java 24 có API này chưa?” | **Javadoc Java 24 + JEP/release notes** | So với Javadoc JDK mới |
| “Làm sao tái hiện hành vi?” | API contract và đặc tả liên quan | Viết test chạy trên đúng JDK/provider/OS |

## 4. Tìm qua hộp Search của Javadoc

Javadoc Search **không chỉ tìm tên class hay package**. **JavaDoc Search Specification** của JDK 24 liệt kê các entity gồm `module`, `package`, `type`, `member` và các **search tag** trong doc comments.

Ba loại search tags đáng biết:

| Tag | Hình thức | Điều gì được đánh chỉ mục |
| --- | --- | --- |
| `{@index ...}` | Inline tag trong mô tả | Thuật ngữ/chủ đề để tìm kiếm |
| `{@systemProperty ...}` | Inline tag hệ thống | Tên system property |
| **`@spec URL title`** | **Block tag** | **Tên đặc tả được khai báo**, không phải tên lớp Java |

Ví dụ nguồn trong **JavaDoc Search Specification — JDK 24**:

```java
/**
 * Liên kết đến đặc tả JNI.
 *
 * @spec jni/index.html Java Native Interface Specification
 */
public final class DocumentationExample { }
```

Javadoc Search có thể lập chỉ mục chữ ký:

```text
Java Native Interface Specification
```

Vì vậy, nhập **Java Native Interface Specification**, **Unicode** hoặc các từ trong **tên đặc tả** có thể giúp tìm ra entry liên quan. **Không yêu cầu query phải là cú pháp `@spec`**. Khi Search hiển thị kết quả, phải xem đúng **loại entity** để phân biệt một specification với một Java class trùng tên.

### 4.1. Kết quả Search không tương đương tra toàn bộ Internet

Javadoc Search tìm trong **những entity được index trong bộ Javadoc đó**, không phải toàn văn của mọi RFC nằm ở website ngoài. Nếu một RFC không được liên kết bằng `@spec` trong bộ JDK 24, việc không thấy nó **không chứng minh RFC ấy không tồn tại** hay ứng dụng không sử dụng nó.

Ví dụ:

- Tìm `java.nio.charset.Charset` → kết quả là một **Java type**.
- Tìm `Charset.isRegistered` → kết quả là **method**.
- Tìm `Character Sets` → có thể là **external specification** được API dẫn chiếu.
- Tìm `RFC 2278` → có thể là **tên external specification** được index nếu trang Java 24 khai báo chính xác tên đó.

Các quy tắc khớp có ưu tiên theo signature và ranh giới từ, nên **không bảo đảm một query ngắn sẽ hiện entry mong muốn ở đầu danh sách**. Tìm bằng cụm đầy đủ thường đáng tin cậy hơn.

### 4.2. Hướng xử lý khi Search không hoạt động

Nếu trình duyệt hạn chế JavaScript, bộ Javadoc đã được tải xuống không có search assets hoặc Search không hiển thị:

1. Mở thẳng `external-specs.html`.
2. Dùng **Ctrl+F** / **Cmd+F** tìm tên chuẩn, host hoặc từ khóa.
3. Chọn link `Referenced In` để về API.
4. Nếu bản offline có đường dẫn tài liệu khác, kiểm tra gốc xuất bản và giữ nguyên sự nhất quán của các URL tương đối.

Trường hợp offline có thể không mở được RFC hay chuẩn hosted từ bên thứ ba vì thiếu kết nối; **đường dẫn vẫn có giá trị tham khảo**, nhưng cần lấy bản tài liệu đáng tin cậy qua mạng hoặc kênh được phê duyệt.

## 5. Lọc theo hostname: đọc đúng tổ chức ban hành

Trên trang **External Specifications — JDK 24**, danh sách hostname dùng để thu hẹp các đặc tả dựa trên nơi liên kết trỏ tới. Một số giá trị có trong trang Java 24:

| Nhãn lọc/hostname | Nhóm tài liệu thường gặp | Ví dụ có thật trong Javadoc Java 24 |
| --- | --- | --- |
| **`www.rfc-editor.org`** | Các RFC Internet | **RFC 4648** về Base16/Base32/Base64; **RFC 5869** về HKDF; **RFC 5646** về language tags |
| **`www.iana.org`** | Các registry được IANA duy trì | **Character Sets** |
| **`standards.ieee.org`** | Tiêu chuẩn IEEE | **IEEE Standard for Floating-Point Arithmetic** |
| **`csrc.nist.gov`** và **`nvlpubs.nist.gov`** | Các đặc tả và hướng dẫn do NIST công bố | **GCM/GMAC**, **DRBG**, **FIPS Digital Signature Standard** |
| **`www.iso.org`** | Tiêu chuẩn ISO | **ISO 4217 — Currency codes** |
| **`www.w3.org`** | Tiêu chuẩn W3C và web standards được Javadoc dẫn chiếu | **CSS**, **XML** |
| **Local** | Đặc tả trong bộ docs Java liên quan | **Java Native Interface Specification**, **Java Object Serialization Specification**, **Java Security Standard Algorithm Names** |

**Cách dùng:** chọn hostname `www.rfc-editor.org` → tìm **RFC 5869** → xem **Referenced In** trỏ tới `javax.crypto.spec.HKDFParameterSpec` trong bộ **Java 24**. Khi chuyển sang JDK 27, có thể thấy danh sách những API dẫn chiếu được mở rộng, nhưng **không suy từ đó rằng các API mới cũng có mặt trong Java 24**.

### 5.1. Bộ lọc hostname không phải bộ lọc phiên bản hay chủ đề

Lọc `www.rfc-editor.org` **không phải** “chỉ các RFC còn hiệu lực ngày hôm nay”, cũng **không đồng nghĩa** “chỉ RFC về TLS”. Một RFC cũ vẫn có thể được liệt kê nếu API docs dùng nó để mô tả hành vi lịch sử, định dạng hoặc tương thích.

Vì vậy, nếu cần đánh giá **bảo mật hiện hành**:

1. Tìm RFC/tiêu chuẩn trong danh sách.
2. Đọc scope và phiên bản của đặc tả.
3. Kiểm tra phần **Status of This Memo**, **Updates/Obsoletes**, errata hoặc trang registry của tổ chức ban hành.
4. Đối chiếu **Javadoc của phiên bản JDK đang chạy**, release notes và cấu hình provider.
5. Đề xuất công nghệ phù hợp hiện hành, không chọn một thuật toán yếu chỉ vì một API cũ vẫn nhắc tới RFC của nó.

**Ví dụ:** một dòng trong External Specifications có thể trỏ tới RFC về một chuẩn cũ để mô tả hành vi tương thích. Việc tồn tại liên kết **không phải khuyến nghị dùng chuẩn ấy để xây hệ thống mới**.

## 6. Thẻ `@spec` tạo ra danh sách tra cứu như thế nào?

### 6.1. Cú pháp chuẩn của JavaDoc

Trong **Documentation Comment Specification for the Standard Doclet**, `@spec` là **block tag**:

```text
@spec URL title
```

Trong đó:

- **`URL`:** địa chỉ đặc tả bên ngoài, có thể **tuyệt đối** (`https://...`) hoặc **tương đối**.
- **`title`:** tên dễ đọc của đặc tả; dùng để hiển thị và **lập chỉ mục Javadoc Search**.
- Thẻ thường nằm trong `/** ... */` gắn vào một **API element** như class, method, package hay module mà doclet xử lý.

Theo quy định của JDK 24:

> Các `@spec` có **cùng URL phải dùng cùng title**; những `@spec` có **URL khác nhau phải dùng title khác nhau**.

Quy tắc này giúp trang tổng hợp **định danh nhất quán** một đặc tả và các vị trí API tham chiếu. Không đặt cùng một URL thành “RFC 3986”, “RFC3986”, “URI Standard” tuỳ ý tại ba methods của cùng một bộ API.

### 6.2. Một ví dụ tự chứa minh họa `@spec`

Giả sử bạn viết một utility gọi `java.net.URI` và muốn dẫn người đọc tới **RFC 3986: Uniform Resource Identifier (URI): Generic Syntax**. Tạo file `src/main/java/dev/example/docs/UriRules.java` (khi thực hành trong **project riêng của người học**):

```java
package dev.example.docs;

import java.net.URI;

/**
 * Helpers for parsing URI text using the standard Java URI API.
 *
 * <p>This demonstration only shows how a JavaDoc {@code @spec} link
 * is associated with a type and a method. It does not prove that
 * every protocol-specific rule is validated by {@link URI#create}.
 *
 * @spec https://www.rfc-editor.org/rfc/rfc3986 RFC 3986: Uniform Resource Identifier (URI): Generic Syntax
 */
public final class UriRules {
    private UriRules() {}

    /**
     * Delegates to the Java {@link URI} parser.
     *
     * @param input URI text
     * @return parsed Java URI
     * @throws IllegalArgumentException if URI syntax is rejected
     * @spec https://www.rfc-editor.org/rfc/rfc3986 RFC 3986: Uniform Resource Identifier (URI): Generic Syntax
     */
    public static URI parse(String input) {
        return URI.create(input);
    }
}
```

**Lưu ý trình bày:** mã mẫu chủ động đặt **toàn bộ `@spec URL title` trên một dòng** để tránh nhập nhằng giữa URL và tiêu đề. Một ví dụ ngắn hơn:

```java
/**
 * Uses the Java URI parser.
 * @spec https://www.rfc-editor.org/rfc/rfc3986 RFC 3986: Uniform Resource Identifier (URI): Generic Syntax
 */
public final class AnotherUriExample { }
```

Khi chạy standard doclet, thông tin từ `@spec` được dùng để:

1. Hiển thị liên kết đặc tả trong phần **External Specifications** của trang API element.
2. Gộp các API elements cùng tham chiếu đặc tả vào trang tổng hợp **`external-specs.html`**.
3. Bổ sung tên đặc tả vào **chỉ mục tìm kiếm** của Javadoc.

**Đây là quan hệ tài liệu**, không phải một annotation của Java language. Không thể dùng `@spec` như `@Override`, cũng không có ý nghĩa để JVM validate bytes, network protocols hoặc correctness của `URI.create`.

### 6.3. So sánh với `@see`, `{@link}` và `@since`

| Tag | Công dụng | Có tạo mục External Specifications theo thiết kế? |
| --- | --- | --- |
| **`@spec URL title`** | Gắn **đặc tả bên ngoài** với API element, có title được chuẩn hóa | **Có** |
| `@see` | Liên kết tới nội dung khác để đọc thêm | **Không tự thay thế `@spec`** |
| `{@link Type#method}` | Tạo liên kết tới **API element khác** | **Không** |
| `{@index keyword}` | Bổ sung thuật ngữ có thể tìm kiếm | **Không tự tạo specification reference** |
| `{@systemProperty name}` | Đánh dấu system property trong mô tả | **Không** |
| `@since` | Ghi mốc phiên bản xuất hiện của API/documentation element | **Không** |

Bạn có thể dùng `@see` và `@spec` trên cùng thành phần tài liệu nếu mỗi tag có mục đích riêng. Không nên dùng hàng loạt `@see` rồi hy vọng Javadoc tự hiểu chúng là external specifications.

## 7. Sinh Javadoc có external specifications cho một dự án

### 7.1. Trường hợp đơn giản: URL tuyệt đối

Trong một project thực hành chứa file `UriRules.java` ở trên:

```bash
# Chạy trong project demo riêng; ví dụ này sẽ tạo thư mục build/api-docs.
java --version
javadoc --version

javadoc -d build/api-docs \
    -encoding UTF-8 \
    -docencoding UTF-8 \
    src/main/java/dev/example/docs/UriRules.java
```

Trên Windows PowerShell, dùng một dòng để dễ copy:

```powershell
javadoc -d build/api-docs -encoding UTF-8 -docencoding UTF-8 src/main/java/dev/example/docs/UriRules.java
```

Khi `javadoc` báo **success** và docs có các `@spec` hợp lệ:

```text
build/api-docs/
  index.html
  external-specs.html
  dev/example/docs/UriRules.html
  ...
```

Người học có thể:

1. Mở `build/api-docs/index.html` trong trình duyệt.
2. Mở `build/api-docs/external-specs.html`.
3. Tìm **RFC 3986: Uniform Resource Identifier (URI): Generic Syntax** ở cột **Specification**.
4. Chọn **Referenced In** để quay về `UriRules` và `UriRules.parse(String)`.
5. Ở trang `UriRules`, nhấp liên kết RFC để mở nguồn chính thức.

**Không coi việc Javadoc build thành công là xác nhận RFC được truy xuất qua mạng.** Công cụ sinh link HTML từ metadata; lỗi mạng, redirect, lỗi URL ở site ngoài hoặc link rot cần được kiểm tra riêng. Nếu file HTML được mở từ `file://`, một số chức năng Search/script của trình duyệt có thể bị hạn chế; có thể phục vụ docs qua một local static server phù hợp.

### 7.2. Khi URL `@spec` là đường dẫn tương đối

`@spec` cho phép URL tương đối, ví dụ:

```java
/**
 * API protocol contract.
 *
 * @spec protocol/transport.html Internal Transport Protocol
 */
public interface TransportApi { }
```

Nếu build docs không có cấu hình thêm, URL tương đối được giải theo **base URL mặc định tương đương `{@docRoot}/../specs`**. Với cấu trúc publish thông dụng:

```text
published/
  api/
    index.html
    external-specs.html
    ...
  specs/
    protocol/
      transport.html
```

Thẻ `@spec protocol/transport.html ...` có ý nghĩa khi `specs` được publish đúng vị trí **bên cạnh** `api`. Nếu trang đặc tả đặt ở hệ thống khác, dùng **`--spec-base-url`** hoặc chuyển `URL` của `@spec` sang địa chỉ tuyệt đối.

Ví dụ lựa chọn base URL công khai:

```bash
javadoc -d build/api-docs \
    --spec-base-url https://docs.example.org/specs/ \
    src/main/java/dev/example/docs/TransportApi.java
```

Trong ví dụ trên, liên kết tương đối **`protocol/transport.html`** sẽ dựa trên base:

```text
https://docs.example.org/specs/protocol/transport.html
```

Với URL tuyệt đối như `https://www.rfc-editor.org/rfc/rfc3986`, `--spec-base-url` **không biến đổi** đích liên kết. Tuyệt đối không dùng base URL của một bản specification khác để tạo liên kết có vẻ hợp lệ nhưng lại trỏ sai nội dung.

### 7.3. Đường dẫn liên kết khi publish docs khác với lúc mở local

Nếu docs được publish dưới một subpath khác, ví dụ `https://docs.example.org/project/v2/api/`, các đường dẫn `../specs` phải được kiểm tra **trên URL cuối cùng**, không chỉ trong một thư mục build local. Nguyên tắc:

- Đặc tả và tài liệu API thuộc cùng bản phát hành thì **version pin** đường dẫn hoặc publish dưới cùng version.
- External spec URL có phiên bản nếu nhà phát hành cung cấp, đừng mặc định trang `latest` luôn diễn giải đúng hành vi một API Java 24.
- Chạy link validation dưới URL deploy thật, vì một URL relative có thể hợp lệ trên localhost nhưng vỡ trên CDN/subpath.

### 7.4. `@spec` trong comment Markdown kiểu `///`

JDK 24 cũng hỗ trợ **Markdown documentation comments**. Có thể dùng:

```java
/// Transport API.
///
/// @spec https://www.rfc-editor.org/rfc/rfc3986 RFC 3986: Uniform Resource Identifier (URI): Generic Syntax
public interface MarkdownDocumentedTransport { }
```

**Điều phải nhớ:** `@spec` vẫn là **block tag**. Khi dùng comment kiểu `///`, mỗi dòng tài liệu (kể cả dòng rỗng trong cùng comment) phải tiếp tục bắt đầu bằng `///`. Một dòng trắng không có `///` ở giữa sẽ tách comment; một số phần có thể trở thành **dangling documentation** và không được doclet gắn vào API.

## 8. Bốn tình huống tra cứu có ích với Java 24

### 8.1. Charset: IANA, tên chuẩn và alias

**Câu hỏi:** “Java 24 hiểu tên charset được chuẩn hóa theo tổ chức nào, và phương thức nào nói về đăng ký charset?”

Thực hành:

1. Mở [JDK 24 Charset](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/nio/charset/Charset.html).
2. Đọc mô tả **Charset names** và cách Java chọn **canonical name**, aliases.
3. Trong mục **External Specifications**, chọn **Character Sets** trỏ tới IANA.
4. Mở [JDK 24 External Specifications](https://docs.oracle.com/en/java/javase/24/docs/api/external-specs.html) và lọc **`www.iana.org`**.
5. Ở **Referenced In**, chọn `Charset.isRegistered()` để đọc contract của method.

Bạn có thể kiểm chứng một phần bằng Java:

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

public class CharsetDocsProbe {
    public static void main(String[] args) {
        Charset utf8 = StandardCharsets.UTF_8;
        System.out.println("canonical=" + utf8.name());
        System.out.println("registered=" + utf8.isRegistered());
        System.out.println("aliases=" + utf8.aliases());
    }
}
```

Ở đây `isRegistered()` mô tả trạng thái tên/alias đăng ký trong bối cảnh Java API; không gọi mạng tới IANA mỗi lần chương trình chạy. Nếu cần kiểm chứng **danh mục IANA mới nhất**, tham khảo website chính thức và quy định về tên alias, không giả định một JDK bất kỳ tự cập nhật registry theo thời gian thực.

### 8.2. JNI và FFM: đặc tả JNI khác chính sách native access

**Câu hỏi:** “API nào trong Java 24 liên quan đặc tả JNI, và cơ chế cảnh báo native access được định nghĩa ở đâu?”

Hướng tra cứu:

1. Trong External Specifications Java 24, tìm **Java Native Interface Specification**.
2. Chọn `System.loadLibrary(String)`, `Runtime.loadLibrary(String)` hoặc `package java.lang.foreign` trong **Referenced In**.
3. Đọc **JNI Specification** để hiểu hợp đồng JNI/interop được dẫn chiếu.
4. Khi cần biết **chính sách hạn chế JNI/FFM trong Java 24**, đọc **JEP 472 — Prepare to Restrict the Use of JNI** và Javadoc của JDK 24 ở restricted methods tương ứng.

**Tách nguồn đúng trách nhiệm:**

| Nguồn | Trả lời |
| --- | --- |
| **JNI Specification** | JNI functions, conventions, tương tác Java ↔ native theo đặc tả |
| **Javadoc của `System.loadLibrary`** | Hợp đồng của phương thức Java và ngoại lệ liên quan |
| **JEP 472 (Java 24)** | Tại sao và khi nào runtime cảnh báo/hạn chế native access |
| **Hướng dẫn nâng JDK đang chạy** | Cách cấp quyền và tương thích thực tế của vendor/build |

Một link ở danh mục “External Specifications” **không thay thế** toàn bộ release notes/JEP về một thay đổi integrity được đưa vào Java 24.

### 8.3. `HKDFParameterSpec` và RFC 5869: phân biệt chuẩn thuật toán với trạng thái API

Trong **Java 24 External Specifications** có:

```text
RFC 5869: HMAC-based Extract-and-Expand Key Derivation Function (HKDF)
  Referenced In:
    interface javax.crypto.spec.HKDFParameterSpec
```

Đường đi:

1. Chọn dòng **RFC 5869** trong trang JDK 24.
2. Nhấp link `javax.crypto.spec.HKDFParameterSpec` để đọc Java API.
3. Dùng link RFC để đọc mô hình **Extract/Expand**, độ dài đầu ra và Appendix A test vectors.
4. **Kiểm tra trạng thái của API theo phiên bản**: KDF API ở **Java 24 là preview (JEP 478)**, từ **Java 25 trở đi được chuẩn hóa (JEP 510)**.
5. Viết test chạy trên đúng JDK/provider. RFC nói thuật toán có đầu ra thế nào, trong khi API documentation nói cách Java biểu diễn các tham số/ngoại lệ.

**Ví dụ một kết luận đúng:** “RFC 5869 được `HKDFParameterSpec` tham chiếu ở JDK 24” **không đồng nghĩa** “`javax.crypto.KDF` đã là API chuẩn từ Java 24”.

Trên JDK mới, danh sách **Referenced In** của cùng chuẩn có thể dài hơn vì số API sử dụng HKDF đã mở rộng. Đây chính là lý do không nên dùng Javadoc Java 27 làm bằng chứng duy nhất cho sự hiện diện/độ ổn định của API Java 24.

### 8.4. Số học và định dạng: IEEE, Unicode, RFC

Từ trang **JDK 24 External Specifications**, có thể tra:

- **IEEE Standard for Floating-Point Arithmetic**: liên kết tới `java.lang.Double`, `Float`, `Math`, `StrictMath` và các API số học khác. Đọc contract Java trước khi suy ra các quy tắc chính xác về NaN, infinity, rounding hoặc reproducibility.
- **Unicode Character Database**: liên kết tới `Character.isUnicodeIdentifierPart` / `isUnicodeIdentifierStart`. Khi câu hỏi liên quan phiên bản Unicode cụ thể, xem Javadoc JDK và tài liệu Unicode đúng edition.
- **RFC 4648: The Base16, Base32, and Base64 Data Encodings**: liên kết tới `java.util.Base64`. Phân biệt các biến thể Basic, URL-safe và MIME trong Java API; RFC không tự quyết định cách Java xử lý malformed input trong mọi method.
- **Java Security Standard Algorithm Names**: cho tên thuật toán được Java API sử dụng. Tên chuẩn **không tự bảo đảm** một provider cụ thể hỗ trợ thuật toán, độ dài khóa và cơ chế phù hợp với workload.

**Không suy luận ngược quá mức.** Một chuẩn có thể được Java API tham chiếu **chỉ cho một phần hành vi**. Hãy tìm đúng mục ở Java API (class hay method), phần nào được dẫn chiếu, quy tắc của chuẩn và các giới hạn được Java bổ sung.

## 9. So sánh Javadoc Java 24 và JDK hiện hành một cách có phương pháp

### 9.1. Quy trình kiểm chứng theo phiên bản

Giả sử bạn nghiên cứu một API và cần biết nó còn hợp lệ trên JDK 27:

1. Xác định **API element đầy đủ**: package, class, method signature và overload nếu có.
2. Mở **Javadoc Java 24** cho element đó để đọc contract ở mốc học phần.
3. Mở **Javadoc JDK 27** cho cùng element.
4. Kiểm tra **trạng thái stable/preview/incubator/deprecated/removed**, `@since`, ghi chú thay đổi và các mục external specifications được dẫn chiếu.
5. Đọc **JEP chính thức** cho thay đổi Java 24 và những JEP hoàn thiện API ở các bản sau.
6. Đọc nguồn đặc tả chính thức đúng edition; kiểm tra errata/updates/obsoletes nếu liên quan giao thức mạng hoặc mật mã.
7. Viết regression/test vector theo contract của JDK đang chạy, kiểm chứng với vendor/provider tương ứng.

**Không chỉ so số lượng dòng trong `external-specs.html`**: dữ liệu “Referenced In” có thể tăng/giảm do Javadoc annotations, tổ chức source, API additions, rename hoặc lựa chọn doclet. Một đặc tả không còn hiện trên trang **không tự chứng minh** JVM đã bỏ hỗ trợ giao thức đó.

### 9.2. Phân biệt bốn loại nguồn

| Loại tài liệu | Câu hỏi giải quyết | Ví dụ |
| --- | --- | --- |
| **Java SE/JDK API Javadoc** | “API Java expose những gì? trả gì? ném gì? có ổn định không?” | `Charset.isRegistered()`, `HKDFParameterSpec` |
| **External specification** | “Thuật toán/giao thức/định dạng quy định điều gì?” | RFC 5869, IANA Character Sets, IEEE |
| **OpenJDK JEP** | “Vì sao một feature được đưa vào, ở phiên bản nào, preview hay final?” | JEP 478, 510, 472 |
| **Release notes / migration guide** | “Bản JDK cụ thể đổi hành vi hoặc cấu hình runtime thế nào?” | Java 24 migration notes, vendor patch notes |

Khi viết câu trả lời kỹ thuật, ghi rõ **nguồn nào hỗ trợ mệnh đề nào**. Ví dụ: “HKDF-Expand tối đa `255 × HashLen`” cần nguồn **RFC 5869**; “JDK 24 `javax.crypto.KDF` là preview” cần **JEP 478/Javadoc JDK 24**, không thể chỉ dẫn RFC.

### 9.3. Cẩn trọng với đặc tả đã được sửa đổi hoặc superseded

Những quy tắc đặc tả có vòng đời riêng:

- **RFC**: xem trạng thái, **Updates/Updated by**, **Obsoletes/Obsoleted by** trên RFC Editor.
- **IANA registry**: nội dung có thể được cập nhật độc lập với ngày phát hành Java.
- **Unicode**: xem phiên bản Unicode mà API JDK cụ thể nói tới, không tự áp đặt bản Unicode mới nhất cho toàn bộ JVM cũ.
- **IEEE/ISO**: tiêu chuẩn có phiên bản và quyền truy cập riêng; tài liệu được link có thể yêu cầu quyền đọc/license.
- **Local Java specs**: xem đúng bản JDK/JNI/Serialization documentation, vì liên kết tương đối trong trang Java 24 không nhất thiết có cùng đích hoặc nội dung với JDK 27.

**Thực hành an toàn:** ưu tiên URL của tổ chức phát hành, ghi phiên bản/revision/section liên quan và ngày kiểm tra nếu nguồn thay đổi thường xuyên. Không trích một ví dụ cũ trong RFC đã bị thay thế như lời khuyên bảo mật mới.

## 10. Kiểm soát chất lượng khi sinh Javadoc của dự án

### 10.1. Kiểm tra `@spec` trước khi publish

Một checklist tác giả API:

```text
[ ] Javadoc source chứa đúng @spec URL title, không viết thành {@spec ...}
[ ] URL tuyệt đối dùng HTTPS và trỏ đúng tài liệu chính thức
[ ] URL tương đối có --spec-base-url đúng môi trường publish
[ ] Cùng URL luôn cùng title, title không dùng cho nhiều URL khác nhau
[ ] Link ở trang API element mở đúng external specification
[ ] external-specs.html có entry mong đợi
[ ] Referenced In hiển thị đúng class/method/package/module
[ ] Javadoc Search tìm được title khi search index hoạt động
[ ] Cross-version docs được publish rõ version, không gán latest mặc định
[ ] Link checker kiểm chứng URLs trên môi trường deploy thật
[ ] Build Javadoc không bỏ sót warnings/errors
[ ] Không dùng external spec làm bằng chứng API đã final hoặc an toàn toàn diện
```

Nếu quá trình build Javadoc báo lỗi về **nội dung comment**, kiểm tra syntax và vị trí `/** ... */` hoặc `///` trước declaration; đừng nhầm với lỗi Java compiler. Nếu URL mở sai, kiểm tra các dấu `../`, base URL và hosting path trước khi sửa toàn bộ `@spec`.

### 10.2. Không vô tình làm sai mô hình dữ liệu của `@spec`

Ví dụ không nhất quán:

```java
/**
 * @spec https://www.rfc-editor.org/rfc/rfc3986 RFC 3986
 */
public class ExampleA {}

/**
 * Cùng URL nhưng title khác: KHÔNG NÊN.
 * @spec https://www.rfc-editor.org/rfc/rfc3986 URI Generic Syntax
 */
class ExampleB {}
```

Tài liệu chuẩn quy định cùng URL phải có cùng title. Cách sửa:

```java
/**
 * @spec https://www.rfc-editor.org/rfc/rfc3986 RFC 3986: Uniform Resource Identifier (URI): Generic Syntax
 */
public class ExampleA {}

/**
 * @spec https://www.rfc-editor.org/rfc/rfc3986 RFC 3986: Uniform Resource Identifier (URI): Generic Syntax
 */
class ExampleB {}
```

Các đoạn trên là **minh họa riêng lẻ** về consistency, không phải tập hợp các lớp được yêu cầu đặt trong cùng một file nguồn. Khi tự thực hành, mỗi `public` top-level class nên ở file mang tên tương ứng; không dán cả hai code blocks vào một file duy nhất rồi mong Java tự xây dựng một dự án có tổ chức đúng.

### 10.3. Phân biệt liên kết được sinh với sự thật về runtime

Javadoc có thể sinh một link đẹp tới `RFC 5869` ngay cả khi một bản JVM/provider không hỗ trợ **HKDF**. Ngược lại, một application sử dụng TLS 1.3 có thể không có `@spec` ghi **RFC 8446** trong các API mà bạn đang xem. Trang External Specifications là **bản đồ quan hệ tài liệu**, không phải bộ kiểm kê runtime capabilities tự động.

Muốn biết một thuật toán có hỗ trợ thực tế, hãy dùng API/phương pháp thích hợp, ví dụ `Security.getAlgorithms(...)`, `Cipher.getInstance(...)`, `KDF.getInstance(...)` trên đúng JDK/provider rồi chạy **test vectors** và tích hợp theo contract. Không cần cài thư viện mới chỉ để mở trang External Specifications.

## 11. Lỗi thường gặp khi tra cứu

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy link `external-specs.html` trong menu | Giao diện/đường dẫn nav khác nhau, script bị chặn | Mở **URL trực tiếp** của Java 24 hoặc JDK mới |
| Không thấy RFC mình tìm | API không dùng `@spec` cho RFC đó hoặc tìm sai title | Search theo tên chính xác, kiểm tra API docs và website tổ chức chuẩn |
| Click “Referenced In” mở API JDK 27 thay vì JDK 24 | URL đang ở **bộ docs khác phiên bản** | Kiểm tra `/java/javase/24/docs/api/` trước khi kết luận |
| Mở “Specification” ra website khác | Đó chính là liên kết chuẩn bên ngoài | Xác minh hostname, edition và publisher trước khi viện dẫn |
| Chọn `www.rfc-editor.org` mà không thấy IEEE | Filter theo **hostname**, không theo mọi loại chuẩn | Chọn `All Specifications` hoặc `standards.ieee.org` |
| “Local” không mở được khi copy HTML riêng lẻ | Thiếu sibling `specs` docs hoặc thay đổi base path | Publish đúng cấu trúc, điều chỉnh `--spec-base-url` nếu cần |
| Javadoc build thành công nhưng link URL sai | Công cụ không chứng minh external site tồn tại | Link validation trên môi trường publish |
| Dùng `@see` nhưng không thấy ở `external-specs.html` | `@see` không phải `@spec` | Dùng block tag `@spec URL title` |
| `@spec` cùng URL có nhiều title khác nhau | Metadata không tuân quy tắc | Chuẩn hóa URL và title trong docs source |
| Search không tìm được entity | Browser/script/index không khả dụng hoặc cụm tìm không khớp | Mở danh mục HTML trực tiếp, dùng Ctrl+F |
| Thấy RFC cũ trong docs và cho rằng nên dùng giao thức cũ | Danh mục là **tham chiếu**, không phải “approved crypto algorithms” | Đọc security guidance hiện hành và status của RFC |
| Thấy `HKDFParameterSpec` trong JDK 24 và cho là standard API | API ở Java 24 có **trạng thái preview** | Kiểm tra JEP 478/510 và JDK đang dùng |
| Tìm JDK24 bằng từ khóa “Java 24” nhưng ra docs 27 | Search engine ưu tiên tài liệu mới | Dùng đường dẫn version cụ thể và bookmark |

## 12. Bài tập thực hành và đáp án định hướng

### Bài 1 — Xác định cột

Trên **External Specifications JDK 24**, cột **Specification** và **Referenced In** có ý nghĩa gì? Muốn tra Java API nào dẫn chiếu một chuẩn, chọn cột nào?

**Đáp án:** **Specification** là đích/tiêu đề chuẩn; **Referenced In** là những vị trí Java API viện dẫn chuẩn ấy. Để đi từ chuẩn tới Java API, dùng **Referenced In**.

### Bài 2 — Tra IANA

Tra **Character Sets** từ Java 24 và tìm `Charset.isRegistered()`. Hãy ghi nguồn IANA và API contract của `Charset`; vì sao không thể dùng trang IANA thay cho Javadoc?

**Gợi ý:** IANA quản lý registry; Java Javadoc mô tả hành vi Java và phương thức.

### Bài 3 — Tìm bằng Javadoc Search

Nhập **Java Native Interface Specification** vào Javadoc Search. Đây là loại kết quả nào, và khác `java.lang.System.loadLibrary(String)` thế nào?

**Đáp án:** đầu tiên là tên **external specification** từ `@spec`; thứ hai là **method signature** trong Java API. Có thể điều hướng giữa hai nguồn.

### Bài 4 — Mốc giới thiệu `@spec`

Có người nói `@spec` là cú pháp mới được bổ sung lần đầu ở Java 24. Đúng hay sai?

**Đáp án:** **sai**. `@spec` được **giới thiệu ở JDK 20**; bài này chỉ dạy tra cứu các đặc tả của bộ Java 24 Javadoc.

### Bài 5 — Cùng URL, hai title

Hai class dùng `@spec https://www.rfc-editor.org/rfc/rfc3986 RFC3986` và `@spec https://www.rfc-editor.org/rfc/rfc3986 URI Syntax`. Có điểm gì chưa đúng?

**Đáp án:** cùng URL phải dùng **cùng title**. Chuẩn hóa cả hai về một tên rõ nghĩa, ví dụ “RFC 3986: Uniform Resource Identifier (URI): Generic Syntax”.

### Bài 6 — Đường dẫn tương đối

Project tạo `@spec protocol/transport.html Internal Transport Protocol`, còn tài liệu được publish tại `https://docs.example.org/project/api/` và chuẩn ở `https://docs.example.org/project/specs/protocol/transport.html`. Cần chú ý điều gì?

**Gợi ý:** base URL phải được đánh giá theo **vị trí thư mục HTML đã publish**; có thể cấu hình `--spec-base-url` hoặc dùng URL tuyệt đối.

### Bài 7 — RFC HKDF và trạng thái Java API

Javadoc Java 24 liệt kê **RFC 5869** dưới `HKDFParameterSpec`. Có thể khẳng định `javax.crypto.KDF` là API chuẩn ở Java 24 không?

**Đáp án:** **không**. KDF API ở Java 24 là **preview/JEP 478**, từ Java 25 **final/JEP 510**. RFC 5869 quy định HKDF, không quyết định Java API graduation.

### Bài 8 — Lọc hostname

Bạn chọn host `www.rfc-editor.org` nhưng không thấy **IEEE Standard for Floating-Point Arithmetic**. Điều đó có nghĩa Java 24 không dẫn chiếu IEEE?

**Đáp án:** không. IEEE có hostname khác; đổi filter sang **standards.ieee.org** hoặc **All Specifications**.

### Bài 9 — Chẩn đoán lỗi docs

Bạn sinh docs bằng `javadoc -d build/api-docs` nhưng `@spec protocol/transport.html` trỏ sai khi publish lên CDN. Nêu các kiểm tra cần làm trước khi sửa source.

**Gợi ý:** kiểm tra `--spec-base-url`, vị trí `api/` và `specs/`, CDN path rewrite, URL absolute/relative, version pin và link-check.

### Bài 10 — So sánh JDK 24 với JDK mới

Hãy chọn một trong các nhóm **JNI**, **HKDF**, **Unicode**, **IEEE floating point**. So sánh trang **External Specifications** và API Javadoc của Java 24 với JDK 27. Với mỗi khác biệt, ghi rõ nguồn chứng minh đó là **thay đổi API**, **thay đổi annotation tài liệu**, hay **thay đổi bản thân đặc tả ngoài**.

**Gợi ý:** không kết luận chỉ từ việc số lượng `Referenced In` tăng hoặc giảm.

## 13. Checklist tra cứu khi viết tài liệu hoặc nghiên cứu runtime

```text
[ ] Xác định JDK mục tiêu: Java 24 hay bản mới (25/26/27)
[ ] Mở đúng /java/javase/<version>/docs/api/external-specs.html
[ ] Dùng All Specifications hoặc hostname filter phù hợp
[ ] Đọc cột Specification để xác định chuẩn và nơi phát hành
[ ] Đọc Referenced In để tìm đúng Java module/package/type/member
[ ] Kiểm tra contract trên trang API element cụ thể
[ ] Dùng Search theo tên chuẩn nếu có, không nhầm class với search tag
[ ] Đọc chính xác version/section/errata/status của external spec
[ ] Đối chiếu JEP và release notes khi API thay đổi theo JDK version
[ ] Phân biệt preview/incubator/standard/deprecated đúng thời điểm
[ ] Nếu tác giả API: dùng @spec URL title nhất quán
[ ] Kiểm tra --spec-base-url với relative links
[ ] Xem generated external-specs.html và các reverse links
[ ] Kiểm tra các URL khi publish / link rot / docs offline
[ ] Không coi link specification là bằng chứng runtime đã hỗ trợ đầy đủ
[ ] Khi triển khai, dùng test/benchmark với JDK và provider thực tế
```

## 14. Nguồn tài liệu chính thức

- [Oracle JDK 24 — External Specifications](https://docs.oracle.com/en/java/javase/24/docs/api/external-specs.html): trang mục tiêu để học cách đọc **Specification** và **Referenced In**, chọn filter host, xem các RFC/IANA/IEEE/JNI.
- [Oracle JDK 27 — External Specifications](https://docs.oracle.com/en/java/javase/27/docs/api/external-specs.html): nguồn đối chiếu cho JDK mới để phân biệt phần được bổ sung trong tài liệu API.
- [Oracle JDK 24 — `Charset`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/nio/charset/Charset.html): ví dụ có thật về **Character Sets**, **RFC 2278/2279/2781** trong phần **External Specifications** của class.
- [Oracle JDK 24 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/24/docs/specs/javadoc/doc-comment-spec.html): cú pháp chính thức của `@spec URL title`, quy tắc URL/title; **`@spec` được đưa vào từ JDK 20**.
- [Oracle JDK 24 — JavaDoc Search Specification](https://docs.oracle.com/en/java/javase/24/docs/specs/javadoc/javadoc-search-spec.html): danh mục searchable entities, `{@index}`, `{@systemProperty}`, `@spec` và search behavior.
- [Oracle JDK 24 — The `javadoc` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javadoc.html): cách sinh API docs và sử dụng `--spec-base-url` cho relative `@spec`.
- [Oracle JDK 24 — JavaDoc Standard Doclet Output](https://docs.oracle.com/en/java/javase/24/docs/specs/javadoc/std-doclet-output.html): cấu trúc output HTML, search index, khả năng tiêu thụ docs từ tool khác.
- [OpenJDK — JEP 478: Key Derivation Function API (Preview)](https://openjdk.org/jeps/478): trạng thái KDF trong Java 24.
- [OpenJDK — JEP 510: Key Derivation Function API](https://openjdk.org/jeps/510): KDF trở thành API chuẩn từ Java 25.
- [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): chính sách native access của Java 24, nguồn ngoài Javadoc/JNI Specification.
- [RFC Editor — RFC 5869](https://www.rfc-editor.org/rfc/rfc5869): nguồn quy phạm HKDF với test vectors.
- [RFC Editor — RFC 3986](https://www.rfc-editor.org/rfc/rfc3986): ví dụ nguồn quy phạm dùng trong mẫu `@spec`.
- [IANA — Character Sets](https://www.iana.org/assignments/character-sets/character-sets.xhtml): registry chính thức để đối chiếu `Charset`.

**Tổng kết:** Muốn biết một Java API dựa vào **đặc tả nào**, mở **`external-specs.html` đúng phiên bản JDK**, tra ở cột **Specification**, rồi theo **Referenced In** tới API. Muốn đi ngược, mở API và tìm mục **External Specifications**; có thể dùng Javadoc **Search** theo **tên đặc tả**. Trang này được sinh từ **`@spec URL title`** (đã có từ **JDK 20**, không phải API preview riêng Java 24), với `--spec-base-url` xử lý URL tương đối. **Trang danh mục là bản đồ nguồn tham chiếu**, không phải phép thử runtime hay danh sách “các tiêu chuẩn còn được khuyến nghị”. Khi nâng JDK, đối chiếu Java 24 ↔ JDK hiện hành, đọc đúng bản đặc tả và kiểm thử hành vi thật.
