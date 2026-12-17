# Đo và bố trí màn hình bằng constraint trong hệ giao diện Views

Trong ứng dụng Android viết bằng **Kotlin**, trước khi **Jetpack Compose** trở nên phổ biến, cách tạo giao diện quen thuộc là định nghĩa cây **View/ViewGroup** bằng XML và lấy dữ liệu từ Activity hoặc Fragment. Hệ giao diện **Views** vẫn rất quan trọng khi bảo trì ứng dụng cũ, tích hợp SDK có giao diện XML hoặc chuyển dần một tính năng sang Compose.

Một màn hình ghi chú có tiêu đề dài, ô nội dung nhiều dòng và nút **Lưu** phải giải quyết hai câu hỏi khác nhau: **mỗi thành phần được đo với kích thước bao nhiêu** và **nó được đặt ở tọa độ nào so với thành phần khác**. `ConstraintLayout` cho phép mô tả quan hệ giữa các thành phần mà không cần lồng nhiều `LinearLayout` hoặc cố định vị trí bằng những khoảng cách thiếu linh hoạt.

Bài thuộc chương **Views và XML** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: học xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình qua ViewModel/luồng dữ liệu, lưu dữ liệu bằng Room, hỗ trợ đồng bộ mất mạng và tác vụ nền qua WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành Google Play. Mục tiêu của bài là hiểu **cơ chế measure/layout của Views và cách bố trí bằng constraint trong XML**, đồng thời nhận biết điểm kết nối với kiến trúc hiện đại; đây không phải bài hướng dẫn thay toàn bộ Compose bằng XML.

## 1. Kết quả học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **View** và **ViewGroup** cùng ba giai đoạn **measure → layout → draw**.
2. Đọc và giải thích `MeasureSpec.EXACTLY`, `AT_MOST` và `UNSPECIFIED` ở hệ Views.
3. So sánh `match_parent`, `wrap_content` và `0dp` trong `ConstraintLayout`.
4. Tạo ràng buộc **ngang và dọc** cho từng View bằng các thuộc tính `app:layout_constraint...`.
5. Bố trí màn hình ghi chú gồm tiêu đề, vùng nhập cuộn được và nút lưu ở đáy mà không cố định chiều cao nội dung.
6. Sử dụng **chain**, **bias**, **Guideline**, **Barrier**, **dimension ratio** và `GONE` đúng tình huống.
7. Đọc lỗi bố cục do thiếu anchor, kích thước không khớp nội dung, tràn văn bản hoặc ràng buộc vòng.
8. Kiểm tra UI bằng **Layout Inspector**, công cụ Layout Editor, thiết bị hẹp/ngang, font scale và Espresso/instrumentation test.
9. Hiểu cách thu thập `StateFlow` trong Activity/Fragment dùng Views, tách khỏi trách nhiệm đo/bố trí của XML.

## 2. Cây giao diện Views hoạt động ra sao?

Trong hệ Views, một màn hình thường được biểu diễn bằng một cây:

```text
Activity / Fragment
└── ConstraintLayout (ViewGroup gốc)
    ├── TextView (tiêu đề)
    ├── ScrollView (ViewGroup cuộn)
    │   └── LinearLayout (ViewGroup chứa form)
    │       ├── EditText (tiêu đề ghi chú)
    │       └── EditText (nội dung ghi chú)
    └── Button (Lưu)
```

- **`View`** là đơn vị có thể đo, bố trí, vẽ và có thể nhận tương tác: `TextView`, `EditText`, `ImageView`, `Button`.
- **`ViewGroup`** là một View đồng thời chứa các View con và tham gia quyết định cách đo/đặt vị trí chúng: `LinearLayout`, `FrameLayout`, `ScrollView`, `ConstraintLayout`.
- **`LayoutParams`** mô tả cách một View con đề xuất bố trí với **ViewGroup cha**. Vì vậy thuộc tính hợp lệ phụ thuộc loại cha: `layout_weight` thuộc `LinearLayout`, còn `layout_constraintStart_toStartOf` thuộc `ConstraintLayout`.
- **`Activity.setContentView(...)`** hoặc `Fragment.onCreateView(...)` gắn cây View vào cửa sổ; framework thực hiện những lần đo, bố trí và vẽ cần thiết.

Trong Compose, bạn mô tả UI bằng composable và modifier; trong Views, XML tạo cây View và cha thực hiện quá trình đo/bố trí theo `LayoutParams`. Hai hệ khác nhau về API nhưng đều phải đáp ứng **kích thước, ràng buộc và vùng hiển thị thực tế**.

### Hai loại thông tin độc lập

| Thông tin | Ví dụ | Được quyết định chủ yếu ở đâu? |
| --- | --- | --- |
| Kích thước đo được | TextView cần 2 dòng, cao 52 px | Measure, nội dung và constraints |
| Tọa độ đặt View | Nút Lưu ở mép dưới trong vùng cha | Layout |
| Vùng có thể vẽ | Nền hoặc nét chữ bên trong View | Draw |
| Kích thước nhìn thấy | Một icon 24 dp | Thuộc tính View/drawable |
| Vùng nhận tương tác | Nút tối thiểu 48 dp và không bị che | Layout/hit testing, thành phần tương tác |
| Phần bị che bởi system bars/IME | Navigation bar hoặc bàn phím | WindowInsets và chính sách cửa sổ |

Không thể sửa mọi lỗi bằng `layout_marginTop="16dp"`. Nếu lỗi gốc là View được đo quá lớn hoặc không có giới hạn chiều rộng, cần giải quyết **ràng buộc đo** trước.

## 3. Chu trình measure → layout → draw

Android thường đi qua ba công đoạn để hiển thị Views:

```mermaid
flowchart TD
    A["Hệ thống cần cập nhật giao diện"] --> B["Measure: onMeasure()"]
    B --> C["Đo View con theo MeasureSpec"]
    C --> D["Layout: onLayout()/layout()"]
    D --> E["Gán left, top, right, bottom"]
    E --> F["Draw: vẽ nền, nội dung, child views"]
    F --> G["Khung hình được hiển thị"]
    H["Nội dung hoặc constraints đổi"] --> I["requestLayout()"]
    I --> B
    J["Chỉ cần vẽ lại"] --> K["invalidate()"]
    K --> F
```

Sơ đồ đơn giản hóa thứ tự xử lý của framework; Android có cơ chế tối ưu và có thể tránh một số công việc tùy trường hợp.

### 3.1. Measure: View được phép lớn đến đâu?

Giai đoạn **measure** trả lời kích thước đo được của View (`measuredWidth`, `measuredHeight`). Cha truyền cho con `widthMeasureSpec` và `heightMeasureSpec` để nói giới hạn hoặc kích thước bắt buộc.

```kotlin
override fun onMeasure(
    widthMeasureSpec: Int,
    heightMeasureSpec: Int
) {
    // View hoặc ViewGroup thực hiện tính toán đo.
    // Custom View thường gọi setMeasuredDimension().
}
```

Đối với View chuẩn như `TextView`, framework đã có logic đo nội dung, phông chữ, padding, dòng văn bản và ràng buộc. Bạn **không cần tự ghi đè `onMeasure()`** chỉ để tạo màn hình ghi chú bằng XML.

### 3.2. Layout: View nằm ở đâu?

Sau khi đo, cha bố trí các con tại các tọa độ tương đối với vùng cha. View có các giá trị `left`, `top`, `right`, `bottom`; kích thước đã bố trí là:

```text
width  = right  - left
height = bottom - top
```

`measuredWidth`/`measuredHeight` và `width`/`height` **không phải lúc nào cũng đồng nhất** trong mọi trường hợp: một View có thể được bố trí với kích thước khác số đo trước đó theo lựa chọn của cha hoặc sau thay đổi layout.

### 3.3. Draw: View vẽ gì?

`View.draw()`/`onDraw()` làm việc với phần hiển thị. Một thay đổi màu nền thường cần vẽ lại; một thay đổi văn bản làm đổi số dòng có thể yêu cầu **đo lại và bố trí lại**.

Dùng `invalidate()` khi phần hiển thị thay đổi mà không làm thay đổi yêu cầu kích thước/bố cục. Dùng `requestLayout()` khi nội dung hoặc layout parameters có thể ảnh hưởng đến việc đo/vị trí. Framework/View chuẩn thường tự gọi đúng phương thức khi bạn thay `text` hoặc `LayoutParams`.

**Không gọi `requestLayout()` liên tục mỗi frame** để “chắc chắn UI cập nhật”; điều đó có thể gây đo/bố trí lặp và giảm hiệu năng.

## 4. Hiểu ba chế độ `MeasureSpec`

`MeasureSpec` là một số nguyên mã hóa **mode** và **size** do View cha cung cấp khi đo con. Ba mode chính:

| Mode | Ý nghĩa | Ví dụ thường gặp |
| --- | --- | --- |
| `EXACTLY` | View được yêu cầu một kích thước cụ thể | Chiều rộng cố định, `match_parent` dưới cha có kích thước xác định, hoặc kết quả constraint đã giải |
| `AT_MOST` | View được đo không vượt quá một giới hạn | `wrap_content` với không gian còn lại bị giới hạn |
| `UNSPECIFIED` | Cha không giới hạn kích thước ở chiều tương ứng | Một số tình huống đo bên trong container cuộn |

Đọc một `MeasureSpec` trong custom View:

```kotlin
val widthMode = View.MeasureSpec.getMode(widthMeasureSpec)
val widthLimitPx = View.MeasureSpec.getSize(widthMeasureSpec)

when (widthMode) {
    View.MeasureSpec.EXACTLY -> {
        // Cha chỉ định kích thước cần tuân theo.
    }
    View.MeasureSpec.AT_MOST -> {
        // Có kích thước tối đa.
    }
    View.MeasureSpec.UNSPECIFIED -> {
        // Không có giới hạn từ MeasureSpec chiều này.
    }
}
```

**Không nhầm `0dp` trong XML với `MeasureSpec.UNSPECIFIED`.** Đây là hai khái niệm ở **hai tầng khác nhau**:

- `android:layout_width="0dp"` dưới `ConstraintLayout` thường mang nghĩa **MATCH_CONSTRAINT**, tức để solver quyết định chiều rộng từ anchors và các ràng buộc.
- `UNSPECIFIED` là **mode đo** mà cha có thể truyền cho con trong một lần gọi `measure()`.

### Ví dụ trực quan

Một `TextView` có chữ “Kế hoạch chuẩn bị phát hành”:

- Nếu đo với `EXACTLY 180 px` về chiều ngang, View phải làm việc trong 180 px; chữ có thể xuống dòng.
- Nếu đo với `AT_MOST 180 px`, View có thể chọn kích thước nhỏ hơn nếu nội dung đủ ngắn.
- Nếu đo với `UNSPECIFIED`, View không nhận giới hạn ở chiều đó từ mode đo; hành vi cụ thể còn phụ thuộc loại View và nội dung.

`MeasureSpec` dùng đơn vị **pixel**, không phải dp. XML cung cấp kích thước theo dp/sp và framework chuyển đổi theo mật độ/cấu hình của thiết bị.

## 5. `match_parent`, `wrap_content` và `0dp` trong ConstraintLayout

Trong XML, ba lựa chọn kích thước có ý nghĩa khác nhau:

| Thuộc tính | Khi nằm trong `ConstraintLayout` | Tình huống sử dụng |
| --- | --- | --- |
| `wrap_content` | View đo kích thước theo nội dung, xét các giới hạn áp dụng | Nhãn ngắn, nút có chữ, icon |
| `match_parent` | Muốn chiều con bằng kích thước cha theo chiều đó | Dùng cho root hoặc container đặc biệt; thường **không ưu tiên cho con trực tiếp** của ConstraintLayout |
| `0dp` | **MATCH_CONSTRAINT**: chiều đó do các anchors/constraint xác định | TextView kéo từ cạnh trái đến trước nút, vùng cuộn nằm giữa header và footer |
| `120dp` | Kích thước cố định theo dp | Biểu tượng hoặc ảnh có kích cỡ thiết kế riêng |
| `minWidth`/`minHeight` | Giới hạn thấp nhất trong quá trình đo phù hợp | Vùng chạm, ô nhập, thành phần phải dễ tiếp cận |

### Vì sao `0dp` là lựa chọn quan trọng?

Ví dụ một hàng có tiêu đề dài và nút Sửa bên phải. Nếu TextView dùng `wrap_content` và không được giới hạn phù hợp, văn bản có thể chiếm nhiều chiều rộng hoặc bị đẩy vào vùng nút.

Với `ConstraintLayout`:

```xml
<TextView
    android:id="@+id/note_title"
    android:layout_width="0dp"
    android:layout_height="wrap_content"
    android:maxLines="2"
    android:ellipsize="end"
    app:layout_constraintStart_toStartOf="parent"
    app:layout_constraintEnd_toStartOf="@id/edit_button"
    app:layout_constraintTop_toTopOf="parent" />
```

View có **hai anchor ngang** (start và end), nên có một khoảng không gian xác định mà trong đó văn bản được đo. Điều này khác với đặt `layout_width="0dp"` bên trong `LinearLayout`; ở LinearLayout, 0dp thường được kết hợp với `layout_weight` để chia phần không gian còn lại.

**Tránh `match_parent` cho con trực tiếp trong ConstraintLayout** khi cần tôn trọng các constraint trái/phải của chính View: thường dùng `0dp` cùng hai anchors thay vì yêu cầu con chiếm toàn bộ cha.

### `wrap_content` có luôn nằm trong giới hạn hai anchors?

Không nhất thiết. Khi nội dung quá dài, `wrap_content` có thể ưu tiên kích thước theo nội dung và không co theo cặp constraint như ý định; với yêu cầu ràng buộc chiều rộng nghiêm ngặt, có thể dùng `0dp` hoặc `app:layout_constrainedWidth="true"` khi thật sự muốn giữ cơ chế wrap nhưng không vượt vùng ràng buộc. Hãy kiểm tra trên dữ liệu dài thay vì suy từ Preview ngắn.

## 6. Ràng buộc ngang và dọc: View cần neo hợp lý

Một View trực tiếp trong `ConstraintLayout` thường cần **đủ ràng buộc về cả hai trục** để có vị trí xác định.

Ví dụ tối thiểu:

```xml
<androidx.constraintlayout.widget.ConstraintLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:layout_width="match_parent"
    android:layout_height="match_parent">

    <TextView
        android:id="@+id/page_title"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="Ghi chú"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintTop_toTopOf="parent" />

</androidx.constraintlayout.widget.ConstraintLayout>
```

`page_title` có:

- **Start-to-start**: đầu View căn với đầu cha.
- **Top-to-top**: trên View căn với trên cha.
- Chiều rộng/chiều cao theo nội dung.

Trong hỗ trợ **RTL (right-to-left)**, `start` và `end` thường phù hợp hơn `left` và `right` cho bố cục có tính ngôn ngữ. Chỉ dùng ràng buộc vật lý trái/phải khi thiết kế thực sự gắn với hướng vật lý.

### Các anchor thông dụng

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `layout_constraintStart_toStartOf` | Start của View căn vào start của mục tiêu |
| `layout_constraintStart_toEndOf` | Start của View nằm theo end của mục tiêu |
| `layout_constraintEnd_toStartOf` | End của View nằm theo start của mục tiêu |
| `layout_constraintEnd_toEndOf` | End của View căn vào end của mục tiêu |
| `layout_constraintTop_toTopOf` | Top của View căn vào top mục tiêu |
| `layout_constraintTop_toBottomOf` | Top của View nằm bên dưới bottom mục tiêu |
| `layout_constraintBottom_toTopOf` | Bottom của View nằm trên top mục tiêu |
| `layout_constraintBottom_toBottomOf` | Bottom của View căn với bottom mục tiêu |
| `layout_constraintBaseline_toBaselineOf` | Canh dòng cơ sở chữ giữa những View văn bản phù hợp |

**Ràng buộc phải trỏ đến** `parent` hoặc ID View/helper tồn tại trong cùng vùng ConstraintLayout thích hợp. Một anchor không hợp lệ, tham chiếu sai ID hoặc thiếu trục dọc có thể làm View xuất hiện ở vị trí không mong đợi.

### Margin là khoảng cách giữa hai neo

```xml
app:layout_constraintTop_toBottomOf="@id/page_title"
android:layout_marginTop="16dp"
```

Điều này biểu thị View mới bắt đầu **dưới** `page_title` và cách ra 16 dp. Đừng cố thay constraint bằng `translationY` hoặc thêm margin rất lớn để kéo một View đến đúng vị trí trên máy mẫu.

## 7. Ví dụ hoàn chỉnh: màn hình chỉnh sửa ghi chú bằng XML

Mục tiêu mẫu:

1. Tiêu đề màn hình nằm phía trên.
2. Các trường nhập nằm trong một **ScrollView**, có thể cuộn khi nội dung dài hoặc bàn phím xuất hiện.
3. Nút **Lưu ghi chú** được neo ở cuối vùng nội dung của cha.
4. Vùng cuộn chiếm **phần chiều cao còn lại** giữa tiêu đề và nút Lưu bằng `0dp` và hai ràng buộc dọc.
5. Không đặt tọa độ theo pixel hoặc giả định thiết bị luôn cao như máy ảo mẫu.

### 7.1. XML `res/layout/activity_note_editor.xml`

```xml
<?xml version="1.0" encoding="utf-8"?>
<androidx.constraintlayout.widget.ConstraintLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:id="@+id/editor_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:padding="16dp">

    <TextView
        android:id="@+id/screen_title"
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:text="@string/edit_note"
        android:textSize="24sp"
        android:textStyle="bold"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintEnd_toEndOf="parent"
        app:layout_constraintTop_toTopOf="parent" />

    <ScrollView
        android:id="@+id/editor_scroll"
        android:layout_width="0dp"
        android:layout_height="0dp"
        android:layout_marginTop="12dp"
        android:layout_marginBottom="12dp"
        android:fillViewport="true"
        app:layout_constraintTop_toBottomOf="@id/screen_title"
        app:layout_constraintBottom_toTopOf="@id/save_button"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintEnd_toEndOf="parent">

        <LinearLayout
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:orientation="vertical">

            <TextView
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:labelFor="@id/note_title"
                android:text="@string/note_title_label" />

            <EditText
                android:id="@+id/note_title"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:inputType="textCapSentences|textMultiLine"
                android:maxLines="3" />

            <TextView
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="16dp"
                android:labelFor="@id/note_body"
                android:text="@string/note_body_label" />

            <EditText
                android:id="@+id/note_body"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:gravity="top|start"
                android:inputType="textCapSentences|textMultiLine"
                android:minLines="8" />

            <TextView
                android:id="@+id/form_message"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="12dp"
                android:visibility="gone" />

        </LinearLayout>
    </ScrollView>

    <Button
        android:id="@+id/save_button"
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:minHeight="48dp"
        android:text="@string/save_note"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintEnd_toEndOf="parent"
        app:layout_constraintBottom_toBottomOf="parent" />

</androidx.constraintlayout.widget.ConstraintLayout>
```

Cần cung cấp các resource string tương ứng, chẳng hạn:

```xml
<!-- res/values/strings.xml: thêm vào resources hiện có -->
<resources>
    <string name="edit_note">Chỉnh sửa ghi chú</string>
    <string name="note_title_label">Tiêu đề</string>
    <string name="note_body_label">Nội dung</string>
    <string name="save_note">Lưu ghi chú</string>
</resources>
```

Đoạn `strings.xml` là ví dụ tự chứa về các khóa liên quan; nếu dự án đã có tệp `<resources>`, hãy thêm **các `<string>` cần thiết**, không tạo hai phần tử gốc XML trong một tệp.

### 7.2. Vì sao `ScrollView` dùng cả hai chiều `0dp`?

```text
ConstraintLayout (vùng cha)
┌─────────────────────────────────┐
│ screen_title (wrap_content)      │
├────────── margin 12 dp ─────────┤
│ editor_scroll                    │  ← height = 0dp
│  ├─ EditText tiêu đề             │     top neo sau title
│  └─ EditText nội dung dài        │     bottom neo trên save_button
│           ↕ cuộn                 │
├────────── margin 12 dp ─────────┤
│ save_button                      │  ← bottom neo đáy cha
└─────────────────────────────────┘
```

Với `layout_height="0dp"`, `ScrollView` được cấp **chiều cao do hai anchor top/bottom quyết định**, không phải chiều cao vô hạn theo tổng nội dung. Nội dung bên trong có thể dài hơn viewport, và ScrollView chịu trách nhiệm cuộn.

Với `layout_width="0dp"`, ScrollView kéo giữa start và end của cha. Kích thước form bên trong dựa trên chiều rộng viewport.

Đây là ví dụ **dùng hai loại ViewGroup phối hợp đúng việc**:

- `ConstraintLayout` quyết định các vùng tương đối: header – viewport – footer.
- `ScrollView` cung cấp hành vi cuộn.
- `LinearLayout` xếp các trường nhập theo một cột; không cần dùng constraint cho từng trường trong form nếu chúng chỉ cần xếp tuần tự.

### 7.3. Vì sao `ScrollView` chỉ có một con trực tiếp?

`ScrollView` hỗ trợ một View con trực tiếp, thường là một ViewGroup như `LinearLayout`. Muốn có nhiều trường bên trong, đặt chúng trong ViewGroup con rồi cuộn cả nội dung.

`android:fillViewport="true"` yêu cầu con có thể được đo ít nhất bằng chiều cao viewport khi thích hợp, nhưng không biến `ScrollView` thành màn hình không cuộn. Nội dung dài vẫn được phép vượt viewport.

### 7.4. Điều gì xảy ra khi tiêu đề màn hình dài?

`screen_title` có width 0dp với start/end gắn vào cha và height wrap_content. Nếu bản dịch dài hoặc font scale lớn làm tiêu đề xuống hai dòng, TextView cao lên; `editor_scroll` được neo **dưới chiều cao thực** của tiêu đề, không dựa vào một `marginTop` đoán trước.

Nhờ vậy, không cần đặt `android:layout_marginTop="64dp"` trên ScrollView chỉ để né một tiêu đề giả định cao 48 dp.

### 7.5. Lưu ý bàn phím và system bars

Ví dụ XML ở trên mới chứng minh **ràng buộc bên trong vùng cha**. Khi bật edge-to-edge hoặc khi bàn phím ảo xuất hiện, vùng cha có thể thay đổi hoặc bị hệ thống che nếu không xử lý window insets/IME đúng. `ConstraintLayout` không tự biết “đáy an toàn” của cửa sổ khi nội dung vẽ dưới thanh điều hướng.

Ở mục 14 sẽ có ví dụ xử lý insets trong hệ Views. Đừng chỉ thêm `android:paddingBottom="300dp"` để né bàn phím, vì chiều cao IME thay đổi theo thiết bị.

## 8. Gắn XML với Activity bằng Kotlin

Trong một Activity dùng Views:

```kotlin
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import androidx.activity.ComponentActivity

class NoteEditorActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_note_editor)

        val title = findViewById<EditText>(R.id.note_title)
        val body = findViewById<EditText>(R.id.note_body)
        val save = findViewById<Button>(R.id.save_button)

        save.setOnClickListener {
            val newTitle = title.text.toString()
            val newBody = body.text.toString()

            if (newTitle.isBlank()) {
                title.error = "Vui lòng nhập tiêu đề"
                return@setOnClickListener
            }

            // Chuyển sự kiện lên ViewModel/repository trong app thật.
            // Không chạy truy vấn Room blocking trên main thread.
            onSaveRequested(newTitle, newBody)
        }
    }

    private fun onSaveRequested(
        title: String,
        body: String
    ) {
        // Điểm nối sang ViewModel do ứng dụng cung cấp.
        // Không coi thao tác đã lưu trước khi nhận kết quả.
    }
}
```

Ví dụ Activity làm rõ chỗ gắn XML và sự kiện; `onSaveRequested` là **stub**, không phải hàm lưu Room hoàn chỉnh. Với lộ trình Android hiện đại, nên dùng ViewModel để kiểm tra và điều phối lưu dữ liệu bất đồng bộ; không để `Activity` tự giữ toàn bộ logic nghiệp vụ hoặc gọi DAO blocking.

### View Binding

Trong dự án thực tế, `ViewBinding` giúp truy cập View an toàn hơn so với nhiều lệnh `findViewById`:

```kotlin
// Giả định đã bật buildFeatures.viewBinding = true.
private lateinit var binding: ActivityNoteEditorBinding

override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    binding = ActivityNoteEditorBinding.inflate(layoutInflater)
    setContentView(binding.root)

    binding.saveButton.setOnClickListener {
        // Gọi ViewModel với dữ liệu từ binding.noteTitle/noteBody.
    }
}
```

Đây là **biến thể** thay thế phần `setContentView(R.layout...)` ở ví dụ trên; không dùng cả hai cách inflate cho cùng một màn hình. Lớp `ActivityNoteEditorBinding` được tạo từ tên `activity_note_editor.xml` khi bật View Binding trong module.

Đối với Fragment, nên quản lý vòng đời tham chiếu binding theo **view lifecycle**, thường tạo trong `onCreateView` và dọn trong `onDestroyView`. Không giữ reference đến View đã bị hủy qua những lần Fragment tạo lại giao diện.

## 9. Chain: phân phối các nút trên một hàng

Một form có hai nút “Hủy” và “Lưu” có thể dùng **horizontal chain**. Chain xuất hiện khi các View liên kết qua những anchor hai chiều.

```xml
<Button
    android:id="@+id/cancel_button"
    android:layout_width="0dp"
    android:layout_height="wrap_content"
    android:text="@string/cancel"
    app:layout_constraintHorizontal_weight="1"
    app:layout_constraintStart_toStartOf="parent"
    app:layout_constraintEnd_toStartOf="@id/save_button"
    app:layout_constraintTop_toBottomOf="@id/editor_scroll"
    app:layout_constraintBottom_toBottomOf="parent" />

<Button
    android:id="@+id/save_button"
    android:layout_width="0dp"
    android:layout_height="wrap_content"
    android:text="@string/save_note"
    app:layout_constraintHorizontal_weight="1"
    app:layout_constraintStart_toEndOf="@id/cancel_button"
    app:layout_constraintEnd_toEndOf="parent"
    app:layout_constraintTop_toTopOf="@id/cancel_button"
    app:layout_constraintBottom_toBottomOf="@id/cancel_button" />
```

Đây là **biến thể hai nút** thay cho nút Lưu đơn trong layout mục 7, không dán nguyên hai đoạn cùng ID `save_button` vào một XML. Cũng phải điều chỉnh constraint bottom của ScrollView theo nhóm nút/anchor phù hợp khi thay cấu trúc footer.

Các thuộc tính `layout_constraintHorizontal_weight` chỉ có ý nghĩa khi các nút thực sự thuộc **horizontal chain** và dùng match constraints theo chiều liên quan. Trong ví dụ, hai nút nối từ start parent → cancel → save → end parent, nên có thể chia chiều rộng có sẵn.

### Ba kiểu chain phổ biến

| Chain style | Ý nghĩa | Khi dùng |
| --- | --- | --- |
| `spread` | Phân bổ không gian trống giữa và quanh các phần tử | Nhóm thành phần có kích thước riêng |
| `spread_inside` | Phần tử ngoài gần hai đầu, khoảng trống giữa các phần tử | Thanh hành động muốn trải đều |
| `packed` | Gom thành một nhóm, đặt vị trí nhóm theo bias | Hai nút nhỏ muốn đứng gần nhau |

Ví dụ đặt style ở **head của chain**:

```xml
app:layout_constraintHorizontal_chainStyle="packed"
```

Không đặt `chainStyle` lên mỗi nút rồi kỳ vọng tất cả chúng điều khiển chain độc lập. Vị trí head phụ thuộc hướng bố cục và thứ tự chain.

### Vì sao không luôn chia 50/50?

Ở màn hình rất hẹp hoặc font scale lớn, hai nút ngang có thể làm nhãn xuống dòng hoặc bị cắt. Khi đó, có thể xếp dọc, dùng nút chính toàn bề rộng và nút phụ ở vị trí khác, hoặc thay bố cục theo width class của cửa sổ. **ConstraintLayout giúp phân chia vị trí**, nhưng không tự chọn chiến lược UX khi không gian không đủ.

## 10. Bias: đặt View giữa hai ràng buộc

Khi một View được ràng buộc vào **cả hai cạnh** ở một trục và kích thước không lấp hết không gian, `bias` điều chỉnh vị trí tương đối.

```xml
<TextView
    android:id="@+id/help_text"
    android:layout_width="wrap_content"
    android:layout_height="wrap_content"
    android:text="@string/help_text"
    app:layout_constraintStart_toStartOf="parent"
    app:layout_constraintEnd_toEndOf="parent"
    app:layout_constraintHorizontal_bias="0.25"
    app:layout_constraintTop_toBottomOf="@id/screen_title" />
```

`0.0` nghiêng về cạnh start, `0.5` ở giữa, `1.0` nghiêng về end. Cách hiểu còn phụ thuộc hướng layout và ràng buộc thực tế.

**Bias không thay đổi kích thước của View.** Nếu một TextView có `layout_width="0dp"` trải toàn bộ chiều ngang, thay `horizontal_bias` thường không có hiệu ứng như bạn mong đợi vì không còn khoảng trống để dịch chuyển View.

Đừng dùng bias như cách thay thế một anchor bị thiếu. Biên độ dịch chuyển được xác định từ **cặp ràng buộc**, nên trước tiên phải đảm bảo các anchor đúng.

## 11. Guideline: chia bố cục theo tỷ lệ hoặc vị trí

`Guideline` là helper vô hình trong ConstraintLayout, có thể tạo đường tham chiếu theo **dp** hoặc **tỷ lệ phần trăm**.

Ví dụ muốn tạm chia màn hình danh sách/chi tiết ở 40% chiều rộng:

```xml
<androidx.constraintlayout.widget.Guideline
    android:id="@+id/column_guide"
    android:layout_width="wrap_content"
    android:layout_height="wrap_content"
    android:orientation="vertical"
    app:layout_constraintGuide_percent="0.40" />

<FrameLayout
    android:id="@+id/notes_list_container"
    android:layout_width="0dp"
    android:layout_height="0dp"
    app:layout_constraintStart_toStartOf="parent"
    app:layout_constraintEnd_toStartOf="@id/column_guide"
    app:layout_constraintTop_toTopOf="parent"
    app:layout_constraintBottom_toBottomOf="parent" />

<FrameLayout
    android:id="@+id/notes_detail_container"
    android:layout_width="0dp"
    android:layout_height="0dp"
    app:layout_constraintStart_toEndOf="@id/column_guide"
    app:layout_constraintEnd_toEndOf="parent"
    app:layout_constraintTop_toTopOf="parent"
    app:layout_constraintBottom_toBottomOf="parent" />
```

Đoạn này chỉ là bố cục **hai cột minh họa**; không dùng nguyên dạng trên màn hình điện thoại hẹp nếu mỗi cột không đủ không gian. Hãy quyết định khi nào một cột/hai cột dựa trên kích thước cửa sổ thực tế và yêu cầu UX, không cố sử dụng `40%` trong mọi trường hợp.

Guideline có thể dùng:

- `layout_constraintGuide_percent`: theo tỷ lệ.
- `layout_constraintGuide_begin`: cách một cạnh đầu theo dp.
- `layout_constraintGuide_end`: cách cạnh cuối theo dp.

Dùng một cách định vị có chủ đích cho từng guideline, thay vì đồng thời cung cấp những giá trị mâu thuẫn.

## 12. Barrier: tránh chồng lấp khi nội dung thay đổi chiều dài

Một màn hình có hai nhãn đặt cạnh nhau với độ dài không cố định. Nếu phần nội dung kế tiếp được neo dưới một nhãn bất kỳ, nó có thể đè lên nhãn kia khi bản dịch hoặc font scale lớn làm nhãn còn lại cao hơn.

`Barrier` là helper có vị trí được xác định theo ranh giới của **một nhóm View**.

```xml
<TextView
    android:id="@+id/left_hint"
    android:layout_width="0dp"
    android:layout_height="wrap_content"
    android:text="@string/left_hint"
    app:layout_constraintStart_toStartOf="parent"
    app:layout_constraintEnd_toStartOf="@id/column_guide"
    app:layout_constraintTop_toTopOf="parent" />

<TextView
    android:id="@+id/right_hint"
    android:layout_width="0dp"
    android:layout_height="wrap_content"
    android:text="@string/right_hint"
    app:layout_constraintStart_toEndOf="@id/column_guide"
    app:layout_constraintEnd_toEndOf="parent"
    app:layout_constraintTop_toTopOf="parent" />

<androidx.constraintlayout.widget.Barrier
    android:id="@+id/hints_bottom"
    android:layout_width="wrap_content"
    android:layout_height="wrap_content"
    app:barrierDirection="bottom"
    app:constraint_referenced_ids="left_hint,right_hint" />

<TextView
    android:id="@+id/next_section"
    android:layout_width="0dp"
    android:layout_height="wrap_content"
    android:layout_marginTop="12dp"
    android:text="@string/next_section"
    app:layout_constraintStart_toStartOf="parent"
    app:layout_constraintEnd_toEndOf="parent"
    app:layout_constraintTop_toBottomOf="@id/hints_bottom" />
```

Trong ví dụ, `column_guide` là guideline dọc đã được tạo ở cùng ConstraintLayout. `next_section` nằm dưới **đáy xa nhất** của hai nhãn thay vì chỉ dưới nhãn bên trái.

**Barrier không vẽ đường kẻ trên màn hình.** Nó giúp tính vị trí. Nếu muốn có một đường phân cách nhìn thấy được, dùng View hoặc drawable riêng.

### Barrier và View `GONE`

Mặc định, helper có thể tính đến các View bị `GONE` theo chính sách của thư viện. Bạn có thể xem thuộc tính `barrierAllowsGoneWidgets` khi yêu cầu không muốn các View bị ẩn tham gia xác định barrier. Hãy kiểm tra bằng trạng thái thực tế vì `GONE` và vị trí anchor có thể ảnh hưởng đến các thành phần còn lại.

## 13. Dimension ratio: giữ tỷ lệ ảnh hoặc vùng xem trước

Giả sử màn hình ghi chú có một ảnh đính kèm, muốn giữ tỷ lệ 16:9. Nếu chỉ đặt width 200 dp và height 112 dp, ảnh có thể quá bé trên tablet hoặc không vừa trên màn hình hẹp.

ConstraintLayout hỗ trợ `layout_constraintDimensionRatio` khi ít nhất một chiều được giải theo constraint:

```xml
<ImageView
    android:id="@+id/note_preview_image"
    android:layout_width="0dp"
    android:layout_height="0dp"
    android:contentDescription="@string/preview_image_description"
    android:scaleType="centerCrop"
    app:layout_constraintDimensionRatio="H,16:9"
    app:layout_constraintStart_toStartOf="parent"
    app:layout_constraintEnd_toEndOf="parent"
    app:layout_constraintTop_toTopOf="parent" />
```

Ở ví dụ này, chiều rộng được neo giữa start/end, còn chiều cao tính theo ratio (cú pháp `H,16:9` biểu đạt giải chiều cao từ tỷ lệ). Với các cấu hình constraint phức tạp hơn, cần xem chiều nào được phép xác định bởi ratio và các anchor còn lại; tránh đặt kích thước cố định mâu thuẫn với tỷ lệ.

**Ratio là quan hệ hình học, không phải thay thế cho việc tải ảnh tối ưu.** Nếu ảnh đến từ Room/URI hoặc mạng, cần kiểm soát kích thước bitmap và quá trình tải trong repository/UI để tránh giải mã ảnh gốc quá lớn trên main thread.

### Tại sao `scaleType` vẫn quan trọng?

`layout_constraintDimensionRatio` quyết định **kích thước View**, còn `android:scaleType` quyết định ảnh được vẽ **bên trong vùng View** như thế nào. `centerCrop` có thể cắt một phần ảnh; `fitCenter` giữ toàn bộ ảnh nhưng có thể tạo khoảng trống. Đây là quyết định hiển thị riêng.

## 14. WindowInsets, edge-to-edge và bàn phím trong hệ Views

Một bố cục constraint chính xác vẫn có thể bị **status bar**, **navigation bar** hoặc **IME** che nếu màn hình mở rộng tới mép cửa sổ.

Trên Android hiện đại, ứng dụng có thể bật edge-to-edge để vẽ phía sau thanh hệ thống. Khi đó, ViewGroup gốc cần xử lý insets một cách nhất quán. Không mặc định `android:fitsSystemWindows="true"` luôn đáp ứng đúng mọi chiến lược edge-to-edge mới, nhất là khi có nhiều container tự xử lý insets.

### Ví dụ áp dụng padding hệ thống và IME cho root

```kotlin
import android.graphics.Rect
import android.os.Bundle
import android.view.View
import androidx.activity.ComponentActivity
import androidx.activity.enableEdgeToEdge
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.updatePadding

class InsetsNoteEditorActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_note_editor)

        val root = findViewById<View>(R.id.editor_root)

        val initialPadding = Rect(
            root.paddingLeft,
            root.paddingTop,
            root.paddingRight,
            root.paddingBottom
        )

        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->
            val bars = insets.getInsets(
                WindowInsetsCompat.Type.systemBars()
            )
            val ime = insets.getInsets(
                WindowInsetsCompat.Type.ime()
            )

            view.updatePadding(
                left = initialPadding.left + bars.left,
                top = initialPadding.top + bars.top,
                right = initialPadding.right + bars.right,
                bottom = initialPadding.bottom +
                    maxOf(bars.bottom, ime.bottom)
            )

            // Không tự tiêu thụ insets nếu children còn cần chúng.
            insets
        }

        ViewCompat.requestApplyInsets(root)
    }
}
```

**Giải thích:**

- `enableEdgeToEdge()` cho phép cửa sổ sử dụng vùng phía sau system bars theo chính sách AndroidX Activity.
- `WindowInsetsCompat.Type.systemBars()` cung cấp insets cho thanh hệ thống.
- `WindowInsetsCompat.Type.ime()` cung cấp vùng bàn phím ảo.
- Lấy `maxOf(bars.bottom, ime.bottom)` để chừa vùng dưới theo thành phần đang chiếm nhiều hơn trong cấu hình này, **không cộng toàn bộ hai chiều cao**.
- `initialPadding` lưu lại padding thiết kế 16 dp ban đầu. Mỗi lần insets thay đổi, padding được tính **từ giá trị gốc**, tránh cộng dồn sau nhiều lần mở/đóng bàn phím.
- Trả về `insets` để không vô tình chặn các View con khác đọc insets; nếu một thành phần bên trong cũng thêm padding cho đúng vùng đó, cần điều phối tránh áp dụng lặp.

Kết quả mong muốn: nút Lưu được ràng buộc ở đáy **vùng cha đã chừa inset**; khi bàn phím xuất hiện, đáy vùng hữu dụng được đẩy lên nếu cấu hình cửa sổ phát insets phù hợp. ScrollView giữa header và footer thu hẹp nhưng vẫn có thể cuộn.

### Những lưu ý khi tích hợp

- Đoạn mã này là **một chiến lược xử lý insets ở root**. Nếu toàn bộ app đã xử lý insets ở một parent khác, không tự động thêm listener mới gây padding trùng.
- Thông số keyboard/IME thay đổi theo OS, loại bàn phím, chiều ngang và chính sách cửa sổ. Cần kiểm tra cấu hình `windowSoftInputMode` và hoạt động thực tế khi app mở bàn phím.
- Khi có màn hình với system gesture areas hoặc display cutout đặc biệt, cần xem `WindowInsetsCompat.Type.systemGestures()`/`displayCutout()` và bố trí hành động sát cạnh một cách phù hợp.
- Không đặt một chiều cao IME cố định như `280dp`.
- Nếu App sử dụng Views và Compose xen kẽ, mỗi vùng phải có một chủ thể xử lý insets rõ ràng; tránh vừa dùng padding View ở root vừa áp dụng `imePadding()` lên toàn bộ nội dung Compose cùng vùng.

## 15. `GONE`, `INVISIBLE` và thông báo lỗi biểu mẫu

Trong form ghi chú, thông báo lỗi có thể lúc hiện lúc ẩn:

```kotlin
val message = findViewById<TextView>(R.id.form_message)

message.text = "Tiêu đề không được để trống"
message.visibility = View.VISIBLE
```

Phân biệt:

| Trạng thái | View có vẽ? | View có chiếm không gian layout? |
| --- | --- | --- |
| `View.VISIBLE` | Có | Có |
| `View.INVISIBLE` | Không | **Có** theo kích thước đã bố trí |
| `View.GONE` | Không | Thông thường **không chiếm kích thước**; constraint có thể xử lý vị trí/`goneMargin` theo quy tắc riêng |

Khi thông báo lỗi chuyển từ GONE sang VISIBLE trong `LinearLayout` bên trong ScrollView, tổng chiều cao form tăng; nội dung có thể cuộn thêm để thấy thông báo. Đây là hành vi mong muốn hơn việc đặt thông báo đè lên EditText.

### `goneMargin` trong ConstraintLayout

Nếu một View được neo vào một View trung gian có thể bị `GONE`, khoảng cách cần giữ có thể khác khoảng cách lúc visible:

```xml
app:layout_constraintTop_toBottomOf="@id/optional_banner"
android:layout_marginTop="12dp"
app:layout_goneMarginTop="0dp"
```

Khi `optional_banner` bị GONE, constraint vẫn có thể tham chiếu tới vị trí của View đó trong phép giải bố cục, nhưng **khoảng cách** có thể sử dụng `goneMargin`. Đây là cơ chế riêng của ConstraintLayout, không phải thuộc tính chung cho mọi ViewGroup.

## 16. Tránh chuỗi ràng buộc sai và bố cục không ổn định

### 16.1. Thiếu ràng buộc một trục

```xml
<!-- Chưa đủ nếu không có thêm ràng buộc vị trí dọc. -->
<TextView
    android:layout_width="wrap_content"
    android:layout_height="wrap_content"
    android:text="Ghi chú"
    app:layout_constraintStart_toStartOf="parent" />
```

Layout Editor có thể hiển thị View theo tọa độ thiết kế, nhưng bản chạy thật có thể không có cùng vị trí. Thêm anchor dọc phù hợp, chẳng hạn `layout_constraintTop_toTopOf="parent"`.

### 16.2. Ràng buộc vòng không có mục tiêu rõ

Nếu `viewA` vừa nằm dưới `viewB`, vừa buộc `viewB` nằm dưới `viewA` theo cách không thể thỏa mãn, solver có thể không đặt các View như mong đợi. Cần xem toàn bộ đồ thị constraint, không chỉ sửa margin.

```text
Sai ý đồ:
A.top  → B.bottom
B.top  → A.bottom

Không có quan hệ bắt đầu rõ và các yêu cầu
có thể gây tranh chấp/chu trình không hợp lý.
```

Một **chain hợp lệ** có thể có các ràng buộc liên kết hai chiều nhưng vẫn có head/tail và anchor tới cha; đừng nhầm chain được hỗ trợ với một chu trình tùy ý không có giới hạn.

### 16.3. Text dài vượt vùng nút

Nếu hàng ghi chú chứa một TextView `wrap_content` không bị ràng buộc và một ImageButton ở cuối, tiêu đề dài có thể lấn chỗ nút. Sửa bằng:

- `TextView layout_width="0dp"`.
- `start_toStartOf="parent"`, `end_toStartOf="@id/edit_button"`.
- `maxLines`/`ellipsize` cho danh sách; màn hình chi tiết nên có cách đọc tiêu đề đầy đủ.
- Nút có vùng chạm đủ lớn, ví dụ 48 × 48 dp.

### 16.4. Dùng `translationX`/`translationY` để “vá” layout

`translationX` và `translationY` thay đổi vị trí vẽ/transform của View so với vị trí bố cục. Nó không phải giải pháp thay cho constraint, có thể làm sai vùng chạm hoặc tạo bố cục khó hiểu khi thay kích thước. Hãy sửa anchor hoặc cấu trúc ViewGroup.

### 16.5. Dùng `absoluteX`/`absoluteY` hoặc tọa độ pixel thủ công

Một bố cục dựa vào `x = 120px` chỉ hợp với một cấu hình cụ thể. Android có màn hình khác nhau về mật độ, kích thước, cutout và font scale. Dùng dp/sp và constraints phù hợp, kết hợp layout tài nguyên khác cho các nhóm kích thước nếu cần.

## 17. Tối ưu View hierarchy không phải càng ít View càng tốt

`ConstraintLayout` giảm nhu cầu lồng nhiều container chỉ để căn vị trí. Nhưng **không phải mọi màn hình đều nên có một ConstraintLayout khổng lồ**:

- Form dài có cấu trúc tuần tự thường dễ bảo trì bằng `ScrollView + LinearLayout`.
- Danh sách nhiều ghi chú nên dùng `RecyclerView` để tái sử dụng item View, thay vì đổ hàng trăm TextView trực tiếp vào một ConstraintLayout.
- Khi có các khối logic độc lập, chia thành những layout thành phần rõ trách nhiệm có thể dễ kiểm thử hơn.
- Đừng hy sinh semantics/accessibility, reusability hoặc đọc code chỉ để giảm một ViewGroup không đáng kể.

### Ví dụ danh sách ghi chú dùng RecyclerView

```text
ConstraintLayout của màn hình
├── TextView: tiêu đề
├── RecyclerView: danh sách (0dp, neo vào title/footer)
└── Button: thêm ghi chú

RecyclerView item XML:
ConstraintLayout
├── TextView: tên ghi chú (0dp, tối đa 2 dòng)
├── TextView: mô tả ngắn (0dp)
└── ImageButton: sửa (48dp)
```

`RecyclerView` thường phù hợp hơn `ScrollView` chứa một `LinearLayout` với hàng nghìn ghi chú vì cơ chế tái sử dụng item, giảm View tồn tại cùng lúc và cung cấp cập nhật danh sách hiệu quả khi sử dụng adapter/diff đúng cách.

## 18. Ví dụ item của RecyclerView với tiêu đề dài

`res/layout/item_note.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<androidx.constraintlayout.widget.ConstraintLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:padding="8dp">

    <ImageButton
        android:id="@+id/edit_button"
        android:layout_width="48dp"
        android:layout_height="48dp"
        android:contentDescription="@string/edit_note"
        android:src="@drawable/ic_edit"
        app:layout_constraintEnd_toEndOf="parent"
        app:layout_constraintTop_toTopOf="parent" />

    <TextView
        android:id="@+id/note_title"
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:layout_marginEnd="8dp"
        android:ellipsize="end"
        android:maxLines="2"
        android:textAppearance="?android:attr/textAppearanceMedium"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintEnd_toStartOf="@id/edit_button"
        app:layout_constraintTop_toTopOf="parent" />

    <TextView
        android:id="@+id/note_preview"
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:layout_marginTop="4dp"
        android:ellipsize="end"
        android:maxLines="2"
        app:layout_constraintStart_toStartOf="@id/note_title"
        app:layout_constraintEnd_toEndOf="@id/note_title"
        app:layout_constraintTop_toBottomOf="@id/note_title" />

</androidx.constraintlayout.widget.ConstraintLayout>
```

`@drawable/ic_edit` là tài nguyên vector/drawable **ứng dụng cần có** (có thể tạo bằng Vector Asset trong Android Studio). Nếu chưa có, dùng một drawable hiện hữu; đoạn XML minh họa ràng buộc, không tự tạo icon.

### Phân tích

- `ImageButton` có 48 dp cả hai chiều để có vùng bố cục phù hợp cho chạm.
- `note_title` không lấn vào nút sửa vì width 0dp và end-to-start của nút.
- `note_preview` được neo ngay dưới title với chiều rộng bằng vùng text của title.
- Khi title dài hai dòng, `note_preview` tự dịch xuống vì anchor phụ thuộc **đáy thực tế** của title.
- Item có `height="wrap_content"` nên có thể tăng chiều cao khi font scale lớn.

**Lưu ý:** nếu mô tả dài hơn tổng chiều cao của vùng hai TextView và có thể vượt chiều cao nút sửa, ConstraintLayout gốc `wrap_content` thường dựa trên các vị trí đã giải, nhưng bố cục chỉ có title/preview neo với nhau mà không có ràng buộc đáy parent. Hãy thử nhiều trạng thái thực tế và thêm các constraint bottom phù hợp nếu kết quả đo không như mong muốn. Một màn hình thực tế cũng cần cấu hình `focusable`/`clickable` của hàng và nút để tránh tương tác chồng nhau.

## 19. ViewModel/StateFlow trong hệ Views

Dù màn hình tạo bằng XML, kiến trúc **ViewModel + Repository + Room** vẫn áp dụng. Khác biệt chủ yếu nằm ở cách cập nhật giao diện:

- Compose thường dùng `collectAsStateWithLifecycle()` để chuyển `StateFlow` thành Compose state.
- Trong Activity/Fragment dùng Views, có thể dùng `lifecycleScope` kết hợp `repeatOnLifecycle(Lifecycle.State.STARTED)` để thu thập Flow rồi **gán giá trị cho các View**.

### Ví dụ đọc UI state

```kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

// Trong Activity sau setContentView(...):
lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            binding.formMessage.text = state.message
            binding.formMessage.visibility =
                if (state.message.isNullOrBlank()) {
                    View.GONE
                } else {
                    View.VISIBLE
                }

            binding.saveButton.isEnabled = !state.isSaving
        }
    }
}
```

Đoạn trên giả định `viewModel` có `uiState: StateFlow<EditorUiState>` và `binding` được khởi tạo bằng View Binding. `state.message` và `state.isSaving` là các trường ví dụ, cần khớp data class trong app thật.

### Tránh vòng lặp dữ liệu với EditText

Nếu mỗi emission từ ViewModel bạn gọi:

```kotlin
binding.noteTitle.setText(state.title)
```

ngay cả khi người dùng đang gõ và state không đổi, việc gán lại text có thể làm nhảy con trỏ, mất selection hoặc kích hoạt lại `TextWatcher`, tạo vòng lặp sự kiện.

Chỉ cập nhật EditText khi giá trị thực sự khác, và cân nhắc vị trí con trỏ:

```kotlin
val current = binding.noteTitle.text.toString()
if (current != state.title) {
    binding.noteTitle.setText(state.title)
    binding.noteTitle.setSelection(
        binding.noteTitle.text.length
    )
}
```

Với biểu mẫu phức tạp, nên có chính sách rõ ràng cho việc **nhập liệu → ViewModel → View**, không chỉ gán lại vô điều kiện. `collect` ở `repeatOnLifecycle` giúp dừng thu thập khi Activity/Fragment không ở mức STARTED, nhưng ViewModel và WorkManager **không tự hủy** chỉ vì UI ngừng quan sát.

### Tách lưu cục bộ và đồng bộ

Khi người dùng nhấn Lưu, ViewModel nên phối hợp ghi Room. Chỉ khi repository báo lưu thành công mới hiện trạng thái “Đã lưu trên thiết bị”. Đồng bộ thông qua WorkManager có thể tiếp tục trong nền và cập nhật Room khi hoàn tất, từ đó UI nhận trạng thái mới. Việc XML hay Compose vẽ giao diện không thay đổi nguyên tắc **dữ liệu chuẩn ở Room**, **sự kiện ở ViewModel**.

## 20. Chuyển dần từ Views/XML sang Compose

Một ứng dụng Android có thể đồng thời có màn hình bằng XML và Compose. Trong quá trình chuyển đổi, không cần viết lại toàn bộ một lần.

Hai hướng cơ bản:

| Hướng | Công cụ | Ý nghĩa |
| --- | --- | --- |
| Nhúng Compose vào màn hình Views | `ComposeView` | Một vùng trong Fragment/Activity XML được vẽ bằng composable |
| Nhúng Android View vào Compose | `AndroidView` | Giữ một View/SDK cũ trong màn hình Compose |

### Nhúng Compose vào XML bằng ComposeView

XML:

```xml
<androidx.compose.ui.platform.ComposeView
    android:id="@+id/compose_summary"
    android:layout_width="0dp"
    android:layout_height="wrap_content"
    app:layout_constraintStart_toStartOf="parent"
    app:layout_constraintEnd_toEndOf="parent"
    app:layout_constraintTop_toBottomOf="@id/screen_title" />
```

Kotlin:

```kotlin
val composeSummary = findViewById<ComposeView>(
    R.id.compose_summary
)

composeSummary.setContent {
    MaterialTheme {
        Text("Tóm tắt ghi chú")
    }
}
```

Đây là đoạn ghép vào màn hình phù hợp, cần các import `ComposeView`, `MaterialTheme` và `Text`. Trong Fragment, cần cấu hình chiến lược hủy composition theo view lifecycle phù hợp, ví dụ `ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed`, để tránh giữ tài nguyên khi view bị hủy.

**Ranh giới đo:** `ComposeView` vẫn là một **View** trong cây XML. ConstraintLayout phải đo và bố trí nó như những View khác. Composable bên trong cũng có đo/bố trí nội bộ; đừng nhầm `Modifier.fillMaxWidth()` của composable với việc tự có đủ ràng buộc của ComposeView bên ngoài.

### Nhúng View vào Compose

```kotlin
AndroidView(
    factory = { context ->
        TextView(context).apply {
            text = "Một thành phần Views"
        }
    },
    modifier = Modifier.fillMaxWidth(),
    update = { view ->
        view.text = "Nội dung cập nhật"
    }
)
```

Đoạn ví dụ minh họa API Compose `AndroidView`, không có nghĩa nên nhúng mọi TextView cũ vào Compose. Với thành phần đơn giản như văn bản, dùng `Text` của Compose thường hợp lý hơn. AndroidView hữu ích khi SDK/điều khiển legacy chưa có bản Compose tương đương.

## 21. Chẩn đoán bằng Layout Editor và Layout Inspector

### 21.1. Layout Editor

Android Studio Layout Editor giúp kéo View, tạo constraint, xem các đường neo và preview XML ở các kích thước. Tuy nhiên, preview không phải bằng chứng duy nhất:

- Một View có thể **được đặt bằng tọa độ design-time** nhưng chưa có constraint đầy đủ.
- Dữ liệu mẫu có thể quá ngắn, không phát hiện tràn chữ.
- Bàn phím ảo và system bars thực tế khác preview.
- Font scale, RTL và ngôn ngữ thực có thể thay đổi kích thước nội dung.

Hãy đọc **Code view** của XML để xác định chính xác anchor nào được ghi, không chỉ tin vị trí trong bản vẽ.

### 21.2. Layout Inspector

Khi chạy app trên emulator/thiết bị, Layout Inspector cho phép quan sát cây Views và kích thước/vị trí liên quan. Một quy trình điều tra:

1. Tái hiện lỗi với nội dung dài hoặc thiết bị hẹp.
2. Chọn View bị tràn hoặc bị che trong cây.
3. Kiểm tra `measuredWidth`/`width` nếu công cụ và API đang dùng hiển thị.
4. Xem `LayoutParams`, margin, padding, constraint và View cha.
5. Xác định vấn đề xảy ra vì **thiếu giới hạn đo**, **anchor sai**, **View bị che** hay **cửa sổ không chừa inset**.
6. Sửa cấu trúc XML hoặc chính sách insets; chạy lại trên hai kích thước khác nhau.

**Không xem tất cả khoảng trắng là lỗi constraint.** Khoảng trắng có thể do `wrap_content`, padding thiết kế, `bias`, chain hoặc vị trí nội dung khi ScrollView chưa đủ dài để cuộn. Cần xác định ý đồ trước khi sửa.

## 22. Kiểm tra trên nhiều kích thước, trạng thái và ngôn ngữ

Một màn hình XML cần được thử dưới nhiều điều kiện, không chỉ một thiết bị.

| Tình huống | Dữ liệu/cấu hình | Điều cần xác minh |
| --- | --- | --- |
| Màn hình thông thường | Tiêu đề ngắn, body hai dòng | Header, form, footer có khoảng cách hợp lý |
| Màn hình hẹp | Khoảng 320 dp bề rộng | Nút Lưu không mất, EditText không tràn ngang |
| Tiêu đề dài | Nhiều câu trong title | Text xuống dòng, ScrollView thu hẹp theo header |
| Body dài | 30–50 dòng văn bản | Cuộn tới cuối, không đè lên nút Lưu |
| Chiều ngang | Chiều cao giảm nhiều | Form còn cuộn được; nút thao tác truy cập được |
| Font scale lớn | 150–200% theo thiết bị | TextView/EditText tự tăng chiều cao, không bị cắt |
| RTL | Một ngôn ngữ RTL và layoutDirection RTL | Start/end được phản chiếu phù hợp |
| Bản dịch dài | Nhãn nhiều từ hơn tiếng Việt | Hai nút chain có đủ chỗ hoặc cần chuyển cấu trúc |
| IME mở | Focus ô body ở cuối | Có thể nhìn thấy caret, nút Lưu phù hợp chính sách |
| Edge-to-edge | Gesture/three-button navigation | Nội dung quan trọng không nằm sau system bars |
| GONE/VISIBLE | Hiện lỗi form | Các View bên dưới dịch chuyển đúng, không đè |
| Dữ liệu Room cập nhật | Body hoặc trạng thái thay đổi | UI cập nhật mà không nhảy con trỏ bất thường |

### Quy trình thử thực tế

1. Tạo bản ghi có tiêu đề ngắn và dài, nội dung nhiều đoạn.
2. Mở màn hình trên ít nhất một cỡ máy hẹp và một cấu hình rộng/horizontal.
3. Thử thêm nội dung, hiện lỗi, đóng/mở bàn phím.
4. Tăng cỡ chữ hệ thống, đổi ngôn ngữ/RTL nếu sản phẩm có hỗ trợ.
5. Kiểm tra cả trạng thái đầu trang, giữa và cuối ScrollView.
6. Quan sát Layout Inspector khi có bất thường và ghi lại anchor/kích thước.
7. Kiểm tra khi dữ liệu được cập nhật từ ViewModel/Room, không chỉ lúc XML vừa inflate.

## 23. Kiểm thử giao diện Views với Espresso

Espresso giúp kiểm tra một View có xuất hiện và thực hiện được tương tác. Ví dụ:

```kotlin
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.action.ViewActions.click
import androidx.test.espresso.matcher.ViewMatchers.isDisplayed
import androidx.test.espresso.matcher.ViewMatchers.withId
import androidx.test.espresso.assertion.ViewAssertions.matches
import org.junit.Test

class NoteEditorViewTest {

    @Test
    fun saveButtonIsDisplayedAndClickable() {
        onView(withId(R.id.save_button))
            .check(matches(isDisplayed()))

        onView(withId(R.id.save_button))
            .perform(click())
    }
}
```

Đây là **đoạn thân test** giả định Activity cần kiểm thử đã được khởi chạy bằng `ActivityScenarioRule` hoặc cấu hình test tương đương, và nút có hành vi phù hợp với dữ liệu hiện tại. Nếu form yêu cầu tiêu đề không rỗng, test nên nhập title trước khi nhấn Lưu hoặc kiểm tra thông báo lỗi cụ thể.

Một test chỉ kiểm tra `isDisplayed()` **không chứng minh**:

- TextView không bị cắt ký tự.
- Vùng chạm đủ lớn cho ngón tay.
- Dòng cuối của ScrollView đọc được khi IME mở.
- Constraint hoạt động đúng ở mọi cỡ cửa sổ.
- Các View không chồng nhau ở font scale 200%.

### Kiểm tra kích thước bố cục bằng ViewAssertion

```kotlin
onView(withId(R.id.save_button)).check { view, error ->
    if (error != null) throw error
    requireNotNull(view)

    val density = view.resources.displayMetrics.density
    val heightDp = view.height / density

    check(heightDp >= 48f) {
        "Nút Lưu thấp hơn 48dp: $heightDp dp"
    }
}
```

Đoạn này kiểm tra **kích thước layout của nút** sau khi giao diện đã được bố trí, không đo chiều cao icon bên trong hay vùng touch-target mở rộng ngoài layout. Đối với kích thước biên và mật độ pixel khác nhau, có thể cần dùng sai số hợp lý trong assertion và kiểm tra vùng chạm thực bằng thao tác pointer trên thiết bị.

Để kiểm tra không chồng, có thể so sánh `getGlobalVisibleRect(...)` hoặc tọa độ của các nút sau khi layout hoàn tất, nhưng cần phân biệt **hai vùng hình học không giao nhau** với việc người dùng thực sự chạm được trong điều kiện overlay/scroll/IME.

## 24. Đo hiệu năng layout trong Views

Khi View hierarchy phức tạp, việc đo và bố trí có thể ảnh hưởng thời gian dựng khung hình. Một số nguyên nhân:

- Lồng nhiều container chỉ để căn chỉnh đơn giản.
- Liên tục gọi `requestLayout()` hoặc cập nhật `LayoutParams` trong vòng lặp.
- Một View custom có `onMeasure()` làm phép tính nặng hoặc tạo đối tượng quá nhiều.
- Danh sách hàng trăm item không tái sử dụng View.
- Gán lại text không cần thiết ở mỗi emission, kích hoạt đo/draw và vòng lặp TextWatcher.
- Tải/giải mã ảnh đồng bộ trên main thread trước khi UI được bố trí.

**ConstraintLayout không bảo đảm luôn nhanh hơn mọi ViewGroup khác**. Nó có chi phí giải ràng buộc; một `LinearLayout` đơn giản cho ba mục xếp dọc có thể hoàn toàn phù hợp. Chọn cấu trúc theo **độ rõ ràng và hành vi thực tế**, rồi đo trên thiết bị thay vì tối ưu theo trực giác.

### Khi nào gọi `requestLayout()`?

Nếu custom View thay đổi kích thước mong muốn, gọi `requestLayout()` có thể yêu cầu framework đo/bố trí lại. Với thay đổi chỉ ảnh hưởng hình vẽ mà không đổi kích thước, `invalidate()` thường là lựa chọn thích hợp.

```kotlin
fun updateBadgeSize(newSizePx: Int) {
    if (badgeSizePx != newSizePx) {
        badgeSizePx = newSizePx
        requestLayout()
    }
}

fun updateBadgeColor(newColor: Int) {
    if (badgeColor != newColor) {
        badgeColor = newColor
        invalidate()
    }
}
```

Đây là các phương thức **bên trong custom View** có các trường `badgeSizePx`/`badgeColor` do bạn tự định nghĩa. Không đặt nguyên các hàm ở cấp Activity rồi gọi `requestLayout()` nếu Activity không phải View.

### Ví dụ custom View đo kích thước mong muốn

```kotlin
class NoteBadgeView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null
) : View(context, attrs) {

    private fun dp(value: Float): Int =
        (value * resources.displayMetrics.density).roundToInt()

    override fun onMeasure(
        widthMeasureSpec: Int,
        heightMeasureSpec: Int
    ) {
        val desiredWidth =
            dp(120f) + paddingLeft + paddingRight
        val desiredHeight =
            dp(48f) + paddingTop + paddingBottom

        val measuredWidth = resolveSize(
            desiredWidth,
            widthMeasureSpec
        )
        val measuredHeight = resolveSize(
            desiredHeight,
            heightMeasureSpec
        )

        setMeasuredDimension(
            measuredWidth,
            measuredHeight
        )
    }
}
```

Ví dụ cần các import `android.content.Context`, `android.util.AttributeSet`, `android.view.View` và `kotlin.math.roundToInt`. Đây chỉ là phần **đo** của một custom View; để hiển thị huy hiệu thực tế, còn cần xử lý `onDraw()` và các yêu cầu accessibility tương ứng.

`resolveSize(...)` dựa vào mode/size trong MeasureSpec. Nếu cha yêu cầu kích thước nhỏ hơn kích thước mong muốn, View không nên tự vượt ràng buộc. Nếu một custom View chứa nhiều child, cần viết `ViewGroup.onMeasure/onLayout` và đo từng child theo hợp đồng ViewGroup, không sao chép trực tiếp đoạn code đơn giản này.

## 25. Lỗi thường gặp và hướng khắc phục

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| View hiện ở góc (0,0) hoặc vị trí lạ | Thiếu anchor ngang/dọc | Cung cấp constraint rõ cho mỗi trục |
| TextView đè nút bên phải | `wrap_content` quá rộng hoặc thiếu end constraint | `width=0dp` và neo start/end, cân nhắc ellipsis |
| ScrollView không cuộn đúng | Dùng `wrap_content` chiều cao không phù hợp hoặc sai anchor | `height=0dp`, top/bottom anchors và một child trực tiếp |
| Nút Lưu biến mất ở chiều ngang | Nội dung không cuộn, không chừa vùng footer | Chia header–viewport–footer bằng ConstraintLayout |
| Form nằm sau navigation bar | Edge-to-edge chưa xử lý insets | Áp dụng WindowInsets ở tầng thích hợp |
| Nút nằm dưới bàn phím | IME chưa được xử lý hoặc thiếu vùng cuộn | Xem soft input mode, IME inset, scroll |
| Chữ bị cắt ở font scale lớn | Chiều cao cố định quá nhỏ | `wrap_content`, minHeight phù hợp, tránh khóa height |
| Trường phụ hiện gây đè nội dung | Đang dùng vị trí cố định/`INVISIBLE` không đúng | Neo theo View trước, hiểu GONE vs INVISIBLE |
| GONE tạo khoảng trống khó hiểu | Anchor/goneMargin hoặc Barrier tính cả View ẩn | Kiểm tra `goneMargin` và helper policy |
| Hai nút không chia đều | Chain chưa nối hai chiều hoặc width không phải match constraint | Xác minh cấu trúc chain và weight |
| Bias không tác dụng | View lấp toàn không gian hoặc thiếu hai anchor | Xem kích thước và cặp constraint |
| View với ratio vỡ hình | Ratio bị mâu thuẫn với các kích thước/constraint khác | Xác định chiều được suy từ ratio |
| Preview ổn nhưng máy thật lỗi | Dữ liệu/font/insets khác | Chạy emulator/thiết bị thật với tình huống biên |
| Thay text làm con trỏ EditText nhảy | Gọi `setText()` vô điều kiện từ collector Flow | Chỉ cập nhật khi cần, giữ selection |
| Danh sách chậm khi nhiều ghi chú | Inflate tất cả item, lồng nhiều layout, cập nhật nhiều lần | RecyclerView, DiffUtil, đo hiệu năng thực tế |

## 26. Bài thực hành

### Bài 1 — Chọn đúng kích thước trong ConstraintLayout

Một `TextView` có tiêu đề ghi chú dài và nút Sửa 48 dp ở cuối một hàng. Bạn cần để tiêu đề tự xuống tối đa hai dòng, không lấn vào nút.

Hãy chọn `layout_width` cho tiêu đề, nêu **hai anchor ngang** cần có, và giải thích vì sao `match_parent` không phải lựa chọn tốt trong trường hợp này.

### Bài 2 — Tìm lỗi đo và bố trí

Một `ScrollView` trong màn hình ghi chú đặt:

```xml
android:layout_width="match_parent"
android:layout_height="wrap_content"
app:layout_constraintTop_toBottomOf="@id/screen_title"
```

Nội dung dài làm nó tràn xuống dưới nút Lưu. Hãy đề xuất thay đổi cần thiết về `width`, `height` và các constraint để ScrollView chiếm **chính xác vùng giữa tiêu đề và nút Lưu**.

### Bài 3 — Phân biệt `MeasureSpec`

Giải thích ý nghĩa của:

- `EXACTLY 300 px`.
- `AT_MOST 300 px`.
- `UNSPECIFIED`.

Nêu vì sao `0dp` trong XML ConstraintLayout **không có nghĩa** child luôn được đo theo `UNSPECIFIED`.

### Bài 4 — Sắp xếp hai nút trong chain

Một form có nút Hủy và Lưu, yêu cầu chúng cùng rộng khi đủ không gian. Hãy mô tả các liên kết:

```text
parent.start → Hủy → Lưu → parent.end
```

Cần dùng `layout_width` nào và đặt `layout_constraintHorizontal_weight` ở đâu? Khi màn hình hẹp và font scale cao, vì sao vẫn có thể phải đổi cấu trúc hai nút?

### Bài 5 — Barrier và nội dung bản dịch dài

Hai nhãn đứng cùng hàng, một nhãn tiếng Việt dài hơn bản tiếng Anh và xuống ba dòng. Phần nội dung tiếp theo bị đè lên vì chỉ neo dưới nhãn còn lại.

Đề xuất sử dụng `Barrier` và chỉ ra `barrierDirection` thích hợp. Khi nào nên kiểm tra cách Barrier xử lý View `GONE`?

### Bài 6 — IME và edge-to-edge

Màn hình dùng ConstraintLayout và đặt nút Lưu ở bottom-to-bottom của parent. Trên thiết bị bật edge-to-edge, nút Lưu bị thanh điều hướng hoặc bàn phím che.

Vì sao thêm `layout_marginBottom="24dp"` chưa phải giải pháp tin cậy? Hãy mô tả cách lấy system bar/IME insets và điều chỉnh padding gốc mà không cộng dồn sau nhiều lần mở/đóng bàn phím.

### Bài 7 — Kiểm thử và chẩn đoán

Layout Editor hiển thị đẹp ở kích thước 393 × 852 dp nhưng app bị tràn chữ ở màn hình hẹp 320 dp và font scale 200%. Viết kế hoạch kiểm tra với Layout Inspector và ít nhất ba ca test để phân biệt **View đo sai**, **ràng buộc thiếu**, **vùng bị che bởi IME**.

### Bài 8 — Kết nối Room và ViewModel

Một DAO Room trả `Flow<List<NoteEntity>>`, còn màn hình danh sách được dựng bằng `RecyclerView` trong XML. Hãy mô tả chỗ thu thập Flow theo lifecycle và cách chuyển dữ liệu sang adapter, tránh gọi DAO/blocking SQL trong `onBindViewHolder()`.

### Tự đối chiếu

**Bài 1:** Chọn `android:layout_width="0dp"`, neo `start_toStartOf="parent"` và `end_toStartOf="@id/edit_button"`, dùng `maxLines="2"` và `ellipsize="end"`. Width được xác định trong vùng còn lại, tránh chồng nút.

**Bài 2:** Đặt `width="0dp"`, `height="0dp"`, hai anchor ngang về start/end parent, top-to-bottom của title và bottom-to-top của save_button. ScrollView phải có một ViewGroup con trực tiếp để chứa nhiều trường.

**Bài 3:** `EXACTLY` yêu cầu đúng 300 px, `AT_MOST` cho phép không vượt 300 px, `UNSPECIFIED` không áp giới hạn ở chiều đó. `0dp` trong ConstraintLayout là **MATCH_CONSTRAINT**, thuộc cấp LayoutParams và solver, không phải mode MeasureSpec.

**Bài 4:** Hai nút liên kết hai chiều tạo horizontal chain. Dùng `width="0dp"`, mỗi nút có `layout_constraintHorizontal_weight="1"` để chia phần chiều rộng phù hợp. Khi font lớn hoặc nhãn dài, cần kiểm tra cắt chữ và cân nhắc xếp dọc.

**Bài 5:** Dùng Barrier với `barrierDirection="bottom"` tham chiếu hai nhãn. Phần tiếp theo đặt top-to-bottom của Barrier, tự dịch xuống theo đáy nhãn cao hơn. Nếu một nhãn GONE, kiểm tra chính sách `barrierAllowsGoneWidgets` và mục tiêu UX.

**Bài 6:** System bars và IME có kích thước thay đổi. Dùng `ViewCompat.setOnApplyWindowInsetsListener`, đọc `WindowInsetsCompat.Type.systemBars()/ime()`, tính bottom phù hợp và dựa trên **initialPadding**. Giữ ScrollView có thể cuộn.

**Bài 7:** Kiểm tra View đo/bố trí ở Layout Inspector, XML constraints từng trục, dữ liệu dài, cỡ chữ lớn và IME thật. Test cả đầu/cuối ScrollView và khi hiển thị lỗi; một test `isDisplayed()` của nút không đủ chứng minh mọi dòng văn bản đọc được.

**Bài 8:** DAO → Repository → ViewModel. Activity/Fragment dùng `lifecycleScope` + `repeatOnLifecycle(STARTED)` để quan sát `StateFlow`/Flow đã ánh xạ, rồi `submitList(...)` qua adapter phù hợp. Không chạy truy vấn blocking trong item binding; WorkManager cập nhật Room để UI quan sát lại nguồn dữ liệu.

## 27. Ghi nhớ

**Đo** quyết định một View được cấp bao nhiêu không gian; **bố trí** quyết định nó nằm ở đâu; **vẽ** tạo nội dung hiển thị. `ConstraintLayout` cung cấp các quan hệ start/end/top/bottom, chain, bias và helper để bố cục tự điều chỉnh khi nội dung hoặc kích thước màn hình thay đổi. Trong ConstraintLayout, `0dp` thường là **match constraints**, cần những anchor đầy đủ; nó không đồng nghĩa 0 pixel hay một `MeasureSpec` không giới hạn.

Với màn hình ghi chú, hãy phân chia **tiêu đề – vùng cuộn – nút thao tác** dựa trên constraint, tránh vị trí cố định, xử lý WindowInsets/IME, kiểm tra font scale, RTL và màn hình hẹp. Khi tích hợp vào ứng dụng **Kotlin + ViewModel + Room + WorkManager** hoặc cùng tồn tại với **Jetpack Compose**, cơ chế đo/bố trí của Views tiếp tục hoạt động độc lập với cách dữ liệu được tải và lưu. Chỉ sau khi thử trên thiết bị, xem Layout Inspector và đánh giá các tình huống biên mới có thể kết luận màn hình hoạt động đáng tin cậy trước khi phát hành qua Google Play.
