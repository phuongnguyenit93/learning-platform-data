# Đọc layout XML và quan hệ giữa View với ViewGroup

> **Chương:** Views và XML  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức màn hình bằng ViewModel và Flow, lưu ghi chú với Room, đồng bộ offline bằng WorkManager, kiểm thử trên thiết bị và phát hành qua Google Play.

Jetpack Compose là cách xây dựng giao diện phổ biến trong các ứng dụng Android hiện đại, nhưng nhiều dự án vẫn chứa màn hình được khai báo bằng **XML Views**: biểu mẫu đăng nhập, danh sách ghi chú cũ, thanh công cụ, custom View, hoặc màn hình cần được bảo trì khi chuyển dần sang Compose. Đọc được một tệp `res/layout/*.xml` là kỹ năng quan trọng để hiểu **màn hình được tổ chức như thế nào** và tìm ra nguyên nhân lỗi hiển thị, thay vì chỉ chỉnh thuộc tính theo thử–sai.

Hãy tưởng tượng ứng dụng ghi chú có tiêu đề, số lượng ghi chú, vùng danh sách cuộn và nút mở ghi chú đầu tiên. Ta sẽ đọc layout XML từ ngoài vào trong, biến cấu trúc lồng thẻ thành **cây View/ViewGroup**, giải thích ai chịu trách nhiệm đo và bố trí phần tử, sau đó gắn một Activity Kotlin để kiểm tra giao diện thật. Về sau, dữ liệu có thể tới từ ViewModel/Room thay vì dữ liệu mẫu; quan hệ cha–con của layout vẫn hoạt động theo những quy tắc cơ bản này.

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt `View`, `ViewGroup` và đối tượng được tạo từ một tệp layout XML.
2. Đọc một tệp XML từ thẻ gốc, namespace, thuộc tính tới các thẻ con; chuyển nó thành cây giao diện có thứ bậc.
3. Giải thích vai trò của `layout_width`, `layout_height`, `match_parent`, `wrap_content`, `dp`, `sp` và `layout_weight`.
4. Hiểu rằng **ViewGroup cha quyết định cách diễn giải layout params của View con**, đặc biệt với `LinearLayout`, `FrameLayout`, `ScrollView` và `ConstraintLayout`.
5. Tạo một layout màn ghi chú bằng XML và liên kết với `ComponentActivity` bằng `setContentView`, `findViewById` hoặc View Binding.
6. Đọc cây View lúc chạy bằng Layout Inspector, nhận diện tình huống cuộn không được, layout chồng nhau hoặc tham chiếu sai `id`.
7. Giải thích ranh giới giữa XML Views và Jetpack Compose; biết vị trí dùng `AndroidView`/`ComposeView` khi cần chuyển đổi từng phần.

## 1. View là gì? ViewGroup là gì?

Trong hệ thống giao diện Android dựa trên Views:

- **`View`** là thành phần nền tảng có thể được đo, bố trí, vẽ và nhận tương tác. Ví dụ: `TextView` hiển thị văn bản, `Button` thực hiện hành động, `ImageView` hiển thị ảnh, `EditText` cho phép nhập.
- **`ViewGroup`** là một `View` đặc biệt có khả năng **chứa các View con** và tham gia đo/bố trí chúng. Ví dụ: `LinearLayout`, `FrameLayout`, `ScrollView`, `ConstraintLayout`.
- **Cây View** có một View gốc (root) rồi các View con lồng nhau. Mỗi View có nhiều nhất một `parent` trực tiếp khi đang được gắn trong một cây; root của layout XML có thể được gắn tiếp vào một container do Activity/Window sở hữu.

```mermaid
flowchart TD
    A["Root: LinearLayout — ViewGroup"] --> B["TextView: tiêu đề — View"]
    A --> C["TextView: số ghi chú — View"]
    A --> D["ScrollView — ViewGroup"]
    D --> E["LinearLayout: nội dung — ViewGroup"]
    E --> F["TextView: ghi chú 101"]
    E --> G["TextView: ghi chú 102"]
    E --> H["TextView: ghi chú 103"]
    A --> I["TextView: trạng thái"]
    A --> J["Button: mở ghi chú đầu"]
```

Trong sơ đồ, `TextView` và `Button` là **lá** của cây; `LinearLayout` và `ScrollView` tạo các nhánh chứa con. Khi bạn tìm `firstNoteText`, hãy đi theo quan hệ root → vùng cuộn → content → ghi chú đầu tiên, không nghĩ rằng nó đứng cùng cấp với nút ở cuối màn hình.

### Phân biệt thẻ XML, class và instance

```xml
<TextView
    android:id="@+id/titleText"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:text="Ghi chú của tôi" />
```

Đây là một **khai báo XML**. Khi Activity gọi `setContentView(R.layout.activity_notes)` hoặc inflater dựng layout, Android tạo một **instance `TextView` thật** và gán các thuộc tính tương ứng. XML không phải mã Kotlin để thực hiện hành động; hành vi xử lý click, dữ liệu động hay gọi repository thường được kết nối qua Kotlin/Java, View Binding hoặc Data Binding tùy dự án.

Cần chú ý: `ViewGroup` cũng **là một View** theo hệ phân cấp class, nhưng có thêm khả năng quản lý con. Một View như `TextView` không thể chứa một thẻ `Button` bên trong để Android dựng nó làm con. Nếu muốn các phần tử nằm cạnh nhau, đặt chúng trong một ViewGroup phù hợp.

## 2. Cách đọc một layout XML từ trên xuống

Một tệp layout Android thường nằm ở `app/src/main/res/layout/activity_notes.xml`. Cú pháp thường có khai báo XML, một phần tử gốc và các phần tử con:

```xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="16dp">

    <TextView
        android:id="@+id/titleText"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="@string/notes_title" />

</LinearLayout>
```

Đọc theo thứ tự sau:

1. **Root:** `<LinearLayout>` là ViewGroup bao cả màn hình trong ví dụ.
2. **Namespace:** `xmlns:android` cung cấp tiền tố `android:`; `xmlns:tools` cung cấp thuộc tính hỗ trợ công cụ thiết kế.
3. **Kích thước root:** `layout_width/height="match_parent"` yêu cầu root dùng phần không gian được parent bên ngoài cho phép, không nhất thiết đồng nghĩa “vẽ đè lên system bars”.
4. **Quy tắc con:** `orientation="vertical"` khiến các con trực tiếp của LinearLayout xếp theo chiều dọc.
5. **Khoảng đệm:** `padding="16dp"` đặt khoảng cách từ biên trong root tới nội dung con.
6. **Thẻ con:** `TextView` có ID `titleText`, chiều rộng chiếm không gian khả dụng theo chiều ngang, chiều cao vừa nội dung, và văn bản lấy từ resource.

| Cú pháp | Cách đọc | Ghi chú |
| --- | --- | --- |
| `<LinearLayout> ... </LinearLayout>` | ViewGroup có thẻ mở/đóng, chứa các con. | Tên class hoặc tag tương ứng sẽ được inflate thành View. |
| `<TextView ... />` | Một View không có phần tử con XML. | Dấu `/>` đóng thẻ ngắn gọn. |
| `android:layout_width="match_parent"` | Yêu cầu chiều rộng dựa trên giới hạn cha. | Được diễn giải trong quá trình layout, không phải kích thước pixel cố định. |
| `android:text="@string/notes_title"` | Tham chiếu tài nguyên văn bản. | Tốt cho dịch thuật và thống nhất nội dung. |
| `android:id="@+id/titleText"` | Khai báo một ID tài nguyên cho View. | Có thể tìm bằng `R.id.titleText` hoặc View Binding. |
| `tools:text="3 ghi chú"` | Dữ liệu mẫu để xem trước trong editor. | Không phải giá trị runtime của `android:text`. |
| `android:padding="16dp"` | Khoảng cách **bên trong** View. | Khác `layout_margin*`: khoảng cách **bên ngoài** View do layout params/cha xử lý. |

### Các namespace thường gặp

- `android:`: thuộc tính hệ thống như `text`, `id`, `layout_width`.
- `app:`: các thuộc tính từ thư viện hoặc custom view; ví dụ `app:layout_constraintTop_toTopOf="parent"` khi dùng `ConstraintLayout`. Cần khai báo `xmlns:app="http://schemas.android.com/apk/res-auto"`.
- `tools:`: dữ liệu và gợi ý thiết kế trong Android Studio, ví dụ `tools:text`, `tools:visibility`. Chúng **không thay thế** logic cung cấp dữ liệu khi chạy.

Không tự nghĩ rằng mọi tag đều dùng được mọi `android:...` hoặc `app:...`: một thuộc tính có tác dụng hay không phụ thuộc View, ViewGroup và thư viện liên quan.

### ID của View và ID của resource layout

`R.layout.activity_notes` trỏ tới **tệp layout**; `R.id.titleText` trỏ tới **View bên trong cây**. Chúng là hai loại resource khác nhau:

```kotlin
setContentView(R.layout.activity_notes)
val titleView = findViewById<TextView>(R.id.titleText)
```

Nếu gọi `findViewById` trước `setContentView` trên cây View chưa được dựng, hoặc tìm `id` không có trong content view của Activity, kết quả có thể là null và dẫn tới lỗi khi sử dụng. Khi XML thuộc một Fragment, phải tìm View trong **root View hiện tại của Fragment**, không nhất thiết là root Activity.

## 3. Quan hệ cha–con quyết định vị trí hiển thị

Android không đặt View chỉ theo thứ tự xuất hiện trong tệp XML như một danh sách độc lập. **Mỗi ViewGroup thực hiện thuật toán đo và bố trí con của riêng nó**.

Ví dụ cùng hai TextView:

```xml
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical">

    <TextView
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="A" />

    <TextView
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="B" />
</LinearLayout>
```

Trong `LinearLayout` có `orientation="vertical"`, A đứng **trên** B. Nếu đổi `orientation="horizontal"`, A và B nằm **cạnh nhau** theo chiều ngang (có thể chịu ảnh hưởng layout direction và các thuộc tính khác).

Nhưng nếu chuyển hai TextView thành con của `FrameLayout`, chúng thường có thể **chồng lên nhau** vì FrameLayout thiết kế cho việc đặt các con trong cùng một vùng theo gravity/quy tắc riêng. Hai TextView vẫn là View giống nhau; **thay cha làm thay đổi cách bố trí**.

### Đọc đúng cấp lồng nhau

```xml
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical">

    <TextView
        android:id="@+id/label"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="Tiêu đề" />

    <FrameLayout
        android:id="@+id/contentBox"
        android:layout_width="match_parent"
        android:layout_height="120dp">

        <TextView
            android:id="@+id/innerText"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_gravity="center"
            android:text="Nằm trong FrameLayout" />
    </FrameLayout>
</LinearLayout>
```

Cây đúng là:

```text
LinearLayout
├── TextView #label
└── FrameLayout #contentBox
    └── TextView #innerText
```

`innerText` **không phải con trực tiếp** của `LinearLayout`. Vì vậy `android:layout_gravity="center"` trên `innerText` được FrameLayout hiểu, không phải LinearLayout. Nếu muốn sửa vị trí `innerText`, hãy kiểm tra **parent trực tiếp** trước khi thay thuộc tính.

### layout params thuộc về View con nhưng do cha hiểu

Hầu hết các thuộc tính có tiền tố `layout_` (như `layout_width`, `layout_height`, `layout_marginTop`, `layout_gravity`, `layout_weight`) mô tả **cách con được đặt vào cha**. Chúng trở thành `ViewGroup.LayoutParams` hoặc kiểu con của nó như `LinearLayout.LayoutParams`.

Ngược lại, các thuộc tính như `text`, `textSize`, `background`, `padding`, `visibility` mô tả **bản thân View**. Điểm phân biệt này giúp giải thích vì sao:

- `layout_weight` có ý nghĩa khi View là **con trực tiếp của LinearLayout**, không mặc nhiên có ý nghĩa khi nằm trong FrameLayout.
- `app:layout_constraint...` cần parent phù hợp là `ConstraintLayout`; đặt chúng cho một View con của LinearLayout không tạo ra liên kết như mong muốn.
- `android:layout_gravity` do cha sử dụng để bố trí con, còn `android:gravity` có thể điều khiển nội dung **bên trong View** (ví dụ chữ của TextView), hoặc cách một số ViewGroup bố trí nhóm con.

## 4. Kích thước: match_parent, wrap_content, dp, sp và 0dp

Các giá trị này được đọc thường xuyên nhất trong layout XML:

| Giá trị | Ý nghĩa thực tế | Ví dụ |
| --- | --- | --- |
| `match_parent` | Muốn chiếm không gian mà parent cấp cho trục đó, sau khi tính constraint/padding/margin liên quan. | Một nút rộng theo vùng nội dung. |
| `wrap_content` | Muốn đủ không gian cho nội dung, chịu giới hạn mà parent áp đặt. | TextView cao theo số dòng chữ. |
| `120dp` | Kích thước đo bằng density-independent pixels. | Vùng avatar hoặc box kích thước định trước. |
| `16sp` | Kích thước chữ theo scale của người dùng. | `android:textSize="16sp"`. |
| `0dp` | Kích thước 0 về mặt khai báo; **chỉ có nghĩa linh hoạt khi quy tắc cha cho phép** (ví dụ weight, constraint). | `LinearLayout` chiều dọc: `height="0dp"` và `layout_weight="1"` để chia không gian còn lại. |

### dp và sp khác nhau

- `dp` giúp kích thước giao diện tương đối nhất quán trên màn hình có mật độ pixel khác nhau.
- `sp` dùng cho kích thước chữ, có xét đến tùy chỉnh kích thước chữ của người dùng; **không dùng dp cố định** cho cỡ chữ thông thường.
- Giá trị sau đo được chuyển thành pixel thực theo cấu hình thiết bị; đừng nhầm `16dp` luôn bằng đúng 16 pixel vật lý.

### padding và margin

```xml
<TextView
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:layout_marginTop="12dp"
    android:padding="16dp"
    android:text="Ghi chú" />
```

`layout_marginTop` tạo khoảng cách **bên ngoài** View so với phần tử khác hoặc cạnh của parent (khi parent hỗ trợ margin). `padding` tạo khoảng cách **bên trong**, giữa biên View và chữ. Nếu TextView có nền (background), nền thuộc vùng của View và padding ảnh hưởng vị trí nội dung, còn margin nằm ngoài nền.

Đọc layout thật phải xét **tổng**: kích thước View, padding/margin, không gian có sẵn, kích thước chữ và thuộc tính parent. Chỉ thấy một phần tử có `match_parent` chưa đủ để kết luận nó chiếm hết màn hình hoặc che phần tử khác.

## 5. LinearLayout: orientation, layout_weight và thứ tự con

`LinearLayout` sắp xếp các con trực tiếp theo **một trục chính**. Khi `orientation="vertical"`, chiều cao là trục chính; với `horizontal`, chiều rộng là trục chính.

Ví dụ chia không gian còn lại cho vùng nội dung:

```xml
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="16dp">

    <TextView
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Danh sách ghi chú" />

    <FrameLayout
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1" />

    <Button
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Thêm ghi chú" />
</LinearLayout>
```

Ở đây phần tiêu đề và nút được đo theo nhu cầu; `FrameLayout` ở giữa yêu cầu nhận phần **chiều cao còn lại** (có xét các constraint, padding/margin khác) nhờ `layout_height="0dp"` kết hợp `layout_weight="1"`. Nếu hai ViewGroup con cùng có `layout_weight="1"` và các điều kiện tương tự, chúng thường chia phần còn lại theo tỉ lệ 1:1.

**Lỗi dễ gặp:** đặt `height="match_parent"` cho một vùng danh sách nằm giữa header và footer trong `LinearLayout` dọc. Vùng đó có thể chiếm quá nhiều chỗ, khiến footer bị đẩy ra ngoài. `height="0dp"` + `layout_weight` phù hợp hơn khi muốn một vùng chính co giãn; với nhiều layout phức tạp, cân nhắc `ConstraintLayout`.

### Trọng số phụ thuộc trục

- `LinearLayout` dọc: đặt `layout_height="0dp"` cho con có `layout_weight` trên **chiều cao**.
- `LinearLayout` ngang: đặt `layout_width="0dp"` cho con có `layout_weight` trên **chiều rộng**.
- `weightSum` thường **không cần** nếu dùng tổng weight tự nhiên; chỉ đặt khi có ý nghĩa thiết kế rõ ràng.

`layout_weight` **không hoạt động như flex CSS trong mọi ViewGroup**. Đừng đặt `layout_weight` cho TextView ở trong `ConstraintLayout` rồi nghĩ Android sẽ tự phân phối chiều rộng theo weight.

## 6. Những ViewGroup khác cần nhận diện

### FrameLayout: lớp chồng và gravity

`FrameLayout` phù hợp khi cần một vùng chứa đơn giản, có thể đặt các con chồng lên nhau và điều khiển vị trí bằng `layout_gravity`.

```xml
<FrameLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="160dp">

    <TextView
        android:layout_width="match_parent"
        android:layout_height="match_parent"
        android:gravity="center"
        android:text="Nội dung chính" />

    <TextView
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:layout_gravity="bottom|end"
        android:text="Nhãn góc" />
</FrameLayout>
```

Các con cùng chia vùng chứa nên có thể che nhau. Nếu label vô tình che nút, hãy kiểm tra thứ tự con, vùng chạm, elevation và thuộc tính bố trí. `gravity` ở TextView đầu điều khiển **chữ nằm giữa trong chính TextView**; `layout_gravity` ở TextView thứ hai nói với FrameLayout **đặt View ở góc dưới–cuối**.

### ScrollView: một con trực tiếp, nội dung có thể cuộn

`ScrollView` là ViewGroup cho nội dung cuộn dọc và **chỉ nên có một con trực tiếp**. Muốn hiển thị nhiều phần tử, đặt một layout container bên trong nó:

```xml
<ScrollView
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="240dp"
    android:fillViewport="true">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:orientation="vertical">

        <TextView
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="Ghi chú A" />

        <TextView
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="Ghi chú B" />
    </LinearLayout>
</ScrollView>
```

`android:fillViewport="true"` cho phép con trực tiếp của ScrollView lấp ít nhất vùng viewport khi nội dung ngắn (phụ thuộc cách đo), nhưng **không tạo thêm con** hoặc tự làm nội dung thành một danh sách ảo. Với vài trường văn bản hoặc một biểu mẫu ngắn, ScrollView có thể phù hợp; với hàng trăm ghi chú, **`RecyclerView`** là lựa chọn Views tốt hơn vì nó tái sử dụng item view.

Đừng đặt một `RecyclerView` cuộn dọc bên trong một `ScrollView` cùng hướng rồi mong hai vùng cuộn luôn phối hợp tốt; trường hợp nested scrolling cần được thiết kế có chủ đích. Đối với Compose, thành phần tương ứng cho danh sách lớn là `LazyColumn`.

### ConstraintLayout: bố trí bằng quan hệ ràng buộc

`ConstraintLayout` là ViewGroup từ thư viện AndroidX, cho phép mô tả các quan hệ ràng buộc theo các cạnh/đường chuẩn của parent và sibling. Ví dụ rút gọn:

```xml
<androidx.constraintlayout.widget.ConstraintLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:layout_width="match_parent"
    android:layout_height="match_parent">

    <TextView
        android:id="@+id/centerLabel"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="Ghi chú"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintEnd_toEndOf="parent"
        app:layout_constraintTop_toTopOf="parent"
        app:layout_constraintBottom_toBottomOf="parent" />
</androidx.constraintlayout.widget.ConstraintLayout>
```

Để chạy mẫu này cần dependency AndroidX ConstraintLayout phù hợp. `TextView` được ràng buộc vào bốn cạnh parent và sẽ được bố trí theo quy tắc bias mặc định khi còn không gian. Khác `LinearLayout`, **thứ tự khai báo các View con không quyết định một trục sắp xếp dọc/ngang**. Nếu thiếu constraint quan trọng, giao diện lúc chạy có thể không ở vị trí kỳ vọng dù Layout Editor tạm hiển thị theo vị trí thiết kế.

### RecyclerView: ViewGroup quản lý item qua Adapter

`RecyclerView` là ViewGroup chuyên hiển thị danh sách lớn theo hướng tái sử dụng item view. Nó cần `LayoutManager` và `Adapter`/`ViewHolder`; XML khai báo widget không tự sinh một danh sách từ Room.

```xml
<androidx.recyclerview.widget.RecyclerView
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/notesRecycler"
    android:layout_width="match_parent"
    android:layout_height="match_parent" />
```

Mẫu này cần dependency `androidx.recyclerview:recyclerview` và mã Kotlin thiết lập `RecyclerView.layoutManager`, `adapter`. Khi dự án dùng Compose thay vì Views, thường chọn `LazyColumn`. Hai công cụ thuộc hai hệ UI khác nhau nhưng cùng phục vụ việc hiển thị danh sách mà không dựng toàn bộ item trên màn hình cùng lúc.

## 7. Ví dụ hoàn chỉnh: đọc màn hình ghi chú bằng XML

Bây giờ ghép các quy tắc vào một màn hình Android bằng Views. Màn hình gồm tiêu đề, số ghi chú, vùng cuộn chứa ba dòng ghi chú giả, dòng trạng thái và nút “Chọn ghi chú đầu tiên”. Đây là **dữ liệu giả để học bố cục**, chưa phải danh sách đến từ Room hay API.

### 7.1. res/layout/activity_notes.xml

```xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools"
    android:id="@+id/notesRoot"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="16dp">

    <TextView
        android:id="@+id/titleText"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="@string/notes_title"
        android:textSize="24sp"
        android:textStyle="bold" />

    <TextView
        android:id="@+id/countText"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_marginTop="4dp"
        android:text="@string/notes_count"
        android:textSize="14sp"
        tools:text="3 ghi chú trong bản xem trước" />

    <ScrollView
        android:id="@+id/notesScroll"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_marginTop="12dp"
        android:layout_weight="1"
        android:fillViewport="true">

        <LinearLayout
            android:id="@+id/notesContent"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:orientation="vertical">

            <TextView
                android:id="@+id/firstNoteText"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:padding="12dp"
                android:text="@string/sample_note_one"
                android:textSize="16sp" />

            <TextView
                android:id="@+id/secondNoteText"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="8dp"
                android:padding="12dp"
                android:text="@string/sample_note_two"
                android:textSize="16sp" />

            <TextView
                android:id="@+id/thirdNoteText"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="8dp"
                android:padding="12dp"
                android:text="@string/sample_note_three"
                android:textSize="16sp" />
        </LinearLayout>
    </ScrollView>

    <TextView
        android:id="@+id/statusText"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_marginTop="8dp"
        android:text="@string/status_waiting"
        android:textSize="14sp" />

    <Button
        android:id="@+id/openFirstButton"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_marginTop="8dp"
        android:text="@string/open_first_note" />
</LinearLayout>
```

Đếm **năm con trực tiếp** của root `LinearLayout`: hai TextView đầu, ScrollView, statusText và Button. Ba dòng ghi chú **không phải** con trực tiếp của root; chúng là con của `notesContent`, trong khi `notesContent` là **con duy nhất** của ScrollView.

Vì root sắp xếp dọc, `notesScroll` dùng `layout_height="0dp"` và `layout_weight="1"` để nhận phần chiều cao còn lại. Header và nút cuối không nằm trong ScrollView, nên khi nội dung dài chỉ **vùng giữa** cuộn. Nếu dùng `height="match_parent"` cho ScrollView, nó có thể chiếm không gian khiến nút cuối bị đẩy khỏi vùng hiển thị.

### 7.2. res/values/strings.xml

```xml
<resources>
    <string name="app_name">Ghi chú - Views</string>
    <string name="notes_title">Ghi chú của tôi</string>
    <string name="notes_count">3 ghi chú</string>
    <string name="sample_note_one">101 · Kế hoạch học Android</string>
    <string name="sample_note_two">102 · Viết màn hình danh sách</string>
    <string name="sample_note_three">103 · Kết nối Room và Flow</string>
    <string name="status_waiting">Chưa chọn ghi chú</string>
    <string name="status_first_selected">Đã chọn ghi chú 101</string>
    <string name="open_first_note">Chọn ghi chú đầu tiên</string>
</resources>
```

Trong một ứng dụng thật, chuỗi số lượng ghi chú nên phản ánh dữ liệu và có thể dùng tài nguyên `plurals`/định dạng phù hợp ngôn ngữ. Bài minh họa cố ý có đúng ba dòng để người học đối chiếu trực tiếp giữa XML và màn hình. `tools:text` trên `countText` chỉ thay dữ liệu xem trước trong Android Studio; runtime vẫn dùng `android:text="@string/notes_count"`.

### 7.3. NotesActivity.kt

```kotlin
package com.example.viewsdemo

import android.os.Bundle
import android.widget.Button
import android.widget.TextView
import androidx.activity.ComponentActivity

class NotesActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Inflate layout và gắn cây View vào Activity.
        setContentView(R.layout.activity_notes)

        val statusText = findViewById<TextView>(R.id.statusText)
        val openFirstButton = findViewById<Button>(
            R.id.openFirstButton
        )

        openFirstButton.setOnClickListener {
            statusText.setText(R.string.status_first_selected)
        }
    }
}
```

Dòng `setContentView(R.layout.activity_notes)` dựng View thật từ XML. Sau đó `findViewById` tìm các View trong cây theo ID. Khi người dùng chạm nút, listener đổi nội dung TextView từ “Chưa chọn ghi chú” sang “Đã chọn ghi chú 101”.

Ví dụ sử dụng `ComponentActivity` từ AndroidX Activity, không cần `AppCompatActivity`. Hãy đổi package `com.example.viewsdemo` theo package dự án. Để khởi chạy Activity này bằng launcher trong một project demo, có thể đặt thẻ sau bên trong `<application>` của manifest:

```xml
<activity
    android:name=".NotesActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>
</activity>
```

Đây chỉ là **một thẻ Activity**, không phải toàn bộ manifest. Nếu project đã có launcher Activity của Compose, giữ một entry point theo mục tiêu thử nghiệm, tránh tạo nhiều launcher không chủ ý. Trên Android 12+ cần khai báo `android:exported` rõ cho Activity có intent filter.

### 7.4. Chuyển XML thành cây View trên giấy

```text
notesRoot: LinearLayout (vertical)
├── titleText: TextView
├── countText: TextView
├── notesScroll: ScrollView
│   └── notesContent: LinearLayout (vertical)
│       ├── firstNoteText: TextView
│       ├── secondNoteText: TextView
│       └── thirdNoteText: TextView
├── statusText: TextView
└── openFirstButton: Button
```

Đây là cây View **do tệp XML khai báo**. Layout Inspector có thể hiển thị thêm các View do cửa sổ, decor, thư viện hoặc hệ thống tạo ra; không phải mọi node runtime đều được viết thủ công trong `activity_notes.xml`.

| Khi thử | Điều kỳ vọng |
| --- | --- |
| Vừa chạy | Thấy tiêu đề, 3 ghi chú, trạng thái ban đầu và nút cuối. |
| Chạm nút | `statusText` thay nội dung, các TextView ghi chú vẫn giữ nguyên. |
| Thêm nhiều ghi chú mẫu vào `notesContent` | Phần giữa cuộn; header, status và nút không cuộn theo. |
| Đổi `tools:text` ở `countText` | Preview đổi, nhưng runtime vẫn lấy string resource. |
| Bỏ `layout_weight` khi `notesScroll` còn `height="0dp"` | Vùng cuộn có thể không có chiều cao để vẽ nội dung. |
| Đổi root thành `orientation="horizontal"` | Các con cố xếp ngang, bố cục không còn phù hợp. |

## 8. Inflation, findViewById và View Binding

**Inflation** là quá trình biến XML thành các instance View theo cấu trúc được khai báo. `setContentView(R.layout.activity_notes)` thường vừa inflate vừa đặt root vào vùng nội dung của Activity. Với Fragment, layout thường được inflate trong `onCreateView()`:

```kotlin
override fun onCreateView(
    inflater: LayoutInflater,
    container: ViewGroup?,
    savedInstanceState: Bundle?
): View {
    return inflater.inflate(
        R.layout.fragment_notes,
        container,
        false
    )
}
```

Đây là **phần thân minh họa trong Fragment**, giả sử đã có layout `fragment_notes.xml` và import Android thích hợp. `attachToRoot=false` để FragmentManager gắn root View vào parent vào thời điểm phù hợp. Khi cần tham chiếu một View trong Fragment, truy tìm từ root trả về hoặc View Binding của Fragment, tránh nhầm với content view của Activity.

### 8.1. findViewById

`findViewById` thể hiện trực tiếp quan hệ giữa `android:id="@+id/..."` và `R.id...`. Dùng cho demo nhỏ rất tiện, nhưng trong màn hình nhiều View dễ lặp thao tác tìm và gặp sai kiểu.

```kotlin
val titleView: TextView = findViewById(R.id.titleText)
titleView.setText(R.string.notes_title)
```

Nếu sử dụng `R.id.titleText` không có trong layout vừa inflate, kết quả có thể là null (và gây lỗi khi truy cập); nếu ID trỏ tới View khác kiểu, phép ép kiểu có thể lỗi. Tốt nhất xác định chính xác cây View được gắn trước khi tìm.

### 8.2. View Binding: một lớp binding sinh từ XML

Trong `build.gradle.kts` của **module Android** (đoạn cấu hình, ghép vào block `android` hiện có):

```kotlin
android {
    buildFeatures {
        viewBinding = true
    }
}
```

Sau khi sync/build với View Binding, `activity_notes.xml` sinh ra `ActivityNotesBinding`. Đoạn dưới là **phương án thay thế** của `NotesActivity` ở mục 7, không tạo hai class cùng tên trong một project:

```kotlin
package com.example.viewsdemo

import android.os.Bundle
import androidx.activity.ComponentActivity
import com.example.viewsdemo.databinding.ActivityNotesBinding

class NotesActivity : ComponentActivity() {
    private lateinit var binding: ActivityNotesBinding

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        binding = ActivityNotesBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.openFirstButton.setOnClickListener {
            binding.statusText.setText(R.string.status_first_selected)
        }
    }
}
```

Class binding nằm dưới package theo `namespace` thực tế của module; thay `com.example.viewsdemo.databinding` phù hợp với dự án. `binding.root` là root View, còn `binding.statusText` được sinh theo ID. View Binding **không tự thực hiện query Room hoặc thu thập StateFlow**; nó chỉ cấp tham chiếu View có kiểu giúp code gọn và ít lỗi hơn.

Với Fragment có View riêng, binding nên được giải phóng khi View bị hủy (Fragment có thể vẫn còn trong back stack):

```kotlin
private var _binding: FragmentNotesBinding? = null
private val binding: FragmentNotesBinding
    get() = requireNotNull(_binding)

override fun onCreateView(
    inflater: LayoutInflater,
    container: ViewGroup?,
    savedInstanceState: Bundle?
): View {
    _binding = FragmentNotesBinding.inflate(
        inflater,
        container,
        false
    )
    return binding.root
}

override fun onDestroyView() {
    _binding = null
    super.onDestroyView()
}
```

Mẫu này là **đoạn trong một Fragment**, cần tệp `fragment_notes.xml` và các import/kế thừa Fragment thích hợp. Nếu thu thập Flow để cập nhật View, nên dùng `viewLifecycleOwner.lifecycleScope` và `repeatOnLifecycle(Lifecycle.State.STARTED)`; không giữ tham chiếu binding trong coroutine sống lâu hơn View.

### 8.3. include, merge và cây View thực

`<include>` tái sử dụng một layout XML khác:

```xml
<include
    android:id="@+id/sharedHeader"
    layout="@layout/view_shared_header"
    android:layout_width="match_parent"
    android:layout_height="wrap_content" />
```

Layout `view_shared_header.xml` phải tồn tại. Khi layout được include có root `<merge>`, các View bên trong có thể được đưa trực tiếp vào parent đang inflate thay vì tạo thêm một ViewGroup bao bọc. Vì vậy `<merge>` không phải một ViewGroup runtime độc lập. Kiểm tra root thật và cách inflate khi sử dụng `<merge>`; không mặc định mọi layout XML có thể được gọi bằng `setContentView(binding.root)` theo cùng một mẫu.

## 9. Cách Android đo, bố trí và vẽ cây View

Đọc XML đúng cũng cần biết Android biến layout thành vị trí hiển thị như thế nào:

```mermaid
flowchart LR
    A["Layout XML + Inflater"] --> B["Các instance View"]
    B --> C["measure: kích thước trong giới hạn cha"]
    C --> D["layout: vị trí các View con"]
    D --> E["draw: vẽ nền, chữ, hình"]
```

1. **Measure:** ViewGroup truyền ràng buộc kích thước (dạng `MeasureSpec`) để con xác định kích thước phù hợp.
2. **Layout:** ViewGroup đặt tọa độ con theo quy tắc bố trí của nó.
3. **Draw:** View vẽ nền/nội dung lên bề mặt hiển thị.

`wrap_content` và `layout_weight` tác động ở quá trình đo/bố trí; `TextView.setText(...)` có thể làm thay đổi nhu cầu đo rồi yêu cầu layout/draw lại. `View.GONE` thường không chiếm phần không gian bố trí; `View.INVISIBLE` vẫn chiếm không gian nhưng không vẽ nội dung. Nếu thấy một khoảng trống khó hiểu, hãy kiểm tra thuộc tính `visibility` và các margin/padding của parent/con.

Khi một nút bị lệch vị trí, nên hỏi theo thứ tự: **(1)** nút có đúng parent không; **(2)** parent dùng LinearLayout, FrameLayout hay ConstraintLayout; **(3)** `layout_*` có phù hợp kiểu cha không; **(4)** có đủ không gian sau padding/margin không; **(5)** View đang visible hay gone; **(6)** có yếu tố font scale, hệ thống thanh điều hướng/IME hoặc kích thước màn hình khác không. Cách này nhanh hơn việc thử đổi dp liên tục mà không hiểu nguyên nhân.

## 10. Dùng XML Views cùng Jetpack Compose trong một ứng dụng

Module Android đang học sử dụng **Kotlin và Jetpack Compose**, nhưng hiểu Views/XML vẫn hữu ích khi bảo trì mã cũ hoặc dùng thư viện chưa cung cấp composable tương ứng. Có hai hướng tích hợp, và chúng **không giống việc gọi một composable như một View con XML thông thường**.

### 10.1. Đưa View cổ điển vào màn hình Compose bằng AndroidView

`AndroidView` cho phép Compose tạo và quản lý một View:

```kotlin
import android.widget.TextView
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView

@Composable
fun LegacyStatusText(
    status: String,
    modifier: Modifier = Modifier
) {
    AndroidView(
        modifier = modifier,
        factory = { context ->
            TextView(context).apply {
                textSize = 16f
            }
        },
        update = { view ->
            view.text = status
        }
    )
}
```

`factory` khởi tạo instance `TextView`, còn `update` đồng bộ thuộc tính khi trạng thái Compose thay đổi. **Không tạo lại View trong `update`**, cũng không viết công việc nặng như truy vấn Room ngay trong callback đó. Giá trị `status` nên tới từ state của Composable/ViewModel. Khi cần nhúng **một layout XML nguyên khối** trong Compose, có thể sử dụng `AndroidViewBinding` cùng View Binding (cần dependency `androidx.compose.ui:ui-viewbinding`).

### 10.2. Đưa composable vào layout XML bằng ComposeView

Một layout Views có thể chứa `ComposeView` như một phần tử trong ViewGroup:

```xml
<androidx.compose.ui.platform.ComposeView
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/composeStatus"
    android:layout_width="match_parent"
    android:layout_height="wrap_content" />
```

Đây là một **đoạn View**, có thể đặt làm con của container XML thích hợp. Phía Activity/Fragment lấy `ComposeView` và gọi `setContent { ... }`:

```kotlin
val composeStatus = findViewById<ComposeView>(R.id.composeStatus)
composeStatus.setContent {
    MaterialTheme {
        Text("Đang đồng bộ")
    }
}
```

Đoạn Kotlin này minh họa một phần Activity khi layout chứa `composeStatus`, cần các import `ComposeView`, `MaterialTheme`, `Text`. Nếu dùng `ComposeView` trong Fragment, cấu hình vòng đời composition thích hợp (ví dụ `ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed`) để tránh giữ composition sau khi View của Fragment bị hủy.

**Phân biệt phạm vi:** `AndroidView` là *View bên trong Compose*, còn `ComposeView` là *Compose bên trong Views*. Hệ thống ViewGroup vẫn quản lý cha–con ở ranh giới View; bên trong Compose là cây composition/layout của Compose, không phải tất cả node đều trở thành một `android.view.View` độc lập.

### 10.3. Trạng thái và dữ liệu dùng chung

Việc ghép hai hệ UI không nên tạo hai nguồn dữ liệu riêng. Ví dụ ứng dụng ghi chú có thể:

1. Repository phát `Flow<List<Note>>` từ Room, theo chiến lược offline-first.
2. ViewModel chuyển thành `StateFlow<NotesUiState>`.
3. Màn Compose dùng `collectAsStateWithLifecycle()`, còn màn Fragment Views dùng `viewLifecycleOwner.repeatOnLifecycle(STARTED)` để thu thập.
4. Cả hai đều hiển thị từ dữ liệu ứng dụng, không tự truy vấn SQL bên trong TextView/Composable.
5. WorkManager đồng bộ ở nền và cập nhật Room; UI nhận thay đổi qua Flow khi đang ở trạng thái cần hiển thị.

Việc chọn Views hay Compose là quyết định **tầng trình bày**, không làm thay đổi trách nhiệm của ViewModel, repository hay WorkManager.

## 11. Cập nhật View từ Flow mà không sai vòng đời

Nếu màn hình XML trong một Fragment cần theo dõi danh sách ghi chú từ ViewModel, phải nhớ: **vòng đời của Fragment và vòng đời của View của nó không phải lúc nào cũng trùng nhau**. Fragment có thể còn trong back stack sau khi `onDestroyView()` chạy.

Ví dụ phần xử lý trong `onViewCreated` với View Binding, giả sử `viewModel.notes` là `StateFlow<List<Note>>`:

```kotlin
override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
    super.onViewCreated(view, savedInstanceState)

    viewLifecycleOwner.lifecycleScope.launch {
        viewLifecycleOwner.repeatOnLifecycle(
            Lifecycle.State.STARTED
        ) {
            viewModel.notes.collect { notes ->
                // Bản demo: đặt chữ trực tiếp để tập trung vào cây View.
                binding.countText.text = "Có ${notes.size} ghi chú"
            }
        }
    }
}
```

Đây là **phần thân trong Fragment**, cần import `androidx.lifecycle.Lifecycle`, `lifecycleScope`, `repeatOnLifecycle`, `kotlinx.coroutines.launch` và `ViewBinding` như mục 8. Số lượng nên được định dạng bằng resource/plurals theo ngôn ngữ thực tế. Khi View đi xuống dưới STARTED, block thu thập bị hủy; khi START lại, collector được tạo lại.

**Không dùng:** `fragment.lifecycleScope.launch { flow.collect { binding... } }` cho View có thể bị hủy trước Fragment; nếu collector sống qua `onDestroyView()`, nó có thể cố truy cập một binding cũ. Trong Activity, thường sử dụng `lifecycleScope.launch { repeatOnLifecycle(STARTED) { ... } }`, còn Fragment dùng `viewLifecycleOwner`.

Nếu cần danh sách ghi chú lớn, cập nhật `RecyclerView.Adapter` bằng dữ liệu mới (chẳng hạn `ListAdapter.submitList`) thay vì xóa toàn bộ các View con rồi thêm lại một TextView cho mỗi ghi chú. Đây là bước mở rộng sau khi đã hiểu quan hệ View/ViewGroup và XML cơ bản.

## 12. Gỡ lỗi giao diện bằng Layout Editor và Layout Inspector

Android Studio cung cấp hai cách quan sát bổ sung cho việc đọc XML:

- **Layout Editor / Design / Split:** xem bố cục được mô tả **tại thời điểm thiết kế**. Có thể chọn View, xem thuộc tính, xem `tools:text` và hệ thống resource. Preview không phải mọi thứ đều giống runtime.
- **Layout Inspector:** kiểm tra **cây View đang chạy trên emulator/thiết bị**; có thể xem thứ bậc, thông tin vị trí/kích thước và phân tích phần tử đang hiển thị. Với màn Compose, công cụ có thể trình bày cây Compose tương ứng; đừng nhầm nó với một cây XML thuần.

Quy trình gỡ lỗi một nút bị mất:

1. Xác định tệp layout thực sự được Activity/Fragment inflate, kể cả biến thể `layout-land` hoặc resource theo cấu hình.
2. Tìm ID của nút trong XML, xác định **parent trực tiếp**.
3. Đọc `layout_width/height` của nút và `orientation`, height, padding, weight của parent.
4. Quan sát Layout Inspector để xem nút có tồn tại runtime không, đang có kích thước bao nhiêu và có bị che/đẩy ra ngoài vùng nhìn thấy không.
5. Kiểm tra `visibility`, khoảng cách, số dòng, font scale và system bars/IME.
6. Thay đổi một nguyên nhân có cơ sở rồi chạy lại; tránh thêm hàng loạt dp tùy tiện khiến layout chỉ tình cờ đúng trên một thiết bị.

### Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
| --- | --- | --- |
| `Unresolved reference: R.id.titleText` | ID chưa khai báo hoặc layout nằm ở module/namespace khác. | Kiểm tra `android:id`, resource build và namespace; không tự tạo ID sai. |
| `findViewById` không tìm được View | Chưa `setContentView`, đang dùng layout khác hoặc ID thuộc Fragment root. | Xác định root đã inflate và tìm từ đúng cây. |
| `ClassCastException` khi ép kiểu View | ID trỏ tới View khác loại. | Đối chiếu tag XML với kiểu Kotlin. |
| Nút cuối màn hình bị che | Con phía trên dùng `match_parent` theo chiều cao trong LinearLayout dọc. | Đọc parent; cân nhắc `0dp + layout_weight` cho vùng nội dung. |
| Hai nhãn chồng lên nhau | Các con nằm trong `FrameLayout` mà không bố trí bằng gravity/constraint phù hợp. | Kiểm tra thứ tự con, vị trí, `layout_gravity`. |
| `layout_weight` không làm gì | View không là con trực tiếp của LinearLayout hoặc weight sai trục. | Xác nhận parent và `orientation`; dùng `0dp` trên trục chia. |
| ConstraintLayout hiển thị lệch lúc chạy | Thiếu constraint hoặc thuộc tính `app:layout_constraint...` đặt sai cha. | Đặt constraint cho các cạnh cần thiết, kiểm tra parent và dependency. |
| `ScrollView` không cuộn hoặc crash khi inflate | Chứa nhiều con trực tiếp hoặc có chiều cao không phù hợp. | Dùng một container con; kiểm tra vùng cuộn có kích thước. |
| Danh sách nhiều mục rất chậm | Thêm hàng trăm View con vào `LinearLayout`/ScrollView. | Sử dụng RecyclerView với adapter/ViewHolder cho Views; LazyColumn cho Compose. |
| Chữ hiện trong Preview nhưng không hiện khi chạy | Chỉ khai báo `tools:text`, thiếu `android:text` hoặc dữ liệu runtime. | Thêm giá trị/runtime binding thích hợp. |
| Chuỗi không đúng ngôn ngữ | Hard-code văn bản hoặc thiếu resource locale. | Dùng `@string`, resource theo ngôn ngữ và định dạng plurals. |
| View vẫn chiếm chỗ dù không hiển thị | Đang dùng `INVISIBLE` thay vì `GONE`. | Đọc `visibility` và mong muốn giữ khoảng trống hay không. |
| Fragment giữ View cũ sau khi điều hướng | Binding/collector sống qua `onDestroyView`. | Giải phóng binding và collect bằng `viewLifecycleOwner`. |
| `ComposeView` không hiển thị | Chưa gọi `setContent` hoặc composition lifecycle/cấu trúc XML chưa phù hợp. | Kiểm tra container, lifetime và `ViewCompositionStrategy`. |

Khi kiểm tra khả năng tiếp cận, đừng chỉ đánh giá bằng hình ảnh: TextView/ Button cần nội dung và nhãn có ý nghĩa; thành phần ảnh bấm được thường cần `contentDescription` phù hợp. Thử cỡ chữ lớn, TalkBack, hướng màn hình và bàn phím mở. `sp` cho chữ là một phần cần thiết nhưng **không đủ** nếu layout cố định chiều cao quá nhỏ.

## 13. Bài thực hành: đọc cây XML và dự đoán vị trí

**Đề bài:** Trong một ứng dụng ghi chú Android, một Fragment dùng XML sau (đã bỏ những thuộc tính trang trí không ảnh hưởng cấu trúc):

```xml
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical">

    <TextView
        android:id="@+id/heading"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Danh sách ghi chú" />

    <ScrollView
        android:id="@+id/scrollArea"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1">

        <LinearLayout
            android:id="@+id/noteContainer"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:orientation="vertical">

            <TextView
                android:id="@+id/noteA"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:text="Ghi chú A" />

            <TextView
                android:id="@+id/noteB"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:text="Ghi chú B" />
        </LinearLayout>
    </ScrollView>

    <Button
        android:id="@+id/createButton"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Tạo ghi chú" />
</LinearLayout>
```

**Yêu cầu:**

1. Xác định **View gốc**, nêu loại ViewGroup và hướng sắp xếp con trực tiếp.
2. Vẽ cây bằng ký hiệu thụt đầu dòng hoặc `├──`, chỉ rõ parent trực tiếp của `noteA`, `scrollArea` và `createButton`.
3. Có bao nhiêu View con trực tiếp của root? Có bao nhiêu con trực tiếp của `scrollArea`? Giải thích vì sao hai TextView ghi chú không vi phạm quy tắc “một con trực tiếp” của ScrollView.
4. Vì sao `scrollArea` dùng `height="0dp"` với `layout_weight="1"`? Nếu bỏ weight nhưng giữ `height="0dp"`, điều gì có thể xảy ra?
5. `noteA` có thể dùng `layout_weight="1"` để chia chiều cao vùng cuộn với `noteB` như mong muốn không? Trình bày vai trò của parent trực tiếp và điều kiện đo.
6. Giả sử thêm một TextView thứ ba **ngay dưới `noteB`** trong `noteContainer`, sau đó thêm nhiều ghi chú, phần nào cuộn và phần nào vẫn ở vị trí ngoài vùng cuộn?
7. Viết đoạn Kotlin trong `onViewCreated(view, ...)` tìm `createButton` từ root View và gắn một listener hiển thị thông báo đơn giản.
8. Nếu muốn thay hai ghi chú giả bằng **500 ghi chú lấy từ Room**, nên xem xét widget nào thuộc hệ Views? Vì sao không nên thêm 500 TextView thủ công?
9. Nêu ít nhất ba bước kiểm tra bằng Android Studio để xác định nguyên nhân nếu `createButton` không xuất hiện trên một máy màn hình nhỏ.

### Tự đối chiếu

**1. Root:** `LinearLayout` theo chiều dọc, kích thước yêu cầu bằng không gian parent cho phép.

**2. Cây:**

```text
LinearLayout (root)
├── TextView #heading
├── ScrollView #scrollArea
│   └── LinearLayout #noteContainer
│       ├── TextView #noteA
│       └── TextView #noteB
└── Button #createButton
```

`noteA` là con trực tiếp của `noteContainer`; `scrollArea` và `createButton` là con trực tiếp của root.

**3. Số con:** root có **3 con trực tiếp** (`heading`, `scrollArea`, `createButton`). `scrollArea` có **1 con trực tiếp** (`noteContainer`), còn hai TextView là con của `noteContainer`, không phải con trực tiếp của ScrollView.

**4. 0dp và weight:** root là LinearLayout dọc, nên `height="0dp"` với `layout_weight="1"` dành phần chiều cao còn lại cho vùng cuộn; header và button vẫn có không gian. Nếu bỏ weight mà giữ height 0dp, vùng cuộn có thể biến mất hoặc không có chiều cao hữu ích.

**5. Weight ở noteA:** `noteA` là con trực tiếp của LinearLayout `noteContainer` nên thuộc tính weight **được LinearLayout đó diễn giải** nếu được khai báo. Tuy nhiên `noteContainer` có `height="wrap_content"` trong vùng cuộn, thường không có “phần chiều cao còn lại có giới hạn” để phân phối như container toàn màn hình. Muốn chia hai vùng theo tỷ lệ đáng tin cậy, phải thiết kế lại ràng buộc chiều cao của parent cho phù hợp; không chỉ thêm weight rồi mong ScrollView chia đôi phần nhìn thấy.

**6. Khi thêm ghi chú:** các TextView trong `noteContainer` có thể cuộn trong `scrollArea` khi vượt viewport; `heading` và `createButton` nằm ngoài vùng cuộn nên không cuộn theo.

**7. Gắn sự kiện trong Fragment:**

```kotlin
override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
    super.onViewCreated(view, savedInstanceState)

    val createButton =
        view.findViewById<Button>(R.id.createButton)

    createButton.setOnClickListener {
        Toast.makeText(
            requireContext(),
            "Người dùng chọn tạo ghi chú",
            Toast.LENGTH_SHORT
        ).show()
    }
}
```

Đây là phần thân Fragment, cần import `View`, `Bundle`, `Button`, `Toast`, và Fragment layout đúng. Không tạo database hoặc lưu ghi chú trong listener minh họa này.

**8. Danh sách 500 phần tử:** dùng `RecyclerView` và adapter để tạo/tái sử dụng item view, không inflate hàng trăm TextView thường xuyên; trong Compose cân nhắc `LazyColumn`. Room/Repository cung cấp dữ liệu qua ViewModel/Flow theo vòng đời.

**9. Gỡ lỗi:** xác nhận layout nào được inflate; xem `createButton` có trong runtime tree bằng Layout Inspector không; kiểm tra chiều cao, parent, weight, padding/margin và `visibility`; thử thiết bị nhỏ/cỡ chữ lớn, quan sát vùng View bị đẩy ra ngoài; không tăng chiều cao ngẫu nhiên mà chưa biết nguyên nhân.

## Ghi nhớ

**Đọc XML là đọc một cây, không chỉ đọc các dòng thẻ.** `View` hiển thị/tương tác, còn `ViewGroup` là View có khả năng chứa và bố trí View con. Parent trực tiếp quyết định ý nghĩa của nhiều `layout_*`: `LinearLayout` chia trục bằng orientation/weight, `FrameLayout` cho phép chồng lớp, `ScrollView` chứa một con trực tiếp để cuộn, `ConstraintLayout` định vị bằng constraints, `RecyclerView` tái sử dụng item cho danh sách lớn.

Một tệp `res/layout/*.xml` được **inflate** thành đối tượng View khi chạy; Kotlin tương tác bằng ID hoặc View Binding. Với ứng dụng Kotlin/Jetpack Compose, có thể dùng `AndroidView` hoặc `ComposeView` để tích hợp dần, nhưng mọi tầng UI vẫn nên nhận dữ liệu từ ViewModel/repository/Room và tôn trọng vòng đời, không đặt logic đồng bộ WorkManager trong các widget.

### Tài liệu tham khảo chính thức

- [Android Developers — Layouts in Views](https://developer.android.com/develop/ui/views/layout/declaring-layout): cấu trúc XML, View, ViewGroup, khai báo layout và cách inflate.
- [Android Developers — View and ViewGroup](https://developer.android.com/reference/android/view/ViewGroup): quan hệ cha–con, LayoutParams và cơ chế đo/bố trí.
- [Android Developers — LinearLayout](https://developer.android.com/reference/android/widget/LinearLayout): orientation, weight và quy tắc con.
- [Android Developers — ScrollView](https://developer.android.com/reference/android/widget/ScrollView): vùng cuộn, con trực tiếp và fillViewport.
- [Android Developers — Build UI with Layout Editor](https://developer.android.com/studio/write/layout-editor): giao diện thiết kế, Split và thuộc tính preview.
- [Android Developers — Inspect your app's layout](https://developer.android.com/studio/debug/layout-inspector): xem cây View và cấu trúc runtime.
- [Android Developers — View Binding](https://developer.android.com/topic/libraries/view-binding): cấu hình, class binding được sinh và vòng đời Fragment.
- [Android Developers — Interoperability APIs](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/views-in-compose): dùng `AndroidView` và tích hợp Views trong Compose.
- [Android Developers — Compose in Views](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views): `ComposeView` và chiến lược vòng đời khi nhúng Compose vào hệ Views.
- [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines): ViewModel, Flow và thu thập theo vòng đời Activity/Fragment.
