# Quản lý resource ảnh, biểu tượng, font và chuỗi văn bản

## 1. Vì sao resource là một phần của kiến trúc ứng dụng?

Trong dự án di động, **resource (tài nguyên ứng dụng)** là những thành phần được đóng gói hoặc tham chiếu để giao diện hiển thị và truyền đạt thông tin: ảnh, biểu tượng, phông chữ, chuỗi văn bản, màu, âm thanh và nhiều loại nội dung khác. Bài này tập trung vào **ảnh, biểu tượng, font và chuỗi văn bản** trên Android và iOS.

Một màn hình có thể chạy đúng về logic nhưng vẫn gây trải nghiệm kém nếu ảnh mờ trên màn hình mật độ cao, icon khó nhận biết, chữ bị cắt khi người dùng tăng cỡ font hoặc thông báo lỗi được viết cố định bằng một ngôn ngữ. Resource cũng ảnh hưởng **kích thước gói cài đặt, mức sử dụng bộ nhớ, khả năng tiếp cận, bảo trì và tốc độ phát hành**.

Trong quá trình thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, cần quản lý resource như một phần của sản phẩm chứ không phải “tệp hình bổ sung”. Nếu chọn Flutter, React Native hoặc phương án đa nền tảng, nhiều tài nguyên có thể dùng chung, nhưng app icon, cấu hình font, bản địa hóa và đóng gói iOS/Android vẫn phải được kiểm tra trên từng nền tảng.

**Sau bài học, người học có thể:**

1. Phân biệt resource được đóng gói, nội dung tải từ mạng và dữ liệu người dùng tạo ra.
2. Tổ chức ảnh, icon, font và chuỗi văn bản theo cấu trúc Android và iOS.
3. Chọn định dạng, độ phân giải, biến thể sáng/tối và cơ chế co giãn phù hợp.
4. Sử dụng chuỗi đa ngôn ngữ, biến số, số nhiều và định dạng theo vùng mà không viết cố định trong UI.
5. Đánh giá chi phí kích thước gói, bộ nhớ, khả năng tiếp cận, bản quyền và rủi ro bảo trì.
6. Kiểm thử tính đầy đủ của resource trên thiết bị Android/iOS và nhiều ngôn ngữ.

## 2. Phân loại và xác định nguồn sở hữu tài nguyên

| Nhóm tài nguyên | Ví dụ | Nguồn sở hữu và cách cập nhật | Lưu ý chính |
|---|---|---|---|
| **Bundled image** | Ảnh hướng dẫn sử dụng, ảnh trạng thái trống | Đi cùng phiên bản ứng dụng | Có thể dùng ngoại tuyến nhưng làm tăng gói cài đặt. |
| **UI icon** | Tìm kiếm, thêm ảnh, quay lại, cảnh báo | Thư viện biểu tượng hoặc asset của dự án | Phải đồng nhất ngữ nghĩa, kích thước và tương phản. |
| **App icon** | Biểu tượng hiển thị trên màn hình chính | Asset và cấu hình nền tảng | Có yêu cầu đóng gói riêng, không giống icon trong UI. |
| **Font** | Font thương hiệu, bộ font cho ngôn ngữ đặc thù | Font hệ thống hoặc font được cấp quyền phân phối | Phải hỗ trợ chữ tiếng Việt và phóng to chữ. |
| **UI string** | “Lưu bản nháp”, “Chờ đồng bộ” | Bản dịch theo ngôn ngữ, thường gắn với khóa định danh | Không ghép câu tùy tiện từ nhiều mảnh. |
| **Remote image** | Ảnh sản phẩm từ API | Máy chủ/CDN; ứng dụng tải và cache | Cần fallback, kiểm soát kích thước và quyền riêng tư. |
| **User-generated media** | Ảnh chụp hư hỏng do người dùng đính kèm | Bộ nhớ ứng dụng/tệp của người dùng | Không đưa vào bundled resources; phải quản lý quyền, lưu bền vững và đồng bộ riêng. |

Một nguyên tắc quan trọng: **ảnh do người dùng chụp không trở thành resource trong thư mục build**. Nó là dữ liệu động có vòng đời, quyền truy cập và chính sách lưu trữ riêng. Tương tự, một tấm ảnh tải từ API không nên bị coi là ảnh luôn sẵn có khi mất mạng nếu chưa có cơ chế cache hoặc lưu ngoại tuyến được xác định rõ.

### 2.1. Sơ đồ luồng resource

~~~mermaid
flowchart TD
    A["Nhu cầu giao diện / nội dung"] --> B{"Tài nguyên có thay đổi theo người dùng?"}
    B -- "Không" --> C{"Dùng sẵn trong OS hoặc bộ UI?"}
    C -- "Có" --> D["Biểu tượng/font hệ thống phù hợp"]
    C -- "Không" --> E["Resource đóng gói cùng ứng dụng"]
    E --> F["Kiểm tra biến thể, bản dịch và bản quyền"]
    B -- "Có" --> G{"Cần truy cập khi offline?"}
    G -- "Có" --> H["Lưu/caching có chính sách và bảo vệ dữ liệu"]
    G -- "Không" --> I["Tải theo nhu cầu + placeholder + lỗi"]
    D --> J["Build, kiểm thử và phát hành"]
    F --> J
    H --> J
    I --> J
~~~

## 3. Tổ chức resource theo quy ước Android và iOS

### 3.1. Android: thư mục **res/** và các biến thể cấu hình

Trong một dự án Android sử dụng hệ thống resource tiêu chuẩn, tài nguyên thường nằm trong thư mục **app/src/main/res/** hoặc bộ source set tương ứng:

~~~text
app/src/main/
  res/
    drawable/                 Ảnh/VectorDrawable dùng trong UI
    drawable-night/           Biến thể drawable cho giao diện tối nếu cần
    drawable-nodpi/           Tệp không muốn Android tự scale theo density
    mipmap-anydpi-v26/        Định nghĩa icon thích ứng (adaptive icon)
    mipmap-hdpi/              Ảnh/icon theo density nếu dùng
    mipmap-xhdpi/
    font/                     Font đóng gói theo hệ resource
    values/
      strings.xml             Chuỗi mặc định (fallback)
      colors.xml              Màu nếu dùng resource màu
    values-vi/
      strings.xml             Chuỗi tiếng Việt
    values-en/
      strings.xml             Chuỗi tiếng Anh nếu dự án cần
~~~

**Đây là cây thư mục minh họa:** không phải dự án nào cũng có đủ các thư mục trên. Với Jetpack Compose, hình ảnh và font có thể vẫn sử dụng hệ resource Android; màu và typography có thể được định nghĩa bằng Kotlin. Không cần tạo mọi thư mục nếu sản phẩm chưa sử dụng.

Tên resource Android thường phải **viết thường, dùng chữ số và dấu gạch dưới**, ví dụ **ic_add_photo**, **illustration_empty_reports**, **inspection_title**. Tên không nên thay đổi tùy tiện vì mã nguồn có thể tham chiếu qua **R.drawable...**, **R.string...** hoặc **R.font...**. Hệ thống chọn biến thể resource dựa trên cấu hình như locale, mật độ màn hình, giao diện tối và các điều kiện hỗ trợ khác.

Một lưu ý quan trọng về phương án dự phòng (*fallback*): cần có resource mặc định thích hợp để ứng dụng vẫn hoạt động khi không có biến thể cho một cấu hình. Khi thay đổi tên hoặc xóa một tệp, kiểm tra các nơi tham chiếu và biến thể của nó; tránh chỉ xóa bản tiếng Anh rồi làm lỗi ngôn ngữ khác.

### 3.2. iOS: Asset Catalog, String Catalog và bundle

Trong Xcode, **Asset Catalog** (thường là tệp **Assets.xcassets**) dùng quản lý ảnh, app icon, màu và một số loại asset khác. Mỗi **Image Set** có tên logic để SwiftUI/UIKit truy cập, có thể khai báo ảnh cho các scale hoặc giao diện khác nhau. **App Icon Set** là loại asset riêng với quy tắc đóng gói tương ứng.

Một cấu trúc dự án minh họa:

~~~text
FieldNotes/
  Assets.xcassets/
    AppIcon.appiconset/        Biểu tượng ứng dụng
    EmptyReports.imageset/    Ảnh trạng thái trống
    StatusWarning.imageset/   Ảnh cảnh báo riêng của sản phẩm
  Localizable.xcstrings       String Catalog, nếu dùng
  Fonts/
    BrandSans-Regular.ttf     Font tùy biến, nếu giấy phép cho phép
    BrandSans-Bold.ttf
  Views/
    ReportsView.swift
~~~

Trong dự án thật, file/folder có thể được quản lý dưới dạng nhóm Xcode hoặc folder reference; mục tiêu là **tên asset rõ nghĩa và được gắn đúng target**. Tệp **.xcstrings** là định dạng String Catalog có thể quản lý các bản dịch và biến thể; một số dự án iOS cũ vẫn dùng **Localizable.strings** và **.stringsdict**. Không cần đổi toàn bộ hệ thống bản địa hóa cũ chỉ để đổi định dạng nếu không có lý do kỹ thuật.

### 3.3. Đối chiếu Android và iOS

| Nhu cầu | Android | iOS |
|---|---|---|
| Hình ảnh dùng trong UI | **res/drawable**, VectorDrawable, một số ảnh qua asset khác | **Image Set** trong Asset Catalog, ảnh được bundle theo cấu hình |
| Biểu tượng ứng dụng | Thường cấu hình qua **mipmap** và adaptive icon, manifest | **AppIcon** trong Asset Catalog và cấu hình target |
| Biểu tượng hệ thống | Material Symbols/Icons hoặc VectorDrawable | SF Symbols khi phù hợp, hoặc ảnh riêng |
| Font đóng gói | **res/font** hoặc asset/font phù hợp | Font trong bundle, đăng ký theo cấu hình cần thiết |
| Chuỗi bản địa hóa | **res/values/strings.xml** và thư mục qualifier locale | **String Catalog** hoặc **.strings/.stringsdict** |
| Quy tắc số nhiều | Resource **plurals** theo locale | Plural variations trong String Catalog hoặc cơ chế tương đương |
| Giao diện tối | Resource qualifier **-night** hoặc theme/tint | Asset appearance hoặc màu động theo môi trường |

**Tên tệp và API cụ thể có thể thay đổi theo framework, Xcode/Android Gradle Plugin và phiên bản OS.** Giữ quy tắc tổ chức và kiểm thử nhất quán, không gắn chất lượng chỉ vào một cấu trúc thư mục duy nhất.

## 4. Ảnh: chọn định dạng, kích thước và biến thể

### 4.1. Raster và vector

| Loại | Đặc điểm | Nên dùng khi |
|---|---|---|
| **PNG** | Ảnh raster không mất dữ liệu, hỗ trợ trong suốt | Giao diện có vùng trong suốt, hình cần rìa rõ hoặc ảnh không phù hợp nén mất dữ liệu. |
| **JPEG** | Nén mất dữ liệu, không hỗ trợ độ trong suốt thông thường | Ảnh chụp, ảnh lớn ít cần nền trong suốt. |
| **WebP/định dạng hiện đại** | Có thể giảm dung lượng so với một số ảnh raster truyền thống | SDK và phiên bản thiết bị mục tiêu hỗ trợ, đã thử chất lượng, decoding và packaging. |
| **VectorDrawable (Android)** | Hình dạng vector được biểu đạt theo dạng Android hỗ trợ | Icon và hình đơn giản cần co giãn sắc nét. |
| **PDF vector/SF Symbols (iOS)** | Tài nguyên vector hỗ trợ qua công cụ/nền tảng Apple | Icon hoặc hình phù hợp với khả năng của Asset Catalog/SwiftUI/UIKit. |

Không đưa tệp **SVG** vào **res/drawable** rồi mặc định nghĩ Android xử lý nó như VectorDrawable. Android Studio có công cụ nhập/chuyển đổi vector phù hợp với tập tính năng hỗ trợ; một số SVG phức tạp cần raster hóa hoặc công cụ riêng. Trên iOS, không nên suy ra mọi SVG đều được Image Set hỗ trợ như một ảnh SwiftUI gốc; chọn định dạng asset và đường xử lý mà toolchain hỗ trợ.

Ảnh raster lớn dùng làm icon thường lãng phí dung lượng và có thể mờ khi phóng to. Trái lại, ảnh chụp nhiều màu thường không phù hợp biểu diễn bằng vector. **Chọn theo loại nội dung và hành vi hiển thị**, không dựa vào định dạng “mới nhất”.

### 4.2. Mật độ màn hình: px, dp, pt và scale

- **Pixel (px):** số điểm ảnh thật trong tệp hoặc trên màn hình vật lý.
- **Density-independent pixel (dp) trên Android:** đơn vị bố cục trừu tượng theo density, khác với pixel thực.
- **Scale-independent pixel (sp) trên Android:** thường dùng cho cỡ chữ, kết hợp hệ số font của người dùng.
- **Point (pt) trên iOS:** đơn vị bố cục logic; số pixel thực phụ thuộc scale thiết bị.
- **Scale 1x/2x/3x trên iOS:** mô tả biến thể raster tương ứng với kích thước hiển thị logic trong hệ thống asset.

Ví dụ ảnh hiển thị với bề rộng logic **24 pt** trên một thiết bị iOS có scale **3x** cần tài nguyên raster khoảng **72 px** theo chiều ngang nếu muốn khớp mật độ 1:1 trong trường hợp đơn giản. Đây là **ví dụ hình học** chứ không phải quy tắc mọi ảnh đều phải có chính xác số pixel đó. Trên Android, bề rộng bố cục 24 dp không tương đương cố định với 24 px; hệ thống lựa chọn và scale resource theo density.

Không khai báo kích thước UI dựa vào pixel của tệp ảnh. Đặt kích thước hiển thị theo đơn vị bố cục, dùng asset đủ độ phân giải và kiểm thử trên máy có density khác nhau.

### 4.3. Biến thể theo giao diện và ngữ cảnh

Một ảnh có thể cần nhiều phiên bản:

- **Light/dark:** icon hoặc ảnh không đọc được trên nền tối có thể cần asset khác hoặc màu tint động.
- **Kích thước/định hướng:** ảnh minh họa dài có thể không phù hợp tablet hoặc màn hình ngang.
- **Ngôn ngữ:** ảnh có chữ trong hình làm việc dịch thuật khó hơn; ưu tiên đặt chữ bằng resource văn bản riêng.
- **Trạng thái:** loading, empty, offline, error, success; tránh dùng một hình mơ hồ cho mọi trạng thái.
- **Khả năng tiếp cận:** ảnh mang thông tin cần tên/nội dung thay thế; ảnh trang trí cần được đánh dấu phù hợp để không làm trình đọc màn hình nói thừa.

Trên Android có thể dùng **drawable-night** cho biến thể theo chế độ tối. Trên iOS, **Image Set** có thể khai báo biến thể theo appearance nếu loại asset và toolchain hỗ trợ. Đối với icon một màu, **tint theo theme** thường tiết kiệm hơn tạo nhiều tệp gần giống nhau.

### 4.4. Cách hiển thị ảnh trong UI

Ví dụ Android với Jetpack Compose (giả định đã có resource tên **illustration_empty_reports**):

~~~kotlin
@Composable
fun EmptyReportsIllustration() {
    Image(
        painter = painterResource(id = R.drawable.illustration_empty_reports),
        contentDescription = stringResource(R.string.empty_reports_illustration_description),
        modifier = Modifier.size(160.dp),
        contentScale = ContentScale.Fit
    )
}
~~~

Các import Compose/Material, cấu hình theme và resource được sử dụng phải tồn tại trong project. Nếu ảnh chỉ trang trí, **contentDescription = null** là lựa chọn phù hợp trong nhiều trường hợp; nếu mang thông tin, phải dùng mô tả dễ hiểu và bản địa hóa. Không gắn một mô tả dài chỉ lặp lại toàn bộ chữ ngay cạnh ảnh.

Ví dụ SwiftUI trên iOS (giả định có Image Set tên **EmptyReports**):

~~~swift
import SwiftUI

struct EmptyReportsIllustration: View {
    var body: some View {
        Image("EmptyReports")
            .resizable()
            .scaledToFit()
            .frame(maxWidth: 160)
            .accessibilityLabel(Text("empty_reports_image_description"))
    }
}
~~~

Trong ứng dụng thực, chuỗi **empty_reports_image_description** phải có trong hệ bản địa hóa; nếu ảnh mang tính trang trí, có thể ẩn khỏi trình đọc màn hình bằng API accessibility phù hợp.

## 5. Biểu tượng: UI icon khác app icon

### 5.1. Icon trong giao diện

UI icon phục vụ thao tác và thông tin trong ứng dụng, ví dụ **thêm ảnh, xóa nháp, xem bản đồ, cảnh báo hoặc đồng bộ**. Một icon có thể được vẽ bằng VectorDrawable, Material icon, SF Symbol hoặc asset riêng. Cần xác định:

1. **Ngữ nghĩa:** hình có mô tả đúng hành động không, có dễ nhầm với thao tác khác không?
2. **Kích thước hiển thị và vùng chạm:** icon có thể nhỏ về hình nhưng điều khiển phải dễ bấm trên thiết bị cảm ứng.
3. **Độ tương phản:** có nhận biết được trong light/dark, trạng thái disabled và chế độ tương phản cao không?
4. **Khả năng tiếp cận:** nút chỉ có icon phải có nhãn dành cho người dùng/trình đọc màn hình.
5. **Tính nhất quán:** nét, độ dày, phong cách fill/outline và vị trí thông báo phải theo hệ thiết kế.

Ví dụ với SF Symbols trong SwiftUI:

~~~swift
Button {
    // Mở luồng chọn ảnh phù hợp với ứng dụng.
} label: {
    Image(systemName: "camera")
}
.accessibilityLabel(Text("add_photo_action"))
~~~

Tên symbol phải tồn tại trên phiên bản hệ điều hành được hỗ trợ; các symbol mới có thể không sẵn có trên phiên bản iOS cũ. Nếu icon không có symbol tương ứng hoặc phụ thuộc vào bộ icon riêng của thương hiệu, dùng asset của dự án.

Đối với Android, có thể dùng icon từ bộ Material phù hợp với framework hoặc VectorDrawable riêng, đồng thời gắn **contentDescription**/ngữ nghĩa thích hợp cho nút. Không nhét text vào ảnh icon khi có thể dùng resource chuỗi riêng.

### 5.2. App icon trên Android

**App icon** xuất hiện ở launcher, tìm kiếm ứng dụng và một số vị trí hệ thống. Nó không chỉ là hình hiển thị trong giao diện ứng dụng.

Trên Android hiện đại, **adaptive icon** có thể gồm lớp foreground và background; launcher có thể áp dụng mặt nạ hình dạng khác nhau. Tùy phiên bản Android, icon đơn sắc (*monochrome*) còn được dùng trong chế độ themed icons khi cấu hình phù hợp.

Các cấu hình thường liên quan đến:

- **mipmap-anydpi-v26** cho định nghĩa adaptive icon.
- **mipmap-*** cho các biến thể mật độ hoặc fallback khi cần.
- Tham chiếu icon trong **AndroidManifest.xml** qua thuộc tính phù hợp.
- Kiểm thử icon trên nhiều launcher, nền sáng/tối, hình dạng mặt nạ và kích thước.

Không đặt nội dung quan trọng sát mép foreground vì launcher có thể cắt theo mặt nạ. Tên tài nguyên icon và yêu cầu xuất bản cụ thể cần đối chiếu với công cụ Android Studio, target SDK và quy định cửa hàng ứng dụng tại thời điểm phát hành.

### 5.3. App icon trên iOS

iOS dùng cấu hình **App Icon Set** trong Asset Catalog. Xcode có thể có biểu mẫu asset và biến thể icon tùy phiên bản/SDK, bao gồm kích thước và appearance được hỗ trợ. Hãy để Asset Catalog chỉ rõ ô nào cần asset, không tự lấy một danh sách kích cỡ cũ rồi áp dụng cho mọi phiên bản Xcode.

Kiểm thử icon ở màn hình chính, trong tìm kiếm và các chế độ hiển thị liên quan. Đảm bảo icon đáp ứng yêu cầu nền tảng và không làm người dùng hiểu nhầm đây là biểu tượng của một sản phẩm khác. **Biểu tượng xuất hiện trên App Store** còn có thể chịu yêu cầu riêng của quy trình phân phối; cần kiểm tra hướng dẫn hiện hành khi chuẩn bị phát hành.

### 5.4. Những khác biệt cần nhớ

| Câu hỏi | UI icon | App icon |
|---|---|---|
| Dùng ở đâu? | Trên nút, hàng, trạng thái trong ứng dụng | Launcher, Home Screen và khu vực hệ thống/cửa hàng |
| Có cần nhãn accessibility? | Thường cần nếu icon truyền nghĩa hoặc là điều khiển | Tên ứng dụng và thông tin hệ thống được xử lý khác |
| Được tint theo màu theme? | Nhiều icon đơn sắc có thể tint | Phải tuân thủ quy tắc app icon của OS |
| Cấu hình đóng gói riêng? | Resource/asset thông thường | Asset/manifest/target chuyên biệt |
| Có thể dùng lại một tệp cho mọi nơi? | Chỉ nếu đảm bảo mục đích và hiển thị | Không nên giả định tương đương với UI icon |

## 6. Font: hỗ trợ thương hiệu nhưng giữ khả năng đọc

### 6.1. Nên dùng font hệ thống hay font tùy chỉnh?

**Font hệ thống** thường có ưu điểm là đọc tốt, được tối ưu cho nền tảng, hỗ trợ nhiều ngôn ngữ và tích hợp với cơ chế thay đổi cỡ chữ. Font thương hiệu mang lại tính nhất quán thiết kế nhưng tăng việc quản lý file, giấy phép, độ phủ ký tự và khả năng tiếp cận.

Trước khi thêm font tùy chỉnh:

- Kiểm tra **giấy phép** cho phép nhúng và phân phối trong ứng dụng.
- Kiểm tra có dấu tiếng Việt đầy đủ, dấu kết hợp, chữ hoa/thường và các ký tự người dùng có thể nhập.
- Xác định các trọng lượng thực sự được cung cấp, tránh giả định mọi font có đủ Regular/Medium/Bold/Italic.
- Cân nhắc số file, mức dung lượng và cơ chế fallback sang font hệ thống khi thiếu glyph.
- Thử **Dynamic Type trên iOS** và **font scaling trên Android**, cả giao diện ngang và màn hình nhỏ.

### 6.2. Font trên Android

Android có thể đóng gói font trong **res/font/**. Tên resource cần tuân thủ quy ước như **brand_regular.ttf** hoặc **brand_bold.ttf**. Có thể khai báo font family bằng XML hoặc tạo bằng code tùy hệ giao diện.

Ví dụ khai báo nhóm font trong Jetpack Compose, giả định đã có hai file tương ứng:

~~~kotlin
val BrandFontFamily = FontFamily(
    Font(R.font.brand_regular, FontWeight.Normal),
    Font(R.font.brand_bold, FontWeight.Bold)
)

@Composable
fun ReportHeading() {
    Text(
        text = stringResource(R.string.reports_title),
        fontFamily = BrandFontFamily,
        fontWeight = FontWeight.Bold,
        fontSize = 20.sp
    )
}
~~~

Đây là minh họa về cách tham chiếu resource; project cần import Compose và có hai font thực tế. Trong hệ thiết kế hoàn chỉnh, nên định nghĩa typography tập trung thay vì lặp lại kích cỡ và font trong từng màn hình. Khi cỡ chữ người dùng tăng, giao diện cần **cho phép xuống dòng hoặc nở chiều cao**, tránh giữ khung text có chiều cao cố định làm cắt chữ.

### 6.3. Font trên iOS

Trên iOS, font tùy chỉnh cần được thêm đúng vào bundle của target và **đăng ký theo cơ chế hỗ trợ**, thường qua cấu hình **Fonts provided by application (UIAppFonts)** trong Info.plist. Tên dùng trong code có thể là **tên nội bộ/PostScript name của font**, không nhất thiết trùng tên tệp. Có thể kiểm tra tên đã đăng ký bằng API font phù hợp khi gỡ lỗi.

Ví dụ SwiftUI cho font hệ thống, ưu tiên tích hợp Dynamic Type:

~~~swift
Text("reports_title")
    .font(.system(.headline, design: .default))
    .lineLimit(nil)
~~~

Với font tùy chỉnh, SwiftUI có các API giúp **scale theo text style** tương ứng ở các phiên bản hệ điều hành được hỗ trợ. Không nên mặc định dùng một kích thước cố định rồi chỉ thêm **.minimumScaleFactor** để ép mọi bản dịch vừa một dòng. Bản dịch dài và Dynamic Type nên được xử lý bằng layout co giãn phù hợp.

### 6.4. Checklist font dành cho tiếng Việt và đa ngôn ngữ

| Kiểm tra | Dấu hiệu đạt | Nếu không đạt |
|---|---|---|
| Dấu tiếng Việt | Các chữ như “Đã đồng bộ”, “Cập nhật”, “Ảnh hiện trường” hiển thị đúng | Chọn bộ font đầy đủ glyph hoặc fallback rõ ràng. |
| Kết hợp Unicode | Chuỗi dùng ký tự tổ hợp và ký tự dựng sẵn vẫn hiển thị chính xác | Kiểm tra font shaping/normalization, không xử lý chuỗi bằng cắt byte. |
| Độ cao dòng | Dấu trên/dưới không bị cắt | Tăng khoảng dòng hoặc bỏ chiều cao cố định. |
| Font lớn | Nội dung quan trọng vẫn đọc được khi tăng cỡ chữ | Cho xuống dòng, cuộn và điều chỉnh bố cục. |
| Font đậm/nghiêng | Đúng trọng lượng và không gây layout bất ngờ | Đăng ký các weight thật sự hoặc dùng hệ thống. |
| Ngôn ngữ khác | Không hiện ô vuông do thiếu ký tự | Kiểm tra fallback và ngôn ngữ mục tiêu. |

## 7. Chuỗi văn bản: không viết cứng nội dung giao diện

Chuỗi văn bản là resource phải được quản lý từ đầu nếu sản phẩm có thể phục vụ nhiều vùng/ngôn ngữ. Tránh viết trực tiếp nội dung hiển thị bằng một ngôn ngữ vào UI, chẳng hạn nút “Lưu báo cáo”, thông báo “Không có mạng” hoặc nhãn trạng thái “Chờ đồng bộ”.

**Một khóa chuỗi nên diễn đạt ý nghĩa ổn định**, ví dụ **inspection_save_draft**, **sync_pending**, **camera_permission_rationale**, thay vì **text1**, **label_ok2** hoặc tên bắt chước một câu tiếng Anh dài. Khi cần phân biệt hai ngữ cảnh, nên có hai khóa khác nhau dù bản dịch ban đầu giống nhau; từ “Open” cho trạng thái cửa và hành động “Open file” có thể dịch khác nhau.

### 7.1. Android: strings.xml và thư mục locale

Ví dụ mặc định tiếng Anh tại **res/values/strings.xml**:

~~~xml
<resources>
    <string name="app_name">Field Notes</string>
    <string name="reports_title">Reports</string>
    <string name="save_draft">Save draft</string>
    <string name="sync_pending">Waiting to sync</string>
    <string name="empty_reports_illustration_description">No reports available</string>
    <string name="welcome_user">Hello, %1$s!</string>

    <plurals name="pending_reports_count">
        <item quantity="one">%1$d report waiting to sync</item>
        <item quantity="other">%1$d reports waiting to sync</item>
    </plurals>
</resources>
~~~

Ví dụ tiếng Việt tại **res/values-vi/strings.xml**:

~~~xml
<resources>
    <string name="app_name">Field Notes</string>
    <string name="reports_title">Báo cáo</string>
    <string name="save_draft">Lưu bản nháp</string>
    <string name="sync_pending">Chờ đồng bộ</string>
    <string name="empty_reports_illustration_description">Chưa có báo cáo</string>
    <string name="welcome_user">Xin chào, %1$s!</string>

    <plurals name="pending_reports_count">
        <item quantity="other">%1$d báo cáo đang chờ đồng bộ</item>
    </plurals>
</resources>
~~~

**Giải thích:** hệ thống Android dùng cấu hình locale để chọn giá trị thích hợp, còn thư mục **values/** giữ resource mặc định khi thiếu bản dịch tương ứng. Phân loại số nhiều của một ngôn ngữ không nhất thiết có đủ các nhánh như tiếng Anh. Với tiếng Việt, ví dụ này chỉ dùng **other**; không sao chép số lượng **one/other** từ tiếng Anh sang mọi ngôn ngữ.

Trong Jetpack Compose, tham chiếu:

~~~kotlin
@Composable
fun PendingReportsLabel(count: Int) {
    Column {
        Text(text = stringResource(R.string.sync_pending))
        Text(
            text = pluralStringResource(
                R.plurals.pending_reports_count,
                count,
                count
            )
        )
    }
}
~~~

Tham số **count** đầu tiên sau ID dùng để **chọn loại số nhiều**; tham số tiếp theo dùng để **thay chỗ trống %1$d**. Trong Android Views, có thể dùng **resources.getQuantityString(...)** với số lượng và đối số định dạng tương ứng.

**Đừng ghép câu như** số lượng + khoảng trắng + “báo cáo” + “đang chờ đồng bộ” vì trật tự từ và cách chia số nhiều khác nhau giữa các ngôn ngữ. Dùng resource định dạng và nhánh plural.

### 7.2. iOS: String Catalog và SwiftUI

Trong Xcode hiện đại, dự án có thể sử dụng **String Catalog** (thường là **Localizable.xcstrings**) để quản lý các khóa và bản dịch. Xcode có khả năng trích xuất nhiều chuỗi từ mã được viết theo cơ chế bản địa hóa, đồng thời hỗ trợ biến thể và số nhiều theo các tính năng mà phiên bản công cụ cung cấp.

Với SwiftUI, một chuỗi literal trong **Text** thường được hiểu là khóa hoặc nguồn chuỗi có thể bản địa hóa:

~~~swift
import SwiftUI

struct ReportsView: View {
    var body: some View {
        VStack(spacing: 12) {
            Text("reports_title")
            Text("sync_pending")
            Button("save_draft") {
                // Lưu dữ liệu ở lớp xử lý nghiệp vụ.
            }
        }
    }
}
~~~

Các khóa **reports_title**, **sync_pending**, **save_draft** cần được tạo và cung cấp bản dịch trong tài nguyên bản địa hóa. Khi tạo một chuỗi ngoài **Text/Button**, có thể dùng API bản địa hóa như **String(localized:)** theo cơ chế SDK tương ứng, thay vì hard-code:

~~~swift
let message = String(localized: "sync_pending")
~~~

Trong dự án cũ dùng **Localizable.strings**, có thể sử dụng **NSLocalizedString**; với số nhiều, dùng **.stringsdict** hoặc cơ chế plural của String Catalog. Khi nội suy số lượng trong SwiftUI, cần thiết lập **plural variation** đúng trong catalog và kiểm tra trên thiết bị với từng ngôn ngữ, không giả định một chuỗi có số luôn đúng ngữ pháp.

### 7.3. Những quy tắc giúp bản dịch dễ bảo trì

| Vấn đề | Cách làm |
|---|---|
| Một từ có nhiều nghĩa | Dùng khóa phân biệt ngữ cảnh và thêm ghi chú cho người dịch. |
| Chứa tên người, số lượng, thời gian | Dùng placeholder/interpolation và định dạng theo locale. |
| Ngôn ngữ có số nhiều khác nhau | Dùng plural rules của nền tảng, kiểm thử các giá trị 0, 1, 2, 5 và trường hợp lớn. |
| Thứ tự từ khác nhau | Đưa cả câu vào một đơn vị dịch; không nối các mảnh câu. |
| Dấu nháy, dấu & hoặc ký tự XML | Escape theo cú pháp định dạng resource, giữ phần văn bản hiển thị chính xác. |
| Ngôn ngữ viết từ phải sang trái | Kiểm thử hướng bố cục, icon điều hướng và chuỗi trộn chữ/số. |
| Văn bản kéo dài khi dịch | Cho layout co giãn, xuống dòng; kiểm thử giả lập bản dịch dài. |
| Người dùng đổi ngôn ngữ | Đọc lại resource theo cấu hình hiện tại và quản lý hành vi refresh UI phù hợp. |
| Thiếu bản dịch | Dùng fallback rõ ràng, báo thiếu khóa trong kiểm thử hoặc quy trình release. |

Không sử dụng nội dung người dùng nhập trực tiếp làm **khóa resource**. Khóa bản địa hóa là hằng logic do nhóm phát triển quản lý; nội dung động phải là dữ liệu truyền vào template đã được kiểm soát.

## 8. Số, ngày giờ, tiền tệ và văn bản hai chiều

Resource chuỗi chỉ là một phần của bản địa hóa (*localization*). Một ứng dụng Việt–Anh có thể cần thay đổi:

- **Số và dấu phân tách:** các locale có cách dùng dấu thập phân, phân nhóm chữ số khác nhau.
- **Ngày giờ:** thứ tự ngày/tháng/năm và định dạng 12/24 giờ có thể khác.
- **Tiền tệ:** ký hiệu, vị trí ký hiệu và số chữ số thập phân tùy loại tiền.
- **Đơn vị:** km/mile, °C/°F hoặc đơn vị sản phẩm theo yêu cầu người dùng.
- **Hướng đọc:** giao diện và icon chỉ hướng cần xem xét khi hỗ trợ ngôn ngữ RTL.

Thay vì tạo một chuỗi cố định “15/12/2026 08:30” và dùng cho tất cả người dùng, hãy **lưu thời điểm dưới dạng dữ liệu chuẩn** và định dạng khi hiển thị theo locale, múi giờ và ý nghĩa nghiệp vụ. Nếu cần truyền thời gian qua API, dùng định dạng trao đổi có thông tin múi giờ hoặc quy ước rõ, không chuyển đổi qua lại bằng cách phân tích câu chữ UI.

Trong Android, dùng công cụ định dạng theo locale phù hợp với API và mức phiên bản được hỗ trợ; trong iOS có **Date.FormatStyle**, **DateFormatter** và **NumberFormatter** theo ngữ cảnh. Công cụ cụ thể tùy SDK, nhưng nguyên tắc là **không tự nối chuỗi theo quy tắc ngày/tiền tệ chủ quan**.

Với tiếng Ả Rập hoặc Hebrew, cần kiểm thử **bố cục RTL** và chuỗi hỗn hợp chữ, mã đơn hàng, số điện thoại. Một mã sản phẩm hoặc URL có thể cần cơ chế xử lý hướng văn bản để không đảo lộn thứ tự hiển thị. Không tự lật mọi icon; icon biểu đạt hướng đi có thể cần mirror, nhưng icon thương hiệu hoặc hình tượng mang nghĩa cố định thường không nên.

## 9. Hiệu năng và kích thước ứng dụng

Ảnh và font có thể chiếm đáng kể dung lượng gói. Tối ưu resource giúp giảm dung lượng tải, thời gian cài và lượng RAM khi giải mã ảnh, nhưng cần tránh hy sinh độ rõ nét hoặc tính đầy đủ bản dịch.

### 9.1. Chọn chiến lược theo loại dữ liệu

| Tài nguyên | Cách tối ưu | Rủi ro cần kiểm tra |
|---|---|---|
| Hình vector đơn giản | Sử dụng vector phù hợp nền tảng | Tính năng vector quá phức tạp hoặc unsupported. |
| Ảnh chụp | Chọn độ phân giải đủ dùng và nén phù hợp | Artifact nén, răng cưa, mất chi tiết cần cho nghiệp vụ. |
| Ảnh minh họa trạng thái | Dùng một asset phù hợp hoặc biến thể cần thiết | Dư thừa nhiều ảnh gần giống nhau. |
| Icon một màu | Tint theo theme khi hợp lý | Mất độ tương phản hoặc khác biệt ý nghĩa theo trạng thái. |
| Font tùy chỉnh | Chỉ đóng gói font/weight thật sự sử dụng | Thiếu glyph hoặc bản quyền không cho phép subset. |
| Bản dịch | Tổ chức khóa nhất quán, tránh trùng câu có cùng ngữ cảnh | Khó bảo trì nếu gom mọi câu khác ngữ cảnh vào một khóa. |
| Remote image | Resize, cache, placeholder và quản lý vòng đời | Mạng yếu, hết dung lượng, cache dữ liệu nhạy cảm. |

Với ảnh raster, dung lượng **tệp nén trên ổ** có thể khác xa dung lượng **bộ nhớ sau giải mã**. Chẳng hạn, ảnh 2000 × 2000 pixel nếu được giải mã thành bộ đệm 4 byte mỗi pixel có thể cần khoảng **16.000.000 byte (~16 MB thập phân)** chỉ cho một bộ đệm ảnh, chưa kể bản sao và overhead. Vì vậy, một tệp JPEG nhỏ không có nghĩa ứng dụng dùng ít RAM khi hiển thị.

Nếu ảnh chỉ được hiển thị kích thước nhỏ, cần cân nhắc **downsampling** trước khi hiển thị thay vì giải mã toàn bộ rồi thu nhỏ trên màn hình. Đồng thời, không xóa bản gốc của ảnh do người dùng tạo khi nghiệp vụ còn cần bằng chứng đủ chi tiết.

### 9.2. Đánh giá bằng bản build, không bằng suy đoán

- So sánh kích thước build/phần tài nguyên trước và sau khi thêm asset.
- Kiểm tra các biến thể density, dark mode và ngôn ngữ thật sự được đóng gói.
- Theo dõi RAM, độ mượt cuộn và thời gian tải ảnh trên thiết bị mục tiêu.
- Kiểm tra ảnh không dùng đến, bản sao, asset trùng nhưng khác tên và font không cần thiết.
- Tránh đưa ảnh bí mật hoặc dữ liệu thử nghiệm có thông tin cá nhân vào gói cài đặt.

Các cơ chế phân phối tài nguyên theo thiết bị hay tải theo nhu cầu phụ thuộc nền tảng, công cụ build và phương án phân phối. Không nên giả định mọi bản build xuất ra APK, Android App Bundle hoặc iOS archive có cấu trúc và kích thước giống nhau.

## 10. Khả năng tiếp cận: resource phải có ngữ nghĩa

### 10.1. Ảnh và icon

Một icon camera là điều khiển chọn ảnh phải được nhận diện bằng nhãn như **“Thêm ảnh”**. Trình đọc màn hình không thể hiểu ý nghĩa chỉ từ pixel. Đối với Android, gắn content description/ngữ nghĩa ở vị trí phù hợp; trên iOS, dùng các API accessibility label hoặc ẩn ảnh trang trí nếu nó không bổ sung thông tin.

Không dùng chỉ **màu đỏ/xanh** hoặc hình check/error để biểu đạt trạng thái đồng bộ. Nên có chuỗi như **“Chờ đồng bộ”**, **“Đồng bộ thất bại”** và **“Đã đồng bộ”** gắn với trạng thái thật.

### 10.2. Typography và hỗ trợ cỡ chữ

- Android: tôn trọng **font scale** của người dùng, ưu tiên kiểu chữ có khả năng mở rộng, kiểm tra Compose/View khi tăng sp.
- iOS: tôn trọng **Dynamic Type**, dùng text styles hoặc cơ chế scale font tùy chỉnh.
- Đảm bảo nội dung dịch dài có thể xuống dòng/scroll; không cố định chiều cao khiến dấu tiếng Việt bị cắt.
- Kiểm tra chế độ tương phản và màu chữ trên nền ảnh; có thể cần lớp phủ (overlay) để đảm bảo đọc được.
- Đừng dùng Unicode icon hoặc emoji thay cho một nhãn trạng thái quan trọng nếu người dùng cần cách diễn đạt ổn định.

Nếu thiết kế không đủ chỗ cho văn bản khi phóng to, vấn đề cần được giải ở **bố cục và ưu tiên nội dung**, không phải chỉ thu nhỏ font xuống mức khó đọc.

## 11. Quy trình quản trị resource trong đội phát triển

Một quy trình thực tế nên tách trách nhiệm:

1. **Thiết kế xác định nhu cầu:** asset nào, biến thể nào, trạng thái giao diện nào, nguồn nội dung và ý nghĩa accessibility.
2. **Đặt định danh ổn định:** quy ước tên như **ic_**, **illustration_**, **status_**, **action_** hoặc tên nghiệp vụ rõ nghĩa; không đặt theo kích thước ảnh hiện tại.
3. **Xuất từ nguồn thiết kế được duyệt:** đúng định dạng, density/scale, light/dark và kích thước cần thiết.
4. **Kiểm tra pháp lý:** quyền dùng ảnh, bộ icon, font và giấy phép khi đưa vào ứng dụng phân phối.
5. **Đưa vào project:** import đúng **res/** hoặc **Asset Catalog**, khai báo font/chuỗi và tham chiếu bằng tên ổn định.
6. **Tạo bản dịch:** người viết nội dung và dịch thuật có ngữ cảnh, placeholder và ảnh chụp vị trí xuất hiện.
7. **Review:** kiểm tra tên, fallback, dung lượng, tương phản, font scale và các chuỗi còn viết cứng trong code.
8. **Kiểm thử thực tế:** nhiều ngôn ngữ, giao diện tối, màn hình nhỏ/lớn, trình đọc màn hình, thiết bị Android/iOS thật.
9. **Kiểm tra trước phát hành:** không thiếu asset, không bỏ bản dịch thiết yếu, không có tài nguyên nhạy cảm hoặc chưa được cấp phép.

### 11.1. Ví dụ bảng quản lý asset

| ID logic | Loại | Mục đích | Biến thể | Ghi chú |
|---|---|---|---|---|
| **illustration_empty_reports** | Ảnh | Màn hình chưa có báo cáo | Light/dark nếu cần | Chỉ dùng trong UI, không chứa chữ. |
| **ic_add_photo** | Icon | Điều khiển thêm ảnh | Tint theo theme | Nhãn “Thêm ảnh”; kiểm thử vùng chạm. |
| **status_sync_pending** | Trạng thái/chuỗi | Dữ liệu đã lưu nhưng chưa lên máy chủ | vi/en | Nội dung không được nói “Đã gửi”. |
| **brand_regular** | Font | Typography thương hiệu | Regular | Kiểm tra dấu tiếng Việt, giấy phép. |
| **brand_bold** | Font | Heading quan trọng | Bold | Kiểm tra font scale. |
| **app_icon** | App icon | Launcher/Home Screen | Theo hệ OS | Đóng gói khác UI icon. |

Đây là bảng minh họa, không phải file bắt buộc cần sinh. Nếu thiết kế có nhiều hàng trăm asset, có thể quản lý danh mục trong công cụ thiết kế và xuất resource bằng pipeline, nhưng kết quả phải được review và kiểm chứng build.

### 11.2. Thay đổi tên và xóa asset an toàn

Khi đổi hoặc xóa một resource:

- Tìm tất cả nơi tham chiếu trong mã nguồn, layout, theme, test, manifest hoặc cấu hình target.
- Kiểm tra các biến thể **night**, các locale, độ phân giải và nơi app icon phụ thuộc.
- Kiểm tra resource được gọi động theo tên — công cụ tìm tham chiếu tĩnh có thể không phát hiện hết.
- Chạy build và bài test giao diện quan trọng trên hai nền tảng.
- Với chuỗi có bản dịch, đảm bảo đổi khóa không làm mất bản dịch/ngữ cảnh đã có.

Không xóa toàn bộ asset “chưa thấy dùng” chỉ vì một công cụ báo không có tham chiếu nếu dự án có tải theo tên động, plugin hoặc cấu hình ngoài mã nguồn.

## 12. Khác biệt khi dùng Flutter hoặc React Native

Giải pháp đa nền tảng có thể chia sẻ nhiều ảnh, chuỗi và định nghĩa typography, nhưng **gói cài đặt vẫn được tạo theo quy tắc Android và iOS**:

| Nhu cầu | Khi dùng framework đa nền tảng |
|---|---|
| Ảnh và icon trong màn hình | Có thể quản lý dưới hệ asset của framework, nhưng phải xét độ phân giải, caching và dark mode. |
| App icon | Vẫn cần cấu hình tài nguyên/capability của Android và iOS; công cụ sinh icon chỉ hỗ trợ, không thay thế kiểm tra. |
| Font | Có thể khai báo trong framework, nhưng vẫn phải kiểm tra glyph, scale, giấy phép và render trên từng OS. |
| Chuỗi đa ngôn ngữ | Dùng cơ chế i18n/l10n phù hợp, có plural, placeholder và fallback; dịch chung vẫn phải kiểm thử từng nền tảng. |
| Camera, file picker, thông báo | Plugin thường đi qua SDK gốc; resource và quyền hệ điều hành vẫn có thể cần cấu hình riêng. |
| Store listing | Mô tả, ảnh và nội dung giới thiệu sản phẩm theo ngôn ngữ được quản lý riêng với chuỗi trong app. |

Ví dụ Flutter có thể dùng **ARB** cho bản địa hóa với quy trình sinh mã; React Native thường kết hợp một thư viện i18n được chọn và dữ liệu bản dịch. Các lựa chọn cụ thể thay đổi theo phiên bản framework và package; không nên sao chép cấu hình cũ mà chưa kiểm tra công cụ của dự án.

Nếu một tính năng dùng SDK gốc mà hệ asset framework không quản lý được, cần ghi rõ **tài nguyên nằm ở tầng nào**, ai chịu trách nhiệm đồng bộ tên/bản dịch và có cần export riêng cho Android/iOS hay không.

## 13. Kiểm thử và tiêu chí nghiệm thu

### 13.1. Ma trận kiểm thử thực tế

| Tình huống | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| Android màn hình mật độ khác nhau | Chạy trên thiết bị/emulator có density khác | Ảnh và icon sắc nét, đúng tỷ lệ, không biến dạng. |
| iPhone/iPad có scale và kích thước khác | Kiểm tra nhiều Simulator và thiết bị thật | Asset 1x/2x/3x hoặc vector được hiển thị hợp lý. |
| Light/dark | Chuyển theme khi ứng dụng đang chạy | Đủ tương phản; không dùng ảnh sáng bị mất chi tiết trên nền sáng. |
| Tiếng Việt và tiếng Anh | Đổi ngôn ngữ hệ thống/app theo cơ chế hỗ trợ | Không có khóa thô, thiếu dịch, câu bị cắt hoặc sai placeholder. |
| Số lượng 0/1/2/5 | Mở màn hình dùng plural | Câu đúng ngữ pháp theo ngôn ngữ đang chọn. |
| Font lớn | Tăng font scaling/Dynamic Type | Nội dung quan trọng vẫn đọc được, nút vẫn bấm được. |
| TalkBack/VoiceOver | Duyệt màn hình bằng trình đọc | Icon điều khiển có nhãn; ảnh trang trí không làm rối thứ tự đọc. |
| Không có mạng | Mở màn hình cần remote image | Có placeholder/fallback và thông báo phù hợp; không crash. |
| Thiếu ảnh hoặc quyền đọc ảnh | Thử lỗi dữ liệu và quyền | Có hướng phục hồi, không giả định ảnh luôn tồn tại. |
| Build bản Release | Xuất APK/AAB hoặc archive phù hợp | Không thiếu font/icon, lỗi tài nguyên hoặc bản dịch. |
| Gói ứng dụng | So sánh kích thước trước/sau khi thêm resource | Dung lượng tăng có lý do; ảnh/weight không dùng được loại bỏ an toàn. |

### 13.2. Tiêu chí chấp nhận minh họa

~~~gherkin
Feature: Hiển thị tài nguyên cho màn hình báo cáo hiện trường

  Scenario: Đổi sang tiếng Việt
    Given ứng dụng đã có bản dịch tiếng Việt cho màn hình báo cáo
    When người dùng chọn tiếng Việt theo cơ chế ngôn ngữ được hỗ trợ
    Then nút lưu hiển thị "Lưu bản nháp"
    And trạng thái đang chờ đồng bộ hiển thị "Chờ đồng bộ"
    And không hiển thị khóa resource như "save_draft" cho người dùng

  Scenario: Thay đổi chế độ sáng và tối
    Given màn hình trạng thái trống có ảnh minh họa và icon
    When hệ thống chuyển từ giao diện sáng sang tối
    Then ảnh và icon vẫn dễ nhận biết
    And nội dung trạng thái không bị diễn đạt chỉ bằng màu

  Scenario: Người dùng tăng cỡ chữ
    Given người dùng đã chọn cỡ chữ lớn trong cài đặt hỗ trợ
    When mở màn hình báo cáo trên thiết bị nhỏ
    Then tiêu đề và nút lưu vẫn đọc và thao tác được
    And các dấu tiếng Việt không bị cắt
~~~

Các kịch bản trên chỉ mô tả đầu ra UI; cần kiểm tra thêm cấu hình thực tế của Android resource, iOS Asset/String Catalog và quy trình build. Nếu ứng dụng chưa hỗ trợ chọn ngôn ngữ bên trong app, kiểm thử phải dùng cơ chế ngôn ngữ hệ thống hoặc tùy chọn per-app language có sẵn trên nền tảng mục tiêu.

## 14. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| Android báo không tìm thấy **R.drawable...** | Sai tên, thư mục resource hoặc lỗi biên dịch resource | Kiểm tra tên file, đường dẫn, biến thể và thông báo build cụ thể. |
| Ảnh rõ trên một thiết bị nhưng mờ trên thiết bị khác | Thiếu biến thể density hoặc ảnh raster quá nhỏ | Xem độ phân giải nguồn, cách scale và môi trường hiển thị. |
| iOS **Image("...")** không thấy ảnh | Tên Image Set không khớp, asset chưa gắn target hoặc thiếu biến thể | Xem Asset Catalog, target membership và tên chính xác. |
| Font tùy chỉnh không áp dụng | Font chưa được đóng gói/đăng ký hoặc sai tên nội bộ | Kiểm tra bundle, Info.plist khi cần, tên font và log. |
| Font tiếng Việt hiện ô vuông/mất dấu | Font thiếu glyph hoặc fallback không phù hợp | Dùng font đầy đủ Unicode, thử nhiều chuỗi tiếng Việt. |
| Chữ bị cắt khi người dùng phóng to | Khung cố định, không hỗ trợ Dynamic Type/font scale | Thiết kế layout linh hoạt và thử lại trên máy thật. |
| Android hiển thị khóa hoặc chuỗi ngôn ngữ sai | Thiếu resource mặc định, cấu hình locale/fallback sai | Kiểm tra **values/** và các **values-.../**. |
| iOS hiển thị khóa thay vì bản dịch | Thiếu mục trong String Catalog, sai table hoặc bản địa hóa target | Kiểm tra khóa, file .xcstrings và cấu hình localization. |
| Hiển thị “1 reports” hoặc câu sai số nhiều | Nối chuỗi hoặc thiếu plural rules | Dùng plural resource/variation đúng locale. |
| Ảnh dùng nhiều RAM dù file nhỏ | Giải mã kích thước gốc quá lớn | Downsample và kiểm soát cache/tải ảnh. |
| App icon bị cắt hoặc sai nền | Không xét mặt nạ adaptive icon/appearance | Dùng cấu hình riêng của nền tảng và kiểm thử launcher/Home Screen. |
| Build đa nền tảng thiếu icon/font trên một OS | Chỉ cấu hình asset ở framework hoặc ở một target | Kiểm tra resource Android và iOS trong build cuối. |

Đừng xử lý mọi lỗi resource bằng cách xóa cache hoặc đổi tên hàng loạt. Hãy xác định **đúng tệp, đúng target, đúng cấu hình locale/density và đúng chuỗi tham chiếu** trước khi thực hiện thay đổi lớn.

## 15. Bài thực hành: quản lý resource cho ứng dụng kiểm tra hiện trường

**Bối cảnh giả định:** nhóm đang xây một ứng dụng Android/iOS cho nhân viên kiểm tra thiết bị. Màn hình “Báo cáo” có nút “Thêm ảnh”, nút “Lưu bản nháp”, trạng thái “Chờ đồng bộ”, danh sách báo cáo và ảnh minh họa khi danh sách rỗng. Ứng dụng dự kiến hỗ trợ **tiếng Việt và tiếng Anh**, chế độ sáng/tối, phóng to chữ và sử dụng được khi mất mạng.

**Yêu cầu:**

1. Lập một bảng asset gồm ít nhất **hai ảnh/icon, hai chuỗi trạng thái, hai nhãn hành động**. Đặt định danh logic, mô tả mục đích và biến thể cần thiết.
2. Phác thảo cấu trúc resource Android dùng **res/drawable**, **res/values**, **res/values-vi**; xác định trường hợp cần **drawable-night** hoặc tint.
3. Phác thảo Asset Catalog/String Catalog iOS có tên asset tương ứng; phân biệt UI icon với app icon.
4. Viết chuỗi tiếng Việt và tiếng Anh cho **save_draft**, **sync_pending** và nội dung “Có N báo cáo đang chờ đồng bộ”; đảm bảo không ghép câu thủ công.
5. Thiết kế cách dùng một ảnh minh họa danh sách rỗng trên cả giao diện sáng/tối; nêu lý do chọn raster/vector và cách kiểm tra độ rõ nét.
6. Chọn font hệ thống hoặc font thương hiệu, giải thích cách kiểm tra dấu tiếng Việt, bản quyền và Dynamic Type/font scaling.
7. Viết tối thiểu **bốn trường hợp kiểm thử** gồm thiết bị mật độ cao, ngôn ngữ dài, chế độ tối và TalkBack/VoiceOver.
8. Mô tả cách xử lý **ảnh do người dùng chụp khi mất mạng**, chỉ rõ vì sao ảnh này không được đưa vào thư mục resource build.

### Gợi ý tự đối chiếu

- Tên resource thể hiện **ý nghĩa nghiệp vụ**, không đặt theo vị trí màn hình hoặc màu sắc nhất thời nếu mục đích có thể thay đổi.
- Ảnh đóng gói, icon app, chuỗi dịch và ảnh người dùng tạo ra có **vòng đời khác nhau**.
- Android có resource mặc định phù hợp để fallback; iOS có localization table/catalog đúng target.
- Chuỗi có biến số/số nhiều được dịch **theo cả câu**, dùng quy tắc bản địa hóa của OS.
- Font và layout hỗ trợ chữ tiếng Việt, cỡ chữ lớn, trạng thái accessibility.
- Ảnh đẹp trên Simulator chưa chứng minh app tối ưu trên điện thoại thật; cần kiểm tra RAM, tỷ lệ hiển thị và dung lượng đóng gói.
- Không thiếu giấy phép tài nguyên hoặc đưa dữ liệu riêng tư vào bản build.

## 16. Ghi nhớ

**Quản lý resource là quản lý chất lượng và tính nhất quán của sản phẩm.** Android dùng hệ **res/** với các qualifier và định danh resource; iOS dùng **Asset Catalog**, **String Catalog** hoặc cơ chế bản địa hóa phù hợp với dự án. Ảnh cần đúng định dạng, mật độ và trạng thái; icon cần đúng ngữ nghĩa và vai trò; font phải hỗ trợ ngôn ngữ và cỡ chữ; chuỗi văn bản phải được bản địa hóa theo ngữ cảnh, số nhiều và locale. Khi có quy ước tên, quy trình cấp quyền sử dụng, kiểm thử trên thiết bị và kiểm tra trước phát hành, đội ngũ có thể mở rộng ứng dụng Android/iOS hoặc triển khai đa nền tảng mà không biến resource thành nguồn lỗi và chi phí bảo trì kéo dài.
