# Tách chuỗi, kích thước, màu và hình ảnh khỏi mã giao diện Android

## Mục tiêu học tập

Khi xây dựng ứng dụng **Android bằng Kotlin và Jetpack Compose**, một màn hình thường chứa nhiều dữ liệu về cách trình bày: tiêu đề và thông báo, khoảng cách và kích thước, màu thương hiệu, ảnh và biểu tượng. Nếu ghi tất cả trực tiếp vào từng hàm **@Composable**, việc dịch ngôn ngữ, hỗ trợ giao diện tối, đổi nhận diện thương hiệu hoặc tái sử dụng thiết kế sẽ trở nên khó khăn.

Bài học thuộc chương **Manifest và tài nguyên** hướng dẫn chuyển các giá trị ấy thành **Android resources** và **design tokens** được quản lý tập trung. Sau bài học, bạn có thể:

- Chỉ ra sự khác nhau giữa **chuỗi giao diện** và dữ liệu nghiệp vụ.
- Khai báo, truy cập và bản địa hóa **strings**, **plurals** trong Jetpack Compose.
- Quản lý khoảng cách, kích thước hình ảnh bằng **dimen**, đồng thời phân biệt **dp** và **sp**.
- Tách bảng màu khỏi từng màn hình và sử dụng **MaterialTheme.colorScheme** cho các vai trò màu.
- Chọn **vector drawable**, bitmap, icon launcher và cách hiển thị ảnh phù hợp.
- Nhận biết vai trò của **AndroidManifest.xml** khi tham chiếu tài nguyên ứng dụng.
- Kiểm tra màn hình ở nhiều ngôn ngữ, kích thước chữ, chế độ sáng/tối và cấu hình thiết bị.

Ví dụ xuyên suốt là một ứng dụng lưu **bộ sưu tập ảnh ngoại tuyến**. Màn hình Compose hiển thị ảnh bìa, tên bộ sưu tập và số ảnh; dữ liệu danh sách có thể được ViewModel lấy từ Room, và tác vụ đồng bộ có thể được WorkManager thực hiện khi có kết nối.

## 1. Vì sao cần đưa giá trị ra khỏi mã giao diện?

Xét một giao diện viết trực tiếp các giá trị trình bày:

~~~kotlin
@Composable
fun GalleryCardBefore(count: Int) {
    Column(modifier = Modifier.padding(16.dp)) {
        Text(
            text = "Bộ sưu tập của tôi",
            color = Color(0xFF6750A4),
            fontSize = 22.sp
        )
        Spacer(modifier = Modifier.height(8.dp))
        Text(text = "Có " + count + " ảnh")
    }
}
~~~

Ví dụ này vẫn có thể hoạt động nhưng tạo ra nhiều vấn đề:

1. **Khó dịch:** chuỗi tiếng Việt nằm rải rác ở mã Compose; việc đổi ngôn ngữ phải sửa code.
2. **Sai ngữ pháp số lượng:** nối chuỗi thủ công không phù hợp mọi ngôn ngữ; số ít và số nhiều có thể khác nhau.
3. **Không nhất quán:** màn hình khác có thể dùng 15dp hoặc 18dp cho cùng một khoảng cách.
4. **Khó hỗ trợ Dark Mode:** mã màu cố định có thể làm văn bản thiếu tương phản trên nền tối.
5. **Khó đổi ảnh:** khi trực tiếp gắn đường dẫn hoặc trộn ảnh vào logic giao diện, khó hỗ trợ nhiều density và cấu hình thiết bị.
6. **Khó kiểm tra:** người đánh giá phải duyệt hàng chục Composable để biết màn hình đã dùng đúng thiết kế và ngôn ngữ chưa.

Đích đến là chia trách nhiệm:

| Loại giá trị | Đặt ở đâu? | Cách lấy trong Compose |
|---|---|---|
| Chuỗi văn bản giao diện | **res/values/strings.xml** và **values-\<locale\>** | **stringResource()** |
| Câu có biến số lượng và quy tắc số nhiều | **res/values/plurals.xml** và bản dịch | **pluralStringResource()** |
| Khoảng cách, chiều cao, bán kính dùng lại | **res/values/dimens.xml**, hoặc token Compose chung | **dimensionResource()** hoặc token thiết kế |
| Màu tĩnh dùng chung với Android Views | **res/values/colors.xml**, **values-night/colors.xml** | **colorResource()** |
| Màu theo ngữ nghĩa của Material 3 | **Color.kt/Theme.kt** hoặc adapter từ colors.xml | **MaterialTheme.colorScheme** |
| Ảnh, biểu tượng đóng gói cùng ứng dụng | **res/drawable/** và biến thể phù hợp | **painterResource()** |
| Icon ứng dụng trên launcher | **res/mipmap/**, thường kèm adaptive icon | Tham chiếu từ **AndroidManifest.xml** |

**Nguyên tắc:** giao diện sử dụng **khóa hoặc vai trò tài nguyên**, còn giá trị cụ thể được quản lý tập trung. Việc tách không có nghĩa mọi dữ liệu đều phải vào XML: tên bài viết do người dùng nhập, dữ liệu trả về từ API hoặc giá trị lưu trong Room vẫn thuộc mô hình dữ liệu ứng dụng.

## 2. Cơ chế tài nguyên Android và cấu trúc thư mục

Android đóng gói tài nguyên trong thư mục **src/main/res/**. Công cụ build tạo các mã định danh trong lớp **R** để truy cập tài nguyên theo tên. Ví dụ, tên **gallery_title** trong strings.xml tương ứng với **R.string.gallery_title** trong Kotlin.

Một cấu trúc minh họa:

~~~text
app/src/main/
  AndroidManifest.xml
  java/com/example/gallery/
    MainActivity.kt
    ui/
      GalleryScreen.kt
      theme/
        AppTheme.kt
  res/
    values/
      strings.xml
      plurals.xml
      dimens.xml
      colors.xml
    values-en/
      strings.xml
      plurals.xml
    values-night/
      colors.xml
    drawable/
      gallery_cover.webp
      ic_gallery.xml
    mipmap-anydpi-v26/
      ic_launcher.xml
~~~

Các thư mục **values-en** và **values-night** không tạo ra loại tài nguyên khác; chúng cung cấp **biến thể theo cấu hình** cho cùng tên tài nguyên. Android tự chọn biến thể thích hợp theo ngôn ngữ, chế độ tối và các bộ lọc tài nguyên khác.

Một vài nguyên tắc quản lý:

- Tên tài nguyên dùng chữ thường, chữ số và dấu gạch dưới, chẳng hạn **gallery_title**, **card_padding**, **brand_primary**. Giữ tên thể hiện mục đích thay vì giá trị hiện tại như **purple_6750a4** nếu tài nguyên thực sự mang vai trò thương hiệu.
- Khi tệp **values-en/strings.xml** chưa có một khóa, hệ thống có thể dùng khóa của thư mục **values/** làm dự phòng. Vì vậy, **values/** phải có giá trị mặc định hợp lệ.
- **namespace** của module ảnh hưởng đến lớp **R** sinh ra. **applicationId** xác định gói cài đặt; hai khái niệm có thể khác nhau.
- Không nên dựng tên tài nguyên bằng chuỗi rồi tra cứu động khi đã biết tài nguyên tại thời điểm biên dịch. Dùng trực tiếp **R.string...**, **R.dimen...** giúp trình biên dịch phát hiện nhiều lỗi sớm hơn.
- Tài nguyên đóng gói trong APK/AAB khác với tệp người dùng tạo ra trong lưu trữ nội bộ, cơ sở dữ liệu Room hay hình ảnh được tải từ mạng.

## 3. Tách chuỗi giao diện: strings.xml và stringResource

Tệp **res/values/strings.xml** (giả sử tiếng Việt là ngôn ngữ mặc định của ứng dụng ví dụ):

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">Thư viện ảnh</string>
    <string name="gallery_title">Bộ sưu tập của tôi</string>
    <string name="gallery_cover_description">Ảnh bìa bộ sưu tập</string>
    <string name="sync_action">Đồng bộ</string>
    <string name="welcome_message">Xin chào, %1$s!</string>
</resources>
~~~

Ở **res/values-en/strings.xml**, giữ **cùng tên khóa**, thay phần văn bản:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">Photo Library</string>
    <string name="gallery_title">My gallery</string>
    <string name="gallery_cover_description">Gallery cover image</string>
    <string name="sync_action">Sync</string>
    <string name="welcome_message">Hello, %1$s!</string>
</resources>
~~~

Đọc từ hàm Composable:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.material3.Text
import androidx.compose.ui.res.stringResource
import com.example.gallery.R

@Composable
fun GalleryHeading() {
    Text(text = stringResource(R.string.gallery_title))
}
~~~

**stringResource()** đọc tài nguyên ứng với cấu hình hiện tại của Compose, bao gồm ngôn ngữ. Khi cấu hình locale thay đổi và Activity/Compose áp dụng cấu hình đó, giao diện có thể tái tạo và hiển thị chuỗi mới.

### Chuỗi có tham số

Không nên tự nối tên người dùng vào câu nếu cấu trúc câu có thể thay đổi khi dịch. Dùng **placeholder có chỉ số**:

~~~kotlin
@Composable
fun WelcomeText(displayName: String) {
    Text(
        text = stringResource(
            R.string.welcome_message,
            displayName
        )
    )
}
~~~

Với **%1$s** là tham số String thứ nhất và **%2$d** là số nguyên thứ hai, người dịch có thể đổi trật tự tham số mà không phải đổi Kotlin. Mỗi bản dịch phải bảo toàn **kiểu tham số** và số tham chiếu cần thiết.

Ví dụ:

~~~xml
<string name="upload_progress">Đã tải %1$d trên %2$d ảnh</string>
~~~

~~~kotlin
Text(text = stringResource(R.string.upload_progress, uploaded, total))
~~~

Trong XML, các ký tự đặc biệt như **&** cần escape thành **&amp;**. Nội dung dùng ký tự nháy và định dạng phức tạp cũng cần tuân theo quy tắc Android string resource; tránh viết một định dạng mà người dịch không hiểu mục đích.

### Số ít và số nhiều: plurals.xml

Số lượng thường liên quan đến quy tắc ngữ pháp ngôn ngữ. Dùng **plurals** thay vì nối chuỗi hoặc kiểm tra thủ công **if (count == 1)** trong từng màn hình.

Tệp **res/values/plurals.xml** cho ví dụ tiếng Việt:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <plurals name="photo_count">
        <item quantity="other">%1$d ảnh</item>
    </plurals>
</resources>
~~~

Tệp **res/values-en/plurals.xml**:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <plurals name="photo_count">
        <item quantity="one">%1$d photo</item>
        <item quantity="other">%1$d photos</item>
    </plurals>
</resources>
~~~

Trong Compose:

~~~kotlin
import androidx.compose.ui.res.pluralStringResource

@Composable
fun PhotoCountText(count: Int) {
    Text(
        text = pluralStringResource(
            R.plurals.photo_count,
            count,
            count
        )
    )
}
~~~

**Đối số count đầu tiên** là số lượng dùng để **chọn dạng ngữ pháp**; **count thứ hai** là giá trị thay cho **%1$d** trong mẫu chuỗi. Hai đối số tuy giống nhau ở ví dụ này nhưng có **vai trò khác nhau**. Với tiếng Anh, kết quả mẫu là **1 photo** và **2 photos**; với tiếng Việt là **1 ảnh**, **2 ảnh**. Các ngôn ngữ khác có thể có nhiều dạng số lượng hơn; áp dụng quy tắc ngôn ngữ theo hệ thống thay vì suy ra từ tiếng Anh.

### Chuỗi nào nên ở ngoài resources?

Giá trị từ Room/API, tiêu đề do người dùng nhập và tên tệp không phải bản dịch của UI. Ví dụ **photo.title** là dữ liệu nghiệp vụ; không đổi nó thành **R.string.photo_title** chỉ vì nó xuất hiện trong một **Text**. Nếu ViewModel cần biểu diễn lỗi, có thể dùng trạng thái lỗi định danh như **NetworkUnavailable** rồi để UI ánh xạ sang **stringResource(R.string.error_network)**, thay vì truyền một câu tiếng Việt đã cố định từ tầng dữ liệu.

## 4. Tách kích thước: dimen, dp, sp và thiết kế thích ứng

Để giữ nhất quán về khoảng cách, tạo **res/values/dimens.xml**:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <dimen name="space_small">8dp</dimen>
    <dimen name="space_medium">16dp</dimen>
    <dimen name="space_large">24dp</dimen>
    <dimen name="gallery_cover_height">180dp</dimen>
</resources>
~~~

Trong Compose, **dimensionResource()** cho giá trị **Dp**:

~~~kotlin
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.dimensionResource

@Composable
fun SpacedTitle() {
    val outerPadding = dimensionResource(R.dimen.space_medium)
    val itemGap = dimensionResource(R.dimen.space_small)

    androidx.compose.foundation.layout.Column(
        modifier = Modifier.padding(outerPadding)
    ) {
        Text(text = stringResource(R.string.gallery_title))
        Spacer(modifier = Modifier.height(itemGap))
        Text(text = stringResource(R.string.sync_action))
    }
}
~~~

**Phân biệt đơn vị:**

| Đơn vị | Ý nghĩa | Nên dùng cho |
|---|---|---|
| **dp** | Điểm ảnh độc lập mật độ; Android quy đổi theo density màn hình | Padding, khoảng cách, kích thước thành phần |
| **sp** | Đơn vị kích thước chữ có xét tỷ lệ phông chữ do người dùng thiết lập | Font size, cỡ chữ khi xác định typography |
| **px** | Pixel vật lý | Xử lý bitmap, thao tác ở mức thiết bị khi thật sự cần |

Trong **Jetpack Compose**, **dimensionResource() trả về Dp**, vì vậy dùng nó cho **khoảng cách và chiều dài tính bằng dp**. Nếu tạo một **dimen** theo **sp** cho Text trong Compose rồi đưa thẳng kết quả **dimensionResource** vào **fontSize**, kiểu dữ liệu không phù hợp: **Text.fontSize** yêu cầu **TextUnit**. Giải pháp thông thường là sử dụng **MaterialTheme.typography** hoặc một bộ typography Compose khai báo theo **sp**, chẳng hạn:

~~~kotlin
import androidx.compose.material3.MaterialTheme

Text(
    text = stringResource(R.string.gallery_title),
    style = MaterialTheme.typography.titleLarge
)
~~~

Typography trung tâm cũng giúp người dùng đổi cỡ chữ và giúp thiết kế thống nhất. Với màn hình dựa trên Android Views/XML, một giá trị **sp** trong dimens.xml có thể được tham chiếu bằng **@dimen/...**, nhưng điều đó không có nghĩa chuyển sang Compose bằng dimensionResource là cách tối ưu.

### Kích thước cố định không thay thế bố cục thích ứng

Tách **180dp** vào **gallery_cover_height** giúp thay đổi tập trung, nhưng không tự khiến màn hình thích ứng với điện thoại nhỏ, tablet hay cửa sổ chia đôi. Hãy ưu tiên **Modifier.fillMaxWidth()**, các giới hạn chiều rộng phù hợp và layout thích ứng; dùng dimen cho **các token thiết kế**, không để khóa cứng mọi kích thước.

Trong một design system Compose thuần, nhóm có thể định nghĩa **Spacing.small = 8.dp**, **Spacing.medium = 16.dp** trong một tệp token dùng chung, thay vì dimens.xml. Cả hai đều giúp tách giá trị khỏi màn hình. Nên thống nhất **một nguồn quản lý chính** để tránh cùng một khái niệm bị định nghĩa khác nhau ở Kotlin và XML.

## 5. Tách màu: colors.xml, MaterialTheme và Dark Mode

### Bảng màu dùng chung với tài nguyên Android

Đặt màu tĩnh trong **res/values/colors.xml**:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="brand_primary">#6750A4</color>
    <color name="app_surface">#FFFBFE</color>
    <color name="app_on_surface">#1C1B1F</color>
</resources>
~~~

Với giao diện tối, cung cấp **res/values-night/colors.xml** có các tên tương ứng:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="brand_primary">#D0BCFF</color>
    <color name="app_surface">#141218</color>
    <color name="app_on_surface">#E6E0E9</color>
</resources>
~~~

Các tên vẫn là **brand_primary**, **app_surface**, **app_on_surface**; Android chọn giá trị theo chế độ sáng/tối. Compose có thể đọc màu tĩnh:

~~~kotlin
import androidx.compose.ui.res.colorResource

@Composable
fun BrandLabel() {
    Text(
        text = stringResource(R.string.gallery_title),
        color = colorResource(R.color.brand_primary)
    )
}
~~~

Tuy nhiên, nếu mỗi Text tự gọi **colorResource(R.color.brand_primary)** thì giao diện đang dựa vào **màu thương hiệu** thay vì **vai trò màu**. Văn bản thường nên dùng **onSurface**, nút chính nên dùng **primary**, nền vùng nội dung nên dùng **surface**. Khi hệ thống màu thay đổi, các vai trò này dễ duy trì hơn.

### Dùng Material 3 ColorScheme làm lớp trừu tượng

Dưới đây là ví dụ xây dựng theme Compose từ bảng màu XML, đặt trong tệp **AppTheme.kt**:

~~~kotlin
package com.example.gallery.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.colorResource
import com.example.gallery.R

@Composable
fun GalleryTheme(content: @Composable () -> Unit) {
    val primary = colorResource(R.color.brand_primary)
    val surface = colorResource(R.color.app_surface)
    val onSurface = colorResource(R.color.app_on_surface)

    val scheme = if (isSystemInDarkTheme()) {
        darkColorScheme(
            primary = primary,
            surface = surface,
            onSurface = onSurface
        )
    } else {
        lightColorScheme(
            primary = primary,
            surface = surface,
            onSurface = onSurface
        )
    }

    MaterialTheme(
        colorScheme = scheme,
        content = content
    )
}
~~~

Trong màn hình, chỉ sử dụng vai trò:

~~~kotlin
Text(
    text = stringResource(R.string.gallery_title),
    style = MaterialTheme.typography.titleLarge,
    color = MaterialTheme.colorScheme.onSurface
)
~~~

Đây là **một cách minh họa** dùng chung bảng màu XML và Compose. Với dự án Compose hoàn toàn, cách phổ biến khác là khai báo **Color** trong **ui/theme/Color.kt**, tập hợp thành **lightColorScheme/darkColorScheme** trong **Theme.kt**; khi đó token màu vẫn được **tách khỏi mã từng màn hình**, dù không nằm trong XML. Tránh vừa duy trì Color.kt vừa duy trì colors.xml với cùng tên và giá trị nhưng không có quy trình đồng bộ.

**Chú ý:** ví dụ theme chỉ gán rõ **ba vai trò** để tập trung vào cơ chế. Theme sản phẩm thật cần đầy đủ màu **onPrimary**, **background**, **error**, **outline**, **surfaceVariant**... để bảo đảm các thành phần Material 3 có độ tương phản phù hợp. Những vai trò không truyền vào hàm color scheme sẽ lấy giá trị mặc định của Material 3.

### Màu là thông tin có ý nghĩa, không chỉ trang trí

- Không phụ thuộc **chỉ màu đỏ/xanh** để diễn đạt thất bại/thành công; kèm văn bản, icon hoặc ngữ nghĩa truy cập.
- Kiểm tra tương phản chữ và nền, nhất là ở Dark Mode.
- Không dùng mã màu cứng **Color(0xFFFF0000)** ngay trong mỗi Composable chỉ để biểu diễn lỗi; ưu tiên **MaterialTheme.colorScheme.error** và **onError**.
- Android 12 trở lên có khả năng **dynamic color** trên các thiết bị hỗ trợ. Nếu ứng dụng chọn dùng bảng màu động, xử lý lựa chọn đó ở **tầng theme** để các màn hình tiếp tục đọc đúng vai trò, không cần tự biết màu đến từ XML hay hệ thống.
- Một màu có thể thay đổi giữa sáng và tối; **brand_primary** không nhất thiết luôn có cùng mã hex.

## 6. Tách hình ảnh và biểu tượng vào drawable/mipmap

Hình ảnh được đóng gói cùng ứng dụng thường được đặt dưới **res/drawable/**; icon launcher đặt trong **res/mipmap/**. Ví dụ:

~~~text
res/
  drawable/
    gallery_cover.webp
    ic_gallery.xml
  drawable-night/
    gallery_cover.webp
  mipmap-anydpi-v26/
    ic_launcher.xml
  mipmap-hdpi/
    ic_launcher.png
  mipmap-xxhdpi/
    ic_launcher.png
~~~

Đây là **cấu trúc minh họa**: người học cần có tệp ảnh thực nếu muốn chạy ví dụ giao diện; bài học này không tạo sẵn nội dung ảnh. Android có thể dùng các bộ chọn **density**, **night** và các **resource qualifier** khác để chọn biến thể phù hợp.

### Chọn định dạng ảnh

| Trường hợp | Lựa chọn thường gặp | Lưu ý |
|---|---|---|
| Icon giao diện dạng hình học, cần nét ở nhiều mật độ | **Vector Drawable** XML | Dễ scale, phù hợp biểu tượng đơn giản; vector quá phức tạp có thể làm tăng chi phí vẽ |
| Ảnh chụp/ảnh bìa cố định | **WebP**, JPEG hoặc PNG | Cân nhắc chất lượng, kích thước và hỗ trợ nền trong suốt |
| Logo ứng dụng trên launcher | **Mipmap / Adaptive Icon** | Cấu hình bằng icon resource trong Manifest, không dùng ảnh nội dung làm icon |
| Ảnh từ máy chủ hoặc thư viện ảnh người dùng | URI/tệp dữ liệu + thư viện tải ảnh phù hợp | Không thể coi URL động là **R.drawable** được tạo sẵn khi build |
| Ảnh chỉ dùng để trang trí ở một chế độ màu | **drawable/** hoặc **drawable-night/** | Kiểm tra tương phản và tính nhất quán với theme |

Khi có nhiều bản bitmap theo mật độ, Android sử dụng các thư mục như **drawable-mdpi**, **drawable-hdpi**, **drawable-xhdpi**, **drawable-xxhdpi**. **drawable-nodpi** dành cho tài nguyên không muốn framework tự áp tỷ lệ theo mật độ. Không nên nhầm **drawable** với chỗ lưu dữ liệu ảnh do người dùng chụp: ảnh người dùng thuộc lưu trữ hoặc nguồn dữ liệu của ứng dụng, không sinh thành **R.drawable** trong lúc chạy.

### Hiển thị ảnh trong Compose

~~~kotlin
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.dimensionResource
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource

@Composable
fun GalleryCover() {
    Image(
        painter = painterResource(R.drawable.gallery_cover),
        contentDescription = stringResource(
            R.string.gallery_cover_description
        ),
        modifier = Modifier
            .fillMaxWidth()
            .height(dimensionResource(R.dimen.gallery_cover_height)),
        contentScale = ContentScale.Crop
    )
}
~~~

- **painterResource()** tải tài nguyên đồ họa đóng gói tương thích, chẳng hạn vector drawable hoặc bitmap tĩnh.
- **ContentScale.Crop** cho phép ảnh lấp đầy khung nhưng có thể cắt bớt vùng ảnh. Nếu cần thấy toàn bộ nội dung, cân nhắc **ContentScale.Fit**.
- **contentDescription** là chuỗi mô tả cho công nghệ hỗ trợ; ảnh có thông tin cần đọc nên có mô tả phù hợp và được dịch. Với ảnh **chỉ trang trí**, đặt **contentDescription = null**, thay vì lặp lại nội dung Text không cần thiết.
- Với ảnh rất lớn, ảnh động hoặc ảnh đến từ URL, sử dụng chiến lược tải, giải mã, cache thích hợp thay vì cố đưa mọi thứ vào **painterResource()**.

### Vector Drawable và launcher icon

Một vector drawable nằm tại **res/drawable/ic_gallery.xml** có thể có dạng:

~~~xml
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#6750A4"
        android:pathData="M4,4h16v16h-16z" />
</vector>
~~~

Đây chỉ là hình vuông minh họa một tài nguyên vector, không phải thiết kế icon hoàn chỉnh. Với icon cần đổi màu theo theme, Compose có thể áp **ColorFilter.tint(MaterialTheme.colorScheme.primary)** hoặc các icon/thiết kế theme-aware khác. Icon launcher thường cần xử lý riêng theo hướng dẫn **Adaptive Icon**; không thay biểu tượng launcher bằng một drawable tùy ý thiếu các lớp thích hợp.

## 7. AndroidManifest.xml tham chiếu tài nguyên như thế nào?

**Manifest** khai báo thông tin ứng dụng và các thành phần Android. Tài nguyên được dùng trong Manifest không phải một chuỗi Kotlin mà là cú pháp tham chiếu dạng **@type/name**:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application
        android:label="@string/app_name"
        android:icon="@mipmap/ic_launcher"
        android:theme="@style/Theme.Gallery">
        <!-- Các activity, service và thành phần cần thiết -->
    </application>
</manifest>
~~~

Trong ví dụ này:

- **@string/app_name** cho phép hệ thống dùng tên ứng dụng phù hợp ngôn ngữ.
- **@mipmap/ic_launcher** trỏ tới icon launcher được đóng gói.
- **@style/Theme.Gallery** là **Android theme resource**, nếu được khai báo trong dự án. Nó khác với hàm Compose **GalleryTheme()**. Cần cấu hình theme Android phù hợp cho Activity và trạng thái khởi tạo trước khi Compose vẽ giao diện.

Đoạn trên minh họa **các thuộc tính tham chiếu tài nguyên**, chưa phải Manifest đầy đủ để cài đặt. Khi tích hợp thực tế, dự án cần khai báo đúng Activity cùng các thuộc tính bắt buộc như **android:exported** theo cấu hình và mức target SDK hiện hành.

Cũng cần phân biệt: **định nghĩa một string/color trong resources không tự cấp permission, không tự thay đổi applicationId và không mở rộng sandbox**. Manifest và resource có nhiệm vụ khác nhau dù thường xuất hiện trong cùng phần cấu hình dự án.

## 8. Ví dụ hoàn chỉnh: màn hình GalleryCard dùng tài nguyên

Giả sử đã có các tệp XML và ảnh như các mục trên. Màn hình Compose sau chỉ truyền **số ảnh** dưới dạng dữ liệu:

~~~kotlin
package com.example.gallery.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.dimensionResource
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import com.example.gallery.R

@Composable
fun GalleryCard(
    photoCount: Int,
    modifier: Modifier = Modifier
) {
    val padding = dimensionResource(R.dimen.space_medium)
    val gap = dimensionResource(R.dimen.space_small)
    val imageHeight = dimensionResource(R.dimen.gallery_cover_height)

    Column(
        modifier = modifier
            .background(MaterialTheme.colorScheme.surface)
            .padding(padding)
    ) {
        Image(
            painter = painterResource(R.drawable.gallery_cover),
            contentDescription = stringResource(
                R.string.gallery_cover_description
            ),
            modifier = Modifier
                .fillMaxWidth()
                .height(imageHeight),
            contentScale = ContentScale.Crop
        )

        Spacer(modifier = Modifier.height(gap))

        Text(
            text = stringResource(R.string.gallery_title),
            style = MaterialTheme.typography.titleLarge,
            color = MaterialTheme.colorScheme.onSurface
        )

        Spacer(modifier = Modifier.height(gap))

        Text(
            text = pluralStringResource(
                R.plurals.photo_count,
                photoCount,
                photoCount
            ),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface
        )
    }
}
~~~

Sử dụng phía trên màn hình:

~~~kotlin
@Composable
fun GalleryScreen(photoCount: Int) {
    GalleryTheme {
        GalleryCard(
            photoCount = photoCount,
            modifier = Modifier.fillMaxWidth()
        )
    }
}
~~~

**Điều kiện tích hợp:** import hàm **GalleryTheme** từ package theme của dự án; tệp ảnh **gallery_cover.webp**, mọi khóa XML và theme cần tồn tại. Các ví dụ là đoạn mã hướng dẫn tổ chức giao diện, không phải dự án Android đã build và kiểm thử thiết bị.

**Kết quả mong đợi:**

| Cấu hình | Nội dung có thể nhìn thấy |
|---|---|
| Tiếng Việt, 1 ảnh | **Bộ sưu tập của tôi** và **1 ảnh** |
| Tiếng Việt, 3 ảnh | **Bộ sưu tập của tôi** và **3 ảnh** |
| Tiếng Anh, 1 ảnh | **My gallery** và **1 photo** |
| Tiếng Anh, 3 ảnh | **My gallery** và **3 photos** |
| Chế độ tối | Màu surface/onSurface/primary đổi theo theme mà không sửa GalleryCard |
| Mật độ màn hình khác | Kích thước dp được hệ thống quy đổi; ảnh được hiển thị theo khung và ContentScale |

Như vậy, **GalleryCard** không cần biết văn bản đang ở ngôn ngữ nào, màu đang thuộc theme nào hay số pixel vật lý tương ứng với 16dp. Nó chỉ biết **vai trò** của các tài nguyên.

## 9. Mối liên hệ với ViewModel, Room và WorkManager

Tách tài nguyên không đồng nghĩa đưa mọi thứ vào ViewModel. Trong kiến trúc Android dùng luồng dữ liệu một chiều, có thể phân chia như sau:

~~~mermaid
flowchart TD
    DB["Room / Repository<br/>dữ liệu ghi chú hoặc ảnh"] --> VM["ViewModel<br/>StateFlow / UiState"]
    WK["WorkManager<br/>trạng thái đồng bộ"] --> VM
    VM --> UI["Compose Screen<br/>hiển thị state"]
    STR["R.string / R.plurals<br/>ngôn ngữ hiện tại"] --> UI
    DIM["R.dimen<br/>khoảng cách"] --> UI
    IMG["R.drawable<br/>ảnh đóng gói"] --> UI
    THEME["MaterialTheme<br/>typography / colors"] --> UI
~~~

Một ví dụ UiState:

~~~kotlin
data class GalleryUiState(
    val photoCount: Int = 0,
    val syncing: Boolean = false
)
~~~

ViewModel có thể xuất **StateFlow<GalleryUiState>**. Giao diện đọc **photoCount** để hiển thị qua **pluralStringResource**, đồng thời đọc trạng thái **syncing** để chọn nhãn **@string/sync_action** hoặc **@string/sync_in_progress** (nếu khai báo). ViewModel chỉ cần quản lý **trạng thái và hành vi**, không phải tạo sẵn câu **"Đang đồng bộ..."** bằng ngôn ngữ cố định.

Đối với thông báo chạy nền (notification) tạo từ WorkManager, có thể cần **Context.getString()** hoặc **Resources.getString()** vì công việc đó không chạy trong Composable. Vẫn dùng **cùng khóa tài nguyên**, nhưng chọn API tương ứng với môi trường đang thực thi.

**Một ngoại lệ có chủ đích:** Nếu ViewModel phải đại diện cho một loại thông báo, có thể lưu mã trạng thái như **SyncFailed** thay vì lưu trực tiếp văn bản dịch. Điều này giúp khi người dùng đổi ngôn ngữ, UI tạo lại chuỗi phù hợp từ mã và tài nguyên.

## 10. Lộ trình chuyển một màn hình đang hardcode sang resources

Nếu một màn hình hiện có nhiều giá trị nằm trực tiếp trong code, có thể chuyển theo các bước:

1. **Kiểm kê chuỗi:** tìm tiêu đề, nút bấm, thông báo lỗi, nội dung mô tả ảnh và chuỗi có số đếm. Giữ dữ liệu đến từ người dùng/API ở tầng dữ liệu.
2. **Đặt tên tài nguyên:** chọn tên theo ý nghĩa như **gallery_title**, **save_action**, **sync_failed_message**. Định nghĩa bản mặc định ở **values/** trước.
3. **Đổi mã đọc chuỗi:** thay chuỗi cứng bằng **stringResource()**, chuyển câu có số lượng sang **plurals** hoặc chuỗi có tham số.
4. **Gom spacing và dimension:** xác định các khoảng cách dùng lặp lại; đưa vào dimens.xml hoặc design system thống nhất. Không biến mọi giá trị số thành token nếu nó chỉ là dữ liệu nghiệp vụ.
5. **Tách màu khỏi màn hình:** áp dụng role của **MaterialTheme.colorScheme** và cấu hình light/dark ở tầng theme.
6. **Đưa asset tĩnh vào drawable/mipmap:** đặt tên rõ ràng, cân nhắc density, độ phân giải, ảnh tối/sáng và nội dung mô tả.
7. **Thay tham chiếu trong Manifest:** ví dụ **android:label="@string/app_name"** và **android:icon="@mipmap/ic_launcher"**.
8. **Kiểm tra biến thể:** chạy màn hình ở các ngôn ngữ, dark mode, font scale và kích thước cửa sổ khác nhau.

Ví dụ một bản chuyển đổi ngắn:

| Trước | Sau | Lợi ích |
|---|---|---|
| **Text("Bộ sưu tập")** | **Text(stringResource(R.string.gallery_title))** | Dịch, quản lý văn bản tập trung |
| **Modifier.padding(16.dp)** ở nhiều màn hình | **Modifier.padding(dimensionResource(R.dimen.space_medium))** | Đồng nhất spacing |
| **Color(0xFF6750A4)** trong từng Text | **MaterialTheme.colorScheme.primary** hoặc **onSurface** theo vai trò | Dễ đổi theme, tránh tương phản sai |
| Đường dẫn hoặc ảnh cố định trộn trong code | **painterResource(R.drawable.gallery_cover)** | Tài nguyên có định danh do Android quản lý |
| **"Có " + count + " ảnh"** | **pluralStringResource(R.plurals.photo_count, count, count)** | Tôn trọng ngữ pháp số lượng theo locale |

## 11. Kiểm thử và các lỗi thường gặp

### Kiểm thử thủ công trên thiết bị/Emulator

Nên xác minh ít nhất các tình huống sau:

| Tình huống | Kiểm tra điều gì? |
|---|---|
| Ngôn ngữ tiếng Việt và tiếng Anh | Mọi nhãn, nút, thông báo, contentDescription được dịch đầy đủ; các tham số giữ đúng vị trí |
| Số lượng 0, 1, 2, 20 | Quy tắc plural trả chuỗi hợp lệ, không lộ dạng thô **%1$d** |
| Dark Mode | Nền/chữ/icon đủ tương phản, ảnh phù hợp nếu có biến thể |
| Font scale lớn | Văn bản không bị cắt, chồng lấn hoặc mất nút thao tác |
| Điện thoại nhỏ và tablet | Padding và ảnh thích ứng với chiều rộng; không dùng kích thước cố định vô lý |
| Mật độ màn hình khác nhau | Bitmap không mờ hoặc quá lớn; vector và launcher icon rõ |
| Trình đọc màn hình | Mô tả hình ảnh có ý nghĩa; ảnh trang trí không gây đọc lặp |

Có thể tạo **Compose Preview** cho các kích thước/locale/uiMode được hỗ trợ và viết **Compose UI test** kiểm tra văn bản hoặc thành phần quan trọng. Preview hữu ích để phát hiện bố cục, nhưng cần thử trên thiết bị/Emulator với cấu hình thật trước khi phát hành. Dự án Android được build cũng sẽ báo lỗi với nhiều **R.string** hoặc **R.drawable** không tồn tại.

### Lỗi 1: Đưa mọi số vào dimens.xml

Giá trị **photoCount = 17** là dữ liệu nghiệp vụ, không phải dimension. Chỉ những giá trị mang ý nghĩa **kích thước trình bày** mới là ứng viên cho dimen hoặc spacing token.

### Lỗi 2: Dùng dimen sp qua dimensionResource để đặt fontSize

Compose **Text.fontSize** yêu cầu **TextUnit**. **dimensionResource** trả về **Dp**. Ưu tiên typography Compose định nghĩa theo **sp**.

### Lỗi 3: Lạm dụng colorResource ở từng component

Một component phải biết **nó cần màu cho vai trò gì**. Gắn thẳng màu thương hiệu vào toàn bộ Text có thể làm sai tương phản ở theme khác. Dùng **onSurface**, **primary**, **error**, **onPrimary** theo vai trò.

### Lỗi 4: Tự dịch bằng if theo một biến ngôn ngữ

Ví dụ **if (language == "en") "Save" else "Lưu"** bỏ qua cơ chế fallback, định dạng và chọn locale. Nên sử dụng các khóa tài nguyên và để Android giải quyết cấu hình.

### Lỗi 5: Dùng chuỗi ghép thủ công cho số lượng

Ví dụ **"$count photos"** (minh họa cú pháp nội suy) không thể đáp ứng tất cả quy tắc số nhiều. Dùng **plurals** cho thông điệp phụ thuộc số lượng. Số lượng được truyền vào hàm chọn dạng **và** đối số định dạng nếu mẫu dùng placeholder.

### Lỗi 6: Quên contentDescription hoặc mô tả mọi ảnh như nhau

Một ảnh bìa có ý nghĩa cần mô tả được dịch đúng nội dung. Ảnh trang trí nên dùng **contentDescription = null**. Không dùng mọi ảnh với chung mô tả chung chung nếu nội dung từng ảnh khác nhau.

### Lỗi 7: Đưa dữ liệu từ mạng vào drawable

**R.drawable** được tạo từ tài nguyên đóng gói lúc build. Ảnh người dùng từ Room hoặc server cần URI, file hoặc trình tải ảnh với quản lý cache/thời điểm tải phù hợp, không thể tạo **R.drawable** tương ứng trong lúc chạy một cách thông thường.

### Lỗi 8: Coi tách tài nguyên là đã hoàn thành bản địa hóa

Chuyển chuỗi sang XML mới là bước đầu. Dịch thực tế cần kiểm tra ngữ cảnh, chiều dài câu, format args, plural rules, contentDescription, chế độ chữ lớn và hướng viết của các ngôn ngữ được hỗ trợ.

## 12. Bài thực hành

**Bối cảnh:** Nhóm phát triển ứng dụng ghi chú Compose cho phép lưu ngoại tuyến bằng Room, đồng bộ khi có mạng với WorkManager và hiển thị danh sách bài ghi. Một thẻ ghi chú đang viết cứng như sau:

~~~kotlin
@Composable
fun NoteCardBefore(noteCount: Int) {
    Column(modifier = Modifier.padding(12.dp)) {
        Text(
            text = "Ghi chú gần đây",
            fontSize = 20.sp,
            color = Color(0xFF222222)
        )
        Text(text = "Có " + noteCount + " ghi chú")
    }
}
~~~

**Yêu cầu thực hành:**

1. Tạo các khóa string và plural để hỗ trợ **tiếng Việt** và **tiếng Anh**. Ví dụ: **Ghi chú gần đây / Recent notes**, **1 ghi chú / 1 note**, **3 ghi chú / 3 notes**.
2. Định nghĩa **card_padding = 12dp** ở một vị trí quản lý kích thước chung, không viết lại 12.dp trong từng thẻ.
3. Sử dụng **MaterialTheme.typography.titleMedium** và **MaterialTheme.colorScheme.onSurface** để thay cỡ chữ và màu hardcode.
4. Viết lại **NoteCard** để UI nhận **noteCount: Int** và tra cứu string/plural tại Composable; không chuyển văn bản bản địa hóa thành giá trị lưu ở Room.
5. Kiểm tra đầu ra khi **noteCount = 0, 1, 3**, ở cả hai ngôn ngữ và chế độ tối.

### Gợi ý tự đối chiếu

Trong **values/strings.xml** và **values-en/strings.xml**, tạo khóa **recent_notes** cho tiêu đề. Trong **values/plurals.xml** có thể có **quantity="other"** cho tiếng Việt; bản tiếng Anh có **one** và **other**. Với dimen **card_padding = 12dp**, mã Compose chính có thể là:

~~~kotlin
@Composable
fun NoteCard(noteCount: Int) {
    Column(
        modifier = Modifier.padding(
            dimensionResource(R.dimen.card_padding)
        )
    ) {
        Text(
            text = stringResource(R.string.recent_notes),
            style = MaterialTheme.typography.titleMedium,
            color = MaterialTheme.colorScheme.onSurface
        )
        Text(
            text = pluralStringResource(
                R.plurals.note_count,
                noteCount,
                noteCount
            ),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface
        )
    }
}
~~~

Đoạn mã này giả định đã import những API Compose cần thiết và tạo các khóa **recent_notes**, **note_count**, **card_padding**. Hãy kiểm tra riêng bảng dịch để xác nhận kết quả **0 notes**, **1 note**, **3 notes** và dạng tiếng Việt phù hợp. Với ứng dụng thật, cần có sản phẩm và bản dịch thống nhất trước khi chọn cụm từ hiển thị cho trường hợp **0**.

## 13. Checklist hoàn thành

- [ ] Mọi chuỗi UI cần bản địa hóa đều nằm trong resources, gồm nhãn nút, lỗi và mô tả ảnh.
- [ ] Các chuỗi có tham số dùng placeholder có chỉ số; các câu đếm được xử lý bằng plurals khi thích hợp.
- [ ] Có giá trị mặc định trong **values/** và bản dịch theo thư mục qualifier.
- [ ] Spacing và các dimension lặp lại được quản lý tập trung, không lẫn dp với sp trong Compose.
- [ ] Màn hình dùng vai trò màu từ **MaterialTheme.colorScheme**, có hỗ trợ sáng/tối và kiểm tra tương phản.
- [ ] Ảnh tĩnh nằm ở drawable phù hợp; launcher icon ở mipmap; ảnh động/từ mạng có cơ chế riêng.
- [ ] Ảnh có ý nghĩa có contentDescription được dịch; ảnh trang trí sử dụng null.
- [ ] Manifest tham chiếu nhãn và icon bằng resource; không nhầm Android theme resource với Compose theme function.
- [ ] ViewModel giữ dữ liệu/trạng thái nghiệp vụ; composable chịu trách nhiệm chuyển trạng thái thành chuỗi địa phương hóa.
- [ ] Đã kiểm tra ngôn ngữ, số nhiều, Dark Mode, font scale, kích thước màn hình và accessibility.

## 14. Kết luận

**Tách chuỗi, kích thước, màu và hình ảnh khỏi mã giao diện** giúp mỗi Composable tập trung vào bố cục và hành vi, còn các giá trị dùng chung được kiểm soát ở tài nguyên Android hoặc design system. Với **stringResource/pluralStringResource**, nội dung dễ bản địa hóa; với **dimensionResource** hoặc spacing tokens, khoảng cách nhất quán; với **MaterialTheme**, màu sắc thích ứng theo vai trò; với **painterResource**, ảnh tĩnh được đóng gói và truy cập rõ ràng.

Trong kiến trúc Android có **ViewModel, Room và WorkManager**, dữ liệu nghiệp vụ tiếp tục nằm ở tầng dữ liệu và trạng thái, còn phần biểu diễn được giải quyết ở UI. Cách tổ chức này tạo nền tảng tốt để mở rộng màn hình Compose, kiểm thử trên thiết bị, tối ưu trải nghiệm và chuẩn bị phát hành ứng dụng qua Google Play.

### Tài liệu chính thức

- [Android Developers — App resources overview](https://developer.android.com/guide/topics/resources/providing-resources)
- [Android Developers — Localize your app](https://developer.android.com/guide/topics/resources/localization)
- [Android Developers — String resources and quantity strings](https://developer.android.com/guide/topics/resources/string-resource)
- [Android Developers — Resources in Compose](https://developer.android.com/develop/ui/compose/resources)
- [Android Developers — Material 3 theming in Compose](https://developer.android.com/develop/ui/compose/designsystems/material3)
- [Android Developers — Images in Compose](https://developer.android.com/develop/ui/compose/graphics/images)
- [Android Developers — Support different pixel densities](https://developer.android.com/training/multiscreen/screendensities)

