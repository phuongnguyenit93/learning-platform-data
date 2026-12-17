# Chuẩn bị biểu tượng ứng dụng và tài nguyên theo mật độ

**Chương:** Manifest và tài nguyên  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose.  
**Trọng tâm:** Thiết kế launcher icon, phân loại tài nguyên đồ họa, chuẩn bị phiên bản bitmap theo mật độ màn hình và khai báo đúng trong `AndroidManifest.xml`.

Trong ứng dụng Android, một biểu tượng có thể được hiển thị trên nhiều điện thoại với số pixel màn hình rất khác nhau. Nếu chỉ dùng một ảnh bitmap nhỏ cho tất cả thiết bị, ảnh có thể bị phóng to và nhòe; nếu nhầm lẫn giữa biểu tượng trên màn hình chính với biểu tượng trong giao diện, kết quả có thể bị cắt, hiển thị sai màu hoặc không phù hợp quy chuẩn hệ điều hành.

Bài này xây dựng quy trình chuẩn bị tài nguyên từ lúc có bản thiết kế đến khi Android chọn ảnh phù hợp ở thời điểm chạy. Các ví dụ áp dụng cho dự án viết bằng Kotlin và Jetpack Compose, đồng thời làm rõ trách nhiệm của **Manifest**, thư mục **`res/`**, công cụ **Image Asset Studio** và cơ chế **density qualifiers**. ViewModel, Room, WorkManager, kiểm thử chuyên sâu và phát hành Google Play là các phần của lộ trình Android rộng hơn; trong bài này chỉ nhắc đến chúng ở những chỗ liên quan trực tiếp đến tài nguyên ứng dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **px**, **dp**, **sp** và mật độ màn hình **dpi**; tính kích thước bitmap tương ứng từ một kích thước thiết kế theo `dp`.
2. Giải thích công dụng của `drawable-*`, `mipmap-*`, `drawable-nodpi` và `anydpi`, cùng cách Android lựa chọn tài nguyên.
3. Chuẩn bị **launcher icon thích ứng** (*adaptive icon*) gồm lớp nền, lớp trước và lớp đơn sắc; hiểu vùng an toàn và cách Android cắt theo hình dạng launcher.
4. Dùng **Image Asset Studio** tạo tài nguyên `mipmap` theo nhiều mật độ, kiểm tra tham chiếu `android:icon` và `android:roundIcon` trong Manifest.
5. Chọn **VectorDrawable** cho biểu tượng dạng nét, dùng bitmap tối ưu cho ảnh nhiều chi tiết và tổ chức tên tài nguyên nhất quán.
6. Hiển thị tài nguyên trong Compose và kiểm tra chất lượng trên thiết bị/emulator có mật độ khác nhau.

**Điều kiện thực hành:** Android Studio đã cài, có một dự án Android Kotlin/Jetpack Compose tạo được bản debug, và có ít nhất một emulator hoặc điện thoại Android để chạy thử.

## 2. Vì sao cùng một ảnh lại khác nhau trên các thiết bị?

### 2.1. Phân biệt px, dp, sp và dpi

| Đại lượng | Ý nghĩa | Dùng vào việc gì? |
| --- | --- | --- |
| **px** (*pixel*) | Đơn vị pixel thực của ảnh hoặc màn hình. | Kích thước tệp PNG/WebP, độ phân giải xuất ảnh. |
| **dp** (*density-independent pixel*) | Đơn vị giao diện Android độc lập mật độ; tại mật độ chuẩn khoảng 160 dpi, 1 dp tương ứng 1 px. | Kích thước và khoảng cách của layout, `Modifier.size(48.dp)` trong Compose. |
| **sp** (*scale-independent pixel*) | Đơn vị tương tự dp nhưng còn phản ánh mức phóng chữ do người dùng chọn. | Kích thước chữ; không dùng sp để đo kích thước ảnh/layout. |
| **dpi** (*dots per inch*) | Chỉ số mật độ điểm ảnh; các mức Android dùng để phân loại tài nguyên thường là giá trị gần đúng. | Xác định tỷ lệ bitmap giữa các nhóm mật độ. |

Với bài toán chuẩn bị đồ họa, phép tính cơ bản là:

```text
kích_thước_px = kích_thước_dp × hệ_số_mật_độ
hệ_số_mật_độ ≈ dpi / 160
```

Ví dụ một hình vuông phải chiếm **80 dp**:

- Trên màn hình **mdpi**, hệ số 1: nguồn bitmap mục tiêu **80 × 80 px**.
- Trên màn hình **hdpi**, hệ số 1,5: nguồn bitmap mục tiêu **120 × 120 px**.
- Trên màn hình **xhdpi**, hệ số 2: nguồn bitmap mục tiêu **160 × 160 px**.

Đây là quy tắc **chuẩn bị ảnh xuất từ công cụ thiết kế**. Trong code Compose, bạn vẫn ghi `80.dp`; Compose và Android tự quy đổi thành pixel trên thiết bị đang chạy. Không hardcode hệ số density trong các composable để tự tính kích thước layout.

### 2.2. Bảng nhóm mật độ và kích thước mẫu

Android có nhiều mức mật độ, trong đó các nhóm chính thường dùng là:

| Nhóm | DPI xấp xỉ | Hệ số so với mdpi | Launcher icon **legacy** 48 dp | Bitmap giao diện 80 dp | Lớp bitmap của adaptive icon 108 dp |
| --- | ---: | ---: | ---: | ---: | ---: |
| `ldpi` | 120 | 0,75× | 36 × 36 px | 60 × 60 px | 81 × 81 px |
| `mdpi` | 160 | 1× | 48 × 48 px | 80 × 80 px | 108 × 108 px |
| `hdpi` | 240 | 1,5× | 72 × 72 px | 120 × 120 px | 162 × 162 px |
| `xhdpi` | 320 | 2× | 96 × 96 px | 160 × 160 px | 216 × 216 px |
| `xxhdpi` | 480 | 3× | 144 × 144 px | 240 × 240 px | 324 × 324 px |
| `xxxhdpi` | 640 | 4× | 192 × 192 px | 320 × 320 px | 432 × 432 px |

**Cách đọc:** Một launcher icon kiểu cũ có kích thước thiết kế cơ sở 48 dp nên cần ảnh 48 × 48 px ở mdpi và 192 × 192 px ở xxxhdpi. **Không** áp kích thước 48 dp này lên từng lớp adaptive icon: lớp adaptive dùng canvas 108 × 108 dp và cơ chế cắt riêng.

Một số lưu ý:

- `tvdpi` (~213 dpi) không phải nhóm chính; Android có thể chọn và tự scale từ các ảnh khác, nên đa số ứng dụng không phải xuất riêng.
- `xxxhdpi` rất quan trọng với **launcher icon**; không có nghĩa mọi ảnh nội dung trong ứng dụng đều bắt buộc xuất đủ sáu phiên bản. Cân nhắc loại hình ảnh và kích thước tải ứng dụng.
- Các mức dpi trong bảng là **nhóm phân loại**, không khẳng định một thiết bị thật có đúng mật độ vật lý đó.
- Nếu không có ảnh dành riêng cho mật độ của thiết bị, Android sẽ chọn phương án tương thích rồi **scale**; ảnh quá nhỏ có thể mờ khi bị phóng lên. <https://developer.android.com/training/multiscreen/screendensities>

## 3. Chọn đúng loại tài nguyên trước khi xuất ảnh

### 3.1. Sự khác biệt giữa `drawable` và `mipmap`

Android đọc các tài nguyên ở thư mục `app/src/main/res/`. Trong bài này, có hai nhóm chính:

| Loại | Vị trí thường gặp | Ví dụ ứng dụng |
| --- | --- | --- |
| **Launcher icon** | `res/mipmap-mdpi/`, `mipmap-hdpi/`, ...; XML thích ứng trong `mipmap-anydpi-v26/` | Icon đại diện ứng dụng trên Home screen, danh sách ứng dụng, Settings. |
| **Ảnh/biểu tượng trong giao diện** | `res/drawable/`, `drawable-mdpi/`, `drawable-xhdpi/`, ... | Ảnh minh họa, icon trạng thái, hình trong composable. |
| **Bitmap không cần Android tự scale theo density** | `res/drawable-nodpi/` | Một nguồn raster cần quản lý kích thước ở nơi hiển thị; không dùng như mẹo thay thế mọi ảnh theo mật độ. |
| **Vector hoặc tài nguyên dùng cho mọi density** | `res/drawable/` hoặc `drawable-anydpi/` | VectorDrawable đơn giản không cần ảnh raster theo từng mật độ. |
| **Giá trị dùng lại** | `res/values/colors.xml`, `dimens.xml`, `strings.xml` | Màu, kích thước, văn bản được tham chiếu bằng `@color/`, `@dimen/`, `@string/`. |

`mipmap` được khuyến nghị cho **launcher icon** vì launcher của thiết bị có thể chọn tài nguyên ở mật độ cao hơn bucket thông thường để hiển thị icon rõ hơn. Đối với ảnh thành phần UI, dùng `drawable`. Không nên đưa ảnh sản phẩm, avatar, biểu tượng điều hướng hoặc banner vào `mipmap` chỉ vì chúng là “icon”.

Ví dụ sau là một cấu trúc tài nguyên hợp lý:

```text
app/src/main/
├── AndroidManifest.xml
└── res/
    ├── drawable/
    │   ├── ic_launcher_foreground.xml
    │   ├── ic_launcher_monochrome.xml
    │   └── ic_add_note.xml
    ├── drawable-mdpi/
    │   └── lesson_cover.webp
    ├── drawable-hdpi/
    │   └── lesson_cover.webp
    ├── drawable-xhdpi/
    │   └── lesson_cover.webp
    ├── drawable-xxhdpi/
    │   └── lesson_cover.webp
    ├── mipmap-mdpi/
    │   └── ic_launcher.png
    ├── mipmap-hdpi/
    │   └── ic_launcher.png
    ├── mipmap-xhdpi/
    │   └── ic_launcher.png
    ├── mipmap-xxhdpi/
    │   └── ic_launcher.png
    ├── mipmap-xxxhdpi/
    │   └── ic_launcher.png
    ├── mipmap-anydpi-v26/
    │   └── ic_launcher.xml
    └── values/
        └── colors.xml
```

Cấu trúc là **ví dụ**, không phải toàn bộ tệp cần có của mọi dự án. Khi chọn tạo cả biểu tượng tròn, Image Asset Studio có thể sinh thêm `ic_launcher_round` ở các thư mục tương ứng.

### 3.2. Tên resource và cách tham chiếu

Giữ **cùng tên tệp** trong các thư mục mật độ khác nhau:

```text
res/drawable-mdpi/lesson_cover.webp
res/drawable-hdpi/lesson_cover.webp
res/drawable-xhdpi/lesson_cover.webp
```

Trong code, bạn chỉ tham chiếu **một ID**:

```kotlin
R.drawable.lesson_cover
```

Android chọn phiên bản phù hợp với cấu hình thiết bị. Không cần viết `if` theo từng mật độ để đổi `R.drawable`.

Quy tắc đặt tên nên áp dụng: chữ thường, chữ số và dấu gạch dưới, ví dụ `ic_launcher`, `ic_add_note`, `lesson_cover`. Tên resource không chứa khoảng trắng hoặc dấu gạch ngang. Cùng tên trong các thư mục **cùng loại tài nguyên nhưng khác qualifier** là bình thường; Android xem chúng là các phiên bản của cùng một resource.

## 4. Thiết kế launcher icon: legacy, adaptive và themed

### 4.1. Ba trường hợp hiển thị

**Legacy icon:** Ảnh launcher truyền thống, dùng cho thiết bị không hỗ trợ adaptive icon, điển hình Android 7.1 (API 25) trở xuống. Nếu ứng dụng còn hỗ trợ các phiên bản đó, cần chuẩn bị bitmap `mipmap-<density>`.

**Adaptive icon:** Từ Android 8.0 (API 26), hệ thống có thể dùng icon gồm **hai lớp tách biệt**:

- **Background:** hình nền hoặc màu nền phủ kín canvas.
- **Foreground:** logo ở phía trước; nên có nền trong suốt ở phần ngoài logo.

Launcher áp một **mask** khác nhau tùy thiết bị (hình tròn, vuông bo góc, hình dạng khác). Hệ thống có thể tạo hiệu ứng chuyển động nhẹ từ hai lớp, nên **không tự cắt icon thành hình tròn** hoặc vẽ sẵn bóng theo viền launcher.

**Themed icon:** Từ Android 13 (API 33), khi người dùng bật chủ đề biểu tượng và launcher hỗ trợ, hệ thống có thể áp màu theo giao diện thiết bị lên lớp **monochrome**. Với các phiên bản Android mới hơn, cơ chế tạo biểu tượng theo chủ đề có thể thay đổi, nhưng việc cung cấp lớp đơn sắc chủ động vẫn giúp thương hiệu hiển thị nhất quán. <https://developer.android.com/develop/ui/compose/system/icon_design_adaptive>

### 4.2. Canvas 108 dp và vùng an toàn

Mỗi lớp của adaptive icon được thiết kế trên **canvas 108 × 108 dp**. Đây là một kích thước logic, không phải mặc định ảnh sẽ có 108 pixel trên mọi thiết bị.

```text
         Canvas lớp adaptive 108 × 108 dp
    +-------------------------------------+
    |              18 dp                  |
    |     +-------------------------+     |
    |     | Vùng nhìn chính        |     |
    |18dp |       72 × 72 dp        | 18dp|
    |     |   +-----------------+   |     |
    |     |   | Vùng logo an   |   |     |
    |     |   | toàn 66×66 dp |   |     |
    |     |   +-----------------+   |     |
    |     +-------------------------+     |
    |              18 dp                  |
    +-------------------------------------+
```

Cần phân biệt:

- **108 × 108 dp:** canvas đầy đủ cho mỗi lớp.
- **72 × 72 dp:** vùng hiển thị khi áp mask theo cơ chế adaptive icon trong tài liệu API; mỗi cạnh canvas còn khoảng **18 dp** dành cho mask/hiệu ứng.
- **66 × 66 dp:** vùng logo trọng yếu được hướng dẫn thiết kế hiện hành xem là an toàn để hạn chế bị cắt bởi các dạng mask; hình chính nên nằm gọn trong vùng giữa và đủ rõ ở kích thước nhỏ. Hướng dẫn thiết kế cũng khuyến nghị logo tối thiểu khoảng 48 × 48 dp và không vượt 66 × 66 dp.

Hai số **72** và **66** phục vụ hai mục đích khác nhau: vùng nhìn của mask và vùng đặt **nội dung logo quan trọng**. Khi dùng hình vuông 108 dp có logo chạm sát mép, dù tệp ảnh rất nét thì biểu tượng vẫn có thể mất phần chữ hoặc góc logo sau khi launcher cắt.

**Quy tắc thực tế:** logo đơn giản, tương phản tốt, tránh chữ dài hoặc chi tiết quá nhỏ; nền lấp đầy khung; xem trước nhiều mask thay vì chỉ kiểm tra hình vuông.

### 4.3. Chọn nguồn hình ảnh

| Nguồn | Phù hợp với | Lưu ý |
| --- | --- | --- |
| **Vector/SVG thiết kế** | Logo hình học, đường nét, chữ hoặc hình đơn giản | Ưu tiên xuất thành Android VectorDrawable khi tính năng và đường path được hỗ trợ; tránh hiệu ứng SVG phức tạp không tương thích. |
| **PNG độ phân giải cao** | Logo có chi tiết hoặc hiệu ứng khó mô tả bằng vector | Giữ nền trong suốt cho lớp foreground; nguồn cần đủ lớn để tạo bản xxxhdpi không bị nhòe. |
| **WebP** | Ảnh bitmap trong ứng dụng; có thể nén hiệu quả | Kiểm tra độ nét và alpha khi xuất; tùy công cụ/tệp đầu vào, Image Asset Studio thường hỗ trợ nhập PNG/JPG dễ nhất. |
| **JPG** | Ảnh chụp có nền kín | Không hỗ trợ kênh trong suốt; thường không hợp làm lớp foreground có viền phức tạp. |

Không nên lấy **ảnh icon 48 × 48 px** rồi phóng thành adaptive canvas 432 × 432 px; số pixel tăng lên nhưng chi tiết nguồn không tăng. Bắt đầu từ vector hoặc ảnh gốc đủ độ phân giải.

## 5. Tạo launcher icon bằng Image Asset Studio

Ví dụ: ứng dụng học tập **“Sổ tay Android”**, có logo hình học sáng trên nền xanh đậm. Thực hiện trong dự án Kotlin/Compose đã có:

### Bước 1 — Chuẩn bị ý tưởng

Phân tách ba lớp thiết kế:

1. **Foreground:** ký hiệu hình thoi hoặc quyển sổ tối giản, không chứa chữ quá nhỏ.
2. **Background:** màu xanh đậm hoặc ảnh nền bao kín canvas.
3. **Monochrome:** chỉ một hình khối/logo đơn sắc; không ghép màu nền thương hiệu vào lớp này.

Nếu có bộ nhận diện thương hiệu, sử dụng tệp được quyền sử dụng. Với bài thực hành, có thể dùng **Clip Art** của Android Studio để không cần chuẩn bị ảnh bên ngoài.

### Bước 2 — Mở trình tạo biểu tượng

Trong Android Studio:

1. Chọn cửa sổ **Project** và kiểu xem **Android**.
2. Nhấp chuột phải thư mục **`res`** của module `app`.
3. Chọn **New > Image Asset**.
4. Ở mục **Icon Type**, chọn **Launcher Icons (Adaptive and Legacy)**.

Các nhãn có thể thay đổi theo phiên bản Android Studio, nhưng lựa chọn cần tìm là trình tạo **launcher icon** có phần adaptive và legacy. Không chọn **Notification Icons** khi mục tiêu là biểu tượng trên màn hình chính.

### Bước 3 — Cấu hình lớp trước, lớp nền và lớp đơn sắc

- **Foreground Layer:** chọn `Image` để nhập logo PNG, `Clip Art` để chọn biểu tượng, hoặc `Text` cho ký tự minh họa. Điều chỉnh `Resize` và `Trim` để logo nằm trong vùng an toàn.
- **Background Layer:** chọn một màu nền phù hợp hoặc ảnh có khả năng phủ kín toàn bộ canvas.
- **Monochrome Layer:** chọn logo một màu hoặc dùng cùng hình nguồn foreground nếu hình đó có thể tô màu theo chủ đề mà không mất nhận dạng.
- **Options:** xem các tùy chọn sinh bản legacy, round và tài nguyên dành cho Google Play.

Ở khung **Preview**, kiểm tra cả hình **circle**, **squircle**, **rounded square** và **square**. Nếu logo bị cắt ở một trong các hình, hãy giảm kích thước foreground hoặc tăng khoảng đệm. Đừng sửa bằng cách tự áp viền tròn vào ảnh nguồn.

### Bước 4 — Kiểm tra tên và đường dẫn đầu ra

Chọn tên chung `ic_launcher`, thư mục nguồn `app/src/main/res`, nhấn **Next** và xem danh sách tệp sẽ tạo/thay thế. Tên resource phải là chữ thường và dấu gạch dưới.

Nếu dự án ban đầu đã có `ic_launcher`, thao tác này có thể **ghi đè tài nguyên icon mẫu**. Đó là chủ đích khi thay icon ứng dụng; kiểm tra danh sách thay đổi trong trình tạo trước khi nhấn **Finish**.

Image Asset Studio thường tạo:

- Các bản raster legacy ở `mipmap-mdpi`, `mipmap-hdpi`, `mipmap-xhdpi`, `mipmap-xxhdpi`, `mipmap-xxxhdpi`.
- Tài nguyên XML adaptive ở `mipmap-anydpi-v26/ic_launcher.xml` và các lớp nền/trước trong `drawable`.
- Tài nguyên `ic_launcher_round` nếu bạn chọn xuất bản tròn.
- Một ảnh/preview kích thước **512 × 512 px** phục vụ bước chuẩn bị biểu tượng trên Google Play.

**Ảnh 512 × 512 px dành cho trang Google Play khác với tệp launcher icon được đóng gói trong APK/AAB**: ứng dụng cần tài nguyên `mipmap`; ảnh đại diện cửa hàng được tải lên trong Play Console khi phát hành. Không giả định rằng đặt tệp 512 px trong `res/` sẽ tự động thiết lập biểu tượng cửa hàng.

### Bước 5 — Kiểm tra Manifest

Mở `app/src/main/AndroidManifest.xml`, tìm thẻ `<application>`. Ví dụ khi có cả icon chuẩn và icon tròn:

```xml
<application
    android:icon="@mipmap/ic_launcher"
    android:roundIcon="@mipmap/ic_launcher_round"
    android:label="@string/app_name"
    ... >
    ...
</application>
```

Trong mã trên, `...` chỉ phần cấu hình khác của dự án, **không phải XML để sao chép nguyên xi**. Giữ nguyên các thuộc tính và phần tử application/activity sẵn có; chỉ xác nhận hoặc thay tham chiếu icon cần thiết.

Nếu không xuất tài nguyên `ic_launcher_round`, hãy **bỏ thuộc tính `android:roundIcon`** thay vì trỏ đến tên không tồn tại. `android:icon` là tham chiếu chính; `roundIcon` là tùy chọn khi cần cung cấp biểu tượng tròn riêng. Đừng trỏ `android:icon` tới `@drawable/ic_launcher_foreground` vì đó chỉ là một lớp của adaptive icon.

Sau đó chạy ứng dụng trên emulator/thiết bị thật và xem icon trên Home screen hoặc danh sách ứng dụng.

## 6. Hiểu và đọc tệp XML của adaptive icon

Image Asset Studio có thể tạo tệp `res/mipmap-anydpi-v26/ic_launcher.xml` với cấu trúc tương tự:

```xml
<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/launcher_background" />
    <foreground android:drawable="@drawable/ic_launcher_foreground" />
    <monochrome android:drawable="@drawable/ic_launcher_monochrome" />
</adaptive-icon>
```

Ví dụ trên giả định bạn có **ba resource được tham chiếu**:

1. `@color/launcher_background` trong `res/values/colors.xml`.
2. `@drawable/ic_launcher_foreground`: hình/logo foreground.
3. `@drawable/ic_launcher_monochrome`: logo đơn sắc.

Để minh họa một bộ tài nguyên **tự tạo** bằng XML, có thể bổ sung vào `colors.xml`:

```xml
<resources>
    <color name="launcher_background">#20588A</color>
</resources>
```

Nếu `colors.xml` đã có thẻ `<resources>`, chỉ **thêm dòng `<color>` bên trong thẻ hiện có**, không tạo hai phần tử gốc `<resources>`.

Tệp `res/drawable/ic_launcher_foreground.xml` có thể là một VectorDrawable đơn giản:

```xml
<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path
        android:fillColor="#FFFFFFFF"
        android:pathData="M54,28 L78,54 L54,80 L30,54 Z" />
</vector>
```

Đường path tạo một hình thoi màu trắng ở giữa canvas, nằm trong vùng trung tâm. Để đơn giản, `res/drawable/ic_launcher_monochrome.xml` có thể dùng cùng đường path:

```xml
<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path
        android:fillColor="#FFFFFFFF"
        android:pathData="M54,28 L78,54 L54,80 L30,54 Z" />
</vector>
```

Đây là **ví dụ XML** để hiểu cách các lớp liên kết; có thể thay bằng asset thương hiệu thực tế. Nếu sử dụng bộ này trong dự án hỗ trợ API dưới 26, bạn vẫn cần các ảnh **legacy** ở những thư mục `mipmap-<density>` để tránh thiếu icon trên phiên bản Android cũ. Nếu đã dùng Image Asset Studio thành công, không bắt buộc tự tạo lại các tệp XML minh họa này.

### 6.1. Tại sao có `anydpi-v26`?

- `anydpi` biểu thị resource phù hợp với **mọi nhóm mật độ**; XML/vector có thể được hệ thống scale mà không cần mỗi mật độ một tệp bitmap.
- `v26` là **version qualifier**, áp dụng từ API 26 trở lên — đúng giai đoạn adaptive icon được hỗ trợ.
- Các tệp `mipmap-mdpi`, `mipmap-hdpi`... cùng tên resource `ic_launcher` là phiên bản **legacy** để Android trước API 26 lựa chọn.

Nhờ cơ chế qualifier, bạn vẫn khai báo `android:icon="@mipmap/ic_launcher"` một lần trong Manifest; Android chọn biến thể khả dụng tương ứng với API và mật độ.

## 7. Chuẩn bị hình ảnh trong giao diện theo mật độ

Launcher icon không phải hình ảnh duy nhất trong ứng dụng. Khi xây dựng các màn hình Compose, bạn có thể cần ảnh khóa học, biểu tượng minh họa hoặc hình nền.

### 7.1. Ưu tiên vector cho hình đơn giản

Một biểu tượng như **thêm ghi chú**, **tìm kiếm**, **đóng** hoặc **đánh dấu** thường phù hợp với **VectorDrawable** vì có thể scale rõ ở nhiều mật độ. Trong Android Studio, nhấp chuột phải `res > New > Vector Asset`, chọn hình từ Material Icons hoặc nhập SVG có đường path tương thích.

Tệp tạo ra thường là `res/drawable/ic_add_note.xml`; khi dùng trong Compose:

```kotlin
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.layout.size
import com.example.myapplication.R

@Composable
fun AddNoteIcon() {
    Icon(
        painter = painterResource(id = R.drawable.ic_add_note),
        contentDescription = "Thêm ghi chú",
        modifier = Modifier.size(24.dp)
    )
}
```

Trong ví dụ, đổi `com.example.myapplication.R` thành package chứa lớp `R` của dự án thực tế. Có thể bỏ import `Modifier` nếu IDE đã tự thêm. Với icon chức năng, `contentDescription` nên diễn đạt ý nghĩa cho công nghệ hỗ trợ, trừ khi đã có một nhãn tương đương được công bố cho cùng hành động.

Không nên nhập trực tiếp một tệp SVG tùy ý vào `res/drawable` rồi nghĩ Android sẽ đọc như VectorDrawable. Android Studio cần **chuyển SVG sang XML vector** hoặc bạn sử dụng thư viện tải ảnh phù hợp.

### 7.2. Dùng bitmap cho ảnh nhiều chi tiết

Với ảnh chụp hoặc hình minh họa phức tạp, hãy xuất phiên bản raster đủ nét. Ví dụ một hình `lesson_cover` được thiết kế hiển thị ở **80 × 80 dp**:

```text
res/drawable-mdpi/lesson_cover.webp      # 80 × 80 px
res/drawable-hdpi/lesson_cover.webp      # 120 × 120 px
res/drawable-xhdpi/lesson_cover.webp     # 160 × 160 px
res/drawable-xxhdpi/lesson_cover.webp    # 240 × 240 px
res/drawable-xxxhdpi/lesson_cover.webp   # 320 × 320 px
```

Ví dụ composable để dùng tài nguyên:

```kotlin
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import com.example.myapplication.R

@Composable
fun LessonCover() {
    Image(
        painter = painterResource(id = R.drawable.lesson_cover),
        contentDescription = "Ảnh minh họa bài học",
        modifier = Modifier.size(80.dp),
        contentScale = ContentScale.Fit
    )
}
```

Tham chiếu **không chứa `mdpi` hay `hdpi`**. Android tự chọn hình tương ứng; Compose nhận painter và trình bày ở kích thước thiết kế 80 dp.

Nếu ảnh chỉ mang tính trang trí và không truyền thông tin mới, dùng `contentDescription = null`. Nếu ảnh chứa thông tin cần thiết, hãy viết mô tả có ý nghĩa hoặc cung cấp thông tin tương đương ở phần văn bản gần đó. Đây là vấn đề **khả năng tiếp cận**, độc lập với mật độ ảnh.

### 7.3. Lựa chọn `drawable-nodpi`

`res/drawable-nodpi` dành cho bitmap mà Android **không tự scale theo mật độ** khi nạp resource. Ví dụ ảnh gốc sẽ được xử lý theo cách riêng hoặc tự xác định kích thước ở nơi hiển thị. Tuy nhiên:

- `nodpi` **không** đồng nghĩa với hiển thị cùng kích thước vật lý trên mọi màn hình;
- một tệp nhỏ đặt trong `nodpi` rồi render ở kích thước lớn vẫn có thể nhòe;
- nếu mục tiêu là giao diện rõ nét với kích thước dp ổn định, nên dùng **vector** hoặc **bitmap theo mật độ**.

`anydpi` và `nodpi` cũng **không giống nhau**: `anydpi` dùng cho resource thích ứng được với mọi mật độ như vector/XML; `nodpi` yêu cầu không thực hiện bước density scaling tự động cho bitmap.

### 7.4. Tối ưu chất lượng và dung lượng

Trước khi thêm tài nguyên:

1. Chọn **nguồn gốc có độ phân giải phù hợp**; tránh phóng ảnh nhỏ lên rồi xuất nhiều phiên bản.
2. Dùng **vector** cho biểu tượng có đường nét rõ; bitmap cho ảnh chụp/texture.
3. Chọn **WebP** hoặc định dạng tương thích khác với mức nén phù hợp; kiểm tra hình có trong suốt còn giữ alpha hay không.
4. Không đưa cả tệp thiết kế gốc nhiều megabyte và tất cả bản xuất dư thừa vào `res` nếu ứng dụng không dùng chúng.
5. Kiểm tra biểu tượng ở kích thước xuất hiện thật, không chỉ phóng to trên màn hình thiết kế.

Đối với ảnh lấy từ mạng, thumbnail, ảnh người dùng hoặc nội dung thay đổi liên tục, dùng pipeline tải ảnh/caching phù hợp với ứng dụng; không tạo hàng trăm resource tĩnh trong `res` chỉ để chứa nội dung động.

## 8. Manifest, source set và cách Android chọn ảnh

### 8.1. Một tên resource, nhiều cấu hình

Giả sử có:

```text
mipmap-mdpi/ic_launcher.png
mipmap-xxhdpi/ic_launcher.png
mipmap-anydpi-v26/ic_launcher.xml
```

Với thiết bị Android 13 và launcher hỗ trợ adaptive icon, Android có thể chọn **XML adaptive**. Với thiết bị Android cũ trước API 26, nó chọn bitmap tương thích theo density.

Ở một ảnh UI khác:

```text
drawable-mdpi/lesson_cover.webp
drawable-xhdpi/lesson_cover.webp
drawable-xxhdpi/lesson_cover.webp
```

Trên thiết bị `hdpi` không có ảnh `drawable-hdpi`, Android có thể dùng ảnh phù hợp gần nhất rồi scale. Cách dự phòng này giữ ứng dụng hoạt động, nhưng không bảo đảm độ nét tối ưu của mọi ảnh.

**Không cần tự viết code lựa chọn tệp từ thư mục mật độ.** Resource ID do công cụ build tạo và hệ thống phân giải theo thiết bị. Qualifier phải đúng tên, ví dụ `drawable-xhdpi`; không đặt thành `drawable-2x`, `drawable-480dpi` hoặc tạo thư mục con tùy ý.

### 8.2. Kết hợp với theme và cấu hình khác

Android còn có qualifier cho chế độ sáng/tối như `night`. Ví dụ các tệp:

```text
res/drawable/ic_header.xml
res/drawable-night/ic_header.xml
```

cho phép chọn phiên bản phù hợp với theme. Nếu kết hợp nhiều qualifier, tên thư mục phải **đúng thứ tự quy định**, chẳng hạn `drawable-night-hdpi` thay vì `drawable-hdpi-night`. Chỉ tạo biến thể khi thật sự có khác biệt nội dung; một vector có màu tuân theo theme có thể giúp giảm số tệp phải duy trì.

Với launcher icon, tính năng themed icon hoạt động qua **monochrome layer** theo khả năng của launcher/phiên bản hệ điều hành, không đơn giản là tạo hai bitmap `mipmap-night` và `mipmap`.

### 8.3. Vai trò của Manifest trong chuỗi này

Manifest mô tả ứng dụng với Android; thuộc tính `android:icon` ở `<application>` trỏ tới **resource launcher icon**. Nó **không chọn mật độ**, **không định nghĩa kích thước pixel** và **không cần liệt kê từng tệp png/webp**.

Tương tự, `android:label` có thể tham chiếu `@string/app_name` để Android hiển thị tên ứng dụng. Việc tổ chức nguồn ảnh trong `res` và việc khai báo Manifest bổ sung cho nhau: tên resource đúng và file tồn tại thì Android build system mới đóng gói/biên dịch được.

## 9. Kiểm tra sau khi tạo tài nguyên

### 9.1. Checklist kiểm tra tệp

| Hạng mục | Dấu hiệu đạt |
| --- | --- |
| Launcher icon | Manifest dùng `@mipmap/ic_launcher`, tệp thích ứng hoặc các bitmap legacy tồn tại đúng vị trí. |
| Adaptive foreground | Logo nằm giữa canvas 108 dp, không bị cắt ở các mask phổ biến. |
| Adaptive background | Nền phủ kín canvas, không tạo viền trống ngoài ý muốn. |
| Monochrome | Đọc được hình dáng logo khi hệ thống tô một màu theo theme. |
| Bitmap giao diện | Có tên chung trong các thư mục `drawable-<density>`, kích thước đúng hệ số. |
| Vector | XML vector được Android Studio xem trước và biên dịch không lỗi. |
| Dung lượng | Không có bản xuất thừa hoặc hình gốc quá lớn vô ích. |
| Khả năng tiếp cận | Ảnh mang nội dung có mô tả phù hợp; ảnh trang trí có thể bỏ mô tả. |

### 9.2. Chạy thử trên ít nhất hai cấu hình

1. Mở **Device Manager**, tạo hoặc chọn hai thiết bị ảo có cấu hình màn hình/density khác nhau; có thể dùng một điện thoại thật và một emulator.
2. **Run** ứng dụng và xem launcher icon trên Home screen hoặc danh sách app.
3. Quan sát icon trong nhiều dạng mask nếu thiết bị/launcher cho phép.
4. Với Android 13 trở lên và launcher có hỗ trợ, thử bật **themed icons** và kiểm tra logo đơn sắc.
5. Mở màn hình Compose chứa `LessonCover()`, kiểm tra ảnh ở 80 dp và chi tiết cạnh/đường nét.
6. So sánh màn hình thực tế với khung xem trước của Android Studio; ghi lại các khác biệt cần chỉnh sửa.

Khi thay icon nhưng launcher vẫn hiển thị ảnh cũ, kiểm tra thiết bị đã chạy **phiên bản ứng dụng mới** chưa và thử gỡ ứng dụng rồi cài lại **trên thiết bị thử nghiệm** nếu cần. Launcher có thể lưu cache biểu tượng; không nên kết luận resource không được build chỉ dựa trên một ảnh cache.

### 9.3. Kiểm tra build

Thực hiện **Build > Make Project** hoặc chạy cấu hình `app` từ Android Studio. Khi lỗi resource xảy ra, xem **Build Output**:

- `resource ... not found`: tên/tài nguyên được tham chiếu không tồn tại.
- `failed linking references`: có thể lỗi XML, tên tham chiếu hoặc resource không hợp lệ.
- `Duplicate resources`: có nhiều resource bị định nghĩa trùng trong **cùng cấu hình**, ví dụ hai tệp khác extension nhưng cùng tên và cùng thư mục.

Chỉ cần biên dịch và chạy được ứng dụng để hoàn thành bài. Không cần viết thêm ViewModel, Room, WorkManager hoặc kiểm thử chuyên môn sâu; mục tiêu là chứng minh bộ tài nguyên được đóng gói và hiển thị đúng.

## 10. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Logo mất góc khi hiển thị hình tròn | Chi tiết foreground chạm vùng ngoài của adaptive icon | Thu nhỏ logo, giữ nội dung quan trọng trong vùng 66 × 66 dp giữa canvas 108 dp. |
| Icon nhòe trên máy mật độ cao | Dùng bitmap nguồn nhỏ bị scale lên | Dùng vector hoặc xuất đủ độ phân giải từ nguồn chất lượng cao; tạo lại bằng Image Asset Studio. |
| Logo có viền tròn/đổ bóng lạ | Đã tự cắt tròn hoặc vẽ bóng trong nguồn | Đưa hình gốc chưa mask vào foreground; để launcher quyết định mask. |
| Không thấy icon đơn sắc theo theme | Thiếu lớp `monochrome`, thiết bị/launcher không hỗ trợ, hoặc chưa bật tùy chọn | Kiểm tra XML, phiên bản Android và chế độ themed icons; thử trên launcher hỗ trợ. |
| Build báo không tìm thấy `@mipmap/ic_launcher_round` | Manifest có `roundIcon` nhưng không có resource tương ứng | Sinh tài nguyên tròn hoặc bỏ thuộc tính tùy chọn. |
| Hình giao diện bị mờ | Đặt một bitmap mdpi rồi dùng ở kích thước lớn trên xhdpi/xxhdpi | Xuất theo mật độ hoặc chuyển sang VectorDrawable. |
| Một thiết bị hiển thị ảnh khác dự kiến | Sai tên, sai qualifier hoặc còn biến thể khác được ưu tiên | Kiểm tra `res/` theo đúng tên resource và các thư mục cấu hình; dùng trình xem resource của IDE. |
| Ảnh quan trọng bị cắt trong Compose | `ContentScale.Crop` hoặc khung hiển thị không cùng tỷ lệ nguồn | Chọn `Fit` khi cần nhìn toàn bộ; dùng `Crop` có chủ đích nếu khung ảnh cần lấp đầy. |
| Đặt PNG 512 px mà icon vẫn sai | Nhầm ảnh cửa hàng với launcher icon bên trong ứng dụng | Tạo đúng bộ `mipmap` và XML adaptive, cập nhật Manifest. |
| APK/AAB tăng dung lượng lớn | Lưu nhiều ảnh raster cực lớn hoặc bản thiết kế gốc không cần thiết | Loại bản thừa, dùng định dạng nén phù hợp, ưu tiên vector khi thích hợp. |

## 11. Bài thực hành: Hoàn thiện bộ icon cho ứng dụng “Sổ tay Android”

**Bối cảnh:** Bạn chuẩn bị một ứng dụng ghi chú kiến thức Android bằng Kotlin và Compose. Màn hình chính có ảnh minh họa bài học kích thước **80 dp**, còn icon trên Home screen là logo hình học trên nền xanh đậm. Dự án cần chạy được trên Android 8.0 trở lên; nếu hỗ trợ phiên bản cũ hơn, phải có thêm launcher icon legacy.

### Yêu cầu

1. Chọn một logo đơn giản để tạo **adaptive icon**. Lớp background là màu xanh; lớp foreground là hình trắng ở giữa; tạo thêm lớp monochrome.
2. Dùng **Image Asset Studio > Launcher Icons (Adaptive and Legacy)**, đặt tên `ic_launcher`, xem trước ít nhất hình tròn và hình vuông bo góc.
3. Kiểm tra các thư mục đầu ra `mipmap-*`, đặc biệt `mipmap-anydpi-v26`. Xác nhận Manifest trỏ đúng `@mipmap/ic_launcher`.
4. Chuẩn bị `lesson_cover.webp` dạng bitmap hiển thị 80 dp. Tối thiểu xuất bản `mdpi` 80 × 80 px, `hdpi` 120 × 120 px, `xhdpi` 160 × 160 px và `xxhdpi` 240 × 240 px.
5. Viết hoặc dùng composable `LessonCover()` ở mục 7.2, đặt nó trên một màn hình Compose có sẵn; không hardcode chọn ảnh theo density.
6. Chạy thử trên hai cấu hình màn hình khác nhau; kiểm tra độ nét và mask của launcher icon. Nếu có Android 13+ với launcher tương thích, kiểm tra thêm biểu tượng theo theme.
7. Ghi nhận kết quả bằng ảnh chụp icon ngoài launcher, ảnh chụp màn hình Compose và bảng liệt kê nguồn ảnh/kích thước thực tế bạn đã sử dụng.

### Tiêu chí tự đánh giá

| Mục | Đạt khi |
| --- | --- |
| Tính đầy đủ | Có foreground, background và monochrome; icon chạy được trên API mục tiêu. |
| Tên và vị trí | Các tệp nằm đúng `mipmap-*` / `drawable-*`, Manifest tham chiếu chính xác. |
| Density | Kích thước ảnh 80 dp tính đúng theo các hệ số mdpi 1, hdpi 1,5, xhdpi 2, xxhdpi 3. |
| Chất lượng đồ họa | Logo chính không bị cắt, các cạnh không nhòe rõ rệt, nền không bị hở. |
| Tích hợp Compose | `R.drawable.lesson_cover` hoạt động trên thiết bị, hiển thị với `Modifier.size(80.dp)`. |
| Hiểu khái niệm | Bạn giải thích được vì sao launcher icon dùng `mipmap`, còn ảnh UI dùng `drawable`. |

### Tự đối chiếu phép tính

Nếu bạn chọn thiết kế ảnh giao diện **80 dp**, các kích thước tương ứng phải là:

```text
mdpi:   80 × 1   =  80 px
hdpi:   80 × 1.5 = 120 px
xhdpi:  80 × 2   = 160 px
xxhdpi: 80 × 3   = 240 px
```

Với **legacy launcher icon 48 dp**, độ phân giải ở xxhdpi là **144 × 144 px**; với **adaptive layer 108 dp**, độ phân giải tương đương nếu xuất bitmap ở xxhdpi là **324 × 324 px**. Không tráo hai giá trị khi xuất thiết kế.

## 12. Câu hỏi tự kiểm tra

**1. Tại sao trong Compose ghi `80.dp` mà ảnh source có nhiều kích thước pixel?**  
`dp` mô tả kích thước giao diện độc lập mật độ; các bitmap có số pixel khác nhau giúp Android chọn dữ liệu đủ sắc nét khi hiển thị cùng kích thước logic.

**2. Có thể chỉ lưu một SVG trong `drawable` và dùng trực tiếp không?**  
Không theo cơ chế drawable XML thông thường của Android. Hãy chuyển SVG hỗ trợ sang **VectorDrawable XML** bằng Android Studio hoặc dùng giải pháp tải hình riêng phù hợp.

**3. Tại sao launcher icon nằm trong `mipmap`, không phải `drawable`?**  
Launcher có thể cần icon ở tỷ lệ lớn hơn density bucket mặc định; nhóm `mipmap` được Android khuyến nghị để lưu các bản launcher icon tương ứng.

**4. Adaptive icon khác legacy icon ở đâu?**  
Adaptive gồm foreground/background, được launcher áp mask và có thể hỗ trợ hiệu ứng; legacy là ảnh biểu tượng phẳng truyền thống theo mật độ.

**5. Vùng 108 × 108 dp có phải đặt logo sát mép cho thật lớn không?**  
Không. Phần ngoài canvas phục vụ cắt mask/hiệu ứng; logo quan trọng nên nằm trong vùng an toàn trung tâm, tối đa khoảng 66 × 66 dp theo hướng dẫn thiết kế.

**6. `drawable-nodpi` có tự giải quyết vấn đề icon nhòe không?**  
Không. Nó yêu cầu Android không density-scale bitmap khi nạp, nhưng không biến ảnh độ phân giải thấp thành ảnh nét khi render lớn.

**7. Muốn hiển thị icon một màu theo theme, chỉ đổi màu `background` có đủ không?**  
Không. Cần lớp `monochrome` để thể hiện logo theo cơ chế themed icons; còn phụ thuộc phiên bản Android, launcher và lựa chọn người dùng.

**8. Có cần upload ảnh Google Play 512 × 512 px vào `mipmap` không?**  
Không. Biểu tượng cửa hàng là một asset của **Play Console/store listing**; launcher icon đóng gói trong ứng dụng sử dụng `mipmap` và được Manifest tham chiếu.

## 13. Tài liệu chính thức để tham khảo

Tính năng launcher và công cụ Android Studio tiếp tục thay đổi theo phiên bản. Khi giao diện khác hướng dẫn trong bài, đối chiếu tài liệu của Android Developers:

- [Adaptive icons](https://developer.android.com/develop/ui/compose/system/icon_design_adaptive) — foreground/background/monochrome, canvas 108 dp, vùng an toàn và biểu tượng theo theme.
- [Create app icons in Android Studio](https://developer.android.com/studio/write/create-app-icons) — Image Asset Studio, tạo launcher icon thích ứng và legacy.
- [Support different pixel densities](https://developer.android.com/training/multiscreen/screendensities) — dp, sp, các nhóm mật độ, bitmap và vector.
- [App resources overview](https://developer.android.com/guide/topics/resources/providing-resources) — cấu trúc `res/`, qualifier và quy tắc Android lựa chọn tài nguyên.
- [Create a vector drawable](https://developer.android.com/studio/write/vector-asset-studio) — nhập ảnh vector bằng Android Studio.
- [Change the app icon — Android Basics with Compose](https://developer.android.com/codelabs/basic-android-kotlin-compose-training-change-app-icon) — ví dụ thực hành từ tài nguyên `mipmap` đến icon hiển thị trên thiết bị.

**Kết quả cần nhớ:** Hãy **thiết kế theo dp, xuất bitmap theo mật độ, dùng vector khi phù hợp, tạo adaptive icon gồm đúng các lớp và để Android chọn resource qua qualifier**. Khi Manifest trỏ đúng launcher icon và Compose tham chiếu đúng tài nguyên UI, ứng dụng giữ được hình ảnh rõ ràng trên nhiều thiết bị mà không cần viết nhánh xử lý thủ công cho từng mật độ.
