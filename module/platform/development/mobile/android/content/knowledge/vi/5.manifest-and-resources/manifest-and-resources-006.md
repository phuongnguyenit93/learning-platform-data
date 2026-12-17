# Chọn resource qualifier theo thiết bị và cấu hình

Cùng một ứng dụng Android có thể chạy trên điện thoại nhỏ, máy tính bảng, thiết bị gập, thiết bị có mật độ điểm ảnh khác nhau và các phiên bản hệ điều hành khác nhau. Người dùng còn có thể đổi ngôn ngữ, chuyển sang chế độ tối hoặc thay đổi kích thước cửa sổ khi ứng dụng đang mở. Nếu tất cả giao diện chỉ dùng một bộ kích thước, màu sắc và hình ảnh cố định, trải nghiệm sẽ dễ bị cắt chữ, sai tỉ lệ hoặc không phù hợp với thiết bị.

Android có cơ chế **resource qualifier**: đặt các biến thể của cùng một tài nguyên trong những thư mục `res/` được đặt tên theo điều kiện cấu hình. Hệ thống sẽ chọn biến thể tương ứng khi ứng dụng yêu cầu tài nguyên qua `R`.

Bài học thuộc chương **Manifest và tài nguyên** trong lộ trình **phát triển ứng dụng Android bằng Kotlin và Jetpack Compose**. Các nguyên tắc ở đây áp dụng cả khi giao diện viết bằng XML lẫn Compose; riêng Compose cần kết hợp resource với các API bố cục thích ứng. Một thiết kế tài nguyên tốt cũng hỗ trợ ViewModel phát trạng thái ổn định khi cấu hình thay đổi, giúp ứng dụng dùng Room và WorkManager tiếp tục lưu và đồng bộ dữ liệu mà không phụ thuộc ngôn ngữ hoặc kích thước màn hình.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích Android chọn tài nguyên mặc định hay tài nguyên thay thế dựa trên qualifier.
2. Phân biệt các nhóm qualifier: **locale**, **smallest width**, **available width/height**, **orientation**, **night mode**, **density** và **API level**.
3. Đặt tên thư mục resource đúng quy tắc và chuẩn bị tài nguyên mặc định để có đường lui.
4. Chọn `-sw<N>dp` hay `-w<N>dp` dựa trên nhu cầu thiết kế, thay vì đoán từ tên thiết bị.
5. Kết hợp `stringResource`, `pluralStringResource`, `dimensionResource` và tài nguyên hình ảnh trong Jetpack Compose.
6. Kiểm thử việc chọn tài nguyên khi đổi ngôn ngữ, chế độ tối, kích thước vùng hiển thị, mật độ và phiên bản Android.

## 2. Resource qualifier là gì?

Một **resource** là thành phần được Android quản lý trong thư mục `res/`: chuỗi văn bản, kích thước, màu sắc, hình ảnh, XML bố cục, animation và nhiều loại khác. Mã nguồn tham chiếu tài nguyên bằng định danh, ví dụ `R.string.lessons_title` hoặc `R.dimen.page_padding`.

Một **qualifier** là phần tên thư mục biểu thị điều kiện chọn biến thể, đặt sau loại tài nguyên và dấu gạch nối:

~~~text
res/
  values/                     # Giá trị mặc định
    strings.xml
    dimens.xml
    colors.xml
  values-vi/                  # Ngôn ngữ tiếng Việt
    strings.xml
  values-night/               # Chế độ tối
    colors.xml
  values-sw600dp/             # Smallest width >= 600dp
    dimens.xml
  drawable/                   # Ảnh minh họa mặc định
    empty_lessons.xml
  drawable-night/             # Ảnh minh họa cho chế độ tối
    empty_lessons.xml
  drawable-hdpi/              # Bitmap được chuẩn bị cho mật độ hdpi
    lesson_banner.webp
  drawable-xhdpi/
    lesson_banner.webp
~~~

Các tệp có cùng tên định danh ở những thư mục khác nhau đại diện cho **các phiên bản của cùng một tài nguyên**, chẳng hạn:

- `res/values/dimens.xml` định nghĩa `page_padding` cho trường hợp thông thường.
- `res/values-sw600dp/dimens.xml` định nghĩa lại `page_padding` khi cấu hình đáp ứng điều kiện về smallest width.
- Mã Kotlin vẫn truy cập **một tên**: `R.dimen.page_padding`.

Android chọn tài nguyên lúc chạy dựa trên cấu hình của thiết bị/cửa sổ và nguồn tài nguyên có trong APK/AAB. Không cần tự viết câu lệnh `if (isTablet)` cho mọi giá trị kích thước có thể giải quyết bằng resource.

> **Điểm quan trọng:** qualifier không phải tên biến tự do. Android chỉ hiểu những qualifier hợp lệ, theo đúng thứ tự quy định. `values-tablet/` hoặc `values-dark/` không phải những cách đặt tên thay thế tùy ý cho `values-sw600dp/` hoặc `values-night/`.

## 3. Các qualifier quan trọng trong dự án Android

| Nhu cầu | Qualifier ví dụ | Cách hiểu | Thường dùng cho |
|---|---|---|---|
| Ngôn ngữ | `values-vi/`, `values-en/` | Chọn ngôn ngữ theo locale phù hợp | `strings.xml`, plurals |
| Ngôn ngữ và vùng | `values-pt-rBR/` | Tiếng Bồ Đào Nha tại Brazil | Bản dịch khác nhau theo khu vực |
| BCP 47, script | `values-b+zh+Hant+TW/` | Ngôn ngữ + chữ viết + vùng với cú pháp BCP 47 | Bản địa hóa cần phân biệt script |
| Hướng bố cục | `values-ldrtl/` | Bố cục từ phải sang trái | Bố cục/giá trị đặc biệt cho RTL |
| Chiều rộng nhỏ nhất | `values-sw600dp/` | Smallest width từ 600 dp | Khoảng cách, kích thước cho vùng hiển thị lớn |
| Chiều rộng khả dụng | `values-w600dp/` | Chiều rộng khả dụng từ 600 dp | Thích ứng khi cửa sổ thay đổi |
| Chiều cao khả dụng | `values-h480dp/` | Chiều cao khả dụng từ 480 dp | Điều chỉnh theo không gian dọc |
| Hướng màn hình | `layout-land/`, `layout-port/` | Ngang / dọc | Bố cục XML phụ thuộc hướng |
| Chế độ giao diện | `values-night/`, `values-notnight/` | Tối / không tối | Màu, theme, hình minh họa |
| Mật độ ảnh | `drawable-hdpi/`, `drawable-xxhdpi/` | Nguồn ảnh bitmap theo mật độ | Biểu tượng, bitmap |
| Không phụ thuộc mật độ | `drawable-anydpi/`, `drawable-nodpi/` | Hai cách xử lý tài nguyên ảnh với mật độ khác nhau | Vector hoặc ảnh không muốn tự co giãn |
| Phiên bản Android | `values-v31/`, `drawable-v24/` | Chỉ dành cho API tối thiểu đã chỉ rõ | Tài nguyên sử dụng tính năng của API mới |

**Không nên hiểu bảng như danh sách phải dùng đầy đủ.** Chỉ thêm qualifier khi một tài nguyên thực sự cần khác biệt. Ví dụ, nếu icon có thể dùng chung ở mọi ngôn ngữ thì không cần tạo lại icon trong từng thư mục `drawable-vi/`.

Một qualifier gắn vào **thư mục tài nguyên**, không phải tên tệp đơn lẻ: viết `res/values-night/colors.xml`, không đặt tệp `res/values/colors-night.xml` rồi mong Android tự chọn theo night mode.

## 4. Android lựa chọn tài nguyên như thế nào?

Khi mã gọi một định danh như `R.dimen.page_padding`, Android tìm các biến thể đã định nghĩa có cùng tên, loại bỏ những cấu hình không tương thích rồi chọn biến thể tốt nhất theo **quy tắc ưu tiên qualifier**.

Hệ thống **không đơn thuần đếm số qualifier** trong tên thư mục. Một thư mục chứa nhiều điều kiện không tự động thắng mọi thư mục có ít điều kiện hơn. Việc so khớp có thứ tự: chẳng hạn locale, layout direction, kích thước, orientation, UI mode, density và phiên bản có vị trí ưu tiên xác định.

Quy trình ý niệm:

~~~mermaid
flowchart TD
    A["Kotlin hoặc XML tham chiếu R.*"] --> B["Tìm các biến thể của resource ID"]
    B --> C["Loại biến thể không tương thích cấu hình"]
    C --> D["So khớp theo quy tắc ưu tiên qualifier"]
    D --> E{"Có biến thể thích hợp?"}
    E -- "Có" --> F["Dùng biến thể tốt nhất"]
    E -- "Không" --> G["Dùng mặc định nếu có"]
    G --> H{"Có tài nguyên mặc định?"}
    H -- "Không" --> I["Nguy cơ Resources.NotFoundException"]
    H -- "Có" --> J["Hiển thị tài nguyên"]
    F --> J
~~~

Ví dụ:

~~~xml
<!-- res/values/dimens.xml -->
<resources>
    <dimen name="page_padding">16dp</dimen>
</resources>
~~~

~~~xml
<!-- res/values-sw600dp/dimens.xml -->
<resources>
    <dimen name="page_padding">24dp</dimen>
</resources>
~~~

Cùng lời gọi:

~~~kotlin
val padding = dimensionResource(R.dimen.page_padding)
~~~

Nếu cấu hình có smallest width 393 dp, `page_padding` được giải quyết thành `16dp`. Nếu smallest width 720 dp, bản `sw600dp` đủ điều kiện và được giải quyết thành `24dp`. Đây là ví dụ minh họa khi chỉ có hai biến thể nêu trên, không phải quy tắc mọi thiết bị có kích thước lớn đều luôn nhận đúng 24 dp.

### 4.1. Luôn có tài nguyên mặc định cho trường hợp cần thiết

Dự án nên định nghĩa giá trị nền tại `res/values/` và ảnh nền tại `res/drawable/` cho các tài nguyên ứng dụng phải dùng trên nhiều thiết bị. Ví dụ:

~~~text
res/
  values/strings.xml
  values-vi/strings.xml
~~~

Nếu thiết bị chọn ngôn ngữ chưa được hỗ trợ, `values/strings.xml` cung cấp đường lui. Ngược lại, nếu `R.string.lessons_title` chỉ tồn tại trong `values-vi/` mà thiết bị không có cấu hình phù hợp, chương trình có thể gặp lỗi thiếu resource khi truy cập.

Với nội dung ảnh chỉ áp dụng cho API mới, cũng phải có hình nền cho những thiết bị cũ thuộc phạm vi `minSdk` công bố. Không dựa vào việc tài nguyên biên dịch thành công để suy ra mọi cấu hình chạy được.

### 4.2. Fallback diễn ra theo từng định danh, không phải “ghép hai tệp”

Android chọn tài nguyên theo **resource ID**. Giả sử một màu `status_color` có phiên bản trong cả `values-vi/` và `values-night/`. Bạn không thể coi hệ thống như trình trộn hai tệp rồi tự suy ra giá trị “tiếng Việt + tối”. Nếu màu thực sự cần khác nhau khi **đồng thời** đáp ứng cả hai điều kiện, có thể khai báo biến thể kết hợp `values-vi-night/`.

Tuy nhiên, màu sắc thường không cần khác nhau theo ngôn ngữ. Thiết kế dễ bảo trì hơn khi dùng `values-vi/` cho chuỗi và `values-night/` cho màu, tránh số lượng tổ hợp qualifier tăng không cần thiết.

## 5. Chọn theo ngôn ngữ và vùng: locale qualifier

Ứng dụng học tập thường cần bản tiếng Việt và bản mặc định tiếng Anh. Đặt chuỗi vào resource thay vì viết trực tiếp trong Composable:

~~~xml
<!-- res/values/strings.xml -->
<resources>
    <string name="app_name">Learning Platform</string>
    <string name="lessons_title">My lessons</string>
    <string name="welcome_user">Welcome, %1$s!</string>

    <plurals name="lesson_count">
        <item quantity="one">%1$d lesson</item>
        <item quantity="other">%1$d lessons</item>
    </plurals>
</resources>
~~~

~~~xml
<!-- res/values-vi/strings.xml -->
<resources>
    <string name="app_name">Nền tảng học tập</string>
    <string name="lessons_title">Bài học của tôi</string>
    <string name="welcome_user">Xin chào, %1$s!</string>

    <plurals name="lesson_count">
        <item quantity="other">%1$d bài học</item>
    </plurals>
</resources>
~~~

Trong Compose:

~~~kotlin
@Composable
fun LessonsHeading(
    userName: String,
    lessonCount: Int
) {
    Column {
        Text(stringResource(R.string.lessons_title))
        Text(stringResource(R.string.welcome_user, userName))
        Text(
            pluralStringResource(
                R.plurals.lesson_count,
                lessonCount,
                lessonCount
            )
        )
    }
}
~~~

Đoạn Composable lược bỏ các `import` quen thuộc và giả định hai tệp `strings.xml` đã được tạo đúng vị trí. `pluralStringResource` yêu cầu **quantity** để chọn quy tắc số nhiều; tham số số đếm ở cuối được dùng để điền vào `%1$d`. Các quy tắc số nhiều phụ thuộc ngôn ngữ: tiếng Anh có trường hợp `one`, trong khi bản tiếng Việt trên chỉ cần `other` cho ví dụ này.

### 5.1. Khi nào cần phân biệt vùng hoặc script?

- `values-vi/` là lựa chọn phổ biến khi một bản dịch tiếng Việt đáp ứng các vùng sử dụng.
- `values-pt-rBR/` hoặc `values-pt-rPT/` hữu ích khi nội dung tiếng Bồ Đào Nha khác biệt rõ giữa các vùng.
- `values-b+zh+Hant+TW/` dùng cú pháp BCP 47 để phân biệt ngôn ngữ, hệ chữ viết và vùng khi cần.

Không tạo thư mục theo quốc gia chỉ vì ứng dụng có người dùng ở quốc gia đó. Trước tiên hãy xác định nội dung có khác thật hay không; số lượng bản dịch nhiều hơn kéo theo chi phí duy trì và kiểm thử cao hơn.

Với Android hỗ trợ lựa chọn ngôn ngữ cho từng ứng dụng, resource locale vẫn là cơ chế hiển thị văn bản. Tuy nhiên **khai báo resource không tự tạo đầy đủ trải nghiệm chọn ngôn ngữ trong Cài đặt**. Cần cấu hình khả năng chọn ngôn ngữ ứng dụng theo API và thư viện đang dùng, đồng thời kiểm tra thay đổi locale khi ứng dụng đang hoạt động.

### 5.2. Tránh các lỗi bản địa hóa

1. Không lưu bản dịch chỉ trong ViewModel dưới dạng chuỗi tiếng Việt cố định. ViewModel nên phát dữ liệu hoặc mã trạng thái; Composable có thể chuyển thành chuỗi bằng `stringResource()` để cập nhật khi cấu hình thay đổi.
2. Sử dụng placeholder có vị trí `%1$s`, `%2$d` để các bản dịch có thể đổi thứ tự từ mà không đổi mã Kotlin.
3. Tránh ghép thông báo bằng nhiều chuỗi có cấu trúc ngữ pháp phụ thuộc nhau. Ưu tiên dịch trọn câu.
4. Kiểm thử văn bản dài, chữ có dấu và ngôn ngữ viết từ phải sang trái khi ứng dụng hỗ trợ.
5. Không nhầm **locale qualifier** với **mã vùng dữ liệu nghiệp vụ**. Ngôn ngữ UI và vùng dữ liệu máy chủ có thể được chọn độc lập.

## 6. Chọn theo kích thước: `sw<N>dp`, `w<N>dp` và `h<N>dp`

Đây là nhóm qualifier dễ bị hiểu sai nhất vì kích thước vật lý của màn hình không tương đương với diện tích mà ứng dụng thực sự được sử dụng.

Android phân biệt ít nhất ba khái niệm:

| Qualifier | Ý nghĩa chính | Tình huống thường phù hợp |
|---|---|---|
| `-sw600dp` | Smallest available width đạt ít nhất 600 **dp** theo cấu hình | Chọn kích thước tài nguyên cho nhóm cấu hình màn hình rộng |
| `-w600dp` | Available width hiện tại đạt ít nhất 600 **dp** | Chọn resource dựa trên chiều rộng đang khả dụng |
| `-h480dp` | Available height hiện tại đạt ít nhất 480 **dp** | Điều chỉnh tài nguyên phụ thuộc không gian dọc |

**dp** là đơn vị độc lập mật độ, không phải pixel vật lý. Tên `sw600dp` không có nghĩa ảnh gốc phải rộng 600 px; nó là điều kiện cấu hình để Android chọn một bộ resource.

### 6.1. `sw600dp`: chọn theo đặc tính chiều rộng nhỏ nhất

Ví dụ một ứng dụng học tập muốn tăng khoảng cách lề ở cấu hình màn hình lớn:

~~~xml
<!-- res/values/dimens.xml -->
<resources>
    <dimen name="page_padding">16dp</dimen>
    <dimen name="lesson_card_gap">12dp</dimen>
</resources>
~~~

~~~xml
<!-- res/values-sw600dp/dimens.xml -->
<resources>
    <dimen name="page_padding">24dp</dimen>
    <dimen name="lesson_card_gap">20dp</dimen>
</resources>
~~~

Điều kiện `sw600dp` thường phù hợp để cung cấp giá trị tài nguyên cho những vùng hiển thị lớn. Smallest width không đơn giản là chiều rộng hiện tại khi cầm máy ngang hoặc dọc; nó mô tả kích thước nhỏ nhất theo cấu hình màn hình mà Android cung cấp. Không dùng giá trị này như nhãn “máy tính bảng” tuyệt đối, nhất là khi hỗ trợ thiết bị gập, đa cửa sổ và các cách phân chia vùng hiển thị.

### 6.2. `w600dp`: theo chiều rộng khả dụng hiện tại

Với các thiết bị có thể thay đổi kích thước cửa sổ, một màn hình vật lý lớn vẫn có thể cung cấp vùng ứng dụng hẹp. Nếu khoảng cách hoặc bố cục cần thay đổi theo **chiều rộng vùng hiển thị mà app đang có**, qualifier theo `w<N>dp` phù hợp hơn để chọn resource.

Ví dụ:

~~~text
res/
  values/dimens.xml
  values-w600dp/dimens.xml
  values-w840dp/dimens.xml
~~~

Nếu hệ thống phân loại chiều rộng khả dụng đạt 720 dp, `values-w600dp/` là ứng viên phù hợp nhất trong ba thư mục trên; khi chiều rộng giảm xuống 500 dp, Android trở về giá trị mặc định. Khi đạt ít nhất 840 dp, bản `w840dp` có thể được chọn.

Lưu ý rằng giá trị chiều rộng mà hệ thống dùng để giải quyết resource được phản ánh qua cấu hình Android; đừng tự suy ra nó luôn đúng bằng tổng số pixel của màn hình hoặc một phép chia tùy ý từ screenshot.

### 6.3. Vì sao `-land` không thay thế được thiết kế thích ứng?

~~~text
res/layout/activity_main.xml
res/layout-land/activity_main.xml
~~~

Với giao diện XML, hai bố cục trên có thể phục vụ hai hướng màn hình. Nhưng màn hình ngang của điện thoại hẹp về chiều cao có thể khác xa cửa sổ ngang của máy tính bảng. Trên thiết bị gập hoặc trong chế độ chia đôi màn hình, chỉ dựa vào `land`/`port` thường không thể hiện đủ không gian thực tế.

Với **Jetpack Compose**, bố cục được khai báo bằng Composable nên thư mục `layout-land/` không tự thay đổi cây Composable. Hãy chọn cấu trúc màn hình dựa trên kích thước cửa sổ thực tế bằng API bố cục thích ứng (ví dụ window size classes), rồi dùng resource qualifier cho những biến thể tài nguyên thích hợp.

> **Quy tắc thực hành:** dùng `sw` khi biến thể phụ thuộc đặc tính kích thước tổng quát; dùng `w` hoặc phép đo cửa sổ trực tiếp khi yêu cầu phụ thuộc chiều rộng hiện tại; dùng mã Compose thích ứng khi cần thay đổi cấu trúc toàn màn hình.

## 7. Chọn theo chế độ sáng/tối: `night`

Ứng dụng có thể dùng cùng nội dung với màu nền và hình ảnh khác nhau giữa hai chế độ.

~~~xml
<!-- res/values/colors.xml -->
<resources>
    <color name="learning_surface">#FFFFFFFF</color>
    <color name="learning_on_surface">#FF171717</color>
</resources>
~~~

~~~xml
<!-- res/values-night/colors.xml -->
<resources>
    <color name="learning_surface">#FF121212</color>
    <color name="learning_on_surface">#FFF2F2F2</color>
</resources>
~~~

Trong Compose, `colorResource(R.color.learning_surface)` có thể lấy màu phù hợp. Nếu dự án dùng **Material 3**, thông thường nên ưu tiên `MaterialTheme.colorScheme` để giao diện có bộ màu nhất quán, đồng thời cân nhắc màu động của hệ thống theo phiên bản Android và lựa chọn thiết kế của sản phẩm. Màu trong XML vẫn hữu ích cho thành phần chưa dùng MaterialTheme hoặc những tài nguyên XML được Android tải trực tiếp.

### 7.1. Chọn minh họa phù hợp với nền

~~~text
res/
  drawable/empty_lessons.xml
  drawable-night/empty_lessons.xml
~~~

Hai file cùng tên có thể chứa hình minh họa khác nhau về màu, độ tương phản hoặc chi tiết. Kotlin vẫn dùng:

~~~kotlin
Image(
    painter = painterResource(R.drawable.empty_lessons),
    contentDescription = stringResource(R.string.empty_lessons_description)
)
~~~

Đối với hình có ý nghĩa nội dung, luôn cung cấp `contentDescription` phù hợp hoặc đưa `null` nếu đó là ảnh hoàn toàn trang trí và thông tin đã được trình bày bằng chữ.

### 7.2. Chọn giữa qualifier và logic Compose

- **Dùng `drawable-night/`** khi chính *tệp hình* cần có biến thể phù hợp nền tối.
- **Dùng `values-night/`** khi một giá trị XML cần thay đổi theo giao diện.
- **Dùng `isSystemInDarkTheme()` hoặc trạng thái theme của ứng dụng** khi Compose phải thay đổi thành phần giao diện hoặc phối màu theo logic của UI.

Khi ứng dụng có bộ chọn theme riêng (“sáng”, “tối”, “theo hệ thống”), cần thiết kế cách điều khiển theme thống nhất. Đừng mặc định rằng mọi màn hình đang ở theme tối thì mọi resource tự động mang qualifier `-night` nếu cấu hình UI mode chưa được cập nhật tương ứng.

## 8. Chọn theo mật độ: `mdpi`, `hdpi`, `xhdpi`...

Hình bitmap chứa số pixel cố định. Trên màn hình có mật độ cao, cùng kích thước **dp** cần nhiều pixel hơn để giữ độ sắc nét. Android hỗ trợ các bucket mật độ tài nguyên thường gặp:

| Qualifier | Tỉ lệ quy chiếu so với `mdpi` | Ví dụ cho ảnh hiển thị 48 dp |
|---|---:|---:|
| `mdpi` | 1× | 48 × 48 px |
| `hdpi` | 1,5× | 72 × 72 px |
| `xhdpi` | 2× | 96 × 96 px |
| `xxhdpi` | 3× | 144 × 144 px |
| `xxxhdpi` | 4× | 192 × 192 px |

Các số minh họa cho cùng một hình vuông logic 48 dp. Không có nghĩa mọi ảnh trong ứng dụng đều phải cung cấp đủ năm bản bitmap. Android có thể lựa chọn bucket phù hợp và co giãn ảnh khi thiếu bản đúng mật độ; tuy nhiên việc co giãn có thể ảnh hưởng độ sắc nét hoặc bộ nhớ.

### 8.1. Khi nào dùng `anydpi` và `nodpi`?

Hai qualifier này **không đồng nghĩa**.

- `drawable-anydpi/`: tài nguyên phù hợp với mọi mật độ; thường được sử dụng cho các drawable không cần bitmap riêng theo bucket, như vector drawable. `anydpi` vẫn là một qualifier được Android hiểu trong thuật toán chọn tài nguyên.
- `drawable-nodpi/`: yêu cầu Android **không tự nhân tỉ lệ** tài nguyên theo density khi nạp. Hữu ích trong một số trường hợp ảnh cần được xử lý kích thước bởi logic hiển thị hoặc hệ thống khác; phải kiểm tra cách ảnh được đo và vẽ thực tế.

Ví dụ:

~~~text
res/
  drawable-anydpi/ic_download.xml
  drawable-hdpi/course_cover.webp
  drawable-xhdpi/course_cover.webp
  drawable-xxhdpi/course_cover.webp
  drawable-nodpi/large_background.webp
~~~

Với icon đơn giản, vector drawable thường giảm số tệp và giữ hình sắc nét. Với ảnh chụp có nhiều chi tiết, bitmap hoặc ảnh từ mạng là lựa chọn tự nhiên; phải chú ý kích thước nạp vào bộ nhớ. Việc đặt ảnh kích thước rất lớn vào `nodpi` không tự giải quyết vấn đề tiêu thụ RAM.

### 8.2. Đừng nhầm `dp`, `sp` và `px`

- `dp`: dùng cho kích thước và khoảng cách UI.
- `sp`: dùng cho cỡ chữ, có tính đến lựa chọn tỉ lệ chữ của người dùng.
- `px`: số pixel thực tế, thường liên quan xử lý bitmap và API đồ họa.

Qualifiers về density hỗ trợ chọn ảnh nguồn, **không thay thế** cách thiết kế bằng dp/sp. Không nên cố định kích thước Text bằng pixel vật lý chỉ vì đã cung cấp bitmap theo từng mật độ.

## 9. Chọn theo phiên bản API: `-v<N>`

Qualifier `v<N>` chỉ định mức API tối thiểu mà biến thể tài nguyên được dành cho. Ví dụ:

~~~text
res/
  values/colors.xml
  values-v31/colors.xml
~~~

Thiết bị trước API 31 không đủ điều kiện sử dụng tài nguyên `values-v31/`. Thiết bị chạy API 31 trở lên có thể chọn biến thể đó khi các qualifier khác và quy tắc so khớp cho phép.

Trường hợp sử dụng:

- Một biến thể XML dùng thuộc tính hoặc kiểu tài nguyên có hỗ trợ từ một API nhất định.
- Một tài nguyên đặc thù cho tính năng Android mới mà dự án có cách triển khai dự phòng.
- Khai báo màu/theme khác nhau theo API khi đã hiểu rõ tính tương thích.

### 9.1. Khai báo phiên bản cao không làm thay đổi `minSdk`

Trong Gradle, `minSdk` xác định hệ điều hành thấp nhất ứng dụng hỗ trợ. Đặt file trong `values-v31/` **không nâng `minSdk`**; file đó chỉ là một biến thể của resource.

Nếu phần mềm hỗ trợ API 26 nhưng một resource chỉ có trong `values-v31/`, các máy API 26–30 vẫn cần giá trị tương đương ở thư mục mặc định (hoặc một thư mục tương thích). Nếu không, việc tham chiếu resource đó có thể thất bại khi chạy.

### 9.2. Tránh phát sinh qualifier phiên bản không cần thiết

Không đặt toàn bộ `strings.xml` hoặc `dimens.xml` vào `values-v31/` chỉ vì dự án đang biên dịch bằng `compileSdk` cao. `compileSdk` quyết định các API có thể tham chiếu khi biên dịch; qualifier `v<N>` lại ảnh hưởng việc chọn tài nguyên **trên thiết bị đang chạy**. Hai khái niệm có tác dụng khác nhau.

## 10. Quy tắc đặt tên và kết hợp qualifier

Android yêu cầu qualifier xuất hiện theo **thứ tự được quy định**. Khi kết hợp các điều kiện, hãy viết:

~~~text
res/values-vi-night/
res/values-sw600dp-night/
res/values-vi-sw600dp-night/
res/drawable-night-xxhdpi/
res/mipmap-anydpi-v26/
~~~

Không tự đảo tùy ý thành:

~~~text
res/values-night-vi/            # Sai thứ tự
res/values-night-sw600dp/       # Sai thứ tự
res/drawable-xxhdpi-night/      # Sai thứ tự
~~~

Ví dụ `mipmap-anydpi-v26/` thường gặp khi chuẩn bị adaptive launcher icon cho những phiên bản có hỗ trợ; đồng thời dự án vẫn có thể cần icon dự phòng phù hợp với các phiên bản Android cũ trong phạm vi hỗ trợ.

**Quy ước quan trọng:**

1. Qualifier có cú pháp rõ ràng: `sw600dp`, không phải `sw600`; `vi-rVN` theo cách đặt tên vùng cũ hoặc `b+...` theo BCP 47.
2. Những qualifier không liên quan không nên gộp vào cùng tên thư mục; số tổ hợp sẽ tăng rất nhanh và khó bảo trì.
3. Không tự tạo qualifier theo hãng hoặc model thiết bị. Nếu một dòng máy cần xử lý đặc thù vì lỗi nền tảng, đó là quyết định tương thích riêng, không phải một resource qualifier chuẩn.
4. Mỗi biến thể của cùng loại/định danh phải có kiểu tài nguyên hợp lệ. Tránh đổi `page_padding` từ `dimen` thành một kiểu không tương thích giữa các thư mục.
5. Có thể chia `values/` thành nhiều tệp XML để dễ quản lý; hệ thống tập hợp các định danh trong đó, **không bắt buộc tên tệp giống nhau** giữa các qualifier. Tuy nhiên tên resource được mã Kotlin tham chiếu phải nhất quán.

## 11. Kết hợp resource qualifier với Jetpack Compose

Một ứng dụng Compose vẫn dùng tài nguyên Android bình thường. Resource qualifier giúp Android chọn **giá trị**; Compose quyết định **cách sắp xếp UI**.

Giả sử dự án có:

~~~xml
<!-- res/values/dimens.xml -->
<resources>
    <dimen name="page_padding">16dp</dimen>
    <dimen name="content_max_width">560dp</dimen>
</resources>
~~~

~~~xml
<!-- res/values-w600dp/dimens.xml -->
<resources>
    <dimen name="page_padding">24dp</dimen>
    <dimen name="content_max_width">720dp</dimen>
</resources>
~~~

và đã có hai tài nguyên chuỗi `lessons_title`, `lesson_count` như mục 5.

Composable có thể lấy các giá trị này trực tiếp:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.dimensionResource
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource

@Composable
fun LessonsSummary(lessonCount: Int) {
    val pagePadding = dimensionResource(R.dimen.page_padding)
    val maxContentWidth = dimensionResource(R.dimen.content_max_width)

    Column(
        modifier = Modifier
            .widthIn(max = maxContentWidth)
            .fillMaxWidth()
            .padding(pagePadding)
    ) {
        Text(
            text = stringResource(R.string.lessons_title),
            style = MaterialTheme.typography.headlineSmall
        )
        Text(
            text = pluralStringResource(
                R.plurals.lesson_count,
                lessonCount,
                lessonCount
            )
        )
    }
}
~~~

`R` phải được import từ package tài nguyên của module ứng dụng. Với thiết kế muốn giới hạn bề rộng và **căn giữa nội dung**, hãy đặt `LessonsSummary` trong một container có alignment phù hợp; riêng `widthIn` chỉ giới hạn kích thước chứ không tự căn giữa.

Khi cấu hình đủ điều kiện `w600dp`, Android có thể chọn `page_padding = 24dp` và `content_max_width = 720dp`. Khi cửa sổ hẹp, hai giá trị quay về mặc định. Compose cập nhật UI khi trạng thái và cấu hình được cung cấp lại, giúp cùng một Composable hoạt động ở nhiều kích thước.

### 11.1. Khi nào nên dùng window size class?

Nếu chỉ cần đổi **con số**, như padding, max width, kích thước khoảng cách, resource qualifier là lựa chọn gọn. Nếu cần đổi **cấu trúc**, ví dụ:

- Màn hình hẹp: danh sách bài học → mở màn hình chi tiết.
- Cửa sổ rộng: danh sách và nội dung bài hiện cạnh nhau.
- Thiết bị gập: tránh đặt thành phần quan trọng lên bản lề hoặc vùng gập.
- Đa cửa sổ: bố cục cần thay đổi khi người dùng kéo mép cửa sổ.

thì nên sử dụng cơ chế **adaptive layout** của Compose dựa trên không gian cửa sổ và các tính chất màn hình liên quan. Window size classes giúp phân loại kích thước khả dụng để chọn cấu trúc, còn qualifier như `w600dp` có thể hỗ trợ những giá trị tài nguyên song hành.

Không nên viết một cơ chế chọn UI bằng chiều rộng trong Kotlin rồi lại áp dụng breakpoint resource khác mà không thống nhất: giao diện có thể chuyển sang hai cột nhưng lề vẫn lấy từ nhóm cấu hình ngược lại.

### 11.2. ViewModel và thay đổi cấu hình

ViewModel không nên giữ một bản `String` đã dịch sẵn làm trạng thái nghiệp vụ dài hạn nếu người dùng có thể đổi locale. Thay vào đó:

~~~kotlin
sealed interface LessonsUiState {
    object Loading : LessonsUiState
    data class Content(val lessons: List<Lesson>) : LessonsUiState
    object Offline : LessonsUiState
}
~~~

ViewModel phát `UiState`; Compose dùng `stringResource()` để lấy thông điệp tương ứng khi vẽ lại. Điều này giúp:

- Trạng thái tải, dữ liệu Room và hàng đợi WorkManager không phụ thuộc ngôn ngữ hiển thị.
- Việc đổi giao diện sáng/tối không yêu cầu tải lại dữ liệu máy chủ.
- Những sự kiện thay đổi kích thước cửa sổ chủ yếu ảnh hưởng cách bố trí, không làm thay đổi bản ghi học tập.

Một số thay đổi cấu hình có thể khiến Activity được tạo lại. Hãy dùng cơ chế lưu/khôi phục trạng thái giao diện phù hợp, còn dữ liệu quan trọng cần lưu bền vững trong Room. Không dùng `android:configChanges` chỉ nhằm né xử lý qualifier mà chưa hiểu trách nhiệm cập nhật resource và UI.

## 12. Manifest, resource và khả năng phân phối

Tên chương là **Manifest và tài nguyên** vì manifest thường tham chiếu trực tiếp các resource đã khai báo:

~~~xml
<application
    android:label="@string/app_name"
    android:icon="@mipmap/ic_launcher"
    android:theme="@style/Theme.LearningPlatform">
    <!-- Các Activity và thành phần khác -->
</application>
~~~

Mỗi tham chiếu `@string/...`, `@mipmap/...`, `@style/...` cần được giải quyết thành resource hợp lệ trên các cấu hình Android mà ứng dụng hỗ trợ. Chẳng hạn, `app_name` có thể được dịch trong `values-vi/strings.xml`, còn launcher icon có thể có các biến thể mật độ và phiên bản API.

Cần phân biệt ba vấn đề:

| Thành phần | Quyết định | Không tự giải quyết |
|---|---|---|
| `AndroidManifest.xml` | Khai báo thành phần, quyền, tính năng phần cứng, nhãn/icon/theme, thuộc tính ứng dụng | Không tự tạo bản dịch hoặc giao diện thích ứng |
| Resource qualifier | Chọn biến thể tài nguyên theo cấu hình | Không tự bảo đảm tính năng phần cứng tồn tại hoặc quyền đã được cấp |
| Logic Kotlin/Compose | Quyết định luồng nghiệp vụ, quyền, trạng thái và bố cục động | Không thay thế resource bản địa hóa và fallback |

Ví dụ, `values-night/` không có quan hệ với việc camera được phép truy cập hay không. Thiết bị có màn hình lớn cũng không đồng nghĩa hỗ trợ NFC, có mạng hoặc đủ bộ nhớ để tải video. Các điều kiện phần cứng/quyền/tài nguyên vận hành phải được kiểm tra bằng API phù hợp trong mã ứng dụng.

Đối với phát hành qua Google Play, ngoài qualifier còn cần xem `minSdk`, `targetSdk`, các khai báo `uses-feature` và danh mục thiết bị tương thích. Resource qualifier chỉ là một phần trong chiến lược hỗ trợ thiết bị.

## 13. Quy trình lựa chọn qualifier cho một tính năng

Giả sử nhóm đang triển khai màn hình **Thư viện bài học** gồm tiêu đề, danh sách bài, biểu tượng trạng thái rỗng và nút tải tài liệu về máy.

~~~mermaid
flowchart TD
    A["Xác định phần tử cần biến đổi"] --> B{"Khác nội dung hay khác bố cục?"}
    B -- "Ngôn ngữ" --> C["values / values-vi"]
    B -- "Màu, hình theo theme" --> D["values-night / drawable-night"]
    B -- "Kích thước, khoảng cách" --> E{"Phụ thuộc chiều rộng cửa sổ?"}
    E -- "Có" --> F["values-w<N>dp hoặc kích thước window trong Compose"]
    E -- "Không, theo kích thước cấu hình" --> G["values-sw<N>dp"]
    B -- "Đổi cấu trúc màn hình" --> H["Compose adaptive layout"]
    B -- "Chất lượng bitmap" --> I["drawable theo density hoặc vector"]
    C --> J["Bảo đảm fallback mặc định"]
    D --> J
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Kiểm thử biến đổi cấu hình thực tế"]
~~~

Cách làm có thể chia thành sáu bước:

1. **Xác định tài nguyên hoặc thành phần cần biến đổi.** Ví dụ chuỗi tên bài, khoảng cách thẻ bài, icon hoặc cấu trúc một/hai cột.
2. **Xác định yếu tố gây khác biệt.** Đó là locale, night mode, density, chiều rộng hiện tại hay điều kiện nghiệp vụ? Chỉ yếu tố thuộc hệ resource configuration mới phù hợp với qualifier.
3. **Chọn qualifier tối thiểu.** Một bộ `values-w600dp/` thường dễ bảo trì hơn nhiều biến thể `values-vi-sw600dp-night-v31/` nếu chỉ cần đổi padding.
4. **Tạo tài nguyên nền.** Kiểm tra mọi định danh được tham chiếu có biến thể cho những máy không đáp ứng qualifier.
5. **Dùng cùng resource ID trong Kotlin/Compose hoặc XML.** Không viết tên thư mục vào logic nghiệp vụ; để Android chọn giá trị.
6. **Kiểm thử cấu hình và fallback.** Xoay màn hình, chia đôi cửa sổ, đổi locale/night mode, thử API thấp nhất và màn hình có mật độ khác nhau.

### 13.1. Ma trận quyết định cho Thư viện bài học

| Thành phần | Cấu hình ảnh hưởng | Quyết định | Lý do |
|---|---|---|---|
| Tiêu đề màn hình | Ngôn ngữ | `values/strings.xml` + `values-vi/strings.xml` | Cùng ID, được dịch theo locale |
| Số lượng bài | Ngôn ngữ + số đếm | `plurals` theo ngôn ngữ | Ngữ pháp số nhiều phụ thuộc locale |
| Khoảng cách hai bên | Available width | `values/dimens.xml` + `values-w600dp/dimens.xml` | Dễ thay đổi khi vùng app rộng/hẹp |
| Một hoặc hai cột nội dung | Kích thước cửa sổ | Adaptive layout trong Compose | Thay đổi cấu trúc thay vì chỉ thay giá trị |
| Màu nền | Dark/light theme | MaterialTheme và/hoặc `values-night` | Giữ độ tương phản phù hợp |
| Hình trạng thái rỗng | Light/dark theme | `drawable/` + `drawable-night/` | Dùng hình phù hợp màu nền |
| Bitmap ảnh bài học | Mật độ hoặc kích thước nạp | Vector/bitmap theo density, tải ảnh theo kích thước hiển thị | Cân bằng độ nét và RAM |
| XML chỉ dùng từ API mới | Phiên bản Android | `-v<N>` + resource fallback | Không áp dụng thuộc tính mới trên API cũ |

## 14. Kiểm thử chọn tài nguyên trên thiết bị và công cụ

Resource qualifier là cơ chế chọn tự động; lỗi thường lộ ra **khi cấu hình khác với máy lập trình viên**. Vì vậy kiểm thử phải bao gồm cả thay đổi cấu hình, không chỉ chạy một emulator.

| Trường hợp | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| Locale mặc định không có bản dịch riêng | Chọn ngôn ngữ không nằm trong các bản dịch có sẵn | Ứng dụng dùng chuỗi mặc định; không thiếu resource |
| Tiếng Việt | Đổi locale thiết bị/ứng dụng sang tiếng Việt | `values-vi` được chọn; placeholder và plurals hiển thị đúng |
| Văn bản dài | Tăng font scale, thử bản dịch dài | Không cắt nội dung quan trọng; bố cục còn sử dụng được |
| Sáng và tối | Đổi system dark mode hoặc theme ứng dụng | Màu và hình ảnh đúng, độ tương phản đủ đọc |
| Cửa sổ hẹp | Mở app trong cửa sổ nhỏ/đa cửa sổ | Tài nguyên `w<N>dp` chọn đúng ngưỡng; UI không tràn |
| Cửa sổ rộng | Mở toàn màn hình trên tablet/thiết bị gập | Padding, max width và bố cục phù hợp không gian |
| Xoay thiết bị | Chuyển dọc ↔ ngang | Không mất trạng thái học tập; resource được tính lại khi cần |
| Density khác nhau | So sánh emulator hoặc máy có các mật độ khác nhau | Bitmap đủ sắc nét, không phóng to bất thường |
| API thấp nhất | Chạy ở `minSdk` | Không tham chiếu resource chỉ tồn tại trong `-v<N>` mới |
| API mới | Chạy với phiên bản Android mới | Resource chuyên biệt được chọn khi phù hợp, không phá fallback |

### 14.1. Dùng Compose Preview để xem trước

Có thể tạo các bản xem trước với ngôn ngữ, UI mode và kích thước giả lập:

~~~kotlin
import android.content.res.Configuration
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview

@Preview(
    name = "Vietnamese - light",
    locale = "vi",
    widthDp = 393,
    heightDp = 820
)
@Preview(
    name = "Vietnamese - night",
    locale = "vi",
    uiMode = Configuration.UI_MODE_NIGHT_YES,
    widthDp = 393,
    heightDp = 820
)
@Composable
fun LessonsSummaryPreview() {
    LessonsSummary(lessonCount = 5)
}
~~~

Các `@Preview` giúp xem nhanh nhiều tổ hợp, nhưng **không thay thế** kiểm thử trên emulator hoặc máy thật: việc Preview đặt `widthDp` không nên bị đồng nhất với mọi thuộc tính cấu hình như smallest width trên thiết bị thật; quyền, vòng đời Activity, đa cửa sổ và hành vi nền cần được thử khi chạy ứng dụng.

### 14.2. Xác nhận resource thực tế được dùng

Nếu giao diện dùng sai hình hoặc kích thước:

1. Kiểm tra chính xác đường dẫn thư mục, qualifier và thứ tự các qualifier.
2. Xác nhận cùng resource ID đã có các biến thể đúng loại và có fallback.
3. Xác định cấu hình thực tế của ứng dụng ở thời điểm kiểm tra; đừng suy từ tên máy.
4. Kiểm tra xem Kotlin/Compose có đang đọc đúng ID không; một kích thước hard-code trong Composable sẽ không thay đổi theo `dimen`.
5. Thay đổi từng yếu tố một: locale, night, chiều rộng, density, API. Việc đổi nhiều yếu tố đồng thời dễ làm khó xác định nguyên nhân.
6. Nếu ứng dụng giữ `Context`/`Resources` hoặc chuỗi đã resolve quá lâu, xem lại lifecycle và cách UI cập nhật khi cấu hình thay đổi.

Trong Android Studio, có thể dùng Layout Inspector, Preview và các thiết bị ảo cấu hình khác nhau để quan sát UI. Với ảnh và hiệu năng, đo bộ nhớ cùng thời gian tải ảnh trên thiết bị thật thay vì chỉ đánh giá bằng mắt.

## 15. Lỗi thường gặp

### Dùng độ phân giải pixel để phân loại điện thoại và máy tính bảng

Thiết bị 1080 px có thể có chiều rộng dp khác hoàn toàn so với giả định vì mật độ hiển thị. Dùng qualifier hợp lệ như `w600dp`/`sw600dp` hoặc kích thước cửa sổ của Compose.

### Chỉ tạo resource trong thư mục có qualifier

Nếu `R.string.lessons_title` chỉ có trong `values-vi/`, thiết bị có locale khác có thể thiếu giá trị. Luôn kiểm tra resource nền cho các cấu hình còn lại.

### Cho rằng thư mục có nhiều qualifier chắc chắn được ưu tiên

Android dùng quy tắc so khớp theo thứ tự ưu tiên, không tính “điểm cộng” bằng số dấu gạch nối. Nếu cần điều kiện kết hợp thật sự, hãy tổ chức biến thể và thử trên cấu hình thực tế.

### Tưởng Compose tự lấy bố cục từ `layout-sw600dp/`

Các thư mục `layout-...` chứa bố cục XML. Composable được viết bằng Kotlin không tự đổi cấu trúc theo file XML đó. Dùng Compose adaptive layout cho thay đổi thành phần và resource dimen cho thay đổi số đo.

### Cố sử dụng `land` để giải quyết mọi vấn đề màn hình lớn

Hướng ngang không có nghĩa vùng ứng dụng đủ rộng để đặt hai cột. Với thiết bị gập/đa cửa sổ, đo kích thước cửa sổ khả dụng và dùng chiến lược thích ứng.

### Dùng `nodpi` vì muốn ảnh luôn sắc nét

`nodpi` không yêu cầu Android tự scale theo density; nó không tự làm bitmap có độ phân giải cao hơn. Cần chọn kích thước ảnh nguồn, cách nạp ảnh và cách hiển thị phù hợp.

### Chỉ kiểm tra UI sáng

Một biểu tượng màu tối trên nền tối có thể trở nên gần như vô hình. Kiểm tra mode tối, tương phản, trạng thái disabled/error và nội dung động cùng thiết kế theme.

### Dùng `-v<N>` nhưng quên `minSdk`

Thiết bị cũ không được chọn biến thể API mới và cần một resource fallback. Hãy chạy thiết bị ở mức API thấp nhất mà ứng dụng công bố hỗ trợ.

### Trộn trách nhiệm resource và nghiệp vụ

Qualifier không kiểm tra quyền camera, trạng thái mạng, đồng bộ WorkManager hay kết quả Room. Những điều kiện này phải có xử lý rõ trong ViewModel, repository, Worker và API Android tương ứng.

## 16. Bài thực hành tự kiểm tra

**Bối cảnh.** Bạn xây dựng màn hình **Bài học đã tải** cho ứng dụng Android bằng Kotlin và Jetpack Compose. Sản phẩm có giao diện tiếng Việt và mặc định tiếng Anh, hỗ trợ dark mode, có thể mở ở một cửa sổ rộng 420 dp hoặc 900 dp. Khi cửa sổ đủ rộng, nhóm thiết kế muốn nội dung không quá trải dài. Ảnh minh họa trạng thái trống có phiên bản sáng/tối. Danh sách bài học lưu bằng Room, tác vụ tải nội dung chạy bằng WorkManager khi cần.

**Yêu cầu:**

1. Đề xuất cấu trúc thư mục `res/` tối thiểu chứa chuỗi tiếng Việt, chuỗi mặc định, dimen khoảng cách, dimen thay thế ở vùng rộng và hai hình trạng thái trống theo theme.
2. Giải thích khi nào bạn chọn `values-w600dp/` thay cho `values-sw600dp/`. Có nên dùng `layout-land/` để quyết định giao diện một/hai cột trong Compose không?
3. Khai báo `page_padding` bằng 16 dp ở mặc định và 24 dp khi available width từ 600 dp.
4. Viết Composable sử dụng `dimensionResource()` và `stringResource()` mà không hard-code tiếng Việt.
5. Nêu một kế hoạch kiểm thử có trường hợp: tiếng Việt, dark mode, thay đổi chiều rộng cửa sổ, API thấp nhất, font scale lớn.
6. Giải thích vì sao thay đổi locale hoặc dark mode không nên xóa trạng thái “đã tải” trong Room hoặc tự ý đánh dấu WorkManager là hoàn thành.

### Gợi ý tự đối chiếu

Một cấu trúc hợp lý:

~~~text
res/
  values/
    strings.xml
    dimens.xml
  values-vi/
    strings.xml
  values-w600dp/
    dimens.xml
  drawable/
    empty_downloads.xml
  drawable-night/
    empty_downloads.xml
~~~

Các kích thước:

~~~xml
<!-- res/values/dimens.xml -->
<resources>
    <dimen name="page_padding">16dp</dimen>
</resources>
~~~

~~~xml
<!-- res/values-w600dp/dimens.xml -->
<resources>
    <dimen name="page_padding">24dp</dimen>
</resources>
~~~

Nếu dự án cần thay đổi hai cột, có thể kết hợp window size classes/khả năng cửa sổ trong Compose, còn `w600dp` hỗ trợ các số đo phụ thuộc chiều rộng hiện tại. Resource vẫn là phần trình bày; Room bảo quản dữ liệu, WorkManager giải quyết công việc đồng bộ/tải tài nguyên theo điều kiện chạy nền. Đổi ngôn ngữ hoặc dark mode không phải một sự kiện nghiệp vụ chứng minh việc tải dữ liệu hoàn tất hay thất bại.

**Câu hỏi mở rộng.** Trường hợp bản tiếng Việt cần màu nhấn hoàn toàn khác ở dark mode: bạn sẽ chọn `values-vi-night/` hay chuyển sang một hệ màu theme được điều khiển từ logic ứng dụng? Hãy nêu ưu nhược điểm, chi phí duy trì và cách kiểm thử lựa chọn.

## 17. Tài liệu tham khảo

- [Android Developers — App resources overview](https://developer.android.com/guide/topics/resources/overview): loại resource, tham chiếu qua `R` và cơ chế Android quản lý tài nguyên.
- [Android Developers — Providing resources](https://developer.android.com/guide/topics/resources/providing-resources): cú pháp, thứ tự qualifier, lựa chọn tài nguyên thay thế và ví dụ.
- [Android Developers — Localize your app](https://developer.android.com/guide/topics/resources/localization): bản địa hóa và fallback chuỗi.
- [Android Developers — Access resources in Compose](https://developer.android.com/develop/ui/compose/resources): dùng string, plural, dimension và drawable trong Compose.
- [Android Developers — Build adaptive apps with Compose](https://developer.android.com/develop/ui/compose/layouts/adaptive): tư duy thiết kế thích ứng với nhiều kích thước cửa sổ.
- [Android Developers — Support different pixel densities](https://developer.android.com/training/multiscreen/screendensities): dp, px, bitmap và mật độ màn hình.
- [Android Developers — Dark theme](https://developer.android.com/develop/ui/views/theming/darktheme): tài nguyên và giao diện cho chế độ tối.
- [Android Developers — App manifest overview](https://developer.android.com/guide/topics/manifest/manifest-intro): các thành phần cấu hình ứng dụng và tham chiếu tài nguyên từ manifest.

**Ghi nhớ:** chọn qualifier theo **điều kiện thực sự làm tài nguyên thay đổi**, dùng ít biến thể cần thiết, luôn chuẩn bị fallback và thử trên những cấu hình mà ứng dụng tuyên bố hỗ trợ. Với ứng dụng Kotlin và Jetpack Compose, để Android chọn chuỗi, màu, kích thước và hình phù hợp; đồng thời dùng bố cục thích ứng để xử lý những thay đổi về cấu trúc màn hình.
