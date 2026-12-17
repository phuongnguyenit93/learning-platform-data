# Thiết kế đổi phím và phương án điều khiển thay thế

> **Trọng tâm bài học:** Thiết kế đổi phím và đầu vào thay thế như một hành trình có thể đi từ khởi động đến thử, hủy và phục hồi, không chỉ như một bảng ánh xạ nút.
> **Nguyên tắc cốt lõi:** Tách ý định gameplay khỏi nguồn input, áp dụng cấu hình bằng giao dịch đã kiểm tra và yêu cầu nhả đầu vào qua ranh giới; cấu hình hợp lệ về dữ liệu không tự chứng minh dùng được trên thiết bị thật hoặc với mọi người chơi.

## Mục tiêu học tập

Sau bài học, người học cần làm được sáu việc:

- Tách hành động có nghĩa trong trò chơi khỏi phím, nút, trục và vùng cảm ứng.
- Mô tả binding theo ngữ cảnh, nhiều lựa chọn thay thế và danh tính nguồn phát.
- Giải quyết xung đột bằng một giao dịch không làm mất cấu hình cũ khi bị từ chối.
- Ngăn nút đang giữ gây hành động ngoài ý muốn sau khi đổi phím, đổi màn hình hoặc lấy lại focus.
- Thiết kế đường vào cài đặt, hủy, khôi phục và lời nhắc dựa trên cấu hình hiện tại.
- Phân biệt kiểm thử thuật toán với bằng chứng trên thiết bị thật và đánh giá tự nguyện cùng người chơi.

## 1. Đổi được phím chưa có nghĩa là điều khiển được trò chơi

Một trò chơi chăm vườn có thể không yêu cầu phản xạ nhanh, nhưng vẫn loại người chơi ra ngoài chỉ bằng một chi tiết nhỏ: nút mở cài đặt nằm trong menu chỉ mở được bằng một nút họ không thể dùng. Thêm màn hình “Đổi phím” sau chướng ngại đó không giải quyết được vấn đề. Người chơi cần đi được cả hành trình: khởi động, mở tùy chọn, chọn hành động, gán đầu vào, hiểu thay đổi, thử, quay lại và phục hồi nếu cách gán không phù hợp.

Bài này xây dựng nền tảng cho hành trình ấy. Mục tiêu không phải đo khả năng vận động của người chơi, cũng không gán một kiểu điều khiển cố định cho một nhóm người. Cùng một người có thể muốn đổi tay, đổi thiết bị, giảm mỏi hoặc chơi theo cách khác vào các thời điểm khác nhau. Cấu hình phải là quyền chủ động của người chơi, không phải một bài kiểm tra để được mở trò chơi.

Trong phạm vi mô-đun phát triển trò chơi cơ bản, ta quan tâm đến kiến trúc đầu vào, luật xử lý, giao diện và kiểm thử. Chương trình minh họa là mô hình JavaScript độc lập cho một vườn ảo, không điều khiển thiết bị vật lý. Nó giúp kiểm tra giao dịch đổi phím và trạng thái hành động, không chứng minh một trò chơi đã tiếp cận được với mọi người.

Kiến thức đầu vào là mảng, tập hợp, đối tượng dữ liệu, trạng thái và vòng lặp cập nhật. Chưa cần engine cụ thể. Khi tích hợp vào engine, phải kiểm tra phiên bản API và chính sách nền tảng của bản dựng đích.

Xbox XAG 107 nhấn mạnh quyền chọn cơ chế đầu vào, remapping trong trò chơi và phương án ít đòi hỏi hơn cho các thao tác phức tạp. Đó là định hướng thiết kế, không phải chứng nhận cho mã mẫu bên dưới. Các quyết định cụ thể về giao dịch, token và hàng rào tái kích hoạt là mô hình tự xây dựng của bài. [XAG 107: Input](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input).

## 2. Bắt đầu bằng hành động, không bắt đầu bằng tên nút

Giả sử mã chăm cây kiểm tra trực tiếp phím E. Đổi phím ở một nơi rồi quên sửa tutorial, lời nhắc cạnh chậu cây hoặc nhánh tương tác khác là điều rất dễ xảy ra. Ta thay câu hỏi “phím E có được nhấn không?” bằng “hành động chăm cây vừa được yêu cầu không?”.

Một **action** là ý định có nghĩa: đi trái, đi phải, chăm cây, mở tùy chọn. **Binding** là quan hệ từ một đầu vào đến action trong một ngữ cảnh. **Nguồn đầu vào** là một lần hiện diện cụ thể của thiết bị hoặc phần điều khiển, chẳng hạn nút dưới của tay cầm đang kết nối. **Luật gameplay** quyết định yêu cầu đó có thực hiện được không.

Bốn thứ này không đồng nhất:

| Lớp | Ví dụ trong vườn ảo | Điều không nên chứa |
|---|---|---|
| Thiết bị và adapter | Nút dưới của tay cầm số phiên 7 đang giữ | Quy tắc chậu cây đã đủ nước |
| Cấu hình binding | Nút vị trí dưới gắn với “Chăm cây” trong gameplay | Điểm thưởng hoặc thời gian cây lớn |
| Trạng thái action | “Chăm cây” có cạnh nhấn mới tại mẫu 42 | Tên glyph cố định của một hãng |
| Luật trò chơi | Kiểm tra chậu hợp lệ rồi xác nhận chăm cây | Đọc trực tiếp mã phím vật lý |

Nhờ đó, bàn phím, tay cầm và nút cảm ứng có thể cùng yêu cầu một hành động. Trò chơi vẫn phải xác nhận điều kiện thực hiện. Đổi đầu vào không có nghĩa là bỏ qua quy tắc tương tác.

### 2.1. Action không nhất thiết là một thao tác cơ thể

“Giữ nút chuột trong khi rê đến chậu rồi thả” là một chuỗi thao tác, chưa phải tên action tốt. “Chọn chậu” và “Chăm chậu đã chọn” mô tả mục đích rõ hơn. Từ mục đích ấy có thể thiết kế:

- Bấm/chạm trực tiếp một chậu rồi chọn “Chăm”.
- Di chuyển focus giữa các chậu bằng nút trước/sau, sau đó xác nhận.
- Chọn chậu gần nhất theo quy tắc dễ hiểu rồi dùng một nút chăm cây.
- Cung cấp chế độ lượt cho một thử thách vốn có giới hạn thời gian, nếu thiết kế trò chơi cho phép.

Đây là các phương án thiết kế, không phải quy luật mọi trò chơi phải dùng. Quan trọng là phương án thay thế hoàn thành được mục đích tương ứng và không bị chặn ở bước tiếp theo.

Một thiết bị hỗ trợ có thể phát đầu vào trông giống bàn phím hoặc tay cầm. Không suy luận nhu cầu của người chơi từ tên thiết bị. Cho họ xem, thử và chọn cách phù hợp. Không cần yêu cầu họ khai báo chẩn đoán hoặc lý do cá nhân để được bật một tùy chọn.

### 2.2. Ngữ cảnh là một hợp đồng loại trừ

Trong mô hình bài này, “game” và “ui” không nhận input đồng thời. Một nút có thể là “Chăm cây” ở game và “Chọn” ở UI mà không xung đột. Nhưng nếu một overlay vừa chuyển focus vừa để thế giới nhận cùng cạnh nhấn, giả định loại trừ đã bị phá vỡ.

Vì vậy, mô tả binding phải đi cùng cơ chế sở hữu input:

1. Lớp điều phối quyết định ngữ cảnh đang sở hữu input.
2. UI modal hoặc màn hình bắt phím tiêu thụ input của nó.
3. Mã gameplay chỉ nhận action hợp lệ cho ngữ cảnh game.
4. Khi đổi ngữ cảnh, action cũ kết thúc và input đang giữ phải được nhả trước khi dùng lại.

Không dựa vào thứ tự ngẫu nhiên giữa các node để hy vọng UI chạy trước nhân vật. Nếu engine vẫn cho phép polling trạng thái toàn cục trong một nhánh khác, nhánh đó cũng phải được khóa bằng ngữ cảnh. Chỉ chặn một callback sự kiện không bảo đảm chặn mọi truy vấn input.

Trong Godot, action và InputMap hỗ trợ tách mã hành vi khỏi sự kiện vật lý; luồng sự kiện cho phép GUI xử lý trước các nhánh “unhandled”. Khi dùng polling song song, cần kiểm soát ngữ cảnh của chính mã ứng dụng. [Godot: Using InputEvent](https://docs.godotengine.org/en/stable/tutorials/inputs/inputevent.html).

## 3. Hợp đồng dữ liệu: định danh ổn định, nhãn linh hoạt

Cấu hình mẫu chỉ lưu ba ý: phiên bản schema, action ID và danh sách token. Token như “K:KeyE” hoặc “P:South” là ký hiệu của bài, không phải một chuẩn phần cứng dùng chung cho mọi nền tảng.

- “K:” là các vị trí phím bàn phím được adapter hỗ trợ.
- “P:” là vị trí điều khiển đã được adapter tay cầm chuẩn hóa.
- “V:” là nút ảo do lớp cảm ứng hoặc giao diện phát ra.
- Danh tính phiên kết nối thiết bị không được lưu vào hồ sơ binding.
- Tên action ID không dịch; nhãn action và nhãn input có thể dịch.

Mô hình giới hạn mỗi action có một hoặc hai binding để có thể đọc và kiểm thử toàn bộ. Đây không phải giới hạn được khuyến nghị cho sản phẩm. Một sản phẩm có thể cần nhiều hơn hai, nhiều hồ sơ và bảng điều khiển riêng cho từng loại thiết bị.

### 3.1. Vị trí phím và ký tự nhập là hai nhu cầu khác nhau

Trong Web, KeyboardEvent.code mô tả vị trí phím, khác với ký tự phụ thuộc bố cục bàn phím. Lưu “KeyA” không cho phép ta khẳng định phím đó luôn được in chữ A trên bàn phím người chơi. Trò chơi cần chính sách rõ ràng cho điều khiển không gian và nhập văn bản. [W3C: KeyboardEvent code Values](https://www.w3.org/TR/uievents-code/).

Trong mô hình, nhãn “Vị trí phím A” là nhãn chẩn đoán, cố ý không giả làm nhãn địa phương hóa hoàn chỉnh. Adapter sản phẩm nên dùng tên hiển thị phù hợp với hệ điều hành, bố cục và thông tin sẵn có; khi không biết, đưa ra nhãn trung thực thay vì đoán. Ô nhập tên người chơi phải nhận văn bản qua cơ chế nhập văn bản của nền tảng, không chuyển chuỗi action di chuyển thành ký tự.

Đối với tay cầm, “nút dưới” là một vị trí logic của mô hình. Không tự coi nhãn A, B, X hoặc dấu hình của các hệ tay cầm là hoán đổi được. Trên Web, chỉ áp dụng cách diễn giải layout chuẩn khi thông tin mapping phù hợp; nếu không, cần nhãn chung, cấu hình hoặc quy trình hiệu chỉnh đã kiểm tra. [W3C Gamepad](https://www.w3.org/TR/gamepad/) là tài liệu đang phát triển và mô tả sự phân biệt giữa dữ liệu nút/trục và mapping.

### 3.2. Cấu hình, khả năng dùng và việc đang kết nối

Ba câu hỏi khác nhau cần ba phép kiểm tra:

| Câu hỏi | Ví dụ | Cách xử lý |
|---|---|---|
| Hồ sơ có cấu trúc hợp lệ không? | “Chăm cây” còn ít nhất một binding? | Schema và validator |
| Với tập đầu vào người chơi đang sử dụng, có đường đến action không? | Chỉ dùng bàn phím nhưng “Chăm cây” chỉ còn nút ảo | Kiểm tra độ phủ và xác nhận lựa chọn |
| Phần cứng/adapter hiện tại có thực sự gửi được đầu vào ấy không? | Tay cầm đã rút hoặc thiết bị không có nút đó | Theo dõi khả dụng và thử trên bản dựng |

Hồ sơ không được mất chỉ vì tay cầm đang rút. Có thể tải hồ sơ, đánh dấu binding tạm không khả dụng, giữ đường sửa và khôi phục bằng thiết bị còn hoạt động. Ngược lại, một file “đọc thành công” không đủ để kết luận người chơi thao tác được.

Hàm missingActions trong mã chỉ trả danh sách action không có token thuộc tập đã đưa vào. Nó không biết người chơi có thể nhấn được một nút hay không, cũng không chứng minh focus menu đến được mọi mục. Vì thế đầu ra là chẩn đoán kỹ thuật, không phải đánh giá khả năng của con người.

### 3.3. Hồ sơ lưu và trạng thái chạy không dùng chung đối tượng có thể sửa

Cấu hình được clone và đóng băng sau khi kiểm tra. Màn hình remap sửa một bản nháp riêng. Gameplay đọc một snapshot đã chấp nhận. Không đưa mảng binding đang chạy trực tiếp vào widget rồi để widget splice tại chỗ.

Phiên bản “schema” quyết định cách hiểu dữ liệu trên đĩa. “revision” trong ví dụ chỉ xác định thế hệ cấu hình trong một phiên chạy. Không dùng revision ấy như phiên bản file toàn cầu, dấu thời gian hệ thống hoặc bằng chứng dữ liệu đã được lưu bền vững.

Nếu đổi action ID trong một bản cập nhật, cần migration có chủ đích. Không lặng lẽ coi toàn bộ hồ sơ cũ hỏng rồi xóa. Phần nhập hồ sơ trong ví dụ chỉ chấp nhận schema 1 và tập field chính xác; nó chưa triển khai migration.

## 4. Giao dịch đổi phím: nêu rõ điều gì sẽ đổi

Một giao diện tốt không chỉ báo “Trùng phím”. Nó trả lời được: trùng với hành động nào, trong ngữ cảnh nào, kết quả của từng lựa chọn là gì, và làm sao hủy.

Trong mô hình, mỗi token chỉ thuộc một action trong cùng ngữ cảnh. Đây là chính sách đơn giản và có thể kiểm tra. Nó không phải quy tắc cho mọi thể loại: sản phẩm có thể cho phép một nút vừa mở vừa đóng cùng một panel hoặc dùng theo tầng. Khi cho phép đa nghĩa, phải mô tả rõ ưu tiên, điều kiện và phản hồi thay vì bỏ mọi kiểm tra.

### 4.1. Hai lựa chọn có thể giải thích

Khi người chơi muốn chuyển “Chăm cây” từ E sang vị trí A, A đang dùng cho “Đi trái”:

- **Giữ nguyên:** Không đổi gì; bản nháp vẫn giống cấu hình trước yêu cầu.
- **Đổi chỗ:** “Chăm cây” dùng A, “Đi trái” nhận E; các binding tay cầm không đổi.

Mô hình không có nút “Cứ ghi đè” tự gỡ A khỏi “Đi trái”. Cách đó có thể khiến một action không còn đường điều khiển trên thiết bị người chơi đang dùng. Nếu sản phẩm cho phép gỡ, phải kiểm tra hành động bắt buộc và có đường sửa khả dụng trước khi áp dụng.

Đổi chỗ chỉ định nghĩa được khi ô đang sửa đã có token cũ. Nếu thêm một binding mới vào ô trống mà token muốn thêm đang thuộc action khác, không có token cũ để chuyển ngược lại. Mã trả “swap-needs-old”, không bịa ra một cấu hình thay thế.

### 4.2. Không làm mất thay đổi của cửa sổ khác

Màn hình remap mở ở revision 7 nhưng cấu hình đã được một màn hình/hồ sơ khác đổi lên revision 8. Áp dụng bản nháp cũ sẽ ghi đè thay đổi mới nếu không kiểm tra.

Quy trình trong bài là:

1. Ghi nhớ revision khi tạo bản nháp.
2. Thực hiện các đề xuất trên bản nháp, không sửa store.
3. Khi chọn Áp dụng, so revision mong đợi với revision hiện tại.
4. Nếu khác, giữ snapshot hiện tại và yêu cầu người chơi xem lại bản nháp.
5. Nếu khớp, kiểm tra toàn bộ candidate rồi thay snapshot một lần.
6. Cập nhật lời nhắc và kích hoạt hàng rào nhả đầu vào.

Một phản hồi “stale-draft” không có nghĩa là người chơi nhập sai. Giao diện nên nói “Cấu hình đã thay đổi ở nơi khác; hãy tải lại hoặc xem lại thay đổi”, đồng thời cho phép hủy mà không phá bản đang dùng.

### 4.3. Áp dụng khác với lưu bền vững

Nút Áp dụng thay cấu hình đang chạy. Một tác vụ lưu có thể hoàn thành sau đó hoặc thất bại. Vì vậy, giao diện không được hiện “Đã lưu” chỉ vì cấu hình đã áp dụng trong RAM.

Ví dụ tách revision đang chạy và savedRevision. Một thông báo lưu thành công cho revision cũ không được xóa cờ “chưa lưu” của revision mới. Mã chỉ mô phỏng việc nhận xác nhận lưu, không ghi file, không kiểm tra đồng bộ cloud và không có bảo đảm chống mất điện. Adapter lưu thật phải định nghĩa thứ tự ghi, lỗi, phiên bản file, phục hồi và quyền truy cập phù hợp nền tảng.

Mục đích của “khôi phục mặc định” là tạo một candidate rõ ràng để áp dụng, không xóa mọi dữ liệu mà không hỏi. Cho người chơi xem phạm vi reset: chỉ action đang chọn, nhóm thiết bị hiện tại hay toàn bộ hồ sơ. Không gộp reset phím với reset ngôn ngữ, phụ đề hoặc các tùy chọn khác.

## 5. Bắt đầu vào mới mà không bắt nhầm thao tác mở hộp

Người chơi dùng Enter để chọn “Đổi Chăm cây”. Nếu trình bắt phím nhận luôn Enter đang giữ, cấu hình sẽ đổi trước khi người chơi định làm gì. Trục tay cầm trôi nhẹ cũng có thể chiếm ô ngay khi mở.

Bộ bắt input cần một vòng đời riêng:

- Mở ở trạng thái chờ mọi đầu vào đang hoạt động trở về trung tính.
- Thông báo rõ “Nhả đầu vào đang giữ”.
- Khi đã trung tính, chuyển sang sẵn sàng.
- Một đầu vào mới hợp lệ tạo candidate, chưa tự áp dụng cả hồ sơ.
- Nhiều đầu vào cùng lúc không được chọn theo thứ tự duyệt mảng.
- Hủy hoặc mất focus kết thúc phiên bắt mà không đổi cấu hình.

Mô hình Capture dùng tập token đang hoạt động, đã qua adapter. Nó không tự đọc bàn phím hoặc xử lý độ nhiễu analog. Khi có nhiều token lúc đang sẵn sàng, nó báo “ambiguous” rồi trở lại chờ trung tính. Sau khi đã tạo candidate, trạng thái “done” giữ nguyên cho đến khi bộ điều phối đóng hộp.

Không cần một thời hạn bắt input ngắn, bắt buộc. Có thể cho người chơi tự hủy. Nếu sản phẩm cần timeout vì một ràng buộc cụ thể, thông báo, cho điều chỉnh phù hợp và không biến timeout thành cách duy nhất thoát hộp.

### 5.1. Cho phép gán cả phím thường dùng để hủy

Không thể vừa nói “đổi mọi phím” vừa âm thầm dành Escape cho một đường cứng không được đổi. Trong mô hình, Escape có thể được gán cho action khác qua đổi chỗ.

Điều đó đòi hỏi một thiết kế phục hồi độc lập với candidate chưa chấp nhận. Ví dụ giao diện có một nút Hủy và một nút Khôi phục trong thứ tự focus; adapter/phương án điều hướng đã hoạt động vẫn dùng được để đến chúng. Một đường hỗ trợ khởi động lại hồ sơ ở lần mở trò chơi sau cũng cần dễ tìm, không yêu cầu tổ hợp nhiều nút hoặc một thiết bị thứ hai chưa chắc có.

Capture.cancel là lệnh của bộ điều phối UI, không phải một token bí mật được gán cứng trong hồ sơ. Tích hợp thực tế phải chứng minh người chơi dùng phương án được hỗ trợ có thể thực hiện lệnh đó. Một phương thức tồn tại trong code không tự biến nó thành nút tiếp cận được.

### 5.2. Không gán cử chỉ phức tạp vào ô “một nút” một cách mơ hồ

Trong bài, capture chỉ nhận một token digital đã chuẩn hóa. Nó không nhận chord Ctrl+E, hai nút đồng thời, chuỗi nhanh hoặc cử chỉ đa điểm. Sản phẩm có thể hỗ trợ những loại ấy, nhưng phải khai báo schema khác và giữ phương án đơn giản thay thế.

Đặc biệt, không ghi nhận phím modifier đang giữ rồi bỏ qua khi thả chỉ vì hệ thống so khớp không chính xác. Nhấn và thả phải tuân theo cùng một chính sách nhận diện binding. Tính năng tổ hợp phím cần thử riêng với bố cục bàn phím và thiết bị hỗ trợ dự kiến.

## 6. Từ trạng thái nguồn đến cạnh action

Một action có hai binding. Khi người chơi giữ cả E và nút tay cầm, rồi nhả E, “Chăm cây” vẫn đang giữ bởi nguồn còn lại. Nếu đặt held=false trên mọi sự kiện key-up, hệ thống sẽ thả action quá sớm.

Mô hình tính lại held từ snapshot đầy đủ:

- held: có ít nhất một nguồn hợp lệ, không bị chặn, đang kích hoạt binding của action.
- pressed: action đang held nhưng mẫu trước chưa held.
- released: mẫu trước held nhưng mẫu này không held.
- Nhiều nguồn cùng giữ không tạo nhiều cạnh pressed.
- Nhả một nguồn trong khi nguồn khác còn giữ không tạo released.

Đối với hành động một lần như chăm cây, gameplay thường quan tâm cạnh pressed. Nếu dùng held để cộng điểm mỗi tick, đổi phím không phải lỗi gốc; lỗi là hợp đồng hành động. Adapter đã chuẩn hóa không được phát cạnh nhấn lặp theo tốc độ lặp phím của hệ điều hành.

### 6.1. Hàng rào nhả để kích hoạt lại

Khi profile, focus, ngữ cảnh hoặc phiên thiết bị đổi, trạng thái vật lý hiện tại không phải một ý định mới. Vì thế runtime trong bài:

1. Chặn tất cả source ID đang down tại ranh giới.
2. Kết thúc action cũ nếu không còn nguồn hợp lệ.
3. Bỏ chặn một source khi quan sát nó không còn down trong snapshot đầy đủ.
4. Chỉ nguồn được nhấn sau khi nhả mới có thể tạo action trong cấu hình mới.

Sau khi áp dụng hồ sơ, không chỉ xóa pressed rồi giữ held theo phím mới. Cách đó vẫn có thể khiến robot tự chạy ngay vì một nút người chơi đang giữ trong menu. “Nhả để kích hoạt lại” làm hành vi có thể giải thích, và cần được hiển thị khi người chơi tưởng nút mới chưa hoạt động.

Source ID thuộc phiên hiện tại phải ổn định. Hai thiết bị cùng có một nút chuẩn hóa P:South vẫn là hai source khác nhau. Nếu tay cầm rút rồi cắm lại, adapter đổi session hoặc generation phù hợp, không tái sử dụng một nguồn cũ đang bị chặn mà không thông báo vòng đời.

### 6.2. Snapshot và thứ tự

ActionRuntime nhận snapshot đầy đủ, không nhận một phần delta tự suy đoán. Nguồn không xuất hiện được hiểu là không down trong mẫu đó. Nếu adapter bỏ một nguồn còn giữ chỉ vì chưa có sự kiện mới, runtime sẽ hiểu là đã nhả; đó là vi phạm hợp đồng adapter.

seq là số nguyên an toàn tăng nghiêm ngặt trong một runtime. Nó không phải thời gian thực. Hai mẫu cùng seq bị từ chối. Mẫu có token không biết, ID nguồn trùng hoặc kiểu down không phải boolean bị từ chối trước khi runtime thay đổi trạng thái.

Với vòng đời mới, tạo runtime mới hoặc thực hiện giao thức reset rõ ràng. Không đưa seq về 0 trên một runtime cũ. Với callback bất đồng bộ, phải lọc đúng phiên view hoặc phiên thiết bị trước khi gọi runtime; module nhỏ này không cài một hệ thống xử lý sự kiện phân tán.

## 7. Phương án thay thế cho analog và thao tác đồng thời

Đổi nút giúp nhiều người chơi nhưng không thay thế việc giảm yêu cầu chính xác, giữ lâu hoặc phối hợp nhiều bộ phận. Cần kiểm tra cơ chế, không chỉ kiểm tra bảng phím.

### 7.1. Digital thay cho analog không nhất thiết kém chức năng

Vườn mẫu chỉ di chuyển ngang. Hai action digital đi trái/đi phải có thể tạo vận tốc:

**v = (phải − trái) × tốc độ tối đa**

Trong đó trái/phải là 0 hoặc 1. Chính sách bài chọn khi cả hai cùng giữ thì v=0. Đây là một lựa chọn trung tính dễ dự đoán; nếu chọn “đầu vào sau thắng”, cần timestamp/order rõ ràng và thử trường hợp thả một bên.

Với tốc độ tối đa 4 đơn vị thế giới mỗi giây, chỉ giữ phải tạo 4, chỉ giữ trái tạo −4. Không giảm tốc độ tối đa chỉ vì đầu vào là digital. Nếu cần đi chậm để đặt chậu chính xác, cung cấp một action/chế độ tốc độ dễ chọn hoặc các bước di chuyển thay vì bắt buộc một mức nghiêng rất nhỏ của stick.

Đối với vector hai chiều, phải quyết định chuẩn hóa đường chéo, gia tốc và va chạm. Hàm một chiều của bài không chứng minh điều khiển 2D, camera hoặc mọi tương tác tương đương. Dùng chung action là điều kiện kiến trúc thuận lợi, không phải bằng chứng hoàn thành thiết kế.

### 7.2. Chuyển trục thành digital cần hai ngưỡng

Khi trục analog được dùng như một nút điều hướng, ngưỡng nhấn 0,60 và ngưỡng nhả 0,40 tạo hysteresis. Từ trung tính, 0,59 chưa nhấn, 0,60 nhấn; sau đó 0,55 vẫn giữ, đến 0,40 thì nhả. Các con số là dữ kiện bài tập, không phải ngưỡng phù hợp cho mọi thiết bị/người chơi.

Hàm schmittPositive chỉ xét hướng dương của một trục trong miền −1 đến 1. Hướng âm có thể dùng giá trị đối dấu qua một trạng thái riêng. Không dùng trực tiếp bộ chuyển này cho véc-tơ stick tròn hoặc coi nó là bộ lọc deadzone hai chiều hoàn chỉnh.

Godot có các phương thức tách axis/vector/action và cấu hình deadzone. Cách tạo cạnh lặp cho menu không nên phụ thuộc vào keyboard echo vì tay cầm có hành vi lặp khác. Bài chỉ dùng bộ chuyển ngưỡng tự xây dựng để kiểm tra logic. [Godot: Controllers, gamepads, and joysticks](https://docs.godotengine.org/en/stable/tutorials/inputs/controllers_gamepads_joysticks.html).

### 7.3. Hai công tắc: di chuyển lựa chọn rồi xác nhận

Một menu tuyến tính có thể vận hành bằng hai xung độc lập: “mục sau” và “chọn mục”. TwoSwitchMenu minh họa cách đó; không yêu cầu bấm hai công tắc cùng lúc, không yêu cầu giữ. Một mục “Quay lại” phải nằm trong danh sách nếu đó là đường thoát. Nút reset có thể đi đến bằng các xung tuần tự.

Tuy nhiên, lớp đó chỉ là một mô hình chọn mục. Nó chưa hiện vòng focus, chưa đọc tên mục và chưa kết nối thiết bị. Nếu cần chỉ một công tắc với quét tự động, phải thêm lịch quét theo thời gian có thể điều chỉnh, dừng/tiếp tục, phản hồi tiêu điểm và ngưỡng chống kích hoạt ngoài ý muốn. Không được quảng cáo TwoSwitchMenu là phương án một công tắc đã hoàn chỉnh.

Tương tự, một menu hai công tắc không tự làm gameplay liên tục tiếp cận được. Vườn có thể thêm chế độ chọn chậu theo lượt, dừng thời gian trong lúc chọn và hành động chăm cây độc lập. Những thay đổi đó thuộc thiết kế luật chơi; phải thử đầy đủ từ khởi động đến kết thúc một nhiệm vụ.

### 7.4. Không thay rào cản này bằng rào cản khác

Cảm ứng không tự dễ hơn bàn phím. Một nút ảo quá nhỏ, cần nhấn giữ hoặc chỉ dùng khi kéo chính xác vẫn có thể tạo rào cản. Điều khiển giọng nói hoặc chuyển động cũng không phải phương án thay thế phổ quát. Cho phép lựa chọn song song, không ép người chơi dùng chúng để mở khóa một action.

XAG 112 đặt đường đến cài đặt tiếp cận và điều hướng nhất quán vào toàn bộ trải nghiệm. Trong vườn mẫu, điều này được cụ thể hóa bằng một màn hình cài đặt có thứ tự mục ổn định, lựa chọn Hủy/Khôi phục rõ ràng và đường điều hướng digital kiểm tra từ lần mở đầu tiên. [XAG 112: UI navigation](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-112-ui-navigation).

## 8. Ví dụ hoàn chỉnh: đổi “Chăm cây” mà không làm robot tự chạy

Ta có một vườn ảo một chiều. Robot đi ngang để chọn vị trí; action “Chăm cây” gửi một yêu cầu tương tác, không tự cộng điểm. Mở tùy chọn tạm chuyển chủ sở hữu input từ game sang ui. Đây là trò chơi giả lập phục vụ học tập, không điều khiển máy móc ngoài đời.

### 8.1. Dữ kiện và kết quả mong muốn

Cấu hình mặc định gồm tám action, mỗi action có hai binding:

| Action ID | Ngữ cảnh | Binding thứ nhất | Binding thứ hai |
|---|---|---|---|
| moveLeft | game | K:KeyA | P:Left |
| moveRight | game | K:KeyD | P:Right |
| interact | game | K:KeyE | P:South |
| menu | game | K:Escape | P:Start |
| previous | ui | K:ArrowLeft | P:Left |
| next | ui | K:ArrowRight | P:Right |
| accept | ui | K:Enter | P:South |
| back | ui | K:Escape | P:East |

Người chơi muốn dùng vị trí A cho “Chăm cây”. Họ chọn ô thứ nhất của interact, nhả đầu vào dùng để mở hộp, rồi nhấn vị trí A. Hệ thống cần:

1. Cho biết A đang dùng bởi “Đi trái” trong gameplay.
2. Không thay hồ sơ nếu người chơi giữ nguyên hoặc hủy.
3. Khi đồng ý đổi chỗ, cho interact nhận A và moveLeft nhận E.
4. Không đổi binding tay cầm, không đổi các action trong ui.
5. Áp dụng snapshot mới ở revision kế tiếp.
6. Cập nhật lời nhắc bằng nhãn của snapshot đó.
7. Không tạo cạnh gameplay từ đầu vào còn giữ trong lúc áp dụng.
8. Chỉ báo lưu thành công khi tác vụ lưu đúng revision được xác nhận.

Đầu ra cụ thể của đề xuất đổi chỗ là:

- moveLeft: K:KeyE và P:Left.
- interact: K:KeyA và P:South.
- Các action khác giữ nguyên.
- Hồ sơ trước đó không bị sửa tại chỗ.

### 8.2. Vì sao ca này dùng những quyết định ấy?

**Tách đề xuất khỏi áp dụng.** Khi conflict hiện lên, người chơi chưa đồng ý với việc đổi “Đi trái”. Bản nháp cho phép trình bày cả hai thay đổi rồi nhận một quyết định rõ ràng. Không có giai đoạn giữa mà gameplay đã thấy A mới nhưng giao diện vẫn hỏi người chơi muốn làm gì.

**Giữ hai nhóm ngữ cảnh loại trừ.** P:South dùng cho interact và accept. Nếu trình bắt remap hoặc UI modal không chặn gameplay, cùng một nút có thể vừa xác nhận vừa chăm cây. Mô hình buộc bộ điều phối chọn đúng context, chứ không “sửa” lỗi đó bằng cách cấm dùng chung mọi nút trên toàn trò chơi.

**Gộp trạng thái theo action.** Người chơi có thể chuyển từ bàn phím sang tay cầm mà chưa nhả nút cũ. Action vẫn held, nhưng không phát cạnh pressed thứ hai. Điều này tránh việc “thêm một nguồn” bị hiểu thành “làm thêm một lần”.

**Hàng rào tại ranh giới.** Nếu một đầu vào đang down lúc cấu hình đổi, runtime chờ nguồn đó trung tính. Đây là chính sách có chủ đích để tránh carry-over, không phải mất input ngẫu nhiên. Nên có phản hồi trong vùng thử điều khiển khi đang chờ nhả.

**Cờ chưa lưu riêng biệt.** Khi lưu thất bại, người chơi vẫn có cấu hình trong phiên đang chạy và biết nó chưa được lưu. Một callback cũ không được làm biến mất cảnh báo của thay đổi mới.

**Phục hồi không dùng candidate chưa xác nhận.** Hộp đang bắt nút phải có đường hủy riêng của UI. Reset tạo bản nháp mặc định có thể xem lại. Nếu cách điều hướng đang dùng không đến được các nút ấy, thiết kế chưa hoàn thành dù các hàm trong chương trình đều tồn tại.

### 8.3. Các nhánh không thuận lợi

- **Hai đầu vào đến cùng lúc:** Không lấy phần tử đầu tiên trong mảng; báo cần nhả rồi thử lại.
- **Mất focus khi bắt:** Hủy phiên bắt; không dùng sự kiện đến muộn làm candidate.
- **Bản nháp cũ:** Trả stale-draft; không ghi đè snapshot mới hơn.
- **Chọn token đã ở ô khác của cùng action:** Trả duplicate thay vì sinh hai bản sao.
- **Xóa binding cuối:** Từ chối với last-binding; giữ hồ sơ trước.
- **Thêm binding xung đột vào ô trống:** Không có “đổi chỗ” hợp lệ; yêu cầu lựa chọn khác.
- **Tay cầm bị rút:** Adapter đổi session/khả dụng; runtime kết thúc trạng thái cũ và không tự nhấn khi cắm lại.
- **Bàn phím không có token hoặc hệ điều hành chặn:** Hiện lý do không hỗ trợ trong bản dựng; giữ đường chọn khác, không ghi một binding giả.
- **Lưu thất bại:** Giữ dirty, cho thử lại hoặc hủy thay đổi theo một thao tác rõ ràng.
- **Cấu hình đúng schema nhưng thiếu đường bàn phím:** Hiện các action bị thiếu khi kiểm tra độ phủ; giữ đường sửa bằng phương án hiện có.

Mã bên dưới thực thi một phần của các nhánh ấy ở mức dữ liệu. Phát hiện thiết bị rút, key naming địa phương hóa, UI focus thực và thông báo cho người chơi là trách nhiệm adapter/giao diện, chưa được tự động hóa trong bài.

### 8.4. Luồng dữ liệu và các điểm có thể hủy

```mermaid
flowchart TD
    A["Nguồn đầu vào và phiên thiết bị"] --> B["Adapter tạo snapshot đầy đủ"]
    B --> C{"UI bắt input có sở hữu?"}
    C -- "Có" --> D["Chờ trung tính rồi nhận candidate"]
    D --> E{"Có xung đột?"}
    E -- "Có" --> F["Giữ nguyên hoặc xem đổi chỗ"]
    E -- "Không" --> G["Bản nháp đã kiểm tra"]
    F -- "Đồng ý" --> G
    F -- "Hủy" --> H["Giữ snapshot đang chạy"]
    G --> I{"Revision còn khớp?"}
    I -- "Không" --> H
    I -- "Có" --> J["Áp dụng snapshot và đổi lời nhắc"]
    C -- "Không" --> K["Runtime theo context hiện hành"]
    J --> K
    K --> L["Nhả để tái kích hoạt sau ranh giới"]
    L --> M["Tính held và cạnh action"]
    M --> N["Gameplay kiểm tra yêu cầu"]
    J --> O["Lưu riêng và báo đúng dirty"]
```

Nhánh giữ snapshot bao gồm hủy và bản nháp cũ. Nó không ngăn người chơi tiếp tục điều hướng hoặc khôi phục qua đường UI được hỗ trợ. Sơ đồ không thay thế máy trạng thái capture hay giao thức lưu; các điều kiện cụ thể vẫn nằm trong mã và hợp đồng.

## 9. Chương trình JavaScript độc lập và kiểm thử

Chép toàn bộ khối sau vào một tệp JavaScript và chạy bằng Node.js. Chương trình không cần thư viện ngoài, không truy cập file hoặc mạng và không phát input hệ điều hành.

Có năm phần chính:

1. Validator/profile planner tạo snapshot bất biến.
2. Store kiểm tra revision, nhận xác nhận lưu mô phỏng và sinh lời nhắc.
3. Runtime từ snapshot nguồn phát cạnh action, có hàng rào nhả.
4. Capture, trục digital/hysteresis và menu hai công tắc.
5. Kiểm thử ví dụ, kiểm thử hoán đổi toàn bộ tập token hữu hạn và 500 phiên runtime.

Đừng gắn bộ bắt sự kiện thật vào gameplay bằng cách gọi trực tiếp các hàm test. Cần một adapter có hợp đồng dữ liệu rõ ràng như phần tích hợp sau mã.

```javascript
"use strict";
let checks = 0;
function ok(v, label = "assertion") {
  checks++;
  if (!v) throw new Error(label);
}
function eq(a, b, label = "equality") {
  ok(JSON.stringify(a) === JSON.stringify(b), label);
}
function throws(f, label) {
  let raised = false;
  try { f(); } catch (_) { raised = true; }
  ok(raised, label);
}
const clone = x => JSON.parse(JSON.stringify(x));
function freeze(x) {
  if (x && typeof x === "object") {
    Object.values(x).forEach(freeze);
    Object.freeze(x);
  }
  return x;
}
const ACTIONS = freeze({
  moveLeft: { context: "game", label: "Đi trái" },
  moveRight: { context: "game", label: "Đi phải" },
  interact: { context: "game", label: "Chăm cây" },
  menu: { context: "game", label: "Mở tùy chọn" },
  previous: { context: "ui", label: "Mục trước" },
  next: { context: "ui", label: "Mục sau" },
  accept: { context: "ui", label: "Chọn" },
  back: { context: "ui", label: "Quay lại" }
});
const TOKENS = freeze({
  "K:KeyA": "Vị trí phím A",
  "K:KeyD": "Vị trí phím D",
  "K:KeyE": "Vị trí phím E",
  "K:KeyJ": "Vị trí phím J",
  "K:KeyL": "Vị trí phím L",
  "K:KeyF": "Vị trí phím F",
  "K:ArrowLeft": "Mũi tên trái",
  "K:ArrowRight": "Mũi tên phải",
  "K:Enter": "Enter",
  "K:Escape": "Escape",
  "K:Space": "Space",
  "P:Left": "Nút hướng trái",
  "P:Right": "Nút hướng phải",
  "P:South": "Nút vị trí dưới",
  "P:East": "Nút vị trí phải",
  "P:Start": "Nút menu",
  "V:Left": "Nút trái trên màn hình",
  "V:Right": "Nút phải trên màn hình",
  "V:Use": "Nút chăm cây trên màn hình",
  "V:Menu": "Nút tùy chọn trên màn hình"
});
const DEFAULTS = freeze({
  schema: 1,
  bindings: {
    moveLeft: ["K:KeyA", "P:Left"],
    moveRight: ["K:KeyD", "P:Right"],
    interact: ["K:KeyE", "P:South"],
    menu: ["K:Escape", "P:Start"],
    previous: ["K:ArrowLeft", "P:Left"],
    next: ["K:ArrowRight", "P:Right"],
    accept: ["K:Enter", "P:South"],
    back: ["K:Escape", "P:East"]
  }
});
function exactKeys(obj, expected) {
  return obj !== null && typeof obj === "object" && !Array.isArray(obj) &&
    JSON.stringify(Object.keys(obj).sort()) ===
      JSON.stringify([...expected].sort());
}
function validateProfile(raw) {
  if (!exactKeys(raw, ["schema", "bindings"]) || raw.schema !== 1)
    throw new Error("schema");
  if (!exactKeys(raw.bindings, Object.keys(ACTIONS)))
    throw new Error("actions");
  const owners = new Map();
  for (const [action, spec] of Object.entries(ACTIONS)) {
    const list = raw.bindings[action];
    if (!Array.isArray(list) || list.length < 1 || list.length > 2)
      throw new Error("binding-count:" + action);
    for (const token of list) {
      if (typeof token !== "string" || !Object.hasOwn(TOKENS, token))
        throw new Error("token:" + action);
      const key = spec.context + "/" + token;
      if (owners.has(key)) throw new Error("conflict:" + key);
      owners.set(key, action);
    }
  }
  return freeze(clone(raw));
}
function rebind(raw, action, slot, token, policy = "reject") {
  const before = validateProfile(raw);
  if (!Object.hasOwn(ACTIONS, action) ||
      !Number.isInteger(slot) || slot < 0 ||
      slot > before.bindings[action].length ||
      slot > 1 || typeof token !== "string" || !Object.hasOwn(TOKENS, token) ||
      !["reject", "swap"].includes(policy))
    return { ok: false, reason: "request" };
  const list = before.bindings[action];
  const old = list[slot];
  if (old === token) return { ok: true, profile: before, changed: false };
  if (list.includes(token)) return { ok: false, reason: "duplicate" };
  const context = ACTIONS[action].context;
  let conflict = null;
  for (const [other, controls] of Object.entries(before.bindings)) {
    if (other !== action && ACTIONS[other].context === context) {
      const index = controls.indexOf(token);
      if (index >= 0) conflict = { action: other, slot: index };
    }
  }
  if (conflict && policy === "reject")
    return { ok: false, reason: "conflict", conflict };
  if (conflict && old === undefined)
    return { ok: false, reason: "swap-needs-old", conflict };
  const draft = clone(before);
  draft.bindings[action][slot] = token;
  if (conflict)
    draft.bindings[conflict.action][conflict.slot] = old;
  try {
    return {
      ok: true, profile: validateProfile(draft),
      changed: true, conflict
    };
  } catch (e) {
    return { ok: false, reason: e.message };
  }
}
function removeBinding(raw, action, slot) {
  const before = validateProfile(raw);
  if (!Object.hasOwn(ACTIONS, action) ||
      !Number.isInteger(slot) || slot < 0 ||
      slot >= before.bindings[action].length)
    return { ok: false, reason: "request" };
  if (before.bindings[action].length === 1)
    return { ok: false, reason: "last-binding" };
  const draft = clone(before);
  draft.bindings[action].splice(slot, 1);
  return { ok: true, profile: validateProfile(draft) };
}
function missingActions(raw, usableTokens) {
  const profile = validateProfile(raw);
  if (!Array.isArray(usableTokens) ||
      usableTokens.some(t => typeof t !== "string" ||
        !Object.hasOwn(TOKENS, t)))
    throw new Error("usable-tokens");
  const usable = new Set(usableTokens);
  return Object.keys(ACTIONS).filter(action =>
    !profile.bindings[action].some(t => usable.has(t)));
}
class ProfileStore {
  constructor(raw = DEFAULTS) {
    this.profile = validateProfile(raw);
    this.revision = 1;
    this.savedRevision = 1;
  }
  apply(expectedRevision, raw) {
    if (expectedRevision !== this.revision)
      return { ok: false, reason: "stale-draft" };
    let next;
    try { next = validateProfile(raw); }
    catch (e) { return { ok: false, reason: e.message }; }
    if (JSON.stringify(next) === JSON.stringify(this.profile))
      return { ok: true, changed: false, revision: this.revision };
    if (this.revision >= Number.MAX_SAFE_INTEGER)
      return { ok: false, reason: "revision-limit" };
    this.profile = next;
    this.revision++;
    return { ok: true, changed: true, revision: this.revision };
  }
  acknowledgeSave(revision, succeeded) {
    if (succeeded !== true || revision !== this.revision)
      return false;
    this.savedRevision = revision;
    return true;
  }
  get dirty() { return this.savedRevision !== this.revision; }
  hint(action) {
    if (!Object.hasOwn(ACTIONS, action)) throw new Error("action");
    return this.profile.bindings[action].map(x => TOKENS[x]).join(" / ");
  }
}
function validateFrame(raw) {
  if (!exactKeys(raw, ["seq", "context", "session", "focused", "sources"]) ||
      !Number.isSafeInteger(raw.seq) || raw.seq < 0 ||
      !["game", "ui"].includes(raw.context) ||
      typeof raw.session !== "string" || raw.session.length < 1 ||
      typeof raw.focused !== "boolean" || !Array.isArray(raw.sources) ||
      raw.sources.length > 64)
    throw new Error("frame");
  const ids = new Set();
  for (const s of raw.sources) {
    if (!exactKeys(s, ["id", "token", "down"]) ||
        typeof s.id !== "string" || s.id.length < 1 || s.id.length > 80 ||
        ids.has(s.id) || typeof s.token !== "string" || !Object.hasOwn(TOKENS, s.token) ||
        typeof s.down !== "boolean")
      throw new Error("source");
    ids.add(s.id);
  }
  return clone(raw);
}
class ActionRuntime {
  constructor(store) {
    this.store = store;
    this.seq = -1;
    this.barrierKey = null;
    this.blocked = new Set();
    this.held = new Set();
  }
  sample(raw) {
    const f = validateFrame(raw); // Validate before mutating anything.
    if (f.seq <= this.seq) throw new Error("stale-frame");
    const key = JSON.stringify([
      f.context, f.session, f.focused, this.store.revision
    ]);
    const boundary = key !== this.barrierKey;
    const active = f.sources.filter(s => s.down);
    const nextBlocked = boundary
      ? new Set(active.map(s => s.id))
      : new Set(this.blocked);
    const activeIds = new Set(active.map(s => s.id));
    for (const id of nextBlocked)
      if (!activeIds.has(id)) nextBlocked.delete(id);
    const tokens = new Set(active
      .filter(s => !nextBlocked.has(s.id)).map(s => s.token));
    const held = new Set();
    if (f.focused) {
      for (const [action, spec] of Object.entries(ACTIONS))
        if (spec.context === f.context &&
            this.store.profile.bindings[action].some(t => tokens.has(t)))
          held.add(action);
    }
    const pressed = [...held].filter(a => !this.held.has(a));
    const released = [...this.held].filter(a => !held.has(a));
    this.seq = f.seq;
    this.barrierKey = key;
    this.blocked = nextBlocked;
    this.held = held;
    return {
      held: [...held], pressed, released,
      x: Number(held.has("moveRight")) - Number(held.has("moveLeft")),
      revision: this.store.revision
    };
  }
}
class Capture {
  constructor(initialSeq = -1) {
    this.seq = initialSeq;
    this.state = "neutral";
    this.candidate = null;
  }
  sample(seq, tokens, focused = true) {
    if (!Number.isSafeInteger(seq) || seq <= this.seq ||
        typeof focused !== "boolean" || !Array.isArray(tokens) ||
        tokens.length > 64 || new Set(tokens).size !== tokens.length ||
        tokens.some(t => typeof t !== "string" || !Object.hasOwn(TOKENS, t)))
      throw new Error("capture-sample");
    this.seq = seq;
    if (["done", "cancelled"].includes(this.state))
      return { state: this.state, candidate: this.candidate };
    if (!focused) {
      this.state = "cancelled";
      return { state: this.state, candidate: null };
    }
    if (this.state === "neutral") {
      if (tokens.length === 0) this.state = "armed";
      return { state: this.state, candidate: null };
    }
    if (tokens.length > 1) {
      this.state = "neutral";
      return { state: this.state, reason: "ambiguous", candidate: null };
    }
    if (tokens.length === 1) {
      this.candidate = tokens[0];
      this.state = "done";
    }
    return { state: this.state, candidate: this.candidate };
  }
  cancel() {
    this.state = "cancelled";
    this.candidate = null;
  }
}
function digitalAxis(left, right, maximumSpeed) {
  if (typeof left !== "boolean" || typeof right !== "boolean" ||
      !Number.isFinite(maximumSpeed) || maximumSpeed < 0)
    throw new Error("axis");
  return (Number(right) - Number(left)) * maximumSpeed;
}
function schmittPositive(value, wasDown, press = 0.6, release = 0.4) {
  if (!Number.isFinite(value) || value < -1 || value > 1 ||
      typeof wasDown !== "boolean" ||
      !Number.isFinite(press) || !Number.isFinite(release) ||
      release < 0 || press > 1 || release >= press)
    throw new Error("axis-threshold");
  return wasDown ? value > release : value >= press;
}
class TwoSwitchMenu {
  constructor(items) {
    if (!Array.isArray(items) || !items.length ||
        items.some(x => typeof x !== "string") ||
        new Set(items).size !== items.length)
      throw new Error("items");
    this.items = [...items];
    this.index = 0;
    this.seq = -1;
  }
  pulse(seq, command) {
    if (!Number.isSafeInteger(seq) || seq <= this.seq ||
        !["next", "choose"].includes(command))
      throw new Error("scan-command");
    this.seq = seq;
    if (command === "next")
      this.index = (this.index + 1) % this.items.length;
    return command === "choose"
      ? { chosen: this.items[this.index] }
      : { focus: this.items[this.index] };
  }
}
// ----- Executable example and tests -----
const initial = validateProfile(DEFAULTS);
const fingerprint = JSON.stringify(initial);
const rejected = rebind(initial, "interact", 0, "K:KeyA");
eq([rejected.ok, rejected.reason, rejected.conflict.action],
   [false, "conflict", "moveLeft"]);
eq(JSON.stringify(initial), fingerprint, "reject has no side effects");
const swapped = rebind(initial, "interact", 0, "K:KeyA", "swap");
ok(swapped.ok);
eq(swapped.profile.bindings.interact, ["K:KeyA", "P:South"]);
eq(swapped.profile.bindings.moveLeft, ["K:KeyE", "P:Left"]);
eq(initial.bindings.interact, ["K:KeyE", "P:South"]);
ok(Object.isFrozen(swapped.profile.bindings.interact));
const duplicate = rebind(initial, "interact", 0, "P:South");
eq(duplicate.reason, "duplicate");
const one = removeBinding(initial, "interact", 1);
ok(one.ok);
eq(removeBinding(one.profile, "interact", 0).reason, "last-binding");
eq(rebind(one.profile, "interact", 1, "K:KeyA", "swap").reason,
   "swap-needs-old");
ok(rebind(initial, "accept", 0, "K:KeyA").ok,
   "same control is allowed in another exclusive context");
ok(rebind(initial, "interact", 0, "K:Escape", "swap").ok,
   "Escape is not hard-reserved");
const keyboardTokens = Object.keys(TOKENS).filter(t => t.startsWith("K:"));
const padTokens = Object.keys(TOKENS).filter(t => t.startsWith("P:"));
eq(missingActions(initial, keyboardTokens), []);
eq(missingActions(initial, padTokens), []);
const touchUse = rebind(initial, "interact", 0, "V:Use");
ok(touchUse.ok);
eq(missingActions(touchUse.profile, keyboardTokens), ["interact"]);
const invalid = clone(initial);
invalid.bindings.interact = [];
throws(() => validateProfile(invalid), "required binding");
const extra = clone(initial);
extra.cheat = true;
throws(() => validateProfile(extra), "unknown root field");
const wrongSchema = clone(initial); wrongSchema.schema = 2;
throws(() => validateProfile(wrongSchema), "schema version");
const unknown = clone(initial); unknown.bindings.interact[0] = "K:NoSuchKey";
throws(() => validateProfile(unknown), "unsupported token");
const store = new ProfileStore();
ok(store.apply(1, swapped.profile).ok);
eq(store.revision, 2);
ok(store.dirty);
eq(store.apply(1, initial).reason, "stale-draft");
ok(!store.acknowledgeSave(2, false));
ok(store.dirty);
ok(store.acknowledgeSave(2, true));
ok(!store.dirty);
const third = rebind(store.profile, "interact", 0, "K:KeyF");
ok(third.ok);
ok(store.apply(2, third.profile).ok);
ok(!store.acknowledgeSave(2, true));
ok(store.dirty);
ok(store.hint("interact").includes("F"));
const runtime = new ActionRuntime(store);
let seq = 0;
function frame(tokens, context = "game", session = "devices-1",
               focused = true) {
  return {
    seq: seq++, context, session, focused,
    sources: tokens.map(token => ({ id: "source/" + token, token, down: true }))
  };
}
eq(runtime.sample(frame([])).pressed, []);
eq(runtime.sample(frame(["K:KeyF"])).pressed, ["interact"]);
eq(runtime.sample(frame(["K:KeyF"])).pressed, []);
eq(runtime.sample(frame(["K:KeyF", "P:South"])).pressed, []);
eq(runtime.sample(frame(["P:South"])).released, [],
   "releasing one alternative does not release the action");
eq(runtime.sample(frame([])).released, ["interact"]);
eq(runtime.sample(frame(["K:KeyF"])).pressed, ["interact"]);
ok(store.apply(store.revision, initial).ok);
const barrier = runtime.sample(frame(["K:KeyE"]));
eq(barrier.pressed, []);
eq(barrier.released, ["interact"]);
eq(runtime.sample(frame(["K:KeyE"])).held, []);
runtime.sample(frame([]));
eq(runtime.sample(frame(["K:KeyE"])).pressed, ["interact"]);
eq(runtime.sample(frame(["K:KeyE"], "ui")).pressed, []);
runtime.sample(frame([], "ui"));
eq(runtime.sample(frame(["K:Enter"], "ui")).pressed, ["accept"]);
eq(runtime.sample(frame(["K:Enter"], "ui", "devices-1", false)).held, []);
eq(runtime.sample(frame(["K:Enter"], "ui")).pressed, []);
runtime.sample(frame([], "ui"));
eq(runtime.sample(frame(["K:Enter"], "ui")).pressed, ["accept"]);
eq(runtime.sample(frame(["K:Enter"], "ui", "devices-2")).pressed, []);
runtime.sample(frame([], "ui", "devices-2"));
eq(runtime.sample(frame(["K:Enter"], "ui", "devices-2")).pressed, ["accept"]);
const snapshotBefore = JSON.stringify({
  seq: runtime.seq, held: [...runtime.held], blocked: [...runtime.blocked]
});
const bad = frame([], "ui", "devices-2");
bad.sources = [
  { id: "same", token: "K:Enter", down: true },
  { id: "same", token: "K:KeyA", down: true }
];
throws(() => runtime.sample(bad), "duplicate source");
eq(JSON.stringify({
  seq: runtime.seq, held: [...runtime.held], blocked: [...runtime.blocked]
}), snapshotBefore, "invalid frame is atomic");
runtime.sample(frame([], "ui", "devices-2"));
throws(() => runtime.sample({
  seq: runtime.seq, context: "ui", session: "devices-2",
  focused: true, sources: []
}), "stale frame");
const capture = new Capture();
eq(capture.sample(0, ["K:Enter"]).state, "neutral");
eq(capture.sample(1, []).state, "armed");
eq(capture.sample(2, ["K:KeyA", "K:KeyE"]).reason, "ambiguous");
eq(capture.sample(3, ["K:KeyA"]).state, "neutral");
eq(capture.sample(4, []).state, "armed");
eq(capture.sample(5, ["K:Escape"]).candidate, "K:Escape");
const cancel = new Capture();
eq(cancel.sample(0, [], false).state, "cancelled");
eq(cancel.sample(1, ["K:KeyF"]).candidate, null);
const manualCancel = new Capture(); manualCancel.cancel();
eq(manualCancel.sample(0, []).state, "cancelled");
eq(digitalAxis(false, true, 4), 4);
eq(digitalAxis(true, false, 4), -4);
eq(digitalAxis(true, true, 4), 0);
eq(digitalAxis(false, false, 4), 0);
eq([0.59, 0.60, 0.55, 0.40].reduce((out, v) => {
  out.push(schmittPositive(v, out.at(-1) ?? false)); return out;
}, []), [false, true, true, false]);
throws(() => schmittPositive(NaN, false), "bad axis");
const scanner = new TwoSwitchMenu(["bindings", "reset", "back"]);
eq(scanner.pulse(0, "next"), { focus: "reset" });
eq(scanner.pulse(1, "choose"), { chosen: "reset" });
eq(scanner.pulse(2, "next"), { focus: "back" });
eq(scanner.pulse(3, "next"), { focus: "bindings" });
throws(() => scanner.pulse(3, "choose"), "duplicate scan pulse");
for (const action of Object.keys(ACTIONS)) {
  for (let slot = 0; slot < 2; slot++) {
    for (const token of Object.keys(TOKENS)) {
      for (const policy of ["reject", "swap"]) {
        const result = rebind(initial, action, slot, token, policy);
        eq(JSON.stringify(initial), fingerprint, "input profile never mutates");
        if (result.ok) {
          const verified = validateProfile(result.profile);
          ok(Object.values(verified.bindings).every(list => list.length >= 1));
          eq(verified.bindings[action][slot], token);
        }
      }
    }
  }
}
// Many short sessions: no edge remains stuck after neutral/rebind/context changes.
const stressStore = new ProfileStore();
const stress = new ActionRuntime(stressStore);
let t = 0;
for (let i = 0; i < 500; i++) {
  const neutral = {
    seq: t++, context: "game", session: "s" + i,
    focused: true, sources: []
  };
  eq(stress.sample(neutral).held, []);
  const press = {
    ...neutral, seq: t++,
    sources: [{ id: "pad/" + i, token: "P:South", down: true }]
  };
  eq(stress.sample(press).pressed, ["interact"]);
  eq(stress.sample({ ...press, seq: t++ }).pressed, []);
  eq(stress.sample({ ...neutral, seq: t++ }).released, ["interact"]);
  eq(stress.blocked.size, 0);
}
console.log(JSON.stringify({
  conflict: rejected.reason,
  swappedKeyboard: {
    moveLeft: swapped.profile.bindings.moveLeft[0],
    interact: swapped.profile.bindings.interact[0]
  },
  profileRevision: store.revision,
  unsaved: store.dirty,
  capture: capture.candidate,
  digitalSpeed: digitalAxis(false, true, 4),
  checks
}, null, 2));

```

Kết quả của đúng chương trình trên:

```json
{
  "conflict": "conflict",
  "swappedKeyboard": {
    "moveLeft": "K:KeyE",
    "interact": "K:KeyA"
  },
  "profileRevision": 4,
  "unsaved": true,
  "capture": "K:Escape",
  "digitalSpeed": 4,
  "checks": 4240
}
```

revision cuối là 4 vì bài kiểm thử lần lượt áp dụng hồ sơ đổi chỗ, đổi interact sang F, rồi khôi phục mặc định. Xác nhận lưu thành công cuối cùng thuộc revision 2, nên tại revision 4, unsaved vẫn đúng. Không đọc số 4 thành số lần người chơi nhấn nút: revision đếm lần cấu hình thực sự thay đổi trong store này.

Số checks bao gồm cả vòng lặp hữu hạn thử mọi action, ô, token và chính sách reject/swap; nó không phải số kiểu người chơi hoặc số phần cứng đã kiểm tra. Thay danh mục token hay thêm assertion sẽ thay con số. Điều cần bảo vệ là các thuộc tính của mô hình, không phải chạy cho ra một con số lớn.

### 9.1. Những bảo đảm thực sự được mã thực thi

- Candidate bị từ chối không sửa profile đầu vào.
- Một action bắt buộc luôn còn ít nhất một binding trong schema.
- Token không xung đột trong cùng context, nhưng có thể dùng ở context loại trừ khác.
- Giao dịch revision cũ không thay snapshot hiện tại.
- Callback lưu cũ/thất bại không xóa dirty của revision mới.
- Nhiều nguồn cùng kích hoạt một action không nhân đôi cạnh nhấn.
- Giữ input qua ranh giới không tự kích hoạt action mới.
- Dữ liệu frame sai bị từ chối trước khi đổi trạng thái runtime.
- Capture không ăn thao tác mở hộp, không chọn ngẫu nhiên khi nhiều nút cùng xuống.
- Menu hai công tắc xử lý các xung tuần tự theo số thứ tự.

Đây là các bảo đảm trong điều kiện đầu vào đã thỏa hợp đồng. Bản thân lớp JavaScript không ngăn một adapter cố ý nói sai down, làm mất sự kiện hoặc tái sử dụng source ID sai.

### 9.2. Những thứ chương trình chưa làm

ProfileStore có field public để ví dụ ngắn và dễ quan sát. Trong ứng dụng lớn, bọc quyền thay đổi để chỉ giao dịch hợp lệ được thay profile/revision; không cho gameplay sửa các field này trực tiếp. Object.freeze bảo vệ snapshot chứ không tự tạo một kiến trúc phân quyền.

Danh mục token là một tập nhỏ có chủ đích; nó không phủ mọi phím, tổ hợp, nút chuột, trigger hoặc phần cứng hỗ trợ. Mã chưa có analog liên tục, chỉnh độ nhạy, nhập văn bản, rung, giao diện, narration, kiểm tra focus hay lưu bền vững. Menu hai công tắc chưa phải driver công tắc. Những việc đó là phạm vi tích hợp tiếp theo, không được đánh dấu đã kiểm tra chỉ vì Node chạy thành công.

## 10. Đưa mô hình vào engine mà không đánh mất hợp đồng

### 10.1. Adapter đầu vào

Một adapter có thể duy trì bảng nguồn theo cặp phiên thiết bị–control ID, rồi mỗi mẫu cung cấp snapshot đầy đủ. Nó cần:

- Phân biệt key repeat với cạnh nhấn vật lý; không coi repeat là action mới.
- Đọc đúng press/release hoặc poll đủ để giữ trạng thái nguồn nhất quán.
- Chuẩn hóa token đúng chính sách bố cục/layout đã chọn.
- Giữ source ID ổn định trong một phiên, thay danh tính khi thiết bị được tạo lại.
- Xử lý mất focus, ngắt kết nối và hủy pointer như các thay đổi vòng đời.
- Không đưa nội dung nhập văn bản, IME composition hoặc phím tắt hệ điều hành vào capture gameplay không phù hợp.
- Báo “không biết/không hỗ trợ” thay vì tự tạo một nút ảo không có thật.

Khi có delta sự kiện, adapter phải tích lũy thành trạng thái đầy đủ. Nếu dùng polling, phải xác định nhịp lấy mẫu và các cạnh rất ngắn có thể bị bỏ lỡ. Không nên nói snapshot luôn tốt hơn sự kiện; vấn đề là chọn một hợp đồng rồi thực hiện trọn vẹn, bao gồm ranh giới mất focus và kết nối.

Trong bộ kiểm thử, source ID được sinh từ token để giữ ví dụ ngắn. Đó không phải định danh thích hợp cho hai thiết bị thật cùng phát một token. Sản phẩm cần ID riêng cho từng nguồn cùng generation/phiên.

### 10.2. InputMap là đích tích hợp, không phải toàn bộ hệ thống remap

Trong Godot, InputMap có thao tác thêm/xóa event, đọc các event của action và điều chỉnh deadzone. Khi áp dụng candidate, adapter có thể chuyển token của hồ sơ thành InputEvent phù hợp, cập nhật map trong một điểm điều phối đã chọn và đổi revision của ứng dụng. Không chạy vòng xóa/thêm rải rác trong nhiều widget. [Godot: InputMap](https://docs.godotengine.org/en/stable/classes/class_inputmap.html).

Lưu ý của mô hình là **tính nguyên khối nhìn từ mã ứng dụng**. Một API engine gồm nhiều lệnh riêng không tự thành transaction. Có thể khóa nhận gameplay trong lúc cập nhật, dựng map mới để kiểm tra, rồi chuyển snapshot có chủ đích; nếu bước chuyển thất bại, adapter phải giữ hoặc phục hồi map đã biết hợp lệ. Phải thử lỗi một phần, không chỉ thử đường thành công.

Đừng ghi đè các action UI dựng sẵn toàn cục một cách vô tình nếu dự án còn dựa vào chúng cho editor, plugin hoặc đường phục hồi. Đặt tên action do game sở hữu, xác định map nào thuộc hồ sơ người chơi và map nào là đường UI/khởi động đã thiết kế. Bảo vệ đường phục hồi không đồng nghĩa cấm người chơi remap Escape; nó nghĩa là không để candidate chưa xác nhận chiếm luôn cơ chế hủy/khôi phục.

### 10.3. Runtime và mô phỏng trò chơi

Một action “Chăm cây” pressed chỉ tạo một **yêu cầu**. Mô phỏng kiểm tra chậu còn tồn tại, vị trí phù hợp, tài nguyên đủ và trạng thái có cho phép không. UI chỉ thông báo thành công sau kết quả xác nhận. Không dùng việc remap cùng nút hay callback “đã lưu” để sửa điểm hoặc trạng thái cây.

Đối với di chuyển, đầu ra x có thể đi qua bộ điều khiển vận tốc đã có đơn vị rõ ràng. Nếu dùng tốc độ 4 đơn vị/giây với bước mô phỏng 0,02 giây, dịch chuyển đề xuất là 0,08 đơn vị ở mỗi tick đi phải trước khi áp dụng va chạm. Không cộng 4 trực tiếp vào tọa độ mỗi frame.

Khi người chơi mở UI, dừng hoặc lấy lại focus, “held=false” là trạng thái đầu vào chứ không phải lệnh dịch chuyển ngược để bù. Motor có thể giảm tốc theo luật trò chơi hoặc dừng ngay trong chế độ pause đã định nghĩa. Không trộn chính sách đầu vào với vật lý để che giấu một trạng thái kẹt nút.

### 10.4. Lời nhắc phải theo cùng snapshot

Các thành phần phụ thuộc binding gồm gợi ý cạnh vật thể, tutorial, menu cài đặt, trang trợ giúp, sơ đồ tay cầm và narration. Nếu chỉ cập nhật dòng “Chăm cây: A” trong cài đặt mà tutorial vẫn nói “nhấn E”, người chơi nhận hai hợp đồng mâu thuẫn.

Cách đơn giản là các view hỏi một bộ trình bày action dựa trên profile/revision hiện tại. Cache nhãn phải chứa revision hoặc được vô hiệu hóa khi profile đổi. Với nhiều binding, cho người chơi chọn nhóm đầu vào ưu tiên; không luân phiên glyph liên tục vì analog trôi nhẹ gây thay thiết bị “cuối dùng”.

Nhãn thông báo cần có nội dung ngoài màu: “A đang dùng cho Đi trái. Đổi chỗ A và E?” rõ hơn hai ô đỏ/xanh. Khi xác nhận, mô tả cả kết quả và cách quay lại thử. Với narration, cần kiểm tra tên action, giá trị hiện tại, trạng thái bắt input và lỗi đúng thứ tự; mã ví dụ chưa làm việc đó.

### 10.5. Khởi động và phục hồi

Một hồ sơ có thể đúng schema nhưng không phù hợp với thiết bị hiện có. Bản dựng cần một đường hỗ trợ được thiết kế và thử rõ ràng, chẳng hạn màn hình khởi động có tùy chọn “Dùng cấu hình mặc định tạm thời” trước khi vào thế giới. Hướng dẫn phải đi đến được bằng đầu vào mà trò chơi thực sự hỗ trợ, không chỉ xuất hiện trong một tài liệu ở ngoài.

Không âm thầm xóa file hồ sơ khi load lỗi. Giữ bản cũ nếu chính sách lưu cho phép, nói rõ đang dùng fallback tạm thời và chỉ ghi đè sau thao tác rõ ràng. File từ phiên bản khác cần migration hoặc thông báo không hỗ trợ, không đọc mù các token lạ rồi diễn giải thành phím mặc định.

“Giữ ba nút trong năm giây để reset” có thể là một đường kỹ thuật dự phòng bổ sung, nhưng không nên là đường khôi phục duy nhất cho một tính năng được tạo ra để giảm yêu cầu phối hợp. Đường giao diện bằng các lần chọn tuần tự cần được thử độc lập.

## 11. Kiểm thử từ thuộc tính dữ liệu đến một hành trình thật

### 11.1. Tầng dữ liệu và runtime

Mỗi sửa đổi nên đi qua các nhóm thử sau:

| Nhóm | Dữ liệu đưa vào | Kết quả cần quan sát |
|---|---|---|
| Schema | Thiếu action, sai kiểu, token lạ, schema mới | Từ chối có lý do, không sửa profile cũ |
| Conflict | Token cùng context hoặc khác context | Đúng chính sách, không xóa binding ngoài ý muốn |
| Revision | Draft/lưu cũ đến sau thay đổi mới | Không rollback snapshot, không xóa dirty mới |
| Gộp nguồn | Hai nguồn down, nhả lần lượt | Một pressed, released chỉ khi không còn nguồn |
| Ranh giới | Đổi profile/context/focus/session khi giữ | Nhả action cũ và chờ trung tính |
| Capture | Giữ Enter lúc mở, nhiều token, mất focus | Không bắt nhầm, hủy/arm đúng trạng thái |
| Độ phủ | Tập token bàn phím/tay cầm/pha trộn | Liệt kê action thiếu, không suy đoán khả năng con người |
| Đầu vào thay thế | Xung hai công tắc, hai hướng cùng giữ | Điều hướng tuần tự và quy tắc triệt tiêu ổn định |

Kiểm thử theo thuộc tính hữu ích hơn vài ảnh chụp cài đặt: với mọi đề xuất bị từ chối, profile ban đầu phải bằng trước; với mọi đề xuất được chấp nhận, validator phải nhận lại; với chuỗi kết thúc bằng neutral, không action nào còn held.

Các vòng lặp trong bài chỉ thử tập hữu hạn của mẫu. Để mở rộng sản phẩm, thêm trường hợp token thiết bị hỗ trợ, giới hạn kích thước file, migration và lỗi adapter. Không gọi việc duyệt mọi token của mẫu là chứng minh mọi kiểu remapping có thể có.

### 11.2. Tầng engine và thiết bị

Trên bản dựng đích, làm ít nhất một vòng hoàn chỉnh với mỗi phương án được tuyên bố hỗ trợ:

1. Khởi động mà không dùng thiết bị không nằm trong phương án đang thử.
2. Đến cài đặt bằng điều hướng được hỗ trợ.
3. Đổi một action sang một đầu vào chưa dùng; thử conflict, hủy và đổi chỗ.
4. Xem lời nhắc trong gameplay và tutorial có đồng nhất không.
5. Giữ đầu vào qua lúc mở/đóng UI và qua lúc áp dụng.
6. Ngắt/reconnect thiết bị trong tình huống có thể thực hiện an toàn cho thiết bị.
7. Rời focus cửa sổ rồi quay lại, xem có action kẹt không.
8. Lưu, đóng và mở lại game; xác nhận phiên bản hồ sơ và phản hồi lỗi.
9. Khôi phục mặc định bằng đường đã công bố, không cần một thao tác ngoài khả năng của phương án thử.

Ghi rõ hệ điều hành, bản build, phiên bản engine, loại thiết bị, phương án dùng và kết quả quan sát. Không ghi dữ liệu nhận diện thiết bị chi tiết hơn cần thiết vào log. Log phục vụ debug action/context/revision, không ghi mọi nội dung người chơi gõ vào ô văn bản.

### 11.3. Tầng trải nghiệm với người chơi

Thử nghiệm với người thật phải tự nguyện, giải thích nhiệm vụ và cho dừng hoặc bỏ qua bất kỳ lúc nào. Không yêu cầu người chơi cố dùng một cơ chế gây mỏi/khó chịu để “đo ngưỡng”. Cho họ chọn thiết bị và tùy chọn quen dùng, hỏi cách họ muốn mô tả trải nghiệm, và không suy diễn chẩn đoán từ lỗi input.

Các câu hỏi thực dụng là: “Bạn có tìm được chỗ đổi hành động cần dùng không?”, “Thông báo đổi chỗ có đúng điều bạn dự tính không?”, “Bạn có biết làm sao quay về cấu hình trước không?”. Quan sát đường đi và chỗ hiểu nhầm, không chỉ đếm thời gian hoàn thành. Một người chọn chậm nhưng chính xác không nhất thiết là UI thất bại; một lần hoàn thành nhanh nhờ người hướng dẫn cầm hộ cũng không phải thành công độc lập.

Kết quả phải nêu phạm vi: số trường hợp, nhiệm vụ, thiết bị và điều chưa kiểm tra. Một bộ test Node hoặc một phiên người chơi không đủ để tuyên bố tương thích mọi thiết bị hỗ trợ, đáp ứng toàn bộ hướng dẫn tiếp cận hoặc chứng nhận của nền tảng.

## 12. Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân có thể kiểm tra | Cách sửa cụ thể |
|---|---|---|
| Đổi phím trong menu nhưng tutorial không đổi | Nhãn được hard-code hoặc cache không theo revision | Trình bày theo action và làm mới cache khi profile đổi |
| Enter tự trở thành phím mới ngay lúc mở hộp | Không có giai đoạn chờ trung tính | Capture mở ở neutral, chỉ arm sau khi nhả |
| Stick trôi tự chiếm ô remap | Adapter dùng mọi giá trị khác 0 làm down | Có deadzone/ngưỡng/hysteresis phù hợp và cho hủy |
| Hủy conflict vẫn thay “Đi trái” | Sửa map live trước khi người chơi đồng ý | Tạo candidate bất biến, chỉ apply một lần |
| Nhấn hai nguồn thì chăm cây hai lần | Phát event gameplay theo nguồn, không theo cạnh action | Gộp held rồi tính cạnh action |
| Nhả một phím làm mất action dù tay cầm còn giữ | Key-up đặt action=false trực tiếp | Tính OR trên các nguồn hợp lệ còn down |
| Đóng cài đặt xong robot tự đi | Input còn giữ đi qua ranh giới context/profile | Chặn nguồn hiện tại tới khi nhả |
| Rút tay cầm rồi action vẫn held | Adapter không xóa snapshot nguồn hoặc không đổi phiên | Theo dõi disconnect và danh tính phiên |
| Game tự nhận input khi cửa sổ không focus | Nhánh poll khác bỏ qua sở hữu input | Gating focus/context ở điểm gom input và nhánh đọc trạng thái |
| File hợp lệ nhưng bàn phím thiếu action | Chỉ kiểm tra “còn một binding” toàn cục | Kiểm tra độ phủ theo phương án đang dùng, giữ đường sửa |
| UI báo đã lưu nhưng mở lại mất đổi phím | Trộn apply RAM với hoàn thành lưu | Theo dõi dirty/revision lưu, thử lỗi và khởi động lại |
| Lưu cũ xóa cảnh báo của đổi mới | Callback không mang revision | Chỉ ack đúng revision hiện tại |
| Reset chỉ làm được bằng tổ hợp khó | Đường khôi phục mâu thuẫn mục đích tiếp cận | Có mục reset/hủy đến được tuần tự từ lần khởi động |
| Dùng tên A của một tay cầm cho mọi thiết bị | Lẫn glyph, vị trí logic và mapping | Adapter nhãn theo mapping đã biết; nhãn chung trung thực khi chưa biết |
| Nhiều nút cùng xuống cho kết quả khác theo máy | Lấy input đầu tiên trong danh sách không có hợp đồng | Báo ambiguous hoặc định nghĩa ưu tiên công khai, có kiểm thử |
| Đổi profile phá tùy chọn phụ đề/ngôn ngữ | Reset gộp không có phạm vi rõ | Chia nhóm cấu hình và xác nhận đúng phạm vi reset |

Các dòng trên là giả thuyết chẩn đoán, không phải kết luận duy nhất cho mọi lỗi. Ghi một trace ngắn chứa context, revision, source identity đã giảm chi tiết, barrier, held/pressed/released để xác định lớp sai trước khi thêm một ngoại lệ.

## 13. Bài thực hành

Các bài độc lập, không lấy trạng thái cuối bài trước làm đầu bài sau. Dùng DEFAULTS của chương trình, trừ khi đề chỉ rõ khác. Không cần nối thiết bị thật để giải phần dữ liệu; nếu làm phần tích hợp, ghi riêng những kiểm tra nào đã chạy trên bản dựng.

### Bài 1 — Conflict có thể giải thích được

Bắt đầu với hồ sơ mặc định và store mới revision 1. Người chơi sửa ô 0 của interact thành K:KeyA.

1. Gọi chính sách reject và ghi đủ action xung đột.
2. Gọi swap, ghi hai danh sách binding thay đổi.
3. Áp dụng candidate ở expectedRevision=1, rồi xác nhận lưu với succeeded=false.
4. Ghi revision, dirty và một câu thông báo giao diện không gây hiểu nhầm.

Đầu ra cần có bảng trước/sau; chứng minh object hồ sơ ban đầu không đổi.

### Bài 2 — Nguồn thay thế và ngữ cảnh

Dùng store mặc định mới, runtime mới, session cố định “d1”, focused=true; source ID ổn định theo token. Mỗi dòng là snapshot đầy đủ, seq lần lượt 0 đến 7.

| seq | context | Token đang down |
|---|---|---|
| 0 | game | Không có |
| 1 | game | K:KeyE |
| 2 | game | K:KeyE và P:South |
| 3 | game | P:South |
| 4 | game | Không có |
| 5 | ui | K:Enter |
| 6 | ui | Không có |
| 7 | ui | K:Enter |

Tính held, pressed và released mỗi dòng. Giải thích tại sao seq 2 không tạo lần chăm cây thứ hai, seq 3 chưa thả interact và seq 5 chưa chọn một mục.

### Bài 3 — Capture không được đoán

Tạo Capture mới. Lần lượt đưa vào:

- seq 0: Enter còn giữ khi mở hộp.
- seq 1: trung tính.
- seq 2: A và E cùng down.
- seq 3: chỉ A còn down.
- seq 4: trung tính.
- seq 5: Escape down.

Ghi state và candidate từng mẫu. Sau đó tạo một Capture độc lập, cho mất focus ở mẫu đầu tiên rồi nhấn F ở mẫu sau; kết quả có được gán F không? Trình bày đường Hủy UI cho người không dùng được Escape mà không yêu cầu hai nút đồng thời.

### Bài 4 — Đúng schema nhưng sai phương án sử dụng

Từ DEFAULTS, đổi ô 0 của interact sang V:Use; đây là token chưa dùng trong context game. Kiểm tra validator, rồi gọi missingActions với toàn bộ token bắt đầu bằng K:.

1. Profile có hợp lệ về cấu trúc không?
2. Action nào không còn đường bàn phím trong tập này?
3. Nếu bỏ tiếp binding P:South rồi muốn xóa binding cuối, kết quả thế nào?
4. UI nên ngăn/giải thích gì trước khi áp dụng cho người chỉ đang dùng bàn phím?

Không được kết luận người chơi “không đủ khả năng” chỉ từ missingActions.

### Bài 5 — Digital, hysteresis và menu công tắc

Dùng tốc độ tối đa 4 đơn vị/giây và bước mô phỏng 0,02 giây.

1. Tính vận tốc và dịch chuyển đề xuất cho chỉ trái, chỉ phải, cả hai và không bên nào.
2. Với wasDown ban đầu false, press=0,60, release=0,40, tính chuỗi trạng thái cho giá trị trục: 0,20; 0,60; 0,59; 0,41; 0,40; 0,61; 0,10.
3. Tạo menu hai công tắc với các ID theo thứ tự bindings, reset, back; chỉ số đầu 0. Gửi các xung next, choose, next, next với seq tăng từ 0. Ghi từng kết quả.
4. Nêu hai thứ phải bổ sung trước khi gọi đây là điều khiển một công tắc hoặc một giải pháp gameplay hoàn chỉnh.

### Bài 6 — Bản nháp cũ, lưu cũ và phục hồi

Store mới ở revision 1. Hai bản nháp A/B đều mở tại revision 1. A đổi interact ô 0 thành K:KeyF và được áp dụng. Sau đó:

1. B muốn áp dụng hồ sơ mặc định với expectedRevision=1.
2. Tác vụ lưu revision 1 báo thành công.
3. Tác vụ lưu revision hiện tại báo thất bại.
4. Tác vụ lưu revision hiện tại báo thành công.
5. Người chơi chọn khôi phục DEFAULTS với expectedRevision đúng.

Ghi revision, kết quả, dirty sau mỗi bước. Viết tối thiểu sáu ca kiểm thử UI/thiết bị để xác nhận việc khôi phục không gây kích hoạt action từ nút đang giữ. Chỉ rõ ca nào Node có thể kiểm và ca nào cần bản dựng/thiết bị/người chơi.

<details>
<summary>Đối chiếu lời giải và tiêu chí kiểm tra</summary>

**Bài 1.** reject trả ok=false, reason=conflict, conflict.action=moveLeft, slot=0. swap đưa interact thành [K:KeyA, P:South], moveLeft thành [K:KeyE, P:Left]; các action khác không đổi. Apply từ revision 1 thành revision 2, savedRevision vẫn 1. Xác nhận lưu thất bại không thay điều đó nên dirty=true. Có thể nói: “Đã áp dụng trong phiên này. Chưa lưu được cấu hình; bạn có thể thử lưu lại.” Không nói “Đã lưu” hoặc tự rollback mà không thông báo. So sánh JSON của DEFAULTS trước/sau và kiểm tra snapshot candidate không cùng mảng mutable với đầu vào.

**Bài 2.**

| seq | held | pressed | released |
|---|---|---|---|
| 0 | Không có | Không có | Không có |
| 1 | interact | interact | Không có |
| 2 | interact | Không có | Không có |
| 3 | interact | Không có | Không có |
| 4 | Không có | Không có | interact |
| 5 | Không có | Không có | Không có |
| 6 | Không có | Không có | Không có |
| 7 | accept | accept | Không có |

Ở seq 2, action đã held từ trước; thêm nguồn không thêm cạnh. Ở seq 3, P:South vẫn kích hoạt. Seq 5 đổi context khi Enter đang down nên source bị chặn; seq 6 nhả và seq 7 mới là ý định chọn mới.

**Bài 3.** Các state lần lượt neutral, armed, neutral kèm ambiguous, neutral, armed, done; candidate chỉ xuất hiện ở mẫu cuối là K:Escape. Không dùng A còn giữ ở seq 3 làm đầu vào mới. Capture độc lập bị mất focus chuyển cancelled và không gán F ở mẫu sau. Một phương án UI cần các mục Hủy/Khôi phục đến được bằng điều hướng tuần tự hoặc nút ảo đã hỗ trợ, giữ map đã chấp nhận trong khi candidate chưa chấp nhận. Chỉ gọi cancel từ mã không chứng minh đường ấy tiếp cận được; cần thử focus và thiết bị thực.

**Bài 4.** Profile vẫn hợp lệ: V:Use và P:South là hai token đã biết, không xung đột, action còn binding. missingActions với tập K trả [interact]. Sau khi gỡ P:South, action chỉ còn V:Use; gỡ binding cuối bị từ chối last-binding. UI phải báo mất đường cho “Chăm cây” trong phương án bàn phím đang chọn và cho sửa/hủy/khôi phục bằng đường còn hoạt động. Tùy chính sách sản phẩm, ngăn Apply cho phương án được bảo đảm hoặc yêu cầu người chơi xác nhận một phương án thay thế đã có thể thử; không bắt họ dùng thiết bị chưa có.

**Bài 5.** Vận tốc chỉ trái là −4, chỉ phải là 4, cả hai 0, không bên nào 0; dịch chuyển đề xuất theo thứ tự −0,08; 0,08; 0; 0 đơn vị. Va chạm chưa được xét trong phép tính. Chuỗi hysteresis là false, true, true, true, false, true, false. Menu trả {focus:reset}, {chosen:reset}, {focus:back}, {focus:bindings}. Đây là ID, chưa phải lời đọc/nhãn tiếng Việt. Muốn một công tắc, cần lịch quét có thể điều chỉnh, dừng và phản hồi; muốn gameplay hoàn chỉnh, cần các cơ chế chơi không đòi điều khiển đồng thời và kiểm tra toàn hành trình. Hai việc ấy không được chứng minh bởi lớp menu.

**Bài 6.** A thành công tạo revision 2 và dirty=true. B nhận stale-draft, store vẫn revision 2, dirty=true. Lưu revision 1 bị bỏ qua, vẫn true. Lưu revision 2 thất bại bị bỏ qua, vẫn true. Lưu revision 2 thành công đặt savedRevision=2, dirty=false. Reset DEFAULTS là một thay đổi thật, tạo revision 3, dirty=true cho đến khi revision 3 được xác nhận lưu.

Sáu ca tối thiểu có thể gồm: giữ F lúc reset; giữ E sẽ thành binding mới lúc reset; giữ nút tay cầm chung giữa UI/game khi đóng menu; mất/lấy lại focus khi giữ; rút/cắm lại tay cầm khi giữ; hủy reset trước xác nhận. Cần thêm kiểm tra focus đến được Hủy/Reset và lời nhắc sau reset. Node kiểm được barrier, cạnh và revision bằng snapshot giả lập. Bản dựng kiểm luồng callback và hiển thị. Thiết bị thật kiểm mapping/disconnect/focus thực. Người chơi tự nguyện giúp đánh giá hiểu nhầm và hành trình sử dụng; không dùng họ thay cho kiểm thử lỗi dữ liệu.

</details>

## 14. Câu hỏi tự kiểm tra

Tự giải thích được các câu sau bằng một ví dụ khác vườn mẫu:

1. Tại sao action “Chăm cây” không nên có tên “Nhấn E”?
2. Khi nào cùng một token ở hai action là xung đột, khi nào là dùng lại theo context?
3. Vì sao “mỗi action còn một binding” chưa chứng minh dùng được bằng bàn phím?
4. Đổi chỗ khác gỡ binding của action kia ở điểm nào?
5. Vì sao sau khi đổi context/profile phải kiểm tra nguồn đang giữ thay vì chỉ xóa pressed?
6. Lưu thành công một revision cũ có được làm hết dirty của revision mới không?
7. Một menu hai công tắc còn thiếu gì để trở thành phương án gameplay thay thế?
8. Những bằng chứng nào cần có trước khi nói bản dựng hỗ trợ thiết bị và hành trình tiếp cận đã công bố?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. Action biểu diễn mục đích ổn định, còn E chỉ là một cách phát ý định. Nếu gọi action là “Nhấn E”, lời nhắc, tutorial và logic dễ giữ tên cũ sau remap; chẳng hạn action “Mở bản đồ” vẫn giữ ID dù chuyển từ M sang nút tay cầm.
2. Trong chính sách của bài, cùng token thuộc hai action trong cùng context là xung đột. Dùng lại ở game và ui được phép vì bộ điều phối chỉ cho một context nhận input; nếu overlay vẫn cho cả hai nhận cùng cạnh nhấn thì tiền đề loại trừ không còn đúng.
3. Binding còn lại có thể chỉ là P:South hoặc V:Use. Validator xác nhận cấu trúc, còn missingActions với tập token bàn phím kiểm tra một loại độ phủ; vẫn cần thử đường focus, thông báo và hành trình thực trên phương án người chơi chọn.
4. Đổi chỗ chuyển token cũ của ô đang sửa sang ô đang chiếm token mới, nên kết quả gồm hai thay đổi có thể trình bày trước. Gỡ đơn thuần có thể làm action kia mất đường điều khiển; thêm vào ô trống không có token cũ nên mô hình từ chối swap-needs-old thay vì tự đoán.
5. Xóa pressed chỉ xóa cạnh hiện tại, không ngăn snapshot tiếp theo coi nút còn giữ là một action mới. Hàng rào chặn từng source đang down cho tới khi quan sát nhả, để thao tác đóng UI hoặc áp dụng profile không tự mở bản đồ trong gameplay.
6. Không. Xác nhận lưu chỉ được gắn đúng revision hiện hành; nếu revision 7 đã được thay bằng 8, callback thành công của 7 không nói gì về việc 8 đã lưu hay chưa. dirty chỉ hết khi chính revision hiện tại được xác nhận lưu thành công.
7. Menu chỉ minh họa chọn mục bằng hai xung tuần tự. Gameplay vẫn có thể đòi di chuyển và chọn đồng thời, nên phải thiết kế đường tương đương như chọn theo lượt; muốn một công tắc còn cần lịch quét điều chỉnh được và phản hồi focus. Mỗi đường cần được thử từ khởi động, không chỉ có phương thức trong code.
8. Cần hồ sơ kiểm thử đúng bản build/engine, thiết bị và phương án đầu vào, bao gồm mapping, focus, disconnect, hủy/reset và lưu/mở lại. Bổ sung đánh giá tự nguyện về việc tìm/hiểu/sử dụng các đường ấy; ghi rõ ca chưa thử, quyền dừng và giới hạn suy luận. Assertion Node không thay thế các bằng chứng đó hay tạo chứng nhận tiếp cận.

</details>

Một bản thử đáng đưa cho người khác sử dụng cần tối thiểu: đường vào cài đặt có thể đi độc lập; sửa và hủy không phá hồ sơ đang dùng; conflict mô tả đủ thay đổi; reset có phạm vi rõ; lời nhắc theo snapshot hiện tại; input không đi xuyên context; lỗi lưu được nói đúng; và ghi rõ những thiết bị/phương án chưa kiểm tra. Nếu một mục chỉ đúng trong mô hình nhưng chưa đúng trong bản dựng, ghi nó là công việc tích hợp còn lại, không dùng số assertion để che phần thiếu.

## 15. Checklist nghiệm thu

- [ ] Xác định các action bắt buộc theo mục đích gameplay; mã hành vi và lời nhắc không hard-code một phím riêng cho cùng mục đích.
- [ ] Kiểm tra schema, token và xung đột trong đúng context; hồ sơ sai bị từ chối mà snapshot trước không đổi.
- [ ] Trình bày đủ cả hai thay đổi trước khi đổi chỗ; hủy, duplicate, swap-needs-old và last-binding giữ cấu hình hợp lệ trước đó.
- [ ] Từ chối bản nháp có expectedRevision cũ; callback lưu cũ hoặc thất bại không làm hết dirty của thay đổi mới.
- [ ] Kiểm tra hai nguồn cùng giữ một action chỉ tạo một pressed và chỉ released khi nguồn hợp lệ cuối cùng nhả.
- [ ] Capture chờ trung tính sau thao tác mở hộp; nhiều token báo ambiguous, mất focus hoặc Hủy không tạo candidate muộn.
- [ ] Thử giữ nút qua apply, reset, đổi context, mất/lấy lại focus và phiên thiết bị mới; chỉ tái kích hoạt sau khi nhả đúng nguồn.
- [ ] Kiểm tra độ phủ theo tập đầu vào được chọn và giữ đường sửa khi thiếu action; không dùng độ phủ để phán đoán khả năng người chơi.
- [ ] Đường vào cài đặt, Hủy, Quay lại và Khôi phục đến được bằng phương án tuần tự đã công bố, không phụ thuộc candidate chưa xác nhận.
- [ ] Lời nhắc, tutorial và nhãn thiết bị lấy từ cùng snapshot/revision; conflict và lỗi lưu có thông điệp không chỉ dựa vào màu.
- [ ] Phân biệt áp dụng trong RAM với lưu bền vững; thử lỗi ghi và mở lại trên adapter thật, đồng thời giữ reset phím tách khỏi ngôn ngữ/phụ đề.
- [ ] Ghi riêng bằng chứng Node, bản dựng, thiết bị và đánh giá tự nguyện; nêu rõ phương án chưa thử, không suy ra tuân thủ/chứng nhận từ số assertion.

## 16. Tài liệu tham khảo

Các liên kết sau được mở và đối chiếu khi soạn bài. Tài liệu “stable” và bản nháp Web có thể thay đổi; khi áp dụng, khóa phiên bản engine/browser của dự án. Chương trình, các token, dữ kiện vườn và thuật toán giao dịch là mô hình tự xây dựng, không phải bản sao hệ thống remap của các nguồn.

1. [Xbox XAG 107 — Input](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input): định hướng đầu vào thay thế, remapping và giảm yêu cầu thao tác; dùng trang Xbox hiện hành thay cho bản Learn lưu trữ.
2. [Xbox XAG 112 — UI navigation](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-112-ui-navigation): đường đến cài đặt và điều hướng nhất quán.
3. [Godot — Using InputEvent](https://docs.godotengine.org/en/stable/tutorials/inputs/inputevent.html): action và luồng xử lý sự kiện/GUI.
4. [Godot — InputMap](https://docs.godotengine.org/en/stable/classes/class_inputmap.html): các thao tác quản lý action/event và deadzone; không cung cấp transaction/lưu hồ sơ hoàn chỉnh cho ứng dụng.
5. [Godot — Controllers, gamepads, and joysticks](https://docs.godotengine.org/en/stable/tutorials/inputs/controllers_gamepads_joysticks.html): analog, digital, deadzone, echo và focus cần kiểm tra theo bản dựng.
6. [W3C — UI Events KeyboardEvent code Values](https://www.w3.org/TR/uievents-code/): vị trí phím và sự khác biệt với ký tự/bố cục.
7. [W3C — Gamepad](https://www.w3.org/TR/gamepad/): dữ liệu nút/trục và mapping; đây là tài liệu đang phát triển, không phải bảo đảm mọi thiết bị được trình duyệt nhận giống nhau.
