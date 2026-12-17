# Gọi API Java từ Kotlin và xử lý platform type an toàn

**Chương:** Kotlin thực hành  
**Học phần:** ANDROID_APPLICATION_DEVELOPMENT — Phát triển ứng dụng Android bằng Kotlin và Jetpack Compose.  
**Trọng tâm:** Gọi thư viện Java/Android SDK từ Kotlin, nhận diện kiểu nền tảng (*platform type*), xử lý `null` ở ranh giới Java–Kotlin và đưa dữ liệu an toàn vào các lớp ứng dụng.

Trong dự án Android, mã mới có thể viết bằng Kotlin, nhưng nhiều API nền tảng Android, thư viện và SDK lâu đời có nguồn gốc Java. Khả năng tương tác trực tiếp với Java giúp tái sử dụng các API đó; đồng thời, một kiểu trả về từ Java có thể thiếu thông tin về khả năng chứa `null`. Nếu bỏ qua điểm này, ứng dụng vẫn biên dịch thành công nhưng có thể gặp `NullPointerException` khi chạy.

Bài này tập trung vào một kỹ năng có thể áp dụng từ ứng dụng Compose đầu tiên đến các tầng ViewModel, repository, Room, luồng dữ liệu và tác vụ nền WorkManager: **xử lý dữ liệu chưa rõ nullability tại nơi nó đi vào mã Kotlin**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Gọi hàm, constructor, phương thức tĩnh và getter của Java từ Kotlin.
2. Giải thích vì sao Kotlin hiển thị `String!`, `List<String!>!` và các kiểu tương tự khi đọc Java API không có thông tin nullability.
3. Chọn rõ `String?` hay `String` khi nhận kết quả Java; sử dụng `?.`, `?:`, `takeIf` và kiểm tra điều kiện để tránh lỗi khi chạy.
4. Nhận biết rủi ro của `!!`, ép kiểu non-null sớm và tin rằng mọi phần tử trong Java collection đều khác `null`.
5. Viết một adapter/repository Kotlin bao quanh API Java cũ, trả về kết quả được kiểm soát; kiểm thử dữ liệu hợp lệ, thiếu, rỗng và danh sách có phần tử `null`.
6. Giải thích cách `@Nullable` / `@NonNull` và các hệ chú giải tương thích giúp Kotlin hiểu hợp đồng dữ liệu.

**Kiến thức nên có:** cú pháp Kotlin cơ bản, kiểu `String` và `String?`, hàm, class, `if`, collection, khai báo package. Có thể làm bài trong dự án Android Studio dùng Kotlin; ví dụ xử lý dữ liệu không phụ thuộc giao diện Compose.

## 2. Kotlin gọi Java như thế nào?

Kotlin và Java cùng sử dụng hệ sinh thái JVM trên Android; trong một dự án Android, bạn có thể đặt tệp `.java` và `.kt` trong cùng module, cùng package hoặc import qua package khác.

Giả sử thư viện Java cung cấp:

```java
package com.example.interop;

public final class LegacyTextUtils {
    public static String normalizeCode(String value) {
        return value.trim().toUpperCase(java.util.Locale.ROOT);
    }
}
```

Trong Kotlin, bạn gọi phương thức tĩnh bằng tên lớp:

```kotlin
package com.example.interop

val code = LegacyTextUtils.normalizeCode("  ab-12  ")
// code có giá trị "AB-12"
```

Đối với một lớp Java có constructor và phương thức thường:

```java
package com.example.interop;

public final class LegacyCounter {
    private int count;

    public LegacyCounter(int initialValue) {
        count = initialValue;
    }

    public void increment() {
        count++;
    }

    public int getCount() {
        return count;
    }
}
```

Kotlin sử dụng:

```kotlin
val counter = LegacyCounter(2)
counter.increment()
val current = counter.count // 3: cú pháp property từ getCount()
```

Không cần cú pháp `new` của Java. Getter Java `getCount()` có thể được truy cập như property `count` trong Kotlin. Phương thức Java trả về `void` tương ứng với `Unit` khi gọi từ Kotlin. Nhiều Java interface chỉ có một phương thức trừu tượng (SAM) có thể được truyền lambda Kotlin; tuy nhiên, **việc gọi được Java không tự bảo đảm dữ liệu Java trả về là non-null**.

> Chú ý: Ví dụ `LegacyTextUtils.normalizeCode()` chủ động gọi `trim()` trên tham số Java. Vì tham số không có chú giải nullability, Java vẫn có thể nhận `null` và ném exception. Khi bạn kiểm soát được API Java, hãy xác định và khai báo hợp đồng nullability thay vì chỉ dựa vào tên tham số.

## 3. Platform type là gì?

### 3.1. Vấn đề nằm ở hợp đồng Java

Trong Kotlin, kiểu chứa `null` và kiểu không chứa `null` được phân biệt rõ:

```kotlin
val a: String = "Android" // Không được gán null
val b: String? = null     // Có thể null

println(a.length)
println(b?.length)       // Int?; an toàn khi b == null
```

Trong Java, chữ ký sau không cho Kotlin biết kết quả có thể là `null` hay không:

```java
public String findName(String id);
```

Khi không có nullability annotation hay metadata khác, Kotlin coi kiểu tham chiếu trả về là **platform type**, được biểu diễn trong thông báo của compiler/IDE bằng dấu chấm than, ví dụ `String!`. Đây là kiểu linh hoạt ở ranh giới Java:

| Kiểu bạn nhìn thấy | Ý nghĩa khi đọc API Java |
| --- | --- |
| `String!` | Giá trị Java có thể được dùng như `String` hoặc `String?` vì nullability chưa được xác định. |
| `List<String!>!` hoặc dạng hiển thị có `(Mutable)` | Bản thân danh sách và từng phần tử có thể thiếu thông tin nullability; Java collection còn có sự khác biệt về mutability. |
| `Array<(out) String!>!` | Mảng Java có thể không rõ nullability ở cả mảng và phần tử. |
| `Int` | Giá trị từ `int` nguyên thủy Java không thể là `null`. |

**`String!` không phải cú pháp để bạn tự khai báo biến Kotlin.** Ký hiệu này mô tả trạng thái thông tin kiểu tại biên Java/Kotlin. Bạn chủ động chọn `String?` hoặc `String` cho biến Kotlin.

### 3.2. Vì sao vẫn có nguy cơ crash?

Một ví dụ thực tế từ thư viện Java chuẩn là `java.util.Properties.getProperty()`. Nếu không tìm thấy khóa và không có giá trị mặc định, phương thức trả về `null`. Chữ ký Java của nó không mang nullability annotation:

```kotlin
import java.util.Properties

val properties = Properties()
val unsafeName: String = properties.getProperty("user.name")
// Biên dịch được vì kết quả của Java có platform type.
// Khi khóa không tồn tại: có thể phát sinh NullPointerException
// ngay tại phép gán bắt buộc non-null.
```

Nếu không chỉ định kiểu:

```kotlin
val inferred = properties.getProperty("user.name")
println(inferred.length)
// Compiler cho phép truy cập trực tiếp trên platform type;
// khi inferred thực tế null, thao tác này sẽ lỗi lúc chạy.
```

Các trường hợp trên **khác** với việc Kotlin cho phép biến `String` nhận `null` tùy ý. Compiler chấp nhận thao tác vì Java API không đưa ra thông tin đủ mạnh; Kotlin vẫn có thể chèn kiểm tra `null` lúc chạy để bảo vệ biến non-null.

### 3.3. Quy tắc thực hành

Hãy xem kết quả tham chiếu từ Java API **chưa có hợp đồng nullability rõ ràng** như dữ liệu cần xác thực:

```text
Java SDK / Java library / API cũ
                |
                v
      Platform type: T!
                |
       Kiểm tra, chuyển đổi
                |
         +------+------+
         |             |
     Giá trị hợp lệ   Thiếu/sai
         |             |
         v             v
       Kotlin T     Kotlin T? / lỗi có nghĩa /
                    kết quả nghiệp vụ rõ ràng
                |
                v
       Repository / ViewModel / UI
```

Càng nhiều tầng ứng dụng nhận trực tiếp platform type, càng nhiều điểm có thể phát sinh lỗi. Ưu tiên **chuyển đổi một lần tại adapter/repository**.

## 4. Năm cách xử lý platform type an toàn

### 4.1. Cách 1 — Khai báo nullable ngay khi tiếp nhận

```kotlin
val rawName: String? = properties.getProperty("user.name")
val length: Int? = rawName?.length
```

Kể từ đây, Kotlin buộc bạn xét trường hợp `null` trước khi sử dụng kết quả như một chuỗi chắc chắn tồn tại. Đây là lựa chọn mặc định hợp lý khi tài liệu Java không đảm bảo dữ liệu trả về.

### 4.2. Cách 2 — Dùng safe-call, Elvis và chuẩn hóa

```kotlin
fun displayNameFrom(properties: Properties): String {
    val rawName: String? = properties.getProperty("user.name")
    return rawName
        ?.trim()
        ?.takeIf { it.isNotEmpty() }
        ?: "Khách"
}
```

- `?.` chỉ thực hiện thao tác khi đối tượng khác `null`.
- `takeIf { ... }` trả về đối tượng khi điều kiện đúng, ngược lại trả về `null`.
- `?:` cung cấp giá trị thay thế khi vế trái là `null`.

**Chỉ đặt giá trị mặc định khi nghiệp vụ cho phép.** Tên hiển thị có thể thay bằng “Khách”, nhưng token đăng nhập, số tiền hay định danh quan trọng không nên nhận mặc định giả để che lỗi dữ liệu.

### 4.3. Cách 3 — Thoát sớm với lỗi hoặc kết quả rõ ràng

```kotlin
fun requireEndpoint(properties: Properties): String {
    val raw: String? = properties.getProperty("service.endpoint")
    val endpoint = raw?.trim()
        ?.takeIf { it.startsWith("https://") && it.length > "https://".length }
        ?: error("Thiếu hoặc sai cấu hình service.endpoint")

    return endpoint
}
```

`error(...)` cố ý ném `IllegalStateException` cho tình huống vi phạm cấu hình bắt buộc. Đây là cách hợp lý ở nơi dữ liệu *phải* tồn tại và việc chạy tiếp có thể gây tác hại. Với dữ liệu người dùng có thể thiếu bình thường, nên trả về `null`, `Result` hoặc kiểu kết quả nghiệp vụ thay vì ném exception không cần thiết.

### 4.4. Cách 4 — Xác thực trước khi truyền ngược sang Java

Java không chú giải nullability có thể tiếp nhận giá trị `null` dù cách xử lý thực tế không hỗ trợ. Thay vì truyền trực tiếp giá trị chưa kiểm tra:

```kotlin
fun incrementSafely(counter: LegacyCounter, amountText: String?) {
    val amount = amountText?.toIntOrNull() ?: return
    if (amount < 0) return

    repeat(amount) { counter.increment() }
}
```

Ví dụ minh họa việc kiểm tra cả **nullability** lẫn **điều kiện hợp lệ** trước khi dùng Java API. Với SDK thật, hãy dựa trên hợp đồng của từng phương thức.

### 4.5. Cách 5 — Chỉ dùng `!!` khi đã chứng minh bất biến

```kotlin
val name: String? = properties.getProperty("user.name")
val riskyLength = name!!.length
// Nếu name == null, sẽ ném NullPointerException.
```

`!!` không sửa nguồn dữ liệu và không tạo giá trị hợp lệ. Trong phần lớn code tích hợp Java, nó chỉ dời rủi ro từ lúc biên dịch sang lúc chạy. Khi một giá trị thực sự bắt buộc phải tồn tại, `requireNotNull(value) { ... }` hay `checkNotNull(value) { ... }` có thể diễn đạt nguyên nhân rõ hơn; nhưng vẫn là cách **ném lỗi**, không phù hợp để thay thế nhánh xử lý thiếu dữ liệu thông thường.

## 5. Bài thực hành xuyên suốt: Gọi Java SDK cũ trong ứng dụng Android

**Tình huống:** Một ứng dụng Kotlin + Jetpack Compose đang sử dụng thư viện Java cũ để đọc thông tin liên hệ. API Java không khai báo `@Nullable` / `@NonNull`. Trong thực tế, nó có thể trả về `null` nếu không tìm thấy ID, trả chuỗi chỉ có khoảng trắng, hoặc trả một `List<String>` chứa phần tử `null`. Bạn cần tạo một lớp Kotlin để UI/ViewModel luôn nhận dữ liệu có quy tắc rõ.

Trong dự án Android Studio, đặt hai tệp nguồn cùng package `com.example.interop`. Đường dẫn gợi ý là `app/src/main/java/com/example/interop/`; trong Android Studio, package cũng có thể được hiển thị dưới chế độ xem **Android**.

### 5.1. API Java chưa chú giải nullability

Tạo tệp **`LegacyContactApi.java`**:

```java
package com.example.interop;

import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class LegacyContactApi {
    private final Map<String, String> names = new HashMap<>();

    public LegacyContactApi() {
        names.put("u01", "  Lan  ");
        names.put("u02", "   ");
    }

    public String findDisplayName(String id) {
        // Map.get() trả về null nếu ID không tồn tại.
        return names.get(id);
    }

    public List<String> findAliases(String id) {
        if ("u01".equals(id)) {
            // Java List<String> vẫn có thể chứa phần tử null.
            return Arrays.asList("  Lani  ", null, " ", "L. ");
        }
        return null;
    }
}
```

Những trường hợp cố ý tạo trong ví dụ:

| Lời gọi Java | Dữ liệu thực tế | Rủi ro nếu Kotlin tin kết quả luôn non-null |
| --- | --- | --- |
| `findDisplayName("u01")` | `"  Lan  "` | Tên có khoảng trắng cần chuẩn hóa. |
| `findDisplayName("u02")` | `"   "` | Không `null` nhưng không phải tên hợp lệ. |
| `findDisplayName("u99")` | `null` | `.length`/`.trim()` hoặc phép gán non-null có thể ném lỗi. |
| `findAliases("u01")` | Danh sách có `null` và chuỗi rỗng | Lặp rồi gọi `trim()` trên phần tử `null` sẽ lỗi. |
| `findAliases("u99")` | `null` | Lặp trực tiếp trên danh sách sẽ lỗi. |

Không cần thay đổi Java SDK thật để làm được bước tiếp theo: Kotlin có thể thêm một **lớp chuyển đổi an toàn**.

### 5.2. Định nghĩa hợp đồng Kotlin cho phần còn lại của ứng dụng

Tạo tệp **`ContactRepository.kt`**:

```kotlin
package com.example.interop

sealed interface ContactLookup {
    data class Found(val displayName: String) : ContactLookup
    object Missing : ContactLookup
}

class ContactRepository(
    private val legacyApi: LegacyContactApi
) {
    fun findContactName(id: String): ContactLookup {
        if (id.isBlank()) return ContactLookup.Missing

        // Chủ động nhận String? thay vì để String! lan ra ngoài.
        val rawName: String? = legacyApi.findDisplayName(id)
        val cleanName = rawName
            ?.trim()
            ?.takeIf { it.isNotEmpty() }
            ?: return ContactLookup.Missing

        return ContactLookup.Found(cleanName)
    }

    fun findAliases(id: String): List<String> {
        if (id.isBlank()) return emptyList()

        // Nullability cần được xét ở CẢ danh sách và phần tử.
        val rawAliases: List<String?>? = legacyApi.findAliases(id)

        return rawAliases
            .orEmpty()
            .mapNotNull { value ->
                value?.trim()?.takeIf { it.isNotEmpty() }
            }
            .distinct()
    }
}
```

Ở lớp này có ba cam kết rõ ràng:

1. `findContactName()` không trả `String!` cho ViewModel: nó trả **`Found` với chuỗi đã chuẩn hóa** hoặc **`Missing`**.
2. `findAliases()` luôn trả `List<String>`, không chứa phần tử `null` hay chuỗi chỉ toàn khoảng trắng.
3. UI không cần biết API Java có thể trả danh sách `null` hoặc chứa phần tử `null`.

Về mặt dữ liệu, `.orEmpty()` biến danh sách `null` thành danh sách rỗng; `mapNotNull` loại phần tử không hợp lệ sau chuẩn hóa; `distinct()` loại trùng. Chúng tạo một danh sách Kotlin mới nên không đưa trực tiếp collection Java có thể bị thay đổi ra ngoài lớp adapter.

**Lưu ý nghiệp vụ:** Quy tắc “không tìm thấy hoặc tên rỗng đều là Missing” là quyết định cho bài thực hành này. Trong sản phẩm thật, có thể cần tách `NotFound`, `InvalidData`, `PermissionDenied` và `Failure` thành các trạng thái riêng; đừng gộp lỗi hệ thống thành “không có dữ liệu” một cách tùy tiện.

### 5.3. Gọi repository từ mã Kotlin

```kotlin
val repository = ContactRepository(LegacyContactApi())

when (val contact = repository.findContactName("u01")) {
    is ContactLookup.Found -> println(contact.displayName) // "Lan"
    ContactLookup.Missing -> println("Không tìm thấy")
}

println(repository.findAliases("u01")) // [Lani, L.]
println(repository.findAliases("u99")) // []
```

Đây là các đoạn lời gọi minh họa, có thể đặt trong một hàm thử nghiệm hoặc test; không đặt tùy ý trực tiếp ở vị trí không cho phép biểu thức của tệp Kotlin. Khi dùng trong Compose, truyền giá trị đã chuẩn hóa vào state của ViewModel và hiển thị trong composable tương ứng.

### 5.4. Kiểm thử bằng local unit test

Nếu dự án Android đã có phụ thuộc **JUnit 4** trong `testImplementation` (cấu hình phổ biến của mẫu dự án), tạo tệp **`app/src/test/java/com/example/interop/ContactRepositoryTest.kt`**:

```kotlin
package com.example.interop

import org.junit.Assert.assertEquals
import org.junit.Test

class ContactRepositoryTest {
    private val repository = ContactRepository(LegacyContactApi())

    @Test
    fun foundNameIsTrimmed() {
        assertEquals(
            ContactLookup.Found("Lan"),
            repository.findContactName("u01")
        )
    }

    @Test
    fun missingAndBlankNamesAreHandled() {
        assertEquals(ContactLookup.Missing, repository.findContactName("u02"))
        assertEquals(ContactLookup.Missing, repository.findContactName("u99"))
        assertEquals(ContactLookup.Missing, repository.findContactName("  "))
    }

    @Test
    fun nullElementsAndBlankAliasesAreFiltered() {
        assertEquals(
            listOf("Lani", "L."),
            repository.findAliases("u01")
        )
        assertEquals(emptyList<String>(), repository.findAliases("u99"))
    }
}
```

Chạy test qua thao tác **Run** cạnh class/hàm test trong Android Studio hoặc dùng `./gradlew testDebugUnitTest` (macOS/Linux) hay `.\gradlew.bat testDebugUnitTest` (Windows) từ thư mục gốc dự án có variant `debug`. Nếu dự án chưa có JUnit 4, bổ sung dependency theo phiên bản phù hợp với cấu hình Gradle hiện có trước khi chạy.

**Dự kiến:** cả ba test đều thành công. Điểm quan trọng không phải số lượng test, mà là đã kiểm tra đúng các trường hợp Java trả về không như giả định “luôn khác null”.

## 6. Cải thiện từ phía Java: Nullability annotations

Nếu bạn quản lý mã Java, hãy mô tả rõ hợp đồng để Kotlin compiler giúp người gọi. Trong dự án Android dùng thư viện `androidx.annotation` phù hợp, có thể khai báo:

```java
package com.example.interop;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;

public interface ContactApi {
    @Nullable
    String findDisplayName(@NonNull String id);

    @NonNull
    String requiredLabel(@NonNull String id);
}
```

Kotlin khi sử dụng Java API với chú giải được hỗ trợ sẽ hiểu ý nghĩa tương đương:

| Khai báo trong Java | Cách Kotlin hiểu về nullability | Hệ quả đối với người gọi |
| --- | --- | --- |
| `String findName()` không chú giải | `String!` | Có thể truy cập trực tiếp nhưng rủi ro nếu dữ liệu `null`. |
| `@Nullable String findName()` | `String?` | Phải xử lý `null` trước khi dùng như `String`. |
| `@NonNull String requiredLabel()` | `String` | Compiler tin hợp đồng non-null và chặn nhiều cách dùng sai. |
| `@NonNull String id` cho tham số | Tham số Kotlin tương ứng là `String` | Kotlin không nên truyền `null` cho phương thức đó. |

Hệ chú giải nullability được Kotlin hỗ trợ còn có **JetBrains annotations**, **JSpecify** và những hệ khác. Với JSpecify, `@NullMarked` có thể đặt mặc định non-null trong một phạm vi và `@Nullable` chỉ rõ ngoại lệ. Mức độ kiểm tra và cảnh báo có thể phụ thuộc hệ chú giải, phiên bản Kotlin, trạng thái migration và cấu hình compiler.

**Chú giải phải đúng với hành vi thực tế.** Nếu khai báo `@NonNull` nhưng Java vẫn trả `null`, annotation không sửa được dữ liệu và runtime vẫn có thể gặp exception. Với API Java từ bên thứ ba không thể chỉnh sửa, lớp adapter Kotlin ở mục 5 vẫn cần thiết.

### 6.1. Đừng quên nullability của phần tử generic

Ví dụ chữ ký Java:

```java
public List<String> findAliases(String id);
```

Chữ ký trên không khẳng định:

- bản thân danh sách không `null`;
- phần tử của danh sách không `null`;
- danh sách sẽ không thay đổi sau khi trả về.

Ngay cả khi API đánh dấu phương thức trả về `@NonNull List<String>`, điều đó chủ yếu ràng buộc **đối tượng danh sách**, chưa chắc ràng buộc **mỗi phần tử**. Để khai báo nullability của type argument, cần annotation hỗ trợ `TYPE_USE` và bộ công cụ hiểu được annotation ấy, ví dụ cách tiếp cận:

```java
// Mô tả ý tưởng: phụ thuộc vào loại annotation hỗ trợ TYPE_USE.
public List<@Nullable String> aliases();
```

Trong bài thực hành, việc gán trực tiếp vào `List<String?>?` là cách nhất quán để xử lý cả hai tầng chưa rõ nullability mà không đòi chỉnh sửa chữ ký Java.

## 7. Những bẫy phổ biến ngoài `String!`

### 7.1. Java collection vừa linh hoạt về nullability, vừa khác về mutability

Java `List<String>` có thể được Kotlin nhìn như kiểu collection linh hoạt giữa `List` và `MutableList`. `List` trong Kotlin là **giao diện chỉ đọc**, không phải cam kết bất biến của đối tượng gốc. Java SDK có thể giữ và sửa đối tượng đó ở nơi khác.

Ví dụ thích hợp cho adapter:

```kotlin
fun normalizedNames(javaNames: List<String?>?): List<String> {
    return javaNames.orEmpty().mapNotNull { value ->
        value?.trim()?.takeIf { it.isNotEmpty() }
    }
}
```

Khi trực tiếp nhận dữ liệu từ Java, dùng kiểu Kotlin `List<String?>?` nếu cả đối tượng danh sách và phần tử có thể là `null`. Không ép một collection Java chưa kiểm tra sang `MutableList<String>`. Một bước `toList()` hoặc các phép `map` tạo snapshot hữu ích khi muốn giảm phụ thuộc vào đối tượng collection gốc.

### 7.2. Java boxed types cũng có thể thiếu nullability

Java phân biệt `int` (primitive, không `null`) và `Integer` (object, có thể `null`). Kotlin ánh xạ `int` thành `Int`; kết quả Java `Integer` không có chú giải vẫn cần được xem xét nullability theo vị trí sử dụng.

```java
public Integer findScore(String id) {
    return null;
}
```

```kotlin
val score: Int? = legacyApi.findScore("u99")
val visibleScore = score?.toString() ?: "Chưa có điểm"
```

Đoạn trên minh họa phương thức khác của một API Java nếu có `findScore`; không phải phương thức của `LegacyContactApi` ở mục 5. Với dữ liệu tính toán, phải phân biệt rõ “không có điểm” và điểm bằng `0`.

### 7.3. Callback Java và giá trị trả về bất đồng bộ

Trong thư viện Java dùng callback, dữ liệu truyền tới lambda cũng có thể thiếu chú giải:

```java
public interface NameCallback {
    void onResult(String name);
}
```

Khi tạo adapter Kotlin, hãy kiểm tra ngay trong callback:

```kotlin
fun handleName(rawName: String?) {
    val label = rawName?.trim()?.takeIf { it.isNotEmpty() }
        ?: "Chưa có tên"
    println(label)
}
```

Nếu một API Java thực có phương thức nhận `NameCallback`, Kotlin thường có thể chuyển lambda thành triển khai của SAM interface. Dù chuyển đổi cú pháp gọn, **lambda vẫn cần xử lý `null`** khi hợp đồng callback không rõ. Trường hợp callback có thể được gọi từ thread nền cần thêm cơ chế chuyển về luồng phù hợp trước khi cập nhật trạng thái UI.

### 7.4. Ngoại lệ và đồng thời

Java có checked exceptions nhưng Kotlin không bắt buộc người gọi khai báo hoặc bắt chúng khi biên dịch. Vì thế, khi gọi SDK Java có khả năng lỗi mạng, file, parse hay bảo mật, phải đọc hợp đồng để bắt đúng ngoại lệ cần thiết. **Không** dùng `catch (Exception)` quanh mọi lời gọi như cách chung để che lỗi nullability.

Tương tự, đọc xong dữ liệu Java rồi kiểm tra `null` không đồng nghĩa an toàn trước thay đổi đồng thời của toàn bộ đối tượng. Nếu SDK trả collection có thể bị sửa từ thread khác, hãy thực hiện snapshot theo hợp đồng thư viện hoặc dùng cơ chế đồng bộ thích hợp.

## 8. Đưa kỹ thuật này vào kiến trúc ứng dụng Android

Trong ứng dụng Android dùng Kotlin, Jetpack Compose, ViewModel, luồng dữ liệu và Room, một cách tổ chức dễ kiểm soát là:

```text
        Java SDK / Android Java API
                    |
                    v
        Adapter: chuyển platform type
           - kiểm tra null
           - chuẩn hóa dữ liệu
           - xử lý lỗi hợp lệ
                    |
                    v
          Repository (Kotlin)
                    |
                    v
    ViewModel -> StateFlow / UI state
                    |
                    v
             Jetpack Compose
```

Ví dụ ViewModel cần hiển thị tên liên hệ có thể nhận `ContactLookup.Found` hoặc `ContactLookup.Missing`, rồi chuyển sang trạng thái hiển thị. Composable không phải tự gọi `legacyApi.findDisplayName(id)!!` khi render.

Nếu sau này repository lưu tên vào **Room**, nên bảo đảm dữ liệu đã được chuẩn hóa theo quy tắc của entity trước khi ghi. Nếu dữ liệu đồng bộ khi **mất mạng** hoặc xử lý trong **WorkManager**, phải phân biệt trường hợp Java API trả `null` vì không có bản ghi với lỗi kết nối hay lỗi thực thi để quyết định có retry hay không. Chỉ một kiểm tra `?: emptyList()` sẽ không đủ để phân loại những trạng thái nghiệp vụ đó.

Đây là điểm nối giữa bài Kotlin thực hành và phần xây dựng ứng dụng Android: xử lý biên dữ liệu cho phép ViewModel, UI, database và công việc nền dựa trên hợp đồng Kotlin rõ ràng, thay vì mang giả định mơ hồ của Java đi qua nhiều lớp.

## 9. Bảng quyết định khi gặp giá trị từ Java

| Tình huống | Nên làm | Cần tránh |
| --- | --- | --- |
| Java trả `String!`; chưa rõ có `null` không | Nhận vào `String?`; kiểm tra và chuẩn hóa. | Gán thẳng `String` hoặc dùng `!!` theo thói quen. |
| Giá trị thiếu là điều bình thường | Trả `null`, `Missing` hoặc trạng thái nghiệp vụ. | Ném exception khiến UI crash. |
| Giá trị bắt buộc là bất biến của hệ thống | Xác thực; nếu thiếu, ném lỗi có ngữ cảnh hoặc trả loại lỗi rõ. | Tạo giá trị mặc định giả làm dữ liệu hợp lệ. |
| Java trả `List<T>!` | Xét cả collection và từng phần tử; lọc/đổi thành kiểu Kotlin. | Tin rằng mọi phần tử đều non-null. |
| Java API có `@Nullable` / `@NonNull` | Đọc hợp đồng và để compiler hỗ trợ. | Nghĩ annotation tự đảm bảo Java runtime không thể vi phạm. |
| Java SDK trả dữ liệu cho ViewModel | Chuyển thành DTO/kết quả Kotlin trong repository/adapter. | Truyền platform type thẳng đến Composable. |
| Java API có callback / lỗi mạng | Xác thực dữ liệu callback; phân biệt lỗi và trạng thái vắng mặt. | Coi mọi `null` như danh sách rỗng. |

## 10. Bài tập tự thực hiện

**Bối cảnh:** Bạn nhận thêm một API Java trả địa chỉ email phụ của liên hệ:

```java
// Bổ sung vào LegacyContactApi.java cho bài tập.
public String findBackupEmail(String id) {
    if ("u01".equals(id)) return "  Lan@Example.COM  ";
    if ("u02".equals(id)) return "not-an-email";
    return null;
}
```

**Yêu cầu:**

1. Viết hàm `findBackupEmail(id: String): String?` trong `ContactRepository`.
2. Nhận kết quả Java bằng biến nullable; loại khoảng trắng đầu/cuối, chuyển tên miền và email về chữ thường theo quy tắc của bài thực hành.
3. Trả `null` nếu ID rỗng, Java trả `null` hoặc chuỗi không phù hợp quy tắc đơn giản “có đúng một dấu `@`, có phần trước và sau dấu `@` và phần sau chứa dấu chấm ở vị trí hợp lệ”.
4. Thêm test cho `u01`, `u02`, `u99`, chuỗi ID rỗng.
5. Giải thích vì sao kiểm tra chuỗi bằng các điều kiện trên **không thay thế** xác thực email đầy đủ hoặc xác minh quyền sở hữu email trong hệ thống thật.

**Tự đối chiếu sau khi làm:**

- `u01` → `"lan@example.com"`;
- `u02` → `null`;
- `u99` → `null`;
- ID rỗng/trắng → `null`.

Hướng xử lý có thể là:

```kotlin
fun findBackupEmail(id: String): String? {
    if (id.isBlank()) return null

    val raw: String? = legacyApi.findBackupEmail(id)
    val email = raw?.trim()?.lowercase() ?: return null
    val pieces = email.split('@')

    if (pieces.size != 2 || pieces.any { it.isBlank() }) return null

    val domain = pieces[1]
    val dot = domain.lastIndexOf('.')
    if (dot <= 0 || dot == domain.lastIndex) return null

    return email
}
```

Đây là lời giải tham khảo cho **quy tắc bài tập**. Nó chưa kiểm tra tất cả cú pháp email theo tiêu chuẩn và có thể bỏ sót nhiều trường hợp thực tế; không dùng nguyên xi làm bộ xác thực email cấp sản phẩm.

## 11. Câu hỏi tự kiểm tra

**1. `String!` có nghĩa là chuỗi chắc chắn khác `null` không?**  
Không. Nó biểu thị Kotlin chưa biết chắc nullability của khai báo Java. Nếu Java trả `null`, thao tác không kiểm tra có thể gây lỗi runtime.

**2. Vì sao `val name: String = javaApi.findName()` có thể biên dịch nhưng vẫn crash?**  
Giá trị có platform type được phép gán sang `String`; nếu Java thực tế trả `null`, Kotlin có thể phát hiện lỗi bằng kiểm tra runtime tại chỗ gán hoặc khi dùng.

**3. `@Nullable` cho `List<String>` đã đủ đảm bảo từng phần tử có thể `null` đúng nghĩa chưa?**  
Chưa. Cần phân biệt nullability của **danh sách** và **type argument**. Muốn diễn đạt chính xác phần tử có thể `null`, dùng chú giải tương thích `TYPE_USE` khi công cụ hỗ trợ.

**4. Dùng `?: ""` với mọi dữ liệu Java có phải là an toàn nhất?**  
Không. Nó có thể che lỗi hoặc làm lẫn lộn “thiếu” và “hợp lệ nhưng rỗng”. Chọn giá trị mặc định dựa vào nghiệp vụ.

**5. Có thể bỏ qua Java nullability khi đã dùng Kotlin/Compose không?**  
Không. Compose và ViewModel vẫn có thể nhận dữ liệu từ Java SDK, Android API hoặc thư viện Java. Cần xử lý ở nơi dữ liệu đi vào Kotlin và đưa trạng thái đã xác thực đến UI.

**6. `List` của Kotlin có luôn bất biến khi nhận từ Java không?**  
Không. Giao diện `List` là chỉ đọc từ Kotlin; đối tượng Java gốc có thể vẫn được sửa. Cần tạo bản sao/giá trị chuẩn hóa khi hợp đồng dữ liệu yêu cầu.

## 12. Tài liệu tham khảo

- [Kotlin: Calling Java from Kotlin](https://kotlinlang.org/docs/java-interop.html) — cách gọi Java, platform types, quy tắc `String!` và collection, nullability annotations.
- [Kotlin: Nullability in Java and Kotlin](https://kotlinlang.org/docs/java-to-kotlin-nullability-guide.html) — so sánh hệ kiểu nullable và cách xử lý an toàn.
- [Android Developers: Kotlin–Java interop guide](https://developer.android.com/kotlin/interop) — thực hành thiết kế API Java để Kotlin sử dụng dễ và an toàn hơn.
- [Android Developers: Improve code inspection with annotations](https://developer.android.com/studio/write/annotations) — ý nghĩa của `@Nullable` và `@NonNull` trong Java.
- [Android Developers: Kotlin on Android FAQ](https://developer.android.com/kotlin/faq.html) — sử dụng chung Java và Kotlin trong dự án Android.

**Kết quả cần nhớ:** Kotlin gọi Java trực tiếp, nhưng ranh giới Java–Kotlin có thể để lọt kiểu thiếu thông tin về `null`. Chuyển platform type thành kiểu và trạng thái Kotlin rõ ràng tại adapter/repository, kiểm tra cả phần tử collection và áp dụng chú giải nullability khi quản lý Java API để giảm lỗi khi chạy.
