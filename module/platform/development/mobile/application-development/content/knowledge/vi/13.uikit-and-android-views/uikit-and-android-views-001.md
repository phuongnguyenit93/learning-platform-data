# Thiết kế layout với Android Views và ViewGroup

## Mục tiêu học tập

Sau khi học xong, người học có thể:

1. Mô tả **Android View hierarchy**, vai trò của View và ViewGroup, cùng chu trình **measure → layout → draw** khi hệ thống tạo giao diện.
2. Dùng chính xác **match_parent**, **wrap_content**, kích thước có ràng buộc, **dp/sp**, padding/margin và LayoutParams thuộc **ViewGroup cha**.
3. Chọn **LinearLayout, FrameLayout, ConstraintLayout, ScrollView, RecyclerView** và các container chuyên biệt đúng theo nhu cầu.
4. Thiết kế một màn hình biểu mẫu Android bằng **XML Views**, có vùng cuộn và thanh hành động cố định, rồi kết nối với Activity qua Kotlin.
5. Xử lý **WindowInsets**, bàn phím (IME), system bars, cỡ chữ lớn, RTL, TalkBack và kích thước cửa sổ khác nhau.
6. Giải thích sự khác biệt về trạng thái, vòng đời, hiệu năng và khả năng tái sử dụng giữa **Android Views**, **Jetpack Compose** và **UIKit**.
7. Kiểm thử layout trên thiết bị thật/emulator, phát hiện vấn đề chồng lấn, vùng chạm, layout quá sâu, lỗi đo đạc và state khi Activity tái tạo.

**Bối cảnh:** Trong phát triển ứng dụng di động, nhiều dự án Android hiện nay dùng Jetpack Compose, nhưng **Android Views và ViewGroup** vẫn xuất hiện trong màn hình XML lâu năm, SDK bên thứ ba, các điều khiển đặc thù và những dự án chuyển đổi dần sang Compose. Bài này tập trung **Android Views**; việc đối chiếu UIKit của iOS chỉ nhằm phân biệt mô hình nền tảng trong chương “UIKit và Android Views”. Ví dụ sử dụng ứng dụng ghi nhận biên bản hiện trường có dữ liệu nhập, ảnh đính kèm, lưu ngoại tuyến và đồng bộ nền.

## 1. Cây View trong một màn hình Android

Android sử dụng hệ thống phân cấp các đối tượng hiển thị. Một **View** đại diện cho một phần giao diện có thể được đo, bố trí, vẽ và nhận tương tác. Một **ViewGroup** là View đặc biệt **chứa các View con** và quy định cách đo, bố trí con.

Ví dụ:

```text
Activity
└── Window / nội dung của Activity
    └── ConstraintLayout (ViewGroup gốc)
        ├── TextView (tiêu đề)
        ├── ScrollView (ViewGroup, vùng cuộn)
        │   └── LinearLayout (ViewGroup)
        │       ├── TextView (nhãn)
        │       ├── EditText (ô nhập)
        │       └── TextView (hướng dẫn)
        └── LinearLayout (ViewGroup, thanh hành động)
            ├── Button (Hủy)
            └── Button (Lưu)
```

**Không phải ViewGroup nào cũng tự cuộn**. Một LinearLayout nhiều con có thể vươn ngoài màn hình nếu không được đặt trong vùng cuộn phù hợp. Ngược lại, ScrollView quản lý cuộn nhưng không nên là container tùy ý cho nhiều con trực tiếp.

### 1.1. View và ViewGroup khác nhau thế nào?

| Vai trò | View | ViewGroup |
| --- | --- | --- |
| Hiển thị nội dung | TextView, ImageView, EditText, Button | Bản thân container có thể có nền, viền và hình vẽ riêng |
| Chứa con trực tiếp | Thông thường không | Có, một hay nhiều tùy loại |
| Tham gia measure/layout/draw | Có | Có, đồng thời quyết định kích thước/vị trí con |
| Nhận tương tác | Có thể nhận click, focus, touch | Có thể nhận/phân phối hoặc chặn sự kiện theo hợp đồng |
| Quy định LayoutParams cho con | Không | **ViewGroup cha** quyết định loại LayoutParams |
| Tối ưu lồng nhau | Không liên quan đến số con | Cấu trúc quá sâu có thể làm tăng chi phí đo/bố trí |

**Ví dụ nhận diện:** TextView và Button đều là View; LinearLayout, FrameLayout, ConstraintLayout, ScrollView và RecyclerView đều là các dạng ViewGroup. RecyclerView còn quản lý việc tạo/tái sử dụng item view.

### 1.2. Mỗi thành phần có một trách nhiệm

Đừng đặt toàn bộ logic mạng, đăng nhập và đồng bộ vào một View custom. View nên tập trung biểu diễn trạng thái và nhận tương tác; Activity/Fragment/ViewModel/use case/repository chịu những trách nhiệm khác theo kiến trúc ứng dụng.

Một luồng điển hình:

```mermaid
flowchart TD
    U["Người dùng"] --> V["View: Button / EditText"]
    V --> C["Activity hoặc Fragment<br/>chuyển sự kiện UI"]
    C --> VM["ViewModel / use case"]
    VM --> R["Repository"]
    R --> DB["Lưu cục bộ"]
    R --> API["Backend khi phù hợp"]
    DB --> VM
    VM --> C
    C --> V
```

Hành động **nhấn Lưu** không tự đồng nghĩa đã lưu; UI chỉ được hiển thị “Đã lưu trên thiết bị” sau khi repository xác nhận local commit.

## 2. Chu trình measure → layout → draw

Khi một View được đưa vào cây UI, Android phải xác định:

1. **Measure:** mỗi View cần bao nhiêu không gian theo giới hạn của cha?
2. **Layout:** mỗi View được đặt ở vị trí nào trong vùng cha?
3. **Draw:** các View tự vẽ nền, nội dung và phần liên quan ra bề mặt hiển thị.

```mermaid
flowchart LR
    M["Measure<br/>Tính kích thước"] --> L["Layout<br/>Đặt vị trí"]
    L --> D["Draw<br/>Hiển thị"]
    D --> I["Tương tác / cập nhật state"]
    I -->|Thay đổi kích thước hoặc cấu trúc| M
    I -->|Chỉ cần vẽ lại| D
```

Đây là mô hình khái niệm; hệ thống có thể tối ưu việc vẽ, yêu cầu nhiều lần đo và điều phối theo frame.

### 2.1. MeasureSpec: cha đặt giới hạn cho con

Android dùng **MeasureSpec** để truyền ràng buộc trong quá trình đo:

| Chế độ | Ý nghĩa | Trường hợp thường gặp |
| --- | --- | --- |
| **EXACTLY** | Kích thước phải bằng một giá trị đã biết | Cha cấp chiều cố định hoặc xác định kích thước từ match_parent/ràng buộc |
| **AT_MOST** | Có thể nhỏ hơn hoặc bằng giới hạn | Con wrap_content trong một vùng có giới hạn |
| **UNSPECIFIED** | Không áp giới hạn trên trục tương ứng | Một số phép đo trong container cuộn hoặc trường hợp đặc biệt |

**MeasureSpec không phải thuộc tính XML mà người dùng thường đặt trực tiếp**. Nó được ViewGroup tính từ kích thước của chính mình, LayoutParams của con, padding/margin và các điều kiện khác.

### 2.2. ViewGroup thường điều khiển cách đo

Với một LinearLayout có orientation="vertical":

- Cha đo các con theo thứ tự và chiều dọc;
- Các con chiếm không gian tùy height, margin, weight và các ràng buộc;
- Cha đặt chúng dọc theo trục chính.

Với ConstraintLayout:

- Các cạnh và ràng buộc giúp bộ giải quyết xác định vị trí/kích thước;
- Kích thước **0dp** của một con trong chiều bị ràng buộc thường biểu thị **MATCH_CONSTRAINT**, không phải “không hiển thị”;
- Nếu ràng buộc thiếu hoặc mâu thuẫn, kết quả có thể không đúng mong đợi.

Với custom ViewGroup, lập trình viên có thể cần tự cài đặt onMeasure/onLayout cho con; **không nên viết custom ViewGroup chỉ để sắp xếp hai nút cạnh nhau** nếu container chuẩn đã đủ.

### 2.3. requestLayout khác invalidate

- **requestLayout():** yêu cầu hệ thống xem xét đo/bố trí lại khi các kích thước, constraint hoặc hình học thay đổi.
- **invalidate():** yêu cầu vẽ lại vùng hiển thị khi nội dung hình ảnh thay đổi nhưng kích thước không cần đổi.

Trong phần lớn trường hợp dùng TextView, Button và layout chuẩn, **framework tự yêu cầu cập nhật phù hợp** khi thay nội dung/thuộc tính. Không cần gọi requestLayout thủ công sau mọi setText.

**Sai lầm phổ biến:** cập nhật layout liên tục trong onDraw hoặc tạo vòng lặp requestLayout không cần thiết, gây jank. Nếu viết custom View, phải hiểu khi nào thật sự cần đo lại.

## 3. Kích thước và khoảng cách trong Android XML

### 3.1. match_parent, wrap_content và số dp

Ví dụ:

```xml
<TextView
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:padding="16dp"
    android:textSize="18sp"
    android:text="@string/report_editor_title" />
```

- **match_parent:** muốn chiếm vùng cha cho phép theo trục tương ứng.
- **wrap_content:** kích thước theo nội dung, trong giới hạn của cha.
- **dp:** đơn vị độc lập tương đối với mật độ màn hình, thường dùng cho khoảng cách/kích thước thành phần UI.
- **sp:** đơn vị kích thước chữ có tính đến cài đặt phóng to chữ của người dùng.
- **px:** pixel vật lý; không nên dùng làm đơn vị cố định cho hầu hết kích thước UI trên nhiều thiết bị.

**Không dùng sp cho padding** chỉ vì phần tử chứa chữ. Khoảng cách thường dùng dp; cỡ chữ và thuộc tính typography tương ứng dùng sp.

### 3.2. Padding và margin

| Thuộc tính | Áp dụng ở đâu? | Ví dụ |
| --- | --- | --- |
| **android:padding** | Khoảng cách **bên trong** View, từ biên tới nội dung/con | Nội dung nút cách viền 12dp |
| **android:layout_margin** | Khoảng cách **bên ngoài** View, do ViewGroup cha tính | Khoảng cách từ EditText đến nút |
| **android:layout_marginStart/End** | Margin theo hướng bắt đầu/kết thúc chữ | Layout hỗ trợ ngôn ngữ LTR/RTL |
| **android:minHeight/minWidth** | Kích thước tối thiểu | Tạo vùng tương tác đủ lớn |
| **android:gravity** | Căn nội dung **bên trong** một View hoặc bố trí con của một số container | Căn chữ giữa trong Button |
| **android:layout_gravity** | Định vị một con theo khả năng của ViewGroup cha | Đặt overlay ở góc trong FrameLayout |

Không đánh đồng **gravity** và **layout_gravity**. ConstraintLayout thường dùng **constraints** để xác định vị trí, không phải layout_gravity.

### 3.3. Margin theo hướng

Ưu tiên **layout_marginStart/layout_marginEnd** thay vì left/right cho layout hỗ trợ cả ngôn ngữ đọc từ phải sang trái. Với hình ảnh/biểu tượng có ý nghĩa hướng, kiểm tra yêu cầu **autoMirrored** hoặc RTL cụ thể, không phản chiếu tùy tiện những biểu tượng cần giữ nghĩa.

### 3.4. 0dp không mang cùng nghĩa ở mọi ViewGroup

**Trong LinearLayout dùng weight**, con theo trục chính thường được đặt kích thước **0dp** cộng layout_weight để chia vùng còn lại.

**Trong ConstraintLayout**, 0dp theo một trục được giải bằng **MATCH_CONSTRAINT** nếu có ràng buộc phù hợp.

**Trong FrameLayout**, đặt 0dp chỉ đơn giản có thể làm View không có vùng hiển thị theo trục đó. Không mang nguyên thói quen sử dụng 0dp từ một container sang container khác.

## 4. Các ViewGroup quan trọng và khi nào chọn

| ViewGroup | Cách bố trí chính | Nên dùng | Tránh dùng sai |
| --- | --- | --- | --- |
| **LinearLayout** | Xếp con theo chiều ngang/dọc, có weight | Nhóm nút, form ngắn, hàng công cụ đơn giản | Lồng 5–8 cấp chỉ để căn vài phần tử |
| **FrameLayout** | Xếp chồng các con trong một vùng | Placeholder, overlay loading, vùng chứa Fragment | Cố tạo các form phức tạp bằng margin tuyệt đối |
| **ConstraintLayout** (AndroidX) | Ràng buộc vị trí và kích thước giữa các con | Màn hình phức tạp muốn cây layout tương đối phẳng | Bỏ constraint rồi dựa vào vị trí trong editor |
| **ScrollView** | Cuộn theo trục dọc, một con trực tiếp | Biểu mẫu có nhiều trường, nội dung dài hữu hạn | Cho nhiều con trực tiếp; chứa danh sách dài không tái sử dụng |
| **HorizontalScrollView** | Cuộn ngang, một con trực tiếp | Dãy nội dung hẹp có lý do cuộn ngang | Thay thế toàn bộ adaptive layout |
| **RecyclerView** (AndroidX) | Tái sử dụng item theo LayoutManager | Danh sách/hệ thống thẻ có nhiều dữ liệu | Nhét vào ScrollView cho cùng hướng cuộn, không quản lý chiều cao |
| **GridLayout** | Chia hàng/cột cho tập con nhỏ | Bảng nút/ô nhỏ đơn giản | Danh sách hàng ngàn item |
| **CoordinatorLayout** (AndroidX) | Điều phối hành vi giữa các view, ví dụ app bar/scroll | Màn hình Material có app bar và scroll behavior | Xem là thay thế mặc định cho mọi ViewGroup |

**ConstraintLayout và RecyclerView thuộc thư viện AndroidX**, không phải cứ có Android framework SDK là dùng được mà không có dependency. Khi copy ví dụ, phải có thư viện phiên bản tương thích với AGP, compileSdk và project.

### 4.1. LinearLayout và weight

Ví dụ hai nút chiếm không gian tương đương:

```xml
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="horizontal">

    <Button
        android:id="@+id/cancelButton"
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:layout_weight="1"
        android:layout_marginEnd="8dp"
        android:text="@string/cancel" />

    <Button
        android:id="@+id/saveButton"
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:layout_weight="1"
        android:text="@string/save" />
</LinearLayout>
```

**Vì sao width="0dp"?** Vì orientation="horizontal", chiều chính là ngang; weight chia phần chiều ngang còn lại. Nếu orientation="vertical" và muốn chia chiều cao, cân nhắc **height="0dp"** với layout_weight.

**Không nên** dùng weight cho mọi chiều kích thước khi màn hình có quan hệ ràng buộc phức tạp: đo nhiều lượt có thể tăng chi phí và khiến thiết kế khó đọc.

### 4.2. FrameLayout và overlay

Ví dụ overlay tiến trình:

```xml
<FrameLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent">

    <TextView
        android:layout_width="match_parent"
        android:layout_height="match_parent"
        android:gravity="center"
        android:text="@string/report_content_placeholder" />

    <ProgressBar
        android:id="@+id/loadingIndicator"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:layout_gravity="center"
        android:visibility="gone" />
</FrameLayout>
```

Chỉ dùng overlay chặn thao tác nếu **trạng thái nghiệp vụ thật sự yêu cầu**. Nếu tải dữ liệu từ mạng, có thể cho người dùng xem dữ liệu cache với chỉ báo đang cập nhật thay vì khóa toàn bộ màn hình.

### 4.3. ScrollView có một direct child

Một ScrollView thường chứa một container con như LinearLayout, rồi con này chứa nhiều trường.

```xml
<ScrollView
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:fillViewport="true">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:orientation="vertical">

        <TextView
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="@string/report_notes_label" />

        <EditText
            android:id="@+id/notesInput"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:hint="@string/report_notes_hint"
            android:inputType="textMultiLine" />
    </LinearLayout>
</ScrollView>
```

**Lưu ý:** Khi có một RecyclerView dài, thường nên để RecyclerView quản lý cuộn của chính nó thay vì đặt toàn bộ RecyclerView trong ScrollView cùng trục. Trường hợp nested scrolling cần kiến trúc cụ thể để tránh đo lường không tối ưu và xử lý cuộn khó kiểm soát.

## 5. Layout mẫu: màn hình tạo biên bản Android

**Yêu cầu UI:**

- Có tiêu đề màn hình ở phía trên;
- Các trường nhập có thể cuộn;
- Hai nút **Hủy/Lưu** nằm ở vùng hành động phía dưới;
- Không mất nút khi bàn phím xuất hiện;
- Không phụ thuộc một chiều cao điện thoại cố định;
- Hoạt động với cỡ chữ lớn và hệ điều hướng khác nhau.

Một cách bố trí là **ConstraintLayout gốc** chứa tiêu đề, vùng ScrollView có chiều cao linh hoạt và footer là LinearLayout.

### 5.1. Sơ đồ ràng buộc

```mermaid
flowchart TB
    ROOT["ConstraintLayout: nội dung Activity"]
    ROOT --> TOP["TextView tiêu đề<br/>ràng buộc top/start/end"]
    ROOT --> FORM["ScrollView: height=0dp<br/>top dưới tiêu đề, bottom trên footer"]
    ROOT --> FOOT["LinearLayout: Hủy / Lưu<br/>ràng buộc bottom/start/end"]
    FORM --> INNER["LinearLayout dọc"]
    INNER --> TITLE["Nhãn + EditText tiêu đề"]
    INNER --> NOTE["Nhãn + EditText mô tả"]
    INNER --> STATUS["Chỉ báo lưu / đồng bộ"]
```

ScrollView nhận chiều cao còn lại giữa tiêu đề và footer; vì vậy nội dung dài **cuộn trong form** mà không đẩy footer ra ngoài cửa sổ.

### 5.2. Tệp res/layout/activity_report_editor.xml

```xml
<?xml version="1.0" encoding="utf-8"?>
<androidx.constraintlayout.widget.ConstraintLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:id="@+id/reportRoot"
    android:layout_width="match_parent"
    android:layout_height="match_parent">

    <TextView
        android:id="@+id/screenTitle"
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:layout_marginStart="16dp"
        android:layout_marginEnd="16dp"
        android:layout_marginTop="12dp"
        android:text="@string/report_editor_title"
        android:textSize="22sp"
        android:textStyle="bold"
        app:layout_constraintTop_toTopOf="parent"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintEnd_toEndOf="parent" />

    <ScrollView
        android:id="@+id/formScroll"
        android:layout_width="0dp"
        android:layout_height="0dp"
        android:fillViewport="true"
        android:clipToPadding="false"
        app:layout_constraintTop_toBottomOf="@id/screenTitle"
        app:layout_constraintBottom_toTopOf="@id/actionBar"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintEnd_toEndOf="parent">

        <LinearLayout
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:orientation="vertical"
            android:paddingStart="16dp"
            android:paddingEnd="16dp"
            android:paddingTop="16dp"
            android:paddingBottom="16dp">

            <TextView
                android:id="@+id/reportTitleLabel"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:labelFor="@id/reportTitleInput"
                android:text="@string/report_title_label" />

            <EditText
                android:id="@+id/reportTitleInput"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:hint="@string/report_title_hint"
                android:inputType="textCapSentences"
                android:maxLines="2" />

            <TextView
                android:id="@+id/reportNotesLabel"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="16dp"
                android:labelFor="@id/reportNotesInput"
                android:text="@string/report_notes_label" />

            <EditText
                android:id="@+id/reportNotesInput"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:minLines="4"
                android:gravity="top|start"
                android:hint="@string/report_notes_hint"
                android:inputType="textCapSentences|textMultiLine" />

            <TextView
                android:id="@+id/saveStateText"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="16dp"
                android:text="@string/report_not_saved" />

        </LinearLayout>
    </ScrollView>

    <LinearLayout
        android:id="@+id/actionBar"
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:orientation="horizontal"
        android:paddingStart="16dp"
        android:paddingEnd="16dp"
        android:paddingTop="8dp"
        android:paddingBottom="8dp"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintEnd_toEndOf="parent"
        app:layout_constraintBottom_toBottomOf="parent">

        <Button
            android:id="@+id/cancelButton"
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:layout_marginEnd="8dp"
            android:text="@string/cancel" />

        <Button
            android:id="@+id/saveButton"
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:text="@string/save" />
    </LinearLayout>

</androidx.constraintlayout.widget.ConstraintLayout>
```

**Giải thích chi tiết:**

- **root** là ConstraintLayout, còn **footer** là LinearLayout; hai container có trách nhiệm khác nhau.
- Các phần tử có chiều ngang **0dp** trong ConstraintLayout được ràng buộc cả **start/end** để chiếm không gian giữa hai phía. Nếu đặt 0dp nhưng không có ràng buộc tương ứng, layout có thể không đúng.
- **formScroll height="0dp"** được ràng buộc từ dưới tiêu đề đến trên thanh hành động, tạo vùng cuộn không lấn footer.
- Hai Button trong LinearLayout có width="0dp" và weight=1 vì đây là **trục ngang**.
- **android:labelFor** nối nhãn văn bản với trường nhập cho trợ năng khi thích hợp.
- Dùng **start/end** thay left/right để hỗ trợ RTL.
- **Các chuỗi** cần được đưa vào resources, tránh hardcode trong XML nguồn phát hành.

### 5.3. Tệp res/values/strings.xml tương ứng

```xml
<resources>
    <string name="report_editor_title">Tạo biên bản</string>
    <string name="report_title_label">Tiêu đề</string>
    <string name="report_title_hint">Nhập tiêu đề</string>
    <string name="report_notes_label">Nội dung biên bản</string>
    <string name="report_notes_hint">Mô tả vấn đề và các bước xử lý</string>
    <string name="report_not_saved">Chưa lưu trên thiết bị</string>
    <string name="report_saving">Đang lưu…</string>
    <string name="report_saved_locally">Đã lưu trên thiết bị, chờ đồng bộ</string>
    <string name="report_save_failed">Chưa lưu được. Hãy thử lại.</string>
    <string name="cancel">Hủy</string>
    <string name="save">Lưu</string>
    <string name="report_content_placeholder">Nội dung sẽ hiển thị ở đây</string>
</resources>
```

**Chú ý:** Nếu dự án đã có resources trùng tên, không tạo thêm trùng lặp. Đây là dữ liệu ví dụ để người học hiểu cấu trúc, không phải yêu cầu sửa một dự án thực tế trong bài học này.

## 6. Kết nối XML với Activity bằng Kotlin

Sau khi định nghĩa XML, Activity phải nạp đúng layout:

```kotlin
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity

class ReportEditorActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_report_editor)

        val titleInput =
            findViewById<EditText>(R.id.reportTitleInput)
        val notesInput =
            findViewById<EditText>(R.id.reportNotesInput)
        val saveButton =
            findViewById<Button>(R.id.saveButton)
        val cancelButton =
            findViewById<Button>(R.id.cancelButton)
        val stateText =
            findViewById<TextView>(R.id.saveStateText)

        saveButton.setOnClickListener {
            val title = titleInput.text.toString().trim()
            val notes = notesInput.text.toString()

            if (title.isBlank()) {
                titleInput.error = "Cần nhập tiêu đề"
                titleInput.requestFocus()
                return@setOnClickListener
            }

            stateText.setText(R.string.report_saving)

            // TODO: Gửi yêu cầu tới ViewModel/use case.
            // Chỉ sau khi local transaction thành công mới:
            // stateText.setText(R.string.report_saved_locally)
            // Nếu thất bại, dùng report_save_failed.
            // KHÔNG thực hiện lưu DB/network blocking trên main thread.
        }

        cancelButton.setOnClickListener {
            // Tùy nghiệp vụ: xác nhận nếu form có thay đổi chưa lưu.
            finish()
        }
    }
}
```

**Đây là khung nối sự kiện UI, không phải implementation lưu dữ liệu hoàn chỉnh.** Nó không báo đã lưu cho đến khi thực sự có repository commit. Dự án có thể dùng **ViewBinding** để truy cập View có type safety và ít phải dùng findViewById.

### 6.1. ViewBinding khác DataBinding

- **ViewBinding:** sinh lớp binding cho layout, giúp tham chiếu các View theo ID, ít cast sai và ít lỗi null.
- **DataBinding Library:** cung cấp biểu thức ràng buộc dữ liệu trong layout XML và khả năng quan sát theo API của thư viện.
- **findViewById:** API Android cơ bản, hữu ích để hiểu cơ chế nhưng dễ gặp lỗi nếu ID hoặc kiểu View không đúng.

ViewBinding không đồng nghĩa với **ViewModel**, cũng không tự quản lý repository, business validation hoặc lifecycle collection. Dự án có thể chọn cách phù hợp mà không buộc kết hợp tất cả thư viện.

### 6.2. Ví dụ ViewBinding (khi dự án đã bật)

```kotlin
import android.os.Bundle
import androidx.appcompat.app.AppCompatActivity
import com.example.fieldreports.databinding.ActivityReportEditorBinding

class ReportEditorActivity : AppCompatActivity() {

    private lateinit var binding: ActivityReportEditorBinding

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        binding = ActivityReportEditorBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.saveButton.setOnClickListener {
            val title =
                binding.reportTitleInput.text.toString().trim()
            // Gọi ViewModel/use case để lưu, không blocking UI.
        }
    }
}
```

**Đây là một phiên bản lựa chọn khác của Activity**, không dùng đồng thời với class cùng tên ở ví dụ trước. Package của binding trong dự án thực tế phải khớp namespace thực, và ViewBinding phải được bật ở cấu hình build phù hợp.

## 7. LayoutParams thuộc ViewGroup cha

Mỗi ViewGroup dùng một họ **LayoutParams** để hiểu cách bố trí View con:

- **LinearLayout.LayoutParams** hỗ trợ layout_weight và gravity theo container đó.
- **FrameLayout.LayoutParams** hỗ trợ layout_gravity.
- **ConstraintLayout.LayoutParams** lưu constraint của View con.
- **RecyclerView.LayoutParams** gắn với hệ thống item/layout manager.

Khi XML được inflate dưới một parent, hệ thống đọc các thuộc tính **layout_...** theo loại LayoutParams phù hợp với cha.

### 7.1. Ví dụ tạo View bằng Kotlin

```kotlin
import android.content.Context
import android.widget.LinearLayout
import android.widget.TextView

fun makeStatusRow(context: Context): LinearLayout {
    val row = LinearLayout(context).apply {
        orientation = LinearLayout.HORIZONTAL
    }

    val message = TextView(context).apply {
        text = "Đang chờ đồng bộ"
    }

    row.addView(
        message,
        LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        )
    )
    return row
}
```

Vì **cha trực tiếp là LinearLayout**, code dùng LinearLayout.LayoutParams. Nếu thêm message vào FrameLayout bằng LayoutParams dành cho LinearLayout, dữ liệu trọng số hoặc gravity có thể không được xử lý như dự định, thậm chí phát sinh lỗi ép kiểu trong những đường code.

### 7.2. Inflate layout với parent và attachToRoot

Trong adapter RecyclerView, một kiểu khởi tạo ViewHolder phổ biến:

```kotlin
override fun onCreateViewHolder(
    parent: ViewGroup,
    viewType: Int
): ReportViewHolder {
    val view = LayoutInflater.from(parent.context)
        .inflate(R.layout.item_report, parent, false)

    return ReportViewHolder(view)
}
```

Đây là **đoạn trích** của một RecyclerView.Adapter, không phải class adapter hoàn chỉnh. Tham số **parent** cung cấp đúng context/layout params, còn **attachToRoot=false** để RecyclerView tự đưa item vào cây khi thích hợp. Không dùng attachToRoot=true tùy tiện trong ViewHolder vì có thể gây lỗi parent/attach.

### 7.3. Nên tách layout lặp lại

Khi nhiều màn hình dùng lại một cụm “nhãn + trạng thái đồng bộ”, có thể:

- Tách XML và dùng **include** khi phù hợp;
- Tạo **custom View** khi có hành vi tái sử dụng rõ;
- Dùng Fragment hoặc reusable UI component đúng phạm vi;
- Với migration sang Compose, dùng ComposeView/AndroidView ở boundary có chủ sở hữu vòng đời rõ.

**Đừng tách thành custom ViewGroup** khi chỉ cần một đoạn XML nhỏ và không có hành vi bố trí riêng.

## 8. ConstraintLayout: ràng buộc theo quan hệ

ConstraintLayout hữu ích khi màn hình có nhiều thành phần liên quan nhau mà không muốn lồng nhiều LinearLayout.

### 8.1. Những constraint cơ bản

| Thuộc tính | Ý nghĩa |
| --- | --- |
| **layout_constraintTop_toTopOf** | Cạnh trên của con gắn với cạnh trên của mục tiêu |
| **layout_constraintTop_toBottomOf** | Cạnh trên của con nằm dưới cạnh dưới mục tiêu |
| **layout_constraintStart_toStartOf** | Cạnh start của con gắn với start của mục tiêu |
| **layout_constraintEnd_toEndOf** | Cạnh end của con gắn với end mục tiêu |
| **layout_constraintBottom_toTopOf** | Cạnh dưới của con nằm trên cạnh trên mục tiêu |
| **layout_constraintHorizontal_bias** | Điều chỉnh vị trí theo tỷ lệ giữa các ràng buộc |
| **layout_constraintDimensionRatio** | Ràng buộc tỷ lệ chiều rộng/chiều cao khi phù hợp |
| **Guideline / Barrier** | Điểm mốc ảo hoặc rào theo các View liên quan |

**Quan trọng:** Một View wrap_content đôi khi có thể lớn hơn không gian mong muốn; khi nội dung dài, dùng **0dp match-constraint** với ràng buộc đúng, maxLines/ellipsize và thiết kế cho font scale thay vì ép text “vừa khít bằng mắt”.

### 8.2. Chain và guideline

Đối với các thành phần xếp ngang có quan hệ, **chains** giúp phân chia khoảng cách/tỷ lệ. **Guideline** hữu ích cho ranh giới thích ứng trong một phạm vi có cấu trúc. **Barrier** tính theo cạnh của những View tham chiếu và giúp nội dung thay đổi độ dài không gây đè lấn.

Ví dụ, một nhãn dài theo ngôn ngữ không nên khiến ô nhập đè lên icon kế bên. Barrier có thể giúp ô nhập bắt đầu sau nhãn dài nhất; nhưng với màn hình rất hẹp, chuyển thành bố cục dọc có thể hợp lý hơn.

### 8.3. Không dùng tọa độ tuyệt đối

Sai:

```text
Tiêu đề ở x=20 px, y=80 px
Nút Lưu ở y=720 px
```

Cách này bỏ qua mật độ, status bar, cỡ chữ, bàn phím, cửa sổ multi-window và thiết bị gập.

Đúng hơn:

```text
Tiêu đề neo vào start/end/top
Form neo giữa tiêu đề và footer
Footer neo bottom với WindowInsets phù hợp
```

Tọa độ tuyệt đối có thể hữu ích trong một Canvas custom, nhưng không phải chiến lược layout form responsive.

## 9. Bàn phím và WindowInsets: bài kiểm thử quan trọng

Trên Android hiện đại, nội dung có thể vẽ **edge-to-edge** bên dưới status bar/navigation bar. Khi bàn phím (IME) mở, vùng hiển thị khả dụng thay đổi. Nếu không xử lý **WindowInsets**, nút Lưu hoặc EditText có thể bị che.

### 9.1. Các loại inset cần hiểu

| Inset | Mô tả | Ví dụ rủi ro |
| --- | --- | --- |
| **statusBars** | Khu vực thanh trạng thái | Tiêu đề bị che ở đỉnh |
| **navigationBars** | Khu vực điều hướng hệ thống | Footer bị che ở đáy |
| **systemBars** | Nhóm system bars | Layout edge-to-edge không có padding an toàn |
| **ime** | Bàn phím ảo | Form hoặc footer bị bàn phím che |
| **displayCutout** | Vùng camera/notch/cắt màn hình | Nội dung quan trọng nằm dưới cutout |
| **systemGestures / mandatorySystemGestures** | Vùng gesture hệ thống | Tương tác kéo/chạm xung đột với gesture |

Không chỉ đặt một paddingBottom cố định 24dp rồi cho rằng mọi kiểu điều hướng, bàn phím và thiết bị đều an toàn.

### 9.2. Ví dụ áp dụng insets cho root

Đoạn Kotlin minh họa sử dụng AndroidX Core và chế độ edge-to-edge, với layout gốc chưa có padding top/bottom riêng:

```kotlin
import android.os.Bundle
import android.view.View
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.updatePadding

class ReportEditorActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_report_editor)

        WindowCompat.setDecorFitsSystemWindows(window, false)

        val root = findViewById<View>(R.id.reportRoot)

        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->
            val bars = insets.getInsets(
                WindowInsetsCompat.Type.systemBars()
            )
            val keyboard = insets.getInsets(
                WindowInsetsCompat.Type.ime()
            )

            view.updatePadding(
                top = bars.top,
                bottom = maxOf(bars.bottom, keyboard.bottom)
            )
            insets
        }
        ViewCompat.requestApplyInsets(root)
    }
}
```

**Giới hạn và cách kiểm tra:**

- Đây là **biến thể Activity riêng** để tập trung vào insets; không đặt trùng tên với các lớp ví dụ trước trong cùng dự án.
- Khi dùng edge-to-edge, xem lại chính sách targetSdk/Android runtime và WindowCompat của AndroidX đích.
- Root ở XML trên không đặt padding top/bottom; nếu có padding nền tảng, phải lưu giá trị ban đầu và cộng insets một cách có kiểm soát.
- **Đừng cộng inset vào padding cũ tại mỗi callback** vì callback có thể chạy nhiều lần, gây padding tăng dần.
- Có cấu trúc UI cần áp insets cho footer và vùng nội dung **riêng** thay vì toàn root. Đoạn minh họa chỉ là một phương án thử, không thay thế kiểm tra IME resize/animation.
- Khi cần hỗ trợ display cutout và gesture, đọc guide của Android về edge-to-edge, không tự suy từ một loại inset rằng đã an toàn mọi khu vực.
- Bàn phím phần cứng, IME nổi, gesture navigation và multi-window cần kiểm thử riêng.

### 9.3. Chiến lược khi IME hiện

Một form có thể:

1. Cho vùng **ScrollView** thu nhỏ khi bàn phím mở;
2. Giữ trường đang focus có thể cuộn vào vùng nhìn thấy;
3. Đảm bảo footer không bị che hoặc có một hành động tương đương còn truy cập được;
4. Không tắt khả năng tiếp cận chỉ để giải quyết bàn phím.

Phụ thuộc target Android, window flags và edge-to-edge, hành vi window resize cần được kiểm chứng trên thiết bị thật; đừng chỉ dựa vào chế độ giả lập của layout editor.

## 10. Tái sử dụng danh sách: RecyclerView

Không nên biểu diễn 500 biên bản bằng 500 TextView đặt sẵn trong một LinearLayout nằm trong ScrollView. Cách đó tạo nhiều View cùng lúc, tốn bộ nhớ và làm measure/layout khó tối ưu.

**RecyclerView** chỉ tạo và gắn những item cần thiết theo **LayoutManager**, đồng thời tái sử dụng các ViewHolder khi người dùng cuộn.

~~~text
RecyclerView
  ├── LayoutManager: LinearLayoutManager hoặc GridLayoutManager
  ├── Adapter: ánh xạ dữ liệu → ViewHolder
  ├── ViewHolder: giữ tham chiếu View item
  └── DiffUtil/ListAdapter: cập nhật hiệu quả theo tập thay đổi
~~~

### 10.1. Item XML

```xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical"
    android:padding="12dp">

    <TextView
        android:id="@+id/reportName"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:textSize="16sp" />

    <TextView
        android:id="@+id/reportStatus"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_marginTop="4dp" />
</LinearLayout>
```

### 10.2. Hai lỗi adapter thường gặp

- **ViewHolder cũ còn state:** item mới bị hiển thị checkbox/ảnh/trạng thái của item trước vì onBindViewHolder không bind đầy đủ.
- **Gọi notifyDataSetChanged cho mọi thay đổi nhỏ:** có thể gây cập nhật không tối ưu; dùng DiffUtil/ListAdapter nếu phù hợp với data model.

Ngoài ra, event click cần lấy ID báo cáo hiện tại một cách an toàn, không gửi thông tin từ position đã trở nên cũ sau khi danh sách cập nhật.

### 10.3. RecyclerView không phải database

RecyclerView chỉ hiển thị danh sách. Với báo cáo offline, repository/Room vẫn chịu trách nhiệm lưu, query và đồng bộ. Sau process death, adapter được tạo lại và tải dữ liệu từ repository, không dựa vào ViewHolder cũ còn tồn tại.

## 11. Layout đáp ứng nhiều kích thước cửa sổ

Một bản build phải hoạt động trên điện thoại, tablet, thiết bị gập và cửa sổ chia đôi nếu sản phẩm hỗ trợ.

### 11.1. Thiết kế theo window size, không chỉ tên thiết bị

Cùng một tablet có thể hiển thị app trong cửa sổ hẹp. Một foldable có thể đổi kích thước cửa sổ khi gập/mở. Do đó:

- Xem **kích thước cửa sổ hiện tại** làm dữ liệu bố cục;
- Với màn hình hẹp, có thể dùng form một cột và footer thích nghi;
- Với màn hình rộng, có thể hiển thị **danh sách + chi tiết** hoặc ảnh minh họa cạnh form;
- Khi resize, giữ state nghiệp vụ, focus và nội dung nhập.

Dùng các khái niệm **window size classes** hoặc đo kích thước khả dụng trong dự án, không mã hóa “tablet = luôn hai cột”.

### 11.2. Resource qualifiers có ích nhưng không đủ cho mọi resize

Android hỗ trợ các thư mục như:

```text
res/layout/activity_report_editor.xml
res/layout-land/activity_report_editor.xml
res/layout-sw600dp/activity_report_editor.xml
res/values/dimens.xml
res/values-sw600dp/dimens.xml
```

- **layout-land** có thể cung cấp XML khác khi orientation landscape.
- **layout-sw600dp** dùng smallest-width qualifier theo cấu hình thiết bị; hữu ích cho một số nhóm màn hình.
- **dimens.xml** có thể chứa padding/gap để thay theo cấu hình.

Tuy nhiên, **smallest-width của tài nguyên không luôn phản ánh kích cỡ cửa sổ đang sử dụng trong multi-window**. Với ứng dụng thích ứng linh hoạt, cần kiểm tra window metrics và hành vi khi resize chứ không chỉ dựa vào một thư mục layout-sw600dp.

### 11.3. Kiểm tra cỡ chữ lớn và text overflow

Với font scale lớn:

- TextView wrap_content có thể tăng chiều cao;
- Nút có thể cần hơn một dòng hoặc bố cục dọc;
- Label dài có thể đẩy icon/ô nhập;
- Một footer cố định chiều cao có thể cắt văn bản;
- Độ tương phản và vùng chạm có thể không còn đủ.

**Không đặt height cố định nhỏ hơn kích thước nội dung** cho các thành phần có chữ dài. Ưu tiên wrap_content/minHeight và ScrollView khi nội dung có thể tăng.

### 11.4. RTL và bản địa hóa

- Ưu tiên **start/end** thay left/right.
- Đưa chuỗi vào **strings.xml**, tạo bản dịch cho locale sản phẩm hỗ trợ.
- Kiểm tra layout direction RTL với một ngôn ngữ phù hợp.
- Không tự phản chiếu mọi hình (logo, đồ thị, ảnh có ngữ nghĩa trái/phải).
- Tránh nối chuỗi thủ công gây sai thứ tự hoặc không thể dịch; dùng string resources/plurals/format arguments thích hợp.

## 12. Accessibility là một phần thiết kế layout

View hiển thị đúng mắt thường vẫn có thể khó sử dụng với TalkBack, bàn phím ngoài hoặc người dùng cần cỡ chữ lớn.

### 12.1. Những yêu cầu thiết yếu

| Hạng mục | Cách thực hiện | Lỗi thường gặp |
| --- | --- | --- |
| **Nhãn trường nhập** | TextView/labelFor, hint phù hợp, thông báo lỗi | Người dùng chỉ nghe “Edit box” mà không biết trường nào |
| **Vùng chạm** | Theo hướng dẫn Android/Material; mục tiêu thường ít nhất khoảng **48dp × 48dp** cho mục tiêu tương tác | Icon nhìn thấy nhưng vùng chạm chỉ 18dp |
| **Thứ tự focus** | Cây View và điều hướng có thứ tự logic | TalkBack nhảy giữa footer và form bất hợp lý |
| **Text scaling** | Dùng sp, layout thích ứng và cuộn | Nút bị cắt khi phóng to chữ |
| **Nội dung phi văn bản** | contentDescription có ý nghĩa khi cần | Ảnh trang trí bị đọc thành thông tin vô nghĩa |
| **Trạng thái và lỗi** | Thông điệp rõ, không chỉ dùng màu | Nút Lưu chuyển từ xám sang xanh nhưng không có thông báo |
| **Điều hướng thay thế** | Bàn phím vật lý, switch access, gesture | Chức năng chỉ kích hoạt bằng swipe tùy biến |

Không thêm **contentDescription** trùng nội dung chữ cho mọi TextView, vì có thể khiến TalkBack đọc lặp. Với biểu tượng chỉ trang trí, cân nhắc loại khỏi cây accessibility theo hướng dẫn API tương ứng.

### 12.2. Nút icon và vùng chạm

Một icon ImageView kích thước 24dp không tự động có vùng nhấn 48dp. Có thể:

- Đặt icon trong container có vùng chạm đủ lớn;
- Dùng ImageButton với kích thước/tối thiểu phù hợp;
- Cân nhắc **TouchDelegate** nếu cần mở rộng vùng chạm mà không thay đổi bố cục, nhưng phải tính vùng lân cận.

Vùng chạm tốt phải có **khả năng nhận thao tác thực**; chỉ đặt contentDescription không làm nó dễ chạm hơn.

### 12.3. Trạng thái lưu phải có thông báo dễ tiếp cận

Nếu người dùng nhấn Lưu:

- Trạng thái chuyển sang **Đang lưu** có thể được phản ánh trong UI;
- Khi commit thành công, hiển thị **Đã lưu trên thiết bị, chờ đồng bộ**;
- Khi thất bại, hiển thị lỗi rõ và hành động thử lại;
- Nếu thông báo là thông tin thay đổi quan trọng, chọn cơ chế accessibility announcement/live region thích hợp, không spam mỗi khi đồng bộ thử lại.

Đừng dùng một Toast rất ngắn làm dấu hiệu duy nhất cho lỗi mất dữ liệu có thể khắc phục.

## 13. Trạng thái View, vòng đời Activity và dữ liệu ngoại tuyến

XML layout và View tree được tạo theo vòng đời Activity/Fragment. Khi Android tái tạo Activity hoặc process, các View object cũ có thể không còn.

### 13.1. Những loại state cần tách

| State | Ví dụ | Nơi phù hợp |
| --- | --- | --- |
| **UI state ngắn hạn** | Scroll position, tab, focus | View state/instance state hoặc ViewModel + SavedStateHandle theo hợp đồng |
| **Dữ liệu nhập chưa commit** | Tiêu đề đang gõ | Khôi phục UI state nhỏ; auto-save nếu yêu cầu bảo vệ toàn bộ |
| **Dữ liệu nghiệp vụ đã lưu** | Bản nháp và ảnh đã được quản lý | Database/tệp local bền vững |
| **Trạng thái đồng bộ** | PENDING, SYNCED, CONFLICT | Repository/local store và xác nhận server |
| **Phiên người dùng** | Tài khoản hiện hành, quyền xem biên bản | Session/secure store + backend |
| **Quyền camera/tệp** | Đã cấp hay bị thu hồi | Đọc lại từ OS tại thời điểm dùng |

**ViewBinding, ViewModel, view state và repository không thay thế nhau.** ViewBinding cung cấp tham chiếu View; ViewModel giúp quản lý state cấp màn hình; repository quản lý dữ liệu và hợp đồng nghiệp vụ.

### 13.2. Khi chuyển sang ứng dụng khác

Nếu người dùng đang nhập form rồi mở bộ chọn ảnh:

1. Lưu ID bản nháp và UI state cần thiết nếu việc khôi phục yêu cầu;
2. Dùng **Activity Result APIs** để nhận URI hoặc kết quả hủy;
3. Đừng giả định URI là file path có thể dùng mãi;
4. Nếu cần upload sau khi app đóng, lưu bản sao hợp lệ hoặc quyền URI theo contract;
5. Khi quay về, đọc lại session/permission khi cần và giữ nội dung form;
6. Nếu process đã bị OS kết thúc, đọc dữ liệu bền vững từ repository.

Không gọi API tạo biên bản mới trong **onResume** chỉ vì View được vẽ lại; callback lifecycle có thể chạy nhiều lần.

### 13.3. Lưu và đồng bộ là hai mốc riêng

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Android Views
    participant VM as ViewModel
    participant Repo as Repository
    participant DB as Local DB + Outbox
    participant API as Backend

    U->>UI: Nhấn Lưu
    UI->>VM: saveClicked(input)
    VM->>Repo: saveLocally(input)
    Repo->>DB: Transaction report + outbox
    DB-->>Repo: Commit thành công
    Repo-->>VM: SavedLocally(reportId)
    VM-->>UI: Hiển thị đã lưu local
    Note over API,DB: Khi mạng và OS cho phép
    Repo->>API: Gửi requestId ổn định
    API-->>Repo: Xác nhận
    Repo->>DB: Cập nhật SYNCED
    DB-->>VM: State mới
    VM-->>UI: Hiển thị đã đồng bộ
```

Một nút trong XML không nên thực hiện tất cả logic ghi trên main thread. Luồng dữ liệu nên rõ **ý định → xử lý → kết quả → cập nhật View**.

## 14. Hiệu năng layout và công cụ kiểm tra

### 14.1. Nguyên nhân khiến giao diện chậm

| Nguyên nhân | Triệu chứng | Hướng điều tra |
| --- | --- | --- |
| Cây View quá sâu | Nhiều lần measure/layout và overdraw | Xem View hierarchy, thử giảm lồng nhau |
| Dùng nhiều layout_weight phức tạp | Đo nhiều lượt hoặc kích thước bất ngờ | Chuyển ràng buộc phù hợp, đánh giá bằng profiler |
| Tạo toàn bộ hàng danh sách | Giật khi mở, tốn RAM | Dùng RecyclerView |
| Decode ảnh lớn trên main thread | Treo UI, dropped frames | Thu nhỏ/giải mã bất đồng bộ, image loading pipeline |
| Liên tục requestLayout/invalidate | Jank khi gõ/cuộn | Giảm cập nhật không cần thiết, phân tách state |
| Cập nhật nhiều View từng frame | UI bận xử lý biến động | Chỉ bind thay đổi cần thiết và throttling phù hợp |
| Layout bị che bởi inset | Nút không thể nhấn, tập trung sai | Kiểm tra WindowInsets, IME và constraint |
| Không tái sử dụng item view | GC thường xuyên và scroll kém | RecyclerView ViewHolder và DiffUtil |

**Không kết luận ConstraintLayout luôn nhanh hơn LinearLayout** hoặc một cây ít nút luôn nhanh hơn bất kỳ giải pháp nào. Tùy cấu trúc, số lượt đo, nội dung, thư viện và dữ liệu thực, cần đo bằng công cụ đúng điều kiện.

### 14.2. Layout Inspector

Android Studio **Layout Inspector** giúp:

- Kiểm tra cây View và các container đang tồn tại;
- Xác định View bị chồng lấn hoặc ngoài vùng nhìn thấy;
- Xem thuộc tính layout, padding, margin và bounds;
- Phát hiện nesting không cần thiết;
- Khi hỗ trợ, quan sát các lớp UI khác nhau trong cùng app.

Dùng nó cùng một ca tái hiện cụ thể, ví dụ **footer bị IME che trên Android 15**. Đừng chỉ xem preview tĩnh và cho rằng runtime sẽ giống hệt.

### 14.3. Profiler, Perfetto và benchmark

- **Android Studio Profiler:** đo hoạt động CPU, memory và các chỉ số phù hợp.
- **Perfetto / system tracing:** phân tích frame, scheduling và những đoạn main thread tốn thời gian.
- **Macrobenchmark** hoặc công cụ benchmark được Android khuyến nghị: đánh giá startup, scrolling, animation khi có thiết lập đo tương ứng.
- **Device/emulator matrix:** kiểm tra thiết bị cấu hình thấp và OS mục tiêu.

Một màn hình chạy mượt trên emulator mạnh không chứng minh nó hoạt động tốt trên điện thoại ít RAM, ảnh lớn và dữ liệu ngoại tuyến dài.

## 15. Kiểm thử nhiều thiết bị, chữ và trạng thái

Các ca dưới đây là **ứng viên dựa trên rủi ro** cho màn hình biên bản.

| ID | Điều kiện | Hành động | Kết quả mong đợi |
| --- | --- | --- | --- |
| **UI01** | Điện thoại hẹp | Mở form có nội dung dài | Có thể cuộn và bấm Lưu |
| **UI02** | Bàn phím ảo đang mở | Focus ô ghi chú cuối form | Ô nhập/nút thao tác không bị che |
| **UI03** | Điều hướng gesture | Mở form edge-to-edge | Footer nằm trên vùng navigation an toàn |
| **UI04** | Điều hướng 3 nút | Mở cùng màn hình | Không đè nút vào navigation bar |
| **UI05** | Cỡ chữ lớn | Mở form và nhãn dài | Không cắt nội dung quan trọng |
| **UI06** | Ngôn ngữ có chuỗi dài | Dịch label/nút | Layout tăng chiều cao hoặc thích nghi |
| **UI07** | RTL | Đổi layout direction | Start/end đúng, không đảo nghĩa icon |
| **UI08** | TalkBack | Duyệt qua nhãn, ô nhập, nút | Nhãn đọc được và thứ tự focus hợp lý |
| **UI09** | Tablet/multi-window | Thu/phóng cửa sổ | Không mất form, bố cục vẫn dùng được |
| **UI10** | Foldable | Gập/mở lúc nhập | State/focus không mất ngoài yêu cầu |
| **UI11** | Activity recreation | Xoay/đổi cấu hình | Nội dung đã lưu đọc từ repository |
| **UI12** | Process death | OS kill khi app ở nền rồi mở lại | Bản ghi đã commit tồn tại |
| **UI13** | Offline | Nhấn Lưu | Chỉ hiện SavedLocally khi commit thành công |
| **UI14** | Local storage lỗi | Nhấn Lưu | Không báo thành công, giữ nội dung nếu có thể |
| **UI15** | Ảnh lớn | Chọn đính kèm | UI không bị ANR/OOM do xử lý trên main |
| **UI16** | Danh sách nhiều item | Cuộn RecyclerView | Không hiển thị item cũ bị bind sai |
| **UI17** | Tài khoản A/B | Đổi account rồi mở report | Không thấy dữ liệu riêng của A dưới phiên B |
| **UI18** | Timeout sau khi backend ghi | Retry đồng bộ | Không tạo report trùng nếu có idempotency |

### 15.1. Thử trên ít nhất ba nhóm màn hình

Tùy dải hỗ trợ thực tế, có thể chọn:

1. **Điện thoại nhỏ/cấu hình thấp** để phát hiện thiếu chỗ và hiệu năng yếu.
2. **Điện thoại điển hình** trong nhóm người dùng chính.
3. **Tablet hoặc foldable/cửa sổ rộng** nếu tính năng được công bố hỗ trợ.

Kèm kiểm thử **IME, font scale, accessibility, ngôn ngữ và OS**. Không bắt buộc mua mọi model; chọn cấu hình đại diện có giải thích.

### 15.2. Kiểm thử tự động

- **Unit test:** validation, ánh xạ UI state, lựa chọn hành động.
- **Integration test:** repository, local transaction, migration, sync state.
- **Instrumented UI test (Espresso/UI Automator khi phù hợp):** nhập text, bấm Lưu, focus, dialog, quyền hệ thống và lifecycle.
- **Screenshot/layout test:** phát hiện regression về bố cục ở một số viewport/locale/font scale, nhưng không thay thế TalkBack hoặc test touch.
- **Thiết bị thật:** kiểm tra gesture, IME, OEM behavior và hiệu năng thực.

Đừng dùng sleep cố định để chờ network worker hay animation trong mọi test. Dựa vào điều kiện có thể quan sát hoặc đồng bộ test phù hợp.

## 16. Lỗi layout thường gặp và cách sửa

**1. Đặt nhiều con trực tiếp trong ScrollView.** ScrollView được thiết kế cho một con trực tiếp; bọc các trường trong LinearLayout hoặc container thích hợp.

**2. Dùng 0dp không đúng ViewGroup.** Trong ConstraintLayout có thể là MATCH_CONSTRAINT, trong LinearLayout cần weight và trục chính phù hợp.

**3. Dùng gravity khi cần constraint.** gravity căn nội dung, còn layout_constraint... đặt quan hệ vị trí trong ConstraintLayout.

**4. Dùng marginLeft/right khắp nơi.** Khó thích nghi RTL; ưu tiên start/end.

**5. Đặt chiều cao form cố định.** Bàn phím và cỡ chữ lớn có thể đẩy nội dung ra ngoài. Dùng ScrollView và constraint rõ.

**6. Để footer đè lên nội dung cuộn.** Ràng buộc vùng cuộn với footer hoặc chừa inset/padding hợp lý; đừng chỉ đặt overlay không có khoảng cuộn.

**7. Quên system bars/IME inset.** Nút Lưu bị che trên edge-to-edge; kiểm tra WindowInsets theo OS/target.

**8. Cộng insets nhiều lần vào padding.** Khi listener chạy lại, khoảng cách cứ tăng. Tính padding theo giá trị gốc đã lưu.

**9. Dùng nhiều LinearLayout lồng nhau không cần thiết.** Có thể tăng depth và khó bảo trì; chọn ConstraintLayout hoặc tách cấu trúc hợp lý.

**10. Nhét hàng trăm item vào LinearLayout.** Dùng RecyclerView và LayoutManager phù hợp.

**11. Không reset trạng thái ViewHolder.** Item mới thừa ảnh/checkbox của item cũ sau khi recycle; bind đầy đủ.

**12. Làm công việc I/O trên main thread.** View đo/vẽ và tương tác bị đứng; chuyển repository work sang cơ chế bất đồng bộ phù hợp.

**13. Khóa button dựa trên “đã enqueue”.** Đã lập lịch không chứng minh dữ liệu được lưu hoặc gửi; cập nhật từ state thực.

**14. Mất form khi Activity tái tạo.** Cần phân biệt View state nhỏ và dữ liệu nghiệp vụ bền vững.

**15. Coi TextView có chữ là đủ accessibility.** Phải kiểm tra label input, focus order, vùng chạm và trạng thái lỗi.

**16. Chỉ dùng Layout Editor preview.** Preview không kiểm chứng runtime insets, permissions, IME, device rotation hoặc process death.

**17. Thay XML bằng Compose nhưng không xét interop.** ComposeView/AndroidView cũng cần lifecycle, state và SDK views hỗ trợ.

## 17. Case study: layout biểu mẫu khi thiếu không gian

**Vấn đề:** Một ứng dụng bảo trì phát hiện nút Lưu bị bàn phím che khi người dùng nhập đoạn mô tả dài trên điện thoại nhỏ. Trên tablet, màn hình lại có quá nhiều khoảng trắng và khi xoay thiết bị bản nháp bị reset.

### 17.1. Phân tích theo lớp nguyên nhân

| Hiện tượng | Khả năng cần kiểm tra | Không nên kết luận vội |
| --- | --- | --- |
| Nút Lưu bị IME che | WindowInsets/IME, bố cục footer, soft input behavior | “Android cũ bị lỗi” |
| Chữ tràn khi font scale 200% | Fixed height, constraints, minHeight, scroll | “Giảm textSize xuống” |
| Tablet quá trống | Layout luôn một cột, không có vùng chi tiết | “Tăng margin lên 100dp” |
| Form reset khi xoay | Activity recreation và state không được giữ | “Chặn orientation là xong” |
| Danh sách bị giật | Hierarchy quá sâu hoặc item không recycle | “ConstraintLayout chậm” |

### 17.2. Hướng sửa theo trình tự

1. **Tái hiện:** ghi model, OS, targetSdk, font scale, window size, loại bàn phím và thao tác.
2. **Quan sát:** dùng Layout Inspector xem bounds của ScrollView/footer và WindowInsets.
3. **Tách vùng:** title ở top, ScrollView ở giữa, footer neo bottom; tránh hardcode tọa độ.
4. **Sửa IME:** tính padding/insets đúng ở root hoặc footer theo kiến trúc; test gesture/3-button.
5. **Nâng accessibility:** cho ô nhập cuộn đến vùng đang focus, nhãn rõ, vùng chạm đủ lớn.
6. **Thích ứng cửa sổ:** cân nhắc layout rộng với vùng preview/chi tiết riêng, không dựa vào một tên thiết bị.
7. **Khôi phục dữ liệu:** dùng ViewModel/SavedStateHandle cho state nhỏ, repository cho bản nháp đã lưu.
8. **Kiểm thử:** điện thoại nhỏ, tablet, multi-window, font scale lớn, bàn phím và process death.
9. **Đo:** kiểm tra scroll/jank sau thay đổi để tránh sửa layout nhưng tăng chi phí đo quá mức.

### 17.3. Tiêu chí nghiệm thu có thể kiểm chứng

- Người dùng có thể nhập và nhấn **Lưu** với bàn phím mở trên các viewport đã cam kết.
- Không có trường quan trọng bị che không thể cuộn đến.
- Cỡ chữ lớn không khiến nút biến mất hoặc mất nhãn.
- Nhấn Lưu khi offline đưa trạng thái **SAVED_LOCALLY** chỉ sau commit.
- Xoay/resize không làm mất bản nháp đã lưu.
- Khi callback chọn ảnh trở lại, UI giữ dữ liệu đang nhập và phần đính kèm hợp lệ.
- Không tăng crash/ANR hoặc độ trễ cuộn bất thường ở nhóm máy được hỗ trợ.

## 18. Bài tập thực hành

### 18.1. Đề bài

Nhóm phát triển ứng dụng **FieldReports** bằng Android Views/XML. Màn hình nhập biên bản cần:

- Tiêu đề, trường nội dung nhiều dòng, nút đính kèm ảnh;
- Hai hành động **Hủy/Lưu**;
- Thông báo trạng thái **Chưa lưu / Đã lưu trên thiết bị / Chờ đồng bộ**;
- Hoạt động trên điện thoại, tablet và cửa sổ chia đôi;
- Dùng được với font scale lớn, bàn phím mở và TalkBack;
- Giữ bản ghi đã lưu khi app bị OS kết thúc trong nền.

Một thành viên đề xuất một LinearLayout dọc duy nhất có height="match_parent", chứa 40 TextView biểu diễn ảnh, hai nút ở cuối và đặt paddingBottom cố định 20dp để tránh navigation bar.

### 18.2. Câu hỏi

1. Chỉ ra ít nhất **sáu rủi ro** của cách bố trí trên.
2. Vẽ View hierarchy thích hợp dùng **ConstraintLayout + ScrollView + LinearLayout footer**; giải thích vì sao ScrollView chỉ có một con.
3. Chọn giá trị **layout_width/layout_height** cho vùng form ở ConstraintLayout và hai nút trong footer.
4. Viết đoạn XML cho một trường nhập có nhãn và có khả năng mở rộng khi phóng to chữ.
5. Mô tả cách xử lý **system bars + IME insets** mà không cộng padding lặp.
6. Giải thích tại sao 40 ảnh hoặc danh sách dài có thể nên dùng **RecyclerView**.
7. Đề xuất nơi lưu **UI state** và **bản nháp đã commit**, kèm cách phản hồi khi local DB lỗi.
8. Lập ma trận ít nhất bảy ca kiểm thử: điện thoại nhỏ, tablet, IME, RTL/font scale, TalkBack, process death, offline, ảnh lớn.
9. So sánh quyết định dùng Views/XML với Compose và chỉ rõ khi nào cần **AndroidView/ComposeView** để kết hợp dần.

### 18.3. Gợi ý tự đối chiếu

<details>
<summary>Mở gợi ý sau khi tự giải</summary>

**Rủi ro:** linear layout không cuộn khiến nút ở cuối mất khả năng truy cập; dùng 40 TextView/ImageView tốn view và memory; paddingBottom cố định không khớp IME/system bars; font scale khiến nội dung vượt kích thước; vùng chạm không đủ; không giữ state khi recreation; code UI tự báo lưu ngay trước commit; không có phân tách repository.

**Cây layout:** ConstraintLayout root; TextView title neo top; ScrollView height=0dp neo giữa title và footer; một LinearLayout dọc chứa trường nhập/ảnh hữu hạn; LinearLayout footer neo bottom chứa hai Button width=0dp, weight=1.

**Inset:** dùng WindowInsetsCompat và listener, tính từ padding gốc; khi IME mở, điều chỉnh vùng hiển thị/chiều cao/padding theo layout. Test cả gesture và 3-button navigation.

**Danh sách:** RecyclerView tái sử dụng item, có LayoutManager/Adapter/ViewHolder; tách dữ liệu thật trong repository, không lưu trong item view.

**State:** SavedStateHandle/rememberSaveable tương đương View state cho thông tin nhỏ; Room/tệp cho dữ liệu cần bền vững. Chỉ hiện SavedLocally khi ghi hoàn tất.

**Kiểm thử:** chạy ở nhiều kích thước cửa sổ, IME, font scale, RTL, TalkBack, OS/camera/permission và process death. Đo jank thay vì suy luận từ screenshot.

</details>

## 19. Checklist triển khai Android Views

- [ ] Phân biệt **View** và **ViewGroup**; biết cây layout của màn hình.
- [ ] Hiểu measure/layout/draw, MATCH_PARENT/WRAP_CONTENT và LayoutParams do cha quyết định.
- [ ] Dùng **dp** cho kích thước/khoảng cách, **sp** cho chữ theo thiết kế.
- [ ] Phân biệt padding, margin, gravity, layout_gravity và constraint.
- [ ] Dùng 0dp đúng ngữ nghĩa trong ConstraintLayout hoặc LinearLayout weight.
- [ ] Chọn container đúng: LinearLayout, FrameLayout, ConstraintLayout, ScrollView, RecyclerView.
- [ ] ScrollView có **một con trực tiếp**, form đủ khả năng cuộn.
- [ ] Layout XML có resources cho chuỗi và định danh View nhất quán.
- [ ] Kết nối Activity bằng findViewById/ViewBinding và tách sự kiện UI khỏi repository.
- [ ] Sử dụng WindowInsets cho status/navigation bars và IME, không hardcode padding.
- [ ] Có phương án bố cục theo **window size**, font scale, RTL và multi-window.
- [ ] Kiểm tra TalkBack, nhãn, focus order, vùng chạm và trạng thái lỗi.
- [ ] Dùng RecyclerView khi cần danh sách lớn và bind đầy đủ state của item.
- [ ] Không làm I/O nặng trên main thread hoặc gọi requestLayout không cần thiết.
- [ ] ViewModel/state phù hợp khi Activity tái tạo; dữ liệu nghiệp vụ có storage bền vững.
- [ ] Không báo “Đã lưu” trước local commit hoặc “Đã đồng bộ” trước server xác nhận.
- [ ] Có UI/integration tests cho IME, font scale, RTL, permission và offline.
- [ ] Dùng Layout Inspector/Profiler/Perfetto để phân tích vấn đề cụ thể trên thiết bị.
- [ ] Khi chuyển sang Compose, giữ ranh giới interop và kiểm thử View SDK còn tồn tại.

## Tài liệu tham khảo chính thức

1. [Android Developers — Create a view-based layout](https://developer.android.com/develop/ui/views/layout/declaring-layout).
2. [Android Developers — ViewGroup](https://developer.android.com/reference/android/view/ViewGroup).
3. [Android Developers — View](https://developer.android.com/reference/android/view/View).
4. [Android Developers — LinearLayout](https://developer.android.com/reference/android/widget/LinearLayout).
5. [Android Developers — FrameLayout](https://developer.android.com/reference/android/widget/FrameLayout).
6. [Android Developers — ScrollView](https://developer.android.com/reference/android/widget/ScrollView).
7. [Android Developers — ConstraintLayout](https://developer.android.com/develop/ui/views/layout/constraint-layout).
8. [Android Developers — RecyclerView](https://developer.android.com/develop/ui/views/layout/recyclerview).
9. [Android Developers — View Binding](https://developer.android.com/topic/libraries/view-binding).
10. [Android Developers — Window insets with Views](https://developer.android.com/develop/ui/views/layout/edge-to-edge).
11. [Android Developers — Keyboard visibility and IME](https://developer.android.com/develop/ui/views/layout/sw-keyboard).
12. [Android Developers — Support different screen sizes](https://developer.android.com/develop/ui/views/layout/support-different-screen-sizes).
13. [Android Developers — Accessibility in Views](https://developer.android.com/guide/topics/ui/accessibility/apps).
14. [Android Developers — Touch target size](https://support.google.com/accessibility/android/answer/7101858).
15. [Android Developers — Layout Inspector](https://developer.android.com/studio/debug/layout-inspector).
16. [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
17. [Android Developers — Interoperability between Views and Compose](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/views-in-compose).
18. [Android Developers — Use Compose in Views](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views).

**Ghi nhớ:** Thiết kế layout bằng **Android Views và ViewGroup** không chỉ là đặt các View vào XML. Kết quả tốt cần **cây UI hợp lý, ràng buộc kích thước rõ, vùng cuộn đúng, inset và accessibility đầy đủ**, đồng thời giữ **trạng thái nghiệp vụ ngoài View** để giao diện có thể tái tạo và hiển thị đúng trên mọi thiết bị được hỗ trợ.
