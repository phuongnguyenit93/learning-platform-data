# Resource qualifier cho kích thước, ngôn ngữ và cấu hình thiết bị

Một ứng dụng Android không chỉ chạy trên một kích thước màn hình hay một ngôn ngữ. Người dùng có thể chuyển từ điện thoại sang máy tính bảng, xoay màn hình, mở nhiều cửa sổ, đổi tiếng Việt sang tiếng Anh, bật chế độ tối hoặc sử dụng thiết bị có mật độ pixel khác nhau. Nếu lập trình viên gắn cứng kích thước, chuỗi và hình ảnh vào từng màn hình, ứng dụng dễ bị cắt chữ, dàn trang sai, tải ảnh không phù hợp hoặc hiển thị ngôn ngữ lẫn lộn.

**Resource qualifier** là cách Android cung cấp các biến thể tài nguyên theo cấu hình thiết bị. Lập trình viên giữ cùng tên resource, đặt các phiên bản trong thư mục có hậu tố phù hợp; hệ thống Android sẽ chọn biến thể tương thích nhất theo cấu hình hiện tại. Đây là kiến thức nền tảng trong chương **Nền tảng Android** của module **MOBILE_APPLICATION_DEVELOPMENT**, phục vụ thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, bao gồm SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng.

Bài tập trung vào Android Resources trong dự án native. Khi dùng Jetpack Compose, hệ thống resource vẫn hữu ích cho chuỗi, màu, hình ảnh và kích thước; riêng bố cục Compose thường cần quyết định thích ứng dựa trên không gian cửa sổ đang có. Với iOS, cơ chế bản địa hóa và tài nguyên riêng khác về cấu trúc, vì vậy không sao chép nguyên quy tắc tên thư mục Android sang dự án iOS.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cách đặt tên thư mục **res/type-qualifier** và quy tắc Android chọn tài nguyên phù hợp.
2. Phân biệt **smallest-width (sw)**, **available width (w)**, **available height (h)**, hướng màn hình, mật độ pixel và kích thước chữ.
3. Tổ chức bản địa hóa bằng **values**, **values-vi**, **values-vi-rVN** và các biến thể ngôn ngữ theo BCP 47.
4. Sử dụng biến thể **night**, **land**, **ldrtl**, **vN** và **dpi** có mục đích; có tài nguyên mặc định để fallback.
5. Áp dụng resource trong XML View và Jetpack Compose; nhận biết trường hợp nên thay đổi bố cục theo kích thước cửa sổ trong runtime.
6. Thiết kế ma trận kiểm thử cho ngôn ngữ, kích thước, xoay màn hình, chế độ tối, trợ năng và thay đổi cấu hình khi ứng dụng đang chạy.
7. Chẩn đoán lỗi thường gặp như resource bị thiếu, qualifier sai thứ tự, dùng sai đơn vị và bản dịch không đồng bộ.

## 2. Android resource là gì?

Resource là dữ liệu được Android quản lý tách khỏi mã Kotlin/Java, thường nằm dưới thư mục **app/src/main/res/**. Resource có thể là chuỗi, màu, số đo, bố cục XML, hình ảnh, biểu tượng, animation hoặc tệp XML cấu hình. Hệ thống build tạo ra các định danh để mã có thể truy cập nhất quán.

Một cấu trúc đơn giản:

~~~text
app/
  src/
    main/
      java/ hoặc kotlin/
      res/
        values/
          strings.xml
          colors.xml
          dimens.xml
        layout/
          activity_main.xml
        drawable/
          status_background.xml
        mipmap-hdpi/
          ic_launcher.png
        mipmap-xhdpi/
          ic_launcher.png
~~~

Ví dụ:

~~~xml
<!-- res/values/strings.xml -->
<resources>
    <string name="inspection_title">Inspection list</string>
    <string name="save_action">Save</string>
</resources>
~~~

~~~xml
<!-- Một phần giao diện XML -->
<TextView
    android:layout_width="wrap_content"
    android:layout_height="wrap_content"
    android:text="@string/inspection_title" />
~~~

Trong Kotlin:

~~~kotlin
val title = context.getString(R.string.inspection_title)
~~~

Điểm quan trọng: mã sử dụng **R.string.inspection_title**, không cần biết ngôn ngữ nào đang được chọn. Tài nguyên phù hợp được xác định bởi cấu hình Android và các biến thể mà ứng dụng đóng gói.

### 2.1. Phân biệt các nhóm thư mục

| Nhóm | Tài nguyên điển hình | Ghi chú |
|---|---|---|
| **values/** | strings.xml, colors.xml, dimens.xml, styles.xml, arrays.xml | Nhiều giá trị đặt trong XML với tên riêng |
| **layout/** | activity_main.xml, fragment_detail.xml | Mô tả bố cục View/XML |
| **drawable/** | vector drawable, shape XML, bitmap | Hình ảnh và hình nền dùng trong nội dung |
| **mipmap/** | Biểu tượng launcher ở các mật độ | Được dùng phổ biến cho launcher icon |
| **color/** | Color state list XML | Màu thay đổi theo trạng thái nếu cần |
| **font/** | Font resource | Có thể định nghĩa font dùng trong app |
| **xml/** | Một số tệp cấu hình Android dạng XML | Ví dụ cấu hình chia sẻ tệp hay backup, tùy API |
| **raw/** | Dữ liệu giữ nguyên dạng tệp | Không nên xem như thay thế hệ thống bản địa hóa của strings |

Các thư mục có thể có biến thể với qualifier, ví dụ **values-night/** hoặc **layout-sw600dp/**. Không phải loại resource nào cũng cần qualifier; chỉ tạo biến thể khi thực sự có khác biệt phục vụ người dùng.

## 3. Cú pháp và thứ tự resource qualifier

Cú pháp tổng quát:

~~~text
res/<loại-resource>-<qualifier-1>-<qualifier-2>-.../
~~~

Ví dụ hợp lệ thường gặp:

~~~text
res/values/
res/values-vi/
res/values-vi-rVN/
res/values-b+zh+Hant+TW/
res/values-night/
res/values-sw600dp/
res/layout/
res/layout-land/
res/layout-sw600dp/
res/layout-sw600dp-land/
res/layout-w600dp/
res/drawable-hdpi/
res/drawable-xhdpi/
res/drawable-night/
res/drawable-nodpi/
res/mipmap-anydpi-v26/
~~~

Ở đây:

- **values, layout, drawable, mipmap** là *loại resource*; đặt trước dấu gạch nối.
- Phần theo sau là những **qualifier Android hỗ trợ**, có ý nghĩa và cú pháp được định nghĩa trước.
- Qualifier kết hợp trong **thứ tự quy định**, không thể sắp xếp tùy ý theo sở thích.
- Tên resource bên trong các thư mục biến thể phải tương ứng để Android có thể chọn một trong các phiên bản.

Ví dụ:

| Đường dẫn | Khi nào có thể được chọn? |
|---|---|
| **values/strings.xml** | Bản mặc định khi không có bản khớp hơn |
| **values-vi/strings.xml** | Ngữ cảnh locale khớp tiếng Việt |
| **values-vi-rVN/strings.xml** | Ngữ cảnh tiếng Việt tại Việt Nam khớp cụ thể hơn, tùy cấu hình locale |
| **layout-sw600dp/activity_main.xml** | Cấu hình có smallest available width ít nhất 600 dp |
| **layout-w600dp/activity_main.xml** | Chiều rộng hiện có ít nhất 600 dp |
| **layout-land/activity_main.xml** | Cấu hình hướng ngang |
| **values-night/colors.xml** | Cấu hình UI night mode |
| **drawable-xxhdpi/icon.png** | Biến thể bitmap tối ưu cho density tương ứng |

### 3.1. Thứ tự qualifier quan trọng

Thứ tự Android công bố theo các nhóm từ mức ưu tiên cao xuống thấp, thường gồm: mã mạng MCC/MNC; ngôn ngữ và vùng; hướng bố cục (LTR/RTL); smallest width; chiều rộng/chiều cao có sẵn; kích thước/tỷ lệ màn hình cũ; loại màn hình đặc biệt; orientation; UI mode/night; density; cảm ứng/bàn phím/điều hướng; và mức API **vN**.

Ví dụ, dùng:

~~~text
res/layout-sw600dp-land/
res/values-vi-night/
res/drawable-night-v21/
~~~

Thư mục như **values-night-vi/** là sai thứ tự vì language qualifier phải đứng trước night. Cách đọc dễ nhất là dựa vào bảng qualifier chính thức của Android khi kết hợp nhiều điều kiện, sau đó để Android Studio/Android Lint kiểm tra.

**Không tự chế qualifier** kiểu values-tablet/, values-big-font/ hoặc layout-fast-device/. Android chỉ công nhận những qualifier định nghĩa sẵn; điều kiện nghiệp vụ không được đưa tùy tiện vào tên thư mục. Cỡ chữ người dùng là một cấu hình cần bố cục thích ứng và kiểm thử trợ năng; không có qualifier tên **largefont** cho phép giải quyết mọi vấn đề đó.

## 4. Android chọn tài nguyên nào khi có nhiều phiên bản?

Giả sử cùng có resource **activity_main** trong ba thư mục:

~~~text
res/layout/activity_main.xml
res/layout-land/activity_main.xml
res/layout-sw600dp/activity_main.xml
~~~

Hệ thống xây dựng danh sách các resource cùng loại/tên, loại biến thể không phù hợp với cấu hình hiện hành, rồi chọn một biến thể tương thích tốt nhất dựa trên quy tắc matching và **thứ tự ưu tiên qualifier**. Do đó không thể suy luận bằng công thức “thư mục có nhiều hậu tố nhất luôn thắng”.

Mô hình tư duy:

~~~mermaid
flowchart TD
    A["Cần resource R.layout.activity_main"] --> B["Tìm các biến thể cùng tên"]
    B --> C["Loại biến thể không khớp cấu hình"]
    C --> D["So sánh các biến thể còn lại theo quy tắc Android"]
    D --> E{"Có biến thể phù hợp?"}
    E -- "Có" --> F["Nạp biến thể được chọn"]
    E -- "Không" --> G["Tài nguyên không tìm thấy / lỗi trong điều kiện đó"]
~~~

### 4.1. Resource mặc định là đường an toàn cơ bản

Một nguyên tắc quan trọng: **mỗi resource thiết yếu phải có phiên bản mặc định không có qualifier**. Ví dụ:

~~~text
res/layout/activity_main.xml           # Mặc định: mọi cấu hình có thể dùng
res/layout-sw600dp/activity_main.xml   # Thay thế cho màn hình rộng
~~~

Nếu chỉ có **layout-sw600dp/activity_main.xml** mà không có layout mặc định, ứng dụng có thể gặp **Resources.NotFoundException** hoặc lỗi inflate trên thiết bị nhỏ không có biến thể phù hợp. Build thành công không bảo đảm mọi cấu hình runtime có resource cần thiết.

Với **values/**, mỗi tên chuỗi được mã tham chiếu phải có một bản mặc định, trừ những tình huống hệ thống tài nguyên được thiết kế kỹ với định danh/phạm vi thay thế rõ ràng. Ví dụ nếu chỉ định nghĩa **save_action** trong **values-vi/strings.xml**, khi thiết bị chọn tiếng Anh sẽ thiếu giá trị dự phòng. Bản dịch có thể chưa đầy đủ, nhưng bản gốc mặc định phải luôn tồn tại.

### 4.2. Tránh hiểu “ưu tiên” theo cách quá đơn giản

Giả sử có **layout-sw600dp/activity_main.xml** và **layout-land/activity_main.xml**. Trên một thiết bị vừa có smallest width đạt 600 dp vừa ở landscape, quy tắc lựa chọn xem xét **thứ tự ưu tiên qualifier**; smallest-width đứng trước orientation. Nếu muốn bố cục dành riêng cho cả hai điều kiện, có thể thêm:

~~~text
res/layout-sw600dp-land/activity_main.xml
~~~

Nhưng chỉ nên tạo kết hợp khi UI thực sự khác biệt; nếu tạo mọi tổ hợp chiều rộng × ngôn ngữ × orientation × night sẽ làm số tệp tăng nhanh và khó bảo trì.

### 4.3. Bản địa hóa không chỉ là “khớp chuỗi chính xác”

Android hỗ trợ cơ chế so khớp locale theo ngôn ngữ, script và vùng; qua các phiên bản hệ điều hành, cơ chế fallback ngôn ngữ còn được cải tiến. Không nên tự viết thuật toán như “khớp y nguyên -vi-rVN, nếu không thì bỏ qua toàn bộ bản dịch” để dự đoán Android sẽ chọn gì. Hãy thiết kế bản mặc định đầy đủ, tổ chức các bản dịch theo locale thật và **kiểm thử trên phiên bản Android mục tiêu**.

## 5. Kích thước màn hình: sw<N>dp, w<N>dp và h<N>dp

Trong quy ước Android, **dp (density-independent pixel)** là đơn vị logic cho bố cục, khác với pixel vật lý (px). Phân biệt kích thước logic giúp ứng dụng hoạt động trên màn hình có mật độ pixel khác nhau.

Các qualifier kích thước quan trọng:

| Qualifier | Ý nghĩa | Điểm cần nhớ |
|---|---|---|
| **sw600dp** | Smallest available width đạt ít nhất 600 dp | Gắn với mức chiều rộng nhỏ nhất theo cấu hình; thường được dùng làm ngưỡng cho tablet/large-screen |
| **w600dp** | Available width hiện tại đạt ít nhất 600 dp | Có thể thay đổi khi xoay màn hình hoặc khi kích thước cửa sổ đổi |
| **h480dp** | Available height hiện tại đạt ít nhất 480 dp | Có thể đổi theo orientation và diện tích hiện có |
| **land** | Hướng màn hình landscape | Không đồng nghĩa luôn có nhiều chiều rộng cho nội dung |
| **port** | Hướng màn hình portrait | Không đủ để suy ra thiết bị là điện thoại hay tablet |

### 5.1. Smallest width khác với width hiện tại

Ví dụ giả định cho một điện thoại có vùng ứng dụng rộng **360 dp khi dọc**, **780 dp khi ngang**:

- Giá trị **smallest width** của cấu hình này có thể ở quanh **360 dp**; xoay ngang không làm nó trở thành máy có smallest width 780 dp.
- Khi xoay ngang, **available width** có thể tăng đến gần 780 dp, cho phép một variant **w600dp** được xem xét.
- **sw600dp** không phù hợp nếu smallest width vẫn dưới 600 dp.
- Các số là minh họa; diện tích thực còn chịu ảnh hưởng của thanh hệ thống, multi-window, thiết bị gập và cách OS tính vùng ứng dụng.

Với tablet có smallest width khoảng **800 dp**, thư mục **layout-sw600dp** là ứng viên phù hợp cho cả chiều dọc lẫn ngang trong cấu hình đó.

Khi app chạy ở multi-window hoặc trên thiết bị gập, kích thước cửa sổ có thể thay đổi trong lúc đang chạy. Đừng suy từ tên thiết bị (“tablet”, “foldable”) rằng content width luôn đạt một giá trị cụ thể; quyết định UI nên dựa trên **diện tích hiện tại có thể sử dụng**.

### 5.2. Dùng qualifier theo nội dung, không chỉ theo loại thiết bị

Một màn hình danh sách phiếu kiểm kê:

- Trên vùng hẹp: một cột danh sách, nhấn phiếu để sang màn hình chi tiết.
- Trên vùng rộng: chia hai vùng danh sách/chi tiết nếu dữ liệu và trải nghiệm thực sự hưởng lợi.
- Trên màn hình xoay ngang nhưng chiều cao thấp: nội dung vẫn phải cuộn hợp lý, không ép tất cả thành một hàng nhỏ.
- Khi bật bàn phím: tiêu đề và nút quan trọng không bị che khiến không thể thao tác.

Nếu cần thay toàn bộ bố cục View/XML, có thể dùng **layout-sw600dp**. Nếu chỉ cần thay padding, kích thước hoặc khoảng cách, dùng **values-sw600dp/dimens.xml** để tránh sao chép cả layout.

### 5.3. Ví dụ đặt giá trị kích thước theo tài nguyên

~~~xml
<!-- res/values/dimens.xml -->
<resources>
    <dimen name="screen_padding">16dp</dimen>
    <dimen name="pane_spacing">12dp</dimen>
</resources>
~~~

~~~xml
<!-- res/values-sw600dp/dimens.xml -->
<resources>
    <dimen name="screen_padding">24dp</dimen>
    <dimen name="pane_spacing">20dp</dimen>
</resources>
~~~

Trong cùng một bố cục XML:

~~~xml
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="@dimen/screen_padding">

    <TextView
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="@string/inspection_title" />

</LinearLayout>
~~~

Android tự chọn giá trị **screen_padding** phù hợp. Tên resource vẫn giữ nguyên. Đối với chữ, dùng **sp** hoặc API thiết kế chữ tương ứng, đồng thời hỗ trợ tăng cỡ chữ hệ thống; **đừng dùng dp cho văn bản chỉ để cố định kích thước tuyệt đối**.

### 5.4. Khi nào nên tạo layout riêng?

Nếu thay đổi chỉ là padding và cỡ chữ, **dimen qualifier** có thể đủ. Nếu phân cấp view khác hẳn (một cột so với danh sách/chi tiết song song), có thể dùng hai file layout:

~~~text
res/layout/screen_inspection.xml
res/layout-sw600dp/screen_inspection.xml
~~~

Ví dụ minh họa phiên bản mặc định:

~~~xml
<!-- res/layout/screen_inspection.xml -->
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical">

    <FrameLayout
        android:id="@+id/list_container"
        android:layout_width="match_parent"
        android:layout_height="match_parent" />
</LinearLayout>
~~~

Phiên bản rộng:

~~~xml
<!-- res/layout-sw600dp/screen_inspection.xml -->
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="horizontal">

    <FrameLayout
        android:id="@+id/list_container"
        android:layout_width="0dp"
        android:layout_height="match_parent"
        android:layout_weight="1" />

    <FrameLayout
        android:id="@+id/detail_container"
        android:layout_width="0dp"
        android:layout_height="match_parent"
        android:layout_weight="2" />
</LinearLayout>
~~~

Các XML trên chỉ minh họa cấu trúc; phần code phải xử lý trường hợp **detail_container** không tồn tại trong bố cục một cột, hoặc dùng kiến trúc điều hướng/view thích hợp cho từng layout. Nếu mã luôn cố truy cập detail_container mà không kiểm tra, ứng dụng sẽ gặp lỗi trên màn hình hẹp.

## 6. Ngôn ngữ và vùng: locale qualifier

Một ứng dụng phát hành tại Việt Nam có thể hỗ trợ tiếng Việt, tiếng Anh và một số thị trường khác. Thay vì tạo hai màn hình code riêng, đặt chuỗi theo locale:

~~~text
res/values/strings.xml                 # Mặc định, ví dụ tiếng Anh
res/values-vi/strings.xml              # Bản dịch tiếng Việt
res/values-vi-rVN/strings.xml          # Nếu thật sự cần nội dung riêng cho vi-VN
res/values-b+zh+Hant+TW/strings.xml    # Ví dụ Chinese Traditional tại Taiwan
~~~

Dấu **-rVN** là cú pháp region trong qualifier truyền thống; cú pháp **b+** dùng biểu diễn locale theo BCP 47 để diễn đạt ngôn ngữ, script, vùng khi cần. Việc hỗ trợ/fallback chi tiết tùy hệ điều hành và cấu hình locale; nên kiểm tra trên các API Level dự kiến hỗ trợ.

### 6.1. Ví dụ chuỗi mặc định và tiếng Việt

~~~xml
<!-- res/values/strings.xml -->
<resources>
    <string name="inspection_title">Inspection list</string>
    <string name="save_action">Save locally</string>
    <string name="pending_sync">Waiting to sync</string>
    <string name="greeting_user">Hello, %1$s</string>
</resources>
~~~

~~~xml
<!-- res/values-vi/strings.xml -->
<resources>
    <string name="inspection_title">Danh sách phiếu kiểm kê</string>
    <string name="save_action">Lưu trên thiết bị</string>
    <string name="pending_sync">Chờ đồng bộ</string>
    <string name="greeting_user">Xin chào, %1$s</string>
</resources>
~~~

Trong Kotlin:

~~~kotlin
val greeting = context.getString(
    R.string.greeting_user,
    displayName,
)
~~~

Đánh số tham số **%1$s** giúp bản dịch thay đổi trật tự tham số mà vẫn đúng. Tránh nối các mảnh câu như “Hello” + tên + “!” vì quy tắc ngữ pháp thay đổi theo ngôn ngữ.

Khi có số đếm, dùng plural resources thay vì tự quyết định chỉ theo công thức tiếng Anh:

~~~xml
<!-- Ví dụ res/values/strings.xml -->
<resources>
    <plurals name="pending_items">
        <item quantity="one">%d pending item</item>
        <item quantity="other">%d pending items</item>
    </plurals>
</resources>
~~~

~~~xml
<!-- Ví dụ res/values-vi/strings.xml -->
<resources>
    <plurals name="pending_items">
        <item quantity="other">%d phiếu đang chờ</item>
    </plurals>
</resources>
~~~

Trong Kotlin:

~~~kotlin
val text = resources.getQuantityString(
    R.plurals.pending_items,
    pendingCount,
    pendingCount,
)
~~~

Nhóm plural phụ thuộc quy tắc ngôn ngữ; không phải locale nào cũng dùng cùng các lượng **zero/one/two/few/many/other**, và không cần khai báo tất cả nếu ngôn ngữ không sử dụng. Nên kiểm tra với nhiều số lượng trên các ngôn ngữ thực sự hỗ trợ.

### 6.2. Không dùng quốc gia để thay thế ngôn ngữ

**vi** là mã ngôn ngữ tiếng Việt; **VN** là mã vùng Việt Nam. Người dùng tại Việt Nam có thể chọn giao diện tiếng Anh; một người ở nước ngoài có thể chọn tiếng Việt. Không dùng SIM, IP, GPS hoặc mã vùng để tự suy ra ngôn ngữ giao diện nếu người dùng/hệ điều hành đã có lựa chọn locale.

Bản **values-vi/** thường đủ cho nội dung tiếng Việt chung; **values-vi-rVN/** chỉ cần khi có khác biệt thực về cách dùng từ, pháp lý, định dạng hoặc thông tin dành riêng theo vùng. Tạo nhiều bản dịch giống hệt nhau làm tăng công bảo trì và nguy cơ nội dung lệch.

### 6.3. Ngôn ngữ ứng dụng và cập nhật cấu hình

Trên các phiên bản Android phù hợp, người dùng có thể chọn ngôn ngữ riêng cho từng ứng dụng. Android 13 (API 33) đưa khả năng hỗ trợ ngôn ngữ theo từng ứng dụng vào nền tảng; các thư viện tương thích có thể cung cấp giải pháp cho những bản Android cũ tùy cấu hình dự án.

Về trải nghiệm:

- Khi ngôn ngữ đổi, nhãn, nút và nội dung được bản địa hóa phải cập nhật nhất quán.
- Không lưu bản sao chuỗi đã dịch trong biến toàn cục tồn tại mãi dù locale thay đổi.
- Những màn hình đang mở có thể bị recreate hoặc phải cập nhật theo cơ chế UI/framework; dữ liệu biểu mẫu chưa lưu phải có chiến lược bảo toàn.
- Định dạng ngày/giờ, số, tiền tệ cần theo locale và nhu cầu nghiệp vụ; không thể chỉ dịch chuỗi rồi mặc định định dạng dữ liệu đúng.
- Tài nguyên mạng hoặc nội dung do server trả về cần cơ chế bản địa hóa riêng nếu nằm ngoài hệ thống Android resources.

Nếu dùng API ngôn ngữ riêng của ứng dụng, cần cấu hình danh sách ngôn ngữ hỗ trợ và xem xét tương thích AndroidX/AppCompat khi áp dụng; không giả định chỉ tạo thư mục values-vi là đủ cho tất cả trải nghiệm cài đặt ngôn ngữ trên mọi đời Android.

### 6.4. Layout direction và ngôn ngữ RTL

Các ngôn ngữ viết từ phải sang trái như Arabic/Hebrew có thể cần đảo hướng bố cục. Android hỗ trợ qualifier **ldrtl** / **ldltr** và hệ thống layout direction.

Thực hành đúng:

- Ưu tiên **start/end** thay vì **left/right** cho margin, padding và alignment khi ý nghĩa là đầu/cuối dòng.
- Dùng hình ảnh và biểu tượng phù hợp ngữ cảnh (một số biểu tượng điều hướng cần mirroring; logo hoặc số không phải lúc nào cũng đảo).
- Đặt nội dung hỗn hợp chữ Latin, số điện thoại, mã phiếu trong bối cảnh bidirectional thích hợp.
- Test TalkBack, focus và thao tác swipe khi chuyển sang RTL.
- Không suy đoán rằng mọi người dùng tại một vùng luôn sử dụng cùng layout direction.

Ví dụ XML:

~~~xml
<TextView
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:paddingStart="16dp"
    android:paddingEnd="16dp"
    android:text="@string/inspection_title" />
~~~

**values-ldrtl/** có thể dùng cho tài nguyên phụ thuộc hướng bố cục nếu cần. Nếu dự án chỉ hỗ trợ tiếng Việt và tiếng Anh, không nhất thiết tạo riêng biến thể RTL, nhưng vẫn nên viết thành phần theo start/end để tránh tự khóa khả năng mở rộng.

## 7. Hướng màn hình và thay đổi cấu hình

**land** và **port** là qualifier theo orientation:

~~~text
res/layout/screen_dashboard.xml       # Mặc định
res/layout-land/screen_dashboard.xml  # Landscape, nếu thực sự khác bố cục
~~~

Không nhất thiết nhân bản toàn bộ giao diện khi xoay. Một màn hình được thiết kế bằng ràng buộc linh hoạt, cuộn hợp lý và kích thước thích ứng có thể dùng chung một layout.

### 7.1. Orientation không quyết định toàn bộ không gian

Hai thiết bị cùng landscape có thể rất khác nhau: điện thoại có chiều cao thấp, tablet có cả chiều rộng và chiều cao lớn. Một màn hình gập ở chế độ nhiều cửa sổ cũng có thể cung cấp diện tích nội dung nhỏ bất kể hướng vật lý.

Chọn:

- **land/port** nếu chính orientation là yếu tố thiết kế.
- **sw<N>dp** khi cần chia layout theo không gian nhỏ nhất đáng tin cậy của cấu hình.
- **w<N>dp** hoặc đo kích thước cửa sổ khi thay đổi cần phản ứng với chiều rộng **hiện có**.
- Giải pháp responsive runtime nếu kích thước thay đổi liên tục hoặc không thuận tiện để tạo layout XML riêng.

### 7.2. Xoay màn hình có thể gây tái tạo Activity

Android thường xử lý thay đổi cấu hình bằng cách tái tạo Activity, tùy cấu hình ứng dụng và cơ chế điều khiển lifecycle. Khi đó một layout qualifier khác có thể được chọn. Vì vậy:

- Đừng giữ dữ liệu nhập quan trọng chỉ trong các biến của View.
- Dùng cơ chế lưu state phù hợp cho UI tạm thời và lưu bền vững dữ liệu nghiệp vụ đã xác nhận.
- ViewModel hoặc phương án tương đương có thể giúp quản lý state qua configuration change, nhưng không thay thế persistence sau khi tiến trình bị kết thúc.
- Nếu tự xử lý configChanges, ứng dụng có trách nhiệm cập nhật resource/UI phù hợp; không bật tùy tiện chỉ để tránh recreate.
- Thử lại khi xoay giữa biểu mẫu đang nhập, quá trình tải ảnh và tác vụ đồng bộ.

Resource qualifier là một phần của hệ thống cấu hình và lifecycle; khả năng chọn resource đúng không tự bảo đảm dữ liệu người dùng được bảo toàn.

## 8. Night mode, màu sắc và mật độ pixel

### 8.1. Night mode

Khi hỗ trợ giao diện sáng/tối, có thể định nghĩa màu với cùng tên:

~~~xml
<!-- res/values/colors.xml -->
<resources>
    <color name="screen_background">#FFFFFF</color>
    <color name="primary_text">#202124</color>
</resources>
~~~

~~~xml
<!-- res/values-night/colors.xml -->
<resources>
    <color name="screen_background">#121212</color>
    <color name="primary_text">#F5F5F5</color>
</resources>
~~~

Trong layout/Theme, tham chiếu tên màu hay thuộc tính theme tương ứng, Android chọn giá trị theo night mode. Với ứng dụng dùng Material/Material 3, nên ưu tiên hệ thống **theme tokens** và màu theo vai trò (surface, onSurface, primary, error) thay vì hardcode từng màu ở mỗi view; qualifier có thể nằm trong nguồn cung cấp giá trị theme khi cần.

Lưu ý:

- **night** diễn tả UI night mode, không đơn giản tương đương giờ hiện tại của đồng hồ.
- Đổi chủ đề có thể kích hoạt cập nhật cấu hình hoặc recreate Activity.
- Không chỉ đảo nền thành đen; cần kiểm tra độ tương phản, ảnh, icon, trạng thái disabled và lỗi.
- Nếu dùng màu động (dynamic color) trên những bản Android hỗ trợ, đó là cơ chế theme/runtime tương ứng, **không phải một resource qualifier tự chế mang tên dynamic**.

### 8.2. Density qualifier khác width qualifier

**Density** nói về mật độ pixel vật lý, còn **sw/w/h** nói về kích thước layout theo dp. Hai máy có cùng chiều rộng 360 dp nhưng độ phân giải pixel khác nhau có thể chọn bitmap mật độ khác nhau mà dùng cùng layout.

| Qualifier bitmap | Tỷ lệ phổ biến so với mdpi | Ý nghĩa |
|---|---:|---|
| **mdpi** | 1× | Mốc tham chiếu |
| **hdpi** | 1,5× | Bitmap mật độ cao hơn |
| **xhdpi** | 2× | Bitmap gấp đôi kích thước tham chiếu |
| **xxhdpi** | 3× | Bitmap gấp ba |
| **xxxhdpi** | 4× | Bitmap gấp bốn |
| **nodpi** | Không scale tự động theo cách xử lý density thông thường | Dành cho ảnh cần giữ pixel theo nguyên tắc riêng |
| **anydpi** | Có thể dùng ở nhiều mật độ, thường cho drawable/vector phù hợp | Không phải nhãn cho mọi bitmap tùy tiện |

Ví dụ:

~~~text
res/drawable-mdpi/status_icon.png
res/drawable-hdpi/status_icon.png
res/drawable-xhdpi/status_icon.png
res/drawable-xxhdpi/status_icon.png
res/drawable-xxxhdpi/status_icon.png
~~~

Với icon dạng vector đơn giản, vector drawable giúp giảm nhu cầu sinh nhiều bitmap. Với ảnh chụp chứng từ, không nên nhân bản ảnh nghiệp vụ vào drawable density folders; ảnh người dùng thường được lưu/tải qua hệ thống dữ liệu hoặc cache với kích thước phù hợp để giảm RAM và pin.

Không lẫn **dp** của layout với **sp** của cỡ chữ. Khi người dùng phóng to chữ hệ thống, số dp trong layout không tự làm tiêu đề xuống dòng hợp lý; cần tránh container có chiều cao cứng gây cắt văn bản.

### 8.3. Biểu tượng launcher và API level

Thư mục **mipmap-*** thường dành cho launcher icon. Ví dụ:

~~~text
res/mipmap-mdpi/ic_launcher.png
res/mipmap-xhdpi/ic_launcher.png
res/mipmap-anydpi-v26/ic_launcher.xml
~~~

Biến thể **anydpi-v26** là một cách phổ biến cung cấp adaptive icon cho API 26+; phải có tài nguyên phù hợp trên thiết bị cũ nếu app còn hỗ trợ. Một tài nguyên nằm trong thư mục **-v26** sẽ chỉ được xét khi OS đáp ứng điều kiện API; không nên đặt resource thiết yếu duy nhất ở đó nếu minSdk thấp hơn.

## 9. Qualifier cấu hình khác và thời điểm nên dùng

Android hỗ trợ nhiều nhóm qualifier hơn những nhóm thường thấy. Một số ví dụ:

| Qualifier | Loại tình huống | Lưu ý |
|---|---|---|
| **v21**, **v26**, **v31** | Chỉ dùng biến thể khi API Level tối thiểu tương ứng có mặt | Đặt hậu tố **vN** ở đúng thứ tự, thường là cuối chuỗi qualifier |
| **ldrtl**, **ldltr** | Hướng bố cục theo cấu hình | Dùng cùng thuộc tính start/end để giảm nhu cầu tạo layout riêng |
| **car**, **television**, **watch** | Một số chế độ UI/thiết bị đặc thù được Android hỗ trợ | Không dùng để thay quy tắc phát triển ứng dụng riêng cho nền tảng khác |
| **round**, **notround** | Dạng màn hình, khi OS và loại resource hỗ trợ | Phù hợp một số thiết bị đeo; cần kiểm thử thực tế |
| **mcc**, **mnc** | Một số thông tin mạng di động | Không nên dùng thay locale cho ngôn ngữ ứng dụng |
| **notnight**, **night** | UI mode sáng/tối | Đa số trường hợp chỉ cần bản mặc định và bản night |
| **port**, **land** | Orientation | Chỉ tạo layout riêng khi cần |
| **w<N>dp**, **h<N>dp** | Kích thước hiện có | Phù hợp một số biến thể theo window size |

Nhóm qualifier lịch sử như **small, normal, large, xlarge** tồn tại, nhưng với bố cục hiện đại nên cân nhắc width qualifiers và adaptive UI theo diện tích nội dung. Đừng ép định nghĩa “tablet = large” vì kích thước cửa sổ còn phụ thuộc multi-window và kiểu thiết bị.

### 9.1. Qualifier không thay thế điều kiện của nghiệp vụ

Một số yêu cầu không giải quyết được chỉ bằng chọn thư mục:

- Người dùng đã cấp quyền camera hay chưa.
- Pin còn bao nhiêu, chế độ tiết kiệm pin có hạn chế tác vụ nền không.
- Mạng đang offline, chập chờn hoặc máy chủ từ chối request.
- Thiết bị có camera cụ thể, NFC hoặc một cảm biến nhất định không.
- Phiếu đã gửi được máy chủ xác nhận chưa.
- Người dùng có quyền truy cập một dữ liệu nghiệp vụ không.

Những điều kiện này cần kiểm tra API/runtime, lưu state thích hợp và xử lý lỗi; không tạo tên thư mục **layout-offline** hay **values-permission-denied**. Có thể dùng cùng resource label/shape để thể hiện trạng thái, nhưng quyết định hiển thị trạng thái do logic ứng dụng quản lý.

## 10. Dùng resource trong Jetpack Compose

Jetpack Compose vẫn sử dụng hệ thống resource Android, dù không lấy cấu trúc UI từ **res/layout/*.xml** theo cách View truyền thống.

Các hàm quen thuộc:

- **stringResource**: lấy chuỗi theo locale/configuration.
- **pluralStringResource**: lấy plural resource, với số lượng và tham số phù hợp.
- **dimensionResource**: lấy dimen theo qualifier như **values-sw600dp**.
- **painterResource**: dùng drawable được hỗ trợ dưới dạng painter.
- **colorResource**: lấy giá trị màu Android, nếu phù hợp với kiến trúc theme.

Ví dụ:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.dimensionResource
import androidx.compose.ui.res.stringResource

@Composable
fun InspectionHeading() {
    val padding = dimensionResource(R.dimen.screen_padding)

    Column(modifier = Modifier.padding(padding)) {
        Text(text = stringResource(R.string.inspection_title))
        Text(text = stringResource(R.string.pending_sync))
    }
}
~~~

Khi Android cung cấp configuration khác, **stringResource** hoặc **dimensionResource** sẽ đọc từ biến thể phù hợp trong ngữ cảnh Compose. Tuy vậy, phải đảm bảo màn hình được thiết kế để thay đổi cấu hình và state được giữ theo nhu cầu.

### 10.1. Adaptive Compose thường cần width hiện tại

Layout qualifier **layout-sw600dp** chỉ có ý nghĩa với XML View. Trong Compose, khi muốn chọn Row hoặc Column theo không gian sẵn có, có thể dùng giải pháp adaptive dựa trên kích thước hiện tại, ví dụ BoxWithConstraints hoặc WindowSizeClass theo thư viện adaptive mà dự án lựa chọn.

Một minh họa đơn giản:

~~~kotlin
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.unit.dp

@Composable
fun InspectionContent(
    listLabel: String,
    detailLabel: String,
) {
    BoxWithConstraints {
        if (maxWidth >= 600.dp) {
            Row {
                Text(text = listLabel)
                Text(text = detailLabel)
            }
        } else {
            Column {
                Text(text = listLabel)
                Text(text = detailLabel)
            }
        }
    }
}
~~~

Đoạn mã chỉ minh họa **quyết định bố cục theo maxWidth**; một giao diện thực cần bố trí kích thước các pane, khoảng cách, điều hướng, trạng thái chọn và trợ năng. Mốc 600 dp là **ngưỡng ví dụ** phải kiểm tra với nội dung thật. Trong Compose, khi vùng chỉ chiếm một phần màn hình, nên đánh giá không gian của **thành phần đang dựng** thay vì suy từ kích thước toàn thiết bị.

### 10.2. Không cache chuỗi đã dịch như hằng số bất biến toàn ứng dụng

Nếu lấy chuỗi từ một Context cũ rồi lưu vào singleton và dùng mãi, thay đổi locale có thể không được phản ánh. Cách an toàn là lấy resource ở ngữ cảnh phù hợp khi render hoặc khi configuration được cập nhật, dùng cơ chế state của framework; các dữ liệu nghiệp vụ như số phiếu/ID nên được lưu tách khỏi chuỗi hiển thị đã dịch.

## 11. Trình tự triển khai một chức năng có resource qualifier

Giả sử một ứng dụng kiểm kê cần hỗ trợ điện thoại, tablet, tiếng Anh, tiếng Việt và dark mode.

### Bước 1: Viết resource mặc định trước

Tạo **values/strings.xml**, **values/colors.xml**, **values/dimens.xml** và **layout/** hoặc Composable UI cơ bản. Bản mặc định phải cho phép hoàn thành nhiệm vụ trên màn hình nhỏ và locale chưa dịch.

### Bước 2: Tách nội dung dịch và định dạng

Tạo **values-vi/strings.xml** với những tên resource tương ứng. Kiểm tra chuỗi có tham số, plural, văn bản nhiều dòng và khả năng hiển thị với font scale cao. Tránh text hardcode trong Kotlin/XML, trừ dữ liệu cố tình không bản địa hóa như một số mã kỹ thuật.

### Bước 3: Tạo biến thể thực sự có giá trị

Ví dụ **values-sw600dp/dimens.xml** thay padding, **layout-sw600dp/** nếu UI cần thay cấu trúc từ một pane sang hai pane, **values-night/colors.xml** cho palette dark.

### Bước 4: Kiểm tra điều kiện chọn resource

Trên mỗi cấu hình mục tiêu, xác minh bằng screenshot/layout inspection và hành vi thực. Nếu thấy biến thể sai, kiểm tra tên thư mục, thứ tự qualifier, giá trị width thực tế và trạng thái night/locale.

### Bước 5: Kiểm tra vòng đời

Trong lúc nhập phiếu, đổi orientation, bật dark mode hoặc thay ngôn ngữ; xác nhận dữ liệu đã nhập được giữ/khôi phục phù hợp. Những thay đổi này có thể gây recreation hoặc cập nhật configuration và ảnh hưởng đến resource đang hiển thị.

### Bước 6: Kiểm tra chính sách hệ điều hành và tính năng độc lập

Resource không chứng minh quyền, lưu trữ hay nền hoạt động đúng. Tiếp tục kiểm tra camera bị từ chối, mạng mất khi lưu, tác vụ nền bị trì hoãn và phục hồi sau khi tiến trình bị kết thúc.

## 12. Ma trận kiểm thử resource và giao diện

Một bộ ma trận đủ tốt cần kiểm tra **tổ hợp có rủi ro**, không cố liệt kê mọi tổ hợp toán học có thể có.

| Trường hợp | Cấu hình kiểm thử | Điều kỳ vọng |
|---|---|---|
| **Mặc định trên điện thoại nhỏ** | Portrait, vùng nội dung hẹp, English, light | Bố cục mặc định tải được, nút thao tác không bị che |
| **Đổi tiếng Việt** | Cùng thiết bị, chọn locale Vietnamese | Chuỗi hiển thị bằng tiếng Việt nếu đã dịch, fallback phù hợp cho chuỗi chưa dịch |
| **Vùng Việt Nam vs vùng khác** | vi-VN và locale Vietnamese khác nếu sản phẩm hỗ trợ | Chỉ khác nội dung vùng khi đã thiết kế variant cần thiết |
| **Màn hình rộng** | Tablet/cửa sổ có smallest width từ 600 dp | Dimen/layout sw600dp được xét; nội dung không tràn |
| **Điện thoại ngang** | Landscape nhưng smallest width vẫn nhỏ | Không tự nhận nhầm thành tablet; kiểm tra chiều cao thấp |
| **Multi-window** | Kéo thay đổi chiều rộng cửa sổ | UI thích ứng và state được giữ đúng |
| **Dark mode** | Bật/tắt chế độ tối | Nền/chữ/icon có độ tương phản, không lộ màu hardcode khó đọc |
| **RTL** | Locale RTL và layout direction phù hợp | Nội dung, start/end và focus có hướng hợp lý |
| **Font scale lớn** | Tăng cỡ chữ hệ thống | Chữ không cắt, biểu mẫu và nút vẫn thao tác được |
| **Density cao/thấp** | Thiết bị có dpi khác nhau | Icon nét, bitmap không quá lớn, không gây lỗi resource |
| **API cũ ở mức minSdk** | Máy/giả lập bản Android tối thiểu | Resource **vN** có fallback; không crash vì thiếu resource |
| **Quay lại sau recreate** | Đang nhập → đổi orientation/night/locale | Phần dữ liệu cần giữ không mất và giao diện cập nhật resource |

### 12.1. Ghi bằng chứng kiểm thử

Ví dụ mẫu báo cáo:

~~~text
ID:              RES-01
Build:           1.2.0-test
OS:              Android (API Level ghi theo thiết bị)
Window width:    360 dp (vùng nội dung quan sát)
Locale:          vi-VN
Orientation:     portrait
UI mode:         night
Font scale:      1.3 (giá trị ví dụ)
Action:          Mở danh sách phiếu và nhấn Lưu
Expected:        Chuỗi tiếng Việt, màu dark, không cắt nút
Observed:        [Ghi kết quả khi thật sự chạy]
Evidence:        [Ảnh, kết quả test, log đã loại thông tin nhạy cảm]
~~~

Không đưa “PASS” mặc định khi chưa chạy thật. Bằng chứng cần ghi rõ thiết bị, phiên bản OS, vùng màn hình, cấu hình locale và build, vì một ảnh đơn lẻ không nói lên toàn bộ điều kiện chọn resource.

### 12.2. Công cụ hỗ trợ

- **Android Studio**: Resource Manager, Layout Editor/Preview, công cụ xem bố cục và thiết bị ảo để kiểm tra qualifier.
- **Android Lint**: tìm một số thiếu sót liên quan resource, bản dịch, API, accessibility và cấu hình, tùy version/rule đang bật.
- **Emulator/thiết bị thật**: đổi locale, kích thước cửa sổ, night mode, font scale, density và orientation.
- **Kiểm thử tự động UI/screenshot**: phù hợp để phát hiện hồi quy bản địa hóa và layout, nhưng cần baseline có chủ đích và chấp nhận khác biệt render của OS.
- **Kiểm tra runtime và log**: hỗ trợ xác định resource được nạp và nguyên nhân lỗi thiếu resource/inflate.

Không nên yêu cầu mỗi PR có screenshot của tất cả tổ hợp nếu bộ tổ hợp rất lớn; ưu tiên test những cấu hình phổ biến và ranh giới mà qualifier đổi hành vi.

## 13. Gỡ lỗi resource qualifier

### 13.1. Dấu hiệu, nguyên nhân và hướng xử lý

| Hiện tượng | Nguyên nhân khả dĩ | Cách điều tra |
|---|---|---|
| Chuyển tiếng Việt nhưng màn hình vẫn tiếng Anh | Thiếu values-vi, chuỗi hardcode, giữ Context/chuỗi cache cũ | Kiểm tra locale thực tế, nguồn chuỗi và cơ chế cập nhật configuration |
| Chỉ trên tablet mới gặp lỗi inflate | Layout-sw600dp thiếu ID cần thiết hoặc dùng view không phù hợp | So sánh cấu trúc layout mặc định và variant, kiểm tra mã truy cập view |
| Chỉ trên điện thoại nhỏ bị crash vì thiếu layout | Tạo resource trong layout-sw600dp nhưng không có layout mặc định | Bổ sung phiên bản mặc định cho resource thiết yếu |
| Màn hình ngang vẫn dùng bố cục một cột | Chỉ có sw600dp, smallest width điện thoại vẫn thấp | Cân nhắc w<N>dp hoặc adaptive runtime theo available width |
| Một qualifier không bao giờ được chọn | Tên sai, thứ tự sai, cấu hình thực không khớp hoặc variant cạnh tranh | Xác minh đường dẫn, build output, quy tắc ưu tiên và điều kiện thiết bị |
| Dark mode vẫn có chữ tối trên nền tối | Dùng màu hardcode, thiếu theme token hoặc variant night | Kiểm tra values-night và mọi trạng thái tương tác |
| Đổi locale nhưng định dạng ngày/số sai | Tự ghép chuỗi, format bằng locale cố định, server trả text chưa dịch | Dùng formatter theo locale và tách dữ liệu khỏi chuỗi hiển thị |
| Font scale lớn làm biến mất nút | Chiều cao cố định, container không cuộn, layout không co giãn | Bỏ ràng buộc không cần thiết; thử cỡ chữ lớn và bàn phím |
| Icon mờ hoặc quá nặng | Dùng bitmap sai density, giải mã ảnh lớn không cần thiết | Dùng vector hoặc các biến thể density phù hợp và tối ưu ảnh |

### 13.2. Thứ tự khắc phục có hệ thống

1. Xác nhận **tên resource và loại resource** mà code đang yêu cầu.
2. Xác nhận **cấu hình tại thời điểm lỗi**: locale, width dp, orientation, night, density, API.
3. Liệt kê **các biến thể cùng tên** trong đúng thư mục res của module và source set.
4. Kiểm tra **qualifier có hợp lệ và đúng thứ tự** không.
5. Kiểm tra **bản default** có tồn tại và đầy đủ không.
6. Kiểm tra xem **build variant/flavor hoặc thư viện** có ghi đè resource cùng tên theo quy tắc merge không.
7. Chạy lại trên cấu hình gây lỗi và kiểm tra dữ liệu/ID mà code thực sự sử dụng.
8. Sau khi sửa, chạy thử ranh giới khác: điện thoại nhỏ, tablet, locale mặc định, night mode.

Đặc biệt, trong dự án có **product flavors**, **build types** hoặc module thư viện Android, nguồn resource có thể đến từ nhiều source set. Cơ chế ưu tiên merge trong lúc build là một tầng riêng, xảy ra **trước khi** Android chọn variant lúc runtime. Vì vậy, muốn hiểu tại sao một string có nội dung bất ngờ, có khi cần kiểm tra **nguồn resource được đóng gói cuối cùng**, không chỉ thư mục main/res.

## 14. Sai lầm phổ biến và cách tránh

**“Tạo layout-land thì máy tính bảng tự có hai cột.”** Landscape chỉ phản ánh hướng. Một điện thoại ngang vẫn có thể không đủ chiều cao, còn tablet dọc có thể đủ rộng. Cần thiết kế theo không gian thực.

**“sw600dp là mọi màn hình đang rộng 600 dp.”** sw biểu thị **smallest** width của cấu hình; với chiều rộng hiện tại nên cân nhắc w qualifier hoặc đo window runtime.

**“Dùng xxhdpi để hiển thị nhiều nội dung hơn.”** Density qualifier dùng chọn ảnh theo tỷ lệ pixel, không quyết định số cột bố cục.

**“Chỉ thêm values-vi là không cần values mặc định.”** Khi locale khác được chọn, resource thiếu fallback có thể gây lỗi. Luôn giữ bộ resource mặc định đầy đủ.

**“Qualifier nhiều hơn sẽ luôn thắng.”** Resource selection theo thứ tự ưu tiên và quy tắc so khớp, không phải đếm hậu tố.

**“Một layout XML là bắt buộc với Compose.”** Compose dùng Composable thay cho XML layout, nhưng vẫn có thể sử dụng các resource strings/dimens/drawables Android.

**“Đã có layout-ldrtl là mọi ngôn ngữ RTL đã dùng được.”** Cần xử lý bidi text, icon mirroring phù hợp, thứ tự focus, bản dịch và thử với người dùng/thiết bị.

**“Đổi ngôn ngữ chỉ là đổi text.”** Còn có định dạng ngày/số, độ dài chuỗi, font, vòng đời, state và nội dung do server trả về.

**“night là màu nền đen.”** Cần thiết kế toàn bộ cặp foreground/background, trạng thái lỗi, disabled, icon và độ tương phản.

**“Qualifier giải quyết cả offline và quyền camera.”** Đây là điều kiện runtime và nghiệp vụ, phải xử lý bằng trạng thái và API liên quan.

## 15. Bài tập thực hành

### 15.1. Dữ kiện

Một ứng dụng **ghi nhận kiểm kê** dùng Android Views/XML, hỗ trợ **tiếng Anh mặc định** và **tiếng Việt**. Sản phẩm chạy trên:

- **Điện thoại P:** smallest width 360 dp; khi ngang có thể có width hiện tại 760 dp.
- **Tablet T:** smallest width 800 dp.
- Cả hai có thể chuyển light/night, thay cỡ chữ, đổi locale.
- Chức năng chính: danh sách phiếu, màn hình chi tiết và nút Lưu.
- Khi mất mạng, phiếu có thể lưu cục bộ và cần hiển thị trạng thái “Chờ đồng bộ”.

Nhóm muốn trên màn hình nhỏ hiển thị một cột; trên tablet hiển thị danh sách và chi tiết song song. Khoảng cách màn hình nhỏ là 16 dp, tablet là 24 dp. Những con số là **giả định bài tập**, không phải chuẩn UI áp dụng cho mọi sản phẩm.

### 15.2. Yêu cầu

1. Tạo sơ đồ thư mục res cho **strings**, **dimens**, **colors** và **screen_inspection.xml**, bao gồm bản mặc định, tiếng Việt, night mode và tablet.
2. Viết hai resource **inspection_title** và **pending_sync** bằng tiếng Anh và tiếng Việt; giữ cùng tên key.
3. Cho biết trên điện thoại P khi xoay ngang, **layout-sw600dp** có được chọn chỉ vì chiều rộng hiện tại là 760 dp không. Nếu muốn layout đổi theo width hiện tại, cân nhắc giải pháp nào?
4. Viết **dimen screen_padding** mặc định 16 dp và biến thể sw600dp 24 dp.
5. Giải thích điều gì xảy ra khi ứng dụng chỉ có layout trong **layout-sw600dp** mà không có bản mặc định.
6. Đề xuất bốn cấu hình kiểm thử ưu tiên, trong đó có một trường hợp đổi ngôn ngữ giữa khi nhập phiếu.
7. Nêu điều kiện nào **không được giao cho resource qualifier xử lý** khi hiển thị trạng thái “Chờ đồng bộ”.

### 15.3. Gợi ý tự đối chiếu

Một cấu trúc khả thi:

~~~text
res/
  values/
    strings.xml
    dimens.xml
    colors.xml
  values-vi/
    strings.xml
  values-sw600dp/
    dimens.xml
  values-night/
    colors.xml
  layout/
    screen_inspection.xml
  layout-sw600dp/
    screen_inspection.xml
~~~

Chuỗi ví dụ:

~~~xml
<!-- values/strings.xml -->
<resources>
    <string name="inspection_title">Inspection list</string>
    <string name="pending_sync">Waiting to sync</string>
</resources>
~~~

~~~xml
<!-- values-vi/strings.xml -->
<resources>
    <string name="inspection_title">Danh sách phiếu kiểm kê</string>
    <string name="pending_sync">Chờ đồng bộ</string>
</resources>
~~~

Dữ kiện **P có smallest width 360 dp** nên **layout-sw600dp** không được chọn chỉ vì màn hình xoay ngang có width hiện tại 760 dp. Có thể dùng **layout-w600dp** nếu muốn thay layout theo chiều rộng khả dụng, hoặc chọn bố cục linh hoạt theo kích thước cửa sổ runtime. Tablet T có smallest width 800 dp phù hợp điều kiện sw600dp.

Bản **layout/** mặc định phải tồn tại nếu app cần dùng trên màn hình nhỏ; nếu thiếu, ứng dụng có thể không tìm thấy layout ở cấu hình không khớp. Các chuỗi **pending_sync** chỉ là nội dung để thể hiện trạng thái, còn việc chuyển từ **Chờ đồng bộ** sang **Đã đồng bộ** phải dựa trên logic lưu bền vững và xác nhận máy chủ, không phải do qualifier.

Ma trận kiểm thử có thể gồm: P portrait vi/light; P landscape en/night; T portrait vi/night; P portrait đổi ngôn ngữ khi biểu mẫu có dữ liệu nhập chưa gửi. Với mỗi ca, cần kiểm tra resource, khả năng đọc/chạm, dữ liệu và vòng đời. Thêm font scale lớn/RTL nếu sản phẩm hỗ trợ để phát hiện lỗi khó thấy.

## 16. Checklist áp dụng trong dự án Android

### 16.1. Thiết kế tài nguyên

- [ ] Mọi resource thiết yếu đều có bản mặc định không qualifier phù hợp.
- [ ] Tên resource nhất quán giữa các biến thể; không hardcode chuỗi giao diện có thể dịch.
- [ ] Qualifier đúng cú pháp/thứ tự Android; không tạo qualifier riêng theo suy đoán.
- [ ] Phân biệt **sw**, **w**, **h**, **land**, **density** và **night**.
- [ ] Chọn biến thể theo nội dung và không gian thật; tránh nhân bản layout không cần thiết.
- [ ] Dùng sp hoặc cơ chế typography phù hợp; thử cỡ chữ hệ thống lớn.
- [ ] Dùng start/end và kiểm tra RTL nếu ứng dụng hỗ trợ.
- [ ] Dùng theme tokens và kiểm tra tương phản ở light/night.
- [ ] Dùng vector/bitmap đúng mật độ, tránh ảnh quá lớn trong RAM.

### 16.2. Hành vi khi đổi cấu hình

- [ ] Locale/ứng dụng đổi ngôn ngữ không làm mất dữ liệu đang nhập.
- [ ] Xoay màn hình hoặc thay kích thước cửa sổ không làm mất trạng thái cần giữ.
- [ ] UI trên điện thoại, tablet, multi-window hoạt động trong phạm vi thiết bị hỗ trợ.
- [ ] Màu, icon, tiêu đề và định dạng giá trị cập nhật đúng khi đổi night/locale.
- [ ] Các resource có điều kiện **vN** có fallback cho API thấp hơn.
- [ ] Mã View/XML xử lý khác biệt ID/container giữa layout một cột và hai cột.
- [ ] Với Compose, kích thước quyết định bố cục dựa trên vùng khả dụng và state phù hợp.

### 16.3. Kiểm thử và phát hành

- [ ] Android Lint/Resource checks không có lỗi quan trọng chưa xử lý.
- [ ] Ma trận thử gồm màn hình hẹp, rộng, locale, night, font scale và ranh giới API phù hợp.
- [ ] Có thử thiết bị thật với bàn phím, cảm ứng và trợ năng khi cần.
- [ ] Không nhầm việc resource được chọn đúng với logic quyền, lưu offline và đồng bộ đã đúng.
- [ ] Các trường hợp lỗi được ghi cùng build, API Level, locale và điều kiện màn hình.
- [ ] Không đưa dữ liệu nhạy cảm của người dùng vào screenshot hoặc log kiểm thử.

**Ghi nhớ:** Resource qualifier giúp Android chọn **biến thể tài nguyên** theo cấu hình, còn mã ứng dụng và kiến trúc dữ liệu quyết định **hành vi nghiệp vụ**. Thiết kế tốt cần tài nguyên mặc định an toàn, biến thể có lý do, kiểm thử ở ranh giới cấu hình và cơ chế lưu state phù hợp. Khi đó ứng dụng Android mới có thể giữ trải nghiệm nhất quán trên nhiều kích thước, ngôn ngữ, mật độ pixel và chế độ hiển thị mà không phải nhân bản toàn bộ code.
