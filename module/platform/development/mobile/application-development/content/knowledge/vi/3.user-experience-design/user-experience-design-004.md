# Thiết kế trạng thái loading, empty, error và thành công

## 1. Vì sao bốn trạng thái quyết định chất lượng trải nghiệm di động?

Một màn hình ứng dụng không chỉ có hình dạng khi dữ liệu đã sẵn sàng. Người dùng còn nhìn thấy màn hình **đang tải (loading)**, **chưa có nội dung (empty)**, **gặp lỗi (error)** và **đã hoàn tất hoặc hiển thị nội dung thành công (success)**. Các trạng thái này thường xuất hiện khi mạng chậm, thiết bị mất kết nối, người dùng từ chối quyền truy cập, ứng dụng chuyển sang nền hoặc tác vụ đồng bộ bị hệ điều hành hoãn lại.

Trong chương **Thiết kế trải nghiệm** của module **MOBILE_APPLICATION_DEVELOPMENT**, thiết kế trạng thái là một phần của quy trình xây dựng, kiểm thử và phát hành ứng dụng **Android và iOS**. Cần xem xét cả SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và giới hạn của framework đa nền tảng. Một UI đẹp ở trạng thái thành công nhưng không cho biết điều gì xảy ra sau khi bấm “Lưu” hoặc mất mạng vẫn là một trải nghiệm chưa hoàn chỉnh.

Sau bài học, người học có thể:

- Xác định đúng trạng thái từ dữ liệu, yêu cầu mạng và hành động của người dùng.
- Thiết kế nội dung, phản hồi trực quan, khả năng trợ năng và hành động tiếp theo cho từng trạng thái.
- Xử lý các trường hợp thường bị bỏ sót: dữ liệu cũ, tải lại ở nền, không có kết quả lọc, từ chối quyền, thành công cục bộ nhưng chưa đồng bộ máy chủ.
- Mô tả chuyển trạng thái nhất quán để lập trình và kiểm thử trên Android/iOS.
- Đánh giá chất lượng UX bằng tiêu chí chấp nhận và kiểm thử trên thiết bị thật.

## 2. Hiểu đúng loading, empty, error và success

Bốn nhãn này mô tả **kết quả mà người dùng cần hiểu**, không nhất thiết là bốn màn hình tách biệt. Một danh sách có dữ liệu vẫn có thể đang làm mới; một thao tác gửi có thể hoàn tất trên thiết bị nhưng còn nằm trong hàng đợi đồng bộ.

| Trạng thái | Khi nào xảy ra | Thông tin tối thiểu phải truyền đạt | Hành động phù hợp |
| --- | --- | --- | --- |
| **Loading — đang xử lý** | Đang lấy dữ liệu, kiểm tra hoặc thực hiện tác vụ chưa có kết quả cuối | Hệ thống đang làm gì; có thể tiếp tục thao tác nào; khi cần thì có tiến độ | Chờ, hủy (nếu an toàn), tiếp tục dùng phần nội dung sẵn có |
| **Empty — chưa có nội dung** | Đã tải thành công nhưng tập kết quả thật sự rỗng | Vì sao trống hoặc người dùng có thể làm gì tiếp | Tạo nội dung, bỏ bộ lọc, tìm lại, khám phá hướng dẫn |
| **Error — không thực hiện được** | Thao tác thất bại hoặc không thể xác định kết quả, cần người dùng/hệ thống xử lý | Điều gì chưa hoàn tất, ảnh hưởng đến dữ liệu nào, đường phục hồi | Thử lại, kiểm tra mạng/quyền, sửa dữ liệu, liên hệ hỗ trợ |
| **Success — hoàn tất/đã có kết quả** | Dữ liệu được tải hợp lệ hoặc thao tác đạt mốc hoàn tất đã định nghĩa | Kết quả là gì, dữ liệu đã được lưu ở đâu, bước tiếp theo | Xem chi tiết, trở về danh sách, thực hiện việc tiếp theo |

**Phân biệt hai loại thành công:**

1. **Thành công hiển thị dữ liệu:** danh sách đơn hàng tải xong và có dữ liệu hợp lệ; UI hiển thị nội dung thay placeholder.
2. **Thành công của thao tác:** người dùng nhấn “Gửi biên bản”, ứng dụng cần biết đã lưu cục bộ, đã đưa vào hàng đợi hay đã được máy chủ xác nhận. Ba mốc này **không đồng nghĩa** và phải được diễn đạt khác nhau.

Không nên dùng “Không có dữ liệu” cho một yêu cầu bị lỗi mạng: người dùng có thể hiểu nhầm tài khoản hoặc lịch sử của họ bị xóa. Cũng không nên dùng “Đã gửi thành công” khi bản ghi vẫn đang nằm trong hàng đợi offline.

## 3. Chọn mức hiển thị theo phạm vi tác vụ

Thiết kế trước tiên phải trả lời: **tác vụ đang ảnh hưởng đến toàn màn hình hay chỉ một thành phần?**

| Phạm vi | Loading | Empty | Error | Success |
| --- | --- | --- | --- | --- |
| **Toàn màn hình lần đầu** | Skeleton hoặc chỉ báo tải kèm cấu trúc nội dung | Minh họa/tiêu đề/hướng dẫn và CTA chính | Giải thích lỗi và nút “Thử lại” trong màn hình | Nội dung chính có thể tương tác |
| **Một vùng/danh sách con** | Placeholder, spinner hoặc tiến độ trong vùng | Empty message nằm trong vùng đó | Thông báo lỗi và retry tại vùng bị ảnh hưởng | Chỉ vùng đó cập nhật |
| **Tác vụ ngắn trên nút** | Vô hiệu hóa gửi lặp và hiện tiến độ trong nút nếu cần | Thường không áp dụng | Lỗi gắn với trường hay thao tác vừa bấm | Xác nhận rõ kết quả, đưa tới bước kế tiếp |
| **Làm mới nền khi đã có dữ liệu** | Giữ dữ liệu hiện tại, hiện dấu đang làm mới kín đáo | Chỉ chuyển sang empty nếu dữ liệu mới thực sự rỗng và không có nội dung hợp lệ khác | Giữ dữ liệu cũ; cảnh báo “Chưa cập nhật được” | Thay dữ liệu, giữ ngữ cảnh đọc nếu có thể |

Một spinner toàn màn hình mỗi lần người dùng kéo để làm mới khiến danh sách nhấp nháy và mất vị trí cuộn. Với dữ liệu đã tải, thường nên **giữ nội dung còn hữu ích** trong lúc yêu cầu cập nhật chạy song song; đánh dấu nếu dữ liệu đang cũ.

### Bản đồ chuyển trạng thái cơ bản

~~~mermaid
flowchart TD
    A[Mở màn hình] --> B{Có dữ liệu cục bộ hợp lệ?}
    B -->|Không| C[Loading lần đầu]
    B -->|Có| D[Success với dữ liệu hiện có]
    C --> E{Kết quả yêu cầu}
    E -->|Có bản ghi| F[Success: danh sách]
    E -->|Kết quả rỗng hợp lệ| G[Empty]
    E -->|Thất bại| H[Error]
    H -->|Thử lại| C
    G -->|Tạo mới hoặc đổi lọc| C
    D -->|Làm mới nền| I[Giữ nội dung và báo đang làm mới]
    I -->|Có dữ liệu mới| F
    I -->|Thất bại| J[Giữ dữ liệu cũ, báo lỗi cập nhật]
    J -->|Thử lại| I
~~~

Sơ đồ là ví dụ với một màn hình đọc danh sách; với thao tác ghi dữ liệu cần bổ sung các trạng thái **chưa gửi, đang gửi, chờ đồng bộ, đã được xác nhận, không thể gửi**. Tùy nghiệp vụ, thao tác được hủy hoặc yêu cầu đã hết hạn còn cần những trạng thái riêng.

## 4. Thiết kế trạng thái loading

### 4.1. Chọn đúng loại phản hồi

- **Skeleton:** các khối giữ cấu trúc danh sách/thẻ trong khi chưa biết nội dung. Phù hợp khi bố cục sau tải tương đối ổn định; skeleton phải tương ứng vùng dữ liệu thực, tránh mô phỏng những thành phần sẽ không xuất hiện.
- **Spinner / progress indicator không xác định:** phù hợp khi không thể tính phần trăm, tác vụ khó biểu diễn bằng bố cục hoặc vùng đang tải nhỏ. Có thể đi kèm nhãn “Đang tải đơn hàng…”.
- **Thanh tiến độ xác định:** chỉ dùng khi đo được phần đã hoàn thành tương đối đáng tin cậy, như tải một tệp có biết tổng dung lượng. Không tự tăng đến 99% nếu không có dữ liệu đo.
- **Phản hồi tức thì cho thao tác:** nút đổi trạng thái và chặn gửi lặp, ví dụ “Đang lưu…”; giữ nguyên ngữ cảnh biểu mẫu khi hoàn tất.

Nhiệm vụ nhanh có thể không cần hiển thị spinner gây nhấp nháy, nhưng **phản hồi cho thao tác bấm phải đủ nhanh** để người dùng biết hệ thống đã nhận lệnh. Nếu công việc lâu, cung cấp thông tin tiến độ và đường thoát thích hợp; tránh overlay phủ toàn màn hình cho tác vụ chỉ ảnh hưởng một vùng.

### 4.2. Những câu hỏi cần thiết kế cùng loading

1. **Người dùng có thể làm gì lúc này?** Nếu chỉ tải một thẻ, các thẻ khác nên vẫn dùng được. Nếu đang thanh toán hay lưu dữ liệu quan trọng, chỉ khóa các hành động có thể gây xung đột.
2. **Có thể hủy tác vụ không?** Hủy giao diện không đảm bảo yêu cầu trên máy chủ chưa được thực hiện; cần phân biệt hủy chờ, hủy đang gửi và xác nhận kết quả.
3. **Mất mạng hoặc quá thời gian thì sao?** Không để loading vô hạn. Khi yêu cầu bị lỗi, chuyển sang trạng thái có hướng phục hồi hoặc giữ dữ liệu cache kèm cảnh báo.
4. **Người dùng rời màn hình hay chuyển ứng dụng sang nền thì sao?** Yêu cầu chỉ phục vụ màn hình có thể được hủy theo vòng đời; công việc cần hoàn tất nên dùng cơ chế nền và lưu trạng thái bền vững phù hợp hệ điều hành.
5. **Ứng dụng có dữ liệu cũ không?** Giữ dữ liệu cũ cùng dấu “Đang cập nhật…” thường hữu ích hơn xóa sạch để hiện spinner.

Ví dụ trên màn hình danh sách đơn giao: lần đầu chưa có cache, hiển thị skeleton của các hàng đơn. Khi người dùng kéo để làm mới, giữ các đơn hiện có cùng chỉ báo làm mới gần đầu danh sách. Khi thực hiện thao tác “Xác nhận giao hàng”, chỉ phần xác nhận cần khóa để ngăn gửi trùng.

### 4.3. Trợ năng và cảm giác chuyển động

Mỗi chỉ báo tiến độ cần tên hoặc ngữ cảnh dễ hiểu với **TalkBack trên Android** và **VoiceOver trên iOS**. Nêu “Đang tải danh sách đơn” khi bắt đầu một tác vụ đáng kể, không liên tục thông báo lại từng khung hình của skeleton. Với thanh tiến độ xác định, cung cấp giá trị và tổng hoặc tỷ lệ đo được; hạn chế chuyển động nhấp nháy, hỗ trợ cài đặt giảm chuyển động nếu có.

Khi tải xong, đừng tự động chuyển focus về đầu màn hình nếu người dùng đang thao tác với nội dung khác. Dùng kích thước khối ổn định để tránh nội dung dịch chuyển và bấm nhầm.

## 5. Thiết kế trạng thái empty

Empty là **kết quả hợp lệ**, không phải lỗi. Một màn hình trống có thể đến từ nhiều nguyên nhân và cần thông điệp khác nhau.

| Loại empty | Thông điệp mẫu | Hành động tốt nhất |
| --- | --- | --- |
| **Chưa từng có dữ liệu** | “Bạn chưa có đơn giao nào.” | “Khám phá đơn mới” hoặc “Tạo đơn” nếu vai trò cho phép |
| **Không có kết quả tìm kiếm** | “Không tìm thấy đơn phù hợp với ‘A123’.” | “Xóa từ khóa” hoặc chỉnh tìm kiếm |
| **Bộ lọc loại hết dữ liệu** | “Không có đơn nào ở trạng thái ‘Đã giao’.” | “Xóa bộ lọc” |
| **Đã hoàn tất công việc** | “Bạn đã xử lý hết các đơn hôm nay.” | “Xem lịch sử” hoặc trở về tổng quan |
| **Danh mục/chức năng chưa được thiết lập** | “Chưa có địa chỉ nhận hàng.” | “Thêm địa chỉ” |

**Cấu trúc đề xuất:** tiêu đề ngắn mô tả tình huống → một câu hướng dẫn hoặc giải thích → một CTA chính, có thể có CTA phụ. Hình minh họa chỉ nên bổ trợ và không lấn át thông tin. Tránh lời đổ lỗi như “Bạn chưa làm gì cả!” và tránh dùng chung một câu “Không có dữ liệu” cho mọi trường hợp.

Đặc biệt lưu ý ba tình huống thường bị nhầm với empty:

- **Mất mạng và chưa có cache:** chưa biết thực sự có dữ liệu hay không → thông báo lỗi kết nối hoặc tình huống offline, không khẳng định danh sách rỗng.
- **Chưa được cấp quyền:** không thể đọc vị trí, camera hoặc thư viện → giải thích quyền và đưa tới hành động phù hợp; không coi tài nguyên “trống”.
- **Chưa đăng nhập hoặc phiên đã hết hạn:** cần luồng xác thực/đăng nhập lại, không hiện empty như thể tài khoản không có dữ liệu.

Với dữ liệu được lọc, ưu tiên giữ nguyên thanh tìm kiếm và bộ lọc để người dùng hiểu vì sao nội dung trống. Nếu CTA tạo mới tồn tại, bảo đảm người dùng **thực sự có quyền tạo** mục đó; không mời thao tác rồi trả về lỗi quyền truy cập.

## 6. Thiết kế trạng thái error và cơ chế phục hồi

### 6.1. Phân loại theo khả năng xử lý

Lỗi có thể xảy ra ở mạng, máy chủ, thiết bị, quyền truy cập, nhập liệu hoặc quy trình đồng bộ. Nội dung thông báo cần chỉ ra điều quan trọng với người dùng: **việc gì chưa xong, còn dữ liệu nào, làm gì tiếp**.

| Lỗi | Ví dụ cách diễn đạt | Hành động hợp lý |
| --- | --- | --- |
| **Không có kết nối** | “Chưa thể tải đơn hàng vì thiết bị đang ngoại tuyến.” | “Thử lại”; “Xem dữ liệu đã lưu” nếu có |
| **Dịch vụ tạm thời không đáp ứng** | “Chưa tải được danh sách đơn. Vui lòng thử lại.” | “Thử lại” và giữ nội dung có sẵn |
| **Thiếu quyền truy cập thiết bị** | “Cần quyền sử dụng camera để quét mã.” | “Cho phép sử dụng camera”; hướng dẫn mở cài đặt khi cần |
| **Dữ liệu biểu mẫu không hợp lệ** | “Mã đơn phải có ít nhất 6 ký tự.” | Đưa focus đến trường sai và cho sửa tại chỗ |
| **Phiên làm việc hết hạn** | “Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục.” | “Đăng nhập lại”; nếu an toàn, bảo toàn dữ liệu chưa gửi |
| **Xung đột cập nhật** | “Đơn hàng đã được thay đổi trên thiết bị khác.” | “Xem thay đổi” hoặc tải lại trước khi xác nhận |
| **Gửi không chắc đã thành công** | “Chưa xác nhận được kết quả gửi. Đang kiểm tra trạng thái đơn.” | Tra cứu trạng thái bằng mã yêu cầu trước khi thử lại |

Thông điệp kỹ thuật như tên exception, HTTP status, stack trace không nên hiển thị cho người dùng phổ thông. Có thể lưu mã tham chiếu lỗi để hỗ trợ tra cứu, nhưng tránh lộ token, dữ liệu cá nhân hoặc chi tiết nội bộ.

### 6.2. Lỗi toàn màn hình, lỗi cục bộ và lỗi còn dữ liệu cũ

- Nếu **không có nội dung nào dùng được**, error toàn màn hình với một hành động khôi phục rõ ràng là hợp lý.
- Nếu **một thẻ hoặc một trường sai**, báo lỗi ngay tại thành phần, giữ những phần khác có thể hoạt động.
- Nếu **làm mới dữ liệu thất bại nhưng có cache**, tiếp tục hiển thị dữ liệu cũ, gắn nhãn “Cập nhật lần cuối…” nếu biết thời gian và cung cấp thao tác làm mới. Không âm thầm biến dữ liệu cũ thành mới.
- Nếu **hành động gửi thất bại**, giữ nội dung biểu mẫu, ảnh hoặc tệp đính kèm còn an toàn để thử lại; không buộc người dùng nhập từ đầu chỉ vì lỗi mạng.

Trong UI, màu đỏ chỉ là một tín hiệu phụ; luôn có văn bản hoặc biểu tượng kèm mô tả. Một snackbar biến mất nhanh có thể không đủ cho lỗi ngăn hoàn tất công việc. Cần hiển thị lỗi ở nơi người dùng có thể tìm lại và tiếp tục thao tác.

### 6.3. Thiết kế “Thử lại” an toàn

Với thao tác **đọc dữ liệu**, thử lại thường không gây thay đổi nghiệp vụ. Với thao tác **ghi**, gửi lại có thể tạo bản ghi trùng nếu yêu cầu trước đó đã đến máy chủ nhưng phản hồi bị mất. Thiết kế UX chỉ thực sự an toàn khi có phối hợp với backend: mã yêu cầu ổn định/idempotency key, trạng thái lưu cục bộ, truy vấn lại kết quả và cơ chế chống gửi trùng.

- Đang gửi: khóa nút gửi lặp, hiển thị trạng thái xử lý.
- Mất kết nối: giữ dữ liệu đã nhập; nếu nghiệp vụ cho phép, báo “Đã lưu trên thiết bị, chờ đồng bộ”.
- Có nghi ngờ máy chủ đã xử lý: kiểm tra trạng thái trước khi gửi lại.
- Không thể gửi: giải thích dữ liệu có còn được lưu hay không và cung cấp thao tác phục hồi cụ thể.

Lỗi quyền camera hoặc vị trí không nên tự động bật hộp thoại hệ điều hành lặp đi lặp lại. Trình bày nhu cầu sử dụng quyền, tôn trọng lựa chọn từ chối và cung cấp luồng thay thế khi có thể.

## 7. Thiết kế trạng thái success: kết quả phải rõ và đáng tin

### 7.1. Thành công khi tải nội dung

Trên màn hình danh sách, success thường chỉ là **hiển thị nội dung thật**, không cần một biểu ngữ “Tải thành công” sau mỗi lần mở màn hình. Hãy giữ cấu trúc dễ quét, bộ lọc, vị trí cuộn và thông tin thời điểm cập nhật khi chúng có giá trị.

Nếu màn hình có dữ liệu cũ hiển thị được nhưng làm mới lỗi, trải nghiệm vẫn là **có nội dung kèm cảnh báo**, không phải success không điều kiện. Người dùng cần biết nguồn và độ mới của dữ liệu khi điều đó ảnh hưởng quyết định.

### 7.2. Thành công khi hoàn tất hành động

Thông điệp xác nhận cần mô tả đúng **mốc hoàn tất**:

| Mốc hệ thống | Cách diễn đạt phù hợp | Không nên khẳng định |
| --- | --- | --- |
| Ghi vào bộ nhớ cục bộ thành công | “Đã lưu trên thiết bị.” | “Đã đồng bộ lên máy chủ.” |
| Đã xếp vào hàng đợi gửi | “Đã lưu, sẽ gửi khi có kết nối.” | “Người nhận đã nhận được.” |
| Máy chủ xác nhận tạo yêu cầu | “Đã gửi yêu cầu #DH-1024.” | “Yêu cầu đã được phê duyệt.” |
| Máy chủ xác nhận xử lý xong | “Đơn #DH-1024 đã được xác nhận giao thành công.” | “Thanh toán hoàn tất”, nếu chưa có xác nhận thanh toán |

Xác nhận có thể là trạng thái ngay trong thẻ, một dòng phản hồi cạnh nút, snackbar, hoặc màn hình kết quả riêng nếu quy trình quan trọng. Màn hình kết quả nên cho người dùng biết: **cái gì hoàn tất, mã tham chiếu (nếu có), bước kế tiếp và đường về**. Tránh confetti, âm thanh hay rung quá mức với tác vụ thường xuyên.

### 7.3. Cập nhật lạc quan (optimistic UI)

Một ứng dụng có thể cập nhật nút “Thích” hoặc đánh dấu hoàn tất ngay trước khi máy chủ phản hồi để giảm cảm giác chờ. Cách này chỉ phù hợp khi:

1. Hành động có thể đảo ngược hoặc hệ thống có cách khôi phục rõ ràng.
2. Kết quả có thể sai tạm thời không gây hậu quả nghiêm trọng.
3. Có cơ chế rollback hoặc trạng thái “Đang đồng bộ” và cách xử lý xung đột.

Đối với thanh toán, chuyển tiền, xác nhận giao hàng có hậu quả pháp lý hoặc thao tác không thể đảo ngược, **không hiển thị thành công cuối cùng** khi chưa có xác nhận đủ tin cậy từ hệ thống chịu trách nhiệm.

## 8. Kết hợp trạng thái với vòng đời ứng dụng, offline và tác vụ nền

Trên điện thoại, người dùng có thể bấm Home, nhận cuộc gọi, tắt màn hình, thay đổi mạng hoặc mở lại ứng dụng sau nhiều giờ. Vì vậy một mô hình gồm bốn nhãn tĩnh chưa đủ: cần quản lý **dữ liệu hiện có** và **trạng thái tác vụ đang diễn ra**.

### 8.1. Tách trạng thái nội dung và trạng thái đồng bộ

Ví dụ, hai trục thường độc lập:

- **Nội dung:** chưa có kết quả / danh sách có dữ liệu / kết quả rỗng.
- **Yêu cầu cập nhật:** đang chạy / thành công / lỗi / chờ kết nối.

Nếu danh sách đã có dữ liệu và người dùng kéo refresh, UI có thể đồng thời là “nội dung hiện có” và “đang làm mới”. Nếu yêu cầu mới lỗi, UI trở thành “nội dung cũ” và “lỗi cập nhật”, không cần xóa danh sách để hiện error toàn màn hình.

Ở tầng triển khai, dùng một nguồn trạng thái nhất quán thay vì nhiều cờ độc lập có thể tạo tổ hợp vô lý như **isLoading = true** và **isSuccess = true** nhưng không có quy tắc hiển thị rõ. Trạng thái phải được suy ra từ dữ liệu, kết quả yêu cầu và thời điểm dữ liệu được xác nhận.

### 8.2. Nguyên tắc Android và iOS

- **Android:** ràng buộc thu thập dữ liệu với vòng đời UI; nếu dùng kiến trúc ViewModel/StateFlow, tránh tạo yêu cầu mới vô hạn khi màn hình được dựng lại. Công việc nền có thể cần cơ chế lập lịch như WorkManager và chịu giới hạn hệ điều hành.
- **iOS:** khi scene/app chuyển inactive hoặc background, một yêu cầu mạng phục vụ UI có thể bị gián đoạn. BGTaskScheduler và các cơ chế nền được phép không đảm bảo thực thi ngay đúng giờ; phải thiết kế phục hồi và kiểm tra trạng thái khi quay lại.
- **Ứng dụng đa nền tảng:** Flutter, React Native hay Kotlin Multiplatform vẫn phải tuân thủ quyền, vòng đời và cơ chế nền của từng hệ điều hành. Plugin hoặc module native cần chuyển trạng thái hệ điều hành về mô hình UI chung một cách rõ ràng.

**Quy tắc thực hành:** khi khởi chạy lại, đọc trạng thái lưu bền vững và đối chiếu máy chủ để tái dựng UI; không giữ loading hoặc success chỉ vì đó là giá trị của biến trước khi ứng dụng bị đóng.

### 8.3. Thí dụ hàng đợi đồng bộ offline

Người giao hàng chụp ảnh biên bản khi mất mạng. Ứng dụng lưu ảnh và bản ghi trên thiết bị rồi đưa vào hàng đợi. Giao diện có thể hiển thị:

1. **“Đang lưu trên thiết bị…”** khi tạo bản ghi/tệp.
2. **“Đã lưu, chờ kết nối để đồng bộ.”** sau khi ghi bền vững thành công.
3. **“Đang gửi biên bản…”** khi hệ thống bắt đầu truyền.
4. **“Đã đồng bộ lúc 14:32.”** chỉ khi máy chủ xác nhận; thời điểm hiển thị phải lấy từ sự kiện thật.
5. **“Chưa gửi được. Dữ liệu vẫn được lưu trên thiết bị.”** nếu việc đồng bộ thất bại và bản ghi cục bộ còn nguyên.

Nếu lưu cục bộ **thất bại** vì hết dung lượng, phải thông báo lỗi ngay; không hiển thị “đã lưu” hay “sẽ gửi sau”. Nếu người dùng đăng xuất trước khi đồng bộ, cần quy định dữ liệu chưa gửi được xử lý ra sao và hiển thị cảnh báo thích hợp.

## 9. Mô hình trạng thái giúp lập trình và kiểm thử nhất quán

Ví dụ Kotlin dưới đây minh họa hợp đồng UI cho màn hình **Danh sách đơn giao**. Đây là mã mô hình, không phụ thuộc một thư viện giao diện cụ thể. Khi triển khai có thể dùng Jetpack Compose, Android Views, SwiftUI hoặc biến thể tương ứng trong framework đa nền tảng.

~~~kotlin
enum class EmptyReason { NO_ORDERS, NO_RESULTS }
enum class FailureReason { OFFLINE, UNAVAILABLE, ACCESS_DENIED, UNKNOWN }

data class Delivery(
    val id: String,
    val title: String
)

sealed interface DeliveriesUiState {
    data object Loading : DeliveriesUiState

    data class Empty(
        val reason: EmptyReason,
        val isRefreshing: Boolean = false
    ) : DeliveriesUiState

    data class Content(
        val deliveries: List<Delivery>,
        val isRefreshing: Boolean = false,
        val lastUpdatedAt: String? = null,
        val refreshError: FailureReason? = null
    ) : DeliveriesUiState

    data class Error(val reason: FailureReason) : DeliveriesUiState
}

fun stateFromLoadedData(
    deliveries: List<Delivery>,
    hasActiveFilters: Boolean
): DeliveriesUiState =
    if (deliveries.isNotEmpty()) {
        DeliveriesUiState.Content(deliveries)
    } else {
        DeliveriesUiState.Empty(
            reason = if (hasActiveFilters)
                EmptyReason.NO_RESULTS else EmptyReason.NO_ORDERS
        )
    }
~~~

Ở lần tải đầu **chưa có dữ liệu cục bộ**, chuyển từ **Loading** tới kết quả hàm **stateFromLoadedData** hoặc **Error**. Khi đã có **Content**, một yêu cầu refresh đặt **isRefreshing = true** mà vẫn giữ danh sách; nếu refresh thất bại, cập nhật **refreshError** và tắt isRefreshing. Nếu có dữ liệu mới, thay danh sách và tính lại empty/content.

Trong ứng dụng thực, cần thêm quy tắc xử lý yêu cầu bất đồng bộ: hủy request khi rời màn hình nếu thích hợp, hoặc gắn mã thứ tự yêu cầu để phản hồi cũ không ghi đè kết quả mới; phát trạng thái trên luồng UI đúng cách; lưu bền vững trạng thái tác vụ ghi. **Không** đưa thông tin cá nhân hay toàn bộ lỗi thô vào đối tượng hiển thị.

Cấu trúc trên tách **kết quả dữ liệu** khỏi **trạng thái gửi một biên bản**. Nếu gộp hai luồng vào một enum bốn trạng thái, rất dễ khiến cả màn hình chuyển sang loading mỗi khi người dùng gửi một ảnh hoặc bấm một nút phụ.

## 10. Thiết kế nội dung và hình thức nhất quán

### 10.1. Mẫu nội dung tiếng Việt

| Tình huống | Tiêu đề/trạng thái | Mô tả hoặc ngữ cảnh | CTA |
| --- | --- | --- | --- |
| Lấy dữ liệu lần đầu | “Đang tải đơn hàng…” | Có thể bỏ mô tả nếu thao tác ngắn | Không cần CTA |
| Danh sách hoàn toàn trống | “Chưa có đơn hàng” | “Đơn được phân công sẽ xuất hiện ở đây.” | “Làm mới” nếu hữu ích |
| Tìm kiếm không có kết quả | “Không tìm thấy đơn phù hợp” | “Thử từ khóa khác hoặc xóa bộ lọc.” | “Xóa bộ lọc” |
| Lỗi mạng không có cache | “Không thể kết nối” | “Kiểm tra mạng rồi thử tải danh sách.” | “Thử lại” |
| Làm mới thất bại có cache | “Chưa cập nhật được đơn mới” | “Bạn vẫn đang xem dữ liệu đã lưu.” | “Thử cập nhật lại” |
| Biên bản còn trong hàng đợi | “Đã lưu trên thiết bị” | “Biên bản sẽ được đồng bộ khi có kết nối.” | “Xem hàng đợi” |
| Máy chủ xác nhận nhận biên bản | “Đã gửi biên bản” | “Mã xác nhận: BB-204.” | “Xem chi tiết” |

Các mã **BB-204**, tên màn hình và lời nhắn chỉ là ví dụ. Trong sản phẩm thật, mã tham chiếu phải đến từ dữ liệu thực; không dựng mã hoặc thời điểm xác nhận trong UI.

### 10.2. Nguyên tắc trình bày

- **Ngắn và cụ thể:** “Không thể tải đơn hàng” hữu ích hơn “Đã có lỗi xảy ra”.
- **Không đổ lỗi cho người dùng:** ưu tiên câu mô tả sự việc và cách khắc phục; tránh “Bạn thao tác sai!”.
- **Một hành động chính mỗi tình huống:** nút retry, sửa lỗi hay xóa bộ lọc phải dễ thấy; tránh nhiều CTA cạnh tranh.
- **Độ tương phản và kích thước:** đảm bảo văn bản, biểu tượng và điều khiển đọc được ở chế độ tối, cỡ chữ lớn, màn hình nhỏ và khi sử dụng bằng một tay.
- **Không chỉ dùng màu:** lỗi cần biểu tượng/chữ; thành công cũng cần văn bản hoặc trạng thái đủ rõ.
- **Giữ focus và vị trí cuộn:** thay trạng thái trong vùng thích hợp, không làm người dùng mất ngữ cảnh khi retry.
- **Giữ giọng điệu nhất quán:** dùng cùng cách gọi “đơn hàng”, “biên bản”, “đồng bộ” giữa Android và iOS nhưng tôn trọng thành phần điều hướng/thông báo theo thiết kế nền tảng.

## 11. Trợ năng là yêu cầu của cả bốn trạng thái

| Trạng thái | Trợ năng cần kiểm tra |
| --- | --- |
| **Loading** | Trình đọc màn hình nhận được mô tả “Đang tải…” ở thời điểm có ích; không thông báo mỗi nhịp animation; thanh tiến độ có nhãn/giá trị thích hợp |
| **Empty** | Tiêu đề, mô tả và CTA đi theo thứ tự focus hợp lý; hình trang trí không được đọc lặp |
| **Error** | Thông báo lỗi được gắn đúng trường/vùng; không phụ thuộc màu; focus có thể tiếp cận retry hoặc trường nhập sai |
| **Success** | Người dùng nhận xác nhận sau thao tác, bao gồm người dùng VoiceOver/TalkBack; không thay nội dung khiến focus nhảy không dự kiến |

Kiểm tra cả **phóng to chữ, Dynamic Type/Font size, ngôn ngữ dài hơn tiếng Việt, xoay màn hình, chế độ tối, bàn phím ngoài** khi sản phẩm hỗ trợ. Với thông báo tự biến mất, tránh dùng làm kênh duy nhất cho thông tin quan trọng. Nếu có rung/âm thanh báo trạng thái, chúng chỉ nên bổ sung cho phản hồi bằng chữ và không tạo cản trở.

Trên Android có thể dùng các mô tả ngữ nghĩa và sự kiện accessibility phù hợp; trên iOS có thể dùng accessibility labels, traits, announcements tương ứng. Với framework đa nền tảng, phải kiểm tra **kết quả trên trình đọc màn hình thật**, không mặc định plugin đã ánh xạ đúng mọi thuộc tính.

## 12. Tình huống thực hành: màn hình đơn giao hàng

Giả sử nhóm thiết kế một ứng dụng di động cho nhân viên giao nhận trên Android và iOS. Màn hình chính hiển thị những đơn được phân công, có ô tìm kiếm và bộ lọc “Hôm nay”. Người dùng có thể xem danh sách đã lưu khi mất mạng. Khi giao xong, họ nhập ghi chú, chụp ảnh và gửi biên bản; nếu offline, ứng dụng cho phép lưu vào hàng đợi gửi sau. Các yêu cầu trên là **giả định của bài tập**, không phải cam kết tính năng của một hệ thống cụ thể.

**Yêu cầu thiết kế:**

1. Lần đầu mở màn hình khi chưa có cache, yêu cầu tải đang chạy; sau đó máy chủ trả về **3 đơn**.
2. Người dùng nhập mã không trùng bất kỳ đơn nào; có thể xóa từ khóa để quay về **3 đơn**.
3. Người dùng tắt mạng và kéo refresh khi danh sách cũ vẫn còn.
4. Người dùng mở đơn đầu tiên, thêm ảnh và bấm “Gửi biên bản” trong lúc offline. Việc lưu cục bộ thành công, chưa có xác nhận từ máy chủ.
5. Người dùng bật mạng; đồng bộ chạy khi điều kiện hệ điều hành cho phép, máy chủ xác nhận nhận biên bản.
6. Trong một trường hợp độc lập, thiết bị hết dung lượng khiến việc lưu ảnh cục bộ thất bại.

**Nhiệm vụ:** với mỗi bước, chọn vùng hiển thị trạng thái, viết nhãn/CTA, xác định có giữ nội dung cũ hay không, mô tả focus/trợ năng và nêu điều kiện kỹ thuật cần đảm bảo. Vẽ luồng chuyển trạng thái cho cả danh sách lẫn tác vụ gửi biên bản. Đề xuất ít nhất một phép thử trên Android và một phép thử trên iOS khi ứng dụng chuyển nền.

### Gợi ý tự đối chiếu

| Bước | Thiết kế mong đợi |
| --- | --- |
| 1 | Skeleton hoặc chỉ báo loading → danh sách 3 đơn. Không hiện empty khi dữ liệu chưa trả về. |
| 2 | Empty loại **không có kết quả tìm kiếm**, giữ ô tìm kiếm, CTA “Xóa từ khóa”; quay về danh sách khi xóa. |
| 3 | Giữ 3 đơn đã lưu, đánh dấu dữ liệu chưa được cập nhật, cung cấp retry; không tuyên bố đơn đã biến mất. |
| 4 | Trạng thái riêng của tác vụ: “Đang lưu” → “Đã lưu trên thiết bị, chờ đồng bộ”; tránh nút gửi lặp. |
| 5 | “Đang đồng bộ” khi thực sự bắt đầu; chỉ hiện “Đã gửi” sau xác nhận của server, kể cả khi app bị đưa xuống nền trước đó. |
| 6 | Error cục bộ về lưu ảnh với thông tin “Chưa lưu được ảnh”; không đánh dấu biên bản đã lưu; cho dọn bộ nhớ/chọn ảnh khác và thử lại. |

Phần kiểm thử có thể ghi cụ thể: mở app → tắt mạng → chuyển nền → mở lại → xác nhận 3 đơn vẫn hiển thị từ cache; hoặc đang đồng bộ → khóa màn hình → mở lại → kiểm tra tiến độ/biên nhận được khôi phục chính xác. Không dự đoán OS chắc chắn sẽ hoàn tất đồng bộ ngay khi app ở nền.

## 13. Checklist chấp nhận trước khi phát hành

| Tiêu chí | Cách kiểm thử/điều kiện đạt |
| --- | --- |
| **Trạng thái đầy đủ** | Mỗi màn hình và thao tác quan trọng có mô tả loading, empty, error, success hoặc trường hợp không áp dụng rõ ràng |
| **Phân biệt rỗng và lỗi** | Mất mạng, lỗi server, từ chối quyền, không có kết quả lọc cho ra thông điệp khác nhau |
| **Không mất dữ liệu không cần thiết** | Refresh thất bại không xóa cache; lỗi gửi không tự xóa biểu mẫu hoặc ảnh còn lưu |
| **Phản hồi thao tác** | Nút gửi phản hồi rõ; chặn gửi lặp; thao tác lâu có tiến độ hoặc trạng thái chờ |
| **Kết quả xác thực** | “Đã gửi” chỉ khi có xác nhận phù hợp; dữ liệu pending được gọi đúng là chờ gửi |
| **Phục hồi được** | Retry, bỏ bộ lọc, sửa nhập liệu, cấp quyền hoặc mở dữ liệu offline hoạt động theo từng tình huống |
| **Vòng đời** | Rời màn hình, khóa máy, quay lại app, hủy yêu cầu, phản hồi đến sai thứ tự không làm UI sai trạng thái |
| **Đúng nền tảng** | Xác minh quyền, chỉ báo, điều hướng và hành vi nền trên Android/iOS mục tiêu bằng thiết bị thật |
| **Trợ năng** | TalkBack/VoiceOver đọc được nội dung và CTA; font lớn, tương phản, thứ tự focus phù hợp |
| **Kiểm thử độ bền** | Thử 3G/mạng chập chờn, offline, timeout, HTTP lỗi, dữ liệu rỗng, dữ liệu nhiều, quyền bị thu hồi, bộ nhớ đầy |
| **Quan sát vận hành** | Đo được tỷ lệ tải lỗi, retry, đồng bộ thất bại/đọng hàng đợi mà không ghi log dữ liệu nhạy cảm |

Khi làm nguyên mẫu, không chỉ chụp ảnh bốn trạng thái tĩnh. Hãy thử **các đường chuyển tiếp**, đặc biệt loading → error → retry → success; success → refreshing → error giữ cache; empty do lọc → xóa lọc → content; lưu offline → chờ đồng bộ → server xác nhận. Đây là nơi nhiều lỗi UX và lỗi xử lý vòng đời xuất hiện.

## 14. Câu hỏi tự kiểm tra

1. Vì sao thông báo “Không có dữ liệu” sau một timeout thường là sai?
2. Khi danh sách đã có 3 đơn và làm mới thất bại, nên sử dụng trạng thái nào? Vì sao?
3. Người dùng nhấn “Gửi” lúc mất mạng, ứng dụng lưu thành công trên thiết bị. Có thể báo “Đã gửi thành công” không?
4. Vì sao không được chỉ dùng màu đỏ và snackbar thoáng qua cho lỗi nhập liệu?
5. Nếu Flutter hoặc React Native hiển thị cùng một spinner trên Android/iOS, đã đủ để đảm bảo UX loading nhất quán chưa?

**Đáp án định hướng:** (1) timeout không xác minh được tập dữ liệu thật sự rỗng; (2) giữ danh sách cùng cảnh báo làm mới lỗi, cho retry; (3) chưa, chỉ báo “đã lưu/chờ đồng bộ” đến khi máy chủ xác nhận; (4) người dùng cần nội dung lỗi còn tìm lại được, focus hợp lý và hỗ trợ trình đọc màn hình; (5) chưa, còn phải kiểm tra vòng đời, quyền, tiến độ thật, điều kiện chạy nền, focus và accessibility trên hai nền tảng.

Một thiết kế trạng thái tốt giúp người dùng biết **hệ thống đang làm gì, điều gì đã xảy ra, dữ liệu của họ còn an toàn hay không và bước tiếp theo là gì**. Các câu trả lời ấy phải nhất quán từ bản thiết kế UX đến code, dữ liệu lưu cục bộ, hành vi hệ điều hành và kiểm thử phát hành.
