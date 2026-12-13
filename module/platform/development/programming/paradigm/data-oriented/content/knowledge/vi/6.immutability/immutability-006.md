# Cập nhật bằng cách tạo giá trị mới và giữ ảnh chụp cũ

Trong **Data Oriented Programming (DOP)**, một cách giảm trạng thái biến đổi chia sẻ là tổ chức phép xử lý như một hàm nhận dữ liệu cũ và trả về **dữ liệu mới**. Giá trị cũ không bị sửa tại chỗ, nên nơi đang giữ nó vẫn có thể đọc cùng nội dung như trước khi cập nhật.

Kỹ thuật này hữu ích khi cần so sánh trước/sau, hoàn tác, xử lý đồng thời, lưu lịch sử và kiểm tra chương trình. Nhưng **tạo đối tượng mới không tự bảo đảm ảnh chụp cũ bất biến**: nếu đối tượng mới và cũ chia sẻ một danh sách hoặc đối tượng con mutable, cập nhật trong tương lai vẫn có thể làm thay đổi dữ liệu được cho là đã chụp.

Bài học thuộc chương **Bất biến**, trình bày cách tạo giá trị mới, bảo vệ snapshot cũ, phân biệt sao chép và chia sẻ cấu trúc, rồi cân nhắc chi phí bộ nhớ, xử lý theo lô, ECS và SIMD trong hệ thống lấy dữ liệu làm trung tâm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích việc gán lại tham chiếu khác gì việc thay đổi chính đối tượng đang được tham chiếu.
2. Cài đặt phép cập nhật kiểu `oldState -> newState` mà không sửa `oldState`.
3. Biết khi nào Java `record`, `final`, `List.copyOf` hoặc `Set.copyOf` đủ để giữ snapshot ổn định, và khi nào chúng chưa đủ.
4. Phân biệt **shallow copy**, **deep copy**, **copy-on-write** và **structural sharing**.
5. Thiết kế lịch sử phiên bản, hoàn tác, xuất bản snapshot dưới đồng thời và kiểm soát chi phí giữ lịch sử.
6. Chọn lúc thích hợp để dùng đột biến cục bộ, cập nhật theo lô hoặc cấu trúc persistent thay vì sao chép nguyên bộ dữ liệu nhiều lần.

## 2. Từ sửa tại chỗ sang tạo giá trị mới

Giả sử học viên `U01` đã hoàn thành bài `intro`, sau đó hoàn thành thêm `arrays`.

**Cập nhật tại chỗ:**

~~~text
state = { learnerId: U01, lessons: [intro] }
oldView ------+
              |
current ------+----> cùng một đối tượng mutable

current.lessons.add(arrays)

oldView và current đều có thể thấy [intro, arrays].
~~~

**Cập nhật bất biến:**

~~~text
v0 = Progress(U01, {intro}, version=0)
        |
        | complete(arrays)
        v
v1 = Progress(U01, {intro, arrays}, version=1)

history[0] ------> v0  (vẫn chỉ có intro)
latest     ------> v1  (có intro, arrays)
~~~

Điều thay đổi là **tham chiếu `latest`**, được gán trỏ tới giá trị mới `v1`; nội dung của `v0` không bị sửa. Nếu người xem lịch sử vẫn giữ `v0`, họ có thể xem đúng phiên bản ban đầu.

Cách diễn đạt thông dụng:

~~~text
newState = update(oldState, command)
~~~

Một hàm cập nhật đáng tin cậy nên:

- Đọc trạng thái cũ, xác thực lệnh và xây trạng thái mới.
- Không sửa đối tượng hoặc collection mà trạng thái cũ đang sở hữu.
- Không tạo thay đổi quan sát được qua tham chiếu chia sẻ.
- Nêu rõ điều gì xảy ra khi lệnh lặp lại hoặc không làm thay đổi nội dung.
- Trả kết quả rõ ràng, để bên gọi quyết định khi nào xuất bản giá trị mới.

**Lưu ý:** bất biến không có nghĩa mọi biến đều khai báo `final`. Có thể gán biến `current` từ `v0` sang `v1` mà hai giá trị vẫn bất biến. Tương tự, biến tạm mutable bên trong một hàm có thể chấp nhận được nếu không bị lộ ra bên ngoài.

## 3. Ảnh chụp cũ chỉ đáng tin khi các thành phần bên trong cũng an toàn

Cần phân biệt những khái niệm sau:

| Thuật ngữ | Điều được bảo vệ | Giới hạn |
| --- | --- | --- |
| `final` / trường của Java `record` | Trường không thể được gán lại sau khi xây dựng | Đối tượng tham chiếu vẫn có thể mutable |
| Unmodifiable collection | Cấm thao tác sửa qua API của collection đó | Có thể là view của nguồn mutable hoặc chứa phần tử mutable |
| Shallow copy | Container được tạo mới | Phần tử bên trong có thể chia sẻ tham chiếu |
| Deep copy | Sao chép những thành phần cần cô lập ở các tầng bên trong | Tốn tài nguyên; phải xác định đúng phạm vi sao chép |
| Immutable value | Trạng thái quan sát được không thay đổi sau khi tạo | Phải bảo đảm mọi đường truy cập liên quan |
| Snapshot | Giá trị ở một thời điểm được giữ để xem lại | Không tự tồn tại mãi nếu không giữ tham chiếu hoặc lưu bền vững |

### 3.1. Sai lầm với record chứa danh sách mutable

~~~java
import java.util.ArrayList;
import java.util.List;

record BadSnapshot(List<String> lessons) {}

var source = new ArrayList<>(List.of("intro"));
var before = new BadSnapshot(source);

source.add("arrays");
System.out.println(before.lessons()); // [intro, arrays]
~~~

`record` giữ trường `lessons` là `final`, nhưng cả `source` và `before.lessons()` cùng trỏ tới `ArrayList`. Không có bản sao nào được tạo. Giá trị `before` bị thay đổi về mặt quan sát dù bản thân trường không được gán lại.

~~~text
source -------------+
                    |
                    v
             [ArrayList mutable]
                    ^
                    |
before.lessons -----+
        (final reference)
~~~

### 3.2. View không sửa được khác snapshot độc lập

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

var source = new ArrayList<>(List.of("intro"));
var readOnlyView = Collections.unmodifiableList(source);
source.add("arrays");

System.out.println(readOnlyView); // [intro, arrays]
~~~

`Collections.unmodifiableList` không cho sửa *qua* `readOnlyView` nhưng vẫn nhìn thấy cập nhật của `source`. Nếu muốn chụp nội dung danh sách ở một thời điểm, hãy cân nhắc:

~~~java
var copied = List.copyOf(source);
source.add("maps");

System.out.println(copied); // [intro, arrays]
~~~

`List.copyOf` tạo danh sách không thể sửa với nội dung lấy từ nguồn tại thời điểm gọi; tùy nguồn, triển khai có thể tái sử dụng đối tượng vốn đã bất biến. Với phần tử `String` bất biến, snapshot này ổn định về nội dung. **Với phần tử mutable, `List.copyOf` vẫn là bản sao nông**.

### 3.3. Phần tử mutable phá vỡ snapshot dù container đã được sao chép

~~~java
import java.util.List;

final class MutableNote {
    String text;
    MutableNote(String text) { this.text = text; }
}

record NotesSnapshot(List<MutableNote> notes) {
    NotesSnapshot { notes = List.copyOf(notes); }
}

var note = new MutableNote("Bản đầu");
var snapshot = new NotesSnapshot(List.of(note));

note.text = "Đã thay đổi";
System.out.println(snapshot.notes().get(0).text); // Đã thay đổi
~~~

Muốn lưu snapshot ổn định, có thể ánh xạ dữ liệu con sang record chỉ chứa thành phần bất biến:

~~~java
record NoteValue(String text) {}
record SafeNotes(List<NoteValue> notes) {
    SafeNotes { notes = List.copyOf(notes); }
}

var safe = new SafeNotes(List.of(new NoteValue(note.text)));
note.text = "Thay đổi tiếp";

// safe.notes().get(0).text() vẫn là "Đã thay đổi".
~~~

Việc ánh xạ ở trên đã **chụp giá trị chuỗi** tại thời điểm tạo `NoteValue`. Nếu lưu các đối tượng chứa mảng, `Date` mutable hoặc collection lồng nhau thì vẫn cần xem xét tiếp. Không có một lệnh `copyOf` tổng quát tự biến mọi đồ thị đối tượng thành bất biến sâu.

## 4. Java 17: chương trình hoàn chỉnh cập nhật bằng snapshot mới

Hãy biểu diễn tiến độ bằng một record `Progress`:

- `learnerId`: ID học viên không rỗng.
- `completedLessonIds`: tập ID bài đã hoàn thành; không có API sửa, các phần tử là `String` bất biến.
- `version`: phiên bản không âm, chỉ tăng nếu trạng thái thực sự thay đổi.

Đây là chương trình **độc lập, có thể lưu trong `ProgressSnapshots.java` và chạy trên Java 17+**:

~~~java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public final class ProgressSnapshots {
    private ProgressSnapshots() {}

    public record Progress(
            String learnerId,
            Set<String> completedLessonIds,
            long version
    ) {
        public Progress {
            learnerId = Objects.requireNonNull(
                    learnerId, "learnerId"
            ).strip();
            if (learnerId.isEmpty()) {
                throw new IllegalArgumentException("learnerId rỗng");
            }

            completedLessonIds = Set.copyOf(
                    Objects.requireNonNull(
                            completedLessonIds, "completedLessonIds"
                    )
            );
            if (completedLessonIds.stream().anyMatch(String::isBlank)) {
                throw new IllegalArgumentException(
                        "ID bài học không được rỗng"
                );
            }
            if (version < 0) {
                throw new IllegalArgumentException("version âm");
            }
        }
    }

    public static Progress complete(
            Progress current,
            String rawLessonId
    ) {
        Objects.requireNonNull(current, "current");

        String lessonId = Objects.requireNonNull(
                rawLessonId, "lessonId"
        ).strip();
        if (lessonId.isEmpty()) {
            throw new IllegalArgumentException("lessonId rỗng");
        }

        // Thao tác lặp lại không tạo phiên bản mới.
        if (current.completedLessonIds().contains(lessonId)) {
            return current;
        }

        // Mutable workspace chỉ nằm trong phương thức này.
        Set<String> nextIds = new HashSet<>(
                current.completedLessonIds()
        );
        nextIds.add(lessonId);

        // Constructor đóng gói dữ liệu thành snapshot mới.
        return new Progress(
                current.learnerId(),
                nextIds,
                Math.addExact(current.version(), 1)
        );
    }

    public static void main(String[] args) {
        Progress v0 = new Progress("U01", Set.of("intro"), 0);
        Progress v1 = complete(v0, "arrays");
        Progress same = complete(v1, "arrays");

        System.out.println(
                v0.completedLessonIds().contains("arrays")
        ); // false

        System.out.println(
                v1.completedLessonIds().contains("arrays")
        ); // true

        System.out.println(v0.version()); // 0
        System.out.println(v1.version()); // 1
        System.out.println(same == v1);   // true
    }
}
~~~

**Phân tích hợp đồng:**

1. Compact constructor chuẩn hóa ID học viên và kiểm tra các bất biến của một bản ghi.
2. `Set.copyOf` ngăn người gọi sửa tập thông qua accessor. Ở đây phần tử là `String`, không có trạng thái mutable bên trong.
3. `complete` nhận `Progress` hiện tại, không gọi `add` trên tập cũ. Việc sửa chỉ xảy ra trên `nextIds` tạm.
4. Lệnh hoàn thành bài đã có trả về cùng snapshot: thao tác **idempotent** theo quy tắc “một học viên hoàn thành một bài một lần”.
5. `Math.addExact` phát hiện tràn số thay vì làm phiên bản vòng về giá trị âm hoặc nhỏ ngoài dự kiến.
6. `version` là **phiên bản logic của Progress này**; nó không tự là đồng hồ toàn cục và không tự bảo đảm cập nhật nguyên tử giữa các máy chủ.

Điều chương trình **chưa** kiểm tra: bài học có tồn tại trong kho dữ liệu không, học viên có quyền học không, hoặc thứ tự hoàn thành có hợp lệ không. Đó là những ràng buộc ngoài phạm vi một snapshot, phải kiểm tra ở tầng có đủ dữ liệu.

### 4.1. Biểu diễn các phiên bản theo thời gian

~~~text
t0  v0: {intro}                  version=0
         |
         | complete(arrays)
         v
t1  v1: {intro, arrays}          version=1
         |
         | complete(maps)
         v
t2  v2: {intro, arrays, maps}    version=2
         |
         | complete(maps) lần nữa
         v
t3  v2: {intro, arrays, maps}    version=2
~~~

Giá trị `v0` và `v1` vẫn có thể đọc lại nếu có nơi giữ tham chiếu. Thao tác lặp lại ở `t3` không tạo thêm phiên bản vì dữ liệu kết quả giống hệt `v2` theo hợp đồng đã chọn.

## 5. Bản sao toàn phần, copy-on-write và chia sẻ cấu trúc

Khi cập nhật chỉ một trường trong dữ liệu lớn, sao chép toàn bộ object graph có thể rất tốn kém. Các kỹ thuật có mức chi phí khác nhau:

- **Full copy:** sao chép toàn bộ tập dữ liệu hoặc container, sau đó sửa bản sao. Dễ hình dung, nhưng chi phí tăng theo kích thước dữ liệu được sao chép.
- **Copy-on-write (COW):** trì hoãn hoặc chỉ tạo bản sao khi cần ghi. Cách triển khai có thể là sao chép toàn bộ mảng, sao chép vùng bị ảnh hưởng hoặc sao chép theo từng trang.
- **Structural sharing:** snapshot mới dùng lại những nhánh **bất biến** không thay đổi; chỉ tạo các nút mới trên đường dẫn tới chỗ cập nhật.
- **Persistent data structure:** cấu trúc mà cập nhật vẫn giữ được các phiên bản cũ. Nhiều triển khai hiệu quả dùng structural sharing.

### 5.1. Chia sẻ đối tượng con bất biến

Giả sử đơn hàng gồm nhiều dòng, mỗi dòng là một record với các trường bất biến:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

record OrderLine(String sku, int quantity, BigDecimal unitPrice) {
    OrderLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Dòng hàng không hợp lệ");
        }
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Đơn giá âm");
        }
    }
}

record Order(String orderId, List<OrderLine> lines) {
    Order {
        Objects.requireNonNull(orderId, "orderId");
        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
    }
}
~~~

Hàm đổi số lượng của một dòng tạo danh sách mới, nhưng dùng lại các `OrderLine` không bị thay đổi:

~~~java
// Đặt phương thức static này trong một lớp xử lý Java.
static Order changeQuantity(Order before, String sku, int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity phải > 0");
    }

    var next = new java.util.ArrayList<OrderLine>();
    boolean found = false;

    for (OrderLine line : before.lines()) {
        if (line.sku().equals(sku)) {
            next.add(new OrderLine(
                    line.sku(), quantity, line.unitPrice()
            ));
            found = true;
        } else {
            next.add(line);
        }
    }
    if (!found) {
        throw new IllegalArgumentException("SKU không tồn tại");
    }
    return new Order(before.orderId(), next);
}
~~~

~~~text
Order v0:  list0 -> [Line A] [Line B]  [Line C]
                         |                |
Order v1:  list1 -> [Line A] [Line B'] [Line C]
                         |                |
                    cùng object      cùng object
                    bất biến         bất biến
~~~

Các dòng không đổi được chia sẻ an toàn vì `String`, `int` và `BigDecimal` có ngữ nghĩa giá trị phù hợp. **Danh sách ngoài vẫn được sao chép**, nên đây chưa phải persistent collection tối ưu cho trường hợp danh sách cực lớn.

### 5.2. Structural sharing trong cấu trúc persistent

Ví dụ tưởng tượng một cây bất biến:

~~~text
Snapshot cũ:                 Snapshot mới:
       Root0                       Root1 (mới)
       /   \                      /     \
      A     B                    A       B' (mới)
     / \   / \                  / \      /  \
    C   D E   F                C   D    E    F' (mới)
~~~

`A`, `C`, `D`, `E` được dùng chung. `Root0`, `B` và `F` vẫn phục vụ phiên bản cũ, trong khi `Root1`, `B'` và `F'` tạo thành phiên bản mới.

Các thư viện persistent vector, trie hoặc HAMT thường tạo một số nút liên quan tới chiều sâu của cấu trúc thay vì sao chép toàn bộ `n` phần tử. Độ phức tạp thực tế phụ thuộc thuật toán, độ phân nhánh, cách biểu diễn, kích thước phần tử và runtime.

**Không được chia sẻ một đối tượng con mutable** rồi kỳ vọng structural sharing tự bảo vệ snapshot. Tính an toàn của việc chia sẻ dựa vào bất biến của các nút và giá trị được dùng chung.

## 6. Giữ lịch sử snapshot và hoàn tác

Một snapshot được tạo ra **không tự lưu mãi mãi**. Nếu không còn tham chiếu từ chương trình và không có bản lưu bền vững, runtime có thể giải phóng nó.

Lịch sử đơn giản trong RAM:

~~~java
import java.util.ArrayList;
import java.util.Set;

var v0 = new ProgressSnapshots.Progress("U01", Set.of(), 0);

var history = new ArrayList<ProgressSnapshots.Progress>();
history.add(v0);

var v1 = ProgressSnapshots.complete(v0, "intro");
history.add(v1);

var v2 = ProgressSnapshots.complete(v1, "arrays");
history.add(v2);

System.out.println(history.get(0).completedLessonIds()); // []
System.out.println(history.get(1).completedLessonIds()); // [intro]

var viewedOldVersion = history.get(1);
System.out.println(viewedOldVersion.version()); // 1
~~~

Danh sách `history` ở đây là **container mutable** có chủ sở hữu rõ ràng, còn các `Progress` chứa bên trong là những snapshot không bị sửa tại chỗ. Điều đó tương thích với DOP: giảm trạng thái mutable chia sẻ ở nơi cần đọc lịch sử, chứ không cấm mọi cấu trúc có thể chỉnh sửa.

**Hai loại hoàn tác:**

1. **Quay lại để xem:** thay tham chiếu hiển thị sang `v1`. Không nhất thiết ghi một giao dịch mới.
2. **Hoàn tác có kiểm toán:** tạo **phiên bản mới** mang nội dung mong muốn (ví dụ `v3` có cùng tập bài với `v1`), rồi ghi một thay đổi mới. Lịch sử vẫn phản ánh thao tác hoàn tác, tránh âm thầm “quay ngược” số phiên bản.

Nếu hệ thống cần phục hồi sau khi tắt máy, chỉ giữ `history` trong RAM là chưa đủ; cần lưu snapshot hoặc lưu nhật ký sự kiện vào kho bền vững.

### 6.1. Snapshot và event sourcing khác nhau

| Khái niệm | Lưu cái gì? | Khi phù hợp |
| --- | --- | --- |
| Snapshot | Trạng thái tại một thời điểm | Xem lại, phục hồi nhanh, so sánh trước/sau |
| Event log | Chuỗi sự kiện đã xảy ra | Audit, phát lại quá trình, hiểu vì sao trạng thái đổi |
| Event sourcing | Dùng sự kiện làm nguồn sự thật để dựng trạng thái | Miền nghiệp vụ cần lưu vết quyết định, chấp nhận chi phí vận hành bổ sung |
| Snapshot trong event sourcing | Trạng thái được tính sau một mốc sự kiện | Giảm số sự kiện phải replay |

**Không nên đồng nhất** “dùng record bất biến” với “đã triển khai event sourcing”. Có thể có snapshot bất biến mà không hề lưu sự kiện, và cũng có thể có event sourcing với mutable state nội bộ lúc phát lại.

## 7. Gộp cập nhật theo lô để tránh sao chép lặp lại

Giả sử có `n` bài đã hoàn thành và `k` ID mới cần thêm. Gọi `complete` ở mục 4 liên tiếp `k` lần có thể tạo một tập mới sau **mỗi** lần thêm ID. Với tập ngày càng lớn, chi phí sao chép tích lũy có thể cao.

Thay vào đó, nếu hợp đồng cho phép **một phiên bản cho cả batch**, hãy gom toàn bộ thay đổi vào `HashSet` tạm rồi phát hành một snapshot duy nhất:

~~~java
// Có thể thêm vào lớp ProgressSnapshots ở mục 4.
public static Progress completeBatch(
        Progress current,
        java.util.Collection<String> rawLessonIds
) {
    java.util.Objects.requireNonNull(current, "current");
    java.util.Objects.requireNonNull(rawLessonIds, "rawLessonIds");

    var nextIds = new java.util.HashSet<>(
            current.completedLessonIds()
    );

    for (String raw : rawLessonIds) {
        String id = java.util.Objects.requireNonNull(
                raw, "lessonId"
        ).strip();
        if (id.isEmpty()) {
            throw new IllegalArgumentException("lessonId rỗng");
        }
        nextIds.add(id);
    }

    if (nextIds.equals(current.completedLessonIds())) {
        return current;
    }

    return new Progress(
            current.learnerId(),
            nextIds,
            Math.addExact(current.version(), 1)
    );
}
~~~

Ưu điểm:

- Chỉ một tập làm việc mutable được tạo cho toàn lô.
- Nếu một ID không hợp lệ, hàm ném ngoại lệ; tập tạm không bị xuất bản, snapshot đầu vào vẫn nguyên vẹn.
- Khi thành công, `Progress` mới đóng gói tập hoàn thành có thể đọc nhưng không sửa.
- Những ID đã có bị bỏ qua nhờ tính chất của `Set`.
- Nếu lô không tạo thay đổi, hàm trả chính `current`.

Điều cần thống nhất với nghiệp vụ: **một batch làm tăng version một lần**, không phải một lần cho mỗi ID. Nếu từng sự kiện phải có version, timestamp và audit riêng, cần biểu diễn log hoặc version ở mức sự kiện.

Về chi phí, với tra cứu băm kỳ vọng, copy một tập có `n` phần tử rồi thêm `k` ID thường thuận lợi hơn việc copy lặp lại toàn bộ tập sau từng ID. Nhưng đây vẫn là **sao chép toàn bộ tập một lần mỗi batch**; với tập cực lớn và cập nhật rất nhỏ, một cấu trúc persistent có thể đáng cân nhắc.

## 8. Đọc snapshot và xuất bản phiên bản mới khi có nhiều luồng

Immutable snapshot giúp người đọc giữ một giá trị ổn định: luồng A có thể duyệt `v0` trong lúc luồng B tính `v1`, miễn là không lộ các đối tượng mutable chung.

Nhưng **bất biến của dữ liệu không đồng nghĩa với cập nhật nguyên tử của tham chiếu chung**. Hai luồng cùng đọc `v0` và tính giá trị mới có thể ghi đè kết quả của nhau nếu chỉ gán biến không có đồng bộ.

Trong một tiến trình Java, có thể dùng `AtomicReference`:

~~~java
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

var initial = new ProgressSnapshots.Progress(
        "U01", Set.of(), 0
);
var latest = new AtomicReference<>(initial);

var updated = latest.updateAndGet(
        state -> ProgressSnapshots.complete(state, "intro")
);

// Người đọc có thể giữ tham chiếu này bao lâu tùy nhu cầu:
var stableView = latest.get();
System.out.println(stableView.completedLessonIds());
~~~

`AtomicReference.updateAndGet` thực hiện cập nhật tham chiếu theo cơ chế nguyên tử và có thể **gọi lại** hàm cập nhật nếu xảy ra tranh chấp. Vì vậy, biểu thức cập nhật nên **thuần theo dữ liệu đầu vào**, không gửi email, ghi database, tính phí hay phát sự kiện không thể lặp trong lambda.

Các bảo đảm ở ví dụ chỉ áp dụng cho một `AtomicReference` trong **một JVM**. Nó không tự bảo đảm ghi bền vững, cập nhật nguyên tử của nhiều tham chiếu, toàn vẹn dữ liệu giữa các bảng hay đồng bộ nhiều máy chủ.

### 8.1. Optimistic concurrency khi lưu vào database

Khi client gửi lệnh dựa trên `version=7`, hệ thống có thể chỉ ghi nếu phiên bản trong database vẫn là 7:

~~~sql
-- Ví dụ dùng placeholder của thư viện truy cập dữ liệu.
UPDATE learner_progress
SET completed_lesson_ids = :next_completed_ids,
    version = version + 1
WHERE learner_id = :learner_id
  AND version = :expected_version;
~~~

Ứng dụng phải kiểm tra **số hàng bị cập nhật**: `1` là đã áp dụng; `0` là không tìm thấy bản ghi hoặc phiên bản đã thay đổi. Nếu xung đột, có thể trả lỗi hoặc nạp lại trạng thái mới và tính lại lệnh theo chính sách nghiệp vụ.

Các ký hiệu `:...` là placeholder minh họa cho tầng bind tham số; cú pháp chuẩn bị truy vấn tùy hệ quản trị và thư viện. Không nối trực tiếp chuỗi đầu vào vào SQL.

Khi thao tác còn liên quan nhiều bản ghi, ví dụ completion cùng bảng tổng hợp, các thay đổi cần có tính nguyên tử phải dùng **giao dịch phù hợp** và ràng buộc ở nguồn dữ liệu có thẩm quyền. Version nằm trong record không thay thế những bảo đảm đó.

## 9. Bộ nhớ và thời gian: không có một chiến lược tối ưu cho mọi nơi

| Cách biểu diễn/cập nhật | Chi phí cập nhật điển hình | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Sửa trực tiếp một trường mutable | Có thể `O(1)` | Ít cấp phát; hữu ích trong vùng dữ liệu thuộc riêng một tác vụ | Snapshot cũ mất nếu không sao chép; cần kiểm soát chia sẻ |
| Sao chép toàn bộ mảng/danh sách `n` phần tử | `O(n)` thời gian và bộ nhớ mới | Dễ triển khai, dễ kiểm tra | Tốn chi phí cho một thay đổi nhỏ |
| Sao chép `Map` có `n` khóa | Thường `O(n)` để dựng bản sao | Dữ liệu con bất biến có thể dùng chung | Tốn cấp phát khi map lớn |
| Persistent tree/trie | Thường sao chép một số nút theo chiều sâu, tùy cấu trúc | Giữ phiên bản cũ và chia sẻ nhánh | Thêm node, con trỏ, độ phức tạp thư viện |
| Batch trong workspace mutable rồi xuất snapshot | Sao chép theo lô, không phải từng phần tử | Cân bằng hợp đồng bất biến và tốc độ | Cần quản lý quyền sở hữu, thời điểm publish |
| Chỉ lưu event, tái dựng trạng thái | Chi phí ghi sự kiện có thể nhỏ | Giữ lịch sử hành động chi tiết | Đọc/replay có chi phí; phức tạp về vận hành |

Các con số là định hướng: cùng một `O(n)` vẫn có chi phí rất khác nhau vì cấp phát, GC, locality, boxing và kích thước phần tử. Muốn chọn cấu trúc phù hợp phải đo với tải thực tế.

### 9.1. Chi phí giữ lịch sử

Nếu mỗi snapshot là một bản sao toàn bộ map `n` phần tử và giữ `k` phiên bản, phần bộ nhớ cho các bản sao có thể gần `O(n × k)`, chưa kể phần tử con được chia sẻ. Với cấu trúc persistent, chỉ các nút mới thường cần cấp phát mỗi phiên bản, nhưng những snapshot cũ còn giữ các nút mà chúng sử dụng, nên bộ nhớ vẫn tăng khi giữ lịch sử dài.

Cần quy định:

- Giữ bao nhiêu phiên bản trong RAM và bao lâu?
- Có cần snapshot bền vững sau khi khởi động lại không?
- Có thể phục hồi từ dữ liệu chuẩn hoặc event log thay vì giữ mọi snapshot?
- Snapshot nào được phép bỏ để bộ thu gom rác giải phóng bộ nhớ?
- Dữ liệu cá nhân và thời hạn lưu trữ có bị ảnh hưởng khi giữ nhiều bản sao lịch sử không?

Giữ snapshot là một quyết định sản phẩm và vận hành, không chỉ một chi tiết implementation.

### 9.2. Đo hiệu năng theo mẫu sử dụng

Một phép thử phù hợp cần ghi rõ:

1. `n` phần tử đang có, `k` phần tử thay đổi mỗi lần hoặc mỗi batch.
2. Tỷ lệ thao tác đọc/ghi, tần suất tạo snapshot và số phiên bản giữ lại.
3. Đọc toàn bản ghi, truy cập ngẫu nhiên theo khóa hay duyệt tuần tự một trường.
4. Thời gian cập nhật, tổng cấp phát, bộ nhớ sống, GC và chi phí phục hồi lịch sử.
5. Tính đúng đắn: snapshot cũ vẫn giữ nội dung; cập nhật đồng thời không mất dữ liệu được chấp nhận.

Có thể dùng JMH để đo phần mã Java nhỏ và profiling ứng dụng để quan sát cấp phát/GC. Không nên kết luận rằng record, `final` hoặc persistent collection luôn nhanh hơn chỉ vì giảm mutation.

## 10. Liên hệ với AoS, SoA, ECS, batch và SIMD

DOP xem xét **hợp đồng dữ liệu** cùng **cách dữ liệu được duyệt và lưu trong bộ nhớ**. Bất biến hữu ích cho ranh giới trao đổi và lưu lịch sử; còn vùng tính toán hiệu năng cao có thể cần biểu diễn khác.

~~~text
JSON / message / event
       |
       v
Validate + normalize
       |
       v
Immutable input snapshot
       |
       v
Workspace thuộc riêng một batch/system
(mảng số hoặc cấu trúc mutable cục bộ)
       |
       v
Kiểm tra bất biến + publish snapshot kết quả
       |
       +----> nhiều reader
       +----> lịch sử nếu cần
~~~

**Array of Structures (AoS)** nhóm các trường của cùng một thực thể; **Structure of Arrays (SoA)** nhóm nhiều giá trị cùng trường thành một mảng. Ví dụ, một bộ mô phỏng có thể lưu `x[]`, `y[]`, `vx[]`, `vy[]` để hệ cập nhật vị trí đọc liên tục các cột cần thiết. Nhưng `List<PointRecord>` trong Java không mặc nhiên có bố trí các trường liên tục như một mảng struct ở ngôn ngữ hệ thống.

**Entity–Component–System (ECS)** tách entity, dữ liệu component và logic system. Một snapshot của ECS có thể hỗ trợ replay hoặc đọc đồng thời, song ECS không mặc định bất biến và không bắt buộc mọi component là record.

**SIMD** xử lý nhiều giá trị đồng dạng bằng lệnh phù hợp. Mảng primitive và mẫu truy cập tuần tự có thể tạo điều kiện cho vectorization, nhưng không bảo đảm JVM luôn sinh mã SIMD. Chọn cách tổ chức dựa vào đo đạc trên môi trường thực tế.

Với cập nhật nhiều triệu giá trị số mỗi khung hình, việc tạo record mới cho từng phần tử có thể tốn cấp phát. Một thiết kế hợp lý có thể dùng **mảng mutable thuộc riêng system**, cập nhật theo batch, rồi xuất snapshot ở ranh giới cần chia sẻ. Nếu snapshot chỉ tham chiếu cùng mảng sẽ tiếp tục bị sửa, nó **không ổn định**; phải dùng cơ chế copy, buffer có vòng đời được quản lý hoặc persistent representation phù hợp.

## 11. Sai lầm phổ biến

**1. Tạo record mới rồi truyền nguyên object con mutable.** Snapshot cũ và mới có thể cùng bị ảnh hưởng. Hãy xác định ranh giới sao chép và quyền sở hữu.

**2. Dùng `Collections.unmodifiableList` như snapshot độc lập.** View vẫn có thể phản ánh sự thay đổi của nguồn. Dùng bản sao tách nguồn khi cần.

**3. Coi `final` là bất biến sâu.** `final` chỉ bảo vệ liên kết tham chiếu, không khóa trạng thái object được tham chiếu.

**4. Chỉ giữ `latest` rồi tưởng có lịch sử.** Nếu không giữ các phiên bản cũ, ứng dụng không thể tự xem lại chúng trong RAM.

**5. Sao chép sâu tất cả mọi thứ.** Thường lãng phí và có thể sai khi object cần được chia sẻ theo chủ ý. Hãy chia sẻ những giá trị thật sự bất biến.

**6. Giữ mọi snapshot mãi mãi.** Lịch sử tiêu tốn RAM; cần retention hoặc lưu bền vững hợp lý.

**7. Cho phép tác động phụ trong hàm cập nhật CAS.** Hàm có thể bị thử lại, gây gửi lặp thông điệp hoặc ghi lặp database.

**8. Dùng version nhưng cập nhật không có điều kiện.** Khi nhiều tác vụ cùng ghi, số version trong object không tự ngăn kết quả bị ghi đè.

**9. Sao chép một tập lớn sau mỗi thao tác nhỏ.** Có thể gom thay đổi vào một batch hoặc dùng cấu trúc persistent nếu hợp đồng và phép đo cho thấy lợi ích.

## 12. Bài tập: lịch sử giỏ hàng

**Bối cảnh:** hệ thống có `Cart(cartId, lines, version)` với các dòng `LineItem(productId, quantity)`. Khách hàng tăng/giảm số lượng, xem lại ba trạng thái gần nhất và có thể hoàn tác.

**Yêu cầu:**

1. Thiết kế record `LineItem` và `Cart` sao cho `quantity > 0`, `productId` không rỗng và danh sách dòng hàng không thể bị sửa qua API.
2. Viết hàm `setQuantity(Cart oldCart, String productId, int quantity)` trả Cart mới; nếu số lượng không đổi, trả bản cũ. Quy định rõ `quantity=0` là yêu cầu xóa hay lỗi.
3. Thiết kế container giữ tối đa ba snapshot; nói rõ trường hợp phát sinh phiên bản thứ tư.
4. Nếu `lines` chứa phần tử mutable thì vì sao `List.copyOf` trong constructor chưa đủ?
5. Giải quyết hai yêu cầu cùng cập nhật từ `version=7` trong hai phiên trình duyệt.
6. Khi giỏ hàng có `100.000` mặt hàng mà mỗi lô chỉ sửa `10` mặt hàng, hãy so sánh clone toàn bộ, batch copy và persistent collection.

**Gợi ý lời giải:**

- `LineItem` là record chỉ chứa `String` và `int`, compact constructor kiểm tra invariant. `Cart` dùng `List.copyOf` cùng các component khác đã được kiểm tra.
- Tạo danh sách mới, thay phần tử cần sửa, rồi dựng Cart mới. Nếu `quantity=0` được chọn làm lệnh xóa, phải xử lý idempotency khi mặt hàng không tồn tại.
- Có thể dùng deque thuộc riêng một service để giữ ba snapshot, loại bản cũ nhất khi thêm bản thứ tư. Nếu cần bền vững, lưu phiên bản vào kho dữ liệu.
- `List.copyOf` chỉ bảo vệ tầng danh sách, không đóng băng các `LineItem` mutable lồng bên trong.
- Ghi có điều kiện theo `expectedVersion` hoặc dùng giao dịch phù hợp; nếu xung đột, tải lại trạng thái rồi giải quyết theo chính sách.
- Đo chi phí cấp phát, GC, số phần tử sao chép mỗi thao tác, tốc độ đọc và RAM khi giữ ba snapshot; không chọn cấu trúc chỉ từ lý thuyết.

### Thử thách bổ sung: cập nhật trạng thái theo lô

Hãy mở rộng `ProgressSnapshots.completeBatch` để nhận danh sách thao tác gồm cả `COMPLETE` và `REVOKE`. Định nghĩa rõ một lô thất bại toàn bộ khi có lệnh không hợp lệ, hoặc cho phép xử lý từng phần. Kiểm tra các trường hợp: lệnh lặp lại, lệnh đảo ngược trong cùng batch, ID rỗng, và version có tăng khi kết quả cuối cùng giống trạng thái ban đầu hay không.

## 13. Câu hỏi tự kiểm tra

1. Vì sao việc gán `current = newState` không làm thay đổi một `oldState` bất biến?
2. Java record giữ `ArrayList` có phải snapshot ổn định không?
3. `List.copyOf` khác `Collections.unmodifiableList` thế nào khi dữ liệu nguồn tiếp tục thay đổi?
4. Khi nào có thể chia sẻ object con giữa hai phiên bản?
5. Copy-on-write khác structural sharing ở điểm nào?
6. Giữ snapshot trong RAM khác ghi lịch sử bền vững ra sao?
7. Vì sao gom cập nhật theo batch có thể giảm lượng bản sao được tạo?
8. Tại sao hàm truyền cho `AtomicReference.updateAndGet` nên không có tác động phụ?
9. Vì sao kiểm tra `expectedVersion` phải nằm ở thao tác ghi có thẩm quyền?
10. Với ECS và các mảng số SoA, nên đặt ranh giới snapshot ở đâu để cân bằng tính đúng đắn và hiệu năng?

## 14. Tổng kết

**Cập nhật bằng cách tạo giá trị mới** giúp giữ trạng thái trước và sau một thay đổi thành những giá trị có thể quan sát riêng. **Ảnh chụp cũ chỉ thực sự không đổi** khi các thành phần được chia sẻ đều an toàn trước sửa đổi, và hệ thống còn giữ tham chiếu hoặc bản lưu lịch sử nếu cần xem lại.

Trong Data Oriented Programming, có thể kết hợp record, collection bất biến, sao chép phòng vệ, đột biến cục bộ theo batch, persistent data structure và quản lý version để giảm trạng thái biến đổi chia sẻ. Việc chọn giữa full copy, structural sharing và workspace mutable cần dựa trên **hợp đồng dữ liệu, quyền sở hữu, tần suất đọc/ghi, chi phí bộ nhớ và phép đo hiệu năng thực tế**.
