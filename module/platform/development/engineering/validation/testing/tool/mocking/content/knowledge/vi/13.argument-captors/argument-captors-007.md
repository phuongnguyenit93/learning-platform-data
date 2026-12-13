# Đối tượng khả biến và thời điểm dữ liệu được quan sát

## 1. Vấn đề: bắt được đối số chưa chắc đã bắt được trạng thái lúc gọi

Giả sử bạn đang kiểm thử một dịch vụ gửi thông báo cho hai khách hàng. Dịch vụ dùng cùng một đối tượng `MutableNotice`, lần lượt đổi trường `recipient` rồi truyền nó cho một cổng gửi:

~~~java
MutableNotice notice = new MutableNotice("", "New order");

notice.setRecipient("alice@example.com");
gateway.publish(notice);

notice.setRecipient("bob@example.com");
gateway.publish(notice);
~~~

Sau khi chạy service, ta dùng Mockito `ArgumentCaptor` để thu thập đối số của hai lời gọi:

~~~java
ArgumentCaptor<MutableNotice> captor =
        ArgumentCaptor.forClass(MutableNotice.class);

verify(gateway, times(2)).publish(captor.capture());

List<MutableNotice> captured = captor.getAllValues();
~~~

Một dự đoán thường gặp là `captured.get(0)` sẽ có người nhận Alice và `captured.get(1)` có người nhận Bob. **Dự đoán ấy sai** nếu hai lời gọi nhận **cùng một đối tượng khả biến**. Khi kiểm tra sau khi service kết thúc, cả hai phần tử đều tham chiếu tới đối tượng đã bị thay đổi lần cuối, nên đều thấy `"bob@example.com"`.

Đó là trọng tâm của bài học: **Mockito ghi nhận đối tượng được truyền vào, không tự tạo bản sao lịch sử của trạng thái đối tượng tại mỗi lần gọi.**

Bài thuộc chương **Thu thập tham số** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**: thực hành test double, stubbing, argument matcher, `verify` và `ArgumentCaptor` để cô lập phụ thuộc trong unit test Java. Mục tiêu là chọn cách quan sát đúng thời điểm, tránh test pass sai hoặc fail vô lý, và không kiểm tra chi tiết tương tác nhiều hơn hợp đồng nghiệp vụ yêu cầu.

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **tham chiếu đối tượng**, **trạng thái hiện tại** và **snapshot tại thời điểm gọi**.
2. Dự đoán kết quả của `getValue()` và `getAllValues()` khi SUT thay đổi cùng đối tượng sau nhiều lời gọi.
3. Dùng `doAnswer` để sao chép dữ liệu cần kiểm tra **ngay khi mock được gọi**, thay vì chờ tới bước verification.
4. Hiểu vì sao `List.copyOf(...)` hoặc một Java `record` chứa tham chiếu khả biến chưa chắc là **deep snapshot**.
5. Ưu tiên thông điệp bất biến và test theo hợp đồng khi có ranh giới bất đồng bộ.
6. Chọn `ArgumentCaptor`, matcher, assertion trạng thái hoặc fake theo mục tiêu kiểm thử.

## 2. Nhắc lại cơ chế của ArgumentCaptor

Một mẫu dùng `ArgumentCaptor` chuẩn:

~~~java
ArgumentCaptor<Order> captor =
        ArgumentCaptor.forClass(Order.class);

service.place(request);           // Chạy SUT thật.

verify(repository).save(captor.capture());

Order saved = captor.getValue();
assertEquals("ORD-42", saved.orderId());
~~~

Trong ví dụ, `repository` là mock. Mockito ghi nhận lần gọi `save(order)`; khi test thực hiện `verify(...).save(captor.capture())`, captor lấy ra đối số đã được truyền.

| Thành phần | Ý nghĩa |
| --- | --- |
| `ArgumentCaptor<T>` | Công cụ lấy lại đối số từ tương tác với mock |
| `capture()` | Matcher dùng trong `verify` để thu thập đối số khớp |
| `getValue()` | Lấy giá trị được capture gần nhất |
| `getAllValues()` | Lấy các giá trị đã capture qua những lời gọi khớp |
| `verify(mock, times(n))` | Kiểm tra đúng `n` lời gọi khớp; có thể kết hợp với `capture()` |

Với một DTO **bất biến**, tham chiếu được giữ lại không gây vấn đề khi dữ liệu không đổi. Với một DTO **khả biến**, đọc trường của đối tượng sau khi chạy SUT có thể cho biết **trạng thái hiện tại**, không phải trạng thái ở thời điểm nó được đưa vào mock.

### 2.1. Captor không phải trình ghi hình các trường của object

Giả sử:

~~~java
MutableNotice notice = new MutableNotice(
        "alice@example.com", "New order");

gateway.publish(notice);
notice.setRecipient("bob@example.com");
~~~

Mockito đã nhận tham chiếu tới `notice` ở lời gọi `publish`. Khi test về sau gọi `captor.getValue().recipient()`, nó thấy giá trị **Bob**. Mockito không âm thầm lưu một bản sao với recipient bằng Alice.

Điều này khác với việc capture một giá trị bất biến như `String`, `BigDecimal` hay một record chỉ chứa thành phần bất biến. Khi chính đối tượng không thể bị sửa, việc quan sát trễ không làm thông tin bị biến dạng theo cách đó.

## 3. Trục thời gian: lời gọi và thời điểm quan sát

Hãy quan sát chuỗi sau:

~~~text
T0  new MutableNotice("", "New order")
T1  notice.setRecipient("alice@example.com")
T2  gateway.publish(notice)      // Lời gọi thứ nhất giữ tham chiếu R
T3  notice.setRecipient("bob@example.com")
T4  gateway.publish(notice)      // Lời gọi thứ hai vẫn tham chiếu R
T5  service kết thúc
T6  verify(... captor.capture())
T7  getAllValues() -> [R, R]
T8  đọc recipient của R -> "bob@example.com"
~~~

Một cách biểu diễn bằng sơ đồ:

~~~mermaid
sequenceDiagram
    participant SUT as BroadcastService
    participant MSG as MutableNotice R
    participant MOCK as Mock Gateway
    participant TEST as JUnit Test

    SUT->>MSG: setRecipient(Alice)
    SUT->>MOCK: publish(R) lần 1
    Note over MOCK: Lưu tham chiếu R
    SUT->>MSG: setRecipient(Bob)
    SUT->>MOCK: publish(R) lần 2
    Note over MOCK: Lưu lại cùng tham chiếu R
    TEST->>MOCK: verify(times(2), captor.capture())
    MOCK-->>TEST: Hai đối số đều là R
    TEST->>MSG: Đọc recipient trên R
    MSG-->>TEST: Bob
~~~

Quan sát then chốt:

- Hai lần gọi xảy ra ở **T2** và **T4** với những *giá trị trường khác nhau*.
- Hai đối số được lưu trong lịch sử tương tác đều là **tham chiếu R**.
- Khi test quan sát ở **T7/T8**, chúng đều thấy **cùng trạng thái mới nhất**.
- Việc các phần tử trong `getAllValues()` nằm ở hai vị trí khác nhau **không chứng minh** chúng là hai đối tượng khác nhau.

**Cần phân biệt:** Mockito ghi lại những lời gọi khi chúng xảy ra; việc `capture()` được dùng trong `verify` sau đó để lấy đối số **không có nghĩa** nó đóng băng nội dung của object vào lúc lời gọi xảy ra. Dù lời gọi xảy ra ở thời điểm nào, test phải tự quản lý việc chụp snapshot nếu cần giữ giá trị các trường theo thời gian.

## 4. Ví dụ chạy được: một service cố ý tái sử dụng DTO khả biến

Ví dụ sử dụng Java 17 trở lên, JUnit Jupiter và Mockito. Chúng ta tạo một dịch vụ có thiết kế **cố tình dễ gây lỗi** để thấy rõ vấn đề, rồi sửa bằng payload bất biến.

Cấu trúc:

~~~text
src/
├── main/java/com/example/messaging/
│   └── BroadcastService.java
└── test/java/com/example/messaging/
    └── BroadcastServiceTest.java
~~~

Dịch vụ nhận một nội dung và danh sách người nhận. Ở phiên bản đầu, nó tái sử dụng một `MutableNotice` và thay recipient trước mỗi lần gửi. Cổng `MutableGateway` được mock để test không gửi thông báo thật.

### 4.1. Mã production dùng cho thí nghiệm

Đặt vào `src/main/java/com/example/messaging/BroadcastService.java`:

~~~java
package com.example.messaging;

import java.util.List;
import java.util.Objects;

public final class BroadcastService {
    private final MutableGateway gateway;

    public BroadcastService(MutableGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    public void broadcast(String body, List<String> recipients) {
        validate(body, recipients);

        // Cố tình tái sử dụng một object để minh họa rủi ro.
        MutableNotice shared = new MutableNotice("", body);

        for (String recipient : recipients) {
            shared.setRecipient(recipient);
            gateway.publish(shared);
        }
    }

    static void validate(String body, List<String> recipients) {
        if (body == null || body.isBlank()
                || recipients == null || recipients.isEmpty()) {
            throw new IllegalArgumentException("Invalid broadcast request");
        }

        for (String recipient : recipients) {
            if (recipient == null || recipient.isBlank()) {
                throw new IllegalArgumentException("Invalid recipient");
            }
        }
    }
}

final class MutableNotice {
    private String recipient;
    private final String body;

    MutableNotice(String recipient, String body) {
        this.recipient = Objects.requireNonNull(recipient);
        this.body = Objects.requireNonNull(body);
    }

    String recipient() {
        return recipient;
    }

    String body() {
        return body;
    }

    void setRecipient(String recipient) {
        this.recipient = Objects.requireNonNull(recipient);
    }
}

interface MutableGateway {
    void publish(MutableNotice notice);
}

// DTO snapshot gồm hai String bất biến.
record NoticeSnapshot(String recipient, String body) {}

// Phương án tốt hơn: gateway nhận một message bất biến.
interface ImmutableGateway {
    void publish(NoticeSnapshot notice);
}

final class ImmutableBroadcastService {
    private final ImmutableGateway gateway;

    ImmutableBroadcastService(ImmutableGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    void broadcast(String body, List<String> recipients) {
        BroadcastService.validate(body, recipients);

        for (String recipient : recipients) {
            gateway.publish(new NoticeSnapshot(recipient, body));
        }
    }
}
~~~

**Cảnh báo thiết kế:** `BroadcastService` đầu tiên cố ý dùng chung object khả biến, không phải hình mẫu cần sao chép vào production. Nếu một implementation của `MutableGateway` giữ tham chiếu để gửi bất đồng bộ, thông điệp của Alice có thể bị đổi thành Bob trước khi được xử lý. Test bằng mock đồng bộ không thể tự chứng minh delivery thực tế là an toàn.

`ImmutableBroadcastService` cho mỗi người nhận một `NoticeSnapshot` mới. Record có hai trường `String` bất biến nên nội dung thông điệp ổn định sau khi tạo.

### 4.2. Cấu hình Gradle dùng cho ví dụ

Với `build.gradle` kiểu Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Phiên bản trong đoạn cấu hình là ví dụ cố định cho bài thực hành, không mang nghĩa là bộ thư viện mới nhất. `MockitoExtension` quản lý các field `@Mock` và `@Captor`; `useJUnitPlatform()` bật JUnit Jupiter trong tác vụ Gradle `test`.

## 5. Unit test: vì sao getAllValues cho thấy trạng thái cuối

Tạo `src/test/java/com/example/messaging/BroadcastServiceTest.java`:

~~~java
package com.example.messaging;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BroadcastServiceTest {
    @Mock MutableGateway mutableGateway;
    @Mock ImmutableGateway immutableGateway;

    @Captor ArgumentCaptor<MutableNotice> mutableCaptor;
    @Captor ArgumentCaptor<NoticeSnapshot> immutableCaptor;

    @Test
    void capturedReferencesShowLatestStateNotPastSnapshots() {
        BroadcastService service = new BroadcastService(mutableGateway);

        service.broadcast(
                "New order",
                List.of("alice@example.com", "bob@example.com"));

        verify(mutableGateway, times(2))
                .publish(mutableCaptor.capture());

        List<MutableNotice> captured =
                mutableCaptor.getAllValues();

        assertEquals(2, captured.size());

        // Cả hai vị trí đều trỏ tới cùng một object.
        assertSame(captured.get(0), captured.get(1));

        // Cả hai đều thấy recipient được gán CUỐI CÙNG.
        assertEquals("bob@example.com",
                captured.get(0).recipient());
        assertEquals("bob@example.com",
                captured.get(1).recipient());
    }

    @Test
    void doAnswerCanRecordValueAtEachInvocation() {
        List<NoticeSnapshot> observedAtCallTime = new ArrayList<>();

        doAnswer(invocation -> {
            MutableNotice notice =
                    invocation.getArgument(0, MutableNotice.class);

            // Sao chép hai String bất biến NGAY LÚC mock được gọi.
            observedAtCallTime.add(new NoticeSnapshot(
                    notice.recipient(), notice.body()));
            return null; // Vì publish(...) trả void.
        }).when(mutableGateway).publish(any(MutableNotice.class));

        BroadcastService service = new BroadcastService(mutableGateway);
        service.broadcast(
                "New order",
                List.of("alice@example.com", "bob@example.com"));

        assertEquals(
                List.of(
                        new NoticeSnapshot("alice@example.com", "New order"),
                        new NoticeSnapshot("bob@example.com", "New order")),
                observedAtCallTime);

        verify(mutableGateway, times(2))
                .publish(any(MutableNotice.class));
    }

    @Test
    void immutableMessagesRetainDistinctHistoricalValues() {
        ImmutableBroadcastService service =
                new ImmutableBroadcastService(immutableGateway);

        service.broadcast(
                "New order",
                List.of("alice@example.com", "bob@example.com"));

        verify(immutableGateway, times(2))
                .publish(immutableCaptor.capture());

        assertEquals(
                List.of(
                        new NoticeSnapshot("alice@example.com", "New order"),
                        new NoticeSnapshot("bob@example.com", "New order")),
                immutableCaptor.getAllValues());
    }

    @Test
    void invalidRecipientIsRejectedBeforePublishing() {
        BroadcastService service = new BroadcastService(mutableGateway);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.broadcast(
                        "New order",
                        List.of("alice@example.com", "  ")));

        verifyNoInteractions(mutableGateway);
    }
}
~~~

Các test trong lớp này đóng vai trò khác nhau:

| Test | Kết luận được kiểm tra |
| --- | --- |
| `capturedReferencesShowLatestStateNotPastSnapshots` | `ArgumentCaptor` giữ lại **hai lần truyền cùng một tham chiếu**; đọc sau khi chạy thấy giá trị cuối |
| `doAnswerCanRecordValueAtEachInvocation` | `doAnswer` quan sát **trạng thái ngay khi mỗi lời gọi mock xảy ra** và chủ động tạo snapshot |
| `immutableMessagesRetainDistinctHistoricalValues` | DTO bất biến mới cho mỗi lần publish giúp `getAllValues()` có hai giá trị lịch sử đáng tin |
| `invalidRecipientIsRejectedBeforePublishing` | Kiểm tra validation của SUT thật và không tạo tác dụng ngoài khi input sai |

Trong test thứ nhất, cả hai assert `bob@example.com` là **bằng chứng về aliasing**, không phải lời khẳng định business logic gửi cho cả hai khách là đúng. Bài test cố tình phơi bày rủi ro của việc tái sử dụng đối tượng.

### 5.1. Diễn giải chính xác test đầu

Sau khi `BroadcastService.broadcast(...)` chạy:

- Mock `mutableGateway` đã nhận **hai lời gọi**.
- Cả hai lời gọi đều có đối số là **cùng object** `shared`.
- Khi code kết thúc, `shared.recipient()` đã bằng Bob.
- `getAllValues()` chứa hai tham chiếu tới `shared`, không chứa hai bản copy.
- `assertSame` khẳng định đối tượng ở hai vị trí thực sự có cùng danh tính.

Vì vậy câu lệnh dưới đây **không phải** cách kiểm tra giá trị từng lần gửi trong kịch bản này:

~~~java
// DỰ ĐOÁN SAI với service tái sử dụng cùng object:
assertEquals("alice@example.com",
        mutableCaptor.getAllValues().get(0).recipient());
~~~

Nó thất bại dù ở thời điểm thực hiện lời gọi thứ nhất, trường recipient đã từng có giá trị Alice. Bài học không phải “Mockito bắt sai đối số”, mà là **test đang đọc trạng thái ở thời điểm khác với thời điểm nó muốn chứng minh**.

### 5.2. Điều gì sẽ xảy ra nếu chỉ gọi getValue?

~~~java
verify(mutableGateway, times(2))
        .publish(mutableCaptor.capture());

MutableNotice last = mutableCaptor.getValue();
assertEquals("bob@example.com", last.recipient());
~~~

`getValue()` trả đối số được capture cuối cùng. Với hai lời gọi cùng một instance, điều này càng không cung cấp lịch sử recipient. Ngay cả khi danh sách có nhiều tham chiếu khác nhau, `getValue()` chỉ giúp quan sát đối số của lần capture cuối; muốn xem toàn bộ, dùng `getAllValues()`.

## 6. doAnswer: tạo snapshot đúng lúc mock được gọi

Trong `doAnswer`, callback được gọi **tại thời điểm lời gọi mock phù hợp xảy ra**. Điều này cho phép test tạo một giá trị độc lập với đối tượng sẽ tiếp tục bị thay đổi:

~~~java
List<NoticeSnapshot> observations = new ArrayList<>();

doAnswer(invocation -> {
    MutableNotice message =
            invocation.getArgument(0, MutableNotice.class);

    observations.add(new NoticeSnapshot(
            message.recipient(), message.body()));

    return null;
}).when(mutableGateway).publish(any(MutableNotice.class));
~~~

Điểm khác với `ArgumentCaptor` là test chủ động **đọc trường và tạo snapshot ngay trong callback**. Sau đó, nếu service thay đổi `message.recipient`, record `NoticeSnapshot` đã lưu vẫn chứa chuỗi recipient cũ.

~~~mermaid
flowchart LR
    A["Service gọi publish(mutable R)"] --> B["doAnswer chạy ngay"]
    B --> C["Đọc recipient và body"]
    C --> D["Tạo NoticeSnapshot bất biến"]
    D --> E["Lưu snapshot vào danh sách test"]
    E --> F["Service tiếp tục và thay đổi R"]
    F --> G["Assert snapshots sau khi kết thúc"]
~~~

### 6.1. Vì sao callback trả null?

`MutableGateway.publish(MutableNotice)` có kiểu trả về `void`. Với Mockito `doAnswer` cho phương thức `void`, `Answer` có thể trả `null`:

~~~java
return null;
~~~

Giá trị trả về này là chi tiết của callback Mockito, **không phải giá trị trả về nghiệp vụ** của `publish`.

Đừng vô tình thực hiện I/O thật trong callback. Với unit test, `doAnswer` nên làm việc tối thiểu: lưu snapshot, kiểm tra điều kiện cần thiết hoặc mô phỏng một lỗi được kiểm soát.

### 6.2. Vì sao không đơn giản lưu tham chiếu trong doAnswer?

Đoạn này **chưa giải quyết** vấn đề:

~~~java
List<MutableNotice> observations = new ArrayList<>();

doAnswer(invocation -> {
    observations.add(
            invocation.getArgument(0, MutableNotice.class));
    return null;
}).when(mutableGateway).publish(any(MutableNotice.class));
~~~

Dù `doAnswer` chạy tại đúng thời điểm, code vẫn **lưu reference**. Nếu SUT tiếp tục tái sử dụng chính object đó thì các phần tử trong `observations` cũng sẽ cùng thấy trạng thái cuối.

Phần quyết định là tạo **bản sao dữ liệu có ý nghĩa** bên trong callback:

~~~java
observations.add(new NoticeSnapshot(
        message.recipient(), message.body()));
~~~

Thời điểm quan sát đúng **và** kiểu dữ liệu snapshot ổn định đều cần thiết.

### 6.3. Khi nào doAnswer cần thiết, khi nào là thừa?

Dùng `doAnswer` nếu:

- DTO được truyền vào mock có thể bị SUT sửa **sau lời gọi**.
- Cùng một instance được truyền nhiều lần nhưng test phải bảo vệ **trạng thái của từng lần**.
- Bạn cần bắt giá trị ngay tại ranh giới, trước khi callback hoặc logic tiếp theo sửa đối tượng.

Không nhất thiết dùng `doAnswer` nếu:

- DTO thực sự bất biến và không bị thay đổi sau khi gửi.
- Test chỉ cần xác minh số lần gọi hoặc đối số bất biến.
- Bạn chỉ cần kiểm tra tương tác với `verify(gateway).publish(expected)`.
- Một fake ghi dữ liệu đã snapshot dễ đọc hơn một callback phức tạp.

**Giới hạn:** `doAnswer` trong ví dụ chứng minh giá trị tại **thời điểm SUT gọi mock**. Nó không chứng minh một gateway thật, đặc biệt một gateway bất đồng bộ, đã nhận và xử lý giá trị đó đúng lúc. Cần kiểm thử tích hợp hoặc contract test cho ranh giới thực tế.

## 7. Record, List.copyOf và nguy cơ snapshot nông

Java `record` tiện để mô tả payload bất biến, nhưng **record không tự biến các object thành phần thành bất biến**.

Xét:

~~~java
record BatchNotice(String customerId, List<String> tags) {}
~~~

Khi tạo:

~~~java
List<String> tags = new ArrayList<>();
tags.add("created");

BatchNotice notice = new BatchNotice("CUS-01", tags);
tags.add("confirmed");
~~~

`notice.tags()` vẫn tham chiếu tới **cùng danh sách khả biến**. Dù không thể gán lại field `tags` của record, các phần tử bên trong list vẫn có thể thay đổi.

### 7.1. Dùng List.copyOf khi phần tử phù hợp

Trong constructor compact của record:

~~~java
record BatchNotice(String customerId, List<String> tags) {
    BatchNotice {
        tags = List.copyOf(tags);
    }
}
~~~

`List.copyOf(tags)` tạo một danh sách không thể sửa qua API list và không phản ánh những thay đổi sau đó của danh sách nguồn. Với `List<String>`, các `String` là bất biến, nên cách này thường đủ để cô lập nội dung danh sách.

Tuy nhiên:

~~~java
final class MutableItem {
    private String code;

    MutableItem(String code) {
        this.code = code;
    }

    String code() {
        return code;
    }

    void setCode(String code) {
        this.code = code;
    }
}

record ItemBatch(List<MutableItem> items) {
    ItemBatch {
        items = List.copyOf(items);
    }
}
~~~

Bản sao danh sách ở đây chỉ là **shallow copy**: mỗi `MutableItem` bên trong vẫn là cùng tham chiếu. Nếu một phần tử được sửa sau đó, cả `ItemBatch` cũng thấy code mới.

### 7.2. Sao chép sâu ở mức cần thiết

Muốn snapshot cả các thuộc tính của phần tử, chuyển sang DTO bất biến:

~~~java
record ItemSnapshot(String code) {}

record ItemBatchSnapshot(List<ItemSnapshot> items) {
    ItemBatchSnapshot {
        items = List.copyOf(items);
    }
}

List<ItemSnapshot> copiedItems = sourceItems.stream()
        .map(item -> new ItemSnapshot(item.code()))
        .toList();

ItemBatchSnapshot snapshot =
        new ItemBatchSnapshot(copiedItems);
~~~

Với ví dụ này, `ItemSnapshot` chỉ chứa `String` bất biến; `ItemBatchSnapshot` có danh sách cố định, nên những thay đổi tiếp theo ở `MutableItem` nguồn không làm biến dạng snapshot.

**Không có một “deep copy” tự động phù hợp với mọi cây object.** Khi dữ liệu lồng nhau, hãy xác định trường nào cần ổn định và sao chép chúng theo hợp đồng. Trong domain nhiều tầng, factory chuyển đổi sang immutable DTO thường rõ ràng hơn cách sao chép thủ công tùy tiện ngay trong test.

## 8. ArgumentCaptor với đối tượng khả biến: những assertion dễ gây hiểu lầm

### 8.1. Kiểm tra trạng thái hiện tại thay vì trạng thái lịch sử

~~~java
verify(mutableGateway).publish(mutableCaptor.capture());
assertEquals("alice@example.com",
        mutableCaptor.getValue().recipient());
~~~

Assertion này chỉ đúng nếu tại **thời điểm test đọc recipient**, đối tượng được capture vẫn mang giá trị Alice. Nếu service hoặc collaborator nào đó đã đổi trường, verification có thể fail dù thông điệp lúc `publish` diễn ra từng đúng.

Ngược lại, assertion cũng có thể **pass sai** nếu trường ban đầu không đúng nhưng sau đó được sửa thành expected trước khi test đọc.

### 8.2. Dùng argThat vẫn có thể quan sát trạng thái muộn

~~~java
verify(mutableGateway).publish(
        argThat(message ->
                "alice@example.com".equals(message.recipient())));
~~~

`argThat` là matcher được dùng trong verification; predicate kiểm tra đối tượng mà Mockito giữ lại. Nếu cùng tham chiếu đã bị thay đổi trước khi verification diễn ra, matcher cũng có thể thấy **trạng thái sau thay đổi**. Thay `ArgumentCaptor` bằng `argThat` không tự giải quyết bài toán thời điểm.

Khi điều cần bảo vệ là **giá trị tại lời gọi**, dùng snapshot trong `doAnswer`, hoặc tốt hơn là truyền immutable DTO ngay từ SUT.

### 8.3. Tạo bản sao sau khi getAllValues là quá muộn

~~~java
verify(mutableGateway, times(2))
        .publish(mutableCaptor.capture());

List<NoticeSnapshot> lateCopies =
        mutableCaptor.getAllValues().stream()
                .map(m -> new NoticeSnapshot(
                        m.recipient(), m.body()))
                .toList();
~~~

`lateCopies` chứa các DTO bất biến, nhưng cả hai vẫn mang recipient Bob nếu `shared` đã đổi thành Bob. Dữ liệu ở thời điểm Alice **không còn nằm trong tham chiếu đang đọc**. Không thể phục hồi lịch sử bằng cách sao chép muộn.

Ngược lại, `doAnswer` với bản sao ngay tại `publish` có khả năng giữ lại Alice và Bob thành hai snapshot khác nhau.

## 9. Khi nào nên thay đổi thiết kế production?

Trong ứng dụng, gateway có thể xử lý một object ngay lập tức, lưu object để retry, đặt object vào queue, hoặc trả quyền điều khiển trước khi network thực sự gửi dữ liệu. Nếu SUT tiếp tục sửa DTO được chia sẻ, kết quả tùy thuộc chi tiết triển khai gateway, gây rủi ro.

Một thiết kế ổn định hơn:

~~~java
record OutboundNotice(String recipient, String body) {}

interface NoticeGateway {
    void publish(OutboundNotice message);
}

final class SafeNoticeService {
    private final NoticeGateway gateway;

    SafeNoticeService(NoticeGateway gateway) {
        this.gateway = gateway;
    }

    void broadcast(String body, List<String> recipients) {
        for (String recipient : recipients) {
            gateway.publish(new OutboundNotice(recipient, body));
        }
    }
}
~~~

Mỗi lời gọi nhận một object **mới và bất biến về nội dung**. Test có thể capture với `ArgumentCaptor<OutboundNotice>` và so sánh danh sách kỳ vọng sau khi SUT chạy, vì các trường `String` không thể bị sửa.

Ngoài DTO bất biến, cần xem hợp đồng **ownership**: bên nào được phép thay đổi hoặc giữ tham chiếu? Một quy tắc rõ ràng có thể là “Sau khi publish, caller không được mutate payload” hoặc “Gateway nhận snapshot bất biến”. Thiết kế dùng giá trị bất biến thường dễ tuân thủ hơn một quy ước ngầm.

**Cẩn thận:** immutable payload không tự giải quyết mọi lỗi bất đồng bộ (thứ tự xử lý, gửi trùng, mất thông điệp, timeout). Nó giải quyết cụ thể rủi ro **dữ liệu bị đổi sau khi bàn giao tham chiếu**.

## 10. Khi có nhiều lời gọi, getAllValues có giữ đủ thông tin không?

`getAllValues()` hữu ích khi cần kiểm tra **số lượng và thứ tự các đối số** được capture:

~~~java
verify(gateway, times(3)).publish(captor.capture());

List<NoticeSnapshot> values = captor.getAllValues();
assertEquals(3, values.size());
~~~

Nếu mỗi lời gọi truyền một **record bất biến riêng**, danh sách cho phép kiểm tra các payload theo thứ tự các lời gọi.

Nếu các lời gọi truyền cùng một object khả biến, danh sách có thể chứa ba tham chiếu tới cùng instance. Việc `values.size() == 3` vẫn đúng vì có ba lượt gọi, nhưng giá trị trường ở mỗi vị trí **không phải snapshot riêng**.

### 10.1. Không nhầm getValue với getAllValues

| API | Giá trị quan sát | Cạm bẫy |
| --- | --- | --- |
| `getValue()` | Đối số cuối trong các giá trị đã capture | Không cung cấp lịch sử của các lượt trước |
| `getAllValues()` | Danh sách các đối số đã capture | Các phần tử có thể là cùng một object mutable |
| `assertSame(a, b)` | Hai tham chiếu có cùng instance hay không | Dùng khi kiểm tra aliasing có ý nghĩa |
| `assertEquals(a, b)` | Hai giá trị có được coi là bằng theo `equals` hay không | Với object mutable không override `equals`, thường là so reference |

Trong bài, `MutableNotice` không override `equals`, nên `assertSame` diễn tả danh tính rõ hơn `assertEquals`. Với record `NoticeSnapshot`, `assertEquals` kiểm tra nội dung một cách phù hợp.

### 10.2. Không suy diễn thời gian thực từ thứ tự capture

Thứ tự phần tử trong `getAllValues()` thể hiện thứ tự các tương tác phù hợp được capture, không tự cho biết timestamp, độ trễ xử lý hoặc thứ tự hoàn tất I/O ở hệ thống thật. Một message được gửi đi trước về mặt API không nhất thiết được broker hoặc recipient xử lý trước.

Nếu hợp đồng yêu cầu **thứ tự giữa các phụ thuộc** như “lưu đơn trước khi publish event”, dùng `InOrder` để kiểm tra quan hệ gọi. Nếu yêu cầu là độ trễ/hoàn tất bất đồng bộ, cần công cụ đồng bộ và integration test tương ứng.

## 11. Dùng @Captor đúng cách

Có hai cách tạo captor trong test:

~~~java
ArgumentCaptor<NoticeSnapshot> captor =
        ArgumentCaptor.forClass(NoticeSnapshot.class);
~~~

Hoặc dùng annotation:

~~~java
@Captor
ArgumentCaptor<NoticeSnapshot> captor;
~~~

Với `@Captor`, phải khởi tạo captor bằng cơ chế Mockito phù hợp, chẳng hạn `@ExtendWith(MockitoExtension.class)`. Nếu quên extension và không gọi phương án khởi tạo khác, field có thể là `null`.

Annotation `@Captor` đặc biệt hữu ích với kiểu generic:

~~~java
@Captor
ArgumentCaptor<List<String>> tagsCaptor;
~~~

Bạn vẫn cần hiểu rằng `List<String>` là một đối tượng có thể thay đổi, và việc capture một list **không làm list trở nên bất biến**. Mọi trường hợp snapshot phải được xử lý có chủ đích.

### 11.1. Captor dùng trong verification, không phải dữ liệu nghiệp vụ

Cách dùng khuyến nghị:

~~~java
service.execute(request);
verify(repository).save(captor.capture());
assertEquals(expected, captor.getValue());
~~~

Captor chủ yếu nên dùng ở bước **Assert/Verify** sau khi SUT chạy. Tránh dùng `captor.capture()` như matcher trong stubbing chỉ để kéo dữ liệu ra: khi stubbing không được gọi, thông báo lỗi có thể khó hiểu, còn hành vi SUT bị test điều khiển dựa vào chi tiết capture.

Trong nhiều bài test, nếu đối số expected đã biết, dùng `verify(repository).save(expected)` đơn giản và ít coupling hơn.

### 11.2. Captor chưa bắt được đối số nào

`getValue()` không có giá trị có ý nghĩa nếu chưa capture thành công. Bắt đầu bằng một verification đúng:

~~~java
verify(repository).save(captor.capture());
Order saved = captor.getValue();
~~~

Nếu SUT không gọi `save`, chính `verify` phải thất bại. Không nên dùng `getValue()` trước khi đã có tương tác được capture.

## 12. Đa luồng, bất đồng bộ và thời điểm hoàn tất

Bài toán thời điểm quan sát trở nên khó hơn khi SUT chạy bất đồng bộ:

- SUT có thể đưa mutable object vào một queue rồi sửa nó trước khi worker xử lý.
- Mock `publish(...)` có thể được gọi từ thread khác sau khi phương thức test đã tiếp tục.
- Test có thể đọc `getAllValues()` quá sớm khi một số lời gọi chưa xảy ra.

Trong unit test, nên thiết kế **điểm đồng bộ rõ ràng**: dùng completion stage, future, latch hoặc một scheduler/executor có thể điều khiển trong test. Chỉ thực hiện verification sau khi hành vi cần kiểm tra đã hoàn tất theo hợp đồng.

Nếu test cần snapshot qua nhiều thread, cấu trúc giữ kết quả cũng phải phù hợp về thread safety, và việc đọc/ghi phải có quan hệ đồng bộ đúng. Một `ArrayList` thông thường trong ví dụ đồng bộ ở mục 5 **không** tự an toàn để ghi từ nhiều thread.

**Không dùng `Thread.sleep` với thời gian tùy ý** để hy vọng mock đã được gọi. Cách đó dễ tạo flaky test. Cũng không giả định rằng `doAnswer` có thể tạo ra snapshot ở thời điểm một hệ thống bên ngoài xử lý message: nó chỉ chạy tại thời điểm lời gọi **mock** được thực thi.

## 13. Kiểm chứng tương tác vừa đủ khi dữ liệu khả biến

Khi phát hiện vấn đề aliasing, phản ứng sai thường là thêm thật nhiều `verify`, `InOrder` và `ArgumentCaptor` để “khóa” thứ tự từng dòng code. Tuy nhiên, test như vậy dễ vỡ và có thể vẫn không bắt được vấn đề thời điểm quan sát.

Hãy chọn theo mục tiêu:

| Mục tiêu | Cách kiểm thử phù hợp |
| --- | --- |
| Chỉ cần biết repository được gọi với ID bất biến | `verify(repository).load("ORD-42")` |
| Kiểm tra payload record bất biến được publish | `ArgumentCaptor<NoticeSnapshot>` hoặc verify bằng giá trị cụ thể |
| Kiểm tra trạng thái **tại chính thời điểm lời gọi** của mutable DTO | `doAnswer` tạo snapshot bất biến ngay trong callback |
| Kiểm tra các đối số object bị truyền qua nhiều lần | `getAllValues()` kết hợp xem xét `assertSame`/danh tính |
| Kiểm tra trạng thái sau xử lý của fake repository | Assert collection hoặc state bên trong fake |
| Kiểm tra thứ tự lưu đơn trước gửi event | `InOrder` trên repository/publisher |
| Kiểm tra không có tác dụng phụ khi input lỗi | `verifyNoInteractions(...)` |
| Kiểm tra gateway thật có serialize đúng payload | Integration hoặc contract test với adapter thật |

Mỗi verification nên bảo vệ một điều có ý nghĩa. `ArgumentCaptor` rất có ích khi SUT tự tạo DTO và thông tin nằm ở các trường bên trong, nhưng hãy cân nhắc **đối tượng có thể bị sửa sau khi bàn giao hay không** trước khi chọn thời điểm assert.

## 14. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `getAllValues()` có hai phần tử nhưng đều hiện Bob | Hai lời gọi dùng cùng mutable instance | Dùng `assertSame` để xác minh aliasing; dùng snapshot tại invocation để kiểm tra lịch sử |
| Test mong Alice nhưng captor thấy Bob | SUT đổi trường sau lời gọi | Đừng hiểu captor là snapshot; dùng `doAnswer` hoặc immutable payload |
| `argThat` cũng thấy trường đã sửa | Matcher kiểm tra tham chiếu hiện tại khi verify | Không coi matcher là lịch sử; snapshot tại thời điểm mock được gọi |
| Sao chép danh sách sau `getAllValues()` vẫn sai | Bản sao được tạo **sau** khi dữ liệu nguồn đã thay đổi | Sao chép dữ liệu trong `doAnswer` |
| `List.copyOf` chưa ngăn phần tử bị sửa | Bản copy nông, element vẫn mutable | Chuyển phần tử sang immutable DTO và sao chép đủ độ sâu |
| Record có `List<MutableItem>` vẫn thay đổi | Record chỉ cố định tham chiếu tới list | Tạo record snapshot chứa các phần tử bất biến |
| `getValue()` không có dữ liệu | Verification chưa capture lời gọi nào | Gọi SUT, verify đúng đối số trước khi đọc captor |
| `@Captor` bị null | Chưa có Mockito initialization | Dùng `MockitoExtension` hoặc cách khởi tạo phù hợp |
| `doAnswer` chỉ lưu object rồi vẫn thấy Bob | Callback lưu reference thay vì copy | Tạo immutable snapshot ngay trong callback |
| Test bất đồng bộ lúc pass lúc fail | Không chờ hoàn thành hoặc cấu trúc dữ liệu chia sẻ không an toàn | Đồng bộ hóa theo lifecycle công việc, dùng data structure phù hợp |
| Mock test pass nhưng production gửi sai người nhận | Adapter thật giữ tham chiếu đến DTO mutable để xử lý sau | Thiết kế payload bất biến và kiểm thử tích hợp serialization/queue |
| Test kiểm tra mọi internal call nhưng bỏ sót mutation | Over-verification không trả lời câu hỏi về thời điểm dữ liệu | Assert hợp đồng, thời điểm quan sát và ranh giới ownership |

### 14.1. “Hai phần tử trong list” không phải “hai bản sao”

Đoạn:

~~~java
List<MutableNotice> values = captor.getAllValues();
assertEquals(2, values.size());
~~~

chỉ chứng minh hai lần capture đã xảy ra. Để biết có hai instance khác nhau hay không, cần kiểm tra danh tính khi đó là điều test muốn chứng minh:

~~~java
assertSame(values.get(0), values.get(1)); // Cùng instance.
~~~

Nếu hợp đồng yêu cầu hai message độc lập, việc cùng instance là tín hiệu thiết kế cần sửa; nhưng không phải mọi trường hợp tái sử dụng object đều sai nếu API nhận dữ liệu bằng cách copy đồng bộ theo hợp đồng rõ ràng. Hãy đánh giá dựa trên cách phụ thuộc thật tiếp nhận dữ liệu.

### 14.2. Không suy ra trạng thái quá khứ từ trạng thái hiện tại

`captor.getValue().recipient()` cho thấy một giá trị ở **lúc đọc**. Không thể chỉ từ giá trị đó suy ngược chính xác recipient đã bằng gì trước lần mutation cuối, trừ khi có bằng chứng lịch sử độc lập. Việc biết Mockito đã ghi lại lời gọi `publish` không tương đương với việc nó ghi lại toàn bộ trường dữ liệu ở thời điểm ấy.

Đó là lý do bài học sử dụng `doAnswer` để xây dựng snapshot đúng lúc, hoặc chuyển thiết kế sang bất biến.

## 15. Bài tập thực hành

### Bài 1 — Dự đoán kết quả captor

Dùng `BroadcastService` với ba người nhận `"alice@example.com"`, `"bob@example.com"`, `"carol@example.com"`. Verify `times(3)` và dùng `getAllValues()`. Dự đoán giá trị recipient ở cả ba phần tử và giải thích vì sao.

### Bài 2 — Kiểm tra danh tính

Dùng `assertSame(captured.get(0), captured.get(1))`, sau đó thay `BroadcastService` bằng phiên bản tạo một `MutableNotice` mới trong mỗi vòng lặp. Chạy lại test. Đọc sự khác biệt giữa **cùng instance** và **hai instance có nội dung khác nhau**.

### Bài 3 — Snapshot sai thời điểm

Sau `getAllValues()`, tạo một danh sách `NoticeSnapshot` bằng `stream().map(...).toList()`. Giải thích vì sao danh sách mới vẫn có thể chứa recipient cuối giống nhau ở mọi vị trí.

### Bài 4 — Snapshot đúng thời điểm

Dùng `doAnswer` và tạo `NoticeSnapshot` khi `publish` được gọi. Assert danh sách theo thứ tự Alice, Bob, Carol. Giải thích vì sao phải copy giá trị bên trong callback chứ không chỉ lưu `MutableNotice` vào một danh sách.

### Bài 5 — Thiết kế bất biến

Thay `MutableNotice` bằng record `NoticeSnapshot` và cấp một instance mới cho mỗi recipient. Viết test sử dụng `ArgumentCaptor<NoticeSnapshot>` mà không cần `doAnswer`. Nhận xét độ rõ ràng của test so với cách dùng DTO mutable.

### Bài 6 — List.copyOf và nested mutable element

Tạo một record `Batch(List<MutableItem>)` sao chép list trong constructor. Sau đó sửa `code` của một `MutableItem` nguồn và quan sát record. Sửa thiết kế để snapshot cả trường `code` của từng phần tử.

### Bài 7 — argThat không thay cho snapshot

Ở service dùng chung `MutableNotice`, viết `verify(...).publish(argThat(n -> n.recipient().equals("alice@example.com")))` sau khi SUT chạy. Giải thích vì sao matcher nhìn trạng thái mới và không xác minh được recipient tại lần gọi đầu.

### Bài 8 — Cân nhắc fake hay captor

Viết một `FakeImmutableGateway` lưu danh sách `NoticeSnapshot`. So sánh assertion trên danh sách của fake với `ArgumentCaptor<NoticeSnapshot>`. Nêu trường hợp nào biểu đạt yêu cầu nghiệp vụ rõ hơn mà không cần verify từng thao tác.

### Bài 9 — Hệ thống bất đồng bộ

Giả định gateway đưa tham chiếu của `MutableNotice` vào queue rồi worker đọc sau. Phân tích điều gì xảy ra nếu SUT sửa recipient trước khi worker chạy. Đề xuất một hợp đồng payload bất biến và một integration test kiểm tra dữ liệu thực tế đi qua queue.

## 16. Checklist cuối bài

- [ ] Hiểu `ArgumentCaptor` lấy lại tham chiếu đối số, **không tự snapshot trạng thái object**.
- [ ] Giải thích được vì sao hai lượt gọi cùng mutable instance có thể hiện cùng giá trị trường khi đọc sau đó.
- [ ] Biết dùng `assertSame` khi cần chứng minh aliasing.
- [ ] Phân biệt `getValue()` và `getAllValues()`.
- [ ] Dùng `doAnswer` để tạo DTO snapshot **ngay khi mock được gọi**.
- [ ] Không chỉ lưu tham chiếu mutable trong callback rồi tưởng là đã snapshot.
- [ ] Biết `record` chỉ bất biến nông nếu chứa field tham chiếu tới collection/object khả biến.
- [ ] Biết `List.copyOf` sao chép collection nhưng không tự sao chép sâu các phần tử mutable.
- [ ] Biết khi nào immutable DTO tốt hơn việc phức tạp hóa test với nhiều callback.
- [ ] Không dùng `argThat` sau khi chạy như công cụ phục dựng lịch sử các trường đã bị sửa.
- [ ] Kiểm thử bất đồng bộ dựa trên điểm hoàn tất rõ ràng, không dựa vào `Thread.sleep` tùy ý.
- [ ] Chỉ verify những tương tác phản ánh hợp đồng nghiệp vụ và bổ sung integration test khi cần.

**Ghi nhớ:** điều quan trọng không chỉ là **“Đối số nào được truyền vào?”** mà còn là **“Dữ liệu trong đối số có giá trị gì tại thời điểm nào?”**. `ArgumentCaptor` rất phù hợp để thu thập tham chiếu từ tương tác với mock; còn để bảo vệ trạng thái ở thời điểm gọi của object khả biến, hãy tạo snapshot đúng lúc bằng `doAnswer` hoặc thiết kế payload bất biến ngay từ đầu.

