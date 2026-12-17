# Biểu diễn đối tượng, trạng thái và hành vi trong mã

> **Trọng tâm bài học:** biểu diễn đối tượng bằng định danh, dữ liệu và hợp đồng hành vi, rồi làm rõ nơi sở hữu mọi thay đổi liên quan. **Nguyên tắc cốt lõi:** chỉ chốt một trạng thái mới khi điều kiện và bất biến còn đúng; snapshot, hình ảnh và âm thanh đọc kết quả ấy chứ không tự tạo thêm nguồn sự thật.

Một nhân vật nhìn thấy trên màn hình thường đồng thời có vị trí, tài nguyên, quyền hành động và hình thức trình bày. Nếu tất cả đều được coi là một đám biến có thể sửa ở bất kỳ callback nào, nguyên mẫu sẽ sớm xuất hiện những tình huống như “hạt giống đã ở trong giỏ nhưng vẫn nhặt được dưới đất” hoặc “animation đã báo thành công nhưng luật chưa ghi nhận”. Bài học này xây dựng cách biểu diễn để những quan hệ ấy có thể được đọc, cập nhật và kiểm thử rõ ràng.

Trong phạm vi nền tảng phát triển game, mục tiêu không phải chọn một kiến trúc áp dụng cho mọi engine. Ta cần một mô hình đủ nhỏ để giải thích đối tượng nào tồn tại, dữ kiện nào mô tả chúng và đoạn mã nào có quyền tạo ra thay đổi. Ví dụ cuối bài là lõi luật JavaScript tự chứa, không cần engine, dùng để quan sát các quyết định biểu diễn trước khi gắn hình ảnh hay âm thanh.

## Mục tiêu học tập

- Phân biệt định danh đối tượng, giá trị dữ liệu và tham chiếu trong một tình huống game cụ thể.
- Tách cấu hình bất biến, trạng thái lúc chạy, dữ liệu suy ra và dữ liệu trình bày.
- Viết hợp đồng hành vi gồm đầu vào, điều kiện hợp lệ, thay đổi và kết quả được quan sát.
- Chọn vị trí sở hữu trạng thái và cách phối hợp nhiều đối tượng mà không tạo nguồn dữ liệu mâu thuẫn.
- Kiểm chứng tính độc lập giữa hai phiên, tính không đổi khi từ chối lệnh và tính nhất quán của trạng thái kết thúc.

## 1. Đối tượng trong game không đồng nghĩa với một class

### Ba câu hỏi trước khi tạo kiểu dữ liệu

Khi gặp một danh từ như “nhân vật”, “hạt giống”, “cửa” hoặc “vùng trồng”, hãy hỏi:

1. **Có cần phân biệt từng cá thể không?** Hai hạt cùng loại có thể cho cùng hiệu ứng, nhưng nếu chỉ một hạt được nhặt thì cần biết chính hạt nào đã đổi trạng thái.
2. **Có dữ kiện thay đổi theo thời gian không?** Vị trí nhân vật và năng lượng là dữ kiện lúc chạy; ảnh dùng để vẽ thường thuộc cấu hình hoặc tài nguyên.
3. **Ai chịu trách nhiệm cho hành vi?** Việc có dữ liệu nhân vật không có nghĩa mọi luật liên quan phải nằm trong một class nhân vật khổng lồ.

Một mô hình có thể dùng object dữ liệu cùng các hàm xử lý; mô hình khác dùng class với các phương thức; engine có thể cung cấp node, scene hoặc component. Những hình thức ấy là công cụ tổ chức mã, không tự chứng minh rằng luật đã đúng.

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| Thực thể có định danh | Cá thể nào đang tồn tại? | Robot `r1`, hạt `s1` và hạt `s2` |
| Giá trị | Đại lượng hoặc mô tả hiện tại là gì? | Ô số 3, năng lượng 5, hướng sang phải |
| Trạng thái | Những dữ kiện nào cần để tiếp tục xử lý? | Robot ở ô 3, đang mang `s2`, còn 2 năng lượng |
| Hành vi | Hành động nào biến dữ kiện thành kết quả? | Nhặt `s2` nếu robot đứng cùng ô và giỏ trống |
| Hình thức trình bày | Người chơi nhận biết kết quả ra sao? | Biểu tượng giỏ, chữ thông báo, âm thanh nhặt |

Trong JavaScript, một object chứa các thuộc tính; thuộc tính có thể trỏ tới giá trị khác hoặc hàm. Một class giúp tạo và tổ chức các instance theo một giao diện chung. Nhưng một số trạng thái hợp lý không cần có phương thức, còn một số hành vi cần nhìn cả thế giới thay vì chỉ nhìn một instance. Phần cú pháp có thể tra trong [MDN: Working with objects](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Working_with_objects).

### Định danh không phải địa chỉ tham chiếu

Giả sử màn chơi có hai vật phẩm giống nhau:

```js
const a = { id: "s1", kind: "seed", cell: 1 };
const b = { id: "s2", kind: "seed", cell: 1 };
```

Chúng có cùng loại và vị trí nhưng khác định danh. Nếu luật cho phép nhiều vật phẩm cùng ô, cần chính sách chọn một vật phẩm hoặc hiển thị danh sách; không thể coi “cùng ô” là “cùng vật”.

Ngược lại, hai biến có thể cùng tham chiếu một object:

```js
const robot = { energy: 10 };
const selected = robot;
selected.energy = 4;
// robot.energy cũng là 4: đây vẫn là cùng một object.
```

Không có bản sao mới nào được tạo ở phép gán thứ hai. Tên biến khác không tạo ra một thực thể khác.

Một bản sao lấy từ snapshot có thể vẫn mang `id: "r1"`, dù không còn là cùng tham chiếu với object nội bộ. Hai object ấy mô tả cùng định danh trong một phiên, nhưng so sánh `===` không phải phép kiểm tra “cùng nhân vật” ở cấp nghiệp vụ. Khi lưu, tải hoặc chuyển thông tin giữa hệ thống, định danh tường minh hữu ích hơn việc trông chờ giữ nguyên tham chiếu trong bộ nhớ.

ID cũng cần phạm vi. `r1` trong hai phiên độc lập không tự động là cùng robot xuyên phiên. Nếu cần trỏ qua nhiều phiên, phải đưa thêm định danh phiên hoặc thiết kế khác phù hợp. Ví dụ của bài chỉ xử lý ID bên trong một thế giới nhỏ, không thiết kế tài khoản hay đồng bộ mạng.

## 2. Tách bốn nhóm dữ liệu trước khi chọn cấu trúc

### Cấu hình: điều được chọn khi dựng một màn

Ví dụ:

- Chiều dài đường đi là 5 ô.
- Robot bắt đầu với 10 năng lượng.
- Vùng trồng ở ô 4.
- Hai hạt bắt đầu ở ô 1 và ô 3.
- Mục tiêu là trồng đủ hai hạt.

Đây là giả định của màn minh họa. Khi người chơi đi sang phải, cấu hình “năng lượng ban đầu = 10” không được đổi thành 9. Chỉ trạng thái năng lượng hiện tại đổi.

Có thể tái dùng cùng một cấu hình cho nhiều phiên, miễn là cấu hình không bị sửa trong lúc chạy. “Cùng dùng một object” chỉ an toàn khi các bên thực sự chỉ đọc nó. Đóng băng nông một object không tự đóng băng những object lồng bên trong; ví dụ cuối bài đóng băng cả danh sách đặc tả lẫn từng phần tử vì cấu trúc đã biết và nhỏ.

### Trạng thái lúc chạy: điều đã xảy ra và cần được nhớ

Robot cần nhớ ô hiện tại, năng lượng và ID hạt đang mang. Mỗi hạt cần biết nó còn trên đất, đang được mang hay đã trồng. Thế giới cần biết phiên còn chơi, đã thắng hay đã thua.

Đây là những dữ kiện quyết định một lệnh tiếp theo có hợp lệ không. Khi xây snapshot, những dữ kiện này phải đủ để giải thích và tái lập các quyết định trong phạm vi mô hình.

Không phải mọi game đều cần lưu mọi thông tin lịch sử vào trạng thái chính. Nhật ký sự kiện là công cụ khác. Nếu chỉ để biết robot có được nhặt thêm không, một ID hạt đang mang là đủ; không cần quét toàn bộ lịch sử thao tác trước mỗi lần nhặt.

### Dữ liệu suy ra: tính được từ nguồn chuẩn

Số hạt đã trồng có thể đếm từ các hạt có `state: "planted"`. Trong ví dụ nhỏ, ta không lưu thêm một bộ đếm `plantedCount` cùng lúc.

Nếu cả hai cùng tồn tại, mọi lần trồng, hoàn tác hoặc tải bản lưu phải cập nhật hai nơi đúng thứ tự. Đó là một nghĩa vụ nhất quán mới. Có thể đáng làm khi đo được chi phí tính toán hoặc có nhu cầu chuyên biệt, nhưng không nên thêm chỉ vì giao diện cần hiển thị con số.

“Chỉ có một nguồn chuẩn” không có nghĩa cấm mọi bản sao hay cache. Nó nghĩa là phải biết bản nào quyết định sự thật và bản khác được dựng lại, làm mới hoặc loại bỏ theo quy tắc nào.

### Dữ liệu trình bày: điều giúp hiển thị, không được tự cấp quyền

Một icon có thể còn đang bay về giỏ khi hạt đã được nhặt theo luật. Độ lệch hình ảnh tạm thời này không phải lý do giữ hạt ở trạng thái “trên đất”.

| Dữ liệu | Chủ sở hữu hợp lý trong ví dụ | Có quyết định luật nhặt không? |
| --- | --- | --- |
| `seed.state` | Lõi luật thế giới | Có |
| `robot.carrying` | Lõi luật thế giới | Có, cùng bất biến liên đối tượng |
| Tiến độ animation nhặt | Lớp trình bày | Không |
| Nội dung tooltip | Lớp trình bày đọc mô hình | Không tự cấp quyền |
| Số hạt đã trồng hiển thị | Tính từ snapshot | Không làm nguồn cập nhật hạt |

Khi renderer bị tắt, lõi luật vẫn cần tạo cùng trạng thái. Khi âm thanh không phát được, thao tác hợp lệ không được mất tác dụng. Điều này giúp nguyên mẫu được kiểm tra bằng chương trình trước khi có đủ tài nguyên hình ảnh.

## 3. Chọn biểu diễn để giảm tổ hợp vô nghĩa

### Nhiều boolean thường làm số tình huống tăng nhanh

Biểu diễn sau dễ tạo mâu thuẫn:

```js
const seed = {
  isOnGround: true,
  isCarried: true,
  isPlanted: false
};
```

Hai cờ cùng đúng, nhưng đặc tả chỉ cho phép hạt ở một nơi. Một trường hữu hạn làm ý định rõ hơn:

```js
const seed = {
  id: "s1",
  state: "ground",
  cell: 1
};
```

Các giá trị hợp lệ được chọn là `ground`, `carried` và `planted`. Nhưng chỉ đổi tên trường chưa đủ: `state: "planted", cell: 1` vẫn có thể sai nếu quy ước của mô hình yêu cầu hạt đã trồng không còn vị trí dưới đất.

Vì vậy cần cả **hình dạng dữ liệu** lẫn **bất biến**. Trong ngôn ngữ hỗ trợ kiểu tổng có phân biệt, có thể mô tả riêng từng biến thể ở cấp kiểu. Trong JavaScript của bài, một hàm kiểm chứng sẽ bảo vệ hợp đồng lúc chạy và các phép chuyển do lõi luật tạo ra.

### Liên kết giữa các thực thể phải có nghĩa

Robot lưu `carrying: "s1"` thay vì đặt cả object hạt vào bên trong robot. Kho hạt của thế giới giữ object có ID `s1`. Lợi ích là snapshot không cần một đồ thị tham chiếu vòng, và nơi tra trạng thái của hạt rõ ràng.

Đổi lại, phải giữ bất biến:

- Nếu robot mang `s1`, phải tồn tại hạt `s1` với trạng thái `carried`.
- Không có hạt thứ hai cùng được đánh dấu `carried`.
- Nếu không có hạt được mang, `robot.carrying` phải là `null`.
- Hạt trên đất có ô hợp lệ; hạt không còn trên đất có `cell: null`.

Mô hình chứa một liên kết hai chiều để người đọc thấy rõ bài toán phối hợp. Một thiết kế khác có thể chỉ lưu quan hệ ở một phía rồi suy ra phía kia. Không có quy tắc rằng phải luôn lưu cả hai phía; nếu lưu, cần kiểm chứng chúng ở cùng điểm cập nhật.

### Tách vòng đời đối tượng khỏi việc nó có đang được vẽ

Hạt đã trồng vẫn tồn tại trong kho dữ liệu với trạng thái mới. Nó không còn là vật thể nhặt được, nhưng còn giúp đối soát mục tiêu và đọc snapshot.

Trong game khác, có thể xóa hẳn thực thể sau khi tiêu thụ và lưu dấu vết ở nơi khác. Khi làm vậy, phải xác định cách xử lý tham chiếu còn giữ ID của nó. Với object pool, một slot có thể được tái dùng cho cá thể khác; chỉ lưu chỉ số mảng có thể không đủ để phát hiện tham chiếu cũ. Đó là lý do vòng đời và định danh cần được quyết định cùng nhau, không chỉ dựa vào tên biến.

## 4. Hành vi là một hợp đồng, không phải bất kỳ hàm nào sửa biến

Một hành vi dễ kiểm tra thường nêu được năm phần:

1. **Ý định đầu vào:** người chơi muốn làm gì?
2. **Điều kiện:** trạng thái nào cho phép ý định ấy?
3. **Thay đổi:** dữ kiện nào được sửa nếu chấp nhận?
4. **Kết quả:** sự kiện hoặc mã lý do nào giúp bên gọi quan sát?
5. **Bất biến:** điều gì phải còn đúng sau thay đổi?

Ví dụ hợp đồng `PICK`:

| Phần | Quy định |
| --- | --- |
| Đầu vào | Lệnh `{ type: "PICK" }` |
| Điều kiện | Phiên đang chơi, giỏ trống và có hạt trên ô robot |
| Chi phí | Một năng lượng, chỉ khi hành động hợp lệ |
| Thay đổi | Hạt sang `carried`, ô hạt thành `null`, robot giữ ID hạt |
| Sự kiện | `SeedPicked` với ID robot và ID hạt |
| Bị từ chối | Không đổi trạng thái; trả lý do như `HANDS_FULL` |
| Sau cập nhật | Số dư không âm, quan hệ mang hạt khớp ở cả hai phía |

### Lệnh và sự kiện nằm ở hai phía của quyết định

`PICK` là yêu cầu, chưa chứng minh hạt đã được nhặt. `SeedPicked` là thông tin về một kết quả được chấp nhận.

Nếu UI nghe “người chơi nhấn E” rồi tự tăng giỏ, trong khi lõi luật từ chối vì giỏ đầy, hai nguồn dữ liệu sẽ lệch nhau. Thay vào đó:

```mermaid
flowchart TD
    A["Đầu vào người chơi"] --> B["Chuyển thành lệnh có nghĩa"]
    B --> C["Lõi thế giới kiểm tra điều kiện"]
    C --> D{"Lệnh hợp lệ?"}
    D -->|Không| E["Trả lý do, giữ nguyên trạng thái"]
    D -->|Có| F["Tạo trạng thái kế tiếp"]
    F --> G["Kiểm tra bất biến và chốt trạng thái"]
    G --> H["Phát sự kiện kết quả"]
    H --> I["Giao diện, hình ảnh và âm thanh phản ánh"]
    E --> I
```

Sự kiện không nhất thiết là hệ thống hàng đợi phức tạp. Trong nguyên mẫu, nó chỉ là các object trả về cùng kết quả. Cần giữ đúng ý nghĩa trước khi thêm cơ chế truyền thông.

### Khi hành vi liên quan nhiều đối tượng, ai cập nhật?

Có ba lựa chọn thường gặp:

- **Phương thức trên một đối tượng:** hợp lý khi đối tượng sở hữu đủ dữ liệu cần bảo vệ, chẳng hạn đồng hồ tự thay đổi số giây còn lại.
- **Dịch vụ hoặc hàm của thế giới:** hợp lý khi cần phối hợp robot, hạt và điều kiện kết thúc của màn.
- **Hệ thống xử lý một tập component:** phù hợp với nhu cầu tổ chức khác, khi nhiều thực thể chia sẻ cùng loại dữ liệu và quy trình xử lý.

Ví dụ dùng hàm chuyển của thế giới để không buộc robot phải trực tiếp sửa nội bộ hạt, giỏ và mục tiêu của mọi hệ thống khác. Đây là một quyết định cho phạm vi nhỏ, không phải lời khuyên gom toàn bộ game vào một hàm duy nhất.

## 5. Class, hàm dữ liệu và component có thể phối hợp

### Class để giữ ranh giới sở hữu

Một class có thể bảo vệ trạng thái bằng trường riêng và chỉ cung cấp các thao tác hợp lệ. Tuy vậy, nếu một getter trả thẳng object nội bộ, bên ngoài vẫn có thể sửa các object mà nó nhận được.

```js
// Tên private không tự cứu được giao diện này:
class UnsafeWorld {
  #state = { robot: { energy: 10 } };
  snapshot() {
    return this.#state; // Làm lộ tham chiếu thật.
  }
}
```

Giao diện snapshot trong ví dụ hoàn chỉnh trả một bản sao theo cấu trúc đã biết. Lõi luật vẫn là hàm riêng, nên có thể kiểm tra mà không cần renderer. Cú pháp `#state` có cơ chế riêng của JavaScript, khác với quy ước đặt tên `_state`; tham khảo [MDN: Private elements](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Classes/Private_elements).

Đóng gói không phải một phép thay thế cho kiểm chứng. Phương thức bên trong class vẫn có thể viết sai luật. Mục đích là giảm số nơi được sửa dữ liệu, để nghĩa vụ kiểm tra tập trung hơn.

### Kế thừa theo “là một loại” không giải quyết mọi cách phối hợp

Nếu các loại nhân vật chỉ khác khả năng bay, mang đồ, phát sáng và tương tác, cây kế thừa có thể sớm có những tên như “nhân vật bay có giỏ và phát sáng”. Nhiều chiều độc lập đang bị ép vào một trục phân loại.

Có thể tách các năng lực thành phần, rồi kết hợp chúng theo nhu cầu:

- Thành phần di chuyển giữ dữ liệu chuyển động.
- Thành phần chứa đồ giữ sức chứa và nội dung.
- Thành phần trình bày giữ tham chiếu hình/âm cần sử dụng.
- Hệ thống luật quyết định một tương tác có thể diễn ra hay không.

Đổi lại có chi phí: thứ tự cập nhật, giao tiếp giữa thành phần, vòng đời tham chiếu và cách theo dõi lỗi. Một game nhỏ không tự nhiên tốt hơn chỉ vì có thêm nhiều lớp trung gian. Chương [Component của Robert Nystrom](https://github.com/munificent/game-programming-patterns/blob/master/book/component.markdown) bàn về việc giảm ghép nối giữa các miền trách nhiệm; không nên suy ra rằng mọi component đều phải trở thành một thực thể ECS.

**Component nói chung không đồng nghĩa với một ECS hoàn chỉnh.** Một kiến trúc ECS thường làm rõ thực thể, kho component và hệ thống truy vấn/xử lý chúng. Ví dụ của bài chưa có các kho và truy vấn đó, nên không gắn nhãn ECS cho một object có nhiều thuộc tính.

Trong Godot, một scene có thể phối hợp các node mang trách nhiệm khác nhau. Đây là một cách cụ thể của engine để tổ chức đối tượng; phần [Nodes and Scenes](https://docs.godotengine.org/en/stable/getting_started/step_by_step/nodes_and_scenes.html) giải thích cơ chế đó. Khi chuyển ví dụ sang engine, vẫn phải quyết định node nào sở hữu luật và node nào chỉ trình bày.

## 6. Ví dụ hoàn chỉnh: mô hình đối tượng cho “Vườn cuối đường”

### Đặc tả và hình dạng trạng thái

Đường đi có các ô nguyên từ 0 đến 4. Robot `r1` bắt đầu ở ô 0 với 10 năng lượng. Hạt `s1` ở ô 1; hạt `s2` ở ô 3; vùng trồng ở ô 4. Robot chỉ mang một hạt.

- `MOVE` đi đúng một ô sang trái hoặc phải.
- `PICK` nhặt hạt ở ô hiện tại khi giỏ trống.
- `PLANT` trồng hạt đang mang khi robot đứng ở vùng trồng.
- Mỗi hành động được chấp nhận tiêu tốn một năng lượng.
- Lệnh sai hình dạng hoặc không hợp lệ không tốn năng lượng, không tăng lượt.
- Khi đủ hai hạt đã trồng thì thắng. Nếu chưa đủ mà năng lượng về 0 thì thua.
- Nếu trồng đủ ở năng lượng cuối cùng, ưu tiên thắng.
- Sau kết thúc, mọi lệnh hợp lệ về hình dạng đều bị từ chối. Chơi lại tạo trạng thái ban đầu mới.

Mọi con số là giả định dạy học. Không có vật lý liên tục, renderer, kết nối mạng, lưu bản chơi hay nhiều robot. Mẫu tập trung vào quan hệ giữa định danh, dữ liệu và hành vi.

Dạng snapshot:

```js
{
  phase: "playing",
  turn: 0,
  robot: { id: "r1", cell: 0, energy: 10, carrying: null },
  seeds: {
    s1: { id: "s1", state: "ground", cell: 1 },
    s2: { id: "s2", state: "ground", cell: 3 }
  }
}
```

Cấu hình ở ngoài snapshot của trạng thái lúc chạy. Số hạt đã trồng được suy ra, không lưu thêm. Nếu sau này cần lưu bản chơi, gói lưu còn cần nhận diện cấu hình/schema; không thể mặc định một snapshot của màn này dùng cho mọi màn khác.

### Mã JavaScript tự chứa

Lưu phần mã sau thành `vuon-cuoi-duong.cjs` rồi chạy bằng Node.js có hỗ trợ trường private của class. Tệp chứa cả mô hình, cách trình bày văn bản và các phép kiểm tra minh họa. Không cần cài thư viện bên ngoài.

```js
"use strict";
const assert = require("node:assert/strict");

const CONFIG = Object.freeze({
  size: 5,
  startCell: 0,
  initialEnergy: 10,
  bedCell: 4,
  seedSpecs: Object.freeze([
    Object.freeze({ id: "s1", cell: 1 }),
    Object.freeze({ id: "s2", cell: 3 })
  ])
});

function initialState() {
  return {
    phase: "playing",
    turn: 0,
    robot: {
      id: "r1", cell: CONFIG.startCell,
      energy: CONFIG.initialEnergy, carrying: null
    },
    seeds: Object.fromEntries(CONFIG.seedSpecs.map(spec => [
      spec.id, { id: spec.id, state: "ground", cell: spec.cell }
    ]))
  };
}

function cloneState(state) {
  return {
    phase: state.phase,
    turn: state.turn,
    robot: { ...state.robot },
    seeds: Object.fromEntries(Object.entries(state.seeds).map(
      ([id, seed]) => [id, { ...seed }]
    ))
  };
}

function plantedCount(state) {
  return Object.values(state.seeds).filter(
    seed => seed.state === "planted"
  ).length;
}

function expectedPhase(state) {
  if (plantedCount(state) === CONFIG.seedSpecs.length) return "won";
  return state.robot.energy === 0 ? "lost" : "playing";
}

function verifyState(state) {
  const robot = state.robot;
  assert.equal(robot.id, "r1");
  assert.ok(Number.isInteger(robot.cell));
  assert.ok(robot.cell >= 0 && robot.cell < CONFIG.size);
  assert.ok(Number.isInteger(robot.energy));
  assert.ok(robot.energy >= 0 && robot.energy <= CONFIG.initialEnergy);
  assert.ok(Number.isInteger(state.turn));
  assert.equal(state.turn, CONFIG.initialEnergy - robot.energy);
  assert.deepEqual(
    Object.keys(state.seeds).sort(),
    CONFIG.seedSpecs.map(spec => spec.id).sort()
  );
  const carried = [];
  for (const spec of CONFIG.seedSpecs) {
    const seed = state.seeds[spec.id];
    assert.equal(seed.id, spec.id);
    assert.ok(["ground", "carried", "planted"].includes(seed.state));
    if (seed.state === "ground") {
      assert.equal(seed.cell, spec.cell);
    } else {
      assert.equal(seed.cell, null);
    }
    if (seed.state === "carried") carried.push(seed.id);
  }
  assert.ok(carried.length <= 1);
  assert.equal(robot.carrying, carried[0] ?? null);
  assert.equal(state.phase, expectedPhase(state));
}

function commandIsWellFormed(command) {
  if (command === null || typeof command !== "object" ||
      Array.isArray(command)) return false;
  if (!["MOVE", "PICK", "PLANT"].includes(command.type)) return false;
  const keys = Object.keys(command).sort().join(",");
  if (command.type === "MOVE") {
    return keys === "direction,type" &&
      (command.direction === -1 || command.direction === 1);
  }
  return keys === "type";
}

function transition(state, command) {
  verifyState(state);
  const reject = reason => ({
    accepted: false, reason, state, events: []
  });
  if (!commandIsWellFormed(command)) return reject("MALFORMED_COMMAND");
  if (state.phase !== "playing") return reject("FINISHED");

  const robot = state.robot;
  let selectedSeed = null;
  let destination = robot.cell;
  if (command.type === "MOVE") {
    destination += command.direction;
    if (destination < 0 || destination >= CONFIG.size) {
      return reject("OUT_OF_BOUNDS");
    }
  } else if (command.type === "PICK") {
    if (robot.carrying !== null) return reject("HANDS_FULL");
    selectedSeed = Object.values(state.seeds).find(
      seed => seed.state === "ground" && seed.cell === robot.cell
    );
    if (!selectedSeed) return reject("NO_SEED");
  } else {
    if (robot.cell !== CONFIG.bedCell) return reject("NOT_AT_BED");
    if (robot.carrying === null) return reject("HANDS_EMPTY");
    selectedSeed = state.seeds[robot.carrying];
  }

  const next = cloneState(state);
  const events = [];
  if (command.type === "MOVE") {
    next.robot.cell = destination;
    events.push({
      type: "RobotMoved", robotId: robot.id,
      from: robot.cell, to: destination
    });
  } else if (command.type === "PICK") {
    const seed = next.seeds[selectedSeed.id];
    seed.state = "carried";
    seed.cell = null;
    next.robot.carrying = seed.id;
    events.push({
      type: "SeedPicked", robotId: robot.id, seedId: seed.id
    });
  } else {
    const seed = next.seeds[selectedSeed.id];
    seed.state = "planted";
    seed.cell = null;
    next.robot.carrying = null;
    events.push({
      type: "SeedPlanted", robotId: robot.id, seedId: seed.id
    });
  }
  next.robot.energy -= 1;
  next.turn += 1;
  next.phase = expectedPhase(next);
  if (next.phase !== "playing") {
    events.push({ type: "SessionFinished", result: next.phase });
  }
  verifyState(next);
  return { accepted: true, reason: null, state: next, events };
}

class GardenWorld {
  #state;

  constructor() {
    this.#state = initialState();
    verifyState(this.#state);
  }

  snapshot() {
    return cloneState(this.#state);
  }

  dispatch(command) {
    const result = transition(this.#state, command);
    this.#state = result.state;
    return {
      accepted: result.accepted,
      reason: result.reason,
      events: result.events,
      snapshot: this.snapshot()
    };
  }

  restart() {
    this.#state = initialState();
    verifyState(this.#state);
    return this.snapshot();
  }
}

function describe(state) {
  return [
    "phase=" + state.phase,
    "cell=" + state.robot.cell,
    "energy=" + state.robot.energy,
    "carrying=" + (state.robot.carrying ?? "none"),
    "planted=" + plantedCount(state),
    "turn=" + state.turn
  ].join(" ");
}

const world = new GardenWorld();
const fresh = world.snapshot();
assert.equal(world.dispatch({ type: "PICK" }).reason, "NO_SEED");
assert.deepEqual(world.snapshot(), fresh);
assert.equal(
  world.dispatch({ type: "MOVE", direction: -1 }).reason,
  "OUT_OF_BOUNDS"
);
assert.deepEqual(world.snapshot(), fresh);

const route = [
  { type: "MOVE", direction: 1 },
  { type: "PICK" },
  { type: "MOVE", direction: 1 },
  { type: "MOVE", direction: 1 },
  { type: "MOVE", direction: 1 },
  { type: "PLANT" },
  { type: "MOVE", direction: -1 },
  { type: "PICK" },
  { type: "MOVE", direction: 1 },
  { type: "PLANT" }
];
for (const command of route) {
  const result = world.dispatch(command);
  assert.equal(result.accepted, true);
  console.log(command.type, describe(result.snapshot));
}
assert.equal(world.snapshot().phase, "won");
assert.equal(world.snapshot().robot.energy, 0);
assert.equal(world.snapshot().turn, 10);
assert.equal(
  world.dispatch({ type: "MOVE", direction: -1 }).reason, "FINISHED"
);

const outsider = world.snapshot();
outsider.robot.energy = 999;
outsider.seeds.s1.state = "ground";
assert.equal(world.snapshot().robot.energy, 0);
assert.equal(world.snapshot().seeds.s1.state, "planted");

const otherWorld = new GardenWorld();
assert.equal(otherWorld.snapshot().turn, 0);
assert.equal(otherWorld.snapshot().seeds.s1.state, "ground");
assert.deepEqual(world.restart(), fresh);

const exhausted = new GardenWorld();
for (let turn = 0; turn < 10; turn += 1) {
  const direction = turn % 2 === 0 ? 1 : -1;
  assert.equal(
    exhausted.dispatch({ type: "MOVE", direction }).accepted, true
  );
}
assert.equal(exhausted.snapshot().phase, "lost");
assert.equal(plantedCount(exhausted.snapshot()), 0);
console.log("PASS: model, rejection, isolation, restart and outcomes");
```

### Dấu vết đầu-cuối của phiên thắng

| Lượt hợp lệ | Hành động | Ô robot | Năng lượng | Giỏ | Hạt đã trồng |
| --- | --- | --- | --- | --- | --- |
| 0 | Bắt đầu | 0 | 10 | Trống | 0 |
| 1 | Sang phải | 1 | 9 | Trống | 0 |
| 2 | Nhặt | 1 | 8 | `s1` | 0 |
| 3 | Sang phải | 2 | 7 | `s1` | 0 |
| 4 | Sang phải | 3 | 6 | `s1` | 0 |
| 5 | Sang phải | 4 | 5 | `s1` | 0 |
| 6 | Trồng | 4 | 4 | Trống | 1 |
| 7 | Sang trái | 3 | 3 | Trống | 1 |
| 8 | Nhặt | 3 | 2 | `s2` | 1 |
| 9 | Sang phải | 4 | 1 | `s2` | 1 |
| 10 | Trồng | 4 | 0 | Trống | 2, thắng |

Hai lần từ chối trước đường đi không xuất hiện như hai lượt đã dùng. Không có trạng thái “s1 vừa ở ô 1 vừa trong giỏ”: hành động nhặt cập nhật quan hệ ở cùng một bản `next`, rồi mới chốt.

### Vì sao mô hình được chia như vậy?

**Thứ nhất, mỗi phiên có dữ liệu mới.** `initialState()` tạo robot và từng object hạt mới. Hai `GardenWorld` không chia sẻ giỏ hay năng lượng. Chúng có thể cùng đọc cấu hình cố định mà không dùng chung trạng thái lúc chạy.

**Thứ hai, world sở hữu thay đổi liên đối tượng.** Một lần nhặt tác động hạt lẫn robot; một lần trồng còn tác động điều kiện kết thúc. Chúng đi qua cùng `transition` thay vì để animation, robot và vùng trồng sửa ba nơi độc lập.

**Thứ ba, đọc trạng thái không trao quyền ghi.** `snapshot()` sao chép từng lớp có object lồng trong mô hình. Sửa snapshot ở ngoài không sửa thế giới. Nếu thêm mảng vật phẩm hoặc object lồng mới, hàm clone phải được cập nhật; không thể mặc định sao chép nông hiện tại luôn đủ.

**Thứ tư, sự kiện chỉ chứa dữ liệu kết quả.** Sự kiện `SeedPicked` có ID, không đưa ra tham chiếu trực tiếp tới hạt nội bộ. Trong bản mẫu, mảng sự kiện không được giữ trong trạng thái chính. Bên ngoài sửa mảng trả về không thể tăng năng lượng hay hoàn tác việc nhặt.

**Thứ năm, quy tắc kết thúc tập trung.** `expectedPhase` xét mục tiêu trước hết năng lượng. Không để một hàm trồng báo thắng trong khi một callback đồng hồ khác ghi đè thua. Số hạt được suy ra từ trạng thái hạt nên không có bộ đếm phụ cần đồng bộ.

### Giới hạn và trường hợp biên cần đọc đúng

- **Giỏ đầy:** `PICK` bị từ chối dù robot đang đứng trên hạt khác. Hạt dưới đất không đổi; robot không mất năng lượng.
- **Đúng mục tiêu ở năng lượng cuối:** lần trồng vẫn thắng vì thứ tự ưu tiên đã quy định. Kiểm tra `energy === 0` trước mục tiêu sẽ làm sai luật này.
- **Sai hình dạng lệnh:** ví dụ `direction: 2`, thiếu `direction` hoặc thêm khóa ngoài hợp đồng bị từ chối trước khi xét trạng thái phiên. Đây là lựa chọn thứ tự kiểm tra, được viết rõ trong mã.
- **Phát lại cùng lệnh:** nếu lệnh vẫn hợp lệ thì đây là một hành động mới. Mẫu không có ID yêu cầu để chống gửi lặp, không bảo đảm xử lý “đúng một lần” qua mạng.
- **Restart:** tạo dữ liệu mới. Renderer thực tế phải hủy hoặc phân biệt callback của phiên cũ nếu nó giữ công việc bất đồng bộ; lõi đồng bộ hiện tại không có callback trễ.
- **Snapshot từ ngoài:** mẫu chỉ xuất snapshot, chưa nhập bản lưu. `verifyState` kiểm tra những bất biến của mô hình, không phải một bộ kiểm tra schema và nguồn gốc đủ để chấp nhận dữ liệu không tin cậy.
- **Hai hạt cùng ô:** cấu hình hiện tại không có tình huống này. Nếu cho phép, cần chính sách chọn hạt rõ ràng thay vì mặc định `find` luôn phản ánh ý định người chơi.

Việc sao chép trạng thái giúp thấy ranh giới cập nhật trong bài, không chứng minh đây là lựa chọn hiệu năng tốt nhất cho hàng chục nghìn thực thể. Một engine có thể cập nhật tại chỗ nhưng vẫn bảo vệ cùng hợp đồng. Chỉ đổi cách lưu khi có nhu cầu và đo lường tương ứng.

## 7. Đưa mô hình vào engine mà không làm mất quyền sở hữu

Một cách ghép đơn giản là để một script giữ `GardenWorld`; input chuyển phím/nút thành command; sau dispatch, lớp trình bày đọc snapshot và sự kiện để cập nhật.

Ví dụ liên kết:

| Lớp | Đọc | Được ghi | Không nên làm |
| --- | --- | --- | --- |
| Input adapter | Trạng thái phím, lựa chọn UI | Command đầu vào | Tự cấp hạt vì nhấn phím |
| Lõi luật | Cấu hình, trạng thái | Trạng thái kế tiếp | Phụ thuộc animation mới trừ chi phí |
| Presenter | Snapshot, sự kiện kết quả | Chữ, hình, âm, tiến độ hiệu ứng | Sửa năng lượng nội bộ |
| Công cụ kiểm tra | Trạng thái và kết quả lệnh | Dữ liệu thử riêng | Sửa trạng thái phiên đang dùng rồi gọi đó là snapshot |

Trong game 2D hoặc 3D, một entity có thể gắn với nhiều đối tượng engine. Một node nhìn thấy không nhất thiết là nguồn chuẩn của vị trí luật chơi; ngược lại, khi engine vật lý là nguồn có thẩm quyền cho chuyển động, mô hình phải thừa nhận điều đó. Đừng vô tình để cả solver vật lý lẫn hàm luật cùng quyết định vị trí mà không có quy tắc phối hợp.

Nếu chuyển từ một sang nhiều người, cần thêm quyết định về nơi xác nhận lệnh, định danh người điều khiển, thứ tự lệnh và sự khác biệt giữa trạng thái dự đoán với trạng thái được chấp nhận. Đổi `dispatch` thành một lời gọi mạng không tự giải quyết các yêu cầu ấy.

Một nguyên tắc thực dụng là: trước khi thêm một nơi giữ dữ liệu, hãy viết “ai ghi, ai đọc, khi nào dữ liệu có hiệu lực”. Nếu câu trả lời là “mỗi hệ thống sửa một chút”, hãy làm rõ quyền sở hữu trước khi tối ưu cách truyền thông.

## Lỗi thường gặp và cách sửa

| Cách làm hoặc biểu hiện | Hệ quả | Cách sửa có thể kiểm tra |
| --- | --- | --- |
| Mọi thực thể cùng nhận object trạng thái từ một biến template | Nhặt hạt trong phiên A làm hạt phiên B biến mất | Dùng factory tạo object lồng mới; thử hai thế giới cùng cấu hình |
| Trả thẳng tham chiếu nội bộ qua `snapshot()` | UI hoặc công cụ xem có thể vô tình sửa luật | Trả bản sao phù hợp cấu trúc hoặc một giao diện đọc được kiểm soát; thử sửa bản trả về |
| Lưu cả `carryingId`, `hasSeed`, `seedCount` và trạng thái hạt mà không nêu nguồn chuẩn | Các biến mâu thuẫn sau một ca biên | Bớt dữ liệu trùng; với quan hệ còn lưu, kiểm tra bất biến sau mỗi hành động hợp lệ |
| Trừ năng lượng trước khi biết hành động có hợp lệ | Đi ra ngoài hoặc nhặt khi giỏ đầy vẫn mất tài nguyên | Tách kiểm tra điều kiện khỏi áp dụng thay đổi; kiểm tra snapshot trước/sau lệnh bị từ chối |
| Gọi animation xong mới đổi trạng thái vật phẩm | Animation bị ngắt làm mất thay đổi hoặc callback lặp cấp hai lần | Chốt luật trước, để hiệu ứng đọc sự kiện xác nhận |
| Chọn class chỉ bằng tên danh từ | Tạo cây kế thừa sâu nhưng không biết ai cập nhật quan hệ | Bắt đầu bằng dữ liệu, hợp đồng hành vi và quyền sở hữu; chỉ thêm lớp giúp bảo vệ ranh giới |
| Dùng `===` giữa hai snapshot để nhận diện cùng thực thể | So sánh tham chiếu cho kết quả khác mong đợi | So ID trong cùng phạm vi phiên và so trường dữ liệu cần kiểm tra |
| Dùng một hàm clone nông sau khi thêm object lồng | Snapshot vẫn chia sẻ mảng con với mô hình | Cập nhật quy tắc copy theo schema và thêm phép thử sửa phần lồng |

## Bài thực hành

### Bài 1. Chọn nguồn dữ liệu

Một game có nhân vật `p1`, năng lượng hiện tại 7, năng lượng ban đầu của màn 10, hai hạt đã trồng, sprite đang ở khung 3 và dòng chữ “2/2”. Kho hạt đã có hai object trạng thái `planted`.

Hãy phân loại từng dữ kiện thành cấu hình, trạng thái nguồn, dữ liệu suy ra hoặc trình bày. Đề xuất cách tạo dòng chữ, và nêu hậu quả nếu UI tự tăng “2/2” trước khi lõi luật chấp nhận hành động.

### Bài 2. Theo dõi quan hệ mang hạt

Bắt đầu một `GardenWorld` mới. Thực hiện:

1. `MOVE` phải.
2. `PICK`.
3. `MOVE` phải.
4. `MOVE` phải.
5. `PICK`.

Ghi ô robot, năng lượng, lượt, giỏ, trạng thái/ô của từng hạt và lý do từ chối nếu có sau mỗi bước. Giải thích vì sao hành động cuối không được chỉ đổi `robot.carrying` từ `s1` thành `s2`.

### Bài 3. Phát hiện lỗi sao chép

Một lập trình viên thay `snapshot()` bằng:

```js
snapshot() {
  return { ...this.#state };
}
```

Sau đó UI lấy `view = world.snapshot()` và chạy `view.robot.energy = 100`.

Hãy nêu object nào được copy và object nào còn dùng chung; viết hai phép kiểm tra đủ để phát hiện rò rỉ ở `robot` và ở một hạt. Đề xuất sửa cho đúng cấu trúc hiện tại, rồi chỉ rõ điều phải xem lại nếu thêm `robot.inventory.items` là một mảng.

### Bài 4. Thiết kế một lần dùng chìa qua ba đối tượng

Đây là tình huống độc lập, không phải lệnh bổ sung đã có trong `GardenWorld`. Người chơi `p1` ở ô 2, còn 2 năng lượng và mang chìa `k1`. Chìa có `state: "carried"`, `holderId: "p1"`. Cổng `g1` cũng ở ô 2, đang khóa. Phiên đang `playing`. Luật `USE_KEY` chỉ chấp nhận khi phiên đang chơi, người chơi cùng ô cổng, cổng còn khóa, chìa tồn tại và cả quan hệ người mang lẫn chìa đều khớp. Chấp nhận một lần tiêu tốn 1 năng lượng, chuyển chìa sang `consumed`, xóa cả hai đầu quan hệ mang, mở cổng và chốt `won`. Lệnh bị từ chối không đổi dữ liệu; sau thắng mọi `USE_KEY` đúng hình dạng trả `FINISHED`.

Nộp hình dạng trạng thái ban đầu; nguồn chuẩn của từng dữ kiện; hợp đồng cập nhật; bảng kết quả hai lần `USE_KEY` liên tiếp; ít nhất sáu phép thử độc lập, trong đó có quan hệ sai, vị trí khác, snapshot bị sửa và callback trình bày phát lại. Nêu rõ ai được ghi dữ liệu của ba đối tượng. Không cần viết renderer hay mở rộng mã mẫu.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** ID `p1` nhận diện thực thể trong phiên; năng lượng 7 thuộc trạng thái nguồn. Năng lượng ban đầu 10 thuộc cấu hình. Khung sprite 3 thuộc trình bày. Số 2 hạt đã trồng có thể được tính từ kho hạt; nếu kho đó là nguồn chuẩn thì không cần thêm biến nguồn thứ hai. Dòng “2/2” được dựng bằng số đếm đã trồng và mục tiêu. UI cập nhật trước quyết định có thể hiển thị thành công khi lõi luật từ chối, tạo khác biệt giữa thông tin và quyền hành động.

**Bài 2.** Hạt không còn trên đất có `cell: null`:

| Bước | Ô robot | Năng lượng | Lượt | Giỏ | `s1` | `s2` | Kết quả |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Bắt đầu | 0 | 10 | 0 | Trống | ground, 1 | ground, 3 | Chờ |
| 1 | 1 | 9 | 1 | Trống | ground, 1 | ground, 3 | Chấp nhận |
| 2 | 1 | 8 | 2 | s1 | carried, null | ground, 3 | Chấp nhận |
| 3 | 2 | 7 | 3 | s1 | carried, null | ground, 3 | Chấp nhận |
| 4 | 3 | 6 | 4 | s1 | carried, null | ground, 3 | Chấp nhận |
| 5 | 3 | 6 | 4 | s1 | carried, null | ground, 3 | Từ chối `HANDS_FULL` |

Chỉ đổi ID giỏ sẽ làm `s1` còn được đánh dấu `carried` nhưng không còn người mang, trong khi `s2` có thể vẫn trên đất. Đây không phải một phép đổi hạt hợp lệ của luật đang có. Muốn cho đổi hạt, phải đặc tả một hành vi mới, bao gồm chỗ đặt hạt cũ, chi phí và quan hệ sau chuyển.

**Bài 3.** Spread chỉ tạo object ngoài mới. `robot`, `seeds` và các hạt bên trong còn là cùng object với nội bộ. Hai phép kiểm tra minh họa:

```js
const world = new GardenWorld();
const a = world.snapshot();
a.robot.energy = 100;
assert.equal(world.snapshot().robot.energy, 10);

const b = world.snapshot();
b.seeds.s1.state = "planted";
assert.equal(world.snapshot().seeds.s1.state, "ground");
```

Cả hai phải đạt với `cloneState` trong bài và sẽ thất bại với snapshot nông. Cần copy riêng robot, kho hạt và từng object hạt. Nếu thêm mảng `inventory.items`, copy robot bằng spread vẫn chưa copy object inventory và mảng items. Phải quyết định phần tử trong mảng là giá trị bất biến, ID hay object có dữ liệu lồng, rồi sao chép hoặc cung cấp giao diện đọc theo quyết định đó.

**Bài 4.** Một biểu diễn đủ cho tình huống đã giao:

```js
{
  phase: "playing",
  player: { id: "p1", cell: 2, energy: 2, carryingId: "k1" },
  keys: {
    k1: { id: "k1", state: "carried", holderId: "p1" }
  },
  gate: { id: "g1", cell: 2, locked: true }
}
```

`player`, kho `keys` và `gate` là trạng thái nguồn do một bộ điều phối luật của phiên sở hữu. Chữ “có chìa”, icon và khả năng sáng nút được dựng từ snapshot. Nếu có cấu hình vị trí cổng cố định, có thể tách ô 2 khỏi trạng thái lúc chạy; trong biểu diễn đề xuất này, ô cổng được lưu rõ trong snapshot và không có bản vị trí thứ hai.

Bất biến trước khi thực thi: `carryingId` khác `null` phải trỏ tới đúng chìa đang `carried` với `holderId` bằng ID người chơi. Khi chìa đã `consumed`, `holderId` phải là `null` và người chơi không được còn giữ ID ấy. Trong phạm vi màn này, cổng mở là điều kiện thắng; nếu vẫn lưu `phase`, cập nhật và kiểm chứng nó cùng cổng.

Hợp đồng: kiểm tra hình dạng lệnh → kiểm tra phiên còn chơi → kiểm tra quan hệ và tiền điều kiện → tạo bản dữ liệu kế tiếp → đổi đồng thời chìa, người chơi và cổng → kiểm tra bất biến → chốt → phát `GateUnlocked` với các ID. Quan hệ sai là lỗi mô hình cần phát hiện trước khi ghi, không được “tự sửa cho chạy”; cổng khác ô hoặc thiếu chìa là hành động không hợp lệ có lý do từ chối. Không để phương thức animation của cổng tự trừ năng lượng.

| Mốc | Năng lượng | `carryingId` | Chìa: state / holder | Cổng | Phase | Kết quả |
| --- | --- | --- | --- | --- | --- | --- |
| Ban đầu | 2 | k1 | carried / p1 | Khóa | playing | Chờ |
| Dùng lần 1 | 1 | null | consumed / null | Mở | won | Chấp nhận; một `GateUnlocked` |
| Dùng lần 2 | 1 | null | consumed / null | Mở | won | `FINISHED`; không có sự kiện mới |

Một bộ thử độc lập có thể gồm:

| Ca thử từ trạng thái hợp lệ hoặc dữ liệu thử riêng | Kết quả cần xác nhận | Vì sao |
| --- | --- | --- |
| Dùng chìa đúng dữ kiện đề | Bảng lần 1; chỉ một sự kiện mở cổng | Kiểm tra đường đi chính và ba đối tượng cùng đổi |
| Dùng lần hai sau kết quả thứ nhất | Không mất thêm năng lượng, không phát thêm sự kiện | Phiên đã chốt không được thực thi lại hành vi |
| Người chơi ở ô 1, còn dữ kiện khác như ban đầu | Từ chối vì khác ô; snapshot không đổi | Có chìa chưa đủ quyền tác động từ xa |
| `carryingId = "k1"` nhưng `holderId = "p2"` trong dữ liệu thử | Kiểm chứng báo bất biến sai, không ghi một phần | Liên kết phải khớp ở cả hai phía |
| Người chơi không mang chìa, chìa `ground` với holder rỗng | Từ chối thiếu chìa; không tiêu năng lượng | Không dùng ID cũ hoặc icon làm quyền sử dụng |
| Lấy snapshot rồi sửa `player.energy = 999` và chìa thành `consumed` | Mô hình nội bộ vẫn giữ dữ kiện cũ | Đọc dữ liệu không cấp quyền ghi dữ liệu nguồn |
| Phát lại callback âm thanh của lần dùng đã chấp nhận | Năng lượng vẫn 1, chìa vẫn consumed, không có lần dùng mới | Callback chỉ trình bày kết quả; không gọi lại luật như một lệnh người chơi |

Đối với phiên đang chơi nhưng cổng đã mở, quy ước `phase` ở trên đã bị vi phạm: bộ kiểm chứng phải bắt được tổ hợp đó. Không cần thêm nhánh thực thi để hợp thức hóa mọi dữ liệu bất khả đạt. Nếu sản phẩm sau này cho mở cổng mà chưa kết thúc màn, phải thay cả đặc tả lẫn bất biến, không chỉ bỏ một assertion.

</details>

## Câu hỏi tự kiểm tra

1. Hai snapshot khác tham chiếu nhưng cùng `id: "r1"` có thể mô tả cùng robot không? Cần biết thêm phạm vi nào?
2. Vì sao thêm trường private `#state` không ngăn UI sửa dữ liệu nếu `snapshot()` trả thẳng object bên trong?
3. Khi số hạt trồng tính được từ kho hạt, vì sao thêm bộ đếm riêng làm tăng nghĩa vụ nhất quán? Có bao giờ cache vẫn hợp lý không?
4. Vì sao `PICK` và `SeedPicked` không được dùng thay cho nhau?
5. Đặt dữ liệu vào nhiều component có tự giải quyết thứ tự cập nhật quan hệ giữa chúng không? Component khác gì một ECS hoàn chỉnh?
6. `verifyState` chấp nhận một snapshot có chứng minh snapshot đó là bản lưu thật, đúng nguồn và từng đạt tới qua lệnh hợp lệ không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Có, vì snapshot là bản sao giá trị; `===` kiểm tra cùng tham chiếu, không kiểm tra định danh trong game. Cần cùng phạm vi phiên, và thêm định danh phiên hoặc quy tắc liên kết nếu đối chiếu xuyên phiên; `r1` ở hai thế giới độc lập không tự là một cá thể.
2. Private ngăn truy cập trực tiếp tên trường từ ngoài class, không thu hồi tham chiếu mà một phương thức đã trả về. Phải trả bản sao phù hợp schema hoặc một giao diện đọc không làm lộ dữ liệu có thể sửa; cũng phải thử các lớp lồng.
3. Kho hạt và bộ đếm có thể lệch sau trồng, hoàn tác hoặc tải. Nếu đo được việc tính lại quá tốn hoặc có nhu cầu riêng, cache có thể hợp lý nhưng phải chỉ rõ nguồn chuẩn, điểm cập nhật và cách kiểm chứng hoặc dựng lại cache.
4. Lệnh là ý định có thể bị từ chối; sự kiện là kết quả đã được chấp nhận. Cấp vật phẩm từ tín hiệu input sẽ tạo sai trạng thái khi điều kiện không đạt; lớp trình bày phải phản ánh kết quả của luật.
5. Không. Chia thành phần vẫn cần chủ sở hữu, thứ tự và hợp đồng cập nhật liên thành phần. ECS còn tổ chức định danh thực thể, dữ liệu component và hệ thống truy vấn/xử lý theo một mô hình cụ thể; object có nhiều thuộc tính hoặc cây node không tự chứng minh có ECS.
6. Không. Nó chỉ kiểm tra các bất biến mà hàm đã viết. Ví dụ đang dùng dữ liệu nội bộ; nhập bản lưu cần thêm schema, kiểu và phạm vi dữ liệu, phiên bản cấu hình, chính sách khôi phục và yêu cầu về nguồn phù hợp. Hợp lệ theo vài quan hệ dữ liệu cũng không tự chứng minh toàn bộ lịch sử đạt tới.

</details>

## Checklist nghiệm thu biểu diễn đối tượng

- [ ] Nêu rõ ID của thực thể và phạm vi mà ID có ý nghĩa.
- [ ] Tách được cấu hình, trạng thái nguồn, dữ liệu suy ra và dữ liệu trình bày.
- [ ] Chỉ rõ ai được ghi mỗi trường, đặc biệt với quan hệ giữa nhiều thực thể.
- [ ] Các biến thể trạng thái loại trừ nhau không đồng thời được biểu diễn là cùng đúng.
- [ ] Bất biến kiểm tra được cả hai phía của quan hệ mang hạt.
- [ ] Lệnh bị từ chối không tiêu tài nguyên, tăng lượt hoặc phát sự kiện thành công.
- [ ] Thay đổi nhiều đối tượng được kiểm chứng trước khi chốt, không chờ animation.
- [ ] Snapshot được thử sửa cả object ngoài lẫn object lồng mà không làm đổi nội bộ.
- [ ] Hai phiên tạo từ cùng cấu hình không chia sẻ trạng thái lúc chạy.
- [ ] Đã kiểm tra thắng ở năng lượng cuối, lệnh sau kết thúc và chơi lại.
- [ ] Không gọi bộ kiểm chứng nội bộ là cơ chế nhập bản lưu hoặc đồng bộ mạng đã hoàn chỉnh.

## Ghi nhớ khi thiết kế một đối tượng mới

Bắt đầu từ điều cần phân biệt và điều cần bảo vệ, không bắt đầu từ số lượng class. ID giúp nhận diện; trạng thái giúp tiếp tục xử lý; hành vi áp dụng hợp đồng chuyển; trình bày giúp người chơi nhận biết. Chúng liên quan nhưng không thay thế nhau.

Một ranh giới sở hữu tốt làm cho thay đổi đúng dễ đi qua và thay đổi tùy tiện khó lọt vào. Factory trạng thái mới, snapshot không làm lộ tham chiếu và các bất biến liên đối tượng là những công cụ đơn giản để giữ ranh giới ấy.

Khi mẫu bắt đầu lớn, không cần cố giữ nguyên từng hàm. Có thể tách hệ thống, dùng component, thêm cấu trúc dữ liệu hoặc thay chiến lược copy. Điều cần giữ qua lần đổi kiến trúc là nghĩa của lệnh, nguồn dữ liệu chuẩn và bằng chứng rằng các trạng thái trước/sau vẫn đúng luật.

## Tài liệu tham khảo

- [MDN — Working with objects](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Working_with_objects): tra object, thuộc tính, phương thức và so sánh object; dùng để đọc đúng ví dụ tham chiếu và dữ liệu JavaScript của bài.
- [MDN — Private elements](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Classes/Private_elements): tra cú pháp và ranh giới truy cập của trường private `#state`; private không tự ngăn việc một phương thức trả ra tham chiếu nội bộ.
- [Robert Nystrom — Component, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/component.markdown): nguồn của tác giả về việc tách các miền trách nhiệm của một entity và các đánh đổi trong phối hợp thành phần.
- [Godot Engine — Nodes and Scenes](https://docs.godotengine.org/en/stable/getting_started/step_by_step/nodes_and_scenes.html): xem một cách tổ chức đối tượng cụ thể bằng node và scene; ví dụ lõi luật trong bài không phụ thuộc Godot.

