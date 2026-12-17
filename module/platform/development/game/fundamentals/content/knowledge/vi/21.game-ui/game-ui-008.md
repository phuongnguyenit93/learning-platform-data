# Tổ chức văn bản, phông chữ và bản địa hóa

> **Trọng tâm bài học:** Tổ chức ID thông điệp, tham số, locale và tài nguyên phông thành một đường đi có thể kiểm chứng từ state trò chơi đến câu tiếng Việt hiển thị. **Nguyên tắc cốt lõi:** Giữ ý nghĩa và dữ liệu có kiểu độc lập với câu dịch; chỉ commit bundle mới khi đúng phiên bản đã sẵn sàng, rồi đo và kiểm tra chữ thật trên bản build thay vì suy độ dễ đọc từ số ký tự hay assertion.

## Mục tiêu học tập

- Phân biệt ID thông điệp, nội dung bản dịch, tham số và văn bản cuối cùng.
- Tổ chức danh mục có ngữ cảnh, kiểm tra thiếu khóa và sai placeholder trước khi đưa vào runtime.
- Chọn locale theo chính sách công bố, tách ngôn ngữ câu khỏi quy tắc định dạng số và giải thích khi nào fallback được chấp nhận.
- Phân biệt byte, đơn vị UTF-16, code point, cụm tự vị và glyph; không dùng số ký tự để đo chiều rộng trên màn hình.
- Thiết kế phông chính, phông dự phòng, tài nguyên được đóng gói và quy trình kiểm tra dấu tiếng Việt.
- Đổi ngôn ngữ như một giao dịch giao diện có phiên bản, không để callback cũ ghi đè ngôn ngữ người chơi vừa chọn.

## 1. Bối cảnh, kiến thức chuẩn bị và ranh giới

Một nút “Chơi” hiện đúng trong trình soạn thảo chưa đủ chứng minh hệ thống văn bản đã hoạt động. Khi người chơi đổi sang tiếng Việt, tăng cỡ chữ, dùng một tên có dấu tổ hợp, hoặc mở lại HUD sau khi gói ngôn ngữ vừa tải xong, cùng một giao diện có thể xuất hiện bốn loại lỗi khác nhau: sai câu, sai số, thiếu hình chữ và sai bố cục.

Bài học xây dựng một đường đi rõ ràng từ **ý nghĩa trong trạng thái trò chơi** đến **văn bản được dịch, định dạng và vẽ bằng phông phù hợp**. Ví dụ xuyên suốt là trò chơi nhà kính: robot kiểm tra hạt giống, điểm chỉ thay đổi sau khi hành động được xác nhận, HUD thông báo kết quả bằng tiếng Việt hoặc tiếng Anh. Không có yêu cầu kết nối dịch vụ dịch thuật hay tải thêm tài nguyên để chạy mô hình số học trong bài.

Cần biết biến, mảng, object, hàm, kiểm tra điều kiện và cách đọc assertion JavaScript. Các thuật ngữ state, event, view được dùng theo nghĩa: state là sự thật hiện tại, event là sự việc đã xảy ra, view là biểu diễn được suy ra để hiển thị. Không cần dùng một engine cụ thể để chạy ví dụ.

**Phạm vi mô hình:** hai locale được hỗ trợ là vi-VN và en-US, thông điệp một dòng, số lượng nguyên không âm, tên hiển thị ngắn và kết quả thuần văn bản. Chương trình không vẽ chữ, không tải phông thật, không đo pixel, không thực hiện dịch máy và không chứng nhận khả năng tiếp cận. Phần kiểm tra trên bản build xuất ra là công việc riêng, được mô tả cụ thể ở các mục sau.

## 2. Tách ý nghĩa khỏi câu chữ

### 2.1. Trạng thái không lưu câu đã dịch

Khi robot hoàn thành một lượt kiểm tra, state có thể chứa số điểm 1 và event có thể mang mã xác nhận garden-1:helper:1. Chúng không nên chứa duy nhất chuỗi “Đã ghi 1 điểm”. Nếu lưu chuỗi này làm dữ liệu gốc, đổi ngôn ngữ giữa phiên sẽ không đủ thông tin để dựng lại câu, cộng điểm lại có thể xảy ra khi UI đọc một thông báo, và lưu game sẽ bị gắn với ngôn ngữ tại thời điểm lưu.

Một thông điệp dành cho view nên có:

| Thành phần | Ví dụ nhà kính | Ai quyết định |
|---|---|---|
| ID ổn định | score.confirm | Hợp đồng giao diện |
| Tham số có kiểu | count = 1, kiểu số nguyên | State đã được xác nhận |
| Locale UI | vi-VN | Cài đặt đã áp dụng |
| Ngữ cảnh dịch | Thông báo kết quả, không phải nút cộng điểm | Người viết nội dung |
| Câu cuối | Đã ghi 1 điểm — hạt giống đã được kiểm tra | Bộ dựng thông điệp |
| Kiểu chữ và vùng vẽ | Theme HUD, vùng có thể xuống dòng | Tầng trình bày |

Sửa câu để tự nhiên hơn không làm đổi ID. Đổi nghĩa từ “tổng điểm” sang “điểm vừa nhận” lại là thay hợp đồng: phải rà soát ID và tham số, không chỉ thay tiếng Việt.

### 2.2. Không ghép ngữ pháp từ những mảnh tự do

Công thức “động từ đã dịch + số + danh từ đã dịch” dễ hỏng khi ngôn ngữ đích đổi vị trí, dạng danh từ hoặc trật tự tên. Hãy dịch một thông điệp hoàn chỉnh và đặt tham số có tên vào vị trí mà từng bản dịch cần.

Trong mô hình, người dịch sắp xếp các đoạn literal và token tham số; mã xử lý không biết câu bắt đầu bằng động từ hay con số. Hai nhánh “1 seed available” và “2 seeds available” thuộc danh mục tiếng Anh. Tiếng Việt dùng “Có 1 hạt giống” và “Có 2 hạt giống” mà không phải vay quy tắc thêm s của tiếng Anh.

Tên người chơi, mã phòng, số tài nguyên, nhãn phím và chuỗi lỗi hệ thống không có cùng vai trò:

- Tên người chơi là dữ liệu hiển thị, không phải khóa dịch.
- Mã phòng thường cần sao chép đúng, không đổi dấu phân cách theo locale.
- Số tài nguyên là số cho đến bước định dạng cuối.
- Nhãn phím lấy từ cấu hình điều khiển đang có hiệu lực, không ghi cứng “E” trong mọi câu.
- Lỗi kỹ thuật cần một ID/nguyên nhân ổn định; câu giải thích cho người chơi được dịch riêng.

Một tên trùng menu.play vẫn phải là tên đó. Không đưa mọi chuỗi vào hàm tra bản dịch rồi hy vọng hệ thống phân biệt giúp.

## 3. Tổ chức danh mục để người khác có thể dịch đúng

### 3.1. Một dòng nội dung cần nhiều hơn hai cột nguồn và đích

Bảng dịch của dự án nên đi cùng thông tin phục vụ quyết định:

| Trường biên soạn | Ý nghĩa |
|---|---|
| ID | Định danh ổn định, không lấy từ thứ tự dòng hoặc đường dẫn node đang thay đổi |
| Nội dung/nhánh theo locale | Câu hoàn chỉnh, các dạng số nhiều cần thiết |
| Ngữ cảnh | Nút, tiêu đề, lời thoại, HUD, mô tả, thông báo |
| Placeholder | Tên, kiểu, đơn vị, miền giá trị, dữ kiện ví dụ |
| Vị trí sử dụng | Màn hình và trạng thái có thể tái hiện |
| Gợi ý bố cục | Một hay nhiều dòng, có được rút gọn không, nút có cần tăng chiều cao không |
| Ghi chú thuật ngữ | Ví dụ “hạt giống” là vật phẩm, không phải seed của bộ số ngẫu nhiên |
| Phiên bản và duyệt nội dung | Ai chịu trách nhiệm bản dịch hiện hành |

“Giới hạn 20 ký tự” không thay thế kích thước vùng vẽ. Nếu cần giới hạn vì một lý do sản phẩm thực sự, ghi rõ giới hạn tính theo gì và cách hiển thị phần còn lại. Một chuỗi 20 chữ i có thể hẹp hơn nhiều so với 20 chữ W trong cùng một phông.

Nội dung thiết yếu như “Hủy”, lỗi tải, cảnh báo ghi đè, hướng dẫn tiếp tục phải được phủ đủ trước phát hành. Một câu trang trí không ảnh hưởng quyết định có thể theo chính sách fallback được duyệt. Không biến fallback thành cách che giấu hàng trăm bản dịch chưa hoàn thành.

### 3.2. Các bước đưa nội dung vào bản build

1. Chủ nội dung tạo ID, ý nghĩa và ví dụ tham số.
2. Người dịch nhận đủ câu, ngữ cảnh và ảnh hoặc trạng thái tái hiện.
3. Trình kiểm tra danh mục xác nhận ID, schema, nhánh và placeholder.
4. Nhóm giao diện thử với văn bản dài hơn, dữ liệu dài và text scale.
5. Người biết ngôn ngữ kiểm tra câu thật trong trò chơi, gồm cả trường hợp thất bại.
6. Gói đã duyệt được gắn phiên bản và đóng cùng tài nguyên phông liên quan.

Một bản dịch đổi chỉ một từ vẫn có thể thay điểm xuống dòng hoặc chiều cao. Vì thế kiểm tra ngôn ngữ và kiểm tra bố cục có liên quan nhưng không thay thế nhau.

Trong ví dụ chạy được, “compile” chỉ có nghĩa kiểm tra và đóng băng danh mục JSON trong bộ nhớ. Nó không phải trình biên dịch font, không đóng gói tài nguyên engine và không tạo bản dịch.

## 4. Locale, fallback, ngữ pháp và số

### 4.1. Công bố chính sách lựa chọn

Ví dụ hỗ trợ vi-VN và en-US, mặc định vi-VN. Nó duyệt danh sách ưu tiên theo thứ tự: thử khớp tag chính xác, rồi ngôn ngữ của mục đó, mới xét mục tiếp theo. Vì thế [en-GB, vi-VN] chọn en-US; không nhảy qua lựa chọn tiếng Anh chỉ để tìm một khớp vùng chính xác ở cuối danh sách.

Tag sai cú pháp được bỏ qua; kiểu đầu vào sai hoặc danh sách vượt giới hạn bị từ chối. Chương trình không tự đổi dấu gạch dưới, suy vị trí địa lý từ IP, hay coi ngôn ngữ trình duyệt là quyết định không thể thay đổi. Người chơi vẫn cần chọn được ngôn ngữ mình đọc.

Các phần mở rộng locale như hệ chữ số không được mang nguyên vào runtime của ví dụ: chính sách chỉ trả một trong hai tag hỗ trợ. Nếu sản phẩm hỗ trợ tùy chọn vùng, lịch hoặc hệ chữ số độc lập, hãy mô hình hóa chúng thành cài đặt riêng và mở rộng bộ kiểm thử.

### 4.2. Hai đường fallback khác nhau

**Fallback bản dịch** tìm nội dung khi một ID vắng trong locale đang dùng. **Fallback phông** tìm glyph khi phông ưu tiên không vẽ được một phần văn bản. Đổi phông không tạo ra câu dịch còn thiếu; thêm câu dịch không tự tạo glyph cho phông.

Mô hình chặn thiếu thông điệp critical khi kiểm tra danh mục. Một thông điệp optional có thể lấy tiếng Anh và trả kèm sourceLocale để hệ thống phát hiện tình trạng trộn ngôn ngữ. Việc dựng câu không ném lỗi ngầm rồi trả một chuỗi rỗng.

Với một nhánh fallback có số nhiều, quy tắc chọn nhánh phải theo **ngôn ngữ của nội dung được lấy**, không theo locale của số. Đây là lý do hàm render giữ riêng sourceLocale và locale. Số có thể vẫn theo cài đặt vùng của UI; nếu sản phẩm không chấp nhận câu tiếng Anh có cách phân nhóm số tiếng Việt, hãy chặn fallback loại này hoặc áp dụng chính sách trình bày khác một cách nhất quán.

### 4.3. Không biến định dạng thành phép tính gameplay

Các dữ kiện ban đầu là 1000 điểm, tỷ lệ 0,125 và 12,5 MiB. Bộ định dạng chịu trách nhiệm dấu phân nhóm, dấu thập phân và ký hiệu phần trăm; nó không tự hiểu rằng số 12,5 được truyền vào “percent” là 12,5% hay 1250%.

Miền dữ liệu của bài:

| Kiểu | Dữ liệu truyền vào | Chính sách |
|---|---|---|
| integer | Số nguyên từ 0 đến 1.000.000.000 | Không ép chuỗi “1” thành số |
| percent | Tỷ lệ hữu hạn trong đoạn 0 đến 1 | 0,125 được trình bày thành 12,5% ở locale phù hợp |
| decimal | Số MiB hữu hạn từ 0 đến 1.000.000 | Tối đa một chữ số thập phân |
| text | Bản sao tên/nhãn một dòng | Có giới hạn độ dài theo cụm tự vị, không phải pixel |

Intl.NumberFormat và Intl.PluralRules cung cấp hai công việc khác nhau: định dạng giá trị và chọn dạng ngữ pháp. Mã chọn nhánh số nhiều không tự dịch danh từ. Dự án cũng cần quy tắc rõ về làm tròn hiển thị; không đọc ngược số đã làm tròn để quyết định chi phí hoặc điểm. [Đặc tả ECMA-402](https://tc39.es/ecma402/).

Ngày giờ, tiền tệ, số thứ tự, danh sách tên và thời lượng cần hợp đồng riêng. Không kéo dài hàm định dạng số bằng hàng loạt phép thay dấu phẩy/dấu chấm. Một đồng hồ còn lại 59,9 giây có thể cần quy tắc gameplay “60 giây” ở một màn hình và “59,9 s” ở màn hình chẩn đoán; đó là quyết định sản phẩm trước khi là quyết định dịch.

## 5. Unicode không phải một thước đo duy nhất

### 5.1. Cùng cách đọc, khác chuỗi mã

Chữ ế có thể được biểu diễn bằng một code point dựng sẵn hoặc bằng e rồi hai dấu kết hợp. NFC là một quy tắc chuẩn hóa dạng biểu diễn, không phải phép bỏ dấu. Trong bài, danh mục và bản sao tên để hiển thị được chuẩn hóa NFC; định danh người chơi trong dữ liệu gốc không bị ghi lại theo bản sao đó. Không dùng “bỏ dấu và viết thường” làm chìa khóa nhận diện người dùng. [Unicode UAX #15](https://www.unicode.org/reports/tr15/).

Phân biệt việc làm sạch nội dung biên soạn với xử lý dữ liệu người chơi. Tên có thể cần giữ cách viết, ngôn ngữ và định danh gốc. Một bản ghi tìm kiếm hoặc so sánh có quy tắc khác phải được thiết kế, không phát sinh ngẫu nhiên từ bước dựng nhãn.

### 5.2. Các đơn vị thường bị đánh tráo

| Đơn vị | Dùng để trả lời | Không đủ để trả lời |
|---|---|---|
| Byte UTF-8 | Tệp hoặc gói truyền chiếm bao nhiêu byte | Có bao nhiêu ký tự người chơi thấy |
| Đơn vị UTF-16 | Chỉ số chuỗi JavaScript thông thường | Có cắt giữa dấu hoặc emoji không |
| Code point | Chuỗi mã Unicode gồm những điểm mã nào | Bề rộng và cụm nhìn thấy |
| Cụm tự vị mở rộng | Ranh giới gần với một đơn vị văn bản người dùng cảm nhận | Số glyph, chiều rộng hay chất lượng vẽ |
| Glyph | Hình mà bộ shaping/phông dùng để vẽ | Một-một với ký tự trong dữ liệu |
| Pixel sau shaping | Văn bản đã vẽ chiếm không gian thế nào | Ý nghĩa và tính tự nhiên của bản dịch |

Trong JavaScript, chuỗi e + dấu mũ + dấu sắc có length bằng 3 nhưng một cụm tự vị. Emoji người làm vườn có thể chứa nhiều code point trong một cụm. Cắt theo ranh giới cụm giúp tránh chia đôi chúng; nó vẫn không biết container còn bao nhiêu pixel. [Unicode UAX #29](https://www.unicode.org/reports/tr29/).

Hàm shorten trong ví dụ là công cụ giới hạn **số cụm**, dành cho một trường tên đã quy định. Không dùng nó để rút gọn câu xác nhận, cảnh báo hay nhãn thao tác thiết yếu chỉ để “cho vừa”. Nếu rút gọn tên, cần đường truy cập tên đầy đủ theo thiết kế.

### 5.3. Ngắt dòng và hướng chữ

Một dòng có thể xuống ở những vị trí cho phép, sau đó bộ bố cục chọn vị trí theo chiều rộng đã đo. Phân đoạn cụm tự vị không phải thuật toán ngắt dòng đầy đủ; dấu cách, dấu câu và quy tắc từng hệ chữ còn tham gia. Không viết quy tắc “mỗi 25 ký tự thêm newline”. [Unicode UAX #14](https://www.unicode.org/reports/tr14/).

Tiếng Việt có nhiều tiếng cách nhau bằng khoảng trắng; đừng suy rằng một khoảng trắng luôn tương ứng một đơn vị ngữ nghĩa mà người dịch có thể tách tùy ý. Dấu cách không ngắt có thể cần cho một đơn vị hoặc nhãn cụ thể, nhưng lạm dụng nó sẽ biến cả câu thành một dải không xuống được.

Khi thêm ngôn ngữ viết từ phải sang trái, không đảo mảng ký tự bằng tay. Dùng hệ thống BiDi/shaping và quy tắc bố cục của engine, thử số, mã phòng và tên người chơi lẫn hướng. Ví dụ chỉ có hai locale chữ Latin nên không phải bài kiểm tra RTL; vượt phạm vi này phải thêm dữ liệu và phép thử mới.

## 6. Phông chữ là một bộ tài nguyên có hợp đồng

### 6.1. Chọn theo ngôn ngữ thực sự xuất hiện

Một phông có chữ a đến z chưa chứng minh nó vẽ được ă, â, ê, ô, ơ, ư, đ và mọi dấu đi kèm. Hãy thử cả chữ hoa, chữ thường, số, dấu câu, dấu trừ, ký hiệu phần trăm và dữ liệu tên trong miền sản phẩm cho phép. Phông dự phòng có thể làm thay đổi độ dày nét, baseline và khoảng cách dòng ngay trong một câu.

Cần phân biệt:

- **Phủ code point:** tài nguyên có thể tìm được hình cho các điểm mã.
- **Shaping và đặt dấu:** chuỗi kết hợp được sắp thành hình đúng và không chạm/cắt dấu.
- **Đọc trong bối cảnh:** nét chữ, cỡ, nền và chuyển động có cho người chơi đọc được không.
- **Giấy phép:** dự án có quyền đóng gói, nhúng và phân phối tệp phông theo cách dự kiến không.

Hai điều đầu không chứng minh hai điều sau. Không chọn một phông chỉ vì ảnh mẫu quảng cáo đẹp hoặc máy lập trình viên đã cài sẵn nó.

### 6.2. Một manifest đơn giản

Một bundle UI có thể mô tả phông thân bài regular, phông nhấn mạnh, phông dự phòng và phiên bản import. Tên font set là định danh nội dung, không phải bằng chứng rằng tài nguyên đã tải hoặc đầy đủ glyph. Nếu thay tệp nhưng giữ cùng ID mà không làm mất cache bố cục, UI có thể giữ số đo cũ.

| Quyết định | Hậu quả cần kiểm tra |
|---|---|
| Dùng tài nguyên đóng gói, thứ tự fallback cố định | Bản xuất không phụ thuộc phông có trên máy phát triển |
| Có kiểu nhấn mạnh thật hoặc quy tắc thay thế rõ | Tránh nét đậm giả làm dính dấu ở cỡ nhỏ |
| Đo sau khi bundle và theme đúng đã sẵn sàng | Không lấy số đo phông tạm làm số đo cuối |
| Kiểm tra glyph lần đầu xuất hiện | Nhìn thấy chi phí khởi tạo/atlas thực tế |
| Chỉ prewarm tập có lý do | Không mở rộng bộ nhớ theo toàn bộ Unicode một cách vô ích |

Godot có tài nguyên phông, cấu hình theme và các chế độ rasterization/import; phương án chất lượng và chi phí phải chọn theo thiết bị đích. Font vector có thể co giãn, nhưng clipping, khoảng dòng và việc glyph dự phòng lệch phong cách vẫn cần kiểm tra. MSDF không phải cách tự động làm mọi chữ nhỏ dễ đọc. [Godot 4.5: Using Fonts](https://docs.godotengine.org/en/4.5/tutorials/ui/gui_using_fonts.html).

Đừng báo “tiết kiệm 40% GPU” chỉ từ số lượng ID chữ. Muốn nói hiệu năng phải đo trên bản build, font set, kích thước và thiết bị cụ thể. Cache glyph có thể giảm một loại công việc nhưng tăng bộ nhớ; thay cỡ chữ liên tục cũng có thể có hành vi khác với giữ cỡ ổn định.

## 7. Độ dài bản dịch và cỡ chữ phải đi qua bố cục

### 7.1. Không chữa tràn bằng cách thu nhỏ mãi

Với nội dung thiết yếu, thứ tự lựa chọn thường là tăng vùng, cho phép xuống dòng, tổ chức lại cột/hàng, hoặc cuộn một hướng theo thiết kế. Rút gọn và tooltip chỉ phù hợp khi người chơi vẫn tìm được đầy đủ ý nghĩa và thao tác cần thiết. Một màn hình xác nhận không thể giấu động từ chính sau dấu ba chấm.

Cỡ chữ trong setting, cỡ chữ logic của theme và chiều cao chữ thật trên ảnh không phải luôn cùng một đại lượng. Hướng dẫn text display hiện hành của Xbox nhấn mạnh kích thước thực, khoảng cách và tùy chọn phóng chữ; khi đối chiếu phải đọc điều kiện nền tảng tương ứng, không áp một số pixel cho mọi DPI và thiết bị. [Xbox XAG 101: Text display](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display).

Ở bài này, các mức 100%, 150%, 200% là **cấu hình thử của dự án**, không là tuyên bố vượt toàn bộ một bộ tiêu chuẩn. Thử đủ mức còn phải xét quyền điều khiển, narration, hỗ trợ nhập liệu, thiết bị và người dùng thật.

### 7.2. Fixture tiếng Việt cần giữ nguyên

Dùng câu thật:

**Đã ghi 1 điểm — hạt giống đã được kiểm tra**

Đặt cạnh nút đóng và số điểm bền vững trong một HUD thử. Với mỗi cỡ chữ và khung hẹp:

1. Xác nhận dấu ở Đ, ã, ể, ạ, ố, ượ không bị mất hoặc cắt.
2. Thử bản NFC và bản phân rã tương đương; xác minh cách vẽ, không chỉ phép so sánh chuỗi.
3. Đợi đúng font set rồi đo và xuống dòng, không thay số đo bằng số cụm tự vị.
4. Kiểm tra phần cuối câu, số điểm và nút đóng vẫn tiếp cận được.
5. Chuyển sang thang xám và tắt âm; nghĩa xác nhận vẫn có trong chữ, không chỉ màu xanh hoặc tiếng chuông.
6. Nếu có narration, kiểm tra thông báo được đọc đúng khi cần, không bị đọc lặp mỗi khung hình. Đây là phép thử riêng, không được suy từ việc Label có chữ.

Một người nhìn đọc được mẫu này không chứng minh người không nhìn màn hình cũng tiếp cận được nó. Cần đầu ra phi thị giác phù hợp và kiểm thử riêng nếu hỗ trợ tình huống đó.

### 7.3. Pseudolocalization là phép thử tạo áp lực

Một chế độ giả bản địa hóa có thể kéo dài literal, thay vài chữ bằng dạng có dấu và đánh dấu chuỗi để lộ phần chưa đưa vào catalog. Nó không nên làm hỏng tên placeholder, ID, tên người chơi hoặc định dạng điều khiển. Thử này hữu ích cho bố cục, không xác nhận bản dịch tự nhiên, phông tiếng Việt hoàn chỉnh, CJK hay RTL.

Không đưa padding giả vào bản dịch sản xuất. Lưu chế độ test tách khỏi locale được người chơi chọn và luôn có cách tái hiện câu thật với tham số thật. Một màn hình vượt qua chuỗi dài giả vẫn có thể vỡ với một tên không có khoảng trắng hoặc một glyph dự phòng cao hơn.

## 8. Sản phẩm mẫu: bundle ngôn ngữ nhất quán cho HUD nhà kính

### 8.1. Dữ kiện và đầu ra

- UI hỗ trợ vi-VN và en-US; mặc định vi-VN.
- Catalog có version garden-copy-7; font set dự kiến garden-text-v1.
- Điểm xác nhận là 1, không lấy từ số lần nhấn nút UI.
- seed.count có dạng ngữ pháp theo locale; count là số nguyên, không chuỗi.
- progress.label nhận tỷ lệ 0 đến 1; storage.label nhận MiB, không byte.
- Một dòng optional.note chỉ có tiếng Anh để minh họa fallback có dấu vết.
- Nội dung critical phải có trong cả hai locale.
- Tải bundle mới có thể hoàn tất không theo thứ tự người chơi chọn.

Đầu ra tối thiểu khi dùng vi-VN là câu fixture ở mục 7. Đổi qua en-US phải thay cả câu và quy tắc số theo một snapshot ngôn ngữ có revision. Callback của một view được dựng trước khi đổi không được tiếp tục vẽ đè lên view mới.

### 8.2. Tại sao chọn những hợp đồng này?

**ID ổn định và schema có kiểu.** Thay câu không thay gameplay. Nếu đổi tên count thành total trong bản dịch mà không đổi schema, trình kiểm tra phát hiện trước runtime.

**Catalog critical đầy đủ.** Không chờ đúng tình huống nguy hiểm cho trải nghiệm, như lỗi tải hoặc xác nhận thao tác, mới phát hiện câu trống. Fallback optional trả sourceLocale nên không giấu chất lượng bản dịch.

**Token có cấu trúc, đầu ra thuần văn bản.** Người dịch có thể đổi vị trí tham số mà không cần chạy biểu thức. Tham số tên không bị diễn giải thành mã định dạng hay markup. Adapter phải giữ nguyên hợp đồng plain text; tự đưa kết quả vào innerHTML hoặc BBCode sẽ phá hợp đồng đó.

**Begin/commit có ticket và revision.** Người chơi chọn Anh, rồi Việt; tác vụ Anh đến muộn chỉ là tác vụ cũ, không phải ý định mới. Dù cuối cùng quay lại cùng locale, revision khác vẫn làm view cũ hết hạn.

**Phông là điều kiện sẵn sàng riêng.** Catalog đúng không bảo đảm phông tải xong. Mô hình chỉ nhận một xác nhận sẵn sàng từ adapter giả lập; trong sản phẩm, adapter phải thực hiện việc tải tài nguyên thật và xử lý lỗi.

**Số cụm và số pixel được tách.** Một giới hạn tên bảo vệ trường dữ liệu ngắn; bố cục dùng shaping/đo thật. Không lấy kết quả shorten làm chứng cứ “câu vừa ô”.

### 8.3. Các nhánh bất thường phải định nghĩa trước

| Tình huống | Kết quả của mô hình | Việc adapter/sản phẩm còn phải làm |
|---|---|---|
| Locale mong muốn chưa hỗ trợ | Chọn theo danh sách rồi mặc định | Cho người chơi thấy cài đặt đang có hiệu lực |
| Thiếu critical ID | Từ chối compile toàn bộ bundle | Không phát hành bundle lỗi; giữ bundle cũ |
| Thiếu optional ID | Dùng nội dung fallback, trả cờ | Ghi thống kê có giới hạn, bổ sung bản dịch |
| Tham số thiếu/sai kiểu | Ném lỗi trước khi tạo câu | Ghi lỗi lập trình, hiển thị fallback UX đã duyệt |
| Font chưa tải | Không commit | Giữ ngôn ngữ cũ, có tải/hủy/thử lại rõ ràng |
| Ticket cũ hoặc bị hủy | Commit trả false | Giải phóng tài nguyên không còn người dùng |
| Tên có thẻ giả | Kết quả giữ nguyên ký tự thẻ | Vẽ bằng API text, không parser rich text |
| View cũ trở về sau commit | accepts trả false | Bỏ kết quả đo/bind cũ thay vì ghi lên node mới |

Trong chế độ phát triển, “thiếu khóa” có thể hiện ID đánh dấu để dễ sửa. Trong bản phát hành, không để ID nội bộ hoặc stack trace là thông báo duy nhất cho người chơi. Mẫu cố ý ném lỗi để assertion bắt rõ; nó không triển khai lớp báo lỗi UX cuối cùng.

Sơ đồ sau mô tả cả đường thành công và đường giữ trạng thái cũ:

```mermaid
flowchart TD
    A["State gameplay đã xác nhận"] --> B["ID và tham số có kiểu"]
    C["Lựa chọn ngôn ngữ"] --> D["Chuẩn hóa và chọn locale hỗ trợ"]
    D --> E["Tạo ticket bundle mới"]
    E --> F["Kiểm tra catalog và placeholder"]
    F -->|Lỗi| G["Giữ bundle cũ và báo lỗi có kiểm soát"]
    F -->|Đúng| H["Đợi tài nguyên phông đúng phiên bản"]
    H -->|Chưa sẵn sàng| G
    H --> I["Ticket còn là lựa chọn mới nhất?"]
    I -->|Không| J["Bỏ callback cũ"]
    I -->|Có| K["Commit locale revision"]
    B --> L["Chọn câu và nhánh ngữ pháp"]
    K --> L
    L --> M["Định dạng số và chèn plain text"]
    M --> N["Shaping, đo, xuống dòng và bố cục"]
    N --> O["Vẽ và kiểm tra trên build đích"]
```

## 9. Ví dụ JavaScript tự chứa

Lưu nguyên khối sau thành locale-demo.cjs trên máy thực hành và chạy bằng Node.js có Intl.Segmenter và dữ liệu locale cần thiết. Không cần thư viện ngoài. Khi chạy bài ở một runtime rút gọn, bước kiểm tra khả năng Intl phải thất bại rõ thay vì âm thầm coi mọi locale là tiếng Anh. Dữ liệu ICU của bản Node tùy cấu hình build/runtime, nên cũng cần kiểm tra môi trường xuất thực tế. [Node.js: Internationalization support](https://nodejs.org/api/intl.html).

Hợp đồng đầu vào của compile là catalog JSON tương thích, đã bị chặn kích thước ở tầng nạp tài nguyên; không truyền object có accessor hay mã thực thi từ nguồn không tin cậy. Chương trình có danh mục nhỏ, danh sách locale hữu hạn và không giữ cache formatter tăng không giới hạn theo tên người chơi.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function eq(actual, expected) { assert.deepEqual(actual, expected); checks++; }
function ok(value) { assert.ok(value); checks++; }
function bad(fn) { assert.throws(fn); checks++; }

const SUPPORTED = ["vi-VN", "en-US"];
const DEFAULT_LOCALE = "vi-VN";
const FALLBACK_LOCALE = "en-US";
const FONT_SET = "garden-text-v1";
const SCHEMA = {
  "menu.play": { critical: true, args: {} },
  "score.confirm": { critical: true, args: { count: "integer" } },
  "seed.count": { critical: true, args: { count: "integer" } },
  "player.greet": { critical: true, args: { player: "text" } },
  "progress.label": { critical: true, args: { ratio: "percent" } },
  "storage.label": { critical: true, args: { mib: "decimal" } },
  "input.hint": { critical: true, args: { binding: "text" } },
  "optional.note": { critical: false, args: {} }
};
const CATALOG = {
  version: "garden-copy-7",
  entries: {
    "vi-VN": {
      "menu.play": ["Chơi"],
      "score.confirm": ["Đã ghi ", { arg: "count" },
        " điểm — hạt giống đã được kiểm tra"],
      "seed.count": { plural: "count", forms: {
        other: ["Có ", { arg: "count" }, " hạt giống"]
      }},
      "player.greet": ["Chào ", { arg: "player" }, "!"],
      "progress.label": ["Đã tải ", { arg: "ratio" }],
      "storage.label": ["Bộ nhớ đã giải mã: ", { arg: "mib" }, " MiB"],
      "input.hint": ["Dùng dụng cụ: ", { arg: "binding" }]
    },
    "en-US": {
      "menu.play": ["Play"],
      "score.confirm": ["Confirmed score: ", { arg: "count" },
        " — seed checked"],
      "seed.count": { plural: "count", forms: {
        one: [{ arg: "count" }, " seed available"],
        other: [{ arg: "count" }, " seeds available"]
      }},
      "player.greet": ["Hello, ", { arg: "player" }, "!"],
      "progress.label": ["Loaded ", { arg: "ratio" }],
      "storage.label": ["Decoded memory: ", { arg: "mib" }, " MiB"],
      "input.hint": ["Use tool: ", { arg: "binding" }],
      "optional.note": ["Decorative note"]
    }
  }
};
function freezeDeep(x) {
  if (x && typeof x === "object") {
    Object.values(x).forEach(freezeDeep);
    Object.freeze(x);
  }
  return x;
}
freezeDeep(SCHEMA);
freezeDeep(CATALOG);
function clone(x) { return JSON.parse(JSON.stringify(x)); }
function record(x) {
  return x !== null && typeof x === "object" && !Array.isArray(x) &&
    [Object.prototype, null].includes(Object.getPrototypeOf(x));
}
function exactKeys(x, keys) {
  if (!record(x)) throw Error("record required");
  const got = Object.keys(x).sort();
  const want = [...keys].sort();
  if (JSON.stringify(got) !== JSON.stringify(want)) {
    throw Error("unexpected or missing keys");
  }
}
function cleanLiteral(s) {
  if (typeof s !== "string" || s.length > 2000 ||
      /[\p{Cc}\p{Cs}\p{Zl}\p{Zp}]/u.test(s)) {
    throw Error("invalid single-line literal");
  }
  return s.normalize("NFC");
}
function chooseLocale(preferences) {
  if (!Array.isArray(preferences) || preferences.length > 16) {
    throw Error("bounded preference list required");
  }
  for (const raw of preferences) {
    if (typeof raw !== "string" || raw.length > 100) {
      throw Error("invalid locale input");
    }
    let tag;
    try { tag = Intl.getCanonicalLocales(raw)[0]; }
    catch { continue; }
    // Each preference is resolved in order: exact, then same language.
    if (SUPPORTED.includes(tag)) return tag;
    const language = tag.split("-")[0];
    const match = SUPPORTED.find(s => s.split("-")[0] === language);
    if (match) return match;
  }
  return DEFAULT_LOCALE;
}
const FORMAT = Object.fromEntries(SUPPORTED.map(locale => {
  if (Intl.NumberFormat.supportedLocalesOf([locale]).length !== 1 ||
      Intl.PluralRules.supportedLocalesOf([locale]).length !== 1 ||
      typeof Intl.Segmenter !== "function" ||
      Intl.Segmenter.supportedLocalesOf([locale]).length !== 1) {
    throw Error("required Intl data unavailable");
  }
  return [locale, {
    integer: new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }),
    decimal: new Intl.NumberFormat(locale, { maximumFractionDigits: 1 }),
    percent: new Intl.NumberFormat(locale, {
      style: "percent", maximumFractionDigits: 1
    }),
    plural: new Intl.PluralRules(locale, { type: "cardinal" }),
    segmenter: new Intl.Segmenter(locale, { granularity: "grapheme" })
  }];
}));
function clusters(s, locale = DEFAULT_LOCALE) {
  if (typeof s !== "string" || !FORMAT[locale]) {
    throw Error("text and supported locale required");
  }
  return [...FORMAT[locale].segmenter.segment(s)].map(x => x.segment);
}
function shorten(s, limit, locale = DEFAULT_LOCALE) {
  if (!Number.isSafeInteger(limit) || limit < 1 || limit > 1000) {
    throw Error("bad grapheme limit");
  }
  const parts = clusters(s, locale);
  return parts.length <= limit ? s :
    parts.slice(0, limit - 1).join("") + "…";
}
function compile(input) {
  // Input contract: bounded JSON-compatible catalog, no executable accessors.
  const data = clone(input);
  exactKeys(data, ["version", "entries"]);
  if (typeof data.version !== "string" ||
      !/^[a-z0-9-]{1,50}$/.test(data.version)) throw Error("bad version");
  exactKeys(data.entries, SUPPORTED);
  for (const locale of SUPPORTED) {
    const entries = data.entries[locale];
    if (!record(entries)) throw Error("bad entries");
    for (const id of Object.keys(entries)) {
      if (!Object.hasOwn(SCHEMA, id)) throw Error("unknown message id");
    }
    for (const [id, schema] of Object.entries(SCHEMA)) {
      if (!Object.hasOwn(entries, id)) {
        if (schema.critical || locale === FALLBACK_LOCALE) {
          throw Error("required translation missing: " + id);
        }
        continue;
      }
      function nodes(list) {
        if (!Array.isArray(list) || list.length < 1 || list.length > 30) {
          throw Error("bad message sequence");
        }
        const used = new Set();
        let visible = false;
        const out = list.map(node => {
          if (typeof node === "string") {
            const text = cleanLiteral(node);
            visible ||= text.length > 0;
            return text;
          }
          exactKeys(node, ["arg"]);
          if (!Object.hasOwn(schema.args, node.arg)) {
            throw Error("unknown placeholder");
          }
          used.add(node.arg);
          visible = true;
          return { arg: node.arg };
        });
        if (!visible || JSON.stringify([...used].sort()) !==
            JSON.stringify(Object.keys(schema.args).sort())) {
          throw Error("placeholder coverage or empty message");
        }
        return out;
      }
      const msg = entries[id];
      if (Array.isArray(msg)) {
        entries[id] = nodes(msg);
      } else {
        exactKeys(msg, ["plural", "forms"]);
        if (schema.args[msg.plural] !== "integer") {
          throw Error("plural needs an integer parameter");
        }
        const categories = FORMAT[locale].plural.resolvedOptions()
          .pluralCategories;
        exactKeys(msg.forms, categories);
        entries[id] = {
          plural: msg.plural,
          forms: Object.fromEntries(categories.map(key =>
            [key, nodes(msg.forms[key])]))
        };
      }
    }
  }
  return freezeDeep(data);
}
function validateArgs(schema, args) {
  exactKeys(args, Object.keys(schema.args));
  const values = {};
  for (const [name, kind] of Object.entries(schema.args)) {
    const value = args[name];
    if (kind === "text") {
      if (typeof value !== "string" || value.length > 200 ||
          /[\p{Cc}\p{Cs}\p{Zl}\p{Zp}\u202a-\u202e\u2066-\u2069]/u.test(value)) {
        throw Error("invalid one-line display value");
      }
      // Display copy only. Never use this as the saved player identity.
      const text = value.normalize("NFC");
      if (clusters(text).length < 1 || clusters(text).length > 40) {
        throw Error("display value too short or long");
      }
      values[name] = text;
    } else {
      if (typeof value !== "number" || !Number.isFinite(value)) {
        throw Error("finite number required");
      }
      if (kind === "integer" &&
          (!Number.isSafeInteger(value) || value < 0 || value > 1e9)) {
        throw Error("count out of range");
      }
      if (kind === "decimal" && (value < 0 || value > 1e6)) {
        throw Error("MiB value out of range");
      }
      if (kind === "percent" && (value < 0 || value > 1)) {
        throw Error("ratio out of range");
      }
      values[name] = Object.is(value, -0) ? 0 : value;
    }
  }
  return values;
}
function render(catalog, locale, id, args = {}) {
  if (!SUPPORTED.includes(locale) || !Object.hasOwn(SCHEMA, id)) {
    throw Error("known locale and message required");
  }
  const schema = SCHEMA[id];
  const values = validateArgs(schema, args);
  const sourceLocale = Object.hasOwn(catalog.entries[locale], id) ?
    locale : FALLBACK_LOCALE;
  const msg = catalog.entries[sourceLocale][id];
  const sequence = Array.isArray(msg) ? msg :
    msg.forms[FORMAT[sourceLocale].plural.select(values[msg.plural])];
  const text = sequence.map(node => {
    if (typeof node === "string") return node;
    const kind = schema.args[node.arg];
    return kind === "text" ? values[node.arg] :
      FORMAT[locale][kind].format(values[node.arg]);
  }).join("").normalize("NFC");
  return freezeDeep({
    id, locale, sourceLocale,
    fallback: sourceLocale !== locale, text
  });
}
class LocaleSession {
  #catalog;
  #sequence = 0;
  #pending = null;
  #active;
  constructor(catalog) {
    this.#catalog = compile(catalog);
    this.#active = freezeDeep({
      locale: DEFAULT_LOCALE, revision: 1,
      catalogVersion: this.#catalog.version, fontSet: FONT_SET
    });
    // Initial state assumes the default bundle was loaded before this object.
  }
  begin(preferences) {
    const ticket = freezeDeep({
      sequence: ++this.#sequence,
      locale: chooseLocale(preferences),
      catalogVersion: this.#catalog.version, fontSet: FONT_SET
    });
    this.#pending = ticket;
    return ticket;
  }
  cancel(ticket) {
    if (ticket !== this.#pending) return false;
    this.#pending = null;
    return true;
  }
  commit(ticket, ready) {
    if (ticket !== this.#pending || ticket === null) return false;
    exactKeys(ready, ["locale", "catalogVersion", "fontSet", "loaded"]);
    if (ready.locale !== ticket.locale ||
        ready.catalogVersion !== ticket.catalogVersion ||
        ready.fontSet !== ticket.fontSet || ready.loaded !== true) {
      return false;
    }
    this.#active = freezeDeep({
      locale: ticket.locale, revision: this.#active.revision + 1,
      catalogVersion: ticket.catalogVersion, fontSet: ticket.fontSet
    });
    this.#pending = null;
    return true;
  }
  snapshot() { return this.#active; }
  view(id, args = {}) {
    return freezeDeep({
      ...this.#active,
      message: render(this.#catalog, this.#active.locale, id, args)
    });
  }
  accepts(view) {
    return view.locale === this.#active.locale &&
      view.revision === this.#active.revision &&
      view.catalogVersion === this.#active.catalogVersion &&
      view.fontSet === this.#active.fontSet;
  }
}
function evidence(ticket, loaded = true) {
  return {
    locale: ticket.locale, catalogVersion: ticket.catalogVersion,
    fontSet: ticket.fontSet, loaded
  };
}
const catalog = compile(CATALOG);
eq(chooseLocale(["vi-vn"]), "vi-VN");
eq(chooseLocale(["fr-FR", "en-GB"]), "en-US");
eq(chooseLocale(["en-GB", "vi-VN"]), "en-US");
eq(chooseLocale(["not_a_locale", "vi"]), "vi-VN");
eq(chooseLocale(["ja-JP"]), "vi-VN");
bad(() => chooseLocale("vi-VN"));
eq(render(catalog, "vi-VN", "score.confirm", { count: 1 }).text,
  "Đã ghi 1 điểm — hạt giống đã được kiểm tra");
eq(render(catalog, "en-US", "seed.count", { count: 1 }).text,
  "1 seed available");
eq(render(catalog, "en-US", "seed.count", { count: 2 }).text,
  "2 seeds available");
eq(render(catalog, "vi-VN", "seed.count", { count: 1 }).text,
  "Có 1 hạt giống");
eq(render(catalog, "vi-VN", "seed.count", { count: 2 }).text,
  "Có 2 hạt giống");
eq(render(catalog, "vi-VN", "progress.label", { ratio: .125 }).text,
  "Đã tải " + FORMAT["vi-VN"].percent.format(.125));
eq(render(catalog, "en-US", "storage.label", { mib: 12.5 }).text,
  "Decoded memory: 12.5 MiB");
eq(render(catalog, "vi-VN", "optional.note").fallback, true);
eq(render(catalog, "vi-VN", "optional.note").sourceLocale, "en-US");
eq(render(catalog, "vi-VN", "input.hint", { binding: "Phím E" }).text,
  "Dùng dụng cụ: Phím E");
eq(render(catalog, "vi-VN", "player.greet",
  { player: "<b>Lan</b>" }).text, "Chào <b>Lan</b>!");
eq(render(catalog, "vi-VN", "player.greet",
  { player: "e\u0302\u0301" }).text, "Chào ế!");
eq(clusters("e\u0302\u0301").length, 1);
eq("e\u0302\u0301".length, 3);
eq(clusters("👩‍🌾").length, 1);
eq(shorten("A👩‍🌾B", 2), "A…");
eq(shorten("A👩‍🌾B", 3), "A👩‍🌾B");
eq(shorten("AB", 1), "…");
bad(() => shorten("AB", 0));
for (const count of [-1, .5, NaN, Infinity, "1", 1e9 + 1]) {
  bad(() => render(catalog, "vi-VN", "score.confirm", { count }));
}
bad(() => render(catalog, "vi-VN", "score.confirm", {}));
bad(() => render(catalog, "vi-VN", "score.confirm", { count: 1, extra: 2 }));
bad(() => render(catalog, "vi-VN", "unknown"));
bad(() => render(catalog, "vi-VN", "progress.label", { ratio: 1.1 }));
bad(() => render(catalog, "vi-VN", "player.greet", { player: "A\nB" }));
bad(() => render(catalog, "vi-VN", "player.greet", { player: "x".repeat(41) }));
const invalids = [
  c => { delete c.entries["vi-VN"]["menu.play"]; },
  c => { c.entries["vi-VN"]["score.confirm"] = ["Không có tham số"]; },
  c => { c.entries["en-US"]["seed.count"].forms.few = ["few"]; },
  c => { c.entries["en-US"]["seed.count"].forms.one = [{ arg: "wrong" }]; },
  c => { c.entries["vi-VN"].unknown = ["x"]; },
  c => { c.entries["vi-VN"]["menu.play"] = ["\ud800"]; }
];
for (const mutate of invalids) {
  const copy = clone(CATALOG);
  mutate(copy);
  bad(() => compile(copy));
}
const session = new LocaleSession(CATALOG);
const oldView = session.view("score.confirm", { count: 1 });
const a = session.begin(["en-US"]);
eq(session.commit(a, evidence(a, false)), false);
eq(session.snapshot().locale, "vi-VN");
eq(session.commit(a, evidence(a)), true);
eq(session.accepts(oldView), false);
eq(session.commit(a, evidence(a)), false);
const b = session.begin(["vi-VN"]);
const c = session.begin(["en-US"]);
eq(session.commit(b, evidence(b)), false);
eq(session.commit(c, evidence(c)), true);
const d = session.begin(["vi-VN"]);
eq(session.cancel(d), true);
eq(session.commit(d, evidence(d)), false);
const next = session.begin(["vi-VN"]);
eq(session.commit({ ...next }, evidence(next)), false);
eq(session.commit(next, { ...evidence(next), fontSet: "old-font" }), false);
eq(session.commit(next, evidence(next)), true);
eq(session.accepts(oldView), false);
const current = session.view("score.confirm", { count: 1 });
eq(session.accepts(current), true);
bad(() => { current.message.text = "tampered"; });
for (let n = 0; n <= 1000; n++) {
  const en = render(catalog, "en-US", "seed.count", { count: n }).text;
  const vi = render(catalog, "vi-VN", "seed.count", { count: n }).text;
  eq(en, FORMAT["en-US"].integer.format(n) +
    (n === 1 ? " seed available" : " seeds available"));
  eq(vi, "Có " + FORMAT["vi-VN"].integer.format(n) + " hạt giống");
  ok(!en.includes("[object Object]") && !vi.includes("undefined"));
}
console.log(JSON.stringify({
  scoreVi: current.message.text,
  seedsEn: render(catalog, "en-US", "seed.count", { count: 2 }).text,
  activeLocale: session.snapshot().locale,
  localeRevision: session.snapshot().revision,
  checks
}, null, 2));

```

Với môi trường Intl đáp ứng kiểm tra, phần kết quả là:

```json
{
  "scoreVi": "Đã ghi 1 điểm — hạt giống đã được kiểm tra",
  "seedsEn": "2 seeds available",
  "activeLocale": "vi-VN",
  "localeRevision": 4,
  "checks": 3061
}
```

Đây là **kết quả mô hình chuỗi và giao dịch trạng thái**, không phải ảnh chụp HUD. Số assertion cũng không đo tốc độ hay độ dễ đọc.

### 9.1. Đọc chương trình theo trách nhiệm

- SCHEMA giữ hợp đồng tham số, không chứa bản dịch.
- CATALOG là dữ liệu câu và nhánh. Token arg không phải đoạn mã để eval.
- compile tạo một bản sao, kiểm tra toàn bộ bundle rồi đóng băng nó. Thiếu critical ở một locale làm bundle không hợp lệ ngay cả khi chưa mở màn hình đó.
- validateArgs từ chối thiếu, thừa và sai kiểu; không thay count = "1" bằng count = 1 một cách lặng lẽ.
- render dùng locale nguồn cho ngữ pháp, locale UI cho số và trả dấu vết fallback.
- LocaleSession mô phỏng ý định đổi bundle và việc chấp nhận kết quả. Nó không tự tải tài nguyên.
- accepts chống view cũ trong mô hình; adapter cần thực sự gọi nó trước khi áp dụng kết quả đo hoặc cập nhật node từ một callback có thể trễ.
- clusters và shorten có miền dùng hẹp. Chúng không là bộ đo phông hay thuật toán bố cục.

Vòng lặp 0 đến 1000 kiểm tra cả hai ngôn ngữ với nhiều số lượng, gồm ranh giới 0 và 1. Các assertion khác kiểm tra lỗi danh mục, kiểu tham số, dấu tổ hợp, cụm emoji, ticket cũ, hủy và view cũ sau khi quay lại cùng locale. Những phép thử này cố ý độc lập với dấu phân nhóm cứng ở các trường mà dữ liệu locale có thể thay đổi: chúng dùng formatter đã cấu hình để kiểm tra cấu trúc, không tự triển khai lại CLDR bằng phép thay dấu.

### 9.2. Các giả định không được giấu

**Khởi động.** Constructor giả định bundle mặc định đã sẵn sàng trước khi nó được tạo. Sản phẩm cần một màn khởi động phù hợp: nạp bộ tối thiểu, xử lý lỗi, rồi mới hiển thị UI phụ thuộc tài nguyên. Không được lấy constructor làm bằng chứng đã tải phông.

**Biên soạn catalog.** Các đoạn literal một dòng không nhận ký tự điều khiển. Đây là chính sách mẫu cho HUD/nhãn. Lời thoại nhiều đoạn, xuống dòng có chủ ý hoặc rich text cần schema riêng; không sửa bộ lọc tùy tiện chỉ để một tệp vượt kiểm tra.

**Giới hạn tên.** Bài tạo bản sao NFC để trình bày và giới hạn 40 cụm, kèm giới hạn kích thước chuỗi trước phân đoạn. Nó cấm một số ký tự điều khiển hướng trong trường một dòng mẫu, không cấm các ngôn ngữ RTL. Đây không phải bộ lọc “an toàn cho mọi nơi”: HTML, BBCode, đường dẫn, log và giao thức mạng đều có quy tắc khác.

**Plain text.** Chuỗi `<b>Lan</b>` cố ý được giữ nguyên trong test. Assertion chỉ xác nhận nó không được hệ thống mẫu phân tích. Khi ghép engine, chọn API văn bản thuần hoặc escape theo đúng parser nếu bắt buộc dùng rich text. Không có phép escape duy nhất dùng được cho mọi sink.

**Ticket.** So sánh object identity phù hợp cho bộ điều phối trong cùng một tiến trình. Nếu tác vụ chạy qua worker/tiến trình khác, dùng ID sinh ra và bảng tác vụ đang chờ; không kỳ vọng bản sao JSON của ticket có cùng identity. Đây là chống kết quả cũ, không là cơ chế phân quyền mạng.

**Phiên bản.** CatalogVersion và fontSet do quy trình phát hành quản lý. Mô hình không tính hash nội dung và không hỗ trợ hot reload catalog sau constructor. Sửa dữ liệu thật nhưng giữ version cũ có thể phá hợp đồng cache; bổ sung tải lại cần một bundle mới được kiểm tra rồi commit, không thay object đã đóng băng.

**Xác nhận phông.** loaded = true là dữ kiện adapter mô phỏng, không xác nhận đủ glyph, dấu đặt đúng hay trình đọc màn hình hoạt động. Tên font set trùng mà tệp thiếu vẫn là lỗi đóng gói cần kiểm tra ngoài chương trình.

**Ngữ pháp.** Nhánh số nhiều ở đây chỉ nhận số lượng nguyên không âm. Không suy từ hai ngôn ngữ của ví dụ rằng mọi ngôn ngữ có hai nhánh, mọi số thập phân có quy tắc như số nguyên, hoặc dạng số thứ tự giống số lượng thông thường.

## 10. Đưa hợp đồng vào engine mà không tạo hai nguồn sự thật

### 10.1. Ánh xạ dữ liệu, không chép máy móc lớp mẫu

Trong Godot 4.5, hệ thống dịch có tra thông điệp bằng tr, hỗ trợ số nhiều qua tr_n và công cụ giả bản địa hóa; tài liệu cũng lưu ý ngữ cảnh, placeholder có tên và việc tắt tự dịch cho nội dung như tên người chơi. Chọn cơ chế tài nguyên/định dạng tương thích engine thay vì tự tạo thêm một hệ thống song song chỉ vì ví dụ dùng mảng JSON. [Godot 4.5: Internationalizing games](https://docs.godotengine.org/en/4.5/tutorials/i18n/internationalizing_games.html).

Quy trình tích hợp có thể theo hợp đồng sau:

1. Định nghĩa nguồn duy nhất cho ID, kiểu tham số và nội dung dịch.
2. Công cụ build kiểm tra phủ locale và placeholder trước khi nhập tài nguyên.
3. Lớp dịch của engine thực hiện tra câu/ngữ pháp. Lớp định dạng vùng có hợp đồng rõ cho số và đơn vị.
4. Theme gắn font set mà dự án thực sự đóng gói.
5. Lớp điều phối ngôn ngữ phát một thay đổi có phiên bản sau khi tài nguyên sẵn sàng.
6. UI lấy lại câu từ state và làm mất cache đo có liên quan; không dịch lại câu đã dịch.
7. Adapter vẽ, quản lý focus và narration theo đúng ngữ nghĩa, không phát lại event gameplay.

Nếu dùng JavaScript cho một nguyên mẫu web, mô hình có thể giữ nguyên phần dữ liệu và dựng text node. Nếu dùng C# hoặc GDScript, giữ các bất biến, không cần giữ hình dạng từng hàm JavaScript. Đặc biệt, các callback tài nguyên, sự kiện đổi ngôn ngữ và thời điểm hoàn thành layout không mặc nhiên giống nhau giữa engine.

### 10.2. Cái gì phải được dựng lại khi đổi ngôn ngữ?

| Lớp dữ liệu | Sau khi đổi ngôn ngữ |
|---|---|
| Điểm, vật phẩm, thời gian gameplay | Giữ sự thật đã xác nhận |
| Nội dung thông điệp đang hiển thị | Dựng lại từ ID và tham số hiện hành |
| Đơn vị/số đã format trong view | Định dạng lại theo cài đặt |
| Kích thước text sau shaping | Đo lại khi phông, cỡ, nội dung hoặc vùng thay đổi |
| Chỉ mục focus theo vị trí hình học | Tính lại sau bố cục, giữ ID thao tác nếu còn hợp lệ |
| Lịch sử event dùng chống lặp | Không reset chỉ vì đổi ngôn ngữ |
| Thông báo đang được đọc | Có chính sách hủy/cập nhật riêng, không tự đọc lại mọi nhãn |

Một notification cũ có thể được dựng lại bằng tiếng mới nếu sản phẩm muốn giữ nó trên màn hình, nhưng không được tăng điểm lại. “Thay câu chữ” và “phát sự việc lần nữa” phải là hai thao tác khác nhau.

### 10.3. Khóa cache đúng loại

Một cache văn bản tối thiểu cần biết ID, tham số và bundle. Một cache đo còn cần font set/version, kiểu chữ, cỡ, chiều rộng, khoảng dòng và các tùy chọn shaping/layout có liên quan. Một cache kết quả tương tác còn có thể phụ thuộc vị trí và clipping hiện hành.

Không dùng duy nhất khóa locale cho tất cả. Cùng vi-VN nhưng text scale đổi từ 100% lên 200% làm số đo cũ hết giá trị; cùng text scale nhưng chuỗi tên đổi cũng vậy. Việc kết quả đo cũ bị bỏ phải được gắn với một yêu cầu đo cụ thể hoặc revision bố cục, không chỉ “node vẫn tồn tại”.

Cache formatter nhỏ cho các locale được phép như trong ví dụ là hợp lý. Cache hàng triệu chuỗi theo tên người chơi hoặc mọi số điểm lịch sử cần giới hạn và chính sách loại bỏ; đa số HUD chỉ cần dựng lại khi dữ liệu liên quan đổi.

## 11. Kiểm tra trên bản build: từ chuỗi đúng đến chữ đọc được

### 11.1. Ma trận nhỏ nhưng có mục đích

Không cần bắt đầu bằng mọi tổ hợp tưởng tượng. Chọn các trục có thể thay kết quả:

- Locale: vi-VN, en-US, lựa chọn không hỗ trợ, câu optional thiếu dịch.
- Dữ liệu: số 0, 1, số lớn hợp lệ, tỷ lệ sát 0/1, tên dài hợp lệ, tên có dấu tổ hợp.
- Bố cục: khung hẹp, khung rộng, vùng an toàn, mở cùng modal hoặc HUD khác.
- Chữ: 100%, 150%, 200%, kiểu regular/nhấn mạnh và fallback thực tế.
- Vòng đời: mở, đổi ngôn ngữ nhanh, hủy tải, mất focus, trở lại màn hình.
- Nền tảng: bản export thực với đúng gói phông và dữ liệu text server, không chỉ preview của editor.

Với mỗi trường hợp, ghi sự thật nào đã đo: đầu ra chuỗi, ảnh build, thiết bị, cỡ/vùng, phiên bản phông, lỗi quan sát và cách tái hiện. Không ghi một cột “PASS” chung cho cả ngữ pháp lẫn narration nếu chỉ chạy assertion.

### 11.2. Một phép thử hình học có dữ kiện rõ

Giả sử fixture thiết kế, **chưa phải số đo phông thực**, cho:

- Viewport logic 320 × 568.
- Vùng an toàn loại 16 mỗi bên trái/phải, 24 phía trên và 16 phía dưới.
- Bề rộng an toàn là 288.
- Panel dùng padding ngang 16 mỗi bên, nên vùng text rộng 256.
- Body được cấp cao 120; nút đóng cao 44 ở vùng riêng, không nằm trong body cuộn.
- Bộ đo giả định trả hai dòng, line height 24 ở cỡ thường; bốn dòng, line height 48 ở cỡ lớn.

Chiều cao nội dung lần lượt là 48 và 192. Ở cỡ lớn, nội dung vượt body 72; điều đó không cho phép giảm cỡ về mức cũ. Một phương án là body cuộn dọc với content height 192 và viewport height 120, còn nút đóng vẫn hiện. Một phương án khác là panel được mở rộng khi bố cục tổng thể còn chỗ. Kiểm tra số học chỉ xác minh dự toán không gian; font thật có thể cho số dòng khác.

Không lấy chiều rộng 256 chia cho số cụm để dự đoán chính xác vị trí xuống dòng. Cần đo sau shaping bằng phông, cỡ và tùy chọn thật. Số đo tổng chiều rộng một dòng cũng không tự cho biết cách chia dòng tối ưu.

### 11.3. Chữ xuất hiện bằng nhiều đường

Rà soát cả nhãn viết trong scene, text ở texture, popup lỗi, phụ đề, tooltip, tên vật phẩm từ save, màn tải và cài đặt. Một hệ thống dịch đúng nhưng chỉ bao phủ menu chính vẫn để lại nhiều câu ghi cứng.

Text trong ảnh có thể cần tài nguyên ảnh bản địa hóa riêng hoặc được thay bằng chữ vẽ động. Không ghi “chỉ cần dùng font khác” cho một dòng đã được bake thành pixel trong texture. Với tên động, đừng thiết kế glyph atlas chỉ từ tập câu có sẵn rồi coi mọi tên người chơi đã được hỗ trợ.

## 12. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể kiểm tra | Cách sửa hoặc bằng chứng cần lấy |
|---|---|---|
| Chữ Việt thành ô vuông nhưng tiếng Anh đúng | Thiếu glyph trong gói phông hoặc fallback export | So sánh manifest/tệp đóng gói, thử chính câu lỗi trên build |
| Chỉ dấu bị cắt ở mép trên | Line box, padding hoặc clipping không đủ | Xem ảnh và kích thước thật; tăng khoảng phù hợp, không bỏ dấu |
| Preview đúng, bản xuất sai | Phụ thuộc phông hệ thống hoặc tài nguyên không được xuất | Thử máy sạch và danh sách tài nguyên bundle |
| Câu đúng nhưng con số thành undefined | Placeholder đổi tên hoặc thiếu tham số | Chặn ở compile/schema, không trả rỗng che lỗi |
| “1 seeds” | Dùng một câu cho mọi số hoặc chọn sai locale ngữ pháp | Kiểm tra dạng one/other và sourceLocale |
| 12,5 được hiển thị 1.250% | Đầu vào percent dùng 0–100 thay vì 0–1 | Sửa đơn vị ở hợp đồng, không vá literal ký hiệu % |
| Tên người chơi biến thành nút “Chơi” | Tự dịch cả dữ liệu tên trùng ID | Tách trường tên khỏi tra bản dịch |
| Tên chứa thẻ làm thay kiểu chữ | Adapter diễn giải rich text ngoài hợp đồng | Vẽ plain text hoặc escape theo parser đích |
| Đổi Anh rồi Việt nhưng cuối cùng trở lại Anh | Callback hoàn tất cũ được áp dụng | Ticket/revision và kiểm tra trước commit/bind |
| Quay lại Việt mà view cũ vẫn được chấp nhận | Chỉ so locale, không so revision | Dùng revision của bundle/view và request bố cục |
| Đổi cỡ chữ nhưng container giữ chiều cao cũ | Cache đo không biết text scale | Invalidate theo font/cỡ/vùng/nội dung, chờ layout mới |
| Cắt tên để lại một dấu lẻ | Dùng slice trên UTF-16 hoặc code point | Dùng ranh giới cụm cho trường được phép rút gọn |
| Đếm cụm đúng nhưng câu vẫn tràn | Nhầm số cụm với pixel | Lấy kết quả shaping/line layout thật |
| Chạy test tiếng Việt trên một runtime lại giống tiếng Anh | Thiếu dữ liệu Intl/locale hoặc chọn sai locale | Kiểm tra khả năng hỗ trợ và resolved locale của runtime đích |
| Chỉ có thông báo trang trí bị lẫn tiếng Anh | Fallback optional đang hoạt động | Kiểm tra sourceLocale, bổ sung dịch; không gán lỗi phông |
| Người chơi không tìm được nút đóng ở 200% | Tăng chữ mà không tổ chức lại vùng thao tác | Giữ thao tác thiết yếu trong viewport hoặc luồng cuộn hợp lý |
| Sửa một câu làm nhiều nơi dùng sai nghĩa | Tái dùng một ID cho các ngữ cảnh không tương đương | Tách ID/ngữ cảnh theo ý nghĩa, cập nhật dữ liệu dịch |
| Pseudo test đạt nhưng bản dịch thật khó hiểu | Chỉ thử độ dài, chưa duyệt ngôn ngữ | Người biết ngôn ngữ kiểm tra câu thật trong trạng thái thật |

Bắt đầu bằng câu hỏi “lỗi ở dữ liệu, ngữ pháp, định dạng, tài nguyên hay bố cục?”. Đổi đồng thời cả font, dịch và kích thước có thể làm hiện tượng biến mất nhưng không giải thích được nguyên nhân.

## 13. Bài thực hành

Mỗi bài dưới đây có dữ kiện độc lập. Nếu sửa mã, tạo một bản chạy mới từ chương trình gốc trước mỗi bài; không cộng dồn sửa đổi của bài trước.

### Bài 1 — Locale ưu tiên và nội dung thiếu

Dùng nguyên CATALOG. Tính locale được chọn cho [fr-FR, en-GB, vi-VN], [en-GB, vi-VN] và [ja-JP]. Với locale vi-VN, gọi optional.note và ghi text, sourceLocale, fallback. Sau đó tạo một bản sao danh mục riêng, xóa menu.play khỏi vi-VN rồi compile. Nêu việc nào được phép thành công và vì sao hai loại thiếu nội dung khác nhau.

**Sản phẩm:** bảng kết quả và một assertion cho trường hợp thiếu critical.

### Bài 2 — Tên, dấu và rút gọn

Có tên thứ nhất là chuỗi e rồi dấu mũ và dấu sắc; tên thứ hai là menu.play; tên thứ ba là `<b>Lan</b>`. Dựng player.greet ở vi-VN cho từng tên bằng mô hình gốc. Với A👩‍🌾B, tính số cụm và đầu ra shorten khi giới hạn là 2 và 3.

**Sản phẩm:** kết quả và giải thích vì sao chúng chưa chứng minh adapter vẽ đúng hoặc an toàn cho rich text.

### Bài 3 — Tham số không tự sửa kiểu và đơn vị

Dùng en-US để kết quả ngắn gọn. Dựng seed.count với 0, 1, 2; progress.label với 0,125; storage.label với dữ liệu 10.485.760 byte sau khi đổi đúng sang MiB. Dựng thêm score.confirm với count = 1 để có ca đúng đối chứng. Thử score.confirm với count = "1", với count = 1,5, và với count = 1 nhưng thêm thuộc tính extra.

**Sản phẩm:** sáu câu hợp lệ và ba kết quả từ chối. Không đưa chuỗi đã định dạng trở lại phép tính.

### Bài 4 — Đua tác vụ và revision

Tạo LocaleSession mới. Lưu view V ở mặc định. Begin A cho en-US, rồi begin B cho vi-VN. Thử commit A bằng evidence đúng của A; commit B khi loaded = false; commit B với evidence đúng; commit B lần nữa. Ghi locale/revision sau mỗi bước và accepts(V).

**Sản phẩm:** trace. Giải thích vì sao quay lại vi-VN không làm V hợp lệ.

### Bài 5 — Catalog sai nhưng không được thay live bundle

Tạo ba bản sao độc lập của CATALOG: bản thứ nhất thay score.confirm của vi-VN bằng literal không có count; bản thứ hai thêm nhánh few vào seed.count của en-US; bản thứ ba đổi token count trong nhánh one của en-US thành token total. Chạy compile cho từng bản. Sau ba lần, dựng score.confirm từ catalog gốc với count = 1.

**Sản phẩm:** ba lỗi bị bắt và một câu gốc vẫn đúng. Nêu vì sao không nên “tạm dùng bản dịch rỗng”.

### Bài 6 — Kế hoạch kiểm tra phông và khung hẹp

Dùng dữ kiện hình học ở mục 11.2 và câu tiếng Việt ở mục 7. Tính safe width, text width, chiều cao nội dung hai mức và phần vượt body. Đề xuất cách cho đọc toàn câu mà vẫn dùng nút đóng. Viết biên bản thử gồm ít nhất năm cột; không điền PASS cho kiểm tra hình ảnh khi chưa có build/font thật.

**Sản phẩm:** phép tính, phương án bố cục và mẫu ghi kết quả cho NFC/NFD, chữ phóng lớn, fallback và âm thanh tắt.

<details>
<summary>Đáp án và lập luận để tự đối chiếu sáu bài</summary>

**Bài 1.** Ba lựa chọn lần lượt là en-US, en-US và vi-VN. Mục ưu tiên fr-FR không khớp nên xét tiếp en-GB; nó khớp ngôn ngữ Anh trước khi đến vi-VN. optional.note trả text “Decorative note”, sourceLocale en-US, fallback true. Xóa menu.play của vi-VN làm compile ném lỗi: đó là ID critical, không được che bằng fallback. Bản danh mục gốc không bị đổi vì mỗi ca dùng bản sao.

**Bài 2.** Câu lần lượt là “Chào ế!”, “Chào menu.play!” và `Chào <b>Lan</b>!`. Bản sao hiển thị chuẩn hóa dấu, không đổi dữ liệu định danh. A👩‍🌾B có ba cụm; giới hạn 2 trả A…, giới hạn 3 giữ nguyên. Nó không chia người làm vườn thành nhiều mảnh, nhưng chưa đo chiều rộng. Dùng một parser rich text cho đầu ra vẫn có thể diễn giải thẻ; hợp đồng chỉ bảo đảm plain text trong mô hình.

**Bài 3.** Đầu ra là “0 seeds available”, “1 seed available”, “2 seeds available”, “Loaded 12.5%”, “Decoded memory: 10 MiB”. Câu hợp lệ thứ sáu, score.confirm với tham số đúng count = 1, là: “Confirmed score: 1 — seed checked”. Một MiB bằng 1.048.576 byte, nên dữ liệu đã cho là 10 MiB. Ba lần truyền sai đều bị từ chối: chuỗi không phải số, 1,5 không phải số lượng nguyên và extra phá schema chính xác. Không biến một ca sai thành đúng bằng ép kiểu.

**Bài 4.** Ban đầu vi-VN/revision 1. Begin không đổi active. Commit A trả false vì A không còn pending. Commit B với loaded false trả false và giữ vi-VN/1. Commit B đúng trả true, active thành vi-VN/2. Commit B lặp trả false và không tăng revision. accepts(V) trả false: locale giống nhưng V thuộc revision 1. Đây là nhận diện phiên bản view, không phải so sánh mỗi chuỗi locale.

**Bài 5.** Cả ba compile bị từ chối. Ca đầu thiếu phủ tham số, ca hai có bộ nhánh không đúng quy tắc ngôn ngữ đã khai báo, ca ba dùng placeholder ngoài schema. Dựng từ catalog gốc vẫn trả fixture tiếng Việt có 1 điểm. Bundle được kiểm tra toàn bộ trước khi sử dụng; chuỗi rỗng không thay thế được hợp đồng bị sai.

**Bài 6.** Safe width = 320 − 16 − 16 = 288. Text width = 288 − 16 − 16 = 256. Cao nội dung thường = 2 × 24 = 48, cao nội dung lớn = 4 × 48 = 192, vượt body = 192 − 120 = 72. Cho body cuộn dọc hoặc mở rộng vùng theo bố cục chung; không ép cỡ chữ xuống chỉ vì vùng cũ chật. Giữ nút đóng ngoài phần body bị clip. Biên bản có thể gồm build/thiết bị, locale+dạng Unicode, font set+cỡ, viewport/vùng, hành động, ảnh+bằng chứng, kết quả/lỗi. Các ô vẽ thực để “chưa thử” cho đến khi thực hiện.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao một event gameplay không nên chỉ mang câu đã dịch?
2. Có phải fallback tiếng Anh nghĩa là toàn bộ UI phải chuyển sang en-US không? Chính sách của bài là gì?
3. Khi nhánh số nhiều lấy từ fallback, ngôn ngữ nào quyết định ngữ pháp?
4. NFC có làm hai người chơi có tên gần giống trở thành cùng một định danh không?
5. Cụm tự vị giúp được gì và không giúp được gì khi câu bị tràn?
6. loaded = true và fontSet đúng có chứng minh đủ glyph hoặc đọc được không?
7. Vì sao một view cũ vẫn hết hạn sau khi người chơi quay lại cùng locale ban đầu?
8. Nếu nhãn định dạng đúng trong assertion, cần thêm bằng chứng nào trước khi nói giao diện tiếng Việt đã dùng được trên thiết bị đích?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Event giữ sự việc, không khóa giao diện vào câu đã dịch.** ID và tham số có kiểu cho phép dựng lại view theo locale mới mà không thực hiện lại hành động hoặc cộng điểm lần nữa. Chỉ lưu câu làm mất ý nghĩa có cấu trúc và ngữ cảnh cần để định dạng lại.
2. **Không bắt buộc chuyển toàn UI sang tiếng Anh.** Chính sách mẫu chỉ cho nội dung optional thiếu ở vi-VN lấy câu en-US, trả sourceLocale và fallback để có dấu vết; locale UI vẫn vi-VN cho định dạng số. Critical thiếu bị chặn khi compile. Sản phẩm không chấp nhận trộn ngôn ngữ phải chọn chính sách khác rõ ràng, không coi fallback là bản dịch hoàn chỉnh.
3. **Ngôn ngữ của câu nguồn quyết định nhánh ngữ pháp.** Khi câu lấy từ en-US, dùng PluralRules của en-US, dù số được định dạng theo vi-VN. Chọn nhánh bằng ngôn ngữ UI trong ca này có thể ghép danh từ sai với nội dung fallback.
4. **Không: chuẩn hóa bản sao hiển thị không phải hợp nhất định danh.** NFC đưa các biểu diễn tương đương về dạng chuẩn để dựng chữ; ví dụ vẫn giữ định danh gốc ở tầng dữ liệu. Tên nhìn giống nhau hoặc được chuẩn hóa giống nhau không đủ làm khóa tài khoản, save hay quyền sở hữu.
5. **Cụm tự vị giúp tránh cắt giữa dấu tổ hợp và emoji.** Nó không cho biết số glyph, bề rộng pixel, vị trí ngắt dòng hay việc dấu bị clip. Khi câu tràn cần shaping/đo thật và quyết định reflow hoặc cuộn, không chia chiều rộng cho số cụm.
6. **Không: đó chỉ là điều kiện sẵn sàng của mô hình adapter.** Cờ loaded và tên font set trùng không chứng minh tệp đóng gói đủ glyph, dấu được đặt đúng, line box đủ cao hoặc narration hoạt động. Phải kiểm tra các điều kiện ấy bằng tài nguyên và build đích.
7. **Vì revision đã đổi dù tag locale trở lại như cũ.** View cũ có thể gắn với bundle, tài nguyên hoặc yêu cầu đo hết hạn; chỉ so chuỗi vi-VN sẽ chấp nhận kết quả cũ sai thời điểm. Kiểm tra snapshot phiên bản trước bind, đồng thời dùng revision bố cục cho phép đo bất đồng bộ.
8. **Cần bằng chứng riêng cho câu, hình chữ, bố cục và khả năng sử dụng.** Chạy bản export với font set thực, câu NFC/NFD và fallback, cỡ lớn/khung hẹp; lưu ảnh và thao tác tái hiện để kiểm tra dấu, xuống dòng, focus, số điểm và nút đóng. Nếu hỗ trợ narration hay nhóm người dùng cụ thể, kiểm thử riêng với thiết bị và người tham gia phù hợp. Assertion chỉ xác nhận phần đã mô hình hóa, không thay phép thử đọc thật hay chứng nhận tuân thủ.

</details>

## 15. Checklist trước khi xuất bản

- [ ] Đối chiếu từng ID với ngữ cảnh sử dụng; schema có tên, kiểu, miền và ví dụ cho mọi placeholder.
- [ ] Chạy compile trên từng locale đã hứa hỗ trợ; thiếu một critical ID phải bị từ chối trước khi thay bundle đang dùng.
- [ ] Thử optional.note thiếu dịch; kiểm tra đúng câu fallback, sourceLocale và cờ fallback, không che bằng chuỗi trống.
- [ ] Kiểm tra đầu vào số/đơn vị vẫn có kiểu đến bước dựng view; 0,125 và 10 MiB không bị nhập nhầm thành 12,5 hay byte.
- [ ] Thử tên menu.play và tên có thẻ; chúng vẫn là dữ liệu tên và được đưa vào đúng API plain text.
- [ ] Xác nhận font set, thứ tự fallback, phiên bản tệp và giấy phép có trong gói export, không chỉ trên máy phát triển.
- [ ] Thử câu tiếng Việt thật ở NFC/NFD trên build đích; ghi bằng chứng dấu không mất, lệch hoặc bị cắt thay vì chỉ ghi assertion PASS.
- [ ] Đổi text scale và khung hẹp; đo lại, cho đọc hết câu và vẫn tiếp cận được số điểm cùng nút đóng.
- [ ] Hoàn tất Anh rồi Việt theo thứ tự ngược; ticket cũ và view revision cũ phải bị bỏ, state và focus không bị reset tùy tiện.
- [ ] Đổi locale hoặc font trong lúc đo bất đồng bộ; khóa cache/request đúng font, cỡ, nội dung, vùng và revision trước bind.
- [ ] Chạy cả pseudolocalization và câu thật với tên dài, số 0/1/lớn, fallback, thang xám và âm thanh tắt; không lấy một ca thay toàn ma trận.
- [ ] Báo cáo tách kết quả assertion, hình học giả định, vẽ thực và người dùng thật; narration được kiểm thử riêng nếu có hỗ trợ.

## 16. Tài liệu tham khảo

Các nguồn sau được kiểm tra khi biên soạn ngày 17-12-2026. Chúng hỗ trợ tiêu chuẩn/API và cách tích hợp; dữ kiện nhà kính, schema, giao dịch ticket và các bài tập là mô hình riêng của bài. Khóa phiên bản engine/runtime và đối chiếu khi áp dụng, vì trang “latest” hoặc đường dẫn không gắn phiên bản có thể thay đổi.

1. [Godot 4.5 — Internationalizing games](https://docs.godotengine.org/en/4.5/tutorials/i18n/internationalizing_games.html): ngữ cảnh dịch, placeholder, bản địa hóa tài nguyên và phép thử giả bản địa hóa.
2. [Godot 4.5 — Using Fonts](https://docs.godotengine.org/en/4.5/tutorials/ui/gui_using_fonts.html): tài nguyên phông, import, chất lượng vẽ và lựa chọn chi phí.
3. [ECMA-402 — Internationalization API Specification](https://tc39.es/ecma402/): định nghĩa hành vi của các API Intl dùng trong mô hình.
4. [Unicode UAX #15 — Normalization Forms](https://www.unicode.org/reports/tr15/): các dạng chuẩn hóa và tương đương văn bản.
5. [Unicode UAX #29 — Text Segmentation](https://www.unicode.org/reports/tr29/): ranh giới cụm tự vị và các đơn vị phân đoạn.
6. [Unicode UAX #14 — Line Breaking Algorithm](https://www.unicode.org/reports/tr14/): cơ hội ngắt dòng, khác với số đo pixel sau shaping.
7. [Xbox XAG 101 — Text display](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display): hướng dẫn text display hiện hành; dùng để lập phép thử, không tự suy chứng nhận tuân thủ.
8. [Node.js — Internationalization support](https://nodejs.org/api/intl.html): dữ liệu ICU và việc kiểm tra khả năng quốc tế hóa của runtime.
