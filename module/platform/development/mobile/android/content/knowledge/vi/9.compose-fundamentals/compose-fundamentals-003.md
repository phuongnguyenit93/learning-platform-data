# Dùng Modifier theo thứ tự để điều chỉnh kích thước và tương tác

**Chương:** Nền tảng Compose  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose.  
**Trọng tâm:** Hiểu chuỗi `Modifier` trong Jetpack Compose, dự đoán cách các modifier tác động đến kích thước, vùng vẽ, vùng nhấn và khả năng tiếp cận.

Trong Android viết bằng Kotlin và Jetpack Compose, một dòng như `Modifier.padding(16.dp).clickable { ... }` trông gần giống `Modifier.clickable { ... }.padding(16.dp)`. Cả hai đều hợp lệ nhưng **không tạo ra cùng một vùng có thể chạm**. Tương tự, đặt `background` trước hay sau `padding` quyết định màu nền có phủ phần khoảng đệm hay không.

Thứ tự `Modifier` là một phần của **hành vi giao diện**, chứ không đơn thuần là cách trình bày mã. Bài học hướng dẫn cách đọc thứ tự đó từ ngoài vào trong, sử dụng các ví dụ có thể chạy và áp dụng cho màn hình Compose gắn với ViewModel, StateFlow, Room hoặc những tác vụ Android học ở các chương sau.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích `Modifier` là gì, vì sao chuỗi modifier có thứ tự và có tính bất biến.
2. Dự đoán khác biệt giữa `padding().background()` và `background().padding()`.
3. Tính kích thước ngoài và kích thước nội dung khi sắp xếp `size()`, `padding()`, `sizeIn()` và các ràng buộc của parent.
4. Chỉ ra vùng nhấn của `clickable()` khi đặt trước hoặc sau `padding()` và bố trí vùng chạm đủ lớn.
5. Sử dụng `clip()`, `background()`, `border()`, `offset()`, `weight()` đúng mục đích và đúng phạm vi.
6. Tạo một thành phần Compose có tham số `modifier: Modifier = Modifier` để tái sử dụng mà vẫn tôn trọng bố cục do nơi gọi quyết định.
7. Kiểm tra kết quả bằng Preview, tương tác trên thiết bị và công cụ Layout Inspector.

**Điều kiện:** Dự án Android Studio dùng Kotlin và Jetpack Compose đã chạy được trên thiết bị hoặc emulator. Người học nên biết `@Composable`, `Column`, `Row`, `Box`, `dp` và trạng thái cơ bản với `remember`.

## 2. Modifier là gì?

`Modifier` là một giao diện trong Compose dùng để bổ sung hoặc điều chỉnh cách một thành phần UI được đo đạc, bố trí, vẽ, phản hồi tương tác và cung cấp thông tin cho accessibility.

Ví dụ:

```kotlin
Text(
    text = "Xin chào Compose",
    modifier = Modifier
        .padding(16.dp)
        .background(Color.Yellow)
        .clickable { println("Đã nhấn") }
)
```

Trong ví dụ:

- `padding(16.dp)` tạo khoảng trống quanh nội dung.
- `background(Color.Yellow)` vẽ nền tại phần kích thước mà nó nhận được.
- `clickable { ... }` làm vùng thành phần tại vị trí đó trong chuỗi có thể nhấn.

Một chuỗi modifier là **danh sách có thứ tự và bất biến**. Mỗi lần gọi `.padding(...)`, `.background(...)` hoặc `.clickable(...)` tạo nên chuỗi mới; nó không trực tiếp sửa đối tượng `Modifier` trước đó.

```kotlin
val base = Modifier.padding(8.dp)
val decorated = base.background(Color.LightGray)

// base chỉ chứa padding(8.dp)
// decorated chứa padding(8.dp) rồi background(...)
```

Hãy hình dung modifier xuất hiện **sớm hơn** trong chuỗi tạo một lớp **bên ngoài** những modifier xuất hiện sau:

```text
Modifier
   .padding(16.dp)       <-- lớp ngoài
   .background(Color)    <-- lớp bên trong
   .clickable { ... }    <-- lớp bên trong tiếp theo
   .padding(8.dp)        <-- lớp sát nội dung
          |
          v
       Nội dung
```

Đây là mô hình tư duy hữu ích để hiểu kích thước, màu nền và tương tác; thực tế Compose sử dụng các **modifier node** thuộc nhiều loại (layout, draw, pointer input, semantics...) trong quá trình đo, đặt vị trí, vẽ và xử lý sự kiện. Không phải mọi modifier đều thay đổi kích thước.

### 2.1. Những nhóm modifier thường gặp

| Nhóm | Ví dụ | Tác động điển hình |
| --- | --- | --- |
| Kích thước | `size`, `width`, `height`, `sizeIn`, `fillMaxWidth` | Điều chỉnh constraints và kích thước mà thành phần yêu cầu hoặc nhận. |
| Bố cục/khoảng cách | `padding`, `offset` | Tạo khoảng đệm trong đo đạc hoặc dời vị trí khi đặt thành phần. |
| Vẽ | `background`, `border`, `alpha`, `shadow` | Thay đổi cách hiển thị; thường không thay đổi diện tích đo. |
| Hình dạng | `clip` | Giới hạn vùng vẽ theo hình dạng. |
| Tương tác | `clickable`, `combinedClickable`, `pointerInput` | Xử lý thao tác chạm, nhấn, kéo hoặc cử chỉ tùy biến. |
| Ngữ nghĩa/accessibility | `semantics`, `testTag` | Mô tả thành phần cho dịch vụ hỗ trợ và kiểm thử. |
| Dành cho parent cụ thể | `weight`, `align`, `matchParentSize` | Gửi thông tin bố cục đến `Row`, `Column`, `Box` tương ứng. |

**Nhớ:** Không tồn tại một “thứ tự chuẩn” duy nhất cho mọi chuỗi. Thứ tự đúng phụ thuộc kết quả mong muốn: khoảng trống nằm ngoài màu nền hay ở trong, và vùng trống có được nhấn hay không.

## 3. Padding và background: đổi thứ tự, đổi vùng tô màu

Hãy xem hai `Box` có cùng nội dung nhưng đảo vị trí `padding` và `background`:

### Trường hợp A — Padding ở ngoài background

```kotlin
Box(
    modifier = Modifier
        .padding(16.dp)
        .background(Color(0xFFBBDEFB))
) {
    Text("Bài học", modifier = Modifier.padding(8.dp))
}
```

Vì `padding(16.dp)` nằm **trước** `background`, khoảng đệm 16 dp ở phía ngoài sẽ **không được tô nền xanh**. Background nằm trên vùng được đo sau khi trừ lớp padding ngoài.

```text
┌───────────────────────────┐
│        16 dp trống        │
│  ┌─────────────────────┐  │
│  │    nền xanh nhạt    │  │
│  │       Bài học       │  │
│  └─────────────────────┘  │
│        16 dp trống        │
└───────────────────────────┘
```

### Trường hợp B — Background bao cả padding

```kotlin
Box(
    modifier = Modifier
        .background(Color(0xFFBBDEFB))
        .padding(16.dp)
) {
    Text("Bài học", modifier = Modifier.padding(8.dp))
}
```

`background` nằm **trước** `padding` nên vùng màu xanh bao gồm khoảng đệm 16 dp. Nội dung vẫn cách mép ngoài 16 dp, nhưng màu đã lan vào khoảng đệm.

```text
┌───────────────────────────┐
│      nền xanh nhạt        │
│                           │
│          Bài học          │
│                           │
│      nền xanh nhạt        │
└───────────────────────────┘
```

| Chuỗi | Khoảng trống do `padding` tạo ra | Khi nào dùng |
| --- | --- | --- |
| `padding(16.dp).background(color)` | Nằm **ngoài** vùng nền. | Muốn khoảng cách giữa card và các phần tử khác. |
| `background(color).padding(16.dp)` | Nằm **trong** vùng nền. | Muốn nội dung không sát mép của một card có nền. |

Một card có **cả khoảng cách ngoài lẫn khoảng đệm nội dung** có thể kết hợp:

```kotlin
Modifier
    .padding(horizontal = 16.dp, vertical = 8.dp) // khoảng cách ngoài card
    .background(Color(0xFFBBDEFB))                // nền card
    .padding(16.dp)                               // khoảng cách từ nền tới chữ
```

Đây là lý do Compose không cần một modifier riêng tên `margin`: bạn có thể diễn đạt khoảng cách ngoài bằng `padding` trước modifier tạo nền hoặc tương tác. Nơi đặt `padding` mới là điều quyết định.

## 4. Size và padding: hiểu kích thước ngoài và kích thước bên trong

Giả sử parent có đủ chỗ và không áp ràng buộc kích thước chặt. Với một hộp vuông **100 dp**, phép tính thay đổi theo thứ tự:

### Trường hợp A — Size ở ngoài, padding ở trong

```kotlin
Box(
    modifier = Modifier
        .size(100.dp)
        .padding(16.dp)
        .background(Color.Cyan)
)
```

`size(100.dp)` nằm ở ngoài nên **diện tích ngoài** là 100 × 100 dp. `padding(16.dp)` chiếm 16 dp mỗi cạnh trong hộp đó, để lại vùng được tô màu khoảng:

\[
100 - 16 - 16 = 68\ \text{dp}
\]

Vùng `background` phía trong xấp xỉ **68 × 68 dp**.

### Trường hợp B — Padding ở ngoài, size ở trong

```kotlin
Box(
    modifier = Modifier
        .padding(16.dp)
        .size(100.dp)
        .background(Color.Cyan)
)
```

`padding` giờ bọc bên ngoài một hộp có kích thước được yêu cầu 100 × 100 dp. Kích thước ngoài cần để chứa cả hai lớp là:

\[
100 + 16 + 16 = 132\ \text{dp}
\]

Nếu parent cấp đủ chỗ, hộp ngoài **132 × 132 dp** và vùng nền vẫn khoảng **100 × 100 dp**.

| Chuỗi | Kích thước ngoài, giả sử đủ chỗ | Vùng nền sau modifier |
| --- | ---: | ---: |
| `size(100.dp).padding(16.dp).background(...)` | 100 × 100 dp | 68 × 68 dp |
| `padding(16.dp).size(100.dp).background(...)` | 132 × 132 dp | 100 × 100 dp |

**Cảnh báo về constraints:** Các giá trị ở bảng là kết quả lý tưởng khi parent không giới hạn thêm. Trong Compose, parent gửi các ràng buộc về chiều rộng/chiều cao xuống child. `size` thường yêu cầu kích thước ưu tiên nhưng vẫn phải tôn trọng constraints. Nếu parent chỉ cấp 110 dp, ví dụ cần 132 dp có thể bị co hoặc đo khác kỳ vọng.

### 4.1. size, requiredSize, sizeIn và fillMaxWidth

| Modifier | Chức năng | Lưu ý |
| --- | --- | --- |
| `size(96.dp)` | Yêu cầu chiều rộng và chiều cao ưu tiên 96 dp. | Có thể bị ràng buộc bởi parent. |
| `width(120.dp)` / `height(48.dp)` | Yêu cầu một chiều cụ thể. | Chiều còn lại đo theo nội dung hoặc modifier khác. |
| `sizeIn(minWidth = 48.dp, minHeight = 48.dp)` | Giới hạn tối thiểu/tối đa theo kích thước được truyền. | Hữu ích với thành phần tương tác tùy chỉnh. |
| `fillMaxWidth()` | Yêu cầu chiếm chiều rộng tối đa của constraints nhận được. | Chỉ có ý nghĩa khi parent cung cấp chiều rộng hữu hạn. |
| `requiredSize(96.dp)` | Áp kích thước yêu cầu chặt hơn, kể cả khi xung đột constraints cha. | Compose có thể đưa child vào khung được parent báo cáo theo cơ chế căn giữa; dễ gây tràn/hình thức bất ngờ nếu lạm dụng. |

Ví dụ tương phản vùng nền rộng toàn hàng:

```kotlin
// Nền không phủ khoảng padding ngoài:
Modifier
    .padding(horizontal = 16.dp)
    .fillMaxWidth()
    .background(Color.LightGray)

// Nền phủ cả chiều rộng mà cha cho phép:
Modifier
    .fillMaxWidth()
    .background(Color.LightGray)
    .padding(horizontal = 16.dp)
```

Ở ví dụ đầu, padding bên ngoài làm vùng có nền hẹp hơn chiều rộng cha; ở ví dụ sau, nền chiếm bề rộng đã được fill và nội dung được đẩy vào trong.

## 5. Clickable và padding: đặt vùng nhấn ở đâu?

Đây là tình huống quan trọng nhất khi làm giao diện có nút, danh sách hoặc card.

### 5.1. Clickable đứng trước padding

```kotlin
Text(
    text = "Mở bài học",
    modifier = Modifier
        .clickable { onOpenLesson() }
        .padding(16.dp)
)
```

`clickable` bọc cả khoảng đệm phía trong, nên **vùng nhấn bao gồm phần padding 16 dp** quanh chữ. Người dùng không cần chạm chính xác vào từng pixel của chữ.

### 5.2. Padding đứng trước clickable

```kotlin
Text(
    text = "Mở bài học",
    modifier = Modifier
        .padding(16.dp)
        .clickable { onOpenLesson() }
)
```

Khoảng đệm 16 dp nằm bên ngoài `clickable`, nên phần khoảng trống đó **không thuộc bounds của clickable**. Vùng nhấn chủ yếu bao phần văn bản nằm bên trong.

Các ví dụ `onOpenLesson()` là lời gọi minh họa cho callback do ứng dụng cung cấp. Khi thử thực tế, bạn có thể thay bằng `println("Đã nhấn")` hoặc cập nhật một biến state.

```text
A. clickable -> padding
┌──────────────────────────┐
│    toàn bộ vùng này      │
│        nhấn được         │
│      "Mở bài học"        │
└──────────────────────────┘

B. padding -> clickable
┌──────────────────────────┐
│     khoảng trống ngoài   │
│       ┌───────────┐      │
│       │ có thể    │      │
│       │ nhấn      │      │
│       └───────────┘      │
└──────────────────────────┘
```

Tài liệu Compose chính thức sử dụng chính cặp ví dụ đảo `clickable` và `padding` để giải thích **thứ tự ảnh hưởng vùng tương tác**. Trên thiết bị cảm ứng, hệ thống có thể mở rộng vùng phát hiện chạm tối thiểu cho những thành phần rất nhỏ; khi đó ranh giới nhận chạm thực tế có thể rộng hơn layout bounds. Vì vậy, hãy thiết kế kích thước rõ ràng và kiểm thử trên thiết bị thay vì cố suy đoán chính xác từng pixel từ sơ đồ.

### 5.3. Chọn bố cục cho một card có khoảng cách ngoài và vùng nhấn trong

Với một card danh sách, thường muốn:

1. Giữ khoảng cách 12 dp so với card bên cạnh.
2. Tô màu nền card và bo góc.
3. Cho phép người dùng nhấn khắp phần card, gồm khoảng đệm quanh chữ.
4. Không làm khoảng cách giữa hai card trở thành vùng nhấn của card.

Chuỗi phù hợp:

```kotlin
Modifier
    .padding(12.dp)                 // không thuộc vùng nhấn
    .clip(RoundedCornerShape(12.dp))
    .background(Color(0xFFE3F2FD))
    .clickable { onOpenLesson() }   // card được nhấn
    .padding(16.dp)                 // thuộc vùng nhấn
```

**Nếu muốn khoảng cách ngoài cũng bấm được**, chuyển `clickable` ra trước padding ngoài. Nhưng hãy làm điều đó vì yêu cầu thiết kế, không chỉ để “code gọn”.

## 6. Clip, background, border và vùng tương tác

Một card thường có góc bo. Có hai ý cần tách: **hình dạng được vẽ** và **khu vực nhận cử chỉ**.

### 6.1. Vẽ nền hình bo góc

```kotlin
Modifier
    .clip(RoundedCornerShape(16.dp))
    .background(Color(0xFFDCEEFF))
```

`clip` giới hạn phần vẽ bên trong theo hình dạng bo góc. `background` vẽ màu trong vùng đã được giới hạn đó.

Một cách khác chỉ cần nền bo góc:

```kotlin
Modifier.background(
    color = Color(0xFFDCEEFF),
    shape = RoundedCornerShape(16.dp)
)
```

Hai cách trên có thể trông giống nhau khi chỉ có nền. Tuy nhiên, `background(shape = ...)` tự vẽ màu theo shape; nó **không thay thế hoàn toàn việc clip các nội dung/hiệu ứng khác** như ảnh, ripple hay phần tử con.

### 6.2. Card có ripple và border

```kotlin
Modifier
    .clip(RoundedCornerShape(16.dp))
    .background(Color(0xFFDCEEFF))
    .border(
        width = 1.dp,
        color = Color(0xFF607D8B),
        shape = RoundedCornerShape(16.dp)
    )
    .clickable { onOpenLesson() }
    .padding(16.dp)
```

`clip` trước `clickable` giúp các hiệu ứng vẽ phía trong, gồm indication/ripple khi phù hợp, tuân theo hình dạng bo góc. `border` và `background` cùng dùng một shape để viền khớp với nền.

Không nên suy diễn rằng `clip` làm cho mọi vị trí nằm ngoài hình bo tròn **chắc chắn** không nhận sự kiện chạm. Hit testing còn phụ thuộc bounds của các modifier xử lý pointer input và cơ chế mở rộng vùng chạm. Nếu sản phẩm có yêu cầu tương tác theo hình dạng chính xác, cần kiểm thử và thiết kế xử lý input riêng.

**Ưu tiên thành phần Material khi thích hợp:** `Surface(onClick = ..., shape = ...)`, `Card(onClick = ...)`, `Button` hay `IconButton` đã có các cơ chế tương tác và semantics được xây dựng để tái sử dụng. Bạn vẫn có thể truyền `modifier` vào chúng để kiểm soát khoảng cách ngoài.

## 7. Vùng chạm tối thiểu và khả năng tiếp cận

Một biểu tượng chỉ rộng 20–24 dp có thể dễ nhìn nhưng quá nhỏ để chạm chính xác. Hướng dẫn accessibility của Android/Material khuyến nghị vùng tương tác tối thiểu khoảng **48 × 48 dp**.

### 7.1. Mở rộng vùng nhấn cho biểu tượng

Nếu sử dụng thành phần tương tác tự tạo, đặt kích thước tối thiểu **trước hoặc tại tầng cần bấm**:

```kotlin
Box(
    modifier = Modifier
        .sizeIn(minWidth = 48.dp, minHeight = 48.dp)
        .clickable(
            role = Role.Button,
            onClick = onOpenLesson
        ),
    contentAlignment = Alignment.Center
) {
    Icon(
        imageVector = Icons.Default.Info,
        contentDescription = null,
        modifier = Modifier.size(24.dp)
    )
}
```

`Role.Button` nói rõ đây là điều khiển dạng nút. Vì `Icon` có `contentDescription = null`, bạn cần **tên truy cập có nghĩa** cho điều khiển bấm, chẳng hạn:

```kotlin
Modifier
    .sizeIn(minWidth = 48.dp, minHeight = 48.dp)
    .semantics { contentDescription = "Xem thông tin bài học" }
    .clickable(role = Role.Button, onClick = onOpenLesson)
```

Hai đoạn ở trên minh họa modifier của một nút biểu tượng. Khi dùng các đoạn riêng lẻ, import các API Compose tương ứng và cung cấp callback `onOpenLesson`. Trong sản phẩm, cách đơn giản hơn là:

```kotlin
IconButton(onClick = onOpenLesson) {
    Icon(
        imageVector = Icons.Default.Info,
        contentDescription = "Xem thông tin bài học"
    )
}
```

`IconButton` của Material đã xử lý nhiều mặc định về kích thước chạm và semantics. Khi thiết kế UI có hỗ trợ TalkBack, nên kiểm tra cả việc điều khiển được đọc bằng tên phù hợp, vai trò nút và hành vi khi được kích hoạt bằng công cụ hỗ trợ.

**Lưu ý:** Bản thân `Modifier.clickable` đã cung cấp nhiều semantics tương tác (bao gồm khả năng kích hoạt và thông tin enabled). Khi thêm `semantics`, hãy tránh lặp hoặc ghi đè nhầm hành vi truy cập. Một ô bấm có chữ đọc được thường **không cần** tự thêm `contentDescription` trùng với chữ đã hiển thị.

### 7.2. Vì sao khoảng cách ngoài không nên là vùng chạm?

Giả sử hai card đứng sát nhau. Nếu `clickable` bao cả khoảng cách ngoài giữa các card, vùng chạm có thể nằm sát vùng của card khác và gây nhầm cho người dùng. Chuỗi `padding(ngoài).clickable(...).padding(trong)` giúp định nghĩa rõ ranh giới card.

Hệ thống Compose có thể mở rộng vùng chạm nhỏ để hỗ trợ accessibility, vì vậy **48 dp là khuyến nghị thiết kế**, không phải công thức tuyệt đối để tính từng pixel trong mọi trường hợp.

## 8. Modifier ảnh hưởng layout khác với chỉ dời hình vẽ

### 8.1. Padding có tham gia đo đạc

`padding(start = 16.dp)` yêu cầu khoảng trống bên trong bounds, khiến constraints chuyển cho nội dung bị điều chỉnh. Parent có thể dựa trên kết quả đo đó để đặt phần tử kế tiếp.

### 8.2. Offset thay đổi vị trí mà không tăng phần chỗ được dành

```kotlin
Row {
    Text(
        "A",
        modifier = Modifier.offset(x = 16.dp)
    )
    Text("B")
}
```

`offset(x = 16.dp)` dời cách đặt `Text("A")` sang phải nhưng **không tăng kích thước đo mà Row dành riêng cho A**. Vì thế A có thể đến gần hoặc chồng lên B.

So với:

```kotlin
Row {
    Text(
        "A",
        modifier = Modifier.padding(start = 16.dp)
    )
    Text("B")
}
```

`padding` làm khoảng trống trở thành một phần của kết quả đo layout. Parent có thể dành nhiều chỗ hơn trước khi đặt B.

Khi chỉ muốn tạo khoảng cách bố cục, dùng `padding`, `Spacer` hoặc `Arrangement.spacedBy(...)`. Dùng `offset` cho thay đổi vị trí có chủ đích, chẳng hạn badge nằm lệch khỏi biểu tượng hoặc chuyển động nhẹ có kiểm soát.

### 8.3. Alpha, graphicsLayer và kích thước

`Modifier.alpha(0.5f)` điều chỉnh độ trong suốt khi vẽ, thường không làm thành phần nhỏ lại trong layout. Một thành phần vô hình vì `alpha(0f)` không đồng nghĩa với việc nó đã bị bỏ khỏi bố cục hoặc hoàn toàn mất tương tác.

Khi cần thực sự loại bỏ một thành phần khỏi giao diện, nên dùng điều kiện composition:

```kotlin
if (showHint) {
    Text("Gợi ý", modifier = Modifier.padding(8.dp))
}
```

Khi cần thay đổi vị trí hoặc kích thước theo animation, cũng nên phân biệt giữa tác động ở **bước layout** và **bước vẽ** để tránh nội dung bị chồng lấn.

## 9. Modifier theo scope: weight và align

Một số modifier chỉ tồn tại trong phạm vi mà layout cha cung cấp. Ví dụ:

```kotlin
Row(modifier = Modifier.fillMaxWidth()) {
    Text(
        text = "Tên bài học có thể dài",
        modifier = Modifier.weight(1f)
    )
    Text(text = "Xem")
}
```

`weight(1f)` thuộc `RowScope`; nó cho phép Text đầu tiên sử dụng phần chiều rộng còn lại theo quy tắc của Row. Trong `ColumnScope`, `weight` tác động đến chiều cao theo trục chính của Column.

Với Box:

```kotlin
Box(modifier = Modifier.size(120.dp)) {
    Text(
        text = "Góc",
        modifier = Modifier.align(Alignment.BottomEnd)
    )
}
```

`align` ở đây là phần mở rộng thuộc `BoxScope`. Không thể kỳ vọng đặt `Modifier.weight(1f)` lên thành phần tùy ý ở ngoài `Row`/`Column` hoặc dùng `BoxScope.align` ở mọi vị trí trong file.

**Phân biệt:** `weight`, `align`, `matchParentSize` là *parent-data modifiers*: chúng gửi thông tin cho cha thích hợp. Thứ tự của chúng so với các modifier khác có thể vẫn ảnh hưởng cách bố cục được đo, nhưng chúng **không** biến mọi layout thành Row/Box.

## 10. Ví dụ hoàn chỉnh: Card bài học bấm được

**Tình huống:** Ứng dụng học Android bằng Kotlin và Compose hiển thị danh sách bài. Mỗi card cần chiếm chiều ngang còn lại, cách card khác 8 dp theo chiều dọc, có bo góc, nền, vùng nhấn bao cả padding nội dung và chiều cao tối thiểu dễ chạm.

Tạo một file Kotlin, ví dụ `LessonCards.kt`, trong package phù hợp với dự án. Ví dụ độc lập với ViewModel để tập trung vào Modifier:

```kotlin
package com.example.learning

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp

@Composable
fun LessonCard(
    title: String,
    summary: String,
    onOpen: () -> Unit,
    modifier: Modifier = Modifier
) {
    Row(
        modifier = modifier
            .padding(horizontal = 16.dp, vertical = 8.dp)
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(MaterialTheme.colorScheme.surfaceVariant)
            .clickable(
                role = Role.Button,
                onClick = onOpen
            )
            .defaultMinSize(minHeight = 48.dp)
            .padding(16.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.titleMedium
            )
            Text(
                text = summary,
                style = MaterialTheme.typography.bodyMedium
            )
        }
    }
}

@Composable
fun LessonCardsScreen() {
    var selected by rememberSaveable {
        mutableStateOf("Chưa chọn bài học")
    }

    Column(modifier = Modifier.fillMaxSize()) {
        Text(
            text = selected,
            modifier = Modifier.padding(16.dp),
            style = MaterialTheme.typography.titleMedium
        )

        LessonCard(
            title = "Kotlin thực hành",
            summary = "Hàm, class, null-safety",
            onOpen = { selected = "Đã chọn Kotlin thực hành" }
        )
        LessonCard(
            title = "Nền tảng Compose",
            summary = "Modifier, state, layout",
            onOpen = { selected = "Đã chọn Nền tảng Compose" }
        )
    }
}

@Preview(showBackground = true)
@Composable
private fun LessonCardsPreview() {
    MaterialTheme {
        LessonCardsScreen()
    }
}
```

Để thử trên thiết bị, gọi `LessonCardsScreen()` trong `setContent { MaterialTheme { ... } }` của Activity. Nếu dự án dùng theme riêng, đặt màn hình vào theme Compose đang có. Mã không yêu cầu mạng hoặc cơ sở dữ liệu.

### 10.1. Đọc chuỗi modifier của LessonCard

```text
modifier                    <- nơi gọi có thể truyền vào
  .padding(16 dp, 8 dp)      <- khoảng cách ngoài card, không bấm được
  .fillMaxWidth()            <- chiếm bề ngang có sẵn sau padding ngoài
  .clip(shape)               <- giới hạn phần vẽ trong card theo góc bo
  .background(color)         <- tô nền card
  .clickable(onOpen)         <- vùng tương tác của card
  .defaultMinSize(48 dp)     <- ưu tiên chiều cao tối thiểu
  .padding(16 dp)            <- padding trong, thuộc vùng clickable
  -> Row -> Column -> Text   <- nội dung
```

Những điểm cần kiểm tra trên màn hình:

- Hai card cách nhau bởi khoảng trống ngoài card.
- Toàn bộ nền card có thể nhấn, kể cả vị trí sát trong mép card và ngoài chữ.
- Phần trống giữa các card không thuộc bounds `clickable` của card.
- Khi nhấn card, dòng trạng thái phía trên đổi theo card được chọn.
- Nếu tiêu đề dài hơn, Row/Column mở rộng theo quy tắc layout thay vì ép toàn bộ nội dung vào vùng quá nhỏ.

### 10.2. Vì sao tham số modifier giúp tái sử dụng?

```kotlin
@Composable
fun LessonCard(
    title: String,
    summary: String,
    onOpen: () -> Unit,
    modifier: Modifier = Modifier
)
```

Nơi dùng có thể thêm modifier:

```kotlin
LessonCard(
    title = "Coroutine",
    summary = "Vòng đời và hủy tác vụ",
    onOpen = onOpenCoroutine,
    modifier = Modifier.padding(top = 8.dp)
)
```

Khi thành phần viết `modifier.padding(...).fillMaxWidth()...`, modifier do caller truyền vào được đặt **ở đầu chuỗi**. Vì thế padding ngoài từ caller cũng nằm ngoài card. Đây là mẫu thiết kế được Android Developers khuyến nghị: composable tái sử dụng thường nên có một tham số `modifier: Modifier = Modifier` và truyền nó vào thành phần gốc phát sinh UI. Một số composable có nhiều vùng nội bộ có thể có thêm tham số riêng khi thực sự cần.

### 10.3. Kết nối với ViewModel và luồng dữ liệu

Trong ứng dụng thật, danh sách bài có thể được cung cấp bởi `StateFlow` từ ViewModel:

```kotlin
@Composable
fun LessonsFromViewModel(
    titles: List<String>,
    onOpen: (String) -> Unit
) {
    Column {
        titles.forEach { title ->
            LessonCard(
                title = title,
                summary = "Mở nội dung bài",
                onOpen = { onOpen(title) }
            )
        }
    }
}
```

Ở ví dụ này, ViewModel sẽ chịu trách nhiệm chuẩn bị state, còn `LessonCard` nhận dữ liệu và callback. Khi xây dựng màn hình có nhiều mục, thường nên dùng `LazyColumn` với key ổn định thay cho `Column` để hiển thị danh sách dài; điều đó không thay đổi quy tắc thứ tự `Modifier`.

Trong lộ trình rộng hơn, dữ liệu có thể đến từ Room, API mạng, đồng bộ offline hoặc WorkManager. Những lựa chọn dữ liệu không làm thay đổi quy tắc quan trọng của UI: **Modifier quyết định kích thước và cách chạm, còn ViewModel/repository quyết định dữ liệu và hành vi nghiệp vụ.**

## 11. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Nền card không phủ hết khoảng cách giữa chữ và mép ngoài. | `padding` đặt trước `background`. | Đưa padding cần tô màu vào phía sau `background`; giữ padding khoảng cách card ở ngoài. |
| Bấm gần chữ không phản hồi dù vùng card có nền. | `clickable` nằm sau padding nội dung hoặc đang bọc sai composable. | Đặt `clickable` trước padding bên trong; kiểm tra chính xác vùng bấm. |
| Khoảng trống giữa hai card cũng bấm được. | `clickable` bọc cả padding ngoài. | Đưa padding khoảng cách giữa các card lên trước `clickable`. |
| Hộp yêu cầu 100 dp nhưng đo lớn hơn. | `padding` bên ngoài `size` hoặc parent áp constraints khác. | Đọc chuỗi từ ngoài vào trong; xác định kích thước ngoài và trong. |
| `size(100.dp)` không ra đúng 100 dp. | Ràng buộc của parent giới hạn kích thước. | Kiểm tra `Row`/`Column`/`Box` cha, dùng `sizeIn` hoặc thay bố cục; tránh lạm dụng `requiredSize`. |
| Nền được bo nhưng ripple/ảnh con vẫn có dạng vuông. | Chỉ dùng `background(shape = ...)` mà chưa clip vùng vẽ phù hợp. | Dùng `clip(shape)` đúng vị trí hoặc component Material có shape. |
| Biểu tượng nhỏ, khó bấm và TalkBack không đọc được hành động. | Vùng chạm quá nhỏ hoặc thiếu semantics. | Ưu tiên `IconButton`; nếu tự tạo dùng vùng ≥48 dp, role và mô tả có nghĩa. |
| Chữ dời sang phải nhưng phần tử tiếp theo chồng lên. | Sử dụng `offset` thay cho khoảng cách tham gia đo. | Dùng `padding`/`Spacer`/`Arrangement.spacedBy` nếu muốn dành chỗ. |
| Không gọi được `Modifier.weight` ở nơi bất kỳ. | `weight` cần `RowScope` hoặc `ColumnScope`. | Đặt phần tử có modifier trong đúng parent; kiểm tra receiver scope. |
| Mỗi lần màn hình recompose lại phát sinh xử lý nghiệp vụ. | Gọi hàm có side effect trực tiếp trong thân composable. | Đưa state, sự kiện vào ViewModel và callback; dùng `LaunchedEffect` khi cần hiệu ứng theo composition. |
| Nút trông vô hiệu hóa nhưng vẫn bấm được. | Chỉ đổi `alpha`/màu mà không thay đổi hành vi. | Truyền `enabled` cho Button/`clickable` hoặc không gắn tương tác khi vô hiệu hóa. |

**Quy tắc chẩn đoán:** Hãy lần theo chuỗi modifier, đánh dấu những bước nào thay đổi kích thước, những bước nào vẽ nền/clip và bước nào gắn pointer input. Đừng sửa thứ tự bằng thử ngẫu nhiên khi chưa biết vùng tương tác mong muốn.

## 12. Kiểm tra trong Android Studio và trên thiết bị

### 12.1. Dùng Preview để so sánh hai chuỗi

Tạo một composable nhỏ:

```kotlin
@Preview(showBackground = true)
@Composable
fun ModifierOrderPreview() {
    Column {
        Box(
            Modifier
                .padding(12.dp)
                .background(Color.Cyan)
                .padding(12.dp)
        ) {
            Text("Padding ở ngoài nền")
        }
        Box(
            Modifier
                .background(Color.Cyan)
                .padding(24.dp)
        ) {
            Text("Nền phủ padding")
        }
    }
}
```

Khi ghép vào một tệp Kotlin, bổ sung các import cho `@Composable`, `@Preview`, `Column`, `Box`, `Modifier`, `Color` và `dp`. Cả hai minh họa đều hợp lệ; hãy quan sát vùng nền và khoảng cách giữa nền với chữ.

### 12.2. Kiểm tra vùng nhấn

1. Chạy màn hình `LessonCardsScreen()` trên emulator hoặc điện thoại.
2. Chạm chính giữa chữ của mỗi card.
3. Chạm vùng nền gần mép card nhưng ngoài chữ.
4. Chạm khoảng trống nằm giữa các card.
5. Đổi thứ tự `clickable` và padding ngoài để quan sát sự khác biệt.

Với UI test, có thể dùng `androidx.compose.ui.test` và `createComposeRule()` để kiểm tra callback:

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class LessonCardTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun tappingCardCallsHandler() {
        var clickCount = 0
        rule.setContent {
            MaterialTheme {
                LessonCard(
                    title = "Kotlin thực hành",
                    summary = "Kotlin và Compose",
                    onOpen = { clickCount++ }
                )
            }
        }

        rule.onNodeWithText("Kotlin thực hành").performClick()
        rule.runOnIdle { assertEquals(1, clickCount) }
    }
}
```

Đây là **instrumented Compose UI test**: đặt trong `androidTest`, chạy trên thiết bị/emulator có cấu hình `androidx.compose.ui:ui-test-junit4` và test runner phù hợp. Nó kiểm tra callback có hoạt động, **chưa đo toàn bộ hình học vùng nhấn**. Nếu muốn kiểm tra vùng nhấn sát mép, có thể bổ sung kiểm thử tọa độ bằng API cảm ứng Compose và xác minh dưới điều kiện layout cụ thể.

### 12.3. Dùng Layout Inspector và Accessibility

Trong Android Studio, chạy ứng dụng ở chế độ debug và mở **Layout Inspector** (tên/vị trí menu có thể khác giữa các phiên bản IDE). Chọn composable và quan sát cây UI, kích thước thực tế cùng các thông tin mà công cụ cung cấp.

Đối với vùng chạm và thứ tự draw, Layout Inspector giúp định vị đối tượng đang được đo/vẽ; kết quả vẫn cần kiểm tra trực tiếp bằng thao tác. Bật TalkBack trên thiết bị kiểm thử để xem tên và vai trò các thành phần tương tác có dễ hiểu không.

**Đừng kết luận “đã đủ 48 dp” chỉ bằng mắt.** Các thành phần nhỏ và các modifier có mở rộng vùng input có thể có khác biệt giữa kích thước hiển thị, layout bounds và touch target thực tế.

## 13. Bài thực hành: Thiết kế thẻ khóa học có vùng nhấn rõ ràng

**Tình huống:** Bạn đang làm màn hình danh sách khóa học Android. Mỗi thẻ có tên khóa học, mô tả ngắn và hành động mở chi tiết. Hệ thống yêu cầu thẻ được bo góc, có nền xanh nhạt, cách cạnh màn hình 16 dp và cách các thẻ khác 8 dp theo chiều dọc. Khoảng đệm giữa nội dung với mép thẻ là 12 dp. Toàn bộ vùng nền của thẻ phải nhấn được, còn vùng trống ngoài thẻ không được chủ động gắn click.

### Yêu cầu triển khai

1. Viết composable `CourseCard(title, description, onOpen, modifier = Modifier)`.
2. Dùng `Row` hoặc `Column` để hiển thị hai dòng chữ.
3. Sắp xếp các modifier: padding ngoài theo yêu cầu, `fillMaxWidth`, `clip` với bán kính 12 dp, `background`, `clickable` và padding trong 12 dp.
4. Đảm bảo chiều cao vùng tương tác của card tối thiểu 48 dp khi nội dung ngắn.
5. Tạo hai thẻ để kiểm tra khoảng cách; khi bấm một thẻ, cập nhật dòng trạng thái trên màn hình bằng `rememberSaveable` hoặc callback lên ViewModel.
6. Hoán đổi `clickable` với padding trong và kiểm tra mức độ dễ bấm; hoán đổi `background` với padding ngoài và quan sát vùng màu.
7. Giải thích vì sao `Modifier.offset(y = 8.dp)` không hoàn toàn tương đương với `Modifier.padding(top = 8.dp)` khi bố trí nhiều card.

### Bảng tự đối chiếu

| Tiêu chí | Dấu hiệu đạt |
| --- | --- |
| Vùng nền | Nền xanh và bo góc đúng phần card, không phủ khoảng cách ngoài. |
| Khoảng cách | Card cách cạnh màn hình 16 dp; khoảng cách giữa card theo thiết kế. |
| Nội dung | Có 12 dp khoảng đệm tính từ mép nền đến chữ. |
| Vùng nhấn | Chạm vào phần nền ngoài chữ vẫn kích hoạt thẻ; khoảng trống ngoài không gắn click trực tiếp. |
| Kích thước | Thẻ ngắn vẫn có vùng tương tác tối thiểu 48 dp. |
| Khả năng tiếp cận | Điều khiển có vai trò phù hợp và tên dễ hiểu; không có vùng nhấn bé khó thao tác. |
| Tái sử dụng | Composable chấp nhận `modifier: Modifier = Modifier` và callback. |

### Gợi ý lời giải sau khi tự làm

Một chuỗi hợp lý là:

```kotlin
modifier
    .padding(horizontal = 16.dp, vertical = 4.dp)
    .fillMaxWidth()
    .clip(RoundedCornerShape(12.dp))
    .background(Color(0xFFDDEEFF))
    .clickable(role = Role.Button, onClick = onOpen)
    .defaultMinSize(minHeight = 48.dp)
    .padding(12.dp)
```

Lời giải dùng khoảng cách ngoài theo chiều dọc **4 dp cho mỗi thẻ**; nếu hai thẻ liền nhau trong Column, tổng khoảng cách giữa nền hai thẻ là 4 + 4 = **8 dp**, khi không có spacing khác từ parent. Nếu bạn sử dụng `Arrangement.spacedBy(8.dp)` ở parent, hãy tính lại padding để tránh cộng đôi khoảng cách.

Nếu thẻ được đặt trong danh sách dài, dùng `LazyColumn` có `contentPadding` và `verticalArrangement` phù hợp; mỗi item không cần tự cộng toàn bộ padding ở cả hai cấp.

## 14. Câu hỏi tự kiểm tra

**1. Hai chuỗi này có giống nhau không?**  
`Modifier.padding(12.dp).background(Color.Red)` và `Modifier.background(Color.Red).padding(12.dp)`.

Không. Chuỗi đầu đặt khoảng trống ngoài vùng màu; chuỗi sau tô cả vùng padding phía trong.

**2. Với `size(100.dp).padding(10.dp).background(Color.Blue)` và parent đủ rộng, vùng nền có kích thước xấp xỉ bao nhiêu?**

Khoảng **80 × 80 dp** vì 100 − 10 − 10 = 80 dp mỗi chiều.

**3. Nếu đảo thành `padding(10.dp).size(100.dp).background(Color.Blue)` thì kích thước ngoài xấp xỉ bao nhiêu?**

Khoảng **120 × 120 dp**, nếu constraints cho phép.

**4. Muốn khoảng đệm quanh chữ cũng bấm được, nên đặt `clickable` ở trước hay sau `padding` đó?**

Đặt `clickable` **trước** padding cần bấm được.

**5. `Modifier.background(shape = ...)` có tự động clip mọi nội dung và ripple theo shape không?**

Không. Nó chủ yếu vẽ nền theo shape. Với yêu cầu clipping các lớp vẽ phía trong, hãy dùng `clip` đúng vị trí hoặc component Material phù hợp.

**6. Vì sao không dùng `alpha(0f)` để thay thế việc loại bỏ phần tử khỏi giao diện?**

Vì alpha chỉ ảnh hưởng hiển thị; phần tử vẫn có thể chiếm chỗ và tham gia tương tác.

**7. `weight` có dùng ở bất cứ composable nào không?**

Không. Nó cần ngữ cảnh `RowScope` hoặc `ColumnScope` tương ứng.

**8. Khi lấy trạng thái từ ViewModel hoặc Room, thứ tự modifier có trở nên không quan trọng không?**

Không. Nguồn dữ liệu quyết định nội dung; chuỗi modifier vẫn quyết định kích thước, cách vẽ và vùng tương tác của UI.

## 15. Tài liệu tham khảo

Các API và giao diện công cụ có thể thay đổi theo phiên bản Jetpack Compose và Android Studio. Tài liệu chính thức để đối chiếu:

- [Compose modifiers — Android Developers](https://developer.android.com/develop/ui/compose/modifiers): khái niệm modifier, thứ tự `clickable`/`padding`, `size` và cơ chế tái sử dụng.
- [List of Compose modifiers](https://developer.android.com/develop/ui/compose/modifiers-list): tra cứu các modifier có sẵn và phạm vi sử dụng.
- [Compose layout basics](https://developer.android.com/develop/ui/compose/layouts/basics): bố cục, constraints, `Row`, `Column`, `Box` và các thay đổi kích thước.
- [Compose accessibility — API defaults](https://developer.android.com/develop/ui/compose/accessibility/api-defaults): semantics và kích thước vùng tương tác.
- [Accessibility in Jetpack Compose codelab](https://developer.android.com/codelabs/jetpack-compose-accessibility): thực hành cải thiện vùng chạm và hỗ trợ người dùng.
- [Tap and press gestures](https://developer.android.com/develop/ui/compose/touch-input/pointer-input/tap-and-press): tương tác `clickable` và cách xử lý gesture.
- [Compose UI testing](https://developer.android.com/develop/ui/compose/testing): kiểm thử hành vi màn hình, semantics và các thao tác nhấn.

**Ghi nhớ:** **Đọc chuỗi `Modifier` từ ngoài vào trong.** `padding` trước `background` tạo khoảng trống bên ngoài màu; `background` trước `padding` tô cả khoảng đệm; `clickable` trước `padding` bao vùng đệm vào vùng nhấn, còn `padding` trước `clickable` để khoảng đệm ngoài vùng nhấn. Kết hợp quy tắc này với constraints của parent, kích thước vùng chạm và kiểm thử thực tế để tạo màn hình Android bằng Compose có bố cục rõ ràng, tương tác dễ dùng.
