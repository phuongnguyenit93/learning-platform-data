# Kiểm tra nội dung dài bằng pseudolocale trên Android

## Mục tiêu học tập

Trong ứng dụng **Android viết bằng Kotlin và Jetpack Compose**, một màn hình có thể hiển thị đẹp với câu tiếng Việt ngắn nhưng bị cắt chữ, đè nút hoặc lệch bố cục khi dịch sang ngôn ngữ có câu dài hơn. Lỗi này thường chỉ được phát hiện muộn nếu nhóm chờ bản dịch thật mới kiểm thử. **Pseudolocale** (ngôn ngữ giả lập phục vụ kiểm thử) giúp tạo tình huống bản địa hóa khó ngay trong giai đoạn phát triển, trước khi bản dịch hoàn tất.

Bài học thuộc chương **Bản địa hóa** tập trung vào mục tiêu **kiểm tra nội dung dài bằng pseudolocale**, đặc biệt là pseudolocale mở rộng văn bản **en-XA**. Pseudolocale **ar-XB** được giới thiệu như một phép kiểm tra bổ sung cho bố cục hai chiều và hướng viết phải sang trái (RTL), không phải thay thế kiểm thử độ dài.

Sau bài học, bạn có thể:

- Giải thích pseudolocale là gì, vì sao cần kiểm thử chuỗi dài và giới hạn của phép thử này.
- Phân biệt **en-XA** (văn bản có dấu và dài hơn) với **ar-XB** (giả lập hướng RTL/bidirectional).
- Kích hoạt pseudolocale trên thiết bị hoặc Emulator khi nền tảng hỗ trợ, kiểm tra cấu hình tài nguyên của ứng dụng.
- Viết giao diện Compose bằng **stringResource**, **pluralStringResource** và **MaterialTheme** để văn bản có thể mở rộng.
- Phát hiện và xử lý lỗi **truncation**, **overlap**, **text wrapping**, nhãn nút bị cắt và vùng nhập không đủ chỗ.
- Kiểm tra **contentDescription**, thông báo lỗi, plural, tham số định dạng, màn hình nhỏ và cỡ chữ lớn.
- Phân biệt **UI text trong resources** với **dữ liệu nghiệp vụ từ Room/API**, đồng thời liên hệ với ViewModel, WorkManager và hoạt động phát hành qua Google Play.
- Xây dựng ma trận test và ghi nhận lỗi đủ thông tin để tái hiện trên thiết bị.

> **Phạm vi:** Những chuỗi có dấu và dấu ngoặc trong ví dụ chỉ minh họa hình thức pseudolocalization, **không phải kết quả chuyển đổi chính xác được bảo đảm cho mọi phiên bản Android**. Đường dẫn và tên mục trong phần Cài đặt có thể thay đổi giữa các bản Android và giao diện của nhà sản xuất. Bài tập dùng app ghi chú ngoại tuyến làm tình huống xuyên suốt.

## 1. Pseudolocale là gì?

**Pseudolocalization** là kỹ thuật biến đổi **tài nguyên chuỗi** của ứng dụng thành một dạng văn bản đặc biệt để kiểm tra chất lượng bản địa hóa, trong khi chưa cần bản dịch của tất cả ngôn ngữ đích.

Thay vì cho người học đọc bản dịch tiếng Đức, tiếng Pháp hoặc tiếng Ả Rập thật, hệ thống tạo chuỗi kiểm thử trông khác nguồn gốc, thường có **dấu ký tự**, **thành phần bổ sung** hoặc **hướng hiển thị khác**.

Android hỗ trợ các pseudolocale phổ biến:

| Pseudolocale | Dạng thẻ ngôn ngữ | Mục tiêu chính | Điều cần quan sát |
|---|---|---|---|
| **Accented English** | **en-XA** | Làm chuỗi trông có dấu và thường dài hơn để phát hiện lỗi bản địa hóa và không gian UI thiếu | Văn bản có bị cắt, vượt khung, đè nút, làm mất nội dung quan trọng? |
| **Bidirectional / RTL** | **ar-XB** | Giả lập áp lực của văn bản/hướng RTL | Layout start/end, thứ tự thành phần, icon điều hướng, nội dung trộn Latin/số liệu có đúng? |

**en-XA** và **ar-XB** là **pseudolocale phục vụ kiểm thử**, không phải ngôn ngữ giao diện mà ứng dụng nên quảng bá như một bản dịch hoàn chỉnh trên Google Play.

### Minh họa sự khác biệt

Giả sử tài nguyên nguồn có câu:

~~~text
Lưu ghi chú
~~~

Một chuỗi kiểm thử theo ý tưởng en-XA có thể **trông tương tự**:

~~~text
[Ļưú ġĥį čĥú ~~~]
~~~

Đây là **minh họa tự viết** để hình dung văn bản có dấu, khung nhận diện và phần kéo dài. Dấu, số ký tự bổ sung và cách chuyển đổi thực tế do Android/tooling tạo ra có thể khác. **Không dùng chuỗi minh họa này để viết assert so khớp tuyệt đối.**

Một trường hợp RTL có thể khiến hướng hiển thị hoặc cách sắp xếp ký tự thay đổi, nhưng **không nên đảo thủ công chuỗi trong Kotlin** để giả lập. Đó là lý do cần thử bằng cấu hình ngôn ngữ thực của Android.

### Những gì pseudolocale giúp phát hiện

- Nút **Lưu** đủ rộng trong tiếng Việt nhưng quá nhỏ khi chuỗi dài.
- **Text(maxLines = 1)** cắt mất nội dung bắt buộc.
- Nhiều nhãn trong cùng một **Row** chồng lấn hoặc làm nút biến mất.
- Tiêu đề **TopAppBar**, mục điều hướng và lời nhắc lỗi thiếu chỗ.
- Chuỗi hardcode nằm trực tiếp trong Composable **không được biến đổi**.
- Placeholder định dạng hoặc plural bị dùng sai, làm hiện ký tự thừa hay exception.
- Layout dùng **left/right** cố định gây sai khi kiểm tra RTL.
- **contentDescription** dài làm lộ mô tả khó hiểu hoặc thiếu ngữ cảnh.

### Những gì pseudolocale không bảo đảm

Pseudolocale **không phải bản dịch thật**. Nó không xác minh:

- Câu văn có tự nhiên, lịch sự hoặc đúng ngữ pháp địa phương không.
- Từ ngữ về tài chính, pháp lý, y tế hoặc sản phẩm có được dịch đúng nghĩa không.
- Quy tắc số nhiều của mọi ngôn ngữ đã được khai báo đầy đủ hay chưa.
- Một font chữ có hỗ trợ mọi hệ chữ và dấu đặc thù hay không.
- Thao tác nhập liệu, ngày/giờ, lịch, tiền tệ hoặc định dạng địa chỉ phù hợp mọi vùng.
- Mọi vấn đề của RTL, kết hợp chữ Latin, số, ký hiệu và ảnh thực tế.

Hãy coi pseudolocale là **bài kiểm tra chịu tải của UI và tài nguyên văn bản**, tiếp nối bằng kiểm tra bản dịch thật, accessibility và thiết bị.

## 2. Vì sao phải kiểm tra nội dung dài ngay từ đầu?

Một thiết kế thường được duyệt trên một thiết bị với chuỗi ngắn. Nhưng bản địa hóa làm độ dài và kích thước hiển thị thay đổi:

1. Một ý nghĩa có thể diễn đạt bằng nhiều từ hơn trong ngôn ngữ khác.
2. Font và cỡ chữ thay đổi số ký tự vừa một dòng.
3. Người dùng tăng **font scale** để đọc dễ hơn.
4. Thiết bị nhỏ, cửa sổ chia đôi và bàn phím ảo làm chiều rộng/chiều cao khả dụng giảm.
5. Thông báo lỗi và tên thao tác thường dài hơn nhãn trong mockup.
6. Có thể có chữ ghép, dấu và ký tự đặc biệt khiến phép đo theo **số ký tự** không phản ánh chiều rộng thực.

Ví dụ, một nút chỉ có kích thước cố định:

~~~kotlin
Button(
    onClick = onSave,
    modifier = Modifier.width(80.dp)
) {
    Text(text = stringResource(R.string.save_note))
}
~~~

Trong một cấu hình, văn bản có thể vừa. Khi bật en-XA, nút rộng 80dp có thể không đủ để hiển thị nguyên vẹn. Tăng width lên 100dp cho một chuỗi hiện tại chưa giải quyết tận gốc vấn đề nếu nhãn còn dài hơn hoặc font scale tăng.

Các lựa chọn tốt hơn thường là:

- Cho nút **được đo theo nội dung** với giới hạn bố cục hợp lý.
- Dùng **Modifier.fillMaxWidth()** ở form một cột trên màn hình nhỏ.
- Cho văn bản xuống dòng khi nội dung cần được đọc đầy đủ.
- Chuyển từ **Row** sang **Column** khi chiều rộng thực tế không đủ.
- Đặt khả năng cuộn ở vùng phù hợp, thay vì cắt các thành phần ngoài màn hình.
- Chỉ dùng ellipsis ở thông tin phụ có chính sách xem đầy đủ ở nơi khác.

**Không có một tỷ lệ kéo dài cố định phù hợp mọi ngôn ngữ và mọi thành phần.** Pseudolocale tạo áp lực hữu ích, nhưng vẫn cần kiểm tra nội dung thật và chiều rộng thực tế.

## 3. Điều kiện trước khi bật pseudolocale

Giả sử app ghi chú có cấu trúc tài nguyên:

~~~text
app/src/main/
  AndroidManifest.xml
  res/
    values/
      strings.xml
      plurals.xml
    values-en/
      strings.xml
      plurals.xml
  java/com/example/notes/
    ui/
      NotesScreen.kt
~~~

Trong Android, các tài nguyên mặc định ở **res/values/** là nguồn dự phòng. Thư mục **values-en/** cung cấp bản tiếng Anh thông thường nếu ứng dụng có bản dịch này.

Ví dụ **res/values/strings.xml** với mặc định tiếng Việt:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">Ghi chú ngoại tuyến</string>
    <string name="notes_title">Ghi chú của tôi</string>
    <string name="save_note">Lưu ghi chú</string>
    <string name="cancel">Hủy</string>
    <string name="sync_now">Đồng bộ ngay</string>
    <string name="last_sync">Đồng bộ lần cuối: %1$s</string>
    <string name="note_title_label">Tiêu đề ghi chú</string>
    <string name="note_body_label">Nội dung ghi chú</string>
    <string name="note_title_required">Vui lòng nhập tiêu đề trước khi lưu</string>
    <string name="note_cover_description">Ảnh bìa của ghi chú</string>
</resources>
~~~

Ví dụ **res/values/plurals.xml**:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <plurals name="note_count">
        <item quantity="other">%1$d ghi chú</item>
    </plurals>
</resources>
~~~

Nếu dự án hỗ trợ tiếng Anh, bản **values-en/strings.xml** và **values-en/plurals.xml** phải dùng **cùng khóa tài nguyên**; ví dụ tiếng Anh có thể gồm **Save note**, **Cancel**, **Sync now** và plural **one/other**.

Trong Kotlin/Compose, không truyền chuỗi cứng:

~~~kotlin
Text("Lưu ghi chú") // Không tham gia luồng bản địa hóa tài nguyên.
~~~

Mà dùng tài nguyên:

~~~kotlin
Text(text = stringResource(R.string.save_note))
~~~

Khi cấu hình pseudolocale được Android/tooling hỗ trợ và chọn đúng, **văn bản từ resources** là đối tượng được biến đổi để kiểm thử. Những chuỗi hardcode ngoài resources **không tự biến thành pseudotext**; đây là một tín hiệu giúp phát hiện phần UI chưa được bản địa hóa.

### Kiểm tra cấu hình build và phiên bản

Trước khi thử, kiểm tra trên **dự án Android thực tế**:

- App chạy được ở bản debug trên thiết bị/Emulator phù hợp.
- App khai báo tài nguyên **strings/plurals** hợp lệ, không bỏ sót khóa mặc định.
- Không có cơ chế **resource filtering** loại bỏ pseudolocale hoặc loại bỏ ngôn ngữ cần kiểm thử.
- Nếu dùng cơ chế cấu hình ngôn ngữ theo ứng dụng (**per-app language**) hoặc **LocaleConfig**, xác minh cách app chuyển và giữ locale; **en-XA/ar-XB** có thể không xuất hiện ở danh sách ngôn ngữ cho người dùng nếu app chưa cấu hình hoặc thiết bị hạn chế.
- Nếu dùng **android:supportsRtl**, kiểm tra cấu hình thích hợp khi muốn kiểm tra bố cục RTL.
- Các thư viện bên ngoài có thể cung cấp chuỗi hardcode hoặc resources riêng; không mặc định tất cả sẽ có cùng kết quả pseudo.

Không cần tạo một bản dịch giả thủ công bằng cách sửa mọi string sang dạng thêm dấu. Mục đích là để cơ chế pseudolocale **chỉ ra những phần đã dùng đúng hệ thống tài nguyên và những chỗ chưa đạt**.

## 4. Bật pseudolocale trên Emulator hoặc thiết bị

Android cung cấp hỗ trợ pseudolocale cho môi trường kiểm thử; vị trí điều khiển phụ thuộc vào **phiên bản Android, bản dựng và giao diện thiết bị**. Quy trình phổ biến có thể thực hiện như sau.

### Bước 1 — Bật Developer options

Trên một Android Emulator hoặc thiết bị thử:

1. Mở **Cài đặt (Settings)**.
2. Vào **Giới thiệu điện thoại (About phone)** hoặc mục tương đương.
3. Nhấn liên tiếp vào **Build number** theo hướng dẫn của thiết bị cho đến khi **Developer options** được bật.
4. Quay về Cài đặt và mở **Developer options**.

Nếu đang dùng thiết bị công ty có chính sách quản trị, mục Developer options có thể bị hạn chế. Không nên chỉnh chính sách bảo mật thiết bị chỉ để thực hiện bài thử; dùng một Emulator dành cho phát triển.

### Bước 2 — Cho phép các ngôn ngữ giả lập

Tìm một mục có tên gần với **Pseudo-locales**, **Enable pseudolocales** hoặc một tùy chọn thử nghiệm tương tự nếu bản Android cung cấp.

Một số môi trường cho phép chọn pseudolocale trực tiếp trong danh sách **System languages**, một số yêu cầu bật tùy chọn dành cho nhà phát triển trước. Vì tên và đường dẫn thay đổi, hãy **xác nhận locale đã thực sự được áp dụng**, không kết luận thành công chỉ từ việc thấy một công tắc.

### Bước 3 — Chọn en-XA để thử chuỗi dài

Trong danh sách ngôn ngữ của thiết bị, tìm tên gần với **English (XA)**, **Accented English** hoặc nhãn tương ứng mà bản Android hiển thị; chọn để kiểm thử.

Với các app có cơ chế chọn ngôn ngữ riêng, cần bảo đảm app **nhận cấu hình en-XA** chứ không giữ ngôn ngữ đã bị khóa riêng cho ứng dụng. Android 13 trở lên hỗ trợ ngôn ngữ riêng theo từng app trong những điều kiện nhất định; danh sách này có thể chịu ảnh hưởng của các ngôn ngữ app khai báo. Không nhầm **đổi ngôn ngữ hệ thống** với **đổi ngôn ngữ riêng của app**.

### Bước 4 — Xác minh thật sự đang ở pseudo

Mở app, quan sát một chuỗi **đọc từ R.string** như tiêu đề màn hình hoặc nhãn nút. Nếu vẫn hiển thị nguyên văn như ở locale bình thường, có thể app chưa nhận pseudolocale; cần kiểm tra cài đặt locale, biến thể build, giới hạn cấu hình ngôn ngữ và khả năng cung cấp pseudo resource của môi trường.

Một thiết bị có locale en-XA **không có nghĩa mọi chuỗi đều nhất định dài hơn**, vì một số chuỗi hoặc thư viện có cách xử lý riêng. Cần quan sát nhiều vùng text của app.

### Bước 5 — Dùng ar-XB cho kiểm tra hướng

Sau khi hoàn thành nhóm ca chuỗi dài, chuyển sang **ar-XB** nếu được hỗ trợ để kiểm tra hướng bố cục và văn bản pha trộn. Phép thử này bổ sung cho en-XA; không xem ar-XB là thay thế cho kiểm tra bản dịch Ả Rập thật.

**Ghi nhớ:** Không phát hành pseudolocale như một lựa chọn bản dịch sản phẩm khi chưa có yêu cầu đặc biệt. Test của bước này là hoạt động QA trên bản debug/thiết bị thử.

## 5. Kiểm tra màn hình Compose dùng đúng string resources

Một màn hình đơn giản có tiêu đề, số ghi chú, thông tin đồng bộ và nút thao tác:

~~~kotlin
@Composable
fun NotesDashboard(
    noteCount: Int,
    lastSyncText: String,
    onSyncClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = stringResource(R.string.notes_title),
            style = MaterialTheme.typography.headlineSmall
        )

        Text(
            text = pluralStringResource(
                R.plurals.note_count,
                noteCount,
                noteCount
            )
        )

        Text(
            text = stringResource(
                R.string.last_sync,
                lastSyncText
            )
        )

        Button(
            onClick = onSyncClick,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(text = stringResource(R.string.sync_now))
        }
    }
}
~~~

Các import cần thiết: **Composable**, **Column**, **Modifier**, **fillMaxWidth**, **padding**, **Arrangement**, **dp**, **Text**, **Button**, **MaterialTheme**, **stringResource** và **pluralStringResource**. Mẫu này chỉ là UI; một ViewModel có thể cung cấp **noteCount** từ Room, còn WorkManager/Repository cung cấp trạng thái đồng bộ.

**Điểm hữu ích khi bật en-XA:**

- Tiêu đề **NotesDashboard** có đủ chỗ để xuống dòng nếu dài.
- Nút Đồng bộ **fillMaxWidth** linh hoạt hơn một button bị khóa width 72dp.
- Dòng trạng thái có tham số **lastSyncText** sẽ cho thấy điều gì xảy ra khi cả phần cố định và giá trị thực cùng chiếm không gian.
- Số lượng dùng **pluralStringResource** thay vì tự nối câu.

**Lưu ý:** **lastSyncText** ở ví dụ là một giá trị đã được định dạng để hiển thị. Nếu nó đến từ ViewModel dưới dạng câu tiếng Việt cố định, chỉ phần template trong **R.string.last_sync** có thể chịu biến đổi pseudo. Nên truyền giá trị trung tính hoặc dữ liệu thời gian có cấu trúc cho UI để định dạng theo locale một cách phù hợp.

## 6. Chẩn đoán lỗi thường gặp khi nội dung nở dài

### Lỗi A — Text bị cắt vì width cố định

~~~kotlin
Text(
    text = stringResource(R.string.notes_title),
    modifier = Modifier.width(120.dp),
    maxLines = 1,
    overflow = TextOverflow.Ellipsis
)
~~~

Ở đây UI đã **chủ động giới hạn** không gian và số dòng. Nếu đây là tiêu đề quan trọng, pseudolocale có thể hiển thị dấu ba chấm, khiến người dùng không đọc được đầy đủ nội dung.

Cách điều chỉnh:

~~~kotlin
Text(
    text = stringResource(R.string.notes_title),
    modifier = Modifier.fillMaxWidth(),
    maxLines = 3,
    softWrap = true
)
~~~

**maxLines = 3** chỉ là giới hạn minh họa. Với text phải đọc đầy đủ nhưng có thể dài hơn ba dòng, nên cho phép thêm dòng hoặc bố trí phần nội dung trong vùng cuộn phù hợp. Mục tiêu không phải loại bỏ mọi dấu ba chấm mà là **không cắt mất thông tin thiết yếu**.

### Lỗi B — Row có hai thành phần tranh chiều rộng

~~~kotlin
Row {
    Text(text = stringResource(R.string.notes_title))
    Button(onClick = onSyncClick) {
        Text(stringResource(R.string.sync_now))
    }
}
~~~

Khi tên màn hình và nút đồng bộ đều dài, cùng nằm trên một dòng có thể khiến văn bản bị ép quá mức, tràn vùng hoặc chiếm chỗ của nhau.

Một cải thiện nhỏ là giao phần chiều rộng còn lại cho Text:

~~~kotlin
Row(
    verticalAlignment = Alignment.CenterVertically,
    horizontalArrangement = Arrangement.spacedBy(12.dp)
) {
    Text(
        text = stringResource(R.string.notes_title),
        modifier = Modifier.weight(1f)
    )
    Button(onClick = onSyncClick) {
        Text(stringResource(R.string.sync_now))
    }
}
~~~

Tuy nhiên **weight không tạo phép màu**: nếu nút tự nó dài gần bằng chiều rộng màn hình, phần Text có thể không còn không gian hợp lý. Khi en-XA khiến cả Row quá chật, cần đổi **bố cục**, không chỉ tăng weight.

### Lỗi C — Cố giữ mọi thứ trên một hàng

Một cách xử lý khi chiều rộng bị giới hạn là sử dụng bố cục thích ứng:

~~~kotlin
@Composable
fun AdaptiveSyncHeader(
    onSyncClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    BoxWithConstraints(modifier = modifier.fillMaxWidth()) {
        val narrow = maxWidth < 360.dp

        if (narrow) {
            Column(
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Text(
                    text = stringResource(R.string.notes_title),
                    style = MaterialTheme.typography.titleLarge
                )
                Button(
                    onClick = onSyncClick,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(stringResource(R.string.sync_now))
                }
            }
        } else {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text(
                    text = stringResource(R.string.notes_title),
                    modifier = Modifier.weight(1f),
                    style = MaterialTheme.typography.titleLarge
                )
                Button(onClick = onSyncClick) {
                    Text(stringResource(R.string.sync_now))
                }
            }
        }
    }
}
~~~

**360.dp** là một ngưỡng minh họa để thảo luận, không phải quy tắc bắt buộc. Layout thực tế cần được kiểm tra với **chiều rộng khả dụng trong container**, cỡ chữ, mật độ và độ dài nhãn. Có những trường hợp phải chọn một cột ngay cả trên màn hình lớn nếu ngôn ngữ hoặc accessibility font làm nội dung quá dài.

### Lỗi D — Chiều cao TextField hoặc dòng lỗi quá nhỏ

Một số form đặt TextField và thông báo lỗi trong khung có chiều cao bị khóa. Khi nội dung chuyển sang pseudo, nhãn và supporting text dài hơn, có thể bị cắt hoặc chồng lên nút phía dưới.

Ưu tiên cho **Material 3 TextField** đo chiều cao theo yêu cầu nội dung, dùng **supportingText** và bố cục cuộn. Đừng đặt **height(48.dp)** cố định quanh toàn bộ ô có nhãn, lỗi và nội dung nhiều dòng chỉ để khớp một mockup tiếng Việt.

## 7. Kiểm tra biểu mẫu nhiều dòng và thông báo lỗi

Lỗi bản địa hóa thường xuất hiện trong form vì nhãn, placeholder, thông báo xác thực và nút hành động cùng phải tồn tại trên màn hình nhỏ.

~~~kotlin
@Composable
fun NoteEditorFields(
    title: String,
    body: String,
    titleHasError: Boolean,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSave: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = title,
            onValueChange = onTitleChange,
            label = {
                Text(stringResource(R.string.note_title_label))
            },
            isError = titleHasError,
            supportingText = {
                if (titleHasError) {
                    Text(
                        stringResource(
                            R.string.note_title_required
                        )
                    )
                }
            },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = body,
            onValueChange = onBodyChange,
            label = {
                Text(stringResource(R.string.note_body_label))
            },
            minLines = 4,
            maxLines = 8,
            modifier = Modifier.fillMaxWidth()
        )

        Button(
            onClick = onSave,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(stringResource(R.string.save_note))
        }
    }
}
~~~

**Điểm kiểm tra với en-XA:**

- Nhãn **Tiêu đề ghi chú** có thể dài và tương tác với placeholder/giá trị đang nhập. Có bị cắt hay gây hiểu lầm không?
- **supportingText** cần đủ chỗ để hiển thị hết câu lỗi, kể cả khi người dùng tăng cỡ chữ.
- Form có thể cuộn nên nút **Lưu** vẫn có thể tiếp cận trên màn hình nhỏ.
- **minLines/maxLines** định nghĩa vùng hiển thị của ô nhập nhiều dòng, không phải giới hạn dữ liệu người dùng được nhập.
- Khi bàn phím ảo xuất hiện, cần kiểm tra **IME insets** để form không bị che: có thể áp **Modifier.imePadding()** ở bố cục cha phù hợp theo thiết kế ứng dụng.

**Giữ nguyên state khi thay locale:** nếu người dùng đã nhập nội dung rồi đổi ngôn ngữ để test, việc tạo lại Activity hoặc composition có thể ảnh hưởng state. Dùng ViewModel cho state màn hình và **rememberSaveable/SavedStateHandle** cho dữ liệu nhỏ cần khôi phục khi phù hợp. Không biến pseudolocale test thành lỗi mất nội dung do state chưa được thiết kế để khôi phục.

## 8. Chuỗi có tham số: trường hợp dễ hỏng khi kéo dài

Pseudolocale có thể làm câu dài hơn nhưng **các tham số định dạng vẫn phải được thay đúng**. Ví dụ:

~~~xml
<string name="last_sync">Đồng bộ lần cuối: %1$s</string>
<string name="upload_progress">Đã tải %1$d trong tổng số %2$d ghi chú</string>
~~~

Trong Compose:

~~~kotlin
Text(
    text = stringResource(
        R.string.upload_progress,
        uploadedCount,
        totalCount
    )
)
~~~

Ở đây:

- **%1$d** là tham số số nguyên thứ nhất.
- **%2$d** là tham số số nguyên thứ hai.
- Chỉ số cho phép người dịch đổi trật tự từ trong câu mà không phải đổi API Kotlin.
- Văn bản dài sau biến đổi có thể khiến một badge trạng thái, Snackbar hoặc thông báo chiếm nhiều dòng hơn.

**Không tự nối câu tại nơi hiển thị:**

~~~kotlin
Text("Đã tải " + uploadedCount + " ghi chú")
~~~

Chuỗi hardcode này vừa không nằm trong resource pipeline, vừa không tôn trọng cấu trúc câu và plural của ngôn ngữ khác. Dùng tài nguyên định dạng hoặc plural phù hợp với ý nghĩa.

### Kiểm tra placeholders không bị thất lạc

Trong một ca en-XA, quan sát rằng:

1. Phần cố định của câu đã được biến đổi bởi môi trường pseudo khi tài nguyên áp dụng đúng.
2. Giá trị số hoặc thời gian vẫn được chèn đúng vị trí.
3. Không còn nguyên **%1$d**, **%2$s** trên giao diện.
4. Không có exception định dạng do kiểu truyền sai.
5. Toàn bộ câu vẫn nhìn thấy, kể cả giá trị thay thế dài.

**Quan trọng:** giá trị thay thế đến từ dữ liệu chạy ứng dụng có thể **không được pseudo-transform**. Vì vậy, khi test một câu như **"Đồng bộ lần cuối: <ngày giờ>"**, cần kiểm thử phần template và kiểm thử riêng độ dài giá trị động.

### Xử lý plural

Với số lượng ghi chú:

~~~xml
<plurals name="note_count">
    <item quantity="other">%1$d ghi chú</item>
</plurals>
~~~

~~~kotlin
Text(
    text = pluralStringResource(
        R.plurals.note_count,
        noteCount,
        noteCount
    )
)
~~~

Đối số **noteCount đầu** chọn quy tắc số lượng, đối số **noteCount thứ hai** điền giá trị vào **%1$d**. Android áp dụng plural theo locale đã chọn, còn việc pseudolocalization không thể thay thế kiểm thử quy tắc plural của ngôn ngữ đích thực.

**Trường hợp quan trọng:** thử **0, 1, 2, 20** ghi chú, kết hợp với chuỗi dài. Không chỉ kiểm tra một giá trị 1 vì số lượng dài như 10.000 có thể làm vỡ các vùng UI hẹp.

## 9. Đừng quên chuỗi trong ảnh, accessibility và thành phần hệ thống

Một màn hình không chỉ có **Text**:

- **TopAppBar.title**, điều hướng và menu overflow.
- **Button**, **TextButton**, **Tab**, **NavigationBarItem.label**.
- **TextField.label**, **placeholder**, **supportingText**.
- **Snackbar**, thông báo kết quả lưu, cảnh báo khi mất mạng.
- **Dialog** tiêu đề, nội dung và nút xác nhận/hủy.
- **contentDescription** cho ảnh và icon.
- Nội dung thông báo được tạo từ WorkManager hoặc background service.
- Tên ứng dụng trong **AndroidManifest.xml** với **android:label="@string/app_name"** nếu được cấu hình như vậy.

### Kiểm tra accessibility text

~~~kotlin
Icon(
    imageVector = Icons.Default.Info,
    contentDescription = stringResource(
        R.string.note_cover_description
    )
)
~~~

Đây là minh họa cách lấy mô tả từ resources; trong sản phẩm thật, icon **Info** nên có mô tả đúng ý nghĩa hành động (ví dụ **"Thông tin ghi chú"**) thay vì dùng mô tả ảnh bìa. **Không nên tái sử dụng nhầm khóa chỉ vì có sẵn.**

Một thiết kế chính xác hơn cho icon mở chi tiết là khai báo chuỗi riêng:

~~~xml
<string name="show_note_details">Xem chi tiết ghi chú</string>
~~~

~~~kotlin
IconButton(onClick = onOpenDetails) {
    Icon(
        imageVector = Icons.Default.Info,
        contentDescription = stringResource(
            R.string.show_note_details
        )
    )
}
~~~

Khi en-XA được áp dụng đúng, mô tả dài hơn có thể khiến trình đọc màn hình phải đọc nhiều hơn; giao diện vẫn phải có semantics tốt, không dựa vào việc contentDescription ngắn. Còn với icon thuần trang trí, có thể dùng **contentDescription = null** theo mục đích để tránh đọc lặp không cần thiết.

### WorkManager và thông báo nền

Giả sử WorkManager đồng bộ ghi chú offline. Worker có thể cần thông báo tiến độ:

~~~kotlin
val message = applicationContext.getString(
    R.string.upload_progress,
    completedCount,
    totalCount
)
~~~

Đoạn này minh họa lấy resource từ **Context** ngoài Composable; nó không phải một Worker hoàn chỉnh. Vì worker chạy ngoài composition, không thể dùng **stringResource()** ở đó.

Nếu locale được đổi trong khi tác vụ nền đang chạy, hãy kiểm tra câu thông báo được tạo trong **Context** nào, thời điểm lấy resource và chính sách cập nhật thông báo; không mặc định mọi notification đã phát trước đó sẽ tự thay đổi khi locale mới được chọn.

**Pseudolocale chỉ kiểm tra những nơi dùng resource đúng.** Tên ghi chú người dùng nhập, tiêu đề trả về từ API hoặc dữ liệu Room **không tự được dịch hay thêm dấu**, và điều đó thường là đúng về mặt nghiệp vụ.

## 10. ar-XB: kiểm tra RTL để hỗ trợ thêm cho en-XA

Bài này tập trung vào **nội dung dài**, nhưng một giao diện đã qua en-XA vẫn có thể sai khi hướng đọc đổi sang phải sang trái.

**ar-XB** thường được dùng để tạo áp lực kiểm thử bidirectional/RTL. Ở Compose và layout Android, cần kiểm tra:

1. **Padding start/end** thay vì cố định **left/right** cho các thành phần có ý nghĩa theo hướng nội dung.
2. **Text alignment** và dòng hỗn hợp giữa chữ Latin, số, dấu hai chấm, đường dẫn URL.
3. Icon **Back/Next** hoặc biểu tượng chỉ hướng có cần tự đổi hướng theo layout không.
4. Vị trí badge, nút và icon khi dùng **Row** với **Arrangement**.
5. Phần văn bản trong trường nhập và cursor khi dùng bàn phím phù hợp.
6. Ảnh, biểu đồ hoặc logo **không nên bị lật** chỉ vì toàn bộ layout RTL. Chỉ các biểu tượng có ý nghĩa về hướng điều hướng mới cần xét auto-mirroring.
7. **android:supportsRtl** trong Manifest và chính sách hỗ trợ RTL của ứng dụng.

Ví dụ không nên viết:

~~~kotlin
Modifier.padding(left = 16.dp, right = 8.dp)
~~~

Với khoảng đệm theo đầu/cuối văn bản, ưu tiên:

~~~kotlin
Modifier.padding(start = 16.dp, end = 8.dp)
~~~

**Đừng chuyển mọi left thành start một cách máy móc.** Nếu phần tử được đặt ở tọa độ vật lý của ảnh hoặc bản đồ, left/right có thể mang ý nghĩa hình học. Quyết định theo ngữ nghĩa UI.

### Kết hợp với LocalLayoutDirection

Compose có thể thử một nhánh layout ở chế độ RTL trong Preview bằng **LocalLayoutDirection**:

~~~kotlin
@Composable
fun RtlLayoutPreviewHost(
    content: @Composable () -> Unit
) {
    CompositionLocalProvider(
        LocalLayoutDirection provides LayoutDirection.Rtl
    ) {
        content()
    }
}
~~~

Đoạn này **chỉ điều khiển hướng layout** cho nội dung con. Nó **không biến text resource thành nội dung ar-XB** và **không thay thế việc bật pseudolocale ar-XB thật** trên hệ thống. Để kiểm thử bidi và fallback, cần chạy trong locale thích hợp.

## 11. Compose Preview: phát hiện sớm nhưng không thay Emulator

Preview hữu ích để tìm lỗi bố cục ngay trong quá trình viết UI. Có thể tạo nhiều preview với kích thước và locale được khai báo:

~~~kotlin
@Preview(
    name = "Compact - pseudo accented",
    locale = "en-rXA",
    widthDp = 320,
    fontScale = 1.3f,
    showBackground = true
)
@Composable
fun NotesPseudoCompactPreview() {
    MaterialTheme {
        AdaptiveSyncHeader(onSyncClick = {})
    }
}
~~~

**Giải thích:**

- **widthDp = 320** mô phỏng vùng giao diện tương đối hẹp.
- **fontScale = 1.3f** tạo áp lực thêm từ cỡ chữ.
- **locale = "en-rXA"** dùng cú pháp qualifier theo kiểu Android trong cấu hình preview; trong thuật ngữ BCP 47, locale này được gọi là **en-XA**.
- Preview dùng cùng component cần kiểm tra, không tạo một bản sao UI chỉ để trông đẹp.

**Giới hạn Preview:** khả năng áp dụng nội dung pseudolocale trong môi trường design-time phụ thuộc phiên bản Android Studio, hệ tài nguyên và cấu hình dự án. Preview **không phải chứng cứ duy nhất** rằng cùng một app trên Emulator đã nhận và render toàn bộ pseudolocale. Hãy xác minh chuỗi thực sự đã biến đổi trong Preview; nếu chưa, tiếp tục thử trên Emulator với locale được bật.

### Các preview nên tạo

| Preview | Mục tiêu |
|---|---|
| Điện thoại hẹp, en-XA | Tìm lỗi tràn ngang, nhãn cắt |
| Điện thoại hẹp, en-XA, font scale lớn | Tìm lỗi nhiều dòng, lỗi supportingText |
| Thiết bị rộng, en-XA | Kiểm tra bố cục hai cột và spacing |
| Hướng RTL | Kiểm tra start/end, icon và thứ tự layout |
| Chế độ tối, en-XA | Kiểm tra nền/chữ và khả năng đọc khi text dài |
| Form mở bàn phím trên Emulator | Kiểm tra insets; Preview không tái hiện đầy đủ IME |

## 12. Ma trận kiểm thử thực tế

Không nên chỉ thử en-XA trên một máy rồi tuyên bố giao diện đã hỗ trợ mọi ngôn ngữ. Một ma trận hợp lý:

| ID | Locale/cấu hình | Màn hình | Mục tiêu |
|---|---|---|---|
| L01 | Ngôn ngữ mặc định, cỡ chữ chuẩn | Danh sách ghi chú | Lấy baseline, bảo đảm tính năng hoạt động |
| L02 | **en-XA**, cỡ chữ chuẩn | Danh sách ghi chú | Tiêu đề, badge, hành động không bị cắt |
| L03 | **en-XA**, màn hình hẹp | Danh sách ghi chú | Row không đè nút; item có thể nở cao |
| L04 | **en-XA**, cỡ chữ lớn | Màn hình chi tiết | Nội dung, heading, nút vẫn đọc được |
| L05 | **en-XA**, mở IME | Biểu mẫu sửa ghi chú | Nhãn, lỗi và nút Lưu không bị che |
| L06 | **en-XA**, chế độ tối | Dialog xác nhận | Chữ dài và màu vẫn đủ tương phản |
| L07 | **en-XA**, giá trị 0/1/20 | Số lượng ghi chú | Plural, placeholder, vùng badge |
| L08 | **en-XA**, TalkBack | Danh sách/biểu mẫu | Nhãn và mô tả có ngữ nghĩa |
| L09 | **ar-XB**, màn hình hẹp | Điều hướng, list, form | RTL/bidi, icon, start/end |
| L10 | Ngôn ngữ thật đã dịch | Tất cả màn hình trọng tâm | Kiểm tra chất lượng dịch và đặc thù ngôn ngữ |
| L11 | Ngôn ngữ mặc định, cửa sổ chia đôi | Form | Responsive layout không phụ thuộc locale |
| L12 | Đổi locale sau khi nhập nháp | Form đang chỉnh sửa | Không mất dữ liệu do tái tạo màn hình |

Mỗi hàng là **một phép thử riêng**. Không cộng dồn trạng thái hoặc giả định L07 bắt đầu từ dữ liệu đã dùng ở L03.

### Quy trình lặp lại cho từng ca

1. Xác định build, Emulator/thiết bị, phiên bản Android, locale và cỡ chữ.
2. Mở màn hình từ một trạng thái có thể tái hiện.
3. Xác nhận ít nhất một **R.string** đã hiển thị dạng pseudo khi kiểm thử pseudo.
4. Kiểm tra phần văn bản, bố cục, sự kiện click và khả năng cuộn.
5. Chụp màn hình **trước/sau** nếu lỗi có tính trực quan.
6. Ghi tên resource, vị trí UI, độ rộng thiết bị, font scale và chính sách text đang dùng.
7. Sửa ở component/bố cục được chia sẻ, không chỉ thay chữ của một ngôn ngữ để né lỗi.
8. Chạy lại phép thử sau khi sửa, rồi xác nhận không làm hỏng ngôn ngữ mặc định.

## 13. Kiểm tra tràn văn bản trong Compose UI test

Compose UI test có thể giúp kiểm tra những điều kiện hành vi như **nút Lưu còn tồn tại, còn hiển thị và có thể click** trên màn hình. Tuy nhiên, test semantics thông thường **không tự chứng minh text không bị cắt giữa ký tự**.

Ví dụ một component có tag để test:

~~~kotlin
@Composable
fun SaveNoteAction(onSave: () -> Unit) {
    Button(
        onClick = onSave,
        modifier = Modifier
            .fillMaxWidth()
            .testTag("saveNoteButton")
    ) {
        Text(
            text = stringResource(R.string.save_note)
        )
    }
}
~~~

Compose UI test:

~~~kotlin
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import org.junit.Rule
import org.junit.Test

class SaveNotePseudoLayoutTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun saveActionIsReachable() {
        composeRule.setContent {
            MaterialTheme {
                SaveNoteAction(onSave = {})
            }
        }

        composeRule.onNodeWithTag("saveNoteButton")
            .assertIsDisplayed()
    }
}
~~~

Để test đúng **en-XA**, cần cấu hình locale của môi trường kiểm thử cho app; đoạn test trên **không tự bật pseudolocale**. Kết quả **assertIsDisplayed() PASS** chỉ nói rằng phần tử được xem là hiển thị theo semantics, **không chứng minh mọi ký tự trong Text đều đọc được**. Hãy kết hợp screenshot review hoặc kiểm tra **TextLayoutResult** ở những vùng text quan trọng.

### Quan sát text overflow bằng onTextLayout

Trong trường hợp cần kiểm tra một tiêu đề quan trọng, Compose có thể cung cấp thông tin layout của Text:

~~~kotlin
@Composable
fun ImportantScreenTitle(
    title: String,
    onVisualOverflow: (Boolean) -> Unit
) {
    Text(
        text = title,
        maxLines = 2,
        softWrap = true,
        onTextLayout = { result ->
            onVisualOverflow(result.hasVisualOverflow)
        }
    )
}
~~~

**hasVisualOverflow** là thông tin do **TextLayoutResult** cung cấp về overflow theo layout của Text. Callback trên là một **điểm quan sát**, không phải bằng chứng cho toàn bộ màn hình; parent clipping, nút bị che hoặc các thành phần chồng lấn cần kiểm tra bố cục/screenshot riêng.

Nếu dùng callback để cập nhật Compose state, tránh tạo vòng recomposition không cần thiết: chỉ cập nhật khi giá trị overflow thay đổi, và tốt nhất để logic đo/ghi nhận ở tầng kiểm thử hoặc debug thay vì khiến mỗi frame vẽ tạo tác vụ nghiệp vụ mới.

### Đối chiếu screenshot

Kiểm thử trực quan cần quan sát:

- Chữ bị cắt giữa ký tự hay chỉ xuống dòng?
- Dấu ba chấm có làm mất thông tin buộc phải đọc?
- Phần cuối text có nằm dưới navigation bar hoặc IME?
- Các nút có bị đẩy khỏi màn hình mà không cuộn đến được?
- Label, icon và đường viền có chồng lên nhau?
- Khi contentDescription dài, TalkBack đọc được đầy đủ thông điệp không?

Tự động hóa có thể hỗ trợ kiểm tra screenshot ở kích thước cố định, nhưng ngưỡng sai khác pixel cần xét phông chữ, render và phiên bản thiết bị. Không nên so khớp screenshot **pseudotext tuyệt đối** từ hai bản Android khác nhau nếu cơ chế biến đổi khác.

## 14. Cách ghi nhận và phân loại lỗi

Một lỗi khó sửa nếu báo cáo chỉ ghi **“en-XA bị vỡ layout”**. Nên mô tả chính xác.

**Ví dụ bug report:**

~~~text
Mã lỗi: L10N-UI-014
Bản dựng: debug (ghi version/code thực tế)
Thiết bị: Android Emulator, kích thước 320dp
Cấu hình: en-XA, font scale 1.3, portrait
Màn hình: Sửa ghi chú
Component: Nút Lưu trong form
Resource: R.string.save_note

Bước tái hiện:
1. Bật en-XA trong cấu hình được hỗ trợ.
2. Mở ghi chú ID thử nghiệm.
3. Nhấn Sửa và mở bàn phím.
4. Cuộn đến khu vực nút Lưu.

Kết quả thực tế:
Nhãn nút bị cắt, chỉ thấy phần đầu câu.

Kết quả mong đợi:
Nhãn được đọc đầy đủ; nút vẫn thao tác được.

Minh chứng:
Ảnh chụp màn hình, cấu hình font scale, vị trí UI.
~~~

Phân loại nguyên nhân giúp nhóm sửa nhanh:

| Nhóm lỗi | Dấu hiệu | Hướng điều tra |
|---|---|---|
| **L10N-RESOURCE** | Chuỗi không đổi khi en-XA đã áp dụng | Kiểm tra hardcode, nguồn stringResource, fallback |
| **L10N-LAYOUT** | Text tràn/chồng nút | Kiểm tra width, Row, weight, maxLines, scroll |
| **L10N-FORMAT** | Placeholder lộ ra hoặc exception | Kiểm tra string/plural format, kiểu tham số |
| **L10N-RTL** | Thứ tự layout hoặc icon sai ở ar-XB | Kiểm tra start/end, icon auto-mirroring, supportsRtl |
| **L10N-A11Y** | Label/mô tả khó đọc hoặc thiếu | Kiểm tra semantics, contentDescription, TalkBack |
| **L10N-STATE** | Đổi locale làm mất bản nháp | Kiểm tra state hoisting, rememberSaveable, SavedStateHandle/Room |
| **L10N-INSETS** | Nút bị bàn phím che | Kiểm tra imePadding, scroll, WindowInsets |

### Sửa đúng nguyên nhân, không sửa bằng cách rút ngắn bản dịch giả

Vì pseudolocale chỉ phục vụ QA, **không nên chỉnh chuỗi pseudo thành câu ngắn hơn** để thử nghiệm trở nên xanh. Cần thay đổi **bố cục hoặc cách xử lý chuỗi**. Nếu bản dịch thật dài và bắt buộc giữ ý nghĩa, thảo luận với người làm nội dung/dịch thuật về lựa chọn từ nhưng vẫn phải giữ layout đủ linh hoạt.

**Không nên đổi textSize xuống 9sp** chỉ để làm vừa một nút. Điều đó làm giảm khả năng đọc và có thể phá accessibility, nhất là khi người dùng tăng font scale.

## 15. Trường hợp riêng: dữ liệu động từ Room, ViewModel và WorkManager

Pseudolocalization xử lý **tài nguyên giao diện**, không biến đổi toàn bộ dữ liệu nghiệp vụ. Trong ứng dụng ghi chú ngoại tuyến:

- **Room** lưu tiêu đề/nội dung do người dùng nhập. Những nội dung đó phải được giữ nguyên khi chuyển locale.
- **ViewModel** xuất **StateFlow<UiState>**, ví dụ danh sách ghi chú, trạng thái loading/error và số lượng kết quả.
- **Compose** biến các trạng thái thành văn bản qua resources cho phần cần bản địa hóa.
- **WorkManager** xử lý đồng bộ sau khi mất mạng, có thể phát trạng thái retry/success; UI lấy chuỗi theo locale khi hiển thị.

Sơ đồ:

~~~mermaid
flowchart TD
    ROOM["Room: NoteEntity, Flow"] --> VM["ViewModel: UiState"]
    WORK["WorkManager: WorkInfo/state"] --> VM
    VM --> UI["Jetpack Compose"]
    RES["R.string / R.plurals<br/>pseudolocale qua Android resources"] --> UI
    UI --> SCREEN["Màn hình có text dài cần kiểm tra"]
~~~

Một UI state gọn:

~~~kotlin
data class NotesUiState(
    val notes: List<Note> = emptyList(),
    val isSyncing: Boolean = false,
    val errorType: SyncError? = null
)
~~~

Nếu **SyncError.NetworkUnavailable** là một mã lỗi, Composable có thể chọn:

~~~kotlin
val errorText = when (uiState.errorType) {
    SyncError.NetworkUnavailable ->
        stringResource(R.string.sync_network_error)
    null -> null
}
~~~

**sync_network_error** phải được khai báo trong **strings.xml** của app. Ví dụ chỉ minh họa ánh xạ lỗi sang resource ở UI, không phải đoạn code tự đủ nếu thiếu kiểu **SyncError** và các import.

Nếu ViewModel lưu hẳn chuỗi **"Không có mạng"** thành một property rồi UI hiển thị thẳng, pseudolocale có thể không biến đổi câu đó. Điều này không nhất thiết làm ứng dụng crash nhưng là tín hiệu kiến trúc i18n cần xem lại. Với nội dung được tạo từ backend có hỗ trợ bản dịch riêng, cần một chiến lược localization ở tầng dữ liệu/backend tương ứng.

### Nội dung dài do người dùng nhập

Một ghi chú có tiêu đề 80 ký tự hoặc đoạn văn nhiều dòng cũng có thể gây tràn, nhưng **không nên pseudo-transform trực tiếp dữ liệu người dùng** để thử. Hãy tạo **fixture dữ liệu dài riêng** trong môi trường test, đồng thời dùng en-XA cho nhãn/chuỗi hệ thống. Hai áp lực kết hợp giúp phát hiện vấn đề mà chỉ một trong hai khó bộc lộ.

## 16. Bài thực hành: tìm lỗi nội dung dài trong màn hình ghi chú

### Bối cảnh và dữ liệu

Một ứng dụng ghi chú Compose có:

- Tiêu đề màn hình từ **R.string.notes_title**.
- Nút Đồng bộ từ **R.string.sync_now**.
- Số ghi chú từ **R.plurals.note_count**.
- Biểu mẫu sửa ghi chú với **R.string.note_title_label**, **R.string.note_body_label**, **R.string.note_title_required**, **R.string.save_note**.
- Dữ liệu ghi chú lấy từ Room qua ViewModel, WorkManager cập nhật trạng thái đồng bộ khi có mạng.

Giả sử màn hình ban đầu bố trí tiêu đề và nút trên một Row, Text tiêu đề có **width(120.dp)** và **maxLines=1**, còn nút Lưu có width cố định **80.dp**.

**Đề bài:**

1. Chạy app ở ngôn ngữ mặc định, ghi lại màn hình baseline.
2. Kích hoạt **en-XA** trong môi trường Android hỗ trợ; xác minh văn bản của ít nhất một **R.string** được biến đổi.
3. Mở danh sách ở vùng rộng **320dp**, tăng **font scale lên 1.3**.
4. Ghi nhận lỗi ở tiêu đề màn hình và nhãn nút nếu xuất hiện.
5. Sửa layout để tiêu đề có thể xuống dòng, nút thao tác có không gian phù hợp; dùng một cột ở tình huống hẹp nếu cần.
6. Mở form sửa ghi chú, cố ý lưu với tiêu đề rỗng; kiểm tra văn bản lỗi dài không bị cắt và có thể cuộn đến nút Lưu khi IME mở.
7. Thử **noteCount = 0, 1, 20** để xác nhận plural và các thành phần hiển thị số lượng.
8. Chuyển sang **ar-XB** (nếu thiết bị hỗ trợ), kiểm tra start/end và icon điều hướng.
9. Chạy lại với ngôn ngữ thật và cỡ chữ mặc định để xác nhận việc sửa không phá layout ban đầu.

### Gợi ý tự đối chiếu

Với tiêu đề bị khóa ở 120dp, giả thuyết cần kiểm chứng là **nhãn dài không đủ không gian**. Để sửa:

~~~kotlin
@Composable
fun NotesHeaderFixed(
    onSyncClick: () -> Unit
) {
    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = stringResource(R.string.notes_title),
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.fillMaxWidth()
        )
        Button(
            onClick = onSyncClick,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(stringResource(R.string.sync_now))
        }
    }
}
~~~

Đây là một **lựa chọn đơn giản** ưu tiên đọc được đầy đủ trong vùng hẹp, không phải bố cục duy nhất đúng. Nếu màn hình rộng và câu ngắn, có thể dùng lại Row thích ứng như ví dụ **AdaptiveSyncHeader** ở mục 6.

**Kết quả mong đợi:**

| Ca | Điều cần đạt |
|---|---|
| en-XA, 320dp, 1.3x font | Tiêu đề và nhãn hành động thiết yếu vẫn đọc được |
| en-XA, form có lỗi | Thông báo lỗi đầy đủ, không chồng TextField/nút |
| en-XA, noteCount 0/1/20 | Không lộ placeholder, không crash và còn đủ chỗ cho số |
| en-XA, IME mở | Có thể cuộn tới trường và nút thao tác |
| ar-XB | Kiểm tra hướng bố cục và nội dung pha trộn |
| Ngôn ngữ mặc định | Bố cục sau sửa vẫn dễ dùng và không mất dữ liệu |

Không kết luận bài làm đạt chỉ vì **không crash**. Pseudolocale nhằm phát hiện vấn đề **khả năng đọc, bố cục và ngữ nghĩa**, vốn có thể vẫn tồn tại khi app chạy bình thường.

### Câu hỏi suy luận

1. Nếu en-XA đã được chọn nhưng chữ **"Lưu"** trong một nút vẫn hoàn toàn không đổi, bạn cần kiểm tra những khả năng gì?
2. Vì sao **Modifier.width(80.dp)** kết hợp **maxLines=1** dễ gây lỗi bản địa hóa?
3. Có nên rút ngắn thông báo lỗi trong string resource chỉ để tránh bị cắt ở en-XA không?
4. Vì sao **font scale 1.3** và màn hình 320dp tạo thử thách khác với chỉ bật en-XA?
5. Sau khi chuyển locale, tiêu đề ghi chú do người dùng nhập có cần tự đổi sang dạng pseudo không?
6. Vì sao ar-XB không thay thế kiểm thử dịch Ả Rập thật?
7. Test Compose **assertIsDisplayed()** PASS có chứng minh toàn bộ text trên nút đều hiển thị không?

### Đáp án gợi ý

1. Có thể chuỗi hardcode, chưa dùng stringResource, locale chưa áp dụng cho app, môi trường chưa bật pseudo hoặc nguồn văn bản là dữ liệu động. Xác minh cấu hình trước khi kết luận code sai.
2. Vì kích thước vùng hiển thị cố định và chỉ cho phép một dòng, trong khi độ dài văn bản và font thực tế thay đổi.
3. Không nên sửa nội dung kiểm thử để che lỗi. Ưu tiên điều chỉnh bố cục; bản dịch thật chỉ nên sửa theo chất lượng nội dung.
4. Nó tăng yêu cầu không gian do cỡ chữ, đồng thời giảm chiều rộng khả dụng; hai yếu tố có thể cộng hưởng gây tràn/chồng.
5. Không. Đó là dữ liệu nghiệp vụ của người dùng, không phải tài nguyên giao diện cần dịch.
6. Nó chủ yếu là phép thử hướng/bidi. Chất lượng ngôn ngữ, văn hóa và bố cục của bản dịch thật vẫn cần kiểm tra riêng.
7. Không. Semantics có thể báo nút hiển thị dù một phần chữ bị cắt; cần screenshot hoặc kiểm tra text layout phù hợp.

## 17. Những hiểu lầm và lỗi phổ biến

| Nhận định | Vấn đề | Cách làm đúng |
|---|---|---|
| “Ứng dụng không crash ở en-XA là đã bản địa hóa tốt.” | Có thể còn hàng chục lỗi chữ bị cắt và label sai. | Kiểm tra trực quan, tương tác, accessibility và string format. |
| “Bật en-XA là tất cả text đều dài hơn.” | Dữ liệu động và hardcode không nhất thiết được pseudo-transform. | Kiểm tra nguồn text và cấu hình locale thực tế. |
| “en-XA dùng để kiểm tra tiếng Anh chuẩn.” | Pseudotext không phải bản dịch tiếng Anh tự nhiên. | Dùng bản dịch thật để kiểm tra văn phong. |
| “ar-XB có thể thay cho thử chuỗi dài.” | Mục tiêu chính là RTL/bidi, không bao phủ mọi lỗi expansion. | Dùng cả hai phép thử theo mục tiêu. |
| “Nút bị cắt thì chỉ cần giảm font.” | Giảm khả năng đọc và phá hỗ trợ tiếp cận. | Làm layout thích ứng, cho xuống dòng/chuyển cột. |
| “Chỉ cần thử màn hình chính.” | Form, dialog, lỗi, notification có nhiều chuỗi dài hơn. | Ma trận màn hình và trạng thái quan trọng. |
| “stringResource tự chuyển dữ liệu Room sang pseudo.” | Room lưu nội dung nghiệp vụ không thuộc resources. | Chỉ localize UI labels; test dữ liệu động riêng. |
| “maxLines=1 luôn là lỗi.” | Với tên file phụ có cơ chế xem đầy đủ, ellipsis có thể hợp lý. | Quyết định theo thông tin có bắt buộc đọc đủ hay không. |
| “assertIsDisplayed chứng minh không có clipping.” | Nó không xác minh từng ký tự được render đầy đủ. | Kết hợp screenshot/text layout/bounds. |
| “Mọi lỗi RTL đều sửa bằng cách đảo chuỗi.” | Sai thứ tự ký tự và Unicode bidi. | Dùng hệ thống layout direction, start/end, kiểm tra icon thích hợp. |
| “Chọn pseudolocale trên hệ thống là app chắc chắn đã đổi.” | Per-app locale/resource filters có thể làm cấu hình khác mong đợi. | Xác minh trực tiếp bằng một chuỗi resource đã pseudo. |
| “Có pseudolocale thì không cần dịch thật.” | Không kiểm tra chất lượng văn hóa/ngôn ngữ. | Luôn kết hợp với kiểm thử bản dịch thực. |

## 18. Checklist nghiệm thu

- [ ] Pseudolocale **en-XA** được áp dụng thực tế trên app trong môi trường test, không chỉ được chọn ở Cài đặt.
- [ ] Có baseline so sánh ở ngôn ngữ mặc định và ít nhất một màn hình quan trọng.
- [ ] Các nhãn/chuỗi giao diện dùng **R.string/R.plurals**; không để hardcode những nội dung cần bản địa hóa.
- [ ] Tài nguyên mặc định đầy đủ và placeholders giữ đúng kiểu/thứ tự khi được định dạng.
- [ ] Tiêu đề, nút, tab, dialog và form không cắt mất nội dung quan trọng.
- [ ] Giao diện có thể chuyển sang bố cục một cột khi không gian hẹp.
- [ ] TextField và supportingText co giãn được; IME mở không che mất thao tác xác nhận.
- [ ] Các giá trị 0, 1 và số lượng lớn được thử với plurals và thành phần hiển thị.
- [ ] ContentDescription, thông báo lỗi và notification được kiểm tra bằng resources phù hợp.
- [ ] ar-XB đã được kiểm tra nếu dự án cần hỗ trợ RTL hoặc cần phát hiện lỗi start/end.
- [ ] Có test với màn hình nhỏ, font scale lớn, landscape/split screen, dark mode và TalkBack.
- [ ] Có kiểm thử dữ liệu dài thực từ Room/API **riêng với pseudolocale**.
- [ ] Mọi bug layout đều ghi lại locale, kích thước, font scale, trạng thái app và ảnh minh chứng.
- [ ] Đã chạy lại ngôn ngữ mặc định sau sửa, và thực hiện kiểm thử bản dịch thật trước phát hành.

## 19. Tổng kết

**Kiểm tra nội dung dài bằng pseudolocale** là bước chủ động để phát hiện lỗi giao diện Android trước khi các bản dịch được giao đầy đủ. **en-XA** tạo áp lực lên text và bố cục; **ar-XB** bổ sung bài kiểm tra hướng RTL/bidi. Các phép thử này có ý nghĩa nhất khi ứng dụng dùng **Android string resources**, thiết kế **Jetpack Compose** linh hoạt, và kiểm thử thật trên thiết bị/Emulator với **font scale**, **cửa sổ hẹp**, **bàn phím** và **accessibility**.

Trong kiến trúc Android thực tế, **ViewModel/Room/WorkManager** tiếp tục quản lý dữ liệu và đồng bộ; Compose đọc các **chuỗi giao diện qua tài nguyên**. Không biến dữ liệu của người dùng thành text giả lập; không sửa bằng cách cắt ngắn nội dung quan trọng. Quy trình đúng là **bật pseudo → xác nhận đã áp dụng → tìm text tràn → sửa bố cục dùng chung → chạy lại ma trận → kiểm tra bản dịch thật**.

### Tài liệu tham khảo

- [Android Developers — Test your app with pseudolocales](https://developer.android.com/guide/topics/resources/pseudolocales)
- [Android Developers — Localize your app](https://developer.android.com/guide/topics/resources/localization)
- [Android Developers — String resources](https://developer.android.com/guide/topics/resources/string-resource)
- [Android Developers — Support different languages and cultures](https://developer.android.com/training/basics/supporting-devices/languages)
- [Android Developers — App resources overview](https://developer.android.com/guide/topics/resources/providing-resources)
- [Android Developers — Resources in Compose](https://developer.android.com/develop/ui/compose/resources)
- [Android Developers — Adaptive layouts in Compose](https://developer.android.com/develop/ui/compose/layouts/adaptive)
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Per-app language preferences](https://developer.android.com/guide/topics/resources/app-languages)

