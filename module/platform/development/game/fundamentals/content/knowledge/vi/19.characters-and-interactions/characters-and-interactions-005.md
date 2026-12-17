# Vật phẩm, nhặt đồ, trang bị và túi đồ cơ bản

> **Trọng tâm bài học:** Thiết kế túi đồ như một mô hình sở hữu có định danh, giới hạn sức chứa và giao dịch nhặt, chuyển ô, trang bị được kiểm chứng. **Nguyên tắc cốt lõi:** Chỉ công bố cùng một trạng thái mới cho túi và thế giới sau khi toàn bộ điều kiện hợp lệ; giao diện, hiệu ứng và bản lưu không được tự tạo thêm hoặc làm mất vật phẩm.

## Mục tiêu học tập

- Phân biệt định nghĩa loại vật phẩm, chồng vật phẩm, cá thể có ID riêng, vật nhặt trong thế giới và ô giao diện.
- Xác định khóa gộp chồng, giới hạn mỗi chồng, số ô và khối lượng bằng đơn vị rõ ràng.
- Thiết kế thao tác nhặt theo kiểu chuẩn bị rồi công bố, không để túi và thế giới lệch nhau khi thất bại.
- Dùng ID cá thể cho trang bị thay vì phụ thuộc vào vị trí hiện tại của ô.
- Lưu và tải dữ liệu bằng schema có phiên bản, kiểm tra quyền sở hữu và giữ nguyên phiên đang chơi nếu dữ liệu không hợp lệ.
- Viết kiểm thử số lượng, sức chứa, thứ tự xử lý và các nhánh biên độc lập với hình ảnh của engine.

Một ô có hình hạt giống không phải là hạt giống. Đó chỉ là cách giao diện biểu diễn một phần trạng thái trò chơi. Nếu chương trình xóa vật phẩm ngoài sân trước rồi mới phát hiện túi đã đầy, người chơi mất đồ. Nếu biểu tượng trang bị tự cộng hiệu ứng mỗi lần được dựng lại, cùng một chiếc mũ có thể sinh ra nhiều hiệu ứng. Nếu bản lưu chỉ ghi “ô số 2”, việc sắp lại túi có thể khiến nhân vật cầm nhầm vật phẩm.

Bài này xây một mô hình túi đồ nhỏ cho robot chăm vườn. Robot nhặt hạt củ cải, hạt đậu, bình tưới và mũ trang trí. Tình huống không có giao dịch tiền thật, chiến đấu hay vật phẩm dùng ngoài đời. Điều cần học là thiết kế trạng thái: vật phẩm thuộc về đâu, một thao tác được chấp nhận khi nào và làm sao giữ số lượng đúng sau nhặt, chia chồng, đổi ô, trang bị, bỏ xuống và tải bản lưu.

## 1. Bối cảnh và phạm vi của mô hình

Bạn cần biết mảng, bản ghi dữ liệu, hàm trả kết quả, số nguyên, xử lý sự kiện và khái niệm trạng thái mô phỏng. Kiến thức va chạm giúp nối ví dụ vào một cảnh 2D hoặc 3D, nhưng chương trình trong bài không yêu cầu engine. Phần minh họa sử dụng JavaScript chạy trực tiếp bằng Node.js, không cài thư viện ngoài.

Giới hạn có chủ ý: túi dùng bốn ô giống nhau; mỗi ô chứa một chồng hoặc một cá thể; không có vật phẩm chiếm nhiều ô theo hình học; khối lượng tối đa cố định; chỉ có một chủ sở hữu trạng thái ghi nối tiếp. Nhân vật đang trang bị vẫn sở hữu vật phẩm trong túi. Những lựa chọn này không phải luật bắt buộc của mọi trò chơi, nhưng phải được tuyên bố trước khi viết mã.

## 2. Năm đối tượng thường bị gọi chung là “item”

### 2.1. Định nghĩa loại: dữ liệu dùng chung

Định nghĩa loại trả lời “đây là thứ gì?”. Ví dụ `seed.radish` xác định tên hiển thị, giới hạn chồng 10 và khối lượng 10 g cho mỗi đơn vị. Hai chồng hạt củ cải cùng trỏ đến định nghĩa này.

Định nghĩa không chứa số lượng hiện có trong túi, ô đang đứng, người đang sở hữu hay tình trạng của một chiếc bình cụ thể. Đổi `label` để dịch tên không được làm mất liên kết của bản lưu. Vì vậy mã loại là ID ổn định do nội dung trò chơi quản lý, không phải tên đã dịch hoặc đường dẫn tạm của một node.

Trong một dự án có công cụ biên tập, định nghĩa có thể được tạo thành tài nguyên dữ liệu. Godot phân biệt node đảm nhiệm hành vi trong cảnh với Resource chứa dữ liệu; tài nguyên nạp theo cùng đường dẫn còn có thể được dùng chung. Đây là lý do không đặt “số hạt người chơi đang có” vào tài nguyên định nghĩa dùng chung. Chi tiết tham khảo nằm ở tài liệu [Resources của Godot](https://docs.godotengine.org/en/stable/tutorials/scripting/resources.html).

### 2.2. Chồng: nhiều đơn vị có thể hoán đổi

Một chồng gồm mã loại và số lượng. Trong mô hình này, mọi hạt củ cải giống nhau về mặt luật chơi, nên khóa gộp chỉ là `def`. Chồng 7 và chồng 2 cùng loại có thể thành chồng 9 nếu giới hạn là 10.

Đừng mặc định mọi vật có cùng hình đều gộp được. Khi bổ sung chất lượng, hạn sử dụng hoặc nguồn gốc có ý nghĩa, khóa gộp phải bao gồm những thuộc tính đó. Ví dụ `(def, qualityTier)` khác với chỉ `def`. Nếu một nửa chồng có chất lượng khác, phải tách chồng hoặc đổi mô hình, không giữ một thuộc tính chất lượng đại diện mơ hồ.

Bài này chưa có những thuộc tính ấy. Mỗi chồng có `uid: null` và `condition: null`, nhằm thể hiện rõ rằng nó không giả làm cá thể riêng.

### 2.3. Cá thể: vật cần giữ danh tính

Hai bình tưới cùng loại có thể có tình trạng khác nhau. Bình `can-a` còn 80/100, bình `can-b` còn 100/100. Chúng không được gộp vào số lượng 2 rồi đánh mất tình trạng riêng.

Một cá thể có:

- `def`: mã định nghĩa.
- `uid`: ID cá thể ổn định.
- `qty: 1`: luôn đúng trong mô hình này.
- `condition`: số nguyên từ 0 đến 100; 0 là không thể trang bị.

ID cá thể không phải chỉ số ô. Khi chuyển bình từ ô 1 sang ô 3, `uid` không đổi. Không dùng ID tạm theo vòng đời của engine làm khóa bản lưu nếu engine không đảm bảo ID đó sống qua lần chạy khác.

### 2.4. Vật nhặt: sự tồn tại trong thế giới

Một vật nhặt là bản ghi thế giới có ID, vị trí và nội dung vật phẩm. `p-seeds` có thể là một gói tám hạt nằm tại `(1, 0)`. Nó không cần tương ứng với đúng một chồng hợp lệ trong túi: gói thế giới có thể chứa 25 hạt, trong khi mỗi chồng túi chỉ được chứa tối đa 10.

ID vật nhặt và ID cá thể có vai trò khác nhau:

| ID | Ví dụ | Câu hỏi nó trả lời |
|---|---|---|
| Mã loại | `tool.can` | Dùng luật và tài nguyên trình bày nào? |
| ID cá thể | `can-a` | Đó có phải đúng chiếc bình đã được sửa, trang bị và lưu trước đây không? |
| ID vật nhặt | `drop-can` | Bản ghi thế giới nào đang chứa chiếc bình đó? |
| Chỉ số ô | `2` | Hiện tại phải vẽ nó ở vị trí nào trong túi? |

Khi thả chiếc bình rồi nhặt lại, cá thể vẫn là `can-a`; ID vật nhặt mới là một vấn đề khác. Khi gói hạt được chia sang nhiều chồng, không sinh ID cá thể cho từng hạt trong mô hình đơn giản này.

### 2.5. Ô giao diện: góc nhìn, không phải chủ sở hữu

Ô giao diện nên đọc từ snapshot túi hoặc thông báo thay đổi sau commit. Nó không trực tiếp là kho dữ liệu duy nhất.

Nếu kéo một biểu tượng sang ô khác, giao diện gửi ý định “chuyển hai đơn vị từ ô 1 sang ô 3 trên revision 4”. Mô hình kiểm tra rồi trả kết quả. Hiệu ứng kéo có thể tạm đi theo chuột, nhưng số lượng chính thức chỉ thay đổi khi lệnh thành công.

Cách tách này giúp cùng một bộ luật phục vụ bàn phím, tay cầm, thao tác cảm ứng, màn hình đọc chi tiết và lưu trò chơi. Bỏ giao diện đi vẫn kiểm thử được toàn bộ quy tắc sở hữu.

## 3. Sức chứa là nhiều ràng buộc đồng thời

### 3.1. Bảng loại và chính sách

Ví dụ dùng bảng tự xây sau, không phải thông số của một engine:

| Mã loại | Mỗi đơn vị | Tối đa một ô | Loại dữ liệu | Ô trang bị |
|---|---:|---:|---|---|
| `seed.radish` | 10 g | 10 | Chồng hoán đổi | Không có |
| `seed.bean` | 20 g | 5 | Chồng hoán đổi | Không có |
| `tool.can` | 900 g | 1 | Cá thể có tình trạng | `hand` |
| `costume.hat` | 200 g | 1 | Cá thể có tình trạng | `head` |

Túi có bốn ô, khối lượng tối đa 1.500 g. Một vật đang trang bị vẫn chiếm ô túi và được tính khối lượng đúng một lần. “Không có chỗ” và “quá khối lượng” là hai lý do khác nhau.

Khối lượng túi:

\[
M=\sum_{i \in \text{ô có vật}} q_i\,m_{\operatorname{def}(i)}
\]

trong đó \(q_i\) là số lượng nguyên và \(m\) tính bằng gram nguyên. Không lưu thêm `currentWeight` nếu có thể tính nhanh và tin cậy từ bốn ô; một bộ đếm song song rất dễ quên cập nhật khi tách chồng hoặc tải dữ liệu.

Giới hạn gram nguyên không biến mọi số trong JavaScript thành chính xác vô hạn. Mã dùng `Number.isSafeInteger`, giới hạn số lượng và giới hạn miền dữ liệu để tránh nhận phân số, chuỗi `"3"`, `NaN` hoặc số nguyên không an toàn. Phương thức kiểm tra này được mô tả trong [MDN về Number.isSafeInteger](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/isSafeInteger); các hạn mức cụ thể là chính sách của bài.

### 3.2. Thuật toán gộp có thứ tự xác định

Với một yêu cầu thêm \(Q\) đơn vị:

1. Đi theo thứ tự ô từ trái sang phải để điền vào chồng tương thích còn thiếu.
2. Sau đó mở chồng mới ở các ô trống, cũng theo thứ tự tăng.
3. Mỗi chồng mới không vượt `maxStack`.
4. Chỉ công bố trạng thái nếu thêm được đúng \(Q\) đơn vị và tổng khối lượng hợp lệ.

Ví dụ túi là `[7 củ cải, trống, trống, trống]`, thêm 8 hạt. Ô 0 nhận 3; ô 1 nhận 5. Kết quả `[10, 5, trống, trống]`, không phải một chồng 15 hoặc hai chồng 7 và 8.

Thứ tự xác định giúp kết quả dễ giải thích, kiểm thử và dựng lại. Nó không đồng nghĩa “tốt nhất” cho mọi giao diện. Một túi có ô khóa, thanh dùng nhanh hoặc người chơi tự sắp xếp có thể cần chiến lược khác. Khi thay chiến lược, giữ các bất biến về số lượng và sở hữu, rồi bổ sung kiểm thử cho chính sách mới.

### 3.3. Nhận đúng yêu cầu và nhận tối đa là hai API khác nhau

Bài dùng **nhận đúng số lượng được yêu cầu hoặc không nhận gì**. Có thể nhặt ba hạt từ gói tám hạt nếu người chơi yêu cầu ba; năm hạt còn lại vẫn ngoài sân. Nhưng nếu yêu cầu tám và túi chỉ đủ chỗ cho ba, lệnh thất bại toàn bộ.

Một API “nhặt nhiều nhất có thể” cũng hợp lý nếu trò chơi muốn như vậy, nhưng phải trả `accepted`, `remaining` và lý do dừng. Không thay âm thầm từ chính sách này sang chính sách kia. Câu “Nhặt được 3/8 hạt” khác hoàn toàn với thông báo “Không đủ ô để nhặt 8 hạt”.

Để tự kiểm tra, hãy hỏi: khi lệnh thất bại, có bất kỳ số lượng nào thay đổi không? Trong chương trình phía dưới, đáp án luôn là không.

## 4. Giao dịch nhặt: thế giới và túi phải đổi cùng một lần

### 4.1. Vì sao kiểm tra “túi còn chỗ” trước là chưa đủ?

Chuỗi sau có vẻ hợp lý nhưng chưa an toàn:

1. Phát hiện va chạm.
2. Thấy còn ô trống.
3. Chạy hiệu ứng nhặt.
4. Một callback khác thêm vật vào ô đó.
5. Xóa vật nhặt.
6. Thêm vật vào túi thất bại.

Vấn đề không nằm ở việc hiệu ứng nhanh hay chậm, mà ở khoảng cách giữa đọc điều kiện và đổi trạng thái. Kể cả trong trò chơi chạy một luồng, `await`, callback tái nhập hoặc nhiều lệnh trong cùng khung cũng có thể khiến các bước tách rời quan sát trạng thái khác nhau.

Mô hình bài dùng một chủ sở hữu trạng thái, xử lý lệnh nối tiếp. Mỗi lệnh mang revision mà người gọi đã nhìn thấy. Chủ sở hữu sao chép một bản nháp, tính đủ kết quả rồi mới trả một root trạng thái mới chứa cả túi và các vật nhặt. Không có `await` bên trong giao dịch.

### 4.2. Chuỗi điều kiện

Lệnh nhặt gồm ID vật nhặt, số lượng yêu cầu và `expectedRevision`. Vị trí nhân vật do mô phỏng đáng tin cậy cung cấp, không lấy từ một ô nhập tự do của giao diện.

Phải xác minh:

- Revision vẫn đúng với trạng thái hiện tại.
- Bản ghi vật nhặt vẫn tồn tại.
- Số lượng yêu cầu là số nguyên dương và không vượt nguồn.
- Nhân vật còn đủ gần ở thời điểm commit.
- Số lượng nhận vào có thể phân hết vào túi.
- Khối lượng sau nhận không vượt chính sách.
- Khi hoàn tất, mọi UID và tham chiếu trang bị vẫn hợp lệ.

Khoảng cách trong ví dụ là Euclid 2D, bán kính 1,5 đơn vị thế giới, chấp nhận biên bằng đúng 1,5. Không có kiểm tra tường chắn, đường đi, quyền của đội hay scene khác. Khi nối engine, thêm các điều kiện đó vào lớp mô phỏng, không tuyên bố một vòng tròn số học thay thế đầy đủ hệ tương tác.

### 4.3. Bản nháp được phép “sửa dở”, trạng thái công khai thì không

Giả sử túi có bốn ô đã dùng: `[7 củ cải, 5 đậu, mũ, bình]`. Một gói tám hạt củ cải ngoài sân được yêu cầu nhặt hết.

Thuật toán bản nháp có thể thử điền ba hạt vào ô đầu, rồi phát hiện không có ô cho năm hạt còn lại. Điều này không gây mất dữ liệu nếu bản nháp bị bỏ hoàn toàn. Root cũ vẫn có bảy hạt trong ô và gói ngoài sân vẫn có tám.

Đây là khác biệt giữa “một hàm bên trong có thay đổi dữ liệu tạm” và “thế giới đã commit”. Bất biến được yêu cầu ở ranh giới công bố. Tuyệt đối không phát âm thanh “đã nhặt” hoặc hủy node thật trong lúc mới đang điền bản nháp.

```mermaid
flowchart TD
  A["Ý định nhặt kèm revision"] --> B["Chủ sở hữu đọc trạng thái hiện tại"]
  B --> C{"Revision và nguồn còn đúng?"}
  C -- "Không" --> X["Trả lý do; giữ root cũ"]
  C -- "Có" --> D["Tạo bản nháp túi và thế giới"]
  D --> E{"Đủ khoảng cách, khối lượng, ô?"}
  E -- "Không" --> X
  E -- "Có" --> F["Thêm đúng số lượng; giảm nguồn"]
  F --> G["Kiểm tra UID, chồng và trang bị"]
  G --> H["Công bố một root mới, tăng revision"]
  H --> I["UI và cảnh đối chiếu snapshot mới"]
  I --> J["Phản hồi trình bày sau commit"]
```

Trong mã, lỗi dữ liệu lập trình hoặc trạng thái nội bộ vi phạm bất biến sẽ ném ngoại lệ, không cố giả làm lỗi “túi đầy”. Còn từ chối gameplay như `NO_SLOTS` là kết quả bình thường. Engine phải có nơi ghi chẩn đoán lỗi nội bộ mà không làm mất root hợp lệ cuối cùng.

## 5. Trang bị là quan hệ sở hữu, không phải bản sao thứ hai

### 5.1. Chọn một mô hình rồi giữ nhất quán

Có hai thiết kế phổ biến:

- Chuyển vật hẳn khỏi túi sang ô trang bị, khiến ô túi trống.
- Vật vẫn nằm trong túi, ô trang bị chỉ tham chiếu UID của nó.

Bài chọn cách thứ hai. Nó làm rõ rằng khối lượng và quyền sở hữu không đổi khi trang bị. Cái giá là vật đang dùng vẫn chiếm chỗ. Nếu trò chơi muốn “mặc lên người giải phóng ô”, hãy thiết kế lại cả sức chứa, bỏ xuống, tháo ra khi túi đầy và bản lưu, chứ không chỉ ẩn biểu tượng.

Điều kiện trang bị của bài:

1. UID tồn tại trong một ô túi.
2. Loại vật cho biết đúng ô `hand` hoặc `head`.
3. Tình trạng lớn hơn 0.
4. Trang bị bằng cách thay tham chiếu tại ô đó; vật cũ vẫn ở túi.
5. Trang bị lại đúng vật đã trang bị là `NO_CHANGE`, không tăng revision.
6. Muốn bỏ xuống một cá thể đang trang bị, phải tháo trước.

Thao tác chuyển vị trí bình trong túi không làm mất trang bị, vì ô `hand` trỏ `can-a`, không trỏ ô 1. Việc sắp xếp mảng cũng không được tái tạo UID.

### 5.2. Hiệu ứng nhân vật phải được tính từ trạng thái hiện tại

Nếu chiếc mũ cho một màu trang trí hoặc bình mở khả năng tưới, hãy dẫn xuất tập khả năng hoặc thuộc tính từ trang bị hiện tại. Đừng dựa vào chuỗi sự kiện “equip cộng 1, unequip trừ 1” mà không có cách dựng lại giá trị đúng.

Khi tải bản lưu hoặc đổi scene, bạn có thể không có đủ lịch sử sự kiện. Snapshot trang bị vẫn phải đủ để dựng trạng thái nhân vật. Trình bày có thể đối chiếu `hand` mới với `hand` cũ để thay mô hình cầm; luật khả năng đọc root mới.

Một callback `Equipped` chạy lại vì UI đăng ký hai lần không được cấp thêm bản sao vật phẩm hay thêm vĩnh viễn hiệu ứng. Sự kiện thông báo là kết quả của thay đổi, không là quyền tự do thay đổi kho đồ thêm lần nữa.

### 5.3. Tình trạng và dùng vật

Bài có `condition` để minh họa dữ liệu cá thể nhưng chưa cài thao tác hao mòn hoặc sửa chữa. Nếu thêm nó:

- Tính hao mòn trong cùng giao dịch với hành động tiêu thụ độ bền.
- Quyết định rõ vật giảm về 0 có tự tháo hay chỉ vô hiệu hóa; validator hiện tại không chấp nhận trang bị đang trỏ vật tình trạng 0.
- Không dùng tên hiển thị để tìm đúng chiếc bình cần sửa.
- Ghi tình trạng trong bản lưu, không chỉnh định nghĩa loại dùng chung.
- Nếu hành động gieo hạt vừa giảm túi vừa đổi luống đất, hai phần cũng phải commit cùng nhau.

Không thể chứng minh “gieo hạt không bị mất” bằng cách chỉ kiểm thử hàm trừ hạt. Ranh giới giao dịch phải bao trùm cả kết quả gameplay có ý nghĩa.

## 6. Sản phẩm mẫu: một lượt dọn vườn có đủ nhánh thất bại

### 6.1. Dữ kiện ban đầu

**Sản phẩm đầu-cuối:** Chạy nguyên chương trình ở mục 7 từ dữ kiện dưới đây, thu được root cuối và bản tóm tắt JSON ở mục 8: revision 10, khối lượng 410 g, trang bị trỏ đúng UID và tổng số lượng trong túi cộng thế giới được bảo toàn. Hai yêu cầu bị từ chối phải giữ nguyên root tại thời điểm gọi; không chỉ đối chiếu một ảnh túi cuối mà bỏ qua các nhánh thất bại.

Nhân vật ở `(0, 0)`. Bốn ô túi ban đầu là `[7 củ cải, trống, trống, trống]`, chưa có trang bị. Bảng định nghĩa, giới hạn chồng, 1.500 g và bán kính 1,5 dùng đúng mục 3–4. Revision bắt đầu bằng 0.

Thế giới có:

| ID vật nhặt | Nội dung | Vị trí |
|---|---|---|
| `p-seeds` | 8 hạt củ cải | `(1, 0)` |
| `p-can` | Bình `can-a`, tình trạng 80 | `(0,5; 0)` |
| `p-hat` | Mũ `hat-a`, tình trạng 100 | `(0, 1)` |
| `p-beans` | 6 hạt đậu | `(1, 1)` |

Dấu phẩy thập phân ở bảng là cách viết tiếng Việt; trong mã JavaScript dùng `0.5`. Tất cả vị trí tính bằng cùng đơn vị thế giới.

### 6.2. Chuỗi thao tác và kết quả mong đợi

Thực hiện lần lượt, không cộng dồn với dữ kiện bài tập tự làm ở cuối:

| Bước | Yêu cầu | Kết quả chính thức |
|---|---|---|
| 1 | Nhặt 8 củ cải từ `p-seeds` | Ô 0 lên 10, ô 1 có 5; nguồn hết |
| 2 | Nhặt `can-a` | Bình vào ô 2 |
| 3 | Trang bị `can-a` | `hand = can-a`, không tăng khối lượng |
| 4 | Chuyển 2 hạt từ ô 1 sang ô 3 | Hai chồng thành 3 và 2 |
| 5 | Bỏ bình đang trang bị | Từ chối `EQUIPPED`, không tăng revision |
| 6 | Tháo bình | `hand = null` |
| 7 | Bỏ bình tại chân nhân vật | Ô 2 trống; thế giới có `drop-can` |
| 8 | Nhặt mũ | Mũ vào ô 2 |
| 9 | Trang bị mũ | `head = hat-a` |
| 10 | Nhặt 3 đậu khi bốn ô đều đã dùng | Từ chối `NO_SLOTS`; không nhận đậu |
| 11 | Gộp 2 củ cải từ ô 3 vào ô 1 | Ô 1 có 5, ô 3 trống |
| 12 | Nhặt 3 đậu | Ô 3 có 3; nguồn đậu còn 3 |

Có 12 yêu cầu nhưng chỉ 10 thay đổi thành công, vì vậy revision cuối là 10. Túi cuối có 15 củ cải, một mũ, ba đậu; khối lượng \(15\times10+200+3\times20=410\) g. Bình vẫn tồn tại ngoài sân. Không có đơn vị vật phẩm nào được tạo thêm hoặc mất đi bởi các thao tác di chuyển quyền sở hữu này.

### 6.3. Vì sao chọn thiết kế này?

**Một root cho túi và vật nhặt:** sau nhặt không tồn tại trạng thái công khai có vật vừa trong túi vừa ngoài sân. Đây là lợi ích của cấu trúc dữ liệu minh họa, không phải phép màu tự động áp dụng cho nhiều cơ sở dữ liệu.

**Trang bị bằng UID:** tách danh tính khỏi cách sắp ô, giúp chuyển đồ và tải bản lưu ít gây tham chiếu treo hơn. Cần validator đảm bảo UID trỏ đúng vật thuộc túi.

**Yêu cầu số lượng chính xác:** lỗi hết ô dễ được chứng minh giữ nguyên toàn bộ. UI có thể hiển thị lựa chọn số lượng thay vì tự đoán người chơi chấp nhận nhặt một phần.

**Định lượng bằng gram nguyên:** số liệu của ví dụ kiểm tra được bằng số học đơn giản. Điều này không thay thế kiểm tra tràn số hoặc xác thực dữ liệu nhập.

**Snapshot đóng băng:** phản hồi UI không vô tình sửa vật đang được mô phỏng sử dụng. Đây là công cụ phát hiện lỗi trong JavaScript, không phải cơ chế bảo vệ trước mọi mã tùy ý hoặc mọi engine.

**Bản lưu cùng miền với runtime:** bài kiểm tra số ô, UID và trang bị cả khi chạy lẫn khi tải. Dữ liệu đọc được dưới dạng JSON chưa chắc là trạng thái trò chơi hợp lệ.

## 7. Chương trình tự chứa và kiểm thử

Lưu khối JavaScript sau thành một tệp thử nghiệm trên máy học tập, rồi chạy bằng Node.js. Chương trình không đọc/ghi tệp, không nạp tài nguyên ngoài, không tạo giao diện và không phát âm thanh. `encode`/`decode` kiểm tra chuỗi JSON trong bộ nhớ; việc ghi đĩa bền vững thuộc adapter khác.

`fixture` là công cụ tạo dữ kiện kiểm thử. Trong trò chơi thật, mã tạo mới và mã tải phải đi qua chính sách tương ứng; không đưa `fixture` lên giao diện như một cách tùy ý sinh vật phẩm.

Các hàm thao tác trả `{ok, state, event}` khi thành công hoặc `{ok:false, reason, state}` khi bị từ chối. Người gọi chỉ thay biến root bằng `result.state` đã được chấp nhận. Hãy giữ các hàm định nghĩa, kiểm tra và giao dịch trong cùng module để những hệ khác không sửa registry hoặc gọi đường tắt bỏ kiểm tra.

```javascript
"use strict";

const LIMIT = Object.freeze({
  slots: 4, maxG: 1500, maxPickups: 64,
  pickupRadius: 1.5, maxRevision: 1000000000,
  maxSaveChars: 65536
});
const CATALOG_VERSION = "garden-v1";
const DEF = new Map([
  ["seed.radish", Object.freeze({
    label: "Hạt củ cải", maxStack: 10, unitG: 10, equip: null
  })],
  ["seed.bean", Object.freeze({
    label: "Hạt đậu", maxStack: 5, unitG: 20, equip: null
  })],
  ["tool.can", Object.freeze({
    label: "Bình tưới", maxStack: 1, unitG: 900, equip: "hand"
  })],
  ["costume.hat", Object.freeze({
    label: "Mũ vườn", maxStack: 1, unitG: 200, equip: "head"
  })]
]);

function need(ok, message) {
  if (!ok) throw new Error(message);
}
function integer(n, min, max) {
  return Number.isSafeInteger(n) && n >= min && n <= max;
}
function id(s) {
  return typeof s === "string" && /^[a-z0-9._-]{1,64}$/.test(s);
}
function exact(o, keys) {
  need(o !== null && typeof o === "object" &&
    !Array.isArray(o) &&
    Object.getPrototypeOf(o) === Object.prototype, "OBJECT");
  const actual = Object.keys(o).sort().join(",");
  need(actual === [...keys].sort().join(","), "FIELDS");
}
function position(p) {
  return p !== null && typeof p === "object" &&
    Number.isFinite(p.x) && Number.isFinite(p.y) &&
    Math.abs(p.x) <= 10000 && Math.abs(p.y) <= 10000;
}
function clone(o) { return JSON.parse(JSON.stringify(o)); }
function frozen(o) {
  if (o !== null && typeof o === "object") {
    for (const v of Object.values(o)) frozen(v);
    Object.freeze(o);
  }
  return o;
}
function stack(def, qty) {
  return { def, qty, uid: null, condition: null };
}
function unique(def, uid, condition = 100) {
  return { def, qty: 1, uid, condition };
}
function checkItem(i, inBag) {
  exact(i, ["def", "qty", "uid", "condition"]);
  need(typeof i.def === "string" && DEF.has(i.def), "DEF");
  const d = DEF.get(i.def);
  const isUnique = d.equip !== null;
  const upper = inBag ? d.maxStack : (isUnique ? 1 : 1000);
  need(integer(i.qty, 1, upper), "QUANTITY");
  if (isUnique) {
    need(id(i.uid) && integer(i.condition, 0, 100), "INSTANCE");
  } else {
    need(i.uid === null && i.condition === null, "STACK_METADATA");
  }
}
function massG(s) {
  return s.slots.reduce((n, i) =>
    n + (i === null ? 0 : DEF.get(i.def).unitG * i.qty), 0);
}
function validate(s) {
  exact(s, ["schema", "catalogVersion", "revision",
    "slots", "equipment", "pickups"]);
  need(s.schema === 1, "SCHEMA");
  need(s.catalogVersion === CATALOG_VERSION, "CATALOG_VERSION");
  need(integer(s.revision, 0, LIMIT.maxRevision), "REVISION");
  need(Array.isArray(s.slots) &&
    s.slots.length === LIMIT.slots, "SLOT_COUNT");
  need(Array.isArray(s.pickups) &&
    s.pickups.length <= LIMIT.maxPickups, "WORLD_LIMIT");
  exact(s.equipment, ["hand", "head"]);

  const instanceIds = new Set();
  const bagInstances = new Map();
  function visit(i, inBag) {
    checkItem(i, inBag);
    if (i.uid !== null) {
      need(!instanceIds.has(i.uid), "DUPLICATE_INSTANCE");
      instanceIds.add(i.uid);
      if (inBag) bagInstances.set(i.uid, i);
    }
  }
  for (const i of s.slots) if (i !== null) visit(i, true);
  const pickupIds = new Set();
  for (const p of s.pickups) {
    exact(p, ["id", "x", "y", "item"]);
    need(id(p.id) && !pickupIds.has(p.id), "PICKUP_ID");
    pickupIds.add(p.id);
    need(position(p), "POSITION");
    visit(p.item, false);
  }
  for (const slot of ["hand", "head"]) {
    const uid = s.equipment[slot];
    if (uid === null) continue;
    need(id(uid) && bagInstances.has(uid), "EQUIPMENT_OWNER");
    const i = bagInstances.get(uid);
    need(DEF.get(i.def).equip === slot &&
      i.condition > 0, "EQUIPMENT_TYPE");
  }
  need(integer(massG(s), 0, LIMIT.maxG), "MASS");
  return true;
}
function ready(s) { validate(s); return frozen(s); }
function reject(s, reason) {
  return { ok: false, reason, state: s };
}

// edit chỉ chạy trên bản nháp; không gọi engine, UI, âm thanh hoặc await.
function transaction(s, expectedRevision, edit) {
  validate(s);
  if (!integer(expectedRevision, 0, LIMIT.maxRevision))
    return reject(s, "BAD_REVISION");
  if (expectedRevision !== s.revision) return reject(s, "STALE");
  if (s.revision === LIMIT.maxRevision)
    return reject(s, "REVISION_LIMIT");
  const draft = clone(s);
  const event = edit(draft);
  if (typeof event === "string") return reject(s, event);
  draft.revision = s.revision + 1;
  validate(draft);
  const next = frozen(draft);
  return {
    ok: true, state: next,
    event: frozen({ ...event, revision: next.revision })
  };
}
function validSlot(n) { return integer(n, 0, LIMIT.slots - 1); }

// Có thể sửa draft rồi trả lỗi; draft lỗi không bao giờ được công bố.
function addToBag(draft, item) {
  const d = DEF.get(item.def);
  if (massG(draft) + item.qty * d.unitG > LIMIT.maxG)
    return "NO_WEIGHT";
  let left = item.qty;
  if (item.uid === null) {
    for (const target of draft.slots) {
      if (target === null || target.def !== item.def ||
          target.uid !== null) continue;
      const n = Math.min(left, d.maxStack - target.qty);
      target.qty += n;
      left -= n;
      if (left === 0) return null;
    }
  }
  for (let i = 0; i < draft.slots.length && left > 0; i++) {
    if (draft.slots[i] !== null) continue;
    const n = Math.min(left, d.maxStack);
    draft.slots[i] = { ...item, qty: n };
    left -= n;
  }
  return left === 0 ? null : "NO_SLOTS";
}
function pickup(s, pickupId, quantity, expectedRevision, actor) {
  return transaction(s, expectedRevision, d => {
    if (!id(pickupId)) return "BAD_PICKUP_ID";
    if (!integer(quantity, 1, 1000)) return "BAD_QUANTITY";
    if (!position(actor)) return "BAD_ACTOR";
    const k = d.pickups.findIndex(p => p.id === pickupId);
    if (k < 0) return "NOT_FOUND";
    const p = d.pickups[k];
    if (quantity > p.item.qty) return "SOURCE_SHORT";
    if (Math.hypot(actor.x - p.x, actor.y - p.y) >
        LIMIT.pickupRadius) return "TOO_FAR";
    const error = addToBag(d, { ...p.item, qty: quantity });
    if (error !== null) return error;
    p.item.qty -= quantity;
    if (p.item.qty === 0) d.pickups.splice(k, 1);
    return { type: "PickedUp", pickupId, def: p.item.def, quantity };
  });
}
function transfer(s, from, to, quantity, expectedRevision) {
  return transaction(s, expectedRevision, d => {
    if (!validSlot(from) || !validSlot(to)) return "BAD_SLOT";
    if (from === to) return "SAME_SLOT";
    if (!integer(quantity, 1, 1000)) return "BAD_QUANTITY";
    const src = d.slots[from], dst = d.slots[to];
    if (src === null) return "EMPTY_SOURCE";
    if (quantity > src.qty) return "SOURCE_SHORT";
    if (dst !== null) {
      if (src.uid !== null || dst.uid !== null ||
          src.def !== dst.def) return "INCOMPATIBLE";
      if (dst.qty + quantity > DEF.get(src.def).maxStack)
        return "STACK_LIMIT";
      dst.qty += quantity;
    } else {
      d.slots[to] = { ...src, qty: quantity };
    }
    src.qty -= quantity;
    if (src.qty === 0) d.slots[from] = null;
    return { type: "Transferred", from, to, quantity };
  });
}
function equip(s, uid, expectedRevision) {
  return transaction(s, expectedRevision, d => {
    if (!id(uid)) return "BAD_INSTANCE_ID";
    const item = d.slots.find(i => i !== null && i.uid === uid);
    if (!item) return "NOT_OWNED";
    const slot = DEF.get(item.def).equip;
    if (slot === null) return "NOT_EQUIPPABLE";
    if (item.condition === 0) return "UNUSABLE";
    if (d.equipment[slot] === uid) return "NO_CHANGE";
    d.equipment[slot] = uid;
    return { type: "Equipped", uid, slot };
  });
}
function unequip(s, slot, expectedRevision) {
  return transaction(s, expectedRevision, d => {
    if (!["hand", "head"].includes(slot)) return "BAD_EQUIPMENT_SLOT";
    if (d.equipment[slot] === null) return "NO_CHANGE";
    const uid = d.equipment[slot];
    d.equipment[slot] = null;
    return { type: "Unequipped", uid, slot };
  });
}
function drop(s, from, quantity, newPickupId, expectedRevision, actor) {
  return transaction(s, expectedRevision, d => {
    if (!validSlot(from)) return "BAD_SLOT";
    if (!integer(quantity, 1, 1000)) return "BAD_QUANTITY";
    if (!position(actor)) return "BAD_ACTOR";
    if (!id(newPickupId)) return "BAD_PICKUP_ID";
    if (d.pickups.some(p => p.id === newPickupId))
      return "PICKUP_ID_EXISTS";
    if (d.pickups.length >= LIMIT.maxPickups) return "WORLD_LIMIT";
    const item = d.slots[from];
    if (item === null) return "EMPTY_SOURCE";
    if (quantity > item.qty) return "SOURCE_SHORT";
    if (item.uid !== null &&
        Object.values(d.equipment).includes(item.uid)) return "EQUIPPED";
    const dropped = { ...item, qty: quantity };
    item.qty -= quantity;
    if (item.qty === 0) d.slots[from] = null;
    d.pickups.push({
      id: newPickupId, x: actor.x, y: actor.y, item: dropped
    });
    return { type: "Dropped", pickupId: newPickupId,
      def: dropped.def, quantity };
  });
}
function encode(s) { validate(s); return JSON.stringify(s); }
function decode(text) {
  if (typeof text !== "string" || text.length > LIMIT.maxSaveChars)
    return { ok: false, reason: "LOAD_LIMIT" };
  try {
    const parsed = JSON.parse(text);
    validate(parsed);
    return { ok: true, state: frozen(parsed) };
  } catch {
    return { ok: false, reason: "INVALID_SAVE" };
  }
}
function worldPickup(name, item, x = 0, y = 0) {
  return { id: name, x, y, item };
}
function fixture(slots, pickups = []) {
  return ready({
    schema: 1, catalogVersion: CATALOG_VERSION, revision: 0,
    slots, equipment: { hand: null, head: null }, pickups
  });
}
function fresh() {
  return fixture([stack("seed.radish", 7), null, null, null], [
    worldPickup("p-seeds", stack("seed.radish", 8), 1, 0),
    worldPickup("p-can", unique("tool.can", "can-a", 80), 0.5, 0),
    worldPickup("p-hat", unique("costume.hat", "hat-a"), 0, 1),
    worldPickup("p-beans", stack("seed.bean", 6), 1, 1)
  ]);
}

// Kiểm thử chạy ngay; không cần gói bên ngoài hoặc API của engine.
let checks = 0;
function check(ok, label) {
  checks++;
  if (!ok) throw new Error("TEST: " + label);
}
function same(a, b, label) {
  check(JSON.stringify(a) === JSON.stringify(b), label);
}
function accepted(result) {
  check(result.ok, "expected success");
  check(validate(result.state), "valid result");
  return result.state;
}
function failed(s, call, reason) {
  const before = encode(s);
  const r = call();
  check(!r.ok && r.reason === reason, "reason " + reason);
  check(r.state === s, "failure keeps original reference");
  check(encode(s) === before, "failure keeps original bytes");
  return r;
}
function totals(s) {
  const out = Object.fromEntries([...DEF.keys()].map(k => [k, 0]));
  for (const i of s.slots) if (i) out[i.def] += i.qty;
  for (const p of s.pickups) out[p.item.def] += p.item.qty;
  return out;
}
const actor = Object.freeze({ x: 0, y: 0 });
let s = fresh();
const initialTotals = totals(s);
s = accepted(pickup(s, "p-seeds", 8, 0, actor));
same(s.slots.map(i => i && i.qty), [10, 5, null, null], "fill order");
s = accepted(pickup(s, "p-can", 1, s.revision, actor));
s = accepted(equip(s, "can-a", s.revision));
s = accepted(transfer(s, 1, 3, 2, s.revision));
failed(s, () => drop(s, 2, 1, "drop-can", s.revision, actor), "EQUIPPED");
s = accepted(unequip(s, "hand", s.revision));
s = accepted(drop(s, 2, 1, "drop-can", s.revision, actor));
s = accepted(pickup(s, "p-hat", 1, s.revision, actor));
s = accepted(equip(s, "hat-a", s.revision));
failed(s, () => pickup(s, "p-beans", 3, s.revision, actor), "NO_SLOTS");
s = accepted(transfer(s, 3, 1, 2, s.revision));
s = accepted(pickup(s, "p-beans", 3, s.revision, actor));
same(totals(s), initialTotals, "all items conserved");
check(s.revision === 10 && massG(s) === 410, "main totals");
same(s.slots.map(i => i === null ? null :
  [i.def, i.qty, i.uid]), [
  ["seed.radish", 10, null], ["seed.radish", 5, null],
  ["costume.hat", 1, "hat-a"], ["seed.bean", 3, null]
], "main slots");
same(s.equipment, { hand: null, head: "hat-a" }, "equipment refs");
same(decode(encode(s)).state, s, "save round trip");
check(Object.isFrozen(s) && Object.isFrozen(s.slots) &&
  Object.isFrozen(s.slots[0]), "deep frozen state");

// Thiếu ô sau khi đã điền tạm 3 hạt: phải hủy toàn bộ draft.
const full = fixture([
  stack("seed.radish", 7), stack("seed.bean", 5),
  unique("costume.hat", "hat-b"), unique("tool.can", "can-b")
], [worldPickup("parcel", stack("seed.radish", 8))]);
failed(full, () => pickup(full, "parcel", 8, 0, actor), "NO_SLOTS");
const merged = accepted(pickup(full, "parcel", 3, 0, actor));
check(merged.slots[0].qty === 10 && massG(merged) === 1300,
  "full bag can merge compatible units");
check(merged.pickups[0].item.qty === 5, "explicit remainder");

const heavy = fixture([
  unique("tool.can", "can-local"), null, null, null
], [worldPickup("another", unique("tool.can", "can-world"))]);
failed(heavy, () => pickup(heavy, "another", 1, 0, actor), "NO_WEIGHT");

let one = fresh();
failed(one, () => pickup(one, "p-seeds", 1, 9, actor), "STALE");
for (const q of [0, -1, 0.5, NaN, Infinity, "2"]) {
  failed(one, () => pickup(one, "p-seeds", q, 0, actor), "BAD_QUANTITY");
}
failed(one, () => pickup(one, "p-seeds", 9, 0, actor), "SOURCE_SHORT");
failed(one, () => pickup(one, "missing", 1, 0, actor), "NOT_FOUND");
failed(one, () => pickup(one, "p-seeds", 1, 0, { x: NaN, y: 0 }),
  "BAD_ACTOR");
const onEdge = fixture([null, null, null, null], [
  worldPickup("edge", stack("seed.radish", 1), 1.5, 0)
]);
accepted(pickup(onEdge, "edge", 1, 0, actor));
const outside = fixture([null, null, null, null], [
  worldPickup("edge", stack("seed.radish", 1), 1.500001, 0)
]);
failed(outside, () => pickup(outside, "edge", 1, 0, actor), "TOO_FAR");
const afterCan = accepted(pickup(one, "p-can", 1, 0, actor));
failed(afterCan, () => pickup(afterCan, "p-can", 1, 0, actor), "STALE");
failed(afterCan, () => pickup(afterCan, "p-can", 1,
  afterCan.revision, actor), "NOT_FOUND");
let moved = accepted(equip(afterCan, "can-a", afterCan.revision));
failed(moved, () => equip(moved, "can-a", moved.revision), "NO_CHANGE");
moved = accepted(transfer(moved, 1, 3, 1, moved.revision));
check(moved.slots[3].uid === "can-a" &&
  moved.equipment.hand === "can-a", "UID survives slot move");
failed(moved, () => transfer(moved, 0, 3, 1, moved.revision),
  "INCOMPATIBLE");
failed(moved, () => transfer(moved, 0, 0, 1, moved.revision), "SAME_SLOT");
failed(moved, () => transfer(moved, -1, 1, 1, moved.revision), "BAD_SLOT");
failed(moved, () => drop(moved, 0, 1, "p-seeds", moved.revision, actor),
  "PICKUP_ID_EXISTS");
const broken = fixture([unique("tool.can", "broken", 0), null, null, null]);
failed(broken, () => equip(broken, "broken", 0), "UNUSABLE");
const capped = clone(fresh());
capped.revision = LIMIT.maxRevision;
ready(capped);
failed(capped, () => pickup(capped, "p-seeds", 1,
  LIMIT.maxRevision, actor), "REVISION_LIMIT");

// Mọi JSON lỗi bị từ chối; không thử sửa âm thầm để "cứu" save.
function badSave(edit) {
  const value = clone(fresh());
  edit(value);
  check(!decode(JSON.stringify(value)).ok, "reject invalid save");
}
badSave(v => { v.schema = 2; });
badSave(v => { v.catalogVersion = "garden-v2"; });
badSave(v => { v.extra = true; });
badSave(v => { v.slots.pop(); });
badSave(v => { v.slots[0].qty = 11; });
badSave(v => { v.slots[0].qty = "7"; });
badSave(v => { v.slots[0].uid = "not-a-stack"; });
badSave(v => { v.slots[0].def = "seed.unknown"; });
badSave(v => { v.equipment.hand = "missing"; });
badSave(v => { v.slots[1] = unique("tool.can", "can-a"); });
badSave(v => { v.pickups[0].item.qty = 1001; });
badSave(v => { v.revision = 1.1; });
badSave(v => { v.pickups[0].x = 10001; });
for (const text of ["{", "null", "[]", "true"]) {
  check(!decode(text).ok, "invalid root or syntax");
}
check(decode(" ".repeat(LIMIT.maxSaveChars + 1)).reason === "LOAD_LIMIT",
  "bounded string input");

// Kiểm tra nhiều tổ hợp: quy tắc sức chứa độc lập với đường phân ô.
for (let initial = 0; initial <= 10; initial++) {
  for (let amount = 1; amount <= 50; amount++) {
    const root = fixture([
      initial ? stack("seed.radish", initial) : null, null, null, null
    ], [worldPickup("bulk", stack("seed.radish", amount))]);
    const before = encode(root);
    const r = pickup(root, "bulk", amount, 0, actor);
    const shouldFit = initial + amount <= 40;
    check(r.ok === shouldFit, "capacity property");
    check(encode(root) === before, "property original immutable");
    if (shouldFit) {
      check(validate(r.state), "property result valid");
      check(massG(r.state) === (initial + amount) * 10, "property mass");
      same(totals(r.state), totals(root), "property conservation");
      check(r.state.pickups.length === 0, "property source consumed");
      check(r.state.revision === 1, "property one revision");
    } else {
      check(r.reason === "NO_SLOTS" && r.state === root,
        "property failure rollback");
    }
  }
}
for (let a = 1; a <= 10; a++) {
  for (let b = 1; b <= 10; b++) {
    for (let q = 1; q <= a; q++) {
      const root = fixture([
        stack("seed.radish", a), stack("seed.radish", b), null, null
      ]);
      const r = transfer(root, 0, 1, q, 0);
      check(r.ok === (b + q <= 10), "transfer capacity property");
      if (r.ok) {
        check(validate(r.state), "transfer valid");
        check(massG(r.state) === massG(root), "transfer conserves mass");
        check(r.state.slots[1].qty === b + q, "transfer exact target");
        check(r.state.slots[0] === null ? q === a :
          r.state.slots[0].qty === a - q, "transfer exact source");
      } else {
        check(r.reason === "STACK_LIMIT" && r.state === root,
          "transfer rejects overflow");
      }
    }
  }
}

console.log(JSON.stringify({
  revision: s.revision,
  massG: massG(s),
  slots: s.slots.map(i => i === null ? null :
    { def: i.def, qty: i.qty, uid: i.uid }),
  equipment: s.equipment,
  pickups: s.pickups.map(p => ({ id: p.id, qty: p.item.qty })),
  checks
}, null, 2));
```

## 8. Đọc kết quả: điều đã chứng minh và điều chưa chứng minh

Khi chạy nguyên khối mã, kết quả in ra có revision 10, khối lượng 410 g, các ô đúng thứ tự và `checks: 5410`. Các phần chính của đầu ra:

```json
{
  "revision": 10,
  "massG": 410,
  "slots": [
    { "def": "seed.radish", "qty": 10, "uid": null },
    { "def": "seed.radish", "qty": 5, "uid": null },
    { "def": "costume.hat", "qty": 1, "uid": "hat-a" },
    { "def": "seed.bean", "qty": 3, "uid": null }
  ],
  "equipment": { "hand": null, "head": "hat-a" },
  "pickups": [
    { "id": "p-beans", "qty": 3 },
    { "id": "drop-can", "qty": 1 }
  ],
  "checks": 5410
}
```

Danh sách `pickups` trong đầu ra được rút gọn còn ID và số lượng; trạng thái thật vẫn giữ vị trí, mã loại và dữ liệu cá thể. Trường `condition` cũng không bị mất khỏi root chỉ vì bảng tóm tắt không in nó.

### 8.1. Các nhóm kiểm thử bảo vệ hợp đồng nào?

| Nhóm | Lỗi mà nó chủ động tìm |
|---|---|
| Lượt dọn vườn đầy đủ | Sai thứ tự ô, quên nguồn còn lại, tính thêm khối lượng khi trang bị |
| Gói tám hạt nhưng chỉ còn chỗ cho ba | Sửa dở root thật trước khi biết đủ chỗ |
| Hai bình vượt giới hạn 1.500 g | Có ô trống nhưng nhận vật quá nặng |
| Revision cũ và nguồn đã hết | Nhận lại một vật từ snapshot cũ |
| Biên khoảng cách 1,5 | Dùng nhầm điều kiện nghiêm ngặt hoặc trộn đơn vị |
| Chuyển bình đang dùng sang ô khác | Trang bị phụ thuộc chỉ số ô thay vì UID |
| Bản lưu sai schema, loại, số lượng hoặc UID | Coi mọi JSON đọc được là save hợp lệ |
| Quét nhiều tổ hợp chồng | Một số lượng có thể đi qua nhánh khác và phá giới hạn |
| Chuyển giữa hai chồng gần đầy | Cộng quá giới hạn hoặc giảm nguồn dù đích từ chối |

Trong nhóm quét, mỗi ca tạo root riêng. Một ca thành công không làm thay đổi dữ kiện của ca tiếp theo. Không suy ra kết quả bằng cách cộng dồn 550 lượt nhặt vào một túi.

Hàm `failed` kiểm cả mã lý do, việc trả đúng tham chiếu root cũ và chuỗi mã hóa root trước/sau. Đây là ba cách quan sát của mô hình thử nghiệm, không phải bằng chứng rằng một engine hay bộ lưu trữ bất kỳ cũng có giao dịch nguyên tử.

### 8.2. Giới hạn thực thi

Chương trình đã kiểm tra luật dữ liệu và thuật toán. Nó không kiểm tra:

- Collider của nhân vật có chạm đúng node vật nhặt ngoài cảnh hay không.
- Người chơi có nhìn được số lượng, tên và lý do thất bại ở độ phân giải thực không.
- Phím nhặt có xung đột với nút xác nhận trong túi hay không.
- Animation cầm bình, điểm gắn mô hình, âm thanh hoặc rung tay cầm.
- Mất điện khi ghi file, đồng bộ nhiều máy hoặc tranh chấp qua mạng.
- Thời gian xử lý thật trong dự án có hàng nghìn vật nhặt.

Số phép kiểm không phải số khung hình/giây và không chứng nhận trải nghiệm hoàn chỉnh. Những phần ấy cần ca tích hợp riêng, chỉ được báo đã kiểm tra sau khi thực sự chạy trên hệ đích.

### 8.3. Chi phí và đường tối ưu đúng lúc

Với bốn ô và tối đa 64 vật nhặt, sao chép và kiểm tra toàn bộ root là lựa chọn dễ đọc. Việc quét mảng phụ thuộc số ô và số vật nhặt; đóng băng và mã hóa cũng có chi phí. Tránh gọi các hàm này mỗi khung nếu không có lệnh thay đổi.

Khi dữ liệu lớn lên, có thể dùng chỉ mục `uid → vị trí`, `pickupId → bản ghi`, cấu trúc dữ liệu chia sẻ bất biến hoặc một bộ ghi tập trung có nhật ký thay đổi. Mỗi chỉ mục là dữ liệu dẫn xuất cần giữ đồng bộ hoặc dựng lại được. Không thay một vòng lặp bốn ô bằng nhiều cache khó kiểm chứng chỉ vì mong muốn “tối ưu”.

Khi đo, ghi kích thước dữ liệu, số lệnh mỗi giây, thời gian p50/p95 của lệnh, số phân bổ và lượng GC trong điều kiện tái hiện. Không dùng thời gian chạy toàn bộ bộ kiểm thử có hàng nghìn assertion để thay cho chi phí một lệnh nhặt trong trò chơi thật.

## 9. Lưu, tải và giữ danh tính qua nhiều lần chơi

### 9.1. Dữ liệu cần lưu và dữ liệu phải dựng lại

Một snapshot của bài gồm:

- `schema` và `catalogVersion`.
- Revision của root.
- Nội dung từng ô, mã loại, số lượng, UID và tình trạng khi có.
- Tham chiếu trang bị.
- Các vật nhặt còn hiện diện trong miền thế giới đang lưu.

Không cần lưu sprite đang hiển thị, văn bản đã dịch, icon, số ô được tô sáng hay tổng khối lượng dẫn xuất. Những giá trị ấy được dựng từ dữ liệu và chính sách hiện hành.

Hướng dẫn [Saving games của Godot](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html) trình bày việc chọn đối tượng cần duy trì và tuần tự hóa dữ liệu để phục hồi. Trong bài này, schema, kiểm tra dung lượng và quy tắc giao dịch là thiết kế riêng; tài liệu engine không thay thế các bất biến đó.

### 9.2. Parse thành công không có nghĩa load thành công

`JSON.parse` tạo giá trị JavaScript từ chuỗi JSON, và cú pháp sai có thể gây `SyntaxError`. Nhưng chuỗi `"null"`, mảng `[]` hoặc `{"qty": -20}` đều có thể hợp cú pháp mà không phải root túi đồ. Đó là lý do `decode` parse rồi mới gọi `validate`. Xem [MDN về JSON.parse](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/parse) cho hành vi cú pháp; validator miền trò chơi vẫn là trách nhiệm của dự án.

Mã từ chối:

- Phiên bản schema hoặc catalog không khớp.
- Số ô khác bốn, chồng rỗng hoặc vượt giới hạn.
- Mã loại không có trong catalog.
- Số lượng dưới dạng chuỗi, phân số hoặc vượt miền đã định.
- UID trùng giữa túi và thế giới.
- Trang bị trỏ đến vật không thuộc túi, sai ô hoặc không dùng được.
- Khối lượng vượt chính sách.
- Field ngoài schema mà phiên bản hiện tại không hiểu.

Không dùng “thử cắt bớt số lượng cho vừa” như một migration ngầm. Hành động ấy có thể biến lỗi dữ liệu thành mất vật phẩm khó phát hiện. Nếu muốn phục hồi có kiểm soát, giữ bản gốc và báo rõ dữ liệu nào được sửa, thay vì ghi đè duy nhất bản lưu còn lại.

Giới hạn `maxSaveChars` áp dụng độ dài chuỗi theo `text.length` của JavaScript, tức đơn vị mã UTF-16, không phải dung lượng file UTF-8. Adapter đọc file phải đặt thêm giới hạn byte trước khi nạp hết nội dung. Hai giới hạn phục vụ hai ranh giới khác nhau; đừng gọi cả hai là “64 KB” rồi cho rằng tương đương.

### 9.3. Vật đã nhặt không được mọc lại do tải scene

Trong mô hình đơn-scene, snapshot giữ danh sách vật nhặt còn lại; tải sẽ **thay thế** danh sách này, không cộng thêm nó vào một cảnh mới có sẵn toàn bộ vật ban đầu.

Nếu cứ khởi tạo lại `p-seeds` từ scene gốc sau load rồi thêm vật lưu vào, gói đã nhặt hết sẽ xuất hiện lại. Cách xử lý:

1. Chọn một nguồn chân lý cho các vật nhặt được lưu.
2. Gắn ID bền vững cho vật đặt sẵn.
3. Phục hồi trạng thái trước khi bật tương tác và trước khi xây UI.
4. Tạo/hủy phần trình bày để khớp với snapshot.
5. Kiểm tra không có hai bản ghi cùng ID hoặc cùng UID.

Với thế giới nhiều khu vực được stream, một snapshot chỉ của khu vực hiện diện là chưa đủ. Bạn còn cần trạng thái theo khu vực hoặc dấu ghi nhận vật đặt sẵn đã được thu thập. Thiết kế việc dọn dấu đó phải theo vòng đời thế giới. Ví dụ hiện tại chưa triển khai streaming hay cơ chế ấy.

### 9.4. Migration là thay đổi có phiên bản

`schema` mô tả cấu trúc; `catalogVersion` chỉ bộ nội dung mà cấu trúc tham chiếu. Đổi tên hiển thị không nhất thiết đổi mã. Xóa một mã vật phẩm hoặc giảm `maxStack` có thể khiến một save cũ không còn hợp lệ dù schema hình thức không đổi.

Một migration tốt đọc bản cũ, tạo ứng viên mới và chạy validator mới trước khi thay root. Ví dụ chồng 16 hạt ở luật cũ phải tách ra hai chồng ở luật mới. Nếu túi không đủ ô, cần chính sách rõ như hộp nhận đồ phục hồi hoặc từ chối tải với lựa chọn giữ bản cũ. Không tự làm mất sáu hạt để “qua kiểm tra”.

Mã bài chỉ từ chối phiên bản không khớp, không chứa migration. Bạn không nên đổi chuỗi phiên bản trong save để vượt qua kiểm tra mà không chuyển dữ liệu.

### 9.5. Commit bộ nhớ khác với ghi đĩa bền vững

Sau một giao dịch thành công, root trong bộ nhớ đã đổi. Ghi file có thể thất bại vì dung lượng, quyền truy cập hoặc lỗi thiết bị. Đừng báo “đã lưu” chỉ vì `JSON.stringify` trả một chuỗi.

Một adapter thực tế cần phân biệt:

- Snapshot nào được yêu cầu lưu.
- Tác vụ ghi nào đang chạy, có bị bản mới thay thế không.
- Dữ liệu nào đã được đọc lại/kiểm tra theo chính sách.
- Bản dự phòng và cách phục hồi sau lỗi.
- Khi nào được báo lưu thành công cho người chơi.

Ghi tệp tạm rồi đổi tên có thể là một phần chiến lược, nhưng tính nguyên tử và độ bền phụ thuộc hệ thống tệp/nền tảng. Bài chưa chạy các thử nghiệm tắt ứng dụng hoặc lỗi đĩa nên không tuyên bố bảo đảm crash-safe.

## 10. Nối mô hình vào engine và giao diện

### 10.1. Va chạm chỉ tìm ứng viên

Trigger hoặc truy vấn vật lý giúp tạo danh sách vật ở gần, không tự cấp quyền nhặt. Một collider có thể có nhiều phần con; cùng vật có thể xuất hiện trong nhiều callback. Ánh xạ ứng viên về một `pickupId`, rồi gửi lệnh cho chủ sở hữu.

Unity có truy vấn `Physics.OverlapSphere` để lấy các collider trong phạm vi, với tham số lớp và tương tác trigger. Điều đó không tự đảm bảo danh sách tương đương quy tắc nhặt của trò chơi; phải ánh xạ, lọc và xác minh nguồn ở commit. Xem [tài liệu OverlapSphere](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/physics/overlapsphere). Mô hình của bài là 2D số học, không gọi API này và không sao chép thứ tự kết quả của engine.

Ở Godot, định nghĩa có thể là Resource. Cần chú ý quy tắc chia sẻ tài nguyên và tín hiệu thay đổi của custom Resource; không giả định mọi lần sửa field tự phát tín hiệu cập nhật UI. Tham khảo [lớp Resource](https://docs.godotengine.org/en/stable/classes/class_resource.html). Giữ dữ liệu runtime riêng theo quyền sở hữu, kể cả khi hai vật nhặt dùng chung một texture.

### 10.2. Bộ điều phối lệnh tối thiểu

Một vòng tích hợp có thể được mô tả như sau, đây là giả mã chứ không phải API sao chép vào engine:

1. Input đã được định tuyến quyết định đó là “nhặt ở thế giới” hay “xác nhận trong túi”.
2. Chụp ID vật đang focus và revision root mà người chơi đang thấy.
3. Mô phỏng lấy vị trí nhân vật hiện tại và xác minh ngữ cảnh tương tác.
4. Gọi lệnh dữ liệu nối tiếp.
5. Nếu thất bại, giữ root và hiển thị lý do dễ hiểu.
6. Nếu thành công, công bố root mới.
7. Cảnh đối chiếu những vật còn lại để cập nhật node.
8. UI dựng lại ô cần đổi; phản hồi âm thanh/hình ảnh chỉ phát sau commit.

Không để bước 7–8 ghi ngược số lượng vào model. Nếu tải icon thất bại sau commit, vật vẫn thuộc túi; hiển thị icon thay thế và thử dựng lại, không hoàn tiền số lượng tùy tiện.

Tương tự, một node ngoài sân chưa kịp bị hủy sau commit có thể còn nhìn thấy một khung. Vì model đã không còn bản ghi đó, lệnh nhặt tiếp phải bị từ chối. Cần sửa trình bày cho khớp, nhưng không làm mất nguyên tắc chủ sở hữu.

### 10.3. Dễ dùng và khả năng tiếp cận

Mỗi ô nên có tên đọc được, số lượng, trạng thái trang bị và lý do không thao tác được. Không dùng màu đơn lẻ để phân biệt đầy ô, quá khối lượng và đang trang bị. Ví dụ:

- “Không đủ ô cho 8 hạt. Chỉ còn chỗ gộp 3 hạt.”
- “Bình tưới đang được dùng. Tháo trước khi bỏ xuống.”
- “Vật đã được nhặt. Danh sách vừa được cập nhật.”
- “Túi nặng 1.300/1.500 g; gói này cần thêm 210 g.”

Thông tin dự báo chỗ trống là hỗ trợ UI, không bảo đảm commit sau đó còn hợp lệ. Nếu hai thao tác thay đổi root giữa xem và xác nhận, hiển thị trạng thái mới và giữ focus hợp lý.

Kéo-thả nên có đường thay thế bằng chọn nguồn, chọn số lượng, chọn đích rồi xác nhận. Đổi thứ tự ô không nên làm mất vị trí focus không thể khôi phục; lưu ý có thể dùng UID cho cá thể, còn chồng đã bị gộp cần quy tắc chọn ô thay thế. Không bật âm thanh hay rung làm kênh duy nhất để báo thất bại.

Việc có nhãn và phím tắt chưa đủ để chứng nhận giao diện dễ tiếp cận. Cần thử thực tế các luồng bằng phương thức nhập, kích thước chữ và thiết bị hỗ trợ mà dự án nhắm đến. Bài không thực hiện những thử nghiệm đó.

### 10.4. Nhiều người chơi và lệnh lặp

Hai lệnh cùng kỳ vọng revision 5 được xử lý nối tiếp: nếu lệnh đầu thay đổi root lên 6, lệnh sau nhận `STALE`. Cơ chế này giảm tình huống hành động trên snapshot cũ trong một chủ sở hữu. Nó chưa là hệ giao dịch nhiều máy.

Đặc biệt, nếu nhặt ba hạt từ gói tám hạt thành công rồi người gọi gửi lại yêu cầu ba hạt với **revision mới**, chương trình hiểu đó là ý định mới hợp lệ. Nó có thể nhận thêm ba hạt. Revision không thay cho command ID hoặc bộ nhớ kết quả theo nonce.

Đối với mạng hoặc hệ hàng đợi có phát lại, bạn cần thiết kế quyền quyết định ở máy có thẩm quyền, ID yêu cầu, phạm vi và thời hạn giữ receipt, xác minh khoảng cách/nguồn hiện tại, thứ tự command và cách phục hồi khi mất phản hồi. Không chỉ thêm một cờ `picked=true` trên UI rồi gọi là chống lặp hoàn chỉnh.

Bộ đếm revision có trần và từ chối thay đổi khi chạm trần; không tự quấn về 0. Nếu mở rộng thành nhiều phiên, bổ sung thế hệ phiên để command cũ không hợp lệ sau reset. Mã hiện tại không có giao thức phục hồi revision hoặc đồng bộ mạng.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể kiểm tra | Hướng sửa cụ thể |
|---|---|---|
| Vật biến mất khi túi đầy | Hủy node hoặc giảm nguồn trước khi biết toàn bộ yêu cầu có thể nhận | Lập kế hoạch trên draft; chỉ cập nhật model/cảnh sau commit |
| Một gói tám hạt thành thêm ba hạt dù lệnh báo lỗi | `addToBag` đã sửa root thật trước khi phát hiện thiếu ô | Dùng root bất biến hoặc nhật ký rollback có kiểm thử; ca `full` phải giữ đúng bảy hạt cũ |
| Đang mặc mũ mà túi nặng hơn 200 g | Đếm mũ ở cả bag lẫn equipment | Chọn mô hình sở hữu; trong bài chỉ tính ô túi |
| Sắp túi xong nhân vật cầm nhầm vật | Equipment lưu số ô | Dùng UID và xác minh UID còn thuộc túi |
| Hai bình khác tình trạng bị gộp | Khóa gộp chỉ dựa icon hoặc mã loại | Vật có trạng thái riêng dùng cá thể; không gộp nếu chưa có chính sách hợp lệ |
| Hai người hoặc hai callback cùng nhặt | Tin danh sách trigger cũ hoặc không serialize lệnh | Kiểm tra nguồn và revision ở chủ sở hữu, không chỉ tại UI |
| Mỗi lần mở túi đều tăng hiệu ứng trang bị | Widget phát lại hành động trang bị hoặc cộng hiệu ứng từ callback | Widget chỉ đọc; dẫn xuất hiệu ứng từ snapshot hiện tại |
| Đồ đã nhặt xuất hiện lại sau tải | Scene tạo lại vật đặt sẵn rồi ghép thêm save | Phục hồi nguồn chân lý thế giới; không cộng trùng vật ban đầu |
| Save đọc được nhưng load gây lỗi | Chỉ parse JSON, không kiểm cấu trúc/miền/UID | Parse vào ứng viên riêng, validate đầy đủ, giữ phiên cũ khi thất bại |
| Đổi tên dịch làm save không tìm ra đồ | Dùng tên hiển thị làm mã định danh | Giữ mã loại ổn định, tên/icon chỉ là trình bày |
| Nhặt xong model đúng nhưng ô vẫn cũ | UI không nhận snapshot mới hoặc dựa Resource dùng chung mà không phát cập nhật | Theo dõi revision và cập nhật view; kiểm hợp đồng tín hiệu của engine |
| Có ô trống nhưng không nhận bình | Đã vượt khối lượng, nhưng UI chỉ báo “đầy túi” | Trả lý do có loại và số liệu g/ml/ô phù hợp; ví dụ này chỉ dùng g |
| Bỏ đồ tạo hai node ngoài sân | Một lệnh drop thành công nhưng presentation tạo node hai lần | Đối chiếu scene theo `pickupId`; tạo view thiếu, không coi event là lệnh spawn không kiểm tra |
| Kiểm thử đơn vị pass nhưng thao tác nhanh vẫn lỗi | Callback engine, vòng đời scene hoặc input nằm ngoài mô hình đã thử | Thêm kiểm thử tích hợp tái hiện đủ input, commit và scene reload |

Khi điều tra, ghi ID yêu cầu nếu có, revision trước/sau, mã loại, UID, ID nguồn, số lượng, khối lượng và lý do từ chối. Không cần log toàn bộ lịch sử túi không giới hạn mỗi khung. Dùng trace có giới hạn và tránh ghi dữ liệu tài khoản không phục vụ chẩn đoán.

## 12. Bài thực hành

Mỗi bài dưới đây độc lập, bắt đầu từ dữ kiện được nêu riêng. Không dùng root cuối ca dọn vườn trừ khi đề nói rõ. Mọi chỉ số ô tính từ 0. Những vật có tên “bình”, “mũ” dùng đúng khối lượng/giới hạn trong bảng mục 3.

### Bài 1 — Phân chồng và nhận đúng số lượng

Túi có bốn ô: `[9 củ cải, 4 củ cải, 5 đậu, trống]`, revision 0. Nhân vật và vật nhặt ở cùng vị trí. Gói `parcel` có 20 hạt củ cải. Không có trang bị.

Chạy hai ca riêng từ dữ kiện này:

- Ca A yêu cầu nhặt 14 hạt.
- Ca B yêu cầu nhặt 20 hạt.

Hãy ghi kết quả từng ô, khối lượng túi, số lượng còn lại ngoài sân, revision và lý do thất bại nếu có. Viết assertion chứng minh ca thất bại không thay đổi root ban đầu.

### Bài 2 — Phân biệt giới hạn ô và khối lượng

Túi là `[bình 900 g, mũ 200 g, 5 đậu, 10 củ cải]`, cả hai cá thể có UID riêng và chưa trang bị. Gói ngoài sân có 30 hạt củ cải; vị trí hợp lệ; revision 0.

Từ root ban đầu đó, thử độc lập:

- Nhặt 20 hạt.
- Nhặt 21 hạt.

Dùng đúng thứ tự kiểm tra của `addToBag` trong mã. Tính khối lượng giả định sau nhận, chỉ ra mã lý do và giải thích tại sao “vừa đúng 1.500 g” chưa đủ để chấp nhận.

### Bài 3 — Trang bị không phụ thuộc ô

Túi ban đầu: `[5 củ cải, bình can-q tình trạng 80, mũ hat-q tình trạng 100, trống]`, revision 0, `hand` và `head` đều rỗng. Nhân vật ở `(0,0)`, thế giới chưa có vật nhặt.

Thực hiện nối tiếp:

1. Trang bị `can-q`.
2. Chuyển toàn bộ bình từ ô 1 sang ô 3.
3. Bỏ bình từ ô 3 với ID vật nhặt `placed-can`.
4. Tháo `hand`.
5. Bỏ bình từ ô 3, vẫn dùng ID `placed-can`.

Mỗi lệnh lấy revision mới nhất tại lúc gọi. Ghi UID và ô chứa bình sau bước 2, lý do bước 3, revision cuối, khối lượng cuối và nguồn sở hữu bình. Giải thích vì sao cùng ID `placed-can` vẫn hợp lệ ở bước 5.

### Bài 4 — Revision không phải khóa chống lặp vô hạn

Túi ban đầu có bảy củ cải ở ô 0, ba ô trống. Gói `repeat` có tám củ cải, cùng vị trí nhân vật; revision 0.

- Ca A: nhặt cả tám với expected revision 0; sau đó gửi lại đúng lệnh cũ revision 0; cuối cùng gửi lại yêu cầu tám nhưng dùng revision hiện tại.
- Ca B độc lập: nhặt ba với revision 0; sau khi thành công, gửi yêu cầu nhặt ba từ cùng gói nhưng dùng revision mới.

Ghi kết quả từng lệnh, số hạt trong túi, nguồn còn lại và revision cuối mỗi ca. Trả lời: cơ chế hiện tại có phân biệt lần gửi lại sau mất phản hồi với một ý định nhặt mới hay không?

### Bài 5 — Bản lưu có vẻ hợp lý nhưng sai hợp đồng

Bắt đầu mỗi biến thể từ một bản sao JSON của `fresh()` trong chương trình, không cộng dồn các lỗi:

1. Đổi `schema` từ 1 thành 2.
2. Đặt `slots[0].qty = 11`.
3. Thêm vào ô 1 cá thể `tool.can` có UID `can-a`, trong khi `p-can` ngoài sân vẫn chứa cùng UID.
4. Đặt `equipment.hand = "can-a"` nhưng vẫn để bình chỉ nằm ngoài sân.
5. Chỉ thay vị trí hai ô trống cho nhau, không sửa dữ liệu khác.

Dự đoán `decode` nhận hay từ chối từng biến thể và nêu bất biến liên quan. Viết cách cập nhật root đang chơi mà load lỗi không xóa túi. Vì mã trả một lý do tổng quát `INVALID_SAVE`, đề không yêu cầu suy đoán thông báo ngoại lệ nội bộ.

### Bài 6 — Khi khóa gộp cần thêm chất lượng

Đây là bài thiết kế mở rộng, **không chạy trực tiếp bằng catalog hiện tại**. Phiên bản mới có loại `seed.flower` nặng 15 g, tối đa bốn đơn vị mỗi chồng, field `grade` là `A` hoặc `B`. Chồng chỉ gộp khi cùng mã loại và cùng grade. Túi vẫn bốn ô, 1.500 g, không trang bị.

Túi ban đầu là `[A3, B2, trống, trống]`. Gói ngoài sân có sáu hạt `A`, cùng vị trí nhân vật. Yêu cầu nhận đúng sáu.

Hãy:

- Tính bốn ô sau nhận và khối lượng.
- Nêu ít nhất bốn nơi phải cập nhật ngoài nhãn hiển thị.
- Đề xuất ba assertion, trong đó một assertion chứng minh hai hạt grade B không bị nhập nhầm vào grade A.
- Giải thích tại sao không thể chỉ thêm `grade` vào save cũ rồi gọi validator hiện tại và mong nó tự hiểu.

<details>
<summary>Đáp án và cách tự đối chiếu sáu bài</summary>

#### Bài 1

Ban đầu có 13 củ cải, năm đậu; khối lượng `13 × 10 + 5 × 20 = 230 g`.

Ca A: ô đầu nhận 1, ô thứ hai nhận 6, ô trống nhận 7. Túi là `[10 củ cải, 10 củ cải, 5 đậu, 7 củ cải]`; khối lượng `370 g`. Gói còn sáu, revision 1. Tổng 33 củ cải trước/sau gồm cả túi lẫn thế giới.

Ca B: hai chồng cũ chỉ còn chỗ cho bảy hạt; ô trống chứa tối đa mười, tổng chỗ 17. Yêu cầu 20 bị `NO_SLOTS`. Túi giữ `[9, 4, 5 đậu, trống]`, vẫn 230 g; gói còn 20, revision vẫn 0. Không được để hai chồng cũ lên 10 sau thất bại.

Assertion tối thiểu gồm `result.state === initialRoot`, chuỗi `encode(initialRoot)` trước/sau bằng nhau và `result.reason === "NO_SLOTS"`.

#### Bài 2

Khối lượng đầu là `900 + 200 + 100 + 100 = 1300 g`.

Nhặt 20 hạt tạo khối lượng giả định 1.500 g, hợp lệ về khối lượng. Nhưng chồng củ cải đã đủ 10 và không có ô trống, nên `NO_SLOTS`.

Nhặt 21 hạt tạo khối lượng giả định 1.510 g. Mã kiểm khối lượng trước khi điền chồng nên trả `NO_WEIGHT`. Trong cả hai trường hợp root, nguồn 30 hạt và revision 0 được giữ nguyên.

Bài này không yêu cầu thay thứ tự lý do để luôn báo hết ô trước. Điều quan trọng là mã và UI cùng hiểu chính sách ưu tiên thông báo, còn mọi điều kiện đều phải thỏa để commit.

#### Bài 3

Sau bước 1, revision 1, `hand = can-q`. Sau bước 2, revision 2, bình ở ô 3 và `hand` vẫn là `can-q`. Khối lượng chưa đổi: `50 + 900 + 200 = 1150 g`.

Bước 3 trả `EQUIPPED`, giữ revision 2 và chưa tạo `placed-can`. Bước 4 tháo thành công lên revision 3. Bước 5 bỏ bình thành công lên revision 4, ô 3 trống, `hand = null`. Bình vẫn UID `can-q` trong bản ghi thế giới `placed-can`; túi còn 250 g. Mũ vẫn trong túi nhưng không tự trang bị.

ID `placed-can` hợp lệ ở bước 5 vì bước thất bại không hề commit vật nhặt đó. Tuy nhiên bộ cấp ID thực tế vẫn phải bảo đảm duy nhất trong phạm vi lưu; không tạo lại ID của một vật khác đã hiện diện.

#### Bài 4

Ca A: lần đầu nhận tám, túi có 15 hạt trong hai chồng, nguồn hết, revision 1. Lệnh cũ revision 0 trả `STALE`. Yêu cầu mới dùng revision 1 nhưng nguồn đã hết trả `NOT_FOUND`. Kết thúc vẫn 15 hạt và revision 1.

Ca B: lần đầu nhận ba, ô 0 lên 10; gói còn năm, revision 1. Yêu cầu ba với revision 1 hợp lệ: ô 1 nhận ba, gói còn hai, túi có 13, revision 2.

Cơ chế không biết “đây là lần gửi lại sau mất phản hồi”. Với revision mới và nguồn còn, đó là yêu cầu mới. Muốn cùng command ID chỉ được áp dụng một lần cần giao thức bổ sung có receipt/phạm vi/lưu giữ, không chỉ nâng revision của bản gửi lại.

#### Bài 5

Biến thể 1 bị từ chối do không hỗ trợ schema 2. Biến thể 2 bị từ chối vì chồng củ cải vượt 10. Biến thể 3 bị từ chối vì UID trùng giữa túi và thế giới. Biến thể 4 bị từ chối vì trang bị không được trỏ vật chỉ tồn tại ngoài sân. Biến thể 5 được nhận vì đổi hai ô cùng rỗng không tạo dữ liệu sai.

Luồng cập nhật là: nhận kết quả `decode` vào biến riêng; chỉ thay root đang chơi khi `ok` là true. Khi thất bại, giữ root cũ và báo không tải được; không gán `undefined` hoặc một túi trống làm phương án mặc định âm thầm.

#### Bài 6

Điền một hạt A vào ô đầu để thành A4. Bỏ qua B2 vì grade khác. Bốn hạt A tiếp theo vào ô 2, một hạt cuối vào ô 3. Kết quả `[A4, B2, A4, A1]`, tổng 11 hạt, khối lượng `165 g`.

Cần cập nhật mô hình dữ liệu chồng, kiểm tra field/giá trị grade, khóa tương thích trong `addToBag` và `transfer`, biểu diễn thế giới, encode/decode, phiên bản catalog/schema cùng migration, UI và kiểm thử. Khi chia hoặc bỏ xuống, phải giữ grade theo đúng số lượng được chuyển.

Assertion ví dụ: các ô có đúng grade/số lượng như trên; tổng grade A bằng chín và B bằng hai; khối lượng 165 g; gói A đã hết; root cũ không đổi. Bộ kiểm tra `exact` hiện tại không cho field lạ và catalog chưa có loại hoa, nên không thể tự suy ra ý nghĩa của field mới. Phải mở rộng luật có phiên bản rồi chuyển dữ liệu có chủ ý.

</details>

## 13. Câu hỏi tự kiểm tra

Trả lời bằng một ví dụ nhỏ hoặc một bất biến, không chỉ định nghĩa thuật ngữ:

1. Vì sao số ô giao diện không thể thay cho ID cá thể trong ô trang bị?
2. Khi khóa gộp thêm chất lượng, những phép chuyển nào ngoài “nhặt” cũng phải sửa?
3. Tại sao một túi đã dùng đủ bốn ô vẫn có thể nhặt thêm ba hạt?
4. Nếu lệnh nhận tám chỉ tìm được chỗ cho ba, bạn chứng minh rollback bằng những quan sát nào?
5. Khi một node vật nhặt chưa kịp biến mất sau commit, tại sao root vẫn không được nhận lại vật đó?
6. Save chứa JSON hợp cú pháp nhưng trang bị trỏ vật ngoài sân phải bị xử lý thế nào?
7. Khi callback hiển thị hiệu ứng thất bại sau một lần nhặt thành công, có nên trả lại số lượng không? Ranh giới nào quyết định?
8. Đổi revision của một yêu cầu gửi lại có bảo đảm chống nhặt lặp không?

<details>
<summary>Đáp án gợi ý tám câu hỏi tự kiểm tra</summary>

1. **Vị trí ô thay đổi, danh tính cá thể không đổi.** Sau khi chuyển bình từ ô 1 sang ô 3, trang bị phải vẫn trỏ cùng UID. Tham chiếu bằng chỉ số ô sẽ đọc nhầm vật mới được đặt vào ô cũ; validator cần kiểm UID đó đang thuộc túi và đúng loại ô trang bị.
2. **Mọi thao tác bảo toàn hoặc so sánh dữ liệu chồng đều liên quan.** Ngoài nhận vật, phải xét gộp/chia và chuyển ô, bỏ xuống rồi nhặt lại, tạo ứng viên load và migration. Nếu chỉ sửa khóa gộp của pickup, một lệnh transfer hoặc bản lưu vẫn có thể trộn hai grade hoặc làm mất grade.
3. **Ô đã có vật chưa chắc chồng đã đầy.** Với ô củ cải đang có bảy hạt và giới hạn mười, ba hạt cùng khóa gộp còn chỗ trong chính ô đó; không cần ô trống mới. Khối lượng vẫn phải đạt giới hạn và những ô khác không được sửa để ép yêu cầu qua.
4. **Quan sát cả nguồn lẫn đích và revision tại ranh giới công bố.** Kết quả từ chối phải trả chính tham chiếu root cũ; mã hóa trước/sau giống nhau, ô vẫn bảy hạt, gói vẫn tám và revision không tăng. Một draft nội bộ từng nhận tạm ba hạt không vi phạm hợp đồng nếu draft ấy bị bỏ và không phát tác dụng phụ ra engine.
5. **Node chỉ là biểu diễn, root là nguồn quyết định.** Sau commit nhặt hết, bản ghi pickup đã bị xóa trong root; một callback từ node cũ phải bị từ chối do revision cũ hoặc nguồn không tồn tại. Sửa luồng đối chiếu cảnh để dọn node, không cho node cũ sinh lại quyền sở hữu.
6. **Parse được vẫn phải từ chối dữ liệu sai miền.** Trang bị trỏ UID chỉ ở ngoài sân vi phạm quyền sở hữu của mô hình, nên decode trả lỗi và phiên đang chơi giữ root hợp lệ cũ. Không tự chuyển vật vào túi, xóa tham chiếu hoặc tải nửa bản lưu mà không có chính sách phục hồi riêng.
7. **Không hoàn số lượng chỉ vì hiệu ứng lỗi sau commit.** Quyền sở hữu đã đổi trong giao dịch dữ liệu; icon hay âm thanh thuộc lớp trình bày và cần dựng lại hoặc dùng phương án thay thế. Nếu nghiệp vụ thật sự yêu cầu đảo một hành động, đó phải là lệnh bù có điều kiện mới; lỗi hiển thị đơn lẻ không có quyền âm thầm đổi root.
8. **Không, revision mới có thể biến lần gửi lại thành yêu cầu mới.** Khi gói còn năm và lệnh mới xin ba ở revision hiện hành, chương trình nhận thêm ba như một ý định hợp lệ. Muốn nhận diện phát lại sau mất phản hồi phải thêm command ID và receipt với phạm vi, thời hạn giữ cùng quyền quyết định rõ ràng; revision hiện tại chỉ chặn snapshot cũ.

</details>

Tự dựng thêm ba ca: UID trùng, chồng khác grade hoặc metadata, và tải lại scene sau khi đã nhặt hết nguồn đặt sẵn. Với từng ca, ghi root trước, yêu cầu, lý do/kết quả và tổng số lượng theo loại. Nếu chưa giải thích được trạng thái cuối, chưa nên bổ sung hiệu ứng đẹp để che luồng dữ liệu chưa rõ.

## 14. Checklist nghiệm thu

- [ ] Mã loại bền vững tách khỏi tên đã dịch, node và vị trí ô.
- [ ] Mỗi cá thể có đúng một UID; cùng UID không đồng thời thuộc túi và thế giới.
- [ ] Giới hạn chồng, khối lượng, số ô và chính sách nhận một phần được viết rõ.
- [ ] Mọi từ chối gameplay giữ nguyên cả túi, nguồn và revision.
- [ ] Chỉ một nơi công bố root mới; không có `await` trong đoạn đổi quyền sở hữu.
- [ ] Trang bị tham chiếu đúng vật thuộc túi và không đếm đôi khối lượng.
- [ ] Chuyển ô không làm đổi UID hoặc mất liên kết trang bị.
- [ ] Save có phiên bản, validate trước khi thay root và không tự “cắt bớt” dữ liệu lỗi.
- [ ] Tải cảnh không tự hồi sinh nguồn đã thu thập.
- [ ] UI giải thích được hết ô, quá khối lượng, nguồn đã đổi và vật đang dùng.
- [ ] Có đường thao tác không phụ thuộc kéo-thả hoặc màu sắc đơn lẻ.
- [ ] Báo cáo thử nghiệm phân biệt luật dữ liệu đã chạy với engine, lưu đĩa và UI chưa chạy.

## 15. Tài liệu tham khảo

Các nguồn dưới đây đã được đối chiếu khi soạn bài. Chọn đúng phiên bản engine/API của dự án. Các ID, số lượng, gram, thuật toán giao dịch, schema và dữ kiện vườn là mô hình giảng dạy riêng; tài liệu không xác nhận số liệu hoặc bảo đảm một hệ inventory hoàn chỉnh.

1. [Godot — Resources](https://docs.godotengine.org/en/stable/tutorials/scripting/resources.html): tách tài nguyên dữ liệu khỏi node hành vi và lưu ý tài nguyên dùng chung.
2. [Godot — Resource](https://docs.godotengine.org/en/stable/classes/class_resource.html): cache/tham chiếu tài nguyên và hợp đồng tín hiệu thay đổi của custom Resource.
3. [Godot — Saving games](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html): nhận diện dữ liệu cần duy trì và tuần tự hóa để lưu/tải; không thay thế validation miền trò chơi.
4. [Unity 6000.0 — Physics.OverlapSphere](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/physics/overlapsphere): truy vấn collider theo phạm vi/lớp/trigger ở lớp tích hợp vật lý 3D.
5. [MDN — Number.isSafeInteger](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/isSafeInteger): kiểm tra số nguyên an toàn trước khi áp dụng miền số lượng của trò chơi.
6. [MDN — JSON.parse](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/parse): parse cú pháp JSON; trạng thái túi hợp lệ vẫn cần validator riêng.
