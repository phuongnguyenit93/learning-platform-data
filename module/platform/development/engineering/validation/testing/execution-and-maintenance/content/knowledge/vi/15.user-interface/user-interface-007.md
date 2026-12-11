# Quản lý download, upload, popup và nhiều cửa sổ

Các luồng download, upload, popup và nhiều cửa sổ thường dễ làm test UI thiếu ổn định vì chúng không chỉ thay đổi DOM của trang hiện tại. Download tạo ra một artifact bên ngoài trang; upload có thể mở file chooser của hệ điều hành hoặc kích hoạt xử lý nền; popup và tab mới tạo thêm page/window có vòng đời riêng; dialog có thể chặn tương tác cho tới khi được xử lý.

Muốn kiểm thử các luồng này đáng tin cậy, cần đồng bộ thao tác với đúng sự kiện của trình duyệt, kiểm tra kết quả thực tế và quản lý tài nguyên theo từng test. Một click thành công chưa chứng minh file đã tải xong, file đã upload thành công hoặc popup đã sẵn sàng. Test cần xác minh cả trạng thái giao diện, nội dung file, trạng thái nghiệp vụ và cleanup.

Bài viết tập trung vào cách tổ chức kiểm thử download, upload, popup, tab và nhiều cửa sổ trong browser automation. Ví dụ dùng Playwright Java và Selenium Java để minh họa các pattern phổ biến; API cụ thể có thể khác theo phiên bản framework và browser.

## 1. Phân biệt page, tab, window, popup và dialog

Trước khi viết test, cần xác định loại đối tượng đang được mở. Các thuật ngữ thường được dùng thay thế nhau nhưng vòng đời và cách điều khiển khác nhau.

| Khái niệm | Ý nghĩa trong kiểm thử |
|---|---|
| Page | Một trang tài liệu/browser page do automation framework quản lý. |
| Tab | Một cách browser hiển thị page trong giao diện tab. |
| Window | Một cửa sổ browser có thể chứa một hoặc nhiều tab tùy browser. |
| Popup | Page mới được mở từ thao tác của trang hiện tại, thường qua window.open hoặc target=_blank. |
| JavaScript dialog | Alert, confirm hoặc prompt do trang gọi; có thể chặn trang cho tới khi được xử lý. |
| Native file chooser | Hộp thoại chọn file của hệ điều hành; không phải DOM dialog thông thường. |
| Download | Tác vụ trình duyệt tải nội dung thành file; có lifecycle và kết quả riêng. |

Trong Playwright, một BrowserContext có thể quản lý nhiều Page. Popup được mở từ một page thường thuộc cùng BrowserContext. Trong Selenium, WebDriver thường chuyển giữa các cửa sổ bằng window handle. Không nên giả định page mới luôn xuất hiện trong cùng tab hoặc handle đầu tiên là tab cần thao tác.

### 1.1. Phân biệt JavaScript dialog và file chooser

JavaScript alert/confirm/prompt được browser automation API cung cấp event hoặc handler riêng. File chooser là giao diện native của hệ điều hành. Một số framework có API để chờ file chooser và gán file, nhưng cách ổn định thường là thiết lập trực tiếp file vào input type=file.

Không dùng cách xử lý alert để điều khiển file chooser. Cũng không tìm nút hoặc input DOM bên trong cửa sổ native của hệ điều hành như thể nó là HTML.

## 2. Nguyên tắc đồng bộ thao tác UI với browser event

Nhiều thao tác cần chờ sự kiện xảy ra sau click. Nếu test click trước rồi mới đăng ký listener, event có thể đã phát ra và bị bỏ lỡ.

### 2.1. Đăng ký chờ trước khi kích hoạt hành động

Pattern tổng quát:

~~~text
1. Tạo điều kiện chờ event.
2. Kích hoạt thao tác người dùng.
3. Nhận đối tượng hoặc event được tạo.
4. Chờ điều kiện hoàn tất.
5. Xác minh kết quả.
~~~

Với Playwright, các hàm như waitForDownload, waitForPopup và waitForFileChooser nhận callback thao tác. Framework đăng ký chờ trước rồi mới thực thi callback.

Với Selenium, có thể chờ điều kiện xuất hiện như window handle mới, element mới hoặc trạng thái file hoàn tất. Dùng explicit wait thay cho sleep cố định.

### 2.2. Chờ đúng điều kiện

Các điều kiện hữu ích:

- Download event đã được tạo.
- Download không còn trạng thái đang truyền và file đã lưu.
- Upload progress đạt trạng thái hoàn tất.
- Server trả response và record có trạng thái mong đợi.
- Popup xuất hiện và URL đúng.
- Page mới đã tải xong phần tử cần kiểm tra.
- Dialog được xử lý và trang tiếp tục hoạt động.

Không dùng document.readyState làm bằng chứng duy nhất cho ứng dụng có xử lý bất đồng bộ. Trang có thể đã load nhưng upload hoặc dữ liệu nền vẫn đang chạy.

### 2.3. Timeout phải phản ánh hành vi

Đặt timeout riêng cho từng loại thao tác theo đặc tính môi trường. Upload file lớn hoặc download qua sandbox có thể cần thời gian dài hơn một click UI thông thường. Timeout phải có giới hạn và khi hết hạn cần thu bằng chứng để phân loại lỗi.

## 3. Thiết kế test download

Download thường gồm nhiều giai đoạn: người dùng kích hoạt export, server tạo file, browser nhận response, trình duyệt tải file và ghi xuống thư mục đích.

### 3.1. Xác minh cả sự kiện và nội dung file

Một test download tốt nên xác minh:

- Đúng hành động đã tạo download.
- Tên file được đề xuất đúng.
- Download hoàn tất, không có lỗi.
- File tồn tại trong thư mục test.
- Kích thước file lớn hơn 0 nếu contract yêu cầu có nội dung.
- Định dạng và MIME type phù hợp.
- Nội dung file có dữ liệu mong đợi.
- File không bị cắt cụt hoặc chứa trang lỗi HTML thay cho dữ liệu.
- File được tạo trong thư mục riêng của test.

Chỉ kiểm tra file tồn tại là chưa đủ. Browser có thể đã tải một trang lỗi hoặc file rỗng mà không phản ánh kết quả nghiệp vụ mong đợi.

### 3.2. Playwright Java: chờ download trước khi click

~~~java
import com.microsoft.playwright.Download;
import com.microsoft.playwright.Page;

import java.nio.file.Path;

Download download = page.waitForDownload(() -> {
    page.getByRole(
        AriaRole.BUTTON,
        new Page.GetByRoleOptions().setName("Export report")
    ).click();
});

String suggestedName = download.suggestedFilename();
Path target = testOutputDirectory.resolve(safeFileName(suggestedName));

download.saveAs(target);

assertTrue(Files.exists(target));
assertTrue(Files.size(target) > 0);
~~~

Ví dụ minh họa cách chờ download event và lưu file vào thư mục test. Hàm safeFileName cần được triển khai để chỉ giữ tên file hợp lệ, không cho phép đường dẫn do server gợi ý thoát khỏi thư mục test. Trong code thực tế, cần kiểm tra download failure, MIME/format và nội dung file.

Playwright thường lưu file tải về trong thư mục tạm do framework quản lý. Nếu cần giữ file sau khi BrowserContext đóng, hãy saveAs tới đường dẫn do test sở hữu trước khi đóng context.

### 3.3. Tên file và Content-Disposition

Tên file có thể đến từ header Content-Disposition hoặc từ URL. Kiểm tra:

- Tên file có đúng nghiệp vụ.
- Phần mở rộng phù hợp với định dạng.
- Unicode và dấu tiếng Việt được xử lý đúng.
- Tên file không chứa ký tự đường dẫn nguy hiểm.
- Filename không bị trùng khi nhiều download xảy ra cùng lúc.
- Quy tắc tên file khi export theo ngày, user hoặc filter.

Không nối trực tiếp tên file từ response vào đường dẫn filesystem. Loại bỏ path separator và các thành phần traversal; resolve đường dẫn rồi xác minh vẫn nằm bên trong thư mục test.

### 3.4. Xác minh định dạng và dữ liệu

Tùy loại file, dùng parser phù hợp để kiểm tra nội dung:

- CSV: header, số dòng, encoding, delimiter, quoting và giá trị.
- JSON: parse thành cấu trúc, kiểm tra schema và field.
- XML: parse an toàn và xác minh node/namespace.
- PDF: kiểm tra file hợp lệ, metadata hoặc text cần thiết.
- XLSX: mở workbook và kiểm tra sheet/cell.
- ZIP: kiểm tra archive mở được, entry dự kiến và checksum.
- Image: kiểm tra MIME, dimensions hoặc nội dung theo mục tiêu.

Tránh chỉ so sánh toàn bộ file byte-for-byte nếu file chứa timestamp, metadata hoặc thứ tự record không ổn định. Khi cần kiểm tra nội dung, parse và so sánh dữ liệu có ý nghĩa; khi cần kiểm tra artifact bất biến, dùng checksum đã định nghĩa.

### 3.5. Download thất bại và file rỗng

Các tình huống cần test:

- Server trả 4xx/5xx.
- Session hết hạn khi tải.
- Quyền export bị từ chối.
- File quá lớn hoặc vượt giới hạn.
- Network bị ngắt giữa chừng.
- Export job hoàn tất nhưng không có dữ liệu.
- File tạo ra sai định dạng.
- Download bị hủy bởi người dùng.

Xác minh UI hiển thị trạng thái lỗi phù hợp và không báo thành công khi artifact chưa hoàn chỉnh. Nếu hệ thống trả file rỗng hợp lệ khi không có dữ liệu, contract cần nói rõ để test không mặc định size phải lớn hơn 0.

## 4. Quản lý thư mục download trong CI

Mỗi test hoặc test worker nên có thư mục download riêng. Tránh để nhiều test cùng ghi file tên report.csv vào một folder dùng chung.

### 4.1. Tạo thư mục theo run và test

Một cấu trúc ví dụ:

~~~text
artifacts/
  run-8421/
    test-export-orders/
      orders-2026-12.csv
    test-export-customers/
      customers-2026-12.csv
~~~

Đường dẫn thực tế nên được cấp bởi test runner hoặc framework. Không hardcode thư mục Downloads của người dùng vì nó phụ thuộc máy, browser profile và quyền của runner.

### 4.2. Dọn file sau test

Cleanup cần:

- Chỉ xóa thư mục thuộc test hiện tại.
- Đợi parser và stream đóng file trước khi xóa.
- Không xóa artifact trước khi report hoặc failure evidence được lưu.
- Giữ file thất bại theo retention có kiểm soát nếu cần điều tra.
- Ghi rõ artifact nào được giữ và lý do.

Trên Windows, file có thể vẫn bị khóa nếu stream hoặc workbook handle chưa đóng. Đóng mọi stream trước cleanup và dùng try-with-resources cho parser.

### 4.3. Không dùng sleep để đợi file xuất hiện

Trong Selenium hoặc framework không cung cấp download event trực tiếp, cấu hình download directory riêng rồi poll điều kiện hoàn tất:

- File tạm của browser không còn tồn tại.
- File đích đã xuất hiện.
- Kích thước ổn định qua một số lần kiểm tra.
- File có thể mở bằng parser.
- Nội dung đạt assertion.

Chỉ kiểm tra kích thước ổn định chưa chứng minh file đúng. Cần kiểm tra định dạng và nội dung. Poll có deadline và thông báo lỗi nếu file không hoàn tất.

## 5. Thiết kế test upload

Upload gồm lựa chọn file, gửi request, xử lý ở server và cập nhật trạng thái UI. File chooser chỉ là một phần của luồng.

### 5.1. Các điểm cần xác minh

- Đúng file được chọn.
- File name, type và size được nhận diện.
- UI hiển thị tên file hoặc preview đúng.
- Validation client-side và server-side hoạt động.
- Upload progress phản ánh đúng trạng thái.
- Server trả kết quả thành công hoặc lỗi.
- Resource được tạo có thể đọc lại hoặc tải xuống.
- File được lưu đúng owner/namespace.
- Không tạo record trùng khi retry.
- Temporary file được cleanup.

### 5.2. Playwright Java: gán file vào input

~~~java
Path uploadFile = testDataDirectory.resolve("sample-invoice.pdf");

page.locator("input[type='file']").setInputFiles(uploadFile);

assertTrue(
    page.getByText("sample-invoice.pdf").isVisible()
);

page.getByRole(
    AriaRole.BUTTON,
    new Page.GetByRoleOptions().setName("Upload")
).click();

assertTrue(
    page.getByText("Upload complete").isVisible()
);
~~~

Cách này gán file trực tiếp vào HTML input và không cần thao tác hộp thoại native. Selector nên dựa trên label, role hoặc test ID ổn định. Nếu trang tự động upload ngay sau khi chọn file, không click nút upload lần nữa.

### 5.3. Selenium Java: sendKeys vào input file

~~~java
Path uploadFile = testDataDirectory.resolve("sample-invoice.pdf");

WebElement fileInput = driver.findElement(
    By.cssSelector("input[type='file']")
);

fileInput.sendKeys(uploadFile.toAbsolutePath().toString());

wait.until(
    ExpectedConditions.visibilityOfElementLocated(
        By.cssSelector("[data-testid='upload-complete']")
    )
);
~~~

Selenium gửi đường dẫn tuyệt đối vào input type=file. Cách này thường ổn định hơn điều khiển hộp thoại chọn file của hệ điều hành. Nếu input bị ẩn, tìm cách tương tác được hỗ trợ bởi ứng dụng hoặc browser automation policy; không tùy tiện sửa DOM production behavior chỉ để test pass.

### 5.4. File chooser event

Nếu ứng dụng chỉ tạo file input sau khi click nút hoặc dùng file chooser API, Playwright có thể chờ file chooser trước khi kích hoạt:

~~~java
FileChooser chooser = page.waitForFileChooser(() -> {
    page.getByRole(
        AriaRole.BUTTON,
        new Page.GetByRoleOptions().setName("Choose file")
    ).click();
});

chooser.setFiles(uploadFile);
~~~

Đăng ký wait trước click để không bỏ lỡ sự kiện. Với nhiều file, dùng API setFiles theo contract của framework và kiểm tra số lượng, thứ tự cùng tên file hiển thị.

## 6. Kiểm tra validation của upload

Upload validation thường có ở cả client và server. Test chỉ kiểm tra thông báo ở browser có thể bỏ sót trường hợp server nhận file trực tiếp qua API hoặc client-side validation bị bypass.

### 6.1. Nhóm test theo loại file

| Trường hợp | Kỳ vọng cần xác minh |
|---|---|
| Định dạng được hỗ trợ | Upload thành công và file có thể sử dụng. |
| Phần mở rộng không hỗ trợ | Hiển thị lỗi và server không tạo resource hợp lệ. |
| MIME type không khớp nội dung | Server từ chối hoặc xử lý theo policy. |
| File rỗng | Kết quả theo contract, không crash. |
| File vượt giới hạn | Bị từ chối với thông báo rõ ràng. |
| Tên file Unicode | Tên hiển thị và lưu trữ đúng. |
| Tên trùng | Có quy tắc replace, version hoặc reject rõ. |
| File hỏng | Parser/server báo lỗi có kiểm soát. |
| Nhiều file | Giới hạn số lượng và kết quả từng file đúng. |

Không chỉ dựa vào phần mở rộng file. Server cần xác minh nội dung và loại file theo policy vì phần mở rộng và MIME do client cung cấp có thể bị giả mạo.

### 6.2. Kích thước và giới hạn

Test các biên:

- File nhỏ nhất được hỗ trợ.
- File sát dưới giới hạn.
- File đúng giới hạn.
- File vượt giới hạn một lượng nhỏ.
- Nhiều file có tổng dung lượng lớn.
- Upload bị ngắt khi đang truyền.

Đọc giới hạn từ cấu hình hoặc contract của ứng dụng. Không tự đặt một ngưỡng khác rồi coi đó là yêu cầu sản phẩm.

### 6.3. Kiểm tra nội dung sau upload

Sau khi UI báo thành công, xác minh resource bằng read API hoặc download lại file nếu phù hợp. So sánh checksum khi yêu cầu bảo toàn byte; nếu server chuyển đổi file, kiểm tra nội dung và metadata theo contract.

Kiểm tra quyền truy cập: user upload có thể đọc file của mình; user khác chỉ đọc được khi policy cho phép. Dữ liệu test cần dùng namespace và owner riêng.

### 6.4. Upload lớn, chunk và resume

Nếu sản phẩm hỗ trợ multipart/chunked upload, test thêm:

- Chunk đến đủ và đúng thứ tự hoặc được ghép theo offset.
- Chunk duplicate không nhân bản dữ liệu.
- Mất kết nối rồi resume từ checkpoint.
- Hết hạn upload session.
- Một chunk bị hỏng checksum.
- Người dùng hủy upload.
- Server cleanup phần upload dang dở.
- File cuối cùng có checksum và kích thước mong đợi.

Không mô phỏng resume bằng cách gửi lại toàn bộ file nếu mục tiêu là xác minh giao thức chunk/resume.

## 7. Progress, completion và trạng thái upload bất đồng bộ

Upload có thể được chấp nhận trước khi server xử lý xong. UI có thể hiển thị Uploading, Processing, Scanning hoặc Ready.

### 7.1. Không nhầm request hoàn tất với file sẵn sàng

HTTP response có thể chỉ xác nhận bytes đã được nhận. Server còn có thể:

- Quét malware.
- Giải nén hoặc chuyển đổi.
- Tạo thumbnail.
- Đọc metadata.
- Đẩy file sang object storage.
- Cập nhật search index.
- Chờ policy approval.

Test cần chờ trạng thái cuối theo contract, ví dụ READY hoặc REJECTED. Nếu chỉ chờ progress bar biến mất, file có thể vẫn đang xử lý nền.

### 7.2. Kiểm tra progress có ý nghĩa

Progress bar có thể dựa trên bytes gửi, bytes server xác nhận hoặc stage xử lý. Xác định semantics trước khi assert. Không kiểm tra từng phần trăm nếu browser/network khiến update không đều; thay vào đó kiểm tra trạng thái bắt đầu, có tiến triển và terminal state.

### 7.3. Tránh race giữa upload và thao tác tiếp theo

Nếu test click Save hoặc mở file ngay sau khi chọn, thao tác có thể xảy ra trước khi upload hoàn tất. Chờ trạng thái hoàn tất và xác minh resource ID/metadata trước khi thao tác tiếp.

## 8. Dialog: alert, confirm, prompt và beforeunload

JavaScript dialog có thể chặn trang. Nếu test không đăng ký handler, browser automation framework có thể tự dismiss dialog hoặc hành vi phụ thuộc framework.

### 8.1. Đăng ký handler trước khi kích hoạt

Ví dụ Playwright Java:

~~~java
page.onDialog(dialog -> {
    assertEquals("Delete this file?", dialog.message());
    dialog.accept();
});

page.getByRole(
    AriaRole.BUTTON,
    new Page.GetByRoleOptions().setName("Delete")
).click();
~~~

Đăng ký listener trước click để không bỏ lỡ dialog. Với confirm, có thể accept hoặc dismiss tùy kịch bản. Với prompt, kiểm tra message và nhập giá trị theo API dialog của phiên bản đang dùng.

### 8.2. Kiểm tra cả hai nhánh accept và dismiss

Với hành động phá hủy, test cần xác minh:

- Accept thực hiện thao tác và trạng thái cập nhật.
- Dismiss không thực hiện thao tác.
- Dialog có đúng nội dung.
- Trang tiếp tục hoạt động sau khi dialog đóng.
- Không xuất hiện side effect ngoài dự kiến.

Không chỉ assert dialog đã xuất hiện. Cần xác minh kết quả nghiệp vụ tương ứng với lựa chọn.

### 8.3. beforeunload

beforeunload có thể xuất hiện khi rời trang có thay đổi chưa lưu. Browser có thể giới hạn nội dung dialog và cách hiển thị phụ thuộc phiên bản. Test nên xác minh behavior mà người dùng có thể quan sát, ví dụ giữ lại trang khi chọn ở lại hoặc rời trang khi xác nhận.

Không phụ thuộc vào exact text của browser-native beforeunload nếu browser không cung cấp nội dung ổn định.

### 8.4. Native dialog khác DOM modal

Một modal do ứng dụng dựng bằng HTML là DOM element; có thể tương tác bằng locator, role và accessibility tree. JavaScript alert/confirm/prompt là browser dialog. File chooser là native OS UI. Dùng đúng API cho từng loại.

## 9. Popup và tab mới với Playwright

Popup thường được mở bởi click vào link hoặc button. Cần chờ popup event trong cùng thao tác để tránh race.

### 9.1. Chờ popup trước khi click

~~~java
Page popup = page.waitForPopup(() -> {
    page.getByRole(
        AriaRole.LINK,
        new Page.GetByRoleOptions().setName("Open invoice")
    ).click();
});

popup.waitForLoadState();
assertTrue(popup.url().contains("/invoice/"));
assertTrue(popup.getByRole(
    AriaRole.HEADING,
    new Page.GetByRoleOptions().setName("Invoice details")
).isVisible());
~~~

Ví dụ chờ popup được tạo từ page hiện tại. Trong code thực tế, có thể cần chờ một load state hoặc locator cụ thể thay vì mặc định chờ toàn bộ network idle, vì ứng dụng có kết nối dài hoặc request nền liên tục.

### 9.2. Popup và page mới trong BrowserContext

Có thể theo dõi page mới được tạo trong BrowserContext nếu hành động không nhất thiết mở popup trực tiếp từ page hiện tại. Sau khi nhận Page, kiểm tra URL, opener relationship nếu cần và nội dung trang.

Không dùng pages().get(1) như một giả định cố định. Thứ tự page có thể thay đổi khi test chạy song song hoặc ứng dụng mở nhiều trang.

### 9.3. Đóng popup và trở lại trang gốc

Sau khi xác minh, đóng popup nếu test sở hữu nó. Xác minh page gốc vẫn mở và có trạng thái đúng. Nếu popup mở từ link external, không phụ thuộc dịch vụ bên ngoài không ổn định; dùng route mock hoặc môi trường test được kiểm soát khi phù hợp.

## 10. Nhiều cửa sổ với Selenium

Selenium dùng window handle để xác định cửa sổ hiện tại. Sau thao tác mở cửa sổ, lấy tập handle trước và sau rồi xác định handle mới.

### 10.1. Chuyển sang cửa sổ mới

~~~java
Set<String> handlesBefore = driver.getWindowHandles();

driver.findElement(By.id("open-report")).click();

wait.until(d -> d.getWindowHandles().size() > handlesBefore.size());

Set<String> newHandles = new HashSet<>(driver.getWindowHandles());
newHandles.removeAll(handlesBefore);

assertEquals(1, newHandles.size());

String popupHandle = newHandles.iterator().next();
driver.switchTo().window(popupHandle);

wait.until(ExpectedConditions.urlContains("/report"));
assertTrue(driver.getTitle().contains("Report"));
~~~

Không giả định handle mới là phần tử cuối trong danh sách. Window handle không phải thứ tự tab được cam kết.

### 10.2. Trở về cửa sổ gốc

~~~java
driver.close();
driver.switchTo().window(originalHandle);

wait.until(ExpectedConditions.visibilityOfElementLocated(
    By.id("main-dashboard")
));
~~~

Chỉ gọi close khi đang đứng ở cửa sổ test sở hữu. Nếu đóng cửa sổ cuối cùng, WebDriver session có thể kết thúc hoặc không còn cửa sổ để chuyển về. Quản lý handle gốc và handle popup rõ ràng.

### 10.3. Khi ứng dụng mở nhiều cửa sổ

Nếu một thao tác mở nhiều page, xác định từng page bằng URL, title, nội dung hoặc marker riêng. Không chọn tùy tiện một handle. Test cần xác minh số cửa sổ mong đợi, nội dung từng cửa sổ và cleanup tất cả cửa sổ do scenario tạo.

## 11. Nhiều page và context trong Playwright

Playwright BrowserContext cô lập cookies, local storage và session storage giữa các context. Các Page trong cùng context chia sẻ trạng thái browser context theo quy tắc của browser.

### 11.1. Dùng context riêng cho test

Mỗi test nên dùng BrowserContext riêng nếu cần isolation. Popup thuộc page mở nó và thường dùng chung context, nên có thể chia sẻ login/session như thiết kế browser.

Nếu cần kiểm tra hai user hoặc hai phiên đăng nhập độc lập, tạo hai context thay vì chỉ hai page trong cùng context.

### 11.2. Quản lý danh sách page

Có thể kiểm tra số page đang mở trong context, nhưng nên xác định page bằng dấu hiệu cụ thể. Page có thể đóng bất ngờ khi user flow kết thúc hoặc redirect. Kiểm tra page.isClosed trước thao tác tiếp theo và thu URL cuối khi lỗi.

### 11.3. Page lifecycle và cleanup

Đóng page do test tạo, rồi đóng context ở teardown. Không đóng page gốc do framework fixture dùng chung nếu nó không thuộc quyền sở hữu của test. Nếu một page vẫn có download đang chạy, xử lý download và lưu artifact trước khi đóng context.

## 12. Upload và download nhiều file

Các giao diện hỗ trợ nhiều file có thể có hành vi riêng về thứ tự, giới hạn, lỗi từng file và retry.

### 12.1. Upload nhiều file

Kiểm tra:

- Cho phép số lượng file theo policy.
- Từng file có trạng thái riêng.
- Một file lỗi có làm hủy toàn bộ batch hay không.
- Tên trùng được xử lý nhất quán.
- Thứ tự hiển thị có đúng contract.
- Hủy một file có ảnh hưởng file khác không.
- Retry chỉ áp dụng cho file thất bại nếu thiết kế hỗ trợ.

Dùng tập file riêng cho mỗi test và gắn identifier cho từng file. Không chỉ assert tổng số file thành công nếu cần biết chính xác file nào bị lỗi.

### 12.2. Download nhiều file

Nếu click nhiều export liên tiếp, chờ từng download event và lưu với tên duy nhất. Tránh race ghi cùng tên file. Nếu ứng dụng đóng gói nhiều file thành ZIP, kiểm tra archive và danh sách entry thay vì chỉ xác minh file ZIP tồn tại.

### 12.3. Giới hạn concurrency

Upload/download đồng thời có thể làm cạn connection, disk hoặc memory. Chọn số worker theo tài nguyên runner và giới hạn của ứng dụng. Khi test concurrency, ghi số lượng tác vụ và kết quả từng tác vụ để có thể phân tích.

## 13. Bảo mật và quyền truy cập file

Upload/download là bề mặt bảo mật quan trọng. UI test nên bao phủ các quy tắc quyền và xử lý tên/nội dung file.

### 13.1. Upload

Các trường hợp cần xem xét:

- Extension giả mạo.
- MIME type không khớp magic bytes.
- File quá lớn.
- Filename có path separator hoặc ký tự điều khiển.
- Archive chứa đường dẫn traversal.
- Archive bomb hoặc giải nén vượt giới hạn.
- File độc hại được xử lý bởi malware scanner.
- User không có quyền upload vào resource đích.
- Upload trùng hoặc thay thế file đã có.

Dùng file test vô hại và fixture được phê duyệt. Không đưa malware thật vào pipeline; với kiểm tra antivirus, dùng test signature an toàn do nhà cung cấp scanner hỗ trợ.

### 13.2. Download

Kiểm tra authorization cho:

- Người sở hữu file.
- User cùng tenant.
- User khác tenant.
- User đã bị thu hồi quyền.
- Link download đã hết hạn.
- Signed URL hết hạn hoặc bị dùng sai scope.

Không chỉ kiểm tra nút Download có bị ẩn. Gọi trực tiếp endpoint trong test bảo mật hoặc kiểm tra response để xác minh server thực thi authorization.

### 13.3. Filename và path traversal

Server cần chuẩn hóa tên file và lưu file vào storage key do hệ thống kiểm soát. Không dùng filename từ client làm path trực tiếp. Test các chuỗi chứa ../, slash, backslash, ký tự Unicode tương tự slash và tên reserved trên hệ điều hành.

Khi kiểm tra download, xác minh file chỉ được lưu trong thư mục artifact của test. Dùng path normalization và kiểm tra đường dẫn cuối vẫn nằm dưới root được cấp.

## 14. Xử lý flakiness và lỗi thường gặp

### 14.1. Click thành công nhưng không có download

Nguyên nhân có thể là handler chưa đăng ký, nút bị disabled, export job chưa hoàn tất, popup blocker hoặc server trả response lỗi. Chờ download event trước click và ghi response/console/network evidence khi timeout.

### 14.2. Download file rỗng hoặc bị cắt

Có thể test đọc file trước khi download hoàn tất, browser còn ghi file tạm hoặc server stream bị ngắt. Dùng download lifecycle event, saveAs và kiểm tra parser/checksum sau khi hoàn tất.

### 14.3. Upload không nhận file

Kiểm tra locator có đúng input type=file, file path có tồn tại và runner có quyền đọc. Nếu input được render sau thao tác, chờ input xuất hiện hoặc chờ file chooser event trước khi set file.

### 14.4. Popup không được tìm thấy

Có thể popup event bị bỏ lỡ, browser mở tab mới trong context, popup bị chặn hoặc thao tác không tạo page. Đăng ký wait trước click; dùng context page event nếu phù hợp; kiểm tra số page và console/network log.

### 14.5. Chọn nhầm window handle

Không dựa vào thứ tự handle. So sánh tập handle trước/sau và xác định cửa sổ theo URL, title hoặc nội dung.

### 14.6. Dialog làm test treo

Đăng ký dialog handler trước thao tác. Xác minh message và chọn accept/dismiss theo kịch bản. Nếu framework tự dismiss khi không có listener, test có thể vô tình đi qua nhánh khác với ý định.

### 14.7. Cleanup làm mất bằng chứng

Không xóa download hoặc upload fixture trước khi assertion và artifact capture hoàn tất. Nếu test thất bại, lưu screenshot, trace và metadata cần thiết trước teardown.

## 15. Tổ chức test data, artifact và CI

Test file cần có nguồn rõ ràng và ổn định. Không phụ thuộc file cá nhân trên máy developer hoặc thư mục Downloads có sẵn.

### 15.1. Quản lý fixture upload

Fixture nên được version hóa hoặc tạo trong test setup. Ghi:

- Tên fixture và revision.
- Kích thước.
- MIME type mong đợi.
- Checksum nếu cần.
- Nội dung test có nhạy cảm hay không.
- Mục tiêu của fixture: valid, empty, oversized, malformed hoặc Unicode.

Với file lớn, có thể sinh file tạm bằng generator trong test setup thay vì commit artifact lớn. Generator cần deterministic khi test so sánh checksum hoặc nội dung.

### 15.2. Artifact khi test thất bại

Có thể lưu:

- Screenshot trước/sau thao tác.
- Browser trace và console log.
- Network request/response metadata đã redaction.
- Downloaded file hoặc checksum.
- Upload response/resource ID.
- Popup URL, title và window handles.
- Thời gian từng stage.
- Cleanup status.

Không lưu token, cookie, nội dung nhạy cảm hoặc file người dùng thật vào artifact. Áp dụng retention và access control theo chính sách CI.

### 15.3. Headless và browser version

Download behavior, dialog và popup có thể khác theo browser/version hoặc policy. Pin browser và automation framework version trong CI, chạy smoke test trên cấu hình chính thức và ghi browser name/version cùng OS/platform.

Nếu sản phẩm hỗ trợ nhiều browser, chạy matrix theo phạm vi được yêu cầu. Không suy ra tương thích cross-browser từ một lần chạy Chromium.

### 15.4. Quyền filesystem và disk capacity

CI runner cần quyền ghi vào thư mục artifact và đủ dung lượng. Với nhiều download lớn, theo dõi disk usage. Dùng thư mục tạm riêng theo job, tránh lưu file vào workspace dùng chung giữa nhiều pipeline.

## 16. Mẫu cấu trúc test và teardown

Một test file operation có thể tổ chức theo các giai đoạn:

~~~text
Arrange
  - Create isolated browser context.
  - Create unique test namespace.
  - Prepare upload fixture and download directory.
  - Register download/dialog/popup wait as needed.

Act
  - Select/upload file or click export.
  - Trigger popup or handle dialog.
  - Wait for browser event and application completion.

Assert
  - Verify UI state.
  - Verify server-side resource state.
  - Verify file metadata and content.
  - Verify popup URL/content and original page state.

Capture
  - Save screenshot, trace and relevant metadata on failure.
  - Preserve artifact needed for diagnosis.

Cleanup
  - Close owned popup pages.
  - Close browser context.
  - Remove temporary files and namespace.
  - Retain failure evidence under policy.
~~~

### 16.1. Teardown phải chịu được test thất bại

Nếu setup tạo thư mục nhưng upload chưa bắt đầu, teardown vẫn cần chạy an toàn. Nếu popup không mở, cleanup không được giả định popup handle luôn tồn tại. Nếu download thất bại, không cố parse file chưa được tạo.

Dùng null-safe cleanup hoặc resource wrapper. Đảm bảo teardown không che mất lỗi gốc; nếu cleanup cũng thất bại, ghi cả hai lỗi và resource liên quan.

### 16.2. Tách browser resource và application resource

BrowserContext/Page là tài nguyên browser. Uploaded object, export job và server-side temporary file là tài nguyên ứng dụng. Đóng browser không tự xóa object đã upload. Cleanup cần gọi API hoặc cơ chế fixture của ứng dụng để xóa resource thuộc test.

## 17. Ma trận kiểm thử gợi ý

| Nhóm | Kịch bản đại diện | Assertion chính |
|---|---|---|
| Download | File hợp lệ, export không có dữ liệu, export lỗi. | Event, tên file, định dạng, nội dung và trạng thái UI. |
| Download | File lớn hoặc tải bị ngắt. | Timeout, cancel/error state, không giữ file hỏng như thành công. |
| Upload | File hợp lệ và nhiều file. | File được nhận, trạng thái server và metadata đúng. |
| Upload | Sai type, quá lớn, file rỗng/hỏng. | Validation và lỗi có kiểm soát. |
| Upload | Mất kết nối, retry hoặc resume. | Không duplicate, checksum cuối đúng. |
| Dialog | Alert, confirm accept/dismiss, prompt. | Nội dung dialog, nhánh nghiệp vụ và page state. |
| Popup | Mở tab mới, external link, popup bị chặn. | Page đúng, URL/content và cleanup. |
| Multi-window | Hai hoặc nhiều cửa sổ cùng tồn tại. | Chọn đúng handle, dữ liệu đúng từng cửa sổ. |
| Security | Quyền upload/download, filename traversal. | Server enforce authorization và path an toàn. |
| CI | Headless, nhiều worker, disk đầy hoặc browser update. | Artifact, isolation, timeout và failure evidence. |

Không nhất thiết chạy mọi trường hợp ở mỗi pull request. Chọn smoke coverage nhanh cho PR, chạy đầy đủ validation và browser matrix theo lịch, đồng thời chạy security/resilience cases khi thay đổi liên quan.

## 18. Checklist vận hành

### Trước khi chạy

- [ ] Browser và automation framework version được pin.
- [ ] Mỗi test có BrowserContext hoặc window state được cô lập.
- [ ] Upload fixture có revision, MIME type và checksum khi cần.
- [ ] Download directory riêng theo test/run.
- [ ] File system có quyền ghi và đủ dung lượng.
- [ ] Event wait được đăng ký trước thao tác kích hoạt.
- [ ] Timeout và deadline phù hợp với kích thước file và môi trường.
- [ ] Test data không chứa thông tin nhạy cảm.

### Trong khi chạy

- [ ] Download event được chờ và file được lưu trước khi đóng context.
- [ ] File được xác minh nội dung/định dạng, không chỉ kiểm tra tồn tại.
- [ ] Upload chờ trạng thái server cuối theo contract.
- [ ] Dialog được xử lý theo nhánh accept/dismiss có chủ đích.
- [ ] Popup/page mới được xác định bằng URL hoặc marker, không dựa vào index.
- [ ] Window handle gốc được lưu trước khi chuyển cửa sổ.
- [ ] Mỗi thao tác có run/test ID và artifact metadata.
- [ ] Polling dùng condition-based wait thay vì fixed sleep.

### Sau khi chạy

- [ ] Popup và page do test tạo được đóng.
- [ ] Browser context được đóng đúng quyền sở hữu.
- [ ] Server-side upload/export resource được cleanup.
- [ ] File tạm được xóa sau khi artifact cần thiết đã lưu.
- [ ] Failure screenshot/trace/download evidence được giữ theo retention.
- [ ] Cleanup failure được ghi riêng.
- [ ] Không có file hoặc window tồn dư làm nhiễm test tiếp theo.

## Kết luận

Download, upload, popup và nhiều cửa sổ cần được kiểm thử như những luồng có lifecycle riêng. Test phải chờ đúng browser event, xác minh trạng thái ứng dụng và nội dung artifact, quản lý page/window handle rõ ràng, đồng thời cleanup cả tài nguyên browser lẫn tài nguyên phía server.

Trong CI/CD, thư mục file cần được cô lập theo test, browser version và quyền filesystem phải được kiểm soát, còn trace, screenshot và file bằng chứng cần được lưu có chọn lọc. Khi các thao tác được đồng bộ bằng event và condition-based wait, có deadline, dữ liệu riêng và assertion theo contract, test UI sẽ ít flaky hơn và kết quả có thể tái lập, truy vết khi có lỗi.
