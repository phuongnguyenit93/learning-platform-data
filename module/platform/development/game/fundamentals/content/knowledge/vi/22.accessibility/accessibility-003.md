# Điều chỉnh cỡ chữ, tương phản và mật độ thông tin

> **Trọng tâm bài học:** Điều chỉnh cỡ chữ, tương phản và mật độ bằng các hợp đồng riêng để người chơi giữ được thông tin thiết yếu, đường đọc và lối thoát khi tùy chỉnh giao diện. **Nguyên tắc cốt lõi:** Không ép thu chữ để che lỗi bố cục, không nhận số đo cũ cho cấu hình mới và không dùng kiểm thử số học thay cho bằng chứng render, thiết bị hoặc tác vụ đọc thực.

## Mục tiêu học tập

1. Phân biệt cỡ font danh nghĩa, chiều cao thân ký tự, vùng mực và chiều rộng tiến của chuỗi.
2. Tính tương phản sRGB cho cặp màu đục, rồi mở rộng có điều kiện cho nền bán trong suốt.
3. Giữ lựa chọn cỡ chữ độc lập với chế độ mật độ và cách chia vùng bố cục.
4. Thiết kế đường đọc bằng cuộn một chiều, không ép thu chữ khi hết chỗ.
5. Từ chối số đo cũ hoặc thiếu glyph trước khi nghiệm thu bố cục mới.
6. Viết biên bản tách bạch kết quả kiểm thử số học với bằng chứng render, thiết bị và người dùng.


Một trò chơi có thể cho tăng chữ lên gấp đôi nhưng vẫn không đọc được: dấu tiếng Việt bị cắt, dòng thông báo lọt sau nút Đóng, nền ruộng sáng làm chữ trắng biến mất, hoặc màn hình chỉ còn các biểu tượng không giải thích ý nghĩa. Ngược lại, giao diện không bị tràn chưa chắc đã dễ đọc. Người chơi có thể cần chữ lớn hơn, ít cạnh tranh thị giác hơn, màu nền khác và nhiều thời gian hơn để đọc.

Bài học xây dựng một bảng thông báo cho trò chơi chăm vườn. Ta tách **kích thước ký tự**, **độ phân biệt sáng tối**, **lượng thông tin đang cạnh tranh** và **khả năng truy cập bố cục** thành bốn hợp đồng riêng. Ví dụ chạy được kiểm tra số học và chính sách bố cục; việc đọc bản dựng thật vẫn là một công việc khác.

## 1. Bốn câu hỏi cần trả lời trước khi thêm thanh trượt

| Câu hỏi | Đại lượng có thể kiểm tra | Điều đại lượng đó chưa chứng minh |
| --- | --- | --- |
| Ký tự có đủ lớn trong bối cảnh sử dụng? | Kích thước được yêu cầu, kích thước thân ký tự trong ảnh cuối, khoảng cách quan sát | Người chơi đọc nhanh hoặc thoải mái |
| Chữ có tách khỏi nền? | Tỉ số tương phản theo hợp đồng màu xác định | Dấu không bị mất, nét không quá mảnh, chữ không bị che |
| Người chơi có tìm được thông tin cần quyết định? | Ưu tiên, thứ tự, số mục cạnh tranh, tác vụ tìm thông tin | Một giới hạn số mục phù hợp mọi người |
| Nội dung và điều khiển còn truy cập được sau thay đổi? | Wrap, cuộn, focus, vị trí nút, vùng cắt và đường vào chi tiết | Một bộ máy đo giả đã render chính xác font thật |

Cần phân biệt thêm hai khía cạnh:

- **Nhận dạng ký tự:** phân biệt được chữ, dấu và số. Cặp “1/l/I”, “0/O”, dấu hỏi/ngã hoặc dấu mũ bị cắt là vấn đề ở mức này.
- **Đọc và hiểu thông điệp:** tìm đúng dòng, nối được câu, hiểu điều kiện và biết phải làm gì tiếp theo. Tăng cỡ chữ đơn độc không sửa được câu quá dài hoặc thứ tự sai.

Kiến thức đầu vào: mảng/đối tượng JavaScript, số thực, tọa độ hình chữ nhật và ý tưởng về giao diện đọc trạng thái trò chơi. Không cần có engine để chạy ví dụ. Khi tích hợp, phải có bộ đo chữ của engine hoặc trình duyệt thực sự.

## 2. Cỡ chữ không phải một con số pixel có nghĩa giống nhau ở mọi nơi

### 2.1. Những kích thước thường bị gọi chung là “font size”

- **Cỡ danh nghĩa:** giá trị đưa cho font hoặc theme, chẳng hạn 24 đơn vị giao diện.
- **Chiều cao thân ký tự hiển thị:** phần chữ có ascender/descender trong kết quả render, không đồng nhất với cỡ danh nghĩa.
- **Vùng mực:** hộp bao phần được vẽ của một glyph hoặc cả dòng; dấu ở trên, dấu dưới, viền và bóng có thể làm vùng này lớn hơn dự kiến.
- **Advance:** đoạn mà con trỏ văn bản tiến sau khi đặt chuỗi. Dùng nó để chia dòng nhưng không được giả định nó bao hết mọi phần mực nhô ra.
- **Line box:** vùng cấp cho một dòng. Dòng vừa theo advance vẫn có thể mất dấu vì line box hoặc clip của cha quá thấp.

Không dùng “số ký tự × cỡ font” để quyết định bố cục sản phẩm. Các chuỗi cùng độ dài có thể có chiều rộng khác nhau; font dự phòng, kerning, shaping, dấu kết hợp và biểu tượng phím đều có ảnh hưởng.

Ở bản dựng cuối, kiểm tra cả câu:

**Đã ghi 1 điểm — hạt giống đã được kiểm tra**

Thêm các chuỗi có chữ hoa, số, dấu dưới và dạng Unicode phân rã tương đương trong bộ thử. Một câu mẫu không đại diện toàn bộ tiếng Việt; nó là ca khói dễ tái hiện, không phải bộ bao phủ ngôn ngữ.

### 2.2. Không trộn pixel vật lý, pixel CSS và đơn vị giao diện

Ví dụ riêng của bài:

- Cỡ thân bài mặc định: 24 đơn vị logic.
- Lựa chọn người chơi: `1, 1.25, 1.5, 1.75, 2`.
- Ở mức `2`, cỡ danh nghĩa phải là 48 đơn vị logic.
- Tỉ lệ canvas, mật độ điểm ảnh hoặc cỡ cửa sổ không được âm thầm đưa nó trở về 24.

24 ở đây chỉ là tham số của bài tập. Nó không tự chứng minh đáp ứng khuyến nghị kích thước trên TV, PC hoặc điện thoại. Cần ghi rõ phép biến đổi từ đơn vị giao diện đến ảnh cuối.

[XAG 101 hiện hành](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display) đo kích thước theo chiều cao thân ký tự. Các ví dụ tối thiểu mặc định gồm console 1080p 26 px, 4K 52 px; PC 1080p 18 px, 4K 36 px. Hướng dẫn còn yêu cầu khả năng phóng chữ tới 200% mà không mất nội dung hay chức năng. Không so sánh trực tiếp số 24 của theme với chiều cao thân ký tự 26 px để tuyên bố đạt hoặc không đạt.

### 2.3. Chữ lớn và UI lớn là hai lựa chọn khác nhau

Phóng toàn giao diện giúp nhiều trường hợp nhưng cũng phóng khoảng trống, khung trang trí và các vùng cố định. Phóng riêng chữ gây áp lực khác lên bố cục. Có thể cung cấp cả hai, nhưng ghi rõ:

- Cỡ chữ thay đổi kích thước nội dung và kích thước điều khiển cần thiết.
- Tỉ lệ UI thay đổi hệ tọa độ trình bày tổng thể.
- Mật độ thay đổi khoảng cách và cách tổ chức phần bổ sung.
- Không dùng một lựa chọn để lén bù trừ lựa chọn khác.

Nếu cỡ chữ lớn làm tiêu đề không còn khác thân bài, sửa hệ phân cấp bằng trọng lượng, khoảng cách và cỡ tương đối phù hợp; không tự hạ thân bài xuống cho “đẹp”.

## 3. Thiết kế tùy chọn có thể hiểu và có thể phục hồi

### 3.1. Từ nhu cầu tới dữ liệu cấu hình

Bộ cấu hình học tập chứa:

| Trường | Miền của mô hình | Trách nhiệm |
| --- | --- | --- |
| `scale` | 1 đến 2 theo năm mức đã nêu | Cỡ danh nghĩa, không bị mật độ ghi đè |
| `density` | `comfortable` hoặc `compact` | Khoảng cách và đường vào gợi ý phụ |
| `theme` | `slate`, `highDark`, `highLight` | Cặp màu nền/chữ đục đã chọn |
| `lineFactor` | 1.25 đến 2 | Chiều cao dòng theo cỡ font |
| `letterEm` | 0 đến 0.2 | Khoảng cách chữ, quy đổi từ em |
| `wordEm` | 0 đến 0.3 | Phần khoảng cách từ cộng thêm |

Đây là miền kỹ thuật của ví dụ, không phải giới hạn nhu cầu thị giác của con người. Nếu sản phẩm hỗ trợ phạm vi rộng hơn, phải mở rộng cả phép đo, bố cục và kiểm thử tương ứng.

Không biến mọi tham số thành một bảng thiết lập rối rắm ngay khi khởi động. Một phương án là:

1. Cỡ chữ, nền và mật độ hiện ngay trong nhóm dễ tìm.
2. Tùy chỉnh khoảng cách nằm dưới mục “Khoảng cách văn bản”.
3. Có xem trước bằng câu thật và điều khiển thật.
4. Có cách khôi phục cấu hình dễ đọc mà không phải dò một nhãn đã quá nhỏ.
5. Tùy chọn đã chọn không mất khi đổi chế độ chơi hay tải lại màn.

Lưu cấu hình cần schema, phiên bản và chính sách với dữ liệu hỏng. Ví dụ chạy dưới đây chỉ xác thực đối tượng trong bộ nhớ; không hiện thực lưu đĩa. Đừng biến việc từ chối giá trị lạ thành âm thầm trở về chữ nhỏ nhất. Cho người chơi biết điều gì không áp dụng được và giữ đường phục hồi.

### 3.2. Thay đổi tùy chọn là yêu cầu đo lại

Một thay đổi cỡ chữ có chuỗi phụ thuộc:

`ý định người chơi → cấu hình hợp lệ → đo chữ → lập bố cục → áp dụng hình học và hit-test cùng phiên bản → xác nhận`.

Nếu font chưa sẵn sàng hoặc phép đo cũ về muộn:

- Không nhận số đo của font cũ cho cấu hình mới.
- Không xóa màn hình, nút đóng hay lối khôi phục.
- Không tự đánh dấu “Đã áp dụng” khi chỉ mới gửi yêu cầu.
- Có thể giữ bản trình bày cuối hợp lệ với thông báo chờ rõ ràng; nếu không hoàn thành, phải có lỗi có thể đọc và cách thử lại.
- Với trò chơi đơn cho phép tạm dừng, tránh tiếp tục tác vụ đòi đọc trong lúc giao diện thiết yếu đang không dùng được. Không giả định overlay có thể dừng mọi phiên chơi nhiều người.

Hành vi chờ/lỗi là trách nhiệm adapter tích hợp. Chương trình bên dưới chỉ tạo yêu cầu có key và bác số đo không khớp; nó chưa phải bộ điều khiển menu bất đồng bộ.

### 3.3. Sơ đồ: từ lựa chọn tới bằng chứng áp dụng

Sơ đồ mô tả trách nhiệm của cả mô hình và adapter. Nhánh kiểm tra key, glyph và vùng mực chặn việc nghiệm thu sai; nhánh giữ bản hợp lệ không được xóa lựa chọn đang chờ của người chơi. Hộp kiểm tra bản dựng là công việc chưa được chương trình Node.js thực hiện.

```mermaid
flowchart TD
  A["Người chơi đổi chữ, nền hoặc mật độ"] --> B{"Cấu hình hợp lệ?"}
  B -->|Không| C["Báo lý do và giữ đường khôi phục"]
  B -->|Có| D["Tạo request với key và revision mới"]
  D --> E["Adapter đợi font rồi shaping và đo"]
  E --> F{"Key còn hiện hành?"}
  F -->|Không| G["Bỏ metric cũ, chờ request hiện hành"]
  F -->|Có| H{"Glyph, vùng mực và màu hợp lệ?"}
  H -->|Không| I["Giữ bản hợp lệ, báo lỗi và cho thử lại"]
  H -->|Có| J["Lập bố cục, reflow và cuộn một chiều"]
  J --> K{"Đủ chỗ cho đường đọc và Đóng?"}
  K -->|Không| L["Chuyển màn đọc hoặc phục hồi đã thiết kế"]
  K -->|Có| M["Hoán đổi hình học, clip và hit-test cùng revision"]
  M --> N["Khôi phục focus và vị trí đọc bằng ID"]
  N --> O["Kiểm tra bản dựng, thiết bị và tác vụ thực"]
  O --> P["Ghi bằng chứng, giới hạn và mục chưa thử"]
  I --> D
  C --> A
  G --> E
```

Đối với lỗi màu, sửa palette hoặc đường compose theo đúng miền màu rồi đo lại; không đổi nhãn kiểm tra thành “đạt”. Đối với lỗi số đo cũ, không viết lại key trên metric để hợp thức hóa dữ liệu. Adapter chỉ báo “đã áp dụng” sau bước hoán đổi thực sự, không phải khi `request` trả về.

### 3.4. Giữ lựa chọn độc lập và quan sát được

Một thao tác chọn `compact` không được:

- Hạ `scale`.
- Tắt nhãn lỗi hoặc nút quay lại.
- Xóa thông tin điều kiện của hành động.
- Đổi thông điệp thành một biểu tượng chỉ người đã biết mới hiểu.
- Đưa focus tới ID đã không còn tồn tại.

Hiển thị giá trị bằng chữ hoặc số, không chỉ đánh dấu bằng màu. Việc đổi nền sáng/tối cũng không được làm mất trạng thái lựa chọn hoặc vị trí đang đọc.

## 4. Tương phản: đo đúng đại lượng và ghi đúng phạm vi

### 4.1. Công thức với màu sRGB đục

Với mỗi kênh sRGB `c` trong miền 0–255, chia 255 để được `s`. Tuyến tính hóa:

- Nếu `s ≤ 0.04045`: `linear = s / 12.92`.
- Ngược lại: `linear = ((s + 0.055) / 1.055)^2.4`.

Độ chói tương đối:

`L = 0.2126 × Rlinear + 0.7152 × Glinear + 0.0722 × Blinear`.

Tỉ số:

`C = (L_sáng_hơn + 0.05) / (L_tối_hơn + 0.05)`.

Đó là phép tính sRGB theo định nghĩa [relative luminance và contrast ratio của WCAG 2.2](https://www.w3.org/TR/WCAG22/#dfn-relative-luminance). Không lấy trung bình ba kênh mã hóa và không dùng khoảng cách RGB như tỉ số tương phản.

Ví dụ kiểm tra chéo:

- Đen và trắng: 21:1.
- Hai màu giống nhau: 1:1.
- `#777777` trên trắng: xấp xỉ 4.4781:1.
- `#767676` trên trắng: xấp xỉ 4.5422:1.

### 4.2. Đừng nhập nhằng các ngưỡng khác nhau

Đối với phần web được đánh giá theo [WCAG 1.4.3](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html), ngưỡng văn bản thông thường là 4.5:1, chữ lớn là 3:1 với định nghĩa chữ lớn tương ứng. Không làm tròn tỉ số lên để vượt ngưỡng; 4.499 vẫn nhỏ hơn 4.5.

WCAG là tiêu chuẩn cho nội dung web; một phép tính đạt một tiêu chí không chứng nhận cả trò chơi native. “Chữ lớn” cũng không được suy từ cùng một số pixel cho mọi nền tảng.

Trong [XAG 102 hiện hành](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-102-contrast), chế độ tương phản cao đặt mục tiêu ít nhất 7:1 cho các thành phần UI; hướng dẫn cũng yêu cầu xét phần nền cho tương phản thấp nhất nếu nền không đồng nhất. Đây không phải một nhãn có thể gắn cho toàn bộ sản phẩm chỉ vì ba màu trong theme vượt ngưỡng.

Bài chọn **chính sách riêng**: các dòng thông tin trong bảng đều được kiểm tra ít nhất 4.5:1; hai preset tương phản cao dùng 7:1. Chương trình không tự hạ ngưỡng vì `scale` lớn. Quyết định này giảm một nhánh phân loại trong ví dụ, không thay thế kiểm tra mọi thành phần thực tế.

### 4.3. Alpha phải có hợp đồng không gian màu

Giả sử chữ trắng đục và bảng đen bán trong suốt, vẽ trên cảnh. Trong mô hình của bài, phép source-over thực hiện trực tiếp trên kênh sRGB đã mã hóa:

`result = alpha × panel + (1 − alpha) × world`.

Trên nền trắng:

- Bảng đen alpha 0.4 tạo kênh 153, tương phản chữ trắng khoảng 2.849:1.
- Bảng đen alpha 0.9 tạo kênh 25.5, tương phản khoảng 17.4933:1.

Sau phép trộn mới tuyến tính hóa màu kết quả để tính độ chói. **Đây là giả định của mô hình, không phải phát biểu về mọi engine.** Nếu renderer trộn trong linear light, xử lý premultiplied alpha, tone-map HDR hoặc điều chỉnh độ phơi sáng, phải dùng đường tính tương ứng hoặc kiểm tra kết quả cuối theo quy trình phù hợp. Không cắm công thức sai miền rồi tin kết quả.

Ba nền thử đen, trắng và xanh trong chương trình là bộ dữ liệu nhỏ, không bao phủ mọi khung hình. Với cảnh tùy ý, nền đục kiểm soát được là cách đơn giản hơn để loại phụ thuộc vào cảnh. Nếu cho chọn nền bán trong suốt, cần đánh giá cả nền xấu nhất, chuyển cảnh, overlay và trạng thái blur.

### 4.4. Một số “bản sửa” không đủ

- Tăng saturation không bảo đảm tăng chênh lệch độ chói.
- Viền mảnh không cứu mọi nét và dấu, nhất là trên nền nhiều chi tiết.
- Bóng đổ nhạt không tương đương một nền đọc ổn định.
- Màu chữ đạt tỉ số nhưng bị parent opacity làm mờ vẫn có thể thất bại ở ảnh cuối.
- Chế độ trắng/đen mạnh nhất không phải sở thích của mọi người; cung cấp lựa chọn thay vì ép một kiểu.
- Nhãn “không khả dụng” vẫn cần được đọc để người chơi hiểu vì sao không bấm được. Đừng làm nó biến mất bằng opacity quá thấp chỉ vì có ngoại lệ trong một tiêu chuẩn khác.

## 5. Mật độ là tổ chức thông tin, không phải giấu chữ

### 5.1. Phân loại theo quyết định, không theo độ dài

Trong một bảng thông báo sau thao tác gieo hạt:

| Loại | Ví dụ | Có thể trì hoãn? |
| --- | --- | --- |
| Kết quả cần hiểu ngay | Đã ghi 1 điểm; hạt giống đã được kiểm tra | Không xóa chỉ để vừa màn |
| Hành động tiếp theo | Chọn luống cần tưới | Phải truy cập được trong ngữ cảnh |
| Lỗi ngăn thao tác | Không đủ nước; lượng cần và lượng hiện có | Không đưa riêng vào tooltip khó tìm |
| Lối thoát | Đóng, quay lại, hủy | Không cắt khỏi màn |
| Hướng dẫn phụ | Có thể xem lại nhật ký nhiệm vụ trong menu | Có thể chuyển sang mục Chi tiết rõ ràng |
| Lịch sử dài | Các lần gieo trước | Có thể đưa sang màn lịch sử có điều hướng |

“Ít mục hơn” chưa phải mục tiêu độc lập. Nếu xóa dữ kiện cần quyết định, giao diện có thể sạch nhưng khó dùng hơn.

### 5.2. Hai chế độ trong ví dụ

- `comfortable`: khoảng cách giữa các hàng 12 đơn vị; gợi ý phụ hiện cùng nội dung.
- `compact`: khoảng cách 8 đơn vị; gợi ý được giữ trong dữ liệu `deferred` và thay bằng đường vào “Chi tiết: 1 gợi ý”.

Hai chế độ dùng cùng cỡ font theo `scale`. Dòng kết quả và hành động tiếp theo không biến mất. `deferred` không có nghĩa “không cần hiển thị nữa”. Adapter phải dựng một điều khiển mở được phần đó, có tên dễ hiểu, focus rõ ràng, đọc được bằng phương án hỗ trợ cần thiết và đóng để trở lại vị trí hợp lý.

Mô hình chỉ trả dữ liệu `deferred`, không hiện thực cửa sổ Chi tiết. Vì vậy một test thấy `deferred.length === 1` chỉ chứng minh dữ liệu được giữ, chưa chứng minh người chơi mở được nó.

### 5.3. Giữ nhịp thông tin ổn định

Không liên tục đổi vị trí các nhãn đang đọc vì một điểm số tăng. Nhóm thông tin ổn định theo nhiệm vụ, không theo độ dài chuỗi vừa render. Khi nhiều sự kiện cùng đến, ưu tiên thông báo cần hành động, không để lịch sử điểm che lỗi thiết yếu.

Không dùng mật độ như điểm số đánh giá người chơi. Cho phép quay lại chế độ khác mà không phạt tiến trình hoặc mất lựa chọn đang làm. Các dữ kiện không xuất hiện ngay vẫn cần một dấu hiệu cho biết có thể mở xem.

## 6. Khi chữ lớn làm hết chỗ: ưu tiên reflow và đường đọc

Bốn chiến lược có tác dụng khác nhau:

1. **Mở rộng vùng chứa:** tốt nếu còn khoảng trống, nhưng không tạo ra không gian vô hạn.
2. **Chia dòng:** tăng chiều cao, cần đo lại và giữ ngắt dòng hợp ngôn ngữ.
3. **Chuyển một cột hoặc chuyển phần phụ:** thay tổ chức không làm mất ý nghĩa.
4. **Cuộn một chiều hoặc màn chi tiết:** giữ cỡ chữ và đường vào nội dung.

Không chọn “shrink to fit” làm lối thoát mặc định cho lựa chọn chữ lớn. Khi 200% chỉ có thể được giữ bằng cuộn dọc, hãy kiểm tra cuộn, focus, chỉ báo còn nội dung và nút thoát.

Với phần web, [WCAG 1.4.4](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html) xét phóng văn bản tới 200% mà không mất nội dung/chức năng, với các ngoại lệ được tiêu chí nêu. [WCAG 1.4.10](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) có phép thử reflow ở bề rộng tương đương 320 CSS px cho nội dung cuộn dọc và ngoại lệ cho phần cần bố cục hai chiều. Đừng lấy ngoại lệ của mặt sân trò chơi để bỏ luôn nhãn, menu hoặc phần văn bản có thể reflow. 320 đơn vị logic trong ví dụ chỉ là ca thử số học, không tự tương đương 320 CSS px của một trang web.

[WCAG 1.4.12](https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html) xét khả năng nội dung markup thích ứng khi người dùng đặt giãn dòng ít nhất 1.5 lần cỡ chữ, giãn sau đoạn 2 lần, khoảng chữ 0.12 em và khoảng từ 0.16 em. Những số đó không phải bộ giá trị mặc định bắt buộc cho mọi trò chơi. Ví dụ chạy kiểm tra một phần tham số khoảng cách, không hiện thực toàn bộ tiêu chí giãn đoạn hay kiểm định WCAG.

### 6.1. Vùng cuộn và footer tách nhau

Bài dùng ba vùng theo chiều dọc:

- Nội dung có thể cao hơn vùng nhìn.
- Khoảng cách phân cách.
- Footer Đóng luôn nằm trong vùng an toàn của ca thử được hỗ trợ.

Mọi hàng được giữ trong kế hoạch; hàng nằm ngoài viewport không bị xóa khỏi dữ liệu. Cuộn giới hạn từ 0 tới `contentH − bodyH`, nếu hiệu này dương.

Nếu một hàng cao hơn toàn vùng cuộn, không thể làm nó cùng lúc hiện trọn. Đưa đầu hàng vào vùng nhìn, cho phép đọc tiếp bằng cuộn, tránh thông báo sai “đã thấy hết”. Hàm `reveal` trả cờ `oversized` để adapter biết trường hợp này.

### 6.2. Vùng quá nhỏ là một lỗi có thật

Không có thuật toán nào bảo đảm một nhãn dài, một nút lớn và nội dung đầy đủ vừa đồng thời trong mọi cửa sổ, kể cả cao 1 pixel. Mô hình từ chối hình học không đủ chỗ, thay vì sinh kích thước âm hoặc thu chữ.

Sản phẩm phải có hành vi cấp cao: kích thước cửa sổ tối thiểu phù hợp, màn đọc toàn phần, đường khôi phục thông qua nền tảng hoặc chế độ khác đã thiết kế. Không biến lỗi planner thành màn trắng. Giới hạn này phải hiện rõ trong đặc tả và ma trận thiết bị.

## 7. Ví dụ hoàn chỉnh: bảng kết quả “Vườn Nhỏ”

### 7.1. Dữ kiện độc lập

- Màn hình logic: 320 × 360.
- Insets: bốn phía bằng 0.
- Lề ngoài: 12 mỗi phía.
- Padding dọc của mỗi hàng: 12 phía trên, 12 phía dưới.
- Font danh nghĩa gốc 24, `scale = 2` nên font 48.
- `lineFactor = 1.5` nên mỗi line box cao 72.
- `density = compact` nên khoảng cách giữa hàng bằng 8.
- Câu thông báo là “Đã ghi 1 điểm — hạt giống đã được kiểm tra”.
- Hành động tiếp theo: “Tiếp theo: chọn luống cần tưới.”
- Hàng phụ: “Chi tiết: 1 gợi ý”.
- Footer: “Đóng”.
- Bộ đo giả chia ba hàng thân thành 4, 3 và 2 dòng; footer 1 dòng.

**Đầu ra mong đợi trong mô hình:**

| Đại lượng | Giá trị |
| --- | --- |
| Cỡ font giữ nguyên | 48 |
| Chiều cao ba hàng | 312; 240; 168 |
| Footer | 96 |
| Vùng thân nhìn thấy | 232 |
| Tổng nội dung thân | 736 |
| Cuộn tối đa | 504 |
| Gợi ý được giữ ở Chi tiết | 1 |
| Khi đưa hàng Chi tiết vào vùng nhìn | Offset 504; hàng không oversized |

Đây là đầu ra của bộ đo giả. Không tuyên bố font thật sẽ có đúng 4 dòng cho câu tiếng Việt ở trên.

### 7.2. Vì sao chọn cách này?

1. **Không giảm font để vừa bảng:** giữ ý định cỡ chữ của người chơi, chấp nhận thêm cuộn.
2. **Footer tách vùng cuộn:** người chơi không phải cuộn hết lời giải thích mới tìm được lối thoát. Điều này vẫn cần kiểm tra thực tế với focus và thiết bị.
3. **Nền đục ở preset:** loại phụ thuộc của tương phản vào cây, đất và mây phía sau; bộ tùy chọn bán trong suốt nếu có cần kiểm tra riêng.
4. **Gợi ý phụ có đường vào:** giảm cạnh tranh trong bảng chính mà không xóa tài liệu.
5. **Key đo có revision, nguồn văn bản và cấu hình:** font/cỡ chữ/viewport khác không được dùng chung số đo cũ chỉ vì cùng ID hàng.
6. **Vùng mực được xét riêng:** chiều rộng vừa không đủ để bảo đảm dấu tiếng Việt không bị cắt.

### 7.3. Những nhánh không được giả làm thành công

- Thiếu glyph cho “ể”: báo cần font/fallback phù hợp, không nghiệm thu chỉ vì có hình ô vuông.
- Số đo cho viewport 320 đến sau khi đã đổi sang 321: từ chối, yêu cầu đo lại.
- Nút Đóng tràn chiều rộng: không áp dụng một hitbox khác với chữ hiển thị.
- Dấu nhô ngoài line box: sửa baseline, ascent/descent hoặc vùng cắt, không tự cắt dấu.
- Cửa sổ quá thấp: chuyển đường phục hồi; không âm thầm về chữ nhỏ.
- Hàng cao hơn viewport: cho đọc từng phần, không xóa đuôi hoặc tự hết hạn trước khi có thể đọc.
- Ngưỡng tương phản chưa đạt: không làm tròn tỉ số thành đạt; sửa palette/nền hoặc hiển thị lý do tùy chỉnh chưa dùng được.

## 8. Chương trình tự chứa: kiểm tra màu, lựa chọn và kế hoạch bố cục

Dùng Node.js có `Intl.Segmenter` và `structuredClone`. Chép toàn bộ khối vào một tệp JavaScript rồi chạy bằng `node`. Chương trình không mở cửa sổ, không dùng font thật, không vẽ chữ và không chứng nhận khả năng tiếp cận.

Hàm `mockShape` cố ý dùng chiều rộng nửa cỡ font cho mỗi grapheme. Nó là **test double** để kiểm tra chính sách, không phải thuật toán đo font hoặc chia dòng sản phẩm. Trong engine, thay bằng kết quả shaping/đo chữ thật và chính sách ngắt dòng đúng ngôn ngữ. Vẫn cần kiểm tra glyph, vùng mực và render sau khi thay.

```javascript
// Node.js: mô hình số học, KHÔNG phải renderer hay kiểm định khả năng tiếp cận.
"use strict";
let checks = 0;
function ok(condition, label) {
  checks++;
  if (!condition) throw new Error("FAIL: " + label);
}
function equal(a, b, label) { ok(JSON.stringify(a) === JSON.stringify(b), label); }
function near(a, b, e, label) { ok(Math.abs(a - b) <= e, label); }
function rejects(fn, label) {
  let caught = false;
  try { fn(); } catch { caught = true; }
  ok(caught, label);
}
function finite(x, label) {
  if (typeof x !== "number" || !Number.isFinite(x)) throw Error(label);
  return x;
}
function range(x, lo, hi, label) {
  finite(x, label);
  if (x < lo || x > hi) throw Error(label);
  return x;
}
function rgb(value) {
  if (!Array.isArray(value) || value.length !== 3) throw Error("RGB");
  return value.map(x => range(x, 0, 255, "RGB channel"));
}
function linear(channel) {
  const s = range(channel, 0, 255, "sRGB") / 255;
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}
function luminance(color) {
  const [r, g, b] = rgb(color).map(linear);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
function ratio(a, b) {
  const x = luminance(a), y = luminance(b);
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
}
// Hợp đồng mô phỏng: source-over trực tiếp trong miền sRGB đã mã hóa;
// chữ hoàn toàn đục, không HDR/tone-map; không làm tròn kênh trung gian.
function overEncoded(panel, alpha, background) {
  const p = rgb(panel), b = rgb(background);
  range(alpha, 0, 1, "alpha");
  return p.map((c, i) => alpha * c + (1 - alpha) * b[i]);
}
function contrastAudit({text, panel, alpha, backgrounds, threshold}) {
  rgb(text); rgb(panel); range(alpha, 0, 1, "alpha");
  range(threshold, 1, 21, "threshold");
  if (!Array.isArray(backgrounds) || backgrounds.length === 0) throw Error("samples");
  const ratios = backgrounds.map(bg => ratio(text, overEncoded(panel, alpha, bg)));
  const worst = Math.min(...ratios);
  return {worst, pass: worst >= threshold, ratios};
}
const SCALES = [1, 1.25, 1.5, 1.75, 2];
function preferences(raw) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) throw Error("preferences");
  const keys = ["scale", "density", "theme", "lineFactor", "letterEm", "wordEm"];
  const got = Object.keys(raw);
  if (got.length !== keys.length || got.some(k => !keys.includes(k))) throw Error("keys");
  if (!SCALES.includes(raw.scale)) throw Error("scale");
  if (!["comfortable", "compact"].includes(raw.density)) throw Error("density");
  if (!["slate", "highDark", "highLight"].includes(raw.theme)) throw Error("theme");
  range(raw.lineFactor, 1.25, 2, "lineFactor");
  range(raw.letterEm, 0, 0.2, "letterEm");
  range(raw.wordEm, 0, 0.3, "wordEm");
  return Object.freeze({...raw});
}
const BASE = {scale: 1, density: "comfortable", theme: "slate",
  lineFactor: 1.5, letterEm: 0, wordEm: 0};
function palette(name) {
  const themes = {
    slate: {text: [245,245,245], panel: [24,24,24], alpha: 1, threshold: 4.5},
    highDark: {text: [255,255,255], panel: [0,0,0], alpha: 1, threshold: 7},
    highLight: {text: [0,0,0], panel: [255,255,255], alpha: 1, threshold: 7}
  };
  if (!Object.hasOwn(themes, name)) throw Error("theme");
  return structuredClone(themes[name]);
}
const MESSAGE = "Đã ghi 1 điểm — hạt giống đã được kiểm tra";
const HINT = "Có thể xem lại nhật ký nhiệm vụ trong menu.";
function recordsFor(p) {
  const body = [
    {id: "result", text: MESSAGE, essential: true},
    {id: "next", text: "Tiếp theo: chọn luống cần tưới.", essential: true}
  ];
  const deferred = [];
  if (p.density === "comfortable")
    body.push({id: "hint", text: HINT, essential: false});
  else {
    body.push({id: "details", text: "Chi tiết: 1 gợi ý", essential: false});
    deferred.push({id: "hint", text: HINT});
  }
  return {body, footer: {id: "close", text: "Đóng"}, deferred};
}
function request(view, raw, revision) {
  const p = preferences(raw);
  if (!Number.isSafeInteger(revision) || revision < 0) throw Error("revision");
  if (!view || typeof view !== "object") throw Error("view");
  const w = range(view.w, 1, 10000, "width"), h = range(view.h, 1, 10000, "height");
  const inset = view.inset;
  if (!inset || typeof inset !== "object") throw Error("inset");
  const [l,t,r,b] = ["l","t","r","b"].map(k => range(inset[k], 0, 10000, "inset"));
  const margin = 12, pad = 12, font = 24 * p.scale, line = font * p.lineFactor;
  const box = {x:l+margin, y:t+margin, w:w-l-r-2*margin, h:h-t-b-2*margin};
  if (box.w <= 2*pad || box.h <= 0) throw Error("INSUFFICIENT_SPACE");
  const gap = p.density === "comfortable" ? 12 : 8;
  const rec = recordsFor(p);
  const spec = {font, line, width:box.w-2*pad, letter:font*p.letterEm,
    word:font*p.wordEm, fontKey:"garden-vi-regular-v1", locale:"vi"};
  // Mọi thay đổi ảnh hưởng phép đo đều đi vào key; revision chống kết quả cũ.
  const key = JSON.stringify({revision, view, p, spec, rec});
  return {p, box, pad, gap, spec, key, rec, revision};
}
function checkedMetric(q, record, m) {
  if (!m || m.key !== q.key || m.source !== record.text) throw Error("STALE_MEASUREMENT");
  if (!Array.isArray(m.missing) || m.missing.length) throw Error("MISSING_GLYPH");
  if (!Array.isArray(m.lines) || m.lines.length === 0) throw Error("NO_LINES");
  for (const l of m.lines) {
    range(l.advance, 0, q.spec.width, "HORIZONTAL_OVERFLOW");
    finite(l.inkTop, "inkTop"); finite(l.inkBottom, "inkBottom");
    if (l.inkTop < 0 || l.inkBottom < l.inkTop || l.inkBottom > q.spec.line)
      throw Error("INK_CLIPPED");
  }
  return m.lines.length * q.spec.line + 2 * q.pad;
}
function layout(q, metrics, scroll = 0) {
  if (!metrics || typeof metrics !== "object") throw Error("metrics");
  finite(scroll, "scroll");
  const footerH = Math.max(44, checkedMetric(q, q.rec.footer, metrics.close));
  const bodyH = q.box.h - footerH - q.gap;
  if (bodyH < q.spec.line + 2*q.pad) throw Error("INSUFFICIENT_SPACE");
  let y = 0;
  const rows = q.rec.body.map((record, index) => {
    if (index) y += q.gap;
    const height = checkedMetric(q, record, metrics[record.id]);
    const row = {...record, y, height};
    y += height;
    return row;
  });
  const maxScroll = Math.max(0, y - bodyH);
  return {font:q.spec.font, rows, contentH:y, maxScroll,
    scroll:Math.max(0, Math.min(scroll, maxScroll)),
    body:{x:q.box.x,y:q.box.y,w:q.box.w,h:bodyH},
    footer:{id:"close",x:q.box.x,y:q.box.y+bodyH+q.gap,w:q.box.w,h:footerH},
    deferred:structuredClone(q.rec.deferred), key:q.key};
}
function reveal(plan, id) {
  if (id === "close") return {scroll:plan.scroll, oversized:false};
  const row = plan.rows.find(r => r.id === id);
  if (!row) throw Error("UNKNOWN_FOCUS");
  let s = plan.scroll;
  if (row.height > plan.body.h || row.y < s) s = row.y;
  else if (row.y + row.height > s + plan.body.h) s = row.y + row.height - plan.body.h;
  return {scroll:Math.max(0, Math.min(s,plan.maxScroll)),
    oversized:row.height > plan.body.h};
}
// Test double cố ý đơn giản: không đo font, kerning, shaping hay glyph thật.
// Một grapheme có advance bằng nửa cỡ font; khoảng cách dùng tham số của spec.
// Nó chỉ tạo số đo để kiểm thử policy; tuyệt đối không dùng làm renderer sản phẩm.
const segmenter = new Intl.Segmenter("vi", {granularity:"grapheme"});
function mockShape(q, record) {
  const graphemes = Array.from(segmenter.segment(record.text), x=>x.segment);
  let width = 0;
  const lines = [];
  function push() {
    lines.push({advance:width,inkTop:0.05*q.spec.font,inkBottom:1.1*q.spec.font});
    width = 0;
  }
  for (const g of graphemes) {
    const base = q.spec.font*0.5 + (g === " " ? q.spec.word : 0);
    const add = base + (width === 0 ? 0 : q.spec.letter);
    if (width > 0 && width + add > q.spec.width) push();
    const actual = base + (width === 0 ? 0 : q.spec.letter);
    if (actual > q.spec.width) throw Error("MOCK_TOKEN_TOO_WIDE");
    width += actual;
  }
  if (width > 0) push();
  return {key:q.key,source:record.text,missing:[],lines};
}
function mockMeasurements(q) {
  return Object.fromEntries([...q.rec.body,q.rec.footer].map(r=>[r.id,mockShape(q,r)]));
}
function view(w,h) { return {w,h,inset:{l:0,t:0,r:0,b:0}}; }
function makePlan(v,p,revision=1) {
  const q=request(v,p,revision);
  return {q,metrics:mockMeasurements(q),plan:layout(q,mockMeasurements(q))};
}
near(ratio([0,0,0],[255,255,255]),21,1e-12,"black/white");
near(ratio([0,0,0],[0,0,0]),1,1e-12,"same color");
ok(ratio([119,119,119],[255,255,255])<4.5,"777 fails");
ok(ratio([118,118,118],[255,255,255])>=4.5,"767 passes");
near(luminance([255,0,0]),0.2126,1e-12,"linear red");
ok(4.499 < 4.5,"never round pass threshold");
for (let g=0; g<=255; g++) {
  const bg=[g,g,g];
  near(ratio(bg,[20,30,40]),ratio([20,30,40],bg),1e-12,"symmetry");
  for (const name of ["slate","highDark","highLight"]) {
    const a=contrastAudit({...palette(name),backgrounds:[bg]});
    ok(a.pass,"opaque preset independent of world");
  }
}
const movingBackgrounds=[[0,0,0],[255,255,255],[160,210,130]];
const weak=contrastAudit({text:[255,255,255],panel:[0,0,0],alpha:0.4,
  backgrounds:movingBackgrounds,threshold:4.5});
const strong=contrastAudit({text:[255,255,255],panel:[0,0,0],alpha:0.9,
  backgrounds:movingBackgrounds,threshold:4.5});
ok(!weak.pass && strong.pass,"panel opacity in encoded-sRGB contract");
near(weak.worst,ratio([255,255,255],[153,153,153]),1e-12,"weak worst");
rejects(()=>contrastAudit({...palette("slate"),backgrounds:[]}),"no evidence");
rejects(()=>rgb([256,0,0]),"bad channel");
rejects(()=>overEncoded([0,0,0],NaN,[255,255,255]),"NaN alpha");
rejects(()=>preferences({...BASE,scale:0.5}),"no silent shrink");
rejects(()=>preferences({...BASE,density:"hideEverything"}),"unknown density");
rejects(()=>preferences({...BASE,extra:true}),"unknown settings");
const original=JSON.stringify(BASE);
let cases=0;
for (const scale of SCALES)
for (const density of ["comfortable","compact"])
for (const w of [240,320,640,960])
for (const h of [360,540,720])
for (const spacing of [{lineFactor:1.5,letterEm:0,wordEm:0},
  {lineFactor:1.5,letterEm:0.12,wordEm:0.16}]) {
  const p={...BASE,...spacing,scale,density};
  const {q,plan}=makePlan(view(w,h),p);
  cases++;
  equal(plan.font,24*scale,"font respects preference");
  equal(plan.rows.filter(r=>r.essential).map(r=>r.id),["result","next"],"essential retained");
  ok(plan.footer.y>=plan.body.y+plan.body.h,"footer separated");
  ok(plan.footer.y+plan.footer.h<=h-12+1e-9,"footer in bounds");
  ok(plan.maxScroll>=0,"bounded scrolling");
  equal(plan.rows.map(r=>r.text).includes(MESSAGE),true,"Vietnamese source retained");
  const last=plan.rows[plan.rows.length-1];
  const shown=reveal(plan,last.id);
  ok(shown.scroll>=0 && shown.scroll<=plan.maxScroll,"focus scroll bounded");
  if (!shown.oversized)
    ok(last.y>=shown.scroll-1e-9 && last.y+last.height<=shown.scroll+plan.body.h+1e-9,
      "last focus entirely reachable");
  equal(plan.deferred.length,density==="compact"?1:0,"optional details explicitly retained");
  equal(q.p.scale,p.scale,"no preference mutation");
  for (let i=1;i<plan.rows.length;i++)
    ok(plan.rows[i].y>=plan.rows[i-1].y+plan.rows[i-1].height,"no row overlap");
}
equal(JSON.stringify(BASE),original,"base not mutated");
const sample=makePlan(view(320,360),{...BASE,scale:2,density:"compact"});
ok(sample.plan.maxScroll>0,"large/narrow scrolls instead of shrinks");
const scaled=makePlan(view(640,720),{...BASE,scale:2});
const small=makePlan(view(640,720),BASE);
ok(scaled.plan.contentH>=small.plan.contentH,"same width larger text not shorter here");
const newer=request(view(321,360),{...BASE,scale:2,density:"compact"},2);
rejects(()=>layout(newer,sample.metrics),"resize invalidates measurements");
const m1=structuredClone(sample.metrics);
m1.result.missing=["ể"];
rejects(()=>layout(sample.q,m1),"missing Vietnamese glyph blocks acceptance");
const m2=structuredClone(sample.metrics);
m2.result.lines[0].inkTop=-1;
rejects(()=>layout(sample.q,m2),"accent above line clipped");
const m3=structuredClone(sample.metrics);
m3.close.lines[0].advance=sample.q.spec.width+1;
rejects(()=>layout(sample.q,m3),"close label overflow");
rejects(()=>makePlan(view(320,80),BASE),
  "impossible height not hidden");
rejects(()=>layout(sample.q,sample.metrics,Infinity),"bad scroll");
rejects(()=>reveal(sample.plan,"deleted"),"missing focus identity");
const insetView={w:360,h:400,inset:{l:20,t:10,r:20,b:30}};
const insets=makePlan(insetView,BASE).plan;
equal(insets.body.x,32,"safe left");
ok(insets.footer.y+insets.footer.h<=358+1e-9,"safe bottom");
console.log(JSON.stringify({
  checks,cases,
  weakWorst:Number(weak.worst.toFixed(4)),
  strongWorst:Number(strong.worst.toFixed(4)),
  sample:{font:sample.plan.font,
    rows:sample.plan.rows.map(r=>({id:r.id,height:r.height})),
    bodyH:sample.plan.body.h,footerH:sample.plan.footer.h,
    contentH:sample.plan.contentH,maxScroll:sample.plan.maxScroll,
    deferred:sample.plan.deferred.map(r=>r.id),
    lastFocus:reveal(sample.plan,"details")}
},null,2));

```

Kết quả mẫu:

```json
{
  "checks": 3912,
  "cases": 240,
  "weakWorst": 2.849,
  "strongWorst": 17.4933,
  "sample": {
    "font": 48,
    "rows": [
      {
        "id": "result",
        "height": 312
      },
      {
        "id": "next",
        "height": 240
      },
      {
        "id": "details",
        "height": 168
      }
    ],
    "bodyH": 232,
    "footerH": 96,
    "contentH": 736,
    "maxScroll": 504,
    "deferred": [
      "hint"
    ],
    "lastFocus": {
      "scroll": 504,
      "oversized": false
    }
  }
}
```

### 8.1. Đọc đúng những gì chương trình chứng minh

- `3912` là số lời gọi kiểm tra thành công của bản chương trình in trên, không phải 3912 người thử.
- `240` ca là tổ hợp cỡ chữ, mật độ, viewport và khoảng cách trong miền thử, không phải mọi thiết bị.
- `weakWorst` và `strongWorst` chỉ thuộc mô hình màu sRGB mã hóa và tập nền đã cho.
- Kiểm tra giữ lại hai hàng `essential` chứng minh chính sách dữ liệu không bỏ chúng; chưa chứng minh screen reader hay engine đọc được.
- Key không khớp bị từ chối, nhưng chương trình không tự gửi yêu cầu đo mới.
- Test `missing` chỉ kiểm tra phản ứng khi adapter báo thiếu glyph. Bộ đo giả không phát hiện font thật thiếu glyph.
- Vùng mực giả nằm trong dòng theo dữ kiện thử. Nó không đo dấu “ể”, “ự” hoặc shadow thật.
- Bộ sinh số đo giả bẻ dòng theo grapheme, không có word wrapping ngôn ngữ sản phẩm.

### 8.2. Một bất biến đáng giữ khi chuyển sang engine

Khi viewport hoặc tùy chọn thay đổi, toàn bộ hình học, clip và hit-test phải tham chiếu cùng phiên bản bố cục. Nếu chữ chuyển sang vị trí mới mà vùng bấm còn ở vị trí cũ, kiểm tra số học các hàng không chồng lấp vẫn chưa đủ.

Không giữ một kết quả “đạt” trong cache mà bỏ key. Cache phải phụ thuộc ít nhất font/biến thể, locale, nguồn chuỗi, cỡ chữ, khoảng cách, bề rộng, trạng thái shaping liên quan và phiên bản tài nguyên. Một ID như `result` tự nó không chứa các phụ thuộc đó.

## 9. Nối mô hình với engine mà không đánh tráo phép đo

### 9.1. Đường đi của văn bản

Một adapter đầy đủ cần làm rõ:

1. Lấy chuỗi đã bản địa hóa và tham số định dạng, không ráp câu bằng cách nối nhãn tùy tiện.
2. Đợi font và fallback cần dùng sẵn sàng; xác định style thực sự.
3. Shaping với locale, hướng viết và khoảng cách.
4. Chia dòng trong chiều rộng đã tính.
5. Trả số đo có key; kiểm tra tràn, thiếu glyph và vùng mực.
6. Lập kế hoạch, dựng vùng cắt/cuộn và điều khiển cùng revision.
7. Chụp/kiểm tra trên bản xuất thực tế, không chỉ preview trong editor.

Trong [Godot 4.5, Using Fonts](https://docs.godotengine.org/en/4.5/tutorials/ui/gui_using_fonts.html), cỡ font được đặt ở node dùng font/theme override; tài nguyên font động có thể dùng lại ở nhiều cỡ. Tài liệu cũng lưu ý glyph, fallback và cấu hình font. Đây là một điểm tích hợp để đối chiếu theo phiên bản, không có nghĩa đoạn JavaScript sẽ tương ứng một-một với hệ theme Godot.

### 9.2. Không “hợp thức hóa” số đo thiếu

Nếu callback trả thông tin kiểu “dài 40 ký tự” thay vì số đo shaping, không biến nó thành độ rộng bằng phép nhân rồi coi là đã xử lý font. Cần sửa giao diện adapter để có bằng chứng đúng.

Nếu fallback đổi font trong quá trình load, đánh dấu lại layout. Nếu renderer scale sau khi rasterize, kiểm tra cả độ nét. Khi bật outline, font weight hoặc khoảng cách, đo và kiểm tra lại; không giả định những thay đổi này chỉ có tác dụng trang trí.

### 9.3. Khôi phục vị trí đọc và focus

Trước khi tái bố cục, lưu **ID nội dung/điều khiển** đang được quan tâm, không chỉ offset pixel cũ:

- ID còn tồn tại: đưa nó vào vùng nhìn phù hợp.
- Hàng dài hơn vùng nhìn: đưa đầu nội dung và cho cuộn tiếp.
- Điều khiển bị thay bởi mục Chi tiết: chọn đường vào có nghĩa tương đương hoặc vị trí lân cận được quy định.
- Khi đóng Chi tiết: trả lại focus về điều khiển mở nó nếu còn hợp lệ.
- Không vừa áp dụng cỡ chữ vừa tự kích hoạt nút đang giữ từ màn trước.

Nội dung dài vẫn cần thứ tự đọc hợp lý; không rải từng từ thành các label độc lập để né chuyện wrap. Việc thông báo thay đổi cho công cụ hỗ trợ phải theo adapter/nền tảng thực tế; chương trình không phát âm hay điều khiển accessibility tree.

## 10. Quy trình kiểm tra bản dựng thật

### 10.1. Cố định dữ kiện để tái hiện

Với mỗi ca, ghi:

- Phiên bản bản dựng, engine, nền tảng và font/tài nguyên.
- Kích thước vùng giao diện, mật độ/scale hệ thống và thiết bị hiển thị.
- Cỡ chữ, mật độ, theme và các tùy chọn khoảng cách.
- Locale, chuỗi/ID và thông số định dạng.
- Cảnh/nền, vị trí camera và trạng thái UI.
- Điều khiển đang focus, offset cuộn và đường thao tác.
- Điều đã quan sát: tràn, mất dấu, khó tìm nút, tương phản thay đổi hay điều khác.

Không ghi bệnh sử hoặc thông tin sức khỏe để giải thích một lỗi bố cục. Nếu có người tham gia, dùng thỏa thuận, quyền dừng và lượng dữ liệu cần thiết; một phiên thử tự nguyện không phải chẩn đoán.

### 10.2. Ma trận ca khói có ích

| Ca | Thao tác | Bằng chứng cần tìm |
| --- | --- | --- |
| Mặc định | Mở bảng có câu tiếng Việt | Đủ dấu, đúng kết quả, Đóng đọc được |
| Cỡ lớn/narrow | Chọn 200%, thu vùng hỗ trợ hẹp nhất | Không thu chữ ngược lại; cuộn tới cuối; đường thoát còn dùng |
| Mỗi mức giữa | Đi 100 → 125 → 150 → 175 → 200% | Không có một mức giữa bị overlap dù hai đầu đúng |
| Mật độ | Đổi qua lại với cùng cỡ chữ | Thông tin thiết yếu còn, Chi tiết mở/đóng được |
| Khoảng cách | Thử các khoảng cách được hỗ trợ | Dấu và dòng không cắt, vùng chứa tăng đúng |
| Nền biến đổi | Cảnh đất tối, mây sáng, chuyển cảnh | Nền bảng/chữ còn phân biệt ở khung xấu |
| Focus | Chỉ bàn phím hoặc tay cầm | Tới Chi tiết/Đóng, thấy focus và phục hồi sau đóng |
| Âm thanh tắt | Đọc kết quả không nghe cue | Vẫn hiểu điều đã xảy ra |
| Thang xám | Kiểm tra trạng thái lựa chọn | Không phụ thuộc màu đơn độc |
| Font lỗi/chậm | Giả lập font chưa có hoặc thiếu glyph | Không nghiệm thu sai; có đường phục hồi |

Chụp ảnh không thay được kiểm tra toàn đường thao tác. Một ảnh cho thấy nút Đóng có mặt nhưng không cho biết nút có thể focus hoặc bấm bằng thiết bị cần hỗ trợ.

### 10.3. Thử tác vụ, không chỉ hỏi “có rõ không?”

Ví dụ tác vụ:

- “Đọc kết quả và cho biết bạn được bao nhiêu điểm.”
- “Chọn chữ lớn hơn rồi tìm cách đóng bảng.”
- “Mở phần gợi ý phụ và trở lại đúng chỗ.”
- “Xác định điều cần làm tiếp theo khi tắt âm thanh.”

Ghi thành công, bước nhầm, thời gian và lời giải thích của người tham gia trong phạm vi đã đồng ý. Đừng suy rằng người không hoàn thành chỉ “chưa quen”. Cũng đừng biến một vài người đọc được thành bằng chứng đáp ứng mọi nhu cầu.

Không yêu cầu người tham gia cố chịu khó chịu để hoàn tất ma trận. Cho dừng, đổi cấu hình hoặc bỏ ca; lưu “không có bằng chứng cho ca này” thay vì gán đạt hoặc gán thời gian bằng 0.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và sửa có mục tiêu |
| --- | --- | --- |
| Chọn 200% nhưng chữ gần như cũ | Auto-fit hoặc scale canvas bù ngược | Ghi cỡ yêu cầu, cỡ node và kích thước cuối; bỏ nhánh ép thu |
| Dấu trên chữ bị mất | Line box, baseline hoặc clip không chứa vùng mực | Dùng chuỗi tiếng Việt thật; sửa số đo ascent/descent/vùng cắt |
| Bảng đẹp ở editor, chữ vuông khi xuất | Thiếu glyph/tài nguyên font/fallback | Kiểm tra font được đóng gói và chuỗi thực trên target |
| Mọi phép toán màu đạt nhưng chữ nhạt | Parent alpha, blend, hậu kỳ hoặc miền màu khác | Truy đường compose đến ảnh cuối; không dùng màu theme đầu vào thay bằng chứng cuối |
| Chữ trắng mất trên mây | Bảng bán trong suốt chưa xét nền xấu | Nền đục hoặc tính/kiểm tra opacity theo đúng pipeline |
| Hiển thị 4.5 nên tưởng đạt | Tỉ số đã bị làm tròn trước khi so ngưỡng | So số đầy đủ; chỉ làm tròn khi báo cáo |
| Nút Đóng ngoài màn | Footer chung chiều cao nội dung cuộn không giới hạn | Tách vùng, đo nút và kiểm tra minimum viewport |
| Compact xóa cả lỗi chặn thao tác | Phân loại theo độ dài thay vì quyết định | Gắn mức thiết yếu theo ngữ cảnh; chuyển phần phụ có đường mở |
| Focus nhảy sau resize | Lưu tọa độ cũ hoặc áp dụng metric cũ | Dùng ID + layout revision; reveal sau khi nhận số đo mới |
| Nhấp vào chỗ cũ kích hoạt | Hitbox và chữ không cùng revision | Hoán đổi hình học/hit-test nguyên khối; không để hai phiên bản song song |
| Cuộn đến cuối vẫn thiếu chữ | Nội dung bị truncate trước khi tính contentH | Giữ chuỗi gốc và toàn số dòng; đánh giá ellipsis có đường đọc đầy đủ |
| Hai chiều cuộn làm lạc dòng | Giữ chiều rộng cũ ở vùng narrow | Reflow một cột/vùng đọc; không phóng một canvas cố định rồi để người dùng dò |
| Kiểm tra tự động xanh nhưng không đọc được | Test double không có font hay người | Chạy bản dựng thật, phép đo và tác vụ độc lập; ghi giới hạn |
| Nền tương phản cao gây khó chịu cho một người | Đồng nhất “càng mạnh càng tốt” cho mọi người | Cho chọn nền/scheme khác, kiểm tra riêng từng lựa chọn |
| Đổi theme làm mất nội dung đang đọc | Màu và state UI bị gộp chung quá mức | Giữ dữ liệu/focus, chỉ tái áp dụng style và phụ thuộc đo cần thiết |

Không dùng bảng như danh sách nguyên nhân duy nhất. Chọn ca tái hiện nhỏ, thay một yếu tố và giữ bằng chứng trước/sau để biết bản sửa có giải quyết đúng vấn đề hay chỉ làm nó khó quan sát hơn.

## 12. Bài thực hành

Các bài sau dùng dữ kiện riêng; không cộng dồn thay đổi giữa các bài. Phần tự đối chiếu ở cuối mục. Chưa cần chạy engine để giải phần số học, nhưng phải nêu rõ điều gì chưa được chứng minh.

### Bài 1 — Hai màu gần ngưỡng và một bảng bán trong suốt

Dữ kiện:

- Chữ đục, sRGB 0–255.
- Ngưỡng chính sách của dự án là 4.5:1 cho dòng đang xét.
- Ca A: `#777777` trên trắng.
- Ca B: `#767676` trên trắng.
- Ca C/D: chữ trắng trên bảng đen alpha 0.4/0.9, nền thế giới trắng.
- Phép blend giống `overEncoded`; không HDR, không parent opacity.

Yêu cầu: tính tỉ số đủ chính xác để quyết định; ghi đạt/không đạt; giải thích vì sao hiển thị kết quả một chữ số thập phân có thể gây nhầm. Sau đó nêu một thay đổi renderer khiến phép blend của bài không còn đúng.

### Bài 2 — Giữ cỡ chữ thay vì ép bảng vừa màn

Dữ kiện:

- Viewport 320 × 360, inset 0, lề ngoài 12.
- Font 48, line box 72, padding mỗi hàng 12 trên + 12 dưới.
- Ba hàng thân có 4/3/2 dòng.
- Footer 1 dòng; gap 8.
- Focus vào hàng thứ ba từ đầu màn.

Tính chiều cao từng hàng, footer, vùng thân, tổng nội dung, maxScroll và offset để hiện trọn hàng thứ ba. Hàng thứ nhất có thể hiện toàn bộ cùng lúc trong vùng thân không? Không dùng số dòng của font thật thay cho dữ kiện này.

### Bài 3 — Phân biệt cấu hình sai với bố cục chưa đủ bằng chứng

Mỗi ca độc lập bắt đầu từ `{...BASE, scale: 2}`, viewport 320 × 360; chỉ thay đổi trường được nêu trong ca đó:

1. `scale = 0.5`.
2. `density = compact`, scale giữ 2.
3. Số đo cùng key nhưng `missing = ["ể"]`.
4. `inkTop = −1` ở một dòng.
5. Dòng Đóng có advance bằng `spec.width + 1`.
6. Metric thiếu key.

Với mỗi ca, chỉ ra chỗ từ chối hoặc giá trị phải giữ. Thiết kế một thông báo lỗi/chờ có đường phục hồi, không yêu cầu người chơi đọc chính dòng lỗi đang bị font thiếu.

### Bài 4 — Số đo đến muộn

Tạo request R1 với viewport 320 × 360, scale 2, compact, revision 7. Trước khi metric về, viewport đổi thành 321 × 360 và request R2 có revision 8.

Yêu cầu:

- Viết thứ tự xử lý metric R1, R2 theo hai thứ tự đến khác nhau.
- Chứng minh không có lúc R1 được nghiệm thu như kết quả của R2.
- Nêu dữ kiện còn thiếu để tuyên bố UI thật đã áp dụng thành công.
- Không giải bằng cách ghi đè key cũ thành key mới.

### Bài 5 — Giảm mật độ mà không giấu điều kiện

Bảng hiện có các mục:

- Kết quả “Đã ghi 1 điểm”.
- Điều kiện chặn “Cần 2 đơn vị nước; hiện có 1”.
- Nút “Đóng”.
- Hành động tiếp theo “Tới bể nước”.
- Gợi ý “Có thể xem bản đồ”.
- Lịch sử 20 thao tác cũ.

Cần thêm chế độ compact. Hãy thiết kế nhóm hiện ngay, nhóm có đường mở và thứ tự focus. Đầu ra là bảng phân loại sáu mục cùng đường đọc tương ứng. Nêu ít nhất ba kiểm tra để chứng minh dữ kiện được giữ không chỉ nằm trong một mảng không dùng tới.

### Bài 6 — Lập kế hoạch nghiệm thu có giới hạn trung thực

Bạn có:

- 240 ca số học xanh như chương trình.
- Một ảnh editor ở font mặc định.
- Chưa có font target được xác minh.
- Chưa có bản xuất trên thiết bị thật.
- Chưa có người tham gia thử.
- Dự án hỗ trợ tiếng Việt, bàn phím và tay cầm.

Đề xuất tối thiểu sáu ca kiểm tra tiếp theo với đầu vào, tác vụ và bằng chứng cần ghi. Trong đó phải có câu mẫu ở 200%/narrow, focus/Đóng, font thiếu, nền sáng/tối và chế độ không dùng âm thanh. Viết một kết luận tiến độ không được chứa khẳng định “đã đạt WCAG” hoặc “mọi người đều đọc được”.

<details>
<summary>Tự đối chiếu sáu bài tập</summary>

**Bài 1.** A khoảng 4.4781, không đạt 4.5; B khoảng 4.5422, đạt trong mô hình màu. C khoảng 2.8490, không đạt; D khoảng 17.4933, đạt. Làm tròn A thành 4.5 trước khi so sẽ nghiệm thu sai. Blend linear-light, tone mapping, foreground alpha khác 1 hoặc parent opacity làm đổi giả định; phải cập nhật phép tính hoặc dùng phép kiểm tra đầu ra phù hợp. Kết quả màu không chứng minh glyph, bố cục hay đọc hiểu.

**Bài 2.** Các hàng: `4×72+24=312`, `3×72+24=240`, `2×72+24=168`. Footer `72+24=96`. Chiều cao dùng được `360−24=336`; thân `336−96−8=232`. Nội dung `312+8+240+8+168=736`; maxScroll `736−232=504`. Hàng thứ ba bắt đầu ở 568, kết thúc 736; offset 504 cho vùng đọc 504–736 nên hiện trọn nó. Hàng đầu 312 cao hơn 232; phải đọc bằng cuộn, không gọi là hiện trọn và không tự thu font.

**Bài 3.** Ca 1 bị xác thực cấu hình từ chối. Ca 2 hợp lệ và font vẫn 48, không đổi scale vì compact. Ca 3: `MISSING_GLYPH`; ca 4: `INK_CLIPPED`; ca 5: `HORIZONTAL_OVERFLOW`; ca 6: `STALE_MEASUREMENT`. Không áp dụng một bố cục chưa được nghiệm thu. Có thể dùng overlay phục hồi bằng tài nguyên font/plain theme đã xác minh, nút khôi phục dễ vào qua thiết bị được hỗ trợ và thông báo phù hợp công cụ hỗ trợ. Phải kiểm tra overlay đó thật; mô tả ý định chưa chứng minh nó hoạt động.

**Bài 4.** Sau khi R2 là request hiện hành, callback R1 bị bỏ/dán nhãn cũ ở cả hai thứ tự. R2 chỉ được xử lý nếu metadata/nội dung/số đo hợp lệ. Nếu R2 đến trước, R1 đến sau vẫn không được ghi đè kết quả. Nếu R1 đến trước, nó không thể hoàn tất R2; UI chờ số đo R2 hoặc đi nhánh lỗi. Còn cần bằng chứng hình học/hit-test được hoán đổi, font thực, vùng cắt, focus và frame cuối. Chỉ gọi `layout(R2, metricR1)` và thấy lỗi mới chứng minh kiểm tra key ở mô hình.

**Bài 5.** Kết quả, điều kiện nước, hành động tiếp và Đóng phải có đường đọc ngay trong ngữ cảnh. Gợi ý vào Chi tiết có nhãn; lịch sử vào Nhật ký có số lượng/đường mở rõ. Focus đi theo thứ tự quyết định, không lọt xuống nội dung bị che; Đóng luôn truy cập được. Ba kiểm tra tối thiểu: mở gợi ý chỉ bằng bàn phím/tay cầm rồi quay lại đúng focus; vào lịch sử và đọc mục cuối ở chữ lớn; xác nhận điều kiện “2, hiện có 1” vẫn đọc được khi narrow/tắt âm. Kiểm tra thêm không nhận cue màu làm tín hiệu duy nhất.

**Bài 6.** Một tập hợp hợp lý: render câu tiếng Việt tại mọi mức scale và mức narrow được hỗ trợ; đi tới Đóng bằng mỗi thiết bị; mở/đóng Chi tiết và phục hồi focus; kiểm tra font lỗi/chưa load trên target; cảnh nền xấu ở các theme; tắt âm và dùng thang xám; đổi viewport khi metric đang chờ; thử tác vụ tự nguyện với người phù hợp phạm vi nghiên cứu. Mỗi ca ghi cấu hình và quan sát, không điền đạt khi chưa thử. Kết luận mẫu: “Mô hình chính sách đã qua 240 tổ hợp số học; chưa xác minh font target, bản dựng thiết bị và tác vụ đọc thực. Chưa có kết luận tuân thủ hay khả năng đọc cho mọi người.”

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao label có advance vừa chiều rộng vẫn có thể mất dấu tiếng Việt?
2. Tại sao `scale = 2` không tự chứng minh đạt kích thước khuyến nghị XAG trên TV?
3. Tỉ số tương phản 4.499 có được coi là 4.5 nếu làm tròn khi in log?
4. Nền đen alpha 0.4 có phải lúc nào cũng giúp chữ trắng đạt tương phản?
5. Điều gì khác nhau giữa phần phụ nằm trong `deferred` và phần phụ thật sự truy cập được?
6. Tại sao font, viewport, khoảng cách và nguồn chuỗi phải thuộc key đo?
7. Hàng cao hơn vùng cuộn có thể hiện trọn nhờ `reveal` không?
8. Một bộ kiểm tra số học xanh còn thiếu gì trước khi tuyên bố giao diện đã đọc được trên thiết bị mục tiêu?

<details>
<summary>Giải thích để tự đối chiếu</summary>

1. Advance đo bước tiến theo chiều ngang; vùng mực, ascent/descent, baseline và clip có hợp đồng khác. Dấu có thể nhô ra ngoài line box dù không tràn ngang.
2. Hệ số gấp cỡ danh nghĩa không xác định chiều cao thân ký tự trong ảnh cuối; còn font, tỉ lệ render và bối cảnh thiết bị. Cần đo và kiểm tra đúng định nghĩa.
3. Không. So giá trị đầy đủ với ngưỡng; làm tròn chỉ là trình bày.
4. Không. Kết quả phụ thuộc nền và pipeline blend. Trong mô hình trên trắng, tỉ số chỉ khoảng 2.849.
5. Một mảng chỉ giữ dữ liệu. Còn cần điều khiển mở, tên, focus, đường đọc/cuộn và khôi phục khi đóng.
6. Chúng thay đổi nội dung hoặc hình học. Cùng ID hàng không bảo đảm số đo còn tương ứng; key và revision ngăn nhận nhầm.
7. Không nếu hàng cao hơn viewport. Hàm đưa đầu vào vùng nhìn và báo oversized; đường cuộn cho phép đọc tiếp.
8. Font/glyph và vùng mực thật, bố cục/clip/hit-test, cảnh màu cuối, thiết bị đầu vào, tác vụ tự nguyện và phạm vi tiêu chí đang đánh giá. Không lấy mô hình thay các bằng chứng đó.

</details>

## 14. Checklist nghiệm thu

- [ ] Mỗi con số kích thước ghi rõ đơn vị và vị trí trong pipeline.
- [ ] Cỡ chữ người chơi chọn không bị compact hoặc auto-fit âm thầm giảm.
- [ ] Chuỗi tiếng Việt và biến thể dài được render bằng font target.
- [ ] Vùng mực của dấu, fallback và biểu tượng phím không bị cắt.
- [ ] Ngưỡng tương phản và miền màu được ghi, không so sau làm tròn.
- [ ] Nền động, alpha cha và hậu kỳ không bị bỏ khỏi quy trình kiểm tra.
- [ ] Tất cả thông tin quyết định và lối thoát có đường đọc ở cỡ lớn.
- [ ] Mục được trì hoãn có đường mở/đóng thực sự, không chỉ một mảng.
- [ ] Viewport mới không nhận metric/hit-test của revision cũ.
- [ ] Focus và vị trí đọc được phục hồi bằng ID có ý nghĩa.
- [ ] Kết quả kiểm thử mô hình, render, thiết bị và người được báo riêng.
- [ ] Chưa thử hoặc thiếu bằng chứng được ghi rõ, không tự chuyển thành đạt.

## 15. Tài liệu tham khảo

Các nguồn được kiểm tra khi soạn bài. Chúng hỗ trợ công thức, phạm vi tiêu chí và điểm tích hợp; các số đo Vườn Nhỏ, cấu trúc chương trình và dữ liệu kiểm thử là ví dụ tự xây dựng, không phải kết quả chứng nhận của các tổ chức.

1. [Xbox Accessibility Guideline 101: Text display](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display): định nghĩa kích thước và các lựa chọn văn bản cho trò chơi.
2. [Xbox Accessibility Guideline 102: Contrast](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-102-contrast): tương phản UI, nền biến đổi và chế độ tương phản cao.
3. [WCAG 2.2: Relative luminance](https://www.w3.org/TR/WCAG22/#dfn-relative-luminance): công thức sRGB và các định nghĩa liên quan.
4. [W3C Understanding 1.4.3: Contrast Minimum](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html): ngưỡng và cách diễn giải tiêu chí văn bản web.
5. [W3C Understanding 1.4.4: Resize Text](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html): thay cỡ chữ và giữ nội dung/chức năng.
6. [W3C Understanding 1.4.10: Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html): reflow và phần nội dung thực sự cần hai chiều.
7. [W3C Understanding 1.4.12: Text Spacing](https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html): khả năng thích ứng với thay đổi giãn cách, không phải preset chung cho mọi sản phẩm.
8. [Godot 4.5: Using Fonts](https://docs.godotengine.org/en/4.5/tutorials/ui/gui_using_fonts.html): font, cỡ và cấu hình tương ứng phiên bản engine.
