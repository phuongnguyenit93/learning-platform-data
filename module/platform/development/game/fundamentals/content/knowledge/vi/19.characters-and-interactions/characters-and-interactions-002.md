# Phát hiện đối tượng có thể tương tác và hiển thị gợi ý

> **Trọng tâm bài học:** Phát hiện ứng viên, chọn focus ổn định và kiểm tra lại điều kiện tại điểm thực hiện là ba trách nhiệm riêng, cùng phục vụ một gợi ý nêu đúng vật và đúng hành động. **Nguyên tắc cốt lõi:** Gợi ý chỉ là ảnh chụp để trình bày ý định; không mở rộng tầm tương tác bằng hysteresis và không tự đổi đích của một lệnh cũ khi commit.

## Mục tiêu học tập

1. Tách tập ứng viên, đối tượng đang được chú ý và quyền thực hiện hành động thành ba khái niệm khác nhau.
2. Xác định hệ tọa độ, đơn vị, khoảng cách, hướng và đường nhìn dùng cho phép phát hiện.
3. Viết quy tắc chọn ổn định khi nhiều vật cùng đủ điều kiện, kể cả khi thứ tự kết quả truy vấn thay đổi.
4. Xây dựng gợi ý gồm tên vật, động từ, ánh xạ nút hiện tại và lý do tạm thời chưa thao tác được.
5. Từ chối lệnh phát sinh từ gợi ý cũ khi vật biến mất, đổi thế hệ, bị che hoặc không còn đáp ứng điều kiện.
6. Kiểm thử logic độc lập với engine, đồng thời chỉ rõ phần nào vẫn phải kiểm tra bằng hình ảnh, thiết bị nhập và người chơi.

Một nhân vật đứng giữa hai khay hạt giống. Trên màn hình xuất hiện “Nhấn F để lấy thẻ”, nhưng người chơi không biết thẻ nằm ở khay nào. Khi bước sang bên, dòng chữ nhấp nháy giữa hai tên. Sau khi mở menu cài đặt, nhấn Enter để đóng menu lại vô tình lấy luôn một thẻ. Cả ba lỗi có thể xuất hiện dù phép kiểm tra khoảng cách hoàn toàn đúng.

Bài học này xây dựng một chuỗi tương tác cho trò chơi làm vườn: tìm các khay ở gần, lọc điều kiện, chọn một đối tượng đang được chú ý, trình bày hành động bằng thông tin dễ hiểu, rồi kiểm tra lại khi người chơi nhấn nút. Phạm vi là tương tác thông thường trong thế giới trò chơi, không phải điều khiển thiết bị hay chọn mục tiêu ngoài đời thực.

## 1. Bối cảnh và điều kiện chuẩn bị

Kiến thức đầu vào gồm vector 2D, tích vô hướng, vòng cập nhật, sự kiện nhấn nút, cấu trúc Map/Set và giao diện HUD cơ bản. Ví dụ dùng JavaScript chạy bằng Node.js; không cần cài thư viện ngoài. Những con số khoảng cách, điểm và ngưỡng trong bài là lựa chọn của nguyên mẫu, không phải hằng số chung cho mọi trò chơi.

Ở đây, “quyền tương tác” chỉ là điều kiện luật chơi như đang ở đúng cảnh, có thẻ vào khu vườn hoặc không bị menu chặn. Nó không thay thế cơ chế bảo mật hay xác thực của máy chủ trong trò chơi nhiều người.

## 2. Ba câu hỏi phải trả lời riêng

### 2.1. Có vật nào đáng kiểm tra không?

Bước phát hiện thô thu hẹp phạm vi tìm kiếm. Một vùng quanh nhân vật, ô lưới không gian hoặc truy vấn physics có thể trả về mã của các vật ở gần. Kết quả này chưa đảm bảo nhân vật nhìn thấy vật, vật có hành động phù hợp hay thao tác còn được phép.

Trong bản mẫu nhỏ, quét toàn bộ Map giúp thuật toán dễ đọc. Khi có nhiều vật, thay vòng quét bằng spatial index hoặc vùng theo dõi. Không đổi ý nghĩa của các bước sau chỉ vì nguồn ứng viên thay đổi.

### 2.2. Người chơi đang định nói tới vật nào?

Đối tượng được chú ý, gọi ngắn là **focus**, là một lựa chọn của hệ thống tương tác. Nó quyết định khay nào được viền, tên nào xuất hiện và lệnh nhấn nút sẽ nhắc tới ai.

Focus không nhất thiết là vật gần nhất. Một bảng thông tin đang nằm giữa vùng nhìn có thể hợp lý hơn khay thấp sát chân. Điều quan trọng là quy tắc có thể giải thích, lặp lại và không thay đổi ngẫu nhiên theo thứ tự danh sách collider.

### 2.3. Hành động có còn làm được ngay lúc nhấn không?

Gợi ý trên HUD là một ảnh chụp của trạng thái trước đó. Giữa lúc hiển thị và lúc xử lý lệnh, nhân vật có thể đi xa, mất vật phẩm cần thiết hoặc chuyển cảnh. Vì vậy, “đã hiển thị nút” không phải bằng chứng cho phép thực hiện.

Hệ thống chỉ chuyển trạng thái thế giới ở một điểm commit rõ ràng, sau khi kiểm tra điều kiện hiện tại. Nếu điều kiện thất bại, không tự đổi sang khay khác để “cố làm gì đó”. Người chơi vừa ra lệnh trên đối tượng mà giao diện đã nêu, không cấp quyền cho bất kỳ vật gần đó.

| Tầng | Đầu ra | Không được suy ra |
|---|---|---|
| Phát hiện thô | Các ID có khả năng ở gần | Tất cả đều thao tác được |
| Lọc và xếp hạng | Các đề nghị hành động có trạng thái | Đề nghị còn đúng ở tick sau |
| Focus | Một đề nghị được chọn | Vật không bao giờ biến mất |
| Gợi ý | Mô hình trình bày cho người chơi | Nhãn UI là nguồn luật chơi |
| Commit | Thành công hoặc lý do từ chối | Một lần nhấn được phép tác động hai vật |

Thiết kế các tầng riêng giúp tìm lỗi đúng chỗ. Không thấy gợi ý có thể do query không trả ID, luật lọc từ chối, focus chọn vật khác hoặc HUD bị ẩn. Log chỉ ghi “không tương tác được” sẽ trộn lẫn bốn nguyên nhân.

## 3. Hợp đồng dữ liệu và hình học

### 3.1. Đơn vị, điểm neo và hướng

Nguyên mẫu dùng tọa độ world 2D, đơn vị mét. Nhân vật có vị trí `(x, y)` và vector hướng `(fx, fy)`. Hướng phải hữu hạn và khác vector không; mã sẽ chuẩn hóa bằng độ dài khi tính tích vô hướng.

Mỗi khay có một điểm neo tương tác. Đây không nhất thiết là tâm sprite hay gốc transform. Với một bàn dài, người chơi nên tiếp cận mép bàn phù hợp thay vì phải đến đúng tâm hình ảnh. Với vật nhiều điểm tương tác, ánh xạ các collider về một đối tượng logic, hoặc định nghĩa các hành động riêng có ID rõ ràng.

Khoảng cách giữa nhân vật P và điểm neo A là:

`d = sqrt((Ax - Px)^2 + (Ay - Py)^2)`

Nếu d khác 0, độ phù hợp hướng được tính bằng:

`a = dot(normalize(A - P), normalize(F))`

Giá trị a nằm trong đoạn từ -1 đến 1. Nó bằng 1 khi điểm neo ở phía trước, bằng 0 khi vuông góc và bằng -1 khi ở phía sau. So sánh a với cos của nửa góc mở giúp tránh tính acos cho từng ứng viên.

Nếu điểm neo trùng vị trí nhân vật, hướng tới vật không xác định. Bài này chọn a = 1 cho trường hợp đó, để không chia cho 0 và vẫn cho phép khay tại chân. Đây là chính sách học tập cần công bố; trò chơi khác có thể sử dụng vùng tiếp cận riêng hoặc loại trường hợp chồng lấn bất thường.

### 3.2. Ngưỡng vào và ngưỡng giữ

Ta dùng:

- Khoảng cách bắt đầu nhận focus: d không lớn hơn 2 m.
- Khoảng cách giữ focus cũ: d không lớn hơn 2,4 m.
- Nửa góc bắt đầu: 60 độ, tức a không nhỏ hơn 0,5.
- Nửa góc giữ: 75 độ, tức a không nhỏ hơn cos(75 độ).
- Phép so sánh biên là bao gồm biên. Ví dụ đúng 2 m vẫn ở vùng vào.

Hai vùng này tạo hysteresis: một vật vừa được chọn không mất focus chỉ vì nhân vật dao động nhẹ quanh ranh giới. Tuy nhiên, **vùng giữ không mở rộng tầm với của hành động**. Khi khay cũ ở 2,2 m, HUD có thể giữ tên khay và nói “Đến gần hơn”, nhưng không cung cấp hành động sẵn sàng.

Tương tự, hướng còn trong góc giữ nhưng đã ra khỏi góc vào sẽ tạo gợi ý “Quay về phía khay”. Điều này giữ tính liên tục của giao diện mà không âm thầm thay luật thực hiện.

### 3.3. Đường nhìn là một điều kiện riêng

Khoảng cách ngắn không chứng minh có thể tương tác xuyên qua tường. Một phép kiểm tra đường nhìn từ điểm cảm nhận của nhân vật tới điểm neo có thể loại vật bị che. Trong trò chơi nhìn từ trên xuống, không nhất thiết lấy vị trí camera làm gốc: camera có thể thấy qua mái nhưng nhân vật vẫn không tiếp cận được.

Nguyên mẫu nhận một Set chứa khóa của những khay đang bị che. Set này giả lập kết quả của adapter physics, không tính va chạm thật. Một khóa gồm ID và generation, chẳng hạn `a#1`, để thông tin che khuất cũ không tự áp cho một instance mới dùng lại ID.

Trong Godot 4.5, RayCast2D cho kết quả theo physics frame và có cơ chế cập nhật ngay khi cần. Layer, mask, ngoại lệ và loại collider được tính phải phù hợp phép kiểm tra. Không coi kết quả đã lưu là truy vấn mới sau khi đổi transform; đối chiếu hành vi cụ thể trong [tài liệu RayCast2D](https://docs.godotengine.org/en/4.5/classes/class_raycast2d.html).

Không có một ray duy nhất đúng cho mọi bàn ghế. Một điểm neo nằm trong collider của chính vật có thể làm ray chạm vật đó; adapter phải phân biệt “đã tới đúng đối tượng logic” với “bị vật khác chặn”. Với vùng tiếp cận rộng hoặc vật có nhiều mặt, cần chính sách probe phù hợp và kiểm tra trực quan. Mã số học của bài không chứng minh đã giải quyết các trường hợp hình học ấy.

## 4. Từ vùng phát hiện tới một đề nghị có ý nghĩa

### 4.1. Không ghép logic bằng tên node

Một vật nên có dữ liệu tương tác rõ ràng thay vì được nhận diện nhờ tên chứa “door” hay “pickup”. Ví dụ mô hình khay hạt gồm:

| Trường | Ý nghĩa | Điều kiện của nguyên mẫu |
|---|---|---|
| `id` | Danh tính logic trong registry hiện tại | Chuỗi không rỗng, không có ký tự # |
| `generation` | Phân biệt instance khi ID được tái dùng | Số nguyên an toàn, ít nhất 1 |
| `version` | Phiên bản đề nghị/hành động trên instance | Tăng khi dữ liệu liên quan thay đổi |
| `scene` | Cảnh sở hữu | Phải trùng scene đang chơi |
| `x, y` | Điểm neo trong world | Hữu hạn, đơn vị mét |
| `name, verb` | Tên vật và động từ | Văn bản để trình bày |
| `priority` | Ưu tiên thiết kế cục bộ | Số nguyên 0, 1 hoặc 2 |
| `uses` | Số lần còn lại trong mô hình | Số nguyên không âm |
| `active, busy` | Hoạt động và đang bận | Bị vô hiệu hoặc bận có ý nghĩa khác nhau |
| `requiredItem` | Điều kiện vật phẩm của luật chơi | null hoặc tên vật phẩm của ví dụ |

Registry không chứa hai instance cùng ID một lúc. Một renderer có thể có nhiều node con, nhưng chúng phải trả về cùng ID logic để không tạo nhiều gợi ý cho một khay.

`generation` không phải thời gian hệ thống. Nó cần được cấp tăng khi tái sử dụng ID trong cùng miền định danh. Chỉ đặt lại về 1 mà scene cũng không đổi sẽ làm mất bảo vệ chống tham chiếu nhầm instance.

`version` khác generation. Đổi hành động trên cùng một khay, thay điều kiện truy cập hoặc tiêu thụ một lượt dùng làm phiên bản thay đổi. Hợp đồng tích hợp yêu cầu mọi thay đổi liên quan tới đề nghị, gồm tên/động từ nếu chúng làm đổi nội dung người chơi xác nhận, đều tăng version. Vị trí và inventory được kiểm tra lại trực tiếp, không chỉ trông chờ version.

### 4.2. Hidden, disabled và ready

Một vật có thể ở ba trạng thái trình bày:

- **Hidden:** không trả đề nghị. Ví dụ vật không hoạt động, hết lượt, khác cảnh, ở ngoài vùng chấp nhận hoặc bị che.
- **Disabled:** vẫn trả đề nghị và lý do. Ví dụ focus cũ ở vùng giữ nhưng đã ngoài tầm với; khay đang bận; nhân vật thiếu thẻ.
- **Ready:** đáp ứng cả luật phát hiện và điều kiện thao tác hiện tại.

Không dùng disabled để giải thích mọi vật trong thế giới. Nếu hiển thị tất cả khay sau tường với lý do “bị che”, HUD sẽ vô tình tiết lộ vị trí ngoài chủ ý thiết kế. Trò chơi có thể chủ động cho biết một vật đã được khám phá trước đó, nhưng đó là một loại chỉ dẫn khác, không phải hệ quả tự động của detector.

Nguyên mẫu giữ các khay bị thiếu thẻ ở trạng thái disabled vì người chơi cần hiểu tại sao chúng chưa dùng được. Khay hết lượt biến mất khỏi hệ thống tương tác; hình ảnh của khay vẫn có thể còn trên bản đồ. “Không có đề nghị” không đồng nghĩa “xóa đối tượng khỏi scene”.

### 4.3. Thứ tự các điều kiện phải có chủ đích

Mã kiểm tra hình học trước lý do thiếu thẻ. Vì vậy, khay cũ ở 2,2 m nói “Đến gần hơn” thay vì “Cần thẻ xanh”. Sau khi đến gần, lý do thiếu thẻ mới xuất hiện. Thứ tự này phục vụ mục tiêu chỉ cho người chơi một bước tiếp theo rõ ràng.

Nếu một hành động cần nhiều điều kiện độc lập, có thể hiển thị danh sách ngắn thay vì một lý do. Dù chọn cách nào, commit vẫn kiểm tra toàn bộ điều kiện. Không được suy ra rằng chỉ cần sửa lý do đang hiển thị là hành động chắc chắn thành công.

Một hàm `offer` tốt là phép đánh giá không gây tác dụng phụ. Nó không trừ vật phẩm, phát âm thanh hoặc chạy hoạt ảnh. Có thể gọi nó để xem trước, sắp xếp hoặc kiểm tra lại mà không làm thay đổi trò chơi.

## 5. Xếp hạng và giữ focus ổn định

### 5.1. Trạng thái trước, điểm sau

Ta ưu tiên đề nghị ready hơn disabled. Trong mỗi nhóm, điểm càng cao càng tốt:

`score = 3 × priority + 2 × alignment + (1 - distance / 2)`

Trong vùng vào, phần hướng và khoảng cách kết hợp tối đa 3 điểm. Priority được giữ nhỏ, có phạm vi rõ ràng. Không dùng những số ưu tiên tùy ý như một triệu, vì về sau sẽ khó hiểu tại sao một khay xa luôn lấn át mọi thứ.

Điểm chỉ so sánh **sự phù hợp trong trò chơi**. Nó không phải xác suất ý định thật của người chơi. Các trọng số cần được chơi thử và điều chỉnh theo góc nhìn, kích thước vật, điều khiển và khả năng tiếp cận.

Khi hai đề nghị có điểm bằng nhau, so sánh ID theo thứ tự nhị phân của chuỗi. Nhờ vậy, thay đổi thứ tự query không đổi kết quả đầu tiên. Không dùng thứ tự tạo collider, địa chỉ bộ nhớ hoặc một hàm locale phụ thuộc thiết lập máy làm quy tắc ngầm.

### 5.2. Margin đổi focus

Sau khi đã có focus, giữ nó nếu:

1. Focus cũ vẫn được nguồn ứng viên trả về và qua điều kiện giữ.
2. Nó cùng trạng thái ready/disabled với ứng viên tốt nhất.
3. Điểm ứng viên tốt nhất không vượt điểm focus cũ quá 0,25.

Ví dụ A ở 1 m, thẳng phía trước, priority 0: score = 2,5. B ở 0,6 m có score = 2,7, chỉ hơn 0,2 nên chưa đổi. Khi B ở 0,4 m, score = 2,8, hơn 0,3 nên được chọn.

Điều kiện “cùng trạng thái” tránh một focus disabled chiếm chỗ của vật ready chỉ nhờ margin. Ngược lại, vật bị che, biến mất hoặc khác generation phải mất focus ngay; không trì hoãn loại bỏ chỉ để hình ảnh trông mượt.

Margin tạo tính phụ thuộc lịch sử có chủ đích. Bắt đầu từ focus rỗng có thể chọn B, còn đang focus A có thể giữ A trong một vùng hẹp. Vì vậy, bài kiểm thử thứ tự danh sách phải giữ cùng trạng thái ban đầu, thay vì so sánh hai lịch sử khác nhau rồi gọi đó là lỗi.

### 5.3. Cho phép chọn tường minh khi cần

Giữ focus ổn định không thay thế quyền lựa chọn của người chơi. Nếu nhiều khay xếp rất sát nhau, trò chơi có thể thêm nút “đối tượng kế tiếp”, danh sách tương tác hoặc con trỏ. Cách chọn tường minh cần vòng lặp và phản hồi dễ đoán; không bắt người chơi liên tục rung cần analog để tìm đúng vật.

Mẫu hiện tại chỉ có một focus tự động, chưa hiện thực danh sách nhiều hành động hay chu kỳ chuyển vật. Khi bổ sung, ticket phải ghi rõ ID và action được chọn. Một nút bấm không nên thực thi đồng thời mọi hành động nằm trong vùng.

### 5.4. Sơ đồ toàn chuỗi

```mermaid
flowchart TD
  A["Snapshot world hiện tại"] --> B["Nguồn ứng viên trong vùng giữ"]
  B --> C["Khử trùng ID và tra registry"]
  C --> D["Lọc scene, hoạt động, hình học, đường nhìn"]
  D --> E["Đề nghị ready hoặc disabled có lý do"]
  E --> F["Xếp trạng thái, điểm và ID"]
  F --> G["Giữ focus cũ nếu nằm trong margin"]
  G --> H["Mô hình gợi ý và ticket của focus"]
  H --> I["Cạnh nhấn action interact"]
  I --> J["Kiểm tra scene, serial, instance và version"]
  J --> K["Đánh giá điều kiện hiện tại lần nữa"]
  K --> L["Commit đúng một hiệu ứng rồi refresh"]
  J --> M["Từ chối lệnh cũ, không đổi đích"]
  K --> M
```

Sơ đồ mô tả quan hệ dữ liệu; các mũi tên không yêu cầu mỗi hộp chạy trên thread riêng. Nguyên mẫu xử lý đồng bộ trong một luồng mô phỏng để điểm kiểm tra và điểm commit liền nhau.

## 6. Gợi ý là một mô hình trình bày, không phải lệnh

### 6.1. Nội dung tối thiểu

Một gợi ý ready cần nêu được:

- **Thao tác:** ví dụ “Lấy thẻ hạt”, thay cho “Tương tác” mơ hồ.
- **Đối tượng:** ví dụ “Khay Cúc”, khớp đúng khay đang được viền.
- **Nút hiện tại:** lấy từ action map và thiết bị phù hợp, không gắn cứng F trong dữ liệu khay.
- **Cách kích hoạt:** nhấn một lần, giữ hay một chế độ thay thế đã được người chơi chọn.

Một gợi ý disabled vẫn cần tên vật và lý do có thể hành động được: “Khay Sen — Cần thẻ xanh”. Chỉ đổi màu xám mà giữ nguyên “Nhấn F” dễ khiến người chơi tưởng nút bị lỗi. Với những điều kiện không nên tiết lộ, dùng thông điệp thích hợp với luật khám phá của trò chơi.

Mô hình trả về từ detector nên gồm ID, trạng thái, mã action, tên, động từ và mã/lý do disabled. Renderer quyết định font, vị trí, icon và ngôn ngữ. Không dùng chuỗi đã dịch làm khóa logic.

### 6.2. Nhãn nút phải cập nhật theo binding

Người chơi có thể đổi F thành Enter. Tương tác vẫn sử dụng action `interact`; chỉ nhãn trình bày thay đổi. Nếu tay cầm được dùng, renderer cần tên hoặc biểu tượng nút phù hợp cấu hình thiết bị, cùng nhãn văn bản khi cần.

Trong Godot 4.5, InputMap tách action khỏi phím cụ thể; luồng InputEvent cũng cho phép GUI nhận và xử lý sự kiện trước gameplay khi tích hợp đúng callback. Đây là cơ sở để menu không vô tình kích hoạt hành động trong thế giới; xem [Using InputEvent](https://docs.godotengine.org/en/4.5/tutorials/inputs/inputevent.html).

Không sửa nhãn dựa trên mọi dao động nhỏ của thiết bị cuối cùng. Một gamepad bị drift nhẹ có thể làm HUD liên tục đổi biểu tượng giữa bàn phím và tay cầm. Chỉ đổi thiết bị trình bày theo tín hiệu có ý nghĩa và chính sách ổn định; việc nhận action vẫn độc lập với chính sách đó.

### 6.3. Dễ nhận biết mà không gây ồn

Viền vật và gợi ý phải chỉ cùng một focus, lấy từ cùng snapshot. Có thể thêm dấu hình học hoặc tên để không dựa hoàn toàn vào màu. Nếu dùng âm báo khi focus đổi, cần có tùy chọn và không phát lại ở mỗi frame.

Tăng cỡ chữ không được làm gợi ý tràn khỏi vùng an toàn hoặc che nút menu. Tên vật dài và bản dịch dài là dữ liệu kiểm thử thực tế, không phải ngoại lệ hiếm. Giao diện cần có cách xuống dòng hoặc bố trí lại thay vì chỉ thu nhỏ font.

Microsoft XAG 101 nhấn mạnh khả năng đọc và cấu hình trình bày chữ; XAG 103 bàn về truyền thông tin quan trọng qua nhiều kênh. Áp dụng vào khay hạt, có thể kết hợp tên, hình dạng viền và một thông báo đọc được theo lựa chọn của người chơi. Các đề xuất cụ thể của nguyên mẫu không tự chứng nhận đạt tiêu chuẩn; xem [XAG 101](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/101) và [XAG 103](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/103).

Nếu hỗ trợ đọc giao diện, đừng đưa chuỗi khoảng cách thay đổi liên tục vào vùng thông báo tự động. Chỉ thông báo khi đối tượng, hành động hoặc trạng thái có ý nghĩa thay đổi; cho phép người chơi yêu cầu đọc lại. Bản JavaScript chỉ cung cấp dữ liệu và khóa thay đổi, không hiện thực screen reader của nền tảng.

### 6.4. Focus trong world khác focus bàn phím của UI

Một nút trong menu có keyboard focus không phải khay được chú ý trong world. Khi menu chặn gameplay, detector phải không tạo đề nghị thao tác; khi xử lý lệnh cũng phải kiểm tra chặn một lần nữa.

Nhấn nút đóng menu có thể là cùng phím với interact. Một chính sách an toàn là UI tiêu thụ sự kiện đóng, còn gameplay chỉ nhận một cạnh nhấn mới sau đó. Không chỉ ẩn prompt trong một frame rồi cho phép lệnh cũ lọt qua.

Với thao tác giữ nút, cần thiết kế hủy khi mất focus, đổi cảnh hoặc mở menu. Cũng nên có lựa chọn nhập thay thế nếu phù hợp. XAG 107 thảo luận sự đa dạng cơ chế nhập và các rào cản của thao tác giữ hoặc lặp; nguyên mẫu chọn một lần nhấn để tránh thêm một giao thức tiến độ chưa cần thiết. [Tham khảo XAG 107](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/107).

## 7. Ticket, dữ liệu cũ và điểm commit

### 7.1. Ticket ghi điều người chơi đã được đề nghị

Ticket trong ví dụ là một bản sao nhỏ gồm:

`scene, serial, id, generation, version, action`

- `scene` ngăn lệnh ở cảnh cũ tác động cảnh mới.
- `serial` đổi khi focus hoặc trạng thái đề nghị có ý nghĩa đổi.
- `id + generation` ngăn trỏ nhầm instance sau khi tái dùng ID.
- `version` phát hiện dữ liệu đề nghị đã thay đổi mà UI chưa cập nhật.
- `action` bảo đảm ý định là đúng hành động đã nêu.

Đây không phải chữ ký mật mã hay capability bảo mật. Mã chạy cùng một tiến trình single-player và ticket có thể bị tạo thủ công. Mục đích là phát hiện sự không nhất quán do vòng cập nhật, lifecycle và sự kiện nhập bị cũ.

Không giữ con trỏ trực tiếp tới object trong UI rồi gọi phương thức bất kể object đã thoát scene. Dùng danh tính và tra registry hiện tại làm rõ điểm thất bại, đồng thời dễ kiểm thử hơn.

### 7.2. Serial không tăng chỉ vì khoảng cách thay đổi

Nếu vẫn là khay A, cùng version, trạng thái và lý do, đi từ 1,0 sang 1,1 m không phải một focus mới. Renderer có thể cập nhật vị trí biểu tượng mà không phát thông báo mới.

Serial tăng khi fingerprint đề nghị thay đổi. Fingerprint bao gồm ID, generation, version, trạng thái và lý do; không bao gồm điểm xếp hạng hay khoảng cách. Hợp đồng version đảm bảo thay động từ hoặc tên có ý nghĩa cũng được phát hiện.

Khi binding đổi, serial gameplay không cần đổi. Renderer có một revision riêng cho action map. Thông báo “nút tương tác đã đổi” là phản hồi của cài đặt, không phải bằng chứng đối tượng trong world đã thay.

### 7.3. Một cạnh nhấn, một ý định

Mỗi sự kiện logic có `seq` nguyên dương tăng dần trong đời controller. Một seq không được xử lý lại. Sự kiện key-repeat hoặc release không thực hiện hành động; chúng vẫn tiêu thụ seq đã được đọc trong mô hình.

Không reset seq về 1 chỉ vì chuyển cảnh trong khi còn giữ controller cũ. Nếu khởi tạo một controller mới, phải bảo đảm hàng đợi nhập của controller trước không được chuyển sang nó. Điều này là hợp đồng lifecycle, không phải thứ serial của gợi ý tự giải quyết.

Ví dụ không lưu cả lịch sử seq; nó chỉ giữ số lớn nhất nên yêu cầu luồng sự kiện đến đúng thứ tự. Với nguồn sự kiện có thể đến lệch thứ tự, phải chọn giao thức phù hợp thay vì tái sử dụng nguyên xi biến `lastInputSeq`.

### 7.4. Kiểm tra lại không có nghĩa là chọn lại

Khi press tới, mã so ticket với focus đang trình bày, tra instance, kiểm tra version rồi gọi `offer` với ngưỡng vào. Nó không gọi “chọn vật tốt nhất rồi thực hiện vật đó”.

Nếu A biến mất và B đang ở gần, một lệnh cũ dành cho A bị từ chối. Sau đó giao diện có thể refresh để đề nghị B; người chơi cần nhấn lần mới. Phản hồi này chậm hơn cách tự thay thế một lệnh nhưng giữ đúng ý định và tránh lấy nhầm vật.

Bản mẫu commit giảm `uses`, tăng version và ghi một effect vào mảng trong cùng luồng. Nó không làm mạng, animation callback hoặc thao tác bất đồng bộ giữa kiểm tra và ghi. Nếu engine thật đưa một phần vào hàng đợi, cần xác định dữ liệu nào được khóa/chụp lại và thời điểm revalidate ở nơi sở hữu luật chơi.

Một callback thất bại sau khi đã trừ inventory có thể cần hoàn tác hoặc một cơ chế giao dịch riêng. Bài này không tuyên bố giải quyết atomicity nhiều hệ thống. Trước khi thêm tính năng, hãy giữ commit tối thiểu ở mô phỏng và tách phản hồi hình ảnh không quyết định luật chơi.

## 8. Ví dụ hoàn chỉnh: chọn khay và từ chối gợi ý cũ

### 8.1. Dữ kiện cảnh

Nhân vật bắt đầu tại (0, 0), hướng dương X. Khay Cúc A tại (1, 0), sẵn sàng và còn một lượt. Khay Sen B tại (1,2; 0), cần “thẻ xanh”, hiện người chơi chưa có. Cả hai ở scene 1, generation 1, version 1, priority 0 và không bị che.

Do ready đứng trước disabled, focus đầu là Cúc. Khi nhấn F một lần, chỉ Cúc giảm lượt từ 1 xuống 0. Sau refresh, Cúc không còn đề nghị; Sen xuất hiện ở trạng thái disabled với lý do thiếu thẻ. Nhãn nút được truyền từ renderer; đổi binding sang Enter không sửa dữ liệu khay.

Những quyết định thiết kế đáng chú ý:

1. **Registry theo ID:** adapter physics và HUD gặp nhau qua cùng danh tính, không phụ thuộc cây node.
2. **Đánh giá không gây hiệu ứng:** có thể gọi lại `offer` khi press mà không nhân đôi việc lấy thẻ.
3. **Hysteresis chỉ dành cho focus:** ngoài 2 m không được cấp ticket ready, dù tên khay còn được giữ.
4. **Không tin HUD cũ:** thay inventory, vật cản, version, generation hoặc scene đều được kiểm tra đúng tầng trước commit.
5. **Mô hình nhập tăng dần:** một event seq cũ không thể lấy thêm lượt sau khi focus đã refresh.
6. **Backend hình học được tách:** Set bị che là dữ liệu thử, không giả làm kết quả va chạm đã đo.

### 8.2. Chạy chương trình

Chép toàn bộ khối dưới vào một file JavaScript do bạn tự tạo trong dự án thử, ví dụ `interaction-demo.js`, rồi chạy `node interaction-demo.js`. Mã không yêu cầu cài package. Các kiểm thử cuối khối là một phần của ví dụ, không cần tự đoán cách tạo dữ liệu.

```javascript
"use strict";

// Mô hình một người chơi, đơn vị world là mét, thời gian theo tick mô phỏng.
// Không gọi physics engine, DOM, âm thanh hoặc mạng.
const CFG = Object.freeze({
  enterRange: 2,
  leaveRange: 2.4,
  enterCos: 0.5,
  leaveCos: Math.cos(75 * Math.PI / 180),
  switchMargin: 0.25
});
const key = e => e.id + "#" + e.generation;
const copyTicket = t => t ? {...t} : null;
const lexical = (a, b) => a < b ? -1 : a > b ? 1 : 0;

function finite(n, label) {
  if (!Number.isFinite(n)) throw new Error("Số không hữu hạn: " + label);
}
function validatePlayer(p) {
  finite(p.x, "player.x"); finite(p.y, "player.y");
  finite(p.fx, "player.fx"); finite(p.fy, "player.fy");
  if (Math.hypot(p.fx, p.fy) < 1e-9) throw new Error("Hướng nhìn bằng 0");
  if (!(p.items instanceof Set)) throw new Error("items phải là Set");
}
function validateEntity(e) {
  if (typeof e.id !== "string" || e.id.length === 0 ||
      e.id.includes("#")) throw new Error("id không hợp lệ");
  if (!Number.isSafeInteger(e.generation) || e.generation < 1 ||
      !Number.isSafeInteger(e.version) || e.version < 1)
    throw new Error("generation/version không hợp lệ");
  finite(e.x, "entity.x"); finite(e.y, "entity.y");
  if (!Number.isInteger(e.priority) || e.priority < 0 || e.priority > 2)
    throw new Error("priority phải trong 0..2");
  if (!Number.isSafeInteger(e.uses) || e.uses < 0)
    throw new Error("uses không hợp lệ");
  if (typeof e.name !== "string" || typeof e.verb !== "string")
    throw new Error("Thiếu nhãn");
}
function makeEntity(id, x, y, more = {}) {
  const e = {
    id, generation: 1, version: 1, x, y,
    name: "Khay hạt " + id, verb: "Lấy thẻ hạt",
    priority: 0, uses: 1, active: true, busy: false,
    scene: 1, requiredItem: null, ...more
  };
  validateEntity(e);
  return e;
}
function makeWorld(entities = []) {
  const world = {
    scene: 1, entities: new Map(), blocked: new Set(),
    player: {x: 0, y: 0, fx: 1, fy: 0, active: true,
             modal: false, items: new Set()},
    effects: []
  };
  for (const e of entities) {
    validateEntity(e);
    if (world.entities.has(e.id)) throw new Error("Trùng id");
    world.entities.set(e.id, e);
  }
  return world;
}
// Adapter thật thay vòng quét bằng Area/query, nhưng phải trả đủ ứng viên.
// Đây là broad phase minh họa, O(N), không phải spatial index.
function broadIds(world) {
  const p = world.player;
  validatePlayer(p);
  return [...world.entities.values()]
    .filter(e => e.scene === world.scene &&
      Math.hypot(e.x - p.x, e.y - p.y) <= CFG.leaveRange)
    .map(e => e.id);
}
function offer(world, e, retain = false) {
  const p = world.player;
  validatePlayer(p);
  validateEntity(e);
  if (!p.active || p.modal || !e.active || e.uses === 0 ||
      e.scene !== world.scene) return null;
  const dx = e.x - p.x, dy = e.y - p.y;
  const d = Math.hypot(dx, dy), f = Math.hypot(p.fx, p.fy);
  // Cùng vị trí: coi là nằm trong góc, tránh chia cho 0.
  const dot = d < 1e-9 ? 1 :
    Math.max(-1, Math.min(1, (dx * p.fx + dy * p.fy) / (d * f)));
  const range = retain ? CFG.leaveRange : CFG.enterRange;
  const minCos = retain ? CFG.leaveCos : CFG.enterCos;
  if (d > range || dot < minCos || world.blocked.has(key(e))) return null;
  let reason = "";
  // Vùng giữ focus KHÔNG mở rộng quyền thực hiện hành động.
  if (d > CFG.enterRange) reason = "Đến gần hơn";
  else if (dot < CFG.enterCos) reason = "Quay về phía khay";
  else if (e.busy) reason = "Khay đang được sử dụng";
  else if (e.requiredItem && !p.items.has(e.requiredItem))
    reason = "Cần " + e.requiredItem;
  return {
    id: e.id, generation: e.generation, version: e.version,
    state: reason ? "disabled" : "ready", reason,
    name: e.name, verb: e.verb, distance: d,
    score: e.priority * 3 + dot * 2 + (1 - d / CFG.enterRange)
  };
}
function ordered(a, b) {
  const tier = v => v.state === "ready" ? 1 : 0;
  return tier(b) - tier(a) || b.score - a.score || lexical(a.id, b.id);
}
function fingerprint(v) {
  return v ? JSON.stringify([v.id, v.generation, v.version, v.state, v.reason]) : "";
}
class Interaction {
  constructor() {
    this.view = null;
    this.scene = null;
    this.serial = 0;
    this.lastInputSeq = 0;
  }
  refresh(world, ids = broadIds(world)) {
    const old = this.scene === world.scene ? this.view : null;
    const offers = [];
    for (const id of new Set(ids)) {
      const e = world.entities.get(id);
      if (!e) continue;
      const retain = !!old && old.id === e.id &&
        old.generation === e.generation;
      const v = offer(world, e, retain);
      if (v) offers.push(v);
    }
    offers.sort(ordered);
    let next = offers[0] || null;
    const previous = old && offers.find(v =>
      v.id === old.id && v.generation === old.generation);
    if (previous && next && previous.state === next.state &&
        next.score <= previous.score + CFG.switchMargin) next = previous;
    const changed = this.scene !== world.scene ||
      fingerprint(next) !== fingerprint(this.view);
    if (changed) this.serial++;
    this.scene = world.scene;
    this.view = next ? {
      ...next, serial: this.serial, scene: world.scene, action: "interact"
    } : null;
    return this.view;
  }
  ticket() {
    const v = this.view;
    return v && v.state === "ready" ? {
      scene: v.scene, serial: v.serial, id: v.id,
      generation: v.generation, version: v.version, action: v.action
    } : null;
  }
  press(world, ticket, event) {
    const reject = reason => ({ok: false, reason});
    if (!Number.isSafeInteger(event.seq) || event.seq < 1)
      return reject("bad-input");
    if (event.seq <= this.lastInputSeq) return reject("duplicate");
    // Ghi nhận một event logic đã đọc, kể cả khi không thể hành động.
    this.lastInputSeq = event.seq;
    if (event.phase !== "pressed" || event.repeat) return reject("not-edge");
    if (!ticket || !this.view) return reject("no-focus");
    const v = this.view;
    if (ticket.scene !== world.scene || ticket.scene !== this.scene ||
        ticket.serial !== v.serial || ticket.id !== v.id ||
        ticket.generation !== v.generation || ticket.action !== "interact")
      return reject("stale-focus");
    const e = world.entities.get(ticket.id);
    if (!e || e.generation !== ticket.generation) return reject("gone");
    if (e.version !== ticket.version) return reject("changed");
    // Query mới theo world hiện tại. Không tin view hoặc ticket cũ.
    const current = offer(world, e, false);
    if (!current || current.state !== "ready") {
      this.refresh(world);
      return reject(current ? current.reason : "unavailable");
    }
    // Commit đồng bộ trong mô hình học tập, không có await/callback bên ngoài.
    e.uses--;
    e.version++;
    world.effects.push({scene: world.scene, id: e.id,
      generation: e.generation, inputSeq: event.seq});
    this.refresh(world);
    return {ok: true, id: e.id};
  }
}
function hintText(view, binding = "F") {
  if (!view) return "";
  return view.state === "ready"
    ? "Nhấn " + binding + ": " + view.verb + " — " + view.name
    : view.name + " — " + view.reason;
}

let checks = 0;
function check(condition, label) {
  checks++;
  if (!condition) throw new Error("FAIL: " + label);
}
function near(a, b, label) {check(Math.abs(a - b) < 1e-10, label);}
function edge(seq) {return {seq, phase: "pressed", repeat: false};}
function throws(fn, label) {
  let did = false;
  try {fn();} catch {did = true;}
  check(did, label);
}
function tests() {
  const a = makeEntity("a", 1, 0), b = makeEntity("b", 1.2, 0);
  const w = makeWorld([a, b]), c = new Interaction();
  check(c.refresh(w).id === "a", "chọn gần hơn trong cùng tier");
  near(c.view.score, 2.5, "điểm a");
  const t = copyTicket(c.ticket());
  for (let n = 0; n < 1000; n++) {
    const ids = n % 2 ? ["b", "a", "a", "missing"] : ["a", "b"];
    check(c.refresh(w, ids).id === "a", "không lệ thuộc thứ tự query");
    check(c.ticket().serial === t.serial, "không phát focus event mỗi frame");
  }
  b.x = 0.6;
  check(c.refresh(w).id === "a", "lợi 0.2 chưa vượt margin");
  b.x = 0.4;
  check(c.refresh(w).id === "b", "lợi 0.3 vượt margin");
  check(c.press(w, t, edge(1)).reason === "stale-focus", "không chuyển đích âm thầm");
  const tb = copyTicket(c.ticket());
  check(c.press(w, tb, edge(2)).ok, "commit đúng đối tượng hiện tại");
  check(b.uses === 0 && a.uses === 1 && w.effects.length === 1, "đúng một hiệu ứng");
  check(c.press(w, tb, edge(2)).reason === "duplicate", "không phát lại event");
  check(c.view.id === "a", "quay về a sau khi b hết");

  const r = makeWorld([makeEntity("r", 1.9, 0)]);
  const cr = new Interaction();
  cr.refresh(r);
  r.entities.get("r").x = 2.2;
  check(cr.refresh(r).state === "disabled", "giữ focus nhưng không tăng reach");
  check(cr.ticket() === null, "disabled không cấp ticket");
  r.entities.get("r").x = 2.40001;
  check(cr.refresh(r) === null, "rời hẳn vùng giữ");
  r.entities.get("r").x = 2;
  check(cr.refresh(r).state === "ready", "biên vào đóng");
  r.entities.get("r").x = 0;
  near(cr.refresh(r).score, 3, "cùng tọa độ hữu hạn");
  r.player.fx = 0;
  throws(() => cr.refresh(r), "hướng 0 bị báo lỗi");

  const q = makeWorld([makeEntity("q", 1, 0, {requiredItem: "thẻ xanh"})]);
  const cq = new Interaction();
  check(cq.refresh(q).reason === "Cần thẻ xanh", "giải thích thiếu điều kiện");
  q.player.items.add("thẻ xanh");
  check(cq.refresh(q).state === "ready", "thay inventory được phản ánh");
  const tq = copyTicket(cq.ticket());
  q.player.items.clear(); // Không gọi refresh: mô phỏng UI bị cũ.
  check(!cq.press(q, tq, edge(1)).ok && q.effects.length === 0,
        "kiểm tra quyền hiện tại lúc nhấn");
  q.player.items.add("thẻ xanh");
  cq.refresh(q);
  const tq2 = copyTicket(cq.ticket());
  q.blocked.add("q#1");
  check(!cq.press(q, tq2, edge(2)).ok && q.effects.length === 0,
        "vật cản mới làm ticket cũ vô hiệu");
  q.blocked.clear(); cq.refresh(q);
  const tq3 = copyTicket(cq.ticket());
  q.entities.get("q").version++;
  check(cq.press(q, tq3, edge(3)).reason === "changed", "offer version thay đổi");
  cq.refresh(q);
  const tq4 = copyTicket(cq.ticket());
  q.entities.set("q", makeEntity("q", 1, 0, {generation: 2}));
  check(cq.press(q, tq4, edge(4)).reason === "gone", "id tái dùng khác generation");
  cq.refresh(q);
  const tq5 = copyTicket(cq.ticket());
  q.scene = 2;
  check(cq.press(q, tq5, edge(5)).reason === "stale-focus", "khác scene");
  check(q.effects.length === 0, "không hiệu ứng trong mọi lần từ chối");

  const m = makeWorld([makeEntity("m", 1, 0, {uses: 3})]);
  const cm = new Interaction(); cm.refresh(m);
  const tm = copyTicket(cm.ticket());
  check(cm.press(m, tm, {seq: 1, phase: "pressed", repeat: true}).reason ===
        "not-edge", "bỏ key-repeat");
  m.player.modal = true;
  check(!cm.press(m, tm, edge(2)).ok, "modal chặn thao tác");
  m.player.modal = false; cm.refresh(m);
  const tm2 = copyTicket(cm.ticket());
  m.player.x = 10;
  check(!cm.press(m, tm2, edge(3)).ok, "di chuyển trước commit");
  m.player.x = 0; cm.refresh(m);
  check(cm.press(m, cm.ticket(), edge(4)).ok && m.effects.length === 1,
        "sau refresh mới được nhấn lại");
  check(hintText(cm.view, "Enter").includes("Nhấn Enter"), "nhãn theo binding");
  check(!hintText(cm.view, "Enter").includes("Nhấn F:"), "không hardcode F");

  // Sweep 2D: mọi ticket ready phải đúng hình học vào và chưa bị che.
  const s = makeWorld([makeEntity("s", 0, 0, {uses: 5})]);
  const cs = new Interaction();
  for (let ix = -24; ix <= 24; ix++) {
    for (let iy = -24; iy <= 24; iy++) {
      const e = s.entities.get("s"); e.x = ix / 10; e.y = iy / 10;
      const v = cs.refresh(s);
      const ticket = cs.ticket();
      const d = Math.hypot(e.x, e.y);
      const dot = d < 1e-9 ? 1 : e.x / d;
      check(!ticket || (d <= 2 && dot >= 0.5), "ticket thỏa vùng vào");
      check(!v || d <= 2.4, "focus nằm trong vùng giữ");
    }
  }
  throws(() => makeWorld([makeEntity("z", 0, 0),
                          makeEntity("z", 1, 0)]), "từ chối trùng id");
  throws(() => makeEntity("bad", NaN, 0), "từ chối NaN");
  throws(() => makeEntity("bad", 0, 0, {priority: 3}), "priority bị chặn");
}
tests();
const demo = makeWorld([
  makeEntity("a", 1, 0, {name: "Khay Cúc"}),
  makeEntity("b", 1.2, 0, {name: "Khay Sen", requiredItem: "thẻ xanh"})
]);
const interactor = new Interaction();
interactor.refresh(demo);
const before = hintText(interactor.view, "F");
const result = interactor.press(demo, copyTicket(interactor.ticket()), edge(1));
console.log(JSON.stringify({
  checks, before, result,
  after: hintText(interactor.view, "Enter"),
  effects: demo.effects.length
}, null, 2));

```

Kết quả của chương trình:

```json
{
  "checks": 6834,
  "before": "Nhấn F: Lấy thẻ hạt — Khay Cúc",
  "result": {
    "ok": true,
    "id": "a"
  },
  "after": "Khay Sen — Cần thẻ xanh",
  "effects": 1
}
```

Con số kiểm tra đếm số lần gọi điều kiện xác nhận trong chương trình, gồm phép quét nhiều tọa độ và thứ tự đầu vào. Nó không đo độ phủ tổng thể, tốc độ engine, độ dễ dùng hoặc mức tiếp cận của sản phẩm. Số lượng lớn không thay cho việc chỉ ra mỗi nhóm kiểm thử bảo vệ hợp đồng nào.

### 8.3. Cách đọc các nhánh từ chối

`stale-focus` có thể xuất hiện trước `changed` nếu một lần refresh đã cập nhật serial do version thay đổi. Ngược lại, nếu version trên entity thay đổi mà chưa refresh HUD, lỗi đi tới nhánh `changed`. Hai kết quả có cùng mục tiêu không commit lệnh dựa trên đề nghị cũ, nhưng cho biết thứ tự sự kiện khác nhau.

`gone` không chỉ có nghĩa registry không còn ID. Nếu ID vẫn tồn tại nhưng generation đã khác, instance mà người chơi được đề nghị cũng đã mất. Không chuyển ticket sang instance mới chỉ vì tên khay trông giống nhau.

`duplicate` là kết quả của seq đã được đọc, kể cả nếu lần đọc trước bị từ chối vì thiếu thẻ. Khi người chơi lấy được thẻ sau đó, cần một lần nhấn mới với seq mới. Giữ nguyên event cũ trong hàng đợi rồi thử tới khi thành công có thể tạo tác động ngoài ý định.

Các lý do dành cho log như `stale-focus` không nhất thiết hiện nguyên văn trên HUD. Người chơi có thể nhận “Đối tượng đã thay đổi” hoặc chỉ được cập nhật gợi ý, tùy tình huống. Không phát âm báo lỗi chói tai cho mọi lần một vật vừa rời phạm vi.

## 9. Đưa mô hình vào engine mà không đổi nghĩa

### 9.1. Một nguồn ứng viên đủ và có giới hạn rõ

Trong Godot 4.5, Area2D có thể theo dõi vật vào/ra vùng và cung cấp tập overlap; kết quả overlap được cập nhật theo bước physics, không phải mọi lần sửa vị trí tùy ý. Khi tích hợp, dùng tín hiệu hoặc snapshot đúng nhịp và luôn xử lý đối tượng đã bị hủy. [Tài liệu Area2D](https://docs.godotengine.org/en/4.5/classes/class_area2d.html) mô tả hành vi của lớp này.

Không gửi collider trực tiếp qua mọi tầng. Adapter chuyển collider hoặc owner sang một ID tương tác; tập ứng viên khử trùng ID trước khi tính đề nghị. Nếu một cái bàn có sáu shape, nó vẫn chỉ được đánh giá một lần trong một đợt chọn.

Phạm vi broad phase phải bao gồm vùng giữ 2,4 m, không chỉ vùng vào 2 m. Nếu adapter chỉ trả vật trong 2 m, focus vừa bước ra 2,01 m đã bị loại khỏi danh sách và hysteresis giữ không bao giờ có cơ hội hoạt động.

Ví dụ quét toàn registry là O(N). Một spatial index giúp giảm ứng viên thông thường, nhưng bài không chứng minh giới hạn chi phí của index trong mọi bố trí. Nếu giới hạn số kết quả của query, phải có chính sách khi bị cắt. Sắp xếp thật tốt 16 ID không thể tìm ra khay hợp lý nhất nếu khay ấy bị loại trước khi xếp.

Có thể phân chia cảnh, query nhiều ô, tiếp tục truy vấn qua trang kết quả hoặc xác định một chính sách chọn cục bộ có giới hạn. Dù chọn cách nào, log phải cho biết có cắt tập ứng viên hay không. Đừng công bố đã chọn “tốt nhất toàn vùng” khi chỉ xét một mẫu không bảo đảm.

### 9.2. Cùng một nhịp dữ liệu

Một lịch cập nhật single-player dễ kiểm soát gồm:

1. Thu sự kiện nhập và để UI xử lý sự kiện thuộc UI.
2. Cập nhật mô phỏng nhân vật, vật thể và điều kiện nhiệm vụ.
3. Lấy snapshot query/đường nhìn nhất quán với physics của engine.
4. Refresh focus và mô hình gợi ý.
5. Với lệnh interact chưa bị UI tiêu thụ, gắn danh tính focus đã nêu và revalidate tại điểm thực hiện.
6. Xuất trạng thái kết quả cho renderer; renderer không tự thay focus.

Có engine dùng nhiều nhịp vật lý/render, nên không thể áp lịch này bằng cách đặt mọi hàm vào một callback bất kỳ. Điều cần giữ là biết snapshot nào cung cấp gợi ý và trạng thái nào được dùng khi commit. Vật thể nội suy trên màn hình có thể khác vị trí mô phỏng một lượng nhỏ; tránh dùng transform nội suy làm nguồn luật chơi mà không có chủ đích.

Một lệnh bắt từ UI cũ có thể bị từ chối dù trông như người chơi vừa chạm đúng nút. Đó là tín hiệu cần xem lại thời điểm lấy ticket và chuyển lệnh, không phải lý do bỏ toàn bộ kiểm tra cũ. Ưu tiên lấy lệnh từ action gameplay và snapshot trình bày đúng của controller; với nút on-screen, lưu ticket rõ ràng và xử lý trường hợp từ chối nhẹ nhàng.

### 9.3. Dọn vòng đời

Khi scene kết thúc:

- Dừng xuất prompt và thông báo mới cho scene cũ.
- Vô hiệu lệnh input còn chờ mang epoch cũ.
- Gỡ đăng ký hoặc xóa registry, vùng overlap và trạng thái che của cảnh đó.
- Hủy tiến độ thao tác giữ nếu dự án đã thêm nó.
- Không tái dùng generation khi một ID được cấp cho instance khác trong cùng miền.
- Khởi tạo detector mới chỉ khi nguồn nhập và hàng đợi cũng đã có ranh giới đời mới rõ ràng.

Một vật bị ẩn đồ họa chưa chắc đã rời registry. Ngược lại, một object bị hủy có thể vẫn còn ID trong cache overlap của một tick. Mã luôn tra lại Map và bỏ ID không còn tồn tại; adapter vẫn cần sửa nguồn cache để tránh công việc thừa.

Khi tạm dừng, quyết định rõ gợi ý được ẩn, giữ tĩnh hay chuyển sang UI menu. Dù trình bày kiểu nào, điểm commit phải chặn thao tác gameplay nếu trạng thái tạm dừng không cho phép. Chỉ đặt opacity bằng 0 không thay đổi luật.

### 9.4. Dữ liệu bản địa hóa và trình bày web

Trong sản phẩm thật, lưu `verbKey`, `nameKey` và `reasonKey` thay cho câu tiếng Việt cố định. Renderer tra bảng ngôn ngữ và định dạng theo locale. Tránh ghép tên biến vào chuỗi bằng nhiều mảnh nếu ngữ pháp ngôn ngữ có thể khác nhau.

Nếu làm bản web, nội dung tên khay cần được chèn như văn bản, ví dụ qua API tương đương `textContent`, không tự coi nó là HTML. Đây là ranh giới dữ liệu/UI; ví dụ chỉ trả chuỗi nên không thử nghiệm DOM, nhãn accessibility hay khả năng đọc của trình đọc màn hình.

Khoảng cách d là mét world. Nếu muốn hiển thị số mét hoặc đặt gợi ý trên màn hình, dùng hai bước riêng: định dạng đơn vị và phép chiếu world-to-screen. Không so khoảng cách pixel với ngưỡng 2 m. Ở camera có zoom, cùng 100 pixel có thể tương ứng nhiều khoảng cách world khác nhau.

## 10. Chơi thử để xác minh ý nghĩa của gợi ý

Các test số học không cho biết người chơi có hiểu đúng khay nào sẽ được dùng. Một phiên thử thủ công cho nguyên mẫu nên dùng cảnh đơn giản với các tình huống có thể lặp lại:

| Tình huống | Việc cần quan sát | Bằng chứng nên giữ |
|---|---|---|
| Hai khay sát nhau | Người chơi dự đoán đúng khay trước khi nhấn không? | Focus ID, gợi ý và effect ID của cùng lần thử |
| Đi dọc ranh giới 2 m | Tên có nhấp nháy hay tự thực hiện ngoài tầm không? | Đồ thị d, state và serial theo tick |
| Mở menu khi prompt đang hiện | Một nút đóng menu có lấy thẻ ngoài ý muốn không? | Luồng sự kiện UI/gameplay và input seq |
| Thiếu thẻ rồi lấy được thẻ | Lý do có rõ, chuyển ready có dễ nhận biết không? | Snapshot inventory, view và phản hồi |
| Bàn phím đổi sang tay cầm | Nhãn có khớp nút thực tế, có dao động do drift không? | Binding revision và thiết bị đã chọn |
| Cỡ chữ lớn, tên dài | Tên vật, động từ và nút có bị che/cắt không? | Ảnh ở kích thước cửa sổ và tỷ lệ UI đã dùng |
| Không phân biệt được màu viền | Còn phân biệt focus và disabled không? | Quan sát với nhãn/hình dạng thay thế |
| Không nghe được âm báo | Có mất thông tin thiết yếu nào không? | Kết quả nhiệm vụ chỉ dựa trên kênh còn lại |
| Hủy vật rồi tạo ID cũ | Prompt cũ có gắn nhầm instance không? | Scene, generation, serial và kết quả press |

Không yêu cầu người thử tiếp tục khi họ thấy khó chịu vì hiệu ứng hoặc mệt mỏi. Không suy ra một thiết kế dùng được với mọi người chỉ từ vài lượt thử thuận lợi. Mục tiêu là tìm và sửa rào cản cụ thể, không gán nhãn năng lực cho người chơi.

Nếu hỗ trợ đọc gợi ý, kiểm tra việc thông báo bị ngắt, việc đọc lại theo yêu cầu và độ ồn khi đi qua nhiều vật. Một hàng đợi phát mọi thay đổi focus mà không hủy thông tin lỗi thời có thể đọc tên khay cũ sau khi người chơi đã đứng trước khay mới.

Với trò chơi có nhiều cửa sổ HUD, xác định ai sở hữu vùng thông báo. Không để prompt tương tác, nhiệm vụ và phụ đề cùng tranh nhau ghi một chuỗi mỗi frame. Những hệ thống ấy có thể có mức ưu tiên và giao thức thông báo khác nhau.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể kiểm tra | Cách sửa trong phạm vi mô hình |
|---|---|---|
| Prompt hiện xuyên tường | Chỉ kiểm tra khoảng cách; mask bỏ sót vật cản | Tách probe đường nhìn, kiểm tra layer và khóa instance |
| Prompt đổi khay dù nhân vật đứng yên | Query không ổn định, hòa điểm không có tie-break | Sắp theo trạng thái, điểm rồi ID xác định |
| Focus mất ngay ở 2,01 m | Broad phase chỉ phủ vùng vào | Trả đủ ID trong vùng giữ 2,4 m |
| Vẫn lấy thẻ ở 2,2 m | Dùng ngưỡng giữ để cấp quyền hành động | Đánh giá commit theo vùng vào; ngoài vùng thì disabled |
| Khay không có thẻ luôn che khay dùng được | Cộng điểm mà không phân tầng ready/disabled | Ưu tiên ready trước rồi mới so điểm |
| Nhấn một lần lấy nhiều thẻ | Đọc “đang giữ” mỗi frame hoặc hai nơi nhận cùng event | Chuẩn hóa cạnh nhấn, một controller sở hữu lệnh và seq |
| Đóng menu đồng thời lấy thẻ | Gameplay bỏ qua trạng thái modal hoặc UI chưa tiêu thụ event | Kiểm tra ở cả tuyến input và commit |
| Hiển thị F sau khi đổi phím | Chuỗi prompt gắn cứng vào entity | Renderer tra action map hiện tại |
| Lệnh cũ dùng một vật mới cùng ID | Không phân biệt generation | So ID và generation; quy định cấp generation khi tái sử dụng |
| UI đã đổi nhưng lệnh cũ vẫn chạy | Ticket thiếu serial hoặc version | So ticket với view hiện tại và instance hiện tại |
| Dữ liệu score thành NaN | Hướng bằng 0 hoặc tọa độ không hữu hạn | Kiểm tra đầu vào, quy định trường hợp trùng điểm |
| Âm báo hoặc lời đọc lặp liên tục | Phát theo render frame thay vì thay đổi ngữ nghĩa | Dùng fingerprint/serial và chính sách hủy thông báo cũ |
| Tối ưu query làm chọn sai | Bộ đệm ứng viên bị cắt nhưng không được báo | Đo candidate count/truncation, sửa query hoặc hạ lời cam kết |
| Viền ở A nhưng chữ tên B | Hai thành phần tự chọn focus khác nhau | Cùng nhận một mô hình view, không tự query lại |
| Được phép theo gợi ý nhưng commit thất bại | Điều kiện đổi giữa hai thời điểm | Giữ revalidation; sửa nhịp hoặc phản hồi, không bỏ kiểm tra |

Khi điều tra, ghi những dữ liệu vừa đủ: scene, tick, ID/generation, state, lý do, score, serial, input seq và kết quả. Với nội dung do người chơi tạo, không cần ghi toàn bộ văn bản tên hay dữ liệu cá nhân để xác định lỗi focus. Giới hạn bộ đệm trace và cho phép bật trong bản phát triển; log vô hạn cũng có thể trở thành lỗi hiệu năng.

Một trace có ích có thể nói “seq 42 mang serial 7 của A#1; view hiện tại serial 8 của B#1; không commit”. Nó giải thích được cả ý định và trạng thái. Trace chỉ ghi “press failed” không cho biết có cần sửa detector, UI hay lifecycle.

## 12. Bài thực hành

Các bài dưới độc lập. Trừ khi đề nói khác, mỗi bài khởi tạo world/controller mới, scene 1, nhân vật tại (0, 0), hướng (1, 0), không modal, mọi vật active, không busy, không bị che, generation/version đều bằng 1. Mỗi khay còn 1 lượt và priority 0. Dùng đúng CFG trong chương trình; không lấy trạng thái cuối của bài trước làm đầu bài sau.

### Bài 1 — Lọc trước khi xếp điểm

Tạo năm khay:

| ID | Điểm neo | Điều kiện thêm |
|---|---|---|
| a | (1, 0) | Không |
| b | (1.2, 0) | Không |
| c | (0, 1) | Không |
| d | (1, 0) | Cần thẻ xanh, nhân vật chưa có |
| e | (2.1, 0) | Không |

Khởi đầu chưa có focus, nguồn query trả đủ cả năm ID. Tính trạng thái đề nghị của từng khay, điểm của a, b và d, rồi xác định focus. Sau đó xét riêng e: nếu e đang là focus cũ từ tick trước và các khay khác không được trả về trong lượt này, nó có thể được giữ ở trạng thái nào? Có được cấp ticket không?

Sản phẩm nộp: một bảng trạng thái và kết luận giải thích sự khác nhau giữa vùng vào và vùng giữ.

### Bài 2 — Biên đổi focus

World chỉ có a và b, đều ready và thẳng trước nhân vật. A ở (1, 0), đã là focus. Lần lượt đặt B tại (0.6, 0), (0.5, 0), (0.4, 0), refresh sau mỗi thay đổi. A không đổi vị trí.

Tính điểm hai khay ở mỗi bước, xác định khi nào đổi focus và vì sao trường hợp đúng margin không đổi. Sau đó tạo một world độc lập: chỉ có A ở (1.9, 0), refresh để lấy focus A; chuyển A sang (2.2, 0), thêm B mới ready ở (1.9, 0) rồi refresh lần nữa. Giải thích tại sao không giữ A chỉ vì có hysteresis.

Sản phẩm nộp: bảng ba bước và một giải thích theo tier, không chỉ nói “vì B gần hơn”.

### Bài 3 — Inventory đổi khi prompt còn cũ

Tạo q ở (1, 0), còn 2 lượt, cần thẻ xanh. Nhân vật ban đầu có thẻ. Refresh và sao chép ticket T. Thực hiện đúng chuỗi:

1. Xóa thẻ khỏi inventory, chưa refresh. Gọi press với T và cạnh nhấn seq 1.
2. Thêm lại thẻ, refresh. Gọi press bằng ticket mới nhưng vẫn seq 1.
3. Gọi press bằng ticket mới với seq 2.
4. Giữ ticket đang có sau refresh ở bước 3, tăng riêng version của q thêm 1 mà không refresh, rồi press seq 3.

Cho biết lý do/kết quả mỗi lần, số effect cuối cùng, số lượt còn lại và liệu lỗi bước 4 có giống lỗi của một ticket đã mất focus hay không.

Sản phẩm nộp: bảng trước/sau và ít nhất hai assertions xác nhận không có effect trong các bước từ chối.

### Bài 4 — Cùng ID không có nghĩa cùng instance

Tạo q generation 1 tại (1, 0), refresh và sao T1. Thay registry bằng một q mới generation 2, vẫn cùng vị trí và version 1, nhưng chưa refresh controller. Press T1 với seq 1.

Sau đó refresh, sao T2 của generation 2. Đổi world.scene thành 2 mà chưa refresh. Press T2 với seq 2. Không sửa trường scene trên entity.

Cho biết từng lý do từ chối, số effect và điều gì sẽ sai nếu kiểm tra chỉ có ID. Đề xuất quy tắc xử lý thông tin bị che `q#1` khi tạo `q#2`.

Sản phẩm nộp: hai phép thử có kết quả cụ thể và một quy tắc lifecycle.

### Bài 5 — Nhãn nút và thông báo ổn định

Tạo a ở (1, 0), còn 3 lượt và đang ready. Refresh một lần; sau đó thực hiện 100 refresh với a dao động trong đoạn từ 1 đến 1,1 m, luôn phía trước. Binding ban đầu là F, sau đó đổi thành Enter, action vẫn là interact.

Thiết kế một reducer trình bày thuần, không DOM: nhận view, nhãn binding và mappingRevision; trả text cùng announcementKey. Yêu cầu:

- Nhãn đổi sang Enter ngay khi mappingRevision đổi.
- Khoảng cách/score đổi nhưng cùng đề nghị không tạo thông báo mới.
- Thay mappingRevision tạo đúng một khóa thông báo mới.
- Không sửa serial của gameplay để làm renderer cập nhật.
- Khi không có view, text rỗng và không yêu cầu đọc một vật cũ.

Sản phẩm nộp: hàm và bốn assertions. Chỉ cần chứng minh khóa/ngữ nghĩa; không tuyên bố đã kiểm thử một screen reader.

### Bài 6 — Ứng viên bị cắt và trạng thái ưu tiên

Tạo a ở (1, 0), priority 2, cần thẻ xanh mà nhân vật chưa có; b ở (1.5, 0), priority 0, ready.

Chạy ba world/controller độc lập với cùng dữ liệu:

1. Query trả `["a", "b"]`.
2. Query trả `["b", "a", "a", "missing"]`.
3. Query bị giới hạn, chỉ trả `["a"]`.

Dự đoán focus, state và việc cấp ticket của từng world. Vì sao điểm a cao hơn không làm nó thắng b trong hai trường hợp đầu? Vì sao thuật toán xếp hạng không thể sửa trường hợp thứ ba? Nêu một phép đo và một thay đổi adapter để phát hiện/sửa lỗi query bị cắt.

Sản phẩm nộp: ba kết quả và một kế hoạch tích hợp có giới hạn rõ ràng.

## 13. Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở lời giải sáu bài tập</summary>

### Đáp án bài 1

a ready, điểm `0 + 2 + (1 - 1/2) = 2.5`. b ready, điểm 2.4. c ở góc 90 độ, alignment 0 nên không có đề nghị mới. d nằm trong vùng vào nhưng thiếu thẻ, disabled và có điểm 2.5. e nằm ngoài 2 m nên không có đề nghị mới.

Focus là a. Điểm d bằng a không quan trọng vì ready được xếp trước disabled. Trường hợp e là focus cũ và nguồn query chỉ trả e, nó còn trong 2,4 m và trong góc giữ nên có thể giữ tên với lý do “Đến gần hơn”. Điểm e bằng 1.95. State là disabled và ticket bằng null: không được lấy thẻ ở 2,1 m.

### Đáp án bài 2

| B.x | Score A | Score B | Focus sau refresh |
|---|---|---|---|
| 0.6 | 2.5 | 2.7 | a |
| 0.5 | 2.5 | 2.75 | a |
| 0.4 | 2.5 | 2.8 | b |

Mã giữ focus khi điểm tốt nhất không lớn hơn điểm cũ cộng 0,25. Vì vậy đúng 2,75 vẫn giữ a; 2,8 đã vượt ngưỡng nên đổi sang b.

Trong world riêng, A ở 2,2 m được giữ dưới dạng disabled, còn B ở 1,9 m là ready. Hai trạng thái khác nhau nên điều kiện giữ theo margin không áp dụng. B được chọn ngay. Không mở rộng vùng thực hiện của A chỉ để duy trì một focus ready giả.

### Đáp án bài 3

| Bước press | Kết quả | Effect sau bước |
|---|---|---|
| seq 1, mất thẻ, UI cũ | false, “Cần thẻ xanh” | 0 |
| seq 1 được dùng lại sau khi thêm thẻ | false, duplicate | 0 |
| seq 2 với ticket mới | true, q | 1 |
| seq 3, version tăng mà chưa refresh | false, changed | 1 |

Sau bước 3, q từ 2 lượt còn 1, version tăng từ 1 lên 2. Bước 4 tăng version lên 3 nhưng không tiêu thụ lượt; cuối cùng vẫn còn 1 lượt.

Nhánh changed xảy ra vì ticket còn khớp serial hiện tại của controller nhưng version của entity không còn khớp ticket. Nếu đã refresh sau khi đổi version rồi mới gửi ticket cũ, serial sẽ khác và có thể nhận stale-focus sớm hơn. Cả hai đường đều không được thêm effect.

Assertions tối thiểu nên kiểm tra số effect 0 sau bước 1 và 2, số effect 1 sau bước 4; đồng thời kiểm tra uses cuối là 1. Không chỉ kiểm tra chuỗi lỗi rồi bỏ qua trạng thái thế giới.

### Đáp án bài 4

Lần đầu trả gone: registry có q nhưng generation 2 không phải instance generation 1 trong T1. Sau refresh, T2 trỏ generation 2; khi scene đổi thành 2, nó trả stale-focus trước khi xét scene của entity. Không có effect ở cả hai lần.

Nếu chỉ so ID, khay mới có thể nhận lệnh được tạo cho khay đã mất, hoặc lệnh cảnh trước tác động cảnh sau. Dữ liệu che q#1 không được tự dùng cho q#2. Adapter cần xóa/đánh giá lại dữ liệu khi instance hoặc scene đổi; dùng khóa thế hệ chỉ ngăn va nhầm, không tự làm cache ngắn lại hay cập nhật physics.

### Đáp án bài 5

Một reducer minh họa:

```javascript
function presentHint(view, binding, mappingRevision) {
  if (!view) return {text: "", announcementKey: null};
  return {
    text: hintText(view, binding),
    announcementKey: JSON.stringify([
      view.scene, view.serial, view.id, view.generation,
      view.state, view.reason, mappingRevision
    ])
  };
}
```

Sau khi tạo giá trị P1 ở a.x = 1 và P2 ở a.x = 1.1 với cùng mappingRevision, text giống nhau và announcementKey giống nhau. Đổi binding thành Enter, tăng mappingRevision từ 0 lên 1, P3 có text “Nhấn Enter: …” và key khác P2. Gọi lại với cùng dữ liệu cho P4 giữ nguyên key P3.

Bốn assertions có thể là P1.announcementKey bằng P2.announcementKey, P2.announcementKey khác P3.announcementKey, P3.announcementKey bằng P4.announcementKey và text P3 chứa “Nhấn Enter:”. Thêm kiểm tra không-view trả text rỗng và key null là hữu ích.

Renderer lưu khóa cuối đã thông báo để không đọc lại cùng khóa; cách nó hủy hàng đợi, xử lý ưu tiên, tắt lời đọc hay hỗ trợ yêu cầu đọc lại vẫn là công việc tích hợp. Khóa đổi không đồng nghĩa nền tảng đã phát ra thông báo đúng.

### Đáp án bài 6

a disabled, điểm `6 + 2 + 0.5 = 8.5`. b ready, điểm `0 + 2 + 0.25 = 2.25`. Hai query đủ đều chọn b ready và cấp ticket cho b. ID trùng a được khử và ID missing không có trong Map được bỏ qua.

Query chỉ có a chọn a disabled, không cấp ticket. Thuật toán không thể biết b tồn tại nếu nguồn không trả b. Điểm số chỉ được so sau tier nên 8,5 của a không lấn 2,25 của b.

Đo ít nhất candidateCount và cờ overflow/truncated của query; gắn chúng với focus ID/state để tái hiện. Có thể tăng/đổi cách query đủ theo ô lưới, dùng phân trang hoặc loại bỏ giới hạn ngầm trong phạm vi kiểm soát. Nếu vẫn giữ cap, mô tả đây là chính sách chọn trên tập cục bộ có giới hạn, không hứa tối ưu trên toàn vùng.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao Area overlap hoặc khoảng cách đủ chưa phải bằng chứng tương tác được?
2. Vì sao focus có thể giữ đến 2,4 m nhưng thao tác chỉ được phép đến 2 m?
3. Khi nào cần generation, khi nào cần version và khi nào cần serial?
4. Đường nào ngăn một gợi ý cũ tự chuyển tác động từ khay A sang khay B?
5. Tại sao đổi binding không nên sửa mã action hoặc serial của gameplay?
6. Biến lastInputSeq yêu cầu điều gì về thứ tự sự kiện và lifecycle?
7. Vì sao 6.834 checks không chứng minh gợi ý dễ đọc hoặc engine không bỏ sót collider?
8. Nếu tối ưu query chỉ trả một phần ID, cần thay đổi lời cam kết nào của bộ chọn?

<details>
<summary>Mở đáp án tám câu hỏi tự kiểm tra</summary>

1. **Overlap chỉ tạo ứng viên.** Vật còn phải đúng scene, đang hoạt động, còn lượt, trong hướng/đường nhìn và đáp ứng điều kiện hành động. Khi nhấn, phải kiểm tra lại snapshot hiện tại vì điều kiện có thể đổi sau khi HUD xuất gợi ý.
2. **Vùng giữ phục vụ tính liên tục của focus, không cấp thêm tầm với.** Trong đoạn lớn hơn 2 m đến 2,4 m, khay cũ có thể còn tên nhưng mang trạng thái disabled và lý do “Đến gần hơn”. Ticket chỉ được cấp khi điều kiện vùng vào thỏa mãn; commit cũng gọi offer với retain bằng false.
3. **Ba số bảo vệ ba loại thay đổi khác nhau.** Generation phân biệt instance khi tái dùng ID; version mô tả thay đổi đề nghị trên cùng instance; serial thuộc controller, đổi khi focus/trạng thái ngữ nghĩa hoặc scene đổi. Ví dụ q#2 khác q#1 dù cùng tên, còn q#2 version 3 vẫn là instance đó nhưng không còn đúng đề nghị version 2.
4. **Ticket giữ danh tính đã nêu và press không chọn lại vật tốt nhất.** Nhánh stale-focus so scene/serial/ID/action với view; nhánh gone so registry và generation; sau đó kiểm tra version và offer hiện tại. Nếu A không còn hợp lệ, lệnh bị từ chối; chỉ lần nhấn mới trên gợi ý B mới có thể dùng B.
5. **Action là ý nghĩa gameplay, binding là cách nhập/trình bày.** Chuyển F sang Enter không đổi hành động interact hay đề nghị của khay nên không tăng serial. Renderer dùng mappingRevision để cập nhật nhãn và thông báo đúng một thay đổi có ý nghĩa mà không làm ticket gameplay vô hiệu vô cớ.
6. **lastInputSeq giả định sự kiện tăng dần trong một đời controller.** Nó chỉ lưu seq lớn nhất nên từ chối cả sự kiện cũ đến lệch thứ tự; đó không phải hàng đợi sắp lại sự kiện. Khi đổi cảnh không tùy tiện đặt lại seq nếu giữ controller; khi tạo controller mới phải vô hiệu hàng đợi đời cũ để tránh một lần nhấn cũ lọt sang đời mới.
7. **Các checks chỉ xác nhận logic của mô hình thuần với dữ kiện đã chọn.** Nó không chạy collider thật, render chữ, đọc bằng screen reader hay quan sát người chơi. Adapter cần kiểm chứng nhịp physics và query; HUD cần thử chữ dài, remap, nhiều kênh phản hồi và quy trình chơi thử tự nguyện như mục 10.
8. **Chỉ được hứa tốt nhất trong tập thực sự đã xét.** Nếu query bị cắt, ready B có thể không xuất hiện dù bộ xếp hạng hoàn toàn đúng. Cần đo candidateCount/truncation, sửa nguồn query hoặc công bố giới hạn chọn cục bộ; không dùng thêm trọng số để che lỗi thiếu ứng viên.

</details>

Một bản tích hợp có thể coi là sẵn sàng để chơi thử khi người phát triển trả lời được các câu hỏi trên bằng dữ liệu của dự án, không chỉ bằng định nghĩa. Hãy thử ít nhất một trace lệnh cũ, một đổi cảnh, một remap nút và một bố cục chữ dài trước khi thêm nhiều loại vật tương tác.

## 15. Checklist nghiệm thu

- [ ] Ghi rõ world unit, điểm neo và hướng khác không; thử tọa độ trùng nhau và từ chối dữ liệu không hữu hạn.
- [ ] Adapter trả đủ vùng giữ 2,4 m, khử trùng ID và báo được candidateCount/truncation khi có giới hạn.
- [ ] Kiểm tra layer/mask và nhịp physics bằng cảnh có vật cản; không coi Set bị che trong mô hình là bằng chứng engine.
- [ ] Xếp ready trước disabled, hòa điểm theo ID và thử hoán vị cùng tập ứng viên từ cùng lịch sử ban đầu.
- [ ] Thử đúng 2 m, ngoài 2 m và ngoài 2,4 m; vùng giữ không tạo ticket hay cho phép commit ngoài vùng vào.
- [ ] Thử challenger ở đúng margin 0,25 và vượt margin; giữ/đổi focus đúng chính sách, không trì hoãn loại instance đã mất.
- [ ] Viền, tên, động từ, trạng thái và ticket cùng lấy từ một view; renderer không tự query và chọn lại vật.
- [ ] Remap F sang Enter hoặc đổi thiết bị cập nhật nhãn bằng revision riêng, không tăng serial chỉ vì distance hoặc binding đổi.
- [ ] Thử stale serial, đổi version, tái dùng ID khác generation, đổi scene và inventory/vật cản đổi trước press; mọi nhánh từ chối không thêm effect.
- [ ] UI tiêu thụ nút đóng menu; key-repeat, seq trùng và input đời cũ không gây thêm thao tác; controller chỉ nhận luồng seq theo hợp đồng.
- [ ] Kiểm tra chữ dài/cỡ chữ lớn, không dùng riêng màu hay âm thanh để nêu thông tin thiết yếu; thông báo cũ được hủy và có tùy chọn phù hợp.
- [ ] Lưu trace hữu hạn để giải thích focus/commit, kiểm thử lifecycle cache/registry và ghi riêng kết quả Node với kết quả engine/HUD/chơi thử chưa thực hiện.

## 16. Tài liệu tham khảo

Các tài liệu sau hỗ trợ API hoặc nguyên tắc thiết kế; chúng không xác nhận các số liệu khu vườn, công thức điểm hay độ đầy đủ của mô hình tự viết. Dùng đúng phiên bản engine của dự án. Các trang XAG dưới đây là bản lưu trữ trên Microsoft Learn tại thời điểm tra cứu, có liên kết tới bộ tài liệu mới của Xbox; không coi bản lưu trữ là chứng nhận tuân thủ hiện hành.

1. [Godot 4.5 — Area2D](https://docs.godotengine.org/en/4.5/classes/class_area2d.html): vùng overlap, tín hiệu và nhịp cập nhật.
2. [Godot 4.5 — RayCast2D](https://docs.godotengine.org/en/4.5/classes/class_raycast2d.html): query đường nhìn, mask và kết quả theo physics frame.
3. [Godot 4.5 — Using InputEvent](https://docs.godotengine.org/en/4.5/tutorials/inputs/inputevent.html): action map và thứ tự xử lý input/UI.
4. [Microsoft XAG 101 — Text display](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/101): khả năng đọc và cấu hình văn bản.
5. [Microsoft XAG 103 — Additional channels for visual and audio cues](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/103): không giới hạn thông tin quan trọng trong một kênh duy nhất.
6. [Microsoft XAG 107 — Input](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/107): lựa chọn cơ chế nhập và các rào cản thao tác.
