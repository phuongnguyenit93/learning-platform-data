# Thành phần luật chơi, trạng thái, hành động và phản hồi

> Một trò chơi không chỉ là hình ảnh chuyển động: đó là hệ thống nhận hành động, áp dụng luật, chuyển trạng thái và giúp người chơi nhận biết kết quả. Nguyên tắc cốt lõi là để luật quyết định điều gì thật sự xảy ra, còn phản hồi thể hiện kết quả ấy một cách rõ ràng và nhất quán.

## Mục tiêu học tập

- Phân loại được luật, dữ liệu trạng thái, yêu cầu hành động và phản hồi trong một tương tác thu thập vật phẩm.
- Chuyển một mô tả luật tự nhiên thành điều kiện, phép cập nhật và sự kiện kết quả có thể kiểm chứng.
- Lần theo chuỗi hành động trên bản đồ nhỏ và tính đúng vị trí, tài nguyên, vật phẩm cùng trạng thái kết thúc.
- Phát hiện và sửa các sai lệch do thứ tự thắng–thua, thu thập lặp hoặc cập nhật dữ liệu từ giao diện.
- Thiết kế bảng chuyển trạng thái và tiêu chí kiểm tra cho một cơ chế có nhánh bị từ chối mà vẫn phản hồi rõ ràng.

## 1. Bốn thành phần tạo nên một tương tác có ý nghĩa

Hãy xét thao tác đi vào một ô có tinh thể. Nhìn từ bên ngoài, nhân vật di chuyển, tinh thể biến mất, bộ đếm tăng và một âm thanh vang lên. Nhìn từ phía hệ thống, đây là một chuỗi quyết định:

1. Người chơi yêu cầu di chuyển sang ô bên phải.
2. Hệ thống kiểm tra lượt chơi còn hoạt động, bước đi hợp lệ và ô đích nằm trong bản đồ.
3. Luật cập nhật vị trí, trừ năng lượng và xử lý vật phẩm ở ô mới.
4. Hệ thống xác định có thắng hoặc thua sau cập nhật hay không.
5. Giao diện, hình ảnh và âm thanh trình bày trạng thái mới cùng các sự kiện vừa xảy ra.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Luật chơi | Điều gì được phép và hệ quả được tính như thế nào? | Một bước hợp lệ tốn một năng lượng; đủ hai tinh thể mới được thắng ở cửa ra. |
| Trạng thái | Những dữ kiện nào đang đúng tại thời điểm hiện tại? | Nhân vật ở `(1, 0)`, còn hai năng lượng, đã nhặt một tinh thể. |
| Hành động | Chủ thể đang yêu cầu làm gì? | `MOVE` với hướng xuống dưới. |
| Phản hồi | Người chơi nhận biết yêu cầu và kết quả bằng cách nào? | Nhân vật đi xuống, bộ đếm cập nhật, hiện thông báo đã nhặt tinh thể. |

Các thành phần liên quan chặt chẽ nhưng không đồng nghĩa. Nhấn nút là đầu vào; một hành động có thể bị từ chối; phát âm thanh không chứng minh việc nhặt vật phẩm đã được luật chấp nhận.

Mô hình này áp dụng được cho nguyên mẫu 2D, game 3D và trò chơi nhiều người. Engine thay đổi cách đọc thiết bị, mô phỏng hay dựng hình, nhưng vẫn cần trả lời bốn câu hỏi trên.

## 2. Luật chơi: từ mô tả tự nhiên đến quyết định thực thi

Một mô tả như “thu thập tinh thể để chiến thắng” chưa đủ để triển khai. Cần làm rõ người chơi được làm gì, tốn tài nguyên gì và khi nào hệ thống chốt kết quả.

### 2.1. Các nhóm luật thường gặp

| Nhóm luật | Nội dung cần xác định | Ví dụ quyết định rõ ràng |
| --- | --- | --- |
| Khởi tạo | Dữ liệu đầu ván, vị trí, tài nguyên | Bản đồ `3 × 3`, bắt đầu tại `(0, 0)`, ba năng lượng. |
| Hành động hợp lệ | Điều kiện để yêu cầu được chấp nhận | Chỉ đi một ô ngang hoặc dọc khi đang chơi. |
| Chi phí và tài nguyên | Thời điểm trừ, mức trừ, giới hạn | Chỉ trừ một năng lượng khi bước đi được chấp nhận. |
| Tương tác | Cách vật thể ảnh hưởng nhau | Đi vào ô chứa tinh thể sẽ thu thập nó một lần. |
| Mục tiêu và kết thúc | Điều kiện thắng, thua, hòa | Ở cửa ra với hai tinh thể thì thắng; hết năng lượng mà chưa thắng thì thua. |
| Ưu tiên | Cách giải quyết điều kiện cùng xuất hiện | Kiểm tra thắng trước kiểm tra hết năng lượng. |

Đây là luật của ví dụ trong bài, không phải quy tắc bắt buộc cho mọi game. Game khác có thể tính bước hụt vào chi phí hoặc xử lý kết quả theo ưu tiên khác. Điều quan trọng là quyết định phải được ghi rõ và thực hiện nhất quán.

### 2.2. Viết luật dưới dạng điều kiện và hệ quả

Có thể biểu diễn một luật bằng bốn phần: phạm vi áp dụng, điều kiện, biến đổi dữ liệu và kết quả quan sát được.

```text
Luật: Nhặt tinh thể khi đi vào ô chứa nó
Phạm vi: Một bước MOVE đã được chấp nhận trong chế độ PLAYING
Điều kiện: Ô đích vẫn còn tinh thể
Biến đổi: Xóa tinh thể đó khỏi danh sách còn lại; tăng collected thêm 1
Sự kiện: CrystalCollected với vị trí và tổng số đã nhặt
```

Cụm “vẫn còn” có ý nghĩa thực thi: quay lại một ô đã nhặt không được tăng điểm lần nữa. Nếu chỉ kiểm tra tọa độ ô ban đầu mà không cập nhật dữ liệu vật phẩm, luật có thể vô tình cho phép thu thập vô hạn.

### 2.3. Bất biến giúp phát hiện luật bị thực hiện sai

**Bất biến** là điều kiện phải giữ đúng ở các trạng thái hợp lệ, không chỉ ở một tình huống mẫu. Với ván chơi đang xét:

- Vị trí luôn có tọa độ nguyên trong phạm vi `0..2`.
- Năng lượng không âm.
- `collected + số tinh thể còn lại = 2`.
- Ván đã `WON` hoặc `LOST` không tiếp nhận thêm bước di chuyển.
- `WON` chỉ xuất hiện khi người chơi đứng ở cửa ra và đã thu thập đủ tinh thể.

Bất biến không thay thế luật chuyển trạng thái. Nó là cách đối chiếu xem kết quả của nhiều luật phối hợp có còn hợp lệ không.

## 3. Trạng thái: dữ liệu để tiếp tục ván chơi

### 3.1. Trạng thái đầy đủ khác với tên chế độ

Từ “state” thường được dùng theo hai nghĩa:

1. **Trạng thái mô phỏng đầy đủ:** vị trí, vận tốc, tài nguyên, vật phẩm, thời gian, mục tiêu và các dữ kiện khác cần để tiếp tục game.
2. **Trạng thái của máy trạng thái:** nhãn chế độ như `PLAYING`, `PAUSED`, `WON`, `LOST`.

Nhãn `PLAYING` không đủ để khôi phục một ván. Cần biết nhân vật đang ở đâu và tài nguyên nào còn lại. Ngược lại, chỉ có vị trí cũng không cho biết hiện tại có cho phép di chuyển hay không.

```json
{
  "phase": "PLAYING",
  "player": { "x": 1, "y": 0 },
  "energy": 2,
  "collected": 1,
  "crystals": ["1,1"]
}
```

Đây là ảnh chụp trạng thái sau bước đầu sang phải. Kích thước bản đồ và vị trí cửa ra nằm trong cấu hình cố định, không cần lặp lại trong mọi ảnh chụp.

Máy trạng thái hữu hạn hữu ích khi các chế độ có hành vi khác nhau. Tuy nhiên, không cần tạo một trạng thái máy riêng cho mọi tọa độ. Trong bài này, chế độ quyết định nhóm hành động được phép, còn tọa độ và năng lượng là dữ liệu của ván. Chương [State của Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/state.markdown) trình bày sâu hơn cách tổ chức hành vi theo trạng thái; không bắt buộc phải dùng một lớp đối tượng cho mỗi chế độ trong nguyên mẫu nhỏ.

### 3.2. Dữ liệu nguồn, dữ liệu suy ra và dữ liệu trình bày

Nếu giao diện có dòng “còn thiếu một tinh thể”, có thể tính từ `2 - collected`. Không nhất thiết lưu thêm `missingCrystals` rồi cập nhật thủ công ở mọi nhánh.

- **Dữ liệu nguồn:** vị trí, năng lượng, danh sách tinh thể chưa nhặt, chế độ.
- **Dữ liệu suy ra:** chuỗi bộ đếm, tỷ lệ thanh năng lượng, có đủ điều kiện mở cửa hay không.
- **Dữ liệu trình bày:** tiến độ hoạt ảnh, âm lượng hiệu ứng, thời gian mờ dần thông báo.

Dữ liệu trình bày vẫn là trạng thái của ứng dụng, nhưng không nhất thiết thuộc trạng thái quyết định kết quả ván. Hoạt ảnh nhân vật đang ở giữa hai ô không có nghĩa luật cần công nhận một ô thứ ba.

Nếu cả `collected` lẫn danh sách vật phẩm được lưu để tiện truy cập, cần cập nhật chúng trong cùng một chuyển trạng thái và kiểm tra bất biến tương ứng. Đó là dữ liệu dư thừa có kiểm soát, không phải hai nguồn sự thật độc lập.

### 3.3. Trạng thái chỉ có nghĩa trong ngữ cảnh luật

Ảnh chụp dữ liệu và phiên bản luật phải được hiểu cùng nhau. Khi thay quy tắc từ “hai tinh thể để thắng” sang “ba tinh thể để thắng”, bản lưu cũ có thể không còn tương thích. Trong hệ thống lớn, cấu hình màn chơi, phiên bản dữ liệu và cách chuyển đổi bản lưu cần được quản lý riêng.

Với bài nhập môn, chỉ cần nhớ: lưu tọa độ là chưa đủ nếu không biết bản đồ, luật và các tài nguyên gắn với tọa độ ấy.

## 4. Hành động: ý định được chuẩn hóa trước khi áp dụng luật

### 4.1. Đầu vào thiết bị không phải luật chơi

Phím mũi tên, nút trên tay cầm và thao tác vuốt có thể cùng ánh xạ thành:

```json
{ "type": "MOVE", "dx": 0, "dy": 1 }
```

Tách ánh xạ thiết bị khỏi luật giúp đổi cách điều khiển mà không viết lại cơ chế di chuyển. Trong quy ước tọa độ của bài, `x` tăng sang phải, `y` tăng xuống dưới.

Không phải đầu vào nào cũng đi thẳng vào mô phỏng. Khi người chơi đang gõ tên trong ô nhập văn bản, phím mũi tên có thể dành cho giao diện. Lớp định tuyến cần quyết định ngữ cảnh nào nhận thao tác.

### 4.2. Hành động là yêu cầu, chưa phải sự thật

Phân biệt hai tên gọi:

- `MoveRequested` hoặc lệnh `MOVE`: chủ thể muốn di chuyển.
- `PlayerMoved`: hệ thống đã chấp nhận và cập nhật vị trí.

Sự khác biệt quan trọng khi hành động có thể thất bại. Lệnh di chuyển ra ngoài bản đồ không được phát sự kiện “đã di chuyển” rồi âm thầm giữ nguyên vị trí.

Trong game nhiều người có máy chủ quyết định kết quả, phía người chơi có thể gửi ý định, còn hệ thống có thẩm quyền kiểm tra điều kiện. Việc hiển thị dự đoán cục bộ, nếu có, không đồng nghĩa hành động đã được xác nhận. Bài này chỉ xây mô hình một người chơi, chưa triển khai giao thức mạng hay dự đoán.

### 4.3. Kiểm tra theo nhiều lớp

Một yêu cầu nên được xử lý theo thứ tự ổn định:

1. **Hình dạng dữ liệu:** có `type`, tham số đúng kiểu và thuộc tập cho phép.
2. **Ngữ cảnh:** ván có đang ở chế độ tiếp nhận hành động này không.
3. **Điều kiện của luật:** đủ tài nguyên, ô đích hợp lệ, mục tiêu còn tồn tại.
4. **Biến đổi:** cập nhật dữ liệu liên quan thành một kết quả nhất quán.
5. **Kết thúc và sự kiện:** xác định kết quả cuối rồi cung cấp thông tin cho các hệ thống trình bày.

Ví dụ, `dx = 100` không phải “đi nhanh hơn”; đó là yêu cầu không thuộc tập di chuyển một ô. `dx = 1, dy = 1` cũng bị từ chối vì luật chỉ cho phép bốn hướng, không cho đi chéo.

## 5. Chuyển trạng thái và sự kiện kết quả

Với luật cố định `R`, trạng thái hiện tại `S` và hành động `A`, mô hình cơ bản là:

```text
apply(R, S, A) → (S_mới, danh_sách_sự_kiện)
```

Nếu yêu cầu bị từ chối, có thể giữ nguyên `S` và trả sự kiện nêu lý do. “Không đổi trạng thái game” không có nghĩa “không có gì để phản hồi”.

Cách triển khai dễ suy luận là để hàm xử lý không trực tiếp phát âm thanh, đọc bàn phím hay sửa giao diện. Nó nhận dữ liệu và trả dữ liệu. Sau đó các hệ thống khác quyết định cách biểu diễn kết quả.

```mermaid
flowchart TD
    I["Thiết bị hoặc giao diện"] --> A["Hành động đã chuẩn hóa"]
    A --> V{"Dữ liệu và điều kiện hợp lệ?"}
    S["Trạng thái hiện tại"] --> V
    V -->|Không| N["Giữ nguyên trạng thái và nêu lý do"]
    V -->|Có| T["Áp dụng luật và cập nhật nguyên tử"]
    T --> C["Xác định tiếp tục, thắng hoặc thua"]
    C --> O["Trạng thái mới và sự kiện kết quả"]
    N --> F["Phản hồi cho người chơi"]
    O --> F
    O --> S
```

“Nguyên tử” ở đây nghĩa là các hệ thống quan sát kết quả logic hoàn chỉnh, không phải trạng thái trung gian “đã cộng tinh thể nhưng chưa xóa vật phẩm”. Nó không khẳng định mọi engine tự động cung cấp giao dịch hay khóa đa luồng.

### 5.1. Sự kiện không thay thế trạng thái

`CrystalCollected` ghi nhận chuyện vừa xảy ra. Danh sách tinh thể còn lại cho biết chuyện gì đang đúng. Nếu HUD mới mở hoặc màn hình được dựng lại, nó cần đọc trạng thái hiện tại thay vì mong sự kiện cũ được phát lại.

Ngược lại, chỉ so sánh hai trạng thái có thể làm mất thông tin cần cho hiệu ứng. Năng lượng giảm có thể do di chuyển, bẫy hoặc một luật khác. Sự kiện có kiểu và dữ liệu rõ ràng giúp chọn phản hồi phù hợp.

### 5.2. Tách xử lý tức thời và hàng đợi

Trong nguyên mẫu nhỏ, có thể xử lý danh sách sự kiện ngay sau cập nhật. Với nhiều hệ thống, hàng đợi giúp tách nơi phát sinh khỏi nơi tiêu thụ. Cần quy định thứ tự và vòng đời để không phát lại cùng hiệu ứng hoặc để hàng đợi tăng vô hạn. Xem chương [Event Queue của Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/event-queue.markdown) để hiểu thêm đánh đổi khi đưa sự kiện qua hàng đợi.

Không phải mọi thông tin đều cần đi qua một “event bus” toàn cục. Một lời gọi hàm rõ ràng thường đủ cho nguyên mẫu. Mục tiêu là ranh giới trách nhiệm, không phải tăng số lớp kiến trúc.

## 6. Phản hồi: giúp người chơi hiểu mối quan hệ nhân quả

Phản hồi tốt giúp người chơi biết thao tác đã được nhận chưa, hành động có được chấp nhận không, dữ kiện nào đã đổi, hoặc vì sao yêu cầu thất bại.

| Kết quả logic | Phản hồi phù hợp | Phản hồi dễ gây hiểu nhầm |
| --- | --- | --- |
| Di chuyển được chấp nhận | Nhân vật chuyển ô, năng lượng giảm một đơn vị | Chạy hoạt ảnh nhưng vị trí logic không đổi. |
| Nhặt tinh thể | Xóa vật phẩm, tăng bộ đếm, thêm biểu tượng hoặc âm thanh | Chỉ phát âm thanh, không cập nhật bộ đếm. |
| Bước đi ngoài bản đồ | Giữ vị trí, báo hướng không hợp lệ | Trừ năng lượng dù luật nói bước hụt không tốn phí. |
| Chưa đủ vật phẩm để thắng | Hiển thị còn thiếu bao nhiêu khi đứng ở cửa | Cửa im lặng khiến người chơi tưởng nút bị hỏng. |
| Ván đã kết thúc | Giữ kết quả ổn định, chỉ dẫn chơi lại | Cho tiếp tục di chuyển phía sau bảng kết quả. |

### 6.1. Phản hồi nhận thao tác và phản hồi kết quả

Nút có thể đổi trạng thái khi được nhấn để báo đã nhận thao tác. Đây không phải lời khẳng định việc dùng vật phẩm hay di chuyển đã thành công. Nếu báo thành công trước khi luật kiểm tra, giao diện có thể đưa ra hai thông điệp trái nhau.

Khi có hoạt ảnh kéo dài, cần quyết định hành động logic diễn ra lúc bắt đầu, tại một mốc trong hoạt ảnh hay khi hoạt ảnh kết thúc. Không có lựa chọn đúng chung cho mọi game. Phải phân biệt “chưa đến mốc xử lý” với “đã xử lý nhưng chưa hiển thị xong”.

### 6.2. Không để hiệu ứng quyết định luật một cách vô tình

Nếu âm thanh bị tắt hoặc thiết bị không hỗ trợ rung, việc thu thập vẫn phải thành công. Nếu người chơi giảm hiệu ứng hình ảnh, điều kiện thắng không được thay đổi.

Không truyền thông tin thiết yếu bằng một màu cố định duy nhất. Có thể kết hợp màu với hình dạng, biểu tượng hoặc chữ để trạng thái vẫn nhận biết được. Đây cũng là hướng dẫn trong [Game Accessibility Guidelines về thông tin màu sắc](https://gameaccessibilityguidelines.com/ensure-no-essential-information-is-conveyed-by-a-fixed-colour-alone/).

Ví dụ, thông báo hết năng lượng có thể có biểu tượng pin rỗng và chữ “Hết năng lượng”, không chỉ làm thanh năng lượng chuyển đỏ. Khi âm thanh cũng được dùng, đó là kênh bổ sung, không phải kênh bắt buộc duy nhất.

## 7. Thứ tự xử lý là một phần của luật

Hai đoạn code chứa cùng các phép cập nhật nhưng khác thứ tự có thể tạo ra hai trò chơi khác nhau.

Giả sử người chơi còn một năng lượng, đã đủ tinh thể và đi vào cửa ra. Sau khi trả chi phí, năng lượng bằng không. Nếu kiểm tra thua trước, người chơi thua; nếu kiểm tra thắng trước, người chơi thắng. Không nên để thứ tự tùy theo script nào tình cờ chạy trước trong một khung hình.

Với ví dụ của bài, thứ tự được chốt là:

1. Kiểm tra lệnh.
2. Kiểm tra ván còn hoạt động.
3. Tính ô đích và kiểm tra biên.
4. Cập nhật vị trí và trừ một năng lượng.
5. Nhặt tinh thể nếu ô đích còn vật phẩm.
6. Nếu đứng ở cửa với đủ hai tinh thể, chốt thắng.
7. Nếu chưa thắng và năng lượng bằng không, chốt thua.
8. Trả kết quả logic đầy đủ để trình bày.

Trong game theo lượt, thứ tự hành động có thể dựa vào lượt hoặc hàng đợi. Trong game thời gian thực, có thể có bước mô phỏng cố định và chính sách giải quyết các hành động rơi vào cùng bước. Cần định nghĩa chính sách ấy; không thể chỉ nói “xử lý đồng thời” rồi bỏ qua xung đột.

Khi dùng yếu tố ngẫu nhiên, muốn tái hiện một ván cần giữ cả nguồn hoặc trạng thái ngẫu nhiên cùng thứ tự hành động. Cùng chuỗi nút bấm chưa đủ nếu kết quả còn phụ thuộc thời gian thực, dữ liệu bên ngoài hoặc số ngẫu nhiên không được kiểm soát.

## 8. Ví dụ hoàn chỉnh: lõi luật của trò chơi Thu gom tinh thể

### 8.1. Đặc tả trước khi viết code

Đây là nguyên mẫu giả định, không phụ thuộc engine. Nó chỉ có lõi luật và nhật ký văn bản, chưa có đồ họa, âm thanh hoặc lưu ván.

- Bản đồ có ba cột và ba hàng, tọa độ từ `(0, 0)` đến `(2, 2)`.
- Nhân vật bắt đầu tại `(0, 0)` với ba năng lượng.
- Có hai tinh thể ở `(1, 0)` và `(1, 1)`.
- Cửa ra ở `(2, 1)`.
- Một bước ngang hoặc dọc hợp lệ tốn một năng lượng. Bước sai không tốn phí.
- Thu thập diễn ra ngay khi bước vào ô có tinh thể.
- Đủ hai tinh thể và đứng ở cửa thì thắng, kể cả vừa dùng hết năng lượng.
- Chưa thắng mà năng lượng về không thì thua.
- Tạm dừng không tốn năng lượng; khi tạm dừng cần tiếp tục ván mới di chuyển lại được.
- Thắng hoặc thua là kết quả cuối ván; ví dụ không có lệnh chơi lại.

```text
       x=0  x=1  x=2
y=0     P    C    .
y=1     .    C    E
y=2     .    .    .

P: nhân vật    C: tinh thể    E: cửa ra
```

### 8.2. Mã JavaScript đầy đủ

Có thể dán toàn bộ đoạn dưới vào một lần trong bảng điều khiển JavaScript của trình duyệt để quan sát nhật ký. Hàm `applyAction` giả định trạng thái đầu vào hợp lệ, được tạo bằng `initialGame` hoặc từ kết quả xử lý trước đó; nó kiểm tra yêu cầu hành động, không phải bộ xác thực bản lưu tùy ý.

```javascript
(() => {
  const WIDTH = 3;
  const HEIGHT = 3;
  const REQUIRED = 2;
  const EXIT = { x: 2, y: 1 };

  function initialGame() {
    return {
      phase: "PLAYING",
      player: { x: 0, y: 0 },
      energy: 3,
      collected: 0,
      crystals: ["1,0", "1,1"]
    };
  }

  function reject(state, reason) {
    return {
      state,
      events: [{ type: "ActionRejected", reason }]
    };
  }

  function applyAction(state, action) {
    if (action === null || typeof action !== "object" ||
        typeof action.type !== "string") {
      return reject(state, "INVALID_ACTION");
    }

    if (action.type === "PAUSE") {
      if (state.phase !== "PLAYING") {
        return reject(state, "CANNOT_PAUSE");
      }
      return {
        state: { ...state, phase: "PAUSED" },
        events: [{ type: "GamePaused" }]
      };
    }

    if (action.type === "RESUME") {
      if (state.phase !== "PAUSED") {
        return reject(state, "CANNOT_RESUME");
      }
      return {
        state: { ...state, phase: "PLAYING" },
        events: [{ type: "GameResumed" }]
      };
    }

    if (action.type !== "MOVE") {
      return reject(state, "UNKNOWN_ACTION");
    }

    if (!Number.isInteger(action.dx) ||
        !Number.isInteger(action.dy) ||
        Math.abs(action.dx) + Math.abs(action.dy) !== 1) {
      return reject(state, "INVALID_DIRECTION");
    }

    if (state.phase !== "PLAYING") {
      return reject(state, "NOT_PLAYING");
    }

    const x = state.player.x + action.dx;
    const y = state.player.y + action.dy;
    if (x < 0 || x >= WIDTH || y < 0 || y >= HEIGHT) {
      return reject(state, "OUT_OF_BOUNDS");
    }

    const key = `${x},${y}`;
    const picked = state.crystals.includes(key);
    const next = {
      ...state,
      player: { x, y },
      energy: state.energy - 1,
      collected: state.collected + (picked ? 1 : 0),
      crystals: state.crystals.filter(item => item !== key)
    };
    const events = [{ type: "PlayerMoved", x, y }];

    if (picked) {
      events.push({
        type: "CrystalCollected",
        x,
        y,
        collected: next.collected
      });
    }

    const atExit = x === EXIT.x && y === EXIT.y;
    if (atExit && next.collected >= REQUIRED) {
      next.phase = "WON";
      events.push({ type: "GameWon" });
    } else if (next.energy === 0) {
      next.phase = "LOST";
      events.push({ type: "GameLost", reason: "NO_ENERGY" });
    } else if (atExit) {
      events.push({
        type: "ExitLocked",
        missing: REQUIRED - next.collected
      });
    }

    return { state: next, events };
  }

  function present(state, events) {
    console.log(
      `phase=${state.phase}; pos=(${state.player.x},${state.player.y}); ` +
      `energy=${state.energy}; crystals=${state.collected}/${REQUIRED}`
    );
    for (const event of events) {
      console.log("event:", JSON.stringify(event));
    }
  }

  let state = initialGame();
  const actions = [
    { type: "MOVE", dx: -1, dy: 0 },
    { type: "MOVE", dx: 1, dy: 0 },
    { type: "PAUSE" },
    { type: "MOVE", dx: 0, dy: 1 },
    { type: "RESUME" },
    { type: "MOVE", dx: 0, dy: 1 },
    { type: "MOVE", dx: 1, dy: 0 },
    { type: "MOVE", dx: 0, dy: 1 }
  ];

  present(state, []);
  for (const action of actions) {
    const result = applyAction(state, action);
    state = result.state;
    present(state, result.events);
  }
})();
```

Đây là đoạn mã minh họa đầy đủ cho mô hình đã đặc tả, không phải bằng chứng một sản phẩm có đồ họa đã được kiểm thử trên thiết bị. Các phép sao chép dữ liệu giúp tránh sửa trạng thái đầu vào; với game lớn, lựa chọn cấu trúc dữ liệu và chi phí sao chép cần được đánh giá riêng.

### 8.3. Lần theo kết quả

| Thao tác | Kết quả | Vị trí | Năng lượng | Đã nhặt | Chế độ |
| --- | --- | --- | --- | --- | --- |
| Khởi tạo | Chưa có hành động | `(0, 0)` | 3 | 0 | `PLAYING` |
| Đi trái | Từ chối vì ngoài bản đồ | `(0, 0)` | 3 | 0 | `PLAYING` |
| Đi phải | Di chuyển và nhặt tinh thể | `(1, 0)` | 2 | 1 | `PLAYING` |
| Tạm dừng | Chuyển chế độ | `(1, 0)` | 2 | 1 | `PAUSED` |
| Đi xuống khi tạm dừng | Từ chối vì không đang chơi | `(1, 0)` | 2 | 1 | `PAUSED` |
| Tiếp tục | Trở lại ván | `(1, 0)` | 2 | 1 | `PLAYING` |
| Đi xuống | Di chuyển và nhặt tinh thể thứ hai | `(1, 1)` | 1 | 2 | `PLAYING` |
| Đi phải | Vào cửa, thắng ở năng lượng cuối | `(2, 1)` | 0 | 2 | `WON` |
| Đi xuống sau khi thắng | Từ chối vì ván đã kết thúc | `(2, 1)` | 0 | 2 | `WON` |

Nhật ký cuối cùng phải giữ `WON`, không chuyển thành `LOST` chỉ vì năng lượng bằng không. Cũng không được thay đổi vị trí sau lệnh cuối.

### 8.4. Các quyết định thiết kế đáng chú ý

1. **Không trừ phí trước khi kiểm tra biên.** Chi phí chỉ phát sinh khi bước đi được chấp nhận, đúng đặc tả của trò chơi này.
2. **Nhặt vật phẩm và xóa vật phẩm trong cùng kết quả.** Quay lại ô cũ không thể cộng thêm tinh thể đã nhặt.
3. **Ưu tiên thắng trước thua.** Quyết định thể hiện rõ ở nhánh `if` và `else if`, không phụ thuộc thứ tự hai hệ thống trình bày.
4. **Hàm trình bày không sửa trạng thái.** Có thể thay nhật ký bằng HUD, hoạt ảnh hoặc âm thanh mà không đổi luật.
5. **Hành động bị từ chối vẫn có dữ liệu phản hồi.** Giao diện có thể dịch mã lý do sang thông báo ngắn hoặc chỉ phản hồi nhẹ với lỗi lặp lại liên tục.

Một nhánh khác để tự lần theo là bắt đầu lại từ trạng thái ban đầu rồi đi phải, phải, xuống. Người chơi tới cửa nhưng mới có một tinh thể và đã hết năng lượng, vì vậy kết quả là `LOST`. Quy tắc cửa ra không tự cấp vật phẩm còn thiếu.

## 9. Từ mô hình đến thói quen triển khai

Khi thiết kế cơ chế mới, đừng bắt đầu bằng danh sách hiệu ứng. Hãy viết trước một bảng chuyển trạng thái nhỏ:

| Trạng thái trước | Yêu cầu | Điều kiện | Trạng thái sau | Sự kiện |
| --- | --- | --- | --- | --- |
| `PLAYING` | `PAUSE` | Luôn hợp lệ trong chế độ này | `PAUSED` | `GamePaused` |
| `PAUSED` | `MOVE` | Không cho phép | Giữ nguyên | `ActionRejected` |
| `PLAYING` | `MOVE` | Đích hợp lệ, có tinh thể | Cập nhật vị trí, tài nguyên, vật phẩm | `PlayerMoved`, `CrystalCollected` |
| `PLAYING` | `MOVE` | Vào cửa với đủ tinh thể | `WON` | `PlayerMoved`, `GameWon` |
| `WON` hoặc `LOST` | `MOVE` | Không cho phép | Giữ nguyên | `ActionRejected` |

Bảng không liệt kê mọi dữ kiện liên tục của game. Nó làm rõ các quyết định quan trọng, sau đó bổ sung tình huống biên và bất biến để kiểm tra.

Một số dấu hiệu cho thấy ranh giới trách nhiệm đang bị trộn:

- Nhân vật đã hiển thị bước đi nhưng luật từ chối mà không có cơ chế sửa lại hình ảnh.
- Vật phẩm biến mất vì callback hoạt ảnh nhưng dữ liệu thu thập chưa cập nhật.
- HUD tự tăng bộ đếm ở một chỗ, trong khi hệ thống nhiệm vụ tăng ở chỗ khác.
- Tạm dừng chỉ ngừng dựng hình, còn trạng thái ván vẫn tiếp tục thay đổi.
- Cùng một lệnh bị nhận hai lần do cả callback phím và callback nút đều gửi vào luật.

Cách xử lý không phải thêm cờ chữa cháy ở mọi nơi. Hãy truy lại một tương tác từ ý định đến kết quả: nguồn đầu vào nào tạo hành động, luật nào chấp nhận, dữ liệu nào được cập nhật và ai chỉ có quyền trình bày.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Tăng `collected` trong callback kết thúc hoạt ảnh nhặt. | Trộn trình bày với luật; tắt hoặc hủy hoạt ảnh có thể làm mất phần thưởng, callback lặp có thể tăng hai lần. | Tăng bộ đếm và xóa vật phẩm trong `applyAction` khi lệnh hợp lệ; hoạt ảnh chỉ đọc `CrystalCollected`, không sửa bộ đếm. |
| Tăng `collected` nhưng giữ nguyên phần tử trong `crystals`. | Hai dữ kiện nguồn không còn nhất quán; quay lại ô cũ có thể nhặt lần nữa. | Trong cùng kết quả, tăng đúng một và xóa đúng vật phẩm vừa nhặt; đối chiếu `collected + crystals.length === 2` ở ví dụ. |
| Trừ năng lượng ngay khi nhận phím, rồi mới kiểm tra biên. | Đầu vào bị coi như hành động thành công; bước hụt cũng tốn phí, trái luật đã công bố. | Chuẩn hóa lệnh, kiểm tra hướng, chế độ và ô đích trước; chỉ trừ một ở nhánh di chuyển được chấp nhận. |
| Dùng hai `if` độc lập cho thắng và hết năng lượng. | Cùng một bước vào cửa cuối có thể ghi `WON` rồi bị `LOST` ghi đè. | Chốt thứ tự trong đặc tả; với bài này dùng `if (atExit && đủVậtPhẩm)` rồi `else if (energy === 0)` để kết quả thắng không bị ghi đè. |
| Chỉ dừng hoạt ảnh khi mở menu tạm dừng. | Trạng thái logic vẫn nhận `MOVE`; đóng menu thấy vị trí hoặc tài nguyên đã đổi ngoài ý muốn. | Chuyển `phase` sang `PAUSED`, từ chối di chuyển bằng kiểm tra chế độ trong lõi luật; `RESUME` mới đưa về `PLAYING`. |
| HUD khôi phục bằng cách chờ lại sự kiện nhặt cũ, hoặc chỉ tô đỏ để báo lỗi. | Sự kiện có thể đã tiêu thụ; màu đơn lẻ không cung cấp lý do và có thể không phân biệt được. | Khi dựng HUD, đọc trạng thái hiện tại để có bộ đếm đúng; dùng chữ hoặc biểu tượng kèm màu cho lý do từ chối. Sự kiện chỉ kích hoạt phản hồi cho thay đổi mới. |

## Bài thực hành

Các dữ kiện dưới đây là tình huống học tập giả định. Làm từng bài độc lập, không nối tài nguyên hoặc kết quả của bài trước sang bài sau.

### Bài 1 — Gắn đúng trách nhiệm

Một nguyên mẫu có sáu mô tả: **A** “mỗi bước hợp lệ tốn một năng lượng”; **B** “nhân vật đang ở `(1, 0)`”; **C** `MOVE(dx=0, dy=1)`; **D** “biểu tượng tinh thể sáng lên sau khi nhặt”; **E** “chỉ thắng ở cửa khi đủ hai tinh thể”; **F** “danh sách vật phẩm còn lại là `["1,1"]`”.

Đầu ra: lập bảng A–F, gán mỗi mô tả vào một trong bốn thành phần luật, trạng thái, hành động, phản hồi; giải thích ngắn từng lựa chọn. Sau đó phân loại `MoveRequested` và `PlayerMoved` thành yêu cầu hoặc kết quả đã được chấp nhận, nêu vì sao không thể dùng chúng thay thế nhau.

### Bài 2 — Từ chối không làm mất tài nguyên

Bản đồ `3 × 3`, tọa độ nguyên `0..2`; `phase=PLAYING`, vị trí `(0, 0)`, năng lượng `2`, `collected=0`, tinh thể còn ở `(1, 0)` và `(1, 1)`. Chỉ cho bước ngang/dọc đúng một ô. Lệnh sai hướng hoặc ra biên không đổi trạng thái; bước hợp lệ trừ một năng lượng rồi nhặt tinh thể nếu có. Chưa thắng mà năng lượng về không thì thua. Xử lý tuần tự ba lệnh: `MOVE(1, 1)`, `MOVE(-1, 0)`, `MOVE(0, 1)`.

Đầu ra: bảng sau từng lệnh gồm nhận/từ chối và lý do, vị trí, năng lượng, `collected`, chế độ, sự kiện; kiểm tra bất biến vật phẩm cuối chuỗi. Viết thêm một câu phản hồi dễ hiểu cho mỗi lệnh bị từ chối, không báo nhầm “đã di chuyển”.

### Bài 3 — Cùng hết năng lượng, khác kết quả

Dùng bản đồ `3 × 3`, cửa `(2, 1)`, yêu cầu đủ hai tinh thể, chi phí bước hợp lệ bằng một. Thắng được kiểm tra trước hết năng lượng; sau kết thúc, lệnh `MOVE` không đổi trạng thái. Hai ca **khởi đầu độc lập**, đều `PLAYING`:

- Ca A: vị trí `(1, 1)`, năng lượng `1`, `collected=2`, `crystals=[]`; nhận `MOVE(1, 0)` rồi `MOVE(0, 1)`.
- Ca B: vị trí `(2, 0)`, năng lượng `1`, `collected=1`, `crystals=["1,1"]`; nhận `MOVE(0, 1)` rồi `MOVE(-1, 0)`.

Đầu ra: bảng trạng thái và các sự kiện cho cả bốn lệnh theo thứ tự của từng ca, giải thích vì sao ca A và B khác kết quả. Cuối cùng nêu một lỗi có thể xuất hiện nếu hai nhánh thắng và thua dùng hai `if` độc lập thay vì thứ tự loại trừ nhau.

### Bài 4 — Thiết kế cơ chế chìa khóa một lần

Thiết kế lõi luật cho bản đồ `2 × 2`, tọa độ `0..1`, người chơi ở `(0, 0)`, năng lượng `4`, `hasKey=false`, `keyOnMap=true`, chìa khóa tại `(1, 0)`, cửa tại `(1, 1)`, `phase=PLAYING`. Chỉ có `MOVE` ngang/dọc một ô; bước đúng tốn một năng lượng, bước sai hướng hoặc ra biên không tốn phí. Vào ô có chìa khóa thì nhận một lần và xóa chìa trên bản đồ. Vào cửa khi mang chìa thì tiêu thụ chìa và thắng; vào cửa khi chưa có chìa vẫn mất phí di chuyển nhưng cửa không mở. Ưu tiên thắng trước hết năng lượng; nếu chưa thắng và năng lượng bằng không thì thua. Sau kết thúc, từ chối mọi `MOVE`.

Đầu ra: bảng điều kiện–cập nhật–sự kiện đủ bao quát di chuyển thường, nhận chìa, cửa khóa, thắng, thua và lệnh bị từ chối; ít nhất ba bất biến. Lần theo đường `phải → trái → phải → xuống` và ghi trạng thái sau từng bước để chứng minh không nhặt chìa hai lần, vẫn thắng ở năng lượng cuối. Bổ sung hai ca kiểm tra độc lập từ trạng thái khởi tạo: đi lên ra biên, và đi xuống rồi phải vào cửa khi chưa có chìa; ghi kết quả cùng phản hồi mong đợi. Có thể dùng mã giả hoặc bảng, không cần dựng đồ họa.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** A và E là **luật** vì quy định chi phí và điều kiện thắng. B và F là **trạng thái** vì ghi dữ kiện của ván ở thời điểm hiện tại. C là **hành động** vì mang ý định di chuyển, chưa xác nhận có được phép hay không. D là **phản hồi** vì giúp nhận ra việc nhặt đã xảy ra nhưng không được tự cấp vật phẩm. `MoveRequested` là yêu cầu; `PlayerMoved` là kết quả đã chấp nhận. Thay yêu cầu bằng sự kiện kết quả sẽ khiến bước bị từ chối vẫn có vẻ đã xảy ra.

**Bài 2.** Cả ba lệnh được kiểm tra trên kết quả của lệnh trước:

| Lệnh | Quyết định và sự kiện | Vị trí sau | Năng lượng | Đã nhặt | Chế độ |
| --- | --- | --- | --- | --- | --- |
| `MOVE(1, 1)` | Từ chối; `ActionRejected(INVALID_DIRECTION)` | `(0, 0)` | 2 | 0 | `PLAYING` |
| `MOVE(-1, 0)` | Từ chối; `ActionRejected(OUT_OF_BOUNDS)` | `(0, 0)` | 2 | 0 | `PLAYING` |
| `MOVE(0, 1)` | Chấp nhận; `PlayerMoved(0,1)` | `(0, 1)` | 1 | 0 | `PLAYING` |

Hai tinh thể vẫn còn nên `0 + 2 = 2`, năng lượng không âm, vị trí trong biên. Hai câu phản hồi phù hợp là “Chỉ được đi ngang hoặc dọc một ô” và “Không thể đi ra ngoài bản đồ”. Không nhặt được gì ở `(0, 1)` vì cả hai tinh thể đều ở cột `x=1`; không được phát `CrystalCollected` cho bước này.

**Bài 3.** Các sự kiện được ghi theo mô hình mã trong sản phẩm mẫu:

| Ca và lệnh | Trạng thái sau | Sự kiện |
| --- | --- | --- |
| A: đi phải | `(2, 1)`, năng lượng `0`, đã nhặt `2`, `WON` | `PlayerMoved`, rồi `GameWon` |
| A: đi xuống | Giữ nguyên kết quả trên | `ActionRejected(NOT_PLAYING)` |
| B: đi xuống | `(2, 1)`, năng lượng `0`, đã nhặt `1`, `LOST` | `PlayerMoved`, rồi `GameLost(NO_ENERGY)` |
| B: đi trái | Giữ nguyên kết quả trên, tinh thể `(1, 1)` vẫn chưa nhặt | `ActionRejected(NOT_PLAYING)` |

A đủ vật phẩm tại cửa nên thắng trước khi xét cạn năng lượng. B chưa đủ vật phẩm nên không thắng và bị chốt thua vì đã hết năng lượng. Ở B, nhánh `GameLost` đã được chọn nên mã mẫu không phát thêm `ExitLocked` trong cùng lượt. Hai `if` độc lập có thể để nhánh hết năng lượng ghi `LOST` đè lên `WON` của A; dùng ưu tiên đã đặc tả và nhánh loại trừ nhau tránh lỗi này.

**Bài 4.** Một bảng xử lý hợp lệ như sau; mọi kiểm tra từ chối nằm trước phép cập nhật, các điều kiện kết thúc được xét sau cập nhật và nhặt chìa:

| Điều kiện | Cập nhật | Sự kiện hoặc phản hồi |
| --- | --- | --- |
| Không `PLAYING`, hướng sai, hoặc đích ra biên | Giữ toàn bộ trạng thái | `ActionRejected` kèm lý do tương ứng |
| Bước hợp lệ | Gán vị trí đích, trừ một năng lượng | `PlayerMoved` |
| Đích là `(1, 0)` và `keyOnMap=true` | `keyOnMap=false`, `hasKey=true` | `KeyCollected` |
| Đích là cửa và đang có chìa | `hasKey=false`, `phase=WON` | `DoorOpened`, `GameWon` |
| Chưa thắng và năng lượng bằng không | `phase=LOST` | `GameLost(NO_ENERGY)` |
| Đích là cửa, chưa có chìa, vẫn còn năng lượng | Giữ `PLAYING`, không tự sinh chìa | `DoorLocked`, chữ “Cần chìa khóa để mở cửa” |

Dòng “bước hợp lệ” là bước nền; sau đó vẫn xét nhận chìa và đúng một nhánh kết thúc. Có thể kiểm tra các bất biến: tọa độ nguyên trong `0..1`; năng lượng không âm; `hasKey` và `keyOnMap` không cùng đúng; `WON` chỉ khi ở cửa, chìa đã lấy khỏi bản đồ và đã tiêu thụ; sau `WON`/`LOST`, mọi `MOVE` giữ kết quả. Không được yêu cầu tổng hai cờ chìa luôn bằng một vì chìa sẽ được tiêu thụ khi thắng.

| Bước | Vị trí | Năng lượng | `hasKey` | `keyOnMap` | Chế độ và kết quả mới |
| --- | --- | --- | --- | --- | --- |
| Khởi tạo | `(0, 0)` | 4 | `false` | `true` | `PLAYING` |
| Phải | `(1, 0)` | 3 | `true` | `false` | `PLAYING`, nhận chìa |
| Trái | `(0, 0)` | 2 | `true` | `false` | `PLAYING`, chỉ di chuyển |
| Phải | `(1, 0)` | 1 | `true` | `false` | `PLAYING`, không phát lại `KeyCollected` |
| Xuống | `(1, 1)` | 0 | `false` | `false` | `WON`, tiêu thụ chìa và mở cửa |

Ca ra biên từ đầu giữ `(0, 0)`, năng lượng `4`, hai cờ chìa ban đầu và `PLAYING`; phản hồi “Không thể đi ra ngoài bản đồ”. Ca không chìa bắt đầu lại: xuống tới `(0, 1)` còn `3` năng lượng, phải tới cửa `(1, 1)` còn `2`, `hasKey=false`, `keyOnMap=true`, vẫn `PLAYING`; cửa báo cần chìa chứ không tự thắng. Hai ca này chứng minh luật phân biệt bước không hợp lệ với bước hợp lệ nhưng chưa đạt mục tiêu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chỉ lưu `phase=PLAYING` chưa đủ để tiếp tục một ván Thu gom tinh thể?
2. Một yêu cầu không đổi trạng thái có cần phản hồi không? Nêu một ví dụ và loại sự kiện phù hợp.
3. Khi HUD được tạo lại giữa ván, nên dựa vào trạng thái hiện tại hay chờ phát lại sự kiện nhặt? Vì sao?
4. Tại sao kiểm tra bất biến không thể thay thế việc đặc tả thứ tự kiểm tra thắng và thua?
5. Nếu đổi nguồn điều khiển từ bàn phím sang tay cầm, phần nào nên thay đổi và phần nào nên giữ nguyên?
6. Nếu tắt âm thanh mà thao tác thu thập không còn tăng bộ đếm, ranh giới trách nhiệm nào đang bị vi phạm và cần sửa ở đâu?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. `PLAYING` chỉ là chế độ cho phép hành động. Để tiếp tục phải có vị trí, năng lượng, tinh thể còn lại, số đã nhặt và cấu hình luật tương thích; nếu thiếu chúng không thể xác định hệ quả của bước tiếp theo.
2. Có. `MOVE` ra biên giữ nguyên ván nhưng trả `ActionRejected(OUT_OF_BOUNDS)` để giao diện giải thích; không phát `PlayerMoved` vì hành động chưa được chấp nhận.
3. Dựa vào trạng thái hiện tại để dựng đúng bộ đếm ngay. Sự kiện diễn tả thay đổi đã xảy ra, có thể đã được tiêu thụ; nếu chỉ chờ sự kiện, HUD mới có thể hiển thị sai dù dữ liệu ván đúng.
4. Bất biến kiểm tra kết quả có hợp lệ nhưng không tự quyết định luật ưu tiên khi hai điều kiện cùng đúng. Phải đặc tả thứ tự để tránh cùng một bước vừa thắng vừa thua hoặc kết quả phụ thuộc thứ tự script.
5. Thay lớp đọc thiết bị và ánh xạ nút thành `MOVE`, `PAUSE`, `RESUME`; giữ phép kiểm tra luật và chuyển trạng thái. Cùng một hành động đã chuẩn hóa phải có cùng ý nghĩa bất kể thiết bị tạo ra nó.
6. Luật đang phụ thuộc vào hệ thống trình bày, chẳng hạn cộng vật phẩm trong callback âm thanh. Chuyển cập nhật bộ đếm và danh sách vật phẩm về lõi luật; hệ thống âm thanh chỉ tiêu thụ sự kiện kết quả nên tắt tiếng không đổi ván.

</details>

## Checklist nghiệm thu

- [ ] Mỗi đầu vào thiết bị được ánh xạ thành một yêu cầu có kiểu và tham số rõ ràng, chưa tự coi là thành công.
- [ ] Bước chéo, bước dài, tham số sai kiểu và bước ra biên bị từ chối mà không trừ năng lượng trong luật của ví dụ.
- [ ] Bước hợp lệ cập nhật vị trí và chi phí đúng một lần trước khi xác định kết quả.
- [ ] Nhặt tinh thể đồng thời xóa nó khỏi dữ liệu nguồn và tăng bộ đếm, không thể nhặt lại cùng tinh thể.
- [ ] Sau mọi bước, vị trí còn trong biên, năng lượng không âm và tổng tinh thể đã nhặt/còn lại đúng bằng hai.
- [ ] Trường hợp đủ vật phẩm và vào cửa với năng lượng cuối cho kết quả `WON`, không bị nhánh thua ghi đè.
- [ ] Khi đang `PAUSED`, `WON` hoặc `LOST`, lệnh di chuyển không làm đổi trạng thái ván.
- [ ] Lệnh bị từ chối có lý do để trình bày nhưng không phát sự kiện khẳng định đã di chuyển.
- [ ] HUD dựng lại từ trạng thái hiện tại, còn âm thanh và hoạt ảnh không được tự cấp tài nguyên hoặc quyết định thắng.
- [ ] Thông tin thiết yếu có chữ hoặc biểu tượng ngoài màu sắc; tắt âm thanh không làm đổi kết quả thu thập.

## 10. Ghi nhớ

Luật xác định khả năng và hệ quả; trạng thái giữ các dữ kiện của ván; hành động mang ý định; phản hồi giúp người chơi hiểu điều vừa xảy ra. Chất lượng của một tương tác phụ thuộc không chỉ việc cập nhật đúng một biến, mà còn ở sự nhất quán giữa cả bốn thành phần.

Một nguyên mẫu tốt có thể chưa đẹp nhưng phải giải thích được vì sao một hành động thành công hoặc thất bại. Khi mô hình đã rõ, việc thêm đồ họa, âm thanh, vật lý hay nhiều người chơi sẽ có nền tảng để mở rộng thay vì che lấp luật chưa được quyết định.

## Tài liệu tham khảo

- [Robert Nystrom — State, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/state.markdown): tổ chức hành vi theo trạng thái và các hạn chế khi kết hợp nhiều chiều trạng thái.
- [Robert Nystrom — Event Queue, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/event-queue.markdown): phân tách nơi tạo và nơi xử lý thông điệp, cùng các đánh đổi về hàng đợi.
- [W3C — State Chart XML (SCXML)](https://www.w3.org/TR/scxml/): tra cứu khái niệm trạng thái, sự kiện và chuyển trạng thái khi cần mô hình hình thức hơn; không phải yêu cầu dùng XML cho nguyên mẫu.
- [Game Accessibility Guidelines — Ensure no essential information is conveyed by a fixed colour alone](https://gameaccessibilityguidelines.com/ensure-no-essential-information-is-conveyed-by-a-fixed-colour-alone/): kết hợp màu với các dấu hiệu khác khi truyền đạt thông tin quan trọng.
