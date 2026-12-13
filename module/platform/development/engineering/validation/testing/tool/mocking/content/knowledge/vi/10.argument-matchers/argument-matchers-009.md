# Đối sánh collection, mảng và varargs theo phiên bản Mockito

## 1. Vì sao ba loại tham số này dễ khiến test sai?

Trong unit test Java, Mockito dùng **argument matcher** để quyết định lời gọi nào được *stub* bằng `when(...).thenReturn(...)` hoặc được xác minh bằng `verify(...)`. Với tham số đơn giản như `String` hoặc `int`, ý định thường rõ ràng. Nhưng với **collection**, **mảng** và **varargs** (`String... values`), cùng một câu “khớp bất kỳ” có thể mang ba ý nghĩa khác nhau:

- **Khớp loại container:** Bất kỳ `List` không-null nào đều được chấp nhận, không kiểm tra phần tử.
- **Khớp nội dung container:** Danh sách/mảng phải chứa các giá trị đúng hợp đồng.
- **Khớp cấu trúc lời gọi varargs:** Có thể phải phân biệt **0**, **1**, **2** phần tử hoặc **cả mảng** độ dài tùy ý.

Đặc biệt, **Mockito 5.0 đã thay đổi cơ chế đối sánh varargs** so với các phiên bản cũ. Nếu sao chép test dùng `any()` từ Mockito 4 sang Mockito 5 mà không xem lại kỳ vọng, test có thể thay đổi ý nghĩa dù vẫn biên dịch được.

Mục tiêu sau bài học:

1. Chọn giữa `anyList()`, `anySet()`, `anyMap()`, `eq(...)` và `argThat(...)` theo mức độ cần kiểm tra.
2. Đối sánh mảng nguyên thủy hoặc mảng object bằng `aryEq(...)`, và biết khi nào dùng `ArgumentCaptor` để kiểm tra nội dung.
3. Phân biệt match **một phần tử varargs** và **toàn bộ mảng varargs** trong Mockito 5.
4. Nhận diện chênh lệch Mockito 4/5, tính chất nullable và các lỗi `InvalidUseOfMatchersException`, mismatch hoặc test quá dễ vỡ.

Ví dụ dưới đây dùng **Java 17, JUnit Jupiter và Mockito 5.x**; cú pháp được minh họa theo Mockito 5, không mặc định áp dụng nguyên xi cho Mockito 4 hoặc cũ hơn. Dự án cần có `mockito-core`, `mockito-junit-jupiter` và JUnit Jupiter trong test classpath.

## 2. Hai câu hỏi trước khi chọn matcher

Trước mỗi `when(...)` hoặc `verify(...)`, hãy hỏi:

1. **Tham số nào thuộc hợp đồng nghiệp vụ?** Nếu người nhận hoặc thứ tự item quan trọng, đừng bỏ qua bằng `anyList()`.
2. **Dữ liệu đó được truyền bằng kiểu Java nào?** `List<String>` khác với `String[]`; `String...` được Java biểu diễn bằng mảng nhưng có cú pháp lời gọi và cơ chế đối sánh đặc biệt.

| Kiểu tham số | Muốn kiểm tra kiểu/không-null | Muốn kiểm tra nội dung |
| --- | --- | --- |
| `List<String>` | `anyList()` | `eq(List.of(...))`, `argThat(...)` hoặc captor |
| `Set<String>` | `anySet()` | `eq(Set.of(...))` hoặc `argThat(...)` |
| `Map<String, Integer>` | `anyMap()` | `eq(Map.of(...))` hoặc `argThat(...)` |
| `byte[]` | `any(byte[].class)` | `aryEq(new byte[]{...})` hoặc captor + `assertArrayEquals` |
| `String...` ở Mockito 5 | `any(String[].class)` cho cả mảng | Các matcher theo từng phần tử, hoặc array captor |

**Lưu ý:** `anyList()` chỉ chứng minh tham số là danh sách không-null. Nó **không** bảo đảm danh sách không rỗng, đúng email, đúng thứ tự hoặc đúng kích thước.

## 3. Collection: khớp kiểu, bằng giá trị hay điều kiện riêng?

### 3.1. Các matcher collection và quy tắc null

Mockito cung cấp các matcher thông dụng:

```java
anyList()
anySet()
anyMap()
anyCollection()
anyIterable()
```

Trong Mockito hiện đại, chúng match các collection/iterable **không-null** với kiểu tương ứng; muốn kiểm tra `null` thì dùng `isNull()`, còn muốn chấp nhận cả `null` lẫn giá trị đúng kiểu thì cân nhắc `nullable(List.class)` khi phù hợp với chữ ký.

Ví dụ giả sử có interface:

```java
interface RecipientRepository {
    long countActive(java.util.List<String> emails);
}
```

Có thể stub tất cả danh sách không-null:

```java
RecipientRepository repository = mock(RecipientRepository.class);
when(repository.countActive(anyList())).thenReturn(2L);
```

Điều đó **không kiểm tra nội dung email**. Nếu nghiệp vụ chỉ quan tâm kết quả tổng hợp của SUT và các giá trị email không liên quan tới nhánh đang xét, matcher rộng có thể hợp lý. Nếu việc truyền **đúng hai người nhận** là điều kiện quan trọng, nó quá rộng.

Các API legacy như `anyListOf(String.class)`, `anySetOf(...)` và `anyMapOf(...)` từng được dùng để hỗ trợ generic trên các phiên bản cũ, nhưng đã bị deprecate rồi loại bỏ khỏi API mới. Với Java hiện đại và Mockito 5, ưu tiên `anyList()`, `anySet()`, `anyMap()` thay vì sao chép ví dụ cũ.

### 3.2. `eq(...)` để kiểm tra toàn bộ collection

Với những collection có `equals` theo giá trị như các triển khai thông thường của `List`, `Set` và `Map`:

```java
verify(gateway).sendRecipients(
        eq("CMP-1"),
        eq(List.of("lan@example.test", "minh@example.test"))
);
```

- `List.equals` xét **thứ tự phần tử**; đảo `lan` và `minh` sẽ không khớp.
- `Set.equals` so sánh thành viên mà không yêu cầu thứ tự duyệt.
- `Map.equals` so sánh các ánh xạ khóa → giá trị, không phụ thuộc thứ tự duyệt.

Những tính chất đó đến từ Java, không phải một phép so sánh bí mật của Mockito. Chọn kiểu collection theo hợp đồng: nếu thứ tự người nhận không quan trọng thì dùng `Set` hoặc một assertion không phụ thuộc thứ tự, thay vì yêu cầu `List` phải trùng từng vị trí.

Nếu test dùng `eq(...)` trong một lời gọi có nhiều tham số, **mọi tham số của lời gọi đó cũng phải được cung cấp bằng matcher** (`eq(...)`, `any...()`, `isNull()`, v.v.). Ví dụ sai và đúng:

```java
// SAI: vừa dùng matcher vừa dùng chuỗi literal cho hai tham số.
verify(gateway).sendRecipients("CMP-1", anyList());

// ĐÚNG: tất cả tham số đều biểu diễn bằng matcher.
verify(gateway).sendRecipients(eq("CMP-1"), anyList());
```

Mockito báo `InvalidUseOfMatchersException` cho cách dùng trộn matcher/literal như trên. **Giá trị trả về từ matcher là placeholder**, không phải một biến dữ liệu để lưu và tái sử dụng ngoài `when`/`verify`.

### 3.3. `argThat(...)` khi chỉ một tính chất là quan trọng

Giả sử yêu cầu là **danh sách người nhận không được rỗng và phải chứa người phụ trách**, nhưng được phép có thêm người khác:

```java
verify(gateway).sendRecipients(
        eq("CMP-1"),
        argThat((List<String> recipients) ->
                recipients != null
                        && !recipients.isEmpty()
                        && recipients.contains("lan@example.test"))
);
```

Đừng dùng `argThat(list -> list.size() == 2)` nếu danh sách có thể `null` trong đường chạy hoặc API chấp nhận `null`; matcher nên xử lý null an toàn. Ngoài ra, điều kiện kiểm tra chỉ nên dựa vào dữ liệu, **không tạo side effect** hoặc tự dùng assertion bên trong matcher. Với một object phức tạp cần nhiều assertion có thông báo dễ đọc, dùng `ArgumentCaptor` sau lời gọi thường phù hợp hơn.

## 4. Mảng Java: kiểm tra kiểu hay kiểm tra từng phần tử

Mảng có quy tắc so sánh khác với các collection. Trong Java, một `byte[]` hoặc `String[]` không tự cung cấp `equals` theo nội dung như `List`. Để diễn đạt rõ yêu cầu **mảng có cùng giá trị theo phần tử**, Mockito cung cấp `AdditionalMatchers.aryEq(...)`.

```java
import static org.mockito.AdditionalMatchers.aryEq;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

// Mảng checksum phải có chính xác hai byte như hợp đồng.
verify(gateway).sendChecksum(
        eq("CMP-1"),
        aryEq(new byte[] {1, 2}));

// Chỉ biết đây là mảng byte không-null, không ràng buộc nội dung.
verify(gateway).sendChecksum(
        eq("CMP-1"),
        any(byte[].class));
```

`aryEq` có overload cho mảng primitive và mảng object. Nó giúp test diễn đạt **nội dung** thay vì vô tình so sánh danh tính của hai object mảng. Đối với trường hợp **đúng cùng instance**, `same(originalArray)` lại có ý nghĩa khác: kiểm tra danh tính, thường quá chặt nếu SUT được phép sao chép dữ liệu bảo vệ trạng thái.

Ta cũng có thể dùng điều kiện cục bộ:

```java
verify(gateway).sendChecksum(
        eq("CMP-1"),
        argThat((byte[] bytes) ->
                bytes != null && bytes.length == 2 && bytes[0] == 1));
```

Matcher này chỉ kiểm tra độ dài và byte đầu tiên; nó **không** bảo đảm byte thứ hai đúng. Nếu yêu cầu kiểm tra toàn bộ dữ liệu, dùng `aryEq` hoặc `ArgumentCaptor<byte[]>` cùng `assertArrayEquals` sẽ rõ ràng hơn.

Đừng nhầm ba cách làm:

| Cách viết | Điều được bảo đảm |
| --- | --- |
| `any(byte[].class)` | Là mảng `byte[]` không-null, bất kỳ kích thước/nội dung nào |
| `aryEq(new byte[]{1, 2})` | Nội dung mảng phải trùng theo phần tử |
| `same(bytes)` | Phải chính là **cùng object mảng** |

## 5. Varargs thực sự là mảng, nhưng có hai cách match

Ở mức Java, khai báo:

```java
void sendLabels(String campaignId, String... labels);
```

có tham số cuối là mảng `String[]`. Caller có thể gọi:

```java
gateway.sendLabels("CMP-1");                     // 0 nhãn
gateway.sendLabels("CMP-1", "daily");            // 1 nhãn
gateway.sendLabels("CMP-1", "daily", "vn");      // 2 nhãn
gateway.sendLabels("CMP-1", new String[]{"daily", "vn"}); // truyền cả mảng
```

Trong Mockito, ta cần phân biệt **matcher cho từng phần tử** và **matcher cho toàn bộ tham số mảng**. Đây là điểm thay đổi quan trọng của **Mockito 5.0**.

### 5.1. Bảng matcher varargs trong Mockito 5

Giả sử `gateway.sendLabels("CMP-1", ...)` chỉ xảy ra một lần trong từng test và import các matcher tương ứng:

| Ý định xác minh | Mockito 5 |
| --- | --- |
| **Không có** phần tử varargs | `verify(gateway).sendLabels(eq("CMP-1"));` |
| **Chính xác một** phần tử, không-null | `verify(gateway).sendLabels(eq("CMP-1"), any(String.class));` |
| **Chính xác hai** phần tử, không-null | `verify(gateway).sendLabels(eq("CMP-1"), any(String.class), any(String.class));` |
| **Cả mảng**, số phần tử bất kỳ (0, 1, 2, ...), không-null | `verify(gateway).sendLabels(eq("CMP-1"), any(String[].class));` |
| **Hai giá trị cụ thể theo đúng thứ tự** | `verify(gateway).sendLabels(eq("CMP-1"), eq("daily"), eq("vn"));` |

Với Mockito 5, `any()` tại vị trí phần tử varargs **không còn có nghĩa bao trùm mọi số phần tử** như cách xử lý cũ. Khi cần một phần tử, `any(String.class)` rõ ý định và bảo đảm phần tử không-null. Khi cần toàn bộ mảng, `any(String[].class)` nói rõ mình muốn match ở **mức mảng**.

Với đoạn Java `sendLabels("CMP-1", new String[]{"daily", "vn"})`, việc caller đưa một mảng không có nghĩa Mockito sẽ xem đó là “một nhãn”: số phần tử trong mảng vẫn là **hai**. Nếu hợp đồng đòi hai nhãn chính xác, hãy match hai nhãn chứ không giả định một lời truyền array tương đương với một nhãn.

### 5.2. Mockito 4 và cũ hơn khác ở đâu?

Trong cơ chế cũ trước Mockito 5, `any()` có hành vi “vararg-aware” làm matcher đó có thể khớp **0, 1 hoặc nhiều** phần tử varargs; vì vậy `when(mock.call(any()))` không đáng tin khi ta muốn biểu đạt **chính xác một** phần tử.

Từ Mockito 5.0, `ArgumentMatcher.type()` giúp engine biết matcher nên được áp dụng cho **một phần tử** hay **toàn mảng**. Với matcher có kiểu mảng như `any(String[].class)`, nó match toàn bộ tham số varargs; còn các matcher kiểu `String` áp dụng cho phần tử riêng lẻ.

| Vấn đề | Mockito 4 / cũ hơn | Mockito 5.x |
| --- | --- | --- |
| `any()` ở vị trí varargs | Có thể khớp nhiều độ dài varargs | Match một phần tử varargs |
| Bộc lộ mục đích match cả mảng | Phụ thuộc chi tiết đối sánh phiên bản cũ, dễ gây hiểu nhầm | `any(String[].class)` dùng cho cả mảng |
| Tách match phần tử và match array trong custom matcher | API `type()` chưa có | `ArgumentMatcher.type()` hỗ trợ phân biệt |
| Captor cho từng phần tử hoặc cả mảng | Cần kiểm tra hành vi theo phiên bản đang dùng | Có thể chọn `ArgumentCaptor<String>` hoặc `ArgumentCaptor<String[]>` rõ ràng |

**Nguyên tắc khi nâng cấp:** Không suy đoán dựa trên tên `any()`; xem lại test varargs có 0/1/n phần tử, dùng các matcher typed trong Mockito 5 và đọc thông báo mismatch nếu test thay đổi hành vi. Ví dụ cũ dùng `anyVararg()` đã bị deprecate từ lâu, không nên đem nguyên vào test dùng Mockito 5.

### 5.3. Custom matcher cho **cả mảng** varargs

Với collection hoặc mảng trong tham số thường, `argThat(lambda)` hay dùng khá dễ dàng. Riêng **varargs trong Mockito 5**, nếu muốn lambda kiểm tra **toàn bộ mảng** (thay vì các phần tử), có thể viết `ArgumentMatcher<String[]>` và override `type()`:

```java
import org.mockito.ArgumentMatcher;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;

ArgumentMatcher<String[]> atLeastTwoLabels = new ArgumentMatcher<>() {
    @Override
    public boolean matches(String[] values) {
        return values != null && values.length >= 2;
    }

    @Override
    public Class<?> type() {
        return String[].class; // Matcher nhận cả mảng varargs.
    }
};

verify(gateway).sendLabels(
        eq("CMP-1"),
        argThat(atLeastTwoLabels));
```

Nếu bỏ `type()`, Mockito có thể xử lý matcher theo cơ chế phần tử và làm test không mang ý nghĩa “ít nhất hai nhãn” như mong muốn. Phần override này là API **Mockito 5+**; với Mockito 4 sẽ không thể dùng cùng đoạn code có `@Override type()`.

Không cần custom matcher nếu điều kiện đơn giản hơn: kiểm tra hai nhãn cụ thể bằng `eq("daily"), eq("vn")` hoặc bắt array để assert nội dung sẽ dễ đọc hơn.

## 6. Ví dụ hoàn chỉnh: một SUT gửi collection, mảng và varargs

Xét dịch vụ phát hành chiến dịch. Yêu cầu nghiệp vụ:

- Gửi **đúng danh sách người nhận** theo thứ tự.
- Gửi checksum dưới dạng `byte[]` với **đúng nội dung**.
- Gửi các nhãn chiến dịch dưới dạng varargs **theo đúng thứ tự**, có thể 0 hoặc nhiều nhãn.
- Từ chối ID trống, danh sách người nhận rỗng hoặc checksum rỗng trước khi gọi cổng xuất.

Đây là ví dụ tốt để dùng `verify(...)`: đầu ra quan sát được của SUT là **các thông điệp gửi tới một ranh giới hạ tầng**, không có giá trị trả về để `assertEquals`.

### 6.1. Hợp đồng collaborator

```java
// CampaignGateway.java
package com.example.campaign;

import java.util.List;

public interface CampaignGateway {
    void sendRecipients(String campaignId, List<String> recipients);
    void sendChecksum(String campaignId, byte[] checksum);
    void sendLabels(String campaignId, String... labels);
}
```

### 6.2. Đối tượng đang kiểm thử

```java
// CampaignPublisher.java
package com.example.campaign;

import java.util.List;
import java.util.Objects;

public final class CampaignPublisher {
    private final CampaignGateway gateway;

    public CampaignPublisher(CampaignGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    public void publish(String campaignId,
                        List<String> recipients,
                        byte[] checksum,
                        String... labels) {
        if (campaignId == null || campaignId.isBlank()) {
            throw new IllegalArgumentException("campaignId is required");
        }
        if (recipients == null || recipients.isEmpty()) {
            throw new IllegalArgumentException("recipients are required");
        }
        if (checksum == null || checksum.length == 0) {
            throw new IllegalArgumentException("checksum is required");
        }
        Objects.requireNonNull(labels, "labels");

        // Sao chép để dữ liệu gửi đi không dùng lại container do caller giữ.
        gateway.sendRecipients(campaignId, List.copyOf(recipients));
        gateway.sendChecksum(campaignId, checksum.clone());
        gateway.sendLabels(campaignId, labels.clone());
    }
}
```

Ví dụ sử dụng `List.copyOf` (Java 10+) và `clone()` để tạo bản sao; vì vậy **xác minh danh tính object** qua `same(...)` sẽ không thích hợp. Ta chỉ cần quan sát nội dung gửi đi. `List.copyOf` cũng không chấp nhận phần tử null; với hệ thống thật, đầu vào nên được validate theo hợp đồng cụ thể.

### 6.3. Test chính: `eq(List)`, `aryEq`, matcher từng phần tử varargs

Đặt test trong `src/test/java/com/example/campaign/CampaignPublisherTest.java`:

```java
package com.example.campaign;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.AdditionalMatchers.aryEq;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class CampaignPublisherTest {
    @Mock CampaignGateway gateway;

    @Test
    void sendsCorrectRecipientsChecksumAndLabels() {
        CampaignPublisher publisher = new CampaignPublisher(gateway);

        publisher.publish(
                "CMP-1",
                List.of("lan@example.test", "minh@example.test"),
                new byte[] {1, 2},
                "daily", "vn");

        // List: bằng giá trị và đúng thứ tự người nhận.
        verify(gateway).sendRecipients(
                eq("CMP-1"),
                eq(List.of("lan@example.test", "minh@example.test")));

        // Mảng byte: so sánh nội dung, không so sánh reference.
        verify(gateway).sendChecksum(
                eq("CMP-1"),
                aryEq(new byte[] {1, 2}));

        // Mockito 5: khớp hai phần tử varargs cụ thể.
        verify(gateway).sendLabels(
                eq("CMP-1"),
                eq("daily"), eq("vn"));
    }

    @Test
    void rejectsEmptyRecipientsWithoutTouchingGateway() {
        CampaignPublisher publisher = new CampaignPublisher(gateway);

        assertThrows(IllegalArgumentException.class,
                () -> publisher.publish(
                        "CMP-1", List.of(), new byte[] {1}));

        verifyNoInteractions(gateway);
    }
}
```

Test đầu chứng minh SUT chuyển đúng ba tập dữ liệu qua collaborator. Test thứ hai chứng minh dữ liệu không hợp lệ bị chặn **trước khi gửi**: đây là một yêu cầu chống side effect rõ ràng, nên `verifyNoInteractions` có ý nghĩa. Không cần `verifyNoMoreInteractions(gateway)` một cách máy móc nếu hợp đồng cho phép SUT bổ sung hoạt động khác khi refactor.

## 7. Bắt đối số bằng `ArgumentCaptor` khi muốn assert rõ ràng

Với mảng và varargs, captor đặc biệt hữu ích khi cần xem dữ liệu thực tế thay vì gói hết điều kiện vào `argThat(...)`.

Trong cùng một test class có `MockitoExtension`, có thể khai báo:

```java
@Captor ArgumentCaptor<byte[]> checksumCaptor;
@Captor ArgumentCaptor<String[]> labelsCaptor;
```

Sau khi chạy `publisher.publish(...)`:

```java
verify(gateway).sendChecksum(
        eq("CMP-1"), checksumCaptor.capture());
assertArrayEquals(new byte[] {1, 2}, checksumCaptor.getValue());

// Mockito 5: captor String[] nhận toàn bộ mảng varargs.
verify(gateway).sendLabels(
        eq("CMP-1"), labelsCaptor.capture());
assertArrayEquals(new String[] {"daily", "vn"}, labelsCaptor.getValue());
```

Cần thêm `import org.mockito.ArgumentCaptor;`, `import org.mockito.Captor;` và `import static org.junit.jupiter.api.Assertions.assertArrayEquals;` ở đầu file. Đây là **đoạn mở rộng** của test chính, không phải file Java đứng độc lập. Ở Mockito 5, `ArgumentCaptor<String[]>` được thiết kế để bắt cả mảng varargs; `ArgumentCaptor<String>` phục vụ bắt các phần tử riêng lẻ. Không nên khẳng định kiểu captor này có cùng chi tiết hoạt động trên mọi bản Mockito cũ.

Với collection:

```java
@Captor ArgumentCaptor<List<String>> recipientsCaptor;

verify(gateway).sendRecipients(
        eq("CMP-1"), recipientsCaptor.capture());
assertEquals(
        List.of("lan@example.test", "minh@example.test"),
        recipientsCaptor.getValue());
```

Đoạn trên cần import `assertEquals` nếu ghép vào file test. Captor cho thông báo assertion thường dễ chẩn đoán hơn một biểu thức `argThat(...)` dài. Nhưng với trường hợp chỉ cần kiểm tra hai phần tử cố định, `eq(List.of(...))` hoặc `aryEq(...)` vẫn ngắn và đủ.

## 8. Cách thử 0, 1 và nhiều phần tử varargs

Ba test sau minh họa chính xác sự khác biệt của Mockito 5. Mỗi test **tạo mock mới do `MockitoExtension` quản lý theo test**, nên không làm lẫn số lần gọi giữa các kịch bản. Có thể thêm chúng vào `CampaignPublisherTest` đã viết:

```java
@Test
void zeroLabelsCanBeMatchedExactly() {
    CampaignPublisher publisher = new CampaignPublisher(gateway);
    publisher.publish("CMP-1", List.of("lan@example.test"),
            new byte[] {1});

    verify(gateway).sendLabels(eq("CMP-1"));
}

@Test
void oneLabelCanBeMatchedExactly() {
    CampaignPublisher publisher = new CampaignPublisher(gateway);
    publisher.publish("CMP-1", List.of("lan@example.test"),
            new byte[] {1}, "daily");

    verify(gateway).sendLabels(
            eq("CMP-1"), any(String.class));
}

@Test
void wholeVarargArrayCanMatchAnyLength() {
    CampaignPublisher publisher = new CampaignPublisher(gateway);
    publisher.publish("CMP-1", List.of("lan@example.test"),
            new byte[] {1}, "daily", "vn");

    verify(gateway).sendLabels(
            eq("CMP-1"), any(String[].class));
}
```

Nhớ thêm `import static org.mockito.ArgumentMatchers.any;` nếu tích hợp vào class chính. Những ví dụ này giúp **minh họa matcher**, không phải đề xuất thay test chính bằng `any(String[].class)`: matcher rộng chỉ xác nhận có một array không-null mà không kiểm chứng nhãn đúng.

Nếu một lời gọi varargs nhận **mảng null** được truyền trực tiếp bằng `(String[]) null`, `any(String[].class)` sẽ **không** khớp vì typed `any(Class)` loại null. Dùng `isNull()` hoặc `nullable(String[].class)` khi đó thực sự là trường hợp nghiệp vụ hợp lệ. Trong ví dụ `CampaignPublisher`, mảng nhãn null bị từ chối nên không cần stub/match trường hợp này.

## 9. Những sai lầm phổ biến và cách sửa

| Vấn đề | Vì sao gây lỗi hoặc test yếu | Cách xử lý |
| --- | --- | --- |
| `anyList()` để xác minh email phải đúng và đủ | Matcher chỉ kiểm tra loại collection không-null | `eq(List.of(...))` hoặc `ArgumentCaptor` |
| `any(byte[].class)` cho checksum quan trọng | Mọi nội dung mảng đều được chấp nhận | `aryEq(...)` hoặc `assertArrayEquals` |
| Dùng `same(new byte[]{...})` | Hai mảng được tạo độc lập không cùng object | So sánh nội dung thay vì danh tính |
| Dùng `any()` với ý định “mọi số lượng varargs” trên Mockito 5 | `any()` không còn là matcher toàn varargs như cơ chế cũ | `any(String[].class)` |
| Dùng `any(String.class)` để match cả mảng | Nó biểu đạt một phần tử `String` | Dùng `any(String[].class)` cho cả mảng |
| Tạo custom `argThat` trên mảng varargs nhưng không xét `type()` | Matcher có thể được hiểu ở mức phần tử | Với Mockito 5, override `type()` trả array class |
| `verify(mock).send("id", anyList())` | Trộn tham số literal và matcher | `verify(mock).send(eq("id"), anyList())` |
| Dùng matcher typed và vô tình trông đợi match null | `anyList()` / `any(SomeClass.class)` loại `null` | Dùng `isNull()` / `nullable(...)` đúng hợp đồng |
| Xác minh mọi tương tác nhỏ thay vì kết quả nghiệp vụ | Test dễ hỏng do thay đổi implementation | Chỉ verify ranh giới/side effect thực sự cần kiểm chứng |
| Thay đổi Mockito 4 → 5 nhưng không xem lại test varargs | Cơ chế match độ dài khác nhau | Dùng typed matcher, thêm test 0/1/n, đọc release notes |

### Lưu ý về strict stubbing

Nếu bạn viết `when(...).thenReturn(...)` với `List` hoặc varargs nhưng SUT gọi bằng một cấu trúc khác, `MockitoExtension` trong chế độ strict có thể báo stubbing không dùng hoặc đối số không khớp. Đừng “sửa nhanh” bằng `anyList()` hay `any(String[].class)` nếu dữ liệu cụ thể là một phần quan trọng của hợp đồng. Hãy kiểm tra **đầu vào thực tế**, **thứ tự**, **số phần tử** và **phiên bản Mockito** trước.

## 10. Bài tập thực hành

1. **Collection:** Thêm phương thức gửi người nhận với danh sách `["a@example.test", "b@example.test"]`. Viết hai verification: một dùng `anyList()` và một dùng `eq(List.of(...))`. Đổi thứ tự hai email trong SUT và quan sát matcher nào phát hiện lỗi.
2. **Mảng:** Cho `sendChecksum` nhận `new byte[]{1, 9}` nhưng kỳ vọng `new byte[]{1, 2}`. So sánh tác dụng của `any(byte[].class)` và `aryEq(...)`; chọn assertion đúng hợp đồng.
3. **Varargs:** Với Mockito 5, viết ba test dùng `sendLabels` cho 0, 1 và 2 phần tử. Chọn matcher phù hợp để test chỉ pass với đúng số lượng mong đợi.
4. **Captor:** Dùng `ArgumentCaptor<String[]>` để xác minh `["daily", "vn"]` được gửi đúng thứ tự. Sau đó thay thứ tự trong SUT và quan sát `assertArrayEquals` thất bại.
5. **Phiên bản:** Đọc một test cũ dùng `when(mock.call(any()))` cho `String... args`. Xác định test muốn match chính xác một phần tử hay tất cả độ dài; viết lại bằng matcher typed cho Mockito 5 và giải thích sự khác biệt.
6. **Custom matcher:** Viết `ArgumentMatcher<String[]>` chỉ nhận array có ít nhất ba nhãn, override `type()` thành `String[].class`, rồi đưa vào một verification với `argThat(...)`.

### Checklist trước khi kết thúc

- [ ] Đã xác định rõ tham số là `List`, `Set`, `Map`, mảng thường hay varargs.
- [ ] Có phân biệt **chỉ match kiểu** và **match nội dung**.
- [ ] Với collection, đã xem xét thứ tự và tính nullable.
- [ ] Với mảng, kiểm tra nội dung bằng `aryEq` hoặc captor khi cần.
- [ ] Với Mockito 5, đã phân biệt matcher **phần tử** và **mảng varargs**.
- [ ] Khi dùng nhiều matcher, mọi đối số của lời gọi đều được biểu diễn bằng matcher.
- [ ] Không dùng matcher rộng chỉ để né lỗi strict stubbing hoặc che sai đối số.
- [ ] Những `verify(...)` được giữ lại đều bảo đảm một yêu cầu nghiệp vụ quan trọng.

**Ghi nhớ:** Collection match chủ yếu theo kiểu hoặc quy tắc `equals`; mảng thường cần kiểm tra nội dung một cách tường minh; varargs cần nhận biết **số phần tử** và **cấp độ đối sánh**. Điểm chuyển quan trọng từ Mockito 4 sang Mockito 5 là `any()` không còn đại diện cho “mọi độ dài varargs”: dùng `any(String[].class)` để match cả array và các matcher theo phần tử khi cần độ dài chính xác. Hãy giữ test tập trung vào hành vi cần bảo đảm để vừa phát hiện lỗi vừa bền vững khi refactor.

### Tài liệu tham khảo

- [Mockito 5 — `ArgumentMatchers` Javadoc](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/ArgumentMatchers.html): `any(Class)`, `anyList()`, quy tắc null và thay đổi varargs từ 5.0.
- [Mockito 5 — `ArgumentMatcher.type()` Javadoc](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/ArgumentMatcher.html): phân biệt phần tử với raw vararg array.
- [Mockito — Release 5 discussion](https://github.com/mockito/mockito/issues/2802): ví dụ 0/1/n varargs và thay đổi hành vi so với bản cũ.
- [Mockito 5 — `AdditionalMatchers.aryEq` Javadoc](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/AdditionalMatchers.html): match mảng theo nội dung.
