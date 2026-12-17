# Reference semantics, value semantics và tác động đến trạng thái

> **Chương:** Ngôn ngữ nền tảng  
> **Phạm vi:** Ứng dụng di động Android/iOS viết bằng Kotlin, Swift hoặc dùng giải pháp đa nền tảng như React Native, Flutter. Trọng tâm là cách dữ liệu được sao chép, chia sẻ và cập nhật qua giao diện, vòng đời ứng dụng, lưu trữ ngoại tuyến và tác vụ bất đồng bộ.

Một màn hình kiểm tra thiết bị hiển thị “2 ảnh chưa đồng bộ”. Người dùng thêm ảnh thứ ba; màn hình không cập nhật dù dữ liệu trong bộ nhớ đã thay đổi. Ở trường hợp khác, người dùng đang sửa bản nháp thì một tác vụ tải lên lại đọc những thay đổi chưa được xác nhận. Hai lỗi tưởng chừng không liên quan này có cùng gốc: **nhầm lẫn giữa sao chép giá trị, chia sẻ tham chiếu và cơ chế thông báo trạng thái**.

Hiểu *reference semantics* và *value semantics* giúp trả lời ba câu hỏi: **Khi truyền hoặc gán một biến, những dữ liệu nào còn được chia sẻ? Khi sửa một đối tượng, phần nào thay đổi? Giao diện và tác vụ khác có biết thay đổi đó không?** Những câu hỏi này ảnh hưởng trực tiếp đến Jetpack Compose, SwiftUI, React Native, Flutter, cơ sở dữ liệu cục bộ và hàng đợi đồng bộ.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa **định danh đối tượng (identity)**, **giá trị (value)**, **tham chiếu (reference)** và **tính biến đổi được (mutability)**.
2. Dự đoán kết quả của phép gán, truyền tham số và sao chép trong Kotlin, Swift, JavaScript/TypeScript và Dart.
3. Nhận diện **aliasing**, sao chép nông, sao chép sâu và việc một đối tượng trông như “bất biến” nhưng chứa thành phần có thể sửa.
4. Giải thích vì sao sửa cùng một đối tượng có thể khiến UI không cập nhật trong Compose, SwiftUI, React Native hoặc Flutter.
5. Thiết kế luồng cập nhật trạng thái rõ ràng cho một ứng dụng Android/iOS có ảnh đính kèm, lưu cục bộ, gửi dữ liệu và xử lý lỗi mạng.
6. Viết kiểm thử phát hiện lỗi chia sẻ tham chiếu trước khi triển khai hoặc phát hành.

## 1. Mô hình tư duy: giá trị, tham chiếu và định danh

### 1.1. Value semantics là gì?

Với **value semantics**, thao tác sao chép một giá trị tạo ra một giá trị *độc lập về mặt hành vi*. Sửa bản sao không làm thay đổi bản gốc. Bản sao có thể có nội dung ban đầu bằng nhau nhưng không buộc phải chia sẻ trạng thái có thể quan sát được.

Ví dụ khái niệm:

~~~text
banGoc = { status: "draft" }
banSao = copyValue(banGoc)

banSao.status = "queued"

banGoc.status  == "draft"    // Không đổi
banSao.status  == "queued"   // Chỉ bản sao thay đổi
~~~

Đây là **giả mã**, không phải cú pháp chung cho mọi ngôn ngữ. Một hệ thống có thể tối ưu bằng cách chia sẻ vùng nhớ bên trong và chỉ sao chép khi cần (*copy-on-write*), miễn vẫn giữ được hành vi độc lập của các giá trị.

### 1.2. Reference semantics là gì?

Với **reference semantics**, nhiều biến có thể cùng tham chiếu đến **một đối tượng**. Khi sửa trạng thái của đối tượng đó qua một biến, biến khác nhìn thấy thay đổi vì chúng trỏ đến cùng đối tượng.

~~~text
bienA ──┐
        ├──> Đối tượng X { status: "draft" }
bienB ──┘

Sửa X.status qua bienB thành "queued"
Đọc X.status qua bienA cũng nhận "queued"
~~~

Hiện tượng một đối tượng có nhiều tên/đường truy cập là **aliasing**. Aliasing không tự động là lỗi: nó hữu ích khi nhiều thành phần cần chia sẻ một đối tượng quản lý trạng thái. Rủi ro xuất hiện khi ai đó thay đổi đối tượng mà các thành phần khác không dự đoán được hoặc không nhận thông báo.

### 1.3. Bốn khái niệm cần phân biệt

| Khái niệm | Câu hỏi nó trả lời | Điều dễ nhầm |
| --- | --- | --- |
| **Giá trị (value)** | Nội dung dữ liệu hiện tại là gì? | Hai đối tượng có nội dung giống nhau chưa chắc cùng một đối tượng. |
| **Định danh (identity)** | Đây có phải đúng cùng một thực thể/đối tượng không? | Có cùng ID nghiệp vụ chưa chắc là cùng tham chiếu trong bộ nhớ. |
| **Mutability** | Dữ liệu có thể được sửa sau khi tạo không? | Biến không thể gán lại vẫn có thể tham chiếu đối tượng có thể sửa. |
| **Semantics khi sao chép** | Bản sao có độc lập với bản gốc khi thay đổi không? | Sao chép đối tượng bề mặt có thể vẫn chia sẻ dữ liệu lồng bên trong. |

**Không đánh đồng value/reference semantics với việc đặt dữ liệu trên stack hoặc heap.** Vị trí cấp phát là chi tiết triển khai của runtime/trình biên dịch. Để dự đoán hành vi ứng dụng, hãy xem **hợp đồng ngôn ngữ và kiểu dữ liệu**, không suy diễn từ địa chỉ bộ nhớ.

### 1.4. So sánh nội dung và so sánh danh tính

Giả sử có hai biên bản cùng mã thiết bị, cùng trạng thái:

- **Bằng nhau theo giá trị:** các trường được quy định để so sánh có cùng nội dung.
- **Cùng danh tính đối tượng:** hai biến thực sự dẫn tới một đối tượng.
- **Cùng ID nghiệp vụ:** hai biên bản mang cùng mã trong cơ sở dữ liệu; có thể được nạp thành **hai đối tượng khác nhau** trong bộ nhớ.

Ba quan hệ này không thay thế nhau. Đặc biệt, so sánh bằng ID nghiệp vụ là lựa chọn thiết kế domain; kết quả so sánh đối tượng của ngôn ngữ còn phụ thuộc kiểu và quy tắc định nghĩa phép bằng.

## 2. Kotlin trên Android: biến không đổi không có nghĩa dữ liệu bất biến

Kotlin thường dùng **data class** để biểu diễn trạng thái màn hình, bản ghi hoặc yêu cầu mạng. Data class cung cấp phép so sánh dựa trên các thuộc tính ở primary constructor và hàm **copy()**. Tuy nhiên, **copy() là sao chép nông**: những thuộc tính tham chiếu đối tượng có thể tiếp tục dùng chung.

### 2.1. Aliasing và sao chép nông

~~~kotlin
data class ReportDraft(
    val deviceId: String,
    val photos: MutableList<String>
)

val original = ReportDraft(
    deviceId = "A-17",
    photos = mutableListOf("photo-1.jpg")
)

val alias = original
alias.photos.add("photo-2.jpg")

println(original.photos) // [photo-1.jpg, photo-2.jpg]

val shallowCopy = original.copy()
shallowCopy.photos.add("photo-3.jpg")

println(original.photos) // Cũng chứa photo-3.jpg
println(original === shallowCopy) // false: hai ReportDraft khác nhau
println(original.photos === shallowCopy.photos) // true: cùng MutableList
~~~

Lệnh gán **alias = original** không nhân đôi ReportDraft. Hàm **copy()** tạo một ReportDraft khác, nhưng trường **photos** vẫn trỏ đến một MutableList duy nhất. Vì vậy, thay đổi thông qua shallowCopy tác động ngược lên original.

Trong Kotlin:

- **val** ngăn **gán lại biến hoặc thuộc tính đó**, không làm đối tượng đang tham chiếu trở nên bất biến.
- **var** cho phép gán lại biến/thuộc tính; không tự quyết định một đối tượng có được chia sẻ hay không.
- **List&lt;T&gt;** giới hạn API sửa danh sách qua giao diện chỉ đọc, nhưng **không bảo đảm danh sách gốc ở nơi khác sẽ không bị sửa**.
- **MutableList&lt;T&gt;** cho phép sửa danh sách, đồng thời mở khả năng nhiều nơi cùng thấy thay đổi.

### 2.2. Tạo trạng thái mới thay vì sửa danh sách cũ

Nếu trạng thái UI không cần sửa tại chỗ, hãy tạo dữ liệu mới khi xử lý sự kiện:

~~~kotlin
data class ReportUiState(
    val deviceId: String,
    val photoUris: List<String> = emptyList(),
    val message: String = ""
)

val before = ReportUiState(
    deviceId = "A-17",
    photoUris = listOf("photo-1.jpg")
)

val after = before.copy(
    photoUris = before.photoUris + "photo-2.jpg",
    message = "Ảnh đã thêm vào bản nháp"
)

println(before.photoUris) // [photo-1.jpg]
println(after.photoUris)  // [photo-1.jpg, photo-2.jpg]
println(before == after)  // false: nội dung khác nhau
~~~

Phép **+** trên danh sách tạo danh sách mới, giúp lần cập nhật này không sửa danh sách ban đầu. Để bảo đảm bất biến xuyên suốt, các phần tử trong danh sách cũng nên bất biến hoặc được sao chép phù hợp. Với ảnh biểu diễn bằng chuỗi URI thì việc đó đơn giản; với đối tượng Photo có thuộc tính **var**, danh sách mới vẫn có thể chứa **cùng đối tượng Photo**.

Khi nhận một danh sách có thể sửa từ bên ngoài, có thể tạo **snapshot** tại ranh giới:

~~~kotlin
fun buildDraft(deviceId: String, input: List<String>): ReportUiState {
    return ReportUiState(
        deviceId = deviceId,
        photoUris = input.toList()
    )
}

val external = mutableListOf("photo-1.jpg", "photo-2.jpg")
val snapshot = buildDraft("A-17", external)
external.add("photo-3.jpg")

println(snapshot.photoUris) // Không có photo-3.jpg
~~~

Hãy lưu ý giới hạn: **toList()** tạo snapshot cấu trúc danh sách; nó **không sao chép sâu đối tượng phần tử**. Nếu phần tử là cấu trúc dữ liệu có thể sửa, cần xác định chính sách sao chép ở cấp phần tử.

### 2.3. Bằng nhau trong Kotlin: == và ===

| Toán tử | Ý nghĩa chủ yếu | Ghi chú |
| --- | --- | --- |
| **a == b** | So sánh cấu trúc qua **equals()**, với xử lý null của Kotlin. | Data class tạo equals dựa trên thuộc tính primary constructor; phép bằng của từng thuộc tính quyết định kết quả. |
| **a === b** | Kiểm tra hai tham chiếu cùng một đối tượng. | Dùng khi thật sự cần so sánh danh tính; không phù hợp để so nội dung hai biên bản. |

Đặc biệt, một **MutableList** bị thay đổi sau khi data class dùng làm key trong cấu trúc dựa trên hash có thể làm **hashCode** của đối tượng thay đổi và phá vỡ kỳ vọng tra cứu. Tránh đặt object còn mutable làm key của HashMap/HashSet hoặc dùng làm định danh ổn định.

## 3. Swift trên iOS: struct có value semantics, class có reference semantics

Trong Swift, **struct** và **enum** là các kiểu giá trị; **class** là kiểu tham chiếu. Đây là khác biệt nền tảng khi thiết kế model và trạng thái cho SwiftUI.

### 3.1. Sao chép struct

~~~swift
struct ReportDraft {
    var deviceId: String
    var photos: [String]
}

var first = ReportDraft(
    deviceId: "A-17",
    photos: ["photo-1.jpg"]
)

var second = first
second.photos.append("photo-2.jpg")

print(first.photos)  // ["photo-1.jpg"]
print(second.photos) // ["photo-1.jpg", "photo-2.jpg"]
~~~

Swift Array cũng có **value semantics**. Một runtime có thể dùng **copy-on-write** để tối ưu bộ nhớ, nhưng khi sửa bản sao, hành vi quan sát được vẫn tách khỏi bản gốc. Vì vậy, không cần tự giả định rằng mọi phép gán array sẽ lập tức sao chép toàn bộ byte trong bộ nhớ.

### 3.2. Class và tính chia sẻ tham chiếu

~~~swift
final class SyncProgress {
    var pendingCount: Int = 0
}

let first = SyncProgress()
let second = first
second.pendingCount += 1

print(first.pendingCount) // 1: vẫn là một đối tượng
print(first === second)   // true: cùng identity
~~~

Trong đoạn này, **let** ngăn gán lại biến first hoặc second, nhưng **không ngăn sửa thuộc tính var** của đối tượng class. Muốn dữ liệu không được sửa từ bên ngoài, cần thiết kế quyền truy cập và API thích hợp, không chỉ thay **var** bằng **let** tại nơi khai báo biến.

### 3.3. Struct chứa class: có một lớp chia sẻ ẩn

~~~swift
final class Photo {
    var caption: String
    init(caption: String) { self.caption = caption }
}

struct Report {
    var photos: [Photo]
}

var first = Report(photos: [Photo(caption: "Trước sửa")])
var second = first
second.photos[0].caption = "Sau sửa"

print(first.photos[0].caption) // "Sau sửa"
~~~

Mặc dù Report và Array là kiểu giá trị, **phần tử Photo vẫn là class tham chiếu**. Việc sao chép Report không tự sao chép sâu đối tượng Photo. Khi cần độc lập hoàn toàn, ưu tiên model phần tử dạng struct hoặc quy định rõ cách tạo bản sao mới của từng phần tử.

### 3.4. So sánh trong Swift

- **==** dùng để so sánh theo giá trị nếu kiểu tuân thủ **Equatable** (có thể được tổng hợp tự động cho struct với các trường phù hợp).
- **===** kiểm tra **đồng nhất tham chiếu** của hai đối tượng class.
- Hai struct có các trường giống nhau có thể **== true** nhưng không có khái niệm “cùng instance class” để so sánh bằng **===**.
- Việc so sánh model theo **ID nghiệp vụ** phải được thiết kế rõ; Equatable tự động không mặc nhiên chỉ so ID.

## 4. JavaScript/TypeScript trong React Native

JavaScript phân biệt giá trị nguyên thủy (như number, string, boolean) với object/array. Khi gán hoặc truyền object, **giá trị tham chiếu đến object được sao chép**; hai biến có thể cùng trỏ đến một object.

### 4.1. Object spread chỉ sao chép một lớp

~~~typescript
type Report = {
  id: string;
  photos: string[];
};

const original: Report = {
  id: "A-17",
  photos: ["photo-1.jpg"],
};

const alias = original;
alias.photos.push("photo-2.jpg");
console.log(original.photos); // Cũng có photo-2.jpg

const shallowCopy = { ...original };
shallowCopy.photos.push("photo-3.jpg");
console.log(original.photos); // Cũng có photo-3.jpg

console.log(original === shallowCopy); // false
console.log(original.photos === shallowCopy.photos); // true
~~~

Spread tạo object mới ở cấp ngoài, nhưng array **photos** vẫn dùng chung. Điều tương tự xảy ra khi dùng **Array.prototype.slice()** để sao chép danh sách chứa các đối tượng có thể sửa: danh sách mới vẫn chia sẻ các phần tử.

Muốn tạo trạng thái mới ở cả những cấp đã sửa:

~~~typescript
const next: Report = {
  ...original,
  photos: [...original.photos, "photo-4.jpg"],
};

console.log(next !== original); // true
console.log(next.photos !== original.photos); // true
~~~

Với cấu trúc lồng sâu, phải sao chép đúng các cấp liên quan hoặc dùng giải pháp cập nhật bất biến đã được kiểm chứng. **readonly** trong TypeScript giúp hạn chế sửa ở thời điểm kiểm tra kiểu, **không tự đóng băng object lúc JavaScript chạy**. **Object.freeze()** mặc định cũng chỉ đóng băng cấp ngoài.

### 4.2. So sánh trong JavaScript

**===** với object/array kiểm tra cùng tham chiếu, không so sâu các trường:

~~~javascript
const a = { status: "queued" };
const b = { status: "queued" };
const c = a;

console.log(a === b); // false: hai object
console.log(a === c); // true: cùng tham chiếu
~~~

Vì vậy, không dùng **===** để kết luận hai bản ghi có nội dung giống nhau. Ngược lại, UI React sử dụng danh tính của object/array khi quyết định có thay đổi state hay không; phần này sẽ được áp dụng ở mục quản lý trạng thái.

## 5. Dart trong Flutter: final không làm List bất biến

Dart là ngôn ngữ hướng đối tượng; biến giữ tham chiếu đến object. **final** ngăn gán lại một biến sau khi đã khởi tạo, còn **const** yêu cầu giá trị hằng ở thời điểm biên dịch trong những trường hợp được hỗ trợ. Sử dụng final với List có thể sửa **không làm List bất biến**.

~~~dart
final photos = <String>['photo-1.jpg'];
photos.add('photo-2.jpg'); // Hợp lệ

final alias = photos;
alias.add('photo-3.jpg');
print(photos.length); // 3

final copied = List<String>.of(photos);
copied.add('photo-4.jpg');
print(photos.length); // Vẫn là 3
~~~

**List.of()** tạo một danh sách mới, nhưng phần tử kiểu object có thể vẫn được chia sẻ. **List.unmodifiable()** tạo một danh sách không cho phép sửa thông qua API của danh sách kết quả; nó cũng không biến các object phần tử thành bất biến.

Trong Dart, **==** có thể được kiểu đối tượng định nghĩa lại (override **operator ==**), còn **identical(a, b)** dùng để kiểm tra cùng định danh. Không thể mặc định hai object tự tạo có trường giống nhau thì **== true** nếu lớp chưa quy định phép bằng phù hợp.

### 5.1. Mẫu immutable model cho trạng thái Flutter

~~~dart
class ReportUiState {
  final String deviceId;
  final List<String> photos;

  ReportUiState({
    required this.deviceId,
    required List<String> photos,
  }) : photos = List.unmodifiable(photos);

  ReportUiState addPhoto(String uri) {
    return ReportUiState(
      deviceId: deviceId,
      photos: [...photos, uri],
    );
  }
}

final before = ReportUiState(
  deviceId: 'A-17',
  photos: ['photo-1.jpg'],
);
final after = before.addPhoto('photo-2.jpg');

print(before.photos.length); // 1
print(after.photos.length);  // 2
~~~

Ở ví dụ này, constructor tạo snapshot và ngăn sửa trực tiếp danh sách URI. Model không chứa các object phần tử có thể sửa; nếu thay String bằng Photo mutable, phải đánh giá thêm việc chia sẻ Photo. Đây là nền tảng thích hợp để đưa trạng thái mới vào một cơ chế quản lý state như ValueNotifier, ChangeNotifier, Riverpod hoặc BLoC, tùy kiến trúc dự án.

## 6. Đối chiếu nhanh các ngôn ngữ

| Hệ sinh thái | Hành vi cần nhớ | So sánh nội dung | So sánh danh tính | Cạm bẫy thường gặp |
| --- | --- | --- | --- | --- |
| **Kotlin/Android** | Data class có copy nông; val không làm MutableList bất biến. | **==** gọi equals. | **===**. | Sửa collection lồng trong data class rồi phát lại đúng object cũ. |
| **Swift/iOS** | Struct/enum có value semantics; class có reference semantics; array dùng value semantics. | **==** với kiểu Equatable. | **===** cho class. | Struct chứa class vẫn chia sẻ object thành phần. |
| **JavaScript/React Native** | Sao chép reference khi gán object; spread là shallow copy. | Cần tự so trường hoặc dùng thư viện phù hợp. | **===** với object. | Dùng push/sửa state trực tiếp rồi gọi setter với object cũ. |
| **Dart/Flutter** | Biến giữ tham chiếu; final cấm gán lại, không khóa mutability; copy list không copy sâu phần tử. | **==** có thể override. | **identical()**. | Sửa một List trong ValueNotifier mà không thay value mới. |

Không thể nói chung rằng “mọi ngôn ngữ đều truyền object theo tham chiếu” theo nghĩa tham số là một alias của **biến ở nơi gọi**. Ví dụ, trong Kotlin, JavaScript và Dart, việc gán lại tham số/biến cục bộ không tự đổi nơi gọi; cái có thể được chia sẻ là **đối tượng mà giá trị tham chiếu đang chỉ tới**. Với Swift, cần xét value/reference semantics của kiểu và cơ chế **inout** khi chủ đích cho phép sửa biến của bên gọi.

## 7. Giá trị, tham chiếu và cơ chế cập nhật giao diện

Trong ứng dụng di động, **thay đổi nội dung dữ liệu** và **thông báo cho giao diện biết dữ liệu đã đổi** là hai hành động liên quan nhưng khác nhau. Việc một object bị sửa không nhất thiết khiến UI vẽ lại. Mỗi framework có cơ chế quan sát trạng thái và kiểm tra sự thay đổi riêng.

Một kiến trúc dễ lý giải là **luồng dữ liệu một chiều**:

~~~mermaid
flowchart TD
    A["Người dùng thao tác"] --> B["Sự kiện: thêm ảnh / lưu / gửi"]
    B --> C["Bộ xử lý sự kiện / ViewModel"]
    C --> D["Trạng thái UI mới"]
    D --> E["Framework quan sát thay đổi"]
    E --> F["Vẽ lại phần UI cần thiết"]
    C --> G["Tác vụ phụ: camera, DB, API"]
    G --> H["Kết quả thành công hoặc lỗi"]
    H --> C
~~~

**Trạng thái (state)** mô tả sự thật đang cần hiển thị; **sự kiện (event)** mô tả điều vừa xảy ra; **tác vụ phụ (side effect)** thực hiện công việc như lưu database hoặc gọi mạng. Không nên đổi trạng thái thành “Đã đồng bộ” chỉ vì người dùng vừa bấm nút Gửi; phải đợi kết quả xác nhận từ phía máy chủ.

### 7.1. Jetpack Compose và StateFlow: phát trạng thái mới

Jetpack Compose theo dõi các loại trạng thái có khả năng quan sát. Với **MutableStateFlow**, giá trị mới còn chịu cơ chế **hợp nhất cập nhật dựa trên equals**; sửa một object cũ tại chỗ có thể khiến nơi quan sát không thấy sự kiện mới. Dùng immutable UI state giúp tránh nhiều lỗi loại này.

~~~kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

enum class SyncPhase {
    DRAFT, SAVING, QUEUED, SYNCING, SYNCED, FAILED
}

data class ReportUiState(
    val photoUris: List<String> = emptyList(),
    val phase: SyncPhase = SyncPhase.DRAFT
)

class ReportViewModel : ViewModel() {
    private val _ui = MutableStateFlow(ReportUiState())
    val ui: StateFlow<ReportUiState> = _ui.asStateFlow()

    // Chỉ gọi sau khi ảnh đã được lưu cục bộ theo yêu cầu ứng dụng.
    fun onPhotoPersisted(uri: String) {
        _ui.update { current ->
            current.copy(
                photoUris = current.photoUris + uri,
                phase = SyncPhase.DRAFT
            )
        }
    }

    // Chỉ gọi sau khi DB xác nhận lưu bản ghi và hàng đợi thành công.
    fun onReportSavedLocally() {
        _ui.update { current ->
            current.copy(phase = SyncPhase.QUEUED)
        }
    }
}
~~~

Giao diện Compose có thể thu thập StateFlow theo vòng đời màn hình:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun ReportSummary(viewModel: ReportViewModel) {
    val state by viewModel.ui.collectAsStateWithLifecycle()

    Text("Số ảnh: " + state.photoUris.size)
    Text("Trạng thái: " + state.phase.name)
}
~~~

Đoạn ví dụ giả định dự án đã thêm dependency **lifecycle-runtime-compose** phù hợp. **collectAsStateWithLifecycle()** giúp quan sát theo lifecycle; khi màn hình không hoạt động, công việc lưu bền vững hoặc đồng bộ phải được quản lý ở tầng thích hợp, không phụ thuộc vào việc Composable có đang được vẽ hay không.

Một cách làm dễ lỗi là khai báo **MutableList** trong data class, gọi **add()** trực tiếp rồi tiếp tục đưa đúng đối tượng cũ vào StateFlow. Việc đó có thể khiến kiểm tra equals xem như không có thay đổi. Cũng cần phân biệt: Compose cung cấp **SnapshotStateList** thông qua **mutableStateListOf()**, vốn là collection có khả năng phát tín hiệu khi sửa tại chỗ. Vì vậy, không thể kết luận “mọi mutation đều không làm Compose cập nhật”; điều quyết định là **kiểu dữ liệu được quan sát và cách thông báo thay đổi**.

**remember** giữ state trong phạm vi Composition theo quy tắc của Compose, không phải cơ sở dữ liệu. **rememberSaveable** hỗ trợ khôi phục một số trạng thái UI có thể lưu nhưng bị giới hạn bởi kiểu và dung lượng; không nên dùng làm nơi lưu bền vững cho ảnh hoặc biên bản. Với dữ liệu có giá trị nghiệp vụ, cần tầng lưu cục bộ riêng.

### 7.2. SwiftUI: @State dành cho giá trị của màn hình

SwiftUI phù hợp với việc mô tả giao diện như một hàm của trạng thái. Một struct UI state có thể được cập nhật qua **@State**:

~~~swift
import SwiftUI

enum SyncPhase: String {
    case draft, queued, syncing, synced, failed
}

struct ReportUiState {
    var photoUris: [String] = []
    var phase: SyncPhase = .draft
}

struct ReportSummary: View {
    @State private var report = ReportUiState()

    var body: some View {
        VStack {
            Text("Số ảnh: \(report.photoUris.count)")
            Text("Trạng thái: \(report.phase.rawValue)")
            Button("Thêm ảnh minh họa") {
                report.photoUris.append("photo-sample.jpg")
            }
        }
    }
}
~~~

Khi giá trị được SwiftUI quản lý qua **@State** thay đổi, framework có thể cập nhật những phần giao diện phụ thuộc vào nó. Đoạn mã chỉ minh họa trạng thái UI; nó **không chụp hoặc lưu ảnh thật**.

Khi trạng thái được chia sẻ giữa các màn hình hoặc được tải bất đồng bộ, nhóm có thể chọn một model quan sát được, chẳng hạn **@Observable** trên hệ điều hành hỗ trợ hoặc **ObservableObject** với cơ chế property wrapper tương ứng. Nếu dùng **class** thông thường chứa các trường có thể sửa nhưng **không tích hợp cơ chế quan sát**, sửa một trường không mặc nhiên làm SwiftUI cập nhật.

Với tác vụ bất đồng bộ, các thay đổi làm ảnh hưởng UI cần được đưa về **ngữ cảnh đồng bộ phù hợp**, thường là **MainActor** cho model giao diện. Việc dùng struct không tự bảo vệ trước hai tác vụ cùng ghi lên một tài nguyên hoặc trước lỗi logic khi cập nhật từ kết quả mạng cũ.

### 7.3. React Native: không sửa trực tiếp đối tượng state

Trong React, khi dùng **useState**, setter quản lý việc thay đổi state. Nếu sửa nội dung object/array rồi truyền lại đúng tham chiếu cũ, React có thể bỏ qua cập nhật vì giá trị được xem như không đổi:

~~~tsx
import React, { useState } from "react";
import { Button, Text, View } from "react-native";

type ReportState = {
  photoUris: string[];
  phase: "draft" | "queued" | "synced";
};

export function ReportSummary() {
  const [report, setReport] = useState<ReportState>({
    photoUris: [],
    phase: "draft",
  });

  const addPhoto = (uri: string) => {
    setReport(previous => ({
      ...previous,
      photoUris: [...previous.photoUris, uri],
    }));
  };

  return (
    <View>
      <Text>{"Số ảnh: " + report.photoUris.length}</Text>
      <Button
        title="Thêm ảnh minh họa"
        onPress={() => addPhoto("photo-sample.jpg")}
      />
    </View>
  );
}
~~~

**Không nên** dùng cách sau:

~~~tsx
// Ví dụ phản diện: sửa chính object đang lưu trong state.
report.photoUris.push("another-photo.jpg");
setReport(report); // Truyền lại cùng object: có thể không render như mong muốn.
~~~

Ngoài ra, nếu giá trị cập nhật phụ thuộc **state trước đó**, dạng **setReport(previous => ...)** phù hợp hơn việc đọc một bản chụp state cũ từ callback rồi ghi đè. Các thao tác bất đồng bộ hoàn tất không đúng thứ tự cũng có thể ghi đè dữ liệu mới; cần thiết kế xử lý kết quả theo ID hoặc phiên bản nghiệp vụ.

### 7.4. Flutter: ValueNotifier không quan sát mọi thay đổi bên trong List

**ValueNotifier&lt;T&gt;** thông báo khi gán một **value** mới và phép so sánh của nó cho biết giá trị đã đổi. Nếu value là List có thể sửa, gọi **add()** trên chính List đó không tự kích hoạt setter của ValueNotifier. Ví dụ:

~~~dart
import 'package:flutter/material.dart';

class ReportSummary extends StatefulWidget {
  const ReportSummary({super.key});

  @override
  State<ReportSummary> createState() => _ReportSummaryState();
}

class _ReportSummaryState extends State<ReportSummary> {
  final photoUris = ValueNotifier<List<String>>(<String>[]);

  @override
  void dispose() {
    photoUris.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        ValueListenableBuilder<List<String>>(
          valueListenable: photoUris,
          builder: (context, photos, child) {
            return Text('Số ảnh: ' + photos.length.toString());
          },
        ),
        ElevatedButton(
          onPressed: () {
            final nextUri =
                'sample-' + (photoUris.value.length + 1).toString();
            photoUris.value = [...photoUris.value, nextUri];
          },
          child: const Text('Thêm ảnh minh họa'),
        ),
      ],
    );
  }
}
~~~

Đoạn mã minh họa cách **thay giá trị List** cho notifier và giải phóng notifier khi màn hình không còn sử dụng. Nếu chỉ viết **photoUris.value.add(uri)**, builder có thể không được gọi vì bản thân notifier chưa nhận một value mới. Những framework quản lý trạng thái khác trong Flutter có cơ chế riêng; cần tuân thủ cơ chế phát thông báo của framework đó.

## 8. Vì sao aliasing nguy hiểm khi có bất đồng bộ và ngoại tuyến?

Đặc thù ứng dụng Android/iOS là tác vụ có thể chạy sau một khoảng thời gian: chụp ảnh, lưu database, gửi API, xử lý kết quả đăng nhập hoặc đợi điều kiện mạng. Trong khoảng đó người dùng có thể tiếp tục sửa bản nháp, chuyển màn hình, app chuyển nền hoặc bị hệ điều hành kết thúc.

Giả sử người dùng bấm **Gửi biên bản** lúc bản nháp có hai ảnh, nhưng trước khi hàng đợi xử lý, họ thêm một ảnh và sửa mô tả. Hệ thống phải trả lời rõ:

- Yêu cầu đang gửi phải chứa **snapshot đã được người dùng xác nhận**, hay luôn sử dụng bản mới nhất?
- Nếu bản nháp tiếp tục thay đổi, có tạo **phiên bản biên bản mới** không?
- Nếu mạng chập chờn và yêu cầu bị thử lại, server làm thế nào để tránh tạo bản ghi trùng?
- Nếu hệ điều hành kết thúc ứng dụng, nguồn dữ liệu khôi phục là **database đã ghi bền vững** hay chỉ một object UI trong RAM?

### 8.1. Lỗi: hàng đợi giữ tham chiếu đến bản nháp có thể sửa

~~~kotlin
data class UploadDraft(
    val reportId: String,
    val photoUris: MutableList<String>
)

val editing = UploadDraft(
    reportId = "R-101",
    photoUris = mutableListOf("a.jpg", "b.jpg")
)

val queued = editing // Cùng đối tượng, chưa chụp snapshot
editing.photoUris.add("c.jpg")

println(queued.photoUris) // [a.jpg, b.jpg, c.jpg]
~~~

Nếu nghiệp vụ quy định chỉ gửi hai ảnh tại thời điểm bấm Gửi, đoạn mã đã vi phạm quy tắc đó. Thay **queued = editing.copy()** cũng chưa đủ vì **copy() là shallow copy** và danh sách MutableList vẫn bị chia sẻ.

Một snapshot dựa trên dữ liệu bất biến giúp mô tả rõ thời điểm:

~~~kotlin
data class UploadRequest(
    val reportId: String,
    val version: Long,
    val photoUris: List<String>
)

val request = UploadRequest(
    reportId = editing.reportId,
    version = 1L,
    photoUris = editing.photoUris.toList()
)
~~~

Ví dụ sử dụng URI là chuỗi bất biến. Nếu phần tử là object mutable, cần tạo bản ghi yêu cầu độc lập đúng mức; nếu dùng đường dẫn ảnh tạm, phải sao chép ảnh sang vùng lưu bền vững trước khi coi yêu cầu đã sẵn sàng. **Snapshot trong RAM vẫn chưa phải hàng đợi ngoại tuyến an toàn**: cần lưu request và trạng thái gửi vào database bền vững, trong một quy trình có thể khôi phục sau khi app bị kết thúc.

### 8.2. Trạng thái UI không phải nguồn dữ liệu duy nhất

~~~mermaid
flowchart TD
    A["Nhập/chụp ảnh trên màn hình"] --> B["Nghiệp vụ kiểm tra"]
    B --> C["Giao dịch lưu bản ghi + hàng đợi tại máy"]
    C --> D["Database/tệp đã ghi bền vững"]
    D --> E["Phát snapshot mới cho giao diện"]
    E --> F["UI: Đã lưu trên thiết bị / Chờ đồng bộ"]
    D --> G["Worker/scheduler được OS cho phép"]
    G --> H["API máy chủ với mã chống gửi trùng"]
    H --> I{"Máy chủ xác nhận?"}
    I -->|Có| J["Cập nhật DB: Đã đồng bộ"]
    I -->|Chưa| K["Giữ trạng thái và thử lại theo chính sách"]
    J --> E
    K --> E
~~~

**Nguyên tắc:** cơ sở dữ liệu/tệp cục bộ chứa dữ liệu nghiệp vụ cần khôi phục; UI nhận **ảnh chụp trạng thái** phù hợp để hiển thị; tác vụ đồng bộ đọc dữ liệu đã được cam kết, không nắm giữ object chỉnh sửa còn mutable trong một màn hình có thể biến mất.

Không phải mọi trạng thái đều cần lưu bền vững: vị trí cuộn, tooltip đang mở hay trạng thái animation thường là UI state ngắn hạn. Nhưng **ảnh chưa gửi, nội dung biên bản và trạng thái hàng đợi** là dữ liệu nghiệp vụ cần chính sách lưu và khôi phục rõ ràng.

### 8.3. Vòng đời và tác vụ nền

Kể cả khi quản lý tham chiếu đúng, không thể bảo đảm tác vụ bất đồng bộ sẽ tiếp tục chạy vô hạn khi ứng dụng xuống nền:

| Tình huống | Cách thiết kế phù hợp |
| --- | --- |
| Người dùng chuyển màn hình hoặc xoay thiết bị. | Giữ trạng thái nghiệp vụ ở tầng có vòng đời phù hợp; UI đăng ký/huỷ quan sát đúng cách. |
| App tạm dừng hoặc bị hệ điều hành kết thúc. | Lưu dữ liệu quan trọng trước khi xác nhận thành công; đọc lại khi khởi chạy. |
| Mạng phục hồi sau nhiều giờ. | Scheduler/cơ chế retry phù hợp Android hoặc iOS; không phụ thuộc một timer còn sống trong màn hình. |
| Hai thiết bị sửa cùng biên bản. | Dùng phiên bản hoặc quy tắc xử lý xung đột ở server; không thể giải quyết chỉ bằng đổi mutable sang immutable. |

Với Android, có thể dùng cơ chế công việc nền như **WorkManager** cho nhiệm vụ có thể hoãn và phải tuân thủ điều kiện hệ thống. Với iOS, cần dùng API nền được phép trong phạm vi chính sách của hệ điều hành, chẳng hạn **BackgroundTasks** khi phù hợp. Framework đa nền tảng vẫn cần xử lý những giới hạn gốc này. Value semantics giúp quản lý thay đổi dữ liệu; nó **không thay thế quyền truy cập, lưu bền vững, sự nhất quán hoặc cơ chế lập lịch nền**.

## 9. Đồng thời, cập nhật mất dữ liệu và snapshot cũ

Tạo object mới không tự động làm các cập nhật bất đồng bộ an toàn. Hai tác vụ có thể cùng đọc một trạng thái cũ và ghi hai bản mới, khiến bản ghi sau **đè mất** thay đổi của tác vụ trước.

~~~text
State ban đầu: 0 ảnh

Tác vụ A đọc 0 ảnh
Tác vụ B đọc 0 ảnh
A tạo state có a.jpg
B tạo state có b.jpg

Nếu B ghi đè A, kết quả chỉ còn b.jpg.
~~~

Để tránh lỗi này, chọn cơ chế phù hợp tầng dữ liệu:

- **Trong StateFlow của Kotlin:** dùng phép cập nhật nguyên tử như **update { current -> ... }** cho chuyển trạng thái ngắn, thuần dữ liệu. Lambda có thể được gọi lại nếu tranh chấp, nên không đặt thao tác mạng hoặc ghi database có side effect bên trong.
- **Trong Swift:** cô lập tài nguyên chia sẻ bằng actor hoặc cơ chế đồng bộ thích hợp; state UI thường được cập nhật dưới MainActor. Không để các callback cũ ghi đè kết quả mới mà không so phiên bản.
- **Trong React:** dùng hàm cập nhật dựa trên **previous state**; vẫn cần cách loại bỏ response lỗi thời khi nhiều yêu cầu mạng chạy song song.
- **Trong Flutter:** quản lý sự kiện và state tuần tự có kiểm soát; nếu có tác vụ đồng thời, cần cơ chế bảo vệ/phiên bản ở tầng repository hoặc database.
- **Trong database:** dùng transaction, version hoặc optimistic concurrency phù hợp; nếu dữ liệu đã đồng bộ, xác định rõ quy tắc xử lý xung đột.

Một mẫu phổ biến là gắn **reportId**, **version** và **requestId** vào yêu cầu. **reportId** xác định thực thể nghiệp vụ, **version** giúp phát hiện dữ liệu cũ, còn **requestId/idempotency key** giúp máy chủ nhận biết yêu cầu thử lại. Ba trường có mục đích khác nhau; tạo object mới trong RAM không tự giải quyết vấn đề trùng bản ghi ở server.

## 10. Khi nào nên dùng mutable state có chủ đích?

Không phải mọi cập nhật đều phải xây cả một cây object mới. Một số trường hợp phù hợp với **đối tượng tham chiếu quan sát được và cho phép sửa có kiểm soát**, chẳng hạn bộ quản lý phiên làm việc, tài nguyên camera, bộ đếm tiến độ hoặc một danh sách chuyên dụng của framework.

| Trường hợp | Lựa chọn có thể phù hợp | Điều kiện để an toàn |
| --- | --- | --- |
| Model UI đơn giản, luồng sự kiện rõ | Giá trị bất biến hoặc copy-on-write ở cấp model. | Cập nhật qua một đường duy nhất; lồng bên trong không chứa mutable reference ngoài ý muốn. |
| Tài nguyên có định danh sống lâu như camera session | Object tham chiếu quản lý lifecycle. | Quy định chủ sở hữu, thời điểm tạo/hủy, tránh nhiều nơi đóng/mở cùng tài nguyên. |
| Danh sách quan sát của Compose | SnapshotStateList hoặc immutable list + state mới. | Thực sự dùng kiểu được Compose quan sát, không sửa một MutableList thông thường ở hậu trường. |
| Model SwiftUI cần chia sẻ | Kiểu quan sát được phù hợp OS mục tiêu. | Thay đổi phát tín hiệu, cô lập đúng luồng và tránh reference ẩn thiếu quan sát. |
| Hàng đợi đồng bộ bền vững | Database + repository, phát snapshot UI. | Transaction và retry có kiểm soát; không phụ thuộc object màn hình còn sống. |

Chọn mutable hay immutable dựa trên **khả năng dự đoán, hiệu năng đo được, vòng đời và hợp đồng quan sát**, thay vì coi một cách tiếp cận luôn tốt trong mọi tình huống. Các phép copy của cấu trúc dữ liệu lớn có thể có chi phí; đôi khi persistent data structures hoặc mô hình chia state thành các phần nhỏ giúp tối ưu. Hãy đo trên thiết bị mục tiêu khi chi phí thực sự đáng kể.

## 11. Kiểm thử các lỗi do chia sẻ tham chiếu

### 11.1. Thử tính độc lập của bản sao

Trong Kotlin, một phép kiểm tra đơn giản cho model trạng thái bất biến:

~~~kotlin
data class DraftState(val photoUris: List<String>)

fun main() {
    val initial = DraftState(listOf("a.jpg"))
    val updated = initial.copy(
        photoUris = initial.photoUris + "b.jpg"
    )

    check(initial.photoUris == listOf("a.jpg"))
    check(updated.photoUris == listOf("a.jpg", "b.jpg"))
    check(initial !== updated)
}
~~~

**Giới hạn phép thử:** nó xác nhận một đường cập nhật với phần tử String; không chứng minh mọi đường cập nhật, mọi phần tử lồng nhau hoặc cơ chế đồng bộ mạng đều đúng. Hãy bổ sung tình huống một nơi còn giữ MutableList đầu vào và sửa nó sau khi model đã được tạo.

### 11.2. Ma trận kiểm thử theo hiện tượng

| Hiện tượng cần phát hiện | Cách thử | Kỳ vọng |
| --- | --- | --- |
| **Aliasing** | Tạo bản nháp, chụp snapshot, sau đó sửa danh sách ảnh trong bản nháp. | Snapshot không đổi nếu thiết kế yêu cầu tính độc lập. |
| **Sao chép nông đối tượng lồng** | Tạo bản copy của model chứa Photo mutable; sửa caption ở bản copy. | Test phải chỉ ra việc chia sẻ hoặc xác nhận cơ chế copy sâu đã được triển khai. |
| **UI không phản ứng** | Thêm/xóa ảnh, thay phase, quan sát Compose/SwiftUI/React Native/Flutter. | Dữ liệu hiển thị đúng sau mỗi thay đổi qua state API. |
| **Cập nhật chồng nhau** | Kích hoạt hai sự kiện thêm ảnh gần như đồng thời. | Không mất sự kiện; nội dung cuối cùng đúng theo quy tắc nghiệp vụ. |
| **Response lỗi thời** | Cho request A gửi trước nhưng trả kết quả sau request B. | Kết quả cũ không ghi đè bản mới nếu không còn hợp lệ. |
| **Vòng đời** | Nhập bản nháp, khóa màn hình, chuyển app, khởi chạy lại. | Dữ liệu đã cam kết được khôi phục; trạng thái tạm có hành vi theo đặc tả. |
| **Offline/retry** | Lưu, ngắt mạng giữa upload, thử lại và khởi động ứng dụng. | Không mất ảnh/biên bản; server tránh trùng theo requestId. |

Khi kiểm thử UI, nên xác minh **dữ liệu người dùng thực sự nhìn thấy** và hành vi khi thao tác; không dừng ở việc một hàm cập nhật state được gọi. Khi kiểm thử lưu offline, phải sử dụng database/tệp thực và thử khởi động lại app hoặc tiến trình phù hợp; một kiểm thử unit với mock không chứng minh tính bền vững.

### 11.3. Những giới hạn cần ghi rõ khi báo cáo

- Một **unit test** cho copy không thay thế kiểm thử vòng đời hoặc API quyền trên thiết bị thật.
- Một **UI test** cho nút “Lưu” không chứng minh dữ liệu đã được ghi bền vững nếu tầng lưu trữ bị giả lập.
- Một **test với mạng ổn định** không đủ chứng minh retry và giải quyết xung đột trong điều kiện thực.
- Nếu dùng Flutter/React Native, cần chạy kịch bản quan trọng trên **cả Android và iOS**, vì plugin, quyền và hành vi nền có thể khác nhau dù model trạng thái dùng chung.

## 12. Những hiểu lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Kotlin val tương đương deep immutable.” | val ngăn gán lại biến/thuộc tính, object được tham chiếu hoặc thành phần bên trong vẫn có thể mutable. |
| “Kotlin data class copy() copy toàn bộ object lồng nhau.” | copy() sao chép nông; các tham chiếu ở thuộc tính lồng vẫn có thể được chia sẻ. |
| “Swift struct luôn sao chép toàn bộ bộ nhớ ngay khi gán.” | Hợp đồng là value semantics; runtime có thể tối ưu bằng copy-on-write. |
| “Swift struct chứa class thì mọi thứ đều độc lập.” | Bản sao struct có thể vẫn trỏ đến cùng class instance bên trong. |
| “Hai object JavaScript có cùng trường thì === true.” | === kiểm tra cùng tham chiếu với object, không tự so nội dung sâu. |
| “TypeScript readonly và Dart final khiến toàn bộ object bất biến lúc chạy.” | readonly chủ yếu là ràng buộc kiểu; final ngăn gán lại, không tự đóng băng dữ liệu lồng. |
| “Sửa một object là framework tự thấy UI phải cập nhật.” | Cần dùng loại state và cơ chế thông báo mà framework quan sát được. |
| “StateFlow.update có nghĩa database không thể có race condition.” | update chỉ xử lý phép cập nhật state cụ thể; transaction và phiên bản dữ liệu có cơ chế riêng. |
| “Immutable state sẽ giúp tác vụ nền chạy đúng giờ.” | Lập lịch nền phụ thuộc API và chính sách Android/iOS; immutable state chỉ hỗ trợ quản lý dữ liệu. |
| “UI hiện Đã lưu thì dữ liệu chắc chắn an toàn.” | Chỉ có thể kết luận sau khi tầng lưu trữ xác nhận ghi bền vững theo hợp đồng sản phẩm. |

## 13. Bài tập vận dụng: trạng thái biên bản kiểm tra thiết bị

Một ứng dụng kiểm tra thiết bị dùng trên Android và iOS có quy trình sau:

1. Kỹ thuật viên mở biên bản **R-101**, ban đầu có một ảnh **a.jpg** và trạng thái **DRAFT**.
2. Họ thêm **b.jpg**, bấm **Lưu trên thiết bị**, sau đó có thể mất mạng trong nhiều giờ.
3. Một worker đọc dữ liệu đã lưu để gửi lên máy chủ khi điều kiện hệ thống cho phép.
4. Người dùng có thể mở lại biên bản, thêm **c.jpg** trong khi yêu cầu của phiên bản trước vẫn chưa gửi xong.

### Yêu cầu

**Phần A — Dự đoán hành vi tham chiếu.** Xét Kotlin:

~~~kotlin
data class Draft(
    val id: String,
    val photos: MutableList<String>
)

val first = Draft("R-101", mutableListOf("a.jpg"))
val second = first.copy()
second.photos.add("b.jpg")
~~~

Hãy giải thích giá trị của **first.photos** và **second.photos**, vì sao **first !== second** nhưng **first.photos === second.photos**, và cách sửa model để bản copy độc lập theo yêu cầu nghiệp vụ.

**Phần B — Thiết kế UI state.** Viết một model chứa mã biên bản, danh sách URI ảnh và phase thuộc tập **DRAFT, SAVING, QUEUED, SYNCING, SYNCED, FAILED**. Trình bày cách xử lý sự kiện **PhotoPersisted(uri)** và **LocalSaveCommitted** theo kiểu tạo state mới. Chọn một trong Kotlin, Swift, TypeScript hoặc Dart, rồi mô tả cơ chế thông báo UI của framework tương ứng.

**Phần C — Ranh giới offline.** Giải thích vì sao một object snapshot trong RAM chưa đủ để đảm bảo không mất biên bản khi app bị đóng. Xác định nơi lưu biên bản, ảnh và hàng đợi, thời điểm UI được phép hiển thị “Đã lưu trên thiết bị” và thời điểm được phép hiển thị “Đã đồng bộ”.

**Phần D — Đồng thời và kiểm thử.** Giả sử worker bắt đầu gửi phiên bản **1** với **a.jpg, b.jpg**, trong khi người dùng thêm **c.jpg** vào phiên bản **2**. Đề xuất cách giữ nội dung yêu cầu phiên bản 1 không bị thay đổi, cách tránh response cũ đè lên phiên bản mới và ít nhất bốn kiểm thử trước khi phát hành trên Android/iOS.

### Gợi ý tự đối chiếu

Trong phần A, **first.photos và second.photos đều chứa a.jpg, b.jpg** vì copy nông vẫn giữ chung MutableList. Với phần B, một câu trả lời hợp lý dùng danh sách chỉ đọc/giá trị bất biến ở ranh giới state và tạo collection mới khi thêm ảnh; cần nêu rõ các phần tử mutable bên trong có thể vẫn cần xử lý. Phần C cần phân biệt **đã ghi cục bộ** với **máy chủ xác nhận**, không lấy việc đổi nhãn UI làm bằng chứng đã lưu. Phần D cần có **version**, snapshot dữ liệu được cam kết và cơ chế **requestId/idempotency** hoặc biện pháp tương đương ở server; immutable state một mình không thể thay thế các cơ chế này.

## 14. Checklist áp dụng trong dự án

- [ ] Xác định kiểu dữ liệu nào có value semantics, kiểu nào có reference semantics.
- [ ] Phân biệt **gán lại biến**, **sửa đối tượng** và **thay giá trị state**.
- [ ] Khi dùng copy(), spread, slice hoặc List.of(), đã xem xét đối tượng lồng có thể sửa.
- [ ] Không làm lộ MutableList hoặc model mutable cho nhiều tầng nếu không có hợp đồng sở hữu rõ.
- [ ] Dùng đúng API cập nhật/quan sát state của Compose, SwiftUI, React Native hoặc Flutter.
- [ ] Tách dữ liệu UI tạm thời khỏi dữ liệu nghiệp vụ cần lưu bền vững.
- [ ] Chỉ báo thành công lưu cục bộ hoặc đồng bộ khi tầng tương ứng thực sự xác nhận.
- [ ] Có cách xử lý callback lỗi thời, tác vụ đồng thời, phiên bản và retry.
- [ ] Những công việc cần chạy nền được thiết kế theo khả năng Android/iOS, có cơ chế khôi phục sau tiến trình bị kết thúc.
- [ ] Đã thử thay đổi danh sách, copy object lồng, phản ứng của UI, đóng/mở app và lỗi mạng.

## 15. Tài liệu tham khảo

Để tra cứu chi tiết về semantics và state khi làm dự án thật, ưu tiên tài liệu chính thức:

- [Kotlin – Data classes](https://kotlinlang.org/docs/data-classes.html), [Equality](https://kotlinlang.org/docs/equality.html) và [Properties](https://kotlinlang.org/docs/properties.html) — copy, equals, val/var.
- [Android Developers – State in Compose](https://developer.android.com/develop/ui/compose/state) và [StateFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow) — quan sát trạng thái và cập nhật UI.
- [The Swift Programming Language – Classes and Structures](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/classesandstructures/) — value/reference semantics và copy-on-write.
- [Apple Developer – SwiftUI](https://developer.apple.com/documentation/swiftui/) — property wrappers, mô hình dữ liệu quan sát được và vòng đời view.
- [React – Updating Objects in State](https://react.dev/learn/updating-objects-in-state) và [Updating Arrays in State](https://react.dev/learn/updating-arrays-in-state) — nguyên tắc state bất biến khi dùng React/React Native.
- [Dart Language](https://dart.dev/language) và [Flutter ValueNotifier](https://api.flutter.dev/flutter/foundation/ValueNotifier-class.html) — biến, đối tượng, sự thay đổi giá trị và cơ chế thông báo.

**Ghi nhớ:** value semantics giúp các bản cập nhật độc lập và dễ suy luận; reference semantics phù hợp khi có chủ đích chia sẻ một đối tượng; **cơ chế quan sát state** quyết định UI có nhận ra cập nhật hay không; còn **lưu trữ bền vững, đồng bộ và vòng đời Android/iOS** quyết định dữ liệu có còn đúng sau khi ứng dụng không còn chạy. Thiết kế tốt cần kết hợp cả bốn yếu tố, thay vì chỉ thay đổi cú pháp sao chép một object.
